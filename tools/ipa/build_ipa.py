#!/usr/bin/env python3
"""Assemble the merged AUREA IPA.

  * raises the effect registry from 4,096 to 16,384 slots (built-ins plus the
    bundled plugins no longer fit in 4,096),
  * adds BuiltInPlugins/ with every plugin, repaired where AUREA's own checks
    would refuse it (repair.py), with its shaders compiled and its group in
    AUREA's effect browser (groups.py), in packs the first start unpacks,
  * loads Frameworks/AureaBundle.dylib, which hands those folders to AUREA
    before it reads its plugins, so there is nothing to install (see loader/),
  * lets heavier plugins pass AUREA's test frame (3 s instead of 1 s),
  * adds BundledPlugins/ with convert.js, which turns ISF, GLSL,
    Pixel Bender, DCTL and .cube files into plugins on the phone,
  * adds the tools page: the True Motion+ app as a part that loads on demand
    (truemotion.py) and yt-dlp with a Python for iOS (python_runtime.py).

Purchase, account and licence code is not touched. The result has to be signed
by the sideloading tool, like any modified IPA.

usage: build_ipa.py --ipa AUREA.ipa --dylib AureaBundle.dylib --out merged.ipa
                    --zips DIR --ports DIR [DIR ...] [--exclude exclude.txt] --cache DIR
                    --truemotion TRUEMOTION.ipa --python-support DIR --wheels DIR --python python3.14

--cache holds ID/.cache/*.spv as AUREA itself writes them when it loads a plugin
for the first time. --prepare DIR only writes the plugins as they go into the app;
let AUREA load those and pass that folder as --cache.

A device without the memory for everything loads from the top of the index: panels
and core effects, the packs in PACKS, the plugins of --zips, then the rest.
"""
import argparse
import hashlib
import io
import json
import plistlib
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import groups
import python_runtime
import repair
import truemotion

APP = "Payload/Aurea.app/"
BASE = 0x100000000
DYLIB = "@executable_path/Frameworks/AureaBundle.dylib"
# AUREA 1.2.5 (2251): address, instruction there now, replacement.
PATCHES = [
    (0x101667E70, 0x52900000, 0x52A00040, "operator new(0x8000) -> 0x20000 bytes for the slot table"),
    (0x101667E7C, 0x52900001, 0x52A00041, "bzero size"),
    (0x101667EBC, 0xF140211F, 0xF140811F, "slot initialisation loop bound"),
    (0x101668060, 0x7140071F, 0x7140131F, "register: table full check (reused slot)"),
    (0x101668080, 0x7140071F, 0x7140131F, "register: table full check (new slot)"),
    (0x101668320, 0x7140051F, 0x7140111F, "can register: table full check"),
    (0x101899BAC, 0x52A88F48, 0x52A8A768, "test frame limit when installing: 1000 -> 2992 ms"),
    (0x101899BE8, 0xD2C80009, 0xD2CC0009, "the limit in its message"),
    (0x101899BEC, 0xF2E811E9, 0xF2E814E9, "the limit in its message"),
    (0x10189C2D0, 0x52A88F48, 0x52A8A768, "test frame limit for drafts and passes"),
    (0x10189C2EC, 0xD2C80009, 0xD2CC0009, "the limit in its message"),
    (0x10189C2F0, 0xF2E811E9, 0xF2E814E9, "the limit in its message"),
]
CONVERTER = ("core", "isf", "glsl", "pixelbender", "lut", "dctl", "main")  # joined into BundledPlugins/convert.js


def patch_binary(data):
    b = bytearray(data)
    for va, old, new, why in PATCHES:
        o = va - BASE
        have = struct.unpack_from("<I", b, o)[0]
        if have != old:
            sys.exit(f"{va:#x}: found {have:#010x}, expected {old:#010x} ({why}); not AUREA 1.2.5 (2251)")
        struct.pack_into("<I", b, o, new)
    magic, _, _, _, ncmds, size, _, _ = struct.unpack_from("<8I", b)
    if magic != 0xFEEDFACF:
        sys.exit("not a thin arm64 Mach-O")
    name = DYLIB.encode() + b"\0"
    name += b"\0" * (-len(name) % 8)
    cmd = struct.pack("<6I", 0xC, 24 + len(name), 24, 2, 0x10000, 0x10000) + name
    end, first = 32 + size, None
    p = 32
    for _ in range(ncmds):
        c, n = struct.unpack_from("<2I", b, p)
        if c == 0x19:
            nsects = struct.unpack_from("<I", b, p + 64)[0]
            for s in range(nsects):
                off = struct.unpack_from("<I", b, p + 72 + 80 * s + 48)[0]
                if off:
                    first = min(first or off, off)
        elif c == 0xC and DYLIB.encode() in b[p:p + n]:
            sys.exit("already patched")
        p += n
    if p != end or end + len(cmd) > first or any(b[end:end + len(cmd)]):
        sys.exit("no room for a load command")
    b[end:end + len(cmd)] = cmd
    struct.pack_into("<2I", b, 16, ncmds + 1, size + len(cmd))
    return bytes(b)


def patch_plist(data):
    p = plistlib.loads(data)
    p["CADisableMinimumFrameDurationOnPhone"] = True  # Compose, the interface of True Motion+, refuses to start without it
    p.setdefault("NSAppleMusicUsageDescription", "음악 보관함에서 프로젝트에 넣을 곡을 고릅니다.")
    p.setdefault("NSLocalNetworkUsageDescription", "같은 네트워크의 다른 기기와 함께 편집합니다.")
    return plistlib.dumps(p, fmt=plistlib.FMT_BINARY if data[:6] == b"bplist" else plistlib.FMT_XML)


def plugin_id(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        n = min((x for x in z.namelist() if x.split("/")[-1] == "plugin.json"), key=len)
        return json.loads(z.read(n).decode("utf-8-sig"))["id"]


PACKS = ("panel", "core", "toji-motion", "ultra-motion", "studio-fx", "compositor-fx", "classic-fx", "nova-151", "afterz", "legacy")


def rank(folder):
    pack = folder.split("--")[0]
    return PACKS.index(pack) if pack in PACKS else len(PACKS) + 1


def collect(zips, ports, exclude):
    out, order = {}, {}
    for zp in sorted(Path(zips).glob("*.zip")):
        with zipfile.ZipFile(zp) as z:
            for n in sorted(z.namelist()):
                if n.endswith(".aureaplugin") and "__MACOSX" not in n:
                    d = z.read(n)
                    pid = plugin_id(d)
                    if pid in out:
                        sys.exit(f"duplicate id {pid} in {zp.name}")
                    out[pid] = d
                    order[pid] = (len(PACKS), len(order))
    vendor = len(out)
    packer = Path(__file__).resolve().parent.parent / "pack_plugin.py"
    with tempfile.TemporaryDirectory() as t:
        def pack(f):
            o = Path(t) / f"{f.name}.aureaplugin"
            subprocess.run([sys.executable, str(packer), str(f), "-o", str(o)], check=True, stdout=subprocess.DEVNULL)
            return f, o.read_bytes()

        folders = [f for p in ports for f in sorted(Path(p).iterdir()) if f.is_dir() and f.name not in exclude]
        with ThreadPoolExecutor(8) as ex:
            packed = list(ex.map(pack, folders))
        for f, d in packed:
            pid = plugin_id(d)
            if pid in out:
                sys.exit(f"duplicate id {pid}")
            out[pid] = d
            order[pid] = (rank(f.name), len(order))
    if len(out) > 15000:
        sys.exit("more plugins than the effect registry holds")
    return {k: out[k] for k in sorted(out, key=order.get)}, vendor


def unpack(data):
    """The files of a package below its plugin.json."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = min((x for x in z.namelist() if x.split("/")[-1] == "plugin.json"), key=len)[:-len("plugin.json")]
        return {n[len(root):]: z.read(n) for n in z.namelist() if n.startswith(root) and not n.endswith("/")}


def deflated(data):
    """The smallest raw deflate stream at hand (libdeflate from the "deflate" package, or zlib)."""
    try:
        import deflate
        return bytes(deflate.deflate_compress(data, 12))
    except ImportError:
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        return c.compress(data) + c.flush()


def smaller(png):
    """The same pixels in a smaller PNG where the pyoxipng package is there."""
    try:
        import oxipng
        return min(png, oxipng.optimize_from_memory(png, level=2), key=len)
    except ImportError:
        return png


class Ready:
    """Stands in for zipfile's compressor and gives the stream made before."""
    def __init__(self, stream):
        self.stream = stream

    def compress(self, data):
        return b""

    def flush(self):
        return self.stream


def write(path, entries):
    """entries: [(ZipInfo, bytes)]; compressed on all cores."""
    small = [d for i, d in entries if i.compress_type == zipfile.ZIP_DEFLATED]
    with ProcessPoolExecutor() as ex:
        streams = ex.map(deflated, small, chunksize=32)
        original = zipfile._get_compressor
        zipfile._get_compressor = lambda kind, level=None: Ready(next(streams)) if kind == zipfile.ZIP_DEFLATED else original(kind, level)
        try:
            with zipfile.ZipFile(path, "w") as z:
                for i, d in entries:
                    z.writestr(i, d)
        finally:
            zipfile._get_compressor = original


def shorter(glsl):
    """GLSL without comments, indentation and empty lines; it compiles to the same SPIR-V."""
    s = re.sub(rb"/\*.*?\*/", b" ", re.sub(rb"//[^\n]*", b"", glsl), flags=re.S)
    return re.sub(rb"[ \t\r]*\n\s*", b"\n", s).strip() + b"\n"


def prepared(data):
    """manifest, {path: bytes}, notice and whether the manifest was repaired, of a package"""
    files = unpack(data)
    m = json.loads(files["plugin.json"].decode("utf-8-sig"))
    changed = bool(repair.repair(m))
    files["plugin.json"] = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()
    notice = [files.pop(n).decode("utf-8", "replace").strip() for n in list(files) if re.fullmatch(r"(NOTICE|LICEN[CS]E|CREDITS)(\.txt|\.md)?", n)]
    if not notice:  # the sources of others stay as they are
        files.update({n: shorter(d) for n, d in files.items() if n.endswith((".frag", ".comp"))})
    return m, files, notice, changed


PACK = 40_000_000  # bytes of plugin files in one pack


def packed(files):
    """files: [(path, bytes)] as the zstd stream loader/Unpack.c reads"""
    import zstandard
    files = sorted(files, key=lambda f: (f[0].rsplit(".", 1)[-1], f[0]))  # alike next to alike
    data = b"".join(b"%s\t%d\n%s" % (n.encode(), len(d), d) for n, d in files)
    how = zstandard.ZstdCompressionParameters.from_level(19, window_log=27, enable_ldm=True, write_content_size=True)
    return zstandard.ZstdCompressor(compression_params=how).compress(data)


def built_in(plugins, cache, tools, add):
    """Writes the packs with every plugin as a folder AUREA loads as it is, repaired where AUREA would refuse it, with its compiled shaders."""
    index, notices, changed, stamp = [], [], 0, hashlib.sha256()
    # Pictures do not get smaller in a pack. Each is stored once; Builtin.m links it into the folders that use it.
    ready = {pid: prepared(d) for pid, d in plugins.items()}
    once = {hashlib.md5(d).hexdigest(): n for n, (d, _) in tools.items() if n.startswith("assets/effects/") and n.endswith(".png")}
    shared, packs, size = [], [[]], 0
    for pid, (m, files, notice, repaired) in ready.items():
        changed += repaired
        notices += [f"== {pid}\n{n}\n" for n in notice]
        kb = len(files["plugin.json"]) * 5.5
        shaders = {f".cache/{f.name}": f.read_bytes() for f in sorted((Path(cache) / pid / ".cache").glob("*.spv"))}
        if len(shaders) != len(m.get("passes", [])) and "compute" not in m:  # AUREA keeps none for a simulation
            sys.exit(f"{pid}: no compiled shaders in {cache}")
        files.update(shaders)
        kb += sum(map(len, shaders.values()))
        if size > PACK:
            packs.append([])
            size = 0
        for n, d in files.items():
            if n.endswith(".png"):
                w, h = struct.unpack(">2I", d[16:24])
                kb += w * h * 4
            if ".." in n.split("/") or n.startswith("/"):
                sys.exit(f"{pid}: bad path {n}")
            stamp.update(f"{pid}/{n}\0{len(d)}\0".encode() + d)
            if n.endswith(".png"):
                key = hashlib.md5(d).hexdigest()
                if key not in once:
                    once[key] = f"SharedPictures/{key}.png"
                    add(once[key], smaller(d), stored=True)
                shared.append(f"{pid}\t{n}\t{once[key]}\n")
            else:
                packs[-1].append((f"{pid}/{n}", d))
                size += len(d)
        index.append(f"{pid}\t{m['version']}\t{groups.group(m)}\t{int(kb / 1000)}\t{len(packs) - 1}\n")
    if len(packs) > 64:
        sys.exit("more packs than Builtin.m takes")
    with ProcessPoolExecutor() as ex:
        for i, d in enumerate(ex.map(packed, packs)):
            add(f"BuiltInPlugins/packs/{i}.zst", d, stored=True)
    add("BuiltInPlugins/index.tsv", stamp.hexdigest()[:16] + "\n" + "".join(index))
    add("BuiltInPlugins/shared.tsv", "".join(shared))
    add("BuiltInPlugins/NOTICES.txt", "\n".join(notices))
    return changed


def main():
    ap = argparse.ArgumentParser()
    for a in ("--ipa", "--dylib", "--out", "--zips"):
        ap.add_argument(a, required=True)
    ap.add_argument("--ports", nargs="+", required=True)
    ap.add_argument("--exclude")
    ap.add_argument("--prepare")
    for x in ("--cache", "--truemotion", "--python-support", "--wheels", "--python"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    exclude = {x.split("#")[0].strip() for x in open(a.exclude)} - {""} if a.exclude else set()
    plugins, vendor = collect(a.zips, a.ports, exclude)
    if a.prepare:
        for pid, d in plugins.items():
            for n, b in prepared(d)[1].items():
                f = Path(a.prepare) / pid / n
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b)
        return
    here = Path(__file__).resolve().parent
    tools, modules = python_runtime.parts(a.python_support, a.wheels, a.python)
    motion = truemotion.parts(a.truemotion, small=True)
    if tools.keys() & motion.keys():
        sys.exit("file name clash between the tools")
    tools.update(motion)
    tools["PythonApp/downloader.html"] = ((here / "loader/ui/downloader.html").read_bytes(), 0o100644)
    entries = []
    with zipfile.ZipFile(a.ipa) as src:
        for i in src.infolist():
            if not i.filename.startswith(APP) or i.filename.startswith(APP + "_CodeSignature/"):
                continue
            d = src.read(i)
            if i.filename == APP + "Aurea":
                d = patch_binary(d)
            if i.filename == APP + "Info.plist":
                d = patch_plist(d)
            if i.filename[len(APP):] in tools:
                sys.exit(f"{i.filename} is already in AUREA")
            z = zipfile.ZipInfo(i.filename, i.date_time)
            z.external_attr = i.external_attr
            z.compress_type = i.compress_type
            z.create_system = i.create_system
            entries.append((z, d))

        def add(name, data, mode=0o100644, stored=False):
            z = zipfile.ZipInfo(APP + name, (2024, 1, 1, 0, 0, 0))
            z.external_attr = mode << 16
            z.create_system = 3
            z.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
            entries.append((z, data.encode() if isinstance(data, str) else data))

        add("Frameworks/AureaBundle.dylib", Path(a.dylib).read_bytes(), 0o100755)
        for name, (d, mode) in tools.items():
            add(name, d, mode, stored=name.endswith((".png", ".webp", ".jpg", ".mp4", ".mp3", ".ogg")))
        changed = built_in(plugins, a.cache, tools, add)
        add("BundledPlugins/convert.js", "".join((here / f"loader/convert/{n}.js").read_text("utf-8") for n in CONVERTER))
        for f in sorted((here / "licences").iterdir()):
            add(f"BundledPlugins/licences/{f.name}", f.read_bytes())
    write(a.out, entries)
    h = hashlib.sha256(Path(a.out).read_bytes()).hexdigest()
    print(f"{vendor} vendor + {len(plugins) - vendor} ported plugins ({changed} repaired), {len(tools)} files for the tools page ({modules} Python modules); {Path(a.out).stat().st_size / 1e6:.0f} MB; sha256 {h}")


if __name__ == "__main__":
    main()
