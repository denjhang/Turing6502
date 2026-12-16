"""Package the tested Windows executable and pin-numbered images, from WSG."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
import shutil
ref=Path('eda/Bench-Analog')
kit=Path('build/kit')
def digest(p):return sha256(p.read_bytes()).hexdigest()
assert digest(ref/'WSG10.net')=='9a15ba96c65cbfa9c326fe0ea1fbe1bc60049567930387e4f47566c6383e8be4'
expected={'U3_HOST':'U2_host','U5_SEQ':'U3_seq','U8_WRITE':'U6_write','U12_VOICE':'U7_voice'}
(kit/'ROM').mkdir(exist_ok=True)
paths=[kit/'WSG10.exe']
for name,old in expected.items():
    f=Path('flash',old+'.bin')
    assert f.stat().st_size==524288 and digest(f)+'  '+f.name in Path('flash/SHA256SUMS.txt').read_text()
    paths.append(shutil.copyfile(f,kit/'ROM'/(name+'.bin')))
for p in [*map(lambda x:ref/x,['WSG10.json','WSG10.net','pins.csv','网络标签详解.md','烧录与上位机.md','仿真记录.md']),Path('host/wsg10_ft.py'),Path('build/current.txt')]:
    paths.append(shutil.copyfile(p,kit/p.name))
manifest=kit/'SHA256SUMS.txt'
manifest.write_text(''.join(digest(p)+'  '+p.relative_to(kit).as_posix()+'\n' for p in paths),'utf8')
out=Path('WSG10-4MHz-20261216-test.zip')
with ZipFile(out,'w',compression=ZIP_DEFLATED) as z:
    for p in paths+[manifest]:z.write(p,p.relative_to(kit).as_posix())
with ZipFile(out) as z:
    assert z.testzip() is None
    for p in paths:assert sha256(z.read(p.relative_to(kit).as_posix())).hexdigest()==digest(p)
print(out,out.stat().st_size,digest(out))
print(manifest.read_text('utf8').splitlines()[:5])
