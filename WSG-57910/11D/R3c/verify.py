"""Offline R2-v3 / R3c comparison. Only reads local files and runs DIP models."""
from importlib.util import spec_from_file_location, module_from_spec
from random import Random
import json
import re
import numpy as np
from build import HERE,R2,R3,R3A,KEEP6,SIZE,CHANGED,baseline,load

def pin_model(inputs):
    # Private instance of the previous pin replay, with independent data sources.
    spec=spec_from_file_location('r3c_replay',HERE.parent/'R3b/audit.py')
    m=module_from_spec(spec)
    spec.loader.exec_module(m)
    read=m.inputs
    m.inputs=lambda rev: inputs[rev] if rev in inputs else read(rev)
    return m

def startup(n,z):
    # U13 no longer sees P15 logically. Discard both it and RDATA after
    # checking their independence. Overapproximate the carry on each tick.
    q,x=divmod(np.arange(65536),256)
    main=n[q|((x&3)<<14)|((x&48)<<12)|((x&128)<<11)].astype(int)
    az=((x&12)<<6)|((q&128)<<3)|((x&3)<<11)|((x&112)<<9)|((q&16)<<12)
    # NX0/1, N7, ACK cannot depend on the value in U3, RBIT, RDATA or P15.
    assert not np.any(np.ptp((z&43).reshape(-1,256),axis=1))
    for bit in (9,15,17):
        assert np.all((z&47)==(z[np.arange(SIZE)^(1<<bit)]&47))
    nxt=((main&127)|((z[az].astype(int)&8)<<4))<<8
    nxt|=(main&128)|((q&32)>>1)|(z[az]&35)
    cy=(z.reshape(-1,256)&4)
    lo,hi=cy.min(axis=1)[az>>8],cy.max(axis=1)[az>>8]
    good=((q&~3)==108)&((q&3)<3)&((x&55)==16)
    for t in range(600):
        if good.all(): break
        good |= good[nxt|lo]&good[nxt|hi]
    assert good.all()
    print('Idle start states',int(good.sum()),'arbitrary U3, max bound',t,'ticks')

def full_tables(r2,r):
    a=np.arange(SIZE)
    w,u,n,z=(np.frombuffer(r[i],np.uint8) for i in (4,6,10,13))
    old=lambda i:np.frombuffer(r2[i],np.uint8)
    # Independently check permutation and absence of a path from NX3 to K or RDATA.
    assert np.all((w&31)==(old(4)&31))
    assert np.all((w&16)==(w[a^2048]&16))
    assert np.all((w>>5)==np.where((a&0x50000)==0x40000,(a>>3)&1,(a>>11)&1))
    assert np.all((z&247)==(old(13)&247))
    assert np.all(z==z[a^512])
    j=(a>>10)&7
    assert np.all(((z>>3)&1)==np.where(j>5,0,(j+(1-(a>>13&1)))&1))
    # The R3 host decoder and the R2 read / write / latch cadence must agree.
    r3=np.frombuffer(load(R3/'ROM-Inst16-v3',10),np.uint8)
    assert np.all((n&127)==(r3&127))
    wrap=(a&0x1C083)==0x8082  # !END#, A4=1 A3=0 A2=1, voice=2
    assert np.all((n>>7)==((a>>18)^wrap))
    # Baseline comparison includes unused inputs and both R2 RDATA values.
    for bit in (13,18):
        assert np.all(old(10)==old(10)[a^(1<<bit)])
    assert np.all((u[:]&15)[(a>>8&7)!=7]==(old(6)&15)[(a>>8&7)!=7])
    assert np.all(u[(a>>8&7)==7]==old(6)[(a>>8&7)==7])
    codes=(HERE.parents[1]/'S11A-player/native/r3_codes.h').read_text('ascii')
    words=np.array([int(v,0) for v in re.findall(r'0x[\da-fA-F]+|-1',codes.split('{')[1])])
    assert len(words)==128
    for note in range(21,109):
        k=round(440*2**((note-69)/12)*252*2**20/4e6)
        assert words[note-21 if note<66 else note-2]==k
    for digit,op in enumerate((5,6,1,2,3)):
        block=(a>>8&7)==op
        v=words[a[block]>>12]
        assert np.all((u[block]>>4)==np.where(v<0,a[block]>>4,v>>(4*digit))%16)
    print('4 x 524288 ROM addresses; R2 wave/RBIT, ALU low nibble and tone, U13 except D3, R3 U10 except D7, 128 host words OK')
    startup(n,z)

def slots(m):
    # Feed the same slot to each machine, independent of the physical channel.
    # Host selects a nonmatching local voice. No transaction is in flight.
    four,six=m.Bench('R2'),m.Bench('R3c')
    rng=Random(4216)
    controls=('OE#','ADD#','WE#','STEP2','CLK','A2','A3','A4','CY','END#','ACK')
    for i in range(16*32*16):
        c=i%6
        f=i%4
        a=16384*(c//3)+c%3
        slot,pos,vol=i%16,(i//16)%32,i//512
        phase=(pos<<15)|rng.randrange(32768)
        k=((slot>>3)<<19)|rng.randrange(1<<19)
        tone=((slot&7)<<4)|vol
        for j in range(6):
            word=tone if j==5 else ((phase>>(4*j))&15)|(((k>>(4*j))&15)<<4)
            four.mem[f+4*j]=six.mem[a+4*j]=word
        four.hostset((f+1)%4,0)
        six.hostset((c+1)%6,0)
        for t in range(42):
            if t==36: assert six.e['P15']==four.e['P15']==pos%2
            assert four.tick(False)==six.tick(),(i,t)
            assert all(four.e[p]==six.e[p] for p in controls),(i,t)
        assert four.strobes[-1]==six.strobes[-1]==(i*42+36,six.strobes[-1][1])
        assert six.strobes[-1][1]&15==vol
        new=sum((six.mem[a+4*j]&15)<<(4*j) for j in range(5))
        assert new==(phase+k)%1048576
    assert len(four.strobes)==len(six.strobes)==8192
    print('R2 vs R3c: all 16 waves x 32 positions x 16 volumes, 344064 clocks, DQ, 11 controls, U5 and phase matched')

def perturb(m):
    rng=Random(123)
    good=m.Bench('R3c')
    bad=m.Bench('R3c')
    good.mem[:]=bad.mem[:]=rng.randbytes(32768)
    # Inject arbitrary corruptions into the U4 spare output only.
    for t in range(252*100):
        d,h=rng.randrange(64),rng.randrange(64)
        for b in (good,bad):
            b.hostset(d,h)
        bad.fill=rng.randrange(256)
        assert good.tick()==bad.tick()
        bad.e['P15']=rng.randrange(2)
        assert all(good.e[net]==bad.e[net] for net in ('GROUP','STEP2','ACK','RDATA','CLK','WE#','A2','A3','A4'))
    assert good.mem==bad.mem
    changed=sum(v!=w for (_,v),(_,w) in zip(good.strobes,bad.strobes))
    assert changed>0
    print('No REQ, 25200 random input clocks incl. floating DQ and corrupted P15: SRAM, group, ACK, RDATA and U5 edges match; changed samples',changed)
    for rev in ('R3','R3a','R3c'):
        stuck=m.Bench(rev,('U12-8' if rev=='R3c' else 'U12-18',0))
        seen=set()
        for _ in range(252):
            seen.add(stuck.sa(stuck.e))
            stuck.tick(False)
        assert len(seen)==(36 if rev=='R3c' else 18)
        print(rev,'U4-19 stuck low: unique physical addresses',len(seen))

def sweep(m):
    b=m.Bench('R3c')
    expected=[0]*6
    worst=[0,0]
    for c in range(6):
        for offset in range(252):
            key=21+((offset*29+c)%88)
            v=key-21 if key<66 else key-2
            d=6+c+((v&64)>>1)
            b.hostset(d,v&63)
            for _ in range(5+(offset-b.t-5)%252): b.tick()
            assert b.t%252==offset
            for state in (1,0):
                b.hostset(d+state*64,v&63)
                for elapsed in range(1,253):
                    b.tick()
                    if b.e['ACK']==state: break
                else: raise AssertionError((c,offset,state))
                worst[state]=max(worst[state],elapsed)
                assert b.t%252==(42*(c+1))%252
                if state:
                    for _ in range(offset%43): b.tick()
            expected[c]=round(440*2**((key-69)/12)*252*2**20/4e6)
            for k in range(6):
                a=16384*(k//3)+k%3
                assert sum((b.mem[a+4*j]>>4)<<(4*j) for j in range(5))==expected[k]
    print('6 x 252 REQ phases, 88 keys per voice, no other K changed, worst ACK rise/fall in ticks',*reversed(worst))

def check(folder):
    if not __debug__: raise RuntimeError('Assertions required')
    pins=json.loads((folder/'pins.json').read_bytes())
    old=json.loads((R3A/'candidate-pins.json').read_bytes())
    assert pins=={**old,'U4-19':'NX3','U10-21':'N_GROUP','U13-17':'N7'}
    assert {p for p,n in pins.items() if n=='N_GROUP'}=={'U10-21','U12-18'}
    assert {p for p,n in pins.items() if n=='N7'}=={'U13-17','U9-18'}
    assert {p for p,n in pins.items() if n=='NX3'}=={'U4-19','U12-8'}
    assert [pins[f'U4-{p}'] for p in (1,2,8,9,25)]==['A2','END#','ROM_A4','ROM_A3','P15']
    rom={u:load(folder/'ROM',u) for u in CHANGED}
    rom[6]=load(R3/'ROM-Inst16-v3',6,KEEP6)
    ref=baseline()
    full_tables(ref,rom)
    m=pin_model({'R2':(json.loads((R2/'pins.json').read_bytes()),ref),'R3c':(pins,rom)})
    slots(m)
    perturb(m)
    m.run('R3c')
    sweep(m)

if __name__=='__main__': check(HERE)
