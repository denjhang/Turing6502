"""Pin-driven discrete clock test of four S11B images. No device access."""
from build import *
import random,re
di=[3,4,7,8,13,14,17,18]
qo=[2,5,6,9,12,15,16,19]
do=[13,14,15,17,18,19,20,21]
def test():
    from port import Port,tone
    sheet=B/'online.net'
    assert sheet.exists()
    if sheet.exists():
        project=json.loads((B/'WSG_017_S11B.json').read_text(encoding='utf-8-sig'))
        assert len(project['schematics'])==2
        for i,s in enumerate(project['schematics'],1):
            assert s['dataStr']==json.loads((B/f'0{i}/sheet.json').read_text(encoding='utf8'))
            assert 'S11B' in s['title']
            z=s['dataStr']['shape']
            prev=json.loads((A/f'0{i}/sheet.json').read_text(encoding='utf8'))['shape']
            def geometry(body):
                return [re.sub(r'gge\d+','id',r) for comp in body[1:] if comp.startswith(('LIB~','W~','J~','R~')) for r in comp.split('#@$') if not r.startswith('LIB~')]
            assert geometry(z)==geometry(prev)
            assert sum(t.startswith('O~') for t in z)==(19 if i==1 else 0)
            assert sum(t.startswith('J~') for t in z)==(14 if i==2 else 0)
        actual={}
        for block in re.findall(r'\(\n([^)]*)\)',sheet.read_text(encoding='utf-8-sig')):
            n,*pp=block.split()
            for p in pp:
                assert p not in actual
                actual[p]=n
        assert actual=={p:n for p,n in pins.items() if n!='NC'}
        print('native netlist matches',len(actual))
    def nets(u,pp):return [pins[f'U{u}-{i}'] for i in pp]
    q=nets(9,qo)
    x=nets(12,qo)
    assert q=='STEP0 STEP1 STEP2 ADD# CLK WE# OE# A2'.split()
    assert x=='A3 A4 CY P15 END# ACK REQ RDATA'.split()
    assert nets(12,di)=='NX0 NX1 NX2 NX3 WE# NX5 3V3_REQ NX7'.split()
    assert nets(13,do)=='NX0 NX1 NX2 NX3 NC NX5 NC NX7'.split()
    assert nets(10,do)==nets(9,di)
    assert nets(1,range(4,20))=='3V3_A0 3V3_A1 3V3_A2 3V3_REQ 3V3_RD 3V3_A3 3V3_A4 ACK 3V3_D0 3V3_D1 3V3_D2 3V3_D3 3V3_D4 3V3_D5 3V3_D6 RDATA'.split()
    assert nets(2,[20,22,27])==['GND','OE#','WE#'] and nets(6,[22,24])==['ADD#','GND']
    assert nets(2,[10,9,8,7,6])==q[:2]+[q[7]]+x[:2]
    assert nets(2,[11,12,13,15,16,17,18,19])==nets(6,do)==nets(3,di)
    assert nets(5,di)==nets(6,do)[:4]+nets(4,do[:4])
    assert nets(5,[11])==['STEP2'] and nets(3,[11])==['CLK']
    assert nets(4,[18])==['RBIT']
    for u in (9,12):assert nets(u,[11])==['MCLK']
    R={u:path(u).read_bytes() for u in (4,6,10,13)}
    for line in (ROM/'SHA256SUMS.txt').read_text().splitlines():
        sha,n=line.split()
        assert hashlib.sha256((ROM/n).read_bytes()).hexdigest()==sha
    # Generate ROM index functions from physical address nets, not the builder.
    bits={'GND':'0','3V3_RD':'rd','RBIT':'bit'}
    for names,key in [(q,'q'),(x,'x'),(nets(3,qo),'p'),(nets(6,do),'dq'),
                      ([f'3V3_A{i}' for i in range(5)],'a'),([f'3V3_D{i}' for i in range(7)],'v')]:
        for i,n in enumerate(names):bits[n]=f'(({key}>>{i})&1)'
    def fn(u):
        expr='+'.join(f'({bits[n]}<<{i})' for i,n in enumerate(nets(u,ra)))
        return eval('lambda q,x,p,a,v,rd,dq=0,bit=0:rom['+expr+']',{'rom':R[u]})
    wave,alu,main,ext=map(fn,(4,6,10,13))
    for byte in range(256):
        for v in range(128):
            for cy in (0,1):
                plus=(byte+(byte>>4)+cy)&15
                for rd in (0,1):
                    for hit in (0,1):
                        en=hit and not rd
                        s=0 if hit else 16
                        assert alu(s,cy*4,byte,0,v,rd)==(((v&15)<<4)|(0 if v&16 else plus) if en else (byte&240)|plus)
                        assert alu(s|4,cy*4,byte,0,v,rd)==(v if en else byte)
    print('ALU all byte/data/carry/RD/hit combinations OK')
    # Autonomous recovery with REQ=0, arbitrary register bits. Startup writes not certified.
    for q0 in range(256):
        for x0 in range(256):
            q,x=q0,x0
            for i in range(14):
                if q&124==104 and x&112==16 and x&3!=3:break
                nx=ext(q,x,0,0,0,0)
                q,x=main(q,x,0,0,0,0),(nx&175)|((q&32)>>1)
            else: raise AssertionError((q0,x0,q,x))
    print('65536 startup control pairs reach idle tick within 13 edges at REQ=0')
    rng=random.Random(17)
    class Board:
        def __init__(self):
            self.q,self.x,self.p=104,16,0
            self.ram=bytearray(rng.randbytes(24))
            self.count=self.accept=self.samples=0
            self.last=None
            self.addr=self.value=self.rd=self.req=0
            self.trace=[]
        def step(self):
            q,x,p,a,v,rd=self.q,self.x,self.p,self.addr,self.value,self.rd
            t=self.count
            ch=(t//43)%4
            idx=min(5,t%43//7)
            slot=t%43-idx*7
            adr=q&3|((q>>5)&4)|((x&3)<<3)
            assert adr==ch+4*idx,(t,q,x,adr)
            read,drive,wr=not q&64,not q&8,not q&32
            assert not (read and drive)
            assert not wr or drive and not read
            bus=self.ram[adr] if read else alu(q,x,p,a,v,rd) if drive else 0
            w=wave(q,x,p,a,v,rd,bus)
            n=main(q,x,p,a,v,rd)
            y=(ext(q,x,p,a,v,rd,bus,(w>>4)&1)&175)|((q&32)>>1)|(self.req<<6)
            if slot==0 and idx==0:
                b=self.ram
                phase=sum((b[ch+j*4]&15)<<(4*j) for j in range(5))
                k=sum((b[ch+j*4]>>4)<<(4*j) for j in range(5))
                self.oldphase=phase
                self.after=(phase+k)&1048575
            if not q&4 and n&4:
                assert read and idx==5 and t%43==36
                assert (w&15)==base[((bus>>4)&7)*256+((self.oldphase>>15)&1)*2048+(self.oldphase>>16)]&15
                self.samples+=1
            if not q&16 and n&16:
                assert read and not n&64
                self.p=bus
            if wr:
                assert self.last==(adr,bus,True) and n==(q|32)
                orig=self.ram[adr]
                assert p==orig
                wanted=orig if idx==5 else (orig&240)|((self.after>>(idx*4))&15)
                if not q&16:
                    assert self.req and adr==a and not x&32
                    self.accept+=1
                    self.reply=(orig>>(v&7))&1
                    if not rd:
                        wanted=v if idx==5 else ((v&15)<<4)|(0 if v&16 else wanted&15)
                assert bus==wanted,(t,adr,bus,wanted)
                self.ram[adr]=bus
            if not x&32 and y&32:
                assert self.reply==y>>7 and self.req and not wr
            if x&32 and self.req: assert (y&160)==(x&160)
            if t<172:self.trace.append([t,ch,idx,adr,q,x,int(wr),int(not q&4 and n&4)])
            self.last=adr,bus,drive
            self.q,self.x=n,y
            self.count+=1
        def run(self,n):
            for _ in range(n):self.step()
        def send(self,a,v,rd,hold):
            self.addr,self.value,self.rd=a,v,rd
            self.run(3)
            self.req=1
            prev=self.accept
            wait=0
            while not self.x&32:
                self.step()
                wait+=1
                assert wait<=180
            self.run(hold)
            assert self.accept==prev+1
            self.req=0
            self.run(3)
            assert not self.x&32
            return wait
    b=Board()
    b.run(172)
    with (B/'frame.csv').open('w',newline='') as f:
        csv.writer(f).writerows([['tick','ch','index','addr','U9','U12','WE_active','sample_next'],*b.trace])
    assert b.samples==4
    worst=0
    for i in range(172):
        for a in range(24):
            for rd in (0,1):
                b=Board()
                b.run((i-3)%172)
                worst=max(worst,b.send(a,rng.randrange(128),rd,177 if not i else 4))
    print('8256 request cases: all 172 offsets x 24 addresses x RD/WR; max ACK ticks',worst)
    b=Board()
    for i in range(1024):
        b.run(rng.randrange(27))
        b.send(rng.randrange(24),rng.randrange(128),i&1,17200 if i==0 else rng.randrange(250))
    print('continuous mixed requests',b.accept,'ticks',b.count,'slot interval 43; no duplicated submissions')
    # Negative control: host changes data under active WE.
    b=Board()
    b.req=1
    b.run(5)
    b.value=9
    try:b.step()
    except AssertionError:print('illegal early change detected')
    else:raise AssertionError('negative control failed')
    # Playback commands only. Exercise the actual driver against the ROM state,
    # preserving order, not modelling 94.7 seconds of wall-clock time.
    b=Board()
    def tx(buf,n):
        data=iter(buf)
        result=bytearray()
        for op in data:
            if op in (128,130):
                val=next(data)
                assert val<128 and next(data)==127
                if op==128:
                    a=(val&7)|((val>>2)&24)
                    if b.req:assert a==b.addr and (val>>4)&1==b.rd
                    b.addr,b.req,b.rd=a,(val>>3)&1,(val>>4)&1
                else:
                    assert not b.req
                    b.value=val
            elif op==129:result.append((b.x&32)<<2)
            elif op==131:result.append(b.x&128)
            else:raise ValueError(op)
            b.run(7 if op<129 or op==130 else 32)
        assert len(result)==n
        return bytes(result)
    from bench import check
    port=Port(tx)
    check(port)
    b=Board()
    port=Port(tx)
    port.silent_init()
    assert not any(b.ram[:20]) and not any(b.ram[20:])
    events=B.parent/'board/20261223-023635-S11A-Legato/repeat-20261223-025900/commands.csv'
    count=attacks=0
    ticks=set()
    ks=[0]*4
    initial=b.accept
    for row in csv.DictReader(events.read_text(encoding='utf-8-sig').splitlines()):
        ticks.add(int(row['tick60']))
        ch=int(row['voice'])
        wave_id,vol=divmod(int(row['packed']),16)
        if int(row['attack']):
            hz=440*2**((int(row['midi'])-69)/12)
            port.note(ch,hz,wave_id,vol)
            ks[ch]=round(hz*1048576*43e-6)
            attacks+=1
        else:port.set_wave_volume(ch,wave_id,vol)
        assert b.ram[ch+20]==int(row['packed'])
        assert all(sum((b.ram[4*j+i]>>4)<<(4*j) for j in range(5))==ks[i] for i in range(4))
        count+=1
    print('Ode commands',count,'groups',len(ticks),'attacks',attacks,'writes',b.accept-initial)
    assert all(port.read_k(i)==ks[i] for i in range(4))
    assert not any(v&15 for v in b.ram[20:])
    print('terminal K readback',ks,'ticks with init/read',b.count,'samples',b.samples,'end muted')
if __name__=='__main__':test()
