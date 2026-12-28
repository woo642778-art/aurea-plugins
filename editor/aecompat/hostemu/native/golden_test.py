"""Golden tests: native C++ interpreter vs Python x86_min reference.

Each case is an assembly snippet (assembled with clang, Intel syntax)
plus initial regs/ymm/zmm/k/memory/flags.  The same bytes run in the
Python X86Min and in the compiled hostemu_cli; final
regs/flags/ymm/zmm/k/memory dumps must match exactly (bit-for-bit,
including float lanes).

Also: PE end-to-end (sample.aex via build_sample_pe) in C++ vs Python
NativeAEHost, with timing comparison at 128x128.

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
    # unsupported in both.  (The old U-bit/FP16 case is gone:
    # Python implements AVX512-FP16 now, C++ does not yet -- see
    # README-native residuals; that gap is not a golden case.)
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
