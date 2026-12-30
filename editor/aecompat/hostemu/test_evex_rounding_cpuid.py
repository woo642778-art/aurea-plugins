"""EVEX directed embedded rounding {rd/ru/rz-sae}, CPUID
advertised-vs-implemented consistency, and XSAVE/XRSTOR.

Encodings were generated with clang's integrated assembler
(x86_64 target) and are hard-coded below.  Expected results come
from an independent reference: exact Fraction arithmetic plus a
binary search over the format's bit patterns (monotonic for
positive values), which shares no code with the interpreter's
rounding core.  Run: python3 -m unittest test_evex_rounding_cpuid
"""
import math
import os
import random
import struct
import sys
import unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, UnsupportedOpcode

# clang-assembled encodings (dest zmm0/xmm0, src1 zmm1/xmm1,
# src2 zmm2/xmm2 unless noted)
ENC = {
    "vaddps_ru": [98, 241, 116, 88, 88, 194],
    "vaddps_rd": [98, 241, 116, 56, 88, 194],
    "vaddpd_rz": [98, 241, 245, 120, 88, 194],
    "vaddss_ru": [98, 241, 118, 88, 88, 194],
    "vsqrtps_rd": [98, 241, 124, 56, 81, 193],
    "vsqrtpd_ru": [98, 241, 253, 88, 81, 193],
    "vfmadd213ps_ru": [98, 242, 117, 88, 168, 194],
    "vfmadd213pd_rd": [98, 242, 245, 56, 168, 194],
    "vaddph_rd": [98, 245, 116, 56, 88, 194],
    "vaddsh_ru": [98, 245, 118, 88, 88, 194],
    "vsqrtph_ru": [98, 245, 124, 88, 81, 193],
    "vfmadd213ph_rz": [98, 246, 117, 120, 168, 194],
    "vcvtps2dq_rd": [98, 241, 125, 56, 91, 193],
    "vcvtdq2ps_ru": [98, 241, 124, 88, 91, 193],
    "vcvtpd2ps_rz": [98, 241, 253, 120, 90, 193],
    "vcvtpd2dq_ru": [98, 241, 255, 88, 230, 193],
    "vcvtsd2ss_rd": [98, 241, 247, 56, 90, 194],
    "vcvtss2si_ru": [98, 241, 126, 88, 45, 193],
    "vscalefps_rd": [98, 242, 117, 56, 44, 194],
    "vscalefph_ru": [98, 246, 117, 88, 44, 194],
    "vcvtss2sh_rd": [98, 245, 116, 56, 29, 194],
    "vcvtsd2sh_ru": [98, 245, 247, 88, 90, 194],
    "vcvtps2phx_rd": [98, 245, 125, 56, 29, 193],
    "vcvtpd2ph_ru": [98, 245, 253, 88, 90, 193],
    "vcvtdq2ph_rd": [98, 245, 124, 56, 91, 193],
    "vcvtph2dq_ru": [98, 245, 125, 88, 91, 193],
    "vcvtudq2ph_rd": [98, 245, 127, 56, 122, 193],
    "vcvtph2udq_ru": [98, 245, 124, 88, 121, 193],
    "vcvtsh2si_rd": [98, 245, 126, 56, 45, 193],
    "vcvtsh2usi_ru": [98, 245, 126, 88, 121, 193],
    "vfmaddcph_rd": [98, 246, 118, 56, 86, 194],
    "xsave_rax": [15, 174, 32],
    "xrstor_rax": [15, 174, 40],
    "xsaveopt_rax": [15, 174, 48],
}
RET = [0xC3]
FORMATS = {"h": (5, 10), "f": (8, 23), "d": (11, 52)}


def bits_value(bits, fmt):
    """Exact Fraction value of a finite bit pattern, else None."""
    exp_bits, frac_bits = FORMATS[fmt]
    sign = bits >> (exp_bits + frac_bits)
    exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
    frac = bits & ((1 << frac_bits) - 1)
    bias = (1 << (exp_bits - 1)) - 1
    if exp == (1 << exp_bits) - 1:
        return None                      # inf/nan
    if exp == 0:
        mant, e = frac, 1 - bias - frac_bits
    else:
        mant, e = (1 << frac_bits) | frac, exp - bias - frac_bits
    v = Fraction(mant) * Fraction(2) ** e
    return -v if sign else v


def ref_round(exact, fmt, mode, neg_zero=False):
    """Independent reference rounding by binary search over the
    positive bit patterns (value monotonic in bits)."""
    exp_bits, frac_bits = FORMATS[fmt]
    sign_bit = 1 << (exp_bits + frac_bits)
    inf_bits = ((1 << exp_bits) - 1) << frac_bits
    if exact == 0:
        return sign_bit if neg_zero else 0
    sign = 0
    if exact < 0:
        sign, exact = sign_bit, -exact
    # largest finite pattern whose value <= exact (search includes
    # inf pattern as sentinel above max finite)
    lo, hi = 0, inf_bits                 # value(lo) <= exact < inf
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if bits_value(mid, fmt) <= exact:
            lo = mid
        else:
            hi = mid
    floor_bits = lo
    if bits_value(floor_bits, fmt) == exact:
        return sign | floor_bits
    ceil_bits = floor_bits + 1           # may be inf pattern
    # magnitude direction: RD/RU flip with sign
    if mode == 3 or (mode == 1 and not sign) or \
            (mode == 2 and sign):
        return sign | floor_bits         # toward zero magnitude
    if mode in (1, 2):
        return sign | ceil_bits          # away from zero magnitude
    # RNE: nearer, ties to even; overflow threshold is halfway
    # between max finite and the (virtual) next value 2^(emax+1)
    if ceil_bits == inf_bits:
        emax = (1 << (exp_bits - 1)) - 1
        threshold = (bits_value(floor_bits, fmt)
                     + Fraction(2) ** (emax + 1)) / 2
        return sign | (inf_bits if exact >= threshold
                       else floor_bits)
    mid = (bits_value(floor_bits, fmt)
           + bits_value(ceil_bits, fmt)) / 2
    if exact < mid or (exact == mid and floor_bits % 2 == 0):
        return sign | floor_bits
    return sign | ceil_bits


def run(code, setup=None):
    cpu = X86Min()
    cpu.load(bytes(code))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def set_zmm(cpu, i, raw):
    cpu.zmm[i] = int.from_bytes(raw.ljust(64, b"\0")[:64], "little")


def get_lanes(cpu, i, lane_bits, count):
    v = cpu.zmm[i]
    mask = (1 << lane_bits) - 1
    return [(v >> (j * lane_bits)) & mask for j in range(count)]


def f32_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f64_bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def h_bits(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


class TestRoundingCoreReference(unittest.TestCase):
    """The exact rounding core vs the independent reference:
    halfway points, subnormal quantum, overflow threshold,
    signs, and randomized exact values in all three formats."""

    def check(self, exact, fmt, neg_zero=False):
        exp_bits, frac_bits = FORMATS[fmt]
        for mode in range(4):
            got = X86Min._round_fraction_to_bits(
                exact, exp_bits, frac_bits, mode, neg_zero)
            want = ref_round(exact, fmt, mode, neg_zero)
            self.assertEqual(
                got, want,
                f"{fmt} mode={mode} exact={exact}")

    def test_boundaries(self):
        for fmt, (eb, fb) in FORMATS.items():
            bias = (1 << (eb - 1)) - 1
            quantum = Fraction(2) ** (1 - bias - fb)   # min subnormal
            max_finite = bits_value(((1 << eb) - 1 << fb) - 1, fmt)
            ulp_top = Fraction(2) ** (bias - fb)
            cases = [
                Fraction(0), quantum / 2, quantum * 3 / 2,
                -quantum / 2, -quantum * 3 / 2,
                Fraction(1) + Fraction(2) ** (-fb - 1),   # halfway
                Fraction(1) + 3 * Fraction(2) ** (-fb - 1),
                -(Fraction(1) + Fraction(2) ** (-fb - 1)),
                max_finite, max_finite + ulp_top / 2,
                max_finite + ulp_top * 3 / 4,
                -max_finite - ulp_top / 2,
                Fraction(2) ** (bias + 1),                # way over
                -Fraction(2) ** (bias + 1),
                Fraction(1, 3), -Fraction(1, 3),
                Fraction(2) ** (1 - bias) / 3,            # subnormal
            ]
            for exact in cases:
                self.check(exact, fmt)
        self.check(Fraction(0), "f", neg_zero=True)

    def test_random_exact(self):
        rng = random.Random(20261229)
        for fmt in FORMATS:
            for _ in range(300):
                mant = rng.getrandbits(rng.randint(1, 70))
                exp = rng.randint(-160, 140)
                exact = Fraction(mant) * Fraction(2) ** exp
                if rng.random() < 0.5:
                    exact = -exact
                self.check(exact, fmt)


class TestDirectedInstructions(unittest.TestCase):
    """Instruction-level directed rounding: each result lane is
    compared against the exact Fraction operation rounded by the
    independent reference."""

    def packed(self, name, fmt, a_vals, b_vals, exact_fn, mode,
               lane_bits=None):
        lane_bits = lane_bits or {"h": 16, "f": 32, "d": 64}[fmt]
        pack = {"h": lambda v: struct.pack("<e", v),
                "f": lambda v: struct.pack("<f", v),
                "d": lambda v: struct.pack("<d", v)}[fmt]
        n = 512 // lane_bits
        a = (a_vals * n)[:n]
        b = (b_vals * n)[:n]

        def setup(cpu):
            set_zmm(cpu, 1, b"".join(pack(v) for v in a))
            set_zmm(cpu, 2, b"".join(pack(v) for v in b))
        cpu = run(ENC[name] + RET, setup)
        got = get_lanes(cpu, 0, lane_bits, n)
        unpack = {16: "<H", 32: "<I", 64: "<Q"}[lane_bits]
        for i, (x, y) in enumerate(zip(a, b)):
            # exact operands are the stored (format-rounded) ones
            xs = bits_value(struct.unpack(unpack, pack(x))[0], fmt)
            ys = bits_value(struct.unpack(unpack, pack(y))[0], fmt)
            exact, neg_zero = exact_fn(xs, ys)
            if exact == 0 and xs == 0 and ys == 0:
                x_neg = struct.unpack(unpack, pack(x))[0] >> \
                    (lane_bits - 1)
                y_neg = struct.unpack(unpack, pack(y))[0] >> \
                    (lane_bits - 1)
                neg_zero = bool(x_neg and y_neg) or \
                    (mode == 1 and bool(x_neg) != bool(y_neg))
            want = ref_round(exact, fmt, mode, neg_zero)
            self.assertEqual(got[i], want,
                             f"{name} lane {i}: {x!r} {y!r}")

    def test_vaddps_ru_rd(self):
        vals_a = [1.0, 1.0, -1.0, 3.4028235e38, 1e-45, 0.0, -0.0,
                  1.5]
        vals_b = [2.0 ** -24, 2.0 ** -25, -(2.0 ** -24),
                  3.4028235e38, 1e-45, -0.0, 0.0, 2.0 ** -24]
        for name, mode in (("vaddps_ru", 2), ("vaddps_rd", 1)):
            self.packed(name, "f", vals_a, vals_b,
                        lambda x, y: (x + y,
                                      False), mode)

    def test_vaddpd_rz(self):
        self.packed("vaddpd_rz", "d",
                    [1.0, -1.0, 1.7976931348623157e308, 5e-324],
                    [2.0 ** -53, -(2.0 ** -53),
                     1.7976931348623157e308, 5e-324],
                    lambda x, y: (x + y, False),
                    3)

    def test_scalar_vaddss_ru_preserves_upper(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<f", 1.0)
                    + b"\xAA" * 60)
            set_zmm(cpu, 2, struct.pack("<f", 2.0 ** -24))
        cpu = run(ENC["vaddss_ru"] + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 32, 1)[0],
                         f32_bits(1.0 + 2.0 ** -23))   # RU steps up
        # bits 127:32 from src1, above 128 zeroed
        self.assertEqual((cpu.zmm[0] >> 32) & 0xFFFFFFFF,
                         0xAAAAAAAA)
        self.assertEqual(cpu.zmm[0] >> 128, 0)

    def test_sqrt_directed(self):
        for name, fmt, mode in (("vsqrtps_rd", "f", 1),
                                ("vsqrtpd_ru", "d", 2),
                                ("vsqrtph_ru", "h", 2)):
            vals = [2.0, 3.0, 0.5, 1e-30 if fmt != "h" else 1e-4,
                    4.0, 0.25, 12345.0 if fmt != "h" else 100.0,
                    1.0]
            lane_bits = {"h": 16, "f": 32, "d": 64}[fmt]
            pack = {"h": lambda v: struct.pack("<e", v),
                    "f": lambda v: struct.pack("<f", v),
                    "d": lambda v: struct.pack("<d", v)}[fmt]
            n = 512 // lane_bits
            src = (vals * n)[:n]

            def setup(cpu, src=src, pack=pack):
                set_zmm(cpu, 1, b"".join(pack(v) for v in src))
            cpu = run(ENC[name] + RET, setup)
            got = get_lanes(cpu, 0, lane_bits, n)
            for i, y in enumerate(src):
                # bracket check against exact square
                r = bits_value(got[i], fmt)
                self.assertIsNotNone(r)
                if mode == 1:
                    self.assertLessEqual(r * r, Fraction(y))
                    nxt = bits_value(got[i] + 1, fmt)
                    if nxt is not None:
                        self.assertGreater(nxt * nxt, Fraction(y))
                else:
                    self.assertGreaterEqual(r * r, Fraction(y))
                    if got[i] > 0:
                        prv = bits_value(got[i] - 1, fmt)
                        self.assertLess(prv * prv, Fraction(y))

    def test_fma_directed(self):
        # 213 form: dest = src1 * dest + src2; dest preset = c
        for name, fmt, mode in (("vfmadd213ps_ru", "f", 2),
                                ("vfmadd213pd_rd", "d", 1),
                                ("vfmadd213ph_rz", "h", 3)):
            lane_bits = {"h": 16, "f": 32, "d": 64}[fmt]
            pack = {"h": lambda v: struct.pack("<e", v),
                    "f": lambda v: struct.pack("<f", v),
                    "d": lambda v: struct.pack("<d", v)}[fmt]
            n = 512 // lane_bits
            a = ([1.0000001 if fmt == "f" else 1.5, -2.5, 0.1,
                  100.0] * n)[:n]
            c = ([0.5, 1.25, -0.03, -9999.0] * n)[:n]
            b = ([1.0000002 if fmt == "f" else 2.25, 4.0, 0.7,
                  100.0] * n)[:n]

            def setup(cpu, a=a, b=b, c=c, pack=pack):
                set_zmm(cpu, 0, b"".join(pack(v) for v in c))
                set_zmm(cpu, 1, b"".join(pack(v) for v in a))
                set_zmm(cpu, 2, b"".join(pack(v) for v in b))
            cpu = run(ENC[name] + RET, setup)
            got = get_lanes(cpu, 0, lane_bits, n)
            for i in range(n):
                # operands as stored (rounded to the format)
                av = bits_value(
                    struct.unpack(
                        "<" + {16: "H", 32: "I", 64: "Q"}[lane_bits],
                        pack(a[i]))[0], fmt)
                bv = bits_value(
                    struct.unpack(
                        "<" + {16: "H", 32: "I", 64: "Q"}[lane_bits],
                        pack(b[i]))[0], fmt)
                cv = bits_value(
                    struct.unpack(
                        "<" + {16: "H", 32: "I", 64: "Q"}[lane_bits],
                        pack(c[i]))[0], fmt)
                want = ref_round(av * cv + bv, fmt, mode)
                self.assertEqual(got[i], want, f"{name} lane {i}")

    def test_fp16_arith_scalar_and_packed(self):
        self.packed("vaddph_rd", "h",
                    [1.0, -1.0, 65504.0, 6e-8, 0.0, -0.0],
                    [2.0 ** -11, -(2.0 ** -11), 65504.0, 6e-8,
                     -0.0, 0.0],
                    lambda x, y: (x + y, False),
                    1)

        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<e", 1.0))
            set_zmm(cpu, 2, struct.pack("<e", 2.0 ** -12))
        cpu = run(ENC["vaddsh_ru"] + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 16, 1)[0],
                         h_bits(1.0) + 1)        # RU steps up

    def test_converts_directed(self):
        # vcvtps2dq {rd}: floor
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<16f", *([1.9, -1.1, 2.5, -2.5] * 4)))
        cpu = run(ENC["vcvtps2dq_rd"] + RET, setup)
        got = [v - 2 ** 32 if v >= 2 ** 31 else v
               for v in get_lanes(cpu, 0, 32, 16)]
        self.assertEqual(got, [1, -2, 2, -3] * 4)
        # vcvtdq2ps {ru}: 2^24+1 rounds up
        def setup2(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<16i", *([2 ** 24 + 1, -(2 ** 24 + 1), 3, -3] * 4)))
        cpu = run(ENC["vcvtdq2ps_ru"] + RET, setup2)
        got = get_lanes(cpu, 0, 32, 16)
        self.assertEqual(got[0], f32_bits(float(2 ** 24 + 2)))
        self.assertEqual(got[1], f32_bits(float(-(2 ** 24))))
        # vcvtpd2ps {rz} / vcvtpd2dq {ru}
        def setup3(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<8d", *([1.0 + 2.0 ** -25, -1.9, 1e300, 2.5] * 2)))
        cpu = run(ENC["vcvtpd2ps_rz"] + RET, setup3)
        self.assertEqual(get_lanes(cpu, 0, 32, 8)[0], f32_bits(1.0))
        cpu = run(ENC["vcvtpd2dq_ru"] + RET, setup3)
        got = [v - 2 ** 32 if v >= 2 ** 31 else v
               for v in get_lanes(cpu, 0, 32, 8)]
        self.assertEqual(got[1], -1)             # ceil(-1.9)
        self.assertEqual(got[2], -2 ** 31)       # indefinite
        self.assertEqual(got[3], 3)              # ceil(2.5)
        # vcvtsd2ss {rd} scalar
        def setup4(cpu):
            set_zmm(cpu, 1, b"\xBB" * 64)
            set_zmm(cpu, 2, struct.pack("<d", 1.0 + 2.0 ** -25))
        cpu = run(ENC["vcvtsd2ss_rd"] + RET, setup4)
        self.assertEqual(get_lanes(cpu, 0, 32, 1)[0], f32_bits(1.0))
        # vcvtss2si {ru}
        def setup5(cpu):
            set_zmm(cpu, 1, struct.pack("<f", -1.1))
        cpu = run(ENC["vcvtss2si_ru"] + RET, setup5)
        self.assertEqual(cpu.reg["rax"] & 0xFFFFFFFF,
                         (-1) & 0xFFFFFFFF)

    def test_fp16_converts_directed(self):
        def setup(cpu):
            set_zmm(cpu, 1, b"\xCC" * 64)
            set_zmm(cpu, 2, struct.pack("<f", 1.0 + 2.0 ** -12))
        cpu = run(ENC["vcvtss2sh_rd"] + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 16, 1)[0], h_bits(1.0))

        def setup2(cpu):
            set_zmm(cpu, 1, b"\xCC" * 64)
            set_zmm(cpu, 2, struct.pack("<d", 1.0 + 2.0 ** -12))
        cpu = run(ENC["vcvtsd2sh_ru"] + RET, setup2)
        self.assertEqual(get_lanes(cpu, 0, 16, 1)[0], h_bits(1.0) + 1)

        def setup3(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<16f", *([1.0 + 2.0 ** -12, -1.0] * 8)))
        cpu = run(ENC["vcvtps2phx_rd"] + RET, setup3)
        self.assertEqual(get_lanes(cpu, 0, 16, 16)[0], h_bits(1.0))

        def setup4(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<8d", *([1.0 + 2.0 ** -12, -1.0] * 4)))
        cpu = run(ENC["vcvtpd2ph_ru"] + RET, setup4)
        self.assertEqual(get_lanes(cpu, 0, 16, 8)[0], h_bits(1.0) + 1)

        def setup5(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<16i", *([2049, -2049] * 8)))
        cpu = run(ENC["vcvtdq2ph_rd"] + RET, setup5)
        # 2049 in binary16: spacing 2 at that magnitude; RD -> 2048
        self.assertEqual(get_lanes(cpu, 0, 16, 16)[0], h_bits(2048.0))
        cpu = run(ENC["vcvtudq2ph_rd"] + RET, setup5)
        self.assertEqual(get_lanes(cpu, 0, 16, 16)[0], h_bits(2048.0))

        def setup6(cpu):
            set_zmm(cpu, 1, struct.pack(
                "<16e", *([1.9, -1.1, -0.1, 0.1] * 4)))
        cpu = run(ENC["vcvtph2dq_ru"] + RET, setup6)
        got = [v - 2 ** 32 if v >= 2 ** 31 else v
               for v in get_lanes(cpu, 0, 32, 16)]
        self.assertEqual(got[:4], [2, -1, 0, 1])
        cpu = run(ENC["vcvtph2udq_ru"] + RET, setup6)
        # ceil(-1.1) = -1 is out of unsigned range (indefinite);
        # ceil(-0.1) = 0 is in range
        self.assertEqual(get_lanes(cpu, 0, 32, 16)[:4],
                         [2, 0x80000000, 0, 1])

        def setup7(cpu):
            set_zmm(cpu, 1, struct.pack("<e", -1.1))
        cpu = run(ENC["vcvtsh2si_rd"] + RET, setup7)
        self.assertEqual(cpu.reg["rax"] & 0xFFFFFFFF,
                         (-2) & 0xFFFFFFFF)
        cpu = run(ENC["vcvtsh2usi_ru"] + RET, setup7)
        self.assertEqual(cpu.reg["rax"] & 0xFFFFFFFF,
                         0x80000000)              # indefinite

    def test_scalef_and_complex_directed(self):
        def setup(cpu):
            set_zmm(cpu, 1, struct.pack("<16f", *([1.5] * 16)))
            set_zmm(cpu, 2, struct.pack("<16f", *([200.0] * 16)))
        cpu = run(ENC["vscalefps_rd"] + RET, setup)
        # overflow toward -inf for positive: largest finite
        self.assertEqual(get_lanes(cpu, 0, 32, 16)[0], 0x7F7FFFFF)

        def setup2(cpu):
            set_zmm(cpu, 1, struct.pack("<32e", *([1.5] * 32)))
            set_zmm(cpu, 2, struct.pack("<32e", *([20.0] * 32)))
        cpu = run(ENC["vscalefph_ru"] + RET, setup2)
        self.assertEqual(get_lanes(cpu, 0, 16, 32)[0], 0x7C00)

        # complex FMA dest must differ from sources; ENC dest is
        # zmm0, src1 zmm1, src2 zmm2 -- fine.
        def setup3(cpu):
            set_zmm(cpu, 0, struct.pack("<32e", *([0.0] * 32)))
            set_zmm(cpu, 1, struct.pack(
                "<32e", *([1.0, 0.0] * 16)))     # 1+0i
            set_zmm(cpu, 2, struct.pack(
                "<32e", *([1.0 + 2.0 ** -11, 0.0] * 16)))
        cpu = run(ENC["vfmaddcph_rd"] + RET, setup3)
        # re = 1*(1+2^-11) rounded RD = 1.0; im = 0
        self.assertEqual(get_lanes(cpu, 0, 16, 2),
                         [h_bits(1.0), 0])

    def test_directed_on_non_rounding_forms_rejected(self):
        # vminps {rd-sae}: hand-flip opcode 0x58 -> 0x5D in the
        # vaddps {rd-sae} encoding; min is {sae}-only on hardware
        code = list(ENC["vaddps_rd"])
        code[4] = 0x5D
        with self.assertRaises(UnsupportedOpcode):
            run(code + RET)
        # vpaddd {rd-sae}: integer form, no rounding control
        code = [98, 241, 125, 56, 0xFE, 194]
        with self.assertRaises(UnsupportedOpcode):
            run(code + RET)
        # vcvtsi2ss {rd-sae} is {sae}-only (assembler-verified):
        # flip vcvtss2si {ru} opcode 0x2D -> 0x2A
        code = list(ENC["vcvtss2si_ru"])
        code[4] = 0x2A
        with self.assertRaises(UnsupportedOpcode):
            run(code + RET)


class TestCpuidConsistency(unittest.TestCase):
    def cpuid(self, leaf, sub=0):
        cpu = X86Min()
        cpu.load(bytes([0x0F, 0xA2, 0xC3]))
        cpu.reg["rax"] = leaf
        cpu.reg["rcx"] = sub
        cpu.run()
        return (cpu.reg["rax"], cpu.reg["rbx"], cpu.reg["rcx"],
                cpu.reg["rdx"])

    def test_table_exact(self):
        self.assertEqual(self.cpuid(0),
                         (0x1E, 0x756E6547, 0x6C65746E,
                          0x49656E69))
        eax, ebx, ecx, edx = self.cpuid(1)
        # implemented: CMPXCHG16B(13) MOVBE(22) XSAVE(26) present;
        # MONITOR(3) VMX(5) SMX(6) absent
        for bit in (0, 1, 9, 12, 13, 19, 20, 22, 23, 25, 26, 27,
                    28, 29, 30):
            self.assertTrue(ecx >> bit & 1, f"leaf1 ecx bit {bit}")
        for bit in (2, 3, 4, 5, 6, 7, 8, 10, 11, 14, 15, 17, 18,
                    21, 24, 31):
            self.assertFalse(ecx >> bit & 1, f"leaf1 ecx bit {bit}")
        # system bits clear: VME PSE MSR PAE APIC SEP MTRR PGE MCA
        # PAT PSE36 PSN CLFSH? (19 set) ACPI MMX? (23 set) FXSR
        # SSE SSE2 SS TM PBE
        for bit in (1, 2, 3, 5, 6, 7, 9, 11, 12, 13, 16, 17, 18,
                    21, 22, 27, 29, 30, 31):
            self.assertFalse(edx >> bit & 1, f"leaf1 edx bit {bit}")
        for bit in (0, 4, 8, 15, 19, 23, 24, 25, 26, 28):
            self.assertTrue(edx >> bit & 1, f"leaf1 edx bit {bit}")

        eax, ebx, ecx, edx = self.cpuid(7, 0)
        self.assertEqual(eax, 1)
        for bit in (0, 3, 5, 8, 9, 16, 17, 18, 19, 21, 23, 24, 28,
                    29, 30, 31):
            self.assertTrue(ebx >> bit & 1, f"leaf7 ebx bit {bit}")
        for bit in (1, 2, 4, 6, 7, 10, 11, 12, 13, 14, 15, 20, 22,
                    25, 26, 27):
            self.assertFalse(ebx >> bit & 1, f"leaf7 ebx bit {bit}")
        for bit in (1, 6, 8, 9, 10, 11, 12, 14, 22, 27, 28, 29):
            self.assertTrue(ecx >> bit & 1, f"leaf7 ecx bit {bit}")
        for bit in (0, 2, 3, 4, 5, 7, 13, 15, 16, 17, 18, 19, 20,
                    21, 23, 24, 25, 26, 30, 31):
            self.assertFalse(ecx >> bit & 1, f"leaf7 ecx bit {bit}")
        # VP2INTERSECT (8) + AMX-BF16 (22) + FP16 (23) +
        # AMX-TILE (24) + AMX-INT8 (25); CET-IBT (20) off
        self.assertEqual(edx, (1 << 8) | (1 << 22) | (1 << 23)
                         | (1 << 24) | (1 << 25))
        eax, ebx, ecx, edx = self.cpuid(7, 1)
        # SHA512/SM3/SM4 (0/1/2) + AVX-VNNI/BF16; AVX10 off
        self.assertEqual((eax, ebx, ecx, edx),
                         ((1 << 0) | (1 << 1) | (1 << 2)
                          | (1 << 4) | (1 << 5), 0, 0, 1 << 4))
        self.assertEqual(self.cpuid(7, 2), (0, 0, 0, 0))
        self.assertEqual(self.cpuid(0xD, 0),
                         (0x600E7, 10688, 10688, 0))
        # XSAVEOPT/XSAVEC/XGETBV1/XSAVES/XFD; component subleaves
        # are the XCR0 bit positions (AVX=2, opmask=5,
        # ZMM_Hi256=6, Hi16_ZMM=7, XTILECFG=17, XTILEDATA=18;
        # 3/4 are the absent MPX components)
        self.assertEqual(self.cpuid(0xD, 1), (0x1F, 10688, 0, 0))
        self.assertEqual(self.cpuid(0xD, 2), (256, 576, 0, 0))
        self.assertEqual(self.cpuid(0xD, 3), (0, 0, 0, 0))
        self.assertEqual(self.cpuid(0xD, 4), (0, 0, 0, 0))
        self.assertEqual(self.cpuid(0xD, 5), (64, 832, 0, 0))
        self.assertEqual(self.cpuid(0xD, 6), (512, 896, 0, 0))
        self.assertEqual(self.cpuid(0xD, 7), (1024, 1408, 0, 0))
        self.assertEqual(self.cpuid(0xD, 17), (64, 2432, 0, 0))
        self.assertEqual(self.cpuid(0xD, 18), (8192, 2496, 0, 0))
        eax, ebx, ecx, edx = self.cpuid(0x80000001)
        self.assertEqual(ecx, (1 << 0) | (1 << 5))
        self.assertEqual(edx, (1 << 27) | (1 << 29))
        self.assertEqual(self.cpuid(0x80000000)[0], 0x80000001)
        self.assertEqual(self.cpuid(0x40000000), (0, 0, 0, 0))

    def test_advertised_features_execute(self):
        # One representative instruction per advertised feature
        # family; none may raise UnsupportedOpcode.  Encodings
        # clang-assembled.
        cases = {
            "gfni": [102, 15, 56, 207, 202],
            "fp16": ENC["vaddph_rd"],
            "bitalg": [98, 242, 117, 72, 143, 202],
            "fsgsbase": [243, 72, 15, 174, 192],
            "movbe": [72, 15, 56, 240, 3],
            "lahf": [159],
            "lzcnt": [243, 72, 15, 189, 195],
            "crc32_sse42": [242, 72, 15, 56, 241, 195],
            "pdep_bmi2": [196, 226, 227, 245, 193],
            "adcx": [102, 72, 15, 56, 246, 195],
            "rdseed": [72, 15, 199, 248],
            "sha": [15, 56, 200, 202],
            "aes": [102, 15, 56, 220, 202],
            "pclmul": [102, 15, 58, 68, 202, 0],
            "f16c": [196, 226, 125, 19, 194],
            "cmpxchg16b": [72, 15, 199, 11],
            "clflushopt": [102, 15, 174, 59],
            "clwb": [102, 15, 174, 51],
            "vbmi": [98, 242, 117, 72, 141, 194],
            "vbmi2": [98, 242, 125, 72, 84, 193],
            "vaes": [98, 242, 117, 72, 220, 194],
            "vpclmul": [98, 243, 117, 72, 68, 194, 0],
            "vnni": [98, 242, 117, 72, 80, 194],
            "vpopcntdq": [98, 242, 125, 72, 85, 193],
            "ifma": [98, 242, 245, 72, 180, 194],
            "cd": [98, 242, 125, 72, 196, 193],
            "bf16": [98, 242, 118, 72, 82, 194],
            "vnni_int8": [98, 242, 119, 72, 80, 194],
            "avx_vnni": [98, 242, 117, 40, 80, 194],
            "xsave": ENC["xsave_rax"],
        }
        for name, code in cases.items():
            def setup(cpu):
                cpu.reg["rax"] = cpu.load_addr + 0x8000
                cpu.reg["rbx"] = cpu.load_addr + 0x8000
                cpu.reg["rcx"] = 0xFF
            cpu = run(code + RET, setup)   # must not raise
            self.assertIsNotNone(cpu, name)


class TestXsave(unittest.TestCase):
    def test_roundtrip_full_mask(self):
        area = X86Min().load_addr + 0x8000
        rng = random.Random(7)
        zmm_vals = [rng.getrandbits(512) for _ in range(32)]
        k_vals = [rng.getrandbits(64) for _ in range(8)]
        cpu2 = X86Min()
        for i, v in enumerate(zmm_vals):
            cpu2.zmm[i] = v
        cpu2.k = list(k_vals)
        cpu2.mxcsr = 0x7F80
        # mov rbx, area; mov eax, 0xE7; xor edx,edx; xsave [rbx]
        code = ([0x48, 0xBB] + list(struct.pack("<Q", area))
                + [0xB8, 0xE7, 0, 0, 0, 0x31, 0xD2,
                   0x0F, 0xAE, 0x23, 0xC3])
        cpu2.load(bytes(code))
        cpu2.run()
        saved = cpu2.read(area, 2432)
        self.assertEqual(struct.unpack_from("<Q", saved, 512)[0],
                         0xE7)
        # scramble and restore
        for i in range(32):
            cpu2.zmm[i] = 0
        cpu2.k = [0] * 8
        cpu2.mxcsr = 0x1F80
        code = ([0x48, 0xBB] + list(struct.pack("<Q", area))
                + [0xB8, 0xE7, 0, 0, 0, 0x31, 0xD2,
                   0x0F, 0xAE, 0x2B, 0xC3])       # xrstor [rbx]
        cpu2.load(bytes(code))
        cpu2.run()
        for i, v in enumerate(zmm_vals):
            self.assertEqual(cpu2.zmm[i], v, f"zmm{i}")
        self.assertEqual(cpu2.k, k_vals)
        self.assertEqual(cpu2.mxcsr, 0x7F80)

    def test_partial_mask_and_init_state(self):
        cpu = X86Min()
        area = cpu.load_addr + 0x8000
        cpu.zmm[0] = (1 << 512) - 1
        cpu.k[1] = 0xFF
        # xsave with mask=0x2 (SSE only): BV=2, opmask area zero
        code = ([0x48, 0xBB] + list(struct.pack("<Q", area))
                + [0xB8, 0x02, 0, 0, 0, 0x31, 0xD2,
                   0x0F, 0xAE, 0x23, 0xC3])
        cpu.load(bytes(code))
        cpu.run()
        saved = cpu.read(area, 2432)
        self.assertEqual(struct.unpack_from("<Q", saved, 512)[0], 2)
        self.assertEqual(saved[832:896], bytes(64))
        # xrstor mask=0xE7 against BV=2: unrequested components
        # go to init state (k cleared, zmm top cleared)
        code = ([0x48, 0xBB] + list(struct.pack("<Q", area))
                + [0xB8, 0xE7, 0, 0, 0, 0x31, 0xD2,
                   0x0F, 0xAE, 0x2B, 0xC3])
        cpu.load(bytes(code))
        cpu.run()
        self.assertEqual(cpu.k[1], 0)
        self.assertEqual(cpu.zmm[0] >> 128, 0)
        self.assertEqual(cpu.zmm[0] & ((1 << 128) - 1),
                         (1 << 128) - 1)


if __name__ == "__main__":
    unittest.main()
