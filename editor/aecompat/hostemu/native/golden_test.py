"""Golden tests: native C++ interpreter vs Python x86_min reference.

Each case is an assembly snippet (assembled with clang, Intel syntax)
plus initial regs/ymm/memory/flags.  The same bytes run in the Python
X86Min and in the compiled hostemu_cli; final regs/flags/ymm/memory
dumps must match exactly (bit-for-bit, including float lanes).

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


# (name, asm, init) init keys: regs{idx:val}, ymm{idx:32bytes},
# mem{addr:bytes}, flags "cf pf af zf sf of df"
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
                for key in ("regs", "rip", "flags", "ymm", "st", "dumps"):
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
