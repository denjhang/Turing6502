import host as h
# Host-mode low-byte and high-byte GPIO. No serial clocks on address pins.
def d(val): return bytes([0x80,val,255])*3
def c(val=None): return bytes([0x82,val or 0,0 if val is None else 255])*3
safe=d(128)+c()
def put(a,v):
    r=h.address(a)|16
    return d(128|r)+c(v)+d(r)+d(128|r)+c()+d(128)
def finish():
    return safe+d(136)+d(8)+d(24)
def begin():
    return h.d(8)*4+d(136)+safe

