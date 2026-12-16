"""Reconstruct the actual nets by copper strip and jumper, emit a pin-number-driven DUT.
No substitutions from the old WSG designs. Only the SRAM/ROM primitives are shared with the RTL.
"""
from audit import audit,read,B,require,run
import json,os,subprocess,sys,csv,hashlib
from pathlib import Path
from collections import defaultdict
base=B.parent
os.chdir(base)
sys.path.insert(0,str(base))
from test_read import capture_trace,Replay,verify
from host.wsg10_ft import emit_vectors
from flash.pack import build
O=base/'build'/'stress'
suite=Path(os.environ.get('OSSCAD',r'D:\Program Files\oss-cad-suite'))
env=dict(os.environ,PATH=os.pathsep.join([str(suite/sub) for sub in ['bin','lib','lib/ivl']]+[os.environ['PATH']]))
def emit(case,release,seeded=True):
    pins=read('pins.csv');ws=read('jumpers.csv')
    _,_,_,roots=audit(pins,ws)
    nodes={k:'n'+str(i) for i,k in enumerate(sorted({roots[p['hole']] for p in pins}))}
    mapping={(p['part'],p['pin']):nodes[roots[p['hole']]] for p in pins}
    def pin(u,i):return mapping[u,str(i)]
    def vec(u,seq):return '{'+','.join(pin(u,i) for i in reversed(seq))+'}'
    def alias(name,u,seq):
        lines.append(f'wire [{len(seq)-1}:0] {name}={vec(u,seq)};')
    sv=(base/'rtl/wsg10.sv').read_text()
    lines=[sv[:sv.index('    wire [7:0] s1')], 'wire '+','.join(nodes.values())+';']
    put=lines.append
    for u,j,x in [('J5V',1,"1'b1"),('JGND',1,"1'b0"),('X1',8,'clk'),('FT','L1',"1'b1")]:
        put(f'assign {pin(u,j)}={x};')
    for i,x in enumerate(['rd_n','a0','wr_n','rst_n','cs_n'],7):put(f'assign {pin("FT","L"+str(i))}={x};')
    put('assign '+vec('FT',['R'+str(11-i) for i in range(5)])+'=d;')
    # U12 return path is kept separate at the FT terminal for bus turnaround checks.
    for i in range(8):require(pin('U12',i+2)==pin('FT','R'+str(11-i)),'read bit order',i)
    delay={}
    for row in read('../build/stress/'+case+'.csv') if case!='ideal' else []:
        if row['net'] in ('CLK','OE#'):
            require(row['first_ns']!='','no threshold',row)
            delay[row['pin']]=round(float(row['first_ns'])-float(row['start_ns']),3)
    def timed(u,i):
        key=f'{u}.{i}'
        if key not in delay:return pin(u,i)
        t=f't{u}_{i}'
        put(f'wire #{delay[key]} {t}={pin(u,i)};')
        return t
    d=[3,4,7,8,13,14,17,18];q=[2,5,6,9,12,15,16,19]
    for u in ('U0a','U0b'):
        put(f"assign #15 {vec(u,q)}=({pin(u,11)} && !{pin(u,1)})?{vec(u,d)}:8'hxx;")
    for u in ('U1A','U1B','U4A','U4B','U8A','U8B','U9','U11'):
        data,outputs=(list(range(2,10)),list(range(19,11,-1))) if u=='U11' else (d,q)
        cp=timed(u,11)
        init="=8'hff" if u.endswith('B') else "=8'h00" if u not in ('U9','U11') else ''
        put(f'reg [7:0] r{u}{init};')
        en=f'!{pin(u,1)}' if u=='U9' else '$time>4'
        # On the seeded run require a real low before the first OE# rising
        # edge. A delayed X -> 1 when FF first appears is not a read cycle.
        # Keep the unguarded startup experiment separate and visible.
        if u in ('U8A','U8B','U9'):
            put(f"reg seenLow{u}=0; always @(negedge {cp}) if({cp}===1'b0) seenLow{u}<=1;")
            if seeded:en=f"seenLow{u} && ({en})"
            else:put(f'always @(posedge {cp}) if(!seenLow{u}) $display("startup {u} first rise %0t D=%h",$time,{vec(u,data)});')
        cq='15' if u in ('U9','U11') else 'CQ'
        put(f'always @(posedge {cp}) if({en}) r{u}<=#({cq}) {vec(u,data)};')
        put(f'assign {vec(u,outputs)}=r{u};' if u=='U9' else f"assign #3 {vec(u,outputs)}={pin(u,1)}?8'hzz:r{u};")
    put(f"assign #15 read_bus=({pin('U12',19)} || {pin('U12',1)})?8'hzz:{vec('U12',list(range(18,10,-1)))};")
    addr=[12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
    dq=[13,14,15,17,18,19,20,21]
    for u,file in [('U2','host'),('U3','seq'),('U6','write'),('U7','voice')]:
        a='{'+','.join(timed(u,i) for i in addr[::-1])+'}'
        put(f'sst_read #("flash/{u}_{file}.bin",AA) {u}({a},{vec(u,dq)});')
    ram=[11,12,13,15,16,17,18,19]
    put(f"packed_ram #(RAM_NS) U5({vec('U5',[21,23,24,25])},{timed('U5',22)},{pin('U5',27)},{vec('U5',ram)});")
    for n,u,p in [('dq','U5',ram),('state','U4B',q),('cmd','U4A',q),('s2','U1B',q),('write_d','U6',dq),('result','U7',dq),('state_d','U3',dq),('cmd_d','U2',dq)]:alias(n,u,p)
    put(f"wire [3:0] slot=state[3:0]; wire oe_n={'tU8A_11' if delay else 'state[7]'},we_n=state[6],drive_n=state[5];")
    if delay:
        put("""integer logged=0;
reg [18:0] prev_addr;
always @(U6.addr) begin
 if ($time>300 && state[7] && !oe_n && !logged) begin
   $display("U6 changed before U8A edge t_ns=%0.3f slot=%h addr=%h->%h cmd=%h->%h",$realtime,slot,prev_addr,U6.addr,prev_addr[13:12],U6.addr[13:12]);
   logged=1;
 end
 prev_addr=U6.addr;
end""")
    for u,y in [('W9','wave'),('W10','volume')]:
        put(f"assign {y}={vec(u,[7,6,5,4])};")
        put(f"always @(negedge clk) if($time>300 && {vec(u,[8,9,10,11,12,13])}!==6'b0) $fatal(1,\"DAC control\");")
    put('endmodule')
    put(sv[sv.index('module sst_read'):].replace('#(35,3)',f'#(35,{release})'))
    filename=O/(case+'_'+str(release)+('' if seeded else '_startup')+'.sv')
    filename.write_text('\n'.join(lines),'ascii')
    return filename

def test(file,tb,half,aa):
    cmd=[suite/'bin/iverilog.exe','-g2012','-s',tb,'-o',O/'board.vvp',f'-P{tb}.AA={aa}']
    if tb=='read_tb':cmd.append(f'-Pread_tb.HALF={half}')
    else:cmd.extend([f'-Pwsg10_tb.BENCH={int(half==125)}',f'-Pwsg10_tb.RAM_NS={aa}'])
    subprocess.run(cmd+[file,'sim/'+tb+'.sv'],env=env,check=True)
    r=subprocess.run([suite/'bin/vvp.exe',O/'board.vvp'],env=env,capture_output=True,text=True,timeout=420)
    ok=r.returncode==0 and 'PASS' in r.stdout
    text=' '.join((r.stdout+r.stderr).splitlines()[:6])
    if ok and tb=='read_tb':
        b=bytes.fromhex(Path('build/read_out.txt').read_text())
        check=Replay(b)
        verify(check)
        require(len(b)==336 and next(check.values,None) is None,'snapshot length')
        (O/(file.stem+'_'+str(half)+'_'+str(aa)+'.hex')).write_text(b.hex(' ')+'\n')
    return f"{file.stem} {tb} half={half} AA={aa} {'PASS' if ok else 'FAIL'} {text}"

if __name__=='__main__':
    run();build()
    for f in [4000000,9216000]:emit_vectors(f)
    Path('build/read_stim.txt').write_text('\n'.join(capture_trace())+'\n','ascii')
    log=O/'board-tests.txt'
    with log.open('w',encoding='utf8') as out:
        for tb in ['wsg10_tb','read_tb']:
            result=test(emit('mid',3,seeded=False),tb,125,70)
            print(result,flush=True);print(result,file=out,flush=True)
        for case,release in [('mid',3),('heavy',3),('light',1),('heavy',1),('ideal',3)]:
            f=emit(case,release)
            for h,a in ([(125,70),(54.253,70),(54.253,55)] if case=='mid' else [(125,70)]):
                for tb in (['wsg10_tb','read_tb'] if release==3 else ['wsg10_tb']):
                    result=test(f,tb,h,a)
                    print(result,flush=True);print(result,file=out,flush=True)
    files=[B/n for n in ('pins.csv','jumpers.csv','layout.json','mb102.json','audit.py','stress.py','replay.py')]+sorted((base/'flash').glob('*.bin'))+sorted(O.glob('*.cir'))+sorted(O.glob('*.csv'))+[base/'rtl/wsg10.sv',base/'sim/read_tb.sv',base/'sim/wsg10_tb.sv',log]
    (O/'hashes.txt').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(base).as_posix()+'\n' for f in files),'utf8')
