"""Perform the same opening first as a short reference, then play the complete fugue."""
import sys,subprocess,os,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if sys.argv[1:]!=['--s11a-location','26']:sys.exit('requires --s11a-location 26')
for mode,label in [('yes','A_saw'),('no','B_piano')]:
    with (root/(label+'.log')).open('x',encoding='utf8') as log:
        p=subprocess.Popen([sys.executable,'-B','-X','utf8','-u',str(root/'player'/'listen.py'),*sys.argv[1:]],env=dict(os.environ,S11A_REFERENCE=mode),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8')
        for line in p.stdout:print(line,end='',flush=True);log.write(line);log.flush()
        if p.wait():sys.exit('interrupted')
    if mode=='yes':time.sleep(1.25)
