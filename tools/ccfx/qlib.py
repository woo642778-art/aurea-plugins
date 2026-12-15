"""High-quality building blocks shared by every suite (v2 rebuild).

GLSL_Q is a helper library (registered as LIBS["q"]) and the Python builders
below emit multi-pass graphs whose cost does not depend on the radius the user
picks, so large radii stay smooth instead of turning into steps or bands:

  gauss_stack   exact-sigma separable gaussian for any radius (13 passes)
  bloom_stack   multi-scale glow pyramid, 9 levels from ~1.5 px to ~512 px (18 passes)
  streak_chain  one-sided exponential streak, exact digit decomposition (3 passes)
  radial_chain  zoom / spin / god-ray accumulation in log steps (3 passes)
  dir_chain     directional box or gaussian blur in log steps (4 passes)
  hex_bokeh     uniform hexagon (or 12-sided) bokeh from skewed one-sided boxes

All lengths are given in layer px and converted with aurea.layer.z, so the
reduced preview and the full-size export match.
"""

GLSL_Q = r"""
// ---- Q: quality helpers ----
vec2 q_texel(sampler2D q_s) { return 1.0 / vec2(textureSize(q_s, 0)); }
float q_ign(vec2 q_p) { return fract(52.9829189 * fract(dot(q_p, vec2(0.06711056, 0.00583715)))); }
float q_jit() { return q_ign(gl_FragCoord.xy + 5.588238 * mod(aurea.time.y, 64.0)); }
float q_jit0() { return q_ign(gl_FragCoord.xy); }
uvec3 q_pcg3(uvec3 q_v) {
    q_v = q_v * 1664525u + 1013904223u;
    q_v.x += q_v.y * q_v.z; q_v.y += q_v.z * q_v.x; q_v.z += q_v.x * q_v.y;
    q_v ^= q_v >> 16u;
    q_v.x += q_v.y * q_v.z; q_v.y += q_v.z * q_v.x; q_v.z += q_v.x * q_v.y;
    return q_v;
}
vec3 q_hash3(vec3 q_p) { return vec3(q_pcg3(uvec3(ivec3(floor(q_p))))) * (1.0 / 4294967296.0); }
vec3 q_hash3i(vec2 q_p, float q_s) { return q_hash3(vec3(q_p, q_s)); }
float q_hash1(vec3 q_p) { return q_hash3(q_p).x; }
vec3 q_g3(vec3 q_c) { return normalize(q_hash3(q_c) * 2.0 - 1.0 + vec3(1e-5)); }
// Gradient noise, quintic fade, range about -1..1.
float q_noise(vec3 q_p) {
    vec3 q_i = floor(q_p); vec3 q_f = q_p - q_i;
    vec3 q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = dot(q_g3(q_i), q_f);
    float q_b = dot(q_g3(q_i + vec3(1, 0, 0)), q_f - vec3(1, 0, 0));
    float q_c = dot(q_g3(q_i + vec3(0, 1, 0)), q_f - vec3(0, 1, 0));
    float q_d = dot(q_g3(q_i + vec3(1, 1, 0)), q_f - vec3(1, 1, 0));
    float q_e = dot(q_g3(q_i + vec3(0, 0, 1)), q_f - vec3(0, 0, 1));
    float q_ff = dot(q_g3(q_i + vec3(1, 0, 1)), q_f - vec3(1, 0, 1));
    float q_g = dot(q_g3(q_i + vec3(0, 1, 1)), q_f - vec3(0, 1, 1));
    float q_h = dot(q_g3(q_i + vec3(1, 1, 1)), q_f - vec3(1, 1, 1));
    return 1.6 * mix(mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y),
                     mix(mix(q_e, q_ff, q_u.x), mix(q_g, q_h, q_u.x), q_u.y), q_u.z);
}
float q_noise01(vec3 q_p) { return clamp(q_noise(q_p) * 0.5 + 0.5, 0.0, 1.0); }
// Fractal sum with per-octave rotation (no axis-aligned artefacts). Returns about -1..1.
float q_fbm(vec3 q_p, int q_oct, float q_gain, float q_lac) {
    float q_s = 0.0; float q_a = 1.0; float q_n = 0.0;
    for (int q_k = 0; q_k < 10; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_a * q_noise(q_p); q_n += q_a;
        q_p = vec3(mat2(0.8, -0.6, 0.6, 0.8) * q_p.xy, q_p.z * 1.13) * q_lac + vec3(17.13, 9.71, 3.17);
        q_a *= q_gain;
    }
    return q_s / max(q_n, 1e-4);
}
float q_fbm01(vec3 q_p, int q_oct) { return clamp(q_fbm(q_p, q_oct, 0.5, 2.0) * 0.75 + 0.5, 0.0, 1.0); }
float q_ridged(vec3 q_p, int q_oct) {
    float q_s = 0.0; float q_a = 0.5; float q_w = 1.0;
    for (int q_k = 0; q_k < 10; ++q_k) {
        if (q_k >= q_oct) break;
        float q_r = 1.0 - abs(q_noise(q_p)); q_r *= q_r * q_w;
        q_s += q_r * q_a; q_w = clamp(q_r * 2.0, 0.0, 1.0);
        q_p = vec3(mat2(0.8, -0.6, 0.6, 0.8) * q_p.xy, q_p.z) * 2.03 + vec3(5.3, 1.7, 9.1); q_a *= 0.5;
    }
    return q_s;
}
// Cellular noise: x = F1, y = F2, zw = offset to nearest feature (cell units). q_j = jitter 0..1.
vec4 q_cell(vec3 q_p, float q_j) {
    vec2 q_i = floor(q_p.xy); vec2 q_f = q_p.xy - q_i;
    float q_d1 = 8.0; float q_d2 = 8.0; vec2 q_o = vec2(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        vec3 q_h = q_hash3(vec3(q_i + q_g, floor(q_p.z)));
        vec2 q_pt = q_g + 0.5 + (q_h.xy - 0.5) * q_j + 0.25 * q_j * sin(6.2831853 * (q_h.yx + fract(q_p.z)));
        vec2 q_d = q_pt - q_f; float q_l = length(q_d);
        if (q_l < q_d1) { q_d2 = q_d1; q_d1 = q_l; q_o = q_d; } else if (q_l < q_d2) { q_d2 = q_l; }
    }
    return vec4(q_d1, q_d2, q_o);
}
// Luma of a straight colour measured in sRGB (how threshold sliders feel).
float q_lumas(vec3 q_c) { return dot(aurea_linear_to_srgb(clamp(q_c, 0.0, 64.0)), vec3(0.2126, 0.7152, 0.0722)); }
// Soft-knee threshold on HDR brightness; returns 0..1 weight.
float q_knee(float q_b, float q_t, float q_k) {
    float q_s = clamp(q_b - q_t + q_k, 0.0, 2.0 * q_k);
    return max(q_s * q_s / (4.0 * q_k + 1e-5), q_b - q_t) / max(q_b, 1e-5);
}
// 4-tap anti-aliased 2x downsample (covers 4x4 texels of the source).
vec4 q_down(sampler2D q_s, vec2 q_uv) {
    vec2 q_t = q_texel(q_s);
    return 0.25 * (texture(q_s, q_uv + q_t * vec2(-1.0, -1.0)) + texture(q_s, q_uv + q_t * vec2(1.0, -1.0))
                 + texture(q_s, q_uv + q_t * vec2(-1.0, 1.0)) + texture(q_s, q_uv + q_t * vec2(1.0, 1.0)));
}
// Same, with each tap weighted by 1/(1+luma): suppresses single-pixel fireflies in glows.
vec4 q_downk(sampler2D q_s, vec2 q_uv) {
    vec2 q_t = q_texel(q_s);
    vec4 q_a = texture(q_s, q_uv + q_t * vec2(-1.0, -1.0)); vec4 q_b = texture(q_s, q_uv + q_t * vec2(1.0, -1.0));
    vec4 q_c = texture(q_s, q_uv + q_t * vec2(-1.0, 1.0)); vec4 q_d = texture(q_s, q_uv + q_t * vec2(1.0, 1.0));
    float q_wa = 1.0 / (1.0 + aurea_luma(q_a.rgb)); float q_wb = 1.0 / (1.0 + aurea_luma(q_b.rgb));
    float q_wc = 1.0 / (1.0 + aurea_luma(q_c.rgb)); float q_wd = 1.0 / (1.0 + aurea_luma(q_d.rgb));
    return (q_a * q_wa + q_b * q_wb + q_c * q_wc + q_d * q_wd) / (q_wa + q_wb + q_wc + q_wd);
}
// Smooth cubic B-spline upsampling with 4 bilinear taps (no grid pattern from low-res levels).
vec4 q_up(sampler2D q_s, vec2 q_uv) {
    vec2 q_ts = vec2(textureSize(q_s, 0));
    vec2 q_p = q_uv * q_ts - 0.5; vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    vec2 q_f2 = q_f * q_f; vec2 q_f3 = q_f2 * q_f;
    vec2 q_w0 = (1.0 - 3.0 * q_f + 3.0 * q_f2 - q_f3) / 6.0;
    vec2 q_w1 = (4.0 - 6.0 * q_f2 + 3.0 * q_f3) / 6.0;
    vec2 q_w2 = (1.0 + 3.0 * q_f + 3.0 * q_f2 - 3.0 * q_f3) / 6.0;
    vec2 q_w3 = q_f3 / 6.0;
    vec2 q_g0 = q_w0 + q_w1; vec2 q_g1 = q_w2 + q_w3;
    vec2 q_h0 = (q_i - 1.0 + q_w1 / q_g0 + 0.5) / q_ts;
    vec2 q_h1 = (q_i + 1.0 + q_w3 / q_g1 + 0.5) / q_ts;
    return q_g0.y * (q_g0.x * texture(q_s, vec2(q_h0.x, q_h0.y)) + q_g1.x * texture(q_s, vec2(q_h1.x, q_h0.y)))
         + q_g1.y * (q_g0.x * texture(q_s, vec2(q_h0.x, q_h1.y)) + q_g1.x * texture(q_s, vec2(q_h1.x, q_h1.y)));
}
// Sharp Catmull-Rom bicubic with 9 bilinear taps (for warps that magnify).
vec4 q_bicubic(sampler2D q_s, vec2 q_uv) {
    vec2 q_ts = vec2(textureSize(q_s, 0));
    vec2 q_pos = q_uv * q_ts; vec2 q_c = floor(q_pos - 0.5) + 0.5; vec2 q_f = q_pos - q_c;
    vec2 q_w0 = q_f * (-0.5 + q_f * (1.0 - 0.5 * q_f));
    vec2 q_w1 = 1.0 + q_f * q_f * (-2.5 + 1.5 * q_f);
    vec2 q_w2 = q_f * (0.5 + q_f * (2.0 - 1.5 * q_f));
    vec2 q_w3 = q_f * q_f * (-0.5 + 0.5 * q_f);
    vec2 q_w12 = q_w1 + q_w2;
    vec2 q_t0 = (q_c - 1.0) / q_ts; vec2 q_t3 = (q_c + 2.0) / q_ts; vec2 q_t12 = (q_c + q_w2 / q_w12) / q_ts;
    vec4 q_r = (texture(q_s, vec2(q_t0.x, q_t0.y)) * q_w0.x + texture(q_s, vec2(q_t12.x, q_t0.y)) * q_w12.x
              + texture(q_s, vec2(q_t3.x, q_t0.y)) * q_w3.x) * q_w0.y
             + (texture(q_s, vec2(q_t0.x, q_t12.y)) * q_w0.x + texture(q_s, vec2(q_t12.x, q_t12.y)) * q_w12.x
              + texture(q_s, vec2(q_t3.x, q_t12.y)) * q_w3.x) * q_w12.y
             + (texture(q_s, vec2(q_t0.x, q_t3.y)) * q_w0.x + texture(q_s, vec2(q_t12.x, q_t3.y)) * q_w12.x
              + texture(q_s, vec2(q_t3.x, q_t3.y)) * q_w3.x) * q_w3.y;
    q_r = max(q_r, vec4(0.0));
    q_r.a = min(q_r.a, 1.0);
    return q_r;
}
// Warp sampling: sharp bicubic where the warp magnifies, anisotropic multi-tap where it minifies.
// Call with the final source uv; derivatives are taken here (keep the call in uniform control flow).
vec4 q_warp(sampler2D q_s, vec2 q_uv) {
    vec2 q_ts = vec2(textureSize(q_s, 0));
    vec2 q_dx = dFdx(q_uv); vec2 q_dy = dFdy(q_uv);
    float q_lx = length(q_dx * q_ts); float q_ly = length(q_dy * q_ts);
    vec2 q_maj = q_lx > q_ly ? q_dx : q_dy;
    float q_len = max(q_lx, q_ly);
    if (q_len <= 1.25 || q_len > 48.0) return q_bicubic(q_s, q_uv);
    int q_n = int(min(ceil(q_len), 16.0));
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_n) break;
        q_acc += texture(q_s, q_uv + q_maj * ((float(q_i) + 0.5) / float(q_n) - 0.5));
    }
    return q_acc / float(q_n);
}
vec4 q_warps(vec2 q_uv) { return q_warp(aurea_source, q_uv); }
// Separable gaussian along one axis. q_step = one texel of q_s in uv along the axis,
// q_sig = sigma in texels of q_s. Pairs of texels are merged into single bilinear fetches.
vec4 q_gauss1(sampler2D q_s, vec2 q_uv, vec2 q_step, float q_sig) {
    if (q_sig < 0.08) return texture(q_s, q_uv);
    float q_r = ceil(3.0 * q_sig);
    float q_k = q_r > 64.0 ? q_r / 64.0 : 1.0;
    int q_n = int(min(ceil(q_r * 0.5 / q_k), 32.0));
    float q_i2 = 0.5 / (q_sig * q_sig);
    vec4 q_acc = texture(q_s, q_uv); float q_ws = 1.0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_a = float(2 * q_i + 1) * q_k; float q_b = float(2 * q_i + 2) * q_k;
        float q_wa = exp(-q_a * q_a * q_i2); float q_wb = exp(-q_b * q_b * q_i2);
        float q_w = q_wa + q_wb; float q_o = (q_a * q_wa + q_b * q_wb) / max(q_w, 1e-20);
        q_acc += (texture(q_s, q_uv + q_step * q_o) + texture(q_s, q_uv - q_step * q_o)) * q_w;
        q_ws += 2.0 * q_w;
    }
    return q_acc / q_ws;
}
vec2 q_clampl(vec2 q_uv) { return aurea_uv_from_layer(clamp(aurea_layer_uv(q_uv), vec2(0.0), vec2(1.0))); }
float q_inl(vec2 q_uv) { vec2 q_l = aurea_layer_uv(q_uv); return step(0.0, q_l.x) * step(0.0, q_l.y) * step(q_l.x, 1.0) * step(q_l.y, 1.0); }
// Anti-aliased step of a signed distance (px or any unit): 0 outside, 1 inside (d < 0).
float q_aastep(float q_d, float q_feather) {
    float q_w = max(fwidth(q_d) * 0.75, q_feather * 0.5);
    return 1.0 - smoothstep(-q_w, q_w, q_d);
}
float q_ease(float q_t) { q_t = clamp(q_t, 0.0, 1.0); return q_t * q_t * (3.0 - 2.0 * q_t); }
float q_ease5(float q_t) { q_t = clamp(q_t, 0.0, 1.0); return q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0); }
vec3 q_tosrgb(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, vec3(0.0))); }
vec3 q_tolin(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, vec3(0.0))); }
// Physically ordered spectrum colour for t in 0..1 (red to violet), energy balanced.
vec3 q_spectrum(float q_t) {
    vec3 q_c = clamp(vec3(1.5 - abs(4.0 * q_t - 1.0), 1.5 - abs(4.0 * q_t - 2.0), 1.5 - abs(4.0 * q_t - 3.0)), 0.0, 1.0);
    q_c = q_c * q_c * (3.0 - 2.0 * q_c);
    return q_c / max(dot(q_c, vec3(0.333)), 0.2) * 0.5;
}
// Combine premultiplied glow g onto premultiplied base. 0 Add 1 Screen 2 Lighten 3 Normal 4 glow only.
vec4 q_apply(vec4 q_base, vec4 q_g, int q_m) {
    if (q_m == 4) return q_g;
    if (q_m == 3) return q_g + q_base * (1.0 - clamp(q_g.a, 0.0, 1.0));
    vec3 q_c;
    if (q_m == 1) q_c = q_base.rgb + q_g.rgb - q_base.rgb * clamp(q_g.rgb, 0.0, 1.0);
    else if (q_m == 2) q_c = max(q_base.rgb, q_g.rgb);
    else q_c = q_base.rgb + q_g.rgb;
    return vec4(q_c, clamp(max(q_base.a, q_g.a), 0.0, 1.0));
}
// Package textures are read with textureLod so the wrap/filter of the texture applies.
vec4 q_ftex(sampler2D q_s, vec2 q_uv) { return textureLod(q_s, q_uv, 0.0); }
"""


# --------------------------------------------------------------------------
# Python graph builders
# --------------------------------------------------------------------------

class Graph:
    """Accumulates passes. Every body is a complete aurea_main shader body."""

    def __init__(self, libs=("q",)):
        self.passes = []
        self.libs = list(libs)

    def add(self, body, target=None, scale=1.0, inputs=None, libs=None):
        p = {"body": body, "libs": list(libs or self.libs)}
        if target:
            p["target"] = target
        if scale != 1.0:
            p["scale"] = scale
        if inputs:
            p["inputs"] = {k: k for k in inputs}
        self.passes.append(p)
        return target

    def final(self, body, inputs=None, libs=None):
        self.add(body, None, 1.0, inputs, libs)
        return self.passes


def _src_read(src, clamp_expr):
    if src == "aurea_source" and clamp_expr != "false":
        return f"texture(aurea_source, ({clamp_expr}) ? q_clampl(q_uv) : q_uv)"
    return f"texture({src}, q_uv)"


def gauss_stack(g, p, sigma_px, src="aurea_source", clamp_expr="false", consumer_scale=1.0, aspect="0.0", prelude=""):
    """Gaussian of exactly sigma_px (layer px) for any size. Returns (glsl, inputs).

    glsl defines  vec4 {p}_blur(vec2 uv)  for the consuming pass (which must list `inputs`).
    aspect: GLSL expression, >0 widens horizontally (sigma_x = s*exp(a), sigma_y = s*exp(-a)).
    """
    common = prelude + f"""
float {p}_sf(float q_ps) {{ return max({sigma_px}, 0.0) * aurea.layer.z / q_ps; }}
float {p}_lv(float q_ps) {{ return clamp(log2(max({p}_sf(q_ps), 1e-4) / 4.0), 0.0, 3.0); }}
bool {p}_on(int q_k, float q_ps) {{ int q_k0 = int(floor({p}_lv(q_ps))); return q_k == q_k0 || q_k == min(q_k0 + 1, 3); }}
float {p}_cum(int q_k) {{ return q_k == 0 ? 0.0 : (q_k == 1 ? 2.6 : (q_k == 2 ? 11.6 : 47.6)); }}
float {p}_sig(int q_k, float q_ps) {{ float q_s = {p}_sf(q_ps); return sqrt(max(q_s * q_s - {p}_cum(q_k), 0.0)) / exp2(float(q_k)); }}
vec2 {p}_ax() {{ return vec2(exp({aspect}), exp(-({aspect}))); }}
"""
    srcrd = _src_read(src, clamp_expr)
    sread = f"vec4 {p}_src(vec2 q_uv) {{ return {srcrd}; }}\n"
    ins0 = [] if src == "aurea_source" else [src]
    # downsample chain
    g.add(common + sread + f"""
vec4 aurea_main(vec2 uv) {{
    if ({p}_lv(0.5) + 1.0 < 1.0) return vec4(0.0);
    vec2 q_t = 1.0 / (aurea.region.zw * aurea.layer.z * 2.0);
    return 0.25 * ({p}_src(uv + q_t * vec2(-1.0, -1.0)) + {p}_src(uv + q_t * vec2(1.0, -1.0))
                 + {p}_src(uv + q_t * vec2(-1.0, 1.0)) + {p}_src(uv + q_t * vec2(1.0, 1.0)));
}}""", f"{p}d1", 0.5, ins0)
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if ({p}_lv(0.25) + 1.0 < 2.0) return vec4(0.0); return q_down({p}d1, uv); }}""",
          f"{p}d2", 0.25, [f"{p}d1"])
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if ({p}_lv(0.125) + 1.0 < 3.0) return vec4(0.0); return q_down({p}d2, uv); }}""",
          f"{p}d3", 0.125, [f"{p}d2"])
    # level 0 at full resolution
    g.add(common + sread + f"""
vec4 aurea_main(vec2 uv) {{
    if (!{p}_on(0, 1.0)) return vec4(0.0);
    float q_s = {p}_sig(0, 1.0) * {p}_ax().x;
    vec2 q_st = vec2(1.0 / (aurea.region.z * aurea.layer.z), 0.0);
    if (q_s < 0.08) return {p}_src(uv);
    float q_r = ceil(3.0 * q_s); int q_n = int(min(ceil(q_r * 0.5), 32.0)); float q_i2 = 0.5 / (q_s * q_s);
    vec4 q_acc = {p}_src(uv); float q_ws = 1.0;
    for (int q_i = 0; q_i < 32; ++q_i) {{
        if (q_i >= q_n) break;
        float q_a = float(2 * q_i + 1); float q_b = q_a + 1.0;
        float q_wa = exp(-q_a * q_a * q_i2); float q_wb = exp(-q_b * q_b * q_i2);
        float q_w = q_wa + q_wb; float q_o = (q_a * q_wa + q_b * q_wb) / max(q_w, 1e-20);
        q_acc += ({p}_src(uv + q_st * q_o) + {p}_src(uv - q_st * q_o)) * q_w; q_ws += 2.0 * q_w;
    }}
    return q_acc / q_ws;
}}""", f"{p}h0", 1.0, ins0)
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on(0, 1.0)) return vec4(0.0);
    return q_gauss1({p}h0, uv, vec2(0.0, q_texel({p}h0).y), {p}_sig(0, 1.0) * {p}_ax().y); }}""",
          f"{p}v0", 1.0, [f"{p}h0"])
    for k, sc, dsrc in ((1, 0.5, f"{p}d1"), (2, 0.25, f"{p}d2")):
        g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on({k}, {sc})) return vec4(0.0);
    return q_gauss1({dsrc}, uv, vec2(q_texel({dsrc}).x, 0.0), {p}_sig({k}, {sc}) * {p}_ax().x); }}""",
              f"{p}h{k}", sc, [dsrc])
        g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on({k}, {sc})) return vec4(0.0);
    return q_gauss1({p}h{k}, uv, vec2(0.0, q_texel({p}h{k}).y), {p}_sig({k}, {sc}) * {p}_ax().y); }}""",
              f"{p}v{k}", sc, [f"{p}h{k}"])
    # level 3: two stages so any sigma stays alias-free
    sa = f"min({p}_sig(3, 0.125), 16.0)"
    sb = f"sqrt(max({p}_sig(3, 0.125) * {p}_sig(3, 0.125) - 256.0, 0.0))"
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on(3, 0.125)) return vec4(0.0);
    return q_gauss1({p}d3, uv, vec2(q_texel({p}d3).x, 0.0), {sa} * {p}_ax().x); }}""", f"{p}h3", 0.125, [f"{p}d3"])
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on(3, 0.125)) return vec4(0.0);
    return q_gauss1({p}h3, uv, vec2(0.0, q_texel({p}h3).y), {sa} * {p}_ax().y); }}""", f"{p}v3", 0.125, [f"{p}h3"])
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on(3, 0.125)) return vec4(0.0);
    return q_gauss1({p}v3, uv, vec2(q_texel({p}v3).x, 0.0), {sb} * {p}_ax().x); }}""", f"{p}h3b", 0.125, [f"{p}v3"])
    g.add(common + f"""
vec4 aurea_main(vec2 uv) {{ if (!{p}_on(3, 0.125)) return vec4(0.0);
    return q_gauss1({p}h3b, uv, vec2(0.0, q_texel({p}h3b).y), {sb} * {p}_ax().y); }}""", f"{p}v3b", 0.125, [f"{p}h3b"])
    consumer = common + sread + f"""
vec4 {p}_lev(int q_k, vec2 uv) {{
    if (q_k == 0) return texture({p}v0, uv);
    if (q_k == 1) return q_up({p}v1, uv);
    if (q_k == 2) return q_up({p}v2, uv);
    return q_up({p}v3b, uv);
}}
vec4 {p}_blur(vec2 uv) {{
    float q_s = {p}_sf({consumer_scale});
    if (q_s < 0.08) return {p}_src(uv);
    float q_l = {p}_lv({consumer_scale}); int q_k0 = int(floor(q_l)); float q_t = q_l - float(q_k0);
    vec4 q_a = {p}_lev(q_k0, uv);
    if (q_t < 0.001 || q_k0 >= 3) return q_a;
    return mix(q_a, {p}_lev(q_k0 + 1, uv), q_t);
}}
"""
    inputs = [f"{p}v0", f"{p}v1", f"{p}v2", f"{p}v3b"] + ins0
    return consumer, inputs


def bloom_stack(g, p, extract_body, aspect="0.0", extract_inputs=None):
    """Multi-scale glow. extract_body must define aurea_main (runs at scale 0.5, target {p}e).

    Returns (glsl, inputs); glsl defines
      vec4 {p}_level(int k, vec2 uv)        k = 0..8, sigma about 1.5, 4, 8, 16 ... 512 px
      float {p}_sig(int k)                  that sigma in px
      vec4 {p}_bloom(vec2 uv, float R, float tail)   normalised glow of radius R px with a long tail
    """
    g.add(extract_body, f"{p}e", 0.5, extract_inputs)
    T = [4, 8, 16, 32, 64, 128, 256, 512]
    prev, prev_t = f"{p}e", 1.5
    scales = [0.5, 0.25, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125]
    for i, (t, sc) in enumerate(zip(T, scales)):
        add = (t * t - prev_t * prev_t) ** 0.5
        k = i + 1
        down = i in (1, 2)
        if down:
            hbody = f"""
vec4 {p}_vs(vec2 q_uv) {{ vec2 q_t = q_texel({prev}); return 0.5 * (texture({prev}, q_uv - vec2(0.0, q_t.y)) + texture({prev}, q_uv + vec2(0.0, q_t.y))); }}
vec4 aurea_main(vec2 uv) {{
    float q_s = {add:.4f} * aurea.layer.z * 2.0 * exp({aspect});
    vec2 q_st = vec2(q_texel({prev}).x, 0.0);
    float q_r = ceil(3.0 * q_s); int q_n = int(min(ceil(q_r), 24.0)); float q_i2 = 0.5 / max(q_s * q_s, 1e-4);
    vec4 q_acc = {p}_vs(uv); float q_ws = 1.0;
    float q_kk = q_r > 24.0 ? q_r / 24.0 : 1.0;
    for (int q_i = 1; q_i <= 24; ++q_i) {{
        if (q_i > q_n) break;
        float q_o = float(q_i) * q_kk; float q_w = exp(-q_o * q_o * q_i2);
        q_acc += ({p}_vs(uv + q_st * q_o) + {p}_vs(uv - q_st * q_o)) * q_w; q_ws += 2.0 * q_w;
    }}
    return q_acc / q_ws;
}}"""
        else:
            hbody = f"""
vec4 aurea_main(vec2 uv) {{
    return q_gauss1({prev}, uv, vec2(q_texel({prev}).x, 0.0), {add:.4f} * aurea.layer.z * exp({aspect}));
}}"""
        g.add(hbody, f"{p}h{k}", sc, [prev])
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    return q_gauss1({p}h{k}, uv, vec2(0.0, q_texel({p}h{k}).y), {add:.4f} * aurea.layer.z * exp(-({aspect})));
}}""", f"{p}v{k}", sc, [f"{p}h{k}"])
        prev, prev_t = f"{p}v{k}", t
    sig = [1.5] + T
    sig_glsl = ", ".join(f"{s:.1f}" for s in sig)
    levels = "\n".join(
        f"    if (q_k == {k}) return q_up({p}v{k}, uv);" for k in range(1, 9))
    consumer = f"""
float {p}_sig(int q_k) {{ float q_t[9] = float[9]({sig_glsl}); return q_t[clamp(q_k, 0, 8)]; }}
vec4 {p}_level(int q_k, vec2 uv) {{
    if (q_k <= 0) return q_up({p}e, uv);
{levels}
    return q_up({p}v8, uv);
}}
float {p}_w(int q_k, float q_r, float q_tail) {{
    float q_c = max(q_r * 0.42, 1.0);
    float q_x = log2({p}_sig(q_k) / q_c);
    float q_w = exp(-0.5 * q_x * q_x / 0.81);
    if (q_x > 0.0) q_w = max(q_w, q_tail * exp2(-0.9 * q_x));
    return q_w;
}}
vec4 {p}_bloom(vec2 uv, float q_r, float q_tail) {{
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_k = 0; q_k <= 8; ++q_k) {{
        float q_w = {p}_w(q_k, q_r, q_tail);
        if (q_w < 0.002) continue;
        q_acc += {p}_level(q_k, uv) * q_w; q_ws += q_w;
    }}
    return q_acc / max(q_ws, 1e-4);
}}
"""
    inputs = [f"{p}e"] + [f"{p}v{k}" for k in range(1, 9)]
    return consumer, inputs


def _ins(inp):
    return [inp] if inp != "aurea_source" else None


def streak_chain(g, p, src, dir_expr, len_expr, scale=0.5, active="true", decay="vec3(4.6)", prelude=""):
    """One-sided exponential streak: S(x) = sum_k src(x - dir * k * u) * exp(-decay * k * u / L), k = 0..215.

    u = L / 215 px. 3 passes (base-6 digits, pass 0 with 3 jittered sub-steps). dir is a unit vector in px
    (0 deg = up: vec2(sin a, -cos a)). decay is a vec3 per channel (dispersion). Lengths are layer px, offsets
    go through aurea_px_to_uv so the chain can run at any scale and read inputs of any scale.
    Multiply the result by {p}_norm() (in the consumer) so a 1 px source gives a streak of the same value.
    Returns (target, norm_glsl).
    """
    for n in range(3):
        inp = src if n == 0 else f"{p}{n - 1}"
        sub = 3 if n == 0 else 1
        g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5);
    float q_u = q_l / 215.0;
    vec3 q_lam = ({decay}) / q_l;
    float q_b = {6 ** n:.1f};
    float q_j = {"q_jit0()" if n == 0 else "0.0"};
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 6; ++q_k) {{
        for (int q_s = 0; q_s < {sub}; ++q_s) {{
            float q_o = (float(q_k) + {"(float(q_s) + q_j) / 3.0" if n == 0 else "0.0"}) * q_b * q_u;
            vec3 q_w = exp(-q_lam * q_o);
            vec4 q_c = texture({inp}, uv - aurea_px_to_uv(q_d * q_o));
            q_acc += vec4(q_c.rgb * q_w, q_c.a * q_w.g);
        }}
    }}
    return q_acc / {float(sub):.1f};
}}""", f"{p}{n}", scale, _ins(inp))
    norm = f"(max({len_expr}, 0.5) / 215.0 * aurea.layer.z * {scale:.4f})"
    return f"{p}2", norm


def radial_chain(g, p, src, center_expr, amount_expr, mode="zoom", scale=0.5, decay="0.0", active="true",
                 taps=16, prelude="", outward=False, centered=False):
    """Zoom or spin accumulation in 3 passes (taps^3 effective samples, no gaps).

    zoom: samples at c + (p - c) * exp(-a t), a = -ln(1 - amount) (geometric steps, exact composition).
          outward=True samples at c + (p - c) * exp(+a t) instead (light pulled away from the centre).
    spin: rotation by amount * (t - 0.5) radians (aspect corrected).
    decay: exponential weight along t in pass 0 (god rays fade with distance).
    Returns the target name. Inactive passes return the input unchanged.
    """
    for n in range(3):
        inp = src if n == 0 else f"{p}{n - 1}"
        frac = 1.0 / (taps ** n)
        if mode == "zoom":
            sgn = "" if outward else "-"
            tt = "(q_t - 0.5)" if centered else "q_t"
            samp = f"texture({inp}, aurea_uv_from_layer(q_c + (q_lp - q_c) * exp({sgn}q_a * {tt})))"
        else:
            samp = f"texture({inp}, aurea_uv_from_layer(q_c + q_rot2(q_lp - q_c, q_a * (q_t - 0.5))))"
        amount = f"(-log(max(1.0 - clamp({amount_expr}, 0.0, 0.995), 0.005)))" if mode == "zoom" else f"({amount_expr})"
        g.add(prelude + f"""
vec2 q_rot2(vec2 q_v, float q_an) {{ float q_cs = cos(q_an); float q_sn = sin(q_an);
    vec2 q_asp = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    vec2 q_w = q_v * q_asp; return vec2(q_cs * q_w.x - q_sn * q_w.y, q_sn * q_w.x + q_cs * q_w.y) / q_asp; }}
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return texture({inp}, uv);
    vec2 q_c = aurea_layer_uv({center_expr});
    vec2 q_lp = aurea_layer_uv(uv);
    float q_a = {amount} * {frac:.8f};
    float q_j = {"q_jit0()" if n == 0 else "0.5"};
    float q_dc = ({decay}) * {1.0 if n == 0 else 0.0:.1f};
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < {taps}; ++q_i) {{
        float q_t = (float(q_i) + q_j) / {float(taps):.1f};
        float q_w = exp(-q_dc * q_t);
        q_acc += {samp} * q_w; q_ws += q_w;
    }}
    return q_acc / q_ws;
}}""", f"{p}{n}", scale, _ins(inp))
    return f"{p}2"


def dir_chain(g, p, src, dir_expr, len_expr, gauss_expr="false", scale=1.0, centered=True, prelude="", passes=4):
    """Directional blur of total length len_expr (layer px) in log passes of 8 taps (8^passes effective).
    centered: box over [-L/2, L/2); else one-sided [0, L) trailing behind the motion."""
    for n in range(passes):
        inp = src if n == 0 else f"{p}{n - 1}"
        frac = 1.0 / (8 ** n)
        g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.0) * {frac:.8f};
    if (q_l * aurea.layer.z < 0.05) return texture({inp}, uv);
    float q_j = {"q_jit0()" if n == 0 else "0.5"};
    bool q_g = {gauss_expr};
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_t = (float(q_i) + q_j) / 8.0 - {0.5 if centered else 0.0:.1f};
        float q_w = q_g ? exp(-0.5 * q_t * q_t / 0.0625) : 1.0;
        q_acc += texture({inp}, uv - aurea_px_to_uv(q_d * (q_t * q_l))) * q_w; q_ws += q_w;
    }}
    return q_acc / q_ws;
}}""", f"{p}{n}", scale, _ins(inp))
    return f"{p}{passes - 1}"


def line_box(g, p, src, dir_expr, len_expr, scale, active="true", prelude=""):
    """One-sided uniform line [0, L) px: 2 passes of 16 taps (256 effective). Returns the target."""
    for n in range(2):
        inp = src if n == 0 else f"{p}a"
        frac = 1.0 if n == 0 else 1.0 / 16.0
        g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.0) * {frac:.6f};
    float q_j = {"q_jit0()" if n == 0 else "0.5"};
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 16; ++q_i) q_acc += texture({inp}, uv - aurea_px_to_uv(q_d * ((float(q_i) + q_j) / 16.0 * q_l)));
    return q_acc / 16.0;
}}""", f"{p}{'a' if n == 0 else 'b'}", scale, _ins(inp))
    return f"{p}b"


def gauss_hv(g, p, src, sigma_px, scale, aspect="0.0", active="true", src_scale=None):
    """One separable gaussian (H then V) of sigma_px layer px at pass scale `scale`. Returns the V target.
    When the input has a higher resolution (src_scale > scale) the H pass prefilters vertically."""
    ratio = (src_scale or scale) / scale
    pre = ""
    if ratio > 1.01:
        pre = f"""vec4 {p}_vs(vec2 q_uv) {{ vec2 q_t = q_texel({src}); return 0.5 * (texture({src}, q_uv - vec2(0.0, q_t.y * 0.5 * {ratio:.3f})) + texture({src}, q_uv + vec2(0.0, q_t.y * 0.5 * {ratio:.3f}))); }}
"""
        rd = f"{p}_vs"
    else:
        rd = None
    if rd:
        hbody = pre + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    float q_s = max({sigma_px}, 0.0) * aurea.layer.z * {ratio:.4f} * exp({aspect});
    vec2 q_st = vec2(q_texel({src}).x, 0.0);
    float q_r = ceil(3.0 * q_s); float q_kk = q_r > 24.0 ? q_r / 24.0 : 1.0; int q_n = int(min(ceil(q_r), 24.0));
    float q_i2 = 0.5 / max(q_s * q_s, 1e-4);
    vec4 q_acc = {rd}(uv); float q_ws = 1.0;
    for (int q_i = 1; q_i <= 24; ++q_i) {{
        if (q_i > q_n) break;
        float q_o = float(q_i) * q_kk; float q_w = exp(-q_o * q_o * q_i2);
        q_acc += ({rd}(uv + q_st * q_o) + {rd}(uv - q_st * q_o)) * q_w; q_ws += 2.0 * q_w;
    }}
    return q_acc / q_ws;
}}"""
    else:
        hbody = f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    return q_gauss1({src}, uv, vec2(q_texel({src}).x, 0.0), max({sigma_px}, 0.0) * aurea.layer.z * exp({aspect}));
}}"""
    g.add(hbody, f"{p}h", scale, _ins(src))
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    return q_gauss1({p}h, uv, vec2(0.0, q_texel({p}h).y), max({sigma_px}, 0.0) * aurea.layer.z * exp(-({aspect})));
}}""", f"{p}v", scale, [f"{p}h"])
    return f"{p}v"


def hex_bokeh(g, p, src, radius_expr, rot_expr, active_b="true", aniso="1.0", scale=0.5, prelude=""):
    """Uniform hexagon bokeh = sum of 3 rhombi, each the convolution of two one-sided lines.
    A second hexagon rotated by 30 degrees is built when active_b is true (round shape).
    Returns (glsl, inputs) with  vec4 {p}_hex(vec2 uv, bool both).
    """
    outs = {}
    for tag, extra, act in (("A", "0.0", "true"), ("B", "0.5235988", active_b)):
        def d(i, extra=extra):
            ang = f"({rot_expr} + {extra} + {i}.0 * 2.0943951)"
            return f"vec2(sin({ang}) * {aniso}, -cos({ang}))"
        lines = []
        for i in range(3):
            lines.append(line_box(g, f"{p}{tag}l{i}", src, d(i), radius_expr, scale, act, prelude))
        rh = []
        for i in range(3):
            rh.append(line_box(g, f"{p}{tag}r{i}", lines[i], d((i + 1) % 3), radius_expr, scale, act, prelude))
        outs[tag] = rh
    ins = outs["A"] + outs["B"]
    consumer = f"""
vec4 {p}_hex(vec2 uv, bool q_both) {{
    vec4 q_a = (q_up({ins[0]}, uv) + q_up({ins[1]}, uv) + q_up({ins[2]}, uv)) / 3.0;
    if (!q_both) return q_a;
    vec4 q_b = (q_up({ins[3]}, uv) + q_up({ins[4]}, uv) + q_up({ins[5]}, uv)) / 3.0;
    return 0.5 * (q_a + q_b);
}}
"""
    return consumer, ins


def blur_pyramid(g, p, src, src_scale=1.0, levels=7, top_scale=1.0):
    """Gaussian levels sigma_k = 2^k px (k = 1..levels) built incrementally (H/V per level, 2 passes each).
    Returns (glsl, inputs) with  vec4 {p}_var(vec2 uv, float sigma_px)  that blends the two nearest levels
    (level 0 = the source itself), for blur amounts that vary per pixel (tilt-shift, depth blur)."""
    scales = [top_scale, top_scale, 0.5, 0.5, 0.25, 0.25, 0.125, 0.125, 0.125][:levels]
    prev, prev_s, prev_scale = src, 0.0, src_scale
    outs = []
    for k in range(1, levels + 1):
        sig = 2.0 ** k
        add = (sig * sig - prev_s * prev_s) ** 0.5
        sc = min(scales[k - 1], prev_scale)
        tgt = gauss_hv(g, f"{p}{k}", prev, f"{add:.4f}", sc, src_scale=prev_scale)
        outs.append(tgt)
        prev, prev_s, prev_scale = tgt, sig, sc
    reads = "\n".join(f"    if (q_k == {k}) return q_up({o}, uv);" for k, o in enumerate(outs, start=1))
    srcread = "texture(aurea_source, uv)" if src == "aurea_source" else f"texture({src}, uv)"
    glsl = f"""
vec4 {p}_lev(int q_k, vec2 uv) {{
    if (q_k <= 0) return {srcread};
{reads}
    return q_up({outs[-1]}, uv);
}}
vec4 {p}_var(vec2 uv, float q_sig) {{
    if (q_sig < 0.35) return {p}_lev(0, uv);
    float q_l = clamp(log2(max(q_sig, 1e-3)), 0.0, {float(levels):.1f});
    if (q_sig < 2.0) return mix({p}_lev(0, uv), {p}_lev(1, uv), clamp((q_sig - 0.35) / 1.65, 0.0, 1.0));
    int q_k0 = int(floor(q_l)); float q_t = q_l - float(q_k0);
    if (q_k0 >= {levels}) return {p}_lev({levels}, uv);
    return mix({p}_lev(q_k0, uv), {p}_lev(q_k0 + 1, uv), q_t);
}}
"""
    ins = outs + ([] if src == "aurea_source" else [src])
    return glsl, ins
