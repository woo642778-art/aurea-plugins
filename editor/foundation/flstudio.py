"""FL Studio foundation: patterns/step sequencer, piano roll, playlist,
mixer DSP, automation clips and tempo map.

Pure Python reference implementation.  FL conventions: PPQ = 96 ticks per
quarter note by default, 4 steps per beat (16th notes) in the step
sequencer, mixer levels in dB, pan -1..1.  Audio buffers are lists of
[L, R] float frames.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

DEFAULT_PPQ = 96


def note_freq(midi_pitch):
    return 440.0 * 2 ** ((midi_pitch - 69) / 12)


def db_to_gain(db):
    return 10 ** (db / 20.0)


def gain_to_db(gain):
    if gain <= 0:
        return -math.inf
    return 20 * math.log10(gain)


# --------------------------------------------------------------------------
# Tempo map
# --------------------------------------------------------------------------
@dataclass
class TempoPoint:
    tick: int
    bpm: float
    ramp: bool = False     # ramp linearly to the next point's bpm


class TempoMap:
    """Piecewise tempo: constant segments and linear BPM ramps.
    tick->seconds integrates 60/(ppq*bpm(tick)) analytically
    (log form for ramps)."""

    def __init__(self, points=((0, 130.0),), ppq=DEFAULT_PPQ):
        pts = [p if isinstance(p, TempoPoint) else TempoPoint(*p)
               for p in points]
        pts.sort(key=lambda p: p.tick)
        if not pts or pts[0].tick != 0:
            raise ValueError("tempo map must start at tick 0")
        if any(p.bpm <= 0 for p in pts):
            raise ValueError("bpm must be positive")
        self.points = pts
        self.ppq = ppq

    def bpm_at(self, tick):
        pts = self.points
        for a, b in zip(pts, pts[1:]):
            if a.tick <= tick < b.tick:
                if a.ramp:
                    u = (tick - a.tick) / (b.tick - a.tick)
                    return a.bpm + (b.bpm - a.bpm) * u
                return a.bpm
        return pts[-1].bpm


    def tick_to_seconds(self, tick):
        if tick < 0:
            raise ValueError("tick must be >= 0")
        total = 0.0
        pts = self.points
        for i, a in enumerate(pts):
            seg_end = pts[i + 1].tick if i + 1 < len(pts) else None
            if seg_end is None or tick <= seg_end:
                end_bpm = self.bpm_at(tick) if a.ramp else a.bpm
                # for ramp segment the slope is defined by the next point
                if a.ramp and i + 1 < len(pts):
                    nxt = pts[i + 1]
                    k = (nxt.bpm - a.bpm) / (nxt.tick - a.tick)
                    dt = tick - a.tick
                    if k == 0:
                        total += dt * 60.0 / (self.ppq * a.bpm)
                    else:
                        total += (60.0 / (self.ppq * k)) * math.log(
                            (a.bpm + k * dt) / a.bpm)
                else:
                    total += (tick - a.tick) * 60.0 / (self.ppq * a.bpm)
                return total
            # whole segment
            nxt = pts[i + 1]
            if a.ramp and nxt.bpm != a.bpm:
                k = (nxt.bpm - a.bpm) / (nxt.tick - a.tick)
                total += (60.0 / (self.ppq * k)) * math.log(nxt.bpm / a.bpm)
            else:
                total += (nxt.tick - a.tick) * 60.0 / (self.ppq * a.bpm)
        return total

    def seconds_to_tick(self, seconds):
        if seconds < 0:
            raise ValueError("seconds must be >= 0")
        lo, hi = 0.0, float(self.ppq * 4)
        while self.tick_to_seconds(hi) < seconds:
            hi *= 2
            if hi > 1e12:
                raise ValueError("seconds out of range")
        for _ in range(80):
            mid = (lo + hi) / 2
            if self.tick_to_seconds(mid) < seconds:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def ticks_per_bar(self, numerator=4, denominator=4):
        return self.ppq * 4 * numerator // denominator

    def bar_beat_tick(self, tick, numerator=4, denominator=4):
        bar_len = self.ticks_per_bar(numerator, denominator)
        beat_len = self.ppq * 4 // denominator
        bar = tick // bar_len
        rem = tick - bar * bar_len
        return (bar, rem // beat_len, rem % beat_len)



# --------------------------------------------------------------------------
# Piano roll notes -> MIDI events
# --------------------------------------------------------------------------
@dataclass
class Note:
    start: int                 # ticks
    duration: int              # ticks
    pitch: int                 # MIDI 0..127
    velocity: float = 0.8      # 0..1 (FL note velocity)
    channel: int = 0
    pan: float = 0.0           # -1..1 per-note pan
    slide: bool = False        # slide note (pitch glides, no retrigger)
    muted: bool = False

    def __post_init__(self):
        if not 0 <= self.pitch <= 127:
            raise ValueError("pitch out of MIDI range")
        if self.duration <= 0 or self.start < 0:
            raise ValueError("note start/duration invalid")

    @property
    def end(self):
        return self.start + self.duration


@dataclass
class MidiEvent:
    tick: int
    kind: str                  # note_on | note_off
    pitch: int
    velocity: int              # 0..127
    channel: int = 0


def notes_to_midi(notes, tempo_map=None):
    """Sorted MIDI events.  Note-offs precede note-ons at the same tick;
    an overlapping same pitch/channel forces an early note-off so the
    stream is always well-formed.  Slide notes emit no note-on (they
    retarget the sounding note) but do emit a pitch-bend-like marker
    event of kind 'slide'."""
    events = []
    sounding = {}              # (channel, pitch) -> end tick
    for n in sorted((n for n in notes if not n.muted),
                    key=lambda n: (n.start, n.pitch)):
        key = (n.channel, n.pitch)
        if n.slide:
            events.append(MidiEvent(n.start, "slide", n.pitch,
                                    int(round(n.velocity * 127)), n.channel))
            continue
        if key in sounding and sounding[key] > n.start:
            events.append(MidiEvent(n.start, "note_off", n.pitch, 0, n.channel))
        events.append(MidiEvent(n.start, "note_on", n.pitch,
                                max(1, int(round(n.velocity * 127))),
                                n.channel))
        events.append(MidiEvent(n.end, "note_off", n.pitch, 0, n.channel))
        sounding[key] = n.end
    order = {"note_off": 0, "slide": 1, "note_on": 2}
    events.sort(key=lambda e: (e.tick, order[e.kind], e.pitch))
    # drop duplicate note-offs created by forced retrigger at same tick
    deduped, seen = [], set()
    for e in events:
        sig = (e.tick, e.kind, e.pitch, e.channel)
        if e.kind == "note_off" and sig in seen:
            continue
        seen.add(sig)
        deduped.append(e)
    return deduped


def quantize_notes(notes, grid_ticks, strength=1.0):
    """Pull note starts toward the grid by `strength` (0..1)."""
    out = []
    for n in notes:
        snapped = round(n.start / grid_ticks) * grid_ticks
        new_start = int(round(n.start + (snapped - n.start) * strength))
        out.append(Note(new_start, n.duration, n.pitch, n.velocity,
                        n.channel, n.pan, n.slide, n.muted))
    return out


def transpose_notes(notes, semitones, scale=None, root=0):
    """Transpose; with a scale (pitch classes) snap results into scale."""
    out = []
    for n in notes:
        p = n.pitch + semitones
        if scale:
            pcs = {(root + s) % 12 for s in scale}
            while p % 12 not in pcs:
                p += 1 if semitones >= 0 else -1
        out.append(Note(n.start, n.duration, max(0, min(127, p)),
                        n.velocity, n.channel, n.pan, n.slide, n.muted))
    return out


def arpeggiate(chord_pitches, start, step_ticks, count, pattern="up",
               velocity=0.8, gate=0.9):
    if not chord_pitches:
        return []
    seq = list(chord_pitches)
    if pattern == "down":
        seq = seq[::-1]
    elif pattern == "updown":
        seq = seq + seq[-2:0:-1] if len(seq) > 2 else seq + seq[::-1]
    elif pattern != "up":
        raise ValueError(f"unknown arp pattern {pattern!r}")
    return [Note(start + i * step_ticks, max(1, int(step_ticks * gate)),
                 seq[i % len(seq)], velocity) for i in range(count)]


# --------------------------------------------------------------------------
# Pattern / step sequencer
# --------------------------------------------------------------------------
@dataclass
class StepChannel:
    name: str
    steps: list = field(default_factory=list)   # velocity 0..1, 0 = off
    pitch: int = 60
    mixer_track: int = 1
    muted: bool = False


@dataclass
class Pattern:
    name: str
    length_steps: int = 16
    channels: list = field(default_factory=list)     # StepChannel
    notes: list = field(default_factory=list)        # piano-roll Notes
    ppq: int = DEFAULT_PPQ

    @property
    def step_ticks(self):
        return self.ppq // 4          # 16th notes

    @property
    def length_ticks(self):
        return self.length_steps * self.step_ticks

    def step_notes(self, swing=0.0):
        """Step-sequencer hits as Notes.  swing 0..1 delays odd 16ths by
        up to half a step (FL swing knob approximation)."""
        out = []
        for ci, ch in enumerate(self.channels):
            if ch.muted:
                continue
            for i in range(self.length_steps):
                vel = ch.steps[i] if i < len(ch.steps) else 0.0
                if vel <= 0:
                    continue
                delay = int(swing * 0.5 * self.step_ticks) if i % 2 == 1 else 0
                out.append(Note(i * self.step_ticks + delay, self.step_ticks,
                                ch.pitch, vel, channel=ci))
        return out

    def all_notes(self, swing=0.0):
        return self.step_notes(swing) + [n for n in self.notes if not n.muted]


# --------------------------------------------------------------------------
# Playlist
# --------------------------------------------------------------------------
@dataclass
class PlaylistClip:
    track: int
    start: int                 # ticks
    length: int                # ticks
    pattern: str | None = None
    automation: str | None = None
    offset: int = 0            # ticks into the source
    muted: bool = False

    @property
    def end(self):
        return self.start + self.length


class Playlist:
    def __init__(self, patterns=None, automations=None):
        self.patterns = patterns or {}        # name -> Pattern
        self.automations = automations or {}  # name -> AutomationClip
        self.clips = []
        self.track_muted = {}

    def add_clip(self, clip: PlaylistClip):
        if clip.pattern is not None and clip.pattern not in self.patterns:
            raise KeyError(f"unknown pattern {clip.pattern!r}")
        if clip.automation is not None and clip.automation not in self.automations:
            raise KeyError(f"unknown automation {clip.automation!r}")
        self.clips.append(clip)
        return clip

    def active_clips(self, tick):
        return [c for c in self.clips
                if not c.muted and not self.track_muted.get(c.track, False)
                and c.start <= tick < c.end]

    def overlaps(self):
        """Pairs of clips overlapping on the same track (FL allows this
        for pattern clips; reported for UI highlighting)."""
        out = []
        clips = sorted(self.clips, key=lambda c: (c.track, c.start))
        for a, b in zip(clips, clips[1:]):
            if a.track == b.track and b.start < a.end:
                out.append((a, b))
        return out

    def flatten_notes(self, swing=0.0):
        """All pattern clips expanded to absolute-tick notes, honouring
        clip offset/length (pattern loops inside long clips, notes are
        clipped at clip boundaries)."""
        out = []
        for clip in self.clips:
            if clip.muted or clip.pattern is None:
                continue
            if self.track_muted.get(clip.track, False):
                continue
            pat = self.patterns[clip.pattern]
            base_notes = pat.all_notes(swing)
            plen = pat.length_ticks
            first_loop = clip.offset // plen
            last_loop = (clip.offset + clip.length) // plen + 1
            for loop in range(first_loop, last_loop + 1):
                for n in base_notes:
                    src = loop * plen + n.start
                    rel = src - clip.offset
                    if rel < 0 or rel >= clip.length:
                        continue
                    dur = min(n.duration, clip.length - rel)
                    out.append(Note(clip.start + rel, dur, n.pitch,
                                    n.velocity, n.channel, n.pan,
                                    n.slide, n.muted))
        out.sort(key=lambda n: (n.start, n.pitch))
        return out

    def automation_value(self, name, tick, default=None):
        """Value of a named automation as placed on the playlist; the
        latest-starting active clip wins."""
        best, best_start = default, None
        for clip in self.clips:
            if clip.automation != name or clip.muted:
                continue
            if clip.start <= tick < clip.end:
                if best_start is None or clip.start > best_start:
                    best_start = clip.start
                    best = self.automations[name].value_at(
                        clip.offset + tick - clip.start)
        return best

    @property
    def length_ticks(self):
        return max((c.end for c in self.clips), default=0)


# --------------------------------------------------------------------------
# Automation clips
# --------------------------------------------------------------------------
@dataclass
class AutomationPoint:
    tick: int
    value: float               # 0..1 normalized
    tension: float = 0.0       # -1..1 curve bend toward next point
    curve: str = "linear"      # linear | smooth | step | single


class AutomationClip:
    def __init__(self, points, min_value=0.0, max_value=1.0):
        if not points:
            raise ValueError("automation needs at least one point")
        self.points = sorted(points, key=lambda p: p.tick)
        self.min_value = min_value
        self.max_value = max_value

    def normalized_at(self, tick):
        pts = self.points
        if tick <= pts[0].tick:
            return pts[0].value
        if tick >= pts[-1].tick:
            return pts[-1].value
        for a, b in zip(pts, pts[1:]):
            if a.tick <= tick < b.tick:
                if a.curve == "step":
                    return a.value
                u = (tick - a.tick) / (b.tick - a.tick)
                if a.curve == "smooth":
                    u = u * u * (3 - 2 * u)
                elif a.curve == "single":
                    # FL single-curve: power bend controlled by tension
                    power = 2 ** (a.tension * 3)
                    u = u ** power
                elif a.curve == "linear":
                    if a.tension:
                        power = 2 ** (a.tension * 2)
                        u = u ** power
                else:
                    raise ValueError(f"unknown automation curve {a.curve!r}")
                return a.value + (b.value - a.value) * u
        return pts[-1].value

    def value_at(self, tick):
        n = self.normalized_at(tick)
        return self.min_value + n * (self.max_value - self.min_value)

    def sample(self, start_tick, end_tick, count):
        if count < 2:
            return [self.value_at(start_tick)]
        return [self.value_at(start_tick + (end_tick - start_tick) * i / (count - 1))
                for i in range(count)]


# --------------------------------------------------------------------------
# Mixer DSP
# --------------------------------------------------------------------------
class GainEffect:
    def __init__(self, gain_db=0.0):
        self.gain_db = gain_db

    def process(self, buf, sample_rate):
        g = db_to_gain(self.gain_db)
        return [[l * g, r * g] for l, r in buf]


class PanEffect:
    """Constant-power pan law."""
    def __init__(self, pan=0.0):
        self.pan = max(-1.0, min(1.0, pan))

    def gains(self):
        angle = (self.pan + 1) * math.pi / 4
        return math.cos(angle), math.sin(angle)

    def process(self, buf, sample_rate):
        gl, gr = self.gains()
        # normalize so centre = unity per side
        gl, gr = gl * math.sqrt(2), gr * math.sqrt(2)
        return [[l * gl, r * gr] for l, r in buf]


class Biquad:
    """RBJ audio EQ cookbook biquad, stateful per channel."""

    def __init__(self, kind="peaking", freq=1000.0, q=0.7071, gain_db=0.0):
        self.kind = kind
        self.freq = freq
        self.q = q
        self.gain_db = gain_db
        self._state = [[0.0, 0.0, 0.0, 0.0] for _ in range(2)]  # x1,x2,y1,y2
        self._coeffs = None
        self._sr = None

    def coefficients(self, sample_rate):
        if self._coeffs is not None and self._sr == sample_rate:
            return self._coeffs
        w0 = 2 * math.pi * self.freq / sample_rate
        alpha = math.sin(w0) / (2 * self.q)
        cosw = math.cos(w0)
        A = 10 ** (self.gain_db / 40.0)
        if self.kind == "lowpass":
            b0, b1, b2 = (1 - cosw) / 2, 1 - cosw, (1 - cosw) / 2
            a0, a1, a2 = 1 + alpha, -2 * cosw, 1 - alpha
        elif self.kind == "highpass":
            b0, b1, b2 = (1 + cosw) / 2, -(1 + cosw), (1 + cosw) / 2
            a0, a1, a2 = 1 + alpha, -2 * cosw, 1 - alpha
        elif self.kind == "peaking":
            b0, b1, b2 = 1 + alpha * A, -2 * cosw, 1 - alpha * A
            a0, a1, a2 = 1 + alpha / A, -2 * cosw, 1 - alpha / A
        elif self.kind == "lowshelf":
            s = 2 * math.sqrt(A) * alpha
            b0 = A * ((A + 1) - (A - 1) * cosw + s)
            b1 = 2 * A * ((A - 1) - (A + 1) * cosw)
            b2 = A * ((A + 1) - (A - 1) * cosw - s)
            a0 = (A + 1) + (A - 1) * cosw + s
            a1 = -2 * ((A - 1) + (A + 1) * cosw)
            a2 = (A + 1) + (A - 1) * cosw - s
        elif self.kind == "highshelf":
            s = 2 * math.sqrt(A) * alpha
            b0 = A * ((A + 1) + (A - 1) * cosw + s)
            b1 = -2 * A * ((A - 1) + (A + 1) * cosw)
            b2 = A * ((A + 1) + (A - 1) * cosw - s)
            a0 = (A + 1) - (A - 1) * cosw + s
            a1 = 2 * ((A - 1) - (A + 1) * cosw)
            a2 = (A + 1) - (A - 1) * cosw - s
        elif self.kind == "notch":
            b0, b1, b2 = 1.0, -2 * cosw, 1.0
            a0, a1, a2 = 1 + alpha, -2 * cosw, 1 - alpha
        else:
            raise ValueError(f"unknown biquad kind {self.kind!r}")
        self._coeffs = (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)
        self._sr = sample_rate
        return self._coeffs

    def magnitude_response(self, freq, sample_rate):
        b0, b1, b2, a1, a2 = self.coefficients(sample_rate)
        w = 2 * math.pi * freq / sample_rate
        # |H(e^jw)| via complex arithmetic
        z1 = complex(math.cos(w), -math.sin(w))
        z2 = z1 * z1
        h = (b0 + b1 * z1 + b2 * z2) / (1 + a1 * z1 + a2 * z2)
        return abs(h)

    def process(self, buf, sample_rate):
        b0, b1, b2, a1, a2 = self.coefficients(sample_rate)
        out = []
        for frame in buf:
            oframe = [0.0, 0.0]
            for ch in range(2):
                x = frame[ch]
                x1, x2, y1, y2 = self._state[ch]
                y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
                self._state[ch] = [x, x1, y, y1]
                oframe[ch] = y
            out.append(oframe)
        return out

    def reset(self):
        self._state = [[0.0, 0.0, 0.0, 0.0] for _ in range(2)]


class Compressor:
    """Feed-forward compressor, linked stereo peak envelope."""

    def __init__(self, threshold_db=-18.0, ratio=4.0, attack_ms=10.0,
                 release_ms=100.0, knee_db=0.0, makeup_db=0.0):
        self.threshold_db = threshold_db
        self.ratio = ratio
        self.attack_ms = attack_ms
        self.release_ms = release_ms
        self.knee_db = knee_db
        self.makeup_db = makeup_db
        self._envelope = 0.0
        self.gain_reduction_db = 0.0

    def _static_curve(self, level_db):
        """Gain reduction (dB, <= 0) for an input level, soft knee."""
        over = level_db - self.threshold_db
        slope = 1.0 / self.ratio - 1.0
        if self.knee_db > 0 and abs(over) <= self.knee_db / 2:
            return slope * (over + self.knee_db / 2) ** 2 / (2 * self.knee_db)
        if over <= 0:
            return 0.0
        return slope * over

    def process(self, buf, sample_rate):
        att = math.exp(-1.0 / (self.attack_ms / 1000.0 * sample_rate))
        rel = math.exp(-1.0 / (self.release_ms / 1000.0 * sample_rate))
        makeup = db_to_gain(self.makeup_db)
        out = []
        for l, r in buf:
            peak = max(abs(l), abs(r))
            coeff = att if peak > self._envelope else rel
            self._envelope = coeff * self._envelope + (1 - coeff) * peak
            level_db = gain_to_db(max(self._envelope, 1e-12))
            gr = self._static_curve(level_db)
            self.gain_reduction_db = gr
            g = db_to_gain(gr) * makeup
            out.append([l * g, r * g])
        return out

    def reset(self):
        self._envelope = 0.0


class Delay:
    def __init__(self, delay_samples=0, feedback=0.3, mix=0.3):
        self.delay_samples = int(delay_samples)
        self.feedback = feedback
        self.mix = mix
        self._line = [[0.0, 0.0] for _ in range(max(1, self.delay_samples))]
        self._pos = 0

    def process(self, buf, sample_rate):
        if self.delay_samples <= 0:
            return [list(f) for f in buf]
        out = []
        for l, r in buf:
            dl, dr = self._line[self._pos]
            self._line[self._pos] = [l + dl * self.feedback,
                                     r + dr * self.feedback]
            self._pos = (self._pos + 1) % len(self._line)
            out.append([l * (1 - self.mix) + dl * self.mix,
                        r * (1 - self.mix) + dr * self.mix])
        return out


@dataclass
class MixerChannel:
    name: str
    gain_db: float = 0.0
    pan: float = 0.0
    muted: bool = False
    solo: bool = False
    effects: list = field(default_factory=list)   # insert chain, in order
    sends: dict = field(default_factory=dict)     # target name -> level 0..1.25


class Mixer:
    """Channels + sends + master.  Signal flow per channel:
    input (+ send returns from other channels) -> insert effects ->
    fader gain -> pan -> master sum; sends tap post-fader/post-pan and
    land pre-insert on the target (FL behaviour).  Send graph must be
    acyclic; evaluation is topological."""

    def __init__(self, sample_rate=44100):
        self.sample_rate = sample_rate
        self.channels = {}
        self.master = MixerChannel("Master")

    def add_channel(self, channel: MixerChannel):
        if channel.name in self.channels or channel.name == "Master":
            raise ValueError(f"duplicate mixer channel {channel.name!r}")
        self.channels[channel.name] = channel
        return channel

    def _order(self):
        # channel depends on channels that send INTO it
        deps = {name: set() for name in self.channels}
        for name, ch in self.channels.items():
            for target in ch.sends:
                if target not in self.channels:
                    raise KeyError(f"send target {target!r} not in mixer")
                deps[target].add(name)
        order, state = [], {}

        def visit(name, stack):
            if state.get(name) == 2:
                return
            if state.get(name) == 1:
                raise ValueError(f"send cycle: {' -> '.join(stack + [name])}")
            state[name] = 1
            for dep in deps[name]:
                visit(dep, stack + [name])
            state[name] = 2
            order.append(name)

        for name in self.channels:
            visit(name, [])
        return order

    def render(self, inputs, frames=None):
        """inputs: {channel_name: stereo buffer}.  Returns master buffer."""
        if frames is None:
            frames = max((len(b) for b in inputs.values()), default=0)
        solo_active = any(c.solo for c in self.channels.values())
        post = {}          # name -> post-fader buffer
        send_sums = {name: [[0.0, 0.0] for _ in range(frames)]
                     for name in self.channels}
        for name in self._order():
            ch = self.channels[name]
            buf = [[0.0, 0.0] for _ in range(frames)]
            src = inputs.get(name, [])
            for i in range(min(frames, len(src))):
                buf[i][0] += src[i][0]
                buf[i][1] += src[i][1]
            for i in range(frames):
                buf[i][0] += send_sums[name][i][0]
                buf[i][1] += send_sums[name][i][1]
            if ch.muted or (solo_active and not ch.solo):
                post[name] = [[0.0, 0.0] for _ in range(frames)]
                continue
            for fx in ch.effects:
                buf = fx.process(buf, self.sample_rate)
            g = db_to_gain(ch.gain_db)
            gl, gr = PanEffect(ch.pan).gains()
            gl, gr = gl * math.sqrt(2), gr * math.sqrt(2)
            buf = [[l * g * gl, r * g * gr] for l, r in buf]
            post[name] = buf
            for target, level in ch.sends.items():
                acc = send_sums[target]
                for i in range(frames):
                    acc[i][0] += buf[i][0] * level
                    acc[i][1] += buf[i][1] * level
        # master: sum of channels that do not send onwards are still
        # routed to master in FL unless their master send is disabled;
        # here every channel sums to master plus send targets already
        # received their copy (documented simplification: set a channel's
        # gain and use sends for parallel processing).
        master_buf = [[0.0, 0.0] for _ in range(frames)]
        sent_targets = set()
        for ch in self.channels.values():
            sent_targets.update(ch.sends)
        for name, buf in post.items():
            # channels that exist purely as send returns still sum to
            # master (that is how FL send tracks work)
            for i in range(frames):
                master_buf[i][0] += buf[i][0]
                master_buf[i][1] += buf[i][1]
        if self.master.muted:
            return [[0.0, 0.0] for _ in range(frames)]
        for fx in self.master.effects:
            master_buf = fx.process(master_buf, self.sample_rate)
        g = db_to_gain(self.master.gain_db)
        return [[l * g, r * g] for l, r in master_buf]


def render_notes_to_buffer(notes, tempo_map, sample_rate=44100,
                           waveform="sine", tail_seconds=0.1):
    """Tiny synth rendering notes (for audition/tests): sine/triangle/
    saw with exponential decay envelope, velocity and per-note pan."""
    if not notes:
        return []
    end_tick = max(n.end for n in notes)
    total = int((tempo_map.tick_to_seconds(end_tick) + tail_seconds)
                * sample_rate)
    buf = [[0.0, 0.0] for _ in range(total)]
    for n in notes:
        if n.muted or n.slide:
            continue
        start_s = tempo_map.tick_to_seconds(n.start)
        dur_s = tempo_map.tick_to_seconds(n.end) - start_s
        start_i = int(start_s * sample_rate)
        count = int((dur_s + tail_seconds) * sample_rate)
        freq = note_freq(n.pitch)
        gl, gr = PanEffect(n.pan).gains()
        for i in range(count):
            idx = start_i + i
            if idx >= total:
                break
            t = i / sample_rate
            phase = (freq * t) % 1.0
            if waveform == "sine":
                s = math.sin(2 * math.pi * freq * t)
            elif waveform == "triangle":
                s = 2 * abs(2 * phase - 1) - 1
            elif waveform == "saw":
                s = 2 * phase - 1
            else:
                raise ValueError(f"unknown waveform {waveform!r}")
            env = math.exp(-3.0 * t / max(dur_s, 1e-6)) if t > dur_s else \
                min(1.0, t / 0.005)
            amp = s * env * n.velocity * 0.5
            buf[idx][0] += amp * gl
            buf[idx][1] += amp * gr
    return buf
