"""Offline checks of R3c's bench sequence. No FT device, ROM programming or audio."""
import unittest

import check_board as cb


class FakeTx:
    """Decode GPIO transfers with immediate ACK. No model of physical delays."""
    def __init__(self, failure=None):
        self.failure = failure
        self.lo, self.hi, self.ret = 128, 0, 0
        self.tone = [0]*6
        self.k = [0]*6
        self.raised = self.blocks = 0
        self.masks = []
        self.rom = next((cb.HERE.parent/'R3/ROM-Inst16-v3').glob('U6_*.bin')).read_bytes()

    def request(self):
        self.raised += 1
        group, c = divmod(self.lo & 31, 6)
        value = self.hi | ((self.lo & 32) << 1)
        if group == 0:
            if value & 15:
                raise AssertionError('Non-silent tone command')
            self.tone[c] = value
            return 0
        if group == 1:
            self.k[c] = cb.step(value + (2 if value >= 64 else 21))
            return 0
        j = group-2 + (3 if value >= 64 else 0)
        if value & 63 >= 56:
            if j == 5:
                return self.tone[c] >> (value & 7) & 1
            source = 4 if self.failure == 'alias' and c == 1 and j == 3 else c
            return self.k[source] >> (4*j + (value & 7)-4) & 1
        op = (5, 6, 1, 2, 3)[j]
        nibble = self.rom[value << 12 | op << 8] >> 4
        self.k[c] = (self.k[c] & ~(15 << (4*j))) | (nibble << (4*j))
        return 0

    def __call__(self, data, n):
        if len(data) == 3000:
            mask, fn = data[1], cb.low if data[0] == 128 else cb.high
            if data != (fn(mask)+fn(0))*500 or mask & 192 or n:
                raise AssertionError('Invalid stress pattern')
            self.blocks += 1
            if self.blocks % 240 == 0:
                self.masks.append(mask)
            if self.failure == 'D5' and mask == 32:
                self.k[0] |= 1 << 19
            return b''
        out = []
        i = 0
        while i < len(data):
            if data[i] == 0x83:
                if self.failure == 'timeout' and self.lo & 64:
                    raise TimeoutError('ACK sample timeout')
                level = 64 if self.failure == 'idle' or self.lo & 64 else 0
                out.append(level if self.failure == 'stuck' else level | (self.ret << 7))
                i += 1
                continue
            op, value, mask = data[i:i+3]
            i += 3
            if op == 0x82 and mask == 63:
                self.hi = value
            elif op == 0x80 and mask == 255:
                self.lo = value
                if value & 64:
                    if value & 128:
                        raise AssertionError('Request during guard')
                    self.ret = self.request()
            else:
                raise AssertionError('Invalid GPIO command')
        if len(out) != n:
            raise AssertionError('Wrong read count')
        return bytes(out)


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.codes = cb.digit_codes()
        self.events = []

    def test_normal(self):
        tx = FakeTx()
        cb.run(tx, self.events.append, 2, self.codes)
        self.assertEqual(tx.masks, [0, 7, 56, 31, 32]*2)
        self.assertEqual(tx.tone+tx.k, [0]*12)
        self.assertEqual(tx.lo, 0)
        self.assertEqual([r['expected'] for r in self.events if r['stage']=='tone'], [0, 16, 0])
        seen = [r['actual'] for r in self.events if r['stage']=='markers']
        self.assertEqual(seen, [cb.markers(0)]*2 + [cb.markers(1)]*2)
        self.assertNotEqual(seen[0], seen[-1])
        for i in range(9):
            for j in range(5):
                ds = {word >> (4*j) & 15 for word in cb.markers(i)}
                self.assertEqual(len(ds), 6)
                self.assertNotIn(0, ds)

    def test_disabled(self):
        tx = FakeTx('idle')
        with self.assertRaisesRegex(IOError, 'Idle ACK'):
            cb.run(tx, self.events.append, 1, self.codes)
        self.assertEqual((tx.lo, tx.raised), (128, 0))

    def test_stop_and_cleanup(self):
        for failure, msg in [('stuck','Tone expected 10'), ('alias','j3=.*matches CH4'), ('D5','D5: CH0')]:
            with self.subTest(failure=failure):
                tx = FakeTx(failure)
                with self.assertRaisesRegex(IOError, msg):
                    cb.run(tx, self.events.append, 2, self.codes)
                self.assertEqual(tx.tone+tx.k, [0]*12)
                self.assertEqual(tx.blocks, 1200 if failure == 'D5' else 0)
                self.assertTrue(self.events[-1]['clear_ack'])

    def test_handshake_failure_disables_bus(self):
        tx = FakeTx('timeout')
        with self.assertRaisesRegex(TimeoutError, 'ACK sample timeout'):
            cb.run(tx, self.events.append, 1, self.codes)
        self.assertEqual((tx.lo, tx.raised), (128, 1))
        self.assertFalse(self.events[-1]['clear_ack'])


if __name__ == '__main__':
    unittest.main()
