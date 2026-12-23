import time,sys,csv
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parents[1]/'11A'))
import host as h
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def init(b):
        assert all((x&15)==0 for x in b[20:24])
        tx(h.SAFE+b''.join(h.put(i,b[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        return tx(snap,32)
    with (root/'windows.csv').open('x',newline='') as f:
        log=csv.writer(f)
        log.writerow(['test','label','seed','init','post','repeat','diff','ok'])
        def window(kind,label,seed):
            first=init(seed)
            if first!=seed:
                log.writerow([kind,label,seed.hex(),first.hex(),'','','init mismatch',0])
                raise IOError('initial mismatch')
            if kind=='scan':
                try:
                    tx(h.start(False),1)
                    time.sleep(.01)
                finally: tx(h.stop(False),1)
            if kind=='idle':
                time.sleep(.01)
                tx(h.stop(False),1)
            a=tx(snap,32)
            b=tx(snap,32)
            diff=' '.join(f'{i}:{x:02x}>{y:02x}/{z:02x}' for i,(x,y,z) in enumerate(zip(seed,a,b)) if x!=y or y!=z)
            log.writerow([kind,label,seed.hex(),first.hex(),a.hex(),b.hex(),diff,int(not diff)])
            f.flush()
            if diff:print(kind,label,diff,flush=True)
            if a!=b or a[20:24]!=seed[20:24] or (kind!='scan' and diff):
                raise IOError('unstable or control mismatch')
            return int(not diff)
        tx(h.stop(False),1)
        try:
            for j,v in enumerate((0,0x20,0x10,0x40,0x50,0x70,0x20,0,0x20,0)):
                window('static',str(j),bytes([v])*32)
            print('static 10/10')
            cases=[]
            def vec(*items):
                b=bytearray(32)
                for i,v in items:b[i]=v
                return bytes(b)
            cases.append(('previous',h.encode([(round(440*h.M/h.FS),0x80000,2,0)]+[(0,0,0,0)]*3)))
            for v in (0,0x10,0x20,0x40,0x80,0xf0,0x0f,0xff):
                cases.append((f'a0_{v:02x}',vec((0,v))))
            for i in (1,2,3,4,8,12,16,20,24,31):
                cases.append((f'a{i}_20',vec((i,0x20))))
            for v in (0x20,0x50,0x70):
                cases.append((f'all_{v:02x}',bytes([v])*32))
            for label,seed in cases:
                window('idle',label,seed)
            print('idle',len(cases),'passed')
            for j in range(2):
                print('scan pass',sum(window('scan',str(j)+'_'+label,seed) for label,seed in cases),'/',len(cases))
        finally:
            tx(h.stop(False),1)
            if init(bytes(32))!=bytes(32) or tx(snap,32)!=bytes(32): raise IOError('zero failed')
            print('SRAM zeros verified twice, stopped')
if __name__=='__main__':
    h.bench=test
    h.main()
