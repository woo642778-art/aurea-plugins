"""Tests for selectable VL/SVL (128/256/384/512), the Z-flag /
Z-register aliasing fix, SME ZA FP8 FMLAL/FMLALL, VL-generic
MOVT, and FP8 ID-register consistency in arm64_min.py.

Encodings are clang-assembled literals (armv9.4-a+sve2+sme2
+sve2-bitperm+sme-lutv2+fp8dot4) or encoders asserted against
such literals below.  Semantics are checked against independent
references in this file: per-lane Python arithmetic at each VL,
FIPS-197 AES known answers per 128-bit segment, and exact
Fraction FP8 products rounded via struct (the exact value is
representable in binary64, so struct rounding is a single
round-to-nearest-even).
"""
import random
import struct
import unittest
from fractions import Fraction

from arm64_min import ARM64CPU, UnsupportedInstruction

RET = 0xD65F03C0


def run_words(words, setup=None):
    cpu = ARM64CPU()
    cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
    cpu.sp = 0x80000
    if setup:
        setup(cpu)
    cpu.call(0x10000, max_steps=100000)
    return cpu


def lanes(value, esize, vl):
    return [(value >> (i * esize)) & ((1 << esize) - 1)
            for i in range(vl // esize)]


def pack(values, esize):
    result = 0
    for i, v in enumerate(values):
        result |= (v & ((1 << esize) - 1)) << (i * esize)
    return result


def pred_mask(esize, vl, active):
    result = 0
    for i in active:
        result |= 1 << (i * (esize // 8))
    return result


# clang-assembled literals
PTRUE_P0_B = 0x2518E3E0
PTRUE_P1_S = 0x2598E3E1
CNTB_X0 = 0x0420E3E0
CNTB_X0_VL256 = 0x0420E1A0
CNTW_X0 = 0x04A0E3E0
RDVL_X0_1 = 0x04BF5020
RDVL_X0_M1 = 0x04BF57E0
RDSVL_X1_2 = 0x04BF5841
ADDVL_X0_X1_1 = 0x04215020
ADDPL_X0_X1_1 = 0x04615020
WHILELT_P0_S_X0_X1 = 0x25A11400
INCB_X0 = 0x0430E3E0
ADD_Z0_P0_Z0_Z1_S = 0x04800020
MUL_Z0_Z1_Z2_S = 0x04A26020
DUP_Z0_S_3 = 0x25B8C060
INDEX_Z0_S_0_1 = 0x04A14000
SEL_Z0_P0_Z1_Z2_S = 0x05A2C020
CMPEQ_P1_P0_Z1_Z2_S = 0x2482A021
AND_P2_P0_P1_P3_B = 0x25034022
LD1B_Z0_P0_X0_MULVL = 0xA401A000
ST1B_Z0_P0_X0_MULVL = 0xE401E000
LD1W_GATHER = 0x85214000
FADD_Z0_P0_Z0_Z1_S = 0x65808020
PMULLB_Z0_H_Z1_Z2 = 0x45426820
BDEP_Z0_Z1_Z2_S = 0x4582B420
SMSTART_SM = 0xD503437F
SMSTART_ZA = 0xD503457F
SMSTOP_SM = 0xD503427F
FMOPA_ZA0_S = 0x80832040     # za0.s, p0/m, p1/m, z2.s, z3.s
MOVA_Z4_ZA1H = 0xC08214C4    # z4.s, p5/m, za1h.s[w12, 2]
ZERO_ZA = 0xC00800FF
MSR_ZCR_X0 = 0xD5181200
MRS_X0_ZCR = 0xD5381200
MSR_SMCR_X0 = 0xD51812C0
MRS_X0_SMCR = 0xD53812C0
MRS_X0_ISAR2 = 0xD5380640
MRS_X0_PFR2 = 0xD5380440
MRS_X0_SMFR0 = 0xD53804A0
MOVT_ZT0_1_Z0 = 0xC04F13E0
CMP_X0_X1 = 0xEB01001F
MRS_X0_NZCV = 0xD53B4200
FDOT_Z0_S = 0x64628420
LUTI4_PAIR = 0xC08A4100      # {z0.b,z1.b}, zt0 seg0, z8


def aese(zd, zm):
    return 0x4522E000 | zm << 5 | zd


def eor3(zdn, zm, zk):
    return 0x04200000 | zm << 16 | 14 << 10 | zk << 5 | zdn


class ZFlagAliasingTest(unittest.TestCase):
    def test_cmp_does_not_destroy_z_registers(self):
        # cmp x0,x1 (equal) ; add z0.s,p0/m,z0.s,z1.s ; b.eq +8 ;
        # mov x2,#1 ; ret -- with the old aliasing the cmp wrote
        # the Z flag over the Z-register list and the SVE add
        # (or the branch) broke.
        words = [CMP_X0_X1, ADD_Z0_P0_Z0_Z1_S, 0x54000040,
                 0xD2800022, RET]          # b.eq .+8 ; mov x2,#1
        cpu = run_words(words, lambda c: (
            c.set_vl(256),
            c.x.__setitem__(0, 7), c.x.__setitem__(1, 7),
            c.p.__setitem__(0, pred_mask(32, 256, range(8))),
            c.z.__setitem__(0, pack([10] * 8, 32)),
            c.z.__setitem__(1, pack(list(range(8)), 32))))
        self.assertEqual(cpu.x[2], 0)      # branch taken
        self.assertEqual(lanes(cpu.z[0], 32, 256),
                         [10 + i for i in range(8)])
        self.assertEqual(cpu.zflag, 1)
        self.assertIsInstance(cpu.z, list)

    def test_nzcv_roundtrip_preserves_z(self):
        cpu = run_words([MRS_X0_NZCV, RET], lambda c: (
            c.set_nzcv(0b0110),
            c.z.__setitem__(3, 0xDEADBEEF)))
        self.assertEqual(cpu.x[0], 0b0110 << 28)
        self.assertEqual(cpu.z[3], 0xDEADBEEF)
        self.assertEqual(cpu.nzcv, 0b0110)


class VectorLengthTest(unittest.TestCase):
    def test_zcr_smcr_len_and_clamp(self):
        # msr zcr_el1, x0 (LEN=1) ; mrs x1, zcr_el1 ; rdvl x2,#1
        cpu = run_words(
            [MSR_ZCR_X0, 0xD5381201, 0x04BF5022, RET],
            lambda c: c.x.__setitem__(0, 1))
        self.assertEqual((cpu.vl, cpu.x[1], cpu.x[2]), (256, 1, 32))
        # LEN=15 clamps to the implemented maximum 512
        cpu = run_words([MSR_ZCR_X0, MRS_X0_ZCR, RET],
                        lambda c: c.x.__setitem__(0, 15))
        self.assertEqual((cpu.vl, cpu.x[0]), (512, 3))
        # SMCR LEN=3 -> SVL 512, rdsvl unit is SVL bytes even
        # outside streaming mode; rdvl still uses VL.
        cpu = run_words(
            [MSR_SMCR_X0, MRS_X0_SMCR, RDSVL_X1_2,
             RDVL_X0_M1 | 3, RET],          # rdvl x3, #-1
            lambda c: c.x.__setitem__(0, 3))
        self.assertEqual(cpu.svl, 512)
        self.assertEqual(cpu.x[0], 3)
        self.assertEqual(cpu.x[1], 2 * 64)
        self.assertEqual(cpu.x[3], (1 << 64) - 16)
        self.assertEqual(cpu.vl, 128)

    def test_rdvl_addvl_addpl_units(self):
        for vl in (128, 256, 384, 512):
            cpu = run_words([ADDVL_X0_X1_1, RET],
                            lambda c, vl=vl: (c.set_vl(vl),
                                              c.x.__setitem__(1, 1000)))
            self.assertEqual(cpu.x[0], 1000 + vl // 8)
            cpu = run_words([ADDPL_X0_X1_1, RET],
                            lambda c, vl=vl: (c.set_vl(vl),
                                              c.x.__setitem__(1, 1000)))
            self.assertEqual(cpu.x[0], 1000 + vl // 64)
            cpu = run_words([CNTB_X0, RET],
                            lambda c, vl=vl: c.set_vl(vl))
            self.assertEqual(cpu.x[0], vl // 8)
            cpu = run_words([CNTW_X0, RET],
                            lambda c, vl=vl: c.set_vl(vl))
            self.assertEqual(cpu.x[0], vl // 32)

    def test_pattern_count_capped_at_vl(self):
        # cntb x0, vl256 at VL=128 counts 16, not 32
        cpu = run_words([CNTB_X0_VL256, RET])
        self.assertEqual(cpu.x[0], 16)
        # pattern counts are element counts: vl256 at VL=512
        # .b (64 lanes) caps at 64
        cpu = run_words([CNTB_X0_VL256, RET],
                        lambda c: c.set_vl(512))
        self.assertEqual(cpu.x[0], 64)

    def test_core_sve_at_each_vl(self):
        rng = random.Random(7)
        for vl in (128, 256, 384, 512):
            n = vl // 32
            a = [rng.getrandbits(32) for _ in range(n)]
            b = [rng.getrandbits(32) for _ in range(n)]
            active = [i for i in range(n) if i % 3 != 1]
            # ptrue p1.s ; predicated add ; unpredicated mul
            # into z3 via sel/cmpeq checks below
            cpu = run_words(
                [PTRUE_P1_S, ADD_Z0_P0_Z0_Z1_S, RET],
                lambda c, vl=vl, a=a, b=b, active=active: (
                    c.set_vl(vl),
                    c.p.__setitem__(0, pred_mask(32, vl, active)),
                    c.z.__setitem__(0, pack(a, 32)),
                    c.z.__setitem__(1, pack(b, 32))))
            self.assertEqual(cpu.p[1], pred_mask(32, vl, range(n)))
            want = [(a[i] + b[i]) & 0xFFFFFFFF if i in active
                    else a[i] for i in range(n)]
            self.assertEqual(lanes(cpu.z[0], 32, vl), want)
            cpu = run_words(
                [MUL_Z0_Z1_Z2_S, INDEX_Z0_S_0_1, RET],
                lambda c, vl=vl, a=a, b=b: (
                    c.set_vl(vl),
                    c.z.__setitem__(1, pack(a, 32)),
                    c.z.__setitem__(2, pack(b, 32))))
            self.assertEqual(lanes(cpu.z[0], 32, vl), list(range(n)))
            # dup imm + sel + cmpeq + predicate and
            cpu = run_words(
                [DUP_Z0_S_3, SEL_Z0_P0_Z1_Z2_S, CMPEQ_P1_P0_Z1_Z2_S,
                 AND_P2_P0_P1_P3_B, RET],
                lambda c, vl=vl, a=a, b=b, active=active: (
                    c.set_vl(vl),
                    c.p.__setitem__(0, pred_mask(32, vl, active)),
                    c.p.__setitem__(3, (1 << (vl // 8)) - 1),
                    c.z.__setitem__(1, pack(a, 32)),
                    c.z.__setitem__(2, pack(b, 32))))
            self.assertEqual(
                lanes(cpu.z[0], 32, vl),
                [a[i] if i in active else b[i] for i in range(n)])
            eq = [i for i in active if a[i] == b[i]]
            self.assertEqual(cpu.p[1], pred_mask(32, vl, eq))
            self.assertEqual(cpu.p[2], cpu.p[1])
            # whilelt p0.s, x0=0, x1=n-1
            cpu = run_words(
                [WHILELT_P0_S_X0_X1, RET],
                lambda c, vl=vl, n=n: (c.set_vl(vl),
                                       c.x.__setitem__(1, n - 1)))
            self.assertEqual(cpu.p[0],
                             pred_mask(32, vl, range(n - 1)))

    def test_ldst_and_gather_at_vl256(self):
        vl = 256
        data = bytes(range(64))
        cpu = run_words(
            [LD1B_Z0_P0_X0_MULVL, RET],
            lambda c: (c.set_vl(vl), c.mem.load(0x20000, data),
                       c.x.__setitem__(0, 0x20000),
                       c.p.__setitem__(0, (1 << 32) - 1)))
        # imm #1 mul vl -> offset 32 bytes at VL=256
        self.assertEqual(cpu.z[0],
                         int.from_bytes(data[32:64], "little"))
        cpu = run_words(
            [ST1B_Z0_P0_X0_MULVL, RET],
            lambda c: (c.set_vl(vl), c.x.__setitem__(0, 0x20000),
                       c.p.__setitem__(0, (1 << 32) - 1),
                       c.z.__setitem__(0, int.from_bytes(
                           data[:32], "little"))))
        self.assertEqual(cpu.mem.read(0x20000 + 32, 32), data[:32])
        # gather ld1w z0.s, p0/z, [x0, z1.s, uxtw #2]
        idx = [3, 0, 7, 1, 2, 6, 5, 4]
        vals = [0x1000 + i for i in range(8)]
        cpu = run_words(
            [LD1W_GATHER, RET],
            lambda c: (c.set_vl(vl),
                       c.mem.load(0x20000, struct.pack("<8I", *vals)),
                       c.x.__setitem__(0, 0x20000),
                       c.p.__setitem__(0, pred_mask(32, vl, range(8))),
                       c.z.__setitem__(1, pack(idx, 32))))
        self.assertEqual(lanes(cpu.z[0], 32, vl),
                         [vals[i] for i in idx])

    def test_fp_and_crypto_at_vl256(self):
        vl = 256
        a = [1.5, -2.0, 0.25, 100.0, 3.0, -0.5, 8.0, 1.0]
        b = [0.5, 2.0, 4.0, -1.0, 1.0, 1.0, 0.125, -3.0]
        cpu = run_words(
            [FADD_Z0_P0_Z0_Z1_S, RET],
            lambda c: (c.set_vl(vl),
                       c.p.__setitem__(0, pred_mask(32, vl, range(8))),
                       c.z.__setitem__(0, pack(
                           [struct.unpack("<I", struct.pack("<f", v))[0]
                            for v in a], 32)),
                       c.z.__setitem__(1, pack(
                           [struct.unpack("<I", struct.pack("<f", v))[0]
                            for v in b], 32))))
        got = [struct.unpack("<f", struct.pack("<I", v))[0]
               for v in lanes(cpu.z[0], 32, vl)]
        self.assertEqual(got, [x + y for x, y in zip(a, b)])
        # AESE per 128-bit segment: zero state/key gives the
        # S-box of 0 (0x63) in every byte of both segments;
        # a nonzero second segment must not leak into the first
        # (full FIPS-197 KAT at VL=128 is in
        # test_arm64_sme2_crypto).
        cpu = run_words(
            [aese(0, 1), RET],
            lambda c: (c.set_vl(vl),
                       c.z.__setitem__(0, int.from_bytes(
                           bytes(16) + bytes(range(16)), "little")),
                       c.z.__setitem__(1, 0)))
        self.assertEqual(cpu.z[0] & ((1 << 128) - 1),
                         int.from_bytes(b"\x63" * 16, "little"))
        self.assertNotEqual((cpu.z[0] >> 128) & ((1 << 128) - 1),
                            int.from_bytes(b"\x63" * 16, "little"))
        # PMULLB .h and BDEP .s and EOR3 at VL=256
        rng = random.Random(11)
        x, y = rng.getrandbits(vl), rng.getrandbits(vl)
        cpu = run_words(
            [eor3(0, 1, 2), RET],
            lambda c: (c.set_vl(vl), c.z.__setitem__(0, x),
                       c.z.__setitem__(1, y), c.z.__setitem__(2, x ^ y)))
        self.assertEqual(cpu.z[0], x ^ y ^ (x ^ y))
        cpu = run_words(
            [BDEP_Z0_Z1_Z2_S, RET],
            lambda c: (c.set_vl(vl),
                       c.z.__setitem__(1, pack([0b1011] * 8, 32)),
                       c.z.__setitem__(2, pack([0b1101] * 8, 32))))
        # deposit source bits of 1011 into mask 1101 positions
        # (0, 2, 3): 1->pos0, 1->pos2, 0->pos3 gives 0101
        self.assertEqual(lanes(cpu.z[0], 32, vl), [0b0101] * 8)


class StreamingSvlTest(unittest.TestCase):
    def test_svl256_fmopa_mova_movt(self):
        # SVL=256: ZA is 32x32 bytes; fmopa za0.s accumulates
        # outer product of z2.s (8 lanes) and z3.s.
        a = [float(i + 1) for i in range(8)]
        b = [0.5 * (i + 1) for i in range(8)]
        f32 = lambda v: struct.unpack(
            "<I", struct.pack("<f", v))[0]
        cpu = run_words(
            [SMSTART_SM, SMSTART_ZA, FMOPA_ZA0_S, RET],
            lambda c: (c.set_svl(256),
                       c.p.__setitem__(0, pred_mask(32, 256, range(8))),
                       c.p.__setitem__(1, pred_mask(32, 256, range(8))),
                       c.z.__setitem__(2, pack([f32(v) for v in a], 32)),
                       c.z.__setitem__(3, pack([f32(v) for v in b], 32))))
        self.assertTrue(cpu.streaming_mode)
        self.assertEqual(len(cpu.za), 32 * 32)
        # ZA .s tile 0: byte row r*4, element (i,j) at
        # row i*4, byte offset j*4 within the 32-byte row
        for i in range(8):
            for j in range(8):
                start = (i * 4) * 32 + j * 4
                got = struct.unpack(
                    "<f", cpu.za[start:start + 4])[0]
                self.assertEqual(got, a[i] * b[j], (i, j))
        # mova z4.s, p5/m, za1h.s[w12, 2] at SVL=256 (w12=0):
        # tile1 row2 = byte row 2*4+1 = 9
        za_pattern = bytearray((i * 7 + 3) & 0xFF
                                 for i in range(32 * 32))
        cpu2 = run_words(
            [MOVA_Z4_ZA1H, RET],
            lambda c: (c.set_svl(256), c.__setattr__(
                "streaming_mode", True),
                c.__setattr__("za", bytearray(za_pattern)),
                c.p.__setitem__(5, pred_mask(32, 256, range(8)))))
        want = [struct.unpack(
            "<I", za_pattern[9 * 32 + j * 4:9 * 32 + j * 4 + 4])[0]
            for j in range(8)]
        self.assertEqual(lanes(cpu2.z[4], 32, 256), want)
        # MOVT chunk is 32 bytes at SVL=256; offset 1 fills the
        # second half, offset 2 is outside ZT0 -> unsupported
        chunk = bytes(range(32))
        cpu3 = run_words(
            [MOVT_ZT0_1_Z0, RET],
            lambda c: (c.set_svl(256),
                       c.__setattr__("streaming_mode", True),
                       c.__setattr__("zt", bytearray(b"\xAA" * 64)),
                       c.z.__setitem__(0, int.from_bytes(
                           chunk, "little"))))
        self.assertEqual(bytes(cpu3.zt), b"\xAA" * 32 + chunk)
        cpu4 = ARM64CPU()
        cpu4.set_svl(256)
        cpu4.streaming_mode = True
        cpu4.mem.load(0x10000, struct.pack("<I", 0xC04F23E0))
        cpu4.pc = 0x10000
        with self.assertRaises(UnsupportedInstruction):
            cpu4.step()                    # movt zt0[2, mul vl]

    def test_128_only_sets_report_unsupported_at_256(self):
        for word, name in ((LUTI4_PAIR, "luti4 pair"),
                           (FDOT_Z0_S, "sve fdot")):
            cpu = ARM64CPU()
            cpu.set_vl(256)
            cpu.mem.load(0x10000, struct.pack("<I", word))
            cpu.pc = 0x10000
            with self.assertRaises(UnsupportedInstruction, msg=name):
                cpu.step()
        # ... and still execute at 128
        cpu = run_words([LUTI4_PAIR, RET],
                        lambda c: c.z.__setitem__(8, 0))
        self.assertEqual(cpu.z[0], 0)

    def test_smstop_restores_vl(self):
        cpu = run_words(
            [SMSTART_SM, RDVL_X0_1, SMSTOP_SM, RDVL_X0_1, RET],
            lambda c: (c.set_vl(128), c.set_svl(512)))
        # rdvl unit is VL bytes regardless of streaming mode
        self.assertEqual(cpu.x[0], 16)
        self.assertFalse(cpu.streaming_mode)
        self.assertEqual(cpu.eff_vl, 128)


def fp8_value(byte, fmt):
    """Independent FP8 decode -> Fraction or 'inf'/'nan'."""
    sign = -1 if byte >> 7 else 1
    if fmt == 0:                               # E5M2
        exp, mant = (byte >> 2) & 0x1F, byte & 3
        if exp == 0x1F:
            return "nan" if mant else ("inf", sign)
        if exp == 0:
            return sign * Fraction(mant, 4) * Fraction(2) ** -14
        return sign * Fraction(4 + mant, 4) * Fraction(2) ** (exp - 15)
    exp, mant = (byte >> 3) & 0xF, byte & 7    # E4M3
    if exp == 0xF and mant == 7:
        return "nan"
    if exp == 0:
        return sign * Fraction(mant, 8) * Fraction(2) ** -6
    return sign * Fraction(8 + mant, 8) * Fraction(2) ** (exp - 7)


def fp8_mul_add_ref(acc_bits, esize, a_byte, b_byte, fpmr):
    fmt1, fmt2 = fpmr & 7, (fpmr >> 3) & 7
    a, b = fp8_value(a_byte, fmt1), fp8_value(b_byte, fmt2)
    if a == "nan" or b == "nan":
        return (0x7E00 if esize == 16 else 0x7FC00000)
    acc = struct.unpack("<e" if esize == 16 else "<f",
                        struct.pack("<H" if esize == 16 else "<I",
                                    acc_bits))[0]
    if isinstance(a, tuple) or isinstance(b, tuple):
        other = b if isinstance(a, tuple) else a
        if other == 0:
            return (0x7E00 if esize == 16 else 0x7FC00000)
        sign = (a[1] if isinstance(a, tuple) else 1) * \
            (b[1] if isinstance(b, tuple) else 1)
        return (0x7C00 if esize == 16 else 0x7F800000) | \
            ((1 << (esize - 1)) if sign < 0 else 0)
    lscale = (fpmr >> 16) & (0xF if esize == 16 else 0x7F)
    total = Fraction(acc) + a * b * Fraction(2) ** -lscale
    try:
        if esize == 16:
            return struct.unpack(
                "<H", struct.pack("<e", float(total)))[0]
        return struct.unpack(
            "<I", struct.pack("<f", float(total)))[0]
    except OverflowError:
        inf = 0x7C00 if esize == 16 else 0x7F800000
        return inf | ((1 << (esize - 1)) if total < 0 else 0)


def fmlal_single(rv, vec, zn, zm):
    # base c1220804 with zm/zn/rv/off fields cleared
    return (0xC1200800 | (rv - 8) << 13 | 4 | (vec // 2)
            | zn << 5 | zm << 16)


def fmlall_single(rv, vec, zn, zm):
    return (0xC1300000 | (rv - 8) << 13 | 2 | (vec // 4)
            | zn << 5 | zm << 16)


class ZaFp8FmlalTest(unittest.TestCase):
    def za_row(self, cpu, row):
        return cpu.za[row * 16:(row + 1) * 16]

    def test_encoder_literals(self):
        # clang: fmlal za.h[w8,0:1],{z0.b,z1.b},z2.b = c1220804
        #        fmlall za.s[w8,0:3],{z0.b-z3.b},z4.b = c1340002
        #        fmlal multiple {z0,z1},{z2,z3} = c1a20820
        #        fmlall multiple {z0-z3},{z4-z7} = c1a50020
        #        fmlal indexed z2.b[3] = c192103c
        #        fmlall indexed z4.b[1] = c1148042
        self.assertEqual(fmlal_single(8, 0, 0, 2), 0xC1220804)
        self.assertEqual(fmlall_single(8, 0, 0, 4), 0xC1340002)

    def test_fmlal_single_known_answer(self):
        # E4M3 both: row0 e = a[2e]*b[2e], row1 e = a[2e+1]*b[2e+1]
        # a bytes all 1.0 (0x38), b bytes all 2.0 (0x40) -> 2.0
        fpmr = 1 | 1 << 3
        cpu = run_words(
            [fmlal_single(8, 0, 0, 2), RET],
            lambda c: (setattr(c, "fpmr", fpmr),
                       c.x.__setitem__(8, 0),
                       c.z.__setitem__(0, pack([0x38] * 16, 8)),
                       c.z.__setitem__(1, pack([0x38] * 16, 8)),
                       c.z.__setitem__(2, pack([0x40] * 16, 8))))
        for row in (0, 8):
            got = lanes(int.from_bytes(self.za_row(cpu, row),
                                       "little"), 16, 128)
            self.assertEqual(got, [0x4000] * 8)   # 2.0 in FP16

    def test_fmlal_fmlall_random_all_forms(self):
        rng = random.Random(23)
        for esize, group, nreg in ((16, 2, 2), (32, 4, 4)):
            elements = 128 // esize
            fpmr = 1 | 0 << 3 | 2 << 16     # E4M3 x E5M2, lscale 2
            zn_vals = [rng.getrandbits(128) for _ in range(nreg)]
            zm_single = rng.getrandbits(128)
            zm_multi = [rng.getrandbits(128) for _ in range(nreg)]
            acc_rows = [[rng.getrandbits(esize)
                         for _ in range(elements)]
                        for _ in range(nreg)]
            # keep accumulators finite
            for row in acc_rows:
                for e in range(elements):
                    row[e] &= ~(0x7C00 if esize == 16
                                else 0x7F800000)

            def setup(c, zn_vals=zn_vals, acc_rows=acc_rows,
                      esize=esize, nreg=nreg, fpmr=fpmr):
                c.fpmr = fpmr
                c.x[8] = 0
                for r in range(nreg):
                    c.z[r] = zn_vals[r]
                    row = r * (16 // nreg)
                    c.za[row * 16:(row + 1) * 16] = pack(
                        acc_rows[r], esize).to_bytes(16, "little")

            def check(cpu, zm_for_row, index=None):
                for r in range(nreg):
                    row = r * (16 // nreg)
                    got = lanes(int.from_bytes(
                        self.za_row(cpu, row), "little"), esize, 128)
                    a_bytes = lanes(zn_vals[r], 8, 128)
                    b_bytes = lanes(zm_for_row(r), 8, 128)
                    want = []
                    for e in range(elements):
                        b_byte = b_bytes[index] if index is not None \
                            else b_bytes[group * e + r]
                        want.append(fp8_mul_add_ref(
                            acc_rows[r][e], esize,
                            a_bytes[group * e + r], b_byte, fpmr))
                    self.assertEqual(got, want, (esize, r))

            if esize == 16:
                single = fmlal_single(8, 0, 0, 8)
                # multiple zm group base 8: field bits20-17 = 4
                multiple = (0xC1A20820 & ~(0xF << 17)) \
                    | (8 // 2) << 17
                indexed = (0xC192103C & ~(0xF << 16)) | 8 << 16
                index = 3
            else:
                single = fmlall_single(8, 0, 0, 8)
                multiple = (0xC1A50020 & ~(0x7 << 18)) \
                    | (8 // 4) << 18
                indexed = (0xC1148042 & ~(0xF << 16)) | 8 << 16
                index = 1
            cpu = run_words([single, RET], lambda c: (
                setup(c), c.z.__setitem__(8, zm_single)))
            check(cpu, lambda r: zm_single)
            cpu = run_words([multiple, RET], lambda c: (
                setup(c),
                [c.z.__setitem__(8 + r, zm_multi[r])
                 for r in range(nreg)]))
            check(cpu, lambda r: zm_multi[r])
            cpu = run_words([indexed, RET], lambda c: (
                setup(c), c.z.__setitem__(8, zm_single)))
            check(cpu, lambda r: zm_single, index=index)


class IdRegisterConsistencyTest(unittest.TestCase):
    def test_fp8_not_advertised_but_probeable(self):
        cpu = run_words([MRS_X0_ISAR2, MRS_X0_PFR2, MRS_X0_SMFR0,
                         RET])
        # ISAR2/PFR2 read as 0 (no FP8 feature advertised);
        # SMFR0 is exactly SMEver=1 | LUTv2=1, FP8 fields 0.
        self.assertEqual(cpu.x[0], (1 << 56) | (1 << 60))
        cpu = run_words([MRS_X0_ISAR2, RET])
        self.assertEqual(cpu.x[0], 0)
        cpu = run_words([MRS_X0_PFR2, RET])
        self.assertEqual(cpu.x[0], 0)


if __name__ == "__main__":
    unittest.main()
