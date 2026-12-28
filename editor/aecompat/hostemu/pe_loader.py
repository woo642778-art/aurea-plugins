"""PE (Windows .aex/.dll) loader: parse, map, relocate, plan imports.

Pure stdlib.  This *reads and maps* a PE image and produces an import
resolution plan; it does not execute native code (see x86_min.py for the
minimal interpreter and README-hostemu.md for the distance to running a
real .aex).  No third-party binary code is extracted or copied here --
parsing follows the public PE/COFF specification.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

DIR_EXPORT, DIR_IMPORT, DIR_RESOURCE, DIR_EXCEPTION, DIR_SECURITY, \
    DIR_BASERELOC, DIR_DEBUG, DIR_ARCH, DIR_GLOBALPTR, DIR_TLS, \
    DIR_LOADCFG, DIR_BOUND, DIR_IAT, DIR_DELAY, DIR_CLR = range(15)

RELOC_ABSOLUTE, RELOC_HIGH, RELOC_LOW, RELOC_HIGHLOW, RELOC_HIGHADJ, \
    RELOC_DIR64 = 0, 1, 2, 3, 4, 10

# DLLs a Windows AE effect typically imports; classification for the plan.
KNOWN_HOST_DLLS = {
    "kernel32.dll", "user32.dll", "gdi32.dll", "advapi32.dll",
    "msvcr120.dll", "msvcp120.dll", "vcruntime140.dll", "msvcp140.dll",
    "ucrtbase.dll", "api-ms-win-crt-runtime-l1-1-0.dll",
}


class PEError(ValueError):
    pass


@dataclass
class Section:
    name: str
    virtual_size: int
    virtual_address: int      # RVA
    size_of_raw_data: int
    pointer_to_raw_data: int
    characteristics: int

    @property
    def executable(self):
        return bool(self.characteristics & 0x20000000)

    @property
    def writable(self):
        return bool(self.characteristics & 0x80000000)


@dataclass
class ImportEntry:
    dll: str
    name: str | None          # None => import by ordinal
    ordinal: int | None
    iat_rva: int              # RVA of the IAT slot to patch
    hint: int = 0


@dataclass
class Relocation:
    rva: int
    type: int


@dataclass
class PEImage:
    machine: int
    is_64: bool
    image_base: int
    entry_rva: int
    size_of_image: int
    sections: list = field(default_factory=list)
    directories: list = field(default_factory=list)  # [(rva, size)] * 16
    imports: list = field(default_factory=list)
    exports: list = field(default_factory=list)      # [(name, rva)]
    relocations: list = field(default_factory=list)
    characteristics: int = 0
    subsystem: int = 0
    _raw: bytes = b""

    # -- RVA helpers ----------------------------------------------------
    def rva_to_offset(self, rva):
        for s in self.sections:
            span = max(s.virtual_size, s.size_of_raw_data)
            if s.virtual_address <= rva < s.virtual_address + span:
                return s.pointer_to_raw_data + (rva - s.virtual_address)
        if rva < 0x1000:      # headers are mapped 1:1
            return rva
        raise PEError(f"RVA 0x{rva:x} not in any section")

    def read_at_rva(self, rva, size):
        off = self.rva_to_offset(rva)
        return self._raw[off:off + size]

    def cstr_at_rva(self, rva):
        off = self.rva_to_offset(rva)
        end = self._raw.index(b"\x00", off)
        return self._raw[off:end].decode("ascii", "replace")

    # -- mapping + relocation -------------------------------------------
    def map_image(self, load_base=None):
        """Map sections into a flat bytearray at RVA offsets and apply
        base relocations for load_base (default: preferred base)."""
        load_base = self.image_base if load_base is None else load_base
        image = bytearray(self.size_of_image)
        hdr = min(len(self._raw), 0x1000)
        image[:hdr] = self._raw[:hdr]
        for s in self.sections:
            raw = self._raw[s.pointer_to_raw_data:
                            s.pointer_to_raw_data + s.size_of_raw_data]
            image[s.virtual_address:s.virtual_address + len(raw)] = raw
        delta = load_base - self.image_base
        applied = 0
        if delta:
            for rel in self.relocations:
                if rel.type == RELOC_DIR64:
                    val = struct.unpack_from("<Q", image, rel.rva)[0]
                    struct.pack_into("<Q", image, rel.rva, (val + delta) & 0xFFFFFFFFFFFFFFFF)
                    applied += 1
                elif rel.type == RELOC_HIGHLOW:
                    val = struct.unpack_from("<I", image, rel.rva)[0]
                    struct.pack_into("<I", image, rel.rva, (val + delta) & 0xFFFFFFFF)
                    applied += 1
                elif rel.type == RELOC_ABSOLUTE:
                    pass
                else:
                    raise PEError(f"unsupported relocation type {rel.type}")
        return image, applied

    # -- import resolution plan (no execution) ---------------------------
    def import_plan(self, stub_base=0x7F0000000000, stub_stride=0x10):
        """Assign each import a stub address and classify what must be
        implemented to run this binary: CRT/WinAPI shims vs unknown."""
        plan = []
        for i, imp in enumerate(self.imports):
            dll = imp.dll.lower()
            if dll in KNOWN_HOST_DLLS or dll.startswith("api-ms-win-"):
                kind = "winapi/crt-shim-needed"
            else:
                kind = "unknown-dll"
            plan.append({
                "dll": imp.dll, "name": imp.name, "ordinal": imp.ordinal,
                "iat_rva": imp.iat_rva,
                "stub_addr": stub_base + i * stub_stride, "kind": kind,
            })
        return plan

    def summary(self):
        return {
            "machine": hex(self.machine), "is_64": self.is_64,
            "image_base": hex(self.image_base), "entry_rva": hex(self.entry_rva),
            "size_of_image": self.size_of_image,
            "sections": [(s.name, hex(s.virtual_address), s.virtual_size,
                          s.executable, s.writable) for s in self.sections],
            "imports": len(self.imports), "exports": len(self.exports),
            "relocations": len(self.relocations),
            "import_dlls": sorted({i.dll for i in self.imports}),
        }


def parse_pe(data: bytes) -> PEImage:
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise PEError("not an MZ/PE file")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew + 4] != b"PE\x00\x00":
        raise PEError("missing PE signature")
    coff = e_lfanew + 4
    machine, nsections, _ts, _symtab, _nsyms, opt_size, chars = \
        struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    is_64 = magic == 0x20B
    if magic not in (0x10B, 0x20B):
        raise PEError(f"bad optional-header magic 0x{magic:x}")
    entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
    if is_64:
        image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        subsystem = struct.unpack_from("<H", data, opt + 68)[0]
        ndirs = struct.unpack_from("<I", data, opt + 108)[0]
        dirs_off = opt + 112
    else:
        image_base = struct.unpack_from("<I", data, opt + 28)[0]
        size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        subsystem = struct.unpack_from("<H", data, opt + 68)[0]
        ndirs = struct.unpack_from("<I", data, opt + 92)[0]
        dirs_off = opt + 96
    directories = []
    for i in range(min(ndirs, 16)):
        rva, size = struct.unpack_from("<II", data, dirs_off + i * 8)
        directories.append((rva, size))
    while len(directories) < 16:
        directories.append((0, 0))

    sections = []
    sec_off = opt + opt_size
    for i in range(nsections):
        off = sec_off + i * 40
        name = data[off:off + 8].split(b"\x00")[0].decode("ascii", "replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
        s_chars = struct.unpack_from("<I", data, off + 36)[0]
        sections.append(Section(name, vsize, vaddr, raw_size, raw_ptr, s_chars))

    pe = PEImage(machine=machine, is_64=is_64, image_base=image_base,
                 entry_rva=entry_rva, size_of_image=size_of_image,
                 sections=sections, directories=directories,
                 characteristics=chars, subsystem=subsystem, _raw=data)
    _parse_imports(pe)
    _parse_exports(pe)
    _parse_relocations(pe)
    return pe


def _parse_imports(pe: PEImage):
    rva, _size = pe.directories[DIR_IMPORT]
    if not rva:
        return
    thunk_size = 8 if pe.is_64 else 4
    ordinal_flag = 1 << (63 if pe.is_64 else 31)
    fmt = "<Q" if pe.is_64 else "<I"
    desc = rva
    while True:
        oft, _ts, _fwd, name_rva, ft = struct.unpack_from(
            "<IIIII", pe._raw, pe.rva_to_offset(desc))
        if oft == name_rva == ft == 0:
            break
        dll = pe.cstr_at_rva(name_rva)
        thunk_rva = oft or ft
        i = 0
        while True:
            val = struct.unpack_from(fmt, pe._raw,
                                     pe.rva_to_offset(thunk_rva + i * thunk_size))[0]
            if val == 0:
                break
            iat_rva = ft + i * thunk_size
            if val & ordinal_flag:
                pe.imports.append(ImportEntry(dll, None, val & 0xFFFF, iat_rva))
            else:
                hint = struct.unpack_from("<H", pe._raw,
                                          pe.rva_to_offset(val))[0]
                pe.imports.append(ImportEntry(dll, pe.cstr_at_rva(val + 2),
                                              None, iat_rva, hint))
            i += 1
        desc += 20


def _parse_exports(pe: PEImage):
    rva, _size = pe.directories[DIR_EXPORT]
    if not rva:
        return
    (_chars, _ts, _maj, _min, _name, _base, nfuncs, nnames,
     addr_funcs, addr_names) = struct.unpack_from(
        "<IIHHIIIIII", pe._raw, pe.rva_to_offset(rva))
    addr_ord = struct.unpack_from(
        "<I", pe._raw, pe.rva_to_offset(rva) + 36)[0]
    for i in range(nnames):
        name_rva = struct.unpack_from("<I", pe._raw,
                                      pe.rva_to_offset(addr_names + i * 4))[0]
        ordinal = struct.unpack_from("<H", pe._raw,
                                     pe.rva_to_offset(addr_ord + i * 2))[0]
        func_rva = struct.unpack_from("<I", pe._raw,
                                      pe.rva_to_offset(addr_funcs + ordinal * 4))[0]
        pe.exports.append((pe.cstr_at_rva(name_rva), func_rva))


def _parse_relocations(pe: PEImage):
    rva, size = pe.directories[DIR_BASERELOC]
    if not rva:
        return
    off = pe.rva_to_offset(rva)
    end = off + size
    while off < end:
        page_rva, block_size = struct.unpack_from("<II", pe._raw, off)
        if block_size < 8:
            break
        for i in range((block_size - 8) // 2):
            entry = struct.unpack_from("<H", pe._raw, off + 8 + i * 2)[0]
            pe.relocations.append(Relocation(page_rva + (entry & 0x0FFF),
                                             entry >> 12))
        off += block_size
