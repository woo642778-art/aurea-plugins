"""Tests for SME2 LUTI2/LUTI4 (consecutive and strided),
LUTI6, LUTv2 quad-.b LUTI4 and MOVT, ZA FMLA/FMLS/ADD/FADD/
BFMLA/dot products, FP8 FDOT/FMLA/FMMLA/FMOPA, FP8 widening
and narrowing converts, FSCALE, SVE2 crypto + bit-permute +
multi-vector AES/PMULL, and NEON crypto (AES/PMULL/SHA1/
SHA256/SHA512/SHA3/SM3/SM4) in arm64_min.py
(fixed VL/SVL = 128 bits).

Encodings were verified against clang's integrated assembler
(--target=aarch64, +sve2+sme2+sve2-aes+sve2-bitperm+sve2-sha3
+sve2-sm4+sve-aes2+sme-f16f16+sme-f64f64+sme-b16b16
+sme-i16i64+crypto, +sha3+sm4, +sme2p1+sme2p3+sme-lutv2 and
+fp8dot4+fp8dot2+sme-f8f16+sme-f8f32, +fp8+fp8fma+f8f16mm
+f8f32mm+ssve-fp8fma); representative literal
words are asserted below so the test encoders cannot drift
from the assembler forms.  Semantics are checked against
independent references written in this file: FIPS-197 AES,
GB/T 32907 SM4 and GB/T 32905 SM3 known-answer vectors driven
through the interpreter instructions, full SHA-1/SHA-256/
SHA-512 hashes driven through the NEON instructions and
compared with hashlib (SHA-512 constants derived from prime
roots), formula references for the SHA3/PMULL/bit-permute/dot
operations, the architectural LUTI segment formula, and
exact-rational FMA/FP8-dot with a binary-search rounding
reference (not the interpreter's rounding code).
"""
import hashlib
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

# ------------------------------------------------- new encoders (slice I)
def bitperm(op, size_code, zd, zn, zm):
    field = {"bext": 44, "bdep": 45, "bgrp": 46}[op]
    return (0x45000000 | size_code << 22 | zm << 16 | field << 10
            | zn << 5 | zd)


def multi_aes(nreg, inverse, mix, index, zdn, zm):
    return (0x45000000 | 1 << 21 | index << 19
            | (1 if nreg == 4 else 0) << 18
            | (3 if mix else 2) << 16
            | (59 if inverse else 58) << 10 | zm << 5 | zdn)


def multi_pmull(pmlal, zdn, zn, zm):
    return (0x45000000 | 1 << 21 | zm << 16
            | (63 if pmlal else 62) << 10 | zn << 5 | zdn)


# ZA ops sharing the FMLA operand forms.  sign_bits for dot:
# 0 sdot, 2 udot, 3 sudot, 1 usdot (bits4-3).
def za_single(op, esize, nreg, wv, off, zn, zm, extra=0):
    word = (0xC1000000 | 1 << 21 | (1 if nreg == 4 else 0) << 20
            | zm << 16 | (wv - 8) << 13 | zn << 5 | off)
    if op in ("fmla", "bfmla"):
        word |= (1 if op == "bfmla" else 0) << 22 | 7 << 10 \
            | extra << 3
    elif op == "add":
        word |= (1 if esize == 64 else 0) << 22 | 6 << 10 | 1 << 4
    else:                                      # dot
        word |= (1 if esize == 64 else 0) << 22 | 5 << 10 \
            | extra << 3
    return word


def za_multiple(op, esize, nreg, wv, off, zn, zm, extra=0):
    word = 0xC1000000 | 1 << 23 | 1 << 21 | (wv - 8) << 13 | off
    if op in ("fmla", "bfmla"):
        word |= (1 if op == "bfmla" else 0) << 22 | 4 << 10 \
            | 1 << 3 | extra << 4
    elif op == "add":
        word |= (1 if esize == 64 else 0) << 22 | 6 << 10 | 1 << 4
    else:                                      # dot
        word |= (1 if esize == 64 else 0) << 22 | 5 << 10 \
            | extra << 3
    if nreg == 2:
        word |= (zm // 2) << 17 | (zn // 2) << 6
    else:
        word |= (zm // 4) << 18 | 1 << 16 | (zn // 4) << 7
    return word


def za_indexed(op, esize, nreg, wv, off, zn, zm, index, extra=0):
    word = (0xC1000000 | 1 << 20 | zm << 16
            | (1 if nreg == 4 else 0) << 15 | (wv - 8) << 13 | off)
    if esize == 16:                            # fmla/bfmla .h
        word |= 1 << 12 | (index >> 1) << 10 | (index & 1) << 3 \
            | extra << 4 | (1 if op == "bfmla" else 0) << 5
    elif esize == 32:
        word |= 2 << 21 | index << 10
        if op == "dot":
            word |= 1 << 12 | 1 << 5 | extra << 3
        else:
            word |= extra << 4
    else:                                      # .d
        word |= 6 << 21 | index << 10
        if op == "dot":
            word |= 1 << 3 | extra << 4        # extra = unsigned
        else:
            word |= extra << 4
    word |= (zn // 2) << 6 if nreg == 2 else (zn // 4) << 7
    return word


def za_fadd(esize, nreg, wv, off, zn):
    word = (0xC1000000 | 1 << 23 | 1 << 21 | (wv - 8) << 13
            | 7 << 10 | off)
    if esize == 64:
        word |= 1 << 22
    elif esize == 16:
        word |= 1 << 18
    if nreg == 2:
        word |= (zn // 2) << 6
    else:
        word |= 1 << 16 | (zn // 4) << 7
    return word


def neon_aes(op, rd, rn):
    return 0x4E280800 | op << 12 | rn << 5 | rd


def neon_pmull(q_bit, rd, rn, rm):
    return 0x0EE0E000 | q_bit << 30 | rm << 16 | rn << 5 | rd


def sha_three(op, rd, rn, rm):
    return 0x5E000000 | rm << 16 | op << 12 | rn << 5 | rd


def sha_two(op, rd, rn):
    return 0x5E280800 | op << 12 | rn << 5 | rd


# NEON 0xCE crypto space: SHA512 / SHA3 / SM3 / SM4
def ce_three(opcode, rd, rn, rm):
    return 0xCE600000 | rm << 16 | opcode << 10 | rn << 5 | rd


def ce_two(opcode, rd, rn):
    return 0xCEC00000 | opcode << 10 | rn << 5 | rd


def ce_four(group, rd, rn, rm, ra):
    return 0xCE000000 | group << 21 | rm << 16 | ra << 10 \
        | rn << 5 | rd


def neon_xar(rd, rn, rm, imm):
    return 0xCE800000 | rm << 16 | imm << 10 | rn << 5 | rd


def sm3tt(kind, rd, rn, rm, imm):
    return 0xCE400000 | rm << 16 | 2 << 14 | imm << 12 \
        | kind << 10 | rn << 5 | rd


def luti_strided(isize, nreg, size_code, seg, zn, zd):
    kind = 6 if isize == 4 else 7
    if nreg == 2:
        seg_field = (seg << 1) | (9 if isize == 4 else 1)
    else:
        seg_field = (seg << 2) | (10 if isize == 4 else 2)
    return (0xC0000000 | 4 << 21 | kind << 18 | seg_field << 14
            | size_code << 12 | zn << 5 | zd)


def luti6_single(zd, zn):
    return 0xC0C84000 | zn << 5 | zd


def luti6_quad(strided, zd, zn_first):
    kind = 6 if strided else 2
    return (0xC0000000 | 4 << 21 | kind << 18 | 8 << 14
            | (zn_first << 2) << 5 | zd)


def lutv2_luti4_quad(strided, zd, zn):
    kind = 6 if strided else 2
    return (0xC0000000 | 4 << 21 | kind << 18 | 12 << 14
            | zn << 5 | zd)


# FP8 FDOT encoders
def neon_fdot(q_bit, esize, rd, rn, rm):
    size = 0 if esize == 32 else 1
    return (q_bit << 30 | 0x0E00FC00 | size << 22 | rm << 16
            | rn << 5 | rd)


def neon_fdot_by(q_bit, esize, rd, rn, rm, index):
    size = 0 if esize == 32 else 1
    word = q_bit << 30 | 0x0F000000 | size << 22 | rn << 5 | rd
    if esize == 32:
        word |= (index & 1) << 21 | ((rm >> 4) & 1) << 20 \
            | (rm & 0xF) << 16 | (index >> 1) << 11
    else:
        word |= ((index >> 1) & 1) << 21 | (index & 1) << 20 \
            | (rm & 0xF) << 16 | (index >> 2) << 11
    return word


def sve_fdot(esize, rd, rn, rm):
    return (0x64000000 | (3 if esize == 32 else 1) << 21
            | rm << 16 | 0b100001 << 10 | rn << 5 | rd)


def sve_fdot_indexed(esize, rd, rn, rm, index):
    word = 0x64000000 | (3 if esize == 32 else 1) << 21 \
        | rm << 16 | rn << 5 | rd
    if esize == 32:
        word |= index << 19 | 0b010001 << 10
    else:
        word |= (index >> 1) << 19 | (0b010001 | (index & 1) << 1) << 10
    return word


def za_fdot_single(esize, nreg, wv, off, zn, zm):
    return (0xC1000000 | 1 << 21 | (1 if nreg == 4 else 0) << 20
            | zm << 16 | (wv - 8) << 13 | 4 << 10 | zn << 5
            | (3 if esize == 32 else 1) << 3 | off)


def za_fdot_multiple(esize, nreg, wv, off, zn, zm):
    word = (0xC1000000 | 1 << 23 | 1 << 21 | (wv - 8) << 13
            | 4 << 10 | (zn + 1) << 5
            | (1 if esize == 32 else 0) << 4 | off)
    if nreg == 2:
        word |= (zm // 2) << 17
    else:
        word |= (zm // 4) << 18 | 1 << 16
    return word


def za_fdot_indexed(esize, nreg, wv, off, zn, zm, index):
    word = (0xC1000000 | 1 << 20 | zm << 16
            | (1 if nreg == 4 else 0) << 15 | (wv - 8) << 13 | off)
    if esize == 32:
        word |= 2 << 21 | index << 10
        if nreg == 2:
            word |= (zn + 1) << 5 | 3 << 3
        else:
            word |= zn << 5 | 1 << 3
    else:
        word |= (index >> 1) << 10 | (index & 1) << 3
        if nreg == 2:
            word |= 6 << 21 | (zn + 1) << 5
        else:
            word |= 1 << 12 | (zn + 2) << 5
    return word



# --------------------------------------- FP8 convert/FMLA encoders
def neon_fp8_cvt(variant, q_bit, rd, rn):
    # variant bits23-21: 1 F1, 3 F2, 5 BF1, 7 BF2 (CVTL/CVTL2)
    return q_bit << 30 | 0x2E017800 | variant << 21 | rn << 5 | rd


def neon_fcvtn(q_bit, rd, rn, rm):
    return q_bit << 30 | 0x0E00F400 | rm << 16 | rn << 5 | rd


def neon_fmlal(top, rd, rn, rm):
    return top << 30 | 0x0EC0FC00 | rm << 16 | rn << 5 | rd


def neon_fmlal_by(top, rd, rn, rm, index):
    return (top << 30 | 0x0FC00000 | (index & 7) << 19 | rm << 16
            | (index >> 3) << 11 | rn << 5 | rd)


def neon_fmlall(offset, rd, rn, rm):
    return ((offset >> 1) << 30 | 0x0E00C400 | (offset & 1) << 22
            | rm << 16 | rn << 5 | rd)


def neon_fmlall_by(offset, rd, rn, rm, index):
    return ((offset >> 1) << 30 | 0x2F008000 | (offset & 1) << 22
            | (index & 7) << 19 | rm << 16 | (index >> 3) << 11
            | rn << 5 | rd)


def neon_fmmla(esize, rd, rn, rm):
    return (0x6E00EC00 | (1 << 23 if esize == 32 else 0)
            | rm << 16 | rn << 5 | rd)


def neon_fscale(esize, q_bit, rd, rn, rm):
    if esize == 16:
        return q_bit << 30 | 0x2EC03C00 | rm << 16 | rn << 5 | rd
    if esize == 32:
        return q_bit << 30 | 0x2EA0FC00 | rm << 16 | rn << 5 | rd
    return 1 << 30 | 0x2EE0FC00 | rm << 16 | rn << 5 | rd


def sve_fmlal(top, rd, rn, rm):
    return 0x64A08800 | top << 12 | rm << 16 | rn << 5 | rd


def sve_fmlall(offset, rd, rn, rm):
    return 0x64208800 | offset << 12 | rm << 16 | rn << 5 | rd


def sve_fmmla(esize, rd, rn, rm):
    return (0x6420E000 | (0 if esize == 32 else 1 << 22)
            | rm << 16 | rn << 5 | rd)


def sve_fmlal_indexed(top, rd, rn, rm, index):
    return (0x64205000 | top << 23 | (index >> 2) << 19 | rm << 16
            | (index & 3) << 10 | rn << 5 | rd)


def sve_fmlall_indexed(offset, rd, rn, rm, index):
    return (0x6420C000 | offset << 22 | (index >> 2) << 19
            | rm << 16 | (index & 3) << 10 | rn << 5 | rd)


def sve_fp8_cvt(variant, odd, rd, rn):
    # variant bits11-10: 0 F1, 1 F2, 2 BF1, 3 BF2; odd = CVTLT
    return 0x65083000 | odd << 16 | variant << 10 | rn << 5 | rd


def sve_fcvtn_h(rd, rn):
    return 0x650A3000 | rn << 5 | rd


def sve_fscale(esize, pg, rd, rn):
    size = {16: 1, 32: 2, 64: 3}[esize]
    return 0x65098000 | size << 22 | pg << 10 | rn << 5 | rd


def sme_fp8_cvt(is_src2, bf16, cvtl, zd, rn):
    return (0xC126E000 | is_src2 << 23 | bf16 << 22 | rn << 5
            | (zd // 2) << 1 | cvtl)


def sme_fcvt_h(rd, rn):
    return 0xC124E000 | rn << 5 | rd


def sme_fcvt_s(interleaved, rd, rn):
    return 0xC134E000 | rn << 5 | interleaved << 5 | rd


def sme_fscale(esize, count, zd, zm):
    size = {16: 1, 32: 2, 64: 3}[esize]
    return (0xC120A180 | size << 22 | zm << 16
            | (1 << 11 if count == 4 else 0) | zd)


def movt_zt(offset, zt):
    return 0xC04F03E0 | offset << 12 | zt


def fmopa_fp8(esize, tile, pn, pm, zn, zm):
    return (0x80A12000 | zm << 16 | pm << 13 | pn << 10 | zn << 5
            | (8 if esize == 16 else 0) | tile)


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
            (bitperm("bdep", 0, 0, 1, 2), 0x4502B420),
            (bitperm("bdep", 3, 0, 1, 2), 0x45C2B420),
            (bitperm("bext", 0, 3, 4, 5), 0x4505B083),
            (bitperm("bgrp", 3, 6, 7, 8), 0x45C8B8E6),
            (multi_aes(2, False, True, 0, 0, 2), 0x4523E840),
            (multi_aes(2, False, True, 3, 0, 2), 0x453BE840),
            (multi_aes(4, True, True, 0, 8, 31), 0x4527EFE8),
            (multi_aes(2, False, False, 1, 0, 2), 0x452AE840),
            (multi_aes(4, True, False, 0, 0, 4), 0x4526EC80),
            (multi_pmull(False, 0, 2, 3), 0x4523F840),
            (multi_pmull(True, 4, 6, 7), 0x4527FCC4),
            (za_multiple("add", 32, 2, 8, 0, 0, 2), 0xC1A21810),
            (za_single("add", 32, 2, 8, 0, 0, 2), 0xC1221810),
            (za_multiple("add", 64, 4, 11, 7, 28, 24), 0xC1F97B97),
            (za_fadd(32, 2, 8, 0, 0), 0xC1A01C00),
            (za_fadd(16, 4, 8, 0, 4), 0xC1A51C80),
            (za_fadd(64, 4, 10, 5, 4), 0xC1E15C85),
            (za_single("bfmla", 16, 2, 8, 0, 0, 2), 0xC1621C00),
            (za_multiple("bfmla", 16, 2, 8, 0, 0, 2), 0xC1E21008),
            (za_indexed("bfmla", 16, 2, 8, 0, 0, 2, 1), 0xC1121028),
            (za_indexed("bfmla", 16, 4, 9, 1, 4, 8, 7, 1),
             0xC118BCB9),
            (za_single("dot", 32, 2, 8, 0, 0, 2, 0), 0xC1221400),
            (za_multiple("dot", 32, 2, 8, 0, 0, 2, 0), 0xC1A21400),
            (za_indexed("dot", 32, 2, 8, 0, 0, 2, 1, 0), 0xC1521420),
            (za_indexed("dot", 64, 4, 8, 0, 0, 4, 1, 1), 0xC1D48418),
            (za_indexed("dot", 32, 4, 9, 3, 4, 8, 2, 3), 0xC158B8BB),
            (neon_aes(4, 0, 1), 0x4E284820),
            (neon_aes(7, 0, 1), 0x4E287820),
            (neon_pmull(0, 0, 1, 2), 0x0EE2E020),
            (neon_pmull(1, 0, 1, 2), 0x4EE2E020),
            (sha_three(0, 0, 1, 2), 0x5E020020),
            (sha_three(2, 0, 1, 2), 0x5E022020),
            (sha_three(3, 0, 1, 2), 0x5E023020),
            (sha_three(4, 0, 1, 2), 0x5E024020),
            (sha_three(6, 0, 1, 2), 0x5E026020),
            (sha_two(0, 0, 1), 0x5E280820),
            (sha_two(1, 0, 1), 0x5E281820),
            (sha_two(2, 0, 1), 0x5E282820),
            # NEON SHA512/SHA3/SM3/SM4 (+sha3+sm4)
            (ce_three(32, 0, 1, 2), 0xCE628020),    # sha512h
            (ce_three(33, 0, 1, 2), 0xCE628420),    # sha512h2
            (ce_three(34, 0, 1, 2), 0xCE628820),    # sha512su1
            (ce_three(35, 0, 1, 2), 0xCE628C20),    # rax1
            (ce_three(48, 0, 1, 2), 0xCE62C020),    # sm3partw1
            (ce_three(49, 0, 1, 2), 0xCE62C420),    # sm3partw2
            (ce_three(50, 0, 1, 2), 0xCE62C820),    # sm4ekey
            (ce_two(32, 0, 1), 0xCEC08020),         # sha512su0
            (ce_two(33, 0, 1), 0xCEC08420),         # sm4e
            (ce_four(0, 0, 1, 2, 3), 0xCE020C20),   # eor3
            (ce_four(1, 0, 1, 2, 3), 0xCE220C20),   # bcax
            (ce_four(2, 0, 1, 2, 3), 0xCE420C20),   # sm3ss1
            (neon_xar(0, 1, 2, 5), 0xCE821420),
            (sm3tt(0, 0, 1, 2, 0), 0xCE428020),     # sm3tt1a
            (sm3tt(0, 0, 1, 2, 3), 0xCE42B020),
            (sm3tt(1, 0, 1, 2, 1), 0xCE429420),     # sm3tt1b
            (sm3tt(2, 0, 1, 2, 2), 0xCE42A820),     # sm3tt2a
            (sm3tt(3, 0, 1, 2, 3), 0xCE42BC20),     # sm3tt2b
            # strided LUTI / LUTI6 / LUTv2 (+sme2p1+sme2p3+sme-lutv2)
            (luti_strided(2, 2, 0, 0, 8, 0), 0xC09C4100),
            (luti_strided(4, 2, 0, 0, 8, 0), 0xC09A4100),
            (luti_strided(2, 2, 1, 1, 8, 0), 0xC09CD100),
            (luti_strided(4, 2, 1, 1, 8, 0), 0xC09AD100),
            (luti_strided(2, 4, 0, 0, 8, 0), 0xC09C8100),
            (luti_strided(2, 4, 1, 1, 8, 0), 0xC09D9100),
            (luti_strided(4, 4, 1, 1, 8, 0), 0xC09B9100),
            (luti6_single(0, 8), 0xC0C84100),
            (luti6_single(3, 31), 0xC0C843E3),
            (luti6_quad(False, 0, 2), 0xC08A0100),
            (luti6_quad(False, 4, 5), 0xC08A0284),
            (luti6_quad(False, 16, 2), 0xC08A0110),
            (luti6_quad(True, 0, 2), 0xC09A0100),
            (luti6_quad(True, 16, 2), 0xC09A0110),
            (lutv2_luti4_quad(False, 0, 0), 0xC08B0000),
            (lutv2_luti4_quad(True, 0, 0), 0xC09B0000),
            (lutv2_luti4_quad(True, 16, 30), 0xC09B03D0),
            # FP8 FDOT (+fp8dot4+fp8dot2+sve2 / +sme-f8f16+sme-f8f32)
            (neon_fdot(1, 32, 0, 1, 2), 0x4E02FC20),
            (neon_fdot(0, 32, 0, 1, 2), 0x0E02FC20),
            (neon_fdot(1, 16, 0, 1, 2), 0x4E42FC20),
            (neon_fdot(0, 16, 3, 5, 7), 0x0E47FCA3),
            (neon_fdot_by(1, 32, 0, 1, 2, 1), 0x4F220020),
            (neon_fdot_by(1, 32, 3, 5, 23, 2), 0x4F1708A3),
            (neon_fdot_by(0, 32, 3, 5, 23, 3), 0x0F3708A3),
            (neon_fdot_by(1, 16, 0, 1, 2, 1), 0x4F520020),
            (neon_fdot_by(1, 16, 3, 5, 7, 5), 0x4F5708A3),
            (neon_fdot_by(0, 16, 3, 5, 7, 7), 0x0F7708A3),
            (sve_fdot(32, 0, 1, 2), 0x64628420),
            (sve_fdot(16, 0, 1, 2), 0x64228420),
            (sve_fdot(32, 3, 5, 7), 0x646784A3),
            (sve_fdot_indexed(32, 0, 1, 2, 1), 0x646A4420),
            (sve_fdot_indexed(32, 3, 5, 7, 2), 0x647744A3),
            (sve_fdot_indexed(16, 0, 1, 2, 1), 0x64224C20),
            (sve_fdot_indexed(16, 3, 5, 7, 5), 0x64374CA3),
            (sve_fdot_indexed(16, 0, 1, 7, 7), 0x643F4C20),
            (za_fdot_single(32, 2, 8, 0, 0, 2), 0xC1221018),
            (za_fdot_single(32, 4, 8, 0, 0, 2), 0xC1321018),
            (za_fdot_single(16, 2, 8, 0, 0, 2), 0xC1221008),
            (za_fdot_single(32, 2, 9, 3, 4, 6), 0xC126309B),
            (za_fdot_multiple(32, 2, 8, 0, 0, 2), 0xC1A21030),
            (za_fdot_multiple(16, 2, 8, 0, 0, 2), 0xC1A21020),
            (za_fdot_multiple(32, 4, 9, 3, 4, 8), 0xC1A930B3),
            (za_fdot_multiple(16, 4, 9, 3, 4, 8), 0xC1A930A3),
            (za_fdot_indexed(32, 2, 8, 0, 0, 2, 0), 0xC1520038),
            (za_fdot_indexed(32, 4, 8, 0, 0, 2, 0), 0xC1528008),
            (za_fdot_indexed(32, 2, 9, 3, 4, 6, 1), 0xC15624BB),
            (za_fdot_indexed(32, 4, 9, 3, 4, 6, 2), 0xC156A88B),
            (za_fdot_indexed(16, 2, 8, 0, 0, 2, 0), 0xC1D20020),
            (za_fdot_indexed(16, 4, 8, 0, 0, 2, 0), 0xC1129040),
            (za_fdot_indexed(16, 2, 9, 3, 4, 6, 7), 0xC1D62CAB),
            (za_fdot_indexed(16, 4, 9, 3, 4, 6, 5), 0xC116B8CB),
            # FP8 converts/FMLA/FMMLA/FSCALE/MOVT/FMOPA
            # (+fp8+fp8fma+f8f16mm+f8f32mm+ssve-fp8fma+sme-lutv2)
            (neon_fp8_cvt(1, 0, 0, 1), 0x2E217820),
            (neon_fp8_cvt(3, 0, 0, 1), 0x2E617820),
            (neon_fp8_cvt(5, 0, 0, 1), 0x2EA17820),
            (neon_fp8_cvt(7, 1, 0, 1), 0x6EE17820),
            (neon_fp8_cvt(1, 0, 3, 5), 0x2E2178A3),
            (neon_fcvtn(0, 0, 1, 2), 0x0E02F420),
            (neon_fcvtn(1, 3, 5, 7), 0x4E07F4A3),
            (neon_fmlal(0, 0, 1, 2), 0x0EC2FC20),
            (neon_fmlal(1, 0, 1, 2), 0x4EC2FC20),
            (neon_fmlal_by(0, 0, 1, 2, 3), 0x0FDA0020),
            (neon_fmlal_by(1, 3, 5, 7, 9), 0x4FCF08A3),
            (neon_fmlal_by(0, 0, 1, 2, 15), 0x0FFA0820),
            (neon_fmlall(0, 0, 1, 2), 0x0E02C420),
            (neon_fmlall(1, 0, 1, 2), 0x0E42C420),
            (neon_fmlall(2, 0, 1, 2), 0x4E02C420),
            (neon_fmlall(3, 0, 1, 2), 0x4E42C420),
            (neon_fmlall_by(0, 0, 1, 2, 3), 0x2F1A8020),
            (neon_fmlall_by(1, 0, 1, 2, 3), 0x2F5A8020),
            (neon_fmlall_by(2, 0, 1, 2, 3), 0x6F1A8020),
            (neon_fmlall_by(3, 0, 1, 2, 15), 0x6F7A8820),
            (neon_fmmla(32, 0, 1, 2), 0x6E82EC20),
            (neon_fmmla(16, 0, 1, 2), 0x6E02EC20),
            (neon_fmmla(32, 3, 5, 7), 0x6E87ECA3),
            (neon_fscale(16, 0, 0, 1, 2), 0x2EC23C20),
            (neon_fscale(16, 1, 0, 1, 2), 0x6EC23C20),
            (neon_fscale(32, 0, 0, 1, 2), 0x2EA2FC20),
            (neon_fscale(32, 1, 0, 1, 2), 0x6EA2FC20),
            (neon_fscale(64, 1, 0, 1, 2), 0x6EE2FC20),
            (sve_fmlal(0, 0, 1, 2), 0x64A28820),
            (sve_fmlal(1, 0, 1, 2), 0x64A29820),
            (sve_fmlall(0, 3, 5, 7), 0x642788A3),
            (sve_fmlall(1, 0, 1, 2), 0x64229820),
            (sve_fmlall(2, 0, 1, 2), 0x6422A820),
            (sve_fmlall(3, 0, 1, 2), 0x6422B820),
            (sve_fmmla(32, 0, 1, 2), 0x6422E020),
            (sve_fmmla(16, 3, 5, 7), 0x6467E0A3),
            (sve_fmlal_indexed(0, 0, 1, 2, 3), 0x64225C20),
            (sve_fmlal_indexed(1, 0, 1, 2, 15), 0x64BA5C20),
            (sve_fmlall_indexed(0, 0, 1, 2, 3), 0x6422CC20),
            (sve_fmlall_indexed(1, 0, 1, 2, 3), 0x6462CC20),
            (sve_fmlall_indexed(2, 0, 1, 2, 3), 0x64A2CC20),
            (sve_fmlall_indexed(3, 0, 1, 7, 15), 0x64FFCC20),
            (sve_fp8_cvt(0, 0, 0, 1), 0x65083020),
            (sve_fp8_cvt(1, 0, 0, 1), 0x65083420),
            (sve_fp8_cvt(2, 0, 0, 1), 0x65083820),
            (sve_fp8_cvt(3, 1, 0, 1), 0x65093C20),
            (sve_fcvtn_h(0, 2), 0x650A3040),
            (sve_fcvtn_h(5, 4), 0x650A3085),
            (sve_fscale(16, 0, 0, 2), 0x65498040),
            (sve_fscale(32, 2, 3, 7), 0x658988E3),
            (sve_fscale(64, 0, 0, 2), 0x65C98040),
            (sme_fp8_cvt(0, 0, 0, 0, 2), 0xC126E040),
            (sme_fp8_cvt(1, 0, 0, 0, 2), 0xC1A6E040),
            (sme_fp8_cvt(0, 1, 0, 0, 2), 0xC166E040),
            (sme_fp8_cvt(1, 1, 1, 30, 5), 0xC1E6E0BF),
            (sme_fcvt_h(0, 2), 0xC124E040),
            (sme_fcvt_h(3, 4), 0xC124E083),
            (sme_fcvt_s(0, 0, 4), 0xC134E080),
            (sme_fcvt_s(1, 3, 4), 0xC134E0A3),
            (sme_fscale(16, 2, 0, 2), 0xC162A180),
            (sme_fscale(32, 2, 2, 5), 0xC1A5A182),
            (sme_fscale(32, 4, 4, 5), 0xC1A5A984),
            (sme_fscale(64, 2, 4, 6), 0xC1E6A184),
            (movt_zt(0, 0), 0xC04F03E0),
            (movt_zt(0, 31), 0xC04F03FF),
            (movt_zt(3, 5), 0xC04F33E5),
            (fmopa_fp8(32, 0, 0, 1, 0, 1), 0x80A12000),
            (fmopa_fp8(32, 1, 2, 3, 4, 5), 0x80A56881),
            (fmopa_fp8(16, 1, 2, 3, 4, 5), 0x80A56889),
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


class BitPermuteTest(unittest.TestCase):
    def reference(self, op, value, mask, esize):
        ones = [p for p in range(esize) if (mask >> p) & 1]
        zeros = [p for p in range(esize) if not (mask >> p) & 1]
        if op == "bdep":
            result = 0
            for bit, pos in enumerate(ones):
                result |= ((value >> bit) & 1) << pos
            return result
        low = sum(((value >> pos) & 1) << bit
                  for bit, pos in enumerate(ones))
        if op == "bext":
            return low
        high = sum(((value >> pos) & 1) << bit
                   for bit, pos in enumerate(zeros))
        return low | (high << len(ones))

    def test_all_sizes_random(self):
        rng = random.Random(23)
        for size_code, esize in enumerate((8, 16, 32, 64)):
            for op in ("bdep", "bext", "bgrp"):
                for _ in range(40):
                    a, m = rng.getrandbits(128), rng.getrandbits(128)
                    cpu = run_words(
                        [bitperm(op, size_code, 0, 1, 2), RET],
                        lambda c, a=a, m=m: (
                            c.z.__setitem__(1, a),
                            c.z.__setitem__(2, m)))
                    want = pack([self.reference(op, x, y, esize)
                                 for x, y in zip(lanes(a, esize),
                                                 lanes(m, esize))],
                                esize)
                    self.assertEqual(cpu.z[0], want, (op, esize))

    def test_edge_masks_and_inverse(self):
        rng = random.Random(29)
        for esize in (8, 64):
            size_code = {8: 0, 64: 3}[esize]
            full = (1 << esize) - 1
            for mask_lane in (0, full, 0xAA & full, 0x55 & full):
                a = rng.getrandbits(128)
                m = pack([mask_lane] * (128 // esize), esize)
                for op in ("bdep", "bext", "bgrp"):
                    cpu = run_words(
                        [bitperm(op, size_code, 0, 1, 2), RET],
                        lambda c, a=a, m=m: (
                            c.z.__setitem__(1, a),
                            c.z.__setitem__(2, m)))
                    want = pack([self.reference(op, x, mask_lane,
                                                 esize)
                                 for x in lanes(a, esize)], esize)
                    self.assertEqual(cpu.z[0], want, (op, esize,
                                                       mask_lane))
        # bext(bdep(x, m), m) keeps exactly the low popcount bits
        for _ in range(50):
            x, m = rng.getrandbits(128), rng.getrandbits(128)
            cpu = run_words(
                [bitperm("bdep", 3, 0, 1, 2),
                 bitperm("bext", 3, 3, 0, 2), RET],
                lambda c, x=x, m=m: (c.z.__setitem__(1, x),
                                     c.z.__setitem__(2, m)))
            want = pack([x_lane & ((1 << bin(m_lane).count("1")) - 1)
                         for x_lane, m_lane in zip(lanes(x, 64),
                                                   lanes(m, 64))], 64)
            self.assertEqual(cpu.z[3], want)


def aes_reference_encrypt(key, block):
    """Pure-Python AES-128 from the FIPS-197 definitions above;
    anchored against the known-answer vector in the test."""
    rks = aes_round_keys(key)
    state = [a ^ b for a, b in zip(block, rks[0])]
    for r in range(1, 11):
        state = [_AES_SBOX[b] for b in state]
        state = [state[((col + row) % 4) * 4 + row]
                 for col in range(4) for row in range(4)]
        if r < 10:
            mixed = []
            for col in range(4):
                c = state[col * 4:col * 4 + 4]
                mixed += [
                    _gf_mul(c[0], 2) ^ _gf_mul(c[1], 3) ^ c[2] ^ c[3],
                    c[0] ^ _gf_mul(c[1], 2) ^ _gf_mul(c[2], 3) ^ c[3],
                    c[0] ^ c[1] ^ _gf_mul(c[2], 2) ^ _gf_mul(c[3], 3),
                    _gf_mul(c[0], 3) ^ c[1] ^ c[2] ^ _gf_mul(c[3], 2)]
            state = mixed
        state = [a ^ b for a, b in zip(state, rks[r])]
    return bytes(state)


class MultiVectorAESTest(unittest.TestCase):
    def test_parallel_encrypt_decrypt_known_answer(self):
        key = AESTest.KEY
        self.assertEqual(
            aes_reference_encrypt(key, AESTest.PT), AESTest.CT)
        rng = random.Random(31)
        blocks = [AESTest.PT] + [bytes(rng.randrange(256)
                                       for _ in range(16))
                                 for _ in range(3)]
        rks = aes_round_keys(key)
        for nreg in (2, 4):
            states = blocks[:nreg]
            for r in range(10):
                mix = r < 9
                cpu = run_words(
                    [multi_aes(nreg, False, mix, 0, 0, 8), RET],
                    lambda c, s=states, k=rks[r]: (
                        [c.z.__setitem__(
                            i, int.from_bytes(s[i], "little"))
                         for i in range(nreg)],
                        c.z.__setitem__(
                            8, int.from_bytes(k, "little"))))
                states = [cpu.z[i].to_bytes(16, "little")
                          for i in range(nreg)]
            states = [bytes(a ^ b for a, b in zip(s, rks[10]))
                      for s in states]
            self.assertEqual(
                states,
                [aes_reference_encrypt(key, b) for b in blocks[:nreg]])
            # decrypt in the equivalent-inverse-cipher form
            # AESDIMC is designed for: t_r = InvMixColumns(s_r)
            # for the encryption states s_r, with
            # t_{r-1} = AESDIMC(t_r, 0) ^ InvMixColumns(rk[r-1])
            def imc(data):
                cpu = run_words(
                    [aesimc(0), RET],
                    lambda c: c.z.__setitem__(
                        0, int.from_bytes(data, "little")))
                return cpu.z[0].to_bytes(16, "little")

            def multi(inverse, mix, key, states):
                cpu = run_words(
                    [multi_aes(nreg, inverse, mix, 0, 0, 8), RET],
                    lambda c, s=states, k=key: (
                        [c.z.__setitem__(
                            i, int.from_bytes(s[i], "little"))
                         for i in range(nreg)],
                        c.z.__setitem__(
                            8, int.from_bytes(k, "little"))))
                return [cpu.z[i].to_bytes(16, "little")
                        for i in range(nreg)]
            states = multi(True, False, rks[10], states)
            states = [imc(bytes(a ^ b for a, b in zip(s, rks[9])))
                      for s in states]          # t_9
            for r in range(9, 1, -1):
                states = multi(True, True, bytes(16), states)
                states = [bytes(a ^ b for a, b in zip(s, imc(rks[r - 1])))
                          for s in states]      # t_{r-1}
            states = multi(True, False, bytes(16), states)
            states = [bytes(a ^ b for a, b in zip(s, rks[0]))
                      for s in states]
            self.assertEqual(states, blocks[:nreg])

    def test_index_forced_zero_at_vl128_and_overlap(self):
        rng = random.Random(37)
        states = [rng.getrandbits(128) for _ in range(4)]
        key = rng.getrandbits(128)
        results = []
        for index in (0, 1, 2, 3):
            cpu = run_words(
                [multi_aes(4, False, True, index, 0, 8), RET],
                lambda c: ([c.z.__setitem__(i, states[i])
                            for i in range(4)],
                           c.z.__setitem__(8, key)))
            results.append([cpu.z[i] for i in range(4)])
        for other in results[1:]:
            self.assertEqual(other, results[0])
        # round-key register inside the destination group is
        # snapshotted before any vector is written
        cpu = run_words(
            [multi_aes(2, False, True, 0, 0, 1), RET],
            lambda c: (c.z.__setitem__(0, states[0]),
                       c.z.__setitem__(1, states[1])))
        cpu_ref = run_words(
            [multi_aes(2, False, True, 0, 0, 8), RET],
            lambda c: (c.z.__setitem__(0, states[0]),
                       c.z.__setitem__(1, states[1]),
                       c.z.__setitem__(8, states[1])))
        self.assertEqual([cpu.z[0], cpu.z[1]],
                         [cpu_ref.z[0], cpu_ref.z[1]])

    def test_multi_pmull_pmlal_random(self):
        rng = random.Random(41)

        def carryless(a, b):
            result = 0
            while b:
                if b & 1:
                    result ^= a
                a <<= 1
                b >>= 1
            return result & MASK128
        for pmlal in (False, True):
            for _ in range(50):
                a, b = rng.getrandbits(128), rng.getrandbits(128)
                acc = [rng.getrandbits(128) for _ in range(2)]
                cpu = run_words(
                    [multi_pmull(pmlal, 0, 2, 3), RET],
                    lambda c, a=a, b=b, acc=acc: (
                        c.z.__setitem__(0, acc[0]),
                        c.z.__setitem__(1, acc[1]),
                        c.z.__setitem__(2, a),
                        c.z.__setitem__(3, b)))
                want = [carryless(lanes(a, 64)[i], lanes(b, 64)[i])
                        for i in range(2)]
                if pmlal:
                    want = [want[i] ^ acc[i] for i in range(2)]
                self.assertEqual([cpu.z[0], cpu.z[1]], want)


def run_za(word, nreg, wv, zn_values, zm_values, acc_rows,
           wv_value=5):
    """zn group at z4.., zm group/single at z12.., acc_rows maps
    ZA byte row -> 16 bytes.  Returns the cpu."""
    def setup(cpu):
        cpu.set_x(wv, wv_value)
        for i, v in enumerate(zn_values):
            cpu.z[(4 + i) % 32] = v
        for i, v in enumerate(zm_values):
            cpu.z[(12 + i) % 32] = v
        for row, data in acc_rows.items():
            cpu.za[row * 16:(row + 1) * 16] = data
    return run_words([word, RET], setup)


def za_acc_rows(nreg, wv_value, off, acc_groups, esize):
    vstride = 16 // nreg
    vec = (wv_value + off) % vstride
    rows = {}
    for r in range(nreg):
        rows[vec + r * vstride] = pack(acc_groups[r],
                                       esize).to_bytes(16, "little")
    return rows, vec, vstride


class ZAAddFaddTest(unittest.TestCase):
    def test_add_all_forms_random(self):
        rng = random.Random(43)
        for form in ("single", "multiple"):
            for esize in (32, 64):
                for nreg in (2, 4):
                    elements = 128 // esize
                    zn = [rng.getrandbits(128) for _ in range(nreg)]
                    zm = [rng.getrandbits(128)
                          for _ in range(1 if form == "single"
                                         else nreg)]
                    acc = [[rng.getrandbits(esize)
                            for _ in range(elements)]
                           for _ in range(nreg)]
                    word = (za_single if form == "single"
                            else za_multiple)(
                                "add", esize, nreg, 9, 3, 4, 12)
                    rows, vec, vstride = za_acc_rows(nreg, 5, 3, acc,
                                                     esize)
                    cpu = run_za(word, nreg, 9, zn, zm, rows)
                    for r in range(nreg):
                        row = vec + r * vstride
                        got = lanes(int.from_bytes(
                            cpu.za[row * 16:(row + 1) * 16],
                            "little"), esize)
                        b = lanes(zm[0 if form == "single" else r],
                                  esize)
                        want = [(acc[r][e] + lanes(zn[r], esize)[e]
                                 + b[e]) & ((1 << esize) - 1)
                                for e in range(elements)]
                        self.assertEqual(got, want,
                                         (form, esize, nreg))

    def test_fadd_all_sizes_random_and_specials(self):
        rng = random.Random(47)
        for esize in (16, 32, 64):
            for nreg in (2, 4):
                elements = 128 // esize
                zn = [pack([fp_bits(rng.uniform(-4, 4), esize)
                            for _ in range(elements)], esize)
                      for _ in range(nreg)]
                acc = [[fp_bits(rng.uniform(-4, 4), esize)
                        for _ in range(elements)]
                       for _ in range(nreg)]
                word = za_fadd(esize, nreg, 9, 3, 4)
                rows, vec, vstride = za_acc_rows(nreg, 5, 3, acc,
                                                 esize)
                cpu = run_za(word, nreg, 9, zn, [], rows)
                one = fp_bits(1.0, esize)
                for r in range(nreg):
                    row = vec + r * vstride
                    got = lanes(int.from_bytes(
                        cpu.za[row * 16:(row + 1) * 16], "little"),
                        esize)
                    want = [fma_reference(acc[r][e],
                                          lanes(zn[r], esize)[e],
                                          one, esize, False)
                            for e in range(elements)]
                    self.assertEqual(got, want, (esize, nreg))
        # inf + -inf -> NaN; -0 + -0 -> -0; -0 + +0 -> +0
        esize = 32
        inf = fp_bits(float("inf"), esize)
        zero, neg_zero = fp_bits(0.0, esize), fp_bits(-0.0, esize)
        zn = [pack([inf, neg_zero, neg_zero, zero], esize)] * 2
        acc = [[inf | (1 << 31), neg_zero, zero, zero]] * 2
        rows, vec, vstride = za_acc_rows(2, 0, 0, acc, esize)
        cpu = run_za(za_fadd(esize, 2, 8, 0, 4), 2, 8, zn, [], rows,
                     wv_value=0)
        got = lanes(int.from_bytes(cpu.za[0:16], "little"), esize)
        self.assertEqual(got, [0x7FC00000, neg_zero, zero, zero])


def bf16_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0] >> 16


def bf16_fraction(bits):
    sign, exp, mant = bits >> 15, (bits >> 7) & 0xFF, bits & 0x7F
    if exp == 0:
        value = Fraction(mant, 1 << (126 + 7))
    else:
        value = Fraction(0x80 | mant, 0x80) * Fraction(2) ** (exp
                                                               - 127)
    return -value if sign else value


def bf16_round_reference(value):
    """Nearest-even BF16 rounding by binary search over the
    ordered positive bit patterns."""
    if value == 0:
        return 0
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    inf_bits = 0x7F80
    lo, hi = 0, inf_bits
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bf16_fraction(mid) <= magnitude:
            lo = mid
        else:
            hi = mid
    if hi == inf_bits:
        max_finite = bf16_fraction(inf_bits - 1)
        ulp = max_finite - bf16_fraction(inf_bits - 2)
        chosen = inf_bits if magnitude >= max_finite + ulp / 2 \
            else inf_bits - 1
    else:
        low_val, high_val = bf16_fraction(lo), bf16_fraction(hi)
        if magnitude - low_val < high_val - magnitude:
            chosen = lo
        elif magnitude - low_val > high_val - magnitude:
            chosen = hi
        else:
            chosen = lo if lo % 2 == 0 else hi
    return (sign << 15) | chosen


def bfmla_reference(acc, a, b, subtract):
    total = bf16_fraction(acc) + (-1 if subtract else 1) \
        * bf16_fraction(a) * bf16_fraction(b)
    if total == 0:
        return 0
    return bf16_round_reference(total)


class ZABFMLATest(unittest.TestCase):
    def test_all_forms_random(self):
        rng = random.Random(53)
        for form in ("single", "multiple", "indexed"):
            for nreg in (2, 4):
                for subtract in (0, 1):
                    zn = [pack([bf16_bits(rng.uniform(-4, 4))
                                for _ in range(8)], 16)
                          for _ in range(nreg)]
                    if form == "single":
                        zm = [pack([bf16_bits(rng.uniform(-4, 4))
                                    for _ in range(8)], 16)]
                        word = za_single("bfmla", 16, nreg, 9, 3, 4,
                                         12, subtract)
                        b_groups = [lanes(zm[0], 16)] * nreg
                    elif form == "multiple":
                        zm = [pack([bf16_bits(rng.uniform(-4, 4))
                                    for _ in range(8)], 16)
                              for _ in range(nreg)]
                        word = za_multiple("bfmla", 16, nreg, 9, 3,
                                           4, 12, subtract)
                        b_groups = [lanes(v, 16) for v in zm]
                    else:
                        index = rng.randrange(8)
                        zm = [pack([bf16_bits(rng.uniform(-4, 4))
                                    for _ in range(8)], 16)]
                        word = za_indexed("bfmla", 16, nreg, 9, 3, 4,
                                          12, index, subtract)
                        b_groups = [[lanes(zm[0], 16)[index]] * 8] \
                            * nreg
                    acc = [[bf16_bits(rng.uniform(-4, 4))
                            for _ in range(8)] for _ in range(nreg)]
                    rows, vec, vstride = za_acc_rows(nreg, 5, 3, acc,
                                                     16)
                    cpu = run_za(word, nreg, 9, zn, zm, rows)
                    for r in range(nreg):
                        row = vec + r * vstride
                        got = lanes(int.from_bytes(
                            cpu.za[row * 16:(row + 1) * 16],
                            "little"), 16)
                        want = [bfmla_reference(
                                    acc[r][e], lanes(zn[r], 16)[e],
                                    b_groups[r][e], subtract)
                                for e in range(8)]
                        self.assertEqual(got, want,
                                         (form, nreg, subtract))

    def test_fused_single_rounding_and_specials(self):
        # acc + a*b where the exact residual survives only
        # without intermediate BF16 rounding of the product
        acc_v, a_v = -(1 + 2 ** -4), 1 + 2 ** -5
        want_v = 2 ** -10
        zn = [pack([bf16_bits(a_v)] * 8, 16)] * 2
        zm = [pack([bf16_bits(a_v)] * 8, 16)]
        acc = [[bf16_bits(acc_v)] * 8] * 2
        rows, _, _ = za_acc_rows(2, 0, 0, acc, 16)
        cpu = run_za(za_single("bfmla", 16, 2, 8, 0, 4, 12), 2, 8,
                     zn, zm, rows, wv_value=0)
        got = lanes(int.from_bytes(cpu.za[0:16], "little"), 16)
        self.assertEqual(got, [bf16_bits(want_v)] * 8)
        # inf * 0 -> NaN; -0 + (-0 * +0) -> -0
        inf, zero = bf16_bits(float("inf")), bf16_bits(0.0)
        neg_zero = bf16_bits(-0.0)
        zn = [pack([inf, neg_zero] + [zero] * 6, 16)] * 2
        zm = [pack([zero] * 8, 16)]
        acc = [[zero, neg_zero] + [zero] * 6] * 2
        rows, _, _ = za_acc_rows(2, 0, 0, acc, 16)
        cpu = run_za(za_single("bfmla", 16, 2, 8, 0, 4, 12), 2, 8,
                     zn, zm, rows, wv_value=0)
        got = lanes(int.from_bytes(cpu.za[0:16], "little"), 16)
        self.assertEqual(got[:2], [0x7FC0, neg_zero])


class ZADotTest(unittest.TestCase):
    SIGNS = {0: (False, False), 2: (True, True),
             3: (False, True), 1: (True, False)}

    def reference(self, esize, sign_bits, acc, zn_value, b_groups):
        sub = 8 if esize == 32 else 16
        group = 4 if esize == 32 else 2
        zn_unsigned, zm_unsigned = self.SIGNS[sign_bits]
        a_sub = lanes(zn_value, sub)
        out = []
        for e in range(128 // esize):
            total = acc[e] - (1 << esize) if acc[e] >> (esize - 1) \
                else acc[e]
            for k in range(group):
                x, y = a_sub[e * group + k], b_groups[e][k]
                if not zn_unsigned and x >> (sub - 1):
                    x -= 1 << sub
                if not zm_unsigned and y >> (sub - 1):
                    y -= 1 << sub
                total += x * y
            out.append(total & ((1 << esize) - 1))
        return out

    def check(self, form, esize, nreg, sign_bits, rng):
        sub = 8 if esize == 32 else 16
        group = 4 if esize == 32 else 2
        elements = 128 // esize
        zn = [rng.getrandbits(128) for _ in range(nreg)]
        if form == "single":
            zm = [rng.getrandbits(128)]
            word = za_single("dot", esize, nreg, 9, 3, 4, 12,
                             sign_bits)
            b_groups = [[lanes(zm[0], sub)[e * group:(e + 1) * group]
                         for e in range(elements)]] * nreg
        elif form == "multiple":
            zm = [rng.getrandbits(128) for _ in range(nreg)]
            word = za_multiple("dot", esize, nreg, 9, 3, 4, 12,
                               sign_bits)
            b_groups = [[lanes(zm[r], sub)[e * group:(e + 1) * group]
                         for e in range(elements)]
                        for r in range(nreg)]
        else:
            index = rng.randrange(4 if esize == 32 else 2)
            zm = [rng.getrandbits(128)]
            extra = sign_bits if esize == 32 else \
                (1 if sign_bits == 2 else 0)
            word = za_indexed("dot", esize, nreg, 9, 3, 4, 12,
                              index, extra)
            group_lanes = lanes(zm[0], sub)[index * group:
                                            (index + 1) * group]
            b_groups = [[group_lanes] * elements] * nreg
        acc = [[rng.getrandbits(esize) for _ in range(elements)]
               for _ in range(nreg)]
        rows, vec, vstride = za_acc_rows(nreg, 5, 3, acc, esize)
        cpu = run_za(word, nreg, 9, zn, zm, rows)
        for r in range(nreg):
            row = vec + r * vstride
            got = lanes(int.from_bytes(
                cpu.za[row * 16:(row + 1) * 16], "little"), esize)
            want = self.reference(esize, sign_bits, acc[r], zn[r],
                                  b_groups[r])
            self.assertEqual(got, want, (form, esize, nreg,
                                         sign_bits))

    def test_all_forms_and_signs_random(self):
        rng = random.Random(59)
        for form in ("single", "multiple", "indexed"):
            for nreg in (2, 4):
                for sign_bits in (0, 1, 2, 3):
                    self.check(form, 32, nreg, sign_bits, rng)
                for sign_bits in (0, 2):       # .d: sdot/udot only
                    self.check(form, 64, nreg, sign_bits, rng)

    def test_extreme_values(self):
        # (-128)*(-128)*4 accumulates without saturation/wrap
        zn = [pack([0x80] * 16, 8)] * 2
        zm = [pack([0x80] * 16, 8)]
        acc = [[0] * 4] * 2
        rows, _, _ = za_acc_rows(2, 0, 0, acc, 32)
        cpu = run_za(za_single("dot", 32, 2, 8, 0, 4, 12, 0), 2, 8,
                     zn, zm, rows, wv_value=0)
        got = lanes(int.from_bytes(cpu.za[0:16], "little"), 32)
        self.assertEqual(got, [4 * 128 * 128] * 4)


class NeonCryptoTest(unittest.TestCase):
    def test_aes_known_answer(self):
        rks = aes_round_keys(AESTest.KEY)
        state = AESTest.PT
        for r in range(10):
            words = [neon_aes(4, 0, 1)] \
                + ([neon_aes(6, 0, 0)] if r < 9 else []) + [RET]
            cpu = run_words(words, lambda c, s=state, k=rks[r]: (
                c.q.__setitem__(0, int.from_bytes(s, "little")),
                c.q.__setitem__(1, int.from_bytes(k, "little"))))
            state = cpu.q[0].to_bytes(16, "little")
        state = bytes(a ^ b for a, b in zip(state, rks[10]))
        self.assertEqual(state, AESTest.CT)
        # AESMC/AESIMC are non-destructive (source is Vn)
        rng = random.Random(61)
        value = rng.getrandbits(128)
        cpu = run_words([neon_aes(6, 0, 1), neon_aes(7, 2, 0), RET],
                        lambda c: c.q.__setitem__(1, value))
        self.assertEqual(cpu.q[2], value)
        self.assertEqual(cpu.q[1], value)

    def test_pmull_random(self):
        rng = random.Random(67)

        def carryless(a, b):
            result = 0
            while b:
                if b & 1:
                    result ^= a
                a <<= 1
                b >>= 1
            return result & MASK128
        for q_bit in (0, 1):
            for _ in range(50):
                a, b = rng.getrandbits(128), rng.getrandbits(128)
                cpu = run_words(
                    [neon_pmull(q_bit, 0, 1, 2), RET],
                    lambda c, a=a, b=b: (c.q.__setitem__(1, a),
                                         c.q.__setitem__(2, b)))
                self.assertEqual(
                    cpu.q[0],
                    carryless(lanes(a, 64)[q_bit],
                              lanes(b, 64)[q_bit]))

    def test_sha1_full_hash_via_instructions(self):
        # q0 abcd, q1 e (lane 0), q2-q5 schedule groups, q6 wk,
        # q7 scratch for sha1h.  The host only adds the round
        # constants, pads, and does the final Davies-Meyer add.
        constants = [0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xCA62C1D6]
        rng = random.Random(71)
        for length in (0, 3, 55, 56, 64, 200):
            message = bytes(rng.randrange(256)
                            for _ in range(length))
            padded = message + b"\x80" \
                + b"\x00" * ((55 - length) % 64) \
                + struct.pack(">Q", length * 8)
            state = [0x67452301, 0xEFCDAB89, 0x98BADCFE,
                     0x10325476, 0xC3D2E1F0]
            for block_off in range(0, len(padded), 64):
                block = padded[block_off:block_off + 64]
                words = [struct.unpack(">I", block[4 * i:4 * i + 4])[0]
                         for i in range(16)]
                groups = [words[0:4], words[4:8], words[8:12],
                          words[12:16]]
                abcd, e = state[:4], state[4]
                for group in range(20):
                    if group >= 4:
                        oldest = 2 + group % 4
                        cpu = run_words(
                            [sha_three(3, oldest,
                                       2 + (group + 1) % 4,
                                       2 + (group + 2) % 4),
                             sha_two(1, oldest,
                                     2 + (group + 3) % 4), RET],
                            lambda c, g=groups: [
                                c.q.__setitem__(2 + i,
                                                pack(g[i], 32))
                                for i in range(4)])
                        groups[group % 4] = lanes(cpu.q[oldest], 32)
                    wk = [(groups[group % 4][i]
                           + constants[group // 5]) & 0xFFFFFFFF
                          for i in range(4)]
                    op = (0, 1, 2, 1)[group // 5]  # c/p/m/p
                    cpu = run_words(
                        [sha_three(op, 0, 1, 6),
                         sha_two(0, 1, 7), RET],
                        lambda c, abcd=abcd, e=e, wk=wk: (
                            c.q.__setitem__(0, pack(abcd, 32)),
                            c.q.__setitem__(1, e),
                            c.q.__setitem__(6, pack(wk, 32)),
                            c.q.__setitem__(7, abcd[0])))
                    abcd = lanes(cpu.q[0], 32)
                    e = cpu.q[1] & 0xFFFFFFFF
                state = [(state[i] + abcd[i]) & 0xFFFFFFFF
                         for i in range(4)] \
                    + [(state[4] + e) & 0xFFFFFFFF]
            digest = b"".join(struct.pack(">I", x) for x in state)
            self.assertEqual(digest, hashlib.sha1(message).digest(),
                             length)

    def test_sha256_full_hash_via_instructions(self):
        constants = [
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
            0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
            0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
            0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
            0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
            0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
            0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
            0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
            0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
            0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
            0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
            0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
            0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]
        rng = random.Random(73)
        for length in (0, 3, 55, 56, 64, 200):
            message = bytes(rng.randrange(256)
                            for _ in range(length))
            padded = message + b"\x80" \
                + b"\x00" * ((55 - length) % 64) \
                + struct.pack(">Q", length * 8)
            state = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
                     0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
            for block_off in range(0, len(padded), 64):
                block = padded[block_off:block_off + 64]
                words = [struct.unpack(">I", block[4 * i:4 * i + 4])[0]
                         for i in range(16)]
                groups = [words[0:4], words[4:8], words[8:12],
                          words[12:16]]
                abcd, efgh = state[:4], state[4:]
                for group in range(16):
                    if group >= 4:
                        oldest = 2 + group % 4
                        cpu = run_words(
                            [sha_two(2, oldest,
                                     2 + (group + 1) % 4),
                             sha_three(6, oldest,
                                       2 + (group + 2) % 4,
                                       2 + (group + 3) % 4), RET],
                            lambda c, g=groups: [
                                c.q.__setitem__(2 + i,
                                                pack(g[i], 32))
                                for i in range(4)])
                        groups[group % 4] = lanes(cpu.q[oldest], 32)
                    wk = [(groups[group % 4][i]
                           + constants[4 * group + i]) & 0xFFFFFFFF
                          for i in range(4)]
                    # q0 abcd, q1 efgh, q6 wk, q7 old abcd copy
                    cpu = run_words(
                        [sha_three(4, 0, 1, 6),
                         sha_three(5, 1, 7, 6), RET],
                        lambda c, abcd=abcd, efgh=efgh, wk=wk: (
                            c.q.__setitem__(0, pack(abcd, 32)),
                            c.q.__setitem__(1, pack(efgh, 32)),
                            c.q.__setitem__(6, pack(wk, 32)),
                            c.q.__setitem__(7, pack(abcd, 32))))
                    abcd, efgh = lanes(cpu.q[0], 32), \
                        lanes(cpu.q[1], 32)
                state = [(state[i] + abcd[i]) & 0xFFFFFFFF
                         for i in range(4)] \
                    + [(state[4 + i] + efgh[i]) & 0xFFFFFFFF
                       for i in range(4)]
            digest = b"".join(struct.pack(">I", x) for x in state)
            self.assertEqual(digest,
                             hashlib.sha256(message).digest(), length)


class NeonCryptoCETest(unittest.TestCase):
    """NEON SHA512/SHA3/SM3/SM4 (the 0xCE space)."""

    def test_sha512_full_hash_via_instructions(self):
        # H/K constants derived from prime roots, not copied:
        # H[i] = frac(sqrt(p_i)) * 2^64, K[i] = frac(cbrt(p_i))
        # * 2^64 for the first 8 / 80 primes.
        primes = []
        candidate = 2
        while len(primes) < 80:
            if all(candidate % p for p in primes
                   if p * p <= candidate):
                primes.append(candidate)
            candidate += 1

        def icbrt(n):
            x = round(n ** (1 / 3)) if n < (1 << 200) else \
                1 << ((n.bit_length() + 2) // 3)
            while True:
                y = (2 * x + n // (x * x)) // 3
                if y >= x:
                    break
                x = y
            while (x + 1) ** 3 <= n:
                x += 1
            while x ** 3 > n:
                x -= 1
            return x
        import math
        mask = (1 << 64) - 1
        h_init = [math.isqrt(p << 128) & mask for p in primes[:8]]
        constants = [icbrt(p << 192) & mask for p in primes]
        rng = random.Random(79)
        for length in (0, 3, 111, 112, 128, 200):
            message = bytes(rng.randrange(256)
                            for _ in range(length))
            padded = message + b"\x80" \
                + b"\x00" * ((111 - length) % 128) \
                + struct.pack(">QQ", 0, length * 8)
            state = list(h_init)
            for block_off in range(0, len(padded), 128):
                block = padded[block_off:block_off + 128]
                w = [struct.unpack(">Q", block[8 * i:8 * i + 8])[0]
                     for i in range(16)] + [0] * 64
                for t in range(16, 80, 2):
                    cpu = run_words(
                        [ce_two(32, 0, 1), RET],
                        lambda c, t=t, w=w: (
                            c.q.__setitem__(0, pack(
                                [w[t - 16], w[t - 15]], 64)),
                            c.q.__setitem__(1, w[t - 14])))
                    partial = lanes(cpu.q[0], 64)
                    cpu = run_words(
                        [ce_three(34, 0, 1, 2), RET],
                        lambda c, t=t, w=w, p=partial: (
                            c.q.__setitem__(0, pack(p, 64)),
                            c.q.__setitem__(1, pack(
                                [w[t - 2], w[t - 1]], 64)),
                            c.q.__setitem__(2, pack(
                                [w[t - 7], w[t - 6]], 64))))
                    w[t], w[t + 1] = lanes(cpu.q[0], 64)
                a, b, c_, d, e, f, g, h = state
                for t in range(0, 80, 2):
                    wk0 = (w[t] + constants[t]) & mask
                    wk1 = (w[t + 1] + constants[t + 1]) & mask
                    cpu = run_words(
                        [ce_three(32, 0, 1, 2), RET],
                        lambda c, g=g, h=h, wk0=wk0, wk1=wk1,
                        f=f, d=d, e=e: (
                            c.q.__setitem__(0, pack(
                                [(g + wk1) & mask,
                                 (h + wk0) & mask], 64)),
                            c.q.__setitem__(1, pack([f, g], 64)),
                            c.q.__setitem__(2, pack([d, e], 64))))
                    t1_next, t1 = lanes(cpu.q[0], 64)
                    cpu = run_words(
                        [ce_three(33, 0, 1, 2), RET],
                        lambda c, a=a, b=b, c_=c_,
                        t1=t1, t1_next=t1_next: (
                            c.q.__setitem__(0, pack(
                                [t1_next, t1], 64)),
                            c.q.__setitem__(1, c_),
                            c.q.__setitem__(2, pack([a, b], 64))))
                    a_next, a_mid = lanes(cpu.q[0], 64)
                    a, b, c_, d, e, f, g, h = (
                        a_next, a_mid, a, b,
                        (c_ + t1_next) & mask, (d + t1) & mask, e, f)
                state = [(state[i] + v) & mask for i, v in
                         enumerate([a, b, c_, d, e, f, g, h])]
            digest = b"".join(struct.pack(">Q", x) for x in state)
            self.assertEqual(digest,
                             hashlib.sha512(message).digest(), length)

    def test_sm3_full_hash_via_instructions(self):
        # GB/T 32905 known answers: "abc" and "abcd" x16
        cases = [(b"abc",
                  "66c7f0f462eeedd9d1f2d46bdc10e4e2"
                  "4167c4875cf2f7a2297da02b8f4ba8e0"),
                 (b"abcd" * 16,
                  "debe9ff92275b8a138604889c18e5a4d6"
                  "fdb70e5387e5765293dcba39c0c5732"),
                 (bytes(range(200)),
                  "137c8be9a568df1f999ea75e042359e5"
                  "82990c708027d61f20489a368bf5ced5")]
        iv = [0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
              0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E]
        for message, want_hex in cases:
            length = len(message)
            padded = message + b"\x80" \
                + b"\x00" * ((55 - length) % 64) \
                + struct.pack(">Q", length * 8)
            state = list(iv)
            for block_off in range(0, len(padded), 64):
                block = padded[block_off:block_off + 64]
                w = [struct.unpack(">I", block[4 * i:4 * i + 4])[0]
                     for i in range(16)] + [0] * 52
                for j in range(16, 68, 4):
                    cpu = run_words(
                        [ce_three(48, 0, 1, 2),
                         ce_three(49, 0, 3, 4), RET],
                        lambda c, j=j, w=w: (
                            c.q.__setitem__(0, pack(
                                w[j - 16:j - 12], 32)),
                            c.q.__setitem__(1, pack(
                                w[j - 9:j - 5], 32)),
                            c.q.__setitem__(2, pack(
                                w[j - 4:j], 32)),
                            c.q.__setitem__(3, pack(
                                w[j - 6:j - 2], 32)),
                            c.q.__setitem__(4, pack(
                                w[j - 13:j - 9], 32))))
                    w[j:j + 4] = lanes(cpu.q[0], 32)
                a, b, c_, d, e, f, g, h = state
                for j in range(64):
                    t_const = 0x79CC4519 if j < 16 else 0x7A879D8A
                    kind = 0 if j < 16 else 1
                    cpu = run_words(
                        [ce_four(2, 5, 2, 3, 4),      # sm3ss1
                         sm3tt(kind, 0, 5, 6, 0),     # tt1a/tt1b
                         sm3tt(kind + 2, 1, 5, 7, 0),  # tt2a/tt2b
                         RET],
                        lambda c, a=a, b=b, c_=c_, d=d, e=e, f=f,
                        g=g, h=h, j=j, w=w, t_const=t_const: (
                            c.q.__setitem__(0, pack(
                                [d, c_, b, a], 32)),
                            c.q.__setitem__(1, pack(
                                [h, g, f, e], 32)),
                            c.q.__setitem__(2, a << 96),
                            c.q.__setitem__(3, e << 96),
                            c.q.__setitem__(
                                4, _rol32(t_const, j % 32) << 96),
                            c.q.__setitem__(6, w[j] ^ w[j + 4]),
                            c.q.__setitem__(7, w[j])))
                    d, c_, b, a = lanes(cpu.q[0], 32)
                    h, g, f, e = lanes(cpu.q[1], 32)
                state = [x ^ y for x, y in zip(
                    state, [a, b, c_, d, e, f, g, h])]
            digest = b"".join(struct.pack(">I", x) for x in state)
            self.assertEqual(digest.hex(), want_hex, length)

    def test_sm3tt_imm_and_ss1_formula(self):
        rng = random.Random(83)
        for kind in range(4):
            for imm in range(4):
                for _ in range(10):
                    d = [rng.getrandbits(32) for _ in range(4)]
                    n = [rng.getrandbits(32) for _ in range(4)]
                    m = [rng.getrandbits(32) for _ in range(4)]
                    cpu = run_words(
                        [sm3tt(kind, 0, 1, 2, imm), RET],
                        lambda c, d=d, n=n, m=m: (
                            c.q.__setitem__(0, pack(d, 32)),
                            c.q.__setitem__(1, pack(n, 32)),
                            c.q.__setitem__(2, pack(m, 32))))
                    if kind in (0, 1):
                        ff = d[3] ^ d[2] ^ d[1] if kind == 0 else \
                            (d[3] & d[2]) | (d[3] & d[1]) \
                            | (d[2] & d[1])
                        tt = (ff + d[0]
                              + (n[3] ^ _rol32(d[3], 12))
                              + m[imm]) & 0xFFFFFFFF
                        want = [d[1], _rol32(d[2], 9), d[3], tt]
                    else:
                        gg = d[3] ^ d[2] ^ d[1] if kind == 2 else \
                            (d[3] & d[2]) | (~d[3] & d[1])
                        tt = ((gg & 0xFFFFFFFF) + d[0] + n[3]
                              + m[imm]) & 0xFFFFFFFF
                        want = [d[1], _rol32(d[2], 19), d[3],
                                tt ^ _rol32(tt, 9) ^ _rol32(tt, 17)]
                    self.assertEqual(lanes(cpu.q[0], 32), want,
                                     (kind, imm))

    def test_sm4_neon_known_answer(self):
        key = bytes.fromhex("0123456789abcdeffedcba9876543210")
        want_ct = bytes.fromhex("681edf34d206965e86b3e94f536e4246")
        ref_ct, ref_rk = sm4_reference_encrypt(key, key)
        self.assertEqual(ref_ct, want_ct)
        k_lanes = [int.from_bytes(key[4 * i:4 * i + 4], "big")
                   ^ _SM4_FK[i] for i in range(4)]
        rk = []
        for group in range(8):
            ck = [_sm4_ck(4 * group + i) for i in range(4)]
            cpu = run_words(
                [ce_three(50, 0, 1, 2), RET],          # sm4ekey
                lambda c, k=k_lanes, ck=ck: (
                    c.q.__setitem__(1, pack(k, 32)),
                    c.q.__setitem__(2, pack(ck, 32))))
            k_lanes = lanes(cpu.q[0], 32)
            rk.extend(k_lanes)
        self.assertEqual(rk, ref_rk)
        x_lanes = [int.from_bytes(key[4 * i:4 * i + 4], "big")
                   for i in range(4)]
        for group in range(8):
            cpu = run_words(
                [ce_two(33, 0, 1), RET],               # sm4e
                lambda c, x=x_lanes,
                k=rk[4 * group:4 * group + 4]: (
                    c.q.__setitem__(0, pack(x, 32)),
                    c.q.__setitem__(1, pack(k, 32))))
            x_lanes = lanes(cpu.q[0], 32)
        ct = b"".join(v.to_bytes(4, "big")
                      for v in reversed(x_lanes))
        self.assertEqual(ct, want_ct)

    def test_sha3_neon_random(self):
        rng = random.Random(89)

        def rol64(v, n):
            return ((v << n) | (v >> (64 - n))) & ((1 << 64) - 1) \
                if n else v

        def ror64(v, n):
            return rol64(v, 64 - n) if n else v
        for _ in range(50):
            a, b, c_ = (rng.getrandbits(128) for _ in range(3))
            imm = rng.choice([0, 1, 5, 32, 63])
            cpu = run_words(
                [ce_four(0, 0, 1, 2, 3),       # eor3
                 ce_four(1, 4, 1, 2, 3),       # bcax
                 ce_three(35, 5, 1, 2),        # rax1
                 neon_xar(6, 1, 2, imm), RET],
                lambda c, a=a, b=b, c_=c_: (
                    c.q.__setitem__(1, a), c.q.__setitem__(2, b),
                    c.q.__setitem__(3, c_)))
            self.assertEqual(cpu.q[0], a ^ b ^ c_)
            self.assertEqual(cpu.q[4], a ^ (b & ~c_) & MASK128)
            self.assertEqual(cpu.q[5], pack(
                [lanes(a, 64)[i] ^ rol64(lanes(b, 64)[i], 1)
                 for i in range(2)], 64))
            self.assertEqual(cpu.q[6], pack(
                [ror64(lanes(a, 64)[i] ^ lanes(b, 64)[i], imm)
                 for i in range(2)], 64))


class LUTIStridedLUTI6Test(unittest.TestCase):
    def reference(self, isize, nreg, esize, seg, table, indexes):
        return LUTITest().reference(isize, nreg, esize, seg,
                                    table, indexes)

    def test_strided_sweep(self):
        rng = random.Random(97)
        table = [rng.getrandbits(32) for _ in range(16)]
        zt = b"".join(v.to_bytes(4, "little") for v in table)
        checked = 0
        for isize in (2, 4):
            for nreg in (2, 4):
                for size_code, esize in enumerate((8, 16)):
                    if esize // (isize * nreg) < 1:
                        continue        # quad .b LUTI4: LUTv2 form
                    stride = 8 if nreg == 2 else 4
                    for seg in range(LUTITest.SEG_RANGE[(isize,
                                                         nreg)]):
                        for zd in ((0, 7, 16, 23) if nreg == 2
                                   else (0, 3, 16, 19)):
                            indexes = rng.getrandbits(128)
                            cpu = run_words(
                                [luti_strided(isize, nreg, size_code,
                                              seg, 8, zd), RET],
                                lambda c, idx=indexes: (
                                    setattr(c, "zt",
                                            bytearray(zt)),
                                    c.z.__setitem__(8, idx)))
                            want = self.reference(
                                isize, nreg, esize, seg, table,
                                indexes)
                            self.assertEqual(
                                [cpu.z[zd + stride * r]
                                 for r in range(nreg)], want,
                                (isize, nreg, esize, seg, zd))
                            checked += 1
        self.assertGreater(checked, 100)

    def test_luti6_single_and_quad(self):
        rng = random.Random(101)
        zt = bytes(rng.randrange(256) for _ in range(64))
        for _ in range(50):
            indexes = rng.getrandbits(128)
            cpu = run_words(
                [luti6_single(0, 8), RET],
                lambda c, idx=indexes: (
                    setattr(c, "zt", bytearray(zt)),
                    c.z.__setitem__(8, idx)))
            want = pack([zt[(indexes >> (6 * e)) & 0x3F]
                         for e in range(16)], 8)
            self.assertEqual(cpu.z[0], want)
        for strided in (False, True):
            for zd in ((0, 4, 16, 28) if not strided
                       else (0, 3, 16, 19)):
                for zn_first in (0, 2, 5):
                    src = [rng.getrandbits(128) for _ in range(3)]
                    stream = sum(v << (128 * i)
                                 for i, v in enumerate(src))
                    cpu = run_words(
                        [luti6_quad(strided, zd, zn_first), RET],
                        lambda c, src=src, zn_first=zn_first: (
                            setattr(c, "zt", bytearray(zt)),
                            [c.z.__setitem__(zn_first + i, src[i])
                             for i in range(3)]))
                    out = [zt[(stream >> (6 * e)) & 0x3F]
                           for e in range(64)]
                    stride = 4 if strided else 1
                    for r in range(4):
                        self.assertEqual(
                            cpu.z[zd + stride * r],
                            pack(out[16 * r:16 * r + 16], 8),
                            (strided, zd, zn_first, r))
        # destinations overlapping the index sources: snapshot
        src = [rng.getrandbits(128) for _ in range(3)]
        stream = sum(v << (128 * i) for i, v in enumerate(src))
        cpu = run_words(
            [luti6_quad(False, 0, 0), RET],
            lambda c, src=src: (
                setattr(c, "zt", bytearray(zt)),
                [c.z.__setitem__(i, src[i]) for i in range(3)]))
        out = [zt[(stream >> (6 * e)) & 0x3F] for e in range(64)]
        for r in range(4):
            self.assertEqual(cpu.z[r],
                             pack(out[16 * r:16 * r + 16], 8))

    def test_lutv2_quad_b_luti4(self):
        rng = random.Random(103)
        table = [rng.getrandbits(32) for _ in range(16)]
        zt = b"".join(v.to_bytes(4, "little") for v in table)
        for strided in (False, True):
            for zd in ((0, 28) if not strided else (0, 19)):
                for zn in (0, 8, 30):
                    src = [rng.getrandbits(128) for _ in range(2)]
                    stream = src[0] | src[1] << 128
                    cpu = run_words(
                        [lutv2_luti4_quad(strided, zd, zn), RET],
                        lambda c, src=src, zn=zn: (
                            setattr(c, "zt", bytearray(zt)),
                            c.z.__setitem__(zn, src[0]),
                            c.z.__setitem__(zn + 1, src[1])))
                    out = [table[(stream >> (4 * e)) & 0xF] & 0xFF
                           for e in range(64)]
                    stride = 4 if strided else 1
                    for r in range(4):
                        self.assertEqual(
                            cpu.z[zd + stride * r],
                            pack(out[16 * r:16 * r + 16], 8),
                            (strided, zd, zn, r))

    def test_invalid_bases_report_unsupported(self):
        words = [
            luti_strided(2, 2, 0, 0, 8, 8),    # pair zd=8
            luti_strided(2, 4, 0, 0, 8, 4),    # quad zd=4
            luti_strided(2, 2, 2, 0, 8, 0),    # strided .s
            luti6_quad(False, 0, 8),           # index base z8
            lutv2_luti4_quad(False, 0, 1),     # odd index base
            0xC08A8100,                        # quad .b, one index
        ]
        for word in words:
            cpu = ARM64CPU()
            cpu.mem.load(0x10000, struct.pack("<I", word))
            cpu.pc = 0x10000
            with self.assertRaises(UnsupportedInstruction,
                                   msg=hex(word)):
                cpu.step()


def fp8_decode_reference(byte, fmt):
    """(kind, sign, Fraction) for one FP8 element; kind in
    finite/inf/nan.  E5M2 is decoded through the FP16 format
    (it is FP16 with the low mantissa bits dropped); E4M3 by
    its definition (bias 7, S.1111.111 the only NaN)."""
    sign = byte >> 7
    if fmt not in (0, 1):
        return "nan", sign, Fraction(0)        # reserved select
    if fmt == 0:
        value = struct.unpack("<e", struct.pack(
            "<H", byte << 8))[0]
        if value != value:
            return "nan", sign, Fraction(0)
        if value in (float("inf"), float("-inf")):
            return "inf", sign, Fraction(0)
        return "finite", sign, Fraction(value)
    exp, mant = (byte >> 3) & 0xF, byte & 7
    if exp == 0xF and mant == 7:
        return "nan", sign, Fraction(0)
    if exp == 0:
        value = Fraction(mant, 512)            # mant/8 * 2^-6
    else:
        value = Fraction(8 + mant, 8) * Fraction(2) ** (exp - 7)
    return "finite", sign, -value if sign else value


def fp8_dot_reference(acc, esize, a_bytes, b_bytes, fpmr):
    exp_bits, mant_bits = {16: (5, 10), 32: (8, 23)}[esize]
    exp_max = (1 << exp_bits) - 1
    default_nan = (exp_max << mant_bits) | (1 << (mant_bits - 1))
    acc_sign = acc >> (esize - 1)
    acc_exp = (acc >> mant_bits) & exp_max
    acc_mant = acc & ((1 << mant_bits) - 1)
    if acc_exp == exp_max and acc_mant:
        return default_nan
    products = []
    for a_byte, b_byte in zip(a_bytes, b_bytes):
        a = fp8_decode_reference(a_byte, fpmr & 7)
        b = fp8_decode_reference(b_byte, (fpmr >> 3) & 7)
        if a[0] == "nan" or b[0] == "nan":
            return default_nan
        sign = a[1] ^ b[1]
        if a[0] == "inf" or b[0] == "inf":
            other = b if a[0] == "inf" else a
            if other[0] == "finite" and other[2] == 0:
                return default_nan
            products.append(("inf", sign, Fraction(0)))
        else:
            products.append(("finite", sign, a[2] * b[2]))
    inf_signs = {s for kind, s, _ in products if kind == "inf"}
    if len(inf_signs) > 1:
        return default_nan
    if acc_exp == exp_max:
        if inf_signs and inf_signs != {acc_sign}:
            return default_nan
        return acc
    if inf_signs:
        return (inf_signs.pop() << (esize - 1)) \
            | (exp_max << mant_bits)
    lscale = (fpmr >> 16) & (0xF if esize == 16 else 0x7F)
    total = fp_bits_to_fraction(acc, esize) \
        + sum(v for _, _, v in products) * Fraction(2) ** -lscale
    if total == 0:
        if acc_exp == 0 and acc_mant == 0 and all(
                v == 0 and s == acc_sign for _, s, v in products):
            return acc_sign << (esize - 1)
        return 0
    result = round_fraction_reference(total, esize)
    if (fpmr >> 14) & 1:                      # FPMR.OSM saturation
        r_exp = (result >> mant_bits) & exp_max
        r_mant = result & ((1 << mant_bits) - 1)
        if r_exp == exp_max and r_mant == 0:
            result = (result & (1 << (esize - 1))) \
                | ((exp_max - 1) << mant_bits) \
                | ((1 << mant_bits) - 1)
    return result


class FP8DotTest(unittest.TestCase):
    def random_acc(self, rng, esize):
        bits = rng.getrandbits(esize)
        if rng.random() < 0.8:
            # mostly finite: clear an all-ones exponent
            exp_bits, mant_bits = {16: (5, 10), 32: (8, 23)}[esize]
            if (bits >> mant_bits) & ((1 << exp_bits) - 1) \
                    == (1 << exp_bits) - 1:
                bits &= ~(1 << (esize - 2))
        return bits

    def test_fpmr_mrs_msr_and_res0(self):
        cpu = run_words(
            [0xD51B4440,                       # msr fpmr, x0
             0xD53B4441, RET],                 # mrs x1, fpmr
            lambda c: c.set_x(0, (1 << 64) - 1))
        self.assertEqual(cpu.x[1], 0x3FFF7FC1FF)
        value = (5 << 16) | (1 << 3) | 1      # lscale/f8s2/f8s1
        cpu = run_words(
            [0xD51B4440, 0xD53B4441, RET],
            lambda c: c.set_x(0, value))
        self.assertEqual(cpu.x[1], value)
        self.assertEqual(cpu.fpmr, value)

    def test_neon_vector_and_by_element(self):
        rng = random.Random(107)
        for esize in (16, 32):
            group = 4 if esize == 32 else 2
            for q_bit in (0, 1):
                elements = (128 if q_bit else 64) // esize
                for fpmr in (0, 1 | 1 << 3, 1, 1 << 3,
                             3 << 16 | 1 | 1 << 3, 17 << 16):
                    a = rng.getrandbits(128)
                    b = rng.getrandbits(128)
                    acc = [self.random_acc(rng, esize)
                           for _ in range(elements)]
                    cpu = run_words(
                        [neon_fdot(q_bit, esize, 0, 1, 2), RET],
                        lambda c, a=a, b=b, acc=acc, fpmr=fpmr: (
                            setattr(c, "fpmr", fpmr),
                            c.q.__setitem__(0, pack(acc, esize)),
                            c.q.__setitem__(1, a),
                            c.q.__setitem__(2, b)))
                    want = []
                    for e in range(elements):
                        a_g = [(a >> (8 * (e * group + k))) & 0xFF
                               for k in range(group)]
                        b_g = [(b >> (8 * (e * group + k))) & 0xFF
                               for k in range(group)]
                        want.append(fp8_dot_reference(
                            acc[e], esize, a_g, b_g, fpmr))
                    self.assertEqual(cpu.q[0], pack(want, esize),
                                     (esize, q_bit, fpmr))
                    # by-element form, same data
                    index = rng.randrange(128 // (8 * group))
                    rm = rng.choice([r for r in range(
                        32 if esize == 32 else 16)
                        if r not in (0, 1)])
                    cpu = run_words(
                        [neon_fdot_by(q_bit, esize, 0, 1, rm,
                                      index), RET],
                        lambda c, a=a, b=b, acc=acc, fpmr=fpmr,
                        rm=rm: (
                            setattr(c, "fpmr", fpmr),
                            c.q.__setitem__(0, pack(acc, esize)),
                            c.q.__setitem__(1, a),
                            c.q.__setitem__(rm, b)))
                    b_g = [(b >> (8 * (index * group + k))) & 0xFF
                           for k in range(group)]
                    want = []
                    for e in range(elements):
                        a_g = [(a >> (8 * (e * group + k))) & 0xFF
                               for k in range(group)]
                        want.append(fp8_dot_reference(
                            acc[e], esize, a_g, b_g, fpmr))
                    self.assertEqual(cpu.q[0], pack(want, esize),
                                     ("by", esize, q_bit, fpmr,
                                      index, rm))

    def test_sve_vector_and_indexed(self):
        rng = random.Random(109)
        for esize in (16, 32):
            group = 4 if esize == 32 else 2
            elements = 128 // esize
            for fpmr in (0, 1 | 1 << 3, 1, 7 << 16 | 1 << 3):
                a, b = rng.getrandbits(128), rng.getrandbits(128)
                acc = [self.random_acc(rng, esize)
                       for _ in range(elements)]
                for indexed in (False, True):
                    index = rng.randrange(128 // (8 * group))
                    rm = rng.choice([r for r in range(
                        8 if indexed else 32) if r not in (0, 1)])
                    word = sve_fdot_indexed(esize, 0, 1, rm,
                                            index) if indexed \
                        else sve_fdot(esize, 0, 1, rm)
                    cpu = run_words(
                        [word, RET],
                        lambda c, a=a, b=b, acc=acc, fpmr=fpmr,
                        rm=rm: (
                            setattr(c, "fpmr", fpmr),
                            c.z.__setitem__(0, pack(acc, esize)),
                            c.z.__setitem__(1, a),
                            c.z.__setitem__(rm, b)))
                    want = []
                    for e in range(elements):
                        a_g = [(a >> (8 * (e * group + k))) & 0xFF
                               for k in range(group)]
                        base = index if indexed else e
                        b_g = [(b >> (8 * (base * group + k)))
                               & 0xFF for k in range(group)]
                        want.append(fp8_dot_reference(
                            acc[e], esize, a_g, b_g, fpmr))
                    self.assertEqual(cpu.z[0], pack(want, esize),
                                     (esize, fpmr, indexed))

    def test_za_forms(self):
        rng = random.Random(113)
        for esize in (16, 32):
            group = 4 if esize == 32 else 2
            elements = 128 // esize
            for nreg in (2, 4):
                for form in ("single", "multiple", "indexed"):
                    fpmr = rng.choice([0, 1 | 1 << 3, 1,
                                       2 << 16 | 1 | 1 << 3])
                    wv, off, wv_value = 9, 3, 5
                    zn_values = [rng.getrandbits(128)
                                 for _ in range(nreg)]
                    zm_values = [rng.getrandbits(128)
                                 for _ in range(
                                     nreg if form == "multiple"
                                     else 1)]
                    acc_groups = [[self.random_acc(rng, esize)
                                   for _ in range(elements)]
                                  for _ in range(nreg)]
                    index = rng.randrange(128 // (8 * group))
                    if form == "single":
                        word = za_fdot_single(esize, nreg, wv, off,
                                              4, 12)
                    elif form == "multiple":
                        word = za_fdot_multiple(esize, nreg, wv,
                                                off, 4, 12)
                    else:
                        word = za_fdot_indexed(esize, nreg, wv,
                                               off, 4, 12, index)
                    acc_rows, vec, vstride = za_acc_rows(
                        nreg, wv_value, off, acc_groups, esize)

                    def setup(c, zn_values=zn_values,
                              zm_values=zm_values,
                              acc_rows=acc_rows, fpmr=fpmr):
                        c.fpmr = fpmr
                        c.set_x(wv, wv_value)
                        for i, v in enumerate(zn_values):
                            c.z[4 + i] = v
                        for i, v in enumerate(zm_values):
                            c.z[12 + i] = v
                        for row, data in acc_rows.items():
                            c.za[row * 16:(row + 1) * 16] = data
                    cpu = run_words([word, RET], setup)
                    for r in range(nreg):
                        row = vec + r * vstride
                        got = lanes(int.from_bytes(
                            cpu.za[row * 16:(row + 1) * 16],
                            "little"), esize)
                        want = []
                        for e in range(elements):
                            a_g = [(zn_values[r]
                                    >> (8 * (e * group + k)))
                                   & 0xFF for k in range(group)]
                            zm = zm_values[r] \
                                if form == "multiple" \
                                else zm_values[0]
                            base = index if form == "indexed" \
                                else e
                            b_g = [(zm >> (8 * (base * group + k)))
                                   & 0xFF for k in range(group)]
                            want.append(fp8_dot_reference(
                                acc_groups[r][e], esize, a_g, b_g,
                                fpmr))
                        self.assertEqual(got, want,
                                         (esize, nreg, form, r))

    def test_special_values(self):
        # E4M3: 1.0=0x38, 2.0=0x40, max=0x7E (448), nan=0x7F
        # E5M2: 1.0=0x3C, inf=0x7C, nan=0x7E, -0=0x80
        cases = [
            # (esize, acc, a_bytes, b_bytes, fpmr, want or None)
            (32, 0, [0x7C, 0, 0, 0], [0, 0, 0, 0], 0,
             0x7FC00000),                       # inf * 0 -> nan
            (32, 0, [0x7E, 0, 0, 0], [0x3C, 0, 0, 0], 0,
             0x7FC00000),                       # nan input
            (16, 0, [0x7C, 0], [0x3C, 0], 0, 0x7C00),   # +inf
            (16, 0xFC00, [0x7C, 0], [0x3C, 0], 0,
             0x7E00),                           # -inf + +inf
            (32, 0x80000000, [0x80] * 4, [0x3C] * 4, 0,
             0x80000000),                       # -0 stays -0
            (32, 0, [0x80] * 4, [0x3C] * 4, 0, 0),
            (16, 0x7BFF, [0x7E, 0], [0x7E, 0], 1 | 1 << 3,
             0x7C00),                           # overflow -> inf
            (32, 0x3F800000, [0x38, 0, 0, 0], [0x38, 0, 0, 0],
             24 << 16 | 1 | 1 << 3,
             0x3F800000),                       # half-ulp tie, even
            (32, 0x3F800000, [0x38, 0x38, 0x38, 0],
             [0x38, 0x38, 0x38, 0], 24 << 16 | 1 | 1 << 3,
             0x3F800002),                       # 1.5 ulp tie, even
            (16, 0, [0x38, 0], [0x40, 0], 1 | 1 << 3,
             0x4000),                           # 1*2 = 2.0 in .h
            (16, 0, [0x38, 0], [0x40, 0],
             1 << 16 | 1 | 1 << 3, 0x3C00),    # lscale 1 -> 1.0
        ]
        for esize, acc, a_g, b_g, fpmr, want in cases:
            group = 4 if esize == 32 else 2
            elements = 128 // esize
            a = pack(a_g + [0] * (16 - group), 8)
            b = pack(b_g + [0] * (16 - group), 8)
            acc_lanes = [acc] + [0] * (elements - 1)
            cpu = run_words(
                [sve_fdot(esize, 0, 1, 2), RET],
                lambda c, a=a, b=b, acc_lanes=acc_lanes,
                fpmr=fpmr, esize=esize: (
                    setattr(c, "fpmr", fpmr),
                    c.z.__setitem__(0, pack(acc_lanes, esize)),
                    c.z.__setitem__(1, a),
                    c.z.__setitem__(2, b)))
            self.assertEqual(lanes(cpu.z[0], esize)[0], want,
                             (esize, hex(acc), a_g, b_g, fpmr))
            self.assertEqual(
                fp8_dot_reference(acc, esize, a_g, b_g, fpmr),
                want)

    def test_reserved_fpmr_format_gives_default_nan(self):
        # A reserved F8S1/F8S2 select makes the operand a
        # signalling NaN architecturally, so the destination
        # lanes become the default quiet NaN (not an
        # unsupported-instruction trap).
        for fpmr in (2, 2 << 3, 7 | 7 << 3):
            cpu = run_words(
                [neon_fdot(1, 32, 0, 1, 2), RET],
                lambda c, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.q.__setitem__(0, 0),
                    c.q.__setitem__(1, (1 << 128) - 1),
                    c.q.__setitem__(2, (1 << 128) - 1)))
            self.assertEqual(lanes(cpu.q[0], 32), [0x7FC00000] * 4)


# --------------------------------- FP8 convert/FMLA/FSCALE references
def make_fpmr(f8s1=0, f8s2=0, f8d=0, osm=0, osc=0, lscale=0,
              nscale=0, lscale2=0):
    return (f8s1 | f8s2 << 3 | f8d << 6 | osm << 14 | osc << 15
            | lscale << 16 | (nscale & 0xFF) << 24 | lscale2 << 32)


def round_bf16_reference(value):
    """Nearest-even BF16 rounding by binary search over the
    ordered positive BF16 patterns (values via FP32)."""
    if value == 0:
        return 0
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    inf_bits = 0x7F80

    def pattern_value(pattern):
        return Fraction(struct.unpack(
            "<f", struct.pack("<I", pattern << 16))[0])

    lo, hi = 0, inf_bits
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pattern_value(mid) <= magnitude:
            lo = mid
        else:
            hi = mid
    if hi == inf_bits:
        max_finite = pattern_value(inf_bits - 1)
        ulp = max_finite - pattern_value(inf_bits - 2)
        chosen = inf_bits if magnitude >= max_finite + ulp / 2 \
            else inf_bits - 1
    else:
        low_val, high_val = pattern_value(lo), pattern_value(hi)
        if magnitude - low_val < high_val - magnitude:
            chosen = lo
        elif magnitude - low_val > high_val - magnitude:
            chosen = hi
        else:
            chosen = lo if lo % 2 == 0 else hi
    return (sign << 15) | chosen


def fp8_convert_reference(byte, is_src2, bf16, fpmr):
    if is_src2:
        fmt, dscale = (fpmr >> 3) & 7, (fpmr >> 32) & 0xF
    else:
        fmt, dscale = fpmr & 7, (fpmr >> 16) & 0xF
    kind, sign, value = fp8_decode_reference(byte, fmt)
    if kind == "nan":
        return 0x7FC0 if bf16 else 0x7E00
    if kind == "inf":
        return (sign << 15) | (0x7F80 if bf16 else 0x7C00)
    if value == 0:
        return sign << 15
    scaled = value * Fraction(2) ** -dscale
    if bf16:
        return round_bf16_reference(scaled)
    return round_fraction_reference(scaled, 16)


def round_fp8_reference(value, fmt, osc):
    """Nearest-even FP8 rounding by binary search over the
    finite FP8 patterns; overflow past the midpoint above the
    largest finite gives infinity (E5M2) / the NaN encoding
    (E4M3), or the largest finite when osc is set.  The E4M3
    midpoint 464 ties to the even largest finite 448."""
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    max_pattern = 0x7B if fmt == 0 else 0x7E
    next_value = Fraction(65536) if fmt == 0 else Fraction(480)
    overflow = 0x7C if fmt == 0 else 0x7F

    def pattern_value(pattern):
        return fp8_decode_reference(pattern, fmt)[2]

    max_value = pattern_value(max_pattern)
    if magnitude > max_value:
        midpoint = (max_value + next_value) / 2
        if magnitude < midpoint or (magnitude == midpoint
                                    and max_pattern % 2 == 0):
            return (sign << 7) | max_pattern
        return (sign << 7) | (max_pattern if osc else overflow)
    lo, hi = 0, max_pattern
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pattern_value(mid) <= magnitude:
            lo = mid
        else:
            hi = mid
    low_val, high_val = pattern_value(lo), pattern_value(hi)
    if magnitude - low_val < high_val - magnitude:
        chosen = lo
    elif magnitude - low_val > high_val - magnitude:
        chosen = hi
    else:
        chosen = lo if lo % 2 == 0 else hi
    return (sign << 7) | chosen


def fp_to_fp8_reference(bits, esize, fpmr):
    fmt = (fpmr >> 6) & 7
    if fmt not in (0, 1):
        return 0xFF
    osc = (fpmr >> 15) & 1
    sign = bits >> (esize - 1)
    if esize == 16:
        value = struct.unpack("<e", struct.pack("<H", bits))[0]
    else:
        value = struct.unpack("<f", struct.pack("<I", bits))[0]
    if value != value:
        return 0x7E if fmt == 0 else 0x7F
    if value in (float("inf"), float("-inf")):
        if osc:
            return (sign << 7) | (0x7B if fmt == 0 else 0x7E)
        return (sign << 7) | (0x7C if fmt == 0 else 0x7F)
    if value == 0:
        return sign << 7
    nscale = (fpmr >> 24) & 0xFF
    if esize == 16:
        nscale &= 0x1F
        if nscale & 0x10:
            nscale -= 0x20
    elif nscale & 0x80:
        nscale -= 0x100
    scaled = Fraction(value) * Fraction(2) ** nscale
    return round_fp8_reference(scaled, fmt, osc)


def fscale_reference(bits, esize, exp_lane):
    sign = bits >> (esize - 1)
    fmt = {16: "<e", 32: "<f", 64: "<d"}[esize]
    pack_fmt = {16: "<H", 32: "<I", 64: "<Q"}[esize]
    value = struct.unpack(fmt, struct.pack(pack_fmt, bits))[0]
    if value != value:
        exp_bits, mant_bits = {16: (5, 10), 32: (8, 23),
                               64: (11, 52)}[esize]
        return (((1 << exp_bits) - 1) << mant_bits) \
            | (1 << (mant_bits - 1))
    if value in (float("inf"), float("-inf")) or value == 0:
        return bits
    scale = exp_lane - (1 << esize) if exp_lane >> (esize - 1) \
        else exp_lane
    return round_fraction_reference(
        Fraction(value) * Fraction(2) ** scale, esize)


class FP8ConvertTest(unittest.TestCase):
    def test_widening_known_answers(self):
        # (byte, is_src2, bf16, fpmr, want)
        cases = [
            (0x7E, 0, 0, make_fpmr(f8s1=1), 0x5F00),   # E4M3 448
            (0x7E, 0, 1, make_fpmr(f8s1=1), 0x43E0),   # BF16 448
            (0x7C, 0, 0, make_fpmr(f8s1=0), 0x7C00),   # E5M2 inf
            (0xFC, 0, 1, make_fpmr(f8s1=0), 0xFF80),   # -inf BF16
            (0x7E, 0, 0, make_fpmr(f8s1=0), 0x7E00),   # E5M2 NaN
            (0x7F, 0, 1, make_fpmr(f8s1=1), 0x7FC0),   # E4M3 NaN
            (0x80, 0, 0, make_fpmr(f8s1=1), 0x8000),   # -0
            (0x01, 0, 0, make_fpmr(f8s1=1), 0x1800),   # 2^-9
            (0x38, 0, 0, make_fpmr(f8s1=1, lscale=1),
             0x3800),                                  # 1.0 -> 0.5
            (0x38, 1, 0, make_fpmr(f8s2=1, lscale=0, lscale2=1),
             0x3800),                                  # LSCALE2
            (0x38, 1, 0, make_fpmr(f8s2=1, lscale=1, lscale2=0),
             0x3C00),                                  # not LSCALE
            (0x38, 0, 0, make_fpmr(f8s1=5), 0x7E00),   # reserved
        ]
        for byte, is_src2, bf16, fpmr, want in cases:
            variant = 1 | is_src2 << 1 | bf16 << 2
            src = pack([byte] + [0] * 15, 8)
            cpu = run_words(
                [neon_fp8_cvt(variant, 0, 0, 1), RET],
                lambda c, src=src, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.q.__setitem__(1, src)))
            self.assertEqual(lanes(cpu.q[0], 16)[0], want,
                             (hex(byte), is_src2, bf16, hex(fpmr)))
            self.assertEqual(
                fp8_convert_reference(byte, is_src2, bf16, fpmr),
                want)

    def test_widening_random_all_forms(self):
        rng = random.Random(211)
        fpmrs = [make_fpmr(f8s1=1, f8s2=1),
                 make_fpmr(f8s1=0, f8s2=1, lscale=3, lscale2=5),
                 make_fpmr(f8s1=1, f8s2=0, lscale=15, lscale2=9)]
        for fpmr in fpmrs:
            src = rng.getrandbits(128)
            src_bytes = lanes(src, 8)
            for variant in (1, 3, 5, 7):
                is_src2, bf16 = (variant >> 1) & 1, (variant >> 2) & 1
                for q_bit in (0, 1):
                    cpu = run_words(
                        [neon_fp8_cvt(variant, q_bit, 0, 1), RET],
                        lambda c, src=src, fpmr=fpmr: (
                            setattr(c, "fpmr", fpmr),
                            c.q.__setitem__(1, src)))
                    base = 8 if q_bit else 0
                    want = [fp8_convert_reference(
                        src_bytes[base + e], is_src2, bf16, fpmr)
                        for e in range(8)]
                    self.assertEqual(lanes(cpu.q[0], 16), want)
            # SVE even/odd and SME2 pair in-order/deinterleaved
            for variant in range(4):
                is_src2, bf16 = variant & 1, variant >> 1
                for odd in (0, 1):
                    cpu = run_words(
                        [sve_fp8_cvt(variant, odd, 0, 1), RET],
                        lambda c, src=src, fpmr=fpmr: (
                            setattr(c, "fpmr", fpmr),
                            c.z.__setitem__(1, src)))
                    want = [fp8_convert_reference(
                        src_bytes[2 * e + odd], is_src2, bf16, fpmr)
                        for e in range(8)]
                    self.assertEqual(lanes(cpu.z[0], 16), want)
                for cvtl in (0, 1):
                    cpu = run_words(
                        [sme_fp8_cvt(is_src2, bf16, cvtl, 2, 1),
                         RET],
                        lambda c, src=src, fpmr=fpmr: (
                            setattr(c, "fpmr", fpmr),
                            c.z.__setitem__(1, src)))
                    groups = [src_bytes[0::2], src_bytes[1::2]] \
                        if cvtl else [src_bytes[:8], src_bytes[8:]]
                    for vec in range(2):
                        want = [fp8_convert_reference(
                            byte, is_src2, bf16, fpmr)
                            for byte in groups[vec]]
                        self.assertEqual(
                            lanes(cpu.z[2 + vec], 16), want)

    def test_narrowing_known_answers(self):
        def f32(value):
            return struct.unpack("<I", struct.pack("<f", value))[0]

        def f16(value):
            return struct.unpack("<H", struct.pack("<e", value))[0]

        # (bits, esize, fpmr, want)
        cases = [
            (f32(448.0), 32, make_fpmr(f8d=1), 0x7E),
            (f32(464.0), 32, make_fpmr(f8d=1), 0x7E),  # tie, even
            (f32(465.0), 32, make_fpmr(f8d=1), 0x7F),  # overflow
            (f32(465.0), 32, make_fpmr(f8d=1, osc=1), 0x7E),
            (f32(-464.0), 32, make_fpmr(f8d=1), 0xFE),
            (f32(57344.0), 32, make_fpmr(f8d=0), 0x7B),
            (f32(61440.0), 32, make_fpmr(f8d=0), 0x7C),  # tie->inf
            (f32(61440.0), 32, make_fpmr(f8d=0, osc=1), 0x7B),
            (f32(float("inf")), 32, make_fpmr(f8d=1), 0x7F),
            (f32(float("inf")), 32, make_fpmr(f8d=1, osc=1), 0x7E),
            (f32(float("nan")), 32, make_fpmr(f8d=0), 0x7E),
            (f32(-0.0), 32, make_fpmr(f8d=1), 0x80),
            (f32(2.0 ** -10), 32, make_fpmr(f8d=1), 0x00),
            (f32(3 * 2.0 ** -10), 32, make_fpmr(f8d=1), 0x02),
            (f32(2.0 ** -9), 32, make_fpmr(f8d=1), 0x01),
            (f32(1.0), 32, make_fpmr(f8d=1, nscale=1), 0x40),
            (f32(1.0), 32, make_fpmr(f8d=1, nscale=-1), 0x30),
            (f16(1.0), 16, make_fpmr(f8d=1, nscale=0x20),
             0x38),                # FP16: NSCALE[4:0] = 0
            (f32(1.0), 32, make_fpmr(f8d=1, nscale=0x20),
             0x7F),                # FP32: full NSCALE = 32
            (f16(1.0), 16, make_fpmr(f8d=1, nscale=-1), 0x30),
            (f32(1.0), 32, make_fpmr(f8d=3), 0xFF),    # reserved
        ]
        for bits, esize, fpmr, want in cases:
            if esize == 32:
                word = neon_fcvtn(0, 0, 1, 2)
                setup = lambda c, bits=bits, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.q.__setitem__(1, bits),
                    c.q.__setitem__(2, 0))
                got = lambda cpu: lanes(cpu.q[0], 8)[0]
            else:
                word = sme_fcvt_h(0, 2)
                setup = lambda c, bits=bits, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.z.__setitem__(2, bits),
                    c.z.__setitem__(3, 0))
                got = lambda cpu: lanes(cpu.z[0], 8)[0]
            cpu = run_words([word, RET], setup)
            self.assertEqual(got(cpu), want,
                             (hex(bits), esize, hex(fpmr)))
            self.assertEqual(fp_to_fp8_reference(bits, esize, fpmr),
                             want)

    def test_narrowing_random_all_forms(self):
        rng = random.Random(223)
        fpmrs = [make_fpmr(f8d=1), make_fpmr(f8d=0, osc=1),
                 make_fpmr(f8d=1, nscale=3),
                 make_fpmr(f8d=0, nscale=-5, osc=1)]
        for fpmr in fpmrs:
            # NEON FCVTN/FCVTN2 (upper-half zero/preserve)
            a = [rng.getrandbits(32) for _ in range(4)]
            b = [rng.getrandbits(32) for _ in range(4)]
            want8 = [fp_to_fp8_reference(v, 32, fpmr) for v in a + b]
            for q_bit in (0, 1):
                preset = rng.getrandbits(128)
                cpu = run_words(
                    [neon_fcvtn(q_bit, 0, 1, 2), RET],
                    lambda c, a=a, b=b, fpmr=fpmr, preset=preset: (
                        setattr(c, "fpmr", fpmr),
                        c.q.__setitem__(0, preset),
                        c.q.__setitem__(1, pack(a, 32)),
                        c.q.__setitem__(2, pack(b, 32))))
                got = lanes(cpu.q[0], 8)
                if q_bit:
                    self.assertEqual(got[:8], lanes(preset, 8)[:8])
                    self.assertEqual(got[8:], want8)
                else:
                    self.assertEqual(got[:8], want8)
                    self.assertEqual(got[8:], [0] * 8)
            # SVE FCVTN .h interleaved / SME FCVT .h in-order
            ha = [rng.getrandbits(16) for _ in range(8)]
            hb = [rng.getrandbits(16) for _ in range(8)]
            cpu = run_words(
                [sve_fcvtn_h(0, 2), RET],
                lambda c, ha=ha, hb=hb, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.z.__setitem__(2, pack(ha, 16)),
                    c.z.__setitem__(3, pack(hb, 16))))
            want = [0] * 16
            for e in range(8):
                want[2 * e] = fp_to_fp8_reference(ha[e], 16, fpmr)
                want[2 * e + 1] = fp_to_fp8_reference(hb[e], 16,
                                                      fpmr)
            self.assertEqual(lanes(cpu.z[0], 8), want)
            cpu = run_words(
                [sme_fcvt_h(0, 2), RET],
                lambda c, ha=ha, hb=hb, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.z.__setitem__(2, pack(ha, 16)),
                    c.z.__setitem__(3, pack(hb, 16))))
            want = [fp_to_fp8_reference(v, 16, fpmr)
                    for v in ha + hb]
            self.assertEqual(lanes(cpu.z[0], 8), want)
            # SME FCVT/FCVTN .s quad, destination overlapping
            # the source group (snapshot check)
            sources = [[rng.getrandbits(32) for _ in range(4)]
                       for _ in range(4)]
            for interleaved in (0, 1):
                cpu = run_words(
                    [sme_fcvt_s(interleaved, 5, 4), RET],
                    lambda c, sources=sources, fpmr=fpmr: (
                        setattr(c, "fpmr", fpmr),
                        [c.z.__setitem__(4 + r, pack(sources[r], 32))
                         for r in range(4)]))
                want = [0] * 16
                for r in range(4):
                    for e in range(4):
                        want[4 * e + r if interleaved
                             else 4 * r + e] = fp_to_fp8_reference(
                                 sources[r][e], 32, fpmr)
                self.assertEqual(lanes(cpu.z[5], 8), want)


class FP8FmlaTest(unittest.TestCase):
    def random_acc(self, rng, esize):
        bits = rng.getrandbits(esize)
        exp_bits, mant_bits = {16: (5, 10), 32: (8, 23)}[esize]
        if (bits >> mant_bits) & ((1 << exp_bits) - 1) \
                == (1 << exp_bits) - 1:
            bits &= ~(1 << (esize - 2))
        return bits

    def test_known_answers_osm_and_lscale(self):
        # OSM: finite overflow saturates instead of infinity
        for osm, want in ((0, 0x7C00), (1, 0x7BFF)):
            fpmr = make_fpmr(f8s1=1, f8s2=1, osm=osm)
            a = pack([0x7E] + [0] * 15, 8)     # E4M3 max 448
            cpu = run_words(
                [neon_fmlal(0, 0, 1, 2), RET],
                lambda c, a=a, fpmr=fpmr: (
                    setattr(c, "fpmr", fpmr),
                    c.q.__setitem__(0, 0x7BFF),  # FP16 max acc
                    c.q.__setitem__(1, a),
                    c.q.__setitem__(2, a)))
            self.assertEqual(lanes(cpu.q[0], 16)[0], want)
        # .s LSCALE is the full 7 bits: 64 downscales 1.0 to
        # 2^-64 (masking to [5:0] would give 1.0)
        fpmr = make_fpmr(f8s1=1, f8s2=1, lscale=64)
        a = pack([0x38] + [0] * 15, 8)
        cpu = run_words(
            [neon_fmlall(0, 0, 1, 2), RET],
            lambda c, a=a, fpmr=fpmr: (
                setattr(c, "fpmr", fpmr),
                c.q.__setitem__(0, 0),
                c.q.__setitem__(1, a),
                c.q.__setitem__(2, a)))
        self.assertEqual(lanes(cpu.q[0], 32)[0], 0x1F800000)

    def test_neon_sve_random(self):
        rng = random.Random(227)
        fpmrs = [make_fpmr(f8s1=1, f8s2=1),
                 make_fpmr(f8s1=0, f8s2=1, lscale=70, osm=1),
                 make_fpmr(f8s1=1, f8s2=0, lscale=5)]
        for fpmr in fpmrs:
            a, b = rng.getrandbits(128), rng.getrandbits(128)
            a_bytes, b_bytes = lanes(a, 8), lanes(b, 8)
            # FMLALB/T vector (NEON + SVE) and by-element/indexed
            acc16 = [self.random_acc(rng, 16) for _ in range(8)]
            for top in (0, 1):
                want = [fp8_dot_reference(
                    acc16[e], 16, [a_bytes[2 * e + top]],
                    [b_bytes[2 * e + top]], fpmr) for e in range(8)]
                for word, regs in (
                        (neon_fmlal(top, 0, 1, 2), "q"),
                        (sve_fmlal(top, 0, 1, 2), "z")):
                    cpu = run_words(
                        [word, RET],
                        lambda c, a=a, b=b, acc16=acc16, fpmr=fpmr,
                        regs=regs: (
                            setattr(c, "fpmr", fpmr),
                            getattr(c, regs).__setitem__(
                                0, pack(acc16, 16)),
                            getattr(c, regs).__setitem__(1, a),
                            getattr(c, regs).__setitem__(2, b)))
                    self.assertEqual(
                        lanes(getattr(cpu, regs)[0], 16), want)
                for index in (0, 3, 9, 15):
                    want = [fp8_dot_reference(
                        acc16[e], 16, [a_bytes[2 * e + top]],
                        [b_bytes[index]], fpmr) for e in range(8)]
                    for word, regs in (
                            (neon_fmlal_by(top, 0, 1, 2, index), "q"),
                            (sve_fmlal_indexed(top, 0, 1, 2, index),
                             "z")):
                        cpu = run_words(
                            [word, RET],
                            lambda c, a=a, b=b, acc16=acc16,
                            fpmr=fpmr, regs=regs: (
                                setattr(c, "fpmr", fpmr),
                                getattr(c, regs).__setitem__(
                                    0, pack(acc16, 16)),
                                getattr(c, regs).__setitem__(1, a),
                                getattr(c, regs).__setitem__(2, b)))
                        self.assertEqual(
                            lanes(getattr(cpu, regs)[0], 16), want)
            # FMLALLBB/BT/TB/TT vector and by-element/indexed
            acc32 = [self.random_acc(rng, 32) for _ in range(4)]
            for offset in range(4):
                want = [fp8_dot_reference(
                    acc32[e], 32, [a_bytes[4 * e + offset]],
                    [b_bytes[4 * e + offset]], fpmr)
                    for e in range(4)]
                for word, regs in (
                        (neon_fmlall(offset, 0, 1, 2), "q"),
                        (sve_fmlall(offset, 0, 1, 2), "z")):
                    cpu = run_words(
                        [word, RET],
                        lambda c, a=a, b=b, acc32=acc32, fpmr=fpmr,
                        regs=regs: (
                            setattr(c, "fpmr", fpmr),
                            getattr(c, regs).__setitem__(
                                0, pack(acc32, 32)),
                            getattr(c, regs).__setitem__(1, a),
                            getattr(c, regs).__setitem__(2, b)))
                    self.assertEqual(
                        lanes(getattr(cpu, regs)[0], 32), want)
                for index in (1, 7, 15):
                    want = [fp8_dot_reference(
                        acc32[e], 32, [a_bytes[4 * e + offset]],
                        [b_bytes[index]], fpmr) for e in range(4)]
                    for word, regs in (
                            (neon_fmlall_by(offset, 0, 1, 2, index),
                             "q"),
                            (sve_fmlall_indexed(offset, 0, 1, 2,
                                                index), "z")):
                        cpu = run_words(
                            [word, RET],
                            lambda c, a=a, b=b, acc32=acc32,
                            fpmr=fpmr, regs=regs: (
                                setattr(c, "fpmr", fpmr),
                                getattr(c, regs).__setitem__(
                                    0, pack(acc32, 32)),
                                getattr(c, regs).__setitem__(1, a),
                                getattr(c, regs).__setitem__(2, b)))
                        self.assertEqual(
                            lanes(getattr(cpu, regs)[0], 32), want)
            # FMMLA .s (2x8 by 8x2) and .h (per-segment 2x4/4x2)
            acc32 = [self.random_acc(rng, 32) for _ in range(4)]
            want = [fp8_dot_reference(
                acc32[row * 2 + col], 32,
                a_bytes[row * 8:row * 8 + 8],
                b_bytes[col * 8:col * 8 + 8], fpmr)
                for row in range(2) for col in range(2)]
            for word, regs in ((neon_fmmla(32, 0, 1, 2), "q"),
                               (sve_fmmla(32, 0, 1, 2), "z")):
                cpu = run_words(
                    [word, RET],
                    lambda c, a=a, b=b, acc32=acc32, fpmr=fpmr,
                    regs=regs: (
                        setattr(c, "fpmr", fpmr),
                        getattr(c, regs).__setitem__(
                            0, pack(acc32, 32)),
                        getattr(c, regs).__setitem__(1, a),
                        getattr(c, regs).__setitem__(2, b)))
                self.assertEqual(lanes(getattr(cpu, regs)[0], 32),
                                 want)
            acc16 = [self.random_acc(rng, 16) for _ in range(8)]
            want = []
            for seg in range(2):
                for row in range(2):
                    for col in range(2):
                        want.append(fp8_dot_reference(
                            acc16[seg * 4 + row * 2 + col], 16,
                            a_bytes[seg * 8 + row * 4:
                                    seg * 8 + row * 4 + 4],
                            b_bytes[seg * 8 + col * 4:
                                    seg * 8 + col * 4 + 4], fpmr))
            for word, regs in ((neon_fmmla(16, 0, 1, 2), "q"),
                               (sve_fmmla(16, 0, 1, 2), "z")):
                cpu = run_words(
                    [word, RET],
                    lambda c, a=a, b=b, acc16=acc16, fpmr=fpmr,
                    regs=regs: (
                        setattr(c, "fpmr", fpmr),
                        getattr(c, regs).__setitem__(
                            0, pack(acc16, 16)),
                        getattr(c, regs).__setitem__(1, a),
                        getattr(c, regs).__setitem__(2, b)))
                self.assertEqual(lanes(getattr(cpu, regs)[0], 16),
                                 want)


class FscaleTest(unittest.TestCase):
    def test_random_all_forms(self):
        rng = random.Random(229)
        for esize in (16, 32, 64):
            elements = 128 // esize
            a = [rng.getrandbits(esize) for _ in range(elements)]
            # exponent lanes: small signed values plus extremes
            b = [(rng.randint(-40, 40)) & ((1 << esize) - 1)
                 for _ in range(elements)]
            want = [fscale_reference(a[e], esize, b[e])
                    for e in range(elements)]
            # NEON (full width; .2d for esize 64)
            cpu = run_words(
                [neon_fscale(esize, 1, 0, 1, 2), RET],
                lambda c, a=a, b=b, esize=esize: (
                    c.q.__setitem__(1, pack(a, esize)),
                    c.q.__setitem__(2, pack(b, esize))))
            self.assertEqual(lanes(cpu.q[0], esize), want)
            if esize in (16, 32):
                half = elements // 2
                cpu = run_words(
                    [neon_fscale(esize, 0, 0, 1, 2), RET],
                    lambda c, a=a, b=b, esize=esize: (
                        c.q.__setitem__(1, pack(a, esize)),
                        c.q.__setitem__(2, pack(b, esize))))
                got = lanes(cpu.q[0], esize)
                self.assertEqual(got[:half], want[:half])
                self.assertEqual(got[half:], [0] * half)
            # SVE predicated (alternating active lanes)
            pg_mask = sum(1 << (e * (esize // 8))
                          for e in range(elements) if e % 2 == 0)
            cpu = run_words(
                [sve_fscale(esize, 1, 0, 2), RET],
                lambda c, a=a, b=b, esize=esize, pg_mask=pg_mask: (
                    c.p.__setitem__(1, pg_mask),
                    c.z.__setitem__(0, pack(a, esize)),
                    c.z.__setitem__(2, pack(b, esize))))
            got = lanes(cpu.z[0], esize)
            self.assertEqual(got, [want[e] if e % 2 == 0 else a[e]
                                   for e in range(elements)])
            # SME2 x2/x4 with a single exponent vector
            for count in (2, 4):
                groups = [[rng.getrandbits(esize)
                           for _ in range(elements)]
                          for _ in range(count)]
                cpu = run_words(
                    [sme_fscale(esize, count, 4, 2), RET],
                    lambda c, groups=groups, b=b, esize=esize: (
                        [c.z.__setitem__(4 + v,
                                         pack(groups[v], esize))
                         for v in range(len(groups))],
                        c.z.__setitem__(2, pack(b, esize))))
                for v in range(count):
                    want_v = [fscale_reference(groups[v][e], esize,
                                               b[e])
                              for e in range(elements)]
                    self.assertEqual(lanes(cpu.z[4 + v], esize),
                                     want_v)


class MovtLutv2Test(unittest.TestCase):
    def test_offsets_and_zeroing(self):
        chunks = [bytes(range(16 * i, 16 * i + 16)) for i in range(4)]
        # offset 0 zeroes the rest of ZT0
        cpu = run_words(
            [movt_zt(0, 5), RET],
            lambda c: (setattr(c, "zt", bytearray(b"\xAA" * 64)),
                       c.z.__setitem__(
                           5, int.from_bytes(chunks[0], "little"))))
        self.assertEqual(bytes(cpu.zt), chunks[0] + bytes(48))
        # nonzero offsets preserve the unindexed portions
        words = [movt_zt(i, 5 + i) for i in range(4)] + [RET]
        cpu = run_words(
            words,
            lambda c: [c.z.__setitem__(
                5 + i, int.from_bytes(chunks[i], "little"))
                for i in range(4)])
        self.assertEqual(bytes(cpu.zt), b"".join(chunks))
        cpu = run_words(
            [movt_zt(2, 5), RET],
            lambda c: (setattr(c, "zt", bytearray(b"\xAA" * 64)),
                       c.z.__setitem__(
                           5, int.from_bytes(chunks[2], "little"))))
        self.assertEqual(bytes(cpu.zt),
                         b"\xAA" * 32 + chunks[2] + b"\xAA" * 16)


class FmopaFp8Test(unittest.TestCase):
    def za_lane(self, cpu, tile, esize, row, col):
        byte_row = row * (esize // 8) + tile
        start = byte_row * 16 + col * (esize // 8)
        return int.from_bytes(
            cpu.za[start:start + esize // 8], "little")

    def test_known_answer_and_predicates(self):
        # E4M3: a row0 = [1,1,1,1], b col0 = [2,2,2,2] -> 8.0;
        # row 1 masked off by Pn, column 1 masked off by Pm.
        fpmr = make_fpmr(f8s1=1, f8s2=1)
        a = pack([0x38] * 4 + [0x40] * 12, 8)
        b = pack([0x40] * 4 + [0x38] * 12, 8)
        cpu = run_words(
            [fmopa_fp8(32, 0, 0, 1, 2, 3), RET],
            lambda c, a=a, b=b, fpmr=fpmr: (
                setattr(c, "fpmr", fpmr),
                c.p.__setitem__(0, 0b0001),      # only row 0
                c.p.__setitem__(1, 0x1101),      # not column 1
                c.z.__setitem__(2, a),
                c.z.__setitem__(3, b)))
        self.assertEqual(self.za_lane(cpu, 0, 32, 0, 0),
                         0x41000000)             # 8.0
        self.assertEqual(self.za_lane(cpu, 0, 32, 0, 1), 0)
        self.assertEqual(self.za_lane(cpu, 0, 32, 1, 0), 0)
        # column 2: b group [1,1,1,1] -> dot 4.0
        self.assertEqual(self.za_lane(cpu, 0, 32, 0, 2),
                         0x40800000)

    def test_random_tiles(self):
        rng = random.Random(233)
        for esize in (16, 32):
            n = 128 // esize
            per = esize // 8
            fpmr = make_fpmr(f8s1=1, f8s2=0, lscale=3, osm=1)
            a, b = rng.getrandbits(128), rng.getrandbits(128)
            a_bytes, b_bytes = lanes(a, 8), lanes(b, 8)
            tile = rng.randrange(esize // 8)
            acc = [[rng.getrandbits(esize) for _ in range(n)]
                   for _ in range(n)]
            # keep accumulators finite
            exp_bits, mant_bits = {16: (5, 10), 32: (8, 23)}[esize]
            for row in acc:
                for j in range(n):
                    if (row[j] >> mant_bits) & ((1 << exp_bits) - 1) \
                            == (1 << exp_bits) - 1:
                        row[j] &= ~(1 << (esize - 2))

            def setup(c, a=a, b=b, fpmr=fpmr, acc=acc, tile=tile,
                      esize=esize, n=n):
                c.fpmr = fpmr
                c.p[0] = (1 << 16) - 1
                c.p[1] = (1 << 16) - 1
                c.z[2], c.z[3] = a, b
                for i in range(n):
                    byte_row = i * (esize // 8) + tile
                    for j in range(n):
                        start = byte_row * 16 + j * (esize // 8)
                        c.za[start:start + esize // 8] = \
                            acc[i][j].to_bytes(esize // 8, "little")

            cpu = run_words(
                [fmopa_fp8(esize, tile, 0, 1, 2, 3), RET], setup)
            for i in range(n):
                for j in range(n):
                    want = fp8_dot_reference(
                        acc[i][j], esize,
                        a_bytes[i * per:(i + 1) * per],
                        b_bytes[j * per:(j + 1) * per], fpmr)
                    self.assertEqual(
                        self.za_lane(cpu, tile, esize, i, j), want,
                        (esize, tile, i, j))


class UnsupportedNeighbourTest(unittest.TestCase):
    def test_neighbours_report_unsupported(self):
        words = [
            0x458D6925,      # pmullb size=10 (reserved)
            0x4520E425,      # aesimc with nonzero Zn field (reserved)
            0xC08A8100,      # quad .b LUTI4, one index reg (reserved)
            0xC1000C00,      # smlall za.s[w8,0:3], z0.b, z0.b[3]
            0x4523E841,      # multi-vector aesemc, Zdn bit0 set
            0x4523F841,      # multi-vector pmull, Zdn bit0 set
            0x4522B420,      # bit-permute space with bit21 set
            0xC1621408,      # mixed-sign .d dot (does not exist)
            0xC1621418,      # mixed-sign .d dot, other combination
            0xC1221818,      # add za with bit3 set (reserved)
            0xC1A01C08,      # fadd za with bits4-3 set (reserved)
            0xCE60CC20,      # 0xCE three-register opcode 51 (reserved)
            0xCEC08820,      # 0xCE two-register opcode 34 (reserved)
            0xCE028C20,      # eor3 space with bit15 set (reserved)
            0x4E82FC20,      # neon fdot size=10 (reserved)
            0x64628020,      # sve fdot marker bit10 clear (reserved)
            0xC1221010,      # za fdot sign bits=10 (reserved)
            0xC1A21000,      # za fdot multiple, Zn field even
            0xC1320C80,      # za fmlal .h (FP8, not implemented)
            0xC1320480,      # za fmlall .s (FP8, not implemented)
            0x80A12010,      # fp8 fmops (does not exist)
            0x2EE2FC20,      # neon fscale .1d (does not exist)
            0x65098040,      # sve fscale size=00 (reserved)
            0xC124E060,      # sme fcvt .h, odd source pair base
            0xC04F07E0,      # movt with bits11-10 set (reserved)
            0x80812008,      # fmopa .s with bit3 set (reserved)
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
        # mrs x0, id_aa64zfr0_el1 ; mrs x1, id_aa64smfr0_el1 ;
        # mrs x2, id_aa64isar0_el1
        cpu = run_words([0xD5380480, 0xD53804A1, 0xD5380602, RET])
        zfr0, smfr0, isar0 = cpu.x[0], cpu.x[1], cpu.x[2]
        self.assertEqual(zfr0 & 0xF, 1)            # SVEver: SVE2
        self.assertEqual((zfr0 >> 4) & 0xF, 2)     # AES: SVE_AES2
        self.assertEqual((zfr0 >> 8) & 0xF, 1)     # BitPerm
        self.assertEqual((zfr0 >> 32) & 0xF, 1)    # SHA3
        self.assertEqual((zfr0 >> 40) & 0xF, 1)    # SM4
        self.assertEqual((smfr0 >> 56) & 0xF, 1)   # SMEver: SME2
        self.assertEqual((smfr0 >> 60) & 1, 1)     # LUTv2: yes
        self.assertEqual((smfr0 >> 42) & 1, 0)     # F16F16: not adv.
        self.assertEqual((smfr0 >> 48) & 1, 0)     # F64F64: not adv.
        # ISAR0 advertises exactly the implemented sets, at
        # their architectural field positions
        self.assertEqual((isar0 >> 4) & 0xF, 2)    # AES+PMULL
        self.assertEqual((isar0 >> 8) & 0xF, 1)    # SHA1
        self.assertEqual((isar0 >> 12) & 0xF, 2)   # SHA2: 256+512
        self.assertEqual((isar0 >> 16) & 0xF, 1)   # CRC32
        self.assertEqual((isar0 >> 20) & 0xF, 1)   # Atomic (LSE)
        self.assertEqual((isar0 >> 24) & 0xF, 0)   # TME: no
        self.assertEqual((isar0 >> 28) & 0xF, 0)   # RDM: no
        self.assertEqual((isar0 >> 32) & 0xF, 1)   # SHA3 NEON
        self.assertEqual((isar0 >> 36) & 0xF, 1)   # SM3 NEON
        self.assertEqual((isar0 >> 40) & 0xF, 1)   # SM4 NEON
        self.assertEqual((isar0 >> 44) & 0xF, 1)   # DP dot product
        self.assertEqual((isar0 >> 48) & 0xF, 0)   # FHM: no
        self.assertEqual((isar0 >> 52) & 0xF, 0)   # TS: no


if __name__ == "__main__":
    unittest.main()
