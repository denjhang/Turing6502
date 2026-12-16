"""Isolated timing experiment. Run from WSG after sim/current.py."""
from pathlib import Path
import re,sys,os,subprocess,hashlib,shutil
sys.path.insert(0,str(Path.cwd()))
from test_read import Replay,verify,capture_trace
from host.wsg10_ft import emit_vectors
out=Path('build/markcarry')
out.mkdir(exist_ok=True)
ph=[6,7,15,9,13,14]
for path in Path('eda/MARK/ROM').glob('*.bin'):
    data=bytearray(path.read_bytes())
    if path.stem=='U3_HOST':
        for a in range(len(data)):
            data[a]=(data[a]&127)|(0 if a>>17==3 and (a>>13)&15 in (5,10,15) else 128)
            op=(data[a]>>5)&3
            assert op!=3
            data[a]=(data[a]&159)|(32 if op else 0)
    if path.stem=='U8_WRITE':
        old=bytes(data)
        for a in range(len(data)):
            op=1+((a>>13)&1) if a&4096 else 0
            data[a]=old[(a&~12288)|(op<<12)]
    if path.stem=='U12_VOICE':
        for a in range(1<<18):
            if a>>14 not in (5,10,15):
                data[a]=(data[a]&31)|((a>>7)&32)
    (out/path.name).write_bytes(data)
from current import v,emit,files,nodes,net,pin,suite,env
files.update({3:'U3_HOST',5:'U5_SEQ',8:'U8_WRITE',12:'U12_VOICE'})
for f in files.values():
    assert (out/(f+'.bin')).read_bytes()==Path('eda/Carry/ROM/'+f+'.bin').read_bytes()
subprocess.run([sys.executable,'eda/Carry/verify.py'],check=True)
actual=Path('eda/Carry/WSG10.net').read_text('utf-8-sig')
nodes.clear()
for i,b in enumerate(re.findall(r'^\(\n(.*?)\n\)$',actual,re.M|re.S)):
    for k in b.splitlines()[1:]:nodes[k.strip()]=f'n{i}'
nodes['U3-20']='nc320'
assert pin(14,12)==pin(3,21) and pin(14,13)==pin(6,16)
(out/'read_stim.txt').write_text('\n'.join(capture_trace())+'\n')
def sub(s,x,y):
    assert x in s,x
    return s.replace(x,y)
for top in ['read_tb','wsg10_tb']:
    t=Path('sim/'+top+'.sv').read_text()
    if top=='read_tb':
        t=sub(t,'x.cmd!==0',"(x.cmd & 8'hbf)!==0")
        t=sub(t,'posedge x.cmd[6]) if(x.cmd[5])','posedge x.cmd[4]) if(x.cmd[3:0]==8 && x.state[7:4]==7 && x.s2[4:0]==16)')
        t=sub(t,'x.state!==255','x.state!==239')
    else:
        t=sub(t,'x.state==7*16','x.state==6*16')
        t=re.sub(r'phases\[(\d)\]=\d+;',lambda m:'phases['+m[1]+']='+str(ph[int(m[1])])+';',t)
        t=sub(t,'posedge x.oe_n','posedge x.state[4]')
        t=t[:t.index('        if(x.cmd_d')] + t[t.index('        if(x.slot'):]
        t=sub(t,'applied=x.cmd[6:5]',"applied=x.cmd[5] ? {x.s2[4],~x.s2[4]} : 2'b00")
        t=sub(t,'#25;','#650;')
    t=t.replace('build/read_',out.as_posix()+'/read_')
    (out/(top+'.sv')).write_text(t)

for top,extra,aa,skew,late,fail in [
 ('wsg10_tb',16,70,16,0,''),('read_tb',16,70,16,0,''),('wsg10_tb',16,70,0,16,''),('wsg10_tb',16,70,0,0,''),('wsg10_tb',16,70,0,16,'setup slot')]:
    dut=out/'dut.sv'
    emit(skew,255,0,'eda/Carry/ROM',dut,shared=True)
    s=dut.read_text()
    # EF starts with MARK low. FF produces an artificial delayed X->1 edge.
    if late and not fail: s=sub(s,'r6=255','r6=239')

    s=sub(s,'U3_HOST.bin",AA)',f'U3_HOST.bin",{aa})')
    s=sub(s,'always @(posedge '+pin(13,11)+') if($time>4) r13',f'wire #{late} cp13={pin(6,12)}; always @(posedge cp13) if($time>4) r13')
    model=f"""wire [7:0] db={v(14,range(11,3,-1))};
    wire #{extra} sel={pin(14,12)}; wire gate={pin(14,13)};
    """+"""
    realtime wbchange=0;
    always @(write_d) wbchange=$realtime;
    always @(posedge cp9) if($time>3000 && rst_n && state[7:4]==7 &&
      (^write_d===1'bx || $realtime-wbchange<6))
      $fatal(1,"bad WB at U9");
    reg [7:0] held;
    always @(*) if(!gate && !sel) held<=db;
    assign dac=held;
    realtime changed=0, data_time=0, closed=0, opened=0, mcs=9999, md=9999;
    integer count=0;
    always @(sel) begin
      changed=$realtime;
      if($time>3000 && !gate) $fatal(1,"CS unstable during WR");
    end
    always @(db) begin
      data_time=$realtime;
      if($time>3000 && ((!gate && !sel) || $realtime-closed<10)) $fatal(1,"data hold");
    end
    always @(negedge gate) if($time>3000) begin
      if(sel!==!((slot==5 || slot==10 || slot==15))) $fatal(1,"select error");
      if(!sel) begin
        opened=$realtime;
        if(^db===1'bx) $fatal(1,"unknown data");
        if(opened-changed<mcs) mcs=opened-changed;
        if(mcs<40) $fatal(1,"CS setup %f",mcs);
      end
    end
    always @(posedge gate) if($time>3000 && !sel) begin
      closed=$realtime;
      count=count+1;
      if(closed-data_time<md) md=closed-data_time;
      if(md<25 || closed-opened<40) $fatal(1,"data setup or pulse");
    end
    final $display("windows=%d minCS=%f minData=%f",count,mcs,md);
    """
    dut.write_text(s.replace('endmodule',model+'\nendmodule',1))
    exe=out/'test.vvp'
    bench=out/(top+'.sv')
    if top=='wsg10_tb' and skew==16:
        t=bench.read_text().replace('if(!BENCH) begin','begin').replace('12011','30011').replace('send(i,0,20000)','send(i,0,30000)').replace('#355000','#850000').replace('(BENCH ? 57 : 614)','614')
        bench=out/'full.sv'
        bench.write_text(t)
    subprocess.run([suite/'bin/iverilog.exe','-g2012','-s',top,*(['-Pwsg10_tb.BENCH=1'] if top=='wsg10_tb' else []),'-o',exe,dut,bench],env=env,check=True)
    r=subprocess.run([suite/'bin/vvp.exe',exe],env=env,capture_output=True,text=True,timeout=120)
    print('expected failure:',fail or 'none','late',late,top,'extra',extra,'U3',aa,'skew',skew,r.stdout,r.stderr,flush=True)
    assert bool(r.returncode)==bool(fail) and fail in r.stdout
    if top=='read_tb':
        t=Replay(bytes.fromhex((out/'read_out.txt').read_text()))
        verify(t)
        assert t.rows==capture_trace()
