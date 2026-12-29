"""Tests for macho_loader.py + arm64_min.py + macho_runtime.py.

Everything here is synthetic and hand-built: the Mach-O binaries are
assembled byte-by-byte in this file and the ARM64 code is hand-encoded
with the small encoders below (cross-checked against known encodings
such as ret=0xD65F03C0 and stp x29,x30,[sp,#-16]!=0xA9BF7BFD).
No third-party binary is read, extracted, or copied.
"""
import struct
import unittest

from arm64_min import ARM64CPU, UnsupportedInstruction
from macho_loader import (CPU_TYPE_ARM64, CPU_TYPE_X86_64, MachOError,
                          parse_macho)

MASK64 = 0xFFFFFFFFFFFFFFFF
TEXT_BASE = 0x100000000
DATA_BASE = TEXT_BASE + 0x4000
LINKEDIT_BASE = TEXT_BASE + 0x8000
TEXT_OFF = 0x800                      # __text file offset / vmaddr delta
GOT_VMADDR = DATA_BASE                # __got slot 0
DATA_PTR_VMADDR = DATA_BASE + 0x10    # rebase target slot in __data


# ------------------------------------------------------------ ARM64 encoders
def movz(rd, imm, hw=0, sf=1):
    return sf << 31 | 0b10 << 29 | 0b100101 << 23 | hw << 21 | imm << 5 | rd


def movk(rd, imm, hw=0, sf=1):
    return sf << 31 | 0b11 << 29 | 0b100101 << 23 | hw << 21 | imm << 5 | rd


def movn(rd, imm, hw=0, sf=1):
    return sf << 31 | 0b00 << 29 | 0b100101 << 23 | hw << 21 | imm << 5 | rd


def add_imm(rd, rn, imm, sf=1, sub=False, flags=False):
    shift = 1 if imm >= 0x1000 else 0
    imm12 = imm >> 12 if shift else imm
    return (sf << 31 | sub << 30 | flags << 29 | 0b100010 << 23
            | shift << 22 | imm12 << 10 | rn << 5 | rd)


def add_reg(rd, rn, rm, shift_type=0, amount=0, sf=1, sub=False,
            flags=False):
    return (sf << 31 | sub << 30 | flags << 29 | 0b01011 << 24
            | shift_type << 22 | rm << 16 | amount << 10 | rn << 5 | rd)


def logical_imm(rd, rn, opc, n_bit, immr, imms, sf=1):
    return (sf << 31 | opc << 29 | 0b100100 << 23 | n_bit << 22
            | immr << 16 | imms << 10 | rn << 5 | rd)


def logical_reg(rd, rn, rm, opc, shift_type=0, amount=0, invert=0, sf=1):
    return (sf << 31 | opc << 29 | 0b01010 << 24 | shift_type << 22
            | invert << 21 | rm << 16 | amount << 10 | rn << 5 | rd)


def bitfield(rd, rn, opc, immr, imms, sf=1):
    return (sf << 31 | opc << 29 | 0b100110 << 23 | sf << 22
            | immr << 16 | imms << 10 | rn << 5 | rd)


def ldr_str_imm(rt, rn, offset, size=3, opc=1):
    return (size << 30 | 0b111 << 27 | 0b01 << 24 | opc << 22
            | (offset >> size) << 10 | rn << 5 | rt)


def ldr_str_unscaled(rt, rn, imm9, size=3, opc=1, mode=0):
    return (size << 30 | 0b111 << 27 | opc << 22 | (imm9 & 0x1FF) << 12
            | mode << 10 | rn << 5 | rt)


def ldp_stp(rt, rt2, rn, offset, load=1, mode=2, opc=2):
    return (opc << 30 | 0b101 << 27 | mode << 23 | load << 22
            | ((offset // 8) & 0x7F) << 15 | rt2 << 10 | rn << 5 | rt)


def b(offset, link=False):
    return (0x94000000 if link else 0x14000000) | ((offset >> 2) & 0x3FFFFFF)


def b_cond(cond, offset):
    return 0x54000000 | (((offset >> 2) & 0x7FFFF) << 5) | cond


def cbz(rt, offset, sf=1, nz=0):
    return sf << 31 | 0b011010 << 25 | nz << 24 | \
        (((offset >> 2) & 0x7FFFF) << 5) | rt


def tbz(rt, bit, offset, nz=0):
    return ((bit >> 5) << 31 | 0b011011 << 25 | nz << 24
            | (bit & 31) << 19 | (((offset >> 2) & 0x3FFF) << 5) | rt)


def csel(rd, rn, rm, cond, op=0, op2=0, sf=1):
    return (sf << 31 | op << 30 | 0b11010100 << 21 | rm << 16
            | cond << 12 | op2 << 10 | rn << 5 | rd)


def madd(rd, rn, rm, ra, sub=False, sf=1):
    return (sf << 31 | 0b11011 << 24 | rm << 16 | sub << 15
            | ra << 10 | rn << 5 | rd)


def dp2(rd, rn, rm, opcode, sf=1):
    return (sf << 31 | 0b11010110 << 21 | rm << 16 | opcode << 10
            | rn << 5 | rd)


def dp1(rd, rn, opcode, sf=1):
    return sf << 31 | 1 << 30 | 0b11010110 << 21 | opcode << 10 | rn << 5 | rd


def adrp(rd, pages):
    imm = pages & 0x1FFFFF
    return 1 << 31 | (imm & 3) << 29 | 0b10000 << 24 | (imm >> 2) << 5 | rd


def adr(rd, offset):
    imm = offset & 0x1FFFFF
    return (imm & 3) << 29 | 0b10000 << 24 | (imm >> 2) << 5 | rd


def ldr_literal(rt, offset):
    return 0b01 << 30 | 0b011000 << 24 | (((offset >> 2) & 0x7FFFF) << 5) | rt


RET = 0xD65F03C0
BR_X16 = 0xD61F0200
BLR_X16 = 0xD63F0200


def fmov_s_imm(rd, imm8):
    return 0x1E << 24 | 1 << 21 | imm8 << 13 | 0b100 << 10 | rd


def fp2(rd, rn, rm, opcode, double=False):
    return (0x1E << 24 | double << 22 | 1 << 21 | rm << 16
            | opcode << 12 | 0b10 << 10 | rn << 5 | rd)


def fcmp_s(rn, rm):
    return 0x1E << 24 | 1 << 21 | rm << 16 | 0b1000 << 10 | rn << 5


def fcsel_s(rd, rn, rm, cond):
    return (0x1E << 24 | 1 << 21 | rm << 16 | cond << 12 | 0b11 << 10
            | rn << 5 | rd)


def fp_convert(rd, rn, rmode, opcode, sf=0, double=False):
    return (sf << 31 | 0x1E << 24 | double << 22 | 1 << 21
            | rmode << 19 | opcode << 16 | rn << 5 | rd)


def neon_movi(rd, imm8, cmode, q=1, op=0):
    return (q << 30 | op << 29 | 0b01111 << 24 | ((imm8 >> 5) & 7) << 16
            | cmode << 12 | 1 << 10 | (imm8 & 31) << 5 | rd)


def neon3(rd, rn, rm, size, opcode, q=1, u=0):
    return (q << 30 | u << 29 | 0b01110 << 24 | size << 22 | 1 << 21
            | rm << 16 | opcode << 11 | 1 << 10 | rn << 5 | rd)


def neon_dup_elem(rd, rn, index, size_log2=2, q=1):
    imm5 = (index << (size_log2 + 1)) | (1 << size_log2)
    return q << 30 | 0b01110 << 24 | imm5 << 16 | 1 << 10 | rn << 5 | rd


def neon_dup_gen(rd, rn, size_log2=2, q=1):
    imm5 = 1 << size_log2
    return (q << 30 | 0b01110 << 24 | imm5 << 16 | 0b00001 << 11
            | 1 << 10 | rn << 5 | rd)


def neon_ext(rd, rn, rm, imm4, q=1):
    return (q << 30 | 1 << 29 | 0b01110 << 24 | rm << 16
            | imm4 << 11 | rn << 5 | rd)


def neon_permute(rd, rn, rm, size, opcode, q=1):
    return (q << 30 | 0b01110 << 24 | size << 22 | rm << 16
            | opcode << 12 | 0b10 << 10 | rn << 5 | rd)


def neon_ld1_lane(rt, index, rn, load=1, post=0, rm=31):
    # single-structure S lane: Q=index>>1, S=index&1, opcode=100
    return ((index >> 1) << 30 | 0b01101 << 24 | post << 23 | load << 22
            | rm << 16 | 0b100 << 13 | (index & 1) << 12 | rn << 5 | rt)


def run_words(words, args=(), base=0x10000, sp=0x80000):
    cpu = ARM64CPU()
    cpu.mem.load(base, struct.pack("<%dI" % len(words), *words))
    cpu.sp = sp
    cpu.call(base, args, max_steps=200000)
    return cpu


# ------------------------------------------------------------ Mach-O builder
def _uleb(value):
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _pad8(blob):
    return blob + b"\x00" * (-len(blob) % 8)


def _dylib_cmd(cmd, name):
    raw = name.encode() + b"\x00"
    body = struct.pack("<IIIIII", cmd, 24 + len(_pad8(raw)), 24, 2,
                       0x10000, 0x10000) + _pad8(raw)
    return body


def _segment_cmd(name, vmaddr, vmsize, fileoff, filesize, prot, sections):
    body = struct.pack("<II16sQQQQIIII", 0x19, 72 + 80 * len(sections),
                       name.encode().ljust(16, b"\x00"), vmaddr, vmsize,
                       fileoff, filesize, prot, prot, len(sections), 0)
    for sect, seg, addr, size, off, flags, r1, r2 in sections:
        body += struct.pack(
            "<16s16sQQIIIIIIII", sect.encode().ljust(16, b"\x00"),
            seg.encode().ljust(16, b"\x00"), addr, size, off, 2, 0, 0,
            flags, r1, r2, 0)
    return body


def build_macho(chained=False):
    """Synthetic arm64 MH_DYLIB: __TEXT/__DATA/__LINKEDIT, _EffectMain
    export, one dyld bind (or chained-fixup import) of _host_add into
    __got, one rebase in __data, indirect symbol for __got."""
    code = [
        ldp_stp(29, 30, 31, -16, load=0, mode=3),  # stp x29,x30,[sp,#-16]!
        adrp(16, (DATA_BASE - TEXT_BASE) >> 12),   # adrp x16, __got page
        ldr_str_imm(16, 16, 0),                    # ldr x16, [x16]
        BLR_X16,                                   # blr x16 (host)
        ldp_stp(29, 30, 31, 16, load=1, mode=1),   # ldp x29,x30,[sp],#16
        add_imm(0, 0, 1),                          # x0 += 1
        RET,
    ]
    code_bytes = struct.pack("<%dI" % len(code), *code)

    # --- __LINKEDIT payload pieces (offsets assigned below) ---
    strings = b"\x00_EffectMain\x00_host_add\x00"
    symtab = struct.pack(
        "<IBBhQ", 1, 0x0F, 1, 0, TEXT_BASE + TEXT_OFF) + struct.pack(
        "<IBBhQ", 13, 0x01, 0, 1 << 8, 0)          # undef, ordinal 1
    indirect = struct.pack("<I", 1)                # -> _host_add
    # export trie: root -> "_EffectMain" -> terminal(flags=0, addr=0x800)
    terminal = _uleb(0) + _uleb(TEXT_OFF)
    leaf = bytes([len(terminal)]) + terminal + b"\x00"
    label = b"_EffectMain\x00"
    root_len = 1 + 1 + len(label) + 1              # term0,1 child,label,off
    trie = b"\x00\x01" + label + _uleb(root_len) + leaf
    func_starts = _uleb(TEXT_OFF) + _uleb(0)

    if chained:
        # imports: lib=1, weak=0, name_offset=0 ; symbols "_host_add"
        imports = struct.pack("<I", 1)
        symbols = b"_host_add\x00"
        starts_seg = struct.pack("<IHHQIHH", 24, 0x4000, 1, 0x4000, 0,
                                 1, 0)             # page_start[0] = 0
        starts = struct.pack("<IIII", 3, 0, 16, 0) + starts_seg
        header = struct.pack("<IIIIIII", 1, 0, 28, 32, 1, 1, 0)
        # starts_offset patched after layout: header28+imports4+sym10=42
        starts_off = 28 + len(imports) + len(symbols)
        starts_off += -starts_off % 4
        header = struct.pack("<IIIIIII", 1, starts_off, 28, 32, 1, 1, 0)
        chained_blob = header + imports + symbols
        chained_blob += b"\x00" * (-len(chained_blob) % 4) + starts
        bind_blob = rebase_blob = b""
    else:
        chained_blob = b""
        # rebase: type=1, seg=1 off=0x10, do_rebase_imm_times(1), done
        rebase_blob = bytes([0x11, 0x21]) + _uleb(0x10) + bytes([0x51, 0x00])
        # bind: ordinal=1, symbol _host_add, type=1, seg=1 off=0, do_bind
        bind_blob = (bytes([0x11, 0x40]) + b"_host_add\x00"
                     + bytes([0x51, 0x71]) + _uleb(0) + bytes([0x90, 0x00]))

    pieces = [("symtab", symtab), ("strings", strings),
              ("indirect", indirect), ("trie", trie),
              ("func_starts", func_starts), ("rebase", rebase_blob),
              ("bind", bind_blob), ("chained", chained_blob)]
    linkedit = bytearray()
    offsets = {}
    for name, blob in pieces:
        linkedit += b"\x00" * (-len(linkedit) % 8)
        offsets[name] = 0x5000 + len(linkedit)
        linkedit += blob
    sizes = {name: len(blob) for name, blob in pieces}

    # --- load commands ---
    cmds = b""
    cmds += _segment_cmd("__TEXT", TEXT_BASE, 0x4000, 0, 0x4000, 5, [
        ("__text", "__TEXT", TEXT_BASE + TEXT_OFF, len(code_bytes),
         TEXT_OFF, 0x80000400, 0, 0)])
    cmds += _segment_cmd("__DATA", DATA_BASE, 0x4000, 0x4000, 0x1000, 3, [
        ("__got", "__DATA", GOT_VMADDR, 8, 0x4000, 0x6, 0, 0),
        ("__data", "__DATA", DATA_BASE + 0x10, 0x10, 0x4010, 0x0, 0, 0)])
    cmds += _segment_cmd("__LINKEDIT", LINKEDIT_BASE, 0x4000, 0x5000,
                         len(linkedit), 1, [])
    cmds += struct.pack("<II", 0x1B, 24) + bytes(range(16))     # LC_UUID
    cmds += _dylib_cmd(0x0D, "@rpath/libSynthetic.dylib")       # LC_ID_DYLIB
    cmds += _dylib_cmd(0x0C, "/usr/lib/libSystem.B.dylib")      # LC_LOAD_DYLIB
    cmds += struct.pack("<IIIIII", 0x2, 24, offsets["symtab"], 2,
                        offsets["strings"], sizes["strings"])   # LC_SYMTAB
    dysym = [0] * 18
    dysym[12], dysym[13] = offsets["indirect"], 1
    cmds += struct.pack("<II" + "I" * 18, 0xB, 80, *dysym)      # LC_DYSYMTAB
    if chained:
        cmds += struct.pack("<IIII", 0x34 | 0x80000000, 16,
                            offsets["chained"], sizes["chained"])
    else:
        cmds += struct.pack(
            "<II" + "I" * 10, 0x22 | 0x80000000, 48,
            offsets["rebase"], sizes["rebase"],
            offsets["bind"], sizes["bind"], 0, 0, 0, 0,
            offsets["trie"], sizes["trie"])                     # DYLD_INFO_ONLY
    cmds += struct.pack("<IIII", 0x26, 16, offsets["func_starts"],
                        sizes["func_starts"])                   # FUNCTION_STARTS
    ncmds = 10
    header = struct.pack("<IIIIIIII", 0xFEEDFACF, CPU_TYPE_ARM64, 0, 6,
                         ncmds, len(cmds), 0x200085, 0)
    assert len(header) + len(cmds) <= TEXT_OFF

    image = bytearray(0x5000 + len(linkedit))
    image[0:len(header)] = header
    image[len(header):len(header) + len(cmds)] = cmds
    image[TEXT_OFF:TEXT_OFF + len(code_bytes)] = code_bytes
    if chained:
        # __got: bind ordinal 0, next=4 (stride/4) -> __data slot at
        # page offset 0x10; bind bit set.  (Real ld64 output measured:
        # next is a stride in units of 4 bytes.)
        struct.pack_into("<Q", image, 0x4000,
                         (1 << 63) | (4 << 51) | 0)
        struct.pack_into("<Q", image, 0x4010, TEXT_BASE + TEXT_OFF)
    else:
        struct.pack_into("<Q", image, 0x4010, TEXT_BASE + TEXT_OFF)
    image[0x5000:0x5000 + len(linkedit)] = linkedit
    return bytes(image)


def build_fat():
    arm = build_macho()
    x86_header = struct.pack("<IIIIIIII", 0xFEEDFACF, CPU_TYPE_X86_64, 3,
                             6, 0, 0, 0, 0)
    fat = struct.pack(">II", 0xCAFEBABE, 2)
    fat += struct.pack(">IIIII", CPU_TYPE_X86_64, 3, 0x1000,
                       len(x86_header), 12)
    fat += struct.pack(">IIIII", CPU_TYPE_ARM64, 0, 0x2000, len(arm), 12)
    blob = bytearray(0x2000 + len(arm))
    blob[0:len(fat)] = fat
    blob[0x1000:0x1000 + len(x86_header)] = x86_header
    blob[0x2000:0x2000 + len(arm)] = arm
    return bytes(blob)


# ------------------------------------------------------------------- tests
class MachOLoaderTest(unittest.TestCase):
    def test_parse_thin(self):
        img = parse_macho(build_macho())
        s = img.summary()
        self.assertEqual(s["arch"], "arm64")
        self.assertTrue(s["is_64"])
        self.assertEqual(s["preferred_base"], hex(TEXT_BASE))
        self.assertEqual([seg[0] for seg in s["segments"]],
                         ["__TEXT", "__DATA", "__LINKEDIT"])
        self.assertIn("__TEXT,__text", s["sections"])
        self.assertIn("__DATA,__got", s["sections"])
        self.assertEqual(s["dylibs"], ["/usr/lib/libSystem.B.dylib"])
        self.assertEqual(s["id_dylib"], "@rpath/libSynthetic.dylib")
        self.assertIsNotNone(s["uuid"])
        self.assertIn("LC_DYLD_INFO_ONLY", s["load_commands"])
        self.assertIn("LC_FUNCTION_STARTS", s["load_commands"])
        sym = img.symbol_named("_EffectMain")
        self.assertEqual(sym.n_value, TEXT_BASE + TEXT_OFF)
        undef = img.symbol_named("_host_add")
        self.assertTrue(undef.is_undefined)
        self.assertEqual(undef.library_ordinal, 1)

    def test_export_trie_function_starts_indirect(self):
        img = parse_macho(build_macho())
        exp = img.export_named("_EffectMain")
        self.assertIsNotNone(exp)
        self.assertEqual(exp.address, TEXT_OFF)
        self.assertEqual(img.function_starts, [TEXT_BASE + TEXT_OFF])
        entries = img.indirect_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["symbol"], "_host_add")
        self.assertEqual(entries[0]["slot_vmaddr"], GOT_VMADDR)

    def test_fat_slice_selection(self):
        fat = build_fat()
        img = parse_macho(fat)                    # default arm64
        self.assertEqual(img.arch, "arm64")
        self.assertEqual(len(img.fat_slices), 2)
        img_x86 = parse_macho(fat, prefer="x86_64")
        self.assertEqual(img_x86.arch, "x86_64")
        with self.assertRaises(MachOError):
            parse_macho(b"not a mach-o at all........")

    def test_map_rebase_bind_plan(self):
        img = parse_macho(build_macho())
        self.assertEqual(len(img.binds), 1)
        bind = img.binds[0]
        self.assertEqual((bind.symbol, bind.library_ordinal, bind.vmaddr),
                         ("_host_add", 1, GOT_VMADDR))
        self.assertEqual(len(img.rebases), 1)
        slide = 0x100000
        image, base, got_slide, applied = img.map_image(
            load_base=TEXT_BASE + slide)
        self.assertEqual((base, got_slide, applied), (TEXT_BASE, slide, 1))
        ptr = struct.unpack_from(
            "<Q", image, DATA_PTR_VMADDR - base)[0]
        self.assertEqual(ptr, TEXT_BASE + TEXT_OFF + slide)
        plan = img.binding_plan()
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["symbol"], "_host_add")
        self.assertEqual(plan[0]["kind"], "system-dylib-shim-needed")
        written = img.apply_binds(image, base, plan, slide)
        self.assertEqual(written, 1)
        got = struct.unpack_from("<Q", image, GOT_VMADDR - base)[0]
        self.assertEqual(got, plan[0]["stub_addr"])

    def test_chained_fixups_detect_and_resolve(self):
        img = parse_macho(build_macho(chained=True))
        cf = img.chained_fixups
        self.assertIsNotNone(cf)
        self.assertEqual(cf.imports[0]["name"], "_host_add")
        self.assertEqual(cf.imports[0]["lib_ordinal"], 1)
        self.assertEqual(cf.pointer_formats, [1])
        self.assertIn("LC_DYLD_CHAINED_FIXUPS",
                      img.summary()["load_commands"])
        slide = 0x200000
        image, base, _s, _a = img.map_image(load_base=TEXT_BASE + slide)
        plan = img.binding_plan()
        report = img.resolve_chained_fixups(
            image, base, TEXT_BASE + slide, plan)
        self.assertEqual(report["bound"], 1)
        self.assertEqual(report["rebased"], 1)
        got = struct.unpack_from("<Q", image, GOT_VMADDR - base)[0]
        self.assertEqual(got, plan[0]["stub_addr"])
        ptr = struct.unpack_from("<Q", image, DATA_PTR_VMADDR - base)[0]
        self.assertEqual(ptr, TEXT_BASE + TEXT_OFF + slide)

    def test_execute_mapped_effectmain_with_trampoline(self):
        img = parse_macho(build_macho())
        image, base, _slide, _applied = img.map_image()
        plan = img.binding_plan()
        img.apply_binds(image, base, plan)
        cpu = ARM64CPU()
        cpu.mem.load(base, image)
        cpu.sp = 0x900000000
        seen = {}

        def host_add(c):
            seen["args"] = c.args(2)
            c.set_ret(c.x[0] + c.x[1])
            return None
        cpu.register_host(plan[0]["stub_addr"], host_add)
        result = cpu.call(TEXT_BASE + TEXT_OFF, args=[40, 1])
        self.assertEqual(seen["args"], [40, 1])
        self.assertEqual(result, 42)              # (40+1) host, +1 guest


class ARM64InterpreterTest(unittest.TestCase):
    def test_encoder_sanity_known_encodings(self):
        self.assertEqual(movz(0, 42), 0xD2800540)
        self.assertEqual(add_imm(0, 0, 1), 0x91000400)
        self.assertEqual(ldp_stp(29, 30, 31, -16, load=0, mode=3),
                         0xA9BF7BFD)
        self.assertEqual(ldp_stp(29, 30, 31, 16, load=1, mode=1),
                         0xA8C17BFD)
        self.assertEqual(RET, 0xD65F03C0)

    def test_arithmetic_and_wide_moves(self):
        words = [
            movz(0, 0x1234), movk(0, 0x5678, hw=1),
            movk(0, 0x9ABC, hw=2), movk(0, 0xDEF0, hw=3),
            movn(1, 0),                            # x1 = -1
            add_imm(2, 0, 0x1000),                 # shifted imm12
            add_reg(3, 0, 0, shift_type=0, amount=4),   # x3 = x0 + x0<<4
            logical_imm(4, 31, 1, 1, 0, 7),        # orr x4, xzr, #0xff
            logical_imm(5, 4, 0, 1, 0, 3),         # and x5, x4, #0x0f
            logical_reg(6, 4, 5, 2),               # eor x6, x4, x5
            bitfield(7, 0, 2, 8, 15),              # ubfx x7, x0, #8, #8
            bitfield(8, 1, 0, 0, 7),               # sxtb x8, w1 -> -1
            bitfield(9, 0, 2, 60, 59),             # lsl x9, x0, #4
            RET,
        ]
        cpu = run_words(words)
        self.assertEqual(cpu.x[0], 0xDEF09ABC56781234)
        self.assertEqual(cpu.x[1], 0xFFFFFFFFFFFFFFFF)
        self.assertEqual(cpu.x[2], 0xDEF09ABC56781234 + 0x1000)
        self.assertEqual(cpu.x[3], (0xDEF09ABC56781234 * 17)
                         & 0xFFFFFFFFFFFFFFFF)
        self.assertEqual((cpu.x[4], cpu.x[5], cpu.x[6]), (0xFF, 0x0F, 0xF0))
        self.assertEqual(cpu.x[7], 0x12)
        self.assertEqual(cpu.x[8], 0xFFFFFFFFFFFFFFFF)
        self.assertEqual(cpu.x[9], (0xDEF09ABC56781234 << 4)
                         & 0xFFFFFFFFFFFFFFFF)

    def test_loop_memory_and_stack(self):
        # sum 1..10, store/load via stack frame + byte/half accesses
        words = [
            ldp_stp(29, 30, 31, -16, load=0, mode=3),
            add_imm(29, 31, 0),                    # mov x29, sp
            movz(0, 0), movz(1, 1), movz(2, 11),
            # loop: (index 5)
            add_reg(0, 0, 1),
            add_imm(1, 1, 1),
            add_imm(31, 1, 11, sub=True, flags=True),   # cmp x1, #11
            b_cond(0b1011, -12),                   # b.lt loop
            ldr_str_imm(0, 29, 16, size=3, opc=0),      # str x0,[x29,#16]
            movz(0, 0),
            ldr_str_imm(0, 29, 16, size=3, opc=1),      # ldr x0,[x29,#16]
            ldr_str_imm(3, 29, 16, size=0, opc=1),      # ldrb w3
            ldr_str_imm(4, 29, 16, size=1, opc=1),      # ldrh w4
            ldr_str_imm(5, 29, 16, size=2, opc=2),      # ldrsw x5
            ldr_str_unscaled(0, 29, -8, size=3, opc=0, mode=3),  # str x0 pre
            ldr_str_unscaled(7, 29, 8, size=3, opc=1, mode=1),   # ldr post
            ldp_stp(29, 30, 31, 16, load=1, mode=1),
            RET,
        ]
        cpu = run_words(words)
        self.assertEqual(cpu.x[0], 55)
        self.assertEqual((cpu.x[3], cpu.x[4], cpu.x[5]), (55, 55, 55))
        self.assertEqual(cpu.x[7], 55)

    def test_branches_cond_select_div_mul(self):
        words = [
            movz(0, 100), movz(1, 7),
            dp2(2, 0, 1, 2),                       # udiv x2 = 14
            dp2(3, 0, 1, 3),                       # sdiv x3 = 14
            madd(4, 2, 1, 31),                     # mul x4 = 98
            madd(5, 2, 1, 0, sub=True),            # msub x5 = 100-98 = 2
            add_imm(31, 2, 14, sub=True, flags=True),   # cmp x2,#14 -> eq
            csel(6, 0, 1, 0b0000),                 # csel eq -> x0
            csel(7, 0, 1, 0b0001, op=0, op2=1),    # csinc ne -> x1+1
            cbz(31, 8),                            # cbz xzr, +8 (skip)
            movz(8, 999),
            movz(8, 5),
            tbz(8, 2, 8),                          # bit2 of 5 set: no jump
            movz(9, 6),
            b(8),                                  # skip next
            movz(9, 999),
            dp1(10, 8, 4),                         # clz x10, x8(5) = 61
            dp1(11, 8, 3),                         # rev x11
            RET,
        ]
        cpu = run_words(words)
        self.assertEqual((cpu.x[2], cpu.x[3], cpu.x[4], cpu.x[5]),
                         (14, 14, 98, 2))
        self.assertEqual((cpu.x[6], cpu.x[7]), (100, 8))
        self.assertEqual((cpu.x[8], cpu.x[9]), (5, 6))
        self.assertEqual(cpu.x[10], 61)
        self.assertEqual(cpu.x[11], 5 << 56)

    def test_adr_adrp_literal_reg_offset(self):
        base = 0x10000
        words = [
            adr(0, 16),                            # x0 = pc+16
            adrp(1, 1),                            # x1 = page + 0x1000
            ldr_literal(2, 16),                    # ldr x2, [pc+16]
            movz(3, 8),
            # ldr x4, [x0, x3]  (register offset, lsl #0)
            3 << 30 | 0b111 << 27 | 1 << 22 | 1 << 21 | 3 << 16
            | 0b011 << 13 | 0b10 << 10 | 0 << 5 | 4,
            RET,
            0xDEADBEEF, 0x12345678,               # literal pool (2 words)
        ]
        cpu = run_words(words, base=base)
        self.assertEqual(cpu.x[0], base + 16)
        self.assertEqual(cpu.x[1], base + 0x1000)
        self.assertEqual(cpu.x[2], 0x12345678DEADBEEF)
        self.assertEqual(cpu.x[4], 0x12345678DEADBEEF)

    def test_fp_scalar(self):
        words = [
            fmov_s_imm(0, 0x78),                   # s0 = 1.5
            fmov_s_imm(1, 0x70),                   # s1 = 1.0
            fp2(2, 0, 1, 2),                       # fadd s2 = 2.5
            fp2(3, 0, 1, 0),                       # fmul s3 = 1.5
            fp2(4, 0, 1, 1),                       # fdiv s4 = 1.5
            fcmp_s(0, 1),                          # 1.5 > 1.0 -> gt
            fcsel_s(5, 0, 1, 0b1100),              # fcsel gt -> s0
            movz(0, 42),
            fp_convert(6, 0, 0, 2),                # scvtf s6, w0 = 42.0
            fp_convert(1, 2, 3, 0),                # fcvtzs w1, s2 = 2
            fp_convert(2, 5, 0, 6),                # fmov w2, s5
            RET,
        ]
        cpu = run_words(words)
        self.assertEqual(cpu.get_s(2), 2.5)
        self.assertEqual(cpu.get_s(3), 1.5)
        self.assertEqual(cpu.get_s(4), 1.5)
        self.assertEqual(cpu.get_s(5), 1.5)
        self.assertEqual(cpu.get_s(6), 42.0)
        self.assertEqual(cpu.x[1], 2)
        self.assertEqual(cpu.x[2],
                         struct.unpack("<I", struct.pack("<f", 1.5))[0])

    def test_neon_vector(self):
        words = [
            neon_movi(0, 3, 0b0000),               # movi v0.4s, #3
            neon_movi(1, 4, 0b0000),               # movi v1.4s, #4
            neon3(2, 0, 1, 2, 0b10000),            # add v2.4s
            neon3(3, 0, 1, 2, 0b10011),            # mul v3.4s
            neon_movi(4, 0x78, 0b1111),            # fmov v4.4s, #1.5
            neon_movi(5, 0x70, 0b1111),            # fmov v5.4s, #1.0
            neon3(6, 4, 5, 0, 0b11011),            # fmul v6.4s = 1.5
            neon3(7, 4, 5, 0, 0b11010),            # fadd v7.4s = 2.5
            neon_dup_elem(8, 2, 1),                # dup v8.4s, v2.s[1] = 7
            neon_ext(9, 2, 3, 4),                  # ext v9.16b, v2, v3, #4
            neon_permute(10, 2, 3, 2, 0b011),      # zip1 v10.4s
            neon_permute(11, 2, 3, 2, 0b001),      # uzp1 v11.4s
            neon_permute(12, 2, 3, 2, 0b010),      # trn1 v12.4s
            movz(0, 0x00),                         # scratch addr via sp
            add_imm(0, 31, 0),                     # x0 = sp
            neon_ld1_lane(13, 0, 0, load=0),       # st1 {v13.s}[0] (zero)
            neon3(13, 2, 2, 2, 0b10000),           # v13 = v2+v2 = 14s
            neon_ld1_lane(13, 2, 0, load=0),       # st1 {v13.s}[2], [x0]
            neon_movi(14, 0, 0b1110),              # movi v14.16b, #0
            neon_ld1_lane(14, 1, 0, load=1),       # ld1 {v14.s}[1], [x0]
            RET,
        ]
        cpu = run_words(words)
        lanes = lambda v: [(cpu.q[v] >> (i * 32)) & 0xFFFFFFFF
                           for i in range(4)]
        self.assertEqual(lanes(2), [7, 7, 7, 7])
        self.assertEqual(lanes(3), [12, 12, 12, 12])
        f32 = lambda bits: struct.unpack("<f", struct.pack("<I", bits))[0]
        self.assertEqual([f32(x) for x in lanes(6)], [1.5] * 4)
        self.assertEqual([f32(x) for x in lanes(7)], [2.5] * 4)
        self.assertEqual(lanes(8), [7, 7, 7, 7])
        self.assertEqual(lanes(9), [7, 7, 7, 12])   # ext by one lane
        self.assertEqual(lanes(10), [7, 12, 7, 12])
        self.assertEqual(lanes(11), [7, 7, 12, 12])
        self.assertEqual(lanes(12), [7, 12, 7, 12])
        self.assertEqual(lanes(14), [0, 14, 0, 0])

    def test_host_trampoline_and_aapcs_stack_args(self):
        cpu = ARM64CPU()
        base = 0x10000
        words = [logical_reg(19, 31, 30, 1),      # mov x19, x30
                 BLR_X16,
                 logical_reg(30, 31, 19, 1), RET]  # mov x30, x19
        # blr x16 where x16 = host addr; host sums 10 args (2 on stack)
        cpu.mem.load(base, struct.pack("<%dI" % len(words), *words))
        cpu.sp = 0x80000
        cpu.x[16] = 0x500000
        cpu.register_host(0x500000,
                          lambda c: c.set_ret(sum(c.args(10))) or None)
        result = cpu.call(base, args=list(range(1, 11)))
        self.assertEqual(result, 55)

    def test_unsupported_instructions_report(self):
        for word, why in ((0xD4000001, "svc"),
                          (0xD53B0000, "mrs x0, unknown sysreg"),
                          (0x45C2B420, "sve2 bdep bit-permute")):
            cpu = ARM64CPU()
            cpu.mem.load(0x10000, struct.pack("<I", word))
            cpu.pc = 0x10000
            with self.assertRaises(UnsupportedInstruction) as ctx:
                cpu.step()
            self.assertEqual(ctx.exception.word, word)



# Instruction words below were assembled with
# clang --target=arm64-apple-macosx13.0 and read back with
# llvm-objdump, not hand-derived.
RET_WORD = 0xD65F03C0


def q_lanes(cpu, reg, fmt="<4i"):
    return struct.unpack(fmt, cpu.q[reg].to_bytes(16, "little"))


def set_q(cpu, reg, fmt, values):
    cpu.q[reg] = int.from_bytes(struct.pack(fmt, *values), "little")


class SystemPACAtomicsTest(unittest.TestCase):
    def test_tpidr_round_trip_and_sysregs(self):
        words = [0xD51BD040,          # msr tpidr_el0, x0
                 0xD53BD041,          # mrs x1, tpidr_el0
                 0xD53BD062,          # mrs x2, tpidrro_el0
                 0xD53B0023,          # mrs x3, ctr_el0
                 0xD53B00E4,          # mrs x4, dczid_el0
                 0xD53BE005,          # mrs x5, cntfrq_el0
                 0xD5033BBF, 0xD5033F9F, 0xD5033FDF,   # dmb/dsb/isb
                 RET_WORD]
        cpu = ARM64CPU()
        cpu.tpidrro_el0 = 0xABC000
        cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
        cpu.sp = 0x80000
        cpu.call(0x10000, args=[0x1234000])
        self.assertEqual(cpu.x[1], 0x1234000)
        self.assertEqual(cpu.tpidr_el0, 0x1234000)
        self.assertEqual(cpu.x[2], 0xABC000)
        self.assertNotEqual(cpu.x[3], 0)       # CTR_EL0 cache geometry
        self.assertEqual(cpu.x[4] & 0xF, 4)    # DCZID: 64-byte block
        self.assertEqual(cpu.x[5], cpu.cntfrq_el0)

    def test_dc_zva_zeroes_block(self):
        cpu = ARM64CPU()
        cpu.mem.write(0x20000, b"\xFF" * 192)
        words = [0xD50B7420, RET_WORD]          # dc zva, x0
        cpu.mem.load(0x10000, struct.pack("<2I", *words))
        cpu.sp = 0x80000
        cpu.call(0x10000, args=[0x20040])
        self.assertEqual(cpu.mem.read(0x20040, 64), bytes(64))
        self.assertEqual(cpu.mem.read(0x20000, 64), b"\xFF" * 64)
        self.assertEqual(cpu.mem.read(0x20080, 64), b"\xFF" * 64)

    def test_pac_identity_policy(self):
        # Signing/authentication are identity: the plain pointer
        # survives, pac_ops counts the instructions.  This asserts
        # the documented policy, not real authentication.
        words = [0xD503233F,          # paciasp
                 0xD50323BF,          # autiasp
                 0xDAC10020,          # pacia x0, x1
                 0xDAC11020,          # autia x0, x1
                 0xDAC143E0,          # xpaci x0
                 RET_WORD]
        cpu = run_words(words, args=[0x100000123, 0x55])
        self.assertEqual(cpu.x[0], 0x100000123)
        self.assertEqual(cpu.pac_ops, 5)

    def test_pac_branches_and_ldraa(self):
        # blraa x16, x17 -> host trampoline; retaa returns
        cpu = ARM64CPU()
        words = [logical_reg(19, 31, 30, 1),   # mov x19, x30
                 0xD73F0A11,          # blraa x16, x17 (rm=17, rn=16)
                 logical_reg(30, 31, 19, 1),   # mov x30, x19
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
        cpu.sp = 0x80000
        cpu.x[16] = 0x500000
        cpu.register_host(0x500000, lambda c: c.set_ret(99) or None)
        self.assertEqual(cpu.call(0x10000), 99)
        self.assertEqual(cpu.pac_ops, 1)
        # ldraa x0, [x1]
        cpu = ARM64CPU()
        cpu.mem.write_int(0x20000, 0xDEADBEEF, 8)
        cpu.mem.load(0x10000, struct.pack("<2I", 0xF8200420, RET_WORD))
        cpu.sp = 0x80000
        self.assertEqual(cpu.call(0x10000, args=[0, 0x20000]), 0xDEADBEEF)
        # retaa / retab return through x30
        for word in (0xD65F0BFF, 0xD65F0FFF):
            cpu = run_words([add_imm(0, 0, 7), word], args=[35])
            self.assertEqual(cpu.x[0], 42)

    def test_atomics_lse_cas_exclusive(self):
        cpu = ARM64CPU()
        cpu.mem.write_int(0x20000, 10, 8)
        cpu.mem.write_int(0x20008, 5, 4)
        words = [
            0xF8200041,               # ldadd x0, x1, [x2]  (x0=3)
            0xC8A07C41,               # cas x0, x1, [x2]    (expect 13)
            0xF8208041,               # swp x0, x1, [x2]
            RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
        cpu.sp = 0x80000
        cpu.x[0], cpu.x[1], cpu.x[2] = 3, 0, 0x20000
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()                    # ldadd: mem 10->13, x1=10
        self.assertEqual((cpu.x[1], cpu.mem.read_int(0x20000, 8)), (10, 13))
        cpu.x[0], cpu.x[1] = 13, 20
        cpu.step()                    # cas succeeds: mem=20, x0=13
        self.assertEqual((cpu.x[0], cpu.mem.read_int(0x20000, 8)), (13, 20))
        cpu.x[0] = 77
        cpu.step()                    # swp: mem=77, x1=20
        self.assertEqual((cpu.x[1], cpu.mem.read_int(0x20000, 8)), (20, 77))

        # exclusive success then failure after intervening store
        cpu = ARM64CPU()
        cpu.mem.write_int(0x20000, 1, 8)
        words = [0xC85F7C20,          # ldxr x0, [x1]
                 0xC8027C20,          # stxr w2, x0, [x1]
                 0xC85F7C20,          # ldxr x0, [x1]
                 0xC8027C20,          # stxr w2, x0, [x1]
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
        cpu.sp = 0x80000
        cpu.x[1] = 0x20000
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step(); cpu.x[0] = 2; cpu.step()
        self.assertEqual(cpu.x[2], 0)                 # stxr succeeded
        self.assertEqual(cpu.mem.read_int(0x20000, 8), 2)
        cpu.step()                                    # ldxr
        cpu.mem.write_int(0x20000, 9, 8)              # intervening store
        cpu.x[0] = 3; cpu.step()
        self.assertEqual(cpu.x[2], 1)                 # stxr failed
        self.assertEqual(cpu.mem.read_int(0x20000, 8), 9)

        # ldar/stlr + casp
        cpu = ARM64CPU()
        cpu.mem.write(0x20000, struct.pack("<qq", 11, 22))
        words = [0xC8DFFC20,          # ldar x0, [x1]
                 0x48207C82,          # casp x0,x1,x2,x3,[x4]
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<3I", *words))
        cpu.sp = 0x80000
        cpu.x[1] = 0x20000
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(cpu.x[0], 11)
        cpu.x[0], cpu.x[1] = 11, 22
        cpu.x[2], cpu.x[3], cpu.x[4] = 33, 44, 0x20000
        cpu.step()
        self.assertEqual(struct.unpack("<qq", cpu.mem.read(0x20000, 16)),
                         (33, 44))

    def test_scalar_fp_extras(self):
        cpu = ARM64CPU()
        words = [0x1F420C20,          # fmadd d0, d1, d2, d3
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<2I", *words))
        cpu.sp = 0x80000
        cpu.set_d(1, 2.0); cpu.set_d(2, 3.0); cpu.set_d(3, 4.0)
        cpu.pc = 0x10000; cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(cpu.get_d(0), 10.0)
        # adc/sbc carry
        cpu = ARM64CPU()
        cpu.c = 1
        words = [0x9A020020,          # adc x0, x1, x2
                 0xDA020020,          # sbc x0, x1, x2
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<3I", *words))
        cpu.sp = 0x80000
        cpu.x[1], cpu.x[2] = 10, 5
        cpu.pc = 0x10000; cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(cpu.x[0], 16)
        cpu.step()                    # sbc: 10 - 5 - (1-c) ; c still 1
        self.assertEqual(cpu.x[0], 5)
        # crc32 against a bitwise reference
        def crc32_ref(crc, data, poly):
            crc &= 0xFFFFFFFF
            for byte in data:
                crc ^= byte
                for _ in range(8):
                    crc = (crc >> 1) ^ (poly if crc & 1 else 0)
            return crc & 0xFFFFFFFF
        cpu = run_words([0x1AC24020, RET_WORD], args=[0, 0x12345678, 0xAB])
        # crc32b w0, w1, w2 with x0=0? args set x0..; w1=0x12345678 is
        # the accumulator input, w2=0xAB the byte
        self.assertEqual(cpu.x[0] & 0xFFFFFFFF,
                         crc32_ref(0x12345678, [0xAB], 0xEDB88320))
        cpu = run_words([0x1AC25020, RET_WORD], args=[0, 0, 0xAB])
        self.assertEqual(cpu.x[0] & 0xFFFFFFFF,
                         crc32_ref(0, [0xAB], 0x82F63B78))
        # fixed-point converts: scvtf d0, x1, #4 ; fcvtzs x0, d1, #4
        cpu = ARM64CPU()
        cpu.mem.load(0x10000, struct.pack("<3I", 0x9E42F020, RET_WORD, 0))
        cpu.sp = 0x80000
        cpu.x[1] = 24
        cpu.pc = 0x10000; cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(cpu.get_d(0), 1.5)
        cpu = ARM64CPU()
        cpu.mem.load(0x10000, struct.pack("<2I", 0x9E58F020, RET_WORD))
        cpu.sp = 0x80000
        cpu.set_d(1, 1.5)
        cpu.pc = 0x10000; cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(cpu.x[0], 24)


class NEONExtensionTest(unittest.TestCase):
    def run_neon(self, word, setup):
        cpu = ARM64CPU()
        cpu.mem.load(0x10000, struct.pack("<2I", word, RET_WORD))
        cpu.sp = 0x80000
        setup(cpu)
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        return cpu

    def test_shift_imm_and_narrow_widen(self):
        def setup(cpu):
            set_q(cpu, 1, "<4i", (1, -2, 3, 0x40000000))
        cpu = self.run_neon(0x4F235420, setup)        # shl.4s #3
        self.assertEqual(q_lanes(cpu, 0), (8, -16, 24, 0))
        cpu = self.run_neon(0x4F3E0420, setup)        # sshr.4s #2
        self.assertEqual(q_lanes(cpu, 0), (0, -1, 0, 0x10000000))
        cpu = self.run_neon(0x6F3E0420, setup)        # ushr.4s #2
        self.assertEqual(q_lanes(cpu, 0, "<4I"),
                         (0, 0x3FFFFFFF, 0, 0x10000000))
        def setup_h(cpu):
            set_q(cpu, 1, "<8h", (1, -2, 3, -4, 5, 6, 7, 8))
        cpu = self.run_neon(0x0F14A420, setup_h)      # sshll.4s #4
        self.assertEqual(q_lanes(cpu, 0), (16, -32, 48, -64))
        cpu = self.run_neon(0x0E612820, setup)        # xtn.4h
        self.assertEqual(q_lanes(cpu, 0, "<8h")[:4], (1, -2, 3, 0))
        def setup_big(cpu):
            set_q(cpu, 1, "<4i", (70000, -70000, 5, -5))
        cpu = self.run_neon(0x0E614820, setup_big)    # sqxtn.4h
        self.assertEqual(q_lanes(cpu, 0, "<8h")[:4],
                         (32767, -32768, 5, -5))

    def test_fp_vector_and_converts(self):
        def setup(cpu):
            set_q(cpu, 1, "<4f", (1.0, 2.0, 3.0, 4.0))
            set_q(cpu, 2, "<4f", (10.0, 20.0, 30.0, 40.0))
            set_q(cpu, 0, "<4f", (100.0, 100.0, 100.0, 100.0))
        cpu = self.run_neon(0x4E22D420, setup)        # fadd.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (11.0, 22.0, 33.0, 44.0))
        cpu = self.run_neon(0x4EA2D420, setup)        # fsub.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (-9.0, -18.0, -27.0, -36.0))
        cpu = self.run_neon(0x4E22CC20, setup)        # fmla.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (110.0, 140.0, 190.0, 260.0))
        cpu = self.run_neon(0x4FA21020, setup)        # fmla v2[1]=20
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (120.0, 140.0, 160.0, 180.0))
        cpu = self.run_neon(0x4F829820, setup)        # fmul v2[2]=30
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (30.0, 60.0, 90.0, 120.0))
        cpu = self.run_neon(0x6E22FC20, setup)        # fdiv.4s
        self.assertAlmostEqual(q_lanes(cpu, 0, "<4f")[0], 0.1, places=6)
        def setup_i(cpu):
            set_q(cpu, 1, "<4i", (1, -2, 3, 0))
        cpu = self.run_neon(0x4E21D820, setup_i)      # scvtf.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (1.0, -2.0, 3.0, 0.0))
        def setup_f(cpu):
            set_q(cpu, 1, "<4f", (1.9, -1.9, 3.5, 0.0))
        cpu = self.run_neon(0x4EA1B820, setup_f)      # fcvtzs.4s
        self.assertEqual(q_lanes(cpu, 0), (1, -1, 3, 0))
        cpu = self.run_neon(0x0E617820, setup_f)      # fcvtl.2d
        self.assertEqual(struct.unpack("<2d", cpu.q[0].to_bytes(16, "little")),
                         (1.899999976158142, -1.899999976158142))
        def setup_d(cpu):
            cpu.q[1] = int.from_bytes(struct.pack("<2d", 1.5, -2.5), "little")
        cpu = self.run_neon(0x0E616820, setup_d)      # fcvtn.2s
        self.assertEqual(q_lanes(cpu, 0, "<4f")[:2], (1.5, -2.5))

    def test_int_three_same_and_by_element(self):
        def setup(cpu):
            set_q(cpu, 1, "<4i", (10, -3, 7, 0))
            set_q(cpu, 2, "<4i", (1, 2, 3, 4))
        cpu = self.run_neon(0x6EA28C20, setup)        # cmeq.4s
        self.assertEqual(q_lanes(cpu, 0, "<4I"), (0, 0, 0, 0))
        cpu = self.run_neon(0x4EA23420, setup)        # cmgt.4s
        self.assertEqual(q_lanes(cpu, 0, "<4I"),
                         (0xFFFFFFFF, 0, 0xFFFFFFFF, 0))
        cpu = self.run_neon(0x4EA09820, setup)        # cmeq #0
        self.assertEqual(q_lanes(cpu, 0, "<4I"), (0, 0, 0, 0xFFFFFFFF))
        cpu = self.run_neon(0x4EA20420, setup)        # shadd.4s
        self.assertEqual(q_lanes(cpu, 0), (5, -1, 5, 2))
        cpu = self.run_neon(0x4EA26420, setup)        # smax.4s
        self.assertEqual(q_lanes(cpu, 0), (10, 2, 7, 4))
        def setup_shift(cpu):
            set_q(cpu, 1, "<4i", (1, 16, -8, 3))
            set_q(cpu, 2, "<4i", (2, -2, -1, 0))
        cpu = self.run_neon(0x4EA24420, setup_shift)  # sshl.4s
        self.assertEqual(q_lanes(cpu, 0), (4, 4, -4, 3))
        cpu = self.run_neon(0x4FA28820, setup)        # mul v2[3]=4
        self.assertEqual(q_lanes(cpu, 0), (40, -12, 28, 0))
        def setup_dot(cpu):
            set_q(cpu, 1, "<16b", tuple(range(16)))
            set_q(cpu, 2, "<16b", (1,) * 16)
            set_q(cpu, 0, "<4i", (100, 100, 100, 100))
        cpu = self.run_neon(0x4E829420, setup_dot)    # sdot.4s
        self.assertEqual(q_lanes(cpu, 0), (106, 122, 138, 154))
        cpu = self.run_neon(0x6E829420, setup_dot)    # udot.4s
        self.assertEqual(q_lanes(cpu, 0), (106, 122, 138, 154))

    def test_tbl_reductions_pairwise_misc(self):
        def setup_tbl(cpu):
            set_q(cpu, 1, "<16B", tuple(range(16)))
            set_q(cpu, 2, "<16B", tuple(range(16, 32)))
            set_q(cpu, 3, "<16B", (0, 17, 31, 32, 255, 5, 6, 7,
                                   8, 9, 10, 11, 12, 13, 14, 15))
        cpu = self.run_neon(0x4E032020, setup_tbl)    # tbl {v1,v2}, v3
        self.assertEqual(q_lanes(cpu, 0, "<16B")[:6], (0, 17, 31, 0, 0, 5))
        def setup_i(cpu):
            set_q(cpu, 1, "<4i", (1, 2, 3, 4))
            set_q(cpu, 2, "<4i", (10, 20, 30, 40))
        cpu = self.run_neon(0x4EB1B820, setup_i)      # addv.4s
        self.assertEqual(cpu.get_s(0), struct.unpack("<f", struct.pack("<i", 10))[0])
        cpu = self.run_neon(0x4EB0A820, setup_i)      # smaxv.4s
        self.assertEqual(struct.unpack("<i", struct.pack("<f", cpu.get_s(0)))[0], 4)
        cpu = self.run_neon(0x4EA2BC20, setup_i)      # addp.4s
        self.assertEqual(q_lanes(cpu, 0), (3, 7, 30, 70))
        def setup_f(cpu):
            set_q(cpu, 1, "<4f", (1.0, 2.0, 3.0, 4.0))
            set_q(cpu, 2, "<4f", (10.0, 20.0, 30.0, 40.0))
        cpu = self.run_neon(0x6E30F820, setup_f)      # fmaxv.4s
        self.assertEqual(cpu.get_s(0), 4.0)
        cpu = self.run_neon(0x6E22D420, setup_f)      # faddp.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (3.0, 7.0, 30.0, 70.0))
        def setup_bytes(cpu):
            set_q(cpu, 1, "<16B", (0x0F, 0xF0) + (0,) * 14)
        cpu = self.run_neon(0x4E205820, setup_bytes)  # cnt.16b
        self.assertEqual(q_lanes(cpu, 0, "<16B")[:2], (4, 4))
        def setup_neg(cpu):
            set_q(cpu, 1, "<4i", (-1, 2, -3, 4))
        cpu = self.run_neon(0x4EA0B820, setup_neg)    # abs.4s
        self.assertEqual(q_lanes(cpu, 0), (1, 2, 3, 4))
        cpu = self.run_neon(0x6EA0B820, setup_neg)    # neg.4s
        self.assertEqual(q_lanes(cpu, 0), (1, -2, 3, -4))
        cpu = self.run_neon(0x6EA04820, setup_neg)    # clz.4s
        self.assertEqual(q_lanes(cpu, 0), (0, 30, 0, 29))

    def test_vector_logical_ops(self):
        # encodings assembled with clang (see /tmp probe in commit
        # history): and/bic/orr/orn/eor/bsl/bit/bif .16b v0,v1,v2
        def setup(cpu):
            cpu.q[0] = 0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
            cpu.q[1] = 0xFF00FF00FF00FF00FF00FF00FF00FF00
            cpu.q[2] = 0x0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F
        cases = {
            0x4E221C20: 0x0F000F000F000F000F000F000F000F00,   # and
            0x4E621C20: 0xF000F000F000F000F000F000F000F000,   # bic
            0x4EA21C20: 0xFF0FFF0FFF0FFF0FFF0FFF0FFF0FFF0F,   # orr
            0x4EE21C20: 0xFFF0FFF0FFF0FFF0FFF0FFF0FFF0FFF0,   # orn
            0x6E221C20: 0xF00FF00FF00FF00FF00FF00FF00FF00F,   # eor
            0x6E621C20: 0xAF05AF05AF05AF05AF05AF05AF05AF05,   # bsl
            0x6EA21C20: 0xAFA0AFA0AFA0AFA0AFA0AFA0AFA0AFA0,   # bit
            0x6EE21C20: 0xFA0AFA0AFA0AFA0AFA0AFA0AFA0AFA0A,   # bif
        }
        for word, expected in cases.items():
            cpu = self.run_neon(word, setup)
            self.assertEqual(cpu.q[0], expected, hex(word))

    def test_copy_and_structure_ldst(self):
        def setup(cpu):
            set_q(cpu, 0, "<4i", (1, 2, 3, 4))
            cpu.x[1] = 99
        cpu = self.run_neon(0x4E141C20, setup)        # ins v0.s[2], w1
        self.assertEqual(q_lanes(cpu, 0), (1, 2, 99, 4))
        def setup2(cpu):
            set_q(cpu, 0, "<4i", (1, 2, 3, 4))
            set_q(cpu, 1, "<4i", (10, 20, 30, 40))
        cpu = self.run_neon(0x6E0C6420, setup2)       # ins v0.s[1], v1.s[3]
        self.assertEqual(q_lanes(cpu, 0), (1, 40, 3, 4))
        cpu = self.run_neon(0x4E040C20, setup)        # dup.4s v0, w1
        self.assertEqual(q_lanes(cpu, 0), (99, 99, 99, 99))
        cpu = self.run_neon(0x0E143C20, setup2)       # umov w0, v1.s[2]
        self.assertEqual(cpu.x[0], 30)
        # ld4/st4 interleave round trip
        cpu = ARM64CPU()
        data = struct.pack("<16i", *range(16))
        cpu.mem.write(0x20000, data)
        words = [0x4C400800,          # ld4.4s {v0..v3}, [x0]
                 0x4C000800,          # st4.4s {v0..v3}, [x0] (x0 moved)
                 RET_WORD]
        cpu.mem.load(0x10000, struct.pack("<3I", *words))
        cpu.sp = 0x80000
        cpu.x[0] = 0x20000
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(q_lanes(cpu, 0), (0, 4, 8, 12))
        self.assertEqual(q_lanes(cpu, 1), (1, 5, 9, 13))
        cpu.x[0] = 0x21000
        cpu.step()
        self.assertEqual(cpu.mem.read(0x21000, 64), data)
        # ld1r replicate
        cpu = ARM64CPU()
        cpu.mem.write_int(0x20000, 42, 4)
        cpu.mem.load(0x10000, struct.pack("<2I", 0x4D40C800, RET_WORD))
        cpu.sp = 0x80000
        cpu.x[0] = 0x20000
        cpu.pc = 0x10000
        cpu.x[30] = 0x30000
        cpu.hosts[0x30000] = lambda c: setattr(c, "halted", True)
        cpu.step()
        self.assertEqual(q_lanes(cpu, 0), (42, 42, 42, 42))


class ChainedFixupEncodingTest(unittest.TestCase):
    """Synthetic chained-fixup pages using the encodings measured
    from ld64.lld output (next=stride/4, bind addend at bits31-24,
    auth entries, multi-start overflow)."""

    def make_image(self, fmt, page_starts, overflow=(), imports=None):
        from macho_loader import ChainedFixups, MachOImage, Segment
        img = MachOImage.__new__(MachOImage)
        img.segments = [Segment("__DATA", 0x8000, 0x4000, 0, 0x4000,
                                3, 3, 0)]
        img.chained_fixups = ChainedFixups(dataoff=0, datasize=0)
        img.chained_fixups.imports = imports or [
            {"name": "_host_fn", "lib_ordinal": 1, "weak_import": False,
             "addend": 0}]
        img.chained_fixups.segments = [{
            "seg_index": 0, "page_size": 0x4000, "pointer_format": fmt,
            "page_starts": list(page_starts),
            "overflow_starts": list(overflow)}]
        return img

    def resolve(self, img, image, load_base=0x100000000):
        plan = [{"symbol": "_host_fn", "stub_addr": 0x7F0000000000}]
        return img.resolve_chained_fixups(image, 0x8000, load_base, plan)

    def test_arm64e_auth_bind_and_rebase(self):
        img = self.make_image(1, [0])
        image = bytearray(0x4000)
        # auth bind at 0: bind|auth|next=2 (stride 8)|ordinal 0,
        # diversity/key bits set (ignored under identity policy)
        struct.pack_into("<Q", image, 0,
                         (1 << 63) | (1 << 62) | (2 << 51)
                         | (0x1234 << 32) | (8 << 24) | 0)
        # auth rebase at 8: auth, target offset 0x1234 from base
        struct.pack_into("<Q", image, 8, (1 << 62) | 0x1234)
        report = self.resolve(img, image)
        self.assertEqual(report["bound"], 1)
        self.assertEqual(report["rebased"], 1)
        self.assertEqual(report["auth_resolved"], 2)
        self.assertEqual(struct.unpack_from("<Q", image, 0)[0],
                         0x7F0000000000 + 8)
        self.assertEqual(struct.unpack_from("<Q", image, 8)[0],
                         0x100000000 + 0x1234)

    def test_ptr64_bind_addends_and_rebase(self):
        imports = [{"name": "_host_fn", "lib_ordinal": 1,
                    "weak_import": False, "addend": -16}]
        img = self.make_image(2, [0], imports=imports)
        image = bytearray(0x4000)
        struct.pack_into("<Q", image, 0,
                         (1 << 63) | (2 << 51) | (32 << 24) | 0)
        struct.pack_into("<Q", image, 8, 0x2345)   # rebase target36
        report = self.resolve(img, image)
        self.assertEqual((report["bound"], report["rebased"]), (1, 1))
        self.assertEqual(struct.unpack_from("<Q", image, 0)[0],
                         0x7F0000000000 + 32 - 16)
        # slide = load_base - preferred_base (0x8000 here)
        self.assertEqual(struct.unpack_from("<Q", image, 8)[0],
                         0x2345 + 0x100000000 - 0x8000)

    def test_multi_start_overflow_page(self):
        img = self.make_image(2, [0xFFFE],
                              overflow=[0x0000, 0x8010])
        image = bytearray(0x4000)
        struct.pack_into("<Q", image, 0, (1 << 63) | 0)      # bind
        struct.pack_into("<Q", image, 0x10, 0x100)           # rebase
        report = self.resolve(img, image)
        self.assertEqual(report["multi_start_pages"], 1)
        self.assertEqual((report["bound"], report["rebased"]), (1, 1))
        self.assertEqual(struct.unpack_from("<Q", image, 0x10)[0],
                         0x100 + 0x100000000 - 0x8000)

    def test_unknown_format_left_untouched(self):
        img = self.make_image(9, [0])
        image = bytearray(0x4000)
        struct.pack_into("<Q", image, 0, 0x1122334455667788)
        report = self.resolve(img, image)
        self.assertEqual(report["unknown_format_pages"], 1)
        self.assertEqual(struct.unpack_from("<Q", image, 0)[0],
                         0x1122334455667788)


class MachORuntimeSampleTest(unittest.TestCase):
    """Real Mach-O sample (clang + ld64.lld) driven end-to-end.
    Skipped as not-run when the toolchain is unavailable."""

    @classmethod
    def setUpClass(cls):
        import os
        import tempfile
        import build_sample_macho
        cls._tmp = tempfile.TemporaryDirectory()
        cls.chained = build_sample_macho.build(
            os.path.join(cls._tmp.name, "chained"))
        if cls.chained is None:
            raise unittest.SkipTest(
                "clang/ld64.lld unavailable -- Mach-O sample not-run")
        cls.nochain = build_sample_macho.build(
            os.path.join(cls._tmp.name, "nochain"), chained=False)
        cls.arm64e = build_sample_macho.build(
            os.path.join(cls._tmp.name, "arm64e"), arm64e=True)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def load(self, path, load_base=0x100000000):
        from macho_runtime import MachORuntime
        with open(path, "rb") as f:
            data = f.read()
        rt = MachORuntime()
        report = rt.load_macho(data, load_base=load_base)
        return rt, report

    def drive_effect(self, rt):
        from native_host import NativeAEHost
        host = NativeAEHost(rt, rt.resolve_export("_EffectMain"))
        self.assertIn("GainInvert", host.about())
        host.global_setup()
        params = host.params_setup()
        self.assertEqual([p.name for p in params],
                         ["Input", "Gain", "Invert", "Channels"])
        self.assertEqual(params[3].extra.get("names"),
                         "All|Red|Green|Blue")
        pixels = [(1.0, 0.25, 0.5, 0.75), (0.5, 0.0, 1.0, 0.2)]
        out = host.render(pixels, 2, 1)
        self.assertEqual(out[0], pixels[0])          # default identity
        host.set_param("Gain", 2.0)
        host.set_param("Invert", 1)
        out = host.render(pixels, 2, 1)
        self.assertEqual(out[0], (1.0, 1.5, 1.0, 0.5))
        self.assertEqual(out[1][:3], (0.5, 2.0, 0.0))
        host.set_param("Channels", 2)                # Red only
        out = host.render(pixels, 2, 1)
        self.assertEqual(out[0], (1.0, 1.5, 1.0, 1.5))
        # wider frame exercises the vectorised (ld4/st4) render loop
        out = host.render([(1.0, 0.25, 0.5, 0.75)] * 256, 16, 16)
        self.assertTrue(all(px == (1.0, 1.5, 1.0, 1.5) for px in out))
        self.assertEqual(host.call_log[:3],
                         ["ABOUT", "GLOBAL_SETUP", "PARAMS_SETUP"])
        self.assertIn("RENDER", host.call_log)
        return host

    def test_effectmain_chained_fixups(self):
        rt, report = self.load(self.chained)
        self.assertGreater(report["chained_fixups"]["bound"], 0)
        self.assertGreater(report["chained_fixups"]["rebased"], 0)
        self.assertEqual(report["chained_fixups"]["unresolved_binds"], 0)
        self.assertEqual(report["missing_imports"], [])
        self.assertEqual(report["objc_classes"], ["SampleGreeter"])
        self.assertEqual(report["init_funcs_called"], 1)
        self.assertEqual(report["tls_descriptors"], 2)
        self.drive_effect(rt)
        for symbol in ("_malloc", "_free", "_memcpy", "_snprintf"):
            self.assertIn(symbol, rt.import_calls)
        self.assertEqual(rt.missing_imports, [])
        self.assertEqual(rt.missing_objc_methods, [])

    def test_effectmain_rebased_load_base(self):
        rt, report = self.load(self.chained, load_base=0x123400000)
        self.assertEqual(report["slide"], hex(0x123400000))
        self.drive_effect(rt)

    def test_effectmain_classic_binds(self):
        rt, report = self.load(self.nochain)
        self.assertGreater(report["binds_written"], 0)
        self.assertEqual(report["missing_imports"], [])
        self.drive_effect(rt)

    def test_effectmain_arm64e_pac_code(self):
        rt, report = self.load(self.arm64e)
        self.assertEqual(report["missing_imports"], [])
        self.drive_effect(rt)
        self.assertGreater(rt.cpu.pac_ops, 0)

    def test_tls_isolation_between_threads(self):
        rt, _report = self.load(self.chained)
        probe = rt.resolve_export("_SampleTLSProbe")
        self.assertEqual(rt.call_guest(probe, [0]), 4101)
        self.assertEqual(rt.call_guest(probe, [0]), 4102)
        tpidr_main = rt.cpu.tpidr_el0
        rt.switch_thread(1)
        self.assertNotEqual(rt.cpu.tpidr_el0, tpidr_main)
        self.assertEqual(rt.call_guest(probe, [0]), 4101)   # fresh TLS
        rt.switch_thread(0)
        self.assertEqual(rt.cpu.tpidr_el0, tpidr_main)
        self.assertEqual(rt.call_guest(probe, [1]), 4203)
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleTLSAddrDiff"), []), 8)

    def test_objc_dispatch(self):
        rt, _report = self.load(self.chained)
        # init sets _base=40; addToBase:2 = 42; +classValue = 7
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleObjCProbe"), []), 49)
        self.assertIn("_objc_msgSend", rt.import_calls)
        self.assertIn("_objc_alloc_init", rt.import_calls)
        self.assertEqual(rt.missing_objc_methods, [])

    def test_neon_atomic_pac_canary_heap_probes(self):
        rt, _report = self.load(self.chained)
        inp = rt.alloc_bytes(struct.pack("<4f", 0.25, 0.5, 0.75, 1.0))
        out = rt.alloc(16)
        rt.call_guest(rt.resolve_export("_SampleNeonProbe"),
                      [inp, out, 2.0])
        self.assertEqual(struct.unpack("<4f", rt.mem.read(out, 16)),
                         (1.75, 1.5, 1.25, 1.0))
        ints = rt.alloc_bytes(struct.pack("<4i", 1, 2, 3, 4))
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleNeonReduce"), [ints]),
            10)
        atomic = rt.resolve_export("_SampleAtomicProbe")
        self.assertEqual(rt.call_guest(atomic, [5]), 6)
        self.assertEqual(rt.call_guest(atomic, [5]), 12)
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SamplePACProbe"), [777]),
            777)
        self.assertGreaterEqual(rt.cpu.pac_ops, 2)
        text = rt.alloc_cstr("hello")
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleCanaryProbe"), [text]),
            5 + ord("h"))
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleHeapProbe"), [10]),
            285)
        self.assertEqual(
            rt.call_guest(rt.resolve_export("_SampleInitProbe"), []), 1234)

    def test_missing_import_recorded_not_faked(self):
        rt, _report = self.load(self.chained)
        stub = rt._import_stub("_definitely_not_a_real_symbol")
        self.assertIn("_definitely_not_a_real_symbol", rt.missing_imports)
        self.assertEqual(rt.call_guest(stub, []), 0)


# ----------------------------------------------------------------------
# Slice B: FP16/BF16, SVE/SME subset, guest C++ exceptions, ObjC
# categories/protocols/weak.  Instruction words were assembled with
# clang -march=armv9-a+sve+sme and read back with llvm-objdump;
# Mach-O samples are original sources compiled in a temp dir.
def run_sve_words(words, setup=None, args=()):
    cpu = ARM64CPU()
    cpu.mem.load(0x10000, struct.pack("<%dI" % len(words), *words))
    cpu.sp = 0x80000
    if setup:
        setup(cpu)
    cpu.call(0x10000, args, max_steps=100000)
    return cpu


def h_bits(value):
    return struct.unpack("<H", struct.pack("<e", value))[0]


def bf_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0] >> 16


class FP16BF16Test(unittest.TestCase):
    def test_scalar_fp16(self):
        def setup(cpu):
            cpu.set_h(1, 1.5)
            cpu.set_h(2, 2.25)
        # fadd h0,h1,h2 ; fcvt s4,h0 ; fmul h3,h0,h0 ; ret
        cpu = run_sve_words([0x1EE22820, 0x1EE24004, 0x1EE00803,
                         RET_WORD], setup)
        self.assertEqual(cpu.get_h(0), 3.75)
        self.assertEqual(cpu.get_s(4), 3.75)
        self.assertEqual(cpu.get_h(3), 14.0625)
        # scvtf h0,w1 ; fcvtzs w2,h0 ; fcmp h0,#0.0 ; fcsel h3,h0,h1,gt
        cpu = run_sve_words([0x1EE20020, 0x1EF80002, 0x1EE02008,
                         0x1EE1CC03, RET_WORD],
                        lambda c: (c.set_x(1, 7), c.set_h(1, 9.0)))
        self.assertEqual(cpu.get_h(0), 7.0)
        self.assertEqual(cpu.x[2], 7)
        self.assertEqual(cpu.get_h(3), 7.0)
        # fmadd h0,h1,h2,h3 = 1.5*2.25+0.5
        cpu = run_sve_words([0x1FC20C20, RET_WORD],
                        lambda c: (c.set_h(1, 1.5), c.set_h(2, 2.25),
                                   c.set_h(3, 0.5)))
        self.assertEqual(cpu.get_h(0), 3.875)
        # bfcvt h0,s1 (BF16 result in h register)
        cpu = run_sve_words([0x1E634020, RET_WORD],
                        lambda c: c.set_s(1, 1.5))
        self.assertEqual(cpu.q[0] & 0xFFFF, bf_bits(1.5))

    def test_neon_fp16(self):
        def setup(cpu):
            set_q(cpu, 1, "<8e", [float(i) for i in range(8)])
            set_q(cpu, 2, "<8e", [0.5] * 8)
        cpu = run_sve_words([0x4E421420, RET_WORD], setup)   # fadd v0.8h
        self.assertEqual(q_lanes(cpu, 0, "<8e"),
                         tuple(i + 0.5 for i in range(8)))
        cpu = run_sve_words([0x0E217820, RET_WORD], setup)   # fcvtl v0.4s
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (0.0, 1.0, 2.0, 3.0))
        cpu = run_sve_words([0x4E30F820, RET_WORD], setup)   # fmaxv h0
        self.assertEqual(cpu.get_h(0), 7.0)
        cpu = run_sve_words([0x5E30D820, RET_WORD], setup)   # faddp h0,v1.2h
        self.assertEqual(cpu.get_h(0), 1.0)
        # fmul v0.8h, v1.8h, v2.h[3] with v2.h[3]=0.5
        cpu = run_sve_words([0x4F329020, RET_WORD], setup)
        self.assertEqual(q_lanes(cpu, 0, "<8e"),
                         tuple(i * 0.5 for i in range(8)))
        # fmov v0.8h, #1.0
        cpu = run_sve_words([0x4F03FE00, RET_WORD])
        self.assertEqual(q_lanes(cpu, 0, "<8e"), (1.0,) * 8)
        # scvtf v0.8h, v1.8h, #3 (fixed point): lanes are i<<3
        def setup2(cpu):
            set_q(cpu, 1, "<8h", [i << 3 for i in range(8)])
        cpu = run_sve_words([0x4F1DE420, RET_WORD], setup2)
        self.assertEqual(q_lanes(cpu, 0, "<8e"),
                         tuple(float(i) for i in range(8)))

    def test_bf16(self):
        def setup(cpu):
            set_q(cpu, 1, "<8H", [bf_bits(float(i + 1))
                                  for i in range(8)])
            set_q(cpu, 2, "<8H", [bf_bits(2.0)] * 8)
            set_q(cpu, 0, "<4f", [0.0] * 4)
        cpu = run_sve_words([0x6E42FC20, RET_WORD], setup)   # bfdot
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (6.0, 14.0, 22.0, 30.0))
        cpu = run_sve_words([0x2EC2FC20, RET_WORD], setup)   # bfmlalb
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (2.0, 4.0, 6.0, 8.0))
        cpu = run_sve_words([0x6EC2FC20, RET_WORD], setup)   # bfmlalt
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (10.0, 12.0, 14.0, 16.0))
        cpu = run_sve_words([0x6E42EC20, RET_WORD], setup)   # bfmmla
        self.assertEqual(q_lanes(cpu, 0, "<4f"),
                         (20.0, 20.0, 52.0, 52.0))
        # bfcvtn v0.4h, v1.4s
        cpu = run_sve_words([0x0EA16820, RET_WORD],
                        lambda c: set_q(c, 1, "<4f",
                                        [1.0, 2.0, 3.0, 4.0]))
        self.assertEqual(
            struct.unpack("<4H", cpu.q[0].to_bytes(16, "little")[:8]),
            tuple(bf_bits(float(i)) for i in (1, 2, 3, 4)))
        # bfdot by element: v0.4s += pairs(v1) . v2.2h[1]=(2,2)
        cpu = run_sve_words([0x4F62F020, RET_WORD], setup)
        self.assertEqual(q_lanes(cpu, 0, "<4f"), (6.0, 14.0, 22.0, 30.0))


class SVESMETest(unittest.TestCase):
    def test_predicates_and_counts(self):
        # ptrue p0.b ; whilelt p1.s, x0, x1 (0..3) ; cntb x2 ; ret
        cpu = run_sve_words([0x2518E3E0, 0x25A11401, 0x0420E3E2,
                         RET_WORD], args=(0, 3))
        self.assertEqual(cpu.p[0], 0xFFFF)
        self.assertEqual(cpu.p[1], 0x0111)
        self.assertEqual(cpu.x[2], 16)
        # ptrue p0.b, vl2 ; pfalse p1.b
        cpu = run_sve_words([0x2518E040, 0x2518E401, RET_WORD])
        self.assertEqual(cpu.p[0], 0b11)
        self.assertEqual(cpu.p[1], 0)
        # incb x0 (100 -> 116) ; rdvl x1, #2 (=32)
        cpu = run_sve_words([0x0430E3E0, 0x04BF5041, RET_WORD],
                        lambda c: c.set_x(0, 100))
        self.assertEqual((cpu.x[0], cpu.x[1]), (116, 32))

    def test_predicated_arith_and_compare(self):
        def setup(cpu):
            cpu.p[0] = 0x0101                # s lanes 0,2 active
            cpu.z[0] = sum(i << (32 * i) for i in range(4))
            cpu.z[1] = sum(10 << (32 * i) for i in range(4))
        # add z0.s, p0/m, z0.s, z1.s
        cpu = run_sve_words([0x04800020, RET_WORD], setup)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [10, 1, 12, 3])
        # fadd z0.s, p0/m, z0.s, z1.s with all lanes active
        def setup2(cpu):
            cpu.p[0] = 0xFFFF
            cpu.z[0] = sum(struct.unpack("<I", struct.pack(
                "<f", float(i)))[0] << (32 * i) for i in range(4))
            cpu.z[1] = sum(struct.unpack("<I", struct.pack(
                "<f", 0.5))[0] << (32 * i) for i in range(4))
        cpu = run_sve_words([0x65808020, RET_WORD], setup2)
        self.assertEqual([struct.unpack("<f", struct.pack(
            "<I", (cpu.z[0] >> (32 * i)) & 0xFFFFFFFF))[0]
            for i in range(4)], [0.5, 1.5, 2.5, 3.5])
        # cmplt p0.s, p1/z, z2.s, z3.s (canonical cmpgt swapped)
        word = 0x248694F4 & ~((31 << 16) | (7 << 10) | (31 << 5) | 15) \
            | (2 << 16) | (1 << 10) | (3 << 5)
        def setup3(cpu):
            cpu.p[1] = 0xFFFF
            cpu.z[2] = sum(i << (32 * i) for i in range(4))
            cpu.z[3] = sum(2 << (32 * i) for i in range(4))
        cpu = run_sve_words([word, RET_WORD], setup3)
        self.assertEqual(cpu.p[0], 0x0011)
        # dup z0.s, w1 ; index z1.s, #0, #1
        cpu = run_sve_words([0x05A03820, 0x04A14001, RET_WORD],
                            args=(0, 7))
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [7, 7, 7, 7])
        self.assertEqual([(cpu.z[1] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [0, 1, 2, 3])

    def test_ldst_contiguous(self):
        def setup(cpu):
            cpu.p[0] = 0xFFFF
            cpu.set_x(1, 0x20000)
            cpu.mem.write(0x20000, struct.pack("<4I", 1, 2, 3, 4))
        # ld1w {z0.s}, p0/z, [x1]
        cpu = run_sve_words([0xA540A020, RET_WORD], setup)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [1, 2, 3, 4])
        # st1w {z0.s}, p0, [x1] after ld1w, memory unchanged values
        cpu = run_sve_words([0xA540A020, 0xE540E020, RET_WORD], setup)
        self.assertEqual(struct.unpack(
            "<4I", cpu.mem.read(0x20000, 16)), (1, 2, 3, 4))

    def test_sme_outer_product_and_mova(self):
        def setup(cpu):
            cpu.p[0] = cpu.p[1] = 0xFFFF
            cpu.z[0] = sum(struct.unpack("<I", struct.pack(
                "<f", float(i + 1)))[0] << (32 * i) for i in range(4))
            cpu.z[1] = sum(struct.unpack("<I", struct.pack(
                "<f", float(10 * (i + 1))))[0] << (32 * i)
                for i in range(4))
        # smstart ; zero {za} ; fmopa za0.s,p0/m,p1/m,z0.s,z1.s ;
        # mova z2.s, p0/m, za0h.s[w12, 1] ; smstop
        cpu = run_sve_words([0xD503477F, 0xC00800FF, 0x80812000,
                         0xC0820022, 0xD503467F, RET_WORD], setup)
        self.assertFalse(cpu.streaming_mode)
        self.assertFalse(cpu.za_enabled)
        self.assertEqual([struct.unpack("<f", struct.pack(
            "<I", (cpu.z[2] >> (32 * i)) & 0xFFFFFFFF))[0]
            for i in range(4)], [20.0, 40.0, 60.0, 80.0])
        # smopa za0.s, p0/m, p1/m, z0.b, z1.b
        def setup2(cpu):
            cpu.p[0] = cpu.p[1] = 0xFFFF
            cpu.z[0] = sum((i + 1) << (8 * i) for i in range(16))
            cpu.z[1] = sum(2 << (8 * i) for i in range(16))
        cpu = run_sve_words([0xC00800FF, 0xA0812000, RET_WORD], setup2)
        rows = [[struct.unpack("<i", struct.pack("<I", v))[0]
                 for v in row] for row in cpu._za_tile(0, 32)]
        self.assertEqual(rows[0], [20, 20, 20, 20])
        self.assertEqual(rows[3], [116, 116, 116, 116])

    def test_sve_gather_scatter(self):
        # ld1w {z0.s}, p0/z, [x0, z1.s, uxtw #2]
        def setup(cpu):
            cpu.p[0] = 0xFFFF
            cpu.set_x(0, 0x30000)
            cpu.z[1] = sum(i << (32 * i) for i in range(4))
            for i in range(8):
                cpu.mem.write_int(0x30000 + 4 * i, 100 + i, 4)
        cpu = run_sve_words([0x85214000, RET_WORD], setup)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [100, 101, 102, 103])
        # predicate zeroing: only lane 1 active
        def setup2(cpu):
            setup(cpu)
            cpu.p[0] = 0x0010
        cpu = run_sve_words([0x85214000, RET_WORD], setup2)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [0, 101, 0, 0])
        # ld1b {z0.d}, p0/z, [x0, z1.d] with sign-extending ld1sb
        def setup3(cpu):
            cpu.p[0] = 0xFFFF
            cpu.set_x(0, 0x30000)
            cpu.z[1] = 0 | (1 << 64)
            cpu.mem.write(0x30000, bytes([0x80, 0x7F]))
        cpu = run_sve_words([0xC441C000, RET_WORD], setup3)
        self.assertEqual([cpu.z[0] & MASK64, cpu.z[0] >> 64],
                         [0x80, 0x7F])
        cpu = run_sve_words([0xC4418000, RET_WORD], setup3)
        self.assertEqual([cpu.z[0] & MASK64, cpu.z[0] >> 64],
                         [MASK64 - 0x7F, 0x7F])
        # sxtw negative index: ld1b {z0.s}, p0/z, [x0, z1.s, sxtw]
        def setup4(cpu):
            cpu.p[0] = 0xFFFF
            cpu.set_x(0, 0x30010)
            cpu.z[1] = sum(((i - 2) & 0xFFFFFFFF) << (32 * i)
                           for i in range(4))
            cpu.mem.write(0x3000E, bytes([10, 11, 12, 13, 14]))
        cpu = run_sve_words([0x84414000, RET_WORD], setup4)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [10, 11, 12, 13])
        # vector+imm: ld1w {z0.s}, p0/z, [z1.s, #8]
        def setup5(cpu):
            cpu.p[0] = 0xFFFF
            cpu.z[1] = sum((0x30000 + 4 * i) << (32 * i)
                           for i in range(4))
            for i in range(8):
                cpu.mem.write_int(0x30000 + 4 * i, 200 + i, 4)
        cpu = run_sve_words([0x8522C020, RET_WORD], setup5)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [202, 203, 204, 205])
        # scatter: st1w {z0.s}, p0, [x0, z1.s, uxtw #2] reversed
        def setup6(cpu):
            cpu.p[0] = 0xFFFF
            cpu.set_x(0, 0x30000)
            cpu.z[0] = sum((10 + i) << (32 * i) for i in range(4))
            cpu.z[1] = sum((3 - i) << (32 * i) for i in range(4))
        cpu = run_sve_words([0xE5618000, RET_WORD], setup6)
        self.assertEqual([cpu.mem.read_int(0x30000 + 4 * i, 4)
                          for i in range(4)], [13, 12, 11, 10])
        # scatter vector+imm: st1b {z0.d}, p0, [z1.d, #5]
        def setup7(cpu):
            cpu.p[0] = 0xFFFF
            cpu.z[0] = 0xAA | (0xBB << 64)
            cpu.z[1] = 0x30000 | (0x30010 << 64)
        cpu = run_sve_words([0xE445A020, RET_WORD], setup7)
        self.assertEqual(cpu.mem.read_int(0x30005, 1), 0xAA)
        self.assertEqual(cpu.mem.read_int(0x30015, 1), 0xBB)
        # ldff1b {z0.d}, p0/z, [x0, z1.d] executes as ld1b
        cpu = run_sve_words([0xC441E000, RET_WORD], setup3)
        self.assertEqual([cpu.z[0] & MASK64, cpu.z[0] >> 64],
                         [0x80, 0x7F])

    def test_sme2_multi_vector(self):
        # whilelt pn8.s, x0, x1, vlx4 (count 6) ;
        # ld1w {z0.s-z3.s}, pn8/z, [x2]
        def setup(cpu):
            cpu.set_x(0, 0)
            cpu.set_x(1, 6)
            cpu.set_x(2, 0x30000)
            for i in range(16):
                cpu.mem.write_int(0x30000 + 4 * i, i, 4)
        cpu = run_sve_words([0x25A16410, 0xA040C040, RET_WORD], setup)
        self.assertEqual([(cpu.z[0] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [0, 1, 2, 3])
        self.assertEqual([(cpu.z[1] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [4, 5, 0, 0])
        self.assertEqual(cpu.z[2], 0)
        # ptrue pn8.s ; st1w {z0.s-z3.s}, pn8, [x0]
        def setup2(cpu):
            cpu.set_x(0, 0x30000)
            for v in range(4):
                cpu.z[v] = sum((v * 4 + i) << (32 * i)
                               for i in range(4))
        cpu = run_sve_words([0x25A07810, 0xA060C000, RET_WORD], setup2)
        self.assertEqual([cpu.mem.read_int(0x30000 + 4 * i, 4)
                          for i in range(16)], list(range(16)))
        # multi-vector add {z0.s-z3.s}, {z0.s-z3.s}, z4.s
        def setup3(cpu):
            for v in range(4):
                cpu.z[v] = sum((v * 10 + i) << (32 * i)
                               for i in range(4))
            cpu.z[4] = sum(100 << (32 * i) for i in range(4))
        cpu = run_sve_words([0xC1A4AB00, RET_WORD], setup3)
        self.assertEqual([(cpu.z[3] >> (32 * i)) & 0xFFFFFFFF
                          for i in range(4)], [130, 131, 132, 133])
        # multi-vector fmul {z0.s-z3.s}, {z4.s-z7.s}, z8.s
        def setup4(cpu):
            for v in range(4, 8):
                cpu.z[v] = sum(struct.unpack(
                    "<I", struct.pack("<f", float(v)))[0] << (32 * i)
                    for i in range(4))
            cpu.z[8] = sum(struct.unpack(
                "<I", struct.pack("<f", 0.5))[0] << (32 * i)
                for i in range(4))
        cpu = run_sve_words([0xC1B1E880, RET_WORD], setup4)
        self.assertEqual([struct.unpack(
            "<f", struct.pack("<I", (cpu.z[0] >> (32 * i))
                              & 0xFFFFFFFF))[0] for i in range(4)],
            [2.0] * 4)
        self.assertEqual([struct.unpack(
            "<f", struct.pack("<I", (cpu.z[3] >> (32 * i))
                              & 0xFFFFFFFF))[0] for i in range(4)],
            [3.5] * 4)
        # ldr zt0, [x0] ; str zt0, [x1]
        def setup5(cpu):
            cpu.set_x(0, 0x30000)
            cpu.set_x(1, 0x30100)
            cpu.mem.write(0x30000, bytes(range(64)))
        cpu = run_sve_words([0xE11F8000, 0xE13F8020, RET_WORD], setup5)
        self.assertEqual(cpu.mem.read(0x30100, 64), bytes(range(64)))
        self.assertEqual(bytes(cpu.zt), bytes(range(64)))

    def test_unsupported_sve2_sme2_reports(self):
        # Neighbours of the implemented SVE2 crypto / SME2 LUTI /
        # ZA FMLA subsets stay outside it and must be reported,
        # not silently mis-executed (see test_arm64_sme2_crypto.py
        # for the implemented forms and their reference checks)
        for word in (0x45C2B420,          # bdep z0.d, z1.d, z2.d
                     0xC08A0100,          # luti6 {z0.b-z3.b}, zt0, {z2-z4}
                     0xC09C4100,          # luti2 {z0.b,z8.b} strided (SME2p1)
                     0xC1A21810):         # add za.s[w8,0,vgx2],{z0,z1},{z2,z3}
            cpu = ARM64CPU()
            cpu.mem.load(0x10000, struct.pack("<I", word))
            cpu.pc = 0x10000
            with self.assertRaises(UnsupportedInstruction):
                cpu.step()


def build_synthetic_dylib(source, filename, extra_flags=(),
                          cxx=True):
    """Compile an original synthetic source to an arm64 dylib.
    Returns path or None when the toolchain is unavailable."""
    import os
    import shutil
    import subprocess
    import tempfile
    clang = shutil.which("clang++" if cxx else "clang") or \
        ("/usr/lib/llvm-23/bin/clang++" if cxx else None)
    ld = shutil.which("ld64.lld") or "/usr/lib/llvm-23/bin/ld64.lld"
    if not clang or not os.path.exists(clang) or \
            not os.path.exists(ld):
        return None
    tmp = tempfile.mkdtemp(prefix="sliceb-")
    src = os.path.join(tmp, filename)
    obj = os.path.join(tmp, "sample.o")
    out = os.path.join(tmp, "libSample.dylib")
    with open(src, "w") as f:
        f.write(source)
    cmd = [clang, "--target=arm64-apple-macosx13.0", "-O1",
           "-fno-stack-protector", "-nostdinc", "-c", src, "-o", obj]
    if cxx:
        cmd.insert(4, "-nostdinc++")
    cmd[4:4] = list(extra_flags)
    if subprocess.run(cmd, capture_output=True).returncode != 0:
        return None
    link = [ld, "-dylib", "-arch", "arm64", "-platform_version",
            "macos", "13.0", "13.0", "-install_name",
            "@rpath/libSample.dylib", "-undefined", "dynamic_lookup",
            "-o", out, obj]
    if subprocess.run(link, capture_output=True).returncode != 0:
        return None
    return out


CXX_SOURCE = r"""
static int order[8]; static int olen;
struct Base { int v; Base(): v(0) {} virtual ~Base() {} };
struct Derived : Base { Derived() { v = 41; } };
struct Guard { int id; Guard(int i): id(i) {}
               ~Guard() { order[olen++] = id; } };
static void thrower() { Guard g(11); throw Derived(); }
extern "C" int probe_catch() {
    olen = 0; Guard g(12);
    try { thrower(); }
    catch (Base &b) { order[olen++] = 13; return b.v + 1; }
    return 0;
}
extern "C" int probe_int() {
    try { throw 42; } catch (int e) { return e; }
}
extern "C" int probe_ellipsis() {
    try { throw 3.5; } catch (...) { return 9; }
}
extern "C" int probe_rethrow() {
    try { try { throw 17; } catch (int) { throw; } }
    catch (int e) { return e; }
}
extern "C" int probe_cleanup_only() {
    olen = 0;
    try { Guard g(21); throw 5; }
    catch (int e) { return e * 10 + olen; }
}
extern "C" int probe_uncaught() { Guard g(31); throw 5; }
extern "C" int probe_olen() { return olen; }
extern "C" int probe_order(int i) { return order[i]; }
"""


class GuestCxxExceptionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = build_synthetic_dylib(CXX_SOURCE, "exc.cpp")
        cls.dwarf_path = build_synthetic_dylib(
            CXX_SOURCE, "exc.cpp",
            extra_flags=("-fomit-frame-pointer",))
        if cls.path is None:
            raise unittest.SkipTest(
                "clang++/ld64.lld unavailable -- C++ sample not-run")

    def load(self, path):
        from macho_runtime import MachORuntime
        with open(path, "rb") as f:
            data = f.read()
        rt = MachORuntime()
        report = rt.load_macho(data, run_init=False)
        return rt, report

    def test_unwind_loader_entries(self):
        with open(self.path, "rb") as f:
            img = parse_macho(f.read())
        entries = img.unwind_entries()
        self.assertGreaterEqual(len(entries), 5)
        with_lsda = [e for e in entries if e.has_lsda]
        self.assertGreaterEqual(len(with_lsda), 4)
        self.assertTrue(all(e.personality_offset for e in with_lsda))

    def test_catch_cleanup_rethrow(self):
        rt, report = self.load(self.path)
        self.assertEqual(report["missing_imports"], [])
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_catch"), []), 42)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_olen"), []), 3)
        self.assertEqual([rt.call_guest(
            rt.resolve_export("_probe_order"), [i]) for i in range(3)],
            [11, 13, 12])
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_int"), []), 42)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_ellipsis"), []), 9)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_rethrow"), []), 17)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_cleanup_only"), []), 51)

    def test_uncaught_runs_cleanup_then_guest_exit(self):
        from macho_runtime import GuestExit
        rt, _report = self.load(self.path)
        rt.call_guest(rt.resolve_export("_probe_catch"), [])
        before = rt.call_guest(rt.resolve_export("_probe_olen"), [])
        with self.assertRaises(GuestExit):
            rt.call_guest(rt.resolve_export("_probe_uncaught"), [])
        after = rt.call_guest(rt.resolve_export("_probe_olen"), [])
        self.assertEqual(after, before + 1)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_order"), [after - 1]), 31)

    def test_dwarf_mode_unwind(self):
        if self.dwarf_path is None:
            self.skipTest("DWARF sample build not-run")
        rt, report = self.load(self.dwarf_path)
        self.assertEqual(report["missing_imports"], [])
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_catch"), []), 42)
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_probe_int"), []), 42)


OBJC_SOURCE = r"""
typedef signed char BOOL;
@protocol Greeter
- (int)greet;
@optional
- (int)extra;
@end
@protocol Named <Greeter>
- (int)nameCode;
@end
@interface NSObject { Class isa; }
+ (id)alloc; - (id)init; - (void)dealloc;
- (BOOL)conformsToProtocol:(id)p;
+ (BOOL)conformsToProtocol:(id)p;
@end
@interface Widget : NSObject <Named> { int _base; id _weakPeer; }
- (int)base;
@end
@implementation Widget
- (id)init { _base = 40; return self; }
- (int)base { return _base; }
- (int)greet { return _base + 1; }
- (int)nameCode { return 7; }
@end
@interface Widget (Extras)
- (int)extraValue;
+ (int)categoryClassValue;
@end
@implementation Widget (Extras)
- (int)extraValue { return [self base] + 2; }
+ (int)categoryClassValue { return 9; }
@end
@interface NSObject (RootCat)
- (int)rootCatValue;
@end
@implementation NSObject (RootCat)
- (int)rootCatValue { return 5; }
@end
extern id objc_getProtocol(const char *);
extern id objc_storeWeak(id *, id);
extern id objc_loadWeakRetained(id *);
extern void objc_destroyWeak(id *);
extern void objc_release(id);
int ProbeObjC(void) {
    Widget *w = [[Widget alloc] init];
    int total = [w extraValue] + [Widget categoryClassValue]
        + [w rootCatValue] + [w greet] + [w nameCode];
    if ([Widget conformsToProtocol:objc_getProtocol("Named")])
        total += 100;
    if ([w conformsToProtocol:objc_getProtocol("Greeter")])
        total += 1000;
    id slot = 0;
    objc_storeWeak(&slot, w);
    id loaded = objc_loadWeakRetained(&slot);
    if (loaded == w) total += 10000;
    objc_release(loaded);
    objc_release(w);
    if (objc_loadWeakRetained(&slot) == 0) total += 100000;
    objc_destroyWeak(&slot);
    return total;
}
"""


class ObjCCategoryProtocolWeakTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = build_synthetic_dylib(OBJC_SOURCE, "cat.m",
                                         cxx=False)
        if cls.path is None:
            raise unittest.SkipTest(
                "clang/ld64.lld unavailable -- ObjC sample not-run")

    def test_category_protocol_weak_probe(self):
        from macho_runtime import MachORuntime
        with open(self.path, "rb") as f:
            data = f.read()
        rt = MachORuntime()
        report = rt.load_macho(data, run_init=False)
        self.assertEqual(report["missing_imports"], [])
        self.assertIn("Widget(Extras)", report["objc_categories"])
        self.assertIn("NSObject(RootCat)", report["objc_categories"])
        self.assertEqual(report["objc_protocols"],
                         ["Greeter", "Named"])
        self.assertEqual(rt.call_guest(
            rt.resolve_export("_ProbeObjC"), []), 111204)
        self.assertEqual(rt.missing_objc_methods, [])

    def test_weak_and_pool_direct(self):
        from macho_runtime import MachORuntime
        with open(self.path, "rb") as f:
            data = f.read()
        rt = MachORuntime()
        rt.load_macho(data, run_init=False)
        record = rt.objc_classes["Widget"]
        obj = rt._objc_alloc_instance(record)
        slot = rt.alloc(8)
        rt._objc_store_weak(slot, obj)
        self.assertEqual(rt._objc_load_weak(slot, retained=True), obj)
        rt._objc_release(obj)               # drop loadWeak retain
        token = rt._objc_pool_push()
        rt._objc_autorelease(obj)           # pool will release alloc
        rt._objc_pool_pop(token)
        self.assertEqual(rt._objc_load_weak(slot, retained=True), 0)
        self.assertEqual(rt.mem.read_int(slot, 8), 0)
        # protocol conformance is transitive (Named -> Greeter)
        self.assertTrue(rt._class_conforms(
            record["addr"], rt.objc_protocols["Greeter"]["addr"]))
        self.assertFalse(rt._protocol_conforms(
            rt.objc_protocols["Greeter"]["addr"],
            rt.objc_protocols["Named"]["addr"]))
        self.assertEqual(rt._objc_get_protocol(
            rt.alloc_cstr("NoSuchProtocol")), 0)


if __name__ == "__main__":
    unittest.main()
