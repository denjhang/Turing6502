"""Isolated timing experiment. Run from WSG after sim/current.py."""
from pathlib import Path
import re,sys,os,subprocess,hashlib,shutil
sys.path.insert(0,str(Path.cwd()))
from test_read import Replay,verify,capture_trace
from host.wsg10_ft import emit_vectors
out=Path('build/mark')
out.mkdir(exist_ok=True)
ph=[6,7,15,9,13,14]
seq=bytearray([239])*524288
host=bytearray(len(seq))
for a in range(len(seq)):
    slot=(a>>13)&15
    phase=a>>17
    # phase index here is OE#,MARK. E=2,6=0,7=1,F/9/D=3.
    s=(a>>8)&31
    op=0
    if a&64:s=0
    elif s in (1,2,3):
        op=s if s!=3 else 0
        s=24 if s==3 else 0
    elif a&128:
        if (a&48)==0:s=8+(a&15)
        elif phase==2 and s==8+((slot+1)&15):
            if a&32:
                op=1+((a>>4)&1)
                s=op
            elif (a&31)==16:s=3
    host[a]=s+(op<<5)+(0 if phase==0 and slot in (5,10,15) else 128)
    p=(a>>4)&15
    if a&256 and p in ph:
        j=ph.index(p)
        seq[a]=16*ph[(j+1)%6]+((a+(j==5))&15)
(out/'U3_HOST.bin').write_bytes(host)
(out/'U5_SEQ.bin').write_bytes(seq)
for f,g in [('U6_write','U8_WRITE'),('U7_voice','U12_VOICE')]:
    shutil.copyfile('flash/'+f+'.bin',out/(g+'.bin'))
from current import emit,files,nodes,net,pin,suite,env
files.update({3:'U3_HOST',5:'U5_SEQ',8:'U8_WRITE',12:'U12_VOICE'})
actual=Path('eda/MARK/WSG10.net').read_text('utf-8-sig')
assert hashlib.sha256(Path('eda/MARK/WSG10.net').read_bytes()).hexdigest()=='024bd59cce4e4fbc9254850666ea0e4b84cf087fc5d834d224b593725a3a613d'
nodes.clear()
for i,b in enumerate(re.findall(r'^\(\n(.*?)\n\)$',actual,re.M|re.S)):
    for k in b.splitlines()[1:]:nodes[k.strip()]=f'n{i}'
assert len(nodes)==407
emit_vectors(4000000)
Path('build/read_stim.txt').write_text('\n'.join(capture_trace())+'\n')
def sub(s,x,y):
    assert x in s,x
    return s.replace(x,y)
for top in ['read_tb','wsg10_tb']:
    t=Path('sim/'+top+'.sv').read_text()
    if top=='read_tb':
        t=sub(t,'posedge x.cmd[6]) if(x.cmd[5])','posedge x.cmd[4]) if(x.cmd[3:0]==8 && x.state[7:4]==7 && x.s2[4:0]==16)')
        t=sub(t,'x.state!==255','x.state!==239')
    else:
        t=sub(t,'x.state==7*16','x.state==6*16')
        t=re.sub(r'phases\[(\d)\]=\d+;',lambda m:'phases['+m[1]+']='+str(ph[int(m[1])])+';',t)
        t=sub(t,'posedge x.oe_n','posedge x.state[4]')
        t=sub(t,'x.cmd_d[7] !==','x.last_enable !==')
    (out/(top+'.sv')).write_text(t)
cases=[('wsg10_tb',16,0,0),('read_tb',0,0,0),*[('wsg10_tb',i,0,0) for i in [0,1,4,8]],('wsg10_tb',0,4,4),('wsg10_tb',4,4,4),('wsg10_tb',16,8,4)]
equal='--equal' in sys.argv
for top,skew,delta13,delta14 in (cases[:1] if equal else cases):
    for initial in ([255,239] if delta13 else [255]):
        print('U6 power-on',initial,flush=True)
        emit(skew,255,0,out.as_posix(),out/'dut.sv')
        s=sub((out/'dut.sv').read_text(),'r6=255',f'r6={initial}')
        s=s.replace('endmodule',"""reg [18:0] old_addr;
    always @(rom8.addr) begin
     if ($time>200 && state[7:4]==7 && !cp9)
       $display("before U9 at %0d ns U8 address %h -> %h XOR %h",$time,old_addr,rom8.addr,old_addr^rom8.addr);
     old_addr=rom8.addr;
    end
    endmodule""",1)
        s=sub(s,'always @(posedge '+pin(13,11)+') if($time>4) r13',f'wire #{delta13} cp13={pin(13,11)}; always @(posedge cp13) if($time>4) r13')
        s=sub(s,'edge377 latch14('+pin(14,11)+',',f'wire #{delta14} cp14={pin(14,11)}; reg last_enable; always @(posedge cp14) last_enable<={pin(14,1)}; edge377 latch14(cp14,')
        if equal:
            s=sub(s,"assign q=(addr===settled)?data:8'hxx;", "assign q=((addr===settled) || (rom[addr]===data))?data:8'hxx;")
        (out/'dut.sv').write_text(s)
        exe=out/'mark.vvp'
        subprocess.run([suite/'bin/iverilog.exe','-g2012','-s',top,*(['-Pwsg10_tb.BENCH=1'] if top=='wsg10_tb' else []),'-o',exe,out/'dut.sv',out/(top+'.sv')],env=env,check=True)
        r=subprocess.run([suite/'bin/vvp.exe',exe],env=env,capture_output=True,text=True,timeout=120)
        print(top,skew,delta13,delta14,r.stdout,r.stderr,flush=True)
        if top=='read_tb' and r.returncode==0:
            t=Replay(bytes.fromhex(Path('build/read_out.txt').read_text()))
            verify(t)
            assert t.rows==capture_trace()
        if r.returncode and skew==0 and not delta13:sys.exit(1)
