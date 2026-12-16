"""Drive WSG10 with Python-generated pin states and check actual U11 read bytes."""
from pathlib import Path
import os, argparse, subprocess
from host.wsg10_ft import Port, transaction, init_regs, packet, verify,compare
from run import OUT
from flash.pack import build

class Replay(Port):
    def __init__(self,values):
        self.values=iter(values)
        self.rows=[]
    def pins(self,lo,hi,mask=255,reading=False):
        b=packet(lo,hi,mask,reading)
        delay=28300 if lo&32 and not lo&128 else 1300
        self.rows.append(f'{b[1]:02X} {b[4]:02X} {b[5]:02X} {delay}')
        return next(self.values) if reading else hi

def capture_trace():
    # Dummy values select a deterministic command itinerary only.
    inc=[15,1,0,9,3,0,1,12,8,7,0,13,15,12,10,0]
    dummy=[(7*i+3)&15 for i in range(16)]
    phase=bytes(v*16 for v in inc)
    dummy+=list(phase)*2
    trial=Replay(v for x in dummy for v in (x,x,x))
    import contextlib,io
    with contextlib.redirect_stdout(io.StringIO()):
        verify(trial)
    return trial.rows

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--suite',type=Path,default=Path(r'D:\Program Files\oss-cad-suite'))
    args=p.parse_args()
    build()
    trace=capture_trace()
    (OUT/'read_stim.txt').write_text('\n'.join(trace)+'\n','ascii')
    env=dict(os.environ,PATH=os.pathsep.join([str(args.suite/sub) for sub in
             ['bin','lib','lib/ivl']]+[os.environ['PATH']]))
    logs=[]
    for half,aa in [(125,70),(54.253,70),(54.253,55)]:
        exe=OUT/'read.vvp'
        subprocess.run([args.suite/'bin/iverilog.exe','-g2012','-Wall','-s','read_tb',
           f'-Pread_tb.AA={aa}',f'-Pread_tb.HALF={half}','-o',exe,
           'rtl/wsg10.sv','sim/read_tb.sv'],env=env,check=True)
        result=subprocess.run([args.suite/'bin/vvp.exe',exe],env=env,capture_output=True,text=True,timeout=120)
        print(result.stdout)
        result.check_returncode()
        assert 'PASS readback' in result.stdout
        data=bytes.fromhex((OUT/'read_out.txt').read_text())
        port=Replay(data)
        verify(port)
        if half==125:
            (OUT/'read_4m.hex').write_text(data.hex(' ')+'\n','ascii')
        assert port.rows==trace and next(port.values,None) is None
        bad=bytearray(data)
        bad[-48:-45]=bytes([bad[-48]^16])*3
        try:verify(Replay(bad))
        except ValueError as e:
            assert 'frequency RAM mismatch' in str(e)
            logs.append(f'AA={aa} half_ns={half} {result.stdout.splitlines()[0]} fault rejected: {e}')
        else:raise AssertionError('wrong frequency accepted')
    (OUT/'read_verified.txt').write_text('\n'.join(logs)+'\n','ascii')
