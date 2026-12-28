"""Mach-O (macOS .plugin/.dylib) loader: parse, map, plan dyld binding.

Pure stdlib.  This *reads and maps* a Mach-O image and produces a dyld
binding plan; it does not execute native code (see arm64_min.py for the
minimal AArch64 interpreter).  No third-party binary code is extracted or
copied here -- parsing follows the public Mach-O / dyld format
specification (mach-o/loader.h, mach-o/fat.h, dyld chained-fixups
headers), and the tests use a hand-built synthetic binary only.

Scope / honest limits
---------------------
* Fat (universal) and thin, 64-bit (and 32-bit header recognition),
  arm64 / arm64e / x86_64 slice selection.
* Load commands: LC_SEGMENT_64/LC_SEGMENT (+sections), LC_SYMTAB,
  LC_DYSYMTAB (indirect symbols -> __stubs/__got entries), LC_DYLD_INFO
  / LC_DYLD_INFO_ONLY (rebase/bind/weak-bind/lazy-bind opcode streams,
  export trie), LC_DYLD_CHAINED_FIXUPS (detected + header/imports/
  starts reported; chain resolution for pointer formats 1/2/3/6 on a
  best-effort basis), LC_DYLD_EXPORTS_TRIE, LC_LOAD_DYLIB family,
  LC_UUID, LC_FUNCTION_STARTS, LC_MAIN, LC_RPATH, LC_CODE_SIGNATURE
  and LC_ENCRYPTION_INFO_64 (recorded, not acted on).
* Segment mapping into a flat image plus rebase (slide) application and
  a __stubs/__got binding plan (stub address assignment + classification
  of what a host must implement).
* Compact unwind (__TEXT,__unwind_info) parsed into UnwindEntry
  records (compressed + regular second-level pages, LSDA and
  personality offsets) for the runtime's guest C++ exception unwinder.
* NOT done: Objective-C metadata interpretation in the loader
  (__objc_* sections are listed here and decoded by
  macho_runtime.py after binds), TLS initialisation in the loader
  (the runtime initialises TLV descriptors), code-signature
  validation, encrypted segments, dyld shared-cache images, chained
  pointer formats other than 1/2/3/6 (segmented/shared-cache/
  firmware/userland24 are reported as unknown-format pages), lazy
  binding on first call (the plan is eager), and any actual
  execution (see macho_runtime.py).
"""
from __future__ import annotations

import struct
import uuid as _uuid
from dataclasses import dataclass, field

# ---------------------------------------------------------------- magics
MH_MAGIC, MH_CIGAM = 0xFEEDFACE, 0xCEFAEDFE
MH_MAGIC_64, MH_CIGAM_64 = 0xFEEDFACF, 0xCFFAEDFE
FAT_MAGIC, FAT_CIGAM = 0xCAFEBABE, 0xBEBAFECA
FAT_MAGIC_64, FAT_CIGAM_64 = 0xCAFEBABF, 0xBFBAFECA

CPU_TYPE_X86, CPU_TYPE_X86_64 = 7, 0x01000007
CPU_TYPE_ARM, CPU_TYPE_ARM64, CPU_TYPE_ARM64_32 = 12, 0x0100000C, 0x0200000C
CPU_SUBTYPE_ARM64E = 2
CPU_NAMES = {CPU_TYPE_X86: "i386", CPU_TYPE_X86_64: "x86_64",
             CPU_TYPE_ARM: "arm", CPU_TYPE_ARM64: "arm64",
             CPU_TYPE_ARM64_32: "arm64_32"}
MH_EXECUTE, MH_DYLIB, MH_BUNDLE = 2, 6, 8
MH_PIE, MH_NOUNDEFS, MH_DYLDLINK, MH_TWOLEVEL = 0x200000, 0x1, 0x4, 0x80

LC_REQ_DYLD = 0x80000000
LC_SEGMENT, LC_SYMTAB, LC_DYSYMTAB = 0x1, 0x2, 0xB
LC_LOAD_DYLIB, LC_ID_DYLIB, LC_LOAD_DYLINKER = 0xC, 0xD, 0xE
LC_ROUTINES, LC_SUB_FRAMEWORK, LC_SUB_UMBRELLA = 0x11, 0x12, 0x13
LC_SUB_CLIENT, LC_SUB_LIBRARY, LC_TWOLEVEL_HINTS = 0x14, 0x15, 0x16
LC_PREBIND_CKSUM, LC_LOAD_WEAK_DYLIB = 0x17, 0x18 | LC_REQ_DYLD
LC_SEGMENT_64, LC_ROUTINES_64, LC_UUID = 0x19, 0x1A, 0x1B
LC_RPATH, LC_CODE_SIGNATURE, LC_SEGMENT_SPLIT_INFO = 0x1C | LC_REQ_DYLD, 0x1D, 0x1E
LC_REEXPORT_DYLIB, LC_LAZY_LOAD_DYLIB = 0x1F | LC_REQ_DYLD, 0x20
LC_ENCRYPTION_INFO, LC_DYLD_INFO, LC_LOAD_UPWARD_DYLIB = 0x21, 0x22, 0x23 | LC_REQ_DYLD
LC_VERSION_MIN_MACOSX, LC_VERSION_MIN_IPHONEOS = 0x24, 0x25
LC_FUNCTION_STARTS, LC_DYLD_ENVIRONMENT = 0x26, 0x27
LC_MAIN, LC_DATA_IN_CODE, LC_SOURCE_VERSION = 0x28 | LC_REQ_DYLD, 0x29, 0x2A
LC_DYLIB_CODE_SIGN_DRS, LC_ENCRYPTION_INFO_64 = 0x2B, 0x2C
LC_LINKER_OPTION, LC_LINKER_OPTIMIZATION_HINT = 0x2D, 0x2E
LC_VERSION_MIN_TVOS, LC_VERSION_MIN_WATCHOS = 0x2F, 0x30
LC_NOTE, LC_BUILD_VERSION = 0x31, 0x32
LC_DYLD_EXPORTS_TRIE = 0x33 | LC_REQ_DYLD
LC_DYLD_CHAINED_FIXUPS = 0x34 | LC_REQ_DYLD
LC_FILESET_ENTRY = 0x35 | LC_REQ_DYLD
# NOTE: LC_DYLD_INFO_ONLY is 0x22|LC_REQ_DYLD in loader.h; the plain
# 0x22 above is LC_DYLD_INFO.  Keep both names straight:
LC_DYLD_INFO_ONLY = 0x22 | LC_REQ_DYLD
LC_LAZY_LOAD_DYLIB = 0x20  # (no REQ_DYLD bit)
LC_NAMES = {v: k for k, v in list(globals().items())
            if k.startswith("LC_") and isinstance(v, int)
            and k != "LC_REQ_DYLD"}

# section types (low byte of flags)
S_REGULAR, S_ZEROFILL, S_CSTRING_LITERALS = 0x0, 0x1, 0x2
S_4BYTE_LITERALS, S_8BYTE_LITERALS, S_LITERAL_POINTERS = 0x3, 0x4, 0x5
S_NON_LAZY_SYMBOL_POINTERS, S_LAZY_SYMBOL_POINTERS = 0x6, 0x7
S_SYMBOL_STUBS, S_MOD_INIT_FUNC_POINTERS = 0x8, 0x9
S_MOD_TERM_FUNC_POINTERS, S_THREAD_LOCAL_REGULAR = 0xA, 0x11
S_THREAD_LOCAL_ZEROFILL, S_THREAD_LOCAL_VARIABLES = 0x12, 0x13
S_THREAD_LOCAL_VARIABLE_POINTERS = 0x14
SECTION_TYPE_MASK = 0xFF
S_ATTR_PURE_INSTRUCTIONS, S_ATTR_SOME_INSTRUCTIONS = 0x80000000, 0x400

# nlist n_type bits
N_STAB, N_PEXT, N_TYPE, N_EXT = 0xE0, 0x10, 0x0E, 0x01
N_UNDF, N_ABS, N_SECT, N_PBUD, N_INDR = 0x0, 0x2, 0xE, 0xC, 0xA
# n_desc bits
N_WEAK_REF, N_WEAK_DEF = 0x0040, 0x0080
GET_LIBRARY_ORDINAL = lambda desc: (desc >> 8) & 0xFF  # noqa: E731

# dyld rebase opcodes
REBASE_OPCODE_MASK, REBASE_IMM_MASK = 0xF0, 0x0F
REBASE_OPCODE_DONE = 0x00
REBASE_OPCODE_SET_TYPE_IMM = 0x10
REBASE_OPCODE_SET_SEGMENT_AND_OFFSET_ULEB = 0x20
REBASE_OPCODE_ADD_ADDR_ULEB = 0x30
REBASE_OPCODE_ADD_ADDR_IMM_SCALED = 0x40
REBASE_OPCODE_DO_REBASE_IMM_TIMES = 0x50
REBASE_OPCODE_DO_REBASE_ULEB_TIMES = 0x60
REBASE_OPCODE_DO_REBASE_ADD_ADDR_ULEB = 0x70
REBASE_OPCODE_DO_REBASE_ULEB_TIMES_SKIPPING_ULEB = 0x80
REBASE_TYPE_POINTER, REBASE_TYPE_TEXT_ABSOLUTE32 = 1, 2
REBASE_TYPE_TEXT_PCREL32 = 3

# dyld bind opcodes
BIND_OPCODE_MASK, BIND_IMM_MASK = 0xF0, 0x0F
BIND_OPCODE_DONE = 0x00
BIND_OPCODE_SET_DYLIB_ORDINAL_IMM = 0x10
BIND_OPCODE_SET_DYLIB_ORDINAL_ULEB = 0x20
BIND_OPCODE_SET_DYLIB_SPECIAL_IMM = 0x30
BIND_OPCODE_SET_SYMBOL_TRAILING_FLAGS_IMM = 0x40
BIND_OPCODE_SET_TYPE_IMM = 0x50
BIND_OPCODE_SET_ADDEND_SLEB = 0x60
BIND_OPCODE_SET_SEGMENT_AND_OFFSET_ULEB = 0x70
BIND_OPCODE_ADD_ADDR_ULEB = 0x80
BIND_OPCODE_DO_BIND = 0x90
BIND_OPCODE_DO_BIND_ADD_ADDR_ULEB = 0xA0
BIND_OPCODE_DO_BIND_ADD_ADDR_IMM_SCALED = 0xB0
BIND_OPCODE_DO_BIND_ULEB_TIMES_SKIPPING_ULEB = 0xC0
BIND_OPCODE_THREADED = 0xD0
BIND_SUBOPCODE_THREADED_SET_BIND_ORDINAL_TABLE_SIZE_ULEB = 0x01
BIND_SUBOPCODE_THREADED_APPLY = 0x00
BIND_TYPE_POINTER, BIND_TYPE_TEXT_ABSOLUTE32 = 1, 2
BIND_TYPE_TEXT_PCREL32, BIND_TYPE_THREADED_REBASE = 3, 4
BIND_SPECIAL_DYLIB_SELF, BIND_SPECIAL_DYLIB_MAIN_EXECUTABLE = 0, -1
BIND_SPECIAL_DYLIB_FLAT_LOOKUP, BIND_SPECIAL_DYLIB_WEAK_LOOKUP = -2, -3
BIND_SYMBOL_FLAGS_WEAK_IMPORT, BIND_SYMBOL_FLAGS_NON_WEAK_DEFINITION = 0x1, 0x8

# export trie flags
EXPORT_SYMBOL_FLAGS_KIND_MASK = 0x03
EXPORT_SYMBOL_FLAGS_KIND_REGULAR = 0x00
EXPORT_SYMBOL_FLAGS_KIND_THREAD_LOCAL = 0x01
EXPORT_SYMBOL_FLAGS_WEAK_DEFINITION = 0x04
EXPORT_SYMBOL_FLAGS_REEXPORT = 0x08
EXPORT_SYMBOL_FLAGS_STUB_AND_RESOLVER = 0x10

# dyld chained fixups pointer formats (dyld_chained_ptr_*)
DYLD_CHAINED_PTR_ARM64E = 1
DYLD_CHAINED_PTR_64 = 2
DYLD_CHAINED_PTR_64_OFFSET = 3
DYLD_CHAINED_PTR_ARM64E_OFFSET = 6
DYLD_CHAINED_PTR_X86_64_KERNEL_CACHE = 11
CHAINED_FORMAT_NAMES = {
    1: "DYLD_CHAINED_PTR_ARM64E", 2: "DYLD_CHAINED_PTR_64",
    3: "DYLD_CHAINED_PTR_64_OFFSET", 6: "DYLD_CHAINED_PTR_ARM64E_OFFSET",
    7: "DYLD_CHAINED_PTR_ARM64E_SHARED_CACHE",
    9: "DYLD_CHAINED_PTR_ARM64E_SEGMENTED",
    11: "DYLD_CHAINED_PTR_X86_64_KERNEL_CACHE",
    12: "DYLD_CHAINED_PTR_ARM64E_FIRMWARE",
}

# dylibs a macOS AE .plugin typically links; classification for the plan
KNOWN_HOST_DYLIBS = {
    "libsystem.b.dylib", "libc++.1.dylib", "libc++abi.dylib",
    "corefoundation", "foundation", "coregraphics", "appkit",
    "carbon", "coreservices", "applicationservices", "accelerate",
    "metal", "metalkit", "opengl", "quartzcore", "coremedia",
    "corevideo", "avfoundation", "security", "systemconfiguration",
    "iokit", "objc", "libobjc.a.dylib", "libobjc.dylib",
    "libdispatch.dylib", "libresolv.9.dylib", "libz.1.dylib",
}


class MachOError(ValueError):
    pass


# ------------------------------------------------------------------ model
@dataclass
class Section:
    sectname: str
    segname: str
    addr: int
    size: int
    offset: int
    align: int
    reloff: int
    nreloc: int
    flags: int
    reserved1: int = 0   # indirect symbol index for stubs/got sections
    reserved2: int = 0   # stub size for S_SYMBOL_STUBS
    reserved3: int = 0

    @property
    def type(self):
        return self.flags & SECTION_TYPE_MASK

    @property
    def is_zerofill(self):
        return self.type in (S_ZEROFILL, S_THREAD_LOCAL_ZEROFILL)


@dataclass
class Segment:
    segname: str
    vmaddr: int
    vmsize: int
    fileoff: int
    filesize: int
    maxprot: int
    initprot: int
    flags: int
    sections: list = field(default_factory=list)

    @property
    def executable(self):
        return bool(self.initprot & 0x4)   # VM_PROT_EXECUTE

    @property
    def writable(self):
        return bool(self.initprot & 0x2)   # VM_PROT_WRITE


@dataclass
class Symbol:
    name: str
    n_type: int
    n_sect: int
    n_desc: int
    n_value: int
    index: int = 0

    @property
    def is_undefined(self):
        return (self.n_type & N_TYPE) == N_UNDF and self.n_value == 0

    @property
    def is_external(self):
        return bool(self.n_type & N_EXT)

    @property
    def library_ordinal(self):
        return GET_LIBRARY_ORDINAL(self.n_desc)


@dataclass
class Dylib:
    name: str
    cmd: int
    timestamp: int = 0
    current_version: int = 0
    compatibility_version: int = 0
    ordinal: int = 0      # 1-based dyld ordinal; 0 = not counted (LC_ID)


@dataclass
class Bind:
    seg_index: int
    seg_offset: int
    vmaddr: int
    symbol: str
    library_ordinal: int  # >0 dylib ordinal, 0 self, -1 main, -2 flat, -3 weak
    addend: int = 0
    type: int = BIND_TYPE_POINTER
    weak_import: bool = False
    kind: str = "bind"    # bind | weak | lazy


@dataclass
class Rebase:
    seg_index: int
    seg_offset: int
    vmaddr: int
    type: int = REBASE_TYPE_POINTER


@dataclass
class Export:
    name: str
    flags: int
    address: int          # vmaddr offset from __TEXT base (trie stores offset)
    other: int = 0        # stub offset / reexport ordinal
    import_name: str = ""  # reexport target name if different


@dataclass
class ChainedFixups:
    """Parsed LC_DYLD_CHAINED_FIXUPS payload (detection + report level)."""
    dataoff: int
    datasize: int
    fixups_version: int = 0
    starts_offset: int = 0
    imports_offset: int = 0
    symbols_offset: int = 0
    imports_count: int = 0
    imports_format: int = 0
    symbols_format: int = 0
    imports: list = field(default_factory=list)   # dicts: name/ordinal/weak
    segments: list = field(default_factory=list)  # per-seg starts dicts
    pointer_formats: list = field(default_factory=list)


# Compact-unwind encoding bits (mach-o/compact_unwind_encoding.h,
# arm64): mode in bits27-24, has-LSDA bit30, personality index+1 in
# bits29-28; frame mode saved-pair bits, frameless stack size in
# bits23-12 (x16), DWARF mode eh_frame offset in bits23-0.
UNWIND_ARM64_MODE_MASK = 0x0F000000
UNWIND_ARM64_MODE_FRAMELESS = 0x02000000
UNWIND_ARM64_MODE_DWARF = 0x03000000
UNWIND_ARM64_MODE_FRAME = 0x04000000
UNWIND_HAS_LSDA = 0x40000000


@dataclass
class UnwindEntry:
    """One __unwind_info function entry (offsets from __TEXT base)."""
    function_offset: int
    encoding: int
    lsda_offset: int = 0          # __gcc_except_tab offset, 0 = none
    personality_offset: int = 0   # personality function offset, 0 = none

    @property
    def mode(self):
        return self.encoding & UNWIND_ARM64_MODE_MASK

    @property
    def has_lsda(self):
        # Frame/frameless modes carry the LSDA bit in the encoding;
        # DWARF-mode entries reference the LSDA from the FDE
        # augmentation and the index array still lists it.
        return self.lsda_offset != 0


@dataclass
class FatSlice:
    cputype: int
    cpusubtype: int
    offset: int
    size: int
    align: int

    @property
    def arch(self):
        name = CPU_NAMES.get(self.cputype, hex(self.cputype))
        if self.cputype == CPU_TYPE_ARM64 and \
                (self.cpusubtype & 0xFFFFFF) == CPU_SUBTYPE_ARM64E:
            name = "arm64e"
        return name


# ------------------------------------------------------------- LEB helpers
def read_uleb(data, pos, end=None):
    result, shift = 0, 0
    end = len(data) if end is None else end
    while True:
        if pos >= end:
            raise MachOError("ULEB128 runs past end of stream")
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos
        shift += 7
        if shift > 70:
            raise MachOError("ULEB128 too long")


def read_sleb(data, pos, end=None):
    result, shift = 0, 0
    end = len(data) if end is None else end
    while True:
        if pos >= end:
            raise MachOError("SLEB128 runs past end of stream")
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            if byte & 0x40:
                result -= 1 << shift
            return result, pos
        if shift > 70:
            raise MachOError("SLEB128 too long")


def _cstr(data, pos, end=None):
    end = len(data) if end is None else end
    stop = data.find(b"\x00", pos, end)
    if stop < 0:
        stop = end
    return data[pos:stop].decode("utf-8", "replace"), min(stop + 1, end)


def _name16(raw):
    return raw.split(b"\x00")[0].decode("ascii", "replace")


# ------------------------------------------------------------------ image
@dataclass
class MachOImage:
    cputype: int
    cpusubtype: int
    filetype: int
    flags: int
    is_64: bool
    little_endian: bool = True
    slice_offset: int = 0
    fat_slices: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    dylibs: list = field(default_factory=list)       # load-order, ordinal>=1
    id_dylib: str | None = None
    rpaths: list = field(default_factory=list)
    uuid: str | None = None
    symbols: list = field(default_factory=list)
    indirect_symbols: list = field(default_factory=list)  # symbol indices
    dysymtab: dict = field(default_factory=dict)
    binds: list = field(default_factory=list)        # Bind (bind+weak+lazy)
    threaded_bind_table: list = field(default_factory=list)  # Bind templates
    threaded_applies: list = field(default_factory=list)     # chain head vmaddrs
    rebases: list = field(default_factory=list)      # Rebase
    exports: list = field(default_factory=list)      # Export
    function_starts: list = field(default_factory=list)  # vmaddrs
    chained_fixups: ChainedFixups | None = None
    dyld_info: dict = field(default_factory=dict)
    entry_offset: int | None = None                  # LC_MAIN file offset
    code_signature: tuple | None = None              # (dataoff, datasize)
    encryption: dict | None = None
    load_commands: list = field(default_factory=list)  # (cmd, name, cmdsize)
    _raw: bytes = b""                                # slice bytes only

    # -- identity --------------------------------------------------------
    @property
    def arch(self):
        name = CPU_NAMES.get(self.cputype, hex(self.cputype))
        if self.cputype == CPU_TYPE_ARM64 and \
                (self.cpusubtype & 0xFFFFFF) == CPU_SUBTYPE_ARM64E:
            name = "arm64e"
        return name

    @property
    def is_pie(self):
        return bool(self.flags & MH_PIE)

    @property
    def text_segment(self):
        for seg in self.segments:
            if seg.segname == "__TEXT":
                return seg
        return self.segments[0] if self.segments else None

    @property
    def preferred_base(self):
        seg = self.text_segment
        return seg.vmaddr if seg else 0

    def segment(self, name):
        for seg in self.segments:
            if seg.segname == name:
                return seg
        return None

    def section(self, segname, sectname):
        seg = self.segment(segname)
        if seg:
            for sec in seg.sections:
                if sec.sectname == sectname:
                    return sec
        return None

    def all_sections(self):
        return [sec for seg in self.segments for sec in seg.sections]

    # -- address translation ---------------------------------------------
    def vmaddr_to_offset(self, vmaddr):
        for seg in self.segments:
            if seg.vmaddr <= vmaddr < seg.vmaddr + seg.filesize:
                return seg.fileoff + (vmaddr - seg.vmaddr)
        raise MachOError(f"vmaddr 0x{vmaddr:x} not backed by any segment file data")

    def read_at_vmaddr(self, vmaddr, size):
        off = self.vmaddr_to_offset(vmaddr)
        return self._raw[off:off + size]

    # -- compact unwind (__TEXT,__unwind_info) --------------------------
    def unwind_entries(self):
        """Parse __unwind_info into sorted UnwindEntry records.

        Format (dyld compact-unwind): header, common encodings,
        personality array, first-level index of
        (functionOffset, secondLevelPageOffset, lsdaIndexArrayOffset),
        second-level pages (kind 2 regular {functionOffset, encoding}
        pairs, kind 3 compressed u32 = delta | encodingIndex<<24),
        and per-index LSDA arrays of (functionOffset, lsdaOffset).
        Verified against a clang/ld64.lld synthetic C++ dylib.
        Malformed data raises MachOError rather than guessing.
        """
        sec = self.section("__TEXT", "__unwind_info")
        if sec is None:
            return []
        data = self._raw[sec.offset:sec.offset + sec.size]
        if len(data) < 28:
            raise MachOError("__unwind_info too small")

        def u32(off):
            if off < 0 or off + 4 > len(data):
                raise MachOError(
                    f"__unwind_info read out of bounds at {off}")
            return struct.unpack_from("<I", data, off)[0]

        def u16(off):
            if off < 0 or off + 2 > len(data):
                raise MachOError(
                    f"__unwind_info read out of bounds at {off}")
            return struct.unpack_from("<H", data, off)[0]

        _version = u32(0)
        common_off, common_count = u32(4), u32(8)
        pers_off, pers_count = u32(12), u32(16)
        index_off, index_count = u32(20), u32(24)
        common = [u32(common_off + 4 * i) for i in range(common_count)]
        personalities = [u32(pers_off + 4 * i)
                         for i in range(pers_count)]
        entries = []
        for idx in range(index_count):
            base = index_off + 12 * idx
            func_off, page_off, lsda_off = u32(base), u32(base + 4), \
                u32(base + 8)
            # LSDA array for this index runs until the next index's
            # array (or the second-level page / section end).
            if idx + 1 < index_count:
                lsda_end = u32(index_off + 12 * (idx + 1) + 8)
            else:
                lsda_end = page_off or len(data)
            lsda_map = {}
            pos = lsda_off
            while pos + 8 <= lsda_end:
                lsda_map[u32(pos)] = u32(pos + 4)
                pos += 8
            if not page_off:
                continue
            kind = u32(page_off)
            entry_off = u16(page_off + 4)
            entry_count = u16(page_off + 6)
            enc_off = u16(page_off + 8)
            enc_count = u16(page_off + 10)
            page_encodings = [u32(page_off + enc_off + 4 * i)
                              for i in range(enc_count)]
            for i in range(entry_count):
                if kind == 3:                 # compressed
                    raw = u32(page_off + entry_off + 4 * i)
                    func = func_off + (raw & 0xFFFFFF)
                    enc_index = raw >> 24
                    if enc_index < len(common):
                        encoding = common[enc_index]
                    elif enc_index - len(common) < len(page_encodings):
                        encoding = page_encodings[enc_index
                                                  - len(common)]
                    else:
                        raise MachOError(
                            f"unwind encoding index {enc_index} "
                            "out of range")
                elif kind == 2:               # regular
                    func = u32(page_off + entry_off + 8 * i)
                    encoding = u32(page_off + entry_off + 8 * i + 4)
                else:
                    raise MachOError(
                        f"unknown unwind second-level page kind {kind}")
                pers_index = (encoding >> 28) & 3
                personality = personalities[pers_index - 1] \
                    if 1 <= pers_index <= len(personalities) else 0
                entries.append(UnwindEntry(
                    function_offset=func, encoding=encoding,
                    lsda_offset=lsda_map.get(func, 0),
                    personality_offset=personality))
        entries.sort(key=lambda e: e.function_offset)
        return entries

    def section_bytes(self, segname, sectname):
        sec = self.section(segname, sectname)
        if sec is None:
            return b""
        return self._raw[sec.offset:sec.offset + sec.size]

    def symbol_named(self, name):
        for sym in self.symbols:
            if sym.name == name:
                return sym
        return None

    def export_named(self, name):
        for exp in self.exports:
            if exp.name == name:
                return exp
        return None

    def dylib_for_ordinal(self, ordinal):
        if ordinal <= 0:
            return {0: "(self)", -1: "(main executable)",
                    -2: "(flat lookup)", -3: "(weak lookup)"}.get(
                        ordinal, f"(special {ordinal})")
        for dy in self.dylibs:
            if dy.ordinal == ordinal:
                return dy.name
        return f"(ordinal {ordinal} out of range)"

    # -- indirect symbols (__stubs / __got) -------------------------------
    def indirect_entries(self):
        """__stubs/__got/__la_symbol_ptr slots resolved through
        LC_DYSYMTAB indirect symbols: [{section, slot_vmaddr, symbol,
        stub_size}].  This is the classic (pre-chained-fixups) binding
        surface; dyld bind opcodes usually cover the same slots."""
        out = []
        for sec in self.all_sections():
            if sec.type not in (S_SYMBOL_STUBS, S_LAZY_SYMBOL_POINTERS,
                                S_NON_LAZY_SYMBOL_POINTERS):
                continue
            entry_size = sec.reserved2 if sec.type == S_SYMBOL_STUBS else 8
            if entry_size == 0:
                entry_size = 8
            count = sec.size // entry_size
            for i in range(count):
                idx_pos = sec.reserved1 + i
                sym_name = None
                if idx_pos < len(self.indirect_symbols):
                    sym_idx = self.indirect_symbols[idx_pos]
                    if sym_idx < len(self.symbols):
                        sym_name = self.symbols[sym_idx].name
                out.append({
                    "section": f"{sec.segname},{sec.sectname}",
                    "section_type": sec.type,
                    "slot_vmaddr": sec.addr + i * entry_size,
                    "symbol": sym_name,
                    "entry_size": entry_size,
                })
        return out

    # -- mapping -----------------------------------------------------------
    def map_image(self, load_base=None, max_size=512 * 1024 * 1024):
        """Map segments into a flat bytearray.

        Returns (image, base_vmaddr, slide, rebases_applied) where
        image[i] corresponds to vmaddr base_vmaddr + i, base_vmaddr is
        the lowest segment vmaddr (usually __TEXT, file offset 0), and
        slide = load_base - preferred_base.  Pointer rebases from the
        dyld rebase stream are applied for a non-zero slide; binds are
        NOT applied here (see binding_plan/apply_binds) because their
        targets are host-provided.
        """
        # __PAGEZERO is a guard reservation, never mapped content
        segs = [s for s in self.segments
                if s.vmsize > 0 and s.segname != "__PAGEZERO"]
        if not segs:
            raise MachOError("no segments with vmsize > 0")
        base = min(s.vmaddr for s in segs)
        top = max(s.vmaddr + s.vmsize for s in segs)
        if top - base > max_size:
            raise MachOError(f"mapped span {top - base} bytes exceeds cap")
        image = bytearray(top - base)
        for seg in segs:
            raw = self._raw[seg.fileoff:seg.fileoff + seg.filesize]
            start = seg.vmaddr - base
            image[start:start + len(raw)] = raw
        slide = 0 if load_base is None else load_base - self.preferred_base
        applied = 0
        if slide:
            for reb in self.rebases:
                off = reb.vmaddr - base
                if reb.type == REBASE_TYPE_POINTER:
                    val = struct.unpack_from("<Q", image, off)[0]
                    struct.pack_into("<Q", image, off,
                                     (val + slide) & 0xFFFFFFFFFFFFFFFF)
                    applied += 1
                elif reb.type == REBASE_TYPE_TEXT_ABSOLUTE32:
                    val = struct.unpack_from("<I", image, off)[0]
                    struct.pack_into("<I", image, off,
                                     (val + slide) & 0xFFFFFFFF)
                    applied += 1
                # TEXT_PCREL32 is slide-invariant; nothing to do.
        return image, base, slide, applied

    # -- binding plan --------------------------------------------------------
    def binding_plan(self, stub_base=0x7F0000000000, stub_stride=0x10):
        """Assign each distinct bound symbol a stub address and classify
        what must be implemented to run this binary: known system
        dylib (shim needed) vs unknown.  Covers dyld bind opcodes,
        chained-fixup imports, and indirect-symbol slots; duplicates
        (same symbol via several mechanisms) share one stub."""
        plan, seen = [], {}

        def add(symbol, ordinal, slot_vmaddr, mechanism, addend=0,
                weak=False):
            if symbol is None:
                return
            if symbol in seen:
                if slot_vmaddr is not None and \
                        slot_vmaddr not in seen[symbol]["slots"]:
                    seen[symbol]["slots"].append(slot_vmaddr)
                return
            dylib = self.dylib_for_ordinal(ordinal)
            leaf = dylib.rsplit("/", 1)[-1].lower()
            stem = leaf.split(".")[0]
            kind = ("system-dylib-shim-needed"
                    if leaf in KNOWN_HOST_DYLIBS or stem in KNOWN_HOST_DYLIBS
                    or dylib.startswith("/System/") or
                    dylib.startswith("/usr/lib/")
                    else "unknown-dylib")
            if ordinal <= 0:
                kind = "self/flat-lookup"
            entry = {
                "symbol": symbol, "dylib": dylib, "ordinal": ordinal,
                "stub_addr": stub_base + len(plan) * stub_stride,
                "slots": [slot_vmaddr] if slot_vmaddr is not None else [],
                "mechanism": mechanism, "addend": addend,
                "weak_import": weak, "kind": kind,
            }
            seen[symbol] = entry
            plan.append(entry)

        for bind in self.binds:
            add(bind.symbol, bind.library_ordinal, bind.vmaddr,
                f"dyld-{bind.kind}", bind.addend, bind.weak_import)
        for bind in self.threaded_bind_table:
            add(bind.symbol, bind.library_ordinal, None,
                "threaded-bind", bind.addend, bind.weak_import)
        if self.chained_fixups:
            for imp in self.chained_fixups.imports:
                add(imp["name"], imp["lib_ordinal"], None,
                    "chained-fixups-import", 0, imp["weak_import"])
        for ent in self.indirect_entries():
            sym = self.symbol_named(ent["symbol"]) if ent["symbol"] else None
            ordinal = sym.library_ordinal if sym else 0
            add(ent["symbol"], ordinal, ent["slot_vmaddr"],
                "indirect-symbol")
        return plan

    def apply_binds(self, image, base_vmaddr, plan, slide=0):
        """Write stub addresses (+addend) into every bind slot of a
        mapped image.  Returns number of slots written.  Lazy binds are
        applied eagerly (no dyld stub-helper emulation)."""
        by_symbol = {p["symbol"]: p["stub_addr"] for p in plan}
        written = 0
        for bind in self.binds:
            if bind.symbol not in by_symbol:
                continue
            off = bind.vmaddr - base_vmaddr
            if bind.type == BIND_TYPE_POINTER:
                struct.pack_into(
                    "<Q", image, off,
                    (by_symbol[bind.symbol] + bind.addend)
                    & 0xFFFFFFFFFFFFFFFF)
                written += 1
            elif bind.type == BIND_TYPE_TEXT_ABSOLUTE32:
                struct.pack_into(
                    "<I", image, off,
                    (by_symbol[bind.symbol] + bind.addend) & 0xFFFFFFFF)
                written += 1
            # TEXT_PCREL32 is slide-invariant; nothing to write.
        # Threaded binds: walk each chain head.  Entries use the
        # arm64e chained encoding (bind bit63, auth bit62, next
        # 11-bit stride/4 at bit51); a bind's ordinal indexes
        # threaded_bind_table, rebases resolve like chained arm64e.
        for head in self.threaded_applies:
            pos = head - base_vmaddr
            guard = 0
            while 0 <= pos and pos + 8 <= len(image):
                guard += 1
                if guard > 1_000_000:
                    break
                raw = struct.unpack_from("<Q", image, pos)[0]
                nxt = ((raw >> 51) & 0x7FF) * 4
                if (raw >> 63) & 1:
                    ordinal = raw & 0xFFFF
                    addend = (raw >> 24) & 0xFF
                    if ordinal < len(self.threaded_bind_table):
                        tmpl = self.threaded_bind_table[ordinal]
                        if tmpl.symbol in by_symbol:
                            struct.pack_into(
                                "<Q", image, pos,
                                (by_symbol[tmpl.symbol] + addend
                                 + tmpl.addend) & 0xFFFFFFFFFFFFFFFF)
                            written += 1
                elif (raw >> 62) & 1:         # auth rebase
                    target = raw & 0xFFFFFFFF
                    struct.pack_into(
                        "<Q", image, pos,
                        (self.preferred_base + slide + target)
                        & 0xFFFFFFFFFFFFFFFF)
                    written += 1
                else:                         # plain rebase
                    target = raw & ((1 << 43) - 1)
                    high8 = (raw >> 43) & 0xFF
                    struct.pack_into(
                        "<Q", image, pos,
                        (((high8 << 56) | target) + slide)
                        & 0xFFFFFFFFFFFFFFFF)
                    written += 1
                if nxt == 0:
                    break
                pos += nxt
        return written

    def resolve_chained_fixups(self, image, base_vmaddr, load_base,
                               plan):
        """Resolve chained fixups in a mapped image to plain pointers.

        Walks each segment page chain (including multi-start overflow
        pages) for pointer formats 1 (arm64e), 6 (arm64e offset),
        2 (64) and 3 (64 offset).  Encodings verified against
        ld64.lld output: bind ordinal is bits15-0, the in-pointer
        addend is the unsigned byte at bits31-24 (larger/negative
        addends live in the import entry, format 2), chain `next`
        is an 11-bit (arm64e) or 12-bit (64) field at bit 51 giving
        the stride in units of 4 bytes, bit 63 is bind, bit 62 is
        auth (arm64e only).

        Authenticated entries are resolved to the plain target
        (diversity/key/addr-div ignored), matching the interpreter's
        PAC identity policy: no signature is ever present in guest
        memory, so authentication in guest code is a no-op.  They
        are counted in report["auth_resolved"], not skipped.
        Unknown pointer formats are counted and left untouched.
        """
        report = {"rebased": 0, "bound": 0, "auth_resolved": 0,
                  "auth_skipped": 0, "unknown_format_pages": 0,
                  "unresolved_binds": 0, "multi_start_pages": 0}
        cf = self.chained_fixups
        if cf is None:
            return report
        by_symbol = {p["symbol"]: p["stub_addr"] for p in plan}
        slide = load_base - self.preferred_base
        for seg_info in cf.segments:
            fmt = seg_info["pointer_format"]
            seg = (self.segments[seg_info["seg_index"]]
                   if seg_info["seg_index"] < len(self.segments) else None)
            if seg is None:
                continue
            overflow = list(seg_info.get("overflow_starts", []))
            for page_idx, start in enumerate(seg_info["page_starts"]):
                if start == 0xFFFF:  # DYLD_CHAINED_PTR_START_NONE
                    continue
                if fmt not in (DYLD_CHAINED_PTR_ARM64E, DYLD_CHAINED_PTR_64,
                               DYLD_CHAINED_PTR_64_OFFSET,
                               DYLD_CHAINED_PTR_ARM64E_OFFSET):
                    report["unknown_format_pages"] += 1
                    continue
                if start == 0xFFFE:  # DYLD_CHAINED_PTR_START_MULTI
                    report["multi_start_pages"] += 1
                    starts = []
                    while overflow:
                        entry = overflow.pop(0)
                        starts.append(entry & 0x7FFF)
                        if entry & 0x8000:  # DYLD_CHAINED_PTR_START_LAST
                            break
                else:
                    starts = [start]
                for chain_start in starts:
                    pos = (seg.vmaddr - base_vmaddr
                           + page_idx * seg_info["page_size"] + chain_start)
                    guard = 0
                    while True:
                        guard += 1
                        if guard > 1_000_000 or pos + 8 > len(image) \
                                or pos < 0:
                            report["unresolved_binds"] += 1
                            break
                        raw = struct.unpack_from("<Q", image, pos)[0]
                        is_bind = (raw >> 63) & 1
                        arm64e = fmt in (DYLD_CHAINED_PTR_ARM64E,
                                         DYLD_CHAINED_PTR_ARM64E_OFFSET)
                        if arm64e:
                            auth = (raw >> 62) & 1
                            nxt = ((raw >> 51) & 0x7FF) * 4
                        else:
                            auth = 0
                            nxt = ((raw >> 51) & 0xFFF) * 4
                        if is_bind:
                            ordinal = raw & 0xFFFF
                            addend = (raw >> 24) & 0xFF
                            imp = (cf.imports[ordinal]
                                   if ordinal < len(cf.imports) else None)
                            name = imp["name"] if imp else None
                            if name in by_symbol:
                                value = by_symbol[name] + addend + \
                                    (imp.get("addend", 0) if imp else 0)
                                struct.pack_into(
                                    "<Q", image, pos,
                                    value & 0xFFFFFFFFFFFFFFFF)
                                report["bound"] += 1
                                if auth:
                                    report["auth_resolved"] += 1
                            else:
                                report["unresolved_binds"] += 1
                        elif arm64e and auth:
                            # auth rebase: target32 is an offset from
                            # the image base; diversity/key ignored
                            target = raw & 0xFFFFFFFF
                            struct.pack_into(
                                "<Q", image, pos,
                                (load_base + target)
                                & 0xFFFFFFFFFFFFFFFF)
                            report["rebased"] += 1
                            report["auth_resolved"] += 1
                        elif arm64e:
                            target = raw & ((1 << 43) - 1)
                            high8 = (raw >> 43) & 0xFF
                            if fmt == DYLD_CHAINED_PTR_ARM64E:
                                value = ((high8 << 56) | target) + slide
                            else:  # offset: target from image base
                                value = (high8 << 56) | \
                                    ((load_base + target)
                                     & ((1 << 56) - 1))
                            struct.pack_into(
                                "<Q", image, pos,
                                value & 0xFFFFFFFFFFFFFFFF)
                            report["rebased"] += 1
                        else:
                            target = raw & ((1 << 36) - 1)
                            if fmt == DYLD_CHAINED_PTR_64:
                                value = target + slide
                            else:  # 64_OFFSET: target from image base
                                value = load_base + target
                            struct.pack_into(
                                "<Q", image, pos,
                                value & 0xFFFFFFFFFFFFFFFF)
                            report["rebased"] += 1
                        if nxt == 0:
                            break
                        pos += nxt
        return report

    # -- summary -------------------------------------------------------------
    def summary(self):
        return {
            "arch": self.arch,
            "cputype": hex(self.cputype),
            "cpusubtype": hex(self.cpusubtype),
            "filetype": self.filetype,
            "is_64": self.is_64,
            "is_pie": self.is_pie,
            "flags": hex(self.flags),
            "uuid": self.uuid,
            "id_dylib": self.id_dylib,
            "preferred_base": hex(self.preferred_base),
            "fat_slices": [(s.arch, s.offset, s.size)
                           for s in self.fat_slices],
            "segments": [(s.segname, hex(s.vmaddr), s.vmsize,
                          s.executable, s.writable) for s in self.segments],
            "sections": [f"{s.segname},{s.sectname}"
                         for s in self.all_sections()],
            "dylibs": [d.name for d in self.dylibs],
            "rpaths": list(self.rpaths),
            "symbols": len(self.symbols),
            "undefined_symbols": sum(1 for s in self.symbols
                                     if s.is_undefined),
            "exports": [e.name for e in self.exports],
            "binds": len(self.binds),
            "rebases": len(self.rebases),
            "indirect_slots": len(self.indirect_entries()),
            "function_starts": len(self.function_starts),
            "chained_fixups": (
                None if self.chained_fixups is None else {
                    "imports": len(self.chained_fixups.imports),
                    "pointer_formats": [
                        CHAINED_FORMAT_NAMES.get(f, str(f))
                        for f in self.chained_fixups.pointer_formats],
                }),
            "entry_offset": self.entry_offset,
            "code_signature": self.code_signature,
            "load_commands": [name for _c, name, _s in self.load_commands],
        }


# ------------------------------------------------------------------ parse
def _parse_fat(data):
    magic_be = struct.unpack_from(">I", data, 0)[0]
    if magic_be in (FAT_MAGIC, FAT_MAGIC_64):
        endian = ">"
    elif magic_be in (FAT_CIGAM, FAT_CIGAM_64):
        endian = "<"
    else:
        return None
    is64 = magic_be in (FAT_MAGIC_64, FAT_CIGAM_64)
    nfat = struct.unpack_from(endian + "I", data, 4)[0]
    slices, pos = [], 8
    for _ in range(nfat):
        if is64:
            cputype, subtype, offset, size, align, _res = \
                struct.unpack_from(endian + "IIQQII", data, pos)
            pos += 32
        else:
            cputype, subtype, offset, size, align = \
                struct.unpack_from(endian + "IIIII", data, pos)
            pos += 20
        slices.append(FatSlice(cputype, subtype, offset, size, align))
    return slices


def _select_slice(slices, prefer):
    """prefer: 'arm64' (default), 'x86_64', 'arm64e', or a cputype int."""
    if isinstance(prefer, int):
        wanted = [prefer]
    elif prefer == "x86_64":
        wanted = [CPU_TYPE_X86_64, CPU_TYPE_ARM64]
    elif prefer in ("arm64", "arm64e", None):
        wanted = [CPU_TYPE_ARM64, CPU_TYPE_X86_64]
    else:
        wanted = [CPU_TYPE_ARM64, CPU_TYPE_X86_64]
    for cputype in wanted:
        cands = [s for s in slices if s.cputype == cputype]
        if cands:
            if prefer == "arm64e":
                for s in cands:
                    if (s.cpusubtype & 0xFFFFFF) == CPU_SUBTYPE_ARM64E:
                        return s
            # Prefer plain arm64 over arm64e unless asked: arm64e-only
            # slices imply pointer authentication we cannot emulate.
            for s in cands:
                if (s.cpusubtype & 0xFFFFFF) != CPU_SUBTYPE_ARM64E:
                    return s
            return cands[0]
    return slices[0] if slices else None


def parse_macho(data: bytes, prefer="arm64") -> MachOImage:
    """Parse a thin or fat Mach-O.  For fat files the slice matching
    `prefer` ('arm64' default, 'arm64e', 'x86_64', or cputype int) is
    parsed; all slices are listed on the result."""
    if len(data) < 4:
        raise MachOError("file too small for Mach-O magic")
    slices = _parse_fat(data)
    fat_slices = slices or []
    offset = 0
    if slices:
        chosen = _select_slice(slices, prefer)
        if chosen is None:
            raise MachOError("fat file with no slices")
        offset = chosen.offset
        data = data[chosen.offset:chosen.offset + chosen.size]
        if len(data) < chosen.size:
            raise MachOError("fat slice truncated")
    if len(data) < 28:
        raise MachOError("truncated Mach-O header")
    magic_le = struct.unpack_from("<I", data, 0)[0]
    if magic_le == MH_MAGIC_64:
        endian, is_64 = "<", True
    elif magic_le == MH_CIGAM_64:
        endian, is_64 = ">", True
    elif magic_le == MH_MAGIC:
        endian, is_64 = "<", False
    elif magic_le == MH_CIGAM:
        endian, is_64 = ">", False
    else:
        raise MachOError(f"bad Mach-O magic 0x{magic_le:08x}")
    _magic, cputype, subtype, filetype, ncmds, sizeofcmds, flags = \
        struct.unpack_from(endian + "IIIIIII", data, 0)
    hdr_size = 32 if is_64 else 28
    img = MachOImage(cputype=cputype, cpusubtype=subtype,
                     filetype=filetype, flags=flags, is_64=is_64,
                     little_endian=(endian == "<"), slice_offset=offset,
                     fat_slices=fat_slices, _raw=data)
    pos = hdr_size
    symtab = dysymtab = None
    dyld_info_cmd = None
    exports_trie_cmd = chained_cmd = function_starts_cmd = None
    ordinal = 0
    for _ in range(ncmds):
        if pos + 8 > len(data):
            raise MachOError("load commands run past end of file")
        cmd, cmdsize = struct.unpack_from(endian + "II", data, pos)
        if cmdsize < 8 or pos + cmdsize > len(data):
            raise MachOError(f"bad load command size {cmdsize} at {pos}")
        body = data[pos:pos + cmdsize]
        img.load_commands.append(
            (cmd, LC_NAMES.get(cmd, f"LC_0x{cmd:x}"), cmdsize))
        if cmd in (LC_SEGMENT_64, LC_SEGMENT):
            img.segments.append(_parse_segment(body, endian, cmd))
        elif cmd == LC_SYMTAB:
            symtab = struct.unpack_from(endian + "IIII", body, 8)
        elif cmd == LC_DYSYMTAB:
            fields = struct.unpack_from(endian + "I" * 18, body, 8)
            names = ("ilocalsym", "nlocalsym", "iextdefsym", "nextdefsym",
                     "iundefsym", "nundefsym", "tocoff", "ntoc",
                     "modtaboff", "nmodtab", "extrefsymoff", "nextrefsyms",
                     "indirectsymoff", "nindirectsyms", "extreloff",
                     "nextrel", "locreloff", "nlocrel")
            dysymtab = dict(zip(names, fields))
            img.dysymtab = dysymtab
        elif cmd in (LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB,
                     LC_LAZY_LOAD_DYLIB, LC_LOAD_UPWARD_DYLIB, LC_ID_DYLIB):
            name_off, ts, cur_ver, compat_ver = \
                struct.unpack_from(endian + "IIII", body, 8)
            name, _ = _cstr(body, name_off)
            if cmd == LC_ID_DYLIB:
                img.id_dylib = name
            else:
                ordinal += 1
                img.dylibs.append(Dylib(name, cmd, ts, cur_ver,
                                        compat_ver, ordinal))
        elif cmd == LC_RPATH:
            name_off = struct.unpack_from(endian + "I", body, 8)[0]
            name, _ = _cstr(body, name_off)
            img.rpaths.append(name)
        elif cmd == LC_UUID:
            img.uuid = str(_uuid.UUID(bytes=body[8:24]))
        elif cmd in (LC_DYLD_INFO, LC_DYLD_INFO_ONLY):
            dyld_info_cmd = body
        elif cmd == LC_DYLD_EXPORTS_TRIE:
            exports_trie_cmd = struct.unpack_from(endian + "II", body, 8)
        elif cmd == LC_DYLD_CHAINED_FIXUPS:
            chained_cmd = struct.unpack_from(endian + "II", body, 8)
        elif cmd == LC_FUNCTION_STARTS:
            function_starts_cmd = struct.unpack_from(endian + "II", body, 8)
        elif cmd == LC_MAIN:
            img.entry_offset = struct.unpack_from(endian + "Q", body, 8)[0]
        elif cmd == LC_CODE_SIGNATURE:
            img.code_signature = struct.unpack_from(endian + "II", body, 8)
        elif cmd in (LC_ENCRYPTION_INFO, LC_ENCRYPTION_INFO_64):
            cryptoff, cryptsize, cryptid = \
                struct.unpack_from(endian + "III", body, 8)
            img.encryption = {"cryptoff": cryptoff, "cryptsize": cryptsize,
                              "cryptid": cryptid}
        pos += cmdsize

    if symtab:
        _parse_symtab(img, symtab, endian)
    if dysymtab and dysymtab.get("nindirectsyms"):
        off, count = dysymtab["indirectsymoff"], dysymtab["nindirectsyms"]
        img.indirect_symbols = list(
            struct.unpack_from(endian + "I" * count, data, off))
    if dyld_info_cmd is not None:
        _parse_dyld_info(img, dyld_info_cmd, endian)
    if exports_trie_cmd and exports_trie_cmd[1]:
        off, size = exports_trie_cmd
        img.exports = _parse_export_trie(data[off:off + size])
    if chained_cmd:
        img.chained_fixups = _parse_chained_fixups(img, chained_cmd, endian)
    if function_starts_cmd and function_starts_cmd[1]:
        off, size = function_starts_cmd
        img.function_starts = _parse_function_starts(img, data[off:off + size])
    return img


def _parse_segment(body, endian, cmd):
    if cmd == LC_SEGMENT_64:
        segname = _name16(body[8:24])
        vmaddr, vmsize, fileoff, filesize = \
            struct.unpack_from(endian + "QQQQ", body, 24)
        maxprot, initprot, nsects, flags = \
            struct.unpack_from(endian + "IIII", body, 56)
        sec_off, sec_size = 72, 80
    else:
        segname = _name16(body[8:24])
        vmaddr, vmsize, fileoff, filesize = \
            struct.unpack_from(endian + "IIII", body, 24)
        maxprot, initprot, nsects, flags = \
            struct.unpack_from(endian + "IIII", body, 40)
        sec_off, sec_size = 56, 68
    seg = Segment(segname, vmaddr, vmsize, fileoff, filesize,
                  maxprot, initprot, flags)
    for i in range(nsects):
        off = sec_off + i * sec_size
        sectname = _name16(body[off:off + 16])
        ssegname = _name16(body[off + 16:off + 32])
        if cmd == LC_SEGMENT_64:
            addr, size = struct.unpack_from(endian + "QQ", body, off + 32)
            offset, align, reloff, nreloc, sflags, r1, r2, r3 = \
                struct.unpack_from(endian + "IIIIIIII", body, off + 48)
        else:
            addr, size, offset, align, reloff, nreloc, sflags, r1, r2 = \
                struct.unpack_from(endian + "IIIIIIIII", body, off + 32)
            r3 = 0
        seg.sections.append(Section(sectname, ssegname, addr, size,
                                    offset, align, reloff, nreloc,
                                    sflags, r1, r2, r3))
    return seg


def _parse_symtab(img, symtab, endian):
    symoff, nsyms, stroff, strsize = symtab
    data = img._raw
    strings = data[stroff:stroff + strsize]
    for i in range(nsyms):
        if img.is_64:
            n_strx, n_type, n_sect, n_desc, n_value = \
                struct.unpack_from(endian + "IBBhQ", data, symoff + i * 16)
        else:
            n_strx, n_type, n_sect, n_desc, n_value = \
                struct.unpack_from(endian + "IBBhI", data, symoff + i * 12)
        name = ""
        if 0 < n_strx < len(strings):
            name, _ = _cstr(strings, n_strx)
        img.symbols.append(Symbol(name, n_type, n_sect, n_desc & 0xFFFF,
                                  n_value, i))


def _parse_function_starts(img, blob):
    starts, pos, addr = [], 0, img.preferred_base
    while pos < len(blob):
        delta, pos = read_uleb(blob, pos)
        if delta == 0:
            break
        addr += delta
        starts.append(addr)
    return starts


# ------------------------------------------------------------- dyld info
def _parse_dyld_info(img, body, endian):
    fields = struct.unpack_from(endian + "I" * 10, body, 8)
    names = ("rebase_off", "rebase_size", "bind_off", "bind_size",
             "weak_bind_off", "weak_bind_size", "lazy_bind_off",
             "lazy_bind_size", "export_off", "export_size")
    info = dict(zip(names, fields))
    img.dyld_info = info
    data = img._raw
    if info["rebase_size"]:
        img.rebases = _parse_rebase_opcodes(
            img, data[info["rebase_off"]:
                      info["rebase_off"] + info["rebase_size"]])
    for kind in ("bind", "weak", "lazy"):
        off, size = info[f"{kind}_off" if kind == "bind"
                         else f"{kind}_bind_off"], \
            info[f"{kind}_size" if kind == "bind" else f"{kind}_bind_size"]
        if size:
            img.binds.extend(_parse_bind_opcodes(
                img, data[off:off + size], kind))
    if info["export_size"] and not img.exports:
        img.exports = _parse_export_trie(
            data[info["export_off"]:info["export_off"] + info["export_size"]])


def _seg_vmaddr(img, seg_index, seg_offset):
    if seg_index >= len(img.segments):
        raise MachOError(f"dyld opcode segment index {seg_index} out of range")
    return img.segments[seg_index].vmaddr + seg_offset


def _parse_rebase_opcodes(img, blob):
    rebases, pos = [], 0
    seg_index, seg_offset, rtype = 0, 0, REBASE_TYPE_POINTER

    def emit():
        rebases.append(Rebase(seg_index, seg_offset,
                              _seg_vmaddr(img, seg_index, seg_offset), rtype))

    while pos < len(blob):
        byte = blob[pos]
        pos += 1
        opcode, imm = byte & REBASE_OPCODE_MASK, byte & REBASE_IMM_MASK
        if opcode == REBASE_OPCODE_DONE:
            break
        elif opcode == REBASE_OPCODE_SET_TYPE_IMM:
            rtype = imm
        elif opcode == REBASE_OPCODE_SET_SEGMENT_AND_OFFSET_ULEB:
            seg_index = imm
            seg_offset, pos = read_uleb(blob, pos)
        elif opcode == REBASE_OPCODE_ADD_ADDR_ULEB:
            delta, pos = read_uleb(blob, pos)
            seg_offset = (seg_offset + delta) & 0xFFFFFFFFFFFFFFFF
        elif opcode == REBASE_OPCODE_ADD_ADDR_IMM_SCALED:
            seg_offset += imm * 8
        elif opcode == REBASE_OPCODE_DO_REBASE_IMM_TIMES:
            for _ in range(imm):
                emit()
                seg_offset += 8
        elif opcode == REBASE_OPCODE_DO_REBASE_ULEB_TIMES:
            count, pos = read_uleb(blob, pos)
            for _ in range(count):
                emit()
                seg_offset += 8
        elif opcode == REBASE_OPCODE_DO_REBASE_ADD_ADDR_ULEB:
            emit()
            delta, pos = read_uleb(blob, pos)
            seg_offset += delta + 8
        elif opcode == REBASE_OPCODE_DO_REBASE_ULEB_TIMES_SKIPPING_ULEB:
            count, pos = read_uleb(blob, pos)
            skip, pos = read_uleb(blob, pos)
            for _ in range(count):
                emit()
                seg_offset += skip + 8
        else:
            raise MachOError(f"unknown rebase opcode 0x{opcode:02x}")
    return rebases


def _parse_bind_opcodes(img, blob, kind="bind"):
    binds, pos = [], 0
    seg_index, seg_offset = 0, 0
    symbol, ordinal, addend = "", 0, 0
    btype, weak = BIND_TYPE_POINTER, False
    table_remaining = 0

    def emit():
        nonlocal table_remaining
        entry = Bind(seg_index, seg_offset,
                     _seg_vmaddr(img, seg_index, seg_offset),
                     symbol, ordinal, addend, btype, weak, kind)
        if table_remaining > 0:
            # DO_BIND entries after SET_BIND_ORDINAL_TABLE_SIZE define
            # the threaded-bind ordinal table, not image slots.
            img.threaded_bind_table.append(entry)
            table_remaining -= 1
        else:
            binds.append(entry)

    while pos < len(blob):
        byte = blob[pos]
        pos += 1
        opcode, imm = byte & BIND_OPCODE_MASK, byte & BIND_IMM_MASK
        if opcode == BIND_OPCODE_DONE:
            if kind == "lazy":
                # Each lazy entry ends with DONE; stream continues.
                symbol, addend, weak = "", 0, False
                continue
            break
        elif opcode == BIND_OPCODE_SET_DYLIB_ORDINAL_IMM:
            ordinal = imm
        elif opcode == BIND_OPCODE_SET_DYLIB_ORDINAL_ULEB:
            ordinal, pos = read_uleb(blob, pos)
        elif opcode == BIND_OPCODE_SET_DYLIB_SPECIAL_IMM:
            ordinal = imm - 16 if imm & 0x8 else imm  # sign-extend 4 bits
        elif opcode == BIND_OPCODE_SET_SYMBOL_TRAILING_FLAGS_IMM:
            weak = bool(imm & BIND_SYMBOL_FLAGS_WEAK_IMPORT)
            symbol, pos = _cstr(blob, pos)
        elif opcode == BIND_OPCODE_SET_TYPE_IMM:
            btype = imm
        elif opcode == BIND_OPCODE_SET_ADDEND_SLEB:
            addend, pos = read_sleb(blob, pos)
        elif opcode == BIND_OPCODE_SET_SEGMENT_AND_OFFSET_ULEB:
            seg_index = imm
            seg_offset, pos = read_uleb(blob, pos)
        elif opcode == BIND_OPCODE_ADD_ADDR_ULEB:
            # ld64 encodes backward moves as 64-bit two's-complement
            # ULEB; dyld adds into a uintptr_t, so wrap.
            delta, pos = read_uleb(blob, pos)
            seg_offset = (seg_offset + delta) & 0xFFFFFFFFFFFFFFFF
        elif opcode == BIND_OPCODE_DO_BIND:
            emit()
            seg_offset += 8
        elif opcode == BIND_OPCODE_DO_BIND_ADD_ADDR_ULEB:
            emit()
            delta, pos = read_uleb(blob, pos)
            seg_offset = (seg_offset + delta + 8) & 0xFFFFFFFFFFFFFFFF
        elif opcode == BIND_OPCODE_DO_BIND_ADD_ADDR_IMM_SCALED:
            emit()
            seg_offset += imm * 8 + 8
        elif opcode == BIND_OPCODE_DO_BIND_ULEB_TIMES_SKIPPING_ULEB:
            count, pos = read_uleb(blob, pos)
            skip, pos = read_uleb(blob, pos)
            for _ in range(count):
                emit()
                seg_offset += skip + 8
        elif opcode == BIND_OPCODE_THREADED:
            if imm == BIND_SUBOPCODE_THREADED_SET_BIND_ORDINAL_TABLE_SIZE_ULEB:
                table_remaining, pos = read_uleb(blob, pos)
            elif imm == BIND_SUBOPCODE_THREADED_APPLY:
                img.threaded_applies.append(
                    _seg_vmaddr(img, seg_index, seg_offset))
            else:
                raise MachOError(f"unknown threaded bind subopcode {imm}")
        else:
            raise MachOError(f"unknown bind opcode 0x{opcode:02x}")
    return binds


# ------------------------------------------------------------- export trie
def _parse_export_trie(blob):
    exports = []

    def walk(pos, prefix, depth):
        if depth > 64 or pos >= len(blob):
            raise MachOError("export trie too deep / out of bounds")
        term_size, p = read_uleb(blob, pos, len(blob))
        if term_size:
            term_end = p + term_size
            flags, p = read_uleb(blob, p, term_end)
            if flags & EXPORT_SYMBOL_FLAGS_REEXPORT:
                ordinal, p = read_uleb(blob, p, term_end)
                import_name = ""
                if p < term_end and blob[p] != 0:
                    import_name, p = _cstr(blob, p, term_end)
                exports.append(Export(prefix, flags, 0, ordinal,
                                      import_name))
            elif flags & EXPORT_SYMBOL_FLAGS_STUB_AND_RESOLVER:
                stub, p = read_uleb(blob, p, term_end)
                resolver, p = read_uleb(blob, p, term_end)
                exports.append(Export(prefix, flags, resolver, stub))
            else:
                address, p = read_uleb(blob, p, term_end)
                exports.append(Export(prefix, flags, address))
            p = term_end
        if p >= len(blob):
            return
        nchildren = blob[p]
        p += 1
        for _ in range(nchildren):
            label, p = _cstr(blob, p)
            child_off, p = read_uleb(blob, p, len(blob))
            walk(child_off, prefix + label, depth + 1)

    if blob:
        walk(0, "", 0)
    return exports


# ---------------------------------------------------------- chained fixups
def _parse_chained_fixups(img, cmd, endian):
    dataoff, datasize = cmd
    blob = img._raw[dataoff:dataoff + datasize]
    if len(blob) < 28:
        raise MachOError("chained fixups payload too small")
    (version, starts_off, imports_off, symbols_off, imports_count,
     imports_format, symbols_format) = \
        struct.unpack_from(endian + "IIIIIII", blob, 0)
    cf = ChainedFixups(dataoff=dataoff, datasize=datasize,
                       fixups_version=version, starts_offset=starts_off,
                       imports_offset=imports_off,
                       symbols_offset=symbols_off,
                       imports_count=imports_count,
                       imports_format=imports_format,
                       symbols_format=symbols_format)
    # imports: dyld_chained_import { lib:8, weak_import:1,
    # name_offset:23 } (format 1, verified against ld64.lld output:
    # name_offset starts at bit 9); format 2 (addend) appends an
    # int32 addend as a second word, same first-word layout.
    for i in range(imports_count):
        if imports_format == 2:
            word, addend = struct.unpack_from(
                endian + "Ii", blob, imports_off + i * 8)
        else:
            word = struct.unpack_from(
                endian + "I", blob, imports_off + i * 4)[0]
            addend = 0
        lib = word & 0xFF
        if lib >= 0xF0:  # DYLD_CHAINED_IMPORT_ADDEND etc. specials
            lib_signed = lib - 256
        else:
            lib_signed = lib
        weak = bool(word & 0x100)
        name_off = (word >> 9) & 0x7FFFFF
        name, _ = _cstr(blob, symbols_off + name_off)
        cf.imports.append({"name": name, "lib_ordinal": lib_signed,
                           "weak_import": weak, "addend": addend})
    # starts: dyld_chained_starts_in_image { seg_count, seg_info_offset[] }
    if starts_off and starts_off + 4 <= len(blob):
        seg_count = struct.unpack_from(endian + "I", blob, starts_off)[0]
        for seg_index in range(seg_count):
            info_off = struct.unpack_from(
                endian + "I", blob, starts_off + 4 + seg_index * 4)[0]
            if info_off == 0:
                continue
            base = starts_off + info_off
            size, page_size, pointer_format = \
                struct.unpack_from(endian + "IHH", blob, base)
            segment_offset = struct.unpack_from(endian + "Q", blob,
                                                base + 8)[0]
            max_valid, page_count = \
                struct.unpack_from(endian + "IH", blob, base + 16)
            page_starts = list(struct.unpack_from(
                endian + "H" * page_count, blob, base + 22))
            # Overflow chain starts follow page_starts when a page
            # start is DYLD_CHAINED_PTR_START_MULTI (0xFFFE): entries
            # are consumed in page order, each list terminated by an
            # entry with DYLD_CHAINED_PTR_START_LAST (0x8000) set.
            overflow = []
            overflow_bytes = size - 22 - page_count * 2
            if overflow_bytes > 0:
                overflow = list(struct.unpack_from(
                    endian + "H" * (overflow_bytes // 2),
                    blob, base + 22 + page_count * 2))
            cf.segments.append({
                "seg_index": seg_index, "size": size,
                "page_size": page_size, "pointer_format": pointer_format,
                "segment_offset": segment_offset,
                "max_valid_pointer": max_valid,
                "page_starts": page_starts,
                "overflow_starts": overflow,
            })
            if pointer_format not in cf.pointer_formats:
                cf.pointer_formats.append(pointer_format)
    return cf
