import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import flstudio as fl

PPQ = fl.DEFAULT_PPQ


class TestTempoMap(unittest.TestCase):
    def test_constant_tempo(self):
        tm = fl.TempoMap([(0, 120.0)])
        self.assertAlmostEqual(tm.tick_to_seconds(PPQ), 0.5)       # 1 beat
        self.assertAlmostEqual(tm.tick_to_seconds(PPQ * 4), 2.0)   # 1 bar
        self.assertAlmostEqual(tm.seconds_to_tick(2.0), PPQ * 4, places=4)

    def test_tempo_change_and_ramp_vs_numeric_integration(self):
        tm = fl.TempoMap([fl.TempoPoint(0, 120.0, ramp=True),
                          fl.TempoPoint(PPQ * 8, 60.0),
                          fl.TempoPoint(PPQ * 16, 180.0)])
        self.assertAlmostEqual(tm.bpm_at(PPQ * 4), 90.0)
        # numeric integration check of the analytic ramp integral
        total, steps = 0.0, 20000
        end = PPQ * 20
        for i in range(steps):
            tick = end * (i + 0.5) / steps
            total += (end / steps) * 60.0 / (PPQ * tm.bpm_at(tick))
        self.assertAlmostEqual(tm.tick_to_seconds(end), total, places=3)
        self.assertAlmostEqual(
            tm.seconds_to_tick(tm.tick_to_seconds(1234)), 1234, places=3)

    def test_bar_beat(self):
        tm = fl.TempoMap([(0, 130.0)])
        self.assertEqual(tm.bar_beat_tick(PPQ * 4 + PPQ + 12), (1, 1, 12))
        self.assertEqual(tm.ticks_per_bar(3, 4), PPQ * 3)


class TestNotes(unittest.TestCase):
    def test_midi_events_order_and_retrigger(self):
        notes = [fl.Note(0, 96, 60, 0.5), fl.Note(96, 96, 60, 1.0),
                 fl.Note(48, 96, 64), fl.Note(0, 96, 67, muted=True)]
        events = fl.notes_to_midi(notes)
        kinds = [(e.tick, e.kind, e.pitch) for e in events]
        self.assertIn((0, "note_on", 60), kinds)
        self.assertNotIn(67, [e.pitch for e in events])
        # off before on at tick 96
        at96 = [k for k in kinds if k[0] == 96]
        self.assertEqual(at96[0][1], "note_off")
        vel = [e.velocity for e in events
               if e.kind == "note_on" and e.pitch == 60]
        self.assertEqual(vel, [64, 127])
        # overlapping same pitch: forced off, stream stays balanced
        overlap = fl.notes_to_midi([fl.Note(0, 192, 60), fl.Note(96, 96, 60)])
        ons = sum(1 for e in overlap if e.kind == "note_on")
        offs = sum(1 for e in overlap if e.kind == "note_off")
        self.assertEqual(ons, 2)
        self.assertGreaterEqual(offs, 2)

    def test_slide_note_no_retrigger(self):
        events = fl.notes_to_midi([fl.Note(0, 192, 60),
                                   fl.Note(96, 96, 64, slide=True)])
        self.assertEqual([e.kind for e in events],
                         ["note_on", "slide", "note_off"])

    def test_quantize_transpose_scale_arp(self):
        notes = [fl.Note(30, 24, 60), fl.Note(70, 24, 61)]
        q = fl.quantize_notes(notes, 24)
        self.assertEqual([n.start for n in q], [24, 72])
        half = fl.quantize_notes(notes, 24, strength=0.5)
        self.assertEqual(half[0].start, 27)
        major = [0, 2, 4, 5, 7, 9, 11]
        t = fl.transpose_notes([fl.Note(0, 24, 60)], 1, scale=major, root=0)
        self.assertEqual(t[0].pitch, 62)   # C# snapped up to D
        arp = fl.arpeggiate([60, 64, 67], 0, 24, 6, pattern="updown")
        self.assertEqual([n.pitch for n in arp], [60, 64, 67, 64, 60, 64])
        self.assertAlmostEqual(fl.note_freq(69), 440.0)
        self.assertAlmostEqual(fl.note_freq(81), 880.0)


class TestPatternPlaylist(unittest.TestCase):
    def make_pattern(self):
        pat = fl.Pattern("Beat", 16, channels=[
            fl.StepChannel("Kick", [1, 0, 0, 0] * 4, pitch=36),
            fl.StepChannel("Hat", [0.5] * 16, pitch=42),
        ])
        pat.notes = [fl.Note(0, PPQ, 60)]
        return pat

    def test_step_sequencer_and_swing(self):
        pat = self.make_pattern()
        notes = pat.step_notes()
        kicks = [n for n in notes if n.pitch == 36]
        self.assertEqual([n.start for n in kicks],
                         [0, PPQ, PPQ * 2, PPQ * 3])
        swung = pat.step_notes(swing=1.0)
        hats = sorted(n.start for n in swung if n.pitch == 42)
        self.assertEqual(hats[0], 0)
        self.assertEqual(hats[1], 24 + 12)   # odd 16th delayed half step

    def test_playlist_flatten_loop_offset_clip(self):
        pat = self.make_pattern()
        pl = fl.Playlist({"Beat": pat})
        # clip twice the pattern length starting at bar 2
        pl.add_clip(fl.PlaylistClip(0, PPQ * 4, pat.length_ticks * 2,
                                    pattern="Beat"))
        notes = pl.flatten_notes()
        melody = [n for n in notes if n.pitch == 60]
        self.assertEqual([n.start for n in melody],
                         [PPQ * 4, PPQ * 4 + pat.length_ticks])
        # offset clip: starts mid-pattern, truncated at clip end
        pl2 = fl.Playlist({"Beat": pat})
        pl2.add_clip(fl.PlaylistClip(0, 0, PPQ, pattern="Beat",
                                     offset=PPQ))
        notes2 = pl2.flatten_notes()
        self.assertTrue(all(0 <= n.start < PPQ for n in notes2))
        self.assertTrue(all(n.end <= PPQ for n in notes2))
        # kick at pattern tick PPQ lands at clip start
        self.assertIn(0, [n.start for n in notes2 if n.pitch == 36])
        # muted track contributes nothing
        pl.track_muted[0] = True
        self.assertEqual(pl.flatten_notes(), [])
        self.assertEqual(pl.active_clips(PPQ * 4), [])

    def test_playlist_automation_and_overlap(self):
        auto = fl.AutomationClip([fl.AutomationPoint(0, 0.0),
                                  fl.AutomationPoint(PPQ * 4, 1.0)],
                                 min_value=200, max_value=8000)
        pl = fl.Playlist(automations={"Cutoff": auto})
        pl.add_clip(fl.PlaylistClip(1, PPQ * 4, PPQ * 4,
                                    automation="Cutoff"))
        pl.add_clip(fl.PlaylistClip(1, PPQ * 6, PPQ * 4,
                                    automation="Cutoff"))
        self.assertAlmostEqual(pl.automation_value("Cutoff", PPQ * 6),
                               200.0)  # later clip restarts the curve
        self.assertEqual(len(pl.overlaps()), 1)
        self.assertIsNone(pl.automation_value("Cutoff", 0))


class TestAutomation(unittest.TestCase):
    def test_curves(self):
        lin = fl.AutomationClip([fl.AutomationPoint(0, 0.0),
                                 fl.AutomationPoint(100, 1.0)])
        self.assertAlmostEqual(lin.normalized_at(25), 0.25)
        step = fl.AutomationClip([fl.AutomationPoint(0, 0.2, curve="step"),
                                  fl.AutomationPoint(100, 0.9)])
        self.assertAlmostEqual(step.normalized_at(99), 0.2)
        smooth = fl.AutomationClip([fl.AutomationPoint(0, 0.0, curve="smooth"),
                                    fl.AutomationPoint(100, 1.0)])
        self.assertLess(smooth.normalized_at(25), 0.25)
        self.assertAlmostEqual(smooth.normalized_at(50), 0.5)
        bent = fl.AutomationClip([fl.AutomationPoint(0, 0.0, tension=1.0,
                                                     curve="single"),
                                  fl.AutomationPoint(100, 1.0)])
        self.assertLess(bent.normalized_at(50), 0.2)   # late rise
        bent2 = fl.AutomationClip([fl.AutomationPoint(0, 0.0, tension=-1.0,
                                                      curve="single"),
                                   fl.AutomationPoint(100, 1.0)])
        self.assertGreater(bent2.normalized_at(50), 0.8)  # early rise
        scaled = fl.AutomationClip([fl.AutomationPoint(0, 0.5)],
                                   min_value=-12, max_value=12)
        self.assertAlmostEqual(scaled.value_at(999), 0.0)


class TestDSP(unittest.TestCase):
    SR = 44100

    def test_pan_constant_power(self):
        for pan in (-1.0, -0.5, 0.0, 0.5, 1.0):
            gl, gr = fl.PanEffect(pan).gains()
            self.assertAlmostEqual(gl * gl + gr * gr, 1.0, places=9)
        out = fl.PanEffect(-1.0).process([[1.0, 1.0]], self.SR)
        self.assertAlmostEqual(out[0][1], 0.0, places=9)
        self.assertAlmostEqual(out[0][0], math.sqrt(2), places=9)

    def test_biquad_responses(self):
        peak = fl.Biquad("peaking", 1000, q=1.0, gain_db=6.0)
        self.assertAlmostEqual(
            fl.gain_to_db(peak.magnitude_response(1000, self.SR)), 6.0,
            places=4)
        self.assertAlmostEqual(
            fl.gain_to_db(peak.magnitude_response(50, self.SR)), 0.0,
            delta=0.2)
        lp = fl.Biquad("lowpass", 1000)
        self.assertAlmostEqual(lp.magnitude_response(0, self.SR), 1.0,
                               places=6)
        self.assertLess(fl.gain_to_db(lp.magnitude_response(10000, self.SR)),
                        -30)
        hp = fl.Biquad("highpass", 1000)
        self.assertLess(hp.magnitude_response(10, self.SR), 0.01)
        self.assertAlmostEqual(hp.magnitude_response(20000, self.SR), 1.0,
                               delta=0.05)
        # process: DC through lowpass settles to DC
        buf = [[1.0, 1.0]] * 5000
        out = fl.Biquad("lowpass", 1000).process(buf, self.SR)
        self.assertAlmostEqual(out[-1][0], 1.0, places=3)

    def test_compressor_gain_reduction(self):
        comp = fl.Compressor(threshold_db=-18, ratio=4.0,
                             attack_ms=0.1, release_ms=50)
        loud = [[0.9, 0.9]] * 4410    # about -0.9 dBFS
        out = comp.process(loud, self.SR)
        # static curve: over = 17.1 dB, GR = -(3/4)*17.1 = -12.8 dB
        self.assertAlmostEqual(comp.gain_reduction_db, -12.8, delta=0.5)
        self.assertLess(abs(out[-1][0]), 0.3)
        quiet = fl.Compressor(threshold_db=-18, ratio=4.0)
        out = quiet.process([[0.01, 0.01]] * 1000, self.SR)
        self.assertAlmostEqual(out[-1][0], 0.01, places=6)
        self.assertAlmostEqual(quiet.gain_reduction_db, 0.0)

    def test_delay_echo(self):
        d = fl.Delay(delay_samples=4, feedback=0.0, mix=0.5)
        buf = [[1.0, 1.0]] + [[0.0, 0.0]] * 7
        out = d.process(buf, self.SR)
        self.assertAlmostEqual(out[0][0], 0.5)
        self.assertAlmostEqual(out[4][0], 0.5)
        self.assertAlmostEqual(out[1][0], 0.0)


class TestMixer(unittest.TestCase):
    SR = 44100

    def test_send_chain_and_master(self):
        mixer = fl.Mixer(self.SR)
        mixer.add_channel(fl.MixerChannel("Synth", gain_db=0.0,
                                          sends={"Verb": 0.5}))
        mixer.add_channel(fl.MixerChannel(
            "Verb", gain_db=0.0, effects=[fl.GainEffect(-6.0)]))
        buf = [[1.0, 1.0]] * 16
        out = mixer.render({"Synth": buf}, frames=16)
        # direct 1.0 + send 0.5 through -6dB (~0.501) = 1.2506
        self.assertAlmostEqual(out[0][0], 1.0 + 0.5 * 10 ** (-6 / 20),
                               places=6)

    def test_mute_solo_and_cycle(self):
        mixer = fl.Mixer(self.SR)
        mixer.add_channel(fl.MixerChannel("A", solo=True))
        mixer.add_channel(fl.MixerChannel("B"))
        out = mixer.render({"A": [[1.0, 1.0]], "B": [[1.0, 1.0]]}, frames=1)
        self.assertAlmostEqual(out[0][0], 1.0)   # only soloed A
        mixer2 = fl.Mixer(self.SR)
        mixer2.add_channel(fl.MixerChannel("A", sends={"B": 0.5}))
        mixer2.add_channel(fl.MixerChannel("B", sends={"A": 0.5}))
        with self.assertRaises(ValueError):
            mixer2.render({"A": [[1.0, 1.0]]}, frames=1)

    def test_channel_eq_insert_affects_output(self):
        mixer = fl.Mixer(self.SR)
        mixer.add_channel(fl.MixerChannel(
            "Kick", effects=[fl.Biquad("lowpass", 200)]))
        # 5 kHz sine should be strongly attenuated vs 50 Hz
        def sine(freq):
            return [[math.sin(2 * math.pi * freq * i / self.SR)] * 2
                    for i in range(4410)]
        hi = mixer.render({"Kick": sine(5000)}, frames=4410)
        mixer.channels["Kick"].effects[0].reset()
        lo = mixer.render({"Kick": sine(50)}, frames=4410)
        rms = lambda b: math.sqrt(sum(x[0] ** 2 for x in b[-1000:]) / 1000)
        self.assertLess(rms(hi), rms(lo) * 0.1)


class TestRender(unittest.TestCase):
    def test_note_render_pitch_and_envelope(self):
        tm = fl.TempoMap([(0, 120.0)])
        buf = fl.render_notes_to_buffer([fl.Note(0, PPQ, 69, 1.0)], tm,
                                        sample_rate=44100)
        self.assertGreater(len(buf), 22050)        # > 0.5 s incl. tail
        peak = max(abs(f[0]) for f in buf)
        self.assertGreater(peak, 0.2)
        self.assertLessEqual(peak, 0.51)
        # zero crossings in first 0.25 s ~ 2 * 440 * 0.25
        seg = buf[:11025]
        crossings = sum(1 for a, b in zip(seg, seg[1:])
                        if a[0] <= 0 < b[0] or a[0] >= 0 > b[0])
        self.assertAlmostEqual(crossings, 220, delta=6)


if __name__ == "__main__":
    unittest.main()
