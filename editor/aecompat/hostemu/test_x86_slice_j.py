"""Slice J: XSAVEC/XSAVES/XRSTORS, MOVNTI/MOVDIRI/MOVDIR64B/
ENQCMD/RDPID, and the AVX512DQ residuals (VRANGE/VREDUCE/
VFIXUPIMM/VFPCLASS/VGETMANT scalar+packed, VRCP14/VRSQRT14,
scalar VGETEXP/VSCALEF, unsigned scalar converts, EVEX movdup,
vprol/vpror imm+var, vpsrlvw, vptestm b/w, vpmaddubsw/
vpmulhrsw, vpbroadcast from GPR, broadcast/insert/extract x8,
kmovd/q GPR forms).

Expected values are host-measured on an AVX512F/DQ/BW/VL +
XSAVEC/XSAVES machine (range/reduce/fixup/getmant/rcp14
specials, XSAVEC compacted layout) or independent exact
references.  VRCP14/VRSQRT14 are exact-rounded by design
(inside the 2^-14 bound, not hardware-bit-identical).
Run: python3 -m unittest test_x86_slice_j
"""
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, Trap, UnsupportedOpcode

DATA = 0x20000


def assemble(asm):
    with tempfile.TemporaryDirectory() as td:
        obj = os.path.join(td, "t.o")
        binf = os.path.join(td, "t.bin")
        subprocess.run(
            ["clang", "-x", "assembler", "-target",
             "x86_64-pc-windows-msvc", "-c", "-", "-o", obj],
            input=(".intel_syntax noprefix\n" + asm + "\n").encode(),
            check=True, capture_output=True)
        subprocess.run(["objcopy", "-O", "binary", "-j", ".text",
                        obj, binf], check=True, capture_output=True)
        with open(binf, "rb") as f:
            return f.read()


def run(asm, setup=None):
    cpu = X86Min()
    cpu.map_region(DATA, bytes(8192), "rwx")
    cpu.load(assemble(asm + "\n ret"))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def set_zmm(cpu, i, raw):
    cpu.zmm[i] = int.from_bytes(raw.ljust(64, b"\0")[:64], "little")


def lanes(cpu, i, lane_bits, count):
    v = cpu.zmm[i]
    mask = (1 << lane_bits) - 1
    return [(v >> (j * lane_bits)) & mask for j in range(count)]


def f32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f64(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


class TestXsaveCompacted(unittest.TestCase):
    def test_xsavec_partial_layout(self):
        # mask SSE|opmask: opmask packed at 576, trimmed write,
        # MXCSR written (SSE requested), sentinel beyond kept
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.reg["rax"] = 0x22
            set_zmm(cpu, 0, bytes(range(64)))
            cpu.k[1] = 0xBEEF
            cpu.write(DATA, bytes([0xAA] * 1024))
        cpu = run("xor edx, edx\n xsavec [rbx]", setup)
        area = cpu.read(DATA, 1024)
        bv, xcomp = struct.unpack_from("<QQ", area, 512)
        self.assertEqual(bv, 0x22)
        self.assertEqual(xcomp, (1 << 63) | 0x22)
        self.assertEqual(struct.unpack_from("<Q", area, 576 + 8)[0],
                         0xBEEF)
        self.assertEqual(area[640:], bytes([0xAA] * (1024 - 640)))
        self.assertEqual(struct.unpack_from("<I", area, 24)[0],
                         0x1F80)

    def test_xsavec_no_sse_no_mxcsr(self):
        # mask AVX|Hi16: legacy area untouched (incl. MXCSR),
        # AVX at 576, Hi16 at 832, end 1856
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.reg["rax"] = 0x84
            set_zmm(cpu, 0, bytes(range(64)))
            set_zmm(cpu, 16, bytes(range(64, 128)))
            cpu.write(DATA, bytes([0xAA] * 2048))
        cpu = run("xor edx, edx\n xsavec [rbx]", setup)
        area = cpu.read(DATA, 2048)
        # model zero-fills the legacy area; MXCSR is not written
        # (0 here, not the current 0x1F80) without SSE
        self.assertEqual(area[:512], bytes(512))
        bv, xcomp = struct.unpack_from("<QQ", area, 512)
        self.assertEqual((bv, xcomp), (0x84, (1 << 63) | 0x84))
        self.assertEqual(area[576:592], bytes(range(16, 32)))
        self.assertEqual(area[832:896], bytes(range(64, 128)))
        self.assertEqual(area[1856:], bytes([0xAA] * (2048 - 1856)))

    def test_xrstor_compacted_and_init_missing(self):
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 0, bytes(range(64)))
            cpu.k[1] = 0xBEEF
        cpu = run(
            "mov eax, 0x22\n xor edx, edx\n xsavec [rbx]\n"
            "vpxord zmm0, zmm0, zmm0\n vpxord zmm17, zmm17, zmm17\n"
            "kxorw k1, k1, k1\n"
            "mov eax, 0xe7\n xor edx, edx\n xrstor [rbx]", setup)
        # SSE+opmask restored; AVX/Hi256/Hi16 had no slot -> init
        self.assertEqual(lanes(cpu, 0, 8, 16), list(range(16)))
        self.assertEqual(lanes(cpu, 0, 8, 64)[16:], [0] * 48)
        self.assertEqual(cpu.zmm[17], 0)
        self.assertEqual(cpu.k[1], 0xBEEF)

    def test_xsaves_xrstors_and_standard_trap(self):
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 17, bytes(range(64)))
        cpu = run(
            "mov eax, 0x80\n xor edx, edx\n xsaves [rbx]\n"
            "vpxord zmm17, zmm17, zmm17\n"
            "mov eax, 0x80\n xor edx, edx\n xrstors [rbx]", setup)
        self.assertEqual(lanes(cpu, 17, 8, 64), list(range(64)))
        with self.assertRaises(Trap):
            run("mov eax, 0xe7\n xor edx, edx\n xsave [rbx]\n"
                "xrstors [rbx]",
                lambda c: c.reg.__setitem__("rbx", DATA))

    def test_xgetbv(self):
        cpu = run("mov ecx, 1\n xgetbv")
        self.assertEqual((cpu.reg["rax"], cpu.reg["rdx"]),
                         (0x600E7, 0))
        with self.assertRaises(Trap):
            run("mov ecx, 2\n xgetbv")


class TestLegacyResiduals(unittest.TestCase):
    def test_movnti_movdiri(self):
        cpu = run("mov rbx, 0x20000\n mov rax, 0x1122334455667788\n"
                  "movnti [rbx], rax\n movdiri [rbx+8], eax")
        self.assertEqual(cpu.read(DATA, 16),
                         struct.pack("<QI", 0x1122334455667788,
                                     0x55667788) + bytes(4))

    def test_movdir64b_enqcmd(self):
        def setup(cpu):
            cpu.write(DATA, bytes(range(128)))
        cpu = run("mov rbx, 0x20000\n lea rax, [rbx+0x100]\n"
                  "movdir64b rax, [rbx]\n"
                  "lea rax, [rbx+0x200]\n enqcmd rax, [rbx+64]\n"
                  "setz cl\n movzx ecx, cl", setup)
        self.assertEqual(cpu.read(DATA + 0x100, 64), bytes(range(64)))
        self.assertEqual(cpu.read(DATA + 0x200, 64),
                         bytes(range(64, 128)))
        self.assertEqual(cpu.reg["rcx"], 0)   # ZF=0: success

    def test_rdpid_preserves_flags(self):
        cpu = run("stc\n mov rax, -1\n rdpid rax\n setc bl\n"
                  "movzx ebx, bl")
        self.assertEqual(cpu.reg["rax"], 0)
        self.assertEqual(cpu.reg["rbx"], 1)

    def test_kmov_dq(self):
        cpu = run("mov eax, 0xdeadbeef\n kmovd k1, eax\n"
                  "mov rax, 0x1122334455667788\n kmovq k2, rax\n"
                  "kmovd ecx, k1\n kmovq rdx, k2")
        self.assertEqual(cpu.k[1], 0xDEADBEEF)
        self.assertEqual(cpu.k[2], 0x1122334455667788)
        self.assertEqual(cpu.reg["rcx"], 0xDEADBEEF)
        self.assertEqual(cpu.reg["rdx"], 0x1122334455667788)


class TestRangeReduceFixup(unittest.TestCase):
    def test_vrange_host_vectors(self):
        # host-measured: a=[3,-3,.5,-.5], b=2
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<4f", 3, -3, 0.5, -0.5))
            set_zmm(cpu, 2, struct.pack("<4f", 2, 2, 2, 2))
        expect = {0: [2, -3, 0.5, -0.5], 1: [3, -2, 2, -2],
                  2: [2, -2, 0.5, -0.5], 3: [3, -3, 2, -2]}
        for imm, vals in expect.items():
            cpu = run(f"vrangeps xmm0, xmm1, xmm2, {imm}", setup)
            self.assertEqual(lanes(cpu, 0, 32, 4),
                             [f32(v) for v in vals], imm)
        cpu = run("vrangeps xmm0, xmm1, xmm2, 13", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4),
                         [f32(-3), f32(-2), f32(-2), f32(-2)])

    def test_vrange_nan_zero(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<4I", 0x7FC00000, 0x7F812345, 0x80000000, 0))
            set_zmm(cpu, 2, struct.pack(
                "<4I", f32(1.0), f32(1.0), 0, 0x80000000))
        cpu = run("vrangeps xmm0, xmm1, xmm2, 0", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4),
                         [f32(1.0), 0x7FC12345, 0x80000000,
                          0])  # sign control 0: sign of src1
        with self.assertRaises(UnsupportedOpcode):
            run("vrangeps xmm0, xmm1, xmm2, 0x10", setup)

    def test_vreduce_host_vectors(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<4f", 3.7, -3.7, 0.3, -0.0))
        cases = {0: [-0.3, 0.3, 0.3], 1: [0.7, 0.3, 0.3],
                 2: [-0.3, -0.7, -0.7], 3: [0.7, -0.7, 0.3]}
        for imm, vals in cases.items():
            cpu = run(f"vreduceps xmm0, xmm1, {imm}", setup)
            got = [struct.unpack("<f", struct.pack("<I", b))[0]
                   for b in lanes(cpu, 0, 32, 3)]
            for g, v in zip(got, vals):
                self.assertAlmostEqual(g, v, places=6)
        cpu = run("vreduceps xmm0, xmm1, 0", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4)[3], 0)          # +0
        cpu = run("vreduceps xmm0, xmm1, 1", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4)[3], 0x80000000)  # -0

    def test_vreduce_exact_reference(self):
        # exact src - ROUND(2^M src) 2^-M for random-ish lanes
        vals = [123.456, -987.654, 0.001, 65536.5]
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<4f", *vals))
        cpu = run("vreduceps xmm0, xmm1, 0x20", setup)   # M=2, RN
        for i, v in enumerate(vals):
            x = Fraction(struct.unpack(
                "<f", struct.pack("<f", v))[0])
            exact = x - Fraction(round(x * 4), 4)
            self.assertEqual(lanes(cpu, 0, 32, 4)[i],
                             f32(float(exact)))

    def test_vfixupimm_classes_actions_mxcsr(self):
        table = 0x76543210   # class j -> action j
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 0, struct.pack("<8f", *([111.0] * 8)))
            set_zmm(cpu, 1, struct.pack(
                "<8I", 0x7FC00000, 0x7F812345, 0, 0x3F800000,
                0xFF800000, 0x7F800000, 0xC0200000, 0x40200000))
            set_zmm(cpu, 2, struct.pack("<8I", *([table] * 8)))
        cpu = run("vfixupimmps ymm0, ymm1, ymm2, 0xff\n"
                  "stmxcsr dword ptr [rbx]", setup)
        self.assertEqual(lanes(cpu, 0, 32, 8), [
            f32(111.0),          # QNaN class0 action0 preserve
            0x7F812345,          # SNaN action1 input
            0x7FC00000,          # zero action2 input as QNaN
            0xFFC00000,          # +1 action3 indefinite
            0xFF800000,          # -inf action4
            0x7F800000,          # +inf action5
            0xFF800000,          # neg finite action6: sign|inf
            0x80000000])         # pos finite action7: -0
        mxcsr = struct.unpack("<I", cpu.read(DATA, 4))[0]
        self.assertEqual(mxcsr & 0x1F80, 0x1F80)
        self.assertTrue(mxcsr & 1)        # IE requested
        self.assertTrue(mxcsr & 4)        # ZE requested

    def test_vfpclass(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<8I", 0x7FC00000, 0, 0x80000000, 0x7F800000,
                0xFF800000, 1, 0xBF800000, 0x7F812345))
        cpu = run("vfpclassps k1, ymm1, 0xff\n"
                  "vfpclassps k2, ymm1, 0x40", setup)
        self.assertEqual(cpu.k[1], 0b11111111)
        self.assertEqual(cpu.k[2], 0b01000000)  # negative finite

    def test_vgetmant(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<4f", 3.0, -3.0, 0.0,
                                        float("inf")))
        cpu = run("vgetmantps xmm0, xmm1, 0", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4),
                         [f32(1.5), f32(-1.5), f32(1.0), f32(1.0)])
        cpu = run("vgetmantps xmm0, xmm1, 8", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4)[1], 0xFFC00000)
        cpu = run("vgetmantps xmm0, xmm1, 1", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4)[0], f32(0.75))


class TestRcp14(unittest.TestCase):
    def test_specials_and_exact(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<8I", f32(3.0), 0, 0x80000000, 0x7F800000,
                0xFF800000, 1, 0x7F7FFFFF, 0x7FC12345))
        cpu = run("vrcp14ps ymm0, ymm1", setup)
        self.assertEqual(lanes(cpu, 0, 32, 8), [
            0x3EAAAAAB, 0x7F800000, 0xFF800000, 0, 0x80000000,
            0x7F800000, 0x00200000, 0x7FC12345])
        cpu = run("vrsqrt14ps ymm0, ymm1", setup)
        got = lanes(cpu, 0, 32, 8)
        self.assertEqual(got[0], 0x3F13CD3A)
        self.assertEqual(got[4], 0xFFC00000)   # rsqrt(-inf)
        self.assertEqual(got[6], 0x1F800000)


class TestScalarAndMisc(unittest.TestCase):
    def test_scalar_getexp_scalef(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<4f", 9.0, 8.0, 7.0, 6.0))
            set_zmm(cpu, 2, struct.pack("<4f", 8.0, 0, 0, 0))
        cpu = run("vgetexpss xmm0, xmm1, xmm2", setup)
        self.assertEqual(lanes(cpu, 0, 32, 4),
                         [f32(3.0), f32(8.0), f32(7.0), f32(6.0)])
        cpu = run("vscalefss xmm0, xmm1, xmm2", setup)
        # 9 * 2^floor(8) = 2304, upper from src1
        self.assertEqual(lanes(cpu, 0, 32, 4)[0], f32(2304.0))

    def test_unsigned_converts(self):
        def setup(cpu):
            cpu.reg["rax"] = (1 << 64) - 1
            set_zmm(cpu, 1, struct.pack("<4f", 9.0, 8.0, 7.0, 6.0))
            set_zmm(cpu, 2, struct.pack("<4f", 3.7, 0, 0, 0))
            set_zmm(cpu, 4, struct.pack("<2d", -0.5, 0.0))
        cpu = run("vcvtusi2sd xmm0, xmm1, rax\n"
                  "vcvtss2usi rcx, xmm2\n vcvttss2usi edx, xmm2\n"
                  "vcvtsd2usi rsi, xmm4", setup)
        self.assertEqual(lanes(cpu, 0, 64, 1)[0], f64(2.0 ** 64))
        self.assertEqual(cpu.reg["rcx"], 4)
        self.assertEqual(cpu.reg["rdx"], 3)
        self.assertEqual(cpu.reg["rsi"], 0)   # -0.5 rounds to 0

    def test_movdup_rotate_shifts(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<16f", *range(16)))
            set_zmm(cpu, 2, struct.pack("<32H",
                                        *([0x8001, 0x1234] * 16)))
            set_zmm(cpu, 3, struct.pack("<32H",
                                        *([1, 16] * 16)))
        cpu = run("vmovsldup zmm0, zmm1\n vmovshdup ymm4, ymm1\n"
                  "vprold zmm5, zmm1, 5\n vpsrlvw zmm6, zmm2, zmm3",
                  setup)
        self.assertEqual(lanes(cpu, 0, 32, 4),
                         [f32(0), f32(0), f32(2), f32(2)])
        self.assertEqual(lanes(cpu, 4, 32, 4),
                         [f32(1), f32(1), f32(3), f32(3)])
        v = f32(1.0)
        self.assertEqual(lanes(cpu, 5, 32, 2)[1],
                         ((v << 5) | (v >> 27)) & 0xFFFFFFFF)
        self.assertEqual(lanes(cpu, 6, 16, 2), [0x4000, 0])

    def test_testm_maddubsw_broadcast_x8(self):
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 1, bytes([0x0F, 0xF0] * 32))
            set_zmm(cpu, 2, bytes([0xF0, 0xF0] * 32))
            cpu.write(DATA, bytes(range(32)))
        cpu = run("vptestmb k1, zmm1, zmm2\n"
                  "vptestnmb k2, zmm1, zmm2\n"
                  "vpmaddubsw zmm0, zmm1, zmm2\n"
                  "vbroadcastf32x8 zmm3, ymmword ptr [rbx]\n"
                  "vinsertf32x8 zmm4, zmm3, ymm5, 1\n"
                  "vextracti32x8 ymm6, zmm4, 0", setup)
        self.assertEqual(cpu.k[1], 0xAAAAAAAAAAAAAAAA)
        self.assertEqual(cpu.k[2], 0x5555555555555555)
        self.assertEqual(lanes(cpu, 3, 8, 64),
                         list(range(32)) * 2)
        self.assertEqual(lanes(cpu, 6, 8, 32), list(range(32)))


if __name__ == "__main__":
    unittest.main()
