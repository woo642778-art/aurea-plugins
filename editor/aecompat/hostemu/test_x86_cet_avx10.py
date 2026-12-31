"""CET shadow stack / IBT core + AVX10.2 VMINMAX (slice C).

CET enforcement is opt-in via IA32_U_CET/IA32_S_CET (host-set
state or guest WRMSR); CPUID CET-SS/CET-IBT and AVX10 stay
unadvertised (no OS contract / converged-ISA subset).  VMINMAX
expectations are computed independently here from the IEEE
754-2019 minimum/maximum definitions and the imm8 layout
(op[1:0], sign[3:2], NaN-propagate vs number[4]); no AVX10.2
hardware exists yet to measure against.

Encodings are hand-built .byte sequences (clang here does not
assemble CET/AVX10.2 mnemonics without extra flags).

Run: python3 -m unittest test_x86_cet_avx10
"""
import math
import os
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, Trap, UnsupportedOpcode

DATA = 0x40000
SHADOW = DATA + 0x1000          # shadow stack top (grows down)
TOKEN = DATA + 0x2000           # supervisor token address

ENDBR64 = ".byte 0xf3,0x0f,0x1e,0xfa"
RDSSPQ_RAX = ".byte 0xf3,0x48,0x0f,0x1e,0xc8"
RDSSPQ_RBX = ".byte 0xf3,0x48,0x0f,0x1e,0xcb"
INCSSPQ_RAX = ".byte 0xf3,0x48,0x0f,0xae,0xe8"
WRUSSQ = ".byte 0x66,0x48,0x0f,0x38,0xf5,0x08"   # wrussq [rax], rcx
WRSSQ = ".byte 0x66,0x48,0x0f,0x38,0xf6,0x08"    # wrssq [rax], rcx
RSTORSSP = ".byte 0xf3,0x0f,0x01,0x28"           # rstorssp [rax]
SAVEPREVSSP = ".byte 0xf3,0x0f,0x01,0xea"
SETSSBSY = ".byte 0xf3,0x0f,0x01,0xe8"
CLRSSBSY = ".byte 0xf3,0x0f,0xae,0x30"           # clrssbsy [rax]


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
    if cpu.cet_u & 1:
        # the harness sentinel return is not on the shadow
        # stack: disable SH_STK_EN (preserving rax/rcx/rdx)
        # before the final ret, as an OS exit path would
        asm += ("\n push rax\n push rcx\n push rdx\n"
                "mov ecx, 0x6a0\n xor eax, eax\n xor edx, edx\n"
                "wrmsr\n pop rdx\n pop rcx\n pop rax")
    cpu.load(assemble(asm + "\n ret"))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def evex_minmax(dest, src1, src2, imm, pp=1, w=0, ll=0, op=0x52,
                mask=0, zeroing=False, broadcast=False, mem=False):
    """EVEX 0F3A 52/53 encoding as an asm .byte line.  src2 is a
    register index, or a base GPR index when mem=True ([reg])."""
    p0 = 0xF0 | 3                       # R/X/B/R' inverted=1, mm=3
    p1 = (w << 7) | ((~src1 & 0xF) << 3) | (1 << 2) | pp
    p2 = (int(zeroing) << 7) | (ll << 5) | (int(broadcast) << 4) \
        | (1 << 3) | mask
    modrm = ((0 if mem else 3) << 6) | (dest << 3) | src2
    bs = [0x62, p0, p1, p2, op, modrm, imm]
    return ".byte " + ",".join(hex(b) for b in bs)


def f32(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


class TestCetDisabled(unittest.TestCase):
    def test_rdssp_unchanged_incssp_nop(self):
        cpu = run(f"mov rax, 0x1234\n {RDSSPQ_RAX}\n"
                  f"mov rax, 5\n {INCSSPQ_RAX}\n {RDSSPQ_RBX}")
        self.assertEqual(cpu.reg["rbx"], 0)     # ssp never moved
        self.assertEqual(cpu.ssp, 0)

    def test_rstorssp_nop_and_plain_call_ret(self):
        def setup(c):
            c.write(DATA, struct.pack("<Q", 0xDEAD))
            c.reg["rax"] = DATA
        cpu = run(f"{RSTORSSP}\n call 1f\n jmp 2f\n"
                  f"1: mov rbx, 7\n ret\n2: nop", setup)
        self.assertEqual(cpu.reg["rbx"], 7)
        self.assertEqual(cpu.ssp, 0)

    def test_indirect_jmp_no_endbr_ok(self):
        cpu = run("lea rax, [rip+2]\n jmp rax\n mov rbx, 9")
        self.assertEqual(cpu.reg["rbx"], 9)

    def test_cpuid_still_unadvertised(self):
        def cpuid(leaf, sub=0):
            cpu = run("cpuid", lambda c: (
                c.reg.__setitem__("rax", leaf),
                c.reg.__setitem__("rcx", sub)))
            return cpu.reg["rcx"], cpu.reg["rdx"], cpu.reg["rbx"]
        ecx, edx, _ = cpuid(7, 0)
        self.assertFalse(ecx >> 7 & 1)          # CET-SS off
        self.assertFalse(edx >> 20 & 1)         # CET-IBT off
        _, edx1, _ = cpuid(7, 1)
        self.assertFalse(edx1 >> 19 & 1)        # AVX10 off
        _, _, ebx24 = cpuid(0x24, 0)
        self.assertEqual(ebx24, 0)              # AVX10 version 0


class TestCetShadowStack(unittest.TestCase):
    def enabled(self, cet_u=1, ssp=SHADOW):
        cpu = X86Min()
        cpu.cet_u = cet_u
        cpu.ssp = ssp
        return cpu

    def test_call_ret_pushes_and_checks(self):
        cpu = self.enabled()
        run("call 1f\n jmp 2f\n1: mov rbx, 42\n ret\n2: nop",
            cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 42)
        self.assertEqual(cpu.ssp, SHADOW)       # popped by ret
        # return address was written to the shadow stack
        shadow_val = struct.unpack(
            "<Q", cpu.read(SHADOW - 8, 8))[0]
        self.assertTrue(0x10000 <= shadow_val < 0x10100)

    def test_ret_mismatch_traps_cp(self):
        cpu = self.enabled()
        cpu.write(SHADOW - 8, struct.pack("<Q", 0x1234))
        with self.assertRaises(Trap) as cm:
            # call pushes at SHADOW-8; callee corrupts it, ret
            run(f"call 1f\n jmp 2f\n1: mov rax, {SHADOW - 8}\n"
                "mov qword ptr [rax], 0x9999\n ret\n2: nop",
                cpu=cpu)
        self.assertEqual(cm.exception.kind, "cp")

    def test_rdssp_incssp_enabled(self):
        cpu = self.enabled()
        run(f"{RDSSPQ_RAX}\n mov rbx, rax\n mov rax, 2\n"
            f"{INCSSPQ_RAX}\n {RDSSPQ_RAX}", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], SHADOW)
        self.assertEqual(cpu.reg["rax"], SHADOW + 16)
        self.assertEqual(cpu.ssp, SHADOW + 16)

    def test_wrmsr_enable_and_readback(self):
        cpu = X86Min()
        cpu.ssp = SHADOW
        run("mov ecx, 0x6a0\n mov eax, 1\n xor edx, edx\n wrmsr\n"
            "call 1f\n jmp 2f\n1: mov rbx, 3\n ret\n"
            "2: mov ecx, 0x6a0\n rdmsr\n"
            "mov ecx, 0x6a4\n mov eax, 0x777\n xor edx, edx\n"
            "wrmsr\n rdmsr\n mov rbx, rax\n mov ecx, 0x6a0\n"
            "xor eax, eax\n xor edx, edx\n wrmsr\n mov rax, rbx\n"
            "mov rbx, 3", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 3)
        self.assertEqual(cpu.cet_u, 0)  # disabled for harness ret
        self.assertEqual(cpu.reg["rax"], 0x777)  # PL0_SSP readback
        self.assertEqual(cpu.pl_ssp[0], 0x777)

    def test_wruss_wrss_gates(self):
        def setup(c):
            c.reg["rax"] = DATA
            c.reg["rcx"] = 0x1122334455667788
        cpu = self.enabled(cet_u=1)             # no WR_SHSTK_EN
        with self.assertRaises(Trap) as cm:
            run(WRUSSQ, setup, cpu=cpu)
        self.assertEqual(cm.exception.kind, "gp")
        cpu = self.enabled(cet_u=3)             # SH_STK|WR_SHSTK
        run(WRUSSQ, setup, cpu=cpu)
        self.assertEqual(struct.unpack(
            "<Q", cpu.read(DATA, 8))[0], 0x1122334455667788)
        cpu = self.enabled(cet_u=1)
        cpu.cet_s = 2                           # S_CET WR_SHSTK_EN
        run(WRSSQ, setup, cpu=cpu)
        self.assertEqual(struct.unpack(
            "<Q", cpu.read(DATA, 8))[0], 0x1122334455667788)

    def test_rstorssp_saveprevssp_roundtrip(self):
        old, new = SHADOW, DATA + 0x3000
        cpu = self.enabled(ssp=old)
        cpu.write(new - 8, struct.pack("<Q", new | 1))
        run(f"mov rax, {new - 8}\n {RSTORSSP}\n {RDSSPQ_RBX}\n"
            f"{SAVEPREVSSP}\n {RDSSPQ_RAX}", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], new - 8)
        self.assertEqual(cpu.reg["rax"], new)
        self.assertEqual(cpu.ssp, new)
        # previous-SSP token left at new-8, restore token at old-8
        self.assertEqual(struct.unpack(
            "<Q", cpu.read(new - 8, 8))[0], old | 3)
        self.assertEqual(struct.unpack(
            "<Q", cpu.read(old - 8, 8))[0], old | 1)
        self.assertFalse(cpu.cf)

    def test_rstorssp_bad_token_traps(self):
        cpu = self.enabled()
        cpu.write(DATA, struct.pack("<Q", 0x1235))
        with self.assertRaises(Trap) as cm:
            run(f"mov rax, {DATA}\n {RSTORSSP}",
                cpu=cpu)
        self.assertEqual(cm.exception.kind, "cp")

    def test_setssbsy_clrssbsy(self):
        cpu = X86Min()
        cpu.cet_s = 1
        cpu.pl_ssp[0] = TOKEN
        cpu.write(TOKEN, struct.pack("<Q", TOKEN))
        run(f"{SETSSBSY}\n mov rax, {TOKEN}\n {CLRSSBSY}\n"
            "setc bl\n movzx ebx, bl", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 0)     # CF=0 success
        self.assertEqual(cpu.ssp, 0)
        self.assertEqual(struct.unpack(
            "<Q", cpu.read(TOKEN, 8))[0], TOKEN)
        # mismatch: CF=1, token unchanged
        cpu = X86Min()
        cpu.cet_s = 1
        cpu.write(TOKEN, struct.pack("<Q", TOKEN))   # not busy
        run(f"mov rax, {TOKEN}\n {CLRSSBSY}\n"
            "setc bl\n movzx ebx, bl", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 1)


class TestCetIbt(unittest.TestCase):
    def test_indirect_call_endbr_ok(self):
        cpu = X86Min()
        cpu.cet_u = 4                           # ENDBR_EN only
        run(f"lea rax, [rip+4]\n call rax\n jmp 2f\n"
            f"{ENDBR64}\n mov rbx, 11\n ret\n2: nop", cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 11)

    def test_indirect_call_no_endbr_traps(self):
        cpu = X86Min()
        cpu.cet_u = 4
        with self.assertRaises(Trap) as cm:
            run("lea rax, [rip+4]\n call rax\n jmp 2f\n"
                "mov rbx, 11\n ret\n2: nop", cpu=cpu)
        self.assertEqual(cm.exception.kind, "cp")

    def test_direct_call_no_endbr_ok(self):
        cpu = X86Min()
        cpu.cet_u = 4
        run("call 1f\n jmp 2f\n1: mov rbx, 12\n ret\n2: nop",
            cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 12)


# ---- VMINMAX ---------------------------------------------------------
# imm8: op[1:0] min/max/minMag/maxMag, sign[3:2] src1/keep/0/1,
# bit4 NaN-propagating(0) vs number(1)
LANES = [(2.0, -3.0), (-0.0, 0.0), (float("nan"), 1.0),
         (1.0, float("nan"))]


def ref_minmax(a, b, imm):
    """Independent IEEE 754-2019 reference for finite/NaN lanes
    (sign control applied to the chosen value)."""
    op, sign_ctl, number = imm & 3, (imm >> 2) & 3, imm & 0x10
    if math.isnan(a) or math.isnan(b):
        if not number:
            return float("nan")
        if math.isnan(a) and math.isnan(b):
            return float("nan")
        chosen = b if math.isnan(a) else a
    elif op == 0:
        chosen = a if (a < b or (a == b and
                                 math.copysign(1, a) < 0)) else b
        if a == b and a != 0:
            chosen = a
    elif op == 1:
        chosen = a if (a > b or (a == b and
                                 math.copysign(1, a) > 0)) else b
        if a == b and a != 0:
            chosen = a
    elif op == 2:
        if abs(a) != abs(b):
            chosen = a if abs(a) < abs(b) else b
        else:
            chosen = a if math.copysign(1, a) < 0 else b
            if math.copysign(1, a) == math.copysign(1, b):
                chosen = a
    else:
        if abs(a) != abs(b):
            chosen = a if abs(a) > abs(b) else b
        else:
            chosen = a if math.copysign(1, a) > 0 else b
            if math.copysign(1, a) == math.copysign(1, b):
                chosen = a
    if sign_ctl == 0:
        sign_src = chosen if math.isnan(a) else a
        return math.copysign(abs(chosen), sign_src)
    if sign_ctl == 1:
        return chosen
    return math.copysign(abs(chosen), 1 if sign_ctl == 2 else -1)


class TestVminmax(unittest.TestCase):
    def run_ps(self, imm, lanes=LANES, ll=0, **kw):
        n = 4 << ll
        lanes = (lanes * ((n // len(lanes)) + 1))[:n]

        kvals = kw.pop("k", {})

        def setup(c):
            c.zmm[1] = int.from_bytes(
                struct.pack(f"<{n}f", *[a for a, _ in lanes]),
                "little")
            c.zmm[2] = int.from_bytes(
                struct.pack(f"<{n}f", *[b for _, b in lanes]),
                "little")
            for i, v in kvals.items():
                c.k[i] = v
        cpu = run(evex_minmax(0, 1, 2, imm, ll=ll, **kw), setup)
        out = struct.unpack(f"<{n}f",
                            cpu.zmm[0].to_bytes(64, "little")[:4 * n])
        return cpu, out, lanes

    def check_imm(self, imm):
        _, out, lanes = self.run_ps(imm)
        for (a, b), got in zip(lanes, out):
            want = ref_minmax(a, b, imm)
            if math.isnan(want):
                self.assertTrue(math.isnan(got), (imm, a, b, got))
            else:
                self.assertEqual(f32bits(got), f32bits(want),
                                 (imm, a, b))

    def test_ps_all_ops(self):
        for imm in (0x04, 0x05, 0x06, 0x07,      # min/max/mag
                    0x14, 0x15, 0x16, 0x17,      # number variants
                    0x00, 0x08, 0x0C, 0x10):     # sign control
            self.check_imm(imm)

    def test_ps_512_and_magnitude_tie(self):
        lanes = [(-5.0, 5.0), (5.0, -5.0), (float("inf"),
                 float("-inf")), (-1.5, -2.5)]
        _, out, _ = self.run_ps(0x06, lanes, ll=2)   # minMagnitude
        self.assertEqual(out[:4], (-5.0, -5.0, float("-inf"), -1.5))
        _, out, _ = self.run_ps(0x07, lanes, ll=2)   # maxMagnitude
        self.assertEqual(out[:4], (5.0, 5.0, float("inf"), -2.5))

    def test_snan_quieted(self):
        def setup(c):
            c.zmm[1] = 0x7F800001               # SNaN lane 0
            c.zmm[2] = f32bits(1.0)
        cpu = run(evex_minmax(0, 1, 2, 0x14), setup)
        self.assertEqual(cpu.zmm[0] & 0xFFFFFFFF, 0x7FC00001)

    def test_mask_zeroing_broadcast(self):
        # k1 = 0101, zeroing: lanes 1,3 zeroed
        cpu, out, _ = self.run_ps(0x04, mask=1, zeroing=True,
                                  k={1: 0b0101})
        self.assertEqual(out[1], 0.0)
        self.assertEqual(out[3], 0.0)
        self.assertEqual(out[0], -3.0)
        # broadcast m32
        def setup(c):
            c.zmm[1] = int.from_bytes(
                struct.pack("<4f", 1.0, 5.0, -2.0, 9.0), "little")
            c.write(DATA, struct.pack("<f", 3.0))
            c.reg["rax"] = DATA
        cpu = run(evex_minmax(0, 1, 0, 0x05, broadcast=True,
                              mem=True), setup)
        out = struct.unpack("<4f",
                            cpu.zmm[0].to_bytes(64, "little")[:16])
        self.assertEqual(out, (3.0, 5.0, 3.0, 9.0))

    def test_pd_and_scalar_ss_sd(self):
        def setup(c):
            c.zmm[1] = int.from_bytes(
                struct.pack("<2d", 2.0, -0.0), "little")
            c.zmm[2] = int.from_bytes(
                struct.pack("<2d", -3.0, 0.0), "little")
        cpu = run(evex_minmax(0, 1, 2, 0x04, w=1), setup)
        out = struct.unpack("<2d",
                            cpu.zmm[0].to_bytes(64, "little")[:16])
        self.assertEqual(out[0], -3.0)
        self.assertEqual(math.copysign(1, out[1]), -1)   # -0 min
        # scalar ss from memory, upper bits from src1
        def setup2(c):
            c.zmm[1] = (0xDEADBEEF << 32) | f32bits(7.0)
            c.write(DATA, struct.pack("<f", 2.0))
            c.reg["rax"] = DATA
        cpu = run(evex_minmax(0, 1, 0, 0x04, op=0x53, mem=True),
                  setup2)
        self.assertEqual(cpu.zmm[0] & 0xFFFFFFFF, f32bits(2.0))
        self.assertEqual((cpu.zmm[0] >> 32) & 0xFFFFFFFF,
                         0xDEADBEEF)
        # scalar sd register form, maximumNumber with NaN src1
        def setup3(c):
            c.zmm[1] = struct.unpack(
                "<Q", struct.pack("<d", float("nan")))[0]
            c.zmm[2] = struct.unpack(
                "<Q", struct.pack("<d", 4.0))[0]
        cpu = run(evex_minmax(0, 1, 2, 0x15, w=1, op=0x53),
                  setup3)
        self.assertEqual(struct.unpack(
            "<d", struct.pack("<Q", cpu.zmm[0] & (1 << 64) - 1))[0],
            4.0)

    def test_ph_sh(self):
        def setup(c):
            c.zmm[1] = int.from_bytes(struct.pack(
                "<8H", 0x4000, 0x8000, 0x7E00, 0x3C00,
                0, 0, 0, 0), "little")          # 2, -0, NaN, 1
            c.zmm[2] = int.from_bytes(struct.pack(
                "<8H", 0xC200, 0x0000, 0x3C00, 0x7E00,
                0, 0, 0, 0), "little")          # -3, +0, 1, NaN
        cpu = run(evex_minmax(0, 1, 2, 0x14, pp=0), setup)
        out = struct.unpack(
            "<8H", cpu.zmm[0].to_bytes(64, "little")[:16])
        # minimumNumber: -3, -0, 1 (NaN loses), 1 (NaN loses)
        self.assertEqual(out[:4], (0xC200, 0x8000, 0x3C00, 0x3C00))
        cpu = run(evex_minmax(0, 1, 2, 0x04, pp=0, op=0x53),
                  setup)
        self.assertEqual(cpu.zmm[0] & 0xFFFF, 0xC200)

    def test_reserved_imm_unsupported(self):
        with self.assertRaises(UnsupportedOpcode):
            run(evex_minmax(0, 1, 2, 0x24))

    def test_sae_form(self):
        # {sae}: b=1 with register src2, LL=0, 512-bit packed
        def setup(c):
            c.zmm[1] = int.from_bytes(
                struct.pack("<16f", *([5.0] * 16)), "little")
            c.zmm[2] = int.from_bytes(
                struct.pack("<16f", *([6.0] * 16)), "little")
        cpu = run(evex_minmax(0, 1, 2, 0x04, broadcast=True),
                  setup)
        out = struct.unpack("<16f",
                            cpu.zmm[0].to_bytes(64, "little"))
        self.assertEqual(out, tuple([5.0] * 16))


if __name__ == "__main__":
    unittest.main()
