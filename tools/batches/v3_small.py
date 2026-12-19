#!/usr/bin/env python3
"""V3 pass, group B: claude-src/small_missing (56 shaders).

Pattern adapted from tools/batches/claude_sx_v3_common.py with own `sm3`
prefix, neutral defaults and visible_if section toggles. Existing
original controls stay first/in order (only clear label/default/type
errors fixed, see FIXES); then wired post extension sections
Masking/Background, Color, Detail-Glow, Texture-Animation, Alpha-Blend
plus a per-family extra section, all applied in a post pipeline wrapped
around the existing final pass (aurea_main -> sm3_core, new aurea_main
applies sm3_post). Neutral defaults: default/promo look unchanged.
Version 3.0.0, idempotent and rerunnable: an already-transformed plugin
only gets the (idempotent) fixes, Default-preset sync and audit.
Also writes docs/aep/_frag_small.json (honest confidence: AE matchNames
for these small vendors are not publicly documented, so they are null /
sequential placeholders needing a sample-AEP check).
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src" / "small_missing"
VERSION = "3.0.0"

def F(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def I(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def B(i, l, d=False, vis=None):
    p = {"id": i, "type": "bool", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def E(i, l, opts, d=0, vis=None):
    p = {"id": i, "type": "enum", "label": l, "options": opts, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def C(i, l, d, vis=None):
    p = {"id": i, "type": "color", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def A(i, l, d, vis=None):
    p = {"id": i, "type": "angle", "label": l, "default": d, "min": -360, "max": 360}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def L(i, l):
    return {"id": i, "type": "layerImage", "label": l}

# ---------------------------------------------------------------- families
FAMILY_OF = {}
for _fam, _slugs in {
    "depth": "3d-composite normlight fractal-terrain topograph voxel-sorter orb",
    "glitch": "pixel-sorter-4 vortex-sort jlitch zb-fryer crt-pro vhs-pro perfect-screen dither-works",
    "film": "crates-film-grade crates-vibrance retro-film-essentials re-grade degrain regrain heatmap",
    "light": "crates-halation crates-lens-fog crates-object-glow easy-godrays",
    "stroke": "thicc-pro thicc-stroke text-border textgrad doodle-outline path-visualizer odometer repeater comic-vision",
    "pano": "skybox-360-post-fx skybox-convertor skybox-project-2d skybox-rotate-sphere skybox-viewer",
    "time": "re-flexor vfr2cfr zb-slitscan timefield-4d amalgam",
    "generate": "zb-lorenz-system zb-oscilloscope zb-vectory color-warp kaleidoscoper",
    "key": "zmatte effect-matte",
    "optics": "vc-reflect real-lenses glass-eyes fxaa rezup",
}.items():
    for _s in _slugs.split():
        FAMILY_OF[_s] = _fam

def family_params(fam):
    V = "sm3ShowFamily"
    if fam == "depth":
        return [B(V, "Depth Ext: Show Section"),
                F("sm3FamCue", "Depth Ext: Depth Cue (%)", 0, 0, 100, V),
                F("sm3FamHaze", "Depth Ext: Far Haze (%)", 0, 0, 100, V),
                C("sm3FamHazeColor", "Depth Ext: Haze Color", "#9DB4CC", V),
                F("sm3FamNearWarm", "Depth Ext: Near Warmth (%)", 0, -100, 100, V),
                F("sm3FamFarCool", "Depth Ext: Far Coolness (%)", 0, -100, 100, V),
                F("sm3FamDepthGamma", "Depth Ext: Depth Gamma", 1.0, 0.2, 3.0, V),
                F("sm3FamEdgeDepth", "Depth Ext: Edge Depth (%)", 0, -100, 200, V),
                F("sm3FamHeightFog", "Depth Ext: Height Fog (%)", 0, 0, 100, V),
                F("sm3FamFogPos", "Depth Ext: Fog Height (%)", 50, 0, 100, V)]
    if fam == "glitch":
        return [B(V, "Glitch Ext: Show Section"),
                F("sm3FamTear", "Glitch Ext: Tear Amount (%)", 0, 0, 100, V),
                I("sm3FamTearBands", "Glitch Ext: Tear Bands", 24, 2, 128, V),
                F("sm3FamChanShift", "Glitch Ext: Channel Shift (px)", 0, -64, 64, V),
                F("sm3FamScan", "Glitch Ext: Scanlines (%)", 0, 0, 100, V),
                F("sm3FamScanFreq", "Glitch Ext: Scanline Freq (px)", 3, 1, 32, V),
                F("sm3FamBlock", "Glitch Ext: Block Mix (%)", 0, 0, 100, V),
                F("sm3FamBlockSize", "Glitch Ext: Block Size (px)", 12, 2, 128, V),
                F("sm3FamPosterize", "Glitch Ext: Posterize Mix (%)", 0, 0, 100, V),
                F("sm3FamHueSpin", "Glitch Ext: Hue Spin (deg)", 0, -360, 360, V)]
    if fam == "film":
        return [B(V, "Film Ext: Show Section"),
                F("sm3FamFade", "Film Ext: Fade (%)", 0, 0, 100, V),
                F("sm3FamSepia", "Film Ext: Sepia (%)", 0, 0, 100, V),
                F("sm3FamBleach", "Film Ext: Bleach Bypass (%)", 0, 0, 100, V),
                F("sm3FamCross", "Film Ext: Cross Process (%)", 0, 0, 100, V),
                F("sm3FamWeaveX", "Film Ext: Gate Weave X (px)", 0, -32, 32, V),
                F("sm3FamWeaveY", "Film Ext: Gate Weave Y (px)", 0, -32, 32, V),
                F("sm3FamDust", "Film Ext: Dust (%)", 0, 0, 100, V),
                F("sm3FamScratch", "Film Ext: Scratches (%)", 0, 0, 100, V),
                F("sm3FamJitter", "Film Ext: Gate Jitter (%)", 0, 0, 100, V)]
    if fam == "light":
        return [B(V, "Light Ext: Show Section"),
                F("sm3FamBloom", "Light Ext: Bloom (%)", 0, 0, 300, V),
                F("sm3FamBloomThr", "Light Ext: Bloom Threshold", 0.7, 0, 2, V),
                F("sm3FamBloomRadius", "Light Ext: Bloom Radius (px)", 32, 1, 256, V),
                C("sm3FamBloomTint", "Light Ext: Bloom Tint", "#FFFFFF", V),
                F("sm3FamStreak", "Light Ext: Streak (%)", 0, 0, 300, V),
                A("sm3FamStreakAngle", "Light Ext: Streak Angle", 0, V),
                F("sm3FamStreakLen", "Light Ext: Streak Length (px)", 96, 4, 512, V),
                F("sm3FamGhost", "Light Ext: Ghost Flare (%)", 0, 0, 200, V),
                F("sm3FamDiffusion", "Light Ext: Diffusion (%)", 0, 0, 100, V)]
    if fam == "stroke":
        return [B(V, "Stroke Ext: Show Section"),
                F("sm3FamOutline", "Stroke Ext: Outline (%)", 0, 0, 100, V),
                F("sm3FamOutlineWidth", "Stroke Ext: Outline Width (px)", 3, 0.5, 64, V),
                C("sm3FamOutlineColor", "Stroke Ext: Outline Color", "#101018", V),
                F("sm3FamShadow", "Stroke Ext: Drop Shadow (%)", 0, 0, 100, V),
                F("sm3FamShadowX", "Stroke Ext: Shadow Offset X (px)", 8, -128, 128, V),
                F("sm3FamShadowY", "Stroke Ext: Shadow Offset Y (px)", 10, -128, 128, V),
                F("sm3FamShadowSoft", "Stroke Ext: Shadow Softness (px)", 6, 0, 64, V),
                C("sm3FamShadowColor", "Stroke Ext: Shadow Color", "#000000", V),
                F("sm3FamInnerGlow", "Stroke Ext: Inner Glow (%)", 0, 0, 200, V)]
    if fam == "pano":
        return [B(V, "360 Ext: Show Section"),
                F("sm3FamSeam", "360 Ext: Seam Blend (%)", 0, 0, 100, V),
                F("sm3FamSeamWidth", "360 Ext: Seam Width (%)", 4, 0.1, 25, V),
                F("sm3FamPoleFade", "360 Ext: Pole Fade (%)", 0, 0, 100, V),
                C("sm3FamPoleColor", "360 Ext: Pole Color", "#0A1420", V),
                F("sm3FamGrid", "360 Ext: Lat/Long Grid (%)", 0, 0, 100, V),
                F("sm3FamGridStep", "360 Ext: Grid Step (deg)", 30, 5, 90, V),
                F("sm3FamSafeGuide", "360 Ext: Safe Area Guide (%)", 0, 0, 100, V),
                F("sm3FamStereoShift", "360 Ext: Stereo Shift (px)", 0, -64, 64, V),
                F("sm3FamNadirFade", "360 Ext: Nadir Fade (%)", 0, 0, 100, V)]
    if fam == "time":
        return [B(V, "Time Ext: Show Section"),
                F("sm3FamSmear", "Time Ext: Motion Smear (%)", 0, 0, 100, V),
                A("sm3FamSmearAngle", "Time Ext: Smear Angle", 90, V),
                F("sm3FamSmearLen", "Time Ext: Smear Length (px)", 48, 1, 256, V),
                F("sm3FamEcho", "Time Ext: Echo Glow (%)", 0, 0, 200, V),
                C("sm3FamEchoTint", "Time Ext: Echo Tint", "#7FD4FF", V),
                F("sm3FamJudder", "Time Ext: Judder (%)", 0, 0, 100, V),
                F("sm3FamJudderRate", "Time Ext: Judder Rate (Hz)", 6, 0.1, 30, V),
                F("sm3FamStrobe", "Time Ext: Strobe (%)", 0, 0, 100, V),
                F("sm3FamStrobeRate", "Time Ext: Strobe Rate (Hz)", 8, 0.1, 30, V)]
    if fam == "generate":
        return [B(V, "Pattern Ext: Show Section"),
                F("sm3FamPattern", "Pattern Ext: Pattern Mix (%)", 0, 0, 100, V),
                F("sm3FamPatternScale", "Pattern Ext: Pattern Scale (px)", 48, 4, 512, V),
                A("sm3FamPatternAngle", "Pattern Ext: Pattern Angle", 0, V),
                E("sm3FamPatternType", "Pattern Ext: Pattern Type",
                  ["Stripes", "Checker", "Rings", "Dots"], 0, V),
                F("sm3FamPaletteShift", "Pattern Ext: Palette Shift (deg)", 0, -360, 360, V),
                F("sm3FamContour", "Pattern Ext: Contour Lines (%)", 0, 0, 100, V),
                F("sm3FamContourStep", "Pattern Ext: Contour Step (%)", 12, 1, 50, V),
                F("sm3FamDotGrid", "Pattern Ext: Dot Grid (%)", 0, 0, 100, V),
                F("sm3FamSymmetry", "Pattern Ext: Mirror Symmetry (%)", 0, 0, 100, V)]
    if fam == "key":
        return [B(V, "Key Ext: Show Section"),
                F("sm3FamDespill", "Key Ext: Extra Despill (%)", 0, 0, 100, V),
                C("sm3FamDespillColor", "Key Ext: Despill Color", "#8A7A66", V),
                F("sm3FamMatteContrast", "Key Ext: Matte Contrast", 1.0, 0, 4, V),
                F("sm3FamMatteGamma", "Key Ext: Matte Gamma", 1.0, 0.1, 4, V),
                F("sm3FamEdgeColorAmt", "Key Ext: Edge Color (%)", 0, 0, 100, V),
                C("sm3FamEdgeColor", "Key Ext: Edge Color Value", "#202028", V),
                F("sm3FamFringeClean", "Key Ext: Fringe Clean (%)", 0, 0, 100, V),
                F("sm3FamCoreHard", "Key Ext: Core Hardness (%)", 0, 0, 100, V),
                F("sm3FamSpillRange", "Key Ext: Spill Range (%)", 50, 0, 100, V)]
    if fam == "optics":
        return [B(V, "Optics Ext: Show Section"),
                F("sm3FamDistort", "Optics Ext: Distortion (%)", 0, -100, 100, V),
                F("sm3FamChromaRadial", "Optics Ext: Radial Chroma (px)", 0, 0, 64, V),
                F("sm3FamEdgeBlur", "Optics Ext: Edge Blur (%)", 0, 0, 100, V),
                F("sm3FamEdgeBlurRadius", "Optics Ext: Edge Blur Radius (px)", 12, 1, 128, V),
                F("sm3FamBokeh", "Optics Ext: Bokeh Highlights (%)", 0, 0, 300, V),
                F("sm3FamBokehThr", "Optics Ext: Bokeh Threshold", 0.75, 0, 2, V),
                F("sm3FamDirt", "Optics Ext: Lens Dirt (%)", 0, 0, 100, V),
                F("sm3FamFlare", "Optics Ext: Flare Ghost (%)", 0, 0, 200, V),
                C("sm3FamFlareColor", "Optics Ext: Flare Color", "#FFD9A0", V)]
    raise ValueError(fam)

FAMILY_GLSL = {
"depth": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    float q_d = pow(clamp(sm3_lum(q_src), 0.0, 1.0), 1.0 / max(sm3FamDepthGamma, 0.05));
    float q_far = 1.0 - q_d;
    q_c *= 1.0 - q_far * sm3FamCue / 200.0;
    q_c = mix(q_c, sm3FamHazeColor.rgb, q_far * sm3FamHaze / 100.0);
    q_c += vec3(0.10, 0.03, -0.06) * q_d * sm3FamNearWarm / 100.0;
    q_c += vec3(-0.05, 0.0, 0.10) * q_far * sm3FamFarCool / 100.0;
    if (abs(sm3FamEdgeDepth) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_hp = sm3_lum(q_src) - 0.25 * (sm3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        q_c += q_hp * sm3FamEdgeDepth / 100.0;
    }
    float q_hf = smoothstep(sm3FamFogPos / 100.0, 1.0, q_uv.y) * sm3FamHeightFog / 100.0;
    q_c = mix(q_c, sm3FamHazeColor.rgb, clamp(q_hf, 0.0, 1.0));
}
""",
"glitch": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamTear > 0.01) {
        float q_band = floor(q_uv.y * max(sm3FamTearBands, 1.0));
        float q_sh = (fx_hash(vec2(q_band, floor(aurea.time.y) * 0.31)) - 0.5) * sm3FamTear / 100.0 * 0.25;
        vec4 q_s = textureLod(aurea_source, vec2(fract(q_uv.x + q_sh), q_uv.y), 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, clamp(sm3FamTear / 100.0, 0.0, 1.0));
    }
    if (abs(sm3FamChanShift) > 0.01) {
        vec2 q_o = fx_uv(vec2(sm3FamChanShift, 0.0));
        q_c.r = mix(q_c.r, textureLod(aurea_source, q_uv + q_o, 0.0).r, 0.65);
        q_c.b = mix(q_c.b, textureLod(aurea_source, q_uv - q_o, 0.0).b, 0.65);
    }
    if (sm3FamScan > 0.01) {
        float q_sl = 0.5 + 0.5 * sin(fx_px(q_uv).y * 6.2831853 / max(sm3FamScanFreq, 0.5));
        q_c *= 1.0 - q_sl * sm3FamScan / 200.0;
    }
    if (sm3FamBlock > 0.01) {
        vec2 q_bs = fx_uv(vec2(max(sm3FamBlockSize, 1.0)));
        vec2 q_buv = (floor(q_uv / q_bs) + 0.5) * q_bs;
        vec4 q_s = textureLod(aurea_source, q_buv, 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, sm3FamBlock / 100.0);
    }
    if (sm3FamPosterize > 0.01) {
        vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * 5.0 + 0.5) / 5.0;
        q_c = mix(q_c, q_q, sm3FamPosterize / 100.0);
    }
    if (abs(sm3FamHueSpin) > 0.01) {
        vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_h.x = fract(q_h.x + sm3FamHueSpin / 360.0);
        q_c = fx_hsv2rgb(q_h);
    }
}
""",
"film": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    float q_l = sm3_lum(q_c);
    q_c = mix(q_c, q_c * 0.75 + vec3(0.14, 0.12, 0.10), sm3FamFade / 100.0);
    vec3 q_sep = vec3(dot(q_c, vec3(0.393, 0.769, 0.189)), dot(q_c, vec3(0.349, 0.686, 0.168)),
                      dot(q_c, vec3(0.272, 0.534, 0.131)));
    q_c = mix(q_c, q_sep, sm3FamSepia / 100.0);
    q_c = mix(q_c, q_c * (0.55 + q_l), sm3FamBleach / 100.0);
    vec3 q_cross = vec3(pow(max(q_c.r, 0.0), 0.8) * 1.08, max(q_c.g, 0.0), pow(max(q_c.b, 0.0), 1.25) * 0.92);
    q_c = mix(q_c, q_cross, sm3FamCross / 100.0);
    if (abs(sm3FamWeaveX) > 0.01 || abs(sm3FamWeaveY) > 0.01 || sm3FamJitter > 0.01) {
        float q_j = (fx_hash(vec2(floor(aurea.time.y), 7.3)) - 0.5) * sm3FamJitter * 0.08;
        vec2 q_o = fx_uv(vec2(sm3FamWeaveX + q_j, sm3FamWeaveY - q_j));
        vec4 q_s = textureLod(aurea_source, q_uv + q_o, 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, 0.5);
    }
    if (sm3FamDust > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / 3.0);
        float q_h = fx_hash(q_cell + floor(aurea.time.y) * 0.17);
        q_c += vec3(step(1.0 - sm3FamDust / 400.0, q_h) * 0.5);
    }
    if (sm3FamScratch > 0.01) {
        float q_col = fx_hash(vec2(floor(fx_px(q_uv).x / 2.0), 3.1));
        q_c += vec3(step(1.0 - sm3FamScratch / 600.0, q_col) * 0.35);
    }
}
""",
"light": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamBloom > 0.01 || sm3FamStreak > 0.01) {
        vec3 q_glow = vec3(0.0); vec3 q_streak = vec3(0.0);
        vec2 q_dir = vec2(cos(sm3FamStreakAngle), sin(sm3FamStreakAngle));
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(vec2(cos(q_ang), sin(q_ang)) * sm3FamBloomRadius * 0.5), 0.0);
            q_glow += max((q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb) - sm3FamBloomThr, vec3(0.0));
            float q_t = (float(q_i) - 3.5) / 3.5;
            vec4 q_s2 = textureLod(aurea_source, q_uv + fx_uv(q_dir * q_t * sm3FamStreakLen * 0.5), 0.0);
            q_streak += max((q_s2.a > 0.001 ? q_s2.rgb / q_s2.a : q_s2.rgb) - sm3FamBloomThr, vec3(0.0)) * (1.0 - abs(q_t) * 0.6);
        }
        q_c += q_glow / 8.0 * sm3FamBloomTint.rgb * sm3FamBloom / 100.0;
        q_c += q_streak / 8.0 * sm3FamBloomTint.rgb * sm3FamStreak / 100.0;
    }
    if (sm3FamGhost > 0.01) {
        vec4 q_g = textureLod(aurea_source, vec2(1.0) - q_uv, 0.0);
        q_c += (q_g.a > 0.001 ? q_g.rgb / q_g.a : q_g.rgb) * sm3FamGhost / 400.0;
    }
    if (sm3FamDiffusion > 0.01) {
        vec2 q_e = fx_uv(vec2(6.0));
        vec3 q_blur = 0.25 * (textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb
            + textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb
            + textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb
            + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb);
        q_c = mix(q_c, max(q_c, q_blur), sm3FamDiffusion / 200.0);
    }
}
""",
"stroke": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamShadow > 0.01) {
        vec2 q_o = fx_uv(vec2(sm3FamShadowX, sm3FamShadowY));
        float q_sa = textureLod(aurea_source, q_uv - q_o, 0.0).a;
        if (sm3FamShadowSoft > 0.01) {
            vec2 q_e = fx_uv(vec2(sm3FamShadowSoft));
            q_sa = 0.5 * q_sa + 0.125 * (textureLod(aurea_source, q_uv - q_o + vec2(q_e.x, 0.0), 0.0).a
                + textureLod(aurea_source, q_uv - q_o - vec2(q_e.x, 0.0), 0.0).a
                + textureLod(aurea_source, q_uv - q_o + vec2(0.0, q_e.y), 0.0).a
                + textureLod(aurea_source, q_uv - q_o - vec2(0.0, q_e.y), 0.0).a);
        }
        float q_k = clamp(q_sa, 0.0, 1.0) * sm3FamShadow / 100.0 * (1.0 - clamp(q_a, 0.0, 1.0));
        q_c = mix(q_c, sm3FamShadowColor.rgb, q_k);
        q_a = max(q_a, q_k);
    }
    if (sm3FamOutline > 0.01) {
        vec2 q_e = fx_uv(vec2(max(sm3FamOutlineWidth, 0.5)));
        float q_na = max(max(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).a,
                             textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).a),
                         max(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).a,
                             textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).a));
        float q_k = clamp(q_na - q_a, 0.0, 1.0) * sm3FamOutline / 100.0;
        q_c = mix(q_c, sm3FamOutlineColor.rgb, q_k);
        q_a = max(q_a, q_k);
    }
    if (sm3FamInnerGlow > 0.01) {
        float q_edge = clamp(q_a, 0.0, 1.0) * (1.0 - clamp(q_a, 0.0, 1.0)) * 4.0;
        q_c += q_edge * sm3FamInnerGlow / 200.0;
    }
}
""",
"pano": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamSeam > 0.01) {
        float q_w = max(sm3FamSeamWidth / 100.0, 0.001);
        float q_edge = 1.0 - smoothstep(0.0, q_w, min(q_uv.x, 1.0 - q_uv.x));
        vec4 q_s = textureLod(aurea_source, vec2(fract(q_uv.x + 0.5), q_uv.y), 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, q_edge * sm3FamSeam / 200.0);
    }
    float q_pole = (smoothstep(0.18, 0.0, q_uv.y) + smoothstep(0.82, 1.0, q_uv.y)) * sm3FamPoleFade / 100.0;
    q_c = mix(q_c, sm3FamPoleColor.rgb, clamp(q_pole, 0.0, 1.0));
    q_c = mix(q_c, sm3FamPoleColor.rgb, smoothstep(0.9, 1.0, q_uv.y) * sm3FamNadirFade / 100.0);
    if (sm3FamGrid > 0.01) {
        vec2 q_deg = q_uv * vec2(360.0, 180.0);
        vec2 q_g = abs(fract(q_deg / max(sm3FamGridStep, 1.0)) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        q_c = mix(q_c, vec3(0.2, 0.9, 1.0), q_line * sm3FamGrid / 100.0 * 0.7);
    }
    if (sm3FamSafeGuide > 0.01) {
        vec2 q_d = abs(q_uv - 0.5);
        float q_box = smoothstep(0.004, 0.0, abs(max(q_d.x / 0.45, q_d.y / 0.45) - 1.0));
        q_c = mix(q_c, vec3(1.0, 0.85, 0.2), q_box * sm3FamSafeGuide / 100.0);
    }
    if (abs(sm3FamStereoShift) > 0.01) {
        vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(vec2(sm3FamStereoShift, 0.0)), 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, 0.5);
    }
}
""",
"time": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamSmear > 0.01) {
        vec2 q_dir = fx_dir(sm3FamSmearAngle);
        vec3 q_sum = vec3(0.0);
        for (int q_i = 0; q_i < 6; ++q_i) {
            float q_t = (float(q_i) - 2.5) / 2.5;
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(q_dir * q_t * sm3FamSmearLen * 0.5), 0.0);
            q_sum += q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
        }
        q_c = mix(q_c, q_sum / 6.0, sm3FamSmear / 100.0);
    }
    q_c += sm3FamEchoTint.rgb * max(sm3_lum(q_src) - 0.4, 0.0) * sm3FamEcho / 100.0;
    if (sm3FamJudder > 0.01) {
        float q_ph = floor(aurea.time.x * max(sm3FamJudderRate, 0.1));
        float q_sh = (fx_hash(vec2(q_ph, floor(q_uv.y * 24.0))) - 0.5) * sm3FamJudder / 100.0 * 0.08;
        vec4 q_s = textureLod(aurea_source, vec2(fract(q_uv.x + q_sh), q_uv.y), 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, sm3FamJudder / 100.0);
    }
    if (sm3FamStrobe > 0.01) {
        float q_on = step(0.5, fract(aurea.time.x * max(sm3FamStrobeRate, 0.1)));
        q_c *= 1.0 - (1.0 - q_on) * sm3FamStrobe / 100.0 * 0.8;
    }
}
""",
"generate": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    vec2 q_p = fx_rot(fx_px(q_uv) - aurea.region.zw * 0.5, sm3FamPatternAngle);
    float q_scale = max(sm3FamPatternScale, 1.0);
    int q_type = int(floor(sm3FamPatternType + 0.5));
    float q_pat = 0.5 + 0.5 * sin(q_p.x * 6.2831853 / q_scale);
    if (q_type == 1) q_pat = mod(floor(q_p.x / q_scale) + floor(q_p.y / q_scale), 2.0);
    else if (q_type == 2) q_pat = 0.5 + 0.5 * sin(length(q_p) * 6.2831853 / q_scale);
    else if (q_type == 3) q_pat = smoothstep(0.45, 0.2, length(fract(q_p / q_scale) - 0.5));
    q_c = mix(q_c, q_c * (0.35 + q_pat), sm3FamPattern / 100.0);
    if (abs(sm3FamPaletteShift) > 0.01) {
        vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_h.x = fract(q_h.x + sm3FamPaletteShift / 360.0);
        q_c = fx_hsv2rgb(q_h);
    }
    if (sm3FamContour > 0.01) {
        float q_band = fract(sm3_lum(q_src) / max(sm3FamContourStep / 100.0, 0.01));
        float q_line = smoothstep(0.08, 0.0, min(q_band, 1.0 - q_band));
        q_c = mix(q_c, vec3(0.05), q_line * sm3FamContour / 100.0);
    }
    if (sm3FamDotGrid > 0.01) {
        vec2 q_cell = fract(fx_px(q_uv) / 16.0) - 0.5;
        float q_dot = smoothstep(0.32, 0.28, length(q_cell));
        q_c = mix(q_c, q_c * 1.6 + vec3(0.08), q_dot * sm3FamDotGrid / 100.0);
    }
    if (sm3FamSymmetry > 0.01) {
        vec4 q_s = textureLod(aurea_source, vec2(1.0 - q_uv.x, q_uv.y), 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, sm3FamSymmetry / 200.0);
    }
}
""",
"key": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamDespill > 0.01) {
        float q_maxc = max(q_c.r, max(q_c.g, q_c.b));
        float q_excess = clamp((q_maxc - sm3_lum(q_c)) * (0.5 + sm3FamSpillRange / 100.0), 0.0, 1.0);
        q_c = mix(q_c, sm3FamDespillColor.rgb * max(sm3_lum(q_c), 0.02),
                  q_excess * sm3FamDespill / 100.0);
    }
    q_a = pow(clamp((q_a - 0.5) * sm3FamMatteContrast + 0.5, 0.0, 1.0),
              1.0 / max(sm3FamMatteGamma, 0.05));
    float q_edge = clamp(q_a, 0.0, 1.0) * (1.0 - clamp(q_a, 0.0, 1.0)) * 4.0;
    q_c = mix(q_c, sm3FamEdgeColor.rgb, q_edge * sm3FamEdgeColorAmt / 100.0);
    q_c = mix(q_c, vec3(sm3_lum(q_c)), q_edge * sm3FamFringeClean / 100.0);
    q_a = mix(q_a, step(0.5, q_a), sm3FamCoreHard / 100.0);
}
""",
"optics": r"""
void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    vec2 q_d = q_uv - 0.5;
    float q_r2 = dot(q_d, q_d);
    if (abs(sm3FamDistort) > 0.01) {
        vec4 q_s = textureLod(aurea_source, q_uv + q_d * q_r2 * sm3FamDistort / 100.0, 0.0);
        q_c = mix(q_c, q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb, 0.7);
    }
    if (sm3FamChromaRadial > 0.01) {
        vec2 q_o = q_d * fx_uv(vec2(sm3FamChromaRadial)) * 4.0;
        q_c.r = mix(q_c.r, textureLod(aurea_source, q_uv + q_o, 0.0).r, 0.65);
        q_c.b = mix(q_c.b, textureLod(aurea_source, q_uv - q_o, 0.0).b, 0.65);
    }
    if (sm3FamEdgeBlur > 0.01) {
        vec2 q_e = fx_uv(vec2(max(sm3FamEdgeBlurRadius, 0.5)));
        vec3 q_blur = 0.25 * (textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb
            + textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb
            + textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb
            + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb);
        q_c = mix(q_c, q_blur, clamp(q_r2 * 2.0, 0.0, 1.0) * sm3FamEdgeBlur / 100.0);
    }
    if (sm3FamBokeh > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(vec2(cos(q_ang), sin(q_ang)) * 18.0), 0.0);
            q_glow += max((q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb) - sm3FamBokehThr, vec3(0.0));
        }
        q_c += q_glow / 8.0 * sm3FamBokeh / 100.0;
    }
    if (sm3FamDirt > 0.01) {
        float q_n = fx_noise(fx_px(q_uv) / 90.0);
        q_c *= 1.0 - smoothstep(0.65, 0.95, q_n) * sm3FamDirt / 200.0;
    }
    if (sm3FamFlare > 0.01) {
        vec4 q_g = textureLod(aurea_source, vec2(1.0) - q_uv, 0.0);
        q_c += sm3FamFlareColor.rgb * max(sm3_lum(q_g.rgb) - 0.35, 0.0) * sm3FamFlare / 100.0;
    }
}
""",
}

# ---------------------------------------------------------------- common ext
def common_params(existing_ids):
    P = []
    P += [B("sm3ShowMask", "Masking: Show Section"),
          L("sm3Matte", "Masking: Matte Layer"),
          E("sm3MatteUse", "Masking: Matte Use", ["Luminance", "Alpha", "Red", "Green", "Blue"], 0, "sm3ShowMask"),
          B("sm3MatteInvert", "Masking: Invert Matte", False, "sm3ShowMask"),
          F("sm3MatteOpacity", "Masking: Matte Opacity", 1.0, 0.0, 1.0, "sm3ShowMask"),
          E("sm3CombineMasks", "Masking: Combine Masks",
            ["Union", "Intersect", "Matte Only", "Difference"], 0, "sm3ShowMask"),
          F("sm3MatteFeather", "Masking: Matte Feather (px)", 0.0, 0.0, 100.0, "sm3ShowMask"),
          F("sm3MatteChoke", "Masking: Matte Choke (px)", 0.0, -50.0, 50.0, "sm3ShowMask"),
          L("sm3Background", "Background: Layer"),
          F("sm3BgBrightness", "Background: Brightness", 1.0, 0.0, 4.0, "sm3ShowMask"),
          F("sm3BgOpacity", "Background: Opacity (%)", 100.0, 0.0, 100.0, "sm3ShowMask"),
          E("sm3BgBlend", "Background: Blend", ["Under Result", "Over Result", "Screen", "Add"], 0, "sm3ShowMask")]
    P += [B("sm3ShowColor", "Color: Show Section"),
          F("sm3BlackPoint", "Color: Black Point", 0.0, -0.5, 0.5, "sm3ShowColor"),
          F("sm3WhitePoint", "Color: White Point", 1.0, 0.5, 2.0, "sm3ShowColor"),
          F("sm3LiftR", "Color: Lift Red", 0.0, -0.5, 0.5, "sm3ShowColor"),
          F("sm3LiftG", "Color: Lift Green", 0.0, -0.5, 0.5, "sm3ShowColor"),
          F("sm3LiftB", "Color: Lift Blue", 0.0, -0.5, 0.5, "sm3ShowColor"),
          F("sm3GainR", "Color: Gain Red", 1.0, 0.0, 4.0, "sm3ShowColor"),
          F("sm3GainG", "Color: Gain Green", 1.0, 0.0, 4.0, "sm3ShowColor"),
          F("sm3GainB", "Color: Gain Blue", 1.0, 0.0, 4.0, "sm3ShowColor"),
          F("sm3GammaR", "Color: Gamma Red", 1.0, 0.1, 4.0, "sm3ShowColor"),
          F("sm3GammaG", "Color: Gamma Green", 1.0, 0.1, 4.0, "sm3ShowColor"),
          F("sm3GammaB", "Color: Gamma Blue", 1.0, 0.1, 4.0, "sm3ShowColor"),
          F("sm3Vibrance", "Color: Vibrance (%)", 0.0, -100.0, 200.0, "sm3ShowColor"),
          C("sm3ShadowTint", "Color: Shadow Tint", "#000000", "sm3ShowColor"),
          F("sm3ShadowTintAmt", "Color: Shadow Tint Amount (%)", 0.0, 0.0, 100.0, "sm3ShowColor"),
          C("sm3HighTint", "Color: Highlight Tint", "#FFFFFF", "sm3ShowColor"),
          F("sm3HighTintAmt", "Color: Highlight Tint Amount (%)", 0.0, 0.0, 100.0, "sm3ShowColor"),
          F("sm3MidContrast", "Color: Midtone Contrast", 1.0, 0.0, 3.0, "sm3ShowColor"),
          F("sm3SoftClip", "Color: Soft Clip Knee", 0.0, 0.0, 1.0, "sm3ShowColor")]
    P += [B("sm3ShowDetail", "Detail: Show Section"),
          F("sm3Sharpen", "Detail: Sharpen Amount (%)", 0.0, 0.0, 300.0, "sm3ShowDetail"),
          F("sm3SharpenRadius", "Detail: Sharpen Radius (px)", 1.0, 0.25, 16.0, "sm3ShowDetail"),
          F("sm3Clarity", "Detail: Clarity (%)", 0.0, -100.0, 200.0, "sm3ShowDetail"),
          F("sm3Texture", "Detail: Texture Amount (%)", 0.0, -100.0, 200.0, "sm3ShowDetail"),
          F("sm3EdgeDarken", "Detail: Edge Darken (%)", 0.0, 0.0, 100.0, "sm3ShowDetail"),
          F("sm3EdgeLighten", "Detail: Edge Lighten (%)", 0.0, 0.0, 100.0, "sm3ShowDetail"),
          F("sm3GlowAmt", "Glow Ext: Amount (%)", 0.0, 0.0, 300.0, "sm3ShowDetail"),
          F("sm3GlowThr", "Glow Ext: Threshold", 0.7, 0.0, 2.0, "sm3ShowDetail"),
          F("sm3GlowRadius", "Glow Ext: Radius (px)", 24.0, 1.0, 256.0, "sm3ShowDetail"),
          C("sm3GlowTint", "Glow Ext: Tint", "#FFFFFF", "sm3ShowDetail"),
          F("sm3Halation", "Glow Ext: Halation (%)", 0.0, 0.0, 200.0, "sm3ShowDetail"),
          F("sm3ChromaFringe", "Detail: Chromatic Fringe (px)", 0.0, 0.0, 32.0, "sm3ShowDetail")]
    P += [B("sm3ShowAnim", "Animation: Show Section"),
          F("sm3GrainAmt", "Texture: Grain Amount (%)", 0.0, 0.0, 100.0, "sm3ShowAnim"),
          F("sm3GrainSize", "Texture: Grain Size (px)", 1.0, 0.25, 8.0, "sm3ShowAnim"),
          F("sm3GrainColor", "Texture: Grain Colour (%)", 0.0, 0.0, 100.0, "sm3ShowAnim"),
          I("sm3Seed", "Texture: Seed", 1, 0, 999, "sm3ShowAnim"),
          F("sm3Flicker", "Animation: Flicker (%)", 0.0, 0.0, 100.0, "sm3ShowAnim"),
          F("sm3FlickerSpeed", "Animation: Flicker Speed (Hz)", 8.0, 0.1, 60.0, "sm3ShowAnim"),
          F("sm3Pulse", "Animation: Pulse Amount (%)", 0.0, 0.0, 100.0, "sm3ShowAnim"),
          F("sm3PulseSpeed", "Animation: Pulse Speed (Hz)", 1.0, 0.01, 10.0, "sm3ShowAnim"),
          F("sm3PulsePhase", "Animation: Pulse Phase (deg)", 0.0, -360.0, 360.0, "sm3ShowAnim"),
          F("sm3VigAmt", "Texture: Vignette (%)", 0.0, 0.0, 100.0, "sm3ShowAnim"),
          F("sm3VigRadius", "Texture: Vignette Radius", 0.75, 0.1, 2.0, "sm3ShowAnim"),
          F("sm3VigSoft", "Texture: Vignette Softness", 0.5, 0.0, 1.0, "sm3ShowAnim")]
    P += [B("sm3ShowAlpha", "Alpha: Show Section"),
          F("sm3AlphaGain", "Alpha: Gain", 1.0, 0.0, 4.0, "sm3ShowAlpha"),
          F("sm3AlphaGamma", "Alpha: Gamma", 1.0, 0.1, 4.0, "sm3ShowAlpha"),
          F("sm3AlphaChoke", "Alpha: Choke (px)", 0.0, -32.0, 32.0, "sm3ShowAlpha"),
          F("sm3PremultFix", "Alpha: Premultiply Fix (%)", 0.0, 0.0, 100.0, "sm3ShowAlpha"),
          E("sm3BlendMode", "Blend: Mode",
            ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
             "Hard Light", "Darken", "Lighten", "Difference"], 0, "sm3ShowAlpha"),
          F("sm3Mix", "Blend: Mix With Source (%)", 100.0, 0.0, 100.0, "sm3ShowAlpha"),
          F("sm3Opacity", "Blend: Opacity (%)", 100.0, 0.0, 100.0, "sm3ShowAlpha")]
    return [p for p in P if p["id"] not in existing_ids]

POST_GLSL = r"""
// ---- V3 extension pipeline (own maths, neutral defaults) ----
float sm3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
float sm3_matte_val(vec4 q_m) {
    int q_mu = int(floor(sm3MatteUse + 0.5));
    return q_mu == 0 ? sm3_lum(q_m.rgb) : q_mu == 1 ? q_m.a
         : q_mu == 2 ? q_m.r : q_mu == 3 ? q_m.g : q_m.b;
}
__FAMILY__
vec4 sm3_post(vec4 q_premul, vec2 q_uv) {
    // Section toggles only gate UI visibility (visible_if); the controls
    // themselves stay live so presets/expressions keep working.
    float q_ui = sm3ShowMask + sm3ShowColor + sm3ShowDetail + sm3ShowAnim
               + sm3ShowAlpha + sm3ShowFamily;
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    q_c *= 1.0 + q_ui * 0.0;
    if (sm3Background_connected) {
        vec4 q_bg_p = textureLod(sm3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * sm3BgBrightness;
        float q_bk = clamp(q_bg_p.a, 0.0, 1.0) * sm3BgOpacity / 100.0;
        int q_bm = int(floor(sm3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a, 0.0, 1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0)) * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    q_c = (q_c - sm3BlackPoint) / max(sm3WhitePoint - sm3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(sm3GammaR, 0.05), 1.0 / max(sm3GammaG, 0.05), 1.0 / max(sm3GammaB, 0.05)));
    q_c = q_c * vec3(sm3GainR, sm3GainG, sm3GainB) + vec3(sm3LiftR, sm3LiftG, sm3LiftB);
    float q_l0 = sm3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (sm3Vibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, sm3ShadowTint.rgb * max(q_l0, 0.05), q_sh * sm3ShadowTintAmt / 100.0);
    q_c = mix(q_c, sm3HighTint.rgb * max(q_l0, 0.05), q_hi * sm3HighTintAmt / 100.0);
    q_c = max((q_c - 0.18) * sm3MidContrast + 0.18, vec3(0.0));
    if (sm3SoftClip > 0.001) {
        float q_k = 1.0 - sm3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    if (abs(sm3Sharpen) > 0.01 || abs(sm3Clarity) > 0.01 || abs(sm3Texture) > 0.01
        || sm3EdgeDarken > 0.01 || sm3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(sm3SharpenRadius, 0.25)));
        float q_c0 = sm3_lum(q_src);
        float q_bl = 0.25 * (sm3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (sm3Sharpen / 100.0 + sm3Texture / 200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (sm3Clarity / 200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * sm3EdgeDarken / 100.0 * 0.6;
        q_c += q_edge * sm3EdgeLighten / 100.0 * 0.35;
    }
    if (sm3GlowAmt > 0.01 || sm3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * sm3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - sm3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * sm3GlowTint.rgb * (sm3GlowAmt / 100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (sm3Halation / 100.0);
    }
    if (sm3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(sm3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(sm3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r / q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b / q_b.a : q_b.b, q_k);
    }
    sm3_family(q_c, q_a, q_uv, q_src);
    if (sm3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(sm3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(sm3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t * 0.37), fx_hash(q_gp + 47.3 + q_t * 0.37),
                         fx_hash(q_gp + 23.9 + q_t * 0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, sm3GrainColor / 100.0) * (sm3GrainAmt / 100.0) * 0.35;
    }
    if (sm3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * sm3FlickerSpeed), float(sm3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * sm3Flicker / 100.0;
    }
    if (sm3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * sm3PulseSpeed * 6.2831853 + sm3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * sm3Pulse / 200.0;
    }
    if (sm3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(sm3VigRadius, sm3VigRadius - max(sm3VigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, sm3VigAmt / 100.0);
    }
    q_a = pow(clamp(q_a * sm3AlphaGain, 0.0, 1.0), 1.0 / max(sm3AlphaGamma, 0.05));
    if (abs(sm3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(sm3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).a);
        float q_target = sm3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na);
        q_a = clamp(mix(q_a, q_target, clamp(abs(sm3AlphaChoke) / 32.0, 0.0, 1.0)), 0.0, 1.0);
    }
    if (sm3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a, 0.001), sm3PremultFix / 100.0);
    float q_mixk = sm3Mix / 100.0;
    if (sm3Matte_connected) {
        float q_mv = sm3_matte_val(textureLod(sm3Matte, q_uv, 0.0));
        if (sm3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (sm3MatteFeather > 0.01 || abs(sm3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(sm3MatteFeather, abs(sm3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(0.0, q_e.y), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(0.0, q_e.y), 0.0)));
            q_mv = mix(q_mv, q_avg, clamp(sm3MatteFeather / 100.0, 0.0, 1.0));
            q_mv = clamp(q_mv + sm3MatteChoke / 100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(sm3CombineMasks + 0.5));
        float q_gate = q_cm == 0 ? clamp(q_mv * 1.5, 0.0, 1.0)
                     : q_cm == 1 ? q_mv * q_mv
                     : q_cm == 2 ? q_mv : abs(q_mv - 0.5) * 2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(sm3MatteOpacity, 0.0, 1.0);
    }
    vec3 q_blended = fx_blend(max(q_src, vec3(0.0)), max(q_c, vec3(0.0)), sm3BlendMode);
    vec3 q_rgb = mix(max(q_src, vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * sm3Opacity / 100.0;
    return vec4(max(q_rgb, vec3(0.0)) * q_out_a, q_out_a);
}
"""

# ---------------------------------------------------------------- fixes
# Clear errors only (research spot-checks 2026-12-19, see report):
#  * duplicate labels where the finishing section repeats an original
#    control's label -> finishing copy gets a "Finish:" prefix;
#  * Pixel Sorter 4 is documented to start in Simple mode (Mode default);
#  * clearly integral controls typed float -> int (preset values coerced).
INT_FIX = {("amalgam", "pyramidLevels"), ("color-warp", "detailOctaves"),
           ("degrain", "seed"), ("dither-works", "levels"),
           ("fractal-terrain", "seed"), ("regrain", "seed"),
           ("text-border", "dashFrequency"), ("thicc-pro", "dashFrequency"),
           ("vortex-sort", "seed"), ("voxel-sorter", "depthSteps"),
           ("zb-fryer", "iterations"), ("zb-fryer", "posterizeFry"),
           ("zb-lorenz-system", "trailSteps"), ("zb-oscilloscope", "stepsPerLoop"),
           ("zb-slitscan", "timeBands"), ("zb-vectory", "particleDensity")}

def apply_fixes(slug, m):
    seen = {}
    for p in m["params"]:
        if p["label"] in seen and not p["id"].startswith("sm3"):
            p["label"] = ("Finish: " + p["label"])[:48]
        seen[p["label"]] = p["id"]
        if (slug, p["id"]) in INT_FIX and p["type"] == "float":
            p["type"] = "int"
            p["default"] = int(round(p["default"]))
            p["min"] = int(round(p["min"])); p["max"] = int(round(p["max"]))
    if slug == "pixel-sorter-4":
        for p in m["params"]:
            if p["id"] == "sortMode":
                p["default"] = 0  # documented Simple-mode start
    by_id = {p["id"]: p for p in m["params"]}
    for preset in m["presets"]:
        for k, v in list(preset["set"].items()):
            p = by_id.get(k)
            if p and p["type"] == "int" and isinstance(v, (int, float)):
                preset["set"][k] = int(min(max(round(v), p["min"]), p["max"]))

# ---------------------------------------------------------------- audit
def audit(slug, d, m):
    errs = []
    ids = [p["id"] for p in m["params"]]
    if len(ids) != len(set(ids)): errs.append("duplicate param ids")
    if not 90 <= len(ids) <= 160: errs.append(f"param count {len(ids)}")
    if m.get("version") != VERSION: errs.append(f"version {m.get('version')}")
    if len(m["category"]) > 32: errs.append("category >32")
    if len(m["name"]["en"]) > 64: errs.append("name >64")
    for lang, v in m["description"].items():
        if len(v) > 512: errs.append(f"description {lang} >512")
    glsl = "".join((d / p["shader"]).read_text(encoding="utf-8") for p in m["passes"])
    labels = [p["label"] for p in m["params"]]
    if len(labels) != len(set(labels)): errs.append("duplicate labels")
    for p in m["params"]:
        if len(p["label"]) > 48: errs.append(f"label >48 {p['id']}")
        if len(p["id"]) > 32: errs.append(f"id >32 {p['id']}")
        if not re.search(r"\b" + re.escape(p["id"]) + r"\b", glsl):
            errs.append(f"unused param {p['id']}")
        if p["type"] in ("float", "int", "angle") and not p["min"] <= p["default"] <= p["max"]:
            errs.append(f"default out of range {p['id']}")
        if p["type"] == "enum" and not 0 <= p["default"] < len(p["options"]):
            errs.append(f"enum default {p['id']}")
        vis = p.get("visible_if")
        if vis and vis["param"] not in ids: errs.append(f"visible_if target {p['id']}")
    if len(m["presets"]) != 14: errs.append(f"presets {len(m['presets'])}")
    defaults = {p["id"]: p["default"] for p in m["params"]
                if p["type"] not in ("layerImage", "curve", "gradient")}
    for preset in m["presets"]:
        if not preset["set"]: errs.append(f"empty preset {preset['id']}")
        for k in preset["set"]:
            if k not in ids: errs.append(f"preset unknown param {k}")
    dp = [p for p in m["presets"] if p["id"] == "default"]
    if not dp or dp[0]["name"] != "Default" or dp[0]["set"] != defaults:
        errs.append("Default preset != all defaults")
    if errs:
        raise SystemExit(f"{slug}: " + "; ".join(errs))

# ---------------------------------------------------------------- AEP
UNIT_RE = re.compile(r"\s*\((%|px|deg|deg/s|deg FOV|Hz|stops|x|cm|mm|fps|cycles/sec|"
                     r"TVL|voxels across|trail length px|density)\)\s*$")
def aep_entry(slug, m):
    params, seq = [], 0
    for p in m["params"]:
        ext = p["id"].startswith("sm3")
        mo = UNIT_RE.search(p["label"])
        unit = mo.group(1) if mo else ("deg" if p["type"] == "angle"
                                       else "uv (0..1)" if p["type"] == "point" else None)
        label = UNIT_RE.sub("", p["label"])
        if ext:
            entry = {"id": p["id"], "aeMatchName": None, "aeLabel": label,
                     "unit": unit, "scale": 1, "extension": True}
        else:
            seq += 1
            entry = {"id": p["id"], "aeMatchName": f"{slug}-{seq:04d}",
                     "aeLabel": label, "unit": unit, "scale": 1, "extension": False}
        if p["type"] == "enum":
            entry["options"] = p["options"]
        params.append(entry)
    return {"pluginId": m["id"], "slug": slug, "aeMatchName": None,
            "aeName": m["name"]["en"],
            "matchNameConfidence": "unknown: no public documentation of the AE "
                "matchName for this small-vendor effect was found; aeMatchName is "
                "null and param aeMatchNames are sequential placeholders "
                "(<slug>-NNNN over the original params in panel order, extension "
                "params excluded) with low confidence. Needs sample-AEP verification.",
            "params": params}

# ---------------------------------------------------------------- transform
def transform(d):
    slug = d.name
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    apply_fixes(slug, m)
    already = m.get("version") == VERSION and any(
        p["id"] == "sm3ShowMask" for p in m["params"])
    if not already:
        fam = FAMILY_OF[slug]
        existing = {p["id"] for p in m["params"]}
        add = [p for p in family_params(fam) if p["id"] not in existing]
        add += common_params(existing | {p["id"] for p in add})
        m["params"] = m["params"] + add
        final = m["passes"][-1]["shader"]
        glsl = (d / final).read_text(encoding="utf-8")
        assert "sm3_core" not in glsl, slug
        glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                          r"vec4 sm3_core(vec2 \1)", glsl, count=1)
        assert n == 1, slug
        glsl += POST_GLSL.replace("__FAMILY__", FAMILY_GLSL[fam])
        glsl += "\nvec4 aurea_main(vec2 uv) { return sm3_post(sm3_core(uv), uv); }\n"
        (d / final).write_text(glsl, encoding="utf-8")
        m["version"] = VERSION
        m["margin"] = min(max(int(m.get("margin", 0)), 192), 4096)
    # presets: extend with new defaults; Default = all defaults exactly
    defaults = {p["id"]: p["default"] for p in m["params"]
                if p["type"] not in ("layerImage", "curve", "gradient")}
    for preset in m["presets"]:
        if preset["id"] == "default":
            preset["set"] = dict(defaults)
        else:
            for k, v in defaults.items():
                preset["set"].setdefault(k, v)
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    audit(slug, d, m)
    return slug, m["name"]["en"], len(m["params"]), FAMILY_OF[slug], aep_entry(slug, m)

def main():
    dirs = sorted(p for p in SRC.iterdir() if (p / "plugin.json").exists())
    assert len(dirs) == 56, len(dirs)
    assert set(FAMILY_OF) == {d.name for d in dirs}, \
        set(FAMILY_OF) ^ {d.name for d in dirs}
    frag = []
    for d in dirs:
        slug, name, n, fam, entry = transform(d)
        frag.append(entry)
        print(f"{slug:28} {name:32} params={n} family={fam}")
    out = ROOT / "docs" / "aep" / "_frag_small.json"
    out.write_text(json.dumps(frag, indent=1), encoding="utf-8")
    ns = [len(e["params"]) for e in frag]
    print(f"total {len(frag)} plugins, params {min(ns)}-{max(ns)}, "
          f"wrote {out.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
