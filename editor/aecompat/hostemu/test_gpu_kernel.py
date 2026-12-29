"""Emulated OpenCL GPU device + kernel dispatch tests (2026-12-29).

Default host behaviour is unchanged (what_gpu=NONE, CPU fallback --
test_gpu_fallback.py).  These tests cover the opt-in emulated
device: kernel registration intercept (clCreateProgramWithSource /
clBuildProgram / clCreateKernel), the documented OpenCL-C subset
executor, PF GPU Device Suite serving, GPU_DEVICE_SETUP/SETDOWN,
and SMART_RENDER_GPU routing with data=NULL BGRA128 worlds, using
the original gpu_kernel_sample_plugin.c built into a real PE.

This is not a real GPU and does not claim to be: dispatch executes
on the host CPU, kernels outside the subset fail the build so the
guest declines and renders on CPU, and CUDA/Metal/DirectX device
offers are refused rather than faked.

Run: python3 -m unittest test_gpu_kernel -v
Skips the PE part (not-run) when clang/ld.lld are unavailable.
"""
import os
import struct
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_sample_pe
import gpu_device
import pf_abi
from gpu_device import EmulatedOpenCLDevice
from native_host import NativeAEHost
from pe_runtime import PERuntime


def run_kernel(source, name, buffers, scalars, global_size):
    """buffers: list of bytearray (mutated); scalars: list of
    (kind, value).  Returns the device for report inspection."""
    dev = EmulatedOpenCLDevice()
    prog, code = dev.create_program(source)
    assert code == 0
    code = dev.build_program(prog)
    assert code == 0, dev.objects[prog].build_log
    kernel, code = dev.create_kernel(prog, name)
    assert code == 0
    index = 0
    toks = []
    for buf in buffers:
        tok, _ = dev.create_buffer(len(buf), host_bytes=bytes(buf))
        assert dev.set_kernel_arg(
            kernel, index, 8, struct.pack("<Q", tok)) == 0
        toks.append(tok)
        index += 1
    for kind, value in scalars:
        if kind == "float":
            raw = struct.pack("<f", value)
        else:
            raw = struct.pack("<i", value)
        assert dev.set_kernel_arg(kernel, index, 4, raw) == 0
        index += 1
    assert dev.enqueue_ndrange(kernel, global_size) == 0
    for buf, tok in zip(buffers, toks):
        buf[:] = dev.buffer(tok).data
    return dev


class TestKernelExecutor(unittest.TestCase):
    def test_invert_gain_2d(self):
        src = bytearray(struct.pack(
            "<8f", 0.1, 0.2, 0.3, 1.0, 0.5, 0.5, 0.5, 0.25))
        dst = bytearray(32)
        run_kernel(
            "__kernel void k(__global const float4 *s,"
            " __global float4 *d, int w, float g) {"
            " int i = get_global_id(1) * w + get_global_id(0);"
            " float4 p = s[i];"
            " d[i] = (float4)((1.0f-p.x)*g, (1.0f-p.y)*g,"
            "                 (1.0f-p.z)*g, p.w); }",
            "k", [src, dst], [("int", 2), ("float", 2.0)], (2, 1))
        out = struct.unpack("<8f", bytes(dst))
        self.assertAlmostEqual(out[0], 1.8, places=6)
        self.assertAlmostEqual(out[3], 1.0, places=6)
        self.assertAlmostEqual(out[4], 1.0, places=6)
        self.assertAlmostEqual(out[7], 0.25, places=6)

    def test_loop_clamp_guard_and_define(self):
        # 3-tap horizontal blur with edge clamp: exercises for,
        # if-return guard, min/max, compound assignment, #define.
        src = bytearray(struct.pack(
            "<16f", 0, 0, 0, 1, 0.3, 0.3, 0.3, 1,
            0.6, 0.6, 0.6, 1, 0.9, 0.9, 0.9, 1))
        dst = bytearray(64)
        run_kernel(
            "#define TAPS 3\n"
            "__kernel void blur(__global const float4 *s,"
            " __global float4 *d, int w) {"
            " int x = get_global_id(0);"
            " if (x >= w) return;"
            " float4 acc = (float4)(0.0f);"
            " for (int t = -1; t < TAPS - 1; t++) {"
            "   int cx = min(max(x + t, 0), w - 1);"
            "   acc += s[cx];"
            " }"
            " d[x] = acc / 3.0f; }",
            "blur", [src, dst], [("int", 4)], (4,))
        out = struct.unpack("<16f", bytes(dst))
        self.assertAlmostEqual(out[0], 0.1, places=6)   # (0+0+0.3)/3
        self.assertAlmostEqual(out[4], 0.3, places=6)   # (0+0.3+0.6)/3
        self.assertAlmostEqual(out[12], 0.8, places=6)  # (0.6+0.9+0.9)/3
        self.assertAlmostEqual(out[3], 1.0, places=6)

    def test_swizzle_ternary_int_division(self):
        src = bytearray(struct.pack("<4f", 0.2, 0.4, 0.6, 1.0))
        dst = bytearray(16)
        run_kernel(
            "__kernel void k(__global const float4 *s,"
            " __global float4 *d) {"
            " float4 p = s[0];"
            " float m = p.x > p.z ? p.x : p.z;"
            " int q = -7 / 2;"
            " d[0] = (float4)(p.z, p.y, p.x, m + (float)q * 0.0f); }",
            "k", [src, dst], [], (1,))
        out = struct.unpack("<4f", bytes(dst))
        self.assertEqual([round(v, 6) for v in out],
                         [0.6, 0.4, 0.2, 0.6])

    def test_unsupported_constructs_fail_build(self):
        cases = {
            "barrier": "__kernel void k(__global float4 *a)"
                       " { barrier(0); }",
            "local": "__kernel void k(__local float4 *a) { }",
            "image": "__kernel void k(__read_only image2d_t im)"
                     " { }",
            "helper": "float h(float x) { return x; }"
                      "__kernel void k(__global float4 *a)"
                      " { a[0] = (float4)(h(1.0f)); }",
            "double": "__kernel void k(__global float4 *a)"
                      " { double x = 1.0; }",
            "atomic": "__kernel void k(__global int *a)"
                      " { atomic_add(a, 1); }",
        }
        for label, source in cases.items():
            with self.subTest(label=label):
                dev = EmulatedOpenCLDevice()
                prog, _ = dev.create_program(source)
                self.assertEqual(
                    dev.build_program(prog),
                    gpu_device.CL_BUILD_PROGRAM_FAILURE)
                self.assertIn("outside executed subset",
                              dev.objects[prog].build_log)
                self.assertEqual(len(dev.build_failures), 1)

    def test_out_of_bounds_dispatch_raises(self):
        dev = EmulatedOpenCLDevice()
        prog, _ = dev.create_program(
            "__kernel void k(__global float4 *a)"
            " { a[get_global_id(0) + 10] = (float4)(1.0f); }")
        self.assertEqual(dev.build_program(prog), 0)
        kernel, _ = dev.create_kernel(prog, "k")
        tok, _ = dev.create_buffer(16)
        dev.set_kernel_arg(kernel, 0, 8, struct.pack("<Q", tok))
        with self.assertRaises(gpu_device.KernelExecutionError):
            dev.enqueue_ndrange(kernel, (1,))
        self.assertFalse(dev.dispatches[-1]["executed"])
        self.assertIn("out of bounds", dev.dispatches[-1]["error"])

    def test_arg_validation_codes(self):
        dev = EmulatedOpenCLDevice()
        prog, _ = dev.create_program(
            "__kernel void k(__global float4 *a, float g) { }")
        dev.build_program(prog)
        kernel, _ = dev.create_kernel(prog, "k")
        # Unknown kernel name / bad index / bad size / bad mem.
        _tok, code = dev.create_kernel(prog, "nope")
        self.assertEqual(code, gpu_device.CL_INVALID_KERNEL_NAME)
        self.assertEqual(
            dev.set_kernel_arg(kernel, 5, 8, bytes(8)),
            gpu_device.CL_INVALID_ARG_INDEX)
        self.assertEqual(
            dev.set_kernel_arg(kernel, 1, 8, bytes(8)),
            gpu_device.CL_INVALID_ARG_SIZE)
        self.assertEqual(
            dev.set_kernel_arg(kernel, 0, 8,
                               struct.pack("<Q", 0x1234)),
            gpu_device.CL_INVALID_MEM_OBJECT)
        # Dispatch with unset args.
        self.assertEqual(dev.enqueue_ndrange(kernel, (1,)),
                         gpu_device.CL_INVALID_KERNEL_ARGS)


class _FakeCpu:
    def __init__(self, args):
        self._args = args
        self.ret = None

    def arg(self, i):
        return self._args[i] if i < len(self._args) else 0

    def set_return(self, v):
        self.ret = v


class TestGpuSuiteHandlers(unittest.TestCase):
    def _host(self):
        rt = PERuntime()
        return rt, NativeAEHost(rt, 0, gpu_framework="OPENCL")

    def test_device_info_and_world_lifecycle(self):
        rt, host = self._host()
        info = rt.alloc(64, 16)
        cpu = _FakeCpu([host.effect_ref, 0, info])
        host._gpu_get_device_info(cpu)
        self.assertEqual(cpu.ret, 0)
        o = pf_abi.GPU_DEVICE_INFO[0]
        framework = struct.unpack_from(
            "<i", rt.mem.read(info + o["device_framework"], 4))[0]
        self.assertEqual(framework, pf_abi.PF_GPU_FRAMEWORK["OPENCL"])
        queue = struct.unpack_from(
            "<Q", rt.mem.read(info + o["command_queuePV"], 8))[0]
        self.assertEqual(queue, host.gpu_device.queue)

        world_pp = rt.alloc(8, 16)
        cpu = _FakeCpu([host.effect_ref, 0, 4, 2, 0x100000001, 0,
                        pf_abi.PF_PIXEL_FORMAT_GPU_BGRA128, 1, world_pp])
        host._gpu_create_world(cpu)
        self.assertEqual(cpu.ret, 0)
        world = struct.unpack("<Q", rt.mem.read(world_pp, 8))[0]
        fields = host._world_fields(world)
        self.assertEqual(fields["data"], 0)          # GPU world
        self.assertEqual(fields["rowbytes"], 64)
        self.assertEqual(host.gpu_world_pixel_formats,
                         [pf_abi.PF_PIXEL_FORMAT_GPU_BGRA128])

        out = rt.alloc(8, 16)
        host._gpu_world_data(_FakeCpu([host.effect_ref, world, out]))
        mem_tok = struct.unpack("<Q", rt.mem.read(out, 8))[0]
        self.assertIsNotNone(host.gpu_device.buffer(mem_tok))
        host._gpu_world_size(_FakeCpu([host.effect_ref, world, out]))
        self.assertEqual(struct.unpack("<Q", rt.mem.read(out, 8))[0],
                         128)

        cpu = _FakeCpu([host.effect_ref, world])
        host._gpu_dispose_world(cpu)
        self.assertEqual(cpu.ret, 0)
        # Second dispose / foreign world: refused.
        cpu = _FakeCpu([host.effect_ref, world])
        host._gpu_dispose_world(cpu)
        self.assertEqual(cpu.ret, pf_abi.PF_ERR_BAD_CALLBACK_PARAM)

    def test_framework_offers_refused_except_opencl_none(self):
        rt = PERuntime()
        for framework in ("CUDA", "METAL", "DIRECTX"):
            with self.subTest(framework=framework):
                with self.assertRaises(ValueError):
                    NativeAEHost(rt, 0, gpu_framework=framework)


class TestNativeGpuKernelSample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build_gpu_kernel_sample(
            cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")
        with open(cls.pe_path, "rb") as f:
            cls.pe_data = f.read()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _host(self, mode, device=None):
        rt = PERuntime()
        rt.load_pe(self.pe_data)
        host = NativeAEHost(rt, rt.resolve_export("EffectMain"),
                            gpu_framework=mode, gpu_device=device)
        self.assertIn("GpuKernelInvert", host.about())
        host.global_setup()
        host.params_setup()
        return rt, host

    PIXELS = [(1.0, 0.25, 0.5, 0.75), (0.5, 0.0, 1.0, 0.2),
              (1.0, 1.0, 0.0, 0.0), (0.25, 0.75, 0.125, 0.625)]

    def test_none_mode_cpu_and_opencl_mode_gpu_identical(self):
        _rt, cpu_host = self._host("NONE")
        cpu_host.set_param("Gain", 2.0)
        cpu_out = cpu_host.render(self.PIXELS, 2, 2)
        self.assertEqual(cpu_host.last_render_path, "cpu")
        self.assertNotIn("SMART_RENDER_GPU", cpu_host.call_log)
        self.assertNotIn("GPU_DEVICE_SETUP", cpu_host.call_log)

        rt, gpu_host = self._host("OPENCL")
        gpu_host.set_param("Gain", 2.0)
        gpu_out = gpu_host.render(self.PIXELS, 2, 2)
        # Same guest, same params: GPU kernel result == CPU result.
        self.assertEqual(gpu_out, cpu_out)
        self.assertEqual(gpu_host.last_render_path,
                         "gpu-emulated-opencl")
        self.assertEqual(
            gpu_host.call_log,
            ["ABOUT", "GLOBAL_SETUP", "PARAMS_SETUP",
             "GPU_DEVICE_SETUP", "SMART_PRE_RENDER",
             "SMART_RENDER_GPU"])
        report = gpu_host.gpu_fallback_report()
        self.assertTrue(report["gpu_accepted"])
        self.assertEqual(report["offered_framework"], "OPENCL")
        self.assertEqual(gpu_host.missing_suites, [])
        self.assertEqual(rt.missing_imports, [])
        dev = report["emulated_device"]
        self.assertFalse(dev["real_gpu"])
        self.assertEqual([k["name"] for k in dev["registered_kernels"]],
                         ["invert_gain"])
        self.assertEqual(dev["dispatches"][0]["global_size"], (2, 2))
        self.assertTrue(dev["dispatches"][0]["executed"])
        gpu_host.shutdown()
        self.assertIn("GPU_DEVICE_SETDOWN", gpu_host.call_log)
        # Guest released kernel+program in setdown.
        self.assertEqual(gpu_host.gpu_device.report()["live_objects"],
                         0)

    def test_decline_when_build_fails_renders_cpu(self):
        class FailingDevice(EmulatedOpenCLDevice):
            def build_program(self, tok):
                self.build_failures.append("forced failure (test)")
                return gpu_device.CL_BUILD_PROGRAM_FAILURE

        _rt, host = self._host("OPENCL", device=FailingDevice())
        host.set_param("Gain", 2.0)
        out = host.render(self.PIXELS, 2, 2)
        self.assertAlmostEqual(out[0][1], 1.5, places=6)
        self.assertEqual(host.last_render_path, "cpu")
        self.assertFalse(host.gpu_accepted)
        self.assertIn("GPU_DEVICE_SETUP", host.call_log)
        self.assertIn("SMART_RENDER", host.call_log)
        self.assertNotIn("SMART_RENDER_GPU", host.call_log)

    def test_64x64_parity_and_timing(self):
        pixels = [(1.0, (i % 64) / 63.0, (i // 64) / 63.0, 0.25)
                  for i in range(64 * 64)]
        _rt, cpu_host = self._host("NONE")
        cpu_out = cpu_host.render(pixels, 64, 64)
        _rt, gpu_host = self._host("OPENCL")
        start = time.time()
        gpu_out = gpu_host.render(pixels, 64, 64)
        elapsed = time.time() - start
        self.assertEqual(gpu_out, cpu_out)
        dispatch = gpu_host.gpu_device.dispatches[-1]
        self.assertEqual(dispatch["work_items"], 4096)
        print(f"gpu_kernel 64x64 emulated dispatch+render "
              f"{elapsed:.3f}s (host CPU subset executor)")


if __name__ == "__main__":
    unittest.main()
