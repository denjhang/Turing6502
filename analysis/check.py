"""Run in a VS x64 developer command prompt, from any directory. No hardware required."""
from pathlib import Path
import csv, hashlib, os, subprocess, re, tempfile, zipfile, struct
root=Path(__file__).resolve().parents[1]
os.chdir(root)
out=root/'analysis'
def sha(data):return hashlib.sha256(data).hexdigest()
def verify_archives():
    rows=list(csv.DictReader(open('manifest.csv',encoding='utf-8-sig')))
    assert len(rows)==7
    for r in rows:
        p=Path(r['local_path'])
        assert sha(p.read_bytes())==r['sha256']
        with zipfile.ZipFile(p) as z:
            assert z.comment.decode()==r['commit']
            for i in z.infolist():
                if i.is_dir():continue
                q=Path('src')/i.filename
                assert z.read(i)==q.read_bytes()
                if q.suffix=='.zip':
                    with zipfile.ZipFile(q) as inner:
                        for j in inner.infolist():
                            if not j.is_dir():assert inner.read(j)==(Path('projects')/q.parent.name/j.filename).read_bytes()
    print('Archives and extracted files verified:',len(rows),sum(int(r['bytes']) for r in rows),'bytes')
def run(key,source,code=None,rc=0):
    d=temp/key
    d.mkdir()
    if code is not None:
        source=d/'test.cpp'
        source.write_text(code,encoding='utf8')
    cmd=['cl','/nologo','/EHsc','/std:c++17','/utf-8','/Fe:test.exe',str(source.resolve())]
    r=subprocess.run(cmd,cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError(r.stdout.decode('gb18030','replace'))
    r=subprocess.run([str(d/'test.exe')],cwd=d,capture_output=True,timeout=30)
    assert r.returncode==rc,(key,r.returncode,r.stderr[:150])
    return d,(r.stdout+r.stderr).decode('ascii','replace')
def sap1():
    source=next(Path('projects').rglob('TSAP1.cpp'))
    d,txt=run('TSAP1',source,rc=1)
    vals=list(map(int,re.findall(r'Output = (\d+)',txt)))
    print('TuringSAP1 original 10000 steps, exit 1, outputs',len(vals),vals[:27])
    for i in range(8):
        name='TuringSAP_ROM'+str(i)
        b=(d/name).read_bytes()
        ref=(source.parent/name).read_bytes()
        print(name,len(b),sha(b),'matches supplied',b==ref)
    extra=r'''
int main(){
    GenerateRuleBook();
    int wrongadd=0,wrongsub=0;
    for (int a=0;a<256;a++)
        for (int b=0;b<256;b++){
            int next=ruleBook[RULE_ADD8+b][a].next;
            wrongadd+=next!=RULE_SETFLAGS+(((a+b)&255)==0?2:0)+((a+b)>255);
        }
    for (int b=0;b<256;b++)
        wrongsub+=ruleBook[RULE_SUB+17][b].next!=RULE_ADD8+((-b)&255);
    printf("ADD wrong next state %d/65536, SUB wrong dispatch %d/256, ADD(255,1) -> %d, SUB operand 1 -> %d\n",wrongadd,wrongsub,ruleBook[RULE_ADD8+1][255].next,ruleBook[RULE_SUB+17][1].next);
}'''
    s=source.read_text().replace('int main()', 'int demo()')
    print(run('TSAP1-audit',None,s+extra)[1].strip())
    fixed=s.replace('2 * zero + carry','zero + carry').replace('RULE_ADD8 + ((i^0xff)+1)&0xff','RULE_ADD8 + (((i^0xff)+1)&0xff)')
    print('Temporary expression-only comparison:',run('TSAP1-check',None,fixed+extra)[1].strip())
def video():
    def unswizzle(v):return sum(((v>>(i//2+8*(i%2)))&1)<<i for i in range(16))
    zx=Path('projects/ZX-Spectrum-No-ULA-main')
    cli=zx/'VideoFSA/VideoFSA/VideoFSA.cpp'
    d,_=run('ZX-console',cli)
    ref=(d/'VideoFSA.bin').read_bytes()
    print('ZX console',len(ref),sha(ref))
    for key,p in [('ZX-display',zx/'VideoFSADisplay/VideoFSA/VideoFSA.cpp'),('ZX-root',Path('src/ZX-Spectrum-No-ULA-main/VideoFSA.cpp')),('VIC20',next(Path('projects/VIC20-main').rglob('VideoFSA.cpp')))]:
        s=p.read_text()
        core='#include <cstdio>\n'+s[s.index('#define MAX_LOADSTRING'):s.index('// Global Variables:')]+'\nint main(){\n'+s[s.index('    for (int i = 0; i < EPROMSIZE;'):s.index('// Initialize global strings')]+'\n}'
        d,_=run(key,None,core)
        if key=='VIC20':
            low=(d/'VideoFSALow.bin').read_bytes()
            high=(d/'VideoFSAHigh.bin').read_bytes()
            print('VIC20 supplied low/high match',low==(p.parent/'VideoFSALow.bin').read_bytes(),high==(p.parent/'VideoFSAHigh.bin').read_bytes())
            b=bytearray(131072)
            b[::2],b[1::2]=low,high
            print('VIC20 interleaved equals separate supplied VideoFSA.bin',b==(p.parent/'VideoFSA.bin').read_bytes())
            words=list(struct.unpack('<65536H',b))
            old=struct.unpack('<65536H',(p.parent/'VideoFSA.bin').read_bytes())
            print('VIC20 after undoing the data pin permutation',sum(unswizzle(v)!=w for v,w in zip(old,words)),'mismatched words')
            target=32*525
        else:
            b=(d/'VideoFSA.bin').read_bytes()
            print(key,'matches console',b==ref)
            words=[unswizzle(v) for v in struct.unpack('<65536H',b)]
            target=57*525
        addr=0
        states=set()
        while addr not in states:
            states.add(addr)
            addr=words[addr]
        print(key,'unique states',len(states),'expected',target,'returns to',addr)
    source=Path('src/Turing6502-main/CompositeFSA.cpp').read_text()
    source=source.replace('#include "CompositeVideo.h"','#define ROMSIZE 65536')
    d,_=run('AppleComposite',None,source+'\nint main(){ GenerateCompositeFSA(); }\n')
    raw=(d/'Composite322.ROM').read_bytes()
    states=set()
    addr=0
    words=struct.unpack('<65536H',raw)
    while addr not in states:
        states.add(addr)
        addr=unswizzle(words[addr])
    print('Apple composite with assumed ROMSIZE=65536',len(raw),'bytes',len(states),'unique states, expected',65*262,'returns to',addr)
def sap6502():
    s=Path('src/SAP6502-main/CPU_V3.cpp').read_text(errors='replace')
    core=s[s.index('#define ALU'):s.index('#include "CPU/cpu6502.h"')]
    core=core[:core.index('int\tExecuteSAP6502')]+core[core.index('int\tExecuteSAP6502'):].split('return cycles;')[0]+'return cycles;\n}\n'
    core=re.sub(r'#define\s+WRITEEPROM\s+0','#define WRITEEPROM 1',core)
    core=core.replace('_READ_WITH_IO_F8xx','mem[address]').replace('_WRITE_WITH_IO_F8xx(value)','mem[address]=(value)')
    pre='#include <cstdio>\nusing ULONG=unsigned long;\nunsigned char mem[65536];\nstruct {int pc,ps,a,x,y,sp;} regs;\n'
    main=r'''
int main(){
    ProgramControlROM();
    unsigned char prog[]={0xa9,0x2a,0x18,0x69,0x08,0x85,0x10};
    for(int i=0;i<7;i++)mem[0x200+i]=prog[i];
    regs.pc=0x200;
    for(int i=0;i<4;i++)ExecuteSAP6502(0);
    printf("LDA #42, CLC, ADC #8, STA $10 -> RAM[$10]=%d, PC=%04X\n",mem[0x10],regs.pc);
    for(int op: {0x58,0xb8,0,0x40}){
        regs.pc=0x300; regs.ps=0x46; mem[0x300]=op;
        int cycles=ExecuteSAP6502(0);
        printf("op=%02X P=46 -> %02X PC=%04X cycles=%d\n",op,regs.ps,regs.pc,cycles);
    }
    int count=0;
    for(int op=0;op<256;op++){
        if((g_controlROM[256+op] & (PCCLOCKLO|PCCLOCKHI))==(PCCLOCKLO|PCCLOCKHI))count++;
    }
    printf("PC clocks asserted both on fetch and step 1, flag bank 0: %d opcodes\n",count);
}'''
    print('SAP6502 V3 explicit cases',len(re.findall(r'^\s*case 0x',core[core.index('ProgramControlROM()'):core.index('ProgramRESET ();')],re.M)))
    d,txt=run('SAP6502',None,'#include <initializer_list>\n'+pre+core+main)
    print('\n'.join(l for l in txt.splitlines() if l))
    for p in sorted(d.glob('*.bin')):print(p.name,p.stat().st_size,sha(p.read_bytes()))
if __name__=='__main__':
    verify_archives()
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        temp=Path(tmp)
        sap1()
        video()
        sap6502()
