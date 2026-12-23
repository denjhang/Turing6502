"""Re-run the S11A hardware performance, always preserving the original logs."""
from datetime import datetime
from pathlib import Path
import sys,ctypes
import bach
if __name__=='__main__':
    if '--s11a-location' not in sys.argv:
        raise SystemExit('Specify --s11a-location and the current S11A FT232H location to overwrite 32 bytes of test SRAM.')
    bach.out=Path(__file__).resolve().parents[1]/datetime.now().strftime('repeat-%Y%m%d-%H%M%S-%f')
    bach.out.mkdir()
    print('log folder',bach.out,flush=True)
    bach.h.bench=bach.play
    mm=ctypes.WinDLL('winmm')
    mm.timeBeginPeriod(1)
    try:bach.h.main()
    finally:mm.timeEndPeriod(1)
