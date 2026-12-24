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

def tone_code(wave,level,cfg):
    measured=cfg.get('calibrated',True) and (not cfg.get('ymRom') or wave in (0,1,2,4))
    return volume_code(wave,level,measured)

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

def parse(path, cancel, drums=False):
    if path.stat().st_size > 16*1024*1024:
        raise ValueError('MIDI 超过 16 MiB')
    mid=mido.MidiFile(path,clip=True)
    if mid.type==2 or mid.ticks_per_beat<=0:
        raise ValueError('仅支持按拍计时的 MIDI 0 / 1')
    notes=[]
    down=defaultdict(deque)
    now=0
    elapsed,tempo=0,500000
    for event in mid.merged_track:
        if cancel.is_set():return []
        elapsed+=event.time*tempo
        now=elapsed/(mid.ticks_per_beat*1000000)
        if event.type=='set_tempo':tempo=event.tempo
        if now>10800 or len(notes)>250000:raise ValueError('曲目超过 3 小时或 25 万个音符')
        if event.type not in ('note_on','note_off') or (not drums and event.channel==9):continue
        key=(event.channel,event.note)
        if event.type=='note_on' and event.velocity:
            down[key].append((now,event.velocity))
        elif down[key]:
            start,v=down[key].popleft()
            notes.append((start,now,event.note,v))
    for (_,k),q in down.items():
        notes.extend((a,max(a+.12,now),k,v) for a,v in q)
    if not notes:raise ValueError('没有可播放的音符，可尝试开启第 10 轨鼓声')
    return sorted(notes)

def velocity_map(notes,peak):
    """Map positive note-on velocities across the whole song. Level 0 is mute."""
    velocities={v for _,_,_,v in notes if v>0}
    if len(velocities)<=1:
        return {v:peak for v in velocities}
    lo,hi=min(velocities),max(velocities)
    span=hi-lo
    return {v:1+((v-lo)*(peak-1)+span//2)//span for v in velocities}

def allocate_lanes(notes,cfg,cancel,precise):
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

def note_events(note,limit,cfg,attacks):
    """One note on its original timeline, in fractional 1/60-second units."""
    j,b,k,v=note
    step=PITCH_STEPS[clock_hz(cfg)][k]
    tau=min(.97,max(.40,.70*(261.63/NOTE_HZ[k])**.34*(v/65)**.16))
    env=cfg['env']
    bright=max(2,min(7,round(3.6+.065*(v-56)+.09*(60-k))))
    change=bright*1000/60 if cfg['tail']!=-1 and env['mode']!='adsr' else None
    last=None
    gate=(b-j)/.06
    for ms,gain in envelopes.points(env,gate,(limit-j)/.06,tau,cfg['decay'],change):
        tick=j+ms*.06
        if tick>=limit:break
        w=cfg['wave']
        if env['mode']=='adsr':
            stage=3 if ms>=gate else 0 if ms<env['attack'] else 1 if ms<env['attack']+env['decay'] else 2
            if env['waves'][stage]>=0:w=env['waves'][stage]
        elif change is not None and ms>=change:
            w=cfg['tail']
            if env['mode']=='piano' and w==0:gain*=.67
        code=tone_code(w,round(attacks[v]*gain),cfg)
        packed=w*16+code if code else 0
        if packed!=last:
            yield tick,(k,step,packed,ms==0)
            last=packed

def arrange(notes,cfg,cancel,attacks=None,*,precise=False):
    """R2 voice allocator and envelope. A single scheduled voice per physical slot."""
    if not notes or cancel.is_set():return []
    if attacks is None:attacks=velocity_map(notes,cfg['volume'])
    steps=PITCH_STEPS[clock_hz(cfg)]
    events=defaultdict(dict)
    lanes=allocate_lanes(notes,cfg,cancel,precise)
    for i,lane in enumerate(lanes):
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
                for tick,row in note_events(lane[n],limit,cfg,attacks):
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
