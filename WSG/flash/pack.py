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
        rst_n=(a>>8)&1
        phase,slot=divmod(state,16)
        if phase in PH:
            i=PH.index(phase)
            seq[a]=PH[(i+1)%6]*16+(slot+(i==5))%16
        if not rst_n: seq[a]=255  # /RST forces idle; FF advances to slot 0 on release
    host=bytearray(N)
    alu=bytearray(N)
    voice=bytearray([255])*N
    for a in range(N):
        # Inputs from U1, feedback from U4, slot, marker, OE#.
        dest=(a>>8)&15
        armed=(a>>12)&1
        cmd=0
        if a&64: # deselect cancels any unfinished address, including reset
            dest=armed=0
        elif a&128:
            if not a&32:
                if not a&16: dest,armed=a&15,1
                elif (a&15)==0 and armed and dest==(a>>13)&15 and (a>>17)==1:
                    cmd,armed=3,0 # only 0x10 requests a read
            elif armed and dest==(a>>13)&15 and (a>>17)==1:
                cmd,armed=(2 if a&16 else 1),0
        host[a]=dest+(armed<<4)+(cmd<<5)+(0 if events[(a>>13)&15][2] else 128)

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
            # U3 DQ7 enables U14. U12 supplies the full product on sample slots.
            if sample: voice[a]=wave[(k&7)*32+phase]*l
            else: voice[a]=32+k+l+(0 if clear else carry)
    # Exhaustive pin-level reset contract, including former debug addresses.
    for a in range(N):
        if not a&256: check(seq[a]==255,'reset escape')
        else: check(seq[a]==seq[256+(a&255)],'external sequencer opcode')
        if a&64: check((host[a]&127)==0,'deselect did not cancel command')
        if a&255 in (17,145): check((host[a]>>5)&3==0,'obsolete opcode')
    check(seq[511]==112,'restart slot')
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
