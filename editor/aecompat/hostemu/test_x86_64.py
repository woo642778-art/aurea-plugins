"""Tests for the expanded x86-64 interpreter.  All machine code below is
hand-encoded (encodings cross-checked against GNU as/objdump during
development).  Run: python3 -m unittest test_x86_64 -v"""
import math
import os
import struct
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, UnsupportedOpcode, Trap, SUPPORTED

M64 = 0xFFFFFFFFFFFFFFFF


def run(code, setup=None, cpu=None):
    cpu = cpu or X86Min()
    cpu.load(bytes(code))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def f32s(*vals):
    return struct.pack(f"<{len(vals)}f", *vals)


def f64s(*vals):
    return struct.pack(f"<{len(vals)}d", *vals)


def xmm_f32(cpu, i):
    return struct.unpack("<4f", cpu.xmm[i].to_bytes(16, "little"))


def xmm_f64(cpu, i):
    return struct.unpack("<2d", cpu.xmm[i].to_bytes(16, "little"))


def set_xmm_f32(cpu, i, vals):
    cpu.xmm[i] = int.from_bytes(f32s(*vals), "little")


class TestSparseMemory(unittest.TestCase):
    def test_high_va_image_and_stack(self):
        cpu = X86Min(mem_size=0x10000, load_addr=0x180000000)
        stack = 0x7F0000000000
        cpu.map_region(stack, 0x10000, "rw")
        cpu.reg["rsp"] = stack + 0x8000
        # mov rax, 42 ; push rax ; pop rbx ; ret
        run([0x48, 0xC7, 0xC0, 42, 0, 0, 0,
             0x50, 0x5B, 0xC3], cpu=cpu)
        self.assertEqual(cpu.reg["rbx"], 42)

    def test_unmapped_and_perms(self):
        cpu = X86Min()
        with self.assertRaises(MemoryError):
            cpu.read(0x7F0000000000, 8)
        with self.assertRaises(MemoryError):
            cpu.write(0x7F0000000000, b"12345678")
        cpu.map_region(0x180001000, b"\x90\xc3", "rx")
        self.assertEqual(cpu.read(0x180001000, 2), b"\x90\xc3")
        with self.assertRaises(MemoryError):
            cpu.write(0x180001000, b"\x90")
        self.assertTrue(cpu.is_mapped(0x180001000))
        self.assertFalse(cpu.is_mapped(0x180002000))

    def test_load_maps_arbitrary_va(self):
        cpu = X86Min()
        cpu.load(bytes([0xB8, 7, 0, 0, 0, 0xC3]), addr=0x180000000)
        cpu.run()
        self.assertEqual(cpu.reg["rax"], 7)


class TestAddressing(unittest.TestCase):
    def test_sib_array_sum(self):
        # xor rax,rax; xor rcx,rcx; loop: add rax,[rbx+rcx*8]; inc rcx;
        # cmp rcx,4; jne loop; ret
        code = [0x48, 0x31, 0xC0, 0x48, 0x31, 0xC9,
                0x48, 0x03, 0x04, 0xCB,
                0x48, 0xFF, 0xC1,
                0x48, 0x83, 0xF9, 0x04,
                0x75, 0xF3, 0xC3]
        def setup(cpu):
            cpu.reg["rbx"] = cpu.load_addr + 0x8000
            cpu.write(cpu.reg["rbx"], struct.pack("<4Q", 10, 20, 30, 40))
        cpu = run(code, setup)
        self.assertEqual(cpu.reg["rax"], 100)

    def test_rip_relative(self):
        # mov rax,[rip+1]; ret; dq 0x1122334455667788
        code = [0x48, 0x8B, 0x05, 0x01, 0, 0, 0, 0xC3] + \
            list(struct.pack("<Q", 0x1122334455667788))
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"], 0x1122334455667788)

    def test_lea_sib_disp8(self):
        # lea rax,[rbx+rcx*4+16]; ret
        def setup(cpu):
            cpu.reg["rbx"] = 0x1000
            cpu.reg["rcx"] = 3
        cpu = run([0x48, 0x8D, 0x44, 0x8B, 0x10, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"], 0x1000 + 12 + 16)

    def test_frame_disp8(self):
        # push rbp; mov rbp,rsp; sub rsp,16; mov qword [rbp-8],1234;
        # mov rax,[rbp-8]; leave; ret
        code = [0x55, 0x48, 0x89, 0xE5, 0x48, 0x83, 0xEC, 0x10,
                0x48, 0xC7, 0x45, 0xF8, 0xD2, 0x04, 0, 0,
                0x48, 0x8B, 0x45, 0xF8, 0xC9, 0xC3]
        self.assertEqual(run(code).reg["rax"], 1234)

    def test_fs_gs_segment(self):
        cpu = X86Min()
        tls = 0x700000000000
        cpu.map_region(tls, 0x1000, "rw")
        cpu.fs_base = tls
        cpu.gs_base = tls + 0x100
        cpu.write(tls + 0x30, struct.pack("<Q", 0xABCD))
        cpu.write(tls + 0x100 + 16, struct.pack("<Q", 0x1234))
        # mov rax, fs:[0x30]; mov rbx, gs:[rcx] (rcx=16); ret
        code = [0x64, 0x48, 0x8B, 0x04, 0x25, 0x30, 0, 0, 0,
                0x65, 0x48, 0x8B, 0x19, 0xC3]
        run(code, lambda c: c.reg.__setitem__("rcx", 16), cpu=cpu)
        self.assertEqual(cpu.reg["rax"], 0xABCD)
        self.assertEqual(cpu.reg["rbx"], 0x1234)

    def test_operand_sizes_and_high_byte(self):
        # mov rax,-1; mov al,0; ret  -> ...FF00
        cpu = run([0x48, 0xC7, 0xC0, 0xFF, 0xFF, 0xFF, 0xFF,
                   0xB0, 0x00, 0xC3])
        self.assertEqual(cpu.reg["rax"], 0xFFFFFFFFFFFFFF00)
        # mov rax,-1; mov ah,0; ret -> ...00FF
        cpu = run([0x48, 0xC7, 0xC0, 0xFF, 0xFF, 0xFF, 0xFF,
                   0xB4, 0x00, 0xC3])
        self.assertEqual(cpu.reg["rax"], 0xFFFFFFFFFFFF00FF)
        # mov rax,-1; mov ax,0x1234; ret
        cpu = run([0x48, 0xC7, 0xC0, 0xFF, 0xFF, 0xFF, 0xFF,
                   0x66, 0xB8, 0x34, 0x12, 0xC3])
        self.assertEqual(cpu.reg["rax"], 0xFFFFFFFFFFFF1234)
        # mov rax,-1; mov eax,5; ret -> zero-extended
        cpu = run([0x48, 0xC7, 0xC0, 0xFF, 0xFF, 0xFF, 0xFF,
                   0xB8, 5, 0, 0, 0, 0xC3])
        self.assertEqual(cpu.reg["rax"], 5)
        # mov spl, 0x42 (REX + B4): low byte of rsp, not ah
        cpu = X86Min()
        # mov rbx,rsp; mov spl,0x42; mov rax,rsp; mov rsp,rbx; ret
        cpu.load(bytes([0x48, 0x89, 0xE3, 0x40, 0xB4, 0x42,
                        0x48, 0x89, 0xE0, 0x48, 0x89, 0xDC, 0xC3]))
        rsp_before = cpu.reg["rsp"]
        cpu.run()
        self.assertEqual(cpu.reg["rax"] & 0xFF, 0x42)
        self.assertEqual(cpu.reg["rsp"] & ~0xFF, rsp_before & ~0xFF)

    def test_movzx_movsx_movsxd(self):
        def setup(cpu):
            cpu.reg["rbx"] = cpu.load_addr + 0x8000
            cpu.write(cpu.reg["rbx"], b"\xff\x80\x00\x80")
        # movzx eax, byte [rbx]; movsx rcx, word [rbx]; movsxd rdx, dword [rbx]
        code = [0x0F, 0xB6, 0x03, 0x48, 0x0F, 0xBF, 0x0B,
                0x48, 0x63, 0x13, 0xC3]
        cpu = run(code, setup)
        self.assertEqual(cpu.reg["rax"], 0xFF)
        self.assertEqual(cpu.reg["rcx"], (-0x7F01) & M64)  # word 0x80FF
        self.assertEqual(cpu.reg["rdx"], (-0x7FFF7F01) & M64)


class TestInteger(unittest.TestCase):
    def test_adc_sbb(self):
        # stc; mov rax,10; adc rax,5; stc; sbb rax,6; ret -> 16-1-6=9
        code = [0xF9, 0x48, 0xC7, 0xC0, 10, 0, 0, 0,
                0x48, 0x83, 0xD0, 0x05, 0xF9,
                0x48, 0x83, 0xD8, 0x06, 0xC3]
        self.assertEqual(run(code).reg["rax"], 9)

    def test_mul_imul_div_idiv(self):
        # mov rax,7; mov rcx,6; mul rcx; ret
        code = [0x48, 0xC7, 0xC0, 7, 0, 0, 0, 0x48, 0xC7, 0xC1, 6, 0, 0, 0,
                0x48, 0xF7, 0xE1, 0xC3]
        cpu = run(code)
        self.assertEqual((cpu.reg["rax"], cpu.reg["rdx"]), (42, 0))
        # imul rax, rcx, -3  (rcx=6) ; imul rax, rax (0F AF C0)
        code = [0x48, 0xC7, 0xC1, 6, 0, 0, 0, 0x48, 0x6B, 0xC1, 0xFD,
                0x48, 0x0F, 0xAF, 0xC0, 0xC3]
        self.assertEqual(run(code).reg["rax"], 324)
        # mov rax,100; xor rdx,rdx; mov rcx,7; div rcx
        code = [0x48, 0xC7, 0xC0, 100, 0, 0, 0, 0x48, 0x31, 0xD2,
                0x48, 0xC7, 0xC1, 7, 0, 0, 0, 0x48, 0xF7, 0xF1, 0xC3]
        cpu = run(code)
        self.assertEqual((cpu.reg["rax"], cpu.reg["rdx"]), (14, 2))
        # mov rax,-100; cqo; mov rcx,7; idiv rcx
        code = [0x48, 0xC7, 0xC0, 0x9C, 0xFF, 0xFF, 0xFF, 0x48, 0x99,
                0x48, 0xC7, 0xC1, 7, 0, 0, 0, 0x48, 0xF7, 0xF9, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"], (-14) & M64)
        self.assertEqual(cpu.reg["rdx"], (-2) & M64)
        # div by zero traps
        cpu = X86Min()
        cpu.load(bytes([0x48, 0x31, 0xC9, 0x48, 0xF7, 0xF1, 0xC3]))
        with self.assertRaises(Trap):
            cpu.run()

    def test_shifts_rotates(self):
        # mov rax,1; shl rax,10; shr rax,4; ret -> 64
        code = [0x48, 0xC7, 0xC0, 1, 0, 0, 0, 0x48, 0xC1, 0xE0, 10,
                0x48, 0xC1, 0xE8, 4, 0xC3]
        self.assertEqual(run(code).reg["rax"], 64)
        # mov rax,-16; sar rax,2; ret -> -4
        code = [0x48, 0xC7, 0xC0, 0xF0, 0xFF, 0xFF, 0xFF,
                0x48, 0xC1, 0xF8, 2, 0xC3]
        self.assertEqual(run(code).reg["rax"], (-4) & M64)
        # mov rax,0x8000...; rol rax,1; ror rax,2 -> 0x4000...? rol:1, ror2: 2^62
        code = [0x48, 0xB8] + list(struct.pack("<Q", 1 << 63)) + \
            [0x48, 0xC1, 0xC0, 1, 0x48, 0xC1, 0xC8, 2, 0xC3]
        self.assertEqual(run(code).reg["rax"], 1 << 62)
        # mov rax,0; stc; rcl rax,1 -> 1 ; mov rcx,3; shl rax,cl -> 8
        code = [0x48, 0x31, 0xC0, 0xF9, 0x48, 0xC1, 0xD0, 1,
                0x48, 0xC7, 0xC1, 3, 0, 0, 0, 0x48, 0xD3, 0xE0, 0xC3]
        self.assertEqual(run(code).reg["rax"], 8)

    def test_cmov_setcc_jcc_loop(self):
        # mov rax,5; mov rbx,9; cmp rax,rbx; cmovl rcx,rbx; cmovge rdx,rbx;
        # setb sil; setae dil; ret
        code = [0x48, 0xC7, 0xC0, 5, 0, 0, 0, 0x48, 0xC7, 0xC3, 9, 0, 0, 0,
                0x48, 0x39, 0xD8,
                0x48, 0x0F, 0x4C, 0xCB, 0x48, 0x0F, 0x4D, 0xD3,
                0x40, 0x0F, 0x92, 0xC6, 0x40, 0x0F, 0x93, 0xC7, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rcx"], 9)
        self.assertEqual(cpu.reg["rdx"], 0)
        self.assertEqual(cpu.reg["rsi"] & 0xFF, 1)
        self.assertEqual(cpu.reg["rdi"] & 0xFF, 0)
        # loop: xor rax,rax; mov rcx,5; L: add rax,rcx; loop L; ret -> 15
        code = [0x48, 0x31, 0xC0, 0x48, 0xC7, 0xC1, 5, 0, 0, 0,
                0x48, 0x01, 0xC8, 0xE2, 0xFB, 0xC3]
        self.assertEqual(run(code).reg["rax"], 15)
        # jrcxz taken when rcx=0: xor rcx,rcx; jrcxz +3; mov rax,1; ret; mov rax,2; ret
        code = [0x48, 0x31, 0xC9, 0xE3, 0x06,
                0x48, 0xC7, 0xC0, 1, 0, 0, 0, 0xC3,
                0x48, 0xC7, 0xC0, 2, 0, 0, 0, 0xC3]
        self.assertEqual(run(code).reg["rax"], 2)

    def test_call_jmp_indirect_push_imm_ret_imm(self):
        # push 0x1234; pop rax; call [rbx]; jmp rcx
        cpu = X86Min()
        base = cpu.load_addr
        sub = base + 0x100
        cpu.load(bytes([0x68, 0x34, 0x12, 0, 0, 0x58,
                        0xFF, 0x13,          # call [rbx]
                        0xFF, 0xE1]),        # jmp rcx
                 addr=base)
        # sub: add rax,1; ret   (at base+0x100)
        cpu.write(sub, bytes([0x48, 0x83, 0xC0, 1, 0xC3]))
        done = base + 0x200
        cpu.write(done, bytes([0xC3]))
        ptr = base + 0x8000
        cpu.write(ptr, struct.pack("<Q", sub))
        cpu.reg["rbx"] = ptr
        cpu.reg["rcx"] = done
        cpu.rip = base
        cpu.run()
        self.assertEqual(cpu.reg["rax"], 0x1235)
        # ret imm16 cleans stack arg: push 99; call f; ret ; f: mov rax,[rsp+8]; ret 8
        code = [0x6A, 99, 0xE8, 0x01, 0, 0, 0, 0xC3,
                0x48, 0x8B, 0x44, 0x24, 0x08, 0xC2, 0x08, 0x00]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"], 99)

    def test_bit_ops(self):
        # mov rcx,0x10; tzcnt rax,rcx; lzcnt rdx,rcx; popcnt rbx,rcx;
        # bsf rsi,rcx; bsr rdi,rcx; ret
        code = [0x48, 0xC7, 0xC1, 0x10, 0, 0, 0,
                0xF3, 0x48, 0x0F, 0xBC, 0xC1,
                0xF3, 0x48, 0x0F, 0xBD, 0xD1,
                0xF3, 0x48, 0x0F, 0xB8, 0xD9,
                0x48, 0x0F, 0xBC, 0xF1,
                0x48, 0x0F, 0xBD, 0xF9, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"], 4)
        self.assertEqual(cpu.reg["rdx"], 59)
        self.assertEqual(cpu.reg["rbx"], 1)
        self.assertEqual(cpu.reg["rsi"], 4)
        self.assertEqual(cpu.reg["rdi"], 4)
        # bts qword [rbx],5; bt qword [rbx],5 (CF=1); setc al
        def setup(cpu):
            cpu.reg["rbx"] = cpu.load_addr + 0x8000
            cpu.write(cpu.reg["rbx"], bytes(8))
        code = [0x48, 0x0F, 0xBA, 0x2B, 0x05,
                0x48, 0x0F, 0xBA, 0x23, 0x05,
                0x0F, 0x92, 0xC0, 0xC3]
        cpu = run(code, setup)
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        self.assertEqual(struct.unpack("<Q", cpu.read(cpu.reg["rbx"], 8))[0],
                         1 << 5)

    def test_xadd_cmpxchg(self):
        def setup(cpu):
            cpu.reg["rbx"] = cpu.load_addr + 0x8000
            cpu.write(cpu.reg["rbx"], struct.pack("<Q", 10))
            cpu.reg["rax"] = 5
        # lock xadd [rbx],rax -> mem=15, rax=10
        cpu = run([0xF0, 0x48, 0x0F, 0xC1, 0x03, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"], 10)
        self.assertEqual(struct.unpack("<Q", cpu.read(cpu.reg["rbx"], 8))[0],
                         15)
        # cmpxchg [rbx],rcx with rax=10 (match) rcx=77 -> mem=77, ZF=1
        def setup2(cpu):
            setup(cpu)
            cpu.reg["rax"] = 10
            cpu.reg["rcx"] = 77
        cpu = run([0x48, 0x0F, 0xB1, 0x0B, 0xC3], setup2)
        self.assertTrue(cpu.zf)
        self.assertEqual(struct.unpack("<Q", cpu.read(cpu.reg["rbx"], 8))[0],
                         77)

    def test_group_f6_fe_xchg_enter(self):
        def setup(cpu):
            cpu.reg["rbx"] = cpu.load_addr + 0x8000
            cpu.write(cpu.reg["rbx"], bytes([0x0F]))
        # inc byte [rbx]; movzx eax,byte [rbx]; not eax; neg eax; ret
        # 0x0F->0x10, not=0xFFFFFFEF, neg=0x11
        code = [0xFE, 0x03, 0x0F, 0xB6, 0x03, 0xF7, 0xD0, 0xF7, 0xD8, 0xC3]
        self.assertEqual(run(code, setup).reg["rax"], 0x11)
        # xchg rax,rbx (48 93); enter 16,0; leave; ret
        def setup2(cpu):
            cpu.reg["rax"] = 1
            cpu.reg["rbx"] = 2
        cpu = run([0x48, 0x93, 0xC8, 0x10, 0x00, 0x00, 0xC9, 0xC3], setup2)
        self.assertEqual((cpu.reg["rax"], cpu.reg["rbx"]), (2, 1))

    def test_flags_and_convert(self):
        # mov eax,0x80000000; cdqe; cqo; ret
        code = [0xB8, 0, 0, 0, 0x80, 0x48, 0x98, 0x48, 0x99, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"], 0xFFFFFFFF80000000)
        self.assertEqual(cpu.reg["rdx"], M64)
        # cmp rax,rax; lahf; movzx eax,ah... use pushf/pop rbx instead
        code = [0x48, 0x39, 0xC0, 0x9C, 0x5B, 0xC3]
        cpu = run(code)
        self.assertTrue(cpu.reg["rbx"] & 0x40)      # ZF in flags image
        # sahf: mov ah,0x41 (ZF+CF); sahf; setc al; setz cl
        code = [0xB4, 0x41, 0x9E, 0x0F, 0x92, 0xC0, 0x0F, 0x94, 0xC1, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        self.assertEqual(cpu.reg["rcx"] & 0xFF, 1)

    def test_nop_forms_cpuid_rdtsc_traps(self):
        # endbr64; pause; nop dword [rax] (0F 1F 00); cpuid; rdtsc; ret
        code = [0xF3, 0x0F, 0x1E, 0xFA, 0xF3, 0x90,
                0x0F, 0x1F, 0x00, 0x31, 0xC0, 0x0F, 0xA2, 0x0F, 0x31, 0xC3]
        def setup(cpu):
            cpu.reg["rax"] = cpu.load_addr + 0x8000
        cpu = run(code, setup)
        self.assertEqual(cpu.reg["rbx"], 0x756E6547)
        for code, exc in (([0xCC], Trap), ([0x0F, 0x0B], Trap),
                          # vminph {rd-sae}: directed rounding on
                          # a form without rounding control stays
                          # unsupported/measurable (vaddph {rd-sae}
                          # executes; see test_evex_rounding_cpuid)
                          ([0x62, 0xF5, 0x6C, 0x38, 0x5D, 0xCB],
                           UnsupportedOpcode)):
            cpu = X86Min()
            cpu.load(bytes(code))
            with self.assertRaises(exc):
                cpu.run()


class TestStringOps(unittest.TestCase):
    def test_rep_movsb_stosb(self):
        cpu = X86Min()
        src, dst = cpu.load_addr + 0x8000, cpu.load_addr + 0x9000
        cpu.write(src, b"hello world!")
        # cld; rep movsb; ret
        run([0xFC, 0xF3, 0xA4, 0xC3],
            lambda c: (c.reg.update(rsi=src, rdi=dst, rcx=12)), cpu=cpu)
        self.assertEqual(cpu.read(dst, 12), b"hello world!")
        self.assertEqual(cpu.reg["rcx"], 0)
        # mov al,'x'; rep stosb (rcx=5)
        run([0xB0, ord("x"), 0xF3, 0xAA, 0xC3],
            lambda c: c.reg.update(rdi=dst, rcx=5), cpu=cpu)
        self.assertEqual(cpu.read(dst, 5), b"xxxxx")

    def test_repe_cmpsb_repne_scasb(self):
        cpu = X86Min()
        a, b = cpu.load_addr + 0x8000, cpu.load_addr + 0x9000
        cpu.write(a, b"abcdef")
        cpu.write(b, b"abcXYZ")
        # cld; repe cmpsb -> stops after mismatch at index 3, rcx=6-4=2
        run([0xFC, 0xF3, 0xA6, 0xC3],
            lambda c: c.reg.update(rsi=a, rdi=b, rcx=6), cpu=cpu)
        self.assertFalse(cpu.zf)
        self.assertEqual(cpu.reg["rcx"], 2)
        # repne scasb for 'X' in b
        run([0xB0, ord("X"), 0xF2, 0xAE, 0xC3],
            lambda c: c.reg.update(rdi=b, rcx=6), cpu=cpu)
        self.assertTrue(cpu.zf)
        self.assertEqual(cpu.reg["rdi"], b + 4)


class TestSSE(unittest.TestCase):
    def test_pixel_loop_mulps_addps(self):
        cpu = X86Min()
        src, dst = cpu.load_addr + 0x8000, cpu.load_addr + 0x9000
        pixels = [i * 0.25 for i in range(16)]
        cpu.write(src, f32s(*pixels))
        # loop: movups xmm0,[rsi]; mulps xmm0,xmm1; addps xmm0,xmm2;
        #       movups [rdi],xmm0; add rsi,16; add rdi,16; dec rcx; jne loop
        code = [0x0F, 0x10, 0x06, 0x0F, 0x59, 0xC1, 0x0F, 0x58, 0xC2,
                0x0F, 0x11, 0x07, 0x48, 0x83, 0xC6, 0x10,
                0x48, 0x83, 0xC7, 0x10, 0x48, 0xFF, 0xC9, 0x75, 0xE7, 0xC3]
        def setup(c):
            c.reg.update(rsi=src, rdi=dst, rcx=4)
            set_xmm_f32(c, 1, [2.0] * 4)
            set_xmm_f32(c, 2, [0.5] * 4)
        run(code, setup, cpu=cpu)
        out = struct.unpack("<16f", cpu.read(dst, 64))
        self.assertEqual(list(out), [p * 2.0 + 0.5 for p in pixels])

    def test_scalar_ss_sd_and_converts(self):
        # movss xmm0,[rbx]; addss xmm0,xmm1; mulss xmm0,xmm1; cvttss2si rax,xmm0
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, f32s(1.5))
        code = [0xF3, 0x0F, 0x10, 0x03, 0xF3, 0x0F, 0x58, 0xC1,
                0xF3, 0x0F, 0x59, 0xC1, 0xF3, 0x48, 0x0F, 0x2C, 0xC0, 0xC3]
        def setup(c):
            c.reg["rbx"] = addr
            set_xmm_f32(c, 1, [2.0, 0, 0, 0])
        run(code, setup, cpu=cpu)
        self.assertAlmostEqual(xmm_f32(cpu, 0)[0], 7.0)
        self.assertEqual(cpu.reg["rax"], 7)
        # cvtsi2sd xmm0, rax(rax=3); mulsd xmm0,xmm0; cvtsd2ss xmm1,xmm0;
        # cvtss2sd xmm2,xmm1
        code = [0xF2, 0x48, 0x0F, 0x2A, 0xC0, 0xF2, 0x0F, 0x59, 0xC0,
                0xF2, 0x0F, 0x5A, 0xC8, 0xF3, 0x0F, 0x5A, 0xD1, 0xC3]
        cpu = run(code, lambda c: c.reg.__setitem__("rax", 3))
        self.assertAlmostEqual(xmm_f64(cpu, 0)[0], 9.0)
        self.assertAlmostEqual(xmm_f32(cpu, 1)[0], 9.0)
        self.assertAlmostEqual(xmm_f64(cpu, 2)[0], 9.0)

    def test_packed_double_and_convert_ps_pd(self):
        # movapd xmm0,[rbx]; addpd xmm0,xmm1; cvtpd2ps xmm2,xmm0;
        # cvtps2pd xmm3,xmm2
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, f64s(1.25, 2.5))
        code = [0x66, 0x0F, 0x28, 0x03, 0x66, 0x0F, 0x58, 0xC1,
                0x66, 0x0F, 0x5A, 0xD0, 0x0F, 0x5A, 0xDA, 0xC3]
        def setup(c):
            c.reg["rbx"] = addr
            c.xmm[1] = int.from_bytes(f64s(0.75, 0.5), "little")
        run(code, setup, cpu=cpu)
        self.assertEqual(xmm_f64(cpu, 0), (2.0, 3.0))
        self.assertEqual(xmm_f32(cpu, 2)[:2], (2.0, 3.0))
        self.assertEqual(xmm_f64(cpu, 3), (2.0, 3.0))

    def test_packed_int(self):
        def setup(c):
            c.xmm[0] = int.from_bytes(struct.pack("<4I", 1, 2, 3, 4),
                                      "little")
            c.xmm[1] = int.from_bytes(struct.pack("<4I", 10, 20, 30, 40),
                                      "little")
        # paddd xmm0,xmm1; psubd xmm0,xmm1... use separate runs
        cpu = run([0x66, 0x0F, 0xFE, 0xC1, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<4I", cpu.xmm[0].to_bytes(16, "little")), (11, 22, 33, 44))
        # paddusb saturates; pxor zeroes; pcmpeqb + pmovmskb
        def setup2(c):
            c.xmm[0] = int.from_bytes(bytes([200] * 16), "little")
            c.xmm[1] = int.from_bytes(bytes([100] * 16), "little")
        cpu = run([0x66, 0x0F, 0xDC, 0xC1, 0xC3], setup2)
        self.assertEqual(cpu.xmm[0].to_bytes(16, "little"), bytes([255] * 16))
        cpu = run([0x66, 0x0F, 0xEF, 0xC0, 0xC3], setup2)
        self.assertEqual(cpu.xmm[0], 0)
        def setup3(c):
            c.xmm[0] = int.from_bytes(bytes(range(16)), "little")
            c.xmm[1] = int.from_bytes(bytes([0, 1, 9, 3] + [0] * 12),
                                      "little")
        # pcmpeqb xmm0,xmm1; pmovmskb eax,xmm0
        cpu = run([0x66, 0x0F, 0x74, 0xC1, 0x66, 0x0F, 0xD7, 0xC0, 0xC3],
                  setup3)
        self.assertEqual(cpu.reg["rax"], 0b1011)
        # psllq xmm0, 4 ; psrlq xmm0, xmm1(count=4)
        def setup4(c):
            c.xmm[0] = 1 | (2 << 64)
            c.xmm[1] = 4
        cpu = run([0x66, 0x0F, 0x73, 0xF0, 0x04,
                   0x66, 0x0F, 0xD3, 0xC1, 0xC3], setup4)
        self.assertEqual(cpu.xmm[0], 1 | (2 << 64))
        # packsswb / punpcklbw
        def setup5(c):
            c.xmm[0] = int.from_bytes(struct.pack("<8h", 1, -2, 300, -300,
                                                  5, 6, 7, 8), "little")
            c.xmm[1] = 0
        cpu = run([0x66, 0x0F, 0x63, 0xC1, 0xC3], setup5)
        self.assertEqual(cpu.xmm[0].to_bytes(16, "little")[:8],
                         struct.pack("<8b", 1, -2, 127, -128, 5, 6, 7, 8))

    def test_shuffle_cmp_movmsk(self):
        def setup(c):
            set_xmm_f32(c, 0, [1.0, 2.0, 3.0, 4.0])
            set_xmm_f32(c, 1, [5.0, 6.0, 7.0, 8.0])
        # shufps xmm0,xmm1,0x1B -> [4,3,6,5]? imm lanes: a[3],a[2],b[1],b[0]
        cpu = run([0x0F, 0xC6, 0xC1, 0x1B, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (4.0, 3.0, 6.0, 5.0))
        # unpcklps xmm0,xmm1 -> [1,5,2,6]
        cpu = run([0x0F, 0x14, 0xC1, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (1.0, 5.0, 2.0, 6.0))
        # cmpps xmm0,xmm1,1 (lt) all true; movmskps eax,xmm0 -> 0xF
        cpu = run([0x0F, 0xC2, 0xC1, 0x01, 0x0F, 0x50, 0xC0, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"], 0xF)
        # pshufd xmm0,xmm0,0x1B reverse dwords
        cpu = run([0x66, 0x0F, 0x70, 0xC0, 0x1B, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (4.0, 3.0, 2.0, 1.0))

    def test_sse41_ssse3(self):
        def setup(c):
            set_xmm_f32(c, 0, [1.6, -1.6, 2.5, 0.4])
            set_xmm_f32(c, 1, [10.0, 20.0, 30.0, 40.0])
        # roundps xmm0,xmm0,1 (floor)
        cpu = run([0x66, 0x0F, 0x3A, 0x08, 0xC0, 0x01, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (1.0, -2.0, 2.0, 0.0))
        # blendps xmm0,xmm1,0b1010
        cpu = run([0x66, 0x0F, 0x3A, 0x0C, 0xC1, 0x0A, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0)[1:], (20.0, 2.5, 40.0))
        self.assertAlmostEqual(xmm_f32(cpu, 0)[0], 1.6, places=6)
        # extractps eax,xmm1,2 ; insertps xmm0,xmm1,0x20 (dst lane2 <- src lane0)
        cpu = run([0x66, 0x0F, 0x3A, 0x17, 0xC8, 0x02, 0xC3], setup)
        self.assertEqual(struct.unpack("<f", struct.pack(
            "<I", cpu.reg["rax"] & 0xFFFFFFFF))[0], 30.0)
        cpu = run([0x66, 0x0F, 0x3A, 0x21, 0xC1, 0x20, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0)[2], 10.0)
        # pshufb xmm0,xmm1 : reverse bytes
        def setup2(c):
            c.xmm[0] = int.from_bytes(bytes(range(16)), "little")
            c.xmm[1] = int.from_bytes(bytes(range(15, -1, -1)), "little")
        cpu = run([0x66, 0x0F, 0x38, 0x00, 0xC1, 0xC3], setup2)
        self.assertEqual(cpu.xmm[0].to_bytes(16, "little"),
                         bytes(range(15, -1, -1)))
        # pmovsxbd xmm0, [rbx] (4 bytes -> 4 dwords)
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, bytes([1, 0xFF, 2, 0x80]))
        run([0x66, 0x0F, 0x38, 0x21, 0x03, 0xC3],
            lambda c: c.reg.__setitem__("rbx", addr), cpu=cpu)
        self.assertEqual(struct.unpack(
            "<4i", cpu.xmm[0].to_bytes(16, "little")), (1, -1, 2, -128))
        # ptest xmm0,xmm1 with disjoint bits -> ZF=1
        def setup3(c):
            c.xmm[0] = 0x0F0F
            c.xmm[1] = 0xF0F0
        cpu = run([0x66, 0x0F, 0x38, 0x17, 0xC1, 0xC3], setup3)
        self.assertTrue(cpu.zf)

    def test_comiss_ucomiss(self):
        def setup(c):
            set_xmm_f32(c, 0, [3.0, 0, 0, 0])
            set_xmm_f32(c, 1, [2.0, 0, 0, 0])
        # comiss xmm0,xmm1; seta al; setb cl
        cpu = run([0x0F, 0x2F, 0xC1, 0x0F, 0x97, 0xC0,
                   0x0F, 0x92, 0xC1, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        self.assertEqual(cpu.reg["rcx"] & 0xFF, 0)
        # ucomiss with NaN -> ZF=PF=CF=1
        def setup_nan(c):
            set_xmm_f32(c, 0, [float("nan"), 0, 0, 0])
            set_xmm_f32(c, 1, [1.0, 0, 0, 0])
        cpu = run([0x0F, 0x2E, 0xC1, 0xC3], setup_nan)
        self.assertTrue(cpu.zf and cpu.pf and cpu.cf)

    def test_haddps_movsldup_cvttps2dq(self):
        def setup(c):
            set_xmm_f32(c, 0, [1.0, 2.0, 3.0, 4.0])
            set_xmm_f32(c, 1, [10.0, 20.0, 30.0, 40.0])
        cpu = run([0xF2, 0x0F, 0x7C, 0xC1, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (3.0, 7.0, 30.0, 70.0))
        cpu = run([0xF3, 0x0F, 0x12, 0xC0, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (1.0, 1.0, 3.0, 3.0))
        cpu = run([0xF3, 0x0F, 0x5B, 0xC0, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<4i", cpu.xmm[0].to_bytes(16, "little")), (1, 2, 3, 4))

    def test_cvtdq2pd_cvttpd2dq_cvtpd2dq(self):
        # F3 0F E6 cvtdq2pd, 66 0F E6 cvttpd2dq, F2 0F E6 cvtpd2dq.
        # Direction measured with the real Flinch .aex: its SmartFX
        # pre-render divides downsample factors via cvtdq2pd; the
        # reversed decode zeroed the scale and NaN'd every operator.
        def setup(c):
            c.xmm[0] = int.from_bytes(struct.pack("<2i", 1, -3), "little")
        cpu = run([0xF3, 0x0F, 0xE6, 0xC0, 0xC3], setup)
        self.assertEqual(xmm_f64(cpu, 0), (1.0, -3.0))

        def setup2(c):
            c.xmm[0] = int.from_bytes(f64s(1.9, -2.9), "little")
        cpu = run([0x66, 0x0F, 0xE6, 0xC0, 0xC3], setup2)
        self.assertEqual(struct.unpack(
            "<2i", cpu.xmm[0].to_bytes(16, "little")[:8]), (1, -2))
        cpu = run([0xF2, 0x0F, 0xE6, 0xC0, 0xC3], setup2)
        self.assertEqual(struct.unpack(
            "<2i", cpu.xmm[0].to_bytes(16, "little")[:8]), (2, -3))

    def test_movd_movq_direction(self):
        # 66 0F 6E movd xmm, r/m32 (load); 66 0F 7E movd r/m32, xmm
        # (store); REX.W forms are 64-bit movq; F3 0F 7E movq xmm,
        # r/m64 (load).  Direction measured with the real
        # MSX1PaletteQuantizer .aex: it reads output extent_hint
        # via movups + movd r12d, xmm6 / movd [rsp+60h], xmm0;
        # the reversed 66 0F 7E decode zeroed xmm6 and left the
        # destinations stale, so the guest saw bottom=0 and
        # early-returned a black frame.
        def setup(c):
            c.xmm[6] = int.from_bytes(
                struct.pack("<4i", 0, 0, 64, 64), "little")
            c.reg["r12"] = 0x18
        # movd r12d, xmm6
        cpu = run([0x66, 0x41, 0x0F, 0x7E, 0xF4, 0xC3], setup)
        self.assertEqual(cpu.reg["r12"], 0)
        self.assertEqual(struct.unpack(
            "<4i", cpu.xmm[6].to_bytes(16, "little")), (0, 0, 64, 64))
        # movd eax, xmm6 with left=24
        def setup2(c):
            c.xmm[6] = int.from_bytes(
                struct.pack("<4i", 24, 0, 64, 64), "little")
            c.reg["rax"] = M64
        cpu = run([0x66, 0x0F, 0x7E, 0xF0, 0xC3], setup2)
        self.assertEqual(cpu.reg["rax"], 24)   # 32-bit write zeroes top
        # movq rax, xmm6 (REX.W store, 64-bit)
        cpu = run([0x66, 0x48, 0x0F, 0x7E, 0xF0, 0xC3], setup2)
        self.assertEqual(cpu.reg["rax"], 24)
        # movd xmm0, eax (load, upper zeroed)
        def setup3(c):
            c.reg["rax"] = 0xDEADBEEF
            c.xmm[0] = (1 << 128) - 1
        cpu = run([0x66, 0x0F, 0x6E, 0xC0, 0xC3], setup3)
        self.assertEqual(cpu.xmm[0], 0xDEADBEEF)
        # movq xmm0, xmm1 (F3 load of low 64, upper zeroed)
        def setup4(c):
            c.xmm[1] = (0xAABBCCDDEEFF0011 << 64) | 0x1122334455667788
            c.xmm[0] = (1 << 128) - 1
        cpu = run([0xF3, 0x0F, 0x7E, 0xC1, 0xC3], setup4)
        self.assertEqual(cpu.xmm[0], 0x1122334455667788)
        # movq xmm0, rax (66 REX.W 0F 6E load from GPR)
        def setup5(c):
            c.reg["rax"] = 0x1122334455667788
            c.xmm[0] = (1 << 128) - 1
        cpu = run([0x66, 0x48, 0x0F, 0x6E, 0xC0, 0xC3], setup5)
        self.assertEqual(cpu.xmm[0], 0x1122334455667788)


class TestAVX(unittest.TestCase):
    def test_vex256_pixel(self):
        cpu = X86Min()
        src, dst = cpu.load_addr + 0x8000, cpu.load_addr + 0x9000
        vals = [float(i) for i in range(8)]
        cpu.write(src, f32s(*vals))
        # vmovups ymm0,[rsi]; vmulps ymm0,ymm0,ymm1; vaddps ymm0,ymm0,ymm2;
        # vmovups [rdi],ymm0; vzeroupper; ret
        code = [0xC5, 0xFC, 0x10, 0x06,
                0xC5, 0xFC, 0x59, 0xC1,
                0xC5, 0xFC, 0x58, 0xC2,
                0xC5, 0xFC, 0x11, 0x07,
                0xC5, 0xF8, 0x77, 0xC3]
        def setup(c):
            c.reg.update(rsi=src, rdi=dst)
            c.ymm[1] = int.from_bytes(f32s(*([3.0] * 8)), "little")
            c.ymm[2] = int.from_bytes(f32s(*([1.0] * 8)), "little")
        run(code, setup, cpu=cpu)
        out = struct.unpack("<8f", cpu.read(dst, 32))
        self.assertEqual(list(out), [v * 3.0 + 1.0 for v in vals])
        self.assertEqual(cpu.ymm[0] >> 128, 0)   # vzeroupper

    def test_vex128_zeroes_upper_and_scalar(self):
        def setup(c):
            c.ymm[0] = (1 << 256) - 1
            set_xmm_f32(c, 1, [9.0, 8.0, 7.0, 6.0])
            set_xmm_f32(c, 2, [1.0, 0, 0, 0])
        # vmovaps xmm0,xmm1 -> upper zeroed
        cpu = run([0xC5, 0xF8, 0x28, 0xC1, 0xC3], setup)
        self.assertEqual(cpu.ymm[0] >> 128, 0)
        self.assertEqual(xmm_f32(cpu, 0), (9.0, 8.0, 7.0, 6.0))
        # vmovss xmm0,xmm1,xmm2 -> [1,8,7,6]; vaddss xmm0,xmm0,xmm2 -> [2,8,7,6]
        cpu = run([0xC5, 0xF2, 0x10, 0xC2,
                   0xC5, 0xFA, 0x58, 0xC2, 0xC3], setup)
        self.assertEqual(xmm_f32(cpu, 0), (2.0, 8.0, 7.0, 6.0))

    def test_vbroadcast_vperm2f128_vxor(self):
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, f32s(2.5))
        # vbroadcastss ymm1,[rbx]; vxorps ymm0,ymm0,ymm0; vaddps ymm0,ymm0,ymm1
        code = [0xC4, 0xE2, 0x7D, 0x18, 0x0B,
                0xC5, 0xFC, 0x57, 0xC0,
                0xC5, 0xFC, 0x58, 0xC1, 0xC3]
        run(code, lambda c: c.reg.__setitem__("rbx", addr), cpu=cpu)
        out = struct.unpack("<8f", cpu.ymm[0].to_bytes(32, "little"))
        self.assertEqual(out, (2.5,) * 8)
        # vperm2f128 ymm0,ymm1,ymm2,0x21 : lo=ymm2.lo? imm lo sel=1 (ymm1.hi),
        # hi sel=2 (ymm2.lo)
        def setup(c):
            c.ymm[1] = 0xAAAA | (0xBBBB << 128)
            c.ymm[2] = 0xCCCC | (0xDDDD << 128)
        cpu = run([0xC4, 0xE3, 0x75, 0x06, 0xC2, 0x21, 0xC3], setup)
        self.assertEqual(cpu.ymm[0] & ((1 << 128) - 1), 0xBBBB)
        self.assertEqual(cpu.ymm[0] >> 128, 0xCCCC)
        # vpshufb ymm0,ymm1,ymm2 (per-128 byte shuffle)
        def setup2(c):
            c.ymm[1] = int.from_bytes(bytes(range(32)), "little")
            c.ymm[2] = int.from_bytes(bytes([15 - i for i in range(16)]
                                             + [15 - i for i in range(16)]),
                                       "little")
        cpu = run([0xC4, 0xE2, 0x75, 0x00, 0xC2, 0xC3], setup2)
        self.assertEqual(cpu.ymm[0].to_bytes(32, "little")[:16],
                         bytes(range(15, -1, -1)))
        self.assertEqual(cpu.ymm[0].to_bytes(32, "little")[16:],
                         bytes(range(31, 15, -1)))

    def test_evex_unsupported_reported(self):
        # Directed rounding on a form without rounding control
        # (vminph {rd-sae}), a complex form whose dest aliases a
        # source register (architecturally #UD), and vgetmant
        # with imm8[7:4] != 0 must be reported, not silently
        # mis-executed
        for code in ([0x62, 0xF5, 0x6C, 0x38, 0x5D, 0xCB],
                     [0x62, 0xF6, 0x76, 0x48, 0x56, 0xCA],
                     [0x62, 0xF3, 0x7C, 0x48, 0x26, 0xCB, 0xF0]):
            cpu = X86Min()
            cpu.load(bytes(code + [0xC3]))
            with self.assertRaises(UnsupportedOpcode):
                cpu.run()

    def test_vex_vvvv_unused_ops_and_avx2_permutes(self):
        # vcomiss xmm1,xmm2 (C5 F8 2F CA): vvvv unused, reg field is lhs.
        # xmm15 is poisoned to catch reading vvvv as the operand.
        def setup(c):
            set_xmm_f32(c, 1, [3.0, 0, 0, 0])
            set_xmm_f32(c, 2, [2.0, 0, 0, 0])
            set_xmm_f32(c, 15, [-100.0, 0, 0, 0])
        cpu = run([0xC5, 0xF8, 0x2F, 0xCA,
                   0x0F, 0x97, 0xC0, 0xC3], setup)   # seta al
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        # vptest ymm1,ymm2 (C4 E2 7D 17 CA): disjoint -> ZF=1
        def setup2(c):
            c.ymm[1] = 0x0F0F
            c.ymm[2] = 0xF0F0
            c.ymm[15] = (1 << 256) - 1
        cpu = run([0xC4, 0xE2, 0x7D, 0x17, 0xCA, 0xC3], setup2)
        self.assertTrue(cpu.zf)
        # vpermps ymm0,ymm1,ymm2 (C4 E2 75 16 C2): index in ymm1
        def setup3(c):
            c.ymm[1] = int.from_bytes(struct.pack("<8I", 7, 6, 5, 4,
                                                  3, 2, 1, 0), "little")
            c.ymm[2] = int.from_bytes(struct.pack("<8I", *range(8)),
                                       "little")
        cpu = run([0xC4, 0xE2, 0x75, 0x16, 0xC2, 0xC3], setup3)
        self.assertEqual(struct.unpack(
            "<8I", cpu.ymm[0].to_bytes(32, "little")),
            (7, 6, 5, 4, 3, 2, 1, 0))
        # vextracti128 xmm0,ymm1,1 (C4 E3 7D 39 C8 01)
        def setup4(c):
            c.ymm[1] = 0xAAAA | (0xBBBB << 128)
        cpu = run([0xC4, 0xE3, 0x7D, 0x39, 0xC8, 0x01, 0xC3], setup4)
        self.assertEqual(cpu.xmm[0], 0xBBBB)


class TestX87(unittest.TestCase):
    def test_fld_faddp_fistp(self):
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, f64s(1.5, 2.25))
        # fld qword [rbx]; fld qword [rbx+8]; faddp; fistp qword [rbx+16]
        code = [0xDD, 0x03, 0xDD, 0x43, 0x08, 0xDE, 0xC1,
                0xDF, 0x7B, 0x10, 0xC3]
        run(code, lambda c: c.reg.__setitem__("rbx", addr), cpu=cpu)
        self.assertEqual(struct.unpack("<q", cpu.read(addr + 16, 8))[0], 4)
        self.assertEqual(cpu.st, [])

    def test_fild_fxch_fcomi_fldz_fld1(self):
        cpu = X86Min()
        addr = cpu.load_addr + 0x8000
        cpu.write(addr, struct.pack("<i", 41))
        # fild dword [rbx]; fld1; faddp; fistp dword [rbx+4]
        code = [0xDB, 0x03, 0xD9, 0xE8, 0xDE, 0xC1,
                0xDB, 0x5B, 0x04, 0xC3]
        run(code, lambda c: c.reg.__setitem__("rbx", addr), cpu=cpu)
        self.assertEqual(struct.unpack("<i", cpu.read(addr + 4, 4))[0], 42)
        # fldz; fld1; fxch; fcomi st(1) -> st0=0? after fxch st0=0,st1=1
        # fcomi: 0<1 -> CF=1; setb al
        code = [0xD9, 0xEE, 0xD9, 0xE8, 0xD9, 0xC9,
                0xDB, 0xF1, 0x0F, 0x92, 0xC0, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        self.assertEqual(cpu.st, [0.0, 1.0])


class TestHostTrampoline(unittest.TestCase):
    def test_win64_args_and_return(self):
        cpu = X86Min()
        host_addr = 0x7FF000000000
        seen = {}

        def host(c):
            seen["args"] = [c.arg(i) for i in range(5)]
            seen["f"] = c.farg(0)
            c.set_return(sum(seen["args"]))

        cpu.register_host(host_addr, host)
        # sub rsp,0x28; mov qword [rsp+0x20],100; mov rcx,10; mov rdx,32;
        # mov r8,1; mov r9,2; mov rax,host; call rax; add rsp,0x28; ret
        code = [0x48, 0x83, 0xEC, 0x28,
                0x48, 0xC7, 0x44, 0x24, 0x20, 100, 0, 0, 0,
                0x48, 0xC7, 0xC1, 10, 0, 0, 0,
                0x48, 0xC7, 0xC2, 32, 0, 0, 0,
                0x49, 0xC7, 0xC0, 1, 0, 0, 0,
                0x49, 0xC7, 0xC1, 2, 0, 0, 0,
                0x48, 0xB8] + list(struct.pack("<Q", host_addr)) + \
            [0xFF, 0xD0, 0x48, 0x83, 0xC4, 0x28, 0xC3]
        def setup(c):
            c.xmm[0] = int.from_bytes(f64s(3.5), "little")
        run(code, setup, cpu=cpu)
        self.assertEqual(seen["args"], [10, 32, 1, 2, 100])
        self.assertEqual(seen["f"], 3.5)
        self.assertEqual(cpu.reg["rax"], 145)

    def test_iat_style_indirect_host_call(self):
        cpu = X86Min()
        host_addr = 0x7FF000001000
        cpu.register_host(host_addr, lambda c: 777)   # int return -> rax
        iat = cpu.load_addr + 0x8000
        cpu.write(iat, struct.pack("<Q", host_addr))
        # mov rax,[rbx]; call rax; ret
        run([0x48, 0x8B, 0x03, 0xFF, 0xD0, 0xC3],
            lambda c: c.reg.__setitem__("rbx", iat), cpu=cpu)
        self.assertEqual(cpu.reg["rax"], 777)


class TestPerformance(unittest.TestCase):
    def test_pixel_loop_throughput(self):
        cpu = X86Min()
        src = cpu.load_addr + 0x8000
        cpu.write(src, f32s(1.0, 2.0, 3.0, 4.0))
        # loop: movups xmm0,[rsi]; mulps xmm0,xmm1; addps xmm0,xmm2;
        #       movups [rsi],xmm0; dec rcx; jne loop   (6 instr/iter)
        code = [0x0F, 0x10, 0x06, 0x0F, 0x59, 0xC1, 0x0F, 0x58, 0xC2,
                0x0F, 0x11, 0x06, 0x48, 0xFF, 0xC9, 0x75, 0xEF, 0xC3]
        iters = 30000
        def setup(c):
            c.reg.update(rsi=src, rcx=iters)
            set_xmm_f32(c, 1, [1.0] * 4)
            set_xmm_f32(c, 2, [0.0] * 4)
        cpu.load(bytes(code))
        setup(cpu)
        t0 = time.perf_counter()
        steps = cpu.run(max_steps=iters * 6 + 10)
        elapsed = time.perf_counter() - t0
        print(f"\n{steps} instructions in {elapsed:.3f}s "
              f"({steps / max(elapsed, 1e-9):,.0f} instr/s)")
        self.assertEqual(steps, iters * 6 + 1)  # + ret
        self.assertLess(elapsed, 10.0)


def set_ymm_f32(cpu, i, vals):
    cpu.ymm[i] = int.from_bytes(struct.pack("<8f", *vals), "little")


def ymm_f32(cpu, i):
    return struct.unpack("<8f", cpu.ymm[i].to_bytes(32, "little"))


def set_zmm_f32(cpu, i, vals):
    cpu.zmm[i] = int.from_bytes(struct.pack("<16f", *vals), "little")


def zmm_f32(cpu, i):
    return struct.unpack("<16f", cpu.zmm[i].to_bytes(64, "little"))


class TestFmaBmiCrypto(unittest.TestCase):
    """Encodings from GNU as; AES/SHA/PCLMUL expected values from
    executing the same operations on the host CPU (oracle vectors)."""

    def _fma(self, code, dest=2.0, src1=10.0, src2=3.0):
        def setup(cpu):
            set_ymm_f32(cpu, 0, [dest] * 8)
            set_ymm_f32(cpu, 1, [src1] * 8)
            set_ymm_f32(cpu, 2, [src2] * 8)
        return run(code, setup)

    def test_fma_forms(self):
        # 132: dest*src2+src1, 213: src1*dest+src2, 231: src1*src2+dest
        for code, want in (
                ([196, 226, 117, 152, 194, 195], 16.0),
                ([196, 226, 117, 168, 194, 195], 23.0),
                ([196, 226, 117, 184, 194, 195], 32.0)):
            cpu = self._fma(code)
            self.assertEqual(ymm_f32(cpu, 0), (want,) * 8)
        # scalar ss
        cpu = self._fma([196, 226, 113, 153, 194, 195])
        self.assertEqual(xmm_f32(cpu, 0)[0], 16.0)
        # fnmadd231pd: -(src1*src2)+dest
        def setup(cpu):
            cpu.ymm[0] = int.from_bytes(f64s(2.0, 2.0, 2.0, 2.0),
                                        "little")
            cpu.ymm[1] = int.from_bytes(f64s(10.0, 10.0, 10.0, 10.0),
                                        "little")
            cpu.ymm[2] = int.from_bytes(f64s(3.0, 3.0, 3.0, 3.0),
                                        "little")
        cpu = run([196, 226, 245, 188, 194, 195], setup)
        self.assertEqual(
            struct.unpack("<4d", cpu.ymm[0].to_bytes(32, "little")),
            (-28.0,) * 4)
        # fmaddsub132ps: even lanes sub, odd lanes add
        cpu = self._fma([196, 226, 117, 150, 194, 195])
        self.assertEqual(ymm_f32(cpu, 0), (-4.0, 16.0) * 4)

    def test_bmi(self):
        cases = [
            # code, rbx, rcx, want rax
            ([196, 226, 224, 242, 193, 195], 0xF0F0, 0xFF00, 0x0F00),
            ([196, 226, 240, 247, 195, 195], 0xABCDE, (8 << 8) | 4, 0xCD),
            ([196, 226, 248, 243, 219, 195], 0x50, 0, 0x10),      # blsi
            ([196, 226, 248, 243, 211, 195], 0x50, 0, 0x1F),      # blsmsk
            ([196, 226, 248, 243, 203, 195], 0x50, 0, 0x40),      # blsr
            ([196, 226, 240, 245, 195, 195], 0xFF, 4, 0x0F),      # bzhi
            ([196, 226, 227, 245, 193, 195], 0b1011, 0b10101010,
             0b10001010),                                          # pdep
            ([196, 226, 226, 245, 193, 195], 0b10101010, 0b10101010,
             0b1111),                                              # pext
            ([196, 227, 251, 240, 195, 8, 195], 0x0123456789ABCDEF, 0,
             0xEF0123456789ABCD),                                  # rorx
            ([196, 226, 242, 247, 195, 195], -256 & M64, 4,
             -16 & M64),                                           # sarx
            ([196, 226, 241, 247, 195, 195], 3, 10, 3072),         # shlx
            ([196, 226, 243, 247, 195, 195], 3072, 10, 3),         # shrx
        ]
        for code, rbx, rcx, want in cases:
            def setup(cpu, rbx=rbx, rcx=rcx):
                cpu.reg["rbx"] = rbx
                cpu.reg["rcx"] = rcx
            cpu = run(code, setup)
            self.assertEqual(cpu.reg["rax"], want, code)
        # mulx rax(hi),rdx(lo),rbx with implicit rdx multiplicand:
        # encoding is mulx %rbx,%rdx,%rax (hi=rax, lo=rdx)
        def setup(cpu):
            cpu.reg["rbx"] = 0xFFFFFFFFFFFFFFFF
            cpu.reg["rdx"] = 2
        cpu = run([196, 226, 235, 246, 195, 195], setup)
        self.assertEqual(cpu.reg["rax"], 1)
        self.assertEqual(cpu.reg["rdx"], 0xFFFFFFFFFFFFFFFE)
        # adcx with CF set by stc; adox with OF set by overflowing add
        def setup(cpu):
            cpu.reg["rax"] = 10
            cpu.reg["rbx"] = 5
        cpu = run([0xF9, 102, 72, 15, 56, 246, 195, 195], setup)
        self.assertEqual(cpu.reg["rax"], 16)
        cpu = run([0xB8, 0xFF, 0xFF, 0xFF, 0x7F,   # mov eax,0x7fffffff
                   0x83, 0xC0, 0x01,               # add eax,1 (OF=1)
                   0xB8, 10, 0, 0, 0,              # mov eax,10
                   243, 72, 15, 56, 246, 195, 195], setup)
        self.assertEqual(cpu.reg["rax"], 16)

    def test_aes_pclmul_sha(self):
        state = bytes(range(0, 256, 0x11))
        key = bytes(range(16))

        def run128(code, xmm0, xmm1, xmm2=None):
            def setup(cpu):
                cpu.xmm[0] = int.from_bytes(xmm0, "little")
                cpu.xmm[1] = int.from_bytes(xmm1, "little")
                if xmm2 is not None:
                    cpu.xmm[2] = int.from_bytes(xmm2, "little")
            cpu = run(code, setup)
            return cpu.xmm[0].to_bytes(16, "little").hex()

        self.assertEqual(run128([102, 15, 56, 220, 193, 195], state, key),
                         "6378e4daf062fd71a50f36ffdee684ac")
        self.assertEqual(run128([102, 15, 56, 221, 193, 195], state, key),
                         "63fdae151feb2ec4ccc899fe478f3de5")
        self.assertEqual(run128([102, 15, 56, 222, 193, 195], state, key),
                         "dde602c226743f6f00073ca86ff44fbf")
        self.assertEqual(run128([102, 15, 56, 223, 193, 195], state, key),
                         "52c8600182e69ff99fe49e762bf4dd69")
        self.assertEqual(run128([102, 15, 56, 219, 193, 195], state, key),
                         "aaff88ddeebbcc992277005566334411")
        self.assertEqual(
            run128([102, 15, 58, 223, 193, 1, 195], state, key),
            "f26b6fc56a6fc5f2fed7ab76d6ab76fe")
        self.assertEqual(
            run128([102, 15, 58, 68, 193, 0x11, 195], state, key),
            "40045104040415045005410514050505")
        self.assertEqual(
            run128([102, 15, 58, 68, 193, 0x01, 195], state, key),
            "00888901648aed0310899900748bfd02")
        # VAES 256: both lanes get the aesenc result
        def setup(cpu):
            cpu.ymm[1] = int.from_bytes(state * 2, "little")
            cpu.ymm[2] = int.from_bytes(key * 2, "little")
        cpu = run([196, 226, 117, 220, 194, 195], setup)
        self.assertEqual(cpu.ymm[0].to_bytes(32, "little").hex(),
                         "6378e4daf062fd71a50f36ffdee684ac" * 2)
        # SHA-NI oracle vectors
        a = struct.pack("<4I", 0x6a09e667, 0xbb67ae85, 0x3c6ef372,
                        0xa54ff53a)
        b = struct.pack("<4I", 0x510e527f, 0x9b05688c, 0x1f83d9ab,
                        0x5be0cd19)
        msg = struct.pack("<4I", 0x61626380, 0, 0, 0)
        s0 = struct.pack("<4I", 0x67452301, 0xefcdab89, 0x98badcfe,
                         0x10325476)
        s1 = struct.pack("<4I", 0xc3d2e1f0, 0, 0, 0)
        # sha256rnds2 xmm2,xmm1 with xmm0 = msg (implicit)
        def setup(cpu):
            cpu.xmm[0] = int.from_bytes(msg, "little")
            cpu.xmm[1] = int.from_bytes(b, "little")
            cpu.xmm[2] = int.from_bytes(a, "little")
        cpu = run([15, 56, 203, 209, 195], setup)
        self.assertEqual(cpu.xmm[2].to_bytes(16, "little").hex(),
                         "a8368ddaaf35a92ca0a9e87ae48659d4")
        self.assertEqual(run128([15, 58, 204, 193, 0, 195], s0, s1),
                         "f9ac2614387643f1b9d63792f777830f")
        self.assertEqual(run128([15, 56, 200, 193, 195], s0, s1),
                         "f0e1d2c300000000000000001d950c84")
        self.assertEqual(run128([15, 56, 201, 193, 195], msg, a),
                         "f2900c5d3af54fa58063626100000000")
        self.assertEqual(run128([15, 56, 202, 193, 195], msg, a),
                         "c80a7f33cecc13d40b5dcf76e4e6dd78")
        self.assertEqual(run128([15, 56, 204, 193, 195], msg, a),
                         "80636261000000000000000082f50cba")
        self.assertEqual(run128([15, 56, 205, 193, 195], msg, a),
                         "86a53a09f3551304138b71065ee646c0")


class TestGatherKmask(unittest.TestCase):
    def test_avx2_gather(self):
        def setup(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            for i in range(8):
                cpu.write(base + i * 16, struct.pack("<f", float(i * 10)))
            cpu.ymm[1] = int.from_bytes(
                struct.pack("<8i", 0, 1, 2, 3, 4, 5, 6, 7), "little")
            # mask: lanes 0,2,4,6 selected (MSB), dest preset to 999
            cpu.ymm[2] = int.from_bytes(
                struct.pack("<8I", 0x80000000, 0, 0x80000000, 0,
                            0x80000000, 0, 0x80000000, 0), "little")
            set_ymm_f32(cpu, 0, [999.0] * 8)
        # indices are element indices; scale 4 with 16-byte spacing
        # means index i reads base + i*4 -- write matching layout
        def setup2(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            for i in range(8):
                cpu.write(base + i * 4, struct.pack("<f", float(i * 10)))
            cpu.ymm[1] = int.from_bytes(
                struct.pack("<8i", 0, 1, 2, 3, 4, 5, 6, 7), "little")
            cpu.ymm[2] = int.from_bytes(
                struct.pack("<8I", 0x80000000, 0, 0x80000000, 0,
                            0x80000000, 0, 0x80000000, 0), "little")
            set_ymm_f32(cpu, 0, [999.0] * 8)
        cpu = run([196, 226, 109, 146, 4, 139, 195], setup2)
        self.assertEqual(ymm_f32(cpu, 0),
                         (0.0, 999.0, 20.0, 999.0, 40.0, 999.0, 60.0,
                          999.0))
        self.assertEqual(cpu.ymm[2], 0)   # mask cleared

    def test_kmov_and_logic(self):
        def setup(cpu):
            cpu.reg["rax"] = 0xA5A5
        cpu = run([197, 248, 146, 200,          # kmovw k1,eax
                   197, 248, 147, 193,          # kmovw eax,k1
                   195], setup)
        self.assertEqual(cpu.reg["rax"] & 0xFFFF, 0xA5A5)
        self.assertEqual(cpu.k[1] & 0xFFFF, 0xA5A5)

        def setup(cpu):
            cpu.k[2] = 0xFF00
            cpu.k[3] = 0x0FF0
        cpu = run([197, 236, 65, 203, 195], setup)     # kandw k1,k2,k3
        self.assertEqual(cpu.k[1] & 0xFFFF, 0x0F00)
        cpu = run([197, 248, 68, 202, 195], setup)     # knotw k1,k2
        self.assertEqual(cpu.k[1] & 0xFFFF, 0x00FF)
        cpu = run([196, 227, 249, 50, 202, 3, 195], setup)  # kshiftlw
        self.assertEqual(cpu.k[1] & 0xFFFF, 0xF800)
        cpu = run([197, 248, 152, 202, 195], setup)    # kortestw k1,k2
        self.assertFalse(cpu.zf)


class TestEvex(unittest.TestCase):
    def test_zmm_add_and_masking(self):
        def setup(cpu):
            set_zmm_f32(cpu, 1, [float(i) for i in range(16)])
            set_zmm_f32(cpu, 2, [100.0] * 16)
            set_zmm_f32(cpu, 0, [999.0] * 16)
            cpu.k[1] = 0x00FF
        cpu = run([98, 241, 116, 72, 88, 194, 195], setup)
        self.assertEqual(zmm_f32(cpu, 0),
                         tuple(100.0 + i for i in range(16)))
        cpu = run([98, 241, 116, 73, 88, 194, 195], setup)   # {k1}
        self.assertEqual(zmm_f32(cpu, 0)[:8],
                         tuple(100.0 + i for i in range(8)))
        self.assertEqual(zmm_f32(cpu, 0)[8:], (999.0,) * 8)
        cpu = run([98, 241, 116, 201, 88, 194, 195], setup)  # {k1}{z}
        self.assertEqual(zmm_f32(cpu, 0)[8:], (0.0,) * 8)

    def test_extended_regs_broadcast_disp8(self):
        def setup(cpu):
            set_zmm_f32(cpu, 17, [1.0] * 16)
            set_zmm_f32(cpu, 18, [2.0] * 16)
        cpu = run([98, 161, 116, 64, 88, 194, 195], setup)
        self.assertEqual(zmm_f32(cpu, 16), (3.0,) * 16)

        def setup(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            cpu.write(base, struct.pack("<f", 5.0))
            set_zmm_f32(cpu, 1, [1.0] * 16)
        cpu = run([98, 241, 116, 88, 88, 3, 195], setup)  # {1to16}
        self.assertEqual(zmm_f32(cpu, 0), (6.0,) * 16)

        def setup(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            cpu.write(base + 64, struct.pack("<16f", *range(16)))
        cpu = run([98, 241, 124, 72, 16, 67, 1, 195], setup)
        self.assertEqual(zmm_f32(cpu, 0),
                         tuple(float(i) for i in range(16)))

    def test_compare_to_k_and_permutes(self):
        def setup(cpu):
            set_zmm_f32(cpu, 0, [float(i) for i in range(16)])
            set_zmm_f32(cpu, 1, [8.0] * 16)
        cpu = run([98, 241, 124, 72, 194, 201, 1, 195], setup)
        self.assertEqual(cpu.k[1], 0x00FF)          # vcmpps lt
        cpu = run([98, 243, 125, 72, 31, 201, 2, 195], setup)
        self.assertEqual(cpu.k[1], 0x01FF)          # vpcmpd le

        def setup(cpu):
            # vpermt2ps: indices in dest, tables src1 (low) + src2
            cpu.zmm[0] = int.from_bytes(
                struct.pack("<16I", *([31 - i for i in range(16)])),
                "little")
            set_zmm_f32(cpu, 1, [float(i) for i in range(16)])
            set_zmm_f32(cpu, 2, [100.0 + i for i in range(16)])
        cpu = run([98, 242, 117, 72, 127, 194, 195], setup)  # vpermt2ps
        self.assertEqual(zmm_f32(cpu, 0),
                         tuple(100.0 + (15 - i) for i in range(16)))

        def setup(cpu):
            cpu.zmm[0] = int.from_bytes(
                struct.pack("<16I", *([0xAAAAAAAA] * 16)), "little")
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16I", *([0xCCCCCCCC] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16I", *([0xF0F0F0F0] * 16)), "little")
        cpu = run([98, 243, 117, 72, 37, 194, 150, 195], setup)
        self.assertEqual(cpu.zmm[0],
                         int.from_bytes(struct.pack(
                             "<16I", *([0xAAAAAAAA ^ 0xCCCCCCCC
                                        ^ 0xF0F0F0F0] * 16)), "little"))

    def test_evex_fma_gather_pmov_align(self):
        def setup(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            cpu.write(base, struct.pack("<f", 3.0))
            set_zmm_f32(cpu, 0, [2.0] * 16)
            set_zmm_f32(cpu, 1, [10.0] * 16)
            cpu.k[1] = 0x000F
        cpu = run([98, 242, 117, 89, 152, 3, 195], setup)
        self.assertEqual(zmm_f32(cpu, 0)[:4], (16.0,) * 4)
        self.assertEqual(zmm_f32(cpu, 0)[4:], (2.0,) * 12)

        def setup(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            for i in range(16):
                cpu.write(base + i * 4, struct.pack("<f", float(i)))
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16i", *range(16)), "little")
            set_zmm_f32(cpu, 0, [999.0] * 16)
            cpu.k[1] = 0x5555
        cpu = run([98, 242, 125, 73, 146, 4, 139, 195], setup)
        want = tuple(float(i) if i % 2 == 0 else 999.0
                     for i in range(16))
        self.assertEqual(zmm_f32(cpu, 0), want)

        def setup(cpu):
            cpu.zmm[0] = int.from_bytes(bytes([0x80] * 64), "little")
        cpu = run([98, 242, 126, 72, 41, 200, 195], setup)  # vpmovb2m
        self.assertEqual(cpu.k[1], (1 << 64) - 1)

        def setup(cpu):
            cpu.k[1] = 0xAAAAAAAAAAAAAAAA
        cpu = run([98, 242, 126, 72, 40, 193, 195], setup)  # vpmovm2b
        self.assertEqual(cpu.zmm[0].to_bytes(64, "little"),
                         bytes([0x00, 0xFF] * 32))

        def setup(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16I", *range(16)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16I", *range(16, 32)), "little")
        cpu = run([98, 243, 117, 72, 3, 194, 3, 195], setup)  # valignd
        self.assertEqual(
            struct.unpack("<16I", cpu.zmm[0].to_bytes(64, "little")),
            tuple(range(19, 32)) + tuple(range(0, 3)))


class TestVbmiVnniBf16Scatter(unittest.TestCase):
    """VBMI/VBMI2, VNNI(+INT8), BF16, IFMA, CD, scatter and
    compress/expand.  Encodings assembled with clang integrated as
    (-march=x86-64-v4 -mavx512vbmi{,2} -mavx512vnni -mavx512bf16
    -mavx512ifma -mavx512cd -mavxvnni{,int8}); expected values are
    hand-computed from the instruction definitions."""

    def test_vnni_dot_products(self):
        def setup(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16i", *([10] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(bytes([1, 2, 3, 4] * 16),
                                        "little")
            cpu.zmm[3] = int.from_bytes(bytes([255, 1, 255, 1] * 16),
                                        "little")
        # vpdpbusd zmm1,zmm2,zmm3: 10 + (1*-1 + 2*1 + 3*-1 + 4*1)
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x50, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")), (12,) * 16)
        # vpdpbssd (VNNI-INT8, pp=F2): 10 + (-1+2-3+4) with s8*s8
        cpu = run([0x62, 0xF2, 0x6F, 0x48, 0x50, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")), (12,) * 16)
        # vpdpbuud (pp=none): 10 + (255+2+765+4)
        cpu = run([0x62, 0xF2, 0x6C, 0x48, 0x50, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")), (1036,) * 16)

        def setup_w(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16i", *([0] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<32h", *([3, -2] * 16)), "little")
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<32h", *([10, 10] * 16)), "little")
        # vpdpwssd zmm1,zmm2,zmm3: 3*10 + -2*10 = 10
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x52, 0xCB, 0xC3], setup_w)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")), (10,) * 16)

        def setup_sat(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16i", *([2**31 - 5] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(bytes([255] * 64), "little")
            cpu.zmm[3] = int.from_bytes(bytes([127] * 64), "little")
        # vpdpbusds saturates at INT32_MAX instead of wrapping
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x51, 0xCB, 0xC3], setup_sat)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")),
            (2**31 - 1,) * 16)

        def setup_bc(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            cpu.write(base, struct.pack("<I", 0x01010101))
            cpu.zmm[1] = 0
            cpu.zmm[2] = int.from_bytes(bytes([2] * 64), "little")
        # vpdpbusds zmm1,zmm2,[rbx]{1to16}: 4 * (2*1) = 8
        cpu = run([0x62, 0xF2, 0x6D, 0x58, 0x51, 0x0B, 0xC3], setup_bc)
        self.assertEqual(struct.unpack(
            "<16i", cpu.zmm[1].to_bytes(64, "little")), (8,) * 16)

        # VEX form: vpdpbssd ymm1,ymm2,ymm3 (AVX-VNNI-INT8)
        def setup_vex(cpu):
            cpu.ymm[1] = 0
            cpu.ymm[2] = int.from_bytes(bytes([1, 2, 3, 4] * 8),
                                        "little")
            cpu.ymm[3] = int.from_bytes(bytes([255, 1, 255, 1] * 8),
                                        "little")
        cpu = run([0xC4, 0xE2, 0x6F, 0x50, 0xCB, 0xC3], setup_vex)
        self.assertEqual(struct.unpack(
            "<8i", cpu.ymm[1].to_bytes(32, "little")), (2,) * 8)

    def test_bf16(self):
        def bf(v):
            return struct.unpack("<I", struct.pack("<f", v))[0] >> 16

        def setup(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16f", *([1.0] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<32H", *([bf(1.0), bf(2.0)] * 16)),
                "little")
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<32H", *([bf(3.0), bf(4.0)] * 16)),
                "little")
        # vdpbf16ps zmm1,zmm2,zmm3: 1 + 1*3 + 2*4 = 12
        cpu = run([0x62, 0xF2, 0x6E, 0x48, 0x52, 0xCB, 0xC3], setup)
        self.assertEqual(zmm_f32(cpu, 1), (12.0,) * 16)

        def setup_cvt(cpu):
            # 1.00390625 = 0x3F808000: exactly between bf16 1.0 and
            # 1.0078125, ties-to-even keeps 1.0; 1.01171875 ties up
            vals = [1.0, 2.0, -0.5, 1.00390625, 1.01171875,
                    float("inf")] + [0.0] * 10
            cpu.zmm[2] = int.from_bytes(struct.pack("<16f", *vals),
                                        "little")
        # vcvtneps2bf16 ymm1,zmm2
        cpu = run([0x62, 0xF2, 0x7E, 0x48, 0x72, 0xCA, 0xC3], setup_cvt)
        got = struct.unpack("<16H", cpu.zmm[1].to_bytes(64, "little")
                            [:32])
        self.assertEqual(got[:6], (0x3F80, 0x4000, 0xBF00, 0x3F80,
                                   0x3F82, 0x7F80))

        def setup_cvt2(cpu):
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16f", *([2.0] * 16)), "little")
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<16f", *([1.0] * 16)), "little")
        # vcvtne2ps2bf16 zmm1,zmm2,zmm3: src2 low, src1 high
        cpu = run([0x62, 0xF2, 0x6F, 0x48, 0x72, 0xCB, 0xC3],
                  setup_cvt2)
        got = struct.unpack("<32H", cpu.zmm[1].to_bytes(64, "little"))
        self.assertEqual(got, (0x3F80,) * 16 + (0x4000,) * 16)

    def test_vbmi(self):
        def setup_ms(cpu):
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<8Q", *([0x0807060504030201] * 8)),
                "little")
            cpu.zmm[3] = int.from_bytes(bytes([0, 8, 16, 60] * 16),
                                        "little")
        # vpmultishiftqb zmm1,zmm2,zmm3
        cpu = run([0x62, 0xF2, 0xED, 0x48, 0x83, 0xCB, 0xC3], setup_ms)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:4]),
                         [0x01, 0x02, 0x03, 0x00])

        def setup_bit(cpu):
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<8Q", *([0b1010] * 8)), "little")
            cpu.zmm[3] = int.from_bytes(bytes([0, 1, 2, 3] * 16),
                                        "little")
        # vpshufbitqmb k1,zmm2,zmm3
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x8F, 0xCB, 0xC3], setup_bit)
        self.assertEqual(cpu.k[1] & 0xF, 0b1010)

        def setup_pop(cpu):
            cpu.zmm[2] = int.from_bytes(bytes([0xFF, 0x0F] * 32),
                                        "little")
        # vpopcntb zmm1,zmm2 / vpopcntw zmm1,zmm2
        cpu = run([0x62, 0xF2, 0x7D, 0x48, 0x54, 0xCA, 0xC3], setup_pop)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:4]),
                         [8, 4, 8, 4])
        cpu = run([0x62, 0xF2, 0xFD, 0x48, 0x54, 0xCA, 0xC3], setup_pop)
        self.assertEqual(struct.unpack(
            "<32H", cpu.zmm[1].to_bytes(64, "little"))[:2], (12, 12))

    def test_funnel_shifts(self):
        def setup(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16I", *([0x80000000] * 16)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16I", *([0x00000001] * 16)), "little")
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<16I", *([1] * 16)), "little")
        # vpshldvd zmm1,zmm2,zmm3: dest on top, count 1
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x71, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little")), (0,) * 16)
        # vpshrdvd zmm1,zmm2,zmm3: dest below, src1 fills from top
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0x73, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little")),
            (0xC0000000,) * 16)
        # vpshldd zmm1,zmm2,zmm3,5: (1<<5)|(1>>27) with src1=1... use
        # dest overwritten: src1 zmm2=1, src2 zmm3=1 -> 32
        cpu = run([0x62, 0xF3, 0x6D, 0x48, 0x71, 0xCB, 0x05, 0xC3],
                  setup)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little")), (32,) * 16)
        # vpshrdd zmm1,zmm2,zmm3,5: (1>>5)|(1<<27)
        cpu = run([0x62, 0xF3, 0x6D, 0x48, 0x73, 0xCB, 0x05, 0xC3],
                  setup)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little")),
            (0x08000000,) * 16)

    def test_ifma_conflict(self):
        def setup(cpu):
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<8Q", *([7] * 8)), "little")
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<8Q", *([(1 << 52) - 1] * 8)), "little")
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<8Q", *([2] * 8)), "little")
        # vpmadd52luq: 7 + ((2^52-1)*2 mod 2^64); huq: 7 + 1
        cpu = run([0x62, 0xF2, 0xED, 0x48, 0xB4, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<8Q", cpu.zmm[1].to_bytes(64, "little")),
            (7 + (1 << 53) - 2,) * 8)
        cpu = run([0x62, 0xF2, 0xED, 0x48, 0xB5, 0xCB, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<8Q", cpu.zmm[1].to_bytes(64, "little")), (8,) * 8)

        def setup_c(cpu):
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<16I", 5, 3, 5, 5, *range(12)), "little")
            cpu.k[2] = 0xFFFF
        # vpconflictd zmm1{k2},zmm3
        cpu = run([0x62, 0xF2, 0x7D, 0x4A, 0xC4, 0xCB, 0xC3], setup_c)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little"))[:4],
            (0, 0, 1, 0b101))

    def test_scatter(self):
        def setup(cpu):
            cpu.reg["rax"] = cpu.load_addr + 0x8000
            cpu.k[3] = 0b101
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16i", 0, 1, 2, *range(13)), "little")
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16I", 111, 222, 333, *range(13)),
                "little")
        # vpscatterdd [rax+zmm2*4]{k3},zmm1 (lane 1 masked off)
        cpu = run([0x62, 0xF2, 0x7D, 0x4B, 0xA0, 0x0C, 0x90, 0xC3],
                  setup)
        base = cpu.load_addr + 0x8000
        self.assertEqual([struct.unpack(
            "<I", cpu.read(base + i * 4, 4))[0] for i in range(3)],
            [111, 0, 333])

        def setup_q(cpu):
            cpu.reg["rax"] = cpu.load_addr + 0x8000
            cpu.k[3] = 0b11
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<8q", 1, 0, *range(6)), "little")
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<8Q", 0xAA, 0xBB, *range(6)), "little")
        # vpscatterqq [rax+zmm2*8]{k3},zmm1
        cpu = run([0x62, 0xF2, 0xFD, 0x4B, 0xA1, 0x0C, 0xD0, 0xC3],
                  setup_q)
        base = cpu.load_addr + 0x8000
        self.assertEqual([struct.unpack(
            "<Q", cpu.read(base + i * 8, 8))[0] for i in range(2)],
            [0xBB, 0xAA])

    def test_compress_expand(self):
        def setup(cpu):
            cpu.zmm[3] = int.from_bytes(bytes(range(64)), "little")
            cpu.k[2] = 0xAAAAAAAAAAAAAAAA
            cpu.reg["rax"] = cpu.load_addr + 0x8000
        # vpcompressb zmm1{k2},zmm3
        cpu = run([0x62, 0xF2, 0x7D, 0x4A, 0x63, 0xD9, 0xC3], setup)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:8]),
                         [1, 3, 5, 7, 9, 11, 13, 15])
        self.assertEqual(cpu.zmm[1].to_bytes(64, "little")[32:],
                         bytes(32))
        # vpcompressb [rax]{k2},zmm3 (store form, 32 bytes written)
        cpu = run([0x62, 0xF2, 0x7D, 0x4A, 0x63, 0x18, 0xC3], setup)
        base = cpu.load_addr + 0x8000
        self.assertEqual(list(cpu.read(base, 8)),
                         [1, 3, 5, 7, 9, 11, 13, 15])
        # vpexpandb zmm1{k2}{z},zmm3
        cpu = run([0x62, 0xF2, 0x7D, 0xCA, 0x62, 0xCB, 0xC3], setup)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:8]),
                         [0, 0, 0, 1, 0, 2, 0, 3])
        # vcompressps zmm1{k2},zmm3 with k2 = 0b1010...
        cpu = run([0x62, 0xF2, 0x7D, 0x4A, 0x8A, 0xD9, 0xC3], setup)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little"))[:4],
            (0x07060504, 0x0F0E0D0C, 0x17161514, 0x1F1E1D1C))

        def setup_exp(cpu):
            base = cpu.load_addr + 0x8000
            cpu.reg["rbx"] = base
            cpu.write(base, struct.pack("<4I", 10, 20, 30, 40))
            cpu.k[2] = 0b10101010
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16I", *([999] * 16)), "little")
        # vexpandps zmm1{k2}{z},[rbx] -- only masked elements read
        cpu = run([0x62, 0xF2, 0x7D, 0xCA, 0x88, 0x0B, 0xC3],
                  setup_exp)
        self.assertEqual(struct.unpack(
            "<16I", cpu.zmm[1].to_bytes(64, "little"))[:8],
            (0, 10, 0, 20, 0, 30, 0, 40))

    def test_pmov_down_convert_direction_and_saturation(self):
        def setup(cpu):
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16i", *range(16)), "little")
            cpu.zmm[1] = int.from_bytes(
                struct.pack("<16i", *([100 + i for i in range(16)])),
                "little")
        # vpmovdb xmm1,zmm2: reg field is the source, rm the dest
        cpu = run([0x62, 0xF2, 0x7E, 0x48, 0x31, 0xD1, 0xC3], setup)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:16]),
                         list(range(16)))

        def setup_sat(cpu):
            cpu.zmm[2] = int.from_bytes(
                struct.pack("<16i", -5, 300, 100, *([0] * 13)),
                "little")
        # vpmovusdb xmm1,zmm2 / vpmovsdb xmm1,zmm2
        cpu = run([0x62, 0xF2, 0x7E, 0x48, 0x11, 0xD1, 0xC3],
                  setup_sat)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:3]),
                         [0, 255, 100])
        cpu = run([0x62, 0xF2, 0x7E, 0x48, 0x21, 0xD1, 0xC3],
                  setup_sat)
        self.assertEqual(list(cpu.zmm[1].to_bytes(64, "little")[:3]),
                         [0xFB, 127, 100])


class TestRipRelativeImmediate(unittest.TestCase):
    def test_mov_and_cmp_imm_rip_relative(self):
        # movl $0x7b,0x100(%rip); cmpl $0x7b,0x100(%rip); sete %al; ret
        code = [199, 5, 0, 1, 0, 0, 123, 0, 0, 0,
                131, 61, 0xF9, 0, 0, 0, 123,
                0x0F, 0x94, 0xC0, 0xC3]
        cpu = run(code)
        self.assertEqual(cpu.reg["rax"] & 0xFF, 1)
        target = cpu.load_addr + 10 + 0x100
        self.assertEqual(
            struct.unpack("<i", cpu.read(target, 4))[0], 0x7B)


def h_bits(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


def h_val(bits):
    return struct.unpack("<e", (bits & 0xFFFF).to_bytes(2, "little"))[0]


def pack_h(vals):
    out = 0
    for i, v in enumerate(vals):
        out |= (v & 0xFFFF) << (16 * i)
    return out


def lanes_h(val, count):
    return [(val >> (16 * i)) & 0xFFFF for i in range(count)]


class TestGFNI(unittest.TestCase):
    # Expected values below were produced by executing the same
    # operations natively on a GFNI+AVX-512 host CPU (intrinsics),
    # not derived from the interpreter's own GF code.
    A = bytes([0, 1, 2, 3, 0x57, 0x83, 0xFF, 0x53,
               0xCA, 1, 2, 3, 9, 0x0B, 0x0D, 0x0E])
    B = bytes([2, 2, 2, 2, 0x83, 0x57, 2, 0xCA,
               0x53, 1, 2, 3, 9, 0x0B, 0x0D, 0x0E])
    MUL = bytes([0, 2, 4, 6, 0xC1, 0xC1, 0xE5, 1,
                 1, 1, 4, 5, 0x41, 0x45, 0x51, 0x54])

    def test_mulb_legacy_vex_evex(self):
        def setup(cpu):
            cpu.xmm[1] = int.from_bytes(self.A, "little")
            cpu.xmm[3] = int.from_bytes(self.B, "little")
        # legacy gf2p8mulb xmm1, xmm3 (dest is also src1)
        cpu = run([0x66, 0x0F, 0x38, 0xCF, 0xCB, 0xC3], setup)
        self.assertEqual(cpu.xmm[1].to_bytes(16, "little"), self.MUL)
        # VEX vgf2p8mulb ymm1, ymm2, ymm3
        def setup2(cpu):
            cpu.ymm[2] = int.from_bytes(self.A * 2, "little")
            cpu.ymm[3] = int.from_bytes(self.B * 2, "little")
        cpu = run([0xC4, 0xE2, 0x6D, 0xCF, 0xCB, 0xC3], setup2)
        self.assertEqual(cpu.ymm[1].to_bytes(32, "little"),
                         self.MUL * 2)
        # EVEX vgf2p8mulb zmm1, zmm2, zmm3
        def setup3(cpu):
            cpu.zmm[2] = int.from_bytes(self.A * 4, "little")
            cpu.zmm[3] = int.from_bytes(self.B * 4, "little")
        cpu = run([0x62, 0xF2, 0x6D, 0x48, 0xCF, 0xCB, 0xC3], setup3)
        self.assertEqual(cpu.zmm[1].to_bytes(64, "little"),
                         self.MUL * 4)
        # EVEX masked zeroing vgf2p8mulb zmm1{k2}{z}, zmm2, zmm3
        def setup4(cpu):
            setup3(cpu)
            cpu.k[2] = 0b101
        cpu = run([0x62, 0xF2, 0x6D, 0xCA, 0xCF, 0xCB, 0xC3], setup4)
        got = cpu.zmm[1].to_bytes(64, "little")
        self.assertEqual(got[0], self.MUL[0])
        self.assertEqual(got[1], 0)
        self.assertEqual(got[2], self.MUL[2])
        self.assertEqual(got[3], 0)

    def test_affine_and_inverse(self):
        inb = bytes([1, 2, 0x80, 0xFF, 0x53, 0, 1, 2] + [0] * 8)
        # identity-ish matrix qword bytes 01 02 04 .. 80: output is
        # the bit-reversed input (native-verified)
        mat = bytes([1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80] + [0] * 8)
        def setup(cpu):
            cpu.xmm[1] = int.from_bytes(inb, "little")
            cpu.xmm[3] = int.from_bytes(mat, "little")
        cpu = run([0x66, 0x0F, 0x3A, 0xCE, 0xCB, 0x00, 0xC3], setup)
        self.assertEqual(cpu.xmm[1].to_bytes(16, "little")[:8],
                         bytes([0x80, 0x40, 1, 0xFF, 0xCA, 0,
                                0x80, 0x40]))
        cpu = run([0x66, 0x0F, 0x3A, 0xCE, 0xCB, 0x63, 0xC3], setup)
        self.assertEqual(cpu.xmm[1].to_bytes(16, "little")[:8],
                         bytes([0xE3, 0x23, 0x62, 0x9C, 0xA9, 0x63,
                                0xE3, 0x23]))
        # affineinv: GF inverse first, then the same affine map
        cpu = run([0x66, 0x0F, 0x3A, 0xCF, 0xCB, 0x00, 0xC3], setup)
        self.assertEqual(cpu.xmm[1].to_bytes(16, "little")[:8],
                         bytes([0x80, 0xB1, 0xC1, 0x38, 0x53, 0,
                                0x80, 0xB1]))
        # VEX ymm affine with imm 0x42, matrix in both qwords
        def setup2(cpu):
            cpu.ymm[2] = int.from_bytes(inb * 2, "little")
            cpu.ymm[3] = int.from_bytes(mat * 2, "little")
        cpu = run([0xC4, 0xE3, 0xED, 0xCE, 0xCB, 0x42, 0xC3], setup2)
        lane = cpu.ymm[1].to_bytes(32, "little")
        self.assertEqual(lane[0], 0x80 ^ 0x42)
        self.assertEqual(lane[16], 0x80 ^ 0x42)

    def test_affine_evex_broadcast(self):
        # vgf2p8affineqb zmm1, zmm2, qword [rax]{1to8}, 0x63
        addr = 0x10000 + 0x8000
        def setup(cpu):
            cpu.reg["rax"] = addr
            cpu.write(addr, (0x0102040810204080).to_bytes(8, "little"))
            cpu.zmm[2] = int.from_bytes(bytes([0x53] * 64), "little")
        cpu = run([0x62, 0xF3, 0xED, 0x58, 0xCE, 0x08, 0x63, 0xC3],
                  setup)
        self.assertEqual(cpu.zmm[1].to_bytes(64, "little"),
                         bytes([0x30] * 64))


class TestFP16(unittest.TestCase):
    def test_packed_arith(self):
        a = [1.5, -2.0, 0.1, 100.0, 0.0, -0.0, 65504.0, 6.1e-5]
        b = [2.25, 0.5, 0.2, -3.0, 5.0, 5.0, 2.0, 2.0]
        def setup(cpu):
            cpu.zmm[2] = pack_h([h_bits(x) for x in a] * 4)
            cpu.zmm[3] = pack_h([h_bits(x) for x in b] * 4)
        # vaddph / vmulph / vdivph / vminph / vmaxph zmm1,zmm2,zmm3
        for op, fn in ((0x58, lambda x, y: x + y),
                       (0x59, lambda x, y: x * y),
                       (0x5E, lambda x, y: x / y),
                       (0x5D, min), (0x5F, max)):
            cpu = run([0x62, 0xF5, 0x6C, 0x48, op, 0xCB, 0xC3], setup)
            got = [h_val(v) for v in lanes_h(cpu.zmm[1], 8)]
            want = []
            for x, y in zip(a, b):
                r = fn(h_val(h_bits(x)), h_val(h_bits(y)))
                want.append(h_val(h_bits(r)) if abs(r) < 65520
                            else float("inf"))
            self.assertEqual(got, want, hex(op))
        # vsqrtph zmm1, zmm3 (b lanes: sqrt of negatives -> NaN)
        cpu = run([0x62, 0xF5, 0x7C, 0x48, 0x51, 0xCB, 0xC3], setup)
        got = lanes_h(cpu.zmm[1], 8)
        self.assertEqual(h_val(got[0]), 1.5)
        self.assertTrue(math.isnan(h_val(got[3])))

    def test_scalar_and_special_values(self):
        def setup(cpu):
            cpu.xmm[2] = pack_h([h_bits(1.5), h_bits(9.0)])
            cpu.xmm[3] = pack_h([h_bits(2.25), h_bits(9.0)])
        # vaddsh xmm1, xmm2, xmm3: low lane adds, upper from src1
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x58, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.xmm[1], 2),
                         [h_bits(3.75), h_bits(9.0)])
        # NaN propagation (quieted), inf - inf, 0/0, div by zero
        cases = [
            (0x58, 0x7D00, h_bits(1.0), 0x7F00),   # SNaN quieted
            (0x5C, 0x7C00, 0x7C00, 0x7E00),        # inf - inf
            (0x5E, 0x0000, 0x0000, 0x7E00),        # 0/0
            (0x5E, h_bits(1.0), 0x8000, 0xFC00),   # 1/-0
            (0x59, 0x0000, 0x7C00, 0x7E00),        # 0*inf
            (0x58, 0x8000, 0x8000, 0x8000),        # -0 + -0
            (0x58, 0x8000, 0x0000, 0x0000),        # -0 + +0
            (0x5D, h_bits(1.0), 0x7E00, 0x7E00),   # min NaN -> src2
        ]
        for op, av, bv, want in cases:
            def setup2(cpu, av=av, bv=bv):
                cpu.xmm[2] = av
                cpu.xmm[3] = bv
            cpu = run([0x62, 0xF5, 0x6E, 0x08, op, 0xCB, 0xC3], setup2)
            self.assertEqual(cpu.xmm[1] & 0xFFFF, want, hex(op))
        # subnormal result: min subnormal * 0.5 rounds to zero (RNE
        # tie to even), * 1.5 rounds to 2 quanta
        def setup3(cpu):
            cpu.xmm[2] = 0x0001
            cpu.xmm[3] = h_bits(0.5)
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x59, 0xCB, 0xC3], setup3)
        self.assertEqual(cpu.xmm[1] & 0xFFFF, 0)
        def setup4(cpu):
            cpu.xmm[2] = 0x0001
            cpu.xmm[3] = h_bits(1.5)
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x59, 0xCB, 0xC3], setup4)
        self.assertEqual(cpu.xmm[1] & 0xFFFF, 2)

    def test_masking_broadcast_disp8(self):
        def setup(cpu):
            cpu.zmm[1] = pack_h([h_bits(9.0)] * 32)
            cpu.zmm[2] = pack_h([h_bits(1.0)] * 32)
            cpu.zmm[3] = pack_h([h_bits(2.0)] * 32)
            cpu.k[2] = 0b101
        # vaddph zmm1{k2}{z}, zmm2, zmm3
        cpu = run([0x62, 0xF5, 0x6C, 0xCA, 0x58, 0xCB, 0xC3], setup)
        got = lanes_h(cpu.zmm[1], 4)
        self.assertEqual(got, [h_bits(3.0), 0, h_bits(3.0), 0])
        # vaddph zmm1, zmm2, word [rax]{1to32}; disp8 form [rax+2]
        addr = 0x10000 + 0x8000
        def setup2(cpu):
            cpu.reg["rax"] = addr
            cpu.write(addr, struct.pack("<H", h_bits(0.25)))
            cpu.zmm[2] = pack_h([h_bits(1.0)] * 32)
        cpu = run([0x62, 0xF5, 0x6C, 0x58, 0x58, 0x08, 0xC3], setup2)
        self.assertEqual(lanes_h(cpu.zmm[1], 32),
                         [h_bits(1.25)] * 32)
        # vaddsh xmm1, xmm2, word [rax] (scalar memory operand)
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x58, 0x08, 0xC3], setup2)
        self.assertEqual(cpu.xmm[1] & 0xFFFF, h_bits(1.25))
        # RN-SAE packed and scalar forms execute
        cpu = run([0x62, 0xF5, 0x6C, 0x18, 0x58, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(3.0), h_bits(3.0)])
        cpu = run([0x62, 0xF5, 0x6E, 0x18, 0x58, 0xCB, 0xC3], setup)
        self.assertEqual(cpu.xmm[1] & 0xFFFF, h_bits(3.0))

    def test_fma_cmp_comish(self):
        def setup(cpu):
            cpu.zmm[1] = pack_h([h_bits(0.5)] * 32)
            cpu.zmm[2] = pack_h([h_bits(2.0)] * 32)
            cpu.zmm[3] = pack_h([h_bits(3.0)] * 32)
        # vfmadd132ph: dest*src2 + src1 = 0.5*3+2
        cpu = run([0x62, 0xF6, 0x6D, 0x48, 0x98, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 1), [h_bits(3.5)])
        # vfmadd213ph: src1*dest + src2 = 2*0.5+3
        cpu = run([0x62, 0xF6, 0x6D, 0x48, 0xA8, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 1), [h_bits(4.0)])
        # vfmadd231ph: src1*src2 + dest = 2*3+0.5
        cpu = run([0x62, 0xF6, 0x6D, 0x48, 0xB8, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 1), [h_bits(6.5)])
        # vfmaddsub132ph: even lanes sub, odd add
        cpu = run([0x62, 0xF6, 0x6D, 0x48, 0x96, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(-0.5), h_bits(3.5)])
        # vcmpph k1, zmm2, zmm3, 1 (lt): 2 < 3 all lanes
        cpu = run([0x62, 0xF3, 0x6C, 0x48, 0xC2, 0xCB, 0x01, 0xC3],
                  setup)
        self.assertEqual(cpu.k[1], 0xFFFFFFFF)
        # vucomish xmm1, xmm3 with 0.5 vs 3.0 -> CF=1, ZF=PF=0
        cpu = run([0x62, 0xF5, 0x7C, 0x08, 0x2E, 0xCB, 0xC3], setup)
        self.assertTrue(cpu.cf)
        self.assertFalse(cpu.zf or cpu.pf)

    def test_converts(self):
        def setup(cpu):
            cpu.ymm[3] = pack_h([h_bits(float(i)) for i in range(16)])
        # vcvtph2psx zmm1, ymm3
        cpu = run([0x62, 0xF6, 0x7D, 0x48, 0x13, 0xCB, 0xC3], setup)
        got = struct.unpack("<16f", cpu.zmm[1].to_bytes(64, "little"))
        self.assertEqual(got, tuple(float(i) for i in range(16)))
        # vcvtps2phx ymm1, zmm3 (src f32 lanes from zmm3 bit pattern
        # is not meaningful; set f32 source instead)
        def setup2(cpu):
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<16f", *[i * 0.5 for i in range(16)]),
                "little")
        cpu = run([0x62, 0xF5, 0x7D, 0x48, 0x1D, 0xCB, 0xC3], setup2)
        self.assertEqual(lanes_h(cpu.ymm[1], 16),
                         [h_bits(i * 0.5) for i in range(16)])
        # vcvtph2dq zmm1, ymm3 / vcvttph2dq (1.5->2 round, ->1 trunc)
        def setup3(cpu):
            cpu.ymm[3] = pack_h([h_bits(1.5), h_bits(-2.5)] * 8)
        cpu = run([0x62, 0xF5, 0x7D, 0x48, 0x5B, 0xCB, 0xC3], setup3)
        self.assertEqual(struct.unpack(
            "<4i", (cpu.zmm[1] & ((1 << 128) - 1)).to_bytes(16,
                                                            "little")),
            (2, -2, 2, -2))
        cpu = run([0x62, 0xF5, 0x7E, 0x48, 0x5B, 0xCB, 0xC3], setup3)
        self.assertEqual(struct.unpack(
            "<4i", (cpu.zmm[1] & ((1 << 128) - 1)).to_bytes(16,
                                                            "little")),
            (1, -2, 1, -2))
        # vcvtdq2ph ymm1, zmm3
        def setup4(cpu):
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<16i", *range(16)), "little")
        cpu = run([0x62, 0xF5, 0x7C, 0x48, 0x5B, 0xCB, 0xC3], setup4)
        self.assertEqual(lanes_h(cpu.ymm[1], 16),
                         [h_bits(float(i)) for i in range(16)])
        # vcvtph2w / vcvtph2uw / vcvtw2ph zmm forms
        def setup5(cpu):
            cpu.zmm[3] = pack_h([h_bits(3.5), h_bits(-1.5)] * 16)
        cpu = run([0x62, 0xF5, 0x7D, 0x48, 0x7D, 0xCB, 0xC3], setup5)
        self.assertEqual(lanes_h(cpu.zmm[1], 2), [4, 0xFFFE])
        cpu = run([0x62, 0xF5, 0x7C, 0x48, 0x7D, 0xCB, 0xC3], setup5)
        self.assertEqual(lanes_h(cpu.zmm[1], 2), [4, 0x8000])
        def setup6(cpu):
            cpu.zmm[3] = pack_h([3, 0xFFFE] * 16)
        cpu = run([0x62, 0xF5, 0x7E, 0x48, 0x7D, 0xCB, 0xC3], setup6)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(3.0), h_bits(-2.0)])
        # vcvtph2pd zmm1, xmm3 / vcvtpd2ph xmm1, zmm3
        def setup7(cpu):
            cpu.xmm[3] = pack_h([h_bits(1.5)] * 8)
        cpu = run([0x62, 0xF5, 0x7C, 0x48, 0x5A, 0xCB, 0xC3], setup7)
        self.assertEqual(struct.unpack(
            "<8d", cpu.zmm[1].to_bytes(64, "little")), (1.5,) * 8)
        def setup8(cpu):
            cpu.zmm[3] = int.from_bytes(
                struct.pack("<8d", *[2.5] * 8), "little")
        cpu = run([0x62, 0xF5, 0xFD, 0x48, 0x5A, 0xCB, 0xC3], setup8)
        self.assertEqual(lanes_h(cpu.xmm[1], 8), [h_bits(2.5)] * 8)

    def test_scalar_converts_and_moves(self):
        def setup(cpu):
            cpu.xmm[2] = pack_h([h_bits(9.0), h_bits(8.0)])
            cpu.xmm[3] = pack_h([h_bits(2.5)])
            cpu.reg["rax"] = 1000
        # vcvtsh2si eax, xmm3 ; vcvtsh2usi eax, xmm3
        cpu = run([0x62, 0xF5, 0x7E, 0x08, 0x2D, 0xC3, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"], 2)
        cpu = run([0x62, 0xF5, 0x7E, 0x08, 0x79, 0xC3, 0xC3], setup)
        self.assertEqual(cpu.reg["rax"], 2)
        # vcvtsi2sh xmm1, xmm2, eax
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x2A, 0xC8, 0xC3], setup)
        self.assertEqual(cpu.xmm[1] & 0xFFFF,
                         h_bits(1000.0))
        self.assertEqual(lanes_h(cpu.xmm[1], 2)[1], h_bits(8.0))
        # vcvtss2sh / vcvtsh2ss
        def setup2(cpu):
            cpu.xmm[2] = pack_h([h_bits(9.0)])
            cpu.xmm[3] = struct.unpack(
                "<I", struct.pack("<f", 1.25))[0]
        cpu = run([0x62, 0xF5, 0x6C, 0x08, 0x1D, 0xCB, 0xC3], setup2)
        self.assertEqual(cpu.xmm[1] & 0xFFFF, h_bits(1.25))
        def setup3(cpu):
            cpu.xmm[2] = 0
            cpu.xmm[3] = h_bits(1.25)
        cpu = run([0x62, 0xF6, 0x6C, 0x08, 0x13, 0xCB, 0xC3], setup3)
        self.assertEqual(cpu.xmm[1] & 0xFFFFFFFF,
                         struct.unpack("<I", struct.pack("<f", 1.25))[0])
        # vmovsh xmm1, xmm2, xmm3 (merge) and vmovw forms
        cpu = run([0x62, 0xF5, 0x6E, 0x08, 0x10, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.xmm[1], 2),
                         [h_bits(2.5), h_bits(8.0)])
        cpu = run([0x62, 0xF5, 0x7D, 0x08, 0x6E, 0xC8, 0xC3], setup)
        self.assertEqual(cpu.xmm[1], 1000)
        def setup4(cpu):
            cpu.xmm[1] = 0xBEEF
        cpu = run([0x62, 0xF5, 0x7D, 0x08, 0x7E, 0xC8, 0xC3], setup4)
        self.assertEqual(cpu.reg["rax"], 0xBEEF)
        cpu = run([0x62, 0xF5, 0x7E, 0x08, 0x6E, 0xCB, 0xC3], setup)
        self.assertEqual(cpu.xmm[1], h_bits(2.5))

    def test_rcp_getexp_scalef_rndscale_fpclass(self):
        def setup(cpu):
            cpu.zmm[2] = pack_h([h_bits(3.0)] * 32)
            cpu.zmm[3] = pack_h([h_bits(4.0), h_bits(2.0),
                                 h_bits(0.5), h_bits(-1.0)] * 8)
        # vrcpph zmm1, zmm3: exact-rounded reciprocal
        cpu = run([0x62, 0xF6, 0x7D, 0x48, 0x4C, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(0.25), h_bits(0.5)])
        # vrsqrtph zmm1, zmm3
        cpu = run([0x62, 0xF6, 0x7D, 0x48, 0x4E, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(0.5), h_bits(1 / math.sqrt(2))])
        # vgetexpph zmm1, zmm3: 4->2, 2->1, 0.5->-1, -1->0
        cpu = run([0x62, 0xF6, 0x7D, 0x48, 0x42, 0xCB, 0xC3], setup)
        self.assertEqual([h_val(v) for v in lanes_h(cpu.zmm[1], 4)],
                         [2.0, 1.0, -1.0, 0.0])
        # vscalefph zmm1, zmm2, zmm3: 3 * 2^floor(b)
        cpu = run([0x62, 0xF6, 0x6D, 0x48, 0x2C, 0xCB, 0xC3], setup)
        self.assertEqual([h_val(v) for v in lanes_h(cpu.zmm[1], 4)],
                         [48.0, 12.0, 3.0, 1.5])
        # vrndscaleph zmm1, zmm3, 0x00 (round to integer, RN)
        def setup2(cpu):
            cpu.zmm[3] = pack_h([h_bits(2.5), h_bits(3.5),
                                 h_bits(-2.5), h_bits(0.25)] * 8)
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x08, 0xCB, 0x00, 0xC3],
                  setup2)
        self.assertEqual([h_val(v) for v in lanes_h(cpu.zmm[1], 4)],
                         [2.0, 4.0, -2.0, 0.0])
        # vfpclassph k1, zmm3, 0x40 (negative finite)
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x66, 0xCB, 0x40, 0xC3],
                  setup)
        self.assertEqual(cpu.k[1] & 0xF, 0b1000)

    def test_complex_getmant_reduce(self):
        # (1+2i)*(3+4i) = -5+10i; conjugate (1+2i)*(3-4i) = 11+2i
        def setup(cpu):
            cpu.zmm[1] = pack_h([h_bits(10.0), h_bits(20.0)] * 16)
            cpu.zmm[2] = pack_h([h_bits(1.0), h_bits(2.0)] * 16)
            cpu.zmm[3] = pack_h([h_bits(3.0), h_bits(4.0)] * 16)
        # vfmaddcph zmm1, zmm2, zmm3: acc (10,20) + (-5,10)
        cpu = run([0x62, 0xF6, 0x6E, 0x48, 0x56, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(5.0), h_bits(30.0)])
        # vfcmaddcph: acc + (11,2)
        cpu = run([0x62, 0xF6, 0x6F, 0x48, 0x56, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(21.0), h_bits(22.0)])
        # vfmulcph / vfcmulcph (no accumulate)
        cpu = run([0x62, 0xF6, 0x6E, 0x48, 0xD6, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(-5.0), h_bits(10.0)])
        cpu = run([0x62, 0xF6, 0x6F, 0x48, 0xD6, 0xCB, 0xC3], setup)
        self.assertEqual(lanes_h(cpu.zmm[1], 2),
                         [h_bits(11.0), h_bits(2.0)])
        # scalar vfmaddcsh xmm1, xmm2, xmm3: low pair computed,
        # bits 127:32 from src1
        def setup_s(cpu):
            cpu.xmm[1] = pack_h([h_bits(10.0), h_bits(20.0),
                                 h_bits(7.0), h_bits(8.0)])
            cpu.xmm[2] = pack_h([h_bits(1.0), h_bits(2.0),
                                 h_bits(7.0), h_bits(8.0)])
            cpu.xmm[3] = pack_h([h_bits(3.0), h_bits(4.0)])
        cpu = run([0x62, 0xF6, 0x6E, 0x08, 0x57, 0xCB, 0xC3], setup_s)
        self.assertEqual(lanes_h(cpu.xmm[1], 4),
                         [h_bits(5.0), h_bits(30.0),
                          h_bits(7.0), h_bits(8.0)])
        # vgetmantph zmm1, zmm3, imm: intervals and sign control.
        # src lanes: -6, 6, +inf, -0, 3, 0.75, subnormal, SNaN
        def setup_g(cpu):
            cpu.zmm[3] = pack_h([h_bits(-6.0), h_bits(6.0), 0x7C00,
                                 0x8000, h_bits(3.0), h_bits(0.75),
                                 0x0001, 0x7D00] * 4)
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x26, 0xCB, 0x00, 0xC3],
                  setup_g)
        self.assertEqual(lanes_h(cpu.zmm[1], 8),
                         [h_bits(-1.5), h_bits(1.5), h_bits(1.0),
                          h_bits(-1.0), h_bits(1.5), h_bits(1.5),
                          h_bits(1.0), 0x7F00])
        # imm 0x01: [1/2,2) -- 3 (odd exponent) -> 0.75
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x26, 0xCB, 0x01, 0xC3],
                  setup_g)
        self.assertEqual(lanes_h(cpu.zmm[1], 6)[4], h_bits(0.75))
        # imm 0x08: negative finite -> QNaN indefinite, -0 -> -1
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x26, 0xCB, 0x08, 0xC3],
                  setup_g)
        got = lanes_h(cpu.zmm[1], 4)
        self.assertEqual(got[0], 0x7E00)
        self.assertEqual(got[3], h_bits(-1.0))
        # vreduceph zmm1, zmm3, imm: M=1 RN: 2.25 -> 0.25;
        # +/-inf -> +0; RD exact zero -> -0
        def setup_r(cpu):
            cpu.zmm[3] = pack_h([h_bits(2.25), h_bits(-2.25),
                                 0x7C00, 0xFC00, h_bits(0.0),
                                 h_bits(100.5), h_bits(0.4),
                                 h_bits(-0.4)] * 4)
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x56, 0xCB, 0x10, 0xC3],
                  setup_r)
        got = lanes_h(cpu.zmm[1], 8)
        self.assertEqual(got[:4], [h_bits(0.25), h_bits(-0.25), 0, 0])
        # imm 0x01 (M=0, round down): -2.25 -> 0.75, +0 -> -0
        cpu = run([0x62, 0xF3, 0x7C, 0x48, 0x56, 0xCB, 0x01, 0xC3],
                  setup_r)
        got = lanes_h(cpu.zmm[1], 8)
        self.assertEqual(got[1], h_bits(0.75))
        self.assertEqual(got[4], 0x8000)
        # scalar vreducesh / vgetmantsh xmm1, xmm2, xmm3, imm
        def setup_rs(cpu):
            cpu.xmm[2] = pack_h([h_bits(9.0), h_bits(8.0)])
            cpu.xmm[3] = pack_h([h_bits(2.25)])
        cpu = run([0x62, 0xF3, 0x6C, 0x08, 0x57, 0xCB, 0x10, 0xC3],
                  setup_rs)
        self.assertEqual(lanes_h(cpu.xmm[1], 2),
                         [h_bits(0.25), h_bits(8.0)])
        cpu = run([0x62, 0xF3, 0x6C, 0x08, 0x27, 0xCB, 0x00, 0xC3],
                  setup_rs)
        self.assertEqual(lanes_h(cpu.xmm[1], 2),
                         [h_bits(1.125), h_bits(8.0)])


class TestInventory(unittest.TestCase):
    def test_supported_inventory(self):
        print(f"\nx86_min supported groups: {len(SUPPORTED)}")
        self.assertGreaterEqual(len(SUPPORTED), 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
