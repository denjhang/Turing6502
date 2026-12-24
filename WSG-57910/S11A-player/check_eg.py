"""Offline differential test for the YM2413 melodic carrier. No instrument data or audio output."""
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes
import random
import subprocess
import sys

import opll as o

HARNESS = r"""#include <stdio.h>
#include "emu2413.c"
__declspec(dllexport) int eg_trace(int *x, unsigned short *out) {
  EOPLL_SLOT s = {0}; EOPLL_PATCH p = {0};
  p.AR=x[0]; p.DR=x[1]; p.SL=x[2]; p.RR=x[3]; p.EG=x[4]; p.KR=x[5]; p.KL=x[6];
  s.patch=&p; s.type=1; s.key_flag=1; s.sus_flag=x[7]; s.blk_fnum=x[8]; s.volume=x[9]*4;
  s.eg_state=DAMP; s.eg_out=x[10];
  makeTllTable(); makeRksTable(); request_update(&s,UPDATE_TLL|UPDATE_RKS|UPDATE_EG);
  for (int i=0;i<x[13];++i) {
    if(i==x[12]){s.eg_state=RELEASE;s.key_flag=0;request_update(&s,UPDATE_EG);}
    if(s.update_requests)commit_slot_update(&s);
    calc_envelope(&s,NULL,(uint16_t)(x[11]+i+1),0);
    out[i]=(s.eg_state<<8)|s.eg_out;
  }
  return s.tll;
}"""


def compare(dll):
    r=random.Random(2413); total=0
    for i in range(1200):
        n=8192 if i<1000 else 150000
        k=r.randrange(128); b,f=o.pitch(k)
        ar,dr,sl,rr=[r.randrange(16) for _ in range(4)]
        if i%9==1:sl=0
        e=dict(ar=ar,dr=dr,sl=sl,rr=rr,ksr=bool(r.randrange(2)),ksl=r.randrange(4),vol=r.randrange(16),eg=bool(r.randrange(2)),sus=bool(r.randrange(2)))
        base=r.randrange(200000); gate=r.randrange(n); prev=r.choice([127,123,0,r.randrange(128)])
        x=(ctypes.c_int*14)(ar,dr,sl,rr,e['eg'],e['ksr'],e['ksl'],e['sus'],b*512+f,e['vol'],prev,base,gate,n)
        buf=(ctypes.c_ushort*n)()
        tll=dll.eg_trace(x,buf)
        assert tll==o.scaling(e,k)[1]+8*e['vol']
        rows=list(o.trace(e,k,gate,n,base,prev))
        out=array("H")
        for (t,st,a),(until,_,_) in zip(rows,rows[1:]+[(n+1,0,0)]):
            out.extend(array('H',[st*256+a])*max(0,until-max(1,t)))
        if out.tobytes()!=bytes(buf):
            j=next((j for j in range(min(n,len(out))) if buf[j]!=out[j]),n)
            print('mismatch',i,k,e,base,gate,prev,j+1,'lib',list(buf[j:j+4]),'py',list(out[j:j+4]),[p for p in rows if abs(p[0]-j)<10])
            raise AssertionError
        total+=n
    print('matched', i+1,total)


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--compare':
        compare(ctypes.CDLL(sys.argv[2]))
    elif len(sys.argv)==2:
        cores=Path(sys.argv[1]).resolve(strict=True)
        with TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/'ref.c').write_text(HARNESS,encoding='ascii')
            subprocess.run(['cl','/nologo','/O2','/LD','/std:c11','/I'+str(cores),'ref.c',
                            str(cores.parent/'panning.c'),'/link','/OUT:ref.dll'],cwd=work,check=True)
            # Unload the DLL before the temporary directory is removed.
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--compare',str(work/'ref.dll')],check=True)
    else:
        raise SystemExit('Run python -B check_eg.py <libvgm/emu/cores> from an x64 MSVC developer prompt')
