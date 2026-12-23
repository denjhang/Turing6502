import time,csv
from pathlib import Path
import host as h
from capture import capture
clock=time.perf_counter
def test(tx,vol,_):
    assert vol
    snap=b''.join(h.get(i) for i in range(32))
    def load(data):
        tx(b''.join(h.put(i,data[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        if tx(snap,32)!=data:raise IOError('load')
    def mute():
        load(bytes(32))
        try:tx(h.start(False),1);time.sleep(.005)
        finally:tx(h.stop(False),1)
        assert tx(snap,32)==bytes(32)
    mute()
    with capture(Path('S11A.wav')) as t0,open('notes.csv','w',newline='') as f:
        log=csv.writer(f)
        log.writerow(['label','begin','end','notes','levels','seed','actual','frames','ok'])
        def play(name,ns,vs,dur):
            ks=[round(440*2**((n-69)/12)*h.M/h.FS) for n in ns]
            params=[(k,0,w,v) for k,w,v in zip(ks,(2,2,2,2),vs)]
            seed=h.encode(params)
            load(seed)
            try:
                tx(h.start(True),1);a=clock()
                time.sleep(dur)
            finally:
                b=clock();tx(h.stop(True),1)
            got=tx(snap,32)
            pp=h.decode(got)
            n0=round((b-a)*h.FS)
            n=next((n for n in range(n0-15,n0+550) if all((k*n)%h.M==p for k,(_,p,_,_) in zip(ks,pp))),None)
            ok=n is not None and got==h.encode([(k,k*n%h.M,w,v) for k,_,w,v in params])
            log.writerow([name,a-t0,b-t0,' '.join(map(str,ns)),' '.join(map(str,vs)),seed.hex(),got.hex(),n,ok]);f.flush()
            if not ok: print('mismatch',name,got.hex())
            if got[20:]!=seed[20:]:raise IOError('control changed')
        try:
            time.sleep(.55)
            ns=(60,64,67,71)
            for i in range(4):
                play('solo'+str(i),ns,[vol if j==i else 0 for j in range(4)],.85)
            play('Cmaj7',ns,[vol-2,vol-2,vol-1,vol],1.65)
            mute();time.sleep(.25)
            print('Ode to Joy',flush=True)
            chords={'C':(48,55,60),'G':(43,55,59),'F':(41,53,57),'D':(50,57,60),'A':(45,52,60)}
            mel=[64,64,65,67,67,65,64,62,60,60,62,64,64,62,62]
            seq='CCFGGFCGCCGCCGG'
            for j in range(2):
                for i,(n,ch) in enumerate(zip(mel,seq)):
                    if j and i>=12:n,ch=[62,60,60][i-12],'GCC'[i-12]
                    if n==60 and ch=='C':low=(48,55,52)
                    else:low=chords[ch]
                    play('ode%d-%02d'%(j,i),low+(n,),[vol//2,vol//2,vol//2,vol],(.35*(1.5 if i==12 else .5 if i==13 else 2 if i==14 else 1))-.035)
        finally:
            mute();print('zero verified');time.sleep(.35)
h.bench=test
h.main()

