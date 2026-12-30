"""AMX-TILE/INT8/BF16 + XFD/XSAVE tile components.

Reference values are computed independently in this file from
the architectural definition (matrix form for INT8, exact
Fraction partial sums for BF16), not by reusing interpreter
helpers.  Encodings are clang-assembled.

Run: python3 -m unittest test_x86_amx
"""
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, Trap, UnsupportedOpcode

DATA = 0x40000
CFG = DATA
AMEM = DATA + 0x1000
BMEM = DATA + 0x2000
CMEM = DATA + 0x3000
XSAVE = DATA + 0x8000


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


def run(asm, setup=None, cpu=None):
    cpu = cpu or X86Min()
    cpu.load(assemble(asm + "\n ret"))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def cfg_bytes(shapes, palette=1, start_row=0):
    buf = bytearray(64)
    buf[0] = palette
    buf[1] = start_row
    for i, (rows, colsb) in enumerate(shapes):
        struct.pack_into("<H", buf, 16 + 2 * i, colsb)
        buf[48 + i] = rows
    return bytes(buf)


def configured(shapes):
    """CPU with tile config loaded from CFG via LDTILECFG."""
    cpu = X86Min()
    cpu.write(CFG, cfg_bytes(shapes))
    run("ldtilecfg [rax]", lambda c: c.reg.__setitem__("rax", CFG),
        cpu=cpu)
    return cpu


def cpuid(leaf, sub=0):
    cpu = run("cpuid", lambda c: (c.reg.__setitem__("rax", leaf),
                                  c.reg.__setitem__("rcx", sub)))
    return (cpu.reg["rax"], cpu.reg["rbx"], cpu.reg["rcx"],
            cpu.reg["rdx"])


class TestCpuidXcr0(unittest.TestCase):
    def test_amx_advertised(self):
        self.assertEqual(cpuid(0)[0], 0x1E)      # max basic leaf
        _, _, ecx, edx = cpuid(7, 0)
        self.assertTrue(edx >> 22 & 1)           # AMX-BF16
        self.assertTrue(edx >> 24 & 1)           # AMX-TILE
        self.assertTrue(edx >> 25 & 1)           # AMX-INT8
        self.assertFalse(edx >> 20 & 1)          # CET-IBT off
        self.assertFalse(ecx >> 7 & 1)           # CET-SS off
        eax, _, _, edx1 = cpuid(7, 1)
        self.assertFalse(eax >> 21 & 1)          # AMX-FP16 off
        self.assertFalse(edx1 >> 8 & 1)          # AMX-COMPLEX off
        self.assertFalse(edx1 >> 19 & 1)         # AVX10 off
        self.assertEqual(cpuid(0x24, 0), (0, 0, 0, 0))
        self.assertEqual(cpuid(0x1D, 0), (1, 0, 0, 0))
        self.assertEqual(cpuid(0x1D, 1),
                         (8192 | (1024 << 16), 64 | (8 << 16),
                          16, 0))
        self.assertEqual(cpuid(0x1E, 0), (0, 16 | (64 << 8), 0, 0))
        self.assertEqual(cpuid(0x1E, 1), (0, 0, 0, 0))

    def test_xsave_enumeration(self):
        self.assertEqual(cpuid(0xD, 0), (0x600E7, 10688, 10688, 0))
        # XSAVEOPT/XSAVEC/XGETBV1/XSAVES/XFD
        self.assertEqual(cpuid(0xD, 1), (0x1F, 10688, 0, 0))
        self.assertEqual(cpuid(0xD, 17), (64, 2432, 0, 0))
        self.assertEqual(cpuid(0xD, 18), (8192, 2496, 0, 0))
        cpu = run("xor ecx, ecx\n xgetbv")
        self.assertEqual((cpu.reg["rax"], cpu.reg["rdx"]),
                         (0x600E7, 0))
        cpu = run("mov ecx, 1\n xgetbv")
        self.assertEqual((cpu.reg["rax"], cpu.reg["rdx"]),
                         (0x600E7, 0))


class TestTileConfig(unittest.TestCase):
    def test_load_store_release(self):
        shapes = [(16, 64), (4, 32), (0, 0), (1, 4)]
        cpu = configured(shapes)
        self.assertEqual(cpu.tile_palette, 1)
        self.assertEqual(cpu.tile_rows[:4], [16, 4, 0, 1])
        self.assertEqual(cpu.tile_colsb[:4], [64, 32, 0, 4])
        run("sttilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CMEM), cpu=cpu)
        self.assertEqual(cpu.read(CMEM, 64), cfg_bytes(shapes))
        run("tilerelease\n sttilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CMEM), cpu=cpu)
        self.assertEqual(cpu.tile_palette, 0)
        self.assertEqual(cpu.read(CMEM, 64), bytes(64))

    def test_ldtilecfg_zeroes_data_and_palette0_ignores_rest(self):
        cpu = configured([(2, 8), (2, 8), (2, 8)])
        cpu.tmm[1][:] = bytes([0xAA] * 1024)
        cpu.write(CFG, bytes([0] + [0xFF] * 63))
        run("ldtilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CFG), cpu=cpu)
        self.assertEqual(cpu.tile_palette, 0)
        self.assertEqual(bytes(cpu.tmm[1]), bytes(1024))

    def test_invalid_config_gp(self):
        bad = []
        buf = bytearray(cfg_bytes([(2, 8)])); buf[0] = 2
        bad.append(bytes(buf))                    # palette 2 (ACE)
        buf = bytearray(cfg_bytes([(2, 8)])); buf[5] = 1
        bad.append(bytes(buf))                    # reserved 2-15
        buf = bytearray(cfg_bytes([(2, 8)])); buf[40] = 1
        bad.append(bytes(buf))                    # reserved 32-47
        buf = bytearray(cfg_bytes([(2, 8)])); buf[63] = 1
        bad.append(bytes(buf))                    # reserved 56-63
        bad.append(cfg_bytes([(17, 8)]))          # rows > 16
        bad.append(cfg_bytes([(2, 65)]))          # colsb > 64
        bad.append(cfg_bytes([(0, 8)]))           # rows 0, colsb set
        bad.append(cfg_bytes([(2, 0)]))           # colsb 0, rows set
        for blob in bad:
            cpu = X86Min()
            cpu.write(CFG, blob)
            with self.assertRaises(Trap) as cm:
                run("ldtilecfg [rax]",
                    lambda c: c.reg.__setitem__("rax", CFG), cpu=cpu)
            self.assertEqual(cm.exception.kind, "gp")

    def test_unconfigured_tile_ud(self):
        cpu = X86Min()
        for asm in ("tilezero tmm0",
                    "tileloadd tmm0, [rax+rcx]",
                    "tilestored [rax+rcx], tmm0",
                    "tdpbssd tmm0, tmm1, tmm2"):
            with self.assertRaises(Trap) as cm:
                run(asm, cpu=cpu)
            self.assertEqual(cm.exception.kind, "ud", asm)
        # STTILECFG/TILERELEASE are legal unconfigured
        run("tilerelease\n sttilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CMEM), cpu=cpu)
        self.assertEqual(cpu.read(CMEM, 64), bytes(64))


class TestTileLoadStore(unittest.TestCase):
    def test_stride_disp_and_zeroing(self):
        cpu = configured([(3, 12), (0, 0)])
        cpu.tmm[0][:] = bytes([0xEE] * 1024)
        rows = [bytes(range(r * 16, r * 16 + 12)) for r in range(3)]
        for r, row in enumerate(rows):
            cpu.write(AMEM + 8 + r * 32, row + b"XXXX")
        # base+disp8 = row 0, stride = rcx*2 = 32
        run("tileloadd tmm0, [rbx+rcx*2+8]",
            lambda c: (c.reg.__setitem__("rbx", AMEM),
                       c.reg.__setitem__("rcx", 16)), cpu=cpu)
        for r, row in enumerate(rows):
            self.assertEqual(bytes(cpu.tmm[0][r * 64:r * 64 + 12]),
                             row)
            self.assertEqual(bytes(cpu.tmm[0][r * 64 + 12:
                                              (r + 1) * 64]),
                             bytes(52))
        self.assertEqual(bytes(cpu.tmm[0][3 * 64:]), bytes(13 * 64))
        # store back with a different stride, T1 load form too
        run("tilestored [rbx+rcx], tmm0\n tileloaddt1 tmm0, [rbx+rcx]",
            lambda c: (c.reg.__setitem__("rbx", CMEM),
                       c.reg.__setitem__("rcx", 16)), cpu=cpu)
        for r, row in enumerate(rows):
            self.assertEqual(cpu.read(CMEM + r * 16, 12), row)
            self.assertEqual(bytes(cpu.tmm[0][r * 64:r * 64 + 12]),
                             row)

    def test_no_index_stride_zero(self):
        cpu = configured([(4, 8)])
        cpu.write(AMEM, b"ABCDEFGH")
        # SIB with index=4 (riz): stride 0, every row same source
        run("tileloadd tmm0, [rbx+riz]",
            lambda c: c.reg.__setitem__("rbx", AMEM), cpu=cpu)
        for r in range(4):
            self.assertEqual(bytes(cpu.tmm[0][r * 64:r * 64 + 8]),
                             b"ABCDEFGH")

    def test_colsb_not_multiple_of_4_ud(self):
        cpu = configured([(2, 6)])
        with self.assertRaises(Trap) as cm:
            run("tileloadd tmm0, [rbx+rcx]",
                lambda c: (c.reg.__setitem__("rbx", AMEM),
                           c.reg.__setitem__("rcx", 16)), cpu=cpu)
        self.assertEqual(cm.exception.kind, "ud")

    def test_restart_start_row_on_fault(self):
        cpu = configured([(4, 8)])
        cpu.write(AMEM, b"ROW0ROW0")
        # stride into unmapped memory on row 1
        cpu.reg["rbx"] = AMEM
        cpu.reg["rcx"] = 0x7F0000000000
        cpu.load(assemble("tileloadd tmm0, [rbx+rcx]\n ret"))
        with self.assertRaises(MemoryError):
            cpu.run()
        self.assertEqual(cpu.tile_start_row, 1)
        self.assertEqual(bytes(cpu.tmm[0][:8]), b"ROW0ROW0")
        # resume: point stride at mapped rows; row 0 preserved
        for r in range(1, 4):
            cpu.write(AMEM + r * 16, b"ROW%dROW%d" % (r, r))
        cpu.reg["rcx"] = 16
        cpu.load(assemble("tileloadd tmm0, [rbx+rcx]\n ret"))
        cpu.run()
        self.assertEqual(cpu.tile_start_row, 0)
        for r in range(4):
            self.assertEqual(bytes(cpu.tmm[0][r * 64:r * 64 + 8]),
                             b"ROW%dROW%d" % (r, r))


def int8_reference(a_mat, b_mat, c_mat, a_signed, b_signed):
    """C[m][n] += sum_k A[m][k]*B[k][n] in matrix form."""
    def conv(v, signed):
        return v - 256 if signed and v >= 128 else v
    out = []
    for m, a_row in enumerate(a_mat):
        row = []
        for n in range(len(c_mat[0])):
            total = c_mat[m][n] + sum(
                conv(a_row[k], a_signed) *
                conv(b_mat[k][n], b_signed)
                for k in range(len(a_row)))
            row.append(total & 0xFFFFFFFF)
        out.append(row)
    return out


class TestTdpInt8(unittest.TestCase):
    def run_tdp(self, mnemonic, m, kbytes, n, a_signed, b_signed,
                seed):
        rng = random.Random(seed)
        a_mat = [[rng.randrange(256) for _ in range(kbytes)]
                 for _ in range(m)]
        b_mat = [[rng.randrange(256) for _ in range(n)]
                 for _ in range(kbytes)]
        c_mat = [[rng.randrange(-1000, 1000) for _ in range(n)]
                 for _ in range(m)]
        # tile shapes: C m x 4n, A m x kbytes, B kbytes/4 x 4n
        cpu = configured([(m, 4 * n), (m, kbytes),
                          (kbytes // 4, 4 * n)])
        for r in range(m):
            cpu.write(AMEM + r * 64, bytes(a_mat[r]))
            cpu.write(CMEM + r * 64,
                      struct.pack("<%di" % n, *c_mat[r]))
        for kg in range(kbytes // 4):
            row = bytearray()
            for nn in range(n):
                row += bytes(b_mat[4 * kg + j][nn] for j in range(4))
            cpu.write(BMEM + kg * 64, bytes(row))
        run("mov ecx, 64\n"
            "tileloadd tmm1, [rbx+rcx]\n"
            "tileloadd tmm2, [rdx+rcx]\n"
            "tileloadd tmm0, [rsi+rcx]\n"
            f"{mnemonic} tmm0, tmm1, tmm2\n"
            "tilestored [rdi+rcx], tmm0",
            lambda c: (c.reg.__setitem__("rbx", AMEM),
                       c.reg.__setitem__("rdx", BMEM),
                       c.reg.__setitem__("rsi", CMEM),
                       c.reg.__setitem__("rdi", CMEM + 0x800)),
            cpu=cpu)
        want = int8_reference(a_mat, b_mat, c_mat, a_signed,
                              b_signed)
        for r in range(m):
            got = struct.unpack_from("<%dI" % n,
                                     cpu.read(CMEM + 0x800 + r * 64,
                                              4 * n))
            self.assertEqual(list(got), want[r],
                             f"{mnemonic} row {r}")

    def test_all_signedness(self):
        self.run_tdp("tdpbssd", 5, 24, 7, True, True, 1)
        self.run_tdp("tdpbsud", 5, 24, 7, True, False, 2)
        self.run_tdp("tdpbusd", 5, 24, 7, False, True, 3)
        self.run_tdp("tdpbuud", 5, 24, 7, False, False, 4)

    def test_full_tiles(self):
        self.run_tdp("tdpbssd", 16, 64, 16, True, True, 5)
        self.run_tdp("tdpbuud", 16, 64, 16, False, False, 6)

    def test_shape_and_distinct_ud(self):
        cpu = configured([(2, 8), (3, 8), (2, 8)])  # A rows != C
        with self.assertRaises(Trap) as cm:
            run("tdpbssd tmm0, tmm1, tmm2", cpu=cpu)
        self.assertEqual(cm.exception.kind, "ud")
        cpu = configured([(2, 8), (2, 8), (3, 8)])  # B rows != K/4
        with self.assertRaises(Trap):
            run("tdpbssd tmm0, tmm1, tmm2", cpu=cpu)
        cpu = configured([(2, 8), (2, 8), (2, 12)])  # B colsb != C
        with self.assertRaises(Trap):
            run("tdpbssd tmm0, tmm1, tmm2", cpu=cpu)
        cpu = configured([(2, 8), (2, 8), (2, 8)])
        # assembler rejects non-distinct tiles; hand-encode
        for asm in (".byte 0xc4,0xe2,0x6b,0x5e,0xc0",   # d=s1
                    ".byte 0xc4,0xe2,0x7b,0x5e,0xc1",   # d=s2
                    ".byte 0xc4,0xe2,0x73,0x5e,0xc1"):  # s1=s2
            with self.assertRaises(Trap, msg=asm):
                run(asm, cpu=cpu)


def bf16_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0] >> 16


def ref_round_f32(exact, neg_zero=False):
    """Exact Fraction -> FP32 bits, RNE, FTZ (test-local)."""
    if exact == 0:
        return 0x80000000 if neg_zero else 0
    sign = 0x80000000 if exact < 0 else 0
    v = abs(exact)
    # scale to [2^23, 2^24) mantissa at exponent e
    e = v.numerator.bit_length() - v.denominator.bit_length()
    while Fraction(2) ** e > v:
        e -= 1
    while Fraction(2) ** (e + 1) <= v:
        e += 1
    if e < -126:
        return sign                      # FTZ
    if e > 127:
        return sign | 0x7F800000
    scaled = v / Fraction(2) ** (e - 23)
    q, r = divmod(scaled.numerator, scaled.denominator)
    if 2 * r > scaled.denominator or \
            (2 * r == scaled.denominator and q & 1):
        q += 1
        if q >> 24:
            q >>= 1
            e += 1
            if e > 127:
                return sign | 0x7F800000
    return sign | ((e + 127) << 23) | (q & 0x7FFFFF)


def ref_bf16_value(bits16):
    """BF16 -> Fraction with DAZ; None for inf/nan."""
    exp = (bits16 >> 7) & 0xFF
    if exp == 0xFF:
        return None
    if exp == 0:
        return Fraction(0)               # DAZ (sign lost: zero)
    mant = 0x80 | (bits16 & 0x7F)
    v = Fraction(mant) * Fraction(2) ** (exp - 134)
    return -v if bits16 >> 15 else v


class TestTdpBf16(unittest.TestCase):
    def test_matmul_reference(self):
        rng = random.Random(11)
        m, kgroups, n = 4, 6, 5
        a = [[rng.choice([0.5, -1.25, 2.0, 0.1, -3.75, 16.0,
                          0.00390625]) for _ in range(2 * kgroups)]
             for _ in range(m)]
        b = [[rng.choice([1.0, -0.5, 0.25, 4.5, -2.25, 0.0078125])
              for _ in range(n)] for _ in range(2 * kgroups)]
        c0 = [[rng.choice([0.0, 1.5, -0.25]) for _ in range(n)]
              for _ in range(m)]
        cpu = configured([(m, 4 * n), (m, 4 * kgroups),
                          (kgroups, 4 * n)])
        for r in range(m):
            cpu.write(AMEM + r * 64, b"".join(
                struct.pack("<H", bf16_bits(v)) for v in a[r]))
            cpu.write(CMEM + r * 64,
                      struct.pack("<%df" % n, *c0[r]))
        for kg in range(kgroups):
            row = b""
            for nn in range(n):
                row += struct.pack(
                    "<HH", bf16_bits(b[2 * kg][nn]),
                    bf16_bits(b[2 * kg + 1][nn]))
            cpu.write(BMEM + kg * 64, row)
        run("mov ecx, 64\n"
            "tileloadd tmm1, [rbx+rcx]\n"
            "tileloadd tmm2, [rdx+rcx]\n"
            "tileloadd tmm0, [rsi+rcx]\n"
            "tdpbf16ps tmm0, tmm1, tmm2\n"
            "tilestored [rdi+rcx], tmm0",
            lambda c: (c.reg.__setitem__("rbx", AMEM),
                       c.reg.__setitem__("rdx", BMEM),
                       c.reg.__setitem__("rsi", CMEM),
                       c.reg.__setitem__("rdi", CMEM + 0x800)),
            cpu=cpu)
        for r in range(m):
            for nn in range(n):
                temp = [Fraction(0), Fraction(0)]
                temp_bits = [0, 0]
                for kg in range(kgroups):
                    for half in (0, 1):
                        av = ref_bf16_value(
                            bf16_bits(a[r][2 * kg + half]))
                        bv = ref_bf16_value(
                            bf16_bits(b[2 * kg + half][nn]))
                        acc = struct.unpack(
                            "<f", struct.pack("<I",
                                              temp_bits[half]))[0]
                        exact = Fraction(acc) + av * bv
                        temp_bits[half] = ref_round_f32(exact)
                total_bits = ref_round_f32(
                    Fraction(struct.unpack(
                        "<f", struct.pack("<I", temp_bits[0]))[0]) +
                    Fraction(struct.unpack(
                        "<f", struct.pack("<I", temp_bits[1]))[0]))
                want = ref_round_f32(
                    Fraction(c0[r][nn]) + Fraction(struct.unpack(
                        "<f", struct.pack("<I", total_bits))[0]))
                got = struct.unpack_from(
                    "<I", cpu.read(CMEM + 0x800 + r * 64, 4 * n),
                    4 * nn)[0]
                self.assertEqual(got, want, f"C[{r}][{nn}]")

    def test_specials_daz_ftz_nan_inf(self):
        # 1x1x1: A pair (a0,a1), B pair (b0,b1), C scalar
        def one(a0, a1, b0, b1, c_bits):
            cpu = configured([(1, 4), (1, 4), (1, 4)])
            cpu.write(AMEM, struct.pack("<HH", a0, a1))
            cpu.write(BMEM, struct.pack("<HH", b0, b1))
            cpu.write(CMEM, struct.pack("<I", c_bits))
            run("mov ecx, 64\n"
                "tileloadd tmm1, [rbx+rcx]\n"
                "tileloadd tmm2, [rdx+rcx]\n"
                "tileloadd tmm0, [rsi+rcx]\n"
                "tdpbf16ps tmm0, tmm1, tmm2\n"
                "tilestored [rdi+rcx], tmm0",
                lambda c: (c.reg.__setitem__("rbx", AMEM),
                           c.reg.__setitem__("rdx", BMEM),
                           c.reg.__setitem__("rsi", CMEM),
                           c.reg.__setitem__("rdi", CMEM + 0x800)),
                cpu=cpu)
            return struct.unpack("<I",
                                 cpu.read(CMEM + 0x800, 4))[0]
        one_bf = bf16_bits(1.0)
        # DAZ: denormal bf16 input (0x0001) counts as zero
        self.assertEqual(one(0x0001, 0, one_bf, 0, 0), 0)
        # FTZ: smallest normal bf16 squared-ish tiny product
        # 2^-126 (bf16 exp 1) * 0.5 -> 2^-127 denormal f32 -> 0
        self.assertEqual(one(0x0080, 0, bf16_bits(0.5), 0, 0), 0)
        # inf * 0 -> indefinite QNaN
        self.assertEqual(one(0x7F80, 0, 0, 0, 0), 0xFFC00000)
        # NaN input quieted and propagated with payload
        self.assertEqual(one(0x7FC1, 0, one_bf, 0, 0), 0x7FC10000)
        # partial sums start at +0, so -0 products and a -0
        # accumulator still give +0 (RNE exact-zero sign rule)
        self.assertEqual(one(0x8000, 0x8000, one_bf, one_bf,
                             0x80000000), 0)
        # FTZ edge: partial sum 2^-126 plus a -2^-150 product
        # is the exact midpoint below the smallest normal;
        # RNE ties to even -> smallest normal, which FTZ keeps
        cpu = configured([(1, 4), (1, 8), (2, 4)])
        cpu.write(AMEM, struct.pack("<4H", 0x0080, 0, 0x0080, 0))
        cpu.write(BMEM, struct.pack("<HH", one_bf, 0) + bytes(60)
                  + struct.pack("<HH", 0xB380, 0))
        run("mov ecx, 64\n"
            "tileloadd tmm1, [rbx+rcx]\n"
            "tileloadd tmm2, [rdx+rcx]\n"
            "tilezero tmm0\n"
            "tdpbf16ps tmm0, tmm1, tmm2\n"
            "tilestored [rdi+rcx], tmm0",
            lambda c: (c.reg.__setitem__("rbx", AMEM),
                       c.reg.__setitem__("rdx", BMEM),
                       c.reg.__setitem__("rdi", CMEM)),
            cpu=cpu)
        self.assertEqual(struct.unpack("<I", cpu.read(CMEM, 4))[0],
                         0x00800000)
        # overflow -> inf
        self.assertEqual(one(0x7F7F, 0, bf16_bits(4.0), 0, 0),
                         0x7F800000)

    def test_tdpfp16ps_unsupported(self):
        cpu = configured([(1, 4), (1, 4), (1, 4)])
        with self.assertRaises(UnsupportedOpcode):
            run("tdpfp16ps tmm0, tmm1, tmm2", cpu=cpu)


class TestXsaveTile(unittest.TestCase):
    def setup_tiles(self):
        cpu = configured([(2, 8), (2, 8), (2, 8)])
        for i in range(8):
            cpu.tmm[i][:] = bytes([i + 1] * 1024)
        return cpu

    def test_standard_roundtrip(self):
        cpu = self.setup_tiles()
        mask = (1 << 17) | (1 << 18)
        run("xsave [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", mask & 0xFFFFFFFF),
                       c.reg.__setitem__("rdx", mask >> 32)),
            cpu=cpu)
        area = cpu.read(XSAVE, 10688)
        bv, xcomp = struct.unpack_from("<QQ", area, 512)
        self.assertEqual(bv, mask)
        self.assertEqual(xcomp, 0)
        self.assertEqual(area[2432:2496],
                         cfg_bytes([(2, 8), (2, 8), (2, 8)]))
        self.assertEqual(area[2496:2496 + 1024], bytes([1] * 1024))
        self.assertEqual(area[2496 + 7 * 1024:10688],
                         bytes([8] * 1024))
        run("tilerelease", cpu=cpu)
        self.assertEqual(cpu.tile_palette, 0)
        run("xrstor [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", mask & 0xFFFFFFFF),
                       c.reg.__setitem__("rdx", mask >> 32)),
            cpu=cpu)
        self.assertEqual(cpu.tile_palette, 1)
        self.assertEqual(cpu.tile_rows[:3], [2, 2, 2])
        self.assertEqual(bytes(cpu.tmm[7]), bytes([8] * 1024))

    def test_compacted_and_init_missing(self):
        cpu = self.setup_tiles()
        mask = 1 << 18
        run("xsavec [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", mask),
                       c.reg.__setitem__("rdx", 0)),
            cpu=cpu)
        area = cpu.read(XSAVE, 576 + 8192)
        bv, xcomp = struct.unpack_from("<QQ", area, 512)
        self.assertEqual(bv, mask)
        self.assertEqual(xcomp, mask | (1 << 63))
        self.assertEqual(area[576:576 + 1024], bytes([1] * 1024))
        # restore with cfg also requested: cfg had no slot -> INIT,
        # data restored from its compacted slot
        both = (1 << 17) | (1 << 18)
        run("xrstor [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", both & 0xFFFFFFFF),
                       c.reg.__setitem__("rdx", both >> 32)),
            cpu=cpu)
        self.assertEqual(cpu.tile_palette, 0)
        self.assertEqual(bytes(cpu.tmm[3]), bytes([4] * 1024))

    def test_xrstor_invalid_cfg_gp(self):
        cpu = self.setup_tiles()
        mask = 1 << 17
        run("xsave [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", mask & 0xFFFFFFFF),
                       c.reg.__setitem__("rdx", mask >> 32)),
            cpu=cpu)
        cpu.write(XSAVE + 2432, bytes([9] + [0] * 63))
        with self.assertRaises(Trap) as cm:
            run("xrstor [rbx]",
                lambda c: (c.reg.__setitem__("rbx", XSAVE),
                           c.reg.__setitem__("rax",
                                             mask & 0xFFFFFFFF),
                           c.reg.__setitem__("rdx", mask >> 32)),
                cpu=cpu)
        self.assertEqual(cm.exception.kind, "gp")
        self.assertEqual(cpu.tile_palette, 1)   # state unchanged


class TestXfd(unittest.TestCase):
    def test_nm_and_exemptions(self):
        cpu = configured([(2, 8), (2, 8), (2, 8)])
        cpu.xfd = 1 << 18
        for asm in ("tilezero tmm0",
                    "tileloadd tmm0, [rbx+rcx]",
                    "tilestored [rbx+rcx], tmm0",
                    "tdpbssd tmm0, tmm1, tmm2"):
            with self.assertRaises(Trap) as cm:
                run(asm, lambda c: (
                    c.reg.__setitem__("rbx", AMEM),
                    c.reg.__setitem__("rcx", 64)), cpu=cpu)
            self.assertEqual(cm.exception.kind, "nm", asm)
        self.assertEqual(cpu.xfd_err, 1 << 18)
        # config maintenance never raises #NM
        run("sttilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CMEM), cpu=cpu)
        cpu.write(CFG, cfg_bytes([(2, 8), (2, 8), (2, 8)]))
        run("ldtilecfg [rax]",
            lambda c: c.reg.__setitem__("rax", CFG), cpu=cpu)
        run("tilerelease", cpu=cpu)

    def test_xsave_under_xfd_saves_init(self):
        cpu = configured([(2, 8), (2, 8), (2, 8)])
        cpu.tmm[0][:] = bytes([0x5A] * 1024)
        cpu.xfd = 1 << 18
        mask = (1 << 17) | (1 << 18)
        run("xsave [rbx]",
            lambda c: (c.reg.__setitem__("rbx", XSAVE),
                       c.reg.__setitem__("rax", mask & 0xFFFFFFFF),
                       c.reg.__setitem__("rdx", mask >> 32)),
            cpu=cpu)
        area = cpu.read(XSAVE, 10688)
        bv = struct.unpack_from("<Q", area, 512)[0]
        self.assertEqual(bv, 1 << 17)       # data bit clear
        self.assertEqual(area[2496:], bytes(8192))
        self.assertEqual(area[2432], 1)     # cfg still saved

    def test_rdmsr_wrmsr_xfd(self):
        cpu = run("mov ecx, 0x1c4\n"
                  "mov eax, 0x40000\n xor edx, edx\n wrmsr\n"
                  "rdmsr")
        self.assertEqual(cpu.xfd, 1 << 18)
        self.assertEqual(cpu.reg["rax"], 1 << 18)
        self.assertEqual(cpu.reg["rdx"], 0)


if __name__ == "__main__":
    unittest.main()
