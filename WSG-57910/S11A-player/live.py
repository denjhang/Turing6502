"""Single USB writer. Instrument changes never reopen the port or seek."""
from bisect import bisect_right
from collections import deque
from math import inf
from time import perf_counter_ns

import s11a
import envelopes
import dynamics
import r2

# 60 timeline units per second. Only the affected lane changes level.
RAMP_INTERVAL = .06 * .65
RAMP_STEP = 3
PREPARE_WINDOW = .06 * 50
PREPARE_GUARD_NS = 2_500_000


def bank_step(step, tone):
    return (1 << 20) - step if tone & 128 else step


class Score:
    def __init__(self, notes, cfg, cancel):
        self.lanes = s11a.allocate_lanes(notes, cfg, cancel, True)
        self.song = dynamics.stats(notes)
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
                if cfg.get('ymRom'):
                    rev = (1<<20)-step
                    r2.plan((-prev) & 0xfffff, rev)
                    r2.plan(step, rev)
                    r2.plan(rev, step)
                prev = step
            if lane:
                self.last_notes.append(lane[-1])
        self.at = [0]*4
        self.eg_before = [{} for _ in self.lanes]
        self.eg_after = [{} for _ in self.lanes]
        self.pending = [deque() for _ in range(4)]
        self.steps_sent = [0]*4
        self.tones_sent = [0]*4
        self.targets = [None]*4
        self.due = [inf]*4
        self.sounding = [None]*4
        self.rising = [False]*4
        self.merged = 0
        self.late_ns = 0
        self.prepared = 0
        self.initial = self.instrument(cfg)

    def instrument(self, cfg):
        self.cfg = cfg
        self.checked = [None]*4
        self.attacks = dynamics.Mapping(self.song,cfg)
        self.finish = max(note[1] for note in self.last_notes)
        for note in self.last_notes:
            for tick, _ in s11a.note_events(note, inf, cfg, self.attacks):
                self.finish = max(self.finish, tick)
        lo,_,hi = self.song['raw']
        return dict(cfg=cfg, duration=self.finish/60, dynamics=self.attacks.info,
                    velocity=[lo,hi,1 if lo<hi else cfg['volume'],cfg['volume']])

    def next_note(self, ch):
        i = self.at[ch]
        return self.lanes[ch][i][0] if i < len(self.lanes[ch]) else inf

    def musical_deadline(self):
        return min(min(self.next_note(ch), q[0][0] if q else inf)
                   for ch,q in enumerate(self.pending))

    def deadline(self):
        return min(self.musical_deadline(), min(self.due))

    def prepare(self, now):
        """Use a genuine rest to write K. Never move a volume edge forward."""
        if not self.cfg.get('ymRom'):
            return
        for ch in sorted(range(4), key=self.next_note):
            start = self.next_note(ch)
            if start > now + PREPARE_WINDOW:
                break
            i = self.at[ch]
            if (self.checked[ch] == i or self.pending[ch] or
                    self.due[ch] != inf or self.tones_sent[ch] & 15):
                continue
            self.checked[ch] = i
            lane = self.lanes[ch]
            limit = lane[i+1][0] if i+1 < len(lane) else inf
            # Do not advance the live EG. DAMP may refer to the previous key,
            # and the first audible stage can override the preset's bank.
            rows = s11a.note_events(lane[i], limit, self.cfg, self.attacks,
                                   self.eg_after[ch].copy())
            first = next((row for _,row in rows if row[2] & 15), None)
            if not first or first[0] != lane[i][2]:
                continue
            pitch = bank_step(first[1], first[2])
            ops = r2.plan(self.steps_sent[ch], pitch)
            if len(ops) > 1:
                self.steps_sent[ch] = pitch
                self.prepared += 1
                return [(ch,op,v) for op,v in ops]

    def refresh(self, tick, seek=False):
        """Replace only the remaining envelope. Never restart the current note."""
        switch_at = tick
        for ch,lane in enumerate(self.lanes):
            if seek:
                self.at[ch] = bisect_right(lane, tick, key=lambda n:n[0])
            i = self.at[ch]
            if not i:
                continue
            q = self.pending[ch]
            if not seek and not q and not self.tones_sent[ch] and self.due[ch]==inf:
                continue  # Finished notes must stay silent.
            q.clear()
            note = lane[i-1]
            if seek:
                self.eg_before[ch] = {}
                # Reconstruct residual EG attenuation for re-key at this note.
                for n in range(i-1):
                    start,off,key,v = lane[n]
                    self.eg_before[ch]['peak']=self.attacks[v]
                    until = (lane[n+1][0]-start)/.06
                    for _ in envelopes.points(self.cfg['env'],key,(off-start)/.06,until,start/.06,self.eg_before[ch]):
                        pass
            self.eg_after[ch] = self.eg_before[ch].copy()
            for t,row in s11a.note_events(note,self.next_note(ch),self.cfg,self.attacks,self.eg_after[ch]):
                if t <= tick:
                    key,step,tone,_ = row
                    if q:q.clear()
                    q.append((tick,(key,step,tone,seek)))
                else:
                    q.append((t,row))
            if seek and len(q)==1 and not q[0][1][2]:
                q.clear()
            if not seek and q and q[0][0]==tick and self.tones_sent[ch]&15:
                # Stagger held voices on a live edit. Key-off and a new attack
                # still take precedence. Skip any expired intermediate stages.
                row = q[0][1]
                if row[2] and row[2]>>4 != self.sounding[ch][2]>>4:
                    at = min(switch_at, max(tick,note[1]))
                    while len(q)>1 and q[1][0]<=at:
                        q.popleft()
                    q[0] = (at,q[0][1])
                    switch_at += 10*RAMP_INTERVAL

    def collect(self, tick):
        for ch,q in enumerate(self.pending):
            if self.next_note(ch)==tick:
                note = self.lanes[ch][self.at[ch]]
                self.at[ch] += 1
                q.clear()
                self.eg_before[ch] = self.eg_after[ch]
                self.eg_after[ch] = self.eg_before[ch].copy()
                q.extend(s11a.note_events(note,self.next_note(ch),self.cfg,self.attacks,self.eg_after[ch]))
            if not q or q[0][0]!=tick:
                continue
            if self.due[ch]!=inf:
                self.merged += 1
            self.targets[ch] = q.popleft()[1]
            self.due[ch] = min(tick, self.due[ch])

    def advance(self, ch, now, writes, realtime=False):
        key,step,tone,on = self.targets[ch]
        old = self.sounding[ch]
        volume = self.tones_sent[ch] & 15
        self.due[ch] = inf
        # K19 doubles as the wave bank. A zero-volume event has no bank.
        pitch = bank_step(step,tone)
        if not tone and self.cfg.get('ymRom'):
            pitch = self.steps_sent[ch]
        # Never expose a different table or partially written K at full level.
        # Do not queue a stale fade-in: every step consults the latest target.
        if volume and (not tone or old[2]>>4 != tone>>4 or self.steps_sent[ch]!=pitch):
            level = max(0,volume-RAMP_STEP)
            key,step = old[:2]
            tone = (old[2] & 0xf0) | level if level else 0
            on = False
            self.rising[ch] = bool(self.targets[ch][2])
            if level or self.targets[ch][2]:
                self.due[ch] = now + RAMP_INTERVAL
        else:
            if pitch != self.steps_sent[ch]:
                writes.extend((ch,op,v) for op,v in r2.plan(self.steps_sent[ch],pitch))
                self.steps_sent[ch] = pitch
                if realtime and tone:
                    # Finish the whole K transaction muted. Recheck the score
                    # after ACK before opening the gate, even for a table hit.
                    self.due[ch] = now
                    return None
            self.targets[ch] = (key,step,tone,False)
            if self.rising[ch] and (tone & 15) > volume + RAMP_STEP:
                tone = (tone & 0xf0) | (volume + RAMP_STEP)
                self.due[ch] = now + RAMP_INTERVAL
            else:
                self.rising[ch] = False
        physical = tone & 127
        if physical != self.tones_sent[ch]:
            writes.append((ch,5,physical))
            self.tones_sent[ch] = physical
        self.sounding[ch] = (key,step,tone,on)
        return self.sounding[ch]

    def pop(self, tick, realtime=False):
        # Collapse expired targets BEFORE encoding them against actual K.
        # Skipping already encoded nibble writes would corrupt the next pitch.
        if tick==inf:
            raise ValueError('No pending events')
        while (at := self.musical_deadline()) <= tick:
            self.collect(at)
        writes,group = [],{}
        # With actual USB I/O, reconsider overdue events between lanes.
        # Keep same-time notes together in the offline score exporter.
        for ch in sorted(range(4), key=self.due.__getitem__):
            if self.due[ch] > tick:
                break
            row = self.advance(ch,tick,writes,realtime)
            if row is not None:
                group[ch] = row
            if realtime and writes:
                break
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
                if tick != inf and deadline-now >= PREPARE_GUARD_NS:
                    writes = score.prepare(pos)
                    if writes:
                        yield writes, {}
                        continue
                until(min(now+10_000_000,deadline))
            elif tick == inf:
                break
            else:
                score.late_ns = max(score.late_ns, now-deadline)
                yield score.pop(max(tick,pos),realtime=True)
    return run
