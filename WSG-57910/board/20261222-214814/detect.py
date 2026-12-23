import ftd2xx as ft,seven as s,time,sys
from pathlib import Path
def test():
    assert ft.createDeviceInfoList()==1
    p=ft.getDeviceInfoDetail(0,update=False)
    assert p["location"]==26 and p["type"]==8 and p["id"]==0x4036014 and not p["flags"]&1
    d=ft.open(0)
    def send(b,n=0):
        assert d.write(b+b'\x87')==len(b)+1
        ret=d.read(n) if n else b''
        assert len(ret)==n
        return ret
    def read4():
        return send(b''.join(s.D(i)+s.D(i^64)+b'\x83'+s.D(i) for i in range(104,108)),4)
    def put(vals):
        return send(b''.join(s.store(i,v) for i,v in enumerate(vals)))
    try:
        d.setTimeouts(2000,2000);d.setBitMode(0,0);d.setBitMode(0,2);time.sleep(.05);d.purge()
        assert send(s.D(104)+s.C()+b'\xaa',2)==b'\xfa\xaa'
        orig=read4();print('initial',orig.hex());assert orig==read4()
        try:
            for vec in (bytes.fromhex('55aa0ff0'),bytes.fromhex('a55af00f')):
                put(vec);got=read4();print('wrote',vec.hex(),'read',got.hex());assert got==read4()
        finally:
            put(orig);print('restored',read4().hex())
    finally:
        d.close()
if __name__=='__main__':test()
