"""CX Lights (v2): counterparts of the Continuum Lights filters, rebuilt on the qlib multi-scale engine.

Every radius and length is in layer px and goes through aurea.layer.z / aurea_px_to_uv, so the reduced
preview and the full-size export match. Blurs, glows, streaks and rays use multi-pass kernels whose cost
does not grow with the radius (see qlib.py), so long settings stay smooth instead of stepping or banding.
"""
from lib import F, I, A, PT, C, B, E, LI
from qlib import Graph, bloom_stack, gauss_stack, streak_chain, radial_chain, gauss_hv

APPLY = ["Add", "Screen", "Lighten", "Normal", "Effect Only"]
SOURCE = ["Luminance", "Alpha", "Red", "Green", "Blue", "Max RGB"]

# Brightness of a straight colour for the selected source channel (sRGB-measured, like the sliders feel).
SRC_FN = r"""
float lt_bright(vec4 q_c, int q_m) {
    vec3 q_s = q_tosrgb(min(q_c.rgb, vec3(64.0)));
    if (q_m == 1) return q_c.a;
    if (q_m == 2) return q_s.r;
    if (q_m == 3) return q_s.g;
    if (q_m == 4) return q_s.b;
    if (q_m == 5) return max(q_s.r, max(q_s.g, q_s.b));
    return dot(q_s, vec3(0.2126, 0.7152, 0.0722));
}
vec2 lt_dir(float q_a) { return vec2(sin(q_a), -cos(q_a)); }
float lt_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
"""


def extract_body(src_expr="0", extra=""):
    """Highlight extraction at half resolution (anti-flicker 4x4 downsample + soft-knee threshold)."""
    return SRC_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    int q_m = int(SRCEXPR + 0.5);
    float q_b = lt_bright(q_s, q_m);
    float q_w = q_knee(q_b, threshold, max(softness, 0.002) * 0.5);
    vec3 q_col = q_m == 1 ? vec3(q_c.a) : q_c.rgb;
    q_col *= q_w;
    EXTRA
    float q_l = aurea_luma(q_col);
    q_col = max(mix(vec3(q_l), q_col, saturation), 0.0) * tint.rgb;
    return vec4(q_col, 0.0);
}
""".replace("SRCEXPR", src_expr).replace("EXTRA", extra)


GLOW_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_g = bm_bloom(uv, max(radius, 0.5), falloff) * intensity;
    q_g.a = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}
"""

GLOW_PARAMS = [F("threshold", "Threshold", 0.5, 0, 1.5), F("softness", "Threshold Softness", 0.35, 0, 1),
               F("radius", "Radius", 50, 1, 1000), F("intensity", "Intensity", 1.5, 0, 10),
               F("falloff", "Long Falloff", 0.35, 0, 1), F("saturation", "Saturation", 1.0, 0, 3),
               C("tint", "Tint", "#FFFFFF"), F("aspect", "Aspect", 0.0, -1, 1),
               E("applyMode", "Apply Mode", APPLY, 0)]


def glow():
    g = Graph()
    cons, ins = bloom_stack(g, "bm", extract_body("glowSource"), aspect="aspect * 1.2")
    return dict(
        slug="glow", name="CX Glow", orig="BCC Glow", cat="Lights", margin=256,
        desc="Multi-scale photographic glow: a 9-level pyramid from 1.5 px to 512 px blended by radius with a long "
             "falloff tail, soft-knee threshold, anti-flicker extraction and aspect control. Smooth at any radius.",
        params=[E("glowSource", "Glow Source", SOURCE, 0)] + GLOW_PARAMS,
        passes=g.final(cons + GLOW_FINAL, ins))


# ---------------------------------------------------------------- Glow Alpha Edge
GAE_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea_px_to_uv(vec2(max(edgeWidth, 0.5) * 0.5));
    float q_l = texture(aurea_source, uv - vec2(q_t.x, 0.0)).a; float q_r = texture(aurea_source, uv + vec2(q_t.x, 0.0)).a;
    float q_u = texture(aurea_source, uv - vec2(0.0, q_t.y)).a; float q_d = texture(aurea_source, uv + vec2(0.0, q_t.y)).a;
    float q_g = clamp(length(vec2(q_r - q_l, q_d - q_u)) * 1.2, 0.0, 1.0);
    vec4 q_c = aurea_unpremultiply(q_down(aurea_source, uv));
    vec3 q_col = useLayerColor > 0.5 ? q_c.rgb : glowColor.rgb;
    return vec4(q_col * q_g, 0.0);
}
"""
GAE_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_g = bm_bloom(uv, max(radius, 0.5), falloff) * intensity * clamp(radius * 0.6 / max(edgeWidth, 0.5), 1.0, 300.0);
    int q_m = int(edgeMode + 0.5);
    float q_a = q_base.a;
    if (q_m == 1) q_g *= 1.0 - q_a;
    else if (q_m == 2) q_g *= q_a;
    q_g.a = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}
"""


def glow_alpha_edge():
    g = Graph()
    cons, ins = bloom_stack(g, "bm", GAE_EXTRACT)
    return dict(
        slug="glow-alpha-edge", name="CX Glow Alpha Edge", orig="BCC Glow Alpha Edge", cat="Lights", margin=256,
        desc="Glow generated from the edges of the layer's alpha channel, inside, outside or both, with the same "
             "multi-scale pyramid as CX Glow. Good for neon outlines on text and logos.",
        params=[E("edgeMode", "Edge Mode", ["Both", "Outside", "Inside"], 1), F("edgeWidth", "Edge Width", 3, 0.5, 40),
                C("glowColor", "Glow Color", "#59B8FF"), B("useLayerColor", "Use Layer Color", False),
                F("radius", "Radius", 30, 1, 1000), F("intensity", "Intensity", 2.0, 0, 10),
                F("falloff", "Long Falloff", 0.4, 0, 1), E("applyMode", "Apply Mode", APPLY, 0)],
        passes=g.final(cons + GAE_FINAL, ins))


# ---------------------------------------------------------------- Glint / Glare (star streaks)
def star_rays(g, nmax, nrays, rot, length, short, disp, scale, src="se"):
    outs, norms = [], []
    n = f"max(floor({nrays} + 0.5), 1.0)"
    for i in range(nmax):
        active = f"({i}.0 < {n})"
        d = f"lt_dir({rot} + {i}.0 * 6.2831853 / {n})"
        ln = f"(({length}) * (mod({i}.0, 2.0) > 0.5 ? ({short}) : 1.0))"
        decay = f"(4.6 * vec3(1.0 - 0.45 * ({disp}), 1.0, 1.0 + 0.45 * ({disp})))"
        t, nm = streak_chain(g, f"r{i}", src, d, ln, scale, active, decay, prelude=SRC_FN)
        outs.append(t)
        # energy-normalised kernel (sum of weights = 1), with sqrt(length) compensation so long rays keep presence
        norms.append(f"(({i}.0 < {n}) ? 0.0214 * sqrt(max({ln}, 1.0) / 100.0) : 0.0)")
    return outs, norms


def glint():
    g = Graph()
    g.add(extract_body("0.0"), "se", 0.5)
    outs, norms = star_rays(g, 8, "rayCount", "rotation", "rayLength", "secondaryLength", "dispersion", 0.5)
    core = gauss_hv(g, "co", "se", "max(rayLength * 0.012, 2.0)", 0.25, src_scale=0.5)
    sumexpr = " + ".join(f"texture({o}, uv) * {nm}" for o, nm in zip(outs, norms))
    final = SRC_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_r = {sumexpr};
    vec4 q_g = (q_r * rayIntensity + q_up({core}, uv) * coreGlow) * intensity;
    q_g.a = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}}"""
    return dict(
        slug="glint", name="CX Glint", orig="BCC Glint", cat="Lights", margin=256,
        desc="Star glints on highlights: 2 to 8 exponential rays per highlight (exact multi-pass kernel, no ghost "
             "copies at any length), alternate-ray length, chromatic dispersion along the rays and a soft core glow.",
        params=[F("threshold", "Threshold", 0.8, 0, 1.5), F("softness", "Threshold Softness", 0.2, 0, 1),
                I("rayCount", "Ray Count", 4, 2, 8), A("rotation", "Rotation", 45),
                F("rayLength", "Ray Length", 160, 2, 2000), F("secondaryLength", "Secondary Rays Length", 0.6, 0, 1),
                F("intensity", "Intensity", 1.0, 0, 10), F("rayIntensity", "Ray Intensity", 3.0, 0, 20),
                F("coreGlow", "Core Glow", 0.4, 0, 5), F("dispersion", "Color Dispersion", 0.3, -1, 1),
                F("saturation", "Saturation", 1.0, 0, 3), C("tint", "Tint", "#FFFFFF"),
                E("applyMode", "Apply Mode", APPLY, 0)],
        passes=g.final(final, outs + [core]))


def glare():
    g = Graph()
    g.add(extract_body("0.0"), "se", 0.5)
    outs, norms = star_rays(g, 6, "rayCount", "rotation", "glareLength", "secondaryLength", "dispersion", 0.25)
    b1 = gauss_hv(g, "ba", "se", "bloomRadius * 0.25", 0.25, src_scale=0.5)
    b2 = gauss_hv(g, "bb", b1, "bloomRadius * 0.6", 0.125, src_scale=0.25)
    b3 = gauss_hv(g, "bc", b2, "bloomRadius * 1.4", 0.125)
    sumexpr = " + ".join(f"q_up({o}, uv) * {nm}" for o, nm in zip(outs, norms))
    final = SRC_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_r = {sumexpr};
    vec4 q_b = q_up({b1}, uv) * 0.45 + q_up({b2}, uv) * 0.35 + q_up({b3}, uv) * 0.2;
    vec4 q_g = (q_r * glareIntensity + q_b * bloomIntensity) * intensity;
    q_g.a = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}}"""
    return dict(
        slug="glare", name="CX Glare", orig="BCC Glare", cat="Lights", margin=256,
        desc="Camera glare: long soft star streaks (up to 6, exact exponential kernel) over a wide three-level "
             "bloom, with dispersion and alternate-ray length.",
        params=[F("threshold", "Threshold", 0.9, 0, 1.5), F("softness", "Threshold Softness", 0.2, 0, 1),
                I("rayCount", "Ray Count", 6, 2, 6), A("rotation", "Rotation", 15),
                F("glareLength", "Glare Length", 400, 4, 3000), F("secondaryLength", "Secondary Rays Length", 0.7, 0, 1),
                F("intensity", "Intensity", 1.0, 0, 10), F("glareIntensity", "Glare Intensity", 3.0, 0, 20),
                F("bloomRadius", "Bloom Radius", 60, 1, 600), F("bloomIntensity", "Bloom Intensity", 0.5, 0, 10),
                F("dispersion", "Color Dispersion", 0.4, -1, 1), F("saturation", "Saturation", 1.0, 0, 3),
                C("tint", "Tint", "#FFF4E6"), E("applyMode", "Apply Mode", APPLY, 0)],
        passes=g.final(final, outs + [b1, b2, b3]))


# ---------------------------------------------------------------- Light Leaks (procedural)
LIGHT_LEAKS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_lp = aurea_layer_uv(uv);
    float q_asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 q_p = (q_lp - 0.5) * vec2(q_asp, 1.0);
    float q_t = aurea.time.x * speed * 0.15 + seed * 17.13;
    vec3 q_acc = vec3(0.0);
    float q_tot = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        vec3 q_h = q_hash3(vec3(float(q_k), seed, 5.0));
        float q_ang = direction + q_h.x * 6.2831853 * (1.0 - edgeBias * 0.6) + q_t * (0.6 + q_h.y) * (q_h.z > 0.5 ? 1.0 : -1.0);
        vec2 q_c = vec2(sin(q_ang) * (0.5 * q_asp + 0.15), -cos(q_ang) * 0.65) * mix(0.35, 1.0, edgeBias);
        float q_r = leakScale * mix(0.35, 0.75, q_h.y);
        vec2 q_d = (q_p - q_c) / q_r;
        float q_wp = q_fbm(vec3(q_d * 1.3 + q_h.xy * 9.0, q_t * 1.5 + float(q_k)), 4, 0.55, 2.0);
        float q_l = length(q_d) * (1.0 + 0.45 * q_wp);
        float q_m = exp(-q_l * q_l * mix(2.6, 0.9, coverage));
        float q_sel = fract(q_h.z * 3.0 + float(q_k) * 0.37);
        vec3 q_cl = q_sel < 0.34 ? color1.rgb : (q_sel < 0.67 ? color2.rgb : color3.rgb);
        q_acc += q_cl * q_m;
        q_tot += q_m;
    }
    float q_hot = smoothstep(0.6, 1.6, q_tot);
    vec3 q_leak = (q_acc + vec3(1.0, 0.92, 0.8) * q_hot * 0.6) * intensity;
    q_leak *= 1.0 + flicker * 0.35 * q_noise(vec3(aurea.time.x * 3.1 * max(speed, 0.1), 0.5, seed));
    vec4 q_g = vec4(q_leak, clamp(max(q_leak.r, max(q_leak.g, q_leak.b)), 0.0, 1.0));
    int q_am = int(applyMode + 0.5);
    if (q_am == 4) return q_g;
    return q_apply(q_base, q_g * q_base.a, q_am);
}
"""


def light_leaks():
    return dict(
        slug="light-leaks", name="CX Light Leaks", orig="BCC Light Leaks", cat="Lights",
        desc="Organic film light leaks: four large fractal-edged light sources drifting around the frame edges, three-colour "
             "palette with hot cores, coverage, speed, direction and flicker. Resolution independent.",
        params=[I("seed", "Random Seed", 1, 0, 9999), F("speed", "Speed", 0.6, 0, 10), A("direction", "Drift Direction", 60),
                F("leakScale", "Scale", 1.0, 0.1, 5), F("coverage", "Coverage", 0.5, 0, 1),
                F("edgeBias", "Edge Bias", 0.8, 0, 1), F("intensity", "Intensity", 0.75, 0, 5),
                F("flicker", "Flicker", 0.3, 0, 1), C("color1", "Color 1", "#FF5A1F"), C("color2", "Color 2", "#FFB347"),
                C("color3", "Color 3", "#FF2E63"), E("applyMode", "Apply Mode", APPLY, 1)],
        frag=LIGHT_LEAKS, libs=["q"])


# ---------------------------------------------------------------- Light Wrap
LW_PREP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_fg = texture(aurea_source, uv);
    vec4 q_bg = bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(bgColor.rgb, 1.0);
    float q_inv = 1.0 - q_fg.a;
    return vec4(q_bg.rgb * q_inv, q_inv);
}
"""


def light_wrap():
    g = Graph()
    g.add(LW_PREP, "lwp")
    cons, ins = gauss_stack(g, "lw", "wrapWidth * 0.5", src="lwp")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_fg = texture(aurea_source, uv);
    vec4 q_b = lw_blur(uv);
    vec3 q_light = q_b.rgb / max(q_b.a, 1e-4);
    float q_amt = clamp(q_b.a * 2.0, 0.0, 1.0);
    q_amt = pow(q_amt, max(1.0 - edgeSoftness, 0.05)) * q_fg.a * intensity;
    vec3 q_w = q_light * q_amt;
    int q_m = int(wrapMode + 0.5);
    if (q_m == 0) return vec4(q_fg.rgb + q_w, q_fg.a);
    if (q_m == 1) return vec4(q_fg.rgb + q_w - q_fg.rgb * clamp(q_w, 0.0, 1.0), q_fg.a);
    if (q_m == 2) return vec4(mix(q_fg.rgb, q_light * q_fg.a, clamp(q_amt, 0.0, 1.0)), q_fg.a);
    return vec4(q_w, clamp(q_amt, 0.0, 1.0));
}
"""
    return dict(
        slug="light-wrap", name="CX Light Wrap", orig="BCC Light Wrap", cat="Lights",
        desc="Wraps background light around the edges of the foreground layer: exact-width gaussian of the masked "
             "background (any width without steps), normalised so the wrap keeps the background's colour.",
        params=[LI("bgLayer", "Background Layer"), C("bgColor", "Background Color (no layer)", "#FFD9A0"),
                F("wrapWidth", "Wrap Width", 30, 1, 600), F("intensity", "Intensity", 1.0, 0, 5),
                F("edgeSoftness", "Edge Softness", 0.5, 0, 1),
                E("wrapMode", "Wrap Mode", ["Add", "Screen", "Normal", "Wrap Only"], 1)],
        passes=g.final(final, ["lwp"] + ins))


# ---------------------------------------------------------------- Lens Flare
LENS_FLARE = r"""
float lf_ngon(vec2 q_p, float q_r, float q_n, float q_rot) {
    float q_a = atan(q_p.x, -q_p.y) - q_rot;
    float q_s = 6.2831853 / q_n;
    float q_k = cos(floor(0.5 + q_a / q_s) * q_s - q_a) * length(q_p);
    return q_k - q_r * cos(3.14159265 / q_n);
}
float lf_ring(float q_d, float q_r, float q_w) { float q_x = (q_d - q_r) / max(q_w, 1e-4); return exp(-q_x * q_x); }
vec3 lf_type(int q_t) {
    if (q_t == 1) return vec3(0.55, 0.85, 1.0);
    if (q_t == 2) return vec3(0.45, 0.65, 1.0);
    if (q_t == 3) return vec3(1.0, 0.9, 0.7);
    return vec3(1.0, 0.75, 0.45);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_lc = aurea_layer_uv(flareCenter) * aurea.layer.xy;
    vec2 q_cc = aurea.layer.xy * 0.5;
    float q_u = aurea.layer.y * 0.01 * max(flareScale, 0.05);
    int q_ty = int(flareType + 0.5);
    vec3 q_wc = lf_type(q_ty);
    vec2 q_d = q_px - q_lc; float q_dl = length(q_d);
    vec3 q_col = vec3(0.0);
    float q_core = exp(-q_dl * q_dl / (q_u * q_u * 1.2));
    float q_glow = 1.0 / (1.0 + pow(q_dl / (q_u * 3.0), 2.0)) * 0.55 + exp(-q_dl / (q_u * 14.0)) * 0.25;
    q_col += (vec3(1.0) * q_core * 3.0 + mix(vec3(1.0), q_wc, 0.6) * q_glow) * glowIntensity;
    float q_ang = atan(q_d.x, -q_d.y);
    float q_nb = float(int(blades + 0.5));
    float q_sp = 0.0;
    for (int q_k = 0; q_k < 18; ++q_k) {
        if (float(q_k) >= q_nb * 2.0) break;
        float q_a0 = rotation + float(q_k) * 3.14159265 / q_nb;
        float q_da = abs(mod(q_ang - q_a0 + 3.14159265, 6.2831853) - 3.14159265);
        float q_wd = q_u * 0.35 / max(q_dl, 1.0) + 0.0015;
        q_sp += exp(-q_da * q_da / (q_wd * q_wd)) * (mod(float(q_k), 2.0) < 0.5 ? 1.0 : 0.55);
    }
    float q_fine = pow(q_noise01(vec3(cos(q_ang) * 22.0, sin(q_ang) * 22.0, seed * 3.1)), 8.0) * 1.2;
    float q_rl = q_u * 14.0 * max(rayLength, 0.0);
    float q_rays = (q_sp + q_fine) * exp(-q_dl / max(q_rl, 1.0)) * smoothstep(0.0, q_u * 0.6, q_dl);
    q_col += mix(vec3(1.0), q_wc, 0.4) * q_rays * raysIntensity;
    float q_hr = q_u * 22.0;
    vec3 q_halo = vec3(lf_ring(q_dl, q_hr * 1.03, q_u * 1.6), lf_ring(q_dl, q_hr, q_u * 1.6), lf_ring(q_dl, q_hr * 0.97, q_u * 1.6));
    q_col += q_halo * 0.22 * haloIntensity;
    vec2 q_sr = vec2(q_d.x * cos(rotation) + q_d.y * sin(rotation), -q_d.x * sin(rotation) + q_d.y * cos(rotation));
    float q_sw = q_u * (q_ty == 2 ? 0.25 : 0.45);
    float q_sl = q_u * (q_ty == 2 ? 120.0 : 45.0);
    float q_st = exp(-abs(q_sr.y) / q_sw) * exp(-abs(q_sr.x) / q_sl);
    vec3 q_scol = q_ty == 2 ? vec3(0.35, 0.6, 1.0) : mix(vec3(1.0), q_wc, 0.5);
    q_col += q_scol * q_st * streakIntensity * (q_ty == 2 ? 2.2 : 0.8);
    vec2 q_ax = q_cc - q_lc;
    for (int q_i = 0; q_i < 10; ++q_i) {
        vec3 q_h = q_hash3(vec3(float(q_i), float(q_ty) * 7.0 + seed, 3.0));
        float q_tk = mix(-0.45, 2.3, q_h.x);
        float q_rk = q_u * mix(1.2, 9.0, q_h.y * q_h.y);
        vec2 q_gd = q_px - (q_lc + q_ax * q_tk);
        bool q_ringg = q_h.z > 0.78;
        vec3 q_gc = 0.55 + 0.45 * cos(6.2831853 * (vec3(0.0, 0.33, 0.67) + q_h.z * 1.7 + float(q_ty) * 0.21));
        q_gc = mix(q_gc, q_wc, 0.35);
        vec3 q_g = vec3(0.0);
        for (int q_c = 0; q_c < 3; ++q_c) {
            float q_sc = 1.0 + (float(q_c) - 1.0) * 0.035 * dispersion;
            float q_sd = lf_ngon(q_gd, q_rk * q_sc, q_nb, rotation + q_h.x);
            float q_aa = q_u * 0.12;
            float q_fill = 1.0 - smoothstep(-q_aa, q_aa, q_sd);
            float q_edge = exp(-q_sd * q_sd / (q_u * q_u * 0.06));
            q_g[q_c] = q_ringg ? q_edge * 0.9 : q_fill * (0.35 + 0.65 * smoothstep(-q_rk, 0.0, q_sd)) + q_edge * 0.25;
        }
        q_col += q_gc * q_g * (0.1 + 0.14 * q_h.y) * ghostIntensity;
    }
    vec2 q_rp = q_lc + q_ax * 1.4;
    float q_rr = length(q_px - q_rp);
    vec3 q_rainbow = 0.5 + 0.5 * cos(6.2831853 * (q_rr / (q_u * 35.0) * 2.0 + vec3(0.0, 0.33, 0.67)));
    q_col += q_rainbow * lf_ring(q_rr, q_u * 32.0, q_u * 1.2) * 0.08 * ghostIntensity;
    vec4 q_dirt = q_ftex(getFile(dirtTex), aurea_layer_uv(uv));
    float q_dm = dot(q_dirt, vec4(0.55, 0.9, 0.4, 0.35));
    float q_lit = exp(-q_dl / (q_u * 45.0)) + q_glow * 0.5;
    q_col += mix(vec3(1.0), q_wc, 0.5) * q_dm * q_lit * dirtAmount * 0.8;
    q_col *= tint.rgb * brightness;
    vec4 q_gg = vec4(q_col, clamp(max(q_col.r, max(q_col.g, q_col.b)), 0.0, 1.0));
    return q_apply(q_base, q_gg, int(applyMode + 0.5));
}
"""


def lens_flare():
    return dict(
        slug="lens-flare", name="CX Lens Flare", orig="BCC Lens Flare", cat="Lights",
        desc="Analytic multi-element lens flare: core and glow, blade diffraction spikes with fine streaks, dispersive "
             "halo, anamorphic streak, ten aperture-shaped ghosts with chromatic fringes along the optical axis and a "
             "large rainbow ring, plus a 2K lens-dirt texture lit by the flare. Crisp at any resolution.",
        params=[PT("flareCenter", "Flare Center", (0.7, 0.32)), E("flareType", "Lens Type",
                ["35mm Prime", "50-300mm Zoom", "Anamorphic", "Bright Sun"], 0),
                F("brightness", "Brightness", 1.0, 0, 10), F("flareScale", "Scale", 1.0, 0.1, 5),
                I("blades", "Aperture Blades", 6, 3, 9), A("rotation", "Rotation", 10),
                F("glowIntensity", "Glow", 1.0, 0, 5), F("raysIntensity", "Rays", 0.6, 0, 5),
                F("rayLength", "Ray Length", 1.0, 0, 5), F("haloIntensity", "Halo", 1.0, 0, 5),
                F("streakIntensity", "Streak", 1.0, 0, 5), F("ghostIntensity", "Ghosts", 1.0, 0, 5),
                F("dispersion", "Ghost Dispersion", 1.0, 0, 4), F("dirtAmount", "Lens Dirt", 0.4, 0, 3),
                I("seed", "Random Seed", 0, 0, 999), C("tint", "Tint", "#FFFFFF"),
                E("applyMode", "Apply Mode", APPLY, 0)],
        textures={"dirtTex": {"asset": "lensdirt_2048.png", "colorSpace": "data"}},
        frag=LENS_FLARE, libs=["q"])


# ---------------------------------------------------------------- Lightning
LIGHTNING = SRC_FN + r"""
float lg_n1(float q_x, float q_s) {
    float q_i = floor(q_x); float q_f = q_x - q_i;
    float q_a = q_hash1(vec3(q_i, q_s, 1.0)) * 2.0 - 1.0; float q_b = q_hash1(vec3(q_i + 1.0, q_s, 1.0)) * 2.0 - 1.0;
    return mix(q_a, q_b, q_f * q_f * (3.0 - 2.0 * q_f));
}
float lg_fbm(float q_x, float q_s, int q_oct) {
    float q_r = 0.0; float q_a = 0.5; float q_f = 1.0;
    for (int q_k = 0; q_k < 9; ++q_k) { if (q_k >= q_oct) break; q_r += q_a * lg_n1(q_x * q_f, q_s + float(q_k) * 13.0); q_a *= 0.55; q_f *= 2.1; }
    return q_r;
}
float lg_bolt(vec2 q_p, vec2 q_a, vec2 q_b, float q_s, float q_chaos, int q_oct, out float q_along) {
    vec2 q_ab = q_b - q_a; float q_len = length(q_ab); vec2 q_n = vec2(-q_ab.y, q_ab.x) / max(q_len, 1e-3);
    float q_best = 1e9; q_along = 0.0;
    vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 64; ++q_i) {
        float q_t = float(q_i) / 64.0;
        vec2 q_cur = q_a + q_ab * q_t + q_n * lg_fbm(q_t * 6.0, q_s, q_oct) * q_chaos * q_len * sin(3.14159265 * q_t);
        float q_h; float q_d = lt_seg(q_p, q_prev, q_cur, q_h);
        if (q_d < q_best) { q_best = q_d; q_along = (float(q_i - 1) + q_h) / 64.0; }
        q_prev = q_cur;
    }
    return q_best;
}
vec2 lg_point(vec2 q_a, vec2 q_b, float q_s, float q_chaos, int q_oct, float q_t) {
    vec2 q_ab = q_b - q_a; float q_len = length(q_ab); vec2 q_n = vec2(-q_ab.y, q_ab.x) / max(q_len, 1e-3);
    return q_a + q_ab * q_t + q_n * lg_fbm(q_t * 6.0, q_s, q_oct) * q_chaos * q_len * sin(3.14159265 * q_t);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_a = aurea_layer_uv(startPoint) * aurea.layer.xy;
    vec2 q_b = aurea_layer_uv(endPoint) * aurea.layer.xy;
    float q_tt = aurea.time.x * max(strikeRate, 0.0) + seed * 7.0;
    float q_strike = floor(q_tt); float q_ph = q_tt - q_strike;
    float q_s = q_strike * 1.37 + seed;
    int q_oct = int(clamp(detail, 1.0, 9.0));
    float q_reach = chaos * length(q_b - q_a) * 1.2 + glowRadius * 4.0 + coreWidth * 4.0;
    float q_hb; float q_dl = lt_seg(q_p, q_a, q_b, q_hb);
    vec3 q_col = vec3(0.0);
    float q_aa = 0.75 / max(aurea.layer.z, 0.05);
    if (q_dl < q_reach) {
        float q_al;
        float q_d = lg_bolt(q_p, q_a, q_b, q_s, chaos, q_oct, q_al);
        float q_w = coreWidth * (1.0 - 0.5 * q_al * taper);
        float q_core = 1.0 - smoothstep(q_w * 0.5 - q_aa, q_w * 0.5 + q_aa, q_d);
        float q_g = glowRadius / (q_d + glowRadius); q_g = q_g * q_g * 0.7 + exp(-q_d / max(glowRadius * 2.5, 1.0)) * 0.3;
        q_col += coreColor.rgb * q_core * 1.6 + glowColor.rgb * q_g * glowIntensity;
        for (int q_k = 0; q_k < 6; ++q_k) {
            if (float(q_k) >= branches) break;
            vec3 q_h = q_hash3(vec3(q_s * 7.0, float(q_k), 9.0));
            float q_t0 = mix(0.15, 0.85, q_h.x);
            vec2 q_o = lg_point(q_a, q_b, q_s, chaos, q_oct, q_t0);
            vec2 q_ab = q_b - q_a;
            float q_ang = (q_h.y - 0.5) * 1.6 + (q_h.y > 0.5 ? 0.35 : -0.35);
            vec2 q_dir = vec2(cos(q_ang) * q_ab.x - sin(q_ang) * q_ab.y, sin(q_ang) * q_ab.x + cos(q_ang) * q_ab.y);
            vec2 q_e = q_o + q_dir * mix(0.2, 0.5, q_h.z);
            float q_hh; float q_bb = lt_seg(q_p, q_o, q_e, q_hh);
            if (q_bb > chaos * length(q_e - q_o) * 1.2 + glowRadius * 3.0) continue;
            float q_ba;
            float q_db = lg_bolt(q_p, q_o, q_e, q_s + float(q_k) * 3.3 + 50.0, chaos * 1.2, q_oct, q_ba);
            float q_wb = q_w * 0.55 * (1.0 - q_ba * 0.8);
            float q_cb = 1.0 - smoothstep(q_wb * 0.5 - q_aa, q_wb * 0.5 + q_aa, q_db);
            float q_gb = glowRadius * 0.6 / (q_db + glowRadius * 0.6); q_gb *= q_gb * (1.0 - q_ba);
            q_col += (coreColor.rgb * q_cb * 1.2 + glowColor.rgb * q_gb * 0.6 * glowIntensity) * 0.8;
        }
    }
    float q_flash = mix(1.0, (0.55 + 0.45 * q_hash1(vec3(q_strike, 2.0, seed))) * (1.0 - 0.6 * q_ph), flicker);
    q_col *= intensity * q_flash;
    vec4 q_g = vec4(q_col, clamp(max(q_col.r, max(q_col.g, q_col.b)), 0.0, 1.0));
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}
"""


def lightning():
    return dict(
        slug="lightning", name="CX Lightning", orig="BCC Lightning", cat="Lights",
        desc="Procedural lightning between two points: fractal 64-segment bolt with up to six branches, tapered "
             "anti-aliased core, physically falling-off glow, strike rate re-seeding and flicker.",
        params=[PT("startPoint", "Start Point", (0.25, 0.08)), PT("endPoint", "End Point", (0.62, 0.8)),
                F("coreWidth", "Core Width", 3.0, 0.5, 40), F("glowRadius", "Glow Radius", 18, 1, 300),
                F("glowIntensity", "Glow Intensity", 1.2, 0, 5), F("chaos", "Chaos", 0.18, 0, 0.6),
                F("detail", "Detail", 7, 1, 9), F("branches", "Branches", 3, 0, 6), F("taper", "Taper", 0.6, 0, 1),
                F("strikeRate", "Strikes per Second", 4, 0, 30), F("flicker", "Flicker", 0.6, 0, 1),
                F("intensity", "Intensity", 1.5, 0, 10), C("coreColor", "Core Color", "#FFFFFF"),
                C("glowColor", "Glow Color", "#6A8CFF"), I("seed", "Random Seed", 3, 0, 9999),
                E("applyMode", "Apply Mode", APPLY, 0)],
        frag=LIGHTNING, libs=["q"])


# ---------------------------------------------------------------- Laser Beam
LASER = SRC_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_a = aurea_layer_uv(startPoint) * aurea.layer.xy;
    vec2 q_b0 = aurea_layer_uv(endPoint) * aurea.layer.xy;
    float q_t0 = clamp(beamStart, 0.0, 1.0); float q_t1 = clamp(beamEnd, 0.0, 1.0);
    vec2 q_s = mix(q_a, q_b0, q_t0); vec2 q_e = mix(q_a, q_b0, max(q_t1, q_t0 + 1e-4));
    float q_h; float q_d = lt_seg(q_p, q_s, q_e, q_h);
    float q_L = length(q_e - q_s);
    float q_tp = mix(1.0 - taper, 1.0, q_h);
    float q_shim = 1.0 + shimmer * 0.35 * q_noise(vec3(q_h * q_L / 40.0 - aurea.time.x * 8.0, aurea.time.x * 3.0, 1.0));
    float q_fl = 1.0 + flicker * 0.3 * q_noise(vec3(aurea.time.x * 24.0, 3.0, 7.0));
    float q_w = coreWidth * q_tp;
    float q_aa = 0.75 / max(aurea.layer.z, 0.05);
    float q_core = 1.0 - smoothstep(q_w * 0.5 - q_aa, q_w * 0.5 + q_aa, q_d);
    float q_gw = max(glowWidth * q_tp, 0.5);
    float q_g = exp(-q_d * q_d / (q_gw * q_gw * 0.5)) * 0.65 + q_gw / (q_d + q_gw) * 0.35 * exp(-q_d / (q_gw * 6.0));
    float q_ed = length(q_p - q_e) / (q_gw * 1.5);
    float q_end = exp(-q_ed * q_ed) * endGlow;
    vec3 q_col = (coreColor.rgb * q_core * 1.5 + glowColor.rgb * (q_g * glowIntensity + q_end)) * q_shim * q_fl * intensity;
    vec4 q_gc = vec4(q_col, clamp(max(q_col.r, max(q_col.g, q_col.b)), 0.0, 1.0));
    return q_apply(q_base, q_gc, int(applyMode + 0.5));
}
"""


def laser_beam():
    return dict(
        slug="laser-beam", name="CX Laser Beam", orig="BCC Laser Beam", cat="Lights",
        desc="Analytic laser beam between two points with animatable start/end, anti-aliased core, gaussian plus "
             "long-tail glow, taper, travelling shimmer, flicker and an impact glow.",
        params=[PT("startPoint", "Start Point", (0.1, 0.85)), PT("endPoint", "End Point", (0.85, 0.2)),
                F("beamStart", "Beam Start", 0.0, 0, 1), F("beamEnd", "Beam End", 1.0, 0, 1),
                F("coreWidth", "Core Width", 4, 0.5, 60), F("glowWidth", "Glow Width", 22, 1, 400),
                F("glowIntensity", "Glow Intensity", 1.3, 0, 5), F("taper", "Taper", 0.0, 0, 1),
                F("shimmer", "Shimmer", 0.4, 0, 1), F("flicker", "Flicker", 0.2, 0, 1),
                F("endGlow", "Impact Glow", 0.8, 0, 5), F("intensity", "Intensity", 1.5, 0, 10),
                C("coreColor", "Core Color", "#FFFFFF"), C("glowColor", "Glow Color", "#FF2A2A"),
                E("applyMode", "Apply Mode", APPLY, 0)],
        frag=LASER, libs=["q"])


# ---------------------------------------------------------------- Rays family
RAYS_COMMON = SRC_FN + r"""
float ry_ang(vec2 q_p) { return atan(q_p.x, -q_p.y); }
float ry_circ(float q_a, float q_f, float q_s) { return q_noise01(vec3(cos(q_a) * q_f, sin(q_a) * q_f, q_s)); }
"""


def rays_effect(kind, name, orig, desc, extra_params, mask_glsl, src_glsl=None, outward=False, defaults=None):
    d = dict(threshold=0.6, length=0.75, decay=1.5, intensity=2.0)
    d.update(defaults or {})
    if src_glsl is None:
        src_glsl = "vec3 q_col = q_c.rgb * q_w;"
    ex = RAYS_COMMON + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_b = lt_bright(q_s, 0);
    float q_w = q_knee(q_b, threshold, max(softness, 0.002) * 0.5);
    vec2 q_lp = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_cp = aurea_layer_uv(rayCenter) * aurea.layer.xy;
    vec2 q_rel = q_lp - q_cp;
    float q_r = length(q_rel);
    float q_an = ry_ang(q_rel);
    {src_glsl}
    float q_mask = 1.0;
    {mask_glsl}
    q_col *= q_mask;
    float q_l = aurea_luma(q_col);
    q_col = max(mix(vec3(q_l), q_col, saturation), 0.0) * tint.rgb;
    return vec4(q_col, 0.0);
}}"""
    g = Graph()
    g.add(ex, "rx", 0.5)
    out = radial_chain(g, "rz", "rx", "rayCenter", "rayLength", "zoom", 0.5, "decay", outward=outward)
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_g = q_up({out}, uv) * intensity * 4.0;
    q_g.a = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    return q_apply(q_base, q_g, int(applyMode + 0.5));
}}"""
    params = [PT("rayCenter", "Center", (0.7, 0.35)), F("threshold", "Threshold", d["threshold"], 0, 1.5),
              F("softness", "Threshold Softness", 0.3, 0, 1), F("rayLength", "Ray Length", d["length"], 0, 0.99),
              F("decay", "Falloff", d["decay"], 0, 8), F("intensity", "Intensity", d["intensity"], 0, 20)]
    params += extra_params
    params += [F("saturation", "Saturation", 1.0, 0, 3), C("tint", "Tint", "#FFF1D6"),
               E("applyMode", "Apply Mode", APPLY, 0)]
    return dict(slug=f"rays-{kind}", name=name, orig=orig, cat="Lights", margin=128, desc=desc, params=params,
                passes=g.final(final, [out]))


def rays():
    streaky = rays_effect(
        "streaky", "CX Rays Streaky", "BCC Rays Streaky",
        "Volumetric light rays from the highlights toward a centre point, broken into fine streaks by a seamless "
        "angular noise. 4096-sample geometric zoom kernel: smooth at any ray length.",
        [F("streakDensity", "Streak Density", 40, 2, 200), F("streakContrast", "Streak Contrast", 2.5, 0, 8),
         F("streakSpeed", "Streak Animation", 0.3, 0, 5)],
        "q_mask = pow(ry_circ(q_an, streakDensity * 0.25, aurea.time.x * streakSpeed) * 0.6 + "
        "ry_circ(q_an, streakDensity, 3.7 + aurea.time.x * streakSpeed * 1.7) * 0.4, max(streakContrast, 0.0)) * "
        "(1.0 + streakContrast * 0.5);")
    puffy = rays_effect(
        "puffy", "CX Rays Puffy", "BCC Rays Puffy",
        "Soft volumetric rays through drifting puffy cloud masks: the highlights are modulated by a fractal "
        "cloud field before the geometric zoom accumulation.",
        [F("puffScale", "Puff Scale", 120, 10, 1000), F("puffContrast", "Puff Contrast", 1.5, 0, 6),
         F("puffSpeed", "Puff Speed", 0.2, 0, 5)],
        "vec2 q_pp = q_lp / max(puffScale, 1.0); "
        "q_mask = pow(q_fbm01(vec3(q_pp, aurea.time.x * puffSpeed), 5), max(puffContrast, 0.0)) * (1.0 + puffContrast * 0.6);",
        defaults=dict(decay=1.0, length=0.7))
    ring = rays_effect(
        "ring", "CX Rays Ring", "BCC Rays Ring",
        "Rays streaming outward from a glowing ring around the centre, optionally mixed with the image "
        "highlights; ring radius, width and angular breakup.",
        [F("ringRadius", "Ring Radius", 180, 1, 2000), F("ringWidth", "Ring Width", 10, 0.5, 300),
         F("ringBrightness", "Ring Brightness", 2.0, 0, 20), F("imageMix", "Image Highlights", 0.3, 0, 1),
         F("breakup", "Breakup", 0.5, 0, 1), F("breakupDensity", "Breakup Density", 24, 1, 200)],
        "q_mask = mix(1.0, pow(ry_circ(q_an, breakupDensity * 0.3, 1.0 + aurea.time.x * 0.2), 2.0) * 2.0, breakup);",
        src_glsl="vec3 q_col = q_c.rgb * q_w * imageMix; float q_rg = (q_r - ringRadius) / max(ringWidth, 0.5); "
                 "q_col += vec3(exp(-q_rg * q_rg)) * ringBrightness;",
        defaults=dict(length=0.6, decay=2.0, intensity=1.5))
    corona = rays_effect(
        "corona", "CX Rays Corona", "BCC Rays Corona",
        "Corona rays bursting from the layer's alpha edges and highlights away from a centre point, as if a light "
        "sat behind the object.",
        [F("edgeWidth", "Edge Width", 4, 0.5, 60), F("edgeBrightness", "Edge Brightness", 2.0, 0, 20),
         F("imageMix", "Image Highlights", 0.5, 0, 1), F("breakup", "Breakup", 0.35, 0, 1)],
        "q_mask = mix(1.0, pow(ry_circ(q_an, 9.0, 2.0 + aurea.time.x * 0.15), 2.0) * 2.0, breakup);",
        src_glsl="vec2 q_e = aurea_px_to_uv(vec2(max(edgeWidth, 0.5))); "
                 "float q_ag = length(vec2(texture(aurea_source, uv + vec2(q_e.x, 0.0)).a - texture(aurea_source, uv - vec2(q_e.x, 0.0)).a, "
                 "texture(aurea_source, uv + vec2(0.0, q_e.y)).a - texture(aurea_source, uv - vec2(0.0, q_e.y)).a)); "
                 "vec3 q_col = q_c.rgb * q_w * imageMix + q_s.rgb * clamp(q_ag, 0.0, 1.0) * edgeBrightness;",
        defaults=dict(length=0.6, decay=1.8, intensity=1.5, threshold=0.75))
    return [streaky, puffy, ring, corona]


EFFECTS = [glow(), glow_alpha_edge(), glint(), glare(), light_leaks(), light_wrap(), lens_flare(), lightning(),
           laser_beam()] + rays()
