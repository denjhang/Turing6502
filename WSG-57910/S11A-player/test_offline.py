"""No FTDI access, writes or sound. Run with python -B -m unittest test_offline."""
from threading import Event
import csv, hashlib, json, unittest
import server as s
import s11a as hw

DEFAULT = dict(wave=3,tail=0,volume=15,decay=1,speed=1,drums=False,calibrated=False)

class SinglePlayerTest(unittest.TestCase):
    def test_duplicate_start(self):
        from unittest.mock import patch
        self.assertEqual(s.URL,'http://127.0.0.1:18308')
        with patch.object(s,'Local',side_effect=OSError('occupied')) as bind, \
             patch.object(s,'existing_player',return_value=True) as check, \
             patch.object(s.webbrowser,'open') as browse, patch.object(s,'player') as transport, \
             patch('builtins.print'):
            self.assertEqual(s.main(True),0)
            browse.assert_called_once_with(s.URL)
            browse.reset_mock()
            check.return_value=False
            self.assertEqual(s.main(True),1)
            browse.assert_not_called()
            self.assertEqual(bind.call_count,2)
            for call in bind.call_args_list:
                self.assertEqual(call.args[0],('127.0.0.1',18308))
            self.assertEqual(transport.mock_calls,[])

    def test_exclusive_socket(self):
        # An ephemeral socket isolates this test from the actual player.
        with s.Local(('127.0.0.1',0),s.Handler) as server:
            with self.assertRaises(OSError):
                with s.Local(server.server_address,s.Handler):
                    self.fail('Two listeners on one port')


class TransportTest(unittest.TestCase):
    def test_piano_rom(self):
        import dynamics
        self.assertEqual([i for i in range(16) if s.INST16[i]!=s.INST16_V3[i]],[8])
        names=[s.INST16_V3[i]['name'] for i in (8,14,3)]
        self.assertEqual(names,['Acoustic Piano','Electric Piano','YM Piano'])
        cfg=s.config(dict(DEFAULT,pianoRom=True,wave=8,calibrated=True))
        self.assertTrue(cfg['ymRom'])
        for w in range(16):
            curve=dynamics.table(w,cfg)
            self.assertIs(curve,dynamics.ESTIMATED if w==8 else dynamics.TABLES[w])
        self.assertIs(dynamics.table(8,dict(cfg,pianoRom=False)),dynamics.TABLES[8])
        self.assertEqual([dynamics.code(8,dynamics.amplitude(8,i/15,cfg),cfg)
                          for i in range(16)],list(range(16)))

    def test_inst16_all_slots_and_keys(self):
        import live
        from small_patch import K
        cfg=s.config(dict(DEFAULT,ymRom=True,wave=15,tail=-1,env=dict(mode='adsr')))
        score=live.Score([(0,1,60,80)],cfg,Event())
        score.at[0]=1  # Feed synthetic register events instead of the fixture note.
        k=0
        for key in range(21,109):
            step=hw.PITCH_STEPS[4000000][key]
            for wave in range(16):
                score.pending[0].append((0,(key,step,wave*16+15,wave==0)))
                for _ in range(14):
                    if score.deadline()==float('inf'):break
                    before=score.tones_sent[0]&15
                    writes,_=score.pop(score.deadline())
                    for c,op,v in writes:
                        self.assertLess(v,128)
                        if op!=5:self.assertEqual(before,0)
                        if op==6:k=K[v]
                        if op<5:
                            mask=15<<(4*op)
                            k=(k&~mask)|(K[v]&mask)
                self.assertEqual(score.deadline(),float('inf'))
                self.assertEqual(score.tones_sent[0]&15,15)
                self.assertEqual(min(k,2**20-k),step)
                self.assertEqual(((k>>19)<<3)|(score.tones_sent[0]>>4),wave)
        with self.assertRaises(ValueError):s.config(dict(DEFAULT,wave=8))
        with self.assertRaises(ValueError):s.config(dict(DEFAULT,wave=16,ymRom=True))

    def test_live_adsr_bank_change(self):
        import live
        cfg=s.config(dict(DEFAULT,ymRom=True,env=dict(mode='adsr',ar=6,dr=7,sl=2,rr=7,
                                                     eg=True,period=4,waves=[8,12,4,13,-1])))
        score=live.Score([(0,.3,60,80)],cfg,Event())
        waves=[]
        while score.deadline()!=float('inf'):
            writes,g=score.pop(score.deadline())
            tone=g[0][2]
            if tone:
                w=(score.steps_sent[0]>>19)*8+score.tones_sent[0]//16
                self.assertEqual(w,tone//16)
                if not waves or waves[-1]!=w:waves.append(w)
        self.assertEqual(waves,[8,12,4,13])

    def test_piano_steal_does_not_retrigger_the_old_tail_at_the_new_pitch(self):
        import live
        cfg=s.config(dict(DEFAULT,pianoRom=True,wave=8,tail=-1,calibrated=True,
                          env=dict(mode='adsr',ar=12,dr=4,sl=2,rr=3,eg=False)))
        # The fifth key steals the quietest lane while it is still sounding.
        rows=[(0,1,k,v) for k,v in zip((60,62,64,65),(127,127,127,30))]
        rows.append((.1,.6,70,127))
        score=live.Score(rows,cfg,Event())
        score.refresh(0,seek=True)
        attacks=[]
        while score.deadline()!=float('inf'):
            before=score.tones_sent.copy()
            writes,_=score.pop(score.deadline())
            for ch,op,value in writes:
                if op!=5:
                    self.assertFalse(before[ch]&15)
                elif value&15 and not before[ch]&15:
                    attacks.append(score.steps_sent[ch])
        self.assertCountEqual(attacks,[(1<<20)-score.steps[key] for _,_,key,_ in rows])
        self.assertEqual(score.tones_sent,[0]*4)

    def test_damp_stays_at_old_pitch_and_bank_until_attack(self):
        cfg=s.config(dict(DEFAULT,pianoRom=True,wave=8,tail=-1,
                          env=dict(mode='adsr',ar=12,period=4,waves=[-1,-1,-1,-1,2])))
        memory={}
        attacks={80:15}
        prev=list(hw.note_events((0,60,60,80),6,cfg,attacks,memory))
        k=hw.PITCH_STEPS[cfg['clockHz']]
        # Releasing the new key during DAMP must not open it in RELEASE.
        short=list(hw.note_events((6,6.06,70,80),float('inf'),cfg,attacks,memory.copy()))
        self.assertEqual(short[-1][1][2],0)
        self.assertTrue(all((key,step,on)==(60,k[60],False)
                            for _,(key,step,_,on) in short))
        current=list(hw.note_events((6,60,70,80),float('inf'),cfg,attacks,memory))
        at=next(i for i,(_,row) in enumerate(current) if row[3])
        self.assertGreater(at,0)
        level=prev[-1][1][2]&15
        for _,(key,step,tone,on) in current[:at]:
            self.assertEqual((key,step,on),(60,k[60],False))
            self.assertLess(tone&15,level)
            if tone:self.assertEqual(tone>>4,8)
            level=tone&15
        self.assertEqual(current[at][1][:2],(70,k[70]))
        self.assertTrue(any(row[2] for _,row in current[at:]))
        self.assertEqual(memory['level'],127)

    def test_two_envelope_types(self):
        import envelopes as env
        for old in ('ym','opll','piano','other'):
            with self.assertRaises(ValueError):env.validate(dict(mode=old))
        for bad in [dict(waves=[1,2,3,4]),dict(waves=[0]*4+[8]),dict(period=0),
                    dict(ar=16),dict(sl=-1),dict(ksl=4),dict(sus=1),dict(attack=8)]:
            with self.assertRaises(ValueError):env.validate(dict(mode='adsr',**bad))
        for rows in ([[1]]*4, [[0]]*4+[[]], [[16]]*5, [[0]*33]*5):
            with self.assertRaises(ValueError):env.validate(dict(mode='draw',curves=rows))

    def test_carrier_states(self):
        import opll as eg
        from itertools import groupby
        e=dict(eg.INIT,ar=6,dr=7,sl=2,rr=7,period=4)
        trace=list(eg.trace(e,60,15000,30000))
        self.assertEqual([k for k,_ in groupby(st for _,st,_ in trace)],
                         [eg.DAMP,eg.ATTACK,eg.DECAY,eg.SUSTAIN,eg.RELEASE])
        self.assertEqual(next(a for _,st,a in trace if st==eg.SUSTAIN),16)
        self.assertEqual(trace[-1][2],127)
        self.assertEqual(next(t for t,s,a in trace if s==eg.RELEASE),15001)
        for gate in (0,1,500,2000):
            trace=list(eg.trace(e,60,gate,20000))
            self.assertTrue(all(st==eg.RELEASE for t,st,_ in trace if t>gate))
        for hold,sus,rr in [(True,False,3),(False,False,7),(False,True,5),(True,True,5)]:
            self.assertEqual(eg.release_rate(dict(e,eg=hold,sus=sus,rr=3)),rr)
        self.assertEqual(list(eg.trace(dict(e,rr=0),60,15000,40000))[-1][2],16)
        self.assertEqual(list(eg.trace(dict(e,eg=False),60,15000,40000))[-1][2],127)

    def test_retrigger_and_clock(self):
        import opll as eg
        e=dict(eg.INIT,period=4)
        m={}
        list(eg.points(e,60,250,80,memory=m))
        self.assertEqual(m['level'],0)
        events=list(eg.points(e,60,250,origin=80,memory=m))
        self.assertEqual(events[0],(0,1,eg.DAMP))
        self.assertGreater(next(t for t,_,s in events if s==eg.DECAY),1)
        self.assertEqual(m['level'],127)
        def edges(period):
            return [(t,st) for t,_,st in eg.points(dict(e,ar=6,period=period),60,250)
                    if st in (eg.DECAY,eg.SUSTAIN,eg.RELEASE)][:2]
        self.assertEqual(edges(4),edges(250))
        self.assertLess(max(v for _,v,_ in eg.points(dict(e,vol=3),60,200)),.36)
        self.assertGreater(eg.scaling(dict(e,ksl=3),100)[1],0)
        self.assertGreater(len({v for _,v,_ in eg.points(dict(e,am=True),60,300) if v}),5)

    def test_draw_stages_and_interrupt(self):
        import envelopes as env
        e=env.validate(dict(mode='draw',period=10,curves=[[6],[12],[9],[15,5],[10]]))
        m={'draw_gain':.75}
        pts=list(env.points(e,60,50,memory=m))
        self.assertEqual([s for _,_,s in pts],[4,0,1,2,3,3,3])
        self.assertEqual([t for t,_,_ in pts],[0,10,20,30,50,60,70])
        self.assertEqual(pts[0][1],.5)
        self.assertEqual(m['draw_gain'],0)
        self.assertEqual(list(env.points(e,60,5,memory=m))[:2],[(0,.4,0),(5,.4,3)])

    def test_instant_damp_does_not_eat_short_note(self):
        import envelopes
        e=envelopes.validate(dict(mode='draw',period=40,curves=[[15],[10],[0],[0],[0]]))
        for gate in (11.72,35.16,40.):
            self.assertEqual(list(envelopes.points(e,60,gate,memory={'draw_gain':.4}))[0],
                             (0,1.,0))
        e['curves'][4]=[0,0]
        self.assertEqual(list(envelopes.points(e,60,100,memory={'draw_gain':.4}))[2],(80,1.,0))

    def test_eg_calibration(self):
        import dynamics as dyn
        for w in range(16):
            codes=[dyn.code(w,i/1000,dict(ymRom=True)) for i in range(1001)]
            self.assertEqual(codes,sorted(codes))
            self.assertEqual((codes[0],codes[1],codes[-1]),(0,0,15))
            self.assertEqual(dyn.code(w,.5,dict(ymRom=True,calibrated=False)),8)
            self.assertEqual(dyn.code(w,.5,dict(ymRom=True)),
                min(range(16),key=lambda i:abs(dyn.TABLES[w][0][i]-.5)))

    def test_song_mean_and_envelope(self):
        import dynamics as dyn, live, opll
        cfg=s.config(dict(DEFAULT,wave=0,ymRom=True,calibrated=True,env=dict(mode='adsr',sl=3,dr=8)))
        def profile(vs):
            seq=[(i,i+.5,60,v) for i,v in enumerate(vs)]
            return live.Score(seq,cfg,Event())
        a=profile([20,20,60,100])
        b=profile([20,60,100,100])
        self.assertEqual(a.song['raw'],[20,50,100])
        self.assertEqual(b.song['effective'],[20,70,100])
        self.assertGreater(a.attacks[60],b.attacks[60])
        self.assertAlmostEqual(a.attacks[100],1.)
        self.assertAlmostEqual(a.attacks[20],1/15)
        self.assertAlmostEqual(a.attacks[50],8/15)
        self.assertAlmostEqual(profile([80,80]).attacks[80],1.)
        self.assertEqual(a.attacks[0],0)
        for score in (a,b):
            points=list(opll.points(cfg['env'],60,500))
            gain=next(g for t,g,st in points if st==opll.SUSTAIN)
            self.assertAlmostEqual(gain,10**(-9/20))
            events=list(dyn.render(points,cfg,score.attacks[60]))
            sustain=next(v for t,v,st,w,c in events if st==opll.SUSTAIN)
            self.assertAlmostEqual(sustain,dyn.amplitude(0,score.attacks[60]*gain,cfg))
            self.assertEqual(events[-1][-1],0)
            score.refresh(30,seek=True)
            self.assertEqual(score.instrument(cfg)['dynamics'],score.initial['dynamics'])

    def test_envelopes_share_board_curve(self):
        import dynamics as dyn, envelopes as env
        for wave in range(16):
            cfg=s.config(dict(DEFAULT,ymRom=True,wave=wave,calibrated=True,env=dict(mode='adsr')))
            draw=dict(cfg,env=env.validate(dict(mode='draw',curves=[[15],[10],[5],[0],[0]])))
            for peak in [1/15,.5,1.]:
                pts=[(i,1-i/15,1) for i in range(16)]
                rows=list(dyn.preview(pts,cfg,peak))
                self.assertEqual(rows,list(dyn.preview(pts,draw,peak)))
                self.assertEqual([r[:5] for r in rows],list(dyn.render(pts,cfg,peak)))
                codes=[r[4] for r in rows]
                self.assertEqual(codes,sorted(codes,reverse=True))
                self.assertEqual(codes[-1],0)
                for _,target,_,_,c,estimate in rows:
                    amps=dyn.TABLES[wave][0]
                    self.assertEqual(estimate,amps[c])
                    self.assertAlmostEqual(abs(estimate-target),min(abs(a-target) for a in amps))
        # Changing wave at a stage boundary must also change the preview curve.
        cfg['env']['waves']=[0,2,4,5,6]
        for _,_,stage,w,c,estimate in dyn.preview([(i,.5,i) for i in range(5)],cfg,.5,1.):
            self.assertEqual(w,cfg['env']['waves'][stage])
            self.assertEqual(estimate,dyn.TABLES[w][0][c])

    def test_distribution_and_draw_ratios(self):
        import dynamics as dyn, envelopes
        cfg=s.config(dict(DEFAULT,wave=2,ymRom=True,calibrated=True,
                          env=dict(mode='draw',period=20,curves=[[15],[10],[5],[0],[0]])))
        def mapping(vs):
            return dyn.Mapping(dyn.stats([(0,1,60,v) for v in vs]),cfg)
        # Same min, mean and max but different concentrations around the mean.
        a=mapping([10,20,30,50,70,80,90])
        b=mapping([10,40,45,50,55,60,90])
        self.assertGreater(a[40],b[40])
        self.assertNotIn('_sorted',a.info)
        for m in (a,b,mapping([50]*4),mapping([10,10,20,80])):
            preview=dyn.Mapping(m.info,cfg)
            for v in m.info['effective']:
                self.assertEqual(preview[v],m[v])
            self.assertEqual(sorted(m[v] for v in range(128)),[m[v] for v in range(128)])
        def curve(pos):
            return list(dyn.render(envelopes.points(cfg['env'],60,100),cfg,pos))
        for v in [10,50,90]:
            rows=curve(a[v])
            for r,ratio in zip(rows,[1,2/3,1/3,0]):
                self.assertAlmostEqual(r[1],dyn.amplitude(2,a[v]*ratio,cfg))
            self.assertEqual(rows[-1][-1],0)
        self.assertGreater(curve(a[90])[1][-1],curve(a[50])[1][-1])
        for cap in [1,8,15]:
            cfg['volume']=cap
            m=mapping([1,*range(50,90),127])
            codes=[curve(m[v])[0][-1] for v in m.values]
            self.assertEqual(codes,sorted(codes))
            self.assertEqual(set(codes),set(range(1,cap+1)))

    def test_controller_weighting(self):
        from unittest.mock import patch
        import mido
        msgs=[]
        for cc,val in [(7,127),(11,64),(7,0)]:
            msgs.append(mido.Message('control_change',control=cc,value=val))
            msgs.extend(mido.Message('note_on',note=60,velocity=v,time=10) for v in (100,0))
        with patch('s11a.mido.MidiFile') as mid:
            mid.return_value.type=0
            mid.return_value.ticks_per_beat=480
            mid.return_value.merged_track=msgs
            notes=s.hw.parse(s.HERE/'index.html',Event())
        self.assertEqual(notes.raw,[100]*3)
        self.assertEqual(notes.muted,1)
        self.assertEqual(len(notes),2)
        self.assertAlmostEqual(notes[1][3],100*64/127)

    def test_live_instrument_same_bank_no_pitch_and_soft_switch(self):
        import live
        cfg=s.config(dict(DEFAULT,tail=-1,env=dict(mode='draw',curves=[[15],[15],[15],[0],[0]])))
        score=live.Score([(0,1,k,70) for k in (50,60,65,70)],cfg,Event())
        score.refresh(0,seek=True)
        self.assertEqual(len(score.pop(0)[0]),8)
        score.instrument(dict(cfg,wave=2))
        score.refresh(12)
        for ch in range(4):
            for tone in [60,57,54,51,0,35,38,41,44,47]:
                self.assertEqual(score.pop(score.deadline())[0],[(ch,5,tone)])
                self.assertGreaterEqual(sum(bool(v&15) for v in score.tones_sent),3)
        self.assertEqual(score.deadline(),60)
        for tone in [44,41,38,35,0]:
            self.assertEqual(score.pop(score.deadline())[0],[(i,5,tone) for i in range(4)])

    def test_late_targets_skip_stale_banks_and_never_reopen_after_off(self):
        import live
        cfg=s.config(dict(DEFAULT,pianoRom=True,wave=8,env=dict(mode='adsr')))
        score=live.Score([(0,1,60,80)],cfg,Event())
        score.at[0]=1
        k=score.steps[60]
        for tick,tone in [(0,143),(.3,47),(.5,31),(.8,138),(2,239),(2.08,0)]:
            score.pending[0].append((tick,(60,k,tone,False)))
        score.pop(0)
        self.assertEqual(score.pop(1.9)[0],[(0,5,10)])
        self.assertEqual(score.merged,2)
        commands=[]
        while score.deadline()!=float('inf'):
            commands.extend(score.pop(score.deadline())[0])
        self.assertTrue(all(op==5 and code<10 for _,op,code in commands))
        self.assertEqual(score.tones_sent,[0]*4)

    def test_switch_one_lane_does_not_block_other_three(self):
        import live
        cfg=s.config(dict(DEFAULT,pianoRom=True,wave=8,env=dict(mode='adsr')))
        score=live.Score([(0,1,60,80)],cfg,Event())
        score.at[0]=1
        for ch,q in enumerate(score.pending):
            q.append((0,(60,score.steps[60],143,True)))
            q.append((1 if not ch else 1.01,(60,score.steps[60],31 if not ch else 140,False)))
        score.pop(0)
        self.assertEqual(score.pop(1)[0],[(0,5,12)])
        self.assertEqual(score.pop(1.01)[0],[(i,5,12) for i in (1,2,3)])
        while score.deadline()!=float('inf'):
            self.assertTrue(all(c==0 for c,_,_ in score.pop(score.deadline())[0]))
        self.assertEqual(score.tones_sent,[31,12,12,12])

    def test_live_draw_silent_gap_and_steal(self):
        import live
        cfg=s.config(dict(DEFAULT,tail=-1,env=dict(mode='draw',period=20,curves=[[15,0,7,0],[12],[12],[15,0],[0]])))
        score=live.Score([(0,.2,60,64)],cfg,Event())
        score.refresh(1.8,seek=True)
        self.assertEqual(score.pop(1.8)[0],[(0,6,60)])
        self.assertEqual(score.pop(score.deadline())[0],[(0,5,55)])
        score=live.Score([(0,1,k,64) for k in (60,62,64,65)]+[(.1,.25,70,64)],cfg,Event())
        score.refresh(0,seek=True)
        notes=[]
        while score.deadline()!=float('inf'):
            _,group=score.pop(score.deadline())
            notes.extend(row[0] for row in group.values() if row[3])
        self.assertEqual(notes,[60,62,64,65,70])
        self.assertEqual(score.tones_sent,[0]*4)

    def test_piano_priority_rolled_chord(self):
        rows=[(i*.004,1,k,v) for i,(k,v) in enumerate(
            [(36,40),(48,25),(55,90),(60,20),(64,95),(76,45)])]
        cfg=s.config(DEFAULT)
        lanes=hw.allocate_lanes(rows,cfg,Event(),True)
        self.assertEqual({n[2] for lane in lanes for n in lane},{36,55,64,76})
        for lane in lanes:
            self.assertEqual(len(lane),1)
            tick,off,key,v=lane[0]
            self.assertIn((tick,off,key,v),[(a*60,b*60,k,x) for a,b,k,x in rows])
        self.assertEqual(sum(map(len,hw.allocate_lanes(rows,dict(cfg,pianoPriority=False),Event(),True))),6)
        self.assertEqual(hw.allocate_lanes(rows,cfg,Event(),False),
                         hw.allocate_lanes(rows,dict(cfg,pianoPriority=False),Event(),False))

    def test_piano_priority_holds_exposed_melody(self):
        rows=[(0,1,80,90)]+[(.12,.5,k,50) for k in (36,48,52,55)]
        lanes=hw.piano_lanes(rows,1,Event())
        self.assertEqual(len(next(lane for lane in lanes if lane[0][2]==80)),1)
        self.assertTrue({80,36,55}<={n[2] for lane in lanes for n in lane})
        # Fast separate strokes are not a simultaneous chord.
        single=[(i*.004,i*.004+.003,60,90) for i in range(12)]
        self.assertEqual(sum(map(len,hw.piano_lanes(single,1,Event()))),len(single))

    def test_precise_player_timing(self):
        import r2
        rows=[(.013,.11,60,80),(.314,.44,64,80),(.314,.8,71,100)]
        events=r2.arrange(rows,DEFAULT,Event())
        attacks=[(t/60,key) for t,g in events for key,_,_,on in g.values() if on]
        self.assertEqual([key for _,key in attacks],[60,64,71])
        for (actual,_),(desired,*_) in zip(attacks,rows):
            self.assertAlmostEqual(actual,desired,places=9)
        last={}
        for _,g in events:last.update(g)
        self.assertTrue(all(not row[2] for row in last.values()))

    def test_reuse_and_release(self):
        from unittest.mock import patch
        from contextlib import contextmanager
        t=s.Transport()
        entries=[]
        @contextmanager
        def link():
            entries.append('open')
            try:yield object()
            finally:entries.append('closed')
        with patch.object(s.hw,'link',link):
            with t.session() as one:pass
            with t.session() as two:self.assertIs(one,two)
            self.assertTrue(t.states['linked'])
            t.command('release',{})
            self.assertEqual(entries,['open','closed'])
            with self.assertRaises(IOError):
                with t.session():raise IOError('disconnect')
            self.assertFalse(t.states['linked'])
            self.assertEqual(entries,['open','closed']*2)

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
        self.assertEqual(s.config(DEFAULT),dict(DEFAULT,clockHz=4_000_000,pianoPriority=True))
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
