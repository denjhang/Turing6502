from bench04 import *
import math
# Byte-clock wait with D0-D3 left as inputs. No external clock connection.
def setup(dev):
    # 30 MHz / 30. Disable adaptive and three-phase. Restore idle GPIO.
    assert send(dev,b'\x8a\x97\x8d\x86\x1d\x00'+d(240)+INPUT+b'\xaa',2)==b'\xfa\xaa'
def stream(dev,values,delay=14,gate=True):
    if not 1<=delay<=255 or len(values)%128:raise ValueError('packet count')
    idle=bytes((0x8f,delay-1,0))
    frames={v:(frame(v) if gate else frame(v).replace(d(32),d(48)))+idle for v in range(126,131)}
    chunks=[b''.join(frames[v] for v in values[i:i+128])+b'\x87' for i in range(0,len(values),128)]
    stamps=[]
    def put(chunk):
        if dev.write(chunk)!=len(chunk):raise IOError('short packet')
    start=time.perf_counter()
    put(chunks[0])
    data=bytearray()
    for i in range(len(chunks)):
        if i+1<len(chunks):put(chunks[i+1])
        raw=dev.read(256)
        stamps.append(time.perf_counter()-start)
        data.extend(raw)
        target=values[i*128:(i+1)*128]
        if raw[::2]!=target or raw[1::2]!=target:raise IOError((i,len(raw),raw[:10],target[:5]))
    return start,stamps,data
def trial(dev):
    for delay in [14,14,14,28,7]:
        n=4096
        t,ts,_=stream(dev,bytes([128])*n,delay)
        print(delay,n/ts[-1],max(b-a for a,b in zip([0]+ts,ts)),flush=True)
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        trial(dev)
