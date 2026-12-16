"""Run from WSG after test_read.py and test_wsg10.py."""
from pathlib import Path
import re, os, sys, subprocess, math
sys.path.insert(0,str(Path.cwd()))
from test_read import Replay,verify,capture_trace
base=Path('eda/Bench-Analog')
net=(base/'WSG10.net').read_text('utf-8-sig')
nodes={}
for i,b in enumerate(re.findall(r'^\(\n(.*?)\n\)$',net,re.M|re.S)):
    for k in b.splitlines()[1:]:
        assert k.strip() not in nodes
        nodes[k.strip()]=f'n{i}'
assert len(nodes)==407
def pin(u,i):return nodes[f'U{u}-{i}']
def v(u,ids):return '{'+','.join(pin(u,i) for i in reversed(ids))+'}'
files={3:'U2_host',5:'U3_seq',8:'U6_write',12:'U7_voice'}
def emit(skew,seed,hold=0,folder='flash',target='build/current.sv',shared=False):
    sv=Path('rtl/wsg10.sv').read_text()
    for i in (() if shared else (16,19)):nodes[f'U13-{i}']=f'nc{i}'
    a=[sv[sv.index(chr(96)+'timescale'):sv.index('    wire [7:0] s2')],'wire '+','.join(sorted(set(nodes.values())))+';']
    put=a.append
    for k,x in [('J5V-1',"1'b1"),('JGND-1',"1'b0"),('X1-8','clk'),('U1-1',"1'b1")]:
        put(f'assign {nodes[k]}={x};')
    for i,x in enumerate(('rd_n','a0','wr_n','rst_n','cs_n'),7):put(f'assign {pin(1,i)}={x};')
    put(f'assign {v(1,range(12,17))}=d;')
    for i in range(8):assert pin(11,2+i)==pin(1,12+i)
    put(f"assign #15 read_bus=({pin(11,19)} || {pin(11,1)})?8'hzz:{v(11,range(18,10,-1))};")
    d=[3,4,7,8,13,14,17,18]
    q=[2,5,6,9,12,15,16,19]
    for u,val in [(2,0),(4,0),(6,255),(9,0),(10,0),(13,seed)]:
        cp=pin(u,11)
        if u==9:
            put(f'wire #{skew} cp9={cp};')
            cp='cp9'
        put(f"reg [7:0] r{u}={val}; always @(posedge {cp}) if($time>4) r{u}<=#(CQ) {v(u,d)};")
        put(f"assign #3 {v(u,q)}={pin(u,1)}?8'hzz:r{u};")
    if not shared: put(f'edge377 latch14({pin(14,11)},{pin(14,1)},{v(14,d)},{v(14,q)});')
    if not shared: put(f'assign dac={v(15,range(11,3,-1))};')
    addr=[12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
    data=[13,14,15,17,18,19,20,21]
    for u,f in files.items():
        assert pin(u,22)==pin(u,24)==nodes['JGND-1'] and pin(u,31)==nodes['J5V-1']
        put(f'sst_read #("{folder}/{f}.bin",AA) rom{u}({v(u,addr)},{v(u,data)});')
    ram=[11,12,13,15,16,17,18,19]
    assert all(pin(7,i)==nodes['JGND-1'] for i in [*range(1,11),20,26])
    put(f"packed_ram #(RAM_NS) U5({v(7,[21,23,24,25])},{pin(7,22)},{pin(7,27)},{v(7,ram)});")
    for name,u,ids in [('state',6,q),('cmd',4,q),('s2',2,q),('result',12,data),('write_d',8,data),('dq',7,ram),('cmd_d',3,data),('state_d',5,data)]:
        put(f'wire [7:0] {name}={v(u,ids)};')
    put('wire [3:0] slot=state[3:0];wire oe_n=state[7],we_n=state[6],drive_n=state[5];')
    primitives=sv[sv.index('module edge377'):]
    if hold:
        primitives=primitives.replace('assign q=(addr===settled)?data:8\'hxx;',
            f"wire [18:0] prior; assign #({hold}) prior=addr;\n    assign q=(prior===settled)?data:8'hxx;")
    put('endmodule\n'+primitives)
    Path(target).write_text('\n'.join(a))
suite=Path(os.getenv('OSSCAD',r'D:\Program Files\oss-cad-suite'))
env=dict(os.environ,PATH=os.pathsep.join([str(suite/s) for s in ['bin','lib','lib/ivl']]+[os.environ['PATH']]))
if __name__=='__main__':
    for top,delay,seed,hold in [('read_tb',0,255,0),('wsg10_tb',0,255,0),('wsg10_tb',0,0,0),
            ('wsg10_tb',1,255,0),('wsg10_tb',4,255,0),('wsg10_tb',1,255,3),('wsg10_tb',4,255,3)]:
        emit(delay,seed,hold)
        print(top,'U9 delay ns',delay,'U13 initial',seed,'assumed ROM hold ns',hold,flush=True)
        exe='build/current.vvp'
        subprocess.run([suite/'bin/iverilog.exe','-g2012','-s',top,*(['-Pwsg10_tb.BENCH=1'] if top=='wsg10_tb' else []),'-o',exe,'build/current.sv',f'sim/{top}.sv'],env=env,check=True)
        r=subprocess.run([suite/'bin/vvp.exe',exe],env=env,capture_output=True,text=True,timeout=120)
        print(r.stdout,r.stderr,flush=True)
        if not delay:
            r.check_returncode()
            assert 'PASS' in r.stdout
        if top=='read_tb':
            t=Replay(bytes.fromhex(Path('build/read_out.txt').read_text()))
            verify(t)
            assert t.rows==capture_trace() and next(t.values,None) is None
    emit(0,255)
    def val(k):
        s=re.search(r'^\[\n'+k+r'\n[^\n]*\n(\S+)',net,re.M)[1]
        return float(s[:-1])*dict(k=1e3,u=1e-6,n=1e-9)[s[-1]]
    r1,r2,r3,r4,c17,c18,c19=map(val,'R1 R2 R3 R4 C17 C18 C19'.split())
    tau=c17/(1/r1+1/r2)
    print('MID tau',tau,'1.2s',5*r2/(r1+r2)*(1-math.exp(-1.2/tau)))
    for load in [10000,100000]:
        rl=1/(1/r4+1/load)
        for f in [20,440,10000,4000000/96,125000]:
            s=2j*math.pi*f
            z=rl+1/(s*c19)
            h=rl/z/(1+r3*(s*c18+1/z))
            print(load,f,round(20*math.log10(abs(h)),3),'dB')
