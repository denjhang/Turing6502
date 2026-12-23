from latch import *
def retest(dev):
    path=OUT/('repeat-'+str(time.time_ns()))
    with path.with_suffix('.csv').open('x',newline='') as f,capture(path.with_suffix('.wav')) as start:
        log=csv.writer(f)
        log.writerow(['block','mode','n','t0','t1','A','B','reads_hex'])
        time.sleep(.3)
        for i,m in enumerate(['none','Blong','B','Along','A','Blong','B']):
            # Same stimuli. Queue 32 frames together, preserve initial 2 slots and pad to ~512/s.
            seq=[]
            want=bytearray()
            for n in range(32):
                a=128+round(2*math.sin(math.tau*80*n/FS))
                b=128+round(2*math.sin(math.tau*128*n/FS))
                seq.append(direct(a,b,m)+gap(43))
                want.extend([a,a,b,b])
            chunk=b''.join(seq)+b'\x87'
            t=time.perf_counter()
            assert dev.write(chunk)==len(chunk)
            for j in range(16):
                if j<15:assert dev.write(chunk)==len(chunk)
                r=dev.read(128)
                now=time.perf_counter()
                assert r==want
                for n in range(32):
                    a,_,b,_=r[n*4:n*4+4]
                    log.writerow([i,m,j*32+n,t-start,now-start,a,b,r[n*4:n*4+4].hex()])
                t=now
            assert send(dev,d(240)*4+INPUT+frame(128),2)==b'\x80\x80'
            time.sleep(.18)
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        retest(dev)
