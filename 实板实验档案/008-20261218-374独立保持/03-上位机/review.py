from hold import *
from contextlib import redirect_stdout
def review():
    with (OUT/'summary.csv').open('w',newline='',encoding='utf-8-sig') as report:
        w=csv.writer(report)
        w.writerow(['take','code_pair','A_Hz','B_Hz','A_dB','B_dB','verdict','samples','read_bytes'])
        total=0
        for p in sorted(OUT.glob('*.json'),key=lambda p:p.stem.split('-')[1]):
            import io, re
            log=io.StringIO()
            with redirect_stdout(log):status=analyze(p)
            meta=json.loads(p.read_text())
            a,b=json.loads(re.search(r'worst separation dB (.*)',log.getvalue()).group(1))
            n=6400*len(meta['log'])
            total+=n
            w.writerow([p.stem,str(meta['span']) if meta['span']!=1 else '[127, 129]',4102/meta['ka'],4102/meta['kb'],a,b,status,n,n*2])
            print(p.stem,a,b,status)
        mem=list(csv.DictReader(next(OUT.glob('memory-*.csv')).open()))
        assert len(mem)==5634 and all(r['read1']==r['read2']==r['expected'] for r in mem)
        print('Memory rows',len(mem),'audio samples',total,'audio reads',total*2)
if __name__=='__main__':review()
