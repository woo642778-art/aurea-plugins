"""Binary / file readers for After Effects compatibility work (slice A).

Pure-stdlib, read-only parsers. Nothing in here executes plug-in code,
decrypts JSXBIN, or claims semantic understanding beyond what is parsed:

* PE (.aex and other Windows DLLs): DOS/PE headers, sections, imports,
  exports, the resource directory (with a PiPL extraction attempt) and
  VS_VERSIONINFO strings.
* Mach-O (.plugin files and .plugin bundles): fat/thin slices, load
  commands, segments/sections (incl. __TEXT/__DATA), symbol table,
  linked dylibs, and PiPL resources inside .rsrc resource forks.
* PiPL (Plug-In Property List): the Adobe property-list resource that
  carries Kind / Name / Category / AE_Effect_Match_Name etc.
* RIFX (.ffx animation presets, .aep projects): big-endian RIFF chunk
  walker plus best-effort extraction of effect / parameter / item names.
* .zxp (CEP extension packages): ZIP + CSXS/manifest.xml.
* .jsxbin: header detection and string extraction only. The bytecode is
  obfuscated/encrypted by Adobe's compiler; it is NOT decrypted here.
* .jsx: encoding detection and light script metadata.

``read_any(path)`` returns one uniform JSON-serialisable report dict::

    {
      "path": str, "format": str, "size": int | None,
      "effects": [{"name": ..., "matchName": ..., "category": ...}, ...],
      "params": [{"name": ..., "value_candidates": [...], ...}, ...],
      "executable_native": bool,      # contains native machine code
      "executable_reason": str,       # why / why not, and where it could run
      "warnings": [str, ...],
      "details": {... format-specific parsed structures ...},
    }

``executable_native`` means "this file contains native machine code for
some OS/CPU". It does NOT mean this editor can run it: an .aex needs the
Windows AE host ABI, a Mach-O .plugin needs macOS + the AE host ABI, etc.

All parsers are defensive: truncated / hostile inputs produce warnings
and partial results instead of exceptions (except for a missing path in
``read_any``, which raises FileNotFoundError like open() would).
"""

from __future__ import annotations

import plistlib
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path

__all__ = [
    "parse_pipl",
    "find_pipls",
    "parse_pe",
    "parse_macho",
    "parse_resource_fork",
    "parse_rifx",
    "read_ffx",
    "read_aep",
    "read_zxp",
    "read_jsxbin",
    "read_jsx",
    "read_any",
]

# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

_MAX_PIPL = 1024 * 1024
_MAX_SYMBOLS_REPORTED = 5000
_MAX_CHUNKS = 20000
_MAX_DEPTH = 64


def _u16(data: bytes, off: int, endian: str = "<") -> int | None:
    if off < 0 or off + 2 > len(data):
        return None
    return struct.unpack_from(endian + "H", data, off)[0]


def _u32(data: bytes, off: int, endian: str = "<") -> int | None:
    if off < 0 or off + 4 > len(data):
        return None
    return struct.unpack_from(endian + "I", data, off)[0]


def _u64(data: bytes, off: int, endian: str = "<") -> int | None:
    if off < 0 or off + 8 > len(data):
        return None
    return struct.unpack_from(endian + "Q", data, off)[0]


def _cstr(data: bytes, off: int, limit: int = 4096) -> str | None:
    """NUL-terminated ASCII-ish string at *off*, or None if out of range."""
    if off < 0 or off >= len(data):
        return None
    end = data.find(b"\x00", off, min(len(data), off + limit))
    if end < 0:
        end = min(len(data), off + limit)
    raw = data[off:end]
    return raw.decode("utf-8", "replace")


def _decode_text(raw: bytes) -> str:
    """Decode a PiPL / legacy Mac string: UTF-8 if valid, else cp1252.

    PiPL strings were historically written in the system code page, so a
    non-UTF-8 byte sequence cannot be decoded with certainty; cp1252 is
    the least surprising fallback and callers note it as a guess.
    """
    raw = raw.split(b"\x00", 1)[0]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def _pascal_or_cstr(raw: bytes) -> str | None:
    """PiPL text properties are Pascal strings (length byte + bytes).

    Some writers emit plain C strings instead, so accept both: a first
    byte that exactly (or plausibly) prefixes printable text wins.
    """
    if not raw:
        return None
    n = raw[0]
    if 0 < n < len(raw) and n <= len(raw) - 1:
        body = raw[1 : 1 + n]
        if all(b >= 0x09 for b in body):
            return _decode_text(body)
    text = _decode_text(raw).strip()
    return text or None


_PRINTABLE = re.compile(rb"[\x20-\x7e]{4,}")


def extract_strings(data: bytes, min_len: int = 4, limit: int = 2000) -> list[str]:
    """Printable ASCII runs and UTF-16LE runs, de-duplicated, in order."""
    out: list[str] = []
    seen: set[str] = set()
    pat = re.compile(rb"[\x20-\x7e]{%d,}" % max(3, min_len))
    for m in pat.finditer(data):
        s = m.group().decode("ascii")
        if s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                return out
    pat16 = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % max(3, min_len))
    for m in pat16.finditer(data):
        s = m.group().decode("utf-16-le", "replace")
        if s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                return out
    return out


# --------------------------------------------------------------------------
# PiPL (Plug-In Property List)
# --------------------------------------------------------------------------
#
# On-disk layout (Adobe PICA / AE_General.r):
#   [optional 2-byte prefix 01 00 in some resource-fork copies]
#   u32 version (0), u32 property count
#   per property: vendor fourcc, key fourcc, u32 propertyID,
#                 u32 propertyLength, propertyLength bytes of data
# Integers and fourccs are big-endian ("macOS byte order") in Mac
# resources. Windows PiPLs produced by PiPLTool store the same fields as
# little-endian integers, which byte-reverses the fourccs; both orders
# are tried and the one that yields known keys wins.
# propertyLength is documented as rounded up to a multiple of 4; some
# writers store the exact length and pad outside it. The walker accepts
# either by checking where the next plausible property header starts.

PIPL_KEYS = {
    b"kind": "Kind",
    b"name": "Name",
    b"catg": "Category",
    b"vers": "Version",
    b"wx86": "CodeWin32X86",
    b"8664": "CodeWin64X86",
    b"mi32": "CodeMacIntel32",
    b"mi64": "CodeMacIntel64",
    b"ma64": "CodeMacARM64",
    b"mach": "CodeMacMachO",
    b"pwpc": "CodeMacPowerPC",
    b"ppcb": "CodeMacCarbonPowerPC",
    b"m68k": "CodeMac68K",
    b"ePVR": "AE_PiPL_Version",
    b"eSVR": "AE_Effect_Spec_Version",
    b"eVER": "AE_Effect_Version",
    b"eINF": "AE_Effect_Info_Flags",
    b"eGLO": "AE_Effect_Global_OutFlags",
    b"eGL2": "AE_Effect_Global_OutFlags_2",
    b"eMNA": "AE_Effect_Match_Name",
    b"aeFL": "AE_Reserved_Info",
    b"eURL": "AE_Effect_Support_URL",
}

_PIPL_TEXT_KEYS = {b"name", b"catg", b"eMNA", b"eURL"}
_PIPL_ENTRY_KEYS = {b"wx86", b"8664", b"mi32", b"mi64", b"ma64",
                    b"mach", b"pwpc", b"ppcb", b"m68k"}
_PIPL_PAIR_KEYS = {b"ePVR", b"eSVR"}          # {major, minor}
_PIPL_INT_KEYS = {b"vers", b"eVER", b"eINF", b"eGLO", b"eGL2", b"aeFL"}


def _pipl_value(key: bytes, raw: bytes, endian: str):
    if key in _PIPL_TEXT_KEYS or key in _PIPL_ENTRY_KEYS:
        return _pascal_or_cstr(raw)
    if key == b"kind":
        # Kind data is a fourcc-ish token (e.g. the AEEffect/AEGP kind
        # codes) or, in some writers, a plain string. Keep it verbatim;
        # do not invent a mapping for codes we have not verified.
        body = raw.split(b"\x00", 1)[0]
        if body and all(0x20 <= b <= 0x7E for b in body):
            return body.decode("ascii")
        if len(raw) >= 4:
            return "0x%08x" % struct.unpack_from(endian + "I", raw, 0)[0]
        return None
    if key in _PIPL_PAIR_KEYS:
        if len(raw) >= 4 and len(raw) < 8:
            return list(struct.unpack_from(endian + "HH", raw, 0))
        if len(raw) >= 8:
            return list(struct.unpack_from(endian + "II", raw, 0))
        return None
    if key in _PIPL_INT_KEYS:
        if len(raw) >= 4:
            return struct.unpack_from(endian + "I", raw, 0)[0]
        return None
    # Unknown property: keep a bounded hex preview, never guess semantics.
    return {"raw_hex": raw[:64].hex(), "length": len(raw)}


def _try_parse_pipl(data: bytes, start: int, endian: str) -> dict | None:
    if len(data) - start < 8 or len(data) - start > _MAX_PIPL + 16:
        return None
    version = _u32(data, start, endian)
    count = _u32(data, start + 4, endian)
    if version is None or version > 16:
        return None
    if count is None or not (0 < count <= 1024):
        return None
    at = start + 8
    props: list[dict] = []
    known = 0
    for _ in range(count):
        if at + 16 > len(data):
            return None
        vendor = data[at : at + 4]
        key = data[at + 4 : at + 8]
        if endian == "<":
            vendor = vendor[::-1]
            key = key[::-1]
        if not all(0x20 <= b <= 0x7E for b in vendor + key):
            return None
        prop_id = _u32(data, at + 8, endian)
        length = _u32(data, at + 12, endian)
        if prop_id is None or length is None or length > _MAX_PIPL:
            return None
        body = at + 16
        if body + length > len(data):
            return None
        raw = data[body : body + length]
        if key in PIPL_KEYS:
            known += 1
        props.append({
            "vendor": vendor.decode("ascii", "replace"),
            "key": key.decode("ascii", "replace"),
            "name": PIPL_KEYS.get(key),
            "id": prop_id,
            "length": length,
            "offset": at,
            "value": _pipl_value(key, raw, endian),
        })
        nxt = body + length
        if len(props) < count:
            # Accept exact-length+external-padding writers too.
            def _plausible(p: int) -> bool:
                return p + 8 <= len(data) and all(
                    0x20 <= b <= 0x7E for b in data[p : p + 8])
            aligned = body + ((length + 3) & ~3)
            if not _plausible(nxt) and _plausible(aligned):
                nxt = aligned
        at = nxt
    if known == 0:
        return None
    result: dict = {
        "version": version,
        "count": count,
        "byte_order": "big" if endian == ">" else "little",
        "offset": start,
        "size": at - start,
        "properties": props,
        "kind": None, "name": None, "category": None, "matchName": None,
        "entry_points": {},
    }
    for p in props:
        key = p["key"].encode()
        if key == b"kind":
            result["kind"] = p["value"]
        elif key == b"name":
            result["name"] = p["value"]
        elif key == b"catg":
            result["category"] = p["value"]
        elif key == b"eMNA":
            result["matchName"] = p["value"]
        elif key in _PIPL_ENTRY_KEYS and p["value"]:
            result["entry_points"][p["name"]] = p["value"]
        elif p["name"]:
            result[p["name"]] = p["value"]
    return result


def parse_pipl(data: bytes, offset: int = 0) -> dict | None:
    """Parse one PiPL resource at *offset*. Returns None if it does not
    look like a PiPL (no known property keys / framing does not fit)."""
    if offset < 0 or offset >= len(data):
        return None
    starts = [offset]
    if data[offset : offset + 2] == b"\x01\x00":
        starts.append(offset + 2)
    best = None
    for start in starts:
        for endian in (">", "<"):
            got = _try_parse_pipl(data, start, endian)
            if got is not None:
                score = sum(1 for p in got["properties"] if p["name"])
                if best is None or score > best[0]:
                    best = (score, got)
    return best[1] if best else None


def find_pipls(data: bytes, limit: int = 32) -> list[dict]:
    """Scan arbitrary bytes (a whole .aex/.plugin) for PiPL resources.

    Candidates are anchored on the 'ADBE' vendor fourcc (byte-reversed
    'EBDA' in little-endian Windows PiPLs) and then fully validated by
    parse_pipl, so random 'ADBE' strings in code do not produce hits.
    A PiPL whose first property is not vendor 'ADBE' would be missed by
    this scan; resource-directory / resource-fork extraction is the
    primary path and does not have that limitation.
    """
    out: list[dict] = []
    seen_offsets: set[int] = set()
    for needle in (b"ADBE", b"EBDA"):
        pos = 0
        scanned = 0
        while scanned < 512 and len(out) < limit:
            idx = data.find(needle, pos)
            if idx < 0:
                break
            scanned += 1
            pos = idx + 1
            # header is version+count = 8 bytes before first property,
            # optionally preceded by the 01 00 prefix.
            for cand in (idx - 8, idx - 10):
                if cand < 0 or cand in seen_offsets:
                    continue
                got = parse_pipl(data, cand)
                if got is not None and (got.get("matchName") or got.get("name")
                                        or got.get("kind")):
                    seen_offsets.add(cand)
                    out.append(got)
                    break
    out.sort(key=lambda p: p["offset"])
    return out


# --------------------------------------------------------------------------
# PE (.aex / Windows DLL)
# --------------------------------------------------------------------------

_PE_MACHINES = {
    0x014C: "i386", 0x8664: "x86_64", 0x01C0: "arm", 0xAA64: "arm64",
    0x01F0: "powerpc", 0x0200: "ia64", 0x0000: "unknown",
}
_RT_NAMES = {
    1: "RT_CURSOR", 2: "RT_BITMAP", 3: "RT_ICON", 4: "RT_MENU",
    5: "RT_DIALOG", 6: "RT_STRING", 9: "RT_ACCELERATOR", 10: "RT_RCDATA",
    12: "RT_GROUP_CURSOR", 14: "RT_GROUP_ICON", 16: "RT_VERSION",
    24: "RT_MANIFEST",
}
_DATA_DIRS = ["export", "import", "resource", "exception", "certificate",
              "base_relocation", "debug", "architecture", "global_ptr",
              "tls", "load_config", "bound_import", "iat",
              "delay_import", "clr_runtime", "reserved"]


def _pe_rva_to_off(sections: list[dict], rva: int, data_len: int) -> int | None:
    for s in sections:
        start = s["virtual_address"]
        span = max(s["virtual_size"], s["raw_size"])
        if start <= rva < start + span:
            off = s["raw_offset"] + (rva - start)
            return off if 0 <= off < data_len else None
    # RVA inside the headers themselves maps 1:1.
    if 0 <= rva < data_len:
        return rva
    return None


def _parse_version_info(data: bytes) -> dict:
    """VS_VERSIONINFO: fixed info + StringFileInfo key/value pairs."""
    out: dict = {"strings": {}, "translations": []}
    if len(data) < 6:
        return out

    def align4(p: int) -> int:
        return (p + 3) & ~3

    def walk(off: int, end: int, depth: int) -> None:
        while off + 6 <= end and depth < 8:
            length = _u16(data, off) or 0
            value_len = _u16(data, off + 2) or 0
            vtype = _u16(data, off + 4) or 0
            if length < 6 or off + length > len(data) + 4:
                return
            node_end = min(off + length, end)
            # UTF-16LE NUL-terminated key
            p = off + 6
            chars = []
            while p + 2 <= node_end:
                ch = _u16(data, p) or 0
                p += 2
                if ch == 0:
                    break
                chars.append(chr(ch))
            key = "".join(chars)
            value_off = align4(p)
            if key == "VS_VERSION_INFO":
                sig = _u32(data, value_off)
                if sig == 0xFEEF04BD:
                    fv = [_u16(data, value_off + 8 + 2 * i) or 0 for i in range(4)]
                    pv = [_u16(data, value_off + 16 + 2 * i) or 0 for i in range(4)]
                    # stored as minor,major pairs
                    out["file_version"] = "%d.%d.%d.%d" % (fv[1], fv[0], fv[3], fv[2])
                    out["product_version"] = "%d.%d.%d.%d" % (pv[1], pv[0], pv[3], pv[2])
                walk(align4(value_off + value_len), node_end, depth + 1)
            elif key in ("StringFileInfo", "VarFileInfo") or depth >= 1 and value_len == 0:
                walk(value_off, node_end, depth + 1)
            elif key == "Translation":
                for i in range(value_len // 4):
                    lang = _u16(data, value_off + 4 * i)
                    codepage = _u16(data, value_off + 4 * i + 2)
                    out["translations"].append({"language": lang, "codepage": codepage})
            elif key and depth >= 2:
                raw = data[value_off : value_off + (value_len * 2 if vtype else value_len)]
                out["strings"][key] = raw.decode("utf-16-le", "replace").rstrip("\x00")
            off = align4(off + length) if length else end

    walk(0, len(data), 0)
    return out


def parse_pe(data: bytes) -> dict:
    """Parse a PE image. Returns a details dict (see read_any wrapping)."""
    warnings: list[str] = []
    result: dict = {"warnings": warnings, "pipls": [], "imports": [],
                    "exports": [], "sections": [], "resources": []}
    if len(data) < 0x40 or data[:2] != b"MZ":
        warnings.append("not a PE file: missing MZ DOS signature")
        return result
    e_lfanew = _u32(data, 0x3C) or 0
    result["dos"] = {"e_magic": "MZ", "e_lfanew": e_lfanew}
    if e_lfanew + 24 > len(data) or data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
        warnings.append("missing PE signature at e_lfanew=%d (DOS stub only?)" % e_lfanew)
        return result
    coff = e_lfanew + 4
    machine = _u16(data, coff) or 0
    n_sections = _u16(data, coff + 2) or 0
    timestamp = _u32(data, coff + 4) or 0
    opt_size = _u16(data, coff + 16) or 0
    characteristics = _u16(data, coff + 18) or 0
    result["coff"] = {
        "machine": _PE_MACHINES.get(machine, "0x%04x" % machine),
        "machine_raw": machine,
        "num_sections": n_sections,
        "timestamp": timestamp,
        "characteristics": characteristics,
        "is_dll": bool(characteristics & 0x2000),
    }
    opt = coff + 20
    magic = _u16(data, opt) or 0
    is64 = magic == 0x20B
    if magic not in (0x10B, 0x20B):
        warnings.append("unknown optional-header magic 0x%04x" % magic)
    dirs_off = opt + (112 if is64 else 96)
    n_dirs = _u32(data, dirs_off - 4) or 0
    directories: dict[str, dict] = {}
    for i in range(min(n_dirs, 16)):
        rva = _u32(data, dirs_off + 8 * i) or 0
        size = _u32(data, dirs_off + 8 * i + 4) or 0
        if rva or size:
            directories[_DATA_DIRS[i]] = {"rva": rva, "size": size}
    result["optional_header"] = {
        "format": "PE32+" if is64 else "PE32",
        "entry_point_rva": _u32(data, opt + 16),
        "image_base": _u64(data, opt + 24) if is64 else _u32(data, opt + 28),
        "section_alignment": _u32(data, opt + 32),
        "file_alignment": _u32(data, opt + 36),
        "size_of_image": _u32(data, opt + 56),
        "subsystem": _u16(data, opt + 68),
        "dll_characteristics": _u16(data, opt + 70),
        "directories": directories,
    }
    # sections
    sec_off = opt + opt_size
    sections = []
    for i in range(min(n_sections, 96)):
        p = sec_off + 40 * i
        if p + 40 > len(data):
            warnings.append("section table truncated at section %d" % i)
            break
        name = data[p : p + 8].split(b"\x00", 1)[0].decode("ascii", "replace")
        sections.append({
            "name": name,
            "virtual_size": _u32(data, p + 8) or 0,
            "virtual_address": _u32(data, p + 12) or 0,
            "raw_size": _u32(data, p + 16) or 0,
            "raw_offset": _u32(data, p + 20) or 0,
            "characteristics": _u32(data, p + 36) or 0,
        })
    result["sections"] = sections

    def rva_off(rva: int) -> int | None:
        return _pe_rva_to_off(sections, rva, len(data))

    # ---- imports -------------------------------------------------------
    imp = directories.get("import")
    if imp:
        off = rva_off(imp["rva"])
        thunk_size = 8 if is64 else 4
        ordinal_flag = 1 << (63 if is64 else 31)
        seen = 0
        while off is not None and off + 20 <= len(data) and seen < 512:
            oft, _ts, _fwd, name_rva, ft = struct.unpack_from("<IIIII", data, off)
            if oft == name_rva == ft == 0:
                break
            seen += 1
            noff = rva_off(name_rva)
            dll = _cstr(data, noff) if noff is not None else None
            funcs: list[dict] = []
            toff = rva_off(oft or ft)
            j = 0
            while toff is not None and j < 8192:
                p = toff + j * thunk_size
                val = _u64(data, p) if is64 else _u32(data, p)
                if not val:
                    break
                if val & ordinal_flag:
                    funcs.append({"ordinal": val & 0xFFFF})
                else:
                    hn = rva_off(val & 0x7FFFFFFF)
                    if hn is not None:
                        funcs.append({"hint": _u16(data, hn),
                                      "name": _cstr(data, hn + 2)})
                j += 1
            result["imports"].append({"dll": dll, "functions": funcs})
            off += 20

    # ---- exports -------------------------------------------------------
    exp = directories.get("export")
    if exp:
        off = rva_off(exp["rva"])
        if off is not None and off + 40 <= len(data):
            (_ch, _ts, _maj, _min, name_rva, base, n_funcs, n_names,
             addr_funcs, addr_names, addr_ords) = struct.unpack_from(
                "<IIHHIIIIIII", data, off)
            noff = rva_off(name_rva)
            result["export_dll_name"] = _cstr(data, noff) if noff is not None else None
            name_by_index: dict[int, str] = {}
            names_off, ords_off = rva_off(addr_names), rva_off(addr_ords)
            if names_off is not None and ords_off is not None:
                for i in range(min(n_names, 65536)):
                    nrva = _u32(data, names_off + 4 * i)
                    idx = _u16(data, ords_off + 2 * i)
                    if nrva is None or idx is None:
                        break
                    so = rva_off(nrva)
                    if so is not None:
                        name_by_index[idx] = _cstr(data, so) or ""
            funcs_off = rva_off(addr_funcs)
            for i in range(min(n_funcs, 65536)):
                frva = _u32(data, funcs_off + 4 * i) if funcs_off is not None else None
                entry = {"ordinal": base + i, "rva": frva,
                         "name": name_by_index.get(i)}
                if frva is not None and exp["rva"] <= frva < exp["rva"] + exp["size"]:
                    fo = rva_off(frva)
                    entry["forwarder"] = _cstr(data, fo) if fo is not None else None
                result["exports"].append(entry)

    # ---- resources (PiPL + version) ------------------------------------
    res = directories.get("resource")
    if res:
        base_off = rva_off(res["rva"])
        if base_off is not None:
            leaves: list[dict] = []

            def res_name(raw: int) -> str | int:
                if raw & 0x80000000:
                    p = base_off + (raw & 0x7FFFFFFF)
                    ln = _u16(data, p) or 0
                    return data[p + 2 : p + 2 + 2 * ln].decode("utf-16-le", "replace")
                return raw & 0xFFFF

            def walk_res(off: int, path: list, depth: int) -> None:
                if depth > 4 or off + 16 > len(data) or len(leaves) > 4096:
                    return
                n_named = _u16(data, off + 12) or 0
                n_id = _u16(data, off + 14) or 0
                for i in range(n_named + n_id):
                    e = off + 16 + 8 * i
                    if e + 8 > len(data):
                        return
                    name_raw = _u32(data, e) or 0
                    target = _u32(data, e + 4) or 0
                    label = res_name(name_raw)
                    if target & 0x80000000:
                        walk_res(base_off + (target & 0x7FFFFFFF),
                                 path + [label], depth + 1)
                    else:
                        de = base_off + target
                        if de + 16 <= len(data):
                            drva, dsize, codepage = struct.unpack_from("<III", data, de)
                            doff = rva_off(drva)
                            leaves.append({
                                "path": path + [label],
                                "type": path[0] if path else label,
                                "rva": drva, "size": dsize,
                                "codepage": codepage, "offset": doff,
                            })

            walk_res(base_off, [], 0)
            for leaf in leaves:
                t = leaf["type"]
                leaf["type_name"] = (_RT_NAMES.get(t, str(t)) if isinstance(t, int)
                                     else str(t))
                result["resources"].append(
                    {k: leaf[k] for k in ("path", "type_name", "size", "codepage")})
                if leaf["offset"] is None:
                    continue
                blob = data[leaf["offset"] : leaf["offset"] + leaf["size"]]
                if t == 16:  # RT_VERSION
                    result["version_info"] = _parse_version_info(blob)
                # Every leaf gets a PiPL validation attempt: the type
                # may be a named 'PiPL' type, id 16000, or something
                # vendor-specific; parse_pipl only accepts real PiPLs.
                got = parse_pipl(blob)
                if got is not None:
                    got["source"] = "pe-resource %r" % (leaf["path"],)
                    result["pipls"].append(got)
    if not result["pipls"]:
        # Fallback: validated scan of the whole image (PiPL may live in a
        # resource type we did not recognise, or a packed layout).
        for got in find_pipls(data):
            got["source"] = "pe-image-scan"
            result["pipls"].append(got)
        if result["pipls"]:
            warnings.append("PiPL found by whole-image scan, not via the "
                            "resource directory")
    if not result["pipls"]:
        warnings.append("no PiPL resource found (effect may register via "
                        "PF_Cmd_GLOBAL_SETUP only, or be packed/obfuscated)")
    return result


# --------------------------------------------------------------------------
# Macintosh resource fork (.rsrc) - where bundle PiPLs live
# --------------------------------------------------------------------------

def parse_resource_fork(data: bytes) -> dict:
    """Parse a classic Mac resource fork. Returns resources with the
    'PiPL' ones decoded; other types are listed but not interpreted."""
    warnings: list[str] = []
    out: dict = {"warnings": warnings, "resources": [], "pipls": []}
    if len(data) < 16:
        warnings.append("resource fork too small (%d bytes)" % len(data))
        return out
    data_off, map_off, data_len, map_len = struct.unpack_from(">IIII", data, 0)
    if map_off + 28 > len(data) or data_off > len(data):
        warnings.append("resource fork header offsets out of range "
                        "(data=%d map=%d file=%d)" % (data_off, map_off, len(data)))
        return out
    type_list_off = _u16(data, map_off + 24, ">")
    name_list_off = _u16(data, map_off + 26, ">")
    if type_list_off is None or name_list_off is None:
        warnings.append("resource map truncated")
        return out
    tl = map_off + type_list_off
    n_types = (_u16(data, tl, ">") or 0) + 1
    if n_types > 1024:
        warnings.append("implausible resource type count %d" % n_types)
        return out
    for i in range(n_types):
        e = tl + 2 + 8 * i
        if e + 8 > len(data):
            break
        rtype = data[e : e + 4].decode("mac_roman", "replace")
        n_refs = (_u16(data, e + 4, ">") or 0) + 1
        ref_off = _u16(data, e + 6, ">") or 0
        for j in range(min(n_refs, 4096)):
            r = tl + ref_off + 12 * j
            if r + 12 > len(data):
                break
            rid = struct.unpack_from(">h", data, r)[0]
            name_off = struct.unpack_from(">h", data, r + 2)[0]
            attrs = data[r + 4]
            blob_off = int.from_bytes(data[r + 5 : r + 8], "big")
            name = None
            if name_off >= 0:
                np_ = map_off + name_list_off + name_off
                if np_ < len(data):
                    ln = data[np_]
                    name = data[np_ + 1 : np_ + 1 + ln].decode("mac_roman", "replace")
            p = data_off + blob_off
            blob = b""
            if p + 4 <= len(data):
                blen = _u32(data, p, ">") or 0
                blob = data[p + 4 : p + 4 + blen]
            entry = {"type": rtype, "id": rid, "name": name,
                     "attributes": attrs, "size": len(blob)}
            out["resources"].append(entry)
            if rtype == "PiPL":
                got = parse_pipl(blob)
                if got is not None:
                    got["source"] = "resource-fork PiPL id=%d" % rid
                    out["pipls"].append(got)
                else:
                    warnings.append("PiPL resource id=%d did not validate "
                                    "as a property list" % rid)
    return out


# --------------------------------------------------------------------------
# Mach-O (.plugin binary / bundle executable)
# --------------------------------------------------------------------------

_MACHO_MAGICS = {
    b"\xfe\xed\xfa\xce": ("big", False), b"\xce\xfa\xed\xfe": ("little", False),
    b"\xfe\xed\xfa\xcf": ("big", True), b"\xcf\xfa\xed\xfe": ("little", True),
}
_FAT_MAGICS = {b"\xca\xfe\xba\xbe": ("big", False), b"\xbe\xba\xfe\xca": ("little", False),
               b"\xca\xfe\xba\xbf": ("big", True), b"\xbf\xba\xfe\xca": ("little", True)}
_CPU_TYPES = {7: "i386", 0x01000007: "x86_64", 12: "arm", 0x0100000C: "arm64",
              0x0200000C: "arm64_32", 18: "powerpc", 0x01000012: "powerpc64"}
_MH_FILETYPES = {1: "object", 2: "executable", 6: "dylib", 8: "bundle",
                 9: "dylib_stub", 10: "dsym", 11: "kext_bundle"}
_LC_NAMES = {
    0x1: "LC_SEGMENT", 0x2: "LC_SYMTAB", 0x5: "LC_UNIXTHREAD",
    0xB: "LC_DYSYMTAB", 0xC: "LC_LOAD_DYLIB", 0xD: "LC_ID_DYLIB",
    0xE: "LC_LOAD_DYLINKER", 0xF: "LC_ID_DYLINKER", 0x18: "LC_LOAD_WEAK_DYLIB",
    0x19: "LC_SEGMENT_64", 0x1B: "LC_UUID", 0x1C: "LC_RPATH",
    0x1D: "LC_CODE_SIGNATURE", 0x1E: "LC_SEGMENT_SPLIT_INFO",
    0x1F: "LC_REEXPORT_DYLIB", 0x20: "LC_LAZY_LOAD_DYLIB",
    0x21: "LC_ENCRYPTION_INFO", 0x22: "LC_DYLD_INFO", 0x24: "LC_LOAD_UPWARD_DYLIB",
    0x26: "LC_FUNCTION_STARTS", 0x29: "LC_DATA_IN_CODE", 0x2B: "LC_DYLIB_CODE_SIGN_DRS",
    0x2C: "LC_ENCRYPTION_INFO_64", 0x2E: "LC_LINKER_OPTION", 0x2F: "LC_LINKER_OPTIMIZATION_HINT",
    0x80000022: "LC_DYLD_INFO_ONLY", 0x80000028: "LC_MAIN",
    0x8000001C: "LC_RPATH", 0x80000018: "LC_LOAD_WEAK_DYLIB",
}


def _parse_macho_thin(data: bytes, base: int, endian_name: str, is64: bool) -> dict:
    e = ">" if endian_name == "big" else "<"
    warnings: list[str] = []
    out: dict = {"warnings": warnings, "offset": base, "is64": is64,
                 "byte_order": endian_name, "load_commands": [],
                 "segments": [], "symbols": [], "dylibs": []}
    hdr = 32 if is64 else 28
    if base + hdr > len(data):
        warnings.append("truncated Mach-O header")
        return out
    (_magic, cputype, cpusub, filetype, ncmds, sizeofcmds,
     flags) = struct.unpack_from(e + "IIIIIII", data, base)
    out.update({
        "cpu": _CPU_TYPES.get(cputype, "0x%08x" % cputype),
        "cpu_type_raw": cputype, "cpu_subtype": cpusub & 0xFFFFFF,
        "filetype": _MH_FILETYPES.get(filetype, str(filetype)),
        "ncmds": ncmds, "sizeofcmds": sizeofcmds, "flags": flags,
    })
    at = base + hdr
    symtab = None
    for i in range(min(ncmds, 4096)):
        if at + 8 > len(data):
            warnings.append("load commands truncated at %d" % i)
            break
        cmd, cmdsize = struct.unpack_from(e + "II", data, at)
        if cmdsize < 8 or at + cmdsize > len(data) + 8:
            warnings.append("bad load command size %d at %d" % (cmdsize, at))
            break
        name = _LC_NAMES.get(cmd, "LC_0x%x" % cmd)
        entry: dict = {"cmd": name, "cmd_raw": cmd, "offset": at, "size": cmdsize}
        body = data[at : at + cmdsize]
        if cmd in (0x1, 0x19):  # segment
            segname = body[8:24].split(b"\x00", 1)[0].decode("ascii", "replace")
            if is64:
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from(e + "QQQQ", body, 24)
                maxprot, initprot, nsects, segflags = struct.unpack_from(e + "IIII", body, 56)
                sect_at, sect_size = 72, 80
            else:
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from(e + "IIII", body, 24)
                maxprot, initprot, nsects, segflags = struct.unpack_from(e + "IIII", body, 40)
                sect_at, sect_size = 56, 68
            seg = {"name": segname, "vmaddr": vmaddr, "vmsize": vmsize,
                   "fileoff": fileoff, "filesize": filesize,
                   "maxprot": maxprot, "initprot": initprot,
                   "flags": segflags, "sections": []}
            for s in range(min(nsects, 512)):
                p = sect_at + s * sect_size
                if p + sect_size > len(body):
                    break
                sb = body[p : p + sect_size]
                sectname = sb[0:16].split(b"\x00", 1)[0].decode("ascii", "replace")
                sseg = sb[16:32].split(b"\x00", 1)[0].decode("ascii", "replace")
                if is64:
                    addr, size = struct.unpack_from(e + "QQ", sb, 32)
                    offset, align, reloff, nreloc, sflags = struct.unpack_from(e + "IIIII", sb, 48)
                else:
                    addr, size, offset, align, reloff, nreloc, sflags = \
                        struct.unpack_from(e + "IIIIIII", sb, 32)
                seg["sections"].append({
                    "name": sectname, "segment": sseg, "addr": addr,
                    "size": size, "offset": offset, "align": align,
                    "flags": sflags})
            out["segments"].append(seg)
            entry["segment"] = segname
        elif cmd == 0x2:  # LC_SYMTAB
            symoff, nsyms, stroff, strsize = struct.unpack_from(e + "IIII", body, 8)
            symtab = (symoff, nsyms, stroff, strsize)
            entry.update({"symoff": symoff, "nsyms": nsyms,
                          "stroff": stroff, "strsize": strsize})
        elif cmd in (0xC, 0xD, 0x18, 0x80000018, 0x1F, 0x20, 0x24, 0xE, 0x1C, 0x8000001C):
            str_off = _u32(body, 8, e) or 0
            text = _cstr(body, str_off) if 0 < str_off < len(body) else None
            entry["name"] = text
            if cmd != 0x1C and cmd != 0x8000001C and text:
                out["dylibs"].append({"cmd": name, "name": text})
            elif text:
                out.setdefault("rpaths", []).append(text)
        elif cmd == 0x1B:  # LC_UUID
            entry["uuid"] = body[8:24].hex()
        elif cmd in (0x1D, 0x26, 0x29, 0x1E):  # linkedit data
            entry["dataoff"], entry["datasize"] = struct.unpack_from(e + "II", body, 8)
        elif cmd == 0x80000028:  # LC_MAIN
            entry["entryoff"], entry["stacksize"] = struct.unpack_from(e + "QQ", body, 8)
        out["load_commands"].append(entry)
        at += cmdsize
    # symbol table
    if symtab:
        symoff, nsyms, stroff, strsize = symtab
        out["symbol_count"] = nsyms
        nlist = 16 if is64 else 12
        strtab = data[base + stroff : base + stroff + strsize]
        for i in range(min(nsyms, _MAX_SYMBOLS_REPORTED)):
            p = base + symoff + i * nlist
            if p + nlist > len(data):
                warnings.append("symbol table truncated at %d" % i)
                break
            n_strx = _u32(data, p, e) or 0
            n_type = data[p + 4]
            n_sect = data[p + 5]
            n_desc = _u16(data, p + 6, e) or 0
            n_value = (_u64(data, p + 8, e) if is64 else _u32(data, p + 8, e)) or 0
            sym_name = _cstr(strtab, n_strx) if n_strx < len(strtab) else None
            out["symbols"].append({
                "name": sym_name, "type": n_type, "sect": n_sect,
                "desc": n_desc, "value": n_value,
                "external": bool(n_type & 0x01),
                "undefined": (n_type & 0x0E) == 0,
            })
        if nsyms > _MAX_SYMBOLS_REPORTED:
            warnings.append("symbol list truncated to %d of %d"
                            % (_MAX_SYMBOLS_REPORTED, nsyms))
    else:
        out["symbol_count"] = 0
        warnings.append("no LC_SYMTAB (stripped binary: only dynamic "
                        "symbols, not parsed here, would remain)")
    return out


def parse_macho(data: bytes) -> dict:
    """Parse a thin or fat Mach-O. Slices are parsed independently."""
    warnings: list[str] = []
    out: dict = {"warnings": warnings, "slices": [], "pipls": []}
    magic = data[:4]
    if magic in _FAT_MAGICS:
        endian_name, fat64 = _FAT_MAGICS[magic]
        e = ">" if endian_name == "big" else "<"
        out["fat"] = True
        narch = _u32(data, 4, e) or 0
        if narch > 64:
            warnings.append("implausible fat arch count %d" % narch)
            return out
        at = 8
        for _ in range(narch):
            if fat64:
                if at + 32 > len(data):
                    break
                cputype, cpusub, offset, size, align = struct.unpack_from(e + "IIQQI", data, at)
                at += 32
            else:
                if at + 20 > len(data):
                    break
                cputype, cpusub, offset, size, align = struct.unpack_from(e + "IIIII", data, at)
                at += 20
            sub = data[offset : offset + size]
            m = sub[:4]
            if m in _MACHO_MAGICS:
                en, is64 = _MACHO_MAGICS[m]
                sl = _parse_macho_thin(data, offset, en, is64)
            else:
                sl = {"warnings": ["fat slice at %d is not Mach-O" % offset],
                      "offset": offset}
            sl["fat_cpu"] = _CPU_TYPES.get(cputype, "0x%08x" % cputype)
            sl["fat_size"] = size
            sl["fat_align"] = align
            out["slices"].append(sl)
    elif magic in _MACHO_MAGICS:
        out["fat"] = False
        en, is64 = _MACHO_MAGICS[magic]
        out["slices"].append(_parse_macho_thin(data, 0, en, is64))
    else:
        warnings.append("not a Mach-O file (magic %s)" % data[:4].hex())
        return out
    # PiPLs are normally in the bundle's .rsrc, but some plug-ins embed
    # one in __TEXT; a validated scan finds those without false hits.
    for got in find_pipls(data):
        got["source"] = "macho-image-scan"
        out["pipls"].append(got)
    return out


# --------------------------------------------------------------------------
# RIFX (.aep project = form 'Egg!', .ffx preset = form 'FaFX')
# --------------------------------------------------------------------------
#
# Big-endian RIFF: 'RIFX' u32be size, 4-byte form type, then chunks of
# (4-byte tag, u32be body size, body, pad byte if body size is odd).
# 'LIST' chunks start their body with a 4-byte list type followed by
# child chunks. A few tags (tdsn/pdnm/fnam/vfdn) are wrappers whose body
# is a chunk sequence, in practice a single 'Utf8' chunk holding a name:
#   tdsn = property display name ('-_0_/-' = not renamed)
#   pdnm = effect parameter name (or popup items separated by '|')
#   fnam = effect instance name as saved (display language dependent)
# The full .aep/.ffx semantics are undocumented by Adobe; extraction
# below is deliberately labelled candidate-level where it is heuristic.

_RIFX_WRAPPERS = {b"tdsn", b"pdnm", b"fnam", b"vfdn"}
# Vendor prefixes commonly seen at the start of effect matchNames.
# Used only to score string candidates, never as proof of identity.
_MATCHNAME_PREFIXES = ("ADBE ", "ADBE_", "CC ", "S_", "BCC ", "BCC+",
                       "Trapcode ", "RE:Vision", "OFX ", "sapphire",
                       "NewBlue", "GenArts", "uni.", "VR ", "AE ")


class _Chunk:
    __slots__ = ("tag", "list_type", "offset", "body", "children", "path")

    def __init__(self, tag, list_type, offset, body, path):
        self.tag = tag
        self.list_type = list_type
        self.offset = offset
        self.body = body
        self.children: list[_Chunk] = []
        self.path = path


def _walk_rifx(data: bytes, warnings: list[str]) -> tuple[str | None, list[_Chunk], int]:
    """Returns (form_type, top_chunks, declared_end_offset)."""
    if len(data) < 12 or data[:4] not in (b"RIFX", b"RIFF"):
        warnings.append("not a RIFX/RIFF file (magic %r)" % data[:4])
        return None, [], 0
    endian = ">" if data[:4] == b"RIFX" else "<"
    if endian == "<":
        warnings.append("little-endian RIFF container; AE writes big-endian RIFX")
    declared = _u32(data, 4, endian) or 0
    end = min(len(data), 8 + declared)
    if 8 + declared > len(data):
        warnings.append("declared RIFX size %d exceeds file size %d; "
                        "walking what is present" % (declared, len(data)))
    form = data[8:12].decode("ascii", "replace")
    count = [0]

    def walk(start: int, stop: int, depth: int, path: str) -> list[_Chunk]:
        chunks: list[_Chunk] = []
        at = start
        while at + 8 <= stop:
            if count[0] >= _MAX_CHUNKS:
                warnings.append("chunk count cap %d reached; tree truncated"
                                % _MAX_CHUNKS)
                break
            tag = data[at : at + 4]
            size = _u32(data, at + 4, endian) or 0
            body_start = at + 8
            body_end = body_start + size
            if body_end > stop:
                warnings.append("chunk %r at %d overruns container "
                                "(size %d); clamped" % (tag, at, size))
                body_end = stop
            body = data[body_start:body_end]
            tag_s = tag.decode("ascii", "replace")
            list_type = None
            label = tag_s
            children: list[_Chunk] = []
            if tag == b"LIST" and len(body) >= 4 and depth < _MAX_DEPTH:
                list_type = body[:4].decode("ascii", "replace")
                label = "LIST:" + list_type
                # LIST:btdk holds raw text, not chunks.
                if list_type != "btdk":
                    children = walk(body_start + 4, body_end, depth + 1,
                                    path + "/" + label)
            elif tag in _RIFX_WRAPPERS and depth < _MAX_DEPTH:
                children = walk(body_start, body_end, depth + 1,
                                path + "/" + label)
            chunk = _Chunk(tag_s, list_type, at, body, path + "/" + label)
            chunk.children = children
            chunks.append(chunk)
            count[0] += 1
            at = body_end + (size & 1)
            if size == 0 and tag == b"\x00\x00\x00\x00":
                break
        return chunks

    return form, walk(12, end, 0, form), end


def _chunk_to_dict(c: _Chunk) -> dict:
    node: dict = {"tag": c.tag, "offset": c.offset, "size": len(c.body)}
    if c.list_type:
        node["list_type"] = c.list_type
    if c.tag == "Utf8":
        node["text"] = c.body.decode("utf-8", "replace")
    if c.children:
        node["children"] = [_chunk_to_dict(k) for k in c.children]
    return node


def _iter_chunks(chunks: list[_Chunk]):
    for c in chunks:
        yield c
        yield from _iter_chunks(c.children)


def _wrapper_text(c: _Chunk) -> str | None:
    for k in c.children:
        if k.tag == "Utf8":
            return k.body.decode("utf-8", "replace")
    # Fallback: body might be raw text in very old files.
    if c.body and all(b >= 0x09 for b in c.body[:64]):
        return c.body.decode("utf-8", "replace").strip("\x00") or None
    return None


def _numeric_candidates(body: bytes, limit: int = 6) -> list:
    """Plausible BE float/double/int values in a chunk body.

    Candidate-level only: without the (undocumented) per-chunk schema we
    cannot know which numbers are parameter values vs. bookkeeping.
    """
    out: list = []
    # Prefer doubles; reinterpreting double bytes as floats only invents
    # junk values, so floats are tried only when no double looks sane.
    for fmt, step in ((">d", 8), (">f", 4)):
        for off in range(0, min(len(body) - step + 1, 64), step):
            (v,) = struct.unpack_from(fmt, body, off)
            if v == v and abs(v) != float("inf") and 1e-6 < abs(v) < 1e7:
                rv = round(v, 6)
                if rv not in out:
                    out.append(rv)
                    if len(out) >= limit:
                        return out
        if out:
            break
    return out


def _rifx_extract(form: str | None, chunks: list[_Chunk]) -> dict:
    """Best-effort effect/param/item extraction from a chunk tree."""
    all_chunks = list(_iter_chunks(chunks))
    effect_names: list[str] = []
    param_names: list[str] = []
    property_names: list[str] = []
    utf8_texts: list[tuple[str, str]] = []  # (path, text)
    for c in all_chunks:
        if c.tag == "fnam":
            t = _wrapper_text(c)
            if t:
                effect_names.append(t)
        elif c.tag == "pdnm":
            t = _wrapper_text(c)
            if t:
                param_names.append(t)
        elif c.tag == "tdsn":
            t = _wrapper_text(c)
            if t and t != "-_0_/-":
                property_names.append(t)
        elif c.tag == "Utf8":
            utf8_texts.append((c.path, c.body.decode("utf-8", "replace")))

    # matchName candidates: Utf8 texts and printable strings that look
    # like matchNames (known vendor prefix, or inside an effect-list
    # LIST such as Pefl). Labelled candidates, not confirmed identities.
    candidates: list[dict] = []
    seen_c: set[str] = set()

    def consider(text: str, source: str, confidence: str) -> None:
        text = text.strip()
        if not (2 <= len(text) <= 128) or text in seen_c:
            return
        if not all(ch.isprintable() for ch in text):
            return
        seen_c.add(text)
        candidates.append({"matchName": text, "source": source,
                           "confidence": confidence})

    for path, text in utf8_texts:
        # Utf8 inside tdsn/pdnm/fnam wrappers is a display/param name,
        # not a matchName, even when it starts with a vendor prefix
        # (e.g. the 'ADBE Effect Parade' property stream).
        if any("/%s/" % w in path for w in ("tdsn", "pdnm", "fnam", "vfdn")):
            continue
        if text in ("ADBE Effect Parade", "ADBE Layer Styles"):
            continue
        if text.startswith(_MATCHNAME_PREFIXES):
            consider(text, path, "prefix")
        elif "Pefl" in path or "pjef" in path:
            consider(text, path, "effect-list")
    for c in all_chunks:
        if c.list_type in ("Pefl",) or c.tag in ("pjef", "eflp"):
            for s in extract_strings(c.body, min_len=3, limit=200):
                if " " in s or "_" in s:
                    consider(s, c.path, "effect-list-string")

    # Effects: fnam instance names paired with a same-subtree candidate
    # when one exists; unpaired candidates become name-less effects.
    effects: list[dict] = []
    used: set[str] = set()
    for name in dict.fromkeys(effect_names):
        match = None
        for cand in candidates:
            if cand["matchName"] not in used and cand["matchName"] != name:
                # Heuristic pairing only within this extraction pass;
                # order-based pairing is NOT reliable across instances.
                match = cand["matchName"]
                break
        if match:
            used.add(match)
        effects.append({"name": name, "matchName": match, "category": None,
                        "source": "fnam",
                        "matchname_pairing": "heuristic-order" if match else None})
    for cand in candidates:
        if cand["matchName"] not in used and \
                cand["matchName"] not in {e["name"] for e in effects}:
            effects.append({"name": None, "matchName": cand["matchName"],
                            "category": None, "source": cand["source"]})

    # Params: pdnm names, with numeric candidates from sibling chunks
    # in the same parent list (parT and friends).
    params: list[dict] = []
    seen_p: set[str] = set()

    def collect_params(kids: list[_Chunk]) -> None:
        for i, c in enumerate(kids):
            if c.tag == "pdnm":
                t = _wrapper_text(c)
                if t and t not in seen_p:
                    seen_p.add(t)
                    values: list = []
                    for sib in kids[i + 1 : i + 4]:
                        if sib.tag in ("pard", "cdat", "tdbs", "parT") or \
                                not sib.children:
                            values.extend(_numeric_candidates(sib.body))
                    params.append({"name": t,
                                   "value_candidates": values[:6],
                                   "source": "pdnm"})
            collect_params(c.children)

    collect_params(chunks)
    for t in param_names:  # any pdnm the sibling walk somehow missed
        if t not in seen_p:
            seen_p.add(t)
            params.append({"name": t, "value_candidates": [], "source": "pdnm"})

    # Project structure candidates (.aep): items / comps / layers.
    items: list[dict] = []
    layers: list[dict] = []
    for c in all_chunks:
        if c.list_type in ("Item", "Fold", "Layr"):
            names = []
            has_cdta = False
            for k in _iter_chunks(c.children):
                if k.tag == "cdta":
                    has_cdta = True
                if k.tag == "Utf8" and "/fnam/" not in k.path \
                        and "/pdnm/" not in k.path and "/tdsn/" not in k.path:
                    t = k.body.decode("utf-8", "replace").strip()
                    if t and t != "-_0_/-":
                        names.append(t)
            entry = {"kind": c.list_type, "name_candidates": names[:4],
                     "path": c.path}
            if c.list_type == "Layr":
                layers.append(entry)
            else:
                entry["looks_like_comp"] = has_cdta
                items.append(entry)

    head = next((c for c in all_chunks if c.tag == "head"), None)
    version = None
    if head is not None and len(head.body) >= 4:
        version = {"major": _u16(head.body, 0, ">"),
                   "minor": _u16(head.body, 2, ">"),
                   "head_size": len(head.body)}
    return {
        "form": form,
        "version": version,
        "effects": effects,
        "matchname_candidates": candidates,
        "params": params,
        "property_names": list(dict.fromkeys(property_names))[:512],
        "items": items,
        "layers": layers,
        "chunk_count": len(all_chunks),
    }


def parse_rifx(data: bytes) -> dict:
    """Chunk tree + extraction for a RIFX container."""
    warnings: list[str] = []
    form, chunks, end = _walk_rifx(data, warnings)
    trailer = data[end:]
    xmp = trailer.lstrip().startswith(b"<?xpacket") or b"<x:xmpmeta" in trailer[:4096]
    result = _rifx_extract(form, chunks) if form else {
        "form": None, "effects": [], "params": [], "items": [], "layers": []}
    result.update({
        "warnings": warnings,
        "tree": [_chunk_to_dict(c) for c in chunks],
        "declared_end": end,
        "trailer_bytes": len(trailer),
        "has_xmp_trailer": bool(xmp),
    })
    if form == "Egg!":
        result["kind"] = "aep-project"
    elif form == "FaFX":
        result["kind"] = "ffx-preset"
    elif form:
        result["kind"] = "rifx-unknown-form"
        warnings.append("unknown RIFX form type %r (expected Egg! or FaFX)" % form)
    return result


def read_ffx(data: bytes) -> dict:
    result = parse_rifx(data)
    if result.get("form") not in (None, "FaFX"):
        result["warnings"].append(
            "expected .ffx form 'FaFX', found %r" % result.get("form"))
    return result


def read_aep(data: bytes) -> dict:
    result = parse_rifx(data)
    if result.get("form") not in (None, "Egg!"):
        result["warnings"].append(
            "expected .aep form 'Egg!', found %r" % result.get("form"))
    return result


# --------------------------------------------------------------------------
# .zxp (CEP extension package = ZIP with CSXS/manifest.xml)
# --------------------------------------------------------------------------

def _xml_local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_csxs_manifest(xml_bytes: bytes) -> dict:
    out: dict = {"extensions": [], "hosts": []}
    root = ET.fromstring(xml_bytes)
    out["bundle_id"] = root.get("ExtensionBundleId")
    out["bundle_name"] = root.get("ExtensionBundleName")
    out["bundle_version"] = root.get("ExtensionBundleVersion")
    for el in root.iter():
        tag = _xml_local(el.tag)
        if tag == "Extension" and el.get("Id"):
            out["extensions"].append({"id": el.get("Id"),
                                      "version": el.get("Version")})
        elif tag == "Host" and el.get("Name"):
            out["hosts"].append({"name": el.get("Name"),
                                 "version": el.get("Version")})
        elif tag == "RequiredRuntime":
            out.setdefault("runtimes", []).append(
                {"name": el.get("Name"), "version": el.get("Version")})
        elif tag in ("MainPath", "ScriptPath", "CEFCommandLine"):
            if el.text and el.text.strip():
                out.setdefault(tag.lower() + "s", []).append(el.text.strip())
        elif tag == "Menu" and el.text and el.text.strip():
            out.setdefault("menus", []).append(el.text.strip())
        elif tag == "AutoVisible" and el.text:
            out["auto_visible"] = el.text.strip().lower() == "true"
        elif tag == "Type" and el.text and el.text.strip():
            out.setdefault("ui_types", []).append(el.text.strip())
    return out


def read_zxp(data: bytes) -> dict:
    """Parse a .zxp package from bytes (ZIP + CSXS manifest)."""
    warnings: list[str] = []
    out: dict = {"warnings": warnings, "entries": [], "manifest": None,
                 "native_entries": [], "script_entries": []}
    try:
        zf = zipfile.ZipFile(BytesIO(data))
    except zipfile.BadZipFile:
        warnings.append("not a ZIP archive (a .zxp is a signed ZIP package)")
        return out
    names = zf.namelist()
    out["entries"] = [{"name": i.filename, "size": i.file_size,
                       "compressed_size": i.compress_size}
                      for i in zf.infolist()[:2000]]
    if len(names) > 2000:
        warnings.append("entry list truncated to 2000 of %d" % len(names))
    out["signed"] = any(n.upper().startswith("META-INF/") for n in names)
    for n in names:
        low = n.lower()
        if low.endswith((".aex", ".plugin", ".dll", ".dylib", ".so")):
            out["native_entries"].append(n)
        elif low.endswith((".jsx", ".jsxbin", ".js", ".html", ".htm")):
            out["script_entries"].append(n)
    manifest_name = next((n for n in names
                          if n.lower().endswith("csxs/manifest.xml")), None)
    if manifest_name is None:
        warnings.append("no CSXS/manifest.xml in package; not a CEP "
                        "extension package (or a nonstandard layout)")
    else:
        try:
            out["manifest"] = _parse_csxs_manifest(zf.read(manifest_name))
            out["manifest_path"] = manifest_name
        except ET.ParseError as exc:
            warnings.append("CSXS/manifest.xml is not well-formed XML: %s" % exc)
    return out


# --------------------------------------------------------------------------
# .jsxbin / .jsx (ExtendScript)
# --------------------------------------------------------------------------

_JSXBIN_RE = re.compile(rb"@JSXBIN@ES@([0-9]+\.[0-9]+)@")


def read_jsxbin(data: bytes) -> dict:
    """Header + strings only.

    JSXBIN is Adobe's obfuscated/encrypted ExtendScript bytecode. This
    reader deliberately does NOT decrypt or decompile it; the strings
    below are whatever happens to be stored in the clear.
    """
    warnings = ["JSXBIN bytecode is obfuscated/encrypted; it is not "
                "decrypted or decompiled here - header and clear-text "
                "strings only"]
    m = _JSXBIN_RE.search(data[:256])
    return {
        "warnings": warnings,
        "is_jsxbin": bool(m),
        "jsxbin_version": m.group(1).decode() if m else None,
        "header_offset": m.start() if m else None,
        "strings": extract_strings(data, min_len=4, limit=500),
    }


def _detect_text_encoding(data: bytes) -> tuple[str, str, list[str]]:
    """Returns (encoding_label, decoded_text, warnings)."""
    warnings: list[str] = []
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig", data.decode("utf-8-sig", "replace"), warnings
    if data.startswith(b"\xff\xfe"):
        return "utf-16-le", data.decode("utf-16-le", "replace"), warnings
    if data.startswith(b"\xfe\xff"):
        return "utf-16-be", data.decode("utf-16-be", "replace"), warnings
    # BOM-less UTF-16 heuristic: NULs on every other byte.
    sample = data[:512]
    if len(sample) >= 16:
        even_nuls = sum(1 for i in range(0, len(sample), 2) if sample[i] == 0)
        odd_nuls = sum(1 for i in range(1, len(sample), 2) if sample[i] == 0)
        half = len(sample) // 2
        if odd_nuls > half * 0.8 and even_nuls < half * 0.1:
            warnings.append("no BOM; guessed UTF-16LE from NUL pattern")
            return "utf-16-le (guessed)", data.decode("utf-16-le", "replace"), warnings
        if even_nuls > half * 0.8 and odd_nuls < half * 0.1:
            warnings.append("no BOM; guessed UTF-16BE from NUL pattern")
            return "utf-16-be (guessed)", data.decode("utf-16-be", "replace"), warnings
    try:
        return "utf-8", data.decode("utf-8"), warnings
    except UnicodeDecodeError:
        pass
    # Legacy single/double-byte encodings seen in old .jsx files. This is
    # a guess: cp949 (Korean Windows) vs cp1252 cannot always be told
    # apart from bytes alone, so both decodings' plausibility is scored
    # by replacement/control characters.
    best = None
    for enc in ("cp949", "cp1252"):
        text = data.decode(enc, "replace")
        bad = text.count("\ufffd") + sum(1 for ch in text if ord(ch) < 0x09)
        if best is None or bad < best[0]:
            best = (bad, enc, text)
    warnings.append("not valid UTF-8; guessed legacy encoding %s "
                    "(byte-level guess, may be wrong)" % best[1])
    return best[1] + " (guessed)", best[2], warnings


def read_jsx(data: bytes) -> dict:
    encoding, text, warnings = _detect_text_encoding(data)
    targets = re.findall(r"#target\s+\"?([A-Za-z0-9_.\-]+)", text)
    includes = re.findall(r"#include\s+\"([^\"]+)\"", text)
    functions = re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", text)
    return {
        "warnings": warnings,
        "encoding": encoding,
        "lines": text.count("\n") + 1 if text else 0,
        "targets": targets,
        "includes": includes[:64],
        "functions": functions[:256],
        "uses_app_project": "app.project" in text,
        "preview": text[:500],
    }


# --------------------------------------------------------------------------
# read_any: uniform report
# --------------------------------------------------------------------------

def _effects_from_pipls(pipls: list[dict]) -> list[dict]:
    effects = []
    for p in pipls:
        effects.append({"name": p.get("name"), "matchName": p.get("matchName"),
                        "category": p.get("category"), "kind": p.get("kind"),
                        "source": p.get("source", "pipl")})
    return effects


def _read_bundle(path: Path) -> dict:
    """A .plugin (or similar) bundle directory."""
    warnings: list[str] = []
    details: dict = {"bundle_files": [], "executables": [], "pipls": []}
    files = [p for p in sorted(path.rglob("*")) if p.is_file()]
    details["bundle_files"] = [str(p.relative_to(path)) for p in files[:2000]]
    if len(files) > 2000:
        warnings.append("bundle file list truncated to 2000 of %d" % len(files))
    plist_path = path / "Contents" / "Info.plist"
    if plist_path.is_file():
        try:
            with plist_path.open("rb") as fh:
                info = plistlib.load(fh)
            details["info_plist"] = {
                k: info.get(k) for k in
                ("CFBundleName", "CFBundleIdentifier", "CFBundleExecutable",
                 "CFBundlePackageType", "CFBundleShortVersionString",
                 "CFBundleVersion", "LSMinimumSystemVersion")
                if k in info}
        except Exception as exc:  # plistlib raises several types
            warnings.append("Info.plist could not be parsed: %s" % exc)
    for p in files:
        rel = str(p.relative_to(path))
        try:
            with p.open("rb") as fh:
                head = fh.read(4)
        except OSError as exc:
            warnings.append("cannot read %s: %s" % (rel, exc))
            continue
        if head in _MACHO_MAGICS or head in _FAT_MAGICS:
            parsed = parse_macho(p.read_bytes())
            parsed["path"] = rel
            details["executables"].append(parsed)
            details["pipls"].extend(parsed.get("pipls", []))
        elif p.suffix.lower() == ".rsrc":
            fork = parse_resource_fork(p.read_bytes())
            fork["path"] = rel
            details.setdefault("resource_forks", []).append(fork)
            details["pipls"].extend(fork.get("pipls", []))
            if not fork.get("pipls"):
                # Some bundles store a raw PiPL blob instead of a fork.
                for got in find_pipls(p.read_bytes()):
                    got["source"] = "rsrc-scan %s" % rel
                    details["pipls"].append(got)
    if not details["executables"]:
        warnings.append("no Mach-O executable found inside bundle")
    if not details["pipls"]:
        warnings.append("no PiPL found in bundle (.rsrc resource fork or "
                        "embedded); effect may register at runtime only")
    return {
        "format": "macho-bundle",
        "effects": _effects_from_pipls(details["pipls"]),
        "params": [],
        "executable_native": bool(details["executables"]),
        "executable_reason": (
            "contains Mach-O native code for macOS; running it needs "
            "macOS plus the After Effects host plug-in ABI - it cannot "
            "execute in this editor or on iOS as-is"
            if details["executables"] else
            "bundle contains no Mach-O executable that we could find"),
        "warnings": warnings,
        "details": details,
    }


def read_any(path) -> dict:
    """Read any AE-related file/bundle and return a uniform report.

    Dispatch is by content (magic bytes) first, extension second.
    Raises FileNotFoundError for a missing path.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    if p.is_dir():
        report = _read_bundle(p)
        report.update({"path": str(p), "size": None})
        return report

    data = p.read_bytes()
    ext = p.suffix.lower()
    base: dict = {"path": str(p), "size": len(data), "effects": [],
                  "params": [], "warnings": [], "details": {}}

    if data[:2] == b"MZ":
        details = parse_pe(data)
        machine = details.get("coff", {}).get("machine", "unknown CPU")
        base.update({
            "format": "pe-aex" if ext == ".aex" else "pe",
            "effects": _effects_from_pipls(details.get("pipls", [])),
            "executable_native": True,
            "executable_reason": (
                "Windows PE native code (%s); running it needs Windows "
                "plus the After Effects host plug-in ABI - it cannot "
                "execute in this editor or on iOS as-is" % machine),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        return base

    if data[:4] in _MACHO_MAGICS or data[:4] in _FAT_MAGICS:
        details = parse_macho(data)
        cpus = sorted({s.get("cpu", "?") for s in details.get("slices", [])})
        base.update({
            "format": "macho-plugin" if ext == ".plugin" else "macho",
            "effects": _effects_from_pipls(details.get("pipls", [])),
            "executable_native": True,
            "executable_reason": (
                "Mach-O native code (%s) for macOS; running it needs "
                "macOS plus the After Effects host plug-in ABI - it "
                "cannot execute in this editor or on iOS as-is"
                % ", ".join(cpus)),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        if not details.get("pipls"):
            base["warnings"].append(
                "no PiPL embedded in the Mach-O itself; in a bundle it "
                "usually lives in Contents/Resources/*.rsrc")
        return base

    if data[:4] in (b"RIFX", b"RIFF"):
        details = parse_rifx(data)
        form = details.get("form")
        fmt = {"FaFX": "ffx", "Egg!": "aep"}.get(form, "rifx")
        if ext in (".ffx", ".aep") and fmt != ext[1:]:
            details["warnings"].append(
                "extension %s but RIFX form is %r; trusting the form"
                % (ext, form))
        base.update({
            "format": fmt,
            "effects": details.get("effects", []),
            "params": details.get("params", []),
            "executable_native": False,
            "executable_reason": (
                "RIFX data container (preset/project), not machine code; "
                "it describes effects/parameters for a host to apply"),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        return base

    if data[:2] == b"PK" or ext == ".zxp":
        details = read_zxp(data)
        native = details.get("native_entries", [])
        base.update({
            "format": "zxp" if details.get("manifest") else "zip",
            "executable_native": bool(native),
            "executable_reason": (
                "CEP package containing native binaries (%s); those need "
                "their OS plus the AE host ABI" % ", ".join(native[:4])
                if native else
                "CEP extension package (HTML/JS panel); it runs in "
                "Adobe's CEP runtime inside a host app, not as native "
                "code and not standalone here"),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        return base

    if _JSXBIN_RE.search(data[:256]) or ext == ".jsxbin":
        details = read_jsxbin(data)
        base.update({
            "format": "jsxbin",
            "executable_native": False,
            "executable_reason": (
                "ExtendScript bytecode for Adobe's script engine; not "
                "native machine code, and not decrypted/decompiled here"),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        return base

    if ext in (".jsx", ".js") or ext == ".aepx":
        details = read_jsx(data)
        base.update({
            "format": "aepx" if ext == ".aepx" else "jsx",
            "executable_native": False,
            "executable_reason": (
                "script/XML text for a host application; not native "
                "machine code"),
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        if ext == ".aepx":
            base["warnings"].append(
                ".aepx is the XML project form; only encoding/text "
                "metadata is reported here, no project semantics parsed")
        return base

    if ext == ".rsrc":
        details = parse_resource_fork(data)
        base.update({
            "format": "mac-resource-fork",
            "effects": _effects_from_pipls(details.get("pipls", [])),
            "executable_native": False,
            "executable_reason": "Mac resource fork data, not machine code",
            "warnings": details.pop("warnings", []),
            "details": details,
        })
        return base

    # Last resort: a bare PiPL blob, else unknown with strings.
    pipl = parse_pipl(data)
    if pipl is not None:
        base.update({
            "format": "pipl",
            "effects": _effects_from_pipls([pipl]),
            "executable_native": False,
            "executable_reason": "PiPL metadata resource, not machine code",
            "details": {"pipls": [pipl]},
        })
        return base
    base.update({
        "format": "unknown",
        "executable_native": False,
        "executable_reason": "unrecognised format; no native code identified",
        "warnings": ["unrecognised file format (magic %s, extension %s)"
                     % (data[:4].hex(), ext or "none")],
        "details": {"strings_sample": extract_strings(data, limit=100)},
    })
    return base
