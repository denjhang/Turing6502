"""Single USB writer. Instrument changes never reopen the port or seek."""
from bisect import bisect_right
from collections import deque
from math import inf
from time import perf_counter_ns

import s11a
import r2


class Score:
    def __init__(self, notes, cfg, cancel):
        self.lanes = s11a.allocate_lanes(notes, cfg, cancel, True)
        self.velocities = sorted({n[3] for n in notes})
        self.steps = s11a.PITCH_STEPS[cfg['clockHz']]
        self.finish = 0
        self.last_notes = []
        for lane in self.lanes:
            prev = 0
            for start, off, key, _ in lane:
                if cancel.is_set():
                    return
                step = self.steps[key]
                if cfg.get('ymRom') and step >= 1<<19:
                    raise ValueError('Inst16 requires pitches below half the per-voice rate.')
                r2.plan(prev, step)  # Populate the pitch planner cache before starting QPC.
                prev = step
            if lane:
                self.last_notes.append(lane[-1])
        self.at = [0]*4
        self.pending = [deque() for _ in range(4)]
        self.steps_sent = [0]*4
        self.tones_sent = [0]*4
        self.instrument(cfg)

    def instrument(self, cfg):
        self.cfg = cfg
        self.attacks = s11a.velocity_map([(0,0,0,v) for v in self.velocities], cfg['volume'])
        self.finish = max(note[1] for note in self.last_notes)
        for note in self.last_notes:
            for tick, _ in s11a.note_events(note, inf, cfg, self.attacks):
                self.finish = max(self.finish, tick)
        return dict(cfg=cfg, duration=self.finish/60,
                    velocity=[self.velocities[0], self.velocities[-1],
                              min(self.attacks.values()), max(self.attacks.values())])

    def next_note(self, ch):
        i = self.at[ch]
        return self.lanes[ch][i][0] if i < len(self.lanes[ch]) else inf

    def deadline(self):
        return min(min(self.next_note(ch), q[0][0] if q else inf)
                   for ch,q in enumerate(self.pending))

    def refresh(self, tick, seek=False):
        """Replace only the remaining envelope. Never restart the current note."""
        for ch,lane in enumerate(self.lanes):
            if seek:
                self.at[ch] = bisect_right(lane, tick, key=lambda n:n[0])
            i = self.at[ch]
            if not i:
                continue
            q = self.pending[ch]
            if not seek and not q and not self.tones_sent[ch]:
                continue  # Finished notes must stay silent.
            q.clear()
            note = lane[i-1]
            for t,row in s11a.note_events(note,self.next_note(ch),self.cfg,self.attacks):
                if t <= tick:
                    key,step,tone,_ = row
                    if q:q.clear()
                    q.append((tick,(key,step,tone,seek)))
                else:
                    q.append((t,row))
            if seek and len(q)==1 and not q[0][1][2]:
                q.clear()

    def pop(self, tick):
        writes,group = [],{}
        for ch,q in enumerate(self.pending):
            if self.next_note(ch)==tick:
                note = self.lanes[ch][self.at[ch]]
                self.at[ch] += 1
                q.clear()
                q.extend(s11a.note_events(note,self.next_note(ch),self.cfg,self.attacks))
            if not q or q[0][0]!=tick:
                continue
            _,row = q.popleft()
            _,step,tone,on = row
            pitch = step
            if self.cfg.get('ymRom'):
                # Virtual wave bit 3 is K19 on the U4 address bus. Never put
                # bit 7 into a 7-bit tone request. Keep direction during rests.
                if not tone:
                    pitch = self.steps_sent[ch]
                elif tone & 128:
                    pitch = (1<<20)-step
            if pitch != self.steps_sent[ch] and (on or self.cfg.get('ymRom')):
                writes.extend((ch,op,v) for op,v in r2.plan(self.steps_sent[ch],pitch))
                self.steps_sent[ch] = pitch
            physical = tone & 127
            if physical != self.tones_sent[ch]:
                writes.append((ch,5,physical))
                self.tones_sent[ch] = physical
            group[ch] = row
        return writes,group


def stream(score, offset, updates, cancel, changed):
    score.refresh(offset, seek=True)
    def run(until, start):
        while not cancel.is_set():
            tick = score.deadline()
            now = perf_counter_ns()
            pos = offset+(now-start)*60/1e9-1
            if updates and offset <= pos < tick:
                cfg = updates.pop()
                changed(**score.instrument(cfg))
                score.refresh(pos)
                continue
            target = score.finish if tick == inf else tick
            deadline = start + round((target-offset+1)*1e9/60)
            if now < deadline:
                until(min(now+5_000_000,deadline))
            elif tick == inf:
                break
            else:
                yield score.pop(tick)
    return run
