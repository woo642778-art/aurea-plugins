"""Tests for aecompat.readers.

All sample binaries are synthesised here (minimal PE, Mach-O, PiPL,
RIFX, resource fork, ZXP) - no Adobe files are needed or used.
Run:  python3 -m unittest discover -s tests -v   (from aecompat/)
"""

import io
import json
import plistlib
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import readers  # noqa: E402


# ---------------------------------------------------------------------------
# sample builders
# ---------------------------------------------------------------------------

def pascal(s: str) -> bytes:
    raw = s.encode()
    return bytes([len(raw)]) + raw


def make_pipl(endian: str = ">", pad_inside: bool = True) -> bytes:
    def pair(a, b):
        return struct.pack(endian + "HH", a, b)

    def u32(v):
        return struct.pack(endian + "I", v)

    props = [
        (b"kind", b"AEEffect"),
        (b"name", pascal("Test Glow")),
        (b"catg", pascal("Test Category")),
        (b"8664", b"EffectMain\x00"),
        (b"mi64", b"EffectMain\x00"),
        (b"ePVR", pair(2, 0)),
        (b"eSVR", pair(13, 28)),
        (b"eVER", u32(1081345)),
        (b"eINF", u32(0)),
        (b"eGLO", u32(0x02000000)),
        (b"eGL2", u32(0x08000000)),
        (b"eMNA", pascal("ADBE Test Glow")),
        (b"aeFL", u32(0)),
        (b"eURL", pascal("https://example.com/glow")),
    ]
    out = bytearray(struct.pack(endian + "II", 0, len(props)))
    for key, raw in props:
        vendor, k = b"ADBE", key
        if endian == "<":  # Windows PiPLs store fourccs as LE integers
            vendor, k = vendor[::-1], k[::-1]
        padded = raw + b"\x00" * ((4 - len(raw) % 4) % 4)
        if pad_inside:  # propertyLength includes the padding
            out += vendor + k + struct.pack(endian + "II", 0, len(padded)) + padded
        else:           # exact length, padding outside it
            out += vendor + k + struct.pack(endian + "II", 0, len(raw)) + raw
            out += b"\x00" * ((4 - len(raw) % 4) % 4)
    return bytes(out)


def _version_node(key, value, vtype, children=()):
    kb = key.encode("utf-16-le") + b"\x00\x00"
    body = bytearray()
    body += struct.pack("<HHH", 0, len(value) // 2 if vtype else len(value), vtype)
    body += kb
    body += b"\x00" * ((4 - len(body) % 4) % 4)
    body += value
    for child in children:
        body += b"\x00" * ((4 - len(body) % 4) % 4)
        body += child
    struct.pack_into("<H", body, 0, len(body))
    return bytes(body)


def make_version_info() -> bytes:
    def string(k, v):
        return _version_node(k, v.encode("utf-16-le") + b"\x00\x00", 1)

    table = _version_node("040904b0", b"", 1, [
        string("CompanyName", "Test Vendor"),
        string("FileDescription", "Test Glow plug-in"),
        string("ProductVersion", "1.2.3.4"),
    ])
    sfi = _version_node("StringFileInfo", b"", 1, [table])
    fixed = struct.pack("<13I", 0xFEEF04BD, 0x00010000,
                        (1 << 16) | 2, (3 << 16) | 4,
                        (1 << 16) | 2, (3 << 16) | 4,
                        0, 0, 0, 0, 0, 0, 0)
    return _version_node("VS_VERSION_INFO", fixed, 0, [sfi])


def make_pe() -> bytes:
    """Minimal PE32+ DLL: imports, exports, PiPL + version resources."""
    rdata = bytearray(0x1000)
    cursor = [0]
    RVA = 0x2000

    def alloc(blob: bytes, align: int = 4) -> int:
        cursor[0] = (cursor[0] + align - 1) & ~(align - 1)
        off = cursor[0]
        rdata[off : off + len(blob)] = blob
        cursor[0] += len(blob)
        return RVA + off

    def patch_rva(rva: int, fmt: str, *vals):
        struct.pack_into(fmt, rdata, rva - RVA, *vals)

    # strings / names
    dll_name = alloc(b"KERNEL32.dll\x00", 2)
    hint_name = alloc(struct.pack("<H", 7) + b"CreateFileA\x00", 2)
    exp_dll_name = alloc(b"TestGlow.aex\x00", 2)
    exp_name = alloc(b"EffectMain\x00", 2)
    pipl_blob = make_pipl("<")          # Windows PiPL: little-endian
    pipl_rva = alloc(pipl_blob)
    ver_blob = make_version_info()
    ver_rva = alloc(ver_blob)

    # import thunks: CreateFileA + ordinal 42 + terminator
    thunks = alloc(struct.pack("<QQQ", hint_name, (1 << 63) | 42, 0), 8)
    imp_desc = alloc(struct.pack("<IIIII", thunks, 0, 0, dll_name, thunks)
                     + b"\x00" * 20, 4)
    # exports: one named function
    funcs = alloc(struct.pack("<I", 0x1000), 4)          # RVA in .text
    names = alloc(struct.pack("<I", exp_name), 4)
    ords = alloc(struct.pack("<H", 0), 2)
    exp_dir = alloc(struct.pack("<IIHHIIIIIII", 0, 0, 0, 0, exp_dll_name,
                                1, 1, 1, funcs, names, ords), 4)

    # resource tree: root{ "PiPL" -> {16000 -> {0x409 -> data}},
    #                      16     -> {1     -> {0x409 -> data}} }
    res_base = cursor[0]
    # layout (offsets from res_base):
    #  0 root dir(16) + 2 entries(16) = 32
    # 32 pipl subdir(16)+entry(8)=24   56 pipl lang dir(16)+entry(8)=24
    # 80 ver subdir 24                 104 ver lang dir 24
    # 128 pipl data entry(16)          144 ver data entry(16)
    # 160 "PiPL" name string (2 + 8)
    res = bytearray(176)

    def rdir(off, n_named, n_id):
        struct.pack_into("<IIHHHH", res, off, 0, 0, 0, 0, n_named, n_id)

    def rentry(off, name_raw, target, is_dir):
        struct.pack_into("<II", res, off, name_raw,
                         target | (0x80000000 if is_dir else 0))

    rdir(0, 1, 1)
    rentry(16, 0x80000000 | 160, 32, True)    # named "PiPL"
    rentry(24, 16, 80, True)                  # RT_VERSION
    struct.pack_into("<H", res, 160, 4)
    res[162:170] = "PiPL".encode("utf-16-le")
    rdir(32, 0, 1); rentry(48, 16000, 56, True)
    rdir(56, 0, 1); rentry(72, 0x409, 128, False)
    struct.pack_into("<IIII", res, 128, pipl_rva, len(pipl_blob), 0, 0)
    rdir(80, 0, 1); rentry(96, 1, 104, True)
    rdir(104, 0, 1); rentry(120, 0x409, 144, False)
    struct.pack_into("<IIII", res, 144, ver_rva, len(ver_blob), 0, 0)
    res_rva = alloc(bytes(res))

    # headers
    data = bytearray(0x400 + 0x1000)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    pe = 0x80
    data[pe : pe + 4] = b"PE\x00\x00"
    coff = pe + 4
    struct.pack_into("<HHIIIHH", data, coff, 0x8664, 2, 0x65000000, 0, 0,
                     240, 0x2022)
    opt = coff + 20
    struct.pack_into("<H", data, opt, 0x20B)                 # PE32+
    struct.pack_into("<I", data, opt + 16, 0x1000)          # entry RVA
    struct.pack_into("<Q", data, opt + 24, 0x180000000)     # image base
    struct.pack_into("<I", data, opt + 32, 0x1000)
    struct.pack_into("<I", data, opt + 36, 0x200)
    struct.pack_into("<I", data, opt + 56, 0x3000)
    struct.pack_into("<H", data, opt + 68, 3)
    struct.pack_into("<I", data, opt + 108, 16)             # num dirs
    dirs = opt + 112
    for idx, (rva, size) in {0: (exp_dir, 40), 1: (imp_desc, 40),
                             2: (res_rva, len(res))}.items():
        struct.pack_into("<II", data, dirs + 8 * idx, rva, size)
    sec = opt + 240
    for i, (name, va, raw_off, raw_size) in enumerate(
            [(b".text", 0x1000, 0x200, 0x200), (b".rdata", RVA, 0x400, 0x1000)]):
        p = sec + 40 * i
        data[p : p + len(name)] = name
        struct.pack_into("<IIII", data, p + 8, raw_size, va, raw_size, raw_off)
        struct.pack_into("<I", data, p + 36, 0x60000020)
    data[0x200] = 0xC3                                       # ret
    data[0x400 : 0x400 + len(rdata)] = rdata
    return bytes(data)


def make_macho(cpu: int = 0x01000007) -> bytes:
    """Minimal 64-bit little-endian Mach-O bundle with a symbol table."""
    e = "<"
    cmds = bytearray()

    def segment(name, sect_name, vmaddr, fileoff, filesize, prot):
        seg = bytearray(72 + 80)
        struct.pack_into(e + "II", seg, 0, 0x19, len(seg))
        seg[8 : 8 + len(name)] = name
        struct.pack_into(e + "QQQQIIII", seg, 24, vmaddr, 0x1000,
                         fileoff, filesize, prot, prot, 1, 0)
        sect = 72
        seg[sect : sect + len(sect_name)] = sect_name
        seg[sect + 16 : sect + 16 + len(name)] = name
        struct.pack_into(e + "QQIIIII", seg, sect + 32, vmaddr, filesize,
                         fileoff, 2, 0, 0, 0x80000400)
        return bytes(seg)

    strtab = b"\x00_EffectMain\x00_malloc\x00"
    cmds += segment(b"__TEXT", b"__text", 0x100000000, 0, 0x100, 5)
    cmds += segment(b"__DATA", b"__data", 0x100004000, 0x400, 0x40, 3)
    symtab_cmd_at = len(cmds)
    cmds += b"\x00" * 24                                     # LC_SYMTAB patch
    dylib_name = b"/usr/lib/libSystem.B.dylib\x00"
    dylib = bytearray(24 + ((len(dylib_name) + 7) & ~7))
    struct.pack_into(e + "IIIIII", dylib, 0, 0xC, len(dylib), 24, 2, 0, 0)
    dylib[24 : 24 + len(dylib_name)] = dylib_name
    cmds += dylib
    uuid = bytearray(24)
    struct.pack_into(e + "II", uuid, 0, 0x1B, 24)
    uuid[8:24] = bytes(range(16))
    cmds += uuid

    header_size = 32
    symoff = header_size + len(cmds)
    stroff = symoff + 2 * 16
    struct.pack_into(e + "IIIIII", cmds, symtab_cmd_at,
                     0x2, 24, symoff, 2, stroff, len(strtab))
    header = struct.pack(e + "IIIIIIII", 0xFEEDFACF, cpu, 3, 8,
                         5, len(cmds), 0x200085, 0)
    syms = struct.pack(e + "IBBH Q".replace(" ", ""), 1, 0x0F, 1, 0,
                       0x100000F00)
    syms += struct.pack(e + "IBBHQ", 13, 0x01, 0, 0, 0)
    blob = header + bytes(cmds) + syms + strtab
    return blob + b"\x00" * (0x440 - len(blob))


def make_fat() -> bytes:
    a, b = make_macho(0x01000007), make_macho(0x0100000C)
    off_a = 8 + 2 * 20
    off_b = (off_a + len(a) + 7) & ~7
    out = bytearray(off_b + len(b))
    struct.pack_into(">II", out, 0, 0xCAFEBABE, 2)
    struct.pack_into(">IIIII", out, 8, 0x01000007, 3, off_a, len(a), 3)
    struct.pack_into(">IIIII", out, 28, 0x0100000C, 0, off_b, len(b), 3)
    out[off_a : off_a + len(a)] = a
    out[off_b : off_b + len(b)] = b
    return bytes(out)


def make_resource_fork(pipl: bytes) -> bytes:
    data_area = struct.pack(">I", len(pipl)) + pipl
    # map: 28-byte header, type list, ref list, (empty) name list
    type_list = struct.pack(">H", 0) + b"PiPL" + struct.pack(">HH", 0, 10)
    ref_list = struct.pack(">HhB", 16000, -1, 0) + (0).to_bytes(3, "big") \
        + struct.pack(">I", 0)
    map_body = b"\x00" * 16 + struct.pack(">IHHHH", 0, 0, 0, 28,
                                          28 + len(type_list) + len(ref_list))
    map_area = map_body + type_list + ref_list
    header = struct.pack(">IIII", 16, 16 + len(data_area),
                         len(data_area), len(map_area))
    return header + data_area + map_area


def chunk(tag: bytes, body: bytes) -> bytes:
    return tag + struct.pack(">I", len(body)) + body + (b"\x00" if len(body) % 2 else b"")


def list_chunk(list_type: bytes, children: bytes) -> bytes:
    return chunk(b"LIST", list_type + children)


def utf8(text: str) -> bytes:
    return chunk(b"Utf8", text.encode())


def wrapper(tag: bytes, text: str) -> bytes:
    return chunk(tag, utf8(text))


def make_rifx(form: bytes, children: bytes, trailer: bytes = b"") -> bytes:
    body = form + children
    return b"RIFX" + struct.pack(">I", len(body)) + body + trailer


def make_ffx() -> bytes:
    children = b"".join([
        chunk(b"head", struct.pack(">HHIII", 95, 0, 1, 0x01020000, 0)),
        wrapper(b"tdsn", "ADBE Effect Parade"),
        wrapper(b"fnam", "Glow"),
        utf8("ADBE Glow 2"),
        list_chunk(b"parT", wrapper(b"pdnm", "Glow Radius")
                   + chunk(b"pard", struct.pack(">dd", 42.5, 1.0))),
        utf8("odd!x"),  # odd-length body exercises the pad byte
    ])
    return make_rifx(b"FaFX", children)


def make_aep() -> bytes:
    children = b"".join([
        chunk(b"head", struct.pack(">HHIIII", 95, 1, 0x80000000, 0, 0, 0)),
        list_chunk(b"Pefl", utf8("ADBE Glow 2") + utf8("ADBE Gaussian Blur 2")),
        list_chunk(b"Item", utf8("Main Comp") + chunk(b"cdta", b"\x00" * 32)),
        list_chunk(b"Item", utf8("logo.png") + chunk(b"idta", b"\x00" * 16)),
        list_chunk(b"Layr", utf8("Layer 1")),
        wrapper(b"fnam", "Glow"),
        list_chunk(b"parT", wrapper(b"pdnm", "Glow Radius")
                   + chunk(b"pard", struct.pack(">d", 12.25))),
    ])
    xmp = b'<?xpacket begin="\xef\xbb\xbf"?><x:xmpmeta></x:xmpmeta>'
    return make_rifx(b"Egg!", children, trailer=xmp)


MANIFEST = b"""<?xml version="1.0" encoding="UTF-8"?>
<ExtensionManifest Version="7.0" ExtensionBundleId="com.test.panel"
    ExtensionBundleVersion="1.0.0" ExtensionBundleName="Test Panel">
  <ExtensionList><Extension Id="com.test.panel.main" Version="1.0.0"/></ExtensionList>
  <ExecutionEnvironment><HostList>
    <Host Name="AEFT" Version="[17.0,99.9]"/>
    <Host Name="PPRO" Version="[14.0,99.9]"/>
  </HostList><LocaleList><Locale Code="All"/></LocaleList>
  <RequiredRuntimeList><RequiredRuntime Name="CSXS" Version="11.0"/></RequiredRuntimeList>
  </ExecutionEnvironment>
  <DispatchInfoList><Extension Id="com.test.panel.main"><DispatchInfo>
    <Resources><MainPath>./index.html</MainPath>
    <ScriptPath>./jsx/host.jsx</ScriptPath></Resources>
    <Lifecycle><AutoVisible>true</AutoVisible></Lifecycle>
    <UI><Type>Panel</Type><Menu>Test Panel</Menu></UI>
  </DispatchInfo></Extension></DispatchInfoList>
</ExtensionManifest>"""


def make_zxp() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("CSXS/manifest.xml", MANIFEST)
        zf.writestr("index.html", "<html></html>")
        zf.writestr("jsx/host.jsx", "function go() {}")
        zf.writestr("META-INF/signatures.xml", "<signatures/>")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PiPL
# ---------------------------------------------------------------------------

class TestPiPL(unittest.TestCase):
    def test_big_endian(self):
        p = readers.parse_pipl(make_pipl(">"))
        self.assertIsNotNone(p)
        self.assertEqual(p["byte_order"], "big")
        self.assertEqual(p["name"], "Test Glow")
        self.assertEqual(p["category"], "Test Category")
        self.assertEqual(p["matchName"], "ADBE Test Glow")
        self.assertEqual(p["kind"], "AEEffect")
        self.assertEqual(p["AE_PiPL_Version"], [2, 0])
        self.assertEqual(p["AE_Effect_Spec_Version"], [13, 28])
        self.assertEqual(p["AE_Effect_Global_OutFlags"], 0x02000000)
        self.assertEqual(p["AE_Effect_Global_OutFlags_2"], 0x08000000)
        self.assertEqual(p["entry_points"]["CodeWin64X86"], "EffectMain")
        self.assertEqual(p["entry_points"]["CodeMacIntel64"], "EffectMain")

    def test_little_endian_windows(self):
        p = readers.parse_pipl(make_pipl("<"))
        self.assertIsNotNone(p)
        self.assertEqual(p["byte_order"], "little")
        self.assertEqual(p["matchName"], "ADBE Test Glow")
        self.assertEqual(p["AE_Effect_Spec_Version"], [13, 28])

    def test_exact_length_external_padding(self):
        p = readers.parse_pipl(make_pipl(">", pad_inside=False))
        self.assertIsNotNone(p)
        self.assertEqual(p["matchName"], "ADBE Test Glow")

    def test_prefixed_and_embedded(self):
        blob = b"\x01\x00" + make_pipl(">")
        self.assertEqual(readers.parse_pipl(blob)["name"], "Test Glow")
        embedded = b"\x90" * 64 + make_pipl(">") + b"\x00" * 32
        found = readers.find_pipls(embedded)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["matchName"], "ADBE Test Glow")

    def test_garbage_rejected(self):
        self.assertIsNone(readers.parse_pipl(b""))
        self.assertIsNone(readers.parse_pipl(b"ADBE" * 16))
        self.assertIsNone(readers.parse_pipl(make_pipl(">")[:20]))


# ---------------------------------------------------------------------------
# PE
# ---------------------------------------------------------------------------

class TestPE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pe = readers.parse_pe(make_pe())

    def test_headers_and_sections(self):
        self.assertEqual(self.pe["coff"]["machine"], "x86_64")
        self.assertTrue(self.pe["coff"]["is_dll"])
        self.assertEqual(self.pe["optional_header"]["format"], "PE32+")
        self.assertEqual([s["name"] for s in self.pe["sections"]],
                         [".text", ".rdata"])

    def test_imports(self):
        self.assertEqual(len(self.pe["imports"]), 1)
        imp = self.pe["imports"][0]
        self.assertEqual(imp["dll"], "KERNEL32.dll")
        self.assertEqual(imp["functions"][0]["name"], "CreateFileA")
        self.assertEqual(imp["functions"][1]["ordinal"], 42)

    def test_exports(self):
        self.assertEqual(self.pe["export_dll_name"], "TestGlow.aex")
        self.assertEqual(self.pe["exports"][0]["name"], "EffectMain")
        self.assertEqual(self.pe["exports"][0]["ordinal"], 1)

    def test_resources_pipl_and_version(self):
        types = [r["type_name"] for r in self.pe["resources"]]
        self.assertIn("PiPL", types)
        self.assertIn("RT_VERSION", types)
        self.assertEqual(len(self.pe["pipls"]), 1)
        self.assertEqual(self.pe["pipls"][0]["matchName"], "ADBE Test Glow")
        self.assertIn("pe-resource", self.pe["pipls"][0]["source"])
        ver = self.pe["version_info"]
        self.assertEqual(ver["file_version"], "1.2.3.4")
        self.assertEqual(ver["strings"]["CompanyName"], "Test Vendor")
        self.assertEqual(ver["strings"]["FileDescription"], "Test Glow plug-in")

    def test_truncated(self):
        got = readers.parse_pe(b"MZ" + b"\x00" * 10)
        self.assertTrue(got["warnings"])
        got = readers.parse_pe(make_pe()[:0x100])
        self.assertTrue(got["warnings"] or got["sections"] == [])


# ---------------------------------------------------------------------------
# Mach-O + resource fork + bundle
# ---------------------------------------------------------------------------

class TestMachO(unittest.TestCase):
    def test_thin(self):
        m = readers.parse_macho(make_macho())
        self.assertFalse(m["fat"])
        sl = m["slices"][0]
        self.assertEqual(sl["cpu"], "x86_64")
        self.assertEqual(sl["filetype"], "bundle")
        self.assertEqual([s["name"] for s in sl["segments"]],
                         ["__TEXT", "__DATA"])
        self.assertEqual(sl["segments"][0]["sections"][0]["name"], "__text")
        syms = {s["name"]: s for s in sl["symbols"]}
        self.assertFalse(syms["_EffectMain"]["undefined"])
        self.assertTrue(syms["_EffectMain"]["external"])
        self.assertTrue(syms["_malloc"]["undefined"])
        self.assertEqual(sl["dylibs"][0]["name"], "/usr/lib/libSystem.B.dylib")
        cmds = [c["cmd"] for c in sl["load_commands"]]
        self.assertIn("LC_UUID", cmds)
        self.assertIn("LC_SYMTAB", cmds)

    def test_fat(self):
        m = readers.parse_macho(make_fat())
        self.assertTrue(m["fat"])
        self.assertEqual([s["cpu"] for s in m["slices"]], ["x86_64", "arm64"])

    def test_resource_fork(self):
        fork = readers.parse_resource_fork(make_resource_fork(make_pipl(">")))
        self.assertEqual(fork["resources"][0]["type"], "PiPL")
        self.assertEqual(fork["resources"][0]["id"], 16000)
        self.assertEqual(fork["pipls"][0]["matchName"], "ADBE Test Glow")

    def test_bundle_via_read_any(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "TestGlow.plugin"
            (bundle / "Contents" / "MacOS").mkdir(parents=True)
            (bundle / "Contents" / "Resources").mkdir(parents=True)
            (bundle / "Contents" / "MacOS" / "TestGlow").write_bytes(make_fat())
            (bundle / "Contents" / "Resources" / "TestGlow.rsrc").write_bytes(
                make_resource_fork(make_pipl(">")))
            with (bundle / "Contents" / "Info.plist").open("wb") as fh:
                plistlib.dump({"CFBundleName": "TestGlow",
                               "CFBundleExecutable": "TestGlow",
                               "CFBundlePackageType": "BNDL"}, fh)
            report = readers.read_any(bundle)
        self.assertEqual(report["format"], "macho-bundle")
        self.assertTrue(report["executable_native"])
        self.assertEqual(report["effects"][0]["matchName"], "ADBE Test Glow")
        self.assertEqual(report["effects"][0]["name"], "Test Glow")
        self.assertEqual(report["details"]["info_plist"]["CFBundleName"],
                         "TestGlow")
        json.dumps(report)  # must stay JSON-serialisable


# ---------------------------------------------------------------------------
# RIFX
# ---------------------------------------------------------------------------

class TestRifx(unittest.TestCase):
    def test_ffx(self):
        r = readers.read_ffx(make_ffx())
        self.assertEqual(r["form"], "FaFX")
        self.assertEqual(r["kind"], "ffx-preset")
        self.assertEqual(r["version"]["major"], 95)
        names = [e["name"] for e in r["effects"]]
        self.assertIn("Glow", names)
        match = [e["matchName"] for e in r["effects"]]
        self.assertIn("ADBE Glow 2", match)
        params = {p["name"]: p for p in r["params"]}
        self.assertIn("Glow Radius", params)
        self.assertIn(42.5, params["Glow Radius"]["value_candidates"])
        self.assertIn("ADBE Effect Parade", r["property_names"])
        tags = [n["tag"] for n in r["tree"]]
        self.assertIn("head", tags)

    def test_aep(self):
        r = readers.read_aep(make_aep())
        self.assertEqual(r["form"], "Egg!")
        self.assertTrue(r["has_xmp_trailer"])
        match = [e["matchName"] for e in r["effects"]]
        self.assertIn("ADBE Glow 2", match)
        self.assertIn("ADBE Gaussian Blur 2", match)
        items = {tuple(i["name_candidates"]): i for i in r["items"]}
        comp = next(i for i in r["items"]
                    if "Main Comp" in i["name_candidates"])
        self.assertTrue(comp["looks_like_comp"])
        self.assertTrue(any("Layer 1" in l["name_candidates"]
                            for l in r["layers"]))

    def test_truncated_chunk_warns_not_raises(self):
        blob = make_ffx()[:-6]
        r = readers.read_ffx(blob)
        self.assertEqual(r["form"], "FaFX")  # partial walk still returns


# ---------------------------------------------------------------------------
# ZXP / JSXBIN / JSX / read_any dispatch
# ---------------------------------------------------------------------------

class TestScriptsAndPackages(unittest.TestCase):
    def test_zxp(self):
        z = readers.read_zxp(make_zxp())
        self.assertTrue(z["signed"])
        man = z["manifest"]
        self.assertEqual(man["bundle_id"], "com.test.panel")
        self.assertEqual(man["extensions"][0]["id"], "com.test.panel.main")
        self.assertEqual({h["name"] for h in man["hosts"]}, {"AEFT", "PPRO"})
        self.assertIn("./index.html", man["mainpaths"])
        self.assertIn("jsx/host.jsx", z["script_entries"])

    def test_jsxbin_header_and_strings_only(self):
        blob = b"@JSXBIN@ES@2.0@\x00\x01binary\x00app.project\x00"
        r = readers.read_jsxbin(blob)
        self.assertTrue(r["is_jsxbin"])
        self.assertEqual(r["jsxbin_version"], "2.0")
        self.assertIn("app.project", r["strings"])
        self.assertTrue(any("not" in w and "decrypt" in w
                            for w in r["warnings"]))

    def test_jsx_encodings(self):
        utf16 = "﻿// hi\nfunction go() { return app.project; }".encode("utf-16-le")
        r = readers.read_jsx(b"\xff\xfe" + utf16)
        self.assertEqual(r["encoding"], "utf-16-le")
        self.assertIn("go", r["functions"])
        self.assertTrue(r["uses_app_project"])

        r = readers.read_jsx('#target aftereffects\n#include "lib.jsx"\n'.encode())
        self.assertEqual(r["encoding"], "utf-8")
        self.assertEqual(r["targets"], ["aftereffects"])
        self.assertEqual(r["includes"], ["lib.jsx"])

        korean = "// 효과 적용\nvar x = 1;\n".encode("cp949")
        r = readers.read_jsx(korean)
        self.assertIn("cp949", r["encoding"])


class TestReadAny(unittest.TestCase):
    def _report(self, name: str, blob: bytes) -> dict:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / name
            p.write_bytes(blob)
            report = readers.read_any(p)
        json.dumps(report)
        return report

    def test_dispatch(self):
        r = self._report("TestGlow.aex", make_pe())
        self.assertEqual(r["format"], "pe-aex")
        self.assertTrue(r["executable_native"])
        self.assertEqual(r["effects"][0]["matchName"], "ADBE Test Glow")
        self.assertEqual(r["effects"][0]["category"], "Test Category")

        r = self._report("TestGlow.plugin", make_macho())
        self.assertEqual(r["format"], "macho-plugin")
        self.assertTrue(r["executable_native"])

        r = self._report("preset.ffx", make_ffx())
        self.assertEqual(r["format"], "ffx")
        self.assertFalse(r["executable_native"])
        self.assertTrue(r["params"])

        r = self._report("project.aep", make_aep())
        self.assertEqual(r["format"], "aep")
        self.assertFalse(r["executable_native"])

        r = self._report("panel.zxp", make_zxp())
        self.assertEqual(r["format"], "zxp")
        self.assertFalse(r["executable_native"])

        r = self._report("script.jsxbin", b"@JSXBIN@ES@2.0@xyz")
        self.assertEqual(r["format"], "jsxbin")
        self.assertFalse(r["executable_native"])

        r = self._report("script.jsx", b"function go() {}")
        self.assertEqual(r["format"], "jsx")

        r = self._report("mystery.bin", b"\x01\x02\x03\x04hello world\x00")
        self.assertEqual(r["format"], "unknown")
        self.assertTrue(r["warnings"])

    def test_missing_path_raises(self):
        with self.assertRaises(FileNotFoundError):
            readers.read_any("/nonexistent/definitely-not-here.aex")


if __name__ == "__main__":
    unittest.main()
