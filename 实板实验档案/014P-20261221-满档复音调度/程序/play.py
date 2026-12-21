"""Hardware-only BWV 846 playback. No speaker or software synth."""
import argparse
from banks import run
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dual-26',action='store_true',required=True)
    parser.add_argument('--mode',choices=('S1','T1','R1'),default='S1')
    parser.add_argument('--start',type=int,default=91)
    parser.add_argument('--seconds',type=int,default=4)
    args=parser.parse_args()
    if not 0<=args.start<args.start+args.seconds<=118:
        parser.error('select a range inside 0..118 seconds')
    run([args.mode],args.start,args.seconds)
