"""S11A only. Optional DC voltmeter checkpoints, no host playback."""
import time
import host as h

def run(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def hold(data):
        tx(h.stop(False),1)
        tx(h.SAFE+b''.join(h.put(i,data[i]) for i in range(32)))
        if tx(snap,32)!=data:
            raise IOError('init mismatch')
        tx(h.start(False),1)
        time.sleep(.01)
        tx(h.stop(False),1)
        if tx(snap,32)!=data:
            raise IOError('hold mismatch')
    try:
        for code in (0,2,3,8,15):
            hold(h.encode([(0,code<<16,2,1)]*4))
            input(f'W={code:02d}, V=1, U8-3 / U8-1 ideal {code*5/16:.3f} V at 5 V. Enter to advance, Ctrl+C to clear. ')
    finally:
        hold(bytes(32))
        print('cleared and checked')
if __name__=='__main__':
    h.bench=run
    h.main()
