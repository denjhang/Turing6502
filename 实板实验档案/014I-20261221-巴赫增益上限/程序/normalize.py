"""Playback copy only. No compression. Estimate inter-sample peaks by 4x interpolation."""
from pathlib import Path
from audit import peaks
from join import write
import numpy as np, json, wave,sys
src=Path(sys.argv[1])
target=Path(sys.argv[2])
with wave.open(str(src)) as f:
    assert f.getparams()[:3]==(2,2,48000)
    x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)
old=peaks(src)
gain=-1.05-max(old['estimatedPeak4x'])
write(target,x*(10**(gain/20)))
meta=dict(source=src.name,addedDB=gain,**peaks(target))
print(meta)
assert max(meta['estimatedPeak4x'])<=-1
target.with_suffix('.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
