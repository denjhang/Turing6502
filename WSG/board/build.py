from pathlib import Path
import json,os,hashlib,subprocess,sys,base64,zlib
os.chdir(Path(__file__).resolve().parent)
subprocess.run([sys.executable,'../flash/netlist.py'],check=True)
subprocess.run([sys.executable,'layout.py'],check=True)
subprocess.run([sys.executable,'audit.py'],check=True)
def read(f):return Path(f).read_text(encoding='utf8')
data=json.loads(read('layout.json'))
def board_report():
    # Never display a timing result from a different wiring, ROM or test.
    manifest=Path('../build/stress/hashes.txt')
    if not manifest.is_file():return []
    rows=dict(line.split('  ',1)[::-1] for line in read(manifest).splitlines())
    log='build/stress/board-tests.txt'
    if not {'board/pins.csv','board/jumpers.csv','board/layout.json','board/replay.py',log}<=rows.keys():return []
    for name,sha in rows.items():
        p=Path('..')/name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:return []
    return read(Path('..')/log).splitlines()
data['report']=board_report()
values=read('../build/read_4m.hex').upper().split()
assert len(values)==336 and values[0::3]==values[1::3]==values[2::3]
values=values[::3]
assert values[32:48]==values[48:64]
data['frames']=[values[j:j+16] for j in range(48,112,16)]
files={f:read(f) for f in ('pins.csv','jumpers.csv','bom.csv','occupancy.csv')}
roms=[(Path('../flash')/(n+'.bin')).read_bytes() for n in ('U2_host','U3_seq','U6_write','U7_voice')]
assert all(len(b)==524288 for b in roms)
rom=base64.b64encode(zlib.compress(b''.join(roms),9)).decode()
html=read('view.html').replace('/*SCENE*/','\n'.join(map(read,['engine.js','logic.js','scene.js']))).replace('/*ROM*/',rom).replace('/*THREE*/',read('three.min.js').replace('</script>','<\\/script>'))
image=Path('ft232h-typec.png')
module=read('module.js').replace('/*PHOTO*/',base64.b64encode(image.read_bytes()).decode() if image.is_file() else '')
html=html.replace('/*FT*/',module)
html=html.replace('/*DATA*/',json.dumps(data,ensure_ascii=False)).replace('/*FILES*/',json.dumps(files))
html=html.replace('/*HASH*/',hashlib.sha256(read('layout.json').encode()).hexdigest()[:10])
Path('index.html').write_text(html,encoding='utf8')
