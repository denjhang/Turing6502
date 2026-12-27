"""Local three-ROM bundle. Run after build.py and the offline tests."""
from collections import defaultdict
from hashlib import sha256
import json
from zipfile import ZipFile, ZIP_DEFLATED

from build import HERE, CHANGED, R3A, pins, images

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    target=json.loads((HERE/'pins.json').read_bytes())
    assert target==pins()
    old=json.loads((R3A/'candidate-pins.json').read_bytes())
    nets=defaultdict(list)
    changes=['fixed_ROM_pin,old_net,old_374_pin,new_net,new_374_pin']
    for p,k in sorted(target.items()):
        if k!='NC': nets[k].append(p)
        if k!=old[p]:
            src, = [p0 for p0,n in old.items() if n==old[p] and p0!=p]
            dst, = [p0 for p0,n in target.items() if n==k and p0!=p]
            changes.append(','.join([p,old[p],src,k,dst]))
    assert len(changes)==4 and min(map(len,nets.values()))>=2
    (HERE/'from-R3a.csv').write_text('\n'.join(changes)+'\n',encoding='ascii')
    (HERE/'candidate.net').write_text(''.join('(\n'+n+'\n'+'\n'.join(pp)+'\n)\n' for n,pp in sorted(nets.items())),encoding='ascii')
    rom=images()
    files=['README.md','candidate.net','pins.json','from-R3a.csv','offline.txt','ROM/SHA256SUMS.txt']
    assert (HERE/'EDA/derived.net').read_bytes()==(HERE/'candidate.net').read_bytes()
    files += ['EDA/project.json','EDA/derived.net','FT232H接线核对.md','从六路首版逐线复查.md']
    files += ['runs/README.md', 'runs/20261227-222214-r3c.jsonl',
              'runs/20261227-222241-r3c-idle.jsonl', 'runs/20261227-222256-r3c-static.jsonl',
              'runs/20261227-222256-r3c-static.bin']
    files += [f'EDA/{page}/{name}' for page in ('01','02')
              for name in ('sheet.json','sheet.svg','nets.json','bom.json')]
    files += ['runs/20261227-232439-r3c-static.jsonl', 'runs/20261227-232439-r3c-static.bin',
              'runs/20261227-232440-r3c.jsonl', 'runs/20261227-232517-r3c-no-req.jsonl',
              'runs/20261227-232628-r3c-isolate.jsonl', 'runs/20261227-232628-offline.txt',
              'replay_tone.py', 'check_branches.py', 'runs/branch-comparison.txt',
              'runs/20261227-234100-r3c.jsonl', 'runs/20261227-234511-r3c.jsonl',
              'runs/20261227-234522-r3c.jsonl']
    sums=(HERE/'ROM/SHA256SUMS.txt').read_text(encoding='ascii')
    for u in CHANGED:
        file,=(HERE/'ROM').glob(f'U{u}_*.bin')
        assert file.read_bytes()==rom[u]
        digest=sha256(rom[u]).hexdigest()
        assert f'{digest}  {file.name}' in sums and digest in (HERE/'offline.txt').read_text('ascii')
        files.append('ROM/'+file.name)
    out=HERE/'WSG018_R3c_candidate_3ROM.zip'
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for f in files: z.write(HERE/f,f)
    with ZipFile(out) as z:
        assert z.testzip() is None and all(z.read(f)==(HERE/f).read_bytes() for f in files)
    print('Candidate only:',len(target),'pins,',len(nets),'nets, 3 ROM files verified,',sha256(out.read_bytes()).hexdigest())
