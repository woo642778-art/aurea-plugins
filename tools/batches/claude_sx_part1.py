#!/usr/bin/env python3
"""Rebuild Sapphire Lighting part 1 (10 effects) for AUREA, from scratch.

Originals researched in docs/research/claude_sx_part1.md (Boris FX Sapphire
AE documentation). Original controls first in original order with original
defaults, promo-visible defaults, deep extras, finishing() last.
Run: python3 tools/batches/claude_sx_part1.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import F, I, B, E, C, P, A, L, finishing, write_plugin, QUALITY_OPTS

COMBINE = ["Mult", "Add", "Screen", "Difference", "Overlay"]
SHOW3 = ["Result", "Threshold", "Glow Only"]
EDGE3 = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
MATTE3 = ["Luma", "Color", "Alpha"]
OPACITY3 = ["All Opaque", "Normal", "As Premult"]

# ---------------------------------------------------------------- GLSL bits
# Assumed ids (glow/rays/glint): bgLayer matteLayer invertMatte matteType
# blurMatte affectAlpha srcOpacity bgBright opacityMode expandBorders
# underSource fromAlpha showMode combine edgeMode quality falloff
# innerAmount outerAmount glowSat coreBoost protectHi flickerAmp lightBg
# atmoAmp atmoFreq atmoDetail atmoSeed atmoSpeed
COMMON = r"""
// Finishing params are consumed by sx_finish() from the shared framework:
// finBrightness finContrast finSaturation finHue finGamma finTemp finTint
// finFade finGrain finGrainSize finVignette finVigSoft finBlend finOpacity
float p1_base() { return max(aurea.region.w, 1.0); }
vec4 p1_src(vec2 q_uv) { return fx_src(sx_edge_uv(q_uv, edgeMode)); }
vec4 p1_straight(vec4 q_c) {
    if (opacityMode > 1.5) return vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0));
    return fx_straight(q_c);
}
vec3 p1_matte(vec2 q_uv) {
    if (!matteLayer_connected) return vec3(1.0);
    vec4 q_m = blurMatte > 0.001
        ? fx_blur_tex(matteLayer, q_uv, blurMatte * p1_base() * 0.25, 16)
        : textureLod(matteLayer, q_uv, 0.0);
    vec4 q_s = fx_straight(q_m);
    vec3 q_v = vec3(sx_lum(q_s.rgb));
    if (matteType > 1.5) q_v = vec3(q_s.a);
    else if (matteType > 0.5) q_v = q_s.rgb;
    if (invertMatte > 0.5) q_v = vec3(1.0) - clamp(q_v, vec3(0.0), vec3(1.0));
    return clamp(q_v, vec3(0.0), vec3(4.0));
}
float p1_alpha_edge(vec2 q_uv, float q_step) {
    vec2 q_e = fx_uv(vec2(q_step));
    float q_x = fx_src(q_uv + vec2(q_e.x, 0.0)).a - fx_src(q_uv - vec2(q_e.x, 0.0)).a;
    float q_y = fx_src(q_uv + vec2(0.0, q_e.y)).a - fx_src(q_uv - vec2(0.0, q_e.y)).a;
    return length(vec2(q_x, q_y));
}
vec3 p1_shape(vec3 q_e, vec2 q_uv, vec3 q_base) {
    q_e = max(q_e, vec3(0.0));
    q_e = sx_sat(q_e, glowSat);
    float q_l = clamp(sx_lum(q_e), 0.0, 1.0);
    q_e *= pow(max(q_l, 0.001), falloff - 1.0);
    q_e *= 1.0 - protectHi * smoothstep(0.65, 1.15, sx_lum(q_base));
    if (atmoAmp > 0.001) {
        int q_oct = 1 + int(floor(atmoDetail * 5.0 + 0.5));
        vec2 q_p = q_uv * atmoFreq * 6.0 + atmoSeed * 37.0
                 + vec2(aurea.time.x * atmoSpeed * 0.07, aurea.time.x * atmoSpeed * 0.043);
        float q_n = sx_fbm(q_p, q_oct);
        q_e *= mix(1.0, 0.25 + 1.6 * q_n, clamp(atmoAmp, 0.0, 1.0) * 0.85);
    }
    if (flickerAmp > 0.001) {
        float q_f = sin(aurea.time.x * (7.0 + flickerAmp * 9.0) + atmoSeed * 20.0)
                  * sin(aurea.time.x * 13.7 + 1.3);
        q_e *= max(1.0 + q_f * flickerAmp * 0.35, 0.0);
    }
    if (expandBorders < 0.5) q_e *= fx_inlayer(q_uv);
    return q_e;
}
vec4 p1_composite(vec2 q_uv, vec3 q_effect, vec3 q_seed, float q_dark) {
    vec4 q_src = p1_straight(p1_src(q_uv));
    vec4 q_bg = bgLayer_connected ? p1_straight(textureLod(bgLayer, sx_edge_uv(q_uv, edgeMode), 0.0)) : q_src;
    vec3 q_base = q_src.rgb;
    float q_base_a = q_src.a;
    if (bgLayer_connected) {
        float q_k = clamp(q_src.a * srcOpacity, 0.0, 1.0);
        q_base = mix(q_bg.rgb * bgBright, q_src.rgb, q_k);
        q_base_a = mix(q_bg.a, q_src.a, q_k);
    } else {
        q_base = q_src.rgb * mix(1.0, bgBright, 0.0) ;
        q_base_a = q_src.a;
    }
    vec3 q_e = p1_shape(q_effect, q_uv, q_base);
    vec3 q_res;
    if (q_dark > 0.5) {
        // Smoky dark glow: multiply base down by the blurred dark field.
        vec3 q_dim = exp(-q_e * 1.6);
        q_res = q_base * q_dim;
        if (combine > 0.5 && combine < 1.5) q_res = max(q_base - q_e * 0.8, vec3(0.0));
        else if (combine > 1.5 && combine < 2.5) q_res = q_base * (1.0 - clamp(q_e, vec3(0.0), vec3(0.92)));
        else if (combine > 2.5 && combine < 3.5) q_res = abs(q_base - q_e);
        else if (combine > 3.5) q_res = fx_blend(q_base, clamp(1.0 - q_e, vec3(0.0), vec3(1.0)), 4.0);
    } else {
        int q_m = int(floor(combine + 0.5));
        if (q_m == 0) q_res = q_base * (0.3 + q_e);
        else if (q_m == 1) q_res = q_base + q_e;
        else if (q_m == 3) q_res = abs(q_base - q_e);
        else if (q_m == 4) q_res = fx_blend(q_base, clamp(q_e, vec3(0.0), vec3(1.0)), 4.0);
        else q_res = q_base + q_e - q_base * clamp(q_e, vec3(0.0), vec3(1.0));
        vec3 q_lit = q_base * (1.0 + q_e * 1.8) + q_e * 0.25;
        q_res = mix(q_res, q_lit, clamp(lightBg, 0.0, 1.0));
    }
    if (underSource > 0.001) {
        float q_k = clamp(q_src.a * srcOpacity, 0.0, 1.0) * clamp(underSource, 0.0, 1.0);
        q_res = mix(q_res, q_src.rgb, q_k);
    }
    float q_a = clamp(q_base_a + clamp(sx_lum(q_e), 0.0, 1.0) * affectAlpha * (1.0 - q_base_a), 0.0, 1.0);
    if (opacityMode < 0.5) q_a = 1.0;
    if (showMode > 1.5) { q_res = q_e; q_a = clamp(sx_lum(q_e) * affectAlpha + q_base_a * 0.0, 0.0, 1.0); if (opacityMode < 0.5) q_a = 1.0; }
    else if (showMode > 0.5) { q_res = q_seed; q_a = 1.0; }
    return sx_finish(vec4(max(q_res, vec3(0.0)), q_a), q_src, q_uv);
}
"""

# Extract pass template: BODY computes vec3 q_seed from q_c (straight src).
EXTRACT = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = p1_straight(p1_src(uv));
    vec3 q_seed = vec3(0.0);
    BODY
    q_seed *= p1_matte(uv);
    float q_a = clamp(max(q_seed.r, max(q_seed.g, q_seed.b)), 0.0, 1.0);
    return fx_out(vec4(max(q_seed, vec3(0.0)), max(q_a, 0.001)));
}
"""

# Channel-wise anisotropic blur of fxa (Width RGB honoured per channel).
BLUR_CH = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int q_taps = max(sx_taps(quality) / 3, 8);
    float q_w = glowWidth * p1_base() * WIDTH_SCALE;
    if (subpixel < 0.5) q_w = floor(q_w + 0.5);
    vec3 q_out = vec3(0.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_cw = q_ch == 0 ? widthRed : (q_ch == 1 ? widthGreen : widthBlue);
        vec2 q_r = vec2(q_w * widthX * q_cw, q_w * widthY * q_cw);
        vec4 q_b = sx_blur_aniso(fxa, uv, q_r, q_taps);
        q_out[q_ch] = fx_straight(q_b)[q_ch];
    }
    float q_a = clamp(max(q_out.r, max(q_out.g, q_out.b)), 0.0, 1.0);
    return fx_out(vec4(q_out, max(q_a, 0.001)));
}
"""

# Final glow composite: BODY transforms q_blur/q_seed into vec3 q_effect.
FINAL_GLOW = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_seed = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 q_blur = fx_straight(textureLod(fxb, uv, 0.0)).rgb;
    vec3 q_effect = vec3(0.0);
    BODY
    return p1_composite(uv, q_effect, q_seed, DARK);
}
"""


def glow_passes(extract_body, final_body, width_scale="0.42", dark="0.0", blur=None):
    return [
        {"glsl": EXTRACT.replace("BODY", extract_body), "scale": 0.5, "target": "fxa"},
        {"glsl": blur or BLUR_CH.replace("WIDTH_SCALE", width_scale),
         "scale": 0.25, "target": "fxb", "inputs": {"fxa": "fxa"}},
        {"glsl": FINAL_GLOW.replace("BODY", final_body).replace("DARK", dark),
         "inputs": {"fxa": "fxa", "fxb": "fxb"}},
    ]


def extras(sat=True, matte=True, combine=None, show=None, light=True,
           expand=True, edge=True, thr_soft=True, quality=True):
    """Deep extras after originals (ids assumed by COMMON)."""
    out = ([E("quality", "Quality", QUALITY_OPTS, 2)] if quality else []) + [
           F("falloff", "Glow Falloff", 1.0, 0.25, 3.0),
           F("innerAmount", "Inner Glow Amount", 0.3, 0.0, 3.0),
           F("outerAmount", "Outer Glow Amount", 1.0, 0.0, 3.0)]
    if sat:
        out.append(F("glowSat", "Glow Saturation", 1.0, -2.0, 4.0))
    out += [F("coreBoost", "Core Boost", 0.15, 0.0, 2.0),
            F("protectHi", "Protect Highlights", 0.0, 0.0, 1.0),
            F("flickerAmp", "Flicker Amount", 0.0, 0.0, 1.0)]
    if thr_soft:
        out.append(F("thrSoft", "Threshold Softness", 0.22, 0.001, 1.0))
    if matte:
        out += [E("matteType", "Matte Type", MATTE3, 0),
                F("blurMatte", "Blur Matte", 0.0, 0.0, 1.0)]
    if combine is not None:
        out.append(E("combine", "Combine", COMBINE, combine))
    if show is not None:
        out.append(E("showMode", "Show", show, 0))
    if light:
        out.append(F("lightBg", "Light Background", 0.0, 0.0, 1.0))
    if expand:
        out.append(B("expandBorders", "Expand Borders", True))
    if edge:
        out.append(E("edgeMode", "Edge Mode", EDGE3, 3))
    return out


def atmo(seed=True):
    out = [F("atmoAmp", "Atmosphere Amp", 0.0, 0.0, 2.0),
           F("atmoFreq", "Atmosphere Freq", 1.0, 0.1, 20.0),
           F("atmoDetail", "Atmosphere Detail", 0.6, 0.0, 1.0)]
    if seed:
        out.append(F("atmoSeed", "Atmosphere Seed", 0.123, 0.0, 10.0))
    out.append(F("atmoSpeed", "Atmosphere Speed", 1.0, -5.0, 5.0))
    return out


def tail(under_label, from_label):
    """Sapphire common tail (original order-ish)."""
    return [F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0),
            F("fromAlpha", from_label, 0.0, 0.0, 1.0),
            F("underSource", under_label, 0.0, 0.0, 1.0),
            F("srcOpacity", "Source Opacity", 1.0, 0.0, 1.0),
            F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
            B("invertMatte", "Invert Matte", False),
            E("opacityMode", "Opacity", OPACITY3, 1)]


# ---------------------------------------------------------------- presets
# (name, intensity, width-scale, threshold-shift, colour, sat, hue, temp, grain, vig)
PRESET_SPECS = [
    ("Soft Dream", 0.55, 1.7, 0.12, "#FFD9EC", 0.85, 0.0, 0.25, 6.0, 18.0),
    ("Neon Punch", 2.2, 0.75, -0.18, "#37F4FF", 1.7, 0.0, -0.2, 0.0, 0.0),
    ("Warm Halo", 1.25, 1.35, -0.05, "#FFB35C", 1.2, 0.0, 0.6, 8.0, 25.0),
    ("Cool Mist", 0.8, 2.1, 0.05, "#8FC4FF", 0.7, 0.0, -0.6, 4.0, 30.0),
    ("Magenta Club", 1.8, 1.0, -0.12, "#FF3FD4", 1.9, 25.0, 0.1, 10.0, 20.0),
    ("Golden Hour", 1.45, 1.55, -0.02, "#FFC94D", 1.35, 0.0, 0.75, 12.0, 35.0),
    ("Mono Silver", 1.1, 1.15, 0.0, "#F2F2F2", 0.0, 0.0, 0.0, 14.0, 22.0),
    ("Tight Sparkle", 2.6, 0.38, 0.22, "#FFFFFF", 1.1, 0.0, 0.0, 0.0, 0.0),
    ("Huge Bloom", 1.6, 2.8, -0.22, "#FFE9C9", 1.05, 0.0, 0.35, 5.0, 12.0),
    ("Subtle Polish", 0.38, 0.9, 0.18, "#FFFFFF", 0.95, 0.0, 0.05, 3.0, 8.0),
    ("Violet Haze", 1.3, 1.9, -0.08, "#9A6BFF", 1.5, -20.0, -0.3, 7.0, 28.0),
    ("Emerald Night", 1.5, 1.25, -0.1, "#2BFF9A", 1.6, 15.0, -0.15, 9.0, 40.0),
    ("Extreme Flare", 3.4, 1.6, -0.3, "#FFF3D6", 1.25, 0.0, 0.2, 0.0, 15.0),
]
INTENSITY_IDS = ["brightness", "raysBright", "darkness"]
WIDTH_IDS = ["glowWidth", "raysLength", "size", "strokeSize"]
THRESH_IDS = ["threshold"]
COLOR_IDS = ["glowColor", "raysColor", "scaleColors", "startColor"]


def make_presets(params, extra_overrides=None):
    by_id = {p["id"]: p for p in params}
    presets = [("Default", {})]
    for k, (name, inten, wscale, tshift, col, sat, hue, temp, grain, vig) in enumerate(PRESET_SPECS):
        s = {}
        for pid in INTENSITY_IDS:
            if pid in by_id:
                p = by_id[pid]
                s[pid] = round(max(p["min"], min(p["max"], p["default"] * inten)), 4)
        for pid in WIDTH_IDS:
            if pid in by_id:
                p = by_id[pid]
                s[pid] = round(max(p["min"], min(p["max"], p["default"] * wscale)), 4)
        for pid in THRESH_IDS:
            if pid in by_id:
                p = by_id[pid]
                s[pid] = round(max(p["min"], min(p["max"], p["default"] + tshift)), 4)
        for pid in COLOR_IDS:
            if pid in by_id:
                s[pid] = col
        if "glowSat" in by_id:
            s["glowSat"] = sat
        if "combine" in by_id:
            s["combine"] = [2, 1, 2, 2, 1, 2, 2, 1, 2, 2, 1, 2, 1][k] if len(by_id["combine"]["options"]) > 4 else k % 3
        if "falloff" in by_id:
            s["falloff"] = [1.3, 0.75, 1.1, 1.45, 0.85, 1.05, 1.0, 0.65, 1.5, 1.2, 1.35, 0.95, 0.6][k]
        if "innerAmount" in by_id:
            s["innerAmount"] = [0.15, 0.6, 0.35, 0.1, 0.5, 0.4, 0.3, 0.9, 0.2, 0.2, 0.25, 0.45, 0.8][k]
        if "atmoAmp" in by_id:
            s["atmoAmp"] = [0.5, 0.0, 0.25, 0.8, 0.15, 0.35, 0.1, 0.0, 0.6, 0.0, 0.7, 0.3, 0.2][k]
        if "flickerAmp" in by_id:
            s["flickerAmp"] = [0.0, 0.25, 0.0, 0.0, 0.4, 0.0, 0.0, 0.5, 0.0, 0.0, 0.15, 0.2, 0.35][k]
        s["finSaturation"] = [0.92, 1.3, 1.15, 0.85, 1.45, 1.2, 0.25, 1.05, 1.1, 1.0, 1.25, 1.2, 1.15][k]
        s["finHue"] = hue
        s["finTemp"] = temp
        s["finGrain"] = grain
        s["finVignette"] = vig
        s["finContrast"] = [0.95, 1.15, 1.05, 0.92, 1.2, 1.08, 1.1, 1.12, 1.0, 1.02, 1.06, 1.18, 1.1][k]
        if extra_overrides and k < len(extra_overrides):
            s.update(extra_overrides[k])
        # clamp any extra override to range
        for pid, v in list(s.items()):
            p = by_id.get(pid)
            if p and p["type"] in ("float", "int", "angle"):
                s[pid] = max(p["min"], min(p["max"], v))
        presets.append((name, s))
    return presets

# ================================================================ S_Glow
def glow_params():
    return [L("bgLayer", "Background"), L("matteLayer", "Matte"),
            F("brightness", "Brightness", 2.0, 0.0, 20.0),
            C("glowColor", "Color", "#FFFFFF"),
            F("threshold", "Threshold", 0.5, 0.0, 4.0),
            C("thrAdd", "Threshold Add Color", "#000000"),
            F("glowWidth", "Glow Width", 0.4, 0.0, 10.0),
            F("widthX", "Width X", 1.0, 0.0, 10.0),
            F("widthY", "Width Y", 1.0, 0.0, 10.0),
            F("widthRed", "Width Red", 1.0, 0.0, 10.0),
            F("widthGreen", "Width Green", 1.2, 0.0, 10.0),
            F("widthBlue", "Width Blue", 1.4, 0.0, 10.0),
            B("subpixel", "Subpixel", True),
            E("showMode", "Show", SHOW3, 0),
            E("combine", "Combine", COMBINE, 2),
            E("edgeMode", "Edge Mode", EDGE3, 3)] + \
        tail("Glow Under Source", "Glow From Alpha")[:3] + \
        [F("lightBg", "Light Background", 0.0, 0.0, 1.0)] + \
        tail("Glow Under Source", "Glow From Alpha")[3:5] + \
        [B("invertMatte", "Invert Matte", False),
         B("expandBorders", "Expand Borders", True)] + \
        atmo() + [E("opacityMode", "Opacity", OPACITY3, 1)] + \
        extras(sat=True, matte=True, combine=None, show=None, light=False,
               expand=False, edge=False)

GLOW_EXTRACT = r"""
    // Sapphire thresholds are display-referred; compare in sRGB space so
    // the original defaults (0.5 etc.) bite at the same picture level.
    vec3 q_disp = fx_srgb(q_c.rgb);
    vec3 q_ex = sx_thresh(q_disp, threshold, thrAdd.rgb, thrSoft);
    vec3 q_core = q_c.rgb * smoothstep(threshold, threshold + max(thrSoft, 0.001), sx_lum(q_disp));
    q_seed = q_ex * 1.6 + q_core * coreBoost;
    vec3 q_alpha_seed = vec3(max(q_c.a - threshold, 0.0) * 1.6 + q_c.a * coreBoost);
    q_seed = mix(q_seed, q_alpha_seed, clamp(fromAlpha, 0.0, 1.0));
"""
GLOW_FINAL = r"""
    q_effect = (q_blur * outerAmount + q_seed * innerAmount) * brightness * glowColor.rgb;
"""

# ================================================================ S_GlowAura
def aura_params():
    return [L("bgLayer", "Background"), L("matteLayer", "Matte"),
            F("brightness", "Brightness", 0.8, 0.0, 20.0),
            C("glowColor", "Color", "#FFFFFF"),
            F("outerBright", "Outer Brightness", 1.0, 0.0, 10.0),
            F("glowSat", "Glow Saturation", 1.0, -2.0, 8.0),
            F("threshold", "Threshold", 0.0, 0.0, 4.0),
            C("thrAdd", "Threshold Add Color", "#000000"),
            F("glowWidth", "Glow Width", 0.4, 0.0, 10.0),
            B("subpixel", "Subpixel", True),
            F("frequency", "Frequency", 8.0, 0.0, 100.0),
            F("freqRed", "Frequency Red", 1.0, 0.0, 10.0),
            F("freqGreen", "Frequency Green", 1.0, 0.0, 10.0),
            F("freqBlue", "Frequency Blue", 1.0, 0.0, 10.0),
            F("phase", "Phase", 0.0, -5.0, 5.0),
            F("phaseSpeed", "Phase Speed", 1.0, -10.0, 10.0),
            F("phaseRed", "Phase Red", 0.2, -5.0, 5.0),
            F("phaseGreen", "Phase Green", 0.1, -5.0, 5.0),
            F("phaseBlue", "Phase Blue", 0.0, -5.0, 5.0),
            F("twist", "Twist", 1.0, -10.0, 10.0),
            E("showMode", "Show", SHOW3, 0),
            E("combine", "Combine", COMBINE, 2)] + \
        tail("Glow Under Source", "Glow From Alpha")[:3] + \
        [F("lightBg", "Light Background", 0.0, 0.0, 1.0)] + \
        tail("Glow Under Source", "Glow From Alpha")[3:5] + \
        [B("invertMatte", "Invert Matte", False),
         B("expandBorders", "Expand Borders", True),
         E("opacityMode", "Opacity", OPACITY3, 1)] + \
        extras(sat=False, matte=True, combine=None, show=None, light=False,
               expand=False, edge=True) + atmo()

AURA_BLUR = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int q_taps = max(sx_taps(quality) / 2, 12);
    float q_w = glowWidth * p1_base() * 0.42;
    if (subpixel < 0.5) q_w = floor(q_w + 0.5);
    vec3 q_edge = sx_edge(uv, 3.0);
    vec2 q_grad = q_edge.yz;
    float q_gl = length(q_grad);
    vec2 q_dir = q_gl > 0.001 ? q_grad / q_gl : normalize(uv - vec2(0.5) + vec2(0.001));
    // Streak seed along the image gradient (aura lines), plus soft disc halo.
    vec4 q_streak = sx_blur_dir(fxa, uv, q_dir, q_w, q_taps);
    vec4 q_halo = sx_blur_aniso(fxa, uv, vec2(q_w * 0.55), q_taps);
    vec3 q_out = fx_straight(q_streak).rgb * 0.75 + fx_straight(q_halo).rgb * 0.45;
    float q_a = clamp(max(q_out.r, max(q_out.g, q_out.b)), 0.0, 1.0);
    return fx_out(vec4(q_out, max(q_a, 0.001)));
}
"""
AURA_FINAL = r"""
    vec3 q_edge = sx_edge(uv, 3.0);
    float q_ang = atan(q_edge.z, q_edge.y);
    float q_level = clamp(sx_lum(q_blur) * 2.2, 0.0, 1.5);
    float q_t = aurea.time.x * phaseSpeed * 0.15;
    vec3 q_freq = frequency * vec3(freqRed, freqGreen, freqBlue);
    vec3 q_ph = phase + vec3(phaseRed, phaseGreen, phaseBlue) + q_t;
    vec3 q_bands = 0.55 + 0.45 * sin(6.2831853 * (q_level * q_freq * 0.22 + q_ph)
                                      + twist * q_ang);
    vec3 q_aura = q_blur * q_bands;
    q_effect = (q_aura * outerAmount * outerBright + q_seed * innerAmount)
             * brightness * 2.4 * glowColor.rgb;
"""

# ================================================================ S_GlowDarks
def darks_params():
    return [L("bgLayer", "Background"), L("matteLayer", "Matte"),
            F("darkness", "Darkness", 0.5, 0.0, 10.0),
            F("threshold", "Threshold", 0.5, 0.0, 4.0),
            F("glowSat", "Glow Saturation", 1.0, -2.0, 8.0),
            F("glowWidth", "Glow Width", 1.0, 0.0, 10.0),
            F("widthX", "Width X", 1.0, 0.0, 10.0),
            F("widthY", "Width Y", 1.0, 0.0, 10.0),
            B("subpixel", "Subpixel", True),
            F("fromAlpha", "Glow From Alpha", 0.0, 0.0, 1.0),
            F("underSource", "Glow Under Source", 0.0, 0.0, 1.0),
            F("srcOpacity", "Source Opacity", 1.0, 0.0, 1.0),
            F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
            E("showMode", "Show", ["Result", "Darks", "Glow Only"], 0),
            B("invertMatte", "Invert Matte", False)] + \
        atmo() + [E("opacityMode", "Opacity", OPACITY3, 1),
                  F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0),
                  C("darkColor", "Dark Color", "#1A1426"),
                  F("widthRed", "Width Red", 1.0, 0.0, 10.0),
                  F("widthGreen", "Width Green", 1.1, 0.0, 10.0),
                  F("widthBlue", "Width Blue", 1.25, 0.0, 10.0)] + \
        extras(sat=False, matte=True, combine=0, show=None, light=True,
               expand=True, edge=True)

DARKS_EXTRACT = r"""
    // Dark areas below threshold generate the smoky field (not brights).
    vec3 q_disp = fx_srgb(q_c.rgb);
    vec3 q_dark = max(vec3(threshold) - q_disp, vec3(0.0));
    float q_k = smoothstep(threshold + max(thrSoft, 0.001), threshold - max(thrSoft, 0.001),
                           sx_lum(q_disp));
    q_seed = q_dark * (0.6 + q_k) + max(vec3(threshold) - q_disp, vec3(0.0)) * coreBoost * q_k;
    q_seed = max(q_seed, vec3(0.0));
    vec3 q_alpha_seed = vec3(max(threshold - q_c.a, 0.0));
    q_seed = mix(q_seed, q_alpha_seed, clamp(fromAlpha, 0.0, 1.0));
    q_seed *= q_c.a;
"""
DARKS_FINAL = r"""
    vec3 q_field = q_blur * outerAmount + q_seed * innerAmount;
    vec3 q_tint = mix(vec3(1.0), darkColor.rgb * 3.0, 0.55);
    q_effect = q_field * darkness * 2.6 * q_tint;
"""

# ================================================================ S_GlowNoise
def noise_params():
    return [L("bgLayer", "Background"), L("matteLayer", "Matte"),
            F("brightness", "Brightness", 2.0, 0.0, 20.0),
            C("glowColor", "Color", "#FFFFFF"),
            F("threshold", "Threshold", 0.5, 0.0, 4.0),
            C("thrAdd", "Threshold Add Color", "#000000"),
            F("glowWidth", "Glow Width", 0.4, 0.0, 10.0),
            F("widthX", "Width X", 1.0, 0.0, 10.0),
            F("widthY", "Width Y", 1.0, 0.0, 10.0),
            F("widthRed", "Width Red", 1.0, 0.0, 10.0),
            F("widthGreen", "Width Green", 1.2, 0.0, 10.0),
            F("widthBlue", "Width Blue", 1.4, 0.0, 10.0),
            B("subpixel", "Subpixel", True),
            F("noiseAmp", "Noise Amplitude", 1.0, 0.0, 10.0),
            F("noiseFreq", "Noise Frequency", 40.0, 0.1, 400.0),
            F("noiseRelY", "Noise Freq Rel Y", 1.0, 0.02, 50.0),
            I("noiseOctaves", "Noise Octaves", 2, 1, 8),
            F("noiseSeed", "Noise Seed", 0.123, 0.0, 10.0),
            P("noiseShift", "Noise Shift", [0.0, 0.0]),
            P("spreadSpeed", "Spread Speed", [0.1, 0.0]),
            I("jitterFrames", "Jitter Frames", 0, 0, 60),
            E("showMode", "Show", SHOW3, 0),
            E("combine", "Combine", COMBINE, 2),
            E("edgeMode", "Edge Mode", EDGE3, 3)] + \
        tail("Glow Under Source", "Glow From Alpha")[:3] + \
        [F("lightBg", "Light Background", 0.0, 0.0, 1.0)] + \
        tail("Glow Under Source", "Glow From Alpha")[3:5] + \
        [B("invertMatte", "Invert Matte", False),
         B("expandBorders", "Expand Borders", True),
         E("opacityMode", "Opacity", OPACITY3, 1)] + \
        extras(sat=True, matte=True, combine=None, show=None, light=False,
               expand=False, edge=False) + atmo()

NOISE_FINAL = r"""
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_np = uv * q_aspect * noiseFreq * 0.14 * vec2(1.0, noiseRelY)
              + noiseShift * 10.0 + noiseSeed * 61.0;
    float q_n;
    if (jitterFrames > 0.5) {
        float q_f = floor(aurea.time.y / max(jitterFrames, 1.0));
        q_n = sx_fbm(q_np + q_f * 17.31, int(floor(noiseOctaves + 0.5)));
    } else {
        vec2 q_slide = spreadSpeed * aurea.time.x * 0.6;
        float q_n1 = sx_fbm(q_np + q_slide, int(floor(noiseOctaves + 0.5)));
        float q_n2 = sx_fbm(q_np * 1.7 - q_slide * 1.3 + 31.7, int(floor(noiseOctaves + 0.5)));
        q_n = q_n1 * 0.65 + q_n2 * 0.35;
    }
    float q_mod = mix(1.0, clamp(q_n * 2.1, 0.0, 2.2), clamp(noiseAmp, 0.0, 1.5) * 0.8);
    q_effect = (q_blur * outerAmount + q_seed * innerAmount)
             * brightness * glowColor.rgb * q_mod;
"""

# ================================================================ S_GlowRings
def rings_params():
    return [L("bgLayer", "Background"), L("matteLayer", "Matte"),
            F("brightness", "Brightness", 1.0, 0.0, 20.0),
            C("glowColor", "Color", "#FFFFFF"),
            F("threshold", "Threshold", 0.0, 0.0, 4.0),
            C("thrAdd", "Threshold Add Color", "#000000"),
            F("glowWidth", "Glow Width", 0.4, 0.0, 10.0),
            F("widthX", "Width X", 1.0, 0.0, 10.0),
            F("widthY", "Width Y", 1.0, 0.0, 10.0),
            F("widthRed", "Width Red", 0.5, 0.0, 10.0),
            F("widthGreen", "Width Green", 0.75, 0.0, 10.0),
            F("widthBlue", "Width Blue", 1.0, 0.0, 10.0),
            B("subpixel", "Subpixel", True),
            F("thickRed", "Thickness Red", 0.5, 0.0, 1.0),
            F("thickGreen", "Thickness Green", 0.5, 0.0, 1.0),
            F("thickBlue", "Thickness Blue", 0.5, 0.0, 1.0),
            E("showMode", "Show", SHOW3, 0),
            E("combine", "Combine", COMBINE, 2)] + \
        tail("Glow Under Source", "Glow From Alpha")[:3] + \
        [F("lightBg", "Light Background", 0.0, 0.0, 1.0)] + \
        tail("Glow Under Source", "Glow From Alpha")[3:5] + \
        [B("invertMatte", "Invert Matte", False),
         B("expandBorders", "Expand Borders", True),
         E("opacityMode", "Opacity", OPACITY3, 1),
         F("ringCount", "Ring Count", 5.0, 0.5, 30.0),
         F("ringSoftness", "Ring Softness", 0.45, 0.01, 1.0),
         F("ringOffset", "Ring Offset", 0.0, -2.0, 2.0),
         F("ringSpeed", "Ring Speed", 0.0, -5.0, 5.0)] + \
        extras(sat=True, matte=True, combine=None, show=None, light=False,
               expand=False, edge=True) + atmo()

RINGS_FINAL = r"""
    // Concentric rings = bands of the blurred threshold field, per channel
    // (different Width RGB puts each colour's rings at different radii).
    vec3 q_level = clamp(q_blur * 2.4, vec3(0.0), vec3(1.6));
    vec3 q_thick = vec3(thickRed, thickGreen, thickBlue);
    vec3 q_phase = fract(q_level * ringCount + ringOffset
                         + aurea.time.x * ringSpeed * 0.2);
    vec3 q_ring = smoothstep(vec3(0.0), q_thick * ringSoftness + 0.02, q_phase)
                * smoothstep(q_thick, q_thick * (1.0 - ringSoftness) - 0.02, q_phase);
    vec3 q_halo = q_blur * 0.35;
    q_effect = (q_blur * q_ring * 2.2 * outerAmount + q_halo + q_seed * innerAmount)
             * brightness * 1.7 * glowColor.rgb;
"""

# ================================================================ Rays family
def rays_common_params(edge):
    p = [L("bgLayer", "Background"), L("matteLayer", "Matte")]
    if not edge:
        p.append(E("raysMode", "Mode", ["Light Rays", "Dark Rays", "Light And Dark"], 0))
    p += [P("center", "Center", [0.5, 0.5]),
          F("raysLength", "Rays Length", 0.25, -5.0, 3.0),
          F("lengthRed", "Length Red", 1.0, 0.0, 10.0),
          F("lengthGreen", "Length Green", 1.0, 0.0, 10.0),
          F("lengthBlue", "Length Blue", 1.0, 0.0, 10.0),
          F("reverseRays", "Reverse Rays", 0.0, 0.0, 5.0),
          F("raysBright", "Rays Brightness", 2.0 if edge else 3.0, 0.0, 20.0)]
    if not edge:
        p.append(F("raysDarkness", "Rays Darkness", 3.0, 0.0, 20.0))
    p += [F("blurRays", "Blur Rays", 0.0, 0.0, 2.0),
          P("blurRel", "Blur Rays Rel", [1.0, 1.0]),
          C("raysColor", "Rays Color", "#FFFFFF")]
    if edge:
        p.append(B("darkRays", "Enable Dark Rays", False))
    else:
        p.append(C("darkColor", "Dark Color", "#000000"))
    p += [F("biasOuter", "Bias Outer Bright", 0.0, 0.0, 1.0),
          E("raysRes", "Rays Res", ["Full", "Half", "Quarter"], 0)]
    if edge:
        p += [E("showMode", "Show", ["Result", "Edges", "Rays"], 0),
              F("edgeThick", "Edge Thickness", 0.022, 0.0, 1.0),
              F("edgeBright", "Edge Brightness", 1.0, 0.0, 10.0),
              B("edgeSubpixel", "Edge Subpixel", True)]
    else:
        p += [F("threshold", "Threshold", 0.5, 0.0, 4.0),
              C("thrAdd", "Threshold Add Color", "#000000")]
    p += [F("shimmerAmp", "Shimmer Amp", 0.5, 0.0, 10.0),
          F("shimmerFreq", "Shimmer Freq", 40.0, 0.1, 400.0),
          F("shimmerSeed", "Shimmer Seed", 0.123, 0.0, 10.0),
          P("shimmerShift", "Shimmer Shift", [0.0, 0.0]),
          P("shimmerSpeed", "Shimmer Speed", [0.0, 0.0])]
    p += atmo(seed=False)
    p += [F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0),
          F("fromAlpha", "Rays From Alpha", 0.0, 0.0, 1.0),
          F("underSource", "Rays Under Source", 0.0, 0.0, 1.0),
          F("srcOpacity", "Source Opacity", 1.0, 0.0, 1.0),
          F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0)]
    if not edge:
        p.append(F("useChroma", "Use Chroma", 1.0, 0.0, 1.0))
    p += [E("matteType", "Matte Type", MATTE3, 0),
          F("blurMatte", "Blur Matte", 0.0, 0.0, 1.0),
          B("invertMatte", "Invert Matte", False),
          E("opacityMode", "Opacity", OPACITY3, 1),
          F("atmoSeed", "Atmosphere Seed", 0.123, 0.0, 10.0)]
    if not edge:
        p.append(E("showMode", "Show", ["Result", "Threshold", "Rays"], 0))
    p += extras(sat=True, matte=False, combine=1, show=None, light=True,
                expand=True, edge=True, thr_soft=False, quality=edge)
    return p

SHIMMER = r"""
    if (shimmerAmp > 0.001) {
        vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        vec2 q_sp = uv * q_aspect * shimmerFreq * 0.14 + shimmerShift * 10.0
                  + shimmerSeed * 47.0 + shimmerSpeed * aurea.time.x * 0.6;
        float q_sh = sx_fbm(q_sp, 3);
        q_seed *= mix(1.0, 0.3 + 1.5 * q_sh, clamp(shimmerAmp, 0.0, 1.5) * 0.75);
    }
"""
EDGE_EXTRACT = r"""
    float q_step = edgeThick * p1_base() * 0.5;
    if (edgeSubpixel < 0.5) q_step = max(floor(q_step + 0.5), 1.0);
    vec3 q_edge = sx_edge(uv, max(q_step, 0.75));
    float q_mag = clamp(q_edge.x * 1.4, 0.0, 2.0);
    vec3 q_col = q_c.rgb + vec3(0.22);
    q_seed = q_col * q_mag * edgeBright;
    float q_amag = clamp(p1_alpha_edge(uv, max(q_step, 0.75)) * 1.6, 0.0, 2.0);
    q_seed = mix(q_seed, vec3(q_amag) * edgeBright, clamp(fromAlpha, 0.0, 1.0));
    q_seed += q_seed * coreBoost;
""" + SHIMMER
RAYS_EXTRACT = r"""
    vec3 q_disp = fx_srgb(q_c.rgb);
    vec3 q_ex = sx_thresh(q_disp, threshold, thrAdd.rgb, 0.18);
    vec3 q_core = q_c.rgb * smoothstep(threshold, threshold + 0.18, sx_lum(q_disp));
    q_seed = q_ex * 1.7 + q_core * coreBoost;
    q_seed = mix(vec3(sx_lum(q_seed)), q_seed, clamp(useChroma, 0.0, 1.0));
    vec3 q_alpha_seed = vec3(max(q_c.a - threshold, 0.0) * 1.7);
    q_seed = mix(q_seed, q_alpha_seed, clamp(fromAlpha, 0.0, 1.0));
""" + SHIMMER

# Radial gather toward Center, per channel length; reverse rays outward.
RADIAL = COMMON + r"""
vec3 p1_radial(vec2 q_uv, float q_len, int q_taps) {
    vec3 q_sum = vec3(0.0); float q_norm = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_s = float(q_i) / float(max(q_taps - 1, 1));
        vec2 q_p = center + (q_uv - center) * (1.0 - q_s * q_len);
        float q_w = exp(-mix(2.6, -1.2, clamp(biasOuter, 0.0, 1.0)) * q_s);
        q_sum += fx_straight(textureLod(fxa, sx_edge_uv(q_p, edgeMode), 0.0)).rgb * q_w;
        q_norm += exp(-0.9 * q_s);
    }
    return q_sum / max(q_norm, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    int q_taps = max(sx_taps(quality) / 3, 10);
    if (raysRes > 1.5) q_taps = max(q_taps / 2, 6);
    else if (raysRes > 0.5) q_taps = max(q_taps * 3 / 4, 8);
    float q_len = clamp(raysLength, -2.0, 1.6) * 1.9;
    vec3 q_out = vec3(0.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_cl = q_ch == 0 ? lengthRed : (q_ch == 1 ? lengthGreen : lengthBlue);
        vec3 q_fwd = p1_radial(uv, q_len * q_cl, q_taps);
        vec3 q_rev = reverseRays > 0.001
            ? p1_radial(uv, -q_len * q_cl * clamp(reverseRays, 0.0, 2.0), max(q_taps / 2, 6))
            : vec3(0.0);
        q_out[q_ch] = q_fwd[q_ch] + q_rev[q_ch] * 0.7;
    }
    float q_a = clamp(max(q_out.r, max(q_out.g, q_out.b)), 0.0, 1.0);
    return fx_out(vec4(q_out, max(q_a, 0.001)));
}
"""
RAYS_FINAL_EDGE = r"""
    vec3 q_rays = q_blur;
    if (blurRays > 0.001) {
        vec2 q_r = blurRays * p1_base() * 0.12 * max(blurRel, vec2(0.0));
        q_rays = fx_straight(sx_blur_aniso(fxb, uv, q_r, 24)).rgb;
    }
    q_effect = (q_rays * outerAmount + q_seed * innerAmount * 0.4)
             * raysBright * 0.85 * raysColor.rgb;
    if (darkRays > 0.5) {
        q_effect = q_effect * raysColor.rgb
                 - q_rays * outerAmount * raysBright * 0.5 * (vec3(1.0) - raysColor.rgb);
        q_effect = max(q_effect, vec3(0.0));
    }
"""
RAYS_FINAL = r"""
    vec3 q_rays = q_blur;
    if (blurRays > 0.001) {
        vec2 q_r = blurRays * p1_base() * 0.12 * max(blurRel, vec2(0.0));
        q_rays = fx_straight(sx_blur_aniso(fxb, uv, q_r, 24)).rgb;
    }
    vec3 q_light = (q_rays * outerAmount + q_seed * innerAmount * 0.4)
                 * raysBright * 0.7 * raysColor.rgb;
    vec3 q_dark = q_rays * outerAmount * raysDarkness * 0.35
                * (vec3(1.0) - darkColor.rgb);
    if (raysMode < 0.5) q_effect = q_light;
    else if (raysMode < 1.5) q_effect = max(q_light * 0.15 - q_dark, vec3(0.0));
    else q_effect = max(q_light - q_dark * 0.6, vec3(0.0));
"""

def rays_passes(extract_body, final_body, quality=True):
    radial = RADIAL if quality else RADIAL.replace("sx_taps(quality)", "48")
    return [
        {"glsl": EXTRACT.replace("BODY", extract_body), "scale": 0.5, "target": "fxa"},
        {"glsl": radial, "scale": 0.5, "target": "fxb", "inputs": {"fxa": "fxa"}},
        {"glsl": FINAL_GLOW.replace("BODY", final_body).replace("DARK", "0.0"),
         "inputs": {"fxa": "fxa", "fxb": "fxb"}},
    ]

# ================================================================ Glint family
def glint_params(rainbow):
    p = [L("bgLayer", "Background"), L("matteLayer", "Matte"),
         F("brightness", "Brightness", 1.0, 0.0, 20.0),
         F("hueShift", "Hue Shift", 0.0, -1.0, 1.0),
         C("scaleColors", "Scale Colors", "#FFFFFF"),
         F("brightX", "Brightness X", 1.0, 0.0, 10.0),
         F("brightY", "Brightness Y", 1.0, 0.0, 10.0),
         F("brightD1", "Brightness Diag1", 1.0, 0.0, 10.0),
         F("brightD2", "Brightness Diag2", 1.0, 0.0, 10.0),
         F("threshold", "Threshold", 0.7, 0.0, 4.0),
         C("thrAdd", "Threshold Add Color", "#000000"),
         F("thrBlur", "Threshold Blur", 0.0896, 0.0, 2.0),
         F("size", "Size", 2.0, 0.0, 20.0),
         F("sizeX", "Size X", 1.0, 0.0, 10.0),
         F("sizeY", "Size Y", 1.0, 0.0, 10.0),
         F("sizeD1", "Size Diag1", 0.75, 0.0, 10.0),
         F("sizeD2", "Size Diag2", 0.75, 0.0, 10.0)]
    if rainbow:
        p += [F("shiftOut", "Shift Out", 1.0, -5.0, 5.0),
              F("shiftRed", "Shift Red", 0.3, -5.0, 5.0),
              F("shiftBlue", "Shift Blue", -0.3, -5.0, 5.0)]
    else:
        p += [F("sizeRed", "Size Red", 0.5, 0.0, 10.0),
              F("sizeGreen", "Size Green", 1.0, 0.0, 10.0),
              F("sizeBlue", "Size Blue", 1.5, 0.0, 10.0)]
    p += [F("blurGlint", "Blur Glint", 0.0, 0.0, 2.0),
          F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0),
          F("fromAlpha", "Glint From Alpha", 0.0, 0.0, 1.0),
          F("underSource", "Glint Under Source", 0.0, 0.0, 1.0),
          F("srcOpacity", "Source Opacity", 1.0, 0.0, 1.0),
          F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
          B("invertMatte", "Invert Matte", False),
          E("matteType", "Matte Type", MATTE3, 0),
          B("expandBorders", "Expand Borders", True),
          E("opacityMode", "Opacity", OPACITY3, 1),
          B("swapDiag", "Swap Diagonals", False),
          F("blurMatte", "Blur Matte", 0.0, 0.0, 1.0),
          A("rotation", "Glint Rotation (deg)", 0),
          F("streakSharp", "Streak Sharpness", 1.6, 0.25, 6.0),
          E("showMode", "Show", ["Result", "Threshold", "Glint Only"], 0)]
    p += atmo()
    p += extras(sat=True, matte=False, combine=1, show=None, light=True,
                expand=False, edge=True, thr_soft=False)
    return p

GLINT_EXTRACT = r"""
    vec4 q_blurred = q_c;
    if (thrBlur > 0.001) {
        q_blurred = p1_straight(fx_blur_src(uv, thrBlur * p1_base() * 0.35, 24));
    }
    vec3 q_disp = fx_srgb(q_blurred.rgb);
    vec3 q_ex = sx_thresh(q_disp, threshold, thrAdd.rgb, 0.16);
    vec3 q_core = q_blurred.rgb * smoothstep(threshold, threshold + 0.16, sx_lum(q_disp));
    q_seed = q_ex * 2.2 + q_core * coreBoost;
    vec3 q_alpha_seed = vec3(max(q_c.a - threshold, 0.0) * 2.2);
    q_seed = mix(q_seed, q_alpha_seed, clamp(fromAlpha, 0.0, 1.0));
"""

def streak_pass(dirs):
    # dirs: list of (dir_expr, size_id, bright_id)
    body = ""
    for d, s, b in dirs:
        body += f"""
    {{
        vec2 q_dir = fx_rot(normalize({d}), rotation);
        float q_len = size * {s} * p1_base() * 0.085;
        vec4 q_st = sx_blur_dir(fxa, uv, q_dir, q_len, q_taps);
        q_out += fx_straight(q_st).rgb * {b};
    }}"""
    return COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int q_taps = max(sx_taps(quality) / 2, 16);
    vec3 q_out = vec3(0.0);
""" + body + r"""
    float q_a = clamp(max(q_out.r, max(q_out.g, q_out.b)), 0.0, 1.0);
    return fx_out(vec4(q_out, max(q_a, 0.001)));
}
"""

GLINT_FINAL = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_seed = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 q_xy = fx_straight(textureLod(fxb, uv, 0.0)).rgb;
    vec3 q_diag = fx_straight(textureLod(fxc, uv, 0.0)).rgb;
    if (blurGlint > 0.001) {
        float q_r = blurGlint * p1_base() * 0.1;
        q_xy = mix(q_xy, fx_straight(sx_blur_aniso(fxb, uv, vec2(q_r), 16)).rgb,
                   clamp(blurGlint, 0.0, 1.0));
        q_diag = mix(q_diag, fx_straight(sx_blur_aniso(fxc, uv, vec2(q_r), 16)).rgb,
                     clamp(blurGlint, 0.0, 1.0));
    }
    vec3 q_streak = (q_xy + q_diag) * outerAmount;
    float q_l = sx_lum(q_streak);
    q_streak *= pow(clamp(q_l * 1.6, 0.001, 1.6), streakSharp - 1.0);
    BODY
    vec3 q_effect = (q_streak + q_seed * innerAmount) * brightness * 1.5 * scaleColors.rgb;
    if (abs(hueShift) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_effect, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift);
        q_effect = fx_hsv2rgb(q_hsv);
    }
    return p1_composite(uv, q_effect, q_seed, 0.0);
}
"""
GLINT_BODY = r"""
    vec3 q_sz = vec3(sizeRed, sizeGreen, sizeBlue);
    q_streak = pow(max(q_streak, vec3(0.0)), vec3(1.0) / max(q_sz, vec3(0.05)) * 0.9);
"""
RAINBOW_BODY = r"""
    // Rainbow bands along the streaks: hue cycles with streak intensity,
    // Shift Out scales the cycle, Shift Red/Blue offset the outer colours.
    float q_band = clamp(sx_lum(q_streak) * 1.8, 0.0, 1.4);
    vec3 q_rain = fx_hsv2rgb(vec3(fract(0.85 - q_band * 0.75 * shiftOut
                                        + shiftRed * 0.12 - shiftBlue * 0.12), 0.85, 1.0));
    q_streak = mix(q_streak, q_rain * sx_lum(q_streak) * 1.5, 0.82);
"""

def glint_passes(rainbow):
    d1 = ("vec2(0.7071, 0.7071)", "sizeD2" , "brightD2")  # swapped below via ids
    xy = streak_pass([("vec2(1.0, 0.0)", "sizeX", "brightX"),
                      ("vec2(0.0, 1.0)", "sizeY", "brightY")])
    # Swap Diagonals handled by choosing ids at build time is wrong; instead
    # both diag sizes/brights are referenced and swap applied in GLSL:
    diag = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int q_taps = max(sx_taps(quality) / 2, 16);
    vec3 q_out = vec3(0.0);
    float q_s1 = swapDiag > 0.5 ? sizeD2 : sizeD1;
    float q_s2 = swapDiag > 0.5 ? sizeD1 : sizeD2;
    float q_b1 = swapDiag > 0.5 ? brightD2 : brightD1;
    float q_b2 = swapDiag > 0.5 ? brightD1 : brightD2;
    {
        vec2 q_dir = fx_rot(normalize(vec2(0.7071, 0.7071)), rotation);
        q_out += fx_straight(sx_blur_dir(fxa, uv, q_dir,
                     size * q_s1 * p1_base() * 0.085, q_taps)).rgb * q_b1;
    }
    {
        vec2 q_dir = fx_rot(normalize(vec2(0.7071, -0.7071)), rotation);
        q_out += fx_straight(sx_blur_dir(fxa, uv, q_dir,
                     size * q_s2 * p1_base() * 0.085, q_taps)).rgb * q_b2;
    }
    float q_a = clamp(max(q_out.r, max(q_out.g, q_out.b)), 0.0, 1.0);
    return fx_out(vec4(q_out, max(q_a, 0.001)));
}
"""
    return [
        {"glsl": EXTRACT.replace("BODY", GLINT_EXTRACT), "scale": 0.5, "target": "fxa"},
        {"glsl": xy, "scale": 0.5, "target": "fxb", "inputs": {"fxa": "fxa"}},
        {"glsl": diag, "scale": 0.5, "target": "fxc", "inputs": {"fxa": "fxa"}},
        {"glsl": GLINT_FINAL.replace("BODY", RAINBOW_BODY if rainbow else GLINT_BODY),
         "inputs": {"fxa": "fxa", "fxb": "fxb", "fxc": "fxc"}},
    ]

# ================================================================ S_Aurora
def aurora_params():
    # Original spline points are centred coords; converted to uv here
    # (x: 0.5+0.5x, y: 0.5-0.5y). See research notes.
    return [L("maskLayer", "Mask"),
            E("mode", "Mode", ["Aurora", "Follow Path"], 0),
            P("startPt", "Start", [0.15, 0.30]),
            B("cp1On", "Point 1 Enable", False),
            P("cp1", "Control Point 1", [0.335, 0.30]),
            B("cp2On", "Point 2 Enable", True),
            P("cp2", "Control Point 2", [0.52, 0.40]),
            B("cp3On", "Point 3 Enable", True),
            P("cp3", "Control Point 3", [0.45, 0.70]),
            B("cp4On", "Point 4 Enable", False),
            P("cp4", "Control Point 4", [0.725, 0.665]),
            P("endPt", "End", [0.90, 0.75]),
            C("startColor", "Start Color", "#00CC4C"),
            C("endColor", "End Color", "#9933CC"),
            F("colorPhase", "Color Phase", 0.0, 0.0, 10.0),
            F("strokeSize", "Stroke Size", 0.25, 0.0, 3.0),
            F("brightness", "Brightness", 0.3, 0.0, 10.0),
            F("softness", "Softness", 0.075, 0.0, 2.0),
            F("softRelY", "Softness Rel Y", 10.0, 0.0, 100.0),
            I("swirlComplexity", "Swirl Complexity", 3, 1, 8),
            F("swirlMag", "Swirl Magnitude", 0.7, 0.0, 10.0),
            F("magRelY", "Magnitude Rel Y", 1.25, 0.0, 20.0),
            F("swirlFreq", "Swirl Frequency", 2.0, 0.0, 50.0),
            F("freqRelY", "Frequency Rel Y", 10.0, 0.0, 100.0),
            F("swirlSpeedX", "Swirl Speed X", 0.1, -10.0, 10.0),
            F("swirlSpeedY", "Swirl Speed Y", 0.0, -10.0, 10.0),
            F("lightBright", "Light Brightness", 1.0, 0.0, 10.0),
            P("lightPos", "Light Pos", [0.35, 0.75]),
            C("lightColor", "Light Color", "#FFFFFF"),
            F("ambientLight", "Ambient Light", 1.0, 0.0, 10.0),
            F("lightRadius", "Light Radius", 1.0, 0.0, 10.0),
            F("lightSoft", "Light Softness", 2.0, 0.0, 20.0),
            F("seed", "Seed", 0.123, 0.0, 10.0),
            F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
            E("combine", "Combine", ["Screen", "Add", "Aurora Only"], 0),
            F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0),
            E("opacityMode", "Opacity", OPACITY3, 1),
            E("maskUse", "Mask Use", ["Luma", "Alpha"], 0),
            F("maskBlur", "Blur Mask", 0.05, 0.0, 2.0),
            B("maskInvert", "Invert Mask", False),
            # deep extras
            E("quality", "Quality", QUALITY_OPTS, 2),
            F("curtainRays", "Curtain Rays", 0.65, 0.0, 2.0),
            F("rayFreq", "Ray Frequency", 26.0, 1.0, 120.0),
            F("raySharp", "Ray Sharpness", 1.8, 0.25, 6.0),
            F("curtainFade", "Curtain Fade (below)", 1.6, 0.1, 6.0),
            F("topFade", "Top Fade", 0.8, 0.1, 6.0),
            F("auroraSat", "Aurora Saturation", 1.15, 0.0, 4.0),
            A("auroraHue", "Aurora Hue Shift (deg)", 0),
            F("glowAmount", "Glow Amount", 0.7, 0.0, 3.0),
            F("flickerAmp", "Flicker Amount", 0.12, 0.0, 1.0),
            F("falloff", "Falloff", 1.0, 0.25, 3.0)]

AURORA_FIELD = r"""
vec2 au_point(float q_t) {
    vec2 q_p0 = startPt;
    vec2 q_p1 = cp1On > 0.5 ? cp1 : mix(startPt, cp2, 0.45);
    vec2 q_p2 = cp2On > 0.5 ? cp2 : mix(cp1, cp3, 0.5);
    vec2 q_p3 = cp3On > 0.5 ? cp3 : mix(cp2, endPt, 0.55);
    vec2 q_p4 = cp4On > 0.5 ? cp4 : mix(cp3, endPt, 0.55);
    vec2 q_p5 = endPt;
    float q_seg = clamp(q_t, 0.0, 0.9999) * 5.0;
    int q_i = int(floor(q_seg));
    float q_f = q_seg - float(q_i);
    vec2 q_a = q_p0; vec2 q_b = q_p1; vec2 q_c = q_p2; vec2 q_d = q_p3;
    if (q_i == 1) { q_a = q_p0; q_b = q_p1; q_c = q_p2; q_d = q_p3; }
    else if (q_i == 2) { q_a = q_p1; q_b = q_p2; q_c = q_p3; q_d = q_p4; }
    else if (q_i == 3) { q_a = q_p2; q_b = q_p3; q_c = q_p4; q_d = q_p5; }
    else if (q_i >= 4) { q_a = q_p3; q_b = q_p4; q_c = q_p5; q_d = q_p5; }
    // Catmull-Rom spline through the control points.
    return 0.5 * ((2.0 * q_b) + (-q_a + q_c) * q_f
         + (2.0 * q_a - 5.0 * q_b + 4.0 * q_c - q_d) * q_f * q_f
         + (-q_a + 3.0 * q_b - 3.0 * q_c + q_d) * q_f * q_f * q_f);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_p = uv * q_aspect;
    float q_time = aurea.time.x;
    // Swirl displacement, layered by complexity.
    int q_layers = int(floor(swirlComplexity + 0.5));
    vec2 q_disp = vec2(0.0);
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_layers) break;
        float q_sc = swirlFreq * (1.0 + float(q_i) * 0.85);
        vec2 q_np = vec2(q_p.x * q_sc, q_p.y * q_sc * max(freqRelY, 0.05) * 0.22)
                  + seed * 43.0 + float(q_i) * 19.7
                  + vec2(q_time * swirlSpeedX, q_time * swirlSpeedY) * (0.6 + float(q_i) * 0.3);
        float q_n1 = sx_fbm(q_np, 3);
        float q_n2 = sx_fbm(q_np + 27.3, 3);
        q_disp += (vec2(q_n1, q_n2) - 0.5) * (0.55 / (1.0 + float(q_i) * 0.8));
    }
    q_disp *= swirlMag * 0.16 * vec2(1.0, magRelY);
    vec2 q_q = q_p + q_disp * q_aspect;
    // Closest point on spline (32 segments).
    float q_best = 1e6; float q_best_t = 0.0; float q_sign = 1.0;
    vec2 q_prev = au_point(0.0) * q_aspect;
    int q_steps = quality > 2.5 ? 48 : (quality > 1.5 ? 36 : (quality > 0.5 ? 28 : 20));
    for (int q_i = 1; q_i <= 48; ++q_i) {
        if (q_i > q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        vec2 q_cur = au_point(q_t) * q_aspect;
        vec2 q_ab = q_cur - q_prev;
        float q_h = clamp(dot(q_q - q_prev, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
        vec2 q_closest = q_prev + q_ab * q_h;
        vec2 q_delta = q_q - q_closest;
        float q_d = length(q_delta * vec2(1.0, 1.0 / max(softRelY * 0.28, 0.2)));
        if (q_d < q_best) {
            q_best = q_d;
            q_best_t = (float(q_i - 1) + q_h) / float(q_steps);
            q_sign = sign(q_ab.x * q_delta.y - q_ab.y * q_delta.x + 0.0001);
        }
        q_prev = q_cur;
    }
    float q_width = max(strokeSize, 0.001) * (mode > 0.5 ? 0.62 : 1.0);
    float q_fade = q_sign > 0.0 ? curtainFade : topFade;
    float q_body = exp(-pow(q_best / max(q_width * q_fade, 0.004), 2.0 * falloff));
    float q_core = exp(-pow(q_best / max(q_width * 0.32, 0.003), 2.0));
    // Vertical curtain rays varying along the spline.
    float q_ray_n = sx_fbm(vec2(q_best_t * rayFreq + seed * 31.0
                                + q_time * swirlSpeedX * 2.2,
                                q_best * 2.4 - q_time * 0.14), 4);
    float q_rays = pow(clamp(q_ray_n * 1.7, 0.0, 1.6), raySharp);
    float q_curtain = q_body * mix(1.0, q_rays * 1.5, clamp(curtainRays, 0.0, 1.0));
    float q_inten = q_curtain * 0.9 + q_core * 0.85;
    q_inten *= 1.0 + flickerAmp * 0.35 * sin(q_time * 2.3 + q_best_t * 17.0 + seed * 9.0);
    vec3 q_col = mix(startColor.rgb, endColor.rgb,
                     clamp(fract(q_best_t + colorPhase * 0.25 + q_core * 0.12), 0.0, 1.0));
    q_col = sx_sat(q_col, auroraSat);
    if (abs(auroraHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_col);
        q_hsv.x = fract(q_hsv.x + auroraHue / 6.2831853);
        q_col = fx_hsv2rgb(q_hsv);
    }
    // Circular light + ambient.
    float q_ld = length((uv - lightPos) * q_aspect);
    float q_light = ambientLight
        + lightBright * exp(-pow(q_ld / max(lightRadius * 0.55, 0.02), max(lightSoft, 0.2)));
    q_col *= lightColor.rgb * q_light;
    vec3 q_out = q_col * q_inten * brightness * 3.2;
    float q_a = clamp(q_inten * brightness * 2.4, 0.0, 1.0);
    return fx_out(vec4(max(q_out, vec3(0.0)), max(q_a, 0.001)));
}
"""
AURORA_FINAL = r"""
// Finishing via sx_finish: finBrightness finContrast finSaturation finHue
// finGamma finTemp finTint finFade finGrain finGrainSize finVignette
// finVigSoft finBlend finOpacity
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_aurora = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    if (softness > 0.001 || glowAmount > 0.001) {
        float q_r = (softness * 0.55 + glowAmount * 0.03) * max(aurea.region.w, 1.0);
        vec3 q_blur = fx_straight(sx_blur_aniso(fxa, uv,
                        vec2(q_r, q_r * clamp(softRelY * 0.14, 0.25, 2.5)),
                        sx_taps(quality))).rgb;
        q_aurora = q_aurora * (1.0 - clamp(softness * 3.0, 0.0, 0.75))
                 + q_blur * (clamp(softness * 3.0, 0.0, 0.75) + glowAmount * 0.55);
    }
    float q_mask = 1.0;
    if (maskLayer_connected) {
        vec4 q_m = maskBlur > 0.001
            ? fx_blur_tex(maskLayer, uv, maskBlur * max(aurea.region.w, 1.0) * 0.25, 16)
            : textureLod(maskLayer, uv, 0.0);
        vec4 q_ms = fx_straight(q_m);
        q_mask = maskUse > 0.5 ? q_ms.a : sx_lum(q_ms.rgb);
        if (maskInvert > 0.5) q_mask = 1.0 - clamp(q_mask, 0.0, 1.0);
    }
    q_aurora *= clamp(q_mask, 0.0, 1.0);
    vec3 q_base = q_src.rgb * bgBright;
    vec3 q_res;
    if (combine > 1.5) q_res = q_aurora;
    else if (combine > 0.5) q_res = q_base + q_aurora;
    else q_res = q_base + q_aurora - q_base * clamp(q_aurora, vec3(0.0), vec3(1.0));
    float q_a = clamp(q_src.a + clamp(sx_lum(q_aurora), 0.0, 1.0) * affectAlpha
                      * (1.0 - q_src.a), 0.0, 1.0);
    if (opacityMode < 0.5) q_a = 1.0;
    else if (opacityMode > 1.5) q_res = max(q_res, q_src.rgb * q_src.a);
    return sx_finish(vec4(max(q_res, vec3(0.0)), q_a), q_src, uv);
}
"""

# ================================================================ build
def build():
    p = glow_params() + finishing()
    write_plugin("glow", "S_Glow", "Lighting",
                 "Generates glowing light from areas brighter than a threshold, with per-channel and XY glow widths.",
                 p, make_presets(p), glow_passes(GLOW_EXTRACT, GLOW_FINAL), margin=512)

    p = aura_params() + finishing()
    write_plugin("glow-aura", "S_GlowAura", "Lighting",
                 "Generates radial coloured aura lines that follow the gradient of the source clip.",
                 p, make_presets(p, [{"frequency": f, "twist": t} for f, t in
                                      [(12, 2), (20, -3), (6, 1), (4, 0.5), (16, 4), (8, 1.5),
                                       (10, 0), (24, 2), (3, 0.8), (8, 1), (14, -2), (18, 3), (28, 6)]]),
                 glow_passes(GLOW_EXTRACT, AURA_FINAL, blur=AURA_BLUR), margin=512)

    p = darks_params() + finishing()
    write_plugin("glow-darks", "S_GlowDarks", "Lighting",
                 "Areas darker than the threshold are blurred and combined back for a deep, smoky dark glow.",
                 p, make_presets(p), glow_passes(DARKS_EXTRACT, DARKS_FINAL,
                                                  width_scale="0.20", dark="1.0"), margin=512)

    p = noise_params() + finishing()
    write_plugin("glow-noise", "S_GlowNoise", "Lighting",
                 "Threshold glow attenuated by solid noise for a grainy, fizzling or sliding dusty glow.",
                 p, make_presets(p, [{"noiseFreq": f, "jitterFrames": j} for f, j in
                                      [(18, 0), (70, 2), (30, 0), (12, 0), (55, 1), (25, 0),
                                       (40, 0), (90, 3), (9, 0), (40, 0), (22, 0), (48, 2), (80, 1)]]),
                 glow_passes(GLOW_EXTRACT, NOISE_FINAL), margin=512)

    p = rings_params() + finishing()
    write_plugin("glow-rings", "S_GlowRings", "Lighting",
                 "Generates glows of coloured concentric rings around areas brighter than the threshold.",
                 p, make_presets(p, [{"ringCount": r} for r in
                                      [3, 9, 4, 2.5, 12, 5, 6, 14, 2, 5, 7, 10, 16]]),
                 glow_passes(GLOW_EXTRACT, RINGS_FINAL, width_scale="0.34"), margin=512)

    p = rays_common_params(edge=True) + finishing()
    write_plugin("edge-rays", "S_EdgeRays", "Lighting",
                 "Generates beams of light emitting from the edges of the input clip, radiating from a centre.",
                 p, make_presets(p, [{"edgeThick": t} for t in
                                      [0.04, 0.012, 0.03, 0.06, 0.018, 0.035, 0.022, 0.008,
                                       0.08, 0.022, 0.045, 0.025, 0.015]]),
                 rays_passes(EDGE_EXTRACT, RAYS_FINAL_EDGE), margin=512)

    p = rays_common_params(edge=False) + finishing()
    write_plugin("rays", "S_Rays", "Lighting",
                 "Generates beams of light emitting from the bright areas of the source clip.",
                 p, make_presets(p, [{"raysMode": m} for m in
                                      [0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2, 1, 0]]),
                 rays_passes(RAYS_EXTRACT, RAYS_FINAL, quality=False), margin=512)

    p = glint_params(rainbow=False) + finishing()
    write_plugin("glint", "S_Glint", "Lighting",
                 "Generates star-shaped glints at locations brighter than the threshold.",
                 p, make_presets(p, [{"sizeX": x, "sizeY": y} for x, y in
                                      [(1.4, 0.7), (1, 1), (1.8, 0.5), (0.6, 1.5), (1.2, 1.2),
                                       (2.2, 0.8), (1, 1), (0.8, 0.8), (1.6, 1.6), (0.9, 0.9),
                                       (1.3, 0.6), (0.7, 1.8), (2.4, 2.4)]]),
                 glint_passes(rainbow=False), margin=512)

    p = glint_params(rainbow=True) + finishing()
    write_plugin("glint-rainbow", "S_GlintRainbow", "Lighting",
                 "Generates star-shaped rainbow-coloured glints at locations brighter than the threshold.",
                 p, make_presets(p, [{"shiftOut": s} for s in
                                      [0.6, 1.8, 0.8, 0.45, 2.4, 1.0, 1.2, 2.8, 0.35, 0.9,
                                       1.5, 2.0, 3.2]]),
                 glint_passes(rainbow=True), margin=512)

    p = aurora_params() + finishing()
    write_plugin("aurora", "S_Aurora", "Lighting",
                 "Generates a two-coloured swirl of light along a user-controlled spline, like the aurora borealis.",
                 p, make_presets(p, [{"endColor": c} for c in
                                      ["#FF7AD9", "#37F4FF", "#FFB35C", "#8FC4FF", "#FF3FD4",
                                       "#FFC94D", "#F2F2F2", "#FFFFFF", "#FFE9C9", "#B07AFF",
                                       "#9A6BFF", "#2BFF9A", "#FFF3D6"]]),
                 [{"glsl": AURORA_FIELD, "scale": 0.5, "target": "fxa"},
                  {"glsl": AURORA_FINAL, "inputs": {"fxa": "fxa"}}], margin=256)


if __name__ == "__main__":
    build()
