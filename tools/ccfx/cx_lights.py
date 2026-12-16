"""CX Lights (v3): Continuum Lights counterparts with the original control sets and a new render core.

Control names, order and menus follow the Continuum documentation (interface facts only; every description and
all maths are written independently). Rendering:
  Glow            9-level pyramid bloom with matte group, ganged X/Y blur, colour correction.
  Glow Alpha Edge smoothed alpha, exact-width gaussian edge field, Under / Over / None.
  Glint, Glare    discrete star sprites: one peak per 8x8 block with neighbour suppression, per-sprite scale and
                  colour variance, exact multi-pass exponential (Taper) or flat (Straight) rays of any length,
                  chromatic ring (Glare) from a 48-tap circular kernel.
  Light Leaks     four procedural generators (shape, domain-warped texture, 3-stop gradient) + global blur/glow.
  Light Wrap      normalised background wrap with edge map views.
  Lens Flare      analytic elements: hot spot, disc, star, random spikes, stripe, ring, spectral chroma ring,
                  circle and polygon ghosts with dispersion, chroma bands; occlusion, flicker, edge flare, noise.
  Lightning       six bolt types, strikes, forks (two levels), inner/outer glow, obstacles.
  Laser Beam      three 3D beams through the built-in or the composition camera (shader3d), strobe, target layer.
  Rays (4)        Light From (11 channels incl. edges), Look presets, holdout, expand, Strings / Shimmer
                  textures, colorize gradient, composite controls, Reduce Flicker; Ring adds the ring source.
"""
from lib import F, I, A, PT, C, B, E, LI, LY, GR, vis, visall
from qlib import Graph, bloom_stack, gauss_stack, streak_chain, radial_chain, gauss_hv
from cx_common import (LIBS, AM, apply_params, apply_expr, cc_group, cc_expr, mixo_param, fx)


def G():
    return Graph(libs=LIBS)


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
vec3 lt_hue(vec3 q_c, float q_a) {
    vec3 q_k = vec3(0.57735); float q_co = cos(q_a); float q_si = sin(q_a);
    return max(q_c * q_co + cross(q_k, q_c) * q_si + q_k * dot(q_k, q_c) * (1.0 - q_co), 0.0);
}
"""


# ================================================================ Glow (BCC+ Glow)
GLOW_MATTE = r"""
float gw_chan(vec4 q_c) {
    vec4 q_s = aurea_unpremultiply(q_c);
    int q_ch = int(matteChannel + 0.5);
    if (glowFromAlpha > 0.5) return q_c.a;
    if (q_ch == 4) return q_c.a;
    return lt_bright(q_s, q_ch == 0 ? 0 : q_ch + 1) * q_c.a;
}
float gw_mval(vec2 uv) {
    float q_r = max(matteBlur, 0.0);
    float q_v = gw_chan(texture(aurea_source, uv));
    if (q_r > 0.5) {
        float q_acc = q_v; float q_ws = 1.0;
        for (int q_k = 0; q_k < 12; ++q_k) {
            float q_a = float(q_k) * 2.39996 + 0.5; float q_rr = q_r * sqrt((float(q_k) + 0.5) / 12.0);
            q_acc += gw_chan(texture(aurea_source, uv + aurea_px_to_uv(vec2(cos(q_a), sin(q_a)) * q_rr))); q_ws += 1.0;
        }
        q_v = q_acc / q_ws;
    }
    float q_p = mattePos * 0.01; float q_w = max(matteRange * 0.01, 0.002);
    return smoothstep(q_p - q_w * 0.5, q_p + q_w * 0.5, q_v);
}
"""


def glow():
    g = G()
    bx = "(blurGang > 0.5 ? blur : blurX)"
    by = "(blurGang > 0.5 ? blur : blurY)"
    extract = SRC_FN + GLOW_MATTE + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = q_downk(aurea_source, uv);
    float q_m = gw_mval(uv);
    vec3 q_col = glowFromAlpha > 0.5 ? vec3(q_c.a) : q_c.rgb;
    q_col = {cc_expr("q_col * q_m")} * glowColor.rgb;
    return vec4(max(q_col, 0.0), 0.0);
}}"""
    cons, ins = bloom_stack(g, "bm", extract, aspect=f"0.5 * log(max({bx}, 0.5) / max({by}, 0.5))")
    final = SRC_FN + GLOW_MATTE + cons + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    if (int(view + 0.5) == 1) {{ float q_m = gw_mval(uv); return vec4(vec3(q_m), 1.0); }}
    float q_R = sqrt(max({bx}, 0.5) * max({by}, 0.5));
    vec3 q_g = bm_bloom(uv, q_R, 0.3).rgb * brightness * 0.02;
    if (glowUnderSource > 0.5) q_g *= 1.0 - q_base.a;
    vec3 q_rgb = int(blend + 0.5) == 1 ? q_base.rgb + q_g - min(q_base.rgb, vec3(1.0)) * min(q_g, vec3(1.0))
                                        : q_base.rgb + q_g;
    float q_ga = clamp(max(q_g.r, max(q_g.g, q_g.b)), 0.0, 1.0);
    vec4 q_r = vec4(q_rgb, q_base.a + q_ga * (1.0 - q_base.a));
    return cx_mixo(q_r, q_base, mixOrig);
}}"""
    params = ([E("view", "View", ["Output", "Matte"], 0), E("blend", "Blend", ["Add", "Screen"], 0),
               F("brightness", "Brightness", 100, 0, 1000), B("blurGang", "Blur Gang", True),
               vis(F("blur", "Blur", 40, 0, 1000), "blurGang", True),
               vis(F("blurX", "Blur X", 40, 0, 1000), "blurGang", False),
               vis(F("blurY", "Blur Y", 40, 0, 1000), "blurGang", False),
               C("glowColor", "Color", "#FFFFFF")]
              + cc_group("cc")
              + [E("matteChannel", "Matte Channel", ["Luma", "Red", "Green", "Blue", "Alpha"], 0),
                 F("mattePos", "Position", 55, 0, 100), F("matteRange", "Range", 50, 0, 100),
                 F("matteBlur", "Matte Blur", 0, 0, 100), B("glowFromAlpha", "Glow From Alpha", False),
                 B("glowUnderSource", "Glow Under Source", False), mixo_param()])
    presets = [
        {"id": "soft-bloom", "name": "Soft Bloom", "set": {"blur": 90, "brightness": 90, "mattePos": 50, "matteRange": 70}},
        {"id": "hot-highlights", "name": "Hot Highlights", "set": {"blur": 25, "brightness": 220, "mattePos": 78, "matteRange": 20}},
        {"id": "dream", "name": "Dream", "set": {"blur": 220, "brightness": 70, "mattePos": 30, "matteRange": 80, "ccSat": -25,
                                                 "blend": 1}},
        {"id": "neon-alpha", "name": "Neon From Alpha", "set": {"glowFromAlpha": True, "glowColor": "#2EC8FF", "blur": 30,
                                                                "brightness": 300, "glowUnderSource": True}},
        {"id": "anamorphic", "name": "Wide Anamorphic", "set": {"blurGang": False, "blurX": 260, "blurY": 18,
                                                                "brightness": 160, "glowColor": "#9CC8FF", "mattePos": 70}},
    ]
    return fx("glow", "CX Glow", "BCC+ Glow", "Lights",
              "Photographic glow from a luminance or channel matte: a 9-level pyramid from 1.5 px to 512 px with "
              "independent X/Y blur, colour correction of the glow, Add or Screen blend, glow from alpha and glow "
              "under the source. Smooth at any radius.",
              params, passes=g.final(final, ins), margin=256, presets=presets)


# ================================================================ Glow Alpha Edges
def glow_alpha_edge():
    g = G()
    sm = gauss_hv(g, "gs", "aurea_source", "max(smoothness * 0.3, 0.0)", 0.5, src_scale=1.0)
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    float q_a = smoothness > 0.5 ? texture({sm}, uv).a : q_down(aurea_source, uv).a;
    float q_k = smoothness > 0.5 ? mix(0.25, 0.04, clamp(smoothness * 0.01, 0.0, 1.0)) : 0.5;
    float q_s = smoothstep(0.5 - q_k, 0.5 + q_k, q_a);
    return vec4(q_s);
}}""", "gm", 0.5, [sm])
    cons, ins = gauss_stack(g, "ge", "max(width, 0.5) * 0.5", src="gm")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    float q_a = smoothness > 0.5 ? texture(gm, uv).a : q_base.a;
    float q_b = ge_blur(uv).a;
    float q_e = clamp(2.0 * (q_b * (1.0 - q_a) + (1.0 - q_b) * q_a), 0.0, 1.0);
    q_e = pow(q_e, mix(3.0, 0.55, clamp(softness * 0.01, 0.0, 1.0)));
    int q_m = int(applyMode + 0.5);
    if (q_m == 1) q_e *= 1.0 - q_a * 0.85;
    vec3 q_g = glowColor.rgb * q_e * 1.4;
    vec4 q_gl = vec4(q_g, clamp(q_e, 0.0, 1.0));
    vec4 q_r;
    if (q_m == 0) q_r = q_gl;
    else if (q_m == 1) q_r = q_base + q_gl * (1.0 - q_base.a);
    else q_r = vec4(q_base.rgb + q_g, q_base.a + q_gl.a * (1.0 - q_base.a));
    return cx_mixo(q_r, q_base, mixOrig);
}
"""
    params = [F("width", "Width", 12, 0, 400), F("softness", "Softness", 50, 0, 100),
              F("smoothness", "Smoothness", 0, 0, 100), E("applyMode", "Apply Mode", ["None", "Under", "Over"], 1),
              C("glowColor", "Color", "#FFFFFF"), mixo_param()]
    presets = [{"id": "halo", "name": "Halo", "set": {"width": 40, "softness": 80, "glowColor": "#FFE7B0"}},
               {"id": "neon-rim", "name": "Neon Rim", "set": {"width": 8, "softness": 30, "applyMode": 2,
                                                              "glowColor": "#38E1FF"}},
               {"id": "glow-only", "name": "Glow Only", "set": {"width": 20, "applyMode": 0}}]
    return fx("glow-alpha-edge", "CX Glow Alpha Edges", "BCC Glow Alpha Edges", "Lights",
              "Glow along the edges of the layer's alpha: optional corner smoothing of the matte, an exact-width "
              "gaussian edge field with softness, applied under or over the layer or alone.",
              params, passes=g.final(final, ["gm"] + ins), margin=256, presets=presets)


# ================================================================ Glint / Glare sprite engine
def star_engine(g, P, nmax, ring):
    """P: param id prefix ('gl' for Glint, 'ga' for Glare). Returns (final_body, inputs)."""
    src = f"""
vec4 st_src(vec2 q_uv) {{ return {P}BgLayer_connected ? texture({P}BgLayer, aurea_layer_uv(q_uv)) : texture(aurea_source, q_uv); }}
"""
    pre = SRC_FN + src
    # 1/8 block maxima of the highlight brightness
    g.add(pre + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = 1.0 / aurea.region.zw;
    float q_m = 0.0;
    for (int q_j = 0; q_j < 4; ++q_j) for (int q_i = 0; q_i < 4; ++q_i) {{
        vec4 q_c = st_src(uv + (vec2(q_i, q_j) - 1.5) * 2.0 * q_t);
        q_m = max(q_m, lt_bright(aurea_unpremultiply(q_c), 0));
    }}
    return vec4(q_m);
}}""", "pk", 0.125)
    freq = f"{P}Freq" if P == "gl" else "100.0"
    g.add(pre + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_hp = uv * aurea.region.zw * 0.5;
    vec2 q_bk = floor(q_hp / 4.0);
    vec2 q_ip = floor(q_hp) - q_bk * 4.0;
    vec2 q_px = 2.0 / aurea.region.zw;
    float q_best = -1.0; vec2 q_arg = vec2(0.0); vec4 q_bc = vec4(0.0);
    for (int q_j = 0; q_j < 4; ++q_j) for (int q_i = 0; q_i < 4; ++q_i) {{
        vec4 q_c = st_src((q_bk * 4.0 + vec2(q_i, q_j) + 0.5) * q_px);
        float q_b = lt_bright(aurea_unpremultiply(q_c), 0);
        if (q_b > q_best) {{ q_best = q_b; q_arg = vec2(q_i, q_j); q_bc = q_c; }}
    }}
    if (any(greaterThan(abs(q_arg - q_ip), vec2(0.1)))) return vec4(0.0);
    float q_th = {P}Thr * 0.01;
    if (q_best <= q_th) return vec4(0.0);
    vec2 q_bu = 8.0 / aurea.region.zw;
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {{
        if (q_x == 0 && q_y == 0) continue;
        float q_n = texture(pk, (q_bk + 0.5 + vec2(q_x, q_y)) * q_bu).r;
        bool q_win = q_n < q_best || (q_n == q_best && (q_y > 0 || (q_y == 0 && q_x > 0)));
        if (!q_win) return vec4(0.0);
    }}
    if (q_hash1(vec3(q_bk, 77.0 + {P}SSeed)) * 100.0 >= {freq}) return vec4(0.0);
    vec3 q_h = q_hash3(vec3(q_bk, {P}SSeed)); vec3 q_h2 = q_hash3(vec3(q_bk + 101.0, {P}CSeed));
    float q_w = q_knee(q_best, q_th, 0.06);
    float q_var = mix(1.0, 0.1 + 1.8 * q_h.y * q_h.y, clamp({P}SVar * 0.01, 0.0, 1.0));
    vec3 q_col = q_bc.rgb * q_w * q_var;
    q_col = lt_hue(q_col, (q_h2.x - 0.5) * 6.2831853 * clamp({P}CVar * 0.01, 0.0, 1.0));
    q_col = mix(q_col, vec3(aurea_luma(q_col)) * q_h2.yzx * 2.0, clamp({P}CVar * 0.01, 0.0, 1.0) * 0.35);
    return vec4(q_col * {P}Color.rgb, 0.0);
}}""", "se", 0.5, ["pk"])
    sw = gauss_hv(g, "sw", "se", f"max({P}RayW, 0.5) * 0.5", 0.5)
    area = f"max(6.2831853 * pow(max({P}RayW, 0.5) * 0.5 * aurea.layer.z * 0.5, 2.0), 1.0)"
    L = f"(100.0 * {P}Scale * 0.01 * {P}RayH * 0.01)"
    outs, norms = [], []
    cnt = f"int(clamp({P}Counts + 0.5, 1.0, {nmax}.0))"
    n = f"float({cnt})"
    for i in range(nmax):
        a = f"({P}Angle + {i}.0 * 6.2831853 / {n})"
        ln = f"({L} * exp(-{P}Aspect * 0.011 * cos(2.0 * {a})))"
        decay = f"({P}Shape > 0.5 ? vec3(0.6) : vec3(4.6))"
        t, nm = streak_chain(g, f"r{i}", sw, f"lt_dir({a})", ln, 0.5, f"({i} < {cnt})", decay,
                             prelude=SRC_FN)
        outs.append(t)
        norms.append(f"(({i} < {cnt}) ? {nm} : 0.0)")
    sumexpr = " + ".join(f"texture({o}, uv) * {nm}" for o, nm in zip(outs, norms))
    ring_glsl = ""
    if ring:
        R = f"(60.0 * {P}RingScale * 0.01 * {P}Scale * 0.01)"
        ring_glsl = f"""
    if ({P}RingOn > 0.5) {{
        float q_R = {R};
        vec3 q_acc = vec3(0.0);
        for (int q_c = 0; q_c < 3; ++q_c) {{
            float q_rc = q_R * (1.0 + (float(q_c) - 1.0) * 0.14 * {P}RingSat * 0.01);
            float q_s = 0.0;
            for (int q_k = 0; q_k < 96; ++q_k) {{
                float q_a = float(q_k) * 0.0654498;
                float q_m = texture(pk, uv + aurea_px_to_uv(vec2(cos(q_a), sin(q_a)) * q_rc)).r;
                q_s += max(q_m - {P}Thr * 0.01, 0.0);
            }}
            q_acc[q_c] = q_s / 96.0 * q_rc * aurea.layer.z / 8.0 * 0.6;
        }}
        vec3 q_amt = vec3({P}RingR, {P}RingG, {P}RingB) * 0.01;
        float q_l = dot(q_acc, vec3(0.3333));
        vec3 q_rgb = mix(vec3(q_l), q_acc, clamp(0.35 + {P}RingSat * 0.01, 0.0, 2.0)) * q_amt * {P}Color.rgb;
        q_ring = max(q_rgb, 0.0) * {P}RingInt * 0.02;
    }}"""
    # soft core (7x7 gaussian of the width-blurred peaks) and the optional ring in one quarter-resolution pass
    g.add(SRC_FN + f"""
vec4 aurea_main(vec2 uv) {{
    float q_sg = clamp((max({P}RayW, 1.0) * 1.2 + {L} * 0.025) * aurea.layer.z * 0.5, 0.6, 6.0);
    float q_st = max(q_sg / 1.6, 1.0);
    vec2 q_tx = q_texel({sw});
    vec3 q_core = vec3(0.0); float q_ws = 0.0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {{
        vec2 q_o = vec2(q_i, q_j) * q_st;
        float q_w = exp(-dot(q_o, q_o) / (2.0 * q_sg * q_sg));
        q_core += texture({sw}, uv + q_o * q_tx).rgb * q_w; q_ws += q_w;
    }}
    q_core = q_core / max(q_ws, 1e-4) * {area} * 0.35;
    vec3 q_ring = vec3(0.0);
    {ring_glsl}
    return vec4(q_core * 2.2 + q_ring, 0.0);
}}""", "rg", 0.25, [sw, "pk"])
    final = SRC_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec3 q_rays = ({sumexpr}).rgb * {area};
    vec3 q_l = (q_rays * 1.6 + q_up(rg, uv).rgb) * {P}Bright * 0.01;
    float q_ga = clamp(max(q_l.r, max(q_l.g, q_l.b)), 0.0, 1.0);
    vec4 q_r = vec4(q_base.rgb + q_l, q_base.a + q_ga * (1.0 - q_base.a));
    if ({P}Preserve > 0.5) q_r = vec4(q_base.rgb + q_l * q_base.a, q_base.a);
    return cx_mixo(q_r, q_base, mixOrig);
}}"""
    ins = outs + ["rg"]
    return final, ins


def star_params(P, word, d):
    ps = [F(P + "Thr", f"{word} Threshold", d["thr"], 0, 100), F(P + "Bright", f"{word} Brightness", d["bright"], 0, 1000),
          F(P + "Scale", f"{word} Scale", d["scale"], 0, 2000), F(P + "Aspect", f"{word} Scale Aspect", 0, -100, 100),
          A(P + "Angle", f"{word} Angle", d["angle"]), C(P + "Color", f"{word} {'Ray ' if P == 'ga' else ''}Color", d["color"]),
          E(P + "Shape", f"{word} {'Ray ' if P == 'ga' else ''}Shape", ["Taper", "Straight"], 0),
          F(P + "RayW", f"{word} Ray Width", d["rayw"], 0, 50), F(P + "RayH", f"{word} Ray Height", 100, 0, 400),
          I(P + "Counts", f"{word} {'Ray ' if P == 'ga' else ''}Counts", d["counts"], 1, 8),
          F(P + "SVar", f"{word} {'Ray ' if P == 'ga' else ''}Scale Variance", d["svar"], 0, 100),
          I(P + "SSeed", f"{word} {'Ray ' if P == 'ga' else ''}Scale Seed", 1, 0, 9999),
          F(P + "CVar", f"{word} {'Ray ' if P == 'ga' else ''}Color Variance", 0, 0, 100),
          I(P + "CSeed", f"{word} {'Ray ' if P == 'ga' else ''}Color Seed", 2, 0, 9999)]
    return ps


def glint():
    g = G()
    final, ins = star_engine(g, "gl", 8, False)
    params = star_params("gl", "Glint", dict(thr=88, bright=100, scale=120, angle=45, color="#FFFFFF", rayw=2,
                                             counts=4, svar=40))
    params += [F("glFreq", "Glint Frequency", 35, 0, 100), LI("glBgLayer", "Glint Background Map Layer"),
               B("glPreserve", "Glint Preserve Alpha", False), mixo_param()]
    presets = [{"id": "sparkle", "name": "Sparkle", "set": {"glThr": 75, "glScale": 80, "glCounts": 4, "glSVar": 70,
                                                            "glFreq": 45}},
               {"id": "six-point", "name": "Six Point Stars", "set": {"glCounts": 6, "glAngle": 0, "glScale": 160}},
               {"id": "rainbow", "name": "Rainbow Glints", "set": {"glCVar": 80, "glSVar": 60, "glScale": 140}},
               {"id": "cross-straight", "name": "Straight Cross", "set": {"glShape": 1, "glScale": 60, "glRayW": 1.5,
                                                                          "glAngle": 0}}]
    return fx("glint", "CX Glint", "BCC Glint", "Lights",
              "Star glints on the brightest points: one sprite per local peak (8 px blocks with neighbour "
              "suppression), 1 to 8 rays with Taper or Straight profile, ray width, scale aspect, frequency, "
              "per-sprite scale and colour variance with seeds, and an optional background map layer as the source. "
              "Rays use an exact multi-pass kernel, so long rays stay continuous.",
              params, passes=g.final(final, ins), margin=256, presets=presets)


def glare():
    g = G()
    final, ins = star_engine(g, "ga", 8, True)
    params = star_params("ga", "Glare", dict(thr=92, bright=40, scale=240, angle=15, color="#FFF4E6", rayw=4,
                                             counts=6, svar=30))
    params += [B("gaRingOn", "Glare Ring On", False)]
    params += visall([F("gaRingScale", "Glare Ring Scale", 100, 0, 500),
                      F("gaRingSat", "Glare Ring Saturation", 60, 0, 100),
                      F("gaRingR", "Glare Ring Red Amount", 100, 0, 200),
                      F("gaRingG", "Glare Ring Green Amount", 100, 0, 200),
                      F("gaRingB", "Glare Ring Blue Amount", 100, 0, 200),
                      F("gaRingInt", "Glare Ring Intensity", 50, 0, 400)], "gaRingOn", True)
    params += [LI("gaBgLayer", "Glare Background Map Layer"), B("gaPreserve", "Glare Preserve Alpha", False),
               mixo_param()]
    presets = [{"id": "camera-glare", "name": "Camera Glare", "set": {"gaCounts": 6, "gaScale": 320, "gaRingOn": True}},
               {"id": "sun-star", "name": "Sun Star", "set": {"gaCounts": 8, "gaScale": 480, "gaRayW": 3, "gaThr": 90}},
               {"id": "soft-cross", "name": "Soft Cross", "set": {"gaCounts": 4, "gaAngle": 0, "gaRayW": 8,
                                                                  "gaScale": 220}}]
    return fx("glare", "CX Glare", "BCC Glare", "Lights",
              "Camera glare on highlight peaks: long star rays (Taper or Straight) with width, aspect and per-sprite "
              "variance, a soft core and an optional chromatic ring (48-tap circular kernel per channel with "
              "red, green and blue amounts and saturation).",
              params, passes=g.final(final, ins), margin=256, presets=presets)


# ================================================================ Light Leaks
LL_SHAPES = ["Ellipse", "Rectangle", "Streak", "Arc"]
LL_DEF = [
    dict(on=True, shape=0, pos=(0.92, 0.35), rot=0, w=70, h=110, fade=60, thr=20, c0="#FFF2C8", c1="#FF8A2A",
         c2="#B0102C", tf=60, ta=55),
    dict(on=True, shape=2, pos=(0.08, 0.15), rot=35, w=90, h=40, fade=70, thr=25, c0="#FFE9A8", c1="#FF4E7A",
         c2="#4A1060", tf=45, ta=45),
    dict(on=False, shape=3, pos=(0.5, 1.0), rot=0, w=120, h=120, fade=50, thr=30, c0="#FFFFFF", c1="#FFB35A",
         c2="#6A1A00", tf=80, ta=60),
    dict(on=False, shape=1, pos=(0.85, 0.9), rot=-20, w=60, h=60, fade=80, thr=30, c0="#E8F4FF", c1="#62A8FF",
         c2="#200A60", tf=50, ta=50),
]


def ll_gen_params(k):
    d = LL_DEF[k - 1]
    p = f"g{k}"
    on = B(f"{p}On", f"Enable Generator {k}", d["on"])
    rest = [E(f"{p}Shape", "Shape", LL_SHAPES, d["shape"]), B(f"{p}View", "View Shape", False),
            F(f"{p}W", "Shape Width", d["w"], 0, 400), F(f"{p}H", "Shape Height", d["h"], 0, 400),
            F(f"{p}Fade", "Fade", d["fade"], 0, 100), PT(f"{p}Pos", "Position", d["pos"]),
            A(f"{p}Rot", "Rotation", d["rot"]), F(f"{p}Scale", "Scale Master", 100, 0, 500),
            F(f"{p}SX", "Scale X", 100, 0, 500), F(f"{p}SY", "Scale Y", 100, 0, 500),
            F(f"{p}Thr", "Threshold", d["thr"], 0, 100), C(f"{p}C0", "Start Color", d["c0"]),
            C(f"{p}C1", "Mid Color", d["c1"]), C(f"{p}C2", "End Color", d["c2"]),
            F(f"{p}Mid", "Mid Color Position", 45, 0, 100), F(f"{p}Blur", "Blur", 20, 0, 100),
            F(f"{p}Op", "Opacity", 100, 0, 100), F(f"{p}TAmp", "Texture Amplitude", d["ta"], 0, 200),
            F(f"{p}TOff", "Texture Offset", 0, -10000, 10000), F(f"{p}TFreq", "Texture Frequency", d["tf"], 0, 400),
            F(f"{p}TAsp", "Texture Aspect", 0, -100, 100), F(f"{p}TDet", "Texture Detail", 5, 1, 8)]
    return [on] + visall(rest, f"{p}On", True)


LL_FN = r"""
vec2 ll_gp(vec2 uv) {
    vec2 q_p = cc_lp(uv) - aurea.layer.xy * 0.5;
    vec2 q_c = (aurea_layer_uv(llPos) - 0.5) * aurea.layer.xy;
    vec2 q_s = max(vec2(llScale * llSX, llScale * llSY) * 1e-4, vec2(1e-3));
    return cc_rot(q_p - q_c, -llRot) / q_s;
}
float ll_sd(int q_sh, vec2 q_n) {
    if (q_sh == 1) { vec2 q_a = abs(q_n); return pow(pow(q_a.x, 6.0) + pow(q_a.y, 6.0), 1.0 / 6.0); }
    if (q_sh == 2) return length(vec2(q_n.x * 0.3, q_n.y * 1.25));
    if (q_sh == 3) return abs(length(q_n) - 0.72) * 3.2;
    return length(q_n);
}
float ll_warp(vec3 q_p, int q_oct) {
    vec2 q_q = vec2(pr_sfbm(q_p, 3), pr_sfbm(q_p + vec3(5.2, 1.3, 0.7), 3));
    return pr_sfbm(q_p + vec3(q_q * 1.6, 0.0), q_oct);
}
vec3 ll_grad(vec3 q_a, vec3 q_b, vec3 q_c, float q_mid, float q_t) {
    q_mid = clamp(q_mid, 0.01, 0.99);
    return q_t < q_mid ? mix(q_a, q_b, smoothstep(0.0, 1.0, q_t / q_mid))
                       : mix(q_b, q_c, smoothstep(0.0, 1.0, (q_t - q_mid) / (1.0 - q_mid)));
}
"""


def ll_gen_glsl(k):
    p = f"g{k}"
    return f"""
    if ({p}On > 0.5) {{
        vec2 q_c = (aurea_layer_uv({p}Pos) - 0.5) * aurea.layer.xy;
        vec2 q_d = cc_rot(q_g - q_c, -{p}Rot);
        vec2 q_sz = max(vec2({p}W * {p}SX, {p}H * {p}SY) * {p}Scale * 1e-6 * aurea.layer.y * 0.5, vec2(1.0));
        vec2 q_n = q_d / q_sz;
        float q_sd = ll_sd(int({p}Shape + 0.5), q_n);
        float q_tf = max({p}TFreq, 0.0) * 0.02;
        vec2 q_tp = q_n * q_tf * vec2(exp({p}TAsp * 0.012), exp(-{p}TAsp * 0.012));
        float q_tx = ll_warp(vec3(q_tp + {p}TOff * 0.01, q_t + {k}.0 * 7.31), int(clamp({p}TDet, 1.0, 8.0)));
        float q_v = 1.0 - q_sd + q_tx * {p}TAmp * 0.006;
        float q_fd = max({p}Fade * 0.01, 0.02) * 0.9 + {p}Blur * 0.006;
        float q_th = {p}Thr * 0.01;
        float q_m = smoothstep(q_th - q_fd * 0.5, q_th + q_fd, q_v);
        float q_tt = clamp(1.0 - (q_v - q_th) / max(1.0 - q_th, 0.05), 0.0, 1.0);
        vec3 q_col = ll_grad({p}C0.rgb, {p}C1.rgb, {p}C2.rgb, {p}Mid * 0.01, q_tt);
        q_acc += q_col * q_m * {p}Op * 0.01;
    }}"""


def ll_outline(k):
    p = f"g{k}"
    return f"""
    if ({p}On > 0.5 && {p}View > 0.5) {{
        vec2 q_c = (aurea_layer_uv({p}Pos) - 0.5) * aurea.layer.xy;
        vec2 q_sz = max(vec2({p}W * {p}SX, {p}H * {p}SY) * {p}Scale * 1e-6 * aurea.layer.y * 0.5, vec2(1.0));
        float q_sd = ll_sd(int({p}Shape + 0.5), cc_rot(q_g - q_c, -{p}Rot) / q_sz);
        float q_w = fwidth(q_sd) * 1.5 + 1e-5;
        q_ol = max(q_ol, 1.0 - smoothstep(0.0, q_w, abs(q_sd - 1.0)));
    }}"""


def light_leaks():
    g = G()
    gens = "".join(ll_gen_glsl(k) for k in range(1, 5))
    g.add(LL_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_g = ll_gp(uv);
    float q_t = aurea.time.x * mutation * 0.02;
    vec3 q_acc = vec3(0.0);
    {gens}
    return vec4(q_acc, 1.0);
}}""", "lk", 0.5)
    bx = "max(blurMaster * blurX * 0.01, 0.0)"
    by = "max(blurMaster * blurY * 0.01, 0.0)"
    cons, ins = gauss_stack(g, "lb", f"sqrt(max({bx} * {by}, 0.0))", src="lk",
                            aspect=f"0.5 * log(max({bx}, 0.3) / max({by}, 0.3))")
    g.add(cons + """
vec4 aurea_main(vec2 uv) {
    vec4 q_l = lb_blur(uv);
    float q_b = aurea_luma(q_l.rgb);
    return vec4(q_l.rgb * q_knee(q_b, glowThr * 0.01, 0.1), 0.0);
}""", "lt", 0.25, ins)
    gl = gauss_hv(g, "lg", "lt", "max(glowRadius, 0.5)", 0.25)
    outlines = "".join(ll_outline(k) for k in range(1, 5))
    final = LL_FN + cons + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec3 q_l = lb_blur(uv).rgb + q_up({gl}, uv).rgb * glowInt * 0.04;
    float q_ft = aurea.time.x * max(flickerSpeed, 0.0);
    float q_sm = q_noise(vec3(q_ft * 1.7, 3.1, seed));
    float q_rn = q_hash1(vec3(floor(q_ft * 8.0), seed, 9.0)) * 2.0 - 1.0;
    float q_fl = 1.0 + flickerAmt * 0.01 * mix(q_sm, q_rn, flickerRand * 0.01);
    q_l *= exp2(exposure) * max(q_fl, 0.0);
    q_l = lt_hue(q_l, llHue);
    q_l = max(mix(vec3(aurea_luma(q_l)), q_l, llSat * 0.01), 0.0) * llOpacity * 0.01;
    vec2 q_g = ll_gp(uv);
    float q_ol = 0.0;
    {outlines}
    q_l = mix(q_l, vec3(1.0), q_ol);
    if (useSrcAlpha > 0.5) q_l *= q_base.a;
    vec4 q_r = {apply_expr("q_base", "cx_light(q_l)")};
    return q_r;
}}"""
    final = SRC_FN + final
    glob = [PT("llPos", "Position", (0.5, 0.5)), A("llRot", "Rotation", 0), F("llScale", "Scale Master", 100, 0, 500),
            F("llSX", "Scale X", 100, 0, 500), F("llSY", "Scale Y", 100, 0, 500),
            F("llOpacity", "Opacity", 100, 0, 100), F("exposure", "Exposure", 0, -5, 5), A("llHue", "Hue", 0),
            F("llSat", "Saturation", 100, 0, 300), F("blurMaster", "Blur Master", 30, 0, 500),
            F("blurX", "Blur X", 100, 0, 400), F("blurY", "Blur Y", 100, 0, 400),
            F("glowInt", "Glow Intensity", 30, 0, 400), F("glowRadius", "Glow Radius", 40, 0, 500),
            F("glowThr", "Glow Threshold", 60, 0, 100), F("flickerAmt", "Flicker Amount", 0, 0, 100),
            F("flickerSpeed", "Flicker Speed", 2, 0, 30), F("flickerRand", "Flicker Randomness", 30, 0, 100),
            F("mutation", "Texture Mutation Rate", 15, 0, 200), I("seed", "Random Seed", 1, 0, 9999)]
    glob += apply_params(default="Screen", src_alpha=True)
    params = glob
    for k in range(1, 5):
        params += ll_gen_params(k)
    presets = [{"id": "warm-burn", "name": "Warm Burn", "set": {"g3On": True, "exposure": 0.5, "mutation": 25}},
               {"id": "cool-flash", "name": "Cool Flash", "set": {"llHue": 3.0, "exposure": 0.3}},
               {"id": "flicker-reel", "name": "Flickering Reel", "set": {"flickerAmt": 45, "flickerSpeed": 6,
                                                                       "flickerRand": 60, "mutation": 60}},
               {"id": "corner-leak", "name": "Single Corner", "set": {"g2On": False, "g1Pos": [1.0, 0.0],
                                                                    "g1W": 120, "g1H": 120}}]
    return fx("light-leaks", "CX Light Leaks", "BCC Light Leaks", "Lights",
              "Organic film light leaks from up to four generators, each with a shape (ellipse, rectangle, streak, "
              "arc), fade, position, rotation, scale, threshold, a three-stop colour gradient and a domain-warped "
              "noise texture (amplitude, offset, frequency, aspect, detail), over a global transform, gaussian blur, "
              "highlight glow, exposure, hue, saturation and flicker. All animatable, resolution independent.",
              params, passes=g.final(final, ins + [gl]), presets=presets)


# ================================================================ Light Wrap (BCC+ Light Wrap)
def light_wrap():
    g = G()
    g.add(r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_fg = q_down(aurea_source, uv);
    vec4 q_bg = (int(wrapSource + 0.5) == 0 && bgLayer_connected) ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(wrapColor.rgb, 1.0);
    float q_inv = 1.0 - q_fg.a;
    return vec4(q_bg.rgb * q_inv, q_inv);
}""", "lwp", 0.5)
    cons, ins = gauss_stack(g, "lw", "max(width, 0.5) * 0.5", src="lwp")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_fg = texture(aurea_source, uv);
    vec4 q_b = lw_blur(uv);
    vec3 q_light = q_b.rgb / max(q_b.a, 1e-4);
    float q_e = clamp(q_b.a * 2.0, 0.0, 1.0) * q_fg.a;
    q_e = pow(q_e, mix(2.5, 0.45, clamp(softness * 0.01, 0.0, 1.0)));
    vec3 q_w = q_light * q_e * lightness * 0.01;
    int q_v = int(view + 0.5);
    if (q_v == 3) return vec4(vec3(q_e), 1.0);
    if (q_v == 1) return cx_mixo(vec4(q_w, clamp(q_e, 0.0, 1.0)), q_fg, mixOrig);
    vec4 q_r = cx_applym(q_fg, vec4(q_w, clamp(q_e, 0.0, 1.0)), blendMode, 1.0);
    q_r = vec4(q_r.rgb, q_fg.a);
    if (q_v == 2) q_r = vec4(q_r.rgb + vec3(0.0) * (1.0 - q_fg.a), 1.0);
    return cx_mixo(q_r, q_v == 2 ? vec4(q_fg.rgb, 1.0) : q_fg, mixOrig);
}
"""
    params = [E("view", "View", ["Output", "Wrap Only", "Wrap on Black", "Edge Map"], 0),
              E("wrapSource", "Wrap Source", ["Background Layer", "Solid Color"], 0),
              vis(LI("bgLayer", "Background"), "wrapSource", 0),
              vis(C("wrapColor", "Wrap Color", "#FFD9A0"), "wrapSource", 1),
              F("softness", "Softness", 50, 0, 100), F("lightness", "Lightness", 100, 0, 400),
              F("width", "Width", 30, 0, 600), E("blendMode", "Blend Mode", list(AM), AM["Screen"]), mixo_param()]
    presets = [{"id": "subtle", "name": "Subtle Wrap", "set": {"width": 18, "lightness": 70}},
               {"id": "strong", "name": "Strong Wrap", "set": {"width": 70, "lightness": 160, "softness": 70}},
               {"id": "edge-check", "name": "Edge Map", "set": {"view": 3}}]
    return fx("light-wrap", "CX Light Wrap", "BCC+ Light Wrap", "Lights",
              "Wraps background light around the foreground's edges: the background (layer or solid colour) masked "
              "outside the layer is blurred with an exact gaussian of any width and normalised so it keeps its "
              "colour, shaped by softness and lightness, and applied with any blend mode. Views for wrap only, wrap "
              "on black and the edge map.",
              params, passes=g.final(final, ["lwp"] + ins), presets=presets)


# ================================================================ Lens Flare
LENS_FLARE = SRC_FN + r"""
float lf_ngon(vec2 q_p, float q_r, float q_n, float q_rot) {
    float q_a = atan(q_p.x, -q_p.y) - q_rot;
    float q_s = 6.2831853 / q_n;
    float q_k = cos(floor(0.5 + q_a / q_s) * q_s - q_a) * length(q_p);
    return q_k - q_r * cos(3.14159265 / q_n);
}
float lf_ring(float q_d, float q_r, float q_w) { float q_x = (q_d - q_r) / max(q_w, 1e-4); return exp(-q_x * q_x); }
float lf_fill(float q_sd, float q_aa) { return 1.0 - smoothstep(-q_aa, q_aa, q_sd); }
float lf_occ(vec2 q_lc) {
    int q_s = int(occSource + 0.5);
    if (q_s == 0) return 1.0;
    float q_acc = 0.0;
    for (int q_k = 0; q_k < 9; ++q_k) {
        vec2 q_o = q_k == 0 ? vec2(0.0) : vec2(cos(float(q_k) * 0.785), sin(float(q_k) * 0.785)) * aurea.layer.y * 0.008;
        vec2 q_u = cc_pu(q_lc + q_o);
        vec4 q_c = (q_s == 2 && occLayer_connected) ? texture(occLayer, aurea_layer_uv(q_u)) : texture(aurea_source, q_u);
        float q_v = int(occChannel + 0.5) == 0 ? q_c.a : lt_bright(aurea_unpremultiply(q_c), 0) * q_c.a;
        q_acc += q_v;
    }
    float q_m = smoothstep(occThr * 0.01 - 0.08, occThr * 0.01 + 0.08, q_acc / 9.0);
    if (occInvert > 0.5) q_m = 1.0 - q_m;
    return 1.0 - q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_px = cc_lp(uv);
    vec2 q_lc = aurea_layer_uv(position) * aurea.layer.xy;
    vec2 q_pc = aurea_layer_uv(pivot) * aurea.layer.xy;
    float q_u = aurea.layer.y * 0.01 * max(flareScale * 0.01, 0.01);
    float q_soft = 1.0 + flareSoft * 0.08;
    vec2 q_d0 = q_px - q_lc;
    vec2 q_d = cc_rot(q_d0, -flareAngle); q_d.x *= exp(-flareAspect * 0.01); q_d = cc_rot(q_d, flareAngle);
    float q_r = length(q_d);
    float q_an = atan(q_d.x, -q_d.y);
    vec2 q_ax = q_pc - q_lc;
    float q_t = aurea.time.x;
    float q_vis = lf_occ(q_lc);
    float q_fl = 1.0 + flickerAmt * 0.01 * (q_noise(vec3(q_t * flickerSpeed * 2.0, flickerSeed, 0.5)) * 0.7
              + (q_hash1(vec3(floor(q_t * flickerSpeed * 12.0), flickerSeed, 2.0)) - 0.5) * 0.6);
    float q_nz = 1.0 + noiseAmt * 0.01 * q_noise(vec3(cos(q_an) * noiseScale * 0.05, sin(q_an) * noiseScale * 0.05, q_t * noiseSpeed));
    vec3 q_col = vec3(0.0);
    float q_aa = q_u * 0.06 * q_soft;
    if (hsOn > 0.5) {
        float q_s = max(hsSize * 0.01, 0.01) * q_u * 1.2;
        float q_x = q_r / q_s;
        q_col += hsColor.rgb * (exp(-q_x * q_x) * 4.0 + 1.0 / (1.0 + q_x * q_x * 0.6) * 0.8) * hsBright * 0.01;
    }
    if (discOn > 0.5) {
        float q_s = max(discSize * 0.01, 0.01) * q_u * 10.0;
        float q_x = q_r / q_s;
        q_col += discColor.rgb * (exp(-q_x * q_x * 1.6) * 0.6 + exp(-q_x * 2.2) * 0.4) * discBright * 0.01;
    }
    if (starOn > 0.5) {
        float q_n = clamp(floor(starCount + 0.5), 2.0, 16.0);
        float q_len = max(starLen * 0.01, 0.01) * q_u * 30.0;
        float q_st = 0.0;
        for (int q_k = 0; q_k < 16; ++q_k) {
            if (float(q_k) >= q_n) break;
            float q_a0 = starAngle + float(q_k) * 6.2831853 / q_n;
            float q_da = abs(mod(q_an - q_a0 + 3.14159265, 6.2831853) - 3.14159265);
            float q_w = (starThick * 0.01 * q_u * 0.25 + 0.5) * q_soft / max(q_r, 1.0) + 0.0008;
            q_st += exp(-q_da * q_da / (q_w * q_w)) * (mod(float(q_k), 2.0) < 0.5 ? 1.0 : 0.6);
        }
        q_col += starColor.rgb * q_st * exp(-q_r / q_len) * smoothstep(0.0, q_u * 0.4, q_r) * q_nz * starBright * 0.01 * 1.4;
    }
    if (spikeOn > 0.5) {
        float q_sp = 0.0;
        for (int q_k = 0; q_k < 48; ++q_k) {
            if (float(q_k) >= spikeCount - 0.5) break;
            vec3 q_h = q_hash3(vec3(float(q_k), spikeSeed, 11.0));
            float q_a0 = q_h.x * 6.2831853;
            float q_da = abs(mod(q_an - q_a0 + 3.14159265, 6.2831853) - 3.14159265);
            float q_w = (spikeThick * 0.01 * q_u * 0.12 + 0.35) * q_soft / max(q_r, 1.0) + 0.0005;
            float q_len = max(spikeLen * 0.01, 0.01) * q_u * 30.0 * mix(0.25, 1.0, q_h.y);
            q_sp += exp(-q_da * q_da / (q_w * q_w)) * exp(-q_r / q_len) * mix(0.4, 1.0, q_h.z);
        }
        q_col += spikeColor.rgb * q_sp * smoothstep(0.0, q_u * 0.3, q_r) * q_nz * spikeBright * 0.01;
    }
    if (stripeOn > 0.5) {
        vec2 q_sr = cc_rot(q_d0, -stripeAngle);
        float q_sw = max(stripeThick * 0.01, 0.01) * q_u * 0.35 * q_soft;
        float q_sl = max(stripeLen * 0.01, 0.01) * q_u * 60.0;
        float q_st = exp(-abs(q_sr.y) / q_sw) * (exp(-abs(q_sr.x) / q_sl) * 0.8 + exp(-abs(q_sr.x) / (q_sl * 0.15)) * 0.5);
        q_col += stripeColor.rgb * q_st * stripeBright * 0.01;
    }
    if (ringOn > 0.5) {
        float q_rr = max(ringRad * 0.01, 0.01) * q_u * 20.0;
        float q_rw = max(ringThick * 0.01, 0.01) * q_u * 1.5 * q_soft;
        q_col += ringColor.rgb * lf_ring(q_r, q_rr, q_rw) * 0.35 * ringBright * 0.01;
    }
    if (chromaOn > 0.5) {
        float q_rr = max(chromaRad * 0.01, 0.01) * q_u * 30.0;
        float q_rw = max(chromaThick * 0.01, 0.01) * q_u * 1.2 * q_soft;
        vec3 q_cr = vec3(0.0);
        for (int q_k = 0; q_k < 9; ++q_k) {
            float q_l = float(q_k) / 8.0;
            q_cr += q_spectrum(q_l) * lf_ring(q_r, q_rr * (1.0 + (q_l - 0.5) * chromaSpread * 0.002), q_rw);
        }
        q_col += q_cr / 9.0 * 2.2 * chromaBright * 0.01;
    }
    if (circOn > 0.5) {
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (float(q_i) >= circCount - 0.5) break;
            vec3 q_h = q_hash3(vec3(float(q_i), circSeed, 3.0));
            float q_k = 1.0 + (q_h.x * 2.0 - 1.0) * 1.35 * circSpread * 0.01;
            float q_rk = max(circSize * 0.01, 0.01) * q_u * 4.0 * mix(1.0 - circVar * 0.009, 1.0 + circVar * 0.02, q_h.y * q_h.y);
            vec2 q_gd = q_px - (q_lc + q_ax * q_k);
            vec3 q_gc = mix(circColor.rgb, 0.5 + 0.5 * cos(6.2831853 * (vec3(0.0, 0.33, 0.67) + q_h.z * 1.7)), circColVar * 0.01);
            vec3 q_g = vec3(0.0);
            for (int q_c = 0; q_c < 3; ++q_c) {
                float q_sd = length(q_gd) - q_rk * (1.0 + (float(q_c) - 1.0) * 0.03 * circDisp * 0.01);
                float q_ga = q_rk * 0.08 * (1.0 + circSoft * 0.05) + q_aa;
                q_g[q_c] = lf_fill(q_sd, q_ga) * (0.35 + 0.65 * smoothstep(-q_rk, 0.0, q_sd)) + exp(-q_sd * q_sd / (q_ga * q_ga * 4.0)) * 0.25;
            }
            q_col += q_gc * q_g * (0.07 + 0.1 * q_h.y) / (1.0 + q_rk / (q_u * 12.0)) * circBright * 0.01;
        }
    }
    if (polyOn > 0.5) {
        float q_sides = clamp(floor(polySides + 0.5), 3.0, 12.0);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (float(q_i) >= polyCount - 0.5) break;
            vec3 q_h = q_hash3(vec3(float(q_i), polySeed, 5.0));
            float q_k = 1.0 + (q_h.x * 2.0 - 1.0) * 1.35 * polySpread * 0.01;
            float q_rk = max(polySize * 0.01, 0.01) * q_u * 4.0 * mix(0.4, 1.6, q_h.y);
            vec2 q_gd = q_px - (q_lc + q_ax * q_k);
            vec3 q_g = vec3(0.0);
            for (int q_c = 0; q_c < 3; ++q_c) {
                float q_sd = lf_ngon(q_gd, q_rk * (1.0 + (float(q_c) - 1.0) * 0.035 * polyDisp * 0.01), q_sides, polyRot);
                float q_ga = q_rk * 0.06 * (1.0 + polySoft * 0.05) + q_aa;
                q_g[q_c] = lf_fill(q_sd, q_ga) * (0.4 + 0.6 * smoothstep(-q_rk, 0.0, q_sd)) + exp(-q_sd * q_sd / (q_ga * q_ga * 4.0)) * 0.3;
            }
            vec3 q_pc2 = mix(polyColor.rgb, 0.55 + 0.45 * cos(6.2831853 * (vec3(0.0, 0.33, 0.67) + q_h.z * 2.3)), 0.35);
            q_col += q_pc2 * q_g * (0.06 + 0.09 * q_h.z) * polyBright * 0.01;
        }
    }
    if (bandOn > 0.5) {
        vec2 q_bp = q_lc + q_ax * bandOffset * 0.01;
        float q_br = length(q_px - q_bp);
        float q_rr = max(bandSize * 0.01, 0.01) * q_u * 28.0;
        float q_rw = max(bandThick * 0.01, 0.01) * q_u * 3.0 * q_soft;
        float q_x = (q_br - q_rr) / q_rw;
        float q_m = smoothstep(1.2, 0.0, abs(q_x));
        vec3 q_sp = q_spectrum(clamp(q_x * 0.5 + 0.5, 0.0, 1.0));
        float q_arc = smoothstep(-0.2, 0.6, dot(normalize(q_px - q_bp + 1e-4), normalize(q_ax + 1e-4)));
        q_col += q_sp * q_m * q_arc * 0.5 * bandBright * 0.01;
    }
    if (edgeOn > 0.5) {
        vec2 q_lim = aurea.layer.xy;
        vec2 q_cp = clamp(q_lc, vec2(0.0), q_lim);
        float q_out = length(q_lc - q_cp);
        vec2 q_e = vec2(q_px.x < q_lim.x * 0.5 ? q_px.x : q_lim.x - q_px.x, q_px.y < q_lim.y * 0.5 ? q_px.y : q_lim.y - q_px.y);
        float q_ed = min(q_e.x, q_e.y);
        float q_near = exp(-length(q_px - q_cp) / (q_u * 30.0));
        q_col += flareColor.rgb * exp(-q_ed / max(edgeWidth * 0.01 * q_u * 6.0, 1.0)) * q_near * exp(-q_out / (q_u * 40.0)) * edgeInt * 0.01;
    }
    q_col *= flareColor.rgb * brightness * 0.01 * q_vis * max(q_fl, 0.0);
    vec3 q_out;
    if (inputLinear > 0.5) {
        q_out = int(flareBlend + 0.5) == 1 ? q_base.rgb + q_col - min(q_base.rgb, vec3(1.0)) * min(q_col, vec3(1.0)) : q_base.rgb + q_col;
    } else {
        vec3 q_be = cc_enc(q_base.rgb); vec3 q_fe = cc_enc(q_col);
        q_out = cc_dec(int(flareBlend + 0.5) == 1 ? q_be + q_fe - min(q_be, vec3(1.0)) * min(q_fe, vec3(1.0)) : q_be + q_fe);
    }
    float q_ga = clamp(max(q_col.r, max(q_col.g, q_col.b)), 0.0, 1.0);
    vec4 q_res = vec4(q_out, q_base.a + q_ga * (1.0 - q_base.a));
    return cx_mixo(q_res, q_base, mixOrig);
}
"""


def lens_flare():
    def el(on_id, label, default_on, ps):
        return [B(on_id, label, default_on)] + visall(ps, on_id, True)

    params = [B("inputLinear", "Input is Linear", False), E("flareBlend", "Blend", ["Add", "Screen"], 0),
              C("flareColor", "Color", "#FFFFFF"), F("brightness", "Brightness", 100, 0, 1000),
              PT("position", "Position", (0.72, 0.3)), PT("pivot", "Pivot", (0.5, 0.5)),
              F("flareScale", "Scale", 100, 0, 1000), F("flareAspect", "Aspect", 0, -100, 100),
              A("flareAngle", "Angle", 0), F("flareSoft", "Softness", 0, 0, 100),
              E("occSource", "Occlusion Source", ["None", "Source", "Occlusion Layer"], 0),
              vis(LI("occLayer", "Occlusion Layer"), "occSource", 2),
              E("occChannel", "Occlusion Channel", ["Alpha", "Luma"], 0), B("occInvert", "Invert Occlusion", False),
              F("occThr", "Occlusion Threshold", 50, 0, 100),
              F("flickerAmt", "Flicker Amount", 0, 0, 100), F("flickerSpeed", "Flicker Speed", 2, 0, 30),
              I("flickerSeed", "Flicker Seed", 1, 0, 9999)]
    params += el("edgeOn", "Edge Flare", False, [F("edgeInt", "Edge Flare Intensity", 60, 0, 400),
                                                  F("edgeWidth", "Edge Flare Width", 50, 0, 400)])
    params += [F("noiseAmt", "Noise Amount", 0, 0, 100), F("noiseScale", "Noise Scale", 100, 0, 1000),
               F("noiseSpeed", "Noise Speed", 0.5, 0, 20)]
    params += el("hsOn", "Hot Spot", True, [F("hsBright", "Hot Spot Brightness", 100, 0, 1000),
                                            F("hsSize", "Hot Spot Size", 100, 0, 1000), C("hsColor", "Hot Spot Color", "#FFFFFF")])
    params += el("discOn", "Disc", True, [F("discBright", "Disc Brightness", 60, 0, 1000),
                                          F("discSize", "Disc Size", 100, 0, 1000), C("discColor", "Disc Color", "#FFD9A6")])
    params += el("starOn", "Star", True, [F("starBright", "Star Brightness", 70, 0, 1000),
                                          F("starLen", "Star Length", 100, 0, 1000), I("starCount", "Star Count", 6, 2, 16),
                                          F("starThick", "Star Thickness", 100, 0, 1000), A("starAngle", "Star Angle", 15),
                                          C("starColor", "Star Color", "#FFF2E0")])
    params += el("spikeOn", "Random Spikes", True, [F("spikeBright", "Spikes Brightness", 50, 0, 1000),
                                                    F("spikeLen", "Spikes Length", 100, 0, 1000),
                                                    I("spikeCount", "Spikes Count", 24, 0, 48),
                                                    F("spikeThick", "Spikes Thickness", 100, 0, 1000),
                                                    I("spikeSeed", "Spikes Seed", 4, 0, 9999),
                                                    C("spikeColor", "Spikes Color", "#FFFFFF")])
    params += el("stripeOn", "Stripe", True, [F("stripeBright", "Stripe Brightness", 60, 0, 1000),
                                              F("stripeLen", "Stripe Length", 100, 0, 1000),
                                              F("stripeThick", "Stripe Thickness", 100, 0, 1000),
                                              A("stripeAngle", "Stripe Angle", 90), C("stripeColor", "Stripe Color", "#7FB2FF")])
    params += el("ringOn", "Ring", True, [F("ringBright", "Ring Brightness", 50, 0, 1000),
                                          F("ringRad", "Ring Radius", 100, 0, 1000), F("ringThick", "Ring Thickness", 100, 0, 1000),
                                          C("ringColor", "Ring Color", "#BFD8FF")])
    params += el("chromaOn", "Chroma Ring", True, [F("chromaBright", "Chroma Ring Brightness", 40, 0, 1000),
                                                   F("chromaRad", "Chroma Ring Radius", 100, 0, 1000),
                                                   F("chromaThick", "Chroma Ring Thickness", 100, 0, 1000),
                                                   F("chromaSpread", "Chroma Ring Spread", 60, 0, 400)])
    params += el("circOn", "Circles", True, [F("circBright", "Circles Brightness", 100, 0, 1000),
                                             I("circCount", "Circles Count", 8, 0, 24), F("circSize", "Circles Size", 100, 0, 1000),
                                             F("circVar", "Circles Size Variance", 60, 0, 100),
                                             F("circSpread", "Circles Spread", 100, 0, 200), I("circSeed", "Circles Seed", 7, 0, 9999),
                                             C("circColor", "Circles Color", "#9FD1FF"),
                                             F("circColVar", "Circles Color Variance", 60, 0, 100),
                                             F("circDisp", "Circles Dispersion", 100, 0, 400),
                                             F("circSoft", "Circles Softness", 20, 0, 100)])
    params += el("polyOn", "Polygons", True, [F("polyBright", "Polygons Brightness", 100, 0, 1000),
                                              I("polyCount", "Polygons Count", 6, 0, 24), F("polySize", "Polygons Size", 100, 0, 1000),
                                              I("polySides", "Polygons Sides", 6, 3, 12), A("polyRot", "Polygons Rotation", 10),
                                              F("polySpread", "Polygons Spread", 100, 0, 200), I("polySeed", "Polygons Seed", 3, 0, 9999),
                                              C("polyColor", "Polygons Color", "#FFC48A"),
                                              F("polyDisp", "Polygons Dispersion", 100, 0, 400),
                                              F("polySoft", "Polygons Softness", 10, 0, 100)])
    params += el("bandOn", "Chroma Bands", False, [F("bandBright", "Chroma Bands Brightness", 60, 0, 1000),
                                                   F("bandOffset", "Chroma Bands Offset", 180, -200, 400),
                                                   F("bandSize", "Chroma Bands Size", 100, 0, 1000),
                                                   F("bandThick", "Chroma Bands Thickness", 100, 0, 1000)])
    params += [mixo_param()]
    presets = [
        {"id": "prime-35", "name": "35mm Prime", "set": {}},
        {"id": "anamorphic", "name": "Anamorphic Blue", "set": {"stripeBright": 260, "stripeLen": 260, "stripeThick": 60,
                                                                "starOn": False, "polyOn": False, "circColor": "#6FA8FF",
                                                                "flareColor": "#CFE2FF"}},
        {"id": "bright-sun", "name": "Bright Sun", "set": {"hsSize": 260, "discBright": 140, "discSize": 220, "starCount": 10,
                                                           "starLen": 180, "spikeCount": 40, "flareColor": "#FFF0D6"}},
        {"id": "zoom-lens", "name": "Zoom Lens Ghosts", "set": {"circCount": 14, "polyCount": 12, "bandOn": True,
                                                                "polySides": 7, "circSpread": 140}},
        {"id": "subtle", "name": "Subtle", "set": {"brightness": 45, "starOn": False, "spikeOn": False, "stripeOn": False}},
    ]
    return fx("lens-flare", "CX Lens Flare", "BCC Lens Flare", "Lights",
              "Analytic multi-element lens flare built from element groups: hot spot, disc glow, star, random spikes, "
              "anamorphic stripe, ring, spectral chroma ring, circle and polygon ghosts along the optical axis with "
              "chromatic dispersion and colour variance, and chroma bands. Flare position, pivot, scale, aspect, angle "
              "and softness; occlusion by the source or a layer; flicker; edge flare; angular noise. Crisp at any size.",
              params, frag=LENS_FLARE, presets=presets)


# ================================================================ Lightning
LIGHTNING = SRC_FN + r"""
float lg_n1(float q_x, float q_s) {
    float q_i = floor(q_x); float q_f = q_x - q_i;
    float q_a = q_hash1(vec3(q_i, q_s, 1.0)) * 2.0 - 1.0; float q_b = q_hash1(vec3(q_i + 1.0, q_s, 1.0)) * 2.0 - 1.0;
    return mix(q_a, q_b, q_f * q_f * (3.0 - 2.0 * q_f));
}
float lg_fbm(float q_x, float q_s, int q_oct) {
    float q_r = 0.0; float q_a = 0.5; float q_f = 1.0;
    for (int q_k = 0; q_k < 9; ++q_k) { if (q_k >= q_oct) break; q_r += q_a * lg_n1(q_x * q_f, q_s + float(q_k) * 13.0); q_a *= 0.52; q_f *= 2.13; }
    return q_r;
}
// point on a bolt from a to b at t; free = 1 leaves the far end unpinned
vec2 lg_pt(vec2 q_a, vec2 q_b, float q_s, float q_wig, float q_amp, int q_oct, float q_t, float q_free, float q_ph) {
    vec2 q_ab = q_b - q_a; float q_len = length(q_ab); vec2 q_n = vec2(-q_ab.y, q_ab.x) / max(q_len, 1e-3);
    float q_env = mix(sin(3.14159265 * q_t), sin(1.5707963 * q_t), q_free);
    return q_a + q_ab * q_t + q_n * lg_fbm(q_t * q_wig + q_ph, q_s, q_oct) * q_amp * q_len * q_env;
}
float lg_bolt(vec2 q_p, vec2 q_a, vec2 q_b, float q_s, float q_wig, float q_amp, int q_oct, float q_free, float q_ph,
              float q_grow, int q_n, out float q_along) {
    float q_best = 1e9; q_along = 0.0;
    vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 56; ++q_i) {
        if (q_i > q_n) break;
        float q_t = float(q_i) / float(q_n);
        if (q_t > q_grow + 1.0 / float(q_n)) break;
        vec2 q_cur = lg_pt(q_a, q_b, q_s, q_wig, q_amp, q_oct, min(q_t, q_grow), q_free, q_ph);
        float q_h; float q_d = lt_seg(q_p, q_prev, q_cur, q_h);
        if (q_d < q_best) { q_best = q_d; q_along = (float(q_i - 1) + q_h) / float(q_n); }
        q_prev = q_cur;
    }
    return q_best;
}
float lg_obst(vec2 uv) {
    int q_t = int(obstType + 0.5);
    if (q_t == 0) return 0.0;
    vec4 q_c = obstLayer_connected ? texture(obstLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv);
    float q_v = q_t == 1 ? q_c.a : step(obstLumaThr * 0.01, lt_bright(aurea_unpremultiply(q_c), 0)) * q_c.a;
    return clamp(q_v * obstAmount * 0.01, 0.0, 1.0);
}
vec3 lg_shade(float q_d, float q_w, float q_al) {
    float q_aa = 0.75 / max(aurea.layer.z, 0.05);
    float q_tp = q_al < taperPct * 0.01 ? 1.0 : 1.0 - taperAmt * 0.01 * (q_al - taperPct * 0.01) / max(1.0 - taperPct * 0.01, 0.01);
    float q_ww = q_w * max(q_tp, 0.05);
    float q_core = 1.0 - smoothstep(q_ww * 0.5 - q_aa, q_ww * 0.5 + q_aa, q_d);
    float q_iw = max(innerWidth * q_tp, 0.5); float q_ow = max(outerWidth * q_tp, 0.5);
    float q_in = exp(-q_d * q_d / (2.0 * q_iw * q_iw));
    float q_ou = q_ow / (q_d + q_ow); q_ou = q_ou * q_ou * 0.6 + exp(-q_d / (q_ow * 2.0)) * 0.4;
    return boltColor.rgb * q_core * 1.8 + innerColor.rgb * q_in * innerOpacity * 0.01 * 1.2
         + outerColor.rgb * q_ou * outerOpacity * 0.01 * 0.8;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec2 q_S = aurea_layer_uv(srcPt) * aurea.layer.xy;
    vec2 q_D = aurea_layer_uv(dstPt) * aurea.layer.xy;
    int q_ty = int(boltType + 0.5);
    float q_time = aurea.time.x;
    float q_epoch = 0.0; float q_life = 1.0; float q_grow = 1.0;
    if (strikeOn > 0.5) {
        float q_per = 1.0 / max(motionSpeed, 0.01);
        float q_tt = q_time / q_per;
        q_epoch = floor(q_tt);
        float q_age = (q_tt - q_epoch) * q_per;
        float q_dur = max(strikeDur, 0.01);
        q_life = q_age < q_dur ? 1.0 - smoothstep(q_dur * 0.35, q_dur, q_age) : 0.0;
        q_grow = clamp(q_age / max(q_dur * 0.25, 0.005), 0.0, 1.0);
    }
    float q_ph = strikeOn > 0.5 ? 0.0 : q_time * motionSpeed * oscillation * 0.05;
    int q_oct = int(clamp(detail, 1.0, 9.0));
    int q_nb = int(clamp(boltCount + 0.5, 1.0, 8.0));
    int q_fl2 = int(forkLevels + 0.5);
    int q_pieces = q_ty == 3 ? 2 : (q_ty == 5 ? int(clamp(bounceCount + 0.5, 1.0, 8.0)) : 1);
    vec3 q_col = vec3(0.0);
    for (int q_b = 0; q_b < 8; ++q_b) {
        if (q_b >= q_nb) break;
        float q_s = seed * 3.17 + float(q_b) * 19.3 + q_epoch * 7.77;
        vec3 q_hj = q_hash3(vec3(float(q_b), seed + q_epoch, 41.0));
        float q_ja = q_hj.x * 6.2831853; float q_jr = sqrt(q_hj.y);
        vec2 q_A = q_S + vec2(cos(q_ja), sin(q_ja)) * q_jr * srcRadius;
        vec3 q_hk = q_hash3(vec3(float(q_b), seed + q_epoch, 43.0));
        vec2 q_B = q_D + vec2(cos(q_hk.x * 6.2831853), sin(q_hk.x * 6.2831853)) * sqrt(q_hk.y) * dstRadius;
        vec2 q_cur = q_A;
        vec2 q_dir = normalize(q_B - q_A + 1e-4);
        for (int q_pc = 0; q_pc < 8; ++q_pc) {
            if (q_pc >= q_pieces) break;
            vec2 q_a = q_A; vec2 q_e = q_B; float q_free = 0.0;
            if (q_ty == 1) { q_e = q_A + q_dir * max(bounceLen, 1.0); q_free = 1.0; }
            else if (q_ty == 2) { q_a = vec2(q_A.x + (q_hj.z - 0.5) * aurea.layer.x * 0.25, -aurea.layer.y * 0.02); q_e = q_A; }
            else if (q_ty == 3) { vec2 q_m = mix(q_A, q_B, 0.5) + vec2(q_hk.z - 0.5, q_hj.z - 0.5) * length(q_B - q_A) * 0.1;
                                  q_a = q_pc == 0 ? q_A : q_B; q_e = q_m; }
            else if (q_ty == 4) { q_a = vec2(q_A.x, -aurea.layer.y * 0.02); q_e = vec2(q_A.x + (q_hk.z - 0.5) * aurea.layer.x * 0.2, aurea.layer.y * 1.02); }
            else if (q_ty == 5) {
                vec3 q_hb = q_hash3(vec3(float(q_pc), q_s, 47.0));
                vec2 q_nd = cc_rot(q_dir, (q_hb.x - 0.5) * 2.1);
                q_a = q_cur; q_e = q_cur + q_nd * max(bounceLen, 1.0) * mix(0.6, 1.0, q_hb.y);
                q_cur = q_e; q_dir = normalize(mix(q_nd, normalize(q_B - q_cur + 1e-4), 0.5) + 1e-4);
            }
            float q_amp = wigglyAmt * 0.004;
            float q_wig = max(wiggliness, 0.1) * 0.06;
            float q_len = length(q_e - q_a);
            float q_reach = q_amp * q_len * 1.3 + outerWidth * 5.0 + width * 3.0 + forkLen * 0.01 * q_len * float(q_fl2 > 0);
            float q_h0; float q_dl = lt_seg(q_p, q_a, q_e, q_h0);
            if (q_dl > q_reach) continue;
            float q_al;
            float q_d = lg_bolt(q_p, q_a, q_e, q_s + float(q_pc) * 5.1, q_wig, q_amp, q_oct, q_free, q_ph, q_grow, 48, q_al);
            q_col += lg_shade(q_d, width, q_al);
            if (q_fl2 <= 0) continue;
            int q_nf = int(clamp(forkDensity * 0.08, 0.0, 8.0) + 0.5);
            for (int q_f = 0; q_f < 8; ++q_f) {
                if (q_f >= q_nf) break;
                vec3 q_h = q_hash3(vec3(q_s * 7.0 + float(q_pc), float(q_f), 9.0));
                float q_t0 = mix(0.1, 0.85, q_h.x);
                if (q_t0 > q_grow) continue;
                vec2 q_o = lg_pt(q_a, q_e, q_s + float(q_pc) * 5.1, q_wig, q_amp, q_oct, q_t0, q_free, q_ph);
                float q_fa = (q_h.y > 0.5 ? 1.0 : -1.0) * forkAngle * mix(0.5, 1.0, q_h.z);
                vec2 q_fd = cc_rot(normalize(q_e - q_a + 1e-4), q_fa);
                float q_fl = q_len * forkLen * 0.01 * mix(0.4, 1.0, q_h.z) * (1.0 - q_t0 * 0.5);
                vec2 q_fe = q_o + q_fd * q_fl;
                float q_hh; float q_bb = lt_seg(q_p, q_o, q_fe, q_hh);
                if (q_bb > forkWigAmt * 0.004 * q_fl * 1.3 + outerWidth * 4.0 + q_fl * 0.3 * float(q_fl2 > 1)) continue;
                float q_fgrow = clamp((q_grow - q_t0) / 0.25, 0.0, 1.0);
                float q_ba;
                float q_fs = q_s + float(q_f) * 3.3 + 50.0;
                float q_db = lg_bolt(q_p, q_o, q_fe, q_fs, max(forkWig, 0.1) * 0.06, forkWigAmt * 0.004, q_oct, 1.0, q_ph, q_fgrow, 24, q_ba);
                q_col += lg_shade(q_db, width * forkWidth * 0.01 * (1.0 - q_ba * 0.7), q_ba) * (1.0 - q_ba * 0.6) * 0.85;
                if (q_fl2 > 1) {
                    for (int q_g = 0; q_g < 2; ++q_g) {
                        vec3 q_h2 = q_hash3(vec3(q_fs, float(q_g), 13.0));
                        float q_t1 = mix(0.2, 0.8, q_h2.x);
                        vec2 q_o2 = lg_pt(q_o, q_fe, q_fs, max(forkWig, 0.1) * 0.06, forkWigAmt * 0.004, q_oct, q_t1, 1.0, q_ph);
                        vec2 q_fd2 = cc_rot(q_fd, (q_h2.y > 0.5 ? 1.0 : -1.0) * forkAngle * 0.8);
                        vec2 q_fe2 = q_o2 + q_fd2 * q_fl * 0.45 * mix(0.5, 1.0, q_h2.z);
                        float q_h3; if (lt_seg(q_p, q_o2, q_fe2, q_h3) > q_fl * 0.2 + outerWidth * 3.0) continue;
                        float q_b2;
                        float q_d2 = lg_bolt(q_p, q_o2, q_fe2, q_fs + 31.0 + float(q_g), max(forkWig, 0.1) * 0.06, forkWigAmt * 0.004, q_oct, 1.0, q_ph,
                                             clamp((q_fgrow - q_t1) / 0.3, 0.0, 1.0), 16, q_b2);
                        q_col += lg_shade(q_d2, width * forkWidth * 0.006 * (1.0 - q_b2 * 0.7), q_b2) * (1.0 - q_b2 * 0.7) * 0.6;
                    }
                }
            }
        }
    }
    float q_fs = flashSpeed * q_time;
    float q_flash = 1.0 + flashAmt * 0.01 * (q_noise(vec3(q_fs * 3.0, seed, 1.0)) * 0.6 + (q_hash1(vec3(floor(q_fs * 10.0), seed, 3.0)) - 0.5));
    q_col *= q_life * max(q_flash, 0.0) * (1.0 - lg_obst(uv));
    if (useSrcAlpha > 0.5) q_col *= q_base.a;
    vec4 q_r = cx_applym(q_base, cx_light(q_col), applyMode, applyMix * 0.01);
    return cx_mixo(q_r, q_base, mixOrig);
}
"""


def lightning():
    params = [E("boltType", "Lightning Type", ["Source to Dest", "Direction", "Strike", "Two Way Strike", "Vertical",
                                                "Bouncing"], 0),
              I("boltCount", "Lightning Number", 1, 1, 8), I("seed", "Random Seed", 3, 0, 9999),
              PT("srcPt", "Source XY", (0.22, 0.12)), F("srcRadius", "Source Radius", 0, 0, 1000),
              PT("dstPt", "Dest XY", (0.66, 0.84)), F("dstRadius", "Dest Radius", 0, 0, 1000),
              F("bounceLen", "Bouncing Length", 250, 1, 4000), I("bounceCount", "Bouncing Count", 4, 1, 8),
              F("width", "Width", 3, 0, 60), C("boltColor", "Color", "#FFFFFF"),
              F("flashSpeed", "Flash Speed", 4, 0, 60), F("flashAmt", "Flash Amount", 40, 0, 100),
              F("wiggliness", "Core Wiggliness", 100, 0, 400), F("wigglyAmt", "Core Wiggly Amount", 45, 0, 200),
              F("detail", "Detail", 7, 1, 9), F("taperPct", "Taper Percent", 30, 0, 100),
              F("taperAmt", "Taper Amount", 60, 0, 100),
              F("oscillation", "Oscillation", 30, 0, 200), F("motionSpeed", "Speed", 3, 0, 60),
              B("strikeOn", "Strike On", True), vis(F("strikeDur", "Duration", 0.25, 0.01, 5), "strikeOn", True),
              I("forkLevels", "Fork Max Level", 1, 0, 2), F("forkLen", "Fork Max Length", 40, 0, 100),
              F("forkWidth", "Fork Max Width", 60, 0, 100), F("forkDensity", "Fork Density", 40, 0, 100),
              A("forkAngle", "Fork Angle", 35, 0, 180), F("forkWig", "Fork Wiggliness", 120, 0, 400),
              F("forkWigAmt", "Fork Wiggly Amount", 40, 0, 200),
              F("innerWidth", "Inner Glow Width", 6, 0, 200), C("innerColor", "Inner Glow Color", "#B8C8FF"),
              F("innerOpacity", "Inner Glow Opacity", 80, 0, 200),
              F("outerWidth", "Outer Glow Width", 26, 0, 600), C("outerColor", "Outer Glow Color", "#4A64FF"),
              F("outerOpacity", "Outer Glow Opacity", 60, 0, 200),
              E("obstType", "Obstacle Type", ["None", "Alpha", "Luma"], 0),
              F("obstAmount", "Obstacle Amount", 100, 0, 100),
              vis(F("obstLumaThr", "Obstacle Luma Threshold", 50, 0, 100), "obstType", 2),
              LI("obstLayer", "Obstacle Layer"), mixo_param()]
    params += apply_params(default="Add", src_alpha=True)
    presets = [{"id": "storm", "name": "Storm Strike", "set": {"boltType": 2, "boltCount": 2, "forkLevels": 2,
                                                               "forkDensity": 70, "motionSpeed": 1.5}},
               {"id": "tesla", "name": "Tesla Arc", "set": {"strikeOn": False, "wiggliness": 220, "wigglyAmt": 30,
                                                            "oscillation": 120, "outerColor": "#9A4AFF", "boltCount": 3,
                                                            "srcRadius": 10, "dstRadius": 30}},
               {"id": "bouncing", "name": "Bouncing Energy", "set": {"boltType": 5, "bounceCount": 6, "bounceLen": 160,
                                                                     "strikeOn": False, "oscillation": 80}},
               {"id": "red-bolt", "name": "Red Bolt", "set": {"outerColor": "#FF2A2A", "innerColor": "#FFB0A0"}}]
    return fx("lightning", "CX Lightning", "BCC Lightning", "Lights",
              "Procedural lightning: six bolt types (source to destination, direction, strike, two-way strike, "
              "vertical, bouncing), several bolts with jittered end points, strikes that grow and fade or a "
              "continuously oscillating arc, two levels of forks, taper, anti-aliased core with inner and outer glow, "
              "flash, alpha or luma obstacles and the full apply-mode set.",
              params, frag=LIGHTNING, presets=presets)


# ================================================================ Laser Beam
def laser_light(k, d):
    p = f"l{k}"
    on = B(f"{p}On", f"Light {k} On", d["on"])
    rest = [C(f"{p}Color", f"Light {k} Color", d["color"]), F(f"{p}Int", f"Light {k} Intensity", 100, 0, 1000),
            PT(f"{p}Pos", f"Light {k} Position XY", d["pos"]), F(f"{p}Z", f"Light {k} Position Z", d["z"], -5000, 5000),
            PT(f"{p}Tgt", f"Light {k} Target XY", d["tgt"]), F(f"{p}TZ", f"Light {k} Target Z", d["tz"], -5000, 5000),
            F(f"{p}SW", f"Light {k} Start Width", d["sw"], 0, 200), F(f"{p}EW", f"Light {k} End Width", d["ew"], 0, 200),
            F(f"{p}Glow", f"Light {k} Outside Glow Amount", 100, 0, 1000),
            F(f"{p}Len", f"Light {k} Length", 100, 0, 100), B(f"{p}Strobe", f"Light {k} Strobe On", False)]
    return [on] + visall(rest, f"{p}On", True)


LASER_DEF = [dict(on=True, color="#FF2626", pos=(0.08, 0.86), z=0, tgt=(0.86, 0.22), tz=0, sw=3, ew=6),
             dict(on=False, color="#25FF5A", pos=(0.5, 0.95), z=-200, tgt=(0.3, 0.1), tz=600, sw=3, ew=3),
             dict(on=False, color="#2A7BFF", pos=(0.92, 0.9), z=-200, tgt=(0.62, 0.05), tz=900, sw=3, ew=3)]


def laser_glsl(k):
    p = f"l{k}"
    return f"""
    if ({p}On > 0.5) {{
        vec3 q_a = vec3(aurea_layer_uv({p}Pos) * aurea.layer.xy, {p}Z);
        vec3 q_b = vec3(aurea_layer_uv({p}Tgt) * aurea.layer.xy, {p}TZ);
        q_b = mix(q_a, q_b, clamp({p}Len * 0.01, 0.0, 1.0));
        float q_st = ({p}Strobe > 0.5 && strobeOn > 0.5) ? lb_strobe({k}.0) : 1.0;
        q_col += lb_beam(q_p, q_a, q_b, {p}SW, {p}EW, {p}Glow * 0.01, {p}Color.rgb * {p}Int * 0.01 * q_st);
    }}"""


LASER_HEAD = SRC_FN + r"""
bool lb_scene() {
#ifdef AUREA_SCENE3D
    return int(cameraMode + 0.5) == 1 && aurea_layer_valid(aeCamera);
#else
    return false;
#endif
}
// world (layer px, z away) -> layer px on screen, perspective scale
vec3 lb_proj(vec3 q_w) {
#ifdef AUREA_SCENE3D
    if (lb_scene()) {
        vec2 q_c0 = aurea_comp_px(vec2(0.0));
        mat2 q_J = mat2(aurea_comp_px(vec2(1.0, 0.0)) - q_c0, aurea_comp_px(vec2(0.0, 1.0)) - q_c0);
        mat2 q_Jl = q_J * mat2(1.0 / aurea.region.z, 0.0, 0.0, 1.0 / aurea.region.w);
        float q_s = sqrt(abs(determinant(q_Jl)));
        vec3 q_wc = vec3(q_c0 + q_J * aurea_uv_from_layer(q_w.xy / aurea.layer.xy), q_w.z * q_s);
        vec3 q_cp = aurea_world_to_comp(q_wc);
        if (q_cp.z < 1.0) return vec3(-1e5, -1e5, 0.0);
        return vec3(cc_lp(inverse(q_J) * (q_cp.xy - q_c0)), aurea.lens.w / q_cp.z / max(q_s, 1e-4) * q_s);
    }
#endif
    float q_f = aurea.layer.y * 1.4;
    float q_z = max(q_f + q_w.z, q_f * 0.02);
    vec2 q_c = aurea.layer.xy * 0.5;
    return vec3(q_c + (q_w.xy - q_c) * q_f / q_z, q_f / q_z);
}
float lb_strobe(float q_k) {
    float q_t = aurea.time.x * strobeSpeed + q_k * 0.37 * strobeRandom * 0.01;
    float q_r = q_hash1(vec3(floor(q_t * 2.0), strobeSeed, q_k));
    float q_on = step(0.5 - strobeRandom * 0.004, fract(q_t + q_r * strobeRandom * 0.01));
    return mix(1.0, q_on, strobeAmt * 0.01);
}
vec3 lb_beam(vec2 q_p, vec3 q_a, vec3 q_b, float q_sw, float q_ew, float q_gl, vec3 q_c) {
    vec3 q_pa = lb_proj(q_a); vec3 q_pb = lb_proj(q_b);
    if (q_pa.z <= 0.0 || q_pb.z <= 0.0) return vec3(0.0);
    float q_h; float q_d = lt_seg(q_p, q_pa.xy, q_pb.xy, q_h);
    float q_sc = mix(q_pa.z, q_pb.z, q_h);
    float q_w = max(mix(q_sw, q_ew, q_h) * q_sc, 0.3);
    float q_aa = 0.6 / max(aurea.layer.z, 0.05);
    float q_core = exp(-q_d * q_d / (q_w * q_w * 0.18 + q_aa * q_aa));
    float q_gw = q_w * 2.5 * max(q_gl, 0.0) + 0.5;
    float q_glow = exp(-q_d * q_d / (q_gw * q_gw)) * 0.55 + q_gw / (q_d + q_gw) * 0.25 * exp(-q_d / (q_gw * 8.0));
    float q_end = exp(-pow(length(q_p - q_pb.xy) / (q_gw * 1.4), 2.0)) * 0.8 + exp(-pow(length(q_p - q_pa.xy) / (q_gw * 1.2), 2.0)) * 0.5;
    vec3 q_hot = mix(q_c, vec3(1.0), 0.75);
    return q_hot * q_core * 1.6 + q_c * (q_glow * max(q_gl, 0.0) + q_end * q_gl);
}
"""


def laser_beam():
    lights = "".join(laser_glsl(k) for k in range(1, 4))
    frag = LASER_HEAD + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec3 q_col = vec3(0.0);
    {lights}
    if (useTarget > 0.5 && targetMap_connected) q_col *= 1.0 - texture(targetMap, aurea_layer_uv(uv)).a;
    if (useSrcAlpha > 0.5) q_col *= q_base.a;
    vec4 q_bs = compOnSource > 0.5 ? q_base : vec4(0.0);
    vec4 q_r = cx_applym(q_bs, cx_light(q_col), applyMode, applyMix * 0.01);
    return q_r;
}}"""
    params = [B("compOnSource", "Composite on Source", True)] + apply_params(default="Add", src_alpha=True)
    params += [E("cameraMode", "Camera", ["Built-In", "Comp"], 0),
               vis(LY("aeCamera", "Comp Camera", ("camera",)), "cameraMode", 1),
               B("strobeOn", "Light Strobe On", False)]
    params += visall([F("strobeAmt", "Strobe Amount", 100, 0, 100), F("strobeSpeed", "Strobe Speed", 6, 0, 60),
                      F("strobeRandom", "Strobe Random", 50, 0, 100), I("strobeSeed", "Strobe Seed", 1, 0, 9999)],
                     "strobeOn", True)
    for k in range(1, 4):
        params += laser_light(k, LASER_DEF[k - 1])
    params += [B("useTarget", "Use Target Layer", False), vis(LI("targetMap", "Target Layer Map"), "useTarget", True)]
    presets = [{"id": "rgb-show", "name": "RGB Show", "set": {"l2On": True, "l3On": True, "strobeOn": True, "l2Strobe": True,
                                                              "l3Strobe": True}},
               {"id": "sniper", "name": "Thin Sight", "set": {"l1SW": 1, "l1EW": 1, "l1Glow": 60}},
               {"id": "blaster", "name": "Fat Blaster", "set": {"l1SW": 10, "l1EW": 18, "l1Glow": 220, "l1Len": 60}}]
    return fx("laser-beam", "CX Laser Beam", "BCC Laser Beam", "Lights",
              "Up to three 3D laser beams, each with colour, intensity, XYZ position and target, start and end width, "
              "outside glow, length and strobe, seen through a built-in perspective camera or the composition camera "
              "(3D). White-hot anti-aliased core, gaussian plus long-tail glow, source and impact flares, strobe and a "
              "target layer that hides the beams.",
              params, frag=frag, kind="shader3d", presets=presets)


# ================================================================ Rays family
LOOKS = ["Default", "Custom", "Extended 1", "Extended 2", "Extended Bloom", "Extend and Contract", "Tight",
         "Tight and Extend", "Tight Bloom"]
LIGHT_FROM = ["Luma", "Red", "Green", "Blue", "Luma Inverse", "Unmultiplied Luma", "Alpha", "Luma Cartoon Edges",
              "Alpha Cartoon Edges", "Luma Edges", "Alpha Edges"]
COLOR_MODE = ["Colorize", "Image", "Light Matte", "Inverse Light Matte", "Alpha", "View Source"]
COLOR_PRESETS = ["Custom Gradient", "Sunlight", "Fire", "Ice", "Gold", "Neon", "Sunset", "Mono"]
TEXTURES = ["Off", "Strings", "Contracted Strings", "Shimmer", "Shimmer and Strings", "Shimmer and Contracted Strings"]

RAYS_FN = SRC_FN + r"""
float ry_chan(vec4 q_c) {
    vec4 q_s = aurea_unpremultiply(q_c);
    int q_lf = int(lightFrom + 0.5);
    vec3 q_e = q_tosrgb(min(q_s.rgb, vec3(64.0)));
    float q_l = dot(q_e, vec3(0.2126, 0.7152, 0.0722));
    if (q_lf == 1) return q_e.r * q_c.a;
    if (q_lf == 2) return q_e.g * q_c.a;
    if (q_lf == 3) return q_e.b * q_c.a;
    if (q_lf == 4) return (1.0 - clamp(q_l, 0.0, 1.0)) * q_c.a;
    if (q_lf == 5) return q_l;
    if (q_lf == 6 || q_lf == 8 || q_lf == 10) return q_c.a;
    return q_l * q_c.a;
}
float ry_edge(vec2 uv) {
    float q_r = 1.0 + smoothDetails * 0.08;
    vec2 q_o = aurea_px_to_uv(vec2(q_r));
    float q_l = ry_chan(texture(aurea_source, uv - vec2(q_o.x, 0.0))); float q_rr = ry_chan(texture(aurea_source, uv + vec2(q_o.x, 0.0)));
    float q_u = ry_chan(texture(aurea_source, uv - vec2(0.0, q_o.y))); float q_d = ry_chan(texture(aurea_source, uv + vec2(0.0, q_o.y)));
    float q_g = length(vec2(q_rr - q_l, q_d - q_u)) * 0.5;
    int q_lf = int(lightFrom + 0.5);
    if (q_lf == 7 || q_lf == 8) {
        float q_k = smoothstep(cartoonThr * 0.01 - 0.05, cartoonThr * 0.01 + 0.05, q_g * 4.0);
        return clamp(q_k * edgeThick * 0.02, 0.0, 4.0);
    }
    return max(q_g * 4.0 - edgeFloor * 0.01, 0.0) * edgeThick * 0.02;
}
vec3 ry_preset(int q_p, float q_t) {
    q_t = clamp(q_t, 0.0, 1.0);
    if (q_p == 1) return mix(mix(vec3(0.55, 0.2, 0.02), vec3(1.0, 0.72, 0.3), smoothstep(0.0, 0.5, q_t)), vec3(1.0, 0.97, 0.88), smoothstep(0.5, 1.0, q_t));
    if (q_p == 2) return pr_bb(mix(900.0, 3600.0, q_t)) * mix(0.4, 1.4, q_t);
    if (q_p == 3) return mix(mix(vec3(0.02, 0.08, 0.35), vec3(0.2, 0.65, 1.0), smoothstep(0.0, 0.6, q_t)), vec3(0.92, 0.98, 1.0), smoothstep(0.6, 1.0, q_t));
    if (q_p == 4) return mix(mix(vec3(0.35, 0.18, 0.02), vec3(1.0, 0.76, 0.25), smoothstep(0.0, 0.6, q_t)), vec3(1.0, 0.96, 0.75), smoothstep(0.6, 1.0, q_t));
    if (q_p == 5) return mix(mix(vec3(0.25, 0.0, 0.5), vec3(1.0, 0.15, 0.75), smoothstep(0.0, 0.5, q_t)), vec3(0.3, 1.0, 1.0), smoothstep(0.5, 1.0, q_t));
    if (q_p == 6) return mix(mix(vec3(0.3, 0.02, 0.25), vec3(1.0, 0.35, 0.12), smoothstep(0.0, 0.55, q_t)), vec3(1.0, 0.88, 0.45), smoothstep(0.55, 1.0, q_t));
    if (q_p == 7) return vec3(q_t);
    return rayGradient(q_t).rgb;
}
// Look presets: x extend (0..1), y contract (0..1), z holdout (px fraction), w bloom
vec4 ry_look() {
    int q_l = int(look + 0.5);
    if (q_l == 1) return vec4(extendRays * 0.01, contractRays * 0.01, holdout, 0.0);
    if (q_l == 2) return vec4(0.35, 0.0, 0.0, 0.0);
    if (q_l == 3) return vec4(0.65, 0.0, 0.0, 0.0);
    if (q_l == 4) return vec4(0.45, 0.0, 0.0, 1.0);
    if (q_l == 5) return vec4(0.6, 0.45, 0.0, 0.0);
    if (q_l == 6) return vec4(0.0, 0.55, 0.0, 0.0);
    if (q_l == 7) return vec4(0.4, 0.5, 0.0, 0.0);
    if (q_l == 8) return vec4(0.0, 0.5, 0.0, 1.0);
    return vec4(DEF_EXT, DEF_CON, 0.0, 0.0);
}
float ry_circ(float q_a, float q_f, float q_s) { return q_noise01(vec3(cos(q_a) * q_f, sin(q_a) * q_f, q_s)); }
"""


def rays_effect(kind, name, orig, desc, extra_params, src_extra, defaults, presets, tex_default):
    d = dict(intensity=100, length=60, ext=0.15, con=0.1, thr=20)
    d.update(defaults)
    fn = RAYS_FN.replace("DEF_EXT", f"{d['ext']:.3f}").replace("DEF_CON", f"{d['con']:.3f}")
    g = G()
    ex = fn + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_lc = aurea_layer_uv(lightSource) * aurea.layer.xy;
    vec2 q_lp0 = cc_lp(uv);
    float q_ex = max(expandSrc * 0.01, 0.01);
    vec2 q_lp = q_lc + (q_lp0 - q_lc) / q_ex;
    vec2 q_su = cc_pu(q_lp);
    vec4 q_c = q_down(aurea_source, q_su);
    if (int(rayStyle + 0.5) == 1) {{ vec2 q_fo = aurea_px_to_uv(vec2(3.0)); q_c = 0.2 * (q_c + q_down(aurea_source, q_su + q_fo) + q_down(aurea_source, q_su - q_fo) + q_down(aurea_source, q_su + vec2(q_fo.x, -q_fo.y)) + q_down(aurea_source, q_su - vec2(q_fo.x, -q_fo.y))); }}
    int q_lf = int(lightFrom + 0.5);
    float q_v = q_lf >= 7 ? ry_edge(q_su) : ry_chan(q_c);
    if (q_lf >= 7 && edgeBloom > 0.5) {{
        float q_acc = q_v;
        for (int q_k = 0; q_k < 8; ++q_k) {{ float q_a = float(q_k) * 0.785398; q_acc += ry_edge(q_su + aurea_px_to_uv(vec2(cos(q_a), sin(q_a)) * edgeBloom * 0.15)); }}
        q_v = q_acc / 9.0;
    }}
    q_v = max(q_v - srcThr * 0.01, 0.0) / max(1.0 - srcThr * 0.01, 0.05);
    vec3 q_col = vec3(q_v);
    if (int(colorMode + 0.5) == 1) q_col = (colorLayer_connected ? texture(colorLayer, aurea_layer_uv(q_su)).rgb : aurea_unpremultiply(q_c).rgb) * q_v;
    vec2 q_rel = q_lp0 - q_lc;
    float q_r = length(q_rel);
    float q_an = atan(q_rel.x, -q_rel.y);
    {src_extra}
    vec4 q_lk = ry_look();
    float q_ho = q_lk.z * aurea.layer.y * 0.01;
    if (q_ho > 0.0) q_col *= smoothstep(q_ho * 0.85, q_ho * 1.15, q_r);
    int q_tx = int(rayTexture + 0.5);
    if (q_tx == 3 || q_tx == 4 || q_tx == 5) {{
        float q_sh = ry_circ(q_an + shimmerRotate, shimmerDetail * 0.4, shimmerSeed * 1.7 + aurea.time.x * shimmerMorph * 0.1);
        q_col *= mix(1.0, pow(q_sh, 1.6) * 2.4, clamp(shimmerInt * 0.01 * texInt * 0.01, 0.0, 1.0));
    }}
    if (q_tx == 1 || q_tx == 2 || q_tx == 4 || q_tx == 5) {{
        float q_f = (q_tx == 2 || q_tx == 5) ? 60.0 : 22.0;
        float q_st = ry_circ(q_an, q_f, stringSeed * 2.3 + aurea.time.x * stringMorph * 0.1) * 0.65
                   + ry_circ(q_an, q_f * 3.1, stringSeed * 5.1 + 7.0 + aurea.time.x * stringMorph * 0.17) * 0.35;
        float q_k = mix(6.0, 1.2, clamp(stringSoft * 0.01, 0.0, 1.0));
        q_col *= mix(1.0, pow(q_st, q_k) * (1.0 + q_k * 0.6), clamp(stringiness * 0.01 * texInt * 0.01, 0.0, 1.0));
    }}
    return vec4(q_col * pow(q_ex, -0.5), 0.0);
}}"""
    g.add(ex, "rx", 0.5)
    amount = "(1.0 - exp(-rayLength * 0.012 * (1.0 + ry_look().x * 1.6)))"
    decay = "(1.5 + ry_look().y * 5.0 - ry_look().x * 0.9)"
    out = radial_chain(g, "rz", "rx", "lightSource", f"clamp({amount}, 0.0, 0.985)", "zoom", 0.5, decay,
                       prelude=fn)
    final = fn + f"""
vec4 ry_light(vec2 uv) {{ return q_up({out}, uv); }}
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec3 q_l = ry_light(uv).rgb;
    int q_rf = int(reduceFlicker + 0.5);
    if (q_rf > 0) {{
        vec2 q_o = vec2(0.0, aurea_px_to_uv(vec2(1.0)).y);
        vec3 q_w = q_rf == 1 ? vec3(1.0, 2.0, 1.0) : (q_rf == 2 ? vec3(2.0, 3.0, 2.0) : vec3(1.0));
        q_l = (ry_light(uv - q_o).rgb * q_w.x + q_l * q_w.y + ry_light(uv + q_o).rgb * q_w.z) / (q_w.x + q_w.y + q_w.z);
    }}
    vec4 q_lk = ry_look();
    q_l *= intensity * 0.01 * 1.6;
    if (q_lk.w > 0.5) q_l += q_l * q_l * 0.6;
    q_l = max(q_l - lightThr * 0.01, 0.0);
    int q_cm = int(colorMode + 0.5);
    float q_v = aurea_luma(q_l);
    if (q_cm == 0) q_l = ry_preset(int(colorPreset + 0.5), 1.0 - exp(-q_v * 1.3)) * q_v * 1.4;
    if (q_cm == 5) {{ float q_s = ry_chan(q_base); return vec4(vec3(q_s), 1.0); }}
    if (q_cm == 2) return cx_mixo(vec4(vec3(clamp(q_v, 0.0, 1.0)), 1.0), q_base, mixOrig);
    if (q_cm == 3) return cx_mixo(vec4(vec3(1.0 - clamp(q_v, 0.0, 1.0)), 1.0), q_base, mixOrig);
    if (q_cm == 4) {{ float q_a = clamp(q_v, 0.0, 1.0); return cx_mixo(vec4(aurea_unpremultiply(q_base).rgb * q_a, q_a), q_base, mixOrig); }}
    q_l *= lightOpacity * 0.01;
    vec4 q_src = q_base * sourceOpacity * 0.01;
    vec4 q_r = cx_applym(q_src, cx_light(q_l), applyMode, 1.0);
    return cx_mixo(q_r, q_base, mixOrig);
}}"""
    params = [PT("lightSource", "Light Source", defaults.get("center", (0.68, 0.3))),
              F("intensity", "Intensity", d["intensity"], 0, 1000), F("rayLength", "Ray Length", d["length"], 0, 400),
              E("rayStyle", "Ray Style", ["Detailed", "Fat"], 0), E("look", "Look", LOOKS, 0)]
    params += visall([F("extendRays", "Extend Rays", d["ext"] * 100, 0, 100),
                      F("contractRays", "Contract Rays", d["con"] * 100, 0, 100),
                      F("holdout", "Holdout Radius", 0, -50, 100)], "look", 1)
    params += [E("colorMode", "Color", COLOR_MODE, d.get("color", 0)),
               LI("colorLayer", "Color Source Layer"),
               E("colorPreset", "Color Preset", COLOR_PRESETS, d.get("preset", 1)),
               vis(GR("rayGradient", "Gradient"), "colorPreset", 0),
               E("applyMode", "Apply Mode", list(AM), AM["Add"]),
               F("srcThr", "Source Threshold", d["thr"], 0, 100), F("lightThr", "Light Threshold", 0, 0, 100),
               F("sourceOpacity", "Source Opacity", 100, 0, 100), F("lightOpacity", "Light Opacity", 100, 0, 400),
               E("reduceFlicker", "Reduce Flicker", ["Off", "1-2-1", "2-3-2", "1-1-1"], 0), mixo_param(),
               E("lightFrom", "Light From", LIGHT_FROM, d.get("lightFrom", 0)),
               F("edgeThick", "Thickness/Intensity", 50, 0, 200), F("cartoonThr", "Cartoon Threshold", 30, 0, 100),
               F("edgeFloor", "Edge Floor", 10, 0, 100), F("smoothDetails", "Smooth Details", 10, 0, 100),
               F("edgeBloom", "Edge Bloom", 0, 0, 100),
               E("rayTexture", "Texture", TEXTURES, tex_default), F("texInt", "Texture Intensity", 100, 0, 100),
               F("stringiness", "Stringiness", 70, 0, 100), F("stringSoft", "String Softness", 40, 0, 100),
               I("stringSeed", "String Seed", 1, 0, 9999), F("stringMorph", "String Morph Rate", 2, 0, 50),
               F("shimmerInt", "Shimmer Intensity", 60, 0, 100), F("shimmerDetail", "Shimmer Detail", 30, 1, 200),
               A("shimmerRotate", "Shimmer Rotate", 0), I("shimmerSeed", "Shimmer Seed", 1, 0, 9999),
               F("shimmerMorph", "Shimmer Morph Rate", 2, 0, 50), F("expandSrc", "Expand Source %", 100, 10, 400)]
    params += extra_params
    return fx(f"rays-{kind}", name, orig, "Lights", desc, params, passes=g.final(final, [out]), margin=128,
              presets=presets)


def rays():
    streaky = rays_effect(
        "streaky", "CX Rays Streaky", "BCC Rays Streaky",
        "Volumetric light rays from a light source, broken into fine strings: Light From any of eleven channels "
        "including edge and cartoon-edge detection, nine Look presets or custom extend / contract / holdout, Strings "
        "and Shimmer textures, colorize gradients or image colour, composite thresholds and opacities, and a "
        "geometric zoom kernel that stays smooth at any ray length.",
        [], "", dict(length=70, ext=0.2, con=0.05, thr=55), [
            {"id": "sun-shafts", "name": "Sun Shafts", "set": {"colorPreset": 1, "rayLength": 110, "intensity": 130}},
            {"id": "edge-rays", "name": "Edge Rays", "set": {"lightFrom": 9, "colorPreset": 3, "rayLength": 90}},
            {"id": "image-rays", "name": "Image Colour Rays", "set": {"colorMode": 1, "rayTexture": 2}},
            {"id": "tight-gold", "name": "Tight Gold", "set": {"look": 6, "colorPreset": 4}}], 1)
    puffy = rays_effect(
        "puffy", "CX Rays Puffy", "BCC Rays Puffy",
        "Soft, puffy volumetric rays: the light source is modulated by drifting fractal clouds before the zoom "
        "accumulation, with the full Rays control set (Light From, Look, texture, colorize, composite).",
        [F("puffScale", "Puff Scale", 120, 10, 1000), F("puffContrast", "Puff Contrast", 150, 0, 600),
         F("puffSpeed", "Puff Speed", 20, 0, 500)],
        "vec2 q_pp = q_lp0 / max(puffScale, 1.0); "
        "q_col *= pow(clamp(pr_sfbm(vec3(q_pp, aurea.time.x * puffSpeed * 0.01), 5) * 0.5 + 0.55, 0.0, 1.0), max(puffContrast * 0.01, 0.0)) "
        "* (1.0 + puffContrast * 0.006);",
        dict(length=60, ext=0.3, con=0.0, thr=45), [
            {"id": "misty", "name": "Misty", "set": {"puffScale": 220, "puffContrast": 80, "colorPreset": 7}},
            {"id": "warm-puffs", "name": "Warm Puffs", "set": {"colorPreset": 6, "puffContrast": 220}}], 3)
    ring = rays_effect(
        "ring", "CX Rays Ring", "BCC Rays Ring",
        "Rays streaming from a glowing ring around the light source, optionally mixed with the image's light: ring "
        "scale, aspect, radius, thickness and softness plus the full Rays control set.",
        [F("ringScale", "Ring Scale", 100, 0, 1000), F("ringAspect", "Ring Aspect", 0, -100, 100),
         F("ringRadius", "Ring Radius", 30, 0, 200), F("ringThick", "Ring Thickness", 4, 0, 100),
         F("ringSoft", "Ring Softness", 30, 0, 100), F("ringImage", "Ring Image Mix", 20, 0, 100)],
        "vec2 q_rq = q_rel; q_rq.x *= exp(-ringAspect * 0.01); "
        "float q_rr = ringRadius * ringScale * 0.0001 * aurea.layer.y; "
        "float q_rw = max(ringThick * 0.01 * q_rr, 0.75); "
        "float q_rx = (length(q_rq) - q_rr) / q_rw; "
        "float q_ring = mix(1.0 - smoothstep(0.8, 1.2, abs(q_rx)), exp(-q_rx * q_rx), clamp(ringSoft * 0.01, 0.0, 1.0)); "
        "q_col = q_col * ringImage * 0.01 + vec3(q_ring) * 1.5;",
        dict(length=50, ext=0.25, con=0.15, intensity=80, thr=60), [
            {"id": "portal", "name": "Portal", "set": {"colorPreset": 5, "ringRadius": 40, "rayLength": 70}},
            {"id": "eclipse", "name": "Eclipse", "set": {"colorPreset": 1, "ringImage": 0, "ringThick": 2}}], 4)
    corona = rays_effect(
        "corona", "CX Rays Corona", "BCC Rays Corona",
        "Corona rays bursting from the layer's alpha edges and highlights, as if a light sat behind the object, with "
        "the full Rays control set.",
        [F("coronaEdge", "Corona Edge Width", 4, 0.5, 60), F("coronaBright", "Corona Edge Brightness", 200, 0, 2000),
         F("coronaImage", "Corona Image Mix", 50, 0, 100)],
        "vec2 q_ce = aurea_px_to_uv(vec2(max(coronaEdge, 0.5))); "
        "float q_ag = length(vec2(texture(aurea_source, q_su + vec2(q_ce.x, 0.0)).a - texture(aurea_source, q_su - vec2(q_ce.x, 0.0)).a, "
        "texture(aurea_source, q_su + vec2(0.0, q_ce.y)).a - texture(aurea_source, q_su - vec2(0.0, q_ce.y)).a)); "
        "q_col = q_col * coronaImage * 0.01 + aurea_unpremultiply(q_c).rgb * clamp(q_ag, 0.0, 1.0) * coronaBright * 0.01;",
        dict(length=55, ext=0.3, con=0.1, thr=65, center=(0.5, 0.45)), [
            {"id": "backlit", "name": "Backlit", "set": {"colorPreset": 1, "coronaBright": 320}},
            {"id": "holy", "name": "Holy Light", "set": {"colorPreset": 4, "rayLength": 90, "rayTexture": 1}}], 3)
    return [streaky, puffy, ring, corona]


EFFECTS = [glow(), glow_alpha_edge(), glint(), glare(), light_leaks(), light_wrap(), lens_flare(), lightning(),
           laser_beam()] + rays()
