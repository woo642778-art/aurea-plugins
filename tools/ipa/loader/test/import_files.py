"""Writes the files the import test picks into the folder given."""
import io, json, struct, sys, zipfile, zlib
from pathlib import Path
out = Path(sys.argv[1])
def zipped(files, store=False, prefix=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED if store else zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items(): z.writestr(prefix + n, d)
    return b.getvalue()
def native(i): return {"plugin.json": json.dumps({"id": i, "name": i}), "shaders/a.frag": "// " + i}
def png():
    raw = b"".join(b"\0" + b"\x80\x40\x20" * 4 for _ in range(4))
    c = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) + c(b"IDAT", zlib.compress(raw)) + c(b"IEND", b"")
ISF = '/*{"ISFVSN":"2","INPUTS":[{"NAME":"inputImage","TYPE":"image"},{"NAME":"amount","TYPE":"float","DEFAULT":0.5}]%s}*/\nvoid main() { gl_FragColor = %s; }\n'
isf = ISF % ("", "IMG_THIS_PIXEL(inputImage) * amount")
isfpic = ISF % (',"IMPORTED":{"pic":{"PATH":"pic.png"}}', "IMG_NORM_PIXEL(pic, isf_FragNormCoord) * amount")
glt = "// Author: test\nuniform float power; // = 2.0\nvec4 transition(vec2 uv) { return mix(getFromColor(uv), getToColor(uv), pow(progress, power)); }\n"
toy = "void mainImage(out vec4 c, in vec2 p) { vec2 uv = p / iResolution.xy; c = texture(iChannel0, uv) * (0.5 + 0.5 * sin(iTime)); }\n"
pbk = "<languageVersion : 1.0;>\nkernel Dim < namespace : \"t\"; vendor : \"t\"; version : 1; >\n{ parameter float k < minValue: 0.0; maxValue: 1.0; defaultValue: 0.5; >;\n input image4 src; output pixel4 dst;\n void evaluatePixel() { dst = sampleNearest(src, outCoord()) * k; } }\n"
dctl = "DEFINE_LUT(L, t.cube)\nDEFINE_UI_PARAMS(g, Gain, DCTLUI_SLIDER_FLOAT, 1.0, 0.0, 2.0, 0.01)\n__DEVICE__ float3 transform(int w, int h, int x, int y, float r, float gg, float b) { return APPLY_LUT(r, gg, b, L) * g; }\n"
cube = "LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n" for b in (0, 1) for g in (0, 1) for r in (0, 1))
W = lambda n, d: (out / n).write_bytes(d if isinstance(d, bytes) else d.encode())
W("one.aureaplugin", zipped(native("n.one")))
bad = {"id": "n.repair", "name": "x", "params": [{"id": "a", "type": "bool"}, {"id": "b", "type": "bool", "visible_if": {"param": "a", "equals": True}},
       {"id": "c", "type": "float", "min": 0.1, "max": 2, "visible_if": {"param": "b", "equals": True}}], "presets": [{"id": "p", "set": {"c": 0.1}}]}
W("repair.aureaplugin", zipped({"plugin.json": json.dumps(bad), "a.frag": "//"}, prefix="top/"))
W("folder.zip", zipped(native("n.folder"), prefix="folder/"))
W("dot.zip", zipped(native("n.dot"), prefix="./"))
W("Effect.fs.aureaplugin", isf)          # AUREA adds the ending when it does not know the type
W("wipe.glsl", glt); W("toy.frag", toy); W("dim.pbk", pbk); W("grade.cube", cube)
W("needs image.fs", isfpic)
W("한글 효과.fs", b"\xef\xbb\xbf" + isf.encode())
pack = {f"{i}/{i}.aureaplugin": zipped(native(f"n.{i}"), store=True) for i in "abc"}
pack |= {"unpacked/" + n: d for n, d in native("n.unpacked").items()}
pack |= {"sh/Effect.fs": isf, "sh2/Effect.fs": isf, "img/p.fs": isfpic, "img/pic.png": png(), "dctl/look.dctl": dctl, "dctl/t.cube": cube,
         "more/inner.zip": zipped({"deep/x.aureaplugin": zipped(native("n.deep")), "deep/t.glsl": glt}), "note.txt": "hello", "__MACOSX/a/._a.aureaplugin": b"x" * 40,
         "Sapphire.aex": b"MZ" + b"\0" * 60, "other.fs": isfpic}
W("pack.zip", zipped(pack))
W("desktop only.zip", zipped({"x/Fancy.aex": b"MZ" + b"\0" * 60, "x/readme.pdf": b"%PDF"}))
W("Optical Flares.aex", b"MZ" + b"\0" * 60)
W("broken.zip", zipped(pack)[:-300]); W("rar.zip", b"Rar!\x1a\x07\0" + b"0" * 40)
b = bytearray(zipped({"s.fs": isf, "t.fs": isf}, store=True)); k = b.index(b"void main"); b[k] ^= 1; W("bad crc.zip", bytes(b))
W("hello.txt", "just a text"); W("empty.fs", b"")
W("slip.zip", zipped({"../../evil.fs": isf, "ok.fs": isf, "ok2.fs": isf}))
