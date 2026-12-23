"""Offline only. Verify the native nets, the ROM bytes and the GPIO command stream."""
import csv
import json
import re
import build
import host

base = build.DIR
def read(name):
    return json.loads((base/name).read_text(encoding='utf-8-sig'))


native = read('native.json')
assert native['title'] == 'WSG Phase RAM4 016'
digital, analog = native['schematics']
assert digital['dataStr'] == read('01/sheet.json')
assert analog['dataStr'] == read('02/sheet.json')
def stable(shape):
    return [re.sub(r'~[0-9a-f]{16}~yes~yes','~~yes~yes',s) for s in shape]
assert stable(analog['dataStr']['shape']) == stable(read('../9B-VMID/02/sheet.json')['shape'])
net = {}
for body in re.findall(r'\(\n([^)]*)\)', (base/'native.net').read_text(encoding='utf-8-sig')):
    name,*pins = body.split()
    assert len(pins)>1, name
    for pin in pins:
        assert pin not in net
        net[pin] = name
refs = read('pins.json')
assert {p:v for p,v in refs.items() if v!='NC'} == net
print(len(refs),'pins',len(net),'connected',len(set(net.values())),'nets, same analog sheet')
old = read('../7B-VMID/pins.json')
for pin,s in old.items():
    if pin.startswith('U1-') and 4<=int(pin.split('-')[1])<=11:
        continue
    if pin in ('U2-20','U6-24'):
        assert s=='GND' and net[pin]=='3V3_CS#'
        continue
    pin = pin.replace('U9-','U11-').replace('C5-','C9-')
    assert refs[pin] == ('A2' if s=='3V3_CE#' else s.removeprefix('3V3_')), pin


def wires(u, pins):
    return [refs[f'U{u}-{p}'] for p in pins]


qa = [2,5,6,9,12,15,16,19]
di = [3,4,7,8,13,14,17,18]
ra = [12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
dq = [13,14,15,17,18,19,20,21]
st = wires(9,qa)
assert st == ['STEP0','STEP1','STEP2','ADD#','CLK','WE#','OE#','A2']
assert wires(10,ra) == st+wires(1,range(4,10))+['GND']*5
assert wires(10,dq) == wires(9,di)
assert wires(10,[22,24,31]) == ['GND','GND','+5V']
assert wires(9,[1,11]) == ['GND',net['X1-8']]
assert wires(1,[10,11]) == ['NC','3V3_CS#']
assert wires(2,[10,9,8,27,22]) == [st[i] for i in (0,1,7,5,6)]
assert wires(3,[11])+wires(5,[11]) == [st[4],st[2]]
assert wires(3,qa) == wires(4,ra[:8]) == wires(6,ra[:8])
assert wires(6,ra[8:]) == st[:3]+['GND']*8 and net['U6-22']==st[3]
assert wires(1,range(12,20)) == wires(2,[11,12,13,15,16,17,18,19]) == wires(3,di) == wires(6,dq)
assert wires(5,di)==wires(6,dq[:4])+wires(4,dq[:4])
rom = build.BIN.read_bytes()
assert rom == build.compile_rom()
wave, add = [(base.parent/'ROM-TEST'/f).read_bytes() for f in ('U4_7_015D.bin','U6_7_012.bin')]
for p in range(256):
    for k in range(8):
        assert add[k*256+p] == (p&224)|((p+k)&31)


def tick(q, cmd):
    return rom[((cmd&63)<<8)|q]


for q in range(256):
    assert tick(q,128)==0x68
    for a in range(8):
        s = (a&3) | ((a&4)<<5)
        assert tick(q,a) == 104+s
        assert tick(q,16+a) == 72+s
        if a:
            assert tick(q,8+a) == 40+s
print('all 256 power states park with CS# high, M=00 and A=0, all host addresses')


def run_frame(wb, phase):
    cells = [(phase+57*c)%256 for c in range(4)] + [15,11,7,3]
    init = cells[:]
    outputs, writes, trace = [], [], []
    clock = 24+32*wb
    q, latch = 0x28, None
    for i in range(44+4*wb):
        qn = tick(q,clock)
        addr = (q&3)+((q>>5)&4)
        rd, alu, wr = not q&64, not q&8, not q&32
        assert not (rd and alu)
        if not q&16 and qn&16:
            assert rd and addr < 4 and qn==q+16
            latch = cells[addr]
        if not q&4 and qn&4:
            assert rd and addr>=4 and qn==q+4
            outputs.append((wave[latch]&15,cells[addr]))
        if wr:
            prev = trace[-1][1]
            assert wb and addr<4 and alu and prev&32 and qn&32
            assert (prev&0xcf)==(q&0xcf)==(qn&0xcf)
            cells[addr] = add[(q&7)*256+latch]
            writes.append(addr)
        trace.append((i,q,addr,int(rd),int(alu),int(wr)))
        q = qn
    assert q==0x28
    assert writes == ([0,1,2,3] if wb else [])
    assert outputs == [(wave[p]&15,init[i+4]) for i,p in enumerate(init[:4])]
    assert cells == [(p&224)|((p+k*wb)&31) for p,k in zip(init,(4,1,2,3))]+init[4:]
    return trace


for wb in (0,1):
    for p in range(256):
        trace=run_frame(wb,p)
    for i,q,*_ in trace:
        count=0
        while q!=0x28 and count<49:
            q=tick(q,8+32*wb)
            count+=1
        assert q==0x28 and count==(-i)%len(trace) and tick(q,8+32*wb)==q
    print('WB',wb,len(trace),'clocks/frame; 256 four-channel seeds, every exit position OK')
with (base/'trace.csv').open('w',newline='') as f:
    out=csv.writer(f)
    out.writerow(['tick','control_hex','RAM_addr','SRAM_drives','U6_drives','write'])
    out.writerows((i,f'{q:02X}',*rest) for i,q,*rest in trace)


# Replay the emitted MPSSE bytes at one clock per GPIO command. Logical
# edges only. No assumptions about DUT analog levels or actual USB delays.
class GPIO:
    def __init__(self):
        self.q, self.d, self.driver = 255, 128, None
        self.ram = bytearray([255]*8)
        self.latch = None
        self.last = None
        self.seen = 0

    def bus(self):
        q = self.q
        a = (q&3)+((q>>5)&4)
        active = not self.d&128
        wr = active and not q&32
        rd = active and not q&64 and not wr
        alu = active and not q&8
        assert rd+alu+(self.driver is not None)<=1
        data = self.ram[a] if rd else add[256*(q&7)+self.latch] if alu else self.driver
        if wr:
            assert data is not None
            self.ram[a]=data
        return data

    def clocks(self,n):
        for _ in range(n):
            qn=tick(self.q,self.d)
            if qn==self.q:
                break
            data=self.bus()
            if not self.q&16 and qn&16:
                self.latch=data
            if not self.q&4 and qn&4 and data is not None:
                self.last=data&15
                self.seen+=1
            self.q=qn
            self.bus()

    def tx(self,buf,n=0):
        it = iter(buf)
        ret = bytearray()
        for op in it:
            if op==128:
                self.d=next(it)
                assert next(it)==191
            elif op==130:
                data,mask=next(it),next(it)
                assert mask in (0,255)
                self.driver=data if mask else None
            elif op==131:
                ret.append(self.bus())
            elif op==129:
                ret.append(self.d)
            else:
                raise ValueError(op)
            self.bus()
            self.clocks(1)
        assert len(ret)==n
        return bytes(ret)


if __name__=='__main__':
    g=GPIO()
    g.tx(host.SAFE)
    host.sleep=lambda t:g.clocks(round(t*4000000))
    host.bench(g.tx,True)
    assert g.last==0 and g.seen and g.driver is None and g.d==128
    print('offline MPSSE replay OK, dry/live/stop/mute. No USB, no analog or delay qualification.')
