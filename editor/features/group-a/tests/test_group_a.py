import math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import particles as P, audio_anim as A, color_grade as C, plugin_tools as T

class Particles(unittest.TestCase):
    def test_presets_valid_and_distinct(self):
        self.assertGreaterEqual(len(P.PRESETS), 12)
        for name in P.PRESETS: P.preset(name)
        self.assertNotEqual(P.preset("Snowfall").rate, P.preset("Blizzard").rate)
    def test_deterministic_and_prewarm_populated(self):
        s = P.preset("Snowfall", origin=(960, 100))
        a, b = P.simulate(s, 2.0), P.simulate(s, 2.0)
        self.assertEqual([(p["x"], p["y"]) for p in a], [(p["x"], p["y"]) for p in b])
        self.assertGreater(len(a), 100)  # prewarm: already snowing at t=2
        self.assertTrue(all(0 <= p["alpha"] <= 1 for p in a))
    def test_burst_count_and_gravity(self):
        s = P.preset("Spark Burst", origin=(0, 0), prewarm=False)
        ps = P.simulate(s, 0.5)
        self.assertEqual(len(ps), 160)
        self.assertGreater(sum(p["vy"] for p in ps)/len(ps), -50)  # gravity pulled down
    def test_attractor_pulls_inward(self):
        s = P.Settings(kind="dust", rate=0, emission="burst", count=40, speed=0,
                       gravity=0, drag=0, lifetime=10, origin=(0, 0), emitter="area", emitter_size=600, prewarm=False)
        plain = P.simulate(s, 1.0)
        pulled = P.simulate(s, 1.0, fields=[P.ForceField("attractor", center=(0, 0), strength=900, radius=800)])
        d = lambda ps: sum(math.hypot(p["x"], p["y"]) for p in ps)/len(ps)
        self.assertLess(d(pulled), d(plain)*0.8)
    def test_vortex_tangential(self):
        f = P.ForceField("vortex", center=(0, 0), strength=100, radius=500)
        ax, ay = f.accel(100, 0, 0, 0, 0)
        self.assertAlmostEqual(ax, 0.0); self.assertLess(ay, 0)  # tangential (sign = rotation direction)
        self.assertEqual(f.accel(9999, 0, 0, 0, 0), (0.0, 0.0))  # outside radius
    def test_floor_bounce_and_rest(self):
        s = P.Settings(kind="sparks", emission="burst", count=30, speed=0, gravity=900,
                       drag=0, lifetime=10, origin=(0, 900), emitter="point", prewarm=False)
        ps = P.simulate(s, 3.0, fields=[P.ForceField("floor", bounds=(0, 0, 1920, 1000))])
        self.assertTrue(all(p["y"] <= 1000.001 for p in ps))
        self.assertTrue(all(abs(p["vy"]) < 60 for p in ps))  # settled, not jittering
    def test_sub_emitter_children_capped(self):
        s = P.preset("Spark Burst", count=20, lifetime=0.4, origin=(0, 0), prewarm=False)
        ps = P.simulate(s, 0.62, sub_emitter=dict(count=5, speed=80, life_scale=1.0, max_generation=1), cap=500)
        kids = [p for p in ps if p["generation"] == 1]
        self.assertGreater(len(kids), 0); self.assertLessEqual(len(ps), 500)
        self.assertTrue(all(p["generation"] <= 1 for p in ps))
    def test_turbulence_deterministic_finite(self):
        f = P.ForceField("turbulence", strength=200)
        self.assertEqual(f.accel(10, 20, 0, 0, 1.5), f.accel(10, 20, 0, 0, 1.5))
        self.assertTrue(all(math.isfinite(v) for v in f.accel(10, 20, 0, 0, 1.5)))
    def test_beat_emission(self):
        s = P.preset("Beat Sparks", origin=(0, 0), prewarm=False)
        ps = P.simulate(s, 1.05, beat_times=[0.0, 0.5, 1.0])
        self.assertGreater(len(ps), 42)  # more than one beat's worth alive

class AudioAnim(unittest.TestCase):
    SR = 8000
    def clicks(self, bpm=120, seconds=4.0):
        x = [0.0]*int(self.SR*seconds); period = 60.0/bpm
        t = 0.25
        while t < seconds:
            i = int(t*self.SR)
            for n in range(240):  # decaying 60Hz thump
                if i+n < len(x): x[i+n] += math.sin(2*math.pi*60*n/self.SR)*math.exp(-n/60)
            t += period
        return x
    def test_onsets_and_bpm(self):
        onsets = A.detect_onsets(self.clicks(120), self.SR)
        self.assertGreaterEqual(len(onsets), 6)
        bpm = A.estimate_bpm(onsets)
        self.assertAlmostEqual(bpm, 120, delta=6)
    def test_band_energy_kick_vs_high(self):
        x = self.clicks()
        lo = max(v for _, v in A.band_energy(x, self.SR, 60))
        hi = max(v for _, v in A.band_energy(x, self.SR, 6000))
        self.assertGreater(lo, hi*2)
    def test_envelope_bounds(self):
        env = A.envelope([0.5]*8000, self.SR)
        self.assertTrue(all(0 <= v <= 1 for _, v in env))
        self.assertGreater(env[-1][1], 0.45)
    def test_bake_keyframes_range_and_simplify(self):
        curve = [(i*0.01, 0.5+0.5*math.sin(i*0.2)) for i in range(400)]
        keys = A.bake_keyframes(curve, out_min=100, out_max=118, fps=30)
        self.assertTrue(all(100 <= v <= 118 for _, v, _ in keys))
        self.assertLess(len(keys), 200)  # simplified, not per-hop
        frames = [f for f, _, _ in keys]
        self.assertEqual(frames, sorted(set(frames)))
    def test_bake_gate_flattens_quiet(self):
        curve = [(i*0.01, 0.05) for i in range(100)]
        keys = A.bake_keyframes(curve, out_min=0, out_max=10, gate=0.2)
        self.assertTrue(all(v == 0 for _, v, _ in keys))
    def test_spectrum_bars_peak_hold(self):
        levels, peaks, state = A.spectrum_bars([1.0, 0.0])
        levels2, peaks2, _ = A.spectrum_bars([0.0, 0.0], state=state)
        self.assertLess(levels2[0], levels[0])
        self.assertGreater(peaks2[0], levels2[0])  # cap lingers above bar
    def test_markers(self):
        m = A.onset_markers([(0.5, 0.9)], fps=30)
        self.assertEqual(m[0]["frame"], 15)

class ColorGrade(unittest.TestCase):
    def test_curve_identity_and_scurve(self):
        ident = C.Curve(); self.assertAlmostEqual(ident(0.37), 0.37, places=6)
        s = C.Curve.s_curve(0.4)
        self.assertLess(s(0.25), 0.25); self.assertGreater(s(0.75), 0.75)
        self.assertAlmostEqual(s(0.5), 0.5, places=6)
        lut = s.lut(); self.assertTrue(all(lut[i] <= lut[i+1]+1e-9 for i in range(255)))  # monotone
    def test_rgb_curves_channel_isolation(self):
        rc = C.RGBCurves(r=C.Curve([(0, 0), (1, 0.5)]))
        out = rc.apply((1.0, 0.4, 0.4))
        self.assertAlmostEqual(out[0], 0.5); self.assertAlmostEqual(out[1], 0.4)
    def test_hue_curve_wrap(self):
        # red (hue 0) pushed toward orange; continuity across wrap
        out = C.hue_curve_apply((1, 0, 0), hue_vs_hue=[(0, 0.05), (0.5, 0.0), (1, 0.05)])
        self.assertGreater(out[1], 0.1); self.assertAlmostEqual(out[0], 1.0, places=3)
    def test_wheel_zero_luma_and_neutral(self):
        off = C.wheel_rgb(0.7, 0.2)
        self.assertAlmostEqual(0.2126*off[0]+0.7152*off[1]+0.0722*off[2], 0.0, places=9)
        self.assertEqual(C.lift_gamma_gain((0.3, 0.5, 0.7)), (0.3, 0.5, 0.7))
        warm = C.lift_gamma_gain((0.5, 0.5, 0.5), gain=(0.6, 0.0))
        self.assertGreater(warm[0], warm[2])  # gain toward red hue
    def test_white_balance_direction(self):
        warm = C.white_balance((0.5, 0.5, 0.5), temperature=1)
        self.assertGreater(warm[0], 0.5); self.assertLess(warm[2], 0.5)
        self.assertEqual(C.white_balance((0.2, 0.4, 0.6)), (0.2, 0.4, 0.6))
    def test_qualifier_selects_red_not_blue(self):
        q = dict(hue_center=0.0, hue_width=0.06, sat_min=0.3)
        self.assertGreater(C.hsl_qualifier((1, 0, 0), **q), 0.9)
        self.assertLess(C.hsl_qualifier((0, 0, 1), **q), 0.1)
    def test_cube_roundtrip_and_identity(self):
        lut = C.CubeLUT.identity(9)
        parsed = C.CubeLUT.parse(lut.to_cube())
        for px in [(0, 0, 0), (1, 1, 1), (0.25, 0.5, 0.75), (0.1, 0.9, 0.3)]:
            got = parsed.apply(px)
            for a, b in zip(got, px): self.assertAlmostEqual(a, b, places=5)
    def test_cube_bake_matches_fn(self):
        fn = lambda px: C.lift_gamma_gain(px, gain_level=0.2)
        lut = C.CubeLUT.bake(fn, size=17)
        got, want = lut.apply((0.4, 0.4, 0.4)), fn((0.4, 0.4, 0.4))
        for a, b in zip(got, want): self.assertAlmostEqual(a, b, delta=0.01)
    def test_grade_stack_qualifier_blend(self):
        stack = C.GradeStack().add("red-boost", lambda px: (px[0]*1.5, px[1], px[2]),
                                   qualifier=lambda px: C.hsl_qualifier(px, hue_width=0.06, sat_min=0.3))
        self.assertGreater(stack.apply((0.6, 0.1, 0.1))[0], 0.8)
        self.assertAlmostEqual(stack.apply((0.1, 0.1, 0.6))[0], 0.1, places=3)
    def test_scopes_counts(self):
        px = [(1, 0, 0)]*10 + [(0, 0, 1)]*5
        sc = C.scopes(px, width=5, bins=16)
        self.assertEqual(sum(sc["histogram"][0]), 15)
        self.assertEqual(sc["histogram"][0][-1], 10)
        self.assertEqual(sum(sum(r) for r in sc["vectorscope"]), 15)
        self.assertEqual(sum(sum(c) for c in sc["waveform"]), 15)

class PluginTools(unittest.TestCase):
    MANIFEST = dict(id="com.example.beat-tools", name="Beat Tools", version="1.2.0",
                    kind="panel", entry="main.js", permissions=["clipboard", "project-write"],
                    host=dict(minVersion="5.0.0"))
    def pkg(self, **over):
        m = dict(self.MANIFEST); m.update(over)
        return T.make_package(m, {"main.js": b"// tool"})
    def test_inspect_ok_and_risk(self):
        info = T.inspect_package(self.pkg())
        self.assertEqual(info["manifest"]["id"], "com.example.beat-tools")
        self.assertEqual(info["risk"], "medium"); self.assertEqual(len(info["sha256"]), 64)
    def test_rejects_traversal_and_missing_entry(self):
        bad = T.make_package(self.MANIFEST, {"main.js": b"x", "../evil.js": b"x"})
        with self.assertRaises(ValueError): T.inspect_package(bad)
        with self.assertRaises(ValueError):
            T.inspect_package(T.make_package(self.MANIFEST, {"other.js": b"x"}))
    def test_manifest_validation(self):
        errs = T.validate_manifest(dict(id="BAD ID!", version="1.2", kind="nope", entry="/abs"))
        self.assertGreaterEqual(len(errs), 4)
        self.assertEqual(T.validate_manifest(self.MANIFEST), [])
    def test_semver_and_compat(self):
        self.assertLess(T.semver_cmp("1.0.0-rc1", "1.0.0"), 0)
        self.assertGreater(T.semver_cmp("2.0.0", "1.9.9"), 0)
        ok, _ = T.check_compat(dict(host=dict(minVersion="6.0.0")), "5.7.1")
        self.assertFalse(ok)
    def test_registry_upgrade_downgrade_disable(self):
        reg = T.Registry("5.7.1")
        self.assertEqual(reg.install(T.inspect_package(self.pkg()))["action"], "install")
        self.assertEqual(reg.install(T.inspect_package(self.pkg()))["action"], "already-installed")
        self.assertEqual(reg.install(T.inspect_package(self.pkg(version="1.3.0")))["action"], "upgrade")
        with self.assertRaises(ValueError): reg.install(T.inspect_package(self.pkg(version="1.0.0")))
        reg.set_enabled("com.example.beat-tools", False)
        self.assertEqual(reg.list(enabled_only=True), [])
        reg2 = T.Registry.from_json(reg.to_json())
        self.assertEqual(reg2.list()[0]["version"], "1.3.0")
        reg.uninstall("com.example.beat-tools"); self.assertEqual(reg.list(), [])

if __name__ == "__main__":
    unittest.main(verbosity=1)
