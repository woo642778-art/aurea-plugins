"""Tests for SME2 LUTI2/LUTI4 + ZA FMLA/FMLS and SVE2 crypto in
arm64_min.py (fixed VL/SVL = 128 bits).

Encodings were verified against clang's integrated assembler
(--target=aarch64, +sve2+sme2+sve2-aes+sve2-sha3+sve2-sm4
+sme-f16f16+sme-f64f64); representative literal words are asserted
below so the test encoders cannot drift from the assembler forms.
Semantics are checked against independent references written in
this file: FIPS-197 AES and GB/T 32907 SM4 known-answer vectors
driven through the interpreter instructions, formula references
for the SHA3/PMULL operations, the architectural LUTI segment
formula, and exact-rational FMA with a binary-search rounding
reference (not the interpreter's rounding code).
"""
import random
import struct
import unittest
from fractions import Fraction

from arm64_min import ARM64CPU, UnsupportedInstruction

RET = 0xD65F03C0
MASK128 = (1 << 128) - 1


def run_words(words, setup=None):
    cpu = ARM64CPU()
    cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
    cpu.sp = 0x80000
    if setup:
        setup(cpu)
    cpu.call(0x10000, max_steps=100000)
    return cpu


def lanes(value, esize):
    return [(value >> (i * esize)) & ((1 << esize) - 1)
            for i in range(128 // esize)]


def pack(values, esize):
    result = 0
    for i, v in enumerate(values):
        result |= (v & ((1 << esize) - 1)) << (i * esize)
    return result


# ------------------------------------------------------------ encoders
def aese(zd, zm):
    return 0x4522E000 | zm << 5 | zd


def aesd(zd, zm):
    return 0x4522E400 | zm << 5 | zd


def aesmc(zd):
    return 0x4520E000 | zd


def aesimc(zd):
    return 0x4520E400 | zd


def sm4e(zd, zm):
    return 0x4523E000 | zm << 5 | zd


def sm4ekey(zd, zn, zm):
    return 0x4520F000 | zm << 16 | zn << 5 | zd


def rax1(zd, zn, zm):
    return 0x4520F400 | zm << 16 | zn << 5 | zd


def pmull(zd, zn, zm, size_code, top):
    return (0x45000000 | size_code << 22 | zm << 16
            | (27 if top else 26) << 10 | zn << 5 | zd)


def eor3(zdn, zm, zk):
    return 0x04200000 | zm << 16 | 14 << 10 | zk << 5 | zdn


def bcax(zdn, zm, zk):
    return 0x04600000 | zm << 16 | 14 << 10 | zk << 5 | zdn


def xar(zdn, zm, rot):
    imm_field = 256 - rot if rot <= 32 else 224 - rot
    return 0x04000000 | imm_field << 16 | 13 << 10 | zm << 5 | zdn


def luti(isize, nreg, size_code, seg, zn, zd):
    kind = 2 if isize == 4 else 3
    if nreg == 1:
        group = 6
        seg_field = (8 + seg) if isize == 4 else seg
    else:
        group = 4
        if nreg == 2:
            seg_field = (seg << 1) | (9 if isize == 4 else 1)
        else:
            seg_field = (seg << 2) | (10 if isize == 4 else 2)
    return (0xC0000000 | group << 21 | kind << 18 | seg_field << 14
            | size_code << 12 | zn << 5 | zd)


def fmla_single(esize, nreg, wv, off, zn, zm, subtract):
    if esize == 16:
        marker, sz = 7, 0
    else:
        marker, sz = 6, 1 if esize == 64 else 0
    return (0xC1000000 | sz << 22 | 1 << 21
            | (1 if nreg == 4 else 0) << 20 | zm << 16
            | (wv - 8) << 13 | marker << 10 | zn << 5
            | subtract << 3 | off)


def fmla_multiple(esize, nreg, wv, off, zn, zm, subtract):
    word = 0xC1000000 | 1 << 23 | 1 << 21 | (wv - 8) << 13 | off
    if esize == 16:
        word |= 4 << 10 | 1 << 3 | subtract << 4
    else:
        word |= (1 if esize == 64 else 0) << 22 | 6 << 10 \
            | subtract << 3
    if nreg == 2:
        word |= (zm // 2) << 17 | (zn // 2) << 6
    else:
        word |= (zm // 4) << 18 | 1 << 16 | (zn // 4) << 7
    return word


def fmla_indexed(esize, nreg, wv, off, zn, zm, index, subtract):
    word = (0xC1000000 | 1 << 20 | zm << 16
            | (1 if nreg == 4 else 0) << 15 | (wv - 8) << 13
            | subtract << 4 | off)
    if esize == 16:
        word |= 1 << 12 | (index >> 1) << 10 | (index & 1) << 3
    elif esize == 32:
        word |= 2 << 21 | index << 10
    else:
        word |= 6 << 21 | index << 10
    word |= (zn // 2) << 6 if nreg == 2 else (zn // 4) << 7
    return word


class EncodingLiteralTest(unittest.TestCase):
    def test_encoders_match_assembler_literals(self):
        # (encoder result, clang-assembled word) pairs
        cases = [
            (aesd(0, 1), 0x4522E420), (aese(2, 3), 0x4522E062),
            (aesmc(4), 0x4520E004), (aesimc(5), 0x4520E405),
            (sm4e(0, 1), 0x4523E020), (sm4ekey(0, 1, 2), 0x4522F020),
            (rax1(0, 1, 2), 0x4522F420),
            (pmull(0, 1, 2, 0, False), 0x45026820),
            (pmull(0, 1, 2, 0, True), 0x45026C20),
            (pmull(5, 9, 13, 1, False), 0x454D6925),
            (pmull(5, 9, 13, 3, False), 0x45CD6925),
            (eor3(0, 2, 3), 0x04223860), (bcax(0, 2, 3), 0x04623860),
            (xar(0, 1, 5), 0x04FB3420), (xar(5, 9, 63), 0x04A13525),
            (xar(5, 9, 64), 0x04A03525),
            (luti(4, 2, 0, 0, 8, 0), 0xC08A4100),
            (luti(4, 2, 1, 1, 8, 0), 0xC08AD100),
            (luti(2, 1, 1, 2, 8, 0), 0xC0CC9100),
            (luti(2, 4, 0, 0, 8, 0), 0xC08C8100),
            (luti(4, 4, 1, 0, 8, 0), 0xC08A9100),
            (luti(4, 1, 2, 2, 8, 0), 0xC0CAA100),
            (fmla_single(32, 2, 8, 0, 0, 2, 0), 0xC1221800),
            (fmla_single(32, 2, 8, 0, 0, 2, 1), 0xC1221808),
            (fmla_single(16, 2, 8, 0, 0, 2, 0), 0xC1221C00),
            (fmla_single(64, 4, 9, 3, 0, 4, 0), 0xC1743803),
            (fmla_multiple(32, 2, 8, 0, 0, 2, 0), 0xC1A21800),
            (fmla_multiple(16, 2, 8, 0, 0, 2, 1), 0xC1A21018),
            (fmla_multiple(32, 4, 8, 0, 0, 4, 0), 0xC1A51800),
            (fmla_multiple(32, 2, 10, 5, 6, 10, 0), 0xC1AA58C5),
            (fmla_indexed(32, 2, 8, 0, 0, 2, 1, 0), 0xC1520400),
            (fmla_indexed(16, 2, 10, 5, 6, 10, 7, 0), 0xC11A5CCD),
            (fmla_indexed(64, 2, 10, 5, 6, 10, 1, 0), 0xC1DA44C5),
            (fmla_indexed(16, 4, 11, 7, 28, 15, 7, 0), 0xC11FFF8F),
        ]
        for got, want in cases:
            self.assertEqual(got, want, hex(want))


# ------------------------------------------------- AES reference (FIPS-197)
def _gf_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = ((a << 1) ^ 0x11B) & 0xFF if a & 0x80 else a << 1
        b >>= 1
    return result


def _aes_sbox(x):
    inv = 0
    if x:
        inv = next(b for b in range(1, 256) if _gf_mul(x, b) == 1)
    s = inv
    for shift in (1, 2, 3, 4):
        s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
    return s ^ 0x63


_AES_SBOX = [_aes_sbox(x) for x in range(256)]


def aes_round_keys(key):
    words = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    rcon = 1
    for i in range(4, 44):
        temp = list(words[i - 1])
        if i % 4 == 0:
            temp = [_AES_SBOX[temp[1]] ^ rcon, _AES_SBOX[temp[2]],
                    _AES_SBOX[temp[3]], _AES_SBOX[temp[0]]]
            rcon = _gf_mul(rcon, 2)
        words.append([a ^ b for a, b in zip(words[i - 4], temp)])
    return [bytes(sum(words[4 * r:4 * r + 4], [])) for r in range(11)]


class AESTest(unittest.TestCase):
    KEY = bytes(range(16))
    PT = bytes.fromhex("00112233445566778899aabbccddeeff")
    CT = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")

    def test_aes128_encrypt_decrypt_known_answer(self):
        rks = aes_round_keys(self.KEY)
        # encrypt: AESE folds AddRoundKey+ShiftRows+SubBytes; the
        # host swaps the round key in z1 between rounds
        state = self.PT
        for r in range(10):
            step_words = [aese(0, 1)] + ([aesmc(0)] if r < 9 else []) \
                + [RET]
            cpu = run_words(step_words, lambda c, s=state, k=rks[r]: (
                c.z.__setitem__(0, int.from_bytes(s, "little")),
                c.z.__setitem__(1, int.from_bytes(k, "little"))))
            state = cpu.z[0].to_bytes(16, "little")
        state = bytes(a ^ b for a, b in zip(state, rks[10]))
        self.assertEqual(state, self.CT)
        # decrypt (equivalent inverse cipher): AESD folds
        # AddRoundKey+InvShiftRows+InvSubBytes, so AESIMC comes
        # before AESD and rounds 9..1 use InvMixColumns(round key)
        def imc(data):
            cpu = run_words(
                [aesimc(0), RET],
                lambda c: c.z.__setitem__(
                    0, int.from_bytes(data, "little")))
            return cpu.z[0].to_bytes(16, "little")
        cpu = run_words([aesd(0, 1), RET], lambda c, s=state: (
            c.z.__setitem__(0, int.from_bytes(s, "little")),
            c.z.__setitem__(1, int.from_bytes(rks[10], "little"))))
        state = cpu.z[0].to_bytes(16, "little")
        for r in range(9, 0, -1):
            cpu = run_words(
                [aesimc(0), aesd(0, 1), RET],
                lambda c, s=state, k=imc(rks[r]): (
                    c.z.__setitem__(0, int.from_bytes(s, "little")),
                    c.z.__setitem__(1, int.from_bytes(k, "little"))))
            state = cpu.z[0].to_bytes(16, "little")
        state = bytes(a ^ b for a, b in zip(state, rks[0]))
        self.assertEqual(state, self.PT)

    def test_aesmc_aesimc_inverse_random(self):
        rng = random.Random(7)
        for _ in range(50):
            value = rng.getrandbits(128)
            cpu = run_words([aesmc(3), aesimc(3), RET],
                            lambda c, v=value: c.z.__setitem__(3, v))
            self.assertEqual(cpu.z[3], value)


# ------------------------------------------------- SM4 reference (GB/T 32907)
_SM4_FK = (0xA3B1BAC6, 0x56AA3350, 0x677D9197, 0xB27022DC)


def _sm4_ck(i):
    return sum(((4 * i + j) * 7 & 0xFF) << (24 - 8 * j)
               for j in range(4))


def _sm4_sbox(x):
    def affine(v):
        r = v ^ 0xD3
        for shift in (1, 3, 6, 7):
            r ^= ((v << shift) | (v >> (8 - shift))) & 0xFF
        return r & 0xFF

    def mul(a, b):
        result = 0
        while b:
            if b & 1:
                result ^= a
            a = ((a << 1) ^ 0x1F5) & 0xFF if a & 0x80 else a << 1
            b >>= 1
        return result
    y = affine(x)
    inv = 0 if y == 0 else next(
        b for b in range(1, 256) if mul(y, b) == 1)
    return affine(inv)


_SM4_SBOX = [_sm4_sbox(x) for x in range(256)]


def _rol32(v, n):
    return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF


def sm4_reference_encrypt(key, block):
    def tau(v):
        return sum(_SM4_SBOX[(v >> (24 - 8 * i)) & 0xFF]
                   << (24 - 8 * i) for i in range(4))
    k = [int.from_bytes(key[4 * i:4 * i + 4], "big") ^ _SM4_FK[i]
         for i in range(4)]
    rk = []
    for i in range(32):
        t = tau(k[1] ^ k[2] ^ k[3] ^ _sm4_ck(i))
        k = k[1:] + [k[0] ^ t ^ _rol32(t, 13) ^ _rol32(t, 23)]
        rk.append(k[3])
    x = [int.from_bytes(block[4 * i:4 * i + 4], "big")
         for i in range(4)]
    for i in range(32):
        t = tau(x[1] ^ x[2] ^ x[3] ^ rk[i])
        lin = t ^ _rol32(t, 2) ^ _rol32(t, 10) ^ _rol32(t, 18) \
            ^ _rol32(t, 24)
        x = x[1:] + [x[0] ^ lin]
    return b"".join(v.to_bytes(4, "big") for v in reversed(x)), rk


class SM4Test(unittest.TestCase):
    def test_sm4_known_answer_via_instructions(self):
        key = bytes.fromhex("0123456789abcdeffedcba9876543210")
        pt = key
        want_ct = bytes.fromhex("681edf34d206965e86b3e94f536e4246")
        ref_ct, ref_rk = sm4_reference_encrypt(key, pt)
        self.assertEqual(ref_ct, want_ct)      # reference anchored
        # key schedule: SM4EKEY x8, lanes are big-endian words
        k_lanes = [int.from_bytes(key[4 * i:4 * i + 4], "big")
                   ^ _SM4_FK[i] for i in range(4)]
        rk = []
        for group in range(8):
            ck = [_sm4_ck(4 * group + i) for i in range(4)]
            cpu = run_words(
                [sm4ekey(0, 1, 2), RET],
                lambda c, k=k_lanes, ck=ck: (
                    c.z.__setitem__(1, pack(k, 32)),
                    c.z.__setitem__(2, pack(ck, 32))))
            k_lanes = lanes(cpu.z[0], 32)
            rk.extend(k_lanes)
        self.assertEqual(rk, ref_rk)
        # encrypt: SM4E x8, then reverse the word order
        x_lanes = [int.from_bytes(pt[4 * i:4 * i + 4], "big")
                   for i in range(4)]
        for group in range(8):
            cpu = run_words(
                [sm4e(0, 1), RET],
                lambda c, x=x_lanes, k=rk[4 * group:4 * group + 4]: (
                    c.z.__setitem__(0, pack(x, 32)),
                    c.z.__setitem__(1, pack(k, 32))))
            x_lanes = lanes(cpu.z[0], 32)
        ct = b"".join(v.to_bytes(4, "big")
                      for v in reversed(x_lanes))
        self.assertEqual(ct, want_ct)


class SHA3PMULLTest(unittest.TestCase):
    def test_ternary_and_rotate_random(self):
        rng = random.Random(11)
        for _ in range(100):
            a, b, c = (rng.getrandbits(128) for _ in range(3))
            rot = rng.randrange(1, 65)

            def setup(cpu, a=a, b=b, c=c):
                cpu.z[0], cpu.z[1], cpu.z[2] = a, b, c
            cpu = run_words([eor3(0, 1, 2), RET], setup)
            self.assertEqual(cpu.z[0], a ^ b ^ c)
            cpu = run_words([bcax(0, 1, 2), RET], setup)
            self.assertEqual(cpu.z[0], (a ^ (b & ~c)) & MASK128)
            cpu = run_words([rax1(0, 1, 2), RET], setup)
            want = pack([x ^ (((y << 1) | (y >> 63))
                              & 0xFFFFFFFFFFFFFFFF)
                         for x, y in zip(lanes(b, 64), lanes(c, 64))],
                        64)
            self.assertEqual(cpu.z[0], want)
            cpu = run_words([xar(0, 1, rot), RET], setup)
            want = pack([(((x ^ y) >> (rot % 64))
                          | ((x ^ y) << ((64 - rot) % 64)))
                         & 0xFFFFFFFFFFFFFFFF
                         for x, y in zip(lanes(a, 64), lanes(b, 64))],
                        64)
            self.assertEqual(cpu.z[0], want)

    def test_pmull_random(self):
        rng = random.Random(13)

        def carryless(a, b):
            result = 0
            while b:
                if b & 1:
                    result ^= a
                a <<= 1
                b >>= 1
            return result
        for size_code, esize in ((0, 128), (1, 16), (3, 64)):
            for top in (False, True):
                for _ in range(30):
                    a, b = rng.getrandbits(128), rng.getrandbits(128)
                    cpu = run_words(
                        [pmull(0, 1, 2, size_code, top), RET],
                        lambda c, a=a, b=b: (
                            c.z.__setitem__(1, a),
                            c.z.__setitem__(2, b)))
                    src = esize // 2
                    off = 1 if top else 0
                    want = pack(
                        [carryless(lanes(a, src)[2 * i + off],
                                   lanes(b, src)[2 * i + off])
                         for i in range(128 // esize)], esize)
                    self.assertEqual(cpu.z[0], want)


class LUTITest(unittest.TestCase):
    # assembler segment ranges per (isize, nreg)
    SEG_RANGE = {(4, 1): 8, (2, 1): 16, (4, 2): 4, (2, 2): 8,
                 (4, 4): 2, (2, 4): 4}

    def reference(self, isize, nreg, esize, seg, table, indexes):
        segments = esize // (isize * nreg)
        segment = seg % segments
        elements = 128 // esize
        out = []
        for r in range(nreg):
            base = (segment * nreg + r) * elements
            out.append(pack(
                [table[(indexes >> ((base + e) * isize))
                       & ((1 << isize) - 1)]
                 & ((1 << esize) - 1) for e in range(elements)],
                esize))
        return out

    def test_all_forms_sweep(self):
        rng = random.Random(17)
        table = [rng.getrandbits(32) for _ in range(16)]
        zt = b"".join(v.to_bytes(4, "little") for v in table)
        checked = 0
        for isize in (2, 4):
            for nreg in (1, 2, 4):
                for size_code, esize in enumerate((8, 16, 32)):
                    if esize // (isize * nreg) < 1:
                        continue        # quad .b LUTI4 needs LUTv2
                    for seg in range(self.SEG_RANGE[(isize, nreg)]):
                        indexes = rng.getrandbits(128)
                        zd = 4
                        cpu = run_words(
                            [luti(isize, nreg, size_code, seg, 8, zd),
                             RET],
                            lambda c, idx=indexes: (
                                setattr(c, "zt", bytearray(zt)),
                                c.z.__setitem__(8, idx)))
                        want = self.reference(isize, nreg, esize, seg,
                                              table, indexes)
                        self.assertEqual(
                            [cpu.z[zd + r] for r in range(nreg)], want,
                            (isize, nreg, esize, seg))
                        checked += 1
        self.assertEqual(checked, 124)

    def test_zero_zt0_and_overlap(self):
        cpu = run_words(
            [0xC0480001, RET],          # zero {zt0}
            lambda c: setattr(c, "zt", bytearray(range(64))))
        self.assertEqual(bytes(cpu.zt), bytes(64))
        # destination overlapping the index source reads a snapshot
        table = [0xA0 + i for i in range(16)]
        zt = b"".join(v.to_bytes(4, "little") for v in table)
        indexes = sum(i << (4 * i) for i in range(16))
        cpu = run_words(
            [luti(4, 1, 0, 0, 0, 0), RET],
            lambda c: (setattr(c, "zt", bytearray(zt)),
                       c.z.__setitem__(0, indexes)))
        self.assertEqual(cpu.z[0],
                         self.reference(4, 1, 8, 0, table, indexes)[0])


# ------------------------------------------------- ZA FMLA reference
def fp_bits_to_fraction(bits, esize):
    exp_bits, mant_bits = {16: (5, 10), 32: (8, 23), 64: (11, 52)}[esize]
    sign = bits >> (esize - 1)
    exp = (bits >> mant_bits) & ((1 << exp_bits) - 1)
    mant = bits & ((1 << mant_bits) - 1)
    bias = (1 << (exp_bits - 1)) - 1
    if exp == 0:
        value = Fraction(mant, 1 << (bias - 1 + mant_bits))
    else:
        value = Fraction((1 << mant_bits) | mant, 1 << mant_bits) \
            * Fraction(2) ** (exp - bias)
    return -value if sign else value


def round_fraction_reference(value, esize):
    """Nearest-even rounding by binary search over the ordered
    positive bit patterns -- independent of the interpreter code."""
    if value == 0:
        return 0
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    exp_bits, mant_bits = {16: (5, 10), 32: (8, 23), 64: (11, 52)}[esize]
    inf_bits = ((1 << exp_bits) - 1) << mant_bits
    lo, hi = 0, inf_bits                # value(lo) <= mag < value(hi)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if fp_bits_to_fraction(mid, esize) <= magnitude:
            lo = mid
        else:
            hi = mid
    if hi == inf_bits:
        # overflow threshold is the midpoint above max finite
        max_finite = fp_bits_to_fraction(inf_bits - 1, esize)
        ulp = max_finite - fp_bits_to_fraction(inf_bits - 2, esize)
        chosen = inf_bits if magnitude >= max_finite + ulp / 2 \
            else inf_bits - 1
    else:
        low_val = fp_bits_to_fraction(lo, esize)
        high_val = fp_bits_to_fraction(hi, esize)
        if magnitude - low_val < high_val - magnitude:
            chosen = lo
        elif magnitude - low_val > high_val - magnitude:
            chosen = hi
        else:
            chosen = lo if lo % 2 == 0 else hi
    return (sign << (esize - 1)) | chosen


def fma_reference(acc, a, b, esize, subtract):
    total = fp_bits_to_fraction(acc, esize) \
        + (-1 if subtract else 1) \
        * fp_bits_to_fraction(a, esize) \
        * fp_bits_to_fraction(b, esize)
    if total == 0:
        return 0
    return round_fraction_reference(total, esize)


def fp_bits(value, esize):
    if esize == 16:
        return struct.unpack("<H", struct.pack("<e", value))[0]
    if esize == 32:
        return struct.unpack("<I", struct.pack("<f", value))[0]
    return struct.unpack("<Q", struct.pack("<d", value))[0]


class ZAFMLATest(unittest.TestCase):
    def run_fmla(self, word, esize, nreg, wv, off, zn_values,
                 zm_values, acc_rows):
        def setup(cpu):
            cpu.set_x(wv, 5)            # vector select base
            for i, v in enumerate(zn_values):
                cpu.z[(4 + i) % 32] = v
            for i, v in enumerate(zm_values):
                cpu.z[(12 + i) % 32] = v
            for row, data in acc_rows.items():
                cpu.za[row * 16:(row + 1) * 16] = data
        return run_words([word, RET], setup)

    def check_form(self, form, esize, nreg, subtract, rng):
        elements = 128 // esize
        zn = [pack([fp_bits(rng.uniform(-4, 4), esize)
                    for _ in range(elements)], esize)
              for _ in range(nreg)]
        if form == "single":
            zm = [pack([fp_bits(rng.uniform(-4, 4), esize)
                        for _ in range(elements)], esize)]
            word = fmla_single(esize, nreg, 9, 3, 4, 12, subtract)
            b_groups = [lanes(zm[0], esize)] * nreg
        elif form == "multiple":
            zm = [pack([fp_bits(rng.uniform(-4, 4), esize)
                        for _ in range(elements)], esize)
                  for _ in range(nreg)]
            word = fmla_multiple(esize, nreg, 9, 3, 4, 12, subtract)
            b_groups = [lanes(v, esize) for v in zm]
        else:
            index = rng.randrange(elements)
            zm = [pack([fp_bits(rng.uniform(-4, 4), esize)
                        for _ in range(elements)], esize)]
            word = fmla_indexed(esize, nreg, 9, 3, 4, 12, index,
                                subtract)
            b_groups = [[lanes(zm[0], esize)[index]] * elements] \
                * nreg
        vstride = 16 // nreg
        vec = (5 + 3) % vstride
        acc_rows = {}
        acc_groups = []
        for r in range(nreg):
            acc = [fp_bits(rng.uniform(-4, 4), esize)
                   for _ in range(elements)]
            acc_groups.append(acc)
            acc_rows[vec + r * vstride] = \
                pack(acc, esize).to_bytes(16, "little")
        # a sentinel row that must stay untouched
        sentinel = bytes(range(16))
        other = (vec + 1) % 16
        if other not in acc_rows:
            acc_rows[other] = sentinel
        cpu = self.run_fmla(word, esize, nreg, 9, 3, zn, zm, acc_rows)
        for r in range(nreg):
            row = vec + r * vstride
            got = lanes(int.from_bytes(
                cpu.za[row * 16:(row + 1) * 16], "little"), esize)
            want = [fma_reference(acc_groups[r][e],
                                  lanes(zn[r], esize)[e],
                                  b_groups[r][e], esize, subtract)
                    for e in range(elements)]
            self.assertEqual(got, want, (form, esize, nreg, subtract))
        if other not in [vec + r * vstride for r in range(nreg)]:
            self.assertEqual(
                bytes(cpu.za[other * 16:(other + 1) * 16]), sentinel)

    def test_all_forms_random(self):
        rng = random.Random(19)
        for form in ("single", "multiple", "indexed"):
            for esize in (16, 32, 64):
                for nreg in (2, 4):
                    for subtract in (0, 1):
                        self.check_form(form, esize, nreg, subtract,
                                        rng)

    def test_fused_single_rounding(self):
        # acc + a*b where the exact product residual survives only
        # without intermediate rounding (see module docstring)
        cases = [(16, -(1 + 2 ** -6), 1 + 2 ** -7, 2 ** -14),
                 (32, -(1 + 2 ** -11), 1 + 2 ** -12, 2 ** -24),
                 (64, -(1 + 2 ** -27), 1 + 2 ** -28, 2 ** -56)]
        for esize, acc, a, want in cases:
            elements = 128 // esize
            word = fmla_single(esize, 2, 8, 0, 0, 2, 0)
            def setup(cpu, esize=esize, acc=acc, a=a,
                      elements=elements):
                cpu.set_x(8, 0)
                cpu.z[0] = pack([fp_bits(a, esize)] * elements, esize)
                cpu.z[1] = cpu.z[0]
                cpu.z[2] = pack([fp_bits(a, esize)] * elements, esize)
                row = pack([fp_bits(acc, esize)] * elements,
                           esize).to_bytes(16, "little")
                cpu.za[0:16] = row
                cpu.za[128:144] = row
            cpu = run_words([word, RET], setup)
            got = lanes(int.from_bytes(cpu.za[0:16], "little"), esize)
            self.assertEqual(got, [fp_bits(want, esize)] * elements)

    def test_special_values(self):
        # inf * 0 -> NaN; inf acc with opposite inf product -> NaN;
        # -0 + (-0 * +0) keeps -0; -0 + (+0 * +0) rounds to +0
        esize = 32
        inf = fp_bits(float("inf"), esize)
        zero = fp_bits(0.0, esize)
        neg_zero = fp_bits(-0.0, esize)
        word = fmla_single(esize, 2, 8, 0, 0, 2, 0)
        def setup(cpu):
            cpu.set_x(8, 0)
            cpu.z[0] = pack([inf, 1, neg_zero, zero], esize)
            cpu.z[1] = cpu.z[0]
            cpu.z[2] = pack([zero, inf, zero, zero], esize)
            acc = pack([zero, inf | (1 << 31), neg_zero, neg_zero],
                       esize).to_bytes(16, "little")
            cpu.za[0:16] = acc
            cpu.za[128:144] = acc
        cpu = run_words([word, RET], setup)
        got = lanes(int.from_bytes(cpu.za[0:16], "little"), esize)
        qnan = 0x7FC00000
        self.assertEqual(got, [qnan, qnan, neg_zero, zero])


class UnsupportedNeighbourTest(unittest.TestCase):
    def test_neighbours_report_unsupported(self):
        words = [
            0x45C2B420,      # bdep z0.d, z1.d, z2.d (bit-permute)
            0xC08A0100,      # luti6 {z0.b-z3.b}, zt0, {z2-z4}
            0xC09C4100,      # luti2 {z0.b,z8.b}, zt0, z8[0] (strided)
            0xC09A4100,      # luti4 {z0.b,z8.b}, zt0, z8[0] (strided)
            0xC1A21810,      # add za.s[w8,0,vgx2],{z0,z1},{z2,z3}
            0xC1221810,      # add za.s[w8,0,vgx2],{z0,z1},z2.s
            0xC1621C00,      # bfmla za.h[w8,0,vgx2],{z0,z1},z2.h
            0xC1E21008,      # bfmla za.h[w8,0,vgx2],{z0,z1},{z2,z3}
            0xC1121028,      # bfmla za.h[w8,0,vgx2],{z0,z1},z2.h[1]
            0xC1A01C00,      # fadd za.s[w8,0,vgx2],{z0,z1}
            0xC1221400,      # sdot za.s[w8,0,vgx2],{z0,z1},z2.b
            0xC1521420,      # sdot za.s[w8,0,vgx2],{z0,z1},z2.b[1]
            0x458D6925,      # pmullb size=10 (reserved)
            0x4520E425,      # aesimc with nonzero Zn field (reserved)
            0xC08A8100,      # quad .b LUTI4 space (needs LUTv2)
            0xC1000C00,      # smlall za.s[w8,0:3], z0.b, z0.b[3]
        ]
        for word in words:
            cpu = ARM64CPU()
            cpu.mem.load(0x10000, struct.pack("<I", word))
            cpu.pc = 0x10000
            with self.assertRaises(UnsupportedInstruction,
                                   msg=hex(word)):
                cpu.step()


class IDRegisterTest(unittest.TestCase):
    def test_advertised_crypto_and_sme2_fields(self):
        # mrs x0, id_aa64zfr0_el1 ; mrs x1, id_aa64smfr0_el1
        cpu = run_words([0xD5380480, 0xD53804A1, RET])
        zfr0, smfr0 = cpu.x[0], cpu.x[1]
        self.assertEqual(zfr0 & 0xF, 1)            # SVEver: SVE2
        self.assertEqual((zfr0 >> 4) & 0xF, 1)     # AES
        self.assertEqual((zfr0 >> 8) & 0xF, 0)     # BitPerm: no
        self.assertEqual((zfr0 >> 32) & 0xF, 1)    # SHA3
        self.assertEqual((zfr0 >> 40) & 0xF, 1)    # SM4
        self.assertEqual((smfr0 >> 56) & 0xF, 1)   # SMEver: SME2
        self.assertEqual((smfr0 >> 60) & 1, 0)     # LUTv2: no
        self.assertEqual((smfr0 >> 42) & 1, 0)     # F16F16: not adv.
        self.assertEqual((smfr0 >> 48) & 1, 0)     # F64F64: not adv.


if __name__ == "__main__":
    unittest.main()
