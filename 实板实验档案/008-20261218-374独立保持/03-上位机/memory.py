from bridge import *
if __name__=="__main__" and sys.argv[1:]==["--374-26"]:
    path=OUT/("memory-"+str(time.time_ns())+".csv")
    with board() as dev:
        start=time.perf_counter()
        print(path.name, 'FT232H',26,'D4 high, 374 initialized to 128')
        with path.open('x',newline='',encoding='ascii') as f:
            log=csv.writer(f)
            log.writerow(['t_s','phase','data_sent','write_enabled','expected','read1','read2'])
            def step(tag,val,expected,enable=True):
                a,b=send(dev,packet(val,enable),2)
                log.writerow([time.perf_counter()-start,tag,val,int(enable),expected,a,b])
                if (a,b)!=(expected,expected): raise IOError((tag,val,expected,a,b))
                return b
            for i in range(256):
                step('all',i,i)
                step('inhibit',i^255,i,False)
            print('256 writes + 256 inhibited complement attempts OK')
            for i in range(1024):
                v=(0x55,0xaa,0,255)[i%4]
                step('toggle',v,v)
            print('1024 alternating writes OK')
            last=step('start',0,0)
            for i in range(4096):
                last=step('increment',(last+1)&255,(i+1)&255)
            print('4096 PC increments, 16 wraps OK')
            step('end',128,128)
            print('Final RAM[0]=80h, elapsed',round(time.perf_counter()-start,3),'s')
