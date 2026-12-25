#!/usr/bin/env python3
"""Assemble the merged AUREA IPA.

  * raises the effect registry from 4,096 to 16,384 slots (built-ins plus the
    bundled plugins no longer fit in 4,096),
  * loads Frameworks/AureaBundle.dylib, which installs the bundled plugins
    through AUREA's own installer (see loader/),
  * lets heavier plugins pass AUREA's test frame (3 s instead of 1 s),
  * adds BundledPlugins/ with an index and convert.js, which turns ISF, GLSL,
    Pixel Bender, DCTL and .cube files into plugins on the phone.

Purchase, account and licence code is not touched. The result has to be signed
by the sideloading tool, like any modified IPA.

usage: build_ipa.py --ipa AUREA.ipa --dylib AureaBundle.dylib --out merged.ipa
                    --zips DIR --ports DIR [DIR ...] [--exclude exclude.txt]

Installation follows the index: panels and core effects, the packs in PACKS, the
plugins of --zips, then the rest.
"""
import argparse
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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


def main():
    ap = argparse.ArgumentParser()
    for a in ("--ipa", "--dylib", "--out", "--zips"):
        ap.add_argument(a, required=True)
    ap.add_argument("--ports", nargs="+", required=True)
    ap.add_argument("--exclude")
    a = ap.parse_args()
    exclude = {x.split("#")[0].strip() for x in open(a.exclude)} - {""} if a.exclude else set()
    plugins, vendor = collect(a.zips, a.ports, exclude)
    here = Path(__file__).resolve().parent
    with zipfile.ZipFile(a.ipa) as src, zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
        for i in src.infolist():
            if not i.filename.startswith(APP) or i.filename.startswith(APP + "_CodeSignature/"):
                continue
            d = src.read(i)
            if i.filename == APP + "Aurea":
                d = patch_binary(d)
            z = zipfile.ZipInfo(i.filename, i.date_time)
            z.external_attr = i.external_attr
            z.compress_type = i.compress_type
            z.create_system = i.create_system
            dst.writestr(z, d)

        def add(name, data, mode=0o100644, stored=False):
            z = zipfile.ZipInfo(APP + name, (2024, 1, 1, 0, 0, 0))
            z.external_attr = mode << 16
            z.create_system = 3
            z.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
            dst.writestr(z, data)

        add("Frameworks/AureaBundle.dylib", Path(a.dylib).read_bytes(), 0o100755)
        index = []
        for pid, d in plugins.items():
            index.append([pid, f"{pid}.aureaplugin"])
            add(f"BundledPlugins/{pid}.aureaplugin", d, stored=True)
        add("BundledPlugins/index.json", json.dumps(index, ensure_ascii=False))
        add("BundledPlugins/convert.js", "".join((here / f"loader/convert/{n}.js").read_text("utf-8") for n in CONVERTER))
        for f in sorted((here / "licences").iterdir()):
            add(f"BundledPlugins/licences/{f.name}", f.read_bytes())
    h = hashlib.sha256(Path(a.out).read_bytes()).hexdigest()
    print(f"{vendor} vendor + {len(plugins) - vendor} ported plugins; {Path(a.out).stat().st_size / 1e6:.0f} MB; sha256 {h}")


if __name__ == "__main__":
    main()
