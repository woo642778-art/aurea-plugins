"""End-to-end native execution test: real PE sample plug-in driven
through the interpreter + WinAPI/CRT shims + PF host.

Run: python3 -m unittest test_native_pe -v
Skips (not-run) when clang/ld.lld are unavailable.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_sample_pe
import pf_abi
import seh
from native_host import NativeAEHost
from pe_runtime import PERuntime


class TestNativePE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build(cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")
        with open(cls.pe_path, "rb") as f:
            cls.pe_data = f.read()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _host(self):
        rt = PERuntime()
        report = rt.load_pe(self.pe_data)
        addr = rt.resolve_export("EffectMain")
        self.assertIsNotNone(addr, f"exports={report['exports']}")
        return rt, NativeAEHost(rt, addr), report

    def test_pe_structure_and_imports(self):
        rt, host, report = self._host()
        self.assertTrue(report["is_64"])
        self.assertIn("EffectMain", report["exports"])
        self.assertGreater(report["imports"], 0)
        self.assertEqual(report["missing_imports"], [],
                         f"missing: {report['missing_imports']}")

    def test_effectmain_lifecycle_and_render(self):
        rt, host, _report = self._host()
        self.assertIn("GainInvert", host.about())
        out = host.global_setup()
        self.assertNotEqual(out["my_version"], 0)
        params = host.params_setup()
        self.assertEqual([p.name for p in params],
                         ["Input", "Gain", "Invert", "Channels"])
        self.assertEqual(params[1].type_name, "FLOAT_SLIDER")
        self.assertEqual(params[1].value, 1.0)
        self.assertEqual(params[2].type_name, "CHECKBOX")
        self.assertEqual(params[3].type_name, "POPUP")
        self.assertEqual(params[3].extra.get("names"),
                         "All|Red|Green|Blue")
        host.send("SEQUENCE_SETUP")

        pixels = [(1.0, 0.25, 0.5, 0.75), (0.5, 0.0, 1.0, 0.2)]
        result = host.render(pixels, 2, 1)
        for got, want in zip(result, pixels):      # identity at defaults
            for g, w in zip(got, want):
                self.assertAlmostEqual(g, w, places=6)

        host.set_param("Gain", 2.0)
        host.set_param("Invert", True)
        result = host.render(pixels, 2, 1)
        self.assertAlmostEqual(result[0][0], 1.0)
        self.assertAlmostEqual(result[0][1], 1.5)
        self.assertAlmostEqual(result[0][2], 1.0)
        self.assertAlmostEqual(result[0][3], 0.5)
        self.assertAlmostEqual(result[1][1], 2.0)
        self.assertAlmostEqual(result[1][2], 0.0)
        self.assertAlmostEqual(result[1][3], 1.6)

        host.set_param("Gain", 1.0)
        host.set_param("Channels", 2)              # Red only
        result = host.render(pixels, 2, 1)
        self.assertAlmostEqual(result[0][1], 0.75)
        self.assertAlmostEqual(result[0][2], 0.5)
        self.assertAlmostEqual(result[0][3], 0.75)

        # imports actually called through trampolines
        called = {c.split("!")[-1] for c in rt.import_calls}
        self.assertTrue({"malloc", "free", "memcpy", "snprintf"} <= called,
                        f"import calls: {sorted(called)}")
        self.assertEqual(host.missing_suites, [])
        print(f"\nnative PE: executed={rt.cpu.executed} instructions, "
              f"imports called={sorted(called)}")
        host.shutdown()

    def test_relocated_load_base(self):
        rt = PERuntime()
        report = rt.load_pe(self.pe_data, load_base=0x00007FF600000000)
        addr = rt.resolve_export("EffectMain")
        host = NativeAEHost(rt, addr)
        self.assertIn("GainInvert", host.about())
        host.global_setup()
        host.params_setup()
        result = host.render([(1.0, 0.25, 0.5, 0.75)], 1, 1)
        self.assertAlmostEqual(result[0][1], 0.25, places=6)

    def test_abi_offsets_match_c_header(self):
        # Values measured from ae_minimal.h with gcc offsetof.
        self.assertEqual(pf_abi.IN_DATA[1], 408)
        self.assertEqual(pf_abi.OUT_DATA[1], 408)
        self.assertEqual(pf_abi.LAYER_DEF[1], 120)
        self.assertEqual(pf_abi.PARAM_DEF_SIZE, 176)
        self.assertEqual(pf_abi.IN_DATA[0]["utils"], 176)
        self.assertEqual(pf_abi.IN_DATA[0]["pica_basicP"], 384)
        self.assertEqual(pf_abi.OUT_DATA[0]["return_msg"], 100)
        self.assertEqual(pf_abi.LAYER_DEF[0]["data"], 24)
        self.assertEqual(pf_abi.PARAM_U_OFFSET, 56)


class TestExceptionPE(unittest.TestCase):
    """SEH / C++ exceptions / CRT startup / TLS in a real PE built
    from exception_plugin.c/.cpp (own code)."""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build_exception_sample(cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")
        with open(cls.pe_path, "rb") as f:
            cls.pe_data = f.read()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _load(self, **kw):
        rt = PERuntime()
        report = rt.load_pe(self.pe_data, **kw)
        return rt, report

    def _call(self, rt, name, args=()):
        addr = rt.resolve_export(name)
        self.assertIsNotNone(addr, name)
        return rt.call_guest(addr, list(args)) & 0xFFFFFFFF

    def test_crt_startup_static_init_and_atexit(self):
        rt, report = self._load()
        self.assertEqual(report["missing_imports"], [])
        self.assertGreater(report["exception_entries"], 0)
        # _DllMainCRTStartup -> _initterm(.CRT$XC) -> static ctor
        self.assertEqual(self._call(rt, "get_static_value"), 123)
        self.assertEqual(self._call(rt, "get_dllmain_reason"), 1)
        self.assertEqual(self._call(rt, "get_atexit_ran"), 0)
        unload = rt.unload_pe()
        self.assertTrue(unload["detach_called"])
        self.assertEqual(unload["atexit_run"], 1)
        self.assertEqual(self._call(rt, "get_atexit_ran"), 1)
        self.assertEqual(self._call(rt, "get_dllmain_reason"), 0)

    def test_seh_raise_finally_filter_and_trap(self):
        rt, _report = self._load()
        self.assertEqual(self._call(rt, "seh_raise_test"), 101)
        self.assertEqual(self._call(rt, "seh_nested_test"), 55)
        # integer divide by zero trap -> __except handler
        self.assertEqual(self._call(rt, "seh_div0_test", [0]), 7)
        self.assertEqual(self._call(rt, "seh_div0_test", [4]), 25)
        with self.assertRaises(seh.UnhandledGuestException) as ctx:
            self._call(rt, "seh_unhandled_test")
        self.assertEqual(ctx.exception.code, 0xE0000003)

    def test_cxx_exceptions(self):
        rt, _report = self._load()
        self.assertEqual(self._call(rt, "cxx_value_test"), 42)
        self.assertEqual(self._call(rt, "cxx_ellipsis_test"), 9)
        self.assertEqual(self._call(rt, "cxx_rethrow_test"), 17)
        # throw Derived, catch Base& (base adjustment + dtors)
        self.assertEqual(self._call(rt, "cxx_polymorphic_test"), 42)
        self.assertEqual(rt.missing_handlers, [])

    def test_local_static_and_tls(self):
        rt, report = self._load()
        self.assertIsNotNone(report["tls_index"])
        self.assertEqual(self._call(rt, "local_static_test"), 77)
        self.assertEqual(self._call(rt, "local_static_test"), 77)
        self.assertEqual(self._call(rt, "tls_test"), 55)
        self.assertEqual(self._call(rt, "tls_test"), 56)

    def test_runtime_crt_startup_fallback(self):
        # entry suppressed: runtime runs .CRT initializers itself
        rt, report = self._load(run_entry=True, crt_startup="runtime")
        self.assertGreaterEqual(report["static_initializers_run"], 1)


class TestWideCharToMultiByte(unittest.TestCase):
    def test_explicit_length_includes_embedded_nuls(self):
        # Regression: explicit src_len must convert all code units,
        # embedded NULs included (Flinch CRT environment conversion
        # measured n=12 returning 10 before the fix).
        import struct as _struct
        rt = PERuntime()
        wide = "A\0B\0\0C".encode("utf-16-le")
        src = rt.alloc(len(wide), 16)
        rt.mem.write(src, wide)
        dst = rt.alloc(64, 16)
        cpu = rt.cpu
        cpu.reg["rcx"] = 0          # CP_ACP
        cpu.reg["rdx"] = 0          # flags
        cpu.reg["r8"] = src
        cpu.reg["r9"] = 6           # explicit length incl. NULs
        rsp = cpu.reg["rsp"]
        rt.mem.write(rsp + 0x28, _struct.pack("<Q", dst))
        rt.mem.write(rsp + 0x30, _struct.pack("<Q", 64))
        rt._wc2mb(cpu)
        self.assertEqual(cpu.reg["rax"], 6)
        self.assertEqual(rt.mem.read(dst, 6), b"A\0B\0\0C")


class TestMsx1Regressions(unittest.TestCase):
    """Host defects measured with the real MSX1PaletteQuantizer
    .aex (MIT, v0.8b; binary not in repo): iterate suite name,
    PF_SPRINTF utils entry, float math stubs."""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build(cls._td.name)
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
        return rt, NativeAEHost(rt, rt.resolve_export("EffectMain"))

    def test_iterate_suite_names(self):
        _rt, host = self._host()
        for name, version in [("PF Iterate8 Suite", 1),
                              ("PF Iterate8 Suite", 2),
                              ("PF iterate16 Suite", 1),
                              ("PF iterate16 Suite", 2),
                              ("PF iterateFloat Suite", 1),
                              ("PF iterateFloat Suite", 2)]:
            self.assertIn((name, version), host._suites)

    def test_utils_ansi_sprintf_and_math(self):
        import math as _math
        import struct as _struct
        rt, host = self._host()

        def utils_fn(index):
            return _struct.unpack(
                "<Q", rt.mem.read(host.utils_addr + index * 8, 8))[0]

        buf = rt.alloc(128, 16)
        fmt = rt.alloc_bytes(b"MSX1 v%d %.1f\0")
        n = rt.call_guest(utils_fn(41), [buf, fmt, 8, 0.5])
        self.assertEqual(rt.cstr(buf), "MSX1 v8 0.5")
        self.assertEqual(n, len("MSX1 v8 0.5"))
        # ansi.cos is index 29; double in xmm0, bits back in rax
        bits = rt.call_guest(utils_fn(29), [0.0])
        self.assertEqual(
            _struct.unpack("<d", _struct.pack("<Q", bits))[0], 1.0)
        bits = rt.call_guest(utils_fn(37), [2.0, 10.0])  # ansi.pow
        self.assertEqual(
            _struct.unpack("<d", _struct.pack("<Q", bits))[0], 1024.0)
        self.assertEqual(_math.cos(0.0), 1.0)

    def test_float_math_stubs_read_float32(self):
        import struct as _struct
        rt = PERuntime()
        cpu = rt.cpu
        # floorf(16.5f) must be 16, not floor of the double whose
        # bits are the float32 pattern (~0).
        cpu.xmm[0] = _struct.unpack("<I", _struct.pack("<f", 16.5))[0]
        rt._stubs["floorf"](cpu)
        self.assertEqual(
            _struct.unpack("<f", _struct.pack(
                "<I", cpu.xmm[0] & 0xFFFFFFFF))[0], 16.0)
        cpu.xmm[0] = _struct.unpack("<I", _struct.pack("<f", 2.5))[0]
        rt._stubs["roundf"](cpu)   # C round: half away from zero
        self.assertEqual(
            _struct.unpack("<f", _struct.pack(
                "<I", cpu.xmm[0] & 0xFFFFFFFF))[0], 3.0)
        cpu.xmm[0] = _struct.unpack("<I", _struct.pack("<f", 2.0))[0]
        cpu.xmm[1] = _struct.unpack("<I", _struct.pack("<f", 10.0))[0]
        rt._stubs["powf"](cpu)
        self.assertEqual(
            _struct.unpack("<f", _struct.pack(
                "<I", cpu.xmm[0] & 0xFFFFFFFF))[0], 1024.0)

    def test_missing_import_stubs_present(self):
        rt = PERuntime()
        for name in ("DisableThreadLibraryCalls",
                     "_initialize_onexit_table",
                     "_register_onexit_function",
                     "_execute_onexit_table", "_cexit",
                     "__stdio_common_vsprintf",
                     "__std_type_info_destroy_list", "_seh_filter_dll",
                     "?_Random_device@std@@YAIXZ", "strncpy_s"):
            self.assertIn(name, rt._stubs, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
