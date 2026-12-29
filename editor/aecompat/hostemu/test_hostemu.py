"""unittest for hostemu slice. Run: python3 -m unittest test_hostemu -v"""
import os
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ae_host import (AEHost, HostStateError, PF_Cmd, PF_EffectWorld,
                     PF_ParamType)
from sample_plugin import EffectMain
import pe_loader
from x86_min import X86Min, UnsupportedOpcode, SUPPORTED

HERE = os.path.dirname(os.path.abspath(__file__))


def make_input():
    return PF_EffectWorld.from_pixels(2, 2, [
        (1.0, 0.25, 0.5, 0.75), (0.5, 0.0, 1.0, 0.2),
        (1.0, 0.1, 0.2, 0.3), (0.0, 0.9, 0.8, 0.7)])


class TestHostLifecycle(unittest.TestCase):
    def setUp(self):
        self.host = AEHost(EffectMain)

    def test_full_lifecycle_and_render_math(self):
        h = self.host
        self.assertIn("GainInvert", h.about())
        out = h.global_setup()
        self.assertNotEqual(out.my_version, 0)
        params = h.params_setup()
        self.assertEqual(len(params), 4)
        self.assertEqual([p.name for p in params],
                         ["Input", "Gain", "Invert", "Channels"])
        self.assertEqual(params[1].param_type, PF_ParamType.FLOAT_SLIDER)
        self.assertEqual(params[2].param_type, PF_ParamType.CHECKBOX)
        self.assertEqual(params[3].param_type, PF_ParamType.POPUP)
        self.assertEqual(params[1].value, 1.0)  # default applied

        # identity at defaults
        result = h.render_frame(make_input())
        self.assertEqual(result.get_pixel(0, 0), (1.0, 0.25, 0.5, 0.75))

        # param change is reflected: gain 2 + invert all
        h.set_param("Gain", 2.0)
        h.set_param("Invert", True)
        result = h.render_frame(make_input())
        a, r, g, b = result.get_pixel(0, 0)
        self.assertAlmostEqual(a, 1.0)
        self.assertAlmostEqual(r, 1.5)   # (1-.25)*2
        self.assertAlmostEqual(g, 1.0)   # (1-.5)*2
        self.assertAlmostEqual(b, 0.5)   # (1-.75)*2
        a, r, g, b = result.get_pixel(1, 0)
        self.assertAlmostEqual(r, 2.0)
        self.assertAlmostEqual(g, 0.0)
        self.assertAlmostEqual(b, 1.6)

        # channel-selective invert: Red only, gain back to 1
        h.set_param("Gain", 1.0)
        h.set_param("Channels", 2)
        result = h.render_frame(make_input())
        a, r, g, b = result.get_pixel(0, 0)
        self.assertAlmostEqual(r, 0.75)
        self.assertAlmostEqual(g, 0.5)
        self.assertAlmostEqual(b, 0.75)

        flags, flags2 = h.query_dynamic_flags()
        self.assertTrue(flags2)
        h.shutdown()
        self.assertEqual(h.state, "unloaded")
        self.assertEqual(h.call_log[:3], [PF_Cmd.ABOUT, PF_Cmd.GLOBAL_SETUP,
                                          PF_Cmd.PARAMS_SETUP])
        self.assertIn(PF_Cmd.RENDER, h.call_log)

    def test_illegal_transition_rejected(self):
        with self.assertRaises(HostStateError):
            self.host.send(PF_Cmd.RENDER)  # before GLOBAL_SETUP

    def test_suites(self):
        h = self.host
        h.global_setup(); h.params_setup()
        suite = h.suite_helper.acquire_suite("PF World Suite", 1)
        w = suite.new_world(2, 1)
        suite.fill(w, (1.0, 0.1, 0.2, 0.3))
        for got, want in zip(w.get_pixel(1, 0), (1.0, 0.1, 0.2, 0.3)):
            self.assertAlmostEqual(got, want, places=6)
        h.suite_helper.release_suite("PF World Suite", 1)
        handle = h.handle_suite.new_handle(16)
        h.handle_suite.lock_handle(handle)[:4] = b"test"
        self.assertEqual(bytes(h.handle_suite.lock_handle(handle)[:4]), b"test")
        h.handle_suite.dispose_handle(handle)
        h.shutdown()


class TestCSample(unittest.TestCase):
    def test_gcc_compile_and_run(self):
        with tempfile.TemporaryDirectory() as td:
            exe = os.path.join(td, "sample")
            build = subprocess.run(
                ["gcc", "-std=c99", "-Wall", "-Wextra",
                 "-DAE_SAMPLE_TEST_MAIN",
                 os.path.join(HERE, "sample_plugin.c"), "-o", exe, "-lm"],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("C SAMPLE OK", run.stdout)
            self.assertIn("r=1.5", run.stdout)


def build_synthetic_pe():
    """Minimal PE32+ DLL built from scratch for loader tests:
    .text with a DIR64-relocated pointer + one KERNEL32 import,
    .rdata with import/export/reloc directories."""
    image_base = 0x180000000
    text_rva, rdata_rva = 0x1000, 0x2000
    # .rdata layout (offsets from rdata_rva)
    imp_desc = 0x00          # 2 descriptors * 20
    ilt = 0x28               # 2 * 8
    iat = 0x38               # 2 * 8
    dll_name = 0x48          # "KERNEL32.dll\0"
    hint_name = 0x58         # hint(2) + "ExitProcess\0"
    exp_dir = 0x70           # 40 bytes
    exp_funcs = 0x98         # 1 * 4
    exp_names = 0x9C         # 1 * 4
    exp_ord = 0xA0           # 1 * 2
    exp_name_str = 0xA4      # "EffectMain\0"
    dll_self = 0xB0          # "sample.aex\0"
    reloc = 0xC0             # block: page 0x1000, 1 entry DIR64 offset 8
    rdata = bytearray(0x200)
    struct.pack_into("<IIIII", rdata, imp_desc,
                     rdata_rva + ilt, 0, 0, rdata_rva + dll_name, rdata_rva + iat)
    struct.pack_into("<Q", rdata, ilt, rdata_rva + hint_name)
    struct.pack_into("<Q", rdata, iat, rdata_rva + hint_name)
    rdata[dll_name:dll_name + 13] = b"KERNEL32.dll\x00"
    struct.pack_into("<H", rdata, hint_name, 0)
    rdata[hint_name + 2:hint_name + 14] = b"ExitProcess\x00"
    struct.pack_into("<IIHHIIIIII", rdata, exp_dir, 0, 0, 0, 0,
                     rdata_rva + dll_self, 1, 1, 1,
                     rdata_rva + exp_funcs, rdata_rva + exp_names)
    struct.pack_into("<I", rdata, exp_dir + 36, rdata_rva + exp_ord)
    struct.pack_into("<I", rdata, exp_funcs, text_rva)          # EffectMain RVA
    struct.pack_into("<I", rdata, exp_names, rdata_rva + exp_name_str)
    struct.pack_into("<H", rdata, exp_ord, 0)
    rdata[exp_name_str:exp_name_str + 11] = b"EffectMain\x00"
    rdata[dll_self:dll_self + 11] = b"sample.aex\x00"
    struct.pack_into("<IIH", rdata, reloc, text_rva, 10, (10 << 12) | 8)

    text = bytearray(0x200)
    text[0:3] = b"\x31\xc0\xc3"                    # xor eax,eax; ret
    struct.pack_into("<Q", text, 8, image_base + text_rva)  # relocated ptr

    headers = bytearray(0x400)
    headers[0:2] = b"MZ"
    struct.pack_into("<I", headers, 0x3C, 0x80)
    headers[0x80:0x84] = b"PE\x00\x00"
    coff = 0x84
    struct.pack_into("<HHIIIHH", headers, coff,
                     0x8664, 2, 0, 0, 0, 240, 0x2022)   # x86-64 DLL
    opt = coff + 20
    struct.pack_into("<H", headers, opt, 0x20B)
    struct.pack_into("<I", headers, opt + 16, text_rva)      # entry
    struct.pack_into("<Q", headers, opt + 24, image_base)
    struct.pack_into("<I", headers, opt + 32, 0x1000)        # section align
    struct.pack_into("<I", headers, opt + 36, 0x200)         # file align
    struct.pack_into("<I", headers, opt + 56, 0x3000)        # size of image
    struct.pack_into("<I", headers, opt + 60, 0x400)         # size of headers
    struct.pack_into("<H", headers, opt + 68, 3)             # subsystem CUI
    struct.pack_into("<I", headers, opt + 108, 16)           # num dirs
    dirs = opt + 112
    struct.pack_into("<II", headers, dirs + 0 * 8, rdata_rva + exp_dir, 40)
    struct.pack_into("<II", headers, dirs + 1 * 8, rdata_rva + imp_desc, 40)
    struct.pack_into("<II", headers, dirs + 5 * 8, rdata_rva + reloc, 10)
    sec = opt + 240
    for i, (name, rva, raw_ptr, chars) in enumerate([
            (b".text", text_rva, 0x400, 0x60000020),
            (b".rdata", rdata_rva, 0x600, 0x40000040)]):
        off = sec + i * 40
        headers[off:off + len(name)] = name
        struct.pack_into("<IIII", headers, off + 8, 0x200, rva, 0x200, raw_ptr)
        struct.pack_into("<I", headers, off + 36, chars)
    return bytes(headers) + bytes(text) + bytes(rdata)


class TestPELoader(unittest.TestCase):
    def setUp(self):
        self.pe = pe_loader.parse_pe(build_synthetic_pe())

    def test_parse(self):
        pe = self.pe
        self.assertTrue(pe.is_64)
        self.assertEqual(pe.machine, 0x8664)
        self.assertEqual([s.name for s in pe.sections], [".text", ".rdata"])
        self.assertTrue(pe.sections[0].executable)
        self.assertEqual(pe.exports, [("EffectMain", 0x1000)])
        self.assertEqual(len(pe.imports), 1)
        self.assertEqual(pe.imports[0].dll, "KERNEL32.dll")
        self.assertEqual(pe.imports[0].name, "ExitProcess")
        self.assertEqual(len(pe.relocations), 1)
        self.assertEqual(pe.relocations[0].type, pe_loader.RELOC_DIR64)

    def test_map_and_relocate(self):
        image, applied = self.pe.map_image(load_base=0x180000000 + 0x100000)
        self.assertEqual(applied, 1)
        ptr = struct.unpack_from("<Q", image, 0x1008)[0]
        self.assertEqual(ptr, 0x180000000 + 0x100000 + 0x1000)
        self.assertEqual(bytes(image[0x1000:0x1003]), b"\x31\xc0\xc3")

    def test_import_plan(self):
        plan = self.pe.import_plan()
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["kind"], "winapi/crt-shim-needed")
        self.assertEqual(plan[0]["name"], "ExitProcess")

    def test_rejects_non_pe(self):
        with self.assertRaises(pe_loader.PEError):
            pe_loader.parse_pe(b"not a pe file at all........")


class TestX86Min(unittest.TestCase):
    def test_arithmetic_sample(self):
        # mov rax,40 ; mov rcx,2 ; add rax,rcx ; xor rax,0x2A(imm8 group)
        # sub rax,7 ; ret   -> ((40+2)^42)-7 = 0-7? 42^42=0 -> -7
        code = bytes([
            0x48, 0xB8, 40, 0, 0, 0, 0, 0, 0, 0,
            0x48, 0xB9, 2, 0, 0, 0, 0, 0, 0, 0,
            0x48, 0x01, 0xC8,          # add rax,rcx
            0x48, 0x83, 0xF0, 0x2A,    # xor rax,42
            0x48, 0x83, 0xE8, 0x07,    # sub rax,7
            0xC3])
        cpu = X86Min()
        cpu.load(code)
        cpu.run()
        self.assertEqual(cpu.reg["rax"], (-7) & 0xFFFFFFFFFFFFFFFF)

    def test_loop_call_memory(self):
        # sum 1..10 via loop + call; store result to [rbx], load back
        #   xor rax,rax ; mov rcx,10
        # loop: add rax,rcx ; dec rcx ; jne loop
        #   call done ; ret
        # done: mov [rbx],rax ; xor rax,rax ; mov rax,[rbx] ; ret
        code = bytes([
            0x48, 0x31, 0xC0,                    # xor rax,rax
            0x48, 0xC7, 0xC1, 10, 0, 0, 0,       # (unsupported C7) placeholder
        ])
        # build with supported forms only:
        code = bytes([
            0x48, 0x31, 0xC0,                          # xor rax,rax
            0x48, 0xB9, 10, 0, 0, 0, 0, 0, 0, 0,       # mov rcx,10
            0x48, 0x01, 0xC8,                          # loop: add rax,rcx
            0x48, 0xFF, 0xC9,                          # dec rcx
            0x75, 0xF8,                                # jne loop (-8)
            0xE8, 0x01, 0, 0, 0,                       # call done (+1)
            0xC3,                                      # ret
            0x48, 0x89, 0x03,                          # done: mov [rbx],rax
            0x48, 0x31, 0xC0,                          # xor rax,rax
            0x48, 0x8B, 0x03,                          # mov rax,[rbx]
            0xC3])
        cpu = X86Min()
        cpu.load(code)
        cpu.reg["rbx"] = cpu.load_addr + 0x8000
        steps = cpu.run()
        self.assertEqual(cpu.reg["rax"], 55)
        self.assertGreater(steps, 30)

    def test_unsupported_opcode_reported(self):
        cpu = X86Min()
        # vminph with directed embedded rounding: min has no
        # rounding control ({sae}-only on hardware), so the
        # encoding must be reported, not silently mis-executed.
        # (vaddph {rd-sae} executes since the directed-rounding
        # slice, 2026-12-29; see test_evex_rounding_cpuid.)
        cpu.load(bytes([0x62, 0xF5, 0x6C, 0x38, 0x5D, 0xCB, 0xC3]))
        with self.assertRaises(UnsupportedOpcode):
            cpu.run()

    def test_supported_inventory(self):
        print(f"\nx86_min supported forms: {len(SUPPORTED)}")
        self.assertGreaterEqual(len(SUPPORTED), 20)


if __name__ == "__main__":
    unittest.main(verbosity=2)
