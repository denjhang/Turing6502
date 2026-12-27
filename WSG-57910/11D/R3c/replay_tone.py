"""Replay the R3c silent tone-bit diagnostic in the offline DIP model. No USB."""
from pathlib import Path
import json
from verify import pin_model, load, R3, KEEP6
from check_board import R3 as Driver

ROOT = Path(__file__).resolve().parent

class GPIO:
    """Decode the actual MPSSE byte stream. Tick spacing is illustrative only."""
    def __init__(self, board):
        self.board = board
        self.d, self.c = 128, 0

    def tick(self):
        self.board.tick(check=not (self.d & 128))

    def transfer(self, msg, n):
        data = bytearray()
        i = 0
        while i < len(msg):
            op = msg[i]
            if op == 0x83:
                for _ in range(3):
                    self.tick()
                data.append((self.board.ret(self.board.e) << 6) | self.c)
                i += 1
                continue
            if op == 0x80 and msg[i+2] == 255:
                self.d = msg[i+1]
            elif op == 0x82 and msg[i+2] == 63:
                self.c = msg[i+1]
            else:
                raise ValueError(msg[i:i+3])
            self.board.hostset(self.d, self.c)
            for _ in range(4):
                self.tick()
            i += 3
        assert n == len(data)
        return bytes(data)

def main():
    pins = json.loads((ROOT/'pins.json').read_bytes())
    rom = {u: load(ROOT/'ROM', u) for u in (4,10,13)}
    rom[6] = load(R3/'ROM-Inst16-v3', 6, KEEP6)
    model = pin_model({'R3c': (pins, rom)})
    for pin in (None, 'U10-30', 'U6-2', 'U4-29', 'U4-8', 'U13-30', 'U1-19'):
        b = model.Bench('R3c', (pin, 0) if pin else None)
        q = Driver(GPIO(b).transfer)
        q.mute()
        for i in range(6):
            q.stop_step(i)
        for val in (0,32,64,16,0):
            for i in range(6):
                q.req(i,5,val)
            mem = [b.mem[16384*(i//3)+20+i%3] for i in range(6)]
            got = [q.read(i,5) for i in range(6)]
            print(pin or 'normal', 'write', hex(val), 'stored', mem, 'read', got)
            if not pin:
                assert mem == got == [val]*6

if __name__ == '__main__':
    main()
