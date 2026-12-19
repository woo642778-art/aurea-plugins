#!/usr/bin/env python3
"""Small-missing batch B: ProductionCrate LaForge / RE:VisionFX / Video Copilot
omissions found by auditing vendor lists against lx_all/rx_all/vx_all.
Writes claude-src/small_missing/<slug>/ only. Research:
docs/research/small_missing_b.md. Reuses other_b_common helpers (plug/preset/
COMMON finishing section); custom writer targets small_missing instead of
plugins/. Own maths throughout; no original code/presets/assets.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import (  # noqa: E402
    A, B, C, E, F, I, P, OWN_COMMON, OWN_FINISH, SHARED,
    descriptions, plug, preset, validate_local,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "small_missing"

# Standard deep section (after original/core controls, before the common
# finishing section appended by plug()). All functional via SM_COMMON.
STD = [
    I("seed", "Random Seed", 7, 0, 999),
    E("quality", "Quality", ["Fast (16 taps)", "Medium (32 taps)",
                              "High (48 taps)", "Ultra (64 taps)"], 1),
    E("edgeMode", "Edge Handling",
      ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
    F("softenAmount", "Soften With Source Blur (%)", 0, 0, 100),
    F("detailEnhance", "Detail Enhance (%)", 0, -100, 200),
    F("detailRadius", "Detail Radius (px)", 6, 1, 60),
    F("chromaAmount", "Chromatic Shift (px)", 0, 0, 24),
    A("chromaAngle", "Chromatic Shift Angle", 90),
    F("highlightProtect", "Highlight Protect (%)", 0, 0, 100),
    F("shadowLift", "Shadow Lift (%)", 0, 0, 100),
    F("alphaFeather", "Alpha Feather (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "Alpha", "Luma", "Edges",
                           "Split With Original"], 0),
]

STD2 = [
    F("outBlackLevel", "Output Black Level (%)", 0, -30, 60),
    F("outWhiteLevel", "Output White Level (%)", 100, 40, 200),
    F("outAlphaGain", "Output Alpha Gain (%)", 100, 0, 200),
    F("preSharpen", "Pre Sharpen (%)", 0, 0, 150),
    F("preSharpenRadius", "Pre Sharpen Radius (px)", 3, 0.5, 20),
]

SM_COMMON = r"""
int sm_taps() { return ob_taps(quality); }
vec4 sm_src(vec2 q_uv) { return fx_src(ob_edge_uv(q_uv, edgeMode)); }
vec4 sm_blur(vec2 q_uv, float q_r) {
    if (q_r < 0.5) return sm_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_rr = q_r * sqrt(q_t);
        float q_ww = exp(-2.2 * q_t);
        q_sum += sm_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rr)) * q_ww;
        q_w += q_ww;
    }
    return q_sum / max(q_w, 1e-5);
}
float sm_edge(vec2 q_uv) {
    vec2 q_d = fx_uv(vec2(1.5));
    float q_l = fx_luma(fx_straight(sm_src(q_uv)).rgb);
    float q_x = fx_luma(fx_straight(sm_src(q_uv + vec2(q_d.x, 0.0))).rgb)
              - fx_luma(fx_straight(sm_src(q_uv - vec2(q_d.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(sm_src(q_uv + vec2(0.0, q_d.y))).rgb)
              - fx_luma(fx_straight(sm_src(q_uv - vec2(0.0, q_d.y))).rgb);
    float q_a = sm_src(q_uv + vec2(q_d.x, 0.0)).a
              - sm_src(q_uv - vec2(q_d.x, 0.0)).a;
    return clamp(length(vec2(q_x, q_y)) * 2.2 + abs(q_a) + q_l * 0.0, 0.0, 1.0);
}
vec4 sm_post(vec4 q_eff, vec2 q_uv) {
    vec4 q_c = fx_straight(q_eff);
    vec4 q_src = fx_straight(sm_src(q_uv));
    if (softenAmount > 0.5) {
        vec4 q_b = fx_straight(sm_blur(q_uv, 4.0 + softenAmount * 0.22));
        q_c = mix(q_c, q_b, clamp(softenAmount * 0.01, 0.0, 1.0) * 0.85);
    }
    if (abs(detailEnhance) > 0.5) {
        vec4 q_b = fx_straight(sm_blur(q_uv, detailRadius));
        q_c.rgb += (q_src.rgb - q_b.rgb) * (detailEnhance * 0.01);
    }
    if (chromaAmount > 0.05) {
        vec2 q_off = fx_uv(fx_dir(chromaAngle) * chromaAmount);
        q_c.r += (fx_straight(sm_src(q_uv + q_off)).r - q_src.r) * 0.8;
        q_c.b += (fx_straight(sm_src(q_uv - q_off)).b - q_src.b) * 0.8;
    }
    if (shadowLift > 0.5) {
        float q_l = fx_luma(q_c.rgb);
        q_c.rgb += vec3(shadowLift * 0.01 * 0.22) * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
    }
    if (highlightProtect > 0.5) {
        float q_k = highlightProtect * 0.01;
        q_c.rgb = mix(q_c.rgb, q_c.rgb / (1.0 + max(q_c.rgb - vec3(0.75), vec3(0.0)) * 2.0), q_k);
    }
    if (alphaFeather > 0.5) {
        float q_ba = sm_blur(q_uv, 2.0 + alphaFeather * 0.16).a;
        q_c.a = mix(q_c.a, q_ba, clamp(alphaFeather * 0.01, 0.0, 1.0));
    }
    if (preSharpen > 0.5) {
        vec4 q_b2 = fx_straight(sm_blur(q_uv, preSharpenRadius));
        q_c.rgb += (q_src.rgb - q_b2.rgb) * preSharpen * 0.01 * 0.8;
    }
    float q_ob = outBlackLevel * 0.01;
    float q_ow = max(outWhiteLevel * 0.01, q_ob + 0.05);
    q_c.rgb = clamp((q_c.rgb - q_ob) / (q_ow - q_ob), 0.0, 4.0)
            * (q_ow - q_ob) + q_ob;
    q_c.a = clamp(q_c.a * outAlphaGain * 0.01, 0.0, 1.0);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) return fx_out(vec4(vec3(q_c.a), 1.0));
    if (q_v == 2) return fx_out(vec4(vec3(fx_luma(q_c.rgb)), 1.0));
    if (q_v == 3) return fx_out(vec4(vec3(sm_edge(q_uv)), 1.0));
    if (q_v == 4 && q_uv.x < 0.5) return sm_src(q_uv);
    return fx_out(q_c);
}
"""

# History helpers (only prepended for uses:["history"] effects).
SM_HIST = r"""
vec4 sm_hist(vec2 q_uv) { return textureLod(aurea_history, ob_edge_uv(q_uv, edgeMode), 0.0); }
// Coarse Lucas-Kanade flow (px/frame) from history to current frame.
vec2 sm_flow(vec2 q_uv, float q_radius_px, float q_sens) {
    vec2 q_d = fx_uv(vec2(max(q_radius_px, 1.0)));
    float q_c = fx_luma(fx_straight(sm_src(q_uv)).rgb);
    float q_h = fx_luma(fx_straight(sm_hist(q_uv)).rgb);
    float q_gx = fx_luma(fx_straight(sm_src(q_uv + vec2(q_d.x, 0.0))).rgb)
               - fx_luma(fx_straight(sm_src(q_uv - vec2(q_d.x, 0.0))).rgb);
    float q_gy = fx_luma(fx_straight(sm_src(q_uv + vec2(0.0, q_d.y))).rgb)
               - fx_luma(fx_straight(sm_src(q_uv - vec2(0.0, q_d.y))).rgb);
    float q_dt = q_c - q_h;
    vec2 q_g = vec2(q_gx, q_gy);
    float q_den = dot(q_g, q_g) + 0.004 / max(q_sens, 0.05);
    vec2 q_v = -q_g * (q_dt / q_den) * q_radius_px * 2.0;
    float q_len = length(q_v);
    float q_max = q_radius_px * 6.0;
    if (q_len > q_max) q_v *= q_max / q_len;
    return q_v;
}
vec2 sm_flow_smooth(vec2 q_uv, float q_radius_px, float q_sens, float q_smooth_px) {
    vec2 q_v = sm_flow(q_uv, q_radius_px, q_sens);
    if (q_smooth_px > 0.5) {
        vec2 q_o = fx_uv(vec2(q_smooth_px));
        q_v = (q_v * 2.0
             + sm_flow(q_uv + vec2(q_o.x, 0.0), q_radius_px, q_sens)
             + sm_flow(q_uv - vec2(q_o.x, 0.0), q_radius_px, q_sens)
             + sm_flow(q_uv + vec2(0.0, q_o.y), q_radius_px, q_sens)
             + sm_flow(q_uv - vec2(0.0, q_o.y), q_radius_px, q_sens)) / 6.0;
    }
    return q_v;
}
"""

WRAP = r"""
vec4 ob_effect_main(vec2 uv) { return sm_post(sm_core(uv), uv); }
"""

PLUGINS = []


def make(slug, name, vendor, vendor_disp, category, summary, core,
         presets, shader, margin=128, uses=None):
    assert len(presets) == 13, (slug, len(presets))
    body = SM_COMMON + (SM_HIST if uses else "") + shader + WRAP
    PLUGINS.append(plug(
        slug, name, vendor, vendor_disp, category, summary,
        core + [dict(q) for q in STD] + [dict(q) for q in STD2],
        [preset("Default")] + [preset(n, **kw) for n, kw in presets],
        [(1.0, body)], margin, uses=uses))


LX, LXD = "lxfx", "ProductionCrate"
RX, RXD = "rxfx", "RE:Vision Effects"
VX, VXD = "vxfx", "Video Copilot"

# ================= ProductionCrate LaForge omissions =================
make("color-warp", "Color Warp", LX, LXD, "ProductionCrate Generate",
     "Animated paint-style colour-warp background: domain-warped flowing "
     "pigment bands in a three-colour palette, optionally steered by the "
     "layer image so footage melts into moving paint.",
     [E("warpStyle", "Warp Style", ["Flowing Paint", "Marble Veins",
        "Liquid Swirl", "Aurora Curtain"], 0),
      F("warpAmount", "Warp Amount (%)", 65, 0, 200),
      F("warpScale", "Warp Scale (%)", 55, 5, 300),
      F("flowSpeed", "Flow Speed (%)", 40, -200, 200),
      A("flowAngle", "Flow Angle", 35),
      F("swirlAmount", "Swirl (%)", 25, -100, 100),
      P("swirlCenter", "Swirl Center", [0.5, 0.5]),
      C("colorA", "Color A", "#1B2A6B"), C("colorB", "Color B", "#E8487A"),
      C("colorC", "Color C", "#FFC24D"),
      F("bandContrast", "Band Contrast (%)", 55, 0, 100),
      F("bandSharpness", "Band Sharpness (%)", 35, 0, 100),
      F("imageInfluence", "Image Influence (%)", 35, 0, 100),
      F("imageMix", "Image Mix (%)", 25, 0, 100),
      F("detailOctaves", "Detail Octaves", 4, 1, 6),
      F("pigmentGrain", "Pigment Grain (%)", 18, 0, 100),
      F("edgeDarken", "Paint Edge Darken (%)", 30, 0, 100),
      F("glowBands", "Glowing Bands (%)", 20, 0, 100),
      F("hueCycle", "Hue Cycle Speed (%)", 0, -100, 100),
      F("alphaFromPaint", "Alpha From Paint (%)", 0, 0, 100)],
     [("Sunset Melt", dict(colorA="#2B1055", colorB="#E8487A", colorC="#FF9A3D", flowSpeed=55)),
      ("Ocean Marble", dict(warpStyle=1, colorA="#062A4A", colorB="#12808A", colorC="#DFF6F0", bandContrast=75)),
      ("Candy Swirl", dict(warpStyle=2, swirlAmount=80, colorA="#FF5DA2", colorB="#7A4DFF", colorC="#FFE45D")),
      ("Northern Lights", dict(warpStyle=3, colorA="#02121F", colorB="#18C98A", colorC="#7A5CFF", glowBands=65)),
      ("Lava Flow", dict(colorA="#1A0505", colorB="#C62B12", colorC="#FFB03A", warpAmount=95, flowSpeed=25)),
      ("Pastel Wash", dict(colorA="#A8C8EC", colorB="#F2B8D0", colorC="#FFF3C4", bandContrast=25, warpAmount=40)),
      ("Ink In Water", dict(warpStyle=1, colorA="#0B0B18", colorB="#274B8F", colorC="#E8EEF8", imageMix=0)),
      ("Psychedelic", dict(warpAmount=140, hueCycle=45, bandSharpness=70, swirlAmount=55)),
      ("Photo Melt", dict(imageInfluence=85, imageMix=70, warpAmount=45)),
      ("Slow Ambient", dict(flowSpeed=10, warpScale=30, bandContrast=35)),
      ("Neon Ribbons", dict(colorA="#050510", colorB="#00E5FF", colorC="#FF2EA6", glowBands=80, bandSharpness=65)),
      ("Earth Pigment", dict(colorA="#3A2415", colorB="#A85B2A", colorC="#E8C88A", pigmentGrain=55)),
      ("Frozen Paint", dict(flowSpeed=0, warpAmount=80, detailOctaves=6, edgeDarken=55))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_p = fx_px(uv) / max(aurea.region.y, 1.0);
    float q_t = aurea.time.x * flowSpeed * 0.01;
    vec2 q_flow = fx_dir(flowAngle) * q_t * 0.35;
    vec2 q_c = fx_px(swirlCenter) / max(aurea.region.y, 1.0);
    vec2 q_rel = q_p - q_c;
    float q_sw = swirlAmount * 0.01 * 1.6 * exp(-dot(q_rel, q_rel) * 1.4);
    q_p = q_c + fx_rot(q_rel, q_sw);
    float q_sc = warpScale * 0.01 * 2.6;
    int q_oct = int(clamp(detailOctaves, 1.0, 6.0));
    vec2 q_seed = vec2(seed * 0.37, seed * 0.91);
    vec2 q_w = vec2(fx_fbm(q_p * q_sc + q_flow + q_seed, q_oct),
                    fx_fbm(q_p * q_sc - q_flow.yx + q_seed + 7.3, q_oct)) - 0.5;
    int q_style = int(floor(warpStyle + 0.5));
    if (q_style == 3) q_w.x *= 0.25;
    if (q_style == 2) q_w = fx_rot(q_w, length(q_rel) * 2.2);
    vec2 q_q = q_p + q_w * (warpAmount * 0.01) * 0.85;
    q_q += (vec2(q_src.r - q_src.b, q_src.g - fx_luma(q_src.rgb)))
         * (imageInfluence * 0.01) * 0.35;
    float q_n = fx_fbm(q_q * q_sc * 1.35 + q_flow * 0.6 + q_seed, q_oct);
    float q_bands = q_n;
    if (q_style == 1) q_bands = abs(sin((q_q.x * 2.4 + q_n * 5.0) * 3.14159));
    if (q_style == 3) q_bands = 0.5 + 0.5 * sin(q_q.x * 9.0 + q_n * 7.0 - q_t * 2.0);
    float q_k = clamp((q_bands - 0.5) * (0.6 + bandContrast * 0.02) + 0.5, 0.0, 1.0);
    q_k = mix(q_k, smoothstep(0.35, 0.65, q_k), bandSharpness * 0.01);
    vec3 q_col = mix(colorA.rgb, colorB.rgb, smoothstep(0.0, 0.62, q_k));
    q_col = mix(q_col, colorC.rgb, smoothstep(0.55, 1.0, q_k));
    float q_edge = clamp(abs(q_k - 0.5) * 4.0, 0.0, 1.0);
    q_col *= 1.0 - (1.0 - q_edge) * edgeDarken * 0.01 * 0.45;
    q_col += colorC.rgb * pow(q_k, 6.0) * glowBands * 0.01 * 0.7;
    if (abs(hueCycle) > 0.5) q_col = ob_hue(q_col, aurea.time.x * hueCycle * 0.01);
    float q_gr = fx_hash(floor(fx_px(uv) / 2.0) + vec2(seed));
    q_col *= 1.0 + (q_gr - 0.5) * pigmentGrain * 0.01 * 0.35;
    q_col = mix(q_col, q_src.rgb, clamp(imageMix * 0.01, 0.0, 1.0) * q_src.a);
    float q_a = mix(max(q_src.a, 1.0), clamp(q_k * 1.4, 0.0, 1.0),
                    alphaFromPaint * 0.01);
    if (imageMix > 0.5) q_a = max(q_a, q_src.a * imageMix * 0.01);
    return fx_out(vec4(q_col, q_a));
}
""", margin=64)

make("dither-works", "Dither Works", LX, LXD, "ProductionCrate Stylize",
     "Creative dithering with ordered, blue-noise, halftone and line "
     "patterns, per-channel posterise levels, duotone palette mapping and "
     "pattern rotation for print and retro looks.",
     [E("pattern", "Dither Pattern", ["Ordered Bayer", "Blue Noise",
        "Halftone Dots", "Lines", "Crosshatch", "Random"], 0),
      F("cellSize", "Cell Size (px)", 4, 1, 32),
      F("levels", "Color Levels", 4, 2, 16),
      F("threshold", "Threshold (%)", 50, 0, 100),
      F("contrastPre", "Pre Contrast (%)", 110, 0, 300),
      F("gammaPre", "Pre Gamma", 1.0, 0.2, 3),
      E("colorMode", "Color Mode", ["Full Color", "Monochrome", "Duotone",
        "Tritone", "Channel Split"], 0),
      C("inkColor", "Ink Color", "#14141F"),
      C("paperColor", "Paper Color", "#F4EBD8"),
      C("midColor", "Mid Color", "#E8487A"),
      A("patternAngle", "Pattern Angle", 15),
      F("patternSoftness", "Pattern Softness (%)", 15, 0, 100),
      F("dotGain", "Dot Gain (%)", 0, -50, 100),
      F("animatePattern", "Animate Pattern (%)", 0, 0, 100),
      F("edgePreserve", "Edge Preserve (%)", 25, 0, 100),
      F("alphaDither", "Alpha Dither (%)", 0, 0, 100),
      F("mixOriginal", "Mix With Original (%)", 100, 0, 100),
      B("invertPattern", "Invert Pattern", False)],
     [("Newsprint", dict(pattern=2, cellSize=6, colorMode=1, patternAngle=45)),
      ("Game Boy", dict(pattern=0, cellSize=3, levels=4, colorMode=2, inkColor="#0F380F", paperColor="#9BBC0F", midColor="#306230")),
      ("Risograph Pink", dict(pattern=1, cellSize=3, colorMode=2, inkColor="#7A1030", paperColor="#FFF6EC", midColor="#FF5DA2")),
      ("Blueprint", dict(pattern=4, cellSize=5, colorMode=2, inkColor="#EAF4FF", paperColor="#14457A", midColor="#5DA2E8")),
      ("Retro Console", dict(pattern=0, cellSize=4, levels=3, contrastPre=140)),
      ("Fine Etching", dict(pattern=4, cellSize=3, colorMode=1, edgePreserve=70)),
      ("Pop Halftone", dict(pattern=2, cellSize=9, colorMode=4, patternAngle=22, dotGain=25)),
      ("Noir Lines", dict(pattern=3, cellSize=4, colorMode=1, patternAngle=0, contrastPre=150)),
      ("Soft Duotone", dict(pattern=1, cellSize=2, colorMode=2, patternSoftness=60, levels=8)),
      ("Poster Punch", dict(levels=3, contrastPre=160, threshold=42)),
      ("Animated Static", dict(pattern=5, animatePattern=100, cellSize=3)),
      ("Tritone Print", dict(colorMode=3, pattern=2, cellSize=7, midColor="#2A7FFF")),
      ("Ghost Print", dict(mixOriginal=55, alphaDither=60, patternSoftness=45))],
     r"""
float dw_bayer(vec2 q_cell) {
    vec2 q_m = mod(q_cell, 4.0);
    float q_v = mod(q_m.x + q_m.y * 2.0, 4.0);
    float q_w = mod(floor(q_m.x * 0.5) + floor(q_m.y * 0.5) * 2.0, 4.0);
    return (q_v * 4.0 + q_w + 0.5) / 16.0;
}
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_rot = fx_rot(q_px, patternAngle);
    float q_frame = animatePattern > 0.5
        ? floor(aurea.time.x * 12.0) * animatePattern * 0.01 : 0.0;
    vec2 q_cell = floor(q_rot / max(cellSize, 0.5));
    vec2 q_f = fract(q_rot / max(cellSize, 0.5)) - 0.5;
    int q_pat = int(floor(pattern + 0.5));
    float q_thr = 0.5;
    if (q_pat == 0) q_thr = dw_bayer(q_cell);
    else if (q_pat == 1) q_thr = fx_hash(q_cell + vec2(seed, q_frame * 17.0));
    else if (q_pat == 2) q_thr = clamp(length(q_f) * 1.9, 0.0, 1.0);
    else if (q_pat == 3) q_thr = clamp(abs(q_f.y) * 2.0, 0.0, 1.0);
    else if (q_pat == 4) q_thr = clamp(min(abs(q_f.x), abs(q_f.y)) * 2.4, 0.0, 1.0);
    else q_thr = fx_hash(q_cell * 1.7 + vec2(q_frame * 31.0, seed));
    if (invertPattern > 0.5) q_thr = 1.0 - q_thr;
    vec3 q_c = pow(max(q_src.rgb, vec3(0.0)), vec3(1.0 / max(gammaPre, 0.05)));
    q_c = (q_c - 0.18) * (contrastPre * 0.01) + 0.18;
    float q_edge = sm_edge(uv);
    float q_bias = (threshold - 50.0) * 0.01 + dotGain * 0.01 * 0.25
                 + q_edge * edgePreserve * 0.01 * 0.3;
    float q_soft = max(patternSoftness * 0.01, 0.001);
    float q_lv = max(levels - 1.0, 1.0);
    vec3 q_dith = clamp(q_c + (q_thr - 0.5 + q_bias) / q_lv, 0.0, 1.0);
    vec3 q_post = floor(q_dith * q_lv + 0.5) / q_lv;
    q_post = mix(q_post, smoothstep(q_post - q_soft * 0.2, q_post + q_soft * 0.2, q_dith),
                 patternSoftness * 0.01 * 0.5);
    float q_l = fx_luma(q_post);
    int q_mode = int(floor(colorMode + 0.5));
    vec3 q_out = q_post;
    if (q_mode == 1) q_out = mix(inkColor.rgb, paperColor.rgb, q_l);
    else if (q_mode == 2) q_out = mix(inkColor.rgb, paperColor.rgb,
                                      smoothstep(0.05, 0.95, q_l));
    else if (q_mode == 3) {
        q_out = mix(inkColor.rgb, midColor.rgb, smoothstep(0.0, 0.55, q_l));
        q_out = mix(q_out, paperColor.rgb, smoothstep(0.5, 1.0, q_l));
    } else if (q_mode == 4) {
        q_out = vec3(q_post.r, q_post.g, q_post.b);
        q_out = mix(q_out, midColor.rgb * q_l + inkColor.rgb * (1.0 - q_l), 0.25);
    }
    float q_a = q_src.a;
    if (alphaDither > 0.5)
        q_a = mix(q_a, step(q_thr, q_src.a), alphaDither * 0.01);
    q_out = mix(q_src.rgb, q_out, clamp(mixOriginal * 0.01, 0.0, 1.0));
    return fx_out(vec4(q_out, q_a));
}
""", margin=32)

make("doodle-outline", "Doodle Outline", LX, LXD, "ProductionCrate Stylize",
     "Hand-drawn scribble outlines around masked subjects: jittered "
     "multi-stroke edge tracing with pencil texture, hatch shading, "
     "optional paper background and boiling-line animation.",
     [F("strokeWidth", "Stroke Width (px)", 3, 0.5, 16),
      C("strokeColor", "Stroke Color", "#1E1E28"),
      F("strokeOpacity", "Stroke Opacity (%)", 90, 0, 100),
      F("scribbleAmount", "Scribble Amount (%)", 55, 0, 100),
      F("scribbleScale", "Scribble Scale (%)", 50, 5, 200),
      I("strokePasses", "Stroke Passes", 3, 1, 6),
      F("edgeSensitivity", "Edge Sensitivity (%)", 55, 0, 100),
      E("edgeSource", "Outline From", ["Alpha + Luma", "Alpha Only",
        "Luma Only"], 0),
      F("boilSpeed", "Boiling Line Speed (%)", 35, 0, 200),
      F("pencilTexture", "Pencil Texture (%)", 45, 0, 100),
      F("hatchAmount", "Hatch Shading (%)", 25, 0, 100),
      A("hatchAngle", "Hatch Angle", 40),
      F("hatchSpacing", "Hatch Spacing (px)", 9, 3, 40),
      F("fillAmount", "Flat Fill Amount (%)", 0, 0, 100),
      C("fillColor", "Flat Fill Color", "#FFD94D"),
      F("paperAmount", "Paper Background (%)", 0, 0, 100),
      C("paperColor", "Paper Color", "#F7F0DC"),
      F("imageMix", "Image Mix (%)", 100, 0, 100),
      F("outlineGlow", "Marker Glow (%)", 0, 0, 100)],
     [("Pencil Sketch", dict(strokeColor="#2A2A33", pencilTexture=80, hatchAmount=45, imageMix=35)),
      ("Marker Doodle", dict(strokeWidth=5, strokeColor="#101018", scribbleAmount=75, paperAmount=100, imageMix=0, fillAmount=55)),
      ("Neon Scribble", dict(strokeColor="#00E5FF", outlineGlow=80, paperAmount=0, imageMix=60)),
      ("Red Pen", dict(strokeColor="#D81F3A", strokePasses=4, scribbleAmount=85)),
      ("Comic Ink", dict(strokeWidth=4.5, edgeSensitivity=75, hatchAmount=55, fillAmount=35)),
      ("Chalkboard", dict(strokeColor="#F2F2EA", paperColor="#22352E", paperAmount=100, imageMix=15, pencilTexture=70)),
      ("Boiling Lines", dict(boilSpeed=120, scribbleAmount=90, strokePasses=5)),
      ("Minimal Outline", dict(strokeWidth=1.8, scribbleAmount=15, hatchAmount=0, strokePasses=1)),
      ("Hatch Portrait", dict(hatchAmount=85, hatchSpacing=6, imageMix=45, edgeSensitivity=65)),
      ("Sticker Doodle", dict(edgeSource=1, strokeWidth=6, fillAmount=70, fillColor="#7AE0FF")),
      ("Gold Marker", dict(strokeColor="#FFB03A", outlineGlow=45, strokeWidth=4)),
      ("Rough Storyboard", dict(paperAmount=100, imageMix=55, scribbleScale=90, pencilTexture=65)),
      ("Double Sketch", dict(strokePasses=6, scribbleAmount=100, strokeOpacity=55))],
     r"""
float dd_edge(vec2 q_uv, float q_r) {
    vec2 q_d = fx_uv(vec2(q_r));
    vec4 q_c = fx_straight(sm_src(q_uv));
    float q_e = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_o = vec2(q_i == 0 ? q_d.x : (q_i == 1 ? -q_d.x : 0.0),
                        q_i == 2 ? q_d.y : (q_i == 3 ? -q_d.y : 0.0));
        vec4 q_s = fx_straight(sm_src(q_uv + q_o));
        float q_dl = abs(fx_luma(q_s.rgb) - fx_luma(q_c.rgb));
        float q_da = abs(q_s.a - q_c.a);
        int q_mode = int(floor(edgeSource + 0.5));
        float q_v = q_mode == 1 ? q_da : (q_mode == 2 ? q_dl : max(q_da, q_dl));
        q_e = max(q_e, q_v);
    }
    return q_e;
}
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    float q_frame = floor(aurea.time.x * 8.0 * max(boilSpeed * 0.01, 0.0));
    float q_stroke = 0.0;
    int q_passes = int(clamp(float(strokePasses), 1.0, 6.0));
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_passes) break;
        vec2 q_j = (fx_hash2(vec2(float(q_i) * 13.7 + seed, q_frame)) - 0.5)
                 * scribbleAmount * 0.01 * 7.0;
        vec2 q_wob = vec2(fx_noise(fx_px(uv) * 0.012 * scribbleScale * 0.01
                                   + vec2(seed, q_frame * 3.1)),
                          fx_noise(fx_px(uv) * 0.012 * scribbleScale * 0.01
                                   + vec2(q_frame * 2.3, seed + 9.0))) - 0.5;
        vec2 q_uv = uv + fx_uv(q_j + q_wob * scribbleAmount * 0.01 * 9.0);
        float q_e = dd_edge(q_uv, strokeWidth);
        float q_thr = 1.05 - edgeSensitivity * 0.01;
        q_stroke = max(q_stroke, smoothstep(q_thr * 0.35, q_thr, q_e));
    }
    float q_tex = fx_hash(floor(fx_px(uv) / 1.5) + vec2(seed));
    q_stroke *= 1.0 - pencilTexture * 0.01 * 0.55 * q_tex;
    vec3 q_col = q_src.rgb * (imageMix * 0.01)
               + paperColor.rgb * (paperAmount * 0.01) * (1.0 - q_src.a * imageMix * 0.01);
    float q_a = max(q_src.a * imageMix * 0.01, paperAmount * 0.01);
    q_col = mix(q_col, fillColor.rgb, fillAmount * 0.01 * q_src.a);
    float q_hatch = 0.0;
    if (hatchAmount > 0.5) {
        vec2 q_rp = fx_rot(fx_px(uv), hatchAngle);
        float q_line = smoothstep(0.42, 0.5, abs(fract(q_rp.y / max(hatchSpacing, 1.0)) - 0.5));
        float q_dark = 1.0 - clamp(fx_luma(q_src.rgb) * 1.6, 0.0, 1.0);
        q_hatch = q_line * q_dark * q_src.a * hatchAmount * 0.01;
    }
    q_col = mix(q_col, strokeColor.rgb, clamp(q_hatch, 0.0, 1.0) * 0.8);
    q_col = mix(q_col, strokeColor.rgb,
                clamp(q_stroke, 0.0, 1.0) * strokeOpacity * 0.01);
    q_col += strokeColor.rgb * q_stroke * outlineGlow * 0.01 * 0.8;
    q_a = max(q_a, q_stroke * strokeOpacity * 0.01);
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=64)

make("easy-godrays", "Easy Godrays", LX, LXD, "ProductionCrate Light",
     "Fast volumetric light rays: radial occlusion blur toward a light "
     "point with threshold, decay, density, coloured shafts, dust motes "
     "and animated shimmer for window and forest light.",
     [P("lightPosition", "Light Position", [0.5, 0.32]),
      F("rayIntensity", "Ray Intensity (%)", 85, 0, 300),
      F("rayLength", "Ray Length (%)", 70, 5, 200),
      F("density", "Density (%)", 60, 0, 100),
      F("decay", "Decay (%)", 55, 0, 100),
      F("threshold", "Threshold (%)", 45, 0, 100),
      F("thresholdSoft", "Threshold Softness (%)", 30, 0, 100),
      C("rayColor", "Ray Color", "#FFE9B8"),
      F("occlusion", "Occlusion Strength (%)", 70, 0, 100),
      F("shimmer", "Shimmer (%)", 20, 0, 100),
      F("shimmerSpeed", "Shimmer Speed (%)", 40, 0, 200),
      F("dustAmount", "Dust Motes (%)", 25, 0, 100),
      F("dustSize", "Dust Size (px)", 3, 1, 12),
      F("flareCore", "Light Core Glow (%)", 45, 0, 200),
      F("coreSize", "Core Size (%)", 18, 1, 100),
      F("colorShift", "Shaft Color Shift (%)", 15, 0, 100),
      B("raysOnly", "Rays Only (Black Bg)", False),
      F("sourceDim", "Dim Source (%)", 0, 0, 90)],
     [("Window Light", dict(lightPosition=[0.78, 0.2], rayIntensity=95, dustAmount=55)),
      ("Forest Shafts", dict(lightPosition=[0.5, 0.08], rayColor="#D8FFC8", density=80, shimmer=45)),
      ("Cathedral", dict(lightPosition=[0.5, 0.25], rayIntensity=130, threshold=35, rayLength=110)),
      ("Underwater Rays", dict(rayColor="#9AE8FF", shimmer=70, shimmerSpeed=70, occlusion=45)),
      ("Sunset Burst", dict(lightPosition=[0.5, 0.62], rayColor="#FFB03A", flareCore=110, coreSize=30)),
      ("Moonbeams", dict(rayColor="#BFD4FF", rayIntensity=55, threshold=60, dustAmount=35)),
      ("Stage Spot", dict(lightPosition=[0.5, 0.05], rayIntensity=150, density=45, sourceDim=35)),
      ("Dusty Attic", dict(dustAmount=90, dustSize=4.5, rayIntensity=75)),
      ("Rays Plate", dict(raysOnly=True, rayIntensity=120)),
      ("Soft Morning", dict(rayIntensity=50, thresholdSoft=65, decay=75)),
      ("Hard Shafts", dict(thresholdSoft=8, occlusion=95, density=85, rayLength=130)),
      ("Golden Hour", dict(rayColor="#FFCF7A", colorShift=45, flareCore=80)),
      ("Eclipse Corona", dict(lightPosition=[0.5, 0.5], rayLength=160, threshold=70, rayColor="#E8EEFF"))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_dir = (lightPosition - uv) * (rayLength * 0.01);
    int q_taps = sm_taps();
    vec3 q_rays = vec3(0.0);
    float q_wsum = 0.0;
    float q_shim = 1.0 + sin(aurea.time.x * shimmerSpeed * 0.01 * 6.28318
                             + fx_hash1(seed) * 6.28318) * shimmer * 0.01 * 0.35;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(q_taps);
        vec2 q_uv = uv + q_dir * q_t * (0.35 + density * 0.01);
        vec4 q_s = fx_straight(sm_src(q_uv));
        float q_l = fx_luma(q_s.rgb) * q_s.a;
        float q_k = smoothstep(threshold * 0.01,
                               threshold * 0.01 + max(thresholdSoft * 0.01, 0.01), q_l);
        float q_occ = mix(1.0, q_k, occlusion * 0.01);
        float q_w = pow(1.0 - q_t, 0.6 + decay * 0.02) * q_occ;
        vec3 q_tint = mix(rayColor.rgb, q_s.rgb + rayColor.rgb * 0.4,
                          colorShift * 0.01);
        q_rays += q_tint * q_k * q_w;
        q_wsum += q_w;
    }
    q_rays /= max(q_wsum, 1e-4);
    q_rays *= rayIntensity * 0.01 * q_shim;
    float q_dist = length((uv - lightPosition) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    float q_core = exp(-q_dist * q_dist / max(coreSize * 0.01 * 0.22, 0.001));
    q_rays += rayColor.rgb * q_core * flareCore * 0.01 * 0.8;
    if (dustAmount > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / max(dustSize * 3.0, 1.0));
        float q_h = fx_hash(q_cell + vec2(seed, floor(aurea.time.x * 2.0)));
        float q_mote = smoothstep(0.965, 1.0, q_h)
                     * clamp(fx_luma(q_rays) * 2.0, 0.0, 1.0);
        q_rays += rayColor.rgb * q_mote * dustAmount * 0.01;
    }
    if (raysOnly > 0.5) return fx_out(vec4(q_rays, clamp(fx_luma(q_rays) + q_src.a * 0.0, 0.0, 1.0)));
    vec3 q_col = q_src.rgb * (1.0 - sourceDim * 0.01) + q_rays;
    float q_a = max(q_src.a, clamp(fx_luma(q_rays), 0.0, 1.0));
    return fx_out(vec4(q_col, q_a));
}
""", margin=256)

make("edge-blur", "Edge Blur", LX, LXD, "ProductionCrate Blur",
     "Softens only the outer boundary of keyed layers: alpha-band blur "
     "with matte expand/contract, colour decontamination and fringe "
     "cleanup while the interior stays sharp.",
     [F("blurRadius", "Edge Blur Radius (px)", 6, 0, 60),
      F("bandWidth", "Edge Band Width (px)", 14, 1, 80),
      F("matteExpand", "Expand / Contract Matte (px)", 0, -30, 30),
      F("matteGamma", "Matte Gamma", 1.0, 0.2, 3),
      F("decontaminate", "Color Decontamination (%)", 45, 0, 100),
      C("spillColor", "Spill Color", "#00B84D"),
      F("fringeClean", "Fringe Cleanup (%)", 40, 0, 100),
      F("interiorSharp", "Interior Sharpness (%)", 30, 0, 100),
      F("alphaThreshold", "Alpha Threshold (%)", 2, 0, 60),
      F("edgeGlow", "Edge Light Wrap (%)", 0, 0, 100),
      C("wrapColor", "Wrap Color", "#FFE9B8"),
      B("premultipliedFix", "Premultiply Edge Fix", True),
      F("chokeSoftness", "Choke Softness (%)", 50, 0, 100),
      E("matteView", "Matte View", ["Result", "Matte Only", "Edge Band"], 0)],
     [("Key Cleanup", dict(blurRadius=8, decontaminate=70, fringeClean=65)),
      ("Soft Portrait", dict(blurRadius=12, bandWidth=26, edgeGlow=35)),
      ("Hard Choke", dict(matteExpand=-4, blurRadius=2, chokeSoftness=25)),
      ("Expand Matte", dict(matteExpand=5, blurRadius=7, matteGamma=0.8)),
      ("Green Screen Fix", dict(spillColor="#00C853", decontaminate=90, fringeClean=80)),
      ("Blue Screen Fix", dict(spillColor="#2456E8", decontaminate=90, fringeClean=75)),
      ("Glow Rim", dict(edgeGlow=85, wrapColor="#FFCF7A", blurRadius=9)),
      ("Feathered Sticker", dict(blurRadius=16, bandWidth=34, matteGamma=1.4)),
      ("Matte Check", dict(matteView=1)),
      ("Band Check", dict(matteView=2, bandWidth=20)),
      ("Crisp Interior", dict(interiorSharp=85, blurRadius=5)),
      ("Dream Edge", dict(blurRadius=24, bandWidth=48, edgeGlow=50, wrapColor="#BFD4FF")),
      ("Threshold Clean", dict(alphaThreshold=18, fringeClean=90, decontaminate=60))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = sm_src(uv);
    vec4 q_straight = fx_straight(q_src);
    vec4 q_blur = sm_blur(uv, max(blurRadius, 0.5));
    vec4 q_band = sm_blur(uv, max(bandWidth, 1.0));
    float q_edge = clamp(4.0 * q_band.a * (1.0 - q_band.a), 0.0, 1.0);
    float q_a = q_src.a;
    if (abs(matteExpand) > 0.1) {
        vec4 q_m = sm_blur(uv, abs(matteExpand));
        q_a = matteExpand > 0.0 ? max(q_a, q_m.a) : min(q_a, q_m.a);
    }
    q_a = pow(clamp(q_a, 0.0, 1.0), 1.0 / max(matteGamma, 0.05));
    q_a = smoothstep(alphaThreshold * 0.01,
                     alphaThreshold * 0.01 + chokeSoftness * 0.01 * 0.25 + 0.001, q_a)
        * max(q_a, step(alphaThreshold * 0.01, q_a));
    vec4 q_blurS = fx_straight(q_blur);
    vec3 q_col = mix(q_straight.rgb, q_blurS.rgb, q_edge * clamp(blurRadius / 14.0, 0.0, 1.0));
    if (interiorSharp > 0.5)
        q_col += (q_straight.rgb - q_blurS.rgb) * interiorSharp * 0.01 * (1.0 - q_edge);
    float q_spill = clamp(dot(normalize(q_col + 1e-4), normalize(spillColor.rgb + 1e-4)), 0.0, 1.0);
    q_col = mix(q_col, vec3(fx_luma(q_col)), q_spill * decontaminate * 0.01 * q_edge);
    q_col *= 1.0 - fringeClean * 0.01 * q_edge * 0.25;
    q_col += wrapColor.rgb * q_edge * edgeGlow * 0.01 * 0.55;
    if (premultipliedFix > 0.5) q_col = mix(q_col, q_blurS.rgb, q_edge * 0.35);
    int q_v = int(floor(matteView + 0.5));
    if (q_v == 1) return fx_out(vec4(vec3(q_a), 1.0));
    if (q_v == 2) return fx_out(vec4(vec3(q_edge), 1.0));
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=96)

make("crates-film-grade", "Crates Film Grade", LX, LXD, "ProductionCrate Color",
     "Physical film emulation: stock curves, halation, organic grain, "
     "split toning, faded blacks, gate weave and a full colour grader "
     "in one pass.",
     [E("filmStock", "Film Stock", ["Neutral 250D", "Warm 500T",
        "Faded Print", "High Contrast B&W", "Cross Process"], 0),
      F("stockAmount", "Stock Amount (%)", 80, 0, 100),
      F("exposure", "Exposure (stops)", 0, -3, 3),
      F("halationAmt", "Halation (%)", 35, 0, 100),
      F("halationRadius", "Halation Radius (px)", 26, 2, 120),
      C("halationColor", "Halation Color", "#FF3A1E"),
      F("filmGrainAmt", "Film Grain (%)", 28, 0, 100),
      F("filmGrainSize", "Grain Size (px)", 1.6, 0.5, 6),
      F("fadeBlacks", "Faded Blacks (%)", 18, 0, 100),
      F("splitShadow", "Split Tone Shadows (%)", 25, 0, 100),
      C("shadowTint", "Shadow Tint", "#1E3A5C"),
      F("splitHighlight", "Split Tone Highlights (%)", 20, 0, 100),
      C("highlightTint", "Highlight Tint", "#FFD9A0"),
      F("colorDensity", "Color Density (%)", 55, 0, 100),
      F("gateWeave", "Gate Weave (px)", 0.6, 0, 6),
      F("dustScratch", "Dust & Scratches (%)", 8, 0, 100),
      F("flickerAmt", "Exposure Flicker (%)", 4, 0, 50),
      F("cornerFalloff", "Corner Falloff (%)", 22, 0, 100)],
     [("Kodak Warmth", dict(filmStock=1, halationAmt=55, fadeBlacks=25)),
      ("Faded Print", dict(filmStock=2, fadeBlacks=55, colorDensity=35, dustScratch=25)),
      ("Noir Stock", dict(filmStock=3, filmGrainAmt=55, cornerFalloff=45)),
      ("Cross Processed", dict(filmStock=4, colorDensity=85, splitShadow=60, shadowTint="#0E5C3A")),
      ("Clean Digital Film", dict(stockAmount=45, filmGrainAmt=12, halationAmt=18)),
      ("Halation Heavy", dict(halationAmt=90, halationRadius=55)),
      ("Super 8", dict(gateWeave=2.4, dustScratch=55, flickerAmt=18, filmGrainAmt=60, filmGrainSize=2.6)),
      ("Teal Orange Film", dict(splitShadow=70, shadowTint="#0E4A5C", splitHighlight=65, highlightTint="#FFB03A")),
      ("Bleach Bypass", dict(colorDensity=22, exposure=0.3, fadeBlacks=5)),
      ("Pastel Film", dict(fadeBlacks=45, colorDensity=40, splitHighlight=45, highlightTint="#FFC8D8")),
      ("Night Tungsten", dict(filmStock=1, exposure=-0.4, splitShadow=55, shadowTint="#16264D")),
      ("Archive Reel", dict(filmStock=2, dustScratch=70, gateWeave=1.8, flickerAmt=22)),
      ("Blockbuster", dict(colorDensity=75, halationAmt=45, cornerFalloff=35, exposure=0.2))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_frame = floor(aurea.time.x * 24.0);
    vec2 q_weave = (fx_hash2(vec2(q_frame, seed)) - 0.5) * gateWeave;
    vec4 q_src = fx_straight(sm_src(uv + fx_uv(q_weave)));
    vec3 q_c = q_src.rgb * exp2(exposure);
    int q_stock = int(floor(filmStock + 0.5));
    vec3 q_film = q_c;
    if (q_stock == 1) q_film = q_c * vec3(1.08, 1.0, 0.88);
    else if (q_stock == 2) q_film = mix(vec3(fx_luma(q_c)), q_c, 0.72) * vec3(1.03, 1.0, 0.94);
    else if (q_stock == 3) q_film = vec3(pow(clamp(fx_luma(q_c) * 1.5, 0.0, 2.0), 1.35) * 0.75);
    else if (q_stock == 4) q_film = vec3(q_c.r * 1.15, q_c.g * 1.05, q_c.b * 0.8 + q_c.g * 0.25);
    q_film = q_film / (1.0 + max(q_film - vec3(0.85), vec3(0.0)) * 1.4);
    q_c = mix(q_c, q_film, stockAmount * 0.01);
    q_c = mix(vec3(fx_luma(q_c)), q_c, 0.45 + colorDensity * 0.01);
    float q_l = fx_luma(q_c);
    q_c = mix(q_c, q_c * shadowTint.rgb * 2.2, splitShadow * 0.01 * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0));
    q_c = mix(q_c, q_c * highlightTint.rgb * 1.6, splitHighlight * 0.01 * pow(clamp(q_l, 0.0, 1.0), 2.0));
    q_c += vec3(fadeBlacks * 0.01 * 0.09) * (1.0 - clamp(q_l, 0.0, 1.0));
    if (halationAmt > 0.5) {
        vec4 q_b = fx_straight(sm_blur(uv, halationRadius));
        float q_h = smoothstep(0.55, 1.0, fx_luma(q_b.rgb));
        q_c += halationColor.rgb * q_h * halationAmt * 0.01 * 0.5;
    }
    float q_fl = 1.0 + (fx_hash1(q_frame + seed) - 0.5) * flickerAmt * 0.01 * 0.5;
    q_c *= q_fl;
    vec2 q_cell = floor(fx_px(uv) / max(filmGrainSize, 0.25));
    float q_g = fx_hash(q_cell + vec2(q_frame * 7.3, seed));
    q_c += vec3(q_g - 0.5) * filmGrainAmt * 0.01 * 0.28
         * (0.4 + 0.6 * (1.0 - clamp(q_l, 0.0, 1.0)));
    if (dustScratch > 0.5) {
        float q_scr = step(0.998 - dustScratch * 0.00012,
                           fx_hash(vec2(floor(fx_px(uv).x / 2.0), q_frame)));
        float q_dust = step(0.999 - dustScratch * 0.0002,
                            fx_hash(floor(fx_px(uv) / 3.0) + vec2(q_frame, seed)));
        q_c += vec3(q_scr * 0.25 + q_dust * 0.4) * dustScratch * 0.01;
    }
    float q_d = length(uv - 0.5) * 1.4142;
    q_c *= 1.0 - smoothstep(0.55, 1.15, q_d) * cornerFalloff * 0.01 * 0.7;
    return fx_out(vec4(q_c, q_src.a));
}
""", margin=128)

make("crates-halation", "Crates Halation", LX, LXD, "ProductionCrate Light",
     "Realistic red halation glow of physical film: multi-scale highlight "
     "bleed through the emulsion with anti-halation layer controls, "
     "diffusion and shadow protection.",
     [F("halationStrength", "Halation Strength (%)", 70, 0, 200),
      F("halationRadius", "Halation Radius (px)", 34, 2, 160),
      F("threshold", "Highlight Threshold (%)", 55, 0, 100),
      F("thresholdSoft", "Threshold Softness (%)", 30, 0, 100),
      C("halationColor", "Halation Color", "#FF2E14"),
      F("colorPurity", "Color Purity (%)", 75, 0, 100),
      F("coreSpread", "Core Spread (%)", 40, 0, 100),
      F("outerSpread", "Outer Spread (%)", 55, 0, 100),
      F("diffusion", "Diffusion (%)", 25, 0, 100),
      F("shadowProtect", "Shadow Protection (%)", 60, 0, 100),
      F("highlightBoost", "Highlight Boost (%)", 20, 0, 100),
      F("saturationProtect", "Saturation Protect (%)", 35, 0, 100),
      B("halationOnly", "Halation Only (Black Bg)", False),
      F("flickerAmt", "Emulsion Flicker (%)", 0, 0, 50),
      F("grainInGlow", "Grain In Glow (%)", 20, 0, 100)],
     [("Classic Film Red", dict(halationStrength=85, halationRadius=42)),
      ("Subtle Emulsion", dict(halationStrength=35, threshold=68, diffusion=15)),
      ("Neon Sign Bleed", dict(halationStrength=130, halationRadius=70, threshold=40)),
      ("Orange Halation", dict(halationColor="#FF7A1E", colorPurity=65)),
      ("Magenta Glow", dict(halationColor="#FF2E88", halationStrength=95)),
      ("Window Blowout", dict(threshold=45, coreSpread=75, outerSpread=85, highlightBoost=55)),
      ("Candlelight", dict(halationColor="#FF9A3D", halationRadius=26, flickerAmt=22)),
      ("Halation Plate", dict(halationOnly=True, halationStrength=110)),
      ("Tight Core", dict(coreSpread=85, outerSpread=20, halationRadius=20)),
      ("Wide Haze", dict(outerSpread=95, diffusion=65, halationRadius=90)),
      ("Protected Shadows", dict(shadowProtect=95, threshold=62)),
      ("Grainy Glow", dict(grainInGlow=75, halationStrength=90)),
      ("Blue Halation", dict(halationColor="#2E7AFF", colorPurity=80, threshold=50))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    float q_th = threshold * 0.01;
    float q_soft = max(thresholdSoft * 0.01, 0.01);
    vec4 q_core = fx_straight(sm_blur(uv, halationRadius * (0.25 + coreSpread * 0.01)));
    vec4 q_outer = fx_straight(sm_blur(uv, halationRadius * (0.6 + outerSpread * 0.014)));
    float q_hc = smoothstep(q_th, q_th + q_soft, fx_luma(q_core.rgb));
    float q_ho = smoothstep(q_th, q_th + q_soft, fx_luma(q_outer.rgb));
    vec3 q_glow = mix(q_outer.rgb, halationColor.rgb, colorPurity * 0.01) * q_ho * 0.65
                + mix(q_core.rgb, halationColor.rgb, colorPurity * 0.01) * q_hc * 0.55;
    if (diffusion > 0.5) {
        vec4 q_d = fx_straight(sm_blur(uv, halationRadius * 0.5));
        q_glow += q_d.rgb * smoothstep(q_th, q_th + q_soft, fx_luma(q_d.rgb))
                * diffusion * 0.01 * 0.4;
    }
    float q_l = fx_luma(q_src.rgb);
    q_glow *= mix(1.0, smoothstep(0.02, 0.45, q_l + fx_luma(q_glow)),
                  shadowProtect * 0.01);
    float q_sat = max(q_src.r, max(q_src.g, q_src.b)) - min(q_src.r, min(q_src.g, q_src.b));
    q_glow *= 1.0 - saturationProtect * 0.01 * clamp(q_sat, 0.0, 1.0) * 0.5;
    float q_fl = 1.0 + sin(aurea.time.x * 9.0 + seed) * flickerAmt * 0.01 * 0.3;
    q_glow *= halationStrength * 0.01 * q_fl;
    if (grainInGlow > 0.5) {
        float q_g = fx_hash(floor(fx_px(uv) / 1.6)
                            + vec2(floor(aurea.time.x * 24.0) * 5.7, seed));
        q_glow *= 1.0 + (q_g - 0.5) * grainInGlow * 0.01 * 0.6;
    }
    if (halationOnly > 0.5) return fx_out(vec4(q_glow, clamp(fx_luma(q_glow), 0.0, 1.0)));
    vec3 q_col = q_src.rgb + q_glow
               + q_src.rgb * smoothstep(q_th, 1.0, q_l) * highlightBoost * 0.01 * 0.5;
    float q_a = max(q_src.a, clamp(fx_luma(q_glow), 0.0, 1.0));
    return fx_out(vec4(q_col, q_a));
}
""", margin=192)

make("kaleidoscoper", "Kaleidoscoper", LX, LXD, "ProductionCrate Distort",
     "Psychedelic kaleidoscope mirroring with segment count, rotation, "
     "zoom, twist, source offset animation and seam blending.",
     [I("segments", "Segments", 8, 2, 32),
      P("centerPoint", "Center", [0.5, 0.5]),
      F("zoomAmt", "Zoom (%)", 100, 10, 400),
      A("rotation", "Rotation", 0),
      F("rotateSpeed", "Rotate Speed (deg/s)", 0, -180, 180),
      F("twistAmt", "Twist (%)", 0, -100, 100),
      P("sourceOffset", "Source Offset", [0.5, 0.5]),
      F("offsetDrift", "Offset Drift (%)", 0, 0, 100),
      F("mirrorBlend", "Seam Blend (%)", 20, 0, 100),
      E("mirrorMode", "Mirror Mode", ["Mirror Segments", "Repeat Segments",
        "Pinwheel"], 0),
      F("radialRepeat", "Radial Repeat (%)", 0, 0, 100),
      F("huePerSegment", "Hue Per Segment (deg)", 0, -90, 90),
      F("edgeFade", "Edge Fade (%)", 0, 0, 100),
      F("centerGlow", "Center Glow (%)", 0, 0, 100),
      B("keepAlpha", "Keep Source Alpha", False)],
     [("Classic Eight", dict(segments=8, zoomAmt=120)),
      ("Mandala", dict(segments=16, twistAmt=35, huePerSegment=12, rotateSpeed=6)),
      ("Pinwheel Spin", dict(mirrorMode=2, segments=6, rotateSpeed=45)),
      ("Tight Tunnel", dict(segments=12, zoomAmt=260, radialRepeat=60)),
      ("Slow Bloom", dict(segments=10, rotateSpeed=4, offsetDrift=35, centerGlow=40)),
      ("Rainbow Wheel", dict(segments=12, huePerSegment=30)),
      ("Minimal Quad", dict(segments=4, mirrorBlend=0, zoomAmt=90)),
      ("Crystal Shards", dict(segments=24, zoomAmt=180, twistAmt=-45)),
      ("Soft Seams", dict(mirrorBlend=85, segments=8)),
      ("Vortex", dict(twistAmt=95, segments=14, rotateSpeed=-20)),
      ("Repeat Tiles", dict(mirrorMode=1, segments=6, radialRepeat=80)),
      ("Offset Drift", dict(offsetDrift=90, sourceOffset=[0.3, 0.7], segments=9)),
      ("Edge Vignette Scope", dict(edgeFade=70, centerGlow=55, segments=10))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_rel = (uv - centerPoint) * q_aspect;
    float q_r = length(q_rel) * (100.0 / max(zoomAmt, 1.0));
    float q_ang = atan(q_rel.y, q_rel.x) - rotation
                - aurea.time.x * rotateSpeed * 0.0174533;
    q_ang += twistAmt * 0.01 * q_r * 2.4;
    float q_seg = 6.2831853 / max(float(segments), 1.0);
    float q_id = floor(q_ang / q_seg);
    float q_a = mod(q_ang, q_seg);
    int q_mode = int(floor(mirrorMode + 0.5));
    if (q_mode == 0 && mod(q_id, 2.0) > 0.5) q_a = q_seg - q_a;
    if (q_mode == 2) q_a = q_a * 0.7 + q_r * 0.6;
    float q_rr = q_r;
    if (radialRepeat > 0.5)
        q_rr = mix(q_r, abs(fract(q_r * (1.0 + radialRepeat * 0.03)) - 0.5) * 2.0 * q_r,
                   radialRepeat * 0.01);
    vec2 q_drift = vec2(sin(aurea.time.x * 0.4 + seed), cos(aurea.time.x * 0.31 + seed))
                 * offsetDrift * 0.01 * 0.18;
    vec2 q_src_uv = sourceOffset + q_drift
                  + vec2(cos(q_a), sin(q_a)) * q_rr / q_aspect;
    vec4 q_c = fx_straight(sm_src(q_src_uv));
    if (mirrorBlend > 0.5) {
        float q_seam = min(q_a, q_seg - q_a) / max(q_seg, 0.001);
        float q_k = smoothstep(0.0, 0.5, q_seam);
        vec2 q_alt = sourceOffset + q_drift
                   + vec2(cos(q_seg - q_a), sin(q_seg - q_a)) * q_rr / q_aspect;
        vec4 q_c2 = fx_straight(sm_src(q_alt));
        q_c = mix(q_c2, q_c, mix(0.5, q_k, 1.0 - mirrorBlend * 0.01));
    }
    if (abs(huePerSegment) > 0.5)
        q_c.rgb = ob_hue(q_c.rgb, q_id * huePerSegment * 0.0174533);
    q_c.rgb += vec3(centerGlow * 0.01 * 0.35) * exp(-q_r * q_r * 9.0);
    float q_a_out = keepAlpha > 0.5 ? sm_src(uv).a : max(q_c.a, 1.0 - edgeFade * 0.01);
    q_a_out *= 1.0 - smoothstep(0.6, 1.1, q_r) * edgeFade * 0.01;
    return fx_out(vec4(q_c.rgb, clamp(q_a_out, 0.0, 1.0)));
}
""", margin=64)

make("crates-lens-fog", "Crates Lens Fog", LX, LXD, "ProductionCrate Blur",
     "Vintage lens fogging: veiling diffusion from blurred highlights, "
     "contrast wash, radial falloff, chromatic aberration and warm/cool "
     "fog tint like a breathed-on or aged lens.",
     [F("fogAmount", "Fog Amount (%)", 55, 0, 100),
      F("fogRadius", "Fog Radius (px)", 42, 2, 160),
      F("highlightBleed", "Highlight Bleed (%)", 65, 0, 100),
      F("contrastWash", "Contrast Wash (%)", 35, 0, 100),
      C("fogColor", "Fog Color", "#F2E8D8"),
      F("fogTintAmt", "Fog Tint (%)", 40, 0, 100),
      F("radialFalloff", "Radial Falloff (%)", 35, 0, 100),
      P("fogCenter", "Fog Center", [0.5, 0.5]),
      F("aberration", "Chromatic Aberration (px)", 3, 0, 24),
      F("softFocus", "Soft Focus (%)", 30, 0, 100),
      F("breathPulse", "Breath Pulse (%)", 0, 0, 100),
      F("breathSpeed", "Breath Speed (Hz)", 0.25, 0, 3),
      F("condensation", "Condensation Droplets (%)", 0, 0, 100),
      F("dropletSize", "Droplet Size (px)", 14, 3, 48),
      F("shadowVeil", "Shadow Veil (%)", 30, 0, 100)],
     [("Breathed Lens", dict(fogAmount=70, breathPulse=45, condensation=35)),
      ("Vintage Portrait", dict(fogAmount=45, softFocus=55, fogColor="#FFE9D2")),
      ("Dream Sequence", dict(fogAmount=85, highlightBleed=90, fogRadius=80)),
      ("Cool Morning Fog", dict(fogColor="#D8E8F2", fogTintAmt=65, contrastWash=50)),
      ("Warm Backlight", dict(highlightBleed=95, fogColor="#FFD9A0", radialFalloff=55)),
      ("Condensation", dict(condensation=85, dropletSize=20, fogAmount=60)),
      ("Subtle Diffusion", dict(fogAmount=25, softFocus=25, aberration=1.5)),
      ("Aged Lens", dict(aberration=9, radialFalloff=75, contrastWash=45)),
      ("Night Street Fog", dict(fogColor="#BFD4FF", highlightBleed=100, shadowVeil=55)),
      ("Center Clear", dict(radialFalloff=90, fogAmount=75)),
      ("Full Wash", dict(fogAmount=100, contrastWash=80, fogRadius=110)),
      ("Breathing Slow", dict(breathPulse=80, breathSpeed=0.12)),
      ("Golden Haze", dict(fogColor="#FFCF7A", fogTintAmt=70, highlightBleed=80))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    float q_pulse = 1.0 + sin(aurea.time.x * breathSpeed * 6.28318 + seed)
                  * breathPulse * 0.01 * 0.45;
    vec2 q_rad = (uv - fogCenter);
    float q_fall = mix(1.0, smoothstep(0.05, 0.85, length(q_rad) * 1.6),
                       radialFalloff * 0.01);
    vec2 q_ca = fx_uv(q_rad * aberration * 2.0);
    vec3 q_sharp = q_src.rgb;
    if (aberration > 0.05) {
        q_sharp.r = fx_straight(sm_src(uv + q_ca)).r;
        q_sharp.b = fx_straight(sm_src(uv - q_ca)).b;
    }
    vec4 q_blur = fx_straight(sm_blur(uv, fogRadius));
    float q_hl = smoothstep(0.35, 1.0, fx_luma(q_blur.rgb));
    vec3 q_fog = mix(q_blur.rgb, fogColor.rgb, fogTintAmt * 0.01);
    float q_k = clamp(fogAmount * 0.01 * q_pulse * q_fall, 0.0, 1.0);
    vec3 q_col = mix(q_sharp, q_fog, q_k * (0.35 + 0.65 * q_hl * highlightBleed * 0.01));
    q_col = mix(q_col, q_blur.rgb, softFocus * 0.01 * 0.5 * q_fall);
    float q_l = fx_luma(q_col);
    q_col = mix(q_col, vec3(0.32) + q_col * 0.55, contrastWash * 0.01 * q_k);
    q_col += fogColor.rgb * shadowVeil * 0.01 * 0.16
           * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0) * q_fall;
    if (condensation > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / max(dropletSize, 1.0));
        vec2 q_f = fract(fx_px(uv) / max(dropletSize, 1.0)) - 0.5;
        vec2 q_o = fx_hash2(q_cell + vec2(seed)) - 0.5;
        float q_drop = smoothstep(0.32, 0.08, length(q_f - q_o * 0.5))
                     * step(0.55, fx_hash(q_cell + vec2(seed + 4.0)));
        vec4 q_refr = fx_straight(sm_src(uv + fx_uv((q_f - q_o) * dropletSize * 0.35)));
        q_col = mix(q_col, q_refr.rgb * 1.15, q_drop * condensation * 0.01 * q_fall);
    }
    return fx_out(vec4(q_col, q_src.a));
}
""", margin=160)

make("crates-object-glow", "Crates Object Glow", LX, LXD, "ProductionCrate Light",
     "Glitchy holographic outline glow for objects and text: alpha-edge "
     "contour light with RGB split, scanline shimmer, slice glitches and "
     "animated energy travel around the silhouette.",
     [F("glowStrength", "Glow Strength (%)", 80, 0, 200),
      F("glowRadius", "Glow Radius (px)", 22, 1, 100),
      C("glowColor", "Glow Color", "#37E0FF"),
      F("outlineWidth", "Outline Width (px)", 3, 0.5, 20),
      F("outlineStrength", "Outline Strength (%)", 70, 0, 100),
      E("edgeSource", "Glow From", ["Alpha Edge", "Luma Edge",
        "Alpha + Luma"], 0),
      F("rgbSplit", "RGB Split (px)", 4, 0, 30),
      F("scanlines", "Scanline Shimmer (%)", 35, 0, 100),
      F("scanlineScale", "Scanline Scale (px)", 5, 2, 24),
      F("glitchSlices", "Glitch Slices (%)", 25, 0, 100),
      F("glitchSpeed", "Glitch Speed (%)", 40, 0, 200),
      F("energyTravel", "Energy Travel (%)", 45, 0, 100),
      F("travelSpeed", "Travel Speed (%)", 50, -200, 200),
      F("flickerAmt", "Hologram Flicker (%)", 18, 0, 100),
      F("fillDim", "Dim Object Fill (%)", 0, 0, 90),
      B("glowOnly", "Glow Only (Black Bg)", False)],
     [("Holo Cyan", dict(glowColor="#37E0FF", scanlines=55)),
      ("Magenta Outline", dict(glowColor="#FF2EA6", outlineWidth=5, rgbSplit=7)),
      ("Glitch Object", dict(glitchSlices=85, glitchSpeed=90, rgbSplit=12)),
      ("Energy Rim", dict(energyTravel=90, travelSpeed=90, outlineStrength=90)),
      ("Clean Product Glow", dict(glitchSlices=0, scanlines=0, flickerAmt=0, glowStrength=60)),
      ("Neon Sign", dict(glowColor="#FF5DA2", glowRadius=36, glowStrength=130, fillDim=40)),
      ("Matrix Green", dict(glowColor="#2EFF7A", scanlineScale=4, flickerAmt=35)),
      ("Gold Outline", dict(glowColor="#FFB03A", outlineWidth=4, rgbSplit=2)),
      ("Glow Plate", dict(glowOnly=True, glowStrength=120)),
      ("Luma Contour", dict(edgeSource=1, outlineStrength=85)),
      ("Thick Aura", dict(glowRadius=60, outlineWidth=8, glowStrength=110)),
      ("Unstable Hologram", dict(flickerAmt=80, glitchSlices=60, scanlines=70)),
      ("Reverse Energy", dict(travelSpeed=-110, energyTravel=80, glowColor="#B46BFF"))],
     r"""
float og_mask(vec2 q_uv) {
    vec4 q_s = fx_straight(sm_src(q_uv));
    int q_mode = int(floor(edgeSource + 0.5));
    float q_l = smoothstep(0.12, 0.6, fx_luma(q_s.rgb)) * q_s.a;
    if (q_mode == 0) return q_s.a;
    if (q_mode == 1) return q_l;
    return max(q_s.a, q_l);
}
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_uv = uv;
    float q_row = floor(fx_px(uv).y / 26.0);
    float q_gt = floor(aurea.time.x * 10.0 * max(glitchSpeed * 0.01, 0.0));
    float q_slice = step(0.82, fx_hash(vec2(q_row, q_gt + seed)));
    q_uv.x += (fx_hash(vec2(q_row * 3.1, q_gt)) - 0.5)
            * glitchSlices * 0.01 * q_slice * 0.09;
    float q_mask = og_mask(q_uv);
    float q_blurM = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * glowRadius * sqrt(q_t));
        q_blurM += og_mask(q_uv + q_o) * exp(-2.0 * q_t);
    }
    q_blurM /= float(q_taps) * 0.42;
    float q_outline = clamp(og_mask(q_uv + fx_uv(vec2(outlineWidth, 0.0)))
                          + og_mask(q_uv - fx_uv(vec2(outlineWidth, 0.0)))
                          + og_mask(q_uv + fx_uv(vec2(0.0, outlineWidth)))
                          + og_mask(q_uv - fx_uv(vec2(0.0, outlineWidth)))
                          - q_mask * 3.2, 0.0, 1.0);
    float q_glow = clamp(q_blurM * (1.0 - q_mask * 0.55), 0.0, 1.5);
    float q_scan = 1.0 - scanlines * 0.01 * 0.5
                 * (0.5 + 0.5 * sin(fx_px(uv).y / max(scanlineScale, 1.0) * 6.28318
                                    - aurea.time.x * 6.0));
    float q_ang = atan(uv.y - 0.5, uv.x - 0.5);
    float q_travel = 1.0 + energyTravel * 0.01
                   * sin(q_ang * 3.0 - aurea.time.x * travelSpeed * 0.01 * 6.28318);
    float q_flick = 1.0 - flickerAmt * 0.01 * 0.5
                  * step(0.86, fx_hash1(floor(aurea.time.x * 18.0) + seed));
    vec3 q_light = glowColor.rgb * (q_glow * glowStrength * 0.01
                   + q_outline * outlineStrength * 0.01 * 1.3)
                 * q_scan * q_travel * q_flick;
    if (rgbSplit > 0.1) {
        q_light.r += glowColor.r * og_mask(q_uv + fx_uv(vec2(rgbSplit, 0.0)))
                   * glowStrength * 0.01 * 0.22;
        q_light.b += glowColor.b * og_mask(q_uv - fx_uv(vec2(rgbSplit, 0.0)))
                   * glowStrength * 0.01 * 0.22;
    }
    if (glowOnly > 0.5) return fx_out(vec4(q_light, clamp(fx_luma(q_light), 0.0, 1.0)));
    vec3 q_col = q_src.rgb * (1.0 - fillDim * 0.01) + q_light;
    float q_a = max(q_src.a, clamp(fx_luma(q_light), 0.0, 1.0));
    return fx_out(vec4(q_col, q_a));
}
""", margin=160)

make("perfect-screen", "Perfect Screen", LX, LXD, "ProductionCrate Stylize",
     "Realistic LCD screen simulation: RGB subpixel stripes, pixel grid, "
     "3D perspective tilt, refresh band, moire, bezel shading and edge "
     "depth-of-field blur.",
     [F("pixelSize", "Pixel Size (px)", 5, 2, 24),
      E("subpixelLayout", "Subpixel Layout", ["RGB Vertical", "BGR Vertical",
        "RGB Horizontal", "Dot Matrix"], 0),
      F("gridStrength", "Pixel Grid (%)", 55, 0, 100),
      F("tiltX", "Perspective Tilt X (%)", 0, -60, 60),
      F("tiltY", "Perspective Tilt Y (%)", 0, -60, 60),
      F("screenCurve", "Screen Curve (%)", 8, 0, 60),
      F("refreshBand", "Refresh Band (%)", 18, 0, 100),
      F("refreshSpeed", "Refresh Speed (%)", 35, -200, 200),
      F("moireAmt", "Moire (%)", 15, 0, 100),
      F("bezelShade", "Bezel Shading (%)", 30, 0, 100),
      F("edgeBlurAmt", "Edge DOF Blur (%)", 20, 0, 100),
      F("brightnessBoost", "Screen Brightness (%)", 108, 50, 200),
      C("backlightTint", "Backlight Tint", "#EAF2FF"),
      F("backlightAmt", "Backlight Tint (%)", 18, 0, 100),
      F("scanlineAmt", "Scanlines (%)", 22, 0, 100),
      F("glareAmt", "Screen Glare (%)", 16, 0, 100),
      A("glareAngle", "Glare Angle", 35)],
     [("Modern LCD", dict(pixelSize=4, gridStrength=45)),
      ("Retro Handheld", dict(pixelSize=8, subpixelLayout=3, backlightTint="#C8D8A8", backlightAmt=55)),
      ("Tilted Monitor", dict(tiltX=28, tiltY=-14, glareAmt=45, bezelShade=55)),
      ("Phone Closeup", dict(pixelSize=7, subpixelLayout=0, gridStrength=70, edgeBlurAmt=45)),
      ("CRT-ish LCD", dict(screenCurve=38, scanlineAmt=60, refreshBand=45)),
      ("BGR Panel", dict(subpixelLayout=1, pixelSize=5)),
      ("Horizontal Stripes", dict(subpixelLayout=2, pixelSize=6)),
      ("Moire Broadcast", dict(moireAmt=75, pixelSize=3.5, refreshSpeed=90)),
      ("Dark Room Screen", dict(brightnessBoost=135, bezelShade=75, glareAmt=8)),
      ("Washed Office LCD", dict(contrastWashFix=0) if False else dict(backlightAmt=45, brightnessBoost=92, glareAmt=55)),
      ("Curved Ultrawide", dict(screenCurve=25, tiltX=-18, pixelSize=4.5)),
      ("Pixel Peep", dict(pixelSize=14, gridStrength=85)),
      ("Refresh Roll", dict(refreshBand=85, refreshSpeed=140, scanlineAmt=40))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_c = uv - 0.5;
    vec2 q_uv = uv;
    q_uv.x += q_c.y * tiltX * 0.01 * 0.35;
    q_uv.y += q_c.x * tiltY * 0.01 * 0.35;
    float q_r2 = dot(q_c, q_c);
    q_uv += q_c * q_r2 * screenCurve * 0.01 * 0.9;
    vec4 q_src = fx_straight(sm_src(q_uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cell = floor(q_px / max(pixelSize, 1.0));
    vec2 q_f = fract(q_px / max(pixelSize, 1.0));
    vec2 q_cellUv = (q_cell + 0.5) * pixelSize / max(aurea.region.zw, vec2(1.0));
    vec4 q_pix = fx_straight(sm_src(q_cellUv + (q_uv - uv)));
    int q_layout = int(floor(subpixelLayout + 0.5));
    vec3 q_col = q_pix.rgb;
    float q_sub = q_layout == 2 ? q_f.y : q_f.x;
    vec3 q_mask = vec3(1.0);
    if (q_layout == 3) {
        float q_dot = smoothstep(0.5, 0.28, length(q_f - 0.5));
        q_mask = vec3(q_dot);
    } else {
        float q_idx = floor(q_sub * 3.0);
        q_mask = vec3(q_idx < 0.5 ? 1.35 : 0.25,
                      (q_idx > 0.5 && q_idx < 1.5) ? 1.35 : 0.25,
                      q_idx > 1.5 ? 1.35 : 0.25);
        if (q_layout == 1) q_mask = q_mask.bgr;
    }
    q_col *= mix(vec3(1.0), q_mask, gridStrength * 0.01);
    float q_grid = smoothstep(0.0, 0.14, min(min(q_f.x, 1.0 - q_f.x),
                                             min(q_f.y, 1.0 - q_f.y)));
    q_col *= mix(1.0, 0.35 + 0.65 * q_grid, gridStrength * 0.01);
    q_col *= brightnessBoost * 0.01;
    q_col = mix(q_col, q_col * backlightTint.rgb * 1.7, backlightAmt * 0.01);
    float q_bandPos = fract(uv.y - aurea.time.x * refreshSpeed * 0.01 * 0.25);
    q_col *= 1.0 + refreshBand * 0.01 * 0.35 * exp(-pow((q_bandPos - 0.5) * 5.0, 2.0));
    q_col *= 1.0 - scanlineAmt * 0.01 * 0.4
           * (0.5 + 0.5 * sin(q_px.y * 3.14159 / max(pixelSize * 0.5, 1.0)));
    q_col *= 1.0 + moireAmt * 0.01 * 0.3
           * sin((q_px.x + q_px.y * 0.7) * 1.9 + q_r2 * 90.0);
    float q_edge = smoothstep(0.32, 0.72, length(q_c));
    if (edgeBlurAmt > 0.5) {
        vec4 q_b = fx_straight(sm_blur(q_uv, 3.0 + edgeBlurAmt * 0.14));
        q_col = mix(q_col, q_b.rgb, q_edge * edgeBlurAmt * 0.01 * 0.8);
    }
    q_col *= 1.0 - q_edge * bezelShade * 0.01 * 0.65;
    vec2 q_gdir = fx_dir(glareAngle);
    float q_glare = pow(clamp(dot(normalize(q_c + 1e-4), q_gdir) * 0.5 + 0.5, 0.0, 1.0), 3.0);
    q_col += vec3(q_glare) * glareAmt * 0.01 * 0.32;
    return fx_out(vec4(q_col, max(q_src.a, q_pix.a)));
}
""", margin=64)

make("retro-film-essentials", "Retro Film Essentials", LX, LXD,
     "ProductionCrate Stylize",
     "Nostalgic vintage film looks: faded colour, sepia and bleach "
     "presets, scratches, dust, light leaks, gate weave, flicker and "
     "rounded frame edges.",
     [E("lookStyle", "Retro Look", ["Faded 70s", "Sepia Archive",
        "Bleach Print", "Home Movie", "Noir Reel"], 0),
      F("lookAmount", "Look Amount (%)", 80, 0, 100),
      F("fadeAmt", "Fade (%)", 35, 0, 100),
      F("sepiaAmt", "Sepia (%)", 18, 0, 100),
      F("retroGrain", "Grain (%)", 38, 0, 100),
      F("scratchAmt", "Scratches (%)", 22, 0, 100),
      F("dustAmt", "Dust (%)", 20, 0, 100),
      F("lightLeak", "Light Leak (%)", 25, 0, 100),
      C("leakColor", "Leak Color", "#FF8A3D"),
      P("leakPosition", "Leak Position", [0.92, 0.25]),
      F("gateWeave", "Gate Weave (px)", 1.2, 0, 8),
      F("flickerAmt", "Flicker (%)", 12, 0, 60),
      F("frameRound", "Rounded Frame (%)", 18, 0, 100),
      F("frameLine", "Frame Line (%)", 0, 0, 100),
      F("jitterAmt", "Vertical Jitter (%)", 8, 0, 100),
      F("colorShiftAmt", "Color Shift (%)", 20, 0, 100)],
     [("Faded Seventies", dict(lookStyle=0, fadeAmt=55, lightLeak=40)),
      ("Sepia Archive", dict(lookStyle=1, sepiaAmt=85, dustAmt=55, scratchAmt=50)),
      ("Bleach Print", dict(lookStyle=2, fadeAmt=12, retroGrain=50)),
      ("Home Movie", dict(lookStyle=3, gateWeave=2.6, jitterAmt=35, flickerAmt=30)),
      ("Noir Reel", dict(lookStyle=4, scratchAmt=45, frameRound=45)),
      ("Light Leak Summer", dict(lightLeak=85, leakPosition=[0.08, 0.2], fadeAmt=45)),
      ("Damaged Reel", dict(scratchAmt=90, dustAmt=85, jitterAmt=55, flickerAmt=45)),
      ("Soft Memory", dict(fadeAmt=65, retroGrain=22, frameRound=55, lightLeak=35)),
      ("Clean Retro", dict(lookAmount=45, scratchAmt=5, dustAmt=5, gateWeave=0.4)),
      ("Frame Line Reel", dict(frameLine=80, gateWeave=2.0, jitterAmt=25)),
      ("Magenta Leak", dict(leakColor="#FF2EA6", lightLeak=70, leakPosition=[0.95, 0.8])),
      ("Heavy Grain 16mm", dict(retroGrain=85, colorShiftAmt=45, fadeAmt=30)),
      ("Ghost Reel", dict(lookAmount=60, fadeAmt=80, sepiaAmt=40, frameRound=70))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_frame = floor(aurea.time.x * 18.0);
    vec2 q_weave = (fx_hash2(vec2(q_frame, seed)) - 0.5) * gateWeave;
    q_weave.y += (fx_hash1(q_frame * 3.7 + seed) - 0.5) * jitterAmt * 0.06;
    vec4 q_src = fx_straight(sm_src(uv + fx_uv(q_weave)));
    vec3 q_c = q_src.rgb;
    int q_look = int(floor(lookStyle + 0.5));
    vec3 q_styled = q_c;
    if (q_look == 0) q_styled = mix(vec3(fx_luma(q_c)), q_c, 0.68) * vec3(1.06, 0.98, 0.86);
    else if (q_look == 1) q_styled = vec3(fx_luma(q_c)) * vec3(1.12, 0.92, 0.68);
    else if (q_look == 2) q_styled = mix(vec3(fx_luma(q_c)), q_c, 0.35) * 1.12;
    else if (q_look == 3) q_styled = q_c * vec3(1.1, 1.02, 0.82) + vec3(0.03, 0.015, 0.0);
    else q_styled = vec3(pow(clamp(fx_luma(q_c) * 1.45, 0.0, 2.0), 1.3) * 0.78);
    q_c = mix(q_c, q_styled, lookAmount * 0.01);
    float q_l = fx_luma(q_c);
    q_c = mix(q_c, vec3(q_l) * vec3(1.14, 0.94, 0.7), sepiaAmt * 0.01);
    q_c += vec3(fadeAmt * 0.01 * 0.11) * (1.0 - clamp(q_l, 0.0, 1.0));
    q_c = mix(q_c, q_c * vec3(1.0 + colorShiftAmt * 0.002, 1.0,
                              1.0 - colorShiftAmt * 0.002), 0.8);
    float q_leak = exp(-dot(uv - leakPosition, uv - leakPosition) * 7.0)
                 * (0.7 + 0.3 * sin(aurea.time.x * 1.7 + seed));
    q_c += leakColor.rgb * q_leak * lightLeak * 0.01 * 0.65;
    q_c *= 1.0 + (fx_hash1(q_frame + seed * 2.0) - 0.5) * flickerAmt * 0.01 * 0.6;
    float q_g = fx_hash(floor(fx_px(uv) / 1.8) + vec2(q_frame * 6.1, seed));
    q_c += vec3(q_g - 0.5) * retroGrain * 0.01 * 0.3;
    float q_scr = step(0.997 - scratchAmt * 0.00025,
                       fx_hash(vec2(floor(fx_px(uv).x / 1.5), q_frame * 0.13)));
    q_c += vec3(q_scr * 0.35) * scratchAmt * 0.01;
    float q_dust = step(0.9985 - dustAmt * 0.0003,
                        fx_hash(floor(fx_px(uv) / 2.5) + vec2(q_frame, seed)));
    q_c = mix(q_c, vec3(0.05), q_dust * dustAmt * 0.01 * 0.8);
    if (frameLine > 0.5) {
        float q_line = smoothstep(0.012, 0.0, abs(fract(uv.y + q_frame * 0.037) - 0.02));
        q_c = mix(q_c, vec3(0.02), q_line * frameLine * 0.01);
    }
    vec2 q_d = abs(uv - 0.5) * 2.0;
    float q_corner = smoothstep(1.02, 0.82, length(max(q_d - vec2(0.72), vec2(0.0))) * 2.6);
    float q_a = q_src.a * mix(1.0, q_corner, frameRound * 0.01);
    q_c *= mix(1.0, 0.25 + 0.75 * q_corner, frameRound * 0.01);
    return fx_out(vec4(q_c, clamp(q_a, 0.0, 1.0)));
}
""", margin=64)

make("crates-vibrance", "Crates Vibrance", LX, LXD, "ProductionCrate Color",
     "Vibrant colour tinting with skin-tone protection, gamma, "
     "saturation thresholds and a shadow-to-highlight gradient map.",
     [F("vibranceAmt", "Vibrance (%)", 55, -100, 200),
      F("saturationAmt", "Saturation (%)", 100, 0, 300),
      F("skinProtect", "Skin Tone Protect (%)", 55, 0, 100),
      F("gammaAmt", "Gamma", 1.0, 0.2, 3),
      F("thresholdLo", "Saturation Threshold Low (%)", 12, 0, 100),
      F("thresholdHi", "Saturation Threshold High (%)", 78, 0, 100),
      F("gradientAmt", "Gradient Map (%)", 25, 0, 100),
      C("shadowColor", "Gradient Shadow", "#16264D"),
      C("midColor", "Gradient Mid", "#E8487A"),
      C("highlightColor", "Gradient Highlight", "#FFD94D"),
      F("tintStrength", "Tint Strength (%)", 20, 0, 100),
      C("tintColor", "Tint Color", "#FF9A3D"),
      F("highlightSat", "Highlight Saturation (%)", 100, 0, 200),
      F("shadowSat", "Shadow Saturation (%)", 100, 0, 200),
      F("colorPop", "Color Pop (%)", 25, 0, 100)],
     [("Vivid Pop", dict(vibranceAmt=95, colorPop=60, saturationAmt=118)),
      ("Skin Safe Portrait", dict(vibranceAmt=65, skinProtect=90)),
      ("Sunset Gradient", dict(gradientAmt=70, shadowColor="#2B1055", midColor="#E8487A", highlightColor="#FFC24D")),
      ("Ocean Gradient", dict(gradientAmt=65, shadowColor="#04263B", midColor="#12808A", highlightColor="#DFF6F0")),
      ("Muted Film", dict(vibranceAmt=-45, saturationAmt=72, gammaAmt=1.12)),
      ("Neon Tint", dict(tintColor="#00E5FF", tintStrength=55, vibranceAmt=80)),
      ("Warm Glow Tint", dict(tintColor="#FF8A3D", tintStrength=60, highlightSat=135)),
      ("Shadow Colour", dict(shadowSat=160, highlightSat=70, vibranceAmt=45)),
      ("Highlight Colour", dict(highlightSat=165, shadowSat=65)),
      ("Threshold Punch", dict(thresholdLo=30, thresholdHi=55, vibranceAmt=110)),
      ("Pastel Vibrance", dict(vibranceAmt=35, gammaAmt=1.25, gradientAmt=35,
                               shadowColor="#8AA8D8", midColor="#F2B8D0", highlightColor="#FFF3C4")),
      ("Mono Gradient", dict(gradientAmt=100, saturationAmt=0, shadowColor="#101018",
                             midColor="#7A7A8A", highlightColor="#F4F4F8")),
      ("Max Colour", dict(vibranceAmt=160, saturationAmt=145, colorPop=85, skinProtect=25))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec3 q_c = pow(max(q_src.rgb, vec3(0.0)), vec3(1.0 / max(gammaAmt, 0.05)));
    float q_l = fx_luma(q_c);
    float q_sat = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    float q_band = smoothstep(thresholdLo * 0.01, thresholdHi * 0.01, q_sat);
    float q_skin = clamp(1.0 - abs(q_c.r - q_c.g * 1.35) * 3.0, 0.0, 1.0)
                 * step(q_c.b, q_c.g) * step(q_c.g, q_c.r);
    float q_vib = vibranceAmt * 0.01 * (1.0 - q_band * 0.75)
                * (1.0 - q_skin * skinProtect * 0.01 * 0.8);
    float q_zone = mix(shadowSat, highlightSat, clamp(q_l, 0.0, 1.0)) * 0.01;
    q_c = mix(vec3(q_l), q_c, saturationAmt * 0.01 * q_zone * (1.0 + q_vib));
    q_c += (q_c - vec3(fx_luma(q_c))) * colorPop * 0.01 * q_band;
    vec3 q_grad = mix(shadowColor.rgb, midColor.rgb, smoothstep(0.0, 0.55, q_l));
    q_grad = mix(q_grad, highlightColor.rgb, smoothstep(0.5, 1.0, q_l));
    q_c = mix(q_c, q_grad * (0.35 + q_l * 1.15), gradientAmt * 0.01);
    q_c = mix(q_c, q_c * tintColor.rgb * 1.8, tintStrength * 0.01);
    return fx_out(vec4(q_c, q_src.a));
}
""", margin=32)

# ================= RE:VisionFX omissions =================
# Note: rx_all/motion-blur ("RX Motion Blur") and rx_all/retime ("RX Retime")
# cover the concepts but not the searchable original names; these implement
# ReelSmart Motion Blur / Twixtor under their original names.
make("twixtor", "Twixtor", RX, RXD, "RE:Vision Time",
     "Slow-motion frame interpolation approximated from the previous "
     "frame: optical-flow warping toward an in-between frame with "
     "occlusion blending and optional motion blur. Needs sequential "
     "playback; not a true multi-frame tracker.",
     [F("speedPct", "Speed (%)", 25, 1, 400),
      F("framePosition", "Frame Position (%)", 50, 0, 100),
      E("interpMode", "Interpolation", ["Motion Warp", "Blend",
        "Nearest Frame", "Motion Weighted"], 0),
      F("motionSensitivity", "Motion Sensitivity (%)", 60, 0, 100),
      F("vectorDetail", "Vector Detail (px)", 4, 1, 24),
      F("vectorSmooth", "Vector Smoothing (px)", 8, 0, 48),
      F("warpingAmt", "Warping (%)", 80, 0, 100),
      F("occlusionBlend", "Occlusion Blending (%)", 55, 0, 100),
      F("maxMotion", "Maximum Motion (px)", 96, 8, 512),
      F("motionBlurAmt", "Motion Blur (%)", 30, 0, 100),
      F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720),
      F("foregroundProtect", "Foreground Protect (%)", 40, 0, 100),
      F("backgroundProtect", "Background Protect (%)", 30, 0, 100),
      B("invertDirection", "Invert Direction", False),
      E("vectorView", "Vector View", ["Result", "Motion Vectors",
        "Occlusion Map"], 0)],
     [("Quarter Speed", dict(speedPct=25, framePosition=50)),
      ("Ten Percent Slow-Mo", dict(speedPct=10, warpingAmt=95, vectorSmooth=14)),
      ("Speed Ramp Frame", dict(speedPct=60, framePosition=35, motionBlurAmt=55)),
      ("Fast Forward Smooth", dict(speedPct=200, framePosition=50, interpMode=3)),
      ("Blend Safe", dict(interpMode=1, occlusionBlend=80)),
      ("Nearest Punch", dict(interpMode=2, motionBlurAmt=0)),
      ("High Motion Sport", dict(maxMotion=260, motionSensitivity=85, vectorDetail=2)),
      ("Fine Detail", dict(vectorDetail=1.5, vectorSmooth=3, warpingAmt=90)),
      ("Smooth Vectors", dict(vectorSmooth=32, occlusionBlend=75)),
      ("Shutter Blur Slow-Mo", dict(motionBlurAmt=85, shutterAngle=360)),
      ("Foreground Locked", dict(foregroundProtect=90, backgroundProtect=20)),
      ("Vector Debug", dict(vectorView=1)),
      ("Occlusion Debug", dict(vectorView=2, occlusionBlend=90))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_cur = fx_straight(sm_src(uv));
    vec4 q_prev = fx_straight(sm_hist(uv));
    float q_t = clamp(framePosition * 0.01, 0.0, 1.0);
    q_t = mix(q_t, 1.0 - q_t, invertDirection > 0.5 ? 1.0 : 0.0);
    q_t *= clamp(100.0 / max(speedPct, 1.0), 0.25, 4.0) * 0.25 + 0.75;
    q_t = clamp(q_t, 0.0, 1.0);
    vec2 q_v = sm_flow_smooth(uv, vectorDetail, 0.2 + motionSensitivity * 0.02,
                              vectorSmooth);
    float q_len = length(q_v);
    if (q_len > maxMotion) q_v *= maxMotion / q_len;
    int q_vv = int(floor(vectorView + 0.5));
    if (q_vv == 1) return fx_out(vec4(vec3(0.5) + vec3(q_v.x, q_v.y, 0.0)
                                      / max(maxMotion, 1.0), 1.0));
    float q_occ = clamp(abs(fx_luma(q_cur.rgb) - fx_luma(q_prev.rgb)) * 2.4, 0.0, 1.0);
    if (q_vv == 2) return fx_out(vec4(vec3(q_occ), 1.0));
    int q_mode = int(floor(interpMode + 0.5));
    vec4 q_out;
    if (q_mode == 2) {
        q_out = q_t < 0.5 ? q_prev : q_cur;
    } else if (q_mode == 1) {
        q_out = mix(q_prev, q_cur, q_t);
    } else {
        vec2 q_warp = q_v * warpingAmt * 0.01;
        vec4 q_a = fx_straight(sm_hist(uv - fx_uv(q_warp * q_t)));
        vec4 q_b = fx_straight(sm_src(uv + fx_uv(q_warp * (1.0 - q_t))));
        float q_w = q_t;
        if (q_mode == 3) q_w = clamp(q_t + (q_occ - 0.5) * occlusionBlend * 0.01, 0.0, 1.0);
        float q_fg = smoothstep(0.4, 0.9, q_cur.a) * foregroundProtect * 0.01;
        float q_bg = (1.0 - q_cur.a) * backgroundProtect * 0.01;
        q_w = mix(q_w, 1.0, q_fg * 0.5);
        q_w = mix(q_w, 0.0, q_bg * 0.5);
        q_out = mix(q_a, q_b, q_w);
        q_out = mix(q_out, mix(q_prev, q_cur, q_t), q_occ * occlusionBlend * 0.01 * 0.6);
    }
    if (motionBlurAmt > 0.5 && q_len > 0.5) {
        vec3 q_acc = q_out.rgb; float q_ws = 1.0;
        int q_taps = sm_taps() / 2;
        for (int q_i = 0; q_i < 32; ++q_i) {
            if (q_i >= q_taps) break;
            float q_s = (float(q_i) / float(max(q_taps - 1, 1)) - 0.5)
                      * shutterAngle / 360.0;
            vec4 q_samp = fx_straight(sm_src(uv + fx_uv(q_v * q_s)));
            q_acc += q_samp.rgb; q_ws += 1.0;
        }
        q_out.rgb = mix(q_out.rgb, q_acc / q_ws, motionBlurAmt * 0.01);
    }
    return fx_out(q_out);
}
""", margin=128, uses=["history"])

make("reelsmart-motion-blur", "ReelSmart Motion Blur", RX, RXD,
     "RE:Vision Time",
     "Natural motion blur from per-pixel motion estimated against the "
     "previous frame, gathered along each vector with shutter control. "
     "Needs sequential playback; single-frame flow approximation.",
     [F("blurAmount", "Blur Amount (shutter)", 0.5, 0, 4),
      F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720),
      F("shutterPhase", "Shutter Phase (deg)", 0, -360, 360),
      F("motionSensitivity", "Motion Sensitivity (%)", 60, 0, 100),
      F("vectorDetail", "Vector Detail (px)", 4, 1, 24),
      F("vectorSmooth", "Vector Smoothing (px)", 8, 0, 48),
      F("maxDisplacement", "Maximum Displacement (px)", 128, 8, 512),
      F("blurQuality", "Blur Quality (%)", 70, 10, 100),
      F("foregroundProtect", "Foreground Protect (%)", 45, 0, 100),
      F("edgeProtect", "Edge Protect (%)", 40, 0, 100),
      F("zeroMotionBias", "Zero Motion Bias (%)", 10, 0, 100),
      B("invertMotion", "Invert Motion", False),
      E("vectorView", "Vector View", ["Result", "Motion Vectors",
        "Blur Amount Map"], 0)],
     [("Film Shutter", dict(blurAmount=0.5, shutterAngle=180)),
      ("Long Shutter", dict(blurAmount=1.0, shutterAngle=360)),
      ("Short Shutter Action", dict(blurAmount=0.22, shutterAngle=90)),
      ("Fast Action", dict(maxDisplacement=300, motionSensitivity=85)),
      ("Subtle Smoothing", dict(blurAmount=0.3, vectorSmooth=16)),
      ("Heavy Streaks", dict(blurAmount=2.2, shutterAngle=540, blurQuality=90)),
      ("Phase Forward", dict(shutterPhase=120, blurAmount=0.8)),
      ("Phase Backward", dict(shutterPhase=-120, blurAmount=0.8)),
      ("Foreground Locked", dict(foregroundProtect=90, edgeProtect=80)),
      ("Fine Vectors", dict(vectorDetail=1.5, vectorSmooth=3)),
      ("Zero Bias Clean", dict(zeroMotionBias=65, motionSensitivity=40)),
      ("Vector Debug", dict(vectorView=1)),
      ("Blur Map Debug", dict(vectorView=2, blurAmount=1.2))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_cur = fx_straight(sm_src(uv));
    vec2 q_v = sm_flow_smooth(uv, vectorDetail, 0.2 + motionSensitivity * 0.02,
                              vectorSmooth);
    if (invertMotion > 0.5) q_v = -q_v;
    float q_len = length(q_v);
    if (q_len > maxDisplacement) q_v *= maxDisplacement / q_len;
    q_v *= 1.0 - zeroMotionBias * 0.01 * exp(-q_len * 0.12);
    int q_vv = int(floor(vectorView + 0.5));
    if (q_vv == 1) return fx_out(vec4(vec3(0.5) + vec3(q_v.x, q_v.y, 0.0)
                                      / max(maxDisplacement, 1.0), 1.0));
    float q_amt = blurAmount * shutterAngle / 180.0;
    if (q_vv == 2) return fx_out(vec4(vec3(clamp(length(q_v) * q_amt
                                      / max(maxDisplacement, 1.0), 0.0, 1.0)), 1.0));
    vec2 q_blurVec = q_v * q_amt;
    float q_phase = shutterPhase / 360.0;
    int q_taps = int(clamp(float(sm_taps()) * blurQuality * 0.01, 4.0, 64.0));
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_s = float(q_i) / float(max(q_taps - 1, 1)) - 0.5 + q_phase;
        vec2 q_uv = uv + fx_uv(q_blurVec * q_s);
        vec4 q_samp = fx_straight(sm_src(q_uv));
        float q_w = 1.0;
        q_w *= mix(1.0, q_samp.a, foregroundProtect * 0.01 * q_cur.a);
        q_acc += q_samp * q_w; q_ws += q_w;
    }
    vec4 q_out = q_acc / max(q_ws, 1e-4);
    float q_edge = sm_edge(uv);
    q_out = mix(q_out, q_cur, q_edge * edgeProtect * 0.01 * 0.55);
    return fx_out(q_out);
}
""", margin=192, uses=["history"])

make("re-grade", "RE:Grade", RX, RXD, "RE:Vision Color",
     "Colour restoration grader: black/white point recovery, lift gamma "
     "gain, white balance, channel gains, highlight and shadow recovery "
     "for otherwise unusable footage.",
     [F("blackPoint", "Black Point (%)", 0, -50, 80),
      F("whitePoint", "White Point (%)", 100, 20, 200),
      F("liftAmt", "Lift (%)", 0, -50, 50),
      F("gammaAmt", "Gamma", 1.0, 0.2, 3),
      F("gainAmt", "Gain (%)", 100, 0, 300),
      F("temperature", "Temperature (%)", 0, -100, 100),
      F("tintAmt", "Tint (%)", 0, -100, 100),
      F("saturationAmt", "Saturation (%)", 100, 0, 300),
      A("hueRotate", "Hue Rotate", 0),
      F("redGain", "Red Gain (%)", 100, 0, 200),
      F("greenGain", "Green Gain (%)", 100, 0, 200),
      F("blueGain", "Blue Gain (%)", 100, 0, 200),
      F("highlightRecovery", "Highlight Recovery (%)", 35, 0, 100),
      F("shadowRecovery", "Shadow Recovery (%)", 35, 0, 100),
      F("contrastCurve", "Contrast Curve (%)", 50, 0, 100),
      F("fadedFix", "Faded Footage Fix (%)", 0, 0, 100),
      F("castRemoval", "Color Cast Removal (%)", 30, 0, 100),
      C("castColor", "Cast Color", "#7A8A5C")],
     [("Restore Faded", dict(fadedFix=85, blackPoint=12, whitePoint=88, saturationAmt=135)),
      ("Highlight Rescue", dict(highlightRecovery=90, whitePoint=125, gammaAmt=1.15)),
      ("Shadow Rescue", dict(shadowRecovery=90, liftAmt=14, gammaAmt=0.85)),
      ("Warm Balance", dict(temperature=45, tintAmt=-12)),
      ("Cool Balance", dict(temperature=-45, tintAmt=10)),
      ("Green Cast Fix", dict(castColor="#5C8A4D", castRemoval=85)),
      ("Magenta Cast Fix", dict(castColor="#B45C8A", castRemoval=85)),
      ("Punchy Grade", dict(contrastCurve=85, saturationAmt=130, gainAmt=112)),
      ("Soft Grade", dict(contrastCurve=22, liftAmt=8, saturationAmt=88)),
      ("Channel Trim", dict(redGain=88, greenGain=104, blueGain=118)),
      ("Hue Shift Look", dict(hueRotate=35, saturationAmt=120)),
      ("Broadcast Legal", dict(blackPoint=6, whitePoint=94, highlightRecovery=55)),
      ("Full Restoration", dict(fadedFix=70, castRemoval=70, shadowRecovery=65,
                                highlightRecovery=65, saturationAmt=128))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec3 q_c = q_src.rgb;
    float q_bp = blackPoint * 0.01;
    float q_wp = max(whitePoint * 0.01, q_bp + 0.05);
    q_c = clamp((q_c - q_bp) / (q_wp - q_bp), 0.0, 4.0);
    q_c *= vec3(redGain, greenGain, blueGain) * 0.01;
    q_c *= vec3(1.0 + temperature * 0.0035, 1.0 - tintAmt * 0.0022,
                1.0 - temperature * 0.0035);
    vec3 q_cast = normalize(castColor.rgb + 1e-4);
    float q_castAmt = dot(normalize(q_c + 1e-4), q_cast);
    q_c = mix(q_c, q_c / max(q_cast * 1.73, vec3(0.2)),
              castRemoval * 0.01 * clamp(q_castAmt, 0.0, 1.0) * 0.6);
    float q_l = fx_luma(q_c);
    q_c += vec3(shadowRecovery * 0.01 * 0.22) * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
    q_c = mix(q_c, q_c / (1.0 + max(q_c - vec3(0.8), vec3(0.0)) * 2.2),
              highlightRecovery * 0.01);
    q_c = q_c * (gainAmt * 0.01) + vec3(liftAmt * 0.01 * 0.25);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(gammaAmt, 0.05)));
    float q_k = contrastCurve * 0.01;
    q_c = mix(q_c, q_c * q_c * (3.0 - 2.0 * clamp(q_c, 0.0, 1.0)), q_k * 0.7);
    if (fadedFix > 0.5) {
        q_c = (q_c - vec3(0.08)) * (1.0 + fadedFix * 0.01 * 0.55) + vec3(0.02);
        q_c = mix(vec3(fx_luma(q_c)), q_c, 1.0 + fadedFix * 0.01 * 0.5);
    }
    q_c = mix(vec3(fx_luma(q_c)), q_c, saturationAmt * 0.01);
    if (abs(hueRotate) > 0.001) q_c = ob_hue(q_c, hueRotate);
    return fx_out(vec4(q_c, q_src.a));
}
""", margin=32)

make("rezup", "REZup", RX, RXD, "RE:Vision Blur",
     "Resolution enhancement approximated without AI: edge-directed "
     "sharpening, detail synthesis gated by edges, denoise, ringing "
     "suppression and fractional digital zoom framing.",
     [F("scaleFactor", "Scale Factor (x)", 2.0, 0.25, 4),
      E("enhanceMode", "Mode", ["Enhance Same Size", "Digital Zoom",
        "Downscale Clean"], 0),
      F("sharpness", "Sharpness (%)", 60, 0, 200),
      F("detailAmt", "Detail Enhancement (%)", 50, 0, 200),
      F("enhanceRadius", "Detail Radius (px)", 3, 0.5, 16),
      F("denoiseAmt", "Noise Reduction (%)", 30, 0, 100),
      F("contrastAmt", "Contrast (%)", 108, 50, 200),
      F("ringingSuppress", "Ringing Suppression (%)", 55, 0, 100),
      F("edgeProtect", "Edge Protect (%)", 50, 0, 100),
      F("textureSynthesis", "Texture Synthesis (%)", 25, 0, 100),
      P("zoomCenter", "Zoom Center", [0.5, 0.5]),
      F("alphaWeight", "Alpha Weighting (%)", 60, 0, 100),
      F("hdrProtect", "HDR Highlight Protect (%)", 40, 0, 100),
      E("modelStyle", "Model Style (approx)", ["Balanced", "Sharp",
        "Smooth", "Grainy Film"], 0)],
     [("HD To UHD Feel", dict(scaleFactor=2, sharpness=75, detailAmt=70)),
      ("Digital Zoom 2x", dict(enhanceMode=1, scaleFactor=2, sharpness=65)),
      ("Digital Zoom 4x", dict(enhanceMode=1, scaleFactor=4, detailAmt=90, textureSynthesis=55)),
      ("Clean Downscale", dict(enhanceMode=2, scaleFactor=0.5, denoiseAmt=55)),
      ("Sharp Model", dict(modelStyle=1, sharpness=110, ringingSuppress=35)),
      ("Smooth Model", dict(modelStyle=2, denoiseAmt=65, sharpness=35)),
      ("Grainy Film Model", dict(modelStyle=3, textureSynthesis=70, detailAmt=60)),
      ("Noisy Source", dict(denoiseAmt=85, sharpness=45, edgeProtect=75)),
      ("Text Crisp", dict(sharpness=130, enhanceRadius=1.8, ringingSuppress=80)),
      ("Face Friendly", dict(edgeProtect=85, denoiseAmt=50, sharpness=50)),
      ("HDR Safe", dict(hdrProtect=90, contrastAmt=100)),
      ("Texture Rich", dict(textureSynthesis=90, detailAmt=85)),
      ("Gentle Enhance", dict(sharpness=30, detailAmt=25, denoiseAmt=20))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_uv = uv;
    int q_mode = int(floor(enhanceMode + 0.5));
    if (q_mode == 1) q_uv = zoomCenter + (uv - zoomCenter) / max(scaleFactor, 0.1);
    if (q_mode == 2) q_uv = zoomCenter + (uv - zoomCenter) * max(scaleFactor, 0.1);
    vec4 q_src = fx_straight(sm_src(q_uv));
    vec4 q_blur = fx_straight(sm_blur(q_uv, enhanceRadius));
    vec4 q_wide = fx_straight(sm_blur(q_uv, enhanceRadius * 3.0));
    int q_model = int(floor(modelStyle + 0.5));
    float q_sharpK = sharpness * 0.01 * (q_model == 1 ? 1.5 : (q_model == 2 ? 0.6 : 1.0));
    vec3 q_detail = (q_src.rgb - q_blur.rgb) * detailAmt * 0.01
                  + (q_blur.rgb - q_wide.rgb) * q_sharpK * 0.7;
    float q_edge = sm_edge(q_uv);
    q_detail *= mix(1.0, clamp(q_edge * 2.2, 0.0, 1.0), edgeProtect * 0.01);
    vec3 q_c = mix(q_src.rgb, q_blur.rgb, denoiseAmt * 0.01 * (1.0 - q_edge));
    q_c += q_detail;
    float q_ring = clamp(length(q_detail) * 2.0, 0.0, 1.0);
    q_c = mix(q_c, clamp(q_c, min(q_blur.rgb, q_wide.rgb) - 0.04,
                         max(q_blur.rgb, q_wide.rgb) + 0.04),
              ringingSuppress * 0.01 * q_ring);
    if (textureSynthesis > 0.5) {
        float q_n = fx_noise(fx_px(uv) * 0.55 + vec2(seed))
                  + fx_noise(fx_px(uv) * 0.16 + vec2(seed + 8.0)) * 0.6;
        float q_grainK = q_model == 3 ? 1.6 : 1.0;
        q_c += vec3(q_n - 0.8) * textureSynthesis * 0.01 * 0.09
             * clamp(q_edge * 1.8 + 0.15, 0.0, 1.0) * q_grainK;
    }
    q_c = (q_c - 0.18) * (contrastAmt * 0.01) + 0.18;
    q_c = mix(q_c, q_c / (1.0 + max(q_c - vec3(0.85), vec3(0.0)) * 1.8),
              hdrProtect * 0.01);
    float q_a = mix(q_src.a, q_blur.a, alphaWeight * 0.01 * q_edge);
    return fx_out(vec4(q_c, clamp(q_a, 0.0, 1.0)));
}
""", margin=64)

make("re-flexor", "RE:Flexor", RX, RXD, "RE:Vision Time",
     "Frame-interpolation morph transition approximated from the previous "
     "frame: flow-warped cut morph with spin, streak and swirl styles. "
     "Single-input history approximation; no face tracking.",
     [F("morphProgress", "Morph Progress (%)", 50, 0, 100),
      E("transitionStyle", "Transition Style", ["Cut Morph", "Spin",
        "Streaks", "Swirl", "View Morph Blend"], 0),
      F("warpStrength", "Warp Strength (%)", 75, 0, 150),
      F("motionSensitivity", "Motion Sensitivity (%)", 60, 0, 100),
      F("vectorDetail", "Vector Detail (px)", 4, 1, 24),
      F("vectorSmooth", "Vector Smoothing (px)", 10, 0, 48),
      P("guidePointA", "Guide Point A", [0.38, 0.45]),
      P("guidePointB", "Guide Point B", [0.62, 0.45]),
      F("guideInfluence", "Guide Influence (%)", 35, 0, 100),
      F("spinAmount", "Spin Amount (deg)", 90, -360, 360),
      F("streakAmount", "Streak Amount (%)", 55, 0, 100),
      A("streakAngle", "Streak Angle", 90),
      F("motionBlurAmt", "Motion Blur (%)", 40, 0, 100),
      F("frameRepair", "Frame Repair (%)", 0, 0, 100),
      B("autoProgress", "Auto Progress (loop)", False)],
     [("Cut Morph Half", dict(morphProgress=50)),
      ("Spin Transition", dict(transitionStyle=1, spinAmount=180, morphProgress=50)),
      ("Streak Transition", dict(transitionStyle=2, streakAmount=90)),
      ("Swirl Transition", dict(transitionStyle=3, spinAmount=240)),
      ("View Morph", dict(transitionStyle=4, guideInfluence=70)),
      ("Frame Repair", dict(frameRepair=85, morphProgress=50, warpStrength=90)),
      ("Early Morph", dict(morphProgress=25, warpStrength=60)),
      ("Late Morph", dict(morphProgress=78, warpStrength=60)),
      ("Guided Faces Approx", dict(guideInfluence=90, guidePointA=[0.42, 0.4],
                                   guidePointB=[0.58, 0.42])),
      ("Auto Loop Morph", dict(autoProgress=True, transitionStyle=1)),
      ("Hard Warp", dict(warpStrength=140, vectorSmooth=4)),
      ("Soft Warp", dict(warpStrength=45, vectorSmooth=28, motionBlurAmt=65)),
      ("Vertical Streaks", dict(transitionStyle=2, streakAngle=0, streakAmount=80))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_t = morphProgress * 0.01;
    if (autoProgress > 0.5) q_t = 0.5 + 0.5 * sin(aurea.time.x * 1.4 + seed);
    q_t = clamp(q_t, 0.0, 1.0);
    float q_ease = q_t * q_t * (3.0 - 2.0 * q_t);
    vec2 q_v = sm_flow_smooth(uv, vectorDetail, 0.2 + motionSensitivity * 0.02,
                              vectorSmooth) * warpStrength * 0.01;
    vec2 q_guide = (guidePointB - guidePointA)
                 * exp(-dot(uv - guidePointA, uv - guidePointA) * 9.0)
                 * guideInfluence * 0.01;
    int q_style = int(floor(transitionStyle + 0.5));
    vec2 q_uvA = uv - fx_uv(q_v * q_ease) - q_guide * q_ease;
    vec2 q_uvB = uv + fx_uv(q_v * (1.0 - q_ease)) + q_guide * (1.0 - q_ease);
    if (q_style == 1 || q_style == 3) {
        float q_ang = spinAmount * 0.0174533 * sin(q_ease * 3.14159)
                    * (q_style == 3 ? (1.2 - length(uv - 0.5)) : 1.0);
        q_uvA = 0.5 + fx_rot(q_uvA - 0.5, q_ang);
        q_uvB = 0.5 + fx_rot(q_uvB - 0.5, -q_ang);
    }
    vec4 q_a = fx_straight(sm_hist(q_uvA));
    vec4 q_b = fx_straight(sm_src(q_uvB));
    vec4 q_out = mix(q_a, q_b, q_ease);
    if (q_style == 2 && streakAmount > 0.5) {
        vec2 q_dir = fx_dir(streakAngle);
        vec3 q_acc = q_out.rgb; float q_ws = 1.0;
        int q_taps = sm_taps() / 2;
        for (int q_i = 0; q_i < 32; ++q_i) {
            if (q_i >= q_taps) break;
            float q_s = (float(q_i) / float(max(q_taps - 1, 1)) - 0.5)
                      * streakAmount * 0.01 * sin(q_ease * 3.14159);
            q_acc += fx_straight(sm_src(uv + fx_uv(q_dir * q_s * 140.0))).rgb;
            q_ws += 1.0;
        }
        q_out.rgb = q_acc / q_ws;
    }
    if (motionBlurAmt > 0.5) {
        vec4 q_blur = fx_straight(sm_blur(uv, 2.0 + motionBlurAmt * 0.12));
        q_out = mix(q_out, q_blur, motionBlurAmt * 0.01 * sin(q_ease * 3.14159) * 0.6);
    }
    if (frameRepair > 0.5) {
        vec4 q_mid = mix(fx_straight(sm_hist(uv - fx_uv(q_v * 0.5))),
                         fx_straight(sm_src(uv + fx_uv(q_v * 0.5))), 0.5);
        q_out = mix(q_out, q_mid, frameRepair * 0.01);
    }
    if (q_style == 4) q_out = mix(q_a, q_b, clamp(q_ease + (uv.x - 0.5) * 0.35, 0.0, 1.0));
    return fx_out(q_out);
}
""", margin=160, uses=["history"])

make("vfr2cfr", "VFR2CFR", RX, RXD, "RE:Vision Time",
     "Variable-to-constant frame-rate smoothing approximated from the "
     "previous frame: cadence blend, dejudder warp and ghost suppression. "
     "Cannot read source timestamps in AUREA.",
     [F("targetFps", "Target Frame Rate (fps)", 30, 8, 120),
      F("sourceFps", "Assumed Source Rate (fps)", 30, 8, 240),
      E("convertMode", "Conversion Mode", ["Motion Warp Blend",
        "Frame Blend", "Nearest Frame", "Shutter Blend"], 0),
      F("blendPhase", "Blend Phase (%)", 50, 0, 100),
      F("dejudderAmt", "Dejudder (%)", 65, 0, 100),
      F("ghostSuppress", "Ghost Suppression (%)", 55, 0, 100),
      F("motionSensitivity", "Motion Sensitivity (%)", 60, 0, 100),
      F("vectorDetail", "Vector Detail (px)", 4, 1, 24),
      F("vectorSmooth", "Vector Smoothing (px)", 10, 0, 48),
      F("shutterAmt", "Shutter Simulation (%)", 35, 0, 100),
      F("cadenceSmooth", "Cadence Smoothing (%)", 50, 0, 100),
      B("audioSyncBias", "Audio Sync Bias (early)", False),
      E("debugView", "Debug View", ["Result", "Blend Weight",
        "Motion Amount"], 0)],
     [("Phone 30 To 30", dict(targetFps=30, sourceFps=30)),
      ("Phone To 24 Film", dict(targetFps=24, sourceFps=30, dejudderAmt=80)),
      ("To 60 Smooth", dict(targetFps=60, sourceFps=30, convertMode=0)),
      ("Blend Safe", dict(convertMode=1, ghostSuppress=75)),
      ("Nearest Crisp", dict(convertMode=2, shutterAmt=0)),
      ("Shutter Blend", dict(convertMode=3, shutterAmt=80)),
      ("Heavy Dejudder", dict(dejudderAmt=95, cadenceSmooth=85, vectorSmooth=20)),
      ("Ghost Free", dict(ghostSuppress=95, blendPhase=65)),
      ("Early Phase", dict(blendPhase=25, audioSyncBias=True)),
      ("Late Phase", dict(blendPhase=78)),
      ("Fine Vectors", dict(vectorDetail=1.5, vectorSmooth=3)),
      ("Blend Debug", dict(debugView=1)),
      ("Motion Debug", dict(debugView=2))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_cur = fx_straight(sm_src(uv));
    vec4 q_prev = fx_straight(sm_hist(uv));
    float q_ratio = clamp(targetFps / max(sourceFps, 1.0), 0.1, 8.0);
    float q_phase = clamp(blendPhase * 0.01
                        + (audioSyncBias > 0.5 ? -0.12 : 0.0)
                        + sin(aurea.time.x * targetFps * 0.5 + seed)
                          * cadenceSmooth * 0.01 * 0.06, 0.0, 1.0);
    q_phase = mix(q_phase, 0.5, cadenceSmooth * 0.01 * 0.35);
    vec2 q_v = sm_flow_smooth(uv, vectorDetail, 0.2 + motionSensitivity * 0.02,
                              vectorSmooth);
    int q_dbg = int(floor(debugView + 0.5));
    if (q_dbg == 1) return fx_out(vec4(vec3(q_phase), 1.0));
    if (q_dbg == 2) return fx_out(vec4(vec3(clamp(length(q_v) / 80.0, 0.0, 1.0)), 1.0));
    int q_mode = int(floor(convertMode + 0.5));
    vec4 q_out;
    if (q_mode == 2) {
        q_out = q_phase < 0.5 ? q_prev : q_cur;
    } else if (q_mode == 1) {
        q_out = mix(q_prev, q_cur, q_phase);
    } else {
        vec2 q_warp = q_v * dejudderAmt * 0.01 * clamp(q_ratio, 0.4, 2.0);
        vec4 q_a = fx_straight(sm_hist(uv - fx_uv(q_warp * q_phase)));
        vec4 q_b = fx_straight(sm_src(uv + fx_uv(q_warp * (1.0 - q_phase))));
        float q_occ = clamp(abs(fx_luma(q_cur.rgb) - fx_luma(q_prev.rgb)) * 2.2, 0.0, 1.0);
        float q_w = clamp(q_phase + (q_occ - 0.5) * ghostSuppress * 0.01, 0.0, 1.0);
        q_out = mix(q_a, q_b, q_w);
        if (q_mode == 3 || shutterAmt > 0.5) {
            vec3 q_acc = q_out.rgb; float q_ws = 1.0;
            int q_taps = sm_taps() / 2;
            for (int q_i = 0; q_i < 32; ++q_i) {
                if (q_i >= q_taps) break;
                float q_s = (float(q_i) / float(max(q_taps - 1, 1)) - 0.5)
                          * shutterAmt * 0.01;
                q_acc += fx_straight(sm_src(uv + fx_uv(q_v * q_s))).rgb;
                q_ws += 1.0;
            }
            q_out.rgb = mix(q_out.rgb, q_acc / q_ws, 0.35 + shutterAmt * 0.01 * 0.5);
        }
    }
    return fx_out(q_out);
}
""", margin=128, uses=["history"])

# ================= Video Copilot omissions =================
make("orb", "ORB", VX, VXD, "Video Copilot 3D",
     "3D sphere and planet generator: the layer wraps as an equirect "
     "surface map with bump, built-in illumination, terminator, "
     "atmosphere rim, environment reflection and starfield background.",
     [P("sphereCenter", "Sphere Center", [0.5, 0.5]),
      F("sphereRadius", "Radius (%)", 38, 5, 90),
      F("rotationLon", "Rotation Longitude (deg)", 0, -360, 360),
      F("rotationLat", "Rotation Latitude (deg)", 0, -85, 85),
      F("rotateSpeed", "Rotate Speed (deg/s)", 4, -90, 90),
      F("bumpAmt", "Bump Amount (%)", 45, 0, 100),
      F("diffuseAmt", "Diffuse (%)", 85, 0, 150),
      F("specularAmt", "Specular (%)", 35, 0, 150),
      F("specularSize", "Specular Size (%)", 30, 1, 100),
      A("lightAngle", "Light Angle", 55),
      F("lightElevation", "Light Elevation (%)", 35, -90, 90),
      C("lightColor", "Light Color", "#FFF2DC"),
      F("ambientAmt", "Ambient / Night Side (%)", 14, 0, 100),
      F("terminatorSoft", "Terminator Softness (%)", 35, 0, 100),
      F("atmosphereAmt", "Atmosphere (%)", 45, 0, 100),
      C("atmosphereColor", "Atmosphere Color", "#4DA6FF"),
      F("envReflection", "Environment Reflection (%)", 25, 0, 100),
      F("shadowMask", "Shadow Masking (%)", 40, 0, 100),
      F("starfieldAmt", "Starfield Background (%)", 55, 0, 100),
      F("surfaceTintAmt", "Surface Tint (%)", 0, 0, 100),
      C("surfaceTint", "Surface Tint Color", "#FFB03A")],
     [("Earth From Map", dict(atmosphereAmt=65, bumpAmt=35, rotateSpeed=3)),
      ("Mars", dict(surfaceTint="#E86A3A", surfaceTintAmt=65, atmosphereColor="#FF9A5C", atmosphereAmt=25)),
      ("Moon", dict(surfaceTint="#C8C8D2", surfaceTintAmt=55, ambientAmt=6, specularAmt=5, bumpAmt=80)),
      ("Gas Giant", dict(sphereRadius=46, atmosphereAmt=30, rotationLat=12, specularAmt=15)),
      ("Chrome Ball", dict(envReflection=95, diffuseAmt=25, specularAmt=120, specularSize=18)),
      ("Eclipse", dict(lightAngle=180, ambientAmt=4, atmosphereAmt=80, atmosphereColor="#FFCF7A")),
      ("Sunrise Terminator", dict(lightAngle=95, terminatorSoft=65, atmosphereAmt=75)),
      ("Night Side City", dict(ambientAmt=30, lightElevation=-20, atmosphereAmt=55)),
      ("Fast Spin", dict(rotateSpeed=35, bumpAmt=25)),
      ("Tilted Axis", dict(rotationLat=32, rotateSpeed=6)),
      ("Studio Sphere", dict(starfieldAmt=0, envReflection=60, specularAmt=80)),
      ("Ice Planet", dict(surfaceTint="#BFE8FF", surfaceTintAmt=60, specularAmt=90, atmosphereColor="#9AE8FF")),
      ("Lava World", dict(surfaceTint="#FF4A1E", surfaceTintAmt=70, ambientAmt=38, atmosphereColor="#FF7A1E"))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_rel = (uv - sphereCenter) * q_aspect;
    float q_rad = sphereRadius * 0.01;
    float q_d = length(q_rel) / max(q_rad, 0.01);
    vec3 q_bg = vec3(0.0);
    if (starfieldAmt > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / 3.0);
        float q_star = smoothstep(0.992, 1.0, fx_hash(q_cell + vec2(seed)));
        q_bg = vec3(q_star) * starfieldAmt * 0.01
             + vec3(0.008, 0.012, 0.03) * starfieldAmt * 0.01;
    }
    if (q_d > 1.12) return fx_out(vec4(q_bg, max(starfieldAmt * 0.01, 0.0)));
    vec2 q_disc = q_rel / max(q_rad, 0.01);
    float q_z = sqrt(max(1.0 - dot(q_disc, q_disc), 0.0));
    vec3 q_n = normalize(vec3(q_disc, q_z));
    float q_lon = atan(q_n.x, q_n.z)
                + (rotationLon + aurea.time.x * rotateSpeed) * 0.0174533;
    float q_lat = asin(clamp(q_n.y, -1.0, 1.0))
                + rotationLat * 0.0174533;
    vec2 q_mapUv = vec2(fract(q_lon / 6.2831853 + 0.5),
                        clamp(0.5 - q_lat / 3.14159, 0.0, 1.0));
    vec4 q_surf = fx_straight(sm_src(q_mapUv));
    vec3 q_albedo = mix(q_surf.rgb, q_surf.rgb * surfaceTint.rgb * 1.9,
                        surfaceTintAmt * 0.01);
    if (bumpAmt > 0.5) {
        vec2 q_e = vec2(0.004, 0.0);
        float q_bx = fx_luma(fx_straight(sm_src(q_mapUv + q_e.xy)).rgb)
                   - fx_luma(fx_straight(sm_src(q_mapUv - q_e.xy)).rgb);
        float q_by = fx_luma(fx_straight(sm_src(q_mapUv + q_e.yx)).rgb)
                   - fx_luma(fx_straight(sm_src(q_mapUv - q_e.yx)).rgb);
        q_n = normalize(q_n + vec3(q_bx, q_by, 0.0) * bumpAmt * 0.01 * 1.6);
    }
    vec2 q_ld = fx_dir(lightAngle);
    vec3 q_light = normalize(vec3(q_ld * cos(lightElevation * 0.0174533),
                                  sin(lightElevation * 0.0174533) + 0.35));
    float q_ndl = dot(q_n, q_light);
    float q_diff = smoothstep(-terminatorSoft * 0.01, terminatorSoft * 0.01 + 0.25, q_ndl)
                 * clamp(q_ndl, 0.0, 1.0);
    q_diff = mix(clamp(q_ndl, 0.0, 1.0), q_diff, 0.65);
    vec3 q_col = q_albedo * (ambientAmt * 0.01
               + diffuseAmt * 0.01 * q_diff) * lightColor.rgb * 1.55;
    vec3 q_half = normalize(q_light + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(clamp(dot(q_n, q_half), 0.0, 1.0),
                       8.0 + (100.0 - specularSize) * 1.6);
    q_col += lightColor.rgb * q_spec * specularAmt * 0.01 * clamp(q_ndl + 0.2, 0.0, 1.0);
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 2.6);
    q_col += atmosphereColor.rgb * q_fres * atmosphereAmt * 0.01
           * (0.25 + 0.75 * clamp(q_ndl + 0.45, 0.0, 1.0));
    vec3 q_env = mix(vec3(0.02, 0.03, 0.06), vec3(0.55, 0.65, 0.8),
                     clamp(q_n.y * 0.5 + 0.5, 0.0, 1.0));
    q_col += q_env * q_fres * envReflection * 0.01;
    q_col *= 1.0 - shadowMask * 0.01 * smoothstep(0.1, -0.5, q_ndl) * 0.55;
    float q_edge = smoothstep(1.0, 0.985, q_d);
    float q_halo = exp(-max(q_d - 1.0, 0.0) * 14.0) * step(1.0, q_d)
                 * atmosphereAmt * 0.01;
    q_col = mix(q_bg + atmosphereColor.rgb * q_halo * 0.7, q_col, q_edge);
    float q_a = max(q_edge, max(q_halo * 0.8, starfieldAmt * 0.01));
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=96)

make("vc-reflect", "VC Reflect", VX, VXD, "Video Copilot Stylize",
     "Quick 2D floor reflection: mirrored layer below a floor line with "
     "falloff, blur, ripple distortion, perspective squash and tint, "
     "like a polished studio floor.",
     [P("floorPosition", "Floor Position", [0.5, 0.72]),
      A("reflectionAngle", "Reflection Angle", 180),
      F("reflectionDistance", "Reflection Distance (%)", 100, 5, 200),
      F("reflectionFalloff", "Reflection Falloff", 0.3, 0, 2),
      F("reflectionOpacity", "Reflection Opacity (%)", 55, 0, 100),
      F("reflectionBlur", "Reflection Blur (px)", 6, 0, 60),
      F("perspectiveSquash", "Perspective Squash (%)", 12, 0, 80),
      F("rippleAmt", "Ripple Distortion (%)", 12, 0, 100),
      F("rippleScale", "Ripple Scale (%)", 50, 5, 200),
      F("rippleSpeed", "Ripple Speed (%)", 30, -200, 200),
      C("reflectionTint", "Reflection Tint", "#BFD4FF"),
      F("tintAmt", "Tint Amount (%)", 18, 0, 100),
      F("floorShade", "Floor Shading (%)", 22, 0, 100),
      C("floorColor", "Floor Color", "#101018"),
      F("contactShadow", "Contact Shadow (%)", 35, 0, 100),
      B("reflectionOnly", "Reflection Only", False)],
     [("Studio Floor", dict(reflectionOpacity=60, reflectionBlur=8, floorShade=35)),
      ("Glossy Product", dict(reflectionOpacity=85, reflectionBlur=2.5, rippleAmt=0)),
      ("Water Reflection", dict(rippleAmt=70, rippleSpeed=70, reflectionTint="#7AC8E8", tintAmt=45)),
      ("Faded Mirror", dict(reflectionFalloff=1.2, reflectionOpacity=45)),
      ("Long Reflection", dict(reflectionDistance=170, reflectionFalloff=0.12)),
      ("Short Reflection", dict(reflectionDistance=45, reflectionFalloff=0.8)),
      ("Dark Stage", dict(floorColor="#050508", floorShade=70, contactShadow=70)),
      ("Bright Floor", dict(floorColor="#E8E8EE", floorShade=45, reflectionOpacity=40)),
      ("Tilted Mirror", dict(reflectionAngle=168, perspectiveSquash=35)),
      ("Reflection Plate", dict(reflectionOnly=True, reflectionOpacity=90)),
      ("Soft Dream Floor", dict(reflectionBlur=26, reflectionOpacity=50, tintAmt=40)),
      ("Ripple Pool", dict(rippleAmt=100, rippleScale=90, reflectionBlur=10)),
      ("High Floor Line", dict(floorPosition=[0.5, 0.55], reflectionDistance=130))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    float q_below = uv.y - floorPosition.y;
    vec3 q_col = q_src.rgb;
    float q_a = q_src.a;
    if (floorShade > 0.5 && q_below > 0.0) {
        q_col = mix(q_col, floorColor.rgb,
                    floorShade * 0.01 * (1.0 - q_src.a));
        q_a = max(q_a, floorShade * 0.01);
    }
    if (q_below > 0.0) {
        float q_dist = q_below / max(reflectionDistance * 0.01, 0.01);
        vec2 q_mirror = vec2(uv.x, floorPosition.y - q_dist);
        float q_angOff = sin(reflectionAngle) * q_below * 0.35;
        q_mirror.x += q_angOff;
        q_mirror.y = floorPosition.y
                   - (floorPosition.y - q_mirror.y)
                   * (1.0 - perspectiveSquash * 0.01 * q_below);
        if (rippleAmt > 0.5) {
            float q_rip = fx_noise(vec2(fx_px(uv).x * 0.01 * rippleScale * 0.01,
                                        fx_px(uv).y * 0.03 * rippleScale * 0.01
                                        - aurea.time.x * rippleSpeed * 0.01 * 2.0)
                                   + vec2(seed));
            q_mirror.x += (q_rip - 0.5) * rippleAmt * 0.01 * 0.05
                        * clamp(q_below * 4.0, 0.0, 1.0);
        }
        vec4 q_refl = fx_straight(sm_blur(q_mirror, max(reflectionBlur, 0.5)));
        float q_fade = pow(clamp(1.0 - q_below * 1.6, 0.0, 1.0),
                           0.4 + reflectionFalloff * 2.2);
        float q_k = reflectionOpacity * 0.01 * q_fade * q_refl.a;
        vec3 q_reflCol = mix(q_refl.rgb, q_refl.rgb * reflectionTint.rgb * 1.8,
                             tintAmt * 0.01);
        if (reflectionOnly > 0.5) {
            return fx_out(vec4(q_reflCol, clamp(q_k, 0.0, 1.0)));
        }
        q_col = mix(q_col, q_reflCol, clamp(q_k, 0.0, 1.0) * (1.0 - q_src.a * 0.85));
        q_a = max(q_a, q_k);
        float q_contact = exp(-q_below * 42.0) * contactShadow * 0.01;
        q_col *= 1.0 - q_contact * 0.6;
    }
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=128)

make("glass-eyes", "Glass Eyes", VX, VXD, "Video Copilot Stylize",
     "Animated glass and googly eyes generator: iris and pupil controls, "
     "custom pupil shapes, googly wander, highlight rotation, eyelids "
     "and blinking, composited over the layer.",
     [P("eyesCenter", "Eyes Center", [0.5, 0.45]),
      F("eyeSize", "Eye Size (%)", 16, 3, 45),
      F("eyeSpacing", "Eye Spacing (%)", 22, 4, 60),
      C("irisColor", "Iris Color", "#3A6BD8"),
      F("irisSize", "Iris Size (%)", 52, 15, 90),
      F("pupilSize", "Pupil Size (%)", 42, 5, 90),
      C("pupilColor", "Pupil Color", "#0A0A10"),
      E("pupilShape", "Custom Pupil Shape", ["Round", "Cat Slit",
        "Heart-ish", "Star", "Square"], 0),
      F("googlyAmount", "Googly Amount (%)", 35, 0, 100),
      F("googlySpeed", "Googly Speed (%)", 40, 0, 200),
      P("lookDirection", "Look Direction", [0.5, 0.5]),
      F("highlightSize", "Highlight Size (%)", 22, 0, 80),
      A("highlightRotation", "Highlight Rotation", -35),
      F("scleraShade", "Sclera Shading (%)", 40, 0, 100),
      F("veinAmt", "Veins (%)", 12, 0, 100),
      F("eyelidAmt", "Eyelid (%)", 12, 0, 90),
      C("eyelidColor", "Eyelid Color", "#D8A888"),
      F("blinkRate", "Blink Rate (per min)", 14, 0, 60),
      F("innerShadow", "Inner Shadow (%)", 35, 0, 100),
      F("imageMix", "Image Mix (%)", 100, 0, 100)],
     [("Googly Eyes", dict(googlyAmount=90, googlySpeed=110, pupilSize=55)),
      ("Creepy Stare", dict(irisColor="#8AD83A", pupilShape=1, googlyAmount=0,
                            lookDirection=[0.5, 0.42], veinAmt=45)),
      ("Anime Eyes", dict(irisColor="#FF5DA2", irisSize=72, pupilSize=50,
                          highlightSize=40, eyelidAmt=25)),
      ("Cat Eyes", dict(pupilShape=1, irisColor="#E8B83A", pupilSize=70)),
      ("Heart Eyes", dict(pupilShape=2, irisColor="#E8487A", googlyAmount=20)),
      ("Star Eyes", dict(pupilShape=3, irisColor="#FFD94D", pupilSize=65)),
      ("Sleepy", dict(eyelidAmt=62, blinkRate=30, googlyAmount=10)),
      ("Bloodshot", dict(veinAmt=90, irisColor="#5C3A28", scleraShade=65)),
      ("Blue Glass", dict(irisColor="#2E9AE8", highlightSize=34, innerShadow=55)),
      ("Brown Natural", dict(irisColor="#6B4226", googlyAmount=12, veinAmt=18)),
      ("Cross Eyed", dict(lookDirection=[0.5, 0.5], eyeSpacing=14, googlyAmount=55)),
      ("Wide Surprise", dict(eyeSize=22, pupilSize=28, eyelidAmt=0, blinkRate=4)),
      ("Eyes Only Plate", dict(imageMix=0, eyeSize=20, googlyAmount=60))],
     r"""
vec4 ge_eye(vec2 q_uv, vec2 q_center, float q_phase) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_rel = (q_uv - q_center) * q_aspect;
    float q_rad = eyeSize * 0.01;
    float q_d = length(q_rel) / max(q_rad, 0.01);
    if (q_d > 1.05) return vec4(0.0);
    float q_blink = 1.0;
    if (blinkRate > 0.5) {
        float q_cycle = fract(aurea.time.x * blinkRate / 60.0 + q_phase);
        q_blink = 1.0 - smoothstep(0.0, 0.03, q_cycle)
                      * (1.0 - smoothstep(0.03, 0.09, q_cycle));
    }
    float q_lid = eyelidAmt * 0.01 + (1.0 - q_blink) * 0.85;
    vec2 q_look = (lookDirection - 0.5) * 0.55;
    float q_gt = aurea.time.x * googlySpeed * 0.01 * 2.4 + q_phase * 17.0 + seed;
    q_look += vec2(sin(q_gt * 1.7), cos(q_gt * 2.3)) * googlyAmount * 0.01 * 0.3;
    vec2 q_irisC = q_look * q_rad * 0.55;
    float q_irisD = length(q_rel - q_irisC) / max(q_rad * irisSize * 0.01, 0.001);
    vec3 q_col = vec3(0.96, 0.95, 0.93);
    q_col *= 1.0 - scleraShade * 0.01 * pow(clamp(q_d, 0.0, 1.0), 2.4) * 0.55;
    if (veinAmt > 0.5) {
        float q_vein = fx_fbm(q_rel * 26.0 + vec2(seed + q_phase * 9.0), 3);
        q_col = mix(q_col, vec3(0.75, 0.18, 0.16),
                    smoothstep(0.62, 0.78, q_vein) * veinAmt * 0.01
                    * smoothstep(0.35, 0.95, q_d));
    }
    if (q_irisD < 1.0) {
        float q_fiber = fx_noise(vec2(atan(q_rel.y - q_irisC.y, q_rel.x - q_irisC.x) * 9.0,
                                      q_irisD * 6.0) + vec2(seed));
        vec3 q_iris = irisColor.rgb * (0.55 + 0.75 * q_fiber)
                    * (1.15 - q_irisD * 0.45);
        q_col = mix(q_iris, q_col, smoothstep(0.92, 1.0, q_irisD));
        vec2 q_pup = (q_rel - q_irisC) / max(q_rad * irisSize * 0.01
                                             * pupilSize * 0.01, 0.001);
        int q_shape = int(floor(pupilShape + 0.5));
        float q_pd = length(q_pup);
        if (q_shape == 1) q_pd = length(vec2(q_pup.x * 2.6, q_pup.y));
        else if (q_shape == 2) q_pd = length(q_pup - vec2(0.0, 0.22 * abs(q_pup.x)));
        else if (q_shape == 3) {
            float q_sa = atan(q_pup.y, q_pup.x);
            q_pd = q_pd * (1.0 + 0.38 * sin(q_sa * 5.0));
        } else if (q_shape == 4) q_pd = max(abs(q_pup.x), abs(q_pup.y)) * 1.25;
        q_col = mix(pupilColor.rgb, q_col, smoothstep(0.88, 1.0, q_pd));
    }
    vec2 q_hlDir = fx_dir(highlightRotation);
    vec2 q_hlC = q_irisC + q_hlDir * q_rad * 0.34;
    float q_hl = smoothstep(highlightSize * 0.01, 0.0,
                            length(q_rel - q_hlC) / max(q_rad, 0.01));
    q_col += vec3(q_hl * 0.9);
    q_col *= 1.0 - innerShadow * 0.01 * smoothstep(0.55, 1.0, q_d) * 0.5;
    float q_lidMask = smoothstep(q_lid, q_lid + 0.12,
                                 (q_rel.y / max(q_rad, 0.01)) * 0.5 + 0.5);
    q_col = mix(eyelidColor.rgb, q_col, q_lidMask);
    float q_a = smoothstep(1.02, 0.97, q_d);
    return vec4(q_col, q_a);
}
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_off = vec2(eyeSpacing * 0.01 * 0.5, 0.0);
    vec4 q_l = ge_eye(uv, eyesCenter - q_off, 0.0);
    vec4 q_r = ge_eye(uv, eyesCenter + q_off, 0.37);
    vec3 q_col = q_src.rgb * (imageMix * 0.01);
    float q_a = q_src.a * (imageMix * 0.01);
    q_col = mix(q_col, q_l.rgb, q_l.a);
    q_a = max(q_a, q_l.a);
    q_col = mix(q_col, q_r.rgb, q_r.a);
    q_a = max(q_a, q_r.a);
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=64)


def write_plugins():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        n = len(p["passes"])
        for i, (scale, body) in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if scale != 1.0:
                entry["scale"] = scale
            if i > 0:
                entry["inputs"] = {targets[i - 1]: targets[i - 1]}
            if i < n - 1:
                entry["target"] = targets[i]
            passes.append(entry)
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/small_missing_b.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + OWN_COMMON.rstrip() + "\n"
                    + body.strip() + "\n" + OWN_FINISH.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, margin {p['margin']}")


if __name__ == "__main__":
    write_plugins()
    print(f"total {len(PLUGINS)} plugins -> {OUT}")
