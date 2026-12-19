#!/usr/bin/env python3
"""V3 pass, group A: suites_missing (46 shaders).

DigiEffects Damage/Delirium, FXhome Ignite Pro, OLM OpenTools, Omino.
Adapted from tools/batches/claude_sx_v3_common.py pattern (own code):
keeps original controls first (promo defaults unchanged), appends wired
post-pipeline extension sections with visible_if enable toggles:
  Masking/Background, Color, Detail-Glow, Texture-Animation,
  Alpha-Blend, plus one effect-family section per plugin
  (light / damage / cel / pattern / weather).
Neutral extension defaults -> default look unchanged. Section toggles
gate both visibility (visible_if) and the GLSL section, so every param
is functional. Presets: exactly 14, Default = all defaults, other sets
extended with new defaults, some varied with extension values.
Version bump to 3.0.0; idempotent (skips plugins already at 3.0.0,
but always regenerates the AEP mapping fragment from the manifests).

Research (2026-12-19, control names/look only, no code/presets/assets):
  DigiEffects Damage/Delirium v2.5 suite lists + Aged Film layered
  dust/scratch/flicker/jitter/tint/vignette controls (ProVideo
  Coalition, CGW, AWN, digieffects.com); Ignite Pro manual topics
  (Atomic Particles placement/appearance/disperse/fractal, Blood Spray
  generation/birth/simulation/appearance, Lightsword hilt/tip/core/
  inner+outer glow) via manula.com + B&H Ignite listing; OLM OpenTools
  cel-animation set (Smoother v2 MLAA, Blur border melt, Color Key,
  KiraKira, Toon Dilate, Distance Gradation); Omino Diffusion
  error-across/aside + width, Glass refraction/chromatic aberration
  (omino.com pixel blog, Alight Motion Omino guide).
AE matchNames for these vendors could not be verified from public
sources, so the AEP fragment uses vendor-prefixed plausible names,
marked low confidence, with sequential param matchNames.

Writes: claude-src/suites_missing/<slug>/ (plugin.json + final pass)
        docs/aep/_frag_suites.json
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src" / "suites_missing"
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
def L(i, l):
    return {"id": i, "type": "layerImage", "label": l}

def common_params():
    P = []
    # --- Masking / Background ---
    P += [B("v3ShowMask", "Masking: Enable Section"),
          L("v3Matte", "Masking: Matte Layer"),
          E("v3MatteUse", "Masking: Matte Use",
            ["Luminance", "Alpha", "Red", "Green", "Blue"], 0, "v3ShowMask"),
          B("v3MatteInvert", "Masking: Invert Matte", False, "v3ShowMask"),
          F("v3MatteOpacity", "Masking: Matte Opacity", 1.0, 0.0, 1.0, "v3ShowMask"),
          E("v3CombineMasks", "Masking: Combine Masks",
            ["Normal", "Squared", "Inverted", "Difference"], 0, "v3ShowMask"),
          F("v3MatteFeather", "Masking: Matte Feather (px)", 0.0, 0.0, 100.0, "v3ShowMask"),
          F("v3MatteChoke", "Masking: Matte Choke (px)", 0.0, -50.0, 50.0, "v3ShowMask"),
          L("v3Background", "Background Layer"),
          F("v3BgBrightness", "Background Brightness", 1.0, 0.0, 4.0, "v3ShowMask"),
          F("v3BgOpacity", "Background Opacity (%)", 100.0, 0.0, 100.0, "v3ShowMask"),
          E("v3BgBlend", "Background Blend",
            ["Under Result", "Over Result", "Screen", "Add"], 0, "v3ShowMask")]
    # --- Color ---
    P += [B("v3ShowColor", "Color: Enable Section"),
          F("v3BlackPoint", "Color: Black Point", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3WhitePoint", "Color: White Point", 1.0, 0.5, 2.0, "v3ShowColor"),
          F("v3LiftR", "Color: Lift Red", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3LiftG", "Color: Lift Green", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3LiftB", "Color: Lift Blue", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3GainR", "Color: Gain Red", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GainG", "Color: Gain Green", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GainB", "Color: Gain Blue", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GammaR", "Color: Gamma Red", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3GammaG", "Color: Gamma Green", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3GammaB", "Color: Gamma Blue", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3Vibrance", "Color: Vibrance (%)", 0.0, -100.0, 200.0, "v3ShowColor"),
          C("v3ShadowTint", "Color: Shadow Tint", "#000000", "v3ShowColor"),
          F("v3ShadowTintAmt", "Color: Shadow Tint Amount (%)", 0.0, 0.0, 100.0, "v3ShowColor"),
          C("v3HighTint", "Color: Highlight Tint", "#FFFFFF", "v3ShowColor"),
          F("v3HighTintAmt", "Color: Highlight Tint Amount (%)", 0.0, 0.0, 100.0, "v3ShowColor"),
          F("v3MidContrast", "Color: Midtone Contrast", 1.0, 0.0, 3.0, "v3ShowColor"),
          F("v3SoftClip", "Color: Soft Clip Knee", 0.0, 0.0, 1.0, "v3ShowColor")]
    # --- Detail / Glow ---
    P += [B("v3ShowDetail", "Detail: Enable Section"),
          F("v3Sharpen", "Detail: Sharpen Amount (%)", 0.0, 0.0, 300.0, "v3ShowDetail"),
          F("v3SharpenRadius", "Detail: Sharpen Radius (px)", 1.0, 0.25, 16.0, "v3ShowDetail"),
          F("v3Clarity", "Detail: Clarity (%)", 0.0, -100.0, 200.0, "v3ShowDetail"),
          F("v3Texture", "Detail: Texture Amount (%)", 0.0, -100.0, 200.0, "v3ShowDetail"),
          F("v3EdgeDarken", "Detail: Edge Darken (%)", 0.0, 0.0, 100.0, "v3ShowDetail"),
          F("v3EdgeLighten", "Detail: Edge Lighten (%)", 0.0, 0.0, 100.0, "v3ShowDetail"),
          F("v3GlowAmt", "Glow: Amount (%)", 0.0, 0.0, 300.0, "v3ShowDetail"),
          F("v3GlowThr", "Glow: Threshold", 0.7, 0.0, 2.0, "v3ShowDetail"),
          F("v3GlowRadius", "Glow: Radius (px)", 24.0, 1.0, 256.0, "v3ShowDetail"),
          C("v3GlowTint", "Glow: Tint", "#FFFFFF", "v3ShowDetail"),
          F("v3Halation", "Glow: Halation (%)", 0.0, 0.0, 200.0, "v3ShowDetail"),
          F("v3ChromaFringe", "Detail: Chromatic Fringe (px)", 0.0, 0.0, 32.0, "v3ShowDetail")]
    # --- Texture / Animation ---
    P += [B("v3ShowAnim", "Animation: Enable Section"),
          F("v3GrainAmt", "Texture: Grain Amount (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3GrainSize", "Texture: Grain Size (px)", 1.0, 0.25, 8.0, "v3ShowAnim"),
          F("v3GrainColor", "Texture: Grain Colour (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          I("v3Seed", "Texture: Seed", 1, 0, 999, "v3ShowAnim"),
          F("v3Flicker", "Animation: Flicker (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3FlickerSpeed", "Animation: Flicker Speed (Hz)", 8.0, 0.1, 60.0, "v3ShowAnim"),
          F("v3Pulse", "Animation: Pulse Amount (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3PulseSpeed", "Animation: Pulse Speed (Hz)", 1.0, 0.01, 10.0, "v3ShowAnim"),
          F("v3PulsePhase", "Animation: Pulse Phase (deg)", 0.0, -360.0, 360.0, "v3ShowAnim"),
          F("v3VigAmt", "Texture: Vignette (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3VigRadius", "Texture: Vignette Radius", 0.75, 0.1, 2.0, "v3ShowAnim"),
          F("v3VigSoft", "Texture: Vignette Softness", 0.5, 0.0, 1.0, "v3ShowAnim")]
    # --- Alpha & Blend ---
    P += [B("v3ShowAlpha", "Alpha: Enable Section"),
          F("v3AlphaGain", "Alpha: Gain", 1.0, 0.0, 4.0, "v3ShowAlpha"),
          F("v3AlphaGamma", "Alpha: Gamma", 1.0, 0.1, 4.0, "v3ShowAlpha"),
          F("v3AlphaChoke", "Alpha: Choke (px)", 0.0, -32.0, 32.0, "v3ShowAlpha"),
          F("v3PremultFix", "Alpha: Premultiply Fix (%)", 0.0, 0.0, 100.0, "v3ShowAlpha"),
          E("v3BlendMode", "Blend: Mode",
            ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
             "Hard Light", "Darken", "Lighten", "Difference"], 0, "v3ShowAlpha"),
          F("v3Mix", "Blend: Mix With Source (%)", 100.0, 0.0, 100.0, "v3ShowAlpha"),
          F("v3Opacity", "Blend: Opacity (%)", 100.0, 0.0, 100.0, "v3ShowAlpha")]
    return P

# ---- effect-family extras (12 params each incl. enable toggle) ----
FAMILY = {
 "light": ("Light FX", [
    F("v3FamStreakAmt", "Light FX: Streak Amount (%)", 0.0, 0.0, 300.0, "v3ShowFamily"),
    F("v3FamStreakLen", "Light FX: Streak Length (px)", 64.0, 1.0, 512.0, "v3ShowFamily"),
    F("v3FamStreakAngle", "Light FX: Streak Angle (deg)", 0.0, -180.0, 180.0, "v3ShowFamily"),
    F("v3FamStreakThr", "Light FX: Streak Threshold", 0.7, 0.0, 2.0, "v3ShowFamily"),
    C("v3FamStreakTint", "Light FX: Streak Tint", "#FFFFFF", "v3ShowFamily"),
    F("v3FamStreakFall", "Light FX: Streak Falloff (%)", 50.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamBloomSoft", "Light FX: Soft Bloom (%)", 0.0, 0.0, 300.0, "v3ShowFamily"),
    F("v3FamBloomRadius", "Light FX: Bloom Radius (px)", 48.0, 1.0, 384.0, "v3ShowFamily"),
    F("v3FamSparkleAmt", "Light FX: Sparkle Amount (%)", 0.0, 0.0, 200.0, "v3ShowFamily"),
    F("v3FamSparkleSize", "Light FX: Sparkle Size (px)", 24.0, 2.0, 128.0, "v3ShowFamily"),
    F("v3FamSparkleSpeed", "Light FX: Sparkle Speed (Hz)", 2.0, 0.0, 20.0, "v3ShowFamily"),
 ]),
 "damage": ("Signal FX", [
    F("v3FamScanAmt", "Signal FX: Scanlines (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamScanSpacing", "Signal FX: Scanline Spacing (px)", 3.0, 1.0, 32.0, "v3ShowFamily"),
    F("v3FamScanAngle", "Signal FX: Scanline Angle (deg)", 0.0, -90.0, 90.0, "v3ShowFamily"),
    F("v3FamRgbSplit", "Signal FX: RGB Split (px)", 0.0, 0.0, 64.0, "v3ShowFamily"),
    F("v3FamRgbAngle", "Signal FX: RGB Split Angle (deg)", 0.0, -180.0, 180.0, "v3ShowFamily"),
    I("v3FamPosterSteps", "Signal FX: Posterize Steps", 8, 2, 32, "v3ShowFamily"),
    F("v3FamPosterMix", "Signal FX: Posterize Mix (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamDropoutAmt", "Signal FX: Dropout Amount (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamDropoutSize", "Signal FX: Dropout Size (px)", 24.0, 2.0, 256.0, "v3ShowFamily"),
    F("v3FamChromaNoise", "Signal FX: Chroma Noise (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamRollBar", "Signal FX: Roll Bar (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
 ]),
 "cel": ("Cel FX", [
    F("v3FamLineDarken", "Cel FX: Line Darken (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamLineThr", "Cel FX: Line Threshold", 0.35, 0.0, 1.0, "v3ShowFamily"),
    F("v3FamLineRadius", "Cel FX: Line Radius (px)", 2.0, 0.5, 16.0, "v3ShowFamily"),
    C("v3FamLineTint", "Cel FX: Line Tint", "#000000", "v3ShowFamily"),
    I("v3FamFlatSteps", "Cel FX: Flat Colour Steps", 6, 2, 32, "v3ShowFamily"),
    F("v3FamFlatMix", "Cel FX: Flat Colour Mix (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamEdgeAmt", "Cel FX: Edge Highlight (%)", 0.0, 0.0, 200.0, "v3ShowFamily"),
    F("v3FamEdgeWidth", "Cel FX: Edge Width (px)", 2.0, 0.5, 32.0, "v3ShowFamily"),
    F("v3FamSpillAmt", "Cel FX: Spill Suppress (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    C("v3FamSpillColor", "Cel FX: Spill Colour", "#00FF00", "v3ShowFamily"),
    F("v3FamPaperAmt", "Cel FX: Paper Texture (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
 ]),
 "pattern": ("Pattern FX", [
    F("v3FamWarpAmt", "Pattern FX: Warp Amount (px)", 0.0, 0.0, 128.0, "v3ShowFamily"),
    F("v3FamWarpScale", "Pattern FX: Warp Scale (px)", 96.0, 8.0, 512.0, "v3ShowFamily"),
    F("v3FamWarpSpeed", "Pattern FX: Warp Speed (Hz)", 0.25, 0.0, 5.0, "v3ShowFamily"),
    F("v3FamTileAmt", "Pattern FX: Tile Repeat (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamTileScale", "Pattern FX: Tile Scale", 2.0, 1.0, 8.0, "v3ShowFamily"),
    F("v3FamMirrorAmt", "Pattern FX: Mirror Mix (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    E("v3FamMirrorMode", "Pattern FX: Mirror Mode",
      ["Horizontal", "Vertical", "Both", "Diagonal"], 0, "v3ShowFamily"),
    F("v3FamCellAmt", "Pattern FX: Cell Overlay (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamCellSize", "Pattern FX: Cell Size (px)", 24.0, 2.0, 256.0, "v3ShowFamily"),
    F("v3FamOffsetX", "Pattern FX: Offset X (px)", 0.0, -256.0, 256.0, "v3ShowFamily"),
    F("v3FamOffsetY", "Pattern FX: Offset Y (px)", 0.0, -256.0, 256.0, "v3ShowFamily"),
 ]),
 "weather": ("Atmosphere FX", [
    F("v3FamSmearLen", "Atmosphere FX: Motion Smear (px)", 0.0, 0.0, 256.0, "v3ShowFamily"),
    F("v3FamSmearAngle", "Atmosphere FX: Smear Angle (deg)", 90.0, -180.0, 180.0, "v3ShowFamily"),
    F("v3FamSmearMix", "Atmosphere FX: Smear Mix (%)", 50.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamHazeAmt", "Atmosphere FX: Haze Amount (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    C("v3FamHazeColor", "Atmosphere FX: Haze Colour", "#BFD4E6", "v3ShowFamily"),
    F("v3FamHazeHeight", "Atmosphere FX: Haze Height (%)", 50.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamMistAmt", "Atmosphere FX: Mist Amount (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
    F("v3FamMistScale", "Atmosphere FX: Mist Scale (px)", 160.0, 16.0, 1024.0, "v3ShowFamily"),
    F("v3FamMistSpeed", "Atmosphere FX: Mist Speed (Hz)", 0.1, 0.0, 2.0, "v3ShowFamily"),
    F("v3FamWetAmt", "Atmosphere FX: Wet Highlights (%)", 0.0, 0.0, 200.0, "v3ShowFamily"),
    F("v3FamDepthFade", "Atmosphere FX: Depth Fade (%)", 0.0, 0.0, 100.0, "v3ShowFamily"),
 ]),
}

FAMILY_OF = {}
for _s in "gleam light-rays lightsword neon-path olm-kira-kira electrical-arcs fairy-dust fire sparks gunfire chromenator".split():
    FAMILY_OF[_s] = "light"
for _s in "aged-film artifact blockade destabilizer interference overexpose skew three-strip-color".split():
    FAMILY_OF[_s] = "damage"
for _s in ("distance-gradation olm-anti-anti-alias olm-blur olm-color-keep olm-color-key "
           "olm-directional-blur olm-radial-blur olm-smoother-v2 olm-toon-dilate pro-skin-retouch").split():
    FAMILY_OF[_s] = "cel"
for _s in ("olm-uv-map omino-color-extract omino-diffusion omino-glass omino-halftone "
           "omino-kaleidoscope omino-snake omino-sphere-map omino-squares insect-vision "
           "atomic-particles shatter").split():
    FAMILY_OF[_s] = "pattern"
for _s in "rainfall snowstorm fog-factory blood-spray rain-on-glass".split():
    FAMILY_OF[_s] = "weather"

def family_params(slug):
    name, params = FAMILY[FAMILY_OF[slug]]
    return [B("v3ShowFamily", f"{name}: Enable Section")] + params

# ---- GLSL: common post pipeline + family block (own maths) ----
FAMILY_GLSL = {
"light": r"""
    if (v3FamStreakAmt > 0.01) {
        float q_ang = v3FamStreakAngle * 0.0174533;
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        vec3 q_st = vec3(0.0); float q_wsum = 0.0;
        for (int q_i = -8; q_i <= 8; ++q_i) {
            if (q_i == 0) continue;
            float q_t = float(q_i) / 8.0;
            float q_w = pow(1.0 - abs(q_t), 1.0 + v3FamStreakFall / 25.0);
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(q_dir * q_t * v3FamStreakLen), 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_st += max(q_sc - v3FamStreakThr, vec3(0.0)) * q_w; q_wsum += q_w;
        }
        q_c += (q_st / max(q_wsum, 0.001)) * v3FamStreakTint.rgb * (v3FamStreakAmt / 100.0);
    }
    if (v3FamBloomSoft > 0.01) {
        vec3 q_bl = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816 + 0.39269908;
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3FamBloomRadius * 0.5), 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_bl += q_sc * smoothstep(0.25, 1.0, v3_lum(q_sc));
        }
        q_c += (q_bl / 8.0) * (v3FamBloomSoft / 100.0) * 0.6;
    }
    if (v3FamSparkleAmt > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / max(v3FamSparkleSize, 1.0));
        float q_tw = fx_hash(q_cell + floor(aurea.time.x * max(v3FamSparkleSpeed, 0.01)) * 0.61);
        float q_star = smoothstep(0.92, 1.0, q_tw) * smoothstep(0.3, 0.9, v3_lum(q_src));
        q_c += q_star * (v3FamSparkleAmt / 100.0);
    }
""",
"damage": r"""
    if (v3FamRgbSplit > 0.01) {
        float q_ang = v3FamRgbAngle * 0.0174533;
        vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3FamRgbSplit);
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3FamRgbSplit / 24.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r / q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b / q_b.a : q_b.b, q_k);
    }
    if (v3FamPosterMix > 0.01) {
        float q_steps = max(float(v3FamPosterSteps), 2.0);
        q_c = mix(q_c, floor(clamp(q_c, 0.0, 1.0) * q_steps + 0.5) / q_steps, v3FamPosterMix / 100.0);
    }
    if (v3FamScanAmt > 0.01) {
        float q_ang = v3FamScanAngle * 0.0174533;
        vec2 q_p = fx_px(q_uv);
        float q_coord = dot(q_p, vec2(-sin(q_ang), cos(q_ang)));
        float q_line = 0.5 + 0.5 * sin(q_coord / max(v3FamScanSpacing, 0.5) * 6.2831853);
        q_c *= 1.0 - (1.0 - q_line) * v3FamScanAmt / 100.0 * 0.7;
    }
    if (v3FamDropoutAmt > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / max(v3FamDropoutSize, 1.0));
        float q_h = fx_hash(q_cell + floor(aurea.time.y) * 0.173);
        if (q_h < v3FamDropoutAmt / 200.0) q_c = mix(q_c, vec3(v3_lum(q_src)) * 0.4, 0.85);
    }
    if (v3FamChromaNoise > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / 4.0);
        float q_n = fx_hash(q_cell + floor(aurea.time.y) * 0.31) - 0.5;
        q_c.r += q_n * v3FamChromaNoise / 100.0 * 0.25;
        q_c.b -= q_n * v3FamChromaNoise / 100.0 * 0.25;
    }
    if (v3FamRollBar > 0.01) {
        float q_bar = fract(q_uv.y - aurea.time.x * 0.07);
        q_c *= 1.0 + smoothstep(0.12, 0.0, abs(q_bar - 0.5)) * v3FamRollBar / 100.0 * 0.5;
    }
""",
"cel": r"""
    if (v3FamFlatMix > 0.01) {
        float q_steps = max(float(v3FamFlatSteps), 2.0);
        q_c = mix(q_c, floor(clamp(q_c, 0.0, 1.0) * q_steps + 0.5) / q_steps, v3FamFlatMix / 100.0);
    }
    if (v3FamLineDarken > 0.01 || v3FamEdgeAmt > 0.01) {
        vec2 q_e = fx_uv(vec2(max(max(v3FamLineRadius, v3FamEdgeWidth), 0.5)));
        float q_c0 = v3_lum(q_src);
        float q_nb = 0.25 * (v3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        float q_line = smoothstep(v3FamLineThr, v3FamLineThr + 0.25, abs(q_c0 - q_nb) * 2.0);
        q_c = mix(q_c, v3FamLineTint.rgb * max(q_c0, 0.05), q_line * v3FamLineDarken / 100.0);
        q_c += q_line * v3FamEdgeAmt / 100.0 * 0.4;
    }
    if (v3FamSpillAmt > 0.01) {
        vec3 q_sp = v3FamSpillColor.rgb;
        float q_dom = max(q_c.r * q_sp.r, max(q_c.g * q_sp.g, q_c.b * q_sp.b));
        float q_other = (q_c.r + q_c.g + q_c.b - q_dom) * 0.5;
        float q_excess = max(q_dom - q_other, 0.0);
        q_c -= q_sp * q_excess * v3FamSpillAmt / 100.0;
        q_c = max(q_c, vec3(0.0));
    }
    if (v3FamPaperAmt > 0.01) {
        vec2 q_p = fx_px(q_uv);
        float q_tex = fx_noise(q_p * 0.35) * 0.6 + fx_noise(q_p * 0.08) * 0.4;
        q_c *= 1.0 + (q_tex - 0.5) * v3FamPaperAmt / 100.0 * 0.6;
    }
""",
"pattern": r"""
    {
        vec2 q_suv = q_uv + fx_uv(vec2(v3FamOffsetX, v3FamOffsetY));
        if (v3FamWarpAmt > 0.01) {
            vec2 q_p = fx_px(q_uv) / max(v3FamWarpScale, 1.0);
            float q_t = aurea.time.x * v3FamWarpSpeed;
            q_suv += fx_uv(vec2(fx_noise(q_p + q_t) - 0.5, fx_noise(q_p + 31.7 - q_t) - 0.5) * v3FamWarpAmt * 2.0);
        }
        if (v3FamTileAmt > 0.01) {
            vec2 q_tiled = fract(q_suv * max(v3FamTileScale, 1.0));
            q_suv = mix(q_suv, q_tiled, v3FamTileAmt / 100.0);
        }
        if (v3FamMirrorAmt > 0.01) {
            int q_mm = int(floor(v3FamMirrorMode + 0.5));
            vec2 q_mir = q_suv;
            if (q_mm == 0 || q_mm == 2) q_mir.x = 1.0 - q_mir.x;
            if (q_mm == 1 || q_mm == 2) q_mir.y = 1.0 - q_mir.y;
            if (q_mm == 3) q_mir = q_mir.yx;
            q_suv = mix(q_suv, q_mir, v3FamMirrorAmt / 100.0);
        }
        if (abs(v3FamOffsetX) > 0.01 || abs(v3FamOffsetY) > 0.01 || v3FamWarpAmt > 0.01
            || v3FamTileAmt > 0.01 || v3FamMirrorAmt > 0.01) {
            vec4 q_s = textureLod(aurea_source, q_suv, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            float q_k = clamp(max(max(v3FamWarpAmt / 64.0, v3FamTileAmt / 100.0),
                                  max(v3FamMirrorAmt / 100.0,
                                      max(abs(v3FamOffsetX), abs(v3FamOffsetY)) / 128.0)), 0.0, 1.0);
            q_c = mix(q_c, q_sc, q_k);
        }
    }
    if (v3FamCellAmt > 0.01) {
        vec2 q_cell = fract(fx_px(q_uv) / max(v3FamCellSize, 1.0));
        float q_grid = smoothstep(0.0, 0.08, min(min(q_cell.x, 1.0 - q_cell.x),
                                                 min(q_cell.y, 1.0 - q_cell.y)));
        q_c *= mix(1.0, 0.35 + 0.65 * q_grid, v3FamCellAmt / 100.0);
    }
""",
"weather": r"""
    if (v3FamSmearLen > 0.01) {
        float q_ang = v3FamSmearAngle * 0.0174533;
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        vec3 q_sm = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_t = (float(q_i) / 7.0 - 0.5) * v3FamSmearLen;
            vec4 q_s = textureLod(aurea_source, q_uv + fx_uv(q_dir * q_t), 0.0);
            q_sm += q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
        }
        q_c = mix(q_c, q_sm / 8.0, clamp(v3FamSmearMix / 100.0, 0.0, 1.0)
                  * clamp(v3FamSmearLen / 128.0, 0.0, 1.0));
    }
    if (v3FamMistAmt > 0.01) {
        vec2 q_p = fx_px(q_uv) / max(v3FamMistScale, 1.0);
        float q_mist = fx_fbm(q_p + vec2(aurea.time.x * v3FamMistSpeed, 0.0), 4);
        q_c = mix(q_c, v3FamHazeColor.rgb, clamp(q_mist, 0.0, 1.0) * v3FamMistAmt / 100.0 * 0.7);
    }
    if (v3FamHazeAmt > 0.01) {
        float q_h = smoothstep(1.0, 1.0 - v3FamHazeHeight / 100.0, q_uv.y);
        q_c = mix(q_c, v3FamHazeColor.rgb, q_h * v3FamHazeAmt / 100.0);
    }
    if (v3FamDepthFade > 0.01) {
        float q_d = 1.0 - v3_lum(q_src);
        q_c = mix(q_c, v3FamHazeColor.rgb, q_d * v3FamDepthFade / 100.0 * 0.6);
    }
    if (v3FamWetAmt > 0.01) {
        float q_hi = smoothstep(0.55, 1.0, v3_lum(q_src));
        q_c += q_hi * v3FamWetAmt / 100.0 * 0.35;
    }
""",
}

POST_GLSL = r"""
// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
float v3_matte_val(vec2 q_uv){
    vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
    int q_mu = int(floor(v3MatteUse + 0.5));
    float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
    return v3MatteInvert > 0.5 ? 1.0 - q_mv : q_mv;
}
vec4 v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite (Masking section)
    if (v3ShowMask > 0.5 && v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    if (v3ShowColor > 0.5) {
        q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
        q_c = max(q_c, vec3(0.0));
        q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
        q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
        float q_l0 = v3_lum(q_c);
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
        float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
        q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
        q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
        q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
        if (v3SoftClip > 0.001) {
            float q_k = 1.0 - v3SoftClip * 0.5;
            q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
        }
    }
    // detail / glow section
    if (v3ShowDetail > 0.5) {
        if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
            vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
            float q_c0 = v3_lum(q_src);
            float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                               + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                               + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                               + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
            float q_hp = q_c0 - q_bl;
            q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
            q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
            float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
            q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
            q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
        }
        if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
            vec3 q_glow = vec3(0.0);
            for (int q_i = 0; q_i < 8; ++q_i) {
                float q_ang = float(q_i) * 0.78539816;
                vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
                vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
                vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
                q_glow += max(q_sc - v3GlowThr, vec3(0.0));
            }
            q_glow /= 8.0;
            q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
            q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
        }
        if (v3ChromaFringe > 0.01) {
            vec2 q_dir = q_uv - 0.5;
            vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
            vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
            float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
            q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
        }
    }
    // effect-family section
    if (v3ShowFamily > 0.5) {
__FAMILY__
    }
    // texture / animation section
    if (v3ShowAnim > 0.5) {
        if (v3GrainAmt > 0.01) {
            vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
            float q_t = floor(aurea.time.y);
            float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
            vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
            q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
        }
        if (v3Flicker > 0.01) {
            float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
            q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
        }
        if (v3Pulse > 0.01) {
            float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
            q_c *= 1.0 + q_p * v3Pulse/200.0;
        }
        if (v3VigAmt > 0.01) {
            vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
            float q_r = length(q_d) * 1.4142;
            float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
            q_c *= mix(1.0, q_v, v3VigAmt/100.0);
        }
    }
    // alpha & blend section
    float q_mixk = 1.0;
    float q_opacity = 1.0;
    vec3 q_blended = q_c;
    if (v3ShowAlpha > 0.5) {
        q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
            float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                               + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                               + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                               + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_a = clamp(v3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na), 0.0, 1.0);
        }
        if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
        q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
        q_mixk = v3Mix / 100.0;
        q_opacity = v3Opacity / 100.0;
    }
    // matte gating (mix result toward source outside matte)
    if (v3ShowMask > 0.5 && v3Matte_connected) {
        float q_mv = v3_matte_val(q_uv);
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (v3_matte_val(q_uv+vec2(q_e.x,0.0))
                                + v3_matte_val(q_uv-vec2(q_e.x,0.0))
                                + v3_matte_val(q_uv+vec2(0.0,q_e.y))
                                + v3_matte_val(q_uv-vec2(0.0,q_e.y)));
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MatteOpacity, 0.0, 1.0);
    }
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * q_opacity;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}
"""

# Preset extension variations (applied to selected non-Default presets).
# Family amount key differs per family; resolved at apply time.
PRESET_VARIATIONS = [
    {"v3ShowColor": True, "v3Vibrance": 35.0, "v3MidContrast": 1.15},
    {"v3ShowDetail": True, "v3GlowAmt": 60.0, "v3Sharpen": 40.0},
    {"v3ShowAnim": True, "v3GrainAmt": 18.0, "v3VigAmt": 25.0},
    {"v3ShowFamily": True, "_familyAmt": 45.0},
    {"v3ShowColor": True, "v3ShadowTintAmt": 20.0, "v3ShadowTint": "#1A2A4A",
     "v3HighTintAmt": 15.0, "v3HighTint": "#FFE8C8"},
    {"v3ShowDetail": True, "v3Clarity": 35.0, "v3Halation": 30.0},
    {"v3ShowAnim": True, "v3Pulse": 20.0, "v3Flicker": 8.0},
    {"v3ShowFamily": True, "_familyAmt": 80.0,
     "v3ShowColor": True, "v3Vibrance": -25.0},
]
FAMILY_AMT = {"light": "v3FamStreakAmt", "damage": "v3FamScanAmt",
              "cel": "v3FamLineDarken", "pattern": "v3FamCellAmt",
              "weather": "v3FamHazeAmt"}

# Clearly-wrong text fixes (researched names kept searchable; ids unchanged).
DESC_FIXES = {"distance-gradation": ("based on gradDistance from", "based on distance from")}

def transform(plugin_dir):
    d = Path(plugin_dir)
    slug = d.name
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return slug, m["name"]["en"], len(m["params"]), True
    assert slug in FAMILY_OF, slug
    if slug in DESC_FIXES:
        old, new = DESC_FIXES[slug]
        for lang in m["description"]:
            m["description"][lang] = m["description"][lang].replace(old, new)
    existing = {p["id"] for p in m["params"]}
    add = [p for p in common_params() + family_params(slug) if p["id"] not in existing]
    assert len(add) == 77, (slug, len(add))
    m["params"] = m["params"] + add
    assert 90 <= len(m["params"]) <= 160, (slug, len(m["params"]))
    # presets: exactly 14; Default = all defaults; extend others with new
    # defaults, then vary selected presets with extension values.
    assert len(m["presets"]) == 14, slug
    all_defaults = {p["id"]: p["default"] for p in m["params"]
                    if p["type"] not in ("layerImage", "curve", "gradient")}
    new_defaults = {p["id"]: p["default"] for p in add
                    if p["type"] not in ("layerImage", "curve", "gradient")}
    fam_amt = FAMILY_AMT[FAMILY_OF[slug]]
    for idx, preset in enumerate(m["presets"]):
        if preset["id"] == "default":
            preset["set"] = dict(all_defaults)
            continue
        for k, v in new_defaults.items():
            preset["set"].setdefault(k, v)
        # vary 8 of the 13 non-Default presets with extension values
        vi = [1, 2, 4, 6, 8, 10, 12, 13].index(idx) if idx in (1, 2, 4, 6, 8, 10, 12, 13) else None
        if vi is not None and vi < len(PRESET_VARIATIONS):
            for k, v in PRESET_VARIATIONS[vi].items():
                preset["set"][fam_amt if k == "_familyAmt" else k] = v
    assert all(p["set"] for p in m["presets"]), slug
    m["version"] = VERSION
    # wrap final pass
    final = m["passes"][-1]["shader"]
    glsl = (d / final).read_text(encoding="utf-8")
    glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 v3_core(vec2 \1)", glsl, count=1)
    assert n == 1, slug
    post = POST_GLSL.replace("__FAMILY__", FAMILY_GLSL[FAMILY_OF[slug]])
    glsl += "\n" + post + "\nvec4 aurea_main(vec2 uv){ return v3_post(v3_core(uv), uv); }\n"
    (d / final).write_text(glsl, encoding="utf-8")
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    return slug, m["name"]["en"], len(m["params"]), False

# ---- AEP mapping fragment ----
# Plausible vendor-prefixed matchNames; unverified -> low confidence.
VENDOR_PREFIX = {"community.digieffects": "DigiEffects",
                 "community.ignite-pro": "Ignite Pro",
                 "community.olm": None,          # display name already prefixed
                 "community.omino": None}
AE_NAME_FIX = {"fog-factory": "FogFactory"}  # documented Delirium spelling

def unit_of(label):
    m = re.search(r"\(([^)]+)\)\s*$", label)
    return m.group(1) if m else None

def aep_entry(d):
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    slug = d.name
    ae_name = AE_NAME_FIX.get(slug, m["name"]["en"])
    vendor = ".".join(m["id"].split(".")[:2])
    prefix = VENDOR_PREFIX.get(vendor)
    ae_match = f"{prefix} {ae_name}" if prefix else ae_name
    conf = ("low: vendor-prefixed guess, no public matchName source found; "
            "param matchNames sequential, needs sample AEP verification")
    params, seq = [], 0
    for p in m["params"]:
        ext = p["id"].startswith("v3")
        unit = unit_of(p["label"])
        if ext:
            params.append({"id": p["id"], "aeMatchName": None, "aeLabel": None,
                           "unit": unit, "scale": 1, "extension": True})
        else:
            seq += 1
            params.append({"id": p["id"],
                           "aeMatchName": f"{ae_match}-{seq:04d}",
                           "aeLabel": re.sub(r"\s*\([^)]+\)\s*$", "", p["label"]),
                           "unit": unit, "scale": 1, "extension": False})
    return {"pluginId": m["id"], "slug": slug, "aeMatchName": ae_match,
            "aeName": ae_name, "matchNameConfidence": conf, "params": params}

if __name__ == "__main__":
    dirs = sorted(p for p in SRC.iterdir() if (p / "plugin.json").exists())
    assert len(dirs) == 46, len(dirs)
    assert set(FAMILY_OF) == {p.name for p in dirs}, (
        set(FAMILY_OF) ^ {p.name for p in dirs})
    for d in dirs:
        slug, name, n, skipped = transform(d)
        print(f"{slug:24s} {name:26s} params={n} {'(already v3, skipped)' if skipped else ''}")
    frag = [aep_entry(d) for d in dirs]
    out = ROOT / "docs" / "aep" / "_frag_suites.json"
    out.write_text(json.dumps(frag, indent=1), encoding="utf-8")
    print(f"total: {len(dirs)} plugins; AEP fragment -> {out}")
