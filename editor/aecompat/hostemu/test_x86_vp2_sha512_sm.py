"""VP2INTERSECT / SHA512 / SM3 / SM4 residuals.

VP2INTERSECT vectors are host-measured on an AVX512-VP2INTERSECT
machine (AMD Zen 5); SHA512/SM3/SM4 have no host support here, so
they are validated end-to-end against the published algorithms:
a full SHA-512 compression vs hashlib, a full SM3 compression vs
the GB/T 32905 "abc" digest, message-schedule steps vs the
recurrences, and a full SM4 key expansion + encryption vs the
GB/T 32907 test vector.  CPUID must advertise exactly these.
Run: python3 -m unittest test_x86_vp2_sha512_sm
"""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from x86_min import X86Min, UnsupportedOpcode

DATA = 0x20000
MASK64 = (1 << 64) - 1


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


def run(asm, setup=None):
    cpu = X86Min()
    cpu.map_region(DATA, bytes(16384), "rwx")
    cpu.load(assemble(asm + "\n ret"))
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def run_bytes(code, setup=None):
    cpu = X86Min()
    cpu.map_region(DATA, bytes(16384), "rwx")
    cpu.load(code + b"\xc3")
    if setup:
        setup(cpu)
    cpu.run()
    return cpu


def set_zmm(cpu, i, raw):
    cpu.zmm[i] = int.from_bytes(raw.ljust(64, b"\0")[:64], "little")


def lanes(cpu, i, lane_bits, count):
    v = cpu.zmm[i]
    mask = (1 << lane_bits) - 1
    return [(v >> (j * lane_bits)) & mask for j in range(count)]


def rol32(x, n):
    n &= 31
    return ((x << n) | (x >> ((32 - n) & 31))) & 0xFFFFFFFF


def rotr64(x, n):
    return ((x >> n) | (x << (64 - n))) & MASK64


class TestVp2Intersect(unittest.TestCase):
    def test_host_vectors(self):
        # host-measured (Zen 5): a[i]=i*7%11, b[i]=i*5%11 dwords;
        # a8[i]=i*3%7, b8[i]=i*2%7 qwords
        a = [i * 7 % 11 for i in range(16)]
        b = [i * 5 % 11 for i in range(16)]
        a8 = [i * 3 % 7 for i in range(8)]
        b8 = [i * 2 % 7 for i in range(8)]

        def setup(cpu):
            set_zmm(cpu, 3, struct.pack("<16I", *a))
            set_zmm(cpu, 4, struct.pack("<16I", *b))
            set_zmm(cpu, 5, struct.pack("<8Q", *a8))
            set_zmm(cpu, 6, struct.pack("<8Q", *b8))
        cpu = run("vp2intersectd k0, zmm3, zmm4\n"
                  "vp2intersectq k2, ymm5, ymm6\n"
                  "vp2intersectd k4, xmm3, xmm4", setup)
        self.assertEqual((cpu.k[0], cpu.k[1]), (0xFFFF, 0xFFFF))
        self.assertEqual((cpu.k[2], cpu.k[3]), (0x0D, 0x0B))
        self.assertEqual((cpu.k[4], cpu.k[5]), (0x09, 0x05))

    def test_pair_memory_broadcast(self):
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 3, struct.pack("<16I", *range(16)))
            cpu.write(DATA, struct.pack("<16I", 3, 3, 7, 100,
                                        *range(200, 212)))
            cpu.write(DATA + 64, struct.pack("<I", 5))
            cpu.k[0] = cpu.k[1] = (1 << 64) - 1   # must be cleared
        # k1 encoding names the k0/k1 pair; broadcast dword 5 at
        # disp8-scaled [rbx+64] matches only src1 element 5, and
        # every broadcast src2 element matches
        cpu = run("vp2intersectd k1, zmm3, zmmword ptr [rbx]\n"
                  "vp2intersectd k2, zmm3, dword ptr [rbx+64]{1to16}",
                  setup)
        self.assertEqual((cpu.k[0], cpu.k[1]), (0x88, 0x07))
        self.assertEqual((cpu.k[2], cpu.k[3]), (0x20, 0xFFFF))

    def test_aaa_z_and_high_k_rejected(self):
        # vp2intersectd k0, zmm3, zmm4 = 62 f2 67 48 68 dc;
        # flip aaa to 1, then z to 1: both #UD on hardware
        for p2 in (0x49, 0xC8):
            with self.assertRaises(UnsupportedOpcode):
                run_bytes(bytes([0x62, 0xF2, 0x67, p2, 0x68, 0xDC]))


class TestSha512(unittest.TestCase):
    K = [
        0x428a2f98d728ae22, 0x7137449123ef65cd, 0xb5c0fbcfec4d3b2f,
        0xe9b5dba58189dbbc, 0x3956c25bf348b538, 0x59f111f1b605d019,
        0x923f82a4af194f9b, 0xab1c5ed5da6d8118, 0xd807aa98a3030242,
        0x12835b0145706fbe, 0x243185be4ee4b28c, 0x550c7dc3d5ffb4e2,
        0x72be5d74f27b896f, 0x80deb1fe3b1696b1, 0x9bdc06a725c71235,
        0xc19bf174cf692694, 0xe49b69c19ef14ad2, 0xefbe4786384f25e3,
        0x0fc19dc68b8cd5b5, 0x240ca1cc77ac9c65, 0x2de92c6f592b0275,
        0x4a7484aa6ea6e483, 0x5cb0a9dcbd41fbd4, 0x76f988da831153b5,
        0x983e5152ee66dfab, 0xa831c66d2db43210, 0xb00327c898fb213f,
        0xbf597fc7beef0ee4, 0xc6e00bf33da88fc2, 0xd5a79147930aa725,
        0x06ca6351e003826f, 0x142929670a0e6e70, 0x27b70a8546d22ffc,
        0x2e1b21385c26c926, 0x4d2c6dfc5ac42aed, 0x53380d139d95b3df,
        0x650a73548baf63de, 0x766a0abb3c77b2a8, 0x81c2c92e47edaee6,
        0x92722c851482353b, 0xa2bfe8a14cf10364, 0xa81a664bbc423001,
        0xc24b8b70d0f89791, 0xc76c51a30654be30, 0xd192e819d6ef5218,
        0xd69906245565a910, 0xf40e35855771202a, 0x106aa07032bbd1b8,
        0x19a4c116b8d2d0c8, 0x1e376c085141ab53, 0x2748774cdf8eeb99,
        0x34b0bcb5e19b48a8, 0x391c0cb3c5c95a63, 0x4ed8aa4ae3418acb,
        0x5b9cca4f7763e373, 0x682e6ff3d6b2b8a3, 0x748f82ee5defb2fc,
        0x78a5636f43172f60, 0x84c87814a1f0ab72, 0x8cc702081a6439ec,
        0x90befffa23631e28, 0xa4506cebde82bde9, 0xbef9a3f7b2c67915,
        0xc67178f2e372532b, 0xca273eceea26619c, 0xd186b8c721c0c207,
        0xeada7dd6cde0eb1e, 0xf57d4f7fee6ed178, 0x06f067aa72176fba,
        0x0a637dc5a2c898a6, 0x113f9804bef90dae, 0x1b710b35131c471b,
        0x28db77f523047d84, 0x32caab7b40c72493, 0x3c9ebe0a15c9bebc,
        0x431d67c49c100d4c, 0x4cc5d4becb3e42b6, 0x597f299cfc657e2a,
        0x5fcb6fab3ad6faec, 0x6c44198c4a475817]
    H = [0x6a09e667f3bcc908, 0xbb67ae8584caa73b,
         0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1,
         0x510e527fade682d1, 0x9b05688c2b3e6c1f,
         0x1f83d9abfb41bd6b, 0x5be0cd19137e2179]

    def _schedule(self, msg):
        block = msg + b"\x80" + bytes(128 - len(msg) - 1 - 16) \
            + struct.pack(">QQ", 0, len(msg) * 8)
        w = list(struct.unpack(">16Q", block))
        for t in range(16, 80):
            s0 = rotr64(w[t - 15], 1) ^ rotr64(w[t - 15], 8) \
                ^ (w[t - 15] >> 7)
            s1 = rotr64(w[t - 2], 19) ^ rotr64(w[t - 2], 61) \
                ^ (w[t - 2] >> 6)
            w.append((w[t - 16] + s0 + w[t - 7] + s1) & MASK64)
        return w

    def test_full_compression_vs_hashlib(self):
        msg = b"abc"
        w = self._schedule(msg)
        wk = b"".join(struct.pack(
            "<QQ", (w[t] + self.K[t]) & MASK64,
            (w[t + 1] + self.K[t + 1]) & MASK64)
            for t in range(0, 80, 2))
        asm = []
        for i in range(40):
            asm.append(f"vmovdqu xmm3, xmmword ptr [rbx+{i * 16}]")
            asm.append("vsha512rnds2 ymm2, ymm1, xmm3" if i % 2 == 0
                       else "vsha512rnds2 ymm1, ymm2, xmm3")

        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.write(DATA, wk)
            # ABEF [F,E,B,A], CDGH [H,G,D,C] low qword first
            set_zmm(cpu, 1, struct.pack(
                "<4Q", self.H[5], self.H[4], self.H[1], self.H[0]))
            set_zmm(cpu, 2, struct.pack(
                "<4Q", self.H[7], self.H[6], self.H[3], self.H[2]))
        cpu = run("\n".join(asm), setup)
        r1, r2 = lanes(cpu, 1, 64, 4), lanes(cpu, 2, 64, 4)
        state = [r1[3], r1[2], r2[3], r2[2],
                 r1[1], r1[0], r2[1], r2[0]]
        out = b"".join(struct.pack(">Q", (x + h) & MASK64)
                       for x, h in zip(state, self.H))
        self.assertEqual(out, hashlib.sha512(msg).digest())

    def test_msg_schedule_step(self):
        w = self._schedule(b"abc")

        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.write(DATA, struct.pack("<4Q", *w[9:13]))
            set_zmm(cpu, 1, struct.pack("<4Q", *w[0:4]))
            set_zmm(cpu, 2, struct.pack("<2Q", w[4], 0))
            set_zmm(cpu, 3, struct.pack("<4Q", *w[12:16]))
        cpu = run("vsha512msg1 ymm1, xmm2\n"
                  "vpaddq ymm1, ymm1, ymmword ptr [rbx]\n"
                  "vsha512msg2 ymm1, ymm3", setup)
        self.assertEqual(lanes(cpu, 1, 64, 4), w[16:20])

    def test_mem_and_vvvv_shapes_rejected(self):
        # vsha512msg1 ymm1, xmm2 = c4 e2 7f cc ca; encoding a
        # memory r/m (mod=0) or a non-1111 vvvv field is #UD
        with self.assertRaises(UnsupportedOpcode):
            run_bytes(bytes([0xC4, 0xE2, 0x7F, 0xCC, 0x08]),
                      lambda c: c.reg.__setitem__("rbx", DATA))
        with self.assertRaises(UnsupportedOpcode):
            run_bytes(bytes([0xC4, 0xE2, 0x77, 0xCC, 0xCA]))


class TestSm3(unittest.TestCase):
    IV = [0x7380166f, 0x4914b2b9, 0x172442d7, 0xda8a0600,
          0xa96f30bc, 0x163138aa, 0xe38dee4d, 0xb0fb0e4e]

    def _schedule(self):
        block = b"abc\x80" + bytes(64 - 3 - 1 - 8) \
            + struct.pack(">Q", 24)
        w = list(struct.unpack(">16I", block))

        def p1(x):
            return x ^ rol32(x, 15) ^ rol32(x, 23)
        for j in range(16, 68):
            w.append(p1(w[j - 16] ^ w[j - 9] ^ rol32(w[j - 3], 15))
                     ^ rol32(w[j - 13], 7) ^ w[j - 6])
        return w

    def test_msg_expansion_step(self):
        w = self._schedule()

        def setup(cpu):
            # msg1 dest W[7..10], src1 W[13..15], src2 W[0..3];
            # msg2 src1 W[3..6], src2 W[10..13]
            set_zmm(cpu, 1, struct.pack("<4I", *w[7:11]))
            set_zmm(cpu, 2, struct.pack("<4I", w[13], w[14],
                                        w[15], 0))
            set_zmm(cpu, 3, struct.pack("<4I", *w[0:4]))
            set_zmm(cpu, 4, struct.pack("<4I", *w[3:7]))
            set_zmm(cpu, 5, struct.pack("<4I", *w[10:14]))
        cpu = run("vsm3msg1 xmm1, xmm2, xmm3\n"
                  "vsm3msg2 xmm1, xmm4, xmm5", setup)
        self.assertEqual(lanes(cpu, 1, 32, 4), w[16:20])
        self.assertEqual(w[16:20],
                         [0x9092E200, 0, 0x000C0606, 0x719C70ED])

    def test_full_compression_abc(self):
        w = self._schedule()
        src = b"".join(struct.pack("<4I", w[j], w[j + 1],
                                   w[j + 4], w[j + 5])
                       for j in range(0, 64, 2))
        asm = []
        for i, j in enumerate(range(0, 64, 2)):
            asm.append(f"vmovdqu xmm3, xmmword ptr [rbx+{i * 16}]")
            asm.append(f"vsm3rnds2 xmm2, xmm1, xmm3, {j}"
                       if i % 2 == 0 else
                       f"vsm3rnds2 xmm1, xmm2, xmm3, {j}")

        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.write(DATA, src)
            set_zmm(cpu, 1, struct.pack(
                "<4I", self.IV[5], self.IV[4],
                self.IV[1], self.IV[0]))          # ABEF
            # dest holds the unrotated predecessors:
            # [ror(H,19), ror(G,19), ror(D,9), ror(C,9)]
            set_zmm(cpu, 2, struct.pack(
                "<4I", rol32(self.IV[7], 13), rol32(self.IV[6], 13),
                rol32(self.IV[3], 23), rol32(self.IV[2], 23)))
        cpu = run("\n".join(asm), setup)
        r1, r2 = lanes(cpu, 1, 32, 4), lanes(cpu, 2, 32, 4)
        state = [r1[3], r1[2], rol32(r2[3], 9), rol32(r2[2], 9),
                 r1[1], r1[0], rol32(r2[1], 19), rol32(r2[0], 19)]
        out = b"".join(struct.pack(">I", x ^ h)
                       for x, h in zip(state, self.IV))
        self.assertEqual(
            out.hex(),
            "66c7f0f462eeedd9d1f2d46bdc10e4e2"
            "4167c4875cf2f7a2297da02b8f4ba8e0")

    def test_imm_masking_and_mem_src(self):
        # imm8 0xFF masks to round 62; memory src2 form
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            set_zmm(cpu, 1, bytes(range(16)))
            set_zmm(cpu, 2, bytes(range(16, 32)))
            cpu.write(DATA, bytes(range(32, 48)))
        a = run("vsm3rnds2 xmm1, xmm2, xmmword ptr [rbx], 0xff",
                setup)
        b = run("vsm3rnds2 xmm1, xmm2, xmmword ptr [rbx], 62",
                setup)
        self.assertEqual(lanes(a, 1, 32, 4), lanes(b, 1, 32, 4))


class TestSm4(unittest.TestCase):
    def test_full_encrypt_vector(self):
        key = bytes.fromhex("0123456789abcdeffedcba9876543210")
        fk = [0xa3b1bac6, 0x56aa3350, 0x677d9197, 0xb27022dc]
        ck = [int.from_bytes(bytes(((4 * i + j) * 7) % 256
                                   for j in range(4)), "big")
              for i in range(32)]
        k0 = [m ^ f for m, f in
              zip(struct.unpack(">4I", key), fk)]
        asm = []
        for i in range(8):
            asm.append(f"vsm4key4 xmm2, xmm1, "
                       f"xmmword ptr [rbx+{i * 16}]")
            asm.append(f"vmovdqu xmmword ptr [rbx+256+{i * 16}], "
                       "xmm2")
            asm.append("vmovdqa xmm1, xmm2")
        for i in range(8):
            asm.append(f"vsm4rnds4 xmm4, xmm3, "
                       f"xmmword ptr [rbx+256+{i * 16}]")
            asm.append("vmovdqa xmm3, xmm4")

        def setup(cpu):
            cpu.reg["rbx"] = DATA
            cpu.write(DATA, b"".join(
                struct.pack("<4I", *ck[i:i + 4])
                for i in range(0, 32, 4)))
            set_zmm(cpu, 1, struct.pack("<4I", *k0))
            set_zmm(cpu, 3, struct.pack(
                "<4I", *struct.unpack(">4I", key)))
        cpu = run("\n".join(asm), setup)
        ct = b"".join(struct.pack(">I", w)
                      for w in reversed(lanes(cpu, 3, 32, 4)))
        self.assertEqual(ct.hex(),
                         "681edf34d206965e86b3e94f536e4246")

    def test_wide_lanes_independent(self):
        # EVEX zmm form: four independent 128-bit lanes; the
        # same lane input in every lane gives the xmm result
        # repeated, and disp8 scales by 64
        def setup(cpu):
            cpu.reg["rbx"] = DATA
            lane_in = bytes(range(16))
            set_zmm(cpu, 2, lane_in * 4)
            set_zmm(cpu, 3, bytes(range(16, 32)) * 4)
            cpu.write(DATA + 64, bytes(range(16, 32)) * 4)
        cpu = run("vsm4rnds4 xmm1, xmm2, xmm3\n"
                  "vsm4key4 ymm4, ymm2, ymm3\n"
                  "vsm4rnds4 zmm5, zmm2, zmmword ptr [rbx+64]",
                  setup)
        xmm = lanes(cpu, 1, 8, 16)
        self.assertEqual(lanes(cpu, 5, 8, 64), xmm * 4)
        ymm = lanes(cpu, 4, 8, 32)
        self.assertEqual(ymm[:16], ymm[16:])

    def test_evex_mask_rejected(self):
        # vsm4rnds4 zmm1, zmm2, zmm3 = 62 f2 6f 48 da cb;
        # aaa=1 is #UD (no writemask on the EVEX SM4 forms)
        with self.assertRaises(UnsupportedOpcode):
            run_bytes(bytes([0x62, 0xF2, 0x6F, 0x49, 0xDA, 0xCB]))


class TestCpuidAdvertisement(unittest.TestCase):
    def cpuid(self, leaf, sub=0):
        cpu = run_bytes(bytes([0x0F, 0xA2]),
                        lambda c: (c.reg.__setitem__("rax", leaf),
                                   c.reg.__setitem__("rcx", sub)))
        return (cpu.reg["rax"], cpu.reg["rbx"],
                cpu.reg["rcx"], cpu.reg["rdx"])

    def test_new_bits_and_unadvertised(self):
        _, _, _, edx = self.cpuid(7, 0)
        self.assertTrue(edx >> 8 & 1)        # VP2INTERSECT
        self.assertFalse(edx >> 20 & 1)      # CET-IBT stays off
        self.assertFalse(edx >> 22 & 1)      # AMX-BF16 stays off
        self.assertFalse(edx >> 24 & 1)      # AMX-TILE stays off
        self.assertFalse(edx >> 25 & 1)      # AMX-INT8 stays off
        eax, _, _, edx1 = self.cpuid(7, 1)
        self.assertEqual(eax & 0x37, 0x37)   # SHA512 SM3 SM4
                                             # AVX-VNNI BF16
        self.assertFalse(edx1 >> 19 & 1)     # AVX10 stays off
        self.assertEqual(self.cpuid(0x24, 0), (0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
