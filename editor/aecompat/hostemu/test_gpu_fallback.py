"""GPU-render CPU-fallback contract tests (2026-12-29).

The host offers no GPU device (what_gpu=NONE): GPU selectors are
never sent, the PF GPU Device Suite is not faked, and a GPU-capable
guest renders through its CPU SmartFX path.  Verified with the
original gpu_sample_plugin.c built into a real PE and driven through
the interpreter, plus the protocol-level ae_host model.

Run: python3 -m unittest test_gpu_fallback -v
Skips the PE part (not-run) when clang/ld.lld are unavailable.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ae_host
import build_sample_pe
import pf_abi
from native_host import NativeAEHost
from pe_runtime import PERuntime


class TestGpuConstants(unittest.TestCase):
    def test_selector_and_flag_values(self):
        # Public after-effects-sys bindings (docs.rs), 2026-12-29.
        self.assertEqual(pf_abi.PF_CMD["SMART_RENDER_GPU"], 31)
        self.assertEqual(pf_abi.PF_CMD["GPU_DEVICE_SETUP"], 32)
        self.assertEqual(pf_abi.PF_CMD["GPU_DEVICE_SETDOWN"], 33)
        self.assertEqual(ae_host.PF_Cmd.SMART_RENDER_GPU, 31)
        self.assertEqual(ae_host.PF_Cmd.GPU_DEVICE_SETUP, 32)
        self.assertEqual(
            pf_abi.PF_OUT_FLAG2["SUPPORTS_GPU_RENDER_F32"], 1 << 25)
        self.assertEqual(
            pf_abi.PF_OUT_FLAG2["SUPPORTS_SMART_RENDER"], 1 << 10)
        self.assertEqual(
            pf_abi.PF_OUT_FLAG2["FLOAT_COLOR_AWARE"], 1 << 12)
        self.assertEqual(
            pf_abi.PF_RENDER_OUTPUT_FLAG["GPU_RENDER_POSSIBLE"], 2)
        self.assertEqual(pf_abi.PF_GPU_FRAMEWORK,
                         {"NONE": 0, "OPENCL": 1, "METAL": 2,
                          "CUDA": 3, "DIRECTX": 4})
        # Measured Flinch flags2 (STATE.md): bits 3/10/12/25/27.
        flinch = 0xA001408
        self.assertTrue(flinch & pf_abi.PF_OUT_FLAG2[
            "SUPPORTS_GPU_RENDER_F32"])
        self.assertTrue(flinch & pf_abi.PF_OUT_FLAG2[
            "SUPPORTS_SMART_RENDER"])
        self.assertTrue(flinch & pf_abi.PF_OUT_FLAG2[
            "FLOAT_COLOR_AWARE"])


class TestProtocolHostGpuFallback(unittest.TestCase):
    def test_gpu_selectors_refused_and_report(self):
        def plugin(cmd, in_data, out_data, params, output, extra):
            if cmd == ae_host.PF_Cmd.GLOBAL_SETUP:
                out_data.out_flags2 = (
                    ae_host.PF_OutFlag2.SUPPORTS_SMART_RENDER
                    | ae_host.PF_OutFlag2.SUPPORTS_GPU_RENDER_F32)
            return ae_host.PF_Err.NONE

        host = ae_host.AEHost(plugin)
        host.global_setup()
        report = host.gpu_fallback_report()
        self.assertTrue(report["declared_gpu_render_f32"])
        self.assertEqual(report["offered_framework"], "NONE")
        self.assertEqual(report["gpu_selectors_sent"], [])
        self.assertEqual(report["render_path"], "cpu")
        for cmd in (ae_host.PF_Cmd.GPU_DEVICE_SETUP,
                    ae_host.PF_Cmd.SMART_RENDER_GPU):
            with self.assertRaises(ae_host.HostStateError):
                host.send(cmd)


class TestNativeGpuSampleFallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build_gpu_sample(cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")
        with open(cls.pe_path, "rb") as f:
            cls.pe_data = f.read()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _host(self):
        rt = PERuntime()
        rt.load_pe(self.pe_data)
        addr = rt.resolve_export("EffectMain")
        self.assertIsNotNone(addr)
        host = NativeAEHost(rt, addr)
        self.assertIn("GpuInvert", host.about())
        out = host.global_setup()
        self.assertTrue(out["out_flags2"] & pf_abi.PF_OUT_FLAG2[
            "SUPPORTS_GPU_RENDER_F32"])
        host.params_setup()
        return rt, host

    def test_cpu_fallback_render(self):
        _rt, host = self._host()
        pixels = [(1.0, 0.25, 0.5, 0.75), (0.5, 0.0, 1.0, 0.2)]
        result = host.render(pixels, 2, 1)
        # CPU SMART_RENDER invert ran; SMART_RENDER_GPU would have
        # returned PF_Err 999 and raised.
        self.assertAlmostEqual(result[0][1], 0.75, places=6)
        self.assertAlmostEqual(result[0][2], 0.5, places=6)
        self.assertAlmostEqual(result[0][3], 0.25, places=6)
        self.assertAlmostEqual(result[1][1], 1.0, places=6)
        self.assertAlmostEqual(result[1][2], 0.0, places=6)
        report = host.gpu_fallback_report()
        self.assertTrue(report["declared_gpu_render_f32"])
        self.assertEqual(report["offered_framework"], "NONE")
        self.assertEqual(report["gpu_selectors_sent"], [])
        self.assertEqual(report["gpu_render_possible_claims"], 0)
        self.assertEqual(report["gpu_suite_requests"], [])
        self.assertEqual(host.missing_suites, [])
        self.assertIn("SMART_PRE_RENDER", host.call_log)
        self.assertIn("SMART_RENDER", host.call_log)
        self.assertNotIn("SMART_RENDER_GPU", host.call_log)
        self.assertNotIn("GPU_DEVICE_SETUP", host.call_log)

    def test_forced_gpu_claim_recorded_still_cpu(self):
        _rt, host = self._host()
        host.set_param("ForceGpuClaim", True)
        result = host.render([(1.0, 0.25, 0.5, 0.75)], 1, 1)
        self.assertAlmostEqual(result[0][1], 0.75, places=6)
        report = host.gpu_fallback_report()
        self.assertEqual(report["gpu_render_possible_claims"], 1)
        self.assertEqual(report["gpu_selectors_sent"], [])
        self.assertEqual(report["render_path"], "cpu")

    def test_gpu_suite_probe_fails_and_is_recorded(self):
        _rt, host = self._host()
        host.set_param("ProbeGpuSuite", True)
        result = host.render([(1.0, 0.25, 0.5, 0.75)], 1, 1)
        self.assertAlmostEqual(result[0][1], 0.75, places=6)
        self.assertIn(("PF GPU Device Suite", 1), host.missing_suites)
        report = host.gpu_fallback_report()
        self.assertEqual(report["gpu_suite_requests"],
                         [("PF GPU Device Suite", 1)])
        self.assertEqual(report["render_path"], "cpu")

    def test_gpu_selectors_refused_by_host(self):
        _rt, host = self._host()
        for cmd in ("GPU_DEVICE_SETUP", "GPU_DEVICE_SETDOWN",
                    "SMART_RENDER_GPU"):
            with self.assertRaises(RuntimeError):
                host.send(cmd)


if __name__ == "__main__":
    unittest.main()
