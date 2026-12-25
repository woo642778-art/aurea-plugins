#!/usr/bin/env python3
"""Turn every shader effect of True Motion and Maki Motion into AUREA plugins.

Unlike port_sksl.py (openly licensed sources only, no duplicates) this converts
all of them, for a personal build: the converted sources are not meant to be
published. It adds what port_sksl.py leaves out:
  * the "stages" dialect of True Motion (up to 32 passes, group scripts, stages
    that call another effect, vector and rotation controls, repeats),
  * the engine inputs beat, duration, palette, thresholds, glyphs, extent,
    bright, wide/wider, velocity.

usage: port_all.py --tm APP --maki online.json bundled.json --out DIR --report report.json
"""
import argparse
import base64
import io
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_effects as N  # noqa: E402
import port_sksl as P  # noqa: E402
from port_sksl import Skip, clean, glsl_type, hexcolor, num, rename, slug  # noqa: E402

MAX_PASSES = 32
GROUPS = {"tm": "True Motion", "native": "True Motion", "afterz": "True Motion", "legacy": "True Motion", "toji-motion": "Toji Motion",
          "ultra-motion": "Ultra Motion", "studio-fx": "AE Studio", "compositor-fx": "AE Compositor",
          "classic-fx": "AE Classic", "nova-151": "Nova 151", "maki-classics": "Maki Classics", "maki": "Maki Motion"}

# The group scripts of the dialect, as (condition, group) in the order the script pushes them.
VEL = "(abs(amzVelocity.x) > 0.0001 || abs(amzVelocity.y) > 0.0001)"
SCRIPTS = [
    (r"groups\.push\(3\).*usePos|usePos.*groups\.push\(3\)", [
        ("{usePos} > 0.5 && " + VEL, 2), ("{useScale} > 0.5 && abs(amzScaleVelocity) > 0.0001", 1),
        ("{useAngle} > 0.5 && abs(amzAngularVelocity) > 0.0001", 0),
        ("{useHybrid} > 0.5 && (abs(amzAngularVelocity) > 0.0001 || abs(amzScaleVelocity) > 0.0001 || " + VEL + ")", 3)]),
    (r"usePos", [("{usePos} > 0.5 && " + VEL, 2), ("{useScale} > 0.5 && abs(amzScaleVelocity) > 0.0001", 1),
                 ("{useAngle} > 0.5 && abs(amzAngularVelocity) > 0.0001", 0)]),
    (r"p\.lowThreshold > 0\.0001", [("{lowThreshold} > 0.0001", 0)]),
    (r"p\.strength > 0\.0001", [("{strength} > 0.0001", 0)]),
    (r"p\.alphaa > 0\.0001", [("{alphaa} > 0.0001", 0)]),
    (r"p\.alphax > 0\.0001", [("{alphax} > 0.0001", 0)]),
    (r"p\.lineWidth > 0\.001", [("{lineWidth} > 0.001", 1), ("{lineWidth} <= 0.001", 0)]),
    (r"eyedropper", [(None, 0)]),
    (r"p\.thick < 0\.0001", [
        ("{thick} < 0.0001", 3),
        ("{thick} >= 0.0001 && BOX && {shadingType} == 1.0", 2),
        ("{thick} >= 0.0001 && BOX && {shadingType} != 1.0", 1),
        ("{thick} >= 0.0001 && !BOX", 0)]),
]
BOX = "(" + " && ".join("({%sMode} == 0.0 || {%sMode} == 1.0)" % (x, x) for x in ("left", "bottom", "front", "right", "top", "back")) + ")"

# These show nothing at all without the layer below them; until one is chosen they read the layer itself.
SELF_BACKDROP = set(Path(__file__).with_name("self_backdrop.txt").read_text().split())
ENGINE_PARAMS = {
    "amzVelocity": [("p_velX", "Motion Speed X", 40, -10000, 10000), ("p_velY", "Motion Speed Y", 0, -10000, 10000)],
    "amzAngularVelocity": [("p_velAngle", "Rotation Speed", 0, -3600, 3600)],
    "amzScaleVelocity": [("p_velScale", "Scale Speed", 0, -20, 20)],
}
EULER = """vec4 sk_euler(vec3 d) { vec3 a = d * 0.5, c = cos(a), s = sin(a);
    return vec4(s.x*c.y*c.z - c.x*s.y*s.z, c.x*s.y*c.z + s.x*c.y*s.z, c.x*c.y*s.z - s.x*s.y*c.z, c.x*c.y*c.z + s.x*s.y*s.z); }
"""


def label_of(q, name):
    return re.sub(r"\s+", " ", str(q.get("label") or name)).strip()[:48] or name


def ascii_name(s):
    return re.sub(r"\s+", " ", s).strip()


def euler(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1
    x, y, z, w = x / n, y / n, z / n, w / n
    s = max(-1, min(1, 2 * (w * y - z * x)))
    return [round(math.degrees(a), 3) + 0.0 for a in (
        math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)), math.asin(s),
        math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))]


class Params:
    """Builds the AUREA parameter list and the GLSL value of every source control."""

    def __init__(self, src, used):
        self.out, self.value, self.kind, self.ids, self.whens = [], {}, {}, set(), []
        for q in src:
            self.add(q, q["id"] in used and not q.get("hidden"))
        self.label_sections(src)

    def pid(self, base):
        base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
        base = re.sub(r"_+", "_", re.sub(r"\W", "", base))[:24].strip("_") or "v"
        name, k = f"p_{base}", 2
        while name in self.ids:
            name, k = f"p_{base[:21]}{k}", k + 1
        self.ids.add(name)
        return name

    def put(self, q, i, **kw):
        kw = {"id": i, **kw, "_s": q.get("section") or "", "_q": q["id"]}
        self.out.append(kw)

    def number(self, q, base, label, dv, lo, hi, t="float"):
        i, dv = self.pid(base), clean(dv)
        lo, hi = min(clean(lo), dv), max(clean(hi), dv)
        if hi <= lo:
            hi = lo + 1
        self.put(q, i, type=t, label=label[:48], default=dv, min=lo, max=hi)
        return i

    def add(self, q, live):
        n, t, dv = q["id"], q["type"], q["default"]
        lab = label_of(q, n)
        self.kind[n] = t
        if t == "text":
            return
        if not live:
            self.value[n] = constant(q)
            return
        lo, hi = q.get("min"), q.get("max")
        if t in ("float", "angle", "int"):
            if t == "angle":
                lo, hi = (-360 if lo is None else lo), (360 if hi is None else hi)
                self.value[n] = f"degrees({self.number(q, n, lab, dv, lo, hi, 'angle')})"
            else:
                lo, hi = (0 if lo is None else lo), (max(1, dv) if hi is None else hi)
                self.value[n] = self.number(q, n, lab, dv, lo, hi)
        elif t == "switch":
            i = self.pid(n)
            self.put(q, i, type="bool", label=lab, default=bool(dv))
            self.value[n] = i
        elif t == "choice":
            i = self.pid(n)
            opts = [str(o.get("label", o.get("name", "?")) if isinstance(o, dict) else o)[:48].strip() or "-" for o in q["options"]]
            vals = q.get("optionValues") or list(range(len(opts)))
            self.put(q, i, type="enum", label=lab, default=(vals.index(dv) if dv in vals else 0) if q.get("optionValues") else min(int(dv), len(opts) - 1), options=opts)
            e = i
            if vals != list(range(len(vals))):
                e = num(vals[-1])
                for k in range(len(vals) - 2, -1, -1):
                    e = f"({i} < {k}.5 ? {num(vals[k])} : {e})"
            self.value[n] = e
        elif t == "color":
            i = self.pid(n)
            self.put(q, i, type="color", label=lab, default=hexcolor(dv))
            self.value[n] = i
        elif t == "point":
            dv = [clean(x) for x in dv]
            lo = -1 if lo is None else min(lo) if isinstance(lo, list) else lo
            hi = 2 if hi is None else max(hi) if isinstance(hi, list) else hi
            if not q.get("pixels") and lo >= -1 and hi <= 2 and (q.get("reach") or dv not in ([0, 0], [1, 1])):
                i = self.pid(n)
                self.put(q, i, type="point", label=lab, default=dv)
                self.value[n] = i
            else:
                v = [self.number(q, n + ax, f"{lab[:46]} {ax}", dv[k], lo, hi) for k, ax in enumerate("XY")]
                self.value[n] = f"vec2({v[0]}, {v[1]})"
        elif t in ("vector3", "wheel"):
            lo, hi = q.get("componentMin") or [-1] * 3, q.get("componentMax") or [1] * 3
            names = "XYZ" if t == "vector3" else ("Hue X", "Hue Y", "Level")
            v = [self.number(q, n + "XYZ"[k], f"{lab[:40]} {ax}", dv[k], lo[k], hi[k]) for k, ax in enumerate(names)]
            self.value[n] = f"vec3({', '.join(v)})"
        elif t == "quaternion":
            e = euler(dv)
            v = [self.number(q, n + ax, f"{lab[:46]} {ax}", e[k], -3600, 3600, "angle") for k, ax in enumerate("XYZ")]
            self.value[n] = f"sk_euler(vec3({', '.join(v)}))"
        else:
            raise Skip(f"parameter type {t}")
        if q.get("when"):
            self.whens.append((n, q["when"]))

    def extra(self, i, label, dv, lo, hi, **kw):
        if i not in self.ids:
            self.ids.add(i)
            self.out.append({"id": i, "type": "float", "label": label, "default": dv, "min": lo, "max": hi, "_s": "", "_q": i, **kw})
        return i

    def label_sections(self, src):
        """AUREA has no sections: put the section in front where names repeat."""
        seen = {}
        for p in self.out:
            seen.setdefault(p["label"], []).append(p)
        for lab, ps in seen.items():
            if len(ps) > 1:
                for k, p in enumerate(ps):
                    if p["_s"]:
                        p["label"] = f"{p['_s'][:47 - min(len(lab), 28)]} {lab}"[:48]

    def result(self):
        by = {}
        for p in self.out:
            by.setdefault(p["_q"], []).append(p)
        for n, when in self.whens:
            if len(when) == 1:
                (k, v), = when.items()
                c = by.get(k, [None])[0]
                if c and c["type"] in ("enum", "bool") and len(v) == 1 and "visible_if" not in c and k != n:
                    for p in by.get(n, []):
                        p["visible_if"] = {"param": c["id"], "equals": bool(v[0]) if c["type"] == "bool" else int(v[0])}
        return [{k: v for k, v in p.items() if k[0] != "_"} for p in self.out]


def constant(q):
    t, v = q["type"], q["default"]
    if t in ("float", "angle", "choice", "int"):
        return num(v)
    if t == "switch":
        return "1.0" if v else "0.0"
    if t in ("point", "vector3", "wheel", "quaternion"):
        return f"vec{len(v)}({', '.join(num(x) for x in v)})"
    if t == "color":
        h = hexcolor(v).lstrip("#")
        c = [int(h[k:k + 2], 16) / 255 for k in range(0, len(h), 2)]
        return "vec4(" + ", ".join(num(x) for x in c + [1.0] * (4 - len(c))) + ")"
    raise Skip(f"hidden {t} parameter {q['id']}")


def declared(src):
    src = re.sub(r"//[^\n]*", "", src or "")
    return {n.strip().split("[")[0]: t for t, ns in re.findall(r"\buniform\s+(\w+)\s+([^;]+);", src) for n in ns.split(",")}


def mentions(src, name):
    return len(re.findall(r"\b%s\b" % re.escape(name), src))


def plain_scale(s):
    """The dialect scales coordinates inside each stage; AUREA does that itself."""
    s = re.sub(r"amzCoord=coord\*[\d.]+;", "amzCoord=coord;", s)
    return re.sub(r"(\.eval\(\(+float2\(uv\.x,1\.0-uv\.y\)\*screen\.zw\+screen\.xy\)/)[\d.]+", r"\g<1>1.0", s)


class Graph:
    """Collects passes; every pass reads the layer or earlier targets."""

    def __init__(self, meta, params):
        self.meta, self.params = meta, params
        self.files, self.passes, self.textures, self.extra_head = {}, [], {}, {}
        self.duration = self.backdrop = False
        self.uses, self.self_backdrop = [], False
        self.backdrop_label = "Backdrop Layer"
        self.names = set()

    def target(self, base):
        base = "t_" + re.sub(r"_+", "_", re.sub(r"\W", "", base))[:20].strip("_")
        n, k = base, 2
        while n in self.names:
            n, k = f"{base}{k}", k + 1
        self.names.add(n)
        return n

    def texture(self, key, data, **kw):
        ext = "png" if data[:4] == b"\x89PNG" else "webp" if data[8:12] == b"WEBP" else "jpg"
        if ext == "webp":
            from PIL import Image
            b = io.BytesIO()
            Image.open(io.BytesIO(data)).convert("RGBA").save(b, "PNG")
            data, ext = b.getvalue(), "png"
        t = "tx_" + re.sub(r"_+", "_", re.sub(r"\W", "", key))[:24].strip("_")
        self.files[f"textures/{t}.{ext}"] = data
        self.textures[t] = {"file": f"textures/{t}.{ext}", "colorSpace": "data", **kw}
        if len(self.textures) > 8:
            raise Skip("more than 8 textures")
        return t, P.png_size(data)

    def add(self, code, target, down, inputs, head=True):
        if len(self.passes) >= MAX_PASSES:
            raise Skip("more than 32 passes")
        fn = f"pass{len(self.passes) + 1}.frag"
        self.files[fn] = (P.HEADER.format(**self.meta) if head else "") + code
        e = {"shader": fn, "target": target}
        if down and down > 1:
            e["scale"] = max(0.125, round(1 / down, 4))
        ins = {s: s for s in dict.fromkeys(inputs) if s}
        if len(ins) + len(self.textures) > 11:
            raise Skip("too many inputs in one pass")
        if ins:
            e["inputs"] = ins
        self.passes.append(e)
        return target

    def fetch(self, name, src):
        """GLSL reading `src` (None = the layer) in working pixels, premultiplied."""
        if src is None:
            return f"vec4 sk_{name}(vec2 p) {{ return sk_layer(p); }}"
        return f"vec4 sk_{name}(vec2 p) {{ return textureLod({src}, p / aurea.region.zw, 0.0); }}"

    def shader(self, src, assign, kinds, bind, image, target, down=1, guard=None, special=None):
        """One SkSL stage. bind: shader uniform -> target name, ('tex', name, size) or ('fn', glsl)."""
        uniforms, body = P.convert_source(src, {})
        out, setup, inputs = [], [], [image] if image else []
        rest = re.sub(r"\buniform\s[^;]*;", "", re.sub(r"//[^\n]*", "", src))
        special = special or {}
        for n, t in uniforms.items():
            g = rename(n)
            if t == "shader":
                b = bind.get(n, "?")
                if n == "image":
                    out.append(self.fetch("image", image))
                elif n in ("backdrop", "below"):
                    if mentions(rest, n):
                        self.backdrop = True
                        out.append(f"vec4 sk_{n}(vec2 p) {{ if (!p_backdrop_connected) return " + ("sk_layer(p);" if self.self_backdrop else "vec4(0.0);") +
                                   " vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }")
                    else:
                        out.append(f"vec4 sk_{n}(vec2 p) {{ return vec4(0.0); }}")
                elif isinstance(b, tuple) and b[0] == "tex":
                    w, h = b[2]
                    out.append(f"vec4 sk_{n}(vec2 p) {{ vec4 c = textureLod(getFile({b[1]}), p / vec2({w}.0, {h}.0), 0.0);"
                               " return vec4(c.rgb * c.a, c.a); }")
                elif isinstance(b, tuple):
                    out.append(b[1])
                elif b == "?" or b == "":
                    if n not in bind and not n.startswith("amzt_") and mentions(rest, n):
                        raise Skip(f"engine input '{n}'")
                    out.append(f"vec4 sk_{n}(vec2 p) {{ return vec4(0.0); }}")
                else:
                    out.append(self.fetch(n, b))
                    if b:
                        inputs.append(b)
                continue
            if n in special:
                gt, val = special[n]
                if gt.endswith("]"):
                    out.append(f"{gt.split('[')[0]} {g}[{gt.split('[')[1]};")
                    setup += [f"    {g}[{k}] = {v};" for k, v in enumerate(val)]
                    continue
            elif n in assign:
                gt, val = glsl_type(t), assign[n]
                k = kinds.get(n)
                if gt == "int":
                    val = f"int(floor({val} + 0.5))"
                elif gt == "bool":
                    val = f"({val} > 0.5)"
                elif gt == "vec3" and k == "color":
                    val = f"{val}.rgb"
                elif gt == "vec2" and k not in ("point",):
                    raise Skip(f"type mismatch on {n}")
            elif n in P.BUILTINS:
                gt, val = P.BUILTINS[n]
            elif n in ENGINE_PARAMS:
                gt = glsl_type(t)
                if mentions(rest, n):
                    ids = [self.params.extra(*x) for x in ENGINE_PARAMS[n]]
                    val = ids[0] if len(ids) == 1 else f"vec{len(ids)}({', '.join(ids)})"
                else:
                    val = f"{gt}(0.0)"
            elif n in ("amzPivot", "amzStartTime", "amzIteration", "cropped"):
                gt = glsl_type(t)
                val = f"{gt}(0.0)"
            elif n == "amzScale":
                gt, val = "vec2", "vec2(1.0)"
            elif n in ("duration", "amzEndTime"):
                self.duration = True
                gt, val = "float", "p_clipLength"
            elif n == "cycles":
                gt, val = "float", f"(aurea.time.x * {assign['frequency']})"
            elif n in ("beat", "beatTime", "beatIndex"):
                gt = "float"
                val = {"beat": "sk_beat().z", "beatTime": "sk_beat().x", "beatIndex": "sk_beat().y"}[n]
                if "sk_beat" not in self.extra_head:
                    self.extra_head["sk_beat"] = beat_glsl(assign)
                if self.extra_head["sk_beat"] not in out:
                    out.append(self.extra_head["sk_beat"])
            elif n.startswith("nm"):
                m = re.search(r"\buniform\b[^;]*\b%s\[(\d+)\]" % n, src)
                if m:
                    out.append(f"{glsl_type(t)} {g}[{m.group(1)}];")
                    continue
                gt, val = camera(n, t)
            else:
                raise Skip(f"unknown uniform {t} {n}")
            if "[" in gt:
                out.append(f"{gt.split('[')[0]} {g}[{gt.split('[')[1]};")
                continue
            out.append(f"{gt} {g};")
            setup.append(f"    {g} = {val};")
        if any("sk_euler" in x for x in setup):
            out.append(EULER)
        out.append(body.strip())
        if not re.search(r"\b(vec4|vec3)\s+sk_main\s*\(\s*(?:in\s+|const\s+)*vec2\s+\w+\s*\)", body):
            raise Skip("unexpected main signature")
        out.append("\nvec4 aurea_main(vec2 uv) {")
        out += setup
        out.append("    vec2 sk_coord = uv * aurea.region.zw;")
        if guard:
            skip = "vec4(0.0)" if guard[1] == 0 else f"textureLod({image}, uv, 0.0)" if image else "sk_layer(sk_coord)"
            out.append(f"    if (!({self.guard(guard[0], out)})) return {skip};")
        out.append("    return clamp(sk_main(sk_coord), 0.0, 1.0);\n}\n")
        return self.add("\n".join(out), target, down, inputs)

    def guard(self, e, out):
        for n, ps in ENGINE_PARAMS.items():
            if re.search(r"\b%s\b" % n, e):
                ids = [self.params.extra(*x) for x in ps]
                e = re.sub(r"\b%s\b" % n, ids[0] if len(ids) == 1 else f"vec2({ids[0]}, {ids[1]})", e)
        return e

    def finish(self, mix=None):
        """The last pass returns straight alpha."""
        p = self.passes[-1]
        t = p.pop("target")
        p.pop("scale", None)
        self.names.discard(t)
        code = self.files[p["shader"]]
        i = code.rindex("vec4 aurea_main(vec2 uv)")
        code = code[:i] + "vec4 sk_result(vec2 uv)" + code[i + len("vec4 aurea_main(vec2 uv)"):]
        self.files[p["shader"]] = code + ("\nvec4 aurea_main(vec2 uv) {\n    vec4 r = sk_result(uv);\n"
                                          "    r.a = clamp(r.a, 0.0, 1.0);\n"
                                          "    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);\n}\n")


def beat_glsl(assign):
    a = {k: assign.get(k, d) for k, d in (("beats", "0.0"), ("offset", "0.0"), ("bpm", "120.0"), ("decay", "0.4"))}
    return f"""// x: seconds since the beat, y: beat number, z: envelope
vec3 sk_beat() {{
    float every = exp2(clamp(floor({a['beats']} + 0.5), 0.0, 2.0)), period = 60.0 / max({a['bpm']}, 1.0) * every;
    float at = aurea.time.x - {a['offset']} + 0.0005;
    if (at < 0.0) return vec3(1e6, 0.0, 0.0);
    float k = floor(at / period), since = max(aurea.time.x - {a['offset']} - k * period, 0.0);
    float x = since / max({a['decay']}, 0.01);
    return vec3(since, k, x >= 1.0 ? 0.0 : (1.0 - x) * (1.0 - x));
}}"""


def camera(n, t):
    """The scene camera of the layer: centred, looking at the frame, 1:1 at depth 0."""
    f = "(max(aurea.layer.x, aurea.layer.y) * 1.2)"
    v = {
        "nmView": ("mat4", "mat4(1.0)"),
        "nmModel": ("mat4", "mat4(1.0)"),
        "nmFloorM": ("mat4", "mat4(1.0)"),
        "nmProj": ("mat4", f"mat4(2.0*{f}/aurea.layer.x,0.0,0.0,0.0, 0.0,2.0*{f}/aurea.layer.y,0.0,0.0, 0.0,0.0,1.0,1.0, 0.0,0.0,0.0,{f})"),
        "nmCamZoom": ("float", f),
        "nmCamPersp": ("float", "1.0"),
        "nmCamOn": ("float", "0.0"),
        "nmScene": ("vec2", "aurea.layer.xy"),
        "nmLightN": ("float", "0.0"),
    }
    if n in v:
        return v[n]
    m = re.search(r"\[(\d+)\]", t)
    gt = glsl_type(t)
    return (gt, f"{gt}(0.0)") if not m else (gt, "")


def box_or_gauss(g, src, radius_px, name, bright=None):
    """Gaussian with sigma = radius/3 working pixels, as the engine does for its `blurred` input."""
    a = g.add(P.gauss_pass("vec2(1.0, 0.0)", src, radius_px), g.target(name + "h"), 1, [src])
    return g.add(P.gauss_pass("vec2(0.0, 1.0)", a, radius_px), g.target(name), 1, [a])


def references(d, table):
    i = d
    if i.startswith("636f"):
        i = bytes.fromhex(i).decode()
    return table.get(i)


def cost(s, table):
    ref = references(s["nativeEffect"], table) if s.get("nativeEffect") else None
    if not ref:
        return 1
    n = sum(cost(x, table) for x in ref["stages"] or [{}])
    q = next((p for p in ref["params"] if p["id"] == ref.get("iterations")), None)
    return n * (min(3, int(q["max"])) if q else 1)


def run_dialect(g, d, assign, kinds, table, image, out_target, depth=0, outer=None):
    """Adds the stages of a dialect effect; returns the target holding its output."""
    if depth > 4:
        raise Skip("effect calls itself")
    tex = {}
    for t in d.get("textures") or []:
        if t.get("srcType") == "image":
            tex["amzt_" + t["id"]] = ("tex", *g.texture(t["id"] if depth == 0 else f"{t['id']}{depth}", base64.b64decode(t["imageBase64"])))
    bufs = {t["id"] for t in d.get("textures") or [] if t.get("srcType") == "buffer"}
    comp = {t["id"] for t in d.get("textures") or [] if t.get("srcType") == "comp"}
    order = [(None, 0)]
    js = d.get("legacyScript") or ""
    if "shaderGroups" in js and "groups.push(0); el.shaderGroups" not in re.sub(r"\s+", " ", js):
        flat = re.sub(r"\s+", " ", js)
        order = next((o for rx, o in SCRIPTS if re.search(rx, flat)), None)
        if order is None:
            raise Skip("unknown group script")
    by_id = {p["id"]: assign.get(p["shaderId"], constant(p) if p["type"] != "text" else "0.0") for p in d["params"]}
    stages = d["stages"] or [{"sksl": d["sksl"], "target": "", "downsample": 1, "group": 0, "source": ""}]
    order = [(c, k) for c, k in order if any(s.get("group", 0) == k for s in stages)]
    if not order:
        order = [(None, stages[0].get("group", 0))]
    rounds, rp = 1, None
    if d.get("iterations"):
        rp = by_id[d["iterations"]]
        q = next(p for p in d["params"] if p["id"] == d["iterations"])
        if re.fullmatch(r"[-\d.]+", rp):
            rounds = max(1, min(32, int(float(rp) + 0.5)))
            rp = None
        else:
            per = sum(cost(s, table) for s in stages if s.get("group", 0) in [k for _, k in order])
            rounds = max(1, min(int(q["max"]), (MAX_PASSES - len(g.passes) ) // max(per, 1), 3 if depth else 32))
            for p in g.params.out:
                if p["id"] == rp:
                    p["max"], p["min"] = max(rounds, 1), max(p["min"], 1) if rounds > 1 else p["min"]
                    p["default"] = max(p["min"], min(p["default"], p["max"]))
                    if p["max"] <= p["min"]:
                        p["max"] = p["min"] + 1
    for r in range(rounds):
        buffers = {}
        for cond, grp in order:
            source = image
            c = None
            if cond:
                c = re.sub(r"\{(\w+)\}", lambda m: by_id[m.group(1)], cond.replace("BOX", BOX))
            if rounds > 1 and r and rp:
                c = f"{rp} >= {num(r + 0.5)}" + (f" && ({c})" if c else "")
            mine = [s for s in stages if s.get("group", 0) == grp]
            for s in mine:
                tgt = g.target((s["target"] or "out") if depth == 0 else f"{(s['target'] or 'out')}{depth}")
                bind = dict(tex)
                for b in bufs | {x["target"] for x in stages if x["target"]}:
                    bind["amzt_" + b] = buffers.get(b, "")
                for b in comp:
                    bind["amzt_" + b] = ""
                if s.get("nativeEffect"):
                    ref = references(s["nativeEffect"], table)
                    if ref is None:
                        raise Skip("stage calls a missing effect")
                    ra, rk = {}, {}
                    names = {p["id"]: p for p in d["params"]}
                    for p in ref["params"]:
                        if p["type"] == "text":
                            continue
                        if p["id"] in names and names[p["id"]]["type"] == p["type"]:
                            ra[p["shaderId"]] = by_id[p["id"]]
                        else:
                            ra[p["shaderId"]] = constant(p)
                        rk[p["shaderId"]] = p["type"]
                    inp = buffers.get(s.get("source") or "", source) if s.get("source") else source
                    res = run_dialect(g, ref, ra, rk, table, inp, tgt, depth + 1)
                else:
                    guard = (c, 1 if not s["target"] else 0) if c else None
                    res = g.shader(plain_scale(s["sksl"]), assign, kinds, bind, source, tgt, s.get("downsample") or 1, guard)
                if s["target"]:
                    buffers[s["target"]] = res
                else:
                    image = res
    return image


# --- the plain format ---------------------------------------------------------
def bayer(x, y, n):
    if n == 1:
        return 0
    h = n // 2
    return 4 * bayer(x % h, y % h, h) + [0, 2, 3, 1][(y // h) % 2 * 2 + (x // h) % 2]


def threshold_glsl(pattern):
    """The engine's threshold tiles for dither patterns 2 to 11 (Rank order -> level)."""
    lines, spread = [2, 0, 1, 3], [0, 2, 1, 3]
    grids = [
        (2, None), (2, lambda x, y: bayer(x, y, 2)), (3, lambda x, y: [2, 6, 3, 5, 0, 8, 1, 7, 4][y * 3 + x]),
        (4, lambda x, y: bayer(x, y, 4)), (8, lambda x, y: bayer(x, y, 8)),
        (4, lambda x, y: math.hypot(x - 1.5, y - 1.5) + math.atan2(y - 1.5, x - 1.5) * 0.001),
        (8, lambda x, y: math.hypot(x - 3.5, y - 3.5) + math.atan2(y - 3.5, x - 3.5) * 0.001),
        (4, lambda x, y: lines[y] * 4 + spread[x]), (4, lambda x, y: lines[x] * 4 + spread[y]),
        (4, lambda x, y: lines[(x + y) % 4] * 4 + spread[x])]
    flat, info = [], []
    for n, f in grids:
        if f is None:
            v = [64, 191, 191, 64]
        else:
            key = [f(x, y) for y in range(n) for x in range(n)]
            o = sorted(range(n * n), key=lambda i: key[i])
            v = [0] * (n * n)
            for r, i in enumerate(o):
                v[i] = round((r + 0.5) / (n * n) * 255)
        info.append((n, len(flat)))
        flat += v
    return (f"const float sk_tile[{len(flat)}] = float[]({', '.join(num(v / 255) for v in flat)});\n"
            f"const ivec2 sk_tiles[{len(info)}] = ivec2[]({', '.join(f'ivec2({a}, {b})' for a, b in info)});\n"
            "vec4 sk_thresholds(vec2 p) {\n"
            f"    int k = clamp(int({pattern} + 0.5) - 2, 0, {len(info) - 1}), n = sk_tiles[k].x;\n"
            "    ivec2 q = ivec2(mod(floor(p), float(n)));\n"
            "    return vec4(vec3(sk_tile[sk_tiles[k].y + q.y * n + q.x]), 1.0);\n}")


GLYPHS = [" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~",
          " .:-=+*#%@", " \u2591\u2592\u2593\u2588", " 01"]


def glyph_sheets(g):
    from PIL import Image, ImageDraw, ImageFont
    w, h = 40, 64
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 60)
    size = int(60 * 0.98 * min(w / font.getlength("M"), h / sum(font.getmetrics())))
    font = ImageFont.truetype(font.path, size)
    asc, desc = font.getmetrics()

    def draw(ch):
        im = Image.new("L", (w, h), 0)
        c = ImageDraw.Draw(im)
        if "\u2580" <= ch <= "\u259f":
            level = {"\u2591": 64, "\u2592": 128, "\u2593": 191, "\u2588": 255}[ch]
            for y in range(h):
                for x in range(w):
                    if level == 255 or bayer(x // 2 % 8, y // 2 % 8, 8) * 4 < level:
                        im.putpixel((x, y), 255)
        else:
            c.text(((w - font.getlength(ch)) / 2, (h - asc - desc) / 2), ch, 255, font=font)
        return im
    fn, counts = [], []
    for k, s in enumerate(GLYPHS):
        ims = sorted(((sum(i * v for i, v in enumerate(im.histogram())), n, im) for n, im in enumerate(map(draw, s))), key=lambda z: z[:2])
        ims = [z[2] for z in ims] + [draw(c) for c in "|-/\\"]
        rows = (len(ims) + 15) // 16
        sheet = Image.new("RGBA", (16 * w, rows * h), (255, 255, 255, 0))
        for i, im in enumerate(ims):
            sheet.paste(Image.merge("RGBA", [Image.new("L", (w, h), 255)] * 3 + [im]), (i % 16 * w, i // 16 * h))
        b = io.BytesIO()
        sheet.save(b, "PNG")
        t, sz = g.texture(f"glyph{k}", b.getvalue())
        fn.append(f"    if (k == {k}) return textureLod(getFile({t}), p / vec2({sz[0]}.0, {sz[1]}.0), 0.0);")
        counts.append(len(s))
    return "vec4 sk_glyphs(vec2 p) {\n    int k = int(p_charset + 0.5);\n" + "\n".join(fn) + "\n    return vec4(0.0);\n}", counts, (w, h)


def fetch_from(src):
    return "sk_layer(p)" if src is None else f"textureLod({src}, p / aurea.region.zw, 0.0)"


def linear_pass(g, src, name, setup, weight, reach, axis, pre="", mode="sum"):
    """One axis of a 65 tap filter; `reach` is its half width in pixels."""
    init, step, end = ("vec4(0.0)", "sum += c * w; total += w;", "sum / max(total, 1e-6)") if mode == "sum" else \
        ("vec4(1.0)", "sum = min(sum, c);", "sum")
    code = f"""{pre}
vec4 sk_fetch(vec2 p) {{ return {fetch_from(src)}; }}
vec4 aurea_main(vec2 uv) {{
    vec2 c0 = uv * aurea.region.zw;
    {setup}
    float reach = max({reach}, 0.0);
    if (reach < 0.1) return sk_fetch(c0);
    int n = int(clamp(ceil(reach), 1.0, 32.0));
    vec4 sum = {init};
    float total = 0.0;
    for (int i = -n; i <= n; i++) {{
        float o = float(i) / float(n) * reach, w = {weight};
        vec4 c = sk_fetch(clamp(c0 + {axis} * o, vec2(0.5), aurea.region.zw - 0.5));
        {step}
    }}
    return {end};
}}
"""
    return g.add(code, g.target(name), 1, [src])


def both(g, src, name, setup, weight, reach, mode="sum"):
    a = linear_pass(g, src, name + "h", setup, weight, reach, "vec2(1.0, 0.0)", mode=mode)
    return linear_pass(g, a, name, setup, weight, reach, "vec2(0.0, 1.0)", mode=mode)


def pre_pass(g, name, body):
    return g.add("vec4 aurea_main(vec2 uv) {\n    vec4 c = sk_layer(uv * aurea.region.zw);\n"
                 "    vec3 s = c.a > 0.0 ? c.rgb / c.a : vec3(0.0);\n    float luma = dot(s, vec3(0.2126, 0.7152, 0.0722));\n"
                 + body + "\n}\n", g.target(name), 1, [])


EDGES = """float lum(vec2 p) {{ return dot(sk_layer(clamp(p, vec2(0.5), aurea.region.zw - 0.5)).rgb, vec3(0.2126, 0.7152, 0.0722)); }}
vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    vec4 src = sk_layer(p);
    if (!{style}) return src;
    float s = max({dist}, 0.0), gain = 7.0 / (0.5 + clamp({cut}, 0.0, 0.5));
    float a = lum(p + vec2(-s, -s)), b = lum(p + vec2(0.0, -s)), c = lum(p + vec2(s, -s)), d = lum(p + vec2(-s, 0.0));
    float f = lum(p + vec2(s, 0.0)), g = lum(p + vec2(-s, s)), h = lum(p + vec2(0.0, s)), i = lum(p + vec2(s, s));
    vec2 e = vec2((c + 2.0 * f + i) - (a + 2.0 * d + g), (g + 2.0 * h + i) - (a + 2.0 * b + c));
    float w = clamp(gain * 0.25 * length(e), 0.0, 1.0);
    return {flip} > 0.5 ? vec4(vec3(1.0 - w) * src.a, src.a) : vec4(src.rgb * w, src.a);
}}
"""


def blurs(g, eid, decl, a, bind):
    """The blurred copies the engine hands to some core effects (effects.cpp, `d->blurred`)."""
    want = {k for k in ("blurred", "bright", "wide", "wider") if decl.get(k) == "shader"}
    if not want:
        return
    style = f"({a['style']} > 0.5)" if "style" in a else "false"
    small, big = "min(aurea.layer.x, aurea.layer.y)", "max(aurea.layer.x, aurea.layer.y)"
    blur = a.get("blur", "0.0")
    src = None
    if eid == "softglow":
        blur = f"({a['diffusion']} * 180.0 + 3.0)"
    elif eid == "ominoglass":
        blur = f"({a['bevel']} * 100.0)"
    elif eid == "unsharpmask":
        blur = f"({a['blurRadius']} * 187.5 * {small} / 1080.0)"
    elif eid == "electricedges":
        blur = f"(3.0 * max({a['strength']}, 0.02) * 0.042 * length(aurea.layer.xy))"
    elif eid == "glowscan":
        blur = f"({style} ? 3.0 * max({a['smoothing']}, 0.0) * 0.0802 * {small} : {blur})"
    elif eid == "innerblur":
        n = f"floor(clamp({a['iterations']}, 1.0, 20.0) + 0.5)"
        blur = f"({style} ? 3.0 * {blur} / sqrt(3.0 * {n}) : {blur})"
    elif eid == "darkglow":
        src = pre_pass(g, "dark", f"    if (!{style}) return c;\n    float k = clamp((max({a['threshold']}, 0.0) - luma) * 50.0, 0.0, 1.0);\n    return vec4(vec3(k) * c.a, c.a);")
        blur = f"({style} ? {blur} * 0.42 : {blur})"
    elif eid == "edgeglow":
        src = g.add(EDGES.format(dist=a["smoothing"], cut=a["threshold"], flip=a.get("invert", "0.0"), style=style), g.target("edges"), 1, [])
        blur = f"({style} ? 120.0 * pow(max({a['strength']}, 0.0001), 0.8) * {big} / 1080.0 : {blur})"
    elif eid == "deepglow":
        src = g.add(DEEP.format(cut=a["threshold"], knee=a["knee"], style=style), g.target("light"), 1, [])
        bind["blurred"] = box_or_gauss(g, src, f"({style} ? {blur} * 0.3 : {blur})", "core")
        bind["wide"] = box_or_gauss(g, src, blur, "wide")
        bind["wider"] = box_or_gauss(g, src, f"({blur} * 3.0)", "wider")
        return
    elif eid == "mattechoker":
        m = f"({a['method']} > 0.5)"
        t = both(g, None, "shrink", "", "1.0", f"({m} ? {blur} : 0.0)", "min")
        bind["blurred"] = box_or_gauss(g, t, f"({m} ? 6.0 * {blur} * {a['softness']} : {blur})", "blurred")
        return
    elif eid == "feather":
        rad, n = f"({a['strength']} * 283.333)", f"clamp(floor(max({a.get('iter', '3.0')}, 1.0) + 0.5), 1.0, 5.0)"
        setup = ("const float spread[5] = float[](1.0, 1.35, 1.3, 1.45, 1.45);\n    const float settle[5] = float[](1.0, 0.65, 0.85, 0.85, 0.8);\n"
                 f"    float n0 = {n}, r0 = {rad} / n0; int row = int(n0) - 1;")
        t = pre_pass(g, "alpha", "    return vec4(c.a);")
        for k in range(1, 5):
            on = f"({style} && n0 > {k}.5)"
            h = linear_pass(g, t, f"f{k}h", setup, "1.0", f"({on} ? spread[row] * r0 : 0.0)", "vec2(1.0, 0.0)")
            v = linear_pass(g, h, f"f{k}v", setup, "1.0", f"({on} ? spread[row] * r0 : 0.0)", "vec2(0.0, 1.0)")
            t = g.add(f"vec4 aurea_main(vec2 uv) {{\n    float n0 = {n};\n    vec4 c = textureLod({v}, uv, 0.0);\n"
                      f"    return {on} ? clamp(c * 2.0 - 1.0, 0.0, 1.0) : c;\n}}\n", g.target(f"f{k}"), 1, [v])
        soft = both(g, t, "soft", setup, "1.0", "(settle[row] * r0)")
        plain = box_or_gauss(g, None, rad, "plain")
        bind["blurred"] = g.add(f"vec4 aurea_main(vec2 uv) {{ return {style} ? textureLod({soft}, uv, 0.0) : textureLod({plain}, uv, 0.0); }}\n",
                                g.target("blurred"), 1, [soft, plain])
        return
    if "bright" in want:
        hard = f"({style} ? 50.0 : 1.0)" if eid == "lightglow" else "1.0"
        t = g.add(BRIGHT.format(cut=a.get("threshold", "0.0"), hard=hard), g.target("light"), 1, [])
        bind["bright"] = box_or_gauss(g, t, blur, "bright")
    if "blurred" in want:
        bind["blurred"] = box_or_gauss(g, src, blur, "blurred") if blur != "0.0" or src else ("fn", "vec4 sk_blurred(vec2 p) { return sk_layer(p); }")


BRIGHT = """vec4 aurea_main(vec2 uv) {{
    vec4 c = sk_layer(uv * aurea.region.zw);
    vec3 s = c.a > 0.0 ? c.rgb / c.a : vec3(0.0);
    float l = clamp((dot(s, vec3(0.2126, 0.7152, 0.0722)) - {cut}) * {hard}, 0.0, 1.0);
    return vec4(vec3(l) * c.a, c.a);
}}
"""
DEEP = """vec4 aurea_main(vec2 uv) {{
    vec4 c = sk_layer(uv * aurea.region.zw);
    if (!{style}) return c;
    if (c.a <= 0.0) return vec4(0.0);
    vec3 s = clamp(c.rgb / c.a, 0.0, 1.0);
    float l = dot(s, vec3(0.2126, 0.7152, 0.0722)), k = max({knee}, 0.0001);
    float x = clamp(l - {cut} + k, 0.0, 2.0 * k);
    float w = clamp(max(x * x / (4.0 * k), l - {cut}) / max(l, 0.0001), 0.0, 1.0);
    return vec4(sqrt(s * s * (s * 0.2 + 0.8) * w) * c.a, c.a);
}}
"""
EXTENT = """vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    if (p.x > 64.0 || p.y > 48.0) return vec4(0.0);
    float a = radians({angle});
    vec2 dir = vec2(cos(a), sin(a)), cell = aurea.region.zw / 48.0;
    float lo = 1e9, hi = -1e9;
    for (int y = 0; y < 48; y++) for (int x = 0; x < 48; x++) {{
        vec2 q = (vec2(float(x), float(y)) + 0.5) * cell;
        if (sk_layer(q).a > 0.02) {{ float s = dot(q, dir); lo = min(lo, s); hi = max(hi, s); }}
    }}
    if (hi < lo) return vec4(0.0, 0.0, 0.0, 1.0);
    float pad = 0.5 * (abs(dir.x) * cell.x + abs(dir.y) * cell.y), span = max(length(aurea.region.zw), 1.0);
    float v = clamp(((p.x < 16.0 ? lo - pad : hi + pad) + span) / (2.0 * span), 0.0, 1.0);
    return vec4(floor(v * 255.0) / 255.0, fract(v * 255.0), 1.0, 1.0);
}}
"""


def run_plain(g, d, src_params, assign, kinds, image_files):
    stages = [dict(x) for x in d.get("passes") or []]
    if d.get("sksl"):
        stages.append({"sksl": d["sksl"]})
    alltext = "\n".join(x.get("sksl", "") for x in stages)
    own = {x.get("target") for x in stages}
    decl = {k: t for k, t in declared(alltext).items() if k not in own}
    special, bind = {}, {}
    for k, v in (d.get("images") or {}).items():
        if k not in decl:
            continue
        if v.endswith((".png", ".jpg", ".webp")):
            data = image_files(v)
            if data is None:
                raise Skip(f"texture {v} missing")
        else:
            data = base64.b64decode(v)
        bind[k] = ("tex", *g.texture(k, data))
    if "thresholds" in decl:
        bind["thresholds"] = ("fn", threshold_glsl(assign["pattern"]))
        for p in g.params.out:
            if p["_q"] == "pattern":
                p["options"] = p["options"][:12]
    if "swatches" in decl:
        text = next(q["default"] for q in d["params"] if q["id"] == "palette")
        cols = re.findall(r"\b[0-9a-fA-F]{6}\b", text)[:16]
        spread = palette_spread([int(c, 16) for c in cols])
        g.params.extra("p_paletteSize", "Palette Colors", len(cols), 2, 16)
        ids = []
        for k in range(16):
            i = f"p_palette{k + 1}"
            g.params.ids.add(i)
            g.params.out.append({"id": i, "type": "color", "label": f"Palette {k + 1}", "default": "#" + (cols[k] if k < len(cols) else "000000").upper(),
                                 "_s": "", "_q": i})
            ids.append(i)
        special = {"swatches": ("vec4[16]", ids), "paletteSize": ("float", "p_paletteSize"), "paletteSpread": ("float", num(spread))}
        bind["palette"] = ("fn", "vec4 sk_palette(vec2 p) { return vec4(0.0); }")
    if "glyphs" in decl:
        for p in g.params.out:
            if p["_q"] == "charset":
                p["options"] = p["options"][:4]
        fn, counts, (w, h) = glyph_sheets(g)
        bind["glyphs"] = ("fn", fn)
        cnt = num(counts[-1])
        for k in range(len(counts) - 2, -1, -1):
            cnt = f"(p_charset < {k}.5 ? {num(counts[k])} : {cnt})"
        special = {"glyphCount": ("float", cnt), "glyphColumns": ("float", "16.0"), "glyphCell": ("vec2", f"vec2({w}.0, {h}.0)"),
                   "visible": ("vec4", "vec4(0.0, 0.0, aurea.region.zw)")}
    blurs(g, d["id"], decl, assign, bind)
    if decl.get("extent") == "shader":
        bind["extent"] = g.add(EXTENT.format(angle=assign["angle"]), g.target("extent"), 8, [])
    rounds, rp = 1, None
    if d.get("repeat"):
        q = next(q for q in d["params"] if q["id"] == d["repeat"])
        per = sum(2 if "blur" in x else 1 for x in stages)
        rounds, rp = min(int(q["max"]), max(1, (MAX_PASSES - len(g.passes)) // per)), assign[d["repeat"]]
        for p in g.params.out:
            if p["id"] == rp:
                p["max"] = rounds
                p["default"] = min(p["default"], rounds)
    image = None
    for r in range(rounds):
        targets = dict(bind)
        for x in stages:
            tgt = g.target(x.get("target") or "out")
            if "blur" in x:
                rad = assign[x["blur"]] if isinstance(x["blur"], str) and x["blur"] in assign else \
                    num(x["blur"]) if not isinstance(x["blur"], str) else re.sub(r"[A-Za-z_]\w*", lambda m: assign[m.group(0)], x["blur"])
                a = g.add(P.blur_pass("vec2(1.0, 0.0)", image, rad), g.target(tgt[2:] + "h"), 2, [image])
                targets[x["target"]] = g.add(P.blur_pass("vec2(0.0, 1.0)", a, rad), tgt, 2, [a])
                continue
            guard = (f"{rp} >= {num(r + 0.5)}", 0 if x.get("target") else 1) if r else None
            res = g.shader(x["sksl"], assign, kinds, targets, image, tgt, x.get("downsample") or 1, guard, special)
            if x.get("target"):
                targets[x["target"]] = res
            else:
                image = res


def palette_spread(cols):
    ch = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in cols]
    gaps = sorted(min(max(abs(p - q) for p, q in zip(a, b)) for j, b in enumerate(ch) if j != i) for i, a in enumerate(ch))
    return max(1 / 255, min(1.0, gaps[len(gaps) // 2] / 255))


def convert(e, table, image_files):
    """e: dict(key, group, title, d, author, licence, donor). Returns (files, manifest)."""
    d = e["d"]
    if d["id"] in N.REWRITTEN or e["group"] == "native" and d["id"] in N.SHADERS:
        return native(e)
    dialect = bool(d.get("dialect"))
    src = d["params"]
    motion = dialect and moves(d)
    if dialect:
        # Controls are looked up by their uniform name; scripts use the plain id.
        # The frame script gets plain numbers, so its angles are ordinary degree sliders.
        params = [dict(p, id=p["shaderId"], **({"type": "float"} if motion and p["type"] == "angle" else {})) for p in src]
        text = "\n".join(s.get("sksl") or "" for s in d["stages"] or [d])
        used = {p["shaderId"] for p in src if not p["id"].startswith("labBand") and mentions(text, p["shaderId"]) > 1 or
                re.search(r"\bp\.%s\b" % re.escape(p["id"]), d.get("legacyScript") or "") or p["id"] == d.get("iterations")}
        for s in d["stages"] or []:
            if s.get("nativeEffect"):
                ref = references(s["nativeEffect"], table)
                if ref:
                    names = {p["id"] for p in ref["params"]}
                    used |= {p["shaderId"] for p in src if p["id"] in names}
    else:
        params = src
        stages = d.get("passes") or []
        text = "\n".join([x.get("sksl", "") for x in stages] + [d.get("sksl") or ""])
        used = {p["id"] for p in src if mentions(text, p["id"]) > 1}
        used |= {w for x in stages if isinstance(x.get("blur"), str) for w in re.findall(r"[A-Za-z_]\w*", x["blur"])}
        dc = declared(text)
        if d.get("repeat"):
            used.add(d["repeat"])
        for x, ns in (("blurred", "blur strength iterations iter style method softness diffusion bevel smoothing threshold invert blurRadius"), ("bright", "blur threshold style"), ("wide", "blur threshold knee"), ("extent", "angle"),
                      ("cycles", "frequency"), ("beat", "beats offset bpm decay"), ("beatTime", "beats offset bpm"), ("beatIndex", "beats offset bpm"),
                      ("thresholds", "pattern"), ("glyphs", "charset")):
            if x in dc and (dc[x] == "shader") == (x in ("blurred", "bright", "wide", "extent", "thresholds", "glyphs")):
                used |= set(ns.split())
    ps = Params(params, used)
    meta = {"name": ascii_name(d["name"]), "author": e["author"], "licence": e["licence"]}
    g = Graph(meta, ps)
    g.self_backdrop = e["folder"] in SELF_BACKDROP
    if dialect:
        audio_controls(g, ps, d)
        if d.get("sksl") or d.get("stages"):
            run_dialect(g, d, ps.value, ps.kind, table, None, None)
        if motion:
            add_motion(g, ps, d, e["script"])
    else:
        run_plain(g, d, params, ps.value, ps.kind, image_files)
    g.finish()
    if g.duration:
        ps.extra("p_clipLength", "Clip Length (auto)", 5, 0.05, 3600)
        g.files["frame.js"] = ("// The effect needs the length of the clip in seconds.\nfunction onFrame(f) {\n"
                               "  if (f.progress > 0.0005 && f.time > 0) return { p_clipLength: f.time / f.progress };\n  return {};\n}\n")
    out = ps.result()
    if g.backdrop:
        out.append({"id": "p_backdrop", "type": "layerImage", "label": g.backdrop_label})
    if len(out) > 252:
        raise Skip("too many parameters")
    return g, out


def audio_controls(g, ps, d):
    """The app feeds these controls from its own sound analysis; in AUREA they follow aurea_audio()."""
    ids = {q["id"]: q["shaderId"] for q in d["params"]}
    if "labBand0" in ids:                      # 16 bands from 40 to 4000 Hz
        ps.extra("p_sensitivity", "Sensitivity", 1, 0, 10)
        for k in range(16):
            ps.value[ids[f"labBand{k}"]] = f"(AUREA_AUDIO_VALID ? clamp(aurea_audio({num(40 * 100 ** ((k + 0.5) / 16) / 22050)}) * p_sensitivity, 0.0, 1.0) : 0.0)"
    elif {"bass", "mid", "high"} <= set(ids):
        ps.ids.add("p_followAudio")
        ps.out.append({"id": "p_followAudio", "type": "bool", "label": "Follow Project Audio", "default": True, "_s": "", "_q": "p_followAudio"})
        ps.extra("p_audioGain", "Audio Gain", 1, 0, 10, visible_if={"param": "p_followAudio", "equals": True})
        level = "audioLevel" if "audioLevel" in ids else "audio_level"
        for n, e in (("bass", "aurea_audio(0.01)"), ("mid", "aurea_audio(0.06)"), ("high", "aurea_audio(0.3)"), (level, "AUREA_AUDIO_PEAK")):
            q = next(q for q in d["params"] if q["id"] == n)
            v = ps.value[ids[n]]
            ps.value[ids[n]] = f"(p_followAudio > 0.5 && AUREA_AUDIO_VALID ? clamp({e} * p_audioGain{' * ' + v if q['default'] else ''}, 0.0, 1.0) : {v})"
    else:
        return
    g.uses.append("audio")


def native(e):
    """An effect the engine draws in C++, from native_effects.py."""
    d = e["d"]
    use, build = N.REWRITTEN.get(d["id"]) or N.SHADERS[d["id"]]
    lost = set(use) - {q["id"] for q in d["params"]}
    if lost:
        raise SystemExit(f"{d['id']} has no control {lost}")
    ps = Params(d["params"], set(use))
    g = Graph({"name": ascii_name(d["name"]), "author": e["author"], "licence": e["licence"]}, ps)
    if d["id"] == "volumetricclouds":
        N.clouds(g, ps.value, e["clouds"])
    else:
        build(g, ps.value)
    g.finish()
    out = ps.result()
    if g.backdrop:
        out.append({"id": "p_backdrop", "type": "layerImage", "label": g.backdrop_label})
    return g, out


REACH = {"blur": 200, "glow": 200, "light": 200, "shadow": 200, "stroke": 200, "distort": 512, "move": 1024, "repeat": 1024, "3d": 1024,
         "transform": 1024}


def write(e, table, out, image_files, pid):
    d = e["d"]
    g, params = convert(e, table, image_files)
    cat = re.sub(r"^\w+-", "", d.get("category") or "other") if d.get("dialect") else (d.get("category") or "other")
    title = ascii_name(d["name"])[:64]
    base = ascii_name(d.get("description") or d["name"])
    note = f" {GROUPS[e['group']]} effect. Author: {e['author']}, licence: {e['licence']}."
    text = base[:max(40, 505 - len(note))] + note
    man = {"aureaPlugin": 3.1, "id": pid, "version": "2.0.0", "author": e["author"][:128], "name": {"en": title, "pt-BR": title},
           "description": {"en": text, "pt-BR": text}, "category": f"{GROUPS[e['group']]} {cat.replace('-', ' ').title()}"[:32].strip(),
           "kind": "shader", "colorSpace": "srgb", "params": params, "passes": g.passes}
    if "frame.js" in g.files:
        man["frameScript"] = "frame.js"
    dv = {p["id"]: p["default"] for p in params if "default" in p}
    if dv:
        man["presets"] = [{"id": "default", "name": "Default", "set": dv}]
    if g.textures:
        man["textures"] = g.textures
    if g.uses:
        man["uses"] = g.uses
    reach = REACH.get(cat, 0)
    if not reach and re.search(r"glow|shadow|blur|streak|ray", d["name"], re.I):
        reach = 200
    if "p_tx" in dv:
        reach = 1024
    if e["group"] == "native":
        reach = N.MARGIN.get(d["id"], 0 if d["id"] in N.SHADERS else 1024)
    if reach:
        man["margin"] = reach
    dst = out / e["folder"]
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for n, c in g.files.items():
        (dst / n).parent.mkdir(exist_ok=True)
        (dst / n).write_bytes(c if isinstance(c, bytes) else c.encode())
    (dst / "NOTICE.txt").write_text(f"{title}\nAuthor: {e['author']}\nLicence: {e['licence']}\nOriginal id: {e['key']}\n"
                                    "Changes: converted from SkSL to AUREA GLSL; controls mapped to AUREA parameter types.\n")
    (dst / "plugin.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))


NOISE_P = """151,160,137,91,90,15,131,13,201,95,96,53,194,233,7,225,140,36,103,30,69,142,8,99,37,240,21,10,23,190,6,148,247,120,234,75,0,26,197,62,94,252,219,203,117,35,11,32,57,177,33,88,237,149,56,87,174,20,125,136,171,168,68,175,74,165,71,134,139,48,27,166,77,146,158,231,83,111,229,122,60,211,133,230,220,105,92,41,55,46,245,40,244,102,143,54,65,25,63,161,1,216,80,73,209,76,132,187,208,89,18,169,200,196,135,130,116,188,159,86,164,100,109,198,173,186,3,64,52,217,226,250,124,123,5,202,38,147,118,126,255,82,85,212,207,206,59,227,47,16,58,17,182,189,28,42,223,183,170,213,119,248,152,2,44,154,163,70,221,153,101,155,167,43,172,9,129,22,39,253,19,98,108,110,79,113,224,232,178,185,112,104,218,246,97,228,251,34,242,193,238,210,144,12,191,179,162,241,81,51,145,235,249,14,239,107,49,192,214,31,181,199,106,157,184,84,204,176,115,121,50,45,127,4,150,254,138,236,205,93,222,114,67,29,24,72,243,141,128,195,78,66,215,61,156,180"""
# The engine's own helpers (LegacyRuntime.java): simplex noise and the triangle wave.
AM_JS = """const __P = [%s];
const __G = [[1,1,0],[-1,1,0],[1,-1,0],[-1,-1,0],[1,0,1],[-1,0,1],[1,0,-1],[-1,0,-1],[0,1,1],[0,-1,1],[0,1,-1],[0,-1,-1]];
function __p(i) { return __P[i & 255]; }
function __term(h, x, y, z, r) {
  const t = r - x * x - y * y - z * z;
  if (t < 0) return 0;
  const g = __G[h %% 12];
  return t * t * t * t * (g[0] * x + g[1] * y + g[2] * z);
}
function __two(x, y) {
  const f = (Math.sqrt(3) - 1) / 2, g = (3 - Math.sqrt(3)) / 6, s = (x + y) * f;
  const i = Math.floor(x + s), j = Math.floor(y + s), t = (i + j) * g, a = x - i + t, b = y - j + t;
  const i1 = a > b ? 1 : 0, j1 = 1 - i1;
  return 70 * (__term(__p(i + __p(j)), a, b, 0, 0.5) + __term(__p(i + i1 + __p(j + j1)), a - i1 + g, b - j1 + g, 0, 0.5)
    + __term(__p(i + 1 + __p(j + 1)), a - 1 + 2 * g, b - 1 + 2 * g, 0, 0.5));
}
function __three(x, y, z) {
  const s = (x + y + z) / 3, i = Math.floor(x + s), j = Math.floor(y + s), k = Math.floor(z + s), t = (i + j + k) / 6;
  const a = x - i + t, b = y - j + t, c = z - k + t;
  let o;
  if (a >= b) o = b >= c ? [1, 0, 0, 1, 1, 0] : a >= c ? [1, 0, 0, 1, 0, 1] : [0, 0, 1, 1, 0, 1];
  else o = b < c ? [0, 0, 1, 0, 1, 1] : a < c ? [0, 1, 0, 0, 1, 1] : [0, 1, 0, 1, 1, 0];
  return 32 * (__term(__p(i + __p(j + __p(k))), a, b, c, 0.6)
    + __term(__p(i + o[0] + __p(j + o[1] + __p(k + o[2]))), a - o[0] + 1 / 6, b - o[1] + 1 / 6, c - o[2] + 1 / 6, 0.6)
    + __term(__p(i + o[3] + __p(j + o[4] + __p(k + o[5]))), a - o[3] + 1 / 3, b - o[4] + 1 / 3, c - o[5] + 1 / 3, 0.6)
    + __term(__p(i + 1 + __p(j + 1 + __p(k + 1))), a - 0.5, b - 0.5, c - 0.5, 0.6));
}
const AM = {
  simplexNoise: function (x, y, z) { return z === undefined ? __two(x || 0, y || 0) : __three(x || 0, y || 0, z || 0); },
  triangle: function (x) { return (Math.abs(((x + 0.75) %% 1) - 0.5) - 0.25) * 4; },
  log: function () {}
};
""" % NOISE_P
FRAME_JS = """// {title}: the original animate(env, el, p) runs once per frame; its result moves the layer.
{am}function __run(env, el, p) {{
{code}
  return animate(env, el, p) || el;
}}
function __num(v, d) {{ return typeof v === "number" && isFinite(v) ? v : d; }}
function onFrame(f) {{
  const q = f.params;
  const length = q.p_clipLength > 0 ? q.p_clipLength : f.progress > 0.0005 && f.time > 0 ? f.time / f.progress : 5;
  const step = 1 / (f.fps * length);
  const env = {{ time: f.progress, absTime: f.time, duration: length, startTime: f.time - f.progress * length,
    inTime: f.time - f.progress * length, endTime: f.time - f.progress * length + length, fps: f.fps, frame: f.frame,
    prevFrameTime: f.progress - step, velocity: {{ x: {vx}, y: {vy} }}, angularVelocity: 0, scaleVelocity: 0,
    selected: false, editMode: false }};
  const el = {{ alpha: 1, transform: {{ location: {{ x: 0, y: 0, z: 0 }}, pivot: {{ x: 0, y: 0 }}, scale: {{ x: 1, y: 1 }}, angle: 0 }}, shaderGroups: [0] }};
  const p = {{ {params} }};
  const r = __run(env, el, p), t = r.transform;
  return {{ p_tx: __num(t.location.x, 0), p_ty: __num(t.location.y, 0), p_tz: __num(t.location.z, 0),
    p_sx: __num(t.scale.x, 1), p_sy: __num(t.scale.y, 1), p_angle: __num(t.angle, 0) % 360, p_alpha: __num(r.alpha, 1) }};
}}
"""
# Moves the finished picture about the layer centre; 4 samples per axis when it gets smaller.
MOVE = """vec4 sk_moved(vec2 p) {{ {fetch} }}
vec4 aurea_main(vec2 uv) {{
    float depth = max(1.0 + p_tz / {view}, 0.02);
    vec2 centre = aurea.layer.xy * 0.5 - aurea.region.xy, s = vec2(p_sx, p_sy) / depth;
    if (abs(s.x) < 1e-4 || abs(s.y) < 1e-4 || p_alpha <= 0.0) return vec4(0.0);
    float a = radians(p_angle), c = cos(a), n = sin(a);
    vec2 d = uv * aurea.region.zw - centre - vec2(p_tx, p_ty) / depth;
    vec2 q = vec2(c * d.x + n * d.y, -n * d.x + c * d.y) / s + centre;
    vec2 ex = vec2(c, -n) / s, ey = vec2(n, c) / s;
    float small = max(length(ex), length(ey));
    int k = small > 1.2 ? min(int(ceil(small)), 4) : 1;
    vec4 sum = vec4(0.0);
    for (int y = 0; y < k; y++) for (int x = 0; x < k; x++) {{
        vec2 o = (vec2(float(x), float(y)) + 0.5) / float(k) - 0.5;
        sum += sk_moved(q + ex * o.x + ey * o.y);
    }}
    return clamp(sum / float(k * k) * clamp(p_alpha, 0.0, 1.0), 0.0, 1.0);
}}
"""
MOVES = [("p_tx", "Script Move X", 0, -40000, 40000), ("p_ty", "Script Move Y", 0, -40000, 40000), ("p_tz", "Script Move Z", 0, -40000, 40000),
         ("p_sx", "Script Scale X", 1, -100, 100), ("p_sy", "Script Scale Y", 1, -100, 100), ("p_angle", "Script Rotation", 0, -360, 360),
         ("p_alpha", "Script Opacity", 1, 0, 1)]


def moves(d):
    s = re.sub(r"//[^\n]*", "", d.get("legacyScript") or "")
    return bool(re.search(r"\.transform\b|\.alpha\b", s)) and not re.search(r"\bel\.text\b", s)


def script_code(items):
    """Runs aureascript.mjs once for every script -> {id: code}."""
    src = {e["d"]["id"]: e["d"]["legacyScript"] for e in items if moves(e["d"])}
    if not src:
        return {}
    r = json.loads(subprocess.run(["node", str(Path(__file__).with_name("aureascript.mjs"))], input=json.dumps(src),
                                  capture_output=True, text=True, check=True).stdout)
    bad = {k: v["issues"] for k, v in r.items() if v["issues"] or v["regex"] or not v["code"]}
    if bad:
        raise SystemExit(f"scripts AureaScript cannot run: {bad}")
    return {k: v["code"] for k, v in r.items()}


def add_motion(g, ps, d, code):
    last = g.passes[-1]["target"] if g.passes else None
    body = MOVE.format(view="max(length(aurea.layer.xy), 1.0)", fetch="vec2 e = step(vec2(0.0), p) * step(p, aurea.region.zw); "
                       + (f"return textureLod({last}, p / aurea.region.zw, 0.0) * e.x * e.y;" if last else "return sk_layer(p) * e.x * e.y;"))
    g.add(body, g.target("moved"), 1, [last])
    vals = []
    for q in d["params"]:
        n, t = q["id"], q["type"]
        own = [p for p in ps.out if p["_q"] == q["shaderId"]]
        if not own:
            v = {"point": lambda x: f"{{ x: {x[0]}, y: {x[1]} }}", "switch": lambda x: "true" if x else "false"}.get(t, lambda x: json.dumps(x))(q["default"])
        elif t == "point":
            v = f"{{ x: q.{own[0]['id']}[0], y: q.{own[0]['id']}[1] }}" if len(own) == 1 else f"{{ x: q.{own[0]['id']}, y: q.{own[1]['id']} }}"
        elif t == "color":
            i = own[0]["id"]
            v = f"{{ a: q.{i}.length > 3 ? q.{i}[3] : 1, r: q.{i}[0], g: q.{i}[1], b: q.{i}[2] }}"
        elif t == "switch":
            v = f"q.{own[0]['id']} ? true : false"
        elif t == "choice" and q.get("optionValues"):
            v = f"{json.dumps(q['optionValues'])}[Math.round(q.{own[0]['id']})]"
        elif len(own) == 1:
            v = f"q.{own[0]['id']}"
        else:
            raise Skip(f"script parameter {t}")
        vals.append(f"{json.dumps(n)}: {v}")
    vel = "env.velocity" in d["legacyScript"]
    if vel:
        for x in ENGINE_PARAMS["amzVelocity"]:
            ps.extra(*x)
    v = [x[0] for x in ENGINE_PARAMS["amzVelocity"]]
    g.files["frame.js"] = FRAME_JS.format(title=ascii_name(d["name"]), am=AM_JS if "AM." in code else "", code=code, params=", ".join(vals),
                                          vx=f"q.{v[0]}" if vel else "0", vy=f"q.{v[1]}" if vel else "0")
    ps.extra("p_clipLength", "Clip Length in Seconds (0 = auto)", 0, 0, 3600)
    ps.ids.add("p_showScript")
    ps.out.append({"id": "p_showScript", "type": "bool", "label": "Show Script Output", "default": False, "_s": "", "_q": "p_showScript"})
    for x in MOVES:
        ps.extra(*x, visible_if={"param": "p_showScript", "equals": True})


def load(tm, maki):
    """Every shader effect, without the exact copies the packs share."""
    root = Path(tm) / "assets/effects"
    idx = json.load(open(root / "index.json"))
    all_tm = [json.load(open(root / f"{k}.json")) for k in idx]
    items, table = [], {d["sourceId"]: d for d in all_tm if d.get("dialect") and d.get("sourceId")}
    maki_all = [d for f in maki for d in json.load(open(f))]
    # Shells: the stage with the picture calls the effect itself, so the file holds no code.
    # The same effect is complete elsewhere: Toji Motion pack, "[Z+]" copy or the "skexnxxs" copy.
    plain = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"^\[[^]]*\]", "", s.lower()))  # noqa: E731

    def shell(d):
        for s in d.get("stages") or []:
            if s.get("nativeEffect"):
                i = s["nativeEffect"]
                i = bytes.fromhex(i).decode() if i.startswith("636f") else i
                if i == d["sourceId"] or i not in table:
                    return i.split(".")[-1]
        return None

    donors = {}
    for d in maki_all:
        if d.get("_src") == "toji-motion":
            donors.setdefault(plain(d["name"]), d)
    for d in all_tm:
        if d.get("dialect") and not shell(d):
            if d["name"].startswith("skexnxxs"):
                donors.setdefault(d["name"][8:].lower(), d)
            elif d["name"].startswith("[Z+]"):
                donors.setdefault(plain(d["name"]), d)

    def push(group, key, d, author, licence):
        extra, code = None, shell(d)
        if code:
            z = donors.get(plain(d["name"])) or donors.get(code.lower())
            if z is None:
                items.append(dict(key=key, group=group, d=d, author=author, licence=licence, folder="", missing=True))
                return
            extra = z["id"]
            d = dict(z, name=d["name"], description=d.get("description") or z.get("description"), id=d["id"])
        elif key == "ultra-motion/cube-skybox":  # the pack's copy lost its rotation and depth and draws nothing
            z = next(x for x in all_tm if x["id"] == "legacy-0a3df59ed6d7")
            extra, d = z["id"], dict(z, id=d["id"], description=d.get("description") or z.get("description"))
        items.append(dict(key=key, group=group, d=d, author=author, licence=licence, donor=extra,
                          folder=f"{key.split('/')[0]}--{slug(key.split('/', 1)[1])}"[:80]))

    for d in all_tm:
        if not d.get("sksl") and not d.get("passes") and not moves(d):
            continue
        g = "tm" if not d.get("dialect") else d["dialect"]
        push(g, f"{'core' if g == 'tm' else g}/{d['id']}", d, d.get("author") or ("AbsentMotion contributors" if g == "tm" else "True Motion"),
             d.get("licence") or ("Apache-2.0" if g == "tm" else "not stated"))
    for d in all_tm:
        if d["id"] in N.SHADERS or d["id"] in N.SCRIPTS:
            if d["id"] in N.SCRIPTS:
                d = dict(d, dialect="native", stages=None, legacyScript=N.SCRIPTS[d["id"]], params=[dict(q, shaderId=q["id"]) for q in d["params"] if q["id"] != "style"])
            items.append(dict(key=f"core/{d['id']}", group="native", d=d, author=d.get("author") or "AbsentMotion contributors",
                              licence=d.get("licence") or "Apache-2.0", folder=f"core--{slug(d['id'])}"))
    have = {d["id"] for d in all_tm if not d.get("dialect")}
    seen = set()
    for d in maki_all:
        if not (d.get("sksl") or d.get("passes")):
            continue
        pack = pack_of(d)
        if pack == "maki" and d["id"] in have:
            continue
        key = f"{'core' if pack == 'maki' else pack}/{d['id']}"
        if key in seen:
            continue
        seen.add(key)
        push(pack, key, d, d.get("author") or "Maki Motion", d.get("licence") or "not stated")
    return items, table


def pack_of(d):
    p = d.get("plugin") if isinstance(d.get("plugin"), str) else ""
    s = str(d.get("_src") or p or "")
    for k in ("toji-motion", "ultra-motion", "studio-fx", "compositor-fx", "classic-fx", "nova-151", "maki-classics"):
        if k in s:
            return k
    return "maki"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tm", required=True)
    ap.add_argument("--maki", nargs="+", required=True)
    ap.add_argument("--assets", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--only")
    ap.add_argument("--engine", help="effects.cpp of the engine, for the SkSL of Volumetric Clouds")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    items, table = load(a.tm, a.maki)
    code = script_code([e for e in items if not e.get("missing")])
    for e in items:
        e["script"] = code.get(e["d"]["id"])
        if e["key"] == "core/volumetricclouds":
            e["clouds"] = re.search(r'kVolumetricClouds = R"\((.*?)\n\)"', open(a.engine).read(), re.S).group(1)

    def image_files(name):
        for r in a.assets + [f"{a.tm}/assets"]:
            hit = next(Path(r).rglob(name), None)
            if hit:
                return hit.read_bytes()
        return None

    rep, ids = {"ported": [], "skipped": []}, set()
    for e in items:
        if a.only and a.only not in e["key"] and a.only.lower() not in e["d"]["name"].lower():
            continue
        if e.get("missing"):
            rep["skipped"].append([e["key"], e["d"]["name"], "the app holds no shader code for it"])
            continue
        pack, name = e["key"].split("/", 1)
        pid = f"community.{'absentmotion' if pack == 'core' else pack}.{slug(name)}"[:64].strip("-.")
        k = 2
        while pid in ids:
            pid = f"{pid[:60]}-{k}"
            k += 1
        ids.add(pid)
        try:
            write(e, table, out, image_files, pid)
            rep["ported"].append([e["key"], e["d"]["name"], pid, e["folder"], e.get("donor")])
        except Skip as x:
            rep["skipped"].append([e["key"], e["d"]["name"], str(x)])
        except (KeyError, ValueError, IndexError, StopIteration, struct.error) as x:
            rep["skipped"].append([e["key"], e["d"]["name"], f"{type(x).__name__}: {x}"])
    json.dump(rep, open(a.report, "w"), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in rep.items()})


if __name__ == "__main__":
    main()
