"""SX Lighting (v2): counterparts of the Sapphire lighting effects, rebuilt on the qlib multi-scale engine.

Glows use the 9-level bloom pyramid (1.5 px to 512 px) with per-channel width and X/Y width; glint rays use
an exact one-sided exponential kernel in two passes (base-15 digits, 225 positions with jittered sub-steps)
so long rays never break into copies; the rainbow glint carries a complex exponential through the same chain
to colour the rays along their length; rays use the 4096-sample geometric zoom kernel. Generators (aurora,
light leak, spotlight, flare, zap) are analytic and resolution independent, with blue-noise dithering on
smooth gradients. Every length is in layer px.
"""
from lib import F, I, A, PT, C, B, E
from qlib import Graph, bloom_stack, gauss_hv, radial_chain

COMBINE = ["Add", "Screen", "Lighten", "Effect Only"]


def tex(asset, filt="linear", wrap="repeat"):
    return {"asset": asset, "colorSpace": "data", "filter": filt, "wrap": wrap}


T_BN = {"bnTex": tex("bluenoise_128.png", "nearest")}
T_DIRT = {"dirtTex": tex("lensdirt_2048.png", "linear", "clamp")}

SL = r"""
const vec3 SL_Y = vec3(0.2126, 0.7152, 0.0722);
vec2 sl_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float sl_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
float sl_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
// Box-filtered coverage of a band of half-width q_w at distance q_d for a pixel q_a wide.
float sl_cov(float q_d, float q_w, float q_a) {
    q_w = max(q_w, 0.0);
    return clamp((min(q_d + 0.5 * q_a, q_w) - max(q_d - 0.5 * q_a, -q_w)) / max(q_a, 1e-4), 0.0, 1.0);
}
vec4 sl_glow(vec3 q_c) { q_c = max(q_c, vec3(0.0)); return vec4(q_c, clamp(max(q_c.r, max(q_c.g, q_c.b)), 0.0, 1.0)); }
vec4 sl_comb(vec4 q_base, vec4 q_g, float q_mode) { int q_m = int(q_mode + 0.5); return q_apply(q_base, q_g, q_m >= 3 ? 4 : q_m); }
// 2D value noise (quintic), -1..1; cheap enough for many evaluations per pixel.
float sl_vn(vec2 q_p, float q_s) {
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    vec2 q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = q_hash3(vec3(q_i, q_s)).x;
    float q_b = q_hash3(vec3(q_i + vec2(1.0, 0.0), q_s)).x;
    float q_c = q_hash3(vec3(q_i + vec2(0.0, 1.0), q_s)).x;
    float q_d = q_hash3(vec3(q_i + vec2(1.0, 1.0), q_s)).x;
    return mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y) * 2.0 - 1.0;
}
float sl_vfbm(vec2 q_p, float q_s, int q_oct) {
    float q_r = 0.0; float q_a = 0.5; float q_n = 0.0;
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_oct) break;
        q_r += q_a * sl_vn(q_p, q_s + float(q_k) * 17.0); q_n += q_a;
        q_p = mat2(0.8, -0.6, 0.6, 0.8) * q_p * 2.03 + vec2(3.1, 1.7); q_a *= 0.5;
    }
    return q_r / max(q_n, 1e-4);
}
"""

# Blue-noise dither of a straight colour (sRGB step of +-0.5/255, reshuffled every frame).
SL_BN = r"""
vec3 sl_dither(vec3 q_c) {
    vec2 q_o = floor(q_hash3(vec3(aurea.time.y, 7.0, 3.0)).xy * 128.0);
    float q_n = textureLod(bnTex, (gl_FragCoord.xy + q_o) / 128.0, 0.0).r - 0.5;
    return q_tolin(q_tosrgb(q_c) + q_n / 255.0);
}
"""


def extract(color="mix(vec3(aurea_luma(q_c.rgb)), q_c.rgb, srcColor)"):
    """Highlight extraction at half resolution: anti-flicker 4x4 downsample + soft-knee threshold."""
    return SL + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_w = q_knee(q_lumas(q_s.rgb), threshold, max(softness, 0.002) * 0.5);
    return vec4(({color}) * q_w, 0.0);
}}"""


def glow_fx(slug, name, orig, desc, params, extract_body, final_body, aspect="0.0", textures=None):
    g = Graph()
    cons, ins = bloom_stack(g, "bm", extract_body, aspect=aspect)
    d = dict(slug=slug, name=name, orig=orig, cat="Lighting", margin=400, desc=desc, params=params,
             passes=g.final(SL + cons + final_body, ins))
    if textures:
        d["textures"] = textures
    return d


def base_glow_params(threshold=0.6, width=40.0, bright=1.5, color="#FFFFFF", src=1.0):
    return [F("brightness", "Brightness", bright, 0, 10), F("width", "Width", width, 1, 1000),
            F("threshold", "Threshold", threshold, 0, 1.5), F("softness", "Threshold Softness", 0.3, 0, 1),
            F("falloff", "Long Falloff", 0.4, 0, 1), F("srcColor", "Source Color", src, 0, 1),
            C("glowColor", "Color", color)]


# ---------------------------------------------------------------- Glow
GLOW = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    float q_r = max(width, 0.5) * sqrt(max(widthX * widthY, 1e-4));
    vec3 q_w = max(vec3(widthRed, widthGreen, widthBlue), vec3(0.01)) * q_r;
    vec3 q_g;
    if (abs(q_w.r - q_w.g) + abs(q_w.g - q_w.b) < 1e-3 * q_r) q_g = bm_bloom(uv, q_w.g, falloff).rgb;
    else q_g = vec3(bm_bloom(uv, q_w.r, falloff).r, bm_bloom(uv, q_w.g, falloff).g, bm_bloom(uv, q_w.b, falloff).b);
    q_g *= glowColor.rgb * brightness;
    return sl_comb(q_base, sl_glow(q_g), combine);
}
"""


def glow():
    return glow_fx(
        "glow", "SX Glow", "S_Glow",
        "Photographic glow from a 9-level pyramid (1.5 px to 512 px) blended by width with a long falloff tail. "
        "Separate red, green and blue widths give coloured fringes; Width X / Width Y stretch the glow without "
        "steps. Soft-knee threshold and anti-flicker extraction keep small highlights stable.",
        base_glow_params() + [F("widthRed", "Width Red", 1.0, 0, 3), F("widthGreen", "Width Green", 1.0, 0, 3),
                              F("widthBlue", "Width Blue", 1.0, 0, 3), F("widthX", "Width X", 1.0, 0.05, 10),
                              F("widthY", "Width Y", 1.0, 0.05, 10), E("combine", "Combine", COMBINE, 0)],
        extract(), GLOW, aspect="0.5 * log(max(widthX, 0.01) / max(widthY, 0.01))")


# ---------------------------------------------------------------- Glow Aura
AURA_EX = SL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_w = mix(1.0, smoothstep(threshold - 0.15, threshold + 0.15, q_lumas(q_s.rgb)), lumaWeight);
    return vec4(mix(glowColor.rgb, q_s.rgb, srcColor) * q_c.a * q_w, 0.0);
}
"""
AURA = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = sl_px(uv) / max(noiseScale, 1.0);
    float q_t = aurea.time.x * noiseSpeed * 0.5;
    vec2 q_n = vec2(q_fbm(vec3(q_p + vec2(0.0, q_t * 0.6), q_t), 4, 0.55, 2.0),
                    q_fbm(vec3(q_p + vec2(5.2, 1.3 + q_t * 0.6), q_t + 3.7), 4, 0.55, 2.0));
    vec2 q_o = aurea_px_to_uv(q_n * wisps);
    vec4 q_a = bm_bloom(uv + q_o, max(width, 0.5), falloff);
    vec4 q_b = bm_bloom(uv + q_o * 2.2, max(width, 0.5) * 2.2, falloff);
    float q_str = q_fbm01(vec3(q_p * 2.5 + q_n * 1.6, q_t * 1.7), 5);
    float q_mod = mix(1.0, smoothstep(0.3, 0.85, q_str) * 2.2, noiseAmount);
    vec3 q_g = (q_a.rgb + q_b.rgb * 0.8) * q_mod * brightness;
    vec4 q_s = aurea_unpremultiply(q_base);
    float q_in = q_base.a * mix(1.0, smoothstep(threshold - 0.15, threshold + 0.15, q_lumas(q_s.rgb)), lumaWeight);
    q_g *= 1.0 - q_in * insideAmount;
    return sl_comb(q_base, sl_glow(q_g), combine);
}
"""


def glow_aura():
    return glow_fx(
        "glow-aura", "SX Glow Aura", "S_GlowAura",
        "Wispy aura flowing out of the layer: two pyramid glows sampled through an animated fractal flow field, "
        "broken into strands by a second noise, optionally hidden inside the layer.",
        [F("brightness", "Brightness", 1.3, 0, 10), F("width", "Width", 30, 1, 1000),
         F("threshold", "Threshold", 0.7, 0, 1), F("lumaWeight", "Luma Weight", 1.0, 0, 1),
         F("falloff", "Long Falloff", 0.5, 0, 1), F("srcColor", "Source Color", 0.3, 0, 1),
         C("glowColor", "Color", "#8FD0FF"), F("wisps", "Wisp Distance", 30, 0, 400),
         F("noiseScale", "Noise Scale", 70, 1, 1000), F("noiseSpeed", "Noise Speed", 0.6, 0, 10),
         F("noiseAmount", "Strands", 0.6, 0, 1), F("insideAmount", "Hide Inside", 0.8, 0, 1),
         E("combine", "Combine", COMBINE, 0)],
        AURA_EX, AURA)


# ---------------------------------------------------------------- Glow Darks
DARKS_EX = SL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_down(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_w = clamp((threshold - q_lumas(q_s.rgb)) / max(softness, 0.01), 0.0, 1.0);
    q_w = q_w * q_w * (3.0 - 2.0 * q_w) * q_c.a;
    return vec4(vec3(q_w), 0.0);
}
"""
DARKS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    float q_d = bm_bloom(uv, max(width, 0.5), falloff).r * darkness;
    float q_k = 1.0 - exp(-q_d * 1.5);
    if (output > 0.5) return vec4(mix(vec3(1.0), tint.rgb, q_k), 1.0);
    return vec4(q_base.rgb * mix(vec3(1.0), tint.rgb, q_k), q_base.a);
}
"""


def glow_darks():
    return glow_fx(
        "glow-darks", "SX Glow Darks", "S_GlowDarks",
        "Inverse glow: the dark parts of the image bleed outward over the bright parts like a dark bloom, through "
        "the same 9-level pyramid as SX Glow, multiplied toward a tint colour.",
        [F("darkness", "Darkness", 1.5, 0, 5), F("width", "Width", 60, 1, 1000),
         F("threshold", "Threshold", 0.35, 0, 1), F("softness", "Threshold Softness", 0.25, 0, 1),
         F("falloff", "Long Falloff", 0.4, 0, 1), C("tint", "Tint", "#0A0A1C"),
         F("widthX", "Width X", 1.0, 0.05, 10), F("widthY", "Width Y", 1.0, 0.05, 10),
         E("output", "Output", ["Darken Image", "Dark Glow Only"], 0)],
        DARKS_EX, DARKS, aspect="0.5 * log(max(widthX, 0.01) / max(widthY, 0.01))")


# ---------------------------------------------------------------- Glow Rings
RINGS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_g = bm_bloom(uv, max(width, 0.5), 0.65);
    float q_l = dot(q_g.rgb, SL_Y);
    vec3 q_hue = min(q_g.rgb / max(q_l, 1e-6), vec3(4.0));
    float q_ph = ringFreq * 0.3 * sqrt(max(-log(max(q_l, 1e-7)), 0.0)) - aurea.time.x * ringSpeed + ringPhase / 6.2831853;
    float q_ring = pow(0.5 + 0.5 * cos(6.2831853 * q_ph), max(ringSharpness, 0.1));
    vec3 q_rc = mix(vec3(1.0), q_spectrum(fract(q_ph * 0.2)) * 2.0, rainbow);
    float q_env = pow(max(q_l, 0.0), 0.4) * smoothstep(1e-5, 1e-3, q_l);
    vec3 q_out = (q_hue * q_rc * q_ring * q_env * ringBrightness + q_g.rgb * coreGlow) * glowColor.rgb * brightness;
    return sl_comb(q_base, sl_glow(q_out), combine);
}
"""


def glow_rings():
    return glow_fx(
        "glow-rings", "SX Glow Rings", "S_GlowRings",
        "Glow broken into concentric contour rings: rings follow the iso-lines of the pyramid glow (evenly spaced "
        "in distance), animate outward, and can run through the spectrum.",
        base_glow_params(threshold=0.65, width=60, bright=1.2, color="#FFD08A")
        + [F("ringFreq", "Ring Frequency", 6, 0.5, 40), F("ringSpeed", "Ring Speed", 0.3, -10, 10),
           A("ringPhase", "Ring Phase", 0), F("ringSharpness", "Ring Sharpness", 4, 0.1, 40),
           F("ringBrightness", "Ring Brightness", 1.0, 0, 5), F("rainbow", "Rainbow", 0.5, 0, 1),
           F("coreGlow", "Core Glow", 0.5, 0, 4), E("combine", "Combine", COMBINE, 0)],
        extract(), RINGS)


# ---------------------------------------------------------------- Glow Noise
NOISE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = sl_px(uv) / max(noiseScale, 1.0);
    float q_t = aurea.time.x * noiseSpeed * 0.4;
    vec2 q_w = vec2(q_fbm(vec3(q_p, q_t + 9.0), 3, 0.5, 2.0), q_fbm(vec3(q_p + 4.7, q_t + 2.0), 3, 0.5, 2.0));
    vec4 q_g = bm_bloom(uv + aurea_px_to_uv(q_w * noiseScale * 0.25 * noiseAmount), max(width, 0.5), falloff);
    float q_n = q_fbm01(vec3(q_p + q_w * 0.6 + vec2(q_t * 0.3, -q_t * 0.5), q_t), int(clamp(noiseDetail, 1.0, 8.0)));
    float q_m = mix(1.0, pow(q_n, 1.6) * 2.8, noiseAmount);
    return sl_comb(q_base, sl_glow(q_g.rgb * q_m * glowColor.rgb * brightness), combine);
}
"""


def glow_noise():
    return glow_fx(
        "glow-noise", "SX Glow Noise", "S_GlowNoise",
        "Smoky glow: the pyramid glow is displaced and modulated by a drifting fractal noise with adjustable "
        "detail, so the bloom breaks up like light through haze.",
        base_glow_params(width=50, bright=2.0)
        + [F("noiseScale", "Noise Scale", 60, 1, 1000), F("noiseSpeed", "Noise Speed", 0.5, 0, 10),
           F("noiseAmount", "Noise Amount", 0.8, 0, 1), F("noiseDetail", "Noise Detail", 5, 1, 8),
           E("combine", "Combine", COMBINE, 0)],
        extract(), NOISE)


# ---------------------------------------------------------------- Glint (exact exponential rays)
def ray15(g, p, src, dir_expr, len_expr, decay_expr, active, norm, prev=None, scale=0.5, fn=None, extra=(), prelude=""):
    """One-sided exponential ray, 2 passes: positions k0 + 15 k1 (k = 0..14) of step L/225, exact weights.
    The second pass adds norm * ray to the running sum of the previous ray (prev), so the consumer reads one input."""
    g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    vec3 q_lam = vec3({decay_expr}) / q_l;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        for (int q_s = 0; q_s < 3; ++q_s) {{
            float q_o = (float(q_k) + (float(q_s) + q_j) / 3.0) * q_u;
            vec3 q_w = exp(-q_lam * q_o);
            vec4 q_c = {fn or "texture"}({"" if fn else src + ", "}uv - aurea_px_to_uv(q_d * q_o));
            q_acc += vec4(q_c.rgb * q_w, q_c.a * q_w.g);
        }}
    }}
    return q_acc / 3.0;
}}""", f"{p}a", scale, [src] + list(extra))
    prd = f"texture({prev}, uv)" if prev else "vec4(0.0)"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_prev = {prd};
    if (!({active})) return q_prev;
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    vec3 q_lam = vec3({decay_expr}) / q_l;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        float q_o = float(q_k) * 15.0 * q_u;
        vec3 q_w = exp(-q_lam * q_o);
        vec4 q_c = texture({p}a, uv - aurea_px_to_uv(q_d * q_o));
        q_acc += vec4(q_c.rgb * q_w, q_c.a * q_w.g);
    }}
    return q_prev + q_acc * ({norm});
}}""", f"{p}b", scale, [f"{p}a"] + ([prev] if prev else []))
    return f"{p}b"


def cray15(g, p, src, dir_expr, len_expr, decay_expr, omega_expr, active, norm, prev=None, scale=0.5, fn=None, extra=(), prelude=""):
    """Same chain on luma, carrying e^((-lam + i w) x): output (base, real, imag, base * e^(-mu x)).
    The ratio w / x of the last and first channels equals e^(-mu x) for an isolated glint, so the consumer can
    keep the core white and let the spectrum appear along the ray."""
    g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    float q_lam = ({decay_expr}) / q_l; float q_om = ({omega_expr}) / q_l; float q_mu = 8.0 / q_l;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        for (int q_s = 0; q_s < 3; ++q_s) {{
            float q_o = (float(q_k) + (float(q_s) + q_j) / 3.0) * q_u;
            float q_e = exp(-q_lam * q_o); float q_ph = q_om * q_o;
            float q_y = dot({fn or "texture"}({"" if fn else src + ", "}uv - aurea_px_to_uv(q_d * q_o)).rgb, vec3(0.2126, 0.7152, 0.0722));
            q_acc += q_y * q_e * vec4(1.0, cos(q_ph), sin(q_ph), exp(-q_mu * q_o));
        }}
    }}
    return q_acc / 3.0;
}}""", f"{p}a", scale, [src] + list(extra))
    prd = f"texture({prev}, uv)" if prev else "vec4(0.0)"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_prev = {prd};
    if (!({active})) return q_prev;
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    float q_lam = ({decay_expr}) / q_l; float q_om = ({omega_expr}) / q_l; float q_mu = 8.0 / q_l;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        float q_o = float(q_k) * 15.0 * q_u;
        float q_e = exp(-q_lam * q_o); float q_cs = cos(q_om * q_o); float q_sn = sin(q_om * q_o);
        vec4 q_v = texture({p}a, uv - aurea_px_to_uv(q_d * q_o));
        q_acc += q_e * vec4(q_v.x, q_v.y * q_cs - q_v.z * q_sn, q_v.y * q_sn + q_v.z * q_cs, q_v.w * exp(-q_mu * q_o));
    }}
    return q_prev + q_acc * ({norm});
}}""", f"{p}b", scale, [f"{p}a"] + ([prev] if prev else []))
    return f"{p}b"


NMAX = 14
GLINT_N = "clamp(floor(numRays + 0.5), 2.0, 14.0)"


def glint_rays(g, rainbow, cov):
    """All rays, each adding itself to the previous ray's output; returns the target holding the sum.
    Large bright areas are compressed by their local mean (cov) so they do not turn into solid bars,
    while point highlights keep their full energy."""
    decay = "(1.0 + 8.0 * rayFalloff)"
    pre = f"""
vec4 gx_src(vec2 q_uv) {{
    vec4 q_c = texture(se, q_uv);
    float q_b = dot(texture({cov}, q_uv).rgb, vec3(0.2126, 0.7152, 0.0722));
    return q_c / (1.0 + 8.0 * highlightCompress * q_b);
}}
"""
    prev = None
    for i in range(NMAX):
        active = f"({i}.0 < {GLINT_N})"
        ang = f"(raysRotate + radians(rotateSpeed) * aurea.time.x + {i}.0 * 6.2831853 / {GLINT_N})"
        dirx = f"vec2(sin({ang}), -cos({ang}))"
        ln = f"(glintSize * (1.0 - randomLength * q_hash3(vec3({i}.0, floor(randomSeed), 7.0)).x))"
        norm = f"({decay} / 225.0 / (1.0 - exp(-{decay})) * sqrt(max({ln}, 1.0) / 100.0))"
        if rainbow:
            prev = cray15(g, f"r{i}", "se", dirx, ln, decay, "(6.2831853 * rainbowFreq)", active, norm, prev,
                          fn="gx_src", extra=[cov], prelude=pre)
        else:
            prev = ray15(g, f"r{i}", "se", dirx, ln, decay, active, norm, prev, fn="gx_src", extra=[cov], prelude=pre)
    return prev


def glint_params(rainbow):
    p = [F("brightness", "Brightness", 1.0, 0, 10), F("glintSize", "Glint Size", 220, 2, 3000),
         F("threshold", "Threshold", 0.8, 0, 1.5), F("softness", "Threshold Softness", 0.2, 0, 1),
         I("numRays", "Num Rays", 6 if rainbow else 4, 2, 14), A("raysRotate", "Rays Rotate", 45 if not rainbow else 0),
         F("rotateSpeed", "Rotate Speed (deg/s)", 0, -360, 360), F("rayFalloff", "Ray Falloff", 0.5, 0, 1),
         F("randomLength", "Random Length", 0.0, 0, 1), I("randomSeed", "Random Seed", 0, 0, 999),
         F("rayBrightness", "Ray Brightness", 3.0, 0, 20), F("centerGlow", "Center Glow", 0.5, 0, 5),
         F("centerSize", "Center Size", 0.25, 0, 1), F("highlightCompress", "Large Highlight Compress", 0.6, 0, 1),
         F("twinkle", "Twinkle", 0.0, 0, 1),
         F("twinkleSpeed", "Twinkle Speed", 2.0, 0, 20)]
    if rainbow:
        p += [F("rainbowFreq", "Rainbow Frequency", 1.0, 0, 8), F("rainbowPhase", "Rainbow Phase", 0.0, 0, 1),
              F("rainbowSpeed", "Rainbow Speed", 0.0, -5, 5), F("saturation", "Saturation", 1.0, 0, 2),
              C("glowColor", "Color", "#FFFFFF")]
    else:
        p += [F("srcColor", "Source Color", 1.0, 0, 1), C("glowColor", "Color", "#FFFFFF")]
    return p + [E("combine", "Combine", COMBINE, 0)]


def glint(rainbow=False):
    g = Graph()
    g.add(extract("q_c.rgb" if rainbow else "mix(vec3(aurea_luma(q_c.rgb)), q_c.rgb, srcColor)"), "se", 0.5)
    core = gauss_hv(g, "co", "se", "max(glintSize * centerSize * 0.15, 1.0)", 0.25, src_scale=0.5)
    rs = glint_rays(g, rainbow, core)
    if rainbow:
        acc = (f"    q_v = q_up({rs}, uv); float q_wc = clamp(q_v.w / max(q_v.x, 1e-6), 0.0, 1.0);\n"
               "    q_r = q_v.x * q_one + (1.0 - q_wc) * (q_v.y * q_cd - q_v.z * q_sd);")
        body = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec3 q_dd = 6.2831853 * (vec3(0.0, 0.6667, 0.3333) + rainbowPhase + rainbowSpeed * aurea.time.x);
    vec3 q_cd = cos(q_dd); vec3 q_sd = sin(q_dd); vec3 q_one = vec3(1.0);
    vec3 q_r = vec3(0.0); vec4 q_v;
{acc}
    float q_y = dot(q_r, vec3(0.3333));
    q_r = max(mix(vec3(q_y), q_r, saturation), 0.0);
    float q_tw = 1.0 + twinkle * 0.6 * q_noise(vec3(aurea.time.x * twinkleSpeed, 3.0, 1.0));
    vec3 q_g = (q_r * rayBrightness + q_up({core}, uv).rgb * centerGlow) * glowColor.rgb * brightness * q_tw;
    return sl_comb(q_base, sl_glow(q_g), combine);
}}"""
        desc = ("Star glints whose rays run through the spectrum along their length: a complex exponential is "
                "carried through the exact two-pass ray kernel, so the colour bands stay smooth at any length. "
                "2 to 14 rays, rotation, falloff, random length, center glow and twinkle.")
        slug, name, orig = "glint-rainbow", "SX Glint Rainbow", "S_GlintRainbow"
    else:
        acc = f"q_up({rs}, uv)"
        body = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_r = {acc};
    float q_tw = 1.0 + twinkle * 0.6 * q_noise(vec3(aurea.time.x * twinkleSpeed, 3.0, 1.0));
    vec3 q_g = (q_r.rgb * rayBrightness + q_up({core}, uv).rgb * centerGlow) * glowColor.rgb * brightness * q_tw;
    return sl_comb(q_base, sl_glow(q_g), combine);
}}"""
        desc = ("Star glints on highlights: 2 to 14 rays per highlight with an exact exponential falloff kernel "
                "(225 positions with sub-steps, no ghost copies at any length), random per-ray length, rotation "
                "and spin, soft center glow and twinkle.")
        slug, name, orig = "glint", "SX Glint", "S_Glint"
    return dict(slug=slug, name=name, orig=orig, cat="Lighting", margin=400, desc=desc,
                params=glint_params(rainbow), passes=g.final(SL + body, [rs, core]))


# ---------------------------------------------------------------- Rays / Edge Rays
RAYS_EX = SL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_w = q_knee(q_lumas(q_s.rgb), threshold, max(softness, 0.002) * 0.5);
    vec3 q_col = mix(vec3(aurea_luma(q_c.rgb)), q_c.rgb, srcColor) * q_w;
    q_col /= 1.0 + aurea_luma(q_col);
    SHIMMER
    return vec4(q_col, 0.0);
}
"""
SHIMMER = r"""
    vec2 q_rel = sl_px(uv) - aurea_layer_uv(center) * aurea.layer.xy;
    float q_an = atan(q_rel.x, -q_rel.y);
    float q_ts = aurea.time.x * shimmerSpeed;
    float q_f = max(shimmerFreq, 1.0);
    float q_n = q_noise01(vec3(cos(q_an) * q_f * 0.25, sin(q_an) * q_f * 0.25, q_ts)) * 0.6
              + q_noise01(vec3(cos(q_an) * q_f, sin(q_an) * q_f, 5.0 + q_ts * 1.7)) * 0.4;
    q_col *= mix(1.0, pow(q_n, 2.0) * 3.2, shimmer);
"""
EDGE_EX = SL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_e = aurea_px_to_uv(vec2(max(edgeWidth, 0.5)));
    vec4 q_l = texture(aurea_source, uv - vec2(q_e.x, 0.0)); vec4 q_r = texture(aurea_source, uv + vec2(q_e.x, 0.0));
    vec4 q_u = texture(aurea_source, uv - vec2(0.0, q_e.y)); vec4 q_d = texture(aurea_source, uv + vec2(0.0, q_e.y));
    float q_gl = length(vec2(q_lumas(aurea_unpremultiply(q_r).rgb) * q_r.a - q_lumas(aurea_unpremultiply(q_l).rgb) * q_l.a,
                             q_lumas(aurea_unpremultiply(q_d).rgb) * q_d.a - q_lumas(aurea_unpremultiply(q_u).rgb) * q_u.a));
    float q_ga = length(vec2(q_r.a - q_l.a, q_d.a - q_u.a));
    float q_ed = max(q_gl * lumaEdges, q_ga * alphaEdges) * 0.5;
    float q_w = smoothstep(threshold, threshold + max(softness, 0.01), q_ed);
    vec4 q_c = aurea_unpremultiply(q_down(aurea_source, uv));
    vec3 q_col = mix(vec3(1.0), q_c.rgb, srcColor) * q_w;
    SHIMMER
    return vec4(q_col, 0.0);
}
"""
RAYS_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec3 q_g = q_up(OUT, uv).rgb * rayColor.rgb * brightness * 2.0;
    return sl_comb(q_base, sl_glow(q_g), combine);
}
"""


def rays_fx(slug, name, orig, desc, ex, params):
    g = Graph()
    g.add(ex.replace("SHIMMER", SHIMMER), "rx", 0.5)
    out = radial_chain(g, "rz", "rx", "center", "rayLength", "zoom", 0.5, "falloff")
    return dict(slug=slug, name=name, orig=orig, cat="Lighting", margin=300, desc=desc, params=params,
                passes=g.final(SL + RAYS_FINAL.replace("OUT", out), [out]))


def rays():
    def common(color):
        return [F("shimmer", "Shimmer", 0.5, 0, 1), F("shimmerFreq", "Shimmer Frequency", 80, 1, 300),
                F("shimmerSpeed", "Shimmer Speed", 0.5, 0, 10), F("falloff", "Ray Falloff", 1.2, 0, 8),
                C("rayColor", "Color", color), E("combine", "Combine", COMBINE, 0)]
    r = rays_fx("rays", "SX Rays", "S_Rays",
                "Volumetric light rays cast from the bright parts of the image away from a center: 4096-sample "
                "geometric zoom kernel (smooth at any length), soft-knee threshold, angular shimmer.",
                RAYS_EX,
                [PT("center", "Center", (0.5, 0.35)), F("rayLength", "Ray Length", 0.45, 0, 0.99),
                 F("brightness", "Brightness", 1.5, 0, 10), F("threshold", "Threshold", 0.65, 0, 1.5),
                 F("softness", "Threshold Softness", 0.3, 0, 1), F("srcColor", "Source Color", 1.0, 0, 1)] + common("#FFFFFF"))
    e = rays_fx("edge-rays", "SX Edge Rays", "S_EdgeRays",
                "Rays streaming from the luma and alpha edges of the layer away from a center, with the same "
                "4096-sample zoom kernel; separate luma and alpha edge gains and edge width.",
                EDGE_EX,
                [PT("center", "Center", (0.5, 0.5)), F("rayLength", "Ray Length", 0.4, 0, 0.99),
                 F("brightness", "Brightness", 1.2, 0, 10), F("threshold", "Edge Threshold", 0.25, 0, 1),
                 F("softness", "Edge Softness", 0.25, 0, 1), F("edgeWidth", "Edge Width", 1.5, 0.5, 20),
                 F("lumaEdges", "Luma Edges", 0.6, 0, 4), F("alphaEdges", "Alpha Edges", 1.0, 0, 4),
                 F("srcColor", "Source Color", 0.7, 0, 1)] + common("#FFE8C0"))
    return [r, e]


# ---------------------------------------------------------------- Lens Flare
FLARE = SL + r"""
vec3 sf_pal(float q_h) { return 0.55 + 0.45 * cos(6.2831853 * (vec3(0.0, 0.33, 0.67) + q_h)); }
float sf_ngon(vec2 q_p, float q_r, float q_n, float q_rot) {
    float q_a = atan(q_p.x, -q_p.y) - q_rot;
    float q_s = 6.2831853 / q_n;
    return cos(floor(0.5 + q_a / q_s) * q_s - q_a) * length(q_p) - q_r * cos(3.14159265 / q_n);
}
float sf_ring(float q_d, float q_r, float q_w) { float q_x = (q_d - q_r) / max(q_w, 1e-4); return exp(-q_x * q_x); }
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = sl_px(uv);
    vec2 q_lc = aurea_layer_uv(lightPosition) * aurea.layer.xy;
    vec2 q_cc = aurea.layer.xy * 0.5;
    float q_u = aurea.layer.y * 0.01 * max(flareScale, 1.0) / 100.0;
    float q_aa = sl_fp();
    int q_ty = int(flareType + 0.5);
    vec3 q_hue = q_ty == 1 ? vec3(0.55, 0.75, 1.0) : (q_ty == 2 ? vec3(1.0, 0.95, 0.88) : (q_ty == 3 ? vec3(1.0, 0.8, 0.62) : vec3(1.0, 0.8, 0.58)));
    vec2 q_d = q_px - q_lc; float q_dl = length(q_d);
    float q_ang = atan(q_d.x, -q_d.y);
    vec3 q_col = vec3(0.0);
    // core and glow
    float q_core = exp(-q_dl * q_dl / (q_u * q_u * 0.8));
    float q_glow = 0.55 / (1.0 + q_dl * q_dl / (q_u * q_u * 16.0)) + 0.3 * exp(-q_dl / (q_u * 20.0));
    q_col += vec3(1.0) * q_core * 3.0 + q_hue * q_glow * glowIntensity / 100.0;
    // star spikes (none for the anamorphic type)
    float q_ns = q_ty == 1 ? 0.0 : (q_ty == 2 ? 4.0 : (q_ty == 3 ? 3.0 : 2.0));
    float q_sp = 0.0;
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (float(q_k) >= q_ns * 2.0) break;
        float q_a0 = rotation + float(q_k) * 3.14159265 / q_ns;
        float q_da = abs(mod(q_ang - q_a0 + 3.14159265, 6.2831853) - 3.14159265);
        float q_wd = (q_u * 0.3 + q_aa) / max(q_dl, 1.0);
        q_sp += exp(-q_da * q_da / (q_wd * q_wd)) * (mod(float(q_k), 2.0) < 0.5 ? 1.0 : 0.6);
    }
    float q_fine = pow(q_noise01(vec3(cos(q_ang) * 26.0, sin(q_ang) * 26.0, 4.2 + randomSeed)), 7.0) * 1.5;
    float q_rl = q_u * (q_ty == 2 ? 40.0 : 22.0) * rayLength;
    q_col += q_hue * (q_sp * (q_ty == 2 ? 1.6 : 0.8) + q_fine * (q_ty == 1 ? 0.25 : 0.6))
           * exp(-q_dl / max(q_rl, 1.0)) * smoothstep(0.0, q_u, q_dl) * streakIntensity / 100.0;
    // horizontal streak (dominant for the anamorphic type)
    vec2 q_sr = vec2(q_d.x * cos(rotation) + q_d.y * sin(rotation), -q_d.x * sin(rotation) + q_d.y * cos(rotation));
    float q_sw = q_u * (q_ty == 1 ? 0.22 : 0.4) + q_aa * 0.5;
    float q_sl = q_u * (q_ty == 1 ? 140.0 : 40.0);
    float q_st = exp(-abs(q_sr.y) / q_sw) * (exp(-abs(q_sr.x) / q_sl) + 0.35 * exp(-abs(q_sr.x) / (q_sl * 0.12)));
    vec3 q_scol = q_ty == 1 ? vec3(0.3, 0.55, 1.0) : q_hue;
    q_col += q_scol * q_st * (q_ty == 1 ? 2.0 : 0.45) * streakIntensity / 100.0;
    // dispersive halo
    float q_hr = q_u * (q_ty == 3 ? 16.0 : 24.0);
    vec3 q_halo = vec3(sf_ring(q_dl, q_hr * 1.04, q_u * 1.4), sf_ring(q_dl, q_hr, q_u * 1.4), sf_ring(q_dl, q_hr * 0.96, q_u * 1.4));
    q_col += q_halo * 0.18 * haloIntensity / 100.0;
    // aperture ghosts along the optical axis (light -> frame centre -> beyond)
    vec2 q_ax = q_cc - q_lc;
    int q_ng = q_ty == 3 ? 14 : 10;
    float q_nb = q_ty == 3 ? 6.0 : max(floor(irisBlades + 0.5), 3.0);
    vec2 q_an = q_ty == 1 ? vec2(1.7, 1.0) : vec2(1.0);
    for (int q_i = 0; q_i < 14; ++q_i) {
        if (q_i >= q_ng) break;
        vec3 q_h = q_hash3(vec3(float(q_i), float(q_ty) * 5.0 + randomSeed, 11.0));
        float q_tk = mix(-0.6, 2.2, q_h.x);
        float q_rk = q_u * mix(0.8, 8.0, q_h.y * q_h.y) * ghostSize;
        vec2 q_gd = (q_px - (q_lc + q_ax * q_tk)) / q_an;
        float q_kind = floor(q_h.z * 3.0);
        vec3 q_gc = mix(sf_pal(q_h.z * 1.7 + float(q_ty) * 0.13), q_hue, 0.3);
        vec3 q_g = vec3(0.0);
        float q_ew = max(q_u * 0.12, q_aa);
        for (int q_c = 0; q_c < 3; ++q_c) {
            float q_sc = 1.0 + (float(q_c) - 1.0) * 0.045 * dispersion;
            float q_sd = q_ty == 1 ? length(q_gd) - q_rk * q_sc : sf_ngon(q_gd, q_rk * q_sc, q_nb, rotation + q_h.x * 0.5);
            float q_fill = 1.0 - smoothstep(-q_ew, q_ew, q_sd);
            float q_edge = exp(-q_sd * q_sd / (q_ew * q_ew * 2.0));
            float q_v = q_kind < 0.5 ? q_fill * (0.3 + 0.7 * smoothstep(-q_rk, 0.0, q_sd)) + q_edge * 0.3
                      : (q_kind < 1.5 ? q_edge * 0.8 + q_fill * 0.08 : (1.0 - smoothstep(-q_rk, q_ew, q_sd)) * 0.7);
            q_g[q_c] = q_v;
        }
        q_col += q_gc * q_g * (0.08 + 0.12 * q_h.y) * ghostIntensity / 100.0;
    }
    // large rainbow hoop on the far side
    vec2 q_rp = q_lc + q_ax * 1.6;
    float q_rr = length((q_px - q_rp) / q_an);
    float q_R = q_u * 30.0;
    vec3 q_rb = q_spectrum(clamp((q_rr - q_R) / (q_u * 4.0) * 0.5 + 0.5, 0.0, 1.0)) * 2.0;
    q_col += q_rb * sf_ring(q_rr, q_R, q_u * 2.0) * 0.07 * ghostIntensity / 100.0;
    // lens dirt lit by the flare
    vec4 q_dirt = q_ftex(dirtTex, aurea_layer_uv(uv));
    float q_dm = dot(q_dirt, vec4(0.55, 0.9, 0.4, 0.35));
    q_col += q_hue * q_dm * (exp(-q_dl / (q_u * 40.0)) + q_glow * 0.4) * dirtAmount;
    q_col *= tint.rgb * brightness / 100.0;
    return sl_comb(q_base, sl_glow(q_col), combine);
}
"""


def lens_flare():
    return dict(
        slug="lens-flare", name="SX Lens Flare", orig="S_LensFlare", cat="Lighting",
        desc="Analytic lens flare with four lens types (Classic, Anamorphic, Star, Hex Ghosts): core and glow, "
             "diffraction spikes with fine streaks, horizontal streak, dispersive halo, 10 to 14 aperture ghosts "
             "with chromatic fringes along the optical axis, a rainbow hoop and a 2K lens-dirt texture lit by the "
             "flare. Crisp at any resolution.",
        notes="The flare designer and preset library of the original are not reproduced; procedural elements only.",
        params=[PT("lightPosition", "Position", (0.28, 0.28)), F("brightness", "Brightness", 100, 0, 400),
                F("flareScale", "Scale", 100, 10, 500),
                E("flareType", "Flare Type", ["Classic", "Anamorphic", "Star", "Hex Ghosts"], 0),
                C("tint", "Color", "#FFFFFF"), F("glowIntensity", "Glow", 100, 0, 400),
                F("ghostIntensity", "Ghosts", 100, 0, 400), F("ghostSize", "Ghost Size", 1.0, 0.2, 4),
                F("dispersion", "Ghost Dispersion", 1.0, 0, 4), I("irisBlades", "Iris Blades", 7, 3, 9),
                F("streakIntensity", "Streaks", 100, 0, 400), F("rayLength", "Ray Length", 1.0, 0.1, 5),
                F("haloIntensity", "Halo", 100, 0, 400), F("dirtAmount", "Lens Dirt", 0.3, 0, 3),
                A("rotation", "Rotate", 0), I("randomSeed", "Random Seed", 0, 0, 999),
                E("combine", "Combine", COMBINE, 0)],
        textures=T_DIRT, passes=Graph().final(FLARE))


# ---------------------------------------------------------------- Zap
ZAP = SL + r"""
float zp_fbm(float q_x, float q_t, float q_s) {
    float q_r = 0.0; float q_a = 0.5; float q_f = 1.0;
    for (int q_k = 0; q_k < 7; ++q_k) {
        q_r += q_a * sl_vn(vec2(q_x * q_f, q_t * (1.0 + 0.7 * float(q_k))), q_s + float(q_k) * 13.0);
        q_a *= 0.55; q_f *= 2.05;
    }
    return q_r;
}
vec2 zp_pt(vec2 q_a, vec2 q_b, float q_t, float q_tm, float q_s, float q_w, float q_pin) {
    vec2 q_ab = q_b - q_a; float q_len = length(q_ab); vec2 q_n = vec2(-q_ab.y, q_ab.x) / max(q_len, 1e-3);
    float q_env = q_pin > 0.5 ? sin(3.14159265 * q_t) : sin(1.5707963 * q_t);
    return q_a + q_ab * q_t + q_n * zp_fbm(q_t * 5.0, q_tm, q_s) * q_w * q_len * q_env;
}
float zp_bolt(vec2 q_p, vec2 q_a, vec2 q_b, float q_tm, float q_s, float q_w, float q_pin, int q_n, out float q_al) {
    float q_best = 1e9; q_al = 0.0; vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 96; ++q_i) {
        if (q_i > q_n) break;
        float q_t = float(q_i) / float(q_n);
        vec2 q_cur = zp_pt(q_a, q_b, q_t, q_tm, q_s, q_w, q_pin);
        float q_h; float q_d = sl_seg(q_p, q_prev, q_cur, q_h);
        if (q_d < q_best) { q_best = q_d; q_al = (float(q_i - 1) + q_h) / float(q_n); }
        q_prev = q_cur;
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = sl_px(uv);
    vec2 q_a = aurea_layer_uv(startPoint) * aurea.layer.xy;
    vec2 q_b = aurea_layer_uv(endPoint) * aurea.layer.xy;
    float q_len = length(q_b - q_a);
    float q_wig = wiggle / 100.0 * 0.35;
    float q_tm = aurea.time.x * speed * 2.0;
    float q_s = floor(randomSeed);
    int q_nb = int(floor(branching / 100.0 * 8.0 + 0.5));
    float q_fp = sl_fp();
    float q_gw = max(glowWidth, 0.5);
    float q_reach = q_len * (q_wig * 0.8 + (q_nb > 0 ? 0.55 : 0.0)) + q_gw * 10.0 + coreWidth * 4.0;
    float q_hb; float q_dl = sl_seg(q_px, q_a, q_b, q_hb);
    vec3 q_col = vec3(0.0);
    if (q_dl < q_reach) {
        float q_al;
        float q_d = zp_bolt(q_px, q_a, q_b, q_tm, q_s, q_wig, 1.0, 96, q_al);
        float q_cw = max(coreWidth, 0.0) * 0.5;
        float q_core = sl_cov(q_d, q_cw, q_fp);
        float q_g = q_gw * q_gw / (q_d * q_d + q_gw * q_gw) * 0.55 + exp(-q_d / (q_gw * 3.0)) * 0.45;
        q_col += coreColor.rgb * q_core * 2.0 + glowColor.rgb * q_g;
        vec2 q_ab = q_b - q_a;
        for (int q_k = 0; q_k < 8; ++q_k) {
            if (q_k >= q_nb) break;
            vec3 q_h = q_hash3(vec3(q_s * 7.0 + 3.0, float(q_k), 9.0));
            float q_t0 = mix(0.12, 0.8, q_h.x);
            vec2 q_o = zp_pt(q_a, q_b, q_t0, q_tm, q_s, q_wig, 1.0);
            float q_ang = (q_h.y - 0.5) * 1.4 + (q_h.y > 0.5 ? 0.3 : -0.3);
            vec2 q_dir = vec2(cos(q_ang) * q_ab.x - sin(q_ang) * q_ab.y, sin(q_ang) * q_ab.x + cos(q_ang) * q_ab.y) * mix(0.18, 0.45, q_h.z);
            vec2 q_e = q_o + q_dir;
            float q_hh; float q_bb = sl_seg(q_px, q_o, q_e, q_hh);
            if (q_bb > length(q_dir) * (q_wig * 1.3 + 0.1) + q_gw * 8.0) continue;
            float q_ba;
            float q_db = zp_bolt(q_px, q_o, q_e, q_tm * 1.3, q_s + float(q_k) * 3.0 + 50.0, q_wig * 1.3, 0.0, 48, q_ba);
            float q_fade = 1.0 - q_ba;
            float q_cb = sl_cov(q_db, q_cw * 0.6 * q_fade, q_fp);
            float q_g2 = q_gw * q_gw * 0.4;
            float q_gb = q_g2 / (q_db * q_db + q_g2) * 0.55 + exp(-q_db / (q_gw * 2.0)) * 0.45;
            q_col += (coreColor.rgb * q_cb * 1.5 + glowColor.rgb * q_gb * 0.6) * q_fade;
        }
        q_col *= smoothstep(q_reach, q_reach * 0.6, q_dl);
    }
    float q_fl = 0.8 + 0.2 * sl_vn(vec2(aurea.time.x * speed * 12.0, 1.0), q_s + 5.0);
    q_col *= intensity / 100.0 * q_fl;
    if (lightningOnly > 0.5) return sl_glow(q_col);
    return q_apply(q_base, sl_glow(q_col), 0);
}
"""


def zap():
    return dict(
        slug="zap", name="SX Zap", orig="S_Zap", cat="Lighting",
        desc="Animated electric bolt between two points: 96-segment fractal path that evolves continuously in "
             "time, up to 8 tapered branches, box-filtered anti-aliased core, physically falling-off glow, flicker.",
        params=[PT("startPoint", "Start", (0.15, 0.2)), PT("endPoint", "End", (0.85, 0.8)),
                F("wiggle", "Wiggle", 45, 0, 100), F("branching", "Branches", 50, 0, 100),
                F("coreWidth", "Core Width", 2.0, 0, 30), F("glowWidth", "Glow Width", 12, 0.5, 200),
                C("coreColor", "Core Color", "#FFFFFF"), C("glowColor", "Glow Color", "#8A5CFF"),
                F("intensity", "Brightness", 100, 0, 400), F("speed", "Speed", 1, 0, 10),
                I("randomSeed", "Seed", 0, 0, 999), B("lightningOnly", "Zap Only", False)],
        passes=Graph().final(ZAP))


# ---------------------------------------------------------------- Aurora
AURORA = SL + SL_BN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_lp = aurea_layer_uv(uv);
    float q_asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 q_p = vec2((q_lp.x - 0.5) * q_asp, 1.0 - q_lp.y);
    float q_sc = max(scale, 0.05);
    float q_t = aurea.time.x * speed * 0.06;
    float q_sd = floor(randomSeed) * 7.0;
    float q_j = textureLod(bnTex, gl_FragCoord.xy / 128.0, 0.0).r;
    vec3 q_acc = vec3(0.0);
    for (int q_c = 0; q_c < 3; ++q_c) {
        float q_cf = float(q_c);
        float q_amp = mix(1.0, 0.5, q_cf * 0.5);
        float q_x0 = q_p.x / q_sc * (1.0 - 0.15 * q_cf) + q_cf * 4.1;
        // ribbon folds: the curtain coordinate is warped so the rays fan and bunch like a folded sheet
        float q_xw = q_x0 + waviness * 0.35 * sl_vfbm(vec2(q_x0 * 0.45, q_t * 0.7 + q_cf * 3.0), q_sd + 50.0 + q_cf, 3);
        float q_s1 = sl_vn(vec2(q_xw * streakFreq, q_t * 4.0), q_sd + 31.0 + q_cf) * 0.5 + 0.5;
        float q_s2 = sl_vn(vec2(q_xw * streakFreq * 3.1, q_t * 6.0), q_sd + 71.0 + q_cf) * 0.5 + 0.5;
        float q_sv = q_s1 * 0.65 + q_s2 * 0.35;
        float q_str = mix(1.0, 0.1 + 2.2 * q_sv * q_sv, streakAmount);
        float q_cl = max(curtainLength, 0.005) * mix(1.0, 0.45 + 1.1 * q_s1, streakAmount);
        float q_hc = height + q_cf * 0.09;
        float q_env = mix(1.0, smoothstep(-0.45, 0.6, sl_vfbm(vec2(q_xw * 0.3, q_t * 0.5 + q_cf * 5.0), q_sd + 90.0 + q_cf, 2)) * 1.7, 0.75);
        vec3 q_cur = vec3(0.0);
        for (int q_i = 0; q_i < 16; ++q_i) {
            float q_f = (float(q_i) + q_j) / 16.0;
            float q_wv = sl_vfbm(vec2(q_xw * 0.8 + q_f * 0.08 * depth, q_t + q_cf * 1.7), q_sd + q_cf, 4);
            float q_yc = q_hc + waviness * 0.15 * q_wv + q_f * 0.04 * depth;
            float q_dy = q_p.y - q_yc;
            float q_v = q_dy >= 0.0 ? exp(-q_dy / q_cl) : exp(-q_dy * q_dy * 2500.0 / max(edgeSoftness, 0.05));
            float q_k = clamp(q_dy / (q_cl * 2.0), 0.0, 1.0);
            vec3 q_col = mix(colorBottom.rgb, colorTop.rgb, q_k * q_k * (3.0 - 2.0 * q_k));
            q_cur += q_col * q_v * (1.0 - q_f * 0.5);
        }
        q_acc += q_cur * q_str * q_amp * q_env;
    }
    q_acc *= brightness / 16.0 * 0.8;
    q_acc = sl_dither(q_acc);
    return sl_comb(q_base, sl_glow(q_acc), combine);
}
"""


def aurora():
    return dict(
        slug="aurora", name="SX Aurora", orig="S_Aurora", cat="Lighting",
        desc="Rendered aurora: three wavy curtains, each sampled through its depth (48 slices with blue-noise "
             "offsets, no banding), sharp glowing lower edge, upward fade, vertical ray striations and a two-colour "
             "height gradient.",
        params=[F("brightness", "Brightness", 1.6, 0, 10), F("height", "Height", 0.45, -0.5, 1.5),
                F("curtainLength", "Curtain Length", 0.2, 0.01, 2), F("edgeSoftness", "Edge Softness", 0.5, 0.05, 4),
                F("waviness", "Waviness", 0.7, 0, 2), F("depth", "Fold Depth", 1.0, 0, 4),
                F("streakFreq", "Streak Frequency", 24, 0.5, 200), F("streakAmount", "Streaks", 0.85, 0, 1),
                F("scale", "Scale", 1, 0.05, 10), F("speed", "Speed", 1, 0, 10),
                C("colorBottom", "Bottom Color", "#2CFF8E"), C("colorTop", "Top Color", "#8A3CFF"),
                I("randomSeed", "Seed", 0, 0, 999),
                E("combine", "Combine", ["Add", "Screen", "Lighten", "Aurora Only"], 1)],
        textures=T_BN, passes=Graph().final(AURORA))


# ---------------------------------------------------------------- Light Leak
LEAK = SL + SL_BN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = sl_px(uv);
    vec2 q_o = aurea_layer_uv(leakPosition) * aurea.layer.xy;
    vec2 q_dir = vec2(cos(leakAngle), sin(leakAngle));
    vec2 q_nrm = vec2(-q_dir.y, q_dir.x);
    float q_sc = aurea.layer.y * 0.3 * max(leakScale, 1.0) / 100.0;
    float q_t = aurea.time.x * speed * 0.1 + floor(randomSeed) * 3.17;
    vec3 q_acc = vec3(0.0); float q_tot = 0.0;
    for (int q_k = 0; q_k < 6; ++q_k) {
        vec3 q_r = q_hash3(vec3(float(q_k), floor(randomSeed), 21.0));
        float q_al = (q_r.x * 1.6 - 0.3) * leakSpread / 50.0 + 0.35 * sin(q_t * (0.5 + q_r.y) + q_r.z * 6.2831853);
        float q_pp = (q_r.y - 0.5) * 1.2 + 0.3 * sin(q_t * (0.3 + q_r.x) + q_r.y * 12.566);
        vec2 q_c = q_o + (q_dir * q_al + q_nrm * q_pp) * q_sc;
        vec2 q_dd = q_px - q_c;
        vec2 q_l = vec2(dot(q_dd, q_dir), dot(q_dd, q_nrm)) / (q_sc * mix(0.6, 1.3, q_r.z)) / vec2(1.7, 1.0);
        float q_wp = q_fbm(vec3(q_l * 1.2 + q_r.xy * 13.0, q_t * 0.7 + float(q_k)), 5, 0.55, 2.0);
        float q_d = length(q_l) * (1.0 + 0.5 * q_wp);
        float q_m = exp(-q_d * q_d * 1.6);
        float q_sel = fract(q_r.z * 2.7 + float(q_k) * 0.41);
        vec3 q_cl = q_sel < 0.34 ? color1.rgb : (q_sel < 0.67 ? color2.rgb : color3.rgb);
        q_acc += q_cl * q_m; q_tot += q_m;
    }
    vec3 q_col = q_acc / max(q_tot, 1e-4);
    float q_amt = 1.0 - exp(-q_tot * 1.3);
    float q_hot = smoothstep(1.3, 2.8, q_tot);
    vec3 q_leak = (q_col * q_amt + vec3(1.0, 0.94, 0.85) * q_hot * 0.35) * leakIntensity / 100.0;
    q_leak = sl_dither(q_leak);
    int q_m = int(blendMode + 0.5);
    if (q_m == 3) return sl_glow(q_leak);
    if (q_m == 2) {
        vec3 q_b = q_tosrgb(q_base.rgb / max(q_base.a, 1e-4));
        vec3 q_l2 = clamp(q_tosrgb(q_leak), 0.0, 1.0);
        vec3 q_bl = 0.5 + 0.5 * q_l2;
        vec3 q_ov = mix(2.0 * q_b * q_bl, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_bl), step(0.5, q_b));
        return vec4(q_tolin(q_ov) * q_base.a, q_base.a);
    }
    return q_apply(q_base, sl_glow(q_leak * q_base.a), q_m);
}
"""


def light_leak():
    return dict(
        slug="light-leak", name="SX Light Leak", orig="S_LightLeak", cat="Lighting",
        desc="Organic film light leaks from a chosen position and direction: six drifting, fractal-edged, elongated "
             "light sources in three colours with hot cores, spread, scale, speed and an Overlay mode that never "
             "darkens. Blue-noise dithered.",
        params=[PT("leakPosition", "Position", (0.12, 0.3)), F("leakSpread", "Spread", 60, 1, 400),
                F("leakScale", "Scale", 100, 5, 500), A("leakAngle", "Angle", 20), F("speed", "Speed", 1, 0, 20),
                F("leakIntensity", "Brightness", 100, 0, 400), C("color1", "Color 1", "#FF6A00"),
                C("color2", "Color 2", "#FFC24A"), C("color3", "Color 3", "#FF2D6F"),
                I("randomSeed", "Seed", 0, 0, 999),
                E("blendMode", "Combine", ["Add", "Screen", "Overlay", "Leaks Only"], 1)],
        textures=T_BN, passes=Graph().final(LEAK))


# ---------------------------------------------------------------- Spotlight
SPOT = SL + SL_BN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = sl_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_d = q_px - q_c;
    float q_cs = cos(spotRotate); float q_sn = sin(spotRotate);
    vec2 q_r = vec2(q_cs * q_d.x + q_sn * q_d.y, -q_sn * q_d.x + q_cs * q_d.y);
    vec2 q_ax = max(vec2(spotWidth, spotWidth * spotAspect) * 0.5, vec2(0.5));
    float q_e = length(q_r / q_ax);
    q_e *= 1.0 + edgeNoise * 0.18 * q_fbm(vec3(q_r / max(q_ax.x * 0.25, 1.0), floor(randomSeed)), 4, 0.5, 2.0);
    float q_s = max(edgeSoftness, 0.005);
    float q_m = smoothstep(1.0 + q_s * 0.5, 1.0 - q_s, q_e);
    float q_hot = exp(-q_e * q_e * 5.0) * hotspot;
    float q_light = mix(ambient, brightness, q_m) + q_hot * brightness;
    vec3 q_lc = mix(vec3(1.0), lightColor.rgb, q_m);
    vec3 q_s0 = q_base.rgb / max(q_base.a, 1e-4);
    vec3 q_rgb = q_s0 * q_light * q_lc + lightColor.rgb * beamGlow * 0.12 * exp(-q_e * q_e * 0.7);
    q_rgb = sl_dither(q_rgb);
    return vec4(q_rgb * q_base.a, q_base.a);
}
"""


def spotlight():
    return dict(
        slug="spotlight", name="SX Spotlight", orig="S_Spotlight", cat="Lighting",
        desc="Elliptical spotlight: lights a pool, dims the rest to the ambient level, coloured light, hotspot, "
             "soft scattered beam glow and optional gobo-like edge breakup. Blue-noise dithered.",
        params=[PT("center", "Center", (0.5, 0.5)), F("spotWidth", "Width", 700, 1, 8000),
                F("spotAspect", "Aspect", 0.7, 0.05, 10), A("spotRotate", "Rotate", 0),
                F("edgeSoftness", "Edge Softness", 0.4, 0.005, 1), F("ambient", "Ambient", 0.25, 0, 1),
                F("brightness", "Brightness", 1.3, 0, 5), F("hotspot", "Hotspot", 0.3, 0, 3),
                C("lightColor", "Color", "#FFF2D8"), F("beamGlow", "Beam Glow", 0.3, 0, 4),
                F("edgeNoise", "Edge Breakup", 0.0, 0, 1), I("randomSeed", "Seed", 0, 0, 999)],
        textures=T_BN, passes=Graph().final(SPOT))


EFFECTS = [glow(), glow_aura(), glow_darks(), glow_rings(), glow_noise(), glint(False), glint(True)] + rays() + \
          [lens_flare(), zap(), aurora(), light_leak(), spotlight()]
