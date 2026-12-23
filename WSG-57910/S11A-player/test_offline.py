"""No FTDI access, writes or sound. Run with python -B -m unittest test_offline."""
from threading import Event
import hashlib, json, unittest
import server as s
import s11a as hw

DEFAULT = dict(wave=3,tail=0,volume=15,decay=1,speed=1,drums=False)

class TransportTest(unittest.TestCase):
    def test_library_scope(self):
        for path in ('..','C:/Windows','/','../..'):
            with self.assertRaises((ValueError,OSError)):
                s.resolve(path)

    def test_bounds(self):
        self.assertEqual(s.config(DEFAULT),DEFAULT)
        for key,x in [('tail',8),('wave',-1),('volume',16),('speed',0),('decay',float('nan'))]:
            with self.assertRaises(ValueError):
                s.config({**DEFAULT,key:x})

    def test_release(self):
        filename=s.initial()
        if not filename:self.skipTest('Local reference MIDI unavailable')
        stop=Event()
        notes=hw.parse(s.resolve(filename),stop)
        events=hw.arrange(notes,DEFAULT,stop)
        commands=[(tick,i,k,q,p,int(a)) for tick,g in events for i,(k,q,p,a) in g.items()]
        self.assertEqual(len(commands),10893)
        self.assertEqual(hashlib.sha256(json.dumps(commands).encode()).hexdigest(),
                         'acc28f594e1c09ae82a477c9311e867dca720e99210550dafbe51a81f3a0d77a')
        for offset in (0,2200,5500):
            sequence=hw.resume(events,offset)
            blocks=list(hw.chunks(sequence))
            self.assertTrue(all(0 < y[0]-x[0] < .17 for x,y in zip(blocks,blocks[1:])))
            levels=[0]*4
            for _,group in sequence:
                for i,(_,_,packed,_) in group.items():
                    levels[i]=packed&15
            self.assertEqual(levels,[0]*4)
        for w in range(8):
            e=hw.arrange(notes[:25],{**DEFAULT,'wave':w,'tail':-1},stop)
            self.assertTrue(all(p>>4==w for _,g in e for _,_,p,_ in g.values() if p))

if __name__=='__main__':
    unittest.main()
