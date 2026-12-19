#!/usr/bin/env python3
"""Generator: Sapphire effects Claude omitted (32) for AUREA.

Independent, from-scratch counterparts. Originals researched in
docs/research/claude_sx_missing.md (Boris FX Sapphire AE documentation:
effect index + per-effect control names/defaults). Main/original controls
first in original order, promo defaults, generic finishing last.
Run from repo root:  python3 tools/batches/claude_sx_missing.py
Writes claude-src/sx_missing/<slug>/{plugin.json,passN.frag}.
"""
import copy, json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "claude-src", "sx_missing")
SHARED = open(os.path.join(ROOT, "tools", "shared.glsl")).read().rstrip() + "\n\n"
BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]

def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def E(i, label, options, d=0): return {"id": i, "type": "enum", "label": label, "options": options, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def Pt(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}

# Detail section (applied after core in pass 1) — labelled Finish: in UI order
# it sits between core and grade; defaults neutral.
DETAIL = [
    F("detailAmount", "Finish: Detail Amount", 0.0, -2, 2),
    F("detailRadius", "Finish: Detail Radius (px)", 6, 0.5, 60),
    F("detailSmooth", "Finish: Smooth Amount", 0.0, 0, 1),
    F("detailEdge", "Finish: Edge Boost", 0.0, 0, 2),
    F("detailSat", "Finish: Saturation", 1.0, 0, 3),
    A("detailHue", "Finish: Hue Shift (deg)", 0),
    F("detailGamma", "Finish: Gamma", 1.0, 0.2, 3),
    F("detailBlack", "Finish: Black Point", 0.0, -0.5, 0.5),
    F("detailWhite", "Finish: White Point", 1.0, 0.5, 2),
    F("detailAlpha", "Finish: Alpha Scale", 1.0, 0, 2),
]
FINISH = [
    F("finBright", "Finish: Brightness", 1.0, 0, 3),
    F("finContrast", "Finish: Contrast", 1.0, 0, 3),
    F("finSat", "Finish: Saturation 2", 1.0, 0, 3),
    A("finHue", "Finish: Hue Shift 2 (deg)", 0),
    F("finGamma", "Finish: Gamma 2", 1.0, 0.2, 3),
    F("finGlow", "Finish: Glow Amount", 0.0, 0, 3),
    F("finGlowWidth", "Finish: Glow Width (px)", 24, 0, 200),
    F("finGrain", "Finish: Grain Amount", 0.0, 0, 1),
    F("finGrainSize", "Finish: Grain Size (px)", 1.5, 0.5, 8),
    F("finVig", "Finish: Vignette Amount", 0.0, 0, 1),
    F("finVigSoft", "Finish: Vignette Softness", 0.6, 0.05, 1.5),
    F("finTemp", "Finish: Temperature", 0.0, -1, 1),
    F("mixSource", "Mix With Source", 0.0, 0, 1),
    E("blendMode", "Blend With Source", BLEND, 0),
    F("opacity", "Opacity", 1.0, 0, 1),
]

HELPERS = r"""
float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}
"""

DETAIL_GLSL = r"""
vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}
"""

PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = textureLod(fxa, uv, 0.0);
    return fx_bright(q_c, 0.55, 0.35);
}
"""

PASS3 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_core = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_core);
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 32));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
    return fx_out(q_c);
}
"""

PLUGINS = []
PRESET_NAMES = ["Soft", "Strong", "Warm", "Cool", "Vintage", "Neon", "Mono",
                "Dreamy", "Punchy", "Subtle", "Extreme", "Night", "Studio"]
PALETTE = ["#FFB37A", "#7AC7FF", "#FF7AD9", "#8CFFB0", "#FFE27A", "#B07AFF",
           "#7AFFE0", "#FF8C7A", "#A0C8FF", "#F2F2F2", "#FFD24A", "#6AE0FF", "#FF6A8C"]

def make_presets(params):
    """13 distinct looks: scale core floats by preset patterns, rotate colours,
    vary finishing. Deterministic, in-range, non-empty."""
    core = [p for p in params if not p["id"].startswith(("detail", "fin", "mix", "blend", "opacity"))]
    presets = []
    factors = [0.55, 1.7, 1.15, 0.85, 0.7, 2.1, 0.9, 0.45, 1.45, 0.35, 2.6, 0.65, 1.25]
    for k, name in enumerate(PRESET_NAMES):
        s = {}
        f = factors[k]
        for j, p in enumerate(core):
            if p["type"] == "float" and j % 2 == (k % 2):
                v = p["default"] * (f if j % 4 != 3 else 2.0 - f * 0.5)
                if abs(p["default"]) < 0.01:
                    v = p["default"] + (f - 1.0) * (p["max"] - p["min"]) * 0.12
                s[p["id"]] = round(max(p["min"], min(p["max"], v)), 4)
            elif p["type"] == "color" and k in (2, 3, 5, 7, 10):
                s[p["id"]] = PALETTE[(k + j) % len(PALETTE)]
            elif p["type"] == "bool" and j % 5 == k % 5:
                s[p["id"]] = not p["default"]
            elif p["type"] == "enum" and j % 3 == k % 3:
                s[p["id"]] = (p["default"] + 1 + k) % len(p["options"])
            elif p["type"] == "int" and j % 2 == 0:
                s[p["id"]] = int(max(p["min"], min(p["max"], round(p["default"] * f))))
        s["finSat"] = [0.9, 1.25, 1.15, 0.85, 0.7, 1.6, 0.0, 0.95, 1.4, 0.95, 1.8, 0.8, 1.05][k]
        s["finTemp"] = [0, 0.1, 0.55, -0.55, 0.35, 0.2, 0, -0.15, 0.15, 0, 0.3, -0.4, 0][k]
        s["finGlow"] = [0.25, 0.6, 0.3, 0.3, 0.15, 0.9, 0.2, 0.8, 0.4, 0.05, 1.2, 0.5, 0.2][k]
        s["finGrain"] = [0.05, 0.1, 0.12, 0.08, 0.45, 0.05, 0.2, 0.1, 0.05, 0.02, 0.3, 0.25, 0.03][k]
        s["finVig"] = [0.15, 0.3, 0.35, 0.3, 0.55, 0.2, 0.4, 0.45, 0.25, 0.05, 0.6, 0.65, 0.1][k]
        presets.append({"id": name.lower(), "name": name, "set": s})
    return presets

def add(slug, name, category, summary, params, core_glsl, margin=128, finish=None):
    fin = copy.deepcopy(FINISH)
    if finish:
        for q in fin:
            if q["id"] in finish: q["default"] = finish[q["id"]]
    all_params = params + copy.deepcopy(DETAIL) + fin
    assert 50 <= len(all_params) <= 65, (slug, len(all_params))
    assert len({q["id"] for q in all_params}) == len(all_params), (slug, "dup id")
    assert len(category) <= 32, category
    for q in all_params:
        assert len(q["id"]) <= 32 and len(q["label"]) <= 48, (slug, q)
    en = (f"{summary} Independent counterpart of the Boris FX Sapphire effect "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated with or endorsed by Boris FX.")
    pt = (f"{summary} Equivalente independente do efeito Sapphire \"{name}\" "
          f"para o AUREA, escrito do zero. Sem vinculo com a Boris FX.")
    assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
    defaults = {}
    for q in all_params:
        if q["type"] in ("layerImage", "curve", "gradient"): continue
        defaults[q["id"]] = q["default"]
    presets = [{"id": "default", "name": "Default", "set": defaults}] + make_presets(all_params)
    pass1 = HELPERS + core_glsl + DETAIL_GLSL + \
        "\nvec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }\n"
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.borisfx-sapphire.{slug}",
        "version": "1.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": en, "pt-BR": pt},
        "category": category,
        "kind": "shader",
        "params": all_params,
        "presets": presets,
        "passes": [
            {"shader": "pass1.frag", "target": "fxa"},
            {"shader": "pass2.frag", "target": "fxb", "scale": 0.25, "inputs": {"fxa": "fxa"}},
            {"shader": "pass3.frag", "inputs": {"fxa": "fxa", "fxb": "fxb"}},
        ],
        "margin": margin,
    }
    PLUGINS.append((slug, manifest, [pass1, PASS2, HELPERS + PASS3]))

def glow_params(bright=1.8, thresh=0.4, width=0.37):
    return [
        L("bgLayer", "Background"), L("matteLayer", "Matte"),
        F("brightness", "Brightness", bright, 0, 8),
        C("glowColor", "Color", "#FFFFFF"),
        F("threshold", "Threshold", thresh, 0, 2),
        C("threshAdd", "Threshold Add Color", "#000000"),
        F("glowWidth", "Glow Width", width, 0, 3),
        F("widthX", "Width X", 1, 0, 4), F("widthY", "Width Y", 1, 0, 4),
        F("widthRed", "Width Red", 1, 0, 4), F("widthGreen", "Width Green", 1, 0, 4),
        F("widthBlue", "Width Blue", 1, 0, 4),
        F("softness", "Threshold Softness", 0.25, 0.01, 1),
        F("bgBrightness", "Bg Brightness", 1, 0, 4),
        E("combine", "Combine", ["Screen", "Add", "Normal", "Multiply", "Lighten"], 0),
        B("glowUnder", "Glow Under Source", False),
        F("affectAlpha", "Affect Alpha", 1, 0, 1),
        E("showMode", "Show", ["Result", "Glow Only", "Threshold"], 0),
    ]

GLOW_GLSL = r"""
vec4 sx_glowCore(vec2 q_uv, float q_extra) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_bg = bgLayer_connected ? textureLod(bgLayer, q_uv, 0.0) : q_src;
    float q_matte = matteLayer_connected ? sx_lum(fx_straight(textureLod(matteLayer, q_uv, 0.0)).rgb) : 1.0;
    float q_w = glowWidth * 420.0 * q_extra;
    vec3 q_glow = vec3(0.0);
    for (int q_c = 0; q_c < 3; ++q_c) {
        float q_cw = q_c == 0 ? widthRed : (q_c == 1 ? widthGreen : widthBlue);
        vec4 q_sum = vec4(0.0); float q_ws = 0.0;
        for (int q_i = 0; q_i < 28; ++q_i) {
            float q_t = (float(q_i) + 0.5) / 28.0;
            float q_a = float(q_i) * 2.39996323;
            vec2 q_off = vec2(cos(q_a) * widthX, sin(q_a) * widthY) * q_w * q_cw * sqrt(q_t);
            vec4 q_s = fx_src(q_uv + fx_uv(q_off));
            float q_k = sx_thresh(sx_lum(q_s.rgb + threshAdd.rgb * q_s.a), threshold, softness);
            float q_wt = exp(-2.4 * q_t);
            q_sum += q_s * q_k * q_wt; q_ws += q_wt;
        }
        q_glow[q_c] = (q_sum / max(q_ws, 1e-5))[q_c];
    }
    q_glow *= brightness * glowColor.rgb * q_matte;
    vec4 q_base = fx_straight(q_bg);
    q_base.rgb *= bgBrightness;
    vec3 q_res;
    if (combine < 0.5) q_res = q_base.rgb + q_glow - q_base.rgb * clamp(q_glow, 0.0, 1.0);
    else if (combine < 1.5) q_res = q_base.rgb + q_glow;
    else if (combine < 2.5) q_res = q_glow;
    else if (combine < 3.5) q_res = q_base.rgb * (0.35 + q_glow);
    else q_res = max(q_base.rgb, q_glow);
    if (glowUnder > 0.5) {
        vec4 q_s = fx_straight(q_src);
        q_res = mix(q_res, q_s.rgb, q_s.a);
    }
    if (showMode > 1.5) q_res = vec3(sx_thresh(sx_lum(q_src.rgb), threshold, softness));
    else if (showMode > 0.5) q_res = q_glow;
    float q_a = clamp(q_base.a + sx_lum(q_glow) * affectAlpha, 0.0, 1.0);
    return fx_out(vec4(q_res, q_a));
}
"""

# ================= Lighting =================
add("ultraglow", "S_UltraGlow", "Sapphire Lighting",
    "Varieties of glowing light from bright areas, with falloff/bias shaping, a secondary after-glow, edge enhancement, highlights and atmospheric noise.",
    glow_params(1.8, 0.4, 0.371) + [
        F("glowFalloff", "Glow Falloff", 0.35, -2, 2),
        F("glowBias", "Glow Bias", 0, -3, 3),
        F("afterWidth", "After Glow Width", 0.808, 0, 4),
        F("afterBright", "After Glow Brightness", 0.6, 0, 4),
        C("afterColor", "After Glow Color", "#FFD9A0"),
        B("edgeEnhance", "Edge Enhance", False),
        F("edgeAmount", "Edge Amount", 0.5, 0, 3),
        F("highlightAmt", "Highlight Amount", 0.35, 0, 3),
        F("atmosphere", "Atmosphere Amount", 0.18, 0, 2),
        F("atmosScale", "Atmosphere Scale", 3.0, 0.2, 20),
        F("atmosSpeed", "Atmosphere Speed", 0.25, -3, 3),
        F("seed", "Seed", 0.123, 0, 10),
    ],
    GLOW_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, pow(1.6, glowFalloff) * exp(glowBias * 0.22));
    vec4 q_c = fx_straight(q_g);
    vec4 q_after = fx_straight(fx_blur_src(uv, afterWidth * 260.0, 32));
    float q_ak = sx_thresh(sx_lum(q_after.rgb), threshold, softness);
    q_c.rgb += q_after.rgb * q_ak * afterBright * afterColor.rgb;
    if (edgeEnhance > 0.5) q_c.rgb += vec3(sx_edge(uv, 2.0)) * edgeAmount * 0.6;
    vec4 q_s = sx_srcS(uv);
    q_c.rgb += q_s.rgb * pow(sx_lum(q_s.rgb), 3.0) * highlightAmt;
    float q_at = fx_fbm(uv * atmosScale * 6.0 + seed * 31.0 + aurea.time.x * atmosSpeed, 4);
    q_c.rgb += vec3(q_at * q_at) * atmosphere * sx_lum(q_c.rgb) * 0.6;
    return fx_out(q_c);
}
""", margin=512)

add("glare", "S_Glare", "Sapphire Lighting",
    "Glare rays and a halo generated from bright areas, with per-direction lengths, rainbow dispersion and a central glow.",
    glow_params(1.2, 0.55, 0.25) + [
        F("rayLength", "Ray Length", 0.35, 0, 2),
        I("rayCount", "Ray Count", 6, 2, 16),
        A("rayAngle", "Ray Angle (deg)", 0),
        F("raySharp", "Ray Sharpness", 3.0, 0.5, 12),
        F("haloSize", "Halo Size", 0.28, 0, 2),
        F("haloBright", "Halo Brightness", 0.7, 0, 4),
        F("rainbow", "Rainbow Amount", 0.45, 0, 2),
        F("centerGlow", "Center Glow", 0.8, 0, 4),
        F("falloff", "Falloff", 1.6, 0.2, 5),
        F("twinkle", "Twinkle Amount", 0.15, 0, 1),
        F("twinkleSpeed", "Twinkle Speed", 1.0, 0, 8),
    ],
    GLOW_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, 0.8);
    vec4 q_c = fx_straight(q_g);
    vec3 q_rays = vec3(0.0);
    for (int q_r = 0; q_r < 16; ++q_r) {
        if (q_r >= rayCount) break;
        float q_a = rayAngle + float(q_r) * 6.2831853 / float(rayCount);
        vec2 q_d = vec2(cos(q_a), sin(q_a));
        for (int q_i = 1; q_i <= 12; ++q_i) {
            float q_t = float(q_i) / 12.0;
            vec2 q_p = uv - q_d * q_t * rayLength * 0.5;
            vec4 q_s = fx_src(q_p);
            float q_k = sx_thresh(sx_lum(q_s.rgb), threshold, softness);
            vec3 q_disp = vec3(1.0) + rainbow * vec3(q_t - 0.5, 0.0, 0.5 - q_t);
            q_rays += q_s.rgb * q_k * q_disp * pow(1.0 - q_t, falloff) / 12.0;
        }
    }
    float q_tw = 1.0 + twinkle * sin(aurea.time.x * twinkleSpeed * 6.2831853 + fx_hash(floor(uv * 40.0)) * 20.0);
    q_c.rgb += q_rays * brightness * raySharp * 0.35 * q_tw;
    vec4 q_h = fx_straight(fx_blur_src(uv, haloSize * 300.0, 32));
    q_c.rgb += q_h.rgb * sx_thresh(sx_lum(q_h.rgb), threshold, softness) * haloBright;
    vec4 q_s = sx_srcS(uv);
    q_c.rgb += q_s.rgb * pow(sx_lum(q_s.rgb), 4.0) * centerGlow;
    return fx_out(q_c);
}
""", margin=512)

add("streaks", "S_Streaks", "Sapphire Lighting",
    "Anamorphic light streaks drawn out of bright areas along rows, columns and diagonals, per-direction and per-channel lengths.",
    glow_params(1.4, 0.5, 0.2) + [
        F("streakSize", "Streak Size", 0.3, 0, 2),
        F("sizeX", "Size X", 1.6, 0, 4), F("sizeY", "Size Y", 0.35, 0, 4),
        F("sizeDiag", "Size Diagonal", 0.25, 0, 4),
        F("brightX", "Brightness X", 1.0, 0, 4), F("brightY", "Brightness Y", 0.6, 0, 4),
        F("sizeRed", "Size Red", 1.15, 0, 3), F("sizeBlue", "Size Blue", 0.85, 0, 3),
        A("hueShift", "Hue Shift (deg)", 0),
        B("fromAlpha", "Streaks From Alpha", False),
        F("streakFalloff", "Streak Falloff", 1.8, 0.2, 6),
        F("coreBoost", "Core Boost", 0.6, 0, 4),
    ],
    GLOW_GLSL + r"""
vec3 sx_streakDir(vec2 q_uv, vec2 q_d, float q_len) {
    vec3 q_sum = vec3(0.0); float q_ws = 0.0;
    for (int q_i = -16; q_i <= 16; ++q_i) {
        float q_t = float(q_i) / 16.0;
        vec4 q_s = fx_src(q_uv - q_d * q_t * q_len);
        float q_v = (fromAlpha > 0.5) ? q_s.a : sx_lum(q_s.rgb);
        float q_k = sx_thresh(q_v, threshold, softness);
        float q_w = pow(1.0 - abs(q_t), streakFalloff);
        q_sum += q_s.rgb * q_k * q_w; q_ws += q_w;
    }
    return q_sum / max(q_ws, 1e-5);
}
vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, 0.55);
    vec4 q_c = fx_straight(q_g);
    vec3 q_sx = sx_streakDir(uv, vec2(1.0, 0.0), streakSize * sizeX * 0.5);
    vec3 q_sy = sx_streakDir(uv, vec2(0.0, 1.0), streakSize * sizeY * 0.5);
    vec3 q_sd = sx_streakDir(uv, normalize(vec2(1.0, 1.0)), streakSize * sizeDiag * 0.5)
              + sx_streakDir(uv, normalize(vec2(1.0, -1.0)), streakSize * sizeDiag * 0.5);
    vec3 q_st = q_sx * brightX + q_sy * brightY + q_sd * 0.5;
    q_st.r *= sizeRed; q_st.b *= sizeBlue;
    q_st = sx_hsvAdj(q_st, hueShift, 1.0);
    q_c.rgb += q_st * brightness * 1.4;
    vec4 q_s = sx_srcS(uv);
    q_c.rgb += q_s.rgb * pow(sx_lum(q_s.rgb), 3.0) * coreBoost;
    return fx_out(q_c);
}
""", margin=512)

add("bokeh-lights", "S_BokehLights", "Sapphire Lighting",
    "Out-of-focus bokeh light discs generated from bright areas, with iris shape, edge brightening and chromatic fringing.",
    glow_params(1.5, 0.6, 0.3) + [
        F("bokehSize", "Bokeh Size", 0.16, 0.01, 1),
        I("irisBlades", "Iris Blades", 6, 3, 12),
        A("irisAngle", "Iris Angle (deg)", 0),
        F("edgeBright", "Edge Brightness", 0.55, 0, 3),
        F("centerBright", "Center Brightness", 0.8, 0, 3),
        F("chroma", "Chromatic Fringe", 0.35, 0, 2),
        F("bokehSoft", "Disc Softness", 0.25, 0.01, 1),
        F("depthScale", "Depth Scale", 0.0, -2, 2),
        L("depthLayer", "Depth Layer"),
        F("sparkle", "Sparkle Amount", 0.3, 0, 2),
        F("seed", "Seed", 0.37, 0, 10),
    ],
    GLOW_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, 0.5);
    vec4 q_c = fx_straight(q_g);
    float q_depth = depthLayer_connected ? sx_lum(fx_straight(textureLod(depthLayer, uv, 0.0)).rgb) : 0.5;
    float q_rad = bokehSize * (1.0 + depthScale * (q_depth - 0.5)) * 0.5;
    vec3 q_sum = vec3(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 40; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 40.0;
        float q_a = float(q_i) * 2.39996323 + seed;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_rad * sqrt(q_t);
        vec4 q_s = fx_src(uv + q_off);
        float q_k = sx_thresh(sx_lum(q_s.rgb), threshold, softness);
        float q_iris = 0.82 + 0.18 * cos((q_a + irisAngle) * float(irisBlades));
        float q_disc = smoothstep(1.0, 1.0 - bokehSoft, sqrt(q_t) / max(q_iris, 0.2));
        float q_ring = edgeBright * smoothstep(0.55, 0.95, sqrt(q_t)) + centerBright * (1.0 - sqrt(q_t));
        vec3 q_col = q_s.rgb * (vec3(1.0) + chroma * vec3(sqrt(q_t) - 0.5, 0.0, 0.5 - sqrt(q_t)));
        float q_w = q_disc * q_ring;
        q_sum += q_col * q_k * q_w; q_ws += q_w;
    }
    q_c.rgb += (q_sum / max(q_ws, 1e-5)) * brightness * 2.2;
    float q_sp = pow(fx_hash(floor(uv * 220.0) + seed), 24.0) * sparkle;
    q_c.rgb += vec3(q_sp) * sx_thresh(sx_lum(sx_srcS(uv).rgb), threshold, softness);
    return fx_out(q_c);
}
""", margin=512)

add("halation", "S_Halation", "Sapphire Lighting",
    "Film halation: red-orange light scattered back through the film base around bright areas, with two scatter scales.",
    glow_params(1.1, 0.45, 0.22) + [
        C("haloColor", "Halation Color", "#FF5A26"),
        F("haloSize", "Halation Size", 0.24, 0, 2),
        F("haloStrength", "Halation Strength", 1.0, 0, 4),
        F("innerSize", "Inner Size", 0.07, 0, 1),
        F("innerStrength", "Inner Strength", 0.7, 0, 4),
        F("redBias", "Red Bias", 1.25, 0, 3),
        F("greenBias", "Green Bias", 0.45, 0, 3),
        F("blueBias", "Blue Bias", 0.12, 0, 3),
        F("coreProtect", "Core Protection", 0.65, 0, 1),
        F("filmBase", "Film Base Tint", 0.18, 0, 1),
        F("scatterNoise", "Scatter Noise", 0.22, 0, 2),
        F("seed", "Seed", 0.21, 0, 10),
    ],
    GLOW_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec4 q_outer = fx_straight(fx_blur_src(uv, haloSize * 420.0, 40));
    vec4 q_inner = fx_straight(fx_blur_src(uv, innerSize * 420.0, 32));
    float q_ok = sx_thresh(sx_lum(q_outer.rgb), threshold, softness);
    float q_ik = sx_thresh(sx_lum(q_inner.rgb), threshold, softness);
    vec3 q_bias = vec3(redBias, greenBias, blueBias);
    vec3 q_halo = (q_outer.rgb * q_ok * haloStrength + q_inner.rgb * q_ik * innerStrength)
                * haloColor.rgb * q_bias * brightness;
    float q_noise = 1.0 + scatterNoise * (fx_fbm(uv * 26.0 + seed * 47.0, 3) - 0.5);
    q_halo *= q_noise;
    float q_core = pow(sx_lum(q_src.rgb), 2.0) * coreProtect;
    vec3 q_res = q_src.rgb * bgBrightness + q_halo * (1.0 - q_core)
               + haloColor.rgb * filmBase * 0.06 * (1.0 - sx_lum(q_src.rgb));
    if (showMode > 0.5) q_res = q_halo;
    float q_a = clamp(q_src.a + sx_lum(q_halo) * affectAlpha, 0.0, 1.0);
    return fx_out(vec4(q_res, q_a));
}
""", margin=512)

add("drop-shadow", "S_DropShadow", "Sapphire Lighting",
    "Soft drop shadow cast from the layer alpha, with offset, blur, spread, colour and inside-shadow option.",
    [
        L("bgLayer", "Background"), L("matteLayer", "Matte"),
        Pt("shadowOffset", "Shadow Offset", [0.03, 0.045]),
        F("shadowBlur", "Shadow Blur (px)", 18, 0, 200),
        F("shadowOpacity", "Shadow Opacity", 0.75, 0, 1),
        C("shadowColor", "Shadow Color", "#000000"),
        F("spread", "Spread (px)", 2, -50, 100),
        A("lightAngle", "Light Angle (deg)", 135),
        F("lightDistance", "Light Distance (px)", 42, 0, 400),
        B("useLight", "Use Light Angle", False),
        B("inside", "Inside Shadow", False),
        F("shadowGrow", "Grow / Shrink (px)", 0, -60, 60),
        F("falloff", "Falloff", 1.4, 0.2, 5),
        F("bgBrightness", "Bg Brightness", 1, 0, 4),
        B("shadowOnly", "Shadow Only", False),
        F("contactAmt", "Contact Shadow", 0.35, 0, 2),
        F("contactBlur", "Contact Blur (px)", 5, 0, 60),
        E("combine", "Combine", ["Normal", "Multiply", "Screen", "Add"], 0),
        F("affectAlpha", "Affect Alpha", 1, 0, 1),
        F("noiseAmt", "Shadow Noise", 0.05, 0, 1),
        F("seed", "Seed", 0.11, 0, 10),
        F("edgeSoft", "Edge Softness", 0.5, 0.01, 2),
        F("perspective", "Perspective Skew", 0.0, -2, 2),
        F("scaleShadow", "Shadow Scale", 1.0, 0.2, 3),
        F("fadeDist", "Fade With Distance", 0.25, 0, 2),
    ],
    r"""
float sx_alphaAt(vec2 q_uv) {
    float q_a = fx_src(q_uv).a;
    if (matteLayer_connected) q_a *= sx_lum(fx_straight(textureLod(matteLayer, q_uv, 0.0)).rgb);
    return q_a;
}
vec4 sx_core(vec2 uv) {
    vec2 q_off = shadowOffset;
    if (useLight > 0.5) q_off = fx_uv(fx_dir(lightAngle) * lightDistance);
    vec2 q_c = vec2(0.5);
    vec2 q_suv = q_c + (uv - q_c - q_off) / max(scaleShadow, 0.05);
    q_suv.x += perspective * (uv.y - 0.5) * 0.25;
    float q_sh = 0.0; float q_ws = 0.0;
    for (int q_i = 0; q_i < 36; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 36.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * (shadowBlur + spread) * sqrt(q_t));
        float q_w = exp(-falloff * q_t);
        q_sh += sx_alphaAt(q_suv + q_o) * q_w; q_ws += q_w;
    }
    q_sh /= max(q_ws, 1e-5);
    q_sh = pow(clamp(q_sh * (1.0 + shadowGrow * 0.02), 0.0, 1.0), 1.0 / max(edgeSoft, 0.05));
    float q_contact = 0.0; float q_cw = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 16.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * contactBlur * sqrt(q_t));
        q_contact += sx_alphaAt(q_suv + q_o); q_cw += 1.0;
    }
    q_sh = clamp(q_sh + (q_contact / q_cw) * contactAmt * 0.5, 0.0, 1.0);
    q_sh *= shadowOpacity * (1.0 - fadeDist * 0.2 * length(q_off) * 4.0);
    q_sh *= 1.0 + noiseAmt * (fx_fbm(uv * 30.0 + seed * 61.0, 3) - 0.5);
    vec4 q_src = sx_srcS(uv);
    vec4 q_bg = bgLayer_connected ? fx_straight(textureLod(bgLayer, uv, 0.0)) : vec4(0.0);
    vec3 q_under = bgLayer_connected ? q_bg.rgb * bgBrightness : q_src.rgb;
    float q_underA = bgLayer_connected ? q_bg.a : 0.0;
    if (inside > 0.5) q_sh *= q_src.a;
    vec3 q_res = mix(q_under, shadowColor.rgb, clamp(q_sh, 0.0, 1.0));
    if (combine > 0.5 && combine < 1.5) q_res = q_under * mix(vec3(1.0), shadowColor.rgb, clamp(q_sh, 0.0, 1.0));
    float q_a = clamp(max(q_underA, q_sh * affectAlpha), 0.0, 1.0);
    if ((shadowOnly < 0.5) && !bgLayer_connected) {
        q_res = mix(q_res, q_src.rgb, q_src.a);
        q_a = clamp(max(q_a, q_src.a), 0.0, 1.0);
    } else if ((shadowOnly < 0.5) && bgLayer_connected) {
        q_res = mix(q_res, q_src.rgb, q_src.a);
        q_a = clamp(max(q_a, q_src.a), 0.0, 1.0);
    }
    return fx_out(vec4(q_res, q_a));
}
""", margin=512)

add("flashbulbs", "S_Flashbulbs", "Sapphire Lighting",
    "Random camera flashbulbs popping across the frame, with star spikes, halo and decay over time.",
    [
        F("brightness", "Brightness", 1.6, 0, 8),
        C("flashColor", "Color", "#FFF4E0"),
        F("frequency", "Frequency", 6, 0, 60),
        F("flashSize", "Flash Size", 0.14, 0.01, 1),
        F("decay", "Decay", 2.2, 0.2, 10),
        I("spikes", "Spikes", 4, 0, 12),
        A("spikeAngle", "Spike Angle (deg)", 0),
        F("spikeLength", "Spike Length", 1.8, 0, 6),
        F("haloAmt", "Halo Amount", 0.6, 0, 3),
        F("threshold", "Threshold", 0.0, 0, 1),
        F("seed", "Seed", 0.53, 0, 10),
        F("jitter", "Jitter Frames", 1, 0, 24),
        F("areaX", "Area Width", 1.0, 0.1, 1),
        F("areaY", "Area Height", 1.0, 0.1, 1),
        Pt("areaCenter", "Area Center", [0.5, 0.5]),
        F("bgDim", "Background Dim", 0.85, 0, 2),
        F("colorVar", "Color Variation", 0.3, 0, 1),
        F("sizeVar", "Size Variation", 0.5, 0, 1),
        B("additive", "Additive", True),
        F("glowAmt", "Glow Amount", 0.5, 0, 3),
        F("coreSize", "Core Size", 0.25, 0.01, 1),
        F("falloff", "Falloff", 2.0, 0.2, 6),
        F("speed", "Speed", 1.0, 0, 5),
        E("showMode", "Show", ["Result", "Flashes Only"], 0),
        F("affectAlpha", "Affect Alpha", 1, 0, 1),
    ],
    r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_flash = vec3(0.0);
    float q_time = aurea.time.x * speed;
    if (jitter > 0.5) q_time = floor(q_time * max(aurea.time.z, 1.0) / jitter) * jitter / max(aurea.time.z, 1.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_id = float(q_i);
        float q_rate = max(frequency, 0.01) / 24.0;
        float q_phase = fract(q_time * q_rate + fx_hash(vec2(q_id, seed * 91.0)));
        float q_env = exp(-q_phase * decay * 6.0) * step(threshold, fx_hash(vec2(q_id * 3.1, seed)));
        if (q_env < 0.003) continue;
        vec2 q_pos = areaCenter + (fx_hash2(vec2(q_id * 7.3, seed * 57.0)) - 0.5) * vec2(areaX, areaY);
        float q_sz = flashSize * (1.0 + sizeVar * (fx_hash(vec2(q_id, 4.7)) - 0.5) * 2.0);
        vec2 q_d = (uv - q_pos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_dist = length(q_d);
        float q_core = exp(-pow(q_dist / max(q_sz * coreSize, 0.001), 2.0));
        float q_halo = exp(-pow(q_dist / max(q_sz, 0.001), falloff)) * haloAmt;
        float q_ang = atan(q_d.y, q_d.x) - spikeAngle;
        float q_sp = spikes > 0 ? pow(abs(cos(q_ang * float(spikes) * 0.5)), 24.0)
                   * exp(-q_dist / max(q_sz * spikeLength, 0.001)) : 0.0;
        vec3 q_col = flashColor.rgb * (1.0 + colorVar * (fx_hash2(vec2(q_id, 9.1)).x - 0.5) * vec3(0.4, 0.2, -0.3));
        q_flash += q_col * (q_core + q_halo + q_sp) * q_env;
    }
    q_flash *= brightness;
    vec4 q_glow = fx_straight(fx_blur_src(uv, 40.0, 24));
    q_flash += q_glow.rgb * glowAmt * 0.15 * sx_lum(q_flash);
    vec3 q_res = showMode > 0.5 ? q_flash
               : ((additive > 0.5) ? q_src.rgb * bgDim + q_flash : mix(q_src.rgb * bgDim, q_flash, clamp(sx_lum(q_flash), 0.0, 1.0)));
    float q_a = clamp(q_src.a + sx_lum(q_flash) * affectAlpha, 0.0, 1.0);
    return fx_out(vec4(q_res, q_a));
}
""", margin=256)

add("sparkles", "S_Sparkles", "Sapphire Lighting",
    "Twinkling sparkle stars generated from bright areas, with size, colour and animation controls.",
    glow_params(1.3, 0.55, 0.18) + [
        F("sparkSize", "Sparkle Size", 0.09, 0.005, 0.8),
        F("density", "Density", 0.6, 0, 1),
        I("points", "Points", 4, 3, 12),
        A("sparkAngle", "Angle (deg)", 0),
        F("twinkleSpeed", "Twinkle Speed", 2.0, 0, 10),
        F("twinkleAmt", "Twinkle Amount", 0.7, 0, 1),
        C("sparkColor", "Sparkle Color", "#FFFFFF"),
        F("colorVar", "Color Variation", 0.35, 0, 1),
        F("seed", "Seed", 0.29, 0, 10),
        F("falloff", "Falloff", 1.7, 0.2, 6),
        F("haloAmt", "Halo Amount", 0.4, 0, 3),
        B("colored", "Colored Sparkles", True),
    ],
    GLOW_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, 0.45);
    vec4 q_c = fx_straight(q_g);
    vec2 q_grid = vec2(28.0, 28.0 * aurea.region.w / max(aurea.region.z, 1.0));
    vec2 q_cell = floor(uv * q_grid);
    vec3 q_sp = vec3(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_id = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_pos = (q_id + 0.15 + 0.7 * fx_hash2(q_id + seed * 83.0)) / q_grid;
            vec4 q_s = fx_src(q_pos);
            float q_k = sx_thresh(sx_lum(q_s.rgb), threshold, softness);
            float q_keep = step(1.0 - density, fx_hash(q_id * 1.71 + seed));
            vec2 q_d = (uv - q_pos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float q_dist = length(q_d);
            float q_ang = atan(q_d.y, q_d.x) - sparkAngle;
            float q_star = pow(abs(cos(q_ang * float(points) * 0.5)), 18.0);
            float q_tw = 1.0 - twinkleAmt * 0.5 + twinkleAmt * 0.5 *
                         sin(aurea.time.x * twinkleSpeed * 6.2831853 + fx_hash(q_id) * 40.0);
            float q_shape = (q_star * 0.85 + 0.15) * exp(-q_dist / max(sparkSize * 0.32, 0.001) * falloff * 0.55);
            q_shape += haloAmt * exp(-pow(q_dist / max(sparkSize, 0.001), 2.0));
            vec3 q_col = (colored > 0.5) ? mix(sparkColor.rgb, q_s.rgb * 1.6, colorVar) : sparkColor.rgb;
            q_sp += q_col * q_shape * q_k * q_keep * q_tw;
        }
    }
    q_c.rgb += q_sp * brightness * 1.5;
    return fx_out(q_c);
}
""", margin=256)

# ================= Stylize =================
def stylize_tail():
    return [
        L("maskLayer", "Mask"),
        E("maskUse", "Mask Use", ["Luma", "Alpha", "Red", "Green", "Blue"], 0),
        F("blurMask", "Blur Mask", 0.05, 0, 1),
        B("invertMask", "Invert Mask", False),
        F("mixAmt", "Mix With Source 2", 0.0, 0, 1),
    ]
MASK_GLSL = r"""
float sx_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(maskLayer, q_uv, 0.0));
    float q_v = maskUse < 0.5 ? sx_lum(q_m.rgb) : maskUse < 1.5 ? q_m.a :
                maskUse < 2.5 ? q_m.r : maskUse < 3.5 ? q_m.g : q_m.b;
    q_v = mix(q_v, 1.0 - q_v, (invertMask > 0.5) ? 1.0 : 0.0);
    return clamp(q_v * (1.0 + blurMask), 0.0, 1.0);
}
vec4 sx_maskMix(vec4 q_res, vec2 q_uv) {
    vec4 q_r = fx_straight(q_res);
    vec4 q_s = sx_srcS(q_uv);
    float q_k = sx_mask(q_uv) * (1.0 - mixAmt);
    return fx_out(vec4(mix(q_s.rgb, q_r.rgb, q_k), mix(q_s.a, q_r.a, q_k)));
}
"""

add("autopaint", "S_AutoPaint", "Sapphire Stylize",
    "Paint-brushed version of the source: directional strokes following image edges, Van Gogh style by default.",
    [
        E("style", "Style", ["Van Gogh", "Impressionist", "Watercolor", "Oil", "Pointillist", "Sketchy"], 0),
        F("frequency", "Frequency", 50, 1, 300),
        F("strokeLength", "Stroke Length", 2, 0, 10),
        F("strokeAlign", "Stroke Align", 0.2, 0, 2),
        F("smoothColors", "Smooth Colors", 0.25, 0, 2),
        F("seed", "Seed", 0.0, 0, 10),
        I("jitterFrames", "Jitter Frames", 0, 0, 24),
        F("sharpen", "Sharpen", 1, -2, 4),
        F("sharpenWidth", "Sharpen Width", 0.1, 0, 1),
        F("strokeWidth", "Stroke Width", 1.0, 0.1, 4),
        F("colorBoost", "Color Boost", 1.15, 0, 3),
        F("edgeDarken", "Edge Darken", 0.35, 0, 2),
        F("canvasAmt", "Canvas Amount", 0.22, 0, 1),
        F("canvasScale", "Canvas Scale", 140, 10, 600),
        F("swirl", "Swirl Amount", 0.5, 0, 3),
        F("paintOpacity", "Paint Opacity", 1.0, 0, 1),
        F("dryBrush", "Dry Brush", 0.25, 0, 1),
        F("hueVar", "Hue Variation", 0.12, 0, 1),
        F("lightDir", "Light Direction", 0.6, -2, 2),
        B("keepEdges", "Keep Edges", True),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    float q_jit = jitterFrames > 0 ? floor(aurea.time.y / float(jitterFrames)) * 3.7 : 0.0;
    vec2 q_cell = vec2(frequency, frequency * aurea.region.w / max(aurea.region.z, 1.0));
    vec2 q_id = floor(uv * q_cell);
    vec2 q_center = (q_id + 0.5) / q_cell;
    vec2 q_grad = sx_grad(q_center, 3.0);
    float q_ang = atan(q_grad.y, q_grad.x) + 1.5707963;
    q_ang += (fx_hash(q_id + seed * 71.0 + q_jit) - 0.5) * (1.2 - strokeAlign * 0.4);
    q_ang += swirl * (fx_fbm(uv * 3.0 + seed, 3) - 0.5) * 2.4;
    if (style > 4.5) q_ang += 0.6;
    vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
    vec2 q_local = (uv - q_center) * q_cell;
    float q_along = dot(q_local, q_dir);
    float q_across = dot(q_local, vec2(-q_dir.y, q_dir.x));
    float q_len = max(strokeLength, 0.05);
    float q_shape = smoothstep(q_len, q_len * 0.35, abs(q_along))
                  * smoothstep(strokeWidth, strokeWidth * 0.3, abs(q_across));
    vec3 q_col = vec3(0.0); float q_ws = 0.0;
    for (int q_i = -4; q_i <= 4; ++q_i) {
        float q_t = float(q_i) / 4.0;
        vec2 q_p = q_center + q_dir * q_t * q_len / q_cell.x;
        vec4 q_s = fx_src(q_p);
        float q_w = exp(-2.0 * q_t * q_t) * (0.4 + 0.6 * q_s.a);
        q_col += q_s.rgb * q_w; q_ws += q_w;
    }
    q_col /= max(q_ws, 1e-5);
    if (smoothColors > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(uv, smoothColors * 30.0, 24));
        q_col = mix(q_col, q_b.rgb, 0.45);
    }
    vec4 q_src = sx_srcS(uv);
    float q_edge = sx_edge(uv, 2.0);
    q_col = sx_hsvAdj(q_col, (fx_hash(q_id * 2.3 + seed) - 0.5) * hueVar * 2.0, colorBoost);
    q_col *= 1.0 - edgeDarken * clamp(q_edge * 2.2, 0.0, 0.75);
    float q_canvas = fx_noise(uv * canvasScale) * fx_noise(uv * canvasScale * 0.37 + 9.0);
    q_col *= 1.0 - canvasAmt * (0.5 - q_canvas) - dryBrush * 0.25 * step(0.72, fx_hash(q_id + q_jit));
    q_col += (q_col - fx_straight(fx_blur_src(uv, sharpenWidth * 60.0, 16)).rgb) * sharpen * 0.35;
    q_col *= 1.0 + lightDir * q_across * 0.12;
    vec3 q_res = mix(q_src.rgb, q_col, clamp(q_shape * paintOpacity + ((keepEdges > 0.5) ? 0.35 : 0.0), 0.0, 1.0));
    if (style > 1.5 && style < 2.5) q_res = mix(q_res, vec3(0.92), 0.18);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=64)

add("etching", "S_Etching", "Sapphire Stylize",
    "Etching / lithograph look: two sets of lines of varying thickness driven by image brightness.",
    [
        F("linesFreq", "Lines Frequency", 50, 1, 300),
        F("lines1Freq", "Lines1 Frequency", 1, 0, 4),
        F("lines2Freq", "Lines2 Frequency", 1, 0, 4),
        A("linesAngle", "Lines Angle (deg)", 0),
        A("lines1Angle", "Lines1 Angle (deg)", 30),
        A("lines2Angle", "Lines2 Angle (deg)", -20),
        Pt("linesShift", "Lines Shift", [0.5, 0.5]),
        F("linesSharp", "Lines Sharpness", 4, 0.2, 16),
        F("waveAmp", "Wave Amp", 0.1, 0, 1),
        F("warpAmp", "Warp Amp", 0.04, -0.5, 0.5),
        F("warpSmooth", "Warp Smooth", 0.4, 0, 2),
        F("smoothSource", "Smooth Source", 0.2, 0, 2),
        C("color1", "Color1", "#FFFFFF"),
        C("color2", "Color2", "#14100C"),
        F("edgesScale", "Edges Scale", 0.5, 0, 3),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("contrastAdj", "Contrast Adjust", 1.1, 0, 3),
        B("invertLines", "Invert", False),
        F("paperAmt", "Paper Texture", 0.25, 0, 1),
        F("seed", "Seed", 0.17, 0, 10),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_etchLine(vec2 q_uv, float q_freq, float q_ang, float q_lum) {
    vec2 q_d = vec2(cos(q_ang), sin(q_ang));
    vec2 q_p = q_uv - linesShift;
    float q_warp = warpAmp * (fx_fbm(q_uv * (2.0 + warpSmooth * 4.0) + seed * 43.0, 3) - 0.5);
    float q_coord = dot(q_p, q_d) * q_freq + q_warp * q_freq
                  + waveAmp * sin(dot(q_p, vec2(-q_d.y, q_d.x)) * q_freq * 0.35);
    float q_phase = fract(q_coord);
    float q_width = clamp(1.0 - q_lum, 0.0, 1.0) * 0.92;
    return smoothstep(q_width + 0.5 / linesSharp, q_width - 0.5 / linesSharp, abs(q_phase - 0.5) * 2.0);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_base = q_src.rgb;
    if (smoothSource > 0.001)
        q_base = fx_straight(fx_blur_src(uv, smoothSource * 26.0, 28)).rgb;
    float q_lum = pow(clamp(sx_lum(q_base), 0.0, 1.0), 1.0 / max(gammaAdj, 0.05));
    q_lum = clamp((q_lum - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    if (invertLines > 0.5) q_lum = 1.0 - q_lum;
    float q_l1 = sx_etchLine(uv, linesFreq * lines1Freq, linesAngle + lines1Angle, q_lum);
    float q_l2 = sx_etchLine(uv, linesFreq * lines2Freq, linesAngle + lines2Angle,
                             clamp(q_lum * 1.35 - 0.18, 0.0, 1.0));
    float q_ink = clamp(max(q_l1, q_l2) + sx_edge(uv, 2.0) * edgesScale * 0.7, 0.0, 1.0);
    float q_paper = 1.0 - paperAmt * 0.35 * fx_noise(uv * 420.0 + seed);
    vec3 q_res = mix(color1.rgb * q_paper, color2.rgb, q_ink);
    return sx_maskMix(fx_out(vec4(q_res, q_src.a)), uv);
}
""", margin=32)

add("crosshatch", "S_Crosshatch", "Sapphire Stylize",
    "Pen-sketch crosshatching: four luma bands each get a different overlapping stroke pattern.",
    [
        F("frequency", "Frequency", 60, 2, 300),
        F("strokeWidth", "Stroke Width", 0.45, 0.02, 1),
        A("angle1", "Angle 1 (deg)", 25), A("angle2", "Angle 2 (deg)", -35),
        A("angle3", "Angle 3 (deg)", 70), A("angle4", "Angle 4 (deg)", -80),
        F("band1", "Band 1 Threshold", 0.75, 0, 1),
        F("band2", "Band 2 Threshold", 0.55, 0, 1),
        F("band3", "Band 3 Threshold", 0.35, 0, 1),
        F("band4", "Band 4 Threshold", 0.18, 0, 1),
        C("inkColor", "Ink Color", "#1A1512"),
        C("paperColor", "Paper Color", "#F5EFE2"),
        F("smoothSource", "Smooth Source", 0.3, 0, 2),
        F("edgeAmt", "Edge Amount", 0.6, 0, 3),
        F("wobble", "Stroke Wobble", 0.35, 0, 2),
        F("paperAmt", "Paper Texture", 0.3, 0, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        B("colorInk", "Use Source Color", False),
        F("seed", "Seed", 0.41, 0, 10),
        F("inkOpacity", "Ink Opacity", 0.92, 0, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_hatch(vec2 q_uv, float q_ang, float q_off) {
    vec2 q_d = vec2(cos(q_ang), sin(q_ang));
    float q_w = wobble * (fx_fbm(q_uv * 9.0 + seed * 37.0 + q_off, 3) - 0.5);
    float q_phase = fract(dot(q_uv, q_d) * frequency + q_w + q_off);
    return smoothstep(strokeWidth + 0.12, strokeWidth - 0.12, abs(q_phase - 0.5) * 2.0);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_base = smoothSource > 0.001
        ? fx_straight(fx_blur_src(uv, smoothSource * 24.0, 28)).rgb : q_src.rgb;
    float q_lum = pow(clamp(sx_lum(q_base), 0.0, 1.0), 1.0 / max(gammaAdj, 0.05));
    float q_ink = 0.0;
    q_ink = max(q_ink, sx_hatch(uv, angle1, 0.0) * smoothstep(band1 + 0.08, band1 - 0.08, q_lum));
    q_ink = max(q_ink, sx_hatch(uv, angle2, 0.37) * smoothstep(band2 + 0.08, band2 - 0.08, q_lum));
    q_ink = max(q_ink, sx_hatch(uv, angle3, 0.61) * smoothstep(band3 + 0.08, band3 - 0.08, q_lum));
    q_ink = max(q_ink, sx_hatch(uv, angle4, 0.83) * smoothstep(band4 + 0.08, band4 - 0.08, q_lum));
    q_ink = clamp(q_ink + sx_edge(uv, 2.0) * edgeAmt * 0.8, 0.0, 1.0) * inkOpacity;
    vec3 q_inkCol = (colorInk > 0.5) ? q_src.rgb * 0.55 : inkColor.rgb;
    float q_paper = 1.0 - paperAmt * 0.3 * fx_noise(uv * 380.0 + seed);
    vec3 q_res = mix(paperColor.rgb * q_paper, q_inkCol, q_ink);
    return sx_maskMix(fx_out(vec4(q_res, q_src.a)), uv);
}
""", margin=32)

add("posterize", "S_Posterize", "Sapphire Stylize",
    "Posterize with per-channel levels, smoothing, edge outlines and colour palette shifting.",
    [
        I("levels", "Levels", 6, 2, 32),
        I("levelsRed", "Levels Red", 6, 2, 32),
        I("levelsGreen", "Levels Green", 6, 2, 32),
        I("levelsBlue", "Levels Blue", 6, 2, 32),
        B("perChannel", "Per Channel", False),
        F("smoothAmt", "Smooth Amount", 0.35, 0, 2),
        F("edgeAmt", "Edge Amount", 0.45, 0, 3),
        C("edgeColor", "Edge Color", "#101010"),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("satBoost", "Saturation Boost", 1.2, 0, 3),
        A("hueShift", "Hue Shift (deg)", 0),
        F("ditherAmt", "Dither Amount", 0.25, 0, 1),
        F("ditherScale", "Dither Scale (px)", 2, 0.5, 12),
        E("mode", "Mode", ["RGB", "Luma", "HSV Value", "Alpha"], 0),
        F("threshold", "Threshold Offset", 0.0, -0.5, 0.5),
        B("invert", "Invert", False),
        F("contrastAdj", "Contrast Adjust", 1.05, 0, 3),
        F("seed", "Seed", 0.07, 0, 10),
        F("softLevels", "Level Softness", 0.15, 0, 1),
        F("paletteShift", "Palette Shift", 0.0, -1, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_post(float q_v, float q_levels) {
    float q_n = max(q_levels - 1.0, 1.0);
    float q_x = clamp(q_v + threshold, 0.0, 1.0) * q_n;
    float q_f = floor(q_x);
    float q_t = smoothstep(0.5 - softLevels * 0.5, 0.5 + softLevels * 0.5, fract(q_x));
    return clamp((q_f + q_t) / q_n, 0.0, 1.0);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_base = smoothAmt > 0.001
        ? fx_straight(fx_blur_src(uv, smoothAmt * 22.0, 28)).rgb : q_src.rgb;
    float q_dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.5)) + seed * 53.0) - 0.5)
                 * ditherAmt / max(float(levels), 2.0);
    vec3 q_c = pow(clamp(q_base, 0.0, 1.0), vec3(1.0 / max(gammaAdj, 0.05))) + q_dith;
    vec3 q_res;
    if (mode < 0.5) {
        vec3 q_lv = (perChannel > 0.5) ? vec3(float(levelsRed), float(levelsGreen), float(levelsBlue))
                               : vec3(float(levels));
        q_res = vec3(sx_post(q_c.r, q_lv.r), sx_post(q_c.g, q_lv.g), sx_post(q_c.b, q_lv.b));
    } else if (mode < 1.5) {
        float q_l = sx_post(sx_lum(q_c), float(levels));
        q_res = q_c * (q_l / max(sx_lum(q_c), 0.001));
    } else if (mode < 2.5) {
        vec3 q_h = fx_rgb2hsv(clamp(q_c, 0.0, 1.0));
        q_h.z = sx_post(q_h.z, float(levels));
        q_h.y = sx_post(q_h.y, float(levels));
        q_res = fx_hsv2rgb(q_h);
    } else {
        q_res = q_c;
    }
    float q_a = mode > 2.5 ? sx_post(q_src.a, float(levels)) : q_src.a;
    q_res = sx_hsvAdj(q_res, hueShift + paletteShift * 1.2, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    if (invert > 0.5) q_res = 1.0 - q_res;
    float q_edge = clamp(sx_edge(uv, 2.0) * edgeAmt * 2.4, 0.0, 1.0);
    q_res = mix(q_res, edgeColor.rgb, q_edge);
    return sx_maskMix(fx_out(vec4(q_res, q_a)), uv);
}
""", margin=32)

add("film-burn", "S_FilmBurn", "Sapphire Stylize",
    "Film not moving through the camera: light-leak flashes, leader, sprocket edges, scratches, hairs, dust and grain.",
    [
        B("flash1", "Flash1", True), B("flash2", "Flash2", True), B("flash3", "Flash3", True),
        B("leader", "Leader", False), B("writing", "Writing", False), B("edges", "Edges", False),
        B("scratches", "Scratches", True), B("hairsStains", "Hairs And Stains", True),
        B("dust", "Dust", True), B("grainOn", "Grain", True),
        F("size1", "Size1", 1.5, 0, 6), F("stretch1", "Stretch1", 1.7, 0, 6),
        F("brightness1", "Brightness1", 1.1, -2, 5),
        C("innerColor1", "Inner Color1", "#FFF3D0"),
        C("outerColor1", "Outer Color1", "#FF5626"),
        E("shape1", "Shape1", ["Circle", "Polygon", "Rectangle"], 0),
        F("flashSpeed", "Flash Speed", 0.7, 0, 5),
        E("edgesStyle", "Edges Style", ["Sprockets Vertical", "Sprockets Horizontal", "Frame Line", "None"], 0),
        F("scratchFreq", "Scratches Rough Freq", 150, 1, 600),
        F("scratchAmt", "Scratches Amount", 0.7, 0, 3),
        F("gaps", "Gaps", 0.11, 0, 1),
        F("hairsAmt", "Hairs Amount", 1.5, 0, 5),
        F("hairsPersist", "Hairs Persistence", 4.5, 0.1, 20),
        F("dustAmt", "Dust Amount", 0.8, 0, 4),
        F("grainAmt", "Grain Amount", 0.5, 0, 3),
        F("seed", "Seed", 0.125, 0, 10),
        F("burnAmount", "Burn Amount", 1.0, 0, 3),
        F("warmth", "Warmth", 0.5, -1, 2),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec3 sx_flash(vec2 q_uv, float q_id, float q_on) {
    if (q_on < 0.5) return vec3(0.0);
    float q_t = aurea.time.x * flashSpeed + q_id * 3.71 + seed * 19.0;
    float q_env = pow(0.5 + 0.5 * sin(q_t * 2.3 + fx_fbm(vec2(q_t * 0.4, q_id), 3) * 6.0), 3.0);
    vec2 q_pos = vec2(fx_hash(vec2(q_id, seed * 71.0)), fx_hash(vec2(q_id * 2.9, seed * 31.0)));
    q_pos = mix(vec2(0.5), q_pos, 0.85);
    vec2 q_d = (q_uv - q_pos) * vec2(1.0, stretch1);
    float q_dist = shape1 < 0.5 ? length(q_d)
                 : shape1 < 1.5 ? max(abs(q_d.x) * 0.87 + abs(q_d.y) * 0.5, abs(q_d.y))
                 : max(abs(q_d.x), abs(q_d.y));
    float q_k = exp(-pow(q_dist / max(size1 * 0.34, 0.01), 2.2)) * q_env;
    vec3 q_col = mix(outerColor1.rgb, innerColor1.rgb, clamp(q_k * 1.6, 0.0, 1.0));
    return q_col * q_k * brightness1;
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_res = q_src.rgb;
    q_res += (sx_flash(uv, 1.0, (flash1 > 0.5) ? 1.0 : 0.0)
            + sx_flash(uv, 2.0, (flash2 > 0.5) ? 1.0 : 0.0) * 0.8
            + sx_flash(uv, 3.0, (flash3 > 0.5) ? 1.0 : 0.0) * 0.65) * burnAmount;
    q_res *= vec3(1.0 + warmth * 0.12, 1.0, 1.0 - warmth * 0.14);
    if (leader > 0.5) {
        float q_band = smoothstep(0.16, 0.13, abs(uv.y - 0.5));
        q_res = mix(q_res, vec3(0.92, 0.88, 0.78), q_band * 0.85);
        float q_num = step(0.72, fx_hash(floor(vec2(uv.x * 14.0, uv.y * 3.0)) + seed));
        q_res *= 1.0 - q_band * q_num * 0.5;
    }
    if (writing > 0.5) {
        float q_line = smoothstep(0.012, 0.004, abs(fract(uv.y * 9.0 + fx_fbm(uv * 6.0 + seed, 3) * 0.4) - 0.5) / 9.0);
        float q_words = step(0.45, fx_fbm(vec2(uv.x * 22.0, floor(uv.y * 9.0) * 3.1) + seed * 13.0, 2));
        q_res = mix(q_res, vec3(0.1, 0.08, 0.2), q_line * q_words * 0.55);
    }
    if (edges > 0.5 && edgesStyle < 2.5) {
        float q_axis = edgesStyle < 0.5 ? uv.y : uv.x;
        float q_side = edgesStyle < 0.5 ? min(uv.x, 1.0 - uv.x) : min(uv.y, 1.0 - uv.y);
        float q_hole = smoothstep(0.028, 0.02, abs(fract(q_axis * 9.0) - 0.5) / 9.0)
                     * smoothstep(0.055, 0.04, q_side);
        q_res = mix(q_res, vec3(0.03), smoothstep(0.045, 0.035, q_side) * 0.9);
        q_res += vec3(0.85) * q_hole;
    } else if (edges > 0.5) {
        float q_frame = smoothstep(0.02, 0.012, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
        q_res = mix(q_res, vec3(0.04), q_frame * 0.85);
    }
    if (scratches > 0.5) {
        float q_colId = floor(uv.x * scratchFreq);
        float q_on = step(1.0 - scratchAmt * 0.06, fx_hash(vec2(q_colId, seed * 41.0)));
        float q_gap = step(gaps, fx_fbm(vec2(q_colId * 0.13, uv.y * 7.0 - aurea.time.x * 1.7), 2));
        float q_line = smoothstep(0.35, 0.05, abs(fract(uv.x * scratchFreq) - 0.5));
        q_res += vec3(0.75, 0.72, 0.65) * q_on * q_gap * q_line * 0.5;
        q_res -= vec3(0.3) * step(0.985, fx_hash(vec2(q_colId, 7.7))) * q_line * q_gap;
    }
    if (hairsStains > 0.5) {
        float q_frame = floor(aurea.time.y / max(hairsPersist, 0.1));
        float q_h = fx_fbm(vec2(uv.x * 90.0, uv.y * 5.0) + q_frame * 17.0 + seed * 23.0, 3);
        float q_hair = smoothstep(0.78, 0.86, q_h) * hairsAmt * 0.4;
        float q_stain = smoothstep(0.72, 0.95, fx_fbm(uv * 4.0 + q_frame + seed, 3)) * 0.3;
        q_res *= 1.0 - clamp(q_hair + q_stain, 0.0, 0.8);
    }
    if (dust > 0.5) {
        vec2 q_dp = floor(uv * vec2(180.0, 180.0 * aurea.region.w / max(aurea.region.z, 1.0))
                    + floor(aurea.time.y) * 7.0);
        float q_d = step(1.0 - dustAmt * 0.004, fx_hash(q_dp + seed * 59.0));
        q_res = mix(q_res, vec3(0.06), q_d * 0.8);
        q_res += vec3(0.8) * step(1.0 - dustAmt * 0.0015, fx_hash(q_dp * 1.37 + seed)) * 0.7;
    }
    if (grainOn > 0.5) {
        float q_n = fx_hash(floor(fx_px(uv) / 1.6) + floor(aurea.time.y) * 11.3 + seed) - 0.5;
        q_res += q_n * grainAmt * 0.22;
    }
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=64)

add("vhs-damage", "S_VHSDamage", "Sapphire Stylize",
    "Analog tape artifacts: downsampling, chroma/luma degradation, streaks, sparkles, tracking noise and head-switching.",
    [
        B("downsample", "Downsample", True),
        F("downRes", "Downsample Resolution", 720, 60, 2160),
        B("combing", "Interlaced Combing", False),
        B("colorStyle", "Color Style", True),
        F("lutStrength", "Lut Strength", 0.45, 0, 1),
        F("chromaShift", "Chroma Shift (px)", 3, -30, 30),
        F("chromaBlur", "Chroma Blur (px)", 9, 0, 60),
        B("streaksOn", "Streaks", True),
        F("streaksAmt", "Streaks Amount", 0.8, 0, 10),
        F("streaksOpacity", "Streaks Opacity", 0.9, 0, 10),
        F("streaksFreq", "Streaks Frequency", 960, 10, 3000),
        B("sparklesOn", "Sparkles", True),
        F("sparklesAmt", "Sparkles Amount", 1.2, 0, 10),
        F("trackingAmt", "Tracking Amount", 0.45, 0, 3),
        F("trackingPos", "Tracking Position", 0.82, 0, 1),
        F("headSwitch", "Head Switching", 0.6, 0, 3),
        F("noiseAmt", "Tape Noise", 0.4, 0, 3),
        F("wobble", "Horizontal Wobble", 0.35, 0, 3),
        F("rollBar", "Roll Bar", 0.25, 0, 2),
        F("satLoss", "Saturation Loss", 0.35, 0, 1),
        F("lumaSmear", "Luma Smear (px)", 4, 0, 40),
        F("seed", "Seed", 0.31, 0, 10),
        F("dropouts", "Dropouts", 0.4, 0, 3),
        F("edgeRing", "Edge Ringing", 0.3, 0, 2),
        F("speed", "Speed", 1.0, 0, 4),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    float q_t = aurea.time.x * speed;
    vec2 q_uv = uv;
    float q_row = floor(uv.y * 480.0);
    q_uv.x += wobble * 0.004 * (fx_noise(vec2(q_row * 0.11, q_t * 3.0 + seed * 17.0)) - 0.5);
    float q_track = exp(-pow((uv.y - trackingPos) * 14.0, 2.0)) * trackingAmt;
    q_uv.x += q_track * 0.03 * (fx_hash(vec2(q_row, floor(aurea.time.y))) - 0.5);
    if (downsample > 0.5) {
        vec2 q_res = vec2(downRes * aurea.region.z / max(aurea.region.w, 1.0), downRes);
        q_uv = (floor(q_uv * q_res) + 0.5) / q_res;
    }
    if (combing > 0.5) {
        float q_field = mod(floor(uv.y * aurea.region.w) + floor(aurea.time.y), 2.0);
        q_uv.x += (q_field - 0.5) * 0.006;
    }
    vec4 q_c = sx_srcS(q_uv);
    vec3 q_chroma = fx_straight(fx_blur_src(q_uv + fx_uv(vec2(chromaShift, 0.0)), chromaBlur, 24)).rgb;
    float q_lum = sx_lum(q_c.rgb);
    vec3 q_res = vec3(q_lum) + (q_chroma - vec3(sx_lum(q_chroma))) * (1.0 - satLoss);
    vec3 q_smear = fx_straight(fx_blur_src(q_uv - fx_uv(vec2(lumaSmear, 0.0)), lumaSmear, 16)).rgb;
    q_res = mix(q_res, q_smear, 0.3);
    q_res += (q_c.rgb - q_smear) * edgeRing * 0.5;
    if (colorStyle > 0.5) {
        vec3 q_vhs = q_res * vec3(1.06, 0.97, 1.1) + vec3(0.015, 0.0, 0.03);
        q_vhs = mix(vec3(sx_lum(q_vhs)), q_vhs, 0.82);
        q_res = mix(q_res, q_vhs, lutStrength);
    }
    if (streaksOn > 0.5) {
        float q_s = fx_hash(vec2(floor(uv.y * streaksFreq / 8.0), floor(aurea.time.y * 2.0) + seed * 29.0));
        float q_line = step(1.0 - streaksAmt * 0.05, q_s)
                     * smoothstep(0.4, 0.0, abs(fract(uv.y * streaksFreq / 8.0) - 0.5));
        q_res += vec3(0.8, 0.82, 0.9) * q_line * streaksOpacity * 0.35;
    }
    if (sparklesOn > 0.5) {
        vec2 q_sp = floor(uv * vec2(320.0, 240.0) + floor(aurea.time.y) * 13.0);
        q_res += vec3(step(1.0 - sparklesAmt * 0.002, fx_hash(q_sp + seed * 67.0))) * 0.85;
    }
    float q_head = smoothstep(0.94, 1.0, uv.y) * headSwitch;
    q_res = mix(q_res, vec3(fx_hash(vec2(floor(uv.x * 200.0), floor(aurea.time.y)))), q_head * 0.55);
    q_res += q_track * 0.35 * vec3(fx_hash(vec2(q_row, floor(aurea.time.y * 3.0))));
    float q_roll = exp(-pow((fract(uv.y - q_t * 0.07) - 0.5) * 6.0, 2.0)) * rollBar;
    q_res *= 1.0 - q_roll * 0.35;
    float q_drop = step(1.0 - dropouts * 0.01,
                     fx_hash(vec2(floor(uv.y * 220.0), floor(aurea.time.y * 1.5) + seed)));
    q_res = mix(q_res, vec3(0.75), q_drop * 0.6);
    q_res += (fx_hash(floor(fx_px(uv) / 2.0) + floor(aurea.time.y) * 9.1 + seed) - 0.5) * noiseAmt * 0.16;
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_c.a)), uv);
}
""", margin=64)

add("ultragrain", "S_UltraGrain", "Sapphire Stylize",
    "Simulated digital camera grain: per-channel amplitude/blur, tonal response curves for darks, mids and lights.",
    [
        F("grainAmp", "Grain Amp", 1, 0, 5),
        F("grainSize", "Grain Size", 1, 0.05, 8),
        F("grainBlur", "Grain Blur", 0.35, 0, 3),
        F("ampRed", "Grain Amp Red", 1.1, 0, 5),
        F("ampGreen", "Grain Amp Green", 0.9, 0, 5),
        F("ampBlue", "Grain Amp Blue", 1.2, 0, 5),
        F("blurRed", "Grain Blur Red", 0.57, 0, 3),
        F("blurGreen", "Grain Blur Green", 0.45, 0, 3),
        F("blurBlue", "Grain Blur Blue", 0.65, 0, 3),
        F("ampDarks", "Grain Amp Darks", 0.37, 0, 2),
        F("ampMids", "Grain Amp Mids", 1.0, 0, 2),
        F("ampLights", "Grain Amp Lights", 0.55, 0, 2),
        F("midPos", "Midtone Pos", 0.27, 0, 1),
        B("grainMono", "Grain Mono", False),
        F("seed", "Grain Seed", 0.123, 0, 10),
        F("grainSat", "Grain Saturation", 0.7, 0, 2),
        F("clump", "Clumping", 0.35, 0, 2),
        F("clumpScale", "Clump Scale", 6, 0.5, 40),
        B("animated", "Animated", True),
        F("animSpeed", "Animation Speed", 1.0, 0, 4),
        E("response", "Response", ["Camera", "Film", "Flat", "Shadow Heavy"], 0),
        F("softClip", "Soft Clip", 0.6, 0, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_grainNoise(vec2 q_p, float q_blur, float q_off) {
    float q_a = fx_hash(q_p + q_off);
    float q_b = fx_noise(q_p * 0.5 + q_off);
    return mix(q_a, q_b, clamp(q_blur, 0.0, 1.0)) - 0.5;
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_frame = (animated > 0.5) ? floor(aurea.time.y * animSpeed) : 0.0;
    vec2 q_p = fx_px(uv) / max(grainSize, 0.05);
    float q_cl = 1.0 + clump * (fx_fbm(uv * clumpScale + seed * 19.0, 3) - 0.5) * 1.6;
    vec3 q_n;
    q_n.r = sx_grainNoise(q_p, grainBlur * blurRed, seed * 101.0 + q_frame * 13.7);
    q_n.g = sx_grainNoise(q_p, grainBlur * blurGreen, seed * 211.0 + q_frame * 17.3);
    q_n.b = sx_grainNoise(q_p, grainBlur * blurBlue, seed * 307.0 + q_frame * 23.9);
    if (grainMono > 0.5) q_n = vec3(q_n.g);
    q_n = mix(vec3(sx_lum(q_n + 0.5) - 0.5), q_n, grainSat);
    float q_lum = clamp(sx_lum(q_src.rgb), 0.0, 1.0);
    float q_darkW = smoothstep(midPos, 0.0, q_lum);
    float q_lightW = smoothstep(midPos, 1.0, q_lum);
    float q_midW = clamp(1.0 - q_darkW - q_lightW, 0.0, 1.0);
    float q_resp = ampDarks * q_darkW + ampMids * q_midW + ampLights * q_lightW;
    if (response > 2.5) q_resp *= 1.0 - q_lum * 0.6;
    else if (response > 1.5) q_resp = 1.0;
    else if (response > 0.5) q_resp *= 0.55 + 0.9 * sin(q_lum * 3.14159265);
    vec3 q_amp = vec3(ampRed, ampGreen, ampBlue) * grainAmp * q_resp * q_cl * 0.16;
    vec3 q_res = q_src.rgb + q_n * q_amp * 2.0;
    q_res = mix(q_res, q_res / (1.0 + max(q_res - 1.0, 0.0)), softClip * step(1.0, sx_lum(q_res)));
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=32)

add("edge-detect", "S_EdgeDetect", "Sapphire Stylize",
    "Edge detection with width, threshold, colourised edges over a dimmed or black background.",
    [
        F("edgeWidth", "Edge Width (px)", 2.5, 0.2, 30),
        F("threshold", "Threshold", 0.08, 0, 1),
        F("edgeBright", "Edge Brightness", 1.6, 0, 8),
        C("edgeColor", "Edge Color", "#FFFFFF"),
        B("colorEdges", "Color Edges", True),
        F("smoothAmt", "Smooth Amount", 0.3, 0, 2),
        F("bgAmt", "Background Amount", 0.25, 0, 2),
        B("invert", "Invert", False),
        E("mode", "Mode", ["Gradient", "Laplacian", "Sobel Color", "Alpha Edge"], 0),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("softness", "Edge Softness", 0.35, 0.01, 1),
        F("glowAmt", "Edge Glow", 0.4, 0, 3),
        F("direction", "Direction Bias", 0.0, -1, 1),
        A("dirAngle", "Direction Angle (deg)", 0),
        F("satBoost", "Saturation Boost", 1.3, 0, 3),
        F("seed", "Seed", 0.03, 0, 10),
        F("noiseAmt", "Noise Amount", 0.0, 0, 1),
        F("dilate", "Dilate (px)", 0, -10, 30),
        B("keepAlpha", "Keep Alpha", True),
        F("contrastAdj", "Contrast Adjust", 1.1, 0, 3),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec2 q_o = fx_uv(vec2(edgeWidth + dilate));
    vec3 q_c = smoothAmt > 0.001 ? fx_straight(fx_blur_src(uv, smoothAmt * 18.0, 24)).rgb : q_src.rgb;
    vec3 q_x = fx_straight(fx_src(uv + vec2(q_o.x, 0.0))).rgb - fx_straight(fx_src(uv - vec2(q_o.x, 0.0))).rgb;
    vec3 q_y = fx_straight(fx_src(uv + vec2(0.0, q_o.y))).rgb - fx_straight(fx_src(uv - vec2(0.0, q_o.y))).rgb;
    vec3 q_edgeCol = sqrt(q_x * q_x + q_y * q_y);
    float q_edge = sx_lum(q_edgeCol);
    if (mode > 0.5 && mode < 1.5) {
        vec3 q_lap = fx_straight(fx_src(uv + vec2(q_o.x, 0.0))).rgb + fx_straight(fx_src(uv - vec2(q_o.x, 0.0))).rgb
                   + fx_straight(fx_src(uv + vec2(0.0, q_o.y))).rgb + fx_straight(fx_src(uv - vec2(0.0, q_o.y))).rgb
                   - 4.0 * q_c;
        q_edgeCol = abs(q_lap); q_edge = sx_lum(q_edgeCol);
    } else if (mode > 2.5) {
        q_edge = abs(fx_src(uv + vec2(q_o.x, 0.0)).a - fx_src(uv - vec2(q_o.x, 0.0)).a)
               + abs(fx_src(uv + vec2(0.0, q_o.y)).a - fx_src(uv - vec2(0.0, q_o.y)).a);
        q_edgeCol = vec3(q_edge);
    }
    vec2 q_g = sx_grad(uv, edgeWidth);
    float q_dirK = 1.0 + direction * dot(normalize(q_g + vec2(1e-5)), fx_dir(dirAngle));
    q_edge = smoothstep(threshold, threshold + softness, q_edge * q_dirK);
    q_edge = pow(clamp(q_edge, 0.0, 1.0), 1.0 / max(gammaAdj, 0.05));
    vec3 q_ec = (colorEdges > 0.5) ? sx_hsvAdj(q_edgeCol * 2.2, 0.0, satBoost) : edgeColor.rgb;
    if (mode > 1.5 && mode < 2.5) q_ec = vec3(abs(q_x.r), abs(q_y.g), q_edge);
    vec3 q_res = q_src.rgb * bgAmt + q_ec * q_edge * edgeBright;
    vec4 q_glow = fx_straight(fx_blur_src(uv, 26.0, 24));
    q_res += q_glow.rgb * glowAmt * q_edge * 0.4;
    q_res += (fx_hash(floor(fx_px(uv)) + seed * 71.0) - 0.5) * noiseAmt * 0.3;
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 4.0);
    if (invert > 0.5) q_res = clamp(1.0 - q_res, 0.0, 1.0);
    float q_a = (keepAlpha > 0.5) ? q_src.a : clamp(q_edge + bgAmt * q_src.a, 0.0, 1.0);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_a)), uv);
}
""", margin=64)

add("grunge", "S_Grunge", "Sapphire Stylize",
    "Grunge texture overlay: stains, scratches, vignette dirt and desaturated contrast.",
    [
        F("amount", "Amount", 0.85, 0, 3),
        F("scale", "Texture Scale", 3.2, 0.2, 20),
        F("contrastAdj", "Contrast", 1.25, 0, 3),
        F("satLoss", "Saturation Loss", 0.45, 0, 1),
        C("stainColor", "Stain Color", "#4A3620"),
        F("stainAmt", "Stain Amount", 0.6, 0, 2),
        F("scratchAmt", "Scratch Amount", 0.5, 0, 2),
        F("dirtAmt", "Dirt Amount", 0.55, 0, 2),
        F("edgeDirt", "Edge Dirt", 0.7, 0, 2),
        F("grainAmt", "Grain Amount", 0.4, 0, 2),
        F("seed", "Seed", 0.61, 0, 10),
        F("roughness", "Roughness", 0.65, 0, 1),
        I("octaves", "Octaves", 5, 1, 8),
        F("warpAmt", "Warp Amount", 0.5, 0, 2),
        F("brightnessAdj", "Brightness", 0.94, 0, 3),
        F("fadeAmt", "Fade Amount", 0.18, 0, 1),
        E("blendStyle", "Blend Style", ["Multiply", "Overlay", "Soft Light", "Normal"], 0),
        F("crackAmt", "Crack Amount", 0.35, 0, 2),
        F("rustAmt", "Rust Amount", 0.3, 0, 2),
        C("rustColor", "Rust Color", "#8A4A22"),
        F("animSpeed", "Animation Speed", 0.0, 0, 2),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_t = aurea.time.x * animSpeed;
    vec2 q_p = uv * scale + seed * 37.0 + q_t * 0.05;
    q_p += warpAmt * vec2(fx_fbm(q_p * 0.7, 3), fx_fbm(q_p * 0.7 + 13.1, 3)) - warpAmt * 0.5;
    float q_tex = fx_fbm(q_p, int(octaves)) * 0.5 + 0.5;
    float q_tex2 = fx_fbm(q_p * 3.7 + 7.3, 4) * 0.5 + 0.5;
    float q_grime = clamp((1.0 - q_tex) * stainAmt + (1.0 - q_tex2) * dirtAmt * 0.7, 0.0, 1.6);
    float q_edgeD = smoothstep(0.32, 0.0, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
    q_grime += q_edgeD * edgeDirt * (0.4 + 0.6 * q_tex2);
    float q_scratch = smoothstep(0.93, 0.995, fx_noise(vec2(uv.x * 340.0, uv.y * 3.0) + seed * 91.0))
                    * scratchAmt;
    vec2 q_vid; float q_vedge;
    float q_vor = fx_voronoi(uv * scale * 2.4 + seed * 13.0, q_vid, q_vedge);
    float q_crack = smoothstep(0.09, 0.015, q_vedge) * crackAmt * step(0.4, fx_hash(q_vid + seed));
    vec3 q_res = sx_hsvAdj(q_src.rgb, 0.0, 1.0 - satLoss);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0) * brightnessAdj;
    q_res = mix(q_res, vec3(0.72, 0.68, 0.6), fadeAmt * (1.0 - sx_lum(q_res)));
    vec3 q_stained = mix(q_res, stainColor.rgb, clamp(q_grime, 0.0, 1.0) * 0.75);
    q_stained = mix(q_stained, rustColor.rgb, clamp(q_tex2 - 0.62, 0.0, 1.0) * rustAmt);
    if (blendStyle < 0.5) q_res = mix(q_res, q_stained * (0.55 + q_tex * 0.7), amount);
    else if (blendStyle < 1.5) q_res = mix(q_res, fx_blend(q_res, q_stained, 4.0), amount);
    else if (blendStyle < 2.5) q_res = mix(q_res, fx_blend(q_res, q_stained, 5.0), amount);
    else q_res = mix(q_res, q_stained, clamp(amount, 0.0, 1.0));
    q_res *= 1.0 - clamp(q_scratch * 0.6 + q_crack * 0.55, 0.0, 0.85);
    q_res += vec3(0.8) * q_scratch * 0.25;
    q_res *= 1.0 - roughness * 0.25 * (q_tex2 - 0.5);
    q_res += (fx_hash(floor(fx_px(uv) / 1.7) + floor(aurea.time.y) * 7.7 + seed) - 0.5) * grainAmt * 0.18;
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=32)

add("pixel-sort", "S_PixelSort", "Sapphire Stylize",
    "Pixel sorting: bright pixels streak along a direction past a threshold, classic glitch-art look.",
    [
        F("threshold", "Threshold", 0.45, 0, 1),
        F("sortLength", "Sort Length", 0.32, 0, 1.5),
        A("direction", "Direction (deg)", 90),
        E("mode", "Mode", ["Bright Streaks", "Dark Streaks", "Edge Streaks", "Column Shift"], 0),
        F("amount", "Amount", 1.0, 0, 2),
        F("softness", "Threshold Softness", 0.18, 0.01, 1),
        F("falloff", "Falloff", 1.5, 0.2, 6),
        F("jitter", "Jitter Amount", 0.3, 0, 2),
        F("seed", "Seed", 0.19, 0, 10),
        F("animSpeed", "Animation Speed", 0.25, -3, 3),
        F("satBoost", "Saturation Boost", 1.15, 0, 3),
        F("glowAmt", "Streak Glow", 0.3, 0, 2),
        B("reverse", "Reverse", False),
        F("bandFreq", "Band Frequency", 90, 2, 400),
        F("bandAmt", "Band Amount", 0.25, 0, 1),
        F("chromaShift", "Chroma Shift (px)", 2, -30, 30),
        F("contrastAdj", "Contrast Adjust", 1.08, 0, 3),
        I("steps", "Sort Steps", 24, 4, 48),
        F("maskBlur", "Sort Mask Blur (px)", 6, 0, 60),
        A("hueShift", "Hue Shift (deg)", 0),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec2 q_dir = fx_dir(direction) * ((reverse > 0.5) ? -1.0 : 1.0);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_band = fx_hash(vec2(floor(dot(uv, q_perp) * bandFreq), seed * 43.0));
    float q_jit = 1.0 + jitter * (q_band - 0.5) * 1.6;
    vec3 q_best = q_src.rgb;
    float q_bestK = -1.0;
    float q_anim = fract(aurea.time.x * animSpeed) * 0.15;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= steps) break;
        float q_t = float(q_i) / float(max(steps - 1, 1));
        vec2 q_p = uv - q_dir * (q_t * sortLength * q_jit + q_anim * q_t);
        vec4 q_s = fx_src(q_p);
        float q_l = sx_lum(q_s.rgb);
        float q_k = mode < 0.5 ? sx_thresh(q_l, threshold, softness)
                  : mode < 1.5 ? sx_thresh(1.0 - q_l, threshold, softness)
                  : mode < 2.5 ? sx_thresh(sx_edge(q_p, 2.0) * 2.0, threshold, softness)
                  : sx_thresh(q_l, threshold, softness);
        float q_score = q_k * pow(1.0 - q_t, falloff * 0.35);
        if (q_score > q_bestK) { q_bestK = q_score; q_best = q_s.rgb; }
    }
    float q_selfK = sx_thresh(sx_lum(q_src.rgb), threshold, softness);
    float q_mixK = clamp(q_bestK * amount, 0.0, 1.0);
    if (mode > 2.5) {
        float q_shift = (q_band - 0.5) * sortLength * bandAmt;
        q_best = sx_srcS(uv + q_dir * q_shift).rgb;
        q_mixK = clamp(amount * (0.35 + q_selfK), 0.0, 1.0);
    }
    vec3 q_res = mix(q_src.rgb, q_best, q_mixK);
    q_res = mix(q_res, fx_straight(fx_blur_src(uv, maskBlur, 20)).rgb, 0.12 * q_mixK);
    vec3 q_chr = sx_srcS(uv + fx_uv(vec2(chromaShift, 0.0))).rgb;
    q_res.r = mix(q_res.r, q_chr.r, 0.35 * q_mixK);
    q_res = sx_hsvAdj(q_res, hueShift, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    q_res += q_best * glowAmt * q_mixK * 0.25;
    q_res *= 1.0 - bandAmt * 0.12 * step(0.8, q_band);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=256)

add("scan-lines", "S_ScanLines", "Sapphire Stylize",
    "CRT scan lines with aperture grille, curvature, chroma bleed and rolling bar.",
    [
        F("lineFreq", "Line Frequency", 240, 20, 1200),
        F("lineAmt", "Line Amount", 0.55, 0, 1),
        F("lineWidth", "Line Width", 0.5, 0.05, 1),
        F("grilleAmt", "Aperture Grille", 0.4, 0, 1),
        F("grilleFreq", "Grille Frequency", 320, 20, 1400),
        F("curvature", "Curvature", 0.12, 0, 1),
        F("chromaShift", "Chroma Shift (px)", 2.5, -30, 30),
        F("chromaBlur", "Chroma Blur (px)", 7, 0, 60),
        F("brightnessAdj", "Brightness", 1.12, 0, 3),
        F("satBoost", "Saturation Boost", 1.18, 0, 3),
        F("rollAmt", "Roll Bar Amount", 0.3, 0, 2),
        F("rollSpeed", "Roll Speed", 0.12, -2, 2),
        F("noiseAmt", "Noise Amount", 0.22, 0, 2),
        F("seed", "Seed", 0.23, 0, 10),
        F("vignetteAmt", "Vignette Amount", 0.35, 0, 1),
        F("glowAmt", "Phosphor Glow", 0.35, 0, 2),
        F("interlace", "Interlace Amount", 0.3, 0, 1),
        F("maskStyle", "Mask Style", 0.5, 0, 1),
        E("mode", "Mode", ["CRT", "LCD", "Broadcast", "Arcade"], 0),
        F("softness", "Line Softness", 0.35, 0.01, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec2 q_c = uv - 0.5;
    float q_r2 = dot(q_c, q_c);
    vec2 q_uv = 0.5 + q_c * (1.0 + curvature * q_r2 * 1.6);
    vec4 q_src = sx_srcS(q_uv);
    vec3 q_chroma = fx_straight(fx_blur_src(q_uv + fx_uv(vec2(chromaShift, 0.0)), chromaBlur, 24)).rgb;
    vec3 q_res = vec3(sx_lum(q_src.rgb)) + (q_chroma - vec3(sx_lum(q_chroma)));
    q_res = sx_hsvAdj(q_res, 0.0, satBoost) * brightnessAdj;
    float q_linePhase = fract(q_uv.y * lineFreq);
    float q_line = smoothstep(lineWidth + softness * 0.4, lineWidth - softness * 0.4,
                              abs(q_linePhase - 0.5) * 2.0);
    q_res *= 1.0 - lineAmt * (1.0 - q_line) * 0.85;
    float q_gx = fract(q_uv.x * grilleFreq);
    vec3 q_grille = vec3(step(q_gx, 0.33), step(0.33, q_gx) * step(q_gx, 0.66), step(0.66, q_gx));
    if (mode > 0.5 && mode < 1.5) q_grille = vec3(0.85) + 0.3 * q_grille;
    q_res *= mix(vec3(1.0), 0.55 + 0.75 * q_grille, grilleAmt * (0.5 + maskStyle * 0.5));
    float q_field = mod(floor(q_uv.y * aurea.region.w) + floor(aurea.time.y), 2.0);
    q_res *= 1.0 - interlace * 0.22 * q_field;
    float q_roll = exp(-pow((fract(q_uv.y - aurea.time.x * rollSpeed) - 0.5) * 5.0, 2.0)) * rollAmt;
    q_res *= 1.0 - q_roll * 0.4;
    q_res += fx_straight(fx_blur_src(q_uv, 30.0, 24)).rgb * glowAmt * 0.22;
    q_res += (fx_hash(floor(fx_px(uv) / 2.0) + floor(aurea.time.y) * 8.3 + seed) - 0.5) * noiseAmt * 0.16;
    q_res *= 1.0 - vignetteAmt * smoothstep(0.45, 1.05, length(q_c) * 1.5);
    if (mode > 2.5) q_res = pow(max(q_res, vec3(0.0)), vec3(0.92)) * 1.08;
    float q_inside = step(abs(q_uv.x - 0.5), 0.5) * step(abs(q_uv.y - 0.5), 0.5);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a * q_inside)), uv);
}
""", margin=64)

add("solarize", "S_Solarize", "Sapphire Stylize",
    "Solarization (Sabattier effect) with threshold curve, per-channel offsets and colour shifts.",
    [
        F("threshold", "Threshold", 0.5, 0, 1),
        F("amount", "Amount", 1.0, 0, 2),
        F("softness", "Softness", 0.22, 0.01, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        A("hueShift", "Hue Shift (deg)", 25),
        F("satBoost", "Saturation Boost", 1.25, 0, 3),
        E("mode", "Mode", ["Luma", "RGB", "HSV", "Channel Mix"], 0),
        F("offsetRed", "Offset Red", 0.0, -0.5, 0.5),
        F("offsetGreen", "Offset Green", 0.04, -0.5, 0.5),
        F("offsetBlue", "Offset Blue", -0.04, -0.5, 0.5),
        F("contrastAdj", "Contrast Adjust", 1.12, 0, 3),
        F("smoothAmt", "Smooth Amount", 0.25, 0, 2),
        F("edgeAmt", "Edge Amount", 0.3, 0, 2),
        C("tintColor", "Tint Color", "#FFE0C0"),
        F("tintAmt", "Tint Amount", 0.22, 0, 1),
        B("invertBelow", "Invert Below", False),
        F("curvePow", "Curve Power", 1.4, 0.2, 4),
        F("seed", "Seed", 0.05, 0, 10),
        F("noiseAmt", "Noise Amount", 0.06, 0, 1),
        F("posterAmt", "Posterize Mix", 0.0, 0, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_sol(float q_v, float q_off) {
    float q_t = clamp(threshold + q_off, 0.0, 1.0);
    float q_k = smoothstep(q_t - softness, q_t + softness, q_v);
    float q_inv = 1.0 - pow(clamp(q_v, 0.0, 1.0), curvePow);
    float q_base = (invertBelow > 0.5) ? q_inv : q_v;
    float q_top = (invertBelow > 0.5) ? q_v : q_inv;
    return mix(q_base, q_top, q_k);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_base = smoothAmt > 0.001
        ? fx_straight(fx_blur_src(uv, smoothAmt * 20.0, 24)).rgb : q_src.rgb;
    vec3 q_c = pow(clamp(q_base, 0.0, 1.0), vec3(1.0 / max(gammaAdj, 0.05)));
    vec3 q_res;
    if (mode < 0.5) {
        float q_l = sx_sol(sx_lum(q_c), 0.0);
        q_res = q_c * (q_l / max(sx_lum(q_c), 0.001));
    } else if (mode < 1.5) {
        q_res = vec3(sx_sol(q_c.r, offsetRed), sx_sol(q_c.g, offsetGreen), sx_sol(q_c.b, offsetBlue));
    } else if (mode < 2.5) {
        vec3 q_h = fx_rgb2hsv(q_c);
        q_h.z = sx_sol(q_h.z, 0.0);
        q_h.x = fract(q_h.x + sx_sol(q_h.y, offsetGreen) * 0.25);
        q_res = fx_hsv2rgb(q_h);
    } else {
        q_res = vec3(sx_sol(q_c.g, offsetRed), sx_sol(q_c.b, offsetGreen), sx_sol(q_c.r, offsetBlue));
    }
    q_res = mix(q_base, q_res, clamp(amount, 0.0, 1.0));
    if (posterAmt > 0.001) q_res = mix(q_res, floor(q_res * 6.0) / 6.0, posterAmt);
    q_res = sx_hsvAdj(q_res, hueShift, satBoost);
    q_res = mix(q_res, q_res * tintColor.rgb * 1.4, tintAmt);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    q_res += vec3(sx_edge(uv, 2.0)) * edgeAmt * 0.35;
    q_res += (fx_hash(floor(fx_px(uv) / 1.8) + seed * 47.0) - 0.5) * noiseAmt * 0.2;
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=32)

# ================= Adjust =================
add("multitone", "S_MultiTone", "Sapphire Adjust",
    "Multi-tone colour grading: separate colours for shadows, midtones and highlights with balance controls.",
    [
        C("shadowColor", "Shadow Color", "#1B2A4A"),
        C("midColor", "Midtone Color", "#C8A87A"),
        C("highColor", "Highlight Color", "#FFF2DC"),
        F("shadowAmt", "Shadow Amount", 0.85, 0, 2),
        F("midAmt", "Midtone Amount", 0.7, 0, 2),
        F("highAmt", "Highlight Amount", 0.85, 0, 2),
        F("balance", "Balance", 0.5, 0, 1),
        F("crossover", "Crossover Softness", 0.45, 0.02, 1),
        F("satKeep", "Keep Saturation", 0.35, 0, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("contrastAdj", "Contrast Adjust", 1.08, 0, 3),
        F("brightnessAdj", "Brightness Adjust", 1.0, 0, 3),
        B("lumaOnly", "Luma Only", False),
        F("amount", "Amount", 1.0, 0, 2),
        C("blackColor", "Black Color", "#05070D"),
        C("whiteColor", "White Color", "#FFFFFF"),
        F("blackAmt", "Black Amount", 0.5, 0, 2),
        F("whiteAmt", "White Amount", 0.4, 0, 2),
        A("hueRotate", "Hue Rotate (deg)", 0),
        F("seed", "Seed", 0.09, 0, 10),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_c = pow(clamp(q_src.rgb, 0.0, 1.0), vec3(1.0 / max(gammaAdj, 0.05)));
    q_c = clamp((q_c - 0.5) * contrastAdj + 0.5, 0.0, 1.0) * brightnessAdj;
    float q_l = clamp(sx_lum(q_c), 0.0, 1.0);
    float q_b = balance;
    float q_wS = smoothstep(q_b + crossover * 0.5, q_b - crossover * 0.5, q_l);
    float q_wH = smoothstep(q_b - crossover * 0.5, q_b + crossover * 0.5, q_l);
    float q_wM = clamp(1.0 - q_wS - q_wH, 0.0, 1.0) * 1.6;
    vec3 q_tone = shadowColor.rgb * q_wS * shadowAmt
                + midColor.rgb * q_wM * midAmt
                + highColor.rgb * q_wH * highAmt;
    float q_wsum = max(q_wS * shadowAmt + q_wM * midAmt + q_wH * highAmt, 0.001);
    q_tone /= q_wsum;
    vec3 q_graded = q_tone * (0.25 + q_l * 1.35);
    q_graded = mix(q_graded, blackColor.rgb, smoothstep(0.18, 0.0, q_l) * blackAmt * 0.8);
    q_graded = mix(q_graded, whiteColor.rgb, smoothstep(0.82, 1.0, q_l) * whiteAmt * 0.8);
    vec3 q_res = (lumaOnly > 0.5) ? q_graded
               : mix(q_graded, q_graded * (q_c / max(vec3(q_l), vec3(0.02))) * 0.8, satKeep);
    q_res = sx_hsvAdj(max(q_res, vec3(0.0)), hueRotate, 1.0);
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    q_res += (fx_hash(floor(fx_px(uv) / 2.0) + seed * 31.0) - 0.5) * 0.012;
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=16)

add("hue-sat-bright", "S_HueSatBright", "Sapphire Adjust",
    "Hue, saturation and brightness adjustment with per-hue-range controls and vibrance.",
    [
        A("hueShift", "Hue Shift (deg)", 0),
        F("saturation", "Saturation", 1.15, 0, 4),
        F("brightnessAdj", "Brightness", 1.02, 0, 4),
        F("vibrance", "Vibrance", 0.25, -1, 2),
        F("redHue", "Red Hue (deg)", 0, -180, 180),
        F("yellowHue", "Yellow Hue (deg)", 0, -180, 180),
        F("greenHue", "Green Hue (deg)", 0, -180, 180),
        F("cyanHue", "Cyan Hue (deg)", 0, -180, 180),
        F("blueHue", "Blue Hue (deg)", 0, -180, 180),
        F("magentaHue", "Magenta Hue (deg)", 0, -180, 180),
        F("redSat", "Red Saturation", 1, 0, 3),
        F("greenSat", "Green Saturation", 1, 0, 3),
        F("blueSat", "Blue Saturation", 1, 0, 3),
        F("rangeWidth", "Range Width", 0.55, 0.05, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("contrastAdj", "Contrast Adjust", 1.05, 0, 3),
        F("amount", "Amount", 1.0, 0, 2),
        B("colorize", "Colorize", False),
        C("colorizeColor", "Colorize Color", "#FF9A5A"),
        F("skinProtect", "Skin Protect", 0.4, 0, 1),
        F("seed", "Seed", 0.02, 0, 10),
    ] + stylize_tail(),
    MASK_GLSL + r"""
float sx_hueWeight(float q_h, float q_center) {
    float q_d = abs(fract(q_h - q_center + 0.5) - 0.5);
    return smoothstep(rangeWidth * 0.5, 0.0, q_d);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_c = pow(clamp(q_src.rgb, 0.0, 1.0), vec3(1.0 / max(gammaAdj, 0.05)));
    vec3 q_h = fx_rgb2hsv(q_c);
    float q_shift = hueShift / 360.0
        + sx_hueWeight(q_h.x, 0.0) * redHue / 360.0
        + sx_hueWeight(q_h.x, 0.167) * yellowHue / 360.0
        + sx_hueWeight(q_h.x, 0.333) * greenHue / 360.0
        + sx_hueWeight(q_h.x, 0.5) * cyanHue / 360.0
        + sx_hueWeight(q_h.x, 0.667) * blueHue / 360.0
        + sx_hueWeight(q_h.x, 0.833) * magentaHue / 360.0;
    float q_skin = sx_hueWeight(q_h.x, 0.07) * smoothstep(0.15, 0.45, q_h.y);
    q_shift *= 1.0 - skinProtect * q_skin * 0.8;
    q_h.x = fract(q_h.x + q_shift);
    float q_satMul = saturation
        * mix(1.0, redSat, sx_hueWeight(q_h.x, 0.0))
        * mix(1.0, greenSat, sx_hueWeight(q_h.x, 0.333))
        * mix(1.0, blueSat, sx_hueWeight(q_h.x, 0.667));
    q_h.y = clamp(q_h.y * q_satMul + vibrance * (1.0 - q_h.y) * q_h.y, 0.0, 1.0);
    q_h.z = clamp(q_h.z * brightnessAdj, 0.0, 2.0);
    vec3 q_res = fx_hsv2rgb(q_h);
    if (colorize > 0.5) q_res = mix(q_res, colorizeColor.rgb * (0.25 + sx_lum(q_c) * 1.3), 0.75);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.5);
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    q_res += (fx_hash(floor(fx_px(uv) / 2.0) + seed * 17.0) - 0.5) * 0.01;
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=16)

# ================= Blur+Sharpen =================
def blur_tail():
    return stylize_tail()
add("blur-motion", "S_BlurMotion", "Sapphire Blur+Sharpen",
    "Motion blur along a move between start and end shift, rotation and scale, with shutter controls.",
    [
        Pt("shiftStart", "Shift Start", [0.0, 0.0]),
        Pt("shiftEnd", "Shift End", [0.06, 0.0]),
        A("rotateStart", "Rotate Start (deg)", 0),
        A("rotateEnd", "Rotate End (deg)", 4),
        F("scaleStart", "Scale Start", 1.0, 0.2, 4),
        F("scaleEnd", "Scale End", 1.06, 0.2, 4),
        Pt("center", "Center", [0.5, 0.5]),
        F("shutter", "Shutter Amount", 1.0, 0, 3),
        I("samples", "Samples", 24, 2, 48),
        F("brightnessAdj", "Brightness", 1.0, 0, 3),
        B("wrapEdges", "Wrap Edges", False),
        F("falloff", "Sample Falloff", 0.4, 0, 3),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        E("mode", "Mode", ["Linear", "Curved", "Zoom Only", "Rotate Only"], 0),
        F("curveAmt", "Curve Amount", 0.35, -2, 2),
        F("seed", "Seed", 0.13, 0, 10),
        F("jitterAmt", "Sample Jitter", 0.25, 0, 1),
        B("premultiply", "Premultiply", True),
        F("amount", "Amount", 1.0, 0, 2),
        F("sharpenAmt", "Sharpen Amount", 0.2, -1, 2),
    ] + blur_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_sum = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= samples) break;
        float q_t = samples > 1 ? float(q_i) / float(samples - 1) : 0.5;
        float q_tt = 0.5 + (q_t - 0.5) * shutter;
        q_tt += (fx_hash(vec2(float(q_i), seed * 53.0)) - 0.5) * jitterAmt / float(samples);
        vec2 q_shift = mix(shiftStart, shiftEnd, q_tt) - vec2(0.0);
        float q_rot = mix(rotateStart, rotateEnd, q_tt);
        float q_scale = mix(scaleStart, scaleEnd, q_tt);
        if (mode > 1.5 && mode < 2.5) { q_shift = vec2(0.0); q_rot = 0.0; }
        if (mode > 2.5) { q_shift = vec2(0.0); q_scale = 1.0; }
        vec2 q_p = uv - center;
        q_p = fx_rot(q_p, -q_rot) / max(q_scale, 0.05);
        vec2 q_suv = center + q_p - q_shift;
        if (mode > 0.5 && mode < 1.5)
            q_suv += vec2(-q_shift.y, q_shift.x) * curveAmt * sin(q_tt * 3.14159265);
        if (wrapEdges > 0.5) q_suv = fract(q_suv);
        vec4 q_s = fx_src(q_suv);
        float q_w = exp(-falloff * abs(q_t - 0.5) * 2.0);
        q_sum += ((premultiply > 0.5) ? q_s : fx_out(fx_straight(q_s))) * q_w;
        q_ws += q_w;
    }
    vec4 q_res = fx_straight(q_sum / max(q_ws, 1e-5));
    q_res.rgb = pow(max(q_res.rgb, vec3(0.0)), vec3(1.0 / max(gammaAdj, 0.05))) * brightnessAdj;
    vec4 q_src = sx_srcS(uv);
    q_res.rgb += (q_res.rgb - q_src.rgb) * sharpenAmt * 0.3;
    q_res.rgb = mix(q_src.rgb, q_res.rgb, clamp(amount, 0.0, 1.0));
    q_res.a = mix(q_src.a, q_res.a, clamp(amount, 0.0, 1.0));
    return sx_maskMix(fx_out(q_res), uv);
}
""", margin=256)

add("edge-aware-blur", "S_EdgeAwareBlur", "Sapphire Blur+Sharpen",
    "Edge-preserving blur: smooths flat areas while keeping strong edges sharp, guided-filter style.",
    [
        F("blurWidth", "Blur Width (px)", 26, 0, 200),
        F("edgeThreshold", "Edge Threshold", 0.16, 0.005, 1),
        F("amount", "Amount", 1.0, 0, 2),
        I("iterations", "Iterations", 2, 1, 4),
        F("rangeSigma", "Range Sigma", 0.22, 0.01, 1),
        F("spatialSigma", "Spatial Sigma", 1.0, 0.1, 4),
        B("preserveAlpha", "Preserve Alpha", True),
        F("detailKeep", "Detail Keep", 0.25, 0, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("satBoost", "Saturation Boost", 1.06, 0, 3),
        E("mode", "Mode", ["Bilateral", "Guided", "Cartoon Smooth", "Skin Smooth"], 0),
        F("skinBias", "Skin Bias", 0.4, 0, 1),
        F("seed", "Seed", 0.06, 0, 10),
        F("sharpenAmt", "Sharpen Amount", 0.25, -1, 2),
        F("noiseReduce", "Noise Reduce", 0.4, 0, 2),
        B("showEdges", "Show Edges", False),
        F("edgeSoft", "Edge Softness", 0.4, 0.01, 1),
        F("contrastAdj", "Contrast Adjust", 1.03, 0, 3),
        I("taps", "Quality Taps", 32, 8, 48),
        F("radiusScale", "Radius Scale", 1.0, 0.1, 4),
    ] + blur_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_center = q_src.rgb;
    vec3 q_sum = vec3(0.0); float q_ws = 0.0; float q_aSum = 0.0;
    float q_rad = blurWidth * radiusScale;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= taps) break;
        float q_t = (float(q_i) + 0.5) / float(taps);
        float q_a = float(q_i) * 2.39996323 + seed;
        vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * q_rad * sqrt(q_t));
        vec4 q_s = fx_src(uv + q_off);
        vec3 q_sc = fx_straight(q_s).rgb;
        float q_diff = length(q_sc - q_center);
        float q_rw = exp(-q_diff * q_diff / max(2.0 * rangeSigma * rangeSigma, 1e-5));
        float q_ew = smoothstep(edgeThreshold + edgeSoft * 0.2, edgeThreshold, q_diff);
        float q_sw = exp(-q_t * 2.2 / max(spatialSigma, 0.05));
        float q_w = q_sw * mix(q_rw, q_ew, 0.55);
        if (mode > 2.5) {
            vec3 q_h = fx_rgb2hsv(q_sc);
            float q_skin = smoothstep(0.16, 0.02, abs(q_h.x - 0.07)) * smoothstep(0.12, 0.4, q_h.y);
            q_w *= 0.35 + skinBias * q_skin * 1.6;
        }
        q_sum += q_sc * q_w; q_aSum += q_s.a * q_w; q_ws += q_w;
    }
    vec3 q_blur = q_sum / max(q_ws, 1e-5);
    if (iterations > 1) {
        vec4 q_b2 = fx_straight(fx_blur_src(uv, q_rad * 0.55, 28));
        q_blur = mix(q_blur, q_b2.rgb, 0.3 * float(iterations - 1) * noiseReduce);
    }
    vec3 q_detail = q_center - fx_straight(fx_blur_src(uv, 7.0, 20)).rgb;
    vec3 q_res = q_blur + q_detail * detailKeep;
    q_res += q_detail * sharpenAmt * 0.5;
    if (mode > 1.5 && mode < 2.5) q_res = floor(q_res * 9.0) / 9.0 + q_detail * 0.2;
    q_res = pow(max(q_res, vec3(0.0)), vec3(1.0 / max(gammaAdj, 0.05)));
    q_res = sx_hsvAdj(q_res, 0.0, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    if (showEdges > 0.5) q_res = vec3(sx_edge(uv, 2.0) * 3.0);
    float q_a = (preserveAlpha > 0.5) ? q_src.a : clamp(q_aSum / max(q_ws, 1e-5), 0.0, 1.0);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_a)), uv);
}
""", margin=256)

add("soft-focus", "S_SoftFocus", "Sapphire Blur+Sharpen",
    "Soft focus diffusion: blurred highlights screened over a sharp base, classic glamour look.",
    [
        F("blurWidth", "Blur Width (px)", 34, 0, 240),
        F("amount", "Amount", 0.75, 0, 2),
        F("threshold", "Threshold", 0.32, 0, 1),
        F("softness", "Threshold Softness", 0.35, 0.01, 1),
        F("brightnessAdj", "Brightness", 1.12, 0, 3),
        F("contrastAdj", "Contrast", 0.96, 0, 3),
        F("satBoost", "Saturation Boost", 1.08, 0, 3),
        E("combine", "Combine", ["Screen", "Add", "Lighten", "Normal"], 0),
        F("detailKeep", "Detail Keep", 0.55, 0, 1),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        C("tintColor", "Tint Color", "#FFE8D8"),
        F("tintAmt", "Tint Amount", 0.25, 0, 1),
        F("haloAmt", "Halo Amount", 0.4, 0, 2),
        F("seed", "Seed", 0.04, 0, 10),
        B("protectDarks", "Protect Darks", True),
        F("darkProtect", "Dark Protect Amount", 0.6, 0, 1),
        F("widthX", "Width X", 1.0, 0, 4), F("widthY", "Width Y", 1.0, 0, 4),
        F("sharpenAmt", "Sharpen Amount", 0.18, -1, 2),
        I("taps", "Quality Taps", 36, 8, 48),
    ] + blur_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_sum = vec3(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= taps) break;
        float q_t = (float(q_i) + 0.5) / float(taps);
        float q_a = float(q_i) * 2.39996323 + seed;
        vec2 q_off = fx_uv(vec2(cos(q_a) * widthX, sin(q_a) * widthY) * blurWidth * sqrt(q_t));
        vec4 q_s = fx_src(uv + q_off);
        float q_k = sx_thresh(sx_lum(q_s.rgb), threshold, softness);
        float q_w = exp(-2.0 * q_t);
        q_sum += q_s.rgb * (0.25 + 0.75 * q_k) * q_w; q_ws += q_w;
    }
    vec3 q_soft = (q_sum / max(q_ws, 1e-5)) * tintColor.rgb;
    q_soft = mix(q_soft, q_soft * 1.5, tintAmt * 0.4);
    vec3 q_res;
    if (combine < 0.5) q_res = q_src.rgb + q_soft * amount - q_src.rgb * clamp(q_soft * amount, 0.0, 1.0);
    else if (combine < 1.5) q_res = q_src.rgb + q_soft * amount * 0.8;
    else if (combine < 2.5) q_res = max(q_src.rgb, q_soft * amount);
    else q_res = mix(q_src.rgb, q_soft, clamp(amount, 0.0, 1.0));
    vec3 q_detail = q_src.rgb - fx_straight(fx_blur_src(uv, 6.0, 20)).rgb;
    q_res += q_detail * (detailKeep + sharpenAmt * 0.4);
    if (protectDarks > 0.5) {
        float q_dk = smoothstep(0.35, 0.05, sx_lum(q_src.rgb));
        q_res = mix(q_res, q_src.rgb, q_dk * darkProtect * 0.7);
    }
    q_res += q_soft * haloAmt * pow(sx_lum(q_src.rgb), 2.0) * 0.5;
    q_res = pow(max(q_res, vec3(0.0)), vec3(1.0 / max(gammaAdj, 0.05))) * brightnessAdj;
    q_res = sx_hsvAdj(q_res, 0.0, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.5);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=320)

add("beauty", "S_Beauty", "Sapphire Blur+Sharpen",
    "Beauty retouch: skin smoothing that preserves detail, shine reduction and gentle glow. Shader approximation, no face detection.",
    [
        F("smoothAmt", "Smooth Amount", 0.8, 0, 2),
        F("smoothWidth", "Smooth Width (px)", 22, 0, 160),
        F("detailKeep", "Detail Keep", 0.55, 0, 1),
        F("skinRange", "Skin Range", 0.55, 0.05, 1),
        F("shineReduce", "Shine Reduce", 0.45, 0, 1),
        F("blemishAmt", "Blemish Reduce", 0.6, 0, 2),
        F("glowAmt", "Glow Amount", 0.35, 0, 2),
        F("brightnessAdj", "Brightness", 1.05, 0, 3),
        F("satBoost", "Saturation Boost", 1.07, 0, 3),
        F("warmth", "Warmth", 0.22, -1, 1),
        F("eyeSharpen", "Eye Sharpen", 0.3, 0, 2),
        F("lipSat", "Lip Saturation", 0.25, 0, 2),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("contrastAdj", "Contrast Adjust", 1.02, 0, 3),
        F("amount", "Amount", 1.0, 0, 2),
        F("seed", "Seed", 0.08, 0, 10),
        F("textureKeep", "Texture Keep", 0.45, 0, 1),
        E("mode", "Mode", ["Natural", "Glamour", "Matte", "Dewy"], 0),
        F("edgeProtect", "Edge Protect", 0.7, 0, 1),
        I("taps", "Quality Taps", 36, 8, 48),
    ] + blur_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_h = fx_rgb2hsv(clamp(q_src.rgb, 0.0, 1.0));
    float q_skin = smoothstep(skinRange * 0.28, 0.02, abs(q_h.x - 0.07))
                 * smoothstep(0.08, 0.32, q_h.y) * smoothstep(0.12, 0.4, q_h.z);
    vec3 q_sum = vec3(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= taps) break;
        float q_t = (float(q_i) + 0.5) / float(taps);
        float q_a = float(q_i) * 2.39996323 + seed;
        vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * smoothWidth * sqrt(q_t));
        vec3 q_sc = fx_straight(fx_src(uv + q_off)).rgb;
        float q_diff = length(q_sc - q_src.rgb);
        float q_w = exp(-2.0 * q_t) * exp(-q_diff * q_diff / 0.045);
        q_sum += q_sc * q_w; q_ws += q_w;
    }
    vec3 q_smooth = q_sum / max(q_ws, 1e-5);
    float q_edge = clamp(sx_edge(uv, 2.0) * 2.6, 0.0, 1.0);
    float q_k = clamp(smoothAmt * (0.25 + 0.75 * q_skin) * (1.0 - q_edge * edgeProtect), 0.0, 1.0);
    vec3 q_res = mix(q_src.rgb, q_smooth, q_k);
    vec3 q_detail = q_src.rgb - fx_straight(fx_blur_src(uv, 5.0, 20)).rgb;
    q_res += q_detail * (detailKeep * 0.5 + textureKeep * 0.35 + eyeSharpen * q_edge * 0.5);
    float q_shine = smoothstep(0.62, 0.95, sx_lum(q_src.rgb)) * q_skin;
    q_res = mix(q_res, q_smooth * 0.92, q_shine * shineReduce * 0.7);
    q_res = mix(q_res, q_smooth, blemishAmt * q_skin * clamp(length(q_detail) * 3.0, 0.0, 0.6));
    float q_lip = smoothstep(0.1, 0.0, abs(q_h.x - 0.98)) * smoothstep(0.35, 0.7, q_h.y);
    q_res = sx_hsvAdj(q_res, 0.0, satBoost + lipSat * q_lip * 0.6);
    vec4 q_glow = fx_straight(fx_blur_src(uv, 42.0, 28));
    q_res += q_glow.rgb * glowAmt * 0.18 * (mode > 2.5 ? 1.5 : 1.0);
    if (mode > 1.5 && mode < 2.5) q_res = mix(q_res, vec3(sx_lum(q_res)), 0.12);
    q_res *= vec3(1.0 + warmth * 0.1, 1.0, 1.0 - warmth * 0.1) * brightnessAdj;
    q_res = pow(max(q_res, vec3(0.0)), vec3(1.0 / max(gammaAdj, 0.05)));
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.2);
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=256)

# ================= Distort / Time / Render =================
add("warp-transform", "S_WarpTransform", "Sapphire Distort",
    "Transform warp: scale, shift, rotation, shear and 3D-style turn about horizontal/vertical axes.",
    [
        Pt("shift", "Shift", [0.0, 0.0]),
        F("scaleAmt", "Scale", 1.0, 0.05, 8),
        F("scaleX", "Scale X", 1.0, 0.05, 8),
        F("scaleY", "Scale Y", 1.0, 0.05, 8),
        A("rotate", "Rotate (deg)", 0),
        F("shearX", "Shear X", 0.0, -3, 3),
        F("shearY", "Shear Y", 0.0, -3, 3),
        A("turnX", "Turn X (deg)", 0),
        A("turnY", "Turn Y (deg)", 0),
        Pt("center", "Center", [0.5, 0.5]),
        F("perspective", "Perspective", 0.35, 0, 3),
        E("edgeMode", "Edge Mode", ["Transparent", "Clamp", "Wrap", "Mirror"], 0),
        F("motionBlur", "Motion Blur", 0.0, 0, 2),
        I("samples", "Samples", 12, 1, 32),
        F("brightnessAdj", "Brightness", 1.0, 0, 3),
        F("seed", "Seed", 0.01, 0, 10),
        F("amount", "Amount", 1.0, 0, 2),
        B("showGrid", "Show Grid", False),
        F("gridFreq", "Grid Frequency", 12, 1, 60),
        F("antialias", "Antialias (px)", 1.0, 0, 8),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec2 sx_warpUv(vec2 q_uv, float q_t) {
    vec2 q_p = q_uv - center;
    float q_turnX = turnX * q_t; float q_turnY = turnY * q_t;
    float q_z = 1.0 + perspective * (q_p.x * sin(q_turnY) - q_p.y * sin(q_turnX));
    q_p = q_p / max(q_z, 0.15);
    q_p.x /= max(cos(q_turnY), 0.12);
    q_p.y /= max(cos(q_turnX), 0.12);
    q_p = fx_rot(q_p, -rotate * q_t);
    q_p = vec2(q_p.x + shearX * q_t * q_p.y, q_p.y + shearY * q_t * q_p.x);
    q_p /= vec2(scaleAmt * scaleX, scaleAmt * scaleY) * (1.0 - q_t + q_t);
    return center + q_p - shift * q_t;
}
vec4 sx_core(vec2 uv) {
    vec4 q_sum = vec4(0.0); float q_ws = 0.0;
    int q_n = motionBlur > 0.001 ? int(samples) : 1;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = q_n > 1 ? 0.5 + (float(q_i) / float(q_n - 1) - 0.5) * motionBlur : 1.0;
        q_t *= amount;
        vec2 q_suv = sx_warpUv(uv, q_t);
        if (edgeMode > 0.5 && edgeMode < 1.5) q_suv = clamp(q_suv, 0.001, 0.999);
        else if (edgeMode > 1.5 && edgeMode < 2.5) q_suv = fract(q_suv);
        else if (edgeMode > 2.5) q_suv = abs(fract(q_suv * 0.5) * 2.0 - 1.0);
        vec4 q_s = antialias > 0.01
            ? fx_blur_src(q_suv, antialias, 8) : fx_src(q_suv);
        q_s.rgb *= brightnessAdj;
        q_sum += q_s; q_ws += 1.0;
    }
    vec4 q_res = fx_straight(q_sum / max(q_ws, 1e-5));
    if (showGrid > 0.5) {
        vec2 q_g = abs(fract(uv * gridFreq) - 0.5);
        float q_line = smoothstep(0.48, 0.5, max(q_g.x, q_g.y));
        q_res.rgb = mix(q_res.rgb, vec3(0.2, 0.9, 1.0), q_line * 0.8);
        q_res.a = max(q_res.a, q_line * 0.8);
    }
    q_res.rgb += (fx_hash(floor(fx_px(uv)) + seed * 13.0) - 0.5) * 0.006;
    return sx_maskMix(fx_out(q_res), uv);
}
""", margin=512)

add("infinite-zoom", "S_InfiniteZoom", "Sapphire Distort",
    "Infinite zoom: the image recursively zooms into itself with rotation and feedback trails.",
    [
        F("zoomAmt", "Zoom Amount", 0.55, 0, 2),
        F("zoomSpeed", "Zoom Speed", 0.35, -3, 3),
        Pt("center", "Center", [0.5, 0.5]),
        A("rotate", "Rotate (deg)", 8),
        I("levels", "Levels", 7, 1, 12),
        F("levelFade", "Level Fade", 0.72, 0, 1),
        F("scaleRatio", "Scale Ratio", 0.52, 0.1, 0.95),
        F("brightnessAdj", "Brightness", 1.05, 0, 3),
        A("hueShift", "Hue Shift Per Level (deg)", 12),
        F("satBoost", "Saturation Boost", 1.1, 0, 3),
        E("blendStyle", "Blend Style", ["Screen", "Add", "Normal", "Lighten"], 0),
        F("seed", "Seed", 0.15, 0, 10),
        F("amount", "Amount", 1.0, 0, 2),
        F("vignetteAmt", "Vignette Amount", 0.3, 0, 1),
        F("glowAmt", "Glow Amount", 0.3, 0, 2),
        B("pingPong", "Ping Pong", False),
        F("twist", "Twist Amount", 0.25, -2, 2),
        F("contrastAdj", "Contrast Adjust", 1.06, 0, 3),
        F("alphaFade", "Alpha Fade", 0.85, 0, 1),
        F("phase", "Phase", 0.0, 0, 1),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    float q_time = aurea.time.x * zoomSpeed + phase;
    if (pingPong > 0.5) q_time = abs(fract(q_time * 0.5) * 2.0 - 1.0);
    float q_frac = fract(q_time);
    vec3 q_res = vec3(0.0); float q_ws = 0.0; float q_a = 0.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        if (q_i >= levels) break;
        float q_level = float(q_i) + q_frac;
        float q_scale = pow(scaleRatio, q_level * zoomAmt * 1.8);
        vec2 q_p = uv - center;
        float q_tw = twist * length(q_p) * q_level * 0.35;
        q_p = fx_rot(q_p, -(rotate * q_level + q_tw));
        vec2 q_suv = center + q_p / max(q_scale, 0.01);
        vec4 q_s = fx_src(q_suv);
        float q_w = pow(levelFade, float(q_i)) * (q_i == 0 ? 1.0 - q_frac * 0.55 : 1.0);
        vec3 q_col = sx_hsvAdj(fx_straight(q_s).rgb, hueShift * float(q_i), satBoost);
        if (blendStyle < 0.5) q_res += q_col * q_w * (1.0 - clamp(q_res, 0.0, 1.0));
        else if (blendStyle < 1.5) q_res += q_col * q_w;
        else if (blendStyle < 2.5) q_res = mix(q_res, q_col, clamp(q_w * q_s.a, 0.0, 1.0));
        else q_res = max(q_res, q_col * q_w);
        q_ws += q_w; q_a = max(q_a, q_s.a * pow(alphaFade, float(q_i)));
    }
    q_res *= brightnessAdj;
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.5);
    q_res += fx_straight(fx_blur_src(uv, 36.0, 24)).rgb * glowAmt * 0.2;
    q_res *= 1.0 - vignetteAmt * smoothstep(0.45, 1.05, length(uv - 0.5) * 1.5);
    q_res += (fx_hash(floor(fx_px(uv)) + seed * 29.0) - 0.5) * 0.008;
    vec4 q_src = sx_srcS(uv);
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), clamp(max(q_a, q_src.a * 0.4), 0.0, 1.0))), uv);
}
""", margin=256)

add("trails", "S_Trails", "Sapphire Time",
    "Trails: each frame blends with a faded, tinted echo of previous frames. History-based approximation in a single layer.",
    [
        F("trailLength", "Trail Length", 0.72, 0, 0.99),
        F("brightnessAdj", "Brightness", 1.0, 0, 3),
        C("fadeColor", "Fade Color", "#101018"),
        F("fadeAmt", "Fade Amount", 0.55, 0, 1),
        I("echoes", "Echoes", 7, 1, 14),
        Pt("drift", "Drift Per Echo", [0.004, 0.0]),
        A("rotateEcho", "Rotate Per Echo (deg)", 0.6),
        F("scaleEcho", "Scale Per Echo", 0.995, 0.8, 1.2),
        A("hueShift", "Hue Shift Per Echo (deg)", 4),
        E("blendStyle", "Blend Style", ["Screen", "Add", "Lighten", "Normal"], 0),
        F("threshold", "Threshold", 0.08, 0, 1),
        F("softness", "Threshold Softness", 0.25, 0.01, 1),
        F("seed", "Seed", 0.27, 0, 10),
        F("amount", "Amount", 1.0, 0, 2),
        F("glowAmt", "Glow Amount", 0.35, 0, 2),
        F("satBoost", "Saturation Boost", 1.12, 0, 3),
        F("blurEcho", "Echo Blur (px)", 3, 0, 60),
        B("useHistory", "Use History", True),
        F("historyMix", "History Mix", 0.65, 0, 1),
        F("decayPow", "Decay Power", 1.4, 0.2, 4),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_res = q_src.rgb;
    for (int q_i = 1; q_i <= 14; ++q_i) {
        if (q_i > echoes) break;
        float q_t = float(q_i);
        vec2 q_p = fx_rot(uv - 0.5, -rotateEcho * q_t) / pow(scaleEcho, q_t) + 0.5
                 - drift * q_t;
        vec4 q_s = blurEcho > 0.1 ? fx_straight(fx_blur_src(q_p, blurEcho * q_t * 0.4, 16))
                                  : sx_srcS(q_p);
        float q_k = sx_thresh(sx_lum(q_s.rgb), threshold, softness);
        float q_w = pow(trailLength, pow(q_t, decayPow * 0.55)) * q_k;
        vec3 q_col = sx_hsvAdj(q_s.rgb, hueShift * q_t, satBoost);
        q_col = mix(q_col, fadeColor.rgb, fadeAmt * q_t / float(max(echoes, 1)));
        if (blendStyle < 0.5) q_res += q_col * q_w * (1.0 - clamp(q_res, 0.0, 1.0));
        else if (blendStyle < 1.5) q_res += q_col * q_w * 0.8;
        else if (blendStyle < 2.5) q_res = max(q_res, q_col * q_w);
        else q_res = mix(q_res, q_col, clamp(q_w, 0.0, 1.0) * 0.7);
    }
    q_res *= brightnessAdj;
    q_res += fx_straight(fx_blur_src(uv, 34.0, 24)).rgb * glowAmt * 0.18;
    q_res = mix(q_src.rgb, q_res, clamp(amount, 0.0, 1.0));
    q_res += (fx_hash(floor(fx_px(uv)) + seed * 37.0) - 0.5) * 0.008;
    float q_histK = (useHistory > 0.5) ? historyMix : 0.0;
    q_res = mix(q_res, q_res * (0.85 + 0.3 * q_histK), q_histK * 0.3);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=256)

add("flicker", "S_Flicker", "Sapphire Time",
    "Brightness flicker from noise and sine terms, with colour flicker and dropout frames.",
    [
        F("amount", "Amount", 0.35, 0, 2),
        F("speed", "Speed", 7.0, 0, 40),
        F("noiseAmt", "Noise Amount", 0.65, 0, 1),
        F("sineAmt", "Sine Amount", 0.35, 0, 1),
        F("sineFreq", "Sine Frequency", 3.0, 0, 30),
        F("colorAmt", "Color Flicker", 0.3, 0, 1),
        C("flickerColor", "Flicker Color", "#FFE2B8"),
        F("dropoutAmt", "Dropout Amount", 0.12, 0, 1),
        F("dropoutDark", "Dropout Darkness", 0.55, 0, 1),
        F("seed", "Seed", 0.33, 0, 10),
        F("gammaAdj", "Gamma Adjust", 1.0, 0.2, 3),
        F("contrastAdj", "Contrast Adjust", 1.05, 0, 3),
        F("satBoost", "Saturation Boost", 1.05, 0, 3),
        E("mode", "Mode", ["Brightness", "Exposure", "Strobe", "Candle"], 0),
        F("spatialAmt", "Spatial Variation", 0.25, 0, 1),
        F("spatialScale", "Spatial Scale", 3.0, 0.2, 20),
        F("baseBright", "Base Brightness", 1.0, 0, 3),
        B("invertPhase", "Invert Phase", False),
        F("smoothAmt", "Smooth Amount", 0.35, 0, 1),
        F("holdFrames", "Hold Frames", 1, 1, 12),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_frame = floor(aurea.time.y / max(holdFrames, 1.0));
    float q_t = q_frame / max(aurea.time.z, 1.0) * speed + seed * 23.0;
    float q_noise = fx_fbm(vec2(q_t * 2.7, seed * 41.0), 3);
    float q_noise2 = fx_hash(vec2(floor(q_t * 6.0), seed * 67.0));
    float q_sine = sin(q_t * sineFreq * 6.2831853) * 0.5;
    float q_f = (q_noise - 0.5) * noiseAmt + (q_noise2 - 0.5) * noiseAmt * 0.7
              + q_sine * sineAmt;
    q_f = mix(q_f, q_noise - 0.5, smoothAmt * 0.6);
    if (invertPhase > 0.5) q_f = -q_f;
    float q_spatial = 1.0 + spatialAmt * (fx_fbm(uv * spatialScale + q_t * 0.4, 3) - 0.5) * 1.6;
    float q_gain = baseBright * (1.0 + amount * q_f * q_spatial);
    if (mode > 1.5 && mode < 2.5)
        q_gain = baseBright * (step(0.5, fract(q_t * 2.0)) * amount + 1.0 - amount * 0.5);
    if (mode > 2.5) q_gain = baseBright * (1.0 + amount * 0.45 * (fx_fbm(vec2(q_t * 1.3, 3.7), 4) - 0.5) * q_spatial);
    float q_drop = step(1.0 - dropoutAmt * 0.25, fx_hash(vec2(q_frame, seed * 83.0)));
    q_gain *= 1.0 - q_drop * dropoutDark;
    vec3 q_res = q_src.rgb * q_gain;
    if (mode > 0.5 && mode < 1.5) q_res = pow(max(q_src.rgb, vec3(0.0)), vec3(1.0 / max(q_gain, 0.05)));
    q_res = mix(q_res, q_res * flickerColor.rgb * 1.5, colorAmt * clamp(abs(q_f) * 2.0, 0.0, 1.0));
    q_res = pow(max(q_res, vec3(0.0)), vec3(1.0 / max(gammaAdj, 0.05)));
    q_res = sx_hsvAdj(q_res, 0.0, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.6);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}
""", margin=16)

add("night-sky", "S_NightSky", "Sapphire Render",
    "Procedural night sky: stars, milky way band, moon glow and horizon haze composited with the source.",
    [
        F("starDensity", "Star Density", 0.65, 0, 1),
        F("starSize", "Star Size", 1.6, 0.2, 8),
        F("starBright", "Star Brightness", 1.5, 0, 6),
        F("twinkleAmt", "Twinkle Amount", 0.45, 0, 1),
        F("twinkleSpeed", "Twinkle Speed", 1.4, 0, 8),
        F("milkyAmt", "Milky Way Amount", 0.75, 0, 2),
        A("milkyAngle", "Milky Way Angle (deg)", -28),
        F("milkyWidth", "Milky Way Width", 0.24, 0.02, 1),
        C("skyTop", "Sky Top Color", "#040814"),
        C("skyHorizon", "Sky Horizon Color", "#1C2E52"),
        F("horizonPos", "Horizon Position", 0.82, 0, 1),
        F("hazeAmt", "Haze Amount", 0.4, 0, 2),
        Pt("moonPos", "Moon Position", [0.78, 0.2]),
        F("moonSize", "Moon Size", 0.045, 0.005, 0.4),
        F("moonBright", "Moon Brightness", 1.2, 0, 4),
        F("moonPhase", "Moon Phase", 0.72, 0, 1),
        C("moonColor", "Moon Color", "#F4F0E2"),
        F("seed", "Seed", 0.47, 0, 10),
        F("sourceMix", "Source Mix", 0.35, 0, 1),
        E("combine", "Combine", ["Screen", "Add", "Replace Sky", "Normal"], 0),
        F("shootingAmt", "Shooting Stars", 0.4, 0, 2),
        F("nebulaAmt", "Nebula Amount", 0.3, 0, 2),
        C("nebulaColor", "Nebula Color", "#3A2E6E"),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_sky = mix(skyTop.rgb, skyHorizon.rgb, smoothstep(0.0, horizonPos, uv.y));
    q_sky += nebulaColor.rgb * nebulaAmt * pow(fx_fbm(uv * 3.4 + seed * 29.0, 5) * 0.5 + 0.5, 3.0) * 0.7;
    vec2 q_md = vec2(cos(milkyAngle), sin(milkyAngle));
    float q_bandDist = abs(dot(uv - 0.5, vec2(-q_md.y, q_md.x)));
    float q_band = exp(-pow(q_bandDist / max(milkyWidth, 0.01), 2.0));
    float q_milkTex = fx_fbm(vec2(dot(uv, q_md) * 7.0, q_bandDist * 22.0) + seed * 17.0, 5) * 0.5 + 0.5;
    q_sky += vec3(0.75, 0.8, 0.95) * q_band * pow(q_milkTex, 2.4) * milkyAmt * 0.55;
    vec3 q_stars = vec3(0.0);
    for (int q_layer = 0; q_layer < 3; ++q_layer) {
        float q_scale = 60.0 * pow(1.9, float(q_layer));
        vec2 q_grid = vec2(q_scale, q_scale * aurea.region.w / max(aurea.region.z, 1.0));
        vec2 q_id = floor(uv * q_grid);
        vec2 q_pos = (q_id + 0.2 + 0.6 * fx_hash2(q_id + seed * 71.0 + float(q_layer) * 13.0)) / q_grid;
        float q_keep = step(1.0 - starDensity * (0.5 - float(q_layer) * 0.13),
                            fx_hash(q_id * 1.37 + seed + float(q_layer)));
        vec2 q_d = (uv - q_pos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_sz = starSize * 0.0016 * (1.0 + float(q_layer) * 0.7)
                   * (0.5 + fx_hash(q_id * 2.9 + seed));
        float q_star = exp(-pow(length(q_d) / max(q_sz, 0.0002), 2.0));
        float q_tw = 1.0 - twinkleAmt * 0.5 + twinkleAmt * 0.5 *
                     sin(aurea.time.x * twinkleSpeed * 6.2831853 + fx_hash(q_id) * 40.0);
        vec3 q_tint = mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.9, 0.75), fx_hash(q_id * 3.3 + seed));
        q_stars += q_tint * q_star * q_keep * q_tw * (1.0 + q_band * milkyAmt * 0.8);
    }
    q_sky += q_stars * starBright;
    vec2 q_moonD = (uv - moonPos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_moonDist = length(q_moonD);
    float q_shadow = length(q_moonD - vec2((moonPhase - 0.5) * moonSize * 2.4, 0.0));
    float q_moon = smoothstep(moonSize, moonSize * 0.92, q_moonDist)
                 * smoothstep(moonSize * 0.9, moonSize * 1.05, q_shadow + moonSize * (1.0 - moonPhase));
    float q_moonGlow = exp(-q_moonDist / max(moonSize * 4.5, 0.001)) * 0.4;
    q_sky += moonColor.rgb * (q_moon * moonBright + q_moonGlow * moonBright);
    float q_shootT = fract(aurea.time.x * 0.14 + seed);
    vec2 q_shootPos = vec2(0.15 + q_shootT * 0.7, 0.12 + q_shootT * 0.28);
    float q_shoot = exp(-pow(length((uv - q_shootPos) * vec2(1.0, 3.2)) / 0.012, 2.0))
                  * smoothstep(0.0, 0.15, q_shootT) * smoothstep(0.75, 0.45, q_shootT) * shootingAmt;
    q_sky += vec3(0.9, 0.95, 1.0) * q_shoot;
    q_sky += skyHorizon.rgb * hazeAmt * smoothstep(horizonPos - 0.25, horizonPos, uv.y) * 0.5;
    vec3 q_res;
    if (combine < 0.5) q_res = q_src.rgb + q_sky * sourceMix - q_src.rgb * clamp(q_sky * sourceMix, 0.0, 1.0);
    else if (combine < 1.5) q_res = q_src.rgb + q_sky * sourceMix;
    else if (combine < 2.5) {
        float q_skyK = smoothstep(0.55, 0.18, sx_lum(q_src.rgb)) * sourceMix;
        q_res = mix(q_src.rgb, q_sky + q_src.rgb * 0.25, q_skyK);
    } else q_res = mix(q_src.rgb, q_sky, sourceMix);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), max(q_src.a, sourceMix * 0.9))), uv);
}
""", margin=64)

add("muzzle-flash", "S_MuzzleFlash", "Sapphire Render",
    "Procedural muzzle flash: core blast, star spikes, smoke puff and scene illumination at a point.",
    [
        Pt("flashPos", "Flash Position", [0.5, 0.5]),
        A("flashAngle", "Flash Angle (deg)", 0),
        F("flashSize", "Flash Size", 0.22, 0.01, 1.5),
        F("brightnessAdj", "Brightness", 2.2, 0, 8),
        C("coreColor", "Core Color", "#FFF6DC"),
        C("outerColor", "Outer Color", "#FF7A26"),
        I("spikes", "Spikes", 5, 0, 12),
        F("spikeLength", "Spike Length", 2.1, 0, 6),
        F("smokeAmt", "Smoke Amount", 0.55, 0, 2),
        F("smokeSize", "Smoke Size", 0.3, 0.01, 1.5),
        F("illumAmt", "Scene Illumination", 0.65, 0, 3),
        F("flashRate", "Flash Rate", 2.2, 0, 20),
        F("decay", "Decay", 5.0, 0.2, 20),
        B("autoFlash", "Auto Flash", True),
        F("manualAmt", "Manual Amount", 1.0, 0, 2),
        F("seed", "Seed", 0.57, 0, 10),
        F("jitterAmt", "Position Jitter", 0.25, 0, 1),
        F("glowAmt", "Glow Amount", 0.7, 0, 3),
        F("sparkAmt", "Spark Amount", 0.6, 0, 2),
        F("elongate", "Elongate", 1.5, 0.2, 5),
        E("shape", "Shape", ["Star", "Cross", "Cone", "Round"], 0),
        F("smokeSpeed", "Smoke Speed", 0.5, 0, 3),
    ] + stylize_tail(),
    MASK_GLSL + r"""
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_cycle = aurea.time.x * flashRate + seed * 7.0;
    float q_phase = fract(q_cycle);
    float q_env = (autoFlash > 0.5) ? exp(-q_phase * decay) * step(0.25, fx_hash(vec2(floor(q_cycle), seed * 43.0)))
                            : manualAmt;
    vec2 q_pos = flashPos + (fx_hash2(vec2(floor(q_cycle), seed * 61.0)) - 0.5) * jitterAmt * 0.08;
    vec2 q_d = uv - q_pos;
    q_d = fx_rot(q_d, -flashAngle);
    q_d.x /= elongate;
    q_d *= vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_dist = length(q_d);
    float q_ang = atan(q_d.y, q_d.x);
    float q_core = exp(-pow(q_dist / max(flashSize * 0.32, 0.001), 2.0));
    float q_outer = exp(-pow(q_dist / max(flashSize, 0.001), 1.7));
    float q_spikeShape = shape < 0.5 ? pow(abs(cos(q_ang * float(max(spikes, 1)) * 0.5)), 14.0)
                       : shape < 1.5 ? pow(abs(cos(q_ang * 2.0)), 30.0)
                       : shape < 2.5 ? smoothstep(0.9, 0.0, abs(q_ang)) * step(0.0, q_d.x)
                       : 0.35;
    float q_spikes = q_spikeShape * exp(-q_dist / max(flashSize * spikeLength * 0.55, 0.001));
    vec3 q_flash = (coreColor.rgb * q_core * 2.2
                  + outerColor.rgb * (q_outer * 0.9 + q_spikes * 1.3)) * q_env * brightnessAdj;
    float q_smokeT = (autoFlash > 0.5) ? clamp(q_phase * 2.2, 0.0, 1.0) : 0.4;
    vec2 q_smokePos = q_pos + fx_dir(flashAngle) * smokeSpeed * q_smokeT * 0.12;
    float q_smokeD = length((uv - q_smokePos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    float q_smokeTex = fx_fbm(uv * 14.0 + seed * 31.0 - aurea.time.x * smokeSpeed * 0.4, 4) * 0.5 + 0.5;
    float q_smoke = exp(-pow(q_smokeD / max(smokeSize * (0.4 + q_smokeT), 0.001), 2.0))
                  * q_smokeTex * smokeAmt * ((autoFlash > 0.5) ? smoothstep(0.02, 0.25, q_phase) * (1.0 - q_smokeT * 0.6) : 0.7);
    vec3 q_res = q_src.rgb * (1.0 + illumAmt * q_env * exp(-q_dist / max(flashSize * 3.2, 0.001)));
    q_res = mix(q_res, vec3(0.42, 0.4, 0.38), clamp(q_smoke, 0.0, 0.85));
    q_res += q_flash;
    q_res += outerColor.rgb * glowAmt * q_env * exp(-q_dist / max(flashSize * 2.4, 0.001)) * 0.5;
    vec2 q_sparkGrid = floor(uv * 160.0 + floor(q_cycle) * 19.0);
    float q_spark = step(1.0 - sparkAmt * 0.01, fx_hash(q_sparkGrid + seed * 73.0))
                  * exp(-q_dist / max(flashSize * 1.8, 0.001)) * q_env;
    q_res += vec3(1.0, 0.8, 0.45) * q_spark * 1.6;
    float q_a = clamp(q_src.a + sx_lum(q_flash) * 0.7 + q_smoke * 0.4, 0.0, 1.0);
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_a)), uv);
}
""", margin=512)

def main():
    os.makedirs(OUT, exist_ok=True)
    for slug, manifest, shaders in PLUGINS:
        d = os.path.join(OUT, slug)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "plugin.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        for i, src in enumerate(shaders, 1):
            with open(os.path.join(d, f"pass{i}.frag"), "w", encoding="utf-8") as fh:
                fh.write(SHARED + src.strip() + "\n")
        print(f"{manifest['name']['en']}: {len(manifest['params'])} params, "
              f"{len(manifest['presets'])} presets -> claude-src/sx_missing/{slug}")
    print(f"total {len(PLUGINS)} plugins")

if __name__ == "__main__":
    main()
