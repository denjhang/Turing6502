"""Offline TI Fig. block diagram illustration only. No hardware access."""
from pathlib import Path
import csv
import wave
import numpy as np


def out1(code, ref=4.9):
    # Nodes 0..7 represent the ladder, 8 and 9 are OUT1 and OUT2.
    y = np.zeros((10, 10))
    def link(i, j, conductance):
        y[i,i] += conductance
        y[j,j] += conductance
        y[i,j] -= conductance
        y[j,i] -= conductance
    for i in range(8):
        if i:
            link(i-1, i, 1.)
        link(i, 8 if code & (128 >> i) else 9, .5)
    y[7,7] += .5  # 2R termination
    y[8,8] += 1.  # RFB grounded
    if code == 255:
        y[9,9] = 1.  # isolated node
    return np.linalg.solve(y[1:,1:], -ref*y[1:,0])[7]


if __name__ == '__main__':
    print('idealized OUT1 volts', [round(float(out1(i)), 5) for i in range(126,131)])
    base = Path(__file__).resolve().parents[1] / '实板实验档案' / '004-20261218-相位反馈与音源输出' / '04-原始数据'
    path = base / 'pair-1797572050287091900.wav'
    with wave.open(str(path)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2)[:,0]
    with path.with_suffix('.csv').open() as f:
        for row in list(csv.DictReader(f))[:4]:
            t = float(row['t0'])
            start = round((t + .006)*sr)
            end = start + round(.04*sr)
            proj = x[start:end] @ np.exp(-2j*np.pi*256.28*(np.arange(start,end)/sr-t))
            print(row['low'], row['high'], 'host-relative degrees', round(float(np.angle(proj,deg=True))))
