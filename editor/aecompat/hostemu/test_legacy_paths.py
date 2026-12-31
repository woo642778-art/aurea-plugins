"""Slice A regression tests: legacy RENDER, Premiere BGRA, 16bpc,
button USER_CHANGED_PARAM, custom-UI swatch, time-varying render.

Drives the self-written legacy_sample_plugin.c compiled to a real
PE32+ .aex (build_sample_pe.build_legacy_sample) in the Python
host, and (TestCppParity) the same PE in the C++ host via
hostemu_cli legacy mode, comparing outputs.

Run: python3 -m unittest test_legacy_paths -v
Skips (not-run) when clang/ld.lld are unavailable.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_sample_pe
import pf_abi
from native_host import NativeAEHost
from pe_runtime import PERuntime

HERE = os.path.dirname(os.path.abspath(__file__))


def build_legacy(td):
    path = build_sample_pe.build_legacy_sample(td)
    if path is None:
        raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")
    with open(path, "rb") as f:
        return path, f.read()


class LegacyBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path, cls.pe_data = build_legacy(cls._td.name)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def host(self, appl="AE"):
        rt = PERuntime()
        rt.load_pe(self.pe_data)
        addr = rt.resolve_export("EffectMain")
        self.assertIsNotNone(addr)
        h = NativeAEHost(rt, addr, appl=appl)
        h.global_setup()
        h.params_setup()
        return h


class TestLegacyRender(LegacyBase):
    def test_params_and_flags(self):
        h = self.host()
        self.assertEqual([p.name for p in h.params],
                         ["Input", "Gain", "Tint", "Reset"])
        self.assertEqual(h.params[3].type_name, "BUTTON")
        self.assertEqual(h.params[3].extra.get("button_label"),
                         "Reset Gain + Tint")
        self.assertTrue(h.params[3].flags
                        & pf_abi.PF_PARAM_FLAG["SUPERVISE"])
        self.assertTrue(h.global_out_flags
                        & pf_abi.PF_OUT_FLAG["DEEP_COLOR_AWARE"])
        self.assertTrue(h.global_out_flags
                        & pf_abi.PF_OUT_FLAG["CUSTOM_UI"])
        # register_ui recorded with ECW events
        self.assertIsNotNone(h.custom_ui)
        self.assertTrue(h.custom_ui["events"]
                        & pf_abi.PF_CUSTOM_EFLAG["EFFECT"])

    def test_legacy_8_16_32(self):
        h = self.host()
        h.set_param("Gain", 2.0)
        # 8bpc ARGB bytes: a=255 r=10 g=20 b=30 -> rgb doubled
        out8 = h.render(bytes([255, 10, 20, 30] * 2), 2, 1,
                        float_pixels=False)
        self.assertEqual(list(out8), [255, 20, 40, 60] * 2)
        self.assertIn("RENDER", h.call_log)
        self.assertNotIn("SMART_RENDER", h.call_log)
        # 16bpc: range 0..32768, gain 2 clamps at PF_MAX_CHAN16
        out16 = h.render16([(32768, 1000, 20000, 0)], 1, 1)
        self.assertEqual(out16, [(32768, 2000, 32768, 0)])
        # 32bpc float unclamped
        out32 = h.render([(1.0, 0.25, 0.5, 0.75)], 1, 1)
        self.assertEqual(out32, [(1.0, 0.5, 1.0, 1.5)])

    def test_smartfx_16bpc_bitdepth(self):
        # Sample implements SmartFX but does not declare it; call
        # smart_render directly to verify bitdepth=16 plumbing.
        h = self.host()
        h.set_param("Gain", 2.0)
        out = h.smart_render([(32768, 1000, 20000, 0)], 1, 1,
                             float_pixels=False, bitdepth=16)
        self.assertEqual(out, [(32768, 2000, 32768, 0)])
        self.assertIn("SMART_PRE_RENDER", h.call_log)
        self.assertIn("SMART_RENDER", h.call_log)

    def test_non_deep_guest_gets_8bpc_conversion(self):
        # Simulate a non-DEEP guest by clearing the recorded flag:
        # render16 must convert through 8bpc (quantised), not hand
        # the guest 16bpc worlds.
        h = self.host()
        h.set_param("Gain", 2.0)
        h.global_out_flags &= ~pf_abi.PF_OUT_FLAG["DEEP_COLOR_AWARE"]
        out = h.render16([(32768, 1000, 20000, 0)], 1, 1)
        # 1000 -> 8bpc 8 -> gain 16 -> back 2056 (not 2000)
        self.assertEqual(out[0][1], round(16 * 32768 / 255))
        self.assertNotEqual(out[0][1], 2000)

    def test_time_varying_render(self):
        h = self.host()
        px = [(1.0, 0.25, 0.5, 0.125)]
        h.set_time_seconds(0)
        at0 = h.render(px, 1, 1)
        h.set_time_seconds(1.0)
        at1 = h.render(px, 1, 1)
        h.set_time_seconds(0.5)
        at_half = h.render(px, 1, 1)
        self.assertEqual(at0, [(1.0, 0.25, 0.5, 0.125)])
        self.assertEqual(at1, [(1.0, 0.5, 1.0, 0.25)])
        self.assertEqual(at_half[0][1], 0.375)


class TestButtonAndUi(LegacyBase):
    def test_button_resets_params(self):
        h = self.host()
        h.set_param("Gain", 3.0)
        h.params[2].value = (255, 10, 20, 30)
        result = h.press_button("Reset")
        self.assertTrue(result["sent"])
        self.assertEqual(sorted(result["changed"]), [1, 2])
        self.assertEqual(h.params[1].value, 1.0)
        self.assertEqual(h.params[2].value, (255, 255, 255, 255))
        self.assertIn("USER_CHANGED_PARAM", h.call_log)

    def test_unsupervised_not_sent(self):
        h = self.host()
        result = h.user_changed_param(1)   # Gain: not supervised
        self.assertFalse(result["sent"])
        self.assertNotIn("USER_CHANGED_PARAM", h.call_log)

    def test_update_params_ui_disables_button(self):
        h = self.host()
        h.set_param("Gain", 2.0)
        h.update_params_ui()
        self.assertFalse(h.params[3].ui_flags
                         & pf_abi.PF_PUI_FLAG["DISABLED"])
        h.set_param("Gain", 1.0)
        h.update_params_ui()
        self.assertTrue(h.params[3].ui_flags
                        & pf_abi.PF_PUI_FLAG["DISABLED"])

    def test_custom_ui_swatch_draw_and_click(self):
        h = self.host()
        h.params[2].value = (255, 200, 100, 50)
        ev = h.draw_custom_ui(param_index=2, rect=(0, 0, 64, 32))
        self.assertTrue(ev["sent"])
        self.assertTrue(ev["handled"])
        self.assertEqual(len(ev["swatches"]), 1)
        sw = ev["swatches"][0]
        self.assertEqual(sw["rect"], (0, 0, 64, 32))
        self.assertAlmostEqual(sw["color"][0], 1.0)
        self.assertAlmostEqual(sw["color"][1], 200 / 255, places=6)
        self.assertAlmostEqual(sw["color"][2], 100 / 255, places=6)
        self.assertAlmostEqual(sw["color"][3], 50 / 255, places=6)
        # Click changes Tint to red and the host adopts it.
        ev = h.send_event("DO_CLICK", param_index=2)
        self.assertTrue(ev["handled"])
        self.assertEqual(ev["changed"], [2])
        self.assertEqual(h.params[2].value, (255, 255, 0, 0))


    def test_event_not_sent_without_register_ui(self):
        path = build_sample_pe.build(self._td.name)
        if path is None:
            self.skipTest("clang/ld.lld unavailable (not-run)")
        with open(path, "rb") as f:
            data = f.read()
        rt = PERuntime()
        rt.load_pe(data)
        h = NativeAEHost(rt, rt.resolve_export("EffectMain"))
        h.global_setup()
        h.params_setup()
        self.assertIsNone(h.custom_ui)
        ev = h.draw_custom_ui()
        self.assertFalse(ev["sent"])
        self.assertNotIn("EVENT", h.call_log)


class TestPremiere(LegacyBase):
    def test_bgra_direct_all_bitdepths(self):
        h = self.host(appl="Premiere")
        self.assertEqual(
            sorted(h.premiere_pixel_formats),
            sorted([pf_abi.PF_PIXEL_FORMAT["BGRA_4444_8u"],
                    pf_abi.PF_PIXEL_FORMAT["BGRA_4444_16u"],
                    pf_abi.PF_PIXEL_FORMAT["BGRA_4444_32f"]]))
        h.set_param("Gain", 2.0)
        # (b,g,r,a) in/out; two rows exercise bottom-up rowbytes.
        px8 = [(30, 20, 10, 255), (1, 2, 3, 255),
               (100, 50, 25, 255), (0, 0, 0, 255)]
        out8 = h.premiere_render(px8, 2, 2, bitdepth=8)
        self.assertEqual(h.last_premiere_path, "bgra-direct")
        self.assertEqual(out8, [(60, 40, 20, 255), (2, 4, 6, 255),
                                (200, 100, 50, 255), (0, 0, 0, 255)])
        out16 = h.premiere_render([(1000, 2000, 3000, 32768)], 1, 1,
                                  bitdepth=16)
        self.assertEqual(out16, [(2000, 4000, 6000, 32768)])
        out32 = h.premiere_render([(0.1, 0.2, 0.3, 1.0)], 1, 1,
                                  bitdepth=32)
        self.assertAlmostEqual(out32[0][0], 0.2, places=6)
        self.assertAlmostEqual(out32[0][2], 0.6, places=6)
        self.assertNotIn("SMART_RENDER", h.call_log)
        self.assertNotIn("SMART_PRE_RENDER", h.call_log)

    def test_argb_conversion_when_unregistered(self):
        # Same guest, but simulate a guest that never registered:
        # clear registrations after GLOBAL_SETUP; host must convert
        # BGRA<->ARGB and the guest renders ARGB.  (The sample's
        # own registration mask still says BGRA, so use a fresh
        # AE-mode guest under Premiere appl_id via appl switch
        # before global_setup would re-register -- instead verify
        # conversion with the GainInvert sample, which registers
        # nothing.)
        path = build_sample_pe.build(self._td.name)
        if path is None:
            self.skipTest("clang/ld.lld unavailable (not-run)")
        with open(path, "rb") as f:
            data = f.read()
        rt = PERuntime()
        rt.load_pe(data)
        h = NativeAEHost(rt, rt.resolve_export("EffectMain"),
                         appl="Premiere")
        h.global_setup()
        h.params_setup()
        self.assertEqual(h.premiere_pixel_formats, [])
        h.set_param("Gain", 2.0)
        # GainInvert renders float only; 8bpc path misreads, so use
        # 32f: (b,g,r,a) -> converted ARGB float -> back.
        out = h.premiere_render([(0.1, 0.2, 0.3, 1.0)], 1, 1,
                                bitdepth=32)
        self.assertEqual(h.last_premiere_path, "argb-converted")
        self.assertAlmostEqual(out[0][0], 0.2, places=6)
        self.assertAlmostEqual(out[0][1], 0.4, places=6)
        self.assertAlmostEqual(out[0][2], 0.6, places=6)
        self.assertAlmostEqual(out[0][3], 1.0, places=6)


class TestCppParity(LegacyBase):
    """Same PE through the C++ host (hostemu_cli legacy mode)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cli = os.path.join(cls._td.name, "hostemu_cli")
        srcs = [os.path.join(HERE, "native", f) for f in
                ("x86_64.cpp", "pe_pf.cpp", "hostemu_cli.cpp")]
        proc = subprocess.run(
            ["g++", "-std=c++17", "-O2", "-o", cls.cli] + srcs,
            capture_output=True, text=True)
        if proc.returncode != 0:
            raise unittest.SkipTest(
                f"g++ build failed (not-run): {proc.stderr[-500:]}")

    def test_cpp_legacy_sequence_matches_python(self):
        proc = subprocess.run([self.cli, "legacy", self.pe_path],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cpp = json.loads(proc.stdout)
        # Python reference sequence (mirrors hostemu_cli legacy):
        h = self.host()
        h.set_param("Gain", 2.0)
        out8 = list(h.render(bytes([255, 10, 20, 30] * 2), 2, 1,
                             float_pixels=False))
        out16 = [list(p) for p in
                 h.render16([(32768, 1000, 20000, 0)], 1, 1)]
        h.set_time_seconds(1.0)
        out_t1 = [list(p) for p in
                  h.render([(1.0, 0.25, 0.5, 0.125)], 1, 1)]
        h.set_time_seconds(0)
        h.params[2].value = (255, 200, 100, 50)
        ev = h.draw_custom_ui(param_index=2, rect=(0, 0, 64, 32))
        btn = h.press_button("Reset")
        hp = self.host(appl="Premiere")
        hp.set_param("Gain", 2.0)
        prem8 = [list(p) for p in hp.premiere_render(
            [(30, 20, 10, 255), (1, 2, 3, 255),
             (100, 50, 25, 255), (0, 0, 0, 255)], 2, 2, bitdepth=8)]
        self.assertEqual(cpp["out8"], out8)
        self.assertEqual(cpp["out16"], out16)
        self.assertEqual(cpp["out_t1"], out_t1)
        self.assertEqual(cpp["swatch_rect"], list(ev["swatches"][0]
                                                  ["rect"]))
        for got, want in zip(cpp["swatch_color"],
                             ev["swatches"][0]["color"]):
            self.assertAlmostEqual(got, want, places=6)
        self.assertEqual(cpp["button_changed"], sorted(btn["changed"]))
        self.assertEqual(cpp["gain_after_reset"], h.params[1].value)
        self.assertEqual(cpp["premiere8"], prem8)
        self.assertEqual(cpp["premiere_path"], "bgra-direct")
        self.assertEqual(cpp["button_label"], "Reset Gain + Tint")


if __name__ == "__main__":
    unittest.main()
