"""Shared pieces of the BX suite (independent counterparts of BAO Plugins tools).

AUREA shaders cannot read a layer's masks, but a format 3 shader plugin may carry a script and menu actions. Every
mask-driven BX effect therefore stores its geometry in plain float parameters (layer px, exact), and its script
reads the layer's masks (`layer.masks`, `mask.path`) and writes those parameters, baking keyframes over time when
the mask is animated. The shader then works from the parameters, so preview, scrubbing and export match.

mask_params()   float parameters for one bezier path of up to N vertices (vertex, in tangent, out tangent; AE
                convention: tangents relative to their vertex), plus count / closed / units.
poly_params()   float parameters for one polygon of up to N points (resampled masks: Layer Sculptor cages).
BXP             GLSL: bezier path evaluation, nearest point with arc length and signed normal distance, point at an
                arc length, polygon helpers and mean value coordinates.
BX_JS           AureaScript library: selected layer, effect lookup, mask reading at a time, bezier resampling,
                writing static or keyframed parameter values, baking over the layer's time span.
"""
from lib import F, I, B, E, vis
from px_common import PX, fx, G  # noqa: F401  (re-exported for the bx_* modules)

DATA_SECTION = "showData"


def show_data_param():
    return B(DATA_SECTION, "Show Mask Data (advanced)", False)


def mask_params(prefix, n, label, default_path=None, with_scale=False):
    """Float parameters of one bezier path: {p}Count, {p}Closed, {p}Units and per vertex {p}{i}x/y (vertex),
    {p}{i}ix/iy (in tangent), {p}{i}ox/oy (out tangent), optionally {p}{i}s (scale %). Units: 0 = relative to the
    layer (0..1, used by the built-in default), 1 = layer px (written by the scripts)."""
    dp = default_path or []
    ps = [vis(I(f"{prefix}Count", f"{label} Vertices", len(dp), 0, n), DATA_SECTION, True),
          vis(B(f"{prefix}Closed", f"{label} Closed", False), DATA_SECTION, True),
          vis(E(f"{prefix}Units", f"{label} Units", ["Relative to Layer", "Layer Pixels"], 0), DATA_SECTION, True)]
    for i in range(n):
        v = dp[i] if i < len(dp) else ((0, 0), (0, 0), (0, 0))
        (x, y), (ix, iy), (ox, oy) = v
        for suf, val, lab in (("x", x, "X"), ("y", y, "Y"), ("ix", ix, "In X"), ("iy", iy, "In Y"),
                              ("ox", ox, "Out X"), ("oy", oy, "Out Y")):
            ps.append(vis(F(f"{prefix}{i}{suf}", f"{label} {i + 1} {lab}", val, -100000, 100000), DATA_SECTION, True))
        if with_scale:
            ps.append(vis(F(f"{prefix}{i}s", f"{label} {i + 1} Scale %", 100, 0, 1000), DATA_SECTION, True))
    return ps


def poly_params(prefix, n, label, default_pts=None):
    dp = default_pts or []
    ps = [vis(I(f"{prefix}N", f"{label} Points", len(dp), 0, n), DATA_SECTION, True)]
    for i in range(n):
        x, y = dp[i] if i < len(dp) else (0, 0)
        ps.append(vis(F(f"{prefix}{i}x", f"{label} {i + 1} X", x, -100000, 100000), DATA_SECTION, True))
        ps.append(vis(F(f"{prefix}{i}y", f"{label} {i + 1} Y", y, -100000, 100000), DATA_SECTION, True))
    return ps


def glsl_path_arrays(prefix, n, with_scale=False):
    """GLSL that loads the path parameters into arrays bx_{p}V / I / O (layer px) and bx_{p}N, bx_{p}C."""
    vs = ", ".join(f"vec2({prefix}{i}x, {prefix}{i}y)" for i in range(n))
    ins = ", ".join(f"vec2({prefix}{i}ix, {prefix}{i}iy)" for i in range(n))
    outs = ", ".join(f"vec2({prefix}{i}ox, {prefix}{i}oy)" for i in range(n))
    code = f"""
const int BX_{prefix.upper()}MAX = {n};
vec2 bx_{prefix}V[{n}];
vec2 bx_{prefix}I[{n}];
vec2 bx_{prefix}O[{n}];
float bx_{prefix}S[{n}];
int bx_{prefix}N;
bool bx_{prefix}C;
void bx_{prefix}load() {{
    vec2 q_v[{n}] = vec2[{n}]({vs});
    vec2 q_i[{n}] = vec2[{n}]({ins});
    vec2 q_o[{n}] = vec2[{n}]({outs});
    vec2 q_k = {prefix}Units > 0.5 ? vec2(1.0) : aurea.layer.xy;     // relative defaults -> layer px
    bx_{prefix}N = int(clamp({prefix}Count, 0.0, float({n})) + 0.5);
    bx_{prefix}C = {prefix}Closed > 0.5 && bx_{prefix}N > 2;
    for (int q_j = 0; q_j < {n}; ++q_j) {{
        bx_{prefix}V[q_j] = q_v[q_j] * q_k; bx_{prefix}I[q_j] = q_i[q_j] * q_k; bx_{prefix}O[q_j] = q_o[q_j] * q_k;
        bx_{prefix}S[q_j] = 1.0;
    }}
"""
    if with_scale:
        sc = ", ".join(f"{prefix}{i}s" for i in range(n))
        code += f"""    float q_s[{n}] = float[{n}]({sc});
    for (int q_j = 0; q_j < {n}; ++q_j) bx_{prefix}S[q_j] = max(q_s[q_j], 0.0) * 0.01;
"""
    code += "}\n"
    return code


def glsl_path_api(prefix, n):
    """Path functions over the arrays of glsl_path_arrays(prefix): segment count, bezier point, projection with arc
    length (16 subdivisions per segment, then 3 Newton refinements), point/tangent at an arc length."""
    p = prefix
    return f"""
int bx_{p}segs() {{ return bx_{p}N < 2 ? 0 : (bx_{p}C ? bx_{p}N : bx_{p}N - 1); }}
void bx_{p}seg(int q_s, out vec2 q_a, out vec2 q_b, out vec2 q_c, out vec2 q_d) {{
    int q_e = q_s + 1 >= bx_{p}N ? 0 : q_s + 1;
    q_a = bx_{p}V[q_s]; q_b = q_a + bx_{p}O[q_s]; q_d = bx_{p}V[q_e]; q_c = q_d + bx_{p}I[q_e];
}}
vec2 bx_bez(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {{
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_u * q_a + 3.0 * q_u * q_u * q_t * q_b + 3.0 * q_u * q_t * q_t * q_c + q_t * q_t * q_t * q_d;
}}
vec2 bx_bezd(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {{
    float q_u = 1.0 - q_t;
    return 3.0 * q_u * q_u * (q_b - q_a) + 6.0 * q_u * q_t * (q_c - q_b) + 3.0 * q_t * q_t * (q_d - q_c);
}}
// nearest point on the path. x = arc length, y = signed distance (+ = left of travel in y-down px, i.e. the side
// the normal (-T.y, T.x) points to), zw = unit tangent; bx_{p}len = total length, bx_{p}hitSeg/hitT = location.
float bx_{p}len;
int bx_{p}hitSeg;
float bx_{p}hitT;
vec2 bx_{p}hitP;
vec4 bx_{p}project(vec2 q_q, bool q_extend) {{
    int q_ns = bx_{p}segs();
    float q_acc = 0.0, q_best = 1e20, q_bs = 0.0;
    int q_bseg = 0; float q_bt = 0.0;
    for (int q_s = 0; q_s < {n}; ++q_s) {{
        if (q_s >= q_ns) break;
        vec2 q_a, q_b, q_c, q_d; bx_{p}seg(q_s, q_a, q_b, q_c, q_d);
        vec2 q_prev = q_a;
        for (int q_k = 1; q_k <= 16; ++q_k) {{
            float q_t1 = float(q_k) / 16.0;
            vec2 q_cur = bx_bez(q_a, q_b, q_c, q_d, q_t1);
            vec2 q_e = q_cur - q_prev; float q_l = length(q_e);
            float q_h = q_l > 1e-6 ? clamp(dot(q_q - q_prev, q_e) / (q_l * q_l), 0.0, 1.0) : 0.0;
            float q_dd = dot(q_q - q_prev - q_e * q_h, q_q - q_prev - q_e * q_h);
            if (q_dd < q_best) {{ q_best = q_dd; q_bs = q_acc + q_h * q_l; q_bseg = q_s; q_bt = (float(q_k) - 1.0 + q_h) / 16.0; }}
            q_acc += q_l; q_prev = q_cur;
        }}
    }}
    bx_{p}len = q_acc;
    if (q_ns == 0) {{ bx_{p}hitSeg = 0; bx_{p}hitT = 0.0; bx_{p}hitP = q_q; return vec4(0.0, 0.0, 1.0, 0.0); }}
    // Newton refinement of the bezier parameter (exact foot point and tangent)
    vec2 q_a, q_b, q_c, q_d; bx_{p}seg(q_bseg, q_a, q_b, q_c, q_d);
    float q_t = q_bt;
    for (int q_it = 0; q_it < 3; ++q_it) {{
        vec2 q_pt = bx_bez(q_a, q_b, q_c, q_d, q_t), q_dv = bx_bezd(q_a, q_b, q_c, q_d, q_t);
        float q_den = dot(q_dv, q_dv);
        if (q_den < 1e-8) break;
        float q_nt = clamp(q_t + dot(q_q - q_pt, q_dv) / q_den, 0.0, 1.0);
        q_bs += (q_nt - q_t) * sqrt(q_den);
        q_t = q_nt;
    }}
    vec2 q_pt = bx_bez(q_a, q_b, q_c, q_d, q_t);
    vec2 q_tan = bx_bezd(q_a, q_b, q_c, q_d, q_t);
    q_tan = length(q_tan) > 1e-6 ? normalize(q_tan) : normalize(q_d - q_a + vec2(1e-6, 0.0));
    float q_s = clamp(q_bs, 0.0, q_acc);
    // beyond an open end: continue along the end tangent
    if (q_extend && !bx_{p}C) {{
        if (q_bseg == 0 && q_t < 1e-3) {{
            float q_u = dot(q_q - q_pt, q_tan);
            if (q_u < 0.0) {{ q_s = q_u; }}
        }}
        if (q_bseg == q_ns - 1 && q_t > 1.0 - 1e-3) {{
            float q_u = dot(q_q - q_pt, q_tan);
            if (q_u > 0.0) {{ q_s = q_acc + q_u; }}
        }}
    }}
    vec2 q_n = vec2(-q_tan.y, q_tan.x);
    bx_{p}hitSeg = q_bseg; bx_{p}hitT = q_t; bx_{p}hitP = q_pt;
    return vec4(q_s, dot(q_q - q_pt, q_n), q_tan);
}}
// point (xy) and unit tangent (zw) at arc length q_s (extrapolated past open ends); bx_{p}atSeg/atT = location
int bx_{p}atSeg;
float bx_{p}atT;
vec4 bx_{p}at(float q_s) {{
    int q_ns = bx_{p}segs();
    if (q_ns == 0) return vec4(0.0, 0.0, 1.0, 0.0);
    float q_acc = 0.0;
    for (int q_g = 0; q_g < {n}; ++q_g) {{
        if (q_g >= q_ns) break;
        vec2 q_a, q_b, q_c, q_d; bx_{p}seg(q_g, q_a, q_b, q_c, q_d);
        vec2 q_prev = q_a;
        for (int q_k = 1; q_k <= 16; ++q_k) {{
            vec2 q_cur = bx_bez(q_a, q_b, q_c, q_d, float(q_k) / 16.0);
            float q_l = length(q_cur - q_prev);
            bool q_last = q_g == q_ns - 1 && q_k == 16;
            if (q_acc + q_l >= q_s || q_last) {{
                float q_h = q_l > 1e-6 ? (q_s - q_acc) / q_l : 0.0;
                float q_t = (float(q_k) - 1.0 + clamp(q_h, 0.0, 1.0)) / 16.0;
                vec2 q_tan = bx_bezd(q_a, q_b, q_c, q_d, q_t);
                q_tan = length(q_tan) > 1e-6 ? normalize(q_tan) : vec2(1.0, 0.0);
                bx_{p}atSeg = q_g; bx_{p}atT = q_t;
                vec2 q_pt = bx_bez(q_a, q_b, q_c, q_d, q_t);
                if (q_s < 0.0 && !bx_{p}C) q_pt += q_tan * q_s;                       // before the start
                if (q_last && q_h > 1.0 && !bx_{p}C) q_pt += q_tan * (q_s - q_acc - q_l); // after the end
                return vec4(q_pt, q_tan);
            }}
            q_acc += q_l; q_prev = q_cur;
        }}
    }}
    return vec4(bx_{p}V[0], 1.0, 0.0);
}}
// per-vertex value (bx_{p}S) interpolated at a location (segment, t): 0 = linear, 1 = cosine
float bx_{p}scale(int q_seg, float q_t, float q_mode) {{
    int q_e = q_seg + 1 >= bx_{p}N ? 0 : q_seg + 1;
    float q_w = q_mode > 0.5 ? 0.5 - 0.5 * cos(3.14159265 * clamp(q_t, 0.0, 1.0)) : clamp(q_t, 0.0, 1.0);
    return mix(bx_{p}S[q_seg], bx_{p}S[q_e], q_w);
}}
// distance from q to the path polyline (fast, 8 subdivisions) for overlays
float bx_{p}dist(vec2 q_q) {{
    int q_ns = bx_{p}segs();
    float q_best = 1e20;
    for (int q_s = 0; q_s < {n}; ++q_s) {{
        if (q_s >= q_ns) break;
        vec2 q_a, q_b, q_c, q_d; bx_{p}seg(q_s, q_a, q_b, q_c, q_d);
        vec2 q_prev = q_a;
        for (int q_k = 1; q_k <= 8; ++q_k) {{
            vec2 q_cur = bx_bez(q_a, q_b, q_c, q_d, float(q_k) / 8.0);
            vec2 q_e = q_cur - q_prev; float q_l2 = max(dot(q_e, q_e), 1e-9);
            float q_h = clamp(dot(q_q - q_prev, q_e) / q_l2, 0.0, 1.0);
            q_best = min(q_best, length(q_q - q_prev - q_e * q_h));
            q_prev = q_cur;
        }}
    }}
    return q_best;
}}
"""


def glsl_poly_arrays(prefix, n):
    xs = ", ".join(f"vec2({prefix}{i}x, {prefix}{i}y)" for i in range(n))
    return f"""
vec2 bx_{prefix}P[{n}];
int bx_{prefix}Np;
void bx_{prefix}load(vec2 q_k) {{
    vec2 q_v[{n}] = vec2[{n}]({xs});
    bx_{prefix}Np = int(clamp({prefix}N, 0.0, float({n})) + 0.5);
    for (int q_j = 0; q_j < {n}; ++q_j) bx_{prefix}P[q_j] = q_v[q_j] * q_k;
}}
"""


BXP = r"""
// ---- BX shared ----
float bx_sd_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_e = q_b - q_a; float q_h = clamp(dot(q_p - q_a, q_e) / max(dot(q_e, q_e), 1e-9), 0.0, 1.0);
    return length(q_p - q_a - q_e * q_h);
}
// overlay helpers (layer px): a disc and a ring, antialiased over q_aa px
float bx_dot(vec2 q_p, vec2 q_c, float q_r, float q_aa) { return clamp((q_r - length(q_p - q_c)) / q_aa + 0.5, 0.0, 1.0); }
float bx_ring(vec2 q_p, vec2 q_c, float q_r, float q_w, float q_aa) {
    return clamp((q_w * 0.5 - abs(length(q_p - q_c) - q_r)) / q_aa + 0.5, 0.0, 1.0);
}
float bx_line(float q_d, float q_w, float q_aa) { return clamp((q_w * 0.5 - q_d) / q_aa + 0.5, 0.0, 1.0); }
vec4 bx_over(vec4 q_dst, vec3 q_col, float q_a) { return vec4(mix(q_dst.rgb, q_col, q_a), max(q_dst.a, q_a)) * vec4(1.0); }
// sample the layer at layer px with an edge mode: 0 transparent, 1 clamp, 2 repeat, 3 mirror
vec4 bx_sample(vec2 q_p, float q_mode) {
    vec2 q_r = q_p / aurea.layer.xy;
    if (q_mode > 2.5) q_r = 1.0 - abs(1.0 - mod(q_r, 2.0));
    else if (q_mode > 1.5) q_r = fract(q_r);
    else if (q_mode > 0.5) q_r = clamp(q_r, vec2(0.0), vec2(1.0));
    else if (any(lessThan(q_r, vec2(0.0))) || any(greaterThan(q_r, vec2(1.0)))) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(q_r));
}
// bicubic (Catmull-Rom, 9 taps via bilinear) sample of the layer at layer px, transparent outside
vec4 bx_sample_cubic(vec2 q_p) {
    vec2 q_sz = aurea.resolution.xy;
    vec2 q_uv0 = aurea_uv_from_layer(q_p / aurea.layer.xy);
    vec2 q_t = q_uv0 * q_sz - 0.5;
    vec2 q_f = fract(q_t); vec2 q_i = floor(q_t);
    vec2 q_w0 = q_f * (-0.5 + q_f * (1.0 - 0.5 * q_f));
    vec2 q_w1 = 1.0 + q_f * q_f * (-2.5 + 1.5 * q_f);
    vec2 q_w2 = q_f * (0.5 + q_f * (2.0 - 1.5 * q_f));
    vec2 q_w3 = q_f * q_f * (-0.5 + 0.5 * q_f);
    vec2 q_w12 = q_w1 + q_w2;
    vec2 q_o12 = q_w2 / q_w12;
    vec2 q_t0 = (q_i - 0.5) / q_sz, q_t3 = (q_i + 2.5) / q_sz, q_t12 = (q_i + 0.5 + q_o12) / q_sz;
    vec4 q_r = vec4(0.0);
    q_r += texture(aurea_source, vec2(q_t0.x, q_t0.y)) * q_w0.x * q_w0.y;
    q_r += texture(aurea_source, vec2(q_t12.x, q_t0.y)) * q_w12.x * q_w0.y;
    q_r += texture(aurea_source, vec2(q_t3.x, q_t0.y)) * q_w3.x * q_w0.y;
    q_r += texture(aurea_source, vec2(q_t0.x, q_t12.y)) * q_w0.x * q_w12.y;
    q_r += texture(aurea_source, vec2(q_t12.x, q_t12.y)) * q_w12.x * q_w12.y;
    q_r += texture(aurea_source, vec2(q_t3.x, q_t12.y)) * q_w3.x * q_w12.y;
    q_r += texture(aurea_source, vec2(q_t0.x, q_t3.y)) * q_w0.x * q_w3.y;
    q_r += texture(aurea_source, vec2(q_t12.x, q_t3.y)) * q_w12.x * q_w3.y;
    q_r += texture(aurea_source, vec2(q_t3.x, q_t3.y)) * q_w3.x * q_w3.y;
    vec2 q_lr = q_p / aurea.layer.xy;
    float q_in = step(-0.002, q_lr.x) * step(-0.002, q_lr.y) * step(q_lr.x, 1.002) * step(q_lr.y, 1.002);
    q_r = max(q_r, 0.0); q_r.rgb = min(q_r.rgb, vec3(max(q_r.a, 1e-6)) * 64.0);
    return q_r * q_in;
}
// mean value coordinates of q for a closed polygon (Floater 2003, with the tan(a/2) form robust for points on
// edges): returns weights in q_w (normalised), false if q is on a vertex (q_w = that vertex)
"""


def glsl_mvc(n):
    return f"""
bool bx_mvc(vec2 q_q, vec2 q_p[{n}], int q_np, out float q_w[{n}]) {{
    float q_sum = 0.0;
    vec2 q_s[{n}]; float q_r[{n}];
    for (int q_i = 0; q_i < {n}; ++q_i) {{
        q_w[q_i] = 0.0;
        if (q_i >= q_np) continue;
        q_s[q_i] = q_p[q_i] - q_q; q_r[q_i] = length(q_s[q_i]);
        if (q_r[q_i] < 1e-4) {{ q_w[q_i] = 1.0; return false; }}
    }}
    float q_t[{n}];
    for (int q_i = 0; q_i < {n}; ++q_i) {{
        if (q_i >= q_np) break;
        int q_j = q_i + 1 >= q_np ? 0 : q_i + 1;
        float q_cr = q_s[q_i].x * q_s[q_j].y - q_s[q_i].y * q_s[q_j].x;
        float q_dt = dot(q_s[q_i], q_s[q_j]);
        float q_den = q_r[q_i] * q_r[q_j] + q_dt;
        // tan(alpha/2) = sin / (1 + cos) = cr / (r_i r_j + dot)
        q_t[q_i] = abs(q_den) > 1e-9 ? q_cr / q_den : 0.0;
    }}
    for (int q_i = 0; q_i < {n}; ++q_i) {{
        if (q_i >= q_np) break;
        int q_h = q_i == 0 ? q_np - 1 : q_i - 1;
        float q_v = (q_t[q_h] + q_t[q_i]) / q_r[q_i];
        q_w[q_i] = q_v; q_sum += q_v;
    }}
    if (abs(q_sum) < 1e-12) return false;
    for (int q_i = 0; q_i < {n}; ++q_i) q_w[q_i] /= q_sum;
    return true;
}}
float bx_poly_sd(vec2 q_q, vec2 q_p[{n}], int q_np) {{       // signed distance, negative inside (even-odd)
    float q_d = 1e20; bool q_in = false;
    for (int q_i = 0; q_i < {n}; ++q_i) {{
        if (q_i >= q_np) break;
        int q_j = q_i + 1 >= q_np ? 0 : q_i + 1;
        vec2 q_a = q_p[q_i], q_b = q_p[q_j];
        q_d = min(q_d, bx_sd_seg(q_q, q_a, q_b));
        if ((q_a.y > q_q.y) != (q_b.y > q_q.y) && q_q.x < (q_b.x - q_a.x) * (q_q.y - q_a.y) / (q_b.y - q_a.y) + q_a.x)
            q_in = !q_in;
    }}
    return q_in ? -q_d : q_d;
}}
"""


# ---------------------------------------------------------------------------------------------------- script lib
BX_JS = r"""
// ---- BX shared script library (AureaScript: ES2020 subset, no classes, no regular expressions) ----
var BX_VERSION = "1.0.0";

function bxComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function bxLayer() {
    var c = bxComp();
    var s = c.selectedLayers || [];
    if (s.length > 0) return s[0];
    throw new Error("Select the layer that carries the effect.");
}
function bxEffects(layer) {
    var out = [];
    var e = layer.effects;
    if (!e) return out;
    var n = e.length !== undefined ? e.length : (e.numProperties || 0);
    // AE collections count from 1; plain arrays from 0: accept both
    for (var i = 0; i <= n; i++) {
        var x = null;
        try { x = e[i]; } catch (err) { x = null; }
        if (x && out.indexOf(x) < 0) out.push(x);
    }
    return out;
}
// the effect of this plugin on the layer: by display name, then by key (plugin id); added when missing
function bxEffect(layer, name, key, create) {
    var fx = null;
    try { fx = layer.effect(name); } catch (err) { fx = null; }
    if (!fx) { try { fx = layer.effect(key); } catch (err) { fx = null; } }
    if (!fx) {
        var all = bxEffects(layer);
        for (var i = 0; i < all.length; i++) {
            if (all[i].matchName === key || all[i].name === name) { fx = all[i]; break; }
        }
    }
    if (!fx && create) fx = layer.addEffect(key);
    if (!fx) throw new Error("Apply " + name + " to the layer first.");
    return fx;
}
function bxProp(fx, id) {
    var p = fx.property(id);
    if (!p) throw new Error("Parameter " + id + " not found on " + fx.name + ".");
    return p;
}
function bxClearKeys(p) {
    while (p.numKeys && p.numKeys > 0) p.removeKey(p.numKeys);
}
// write a value: t === null -> static (keys removed), else a keyframe at t
function bxSet(fx, id, v, t) {
    var p = bxProp(fx, id);
    if (t === null || t === undefined) {
        bxClearKeys(p);
        p.setValue(v);
    } else {
        p.setValueAtTime(t, v);
    }
}
function bxGet(fx, id, t) {
    var p = bxProp(fx, id);
    return (t === null || t === undefined) ? p.value : p.valueAtTime(t);
}
function bxMasks(layer) {
    var m = layer.masks || [];
    var out = [];
    var n = m.length || 0;
    for (var i = 0; i <= n; i++) {
        var x = null;
        try { x = m[i]; } catch (err) { x = null; }
        if (x && out.indexOf(x) < 0) out.push(x);
    }
    return out;
}
function bxMask(layer, index) {
    var all = bxMasks(layer);
    if (all.length === 0) throw new Error("The layer has no mask. Draw a mask on it first.");
    var i = Math.max(1, Math.min(all.length, Math.round(index || 1)));
    return all[i - 1];
}
function bxPt(v) { return [Number(v[0]) || 0, Number(v[1]) || 0]; }
function bxNormPath(p) {
    if (!p) throw new Error("Could not read the mask path.");
    var vs = p.vertices || [];
    var n = vs.length;
    var r = {vertices: [], inTangents: [], outTangents: [], closed: p.closed !== false};
    for (var i = 0; i < n; i++) {
        r.vertices.push(bxPt(vs[i]));
        r.inTangents.push(bxPt((p.inTangents || [])[i] || [0, 0]));
        r.outTangents.push(bxPt((p.outTangents || [])[i] || [0, 0]));
    }
    return r;
}
// mask path at a time: a time-aware property if the API offers one, else the stored shape at the playhead
function bxMaskPathAt(m, t) {
    var p = null;
    try { if (m.maskPath && m.maskPath.valueAtTime) p = m.maskPath.valueAtTime(t); } catch (err) { p = null; }
    if (!p) {
        try {
            var pr = m.property ? m.property("Mask Path") : null;
            if (pr && pr.valueAtTime) p = pr.valueAtTime(t);
        } catch (err) { p = null; }
    }
    if (!p) {
        var c = bxComp();
        var keep = c.time;
        c.time = t;
        p = m.path;
        c.time = keep;
    }
    return bxNormPath(p);
}
function bxSamePath(a, b) {
    if (a.vertices.length !== b.vertices.length || a.closed !== b.closed) return false;
    for (var i = 0; i < a.vertices.length; i++) {
        var lists = [[a.vertices, b.vertices], [a.inTangents, b.inTangents], [a.outTangents, b.outTangents]];
        for (var k = 0; k < 3; k++) {
            var u = lists[k][0][i], v = lists[k][1][i];
            if (Math.abs(u[0] - v[0]) > 1e-3 || Math.abs(u[1] - v[1]) > 1e-3) return false;
        }
    }
    return true;
}
// times to bake: the layer span (or the whole comp) every `step` frames, capped at `cap` samples
function bxTimes(layer, step, cap) {
    var c = bxComp();
    var fd = c.frameDuration || (1 / (c.frameRate || 30));
    var t0 = Math.max(0, layer.inPoint || 0), t1 = Math.min(c.duration, layer.outPoint || c.duration);
    if (!(t1 > t0)) { t0 = 0; t1 = c.duration; }
    var st = Math.max(1, Math.round(step || 1)) * fd;
    var n = Math.floor((t1 - t0) / st) + 1;
    if (n > cap) st = (t1 - t0) / (cap - 1);
    var out = [];
    for (var t = t0; t <= t1 + 1e-6; t += st) out.push(Math.round(t / fd) * fd);
    return out;
}
// is the mask animated over these times?
function bxAnimated(m, times) {
    if (times.length < 2) return false;
    var a = bxMaskPathAt(m, times[0]);
    var probe = [times[Math.floor(times.length / 3)], times[Math.floor(2 * times.length / 3)], times[times.length - 1]];
    for (var i = 0; i < probe.length; i++) {
        if (!bxSamePath(a, bxMaskPathAt(m, probe[i]))) return true;
    }
    return false;
}
// ---- bezier helpers (tangents relative to their vertex, AE convention) ----
function bxSegCount(p) { var n = p.vertices.length; return n < 2 ? 0 : (p.closed ? n : n - 1); }
function bxBez(p, s, t) {
    var n = p.vertices.length, e = (s + 1) % n;
    var a = p.vertices[s], d = p.vertices[e];
    var b = [a[0] + p.outTangents[s][0], a[1] + p.outTangents[s][1]];
    var c = [d[0] + p.inTangents[e][0], d[1] + p.inTangents[e][1]];
    var u = 1 - t;
    var w0 = u * u * u, w1 = 3 * u * u * t, w2 = 3 * u * t * t, w3 = t * t * t;
    return [w0 * a[0] + w1 * b[0] + w2 * c[0] + w3 * d[0], w0 * a[1] + w1 * b[1] + w2 * c[1] + w3 * d[1]];
}
// polyline of the path (sub points per segment)
function bxFlatten(p, sub) {
    var out = [];
    var ns = bxSegCount(p);
    if (ns === 0) return p.vertices.slice();
    for (var s = 0; s < ns; s++) {
        for (var k = 0; k < sub; k++) out.push(bxBez(p, s, k / sub));
    }
    if (!p.closed) out.push(p.vertices[p.vertices.length - 1].slice());
    return out;
}
// n points evenly spaced by arc length (closed: no duplicate end point)
function bxResample(p, n) {
    var poly = bxFlatten(p, 24);
    if (p.closed) poly.push(poly[0]);
    var acc = [0];
    for (var i = 1; i < poly.length; i++) {
        var dx = poly[i][0] - poly[i - 1][0], dy = poly[i][1] - poly[i - 1][1];
        acc.push(acc[i - 1] + Math.sqrt(dx * dx + dy * dy));
    }
    var L = acc[acc.length - 1];
    var out = [];
    var cnt = p.closed ? n : n - 1;
    var j = 1;
    for (var k = 0; k < n; k++) {
        var s = cnt > 0 ? L * k / cnt : 0;
        while (j < acc.length - 1 && acc[j] < s) j++;
        var a = acc[j - 1], b = acc[j];
        var h = b > a ? (s - a) / (b - a) : 0;
        out.push([poly[j - 1][0] + (poly[j][0] - poly[j - 1][0]) * h, poly[j - 1][1] + (poly[j][1] - poly[j - 1][1]) * h]);
    }
    return out;
}
// reduce a path to at most n vertices: keep it as is when it fits, else rebuild a smooth Catmull-Rom bezier
// through n arc-length samples (tangents = 1/6 of the neighbour difference)
function bxFit(p, n) {
    if (p.vertices.length <= n) return p;
    var pts = bxResample(p, n);
    var m = pts.length;
    var r = {vertices: pts, inTangents: [], outTangents: [], closed: p.closed};
    for (var i = 0; i < m; i++) {
        var a = pts[(i - 1 + m) % m], b = pts[(i + 1) % m];
        if (!p.closed && i === 0) a = pts[0];
        if (!p.closed && i === m - 1) b = pts[m - 1];
        var tx = (b[0] - a[0]) / 6, ty = (b[1] - a[1]) / 6;
        r.inTangents.push([-tx, -ty]);
        r.outTangents.push([tx, ty]);
    }
    return r;
}
function bxSignedArea(pts) {
    var s = 0;
    for (var i = 0; i < pts.length; i++) {
        var a = pts[i], b = pts[(i + 1) % pts.length];
        s += a[0] * b[1] - b[0] * a[1];
    }
    return s * 0.5;
}
// write one bezier path into the mask_params() set `prefix` of the effect (t null = static)
function bxWritePath(fx, prefix, n, p, t) {
    var q = bxFit(p, n);
    var cnt = q.vertices.length;
    bxSet(fx, prefix + "Count", cnt, t);
    bxSet(fx, prefix + "Closed", q.closed ? 1 : 0, t);
    bxSet(fx, prefix + "Units", 1, t);
    for (var i = 0; i < n; i++) {
        var v = i < cnt ? q.vertices[i] : q.vertices[cnt - 1];
        var a = i < cnt ? q.inTangents[i] : [0, 0];
        var b = i < cnt ? q.outTangents[i] : [0, 0];
        bxSet(fx, prefix + i + "x", v[0], t); bxSet(fx, prefix + i + "y", v[1], t);
        bxSet(fx, prefix + i + "ix", a[0], t); bxSet(fx, prefix + i + "iy", a[1], t);
        bxSet(fx, prefix + i + "ox", b[0], t); bxSet(fx, prefix + i + "oy", b[1], t);
    }
    return cnt;
}
// write a polygon (n points, resampled) into the poly_params() set `prefix`
function bxWritePoly(fx, prefix, n, pts, t) {
    bxSet(fx, prefix + "N", pts.length, t);
    for (var i = 0; i < n; i++) {
        var v = i < pts.length ? pts[i] : pts[pts.length - 1];
        bxSet(fx, prefix + i + "x", v[0], t); bxSet(fx, prefix + i + "y", v[1], t);
    }
}
// bake a mask into a path set: static when the mask does not move, else one keyframe per sample time
function bxBakePath(layer, fx, maskIndex, prefix, n, step) {
    var m = bxMask(layer, maskIndex);
    var times = bxTimes(layer, step, 600);
    if (!bxAnimated(m, times)) {
        var cnt = bxWritePath(fx, prefix, n, bxMaskPathAt(m, bxComp().time), null);
        return {keys: 0, vertices: cnt};
    }
    // clear old keys once, then key every sample
    var ids = [prefix + "Count", prefix + "Closed", prefix + "Units"];
    for (var i = 0; i < n; i++) {
        var sfx = ["x", "y", "ix", "iy", "ox", "oy"];
        for (var k = 0; k < sfx.length; k++) ids.push(prefix + i + sfx[k]);
    }
    for (var j = 0; j < ids.length; j++) bxClearKeys(bxProp(fx, ids[j]));
    var last = 0;
    for (var s = 0; s < times.length; s++) {
        last = bxWritePath(fx, prefix, n, bxMaskPathAt(m, times[s]), times[s]);
        if (typeof ui !== "undefined" && ui.progress) ui.progress((s + 1) / times.length, "Baking mask " + (s + 1) + " / " + times.length);
    }
    return {keys: times.length, vertices: last};
}
// layer size in px: the layer's own size when the API offers it, else the source's, else the comp's
function bxLayerSize(layer) {
    var w = 0, h = 0;
    try { w = Number(layer.width) || 0; h = Number(layer.height) || 0; } catch (err) { w = 0; }
    if (!(w > 0 && h > 0)) {
        try { w = Number(layer.source.width) || 0; h = Number(layer.source.height) || 0; } catch (err) { w = 0; }
    }
    if (!(w > 0 && h > 0)) { var c = bxComp(); w = c.width; h = c.height; }
    return [w, h];
}
// copy a property's animation (or static value) to another property
function bxCopyProp(src, dst) {
    var n = src.numKeys || 0;
    if (n === 0) { bxClearKeys(dst); dst.setValue(src.value); return 0; }
    var ts = [], vs = [];
    for (var k = 1; k <= n; k++) { ts.push(src.keyTime(k)); vs.push(src.keyValue(k)); }
    bxClearKeys(dst);
    if (dst.setValuesAtTimes) dst.setValuesAtTimes(ts, vs);
    else for (var j = 0; j < ts.length; j++) dst.setValueAtTime(ts[j], vs[j]);
    return n;
}
// 2D layer transform (anchor, scale %, rotation deg, position; no parent): layer px <-> comp px at time t
function bxPropAt(layer, name, t, fallback) {
    try {
        var pr = layer[name];
        if (pr && pr.valueAtTime) return pr.valueAtTime(t);
        if (pr && pr.value !== undefined) return pr.value;
    } catch (err) { }
    return fallback;
}
function bxXform(layer, t) {
    var ap = bxPropAt(layer, "anchorPoint", t, [0, 0]), ps = bxPropAt(layer, "position", t, [0, 0]);
    var sc = bxPropAt(layer, "scale", t, [100, 100]), rt = bxPropAt(layer, "rotation", t, 0);
    if (Array.isArray(rt)) rt = rt[rt.length - 1];
    return {a: [Number(ap[0]) || 0, Number(ap[1]) || 0], p: [Number(ps[0]) || 0, Number(ps[1]) || 0],
            s: [(Number(sc[0]) || 100) / 100, (Number(sc[1]) || 100) / 100], r: (Number(rt) || 0) * Math.PI / 180};
}
function bxLayerToComp(xf, q) {
    var x = (q[0] - xf.a[0]) * xf.s[0], y = (q[1] - xf.a[1]) * xf.s[1];
    var c = Math.cos(xf.r), s = Math.sin(xf.r);
    return [xf.p[0] + c * x - s * y, xf.p[1] + s * x + c * y];
}
function bxCompToLayer(xf, q) {
    var x = q[0] - xf.p[0], y = q[1] - xf.p[1];
    var c = Math.cos(-xf.r), s = Math.sin(-xf.r);
    var u = c * x - s * y, v = s * x + c * y;
    return [u / (xf.s[0] || 1) + xf.a[0], v / (xf.s[1] || 1) + xf.a[1]];
}
function bxReport(text) {
    if (typeof ui !== "undefined" && ui.toast) ui.toast(text); else app.alert(text);
}
function bxFail(err) {
    var msg = (err && err.message) ? err.message : String(err);
    if (typeof ui !== "undefined" && ui.alert) ui.alert(msg); else app.alert(msg);
    return false;
}
"""


def mask_ui(action_id, title, fn, panel=None):
    """A layer-menu action and, optionally, a layer-bar button that run `fn` of the script."""
    acts = [{"id": action_id, "title": title, "placement": "layer.menu", "call": fn}]
    return acts
