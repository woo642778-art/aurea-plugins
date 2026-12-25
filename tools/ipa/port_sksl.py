#!/usr/bin/env python3
"""Port openly licensed SkSL effects from the Maki Motion / True Motion IPAs to
AUREA plugins.

Only sources that carry an explicit open licence are read:
  * AbsentMotion core effects                      Apache-2.0
  * Studio FX, Compositor FX, Classic FX packs     CC BY 4.0
  * Toji Motion pack                               GPL-3.0
Effects whose own notices reserve the authors' rights or give no licence
(AfterMotionZ+/legacy data, Maki Classics, Nova 151, Ultra Motion) are never read.

usage: port_sksl.py --maki MakiMotion.app --tm AbsentMotion.app
                    --names names.json --out OUTDIR --report report.json
"""
import argparse
import base64
import glob
import json
import re
import shutil
import struct
import zipfile
from pathlib import Path

PACKS = {
    "core": ("AbsentMotion", "AbsentMotion contributors", "Apache-2.0"),
    "studio-fx": ("Studio FX", "AbsentMotion team (Studio FX)", "CC BY 4.0"),
    "compositor-fx": ("Compositor FX", "AbsentMotion team (Compositor FX)", "CC BY 4.0"),
    "classic-fx": ("Classic FX", "AbsentMotion team (Classic FX)", "CC BY 4.0"),
    "toji-motion": ("Toji Motion", "Toji Motion and Tanryu, collected by anxyis", "GPL-3.0"),
}
# Engine-provided inputs a plugin cannot reproduce.
UNSUPPORTED = {
    "beat", "beatTime", "beatIndex", "duration", "thresholds", "paletteSize",
    "paletteSpread", "swatches", "glyphs", "visible", "glyphCell", "glyphCount",
    "glyphColumns", "cycles", "colorLut", "grid", "domainMin", "domainMax", "wide", "wider",
    "below", "bright", "extent", "cropped",
}
# Bundled textures named after another app's own assets: provenance unclear, not copied.
SKIP_IDS = {"core/bumpmap2": "bundled textures come from another app (provenance unclear)"}

TYPES = {
    "float2": "vec2", "float3": "vec3", "float4": "vec4", "half": "float", "half2": "vec2",
    "half3": "vec3", "half4": "vec4", "int2": "ivec2", "int3": "ivec3", "int4": "ivec4",
    "bool2": "bvec2", "bool3": "bvec3", "bool4": "bvec4", "float2x2": "mat2", "float3x3": "mat3",
    "float4x4": "mat4", "half2x2": "mat2", "half3x3": "mat3", "half4x4": "mat4", "short": "int",
}
GLSL_RESERVED = set("""active asm atomic_uint attribute buffer cast centroid class coherent common
double dvec2 dvec3 dvec4 enum extern external filter fixed flat fvec2 fvec3 fvec4 goto
highp hvec2 hvec3 hvec4 image1D image2D image3D input interface invariant isampler2D layout long
lowp mediump namespace noinline noperspective output packed partition patch precise precision
public readonly resource restrict sample sampler sampler1D sampler2D sampler3D shared sizeof
smooth static subroutine superp template texture texture2D this typedef uint union unsigned
using uvec2 uvec3 uvec4 varying volatile writeonly""".split())
TOKEN = re.compile(r"//[^\n]*|/\*.*?\*/|[A-Za-z_]\w*|\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|\d+(?:[eE][-+]?\d+)?|\s+|.", re.S)


class Skip(Exception):
    pass


def png_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data):
            marker, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + length
    raise Skip("texture is not PNG/JPEG")


def num(x):
    x = float(x)
    return repr(round(x, 6)) if x != int(x) else f"{int(x)}.0"


def clean(v):
    v = float(v)
    return int(v) if v == int(v) else round(v, 6)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def hexcolor(v):
    """Source colours are #RRGGBB or Android style #AARRGGBB."""
    v = v.lstrip("#")
    if len(v) == 8:
        a, rgb = v[:2], v[2:]
        return "#" + rgb.upper() + ("" if a.lower() == "ff" else a.upper())
    return "#" + v.upper()


def convert_source(src, samplers):
    """SkSL text -> GLSL body. Returns (uniform decls {name: type}, glsl)."""
    uniforms = {}

    def decl(m):
        for n in m.group(2).split(","):
            uniforms[n.strip().split("[")[0]] = m.group(1)
        return ""

    src = re.sub(r"^\s*#version[^\n]*\n", "", src)
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"(?:layout\s*\(\s*color\s*\)\s*)?\buniform\s+(\w+)\s+([^;]+);", decl, src)
    src = re.sub(r"\b(\w+)\s*\.\s*eval\s*\(", lambda m: f"sk_{m.group(1)}(", src)
    out = []
    prev = ""
    for t in TOKEN.findall(src):
        if re.match(r"[A-Za-z_]", t) and prev != ".":
            if t == "main":
                t = "sk_main"
            elif t in TYPES:
                t = TYPES[t]
            elif t in GLSL_RESERVED:
                t = t + "_k"
            elif t == "saturate":
                t = "sk_saturate"
            elif t == "unpremul":
                t = "aurea_unpremultiply"
            elif "__" in t:
                t = t.replace("__", "_u_")
        elif prev == "." and t in GLSL_RESERVED:
            t = t + "_k"
        if t.strip():
            prev = t
        out.append(t)
    return uniforms, safe_builtins(zero_init("".join(out)))


def zero_init(body):
    """SkSL starts variables at zero; GLSL leaves them undefined."""
    structs = []

    def hide(m):
        structs.append(m.group(0))
        return f"@@{len(structs) - 1}@@"

    body = re.sub(r"\bstruct\s+\w+\s*\{.*?\}\s*;", hide, body, flags=re.S)

    def fix(m):
        t, names = m.group(2), m.group(3)
        parts, depth, cur = [], 0, ""
        for c in names:
            depth += (c in "([") - (c in ")]")
            if c == "," and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += c
        parts.append(cur)
        zero = {"float": "0.0", "int": "0", "bool": "false"}.get(t, f"{t}(0)")
        if any(set("[(") & set(x.split("=")[0]) for x in parts):
            return m.group(0)
        return m.group(1) + t + " " + ",".join(x if "=" in x else f"{x.rstrip()} = {zero}" for x in parts) + ";"

    body = re.sub(r"(^|[;{}\n]\s*)(float|int|bool|vec[234]|ivec[234]|mat[234])\s+([A-Za-z_][^;{}]*);", fix, body)
    return re.sub(r"@@(\d+)@@", lambda m: structs[int(m.group(1))], body)


def safe_builtins(body):
    """Edge cases GLSL leaves undefined but the effects rely on."""
    head = ""
    if re.search(r"\bsmoothstep\s*\(", body):
        body = re.sub(r"\bsmoothstep\s*\(", "sk_smoothstep(", body)
        for v in ("float", "vec2", "vec3", "vec4"):
            for e in dict.fromkeys(("float", v)):
                head += (f"{v} sk_smoothstep({e} a, {e} b, {v} x) {{ {e} d = b - a; "
                         f"{v} t = clamp((x - a) / (d + {e}(equal({e if e != 'float' else 'vec2'}(d), "
                         f"{e if e != 'float' else 'vec2'}(0.0)){'' if e != 'float' else '.x'}) * 1e-7), 0.0, 1.0); "
                         f"return t * t * (3.0 - 2.0 * t); }}\n")
    if re.search(r"\bpow\s*\(", body):
        body = re.sub(r"\bpow\s*\(", "sk_pow(", body)
        head += ("float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }\n"
                 "vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }\n"
                 "vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }\n"
                 "vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }\n")
    # Rounding can push these just outside their domain. Skia still returns a number there, a GPU returns NaN.
    for f, e in (("asin", "clamp(x, -1.0, 1.0)"), ("acos", "clamp(x, -1.0, 1.0)"), ("log", "MAX"), ("log2", "MAX")):
        if re.search(rf"\b{f}\s*\(", body):
            body = re.sub(rf"\b{f}\s*\(", f"sk_{f}(", body)
            for v in ("float", "vec2", "vec3", "vec4"):
                x = e.replace("MAX", "x > 0.0 ? x : 1e-7" if v == "float" else f"mix(vec{v[3]}(1e-7), x, greaterThan(x, vec{v[3]}(0.0)))" if v != "float" else "")
                head += f"{v} sk_{f}({v} x) {{ return {f}({x}); }}\n"
    return head + body


def rename(n):
    return n + "_k" if n in GLSL_RESERVED else n.replace("__", "_u_")


def build_params(d, used):
    """-> manifest params, GLSL assignment lines per source uniform name."""
    params, assign, ids = [], {}, set()

    def pid(base):
        base = re.sub(r"_+", "_", re.sub(r"\W", "", base))[:24].strip("_")
        name, k = f"p_{base}", 2
        while name in ids:
            name, k = f"p_{base}{k}", k + 1
        ids.add(name)
        return name

    for q in d["params"]:
        name, t = q["id"], q["type"]
        if name not in used or q.get("hidden"):
            # Constant for hidden/unused controls, so behaviour stays the default.
            if name in used:
                v = q["default"]
                if t in ("float", "angle", "choice"):
                    assign[name] = num(v)
                elif t == "switch":
                    assign[name] = "1.0" if v else "0.0"
                elif t == "point":
                    assign[name] = f"vec2({num(v[0])}, {num(v[1])})"
                else:
                    raise Skip(f"hidden {t} parameter {name}")
            continue
        label = (q.get("label") or name)[:48]
        if t in ("float", "angle"):
            i, dv = pid(name), clean(q["default"])
            if t == "angle":
                lo, hi = q.get("min", -360), q.get("max", 360)
            else:
                lo, hi = q.get("min", 0), q.get("max", max(1, dv))
            lo, hi = min(clean(lo), dv), max(clean(hi), dv)
            if hi <= lo:
                hi = lo + 1
            params.append({"id": i, "type": t, "label": label, "default": dv, "min": lo, "max": hi})
            assign[name] = f"degrees({i})" if t == "angle" else i
        elif t == "switch":
            i = pid(name)
            params.append({"id": i, "type": "bool", "label": label, "default": bool(q["default"])})
            assign[name] = i
        elif t == "choice":
            i = pid(name)
            opts = [str(o if not isinstance(o, dict) else o.get("label", o.get("name", "?")))[:48] or "-"
                    for o in q["options"]]
            params.append({"id": i, "type": "enum", "label": label, "default": int(q["default"]),
                           "options": opts})
            assign[name] = i
        elif t == "color":
            i = pid(name)
            params.append({"id": i, "type": "color", "label": label, "default": hexcolor(q["default"])})
            assign[name] = i
        elif t == "point":
            dv = [clean(x) for x in q["default"]]
            lo, hi = q.get("min", -1), q.get("max", 2)
            position = (not q.get("pixels") and lo >= -1 and hi <= 2 and (q.get("reach") or dv not in ([0, 0], [1, 1])))
            if position:
                i = pid(name)
                params.append({"id": i, "type": "point", "label": label, "default": dv})
                assign[name] = i
            else:
                lo = lo if isinstance(lo, (int, float)) else min(lo)
                hi = hi if isinstance(hi, (int, float)) else max(hi)
                ix, iy = pid(name + "X"), pid(name + "Y")
                for i, ax, v in ((ix, "X", dv[0]), (iy, "Y", dv[1])):
                    params.append({"id": i, "type": "float", "label": f"{label[:46]} {ax}", "default": v,
                                   "min": min(clean(lo), v), "max": max(clean(hi), v)})
                assign[name] = f"vec2({ix}, {iy})"
        else:
            raise Skip(f"parameter type {t}")
    return params, assign


HEADER = """// {name} - ported to AUREA GLSL from SkSL.
// Source: {author}. Licence: {licence}. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) {{ return clamp(x, 0.0, 1.0); }}
vec2 sk_saturate(vec2 x) {{ return clamp(x, 0.0, 1.0); }}
vec3 sk_saturate(vec3 x) {{ return clamp(x, 0.0, 1.0); }}
vec4 sk_saturate(vec4 x) {{ return clamp(x, 0.0, 1.0); }}
vec4 sk_layer(vec2 p) {{
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}}
"""

BUILTINS = {
    "size": ("vec2", "aurea.region.zw"),
    "screen": ("vec4", "vec4(-aurea.region.xy, aurea.layer.xy)"),
    "time": ("float", "aurea.time.x"),
    "layer": ("vec2", "aurea.layer.xy"),
    "fromLayer": ("mat3", "mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0)"),
    "toLayer": ("mat3", "mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0)"),
    "orient": ("mat3", "mat3(1.0)"),
    "pixel": ("float", "1.0"),
    "sourceInset": ("float", "0.0"),
}


def glsl_type(t):
    return TYPES.get(t, t)


def make_pass(d, meta, src, inputs, tex, last, guard=None, feedback=None):
    """inputs: shader uniform -> AUREA sampler for earlier targets."""
    uniforms, body = convert_source(src, inputs)
    out = [HEADER.format(**meta)]
    setup = []
    for n, t in uniforms.items():
        g = rename(n)
        if t == "shader":
            if n in inputs:
                out.append(f"vec4 sk_{n}(vec2 p) {{ return textureLod({inputs[n]}, p / aurea.region.zw, 0.0); }}")
            elif n in tex:
                w, h = tex[n][1]
                out.append(f"vec4 sk_{n}(vec2 p) {{ vec4 c = textureLod(getFile({tex[n][0]}), p / vec2({w}.0, {h}.0), 0.0);"
                           " return vec4(c.rgb * c.a, c.a); }")
            elif n == "image":
                if feedback:
                    out.append(f"vec4 sk_image(vec2 p) {{ return textureLod({feedback}, p / aurea.region.zw, 0.0); }}")
                else:
                    out.append("vec4 sk_image(vec2 p) { return sk_layer(p); }")
            elif n == "backdrop":
                out.append("vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0);"
                           " vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }")
            else:
                raise Skip(f"engine input '{n}'")
            continue
        if n in UNSUPPORTED and n not in meta["assign"]:
            raise Skip(f"engine input '{n}'")
        if n in meta["assign"]:
            gt, val = glsl_type(t), meta["assign"][n]
            ptype = next(q["type"] for q in d["params"] if q["id"] == n)
            if gt == "int":
                val = f"int(floor({val} + 0.5))"
            elif gt == "bool":
                val = f"({val} > 0.5)"
            elif gt == "vec3" and ptype == "color":
                val = f"{val}.rgb"
            elif gt == "vec2" and ptype != "point":
                raise Skip(f"type mismatch on {n}")
        elif n in BUILTINS:
            gt, val = BUILTINS[n]
        else:
            raise Skip(f"unknown uniform {t} {n}")
        out.append(f"{gt} {g};")
        setup.append(f"    {g} = {val};")
    out.append(body.strip())
    m = re.search(r"\b(vec4|vec3)\s+sk_main\s*\(\s*(?:in\s+)?vec2\s+\w+\s*\)", body)
    if not m:
        raise Skip("unexpected main signature")
    out.append("\nvec4 aurea_main(vec2 uv) {")
    out += setup
    out.append("    vec2 sk_coord = uv * aurea.region.zw;")
    if guard:
        passthrough = f"textureLod({feedback}, uv, 0.0)" if feedback else "sk_layer(sk_coord)"
        out.append(f"    vec4 r = ({guard}) ? sk_main(sk_coord) : {passthrough};")
    else:
        out.append("    vec4 r = sk_main(sk_coord);")
    if last:
        out.append("    r.a = clamp(r.a, 0.0, 1.0);")
        out.append("    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);")
    else:
        out.append("    return clamp(r, 0.0, 1.0);")
    out.append("}\n")
    return "\n".join(out), uniforms


def blur_pass(axis, source, radius):
    fetch = "sk_layer(p)" if source is None else f"textureLod({source}, p / aurea.region.zw, 0.0)"
    return f"""
vec4 sk_fetch(vec2 p) {{ return {fetch}; }}
vec4 aurea_main(vec2 uv) {{
    vec2 c = uv * aurea.region.zw;
    float sigma = max({radius}, 0.0) * min(aurea.layer.x, aurea.layer.y) * 0.05;
    if (sigma < 0.3) return sk_fetch(c);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    for (int i = -16; i <= 16; i++) {{
        float t = float(i) / 16.0 * 2.6;
        float w = exp(-0.5 * t * t);
        vec2 p = c + {axis} * t * sigma;
        sum += sk_fetch(clamp(p, vec2(0.5), aurea.region.zw - 0.5)) * w;
        weight += w;
    }}
    return sum / weight;
}}
"""


def gauss_pass(axis, source, radius):
    """The engine's `blurred` input: a Gaussian with sigma = blur / 3 pixels (the
    effects invert it with `blur / 3 * log(b / (1 - b)) / 1.702`)."""
    fetch = "sk_layer(p)" if source is None else f"textureLod({source}, p / aurea.region.zw, 0.0)"
    return f"""
vec4 sk_fetch(vec2 p) {{ return {fetch}; }}
vec4 aurea_main(vec2 uv) {{
    vec2 c = uv * aurea.region.zw;
    float sigma = max({radius}, 0.0) / 3.0;
    if (sigma < 0.05) return sk_fetch(c);
    int n = int(clamp(ceil(sigma * 3.0), 1.0, 40.0));
    float spacing = max(sigma * 3.0 / float(n), 1.0);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    for (int i = -n; i <= n; i++) {{
        float o = float(i) * spacing;
        float w = exp(-0.5 * o * o / (sigma * sigma));
        sum += sk_fetch(c + {axis} * o) * w;
        weight += w;
    }}
    return sum / weight;
}}
"""


def port(pack, d, out, title, asset_dirs):
    group, author, licence = PACKS[pack]
    key = f"{pack}/{d['id']}"
    if key in SKIP_IDS:
        raise Skip(SKIP_IDS[key])
    if not (d.get("sksl") or d.get("passes")):
        raise Skip("native engine feature, no shader source")
    sources = [x for x in d.get("passes", [])]
    if d.get("sksl"):
        sources.append({"sksl": d["sksl"]})
    alltext = "\n".join(x.get("sksl", "") for x in sources)
    declared = {n.strip().split("[")[0] for m in re.finditer(r"\buniform\s+\w+\s+([^;]+);", alltext)
                for n in m.group(1).split(",")}
    used = declared | {x["blur"] for x in sources if isinstance(x.get("blur"), str)} \
        | {x["when"]["param"] for x in sources if "when" in x}
    if d.get("repeat"):
        used.add(d["repeat"])
    params, assign = build_params(d, used)
    if "backdrop" in declared:
        params.append({"id": "p_backdrop", "type": "layerImage", "label": "Backdrop Layer"})
    meta = {"name": d["name"].replace("\n", " "), "author": author, "licence": licence, "assign": assign}

    files, textures, tex = {}, {}, {}
    for k, v in (d.get("images") or {}).items():
        if k not in declared:
            continue
        data = None
        if v.endswith((".png", ".jpg", ".webp")):
            for a in asset_dirs:
                hits = glob.glob(f"{a}/**/{v}", recursive=True)
                if hits:
                    data = Path(hits[0]).read_bytes()
                    break
        else:
            data = base64.b64decode(v)
        if data is None:
            raise Skip(f"texture {v} missing")
        ext = "png" if data[:4] == b"\x89PNG" else "jpg"
        tname = f"tx_{rename(k)}"
        files[f"textures/{tname}.{ext}"] = data
        textures[tname] = {"file": f"textures/{tname}.{ext}", "colorSpace": "data"}
        tex[k] = (tname, png_size(data))
    if len(textures) > 8:
        raise Skip("more than 8 textures")

    rounds, rp = 1, None
    if d.get("repeat"):
        q = next(q for q in d["params"] if q["id"] == d["repeat"])
        per = sum(2 if "blur" in x else 1 for x in sources)
        rounds = min(int(q["max"]), max(1, 32 // per))
        rp = assign[d["repeat"]]
        for p in params:
            if p["id"] == rp:
                p["max"] = rounds
                p["default"] = min(p["default"], rounds)
    passes, feedback = [], None

    def add(code, target, scale, inputs):
        fn = f"pass{len(passes) + 1}.frag"
        files[fn] = code
        e = {"shader": fn}
        if target:
            e["target"] = target
        if scale and scale != 1:
            e["scale"] = max(0.125, round(1 / scale, 4))
        ins = {s: s for s in inputs if s}
        if ins:
            e["inputs"] = ins
        passes.append(e)

    needs_blur = re.search(r"\buniform\s+shader\s+blurred\b", alltext)
    if needs_blur and (rounds > 1 or "blur" not in assign):
        raise Skip("engine input 'blurred' without a blur control")
    for r in range(rounds):
        targets = {}
        if needs_blur:
            h = HEADER.format(**meta)
            add(h + gauss_pass("vec2(1.0, 0.0)", None, assign["blur"]), "blurredh", 1, [])
            add(h + gauss_pass("vec2(0.0, 1.0)", "blurredh", assign["blur"]), "blurredv", 1, ["blurredh"])
            targets["blurred"] = "blurredv"
        for k, x in enumerate(sources):
            last = r == rounds - 1 and k == len(sources) - 1
            is_main = k == len(sources) - 1
            tgt = None if last else (f"fb{r}" if is_main else f"t{r}_{rename(x['target'])}")
            if "blur" in x:
                radius = assign[x["blur"]] if isinstance(x["blur"], str) else num(x["blur"])
                h = HEADER.format(**meta)
                add(h + blur_pass("vec2(1.0, 0.0)", feedback, radius), tgt + "h", 2, [feedback])
                add(h + blur_pass("vec2(0.0, 1.0)", tgt + "h", radius), tgt, 2, [tgt + "h"])
                targets[x["target"]] = tgt
                continue
            guard = None
            if rounds > 1 and r > 0 and is_main:
                guard = f"{rp} >= {num(r + 0.5)}"
            code, uni = make_pass(d, meta, x["sksl"], targets, tex, last, guard, feedback)
            ins = [targets[n] for n, t in uni.items() if t == "shader" and n in targets]
            if feedback:
                ins.append(feedback)
            add(code, tgt, x.get("downsample"), dict.fromkeys(ins))
            if not is_main:
                targets[x["target"]] = tgt
            else:
                feedback = tgt
    if len(passes) > 32:
        raise Skip("more than 32 passes")
    # A pass must not list an input it cannot see.
    slots = sum({"layerImage": 1}.get(p["type"], 1) for p in params)
    if slots > 252:
        raise Skip("too many parameters")

    reach = 0
    cat = (d.get("category") or "other")
    if cat in ("blur", "glow", "light", "shadow", "stroke") or re.search(r"\bglow|shadow|blur|streak|ray", d["name"], re.I):
        reach = 160
    # Defaults first so the panel starts from the original look.
    default_set = {p["id"]: p["default"] for p in params if "default" in p}
    pid = f"community.{ {'core': 'absentmotion'}.get(pack, pack) }.{slug(d['id'])}"[:64].strip("-.")
    note = f" Port of an open-source effect by {author}, licence {licence}. Not affiliated with the authors."
    base = (d.get("description") or d["name"]).strip()
    base = base[:max(40, 505 - len(note))]
    man = {
        "aureaPlugin": 3.1, "id": pid, "version": "1.0.0", "author": author[:128],
        "name": {"en": title[:64], "pt-BR": title[:64]},
        "description": {"en": base + note, "pt-BR": base + note},
        "category": f"{group} {cat.replace('-', ' ').title()}"[:32].strip(), "kind": "shader", "colorSpace": "srgb",
        "params": params, "passes": passes,
    }
    if default_set:
        man["presets"] = [{"id": "default", "name": "Default", "set": default_set}]
    if textures:
        man["textures"] = textures
    if reach:
        man["margin"] = reach
    dst = out / f"{pack}--{slug(d['id'])}"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for n, c in files.items():
        (dst / n).parent.mkdir(exist_ok=True)
        (dst / n).write_bytes(c if isinstance(c, bytes) else c.encode())
    (dst / "NOTICE.txt").write_text(
        f"{d['name']}\nAuthor: {author}\nLicence: {licence}\nOriginal id: {key}\n"
        "Changes: converted from SkSL to AUREA GLSL; controls mapped to AUREA parameter types.\n")
    (dst / "plugin.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
    return dst.name, pid


def load(maki, tm):
    items, seen = [], set()
    for app in (tm, maki):
        for f in sorted(glob.glob(f"{app}/assets/effects/*.json")):
            d = json.load(open(f))
            if isinstance(d, dict) and "params" in d and not d.get("dialect") and d["id"] not in seen:
                seen.add(d["id"])
                items.append(("core", d))
    for p in ("studio-fx", "compositor-fx", "classic-fx", "toji-motion"):
        z = zipfile.ZipFile(f"{maki}/assets/effects/bundled/{p}.abmfx")
        for n in sorted(z.namelist()):
            if n.endswith(".json"):
                d = json.loads(z.read(n))
                if isinstance(d, dict) and "params" in d:
                    if d.get("licence") != PACKS[p][2]:
                        raise SystemExit(f"{p}/{d['id']}: licence {d.get('licence')!r} is not the expected one")
                    items.append((p, d))
    return items


def norm(s):
    s = re.sub(r"^(AM|S_|BCC\+?|CC|AE|TM|Premiere|Resolve)[\s_]*", "", s)
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main():
    ap = argparse.ArgumentParser()
    for a in ("--maki", "--tm", "--names", "--out", "--report"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    have = json.load(open(a.names))
    taken = {norm(n) for n in have} | {re.sub(r"[^a-z0-9]", "", n.lower()) for n in have}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = {"ported": [], "duplicate": [], "skipped": []}
    assets = [f"{a.tm}/assets/effects", f"{a.maki}/assets/effects"]
    for pack, d in load(a.maki, a.tm):
        key = f"{pack}/{d['id']}"
        n = norm(d["name"])
        if n in taken:
            rep["duplicate"].append([key, d["name"]])
            continue
        try:
            folder, pid = port(pack, d, out, d["name"].strip(), assets)
            taken.add(n)
            rep["ported"].append([key, d["name"], pid, folder])
        except Skip as e:
            rep["skipped"].append([key, d["name"], str(e)])
    json.dump(rep, open(a.report, "w"), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in rep.items()})


if __name__ == "__main__":
    main()
