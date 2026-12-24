"""S11D R2, Inst16 v2, 4 MHz only. Raw volume sweep, no host audio output."""
import csv,sys,json,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
board=root.parents[1]
sys.path.insert(0,str(board/'S11A-player'))
import r2
sys.path.insert(0,str(board/'board'/'20261223-221706-S11A-LMV358'/'player'))
from capture import capture

def step(hz):
    return round(hz*168*(1<<20)/4000000)

def sweep(folder,plan):
    state=json.load(urllib.request.urlopen('http://127.0.0.1:18308/state',timeout=2))
    if state['board']!='S11D R2' or state['mode'] not in ('paused','idle') or state['linked'] or state['cfg']['clockHz']!=4000000 or not state['cfg'].get('ymRom'):
        raise RuntimeError("Need idle R2, Inst16, 4 MHz, USB released")
    folder.mkdir(exist_ok=False)
    (folder/'plan.json').write_text(json.dumps(plan))
    with r2.link() as port:
        try:
            r2.mute(port)
            port.silent_check()
            time.sleep(.03)
            checks=[]
            for i in range(6):
                initial=r2.snapshot(port)
                checks.append(initial)
                (folder/'initial.json').write_text(json.dumps(checks))
                if initial['same'] and not any(v[0] or v[3] for v in initial['voices']):
                    break
                time.sleep(.05)
            else:
                raise IOError(initial)
            print('initial attempts',len(checks))
            with capture(folder/'sweep.wav') as pos, (folder/'windows.csv').open('x',newline='') as out:
                csvout=csv.writer(out)
                csvout.writerow('name start end ok step read_step read_tone'.split())
                for wave,hz,order in plan:
                    print('slot',wave,hz,'Hz',flush=True)
                    port.request(0,5,0)
                    k=step(hz)
                    if wave>=8:k=(1<<20)-k
                    port.set_step(0,k)
                    pending=list(order)
                    for v in pending:
                        tone=((wave&7)<<4)|v
                        port.request(0,5,tone)
                        t0=pos()
                        deadline=time.perf_counter()+1.5
                        while pos()-t0<.32:
                            if time.perf_counter()>deadline:raise TimeoutError('USB recording stalled')
                            time.sleep(.005)
                        t1=pos()
                        data=port.read_byte(0,5)
                        got=sum((port.read_byte(0,i)>>4)<<(4*i) for i in range(5))
                        ok=(got,data)==(k,tone)
                        csvout.writerow([f'{wave}-{hz}-{v}-{v}',t0,t1,int(ok),k,got,data])
                        out.flush()
                        if not ok:
                            print('mismatch',k,got,tone,data,flush=True)
                            if pending.count(v)<3:
                                port.request(0,5,0)
                                port.set_step(0,k)
                                pending.append(v)
                            if pos()>145:raise TimeoutError('capture window limit')
                    port.request(0,5,0)
        finally:
            if not port.fault:
                r2.mute(port)
                final=r2.snapshot(port)
                for _ in range(5):
                    if final['same'] and not any(k or v for k,_,_,v in final['voices']):break
                    with (folder/'mute-retries.jsonl').open('a') as f:print(json.dumps(final),file=f)
                    r2.mute(port)
                    final=r2.snapshot(port)
                (folder/'final.json').write_text(json.dumps(final))
                print('muted',final['voices'],'same',final['same'],flush=True)
    from measure import metrics
    metrics(folder)
    rows=list(csv.DictReader((folder/'levels.csv').open()))
    for wave,hz,_ in plan:
        entries=[x for x in rows if int(x['wave'])==wave and int(x['hz'])==hz]
        vals={int(x['code']):(float(x['left'])+float(x['right']))/2 for x in entries}
        if len(vals)!=16:
            print('incomplete',hz,sorted(set(range(16))-vals.keys()))
            continue
        print(wave,hz,'clips',sum(int(x['clips']) for x in entries),'peak',max(float(x['peak']) for x in entries),'15dBFS',vals[15], 'relative dB',[round(vals[i]-vals[15],2) for i in sorted(vals)],flush=True)

if __name__=='__main__':
    up=list(range(16))
    down=up[::-1]
    sets={'sine':[(0,440,up),(0,659,down)],
          'repeat':[(0,440,up),(0,659,down),(0,523,[0,15,1,14,2,13,3,12,4,11,5,10,6,9,7,8])],
          'organ':[(5,440,up),(5,659,down)],
          'standard':[(w,h,z) for w in (1,2,4) for h,z in [(440,up),(659,down)]],
          'control':[(0,523,[0,15,1,14,2,13,3,12,4,11,5,10,6,9,7,8])]}
    if len(sys.argv)!=3 or sys.argv[1]!='--r2-26':raise SystemExit('Require --r2-26 and sweep name')
    sweep(root/sys.argv[2],sets[sys.argv[2]])
