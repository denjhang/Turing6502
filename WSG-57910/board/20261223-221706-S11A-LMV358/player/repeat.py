import probe as p
from mapping import tests as original
def tests():
    for _ in range(3):
        yield next(x for x in original() if x[0]=='wave-2')
if __name__=='__main__':
    p.root=p.root/'repeat'
    p.root.mkdir()
    p.tests=tests
    p.h.bench=p.run
    p.h.main()
