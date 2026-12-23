"""U7-2 buffered 2.4 V. Match actual amplitudes before testing chord tails."""
import argparse,bench
def plan(mode):
    codes=[192,160,128,96,64,48,32,24,16,12,8,4,2,1,0]
    if mode=='rise24':codes=codes[::-1]
    return [(0,0,0,.26)]+[(v,2.5,100,.03) for v in codes]+[(0,2.5,0,.60)]
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['fall24','rise24'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    m=ap.parse_args().mode
    bench.b.stream=bench.stream
    p=bench.b.play(m,plan(m))
    bench.analyze(p)

