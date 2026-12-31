"""Golden tests: native C++ interpreter vs Python x86_min reference.

Each case is an assembly snippet (assembled with clang, Intel syntax)
plus initial regs/ymm/zmm/k/memory/flags.  The same bytes run in the
Python X86Min and in the compiled hostemu_cli; final
regs/flags/ymm/zmm/k/memory dumps must match exactly (bit-for-bit,
including float lanes).

Also: PE end-to-end (sample.aex via build_sample_pe) in C++ vs Python
NativeAEHost, with timing comparison at 128x128, and SEH / C++
exception parity (exception sample PE + synthetic FuncInfo4 /
vectored-handler / Rtl* images) vs Python seh.py.

Run: python3 golden_test.py [-v]   (builds hostemu_cli with g++ first)
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTEMU = os.path.dirname(HERE)
sys.path.insert(0, HOSTEMU)
from x86_min import X86Min, REGS, UnsupportedOpcode, Trap  # noqa: E402

CLI = os.path.join(tempfile.gettempdir(), "hostemu_cli_golden")
HALT = 0x7F3000000000
DATA = 0x20000


def build_cli():
    srcs = [os.path.join(HERE, f) for f in
            ("x86_64.cpp", "pe_pf.cpp", "hostemu_cli.cpp")]
    subprocess.run(["g++", "-std=c++17", "-O2", "-o", CLI] + srcs,
                   check=True)


def assemble(asm):
    with tempfile.TemporaryDirectory() as td:
        obj = os.path.join(td, "t.o")
        binf = os.path.join(td, "t.bin")
        subprocess.run(
            ["clang", "-x", "assembler", "-target",
             "x86_64-pc-windows-msvc", "-c", "-", "-o", obj],
            input=(".intel_syntax noprefix\n" + asm + "\n").encode(),
            check=True, capture_output=True)
        subprocess.run(["objcopy", "-O", "binary", "-j", ".text", obj, binf],
                       check=True, capture_output=True)
        with open(binf, "rb") as f:
            return f.read()


def f32x4(*v):
    return struct.pack("<4f", *v) + bytes(16)


def f64x2(*v):
    return struct.pack("<2d", *v) + bytes(16)


def i8x16(*v):
    return bytes(v) + bytes(16)


def f32x16(*v):
    return struct.pack("<16f", *v)


def f64x8(*v):
    return struct.pack("<8d", *v)


def i32x16(*v):
    return struct.pack("<16i", *v)


def u64x8(*v):
    return struct.pack("<8Q", *v)


def hb(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


def h16(*vals):
    return struct.pack("<%dH" % len(vals), *vals)



def amx_cfg(shapes, start_row=0):
    buf = bytearray(64)
    buf[0] = 1
    buf[1] = start_row
    for i, (rows, colsb) in enumerate(shapes):
        struct.pack_into("<H", buf, 16 + 2 * i, colsb)
        buf[48 + i] = rows
    return bytes(buf)

def evex_minmax(dest, src1, src2, imm, pp=1, w=0, ll=0, op=0x52,
                mask=0, zeroing=False, broadcast=False, mem=False):
    """AVX10.2 VMINMAX EVEX 0F3A 52/53 as a .byte asm line
    (clang here does not assemble the mnemonic)."""
    p0 = 0xF0 | 3
    p1 = (w << 7) | ((~src1 & 0xF) << 3) | (1 << 2) | pp
    p2 = (int(zeroing) << 7) | (ll << 5) | (int(broadcast) << 4) \
        | (1 << 3) | mask
    modrm = ((0 if mem else 3) << 6) | (dest << 3) | src2
    bs = [0x62, p0, p1, p2, op, modrm, imm]
    return ".byte " + ",".join(hex(b) for b in bs)


# (name, asm, init) init keys: regs{idx:val}, ymm{idx:32bytes},
# zmm{idx:64bytes}, k{idx:val}, mem{addr:bytes}, flags "cf pf af zf sf of df"
CASES = [
    ("alu64", "mov rax, 0x7fffffffffffffff\n add rax, 1\n ret", {}),
    ("alu32_zeroext", "mov rax, -1\n mov eax, 5\n ret", {}),
    ("alu8_high", "mov rax, 0x1122334455667788\n mov ah, 0x99\n add al, 1\n ret", {}),
    ("adc_sbb", "stc\n mov rax, 10\n adc rax, 5\n stc\n sbb rax, 3\n ret", {}),
    ("imul3", "mov rax, -7\n imul rax, rax, 6\n ret", {}),
    ("mul64", "mov rax, 0x100000000\n mov rcx, 0x100000000\n mul rcx\n ret", {}),
    ("div64", "mov rax, 100\n xor edx, edx\n mov ecx, 7\n div rcx\n ret", {}),
    ("idiv64", "mov rax, -100\n cqo\n mov ecx, 7\n idiv rcx\n ret", {}),
    ("shifts", "mov rax, 0x8000000000000001\n shl rax, 1\n sar rax, 3\n shr rax, 2\n rol rax, 5\n ror rax, 5\n ret", {}),
    ("shift_cl", "mov rax, 1\n mov ecx, 63\n shl rax, cl\n ret", {}),
    ("cmov_setcc", "cmp rax, rbx\n cmovl rax, rbx\n setg cl\n movzx ecx, cl\n ret",
     {"regs": {0: 3, 3: 9}}),
    ("jcc_loop", "xor eax, eax\n mov ecx, 10\n1: add rax, rcx\n dec ecx\n jne 1b\n ret", {}),
    ("call_ret", "call 1f\n add rax, 1\n ret\n1: mov rax, 41\n ret", {}),
    ("push_pop", "push 0x1234\n pop rax\n push rax\n pop rbx\n ret", {}),
    ("lea_sib", "lea rax, [rbx + rcx*4 + 0x20]\n ret",
     {"regs": {3: 0x1000, 1: 3}}),
    ("mem_rw", "mov rax, [0x20000]\n add rax, [0x20008]\n mov [0x20010], rax\n ret",
     {"mem": {DATA: struct.pack("<QQ", 111, 222)},
      "dumps": [(DATA, 24)]}),
    ("movzx_sx", "movzx eax, byte ptr [0x20000]\n movsx rbx, word ptr [0x20002]\n movsxd rcx, dword ptr [0x20004]\n ret",
     {"mem": {DATA: bytes([0x80, 0, 0x00, 0x80, 0xff, 0xff, 0xff, 0x7f])}}),
    ("bt_family", "mov rax, 0\n bts rax, 40\n btc rax, 40\n btr rax, 40\n bt rax, 40\n ret", {}),
    ("bsf_bsr", "mov rax, 0x1000\n bsf rbx, rax\n bsr rcx, rax\n tzcnt rdx, rax\n lzcnt rsi, rax\n popcnt rdi, rax\n ret", {}),
    ("xadd_cmpxchg", "mov rax, 5\n mov rbx, 7\n xadd rax, rbx\n mov rcx, 12\n cmpxchg rbx, rcx\n ret", {}),
    ("bswap", "mov rax, 0x1122334455667788\n bswap rax\n ret", {}),
    ("crc32", "mov eax, 0xffffffff\n crc32 rax, rbx\n ret",
     {"regs": {3: 0x12345678}}),
    ("rep_movsb", "mov rsi, 0x20000\n mov rdi, 0x20100\n mov ecx, 16\n rep movsb\n ret",
     {"mem": {DATA: bytes(range(16))}, "dumps": [(DATA + 0x100, 16)]}),
    ("rep_stosb", "mov rdi, 0x20000\n mov al, 0x5a\n mov ecx, 8\n rep stosb\n ret",
     {"dumps": [(DATA, 8)]}),
    ("repne_scasb", "mov rdi, 0x20000\n mov al, 3\n mov ecx, 16\n repne scasb\n ret",
     {"mem": {DATA: bytes(range(16))}}),
    ("enter_leave", "enter 0x20, 0\n mov rax, 9\n leave\n ret", {}),
    ("cbw_cqo", "mov rax, -5\n cqo\n mov rbx, rdx\n ret", {}),
    ("neg_not_inc", "mov rax, 5\n neg rax\n not rax\n inc rax\n dec rax\n ret", {}),
    ("test_flags", "mov rax, 0x8000\n test rax, rax\n ret", {}),
    # SSE
    ("addps", "addps xmm0, xmm1\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(10, 20, 30, 40)}}),
    ("mulpd", "mulpd xmm0, xmm1\n ret",
     {"ymm": {0: f64x2(1.5, -2), 1: f64x2(4, 0.5)}}),
    ("divss", "divss xmm0, xmm1\n ret",
     {"ymm": {0: f32x4(7, 9, 9, 9), 1: f32x4(2, 3, 3, 3)}}),
    ("sqrtps", "sqrtps xmm0, xmm1\n ret",
     {"ymm": {1: f32x4(4, 9, 16, 2)}}),
    ("minmaxps", "minps xmm0, xmm1\n maxps xmm2, xmm1\n ret",
     {"ymm": {0: f32x4(1, 5, 3, 9), 1: f32x4(2, 4, 3, 1),
              2: f32x4(1, 5, 3, 9)}}),
    ("cmpps", "cmpps xmm0, xmm1, 1\n ret",
     {"ymm": {0: f32x4(1, 5, 3, 9), 1: f32x4(2, 4, 3, 1)}}),
    ("shufps", "shufps xmm0, xmm1, 0x1b\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(5, 6, 7, 8)}}),
    ("unpcklps", "unpcklps xmm0, xmm1\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(5, 6, 7, 8)}}),
    ("movmskps", "movmskps eax, xmm0\n ret",
     {"ymm": {0: f32x4(-1, 2, -3, 4)}}),
    ("cvtss2sd", "cvtss2sd xmm0, xmm1\n cvtsd2ss xmm2, xmm0\n ret",
     {"ymm": {1: f32x4(1.25, 0, 0, 0)}}),
    ("cvtsi2sd", "mov rax, -42\n cvtsi2sd xmm0, rax\n cvttsd2si rbx, xmm0\n ret", {}),
    ("cvttps2dq", "cvttps2dq xmm0, xmm1\n cvtdq2ps xmm2, xmm0\n ret",
     {"ymm": {1: f32x4(1.9, -2.9, 3.5, 100)}}),
    ("ucomiss", "ucomiss xmm0, xmm1\n ret",
     {"ymm": {0: f32x4(1, 0, 0, 0), 1: f32x4(2, 0, 0, 0)}}),
    ("paddb_sat", "paddusb xmm0, xmm1\n psubsb xmm2, xmm1\n ret",
     {"ymm": {0: i8x16(*([200] * 16)), 1: i8x16(*([100] * 16)),
              2: i8x16(*([10] * 16))}}),
    ("pmullw", "pmullw xmm0, xmm1\n pmulhw xmm2, xmm1\n ret",
     {"ymm": {0: struct.pack("<8h", *range(8)) + bytes(16),
              1: struct.pack("<8h", *([1000] * 8)) + bytes(16),
              2: struct.pack("<8h", *range(8)) + bytes(16)}}),
    ("pcmpeqb", "pcmpeqb xmm0, xmm1\n pmovmskb eax, xmm0\n ret",
     {"ymm": {0: i8x16(*range(16)), 1: i8x16(*([0, 1, 9, 3] + [0] * 12))}}),
    ("pshufd", "pshufd xmm0, xmm1, 0x1b\n ret",
     {"ymm": {1: f32x4(1, 2, 3, 4)}}),
    ("psllw_imm", "psllw xmm0, 3\n psraw xmm0, 1\n ret",
     {"ymm": {0: struct.pack("<8h", *range(8)) + bytes(16)}}),
    ("pslldq", "pslldq xmm0, 4\n psrldq xmm0, 2\n ret",
     {"ymm": {0: i8x16(*range(16))}}),
    ("packsswb", "packsswb xmm0, xmm1\n ret",
     {"ymm": {0: struct.pack("<8h", 1000, -1000, 5, -5, 127, -128, 0, 300) + bytes(16),
              1: struct.pack("<8h", *([7] * 8)) + bytes(16)}}),
    ("punpcklbw", "punpcklbw xmm0, xmm1\n ret",
     {"ymm": {0: i8x16(*range(16)), 1: i8x16(*range(16, 32))}}),
    ("pavgb", "pavgb xmm0, xmm1\n psadbw xmm2, xmm1\n ret",
     {"ymm": {0: i8x16(*([10] * 16)), 1: i8x16(*([20] * 16)),
              2: i8x16(*([30] * 16))}}),
    ("movd_xmm", "mov eax, 0xdeadbeef\n movd xmm0, eax\n movd ebx, xmm0\n ret", {}),
    # 66 0F 7E is a store (movd r/m32, xmm); REX.W movq store;
    # F3 0F 7E movq xmm, r/m64 load.  Direction measured with
    # the real MSX1PaletteQuantizer .aex (extent_hint rect read
    # via movd r12d, xmm6); both interpreters had it reversed,
    # which parity alone could not catch.
    ("movd_movq_dir",
     "mov rax, 0x1122334455667788\n movq xmm0, rax\n"
     " movd ebx, xmm0\n movq rcx, xmm0\n"
     " movd dword ptr [0x20000], xmm0\n"
     " movq xmm1, qword ptr [0x20000]\n ret",
     {"dumps": [(DATA, 8)]}),
    ("movss_mem", "movss xmm0, dword ptr [0x20000]\n addss xmm0, xmm0\n movss dword ptr [0x20004], xmm0\n ret",
     {"mem": {DATA: struct.pack("<f", 1.5)}, "dumps": [(DATA, 8)]}),
    ("haddps", "haddps xmm0, xmm1\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(5, 6, 7, 8)}}),
    # SSSE3/SSE4.1
    ("pshufb", "pshufb xmm0, xmm1\n ret",
     {"ymm": {0: i8x16(*range(16)),
              1: i8x16(15, 14, 0x80, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)}}),
    ("phaddw", "phaddw xmm0, xmm1\n ret",
     {"ymm": {0: struct.pack("<8h", *range(8)) + bytes(16),
              1: struct.pack("<8h", *range(8, 16)) + bytes(16)}}),
    ("pmaddubsw", "pmaddubsw xmm0, xmm1\n ret",
     {"ymm": {0: i8x16(*([10] * 16)), 1: i8x16(*([3] * 16))}}),
    ("pabsd", "pabsd xmm0, xmm1\n ret",
     {"ymm": {1: struct.pack("<4i", -5, 5, -2147483648, 0) + bytes(16)}}),
    ("pmovsxbd", "pmovsxbd xmm0, xmm1\n ret",
     {"ymm": {1: i8x16(0x80, 0x7f, 1, 0xff, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)}}),
    ("pmovzxwd", "pmovzxwd xmm0, xmm1\n ret",
     {"ymm": {1: struct.pack("<8H", *range(8)) + bytes(16)}}),
    ("ptest", "ptest xmm0, xmm1\n ret",
     {"ymm": {0: i8x16(*([0xff] * 16)), 1: i8x16(*([0] * 16))}}),
    ("roundps", "roundps xmm0, xmm1, 1\n ret",
     {"ymm": {1: f32x4(1.5, -1.5, 2.4, 2.6)}}),
    ("blendps", "blendps xmm0, xmm1, 0x5\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(5, 6, 7, 8)}}),
    ("pblendw", "pblendw xmm0, xmm1, 0xaa\n ret",
     {"ymm": {0: struct.pack("<8h", *range(8)) + bytes(16),
              1: struct.pack("<8h", *range(8, 16)) + bytes(16)}}),
    ("palignr", "palignr xmm0, xmm1, 4\n ret",
     {"ymm": {0: i8x16(*range(16, 32)), 1: i8x16(*range(16))}}),
    ("extractps", "extractps eax, xmm0, 2\n pinsrd xmm1, eax, 1\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4)}}),
    ("dpps", "dpps xmm0, xmm1, 0xff\n ret",
     {"ymm": {0: f32x4(1, 2, 3, 4), 1: f32x4(5, 6, 7, 8)}}),
    ("pminsd", "pminsd xmm0, xmm1\n pmaxud xmm2, xmm1\n ret",
     {"ymm": {0: struct.pack("<4i", 5, -5, 9, 0) + bytes(16),
              1: struct.pack("<4i", 3, -9, 9, 1) + bytes(16),
              2: struct.pack("<4I", 5, 5, 9, 0) + bytes(16)}}),
    ("pmulld", "pmulld xmm0, xmm1\n ret",
     {"ymm": {0: struct.pack("<4i", 100000, -3, 7, 0) + bytes(16),
              1: struct.pack("<4i", 100000, 3, -7, 5) + bytes(16)}}),
    # AVX
    ("vaddps256", "vaddps ymm0, ymm1, ymm2\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8)),
              2: struct.pack("<8f", *range(8, 16))}}),
    ("vmulpd256", "vmulpd ymm0, ymm1, ymm2\n ret",
     {"ymm": {1: struct.pack("<4d", 1, 2, 3, 4),
              2: struct.pack("<4d", 10, 20, 30, 40)}}),
    ("vxorps128_zeroupper", "vxorps xmm0, xmm1, xmm2\n ret",
     {"ymm": {0: bytes([0xaa] * 32), 1: f32x4(1, 2, 3, 4),
              2: f32x4(1, 2, 3, 4)}}),
    ("vbroadcastss", "vbroadcastss ymm0, xmm1\n ret",
     {"ymm": {1: f32x4(3.5, 0, 0, 0)}}),
    ("vperm2f128", "vperm2f128 ymm0, ymm1, ymm2, 0x21\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8)),
              2: struct.pack("<8f", *range(8, 16))}}),
    ("vinsertf128", "vinsertf128 ymm0, ymm1, xmm2, 1\n vextractf128 xmm3, ymm0, 1\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8)), 2: f32x4(9, 9, 9, 9)}}),
    ("vzeroupper", "vzeroupper\n ret",
     {"ymm": {0: bytes([0xaa] * 32), 5: bytes([0xbb] * 32)}}),
    ("vpaddd256", "vpaddd ymm0, ymm1, ymm2\n ret",
     {"ymm": {1: struct.pack("<8i", *range(8)),
              2: struct.pack("<8i", *range(8, 16))}}),
    ("vpshufb256", "vpshufb ymm0, ymm1, ymm2\n ret",
     {"ymm": {1: bytes(range(32)), 2: bytes([15] * 32)}}),
    ("vshufps256", "vshufps ymm0, ymm1, ymm2, 0x1b\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8)),
              2: struct.pack("<8f", *range(8, 16))}}),
    ("vbroadcastsd", "vbroadcastsd ymm0, xmm1\n ret",
     {"ymm": {1: f64x2(2.5, 0)}}),
    ("vpermilps", "vpermilps ymm0, ymm1, 0x1b\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8))}}),
    # x87
    ("x87_fld_add", "fld qword ptr [0x20000]\n fadd qword ptr [0x20008]\n fstp qword ptr [0x20010]\n ret",
     {"mem": {DATA: struct.pack("<dd", 1.5, 2.25)}, "dumps": [(DATA, 24)]}),
    ("x87_fild", "fild dword ptr [0x20000]\n fistp dword ptr [0x20004]\n ret",
     {"mem": {DATA: struct.pack("<i", -77)}, "dumps": [(DATA, 8)]}),
    ("x87_sqrt", "fld1\n fld1\n faddp\n fsqrt\n fstp qword ptr [0x20000]\n ret",
     {"dumps": [(DATA, 8)]}),
    ("x87_fcomi", "fld qword ptr [0x20000]\n fld qword ptr [0x20008]\n fcomip st, st(1)\n ret",
     {"mem": {DATA: struct.pack("<dd", 3.0, 2.0)}}),
    # FMA (VEX)
    ("fma132ps", "vfmadd132ps ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<8f", *([2.0] * 8)),
              1: struct.pack("<8f", *range(8)),
              2: struct.pack("<8f", *([3.0] * 8))}}),
    ("fma213pd", "vfmadd213pd ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<4d", 2, 3, 4, 5),
              1: struct.pack("<4d", 10, 20, 30, 40),
              2: struct.pack("<4d", 1, 1, 1, 1)}}),
    ("fma231ss", "vfmadd231ss xmm0, xmm1, xmm2\n ret",
     {"ymm": {0: f32x4(2, 9, 9, 9), 1: f32x4(10, 0, 0, 0),
              2: f32x4(3, 0, 0, 0)}}),
    ("fnmadd231pd", "vfnmadd231pd ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<4d", *([2.0] * 4)),
              1: struct.pack("<4d", *([10.0] * 4)),
              2: struct.pack("<4d", *([3.0] * 4))}}),
    ("fmaddsub132ps", "vfmaddsub132ps ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<8f", *([2.0] * 8)),
              1: struct.pack("<8f", *([10.0] * 8)),
              2: struct.pack("<8f", *([3.0] * 8))}}),
    ("fmsubadd213ps", "vfmsubadd213ps ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<8f", *([2.0] * 8)),
              1: struct.pack("<8f", *([10.0] * 8)),
              2: struct.pack("<8f", *([3.0] * 8))}}),
    ("fnmsub132sd", "vfnmsub132sd xmm0, xmm1, xmm2\n ret",
     {"ymm": {0: f64x2(2, 9), 1: f64x2(10, 0), 2: f64x2(3, 0)}}),
    ("fma_edge_ps", "vfmadd231ps ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<8f", 1, -0.0, 5, 1e30, 0, 2, -3, 1),
              1: struct.pack("<8f", float("inf"), 0.0, 1e-30, 1e10,
                              -0.0, float("nan"), 4, 0.1),
              2: struct.pack("<8f", 0, 5, 1e-30, 1e10, -0.0, 2, -0.0,
                              0.3)}}),
    ("fma_round_ps", "vfmadd231ps ymm0, ymm1, ymm2\n ret",
     {"ymm": {0: struct.pack("<8f", *([1.0] * 8)),
              1: struct.pack("<8f", *([1.0000001] * 8)),
              2: struct.pack("<8f", *([1.0000001] * 8))}}),
    # BMI1/BMI2/ADX
    ("bmi_andn", "andn rax, rbx, rcx\n andn eax, ebx, ecx\n ret",
     {"regs": {3: 0xF0F0F0F0, 1: 0xFF00FF00}}),
    ("bmi_bextr", "bextr rax, rbx, rcx\n ret",
     {"regs": {3: 0xABCDE, 1: (8 << 8) | 4}}),
    ("bmi_bls", "blsi rax, rbx\n blsmsk rcx, rbx\n blsr rdx, rbx\n ret",
     {"regs": {3: 0x50}}),
    ("bmi_blsi_zero", "xor ebx, ebx\n blsi rax, rbx\n ret", {}),
    ("bmi_bzhi", "bzhi rax, rbx, rcx\n ret",
     {"regs": {3: 0xFF, 1: 4}}),
    ("bmi_bzhi_big", "bzhi rax, rbx, rcx\n ret",
     {"regs": {3: 0xFF, 1: 100}}),
    ("bmi_pdep_pext", "pdep rax, rbx, rcx\n pext rdx, rbx, rcx\n ret",
     {"regs": {3: 0b1011, 1: 0b10101010}}),
    ("bmi_mulx", "mulx rax, rdx, rbx\n ret",
     {"regs": {3: 0xFFFFFFFFFFFFFFFF, 2: 2}}),
    ("bmi_rorx", "rorx rax, rbx, 8\n ret",
     {"regs": {3: 0x0123456789ABCDEF}}),
    ("bmi_shifts", "sarx rax, rbx, rcx\n shlx rdx, rbx, rcx\n shrx rsi, rbx, rcx\n ret",
     {"regs": {3: (-256) & 0xFFFFFFFFFFFFFFFF, 1: 4}}),
    ("adcx_adox", "stc\n adcx rax, rbx\n ret",
     {"regs": {0: 10, 3: 5}}),
    ("adox_of", "mov eax, 0x7fffffff\n add eax, 1\n mov eax, 10\n adox rax, rbx\n ret",
     {"regs": {3: 5}}),
    ("bmi_mem", "andn rax, rbx, qword ptr [0x20000]\n ret",
     {"regs": {3: 0xF0F0}, "mem": {DATA: struct.pack("<Q", 0xFF00)}}),
    # AES-NI / VAES / PCLMULQDQ / SHA-NI
    ("aesenc", "aesenc xmm0, xmm1\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("aesenclast", "aesenclast xmm0, xmm1\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("aesdec", "aesdec xmm0, xmm1\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("aesdeclast", "aesdeclast xmm0, xmm1\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("aesimc", "aesimc xmm0, xmm1\n ret",
     {"ymm": {1: bytes(range(0, 256, 0x11)) + bytes(16)}}),
    ("aeskeygenassist", "aeskeygenassist xmm0, xmm1, 1\n ret",
     {"ymm": {1: bytes(range(0, 256, 0x11)) + bytes(16)}}),
    ("vaesenc256", "vaesenc ymm0, ymm1, ymm2\n ret",
     {"ymm": {1: bytes(range(0, 256, 0x11)) * 2,
              2: bytes(range(16)) * 2}}),
    ("vaesdec128", "vaesdec xmm0, xmm1, xmm2\n ret",
     {"ymm": {0: bytes([0xAA] * 32),
              1: bytes(range(0, 256, 0x11)) + bytes(16),
              2: bytes(range(16)) + bytes(16)}}),
    ("pclmulqdq_11", "pclmulqdq xmm0, xmm1, 0x11\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("pclmulqdq_01", "pclmulqdq xmm0, xmm1, 0x01\n ret",
     {"ymm": {0: bytes(range(0, 256, 0x11)) + bytes(16),
              1: bytes(range(16)) + bytes(16)}}),
    ("vpclmulqdq256", "vpclmulqdq ymm0, ymm1, ymm2, 0x10\n ret",
     {"ymm": {1: bytes(range(0, 256, 0x11)) * 2,
              2: bytes(range(16)) * 2}}),
    ("sha1rnds4", "sha1rnds4 xmm0, xmm1, 0\n ret",
     {"ymm": {0: struct.pack("<4I", 0x67452301, 0xEFCDAB89, 0x98BADCFE,
                             0x10325476) + bytes(16),
              1: struct.pack("<4I", 0xC3D2E1F0, 0, 0, 0) + bytes(16)}}),
    ("sha1rnds4_2", "sha1rnds4 xmm0, xmm1, 2\n ret",
     {"ymm": {0: struct.pack("<4I", 0x67452301, 0xEFCDAB89, 0x98BADCFE,
                             0x10325476) + bytes(16),
              1: struct.pack("<4I", 0xC3D2E1F0, 0, 0, 0) + bytes(16)}}),
    ("sha1nexte_msg", "sha1nexte xmm0, xmm1\n sha1msg1 xmm2, xmm1\n sha1msg2 xmm3, xmm1\n ret",
     {"ymm": {0: struct.pack("<4I", 0x67452301, 0xEFCDAB89, 0x98BADCFE,
                             0x10325476) + bytes(16),
              1: struct.pack("<4I", 0xC3D2E1F0, 0, 0, 0) + bytes(16),
              2: struct.pack("<4I", 0x61626380, 0, 0, 0) + bytes(16),
              3: struct.pack("<4I", 0x61626380, 0, 0, 0) + bytes(16)}}),
    ("sha256rnds2", "sha256rnds2 xmm2, xmm1\n ret",
     {"ymm": {0: struct.pack("<4I", 0x61626380, 0, 0, 0) + bytes(16),
              1: struct.pack("<4I", 0x510E527F, 0x9B05688C, 0x1F83D9AB,
                             0x5BE0CD19) + bytes(16),
              2: struct.pack("<4I", 0x6A09E667, 0xBB67AE85, 0x3C6EF372,
                             0xA54FF53A) + bytes(16)}}),
    ("sha256msg", "sha256msg1 xmm0, xmm1\n sha256msg2 xmm2, xmm1\n ret",
     {"ymm": {0: struct.pack("<4I", 0x61626380, 0, 0, 0) + bytes(16),
              1: struct.pack("<4I", 0x6A09E667, 0xBB67AE85, 0x3C6EF372,
                             0xA54FF53A) + bytes(16),
              2: struct.pack("<4I", 0x61626380, 0, 0, 0) + bytes(16)}}),
    # AVX2 gather (VSIB) + mask clear
    ("gather_vex_dps", "vgatherdps ymm0, [rbx+ymm1*4], ymm2\n ret",
     {"regs": {3: DATA},
      "mem": {DATA: struct.pack("<8f", *[i * 10.0 for i in range(8)])},
      "ymm": {0: struct.pack("<8f", *([999.0] * 8)),
              1: struct.pack("<8i", *range(8)),
              2: struct.pack("<8I", 0x80000000, 0, 0x80000000, 0,
                             0x80000000, 0, 0x80000000, 0)}}),
    ("gather_vex_qd", "vpgatherqd xmm0, [rbx+xmm1*8], xmm2\n ret",
     {"regs": {3: DATA},
      "mem": {DATA: struct.pack("<4Q", 10, 20, 30, 40)},
      "ymm": {0: struct.pack("<4I", 9, 9, 9, 9) + bytes(16),
              1: struct.pack("<4q", 3, 2, 1, 0) + bytes(16),
              2: struct.pack("<4I", 0xFFFFFFFF, 0, 0xFFFFFFFF, 0) +
                 bytes(16)}}),
    # k-register ops (VEX-encoded)
    ("kmov_w", "kmovw k1, eax\n kmovw eax, k1\n ret",
     {"regs": {0: 0x1234A5A5}}),
    ("kmov_q", "kmovq k1, rax\n kmovq rax, k1\n ret",
     {"regs": {0: 0xDEADBEEF12345678}}),
    ("k_logic", "kandw k1, k2, k3\n kandnw k4, k2, k3\n korw k5, k2, k3\n kxorw k6, k2, k3\n kxnorw k7, k2, k3\n ret",
     {"k": {2: 0xFF00, 3: 0x0FF0}}),
    ("kadd_not_unpck", "kaddw k1, k2, k3\n knotw k4, k2\n kunpckbw k5, k2, k3\n ret",
     {"k": {2: 0x00FF, 3: 0x0F0F}}),
    ("kshift", "kshiftlw k1, k2, 3\n kshiftrq k3, k2, 4\n ret",
     {"k": {2: 0xFF00}}),
    ("ktest", "kortestw k1, k2\n ktestw k1, k2\n ret",
     {"k": {1: 0xFF00, 2: 0x0FF0}}),
    ("kmov_mem", "kmovw word ptr [0x20000], k1\n kmovw k2, word ptr [0x20000]\n ret",
     {"k": {1: 0xA5A5}, "dumps": [(DATA, 4)]}),
    ("kmov_b_d", "kmovb k1, eax\n kmovd k2, eax\n kmovb eax, k1\n ret",
     {"regs": {0: 0x12345678}}),
    # EVEX / AVX-512
    ("evex_addps_zmm", "vaddps zmm0, zmm1, zmm2\n ret",
     {"zmm": {1: f32x16(*range(16)), 2: f32x16(*([100.0] * 16))}}),
    ("evex_addps_mask", "vaddps zmm0{k1}, zmm1, zmm2\n ret",
     {"zmm": {0: f32x16(*([999.0] * 16)), 1: f32x16(*range(16)),
              2: f32x16(*([100.0] * 16))}, "k": {1: 0x00FF}}),
    ("evex_addps_maskz", "vaddps zmm0{k1}{z}, zmm1, zmm2\n ret",
     {"zmm": {0: f32x16(*([999.0] * 16)), 1: f32x16(*range(16)),
              2: f32x16(*([100.0] * 16))}, "k": {1: 0x00FF}}),
    ("evex_ext_regs", "vaddps zmm16, zmm17, zmm18\n vmovaps zmm31, zmm30\n ret",
     {"zmm": {17: f32x16(*([1.0] * 16)), 18: f32x16(*([2.0] * 16)),
              30: f32x16(*range(16))}}),
    ("evex_broadcast_mem", "vaddps zmm0, zmm1, dword ptr [rbx]{1to16}\n ret",
     {"regs": {3: DATA}, "mem": {DATA: struct.pack("<f", 5.0)},
      "zmm": {1: f32x16(*([1.0] * 16))}}),
    ("evex_broadcast_pd", "vaddpd zmm0, zmm1, qword ptr [rbx]{1to8}\n ret",
     {"regs": {3: DATA}, "mem": {DATA: struct.pack("<d", 5.0)},
      "zmm": {1: f64x8(*([1.0] * 8))}}),
    ("evex_disp8_load", "vmovaps zmm0, zmmword ptr [rbx+64]\n ret",
     {"regs": {3: DATA},
      "mem": {DATA + 64: struct.pack("<16f", *range(16))}}),
    ("evex_store_masked", "vmovaps zmmword ptr [rbx]{k1}, zmm0\n ret",
     {"regs": {3: DATA}, "k": {1: 0x00FF},
      "zmm": {0: f32x16(*range(16))}, "dumps": [(DATA, 64)]}),
    ("evex_load_masked", "vmovaps zmm0{k1}, zmmword ptr [rbx]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x0F0F},
      "mem": {DATA: struct.pack("<16f", *range(16))},
      "zmm": {0: f32x16(*([999.0] * 16))}}),
    ("evex_mul_div_pd", "vmulpd zmm0, zmm1, zmm2\n vdivpd zmm3, zmm1, zmm2\n ret",
     {"zmm": {1: f64x8(1, 2, 3, 4, 5, 6, 7, 8),
              2: f64x8(2, 2, 2, 2, 0, -1, 4, 8)}}),
    ("evex_minmax_sqrt", "vminps zmm0, zmm1, zmm2\n vmaxps zmm3, zmm1, zmm2\n vsqrtps zmm4, zmm1\n ret",
     {"zmm": {1: f32x16(*[float(i) for i in range(16)]),
              2: f32x16(*([8.0] * 16))}}),
    ("evex_cmp_k", "vcmpps k1, zmm0, zmm1, 1\n vpcmpd k2, zmm0, zmm1, 2\n ret",
     {"zmm": {0: f32x16(*range(16)), 1: f32x16(*([8.0] * 16))}}),
    ("evex_pcmpeq_gt_k", "vpcmpeqd k1, zmm0, zmm1\n vpcmpgtb k2, zmm0, zmm1\n ret",
     {"zmm": {0: i32x16(*range(16)),
              1: i32x16(*([8] * 16))}}),
    ("evex_scalar", "vaddss xmm0{k1}, xmm1, xmm2\n vmovss xmm3, xmm1, xmm2\n ret",
     {"k": {1: 0},
      "zmm": {0: f32x4(9, 9, 9, 9) + bytes(48),
              1: f32x4(1, 2, 3, 4) + bytes(48),
              2: f32x4(10, 0, 0, 0) + bytes(48)}}),
    ("evex_cvt_scalar", "vcvtsi2sd xmm0, xmm1, rax\n vcvttsd2si rbx, xmm0\n vucomiss xmm1, xmm2\n ret",
     {"regs": {0: (-42) & 0xFFFFFFFFFFFFFFFF},
      "zmm": {1: f32x4(1, 0, 0, 0) + bytes(48),
              2: f32x4(2, 0, 0, 0) + bytes(48)}}),
    ("evex_fma_bcast_mask",
     "vfmadd132ps zmm0{k1}, zmm1, dword ptr [rbx]{1to16}\n ret",
     {"regs": {3: DATA}, "mem": {DATA: struct.pack("<f", 3.0)},
      "k": {1: 0x000F},
      "zmm": {0: f32x16(*([2.0] * 16)), 1: f32x16(*([10.0] * 16))}}),
    ("evex_fma231pd", "vfmadd231pd zmm0, zmm1, zmm2\n ret",
     {"zmm": {0: f64x8(*([2.0] * 8)), 1: f64x8(*([10.0] * 8)),
              2: f64x8(*([3.0] * 8))}}),
    ("evex_gather_dps", "vgatherdps zmm0{k1}, [rbx+zmm1*4]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x5555},
      "mem": {DATA: struct.pack("<16f", *range(16))},
      "zmm": {0: f32x16(*([999.0] * 16)), 1: i32x16(*range(16))}}),
    ("evex_gather_qq", "vpgatherqq zmm0{k1}, [rbx+zmm1*8]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x55},
      "mem": {DATA: struct.pack("<8Q", *range(8))},
      "zmm": {0: u64x8(*([999] * 8)),
              1: u64x8(7, 6, 5, 4, 3, 2, 1, 0)}}),
    ("evex_permt2", "vpermt2ps zmm0, zmm1, zmm2\n ret",
     {"zmm": {0: struct.pack("<16I", *[31 - i for i in range(16)]),
              1: f32x16(*range(16)),
              2: f32x16(*[100.0 + i for i in range(16)])}}),
    ("evex_permi2_permb", "vpermi2ps zmm0, zmm1, zmm2\n vpermb zmm3, zmm1, zmm2\n ret",
     {"zmm": {0: f32x16(*range(16)),
              1: struct.pack("<16I", *[31 - i for i in range(16)]),
              2: f32x16(*[100.0 + i for i in range(16)])}}),
    ("evex_ternlog_align", "vpternlogd zmm0, zmm1, zmm2, 0x96\n valignd zmm3, zmm1, zmm2, 3\n ret",
     {"zmm": {0: struct.pack("<16I", *([0xAAAAAAAA] * 16)),
              1: struct.pack("<16I", *range(16)),
              2: struct.pack("<16I", *range(16, 32))}}),
    ("evex_blendm", "vblendmps zmm0{k1}, zmm1, zmm2\n vpblendmd zmm3{k1}, zmm1, zmm2\n ret",
     {"k": {1: 0xAAAA},
      "zmm": {1: f32x16(*range(16)),
              2: f32x16(*[100.0 + i for i in range(16)])}}),
    ("evex_pmov_m", "vpmovb2m k1, zmm0\n vpmovm2b zmm1, k1\n vpmovd2m k2, zmm0\n ret",
     {"zmm": {0: bytes([0x80, 0x00] * 32)}}),
    ("evex_pmov_down", "vpmovdb xmm0, zmm1\n vpmovqd ymm2, zmm1\n ret",
     {"zmm": {1: i32x16(*range(16))}}),
    ("evex_pmov_down_store", "vpmovdb [rbx]{k1}, zmm0\n ret",
     {"regs": {3: DATA}, "k": {1: 0x00FF},
      "zmm": {0: i32x16(*range(16))}, "dumps": [(DATA, 16)]}),
    ("evex_int_arith", "vpaddd zmm0, zmm1, zmm2\n vpsubq zmm3, zmm1, zmm2\n vpmulld zmm4, zmm1, zmm2\n vpmullq zmm5, zmm1, zmm2\n ret",
     {"zmm": {1: i32x16(*range(16)), 2: i32x16(*([3] * 16))}}),
    ("evex_sat_pshufb", "vpaddusb zmm0, zmm1, zmm2\n vpshufb zmm3, zmm1, zmm2\n ret",
     {"zmm": {1: bytes([200] * 64), 2: bytes([100] * 64)}}),
    ("evex_var_shift", "vpsllvd zmm0, zmm1, zmm2\n vpsravd zmm3, zmm1, zmm2\n vprolvd zmm4, zmm1, zmm2\n ret",
     {"zmm": {1: i32x16(*range(16)), 2: i32x16(*([2] * 16))}}),
    ("evex_imm_shift", "vpslld zmm0, zmm1, 3\n vpsrldq zmm2, zmm1, 4\n vprold zmm3, zmm1, 5\n ret",
     {"zmm": {1: i32x16(*range(16))}}),
    ("evex_popcnt_lzcnt", "vpopcntd zmm0, zmm1\n vplzcntd zmm2, zmm1\n vpopcntq zmm3, zmm1\n ret",
     {"zmm": {1: i32x16(0, 1, 0xFF, -2147483648, 7, 0x12345678, -1, 3,
                        0, 1, 0xFF, -2147483648, 7, 0x12345678, -1, 3)}}),
    ("evex_cvt_packed", "vcvtps2pd zmm0, ymm1\n vcvtpd2ps ymm2, zmm0\n vcvttps2dq zmm3, zmm4\n vcvtdq2ps zmm5, zmm3\n ret",
     {"zmm": {1: struct.pack("<8f", *range(8)) + bytes(32),
              4: f32x16(*[i + 0.9 for i in range(16)])}}),
    ("evex_extract_insert", "vextractf32x4 xmm0, zmm1, 1\n vinsertf32x4 zmm2, zmm1, xmm0, 2\n vshuff32x4 zmm3, zmm1, zmm2, 0x1b\n ret",
     {"zmm": {1: f32x16(*range(16))}}),
    ("evex_pmovsx_zx", "vpmovsxbd zmm0, xmm1\n vpmovzxwq ymm2, xmm1\n ret",
     {"zmm": {1: bytes([0x80, 0x7F, 1, 0xFF] + [0] * 60)}}),
    ("evex_ph", "vcvtph2ps zmm0, ymm1\n vcvtps2ph ymm2, zmm3, 0\n ret",
     {"zmm": {1: struct.pack("<16H", 0x3C00, 0x4000, 0x3555, 0x7C00,
                             0x0001, 0x8000, 0xBC00, 0x7E00,
                             *([0x3C00] * 8)) + bytes(32),
              3: f32x16(1.0, 2.0, 0.3333, 65504.0, 5.96e-08, -0.0,
                        -1.0, 0.1, *([1.5] * 8))}}),
    ("evex_scale_getexp", "vscalefps zmm0, zmm1, zmm2\n vgetexpps zmm3, zmm1\n vgetmantps zmm4, zmm1, 0\n ret",
     {"zmm": {1: f32x16(*[float(i + 1) for i in range(16)]),
              2: f32x16(*([2.0] * 16))}}),
    ("evex_rndscale", "vrndscaleps zmm0, zmm1, 1\n vrndscalepd zmm2, zmm3, 2\n ret",
     {"zmm": {1: f32x16(*[i + 0.5 for i in range(16)]),
              3: f64x8(*[i + 0.5 for i in range(8)])}}),
    ("evex_permil_perm", "vpermilps zmm0, zmm1, 0x1b\n vpermps zmm2, zmm1, zmm3\n vpermq zmm4, zmm1, 0x1b\n ret",
     {"zmm": {1: f32x16(*range(16)),
              3: struct.pack("<16I", *[15 - i for i in range(16)])}}),
    ("evex_shuf_unpck", "vshufps zmm0, zmm1, zmm2, 0x1b\n vunpcklps zmm3, zmm1, zmm2\n vunpckhpd zmm4, zmm1, zmm2\n ret",
     {"zmm": {1: f32x16(*range(16)),
              2: f32x16(*[100.0 + i for i in range(16)])}}),
    ("evex_pabs_minmax", "vpabsd zmm0, zmm1\n vpminsd zmm2, zmm1, zmm3\n vpmaxud zmm4, zmm1, zmm3\n ret",
     {"zmm": {1: i32x16(-5, 5, -2147483648, 0, *range(12)),
              3: i32x16(*([3] * 16))}}),
    ("evex_pmuldq_pack", "vpmuldq zmm0, zmm1, zmm2\n vpackusdw zmm3, zmm1, zmm2\n vpunpcklbw zmm4, zmm1, zmm2\n ret",
     {"zmm": {1: i32x16(*range(16)), 2: i32x16(*([1000] * 16))}}),
    ("evex_pmadd_sadbw", "vpmaddwd zmm0, zmm1, zmm2\n vpsadbw zmm3, zmm1, zmm2\n ret",
     {"zmm": {1: struct.pack("<32h", *range(32)),
              2: struct.pack("<32h", *([3] * 32))}}),
    ("evex_broadcast_regs", "vbroadcastss zmm0, xmm1\n vpbroadcastd zmm2, eax\n vpbroadcastb zmm3, eax\n vpbroadcastq zmm4, rax\n ret",
     {"regs": {0: 0x1122334455667788},
      "zmm": {1: f32x4(3.5, 0, 0, 0) + bytes(48)}}),
    ("evex_vaes_vpclmul", "vaesenc zmm0, zmm1, zmm2\n vpclmulqdq zmm3, zmm1, zmm2, 0x11\n ret",
     {"zmm": {1: bytes(range(0, 256, 0x11)) * 4,
              2: bytes(range(16)) * 4}}),
    ("evex_ptest", "vptestmd k1, zmm0, zmm1\n vptestnmd k2, zmm0, zmm1\n ret",
     {"zmm": {0: i32x16(*range(16)), 1: i32x16(*([8] * 16))}}),
    ("evex_cmp_scalar_k", "vcmpss k1, xmm0, xmm1, 1\n ret",
     {"zmm": {0: f32x4(1, 0, 0, 0) + bytes(48),
              1: f32x4(2, 0, 0, 0) + bytes(48)}}),
    ("evex_embedded_rn", ".byte 0x62,0xf1,0x74,0x18,0x58,0xc2\n ret",
     {"zmm": {1: f32x16(*range(16)), 2: f32x16(*([1.0] * 16))}}),
    ("evex_embedded_ru_unsupported",
     ".byte 0x62,0xf1,0x74,0x58,0x58,0xc2\n ret",
     {"zmm": {1: f32x16(*range(16)), 2: f32x16(*([1.0] * 16))}}),
    ("evex_scatter_dd", "vpscatterdd [rbx+zmm1*4]{k1}, zmm0\n ret",
     {"regs": {3: DATA}, "k": {1: 0xAAAA},
      "zmm": {0: i32x16(*[1000 + i for i in range(16)]),
              1: i32x16(*range(16))},
      "dumps": [(DATA, 64)]}),
    ("evex_scatter_qpd", "vscatterqpd [rbx+zmm2*8]{k2}, zmm3\n ret",
     {"regs": {3: DATA}, "k": {2: 0x55},
      "zmm": {2: u64x8(*range(8)),
              3: f64x8(*[i + 0.25 for i in range(8)])},
      "dumps": [(DATA, 64)]}),
    ("evex_compress_expand_d",
     "vpcompressd [rbx]{k1}, zmm0\n vpcompressd zmm4{k1}, zmm0\n"
     " vpexpandd zmm5{k1}, [rbx+64]\n vpexpandd zmm6{k1}{z}, zmm0\n ret",
     {"regs": {3: DATA}, "k": {1: 0xAAAA},
      "zmm": {0: i32x16(*range(16)), 5: i32x16(*([777] * 16))},
      "mem": {DATA + 64: struct.pack("<8i", *range(100, 108))},
      "dumps": [(DATA, 32)]}),
    ("evex_compress_expand_bw",
     "vpcompressb [rbx]{k1}, zmm0\n vpexpandw zmm2{k2}, [rbx+128]\n ret",
     {"regs": {3: DATA}, "k": {1: 0xAAAAAAAAAAAAAAAA, 2: 0x55555555},
      "zmm": {0: bytes(range(64))},
      "mem": {DATA + 128: struct.pack("<16H", *range(200, 216))},
      "dumps": [(DATA, 32)]}),
    ("evex_compress_expand_ps",
     "vcompressps [rbx]{k1}, zmm0\n vexpandps zmm2{k1}, [rbx+64]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x3333},
      "zmm": {0: f32x16(*range(16)), 2: f32x16(*([9.5] * 16))},
      "mem": {DATA + 64: struct.pack("<8f", *range(50, 58))},
      "dumps": [(DATA, 32)]}),
    ("evex_vnni",
     "vpdpbusd zmm0, zmm1, zmm2\n vpdpbusds zmm3, zmm1, zmm2\n"
     " vpdpwssd zmm4, zmm1, zmm2\n vpdpwssds zmm5, zmm1, zmm2\n ret",
     {"zmm": {0: i32x16(*([2147483640] * 16)),
              1: bytes([255, 128, 127, 1] * 16),
              2: bytes([2, 255, 128, 3] * 16),
              3: i32x16(*([-2147483640] * 16)),
              4: i32x16(*range(16)), 5: i32x16(*([2147483647] * 16))}}),
    ("evex_vnni_int8",
     "vpdpbssd zmm0, zmm1, zmm2\n vpdpbsud zmm3, zmm1, zmm2\n"
     " vpdpbuud zmm4, zmm1, zmm2\n vpdpbssds zmm5, zmm1, zmm2\n ret",
     {"zmm": {0: i32x16(*range(16)),
              1: bytes([128, 127, 255, 64] * 16),
              2: bytes([255, 128, 2, 192] * 16),
              3: i32x16(*([1000] * 16)), 4: i32x16(*([-1000] * 16)),
              5: i32x16(*([2147483647] * 16))}}),
    ("vex_vnni_bf16",
     ".byte 0xc4,0xe2,0x75,0x50,0xc2\n"   # vpdpbusd ymm0, ymm1, ymm2
     " vpdpbssd xmm3, xmm1, xmm2\n"
     " .byte 0xc4,0xe2,0x76,0x52,0xe2\n ret",  # vdpbf16ps ymm4, ymm1, ymm2
     {"ymm": {0: struct.pack("<8i", *range(8)),
              1: bytes([255, 128, 127, 1] * 8),
              2: bytes([2, 255, 128, 3] * 8),
              3: struct.pack("<4i", 5, 6, 7, 8),
              4: struct.pack("<8f", 0.1, 1e30, -0.0, 3.5, 1, 2, 3, 4)}}),
    ("evex_bf16",
     "vdpbf16ps zmm0, zmm1, zmm2\n vcvtneps2bf16 ymm3, zmm5\n"
     " vcvtne2ps2bf16 zmm4, zmm5, zmm6\n ret",
     {"zmm": {0: f32x16(0.1, 1e30, -0.0, 3.5, *([1.25] * 12)),
              1: struct.pack("<32H", *([0x3F80, 0x4000, 0xBF00,
                                        0x3F81] * 8)),
              2: struct.pack("<32H", *([0x4000, 0x3F80, 0x4040,
                                        0xBF80] * 8)),
              5: f32x16(1.0, 1.00390625, -2.5, 0.1, *([3.14159] * 12)),
              6: f32x16(*([0.5] * 16))}}),
    ("vex_bf16_cvt",
     ".byte 0xc4,0xe2,0x7e,0x72,0xc1\n"   # vcvtneps2bf16 xmm0, ymm1
     " .byte 0xc4,0xe2,0x67,0x72,0xd1\n ret",  # vcvtne2ps2bf16 ymm2, ymm3, ymm1
     {"ymm": {1: struct.pack("<8f", 1.0, 1.00390625, -2.5, 0.1,
                             3.14159, 65536.0, 1e-30, -0.0),
              3: struct.pack("<8f", *([0.25] * 8))}}),
    ("evex_vbmi",
     "vpmultishiftqb zmm0, zmm1, zmm2\n vpshufbitqmb k3, zmm1, zmm2\n"
     " vpopcntb zmm3, zmm1\n vpopcntw zmm4, zmm1\n ret",
     {"zmm": {1: u64x8(0x0123456789ABCDEF, 0xF0F0F0F0F0F0F0F0,
                       *([0xAAAAAAAAAAAAAAAA] * 6)),
              2: bytes(range(64))}}),
    ("evex_funnel",
     "vpshldd zmm0, zmm1, zmm2, 5\n vpshrdd zmm3, zmm1, zmm2, 37\n"
     " vpshldw zmm5, zmm1, zmm2, 3\n vpshldvd zmm4, zmm1, zmm6\n"
     " vpshrdvq zmm7, zmm1, zmm6\n ret",
     {"zmm": {1: i32x16(*[0x12345678 + i for i in range(16)]),
              2: i32x16(*[0x7FFFFFFF - i for i in range(16)]),
              4: i32x16(*([0x0F0F0F0F] * 16)),
              6: u64x8(1, 5, 63, 64, 0, 33, 7, 128),
              7: u64x8(*([0x0123456789ABCDEF] * 8))}}),
    ("evex_ifma_conflict",
     "vpmadd52luq zmm0, zmm1, zmm2\n vpmadd52huq zmm3, zmm1, zmm2\n"
     " vpconflictd zmm4, zmm5\n vpconflictq zmm6, zmm5\n ret",
     {"zmm": {0: u64x8(*range(8)),
              1: u64x8(*([0x000FFFFFFFFFFFFF] * 8)),
              2: u64x8(*([0x0008000000000001] * 8)),
              3: u64x8(*([7] * 8)),
              5: i32x16(5, 5, 7, 5, 7, 7, 5, 9,
                        5, 5, 7, 5, 7, 7, 5, 9)}}),
    ("evex_pmov_sat",
     "vpmovusdb xmm0, zmm1\n vpmovswb xmm2, ymm1\n"
     " vpmovusdw ymm3, zmm1\n vpmovsqd ymm4, zmm1\n"
     " vpmovusdb [rbx]{k1}, zmm1\n ret",
     {"regs": {3: DATA}, "k": {1: 0x00FF},
      "zmm": {1: i32x16(-1, 0, 127, 128, 255, 256, 32767, 32768,
                        -32768, -32769, 65535, 65536, 100, -100, 42, 7)},
      "dumps": [(DATA, 16)]}),
    ("evex_ph_store_disp",
     "vcvtps2ph [rbx]{k1}, zmm0, 0\n vpmovdb [rbx+16]{k1}, zmm0\n"
     " vcvtph2ps zmm2, [rbx+64]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x5555},
      "zmm": {0: f32x16(1.0, 2.0, 0.3333, 100.0, *([1.5] * 12))},
      "mem": {DATA + 64: struct.pack("<16H", *([0x3C00] * 16))},
      "dumps": [(DATA, 48)]}),
    # EVEX embedded rounding, directed mode (LL=1, b=1, reg src):
    # unsupported in both (RN-SAE is implemented; FP16 directed
    # rounding has its own case below).
    ("evex_embedded_rounding_unsupported",
     ".byte 0x62,0xf1,0x74,0x38,0x58,0xc2\n ret",
     {"zmm": {1: f32x16(*range(16)), 2: f32x16(*([1.0] * 16))}}),
    ("evex_vl128_256", "vaddps xmm0, xmm1, xmm2\n vaddps ymm3, ymm1, ymm2\n ret",
     {"zmm": {0: bytes([0xAA] * 64), 1: f32x16(*range(16)),
              2: f32x16(*([1.0] * 16)), 3: bytes([0xBB] * 64)}}),
    ("vzeroupper_zmm", "vzeroupper\n ret",
     {"zmm": {0: bytes([0xAA] * 64), 5: bytes([0xBB] * 64),
              17: bytes([0xCC] * 64)}}),
    ("vzeroall_zmm", "vzeroall\n ret",
     {"zmm": {0: bytes([0xAA] * 64), 17: bytes([0xCC] * 64)}}),
    ("cpuid_xgetbv", "mov eax, 7\n xor ecx, ecx\n cpuid\n mov rbx, rax\n mov eax, 1\n cpuid\n xor ecx, ecx\n xgetbv\n ret",
     {}),
    # CPUID full table (advertised = implemented) + XSAVE area
    ("cpuid_all_leaves",
     "mov rdi, 0x20000\n"
     "mov eax, 0\n xor ecx, ecx\n cpuid\n"
     "mov [rdi], rax\n mov [rdi+8], rbx\n mov [rdi+16], rcx\n mov [rdi+24], rdx\n"
     "mov eax, 1\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+32], rax\n mov [rdi+40], rbx\n mov [rdi+48], rcx\n mov [rdi+56], rdx\n"
     "mov eax, 7\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+64], rax\n mov [rdi+72], rbx\n mov [rdi+80], rcx\n mov [rdi+88], rdx\n"
     "mov eax, 7\n mov ecx, 1\n cpuid\n"
     "mov [rdi+96], rax\n mov [rdi+104], rbx\n mov [rdi+112], rcx\n mov [rdi+120], rdx\n"
     "mov eax, 13\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+128], rax\n mov [rdi+136], rbx\n mov [rdi+144], rcx\n mov [rdi+152], rdx\n"
     "mov eax, 13\n mov ecx, 5\n cpuid\n"
     "mov [rdi+160], rax\n mov [rdi+168], rbx\n mov [rdi+176], rcx\n mov [rdi+184], rdx\n"
     "mov eax, 0x80000001\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+192], rax\n mov [rdi+200], rbx\n mov [rdi+208], rcx\n mov [rdi+216], rdx\n"
     "ret",
     {"dumps": [(DATA, 224)]}),
    ("xsave_xrstor_roundtrip",
     "mov rbx, 0x20000\n mov eax, 0xe7\n xor edx, edx\n"
     "xsave [rbx]\n"
     "vpxord zmm0, zmm0, zmm0\n vpxord zmm17, zmm17, zmm17\n"
     "kxorw k1, k1, k1\n"
     "mov eax, 0xe7\n xor edx, edx\n xrstor [rbx]\n ret",
     {"zmm": {0: bytes(range(64)), 17: bytes(range(64, 128))},
      "k": {1: 0xBEEF}, "dumps": [(DATA, 2432)]}),
    ("xsave_partial_mask",
     "mov rbx, 0x20000\n mov eax, 2\n xor edx, edx\n"
     "xsaveopt [rbx]\n"
     "mov eax, 0xe7\n xor edx, edx\n xrstor [rbx]\n ret",
     {"zmm": {0: bytes([0xFF] * 64), 20: bytes([0x77] * 64)},
      "k": {2: 0x1234}, "dumps": [(DATA, 2432)]}),
    # EVEX directed embedded rounding {rd/ru/rz-sae}
    ("er_vaddps_ru", "vaddps zmm0, zmm1, zmm2, {ru-sae}\n ret",
     {"zmm": {1: f32x16(*([1.0, -1.0, 3.4028235e38, 0.0] * 4)),
              2: f32x16(*([2.0 ** -24, -(2.0 ** -24),
                            3.4028235e38, -0.0] * 4))}}),
    ("er_vaddps_rd", "vaddps zmm0, zmm1, zmm2, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([1.0, -1.0, 0.0, -0.0] * 4)),
              2: f32x16(*([2.0 ** -24, -(2.0 ** -24), -0.0,
                            0.0] * 4))}}),
    ("er_vaddpd_rz", "vaddpd zmm0, zmm1, zmm2, {rz-sae}\n ret",
     {"zmm": {1: f64x8(*([1.0, -1.0] * 4)),
              2: f64x8(*([2.0 ** -53, -(2.0 ** -53)] * 4))}}),
    ("er_vaddss_ru", "vaddss xmm0, xmm1, xmm2, {ru-sae}\n ret",
     {"zmm": {1: f32x16(*([1.0] + [9.0] * 15)),
              2: f32x16(*([2.0 ** -24] + [0.0] * 15))}}),
    ("er_vsqrtps_rd", "vsqrtps zmm0, zmm1, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([2.0, 3.0, 0.5, 4.0] * 4))}}),
    ("er_vsqrtpd_ru", "vsqrtpd zmm0, zmm1, {ru-sae}\n ret",
     {"zmm": {1: f64x8(*([2.0, 3.0] * 4))}}),
    ("er_vfmadd213ps_ru",
     "vfmadd213ps zmm0, zmm1, zmm2, {ru-sae}\n ret",
     {"zmm": {0: f32x16(*([0.5, -9999.0] * 8)),
              1: f32x16(*([1.0000001, 100.0] * 8)),
              2: f32x16(*([1.0000002, 100.0] * 8))}}),
    ("er_vfmadd213pd_rd",
     "vfmadd213pd zmm0, zmm1, zmm2, {rd-sae}\n ret",
     {"zmm": {0: f64x8(*([0.1] * 8)), 1: f64x8(*([1.1] * 8)),
              2: f64x8(*([2.2] * 8))}}),
    ("er_vaddph_rd", "vaddph zmm0, zmm1, zmm2, {rd-sae}\n ret",
     {"zmm": {1: h16(*([hb(1.0), hb(-1.0), hb(65504.0), 0] * 8)),
              2: h16(*([hb(2.0 ** -11), hb(-(2.0 ** -11)),
                         hb(65504.0), 0x8000] * 8))}}),
    ("er_vaddsh_ru", "vaddsh xmm0, xmm1, xmm2, {ru-sae}\n ret",
     {"zmm": {1: h16(hb(1.0)) + bytes(62),
              2: h16(hb(2.0 ** -12)) + bytes(62)}}),
    ("er_vsqrtph_ru", "vsqrtph zmm0, zmm1, {ru-sae}\n ret",
     {"zmm": {1: h16(*([hb(2.0), hb(3.0)] * 16))}}),
    ("er_vfmadd213ph_rz",
     "vfmadd213ph zmm0, zmm1, zmm2, {rz-sae}\n ret",
     {"zmm": {0: h16(*([hb(0.5)] * 32)),
              1: h16(*([hb(1.5)] * 32)),
              2: h16(*([hb(2.25)] * 32))}}),
    ("er_vcvtps2dq_rd", "vcvtps2dq zmm0, zmm1, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([1.9, -1.1, 2.5, -2.5] * 4))}}),
    ("er_vcvtdq2ps_ru", "vcvtdq2ps zmm0, zmm1, {ru-sae}\n ret",
     {"zmm": {1: i32x16(*([2 ** 24 + 1, -(2 ** 24 + 1)] * 8))}}),
    ("er_vcvtpd2ps_rz", "vcvtpd2ps ymm0, zmm1, {rz-sae}\n ret",
     {"zmm": {1: f64x8(*([1.0 + 2.0 ** -25, -1.0] * 4))}}),
    ("er_vcvtpd2dq_ru", "vcvtpd2dq ymm0, zmm1, {ru-sae}\n ret",
     {"zmm": {1: f64x8(*([-1.9, 2.5] * 4))}}),
    ("er_vcvtdq2pd", "vcvtdq2pd zmm0, ymm1\n ret",
     {"zmm": {1: i32x16(*([3, -4] * 8))}}),
    ("er_vcvtsd2ss_rd", "vcvtsd2ss xmm0, xmm1, xmm2, {rd-sae}\n ret",
     {"zmm": {1: bytes([0xBB] * 64),
              2: struct.pack("<d", 1.0 + 2.0 ** -25) + bytes(56)}}),
    ("er_vcvtss2si_ru", "vcvtss2si eax, xmm1, {ru-sae}\n ret",
     {"zmm": {1: f32x16(*([-1.1] + [0.0] * 15))}}),
    ("er_vscalefps_rd", "vscalefps zmm0, zmm1, zmm2, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([1.5, -1.5] * 8)),
              2: f32x16(*([200.0, 200.0] * 8))}}),
    ("er_vscalefph_ru", "vscalefph zmm0, zmm1, zmm2, {ru-sae}\n ret",
     {"zmm": {1: h16(*([hb(1.5)] * 32)),
              2: h16(*([hb(20.0)] * 32))}}),
    ("er_vcvtss2sh_rd", "vcvtss2sh xmm0, xmm1, xmm2, {rd-sae}\n ret",
     {"zmm": {1: bytes([0xCC] * 64),
              2: struct.pack("<f", 1.0 + 2.0 ** -12) + bytes(60)}}),
    ("er_vcvtsd2sh_ru", "vcvtsd2sh xmm0, xmm1, xmm2, {ru-sae}\n ret",
     {"zmm": {1: bytes([0xCC] * 64),
              2: struct.pack("<d", 1.0 + 2.0 ** -12) + bytes(56)}}),
    ("er_vcvtps2phx_rd", "vcvtps2phx ymm0, zmm1, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([1.0 + 2.0 ** -12, -1.0] * 8))}}),
    ("er_vcvtpd2ph_ru", "vcvtpd2ph xmm0, zmm1, {ru-sae}\n ret",
     {"zmm": {1: f64x8(*([1.0 + 2.0 ** -12, -1.0] * 4))}}),
    ("er_vcvtdq2ph_rd", "vcvtdq2ph ymm0, zmm1, {rd-sae}\n ret",
     {"zmm": {1: i32x16(*([2049, -2049] * 8))}}),
    ("er_vcvtph2dq_ru", "vcvtph2dq zmm0, ymm1, {ru-sae}\n ret",
     {"zmm": {1: h16(*([hb(1.9), hb(-1.1)] * 8)) + bytes(32)}}),
    ("er_vcvtudq2ph_rd", "vcvtudq2ph ymm0, zmm1, {rd-sae}\n ret",
     {"zmm": {1: i32x16(*([2049, 7] * 8))}}),
    ("er_vcvtph2udq_ru", "vcvtph2udq zmm0, ymm1, {ru-sae}\n ret",
     {"zmm": {1: h16(*([hb(1.9), hb(-0.1)] * 8)) + bytes(32)}}),
    ("er_vcvtsh2si_rd", "vcvtsh2si eax, xmm1, {rd-sae}\n ret",
     {"zmm": {1: h16(hb(-1.1)) + bytes(62)}}),
    ("er_vcvtsh2usi_ru", "vcvtsh2usi eax, xmm1, {ru-sae}\n ret",
     {"zmm": {1: h16(hb(-0.1)) + bytes(62)}}),
    ("er_vfmaddcph_rd", "vfmaddcph zmm0, zmm1, zmm2, {rd-sae}\n ret",
     {"zmm": {0: h16(*([0] * 32)),
              1: h16(*([hb(1.0), 0] * 16)),
              2: h16(*([hb(1.0 + 2.0 ** -11), 0] * 16))}}),
    # directed rounding on a form without rounding control:
    # both interpreters must report it, not execute it
    ("er_vminps_rd_rejected",
     ".byte 0x62, 0xf1, 0x74, 0x38, 0x5d, 0xc2\n ret", {}),
    # EVEX unsigned/qq converts (udq/uqq/qq <-> ps/pd), exact
    # rounding, ER/SAE, masking, broadcast, disp8 scaling
    ("cvt_udq_ps_pd",
     "vcvtudq2ps zmm0, zmm1\n vcvtudq2pd zmm3, ymm1\n"
     " vcvtudq2ps ymm4, ymm1\n vcvtudq2pd ymm5, xmm1\n ret",
     {"zmm": {1: struct.pack(
         "<16I", *([2 ** 24 + 1, 2 ** 32 - 1, 0, 3] * 4))}}),
    ("cvt_ps_pd_udq",
     "vcvtps2udq zmm0, zmm1\n vcvttps2udq zmm3, zmm1\n"
     " vcvtpd2udq ymm4, zmm2\n vcvttpd2udq ymm5, zmm2\n ret",
     {"zmm": {1: f32x16(*([-0.5, -0.6, 1.5, float("nan"),
                           2.0 ** 32 - 256.0, 2.0 ** 32, -1.0,
                           0.0] * 2)),
              2: f64x8(*([-0.5, 2.0 ** 32 - 1.0, 2.0 ** 32,
                          float("inf")] * 2))}}),
    ("cvt_qq_ps_pd",
     "vcvtqq2ps ymm0, zmm1\n vcvtqq2pd zmm3, zmm1\n"
     " vcvtqq2ps xmm4, ymm1\n vcvtqq2pd ymm5, ymm1\n ret",
     {"zmm": {1: struct.pack(
         "<8q", *([2 ** 53 + 1, -2 ** 63, 2 ** 63 - 1,
                   -(2 ** 24 + 1)] * 2))}}),
    ("cvt_ps_pd_qq",
     "vcvtps2qq zmm0, ymm1\n vcvttps2qq zmm3, ymm1\n"
     " vcvtpd2qq zmm4, zmm2\n vcvttpd2qq zmm5, zmm2\n ret",
     {"zmm": {1: f32x16(*([1.5, -2.5, float("nan"), 2.0 ** 63,
                           -(2.0 ** 63), 0.5, -0.5, 1e30] * 2)),
              2: f64x8(*([2.0 ** 63 - 1024.0, 2.0 ** 63,
                          -(2.0 ** 63), -0.1] * 2))}}),
    ("cvt_uqq_family",
     "vcvtuqq2ps ymm0, zmm1\n vcvtuqq2pd zmm3, zmm1\n"
     " vcvtps2uqq zmm4, ymm2\n vcvttps2uqq zmm5, ymm2\n"
     " vcvtpd2uqq zmm6, zmm7\n vcvttpd2uqq zmm8, zmm7\n ret",
     {"zmm": {1: u64x8(*([2 ** 64 - 1, 2 ** 53 + 1, 0,
                          2 ** 63] * 2)),
              2: f32x16(*([-0.5, -0.6, 1.5, float("nan"),
                           -1.0, 2.0 ** 64, 0.0, -0.0] * 2)),
              7: f64x8(*([-0.1, 2.0 ** 64 - 2048.0, 2.0 ** 64,
                          float("-inf")] * 2))}}),
    ("cvt_er_udq_qq_a",
     "vcvtudq2ps zmm0, zmm1, {ru-sae}\n"
     " vcvtps2udq zmm3, zmm2, {rd-sae}\n"
     " vcvtpd2udq ymm4, zmm7, {rz-sae}\n"
     " vcvtqq2ps ymm5, zmm6, {rd-sae}\n"
     " vcvtqq2pd zmm8, zmm6, {ru-sae}\n ret",
     {"zmm": {1: struct.pack("<16I", *([2 ** 24 + 1, 7] * 8)),
              2: f32x16(*([1.9, -0.1] * 8)),
              7: f64x8(*([-1.9, 2.5] * 4)),
              6: struct.pack("<8q", *([2 ** 53 + 1,
                                       -(2 ** 53 + 1)] * 4))}}),
    ("cvt_er_udq_qq_b",
     "vcvtps2qq zmm0, ymm1, {ru-sae}\n"
     " vcvtpd2qq zmm3, zmm2, {rd-sae}\n"
     " vcvtuqq2pd zmm4, zmm5, {rz-sae}\n"
     " vcvtps2uqq zmm6, ymm1, {rd-sae}\n"
     " vcvtpd2uqq zmm7, zmm2, {ru-sae}\n"
     " vcvtuqq2ps ymm8, zmm5, {rn-sae}\n ret",
     {"zmm": {1: f32x16(*([1.1, -1.1] * 8)),
              2: f64x8(*([1.1, -0.1] * 4)),
              5: u64x8(*([2 ** 53 + 1, 2 ** 64 - 1] * 4))}}),
    ("cvt_sae_trunc_minmax",
     "vcvttps2udq zmm0, zmm1, {sae}\n"
     " vcvttpd2qq zmm3, zmm2, {sae}\n"
     " vcvttps2uqq zmm4, ymm1, {sae}\n"
     " vminps zmm5, zmm1, zmm1, {sae}\n"
     " vcvtps2pd zmm6, ymm1, {sae}\n ret",
     {"zmm": {1: f32x16(*([-0.9, 1.9] * 8)),
              2: f64x8(*([-0.9, 1.9] * 4))}}),
    ("cvt_mask_bcast_disp8",
     "vcvtps2qq zmm0{k1}{z}, ymm1\n"
     " vcvtqq2ps ymm3{k2}, zmm1\n"
     " vcvtudq2ps zmm4, dword ptr [rbx]{1to16}\n"
     " vcvtps2uqq zmm5, dword ptr [rbx + 4]{1to8}\n"
     " .byte 0x62,0xf1,0x7e,0x48,0x7a,0x73,0x02\n"
     " .byte 0x62,0xf1,0x7e,0x48,0xe6,0x7b,0x03\n ret",
     {"regs": {3: DATA}, "k": {1: 0b01010101, 2: 0b1010},
      "zmm": {0: bytes([0xAA] * 64), 3: bytes([0xBB] * 64),
              1: f32x16(1.5, -2.5, 3.5, -4.5, 5.5, -6.5, 7.5,
                        -8.5, *([0.5] * 8))},
      "mem": {DATA: struct.pack("<I", 2 ** 24 + 1),
              DATA + 4: struct.pack("<f", -2.5),
              DATA + 64: struct.pack("<8I", *([2 ** 32 - 1] * 8)),
              DATA + 96: struct.pack("<8i", *([-7] * 8))}}),
    ("cvt_fp16_qq_w_er",
     "vcvtqq2ph xmm0, zmm1, {rd-sae}\n"
     " vcvtph2qq zmm3, xmm2, {ru-sae}\n"
     " vcvtph2uqq zmm4, xmm2, {rd-sae}\n"
     " vcvtuqq2ph xmm5, zmm1, {rz-sae}\n"
     " vcvtph2w zmm6, zmm2, {rd-sae}\n"
     " vcvtuw2ph zmm7, zmm2, {ru-sae}\n ret",
     {"zmm": {1: struct.pack("<8q", *([2049, -2049] * 4)),
              2: h16(*([hb(1.9), hb(-0.1)] * 16))}}),
    # {sae} on forms without rounding/sae control: both
    # interpreters must report it, not execute it
    ("sae_vpaddd_rejected",
     ".byte 0x62,0xf1,0x7d,0x18,0xfe,0xc2\n ret", {}),
    ("sae_vrcp14ps_rejected",
     ".byte 0x62,0xf1,0x7c,0x18,0x53,0xc1\n ret", {}),
    ("sae_vcvtudq2pd_rejected",
     ".byte 0x62,0xf1,0x7e,0x18,0x7a,0xc1\n ret", {}),
    ("sae_vcvtsi2ss_rejected",
     ".byte 0x62,0xf1,0x7e,0x18,0x2a,0xc1\n ret", {}),
    ("sae_vrcpph_rejected",
     ".byte 0x62,0xf6,0x7d,0x18,0x4c,0xc1\n ret", {}),
    # RIP-relative + immediate: the displacement base is the end of
    # the whole instruction, immediate included.  Code loads at
    # 0x10000, DATA=0x20000, so disp = 0x10000 - insn_len.  The
    # cmp case is the measured Flinch load-stop (CRT onexit-table
    # check cmp qword [rip+disp], -1 read a shifted qword and took
    # the wrong branch); the rest cover each imm_len table entry.
    ("riprel_cmp_imm8_eq",
     "cmp qword ptr [rip + 0xfff8], -1\n jne 1f\n mov eax, 1\n ret\n"
     "1: mov eax, 2\n ret",
     {"mem": {DATA: struct.pack("<q", -1)}}),
    ("riprel_cmp_imm8_ne",
     "cmp qword ptr [rip + 0xfff8], -1\n jne 1f\n mov eax, 1\n ret\n"
     "1: mov eax, 2\n ret",
     {"mem": {DATA: struct.pack("<q", 0)}}),
    ("riprel_add_imm8", "add qword ptr [rip + 0xfff8], 5\n ret",
     {"mem": {DATA: struct.pack("<q", 37)}, "dumps": [(DATA, 8)]}),
    ("riprel_mov_imm32",
     "mov dword ptr [rip + 0xfff6], 0x12345678\n ret",
     {"dumps": [(DATA, 4)]}),
    ("riprel_test_imm32", "test dword ptr [rip + 0xfff6], 0x8000\n ret",
     {"mem": {DATA: struct.pack("<I", 0x8000)}}),
    ("riprel_test_imm8", "test byte ptr [rip + 0xfff9], 0x80\n ret",
     {"mem": {DATA: bytes([0x80])}}),
    ("riprel_shift_imm8", "shl qword ptr [rip + 0xfff8], 3\n ret",
     {"mem": {DATA: struct.pack("<q", 0x11)}, "dumps": [(DATA, 8)]}),
    ("riprel_imul_imm32", "imul rax, qword ptr [rip + 0xfff5], 6\n ret",
     {"mem": {DATA: struct.pack("<q", 7)}}),
    ("riprel_imul_imm8", "imul rax, qword ptr [rip + 0xfff8], 6\n ret",
     {"mem": {DATA: struct.pack("<q", 7)}}),
    ("riprel_bt_imm8", "bt qword ptr [rip + 0xfff7], 40\n ret",
     {"mem": {DATA: struct.pack("<Q", 1 << 40)}}),
    ("riprel_cmpps_imm8", "cmpps xmm0, [rip + 0xfff8], 1\n ret",
     {"ymm": {0: f32x4(1, 5, 3, 9)},
      "mem": {DATA: struct.pack("<4f", 2, 4, 3, 1)}}),
    ("riprel_pshufd_imm8", "pshufd xmm0, [rip + 0xfff7], 0x1b\n ret",
     {"mem": {DATA: struct.pack("<4i", 10, 20, 30, 40)}}),
    ("riprel_roundps_imm8", "roundps xmm0, [rip + 0xfff6], 1\n ret",
     {"mem": {DATA: struct.pack("<4f", 1.5, -1.5, 2.5, -2.5)}}),
    ("riprel_vcmpps_imm8", "vcmpps ymm0, ymm1, [rip + 0xfff7], 1\n ret",
     {"ymm": {1: struct.pack("<8f", *range(8))},
      "mem": {DATA: struct.pack("<8f", *([3.5] * 8))}}),
    ("riprel_vpermilps_imm8",
     "vpermilps ymm0, [rip + 0xfff5], 0x1b\n ret",
     {"mem": {DATA: struct.pack("<8f", *range(8))}}),
    # pblendvb/blendvps/blendvpd: implicit xmm0 mask (measured:
    # Flinch all-operators path executes 66 0F38 10).
    ("pblendvb", "pblendvb xmm1, xmm2\n ret",
     {"ymm": {0: i8x16(*([0x80, 0] * 8)),
              1: i8x16(*range(16)), 2: i8x16(*range(100, 116))}}),
    ("blendvps_pd", "blendvps xmm1, xmm2\n blendvpd xmm3, xmm4\n ret",
     {"ymm": {0: struct.pack("<4I", 0x80000000, 0, 0x80000000, 0)
              + bytes(16),
              1: f32x4(1, 2, 3, 4), 2: f32x4(5, 6, 7, 8),
              3: f64x2(1.5, 2.5), 4: f64x2(3.5, 4.5)}}),
    # ---- GFNI (legacy / VEX / EVEX; Python native-verified) ----
    ("gfni_legacy",
     "gf2p8mulb xmm0, xmm1\n gf2p8affineqb xmm2, xmm3, 0x63\n"
     " gf2p8affineinvqb xmm4, xmm5, 0x5a\n ret",
     {"ymm": {0: bytes(range(32)), 1: bytes(range(100, 132)),
              2: bytes(range(32, 64)), 3: bytes(range(200, 232)),
              4: bytes([0x53, 0xca, 0, 0xff] * 8),
              5: bytes(range(16)) + bytes([0xAA] * 16)}}),
    ("gfni_vex",
     "vgf2p8mulb ymm0, ymm1, ymm2\n"
     " vgf2p8affineqb xmm3, xmm1, xmm2, 1\n"
     " vgf2p8affineinvqb ymm4, ymm1, ymm2, 0xff\n ret",
     {"ymm": {1: bytes(range(32)), 2: bytes(range(255, 223, -1)),
              3: bytes([0xBB] * 32), 4: bytes([0xCC] * 32)}}),
    ("gfni_evex",
     "vgf2p8mulb zmm0, zmm1, zmm2\n"
     " vgf2p8affineqb ymm3, ymm1, ymm2, 0x63\n"
     " vgf2p8affineinvqb xmm4, xmm1, xmm2, 0\n ret",
     {"zmm": {1: bytes(range(64)), 2: bytes(range(64, 128)),
              3: bytes([0xDD] * 64), 4: bytes([0xEE] * 64)}}),
    ("gfni_evex_mask_bcast_mem",
     "vgf2p8mulb zmm0{k1}{z}, zmm1, [rbx]\n"
     " vgf2p8affineqb zmm3{k2}, zmm1, qword ptr [rbx + 64]{1to8}, 0x63\n"
     " vgf2p8affineinvqb zmm4, zmm1, [rbx + 128], 0x5a\n ret",
     {"regs": {3: DATA}, "k": {1: 0xAAAAAAAAAAAAAAAA, 2: 0x5555},
      "zmm": {0: bytes([0x11] * 64), 1: bytes(range(64)),
              3: bytes([0x22] * 64)},
      "mem": {DATA: bytes(range(100, 164)),
              DATA + 64: struct.pack("<Q", 0x0123456789ABCDEF),
              DATA + 128: bytes(range(64))}}),
    # ---- AVX512-FP16 (EVEX.U) ----
    ("fp16_packed_arith",
     "vaddph zmm0, zmm1, zmm2\n vsubph zmm3, zmm1, zmm2\n"
     " vmulph zmm4, zmm1, zmm2\n vdivph zmm5, zmm1, zmm2\n"
     " vminph zmm6, zmm1, zmm2\n vmaxph zmm7, zmm1, zmm2\n ret",
     {"zmm": {1: h16(*([hb(1.5), hb(-2.0), hb(0.1), hb(100.0),
                        hb(0.0), 0x8000, hb(65504.0), 0x0001] * 4)),
              2: h16(*([hb(2.25), hb(0.5), hb(0.2), hb(-3.0),
                        hb(5.0), hb(5.0), hb(2.0), hb(1.5)] * 4))}}),
    ("fp16_packed_special",
     "vaddph zmm0, zmm1, zmm2\n vmulph zmm3, zmm1, zmm2\n"
     " vdivph zmm4, zmm1, zmm2\n vminph zmm5, zmm1, zmm2\n"
     " vmaxph zmm6, zmm1, zmm2\n vsubph zmm7, zmm1, zmm2\n ret",
     {"zmm": {1: h16(*([0x7D00, 0x7E11, 0x7C00, 0xFC00,
                        0x0000, 0x8000, 0x7BFF, 0x03FF] * 4)),
              2: h16(*([hb(1.0), hb(2.0), 0xFC00, 0x7C00,
                        0x7C00, 0x0000, hb(2.0), hb(0.5)] * 4))}}),
    ("fp16_sqrt_rcp_rsqrt",
     "vsqrtph zmm0, zmm1\n vrcpph zmm3, zmm1\n vrsqrtph zmm4, zmm1\n"
     " vsqrtph ymm5, ymm1\n ret",
     {"zmm": {1: h16(*([hb(4.0), hb(2.0), hb(0.5), hb(-1.0),
                        0x0000, 0x8000, 0x7C00, 0x0001] * 4))}}),
    ("fp16_scalar",
     "vaddsh xmm0, xmm1, xmm2\n vmulsh xmm3, xmm1, xmm2\n"
     " vsqrtsh xmm4, xmm1, xmm2\n vrcpsh xmm5, xmm1, xmm2\n vrsqrtsh xmm6, xmm1, xmm2\n"
     " vcomish xmm1, xmm2\n ret",
     {"zmm": {1: h16(hb(1.5), hb(9.0), hb(8.0), hb(7.0)) + bytes(56),
              2: h16(hb(2.25), hb(9.0), hb(8.0), hb(7.0)) + bytes(56)}}),
    ("fp16_ucomish_nan",
     "vucomish xmm1, xmm2\n ret",
     {"zmm": {1: h16(0x7E00) + bytes(62),
              2: h16(hb(1.0)) + bytes(62)}}),
    ("fp16_mask_bcast_disp8",
     "vaddph zmm0{k1}{z}, zmm1, zmm2\n"
     " vaddph zmm3{k2}, zmm1, word ptr [rbx]{1to32}\n"
     " vaddph zmm4, zmm1, word ptr [rbx + 64]{1to32}\n"
     " vaddph ymm5, ymm1, [rbx + 128]\n"
     " vaddph xmm6, xmm1, [rbx + 192]\n ret",
     {"regs": {3: DATA}, "k": {1: 0x55555555, 2: 0x33333333},
      "zmm": {0: h16(*([hb(9.0)] * 32)),
              1: h16(*([hb(1.0), hb(2.0)] * 16)),
              2: h16(*([hb(0.5)] * 32)),
              3: h16(*([hb(7.0)] * 32))},
      "mem": {DATA: struct.pack("<H", hb(0.25)),
              DATA + 64: struct.pack("<H", hb(-0.75)),
              DATA + 128: h16(*([hb(3.0)] * 16)),
              DATA + 192: h16(*([hb(4.0)] * 8))}}),
    ("fp16_rn_sae",
     ".byte 0x62,0xf5,0x74,0x18,0x58,0xc2\n"   # vaddph zmm0{rn-sae}
     " .byte 0x62,0xf5,0x76,0x18,0x58,0xc2\n ret",  # vaddsh xmm0{rn-sae}
     {"zmm": {1: h16(*([hb(1.5)] * 32)), 2: h16(*([hb(2.25)] * 32))}}),
    ("fp16_directed_rounding_unsupported",
     ".byte 0x62,0xf5,0x74,0x38,0x58,0xc2\n ret",  # vaddph {rd-sae}
     {"zmm": {1: h16(*([hb(1.5)] * 32)), 2: h16(*([hb(2.25)] * 32))}}),
    ("fp16_fma",
     "vfmadd132ph zmm0, zmm1, zmm2\n vfmadd213ph zmm3, zmm1, zmm2\n"
     " vfmadd231ph zmm4, zmm1, zmm2\n vfmsub132ph zmm5, zmm1, zmm2\n"
     " vfnmadd231ph zmm6, zmm1, zmm2\n vfmaddsub132ph zmm7, zmm1, zmm2\n"
     " vfmsubadd231ph zmm8, zmm1, zmm2\n"
     " vfmadd132sh xmm9, xmm1, xmm2\n ret",
     {"zmm": {0: h16(*([hb(0.5), hb(-0.5)] * 16)),
              1: h16(*([hb(1.5), hb(2.0), 0x7C00, hb(0.0)] * 8)),
              2: h16(*([hb(2.25), hb(-3.0), hb(0.0), 0xFC00] * 8)),
              3: h16(*([hb(1.0)] * 32)), 4: h16(*([hb(-1.0)] * 32)),
              5: h16(*([hb(2.0)] * 32)), 6: h16(*([hb(3.0)] * 32)),
              7: h16(*([hb(0.25)] * 32)), 8: h16(*([hb(-0.25)] * 32)),
              9: h16(hb(10.0), hb(9.0)) + bytes(60)}}),
    ("fp16_cmp_fpclass",
     "vcmpph k1, zmm1, zmm2, 1\n vcmpph k2, zmm1, zmm2, 3\n"
     " vcmpsh k3, xmm1, xmm2, 0\n vfpclassph k4, zmm1, 0xff\n"
     " vfpclasssh k5, xmm1, 0x41\n ret",
     {"zmm": {1: h16(*([hb(1.0), hb(-1.0), 0x7E00, 0x7D00,
                        0x0000, 0x8000, 0x7C00, 0x0001] * 4)),
              2: h16(*([hb(2.0), hb(-2.0), hb(1.0), hb(1.0),
                        0x8000, 0x0000, 0xFC00, hb(1.0)] * 4))}}),
    ("fp16_getexp_scalef",
     "vgetexpph zmm0, zmm1\n vscalefph zmm3, zmm1, zmm2\n"
     " vgetexpsh xmm4, xmm9, xmm1\n vscalefsh xmm5, xmm1, xmm2\n ret",
     {"zmm": {1: h16(*([hb(4.0), hb(2.0), hb(0.5), hb(-1.0),
                        0x0000, 0x7C00, 0x0001, hb(100.0)] * 4)),
              2: h16(*([hb(2.0), hb(-1.5), hb(0.0), hb(3.7),
                        hb(1.0), hb(1.0), hb(20.0), hb(-20.0)] * 4)),
              9: h16(hb(9.0), hb(8.0)) + bytes(60)}}),
    ("fp16_rndscale",
     "vrndscaleph zmm0, zmm1, 0\n vrndscaleph zmm3, zmm1, 0x21\n"
     " vrndscaleph zmm4, zmm1, 0x12\n vrndscalesh xmm5, xmm9, xmm1, 0x03\n"
     " ret",
     {"zmm": {1: h16(*([hb(2.5), hb(3.5), hb(-2.5), hb(0.25),
                        hb(-0.75), 0x7C00, 0x8000, hb(100.5)] * 4)),
              9: h16(hb(9.0), hb(8.0)) + bytes(60)}}),
    ("fp16_cvt_ps_pd",
     "vcvtph2psx zmm0, ymm1\n vcvtps2phx ymm3, zmm2\n"
     " vcvtph2pd zmm4, xmm1\n vcvtpd2ph xmm5, zmm6\n ret",
     {"zmm": {1: h16(*([hb(1.5), hb(-2.5), 0x7E11, 0xFC00,
                        0x0001, 0x8000, hb(65504.0), hb(0.1)] * 4)),
              2: f32x16(1.0, -2.5, 1e30, 65520.0, -0.0, 0.1,
                        6.1e-5, 3.0, *([1.25] * 8)),
              6: f64x8(1.5, -0.1, 1e300, -0.0, 65504.0, 2.5,
                       0.333333333333, -100.0)}}),
    ("fp16_cvt_scalar",
     "vcvtss2sh xmm0, xmm1, xmm2\n vcvtsh2ss xmm3, xmm1, xmm4\n"
     " vcvtsh2sd xmm5, xmm1, xmm4\n vcvtsd2sh xmm6, xmm1, xmm7\n ret",
     {"zmm": {1: h16(hb(9.0), hb(8.0)) + bytes(60),
              2: struct.pack("<f", 1.25) + bytes(60),
              4: h16(hb(-3.5), hb(8.0)) + bytes(60),
              7: struct.pack("<d", 0.1) + bytes(56)}}),
    ("fp16_cvt_int_packed",
     "vcvtph2dq zmm0, ymm1\n vcvttph2dq zmm3, ymm1\n"
     " vcvtph2udq zmm4, ymm1\n vcvttph2udq zmm5, ymm1\n"
     " vcvtdq2ph ymm6, zmm7\n vcvtudq2ph ymm8, zmm7\n ret",
     {"zmm": {1: h16(*([hb(1.5), hb(-1.5), hb(2.5), hb(-0.4),
                        0x7C00, 0x7E00, hb(100.0), hb(-100.0)] * 4)),
              7: i32x16(0, 1, -1, 1000, -1000, 65504, 100000,
                        -2147483648, *([42] * 8))}}),
    ("fp16_cvt_int_wide",
     "vcvtph2qq zmm0, xmm1\n vcvttph2qq zmm3, xmm1\n"
     " vcvtph2uqq zmm4, xmm1\n vcvttph2uqq zmm5, xmm1\n"
     " vcvtqq2ph xmm6, zmm7\n vcvtuqq2ph xmm8, zmm7\n ret",
     {"zmm": {1: h16(hb(1.5), hb(-1.5), hb(-0.4), 0x7C00,
                     hb(100.0), hb(-100.0), 0x7E00, hb(0.5))
              + bytes(48),
              7: u64x8(0, 1, 0xFFFFFFFFFFFFFFFF, 100000,
                       0x8000000000000000, 65504, 42, 7)}}),
    ("fp16_cvt_int_word",
     "vcvtph2w zmm0, zmm1\n vcvtph2uw zmm3, zmm1\n"
     " vcvttph2w zmm4, zmm1\n vcvttph2uw zmm5, zmm1\n"
     " vcvtw2ph zmm6, zmm1\n vcvtuw2ph zmm7, zmm1\n ret",
     {"zmm": {1: h16(*([hb(1.5), hb(-1.5), hb(40000.0), hb(-40000.0),
                        0x7C00, hb(-0.4), hb(0.5), hb(65504.0)] * 4))}}),
    ("fp16_cvt_scalar_int",
     "vcvtsi2sh xmm0, xmm1, eax\n vcvtusi2sh xmm3, xmm1, rax\n"
     " vcvtsh2si ecx, xmm2\n vcvttsh2si edx, xmm2\n"
     " vcvtsh2usi ebx, xmm2\n vcvttsh2usi esi, xmm2\n"
     " vcvtsh2si r8, xmm2\n vcvtsh2usi r9, xmm2\n ret",
     {"regs": {0: 1000},
      "zmm": {1: h16(hb(9.0), hb(8.0)) + bytes(60),
              2: h16(hb(-2.5), hb(8.0)) + bytes(60)}}),
    ("fp16_mov",
     "vmovsh xmm0, xmm1, xmm2\n vmovsh xmm3, [rbx]\n"
     " vmovsh word ptr [rbx + 16], xmm0\n vmovw xmm4, eax\n"
     " vmovw ecx, xmm4\n vmovw xmm5, xmm2\n"
     " vmovw word ptr [rbx + 18], xmm5\n vmovw xmm6, [rbx + 32]\n ret",
     {"regs": {3: DATA, 0: 0x12345678},
      "zmm": {1: h16(hb(9.0), hb(8.0)) + bytes(60),
              2: h16(hb(2.5), hb(7.0)) + bytes(60),
              4: bytes([0xAA] * 64), 6: bytes([0xBB] * 64)},
      "mem": {DATA: struct.pack("<H", hb(3.5)),
              DATA + 32: struct.pack("<H", 0xBEEF)},
      "dumps": [(DATA + 16, 8)]}),
    ("fp16_complex_packed",
     "vfmaddcph zmm0, zmm1, zmm2\n vfcmaddcph zmm3, zmm1, zmm2\n"
     " vfmulcph zmm4, zmm1, zmm2\n vfcmulcph zmm5, zmm1, zmm2\n ret",
     {"zmm": {0: h16(*([hb(10.0), hb(20.0)] * 16)),
              1: h16(*([hb(1.0), hb(2.0), hb(0.5), hb(-1.5)] * 8)),
              2: h16(*([hb(3.0), hb(4.0), hb(-2.0), hb(0.25)] * 8)),
              3: h16(*([hb(-5.0), hb(5.0)] * 16))}}),
    ("fp16_complex_scalar_mask_bcast",
     "vfmaddcsh xmm0, xmm1, xmm2\n"
     " vfcmulcsh xmm3{k1}, xmm1, dword ptr [rbx]\n"
     " vfmaddcph zmm4{k2}{z}, zmm1, dword ptr [rbx + 16]{1to16}\n"
     " vfmulcph ymm5, ymm1, [rbx + 64]\n ret",
     {"regs": {3: DATA}, "k": {1: 1, 2: 0x5555},
      "zmm": {0: h16(hb(10.0), hb(20.0), hb(7.0), hb(8.0))
              + bytes(56),
              1: h16(*([hb(1.0), hb(2.0)] * 16)),
              2: h16(hb(3.0), hb(4.0)) + bytes(60),
              4: h16(*([hb(1.0), hb(1.0)] * 16))},
      "mem": {DATA: h16(hb(3.0), hb(4.0)),
              DATA + 16: h16(hb(-1.0), hb(0.5)),
              DATA + 64: h16(*([hb(2.0), hb(-1.0)] * 8))}}),
    ("fp16_complex_dest_src_unsupported",
     "vfmaddcph zmm1, zmm1, zmm2\n ret",
     {"zmm": {1: h16(*([hb(1.0)] * 32)), 2: h16(*([hb(2.0)] * 32))}}),
    ("fp16_getmant",
     "vgetmantph zmm0, zmm1, 0\n vgetmantph zmm3, zmm1, 1\n"
     " vgetmantph zmm4, zmm1, 2\n vgetmantph zmm5, zmm1, 3\n"
     " vgetmantph zmm6, zmm1, 4\n vgetmantph zmm7, zmm1, 8\n"
     " vgetmantsh xmm8, xmm9, xmm1, 0x0c\n ret",
     {"zmm": {1: h16(*([hb(-6.0), hb(6.0), 0x7C00, 0xFC00,
                        0x0000, 0x8000, hb(3.0), hb(0.75),
                        0x0001, 0x7D00, hb(1.5), hb(-0.1),
                        0x03FF, hb(100.0), hb(-100.0), hb(2.0)] * 2)),
              9: h16(hb(9.0), hb(8.0)) + bytes(60)}}),
    ("fp16_getmant_bcast_disp",
     "vgetmantph zmm0, word ptr [rbx]{1to32}, 8\n"
     " vgetmantsh xmm3, xmm1, word ptr [rbx + 64], 0\n ret",
     {"regs": {3: DATA},
      "zmm": {1: h16(hb(9.0), hb(8.0)) + bytes(60)},
      "mem": {DATA: struct.pack("<H", hb(-6.0)),
              DATA + 64: struct.pack("<H", hb(6.0))}}),
    ("fp16_reduce",
     "vreduceph zmm0, zmm1, 0\n vreduceph zmm3, zmm1, 1\n"
     " vreduceph zmm4, zmm1, 2\n vreduceph zmm5, zmm1, 3\n"
     " vreduceph zmm6, zmm1, 0x10\n vreduceph zmm7, zmm1, 0xf1\n"
     " vreduceph zmm8, zmm1, 0xf2\n vreducesh xmm9, xmm10, xmm1, 0x21\n"
     " ret",
     {"zmm": {1: h16(*([hb(2.25), hb(-2.25), 0x7C00, 0xFC00,
                        0x0000, 0x8000, hb(100.5), hb(0.4),
                        hb(-0.4), 0x7E00, hb(3.0), hb(5.0),
                        0x0001, hb(0.1), hb(-0.1), hb(65504.0)] * 2)),
              10: h16(hb(9.0), hb(8.0)) + bytes(60)}}),
    ("fp16_reduce_bcast_disp",
     "vreduceph zmm0, word ptr [rbx]{1to32}, 0x10\n"
     " vreducesh xmm3, xmm1, word ptr [rbx + 64], 1\n ret",
     {"regs": {3: DATA},
      "zmm": {1: h16(hb(9.0), hb(8.0)) + bytes(60)},
      "mem": {DATA: struct.pack("<H", hb(2.25)),
              DATA + 64: struct.pack("<H", hb(-2.25))}}),
    # ---- slice J: XSAVEC/XSAVES/XRSTORS, MOVNTI/MOVDIRI/RDPID,
    # AVX512DQ range/reduce/fixup/fpclass/getmant/rcp14 residuals
    ("xsavec_partial_xrstor",
     "mov rbx, 0x20000\n mov eax, 0x22\n xor edx, edx\n"
     "xsavec [rbx]\n"
     "vpxord zmm0, zmm0, zmm0\n kxorw k1, k1, k1\n"
     "mov eax, 0x22\n xor edx, edx\n xrstor [rbx]\n ret",
     {"zmm": {0: bytes(range(64))}, "k": {1: 0xBEEF},
      "mem": {DATA: bytes([0xAA] * 1024)}, "dumps": [(DATA, 1024)]}),
    ("xsaves_xrstors",
     "mov rbx, 0x20000\n mov eax, 0x84\n xor edx, edx\n"
     "xsaves [rbx]\n"
     "vpxord zmm0, zmm0, zmm0\n vpxord zmm17, zmm17, zmm17\n"
     "mov eax, 0x84\n xor edx, edx\n xrstors [rbx]\n ret",
     {"zmm": {0: bytes(range(64)), 17: bytes(range(64, 128))},
      "mem": {DATA: bytes([0xAA] * 2048)}, "dumps": [(DATA, 2048)]}),
    ("xrstor_compacted_init_missing",
     "mov rbx, 0x20000\n mov eax, 0x20\n xor edx, edx\n"
     "xsavec [rbx]\n"
     "mov eax, 0xe7\n xor edx, edx\n xrstor [rbx]\n ret",
     {"zmm": {0: bytes([0xFF] * 64), 20: bytes([0x77] * 64)},
      "k": {2: 0x1234}, "dumps": [(DATA, 640)]}),
    ("trap_xrstors_standard",
     "mov rbx, 0x20000\n mov eax, 0xe7\n xor edx, edx\n"
     "xsave [rbx]\n xrstors [rbx]\n ret",
     {"mem": {DATA: bytes(2432)}}),
    ("xgetbv1_cpuid_d",
     "mov rdi, 0x20000\n"
     "mov ecx, 1\n xgetbv\n mov [rdi], rax\n mov [rdi+8], rdx\n"
     "mov eax, 13\n mov ecx, 1\n cpuid\n"
     "mov [rdi+16], rax\n mov [rdi+24], rbx\n"
     "mov [rdi+32], rcx\n mov [rdi+40], rdx\n"
     "mov eax, 13\n mov ecx, 2\n cpuid\n"
     "mov [rdi+48], rax\n mov [rdi+56], rbx\n"
     "mov eax, 13\n mov ecx, 3\n cpuid\n"
     "mov [rdi+64], rax\n mov [rdi+72], rbx\n"
     "mov eax, 13\n mov ecx, 6\n cpuid\n"
     "mov [rdi+80], rax\n mov [rdi+88], rbx\n"
     "mov eax, 13\n mov ecx, 7\n cpuid\n"
     "mov [rdi+96], rax\n mov [rdi+104], rbx\n ret",
     {"dumps": [(DATA, 112)]}),
    ("trap_xgetbv2", "mov ecx, 2\n xgetbv\n ret", {}),
    ("movnti_movdiri",
     "mov rbx, 0x20000\n mov rax, 0x1122334455667788\n"
     "movnti [rbx], rax\n movnti [rbx+8], eax\n"
     "movdiri [rbx+16], rax\n movdiri [rbx+24], eax\n ret",
     {"dumps": [(DATA, 32)]}),
    ("movdir64b_enqcmd",
     "mov rbx, 0x20000\n lea rax, [rbx+0x100]\n"
     "movdir64b rax, [rbx]\n"
     "lea rax, [rbx+0x200]\n enqcmd rax, [rbx+64]\n"
     "setz cl\n movzx ecx, cl\n"
     "lea rax, [rbx+0x300]\n enqcmds rax, [rbx]\n"
     "setz dl\n movzx edx, dl\n ret",
     {"mem": {DATA: bytes(range(128))},
      "dumps": [(DATA + 0x100, 64), (DATA + 0x200, 64),
                (DATA + 0x300, 64)]}),
    ("rdpid_flags",
     "stc\n rdpid rax\n rdpid r8\n setc bl\n movzx ebx, bl\n ret",
     {"regs": {0: 0xFFFF, 1: 0xFFFF}}),
    ("kmov_dq_gpr",
     "mov eax, 0xdeadbeef\n kmovd k1, eax\n"
     "mov rax, 0x1122334455667788\n kmovq k2, rax\n"
     "kmovd ecx, k1\n kmovq rdx, k2\n ret", {}),
    ("vrange_ps",
     "vrangeps zmm0, zmm1, zmm2, 0\n"
     "vrangeps zmm3, zmm1, zmm2, 5\n"
     "vrangeps zmm4, zmm1, zmm2, 13\n"
     "vrangess xmm5, xmm1, xmm2, 1\n ret",
     {"zmm": {1: struct.pack("<16I", *([0x40400000, 0xC0400000,
                                        0x7FC00000, 0x7F812345,
                                        0x80000000, 0x00000000,
                                        0x7F800000, 0xFF800000] * 2)),
              2: struct.pack("<16I", *([0x40000000] * 8 +
                                        [0x00000000, 0x80000000] * 4))}}),
    ("vrange_pd_bcast_disp",
     "vrangepd zmm0, zmm1, qword ptr [rbx+8]{1to8}, 2\n"
     "vrangesd xmm3, xmm1, qword ptr [rbx+16], 3\n ret",
     {"regs": {3: DATA},
      "zmm": {1: f64x8(3.0, -3.0, 0.5, -0.5, 0.0, -0.0,
                       float("inf"), float("nan"))},
      "mem": {DATA + 8: struct.pack("<d", 2.0),
              DATA + 16: struct.pack("<d", -1.5)}}),
    ("vreduce_ps",
     "vreduceps zmm0, zmm1, 0\n vreduceps zmm3, zmm1, 1\n"
     "vreduceps zmm4, zmm1, 0x21\n vreduceps zmm5, zmm1, 0xf2\n"
     "vreducess xmm6, xmm7, xmm1, 3\n ret",
     {"zmm": {1: f32x16(*([3.7, -3.7, 0.3, -0.0, 0.0,
                            float("inf"), float("-inf"),
                            float("nan")] * 2)),
              7: f32x16(*([9.0] * 16))}}),
    ("vreduce_pd",
     "vreducepd zmm0, zmm1, 0x13\n vreducesd xmm3, xmm4, xmm1, 2\n ret",
     {"zmm": {1: f64x8(3.7, -3.7, 100.25, -100.25, 1e300, 1e-300,
                       0.0, -0.0),
              4: f64x8(*([9.0] * 8))}}),
    ("vfixupimm_ps_mxcsr",
     "mov rbx, 0x20000\n"
     "vfixupimmps zmm0, zmm1, zmm2, 0xff\n"
     "stmxcsr dword ptr [rbx]\n ret",
     {"regs": {3: DATA},
      "zmm": {0: f32x16(*([111.0] * 16)),
              1: struct.pack("<16I", 0x7FC00000, 0x7F812345, 0,
                             0x3F800000, 0xFF800000, 0x7F800000,
                             0xC0200000, 0x40200000,
                             *([0x40200000] * 8)),
              2: struct.pack("<16I", *([0x76543210] * 16))},
      "dumps": [(DATA, 4)]}),
    ("vfixupimm_pd_scalar",
     "vfixupimmpd zmm0, zmm1, zmm2, 0\n"
     "vfixupimmss xmm3, xmm1, xmm2, 0xff\n"
     "vfixupimmsd xmm4, xmm1, xmm2, 0\n ret",
     {"zmm": {0: f64x8(*([111.0] * 8)),
              1: f64x8(0.0, 1.0, -2.5, float("inf"),
                       float("-inf"), float("nan"), 2.5, -0.0),
              2: struct.pack("<8Q", *([0x76543210] * 8)),
              3: f32x16(*([222.0] * 16)),
              4: f64x8(*([333.0] * 8))}}),
    ("vfpclass_ps_pd_scalar",
     "vfpclassps k1, zmm1, 0xff\n vfpclasspd k2, zmm2, 0x5a\n"
     "vfpclassss k3, xmm1, 0x02\n vfpclasssd k4, xmm2, 0x10\n ret",
     {"zmm": {1: struct.pack("<16I", 0x7FC00000, 0, 0x80000000,
                             0x7F800000, 0xFF800000, 0x00000001,
                             0xBF800000, 0x7F812345,
                             *([0x3F800000] * 8)),
              2: struct.pack("<8Q", 0xFFF8000000000000, 0,
                             0x8000000000000000, 0x7FF0000000000000,
                             0xFFF0000000000000, 1,
                             0xBFF0000000000000, 0x7FF4000000000000)}}),
    ("vgetmant_ps_pd_scalar",
     "vgetmantps zmm0, zmm1, 0\n vgetmantps zmm3, zmm1, 5\n"
     "vgetmantps zmm4, zmm1, 8\n vgetmantpd zmm5, zmm2, 3\n"
     "vgetmantss xmm6, xmm7, xmm1, 1\n"
     "vgetmantsd xmm8, xmm7, xmm2, 2\n ret",
     {"zmm": {1: f32x16(*([3.0, -3.0, 0.0, -0.0, float("inf"),
                            float("-inf"), float("nan"),
                            1e-40] * 2)),
              2: f64x8(3.0, -3.0, 0.75, 1.5, 0.0, -0.0,
                       float("inf"), 5e-324),
              7: f32x16(*([9.0] * 16))}}),
    ("vrcp14_ps_pd_scalar",
     "vrcp14ps zmm0, zmm1\n vrcp14pd zmm3, zmm2\n"
     "vrcp14ss xmm4, xmm5, xmm1\n vrcp14sd xmm6, xmm5, xmm2\n ret",
     {"zmm": {1: struct.pack("<16I", *([0x40400000, 0, 0x80000000,
                                        0x7F800000, 0xFF800000,
                                        0x00000001, 0x7F7FFFFF,
                                        0x7FC12345] * 2)),
              2: f64x8(3.0, 0.0, -0.0, float("inf"),
                       float("-inf"), 5e-324, 1.7976931348623157e308,
                       float("nan")),
              5: f32x16(*([9.0] * 16))}}),
    ("vrsqrt14_ps_pd_scalar",
     "vrsqrt14ps zmm0, zmm1\n vrsqrt14pd zmm3, zmm2\n"
     "vrsqrt14ss xmm4, xmm5, xmm1\n vrsqrt14sd xmm6, xmm5, xmm2\n ret",
     {"zmm": {1: struct.pack("<16I", *([0x40400000, 0, 0x80000000,
                                        0x7F800000, 0xC0400000,
                                        0x00000001, 0x7F7FFFFF,
                                        0x7FC12345] * 2)),
              2: f64x8(3.0, 0.0, -0.0, float("inf"),
                       -3.0, 5e-324, 1.7976931348623157e308,
                       float("nan")),
              5: f32x16(*([9.0] * 16))}}),
    ("vgetexp_vscalef_scalar",
     "vgetexpss xmm0, xmm1, xmm2\n vgetexpsd xmm3, xmm1, xmm4\n"
     "vscalefss xmm5, xmm1, xmm2\n vscalefsd xmm6, xmm1, xmm4\n"
     "vscalefss xmm7, xmm1, xmm2, {rd-sae}\n ret",
     {"zmm": {1: struct.pack("<4Q", *([0x400921FB54442D18] * 4)) +
              bytes(32),
              2: f32x16(*([2.7] + [0.0] * 15)),
              4: f64x8(*([2.7] + [0.0] * 7))}}),
    ("vcvtusi_family",
     "mov rax, -1\n vcvtusi2ss xmm0, xmm1, rax\n"
     "vcvtusi2sd xmm3, xmm1, rax\n"
     "vcvtss2usi rax, xmm2\n vcvttss2usi ecx, xmm2\n"
     "vcvtsd2usi rdx, xmm4\n vcvttsd2usi esi, xmm4\n"
     "vcvtss2usi rdi, xmm2, {rd-sae}\n ret",
     {"zmm": {1: f32x16(*([9.0] * 16)),
              2: f32x16(*([3.7] + [0.0] * 15)),
              4: f64x8(*([-0.5] + [0.0] * 7))}}),
    ("vmovdup_evex",
     "vmovsldup zmm0, zmm1\n vmovshdup ymm3, ymm1\n"
     "vmovddup zmm4{k1}, zmm2\n ret",
     {"zmm": {1: f32x16(*range(16)),
              2: f64x8(*range(8)),
              4: f64x8(*([111.0] * 8))},
      "k": {1: 0x55}}),
    ("vprol_vpror_imm_var",
     "vprold zmm0, zmm1, 5\n vprord zmm3, zmm1, 5\n"
     "vprolq zmm4, zmm2, 9\n vprorq zmm5, zmm2, 9\n"
     "vprolvd zmm6, zmm1, zmm7\n vprorvq zmm8, zmm2, zmm9\n ret",
     {"zmm": {1: i32x16(*range(16)),
              2: u64x8(*range(8)),
              7: i32x16(*([0, 1, 31, 32] * 4)),
              9: u64x8(*([0, 1, 63, 64] * 2))}}),
    ("vpshiftvw",
     "vpsrlvw zmm0, zmm1, zmm2\n vpsravw zmm3, zmm1, zmm2\n"
     "vpsllvw zmm4, zmm1, zmm2\n ret",
     {"zmm": {1: struct.pack("<32H", *([0x8001, 0x7FFF, 0xFFFF,
                                        0x1234] * 8)),
              2: struct.pack("<32H", *([0, 1, 15, 16] * 8))}}),
    ("vptestm_b_w",
     "vptestmb k1, zmm1, zmm2\n vptestmw k2, zmm1, zmm2\n"
     "vptestnmb k3, zmm1, zmm2\n vptestnmw k4, zmm1, zmm2\n ret",
     {"zmm": {1: bytes([0x0F, 0xF0, 0x00, 0xFF] * 16),
              2: bytes([0xF0, 0xF0, 0xFF, 0x00] * 16)}}),
    ("vpmaddubsw_vpmulhrsw",
     "vpmaddubsw zmm0, zmm1, zmm2\n vpmulhrsw zmm3, zmm4, zmm5\n ret",
     {"zmm": {1: bytes([255, 255, 128, 0] * 16),
              2: bytes([127, 127, 0x80, 0x80] * 16),
              4: struct.pack("<32h", *([-32768, 16384, 1000,
                                         -1000] * 8)),
              5: struct.pack("<32h", *([-32768, 16384, -1000,
                                         1000] * 8))}}),
    ("vpbroadcast_gpr",
     "mov eax, 0x11223344\n vpbroadcastb zmm0, eax\n"
     "vpbroadcastw zmm3, eax\n vpbroadcastd zmm4, eax\n"
     "mov rax, 0x1122334455667788\n vpbroadcastq zmm5, rax\n ret",
     {}),
    ("vbroadcast_x8_insert_extract",
     "mov rbx, 0x20000\n"
     "vbroadcastf32x8 zmm0, ymmword ptr [rbx]\n"
     "vbroadcasti64x4 zmm3, ymmword ptr [rbx+64]\n"
     "vinsertf32x8 zmm4, zmm0, ymm5, 1\n"
     "vextractf64x4 ymmword ptr [rbx+0x100]{k1}, zmm3, 1\n"
     "vextracti32x8 ymm6, zmm4, 0\n ret",
     {"regs": {3: DATA},
      "zmm": {5: f32x16(*range(16))},
      "k": {1: 0x5},
      "mem": {DATA: bytes(range(32)) + bytes(32) +
              bytes(range(32, 64)),
              DATA + 0x100: bytes([0xAA] * 32)},
      "dumps": [(DATA + 0x100, 32)]}),
    ("sae_dq_forms",
     "vrangeps zmm0, zmm1, zmm2, {sae}, 2\n"
     "vreduceps zmm3, zmm1, {sae}, 0x21\n"
     "vfixupimmps zmm4, zmm1, zmm2, {sae}, 0xff\n"
     "vgetmantps zmm5, zmm1, {sae}, 5\n"
     "vgetexpss xmm6, xmm7, xmm1, {sae}\n ret",
     {"zmm": {1: f32x16(*([3.7, -3.7, 0.0, 1.0] * 4)),
              2: struct.pack("<16I", *([0x76543210] * 16)),
              4: f32x16(*([111.0] * 16)),
              7: f32x16(*([9.0] * 16))}}),
    ("disp8_scalar_dq",
     "mov rbx, 0x20000\n"
     "vrangess xmm0, xmm1, dword ptr [rbx+4], 1\n"
     "vfpclasssd k1, qword ptr [rbx+8], 0x08\n"
     "vrcp14ss xmm3, xmm1, dword ptr [rbx+8]\n"
     "vreducess xmm4, xmm1, dword ptr [rbx+12], 0\n ret",
     {"regs": {3: DATA},
      "zmm": {1: f32x16(*([3.7] + [9.0] * 15))},
      "mem": {DATA: struct.pack("<f", 99.0) +
              struct.pack("<f", 2.0) +
              struct.pack("<d", float("inf")) +
              struct.pack("<f", 3.7)}}),
    # ---- VP2INTERSECT / SHA512 / SM3 / SM4 residuals
    ("vp2intersect_d_q_bcast",
     "mov rbx, 0x20000\n"
     "vp2intersectd k0, zmm3, zmm4\n"
     "vp2intersectq k2, ymm5, ymmword ptr [rbx]\n"
     "vp2intersectd k4, xmm3, dword ptr [rbx+64]{1to4}\n"
     "vp2intersectq k6, zmm5, qword ptr [rbx+72]{1to8}\n ret",
     {"regs": {3: DATA},
      "zmm": {3: struct.pack("<16I", *[i * 7 % 11
                                        for i in range(16)]),
              4: struct.pack("<16I", *[i * 5 % 11
                                        for i in range(16)]),
              5: struct.pack("<8Q", *[i * 3 % 7
                                       for i in range(8)])},
      "k": {0: (1 << 64) - 1, 1: (1 << 64) - 1},
      "mem": {DATA: struct.pack("<4Q", 0, 2, 4, 6) + bytes(32)
              + struct.pack("<I", 5) + bytes(4)
              + struct.pack("<Q", 3)}}),
    ("vp2intersect_aaa_unsupported",
     ".byte 0x62, 0xf2, 0x67, 0x49, 0x68, 0xdc\n ret", {}),
    ("sha512_rnds_msg",
     "vsha512msg1 ymm1, xmm2\n vsha512msg2 ymm1, ymm3\n"
     "vsha512rnds2 ymm4, ymm5, xmm6\n"
     "vsha512rnds2 ymm5, ymm4, xmm6\n ret",
     {"ymm": {1: struct.pack("<4Q", 0x0123456789abcdef,
                             0xfedcba9876543210, 42,
                             0x8000000000000000),
              2: struct.pack("<4Q", 0x1111111111111111, 2, 3, 4),
              3: struct.pack("<4Q", 5, 6, 0x7777777777777777,
                             0x1234567890abcdef),
              4: struct.pack("<4Q", 0x5be0cd19137e2179,
                             0x1f83d9abfb41bd6b,
                             0xa54ff53a5f1d36f1,
                             0x3c6ef372fe94f82b),
              5: struct.pack("<4Q", 0x9b05688c2b3e6c1f,
                             0x510e527fade682d1,
                             0xbb67ae8584caa73b,
                             0x6a09e667f3bcc908),
              6: struct.pack("<4Q", 0x6162638000000000
                             + 0x428a2f98d728ae22, 0x7137449123ef65cd,
                             9, 9)}}),
    ("sha512_msg_mem_unsupported",
     "mov rbx, 0x20000\n"
     ".byte 0xc4, 0xe2, 0x7f, 0xcc, 0x08\n ret",
     {"regs": {3: DATA}}),
    ("sm3_msg_rnds",
     "mov rbx, 0x20000\n"
     "vsm3msg1 xmm1, xmm2, xmmword ptr [rbx]\n"
     "vsm3msg2 xmm1, xmm4, xmm5\n"
     "vsm3rnds2 xmm6, xmm7, xmmword ptr [rbx+16], 0\n"
     "vsm3rnds2 xmm7, xmm6, xmm5, 14\n"
     "vsm3rnds2 xmm6, xmm7, xmm5, 16\n"
     "vsm3rnds2 xmm7, xmm6, xmm5, 0xff\n ret",
     {"regs": {3: DATA},
      "ymm": {1: struct.pack("<4I", 0, 0, 0, 0) + bytes(16),
              2: struct.pack("<4I", 0, 0, 24, 0) + bytes(16),
              4: struct.pack("<4I", 0x61626380, 0, 0, 0)
              + bytes(16),
              5: struct.pack("<4I", 1, 2, 3, 4) + bytes(16),
              6: struct.pack("<4I", 0xb0fb0e4e, 0xe38dee4d,
                             0xda8a0600, 0x172442d7) + bytes(16),
              7: struct.pack("<4I", 0x163138aa, 0xa96f30bc,
                             0x4914b2b9, 0x7380166f) + bytes(16)},
      "mem": {DATA: struct.pack("<4I", 0x61626380, 0, 0, 0)
              + struct.pack("<4I", 0x61626380, 0, 0, 0)}}),
    ("sm4_vex_evex",
     "mov rbx, 0x20000\n"
     "vsm4key4 xmm1, xmm2, xmmword ptr [rbx]\n"
     "vsm4rnds4 ymm3, ymm2, ymmword ptr [rbx+32]\n"
     "vsm4key4 zmm4, zmm2, zmmword ptr [rbx+64]\n"
     "vsm4rnds4 zmm5, zmm4, zmm6\n ret",
     {"regs": {3: DATA},
      "zmm": {2: bytes(range(64)),
              6: bytes(range(64, 128))},
      "mem": {DATA: bytes(range(128, 256))}}),
    ("sm4_evex_mask_unsupported",
     ".byte 0x62, 0xf2, 0x6f, 0x49, 0xda, 0xcb\n ret", {}),
    ("cpuid_vp2_sha512_sm",
     "mov rdi, 0x20000\n"
     "mov eax, 7\n xor ecx, ecx\n cpuid\n mov [rdi], rdx\n"
     "mov eax, 7\n mov ecx, 1\n cpuid\n"
     "mov [rdi+8], rax\n mov [rdi+16], rdx\n"
     "mov eax, 0x24\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+24], rax\n mov [rdi+32], rbx\n ret",
     {"dumps": [(DATA, 40)]}),
    # AMX-TILE/INT8/BF16 + XSAVE tile components + XFD
    ("amx_int8_bf16",
     "mov rax, 0x20000\n ldtilecfg [rax]\n"
     "mov ecx, 64\n"
     "lea rbx, [rax+64]\n tileloadd tmm1, [rbx+rcx]\n"
     "lea rbx, [rax+192]\n tileloadd tmm2, [rbx+rcx]\n"
     "lea rbx, [rax+320]\n tileloadd tmm0, [rbx+rcx]\n"
     "tdpbssd tmm0, tmm1, tmm2\n"
     "lea rbx, [rax+448]\n tilestored [rbx+rcx], tmm0\n"
     "lea rbx, [rax+576]\n tileloadd tmm4, [rbx+rcx]\n"
     "lea rbx, [rax+704]\n tileloaddt1 tmm5, [rbx+rcx]\n"
     "lea rbx, [rax+832]\n tileloadd tmm3, [rbx+rcx]\n"
     "tdpbf16ps tmm3, tmm4, tmm5\n"
     "lea rbx, [rax+960]\n tilestored [rbx+rcx], tmm3\n"
     "lea rbx, [rax+1088]\n sttilecfg [rbx]\n ret",
     {"mem": {DATA: amx_cfg([(2, 8), (2, 8), (2, 8),
                             (2, 8), (2, 8), (2, 8)]),
              DATA + 64: bytes([1, 2, 3, 4, 5, 6, 7, 8]) + bytes(56)
              + bytes([0xFF, 0xFE, 10, 20, 30, 40, 50, 60]),
              DATA + 192: bytes([1, 0, 0, 0, 0, 1, 0, 0]) + bytes(56)
              + bytes([0, 0, 1, 0, 0, 0, 0, 1]),
              DATA + 320: struct.pack("<2i", 100, -100) + bytes(56)
              + struct.pack("<2i", 7, 8),
              DATA + 576: struct.pack("<4H", 0x3F80, 0x4000,
                                      0xBF80, 0x3C00) + bytes(56)
              + struct.pack("<4H", 0x7F80, 0x0001, 0x7FC1, 0x3F80),
              DATA + 704: struct.pack("<4H", 0x4000, 0x3F80,
                                      0x3F80, 0x4000) + bytes(56)
              + struct.pack("<4H", 0, 0x3F80, 0x3F80, 0x3F80),
              DATA + 832: struct.pack("<2f", 1.5, -0.25) + bytes(56)
              + struct.pack("<2f", 0.0, 2.0)},
      "dumps": [(DATA + 448, 128), (DATA + 960, 128),
                (DATA + 1088, 64)]}),
    ("amx_signedness",
     "mov rax, 0x20000\n ldtilecfg [rax]\n mov ecx, 64\n"
     "lea rbx, [rax+64]\n tileloadd tmm1, [rbx+rcx]\n"
     "lea rbx, [rax+192]\n tileloadd tmm2, [rbx+rcx]\n"
     "tilezero tmm0\n tdpbsud tmm0, tmm1, tmm2\n"
     "lea rbx, [rax+320]\n tilestored [rbx+rcx], tmm0\n"
     "tilezero tmm0\n tdpbusd tmm0, tmm1, tmm2\n"
     "lea rbx, [rax+448]\n tilestored [rbx+rcx], tmm0\n"
     "tilezero tmm0\n tdpbuud tmm0, tmm1, tmm2\n"
     "lea rbx, [rax+576]\n tilestored [rbx+rcx], tmm0\n ret",
     {"mem": {DATA: amx_cfg([(2, 8), (2, 8), (2, 8)]),
              DATA + 64: bytes([0x80, 0xFF, 2, 3, 4, 5, 6, 7])
              + bytes(56) + bytes(range(8)),
              DATA + 192: bytes([0xFF, 2, 0x80, 4, 5, 6, 7, 8])
              + bytes(56) + bytes([8, 7, 6, 5, 4, 3, 2, 1])},
      "dumps": [(DATA + 320, 384)]}),
    ("amx_load_stride_startrow",
     "mov rax, 0x20000\n ldtilecfg [rax]\n"
     "mov rbx, 0x20100\n mov ecx, 16\n"
     "tileloadd tmm0, [rbx+rcx*2+8]\n"
     "mov rbx, 0x20200\n tilestored [rbx+rcx], tmm0\n"
     "sttilecfg [rbx+64]\n ret",
     {"mem": {DATA: amx_cfg([(3, 12)], start_row=1),
              DATA + 0x100 + 8: bytes(range(12)) + bytes(20)
              + bytes(range(12, 24)) + bytes(20)
              + bytes(range(24, 36))},
      "dumps": [(DATA + 0x200, 128)]}),
    ("amx_xsave_roundtrip",
     "mov rax, 0x20000\n ldtilecfg [rax]\n mov ecx, 64\n"
     "lea rbx, [rax+64]\n tileloadd tmm1, [rbx+rcx]\n"
     "mov rbx, 0x21000\n mov eax, 0x60000\n xor edx, edx\n"
     "xsave [rbx]\n tilerelease\n"
     "mov eax, 0x60000\n xor edx, edx\n xrstor [rbx]\n"
     "mov rbx, 0x20200\n mov ecx, 64\n"
     "tilestored [rbx+rcx], tmm1\n"
     "sttilecfg [rbx+128]\n ret",
     {"mem": {DATA: amx_cfg([(2, 8), (2, 8)]),
              DATA + 64: bytes(range(8)) + bytes(56)
              + bytes(range(8, 16))},
      "dumps": [(DATA + 0x200, 192), (0x21000 + 512, 16),
                (0x21000 + 2432, 128)]}),
    ("cpuid_amx_xfd",
     "mov rdi, 0x20000\n"
     "mov eax, 0\n xor ecx, ecx\n cpuid\n mov [rdi], rax\n"
     "mov eax, 7\n xor ecx, ecx\n cpuid\n mov [rdi+8], rdx\n"
     "mov eax, 13\n mov ecx, 17\n cpuid\n"
     "mov [rdi+16], rax\n mov [rdi+24], rbx\n"
     "mov eax, 13\n mov ecx, 18\n cpuid\n"
     "mov [rdi+32], rax\n mov [rdi+40], rbx\n"
     "mov eax, 0x1d\n mov ecx, 1\n cpuid\n"
     "mov [rdi+48], rax\n mov [rdi+56], rbx\n"
     "mov [rdi+64], rcx\n"
     "mov eax, 0x1e\n xor ecx, ecx\n cpuid\n"
     "mov [rdi+72], rbx\n"
     "xor ecx, ecx\n xgetbv\n mov [rdi+80], rax\n ret",
     {"dumps": [(DATA, 88)]}),
    ("amx_bf16_ftz_edge",
     "mov rax, 0x20000\n ldtilecfg [rax]\n mov ecx, 64\n"
     "lea rbx, [rax+64]\n tileloadd tmm1, [rbx+rcx]\n"
     "lea rbx, [rax+192]\n tileloadd tmm2, [rbx+rcx]\n"
     "tilezero tmm0\n tdpbf16ps tmm0, tmm1, tmm2\n"
     "lea rbx, [rax+320]\n tilestored [rbx+rcx], tmm0\n ret",
     {"mem": {DATA: amx_cfg([(1, 4), (1, 8), (2, 4)]),
              DATA + 64: struct.pack("<4H", 0x0080, 0, 0x0080, 0),
              DATA + 192: struct.pack("<HH", 0x3F80, 0) + bytes(60)
              + struct.pack("<HH", 0xB380, 0)},
      "dumps": [(DATA + 320, 64)]}),
    ("trap_amx_xfd_nm",
     "mov rax, 0x20000\n ldtilecfg [rax]\n"
     "mov ecx, 0x1c4\n mov eax, 0x40000\n xor edx, edx\n"
     "wrmsr\n tilezero tmm0\n ret",
     {"mem": {DATA: amx_cfg([(2, 8)])}}),
    ("trap_amx_config_gp",
     "mov rax, 0x20000\n ldtilecfg [rax]\n ret",
     {"mem": {DATA: bytes([2] + [0] * 63)}}),
    ("trap_amx_unconfigured_ud",
     "tilezero tmm0\n ret", {}),
    ("amx_tdpfp16_unsupported",
     "mov rax, 0x20000\n ldtilecfg [rax]\n"
     "tdpfp16ps tmm0, tmm1, tmm2\n ret",
     {"mem": {DATA: amx_cfg([(1, 4), (1, 4), (1, 4)])}}),
    # CET shadow stack / IBT (slice C; opt-in via WRMSR, CPUID
    # CET-SS/CET-IBT unadvertised).  Shadow stack at DATA+0x100,
    # restore token at DATA+0xF8 holding (DATA+0x100)|1.
    ("cet_shadow_call_ret",
     "mov ecx, 0x6a0\n mov eax, 1\n xor edx, edx\n wrmsr\n"
     "mov rax, 0x200f8\n .byte 0xf3,0x0f,0x01,0x28\n"  # rstorssp
     "call 1f\n jmp 2f\n1: .byte 0xf3,0x0f,0x1e,0xfa\n"
     "mov rbx, 42\n ret\n"
     "2: .byte 0xf3,0x48,0x0f,0x1e,0xcb\n"              # rdsspq rbx
     "mov eax, 1\n .byte 0xf3,0x48,0x0f,0xae,0xe8\n"   # incsspq
     "mov ecx, 0x6a0\n xor eax, eax\n xor edx, edx\n wrmsr\n"
     "ret",
     {"mem": {DATA + 0xF8: struct.pack("<Q", (DATA + 0x100) | 1)},
      "dumps": [(DATA + 0xE0, 0x40)]}),
    ("cet_ibt_indirect_ok",
     "mov ecx, 0x6a0\n mov eax, 4\n xor edx, edx\n wrmsr\n"
     "lea rax, [rip+4]\n call rax\n jmp 2f\n"
     ".byte 0xf3,0x0f,0x1e,0xfa\n mov rbx, 11\n ret\n2: ret",
     {}),
    ("trap_cet_ibt_no_endbr",
     "mov ecx, 0x6a0\n mov eax, 4\n xor edx, edx\n wrmsr\n"
     "lea rax, [rip+4]\n call rax\n jmp 2f\n"
     "mov rbx, 11\n ret\n2: ret",
     {}),
    ("trap_cet_ret_mismatch",
     "mov ecx, 0x6a0\n mov eax, 1\n xor edx, edx\n wrmsr\n"
     "mov rax, 0x200f8\n .byte 0xf3,0x0f,0x01,0x28\n"
     "call 1f\n jmp 2f\n1: mov rax, 0x200f0\n"
     "mov qword ptr [rax], 0x9999\n ret\n2: ret",
     {"mem": {DATA + 0xF8: struct.pack("<Q", (DATA + 0x100) | 1)}}),
    ("cet_wruss_saveprevssp",
     "mov ecx, 0x6a0\n mov eax, 3\n xor edx, edx\n wrmsr\n"
     "mov rax, 0x200f8\n .byte 0xf3,0x0f,0x01,0x28\n"  # rstorssp A
     "mov eax, 1\n .byte 0xf3,0x48,0x0f,0xae,0xe8\n"   # incsspq
     "mov rax, 0x201f8\n .byte 0xf3,0x0f,0x01,0x28\n"  # rstorssp B
     ".byte 0xf3,0x0f,0x01,0xea\n"                      # saveprevssp
     "mov rax, 0x20180\n mov rcx, 0x1122334455667788\n"
     ".byte 0x66,0x48,0x0f,0x38,0xf5,0x08\n"            # wrussq
     "mov ecx, 0x6a0\n xor eax, eax\n xor edx, edx\n wrmsr\n"
     "ret",
     {"mem": {DATA + 0xF8: struct.pack("<Q", (DATA + 0x100) | 1),
              DATA + 0x1F8: struct.pack("<Q", (DATA + 0x200) | 1)},
      "dumps": [(DATA + 0xE0, 0x40), (DATA + 0x180, 8),
                (DATA + 0x1F0, 0x10)]}),
    ("cet_setssbsy_clrssbsy",
     "mov ecx, 0x6a2\n mov eax, 1\n xor edx, edx\n wrmsr\n"
     "mov ecx, 0x6a4\n mov eax, 0x20100\n xor edx, edx\n wrmsr\n"
     ".byte 0xf3,0x0f,0x01,0xe8\n"                      # setssbsy
     "mov rax, 0x20100\n .byte 0xf3,0x0f,0xae,0x30\n"  # clrssbsy
     "setc bl\n movzx ebx, bl\n ret",
     {"mem": {DATA + 0x100: struct.pack("<Q", DATA + 0x100)},
      "dumps": [(DATA + 0x100, 8)]}),
    # AVX10.2 VMINMAX (slice C; executed, AVX10 unadvertised)
    ("vminmaxps_min_number",
     evex_minmax(0, 1, 2, 0x14) + "\n ret",
     {"zmm": {1: struct.pack("<4f", 2.0, -0.0, float("nan"), 1.0)
              + bytes(48),
              2: struct.pack("<4f", -3.0, 0.0, 1.0, float("nan"))
              + bytes(48)}}),
    ("vminmaxpd_maxmag_512",
     evex_minmax(0, 1, 2, 0x07, w=1, ll=2) + "\n ret",
     {"zmm": {1: struct.pack("<8d", -5.0, 5.0, 1.0, -1.0,
                             0.0, -0.0, 100.0, -100.0),
              2: struct.pack("<8d", 5.0, -5.0, -2.0, 2.0,
                             -0.0, 0.0, -99.0, 99.0)}}),
    ("vminmaxph_min",
     evex_minmax(0, 1, 2, 0x04, pp=0) + "\n ret",
     {"zmm": {1: struct.pack("<8H", 0x4000, 0x8000, 0x7E00,
                             0x3C00, 0, 0, 0, 0) + bytes(48),
              2: struct.pack("<8H", 0xC200, 0x0000, 0x3C00,
                             0x7E00, 0, 0, 0, 0) + bytes(48)}}),
    ("vminmaxss_scalar_mem",
     "mov rax, 0x20000\n" + evex_minmax(0, 1, 0, 0x04, op=0x53,
                                         mem=True) + "\n ret",
     {"zmm": {1: struct.pack("<fI", 7.0, 0xDEADBEEF) + bytes(56)},
      "mem": {DATA: struct.pack("<f", 2.0)}}),
    ("vminmaxsd_scalar_nan",
     evex_minmax(0, 1, 2, 0x15, w=1, op=0x53) + "\n ret",
     {"zmm": {1: struct.pack("<d", float("nan")) + bytes(56),
              2: struct.pack("<d", 4.0) + bytes(56)}}),
    ("vminmaxsh_scalar",
     evex_minmax(0, 1, 2, 0x05, pp=0, op=0x53) + "\n ret",
     {"zmm": {1: struct.pack("<H", 0x4000) + bytes(62),
              2: struct.pack("<H", 0xC200) + bytes(62)}}),
    ("vminmaxps_mask_broadcast_sae",
     "mov rax, 0x20000\n"
     + evex_minmax(0, 1, 0, 0x05, mask=1, zeroing=True,
                   broadcast=True, mem=True) + "\n"
     + evex_minmax(3, 1, 2, 0x04, broadcast=True) + "\n ret",
     {"zmm": {1: struct.pack("<4f", 1.0, 5.0, -2.0, 9.0)
              + bytes(48),
              2: struct.pack("<16f", *([6.0] * 16))},
      "k": {1: 0b0101},
      "mem": {DATA: struct.pack("<f", 3.0)}}),
    # traps / unsupported (error class must match)
    ("trap_int3", "int3\n ret", {}),
    ("trap_ud2", "ud2\n ret", {}),
    ("trap_div0", "mov rax, 1\n xor edx, edx\n xor ecx, ecx\n div rcx\n ret", {}),
]


def run_python(code, init):
    cpu = X86Min()
    cpu.map_region(HALT, 0x10, "rx")
    cpu.load(code, 0x10000)
    for i, v in init.get("regs", {}).items():
        cpu.reg[REGS[i]] = v
    for i, b in init.get("ymm", {}).items():
        cpu._ymm[i] = int.from_bytes(b, "little")
    for i, b in init.get("zmm", {}).items():
        cpu.zmm[i] = int.from_bytes(b, "little")  # syncs ymm low half
    for i, v in init.get("k", {}).items():
        cpu.k[i] = v
    for addr, b in init.get("mem", {}).items():
        if not cpu.is_mapped(addr, len(b)):
            cpu.map_region(addr, len(b), "rwx")
        cpu.write(addr, b)
    if "flags" in init:
        f = init["flags"]
        cpu.cf, cpu.pf, cpu.af, cpu.zf, cpu.sf, cpu.of, cpu.df = (
            c == "1" for c in f)
    cpu.reg["rsp"] -= 8
    cpu.write(cpu.reg["rsp"], struct.pack("<Q", HALT))
    error = ""
    try:
        steps = 0
        while cpu.rip != HALT:
            if steps >= 1000000:
                raise RuntimeError("step limit")
            cpu.step()
            steps += 1
    except UnsupportedOpcode as e:
        error = f"unsupported:{e.byte:02x}@{e.rip:x}:{e.detail}"
    except Trap as e:
        error = f"trap:{e.kind}"
    except MemoryError:
        error = "mem"
    dumps = []
    for addr, n in init.get("dumps", []):
        dumps.append(cpu.read(addr, n).hex())
    return {
        "error": error,
        "regs": [format(cpu.reg[r], "x") for r in REGS],
        "rip": format(cpu.rip, "x"),
        "flags": "".join("1" if x else "0" for x in
                         (cpu.cf, cpu.pf, cpu.af, cpu.zf, cpu.sf,
                          cpu.of, cpu.df)),
        "ymm": [cpu._ymm[i].to_bytes(32, "little").hex() for i in range(16)],
        "zmm": [(cpu._sync_zmm_in() or cpu._zmm[i]).to_bytes(64, "little").hex()
                for i in range(32)],
        "k": [format(cpu.k[i], "x") for i in range(8)],
        "st": [format(struct.unpack("<Q", struct.pack("<d", v))[0], "x")
               for v in cpu.st],
        "dumps": dumps,
    }


def run_native(name, code, init):
    lines = [f"CASE {name}", f"CODE {code.hex()}"]
    for i, v in init.get("regs", {}).items():
        lines.append(f"REG {i} {v:x}")
    for i, b in init.get("ymm", {}).items():
        lines.append(f"YMM {i} {b.hex()}")
    for i, b in init.get("zmm", {}).items():
        lines.append(f"ZMM {i} {b.hex()}")
    for i, v in init.get("k", {}).items():
        lines.append(f"K {i} {v:x}")
    for addr, b in init.get("mem", {}).items():
        lines.append(f"MEM {addr:x} {b.hex()}")
    if "flags" in init:
        lines.append(f"FLAGS {init['flags']}")
    for addr, n in init.get("dumps", []):
        lines.append(f"DUMP {addr:x} {n}")
    lines.append("RUN")
    out = subprocess.run([CLI, "case"], input="\n".join(lines).encode(),
                         capture_output=True, check=True)
    return json.loads(out.stdout)


class TestGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_cli()

    def test_cases(self):
        for name, asm, init in CASES:
            with self.subTest(case=name):
                code = assemble(asm)
                want = run_python(code, init)
                got = run_native(name, code, init)
                # error text: compare class prefix (detail may differ)
                self.assertEqual(got["error"].split(":")[0],
                                 want["error"].split(":")[0],
                                 f"{name} error")
                for key in ("regs", "rip", "flags", "ymm", "zmm", "k", "st", "dumps"):
                    self.assertEqual(got[key], want[key], f"{name} {key}")


class TestPeEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_cli()
        import build_sample_pe
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build(cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest("clang/ld.lld unavailable (not-run)")

    def test_pe_native_vs_python_128x128(self):
        # C++ run
        out = subprocess.run(
            [CLI, "pe", self.pe_path, "128", "128", "2", "1", "1"],
            capture_output=True, text=True, check=True)
        native = json.loads(out.stdout)
        self.assertIn("GainInvert", native["about"])
        self.assertEqual([p["name"] for p in native["params"]],
                         ["Input", "Gain", "Invert", "Channels"])
        self.assertEqual(native["missing_imports"], 0)
        self.assertEqual(native["missing_suites"], 0)
        # Python run, same pixels/settings
        from native_host import NativeAEHost
        from pe_runtime import PERuntime
        with open(self.pe_path, "rb") as f:
            data = f.read()
        rt = PERuntime()
        rt.load_pe(data)
        host = NativeAEHost(rt, rt.resolve_export("EffectMain"))
        host.about()
        host.global_setup()
        host.params_setup()
        host.send("SEQUENCE_SETUP")
        host.set_param("Gain", 2.0)
        host.set_param("Invert", True)
        host.set_param("Channels", 1)
        pixels = [(1.0, (i % 251) / 251.0, (i % 241) / 241.0,
                   (i % 239) / 239.0) for i in range(128 * 128)]
        exec_before = rt.cpu.executed
        t0 = time.time()
        result = host.render(pixels, 128, 128)
        py_s = time.time() - t0
        py_exec = rt.cpu.executed - exec_before
        py_checksum = sum(sum(p) for p in result)
        self.assertAlmostEqual(native["checksum"], py_checksum, places=3)
        for g, w in zip(native["first"], result[0]):
            self.assertAlmostEqual(g, w, places=6)
        print(f"\n128x128 render: C++ {native['render_s']:.4f}s "
              f"({native['executed_render']} instr, "
              f"{native['executed_render'] / native['render_s'] / 1e6:.1f}M instr/s) "
              f"vs Python {py_s:.2f}s ({py_exec} instr, "
              f"{py_exec / py_s / 1e3:.0f}k instr/s); "
              f"speedup {py_s / native['render_s']:.0f}x")
        host.shutdown()


# ----------------------------------------------------------------------
# SEH / C++ exception parity: native C++ dispatcher (pe_pf.cpp seh
# port) vs Python seh.py + pe_runtime.py.  Two drivers:
#   * the real exception sample PE (exception_plugin.c/.cpp built by
#     build_sample_pe.build_exception_sample: __try/__except/
#     __finally, divide-by-zero trap, C++ throw/catch incl. base
#     adjustment, rethrow, CRT startup, TLS) called export by export
#     through hostemu_cli `call`;
#   * synthetic images (hand-built FuncInfo4 tables and vectored-
#     handler guest code, same construction as
#     test_seh_fh4_vectored.py) run through hostemu_cli `image`.
# Results, scratch cells, missing-handler count and the dispatch
# log (code+kind sequence) must match Python exactly.
# ----------------------------------------------------------------------
class TestSehPeEndToEnd(unittest.TestCase):
    CALLS = ["get_static_value", "get_dllmain_reason",
             "seh_raise_test", "seh_nested_test",
             "seh_div0_test:0", "seh_div0_test:4",
             "seh_unhandled_test", "cxx_value_test",
             "cxx_ellipsis_test", "cxx_rethrow_test",
             "cxx_polymorphic_test", "local_static_test",
             "local_static_test", "tls_test", "tls_test",
             "get_atexit_ran"]

    @classmethod
    def setUpClass(cls):
        build_cli()
        import build_sample_pe
        cls._td = tempfile.TemporaryDirectory()
        cls.pe_path = build_sample_pe.build_exception_sample(
            cls._td.name)
        if cls.pe_path is None:
            raise unittest.SkipTest(
                "clang/ld.lld unavailable (not-run)")

    def test_exception_sample_native_vs_python(self):
        out = subprocess.run(
            [CLI, "call", self.pe_path] + self.CALLS,
            capture_output=True, text=True, check=True)
        native = json.loads(out.stdout)
        import seh
        from pe_runtime import PERuntime
        with open(self.pe_path, "rb") as f:
            data = f.read()
        rt = PERuntime()
        report = rt.load_pe(data)
        results = []
        for spec in self.CALLS:
            name, _, arg = spec.partition(":")
            args = [int(arg)] if arg else []
            try:
                results.append({
                    "name": name,
                    "result": rt.call_guest(
                        rt.resolve_export(name), args) & 0xFFFFFFFF})
            except seh.UnhandledGuestException as e:
                results.append({"name": name,
                                "unhandled": "%08x" % e.code})
        self.assertEqual(native["exception_entries"],
                         report["exception_entries"])
        self.assertGreater(native["exception_entries"], 0)
        self.assertEqual(native["missing_imports"],
                         len(report["missing_imports"]))
        self.assertEqual(native["results"], results)
        # known values (test_native_pe.TestExceptionPE)
        by_name = {}
        for r in results:
            by_name.setdefault(r["name"], []).append(
                r.get("result", r.get("unhandled")))
        self.assertEqual(by_name["seh_raise_test"], [101])
        self.assertEqual(by_name["seh_nested_test"], [55])
        self.assertEqual(by_name["seh_div0_test"], [7, 25])
        self.assertEqual(by_name["seh_unhandled_test"], ["e0000003"])
        self.assertEqual(by_name["cxx_polymorphic_test"], [42])
        self.assertEqual(native["missing_handlers"],
                         len(rt.missing_handlers))
        self.assertEqual(
            native["dispatch_log"],
            [{"code": "%08x" % code, "kind": kind}
             for code, _addr, kind, *_rest
             in rt.dispatcher.dispatch_log])


_SEH_BASE = 0x180000000
_SEH_TRAMP = 0x7F1000000000


def _enc_uint(v):
    """FuncInfo4 compressed unsigned integer (test_seh_fh4_vectored)."""
    if v < 0x80:
        return bytes([v << 1])
    if v < 0x4000:
        return bytes([((v & 0x3F) << 2) | 1, v >> 6])
    if v < 0x200000:
        return bytes([((v & 0x1F) << 3) | 3, (v >> 5) & 0xFF,
                      v >> 13])
    if v < 0x10000000:
        return bytes([((v & 0xF) << 4) | 7, (v >> 4) & 0xFF,
                      (v >> 12) & 0xFF, v >> 20])
    return bytes([((v & 7) << 5) | 15, (v >> 3) & 0xFF,
                  (v >> 11) & 0xFF, (v >> 19) & 0xFF, v >> 27])


class _SehImage:
    """Synthetic guest image; trampoline placeholders use the same
    allocation order/addresses as both runtimes' register_host."""

    def __init__(self):
        self.data = bytearray(0x10000)
        self.scratch = 0x8000
        self.tramps = []
        self.pdata = []
        self.ops = []

    def write(self, rva, blob):
        self.data[rva:rva + len(blob)] = blob

    def tramp(self, name):
        if name not in self.tramps:
            self.tramps.append(name)
        return _SEH_TRAMP + 0x10 * self.tramps.index(name)

    def thunk(self, rva, name):
        self.write(rva, b"\x48\xB8" + struct.pack(
            "<Q", self.tramp(name)) + b"\xFF\xE0")

    def call_host(self, addr):
        return b"\x48\xB8" + struct.pack("<Q", addr) + b"\xFF\xD0"


def _seh_build_fh4(ehs=True, typed=True):
    import seh
    img = _SehImage()
    # dtor_obj / frame funclet / catch funclet (see
    # test_seh_fh4_vectored.TestFuncInfo4Dispatch._build)
    img.write(0x1300, bytes([0x8B, 0x01, 0x48, 0x8D, 0x0D, 0, 0, 0, 0,
                             0x01, 0x01, 0xC3]))
    img.write(0x1300 + 5, struct.pack(
        "<i", (_SEH_BASE + img.scratch) - (_SEH_BASE + 0x1300 + 9)))
    img.write(0x1200, bytes([0x48, 0x8D, 0x0D, 0, 0, 0, 0, 0x81, 0x41,
                             0x08, 0xE8, 0x03, 0, 0, 0xC3]))
    img.write(0x1200 + 3, struct.pack(
        "<i", (_SEH_BASE + img.scratch) - (_SEH_BASE + 0x1200 + 7)))
    img.write(0x1400, bytes([0x8B, 0x4A, 0x30, 0x4C, 0x8D, 0x05, 0, 0,
                             0, 0, 0x41, 0x89, 0x48, 0x10, 0x31, 0xC0,
                             0xC3]))
    img.write(0x1400 + 6, struct.pack(
        "<i", (_SEH_BASE + img.scratch) - (_SEH_BASE + 0x1400 + 10)))
    img.thunk(0x2000, "__CxxFrameHandler4")
    img.write(0x5000, bytes(16) + b".?AVMyErr@@\0")
    img.write(0x5100, struct.pack("<IIiiiiI", 0, 0x5000, 0, -1, 0, 4, 0))
    img.write(0x5200, struct.pack("<iI", 1, 0x5100))
    img.write(0x5300, struct.pack("<IIII", 0, 0, 0, 0x5200))
    img.write(0x5400, struct.pack("<i", 4242))
    e0 = _enc_uint(seh.FH4_UNWIND_FRAME) + struct.pack("<I", 0x1200)
    e1 = _enc_uint(seh.FH4_UNWIND_DTOR_OBJ | (len(e0) << 2)) \
        + struct.pack("<I", 0x1300) + _enc_uint(0x20)
    img.write(0x4100, _enc_uint(2) + e0 + e1)
    if typed:
        catch = _enc_uint(1) + bytes([0x17]) + _enc_uint(0) \
            + struct.pack("<I", 0x5000) + _enc_uint(0x30) \
            + struct.pack("<I", 0x1400) + _enc_uint(0x40)
    else:
        catch = _enc_uint(1) + bytes([0x14]) + _enc_uint(0x30) \
            + struct.pack("<I", 0x1400) + _enc_uint(0x40)
    img.write(0x4200, catch)
    img.write(0x4250, _enc_uint(1) + _enc_uint(0) + _enc_uint(1)
              + _enc_uint(0) + struct.pack("<I", 0x4200))
    img.write(0x4280, _enc_uint(2) + _enc_uint(0) + _enc_uint(0)
              + _enc_uint(0x10) + _enc_uint(2))
    header = 0x18 | (0x20 if ehs else 0)
    unwind = bytes([1 | (3 << 3), 4, 1, 0, 4, 0x82, 0, 0]) \
        + struct.pack("<I", 0x2000) \
        + bytes([header]) + struct.pack("<III", 0x4100, 0x4250, 0x4280)
    img.write(0x4080, unwind)
    img.pdata.append((0x1000, 0x1100, 0x4080))
    code = bytearray()
    code += b"\x48\x83\xEC\x48"
    code += b"\xC7\x44\x24\x20\x07\x00\x00\x00"
    code += b"\x90" * (0x10 - len(code))
    if typed:
        code += b"\x48\xB9" + struct.pack("<Q", _SEH_BASE + 0x5400)
        code += b"\x48\xBA" + struct.pack("<Q", _SEH_BASE + 0x5300)
        code += img.call_host(img.tramp("_CxxThrowException"))
    else:
        code += b"\xB9\x09\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9"
        code += img.call_host(img.tramp("RaiseException"))
    code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
    code += b"\x90" * (0x40 - len(code))
    code += b"\xB8\x37\x00\x00\x00\x48\x83\xC4\x48\xC3"
    img.write(0x1000, bytes(code))
    return img


def _seh_vec_handler(img, rva, note, resume_rva=None):
    code = bytearray()
    code += b"\x48\x8D\x05\x00\x00\x00\x00"
    code += b"\x44\x8B\x40\x18"
    code += b"\x42\xC7\x44\x80\x20" + struct.pack("<i", note)
    code += b"\xFF\x40\x18"
    if resume_rva is not None:
        code += b"\x48\x8B\x41\x08"
        lea_at = len(code)
        code += b"\x48\x8D\x15\x00\x00\x00\x00"
        code += b"\x48\x89\x90\xF8\x00\x00\x00"
        code += b"\xB8\xFF\xFF\xFF\xFF\xC3"
        code[lea_at + 3:lea_at + 7] = struct.pack(
            "<i", (_SEH_BASE + resume_rva)
            - (_SEH_BASE + rva + lea_at + 7))
    else:
        code += b"\x31\xC0\xC3"
    code[3:7] = struct.pack(
        "<i", (_SEH_BASE + img.scratch) - (_SEH_BASE + rva + 7))
    img.write(rva, bytes(code))
    return _SEH_BASE + rva


def _seh_raise_code(img, code_val, resume_rva):
    code = bytearray()
    code += b"\xB9" + struct.pack("<I", code_val) \
        + b"\x31\xD2\x45\x31\xC0\x45\x31\xC9"
    code += img.call_host(img.tramp("RaiseException"))
    code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
    code += b"\x90" * ((resume_rva - 0x1000) - len(code))
    code += b"\xB8\x4D\x00\x00\x00\xC3"
    return bytes(code)


def _seh_build_vec_order():
    img = _SehImage()
    resume = 0x1100
    h1 = _seh_vec_handler(img, 0x1500, 1)
    h2 = _seh_vec_handler(img, 0x1600, 2)
    h3 = _seh_vec_handler(img, 0x1700, 3, resume)
    code = bytearray()
    for first, handler in ((0, h1), (1, h2), (0, h3)):
        code += b"\xB9" + struct.pack("<I", first)
        code += b"\x48\xBA" + struct.pack("<Q", handler)
        code += img.call_host(img.tramp("AddVectoredExceptionHandler"))
    code += b"\xB9\x01\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9"
    code += img.call_host(img.tramp("RaiseException"))
    code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
    code += b"\x90" * (resume - 0x1000 - len(code))
    code += b"\xB8\x4D\x00\x00\x00\xC3"
    img.write(0x1000, bytes(code))
    return img


def _seh_build_vec_continue():
    img = _SehImage()
    cont = _seh_vec_handler(img, 0x1500, 5, 0x1040)
    img.ops.append(("vec", 0, cont, 1))
    img.write(0x1000, _seh_raise_code(img, 0xE0000003, 0x1040))
    return img


def _seh_build_filter():
    img = _SehImage()
    filt = _seh_vec_handler(img, 0x1500, 6, 0x1040)
    img.ops.append(("filter", filt))
    img.write(0x1000, _seh_raise_code(img, 0xE0000003, 0x1040))
    return img


def _seh_build_vec_remove():
    img = _SehImage()
    handler = _seh_vec_handler(img, 0x1500, 9, 0x1040)
    img.ops.append(("vec", 0, handler, 0))
    img.ops.append(("vecremove", 0x1000, 0))  # first handle issued
    code = b"\xB9\x02\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9" \
        + img.call_host(img.tramp("RaiseException")) + b"\xC3"
    img.write(0x1000, code)
    return img


def _seh_build_rtl():
    """RtlLookupFunctionEntry / RtlCaptureContext /
    RtlVirtualUnwind / RtlUnwindEx from guest code, results in
    scratch cells (establisher, handler data, context rip/rsp)."""
    img = _SehImage()
    img.thunk(0x2000, "__C_specific_handler")
    img.write(0x1200, bytes([0x48, 0x8D, 0x0D, 0, 0, 0, 0, 0xFF, 0x40,
                             0x40, 0xC3]))
    img.write(0x1200 + 3, struct.pack(
        "<i", (_SEH_BASE + img.scratch) - (_SEH_BASE + 0x1200 + 7)))
    unwind = bytes([1 | (3 << 3), 4, 1, 0, 4, 0x82, 0, 0]) \
        + struct.pack("<I", 0x2000) \
        + struct.pack("<IIIII", 1, 0x1000, 0x1100, 0x1200, 0)
    img.write(0x4080, unwind)
    img.pdata.append((0x1000, 0x1100, 0x4080))
    s = _SEH_BASE + img.scratch
    asm = f"""
    sub rsp, 0x48
    mov rcx, {_SEH_BASE + 0x1000}
    mov rdx, {s}
    mov rax, {img.tramp("RtlLookupFunctionEntry")}
    call rax
    mov rcx, rax
    mov rax, {s}
    mov edx, [rcx]
    mov [rax+8], edx
    mov edx, [rcx+4]
    mov [rax+16], edx
    mov edx, [rcx+8]
    mov [rax+24], edx
    mov rcx, {s + 0x100}
    mov rax, {img.tramp("RtlCaptureContext")}
    call rax
    mov rax, {s}
    mov rdx, [rax+0x1F8]
    mov rcx, {_SEH_BASE}
    sub rdx, rcx
    mov [rax+32], rdx
    mov rdx, [rax+0x198]
    mov [rax+40], rdx
    xor ecx, ecx
    mov rdx, {_SEH_BASE}
    mov r8, {_SEH_BASE + 0x1010}
    xor r9d, r9d
    mov rax, {s + 0x100}
    mov [rsp+32], rax
    mov rax, {s + 48}
    mov [rsp+40], rax
    mov rax, {s + 56}
    mov [rsp+48], rax
    mov qword ptr [rsp+56], 0
    mov rax, {img.tramp("RtlVirtualUnwind")}
    call rax
    mov rcx, {s}
    mov [rcx+72], rax
    mov rdx, [rcx+0x1F8]
    mov [rcx+80], rdx
    mov rdx, [rcx+0x198]
    mov [rcx+88], rdx
    mov rcx, [rcx+56]
    lea rdx, [rip+resume]
    xor r8d, r8d
    mov r9d, 99
    mov qword ptr [rsp+32], 0
    mov qword ptr [rsp+40], 0
    mov rax, {img.tramp("RtlUnwindEx")}
    call rax
    mov eax, 111
    ret
    resume:
    add rsp, 0x48
    ret
    """
    img.write(0x1000, assemble(asm))
    return img


def _seh_build_access_violation(write=True):
    """__try { *(int*)0xDEAD0000 = 1 / read } __except (filter
    checks code == 0xC0000005 and params[0] == 1 (write)): the
    write fault is handled, the read fault is not."""
    img = _SehImage()
    img.thunk(0x2000, "__C_specific_handler")
    img.write(0x1300, bytes([
        0x48, 0x8B, 0x01,                    # mov rax, [rcx]
        0x81, 0x38, 0x05, 0x00, 0x00, 0xC0,  # cmp dword [rax], code
        0x75, 0x0E,                          # jne no
        0x48, 0x83, 0x78, 0x20, 0x01,        # cmp qword [rax+32], 1
        0x75, 0x06,                          # jne no
        0xB8, 0x01, 0x00, 0x00, 0x00, 0xC3,  # mov eax, 1; ret
        0x31, 0xC0, 0xC3]))                  # no: xor eax, eax; ret
    unwind = bytes([1 | (3 << 3), 4, 1, 0, 4, 0x82, 0, 0]) \
        + struct.pack("<I", 0x2000) \
        + struct.pack("<IIIII", 1, 0x1000, 0x1100, 0x1300, 0x1040)
    img.write(0x4080, unwind)
    img.pdata.append((0x1000, 0x1100, 0x4080))
    code = bytearray()
    code += b"\x48\x83\xEC\x48"
    code += b"\x48\xB8" + struct.pack("<Q", 0xDEAD0000)
    code += b"\xC7\x00\x01\x00\x00\x00" if write else b"\x8B\x00"
    code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
    code += b"\x90" * (0x40 - len(code))
    code += b"\xB8\x42\x00\x00\x00\x48\x83\xC4\x48\xC3"
    img.write(0x1000, bytes(code))
    return img


class TestSehSynthetic(unittest.TestCase):
    CASES = [
        ("fh4_typed", lambda: _seh_build_fh4(True, True), [0, 8, 16]),
        ("fh4_eha_ellipsis", lambda: _seh_build_fh4(False, False),
         [0, 8, 16]),
        ("fh4_ehs_reject", lambda: _seh_build_fh4(True, False),
         [0, 8, 16]),
        ("vectored_order", _seh_build_vec_order, [24, 32, 40, 48]),
        ("vectored_continue", _seh_build_vec_continue, [24, 32]),
        ("unhandled_filter", _seh_build_filter, [24, 32]),
        ("vectored_remove", _seh_build_vec_remove, [24]),
        ("access_violation_write",
         lambda: _seh_build_access_violation(True), []),
        ("access_violation_read",
         lambda: _seh_build_access_violation(False), []),
        ("rtl_unwind_family", _seh_build_rtl,
         [0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88]),
    ]

    @classmethod
    def setUpClass(cls):
        build_cli()

    def _run_python(self, img, cells):
        import seh
        from pe_runtime import PERuntime
        rt = PERuntime()
        rt.load_base = _SEH_BASE
        rt.cpu.map_region(_SEH_BASE, bytes(img.data), "rwx")
        for name in img.tramps:
            rt.register_host(name, rt._stubs[name])
        for begin, end, unwind in img.pdata:
            rt.dispatcher.functions.append(
                seh.RuntimeFunction(begin, end, unwind))
        for op in img.ops:
            if op[0] == "vec":
                rt.dispatcher.add_vectored_handler(
                    op[1], op[2], bool(op[3]))
            elif op[0] == "vecremove":
                rt.dispatcher.remove_vectored_handler(
                    op[1], bool(op[2]))
            elif op[0] == "filter":
                rt._unhandled_filter = op[1]
        try:
            result = {"result": rt.call_guest(_SEH_BASE + 0x1000, [])
                      & 0xFFFFFFFF}
        except seh.UnhandledGuestException as e:
            result = {"unhandled": "%08x" % e.code}
        return {
            "results": [result],
            "cells": [struct.unpack(
                "<q", rt.mem.read(_SEH_BASE + img.scratch + off, 8))[0]
                for off in cells],
            "missing_handlers": len(rt.missing_handlers),
            "dispatch_log": [
                {"code": "%08x" % code, "kind": kind}
                for code, _addr, kind, *_rest
                in rt.dispatcher.dispatch_log],
        }

    def _run_native(self, img, cells):
        lines = [f"IMAGE {_SEH_BASE:x} {bytes(img.data).hex()}"]
        lines += [f"TRAMP {name}" for name in img.tramps]
        lines += [f"PDATA {b:x} {e:x} {u:x}" for b, e, u in img.pdata]
        for op in img.ops:
            if op[0] == "vec":
                lines.append(f"VEC {op[1]} {op[2]:x} {op[3]}")
            elif op[0] == "vecremove":
                lines.append(f"VECREMOVE {op[1]:x} {op[2]}")
            elif op[0] == "filter":
                lines.append(f"FILTER {op[1]:x}")
        lines.append(f"CALL {_SEH_BASE + 0x1000:x}")
        lines += [f"CELL {_SEH_BASE + img.scratch + off:x}"
                  for off in cells]
        out = subprocess.run([CLI, "image"],
                             input="\n".join(lines).encode(),
                             capture_output=True, check=True)
        return json.loads(out.stdout)

    def test_synthetic_seh_native_vs_python(self):
        for name, build, cells in self.CASES:
            with self.subTest(case=name):
                img = build()
                self.assertEqual(self._run_native(img, cells),
                                 self._run_python(img, cells), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
