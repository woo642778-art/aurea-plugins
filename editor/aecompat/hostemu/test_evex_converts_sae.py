"""EVEX unsigned/qq converts and the {sae} whitelist.

Covers vcvt(t)ps/pd2udq, vcvtudq2ps/pd, vcvt(t)ps/pd2(u)qq and
vcvt(u)qq2ps/pd (plus the pre-existing dq/ps/pd converts sharing
the decode table), embedded rounding {rn/rd/ru/rz-sae} on the
forms with rounding control, plain {sae} on the sae-only forms,
and rejection of {sae}/directed encodings everywhere else
(hardware #UD).  Encodings are built byte-wise below and spot
checked against clang-assembled bytes; expected results come
from an independent exact reference (Fraction arithmetic plus a
binary search over the destination format's bit patterns).
Python/C++ bit parity for the same forms is in
native/golden_test.py.  Run:
python3 -m unittest test_evex_converts_sae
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

RET = [0xC3]
FORMATS = {32: (8, 23), 64: (11, 52)}


def evex(op, pp, w, ll=2, b=0, modrm=0xC1, u=0, mask=0, zeroing=0):
    """EVEX map-0F instruction, dest zmm0, src2 zmm1 (modrm C1)
    unless overridden.  P0 R/X/B/R'=1111, mm=01; P1 vvvv=1111."""
    return [0x62, 0xF1 | (u << 2), (w << 7) | 0x7C | pp,
            (zeroing << 7) | (ll << 5) | (b << 4) | 0x08 | mask,
            op, modrm]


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


def bits_value(bits, lane):
    exp_bits, frac_bits = FORMATS[lane]
    sign = bits >> (exp_bits + frac_bits)
    exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
    frac = bits & ((1 << frac_bits) - 1)
    bias = (1 << (exp_bits - 1)) - 1
    if exp == (1 << exp_bits) - 1:
        return None
    if exp == 0:
        mant, e = frac, 1 - bias - frac_bits
    else:
        mant, e = (1 << frac_bits) | frac, exp - bias - frac_bits
    v = Fraction(mant) * Fraction(2) ** e
    return -v if sign else v


def ref_int_to_fp_bits(value, lane, mode=0):
    """Independent reference: binary search over positive bit
    patterns (value monotonic in bits), then apply the mode."""
    exp_bits, frac_bits = FORMATS[lane]
    sign_bit = 1 << (exp_bits + frac_bits)
    inf_bits = ((1 << exp_bits) - 1) << frac_bits
    if value == 0:
        return 0
    sign = 0
    exact = Fraction(value)
    if exact < 0:
        sign, exact = sign_bit, -exact
    lo, hi = 0, inf_bits
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if bits_value(mid, lane) <= exact:
            lo = mid
        else:
            hi = mid
    if bits_value(lo, lane) == exact:
        return sign | lo
    ceil_bits = lo + 1
    if mode == 3 or (mode == 1 and not sign) or \
            (mode == 2 and sign):
        return sign | lo
    if mode in (1, 2):
        return sign | ceil_bits
    if ceil_bits == inf_bits:
        return sign | lo          # integers never reach overflow
    mid = (bits_value(lo, lane) + bits_value(ceil_bits, lane)) / 2
    if exact < mid or (exact == mid and lo % 2 == 0):
        return sign | lo
    return sign | ceil_bits


def ref_fp_to_int_bits(val, lane, signed, mode=0, trunc=False):
    if math.isnan(val) or math.isinf(val):
        return 1 << (lane - 1)
    exact = Fraction(val)
    if trunc or mode == 3:
        r = int(exact)
    elif mode == 1:
        r = math.floor(exact)
    elif mode == 2:
        r = math.ceil(exact)
    else:
        r = round(exact)
    lo, hi = (-(1 << (lane - 1)), (1 << (lane - 1)) - 1) if signed \
        else (0, (1 << lane) - 1)
    if not lo <= r <= hi:
        return 1 << (lane - 1)
    return r & ((1 << lane) - 1)


# (name, op, pp, w, kind, src_lane, dst_lane, signed, trunc, role)
# role: same / dest_double (src half) / dest_half (dest half);
# LL=2 widths: same 512/512, dest_double 256->512,
# dest_half 512->256.
CONVERTS = [
    ("vcvtdq2ps", 0x5B, 0, 0, "i2f", 32, 32, True, False, "same"),
    ("vcvtqq2ps", 0x5B, 0, 1, "i2f", 64, 32, True, False, "dest_half"),
    ("vcvtdq2pd", 0xE6, 2, 0, "i2f", 32, 64, True, False, "dest_double"),
    ("vcvtqq2pd", 0xE6, 2, 1, "i2f", 64, 64, True, False, "same"),
    ("vcvtudq2ps", 0x7A, 3, 0, "i2f", 32, 32, False, False, "same"),
    ("vcvtudq2pd", 0x7A, 2, 0, "i2f", 32, 64, False, False, "dest_double"),
    ("vcvtuqq2ps", 0x7A, 3, 1, "i2f", 64, 32, False, False, "dest_half"),
    ("vcvtuqq2pd", 0x7A, 2, 1, "i2f", 64, 64, False, False, "same"),
    ("vcvtps2dq", 0x5B, 1, 0, "f2i", 32, 32, True, False, "same"),
    ("vcvttps2dq", 0x5B, 2, 0, "f2i", 32, 32, True, True, "same"),
    ("vcvtpd2dq", 0xE6, 3, 1, "f2i", 64, 32, True, False, "dest_half"),
    ("vcvttpd2dq", 0xE6, 1, 1, "f2i", 64, 32, True, True, "dest_half"),
    ("vcvtps2udq", 0x79, 0, 0, "f2i", 32, 32, False, False, "same"),
    ("vcvttps2udq", 0x78, 0, 0, "f2i", 32, 32, False, True, "same"),
    ("vcvtpd2udq", 0x79, 0, 1, "f2i", 64, 32, False, False, "dest_half"),
    ("vcvttpd2udq", 0x78, 0, 1, "f2i", 64, 32, False, True, "dest_half"),
    ("vcvtps2qq", 0x7B, 1, 0, "f2i", 32, 64, True, False, "dest_double"),
    ("vcvttps2qq", 0x7A, 1, 0, "f2i", 32, 64, True, True, "dest_double"),
    ("vcvtpd2qq", 0x7B, 1, 1, "f2i", 64, 64, True, False, "same"),
    ("vcvttpd2qq", 0x7A, 1, 1, "f2i", 64, 64, True, True, "same"),
    ("vcvtps2uqq", 0x79, 1, 0, "f2i", 32, 64, False, False, "dest_double"),
    ("vcvttps2uqq", 0x78, 1, 0, "f2i", 32, 64, False, True, "dest_double"),
    ("vcvtpd2uqq", 0x79, 1, 1, "f2i", 64, 64, False, False, "same"),
    ("vcvttpd2uqq", 0x78, 1, 1, "f2i", 64, 64, False, True, "same"),
]
ER_FORMS = {c[0] for c in CONVERTS if not c[8]} - \
    {"vcvtdq2pd", "vcvtudq2pd"}


def widths(role, ll=2):
    width = (128, 256, 512)[ll]
    if role == "dest_double":
        return width // 2, width
    if role == "dest_half":
        return width, width // 2
    return width, width


def pack_ints(vals, lane):
    fmt = {32: "<%dI", 64: "<%dQ"}[lane] % len(vals)
    return struct.pack(fmt, *[v & ((1 << lane) - 1) for v in vals])


def pack_fps(vals, lane):
    fmt = {32: "<%df", 64: "<%dd"}[lane] % len(vals)
    return struct.pack(fmt, *vals)


def fp_lane_value(raw_bits, lane):
    if lane == 32:
        return struct.unpack("<f", struct.pack("<I", raw_bits))[0]
    return struct.unpack("<d", struct.pack("<Q", raw_bits))[0]


INT_BOUNDARIES = {
    (32, True): [0, 1, -1, 2 ** 24 + 1, -(2 ** 24 + 1), 2 ** 24 + 3,
                 2 ** 31 - 1, -2 ** 31, 123456789, -987654321],
    (32, False): [0, 1, 2 ** 24 + 1, 2 ** 24 + 3, 2 ** 31,
                  2 ** 32 - 1, 2 ** 32 - 128, 4000000000],
    (64, True): [0, 1, -1, 2 ** 53 + 1, -(2 ** 53 + 1), 2 ** 53 + 3,
                 2 ** 63 - 1, -2 ** 63, 2 ** 24 + 1,
                 -(2 ** 24 + 1), 1234567890123456789],
    (64, False): [0, 1, 2 ** 53 + 1, 2 ** 63, 2 ** 64 - 1,
                  2 ** 64 - 1024, 2 ** 24 + 1, 18446744073709551615],
}
FP_BOUNDARIES = [
    0.0, -0.0, 0.5, 1.5, 2.5, -0.5, -1.5, -2.5, 0.4, -0.4, -0.6,
    -0.9, -1.1, 1.9, -1.9, float("inf"), float("-inf"), float("nan"),
    2.0 ** 31 - 256.0, 2.0 ** 31, -(2.0 ** 31), -(2.0 ** 31) - 256.0,
    2.0 ** 32 - 256.0, 2.0 ** 32, 2.0 ** 63 - 1024.0, 2.0 ** 63,
    -(2.0 ** 63), -(2.0 ** 63) - 2048.0, 2.0 ** 64 - 2048.0,
    2.0 ** 64, 1e30, -1e30,
]


class TestConvertExact(unittest.TestCase):
    def check_convert(self, conv, ll=2, mode=None):
        """mode None = plain (LL=ll); else ER/SAE encoding with
        b=1 and LL=mode (packed width forced to the LL=2 shape)."""
        name, op, pp, w, kind, src_lane, dst_lane, signed, \
            trunc, role = conv
        src_width, dst_width = widths(role, 2 if mode is not None
                                      else ll)
        n_src = src_width // src_lane
        if kind == "i2f":
            pool = INT_BOUNDARIES[(src_lane, signed)]
            vals = [pool[i % len(pool)] for i in range(n_src)]
            raw = pack_ints(vals, src_lane)
            want = [ref_int_to_fp_bits(v, dst_lane, mode or 0)
                    for v in vals]
        else:
            vals = [FP_BOUNDARIES[i % len(FP_BOUNDARIES)]
                    for i in range(n_src)]
            raw = pack_fps(vals, src_lane)
            # reference sees the exact stored lane value
            exact = [fp_lane_value(b, src_lane)
                     for b in struct.unpack(
                         {32: "<%dI", 64: "<%dQ"}[src_lane] % n_src,
                         raw)]
            want = [ref_fp_to_int_bits(v, dst_lane, signed,
                                       mode or 0, trunc)
                    for v in exact]
        if mode is None:
            code = evex(op, pp, w, ll=ll)
        else:
            code = evex(op, pp, w, ll=mode, b=1)
        cpu = run(code + RET, lambda c: set_zmm(c, 1, raw))
        got = get_lanes(cpu, 0, dst_lane, dst_width // dst_lane)
        self.assertEqual(got, want, f"{name} ll={ll} mode={mode}")
        # bits above the dest width are zeroed
        self.assertEqual(cpu.zmm[0] >> dst_width, 0, name)

    def test_all_converts_ll2(self):
        for conv in CONVERTS:
            with self.subTest(conv=conv[0]):
                self.check_convert(conv)

    def test_widths_128_256(self):
        for conv in CONVERTS:
            for ll in (0, 1):
                with self.subTest(conv=conv[0], ll=ll):
                    self.check_convert(conv, ll=ll)

    def test_embedded_rounding_modes(self):
        for conv in CONVERTS:
            if conv[0] not in ER_FORMS:
                continue
            for mode in range(4):
                with self.subTest(conv=conv[0], mode=mode):
                    self.check_convert(conv, mode=mode)

    def test_sae_on_trunc_converts(self):
        for conv in CONVERTS:
            if not conv[8]:
                continue
            with self.subTest(conv=conv[0]):
                self.check_convert(conv, mode=0)

    def test_random_lanes(self):
        rng = random.Random(20261229)
        for conv in CONVERTS:
            name, op, pp, w, kind, src_lane, dst_lane, signed, \
                trunc, role = conv
            src_width, dst_width = widths(role)
            n_src = src_width // src_lane
            if kind == "i2f":
                vals = [rng.getrandbits(src_lane)
                        for _ in range(n_src)]
                raw = pack_ints(vals, src_lane)
                signed_vals = [
                    v - (1 << src_lane)
                    if signed and v >> (src_lane - 1) else v
                    for v in vals]
                want = [ref_int_to_fp_bits(v, dst_lane)
                        for v in signed_vals]
            else:
                raw = bytes(rng.getrandbits(8)
                            for _ in range(src_width // 8))
                bits = struct.unpack(
                    {32: "<%dI", 64: "<%dQ"}[src_lane] % n_src, raw)
                want = [ref_fp_to_int_bits(
                    fp_lane_value(b, src_lane), dst_lane, signed,
                    0, trunc) for b in bits]
            cpu = run(evex(op, pp, w) + RET,
                      lambda c: set_zmm(c, 1, raw))
            got = get_lanes(cpu, 0, dst_lane, dst_width // dst_lane)
            self.assertEqual(got, want, name)

    def test_mask_merging_and_zeroing(self):
        # vcvtps2qq zmm0{k1}, ymm1 and {z} variant; mask is per
        # 64-bit dest lane
        raw = pack_fps([1.5, -2.5, 3.5, -4.5, 5.5, -6.5, 7.5, -8.5],
                       32)
        for zeroing, masked in ((0, 0xAA), (1, 0)):
            def setup(c, zeroing=zeroing):
                set_zmm(c, 1, raw)
                set_zmm(c, 0, pack_ints([0xAA] * 8, 64))
                c.k[1] = 0b01010101
            cpu = run(evex(0x7B, 1, 0, mask=1, zeroing=zeroing)
                      + RET, setup)
            got = get_lanes(cpu, 0, 64, 8)
            want = [2, masked, 4, masked, 6, masked, 8, masked]
            self.assertEqual(got, want)
        # vcvtqq2ps ymm0{k1}{z}, zmm1: mask per 32-bit dest lane
        raw = pack_ints([2 ** 24 + 1, -3, 0, 7, 1, 2, 3, 4], 64)

        def setup2(c):
            set_zmm(c, 1, raw)
            set_zmm(c, 0, pack_ints([0xBB] * 16, 32))
            c.k[1] = 0b1010
        cpu = run(evex(0x5B, 0, 1, mask=1, zeroing=1) + RET, setup2)
        got = get_lanes(cpu, 0, 32, 8)
        self.assertEqual(got[0], 0)
        self.assertEqual(got[1], ref_int_to_fp_bits(-3, 32))
        self.assertEqual(got[2], 0)
        self.assertEqual(got[3], ref_int_to_fp_bits(7, 32))
        self.assertEqual(got[4:], [0, 0, 0, 0])

    def test_broadcast_and_disp8(self):
        # vcvtudq2ps zmm0, dword [rbx]{1to16}; vcvtps2qq zmm0,
        # dword [rbx+4]{1to8} (broadcast disp8 scale = elem 4);
        # vcvtudq2pd zmm0, [rbx+64] disp8=2 scale 32 (src 256);
        # vcvtdq2pd zmm0, [rbx+96] disp8=3 scale 32 (regression:
        # half-width source scaling)
        def setup(c):
            c.reg["rbx"] = 0x20000
            c.map_region(0x20000, bytes(256), "rwx")
            c.write(0x20000, struct.pack("<I", 2 ** 24 + 1))
            c.write(0x20004, struct.pack("<f", -2.5))
            c.write(0x20040, pack_ints([2 ** 32 - 1] * 8, 32))
            c.write(0x20060, pack_ints([-7] * 8, 32))
        # modrm 0x03 = [rbx], 0x43 0x01 = [rbx+disp8]
        cpu = run(evex(0x7A, 3, 0, b=1, modrm=0x03) + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 32, 16),
                         [ref_int_to_fp_bits(2 ** 24 + 1, 32)] * 16)
        cpu = run(evex(0x7B, 1, 0, b=1, modrm=0x43) + [1] + RET,
                  setup)
        # [rbx + 1*4] broadcast -2.5 -> -2 (RNE ties to even)
        self.assertEqual(get_lanes(cpu, 0, 64, 8),
                         [(-2) & (2 ** 64 - 1)] * 8)
        cpu = run(evex(0x7A, 2, 0, modrm=0x43) + [2] + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 64, 8),
                         [ref_int_to_fp_bits(2 ** 32 - 1, 64)] * 8)
        cpu = run(evex(0xE6, 2, 0, modrm=0x43) + [3] + RET, setup)
        self.assertEqual(get_lanes(cpu, 0, 64, 8),
                         [ref_int_to_fp_bits(-7, 64)] * 8)

    def test_invalid_pp_w_combinations(self):
        # absent (op, pp, W) table entries raise, not misdecode
        for op, pp, w in [(0x5B, 1, 1), (0x5B, 2, 1), (0x5B, 3, 0),
                          (0xE6, 1, 0), (0xE6, 3, 0), (0xE6, 0, 1),
                          (0x7B, 0, 0), (0x7A, 0, 0)]:
            # (0x7B,2,*)/(0x78,2,*)/(0x79,3,*) are the scalar
            # vcvtusi2ss / vcvttss2usi / vcvtsd2usi forms
            with self.subTest(op=op, pp=pp, w=w):
                with self.assertRaises(UnsupportedOpcode):
                    run(evex(op, pp, w) + RET)


class TestSaeWhitelist(unittest.TestCase):
    def assert_executes(self, code, setup=None):
        run(code + RET, setup)

    def assert_rejected(self, code):
        with self.assertRaises(UnsupportedOpcode):
            run(code + RET)

    def test_sae_only_forms_execute(self):
        # {sae} = b=1, LL=0 on sae-only forms (clang-verified set)
        cases = [
            ("vminps", evex(0x5D, 0, 0, ll=0, b=1, modrm=0xC2)),
            ("vmaxpd", evex(0x5F, 1, 1, ll=0, b=1, modrm=0xC2)),
            ("vminss", evex(0x5D, 2, 0, ll=0, b=1, modrm=0xC2)),
            ("vmaxsd", evex(0x5F, 3, 1, ll=0, b=1, modrm=0xC2)),
            ("vcvttps2dq", evex(0x5B, 2, 0, ll=0, b=1)),
            ("vcvttpd2dq", evex(0xE6, 1, 1, ll=0, b=1)),
            ("vcvttss2si", evex(0x2C, 2, 0, ll=0, b=1)),
            ("vcvttsd2si", evex(0x2C, 3, 1, ll=0, b=1)),
            ("vgetexpps", evex(0x42, 1, 0, ll=0, b=1)[:1] +
             [0xF2] + evex(0x42, 1, 0, ll=0, b=1)[2:]),
            ("vucomiss", evex(0x2E, 0, 0, ll=0, b=1)),
            ("vcomisd", evex(0x2F, 1, 1, ll=0, b=1)),
            ("vcvtps2pd", evex(0x5A, 0, 1, ll=0, b=1)),
            ("vcvtss2sd", evex(0x5A, 2, 0, ll=0, b=1, modrm=0xC2)),
            ("vminph", evex(0x5D, 0, 0, ll=0, b=1, u=1, modrm=0xC2)),
            ("vmaxsh", evex(0x5F, 2, 0, ll=0, b=1, u=1, modrm=0xC2)),
            ("vucomish", evex(0x2E, 0, 0, ll=0, b=1, u=1)),
            ("vcvtph2pd", evex(0x5A, 0, 0, ll=0, b=1, u=1)),
            ("vcvtsh2sd", evex(0x5A, 2, 0, ll=0, b=1, u=1)),
            ("vcvttph2dq", evex(0x5B, 2, 0, ll=0, b=1, u=1)),
            ("vcvttph2qq", evex(0x7A, 1, 0, ll=0, b=1, u=1)),
            ("vcvttph2udq", evex(0x78, 0, 0, ll=0, b=1, u=1)),
            ("vcvttph2uqq", evex(0x78, 1, 0, ll=0, b=1, u=1)),
            ("vcvttph2w", evex(0x7C, 1, 0, ll=0, b=1, u=1)),
            ("vcvttsh2si", evex(0x2C, 2, 0, ll=0, b=1, u=1)),
            ("vcvttsh2usi", evex(0x78, 2, 0, ll=0, b=1, u=1)),
        ]
        for name, code in cases:
            with self.subTest(form=name):
                self.assert_executes(code)
        # map-38 FP16 sae-only: vgetexpph / vcvtph2psx
        for name, op, pp in [("vgetexpph", 0x42, 1),
                             ("vcvtph2psx", 0x13, 1),
                             ("vcvtsh2ss", 0x13, 0)]:
            code = evex(op, pp, 0, ll=0, b=1, u=1)
            code[1] = 0xF6                     # mm=10 (0F38), U=1
            with self.subTest(form=name):
                self.assert_executes(code)

    def test_sae_rejected_elsewhere(self):
        cases = [
            ("vpaddd", evex(0xFE, 1, 0, ll=0, b=1, modrm=0xC2)),
            ("vmovaps", evex(0x28, 0, 0, ll=0, b=1)),
            ("vrcp14ps", evex(0x53, 0, 0, ll=0, b=1)),
            ("vrsqrt14ss", evex(0x52, 2, 0, ll=0, b=1, modrm=0xC2)),
            ("vcvtdq2pd", evex(0xE6, 2, 0, ll=0, b=1)),
            ("vcvtudq2pd", evex(0x7A, 2, 0, ll=0, b=1)),
            ("vcvtsi2ss", evex(0x2A, 2, 0, ll=0, b=1)),
            ("vcvtsi2sd", evex(0x2A, 3, 1, ll=0, b=1)),
            ("vcmpps", evex(0xC2, 0, 0, ll=0, b=1, modrm=0xCA)
             + [0]),
            ("vrcpph", None),                  # map 38, built below
            ("vmovsh", evex(0x10, 2, 0, ll=0, b=1, u=1,
                            modrm=0xC2)),
            ("vcvtsi2sh", evex(0x2A, 2, 0, ll=0, b=1, u=1)),
        ]
        for name, code in cases:
            if code is None:
                continue
            with self.subTest(form=name):
                self.assert_rejected(code)
        code = evex(0x4C, 1, 0, ll=0, b=1, u=1)   # vrcpph (0F38)
        code[1] = 0xF6
        self.assert_rejected(code)
        # vgetmantps {sae} (map 3A imm8) executes (assembler-
        # verified); vdpbf16ps {sae} is rejected
        code = evex(0x26, 1, 0, ll=0, b=1)
        code[1] = 0xF3                            # mm=11 (0F3A)
        self.assert_executes(code + [0])
        code = evex(0x52, 2, 0, ll=0, b=1, modrm=0xC2)
        code[1] = 0xF2                            # mm=10 (0F38)
        self.assert_rejected(code)

    def test_directed_rejected_on_sae_only(self):
        for name, code in [
                ("vminps rd", evex(0x5D, 0, 0, ll=1, b=1,
                                   modrm=0xC2)),
                ("vcvttps2udq ru", evex(0x78, 0, 0, ll=2, b=1)),
                ("vcvttph2qq rz", evex(0x7A, 1, 0, ll=3, b=1, u=1)),
                ("vcvtps2pd rd", evex(0x5A, 0, 1, ll=1, b=1)),
                ("vcvtudq2pd ru", evex(0x7A, 2, 0, ll=2, b=1))]:
            with self.subTest(form=name):
                self.assert_rejected(code)

    def test_fp16_qq_w_er_forms(self):
        # directed rounding on the FP16 qq/w converts (previously
        # rejected): vcvtqq2ph/vcvtuqq2ph/vcvtph2qq/vcvtph2uqq/
        # vcvtph2w/vcvtuw2ph {rd-sae}
        for name, op, pp, w in [("vcvtqq2ph", 0x5B, 0, 1),
                                ("vcvtuqq2ph", 0x7A, 3, 1),
                                ("vcvtph2qq", 0x7B, 1, 0),
                                ("vcvtph2uqq", 0x79, 1, 0),
                                ("vcvtph2w", 0x7D, 1, 0),
                                ("vcvtph2uw", 0x7D, 0, 0),
                                ("vcvtw2ph", 0x7D, 2, 0),
                                ("vcvtuw2ph", 0x7D, 3, 0)]:
            with self.subTest(form=name):
                self.assert_executes(
                    evex(op, pp, w, ll=1, b=1, u=1))


if __name__ == "__main__":
    unittest.main()
