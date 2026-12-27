#!/usr/bin/env python3
"""Full-catalog converter: AUREA plugin folders -> AbsentMotion-style JSON.

Modified/new work for the aurea-plugins editor (2026-12-27), milestone 2.
Reads AUREA plugins (plugin.json + pass*.frag GLSL) and emits AbsentMotion
effect definitions (JSON params/presets + SkSL). AbsentMotion's stock
effect JSON has a single "sksl" string and host-provided inputs
(image/blurred/backdrop); our plugins are multi-pass, so the output
keeps a "passes" extension array (target/scale/inputs/sksl per pass)
that a host runtime extension must execute. That gap is intentional
and documented in docs/CONVERSION.md.

Usage:
  convert.py OUTDIR FOLDER [FOLDER...]     convert named plugin folders
  convert.py --catalog OUTDIR [--root DIR] convert the whole catalog,
                                           write index.json + failures

panel/audio kinds are classified, not converted (no shader to convert;
they need a panel API adapter / audio DSP graph, see DESIGN.md).
"""
import argparse, ast, json, re, sys
from pathlib import Path

# Batch 2 (AI): x-compat.ml metadata for the 37 catalogue ML effects and
# the 22 reintroduced Topaz/Roto Brush effects. Mapping + contract live in
# ml_mapping.py; models in ../models/models.json. Optional so the
# converter still runs if the mapping file is absent.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import ml_mapping
except Exception:
    ml_mapping = None
# Batch 6 (particle/compute): x-compat.simulation metadata for the 107
# inventoried particle/state effects. Classification + contract live in
# particle_mapping.py; evidence in batches/particle-compute.md.
try:
    import particle_mapping
except Exception:
    particle_mapping = None

# ---------------------------------------------------------------- types
TYPE_MAP = [  # GLSL -> SkSL, word-boundary replaced in order
    (r"\bvec2\b", "float2"), (r"\bvec3\b", "float3"), (r"\bvec4\b", "float4"),
    (r"\bivec2\b", "int2"), (r"\bivec3\b", "int3"), (r"\bivec4\b", "int4"),
    (r"\bbvec2\b", "bool2"), (r"\bbvec3\b", "bool3"), (r"\bbvec4\b", "bool4"),
    (r"\buvec2\b", "int2"), (r"\buvec3\b", "int3"), (r"\buvec4\b", "int4"),
    (r"\bdvec2\b", "float2"), (r"\bdvec3\b", "float3"), (r"\bdvec4\b", "float4"),
    (r"\bmat2\b", "float2x2"), (r"\bmat3\b", "float3x3"), (r"\bmat4\b", "float4x4"),
    (r"\bmat2x2\b", "float2x2"), (r"\bmat3x3\b", "float3x3"),
    (r"\bmat4x4\b", "float4x4"), (r"\bmat2x3\b", "float2x3"),
    (r"\bmat3x2\b", "float3x2"), (r"\bmat2x4\b", "float2x4"),
    (r"\bmat4x2\b", "float4x2"), (r"\bmat3x4\b", "float3x4"),
    (r"\bmat4x3\b", "float4x3"),
    (r"\bsampler2D\b", "shader"),
    (r"\buint\b", "int"), (r"\bdouble\b", "float"),
]

# Identifiers that cannot be SkSL uniform names (SkSL reserved words,
# host uniforms, prelude symbols). The param id is preserved in JSON;
# only the uniform name changes (recorded as "uniformName").
RESERVED = {
    "image", "size", "time", "main", "output", "input", "filter", "sample",
    "distance", "smooth", "texture", "color", "half", "float", "int",
    "bool", "void", "struct", "uniform", "const", "in", "out", "inout",
    "layout", "precision", "true", "false", "switch", "case", "default",
    "discard", "return", "if", "else", "for", "while", "do", "break",
    "continue", "matrix", "vector", "array", "buffer", "shared",
    "u_frame", "u_fps", "u_resolution", "u_region", "u_layer",
    "u_fragcoord", "aurea_source", "aurea_history",
    "float2", "float3", "float4", "int2", "int3", "int4", "bool2",
    "bool3", "bool4", "half2", "half3", "half4", "float2x2", "float3x3",
    "float4x4", "shader", "colorFilter", "blendMode", "vec2", "vec3",
    "vec4", "ivec2", "ivec3", "ivec4", "mat2", "mat3", "mat4",
}

PRELUDE = """// Converted from AUREA GLSL by tools/convert.py.
// Host uniforms follow AbsentMotion conventions: image/size/time plus
// one uniform per parameter. Colours arrive linear premultiplied.
// Semantics mirror the documented AUREA header (tools/render_qa.py).
uniform shader image;
uniform float2 size;
uniform float time;
uniform float u_frame;
uniform float u_fps;
uniform float4 u_resolution;
uniform float4 u_region;
uniform float4 u_layer;
float4 u_fragcoord;
const float AUREA_PI = 3.14159265358979;
float aurea_luma(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)); }
float4 aurea_premultiply(float4 c) { return float4(c.rgb * c.a, c.a); }
float4 aurea_unpremultiply(float4 c) { return float4(c.rgb / max(c.a, 1e-5), c.a); }
float aurea_srgb_to_linear(float c) { c = max(c, 0.0); return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4); }
float3 aurea_srgb_to_linear(float3 c) { return float3(aurea_srgb_to_linear(c.r), aurea_srgb_to_linear(c.g), aurea_srgb_to_linear(c.b)); }
float aurea_linear_to_srgb(float c) { c = max(c, 0.0); return c <= 0.0031308 ? c * 12.92 : 1.055 * pow(c, 1.0 / 2.4) - 0.055; }
float3 aurea_linear_to_srgb(float3 c) { return float3(aurea_linear_to_srgb(c.r), aurea_linear_to_srgb(c.g), aurea_linear_to_srgb(c.b)); }
float aurea_hash(float2 p) { return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
float2 aurea_hash2(float2 p) { return float2(aurea_hash(p), aurea_hash(p + 17.17)); }
float aurea_noise(float2 p) {
    float2 i = floor(p); float2 f = fract(p); float2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(aurea_hash(i), aurea_hash(i + float2(1.0, 0.0)), u.x),
               mix(aurea_hash(i + float2(0.0, 1.0)), aurea_hash(i + float2(1.0, 1.0)), u.x), u.y);
}
float aurea_fbm(float2 p, int oct) {
    float v = 0.0; float a = 0.5;
    for (int i = 0; i < 8; i++) { if (i >= oct) break; v += a * aurea_noise(p); p *= 2.03; a *= 0.5; }
    return v;
}
float2 aurea_px_to_uv(float2 p) { return p / max(u_region.zw, float2(1.0)); }
float2 aurea_uv_to_px(float2 p) { return p * u_region.zw; }
float2 aurea_layer_uv(float2 p) { return (p * u_region.zw + u_region.xy) / max(u_layer.xy, float2(1.0)); }
float2 aurea_uv_from_layer(float2 p) { return (p * u_layer.xy - u_region.xy) / max(u_region.zw, float2(1.0)); }
float aurea_tanh(float x) { float e = exp(-2.0 * abs(x)); float t = (1.0 - e) / (1.0 + e); return x < 0.0 ? -t : t; }
float2 aurea_tanh(float2 x) { return float2(aurea_tanh(x.x), aurea_tanh(x.y)); }
float3 aurea_tanh(float3 x) { return float3(aurea_tanh(x.x), aurea_tanh(x.y), aurea_tanh(x.z)); }
float4 aurea_tanh(float4 x) { return float4(aurea_tanh(x.x), aurea_tanh(x.y), aurea_tanh(x.z), aurea_tanh(x.w)); }
float aurea_round(float x) { return floor(x + 0.5); }
float2 aurea_round(float2 x) { return floor(x + 0.5); }
float3 aurea_round(float3 x) { return floor(x + 0.5); }
float4 aurea_round(float4 x) { return floor(x + 0.5); }
float2x2 aurea_transpose(float2x2 m) { return float2x2(m[0][0], m[1][0], m[0][1], m[1][1]); }
float3x3 aurea_transpose(float3x3 m) { return float3x3(m[0][0], m[1][0], m[2][0], m[0][1], m[1][1], m[2][1], m[0][2], m[1][2], m[2][2]); }
float4x4 aurea_transpose(float4x4 m) { return float4x4(m[0][0], m[1][0], m[2][0], m[3][0], m[0][1], m[1][1], m[2][1], m[3][1], m[0][2], m[1][2], m[2][2], m[3][2], m[0][3], m[1][3], m[2][3], m[3][3]); }
// SkSL has no integer bit operators; arithmetic equivalents on the
// two's-complement bit pattern (hash/packing code depends on these).
int aurea_bit_lo(int a) { int hi = a / 65536; if (a < 0 && a - hi * 65536 != 0) { hi -= 1; } return a - hi * 65536; }
int aurea_bit_hi(int a) { int hi = a / 65536; if (a < 0 && a - hi * 65536 != 0) { hi -= 1; } return hi < 0 ? hi + 65536 : hi; }
int aurea_bit_join(int hi, int lo) { return hi >= 32768 ? (hi - 65536) * 65536 + lo : hi * 65536 + lo; }
int aurea_bit_op16(int a, int b, int op) {
    int r = 0; int bit = 1;
    for (int i = 0; i < 16; i++) {
        int ba = (a / bit) - (a / (bit * 2)) * 2;
        int bb = (b / bit) - (b / (bit * 2)) * 2;
        int br = op == 0 ? ba * bb : (op == 1 ? (ba > bb ? ba : bb) : (ba + bb - ba * bb * 2));
        r += br * bit; bit *= 2;
    }
    return r;
}
int aurea_bit_and(int a, int b) { return aurea_bit_join(aurea_bit_op16(aurea_bit_hi(a), aurea_bit_hi(b), 0), aurea_bit_op16(aurea_bit_lo(a), aurea_bit_lo(b), 0)); }
int aurea_bit_or(int a, int b) { return aurea_bit_join(aurea_bit_op16(aurea_bit_hi(a), aurea_bit_hi(b), 1), aurea_bit_op16(aurea_bit_lo(a), aurea_bit_lo(b), 1)); }
int aurea_bit_xor(int a, int b) { return aurea_bit_join(aurea_bit_op16(aurea_bit_hi(a), aurea_bit_hi(b), 2), aurea_bit_op16(aurea_bit_lo(a), aurea_bit_lo(b), 2)); }
int aurea_bit_not(int a) { return -a - 1; }
int aurea_shl(int a, int n) { int r = a; for (int i = 0; i < 31; i++) { if (i >= n) { break; } r *= 2; } return r; }
int aurea_imax(int a, int b) { return a > b ? a : b; }
int aurea_imin(int a, int b) { return a < b ? a : b; }
int aurea_iclamp(int a, int lo, int hi) { return a < lo ? lo : (a > hi ? hi : a); }
int aurea_iabs(int a) { return a < 0 ? -a : a; }
int aurea_isign(int a) { return a > 0 ? 1 : (a < 0 ? -1 : 0); }
int aurea_imod(int a, int b) { return a - (a / b) * b; }
int2 aurea_iclamp2(int2 a, int2 lo, int2 hi) { return int2(aurea_iclamp(a.x, lo.x, hi.x), aurea_iclamp(a.y, lo.y, hi.y)); }
int3 aurea_iclamp3(int3 a, int3 lo, int3 hi) { return int3(aurea_iclamp(a.x, lo.x, hi.x), aurea_iclamp(a.y, lo.y, hi.y), aurea_iclamp(a.z, lo.z, hi.z)); }
int4 aurea_iclamp4(int4 a, int4 lo, int4 hi) { return int4(aurea_iclamp(a.x, lo.x, hi.x), aurea_iclamp(a.y, lo.y, hi.y), aurea_iclamp(a.z, lo.z, hi.z), aurea_iclamp(a.w, lo.w, hi.w)); }
int2 aurea_imax2(int2 a, int2 b) { return int2(aurea_imax(a.x, b.x), aurea_imax(a.y, b.y)); }
int2 aurea_imin2(int2 a, int2 b) { return int2(aurea_imin(a.x, b.x), aurea_imin(a.y, b.y)); }
int3 aurea_imax3(int3 a, int3 b) { return int3(aurea_imax(a.x, b.x), aurea_imax(a.y, b.y), aurea_imax(a.z, b.z)); }
int3 aurea_imin3(int3 a, int3 b) { return int3(aurea_imin(a.x, b.x), aurea_imin(a.y, b.y), aurea_imin(a.z, b.z)); }
int4 aurea_imax4(int4 a, int4 b) { return int4(aurea_imax(a.x, b.x), aurea_imax(a.y, b.y), aurea_imax(a.z, b.z), aurea_imax(a.w, b.w)); }
int4 aurea_imin4(int4 a, int4 b) { return int4(aurea_imin(a.x, b.x), aurea_imin(a.y, b.y), aurea_imin(a.z, b.z), aurea_imin(a.w, b.w)); }
int aurea_shr(int a, int n) {
    // Logical shift (uint semantics; hash code is the main user).
    int hi = aurea_bit_hi(a); int lo = aurea_bit_lo(a);
    for (int i = 0; i < 31; i++) {
        if (i >= n) { break; }
        lo = lo / 2 + (hi - (hi / 2) * 2) * 32768; hi = hi / 2;
    }
    return aurea_bit_join(hi, lo);
}
int2 aurea_bit_and(int2 a, int2 b) { return int2(aurea_bit_and(a.x, b.x), aurea_bit_and(a.y, b.y)); }
int3 aurea_bit_and(int3 a, int3 b) { return int3(aurea_bit_and(a.x, b.x), aurea_bit_and(a.y, b.y), aurea_bit_and(a.z, b.z)); }
int4 aurea_bit_and(int4 a, int4 b) { return int4(aurea_bit_and(a.x, b.x), aurea_bit_and(a.y, b.y), aurea_bit_and(a.z, b.z), aurea_bit_and(a.w, b.w)); }
int2 aurea_bit_or(int2 a, int2 b) { return int2(aurea_bit_or(a.x, b.x), aurea_bit_or(a.y, b.y)); }
int3 aurea_bit_or(int3 a, int3 b) { return int3(aurea_bit_or(a.x, b.x), aurea_bit_or(a.y, b.y), aurea_bit_or(a.z, b.z)); }
int4 aurea_bit_or(int4 a, int4 b) { return int4(aurea_bit_or(a.x, b.x), aurea_bit_or(a.y, b.y), aurea_bit_or(a.z, b.z), aurea_bit_or(a.w, b.w)); }
int2 aurea_bit_xor(int2 a, int2 b) { return int2(aurea_bit_xor(a.x, b.x), aurea_bit_xor(a.y, b.y)); }
int3 aurea_bit_xor(int3 a, int3 b) { return int3(aurea_bit_xor(a.x, b.x), aurea_bit_xor(a.y, b.y), aurea_bit_xor(a.z, b.z)); }
int4 aurea_bit_xor(int4 a, int4 b) { return int4(aurea_bit_xor(a.x, b.x), aurea_bit_xor(a.y, b.y), aurea_bit_xor(a.z, b.z), aurea_bit_xor(a.w, b.w)); }
int2 aurea_bit_not(int2 a) { return int2(aurea_bit_not(a.x), aurea_bit_not(a.y)); }
int3 aurea_bit_not(int3 a) { return int3(aurea_bit_not(a.x), aurea_bit_not(a.y), aurea_bit_not(a.z)); }
int4 aurea_bit_not(int4 a) { return int4(aurea_bit_not(a.x), aurea_bit_not(a.y), aurea_bit_not(a.z), aurea_bit_not(a.w)); }
int2 aurea_shl(int2 a, int n) { return int2(aurea_shl(a.x, n), aurea_shl(a.y, n)); }
int3 aurea_shl(int3 a, int n) { return int3(aurea_shl(a.x, n), aurea_shl(a.y, n), aurea_shl(a.z, n)); }
int4 aurea_shl(int4 a, int n) { return int4(aurea_shl(a.x, n), aurea_shl(a.y, n), aurea_shl(a.z, n), aurea_shl(a.w, n)); }
int2 aurea_shr(int2 a, int n) { return int2(aurea_shr(a.x, n), aurea_shr(a.y, n)); }
int3 aurea_shr(int3 a, int n) { return int3(aurea_shr(a.x, n), aurea_shr(a.y, n), aurea_shr(a.z, n)); }
int4 aurea_shr(int4 a, int n) { return int4(aurea_shr(a.x, n), aurea_shr(a.y, n), aurea_shr(a.z, n), aurea_shr(a.w, n)); }
"""

def _slot_helper(name, decl, ret, fallback):
    # SkSL uniform arrays need constant indices: read slots through a
    # generated if-chain with literal indices (host contract:
    # scene_binding.h, 8 layer slots).
    body = " ".join(f"if (i == {i}) return {name}[{i}];" for i in range(8))
    return f"{decl}\n{ret} {name}_at(int i) {{ {body} return {fallback}; }}"

# Scene binding (3D batch): camera/light/null uniforms filled by the
# host (editor/host/patches/0006-scene-binding.patch, scene_binding.h).
# World space: comp pixels, origin top-left, +z toward the viewer.
# Unconnected slots report valid=false, so the 2D positioning paths the
# old stub forced still run until the user picks a layer.
SCENE_3D = "\n".join([
    "uniform float3 aurea_scene_camera_pos;",
    "uniform float3 aurea_scene_camera_right;",
    "uniform float3 aurea_scene_camera_down;",
    "uniform float3 aurea_scene_camera_forward;",
    "uniform float aurea_scene_camera_fov;",
    "uniform float aurea_scene_camera_focal;",
    "uniform float aurea_scene_camera_valid_f;",
    "uniform float aurea_scene_light_count_f;",
    "uniform float4 aurea_scene_light_pos[4];",
    "uniform float4 aurea_scene_light_dir[4];",
    "uniform float4 aurea_scene_light_color[4];",
    "uniform float4 screen;",
    _slot_helper("aurea_scene_layer_pos",
                 "uniform float4 aurea_scene_layer_pos[8];",
                 "float4", "float4(0.0)"),
    _slot_helper("aurea_scene_layer_axis0",
                 "uniform float3 aurea_scene_layer_axis0[8];",
                 "float3", "float3(1.0, 0.0, 0.0)"),
    _slot_helper("aurea_scene_layer_axis1",
                 "uniform float3 aurea_scene_layer_axis1[8];",
                 "float3", "float3(0.0, 1.0, 0.0)"),
    _slot_helper("aurea_scene_layer_axis2",
                 "uniform float3 aurea_scene_layer_axis2[8];",
                 "float3", "float3(0.0, 0.0, 1.0)"),
    _slot_helper("aurea_scene_layer_misc",
                 "uniform float4 aurea_scene_layer_misc[8];",
                 "float4", "float4(0.0)"),
    _slot_helper("aurea_scene_layer_color",
                 "uniform float4 aurea_scene_layer_color[8];",
                 "float4", "float4(1.0)"),
    """
bool aurea_layer_valid(int i) { return aurea_scene_layer_pos_at(i).w > 0.5; }
float3 aurea_layer_position(int i) { return aurea_scene_layer_pos_at(i).xyz; }
float3 aurea_layer_axis(int i, int a) {
    if (a == 0) return aurea_scene_layer_axis0_at(i);
    if (a == 1) return aurea_scene_layer_axis1_at(i);
    return aurea_scene_layer_axis2_at(i);
}
int aurea_layer_kind(int i) { return int(aurea_scene_layer_misc_at(i).x + 0.5); }
float aurea_layer_fov(int i) {
    float f = aurea_scene_layer_misc_at(i).y;
    return f > 0.0 ? f : aurea_scene_camera_fov;
}
float4x4 aurea_layer_matrix(int i) {
    return float4x4(float4(aurea_scene_layer_axis0_at(i), 0.0),
                    float4(aurea_scene_layer_axis1_at(i), 0.0),
                    float4(aurea_scene_layer_axis2_at(i), 0.0),
                    float4(aurea_scene_layer_pos_at(i).xyz, 1.0));
}
float3 aurea_camera_position() { return aurea_scene_camera_pos; }
float3 aurea_camera_right() { return aurea_scene_camera_right; }
float3 aurea_camera_down() { return aurea_scene_camera_down; }
float3 aurea_camera_forward() { return aurea_scene_camera_forward; }
float2 aurea_comp_px(float2 p) { return p * u_region.zw + u_region.xy; }
float3 aurea_world_to_view(float3 p) {
    float3 d = p - aurea_scene_camera_pos;
    return float3(dot(d, aurea_scene_camera_right),
                  dot(d, aurea_scene_camera_down),
                  dot(d, aurea_scene_camera_forward));
}
float3 aurea_world_to_comp(float3 p) {
    float3 v = aurea_world_to_view(p);
    float z = max(v.z, 1.0);
    float f = max(aurea_scene_camera_focal, 1.0);
    return float3(screen.z * 0.5 + f * v.x / z,
                  screen.w * 0.5 + f * v.y / z, v.z);
}
void aurea_ray(float2 p, out float3 ro, out float3 rd) {
    ro = aurea_scene_camera_pos;
    float2 px = screen.xy + p * size;
    float2 c = float2(screen.z, screen.w) * 0.5;
    rd = normalize(aurea_scene_camera_right * (px.x - c.x)
                 + aurea_scene_camera_down * (px.y - c.y)
                 + aurea_scene_camera_forward * max(aurea_scene_camera_focal, 1.0));
}
float3 aurea_world_pos(float2 p) {
    float3 ro; float3 rd;
    aurea_ray(p, ro, rd);
    float t = max(aurea_scene_camera_focal, 1.0)
            / max(dot(rd, aurea_scene_camera_forward), 1e-4);
    return ro + rd * t;
}
float3 aurea_normal(float2 p) { return float3(0.0, 0.0, 1.0); }
""",
])

# ---------------------------------------------------------------- helpers
def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)

def split_args(s):
    args, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            args.append(cur); cur = ""
        else:
            cur += ch
    args.append(cur)
    return [a.strip() for a in args]

def find_call(text, fname, start=0):
    """Yield (start, end_exclusive, args_str) for fname(...) calls."""
    i = start
    while True:
        m = re.search(r"(?<![\w.])" + re.escape(fname) + r"\s*\(", text[i:])
        if not m:
            return
        j = i + m.start()
        k = i + m.end() - 1  # at '('
        depth = 0
        while k < len(text):
            if text[k] == "(":
                depth += 1
            elif text[k] == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        yield j, k + 1, text[i + m.end():k]
        i = k + 1

def replace_calls(text, fname, fn, takes_pos=False, inner_first=False,
                  _base=0):
    """Replace fname(...) calls with fn(args[, pos]).

    With inner_first, nested calls of the same name inside an argument
    list are replaced before the enclosing call. Without it the outer
    call is yielded first and its arguments are never rescanned, so
    e.g. max(ceil(float(max(q_count, 1))), 1.0) kept the inner int
    max, which SkSL has no overload for. The replacement text itself
    is not rescanned either way.
    """
    out, last = [], 0
    for j, end, argstr in find_call(text, fname):
        if inner_first:
            paren = text.index("(", j)
            argstr = replace_calls(argstr, fname, fn, takes_pos,
                                   inner_first, _base + paren + 1)
        out.append(text[last:j])
        args = split_args(argstr)
        out.append(fn(args, _base + j) if takes_pos else fn(args))
        last = end
    out.append(text[last:])
    return "".join(out)

# ------------------------------------------------------- declarations
DECL_TYPES = {
    "int", "uint", "float", "double", "bool",
    "vec2", "vec3", "vec4", "ivec2", "ivec3", "ivec4",
    "uvec2", "uvec3", "uvec4", "bvec2", "bvec3", "bvec4",
    "dvec2", "dvec3", "dvec4",
    "mat2", "mat3", "mat4", "mat2x2", "mat3x3", "mat4x4",
    "mat2x3", "mat3x2", "mat2x4", "mat4x2", "mat3x4", "mat4x3",
    "sampler2D",
}

def scan_declarations(text):
    """All (pos, name, type) variable declarations, including every
    declarator of a comma list: `float q_x = f(), q_y = g();` and
    `int MZ_W, MZ_H;` declare q_y / MZ_H with the leading type.
    A regex for `type name` alone misses those, which made the
    scope-approximate type lookup fall back to an earlier same-name
    declaration of a different type (int loop variable vs float).
    Function definitions (type name '(') are not declarations; their
    parameters are matched as declarations in their own right.
    """
    decls = []
    for m in re.finditer(r"\b([A-Za-z_]\w*)\s+([A-Za-z_]\w*)", text):
        typ, name = m.groups()
        if typ not in DECL_TYPES:
            continue
        pos, i = m.start(), m.end()
        while True:
            j = i
            while j < len(text) and text[j] in " \t\n":
                j += 1
            if j < len(text) and text[j] == "(":
                break  # function definition/declaration, not a variable
            decls.append((pos, name, typ))
            i = j
            # array brackets after the name
            while i < len(text) and text[i] == "[":
                depth = 0
                while i < len(text):
                    if text[i] == "[":
                        depth += 1
                    elif text[i] == "]":
                        depth -= 1
                        if depth == 0:
                            i += 1
                            break
                    i += 1
                while i < len(text) and text[i] in " \t\n":
                    i += 1
            if i < len(text) and text[i] == "=" and \
                    text[i + 1:i + 2] != "=":
                i += 1
                depth = 0
                while i < len(text):
                    c = text[i]
                    if c in "([{":
                        depth += 1
                    elif c in ")]}":
                        if depth == 0:
                            break
                        depth -= 1
                    elif depth == 0 and c in ",;":
                        break
                    i += 1
            if i < len(text) and text[i] == ",":
                # Next declarator of the same declaration, unless it
                # starts a new typed declaration (function parameter
                # list: `int a, float b`).
                nm = re.match(r",\s*(?:(?:in|out|inout|const)\s+)?"
                              r"([A-Za-z_]\w*)", text[i:])
                if not nm or nm.group(1) in DECL_TYPES:
                    break
                name = nm.group(1)
                pos = i + nm.start(1)
                i = i + nm.end()
                continue
            break
    return decls

# ------------------------------------------------------------ preprocessor
def eval_pp_expr(expr, defines):
    expr = re.sub(r"defined\s*\(\s*(\w+)\s*\)",
                  lambda m: "1" if m.group(1) in defines else "0", expr)
    expr = re.sub(r"defined\s+(\w+)",
                  lambda m: "1" if m.group(1) in defines else "0", expr)
    def sub_id(m):
        v = defines.get(m.group(0))
        if isinstance(v, tuple):  # function macro in #if: treat as 0
            return "0"
        return str(v) if v is not None else "0"
    expr = re.sub(r"\b[A-Za-z_]\w*\b", sub_id, expr)
    expr = expr.replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"!(?!=)", " not ", expr)
    expr = re.sub(r"(\d+)u\b", r"\1", expr)
    try:
        tree = ast.parse(expr, mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Expression, ast.BoolOp, ast.BinOp,
                                     ast.UnaryOp, ast.Compare, ast.Constant,
                                     ast.And, ast.Or, ast.Not, ast.Add, ast.Sub,
                                     ast.Mult, ast.Div, ast.Mod, ast.Eq, ast.NotEq,
                                     ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.USub,
                                     ast.Load)):
                return False
        return bool(eval(compile(tree, "<pp>", "eval"), {"__builtins__": {}}))
    except Exception:
        return False

_MACRO_PAT_CACHE = {}

def expand_macros(text, defines, depth=0):
    if depth > 24 or not defines:
        return text
    changed = False
    # function-like macros first
    for name, val in list(defines.items()):
        if not isinstance(val, tuple):
            continue
        params, body = val
        def repl(args, params=params, body=body):
            out = body
            for p, a in zip(params, args):
                out = re.sub(r"(?<![\w.])" + re.escape(p) + r"(?![\w])",
                             "(" + a + ")", out)
            return "(" + out + ")"
        new = replace_calls(text, name, repl)
        if new != text:
            changed, text = True, new
    obj = {n: v for n, v in defines.items() if not isinstance(v, tuple)}
    if obj:
        key = tuple(sorted(obj.items()))
        pat = _MACRO_PAT_CACHE.get(key)
        if pat is None:
            pat = re.compile(r"(?<![\w.])(" +
                             "|".join(re.escape(n) for n in
                                      sorted(obj, key=len, reverse=True)) +
                             r")(?![\w])")
            if len(_MACRO_PAT_CACHE) > 64:
                _MACRO_PAT_CACHE.clear()
            _MACRO_PAT_CACHE[key] = pat
        new = pat.sub(lambda m: "(" + str(obj[m.group(1)]) + ")", text)
        if new != text:
            changed, text = True, new
    return expand_macros(text, defines, depth + 1) if changed else text

def preprocess(src, host_defines):
    """SkSL has no preprocessor: expand macros, evaluate conditionals."""
    defines = dict(host_defines)
    out_lines = []
    stack = []  # (parent_active, branch_taken, active)
    active = True
    src = re.sub(r"\\\n", " ", src)  # line continuations (macro bodies)
    for line in src.split("\n"):
        m = re.match(r"\s*#\s*(\w+)\s*(.*)$", line)
        if m:
            directive, rest = m.group(1), m.group(2).strip()
            if directive in ("if", "ifdef", "ifndef"):
                cond = (eval_pp_expr(rest, defines) if directive == "if"
                        else (rest.split()[0] in defines if rest else False))
                if directive == "ifndef":
                    cond = not cond
                stack.append([active, cond, active and cond])
                active = stack[-1][2]
            elif directive == "elif" and stack:
                top = stack[-1]
                cond = eval_pp_expr(rest, defines) if not top[1] else False
                top[2] = top[0] and cond
                top[1] = top[1] or cond
                active = top[2]
            elif directive == "else" and stack:
                top = stack[-1]
                top[2] = top[0] and not top[1]
                top[1] = True
                active = top[2]
            elif directive == "endif" and stack:
                stack.pop()
                active = stack[-1][2] if stack else True
            elif not active:
                pass
            elif directive == "define":
                fm = re.match(r"(\w+)\(([^)]*)\)\s*(.*)$", rest)
                if fm:
                    params = [p.strip() for p in fm.group(2).split(",") if p.strip()]
                    defines[fm.group(1)] = (params, fm.group(3))
                else:
                    om = re.match(r"(\w+)\s*(.*)$", rest)
                    if om:
                        defines[om.group(1)] = om.group(2) if om.group(2) else "1"
            elif directive == "undef":
                defines.pop(rest.split()[0] if rest else "", None)
            # version/extension/pragma/error: dropped
            continue
        if active:
            # Expand with the defines in effect at this line: a macro
            # must not rewrite text above its #define.
            out_lines.append(expand_macros(line, defines))
    return "\n".join(out_lines)

# ------------------------------------------------------- binary operators
def _operand_left(text, end):
    """Start index of the primary expression ending at end (exclusive)."""
    i = end
    while i > 0 and text[i - 1] in " \t\n":
        i -= 1
    while i > 0:
        c = text[i - 1]
        if c in ")]":
            open_c = "(" if c == ")" else "["
            depth = 0
            j = i - 1
            while j >= 0:
                if text[j] == c:
                    depth += 1
                elif text[j] == open_c:
                    depth -= 1
                    if depth == 0:
                        break
                j -= 1
            i = j
            # include callee / array name before the bracket
            while i > 0 and (text[i - 1].isalnum() or text[i - 1] in "_."):
                i -= 1
        elif c.isalnum() or c in "_.": 
            while i > 0 and (text[i - 1].isalnum() or text[i - 1] in "_."):
                i -= 1
        else:
            break
        # postfix chain continues only across .member / [..] / (..)
        j = i
        while j > 0 and text[j - 1] in " \t":
            j -= 1
        if j > 0 and text[j - 1] == ".":
            i = j - 1
            continue
        break
    return i

def _operand_right(text, start):
    """End index (exclusive) of the primary expression at start."""
    i = start
    while i < len(text) and text[i] in " \t\n":
        i += 1
    if i < len(text) and text[i] in "+-~!":
        i += 1
        while i < len(text) and text[i] in " \t":
            i += 1
    while i < len(text):
        c = text[i]
        if c in "([":
            close_c = ")" if c == "(" else "]"
            depth = 0
            while i < len(text):
                if text[i] == c:
                    depth += 1
                elif text[i] == close_c:
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
        elif c.isalnum() or c == "_":
            while i < len(text) and (text[i].isalnum() or text[i] == "_"):
                i += 1
        else:
            break
        # postfix: .member, [index], (call)
        j = i
        while j < len(text) and text[j] in " \t":
            j += 1
        if j < len(text) and text[j] == ".":
            i = j + 1
            continue
        if j < len(text) and text[j] in "([":
            i = j
            continue
        break
    return i

def replace_binary_op(text, op, helper):
    """Replace `a op b` with helper(a, b) for primary operands.
    Iterates so chained operators (a ^ b ^ c) fully convert."""
    for _ in range(24):
        new = _replace_binary_op_once(text, op, helper)
        if new == text:
            return text
        text = new
    return text

def _replace_binary_op_once(text, op, helper):
    out, last, i = [], 0, 0
    while True:
        j = text.find(op, i)
        if j < 0:
            break
        # skip compound/logical forms
        before = text[j - 1] if j > 0 else ""
        after = text[j + len(op)] if j + len(op) < len(text) else ""
        if before in "&|<>=" or after in "&|=":
            i = j + len(op)
            continue
        ls = _operand_left(text, j)
        re_ = _operand_right(text, j + len(op))
        if ls >= j or re_ <= j + len(op) or ls < last:
            i = j + len(op)
            continue
        left = text[ls:j].strip()
        right = text[j + len(op):re_].strip()
        if not left or not right:
            i = j + len(op)
            continue
        out.append(text[last:ls])
        out.append(f"{helper}({left}, {right})")
        last = re_
        i = re_
    out.append(text[last:])
    return "".join(out)

# ------------------------------------------------- shader-param functions
# SkSL forbids parameters of type 'shader', but the catalog's shared
# helpers take sampler2D arguments everywhere (fx_blur_tex(q_s, ...)).
# Specialize: clone each such function per concrete sampler passed at
# its call sites, drop the sampler parameter, and bind the sampler
# name directly in the clone body.
FUNC_RE = re.compile(
    r"(?m)^([ \t]*)((?:const\s+)?[A-Za-z_]\w*(?:\s*\[\s*\d+\s*\])?)\s+"
    r"([A-Za-z_]\w*)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*\{")

def parse_functions(text):
    """Top-level function definitions: name -> list of dicts with spans."""
    funcs = {}
    for m in FUNC_RE.finditer(text):
        # `else if (cond) {` matches the shape (ret=else, name=if);
        # keywords are never a return type or function name.
        if m.group(2).split()[-1] in ("if", "else", "for", "while",
                                      "return", "switch") or \
                m.group(3) in ("if", "else", "for", "while", "return",
                               "switch"):
            continue
        # brace-match the body
        k = m.end() - 1
        depth = 0
        while k < len(text):
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        params = []
        argstr = m.group(4).strip()
        if argstr and argstr != "void":
            for decl in split_args(argstr):
                pm = re.match(r"(?:(in|out|inout)\s+)?([A-Za-z_]\w*)\s+"
                              r"([A-Za-z_]\w*)\s*(\[\s*\d*\s*\])?$", decl)
                if pm:
                    params.append({"qual": pm.group(1) or "in",
                                   "type": pm.group(2), "name": pm.group(3),
                                   "array": bool(pm.group(4)), "decl": decl})
                else:
                    params.append({"qual": "in", "type": "?", "name": "?",
                                   "array": False, "decl": decl})
        funcs.setdefault(m.group(3), []).append({
            "ret": m.group(2), "name": m.group(3), "params": params,
            "start": m.start(), "body_start": m.end(), "end": k + 1,
            "body": text[m.end():k]})
    return funcs

def add_forward_prototypes(text, issues):
    """SkSL requires declaration before use. A helper defined below
    its first caller is an unknown identifier there, even though the
    GLSL source was ordered correctly: sampler-param specialization
    moves clones to the earliest specialized definition, which can
    land above helpers the clone body calls. Emit a prototype (named
    parameters, which SkSL accepts) immediately before the earliest
    caller for each function called before its definition. Functions
    never called before their definition get no prototype, so
    already-ordered shaders are unchanged.
    """
    funcs = parse_functions(text)
    if not funcs:
        return text
    all_defs = [d for defs in funcs.values() for d in defs]
    # (insert_pos, signature) -> prototype text
    # Prototypes already in the source count as declarations.
    existing = []
    for m in re.finditer(
            r"(?m)^[ \t]*(?:const\s+)?[A-Za-z_]\w*\s+([A-Za-z_]\w*)\s*"
            r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*;", text):
        if m.group(1) in funcs:
            argstr = m.group(2).strip()
            existing.append((m.start(), m.group(1),
                             len(split_args(argstr)) if argstr else 0))
    # signature -> earliest insertion position (one prototype each,
    # before the earliest caller; later callers see it too)
    wanted = {}

    def need(callee, arity, caller_pos, insert_pos):
        defs = [d for d in funcs.get(callee, [])
                if len(d["params"]) == arity]
        if not defs or any(d["start"] < caller_pos for d in defs):
            return
        if any(pos < caller_pos and name == callee and ar == arity
               for pos, name, ar in existing):
            return
        for d in defs:
            params = ", ".join(p["decl"] for p in d["params"])
            sig = f"{d['ret']} {callee}({params});"
            if sig not in wanted or insert_pos < wanted[sig]:
                wanted[sig] = insert_pos

    def calls_in(chunk):
        """(name, pos, arity) for every call-like identifier."""
        for m in re.finditer(r"(?<![\w.])([A-Za-z_]\w*)\s*\(", chunk):
            if m.group(1) not in funcs:
                continue
            k = m.end() - 1
            depth = 0
            while k < len(chunk):
                if chunk[k] == "(":
                    depth += 1
                elif chunk[k] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            argstr = chunk[m.end():k]
            yield m.group(1), m.start(), \
                len(split_args(argstr)) if argstr.strip() else 0

    for d in all_defs:
        for callee, _pos, arity in calls_in(d["body"]):
            if callee == d["name"]:
                continue  # recursion is a separate SkSL ban
            need(callee, arity, d["start"], d["start"])
    # Calls outside any function body (global initializers): insert
    # after the previous top-level ';' or '}' so a multi-line
    # initializer is not split.
    spans = sorted((d["start"], d["end"]) for d in all_defs)
    for callee, j, arity in calls_in(text):
        if any(s <= j < e for s, e in spans):
            continue
        before = [i for i in (text.rfind(";", 0, j),
                              text.rfind("}", 0, j)) if i >= 0]
        insert_pos = max(before) + 1 if before else 0
        need(callee, arity, j, insert_pos)
    if not wanted:
        return text
    issues.append("forward-prototype: " + ", ".join(sorted(
        {sig.split("(")[0].split()[-1] for sig in wanted})))
    by_pos = {}
    for sig, pos in wanted.items():
        by_pos.setdefault(pos, []).append(sig)
    for pos in sorted(by_pos, reverse=True):
        protos = "\n".join(sorted(by_pos[pos])) + "\n"
        if pos > 0 and text[pos - 1] not in " \t\n":
            protos = "\n" + protos
        text = text[:pos] + protos + text[pos:]
    return text

def specialize_shader_params(text, issues, known_samplers=()):
    known_samplers = set(known_samplers)
    for _round in range(12):
        funcs = parse_functions(text)
        targets = {name: defs for name, defs in funcs.items()
                   if any(p["type"] == "sampler2D"
                          for d in defs for p in d["params"])}
        if not targets:
            return text
        shader_param_names = {p["name"] for defs in targets.values()
                              for d in defs for p in d["params"]
                              if p["type"] == "sampler2D"}
        # Collect call sites outside the definitions themselves.
        def_spans = [(d["start"], d["end"]) for defs in funcs.values()
                      for d in defs]
        def in_def(pos, own=None):
            return any(s <= pos < e for s, e in def_spans)
        clones = {}   # (name, sampler tuple) -> clone name
        replacements = []  # (start, end, new_text)
        skipped_names = set()
        for name, defs in targets.items():
            for j, end, argstr in find_call(text, name):
                if in_def(j):
                    # call inside some function body: still a real call
                    # unless it is the definition header itself
                    if any(d["start"] <= j < d["body_start"] for d in defs):
                        continue
                args = split_args(argstr) if argstr.strip() else []
                # pick overload by arg count
                cand = [d for d in defs if len(d["params"]) == len(args)]
                if len(cand) != 1:
                    issues.append(f"shader-param-overload: {name} "
                                  f"{len(args)} args, {len(cand)} candidates")
                    continue
                d = cand[0]
                sampler_args = []
                ok = True
                for p, a in zip(d["params"], args):
                    if p["type"] == "sampler2D":
                        if re.fullmatch(r"[A-Za-z_]\w*", a.strip()):
                            sampler_args.append(a.strip())
                        else:
                            ok = False
                if not ok:
                    issues.append(f"shader-param-expr: {name} called with "
                                  "non-identifier sampler")
                    continue
                if any(a in shader_param_names and a not in known_samplers
                       for a in sampler_args):
                    # Nested: the enclosing function must be specialized
                    # first, substituting a concrete sampler here.
                    skipped_names.add(name)
                    continue
                key = (name, tuple(sampler_args), len(args))
                if key not in clones:
                    suffix = "__" + "_".join(sampler_args)
                    clones[key] = (name + suffix, d, sampler_args)
                kept = [a for p, a in zip(d["params"], args)
                        if p["type"] != "sampler2D"]
                replacements.append(
                    (j, end, f"{clones[key][0]}({', '.join(kept)})"))
        if not replacements:
            # No resolvable calls: definitions with no call sites at
            # all are dead helpers (shared block) and can be dropped;
            # definitions with unresolvable calls stay and are reported.
            called = set()
            target_spans = [(d["start"], d["end"])
                            for defs in targets.values() for d in defs]
            for name, defs in targets.items():
                for j, end, argstr in find_call(text, name):
                    if any(d["start"] <= j < d["body_start"] for d in defs):
                        continue
                    if any(s <= j < e for s, e in target_spans):
                        continue  # only called from another target
                    called.add(name)
            dead = [n for n in targets if n not in called]
            if dead:
                spans = [(d["start"], d["end"]) for n in dead
                         for d in targets[n]]
                for s, e in sorted(spans, reverse=True):
                    text = text[:s] + text[e:]
                if len(dead) == len(targets):
                    return text
                continue
            issues.append("shader-param-unresolved: " +
                          ", ".join(sorted(targets)))
            return text
        # Apply call replacements back-to-front.
        for j, end, new in sorted(replacements, reverse=True):
            text = text[:j] + new + text[end:]
        # Remove original definitions; insert clones where the first
        # original definition was (SkSL needs declaration before use,
        # and clone bodies only call helpers declared before them).
        funcs = parse_functions(text)
        cloned_names = {key[0] for key in clones}
        spans = []
        for name in targets:
            if name not in cloned_names or name in skipped_names:
                continue  # nested calls remain: keep for the next round
            for d in funcs.get(name, []):
                spans.append((d["start"], d["end"]))
        clone_starts = [d["start"] for name in cloned_names
                        for d in funcs.get(name, [])]
        insert_at = min([s for s, _e in spans] + clone_starts) \
            if spans or clone_starts else len(text)
        for s, e in sorted(spans, reverse=True):
            text = text[:s] + text[e:]
        insert_at -= sum(e - s for s, e in spans if s < insert_at)
        clone_src = []
        for (name, samplers, _n), (clone_name, d0, sampler_args) in \
                clones.items():
            # Fresh body: call replacements inside the definition
            # (nested shader-param calls) must be reflected.
            fresh = [x for x in funcs.get(name, [])
                     if len(x["params"]) == len(d0["params"])]
            d = fresh[0] if fresh else d0
            body = d["body"]
            kept_params = []
            si = 0
            for p in d["params"]:
                if p["type"] == "sampler2D":
                    body = re.sub(r"(?<![\w.])" + re.escape(p["name"]) +
                                  r"(?![\w])", sampler_args[si], body)
                    si += 1
                else:
                    kept_params.append(p["decl"])
            if re.search(rf"\b{re.escape(clone_name)}\s*\([^)]*\)\s*{{",
                         text):
                continue  # clone already emitted in an earlier round
            clone_src.append(f"{d['ret']} {clone_name}"
                             f"({', '.join(kept_params)}) {{{body}}}\n")
        text = text[:insert_at] + "".join(clone_src) + text[insert_at:]
    issues.append("shader-param-rounds-exceeded")
    return text

# ------------------------------------------------------------ shader pass
def convert_shader(src, manifest, pass_index, param_uniforms, pass_inputs,
                   textures, renames):
    issues = []
    uses = manifest.get("uses") or []
    host_defines = {
        "AUREA_PLUGIN": "1",
        "AUREA_PASS_INDEX": str(pass_index),
        "AUREA_PASS_COUNT": str(len(manifest.get("passes") or [])),
        "AUREA_COLOR_SRGB": "1" if manifest.get("colorSpace") == "srgb" else "0",
        "AUREA_COMPUTE_VALID": "0",
    }
    if "history" in uses:
        host_defines["AUREA_HISTORY"] = "1"
    if "audio" in uses:
        host_defines["AUREA_AUDIO"] = "1"
    if manifest.get("sceneDepth"):
        host_defines["AUREA_DEPTH_VALID"] = "true"
    for pid, uname in renames.items():
        host_defines[pid] = uname
    for p in manifest.get("params") or []:
        if p["type"] == "layerImage":
            host_defines[p["id"] + "_connected"] = \
                f"({p['id']}_connected_f > 0.5)"
    if manifest.get("compute"):
        # Batch 6: the state buffer is supplied at runtime by the host
        # (patch 0007), so the compile-time AUREA_COMPUTE_VALID gate
        # becomes a runtime test on aurea_sim_valid_f. At 0 the shader
        # keeps its analytic fragment fallback exactly; at 1 the
        # aurea_load_<buffer>() reads below return host state.
        src = re.sub(
            r"^[ \t]*#\s*if\s+AUREA_COMPUTE_VALID[ \t]*\n(.*?)^[ \t]*#\s*endif[ \t]*$",
            r"if (aurea_sim_valid_f > 0.5) {\n\1\n}",
            src, flags=re.M | re.S)
    out = preprocess(strip_comments(src), host_defines)

    # Engine symbols -> host uniforms / helpers.
    out = out.replace("aurea.region", "u_region")
    out = out.replace("aurea.resolution", "u_resolution")
    out = out.replace("aurea.layer", "u_layer")
    out = re.sub(r"aurea\.time\.x", "time", out)
    out = re.sub(r"aurea\.time\.y", "u_frame", out)
    out = re.sub(r"aurea\.time\.z", "u_fps", out)
    out = re.sub(r"aurea\.time\.w", "0.0", out)
    out = re.sub(r"\bgl_FragCoord\b", "u_fragcoord", out)
    out = re.sub(r"\btranspose\s*\(", "aurea_transpose(", out)
    out = re.sub(r"(?<![\w.])tanh\s*\(", "aurea_tanh(", out)
    out = re.sub(r"(?<![\w.])round\s*\(", "aurea_round(", out)
    # Source sampler is the host 'image' input, including when passed
    # as a function argument.
    out = re.sub(r"(?<![\w.])aurea_source(?![\w])", "image", out)
    known = {"image", "aurea_history"} | set(pass_inputs) | set(textures) | \
        {p["id"] for p in manifest.get("params") or []
         if p["type"] == "layerImage"}
    out = specialize_shader_params(out, issues, known)
    # Derivatives have no SkSL equivalent in RuntimeEffect.
    if re.search(r"\b(dFdx|dFdy|fwidth)\s*\(", out):
        issues.append("derivative-approx: dFdx/dFdy/fwidth replaced")
        out = replace_calls(out, "dFdx", lambda a: "0.0")
        out = replace_calls(out, "dFdy", lambda a: "0.0")
        out = replace_calls(out, "fwidth", lambda a: "0.001")
    out = replace_calls(out, "isnan", lambda a: f"({a[0]} != {a[0]})")
    out = replace_calls(out, "isinf",
                        lambda a: f"(abs({a[0]}) > 3.4028235e38)")

    known_samplers = {"aurea_source": "image"}
    for name in pass_inputs:
        known_samplers[name] = name
    for name in textures:
        known_samplers[name] = name
    for p in manifest.get("params") or []:
        if p["type"] == "layerImage":
            known_samplers[p["id"]] = p["id"]
    if "history" in uses:
        known_samplers["aurea_history"] = "aurea_history"

    def sample_fn(args):
        sampler, uv = args[0].strip(), args[1]
        name = known_samplers.get(sampler, sampler)
        if sampler in textures:
            # Package textures bind through the host images path (Repeat
            # tiling + unit local matrix Scale(1/w, 1/h)), which maps a
            # normalized eval(uv) onto texture pixels -- the same
            # convention native image effects use. eval(uv * size) would
            # be scaled by pass size * texture size and wrap into noise.
            return f"{name}.eval({uv})"
        return f"{name}.eval(({uv}) * size)"
    out = replace_calls(out, "textureLod", sample_fn)
    out = replace_calls(out, "texture", sample_fn)

    def texel_fn(args):
        sampler = args[0].strip()
        name = known_samplers.get(sampler, sampler)
        return f"{name}.eval(float2({args[1]}) + float2(0.5))"
    if re.search(r"\btexelFetch\s*\(", out):
        out = replace_calls(out, "texelFetch", texel_fn)

    def texsize_fn(args):
        sampler = args[0].strip()
        if sampler in known_samplers and sampler != "aurea_source":
            return f"int2({known_samplers[sampler]}_size)"
        if sampler == "aurea_source":
            return "int2(u_layer.xy)"
        issues.append("textureSize-approx: sampler param size unknown, "
                      "pass size used")
        return "int2(size)"
    if re.search(r"\btextureSize\s*\(", out):
        out = replace_calls(out, "textureSize", texsize_fn)
    if re.search(r"\btexture\w*\s*\(", out):
        issues.append("unconverted texture sampling remains")

    # Integer bit operators (compound first, then simple binary shapes).
    out = re.sub(r"(\b\w+)\s*\^=\s*([^;]+);",
                 r"\1 = aurea_bit_xor(\1, \2);", out)
    out = re.sub(r"(\b\w+)\s*&=(?!=)\s*([^;]+);",
                 r"\1 = aurea_bit_and(\1, \2);", out)
    out = re.sub(r"(\b\w+)\s*\|=(?!=)\s*([^;]+);",
                 r"\1 = aurea_bit_or(\1, \2);", out)
    out = re.sub(r"(\b\w+)\s*<<=\s*([^;]+);",
                 r"\1 = aurea_shl(\1, \2);", out)
    out = re.sub(r"(\b\w+)\s*>>=\s*([^;]+);",
                 r"\1 = aurea_shr(\1, \2);", out)
    out = replace_binary_op(out, ">>", "aurea_shr")
    out = replace_binary_op(out, "<<", "aurea_shl")
    out = replace_binary_op(out, "&", "aurea_bit_and")
    out = replace_binary_op(out, "^", "aurea_bit_xor")
    out = replace_binary_op(out, "|", "aurea_bit_or")
    out = re.sub(r"~([\w.]+)", r"aurea_bit_not(\1)", out)
    if re.search(r"<<|>>|(?<![&])&(?![&=])|(?<![|])\|(?![|=])|\^", out):
        issues.append("bitop-remaining: complex bit expression not converted")

    # Array constructors in declarations: float a[3] = float[3](x,y,z);
    # (possibly multi-line; SkSL forbids array initializers)
    global_inits = []
    decl_re = re.compile(
        r"(?m)^([ \t]*)(?:const\s+)?(float|int|vec2|vec3|vec4|ivec2|ivec3|"
        r"ivec4)\s+(\w+)\s*\[\s*(\w+)\s*\]\s*=\s*(?:float|int|vec2|vec3|"
        r"vec4|ivec2|ivec3|ivec4)\s*\[\s*\w*\s*\]\s*\(")
    while True:
        m = decl_re.search(out)
        if not m:
            break
        indent, typ, name, size = m.groups()
        k = m.end() - 1
        depth = 0
        while k < len(out):
            if out[k] == "(":
                depth += 1
            elif out[k] == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        args = split_args(out[m.end():k])
        end = k + 1
        while end < len(out) and out[end] in " \t":
            end += 1
        if end < len(out) and out[end] == ";":
            end += 1
        lines = [f"{indent}{typ} {name}[{size}];"]
        brace_depth = out[:m.start()].count("{") - out[:m.start()].count("}")
        for i, a in enumerate(args):
            if brace_depth == 0:
                global_inits.append(f"{name}[{i}] = {a};")
            else:
                lines.append(f"{indent}{name}[{i}] = {a};")
        out = out[:m.start()] + "\n".join(lines) + out[end:]
    # Remaining standalone array constructors cannot be expressed.
    if re.search(r"\b(?:float|int|vec2|vec3|vec4)\s*\[\s*\w*\s*\]\s*\(", out):
        issues.append("array-constructor-remaining")

    # Integer % and int max/min/clamp have no SkSL form. Plugin
    # parameters are float uniforms even when typed int/enum, so they
    # do not count as int expressions.
    out = re.sub(r"(\b\w+)\s*%=\s*([^;]+);", r"\1 = aurea_imod(\1, \2);", out)
    out = replace_binary_op(out, "%", "aurea_imod")
    def int_lit(s):
        return re.fullmatch(r"-?\d+", s.strip()) is not None
    def float_lit(s):
        return re.search(r"\d+\.\d*|\.\d+|\de[+-]?\d+", s) is not None
    # Every declarator counts, including comma lists (`int MZ_W,
    # MZ_H;`, `float q_x = ..., q_y = ...;`): missing the later
    # declarators made type_at fall back to an earlier same-name
    # declaration of another type in another scope.
    scanned_decls = scan_declarations(out)
    int_vars = {name for _pos, name, typ in scanned_decls if typ == "int"}
    param_ids = {p["id"] for p in manifest.get("params") or []}
    int_vars -= param_ids
    # Same name as a float function parameter: not reliably int.
    float_params = set()
    for defs in parse_functions(out).values():
        for d in defs:
            for p in d["params"]:
                if p["type"] in ("float", "vec2", "vec3", "vec4"):
                    float_params.add(p["name"])
    int_vars_all = set(int_vars)
    int_vars -= float_params
    # Scope-approximate types: nearest preceding declaration wins.
    decl_types = list(scanned_decls)
    for defs in parse_functions(out).values():
        for d in defs:
            for p in d["params"]:
                decl_types.append((d["start"], p["name"], p["type"]))
    decl_types.sort()
    def type_at(name, pos):
        found = None
        for dpos, dname, dtype in decl_types:
            if dpos >= pos:
                break
            if dname == name:
                found = dtype
        return found
    int_funcs = {name for name, defs in parse_functions(out).items()
                 if any(d["ret"] == "int" for d in defs)}
    # Scalar int helpers already emitted by earlier rewrites; their
    # result is int whatever their (int) arguments look like.
    int_helpers = ("aurea_imax", "aurea_imin", "aurea_iclamp",
                   "aurea_iabs", "aurea_isign", "aurea_imod",
                   "aurea_bit_and", "aurea_bit_or", "aurea_bit_xor",
                   "aurea_bit_not", "aurea_shl", "aurea_shr")
    def split_ternary(s):
        """(then, else) if s has a top-level ?:, else None. The
        condition does not decide the result type, so float
        parameters/literals in it must not veto an int result:
        `MZ_W + MZ_H * (int(algorithm + 0.5) == 1 ? MZ_W / 2 : 1)`.
        """
        depth, qpos = 0, None
        for i, c in enumerate(s):
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif c == "?" and depth == 0:
                qpos = i
                break
        if qpos is None:
            return None
        depth, nested = 0, 0
        for i in range(qpos + 1, len(s)):
            c = s[i]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif depth == 0 and c == "?":
                nested += 1
            elif depth == 0 and c == ":":
                if nested == 0:
                    return s[qpos + 1:i], s[i + 1:]
                nested -= 1
        return None
    def is_int_expr(s, pos=0):
        s = s.strip()
        # Strip int casts and calls to int-returning functions
        # wherever they appear (their arguments may be float):
        # `int(algorithm + 0.5) == 1 ? ...` is not a float expr.
        s = replace_calls(s, "int", lambda a: "0", inner_first=True)
        for fn in int_funcs | set(int_helpers):
            if fn in s:
                s = replace_calls(s, fn, lambda a: "0", inner_first=True)
        ternary = split_ternary(s)
        if ternary is not None:
            return is_int_expr(ternary[0], pos) and \
                is_int_expr(ternary[1], pos)
        # Parenthesized ternary subexpressions: replace each with an
        # int/float marker by its branches, then re-judge the rest.
        def paren_ternaries(t):
            out_t, i = [], 0
            while i < len(t):
                if t[i] != "(":
                    out_t.append(t[i])
                    i += 1
                    continue
                depth, k = 0, i
                while k < len(t):
                    if t[k] == "(":
                        depth += 1
                    elif t[k] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                inner = paren_ternaries(t[i + 1:k])
                branches = split_ternary(inner)
                if branches is not None:
                    out_t.append("0" if is_int_expr(branches[0], pos)
                                 and is_int_expr(branches[1], pos)
                                 else "0.0")
                else:
                    out_t.append("(" + inner + ")")
                i = k + 1
            return "".join(out_t)
        s2 = paren_ternaries(s)
        if s2 != s:
            return is_int_expr(s2, pos)
        if float_lit(s):
            return False
        def swizzle(m):
            return m.group(1) if type_at(m.group(1), pos) in \
                ("ivec2", "ivec3", "ivec4") else m.group(0)
        s_nodot = re.sub(r"\b(\w+)\.[xyzw]\b", swizzle, s)
        if "." in re.sub(r"\d+\.\d*", "", s_nodot):
            return False
        idents = re.findall(r"[A-Za-z_]\w*", s_nodot)
        return all(type_at(i, pos) == "int" or
                   type_at(i, pos) in ("ivec2", "ivec3", "ivec4")
                   for i in idents)
    def ivec_dim(s, pos=0):
        """Dimension if s is an int-vector expression, else None."""
        s = s.strip()
        m = re.match(r"(?:ivec|int)([234])\s*\(", s)
        if m:
            return m.group(1)
        m = re.match(r"aurea_(?:imax|imin|iclamp)([234])\s*\(", s)
        if m:
            return m.group(1)
        if re.fullmatch(r"[A-Za-z_]\w*", s):
            t = type_at(s, pos)
            return t[-1] if t in ("ivec2", "ivec3", "ivec4") else None
        m = re.match(r"aurea_(?:bit_and|bit_or|bit_xor|bit_not|shl|shr)"
                     r"\s*\((.*)\)\s*$", s, flags=re.S)
        if m:
            for a in split_args(m.group(1)):
                dim = ivec_dim(a, pos)
                if dim:
                    return dim
        return None
    def mm_fn(fname, helper):
        def mm(args, pos=0):
            if len(args) == 2:
                dim = ivec_dim(args[0], pos) or ivec_dim(args[1], pos)
                if dim:
                    conv = [a if ivec_dim(a, pos) == dim
                            else f"int{dim}({a})" for a in args]
                    return f"{helper}{dim}({', '.join(conv)})"
                if is_int_expr(args[0], pos) and \
                        is_int_expr(args[1], pos):
                    return f"{helper}({args[0]}, {args[1]})"
                # GLSL allows max(int_expr, 1.0) via implicit
                # conversion; SkSL does not, and the literal is
                # integral, so the int helper is exact.
                for a, b in ((0, 1), (1, 0)):
                    if is_int_expr(args[a], pos) and re.fullmatch(
                            r"-?\d+\.0+", args[b].strip()):
                        conv = list(args)
                        conv[b] = str(int(float(args[b])))
                        return f"{helper}({conv[0]}, {conv[1]})"
                args = [a + ".0" if int_lit(a) else a for a in args]
            return f"{fname}({', '.join(args)})"
        return mm
    def clamp_fn(args, pos=0):
        if len(args) == 3:
            dim = next((ivec_dim(a, pos) for a in args
                        if ivec_dim(a, pos)), None)
            if dim:
                conv = [a if ivec_dim(a, pos) == dim
                        else f"int{dim}({a})" for a in args]
                return f"aurea_iclamp{dim}({', '.join(conv)})"
            if all(is_int_expr(a, pos) for a in args):
                return f"aurea_iclamp({', '.join(args)})"
            if is_int_expr(args[0], pos) and all(
                    re.fullmatch(r"-?\d+(\.0+)?", a.strip())
                    for a in args[1:]):
                return (f"aurea_iclamp({args[0]}, "
                        f"{int(float(args[1]))}, {int(float(args[2]))})")
            args = [args[0]] + [a + ".0" if int_lit(a) else a
                                for a in args[1:]]
        return f"clamp({', '.join(args)})"
    def abs_fn(fname, helper):
        def aa(args, pos=0):
            if len(args) == 1 and not ivec_dim(args[0], pos) and \
                    is_int_expr(args[0], pos):
                return f"{helper}({args[0]})"
            return f"{fname}({', '.join(args)})"
        return aa
    # Two rounds, innermost-first within each name: an outer call may
    # only become recognizably int after an inner call of a different
    # name converts (max(abs(q_i), 1)), and a same-name inner call
    # must convert before its enclosing float call is judged
    # (max(ceil(float(max(q_count, 1))), 1.0)).
    for _round in range(2):
        for fname, helper in (("max", "aurea_imax"),
                              ("min", "aurea_imin")):
            out = replace_calls(out, fname, mm_fn(fname, helper),
                                takes_pos=True, inner_first=True)
        out = replace_calls(out, "clamp", clamp_fn, takes_pos=True,
                            inner_first=True)
        for fname, helper in (("abs", "aurea_iabs"),
                              ("sign", "aurea_isign")):
            out = replace_calls(out, fname, abs_fn(fname, helper),
                                takes_pos=True, inner_first=True)
    # int variable compared with a float parameter / float literal
    if int_vars_all and param_ids:
        iv = "|".join(re.escape(v) for v in sorted(int_vars_all, key=len,
                                                    reverse=True))
        pv = "|".join(re.escape(v) for v in sorted(param_ids, key=len,
                                                    reverse=True))
        out = re.sub(rf"(?<![\w.])({iv})(?![\w])\s*(>=|<=|>|<|==|!=)\s*"
                     rf"({pv})(?![\w])", r"float(\1) \2 \3", out)
        out = re.sub(rf"(?<![\w.])({pv})(?![\w])\s*(>=|<=|>|<|==|!=)\s*"
                     rf"({iv})(?![\w])", r"\1 \2 float(\3)", out)

    # SkSL loops: constant initializer, condition compared against a
    # constant. Non-constant ascending bounds/initializers become a
    # constant range plus continue/break guards. Descending loops
    # with a non-constant initializer or bound (SkSL rejects both;
    # constant descending loops unroll and are left alone) become an
    # ascending counter with the descending variable recomputed per
    # iteration:
    #   for (int j = n - 1; j >= 1; --j) body
    #   -> { int j__desc_init = (n - 1);
    #        for (int j__desc_k = 0; j__desc_k < 8192; ++j__desc_k) {
    #          int j = j__desc_init - j__desc_k;
    #          if (!(j >= 1)) break; body } }
    # The initializer is captured once (as in the original), the
    # bound/extra condition is re-evaluated per iteration (as in the
    # original), and continue/break keep their meaning. A body that
    # assigns to the loop variable (or passes it to an out/inout
    # parameter) would lose that assignment, so such loops are left
    # unconverted and reported instead of silently changing meaning.
    # The 8192 cap matches the ascending guard cap.
    def fix_loops(text):
        const_idents = {name for _pos, name, typ in scan_declarations(text)
                        if typ == "int" and re.search(
                            r"\bconst\s+int\s+" + re.escape(name) +
                            r"\s*=", text)}
        const_idents |= set(re.findall(r"\bconst\s+int\s+(\w+)\s*=", text))

        def is_const_int(expr):
            expr = expr.strip()
            if re.fullmatch(r"-?\d+", expr):
                return True
            idents = re.findall(r"[A-Za-z_]\w*", expr)
            return (bool(idents) or bool(re.search(r"\d", expr))) \
                and all(i in const_idents for i in idents) \
                and not re.search(r"[^\w\s+\-*/()]", expr)

        def split_extra(bound):
            depth = 0
            for i in range(len(bound) - 1):
                if bound[i] in "([{":
                    depth += 1
                elif bound[i] in ")]}":
                    depth -= 1
                elif depth == 0 and bound[i:i + 2] in ("&&", "||"):
                    return bound[:i].strip(), \
                        (bound[i:i + 2], bound[i + 2:].strip())
            return bound, None

        def body_span(k):
            """(inner_text, end_exclusive, braced) for the loop body
            after the header closing paren at k, or None."""
            b = k + 1
            while b < len(text) and text[b] in " \t\n":
                b += 1
            if b < len(text) and text[b] == "{":
                depth, e = 0, b
                while e < len(text):
                    if text[e] == "{":
                        depth += 1
                    elif text[e] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    e += 1
                if e >= len(text):
                    return None
                return text[b + 1:e], e + 1, True
            semi = text.find(";", b)
            if semi < 0:
                return None
            return text[b:semi + 1], semi + 1, False

        def var_assigned(body, var):
            for m in re.finditer(
                    r"(?<![\w.])" + re.escape(var) +
                    r"\s*(?:\+\+|--|\+=|-=|\*=|/=|=(?!=))", body):
                before = body[:m.start()].rstrip()
                if re.search(r"\b(?:int|float|vec[234]|ivec[234])$",
                             before):
                    continue  # shadowing declaration, not assignment
                return True
            if re.search(r"(?:\+\+|--)\s*" + re.escape(var) +
                         r"(?![\w])", body):
                return True
            # Passed to an out/inout parameter of a user function.
            for defs in parse_functions(text).values():
                for d in defs:
                    out_idx = [i for i, p in enumerate(d["params"])
                               if p["qual"] in ("out", "inout")]
                    if not out_idx:
                        continue
                    for _j, _e, argstr in find_call(body, d["name"]):
                        args = split_args(argstr)
                        if any(i < len(args) and args[i].strip() == var
                               for i in out_idx):
                            return True
            return False

        out_parts, last = [], 0
        for m in re.finditer(r"\bfor\s*\(", text):
            if m.start() < last:
                continue
            k = m.end() - 1
            depth = 0
            while k < len(text):
                if text[k] == "(":
                    depth += 1
                elif text[k] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            header = text[m.end():k]
            parts = header.split(";")
            if len(parts) != 3:
                continue
            init_m = re.match(r"\s*int\s+(\w+)\s*=\s*(.+?)\s*$", parts[0])
            if not init_m:
                continue
            var, init = init_m.groups()
            if split_args(init) != [init]:
                issues.append("loop-multi-declarator-unconverted: "
                              f"for (int {var} = {init}; ...)")
                continue
            cond_m = re.match(re.escape(var) + r"\s*(<=?|>=?)\s*(.+)$",
                              parts[1].strip())
            if not cond_m:
                continue
            op, bound = cond_m.groups()
            bound, extra = split_extra(bound.strip())
            step = parts[2].strip()
            if op in (">", ">="):
                # Descending. Constant init+bound unrolls in SkSL;
                # leave it (and its exact semantics) alone.
                if is_const_int(init) and is_const_int(bound):
                    continue
                step_m = re.fullmatch(
                    r"(?:--\s*" + re.escape(var) + r"|" + re.escape(var) +
                    r"\s*--)", step)
                dec_m = re.fullmatch(re.escape(var) + r"\s*-=\s*(.+)$",
                                     step) or re.fullmatch(
                    re.escape(var) + r"\s*=\s*" + re.escape(var) +
                    r"\s*-\s*(.+)$", step)
                if step_m:
                    step_expr = "1"
                elif dec_m and is_const_int(dec_m.group(1)):
                    step_expr = f"({dec_m.group(1).strip()})"
                else:
                    issues.append("descending-loop-step-unconverted: "
                                  f"for (int {var} = {init}; {var} {op} "
                                  f"{bound}; {step})")
                    continue
                span = body_span(k)
                if span is None:
                    continue
                body, body_end, _braced = span
                if var_assigned(body, var):
                    issues.append("descending-loop-var-assigned: "
                                  f"for (int {var} = {init}; {var} {op} "
                                  f"{bound}; {step})")
                    continue
                init_name = var + "__desc_init"
                while init_name in text:
                    init_name += "_"
                counter = var + "__desc_k"
                while counter in text:
                    counter += "_"
                if extra and extra[0] == "||":
                    guard = (f"if (!(({var} {op} ({bound})) || "
                             f"({extra[1]}))) break;")
                else:
                    guard = f"if (!({var} {op} ({bound}))) break;"
                    if extra:
                        guard += f" if (!({extra[1]})) break;"
                # Nested loops inside the body still need fixing;
                # this replacement consumes the whole body span.
                inner = fix_loops(body)
                out_parts.append(text[last:m.start()])
                out_parts.append(
                    f"{{ int {init_name} = ({init}); "
                    f"for (int {counter} = 0; {counter} < 8192; "
                    f"++{counter}) {{ int {var} = {init_name} - "
                    f"{counter} * {step_expr}; {guard} {inner} }} }}")
                last = body_end
                continue
            guards = []
            new_init = init
            if not re.fullmatch(r"-?\d+", init):
                # Start below any plausible init; guard skips to init.
                new_init = "-4096"
                guards.append(f"if ({var} < ({init})) continue;")
            if not re.fullmatch(r"-?\d+", bound) and \
                    bound not in const_idents:
                guards.append(f"if (!({var} {op} ({bound}))) break;")
                bound = "8192"
            if extra:
                if extra[0] == "&&":
                    guards.append(f"if (!({extra[1]})) break;")
                else:
                    guards.append(f"if ({var} {op} ({bound}) && "
                                  f"!({extra[1]})) break;")
                    bound = "8192"
            if not guards:
                continue
            span = body_span(k)
            if span is None:
                continue
            body, body_end, braced = span
            new_header = (f"for (int {var} = {new_init}; {var} {op} "
                          f"({bound}); {step})")
            out_parts.append(text[last:m.start()])
            if braced:
                out_parts.append(new_header + " { " + " ".join(guards))
                last = body_end - len(body) - 1
            else:
                out_parts.append(new_header + " { " + " ".join(guards) +
                                 " " + body + " }")
                last = body_end
        out_parts.append(text[last:])
        return "".join(out_parts)
    out = fix_loops(out)

    def hex_lit(m):
        v = int(m.group(1), 16)
        return str(v - 4294967296 if v >= 2147483648 else v)
    out = re.sub(r"\b0x([0-9a-fA-F]+)u?\b", hex_lit, out)
    out = re.sub(r"(\d+)u\b", r"\1", out)
    for pat, rep in TYPE_MAP:
        out = re.sub(pat, rep, out)

    # SkSL index expressions must be constant (loop indices are
    # unrolled and allowed). Rewrite other dynamic indexing of
    # known-size arrays/vectors/matrices as a select chain.
    const_ints = {m.group(1): int(m.group(2)) for m in re.finditer(
        r"\bconst\s+int\s+(\w+)\s*=\s*(\d+)\s*;", out)}
    decls_by_name = {}
    for m in re.finditer(
            r"\b(float2|float3|float4|float2x2|float3x3|float4x4|float|int)"
            r"\s+(\w+)\s*(?:\[\s*(\w+)\s*\])?\s*(?=[=;,)])", out):
        typ, name, arr = m.groups()
        if arr:
            n = int(arr) if arr.isdigit() else const_ints.get(arr)
        elif typ in ("float2", "float2x2"):
            n = 2
        elif typ in ("float3", "float3x3"):
            n = 3
        elif typ in ("float4", "float4x4"):
            n = 4
        else:
            n = None
        if n:
            decls_by_name.setdefault(name, []).append(
                (m.start(), n, bool(arr)))
    def size_at(name, pos):
        cand = [d for d in decls_by_name.get(name, []) if d[0] < pos]
        if not cand:
            return None
        arrays = [d for d in cand if d[2]]
        return (arrays[-1] if arrays else cand[-1])[1]
    loop_vars = set(re.findall(r"\bfor\s*\(\s*int\s+(\w+)", out))
    def select_chain(name, expr, lo, hi):
        # balanced tree: linear chains exceed SkSL parse depth at 32
        if hi - lo == 1:
            return f"{name}[{lo}]"
        mid = (lo + hi) // 2
        return (f"(({expr}) < {mid} ? {select_chain(name, expr, lo, mid)}"
                f" : {select_chain(name, expr, mid, hi)})")
    def dyn_index(text):
        out_parts, last, changed = [], 0, False
        for m in re.finditer(r"(?<![\w.])(\w+)\s*\[", text):
            name = m.group(1)
            n = size_at(name, m.start())
            if not n or n > 1024:
                continue
            k = m.end() - 1
            depth = 0
            while k < len(text):
                if text[k] == "[":
                    depth += 1
                elif text[k] == "]":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            expr = text[m.end():k].strip()
            if re.fullmatch(r"\d+", expr):
                continue
            # array declaration itself: "float T[N];"
            if re.search(r"\b(?:float2|float3|float4|float|int|bool|half4)"
                         r"\s+$", text[max(0, m.start() - 24):m.start()]):
                continue
            # assignment target: handled by dyn_assign
            tail = text[k + 1:k + 24].lstrip()
            if re.match(r"(\.\w+\s*)?(=(?!=)|\+=|-=|\*=|/=|\+\+|--)", tail):
                continue
            if m.start() < last:
                continue
            chain = select_chain(name, expr, 0, n)
            out_parts.append(text[last:m.start()])
            out_parts.append(chain)
            last = k + 1
            changed = True
        out_parts.append(text[last:])
        return "".join(out_parts), changed
    # Dynamic-index assignment: arr[expr] op= value; -> if-chain.
    def dyn_assign(text):
        changed = False
        while True:
            found = None
            for m in re.finditer(r"(?<![\w.])(\w+)\s*\[", text):
                name = m.group(1)
                n = size_at(name, m.start())
                if not n or n > 1024:
                    continue
                if re.search(r"\b(?:float2|float3|float4|float|int|bool|"
                             r"half4)\s+$",
                             text[max(0, m.start() - 24):m.start()]):
                    continue
                k = m.end() - 1
                depth = 0
                while k < len(text):
                    if text[k] == "[":
                        depth += 1
                    elif text[k] == "]":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                expr = text[m.end():k].strip()
                if re.fullmatch(r"\d+", expr):
                    continue
                tail = text[k + 1:]
                am = re.match(r"\s*(\.\w+)?\s*(\+\+|--|\+=|-=|\*=|/=|=(?!=))",
                              tail)
                if not am:
                    continue
                swizzle, op = am.group(1) or "", am.group(2)
                rest = tail[am.end():]
                if op in ("++", "--"):
                    semi = rest.find(";")
                    if semi < 0:
                        continue
                    stmt_end = k + 1 + am.end() + semi + 1
                    value = None
                else:
                    depth, semi = 0, -1
                    for i, ch in enumerate(rest):
                        if ch in "([{":
                            depth += 1
                        elif ch in ")]}":
                            depth -= 1
                        elif ch == ";" and depth == 0:
                            semi = i
                            break
                    if semi < 0:
                        continue
                    stmt_end = k + 1 + am.end() + semi + 1
                    value = rest[:semi].strip()
                found = (m.start(), stmt_end, name, expr, op, value, n,
                         swizzle)
                break
            if not found:
                return text, changed
            start, stmt_end, name, expr, op, value, n, swizzle = found
            def assign_tree(lo, hi):
                if hi - lo == 1:
                    if op in ("++", "--"):
                        return f"{name}[{lo}]{swizzle}{op};"
                    return f"{name}[{lo}]{swizzle} {op} {value};"
                mid = (lo + hi) // 2
                return (f"if (({expr}) < {mid}) {{ {assign_tree(lo, mid)} }} "
                        f"else {{ {assign_tree(mid, hi)} }}")
            text = text[:start] + assign_tree(0, n) + text[stmt_end:]
            changed = True
    out, assign_changed = dyn_assign(out)
    dyn_changed = False
    for _ in range(6):
        out, changed = dyn_index(out)
        dyn_changed = dyn_changed or changed
        if not changed:
            break
    if dyn_changed or assign_changed:
        issues.append("dynamic-index-select: rewritten as select chain")

    # GLSL allows vec = scalar; SkSL does not.
    out = re.sub(r"\b(float2|float3|float4)(\s+\w+\s*=\s*)"
                 r"(-?\d+\.\d*|-?\.\d+|-?\d+e[+-]?\d+)\s*;",
                 r"\1\2\1(\3);", out)

    # Helpers called before their definition (sampler-param clones
    # can land above the helpers they call) need SkSL prototypes.
    out = add_forward_prototypes(out, issues)

    decls = []
    for name in pass_inputs:
        decls.append(f"uniform shader {name};")
        decls.append(f"uniform float2 {name}_size;")
    for name in textures:
        decls.append(f"uniform shader {name};")
        decls.append(f"uniform float2 {name}_size;")
    if "history" in uses:
        decls.append("uniform shader aurea_history;")
        decls.append("uniform float2 aurea_history_size;")
    decls.extend(param_uniforms)
    extra = ""
    if "audio" in uses:
        extra += ("\nuniform shader aurea_audio_spectrum;\n"
                  "float aurea_audio(float x) { return 0.0; }\n"
                  "const float AUREA_AUDIO_PEAK = 0.0;\n")
        issues.append("audio-spectrum-stub: host uniform needed")
    if manifest.get("kind") == "shader3d":
        extra += SCENE_3D
        issues.append("scene-binding: camera/light/null uniforms from "
                      "host patch 0006; unconnected slots stay invalid")
    if manifest.get("sceneDepth"):
        # Depth channel: R32F linear comp-pixel distance with near/far
        # metadata (scene_binding.h). The bound producer image carries
        # normalised depth in .r, alpha < 0.5 = invalid/sky (>= 1e19,
        # the convention these effects already test). screen/size come
        # from SCENE_3D (sceneDepth effects are shader3d today).
        extra += """
uniform shader aurea_depth_map;
uniform float aurea_depth_near;
uniform float aurea_depth_far;
uniform float aurea_depth_valid_f;
float aurea_depth(float2 p) {
    if (aurea_depth_valid_f < 0.5) return 1e20;
    float2 px = screen.xy + p * size;
    float4 d = aurea_depth_map.eval(px);
    if (d.a < 0.5) return 1e20;
    return aurea_depth_near + clamp(d.r, 0.0, 1.0)
         * (aurea_depth_far - aurea_depth_near);
}
"""
        issues.append("scene-depth: host depth producer needed "
                      "(bound layer image until scene/ML depth lands)")

    if manifest.get("compute"):
        # Batch 6 state-buffer interface (host patch 0007): each declared
        # buffer arrives as a uniform float4 array aurea_sim_<name>[count]
        # plus aurea_sim_valid_f/frame/dt. SkSL uniform arrays only take
        # constant indices, so aurea_load_<name>() is a select chain.
        # The host runs the deterministic resimulation (checkpoint cache,
        # CPU reference step; a Metal compute backend can register for
        # the same declaration). aurea_sim_valid_f=0 keeps the analytic
        # fragment fallback.
        extra += ("\nuniform float aurea_sim_valid_f;\n"
                  "uniform float aurea_sim_frame;\n"
                  "uniform float aurea_sim_dt;\n")
        for buf in manifest.get("buffers") or []:
            name = buf["name"]
            count = max(1, min(int(buf.get("count", 1)), 256))
            extra += f"uniform float4 aurea_sim_{name}[{count}];\n"
            chain = "".join(
                f"if (i == {i}) return aurea_sim_{name}[{i}]; "
                for i in range(count))
            extra += (f"float4 aurea_load_{name}(int i) {{ {chain}"
                      f"return float4(0.0); }}\n")
        issues.append("compute-state: host state-buffer interface "
                      "(patch 0007); analytic fragment fallback at "
                      "aurea_sim_valid_f=0")
    header = PRELUDE + "\n".join(decls) + "\n" + extra
    entry = ("\nhalf4 main(float2 xy) { u_fragcoord = float4(xy, 0.0, 1.0); "
             + " ".join(global_inits) +
             " return half4(aurea_main(xy / size)); }\n")
    return header + out + entry, issues

# ------------------------------------------------------------ manifest
def uniform_name(pid):
    return "p_" + pid if pid in RESERVED else pid

def param_uniform(p):
    t, pid = p["type"], uniform_name(p["id"])
    if t in ("float", "int", "angle", "bool", "enum"):
        # AUREA declares all of these as float; shader code uses int/
        # enum params in float arithmetic everywhere.
        return f"uniform float {pid};"
    if t == "point":
        return f"uniform float2 {pid};"
    if t == "color":
        return f"layout(color) uniform half4 {pid};"
    if t == "layerImage":
        # bool may not be uniform in SkSL: float + converter define.
        return (f"uniform shader {pid};\nuniform float2 {pid}_size;\n"
                f"uniform float {pid}_connected_f;")
    if t == "layer":
        return f"uniform int {pid};"
    if t == "curve":
        # Batch 10: curve/gradient are LUT child shaders, not identity
        # stubs. <pid>_lut is a 256x2 image (row 0: value/colour,
        # row 1: gradient alpha) embedded at the default points by
        # convert() and regenerated by the host (patch 0007) when the
        # user edits the control points. Sampled in normalized coords
        # like package textures; host binds it clamp-to-edge.
        return (f"uniform shader {pid}_lut;\n"
                f"float {pid}(float t) {{ return {pid}_lut.eval("
                f"float2(clamp(t, 0.0, 1.0), 0.25)).r; }}")
    if t == "gradient":
        return (f"uniform shader {pid}_lut;\n"
                f"half4 {pid}(float t) {{ float x = clamp(t, 0.0, 1.0); "
                f"half4 c = {pid}_lut.eval(float2(x, 0.25)); "
                f"return half4(c.rgb, {pid}_lut.eval(float2(x, 0.75)).r); }}")
    return None

def convert_param(p):
    t = p["type"]
    base = {"id": p["id"], "label": p.get("label", p["id"])}
    if uniform_name(p["id"]) != p["id"]:
        base["uniformName"] = uniform_name(p["id"])
    if t in ("float", "int", "angle"):
        base.update(type="float", default=p.get("default", 0),
                    min=p.get("min", 0), max=p.get("max", 1),
                    step=p.get("step", 0.01 if t == "float" else 1))
        if t == "angle":
            base["unit"] = "deg"
        elif p.get("unit"):
            base["unit"] = p["unit"]
    elif t == "bool":
        base.update(type="switch", default=bool(p.get("default", False)))
    elif t == "enum":
        base.update(type="choice", default=p.get("default", 0),
                    options=p.get("options", []))
    elif t == "color":
        base.update(type="color", default=p.get("default", "#ffffff"))
    elif t == "point":
        base.update(type="point", default=p.get("default", [0.5, 0.5]),
                    min=0, max=1, step=0.01)
    elif t in ("layerImage", "layer", "curve", "gradient"):
        # No AbsentMotion stock param kind: kept in order, host extension.
        base.update(type=t)
        if "default" in p:
            base["default"] = p["default"]
        if p.get("accept"):
            base["accept"] = p["accept"]
    else:
        base.update(type=t)
        if "default" in p:
            base["default"] = p["default"]
    vi = p.get("visible_if")
    if isinstance(vi, dict) and "param" in vi:
        eq = vi.get("equals")
        base["when"] = {vi["param"]: [1 if eq is True else 0 if eq is False
                                       else eq]}
    return base

# Editor-owned package-texture assets, generated by us (never a vendor
# texture): (effect id, texture name) -> file under editor/. The bytes are
# embedded base64 in the converted definition's top-level "images", which
# the host already loads (Kotlin stages -> runtimeXml <image> -> C++
# d.images, Repeat tiling). Textures without an editor asset stay blank.
TEXTURE_ASSETS = {
    ("community.video-copilot.optical-flares", "dirtTex"):
        "assets/optical-flares-dirt.png",
}

def element_groups(manifest):
    """x-compat.elementGroups: optical-element editing metadata.

    Two shapes, both preserving parameter ids/order/defaults:
    - toggle-list: >=4 bool params labelled "Element: X" (the BCC lens
      flares' 20 element switches). The converted params also get
      section="elements" so the stock host section UI folds them into one
      collapsible list even without the element-list host patch.
    - control-group: ghost*/halo* controls (Optical Flares, S_LensFlare,
      BCC ghost/halo amounts). Metadata only -- no section folding, since
      these are core controls or already visible_if-gated; `toggle` names
      the on/off param when one exists (ghostOn).
    """
    params = manifest.get("params") or []
    groups = []
    elements = [p for p in params if p.get("type") == "bool"
                and str(p.get("label", "")).startswith("Element: ")]
    if len(elements) >= 4:
        groups.append({
            "id": "elements", "label": "Elements", "kind": "toggle-list",
            "section": "elements",
            "params": [p["id"] for p in elements],
            "labels": {p["id"]: p["label"][len("Element: "):]
                       for p in elements},
            "defaultOn": sum(1 for p in elements if p.get("default")),
        })
    ghost_halo = [p for p in params
                  if p["id"].lower().startswith(("ghost", "halo"))]
    # Both prefixes required: ghost-only is usually TV echo/ghosting and
    # halo-only is a glow ring, neither is a flare element group.
    if (len(ghost_halo) >= 2
            and any(p["id"].lower().startswith("ghost") for p in ghost_halo)
            and any(p["id"].lower().startswith("halo") for p in ghost_halo)):
        toggle = next((p["id"] for p in ghost_halo
                       if p.get("type") == "bool"
                       and p["id"].lower().endswith("on")), None)
        groups.append({
            "id": "ghosts-halo", "label": "Ghosts & Halo",
            "kind": "control-group", "section": None, "toggle": toggle,
            "params": [p["id"] for p in ghost_halo],
        })
    return groups

# ------------------------------------------------------------ time access
# Batch 5 (time direction): x-compat.timeAccess declaration for history
# effects. Offsets are frame offsets from the current frame; 0 (current
# input) is always available and never listed. "input" offsets need the
# effect's input (chain prefix output) at that frame; "selfOutput"
# offsets need this effect's own output at that frame (feedback).
# The host binds the single aurea_history child to selfOutput[-1] when
# declared, else input[-1] (else the first declared input offset), and
# cache-warms every other declared offset deterministically; shaders
# still sample only aurea_history, so extra offsets are availability,
# not yet extra shader children (see batches/time-cache.md).
# Classification is by effect id, from the original's known behaviour
# plus parameter evidence in the manifest (Prev*/accumulation/feedback*
# controls, Temporal* amounts, frame-count defaults). Anything not
# classified with confidence falls back to conservative input [-1] and
# is listed as such in batches/time-cache.md. Ids/params/enums/presets
# are untouched; this only adds x-compat metadata.
def _offsets(lo, hi):
    return [n for n in range(lo, hi + 1) if n != 0]

_TIME_SELF = {  # feedback / trail accumulation / datamosh: prev = own output
    "community.borisfx-sapphire.feedback",
    "community.borisfx-sapphire.feedback-bubble",
    "community.borisfx-sapphire.feedback-distort",
    "community.borisfx-sapphire.trails",
    "community.borisfx-continuum.trails",
    "community.borisfx-continuum.trails-basic",
    "community.fxhome.motion-trails",
    "community.gxfx.datamosh",
    "community.studio-autodidact.datamosh-2",
    "community.borisfx-sapphire.pixel-mosh",
    "community.pssx.motion-mosh",
    "community.ccfx.time-blend",
    "community.ccfx.time-blend-fx",
}
_TIME_RETIME = {  # retiming / interpolation / deinterlace: both neighbours
    "community.ae-native.timewarp",
    "community.revisionfx.retime",
    "community.extra3.kronos",
    "community.borisfx-continuum.retimer-ml",
    "community.vimager.speedx",
    "community.borisfx-sapphire.get-frame",
    "community.borisfx-sapphire.reverse-clip",
    "community.borisfx-sapphire.reverse-edits",
    "community.fxhome.time-reverse",
    "community.fxhome.speed",
    "community.rxfx.vfr2cfr",
    "community.revisionfx.smoothkit",
    "community.revisionfx.fieldskit",
    "community.borisfx-sapphire.field-remove",
    "community.borisfx-continuum.deinterlace",
    "community.borisfx-continuum.deinterlace-ml",
}
_TIME_DENOISE = {  # temporal denoise / deflicker / repair: both neighbours
    "community.borisfx-continuum.denoise",
    "community.borisfx-continuum.denoise-ml",
    "community.borisfx-continuum.dropout-fixer",
    "community.borisfx-continuum.dust-and-scratches",
    "community.borisfx-continuum.flicker-fixer",
    "community.borisfx-continuum.frame-fixer-ml",
    "community.borisfx-continuum.pixel-fixer",
    "community.borisfx-continuum.vr-flicker-fixer",
    "community.borisfx-continuum.witness-protection",
    "community.fxhome.grain-removal",
    "community.fxhome.chroma-uv-blur",
    "community.fxhome.fxhome-bilateral-blur",
    "community.revisionfx.de-noise",
    "community.revisionfx.de-flicker",
    "community.revisionfx.re-fill",
    "community.revisionfx.re-match",
    "community.extra3.f-rigremoval",
    "community.borisfx-sapphire.flicker-match-color",
    "community.borisfx-sapphire.flicker-match-matte",
    "community.borisfx-sapphire.flicker-match",
    "community.borisfx-sapphire.flicker-mch-matte-color",
    "community.borisfx-sapphire.flicker-remove-color",
    "community.borisfx-sapphire.flicker-remove-matte",
    "community.borisfx-sapphire.flicker-remove",
    "community.borisfx-sapphire.flicker-rm-matte-color",
    "community.vimager.clearplus",
    "community.vimager.deepclear",
}
_TIME_SMOOTH = {  # Temporal* matte/depth stabilisation controls
    "community.baskl.diffusae",
    "community.baskl.quick-matte",
    "community.blace-plugins.depth-scanner",
    "community.composite-brush.composite-brush",
    "community.gxfx.primatte-keyer",
    "community.silhouette.keyer",
}
_TIME_MOTIONBLUR = {  # shutter centred on the current frame
    "community.ae-native.pixel-motion-blur",
    "community.ae-native.camera-shake-deblur",
    "community.ccfx.force-motion-blur",
    "community.revisionfx.motion-blur",
    "community.borisfx-continuum.temporal-blur",
}
_TIME_SINGLE = {  # previous input frame only, by name/parameter evidence
    "community.ae-native.echo":
        "Echo Time default -0.033s, Number Of Echoes 1: previous input",
    "community.ae-native.time-difference":
        "Time Offset default 1 frame: previous input",
    "community.borisfx-sapphire.motion-detect":
        "motion detection differences against the previous input frame",
    "community.borisfx-sapphire.lens-flare-auto-track":
        "auto-track follows the previous input frame",
}
_TIME_RANGE = {  # id -> (input offsets, basis from parameter defaults)
    "community.ae-native.time-displacement":
        (_offsets(-30, -1), "Max Displacement Time 1s at 30fps, past only"),
    "community.borisfx-continuum.time-displacement":
        (_offsets(-20, -1), "Max Displacement default 20 frames, past only"),
    "community.borisfx-continuum.time-displacement-plus":
        (_offsets(-12, -1), "Max Displacement default 12 frames, past only"),
    "community.fxhome.fxhome-time-displacement":
        (_offsets(-8, -1), "Trail Length default 8 frames"),
    "community.ccfx.wide-time":
        (_offsets(-3, 3), "Forward/Backward Steps default 3 each"),
    "community.zbfx.zb-slitscan":
        (_offsets(-30, -1), "slit row delay; 30-frame cap assumed, verify"),
    "community.safx.time-bend":
        (_offsets(-24, -1), "Frame Count 12 x Time Step -2 frames"),
    "community.pssx.motion-extractor":
        (_offsets(-14, -1), "Frames default 14"),
    "community.pssx.timefield-4d":
        (_offsets(-24, 24), "Frames Before/After default 24 each"),
    "community.fxhome.channel-time-shift":
        (_offsets(-8, -1), "Trail Length 8; per-channel delays may exceed"),
    "community.fxhome.fxhome-echo":
        (_offsets(-8, -1), "Trail Length default 8 frames"),
    "community.borisfx-continuum.looper":
        (_offsets(-48, -1), "Loop Period default 48 frames"),
    "community.borisfx-sapphire.freeze-frame":
        (_offsets(-10, -1), "Freeze Frames default 10"),
    "community.borisfx-sapphire.jitter-frames":
        (_offsets(-5, 5), "Jitter Frame Dist default 5, both directions"),
    "community.borisfx-sapphire.random-edits":
        (_offsets(-12, 12), "Edit Frame Length default 12, both directions"),
    "community.ae-native.posterize-time":
        (_offsets(-2, -1), "Frame Rate 24 held against 30fps host frames"),
    "community.borisfx-continuum.posterize-time":
        (_offsets(-3, -1), "Frame Separation / hold default 3 frames"),
    "community.neat-video.neat-video-pro":
        (_offsets(-2, 2), "Temporal Filter Radius default 2"),
    "community.gxfx.denoise":
        (_offsets(-3, 3), "Temporal Frames default 3"),
}
_TIME_STATEFUL = {  # frame(-1) does not solve these; batch 6 state buffers
    "community.gxfx.particular",
    "community.gxfx.form",
    "community.gxfx.tao",
    "community.rbfx.plexus",
    "community.superluminal.superluminal-stardust",
    "community.motion-boutique.newton",
}

def time_access(manifest):
    """x-compat.timeAccess for history effects, else None."""
    if "history" not in (manifest.get("uses") or []):
        return None
    eid = manifest.get("id", "")
    if eid in _TIME_SELF:
        return {"selfOutput": [-1], "confidence": "declared",
                "basis": "feedback/trail/datamosh accumulation: Prev/"
                         "accumulation controls read the previous output"}
    if eid in _TIME_RETIME:
        return {"input": [-1, 1], "confidence": "declared",
                "basis": "retiming/interpolation/deinterlace needs both "
                         "neighbour input frames (+1 clamps at clip end)"}
    if eid in _TIME_DENOISE:
        return {"input": [-1, 1], "confidence": "declared",
                "basis": "temporal denoise/deflicker/repair (Temporal* "
                         "controls) is bidirectional in the original"}
    if eid in _TIME_SMOOTH:
        return {"input": [-1, 1], "confidence": "declared",
                "basis": "Temporal* stabilisation control; smoothing "
                         "window spans both neighbours"}
    if eid in _TIME_MOTIONBLUR:
        return {"input": [-1, 1], "confidence": "declared",
                "basis": "motion blur/deblur shutter is centred on the "
                         "current frame; flow from both neighbours"}
    if eid in _TIME_RANGE:
        offsets, basis = _TIME_RANGE[eid]
        return {"input": offsets, "confidence": "declared", "basis": basis}
    if eid in _TIME_SINGLE:
        return {"input": [-1], "confidence": "declared",
                "basis": _TIME_SINGLE[eid]}
    if eid in _TIME_STATEFUL:
        return {"input": [-1], "confidence": "conservative",
                "stateful": True,
                "basis": "state simulation: frame(-1) input is a "
                         "stand-in only; needs batch 6 state buffers"}
    return {"input": [-1], "confidence": "conservative",
            "basis": "history use confirmed, exact time pattern not "
                     "classified; previous input only"}

# ------------------------------------------------------- curve/gradient LUT
# Value format (batch 10 contract, docs in batches/templates-remaining.md):
# curve param value = JSON [[x, y], ...] control points (x, y in 0..1,
# piecewise linear, clamped outside); gradient = [[pos, "#RRGGBBAA"], ...]
# stops. No value = the defaults below, which reproduce the previous
# identity/grey-ramp stub behaviour exactly (gradient alpha = t).
LUT_DEFAULTS = {
    "curve": [[0, 0], [1, 1]],
    "gradient": [[0, "#00000000"], [1, "#FFFFFFFF"]],
}

def _lut_rows(kind, points):
    """256x2 RGBA rows: row0 value/colour (alpha 255), row1 alpha in R."""
    pts = sorted(points, key=lambda p: p[0])
    def sample(t):
        if kind == "gradient" and t <= pts[0][0]:
            v = pts[0][1]
            return [int(v[i:i + 2], 16) for i in (1, 3, 5, 7)]
        if t <= pts[0][0]:
            return pts[0][1]
        for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
            if t <= x1:
                f = 0 if x1 == x0 else (t - x0) / (x1 - x0)
                if kind == "curve":
                    return v0 + (v1 - v0) * f
                c0 = [int(v0[i:i + 2], 16) for i in (1, 3, 5, 7)]
                c1 = [int(v1[i:i + 2], 16) for i in (1, 3, 5, 7)]
                return [a + (b - a) * f for a, b in zip(c0, c1)]
        v = pts[-1][1]
        return ([int(v[i:i + 2], 16) for i in (1, 3, 5, 7)]
                if kind == "gradient" else v)
    row0, row1 = bytearray(), bytearray()
    for i in range(256):
        v = sample(i / 255)
        if kind == "curve":
            g = max(0, min(255, round(v * 255)))
            row0 += bytes((g, g, g, 255))
            row1 += bytes((255, 255, 255, 255))
        else:
            row0 += bytes((round(v[0]), round(v[1]), round(v[2]), 255))
            row1 += bytes((round(v[3]),) * 3 + (255,))
    return bytes(row0), bytes(row1)

def lut_png(kind, points=None):
    """Minimal PNG writer for a 256x2 LUT (no PIL dependency)."""
    import struct, zlib
    rows = _lut_rows(kind, points or LUT_DEFAULTS[kind])
    raw = b"".join(b"\x00" + r for r in rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", 256, 2, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def convert(folder):
    folder = Path(folder)
    m = json.loads((folder / "plugin.json").read_text())
    name = m["name"]["en"] if isinstance(m["name"], dict) else m["name"]
    desc = m.get("description", {})
    desc = desc.get("en", "") if isinstance(desc, dict) else desc
    params, uniforms, layer_inputs, renames = [], [], [], {}
    for p in m.get("params") or []:
        if uniform_name(p["id"]) != p["id"]:
            renames[p["id"]] = uniform_name(p["id"])
        params.append(convert_param(p))
        if p["type"] in ("layerImage", "layer"):
            layer_inputs.append({"id": p["id"],
                                 "label": p.get("label", p["id"]),
                                 "kind": p["type"]})
        u = param_uniform(p)
        if u:
            uniforms.append(u)
    textures = list((m.get("textures") or {}).keys())
    passes, all_issues = [], []
    for idx, ps in enumerate(m.get("passes") or []):
        src = (folder / ps["shader"]).read_text()
        inputs = dict(ps.get("inputs") or {})
        sksl, issues = convert_shader(src, m, idx, uniforms,
                                      list(inputs.keys()), textures, renames)
        all_issues.extend(f"{ps['shader']}: {i}" for i in issues)
        passes.append({"target": ps.get("target"),
                       "scale": ps.get("scale", 1.0),
                       "inputs": inputs, "shader": ps["shader"],
                       "sksl": sksl})
    presets = [{"id": pr["id"], "name": pr.get("name", pr["id"]),
                "values": pr.get("set", {})} for pr in m.get("presets") or []]
    groups = element_groups(m)
    for group in groups:
        if group.get("section"):
            members = set(group["params"])
            for p in params:
                if p["id"] in members:
                    p["section"] = group["section"]
    # Embed editor-owned package textures (see TEXTURE_ASSETS) as base64
    # top-level images; keep the manifest texture metadata and record the
    # asset provenance alongside it.
    import base64
    images, texture_meta = {}, {}
    for tex_name, meta in (m.get("textures") or {}).items():
        meta = dict(meta or {})
        # Batch 10: sampling metadata the host honours (patch 0009).
        meta.setdefault("wrap", "repeat")
        meta.setdefault("colorSpace", "data")
        meta.setdefault("mipmap", False)
        asset = TEXTURE_ASSETS.get((m["id"], tex_name))
        if asset:
            asset_path = Path(__file__).resolve().parent.parent / asset
            if asset_path.is_file():
                images[tex_name] = base64.b64encode(
                    asset_path.read_bytes()).decode("ascii")
                meta.update(asset=asset, embedded=True,
                            generated="procedural (tools/make_dirt_texture.py)")
            else:
                all_issues.append(f"texture asset missing: {asset}")
        texture_meta[tex_name] = meta
    # Batch 10: embed default curve/gradient LUTs as images so the
    # <pid>_lut children bind before any user edit; the host replaces
    # them from the edited control points (patch 0007).
    luts = []
    for p in m.get("params") or []:
        if p["type"] in ("curve", "gradient"):
            lut_name = uniform_name(p["id"]) + "_lut"
            images[lut_name] = base64.b64encode(
                lut_png(p["type"])).decode("ascii")
            luts.append({"param": p["id"], "type": p["type"],
                         "image": lut_name, "size": [256, 2],
                         "default": LUT_DEFAULTS[p["type"]]})
    effect = {
        "id": m["id"], "name": name, "category": m.get("category", ""),
        "description": desc, "params": params, "presets": presets,
        "passes": passes,
        "x-compat": {
            "sourceKind": m.get("kind"), "version": m.get("version"),
            "author": m.get("author"), "margin": m.get("margin"),
            "uses": m.get("uses") or [],
            "layerInputs": layer_inputs,
            "textures": texture_meta,
            "luts": luts,
            "colorSpace": "srgb" if m.get("colorSpace") == "srgb" else "linear",
            "elementGroups": groups,
            "timeAccess": time_access(m),
            "sceneDepth": bool(m.get("sceneDepth")),
            "sceneBindings": [
                {"slot": slot, "param": p["id"],
                 "label": p.get("label", p["id"]),
                 "accept": p.get("accept") or []}
                for slot, p in enumerate(
                    q for q in (m.get("params") or [])
                    if q["type"] == "layer")],
            "depthInput": next(
                (p["id"] for p in (m.get("params") or [])
                 if p["type"] == "layerImage"
                 and "depth" in (p["id"] + " "
                                 + str(p.get("label", ""))).lower()),
                ""),
            "depthNear": 1,
            "depthFar": 10000,
            "compute": bool(m.get("compute")),
            "buffers": m.get("buffers") or [],
            "issues": sorted(set(all_issues)),
        },
    }
    if images:
        effect["images"] = images
    # Batch 2 (AI): attach ml pass declarations (interface + classical
    # shader fallback). Touches only x-compat.ml / x-compat.uses.
    if ml_mapping is not None:
        ml_mapping.attach(effect)
    # Batch 6: simulation declaration (state buffers / feedback /
    # analytic tier). Touches only x-compat.simulation / uses.
    if particle_mapping is not None:
        particle_mapping.attach(effect, m)
    return effect

def verify_preserved(manifest, effect):
    """Param/preset order, ids, defaults must survive conversion."""
    problems = []
    src_params = manifest.get("params") or []
    if [p["id"] for p in src_params] != [p["id"] for p in effect["params"]]:
        problems.append("param id order changed")
    for sp, ep in zip(src_params, effect["params"]):
        if "default" in sp and ep.get("default") != sp["default"] and \
                not (sp["type"] == "bool" and
                     bool(sp["default"]) == ep.get("default")):
            problems.append(f"default changed: {sp['id']}")
        if sp["type"] == "enum" and ep.get("options") != sp.get("options"):
            problems.append(f"enum options changed: {sp['id']}")
    src_presets = manifest.get("presets") or []
    if [p["id"] for p in src_presets] != [p["id"] for p in effect["presets"]]:
        problems.append("preset id order changed")
    for sp, ep in zip(src_presets, effect["presets"]):
        if ep["values"] != (sp.get("set") or {}):
            problems.append(f"preset values changed: {sp['id']}")
    return problems

def discover(root):
    root = Path(root)
    folders = []
    for base in ("plugins", "claude-src"):
        for p in sorted((root / base).rglob("plugin.json")):
            if any(part.startswith("_excluded") for part in p.parts):
                continue
            folders.append(p.parent)
    return folders

def convert_catalog(root, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    index, failures = [], []
    for folder in discover(root):
        rel = str(folder.relative_to(Path(root)))
        try:
            manifest = json.loads((folder / "plugin.json").read_text())
        except Exception as e:
            failures.append({"folder": rel, "stage": "manifest",
                             "error": str(e)[:300]})
            continue
        kind = manifest.get("kind")
        entry = {"id": manifest.get("id"), "name":
                 manifest["name"]["en"] if isinstance(manifest.get("name"), dict)
                 else manifest.get("name"),
                 "kind": kind, "folder": rel}
        if kind not in ("shader", "shader3d"):
            entry["status"] = "not-converted"
            entry["reason"] = ("panel: needs panel API adapter"
                               if kind == "panel" else
                               "audio: needs audio DSP graph")
            index.append(entry)
            continue
        try:
            effect = convert(folder)
            problems = verify_preserved(manifest, effect)
            if problems:
                raise ValueError("; ".join(problems))
            slug = effect["id"].replace("/", "_")
            (outdir / f"{slug}.json").write_text(
                json.dumps(effect, ensure_ascii=False))
            entry.update(status="converted", file=f"{slug}.json",
                         params=len(effect["params"]),
                         presets=len(effect["presets"]),
                         passes=len(effect["passes"]),
                         issues=effect["x-compat"]["issues"])
        except Exception as e:
            entry.update(status="failed", error=str(e)[:500])
            failures.append(entry)
        index.append(entry)
    (outdir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1))
    (outdir / "failures.json").write_text(
        json.dumps(failures, ensure_ascii=False, indent=1))
    return index, failures

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", action="store_true")
    ap.add_argument("--root", default=str(Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("outdir")
    ap.add_argument("folders", nargs="*")
    args = ap.parse_args()
    if args.catalog:
        index, failures = convert_catalog(args.root, args.outdir)
        from collections import Counter
        print(Counter(e["status"] for e in index))
        print(Counter((e["kind"], e["status"]) for e in index))
        for f in failures[:20]:
            print("FAIL", f)
    else:
        outdir = Path(args.outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        for folder in args.folders:
            eff = convert(folder)
            slug = eff["id"].split(".")[-1]
            (outdir / f"{slug}.json").write_text(
                json.dumps(eff, ensure_ascii=False, indent=1))
            print(slug, "params", len(eff["params"]), "presets",
                  len(eff["presets"]), "passes", len(eff["passes"]),
                  "issues", eff["x-compat"]["issues"])
