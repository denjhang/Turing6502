"""Offline test against the raw Pac-Man PROMs. Does not operate a programmer."""
import argparse, os, subprocess
from pathlib import Path
from flash.pack import build
from run import OUT
from host.wsg10_ft import emit_vectors

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--suite',type=Path,default=Path(r'D:\Program Files\oss-cad-suite'))
    parser.add_argument('--vcd',action='store_true')
    parser.add_argument('--bench-only',action='store_true')
    args=parser.parse_args()
    build()
    assert emit_vectors()==570
    assert emit_vectors(4000000)==570
    env=dict(os.environ,PATH=os.pathsep.join([str(args.suite/sub)
        for sub in ['bin','lib','lib/ivl']]+[os.environ['PATH']]))
    logs=[]
    for speed,bench in ([(70,1)] if args.bench_only else [(70,1),(70,0),(55,0)]):
        exe=OUT/'wsg10.vvp'
        subprocess.run([args.suite/'bin/iverilog.exe','-g2012','-Wall','-s','wsg10_tb',
            f'-Pwsg10_tb.AA={speed}',f'-Pwsg10_tb.RAM_NS={speed}',f'-Pwsg10_tb.BENCH={bench}','-o',exe,
            'rtl/wsg10.sv','sim/wsg10_tb.sv'],check=True,env=env,timeout=45)
        r=subprocess.run([args.suite/'bin/vvp.exe',exe]+(['+vcd'] if args.vcd and speed==70 and not bench else []),
            text=True,stdout=subprocess.PIPE,env=env,timeout=120)
        print(r.stdout)
        r.check_returncode()
        assert 'PASS AA=' in r.stdout
        if bench:
            assert 'BENCH PASS' in r.stdout
            (OUT/'wsg10_bench.txt').write_text(r.stdout,'ascii')
        else:
            logs.extend(l for l in r.stdout.splitlines() if l.startswith('PASS'))
    if logs:
        (OUT/'wsg10.txt').write_text('\n'.join(logs)+'\n','ascii')
