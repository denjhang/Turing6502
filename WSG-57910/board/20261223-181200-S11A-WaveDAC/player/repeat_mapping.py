import probe as p
h=p.h
def tests():
    for w in range(8):
        yield f'wave-{w}',[(round(440*h.M/h.FS),0,w,1)]+[(0,0,0,0)]*3
    for v in [0,1,2,3,4,7,8,15,8,7,4,3,2,1,0]:
        yield f'ramp-{v}',[(round(173*h.M/h.FS),0,2,v)]+[(0,0,0,0)]*3
if __name__=='__main__':
    p.root=p.root/'repeat'
    p.root.mkdir()
    p.tests=tests
    h.bench=p.run
    h.main()

