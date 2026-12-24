"""No FTDI access, writes or sound. Run with python -B -m unittest test_offline."""
from threading import Event
import csv, hashlib, json, unittest
import server as s
import s11a as hw

DEFAULT = dict(wave=3,tail=0,volume=15,decay=1,speed=1,drums=False,calibrated=False)

class TransportTest(unittest.TestCase):
    def test_r2_register_updates(self):
        import r2
        step=hw.PITCH_STEPS[4_000_000][69]
        row=(69,step,0x3f,True)
        events=[(1,{2:row}),(2,{2:row}),(3,{2:(69,step,5,False)})]
        blocks=list(r2.chunks(events))
        self.assertEqual([b[1] for b in blocks],
                         [[(2,6,69),(2,5,0x3f)],[],[(2,5,5)]])
        cancel=Event()
        cancel.set()
        self.assertEqual(list(r2.chunks(events,cancel)),[])

    def test_r2_snapshot(self):
        import r2
        class Port:
            def read_byte(self,c,j):
                if j==5:return 0x3f if c==1 else 0
                return (0x10 if c==1 else 0) | j
        snap=r2.snapshot(Port())
        self.assertEqual(len(snap['raw']),24)
        self.assertTrue(snap['same'])
        self.assertEqual(snap['voices'][1],[0x11111,None,3,15])
        self.assertEqual(snap['voices'][3],[0,0x43210,0,0])

    def test_measured_codes(self):
        old={k:v for k,v in DEFAULT.items() if k!='calibrated'}
        self.assertTrue(s.config(old)['calibrated'])
        for wave in range(8):
            codes=[hw.volume_code(wave,i,True) for i in range(16)]
            self.assertEqual(codes,sorted(codes))
            self.assertEqual((codes[0],codes[1],codes[15]),(0,1,15))
            row=hw.CURVES[wave]
            measured=[row['relative_db'][code] for code in codes[1:]]
            self.assertEqual(measured,sorted(measured))
            desired=row['target_db'][1:]
            error=lambda actual:sum(abs(a-b) for a,b in zip(actual,desired))
            self.assertLessEqual(error(measured),error(row['relative_db'][1:]))
            self.assertEqual([hw.volume_code(wave,i,False) for i in range(16)],list(range(16)))

    def test_compensated_envelope(self):
        if not s.initial():self.skipTest('Local reference MIDI unavailable')
        stop=Event()
        notes=hw.parse(s.resolve(s.initial()),stop)
        expected=[]
        last=[None]*4
        for tick,g in hw.arrange(notes,DEFAULT,stop):
            group={}
            for i,(key,k,p,attack) in g.items():
                w=p>>4
                out=(w<<4)|hw.CURVES[w]['codes'][p&15]
                if attack or last[i]!=out:
                    group[i]=(key,k,out,attack)
                last[i]=out
            if group:expected.append((tick,group))
        self.assertEqual(hw.arrange(notes,s.config({**DEFAULT,'calibrated':True}),stop),expected)
    def test_library_scope(self):
        for path in ('..','C:/Windows','/','../..'):
            with self.assertRaises((ValueError,OSError)):
                s.resolve(path)

    def test_bounds(self):
        self.assertEqual(s.config(DEFAULT),dict(DEFAULT,clockHz=4_000_000))
        for x in (0,True,4,'6000000',4_000_000.0,7_372_800,8_000_000,None):
            with self.assertRaises(ValueError):
                s.config(dict(DEFAULT,clockHz=x))
        for key,x in [('tail',8),('wave',-1),('volume',16),('speed',0),('decay',float('nan'))]:
            with self.assertRaises(ValueError):
                s.config({**DEFAULT,key:x})

    def test_clock_tables_and_payload(self):
        with (s.HERE/'S11A-frequency.csv').open(encoding='utf8',newline='') as f:
            table=list(csv.DictReader(f))
        self.assertEqual(len(table),128)
        expected_a4={4_000_000:19378,5_000_000:15502,6_000_000:12918}
        self.assertEqual(hw.CLOCKS,tuple(expected_a4))
        for clock,a4 in expected_a4.items():
            cfg=s.config(dict(DEFAULT,clockHz=clock))
            self.assertEqual(hw.PITCH_STEPS[clock][69],a4)
            for key,row in enumerate(table):
                self.assertEqual(int(row['MIDI']),key)
                hz=440*2**((key-69)/12)
                step=round(hz*(1<<20)*168/clock)
                prefix=f'{clock//1000000}MHz_'
                self.assertEqual(int(row[prefix+'K']),step)
                self.assertEqual(int(row[prefix+'K_hex'],16),step)
                self.assertAlmostEqual(float(row[prefix+'Actual_Hz']),step*clock/(168*(1<<20)),places=6)
                # An isolated test input exercises the register encoder without USB.
                events=hw.arrange([(0,.2,key,90)],cfg,Event())
                group=hw.resume(events,0)[0][1]
                self.assertEqual(group[0][1],step)
                expected=hw.t.begin()
                for j in range(5):
                    expected+=hw.t.put(j*4,((step>>(4*j))&15)*16+(8 if j==4 else 0))
                self.assertEqual(hw.payload(group),expected+hw.t.put(20,group[0][2])+hw.t.finish())

    def test_velocity_map(self):
        rows=[(0,0,0,v) for v in (0,20,40,60,80,100)]
        self.assertEqual(hw.velocity_map(rows,15),{20:1,40:5,60:8,80:12,100:15})
        self.assertEqual(hw.velocity_map(rows,9),{20:1,40:3,60:5,80:7,100:9})
        self.assertEqual(hw.velocity_map(rows[-1:]*3,12),{100:12})
        self.assertEqual(set(hw.velocity_map(rows,1).values()),{1})
        self.assertEqual(hw.velocity_map([],15),{})

    def test_dynamic_release(self):
        filename=s.initial()
        if not filename:self.skipTest('Local reference MIDI unavailable')
        stop=Event()
        notes=hw.parse(s.resolve(filename),stop)
        events=hw.arrange(notes,DEFAULT,stop)
        velocities={(round(a*60),k):v for a,_,k,v in notes}
        lo,hi=min(velocities.values()),max(velocities.values())
        levels=[0]*4
        starts=[]
        for tick,g in events:
            for i,(key,step,packed,attack) in g.items():
                level=packed&15
                if attack:
                    starts.append(level)
                    v=velocities[tick,key]
                    self.assertEqual(level,1+int(14*(v-lo)/(hi-lo)+.5))
                else:
                    self.assertLessEqual(level,levels[i])
                levels[i]=level
        self.assertEqual((len(starts),min(starts),max(starts)),(1539,1,15))
        self.assertEqual(levels,[0]*4)

    def test_original_fixed_attack_release(self):
        filename=s.initial()
        if not filename:self.skipTest('Local reference MIDI unavailable')
        stop=Event()
        notes=hw.parse(s.resolve(filename),stop)
        events=hw.arrange(notes,DEFAULT,stop,{v:15 for *_,v in notes})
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
