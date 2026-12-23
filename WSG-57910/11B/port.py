"""S11B only. Inject an MPSSE transport tx(bytes, read_count), no USB on import."""
from time import monotonic
from math import isfinite
FS=4e6/172

def tone(hz):
    if not isfinite(hz) or not 0<=hz<FS/2:raise ValueError(hz)
    return round(hz*1048576/FS)

# D7 and C7 must always be inputs. No clock commands.
def gpio(port,value):
    return bytes((port,value,0x7f))

class Port:
    def __init__(self,tx):
        self.tx=tx
        self.bad=True
        tx(gpio(128,0)+gpio(130,0),0)
        self.ack(False)
        self.bad=False

    def ack(self,high):
        end=monotonic()+.25
        while monotonic()<end:
            lo,hi=self.tx(b'\x81\x83',2)
            if bool(lo&128)==high:return hi>>7
        raise TimeoutError('ACK stuck; check S11B wiring with audio monitor off')

    def request(self,address,value,read=False):
        if self.bad:raise RuntimeError('port disabled after error')
        if not (0<=address<24 and 0<=value<128):raise ValueError()
        if read and value>7:raise ValueError('bit index 0..7')
        addr=(address&7)|((address&24)<<2)|(16 if read else 0)
        self.bad=True
        self.tx(gpio(128,addr)+gpio(130,value)*4+gpio(128,addr|8),0)
        result=self.ack(True)
        self.tx(gpio(128,addr),0)
        self.ack(False)
        self.bad=False
        return result

    def set_wave_volume(self,ch,wave,volume):
        if ch not in range(4) or wave not in range(8) or volume not in range(16):raise ValueError()
        self.request(ch+20,wave*16+volume)

    def silent_init(self):
        for ch in range(4):self.set_wave_volume(ch,0,0)
        for a in range(20):self.request(a,0)
        # Now K=0 everywhere. Only now can low digits be cleared coherently.
        for a in range(20):self.request(a,16)
        for a in range(24):
            for i in range(7 if a>=20 else 8):
                if self.request(a,i,True):raise IOError((a,i))
    def read_k(self,ch):
        if ch not in range(4):raise ValueError()
        return sum(self.request(ch+j*4,4+i,True)<<(j*4+i) for j in range(5) for i in range(4))
    def note(self,ch,hz,wave,volume):
        k=tone(hz)
        if wave not in range(8) or volume not in range(16):raise ValueError()
        self.set_wave_volume(ch,wave,0)
        for j in range(5):self.request(ch+j*4,(k>>(4*j))&15)
        self.set_wave_volume(ch,wave,volume)
