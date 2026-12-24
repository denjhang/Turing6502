"""Deterministic scheduling tests. No USB access and no audio."""
from collections import deque
from threading import Event
from unittest import TestCase
from unittest.mock import patch

import live
import server
import r2
from small_patch import K


def preset(wave=8):
    return server.config(dict(wave=wave,tail=-1,volume=15,decay=1,speed=1,
                              pianoRom=True,calibrated=False,
                              env=dict(mode='draw',period=15,curves=[[15],[15],[15],[0],[0]])))


class StreamTest(TestCase):
    def setUp(self):
        self.now=0
        self.cancel=Event()
        self.changes=deque(maxlen=1)

    def wait(self, until):
        self.assertGreater(until,self.now)
        self.now=until

    def run_score(self,score):
        with patch.object(live,'perf_counter_ns',lambda:self.now):
            blocks=live.stream(score,0,self.changes,self.cancel,lambda **kw:None)
            for writes,group in blocks(self.wait,0):
                if writes:
                    yield self.now,writes,group
                    self.now+=250_000*len(writes)

    def test_idle_preparation_never_opens_gate_early(self):
        score=live.Score([(.1,.25,60,80)],preset(),self.cancel)
        groups=list(self.run_score(score))
        when,writes,group=groups[0]
        self.assertEqual(group,{})
        self.assertEqual(score.prepared,1)
        self.assertEqual(writes,[(0,op,v) for op,v in r2.plan(0,(1<<20)-score.steps[60])])
        first=groups[1]
        self.assertLess(when,first[0]-20_000_000)
        self.assertAlmostEqual(first[0]/1e9,.1+1/60,places=7)
        self.assertEqual(first[1],[(0,5,15)])
        self.assertEqual(score.tones_sent,[0]*4)

    def test_live_edit_after_preparation_uses_confirmed_k(self):
        score=live.Score([(.1,.25,60,80)],preset(),self.cancel)
        events=self.run_score(score)
        first=next(events)
        self.assertTrue(all(op!=5 for _,op,_ in first[1]))
        self.changes.append(preset(2))
        self.assertEqual(next(events)[1],[(0,6,60)])
        self.assertEqual(next(events)[1],[(0,5,47)])
        list(events)
        self.assertEqual(score.steps_sent[0],K[60])

    def test_stall_mid_pitch_cannot_reopen_an_expired_note(self):
        # An entire note expires while the bridge finishes its first pitch.
        score=live.Score([(0,.025,60,80),(.12,.28,67,80)],preset(),self.cancel)
        events=self.run_score(score)
        first=next(events)
        self.assertTrue(all(op!=5 for _,op,_ in first[1]))
        self.now+=43_000_000
        attacks=[row[0] for _,_,group in events for row in group.values()
                 if row[2]&15 and row[3]]
        self.assertEqual(attacks,[67])
        self.assertEqual(score.tones_sent,[0]*4)

    def test_no_lookahead_into_an_active_voice(self):
        score=live.Score([(0,.18,60,80),(.18,.29,67,80)],preset(),self.cancel)
        levels=[0]*4
        for _,writes,_ in self.run_score(score):
            for ch,op,value in writes:
                if op==5:
                    levels[ch]=value&15
                else:
                    self.assertEqual(levels[ch],0)
        self.assertEqual(levels,[0]*4)

    def test_preparation_checks_the_attack_stage_override(self):
        cfg=preset(2)
        cfg['env']['waves'][0]=8
        score=live.Score([(.1,.16,68,80)],cfg,self.cancel)
        events=self.run_score(score)
        next(events)
        self.assertEqual(score.steps_sent[0],(1<<20)-score.steps[68])
        self.assertEqual(score.prepared,1)
        self.assertEqual(next(events)[1],[(0,5,15)])
        list(events)
        self.assertEqual(score.steps_sent[0],score.steps[68])

    def test_slow_request_diagnostic_counts_only_playback(self):
        from unittest.mock import Mock
        from contextlib import nullcontext
        port=Mock(fault=False)
        port.read_byte.return_value=0
        stats=dict(maxRequestMs=0,requestsOver5ms=0)
        def blocks(wait,start):
            yield [(2,5,0)],{}
        with patch.object(r2,'music_timer',return_value=nullcontext(None)), \
             patch.object(r2.time,'perf_counter_ns',side_effect=[0,100_000_000,142_000_000]):
            r2.perform(port,blocks,self.cancel,Mock(),Mock(),Mock(),timing=stats)
        self.assertEqual(stats['lastSlow'],dict(at=.1,voice=2,op=5,ms=42))
        self.assertEqual(stats['requestsOver5ms'],1)
        self.assertEqual(stats['maxRequestMs'],42)

    def test_after_a_long_ack_other_lanes_recheck_key_off(self):
        score=live.Score([(0,.02,k,80) for k in (50,60,65,70)],preset(3),self.cancel)
        events=self.run_score(score)
        self.assertEqual(len(next(events)[1]),1)
        self.now+=45_000_000
        self.assertFalse(any(op==5 and v&15 for _,writes,_ in events for _,op,v in writes))
