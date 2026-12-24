#!/usr/bin/env python3
"""Turn one AUREA shader plugin (plugin.json + pass*.frag) into a Maki Motion
effect (JSON with SkSL).

AUREA passes work on linear, premultiplied RGB in uv space. Maki passes work on
sRGB, premultiplied RGB in pixel space and store targets with 8 bits per channel.
The converter keeps the plugin's own maths and only changes the frame around it:
colours are linearised on read, encoded on write, and samplers become functions.
Functions, samplers and controls the shader never reaches are dropped.
"""
import json
import re
import subprocess
from pathlib import Path

TOKEN = re.compile(r"[A-Za-z_]\w*|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?[fFuU]?|\+\+|--|&&|\|\||\^\^|<<|>>|[-+*/%<>=!&|^]=|\s+|.", re.S)
WORD = re.compile(r"[A-Za-z_]\w*$")
MAX_STAGES = 9   # the app takes at most 8 passes plus the final shader

ENGINE = set("""image size time screen layer fromLayer toLayer orient pixel backdrop blurred blur beat beatTime
beatIndex duration cycles frequency thresholds paletteSize paletteSpread swatches glyphs glyphCount glyphColumns
glyphCell visible sourceInset decay beats cropped colorLut coord grid extent below bright""".split())
SKSL = set("""main half half2 half3 half4 float2 float3 float4 int2 int3 int4 bool2 bool3 bool4 short short2 short3 short4
half2x2 half3x3 half4x4 float2x2 float3x3 float4x4 shader colorFilter blender uniform layout color sample saturate
unpremul toLinearSrgb fromLinearSrgb inline noinline fixed texture sampler input output var let fn enum static class
template this public private protected namespace using typedef union goto asm volatile extern interface sizeof cast
abs sign floor ceil fract mod min max clamp mix step smoothstep length distance dot cross normalize faceforward reflect
refract matrixCompMult inverse lessThan lessThanEqual greaterThan greaterThanEqual equal notEqual any all not radians
degrees sin cos tan asin acos atan pow exp log exp2 log2 sqrt inversesqrt round trunc tanh sinh cosh transpose""".split())

POLY = {
    "round": "".join(f"{t} x_round({t} x) {{ return floor(x + 0.5); }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "trunc": "".join(f"{t} x_trunc({t} x) {{ return sign(x) * floor(abs(x)); }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "tanh": "".join(f"{t} x_tanh({t} x) {{ {t} e = exp(clamp(2.0 * x, -40.0, 40.0)); return (e - 1.0) / (e + 1.0); }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "sinh": "float x_sinh(float x) { return 0.5 * (exp(x) - exp(-x)); }\n",
    "cosh": "float x_cosh(float x) { return 0.5 * (exp(x) + exp(-x)); }\n",
    "isnan": "bool x_isnan(float x) { return !(x <= 0.0 || x >= 0.0); }\n",
    "isinf": "bool x_isinf(float x) { return abs(x) > 1e37; }\n",
    "fma": "".join(f"{t} x_fma({t} a, {t} b, {t} c) {{ return a * b + c; }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "transpose": "mat2 x_transpose(mat2 m) { return mat2(m[0].x, m[1].x, m[0].y, m[1].y); }\n"
                 "mat3 x_transpose(mat3 m) { return mat3(m[0].x, m[1].x, m[2].x, m[0].y, m[1].y, m[2].y, m[0].z, m[1].z, m[2].z); }\n",
    # atan(0, 0) is undefined and a huge negative exponent overflows in Skia's own fast paths.
    "atan": "float x_atan(float a) { return atan(a); }\nfloat x_atan(float y, float x) { return atan(y, abs(x) + abs(y) > 0.0 ? x : 1.0); }\n"
            "vec2 x_atan(vec2 a) { return atan(a); }\n",
    # pow() of a negative base is undefined; the sources use pow(x, 2.0) as a square.
    "pow": "".join(f"{t} x_pow({t} x, {t} y) {{ return pow(abs(x), y); }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "exp": "".join(f"{t} x_exp({t} x) {{ return exp(max(x, {t}(-90.0))); }}\n" for t in ("float", "vec2", "vec3", "vec4")),
    "shr": "int x_shr(int a, int n) { return int(floor(float(a) / exp2(float(n)))); }\n",
    "shl": "int x_shl(int a, int n) { return int(float(a) * exp2(float(n)) + 0.5); }\n",
    **{n: f"int x_{n}(int a, int b) {{ int r = 0; int k = 1; for (int i = 0; i < 24; ++i) {{ int x = a - (a / 2) * 2; int y = b - (b / 2) * 2; "
          f"if ({c}) r += k; a /= 2; b /= 2; k *= 2; }} return r; }}\n" for n, c in (("and", "x + y == 2"), ("or", "x + y > 0"), ("xor", "x != y"))},
    "imod": "int x_imod(int a, int b) { return a - (a / b) * b; }\n",
    "min": "int x_min(int a, int b) { return a < b ? a : b; }\n" "ivec2 x_min(ivec2 a, ivec2 b) { return ivec2(min(vec2(a), vec2(b))); }\n",
    "max": "int x_max(int a, int b) { return a > b ? a : b; }\n" "ivec2 x_max(ivec2 a, ivec2 b) { return ivec2(max(vec2(a), vec2(b))); }\n",
    "clamp": "int x_clamp(int a, int b, int c) { return a < b ? b : a > c ? c : a; }\n" "ivec2 x_clamp(ivec2 a, ivec2 b, ivec2 c) { return ivec2(clamp(vec2(a), vec2(b), vec2(c))); }\n",
    "abs": "int x_abs(int a) { return a < 0 ? -a : a; }\n",
}
AUREA = {
    "aurea_luma": "float aurea_luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }",
    "aurea_unpremultiply": "vec4 aurea_unpremultiply(vec4 c) { return c.a > 1e-5 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }",
    "aurea_premultiply": "vec4 aurea_premultiply(vec4 c) { return vec4(c.rgb * c.a, c.a); }",
    "aurea_srgb_to_linear": "float aurea_srgb_to_linear(float c) { return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4); }\n"
        "vec3 aurea_srgb_to_linear(vec3 c) { return vec3(aurea_srgb_to_linear(c.r), aurea_srgb_to_linear(c.g), aurea_srgb_to_linear(c.b)); }",
    "aurea_linear_to_srgb": "float aurea_linear_to_srgb(float c) { c = max(c, 0.0); return c <= 0.0031308 ? c * 12.92 : 1.055 * pow(c, 1.0 / 2.4) - 0.055; }\n"
        "vec3 aurea_linear_to_srgb(vec3 c) { return vec3(aurea_linear_to_srgb(c.r), aurea_linear_to_srgb(c.g), aurea_linear_to_srgb(c.b)); }",
    "aurea_hash": "float aurea_hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }",
    "aurea_hash2": "vec2 aurea_hash2(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }",
    "aurea_noise": "float aurea_noise(vec2 p) { vec2 i = floor(p); vec2 f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);\n"
        " float a = aurea_hash(i); float b = aurea_hash(i + vec2(1.0, 0.0)); float c = aurea_hash(i + vec2(0.0, 1.0)); float d = aurea_hash(i + vec2(1.0, 1.0));\n"
        " return mix(mix(a, b, u.x), mix(c, d, u.x), u.y); }",
    "aurea_fbm": "float aurea_fbm(vec2 p, int octaves) { float sum = 0.0; float amp = 0.5; float norm = 0.0;\n"
        " for (int k = 0; k < 8; ++k) { if (k >= octaves) break; sum += amp * aurea_noise(p); norm += amp; p = p * 2.03 + vec2(17.1, 9.7); amp *= 0.5; }\n"
        " return norm > 0.0 ? sum / norm : 0.0; }",
    "aurea_px_to_uv": "vec2 aurea_px_to_uv(vec2 px) { return px / A_region.zw; }",
    "aurea_uv_to_px": "vec2 aurea_uv_to_px(vec2 uv) { return uv * A_region.zw; }",
    "aurea_layer_uv": "vec2 aurea_layer_uv(vec2 uv) { return (A_region.xy + uv * A_region.zw) / max(A_layer.xy, vec2(1.0)); }",
    "aurea_uv_from_layer": "vec2 aurea_uv_from_layer(vec2 l) { return (l * A_layer.xy - A_region.xy) / max(A_region.zw, vec2(1e-6)); }",
}
CONSTS = {"AUREA_PI": "3.14159265358979"}
# Extra matte and background slots appended to most suites. The app offers one second
# picture (what lies behind the layer), so these never have a source to read.
NO_LAYER = re.compile(r"^(v3|ext|sm3|x[A-Z]|fin[A-Z])")


class Skip(Exception):
    pass


def tok(s):
    return TOKEN.findall(s)


def strip_ws(t):
    """Drop layout, keep a space only where two words or signs would touch."""
    out, prev = [], ""
    for x in t:
        if x.isspace():
            continue
        if prev and ((re.match(r"[\w.]", x) and re.search(r"[\w.]$", prev)) or (x[0] in "+-" and prev[-1] == x[0])
                     or (x in ("/", "*") and prev[-1] == "/")):
            if not (x == "." or prev == "." or (x[0] == "." and not x[1:2].isdigit())):
                out.append(" ")
        out.append(x)
        prev = x
    return "".join(out)


def close(t, i, a="(", b=")"):
    d = 0
    for k in range(i, len(t)):
        if t[k] == a:
            d += 1
        elif t[k] == b:
            d -= 1
            if d == 0:
                return k
    raise Skip("unbalanced source")


def args_of(t, i):
    """t[i] is '(' -> (list of argument token lists, index of ')')."""
    e = close(t, i)
    out, cur, d = [], [], 0
    for x in t[i + 1:e]:
        d += (x in "([{") - (x in ")]}") if len(x) == 1 else 0
        if x == "," and d == 0:
            out.append(cur)
            cur = []
        else:
            cur.append(x)
    if cur or out:
        out.append(cur)
    return out, e


HASH3 = ("vec3 q_hash3(vec3 q_p) { vec3 q_h = fract(floor(q_p) * vec3(0.1031, 0.1030, 0.0973)); q_h += dot(q_h, q_h.yxz + 33.33);"
         " return fract((q_h.xxy + q_h.yxx) * q_h.zyx); }")
GRAD = ("length(vec2(fx_luma(fx_straight(fx_src(uv + vec2(1.0 / aurea.region.z, 0.0))).rgb) - fx_luma(fx_straight(fx_src(uv)).rgb),"
        " fx_luma(fx_straight(fx_src(uv + vec2(0.0, 1.0 / aurea.region.w))).rgb) - fx_luma(fx_straight(fx_src(uv)).rgb)))")
# Screen-space derivatives and 32 bit hashes have no counterpart in version 100.
PATCHES = [
    (r"\(float\(q_g\) \+ 0\.5\)", "(q_g.x + 0.5)"),
    (r"uint ss_mix\(.*?\}", ""),
    (r"float ss_hu\(int q_i, int q_k\) \{.*?\}",
     "float ss_hu(int q_i, int q_k) { return fx_hash(vec2(float(q_i) + floor(seed) * 17.0, float(q_k) * 7.3 + 1.7)); }"),
    (r"dFd[xy]\(q_z\)", "0.0"),
    (r"uvec3\s+q_pcg3\s*\(uvec3 q_v\)\s*\{.*?\}", ""),
    (r"vec3\s+q_hash3\s*\(vec3 q_p\)\s*\{\s*return vec3\(q_pcg3[^}]*\}", HASH3),
    (r"length\(vec2\(dFdx\(fx_luma\(\w+\.rgb\)\),\s*dFdy\(fx_luma\(\w+\.rgb\)\)\)\)", GRAD),
    (r"length\(vec2\(dFdx\(st\.x\), dFdy\(st\.y\)\)\)", "length(1.0 / aurea.region.zw)"),
    (r"fwidth\(q_sdf\)", "0.012"),
    (r"fwidth\(suv\.x\)", "(1.0 / aurea.region.z)"),
    (r"dFd[xy]\(q\) \* aurea\.region\.zw", "vec2(0.0)"),
    # The bounding box of the visible pixels needs float targets: use the layer bounds.
    (r"texelFetch\(lqB2, ivec2\(0\), 0\)", "vec4(0.0, 0.0, aurea.layer.xy)"),
]


def source(path):
    """Plugin source with one known defect of versions before Overall7 repaired, and one derivative that SkSL does not have.

    The highlight roll-off of 664 Continuum and Sapphire plugins starts from the threshold instead of
    min(colour, threshold), which pulls every darker pixel up to about 0.88 and washes the picture out.
    """
    text = re.sub(r"vec3 (q_limited|q_rolled) = (vec3\([\d.]+\)) \+ q_hi /", r"vec3 \1 = min(q_c, \2) + q_hi /", path.read_text(encoding="utf-8-sig"))
    return text.replace("fwidth(signedD)", "1.0")     # Mask Avenger: a distance in pixels changes by 1 to 1.41 per pixel


def preprocess(path, defines):
    # Comments go first so that an apostrophe cannot upset cpp.
    src = re.sub(r"/\*.*?\*/", " ", source(path), flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    if re.search(r"q_pcg3|dFd[xy]|fwidth|uint|float\(q_g\)|lqB2", src):
        for a, b in PATCHES:
            src = re.sub(a, lambda _: b, src, flags=re.S)
        if "0x" not in src:
            src = re.sub(r"\buint\b", "int", re.sub(r"\b(\d+)u\b", r"\1", src))
    r = subprocess.run(["cpp", "-P", "-undef", "-nostdinc", "-w", *[f"-D{k}={v}" for k, v in defines.items()], "-"],
                       input=src, capture_output=True, text=True)
    if r.returncode:
        raise Skip("preprocessor: " + r.stderr[:160])
    return [x for x in tok(r.stdout) if not x.isspace()]


class Fn:
    __slots__ = ("ret", "name", "params", "body")

    def __init__(s, ret, name, params, body):
        s.ret, s.name, s.params, s.body = ret, name, params, body

    @property
    def samplers(s):
        return [i for i, p in enumerate(s.params) if "sampler2D" in p]


def parse(t):
    """Top level -> functions {name: [Fn]}, globals [(names, tokens)]."""
    fns, glob, i = {}, [], 0
    while i < len(t):
        if t[i] == ";":
            i += 1
            continue
        if t[i] == "precision":
            i = t.index(";", i) + 1
            continue
        if t[i] == "struct":
            e = close(t, t.index("{", i), "{", "}")
            glob.append(({t[i + 1]}, t[i:e + 1] + [";"]))
            i = e + 2
            continue
        j = i
        while t[j] not in ("(", "=", ";", "[", ","):
            j += 1
        if t[j] == "(" and WORD.match(t[j - 1]):
            params, e = args_of(t, j)
            if t[e + 1] == ";":
                i = e + 2
                continue
            b = close(t, e + 1, "{", "}")
            params = [] if params in ([], [["void"]]) else params
            fns.setdefault(t[j - 1], []).append(Fn(t[i:j - 1], t[j - 1], params, t[e + 1:b + 1]))
            i = b + 1
            continue
        e = i
        d = 0
        while not (t[e] == ";" and d == 0):
            d += (t[e] in "([{") - (t[e] in ")]}") if len(t[e]) == 1 else 0
            e += 1
        glob.append(({t[j - 1]}, t[i:e + 1]))
        i = e + 1
    return fns, glob


def const_cond(c):
    """Truth of a condition made only of true/false parts, or None."""
    s = " ".join(c)
    if s in ("true", "! false", "( true )", "( ! false )"):
        return True
    if s in ("false", "! true", "( false )", "( ! true )"):
        return False
    d, parts, ops, cur = 0, [], set(), []
    for x in c:
        d += (x in "([") - (x in ")]") if len(x) == 1 else 0
        if d == 0 and x in ("&&", "||", "?"):
            ops.add(x)
            parts.append(cur)
            cur = []
        else:
            cur.append(x)
    parts.append(cur)
    if ops == {"&&"}:
        v = [const_cond(p) for p in parts]
        return False if False in v else True if all(v) else None
    if ops == {"||"}:
        v = [const_cond(p) for p in parts]
        return True if True in v else False if v == [False] * len(v) else None
    if c and c[0] == "(" and close(c, 0) == len(c) - 1:
        return const_cond(c[1:-1])
    if len(c) > 2 and c[0] == "!" and c[1] == "(" and close(c, 1) == len(c) - 1:
        v = const_cond(c[2:-1])
        return None if v is None else not v
    return None


def stmt_end(t, i):
    """Index just past the statement starting at i."""
    if t[i] == "{":
        return close(t, i, "{", "}") + 1
    if t[i] == "if":
        e = stmt_end(t, close(t, i + 1) + 1)
        return stmt_end(t, e + 1) if e < len(t) and t[e] == "else" else e
    if t[i] in ("for", "while"):
        return stmt_end(t, close(t, i + 1) + 1)
    d = 0
    while not (t[i] == ";" and d == 0):
        d += (t[i] in "([{") - (t[i] in ")]}") if len(t[i]) == 1 else 0
        i += 1
    return i + 1


def fold(t):
    """Remove branches that can never run."""
    if "false" not in t and "true" not in t:
        return t
    i = 0
    while i < len(t):
        if t[i] == "if":
            e = close(t, i + 1)
            v = const_cond(t[i + 2:e])
            if v is not None:
                a = stmt_end(t, e + 1)
                then, els, z = t[e + 1:a], [], a
                if a < len(t) and t[a] == "else":
                    z = stmt_end(t, a + 1)
                    els = t[a + 1:z]
                keep = then if v else els
                # keep a block so that declarations stay in their own scope
                t = t[:i] + (keep if keep[:1] == ["{"] or not keep else ["{", *keep, "}"]) + ([] if keep or t[i - 1] != "else" else ["{", "}"]) + t[z:]
                continue
        elif t[i] == "?" and i and t[i - 1] in ("false", "true"):
            j = i - 1
            if j and t[j - 1] in ("=", "(", ",", "return", "?", ":") or (j > 1 and t[j - 1] == "!" and t[j - 2] in ("=", "(", ",", "return")):
                v = t[j] == "true"
                if t[j - 1] == "!":
                    v, j = not v, j - 1
                d, k, q = 0, i + 1, 0
                while not (t[k] == ":" and d == 0 and q == 0):
                    d += (t[k] in "([") - (t[k] in ")]") if len(t[k]) == 1 else 0
                    q += (t[k] == "?") - (t[k] == ":")
                    k += 1
                m, d = k + 1, 0
                while not (d == 0 and t[m] in (",", ";", ")", "]", ":")):
                    d += (t[m] in "([") - (t[m] in ")]") if len(t[m]) == 1 else 0
                    m += 1
                t = t[:j] + ["("] + (t[i + 1:k] if v else t[k + 1:m]) + [")"] + t[m:]
                i = j
                continue
        i += 1
    return t


def loops(t, consts):
    """while and for loops with a run-time bound -> constant loops with a break."""
    i, n = 0, 0
    while i < len(t):
        if t[i] == "while":
            e = close(t, i + 1)
            z = stmt_end(t, e + 1)
            k = f"w_{n}"
            t = t[:i] + tok(f"for(int {k}=0;{k}<256;++{k})") + ["{", "if", "(", "!", "(", *t[i + 2:e], ")", ")", "break", ";", *t[e + 1:z], "}"] + t[z:]
            t = [x for x in t if not x.isspace()]
            n += 1
        elif t[i] == "do":
            raise Skip("do loop")
        elif t[i] == "for":
            e = close(t, i + 1)
            parts, cur, d = [], [], 0
            for x in t[i + 2:e]:
                d += (x in "([") - (x in ")]") if len(x) == 1 else 0
                if x == ";" and d == 0:
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(x)
            parts.append(cur)
            init, cond, step = parts
            var = init[1] if len(init) > 2 else None
            ok = var and all(not WORD.match(x) or x in consts or x in ("float", "int") for x in cond[2:] + init[3:]) \
                and cond[0] == var and "," not in init and all(not WORD.match(x) or x == var for x in step)
            z = stmt_end(t, e + 1)
            body = t[e + 1:z]
            if ok:   # the body must not write the loop variable
                ok = not any(body[k] == var and body[k + 1] in ("=", "+=", "-=", "*=", "/=", "++", "--") for k in range(len(body) - 1))
            if not ok:
                k = f"w_{n}"
                head = [x for x in tok(f"for(int {k}=0;{k}<256;++{k})") if not x.isspace()]
                pre = ["{", *init, ";"] if init else ["{"]
                decl = pre
                if "," in init:
                    names = [x for x in args_of(["("] + init[1:] + [")"], 0)[0]]
                    decl = ["{"] + [y for nm in names for y in (init[0], *nm, ";")]
                new = decl + head + ["{", "if", "(", k, ">", "0", ")", "{", *step, ";", "}", "if", "(", "!", "(", *(cond or ["true"]), ")", ")", "break", ";", *body, "}", "}"]
                t = t[:i] + new + t[z:]
                i += len(decl) + len(head)
                n += 1
        i += 1
    return t


def operand_left(t, i):
    """Start of the multiplicative chain that ends just before t[i]."""
    j = i - 1
    while True:
        while t[j] in (")", "]"):
            o = "(" if t[j] == ")" else "["
            d = 0
            while True:
                d += (t[j] in ")]") - (t[j] in "([")
                if d == 0:
                    break
                j -= 1
            if j and (WORD.match(t[j - 1]) and t[j - 1] != "return" or t[j - 1] in (")", "]")):
                j -= 1
            elif o == "(":
                break
        while j > 1 and t[j - 1] == ".":
            j -= 2
        if j > 1 and t[j - 1] in ("*", "/"):
            j -= 2
            continue
        return j


def operand_right(t, i):
    j = i + 1
    if t[j] in ("-", "+"):
        j += 1
    if t[j] == "(":
        j = close(t, j)
    while j + 1 < len(t) and t[j + 1] in ("(", "[", "."):
        j = close(t, j + 1) if t[j + 1] == "(" else close(t, j + 1, "[", "]") if t[j + 1] == "[" else j + 2
    return j


def int_mod(t):
    while "%" in t:
        i = t.index("%")
        a, b = operand_left(t, i), operand_right(t, i)
        t = t[:a] + ["x_imod", "(", *t[a:i], ",", *t[i + 1:b + 1], ")"] + t[b + 1:]
    return t


PREC = {"||": 1, "^^": 2, "&&": 3, "|": 4, "^": 5, "&": 6, "==": 7, "!=": 7, "<": 8, ">": 8, "<=": 8, ">=": 8, "<<": 9, ">>": 9,
        "+": 10, "-": 10, "*": 11, "/": 11, "%": 11}
STOP = set("( [ { , ; = ? : } return += -= *= /=".split())
BITS = {">>": "x_shr", "<<": "x_shl", "&": "x_and", "^": "x_xor", "|": "x_or"}


def bit_ops(t):
    """Integer shifts and masks do not exist in version 100."""
    for ops in ((">>", "<<"), ("&",), ("^",), ("|",)):
        while True:
            i = next((k for k, x in enumerate(t) if x in ops), None)
            if i is None:
                break
            p, a = PREC[t[i]], i
            while True:
                if t[a - 1] in (")", "]"):
                    d = 0
                    while True:
                        a -= 1
                        d += (t[a] in (")", "]")) - (t[a] in ("(", "["))
                        if d == 0:
                            break
                elif t[a - 1] in STOP or PREC.get(t[a - 1], 99) < p:
                    break
                else:
                    a -= 1
            b = i + 1
            while not (t[b] in (")", "]", ",", ";", "?", ":") or PREC.get(t[b], 99) <= p and b > i + 1):
                b = close(t, b) + 1 if t[b] == "(" else close(t, b, "[", "]") + 1 if t[b] == "[" else b + 1
            t = t[:a] + [BITS[t[i]], "(", *t[a:i], ",", *t[i + 1:b], ")"] + t[b:]
    return t


def array_table(g):
    """const T name[N] = T[N](...)  ->  (T, name, values) or None."""
    if g[0] != "const" or "[" not in g[:5]:
        return None
    eq = g.index("=")
    name = next(x for x in g[2:eq] if WORD.match(x))
    p = next(k for k in range(eq, len(g)) if g[k] == "(")
    return g[1], name, args_of(g, p)[0]


def arrays(t):
    """float a[3] = float[3](x, y, z);  ->  element assignments."""
    i = 0
    while i < len(t) - 3:
        if t[i] in ("float", "vec2", "vec3", "vec4", "int", "ivec2", "mat2", "mat3") and (WORD.match(t[i + 1]) or t[i + 1] == "["):
            k = i + 1
            if t[k] == "[":
                k = close(t, k, "[", "]") + 1
            if not WORD.match(t[k]):
                i += 1
                continue
            name, m = t[k], k + 1
            if t[m] == "[":
                m = close(t, m, "[", "]") + 1
            if t[m] == "=" and t[m + 1] == t[i] and t[m + 2] == "[":
                p = close(t, m + 2, "[", "]") + 1
                vals, e = args_of(t, p)
                new = [t[i], name, "[", str(len(vals)), "]", ";"]
                for q, v in enumerate(vals):
                    new += [name, "[", str(q), "]", "=", *v, ";"]
                start = i - 1 if i and t[i - 1] == "const" else i
                t = t[:start] + new + t[e + 2:]
        i += 1
    return t


class Pass:
    """One AUREA pass -> one SkSL shader."""

    def __init__(self, conv, t, inputs, last, mode, down):
        self.c, self.inputs, self.last, self.mode, self.down = conv, inputs, last, mode, down
        self.fns, self.glob = parse(t)
        self.used, self.done, self.order, self.need = set(), {}, [], set()
        self.consts = {n for names, g in self.glob if g[0] == "const" for n in names}
        self.tables, self.lookups, self.sig = {}, {}, []
        for names, g in list(self.glob):
            a = array_table(g)
            if a:
                self.tables[a[1]] = (a[0], a[2])
                self.glob.remove((names, g))
        self.gints = {g[k + 1] for _, g in self.glob for k in range(len(g) - 1) if g[k] == "int"}
        for _, g in self.glob:
            if g[0] == "int":
                self.gints |= {g[k + 1] for k in range(len(g) - 1) if g[k] == ","}
        self.ints = self.gints
        if "aurea_main" not in self.fns:
            raise Skip("no aurea_main")

    def sampler(self, name):
        c = self.c
        if name in ("aurea_source", "aurea_history", "u_prev_frame"):
            self.need.add("image")
            return "S_src"
        if name in self.inputs:
            self.need.add("t:" + self.inputs[name])
            return "S_" + self.inputs[name]
        if name in c.layers:
            self.need.add("backdrop")
            return "S_back"
        raise Skip(f"sampler {name}")

    def visit(self, name, bind):
        """Emit every overload of `name` (with samplers bound); returns the new name map."""
        for f in self.fns[name]:
            s = f.samplers
            if bool(s) != bool(bind) or (bind and len(s) != len(bind)):
                continue
            key = (id(f), bind)
            if key in self.done:
                continue
            self.done[key] = True
            smap = {f.params[i][-1]: b for i, b in zip(s, bind)}
            b, save = fold(f.body), self.ints
            self.ints = {b[k + 1] for k in range(len(b) - 1) if b[k] in ("int", "ivec2") and WORD.match(b[k + 1])} | self.gints \
                | {p[-1] for p in f.params if "int" in p}
            self.ints -= {b[k + 1] for k in range(len(b) - 1) if b[k] in ("float", "vec2", "vec3", "vec4")}
            for k in range(len(b)):   # int a = 1, b = 2;
                if b[k] == "int" and WORD.match(b[k + 1]) and b[k + 1] not in self.fns:
                    d, q = 0, k + 1
                    while b[q] not in (";", "{") and d >= 0:
                        d += (b[q] in "([") - (b[q] in ")]") if len(b[q]) == 1 else 0
                        if b[q] == "," and d == 0:
                            self.ints.add(b[q + 1])
                        q += 1
            sig, self.sig = self.sig, [p for p in f.params if len(p) > 1]
            body = self.body(self.promote(b), smap)
            self.sig = sig
            self.ints = save
            new = self.fname(name, bind)
            params = [p for i, p in enumerate(f.params) if i not in s]
            params = [[self.c.local(x) if k == len(p) - 1 or p[-1] == "]" else x for k, x in enumerate(p) if x not in ("highp", "mediump", "lowp", "in", "const")] for p in params]
            sig = [x for x in f.ret if x not in ("highp", "mediump", "lowp")] + [new, "("]
            for k, p in enumerate(params):
                sig += ([","] if k else []) + p
            self.order.append(sig + [")"] + body)

    def fname(self, name, bind):
        n = name + "".join("_" + b[2:] for b in bind)
        return n + "_f" if n in SKSL or n in ENGINE or n in self.c.pid.values() else n

    def body(self, t, smap):
        c = self.c
        out, i = [], 0
        t = self.index(bit_ops(int_mod(arrays(loops(t, self.consts)))))
        while i < len(t):
            x = t[i]
            nxt = t[i + 1] if i + 1 < len(t) else ""
            prev = t[i - 1] if i else ""
            if not WORD.match(x) or prev == ".":
                out.append(re.sub(r"[fF]$", "", x) if re.match(r"[\d.]+[eE\d+-]*[fF]$", x) else x)
                i += 1
                continue
            if x in ("highp", "mediump", "lowp"):
                i += 1
                continue
            if x in ("textureLod", "texture", "texelFetch", "textureSize", "textureGrad", "texture2D") and nxt == "(":
                a, e = args_of(t, i + 1)
                s = a[0][0] if len(a[0]) == 1 else None
                fn = smap.get(s) or self.sampler(s)
                if x == "textureSize":
                    out += ["ivec2", "(", "A_res", ".", "xy", ")"] if fn == "S_src" or fn == "S_back" else ["ivec2", "(", "A_full", "/", f"{self.c.down[fn[2:]]}.0", ")"]
                    self.need.add("res" if fn in ("S_src", "S_back") else "full")
                else:
                    uv = self.body(a[1], smap)
                    if x == "texelFetch":
                        self.need.add("full")
                        dn = 1 if fn in ("S_src", "S_back") else self.c.down[fn[2:]]
                        uv = ["(", "vec2", "(", *uv, ")", "+", "0.5", ")", "*", f"{dn}.0", "/", "A_full"]
                    out += [fn, "(", *uv, ")"]
                i = e + 1
                continue
            if x == "aurea" and nxt == ".":
                f = t[i + 2]
                m = {"resolution": "A_res", "time": "A_time", "layer": "A_layer", "region": "A_region"}.get(f)
                if not m:
                    raise Skip(f"scene data ({f})")
                self.need.add({"A_res": "res", "A_time": "time", "A_layer": "region", "A_region": "region"}[m])
                out.append(m)
                i += 3
                continue
            if x == "gl_FragCoord":
                self.need.update(("frag", "res"))
                out.append("A_frag")
                i += 1
                continue
            if x in ("dFdx", "dFdy", "fwidth"):
                raise Skip("screen-space derivatives")
            if x in CONSTS:
                out.append(CONSTS[x])
                i += 1
                continue
            if x in AUREA:
                self.need_aurea(x)
                out.append(x)
                i += 1
                continue
            if x in self.fns and nxt == "(":
                a, e = args_of(t, i + 1)
                cand = [f for f in self.fns[x] if len(f.params) == len(a)] or self.fns[x]
                s = next((f.samplers for f in cand if f.samplers and all(len(a[k]) == 1 for k in f.samplers if k < len(a))), [])
                s = [k for k in s if k < len(a)]
                if s and not (a[s[0]][0] in smap or a[s[0]][0] in self.inputs or a[s[0]][0] in c.layers or a[s[0]][0].startswith(("aurea_", "u_prev"))):
                    s = []
                bind = tuple(smap.get(a[k][0]) or self.sampler(a[k][0]) for k in s)
                self.visit(x, bind)
                out += [self.fname(x, bind), "("]
                rest = [z for k, z in enumerate(a) if k not in s]
                for k, z in enumerate(rest):
                    out += ([","] if k else []) + self.body(z, smap)
                out.append(")")
                i = e + 1
                continue
            if x in c.curves and nxt == "(":
                a, e = args_of(t, i + 1)
                v = self.body(a[0], smap)
                if c.curves[x] == "curve":
                    out += ["clamp", "(", *v, ",", "0.0", ",", "1.0", ")"]
                else:
                    self.use(x + "Start")
                    self.use(x + "End")
                    out += ["mix", "(", c.ref[x + "Start"], ",", c.ref[x + "End"], ",", "clamp", "(", *v, ",", "0.0", ",", "1.0", ")", ")"]
                i = e + 1
                continue
            if x in c.ref and x not in smap:
                self.use(x)
                out.append(c.ref[x])
                i += 1
                continue
            if x in ("min", "max", "clamp", "abs") and nxt == "(":
                a, e = args_of(t, i + 1)
                if all(self.is_int(z) for z in a):
                    self.need.add("p:" + x)
                    x = "x_" + x
                out.append(x)
                i += 1
                continue
            if x in POLY and nxt == "(":
                self.need.add("p:" + x)
                out.append("x_" + x)
                i += 1
                continue
            if x == "x_imod" or x in BITS.values():
                self.need.add("p:" + x[2:])
                out.append(x)
                i += 1
                continue
            g = next((k for k, (names, _) in enumerate(self.glob) if x in names), None)
            if g is not None:
                self.global_(g)
            out.append(x if nxt == "(" else c.local(x))
            i += 1
        return out

    def index(self, t):
        """Array and vector elements picked at run time -> small lookup loops."""
        loopv = {t[k + 3] for k in range(len(t) - 3) if t[k] == "for" and t[k + 2] in ("int", "float")}
        loopv -= {t[k + 1] for k in range(1, len(t) - 1) if t[k] in ("int", "float") and t[k - 1] != "("}
        types = {}
        for k in range(len(t) - 2):
            if t[k] in ("float", "int", "vec2", "vec3", "vec4", "ivec2", "mat2", "mat3", "mat4") and WORD.match(t[k + 1]):
                n = t[k + 1]
                if t[k + 2] == "[":
                    types.setdefault(n, (t[k], "".join(t[k + 3:close(t, k + 2, "[", "]")])))
                else:
                    types.setdefault(n, (t[k], None))
        for f in self.sig:
            if f[-1] == "]":
                k = f.index("[")
                types.setdefault(f[k - 1], (f[k - 2], "".join(f[k + 1:-1])))
            else:
                types.setdefault(f[-1], (f[-2], None))
        for _, g in self.glob:
            if g[2:3] == ["["] and g[0] in ("float", "int", "vec2", "vec3", "vec4"):
                types.setdefault(g[1], (g[0], g[3]))
        i = 0
        while i < len(t) - 1:
            if WORD.match(t[i]) and t[i + 1] == "[" and t[i - 1] not in ("float", "int", "vec2", "vec3", "vec4", "ivec2", "mat2", "mat3", "."):
                e = close(t, i + 1, "[", "]")
                idx, name = t[i + 2:e], t[i]
                if name in self.tables:
                    self.need_table(name)
                    t = t[:i] + ["x_t_" + name, "(", *idx, ")"] + t[e + 1:]
                    continue
                if any(WORD.match(x) and x not in loopv and x not in self.consts for x in idx) and name in types:
                    ty, n = types[name]
                    n = n or {"vec2": "2", "vec3": "3", "vec4": "4", "mat2": "2", "mat3": "3", "mat4": "4"}.get(ty)
                    if n is None or not n.isdigit():
                        raise Skip(f"run-time index into {ty} {name}[{n}]")
                    w = e + 3 if t[e + 1:e + 2] == ["."] else e + 1
                    if t[w:w + 1] and t[w] in ("=", "+=", "-=", "*=", "/=", "++", "--"):
                        z = t.index(";", e)
                        t = t[:i] + ["for", "(", "int", "x_k", "=", "0", ";", "x_k", "<", n, ";", "++", "x_k", ")", "if", "(", "x_k", "==", "(", *idx, ")", ")",
                                     name, "[", "x_k", "]", *t[e + 1:z + 1]] + t[z + 1:]
                        i += 24 + len(idx)
                        continue
                    arr = types[name][1] is not None
                    fn = f"x_at_{ty}{n if arr else ''}"
                    ret = ty if arr else "vec" + n if ty[:3] == "mat" else "float"
                    self.lookups[fn] = f"{ret} {fn}({ty} a{'[' + n + ']' if arr else ''}, int i) {{ for (int k = 0; k < {n}; ++k) if (k == i) return a[k]; return a[0]; }}"
                    t = t[:i] + [fn, "(", name, ",", *idx, ")"] + t[e + 1:]
            i += 1
        return t

    def need_table(self, n):
        if n in self.lookups:
            return
        ty, vals = self.tables[n]
        vals = ["".join(v) for v in vals]

        def tree(a, b):
            if b - a == 1:
                return f"return {vals[a]};"
            m = (a + b) // 2
            return f"if(i<{m}){{{tree(a, m)}}}else{{{tree(m, b)}}}"
        # one function per 64 entries keeps the nesting shallow
        out, step = [], 64
        for q in range(0, len(vals), step):
            out.append(f"{ty} x_t{q // step}_{n}(int i){{{tree(q, min(q + step, len(vals)))}return {vals[0]};}}")
        out.append(f"{ty} x_t_{n}(int i){{" + "".join(f"if(i<{q + step})return x_t{q // step}_{n}(i);" for q in range(0, len(vals), step)) + f"return {vals[-1]};}}")
        self.lookups[n] = "\n".join(out)

    def promote(self, t):
        """GLSL turns int into float inside mixed expressions; SkSL wants it written."""
        c, i = self.c, 0
        flt = lambda x: re.match(r"\d*\.\d|\d+\.", x) or x in c.ref and c.ptype.get(x) not in ("color", "point")  # noqa: E731
        ops = ("<", ">", "<=", ">=", "==", "!=", "+", "-", "*", "/")
        while i < len(t):
            x = t[i]
            if x in self.ints and t[i - 1] not in (".", "int", ",") and t[i + 1] not in ("[", "."):
                if t[i + 1] in ops and flt(t[i + 2]) or t[i - 1] in ops and flt(t[i - 2]):
                    t = t[:i] + ["float", "(", x, ")"] + t[i + 1:]
                    i += 3
            elif x == "float" and WORD.match(t[i + 1]) and t[i + 2] == "=":
                e = i + 3
                d = 0
                while not (d == 0 and t[e] in (";", ",")):
                    d += (t[e] in "([") - (t[e] in ")]") if len(t[e]) == 1 else 0
                    e += 1
                z = t[i + 3:e]
                if self.is_int(z) and not all(re.match(r"[\d+-]", q) for q in z):
                    t = t[:i + 3] + ["float", "(", *z, ")"] + t[e:]
            i += 1
        return t

    def is_int(self, z):
        k = 0
        while k < len(z):
            x = z[k]
            if z[k + 1:k + 2] == ["("] and WORD.match(x):
                if not (x in ("int", "ivec2", "x_imod", *BITS.values()) or x in self.fns and self.fns[x][0].ret[-1:] == ["int"]
                        or x in ("min", "max", "clamp", "abs") and all(self.is_int(q) for q in args_of(z, k + 1)[0])):
                    return False
                k = close(z, k + 1) + 1
                continue
            if x == "." and z[k - 1] in self.ints:
                k += 2
                continue
            if x == "[" and WORD.match(z[k - 1]):
                k = close(z, k, "[", "]") + 1
                continue
            if x == "." or re.match(r"\d*\.|\d+\.|\d+[eE]", x) or WORD.match(x) and x not in self.ints:
                return False
            k += 1
        return True

    def global_(self, g):
        if ("g", g) in self.done:
            return
        self.done[("g", g)] = True
        self.order.append([y for y in self.body(self.glob[g][1], {})])

    def need_aurea(self, x):
        for d in {"aurea_hash": [], "aurea_noise": ["aurea_hash"], "aurea_fbm": ["aurea_noise"]}.get(x, []):
            self.need_aurea(d)
        if "A_region" in AUREA[x] or "A_layer" in AUREA[x]:
            self.need.add("region")
        self.need.add("a:" + x)

    def use(self, p):
        self.used.add(p)

    def text(self):
        self.visit("aurea_main", ())
        return self


# White stays just below 1 so that fract() does not wrap it to black.
FRAME_LIN = """float3 F_lin(float3 c) { return min(c * (c * (c * (c * (c * %s + %s) + %s) + %s) + %s), float3(0.999999)); }
"""


class Converter:
    def __init__(self, folder, modes=None, ints=False):
        self.dir = Path(folder)
        self.m = json.loads((self.dir / "plugin.json").read_text(encoding="utf-8-sig"))
        if self.m["kind"] != "shader":
            raise Skip(f"kind {self.m['kind']}")
        self.m["passes"] = [p for p in self.m["passes"] if not str(p.get("target")).startswith("lqB")]
        n = len(self.m["passes"])
        # One pass over the limit: compute the first cheap pass where it is read.
        self.inline = {p["target"] for p in self.m["passes"] if p.get("target") in ("dgE", "prep", "af0", "sgA")} if n == MAX_STAGES + 1 else set()
        if n - len(self.inline) > MAX_STAGES:
            raise Skip(f"{n} passes, the app takes {MAX_STAGES}")
        self.modes = modes or {}
        self.pid, self.ref, self.layers, self.curves, self.ptype = {}, {}, {}, {}, {}
        primary = [p["id"] for p in self.m["params"] if p["type"] == "layerImage" and not NO_LAYER.match(p["id"])]
        for p in self.m["params"]:
            i, t = p["id"], p["type"]
            if t == "layerImage":
                self.layers[i] = i in primary
                if i not in primary:
                    continue
            if t in ("curve", "gradient"):
                self.curves[i] = t
                if t == "gradient":
                    for e in ("Start", "End"):
                        self.name(i + e, "color")
                continue
            self.name(i, t)
        self.down = {}
        self.plan = self.m["passes"]

    def name(self, i, t):
        n = i if re.match(r"[A-Za-z]", i) else "p" + i
        n = re.sub(r"_+", "_", n)
        if len(n) > 31:
            n = n[:28]
        while n in ENGINE or n in SKSL or n in self.pid.values() or n.startswith(("x_", "S_", "F_", "A_", "C_", "aurea")):
            n = n[:28] + "_k" if not n.endswith("_k") else n + "k"
        self.pid[i], self.ptype[i] = n, t
        self.ref[i] = "C_" + n if t in ("color", "angle") else n
        if t == "layerImage":
            self.ref.pop(i)
            self.ref[i + "_connected"] = f"({n}>0.5)"

    def local(self, x):
        if x in ENGINE or x in SKSL:
            return x + "_k"
        return x

    def stage(self, k):
        m, pas = self.m, self.m["passes"][k]
        uses = m.get("uses") or []
        d = {"AUREA_PLUGIN": "1", "AUREA_PASS_INDEX": k, "AUREA_PASS_COUNT": len(m["passes"]), "AUREA_COLOR_SRGB": 0,
             "AUREA_TEXTURE_COUNT": 0, "AUREA_HISTORY_VALID": "false"}
        if "history" in uses:
            d["AUREA_HISTORY"] = "1"
        if "audio" in uses:
            raise Skip("audio spectrum")
        for i, prim in self.layers.items():
            if not prim:
                d[i + "_connected"] = "false"
        t = preprocess(self.dir / pas["shader"], d)
        if m.get("textures"):
            raise Skip("bundled textures")
        return Pass(self, t, pas.get("inputs", {}), k == len(m["passes"]) - 1, None, 1).text()

    def convert(self):
        m = self.m
        srgb = m.get("colorSpace") == "srgb"
        for pas in m["passes"]:
            if "target" in pas:
                self.down[pas["target"]] = max(1, round(1 / pas.get("scale", 1)))
        stages = [self.stage(k) for k in range(len(m["passes"]))]
        used = set().union(*[s.used for s in stages])
        self.plan = [p for p in m["passes"] if p.get("target") not in self.inline]
        self.lib = {p["target"]: s for p, s in zip(m["passes"], stages) if p.get("target") in self.inline}
        out = []
        for k, (pas, s) in enumerate(zip(m["passes"], stages)):
            if pas.get("target") not in self.inline:
                out.append(self.emit(pas, s, srgb, k == len(stages) - 1))
        return out, used

    def embed(self, t, host):
        """The pass that fills target t as a function of the shader that reads it."""
        s = self.lib[t]
        if {"res", "frag", "full"} & s.need or any(x.startswith("t:") for x in s.need):
            raise Skip(f"pass {t} cannot be embedded")
        own = {f.name for f in sum(s.fns.values(), [])} | {n for names, _ in s.glob for n in names}
        own |= {self.fnames(n) for n in own}
        host.need |= s.need
        host.used |= s.used
        host.lookups.update(s.lookups)
        code = [strip_ws([f"I_{x}" if x in own and (k == 0 or f[k - 1] != ".") else x for k, x in enumerate(f)]) for f in s.order]
        return code + [f"vec4 S_{t}(vec2 u){{if(any(lessThan(u,vec2(0.0)))||any(greaterThan(u,vec2(1.0))))return vec4(0.0);return I_aurea_main(u);}}"]

    def fnames(self, n):
        return n + "_f" if n in SKSL or n in ENGINE or n in self.pid.values() else n

    def emit(self, pas, s, srgb, last):
        u, pre, setup = [], [], []
        need, embedded = s.need, []
        for t in sorted(x[2:] for x in need if x.startswith("t:")):
            if t in self.inline:
                embedded += self.embed(t, s)
                need.discard("t:" + t)
        u.append("uniform shader image;")   # the engine refuses a shader without it
        for t in sorted(x[2:] for x in need if x.startswith("t:")):
            u.append(f"uniform shader {self.tname(t)};")
        if "backdrop" in need:
            u.append("uniform shader backdrop;")
        u.append("uniform float2 size;")
        if "region" in need or "res" in need:
            u.append("uniform float4 screen;")
        if "region" in need:
            u += ["uniform float2 layer;", "uniform float3x3 toLayer;", "uniform float3x3 fromLayer;"]
        if "time" in need:
            u.append("uniform float time;")
        glob = []
        for i in sorted(s.used):
            i = i[:-10] if i.endswith("_connected") and i not in self.pid else i
            n, t = self.pid[i], self.ptype[i]
            if t == "color":
                u.append(f"layout(color) uniform float4 {n};")
                glob.append(f"float4 C_{n};")
                setup.append(f"C_{n}={n};" if srgb else f"C_{n}=float4(F_lin({n}.rgb),{n}.a);")
            elif t == "angle":
                u.append(f"uniform float {n};")
                glob.append(f"float C_{n};")
                setup.append(f"C_{n}=radians({n});")
            else:
                u.append(f"uniform {'float2' if t == 'point' else 'float'} {n};")
        if "region" in need:
            glob.append("float4 A_layer; float4 A_region;")
            # AUREA counts pixels of a 1080 line layer, so the look does not depend on the preview size.
            setup.append("float A_k=1080.0/max(min(screen.z,screen.w),1.0);float A_u=A_k*length(fromLayer[0].xy);"
                         "A_region=float4((toLayer*float3(0.0,0.0,1.0)).xy*A_u,size*A_k);A_layer=float4(layer*A_u,1.0,1.0);")
        down = self.down.get(pas.get("target"), 1)
        if "res" in need:
            glob.append("float4 A_res;")
            setup.append(f"A_res=float4(size/{down}.0,{down}.0/size);")
        if "full" in need:
            glob.append("float2 A_full;")
            setup.append("A_full=size;")
        if "time" in need:
            glob.append("float4 A_time;")
            setup.append("A_time=float4(time,floor(time*30.0+0.01),30.0,0.0);")
        if "frag" in need:
            glob.append("float4 A_frag;")
            setup.append(f"A_frag=float4(coord/{down}.0,0.0,1.0);")
        body = "\n".join([*s.lookups.values(), *embedded, *(strip_ws(x) for x in s.order)])
        lin = any(x in " ".join(setup) for x in ("F_lin",)) or "image" in need or "backdrop" in need or any(x.startswith("t:") for x in need)
        if lin and not srgb:
            pre.append(FRAME_LIN.strip() % LIN)
        for n, f in (("image", "S_src"), ("backdrop", "S_back")):
            if n in need:
                conv = "float4(c.rgb/c.a,c.a)" if srgb else "float4(F_lin(c.rgb/c.a)*c.a,c.a)"
                pre.append(f"float4 {f}(float2 u){{float4 c=float4({n}.eval(u*size));return c.a>0.0?{conv}:float4(0.0);}}")
        for t in sorted(x[2:] for x in need if x.startswith("t:")):
            pre.append(self.decode(t, srgb))
        for x in ("p:" + k for k in POLY):
            if x in need:
                p = POLY[x[2:]]
                pre.append(p.strip())
        for x in AUREA:
            if "a:" + x in need:
                pre.append(AUREA[x])
        main = ["half4 main(float2 coord){", *setup, "float4 r=aurea_main(coord/size);"]
        if last:
            if srgb:
                main.append("float a=clamp(r.a,0.0,1.0);return half4(half3(clamp(r.rgb,0.0,1.0)*a),half(a));}")
            else:
                pre.append("float3 F_enc(float3 c){return mix(1.055*pow(max(c,float3(1e-6)),float3(0.4166667))-0.055,c*12.92,step(c,float3(0.0031308)));}")
                # Light that is brighter than its coverage stays visible by raising the coverage.
                main.append("float3 c=max(r.rgb,float3(0.0));float a=clamp(max(clamp(r.a,0.0,1.0),max(c.r,max(c.g,c.b))),0.0,1.0);"
                            "if(clamp(r.a,0.0,1.0)>0.9999)a=1.0;"
                            "return a>0.0005?half4(half3(clamp(F_enc(clamp(c/a,0.0,1.0)),0.0,1.0)*a),half(a)):half4(0.0);}")
        else:
            main.append(self.encode(pas["target"], pre, srgb))
        return "\n".join([*u, *glob, *pre, body, "".join(main)]) + "\n"

    def tname(self, t):
        return "T_" + t

    def encode(self, t, pre, srgb):
        mode = self.modes.get(t, "hdr")
        dither = "float n=(fract(52.9829189*fract(dot(floor(coord),float2(0.06711056,0.00583715))))-0.5)/255.0;"
        if mode == "raw":
            return dither + "return half4(clamp(r+n,0.0,1.0));}"
        if mode.startswith("signed"):
            r = mode[6:]
            return dither + f"return half4(clamp(r/{r}*0.5+0.5019608+n,0.0,1.0));}}"
        pre.append("float3 F_tone(float3 c){c=max(c,float3(0.0));float3 s=mix(1.055*pow(max(c,float3(1e-6)),float3(0.4166667))-0.055,c*12.92,step(c,float3(0.0031308)));"
                   "return mix(s*0.8,1.0-0.2/max(s,float3(1.0)),step(float3(1.0),s));}")
        return dither + "return half4(half3(clamp(F_tone(r.rgb)+n,0.0,1.0)),half(clamp(r.a,0.0,1.0)));}"

    def decode(self, t, srgb):
        mode, n = self.modes.get(t, "hdr"), self.tname(t)
        head = f"float4 S_{t}(float2 u){{if(any(lessThan(u,float2(0.0)))||any(greaterThan(u,float2(1.0))))return float4(0.0);float4 c=float4({n}.eval(u*size));"
        if mode == "raw":
            return head + "return c;}"
        if mode.startswith("signed"):
            return head + f"return (c-0.5019608)*{2 * float(mode[6:])};}}"
        return head + ("float3 s=mix(c.rgb*1.25,0.2/max(1.0-c.rgb,float3(0.004)),step(float3(0.8),c.rgb));"
                       "return float4(mix(s*0.0773994,pow((s+0.055)*0.9478673,float3(2.4)),step(float3(0.04045),s)),c.a);}")


# sRGB to linear, within 0.44/255 of the exact curve and much cheaper than pow() per tap.
LIN = ("0.6675462", "-1.6393265", "1.6994624", "0.2063046", "0.0660133")


KEEP = set("""uniform shader layout color const struct if else for while do return break continue true false out inout in discard switch case default
void bool int float half vec2 vec3 vec4 mat2 mat3 mat4 ivec2 ivec3 ivec4 bvec2 bvec3 bvec4 main coord""".split()) | SKSL


def minify(text):
    """Short names for everything the shader declares itself, short numbers, grouped uniforms."""
    fixed, groups = set(), {}

    def uni(m):
        if m.group(2) in ENGINE:
            return m.group(0)
        fixed.update(x.strip() for x in m.group(2).split(","))
        groups.setdefault(m.group(1), []).extend(x.strip() for x in m.group(2).split(","))
        return ""

    text = re.sub(r"(uniform (?:float|float2)|layout\(color\) uniform float4) ([\w, ]+);\n", uni, text)
    t = tok(text)
    count, member = {}, set()
    for k, x in enumerate(t):
        if WORD.match(x):
            if k and t[k - 1] == ".":
                member.add(x)
            count[x] = count.get(x, 0) + 1
            if k > 1 and t[k - 2] in ("shader", "float3x3", "float4", "float2", "float") and "uniform" in t[max(0, k - 5):k]:
                fixed.add(x)
    free = [x for x in sorted(count, key=lambda x: (-count[x], x)) if x not in KEEP and x not in fixed and x not in member]
    taken = KEEP | fixed | member

    def names():
        a = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        yield from a
        for p in a:
            for q in a + "0123456789":
                yield p + q
        for p in a:
            for q in a:
                for r in a:
                    yield p + q + r

    g, ren = (n for n in names() if n not in taken), {}
    for x in free:
        ren[x] = next(g)
    out = []
    for k, x in enumerate(t):
        if WORD.match(x):
            if not (k and t[k - 1] == "."):
                x = {"float2": "vec2", "float3": "vec3", "float4": "vec4"}.get(ren.get(x, x), ren.get(x, x))
        elif re.match(r"\d+\.\d*$|\d+\.\d+$", x):
            a, b = x.split(".")
            b = b.rstrip("0")
            x = f"{a}.{b}" if not (a == "0" and b) else f".{b}"
        out.append(x)
    body = "".join(out)
    body = re.sub(r"([-+])[ \t]+(?=\1)", "\\1\0", body)   # a - -b must not become a--b
    body = re.sub(r"[ \t]*([-+*/<>=!&|^?:,;(){}\[\]])[ \t]*", r"\1", body)
    body = body.replace("\0", " ")
    body = re.sub(r"uniform vec([24]) ", r"uniform float\1 ", body)
    body = body.replace("half4 main(vec2 coord)", "half4 main(float2 coord)")
    top = "".join(f"{k} {','.join(v)};\n" for k, v in groups.items())
    i = body.rfind("uniform shader ")
    i = body.index("\n", i) + 1 if i >= 0 else 0
    return body[:i] + top + body[i:]


def effect(folder, modes=None):
    c = Converter(folder, modes)
    stages, used = c.convert()
    return c, [minify(s) for s in stages], used
