from check import root,h,time,csv
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def init(b):
        assert all((x&15)==0 for x in b[20:24])
        tx(h.SAFE+b''.join(h.put(i,b[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        return tx(snap,32)
    with (root/'detail.csv').open('x',newline='') as f:
        log=csv.writer(f)
        log.writerow(['test','j','ms','seed','init','post','repeat','expected','frames','diff','ok'])
        def window(kind,j,ms,seed):
            first=init(seed)
            if first!=seed:
                log.writerow([kind,j,ms,seed.hex(),first.hex(),'','','','','init mismatch',0])
                raise IOError('initial mismatch')
            wb=kind=='add'
            try:
                tx(h.start(wb),1)
                time.sleep(ms/1000)
            finally: tx(h.stop(wb),1)
            a=tx(snap,32)
            b=tx(snap,32)
            n=h.decode(a)[0][1] if wb else 0
            want=h.encode([(k,(p+n*k)%h.M,w,v) for k,p,w,v in h.decode(seed)]) if wb else seed
            diff=' '.join(f'{i}:{x:02x}>{y:02x}/{z:02x}' for i,(x,y,z) in enumerate(zip(want,a,b)) if x!=y or y!=z)
            if wb and not n:diff+=' no advance'
            log.writerow([kind,j,ms,seed.hex(),first.hex(),a.hex(),b.hex(),want.hex(),n,diff,int(not diff)])
            f.flush()
            if diff:print(kind,j,diff,flush=True)
            if a!=b or a[20:24]!=seed[20:24]:raise IOError('unstable or control mismatch')
            return int(not diff)
        tx(h.stop(False),1)
        try:
            for ms in (10,370):
                count=0
                for j in range(12):
                    seed=h.encode([(0x04bb2,0x80000,2,0)]+[(0,0,0,0)]*3)
                    count+=window('inhibit',j,ms,seed)
                print('inhibit',ms,count,'/12',flush=True)
            count=0
            for j in range(10):
                shift=4*(j%5)
                ks=[1,2<<shift,4<<shift,8<<shift]
                seed=h.encode([(k,0,2,0) for k in ks])
                count+=window('add',j,10,seed)
            print('add',count,'/10')
        finally:
            tx(h.stop(False),1)
            if init(bytes(32))!=bytes(32) or tx(snap,32)!=bytes(32):raise IOError('clear failed')
            print('SRAM zeros verified twice, stopped')
if __name__=='__main__':
    h.bench=test
    h.main()
