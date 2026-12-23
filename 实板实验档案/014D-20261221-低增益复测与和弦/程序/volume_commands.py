"""014. Offline MPSSE byte generator only. Entry and exit: D=E8|step, C inputs."""
def volume_commands(value, step=0):
    if not (0 <= value <= 255 and 0 <= step < 8):
        raise ValueError((value,step))
    def d(bits):
        return bytes((0x80, bits | step, 0xFF)) * 8
    return (d(0xE8) + bytes((0x82,value,0xff)) + d(0xE8) +
            d(0xA8) + d(0x88) + d(0xA8) + d(0xE8) +
            bytes((0x82,0,0)) + d(0xE8))


def verify(payload, step):
    d, c, direction = 0xE8 | step, 0, 0
    latched=[]
    for i in range(0,len(payload),3):
        cmd, v, mask = payload[i:i+3]
        old = d
        if cmd == 0x80:
            assert mask == 0xff
            d = v
        else:
            assert cmd == 0x82 and mask in (0,0xff)
            assert (d & 0xf8)==0xe8
            c,direction=v,mask
        assert d & 0x98 == 0x88 and d & 7 == step
        assert (old ^ d) in (0,32,64)
        if d & 96 == 0:
            assert direction==255
        elif old & 96 == 0:
            assert direction == 255 and d & 96 == 32
            latched.append(c)
    assert d == 0xe8 | step and not direction and len(latched) == 1
    return latched


if __name__ == '__main__':
    for step in range(8):
        for value in range(256):
            assert verify(volume_commands(value,step),step)==[value]
    for d in (0xe8,0x28,0x38,0xe0,0x60,0x40,248,120,88,56,40):
        assert d & 0x60
    print('2048 volume transfers validated offline. No GPIO or hardware access.')
    for bit in (128,8,16,32):
        bad=bytearray(volume_commands(128))
        for i in range(8):
            bad[3+24*3+1+3*i]^=bit
        try:
            verify(bad,0)
        except AssertionError:
            continue
        raise AssertionError(bit)
    print('4 faults rejected (RAM, ROM, clock, WR).')

