#!/usr/bin/env python3
"""Generator: Irrealix batch (10 effects) for AUREA — research-first rebuild.

Independent, from-scratch shader counterparts. Originals researched in
docs/research/irrealix.md; control names/order follow the originals, main
controls first, generic finishing sections last, defaults give the promo
look with zero tweaking. Run from repo root:
    python3 tools/batches/irrealix.py
Writes plugins/<slug>/{plugin.json,passN.frag}; shared.glsl + core helpers
are prepended to pass 1.
"""
import copy
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHARED = open(os.path.join(ROOT, "tools", "shared.glsl")).read().rstrip() + "\n\n"
BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]


def F(i, label, d, lo, hi):
    return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}


def I(i, label, d, lo, hi):
    return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}


def B(i, label, d=False):
    return {"id": i, "type": "bool", "label": label, "default": d}


def E(i, label, options, d=0):
    return {"id": i, "type": "enum", "label": label, "options": options, "default": d}


def C(i, label, d):
    return {"id": i, "type": "color", "label": label, "default": d}


def Pt(i, label, d):
    return {"id": i, "type": "point", "label": label, "default": d}


def A(i, label, d=0):
    return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}


def Cv(i, label):
    return {"id": i, "type": "curve", "label": label}


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def preset(name, **kw):
    return {"id": name.lower().replace(" ", "-").replace("'", ""),
            "name": name, "set": kw}


PLUGINS = []


def add(slug, name, category, summary, params, presets, shader, margin,
        finish=None, core_scale=1.0):
    """params = core controls in original order; finishing sections appended."""
    common = copy.deepcopy(COMMON_PARAMS)
    for q in common:  # per-effect neutral/promo finishing defaults
        if finish and q["id"] in finish:
            q["default"] = finish[q["id"]]
    orig = copy.deepcopy(ORIG_EXTRA[slug])
    orig_ids = [q["id"] for q in params] + [q["id"] for q in orig]
    params = params + orig + common + copy.deepcopy(V3_PARAMS)
    assert 90 <= len(params) <= 160, (slug, len(params))
    assert len({q["id"] for q in params}) == len(params), (slug, "duplicate param id")
    assert len(presets) == 13, (slug, len(presets))  # + Default = 14
    en = (f"{summary} Independent counterpart of the Irrealix tool \"{name}\" "
          f"for AUREA, written from scratch. Not affiliated with or endorsed by Irrealix.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da "
          f"Irrealix para o AUREA, escrito do zero. Sem vinculo com a Irrealix.")
    assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
    for idx, (old, new) in enumerate(CORE_PATCHES[slug]):
        want = CORE_PATCH_COUNTS.get((slug, idx), 1)
        assert shader.count(old) == want, (slug, idx, shader.count(old))
        shader = shader.replace(old, new)
    assert shader.count("vec4 aurea_main") == 1, slug
    core = shader.replace("vec4 aurea_main", "vec4 ir_core_main")
    shaders = [CORE_HELPERS + core + TRANSFORM_WRAPPER, GLOW_EXTRACT,
               V3_GLSL + FINISH_COMPOSITE]
    p1 = {"shader": "pass1.frag", "target": "fxa"}
    if core_scale != 1.0:
        p1["scale"] = core_scale
    passes = [p1,
              {"shader": "pass2.frag", "target": "fxb",
               "scale": 0.25, "inputs": {"fxa": "fxa"}},
              {"shader": "pass3.frag", "inputs": {"fxa": "fxa", "fxb": "fxb"}}]
    PLUGINS.append({
        "slug": slug, "shaders": shaders, "orig_ids": orig_ids,
        "manifest": {
            "aureaPlugin": 3.1,
            "id": f"community.irrealix.{slug}",
            "version": "2.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": name, "pt-BR": name},
            "description": {"en": en, "pt-BR": pt},
            "category": category,
            "kind": "shader",
            "params": params,
            "presets": [preset("Default")] + presets,
            "passes": passes,
            "margin": margin,
        },
    })


# ------------------------------------------------------------ core GLSL helpers
# Own maths: gradient noise + rotated-octave fbm, curl of a noise potential,
# Worley cells, OKLab/HCL color interpolation, cubic bezier closest point.
CORE_HELPERS = r"""
vec2 ir_grad(vec2 q_i) {
    float q_a = fx_hash(q_i) * 6.2831853;
    return vec2(cos(q_a), sin(q_a));
}
float ir_gnoise(vec2 q_p) {
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    vec2 q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = dot(ir_grad(q_i), q_f);
    float q_b = dot(ir_grad(q_i + vec2(1.0, 0.0)), q_f - vec2(1.0, 0.0));
    float q_c = dot(ir_grad(q_i + vec2(0.0, 1.0)), q_f - vec2(0.0, 1.0));
    float q_d = dot(ir_grad(q_i + vec2(1.0, 1.0)), q_f - vec2(1.0, 1.0));
    return 1.4142 * mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y);
}
float ir_fbm(vec2 q_p, int q_oct) {
    float q_s = 0.0; float q_a = 0.5; float q_n = 0.0;
    mat2 q_rot = mat2(0.8, 0.6, -0.6, 0.8);
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_a * ir_gnoise(q_p);
        q_p = q_rot * q_p * 2.02 + vec2(11.3, 7.9);
        q_n += q_a; q_a *= 0.5;
    }
    return q_s / max(q_n, 1e-5);
}
vec2 ir_curl(vec2 q_p, float q_evo) {
    float q_e = 0.35;
    float q_x1 = ir_fbm(q_p + vec2(q_e, 0.0) + q_evo, 2);
    float q_x0 = ir_fbm(q_p - vec2(q_e, 0.0) + q_evo, 2);
    float q_y1 = ir_fbm(q_p + vec2(0.0, q_e) + q_evo * 1.7, 2);
    float q_y0 = ir_fbm(q_p - vec2(0.0, q_e) + q_evo * 1.7, 2);
    return vec2(q_y1 - q_y0, -(q_x1 - q_x0)) / (2.0 * q_e);
}
vec2 ir_worley(vec2 q_p, out vec2 q_id) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    float q_f1 = 8.0; float q_f2 = 8.0; q_id = q_i;
    for (int q_y = -1; q_y <= 1; ++q_y)
    for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        vec2 q_o = fx_hash2(q_i + q_g);
        vec2 q_r = q_g + q_o - q_f;
        float q_d = dot(q_r, q_r);
        if (q_d < q_f1) { q_f2 = q_f1; q_f1 = q_d; q_id = q_i + q_g; }
        else if (q_d < q_f2) { q_f2 = q_d; }
    }
    return vec2(sqrt(q_f1), sqrt(q_f2));
}
// Noise flavours used across the batch. Returns roughly -1..1.
// 0 Fractal, 1 Fluid (domain-warped), 2 Cubic (blocky value), 3 Spiral, 4 Gabor-ish
float ir_noise_type(vec2 q_p, float q_type, float q_evo) {
    int q_t = int(floor(q_type + 0.5));
    if (q_t == 1) {
        vec2 q_w = vec2(ir_fbm(q_p + q_evo, 3), ir_fbm(q_p + vec2(5.2, 1.3) - q_evo, 3));
        return ir_fbm(q_p + q_w * 1.6 + q_evo * 0.6, 4);
    }
    if (q_t == 2) {
        vec2 q_i = floor(q_p);
        return fx_hash(q_i + floor(q_evo)) * 2.0 - 1.0;
    }
    if (q_t == 3) {
        float q_r = length(q_p);
        float q_a = atan(q_p.y, q_p.x);
        return sin(q_r * 3.0 - q_a * 3.0 + q_evo * 2.0
                   + ir_fbm(q_p, 3) * 2.5) * exp(-q_r * 0.08);
    }
    if (q_t == 4) {
        vec2 q_id; vec2 q_w = ir_worley(q_p * 1.4 + q_evo * 0.3, q_id);
        float q_dir = fx_hash(q_id) * 6.2831853;
        return cos(dot(q_p, vec2(cos(q_dir), sin(q_dir))) * 6.0)
               * exp(-q_w.x * q_w.x * 3.0);
    }
    return ir_fbm(q_p + q_evo, 5);
}
vec3 ir_lin2oklab(vec3 q_c) {
    float q_l = 0.4122214708 * q_c.r + 0.5363325363 * q_c.g + 0.0514459929 * q_c.b;
    float q_m = 0.2119034982 * q_c.r + 0.6806995451 * q_c.g + 0.1073969566 * q_c.b;
    float q_s = 0.0883024619 * q_c.r + 0.2817188376 * q_c.g + 0.6299787005 * q_c.b;
    vec3 q_v = pow(max(vec3(q_l, q_m, q_s), vec3(0.0)), vec3(0.3333333));
    return vec3(0.2104542553 * q_v.x + 0.7936177850 * q_v.y - 0.0040720468 * q_v.z,
                1.9779984951 * q_v.x - 2.4285922050 * q_v.y + 0.4505937099 * q_v.z,
                0.0259040371 * q_v.x + 0.7827717662 * q_v.y - 0.8086757660 * q_v.z);
}
vec3 ir_oklab2lin(vec3 q_c) {
    float q_l = q_c.x + 0.3963377774 * q_c.y + 0.2158037573 * q_c.z;
    float q_m = q_c.x - 0.1055613458 * q_c.y - 0.0638541728 * q_c.z;
    float q_s = q_c.x - 0.0894841775 * q_c.y - 1.2914855480 * q_c.z;
    vec3 q_v = vec3(q_l, q_m, q_s);
    q_v = q_v * q_v * q_v;
    return vec3( 4.0767416621 * q_v.x - 3.3077115913 * q_v.y + 0.2309699292 * q_v.z,
                -1.2684380046 * q_v.x + 2.6097574011 * q_v.y - 0.3413193965 * q_v.z,
                -0.0041960863 * q_v.x - 0.7034186147 * q_v.y + 1.7076147010 * q_v.z);
}
// Interpolate two linear colors: 0 RGB, 1 OKLab, 2 HCL (hue path by q_hueDir)
vec3 ir_mix_col(vec3 q_a, vec3 q_b, float q_t, float q_space, float q_hueDir) {
    int q_s = int(floor(q_space + 0.5));
    if (q_s == 1) return ir_oklab2lin(mix(ir_lin2oklab(q_a), ir_lin2oklab(q_b), q_t));
    if (q_s == 2) {
        vec3 q_la = ir_lin2oklab(q_a); vec3 q_lb = ir_lin2oklab(q_b);
        float q_ca = length(q_la.yz); float q_cb = length(q_lb.yz);
        float q_ha = atan(q_la.z, q_la.y); float q_hb = atan(q_lb.z, q_lb.y);
        float q_d = q_hb - q_ha;
        int q_hd = int(floor(q_hueDir + 0.5));
        if (q_hd == 0) q_d = mod(q_d + 3.14159265, 6.2831853) - 3.14159265;
        else if (q_hd == 1) { q_d = mod(q_d + 3.14159265, 6.2831853) - 3.14159265;
                              q_d = q_d > 0.0 ? q_d - 6.2831853 : q_d + 6.2831853; }
        else if (q_hd == 2) q_d = mod(q_d, 6.2831853);
        else q_d = mod(q_d, 6.2831853) - 6.2831853;
        float q_h = q_ha + q_d * q_t;
        float q_c = mix(q_ca, q_cb, q_t);
        return ir_oklab2lin(vec3(mix(q_la.x, q_lb.x, q_t),
                                 q_c * cos(q_h), q_c * sin(q_h)));
    }
    return mix(q_a, q_b, q_t);
}
vec3 ir_grad5(float q_t, vec3 q_c1, vec3 q_c2, vec3 q_c3, vec3 q_c4, vec3 q_c5,
              float q_space, float q_hueDir) {
    q_t = clamp(q_t, 0.0, 1.0) * 4.0;
    if (q_t < 1.0) return ir_mix_col(q_c1, q_c2, q_t, q_space, q_hueDir);
    if (q_t < 2.0) return ir_mix_col(q_c2, q_c3, q_t - 1.0, q_space, q_hueDir);
    if (q_t < 3.0) return ir_mix_col(q_c3, q_c4, q_t - 2.0, q_space, q_hueDir);
    return ir_mix_col(q_c4, q_c5, q_t - 3.0, q_space, q_hueDir);
}
vec2 ir_bez(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_u * q_a + 3.0 * q_u * q_u * q_t * q_b
         + 3.0 * q_u * q_t * q_t * q_c + q_t * q_t * q_t * q_d;
}
vec2 ir_bez_tan(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {
    float q_u = 1.0 - q_t;
    vec2 q_v = 3.0 * q_u * q_u * (q_b - q_a) + 6.0 * q_u * q_t * (q_c - q_b)
             + 3.0 * q_t * q_t * (q_d - q_c);
    return q_v / max(length(q_v), 1e-5);
}
// Closest point on a cubic bezier (all in layer px). Returns vec4(u, signedDist,
// closest.x, closest.y); sign from tangent cross product.
vec4 ir_closest_bez(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, int q_steps) {
    float q_bestD = 1e9; float q_bestU = 0.0; vec2 q_bestP = q_a;
    vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 40; ++q_i) {
        if (q_i > q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        vec2 q_cur = ir_bez(q_a, q_b, q_c, q_d, q_t);
        vec2 q_pa = q_p - q_prev; vec2 q_ba = q_cur - q_prev;
        float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
        vec2 q_cp = q_prev + q_ba * q_h;
        float q_dist = length(q_p - q_cp);
        if (q_dist < q_bestD) {
            q_bestD = q_dist; q_bestP = q_cp;
            q_bestU = (float(q_i - 1) + q_h) / float(q_steps);
        }
        q_prev = q_cur;
    }
    vec2 q_tan = ir_bez_tan(q_a, q_b, q_c, q_d, q_bestU);
    float q_sign = sign(q_tan.x * (q_p.y - q_bestP.y) - q_tan.y * (q_p.x - q_bestP.x));
    return vec4(q_bestU, q_bestD * (q_sign == 0.0 ? 1.0 : q_sign), q_bestP);
}
float ir_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}

"""

# ------------------------------------------------------------ finishing sections
# Last in the panel, neutral by default; per-effect defaults via finish={}.
COMMON_PARAMS = [
    F("glowAmount", "Glow Amount (%)", 0, 0, 200),
    F("glowRadius", "Glow Radius (px)", 30, 0, 180),
    F("glowThreshold", "Glow Threshold (%)", 55, 0, 100),
    F("glowSoftness", "Glow Threshold Softness (%)", 30, 0, 100),
    C("glowTint", "Glow Tint", "#FFD9A0"),
    F("glowSaturation", "Glow Saturation (%)", 100, 0, 200),
    E("glowBlendMode", "Glow Blend Mode", ["Add", "Screen", "Soft Light", "Lighten"], 0),
    I("glowQuality", "Glow Quality", 24, 4, 48),
    F("gradeBrightness", "Grade Brightness (%)", 100, 0, 200),
    F("gradeContrast", "Grade Contrast (%)", 100, 0, 200),
    F("gradeSaturation", "Grade Saturation (%)", 100, 0, 200),
    A("gradeHueShift", "Grade Hue Shift", 0),
    F("gradeGamma", "Grade Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade Temperature", 0, -100, 100),
    F("gradeTint", "Grade Tint (G-M)", 0, -100, 100),
    F("gradeShadows", "Grade Shadows", 0, -100, 100),
    F("gradeHighlights", "Grade Highlights", 0, -100, 100),
    F("gradeVibrance", "Grade Vibrance", 0, -100, 100),
    F("grainAmount", "Grain Amount (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.6, 0.5, 12),
    F("grainColorAmount", "Grain Color (%)", 25, 0, 100),
    B("grainAnimated", "Animated Grain", True),
    F("grainSoftness", "Grain Softness (%)", 35, 0, 100),
    F("vignetteAmount", "Vignette Amount (%)", 0, 0, 100),
    F("vignetteSize", "Vignette Size (%)", 62, 0, 100),
    F("vignetteSoftness", "Vignette Softness (%)", 58, 0, 100),
    C("vignetteColor", "Vignette Color", "#000000"),
    E("finalBlendMode", "Final Blend Mode", BLEND, 0),
    F("amount", "Amount (%)", 100, 0, 100),
    F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    F("finalOpacity", "Final Opacity (%)", 100, 0, 100),
]

GLOW_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    if (glowAmount < 0.01) return vec4(0.0);
    vec4 q_blur = fx_blur_tex(fxa, uv, glowRadius, int(glowQuality + 0.5));
    vec4 q_bright = fx_bright(q_blur, glowThreshold * 0.01,
                              0.02 + glowSoftness * 0.006);
    vec3 q_g = q_bright.rgb;
    q_g = mix(vec3(fx_luma(q_g)), q_g, glowSaturation * 0.01);
    q_g *= fx_lin(glowTint.rgb) * 2.2 * (glowAmount * 0.01);
    return vec4(max(q_g, vec3(0.0)), clamp(fx_luma(q_g), 0.0, 1.0));
}
"""

FINISH_COMPOSITE = r"""
vec3 fin_grade(vec3 q_rgb) {
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_rgb = (q_rgb - 0.18) * gradeContrast * 0.01 + 0.18;
    q_rgb *= gradeBrightness * 0.01;
    q_rgb *= vec3(1.0 + gradeTemperature * 0.0028, 1.0 - gradeTint * 0.0022,
                  1.0 - gradeTemperature * 0.0028);
    float q_l = fx_luma(q_rgb);
    float q_sh = 1.0 - clamp(q_l, 0.0, 1.0);
    q_rgb += gradeShadows * 0.0016 * q_sh * q_sh;
    q_rgb += gradeHighlights * 0.0016 * clamp(q_l, 0.0, 1.0) * clamp(q_l, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + gradeHueShift / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * gradeSaturation * 0.01
                    + gradeVibrance * 0.01 * (1.0 - q_hsv.y) * q_hsv.y, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    if (v3ShowDetail > 0.5) {
        if (v3ChromaAmt > 0.01) {
            vec2 q_caOff = vec2(cos(v3ChromaAngle), sin(v3ChromaAngle))
                         * v3ChromaAmt / aurea.resolution.xy;
            q_base.r = textureLod(fxa, uv + q_caOff, 0.0).r;
            q_base.b = textureLod(fxa, uv - q_caOff, 0.0).b;
        }
        if (v3SoftBlurAmt > 0.01)
            q_base = mix(q_base,
                         fx_blur_tex(fxa, uv, v3SoftRadius, 16),
                         v3SoftBlurAmt * 0.01);
        if (v3SharpenAmt > 0.01) {
            vec4 q_blurS = fx_blur_tex(fxa, uv, v3SharpenRadius, 12);
            vec4 q_diff = q_base - q_blurS;
            float q_gate = smoothstep(v3SharpenThresh,
                                      v3SharpenThresh + 0.05,
                                      fx_luma(abs(q_diff.rgb)));
            q_base += q_diff * v3SharpenAmt * 0.01 * q_gate;
        }
    }
    vec4 q_st = fx_straight(q_base);
    int q_gm = int(floor(glowBlendMode + 0.5));
    vec3 q_rgb = q_st.rgb;
    if (q_gm == 1) q_rgb = q_rgb + q_glow.rgb - q_rgb * q_glow.rgb;
    else if (q_gm == 2) q_rgb = fx_blend(q_rgb, clamp(q_rgb + q_glow.rgb, 0.0, 1.5), 5.0);
    else if (q_gm == 3) q_rgb = max(q_rgb, q_glow.rgb);
    else q_rgb = q_rgb + q_glow.rgb;
    float q_a = clamp(q_base.a + q_glow.a * (1.0 - q_base.a), 0.0, 1.0);
    q_rgb = fin_grade(max(q_rgb, vec3(0.0)));
    if (v3ShowGrade > 0.5) q_rgb = v3_grade_ext(q_rgb);
    if (v3ShowHsl > 0.5) q_rgb = v3_hsl_ext(q_rgb);
    if (v3ShowDetail > 0.5) {
        if (v3PosterizeMix > 0.01) {
            float q_lv = max(v3PosterizeLevels, 2.0);
            vec3 q_post = floor(clamp(q_rgb, 0.0, 1.0) * q_lv) / q_lv;
            q_rgb = mix(q_rgb, q_post, v3PosterizeMix * 0.01);
        }
        if (v3InvertAmt > 0.01)
            q_rgb = mix(q_rgb, max(vec3(0.72) - q_rgb, vec3(0.0)),
                        v3InvertAmt * 0.01);
        if (v3PulseAmt > 0.01)
            q_rgb *= 1.0 + sin(aurea.time.x * v3PulseSpeed * 6.2831853)
                   * v3PulseAmt * 0.005;
        if (v3DitherAmt > 0.01)
            q_rgb += (fx_hash(floor(fx_px(uv)) + seed) - 0.5)
                   * v3DitherAmt * 0.0008;
    }
    vec4 q_effect = fx_out(vec4(q_rgb, q_a));
    vec4 q_src = fx_src(uv);
    vec4 q_comp = fx_composite(q_effect, q_src, finalBlendMode);
    float q_mix = clamp(amount * 0.01 * (1.0 - blendOriginal * 0.01), 0.0, 1.0);
    vec4 q_res = mix(q_src, q_comp, q_mix);
    if (v3ShowMask > 0.5) {
        if (v3BlendAmt > 0.01) {
            float q_bmMap = v3BlendMode < 0.5 ? 0.0
                : v3BlendMode < 1.5 ? 1.0 : v3BlendMode < 2.5 ? 3.0
                : v3BlendMode < 3.5 ? 4.0 : v3BlendMode < 4.5 ? 5.0
                : v3BlendMode < 5.5 ? 8.0 : v3BlendMode < 6.5 ? 2.0 : 9.0;
            q_res = mix(q_res, fx_composite(q_res, q_src, q_bmMap),
                        v3BlendAmt * 0.01);
        }
        vec2 q_luvM = aurea_layer_uv(uv);
        vec2 q_md = (q_luvM - v3MaskCenter)
                  / max(vec2(v3MaskWidth, v3MaskHeight) * 0.005, vec2(0.01));
        float q_m = smoothstep(1.0, 1.0 - v3MaskFeather * 0.01,
                               length(q_md));
        if (v3MaskInvert > 0.5) q_m = 1.0 - q_m;
        q_res = mix(q_src, q_res,
                    mix(1.0, v3MaskInside * 0.01, q_m));
        vec4 q_rstM = fx_straight(q_res);
        q_rstM.a = clamp(pow(clamp(q_rstM.a, 0.0, 1.0),
                             1.0 / max(v3AlphaGamma, 0.05))
                         * v3AlphaGain * 0.01, 0.0, 1.0);
        if (v3VigAmt > 0.01) {
            float q_vd = length((q_luvM - 0.5) * vec2(1.0, 1.15)) * 1.7;
            float q_vv = smoothstep(v3VigMid * 0.011, v3VigMid * 0.011 + 0.45,
                                    q_vd) * v3VigAmt * 0.01;
            q_rstM.rgb = mix(q_rstM.rgb, fx_lin(v3VigColor.rgb),
                             clamp(q_vv, 0.0, 1.0));
        }
        q_res = fx_out(q_rstM);
    }
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(uv) / max(grainSize, 0.25));
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
        vec3 q_hash = vec3(fx_hash(q_gp + seed * 1.31 + q_frame * 17.17),
                           fx_hash(q_gp + 43.7 + seed + q_frame * 29.31),
                           fx_hash(q_gp + 91.3 + seed * 0.71 + q_frame * 41.77));
        vec3 q_soft = vec3(fx_noise(q_gp * 0.85 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 27.9 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 63.4 + q_frame * 3.1));
        vec3 q_grain = mix(q_hash, q_soft, grainSoftness * 0.01) - 0.5;
        q_grain = mix(vec3(q_grain.x), q_grain, grainColorAmount * 0.01);
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = max(q_rst.rgb + q_grain * grainAmount * 0.0035, vec3(0.0));
        q_res = fx_out(q_rst);
    }
    if (vignetteAmount > 0.01) {
        vec2 q_luv = aurea_layer_uv(uv);
        float q_d = length((q_luv - 0.5) * vec2(1.0, 1.15)) * 1.7;
        float q_v = smoothstep(vignetteSize * 0.011,
                               vignetteSize * 0.011 + 0.15 + vignetteSoftness * 0.008,
                               q_d) * vignetteAmount * 0.01;
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = mix(q_rst.rgb, fx_lin(vignetteColor.rgb), clamp(q_v, 0.0, 1.0));
        q_res = fx_out(q_rst);
    }
    return q_res * clamp(finalOpacity * 0.01, 0.0, 1.0);
}
"""


# ================================================================ v3 pass
# Complete original control sets (docs/research/irrealix.md + vendor docs
# re-checked 2026-12-19) first, then functional extensions behind
# visible_if section toggles (hidden by default; toggle also enables the
# section in GLSL). Extension defaults are neutral: promo look unchanged.
def vis(params, toggle):
    for q in params:
        q["visible_if"] = {"param": toggle, "equals": True}
    return params


V3_PARAMS = (
    [B("v3ShowGrade", "Show: Color Grade", False)] + vis([
        F("v3LiftR", "Grade: Lift Red", 0, -0.5, 0.5),
        F("v3LiftG", "Grade: Lift Green", 0, -0.5, 0.5),
        F("v3LiftB", "Grade: Lift Blue", 0, -0.5, 0.5),
        F("v3GainR", "Grade: Gain Red", 1, 0, 2),
        F("v3GainG", "Grade: Gain Green", 1, 0, 2),
        F("v3GainB", "Grade: Gain Blue", 1, 0, 2),
        F("v3Whites", "Grade: Whites (%)", 0, -100, 100),
        F("v3Blacks", "Grade: Blacks (%)", 0, -100, 100),
        F("v3Dehaze", "Grade: Dehaze (%)", 0, -100, 100),
        C("v3SplitShadowColor", "Grade: Split Shadow Color", "#224466"),
        F("v3SplitShadowAmt", "Grade: Split Shadow (%)", 0, 0, 100),
        C("v3SplitHighColor", "Grade: Split Highlight Color", "#FFCC99"),
        F("v3SplitHighAmt", "Grade: Split Highlight (%)", 0, 0, 100),
        F("v3SplitBalance", "Grade: Split Balance (%)", 0, -100, 100),
        F("v3MonoAmt", "Grade: Monochrome (%)", 0, 0, 100),
        C("v3MonoColor", "Grade: Mono Tint", "#FFFFFF"),
    ], "v3ShowGrade")
    + [B("v3ShowHsl", "Show: HSL Bands", False)] + vis([
        F(f"v3Hsl{n}Hue", f"HSL {n}: Hue (deg)", 0, -180, 180)
        for n in ("Red", "Yellow", "Green", "Cyan", "Blue", "Magenta")
    ] + [
        F(f"v3Hsl{n}Sat", f"HSL {n}: Saturation (%)", 0, -100, 100)
        for n in ("Red", "Yellow", "Green", "Cyan", "Blue", "Magenta")
    ], "v3ShowHsl")
    + [B("v3ShowDetail", "Show: Detail / FX", False)] + vis([
        F("v3SharpenAmt", "Detail: Sharpen (%)", 0, 0, 300),
        F("v3SharpenRadius", "Detail: Sharpen Radius (px)", 2, 0.5, 20),
        F("v3SharpenThresh", "Detail: Sharpen Threshold", 0, 0, 0.5),
        F("v3SoftBlurAmt", "Detail: Soft Blur (%)", 0, 0, 100),
        F("v3SoftRadius", "Detail: Soft Radius (px)", 8, 1, 80),
        F("v3ChromaAmt", "Detail: Chromatic Aberration (px)", 0, 0, 40),
        A("v3ChromaAngle", "Detail: CA Angle", 0),
        F("v3PosterizeMix", "Detail: Posterize Mix (%)", 0, 0, 100),
        F("v3PosterizeLevels", "Detail: Posterize Levels", 8, 2, 64),
        F("v3InvertAmt", "Detail: Invert (%)", 0, 0, 100),
        F("v3DitherAmt", "Detail: Dither (%)", 0, 0, 100),
        F("v3PulseAmt", "Detail: Pulse Amount (%)", 0, 0, 100),
        F("v3PulseSpeed", "Detail: Pulse Speed (Hz)", 1, 0, 10),
    ], "v3ShowDetail")
    + [B("v3ShowMask", "Show: Mask / Blend", False)] + vis([
        Pt("v3MaskCenter", "Mask: Ellipse Center", [0.5, 0.5]),
        F("v3MaskWidth", "Mask: Width (%)", 200, 1, 300),
        F("v3MaskHeight", "Mask: Height (%)", 200, 1, 300),
        F("v3MaskFeather", "Mask: Feather (%)", 20, 0, 100),
        B("v3MaskInvert", "Mask: Invert", False),
        F("v3MaskInside", "Mask: Effect Inside (%)", 100, 0, 100),
        F("v3AlphaGamma", "Mask: Alpha Gamma", 1, 0.2, 3),
        F("v3AlphaGain", "Mask: Alpha Gain (%)", 100, 0, 300),
        E("v3BlendMode", "Mask: Blend Mode",
          ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten",
           "Multiply", "Difference"], 0),
        F("v3BlendAmt", "Mask: Blend Amount (%)", 0, 0, 100),
        F("v3VigMid", "Mask: Vignette Midpoint (%)", 50, 0, 100),
        F("v3VigAmt", "Mask: Vignette Amount (%)", 0, 0, 100),
        C("v3VigColor", "Mask: Vignette Color", "#000000"),
    ], "v3ShowMask")
    + [B("v3ShowTransform", "Show: Transform / Warp", False)] + vis([
        F("v3Scale", "Transform: Scale (%)", 100, 10, 400),
        F("v3OffsetX", "Transform: Offset X (%)", 0, -100, 100),
        F("v3OffsetY", "Transform: Offset Y (%)", 0, -100, 100),
        A("v3Rotation", "Transform: Rotation", 0),
        B("v3FlipH", "Transform: Flip Horizontal", False),
        B("v3FlipV", "Transform: Flip Vertical", False),
        F("v3KaleidoAmt", "Warp: Kaleidoscope (%)", 0, 0, 100),
        I("v3KaleidoSegments", "Warp: Kaleido Segments", 6, 2, 24),
        F("v3SwirlAmt", "Warp: Swirl (deg)", 0, -360, 360),
        F("v3SwirlRadius", "Warp: Swirl Radius (%)", 60, 5, 200),
    ], "v3ShowTransform")
)

# Missing original controls per effect (vendor docs), appended after the
# existing core controls and before finishing sections.
ORIG_EXTRA = {
    "dust-transition": [
        F("gradientNoiseAmount", "Gradient Ramp Noise (%)", 25, 0, 100),
        F("gradientNoiseScale", "Gradient Noise Scale", 3.0, 0.2, 20),
        E("gradientBlendMode", "Gradient Blend Mode",
          ["Normal", "Add", "Multiply", "Screen"], 0),
        E("drawMode", "Draw Mode", ["All", "Particles Only", "Solid Only"], 0),
        F("edgeAA", "Edge Anti-Aliasing (%)", 50, 0, 100),
        C("shineColor", "Shine Color", "#FFFFFF"),
        F("particleLife", "Particle Life (%)", 62, 10, 100),
        F("turbulenceAmount", "Turbulence Amount (%)", 0, 0, 200),
        F("turbulenceScale", "Turbulence Scale", 2.5, 0.2, 20),
        F("distortionEvolution", "Distortion Evolution", 0, -200, 200),
        B("reverseTransition", "Reverse Transition", False),
    ],
    "free-gradient": [
        E("placementMode", "Placement Mode", ["2 Points", "Parametric"], 0),
        A("parametricAngle", "Parametric Angle", -35),
        Pt("parametricCenter", "Parametric Center", [0.5, 0.5]),
        F("parametricLength", "Parametric Length (%)", 70, 1, 200),
        B("gradientReflect", "Gradient Reflect", False),
        F("stop2Position", "Color Stop 2 Position (%)", 25, 0, 100),
        F("stop3Position", "Color Stop 3 Position (%)", 50, 0, 100),
        F("stop4Position", "Color Stop 4 Position (%)", 75, 0, 100),
        E("distortionType", "Distortion Noise Type",
          ["Fractal", "Fluid", "Cubic", "Spiral", "Gabor"], 1),
        F("distortionEvolution", "Distortion Evolution", 0, -200, 200),
        F("ditheringSeed", "Dithering Seed", 0, 0, 999),
        B("ditheringFixLoopEdge", "Dithering Fix Loop Edge", False),
        E("opacityMode", "Opacity Mode",
          ["Affect Result", "Affect Gradient"], 0),
        F("stripesGap", "Stripes Gap (%)", 0, 0, 90),
    ],
    "gaussian-splatting": [
        F("alignRotationX", "Align Rotation X (deg)", 0, -180, 180),
        F("alignRotationY", "Align Rotation Y (deg)", 0, -180, 180),
        F("alignRotationZ", "Align Rotation Z (deg)", 0, -180, 180),
        E("cropShape", "Crop Shape", ["None", "Sphere", "Box"], 0),
        F("cropRadius", "Crop Radius (%)", 70, 1, 200),
        Pt("cropCenter", "Crop Center", [0.5, 0.5]),
        F("cropYPlane", "Crop Y Plane (%)", 100, -100, 100),
        F("modelScale", "Model Scale (%)", 100, 10, 400),
        Pt("modelPosition", "Model Position", [0.5, 0.5]),
        F("rampColorAmount", "Ramp Color Amount (%)", 0, 0, 100),
        C("rampColorLow", "Ramp Color Low", "#1B2B8F"),
        C("rampColorHigh", "Ramp Color High", "#FF7A3C"),
        F("hdrAmount", "HDR Amount (%)", 0, 0, 200),
        F("depthPassAmount", "Depth Pass Amount (%)", 0, 0, 100),
        F("splatScaleNoise", "Splat Scale Noise (%)", 0, 0, 100),
    ],
    "loop-flow": [
        Cv("blendCurve1", "Blend Curve Layer 1"),
        F("blendCurve1Amount", "Blend Curve 1 Amount (%)", 0, 0, 100),
        Cv("blendCurve2", "Blend Curve Layer 2"),
        F("blendCurve2Amount", "Blend Curve 2 Amount (%)", 0, 0, 100),
        F("distortionAmount", "Distortion Amount (%)", 0, 0, 100),
        F("distortionScale", "Distortion Scale", 3.0, 0.2, 20),
        E("cycleMode", "Cycle Mode", ["Loop", "Start Once", "Stop At End"], 0),
        A("flowAngleOffset", "Flow Angle Offset", 0),
        F("phaseRandomize", "Phase Randomize (%)", 0, 0, 100),
        B("maskInvert", "Invert Mask Area", False),
        F("blendSoftness", "Blend Softness (%)", 50, 0, 100),
        F("flowStretch", "Flow Stretch (%)", 100, 0, 300),
    ],
    "mosaic-art": [
        L("cellScaleLayer", "Cell Scale Layer"),
        F("cellScaleLayerFactor", "Cell Scale Layer Factor (%)", 0, -200, 200),
        Cv("cellOffsetRamp", "Cell Offset Ramp"),
        F("cellOffsetRampAmount", "Cell Offset Ramp Amount (%)", 0, 0, 100),
        F("cellOffsetRowsDelay", "Cell Offset Rows Delay (%)", 0, 0, 100),
        F("cellOffsetRandomize", "Cell Offset Randomize (px)", 0, 0, 200),
        E("tileTextureType", "Tile Texture Type",
          ["Current Frame", "Timeline"], 0),
        E("tileBlendMode", "Tile Blend Mode", ["Multiply", "Normal"], 0),
        F("tileIndexSourceFactor", "Tile Index Source Factor (%)", 50, 0, 100),
        F("tileIndexOffset", "Tile Index Offset", 0, -100, 100),
        F("tileIndexRandomize", "Tile Index Randomize (%)", 0, 0, 100),
        I("colorCircleCount", "Color Circle Colors Count", 5, 1, 16),
        F("colorCircleMaxOffset", "Color Circle Max Offset", 60, 0, 180),
        E("colorCircleInvertMode", "Color Circle Invert Mode",
          ["Normal", "Inverted", "Checkmate Inverted"], 0),
        F("colorCircleNoiseAmplitude", "Color Circle Noise Amplitude (%)",
          0, 0, 100),
        F("colorCircleNoiseScale", "Color Circle Noise Scale", 3.0, 0.2, 20),
        F("tileOffsetXValue", "Tile Offset X Value (%)", 0, -100, 100),
        F("tileOffsetYValue", "Tile Offset Y Value (%)", 0, -100, 100),
        F("tileOffsetRandomize", "Tile Offset Randomize (%)", 0, 0, 100),
        A("tileRotationOffset", "Tile Rotation Offset", 0),
        F("tileRotationRandomize", "Tile Rotation Randomize (deg)", 0, 0, 360),
        F("tileShutterAmount", "Tile Shutter Amount (%)", 0, 0, 100),
        F("antiAliasing", "Anti-Aliasing (%)", 50, 0, 100),
        E("renderBlendMode", "Render Blend Mode", ["Normal", "Add"], 0),
    ],
    "nebulosity": [
        F("formWidth", "Form Width (%)", 100, 10, 300),
        F("formHeight", "Form Height (%)", 100, 10, 300),
        F("formDepth", "Form Depth (%)", 100, 10, 300),
        E("maskingMode", "Masking Mode", ["Subtract", "Multiply"], 0),
        Pt("transformPosition", "Transform Position", [0.5, 0.5]),
        A("transformRotation", "Transform Rotation", 0),
        F("transformScale", "Transform Scale (%)", 100, 10, 300),
        B("noise1Enabled", "Noise 1 Enabled", True),
        B("noise2Enabled", "Noise 2 Enabled", True),
        B("noise3Enabled", "Noise 3 Enabled", True),
        E("emissionGradientBase", "Emission Gradient Base",
          ["Density", "Radial Coords", "Noise"], 0),
        F("emissionAmount", "Emission Amount (%)", 100, 0, 250),
        F("starsCount", "Stars Count (%)", 100, 0, 300),
        F("fastStarsAmount", "Fast Stars Amount (%)", 0, 0, 100),
        F("jitterAmount", "Render Steps Jittering (%)", 50, 0, 100),
        F("lightFalloff", "Light Falloff (%)", 100, 0, 300),
        F("zDepthNear", "Z Depth Near (%)", 0, 0, 100),
        F("zDepthFar", "Z Depth Far (%)", 100, 0, 100),
    ],
    "potok": [
        B("drawNoise", "Draw Noise", True),
        B("drawLines", "Draw Lines", True),
        F("noiseSpeed", "Noise Speed (%)", 100, 0, 300),
        F("noiseScaleY", "Noise Scale Y (%)", 100, 5, 400),
        F("layerMultiplierValue", "Layer Multiplier Value (%)", 100, 0, 300),
        B("layerLightnessInvert", "Layer Lightness Invert", False),
        F("gradientScaleBase", "Gradient Scale Base (%)", 50, 0, 100),
        F("gradientRandomizeFrequency", "Gradient Randomize Frequency",
          9, 1, 40),
        F("reflectionScale", "Reflection Scale (%)", 100, 0, 300),
        E("gradientInterpolation", "Gradient Interpolation",
          ["RGB", "OKLab", "HCL"], 1),
        F("linesOffset", "Lines Offset (%)", 0, -100, 100),
        B("linesOffsetLoop", "Lines Offset Loop", True),
        F("linesGradientOffset", "Lines Gradient Offset", 0, -180, 180),
        F("linesGradientScale", "Lines Gradient Scale (%)", 100, 5, 400),
        F("linesAlpha", "Lines Alpha (%)", 100, 0, 100),
        F("linesWidthRandomize", "Lines Width Randomize (%)", 0, 0, 100),
        F("linesGradientRandomize", "Lines Gradient Randomize (%)", 0, 0, 100),
        E("alphaNoiseType", "Lines Alpha Noise Type",
          ["Fluid", "Voronoi", "Smoke", "Worley"], 0),
        F("alphaNoiseThreshold", "Lines Alpha Threshold (%)", 50, 0, 100),
        F("alphaNoiseScale", "Alpha Noise Scale", 3.0, 0.2, 20),
        F("alphaNoiseEvolution", "Alpha Noise Evolution", 0, -200, 200),
        I("alphaNoiseComplexity", "Alpha Noise Complexity", 4, 1, 8),
        F("alphaNoiseRandomize", "Alpha Noise Randomize (%)", 0, 0, 100),
    ],
    "reka-grid": [
        F("radiusNoiseOffset", "Radius Noise&Layer Offset (%)", 0, -100, 100),
        F("rotationLayerFactor", "Rotation Layer Factor (deg)", 0, -360, 360),
        F("offsetXLayerFactor", "Offset X Layer Factor (px)", 0, -200, 200),
        F("offsetYLayerFactor", "Offset Y Layer Factor (px)", 0, -200, 200),
        F("colorLayerFactor", "Color Layer Factor (%)", 60, -200, 200),
        F("alphaLayerFactor", "Alpha Layer Factor (%)", 0, -100, 100),
        F("visibilityLayerFactor", "Visibility Layer Factor (%)", 0, -100, 100),
        Pt("noiseOffset", "Noise Offset", [0.5, 0.5]),
        L("noiseMultLayer", "Noise Mult Layer"),
        F("noiseLayerAmount", "Noise Mult Layer Amount (%)", 0, 0, 100),
        F("gradientAmount", "Gradient Amount (%)", 0, 0, 100),
        C("color3", "Color 3", "#FFD42B"),
        F("zOffsetNoise", "Z Offset Noise (%)", 0, 0, 100),
        F("spriteTimelineOffset", "Sprite Timeline Offset (%)", 0, -100, 100),
        F("shapeScaleX", "Shape Scale X (%)", 100, 10, 300),
        F("shapeScaleY", "Shape Scale Y (%)", 100, 10, 300),
    ],
    "stretch": [
        Cv("distortionRamp", "Distortion Ramp"),
        F("distortionRampAmount", "Distortion Ramp Amount (%)", 0, 0, 100),
        F("opacityAcrossAmount", "Opacity Across Amount (%)", 0, 0, 100),
        F("opacityAcrossStart", "Opacity Across Start (%)", 100, 0, 100),
        F("opacityAcrossEnd", "Opacity Across End (%)", 20, 0, 100),
        E("noiseType", "Noise Type",
          ["Fractal", "Fluid", "Cubic", "Spiral", "Gabor"], 1),
        F("stripsCount", "Strips Count (%)", 100, 5, 400),
        C("meshPreviewColor", "Mesh Preview Color", "#00E5FF"),
        F("stretchCenter", "Stretch Center (%)", 50, 0, 100),
        F("loopSpeed", "Loop Speed (%)", 100, 0, 300),
        F("bandOffset", "Band Offset (%)", 0, -100, 100),
        F("sourceOffset", "Source Offset (%)", 0, -100, 100),
    ],
    "volna": [
        F("basePointsDensity", "Base Points Density (%)", 55, 0, 100),
        F("thicknessRampOffset", "Thickness Ramp Offset (%)", 0, -200, 200),
        F("thicknessRampScale", "Thickness Ramp Scale (%)", 100, 5, 400),
        B("thicknessRampLoop", "Thickness Ramp Loop", False),
        F("opacityRampOffset", "Opacity Ramp Offset (%)", 0, -200, 200),
        F("opacityRampScale", "Opacity Ramp Scale (%)", 100, 5, 400),
        B("opacityRampLoop", "Opacity Ramp Loop", False),
        F("gradientRandom", "Gradient Offset Random (%)", 8, 0, 100),
        F("sine1Amount", "Sine 1 Amount (px)", 0, 0, 200),
        F("sine1Frequency", "Sine 1 Frequency", 42, 0, 200),
        F("sine2Amount", "Sine 2 Amount (px)", 0, 0, 200),
        F("sine2Frequency", "Sine 2 Frequency", 17, 0, 200),
        E("sinsOperation", "Sins Operation", ["Add", "Multiply", "Max"], 0),
        B("invertPathDirection", "Invert Path Direction", False),
        E("arrowHeadStart", "Arrow Head Start", ["None", "Arrow"], 0),
        E("arrowHeadEnd", "Arrow Head End", ["None", "Arrow"], 1),
        F("trimStart", "Trim Start (%)", 0, 0, 100),
        F("spriteAmount", "Sprites Amount (%)", 0, 0, 100),
        L("spriteLayer", "Sprite Layer"),
        E("hueDirection", "Hue Direction",
          ["Shortest", "Longest", "Clockwise", "Counter-Clockwise"], 0),
    ],
}

# Core-shader wiring for ORIG_EXTRA: (old, new) exact replacements applied
# to each effect's shader string in add(); count asserted in add().
CORE_PATCHES = {
    "dust-transition": [
        ("float q_comp = transitionCompletion * 0.01;",
         "float q_comp = transitionCompletion * 0.01;\n"
         "    if (reverseTransition > 0.5) q_comp = 1.0 - q_comp;"),
        ("float q_edge = smoothstep(0.012, -0.012, q_age);",
         "float q_ew = 0.002 + edgeAA * 0.0004;\n"
         "    float q_edge = smoothstep(q_ew, -q_ew, q_age);"),
        ("float q_life = 0.62;",
         "float q_life = clamp(particleLife * 0.01, 0.05, 1.0);"),
        ("float q_t = aurea.time.x * distortionSpeed * 0.02;",
         "float q_t = aurea.time.x * distortionSpeed * 0.02\n"
         "              + distortionEvolution * 0.05;"),
        ("vec2 q_px = q_noise * distortionAmplitude * q_age",
         "if (turbulenceAmount > 0.01)\n"
         "        q_noise += ir_curl(q_p * turbulenceScale, q_t * 1.3)\n"
         "                 * turbulenceAmount * 0.008;\n"
         "    vec2 q_px = q_noise * distortionAmplitude * q_age"),
        ("""        q_col.rgb = mix(q_col.rgb, q_ramp * (0.35 + fx_luma(q_col.rgb)),
                        gradientRampAmount * 0.01);""",
         """        float q_gn = ir_fbm(aurea_layer_uv(q_cellUv) * gradientNoiseScale
                            + q_lseed, 3);
        float q_gamt = clamp(gradientRampAmount * 0.01
                             * (1.0 + q_gn * gradientNoiseAmount * 0.02),
                             0.0, 1.0);
        vec3 q_rampCol = q_ramp * (0.35 + fx_luma(q_col.rgb));
        int q_gb = int(floor(gradientBlendMode + 0.5));
        if (q_gb == 1) q_rampCol = q_col.rgb + q_rampCol;
        else if (q_gb == 2) q_rampCol = q_col.rgb * q_rampCol * 2.2;
        else if (q_gb == 3)
            q_rampCol = q_col.rgb + q_rampCol - q_col.rgb * q_rampCol;
        q_col.rgb = mix(q_col.rgb, q_rampCol, q_gamt);"""),
        ("* mix(vec3(1.0), q_ramp, 0.5);",
         "* mix(fx_lin(shineColor.rgb), q_ramp, 0.5);"),
        ("""    vec4 q_res = q_solid + q_dust * (1.0 - q_solid.a);
    return q_res;""",
         """    int q_dm = int(floor(drawMode + 0.5));
    if (q_dm == 1) return q_dust;
    if (q_dm == 2) return q_solid;
    return q_solid + q_dust * (1.0 - q_solid.a);"""),
    ],
    "free-gradient": [
        ("""    vec2 q_sp = fx_px(startPoint);
    vec2 q_ep = fx_px(endPoint);""",
         """    vec2 q_sp = fx_px(startPoint);
    vec2 q_ep = fx_px(endPoint);
    if (placementMode > 0.5) {
        vec2 q_ctr = fx_px(parametricCenter);
        vec2 q_dirP = vec2(cos(parametricAngle), sin(parametricAngle))
                    * parametricLength * 0.01 * aurea.layer.xy.x * 0.5;
        q_sp = q_ctr - q_dirP;
        q_ep = q_ctr + q_dirP;
    }"""),
        ("float q_band = 0.0;",
         "float q_band = 0.0;\n    float q_gapA = 1.0;"),
        ("""        q_t += ir_fbm((q_luv - 0.5) * distortionScale + seed * 0.29, 4)
             * distortionAmount * 0.004;""",
         """        q_t += ir_noise_type((q_luv - 0.5) * distortionScale
                             + seed * 0.29, distortionType,
                             distortionEvolution * 0.05)
             * distortionAmount * 0.004;"""),
        ("        q_t += (q_local - 0.5) * 0.02;  // keep a hint of within-stripe ramp",
         """        q_t += (q_local - 0.5) * 0.02;
        float q_gapW = stripesGap * 0.005;
        q_gapA = smoothstep(q_gapW, q_gapW + 0.03, q_local)
               * smoothstep(1.0 - q_gapW, 1.0 - q_gapW - 0.03, q_local);"""),
        ("    if (invert > 0.5) q_t = 1.0 - q_t;",
         """    if (gradientReflect > 0.5)
        q_t = 1.0 - abs(1.0 - fract(q_t * 0.5) * 2.0);
    if (invert > 0.5) q_t = 1.0 - q_t;"""),
        ("float grad_contour_t(vec2 q_uv) {",
         """vec3 grad_stops(float q_t) {
    float q_p2 = clamp(stop2Position * 0.01, 0.01, 0.99);
    float q_p3 = clamp(stop3Position * 0.01, q_p2 + 0.01, 0.99);
    float q_p4 = clamp(stop4Position * 0.01, q_p3 + 0.01, 1.0);
    if (q_t < q_p2) return ir_mix_col(fx_lin(color1.rgb), fx_lin(color2.rgb),
                                       q_t / q_p2, interpolation, hueDirection);
    if (q_t < q_p3) return ir_mix_col(fx_lin(color2.rgb), fx_lin(color3.rgb),
                                       (q_t - q_p2) / (q_p3 - q_p2),
                                       interpolation, hueDirection);
    if (q_t < q_p4) return ir_mix_col(fx_lin(color3.rgb), fx_lin(color4.rgb),
                                       (q_t - q_p3) / (q_p4 - q_p3),
                                       interpolation, hueDirection);
    return ir_mix_col(fx_lin(color4.rgb), fx_lin(color5.rgb),
                      (q_t - q_p4) / max(1.0 - q_p4, 0.01),
                      interpolation, hueDirection);
}
float grad_contour_t(vec2 q_uv) {"""),
        ("""    vec3 q_col = ir_grad5(q_t, fx_lin(color1.rgb), fx_lin(color2.rgb),
                          fx_lin(color3.rgb), fx_lin(color4.rgb),
                          fx_lin(color5.rgb), interpolation, hueDirection);""",
         "    vec3 q_col = grad_stops(q_t);"),
        ("    float q_alpha = q_op;",
         """    float q_alpha = q_op;
    if (opacityMode > 0.5) {
        q_col = mix(fx_straight(fx_src(uv)).rgb, q_col, q_op);
        q_alpha = 1.0;
    }"""),
        ("float q_dith = (fx_hash(floor(q_px) + seed) - 0.5) * dithering * 0.0006;",
         """float q_dith = (fx_hash(floor(q_px) + seed + ditheringSeed) - 0.5)
                     * dithering * 0.0006;
        if (ditheringFixLoopEdge > 0.5)
            q_dith *= smoothstep(0.0, 0.03, q_t)
                    * smoothstep(1.0, 0.97, q_t);"""),
        ("return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));",
         "return fx_out(vec4(max(q_col, vec3(0.0)),\n"
         "                       clamp(q_alpha * q_gapA, 0.0, 1.0)));"),
    ],
    "gaussian-splatting": [
        ("    vec2 q_px = fx_px(uv);",
         """    vec2 q_px = fx_px(uv);
    {
        vec2 q_ctr = fx_px(vec2(0.5));
        float q_za = radians(alignRotationZ);
        q_px = q_ctr + fx_rot(q_px - fx_px(modelPosition), q_za)
             / max(modelScale * 0.01, 0.05);
    }"""),
        ("vec2 q_orbit = vec2(tan(radians(cameraOrbitX)), tan(radians(cameraOrbitY)));",
         "vec2 q_orbit = vec2(tan(radians(cameraOrbitX + alignRotationY)),\n"
         "                        tan(radians(cameraOrbitY + alignRotationX)));"),
        ("        vec4 q_col = fx_straight(fx_src(q_cuv));",
         """        vec4 q_col = fx_straight(fx_src(q_cuv));
        {
            vec2 q_cl = aurea_layer_uv(q_cuv);
            int q_cs = int(floor(cropShape + 0.5));
            float q_cr = cropRadius * 0.01;
            if (q_cs == 1 && length(q_cl - cropCenter) > q_cr) q_col.a = 0.0;
            if (q_cs == 2 && (abs(q_cl.x - cropCenter.x) > q_cr
                              || abs(q_cl.y - cropCenter.y) > q_cr))
                q_col.a = 0.0;
            if (q_cl.y > cropYPlane * 0.01) q_col.a = 0.0;
        }"""),
        ("""        float q_size = q_cell * splatSize * 0.01 * q_focal
                     * (0.55 + 0.9 * q_depth) * (1.0 + q_dof * 2.2)
                     / max(cameraDistance * 0.01, 0.2);""",
         """        float q_size = q_cell * splatSize * 0.01 * q_focal
                     * (0.55 + 0.9 * q_depth) * (1.0 + q_dof * 2.2)
                     / max(cameraDistance * 0.01, 0.2)
                     * (1.0 + (fx_hash(q_cid + seed * 2.71) - 0.5)
                        * splatScaleNoise * 0.02);"""),
        ("        q_acc.rgb += q_rgb * q_alpha * q_trans;",
         """        if (rampColorAmount > 0.01)
            q_rgb = mix(q_rgb,
                        mix(fx_lin(rampColorLow.rgb), fx_lin(rampColorHigh.rgb),
                            clamp(q_depth, 0.0, 1.0))
                        * (0.3 + fx_luma(q_rgb)),
                        rampColorAmount * 0.01);
        if (hdrAmount > 0.01)
            q_rgb *= 1.0 + hdrAmount * 0.01
                   * max(fx_luma(q_rgb) - 0.5, 0.0) * 2.0;
        q_acc.rgb += q_rgb * q_alpha * q_trans;"""),
        ("""    vec4 q_res = q_acc + q_back * (1.0 - q_acc.a);
    q_res.a = clamp(q_acc.a + q_back.a * (1.0 - q_acc.a), 0.0, 1.0);
    return q_res;""",
         """    vec4 q_res = q_acc + q_back * (1.0 - q_acc.a);
    q_res.a = clamp(q_acc.a + q_back.a * (1.0 - q_acc.a), 0.0, 1.0);
    if (depthPassAmount > 0.01) {
        float q_dv = gs_depth(uv, fx_straight(fx_src(uv)));
        vec4 q_dpass = fx_out(vec4(vec3(q_dv * q_dv), 1.0));
        q_res = mix(q_res, q_dpass, depthPassAmount * 0.01);
    }
    return q_res;"""),
    ],
    "loop-flow": [
        ("    float q_off = (q_phase - 0.5) * flowSpeed;",
         "    float q_off = (q_phase - 0.5) * flowSpeed * flowStretch * 0.01;"),
        ("    vec2 q_suv = q_uv - q_dirPx * q_off * q_weight / aurea.resolution.xy;",
         """    vec2 q_suv = q_uv - q_dirPx * q_off * q_weight / aurea.resolution.xy;
    if (distortionAmount > 0.01)
        q_suv += vec2(ir_fbm(q_uv * distortionScale + seed, 3),
                      ir_fbm(q_uv * distortionScale + 7.3 - seed, 3))
               * distortionAmount * 0.0006;"""),
        ("""    float q_mask = smoothstep(-q_feather, q_feather, q_v)
                 * smoothstep(1.0 + q_feather, 1.0 - q_feather, q_v);""",
         """    float q_mask = smoothstep(-q_feather, q_feather, q_v)
                 * smoothstep(1.0 + q_feather, 1.0 - q_feather, q_v);
    if (maskInvert > 0.5) q_mask = 1.0 - q_mask;"""),
        ("""    vec2 q_dir = animationDirection < 0.5
        ? q_tangent
        : q_across / max(length(q_across), 1.0);""",
         """    vec2 q_dir = animationDirection < 0.5
        ? q_tangent
        : q_across / max(length(q_across), 1.0);
    q_dir = fx_rot(q_dir, flowAngleOffset);"""),
        ("""    float q_phase = fract(aurea.time.x / max(loopDuration, 0.05)
                          + startOffset * 0.01);
    if (direction > 0.5) q_phase = 1.0 - q_phase;""",
         """    float q_rawPhase = aurea.time.x / max(loopDuration, 0.05)
                     + startOffset * 0.01;
    float q_phase = cycleMode > 0.5 ? clamp(q_rawPhase, 0.0, 1.0)
                                    : fract(q_rawPhase);
    if (direction > 0.5) q_phase = 1.0 - q_phase;
    q_phase = clamp(q_phase + q_noise * phaseRandomize * 0.005, 0.0, 1.0);"""),
        ("    q_w = q_w * q_w * (3.0 - 2.0 * q_w);",
         """    q_w = q_w * q_w * (3.0 - 2.0 * q_w);
    q_w = clamp(0.5 + (q_w - 0.5) * (0.5 + blendSoftness * 0.01), 0.0, 1.0);
    if (blendCurve1Amount > 0.01)
        q_w = mix(q_w, clamp(blendCurve1(q_w), 0.0, 1.0),
                  blendCurve1Amount * 0.01);
    if (blendCurve2Amount > 0.01)
        q_w = mix(q_w, clamp(blendCurve2(1.0 - q_w), 0.0, 1.0),
                  blendCurve2Amount * 0.01);"""),
    ],
    "mosaic-art": [
        ("""    vec2 q_centered = (q_local - 0.5) / max(q_scale, 0.02) + 0.5;
    float q_inside = step(0.0, q_centered.x) * step(q_centered.x, 1.0)
                   * step(0.0, q_centered.y) * step(q_centered.y, 1.0);""",
         """    if (cellScaleLayer_connected) {
        float q_sl = fx_luma(fx_straight(
            textureLod(cellScaleLayer, uv, 0.0)).rgb);
        q_scale *= 1.0 + (q_sl - 0.5) * cellScaleLayerFactor * 0.02;
    }
    q_offset *= mix(1.0, clamp(cellOffsetRamp(q_ramp), 0.0, 1.5),
                    cellOffsetRampAmount * 0.01);
    q_offset += q_offDir * ((q_hash - 0.5) * cellOffsetRandomize
                + cellOffsetRowsDelay * 0.4
                  * sin(aurea.time.x * 0.7 + q_ramp * 12.566));
    vec2 q_centered = (q_local - 0.5) / max(q_scale, 0.02) + 0.5
                    - q_offset / max(q_size, 1.0);
    float q_aaW = 0.002 + antiAliasing * 0.0006;
    float q_inside = smoothstep(-q_aaW, q_aaW, q_centered.x)
                   * smoothstep(1.0 + q_aaW, 1.0 - q_aaW, q_centered.x)
                   * smoothstep(-q_aaW, q_aaW, q_centered.y)
                   * smoothstep(1.0 + q_aaW, 1.0 - q_aaW, q_centered.y);"""),
        ("    vec2 q_cellCenterWorld =",
         """    q_tileUv += vec2(tileOffsetXValue, tileOffsetYValue) * 0.01
              + (fx_hash2(q_cellId + seed * 3.3) - 0.5)
                * tileOffsetRandomize * 0.01;
    {
        float q_tr = tileRotationOffset
                   + radians((q_hash - 0.5) * tileRotationRandomize);
        q_tileUv = vec2(0.5) + fx_rot(q_tileUv - 0.5, q_tr);
    }
    vec2 q_cellCenterWorld ="""),
        ("""        if (textureLayer_connected) {
            q_tile = fx_straight(textureLod(textureLayer, q_tileUv, 0.0));
            q_tile.rgb *= 0.35 + q_mean.rgb * 1.3;
            q_tile.a = q_mean.a;
        }""",
         """        if (textureLayer_connected) {
            vec2 q_tuv2 = q_tileUv;
            if (tileTextureType > 0.5) {
                float q_idx = q_luma * tileIndexSourceFactor * 0.01
                            + tileIndexOffset * 0.01
                            + (q_hash - 0.5) * tileIndexRandomize * 0.01;
                q_tuv2 = vec2(fract(q_tileUv.x + q_idx), q_tileUv.y);
            }
            q_tile = fx_straight(textureLod(textureLayer, q_tuv2, 0.0));
            if (tileBlendMode < 0.5) q_tile.rgb *= 0.35 + q_mean.rgb * 1.3;
            q_tile.a = q_mean.a;
        }"""),
        ("""        float q_r = length(q_centered - 0.5) * 2.0;
        float q_circle = smoothstep(1.0, 0.92, q_r / max(0.25 + q_luma * 0.75, 0.05));
        q_tile.a *= q_circle;
        q_inside *= q_circle;""",
         """        float q_r = length(q_centered - 0.5) * 2.0
                  + ir_fbm(q_centered * colorCircleNoiseScale + q_hash * 9.0, 3)
                    * colorCircleNoiseAmplitude * 0.008;
        float q_circle = smoothstep(1.0, 0.92, q_r / max(0.25 + q_luma * 0.75, 0.05));
        float q_ring = floor(clamp(q_r, 0.0, 0.999) * float(colorCircleCount));
        int q_im = int(floor(colorCircleInvertMode + 0.5));
        if (q_im == 1) q_ring = float(colorCircleCount) - 1.0 - q_ring;
        if (q_im == 2 && mod(q_cellId.x + q_cellId.y, 2.0) > 0.5)
            q_ring = float(colorCircleCount) - 1.0 - q_ring;
        vec3 q_chsv = fx_rgb2hsv(max(q_mean.rgb, vec3(0.0)));
        q_chsv.x = fract(q_chsv.x + colorCircleMaxOffset / 360.0
                         * (q_ring / max(float(colorCircleCount) - 1.0, 1.0)
                            - 0.5));
        q_tile.rgb = fx_hsv2rgb(q_chsv);
        q_tile.a *= q_circle;
        q_inside *= q_circle;"""),
        ("    q_tile.rgb = mix(vec3(fx_luma(q_tile.rgb)), q_tile.rgb,",
         """    if (tileShutterAmount > 0.01) {
        float q_sang = atan(q_centered.y - 0.5, q_centered.x - 0.5)
                     / 6.2831853 + 0.5;
        q_inside *= smoothstep(tileShutterAmount * 0.01 + 0.02,
                               tileShutterAmount * 0.01 - 0.02, q_sang);
    }
    q_tile.rgb = mix(vec3(fx_luma(q_tile.rgb)), q_tile.rgb,"""),
        ("""    vec4 q_res = mix(q_back, q_tile, clamp(q_inside, 0.0, 1.0));
    return fx_out(vec4(max(q_res.rgb, vec3(0.0)), clamp(q_res.a, 0.0, 1.0)));""",
         """    vec4 q_res = mix(q_back, q_tile, clamp(q_inside, 0.0, 1.0));
    if (renderBlendMode > 0.5)
        q_res.rgb += fx_straight(fx_src(uv)).rgb * clamp(q_inside, 0.0, 1.0);
    return fx_out(vec4(max(q_res.rgb, vec3(0.0)), clamp(q_res.a, 0.0, 1.0)));"""),
    ],
    "nebulosity": [
        ("    vec3 q_q = q_p / vec3(1.0, max(formScaleY, 5.0) * 0.01, 1.0);",
         "    vec3 q_q = q_p / vec3(max(formWidth, 5.0) * 0.01,\n"
         "                          max(formScaleY, 5.0) * 0.01\n"
         "                          * max(formHeight, 5.0) * 0.01,\n"
         "                          max(formDepth, 5.0) * 0.01);"),
        ("    float q_n = neb_noise3(q_np, noise1Type, q_evo) * noise1Amount * 0.01;",
         "    float q_n = neb_noise3(q_np, noise1Type, q_evo) * noise1Amount * 0.01\n"
         "              * noise1Enabled;"),
        ("""        q_n += neb_noise3(q_np * 2.13 + 7.7, noise2Type, q_evo * 1.3)
             * noise2Amount * 0.01;""",
         """        q_n += neb_noise3(q_np * 2.13 + 7.7, noise2Type, q_evo * 1.3)
             * noise2Amount * 0.01 * noise2Enabled;"""),
        ("""        q_n += neb_noise3(q_np * 4.31 + 19.1, noise3Type, q_evo * 0.7)
             * noise3Amount * 0.01;""",
         """        q_n += neb_noise3(q_np * 4.31 + 19.1, noise3Type, q_evo * 0.7)
             * noise3Amount * 0.01 * noise3Enabled;"""),
        ("    vec2 q_luv = aurea_layer_uv(q_uv);",
         """    vec2 q_luv = aurea_layer_uv(q_uv);
    q_luv = vec2(0.5) + fx_rot(q_luv - transformPosition,
                               transformRotation)
          / max(transformScale * 0.01, 0.05);"""),
        ("""        float q_ma = textureLod(maskLayer, q_uv, 0.0).a;
        q_mask = layerMaskMode < 1.5 ? 1.0 - q_ma : q_ma;""",
         """        float q_ma = textureLod(maskLayer, q_uv, 0.0).a;
        float q_mb = layerMaskMode < 1.5 ? 1.0 - q_ma : q_ma;
        q_mask = maskingMode < 0.5 ? clamp(q_mb * 1.25 - 0.12, 0.0, 1.0)
                                   : q_mb;"""),
        ("    float q_jitter = fx_hash(floor(fx_px(q_uv)) + seed);",
         "    float q_jitter = 0.5 + (fx_hash(floor(fx_px(q_uv)) + seed) - 0.5)\n"
         "                   * jitterAmount * 0.02;"),
        ("        vec3 q_em = mix(q_em1, q_em2, clamp(q_dens * 1.15, 0.0, 1.0));",
         """        float q_emT = clamp(q_dens * 1.15, 0.0, 1.0);
        int q_eb = int(floor(emissionGradientBase + 0.5));
        if (q_eb == 1) q_emT = clamp(1.0 - length(q_p) * 0.55, 0.0, 1.0);
        else if (q_eb == 2)
            q_emT = neb_noise3(q_p * 1.7 + seed, 0.0, q_evo);
        vec3 q_em = mix(q_em1, q_em2, q_emT) * emissionAmount * 0.01;"""),
        ("* exp(-length(q_p - q_l1) * 1.15)",
         "* exp(-length(q_p - q_l1) * 1.15 * lightFalloff * 0.01)"),
        ("* exp(-length(q_p - q_l2) * 1.15);",
         "* exp(-length(q_p - q_l2) * 1.15 * lightFalloff * 0.01);"),
        ("                * smoothstep(0.28, 0.0, q_dist) * starsAmount * 0.035;",
         """                * smoothstep(0.28, 0.0, q_dist) * starsAmount * 0.035
                * starsCount * 0.01;
        if (fastStarsAmount > 0.01) {
            vec2 q_fp = q_luv * vec2(q_aspect, 1.0) * 260.0;
            float q_fh = fx_hash(floor(q_fp) + seed * 4.7);
            q_stars += vec3(0.9) * step(0.997, q_fh)
                     * fastStarsAmount * 0.012;
        }"""),
        ("""    vec3 q_rgb = q_col + q_stars * q_trans;
    return fx_out(vec4(max(q_rgb, vec3(0.0)), 1.0));""",
         """    vec3 q_rgb = q_col + q_stars * q_trans;
    if (zDepthNear > 0.01 || zDepthFar < 99.9) {
        float q_zf = clamp(((1.0 - q_trans) * 100.0 - zDepthNear)
                           / max(zDepthFar - zDepthNear, 1.0), 0.0, 1.0);
        q_rgb *= q_zf;
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), 1.0));"""),
    ],
    "potok": [
        ("""    float q_evo = evolution * 0.02 * (loopEvolution > 0.5
                  ? sin(q_time * 0.45) * 2.2 : q_time * 0.35);""",
         """    float q_evo = evolution * 0.02 * noiseSpeed * 0.01
                  * (loopEvolution > 0.5
                     ? sin(q_time * 0.45) * 2.2 : q_time * 0.35);"""),
        ("""    vec2 q_p = (q_luv - noiseOffset) * vec2(q_aspect, 1.0) * noiseScale
             + seed * 0.43;""",
         """    vec2 q_p = (q_luv - noiseOffset)
             * vec2(q_aspect, noiseScaleY * 0.01) * noiseScale
             + seed * 0.43;"""),
        ("    float q_t = q_h * gradientScale * 0.01 + gradientOffset * 0.01;",
         """    float q_gbase = gradientScaleBase * 0.01;
    float q_t = q_gbase + (q_h - q_gbase) * gradientScale * 0.01
              + gradientOffset * 0.01;"""),
        ("        float q_band = floor(q_t * 9.0);",
         "        float q_band = floor(q_t * gradientRandomizeFrequency);"),
        ("                         fx_lin(color5.rgb), 1.0, 0.0);",
         "                         fx_lin(color5.rgb), gradientInterpolation, 0.0);"),
        ("        vec2 q_refl = clamp(q_luv + q_grad * 0.055, 0.0, 1.0);",
         "        vec2 q_refl = clamp(q_luv + q_grad * 0.055\n"
         "                            * reflectionScale * 0.01, 0.0, 1.0);"),
        ("        vec2 q_refr = clamp(q_luv - q_grad * 0.035, 0.0, 1.0);",
         "        vec2 q_refr = clamp(q_luv - q_grad * 0.035\n"
         "                            * reflectionScale * 0.01, 0.0, 1.0);"),
        ("""        vec4 q_m = fx_straight(textureLod(multiplyLayer, uv, 0.0));
        q_col = mix(q_col, q_col * q_m.rgb * 2.2, multiplyAmount * 0.01);""",
         """        vec4 q_m = fx_straight(textureLod(multiplyLayer, uv, 0.0));
        vec3 q_mrgb = layerLightnessInvert > 0.5
            ? vec3(1.0 - fx_luma(q_m.rgb)) : q_m.rgb;
        q_col = mix(q_col, q_col * q_mrgb * 2.2 * layerMultiplierValue * 0.01,
                    multiplyAmount * 0.01);"""),
        ("    // isolines over the height field, width corrected by gradient magnitude",
         """    if (drawNoise < 0.5) { q_col = vec3(0.0); q_alpha *= 0.2; }
    // isolines over the height field, width corrected by gradient magnitude"""),
        ("    if (linesAmount > 0.01) {\n        float q_lines = q_h * float(linesCount);",
         """    if (linesAmount > 0.01 && drawLines > 0.5) {
        float q_loff = linesOffset * 0.01 * float(linesCount);
        float q_lines = q_h * float(linesCount)
                      + (linesOffsetLoop > 0.5 ? fract(q_loff) : q_loff);"""),
        ("        float q_widthH = linesWidth * 0.5 / max(aurea.layer.xy.y, 1.0)",
         """        float q_wRand = 1.0 + (fx_hash(vec2(floor(q_lines), seed)) - 0.5)
                        * linesWidthRandomize * 0.02;
        float q_widthH = linesWidth * q_wRand * 0.5
                       / max(aurea.layer.xy.y, 1.0)"""),
        ("""        float q_noiseA = 1.0 - linesAlphaNoise * 0.01
                       * (0.5 + 0.5 * ir_fbm(q_p * 5.0 - q_evo, 3));""",
         """        float q_an = 0.5 + 0.5 * ir_noise_type(
            q_p * alphaNoiseScale * (0.5 + float(alphaNoiseComplexity) * 0.125),
            alphaNoiseType,
            alphaNoiseEvolution * 0.05
            + (fx_hash(vec2(floor(q_lines), seed + 2.0)) - 0.5)
              * alphaNoiseRandomize * 0.05);
        float q_noiseA = mix(1.0,
            smoothstep(alphaNoiseThreshold * 0.01 - 0.18,
                       alphaNoiseThreshold * 0.01 + 0.18, q_an),
            linesAlphaNoise * 0.01);"""),
        ("        float q_la = q_line * linesAmount * 0.01 * clamp(q_noiseA, 0.0, 1.0);",
         "        float q_la = q_line * linesAmount * 0.01 * linesAlpha * 0.01\n"
         "                   * clamp(q_noiseA, 0.0, 1.0);"),
        ("        vec3 q_lc = fx_lin(linesColor.rgb);",
         """        vec3 q_lhsv = fx_rgb2hsv(fx_lin(linesColor.rgb));
        q_lhsv.x = fract(q_lhsv.x + (linesGradientOffset
            + (fx_hash(vec2(floor(q_lines), seed + 5.0)) - 0.5)
              * linesGradientRandomize * 1.8)
            * linesGradientScale * 0.01 / 360.0);
        vec3 q_lc = fx_hsv2rgb(q_lhsv);"""),
    ],
    "reka-grid": [
        ("        vec2 q_noiseP = q_instUv * noiseScale + seed * 0.31;",
         "        vec2 q_noiseP = q_instUv * noiseScale + seed * 0.31\n"
         "                      + (noiseOffset - 0.5) * 4.0;"),
        ("        float q_hash = fx_hash(q_cid + seed * 1.53);",
         """        if (noiseMultLayer_connected && noiseLayerAmount > 0.01) {
            float q_ml = fx_luma(fx_straight(textureLod(
                noiseMultLayer, aurea_uv_from_layer(q_instUv), 0.0)).rgb);
            float q_mf = mix(1.0, q_ml * 2.0, noiseLayerAmount * 0.01);
            q_n1 *= q_mf; q_n2 *= q_mf; q_n3 *= q_mf;
        }
        float q_hash = fx_hash(q_cid + seed * 1.53);"""),
        ("        if (q_hash < visibilityNoise * 0.01 * (0.5 + 0.5 * q_n3)) continue;",
         """        float q_visL = fx_luma(fx_straight(
            fx_src(aurea_uv_from_layer(q_instUv))).rgb);
        if (q_hash < visibilityNoise * 0.01 * (0.5 + 0.5 * q_n3)
                     + (q_visL - 0.5) * visibilityLayerFactor * 0.01)
            continue;"""),
        ("""        q_instPx += vec2(offsetXValue + q_n2 * offsetXNoise,
                         offsetYValue + q_n3 * offsetYNoise);""",
         """        q_instPx += vec2(offsetXValue + q_n2 * offsetXNoise
                             + (q_layerLuma - 0.5) * offsetXLayerFactor,
                         offsetYValue + q_n3 * offsetYNoise
                             + (q_layerLuma - 0.5) * offsetYLayerFactor);"""),
        ("""        float q_radius = max(radiusValue + q_n1 * radiusNoise
                             + (q_layerLuma - 0.5) * radiusLayerFactor * 0.55, 0.5);""",
         """        float q_radius = max(radiusValue
                             + (q_n1 + radiusNoiseOffset * 0.01) * radiusNoise
                             + (q_layerLuma - 0.5) * radiusLayerFactor * 0.55,
                             0.5)
                       * (1.0 + q_n2 * zOffsetNoise * 0.005);"""),
        ("        float q_rot = rotationValue + radians(q_n2 * rotationNoise);",
         "        float q_rot = rotationValue + radians(q_n2 * rotationNoise\n"
         "                      + (q_layerLuma - 0.5) * rotationLayerFactor);"),
        ("        vec2 q_local = mat2(q_ca, q_sa, -q_sa, q_ca) * q_d;",
         "        vec2 q_local = mat2(q_ca, q_sa, -q_sa, q_ca) * q_d\n"
         "                     / vec2(max(shapeScaleX, 5.0),\n"
         "                            max(shapeScaleY, 5.0)) * 100.0;"),
        ("                       + (q_layerLuma - 0.5) * 0.6, 0.0, 1.0);",
         "                       + (q_layerLuma - 0.5) * colorLayerFactor * 0.01,\n"
         "                       0.0, 1.0);"),
        ("""        vec3 q_col = ir_mix_col(fx_lin(color1.rgb), fx_lin(color2.rgb),
                                q_colorT, 1.0, 0.0);""",
         """        vec3 q_col = ir_mix_col(fx_lin(color1.rgb), fx_lin(color2.rgb),
                                q_colorT, 1.0, 0.0);
        q_col = mix(q_col, fx_lin(color3.rgb),
                    gradientAmount * 0.01 * q_instUv.y);"""),
        ("            vec2 q_tuv = q_local / max(q_radius * 2.0, 1.0) + 0.5;",
         "            vec2 q_tuv = q_local / max(q_radius * 2.0, 1.0) + 0.5;\n"
         "            q_tuv.x = fract(q_tuv.x + spriteTimelineOffset * 0.01);"),
        ("""        float q_alpha = clamp(alphaValue * 0.01 + q_n3 * alphaNoise * 0.01,
                              0.0, 1.0) * q_cover;""",
         """        float q_alpha = clamp(alphaValue * 0.01 + q_n3 * alphaNoise * 0.01
                              + (q_layerLuma - 0.5) * alphaLayerFactor * 0.01,
                              0.0, 1.0) * q_cover;"""),
    ],
    "stretch": [
        ("    float q_v = dot(q_px - q_pA, q_across) / max(dot(q_across, q_across), 1.0);",
         "    float q_v = dot(q_px - q_pA, q_across)\n"
         "              / max(dot(q_across, q_across), 1.0) + bandOffset * 0.01;"),
        ("""    if (stretchMode < 0.5) {
        // along: centre line of the band is stretched across the band
        q_sv = 0.5 + (q_v - 0.5) * (1.0 - q_amt);
    } else {
        q_su = 0.5 + (q_u - 0.5) * (1.0 - q_amt);
    }""",
         """    float q_ctr = stretchCenter * 0.01;
    if (stretchMode < 0.5) {
        q_sv = q_ctr + (q_v - q_ctr) * (1.0 - q_amt);
    } else {
        q_su = q_ctr + (q_u - q_ctr) * (1.0 - q_amt);
    }
    q_sv += sourceOffset * 0.01;"""),
        ("    float q_strip = floor(q_u * float(baseMeshPoints) * 2.0);",
         "    float q_strip = floor(q_u * float(baseMeshPoints) * 2.0\n"
         "                          * stripsCount * 0.01);"),
        ("""    q_su += ir_fbm(q_np + q_t, 4) * noiseAmount * 0.0011;
    q_sv += ir_fbm(q_np + vec2(6.3, 2.1) - q_t, 4) * noiseAmount * 0.0016;""",
         """    float q_noiseAmt = noiseAmount * mix(1.0,
        clamp(distortionRamp(q_u), 0.0, 1.5), distortionRampAmount * 0.01);
    q_su += ir_noise_type(q_np, noiseType, q_t) * q_noiseAmt * 0.0011;
    q_sv += ir_noise_type(q_np + vec2(6.3, 2.1), noiseType, -q_t)
          * q_noiseAmt * 0.0016;"""),
        ("        float q_phase = fract(aurea.time.x / max(loopDuration, 0.05));",
         "        float q_phase = fract(aurea.time.x * loopSpeed * 0.01\n"
         "                              / max(loopDuration, 0.05));"),
        ("""    float q_op = mix(1.0, mix(opacityStart, opacityEnd, q_u) * 0.01,
                     opacityRampAmount * 0.01);""",
         """    float q_op = mix(1.0, mix(opacityStart, opacityEnd, q_u) * 0.01,
                     opacityRampAmount * 0.01)
               * mix(1.0, mix(opacityAcrossStart, opacityAcrossEnd,
                              clamp(q_v, 0.0, 1.0)) * 0.01,
                     opacityAcrossAmount * 0.01);"""),
        ("        q_res = mix(q_res, vec4(0.0, 0.9, 1.0, 1.0), q_wire * q_band * 0.85);",
         "        q_res = mix(q_res, vec4(fx_lin(meshPreviewColor.rgb), 1.0),\n"
         "                    q_wire * q_band * 0.85);"),
    ],
    "volna": [
        (", interpolation, 0.0)", ", interpolation, hueDirection)"),
        ("vec4 aurea_main(vec2 uv) {",
         """float volna_ramp_u(float q_u, float q_off, float q_sc, float q_lp) {
    float q_t = q_u * q_sc * 0.01 + q_off * 0.01;
    return q_lp > 0.5 ? fract(q_t) : clamp(q_t, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {"""),
        ("""    float q_u = q_cp.x;
    float q_d = q_cp.y;""",
         """    float q_u = q_cp.x;
    float q_d = q_cp.y;
    if (invertPathDirection > 0.5) q_u = 1.0 - q_u;
    {
        float q_cells = 4.0 + basePointsDensity * 0.3;
        float q_snap = (floor(q_u * q_cells)
                        + smoothstep(0.15, 0.85, fract(q_u * q_cells)))
                     / q_cells;
        q_u = mix(q_u, q_snap, 0.25);
    }"""),
        ("    float q_count = float(strokeCount);",
         """    if (sine1Amount > 0.01 || sine2Amount > 0.01) {
        float q_s1 = sin(q_u * sine1Frequency - aurea.time.x * 2.4)
                   * sine1Amount;
        float q_s2 = sin(q_u * sine2Frequency + aurea.time.x * 1.7)
                   * sine2Amount;
        int q_so = int(floor(sinsOperation + 0.5));
        q_d += q_so == 1 ? q_s1 * q_s2 * 0.02
             : q_so == 2 ? (abs(q_s1) > abs(q_s2) ? q_s1 : q_s2)
             : q_s1 + q_s2;
    }
    float q_count = float(strokeCount);"""),
        ("        0.25 + clamp(thicknessRamp(q_u), 0.0, 1.5) * 1.1,",
         "        0.25 + clamp(thicknessRamp(volna_ramp_u(\n"
         "            q_u, thicknessRampOffset, thicknessRampScale,\n"
         "            thicknessRampLoop)), 0.0, 1.5) * 1.1,"),
        ("""        float q_head = max(smoothstep(q_arrowZone, 0.0, q_u),
                           smoothstep(1.0 - q_arrowZone, 1.0, q_u));""",
         """        float q_head = max(arrowHeadStart > 0.5
                               ? smoothstep(q_arrowZone, 0.0, q_u) : 0.0,
                           arrowHeadEnd > 0.5
                               ? smoothstep(1.0 - q_arrowZone, 1.0, q_u)
                               : 0.0);"""),
        ("    q_cover *= smoothstep(trimEnd * 0.01 + 0.004, trimEnd * 0.01 - 0.004, q_trimU);",
         """    q_cover *= smoothstep(trimEnd * 0.01 + 0.004,
                          trimEnd * 0.01 - 0.004, q_trimU)
             * smoothstep(trimStart * 0.01 - 0.004,
                          trimStart * 0.01 + 0.004, q_trimU);"""),
        ("        0.2 + clamp(opacityRamp(q_u), 0.0, 1.5) * 0.9,",
         "        0.2 + clamp(opacityRamp(volna_ramp_u(\n"
         "            q_u, opacityRampOffset, opacityRampScale,\n"
         "            opacityRampLoop)), 0.0, 1.5) * 0.9,"),
        ("               + (fx_hash(vec2(q_k, seed)) - 0.5) * 0.08;",
         "               + (fx_hash(vec2(q_k, seed)) - 0.5)\n"
         "                 * gradientRandom * 0.01;"),
        ("    vec3 q_col = volna_grad(q_gt);",
         """    vec3 q_col = volna_grad(q_gt);
    if (spriteAmount > 0.01 && spriteLayer_connected) {
        vec4 q_spr = fx_straight(textureLod(
            spriteLayer, vec2(fract(q_u * 6.0), q_kNorm), 0.0));
        q_col = mix(q_col, q_spr.rgb, spriteAmount * 0.01 * q_spr.a);
    }"""),
    ],
}
# volna hueDirection patch replaces all three gradient mixes.
CORE_PATCH_COUNTS = {("volna", 0): 3}

# Pass-1 wrapper: optional transform/warp of the sample position.
TRANSFORM_WRAPPER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    if (v3ShowTransform > 0.5) {
        vec2 q_l = aurea_layer_uv(uv) - 0.5;
        float q_aspect = aurea.layer.xy.x / max(aurea.layer.xy.y, 1.0);
        q_l.x *= q_aspect;
        if (v3KaleidoAmt > 0.01) {
            float q_r = length(q_l);
            float q_a = atan(q_l.y, q_l.x);
            float q_sector = 6.2831853 / max(float(v3KaleidoSegments), 1.0);
            float q_ka = abs(mod(q_a, q_sector) - q_sector * 0.5);
            vec2 q_kp = vec2(cos(q_ka), sin(q_ka)) * q_r;
            q_l = mix(q_l, q_kp, v3KaleidoAmt * 0.01);
        }
        if (abs(v3SwirlAmt) > 0.01) {
            float q_r = length(q_l);
            float q_fall = exp(-q_r * q_r
                               / max(v3SwirlRadius * 0.01, 0.02));
            q_l = fx_rot(q_l, radians(v3SwirlAmt) * q_fall);
        }
        q_l = fx_rot(q_l, -v3Rotation) / max(v3Scale * 0.01, 0.05);
        q_l.x /= q_aspect;
        if (v3FlipH > 0.5) q_l.x = -q_l.x;
        if (v3FlipV > 0.5) q_l.y = -q_l.y;
        q_l += vec2(v3OffsetX, v3OffsetY) * 0.01;
        q_tuv = aurea_uv_from_layer(q_l + 0.5);
    }
    return ir_core_main(q_tuv);
}
"""

# Pass-3 extension functions (grade / HSL / detail / mask), neutral defaults.
V3_GLSL = r"""
vec3 v3_hsl_band(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
vec3 v3_grade_ext(vec3 q_rgb) {
    q_rgb = q_rgb * vec3(v3GainR, v3GainG, v3GainB)
          + vec3(v3LiftR, v3LiftG, v3LiftB)
            * (1.0 - clamp(q_rgb, 0.0, 1.0));
    float q_l = clamp(fx_luma(q_rgb), 0.0, 1.0);
    q_rgb += v3Whites * 0.002 * q_l * q_l * q_l;
    q_rgb += v3Blacks * 0.002 * (1.0 - q_l) * (1.0 - q_l) * (1.0 - q_l);
    if (abs(v3Dehaze) > 0.01) {
        float q_min = min(q_rgb.r, min(q_rgb.g, q_rgb.b));
        q_rgb = (q_rgb - q_min * v3Dehaze * 0.004)
              / max(1.0 - v3Dehaze * 0.002, 0.4);
    }
    float q_bal = clamp(q_l + v3SplitBalance * 0.005, 0.0, 1.0);
    q_rgb = mix(q_rgb, q_rgb * fx_lin(v3SplitShadowColor.rgb) * 2.4,
                v3SplitShadowAmt * 0.01 * (1.0 - q_bal) * (1.0 - q_bal));
    q_rgb = mix(q_rgb, q_rgb * fx_lin(v3SplitHighColor.rgb) * 2.4,
                v3SplitHighAmt * 0.01 * q_bal * q_bal);
    if (v3MonoAmt > 0.01) {
        vec3 q_mono = vec3(fx_luma(q_rgb)) * fx_lin(v3MonoColor.rgb) * 1.6;
        q_rgb = mix(q_rgb, q_mono, v3MonoAmt * 0.01);
    }
    return max(q_rgb, vec3(0.0));
}
vec3 v3_hsl_ext(vec3 q_rgb) {
    q_rgb = v3_hsl_band(q_rgb, 0.0, v3HslRedHue, v3HslRedSat);
    q_rgb = v3_hsl_band(q_rgb, 0.1667, v3HslYellowHue, v3HslYellowSat);
    q_rgb = v3_hsl_band(q_rgb, 0.3333, v3HslGreenHue, v3HslGreenSat);
    q_rgb = v3_hsl_band(q_rgb, 0.5, v3HslCyanHue, v3HslCyanSat);
    q_rgb = v3_hsl_band(q_rgb, 0.6667, v3HslBlueHue, v3HslBlueSat);
    q_rgb = v3_hsl_band(q_rgb, 0.8333, v3HslMagentaHue, v3HslMagentaSat);
    return q_rgb;
}
"""


# ================================================================ DustTransition
# Original: GPU dissolve into pixel particles. Transition Completion drives a
# threshold field (Linear / Noise / Image brightness); dissolved pixels become
# dust displaced by distortion noise + gravity/wind, with gradient colorize,
# edge roughness, particle layers and shine sparkles.
add("dust-transition", "DustTransition", "Transitions",
    "Dissolves the layer into millions of pixel-sized dust particles with "
    "linear, noise or image-driven transition, fluid distortion, gravity and "
    "wind forces, gradient colorize and shine.",
    [
        F("transitionCompletion", "Transition Completion (%)", 45, 0, 100),
        E("transitionType", "Transition Type", ["Linear", "Noise", "Image"], 1),
        E("noiseAlgorithm", "Noise Algorithm",
          ["Fractal", "Fluid", "Cubic", "Spiral", "Gabor"], 1),
        F("distortionAmplitude", "Distortion Amplitude (px)", 90, 0, 400),
        F("wind", "Wind (px)", 160, -450, 450),
        F("gravity", "Gravity (px)", 140, -450, 450),
        A("linearAngle", "Linear Angle", -35),
        F("linearFeather", "Linear Feather (%)", 25, 0, 100),
        F("noiseScale", "Noise Scale", 3.2, 0.2, 20),
        F("noiseContrast", "Noise Contrast (%)", 65, 0, 200),
        L("imageLayer", "Image Layer"),
        B("imageInvert", "Invert Image", False),
        E("distortionNoiseType", "Distortion Noise Type",
          ["Fractal", "Fluid", "Cubic", "Spiral", "Gabor"], 1),
        F("distortionScale", "Distortion Scale", 2.6, 0.2, 20),
        F("distortionSpeed", "Distortion Speed", 35, -200, 200),
        F("windZ", "Wind Z - To Camera (%)", 0, -100, 100),
        F("gradientRampAmount", "Gradient Ramp Amount (%)", 35, 0, 100),
        C("dustColorStart", "Dust Color Start", "#FFB35C"),
        C("dustColorMid", "Dust Color Middle", "#FF5C7A"),
        C("dustColorEnd", "Dust Color End", "#7A4DFF"),
        F("roughness", "Edge Roughness (%)", 45, 0, 100),
        I("particleLayers", "Particle Layers", 2, 1, 10),
        F("particleOpacity", "Particle Opacity (%)", 90, 0, 100),
        F("shineDensity", "Shine Density (%)", 10, 0, 100),
        F("shineAmount", "Shine Amount (%)", 120, 0, 250),
        F("dustSize", "Dust Size (px)", 2.0, 0.5, 8),
        F("visibilityProbability", "Visibility Probability (%)", 82, 0, 100),
        F("seed", "Seed", 7, 0, 999),
    ],
    [
        preset("Gentle Breeze",
               transitionCompletion=32, wind=240, gravity=35, distortionAmplitude=55, particleOpacity=72,
               gradientRampAmount=18, roughness=30, shineDensity=4, glowAmount=45, glowRadius=18,
               gradeSaturation=118, grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Sandstorm",
               transitionCompletion=62, wind=430, gravity=15, distortionAmplitude=190, noiseScale=5.2,
               shineDensity=16, dustSize=1.3, visibilityProbability=95, noiseContrast=95, glowAmount=0,
               glowRadius=42, gradeSaturation=82, grainAmount=0, vignetteAmount=13, gradeContrast=92,
               seed=138),
        preset("Falling Ash",
               transitionCompletion=52, wind=25, gravity=390, distortionAmplitude=40,
               dustColorStart="#CFCFCF", dustColorMid="#8A8A8A", dustColorEnd="#3A3A3A",
               gradientRampAmount=60, particleOpacity=76, shineDensity=2, glowAmount=65, glowRadius=25,
               gradeSaturation=138, grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Golden Hour Dust",
               transitionCompletion=48, gradientRampAmount=85, shineDensity=20, shineAmount=230, wind=190,
               gravity=70, dustColorStart="#FFE3A0", dustColorEnd="#FF5C3C", particleLayers=3, glowAmount=31,
               glowRadius=60, gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84,
               seed=212),
        preset("Linear Wipe",
               transitionType=0, transitionCompletion=50, linearAngle=-18, linearFeather=10, wind=280,
               gravity=20, distortionAmplitude=45, roughness=18, glowAmount=80, glowRadius=14,
               gradeSaturation=150, grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Spiral Vortex",
               noiseAlgorithm=3, distortionNoiseType=3, transitionCompletion=58, distortionAmplitude=230,
               wind=60, gravity=-40, noiseScale=2.2, gradientRampAmount=55, glowAmount=28, glowRadius=36,
               gradeSaturation=96, grainAmount=9, vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Cubic Shatter",
               noiseAlgorithm=2, distortionNoiseType=2, noiseScale=8.5, dustSize=3.4, roughness=85,
               transitionCompletion=55, distortionAmplitude=70, visibilityProbability=60, glowAmount=55,
               glowRadius=52, gradeSaturation=162, grainAmount=4, vignetteAmount=6, gradeContrast=118,
               seed=323),
        preset("Almost Gone",
               transitionCompletion=86, particleOpacity=52, visibilityProbability=42, wind=320, gravity=210,
               distortionAmplitude=150, gradientRampAmount=70, shineDensity=14, glowAmount=8, glowRadius=22,
               gradeSaturation=74, grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("First Cracks",
               transitionCompletion=16, roughness=75, distortionAmplitude=30, shineDensity=12, wind=70,
               gravity=45, noiseContrast=110, gradientRampAmount=12, glowAmount=72, glowRadius=68,
               gradeSaturation=128, grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Toward Camera",
               transitionCompletion=54, windZ=70, wind=55, gravity=25, dustSize=2.8, distortionAmplitude=65,
               particleOpacity=98, shineAmount=190, glowAmount=38, glowRadius=43, gradeSaturation=145,
               grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Dense Cloud",
               particleLayers=6, particleOpacity=36, visibilityProbability=97, distortionAmplitude=150,
               transitionCompletion=58, wind=210, gravity=90, dustSize=2.6, glowAmount=60, glowRadius=46,
               gradeSaturation=88, grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Neon Particles",
               gradientRampAmount=100, dustColorStart="#00F5FF", dustColorMid="#FF00E5",
               dustColorEnd="#7A00FF", shineAmount=240, shineDensity=18, transitionCompletion=52, wind=230,
               glowAmount=22, glowRadius=16, gradeSaturation=155, grainAmount=15, vignetteAmount=42,
               gradeContrast=136, seed=508),
        preset("Slow Erosion",
               transitionCompletion=38, noiseContrast=32, noiseScale=1.5, distortionSpeed=7, gravity=55,
               wind=45, distortionAmplitude=42, roughness=22, glowAmount=50, glowRadius=58,
               gradeSaturation=108, grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float dust_field(vec2 q_uv) {
    int q_t = int(floor(transitionType + 0.5));
    vec2 q_luv = aurea_layer_uv(q_uv);
    float q_f;
    if (q_t == 0) {
        vec2 q_dir = vec2(cos(linearAngle), sin(linearAngle));
        float q_proj = dot(q_luv - 0.5, q_dir) + 0.5;
        float q_feather = max(linearFeather * 0.01, 0.001);
        q_f = clamp(0.5 + (q_proj - 0.5) / (0.35 + q_feather), 0.0, 1.0);
    } else if (q_t == 2 && imageLayer_connected) {
        vec4 q_img = fx_straight(textureLod(imageLayer, q_uv, 0.0));
        float q_l = clamp(fx_luma(q_img.rgb) * q_img.a, 0.0, 1.0);
        q_f = imageInvert > 0.5 ? q_l : 1.0 - q_l;  // brighter dissolves first
    } else {
        vec2 q_p = (q_luv - 0.5) * noiseScale + seed * 0.37;
        float q_n = ir_noise_type(q_p, noiseAlgorithm, 0.0);
        q_f = clamp(0.5 + q_n * 0.5 * (0.35 + noiseContrast * 0.01), 0.0, 1.0);
    }
    // edge roughness: per-particle jitter of the threshold
    vec2 q_cell = floor(fx_px(q_uv) / max(dustSize, 0.5));
    q_f += (fx_hash(q_cell + seed * 3.1) - 0.5) * roughness * 0.0016;
    return q_f;
}
vec2 dust_disp(vec2 q_uv, float q_age, float q_layerSeed) {
    float q_t = aurea.time.x * distortionSpeed * 0.02;
    vec2 q_luv = aurea_layer_uv(q_uv);
    vec2 q_p = (q_luv - 0.5) * distortionScale + q_layerSeed;
    vec2 q_curl = ir_curl(q_p, q_t);
    vec2 q_noise = ir_noise_type(q_p, distortionNoiseType, q_t) * vec2(0.7, 1.0)
                 + q_curl * 0.55;
    vec2 q_px = q_noise * distortionAmplitude * q_age
              + vec2(wind, gravity * q_age) * q_age;
    return q_px / aurea.resolution.xy;
}
vec4 aurea_main(vec2 uv) {
    float q_comp = transitionCompletion * 0.01;
    float q_field = dust_field(uv);
    float q_age = q_comp - q_field;
    vec4 q_src = fx_src(uv);
    vec4 q_solid = q_age <= 0.0 ? q_src : vec4(0.0);
    // soft erosion right at the front
    float q_edge = smoothstep(0.012, -0.012, q_age);
    q_solid = q_src * q_edge;
    vec4 q_dust = vec4(0.0);
    int q_layers = int(particleLayers + 0.5);
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_layers) break;
        float q_lseed = seed + float(q_k) * 13.7;
        float q_speed = 0.75 + 0.35 * float(q_k);
        // inverse-warp: find where this dust pixel came from (2 fixed-point steps)
        vec2 q_guess = uv;
        float q_a = clamp(q_age, 0.0, 1.0);
        for (int q_it = 0; q_it < 2; ++q_it) {
            q_guess = uv - dust_disp(q_guess, q_a * q_speed, q_lseed);
            q_a = clamp(q_comp - dust_field(q_guess), 0.0, 1.0);
        }
        if (q_a <= 0.001) continue;
        vec2 q_cell = floor(fx_px(q_guess) / max(dustSize, 0.5));
        float q_vis = fx_hash(q_cell + q_lseed * 1.7);
        float q_life = 0.62;
        float q_fade = (1.0 - smoothstep(q_life * 0.45, q_life, q_a))
                     * smoothstep(0.0, 0.02, q_a);
        float q_prob = visibilityProbability * 0.01 * (1.0 - q_a / q_life * 0.75);
        if (q_vis > q_prob) continue;
        vec2 q_cellUv = aurea_px_to_uv((q_cell + 0.5) * max(dustSize, 0.5));
        vec4 q_col = fx_straight(fx_src(q_cellUv));
        if (q_col.a < 0.01) continue;
        float q_ageT = clamp(q_a / q_life, 0.0, 1.0);
        vec3 q_ramp = q_ageT < 0.5
            ? mix(fx_lin(dustColorStart.rgb), fx_lin(dustColorMid.rgb), q_ageT * 2.0)
            : mix(fx_lin(dustColorMid.rgb), fx_lin(dustColorEnd.rgb), q_ageT * 2.0 - 1.0);
        q_col.rgb = mix(q_col.rgb, q_ramp * (0.35 + fx_luma(q_col.rgb)),
                        gradientRampAmount * 0.01);
        float q_shine = step(1.0 - shineDensity * 0.01,
                             fx_hash(q_cell + q_lseed * 5.3 + 91.0));
        q_col.rgb += q_shine * shineAmount * 0.01 * q_fade
                   * mix(vec3(1.0), q_ramp, 0.5);
        float q_z = 1.0 + windZ * 0.01 * q_a;
        float q_alpha = q_col.a * particleOpacity * 0.01 * q_fade * q_z;
        q_dust.rgb += q_col.rgb * q_alpha * (1.0 - q_dust.a);
        q_dust.a += q_alpha * (1.0 - q_dust.a);
    }
    vec4 q_res = q_solid + q_dust * (1.0 - q_solid.a);
    return q_res;
}
""",
    0.45,
    finish={"glowAmount": 18, "glowThreshold": 62, "grainAmount": 3},
)

# ================================================================ FreeGradient
# Original (now proGradient): Linear/Radial/Angular plus Magnet, Contour,
# Mask Path and Stripes modes, RGB/OKLab/HCL interpolation with hue direction,
# opacity ramp, gradient-from-layer, dithering. Mask path = bezier points.
add("free-gradient", "FreeGradient", "Generate",
    "Professional gradient generator: linear, radial, angular, magnetic-field, "
    "contour, mask-path and stripes modes with OKLab/HCL color interpolation, "
    "opacity ramp and gradient-from-layer sampling.",
    [
        E("mode", "Mode", ["Linear", "Radial", "Angular", "Magnet Along",
                           "Magnet Cross", "Contour", "Mask Path Along",
                           "Mask Path Across", "Stripes"], 0),
        C("color1", "Color 1", "#2B1BFF"),
        C("color2", "Color 2", "#7A2BFF"),
        C("color3", "Color 3", "#FF2B8F"),
        C("color4", "Color 4", "#FF7A2B"),
        C("color5", "Color 5", "#FFD42B"),
        E("interpolation", "Interpolation", ["RGB", "OKLab", "HCL"], 1),
        E("hueDirection", "Hue Direction",
          ["Shortest", "Longest", "Clockwise", "Counter-Clockwise"], 0),
        Pt("startPoint", "Start Point", [0.12, 0.85]),
        Pt("endPoint", "End Point", [0.88, 0.15]),
        F("offset", "Offset (%)", 0, -200, 200),
        F("scale", "Scale (%)", 100, 5, 400),
        E("loopMode", "Loop Mode", ["None", "Loop", "Mirror"], 0),
        B("invert", "Invert", False),
        F("opacityRampAmount", "Opacity Ramp Amount (%)", 0, 0, 100),
        F("opacityStart", "Opacity Start (%)", 100, 0, 100),
        F("opacityEnd", "Opacity End (%)", 25, 0, 100),
        I("stripesCount", "Stripes Count", 14, 2, 64),
        F("stripesRandom", "Stripes Random Offset (%)", 35, 0, 100),
        Pt("pathPoint1", "Mask Path Point 1", [0.08, 0.78]),
        Pt("pathPoint2", "Mask Path Point 2", [0.36, 0.18]),
        Pt("pathPoint3", "Mask Path Point 3", [0.64, 0.86]),
        Pt("pathPoint4", "Mask Path Point 4", [0.92, 0.30]),
        F("contourScale", "Contour Scale (px)", 120, 8, 400),
        F("gradientFromLayerAmount", "Gradient From Layer (%)", 0, 0, 100),
        L("gradientLayer", "Gradient Layer"),
        F("randomStripesAmount", "Random Stripes From Layer (%)", 0, 0, 100),
        F("dithering", "Dithering (%)", 35, 0, 100),
        F("distortionAmount", "Distortion Amount (%)", 0, 0, 100),
        F("distortionScale", "Distortion Scale", 3.0, 0.2, 20),
        B("useLayerAlpha", "Use Layer Alpha", False),
        F("seed", "Seed", 3, 0, 999),
    ],
    [
        preset("Sunset Linear",
               color1="#1B0B5C", color2="#7A1B8F", color3="#FF2B5C", color4="#FF7A2B", color5="#FFD42B",
               startPoint=[0.05, 0.95], endPoint=[0.95, 0.1], interpolation=2, offset=8, glowAmount=45,
               glowRadius=18, gradeSaturation=118, grainAmount=6, vignetteAmount=18, gradeContrast=112,
               seed=101),
        preset("Ocean Radial",
               mode=1, color1="#E8FBFF", color2="#7AD4FF", color3="#1B8FFF", color4="#0B3DFF",
               color5="#061B5C", startPoint=[0.5, 0.42], endPoint=[0.98, 0.42], scale=115, loopMode=0,
               glowAmount=13, glowRadius=42, gradeSaturation=82, grainAmount=0, vignetteAmount=13,
               gradeContrast=92, seed=138),
        preset("Aurora Magnet",
               mode=3, color1="#041B2B", color2="#0B5C4D", color3="#2BFF9F", color4="#7A2BFF",
               color5="#FF2B8F", scale=165, startPoint=[0.22, 0.3], endPoint=[0.8, 0.72],
               distortionAmount=18, glowAmount=65, glowRadius=25, gradeSaturation=138, grainAmount=12,
               vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Magnet Cross Lines",
               mode=4, scale=230, color1="#0B0B2B", color2="#2B1BFF", color3="#00D4FF", color4="#B6FF2B",
               color5="#FFD42B", loopMode=1, startPoint=[0.3, 0.5], endPoint=[0.72, 0.5], glowAmount=18,
               glowRadius=60, gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84,
               seed=212),
        preset("Contour Glow Text",
               mode=5, useLayerAlpha=True, contourScale=65, color1="#FFD42B", color2="#FF7A2B",
               color3="#FF2B8F", color4="#7A2BFF", color5="#2B1BFF", scale=130, glowAmount=80, glowRadius=14,
               gradeSaturation=150, grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Path Ribbon",
               mode=6, scale=150, pathPoint1=[0.04, 0.85], pathPoint2=[0.34, 0.1], pathPoint3=[0.66, 0.92],
               pathPoint4=[0.96, 0.22], color1="#00D4FF", color5="#FF2B8F", interpolation=2, glowAmount=28,
               glowRadius=36, gradeSaturation=96, grainAmount=9, vignetteAmount=26, gradeContrast=104,
               seed=286),
        preset("Path Across Bands",
               mode=7, scale=320, loopMode=2, color1="#0B2B5C", color2="#00D4C3", color3="#B6FF2B",
               color4="#FFD42B", color5="#FF5C3C", offset=-15, glowAmount=55, glowRadius=52,
               gradeSaturation=162, grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Candy Stripes",
               mode=8, stripesCount=18, stripesRandom=55, color1="#FF2B8F", color2="#FFD42B",
               color3="#2BFF9F", color4="#00D4FF", color5="#7A2BFF", scale=120, startPoint=[0.0, 0.5],
               endPoint=[1.0, 0.5], glowAmount=8, glowRadius=22, gradeSaturation=74, grainAmount=18,
               vignetteAmount=52, gradeContrast=88, seed=360),
        preset("HCL Rainbow",
               interpolation=2, hueDirection=2, color1="#FF2B2B", color2="#FFD42B", color3="#2BFF5C",
               color4="#2B8FFF", color5="#FF2B2B", loopMode=1, scale=110, glowAmount=72, glowRadius=68,
               gradeSaturation=128, grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Soft Pastel",
               color1="#FFE8F4", color2="#FFD4E8", color3="#D4E8FF", color4="#D4FFF0", color5="#FFF4D4",
               interpolation=1, mode=1, startPoint=[0.5, 0.5], endPoint=[1.0, 0.9], dithering=60,
               glowAmount=38, glowRadius=43, gradeSaturation=145, grainAmount=0, vignetteAmount=38,
               gradeContrast=116, seed=434),
        preset("Angular Sweep",
               mode=2, startPoint=[0.5, 0.5], endPoint=[0.5, 0.02], loopMode=1, color1="#2B1BFF",
               color2="#00D4FF", color3="#2BFF9F", color4="#FFD42B", color5="#FF2B8F", scale=100,
               glowAmount=60, glowRadius=46, gradeSaturation=88, grainAmount=11, vignetteAmount=14,
               gradeContrast=96, seed=471),
        preset("Fading Wash",
               opacityRampAmount=100, opacityStart=95, opacityEnd=0, color1="#2B1BFF", color2="#00D4FF",
               color3="#2BFF9F", color4="#FFD42B", color5="#FF7A2B", startPoint=[0.5, 1.0],
               endPoint=[0.5, 0.0], glowAmount=22, glowRadius=16, gradeSaturation=155, grainAmount=15,
               vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Liquid Distort",
               distortionAmount=60, distortionScale=2.0, mode=1, startPoint=[0.5, 0.5], endPoint=[1.02, 0.5],
               color1="#0B1B5C", color3="#FF2B8F", color5="#FFD42B", scale=125, glowAmount=50, glowRadius=58,
               gradeSaturation=108, grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float grad_contour_t(vec2 q_uv) {
    // signed-distance estimate from alpha rings (inside positive)
    float q_a0 = fx_src(q_uv).a;
    float q_dist = 0.0;
    float q_prevR = 0.0;
    for (int q_ring = 0; q_ring < 4; ++q_ring) {
        float q_r = exp2(float(q_ring)) * 3.0;
        float q_sum = 0.0;
        for (int q_k = 0; q_k < 8; ++q_k) {
            float q_ang = float(q_k) * 0.7853982;
            vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_r / aurea.resolution.xy;
            q_sum += fx_src(q_uv + q_off).a;
        }
        float q_avg = q_sum / 8.0;
        float q_inside = q_a0 > 0.5 ? q_avg : 1.0 - q_avg;
        q_dist += (q_r - q_prevR) * q_inside;
        q_prevR = q_r;
    }
    float q_signed = q_a0 > 0.5 ? q_dist : -q_dist;
    return clamp(0.5 - q_signed / max(contourScale, 1.0), 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_sp = fx_px(startPoint);
    vec2 q_ep = fx_px(endPoint);
    int q_mode = int(floor(mode + 0.5));
    float q_t = 0.0;
    float q_band = 0.0;
    if (q_mode == 0 || q_mode == 8) {
        vec2 q_axis = q_ep - q_sp;
        q_t = dot(q_px - q_sp, q_axis) / max(dot(q_axis, q_axis), 1.0);
    } else if (q_mode == 1) {
        q_t = length(q_px - q_sp) / max(length(q_ep - q_sp), 1.0);
    } else if (q_mode == 2) {
        vec2 q_d = q_px - q_sp;
        vec2 q_ref = q_ep - q_sp;
        q_t = fract((atan(q_d.y, q_d.x) - atan(q_ref.y, q_ref.x)) / 6.2831853);
    } else if (q_mode == 3) {
        float q_da = max(length(q_px - q_sp), 1.0);
        float q_db = max(length(q_px - q_ep), 1.0);
        q_t = 0.5 + 0.22 * log(q_da / q_db);
    } else if (q_mode == 4) {
        vec2 q_da = q_px - q_sp; vec2 q_db = q_px - q_ep;
        q_t = fract((atan(q_da.y, q_da.x) - atan(q_db.y, q_db.x)) / 6.2831853);
    } else if (q_mode == 5) {
        q_t = grad_contour_t(uv);
    } else {
        vec4 q_cp = ir_closest_bez(q_px, fx_px(pathPoint1), fx_px(pathPoint2),
                                   fx_px(pathPoint3), fx_px(pathPoint4), 28);
        q_t = q_mode == 6 ? q_cp.x
                          : 0.5 + q_cp.y / max(length(q_ep - q_sp), 1.0);
    }
    if (distortionAmount > 0.01) {
        vec2 q_luv = aurea_layer_uv(uv);
        q_t += ir_fbm((q_luv - 0.5) * distortionScale + seed * 0.29, 4)
             * distortionAmount * 0.004;
    }
    q_t = q_t * scale * 0.01 + offset * 0.01;
    if (q_mode == 8) {
        q_band = floor(q_t * float(stripesCount));
        float q_local = fract(q_t * float(stripesCount));
        q_t = (q_band + 0.5 + (fx_hash(vec2(q_band, seed)) - 0.5)
               * stripesRandom * 0.01) / float(stripesCount);
        q_t += (q_local - 0.5) * 0.02;  // keep a hint of within-stripe ramp
    }
    int q_loop = int(floor(loopMode + 0.5));
    if (q_loop == 1) q_t = fract(q_t);
    else if (q_loop == 2) q_t = 1.0 - abs(1.0 - fract(q_t * 0.5) * 2.0);
    else q_t = clamp(q_t, 0.0, 1.0);
    if (invert > 0.5) q_t = 1.0 - q_t;
    vec3 q_col = ir_grad5(q_t, fx_lin(color1.rgb), fx_lin(color2.rgb),
                          fx_lin(color3.rgb), fx_lin(color4.rgb),
                          fx_lin(color5.rgb), interpolation, hueDirection);
    if (gradientFromLayerAmount > 0.01 && gradientLayer_connected) {
        float q_row = 0.5;
        if (randomStripesAmount > 0.01) {
            float q_b = floor(q_t * float(stripesCount));
            q_row = mix(0.5, fx_hash(vec2(q_b, seed + 7.0)),
                        randomStripesAmount * 0.01);
        }
        vec4 q_samp = fx_straight(textureLod(gradientLayer, vec2(q_t, q_row), 0.0));
        q_col = mix(q_col, q_samp.rgb, gradientFromLayerAmount * 0.01);
    }
    float q_op = mix(1.0, mix(opacityStart, opacityEnd, q_t) * 0.01,
                     opacityRampAmount * 0.01);
    float q_alpha = q_op;
    if (useLayerAlpha > 0.5) q_alpha *= fx_src(uv).a;
    if (dithering > 0.01) {
        float q_dith = (fx_hash(floor(q_px) + seed) - 0.5) * dithering * 0.0006;
        q_col += q_dith;
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""",
    0.1,
    finish={"glowAmount": 0, "grainAmount": 2},
)


# ================================================================ Gaussian Splatting
# Original renders 3D .ply splat scenes with a camera. A shader plugin cannot
# load .ply files, so this is an honest 2D counterpart: anisotropic Gaussian
# splats derived from the layer (structure-tensor orientation, depth from
# luma/layer), camera-orbit parallax and view-dependent color.
add("gaussian-splatting", "Gaussian Splatting", "3D",
    "2D Gaussian-splat renderer: the layer is rebuilt from anisotropic "
    "elliptical splats oriented by image structure, with depth parallax, "
    "camera orbit, view-dependent color and depth of field. Approximation "
    "of 3D splatting; does not load .ply scenes.",
    [
        F("splatDensity", "Splat Density (px)", 10, 2, 40),
        F("splatSize", "Splat Size (%)", 190, 20, 350),
        F("anisotropy", "Anisotropy (%)", 80, 0, 100),
        F("cameraOrbitX", "Camera Orbit X (deg)", 18, -60, 60),
        F("depthScale", "Depth Scale (%)", 130, 0, 250),
        E("backgroundMode", "Background",
          ["Original", "Black", "Transparent", "Blurred"], 3),
        F("orientationAmount", "Structure Orientation (%)", 90, 0, 100),
        E("depthSource", "Depth Source", ["Luma", "Depth Layer", "Noise"], 0),
        L("depthLayer", "Depth Layer"),
        F("cameraOrbitY", "Camera Orbit Y (deg)", -6, -60, 60),
        F("cameraDistance", "Camera Distance (%)", 100, 30, 300),
        F("focalLength", "Focal Length (mm)", 35, 10, 200),
        F("viewDependentColor", "View-Dependent Color (%)", 45, 0, 100),
        F("splatOpacity", "Splat Opacity (%)", 92, 1, 100),
        F("splatSaturation", "Splat Saturation (%)", 118, 0, 200),
        F("splatSoftness", "Splat Softness (%)", 45, 0, 100),
        F("depthOfField", "Depth Of Field (%)", 35, 0, 100),
        F("focusDepth", "Focus Depth (%)", 55, 0, 100),
        E("splatShape", "Splat Shape", ["Gaussian", "Disc", "Ring"], 0),
        F("positionJitter", "Position Jitter (%)", 40, 0, 100),
        F("seed", "Seed", 5, 0, 999),
    ],
    [
        preset("Dense Photo Splats",
               splatDensity=4, splatSize=125, anisotropy=72, cameraOrbitX=7, cameraOrbitY=-3, depthScale=85,
               positionJitter=18, splatSaturation=105, glowAmount=45, glowRadius=18, gradeSaturation=118,
               grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Painterly Strokes",
               splatDensity=14, splatSize=230, anisotropy=92, splatSoftness=32, positionJitter=58,
               orientationAmount=98, splatSaturation=135, depthOfField=15, glowAmount=0, glowRadius=42,
               gradeSaturation=82, grainAmount=0, vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Point Cloud",
               splatDensity=6, splatSize=52, anisotropy=0, splatShape=1, backgroundMode=1, splatOpacity=98,
               positionJitter=8, viewDependentColor=0, glowAmount=65, glowRadius=25, gradeSaturation=138,
               grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Orbit Left",
               cameraOrbitX=-34, cameraOrbitY=12, depthScale=175, splatSize=205, viewDependentColor=65,
               cameraDistance=85, splatDensity=8, glowAmount=18, glowRadius=60, gradeSaturation=68,
               grainAmount=5, vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Orbit Right",
               cameraOrbitX=34, cameraOrbitY=-14, depthScale=175, splatSize=205, viewDependentColor=65,
               cameraDistance=85, splatDensity=12, glowAmount=80, glowRadius=14, gradeSaturation=150,
               grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Telephoto Flat",
               focalLength=135, cameraDistance=260, cameraOrbitX=5, depthOfField=58, splatSize=165,
               anisotropy=55, depthScale=70, glowAmount=28, glowRadius=36, gradeSaturation=96, grainAmount=9,
               vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Wide Angle Dive",
               focalLength=16, cameraDistance=52, cameraOrbitX=24, cameraOrbitY=10, splatSize=215,
               depthScale=190, positionJitter=52, glowAmount=55, glowRadius=52, gradeSaturation=162,
               grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Bokeh Splats",
               depthOfField=88, focusDepth=72, splatSize=220, splatSoftness=88, splatDensity=13,
               backgroundMode=3, splatOpacity=78, glowAmount=8, glowRadius=22, gradeSaturation=74,
               grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Ring Halftone",
               splatShape=2, splatDensity=12, anisotropy=12, backgroundMode=1, splatSize=170,
               splatSaturation=140, orientationAmount=30, glowAmount=72, glowRadius=68, gradeSaturation=128,
               grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Iridescent View",
               viewDependentColor=95, cameraOrbitX=28, cameraOrbitY=-16, splatSaturation=150, depthScale=160,
               splatSize=200, glowAmount=38, glowRadius=43, gradeSaturation=145, grainAmount=0,
               vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Ghost Transparent",
               backgroundMode=2, splatOpacity=52, splatSoftness=78, splatDensity=8, splatSize=240,
               anisotropy=45, depthOfField=50, glowAmount=60, glowRadius=46, gradeSaturation=88,
               grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Noise Depth Sculpt",
               depthSource=2, depthScale=230, cameraOrbitX=22, splatDensity=8, splatSize=210,
               positionJitter=65, viewDependentColor=70, glowAmount=22, glowRadius=16, gradeSaturation=155,
               grainAmount=15, vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Macro Splats",
               splatDensity=22, splatSize=260, anisotropy=84, depthOfField=45, positionJitter=48,
               splatSoftness=38, cameraOrbitX=10, glowAmount=50, glowRadius=58, gradeSaturation=108,
               grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float gs_depth(vec2 q_uv, vec4 q_col) {
    int q_s = int(floor(depthSource + 0.5));
    float q_d;
    if (q_s == 1 && depthLayer_connected)
        q_d = clamp(fx_luma(fx_straight(textureLod(depthLayer, q_uv, 0.0)).rgb), 0.0, 1.0);
    else if (q_s == 2)
        q_d = 0.5 + 0.5 * ir_fbm(aurea_layer_uv(q_uv) * 3.0 + seed * 0.41, 4);
    else
        q_d = clamp(fx_luma(q_col.rgb), 0.0, 1.0);
    return clamp(0.5 + (q_d - 0.5) * depthScale * 0.01, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_cell = max(splatDensity, 1.0);
    vec2 q_grid = floor(q_px / q_cell);
    vec2 q_orbit = vec2(tan(radians(cameraOrbitX)), tan(radians(cameraOrbitY)));
    float q_focal = focalLength / 35.0;
    // gather 5x5 splat cells once; orientation gradient reuses stored luma
    vec4 q_cols[25];
    vec2 q_centers[25];
    float q_depths[25];
    float q_lumas[25];
    for (int q_j = -2; q_j <= 2; ++q_j)
    for (int q_i = -2; q_i <= 2; ++q_i) {
        int q_idx = (q_j + 2) * 5 + (q_i + 2);
        vec2 q_cid = q_grid + vec2(float(q_i), float(q_j));
        vec2 q_jit = (fx_hash2(q_cid + seed * 1.93) - 0.5)
                   * positionJitter * 0.01 * q_cell;
        vec2 q_center = (q_cid + 0.5) * q_cell + q_jit;
        vec2 q_cuv = aurea_px_to_uv(q_center);
        vec4 q_col = fx_straight(fx_src(q_cuv));
        q_cols[q_idx] = q_col;
        q_centers[q_idx] = q_center;
        q_depths[q_idx] = gs_depth(q_cuv, q_col);
        q_lumas[q_idx] = fx_luma(q_col.rgb);
    }
    vec4 q_acc = vec4(0.0);
    float q_trans = 1.0;
    for (int q_j = -2; q_j <= 2; ++q_j)
    for (int q_i = -2; q_i <= 2; ++q_i) {
        int q_idx = (q_j + 2) * 5 + (q_i + 2);
        if (q_trans < 0.01) continue;
        vec4 q_col = q_cols[q_idx];
        if (q_col.a < 0.01) continue;
        float q_depth = q_depths[q_idx];
        vec2 q_center = q_centers[q_idx];
        // parallax: nearer splats shift more against camera orbit
        q_center += q_orbit * (q_depth - 0.5) * 0.9
                  * aurea.layer.xy.x / max(cameraDistance * 0.01, 0.2) * 0.22;
        // structure orientation from neighbour-cell luma gradient
        float q_gx = q_lumas[(q_j + 2) * 5 + min(q_i + 3, 4)]
                   - q_lumas[(q_j + 2) * 5 + max(q_i + 1, 0)];
        float q_gy = q_lumas[min(q_j + 3, 4) * 5 + (q_i + 2)]
                   - q_lumas[max(q_j + 1, 0) * 5 + (q_i + 2)];
        vec2 q_grad = vec2(q_gx, q_gy);
        float q_gmag = clamp(length(q_grad) * 3.5, 0.0, 1.0);
        vec2 q_tangent = length(q_grad) > 1e-4
            ? normalize(vec2(-q_grad.y, q_grad.x)) : vec2(1.0, 0.0);
        vec2 q_cid = q_grid + vec2(float(q_i), float(q_j));
        float q_randAng = fx_hash(q_cid + seed * 0.77) * 6.2831853;
        vec2 q_randDir = vec2(cos(q_randAng), sin(q_randAng));
        vec2 q_axis = normalize(mix(q_randDir, q_tangent,
                                    orientationAmount * 0.01 * q_gmag) + 1e-5);
        vec2 q_perp = vec2(-q_axis.y, q_axis.x);
        float q_dof = abs(q_depth - focusDepth * 0.01) * depthOfField * 0.01;
        float q_size = q_cell * splatSize * 0.01 * q_focal
                     * (0.55 + 0.9 * q_depth) * (1.0 + q_dof * 2.2)
                     / max(cameraDistance * 0.01, 0.2);
        float q_aniso = anisotropy * 0.01 * q_gmag;
        float q_sa = q_size * (1.0 + q_aniso * 1.6);
        float q_sb = q_size * (1.0 - q_aniso * 0.55);
        vec2 q_d = q_px - q_center;
        float q_u = dot(q_d, q_axis) / max(q_sa, 0.4);
        float q_v = dot(q_d, q_perp) / max(q_sb, 0.4);
        float q_r2 = q_u * q_u + q_v * q_v;
        if (q_r2 > 9.0) continue;
        int q_shape = int(floor(splatShape + 0.5));
        float q_w;
        if (q_shape == 1) q_w = smoothstep(1.0, 1.0 - splatSoftness * 0.008, sqrt(q_r2));
        else if (q_shape == 2) q_w = exp(-pow(sqrt(q_r2) - 0.75, 2.0)
                                          / max(0.02 + splatSoftness * 0.002, 0.01));
        else q_w = exp(-0.5 * q_r2 / max(0.25 + splatSoftness * 0.01, 0.05));
        float q_alpha = q_w * splatOpacity * 0.01 * q_col.a
                      * (0.45 + 0.75 * q_depth) / (1.0 + q_dof * 1.4);
        q_alpha = clamp(q_alpha, 0.0, 0.97);
        vec3 q_rgb = mix(vec3(fx_luma(q_col.rgb)), q_col.rgb,
                         splatSaturation * 0.01);
        if (viewDependentColor > 0.01) {
            vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + viewDependentColor * 0.01
                            * (cameraOrbitX * 0.004 + (q_depth - 0.5) * 0.35));
            q_rgb = fx_hsv2rgb(q_hsv);
        }
        q_acc.rgb += q_rgb * q_alpha * q_trans;
        q_acc.a += q_alpha * q_trans;
        q_trans *= 1.0 - q_alpha;
    }
    int q_bg = int(floor(backgroundMode + 0.5));
    vec4 q_back = vec4(0.0);
    if (q_bg == 0) q_back = fx_src(uv);
    else if (q_bg == 1) q_back = vec4(0.0, 0.0, 0.0, 1.0);
    else if (q_bg == 3) q_back = fx_blur_src(uv, 26.0, 24);
    vec4 q_res = q_acc + q_back * (1.0 - q_acc.a);
    q_res.a = clamp(q_acc.a + q_back.a * (1.0 - q_acc.a), 0.0, 1.0);
    return q_res;
}
""",
    0.3,
    finish={"glowAmount": 12, "grainAmount": 2},
)

# ================================================================ LoopFlow
# Original: cinemagraph tool. Two masks define the flow area/direction; the
# image slides along the mesh between them in a seamless loop (default 3 s),
# with blend modes, speed ramp and flow-map noise. Masks = bezier points here.
add("loop-flow", "LoopFlow", "Distort",
    "Cinemagraph flow: the image slides seamlessly along the mesh between two "
    "mask paths in a perfect loop, with linear, soft-noised or wiped blending, "
    "speed ramp and flow-map noise. Masks are bezier paths.",
    [
        F("loopDuration", "Loop Duration (s)", 3.0, 0.2, 30),
        E("direction", "Direction", ["Forward", "Backward"], 0),
        E("blendMode", "Blend Mode", ["Linear", "Soft Noised", "Wiped"], 1),
        E("animationDirection", "Animation Direction", ["Along", "Across"], 0),
        F("flowSpeed", "Flow Speed (px)", 175, 0, 500),
        F("flowOpacity", "Flow Opacity (%)", 100, 0, 100),
        Pt("mask1Point1", "Mask 1 Point 1", [0.10, 0.30]),
        Pt("mask1Point2", "Mask 1 Point 2", [0.38, 0.18]),
        Pt("mask1Point3", "Mask 1 Point 3", [0.64, 0.36]),
        Pt("mask1Point4", "Mask 1 Point 4", [0.92, 0.24]),
        Pt("mask2Point1", "Mask 2 Point 1", [0.10, 0.78]),
        Pt("mask2Point2", "Mask 2 Point 2", [0.38, 0.66]),
        Pt("mask2Point3", "Mask 2 Point 3", [0.64, 0.84]),
        Pt("mask2Point4", "Mask 2 Point 4", [0.92, 0.72]),
        Cv("speedRamp", "Speed Ramp"),
        F("speedRampAmount", "Speed Ramp Amount (%)", 0, 0, 100),
        F("basePointsDensity", "Base Points Density (%)", 55, 0, 100),
        F("flowNoiseAmount", "FlowMap Noise Amount (%)", 55, 0, 100),
        F("flowNoiseScale", "FlowMap Noise Scale", 3.4, 0.2, 20),
        F("startOffset", "Start Offset (%)", 20, 0, 100),
        F("freezeOutside", "Freeze Outside Masks (%)", 100, 0, 100),
        F("edgeFeather", "Edge Feather (%)", 45, 0, 100),
        F("seed", "Seed", 9, 0, 999),
    ],
    [
        preset("River Flow",
               flowSpeed=210, loopDuration=3.6, flowNoiseAmount=68, blendMode=1, edgeFeather=52,
               startOffset=35, flowOpacity=96, glowAmount=45, glowRadius=18, gradeSaturation=118,
               grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Waterfall",
               mask1Point1=[0.28, 0.04], mask1Point2=[0.4, 0.3], mask1Point3=[0.34, 0.62],
               mask1Point4=[0.42, 0.96], mask2Point1=[0.68, 0.04], mask2Point2=[0.8, 0.3],
               mask2Point3=[0.74, 0.62], mask2Point4=[0.82, 0.96], flowSpeed=260, loopDuration=2.1,
               flowNoiseScale=5.0, glowAmount=13, glowRadius=42, gradeSaturation=82, grainAmount=0,
               vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Slow Clouds",
               flowSpeed=58, loopDuration=8.5, flowNoiseAmount=78, blendMode=1, edgeFeather=70,
               flowNoiseScale=1.8, basePointsDensity=25, glowAmount=65, glowRadius=25, gradeSaturation=138,
               grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Hair In Wind",
               flowSpeed=88, loopDuration=2.3, flowNoiseScale=6.5, edgeFeather=60, flowNoiseAmount=72,
               mask1Point2=[0.34, 0.12], mask2Point3=[0.68, 0.9], glowAmount=18, glowRadius=60,
               gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Across Current",
               animationDirection=1, flowSpeed=135, loopDuration=3.8, flowNoiseAmount=40, edgeFeather=30,
               startOffset=55, blendMode=0, glowAmount=80, glowRadius=14, gradeSaturation=150,
               grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Backward Loop",
               direction=1, flowSpeed=195, loopDuration=2.8, flowNoiseAmount=62, startOffset=40,
               edgeFeather=55, basePointsDensity=70, glowAmount=28, glowRadius=36, gradeSaturation=96,
               grainAmount=9, vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Wiped Transition",
               blendMode=2, flowSpeed=230, loopDuration=2.5, flowNoiseAmount=25, edgeFeather=22,
               startOffset=10, flowOpacity=92, glowAmount=55, glowRadius=52, gradeSaturation=162,
               grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Clean Linear",
               blendMode=0, flowNoiseAmount=0, flowSpeed=160, loopDuration=3.2, edgeFeather=18,
               basePointsDensity=80, startOffset=0, glowAmount=8, glowRadius=22, gradeSaturation=74,
               grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Mesh Grid Flow",
               basePointsDensity=95, flowSpeed=185, loopDuration=3.0, flowNoiseScale=4.6, flowNoiseAmount=58,
               edgeFeather=40, glowAmount=72, glowRadius=68, gradeSaturation=128, grainAmount=7,
               vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Full Frame Flow",
               freezeOutside=0, flowSpeed=165, edgeFeather=85, loopDuration=4.2, flowNoiseAmount=66,
               startOffset=30, flowOpacity=88, glowAmount=38, glowRadius=43, gradeSaturation=145,
               grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Fast Stream",
               flowSpeed=390, loopDuration=1.5, flowNoiseAmount=70, flowNoiseScale=4.2, edgeFeather=35,
               startOffset=45, glowAmount=60, glowRadius=46, gradeSaturation=88, grainAmount=11,
               vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Gentle Breeze",
               flowSpeed=48, loopDuration=5.5, flowNoiseAmount=32, edgeFeather=68, flowNoiseScale=2.2,
               flowOpacity=82, startOffset=15, glowAmount=22, glowRadius=16, gradeSaturation=155,
               grainAmount=15, vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Offset Start",
               startOffset=72, flowSpeed=200, loopDuration=3.4, direction=1, blendMode=2, flowNoiseAmount=48,
               edgeFeather=50, glowAmount=50, glowRadius=58, gradeSaturation=108, grainAmount=8,
               vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
vec4 loop_sample(vec2 q_uv, vec2 q_dirPx, float q_phase, float q_weight) {
    float q_off = (q_phase - 0.5) * flowSpeed;
    vec2 q_suv = q_uv - q_dirPx * q_off * q_weight / aurea.resolution.xy;
    return fx_src(q_suv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_a1 = fx_px(mask1Point1); vec2 q_a2 = fx_px(mask1Point2);
    vec2 q_a3 = fx_px(mask1Point3); vec2 q_a4 = fx_px(mask1Point4);
    vec2 q_b1 = fx_px(mask2Point1); vec2 q_b2 = fx_px(mask2Point2);
    vec2 q_b3 = fx_px(mask2Point3); vec2 q_b4 = fx_px(mask2Point4);
    vec4 q_cp = ir_closest_bez(q_px, q_a1, q_a2, q_a3, q_a4, 24);
    float q_u = q_cp.x;
    vec2 q_pA = ir_bez(q_a1, q_a2, q_a3, q_a4, q_u);
    vec2 q_pB = ir_bez(q_b1, q_b2, q_b3, q_b4, q_u);
    vec2 q_across = q_pB - q_pA;
    float q_v = dot(q_px - q_pA, q_across) / max(dot(q_across, q_across), 1.0);
    vec2 q_tangent = ir_bez_tan(q_a1, q_a2, q_a3, q_a4, q_u);
    // mesh density: snap flow coordinates toward a base-point grid
    if (basePointsDensity > 0.01) {
        float q_cells = 4.0 + basePointsDensity * 0.24;
        vec2 q_uvMesh = vec2(q_u, q_v) * q_cells;
        vec2 q_snapped = (floor(q_uvMesh) + smoothstep(0.15, 0.85, fract(q_uvMesh)))
                       / q_cells;
        q_u = mix(q_u, q_snapped.x, 0.35);
        q_v = mix(q_v, q_snapped.y, 0.35);
    }
    float q_feather = 0.02 + edgeFeather * 0.004;
    float q_mask = smoothstep(-q_feather, q_feather, q_v)
                 * smoothstep(1.0 + q_feather, 1.0 - q_feather, q_v);
    float q_weight = mix(1.0, q_mask, freezeOutside * 0.01);
    // flow profile: strongest mid-band, shaped by flow-map noise
    float q_profile = sin(clamp(q_v, 0.0, 1.0) * 3.14159265);
    vec2 q_luv = aurea_layer_uv(uv);
    float q_noise = ir_fbm((q_luv - 0.5) * flowNoiseScale + seed * 0.53, 4);
    q_profile *= 1.0 + q_noise * flowNoiseAmount * 0.012;
    q_weight *= clamp(q_profile, 0.0, 1.6);
    vec2 q_dir = animationDirection < 0.5
        ? q_tangent
        : q_across / max(length(q_across), 1.0);
    float q_phase = fract(aurea.time.x / max(loopDuration, 0.05)
                          + startOffset * 0.01);
    if (direction > 0.5) q_phase = 1.0 - q_phase;
    if (speedRampAmount > 0.01)
        q_phase = mix(q_phase, clamp(speedRamp(q_phase), 0.0, 1.0),
                      speedRampAmount * 0.01);
    float q_ph2 = fract(q_phase + 0.5);
    vec4 q_s1 = loop_sample(uv, q_dir, q_phase, q_weight);
    vec4 q_s2 = loop_sample(uv, q_dir, q_ph2, q_weight);
    int q_bm = int(floor(blendMode + 0.5));
    float q_w = abs(q_phase - 0.5) * 2.0;
    if (q_bm == 1) q_w = clamp(q_w + q_noise * 0.45, 0.0, 1.0);
    else if (q_bm == 2) q_w = smoothstep(0.35, 0.65,
                                         q_w * 0.7 + clamp(q_v, 0.0, 1.0) * 0.45);
    q_w = q_w * q_w * (3.0 - 2.0 * q_w);
    vec4 q_flow = mix(q_s1, q_s2, q_w);
    vec4 q_src = fx_src(uv);
    return mix(q_src, q_flow, clamp((q_mask * freezeOutside * 0.01
                                    + (1.0 - freezeOutside * 0.01))
                                    * flowOpacity * 0.01, 0.0, 1.0));
}
""",
    0.3,
    finish={"glowAmount": 0, "grainAmount": 2},
)

# ================================================================ MosaicArt
# Original: grid tiles that UNITE into bigger cells where colors are similar
# (Unite Tiles Iterations/Threshold), then texture/circle/line/stretch/
# magnification tile types, truchet rotation, cell scale/offset ramps.
add("mosaic-art", "MosaicArt", "Stylize",
    "Artistic mosaic: neighbouring tiles unite into larger cells where colors "
    "match, with texture, color-circle, color-line, stretch and "
    "magnification tile types, truchet rotation and cell offset ramps.",
    [
        F("baseSize", "Base Size (px)", 30, 4, 160),
        I("uniteIterations", "Unite Tiles Iterations", 3, 0, 5),
        F("uniteThreshold", "Unite Tiles Threshold (%)", 48, 0, 100),
        E("tileType", "Tile Type", ["Texture", "Color Circles", "Color Lines",
                                    "Stretch", "Magnification"], 0),
        F("cellScale", "Cell Scale (%)", 88, 5, 200),
        F("gapColorAmount", "Gap Color Amount (%)", 35, 0, 100),
        Pt("gridPivot", "Base Grid Pivot", [0.5, 0.5]),
        F("gridScaleX", "Base Grid Scale X (%)", 100, 20, 400),
        F("gridScaleY", "Base Grid Scale Y (%)", 100, 20, 400),
        A("gridRotation", "Base Grid Rotation", 0),
        F("cellScaleLightness", "Cell Scale Lightness Factor (%)", 0, -100, 100),
        F("cellScaleRandomize", "Cell Scale Randomize (%)", 18, 0, 100),
        A("cellOffsetDirection", "Cell Offset Direction", 90),
        F("cellOffsetFactor", "Cell Offset Factor (px)", 0, -200, 200),
        F("cellOffsetAnimate", "Cell Offset Animate", 0, -200, 200),
        L("textureLayer", "Tile Texture Layer"),
        F("truchetAmount", "Truchet Rotation (%)", 0, 0, 100),
        F("colorLinesHue", "Color Lines Hue Offset", 24, -180, 180),
        I("colorLinesCount", "Color Lines Count", 6, 1, 32),
        E("magnificationType", "Magnification Type",
          ["Sphere", "Waves", "Displacement"], 0),
        F("magnificationAmount", "Magnification Amount (%)", 65, 0, 100),
        C("gapColor", "Gap Color", "#101018"),
        F("tileSaturation", "Tile Saturation (%)", 112, 0, 200),
        F("seed", "Seed", 11, 0, 999),
    ],
    [
        preset("Classic Mosaic",
               baseSize=34, uniteIterations=2, uniteThreshold=34, cellScale=94, gapColorAmount=18,
               tileSaturation=104, cellScaleRandomize=6, glowAmount=45, glowRadius=18, gradeSaturation=118,
               grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Big United Tiles",
               baseSize=20, uniteIterations=5, uniteThreshold=62, cellScale=96, gapColorAmount=12,
               tileSaturation=118, gridScaleX=110, glowAmount=13, glowRadius=42, gradeSaturation=82,
               grainAmount=0, vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Fine Detail",
               baseSize=12, uniteIterations=3, uniteThreshold=20, cellScale=90, gapColorAmount=22,
               cellScaleRandomize=8, tileSaturation=100, glowAmount=65, glowRadius=25, gradeSaturation=138,
               grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Color Circles",
               tileType=1, baseSize=38, cellScaleLightness=60, gapColorAmount=88, gapColor="#0B0B18",
               cellScale=100, uniteIterations=1, tileSaturation=130, glowAmount=18, glowRadius=60,
               gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Color Lines",
               tileType=2, baseSize=44, colorLinesCount=9, colorLinesHue=42, cellScale=95, gapColorAmount=25,
               uniteIterations=2, tileSaturation=125, glowAmount=80, glowRadius=14, gradeSaturation=150,
               grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Stretch Tiles",
               tileType=3, baseSize=40, cellScale=98, gapColorAmount=15, uniteIterations=2, gridRotation=-12,
               tileSaturation=120, glowAmount=28, glowRadius=36, gradeSaturation=96, grainAmount=9,
               vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Lens Array",
               tileType=4, magnificationType=0, baseSize=56, magnificationAmount=85, cellScale=97,
               gapColorAmount=45, uniteIterations=0, glowAmount=55, glowRadius=52, gradeSaturation=162,
               grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Wave Tiles",
               tileType=4, magnificationType=1, baseSize=48, magnificationAmount=75, cellScale=94,
               gapColorAmount=30, uniteIterations=1, gridRotation=8, glowAmount=8, glowRadius=22,
               gradeSaturation=74, grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Truchet Pattern",
               truchetAmount=100, baseSize=42, uniteIterations=1, cellScale=96, gapColorAmount=55,
               tileSaturation=128, cellScaleRandomize=20, glowAmount=72, glowRadius=68, gradeSaturation=128,
               grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Rotated Grid",
               gridRotation=26, baseSize=30, cellScale=90, gapColorAmount=48, uniteThreshold=40,
               tileSaturation=122, gridScaleY=115, glowAmount=38, glowRadius=43, gradeSaturation=145,
               grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Offset Cascade",
               cellOffsetFactor=52, cellOffsetAnimate=30, baseSize=32, cellOffsetDirection=35, cellScale=86,
               gapColorAmount=60, uniteIterations=2, glowAmount=60, glowRadius=46, gradeSaturation=88,
               grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Random Scale Pop",
               cellScaleRandomize=72, cellScale=78, baseSize=36, gapColorAmount=68, gapColor="#180B2B",
               uniteIterations=1, tileSaturation=140, glowAmount=22, glowRadius=16, gradeSaturation=155,
               grainAmount=15, vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Poster Blocks",
               baseSize=52, uniteIterations=4, uniteThreshold=70, cellScale=97, gapColorAmount=8,
               tileSaturation=145, cellScaleRandomize=4, glowAmount=50, glowRadius=58, gradeSaturation=108,
               grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
vec4 mosaic_block_color(vec2 q_origin, float q_size, mat2 q_rot, vec2 q_pivot) {
    vec4 q_sum = vec4(0.0);
    for (int q_j = 0; q_j < 2; ++q_j)
    for (int q_i = 0; q_i < 2; ++q_i) {
        vec2 q_p = q_origin + (vec2(float(q_i), float(q_j)) + 0.5) * q_size * 0.5;
        vec2 q_world = q_pivot + q_rot * q_p;
        q_sum += fx_src(aurea_px_to_uv(q_world));  // average premultiplied
    }
    return fx_straight(q_sum * 0.25);  // unpremultiply once: no dark fringes
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_pivot = fx_px(gridPivot);
    float q_ca = cos(gridRotation); float q_sa = sin(gridRotation);
    mat2 q_rot = mat2(q_ca, q_sa, -q_sa, q_ca);
    mat2 q_inv = mat2(q_ca, -q_sa, q_sa, q_ca);
    vec2 q_gp = q_inv * (q_px - q_pivot);
    q_gp /= vec2(max(gridScaleX, 1.0), max(gridScaleY, 1.0)) * 0.01;
    // quadtree unite: largest block whose color variance is under threshold
    float q_size = baseSize;
    vec2 q_origin = floor(q_gp / q_size) * q_size;
    vec4 q_mean = mosaic_block_color(q_origin, q_size, q_rot, q_pivot);
    for (int q_level = 1; q_level <= 5; ++q_level) {
        if (q_level > int(uniteIterations + 0.5)) break;
        float q_big = baseSize * exp2(float(q_level));
        vec2 q_bigOrigin = floor(q_gp / q_big) * q_big;
        // variance from 4 quadrant means of the big block
        float q_var = 0.0;
        vec4 q_bigMean = vec4(0.0);
        for (int q_j = 0; q_j < 2; ++q_j)
        for (int q_i = 0; q_i < 2; ++q_i) {
            vec2 q_sub = q_bigOrigin
                       + vec2(float(q_i), float(q_j)) * q_big * 0.5;
            vec4 q_c = mosaic_block_color(q_sub, q_big * 0.5, q_rot, q_pivot);
            q_bigMean += q_c * 0.25;
            q_var += length(q_c.rgb - q_mean.rgb);
        }
        if (q_var * 0.25 > uniteThreshold * 0.006) break;
        q_size = q_big; q_origin = q_bigOrigin; q_mean = q_bigMean;
    }
    vec2 q_local = (q_gp - q_origin) / q_size;  // 0..1 in cell
    vec2 q_cellId = q_origin / baseSize;
    float q_hash = fx_hash(q_cellId + seed * 1.17);
    float q_luma = clamp(fx_luma(q_mean.rgb), 0.0, 1.0);
    float q_scale = cellScale * 0.01
                  * (1.0 + (q_luma - 0.5) * cellScaleLightness * 0.012)
                  * (1.0 + (q_hash - 0.5) * cellScaleRandomize * 0.01);
    vec2 q_offDir = vec2(cos(cellOffsetDirection), sin(cellOffsetDirection));
    float q_ramp = clamp(dot(aurea_layer_uv(uv) - 0.5, q_offDir) + 0.5, 0.0, 1.0);
    vec2 q_offset = q_offDir * (cellOffsetFactor * (q_ramp - 0.5)
                    + cellOffsetAnimate * sin(aurea.time.x * 0.7
                    + q_ramp * 6.2831853) * 0.25);
    vec2 q_centered = (q_local - 0.5) / max(q_scale, 0.02) + 0.5;
    float q_inside = step(0.0, q_centered.x) * step(q_centered.x, 1.0)
                   * step(0.0, q_centered.y) * step(q_centered.y, 1.0);
    // truchet: random 90-degree rotation of tile content
    vec2 q_tileUv = q_centered;
    if (truchetAmount > 0.01 && q_hash < truchetAmount * 0.01)
        q_tileUv = vec2(q_tileUv.y, 1.0 - q_tileUv.x);
    vec2 q_cellCenterWorld = q_pivot + q_rot * ((q_origin + q_size * 0.5)
                             * vec2(gridScaleX, gridScaleY) * 0.01) + q_offset;
    int q_type = int(floor(tileType + 0.5));
    vec4 q_tile = q_mean;
    if (q_type == 0) {
        if (textureLayer_connected) {
            q_tile = fx_straight(textureLod(textureLayer, q_tileUv, 0.0));
            q_tile.rgb *= 0.35 + q_mean.rgb * 1.3;
            q_tile.a = q_mean.a;
        }
    } else if (q_type == 1) {
        float q_r = length(q_centered - 0.5) * 2.0;
        float q_circle = smoothstep(1.0, 0.92, q_r / max(0.25 + q_luma * 0.75, 0.05));
        q_tile.a *= q_circle;
        q_inside *= q_circle;
    } else if (q_type == 2) {
        float q_strip = floor(q_tileUv.y * float(colorLinesCount));
        vec3 q_hsv = fx_rgb2hsv(max(q_mean.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + colorLinesHue / 360.0
                        * (q_strip / max(float(colorLinesCount), 1.0) - 0.5) * 2.0);
        q_tile.rgb = fx_hsv2rgb(q_hsv);
    } else if (q_type == 3) {
        vec2 q_suv = aurea_px_to_uv(q_cellCenterWorld
                     + q_rot * vec2((q_tileUv.x - 0.5) * q_size, 0.0));
        q_tile = fx_straight(fx_src(q_suv));
    } else {
        vec2 q_d = q_centered - 0.5;
        float q_r = length(q_d) * 2.0;
        int q_mt = int(floor(magnificationType + 0.5));
        vec2 q_warp = q_d;
        if (q_mt == 0) q_warp = q_d * (1.0 - magnificationAmount * 0.006
                                       * (1.0 - q_r * q_r));
        else if (q_mt == 1) q_warp = q_d + vec2(sin(q_r * 12.0
                                       - aurea.time.x * 2.0)) * 0.05
                                       * magnificationAmount * 0.01;
        else q_warp = q_d + (fx_hash2(q_cellId + seed) - 0.5)
                            * magnificationAmount * 0.004;
        vec2 q_suv = aurea_px_to_uv(q_cellCenterWorld
                     + q_rot * (q_warp * q_size));
        q_tile = fx_straight(fx_src(q_suv));
    }
    q_tile.rgb = mix(vec3(fx_luma(q_tile.rgb)), q_tile.rgb,
                     tileSaturation * 0.01);
    vec4 q_gap = vec4(fx_lin(gapColor.rgb), 1.0);
    vec4 q_back = mix(fx_straight(fx_src(uv)), q_gap, gapColorAmount * 0.01);
    vec4 q_res = mix(q_back, q_tile, clamp(q_inside, 0.0, 1.0));
    return fx_out(vec4(max(q_res.rgb, vec3(0.0)), clamp(q_res.a, 0.0, 1.0)));
}
""",
    0.25,
    finish={"glowAmount": 0, "grainAmount": 2},
)


# ================================================================ Nebulosity
# Original: raymarched volumetric nebula (box/sphere form, up to 3 noise
# layers, scattering/absorption, emission gradient, point lights, generated
# stars, mosaic post). Rebuilt as a real bounded raymarch at half resolution.
add("nebulosity", "Nebulosity", "Generate",
    "Raymarched volumetric nebula: sphere or box volume with three noise "
    "layers, light absorption, emission gradient, two point lights and "
    "generated stars. Use Screen blend to composite over footage.",
    [
        E("baseForm", "Base Form", ["Sphere", "Box"], 0),
        F("diameter", "Diameter (%)", 85, 10, 200),
        F("scatteringDensity", "Scattering Density (%)", 95, 0, 200),
        F("noiseScale", "Noise Scale", 2.6, 0.3, 12),
        F("densityContrast", "Density Contrast (%)", 125, 0, 250),
        F("formScaleY", "Form Scale Y (%)", 72, 10, 200),
        F("densityFeather", "Density Feather (%)", 60, 0, 100),
        E("layerMaskMode", "Layer Mask Mode", ["None", "Cut", "Extrude"], 0),
        L("maskLayer", "Mask Layer"),
        E("noise1Type", "Noise 1 Type",
          ["Volume", "Spiral", "Worley", "Inverted FBM"], 0),
        F("noise1Amount", "Noise 1 Amount (%)", 100, 0, 200),
        E("noise2Type", "Noise 2 Type",
          ["Volume", "Spiral", "Worley", "Inverted FBM"], 3),
        F("noise2Amount", "Noise 2 Amount (%)", 55, 0, 200),
        E("noise3Type", "Noise 3 Type",
          ["Volume", "Spiral", "Worley", "Inverted FBM"], 2),
        F("noise3Amount", "Noise 3 Amount (%)", 30, 0, 200),
        F("densityOffset", "Density Offset (%)", 16, -100, 100),
        F("evolution", "Evolution", 0, -100, 100),
        C("absorptionColor", "Absorption Color", "#2B1B4D"),
        E("emissionMode", "Emission Source", ["Gradient", "Layer", "Color"], 0),
        C("emissionColor1", "Emission Color Low", "#1B2B8F"),
        C("emissionColor2", "Emission Color High", "#FF7A3C"),
        L("emissionLayer", "Emission Layer"),
        Pt("light1Position", "Light 1 Position", [0.72, 0.30]),
        C("light1Color", "Light 1 Color", "#FFD9A0"),
        F("light1Intensity", "Light 1 Intensity (%)", 110, 0, 250),
        Pt("light2Position", "Light 2 Position", [0.24, 0.74]),
        C("light2Color", "Light 2 Color", "#4DC3FF"),
        F("light2Intensity", "Light 2 Intensity (%)", 70, 0, 250),
        F("starsAmount", "Stars Amount (%)", 75, 0, 100),
        F("starsSize", "Stars Size (px)", 1.6, 0.5, 6),
        F("mosaicAmount", "Mosaic Post (px)", 0, 0, 40),
        F("spiralAmount", "Spiral Distortion (%)", 18, -100, 100),
        I("maxSteps", "Render Max Steps", 32, 12, 56),
        F("seed", "Seed", 4, 0, 999),
    ],
    [
        preset("Classic Nebula",
               diameter=92, scatteringDensity=110, noiseScale=2.2, densityContrast=135, starsAmount=82,
               light1Intensity=130, emissionColor2="#FF9F5C", spiralAmount=26, glowAmount=45, glowRadius=18,
               gradeSaturation=118, grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Ember Cloud",
               emissionColor1="#3C0B1B", emissionColor2="#FFB35C", absorptionColor="#1B0B2B",
               light1Color="#FF9F4D", diameter=80, scatteringDensity=105, densityOffset=22, starsAmount=45,
               glowAmount=0, glowRadius=42, gradeSaturation=82, grainAmount=0, vignetteAmount=0,
               gradeContrast=92, seed=138),
        preset("Ice Nebula",
               emissionColor1="#0B2B5C", emissionColor2="#B6F4FF", absorptionColor="#0B1B3C",
               light2Color="#7AD4FF", starsAmount=92, diameter=88, noiseScale=3.0, light2Intensity=95,
               glowAmount=65, glowRadius=25, gradeSaturation=138, grainAmount=12, vignetteAmount=32,
               gradeContrast=124, seed=175),
        preset("Violet Deep Space",
               emissionColor1="#2B0B5C", emissionColor2="#FF2B8F", starsAmount=95, densityContrast=150,
               diameter=96, scatteringDensity=85, spiralAmount=34, light1Color="#FFB6E8", glowAmount=18,
               glowRadius=60, gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84,
               seed=212),
        preset("Box Volume",
               baseForm=1, diameter=95, formScaleY=58, densityFeather=38, scatteringDensity=105,
               noiseScale=3.2, starsAmount=55, emissionColor2="#FFD42B", glowAmount=80, glowRadius=14,
               gradeSaturation=150, grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Spiral Galaxy",
               spiralAmount=82, formScaleY=34, noise1Type=1, noise1Amount=125, diameter=105,
               scatteringDensity=80, starsAmount=90, densityContrast=140, glowAmount=28, glowRadius=36,
               gradeSaturation=96, grainAmount=9, vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Worley Cells",
               noise1Type=2, noise1Amount=135, noise2Amount=22, densityContrast=160, diameter=82,
               scatteringDensity=115, noiseScale=3.4, starsAmount=60, glowAmount=55, glowRadius=52,
               gradeSaturation=162, grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Thin Wisps",
               scatteringDensity=38, densityOffset=-16, densityFeather=88, starsAmount=38, diameter=100,
               noiseScale=1.9, light1Intensity=80, emissionColor2="#B6D9FF", glowAmount=8, glowRadius=22,
               gradeSaturation=74, grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Dense Core",
               scatteringDensity=150, densityOffset=30, diameter=64, densityContrast=145, starsAmount=50,
               light1Intensity=150, noiseScale=2.0, glowAmount=72, glowRadius=68, gradeSaturation=128,
               grainAmount=7, vignetteAmount=35, gradeContrast=128, seed=397),
        preset("No Stars Studio",
               starsAmount=0, light1Intensity=175, light2Intensity=18, diameter=78, scatteringDensity=120,
               formScaleY=85, densityFeather=45, glowAmount=38, glowRadius=43, gradeSaturation=145,
               grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Mosaic Nebula",
               mosaicAmount=15, starsAmount=28, diameter=90, scatteringDensity=100, noiseScale=2.9,
               densityContrast=140, emissionColor2="#2BFF9F", glowAmount=60, glowRadius=46,
               gradeSaturation=88, grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Green Aurora Gas",
               emissionColor1="#0B3C2B", emissionColor2="#2BFF9F", absorptionColor="#0B2B1B",
               spiralAmount=48, diameter=94, formScaleY=52, starsAmount=70, light2Color="#B6FFD9",
               glowAmount=22, glowRadius=16, gradeSaturation=155, grainAmount=15, vignetteAmount=42,
               gradeContrast=136, seed=508),
        preset("Evolving Storm",
               evolution=42, noiseScale=3.6, densityContrast=145, light1Intensity=155, scatteringDensity=125,
               diameter=86, noise2Amount=80, starsAmount=58, glowAmount=50, glowRadius=58,
               gradeSaturation=108, grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float neb_noise3(vec3 q_p, float q_type, float q_evo) {
    int q_t = int(floor(q_type + 0.5));
    vec2 q_a = q_p.xy + q_p.z * 0.83;
    vec2 q_b = q_p.zy - q_p.x * 0.61;
    if (q_t == 2) {
        vec2 q_id; vec2 q_w = ir_worley(q_a * 1.6 + q_evo * 0.2, q_id);
        return clamp(1.0 - q_w.x, 0.0, 1.0);
    }
    float q_n = ir_fbm(q_a + q_evo, 3) * 0.65 + ir_fbm(q_b - q_evo, 3) * 0.35;
    if (q_t == 1) {
        float q_r = length(q_p.xz);
        q_n += 0.45 * sin(q_r * 5.0 - atan(q_p.z, q_p.x) * 2.0 + q_evo * 2.0);
    }
    if (q_t == 3) q_n = -abs(q_n) * 1.4 + 0.35;  // inverted/ridged carve
    return clamp(0.5 + q_n * 0.75, 0.0, 1.0);
}
float neb_density(vec3 q_p, float q_evo) {
    // spiral distortion around Y
    float q_ang = spiralAmount * 0.012 * q_p.y;
    float q_ca = cos(q_ang); float q_sa = sin(q_ang);
    q_p.xz = mat2(q_ca, q_sa, -q_sa, q_ca) * q_p.xz;
    vec3 q_q = q_p / vec3(1.0, max(formScaleY, 5.0) * 0.01, 1.0);
    float q_r = baseForm < 0.5 ? length(q_q)
                               : max(max(abs(q_q.x), abs(q_q.y)), abs(q_q.z));
    float q_rad = diameter * 0.011;
    float q_shape = smoothstep(q_rad, q_rad * (1.0 - densityFeather * 0.009), q_r);
    if (q_shape <= 0.001) return 0.0;
    vec3 q_np = q_p * noiseScale + seed * 0.37;
    float q_n = neb_noise3(q_np, noise1Type, q_evo) * noise1Amount * 0.01;
    if (noise2Amount > 0.5)
        q_n += neb_noise3(q_np * 2.13 + 7.7, noise2Type, q_evo * 1.3)
             * noise2Amount * 0.01;
    if (noise3Amount > 0.5)
        q_n += neb_noise3(q_np * 4.31 + 19.1, noise3Type, q_evo * 0.7)
             * noise3Amount * 0.01;
    float q_d = (q_n - 0.62 + densityOffset * 0.01) * densityContrast * 0.01;
    return clamp(q_d, 0.0, 1.6) * q_shape;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_uv = uv;
    if (mosaicAmount > 0.5) {
        vec2 q_cell = mosaicAmount / aurea.resolution.xy;
        q_uv = (floor(uv / q_cell) + 0.5) * q_cell;
    }
    vec2 q_luv = aurea_layer_uv(q_uv);
    float q_aspect = aurea.layer.xy.x / max(aurea.layer.xy.y, 1.0);
    vec3 q_ro = vec3(0.0, 0.0, -3.2);
    vec3 q_rd = normalize(vec3((q_luv.x - 0.5) * 2.0 * q_aspect,
                               (0.5 - q_luv.y) * 2.0, 1.9));
    float q_evo = evolution * 0.05 + aurea.time.x * 0.03;
    float q_mask = 1.0;
    if (layerMaskMode > 0.5 && maskLayer_connected) {
        float q_ma = textureLod(maskLayer, q_uv, 0.0).a;
        q_mask = layerMaskMode < 1.5 ? 1.0 - q_ma : q_ma;
    }
    vec3 q_l1 = vec3((light1Position.x - 0.5) * 2.4, (0.5 - light1Position.y) * 1.8, 0.4);
    vec3 q_l2 = vec3((light2Position.x - 0.5) * 2.4, (0.5 - light2Position.y) * 1.8, 0.4);
    vec3 q_absorb = fx_lin(absorptionColor.rgb);
    vec3 q_em1 = fx_lin(emissionColor1.rgb);
    vec3 q_em2 = fx_lin(emissionColor2.rgb);
    int q_steps = int(maxSteps + 0.5);
    float q_t0 = 1.1; float q_t1 = 5.3;
    float q_dt = (q_t1 - q_t0) / float(q_steps);
    float q_jitter = fx_hash(floor(fx_px(q_uv)) + seed);
    vec3 q_col = vec3(0.0);
    float q_trans = 1.0;
    for (int q_i = 0; q_i < 56; ++q_i) {
        if (q_i >= q_steps || q_trans < 0.01) break;
        float q_t = q_t0 + (float(q_i) + q_jitter) * q_dt;
        vec3 q_p = q_ro + q_rd * q_t;
        float q_dens = neb_density(q_p, q_evo) * q_mask;
        if (q_dens <= 0.001) continue;
        float q_sigma = q_dens * scatteringDensity * 0.085;
        float q_alpha = 1.0 - exp(-q_sigma * q_dt * 3.2);
        vec3 q_em = mix(q_em1, q_em2, clamp(q_dens * 1.15, 0.0, 1.0));
        if (emissionMode > 0.5 && emissionMode < 1.5 && emissionLayer_connected) {
            vec2 q_euv = vec2(clamp(q_p.x * 0.32 + 0.5, 0.0, 1.0),
                              clamp(0.5 - q_p.y * 0.32, 0.0, 1.0));
            q_em = fx_straight(textureLod(emissionLayer, q_euv, 0.0)).rgb;
        } else if (emissionMode > 1.5) {
            q_em = q_em2;
        }
        vec3 q_light = fx_lin(light1Color.rgb) * light1Intensity * 0.01
                     * exp(-length(q_p - q_l1) * 1.15)
                     + fx_lin(light2Color.rgb) * light2Intensity * 0.01
                     * exp(-length(q_p - q_l2) * 1.15);
        vec3 q_scat = q_em * (0.35 + q_dens * 0.9) + q_light * q_dens * 1.6;
        q_col += q_trans * q_alpha * q_scat;
        q_trans *= exp(-q_sigma * q_dt * 3.2
                       * (0.35 + fx_luma(q_absorb) * 1.6));
        q_col *= mix(vec3(1.0), 0.92 + q_absorb * 1.8, q_alpha * 0.35);
    }
    // generated stars behind the volume
    vec3 q_stars = vec3(0.0);
    if (starsAmount > 0.01) {
        vec2 q_sp = q_luv * vec2(q_aspect, 1.0) * 90.0 / max(starsSize, 0.3);
        vec2 q_cell = floor(q_sp);
        vec2 q_pos = fx_hash2(q_cell + seed * 2.9);
        float q_dist = length(fract(q_sp) - q_pos);
        float q_bright = pow(fx_hash(q_cell + seed + 31.0), 14.0);
        float q_twinkle = 0.75 + 0.25 * sin(aurea.time.x * 2.0
                                            + fx_hash(q_cell) * 40.0);
        q_stars = vec3(0.85, 0.9, 1.0) * q_bright * q_twinkle
                * smoothstep(0.28, 0.0, q_dist) * starsAmount * 0.035;
    }
    vec3 q_rgb = q_col + q_stars * q_trans;
    return fx_out(vec4(max(q_rgb, vec3(0.0)), 1.0));
}
""",
    0.1,
    finish={"glowAmount": 35, "glowThreshold": 45, "grainAmount": 3,
            "vignetteAmount": 22, "finalBlendMode": 3},
    core_scale=0.5,
)

# ================================================================ Potok
# Original: fluid-gradient generator. Noise height field (Fluid/Voronoi/Smoke/
# Worley) colorized by gradient / layer reflection / refraction, with isolines.
add("potok", "Potok", "Generate",
    "Fluid gradient generator: flowing noise colorized by a five-stop "
    "gradient or by layer reflection/refraction, with topographic isolines, "
    "multiply/add layer masking and alpha threshold.",
    [
        E("noiseType", "Noise Type", ["Fluid", "Voronoi", "Smoke", "Worley"], 0),
        F("noiseScale", "Noise Scale", 2.8, 0.2, 20),
        F("noiseContrast", "Noise Contrast (%)", 110, 0, 200),
        F("evolution", "Evolution", 30, -200, 200),
        E("colorizeMode", "Colorize Mode",
          ["Gradient", "Gradient From Layer", "Reflection From Layer",
           "Refraction From Layer"], 0),
        F("linesAmount", "Lines Amount (%)", 45, 0, 100),
        F("noiseBrightness", "Noise Brightness (%)", 0, -100, 100),
        Pt("noiseOffset", "Noise Offset", [0.5, 0.5]),
        B("loopEvolution", "Loop Evolution", True),
        I("complexity", "Complexity", 5, 1, 8),
        L("multiplyLayer", "Multiply Layer"),
        F("multiplyAmount", "Multiply Layer Amount (%)", 100, 0, 100),
        L("addLayer", "Add Layer"),
        F("addAmount", "Add Layer Amount (%)", 100, 0, 100),
        C("color1", "Gradient Color 1", "#0B1B5C"),
        C("color2", "Gradient Color 2", "#1B6FFF"),
        C("color3", "Gradient Color 3", "#00D4C3"),
        C("color4", "Gradient Color 4", "#B6FF2B"),
        C("color5", "Gradient Color 5", "#FFF4D4"),
        F("gradientOffset", "Gradient Offset (%)", 0, -200, 200),
        F("gradientScale", "Gradient Scale (%)", 100, 5, 400),
        B("gradientLoop", "Gradient Loop", True),
        F("gradientRandomize", "Gradient Randomize (%)", 0, 0, 100),
        F("alphaThreshold", "Alpha Threshold (%)", 0, 0, 100),
        I("linesCount", "Lines Count", 16, 1, 80),
        F("linesWidth", "Lines Width (px)", 1.6, 0.2, 12),
        C("linesColor", "Lines Color", "#FFFFFF"),
        E("linesBlendMode", "Lines Blend Mode",
          ["Normal", "Add", "Multiply"], 1),
        F("linesRandomize", "Lines Randomize (%)", 20, 0, 100),
        F("linesAlphaNoise", "Lines Alpha Noise (%)", 25, 0, 100),
        F("seed", "Seed", 6, 0, 999),
    ],
    [
        preset("Ocean Flow",
               noiseScale=2.2, noiseContrast=125, evolution=38, linesAmount=52, color2="#1B8FFF",
               color4="#2BFFD4", complexity=6, gradientScale=115, glowAmount=45, glowRadius=18,
               gradeSaturation=118, grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Lava Stream",
               color1="#1B0B2B", color2="#5C0B2B", color3="#FF2B2B", color4="#FF7A2B", color5="#FFD42B",
               noiseType=2, noiseContrast=130, linesAmount=28, evolution=42, glowAmount=0, glowRadius=42,
               gradeSaturation=82, grainAmount=0, vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Voronoi Cells",
               noiseType=1, linesAmount=62, color1="#0B2B3C", color2="#1B8FFF", color3="#00F5FF",
               color4="#B6FF2B", color5="#FFFFFF", noiseScale=3.4, linesCount=20, glowAmount=65,
               glowRadius=25, gradeSaturation=138, grainAmount=12, vignetteAmount=32, gradeContrast=124,
               seed=175),
        preset("Smoke Ink",
               noiseType=2, color1="#050508", color2="#2B2B3C", color3="#6B6B8F", color4="#C9C9E8",
               color5="#FFFFFF", linesAmount=0, noiseContrast=95, evolution=18, complexity=6, glowAmount=18,
               glowRadius=60, gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84,
               seed=212),
        preset("Worley Foam",
               noiseType=3, linesCount=24, linesAmount=68, noiseScale=3.6, color1="#0B3C5C",
               color3="#7AD4FF", color5="#FFFFFF", evolution=36, glowAmount=80, glowRadius=14,
               gradeSaturation=150, grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Topographic Map",
               linesAmount=95, linesCount=28, linesWidth=1.1, color1="#0B3C2B", color2="#1B8F5C",
               color3="#B6FF2B", color4="#FFD42B", color5="#FF7A2B", noiseContrast=90, glowAmount=28,
               glowRadius=36, gradeSaturation=96, grainAmount=9, vignetteAmount=26, gradeContrast=104,
               seed=286),
        preset("Pastel Fluid",
               color1="#FFE8F4", color2="#FFB6D9", color3="#B6D9FF", color4="#B6FFE8", color5="#FFF4D4",
               noiseContrast=58, linesAmount=22, linesColor="#FF8FB6", evolution=16, noiseScale=2.0,
               glowAmount=55, glowRadius=52, gradeSaturation=162, grainAmount=4, vignetteAmount=6,
               gradeContrast=118, seed=323),
        preset("Neon River",
               color1="#0B0B2B", color2="#7A00FF", color3="#FF00E5", color4="#00F5FF", color5="#FFFFFF",
               noiseContrast=140, linesAmount=58, complexity=6, evolution=48, glowAmount=8, glowRadius=22,
               gradeSaturation=74, grainAmount=18, vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Slow Drift",
               evolution=7, noiseScale=1.5, complexity=6, noiseContrast=92, linesAmount=30, gradientScale=85,
               color3="#2BFF9F", glowAmount=72, glowRadius=68, gradeSaturation=128, grainAmount=7,
               vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Turbulent Rapids",
               evolution=95, noiseScale=4.4, complexity=7, noiseContrast=135, linesAmount=65, linesCount=22,
               gradientScale=140, glowAmount=38, glowRadius=43, gradeSaturation=145, grainAmount=0,
               vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Alpha Cutout",
               alphaThreshold=40, linesAmount=58, noiseContrast=125, color1="#0B1B5C", color3="#FF2B8F",
               color5="#FFD42B", evolution=40, noiseScale=3.2, glowAmount=60, glowRadius=46,
               gradeSaturation=88, grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Golden Fluid",
               color1="#2B1B0B", color2="#8F5C1B", color3="#FFB35C", color4="#FFD42B", color5="#FFF8E8",
               noiseContrast=120, linesAmount=40, linesColor="#FFE3A0", evolution=34, glowAmount=22,
               glowRadius=16, gradeSaturation=155, grainAmount=15, vignetteAmount=42, gradeContrast=136,
               seed=508),
        preset("Random Gradient Bands",
               gradientRandomize=75, gradientScale=230, linesRandomize=75, linesAmount=62, noiseScale=3.4,
               noiseContrast=125, evolution=44, linesCount=20, glowAmount=50, glowRadius=58,
               gradeSaturation=108, grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float potok_height(vec2 q_p, float q_evo) {
    int q_t = int(floor(noiseType + 0.5));
    int q_oct = int(complexity + 0.5);
    float q_h;
    if (q_t == 1) {
        vec2 q_id; vec2 q_w = ir_worley(q_p * 1.5 + q_evo * 0.15, q_id);
        q_h = clamp((q_w.y - q_w.x) * 1.6, 0.0, 1.0);
        q_h = q_h * 0.75 + 0.25 * (0.5 + 0.5 * ir_fbm(q_p + q_evo, q_oct));
    } else if (q_t == 2) {
        vec2 q_warp = vec2(ir_fbm(q_p + q_evo * 0.6, 3),
                           ir_fbm(q_p + vec2(4.7, 2.9) - q_evo * 0.5, 3));
        q_h = 1.0 - abs(ir_fbm(q_p + q_warp * 1.8 + vec2(0.0, -q_evo * 0.8), q_oct));
        q_h = pow(clamp(q_h, 0.0, 1.0), 1.6);
    } else if (q_t == 3) {
        vec2 q_id; vec2 q_w = ir_worley(q_p * 1.8 - q_evo * 0.12, q_id);
        q_h = clamp(1.0 - q_w.x, 0.0, 1.0);
        q_h = q_h * q_h * (3.0 - 2.0 * q_h);
    } else {
        // fluid: curl-advected domain warp, two warp stages
        vec2 q_curl = ir_curl(q_p * 0.8, q_evo * 0.4);
        vec2 q_w1 = q_p + q_curl * 0.32 + vec2(q_evo * 0.14, -q_evo * 0.09);
        vec2 q_warp = vec2(ir_fbm(q_w1, 3),
                           ir_fbm(q_w1 + vec2(5.2, 1.3), 3));
        q_h = 0.5 + 0.5 * ir_fbm(q_w1 + q_warp * 1.7, q_oct);
    }
    q_h = clamp(0.5 + (q_h - 0.5) * noiseContrast * 0.01
                + noiseBrightness * 0.01, 0.0, 1.0);
    return q_h;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_luv = aurea_layer_uv(uv);
    float q_aspect = aurea.layer.xy.x / max(aurea.layer.xy.y, 1.0);
    float q_time = aurea.time.x;
    float q_evo = evolution * 0.02 * (loopEvolution > 0.5
                  ? sin(q_time * 0.45) * 2.2 : q_time * 0.35);
    vec2 q_p = (q_luv - noiseOffset) * vec2(q_aspect, 1.0) * noiseScale
             + seed * 0.43;
    float q_h = potok_height(q_p, q_evo);
    vec2 q_grad = vec2(0.0);
    int q_cmEarly = int(floor(colorizeMode + 0.5));
    if (linesAmount > 0.01 || q_cmEarly == 2 || q_cmEarly == 3) {
        float q_e = 0.012 * noiseScale;
        float q_hx = potok_height(q_p + vec2(q_e, 0.0), q_evo);
        float q_hy = potok_height(q_p + vec2(0.0, q_e), q_evo);
        q_grad = vec2(q_hx - q_h, q_hy - q_h) / max(q_e, 1e-4);
    }
    float q_t = q_h * gradientScale * 0.01 + gradientOffset * 0.01;
    if (gradientRandomize > 0.01) {
        float q_band = floor(q_t * 9.0);
        q_t += (fx_hash(vec2(q_band, seed)) - 0.5) * gradientRandomize * 0.006;
    }
    q_t = gradientLoop > 0.5 ? fract(q_t) : clamp(q_t, 0.0, 1.0);
    int q_cm = int(floor(colorizeMode + 0.5));
    vec3 q_col;
    if (q_cm == 1 && multiplyLayer_connected) {
        q_col = fx_straight(textureLod(multiplyLayer, vec2(q_t, 0.5), 0.0)).rgb;
    } else if (q_cm == 2 && multiplyLayer_connected) {
        vec2 q_refl = clamp(q_luv + q_grad * 0.055, 0.0, 1.0);
        q_col = fx_straight(textureLod(multiplyLayer,
                                       aurea_uv_from_layer(q_refl), 0.0)).rgb;
        q_col *= 0.75 + q_h * 0.6;
    } else if (q_cm == 3 && multiplyLayer_connected) {
        vec2 q_refr = clamp(q_luv - q_grad * 0.035, 0.0, 1.0);
        q_col = fx_straight(textureLod(multiplyLayer,
                                       aurea_uv_from_layer(q_refr), 0.0)).rgb;
    } else {
        q_col = ir_grad5(q_t, fx_lin(color1.rgb), fx_lin(color2.rgb),
                         fx_lin(color3.rgb), fx_lin(color4.rgb),
                         fx_lin(color5.rgb), 1.0, 0.0);
    }
    float q_alpha = 1.0;
    if (multiplyLayer_connected && q_cm == 0) {
        vec4 q_m = fx_straight(textureLod(multiplyLayer, uv, 0.0));
        q_col = mix(q_col, q_col * q_m.rgb * 2.2, multiplyAmount * 0.01);
        q_alpha *= mix(1.0, q_m.a, multiplyAmount * 0.01);
    }
    if (addLayer_connected) {
        vec4 q_a = fx_straight(textureLod(addLayer, uv, 0.0));
        q_col += q_a.rgb * q_a.a * addAmount * 0.01;
    }
    // isolines over the height field, width corrected by gradient magnitude
    if (linesAmount > 0.01) {
        float q_lines = q_h * float(linesCount);
        if (linesRandomize > 0.01)
            q_lines += ir_fbm(q_p * 2.2 + seed, 3) * linesRandomize * 0.012;
        float q_frac = abs(fract(q_lines) - 0.5);
        float q_gradMag = max(length(q_grad), 0.05);
        float q_widthH = linesWidth * 0.5 / max(aurea.layer.xy.y, 1.0)
                       * noiseScale * q_gradMag * float(linesCount);
        float q_line = smoothstep(0.5, 0.5 - max(q_widthH, 0.012), q_frac);
        float q_noiseA = 1.0 - linesAlphaNoise * 0.01
                       * (0.5 + 0.5 * ir_fbm(q_p * 5.0 - q_evo, 3));
        float q_la = q_line * linesAmount * 0.01 * clamp(q_noiseA, 0.0, 1.0);
        vec3 q_lc = fx_lin(linesColor.rgb);
        int q_lb = int(floor(linesBlendMode + 0.5));
        if (q_lb == 1) q_col += q_lc * q_la * 1.6;
        else if (q_lb == 2) q_col = mix(q_col, q_col * q_lc * 2.0, q_la);
        else q_col = mix(q_col, q_lc, q_la);
    }
    if (alphaThreshold > 0.01)
        q_alpha *= smoothstep(alphaThreshold * 0.01 - 0.04,
                              alphaThreshold * 0.01 + 0.04, q_h);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""",
    0.1,
    finish={"glowAmount": 15, "grainAmount": 2},
)

# ================================================================ RekaGrid
# Original: parametric shape instances on a grid; nearly every instance
# parameter follows Value + Noise + Layer. Rebuilt with SDF shape instances.
add("reka-grid", "RekaGrid", "Generate",
    "Parametric shape-instance grid: polygon, star and rounded shapes on "
    "regular or hexagonal grids, with per-instance radius, rotation, offset, "
    "color and alpha driven by value plus noise plus layer.",
    [
        I("columns", "Grid Columns", 10, 1, 80),
        I("rows", "Grid Rows", 7, 1, 80),
        I("shapePoints", "Shape Points", 6, 3, 24),
        F("radiusValue", "Radius Value (px)", 42, 0, 200),
        E("gridType", "Grid Type", ["Regular", "Hexagonal"], 0),
        C("color1", "Color 1", "#2B8FFF"),
        F("gridWidth", "Grid Width (%)", 92, 5, 300),
        F("gridHeight", "Grid Height (%)", 92, 5, 300),
        Pt("gridCenter", "Grid Centre", [0.5, 0.5]),
        F("middleOffset", "Middle Offset - Star (%)", 0, 0, 95),
        F("shelfLength", "Shelf Length (%)", 0, 0, 100),
        F("rounding", "Rounding (%)", 18, 0, 100),
        E("shapeMode", "Shape Mode", ["Fill", "Stroke"], 0),
        F("strokeWidth", "Stroke Width (px)", 4.0, 0.2, 40),
        F("radiusNoise", "Radius Noise (px)", 12, -200, 200),
        F("radiusLayerFactor", "Radius Layer Factor (%)", 35, -200, 200),
        A("rotationValue", "Rotation Value", 0),
        F("rotationNoise", "Rotation Noise (deg)", 35, -360, 360),
        F("offsetXValue", "Offset X Value (px)", 0, -200, 200),
        F("offsetXNoise", "Offset X Noise (px)", 8, -200, 200),
        F("offsetYValue", "Offset Y Value (px)", 0, -200, 200),
        F("offsetYNoise", "Offset Y Noise (px)", 8, -200, 200),
        C("color2", "Color 2", "#FF2B8F"),
        F("colorNoise", "Color Noise (%)", 75, 0, 100),
        F("alphaValue", "Alpha Value (%)", 95, 0, 100),
        F("alphaNoise", "Alpha Noise (%)", 18, -100, 100),
        F("visibilityNoise", "Visibility Noise (%)", 12, 0, 100),
        F("noiseScale", "Noise Scale", 2.8, 0.2, 20),
        F("noiseEvolution", "Noise Evolution", 10, -200, 200),
        F("texturedAmount", "Textured Shapes (%)", 0, 0, 100),
        L("textureLayer", "Texture Layer"),
        F("seed", "Seed", 8, 0, 999),
    ],
    [
        preset("Hexagon Field",
               shapePoints=6, columns=12, rows=8, radiusValue=36, color1="#1B6FFF", color2="#00D4C3",
               rotationNoise=18, noiseScale=3.4, glowAmount=45, glowRadius=18, gradeSaturation=118,
               grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Star Grid",
               shapePoints=5, middleOffset=58, color1="#FFD42B", color2="#FF7A2B", radiusValue=48, columns=9,
               rows=6, rotationNoise=55, glowAmount=0, glowRadius=42, gradeSaturation=82, grainAmount=0,
               vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Triangle Tessellation",
               shapePoints=3, columns=18, rows=12, rounding=5, radiusValue=30, color1="#2BFF9F",
               color2="#1B8FFF", rotationNoise=12, glowAmount=65, glowRadius=25, gradeSaturation=138,
               grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Circle Dots",
               shapePoints=24, rounding=100, radiusValue=20, color1="#00D4FF", color2="#7A2BFF", columns=16,
               rows=11, radiusNoise=7, alphaNoise=28, glowAmount=18, glowRadius=60, gradeSaturation=68,
               grainAmount=5, vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Stroke Outlines",
               shapeMode=1, strokeWidth=4.5, radiusValue=38, color1="#FFFFFF", color2="#00F5FF", columns=11,
               rows=7, rotationNoise=22, alphaValue=88, glowAmount=80, glowRadius=14, gradeSaturation=150,
               grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Hex Packing",
               gridType=1, shapePoints=6, columns=15, rows=11, radiusValue=32, rounding=10, color1="#FFB35C",
               color2="#FF2B8F", rotationNoise=8, glowAmount=28, glowRadius=36, gradeSaturation=96,
               grainAmount=9, vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Random Confetti",
               rotationNoise=175, offsetXNoise=24, offsetYNoise=24, radiusNoise=17, colorNoise=100,
               shapePoints=4, radiusValue=30, columns=13, rows=9, glowAmount=55, glowRadius=52,
               gradeSaturation=162, grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Layer Sized",
               radiusLayerFactor=145, radiusValue=9, radiusNoise=2, colorNoise=22, columns=14, rows=10,
               shapePoints=12, rounding=70, glowAmount=8, glowRadius=22, gradeSaturation=74, grainAmount=18,
               vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Shelf Diamonds",
               shapePoints=4, shelfLength=68, rotationValue=45, radiusValue=44, columns=10, rows=7,
               color1="#B6FF2B", color2="#00D4C3", rotationNoise=10, glowAmount=72, glowRadius=68,
               gradeSaturation=128, grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Dense Micro Grid",
               columns=36, rows=25, radiusValue=12, radiusNoise=4, shapePoints=6, rotationNoise=60,
               colorNoise=90, noiseScale=4.5, glowAmount=38, glowRadius=43, gradeSaturation=145,
               grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Sparse Posters",
               columns=5, rows=4, radiusValue=72, shapePoints=8, middleOffset=28, color1="#FF2B8F",
               color2="#FFD42B", rotationNoise=20, alphaValue=85, glowAmount=60, glowRadius=46,
               gradeSaturation=88, grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Evolving Noise",
               noiseEvolution=75, rotationNoise=95, radiusNoise=18, noiseScale=3.8, columns=12, rows=8,
               radiusValue=38, colorNoise=92, glowAmount=22, glowRadius=16, gradeSaturation=155,
               grainAmount=15, vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Fading Alpha Field",
               alphaValue=62, alphaNoise=58, visibilityNoise=38, columns=14, rows=10, radiusValue=34,
               shapePoints=7, color1="#7AD4FF", color2="#FFB6E8", glowAmount=50, glowRadius=58,
               gradeSaturation=108, grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
float reka_shape_sdf(vec2 q_p, float q_radius) {
    float q_n = float(shapePoints);
    float q_ang = atan(q_p.y, q_p.x);
    float q_sector = 6.2831853 / q_n;
    float q_a = mod(q_ang, q_sector) - q_sector * 0.5;
    // star: radius dips at sector edges by middle offset
    float q_edge = abs(q_a) / (q_sector * 0.5);
    float q_r = q_radius * (1.0 - middleOffset * 0.01 * pow(q_edge, 1.6));
    // shelf: flatten the outer part of each edge
    q_r *= 1.0 - shelfLength * 0.0035 * smoothstep(0.55, 1.0, q_edge);
    vec2 q_local = vec2(cos(q_a), sin(q_a)) * length(q_p);
    float q_apothem = q_r * cos(q_sector * 0.5);
    float q_d = q_local.x - q_apothem;
    float q_round = rounding * 0.01 * q_radius * 0.55;
    return q_d - q_round * 0.35 + q_round * 0.35 * q_edge * q_edge;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_center = fx_px(gridCenter);
    vec2 q_gridPx = aurea.layer.xy * vec2(gridWidth, gridHeight) * 0.01;
    vec2 q_cell = q_gridPx / vec2(float(columns), float(rows));
    vec2 q_origin = q_center - q_gridPx * 0.5;
    vec2 q_gp = (q_px - q_origin) / q_cell;
    vec2 q_baseCell = floor(q_gp);
    float q_evo = aurea.time.x * noiseEvolution * 0.02;
    vec4 q_acc = vec4(0.0);
    for (int q_j = -1; q_j <= 1; ++q_j)
    for (int q_i = -1; q_i <= 1; ++q_i) {
        vec2 q_cid = q_baseCell + vec2(float(q_i), float(q_j));
        if (q_cid.x < 0.0 || q_cid.y < 0.0
            || q_cid.x >= float(columns) || q_cid.y >= float(rows)) continue;
        vec2 q_instUv = (q_cid + 0.5) / vec2(float(columns), float(rows));
        vec2 q_noiseP = q_instUv * noiseScale + seed * 0.31;
        float q_n1 = ir_fbm(q_noiseP + q_evo, 3);
        float q_n2 = ir_fbm(q_noiseP + vec2(9.2, 3.7) - q_evo, 3);
        float q_n3 = ir_fbm(q_noiseP + vec2(4.1, 12.9) + q_evo * 0.6, 3);
        float q_hash = fx_hash(q_cid + seed * 1.53);
        if (q_hash < visibilityNoise * 0.01 * (0.5 + 0.5 * q_n3)) continue;
        vec2 q_instPx = q_origin + (q_cid + 0.5) * q_cell;
        if (gridType > 0.5 && mod(q_cid.y, 2.0) > 0.5)
            q_instPx.x += q_cell.x * 0.5;
        vec4 q_layerCol = fx_straight(fx_src(aurea_px_to_uv(q_instPx)));
        float q_layerLuma = clamp(fx_luma(q_layerCol.rgb) * q_layerCol.a, 0.0, 1.0);
        q_instPx += vec2(offsetXValue + q_n2 * offsetXNoise,
                         offsetYValue + q_n3 * offsetYNoise);
        float q_radius = max(radiusValue + q_n1 * radiusNoise
                             + (q_layerLuma - 0.5) * radiusLayerFactor * 0.55, 0.5);
        float q_rot = rotationValue + radians(q_n2 * rotationNoise);
        vec2 q_d = q_px - q_instPx;
        float q_ca = cos(-q_rot); float q_sa = sin(-q_rot);
        vec2 q_local = mat2(q_ca, q_sa, -q_sa, q_ca) * q_d;
        float q_sdf = reka_shape_sdf(q_local, q_radius);
        float q_aa = 1.2;
        float q_cover;
        if (shapeMode > 0.5)
            q_cover = smoothstep(strokeWidth * 0.5 + q_aa,
                                 strokeWidth * 0.5 - q_aa, abs(q_sdf));
        else
            q_cover = smoothstep(q_aa, -q_aa, q_sdf);
        if (q_cover <= 0.001) continue;
        float q_colorT = clamp(0.5 + q_n1 * colorNoise * 0.01
                               + (q_layerLuma - 0.5) * 0.6, 0.0, 1.0);
        vec3 q_col = ir_mix_col(fx_lin(color1.rgb), fx_lin(color2.rgb),
                                q_colorT, 1.0, 0.0);
        if (texturedAmount > 0.01 && textureLayer_connected) {
            vec2 q_tuv = q_local / max(q_radius * 2.0, 1.0) + 0.5;
            vec4 q_tex = fx_straight(textureLod(textureLayer, q_tuv, 0.0));
            q_col = mix(q_col, q_tex.rgb, texturedAmount * 0.01);
        }
        float q_alpha = clamp(alphaValue * 0.01 + q_n3 * alphaNoise * 0.01,
                              0.0, 1.0) * q_cover;
        q_acc.rgb += q_col * q_alpha * (1.0 - q_acc.a);
        q_acc.a += q_alpha * (1.0 - q_acc.a);
    }
    vec4 q_src = fx_src(uv);
    vec4 q_res = q_acc + q_src * (1.0 - q_acc.a);
    q_res.a = clamp(q_acc.a + q_src.a * (1.0 - q_acc.a), 0.0, 1.0);
    return q_res;
}
""",
    0.25,
    finish={"glowAmount": 10, "grainAmount": 2},
)


# ================================================================ Stretch
# Original: stretch pixels along curved paths made with two masks, Along or
# Across, with stretch ramp, animated noise distortion, strip randomisation,
# seamless loop flow, opacity ramps and mesh wireframe preview.
add("stretch", "Stretch", "Distort",
    "Stretches pixels along curved two-mask paths, along or across the masks, "
    "with stretch and opacity ramps, animated noise, random strips, seamless "
    "loop flow and mesh wireframe preview. Masks are bezier paths.",
    [
        E("stretchMode", "Stretch Mode", ["Along Masks", "Across Masks"], 0),
        F("stretchAmount", "Stretch Amount (%)", 85, 0, 100),
        F("edgeFeather", "Band Edge Feather (%)", 35, 0, 100),
        F("noiseAmount", "Noise Distortion (%)", 40, 0, 100),
        F("stripsRandom", "Strips Random Factor (%)", 35, 0, 100),
        B("loopFlow", "Seamless Loop Flow", False),
        Pt("mask1Point1", "Mask 1 Point 1", [0.08, 0.34]),
        Pt("mask1Point2", "Mask 1 Point 2", [0.36, 0.20]),
        Pt("mask1Point3", "Mask 1 Point 3", [0.64, 0.42]),
        Pt("mask1Point4", "Mask 1 Point 4", [0.94, 0.28]),
        Pt("mask2Point1", "Mask 2 Point 1", [0.08, 0.74]),
        Pt("mask2Point2", "Mask 2 Point 2", [0.36, 0.60]),
        Pt("mask2Point3", "Mask 2 Point 3", [0.64, 0.82]),
        Pt("mask2Point4", "Mask 2 Point 4", [0.94, 0.68]),
        Cv("stretchRamp", "Stretch Ramp"),
        F("stretchRampAmount", "Stretch Ramp Amount (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale", 3.2, 0.2, 20),
        F("noiseOffsetSpeed", "Noise Offset Speed", 30, -200, 200),
        F("loopDuration", "Loop Duration (s)", 3.0, 0.2, 30),
        F("opacityRampAmount", "Opacity Ramp Amount (%)", 0, 0, 100),
        F("opacityStart", "Opacity Start (%)", 100, 0, 100),
        F("opacityEnd", "Opacity End (%)", 20, 0, 100),
        B("wireframePreview", "Mesh Wireframe Preview", False),
        I("baseMeshPoints", "Base Mesh Points", 22, 2, 64),
        F("seed", "Seed", 12, 0, 999),
    ],
    [
        preset("Classic Smear",
               stretchAmount=92, noiseAmount=28, stripsRandom=22, edgeFeather=28, baseMeshPoints=18,
               noiseScale=2.6, glowAmount=45, glowRadius=18, gradeSaturation=118, grainAmount=6,
               vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Across Stretch",
               stretchMode=1, stretchAmount=88, noiseAmount=32, stripsRandom=40, edgeFeather=42,
               baseMeshPoints=26, glowAmount=13, glowRadius=42, gradeSaturation=82, grainAmount=0,
               vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Gentle Pull",
               stretchAmount=48, noiseAmount=16, stripsRandom=12, edgeFeather=62, noiseOffsetSpeed=14,
               baseMeshPoints=16, glowAmount=65, glowRadius=25, gradeSaturation=138, grainAmount=12,
               vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Total Melt",
               stretchAmount=98, noiseAmount=72, noiseScale=1.8, stripsRandom=68, edgeFeather=55,
               noiseOffsetSpeed=55, glowAmount=18, glowRadius=60, gradeSaturation=68, grainAmount=5,
               vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Looping Flow",
               loopFlow=True, loopDuration=2.5, stretchAmount=90, noiseAmount=45, stripsRandom=35,
               edgeFeather=38, glowAmount=80, glowRadius=14, gradeSaturation=150, grainAmount=16,
               vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Wireframe Mesh",
               wireframePreview=True, baseMeshPoints=28, stretchAmount=72, noiseAmount=22, stripsRandom=18,
               edgeFeather=25, glowAmount=28, glowRadius=36, gradeSaturation=96, grainAmount=9,
               vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Fading Streaks",
               opacityRampAmount=100, opacityStart=98, opacityEnd=0, stretchAmount=94, noiseAmount=48,
               stripsRandom=48, edgeFeather=48, glowAmount=55, glowRadius=52, gradeSaturation=162,
               grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Random Strips",
               stripsRandom=95, stretchAmount=84, noiseAmount=52, baseMeshPoints=34, edgeFeather=30,
               noiseScale=4.5, glowAmount=8, glowRadius=22, gradeSaturation=74, grainAmount=18,
               vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Vertical Curtain",
               mask1Point1=[0.32, 0.04], mask1Point2=[0.22, 0.36], mask1Point3=[0.42, 0.64],
               mask1Point4=[0.3, 0.96], mask2Point1=[0.74, 0.04], mask2Point2=[0.62, 0.36],
               mask2Point3=[0.82, 0.64], mask2Point4=[0.7, 0.96], stretchAmount=90, noiseAmount=42,
               glowAmount=72, glowRadius=68, gradeSaturation=128, grainAmount=7, vignetteAmount=22,
               gradeContrast=128, seed=397),
        preset("Animated Noise",
               noiseOffsetSpeed=92, noiseAmount=68, noiseScale=2.4, stretchAmount=88, stripsRandom=44,
               edgeFeather=52, glowAmount=38, glowRadius=43, gradeSaturation=145, grainAmount=0,
               vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Fine Mesh",
               baseMeshPoints=52, wireframePreview=True, stretchAmount=64, noiseAmount=30, stripsRandom=26,
               edgeFeather=22, glowAmount=60, glowRadius=46, gradeSaturation=88, grainAmount=11,
               vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Hard Edge Stretch",
               noiseAmount=0, stripsRandom=0, stretchAmount=95, edgeFeather=4, baseMeshPoints=14,
               noiseOffsetSpeed=0, glowAmount=22, glowRadius=16, gradeSaturation=155, grainAmount=15,
               vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Soft Dream Stretch",
               stretchAmount=68, noiseAmount=58, noiseScale=1.4, edgeFeather=75, stripsRandom=20,
               noiseOffsetSpeed=18, glowAmount=50, glowRadius=58, gradeSaturation=108, grainAmount=8,
               vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_a1 = fx_px(mask1Point1); vec2 q_a2 = fx_px(mask1Point2);
    vec2 q_a3 = fx_px(mask1Point3); vec2 q_a4 = fx_px(mask1Point4);
    vec2 q_b1 = fx_px(mask2Point1); vec2 q_b2 = fx_px(mask2Point2);
    vec2 q_b3 = fx_px(mask2Point3); vec2 q_b4 = fx_px(mask2Point4);
    vec4 q_cp = ir_closest_bez(q_px, q_a1, q_a2, q_a3, q_a4, 24);
    float q_u = q_cp.x;
    vec2 q_pA = ir_bez(q_a1, q_a2, q_a3, q_a4, q_u);
    vec2 q_pB = ir_bez(q_b1, q_b2, q_b3, q_b4, q_u);
    vec2 q_across = q_pB - q_pA;
    float q_v = dot(q_px - q_pA, q_across) / max(dot(q_across, q_across), 1.0);
    float q_feather = 0.01 + edgeFeather * 0.0012;
    float q_band = smoothstep(-q_feather, q_feather, q_v)
                 * smoothstep(1.0 + q_feather, 1.0 - q_feather, q_v);
    float q_ramp = stretchRampAmount > 0.01
        ? mix(1.0, clamp(stretchRamp(q_u), 0.0, 1.5), stretchRampAmount * 0.01)
        : 1.0;
    float q_amt = stretchAmount * 0.01 * q_ramp;
    float q_su = q_u;
    float q_sv = q_v;
    if (stretchMode < 0.5) {
        // along: centre line of the band is stretched across the band
        q_sv = 0.5 + (q_v - 0.5) * (1.0 - q_amt);
    } else {
        q_su = 0.5 + (q_u - 0.5) * (1.0 - q_amt);
    }
    // strips randomisation: per-strip source offset
    float q_strip = floor(q_u * float(baseMeshPoints) * 2.0);
    q_sv += (fx_hash(vec2(q_strip, seed)) - 0.5) * stripsRandom * 0.0012;
    q_su += (fx_hash(vec2(q_strip, seed + 4.0)) - 0.5) * stripsRandom * 0.0006;
    // animated noise distortion of the source coordinates
    float q_t = aurea.time.x * noiseOffsetSpeed * 0.02;
    vec2 q_np = vec2(q_u, q_v) * noiseScale + seed * 0.37;
    q_su += ir_fbm(q_np + q_t, 4) * noiseAmount * 0.0011;
    q_sv += ir_fbm(q_np + vec2(6.3, 2.1) - q_t, 4) * noiseAmount * 0.0016;
    if (loopFlow > 0.5) {
        float q_phase = fract(aurea.time.x / max(loopDuration, 0.05));
        float q_w = abs(q_phase - 0.5) * 2.0;
        vec2 q_srcA = vec2(fract(q_su + q_phase * 0.5), q_sv);
        vec2 q_srcB = vec2(fract(q_su + q_phase * 0.5 + 0.5), q_sv);
        vec2 q_pA1 = ir_bez(q_a1, q_a2, q_a3, q_a4, q_srcA.x);
        vec2 q_pB1 = ir_bez(q_b1, q_b2, q_b3, q_b4, q_srcA.x);
        vec2 q_pA2 = ir_bez(q_a1, q_a2, q_a3, q_a4, q_srcB.x);
        vec2 q_pB2 = ir_bez(q_b1, q_b2, q_b3, q_b4, q_srcB.x);
        vec4 q_c1 = fx_src(aurea_px_to_uv(mix(q_pA1, q_pB1, q_srcA.y)));
        vec4 q_c2 = fx_src(aurea_px_to_uv(mix(q_pA2, q_pB2, q_srcB.y)));
        vec4 q_flow = mix(q_c1, q_c2, q_w * q_w * (3.0 - 2.0 * q_w));
        vec4 q_src = fx_src(uv);
        return mix(q_src, q_flow, q_band);
    }
    vec2 q_spA = ir_bez(q_a1, q_a2, q_a3, q_a4, clamp(q_su, 0.0, 1.0));
    vec2 q_spB = ir_bez(q_b1, q_b2, q_b3, q_b4, clamp(q_su, 0.0, 1.0));
    vec2 q_srcPx = mix(q_spA, q_spB, q_sv);
    vec4 q_stretched = fx_src(aurea_px_to_uv(q_srcPx));
    vec4 q_src = fx_src(uv);
    float q_op = mix(1.0, mix(opacityStart, opacityEnd, q_u) * 0.01,
                     opacityRampAmount * 0.01);
    vec4 q_res = mix(q_src, q_stretched, clamp(q_band * q_op, 0.0, 1.0));
    if (wireframePreview > 0.5) {
        vec2 q_mesh = vec2(q_u, q_v) * float(baseMeshPoints);
        vec2 q_line = abs(fract(q_mesh) - 0.5);
        float q_wire = smoothstep(0.46, 0.5, max(q_line.x, q_line.y));
        q_res = mix(q_res, vec4(0.0, 0.9, 1.0, 1.0), q_wire * q_band * 0.85);
    }
    return q_res;
}
""",
    0.3,
    finish={"glowAmount": 0, "grainAmount": 2},
)

# ================================================================ Volna
# Original: advanced stroke plugin. One/two masks blended into multiple
# parallel gradient strokes with thickness/opacity ramps, perlin/sine
# distortion, lines or points, parametric arrows, cross-lines gradient, trim.
add("volna", "Volna", "Generate",
    "Advanced stroke generator: two mask paths blend into multiple parallel "
    "gradient strokes with thickness and opacity ramps, noise distortion, "
    "points mode, arrowheads, cross-lines gradient and trim animation.",
    [
        I("strokeCount", "Stroke Count", 11, 1, 40),
        F("thickness", "Thickness (px)", 8.0, 0.2, 80),
        F("strokeSpacing", "Stroke Spacing (px)", 15, 1, 120),
        F("strokeOpacity", "Stroke Opacity (%)", 95, 0, 100),
        F("maskBlend", "Mask Blend (%)", 50, 0, 100),
        E("strokeMode", "Stroke Mode", ["Lines", "Points"], 0),
        Pt("mask1Point1", "Mask 1 Point 1", [0.07, 0.72]),
        Pt("mask1Point2", "Mask 1 Point 2", [0.34, 0.24]),
        Pt("mask1Point3", "Mask 1 Point 3", [0.66, 0.80]),
        Pt("mask1Point4", "Mask 1 Point 4", [0.93, 0.34]),
        Pt("mask2Point1", "Mask 2 Point 1", [0.07, 0.86]),
        Pt("mask2Point2", "Mask 2 Point 2", [0.34, 0.40]),
        Pt("mask2Point3", "Mask 2 Point 3", [0.66, 0.94]),
        Pt("mask2Point4", "Mask 2 Point 4", [0.93, 0.50]),
        Cv("thicknessRamp", "Thickness Ramp"),
        F("thicknessRampAmount", "Thickness Ramp Amount (%)", 40, 0, 100),
        Cv("opacityRamp", "Opacity Ramp"),
        F("opacityRampAmount", "Opacity Ramp Amount (%)", 25, 0, 100),
        C("color1", "Gradient Color 1", "#2B1BFF"),
        C("color2", "Gradient Color 2", "#FF2B8F"),
        C("color3", "Gradient Color 3", "#FF7A2B"),
        C("color4", "Gradient Color 4", "#FFD42B"),
        F("gradientOffset", "Gradient Offset (%)", 0, -200, 200),
        B("gradientLoop", "Gradient Loop", True),
        E("interpolation", "Interpolation", ["RGB", "OKLab", "HCL"], 1),
        E("distortionType", "Distortion Type", ["Perlin", "Sine"], 0),
        F("distortionAmount", "Distortion Amount (px)", 16, 0, 200),
        F("arrowSize", "Arrow Size (px)", 0, 0, 120),
        F("crossLinesAmount", "Cross-Lines Gradient (%)", 40, 0, 100),
        F("trimEnd", "Trim End (%)", 100, 0, 100),
        F("trimOffset", "Trim Offset (%)", 0, -100, 100),
        F("feather", "Feather (px)", 1.2, 0, 30),
        F("seed", "Seed", 15, 0, 999),
    ],
    [
        preset("Gradient Waves",
               strokeCount=13, thickness=7, strokeSpacing=17, distortionAmount=22, crossLinesAmount=52,
               color2="#FF00E5", maskBlend=62, glowAmount=45, glowRadius=18, gradeSaturation=118,
               grainAmount=6, vignetteAmount=18, gradeContrast=112, seed=101),
        preset("Single Bold Stroke",
               strokeCount=1, thickness=20, strokeSpacing=24, distortionAmount=8, crossLinesAmount=0,
               strokeOpacity=100, feather=0.8, glowAmount=0, glowRadius=42, gradeSaturation=82,
               grainAmount=0, vignetteAmount=13, gradeContrast=92, seed=138),
        preset("Fine Hairlines",
               strokeCount=26, strokeSpacing=7, thickness=2.4, distortionAmount=20, crossLinesAmount=65,
               strokeOpacity=88, feather=0.6, glowAmount=65, glowRadius=25, gradeSaturation=138,
               grainAmount=12, vignetteAmount=32, gradeContrast=124, seed=175),
        preset("Dotted Trail",
               strokeMode=1, strokeCount=6, strokeSpacing=20, thickness=8.5, distortionAmount=10,
               crossLinesAmount=25, color1="#00D4FF", color4="#2BFF9F", glowAmount=18, glowRadius=60,
               gradeSaturation=68, grainAmount=5, vignetteAmount=48, gradeContrast=84, seed=212),
        preset("Arrow Flow",
               arrowSize=48, strokeCount=4, thickness=8, strokeSpacing=26, distortionAmount=6,
               crossLinesAmount=15, color1="#FFD42B", color4="#FF2B2B", glowAmount=80, glowRadius=14,
               gradeSaturation=150, grainAmount=16, vignetteAmount=12, gradeContrast=132, seed=249),
        preset("Trimmed Segment",
               trimEnd=52, trimOffset=22, strokeCount=8, thickness=9, strokeSpacing=18, distortionAmount=12,
               crossLinesAmount=70, glowAmount=28, glowRadius=36, gradeSaturation=96, grainAmount=9,
               vignetteAmount=26, gradeContrast=104, seed=286),
        preset("Sine Ripple",
               distortionType=1, distortionAmount=34, strokeCount=13, thickness=6.5, strokeSpacing=16,
               crossLinesAmount=55, color2="#00F5FF", glowAmount=55, glowRadius=52, gradeSaturation=162,
               grainAmount=4, vignetteAmount=6, gradeContrast=118, seed=323),
        preset("Wild Perlin",
               distortionAmount=62, strokeCount=14, thickness=6, strokeSpacing=14, crossLinesAmount=48,
               maskBlend=35, feather=2.0, glowAmount=8, glowRadius=22, gradeSaturation=74, grainAmount=18,
               vignetteAmount=52, gradeContrast=88, seed=360),
        preset("Cross Gradient",
               crossLinesAmount=100, strokeCount=16, strokeSpacing=12, thickness=7, distortionAmount=10,
               color1="#0B3CFF", color4="#B6FF2B", glowAmount=72, glowRadius=68, gradeSaturation=128,
               grainAmount=7, vignetteAmount=22, gradeContrast=128, seed=397),
        preset("Neon Tubes",
               color1="#00F5FF", color2="#7A00FF", color3="#FF00E5", color4="#00F5FF", thickness=7.5,
               strokeCount=9, strokeSpacing=19, distortionAmount=12, glowAmount=38, glowRadius=43,
               gradeSaturation=145, grainAmount=0, vignetteAmount=38, gradeContrast=116, seed=434),
        preset("Golden Lines",
               color1="#8F5C1B", color2="#FFB35C", color3="#FFD42B", color4="#FFF4D4", strokeCount=8,
               thickness=6.5, strokeSpacing=18, distortionAmount=10, glowAmount=60, glowRadius=46,
               gradeSaturation=88, grainAmount=11, vignetteAmount=14, gradeContrast=96, seed=471),
        preset("Mask Blend Morph",
               maskBlend=88, strokeCount=13, distortionAmount=7, thickness=7, strokeSpacing=16,
               crossLinesAmount=62, color3="#2BFF9F", glowAmount=22, glowRadius=16, gradeSaturation=155,
               grainAmount=15, vignetteAmount=42, gradeContrast=136, seed=508),
        preset("Soft Feather Strokes",
               feather=10, thickness=12, strokeCount=7, opacityRampAmount=75, strokeOpacity=78,
               strokeSpacing=22, distortionAmount=18, glowAmount=50, glowRadius=58, gradeSaturation=108,
               grainAmount=8, vignetteAmount=28, gradeContrast=108, seed=545),
    ],
    r"""
vec3 volna_grad(float q_t) {
    q_t = clamp(q_t, 0.0, 1.0) * 3.0;
    if (q_t < 1.0) return ir_mix_col(fx_lin(color1.rgb), fx_lin(color2.rgb),
                                     q_t, interpolation, 0.0);
    if (q_t < 2.0) return ir_mix_col(fx_lin(color2.rgb), fx_lin(color3.rgb),
                                     q_t - 1.0, interpolation, 0.0);
    return ir_mix_col(fx_lin(color3.rgb), fx_lin(color4.rgb),
                      q_t - 2.0, interpolation, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_bl = maskBlend * 0.01;
    vec2 q_p1 = mix(fx_px(mask1Point1), fx_px(mask2Point1), q_bl);
    vec2 q_p2 = mix(fx_px(mask1Point2), fx_px(mask2Point2), q_bl);
    vec2 q_p3 = mix(fx_px(mask1Point3), fx_px(mask2Point3), q_bl);
    vec2 q_p4 = mix(fx_px(mask1Point4), fx_px(mask2Point4), q_bl);
    vec4 q_cp = ir_closest_bez(q_px, q_p1, q_p2, q_p3, q_p4, 32);
    float q_u = q_cp.x;
    float q_d = q_cp.y;
    // distortion displaces the stroke bundle sideways
    if (distortionAmount > 0.01) {
        if (distortionType < 0.5)
            q_d += ir_fbm(vec2(q_u * 6.0, seed * 0.31)
                          + aurea.time.x * 0.12, 4) * distortionAmount;
        else
            q_d += sin(q_u * 42.0 - aurea.time.x * 2.4) * distortionAmount * 0.55;
    }
    float q_count = float(strokeCount);
    float q_k = clamp(round(q_d / max(strokeSpacing, 0.5)),
                      -floor(q_count * 0.5), ceil(q_count * 0.5) - 1.0);
    float q_lineDist = abs(q_d - q_k * strokeSpacing);
    float q_kNorm = q_count > 1.0
        ? (q_k + floor(q_count * 0.5)) / (q_count - 1.0) : 0.5;
    float q_thickProfile = mix(1.0,
        0.25 + clamp(thicknessRamp(q_u), 0.0, 1.5) * 1.1,
        thicknessRampAmount * 0.01);
    q_thickProfile *= sin(clamp(q_u, 0.0, 1.0) * 3.14159265) * 0.55 + 0.45;
    float q_half = thickness * 0.5 * q_thickProfile;
    // parametric arrowheads widen the bundle near both ends
    if (arrowSize > 0.01) {
        float q_arrowZone = arrowSize / max(aurea.layer.xy.x, 1.0) * 1.6;
        float q_head = max(smoothstep(q_arrowZone, 0.0, q_u),
                           smoothstep(1.0 - q_arrowZone, 1.0, q_u));
        q_half += arrowSize * 0.32 * q_head * (1.0 - abs(q_kNorm - 0.5) * 1.4);
    }
    float q_aa = 1.0 + feather;
    float q_cover = smoothstep(q_half + q_aa, max(q_half - q_aa, 0.0), q_lineDist);
    if (strokeMode > 0.5) {
        float q_dotPhase = fract(q_u * aurea.layer.xy.x
                                 / max(strokeSpacing * 2.2, 4.0)
                                 + q_k * 0.37);
        q_cover *= smoothstep(0.42, 0.30, abs(q_dotPhase - 0.5));
    }
    // trim window along the path
    float q_trimU = fract(q_u - trimOffset * 0.01);
    q_cover *= smoothstep(trimEnd * 0.01 + 0.004, trimEnd * 0.01 - 0.004, q_trimU);
    float q_opProfile = mix(1.0,
        0.2 + clamp(opacityRamp(q_u), 0.0, 1.5) * 0.9,
        opacityRampAmount * 0.01);
    float q_alpha = clamp(q_cover * q_opProfile * strokeOpacity * 0.01, 0.0, 1.0);
    float q_gt = q_u + gradientOffset * 0.01
               + (fx_hash(vec2(q_k, seed)) - 0.5) * 0.08;
    q_gt = mix(q_gt, q_kNorm, crossLinesAmount * 0.01);
    q_gt = gradientLoop > 0.5 ? fract(q_gt) : clamp(q_gt, 0.0, 1.0);
    vec3 q_col = volna_grad(q_gt);
    vec4 q_src = fx_src(uv);
    vec4 q_stroke = fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));
    vec4 q_res = q_stroke + q_src * (1.0 - q_alpha);
    q_res.a = clamp(q_alpha + q_src.a * (1.0 - q_alpha), 0.0, 1.0);
    return q_res;
}
""",
    0.3,
    finish={"glowAmount": 20, "glowThreshold": 40, "grainAmount": 2},
)

# ================================================================ writer
SKIP_IN_DEFAULT = {"curve", "gradient", "layerImage"}


def main():
    aep = []
    for entry in PLUGINS:
        manifest = entry["manifest"]
        # AUREA rejects empty preset sets: Default lists every default.
        defaults = {q["id"]: q["default"] for q in manifest["params"]
                    if q["type"] not in SKIP_IN_DEFAULT and "default" in q}
        manifest["presets"][0]["set"] = defaults
        out_dir = os.path.join(ROOT, "plugins", entry["slug"])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "plugin.json"), "w") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        for idx, shader in enumerate(entry["shaders"], start=1):
            with open(os.path.join(out_dir, f"pass{idx}.frag"), "w") as fh:
                fh.write(SHARED + shader.strip() + "\n")
        print(f"{entry['slug']}: {len(manifest['params'])} params, "
              f"{len(manifest['presets'])} presets, "
              f"{len(entry['shaders'])} passes")
        orig = set(entry["orig_ids"])
        aep_params = []
        for q in manifest["params"]:
            label = q["label"]
            unit = None
            if label.endswith(")") and "(" in label:
                unit = label[label.rindex("(") + 1:-1]
                label = label[:label.rindex("(")].strip()
            aep_params.append({
                "id": q["id"], "aeMatchName": None,
                "aeLabel": label if q["id"] in orig else None,
                "unit": unit,
                "scale": 1 if q["type"] in ("float", "int", "angle") else None,
                "extension": q["id"] not in orig,
            })
        aep.append({
            "pluginId": manifest["id"], "slug": entry["slug"],
            "aeMatchName": None, "aeName": manifest["name"]["en"],
            "matchNameConfidence": "no public AE matchName found for "
                "Irrealix effects (vendor docs/aescripts searched "
                "2026-12-19); labels from vendor documentation, "
                "matchNames left null rather than invented",
            "params": aep_params,
        })
    aep_path = os.path.join(ROOT, "docs", "aep", "mine_irrealix.json")
    os.makedirs(os.path.dirname(aep_path), exist_ok=True)
    with open(aep_path, "w") as fh:
        json.dump(aep, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {aep_path}")


if __name__ == "__main__":
    main()
