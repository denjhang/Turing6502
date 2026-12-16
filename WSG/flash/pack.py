"""Build the four SST39SF040s for WSG10. No device access."""
from pathlib import Path
import hashlib, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import load_proms, check
HERE=Path('flash')
N=1<<19
PH=(7,6,14,8,12,15) # SRAM OE#, WE#, register OE#, marker

def build():
    wave,ctl=load_proms()
    # Derive each operation from the normal page of the original 3M.
    events=[]
    for slot in range(16):
        a,b,c,d=ctl[64+4*slot:68+4*slot]
        check((a,b,c,d) in [(7,15,14,13),(15,15,14,13),(15,15,15,11)], 'unknown 3M')
        events.append((a==7,c==14,d==11))
    check([i for i,e in enumerate(events) if e[2]]==[5,10,15],'DAC schedule')
    check(all(ctl[h]==(13 if h%4==1 else 15) for h in range(64)),'3M host page')

    seq=bytearray([255])*N
    for a in range(N):
        state=a&255
        run=(a>>8)&1
        dest=(a>>9)&15
        armed=(a>>13)&1
        special=(a>>14)&15==1
        step=(a>>18)&1
        phase,slot=divmod(state,16)
        if phase in PH:
            i=PH.index(phase)
            seq[a]=PH[(i+1)%6]*16+(slot+(i==5))%16
            if not run and state==255:
                seq[a]=(112 if step else 112+dest) if special and armed else 255
            elif not run and special and not step and phase==14:
                seq[a]=255  # parked read: 7 -> 6 -> E -> FF, no write
    host=bytearray(N)
    alu=bytearray(N)
    voice=bytearray([255])*N
    for a in range(N):
        # Inputs from U1, feedback from U4, slot, marker, OE#.
        dest=(a>>8)&15
        armed=(a>>12)&1
        cmd=0
        if a&0xc0==0:
            if not (a&32) and (a&16):
                if a&1: # consume a one-shot step even if held low
                    armed=0
                elif armed and dest==(a>>13)&15 and (a>>17)==1:
                    cmd,armed=3,0 # U11 latches the actual SRAM bus on CMD6
            elif not (a&32):
                dest,armed=a&15,1
            elif armed and dest==(a>>13)&15 and (a>>17)==1:
                cmd=2 if a&16 else 1
                armed=0
        host[a]=dest+(armed<<4)+(cmd<<5)

        # Packed K and L. Writes commit after the current slot's calculation.
        k,l,d,op,carry,slot=a&15,a>>4&15,a>>8&15,a>>12&3,a>>14&1,a>>15
        clear,add,sample=events[slot]
        if add: k=(k+l+(0 if clear else carry))&15
        if op==1: k=d
        if op==2: l=d
        alu[a]=k+16*l

        if a<0x40000:
            k,l,phase,carry,slot=a&15,a>>4&15,a>>8&31,a>>13&1,a>>14
            clear,add,sample=events[slot]
            # D5 = active-low DAC enable. D4 = carry. D3..0 = sum or waveform.
            if sample: voice[a]=wave[(k&7)*32+phase]
            else: voice[a]=32+k+l+(0 if clear else carry)
    hashes=[]
    for name,data in [('U2_host',host),('U3_seq',seq),('U6_write',alu),('U7_voice',voice)]:
        fn=HERE/(name+'.bin')
        check(len(data)==N,'size')
        fn.write_bytes(data)
        check(fn.read_bytes()==data,'disk mismatch')
        hashes.append(hashlib.sha256(data).hexdigest()+'  '+fn.name)
    (HERE/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n','ascii')
    print(*hashes,sep='\n')

if __name__=='__main__': build()
