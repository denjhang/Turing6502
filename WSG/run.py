"""Offline ROM audit, Icarus regression and independent state checks. No hardware I/O."""
import argparse,hashlib,os,re,shutil,subprocess,zipfile,zlib,csv
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
OLD=Path('legacy/74HC-Chiptune')
NAMCO=OLD/'reference/Namco WSG'
OUT=Path('build')
OUT.mkdir(exist_ok=True)
def check(ok, msg):
    if not ok:raise ValueError(msg)

def load_proms():
    roms={}
    lines=[]
    # Public checkout: only user-supplied raw PROMs. Retain the stricter
    # ZIP/COE comparison for the original offline archive.
    if not (NAMCO/'pacman.zip').exists():
        for tag,expected in [('1m','8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394'),
                             ('3m','8c34002652e587aa19a77bff9040d870af18b4b2fe5c5f0ed962899386e0e751')]:
            path=ROOT/'prom'/('82s126.'+tag)
            if not path.is_file():
                raise FileNotFoundError(f'Provide your original 256-byte PROM at {path}')
            data=path.read_bytes()
            check(len(data)==256 and hashlib.sha256(data).hexdigest()==expected, f'{path} SHA256 mismatch')
            roms[tag]=data
        for tag,data in roms.items():
            (OUT/(tag+'.hex')).write_text(''.join(f'{v:x}\n' for v in data),'ascii')
        print('1M and 3M raw PROM SHA-256 OK')
        return roms['1m'],roms['3m']
    with zipfile.ZipFile(NAMCO/'pacman.zip') as z:
        for tag,crc in [('1m',0xa9cc86bf),('3m',0x77245b66)]:
            name='82s126.'+tag
            data=(NAMCO/'rom'/name).read_bytes()
            coe=(NAMCO/'rom'/('82s126_'+tag+'.coe')).read_text('ascii')
            fields=coe.split('vector=')[1].strip().rstrip(';').split(',')
            check(len(data)==256 and max(data)<=15 and zlib.crc32(data)==crc,name+' size/CRC')
            check(data==z.read(name)==bytes(int(v,2) for v in fields),name+' binary/ZIP/COE mismatch')
            roms[tag]=data
            lines.append(f'{name} {crc:08X} {hashlib.sha256(data).hexdigest()} bin=zip=coe')
            (OUT/(tag+'.hex')).write_text(''.join(f'{v:x}\n' for v in data),'ascii')
            for f in [OLD/f'rom/rom{tag}.hex', OLD/f'rom/wsg3_prom{tag}.hex', OLD/f'wsg3/rom/wsg3_prom{tag}.hex']:
                other=bytes.fromhex(f.read_text('ascii'))
                count=sum(a!=b for a,b in zip(data,other[:256]))+max(0,256-len(other))
                lines.append(f'{f.as_posix()} mismatch[0:256]={count}')
    (OUT/'checksums.txt').write_text('\n'.join(lines)+'\n','ascii')
    m=roms['3m']
    with (OUT/'3m.csv').open('w',newline='',encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow(['addr','A7','WR0_n','H','rom','clear_1L','clock_2M_low','write_2K','clock_1L_low'])
        for a,v in enumerate(m):
            w.writerow([f'{a:02X}',a>>7,(a>>6)&1,a&63,f'{v:X}',*[int(not(v&(1<<b))) for b in (3,2,1,0)]])
    print('\n'.join(lines))
    return roms['1m'],roms['3m']

def run_sim(path,vcd):
    paths=[path/'bin',path/'lib',path/'lib/ivl']
    env=dict(os.environ,PATH=os.pathsep.join([*map(str,paths),os.environ['PATH']]))
    def tool(name):
        exe=shutil.which(name,path=env['PATH'])
        if not exe:raise FileNotFoundError(f'{name} missing, supply --suite')
        print(exe)
        return exe
    models=[OLD/'rtl'/f'hc{n}.v' for n in ('04','08','74','86','374')]
    dut=['rtl/wsg_async_bus.v','sim/slot_adapter.sv','sim/namco_wsg.sv','sim/tb.sv']
    subprocess.run([tool('iverilog'),'-g2012','-Wall','-s','tb','-o','build/test.vvp',*models,*dut],env=env,check=True,timeout=60)
    result=subprocess.run([tool('vvp'),'build/test.vvp']+(['+vcd'] if vcd else []),env=env,timeout=90,capture_output=True,text=True)
    print(result.stdout,result.stderr)
    result.check_returncode()
    check('PORT OK writes=589 serviced=589 frames=584' in result.stdout,'missing testbench completion')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--suite',type=Path,default=Path(r'D:\Program Files\oss-cad-suite'))
    parser.add_argument('--vcd',action='store_true')
    parser.add_argument('--challenge',action='store_true',help='Require the checker to reject two corrupted PROM references in memory')
    args=parser.parse_args()
    wave,control=load_proms()
    run_sim(args.suite,args.vcd)
    from tools.check_trace import verify
    verify(OUT,wave,control)
    if args.challenge:
        # The simulated trace stays untouched. Change exactly one reference
        # bit in memory, then require a failure in the intended check.
        results=[]
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            scratch=Path(folder)
            shutil.copyfile(OUT/'events.txt',scratch/'events.txt')
            for name,rom,at,marker in [('1M',wave,0,' 2M'),('3M',control,0x42,' control')]:
                bad=bytearray(rom)
                bad[at]^=1
                try:
                    verify(scratch,bad if name=='1M' else wave,bad if name=='3M' else control)
                except ValueError as exc:
                    if not str(exc).endswith(marker):raise
                    results.append(f'{name} {at:02X} bit 0 mismatch detected: {exc}')
                else:raise AssertionError(f'{name} corruption accepted')
        print(*results,sep='\n')
        (OUT/'challenge.txt').write_text('\n'.join(results)+'\n','ascii')
