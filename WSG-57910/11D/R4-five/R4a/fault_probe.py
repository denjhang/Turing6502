"""Offline R4a failure controls. No USB access. Seed from the actual stale 30-byte image."""
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import five

def sample():
    f=HERE.parent/'runs/20261228-012132-r4a-observe.jsonl'
    obs=[json.loads(s)['hex'] for s in f.read_text(encoding='utf8').splitlines() if '"hex"' in s]
    assert len(obs)==3 and obs[0]==obs[1]==obs[2]
    return b''.join(bytes.fromhex(line) for line in obs[0])

def main():
    spec=spec_from_file_location('digital', HERE.parents[1]/'R3b/audit.py')
    m=module_from_spec(spec)
    spec.loader.exec_module(m)
    oldpins=json.loads((five.R3C/'pins.json').read_bytes())
    newpins=json.loads((HERE/'pins.json').read_bytes())
    rom=five.reference()
    rom[10]=next((HERE.parent/'candidate').glob('U10_*.bin')).read_bytes()
    rom[6]=next((HERE.parent/'candidate').glob('U6_*.bin')).read_bytes()
    new=rom.copy()
    for index in [4,6]:
        new[index]=next((HERE/'ROM').glob(f'U{index}_*.bin')).read_bytes()
    seed=sample()
    indices=[five.addr(c,j) for c in range(5) for j in range(6)]
    def probe(name, pins, images, fault=None, hold=False):
        m.inputs=lambda rev:(pins,images)
        b=m.Bench('R4a',fault)
        for i,v in zip(indices,seed):b.mem[i]=v
        def data():return bytes(b.mem[i] for i in indices)
        if hold:
            # Optional limiting case for missing U6: ideal charge retention
            # until the next driven byte. The actual breadboard may differ.
            base_tick=b.tick
            def tick(check=False):
                value=base_tick(False)
                if value is not None:b.fill=value
                return value
            b.tick=tick
        for i in range(210): b.tick(False)
        n=sum(v!=w for v,w in zip(data(),seed))
        try:
            for c in range(5):b.tx(c,0,0,False)
            for c in range(5):
                for j,v in enumerate((25,3,18,85,64)):b.tx(c,2+j%3,v,False)
            for _ in range(210):b.tick(False)
            d=data()
            k=[sum((d[c*6+j]>>4)<<(4*j) for j in range(5)) for c in range(5)]
            tone=bytes(sum(b.tx(c,4,120+bit,False)<<bit for bit in range(8)) for c in range(5))
            print(f'{name:29} {n:2}   {sum(a==v for a,v in zip(seed,d)):2}/30     {sum(x==0 for x in k)}/5      {d[5::6].hex()}    {tone.hex()}')
        except (AssertionError,TimeoutError) as e:
            print(f'{name:29} {n:2}   {type(e).__name__}')
    print('Initial memory = observed stale R4a bytes. Last column uses modelled serial read commands.')
    print('Condition                      d1   held     k0      SRAM tones    serial tones')
    probe('R4 baseline',oldpins,rom)
    probe('R4a nominal',newpins,new)
    probe('U4-30 still GROUP',oldpins,new)
    probe('R4a old U6',newpins,{**new,6:rom[6]})
    probe('R4a old U4',newpins,{**new,4:rom[4]})
    for p,v in [('U4-30',0),('U4-30',1),('U2-27',1),('U13-2',1),('U6-22',1),('U6-24',1),('U6-25',1),('U2-20',1)]:
        probe(f'{p} stuck {v}',newpins,new,(p,v))
    probe('U6 off, ideal data retention',newpins,new,('U6-22',1),True)
    print('d1 = bytes changed in 210 clocks before commands. Floating bus model is zero except last case.')
    print('A match does not identify a physical pin. Separate read-path errors, delays and power not modelled.')

if __name__=='__main__':main()
