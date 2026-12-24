"""Physical S11A only. Import the archived host protocol, never its song module."""
import sys, time, math, json
from pathlib import Path
from collections import defaultdict, deque
from contextlib import contextmanager
import ftd2xx as ft
import mido
import envelopes

BOARD = Path(__file__).resolve().parents[1]
RUN = BOARD / 'board' / '20261223-222738-S11A-Hewitt883'
sys.path.insert(0, str(RUN/'player'))
import host as h
import timed as t

LOCATION = 26
DEFAULT_CLOCK = 4_000_000
FRAME_TICKS = 168
CLOCKS = (DEFAULT_CLOCK, 5_000_000, 6_000_000)
NOTE_HZ = tuple(440*2**((key-69)/12) for key in range(128))
PITCH_STEPS = {
    clock: tuple(round(h.M*hz/(clock/FRAME_TICKS)) for hz in NOTE_HZ)
    for clock in CLOCKS
}

def clock_hz(cfg):
    clock=cfg.get('clockHz',DEFAULT_CLOCK)
    if type(clock) is not int or clock not in PITCH_STEPS:
        raise ValueError('Select a 4, 5 or 6 MHz board clock.')
    return clock

CURVES = json.loads(Path(__file__).with_name('volume.json').read_text(encoding='utf8'))
if len(CURVES)!=8 or not all(
    row['wave']==w and len(row['codes'])==16 and row['codes'][:2]==[0,1]
    and row['codes'][-1]==15 and row['codes']==sorted(row['codes'])
    and all(type(x)==int for x in row['codes'])
    for w,row in enumerate(CURVES)
):
    raise ValueError('Invalid S11A volume table')

def volume_code(wave,level,calibrated):
    return CURVES[wave]['codes'][level] if calibrated else level

UNIT = .200928 / 3000  # archived calibration for D0 wait bytes
WAVES = ['正弦', '三角', '上行锯齿', '下行锯齿', '方波', '脉冲 25%', '脉冲 12.5%', '脉冲 37.5%']

def device():
    ds = [ft.getDeviceInfoDetail(i, update=False) for i in range(ft.createDeviceInfoList())]
    matches = [d for d in ds if d['type']==8 and d['id']==0x04036014 and d['location']==LOCATION]
    return matches[0] if len(matches)==1 else None

@contextmanager
def link():
    if not __debug__:
        raise RuntimeError("请使用正常模式 Python，硬件校验不能关闭")
    t.check_rom()
    d = device()
    if not d or d['flags'] & 1:
        raise RuntimeError('位置 26 的 FT232H 未连接或被占用')
    dev = ft.open(d['index'])
    def tx(data, n=0):
        if dev.write(data+b'\x87') != len(data)+1:
            raise IOError('USB 写入不完整')
        b = dev.read(n) if n else b''
        if len(b) != n:
            raise IOError('USB 回读超时')
        return b
    try:
        dev.setTimeouts(2000, 2000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.purge()
        if tx(h.SAFE+b'\xaa',2)!=b'\xfa\xaa':
            raise IOError('MPSSE 同步失败')
        try:
            yield tx
        finally:
            tx(h.SAFE+b'\x81',1)
    finally:
        dev.close()

def snapshot(tx):
    tx(h.stop(True),1)
    a,b = tx(t.snap,32),tx(t.snap,32)
    return dict(raw=list(a),second=list(b),same=a==b,voices=h.decode(a),time=time.strftime('%H:%M:%S'))

class Song(list):
    """Four-field notes, plus raw note-on statistics for the R2 player."""

def parse(path, cancel, drums=False, *, controllers=False):
    if path.stat().st_size > 16*1024*1024:
        raise ValueError('MIDI 超过 16 MiB')
    mid=mido.MidiFile(path,clip=True)
    if mid.type==2 or mid.ticks_per_beat<=0:
        raise ValueError('仅支持按拍计时的 MIDI 0 / 1')
    notes=[]
    velocities=[]
    cc7=[127]*16
    cc11=[127]*16
    down=defaultdict(deque)
    now=0
    elapsed,tempo=0,500000
    for event in mid.merged_track:
        if cancel.is_set():return []
        elapsed+=event.time*tempo
        now=elapsed/(mid.ticks_per_beat*1000000)
        if event.type=='set_tempo':tempo=event.tempo
        if now>10800 or len(notes)>250000:raise ValueError('曲目超过 3 小时或 25 万个音符')
        if controllers and event.type=='control_change':
            if event.control==7:cc7[event.channel]=event.value
            if event.control==11:cc11[event.channel]=event.value
            continue
        if event.type not in ('note_on','note_off') or (not drums and event.channel==9):continue
        key=(event.channel,event.note)
        if event.type=='note_on' and event.velocity:
            v=event.velocity
            if controllers:
                velocities.append(v)
                v=v*cc7[event.channel]*cc11[event.channel]/(127*127)
            down[key].append((now,v))
        elif down[key]:
            start,v=down[key].popleft()
            notes.append((start,now,event.note,v))
    for (_,k),q in down.items():
        notes.extend((a,max(a+.12,now),k,v) for a,v in q)
    if not notes:raise ValueError('没有可播放的音符，可尝试开启第 10 轨鼓声')
    if not controllers:return sorted(notes)
    song=Song(sorted(n for n in notes if n[3]>0))
    if not song:raise ValueError('All note attacks are muted by CC7 or CC11.')
    song.raw=velocities
    song.muted=len(notes)-len(song)
    return song

def velocity_map(notes,peak):
    """Map positive note-on velocities across the whole song. Level 0 is mute."""
    velocities={v for _,_,_,v in notes if v>0}
    if len(velocities)<=1:
        return {v:peak for v in velocities}
    lo,hi=min(velocities),max(velocities)
    span=hi-lo
    return {v:1+((v-lo)*(peak-1)+span//2)//span for v in velocities}

def piano_lanes(notes, speed, cancel):
    """Reduce overlapping piano notes to four voices before the playback clock starts."""
    lanes=[[] for _ in range(4)]
    if not notes:return lanes
    scale=60/speed
    origin=max(0,notes[0][0]-1)
    live=[None]*4
    lead=None
    index=0
    while index<len(notes):
        if cancel.is_set():return []
        # Look ahead in file time, never quantize or delay the actual attacks.
        now=notes[index][0]
        end=now+.025
        chord=[]
        keys=set()
        while index<len(notes):
            n=notes[index]
            if n[0]>now and (n[0]>=end or n[2] in keys):break
            chord.append(n)
            keys.add(n[2])
            end=min(end,n[1])
            index+=1

        # Protect both edges of the incoming chord. Other attacks compete
        # with held notes, including a melody above new left-hand chords.
        high=max(range(len(chord)),key=lambda j:(chord[j][2],chord[j][3]))
        low=min(range(len(chord)),key=lambda j:(chord[j][2],-chord[j][3]))
        chosen={high,low}
        last=chord[-1][0]
        held={i for i,n in enumerate(live) if n and n[1]>last and n[2] not in keys}
        candidates=[]
        for j,(a,b,k,v) in enumerate(chord):
            if j in chosen:continue
            continuity=0
            if lead and now-lead[0]<.7:
                continuity=max(0,1-abs(k-lead[1])/7)
            strength=v/127 + .25*min(1,(b-a)/.25) + .28*continuity
            candidates.append((strength,True,j,k))
        pitches=[live[i][2] for i in held]
        edges=(min(pitches),max(pitches)) if pitches else ()
        for i in held:
            a,b,k,v=live[i]
            age=now-a
            # Old pedal tails give way before a recent, still exposed line.
            outer=k>chord[high][2] or k<chord[low][2]
            strength=(v/127 + (.76 if outer else .2))*min(1,(b-last)/.15)/(1+age/.45)
            if age<.06 and k in edges:strength+=.45
            candidates.append((strength,False,i,k))
        keep=set()
        classes={chord[j][2]%12 for j in chosen}
        while candidates and len(chosen)+len(keep)<4:
            def priority(c):
                score,new,j,k=c
                return (score-(.25 if k%12 in classes else 0),new,k,-j)
            best=max(candidates,key=priority)
            candidates.remove(best)
            _,new,j,k=best
            (chosen if new else keep).add(j)
            classes.add(k%12)

        # Reuse a still-held key on re-strike. Reserve that lane so that an
        # earlier member of the group cannot unnecessarily cut the old key.
        available=set(range(4))-keep
        repeats={live[i][2]:i for i in available if live[i] and live[i][1]>now}
        repeats={chord[j][2]:repeats[chord[j][2]] for j in chosen if chord[j][2] in repeats}
        for j in sorted(chosen):
            a,b,k,v=chord[j]
            def cost(i):
                old=live[i]
                if not old:return (0,0,i)
                start,off,key,_=old
                return (max(0,off-a),max(0,off+.12-a)+abs(k-key)*.001,i)
            i=repeats.pop(k) if k in repeats else min(available-set(repeats.values()),key=cost)
            available.remove(i)
            live[i]=chord[j]
            tick=(a-origin)*scale
            lanes[i].append((tick,max(tick+.06,(b-origin)*scale),k,v))
        if not any(live[i][2]>chord[high][2] for i in keep):
            lead=(now,chord[high][2])
    return lanes


def allocate_lanes(notes,cfg,cancel,precise):
    if precise and cfg.get('pianoPriority'):
        return piano_lanes(notes,cfg['speed'],cancel)
    lanes=[[] for _ in range(4)]
    scale=60/cfg['speed']
    orig=max(0, notes[0][0]-1)
    for start,end,k,v in notes:
        if cancel.is_set():return []
        # Preserve MIDI timestamps for R2, keep integer ticks for archived S11A.
        j=(start-orig)*scale
        if not precise:j=round(j)
        def cost(i):
            if not lanes[i]:return -1
            tick,b,key,_=lanes[i][-1]
            if tick==j:return 1e6
            return max(0,b-j)*.4+max(0,6-(j-tick))*5+abs(k-key)*.003+max(0,min(8,b+8-j))*.03
        i=min(range(4),key=cost)
        if cost(i)>=1e6:continue
        off=(end-orig)*scale
        minimum=.06 if precise and 'env' in cfg else 1
        lanes[i].append((j,max(j+minimum,off if precise else round(off)),k,v))
    return lanes

def note_events(note,limit,cfg,attacks,memory=None):
    import dynamics
    import opll
    j,b,k,v = note
    env = cfg['env']
    step = PITCH_STEPS[clock_hz(cfg)][k]
    last = None
    peak=attacks[v] if isinstance(attacks,dynamics.Mapping) else attacks[v]/15
    previous=memory.get('peak') if memory is not None else None
    damping=env['mode']=='adsr' and previous is not None
    carrier=memory.get('carrier') if memory is not None else None
    if memory is not None:memory['peak']=peak
    points=envelopes.points(env,k,(b-j)/.06,(limit-j)/.06,j/.06,memory)
    for ms,_,stage,w,code in dynamics.render(points,cfg,peak,previous):
        tick = j+ms*.06
        if tick>=limit:
            break
        # DAMP belongs to the previous key. Retuning its residual level would
        # open the new key briefly before the real attack. An early key-off
        # can also enter RELEASE straight from DAMP without a new attack.
        if damping and stage in (opll.DAMP,opll.RELEASE):
            if carrier is not None:
                old_key,old_step,old_tone = carrier
                if code < (old_tone & 15):
                    tone = (old_tone & 0xf0) | code if code else 0
                    carrier = memory['carrier'] = (old_key,old_step,tone)
                    yield tick,(*carrier,False)
            continue
        damping=False
        packed = 16*w+code if code else 0
        if packed!=last:
            if memory is not None:memory['carrier']=(k,step,packed)
            yield tick,(k,step,packed,last is None)
            last = packed


def arrange(notes,cfg,cancel,attacks=None,*,precise=False):
    """R2 voice allocator and envelope. A single scheduled voice per physical slot."""
    if not notes or cancel.is_set():return []
    if attacks is None:
        if precise and 'env' in cfg:
            import dynamics
            attacks=dynamics.Mapping(dynamics.stats(notes),cfg)
        else:attacks=velocity_map(notes,cfg['volume'])
    steps=PITCH_STEPS[clock_hz(cfg)]
    events=defaultdict(dict)
    lanes=allocate_lanes(notes,cfg,cancel,precise)
    for i,lane in enumerate(lanes):
        memory={}
        for n,(j,b,k,v) in enumerate(lane):
            if cancel.is_set():return []
            hz=NOTE_HZ[k]
            step=steps[k]
            stop=lane[n+1][0] if n+1<len(lane) else b+20
            tau=min(.97,max(.40,.70*(261.63/hz)**.34*(v/65)**.16))
            bright=max(2,min(7,round(3.6+.065*(v-56)+.09*(60-k))))
            attack=attacks[v]
            last=None
            if precise and 'env' in cfg:
                limit=lane[n+1][0] if n+1<len(lane) else math.inf
                for tick,row in note_events(lane[n],limit,cfg,attacks,memory):
                    events[tick][i]=row
                continue
            for age in range(math.ceil(min(stop,b+13)-j)):
                tick=j+age
                if tick>=stop:break
                switch=cfg['tail']!=-1 and age>=bright
                w=cfg['tail'] if switch else cfg['wave']
                dt=age/60/cfg['decay']
                body=.39*math.exp(-dt/.089)+.61*math.exp(-dt/tau)
                level=attack
                if tick!=j:
                    if not precise and tick%3 and tick!=b+12 and age!=bright:continue
                    level=0 if tick>=b+12 else round(level*body*math.exp(-max(0,tick-b)/2.85)*(.67 if switch and w==0 else 1))
                code=volume_code(w,level,cfg.get('calibrated',True))
                packed=w*16+code if code else 0
                if packed!=last:
                    events[tick][i]=(k,step,packed,tick==j)
                    last=packed
                if not level:break
    return sorted(events.items())

def payload(group):
    data=bytearray(t.begin())
    for i,(_,step,packed,attack) in group.items():
        if attack:
            for digit in range(5):
                data+=t.put(i+digit*4, ((step>>(digit*4)&15)<<4) | (8 if digit==4 else 0))
        data+=t.put(i+20,packed)
    return bytes(data+t.finish())

def chunks(events):
    """Bound cancellation latency even during rests. Timer bytes advance only in run mode."""
    elapsed=0.
    start=0.
    msg=bytearray()
    for tick,group in events:
        data=payload(group)
        cost=.75*UNIT+(len(data)-2)/3*.59e-6
        n=round((tick/60-elapsed-cost)/UNIT)
        if n<0:raise ValueError('无效的时间序列')
        while n:
            count=min(n,1200)
            msg+=t.wait(count)
            elapsed+=count*UNIT
            n-=count
            if elapsed-start>=.08:
                yield start,bytes(msg)
                start=elapsed
                msg.clear()
        msg+=data
        elapsed+=cost
    if msg:yield start,bytes(msg)

def resume(events,offset,*,include_silent=False):
    state={}
    out=[]
    for tick,group in events:
        if tick<=offset:state.update(group)
        else:out.append((tick-offset+1,group))
    first={i:(k,s,p,True) for i,(k,s,p,_) in state.items() if p or include_silent}
    if first:out.insert(0,(1,first))
    return out

def perform(tx,blocks,cancel,begin,end):
    try:
        t.reset(tx)
        if cancel.is_set():return
        tx(t.setup+t.finish())
        clock=time.perf_counter()
        begin(clock)
        for at,data in blocks:
            if cancel.wait(max(0,clock+at-.14-time.perf_counter())):break
            tx(data)
        if tx(b'\x81',1)!=b'\x18':raise IOError('FT232H 运行状态异常')
        end(snapshot(tx))
    finally:
        t.reset(tx)
