"""Run the local SPFM waveform experiment. Does not open the actual device."""
import argparse
import os
from pathlib import Path
import subprocess
from run import load_proms, OLD, OUT

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', type=Path, default=Path(r'D:\Program Files\oss-cad-suite'))
    parser.add_argument('--vcd', action='store_true')
    args = parser.parse_args()
    load_proms()
    suite = args.suite
    env = dict(os.environ, PATH=os.pathsep.join(
        [str(suite / sub) for sub in ['bin','lib','lib/ivl']] + [os.environ['PATH']]))
    sources = [OLD / 'rtl' / f'hc{n}.v' for n in ('04','08','74','86','138','161','174','374')]
    sources += ['rtl/wsg_async_bus.v','rtl/spfm_port.v','sim/namco_wsg.sv','sim/spfm_tb.sv']
    exe = OUT / 'spfm.vvp'
    subprocess.run([suite/'bin/iverilog.exe','-g2012','-Wall','-s','spfm_tb',
                    '-o',exe,*sources], env=env, check=True, timeout=60)
    result = subprocess.run([suite/'bin/vvp.exe',exe] + (['+vcd'] if args.vcd else []),
                            env=env, stdout=subprocess.PIPE, text=True, timeout=60)
    print(result.stdout)
    result.check_returncode()
    if 'SPFM OK commands=516 writes=516 bank0=258 bank1=258' not in result.stdout:
        raise RuntimeError('SPFM regression did not finish')
    (OUT/'spfm.txt').write_text(result.stdout,encoding='utf-8')
