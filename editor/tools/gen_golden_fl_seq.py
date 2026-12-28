#!/usr/bin/env python3
"""Golden vectors for patch 0025 (FL Studio sequencer Kotlin port).

Runs the Python original (foundation/flstudio.py) only; writes
editor/verify/golden_fl_seq.json with full double precision.

Scope of the port: TempoMap, Note/MIDI conversion, quantize/transpose/
arpeggiate, Pattern step sequencer, Playlist flatten/automation lookup,
AutomationClip curves, Delay, Mixer (channels/sends/solo/master) and
note rendering (render_notes_to_buffer).  The DSP inserts themselves
were ported in patch 0019 (golden_fl_dsp.json).

Re-run:  python3 editor/tools/gen_golden_fl_seq.py
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundation"))

import flstudio as fl  # noqa: E402


def note_dict(n):
    return {"start": n.start, "duration": n.duration, "pitch": n.pitch,
            "velocity": n.velocity, "channel": n.channel, "pan": n.pan,
            "slide": n.slide, "muted": n.muted}


def tempo_case():
    points = [(0, 120.0, True), (384, 60.0, False), (768, 180.0, False)]
    tm = fl.TempoMap(points)
    ticks = [0, 96, 192, 383, 384, 576, 768, 1152, 3840]
    seconds = [0.0, 0.25, 1.0, 2.5, 7.3]
    return {
        "points": [list(p) for p in points], "ppq": tm.ppq,
        "bpm_at": [[t, tm.bpm_at(t)] for t in ticks],
        "tick_to_seconds": [[t, tm.tick_to_seconds(t)] for t in ticks],
        "seconds_to_tick": [[s, tm.seconds_to_tick(s)] for s in seconds],
        "ticks_per_bar": [[n, d, tm.ticks_per_bar(n, d)]
                          for n, d in [(4, 4), (3, 4), (6, 8)]],
        "bar_beat_tick": [[t, list(tm.bar_beat_tick(t))]
                          for t in [0, 96, 383, 384, 1000]],
    }


def midi_case():
    notes = [
        fl.Note(0, 96, 60, 0.8, channel=0),
        fl.Note(48, 96, 60, 0.5, channel=0),      # overlap -> forced off
        fl.Note(144, 48, 60, 1.0, channel=0),     # same tick as prev end
        fl.Note(192, 48, 64, 0.25, channel=0, slide=True),
        fl.Note(192, 48, 67, 0.0, channel=1),     # velocity floor 1
        fl.Note(240, 48, 72, 0.9, channel=0, muted=True),
    ]
    events = fl.notes_to_midi(notes)
    return {"notes": [note_dict(n) for n in notes],
            "events": [{"tick": e.tick, "kind": e.kind, "pitch": e.pitch,
                        "velocity": e.velocity, "channel": e.channel}
                       for e in events]}


def edit_cases():
    notes = [fl.Note(36, 24, 60), fl.Note(60, 24, 61), fl.Note(100, 24, 62)]
    quant = fl.quantize_notes(notes, 24, strength=0.5)
    quant_full = fl.quantize_notes(notes, 24, strength=1.0)
    major = [0, 2, 4, 5, 7, 9, 11]
    up = fl.transpose_notes([fl.Note(0, 24, 61), fl.Note(0, 24, 126)], 2,
                            scale=major, root=0)
    down = fl.transpose_notes([fl.Note(0, 24, 61), fl.Note(0, 24, 1)], -2,
                              scale=major, root=0)
    plain = fl.transpose_notes([fl.Note(0, 24, 126)], 5)
    arps = {}
    for pattern in ("up", "down", "updown"):
        arps[pattern] = [note_dict(n) for n in
                         fl.arpeggiate([60, 64, 67], 96, 24, 8,
                                       pattern=pattern, velocity=0.7,
                                       gate=0.5)]
    arps["updown2"] = [note_dict(n) for n in
                       fl.arpeggiate([60, 64], 0, 24, 5, pattern="updown")]
    return {
        "quantize_input": [note_dict(n) for n in notes],
        "quantize_half": [note_dict(n) for n in quant],
        "quantize_full": [note_dict(n) for n in quant_full],
        "transpose_up_scale": [note_dict(n) for n in up],
        "transpose_down_scale": [note_dict(n) for n in down],
        "transpose_plain_clamp": [note_dict(n) for n in plain],
        "arpeggiate": arps,
    }


def pattern_case():
    pat = fl.Pattern("P1", length_steps=16, channels=[
        fl.StepChannel("Kick", [1.0, 0, 0, 0, 0.8, 0, 0, 0,
                                1.0, 0, 0, 0, 0.8, 0, 0, 0.5], pitch=36),
        fl.StepChannel("Hat", [0.4] * 16, pitch=42),
        fl.StepChannel("Muted", [1.0] * 16, pitch=50, muted=True),
    ], notes=[fl.Note(24, 48, 60, 0.9), fl.Note(96, 48, 62, muted=True)])
    return {
        "step_ticks": pat.step_ticks, "length_ticks": pat.length_ticks,
        "step_notes_swing0": [note_dict(n) for n in pat.step_notes(0.0)],
        "step_notes_swing05": [note_dict(n) for n in pat.step_notes(0.5)],
        "all_notes_swing025": [note_dict(n) for n in pat.all_notes(0.25)],
    }


def playlist_case():
    pat = fl.Pattern("P1", length_steps=16, channels=[
        fl.StepChannel("Kick", [1.0] + [0] * 3 + [0.8] + [0] * 11,
                       pitch=36),
    ], notes=[fl.Note(288, 96, 65, 0.7, channel=2)])
    auto = fl.AutomationClip([fl.AutomationPoint(0, 0.2),
                              fl.AutomationPoint(384, 0.9)],
                             min_value=0.0, max_value=2.0)
    pl = fl.Playlist(patterns={"P1": pat}, automations={"gain": auto})
    pl.add_clip(fl.PlaylistClip(track=0, start=384, length=768,
                                pattern="P1", offset=96))
    pl.add_clip(fl.PlaylistClip(track=1, start=0, length=384,
                                pattern="P1", muted=True))
    pl.add_clip(fl.PlaylistClip(track=2, start=0, length=384,
                                pattern="P1"))
    pl.track_muted[2] = True
    pl.add_clip(fl.PlaylistClip(track=3, start=0, length=768,
                                automation="gain"))
    pl.add_clip(fl.PlaylistClip(track=4, start=384, length=384,
                                automation="gain", offset=192))
    pl.add_clip(fl.PlaylistClip(track=0, start=768, length=384,
                                pattern="P1"))
    return {
        "flatten_swing0": [note_dict(n) for n in pl.flatten_notes(0.0)],
        "length_ticks": pl.length_ticks,
        "overlaps": [[a.track, a.start, b.track, b.start]
                     for a, b in pl.overlaps()],
        "active_at_500": [[c.track, c.start] for c in pl.active_clips(500)],
        "automation_value": [[t, pl.automation_value("gain", t, default=-1.0)]
                             for t in [0, 192, 384, 576, 900]],
    }


def automation_case():
    clip = fl.AutomationClip([
        fl.AutomationPoint(0, 0.0, tension=0.5, curve="linear"),
        fl.AutomationPoint(96, 1.0, curve="smooth"),
        fl.AutomationPoint(192, 0.25, curve="step"),
        fl.AutomationPoint(288, 0.75, tension=-0.5, curve="single"),
        fl.AutomationPoint(384, 0.5),
    ], min_value=-12.0, max_value=12.0)
    ticks = [-10, 0, 24, 48, 96, 144, 192, 240, 288, 336, 384, 500]
    return {
        "normalized_at": [[t, clip.normalized_at(t)] for t in ticks],
        "value_at": [[t, clip.value_at(t)] for t in ticks],
        "sample": clip.sample(0, 384, 9),
    }


def delay_case():
    frames = [[1.0 if i == 0 else 0.0, 0.5 if i == 2 else 0.0]
              for i in range(24)]
    d = fl.Delay(delay_samples=4, feedback=0.5, mix=0.3)
    out = d.process([list(f) for f in frames], 48000)
    zero = fl.Delay(delay_samples=0, feedback=0.5, mix=0.3)
    zero_out = zero.process([list(f) for f in frames], 48000)
    # Quirk: changing delay_samples after construction does not resize
    # the line; only <= 0 switches to passthrough.
    quirk = fl.Delay(delay_samples=4, feedback=0.0, mix=1.0)
    quirk.process([[1.0, 1.0]] + [[0.0, 0.0]] * 3, 48000)
    quirk.delay_samples = 100
    quirk_out = quirk.process([[0.0, 0.0]] * 6, 48000)
    quirk.delay_samples = 0
    quirk_off = quirk.process([[0.25, -0.25]], 48000)
    return {"input": frames, "output": out, "zero_output": zero_out,
            "quirk_output": quirk_out, "quirk_off": quirk_off}


def mixer_case():
    frames = 32
    kick = [[math.sin(i * 0.9), math.sin(i * 0.9) * 0.5]
            for i in range(frames)]
    bass = [[0.4 * math.cos(i * 0.3), 0.4 * math.sin(i * 0.3)]
            for i in range(frames)]

    def build(solo=False, mute_bass=False):
        mix = fl.Mixer(sample_rate=48000)
        mix.add_channel(fl.MixerChannel(
            "1", gain_db=-3.0, pan=-0.5, sends={"Echo": 0.4}))
        mix.add_channel(fl.MixerChannel(
            "2", gain_db=0.0, pan=0.5, muted=mute_bass, solo=solo,
            sends={"Echo": 0.25}))
        echo = fl.MixerChannel("Echo", gain_db=-6.0)
        echo.effects.append(fl.Delay(delay_samples=5, feedback=0.4,
                                     mix=1.0))
        mix.add_channel(echo)
        mix.master.gain_db = -1.0
        return mix

    normal = build().render({"1": kick, "2": bass})
    solo = build(solo=True).render({"1": kick, "2": bass})
    muted = build(mute_bass=True).render({"1": kick, "2": bass})
    cycle = fl.Mixer()
    cycle.add_channel(fl.MixerChannel("A", sends={"B": 0.5}))
    cycle.add_channel(fl.MixerChannel("B", sends={"A": 0.5}))
    try:
        cycle.render({"A": [[0.0, 0.0]]})
        cycle_error = None
    except ValueError as e:
        cycle_error = str(e)
    return {"kick": kick, "bass": bass, "normal": normal, "solo": solo,
            "muted": muted, "cycle_error": cycle_error}


def render_case():
    tm = fl.TempoMap([(0, 120.0)])
    notes = [
        fl.Note(0, 96, 69, 0.8, pan=-0.5),
        fl.Note(96, 48, 72, 0.6, pan=0.5),
        fl.Note(144, 96, 64, 1.0, slide=True),   # skipped, extends end
        fl.Note(192, 48, 76, 0.9, muted=True),   # skipped
    ]
    out = {}
    for wave in ("sine", "triangle", "saw"):
        buf = fl.render_notes_to_buffer(notes, tm, sample_rate=8000,
                                        waveform=wave, tail_seconds=0.05)
        probes = [[i, buf[i][0], buf[i][1]]
                  for i in range(0, len(buf), 97)]
        out[wave] = {
            "frames": len(buf),
            "peak": max(max(abs(l), abs(r)) for l, r in buf),
            "sum": sum(l + r for l, r in buf),
            "probes": probes,
        }
    return {"notes": [note_dict(n) for n in notes], "sample_rate": 8000,
            "tail_seconds": 0.05, "waveforms": out,
            "note_freq": [[p, fl.note_freq(p)] for p in (36, 60, 69, 96)]}


def main():
    golden = {
        "tempo": tempo_case(),
        "midi": midi_case(),
        "edits": edit_cases(),
        "pattern": pattern_case(),
        "playlist": playlist_case(),
        "automation": automation_case(),
        "delay": delay_case(),
        "mixer": mixer_case(),
        "render": render_case(),
    }
    path = ROOT / "verify" / "golden_fl_seq.json"
    path.write_text(json.dumps(golden, indent=1) + "\n", encoding="utf-8")

    def count(v):
        if isinstance(v, dict):
            return sum(count(x) for x in v.values())
        if isinstance(v, list):
            return sum(count(x) for x in v)
        return 1 if isinstance(v, (int, float)) and not isinstance(v, bool) else 0

    print(f"wrote {path} numeric scalars={count(golden)}")


if __name__ == "__main__":
    main()
