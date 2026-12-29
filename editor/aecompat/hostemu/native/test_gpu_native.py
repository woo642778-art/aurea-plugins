"""C++ native host emulated OpenCL GPU device tests (2026-12-29).

Port of ../gpu_device.py + the opt-in OPENCL path of
../native_host.py into pe_pf.h/.cpp.  Default host behaviour is
unchanged (what_gpu=NONE, CPU fallback); these tests cover the
opt-in emulated device in the C++ host through hostemu_cli:
kernel registration intercept, GPU_DEVICE_SETUP/SETDOWN, PF GPU
Device Suite serving, SMART_RENDER_GPU routing with data=NULL
BGRA128 worlds, guest decline on build failure, and the subset
executor self-test.  The sample is the original
../gpu_kernel_sample_plugin.c built into a real PE; CPU and
GPU-emulated outputs must be bit-identical, and identical to
the Python host's outputs for the same pixels.

This is not a real GPU and does not claim to be: dispatch
executes on the host CPU (real_gpu=false in the report).

Run: python3 -m unittest test_gpu_native -v   (from this dir)
Skips (not-run) when g++/clang/ld.lld are unavailable.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # hostemu/ for Python host

import build_sample_pe  # noqa: E402


class TestGpuNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.cli = os.path.join(cls._td.name, "hostemu_cli")
        srcs = [os.path.join(HERE, name) for name in
                ("x86_64.cpp", "pe_pf.cpp", "hostemu_cli.cpp")]
        build = subprocess.run(
            ["g++", "-std=c++17", "-O2", "-fexceptions", "-frtti",
             "-o", cls.cli] + srcs,
            capture_output=True, text=True)
        if build.returncode != 0:
            raise unittest.SkipTest(
                f"g++ unavailable/failed (not-run): {build.stderr[:400]}")
        cls.pe_path = build_sample_pe.build_gpu_kernel_sample(
            cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def run_pe(self, w, h, *extra):
        out = subprocess.run(
            [self.cli, "pe", self.pe_path, str(w), str(h),
             "2", "0", "0", *extra],
            capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_executor_selftest(self):
        out = subprocess.run([self.cli, "gpu-selftest"],
                             capture_output=True, text=True)
        result = json.loads(out.stdout)
        self.assertEqual(out.returncode, 0, result)
        self.assertEqual(result["failed"], [])
        # 3 executor kernels + 6 unsupported constructs + OOB +
        # arg validation, mirroring test_gpu_kernel.py.
        self.assertEqual(result["passed"], 11)

    def test_none_cpu_and_opencl_gpu_bit_identical(self):
        cpu = self.run_pe(2, 2)
        self.assertEqual(cpu["render_path"], "cpu")
        self.assertEqual(cpu["gpu_framework"], "NONE")
        self.assertIsNone(cpu["emulated_device"])
        self.assertEqual(cpu["gpu_selectors_sent"], [])
        self.assertNotIn("SMART_RENDER_GPU", cpu["call_log"])
        self.assertNotIn("GPU_DEVICE_SETUP", cpu["call_log"])

        gpu = self.run_pe(2, 2, "-", "OPENCL")
        self.assertEqual(gpu["pixels_hex"], cpu["pixels_hex"])
        self.assertEqual(gpu["render_path"], "gpu-emulated-opencl")
        self.assertTrue(gpu["gpu_accepted"])
        # Report is captured pre-shutdown; setdown appears in the
        # full call log after shutdown.
        self.assertEqual(gpu["gpu_selectors_sent"],
                         ["GPU_DEVICE_SETUP", "SMART_RENDER_GPU"])
        self.assertIn("GPU_DEVICE_SETDOWN", gpu["call_log"])
        self.assertEqual(gpu["missing_import_names"], [])
        self.assertEqual(gpu["missing_suite_names"], [])
        dev = gpu["emulated_device"]
        self.assertTrue(dev["emulated"])
        self.assertFalse(dev["real_gpu"])
        self.assertEqual([k["name"] for k in dev["registered_kernels"]],
                         ["invert_gain"])
        self.assertEqual(dev["dispatches"][0]["global_size"], [2, 2])
        self.assertEqual(dev["dispatches"][0]["work_items"], 4)
        self.assertTrue(dev["dispatches"][0]["executed"])
        # Guest released kernel+program in GPU_DEVICE_SETDOWN.
        self.assertEqual(dev["live_objects_after_shutdown"], 0)

    def test_decline_when_build_fails_renders_cpu(self):
        cpu = self.run_pe(2, 2)
        host = self.run_pe(2, 2, "-", "OPENCL", "fail-build")
        self.assertEqual(host["pixels_hex"], cpu["pixels_hex"])
        self.assertEqual(host["render_path"], "cpu")
        self.assertFalse(host["gpu_accepted"])
        self.assertIn("GPU_DEVICE_SETUP", host["call_log"])
        self.assertIn("SMART_RENDER", host["call_log"])
        self.assertNotIn("SMART_RENDER_GPU", host["call_log"])
        self.assertEqual(len(host["emulated_device"]["build_failures"]),
                         1)

    def test_framework_offers_refused_except_opencl_none(self):
        for framework in ("CUDA", "METAL", "DIRECTX", "BOGUS"):
            with self.subTest(framework=framework):
                out = subprocess.run(
                    [self.cli, "pe", self.pe_path, "2", "2",
                     "2", "0", "0", "-", framework],
                    capture_output=True, text=True)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("gpu_framework", out.stdout)

    def test_64x64_parity_cpp_and_python(self):
        cpu = self.run_pe(64, 64)
        start = time.time()
        gpu = self.run_pe(64, 64, "-", "OPENCL")
        elapsed = time.time() - start
        self.assertEqual(gpu["pixels_hex"], cpu["pixels_hex"])
        dispatch = gpu["emulated_device"]["dispatches"][-1]
        self.assertEqual(dispatch["work_items"], 4096)
        print(f"gpu_native 64x64 emulated dispatch+render "
              f"wall {elapsed:.3f}s render_s {gpu['render_s']:.4f}s "
              f"(host CPU subset executor, C++)")

        # Same pixels through the Python host, both modes: all
        # four routes bit-identical.
        from native_host import NativeAEHost
        from pe_runtime import PERuntime
        with open(self.pe_path, "rb") as f:
            data = f.read()
        pixels = [(1.0, (i % 251) / 251.0, (i % 241) / 241.0,
                   (i % 239) / 239.0) for i in range(64 * 64)]
        for mode in ("NONE", "OPENCL"):
            with self.subTest(python_mode=mode):
                rt = PERuntime()
                rt.load_pe(data)
                host = NativeAEHost(
                    rt, rt.resolve_export("EffectMain"),
                    gpu_framework=mode)
                host.about()
                host.global_setup()
                host.params_setup()
                host.send("SEQUENCE_SETUP")
                host.set_param("Gain", 2.0)
                out = host.render(pixels, 64, 64)
                raw = b"".join(struct.pack("<ffff", *p) for p in out)
                self.assertEqual(raw.hex(), gpu["pixels_hex"])
                if mode == "OPENCL":
                    # Registered-kernel record parity (incl. hash).
                    py_kernel = host.gpu_device.registered_kernels[0]
                    cpp_kernel = gpu["emulated_device"][
                        "registered_kernels"][0]
                    self.assertEqual(py_kernel["name"],
                                     cpp_kernel["name"])
                    self.assertEqual(py_kernel["source_sha256"],
                                     cpp_kernel["source_sha256"])
                    self.assertEqual(py_kernel["source_bytes"],
                                     cpp_kernel["source_bytes"])
                host.shutdown()


if __name__ == "__main__":
    unittest.main()
