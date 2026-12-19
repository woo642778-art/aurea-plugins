#!/usr/bin/env python3
"""Generator: Vimager Bundle (8 effects), Batch 2b.

Independent, from-scratch AUREA counterparts of the Vimager tools SpeedX,
ScaleUp, StyleX, ContrastUp, ClearPlus, ColorX, DeepClear and FacePro.
User quality bar: 50-65 genuinely functional parameters and 14 presets per
effect, multi-pass (scaled blur pass + glow pass + final pass), pro sections
(colour grade with tone curve, glow/bloom, grain, vignette, dither, pulse
animation, blend mode + mix, seed, quality). Where the original implies AI
(upscaling, style transfer, face detection, frame interpolation) these are
honest shader approximations and say so in their descriptions.
Emits plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl
prepended to every pass. Run from anywhere:
    python3 tools/batches/vimager.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
         "Subtract"]
QUALITY = ["Low", "Medium", "High", "Ultra"]


# ---- param helpers -------------------------------------------------------
def F(pid, label, default, lo, hi):
    return {"id": pid, "type": "float", "label": label,
            "default": default, "min": lo, "max": hi}


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label,
            "default": default, "min": lo, "max": hi}


def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}


def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label,
            "options": options, "default": default}


def C(pid, label, default):
    return {"id": pid, "type": "color", "label": label, "default": default}


def Pt(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": default}


def A(pid, label, default=0):
    return {"id": pid, "type": "angle", "label": label,
            "default": default, "min": -360, "max": 360}


def Curve(pid, label):
    return {"id": pid, "type": "curve", "label": label}


def Gradient(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def presets(*items):
    out = []
    for name, s in items:
        pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        out.append({"id": pid, "name": name, "set": s})
    return out


def desc(summary, name):
    en = (f"{summary} Independent shader approximation of the Vimager tool "
          f"\"{name}\" for AUREA, written from scratch (own maths and "
          f"presets; no AI model, original code or assets). Not affiliated "
          f"with or endorsed by Vimager.")
    pt = (f"{summary} Aproximacao em shader, independente, da ferramenta "
          f"\"{name}\" da Vimager para o AUREA, escrita do zero (sem modelo "
          f"de IA nem codigo original). Sem vinculo com a Vimager.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


# ---- shared pro sections (params) ----------------------------------------
# 30 params appended to every effect's core controls. All are wired into
# COMMON_GLSL / the blur+glow passes below; none is decorative.
def common_params(glow_amount=12, grain_amount=6, vignette_amount=10):
    return [
        # colour grade
        F("brightness", "Brightness (%)", 0, -100, 100),
        F("contrast", "Contrast (%)", 0, -100, 200),
        F("saturation", "Saturation (%)", 100, 0, 300),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("gamma", "Gamma", 1.0, 0.2, 3.0),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("tintShift", "Tint (%)", 0, -100, 100),
        Curve("toneCurve", "Tone Curve"),
        F("curveAmount", "Tone Curve Amount (%)", 0, 0, 100),
        # glow / bloom (pass 2 bright blur, composited in final pass)
        F("glowAmount", "Glow Amount (%)", glow_amount, 0, 300),
        F("glowThreshold", "Glow Threshold (%)", 65, 0, 100),
        F("glowRadius", "Glow Radius (px)", 36, 0, 160),
        C("glowTint", "Glow Tint", "#FFFFFF"),
        E("glowBlend", "Glow Blend",
          ["Add", "Screen", "Soft Light", "Overlay"], 0),
        # grain
        F("grainAmount", "Grain Amount (%)", grain_amount, 0, 100),
        F("grainSize", "Grain Size (px)", 1.4, 0.5, 8),
        F("grainChroma", "Grain Colour (%)", 25, 0, 100),
        B("grainAnimate", "Animate Grain", True),
        # vignette
        F("vignetteAmount", "Vignette Amount (%)", vignette_amount, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 72, 10, 150),
        F("vignetteSoftness", "Vignette Softness (%)", 55, 1, 100),
        C("vignetteColor", "Vignette Colour", "#000000"),
        # animation / dither / quality / seed
        F("pulseAmount", "Pulse Amount (%)", 0, 0, 100),
        F("pulseSpeed", "Pulse Speed (Hz)", 0.5, 0, 8),
        F("ditherAmount", "Dither (%)", 5, 0, 50),
        E("quality", "Quality", QUALITY, 2),
        I("seed", "Random Seed", 0, 0, 100000),
        # output
        E("blendMode", "Blend Mode", BLEND, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    ]


# ---- shared pro sections (GLSL, final pass only) --------------------------
COMMON_GLSL = r"""
int vm_taps() {
    int qi = int(floor(quality + 0.5));
    if (qi == 0) return 12;
    if (qi == 1) return 24;
    if (qi == 3) return 56;
    return 40;
}
vec3 vm_grade(vec3 rgb) {
    rgb *= vec3(1.0 + temperature * 0.0022, 1.0 + tintShift * 0.0013,
                1.0 - temperature * 0.0022);
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation * 0.01);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb = (rgb - 0.18) * (1.0 + contrast * 0.01) + 0.18 +
          brightness * 0.004;
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (curveAmount > 0.01) {
        float l2 = clamp(fx_luma(rgb), 0.0, 1.0);
        float mapped = toneCurve(l2);
        float scale = mix(1.0, mapped / max(l2, 0.001), curveAmount * 0.01);
        rgb *= clamp(scale, 0.0, 4.0);
    }
    return rgb;
}
vec3 vm_post(vec3 rgb, vec2 uv, vec4 glowTex) {
    float pulse = 1.0 + pulseAmount * 0.01 *
                  sin(aurea.time.x * pulseSpeed * 6.2831853);
    vec3 glowCol = glowTex.rgb * glowTint.rgb *
                   (glowAmount * 0.01) * pulse;
    int gm = int(floor(glowBlend + 0.5));
    if (gm == 1) rgb = rgb + glowCol - rgb * clamp(glowCol, 0.0, 1.0);
    else if (gm == 2) rgb = fx_blend(rgb, clamp(rgb + glowCol, 0.0, 1.0),
                                      5.0);
    else if (gm == 3) rgb = fx_blend(rgb, clamp(rgb + glowCol, 0.0, 1.0),
                                      4.0);
    else rgb = rgb + glowCol;
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                vec2(grainAnimate > 0.5 ? floor(aurea.time.y) * 13.0 : 0.0,
                     float(seed));
    vec3 gCol = vec3(fx_hash(cell + 1.7), fx_hash(cell + 4.3),
                     fx_hash(cell + 8.9)) - 0.5;
    vec3 grain = mix(vec3(fx_hash(cell) - 0.5), gCol,
                     grainChroma * 0.01);
    rgb += grain * grainAmount * 0.0035 *
           (1.0 - abs(lum - 0.4) * 0.8);
    vec2 radial = aurea_layer_uv(uv) - vec2(0.5);
    radial.x *= max(aurea.region.z / max(aurea.region.w, 1.0), 0.2);
    float vd = length(radial);
    float vIn = vignetteSize * 0.007;
    float vOut = vIn + vignetteSoftness * 0.008 + 0.01;
    float vig = smoothstep(vIn, vOut, vd) * vignetteAmount * 0.01;
    rgb = mix(rgb, vignetteColor.rgb, clamp(vig, 0.0, 1.0));
    rgb += vec3((fx_hash(fx_px(uv) + float(seed) * 1.31) - 0.5) *
                ditherAmount * 0.002);
    return rgb;
}
vec4 vm_finish(vec4 orig, vec3 rgb, float alpha) {
    vec3 blended = fx_blend(orig.rgb, rgb, blendMode);
    vec3 mixed = mix(orig.rgb, blended, amount * 0.01);
    mixed = mix(mixed, orig.rgb, blendOriginal * 0.01);
    float outA = mix(orig.a, alpha, amount * 0.01);
    outA = mix(outA, orig.a, blendOriginal * 0.01);
    return fx_out(vec4(mixed, outA));
}
float vm_edge(vec2 uv, float radiusPx) {
    float c = fx_luma(fx_src(uv).rgb);
    vec2 ox = fx_uv(vec2(radiusPx, 0.0));
    vec2 oy = fx_uv(vec2(0.0, radiusPx));
    float gx = fx_luma(fx_src(uv + ox).rgb) - fx_luma(fx_src(uv - ox).rgb);
    float gy = fx_luma(fx_src(uv + oy).rgb) - fx_luma(fx_src(uv - oy).rgb);
    return clamp(length(vec2(gx, gy)) * 2.5 + abs(c) * 0.0, 0.0, 1.0);
}
"""


def blur_pass(radius_param):
    """Pass 1: scaled disc blur of the source -> fxa."""
    return (r"""
int vm_taps1() {
    int qi = int(floor(quality + 0.5));
    if (qi == 0) return 12;
    if (qi == 1) return 24;
    if (qi == 3) return 56;
    return 40;
}
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, """ + radius_param + r""", vm_taps1());
}
""", 0.5, ())


# Pass 2: bright-pass blur of fxa -> fxb (glow source for the final pass).
GLOW_PASS = (r"""
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, 24);
    return fx_bright(blurred, glowThreshold * 0.01, 0.25);
}
""", 0.25, ("fxa",))


PLUGINS = []


def plugin(slug, name, category, summary, core_params, preset_list,
           final_body, margin, blur_radius_param, common_kw=None,
           uses=None):
    params = core_params + common_params(**(common_kw or {}))
    passes = [blur_pass(blur_radius_param), GLOW_PASS,
              (COMMON_GLSL + final_body, None, ("fxa", "fxb"))]
    PLUGINS.append(dict(slug=slug, name=name, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin,
                        uses=uses))


# ==========================================================================
# 1. SpeedX - motion blur / frame-interpolation look (history based)
# ==========================================================================
plugin(
    slug="speedx", name="SpeedX", category="Vimager Motion",
    summary=("Cinematic motion blur and frame-blend look from a block-match "
             "motion estimate against the previous frame, with shutter "
             "angle, ghosting, trails and highlight streaks."),
    core_params=[
        E("viewMode", "View", ["Result", "Motion Vectors",
                               "Frame Difference", "Ghost Only"], 0),
        F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720),
        I("motionSamples", "Motion Samples", 16, 2, 32),
        F("motionStrength", "Motion Strength (%)", 100, 0, 300),
        F("searchRadius", "Search Radius (px)", 24, 2, 96),
        F("searchSensitivity", "Search Sensitivity (%)", 55, 0, 100),
        F("motionThreshold", "Motion Threshold (%)", 4, 0, 60),
        E("directionMode", "Direction",
          ["Auto (History)", "Manual Angle", "Radial Zoom",
           "Horizontal", "Vertical"], 0),
        A("manualAngle", "Manual Angle", 90),
        Pt("zoomCenter", "Zoom Centre", [0.5, 0.5]),
        F("zoomAmount", "Zoom Amount (px)", 60, 0, 400),
        F("ghostAmount", "Ghost Amount (%)", 35, 0, 100),
        F("ghostDecay", "Ghost Decay (%)", 60, 0, 100),
        F("frameBlend", "Frame Blend (%)", 35, 0, 100),
        F("trailFade", "Trail Fade (%)", 45, 0, 100),
        F("edgeProtect", "Edge Protect (%)", 40, 0, 100),
        F("staticProtect", "Static Protect (%)", 65, 0, 100),
        F("chromaMotion", "Chroma Motion (%)", 85, 0, 100),
        F("highlightStreak", "Highlight Streak (%)", 30, 0, 200),
        C("streakTint", "Streak Tint", "#DCEBFF"),
        F("motionSmooth", "Motion Smoothing (%)", 45, 0, 100),
        E("motionEasing", "Sample Easing",
          ["Linear", "Ease In", "Ease Out", "Ease In-Out"], 3),
        F("sampleJitter", "Sample Jitter (%)", 20, 0, 100),
        B("reverseMotion", "Reverse Motion", False),
        F("freezeAmount", "Freeze / Hold (%)", 0, 0, 100),
        F("detailRadius", "Detail Radius (px)", 18, 1, 80),
        F("detailAmount", "Detail Restore (%)", 20, 0, 200),
        C("viewTint", "Vector View Tint", "#33E1FF"),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Cinema 180", {"shutterAngle": 180, "motionSamples": 24,
                        "ghostAmount": 25, "frameBlend": 30,
                        "highlightStreak": 45, "saturation": 108}),
        ("Long Exposure", {"shutterAngle": 540, "motionSamples": 32,
                           "motionStrength": 160, "ghostAmount": 65,
                           "ghostDecay": 85, "trailFade": 20,
                           "glowAmount": 40}),
        ("Sports Crisp", {"shutterAngle": 45, "motionSamples": 12,
                          "staticProtect": 90, "edgeProtect": 75,
                          "detailAmount": 55, "contrast": 18}),
        ("Dream Trails", {"shutterAngle": 360, "ghostAmount": 80,
                          "ghostDecay": 90, "frameBlend": 60,
                          "glowAmount": 70, "glowThreshold": 45,
                          "saturation": 120, "grainAmount": 14}),
        ("Zoom Burst", {"directionMode": 2, "zoomAmount": 180,
                        "motionSamples": 28, "shutterAngle": 270,
                        "highlightStreak": 90, "vignetteAmount": 35}),
        ("Horizontal Pan", {"directionMode": 3, "searchRadius": 48,
                            "motionStrength": 150, "shutterAngle": 240,
                            "motionSamples": 24}),
        ("Vertical Drop", {"directionMode": 4, "motionStrength": 140,
                           "shutterAngle": 220, "ghostAmount": 50}),
        ("Manual Streak", {"directionMode": 1, "manualAngle": 35,
                           "searchRadius": 64, "motionStrength": 180,
                           "sampleJitter": 45, "streakTint": "#FFE2B8"}),
        ("Ghost Echo", {"ghostAmount": 90, "ghostDecay": 95,
                        "frameBlend": 70, "shutterAngle": 90,
                        "saturation": 75, "brightness": 6}),
        ("Freeze Blend", {"freezeAmount": 55, "frameBlend": 65,
                          "ghostAmount": 45, "motionSamples": 20}),
        ("Night Traffic", {"shutterAngle": 450, "highlightStreak": 160,
                           "streakTint": "#FFC37A", "glowAmount": 85,
                           "glowThreshold": 35, "contrast": 25,
                           "temperature": 18, "vignetteAmount": 40}),
        ("Subtle Smooth", {"shutterAngle": 120, "motionStrength": 70,
                           "staticProtect": 85, "ghostAmount": 18,
                           "frameBlend": 45, "detailAmount": 35}),
        ("Vector Debug", {"viewMode": 1, "searchRadius": 40,
                          "motionStrength": 160}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    vec2 px = fx_px(uv);
    // --- motion estimate -------------------------------------------------
    vec2 motion = vec2(0.0);
    float bestDiff = 1e5;
    int dirMode = int(floor(directionMode + 0.5));
    if (dirMode == 0) {
        for (int i = 0; i < 24; ++i) {
            int dirIdx = i - (i / 8) * 8;
            int ring = i / 8;
            float ang = float(dirIdx) * AUREA_PI * 0.25;
            float rad = searchRadius * (0.34 + 0.33 * float(ring));
            vec2 off = vec2(cos(ang), sin(ang)) * rad;
            vec4 hs = fx_straight(textureLod(aurea_history,
                                             uv + fx_uv(off), 0.0));
            float d = length(hs.rgb - orig.rgb) +
                      abs(hs.a - orig.a) * 0.7 +
                      rad / max(searchRadius, 1.0) * 0.02 *
                      (1.0 - searchSensitivity * 0.01);
            if (d < bestDiff) { bestDiff = d; motion = -off; }
        }
        float frameDiff = length(hist.rgb - orig.rgb);
        float gate = smoothstep(motionThreshold * 0.004,
                                motionThreshold * 0.004 + 0.12, frameDiff);
        motion *= gate;
    } else if (dirMode == 1) {
        motion = fx_dir(manualAngle) * searchRadius;
        bestDiff = length(hist.rgb - orig.rgb);
    } else if (dirMode == 2) {
        vec2 centrePx = fx_px(zoomCenter);
        vec2 delta = px - centrePx;
        motion = delta / max(length(delta), 1.0) * zoomAmount *
                 clamp(length(delta) / max(aurea.region.z, 1.0), 0.0, 1.5);
        bestDiff = length(hist.rgb - orig.rgb);
    } else if (dirMode == 3) {
        motion = vec2(searchRadius, 0.0);
        bestDiff = length(hist.rgb - orig.rgb);
    } else {
        motion = vec2(0.0, searchRadius);
        bestDiff = length(hist.rgb - orig.rgb);
    }
    if (reverseMotion > 0.5) motion = -motion;
    float detailGate = clamp(length(orig.rgb - blur.rgb) * 3.0, 0.0, 1.0);
    motion *= mix(1.0, 0.35 + 0.65 * detailGate, motionSmooth * 0.01);
    motion *= motionStrength * 0.01 * (shutterAngle / 360.0);
    // --- accumulate along the motion path --------------------------------
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    int samples = int(clamp(float(motionSamples), 2.0, 32.0));
    int easing = int(floor(motionEasing + 0.5));
    for (int i = 0; i < 32; ++i) {
        if (i >= samples) break;
        float t = samples > 1 ? float(i) / float(samples - 1) : 0.5;
        float te = t;
        if (easing == 1) te = t * t;
        else if (easing == 2) te = 1.0 - (1.0 - t) * (1.0 - t);
        else if (easing == 3) te = t * t * (3.0 - 2.0 * t);
        float centred = te - 0.5;
        float jit = (fx_hash(px + float(i) * 7.31 + float(seed)) - 0.5) *
                    sampleJitter * 0.01;
        vec2 offPx = motion * (centred + jit * 0.25);
        vec4 s = fx_src(uv + fx_uv(offPx));
        float w = pow(1.0 - abs(centred) * 1.6, trailFade * 0.03) + 0.08;
        acc += s * w;
        wSum += w;
    }
    vec4 blurred = fx_straight(acc / max(wSum, 0.001));
    float edge = vm_edge(uv, 2.0);
    float protect = clamp(edge * edgeProtect * 0.01 +
                          (1.0 - clamp(length(motion) /
                                       max(searchRadius, 1.0), 0.0, 1.0)) *
                          staticProtect * 0.006, 0.0, 0.92);
    vec3 rgb = mix(blurred.rgb, orig.rgb, protect);
    float alpha = mix(blurred.a, orig.a, protect);
    float lumB = fx_luma(rgb);
    float lumO = fx_luma(orig.rgb);
    vec3 chromaMix = mix(orig.rgb - vec3(lumO), rgb - vec3(lumB),
                         chromaMotion * 0.01);
    rgb = vec3(lumB) + chromaMix;
    // --- ghost / frame blend / freeze ------------------------------------
    vec4 ghost = fx_straight(textureLod(aurea_history,
                                        uv - fx_uv(motion * 0.5), 0.0));
    float ghostW = ghostAmount * 0.01 * (0.35 + ghostDecay * 0.0065);
    rgb = mix(rgb, ghost.rgb, clamp(ghostW, 0.0, 0.92));
    alpha = mix(alpha, ghost.a, clamp(ghostW, 0.0, 0.92));
    vec4 interp = fx_straight(textureLod(aurea_history,
                                         uv + fx_uv(motion * 0.25), 0.0));
    rgb = mix(rgb, interp.rgb, frameBlend * 0.005);
    rgb = mix(rgb, hist.rgb, freezeAmount * 0.01);
    alpha = mix(alpha, hist.a, freezeAmount * 0.01);
    // --- streaks + detail --------------------------------------------------
    float hi = smoothstep(0.45, 1.1, fx_luma(blurred.rgb));
    rgb += streakTint.rgb * hi * highlightStreak * 0.006 *
           clamp(length(motion) / 40.0, 0.0, 1.5);
    rgb += (orig.rgb - blur.rgb) * detailAmount * 0.01 * protect;
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        float mag = clamp(length(motion) / max(searchRadius, 1.0),
                          0.0, 1.5);
        vec3 dirCol = fx_hsv2rgb(vec3(fract(atan(motion.y, motion.x) /
                                            6.2831853 + 0.5), 0.85,
                                      clamp(mag, 0.0, 1.0)));
        rgb = mix(dirCol, viewTint.rgb, 0.25) * (0.25 + mag);
        alpha = 1.0;
    } else if (view == 2) {
        rgb = abs(orig.rgb - hist.rgb) * 2.2;
        alpha = 1.0;
    } else if (view == 3) {
        rgb = ghost.rgb;
        alpha = ghost.a;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, alpha);
}
""",
    margin=320, blur_radius_param="detailRadius",
    common_kw=dict(glow_amount=16, grain_amount=5, vignette_amount=12),
    uses=["history"],
)


# ==========================================================================
# 2. ScaleUp - upscale / detail enhancement look
# ==========================================================================
plugin(
    slug="scaleup", name="ScaleUp", category="Vimager Enhance",
    summary=("Upscale look with reconstruction filtering, multi-scale "
             "detail and micro-texture enhancement, edge sharpening with "
             "halo control, flat-area denoise and highlight recovery."),
    core_params=[
        E("viewMode", "View", ["Result", "Detail Map", "Edge Map",
                               "Split Compare"], 0),
        F("scaleFactor", "Scale Factor (x)", 2.0, 1.0, 8.0),
        E("reconstructMode", "Reconstruction",
          ["Bilinear", "Nearest", "Bicubic", "Lanczos", "Smooth"], 2),
        F("detailAmount", "Detail Amount (%)", 65, 0, 300),
        F("detailRadius", "Detail Radius (px)", 7, 1, 60),
        F("detailThreshold", "Detail Threshold (%)", 6, 0, 60),
        Curve("detailCurve", "Detail Curve"),
        F("detailCurveAmount", "Detail Curve Amount (%)", 0, 0, 100),
        F("microDetail", "Micro Detail (%)", 45, 0, 300),
        F("microRadius", "Micro Radius (px)", 1.6, 0.5, 8),
        F("edgeSharpen", "Edge Sharpen (%)", 55, 0, 300),
        F("edgeRadius", "Edge Radius (px)", 2.0, 0.5, 12),
        F("edgeThreshold", "Edge Threshold (%)", 10, 0, 80),
        F("haloSuppress", "Halo Suppress (%)", 55, 0, 100),
        F("denoiseAmount", "Denoise Amount (%)", 35, 0, 100),
        F("denoiseThreshold", "Denoise Threshold (%)", 18, 0, 80),
        F("flatSmooth", "Flat Area Smooth (%)", 40, 0, 100),
        F("textureEnhance", "Texture Enhance (%)", 45, 0, 300),
        F("textureScale", "Texture Scale (px)", 3.0, 0.5, 16),
        F("chromaDetail", "Chroma Detail (%)", 50, 0, 200),
        F("aliasReduce", "Alias Reduce (%)", 40, 0, 100),
        F("ringingSuppress", "Ringing Suppress (%)", 45, 0, 100),
        F("localContrast", "Local Contrast (%)", 30, 0, 200),
        F("clarityAmount", "Clarity (%)", 35, 0, 200),
        F("highlightRecover", "Highlight Recover (%)", 25, 0, 100),
        F("shadowRecover", "Shadow Recover (%)", 25, 0, 100),
        F("pixelGridAmount", "Pixel Grid Show (%)", 0, 0, 100),
        C("gridColor", "Pixel Grid Colour", "#101418"),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        C("splitLineColor", "Split Line Colour", "#FFFFFF"),
    ],
    preset_list=presets(
        ("Default", {}),
        ("2x Clean", {"scaleFactor": 2, "detailAmount": 55,
                      "denoiseAmount": 45, "edgeSharpen": 45,
                      "microDetail": 35}),
        ("4x Restore", {"scaleFactor": 4, "reconstructMode": 3,
                        "detailAmount": 95, "textureEnhance": 80,
                        "denoiseAmount": 55, "aliasReduce": 65,
                        "grainAmount": 10}),
        ("8x Archive", {"scaleFactor": 8, "detailAmount": 120,
                        "microDetail": 90, "textureEnhance": 110,
                        "flatSmooth": 65, "denoiseThreshold": 30,
                        "contrast": 14}),
        ("Crisp Edges", {"edgeSharpen": 130, "edgeRadius": 1.4,
                         "haloSuppress": 75, "detailAmount": 80,
                         "clarityAmount": 55}),
        ("Soft Portrait", {"detailAmount": 30, "microDetail": 15,
                           "flatSmooth": 70, "denoiseAmount": 60,
                           "edgeSharpen": 25, "saturation": 106}),
        ("Texture Pop", {"textureEnhance": 150, "textureScale": 2.2,
                         "microDetail": 95, "localContrast": 65,
                         "clarityAmount": 70}),
        ("Pixel Art", {"reconstructMode": 1, "scaleFactor": 4,
                       "pixelGridAmount": 55, "detailAmount": 10,
                       "denoiseAmount": 0, "saturation": 118}),
        ("Smooth Video", {"reconstructMode": 4, "aliasReduce": 80,
                          "ringingSuppress": 80, "detailAmount": 45,
                          "denoiseAmount": 50}),
        ("HDR Recover", {"highlightRecover": 75, "shadowRecover": 70,
                         "localContrast": 55, "clarityAmount": 60,
                         "glowAmount": 30}),
        ("Low Light", {"denoiseAmount": 80, "denoiseThreshold": 35,
                       "flatSmooth": 75, "shadowRecover": 55,
                       "detailAmount": 40, "grainAmount": 16}),
        ("Print Sharp", {"detailAmount": 105, "edgeSharpen": 95,
                         "microDetail": 75, "haloSuppress": 85,
                         "contrast": 20, "saturation": 104}),
        ("Gentle Enhance", {"detailAmount": 35, "clarityAmount": 22,
                            "localContrast": 18, "denoiseAmount": 28,
                            "edgeSharpen": 30}),
        ("Detail Debug", {"viewMode": 1, "detailAmount": 120}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec2 px = fx_px(uv);
    // --- reconstruction from a simulated lower-resolution grid ----------
    float cell = max(scaleFactor, 1.0);
    vec2 cellId = floor(px / cell);
    vec2 cellCentrePx = (cellId + 0.5) * cell;
    vec4 cellSample = fx_straight(fx_src(fx_uv(cellCentrePx)));
    int recon = int(floor(reconstructMode + 0.5));
    vec3 base = orig.rgb;
    if (recon == 1) base = cellSample.rgb;
    else if (recon == 2) base = orig.rgb +
                                (orig.rgb - cellSample.rgb) * 0.45;
    else if (recon == 3) base = orig.rgb +
                                (orig.rgb - blur.rgb) * 0.75;
    else if (recon == 4) base = mix(orig.rgb, blur.rgb, 0.45);
    float alpha = orig.a;
    // --- detail layers ----------------------------------------------------
    vec3 detail = orig.rgb - blur.rgb;
    float detailMag = length(detail);
    float dGate = smoothstep(detailThreshold * 0.004,
                             detailThreshold * 0.004 + 0.08, detailMag);
    float curveScale = mix(1.0,
                           detailCurve(clamp(detailMag * 2.2, 0.0, 1.0)) /
                           max(detailMag * 2.2, 0.001),
                           detailCurveAmount * 0.01);
    detail *= clamp(curveScale, 0.0, 3.0);
    vec2 mo = fx_uv(vec2(microRadius, microRadius));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 micro = orig.rgb - microAvg;
    vec2 to = fx_uv(vec2(textureScale, 0.0));
    vec2 toY = fx_uv(vec2(0.0, textureScale));
    vec3 texAvg = (fx_straight(fx_src(uv + to)).rgb +
                   fx_straight(fx_src(uv - to)).rgb +
                   fx_straight(fx_src(uv + toY)).rgb +
                   fx_straight(fx_src(uv - toY)).rgb) * 0.25;
    vec3 texture_ = orig.rgb - texAvg;
    float edge = vm_edge(uv, edgeRadius);
    float edgeMask = smoothstep(edgeThreshold * 0.01,
                                edgeThreshold * 0.01 + 0.35, edge);
    float halo = 1.0 - edgeMask * haloSuppress * 0.007;
    vec3 rgb = base;
    rgb += detail * detailAmount * 0.01 * dGate * halo;
    rgb += micro * microDetail * 0.01 * halo;
    rgb += texture_ * textureEnhance * 0.008 *
           clamp(length(texture_) * 4.0, 0.0, 1.0);
    rgb += detail * edgeSharpen * 0.012 * edgeMask;
    // chroma detail separate from luma detail
    float lumD = fx_luma(detail);
    rgb += (detail - vec3(lumD)) * (chromaDetail - 50.0) * 0.01;
    // --- denoise / flat smoothing / alias & ringing -----------------------
    float flatMask = 1.0 - smoothstep(denoiseThreshold * 0.004,
                                      denoiseThreshold * 0.004 + 0.1,
                                      detailMag);
    rgb = mix(rgb, blur.rgb, clamp(denoiseAmount * 0.01 * flatMask +
                                   flatSmooth * 0.006 * flatMask,
                                   0.0, 0.9));
    rgb = mix(rgb, blur.rgb, aliasReduce * 0.004 * edgeMask);
    float ring = clamp(length(rgb - orig.rgb) * 2.0, 0.0, 1.0);
    rgb = mix(rgb, orig.rgb, ringingSuppress * 0.005 * ring * edgeMask);
    // --- local contrast / clarity / recovery ------------------------------
    float localMean = fx_luma(blur.rgb);
    float lum = fx_luma(rgb);
    rgb += vec3((lum - localMean) * localContrast * 0.006);
    rgb += detail * clarityAmount * 0.006 *
           (1.0 - abs(clamp(lum, 0.0, 1.0) - 0.5) * 1.4);
    float hiMask = smoothstep(0.55, 1.05, lum);
    rgb = mix(rgb, rgb / (rgb + vec3(0.55)) * 1.45,
              highlightRecover * 0.01 * hiMask);
    float shMask = 1.0 - smoothstep(0.0, 0.35, lum);
    rgb += vec3(shadowRecover * 0.0016) * shMask *
           (0.4 + localMean);
    // --- pixel grid ---------------------------------------------------------
    vec2 gridF = fract(px / cell);
    float gridLine = step(gridF.x, 0.06) + step(gridF.y, 0.06);
    rgb = mix(rgb, gridColor.rgb,
              clamp(gridLine, 0.0, 1.0) * pixelGridAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = vec3(0.5) + detail * 2.4;
        alpha = 1.0;
    } else if (view == 2) {
        rgb = vec3(edgeMask);
        alpha = 1.0;
    } else if (view == 3) {
        float splitX = splitPosition * 0.01;
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitX ? orig.rgb : rgb;
        rgb = mix(rgb, splitLineColor.rgb,
                  1.0 - smoothstep(0.0, 0.004, abs(lx - splitX)));
        alpha = 1.0;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, alpha);
}
""",
    margin=96, blur_radius_param="detailRadius",
    common_kw=dict(glow_amount=8, grain_amount=7, vignette_amount=8),
)


# ==========================================================================
# 3. StyleX - style-transfer looks (shader approximation)
# ==========================================================================
plugin(
    slug="stylex", name="StyleX", category="Vimager Stylize",
    summary=("Painterly, anime, comic, oil, watercolour, pencil, neon "
             "poster and vintage print looks from bilateral smoothing, "
             "posterising, palette mapping, ink edges and paper texture."),
    core_params=[
        E("viewMode", "View", ["Result", "Edges Only", "Palette Map",
                               "Split Compare"], 0),
        E("styleMode", "Style", ["Painterly", "Anime", "Comic", "Oil",
                                 "Watercolour", "Pencil", "Neon Poster",
                                 "Vintage Print"], 0),
        F("styleStrength", "Style Strength (%)", 85, 0, 100),
        F("smoothAmount", "Smoothing Amount (%)", 70, 0, 100),
        F("smoothRadius", "Smoothing Radius (px)", 9, 1, 48),
        F("rangeSigma", "Range Sigma (%)", 28, 2, 100),
        I("smoothIterations", "Smoothing Iterations", 2, 1, 4),
        I("posterizeLevels", "Posterize Levels", 14, 2, 32),
        F("posterizeAmount", "Posterize Amount (%)", 45, 0, 100),
        E("paletteMode", "Palette Mode",
          ["Original Colours", "Palette Colours", "Gradient Map",
           "Duotone"], 0),
        F("paletteAmount", "Palette Amount (%)", 70, 0, 100),
        C("paletteColor1", "Palette Colour 1 (Shadow)", "#1B2436"),
        C("paletteColor2", "Palette Colour 2", "#7A4A63"),
        C("paletteColor3", "Palette Colour 3", "#E08E5A"),
        C("paletteColor4", "Palette Colour 4 (Highlight)", "#F6E3C2"),
        Gradient("paletteGradient", "Palette Gradient"),
        F("gradientAmount", "Gradient Amount (%)", 70, 0, 100),
        F("edgeAmount", "Edge Amount (%)", 55, 0, 200),
        F("edgeThreshold", "Edge Threshold (%)", 14, 0, 80),
        F("edgeWidth", "Edge Width (px)", 2.0, 0.5, 12),
        C("edgeColor", "Edge Colour", "#14100E"),
        E("edgeStyle", "Edge Style",
          ["Ink", "Pencil", "Glow Line", "Halftone Dots"], 0),
        F("brushScale", "Brush Scale (px)", 14, 2, 80),
        A("brushDirection", "Brush Direction", 35),
        F("brushAmount", "Brush Smear (%)", 35, 0, 100),
        F("paperAmount", "Paper Texture (%)", 22, 0, 100),
        F("paperScale", "Paper Scale (px)", 3.0, 0.5, 24),
        F("canvasAmount", "Canvas Texture (%)", 12, 0, 100),
        F("washRadius", "Wash Radius (px)", 26, 2, 120),
        F("washAmount", "Wash Amount (%)", 30, 0, 100),
        F("detailKeep", "Detail Keep (%)", 35, 0, 100),
        F("colorPop", "Colour Pop (%)", 25, 0, 200),
        F("lineJitter", "Line Jitter (%)", 18, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Anime Cel", {"styleMode": 1, "posterizeLevels": 7,
                       "posterizeAmount": 85, "edgeAmount": 110,
                       "edgeThreshold": 10, "smoothAmount": 90,
                       "colorPop": 70, "saturation": 122}),
        ("Comic Ink", {"styleMode": 2, "posterizeLevels": 6,
                       "posterizeAmount": 80, "edgeAmount": 140,
                       "edgeStyle": 3, "paletteMode": 1,
                       "paletteAmount": 55, "contrast": 22}),
        ("Oil Canvas", {"styleMode": 3, "brushAmount": 75,
                        "brushScale": 22, "canvasAmount": 55,
                        "smoothRadius": 14, "posterizeAmount": 35,
                        "paperAmount": 10}),
        ("Watercolour Wash", {"styleMode": 4, "washAmount": 75,
                              "washRadius": 44, "paperAmount": 65,
                              "edgeAmount": 25, "posterizeAmount": 30,
                              "saturation": 92, "brightness": 7}),
        ("Pencil Sketch", {"styleMode": 5, "edgeStyle": 1,
                           "edgeAmount": 120, "saturation": 8,
                           "paperAmount": 70, "posterizeAmount": 20,
                           "contrast": 28}),
        ("Neon Poster", {"styleMode": 6, "paletteMode": 2,
                         "gradientAmount": 90, "edgeStyle": 2,
                         "edgeColor": "#33E1FF", "edgeAmount": 130,
                         "glowAmount": 90, "glowThreshold": 30,
                         "saturation": 140}),
        ("Vintage Print", {"styleMode": 7, "paletteMode": 3,
                           "paletteAmount": 65, "grainAmount": 42,
                           "paperAmount": 55, "vignetteAmount": 45,
                           "temperature": 22, "contrast": -8}),
        ("Soft Painterly", {"smoothAmount": 85, "smoothRadius": 16,
                            "posterizeAmount": 35, "edgeAmount": 30,
                            "brushAmount": 50, "detailKeep": 20}),
        ("Bold Graphic", {"posterizeLevels": 5, "posterizeAmount": 95,
                          "paletteMode": 1, "paletteAmount": 85,
                          "edgeAmount": 90, "colorPop": 80}),
        ("Duotone Art", {"paletteMode": 3, "paletteAmount": 100,
                         "paletteColor1": "#101E3C",
                         "paletteColor4": "#FFD9A0",
                         "posterizeAmount": 40, "edgeAmount": 45}),
        ("Ink Outline", {"viewMode": 1, "edgeAmount": 160,
                         "edgeThreshold": 8, "paperAmount": 40}),
        ("Dream Wash", {"washAmount": 85, "washRadius": 70,
                        "glowAmount": 65, "glowThreshold": 40,
                        "saturation": 118, "brightness": 9,
                        "edgeAmount": 18}),
        ("Subtle Stylize", {"styleStrength": 45, "smoothAmount": 45,
                            "posterizeAmount": 22, "edgeAmount": 28,
                            "detailKeep": 65}),
    ),
    final_body=r"""
vec3 sx_palette(float t) {
    vec3 c = paletteColor1.rgb;
    c = mix(c, paletteColor2.rgb, smoothstep(0.0, 0.38, t));
    c = mix(c, paletteColor3.rgb, smoothstep(0.38, 0.72, t));
    c = mix(c, paletteColor4.rgb, smoothstep(0.72, 1.0, t));
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 wash = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec2 px = fx_px(uv);
    int style = int(floor(styleMode + 0.5));
    // per-style factor tweaks (own look recipes)
    float fSmooth = 1.0; float fPoster = 1.0; float fEdge = 1.0;
    float fPaper = 1.0; float fWash = 1.0; float fBrush = 1.0;
    float fSat = 1.0;
    if (style == 1) { fPoster = 1.7; fEdge = 1.6; fSmooth = 1.25; }
    else if (style == 2) { fPoster = 1.6; fEdge = 1.9; fSat = 1.2; }
    else if (style == 3) { fBrush = 1.9; fSmooth = 1.2; }
    else if (style == 4) { fWash = 2.0; fPaper = 2.0; fEdge = 0.45; }
    else if (style == 5) { fEdge = 1.8; fPaper = 2.2; fSat = 0.12; }
    else if (style == 6) { fPoster = 1.5; fEdge = 1.5; fSat = 1.45; }
    else if (style == 7) { fPaper = 1.8; fSat = 0.82; }
    // --- brush smear offset -------------------------------------------------
    vec2 brushDir = fx_dir(brushDirection);
    float brushNoise = fx_fbm(px / max(brushScale, 1.0) +
                              float(seed) * 0.37, 3) - 0.5;
    vec2 suv = uv + fx_uv(brushDir * brushNoise * brushAmount * 0.22 *
                          fBrush);
    vec4 centre = fx_straight(fx_src(suv));
    // --- bilateral smoothing --------------------------------------------------
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    int taps = vm_taps();
    float sigma = max(rangeSigma * 0.01, 0.02);
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        float rad = smoothRadius * sqrt(t);
        vec2 off = vec2(cos(ang), sin(ang)) * rad;
        off += brushDir * brushNoise * brushAmount * 0.1 * fBrush;
        vec4 s = fx_src(suv + fx_uv(off));
        vec4 ss = fx_straight(s);
        float rangeD = length(ss.rgb - centre.rgb);
        float w = exp(-2.0 * t) *
                  exp(-rangeD * rangeD / (2.0 * sigma * sigma));
        acc += s * w;
        wSum += w;
    }
    vec4 smoothed = fx_straight(acc / max(wSum, 0.001));
    float iterBoost = 0.55 + float(smoothIterations) * 0.22;
    vec3 rgb = mix(centre.rgb, smoothed.rgb,
                   clamp(smoothAmount * 0.01 * fSmooth * iterBoost,
                         0.0, 1.0));
    rgb = mix(rgb, wash.rgb, clamp(washAmount * 0.01 * fWash, 0.0, 0.92));
    rgb += (orig.rgb - wash.rgb) * detailKeep * 0.008;
    // --- posterize + palette ---------------------------------------------------
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 srgb = fx_srgb(max(rgb, vec3(0.0)));
    float levels = max(float(posterizeLevels), 2.0);
    vec3 poster = floor(srgb * (levels - 1.0) + 0.5) / (levels - 1.0);
    rgb = mix(rgb, fx_lin(poster),
              clamp(posterizeAmount * 0.01 * fPoster, 0.0, 1.0));
    int palMode = int(floor(paletteMode + 0.5));
    if (style == 6 && palMode == 0) palMode = 2;
    if (style == 7 && palMode == 0) palMode = 3;
    vec3 palCol = rgb;
    if (palMode == 1) palCol = sx_palette(lum) *
                               (0.35 + lum * 1.15);
    else if (palMode == 2) palCol = paletteGradient(lum).rgb *
                                    (0.3 + lum * 1.2);
    else if (palMode == 3) palCol = mix(paletteColor1.rgb,
                                        paletteColor4.rgb,
                                        smoothstep(0.05, 0.95, lum));
    float palAmt = palMode == 2 ? gradientAmount : paletteAmount;
    if (palMode != 0)
        rgb = mix(rgb, palCol, clamp(palAmt * 0.01, 0.0, 1.0));
    float lum2 = fx_luma(rgb);
    rgb = mix(vec3(lum2), rgb, fSat * (1.0 + colorPop * 0.01));
    // --- edges -------------------------------------------------------------------
    float edge = vm_edge(suv, edgeWidth);
    float jitter = (fx_noise(px / 6.0 + float(seed)) - 0.5) *
                   lineJitter * 0.004;
    float edgeMask = smoothstep(edgeThreshold * 0.01 + jitter,
                                edgeThreshold * 0.01 + 0.3 + jitter,
                                edge);
    int eStyle = int(floor(edgeStyle + 0.5));
    if (style == 5) eStyle = 1;
    if (style == 6 && eStyle == 0) eStyle = 2;
    float edgeW = clamp(edgeMask * edgeAmount * 0.01 * fEdge, 0.0, 1.0);
    if (eStyle == 1) {
        float hatch = 0.5 + 0.5 * sin((px.x + px.y) * 0.55 +
                                      fx_noise(px / 9.0) * 4.0);
        rgb = mix(rgb, edgeColor.rgb, edgeW * (0.35 + hatch * 0.65));
    } else if (eStyle == 2) {
        rgb += edgeColor.rgb * edgeW * 1.4;
    } else if (eStyle == 3) {
        vec2 dotCell = fract(px / 7.0) - 0.5;
        float dots = smoothstep(0.42, 0.18, length(dotCell));
        rgb = mix(rgb, edgeColor.rgb, edgeW * dots);
    } else {
        rgb = mix(rgb, edgeColor.rgb, edgeW);
    }
    // --- paper / canvas ------------------------------------------------------------
    float paper = fx_fbm(px / max(paperScale, 0.25) + float(seed), 4);
    rgb *= 1.0 + (paper - 0.5) * paperAmount * 0.006 * fPaper;
    float canvas = sin(px.x * 1.9) * sin(px.y * 1.9);
    rgb *= 1.0 + canvas * canvasAmount * 0.0022;
    rgb = mix(orig.rgb, rgb, styleStrength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = mix(vec3(0.96), edgeColor.rgb, edgeW);
        rgb *= 1.0 + (paper - 0.5) * paperAmount * 0.004;
    } else if (view == 2) {
        rgb = palMode == 0 ? sx_palette(lum) : palCol;
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=160, blur_radius_param="washRadius",
    common_kw=dict(glow_amount=14, grain_amount=9, vignette_amount=14),
)


# ==========================================================================
# 4. ContrastUp - contrast / clarity / dehaze enhancement
# ==========================================================================
plugin(
    slug="contrastup", name="ContrastUp", category="Vimager Enhance",
    summary=("Local contrast and clarity with tile-based histogram "
             "equalisation, dehaze from a dark-channel estimate, tone "
             "curve shaping, dynamic-range compression and protection "
             "for skin and sky tones."),
    core_params=[
        E("viewMode", "View", ["Result", "Local Contrast Map",
                               "Dehaze Map", "Split Compare"], 0),
        F("contrastStrength", "Contrast Strength (%)", 55, 0, 200),
        F("localAmount", "Local Contrast (%)", 55, 0, 200),
        F("localRadius", "Local Radius (px)", 42, 4, 160),
        F("tileSize", "Tile Size (px)", 180, 40, 800),
        F("tileContrast", "Tile Contrast (%)", 45, 0, 200),
        F("clipLimit", "Clip Limit (%)", 40, 0, 100),
        F("clarityAmount", "Clarity (%)", 50, 0, 200),
        F("midtoneContrast", "Midtone Contrast (%)", 35, 0, 200),
        F("dehazeAmount", "Dehaze Amount (%)", 35, 0, 100),
        C("hazeColor", "Haze / Airlight Colour", "#DCE6EE"),
        F("airlightAmount", "Airlight Amount (%)", 70, 0, 100),
        F("transmissionFloor", "Transmission Floor (%)", 18, 2, 80),
        F("shadowLift", "Shadow Lift (%)", 18, 0, 100),
        F("highlightCompress", "Highlight Compress (%)", 30, 0, 100),
        F("blackPoint", "Black Point (%)", 4, 0, 40),
        F("whitePoint", "White Point (%)", 97, 60, 100),
        F("tonePivot", "Tone Pivot (%)", 46, 10, 90),
        F("sCurveAmount", "S-Curve Amount (%)", 40, 0, 100),
        F("dynamicRange", "Dynamic Range Compress (%)", 25, 0, 100),
        F("detailContrast", "Detail Contrast (%)", 40, 0, 200),
        F("textureContrast", "Texture Contrast (%)", 35, 0, 200),
        F("colorContrast", "Colour Contrast (%)", 30, 0, 200),
        F("skinProtect", "Skin Protect (%)", 55, 0, 100),
        F("skyProtect", "Sky Protect (%)", 45, 0, 100),
        F("haloSuppress", "Halo Suppress (%)", 50, 0, 100),
        F("histogramAmount", "Histogram EQ (%)", 25, 0, 100),
        F("percentileLow", "Percentile Low (%)", 2, 0, 30),
        F("percentileHigh", "Percentile High (%)", 98, 70, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Punchy", {"contrastStrength": 95, "localAmount": 80,
                    "clarityAmount": 80, "sCurveAmount": 65,
                    "saturation": 116, "colorContrast": 55}),
        ("Dehaze Landscape", {"dehazeAmount": 75, "localAmount": 70,
                              "skyProtect": 70, "saturation": 118,
                              "clarityAmount": 65}),
        ("Foggy Morning Fix", {"dehazeAmount": 60, "airlightAmount": 85,
                               "contrastStrength": 70, "shadowLift": 10,
                               "temperature": 10}),
        ("Portrait Gentle", {"contrastStrength": 35, "localAmount": 35,
                             "clarityAmount": 25, "skinProtect": 90,
                             "shadowLift": 30, "saturation": 106}),
        ("HDR Tone", {"dynamicRange": 70, "highlightCompress": 70,
                      "shadowLift": 55, "localAmount": 85,
                      "tileContrast": 70, "clarityAmount": 75}),
        ("Flat Log Rescue", {"contrastStrength": 110, "blackPoint": 10,
                             "whitePoint": 90, "sCurveAmount": 75,
                             "histogramAmount": 60, "saturation": 125}),
        ("Moody Dark", {"contrastStrength": 85, "shadowLift": 4,
                        "blackPoint": 12, "vignetteAmount": 50,
                        "saturation": 82, "brightness": -8}),
        ("Bright Airy", {"shadowLift": 60, "highlightCompress": 55,
                         "contrastStrength": 30, "brightness": 10,
                         "saturation": 104, "dehazeAmount": 20}),
        ("Texture Grit", {"textureContrast": 110, "detailContrast": 95,
                          "clarityAmount": 95, "localRadius": 24,
                          "grainAmount": 22, "contrast": 24}),
        ("Tile EQ Strong", {"tileContrast": 110, "tileSize": 120,
                            "clipLimit": 25, "histogramAmount": 55,
                            "localAmount": 65}),
        ("Underwater Clear", {"dehazeAmount": 80,
                              "hazeColor": "#9FC8D8",
                              "colorContrast": 70, "saturation": 130,
                              "temperature": -20}),
        ("Soft Contrast", {"contrastStrength": 28, "sCurveAmount": 22,
                           "localAmount": 30, "dynamicRange": 45,
                           "highlightCompress": 60}),
        ("Split Debug", {"viewMode": 3, "contrastStrength": 90,
                         "dehazeAmount": 65}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 local = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec2 px = fx_px(uv);
    vec3 rgb = orig.rgb;
    float lum = fx_luma(rgb);
    float localMean = fx_luma(local.rgb);
    // --- protections (skin / sky hue windows) ------------------------------
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    float skinMask = smoothstep(0.16, 0.05, abs(hsv.x - 0.07)) *
                     smoothstep(0.08, 0.3, hsv.y) *
                     smoothstep(0.25, 0.55, hsv.z);
    float skyMask = smoothstep(0.14, 0.04, abs(hsv.x - 0.58)) *
                    smoothstep(0.1, 0.35, hsv.y);
    float protect = clamp(skinMask * skinProtect * 0.01 +
                          skyMask * skyProtect * 0.008, 0.0, 0.9);
    // --- dehaze (dark-channel approximation) -------------------------------
    float dark = min(min(local.r, local.g), local.b);
    float air = max(fx_luma(hazeColor.rgb), 0.05);
    float transmission = clamp(1.0 - dehazeAmount * 0.01 *
                               (dark / air) * (airlightAmount * 0.01) *
                               (1.0 - skyMask * skyProtect * 0.007),
                               transmissionFloor * 0.01, 1.0);
    vec3 dehazed = (rgb - hazeColor.rgb * airlightAmount * 0.01) /
                   transmission + hazeColor.rgb * airlightAmount * 0.01;
    rgb = mix(rgb, dehazed, dehazeAmount * 0.01);
    lum = fx_luma(rgb);
    // --- tile histogram equalisation (CLAHE-flavoured) -----------------------
    vec2 tileId = floor(px / max(tileSize, 8.0));
    vec2 tileCentre = (tileId + 0.5) * tileSize;
    float tileMean = fx_luma(fx_straight(
        textureLod(fxa, fx_uv(tileCentre), 0.0)).rgb);
    float tileDev = lum - tileMean;
    float clip = 0.08 + clipLimit * 0.004;
    float tileGain = 1.0 + tileContrast * 0.008;
    float eqLum = tileMean + clamp(tileDev * tileGain, -clip, clip) +
                  tileDev * 0.35;
    float histEq = smoothstep(percentileLow * 0.01,
                              percentileHigh * 0.01, lum);
    float newLum = mix(lum, eqLum, tileContrast * 0.004);
    newLum = mix(newLum, histEq * (0.25 + lum * 0.95),
                 histogramAmount * 0.01);
    rgb *= clamp(newLum / max(lum, 0.001), 0.25, 3.5);
    // --- local contrast / clarity / detail -----------------------------------
    float edge = vm_edge(uv, 2.5);
    float haloGate = 1.0 - edge * haloSuppress * 0.006;
    rgb += (orig.rgb - local.rgb) * localAmount * 0.01 * haloGate *
           (1.0 - protect * 0.6);
    float midMask = 1.0 - abs(clamp(fx_luma(rgb), 0.0, 1.0) - 0.5) * 1.7;
    rgb += (orig.rgb - local.rgb) * clarityAmount * 0.008 *
           clamp(midMask, 0.0, 1.0);
    rgb += vec3((fx_luma(rgb) - tonePivot * 0.01) *
                midtoneContrast * 0.004) * clamp(midMask, 0.0, 1.0);
    vec2 to = fx_uv(vec2(2.0, 2.0));
    vec3 microAvg = (fx_straight(fx_src(uv + to)).rgb +
                     fx_straight(fx_src(uv - to)).rgb +
                     fx_straight(fx_src(uv + vec2(to.x, -to.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-to.x, to.y))).rgb) *
                    0.25;
    rgb += (orig.rgb - microAvg) * detailContrast * 0.01;
    rgb += (orig.rgb - microAvg) * textureContrast * 0.007 *
           clamp(length(orig.rgb - microAvg) * 5.0, 0.0, 1.0);
    float lumC = fx_luma(rgb);
    rgb = vec3(lumC) + (rgb - vec3(lumC)) *
          (1.0 + colorContrast * 0.008 * (1.0 - protect * 0.5));
    // --- global tone shaping ---------------------------------------------------
    float pivot = tonePivot * 0.01;
    rgb = (rgb - pivot) * (1.0 + contrastStrength * 0.008 *
                           (1.0 - protect * 0.45)) + pivot;
    vec3 srgb = fx_srgb(max(rgb, vec3(0.0)));
    vec3 sCurve = srgb * srgb * (3.0 - 2.0 * srgb);
    rgb = mix(rgb, fx_lin(sCurve), sCurveAmount * 0.01);
    float lo = blackPoint * 0.01;
    float hi = max(whitePoint * 0.01, lo + 0.05);
    rgb = clamp((rgb - lo) / (hi - lo), 0.0, 4.0) *
          mix(1.0, hi, 0.35);
    float lum2 = fx_luma(rgb);
    rgb += vec3(shadowLift * 0.0022) *
           pow(clamp(1.0 - lum2, 0.0, 1.0), 2.0);
    float hiMask = smoothstep(0.5, 1.1, lum2);
    rgb = mix(rgb, rgb / (rgb + vec3(0.6)) * 1.5,
              highlightCompress * 0.01 * hiMask);
    rgb = mix(rgb, rgb / (rgb + vec3(0.45)) * 1.35,
              dynamicRange * 0.008);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = vec3(0.5) + (orig.rgb - local.rgb) * 2.2;
    } else if (view == 2) {
        rgb = vec3(transmission);
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=180, blur_radius_param="localRadius",
    common_kw=dict(glow_amount=10, grain_amount=6, vignette_amount=12),
)


# ==========================================================================
# 5. ClearPlus - denoise + sharpen cleanup (temporal aware)
# ==========================================================================
plugin(
    slug="clearplus", name="ClearPlus", category="Vimager Enhance",
    summary=("Edge-aware bilateral denoise with separate luma and chroma "
             "strength, temporal blending on static areas, mosquito and "
             "ringing suppression, banding reduction and detail recovery."),
    core_params=[
        E("viewMode", "View", ["Result", "Noise Map", "Detail Map",
                               "Split Compare"], 0),
        F("denoiseStrength", "Denoise Strength (%)", 65, 0, 100),
        F("spatialRadius", "Spatial Radius (px)", 7, 1, 40),
        F("rangeSigma", "Range Sigma (%)", 22, 2, 100),
        F("lumaDenoise", "Luma Denoise (%)", 70, 0, 100),
        F("chromaDenoise", "Chroma Denoise (%)", 80, 0, 100),
        F("smoothRadius", "Chroma Smooth Radius (px)", 16, 2, 90),
        I("denoiseIterations", "Denoise Iterations", 2, 1, 4),
        F("temporalDenoise", "Temporal Denoise (%)", 45, 0, 100),
        F("motionThreshold", "Motion Threshold (%)", 12, 0, 80),
        F("detailRecover", "Detail Recover (%)", 50, 0, 200),
        F("detailThreshold", "Detail Threshold (%)", 8, 0, 60),
        F("edgePreserve", "Edge Preserve (%)", 75, 0, 100),
        F("texturePreserve", "Texture Preserve (%)", 55, 0, 100),
        F("flatSmooth", "Flat Area Smooth (%)", 55, 0, 100),
        F("mosquitoSuppress", "Mosquito Suppress (%)", 50, 0, 100),
        F("ringingSuppress", "Ringing Suppress (%)", 45, 0, 100),
        F("bandingReduce", "Banding Reduce (%)", 40, 0, 100),
        F("shadowDenoise", "Shadow Denoise (%)", 75, 0, 100),
        F("highlightDenoise", "Highlight Denoise (%)", 35, 0, 100),
        F("colorNoiseThreshold", "Colour Noise Threshold (%)", 20, 0, 80),
        F("sharpenAmount", "Sharpen Amount (%)", 40, 0, 200),
        F("sharpenRadius", "Sharpen Radius (px)", 2.0, 0.5, 12),
        F("clarityAmount", "Clarity (%)", 30, 0, 200),
        F("skinSmooth", "Skin Smooth (%)", 35, 0, 100),
        F("skySmooth", "Sky / Flat Colour Smooth (%)", 55, 0, 100),
        F("grainKeep", "Keep Original Grain (%)", 20, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("High ISO Rescue", {"denoiseStrength": 90, "spatialRadius": 11,
                             "rangeSigma": 32, "shadowDenoise": 95,
                             "chromaDenoise": 95, "temporalDenoise": 65,
                             "detailRecover": 65}),
        ("Chroma Cleanup", {"chromaDenoise": 100, "smoothRadius": 30,
                            "lumaDenoise": 35, "colorNoiseThreshold": 35,
                            "detailRecover": 55}),
        ("Skin Soft Clean", {"skinSmooth": 80, "denoiseStrength": 55,
                             "edgePreserve": 85, "detailRecover": 35,
                             "saturation": 105}),
        ("Sky Gradient", {"skySmooth": 90, "bandingReduce": 85,
                          "flatSmooth": 85, "ditherAmount": 22,
                          "denoiseStrength": 60}),
        ("Video Temporal", {"temporalDenoise": 85, "motionThreshold": 8,
                            "denoiseStrength": 60, "detailRecover": 55}),
        ("Detail First", {"denoiseStrength": 40, "texturePreserve": 90,
                          "detailRecover": 95, "sharpenAmount": 75,
                          "edgePreserve": 95}),
        ("Compression Fix", {"mosquitoSuppress": 85,
                             "ringingSuppress": 80,
                             "bandingReduce": 70,
                             "denoiseStrength": 70}),
        ("Night Street", {"shadowDenoise": 95, "denoiseStrength": 85,
                          "highlightDenoise": 20, "glowAmount": 45,
                          "contrast": 18, "temperature": 12}),
        ("Documentary", {"denoiseStrength": 50, "grainKeep": 65,
                         "grainAmount": 18, "texturePreserve": 80,
                         "clarityAmount": 55}),
        ("Beauty Clean", {"skinSmooth": 90, "flatSmooth": 70,
                          "detailRecover": 30, "brightness": 6,
                          "saturation": 108, "glowAmount": 35}),
        ("Animation Clean", {"flatSmooth": 90, "bandingReduce": 80,
                             "edgePreserve": 95, "denoiseStrength": 75,
                             "sharpenAmount": 55}),
        ("Gentle Polish", {"denoiseStrength": 35, "detailRecover": 45,
                           "clarityAmount": 40, "sharpenAmount": 35}),
        ("Noise Debug", {"viewMode": 1, "denoiseStrength": 90}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    float lum = fx_luma(orig.rgb);
    float edge = vm_edge(uv, 2.0);
    // --- bilateral denoise ---------------------------------------------------
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    int taps = vm_taps();
    float sigma = max(rangeSigma * 0.01, 0.02);
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        float rad = spatialRadius * sqrt(t);
        vec2 off = vec2(cos(ang), sin(ang)) * rad;
        vec4 s = fx_src(uv + fx_uv(off));
        vec4 ss = fx_straight(s);
        float rangeD = length(ss.rgb - orig.rgb);
        float w = exp(-2.2 * t) *
                  exp(-rangeD * rangeD / (2.0 * sigma * sigma));
        acc += s * w;
        wSum += w;
    }
    vec3 bilateral = fx_straight(acc / max(wSum, 0.001)).rgb;
    float iterBoost = 0.6 + float(denoiseIterations) * 0.2;
    float strength = clamp(denoiseStrength * 0.01 * iterBoost, 0.0, 1.0);
    float shadowW = pow(clamp(1.0 - lum, 0.0, 1.0), 1.6);
    float hiW = smoothstep(0.55, 1.0, lum);
    float zoneScale = mix(1.0, shadowDenoise / 65.0, shadowW) *
                      mix(1.0, highlightDenoise / 65.0, hiW);
    float edgeGate = 1.0 - edge * edgePreserve * 0.008;
    vec3 rgb = mix(orig.rgb, bilateral,
                   clamp(strength * zoneScale * edgeGate, 0.0, 0.97));
    // luma / chroma split strengths
    float lumD = fx_luma(rgb);
    vec3 chroma = rgb - vec3(lumD);
    vec3 blurChroma = blur.rgb - vec3(fx_luma(blur.rgb));
    float chromaNoise = length(chroma - blurChroma);
    float chromaGate = smoothstep(colorNoiseThreshold * 0.003,
                                  colorNoiseThreshold * 0.003 + 0.06,
                                  chromaNoise);
    chroma = mix(chroma, blurChroma,
                 clamp(chromaDenoise * 0.01 * (0.35 + chromaGate * 0.65),
                       0.0, 0.97));
    float lumMix = mix(lum, lumD, clamp(lumaDenoise * 0.01, 0.0, 1.0));
    rgb = vec3(lumMix) + chroma;
    // --- temporal denoise on static areas -------------------------------------
    float frameDiff = length(orig.rgb - hist.rgb);
    float staticMask = 1.0 - smoothstep(motionThreshold * 0.004,
                                        motionThreshold * 0.004 + 0.14,
                                        frameDiff);
    rgb = mix(rgb, hist.rgb,
              clamp(temporalDenoise * 0.007 * staticMask, 0.0, 0.85));
    // --- flat / sky / skin extra smoothing --------------------------------------
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
    float skinMask = smoothstep(0.16, 0.05, abs(hsv.x - 0.07)) *
                     smoothstep(0.08, 0.3, hsv.y) *
                     smoothstep(0.25, 0.55, hsv.z);
    float skyMask = smoothstep(0.16, 0.05, abs(hsv.x - 0.58)) *
                    (1.0 - edge);
    float flatMask = (1.0 - edge) *
                     (1.0 - clamp(length(orig.rgb - blur.rgb) * 4.0,
                                  0.0, 1.0));
    rgb = mix(rgb, blur.rgb,
              clamp(flatSmooth * 0.006 * flatMask +
                    skySmooth * 0.007 * skyMask +
                    skinSmooth * 0.007 * skinMask * (1.0 - edge),
                    0.0, 0.92));
    // --- banding / mosquito / ringing ---------------------------------------------
    float gradientMag = length(orig.rgb - blur.rgb);
    float bandMask = (1.0 - smoothstep(0.01, 0.09, gradientMag)) *
                     (1.0 - edge);
    rgb = mix(rgb, blur.rgb, bandingReduce * 0.007 * bandMask);
    vec2 mo = fx_uv(vec2(1.6, 1.6));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 highFreq = orig.rgb - microAvg;
    rgb -= highFreq * mosquitoSuppress * 0.008 * edge;
    float ring = clamp(length(rgb - orig.rgb) * 2.2, 0.0, 1.0);
    rgb = mix(rgb, orig.rgb, ringingSuppress * 0.005 * ring * edge);
    // --- detail recovery / sharpen / clarity ---------------------------------------
    vec3 detail = orig.rgb - blur.rgb;
    float dGate = smoothstep(detailThreshold * 0.004,
                             detailThreshold * 0.004 + 0.08,
                             length(detail));
    float texGate = clamp(length(highFreq) * 5.0, 0.0, 1.0);
    rgb += detail * detailRecover * 0.009 * dGate *
           mix(1.0, texGate, texturePreserve * 0.01);
    float sharpEdge = vm_edge(uv, sharpenRadius);
    rgb += highFreq * sharpenAmount * 0.01 *
           (0.4 + sharpEdge * 0.6);
    rgb += detail * clarityAmount * 0.007 *
           (1.0 - abs(clamp(lum, 0.0, 1.0) - 0.5) * 1.4);
    rgb += highFreq * grainKeep * 0.006;
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = vec3(clamp(length(orig.rgb - bilateral) * 3.2, 0.0, 1.0));
    } else if (view == 2) {
        rgb = vec3(0.5) + detail * 2.4;
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=140, blur_radius_param="smoothRadius",
    common_kw=dict(glow_amount=8, grain_amount=5, vignette_amount=8),
    uses=["history"],
)


# ==========================================================================
# 6. ColorX - selective colour enhancement
# ==========================================================================
def _range_params(prefix, label):
    return [
        F(prefix + "Hue", label + " Hue Shift (deg)", 0, -90, 90),
        F(prefix + "Sat", label + " Saturation (%)", 100, 0, 300),
        F(prefix + "Lum", label + " Luminance (%)", 100, 20, 220),
    ]


plugin(
    slug="colorx", name="ColorX", category="Vimager Color",
    summary=("Selective colour grading across six hue ranges plus skin "
             "tones, vibrance with neutral protection, split toning and "
             "gradient mapping, all feathered by hue distance."),
    core_params=[
        E("viewMode", "View", ["Result", "Hue Map", "Skin Mask",
                               "Split Compare"], 0),
        F("selectiveAmount", "Selective Amount (%)", 100, 0, 200),
        F("hueRangeWidth", "Hue Range Width (%)", 55, 10, 100),
        *_range_params("reds", "Reds"),
        *_range_params("oranges", "Oranges"),
        *_range_params("yellows", "Yellows"),
        *_range_params("greens", "Greens"),
        *_range_params("blues", "Blues / Cyans"),
        *_range_params("magentas", "Magentas"),
        F("skinHue", "Skin Hue Shift (deg)", 0, -45, 45),
        F("skinSat", "Skin Saturation (%)", 100, 0, 250),
        F("skinLum", "Skin Luminance (%)", 100, 40, 180),
        F("vibrance", "Vibrance (%)", 35, -100, 200),
        F("vibranceProtectSkin", "Vibrance Skin Protect (%)", 60, 0, 100),
        F("protectNeutrals", "Protect Neutrals (%)", 65, 0, 100),
        F("protectHighlights", "Protect Highlights (%)", 40, 0, 100),
        C("splitShadowColor", "Split Tone Shadows", "#274058"),
        C("splitHighlightColor", "Split Tone Highlights", "#F2D8AE"),
        F("splitAmount", "Split Tone Amount (%)", 22, 0, 100),
        F("splitBalance", "Split Tone Balance (%)", 50, 0, 100),
        Gradient("colorGradient", "Gradient Map"),
        F("gradientAmount", "Gradient Map Amount (%)", 0, 0, 100),
        F("chromaSmooth", "Chroma Smooth (%)", 25, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Teal Orange", {"bluesSat": 150, "bluesHue": -12,
                         "orangesSat": 145, "orangesLum": 108,
                         "splitAmount": 45, "contrast": 18,
                         "vibrance": 55}),
        ("Golden Hour", {"orangesSat": 160, "yellowsSat": 145,
                         "redsLum": 110, "temperature": 28,
                         "splitHighlightColor": "#FFC37A",
                         "splitAmount": 40, "glowAmount": 45}),
        ("Forest Greens", {"greensSat": 165, "greensHue": 10,
                           "yellowsHue": -14, "bluesSat": 80,
                           "vibrance": 60, "contrast": 14}),
        ("Ocean Blues", {"bluesSat": 175, "bluesHue": 8,
                         "greensHue": 22, "orangesSat": 75,
                         "temperature": -18, "vibrance": 65}),
        ("Skin Glow", {"skinSat": 118, "skinLum": 110,
                       "vibrance": 30,
                       "brightness": 5, "glowAmount": 35}),
        ("Muted Film", {"redsSat": 72, "greensSat": 68, "bluesSat": 78,
                        "vibrance": -25, "splitAmount": 50,
                        "grainAmount": 30, "contrast": -6}),
        ("Vivid Pop", {"vibrance": 110, "redsSat": 140,
                       "greensSat": 140, "bluesSat": 145,
                       "magentasSat": 140, "saturation": 112,
                       "contrast": 16}),
        ("Pastel Dream", {"redsSat": 65, "bluesSat": 70,
                          "magentasSat": 75, "brightness": 12,
                          "contrast": -18, "glowAmount": 55,
                          "splitAmount": 35}),
        ("Autumn", {"redsSat": 150, "orangesSat": 165,
                    "yellowsHue": -18, "greensHue": -28,
                    "temperature": 20, "vibrance": 55}),
        ("Neon Night", {"magentasSat": 190, "bluesSat": 185,
                        "magentasHue": 14, "glowAmount": 80,
                        "glowThreshold": 35, "contrast": 26,
                        "vignetteAmount": 42}),
        ("Mono Split", {"saturation": 12, "splitAmount": 80,
                        "splitShadowColor": "#1E2A38",
                        "splitHighlightColor": "#E8DCC4",
                        "contrast": 24, "grainAmount": 24}),
        ("Gradient Art", {"gradientAmount": 75, "selectiveAmount": 40,
                          "contrast": 20, "vibrance": 45}),
        ("Skin Debug", {"viewMode": 2}),
    ),
    final_body=r"""
vec3 cx_apply(vec3 hsv, float centre, float hueDeg, float satPct,
              float lumPct, float width, float feather) {
    float d = abs(fract(hsv.x - centre + 0.5) - 0.5);
    float w = 1.0 - smoothstep(width * (1.0 - feather * 0.7),
                               width + feather * 0.08, d);
    w *= smoothstep(0.03, 0.22, hsv.y);
    hsv.x = fract(hsv.x + hueDeg / 360.0 * w);
    hsv.y = clamp(hsv.y * mix(1.0, satPct * 0.01, w), 0.0, 1.0);
    hsv.z = clamp(hsv.z * mix(1.0, lumPct * 0.01, w), 0.0, 1.6);
    return hsv;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec3 rgb = orig.rgb;
    // chroma smoothing before selective work
    float lum0 = fx_luma(rgb);
    vec3 chroma = rgb - vec3(lum0);
    vec3 blurChroma = blur.rgb - vec3(fx_luma(blur.rgb));
    rgb = vec3(lum0) + mix(chroma, blurChroma, chromaSmooth * 0.01);
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    float width = hueRangeWidth * 0.0016;
    float feather = 0.6;
    float amt = selectiveAmount * 0.01;
    vec3 adj = hsv;
    adj = cx_apply(adj, 0.0, redsHue * amt, mix(100.0, redsSat, amt),
                   mix(100.0, redsLum, amt), width, feather);
    adj = cx_apply(adj, 0.083, orangesHue * amt,
                   mix(100.0, orangesSat, amt),
                   mix(100.0, orangesLum, amt), width, feather);
    adj = cx_apply(adj, 0.167, yellowsHue * amt,
                   mix(100.0, yellowsSat, amt),
                   mix(100.0, yellowsLum, amt), width, feather);
    adj = cx_apply(adj, 0.333, greensHue * amt,
                   mix(100.0, greensSat, amt),
                   mix(100.0, greensLum, amt), width, feather);
    adj = cx_apply(adj, 0.583, bluesHue * amt,
                   mix(100.0, bluesSat, amt),
                   mix(100.0, bluesLum, amt), width, feather);
    adj = cx_apply(adj, 0.833, magentasHue * amt,
                   mix(100.0, magentasSat, amt),
                   mix(100.0, magentasLum, amt), width, feather);
    // skin tones (narrow warm window)
    float skinMask = smoothstep(0.14, 0.04, abs(hsv.x - 0.07)) *
                     smoothstep(0.08, 0.3, hsv.y) *
                     smoothstep(0.22, 0.5, hsv.z);
    adj = cx_apply(adj, 0.07, skinHue,
                   skinSat, skinLum,
                   0.055, 0.7);
    // vibrance: boost muted colours most, protect skin + neutrals
    float vibW = (1.0 - adj.y) * (1.0 - skinMask *
                                   vibranceProtectSkin * 0.01) *
                 mix(1.0, smoothstep(0.02, 0.25, adj.y),
                     protectNeutrals * 0.01);
    adj.y = clamp(adj.y * (1.0 + vibrance * 0.008 * vibW), 0.0, 1.0);
    vec3 selective = fx_lin(fx_hsv2rgb(adj));
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float protect = clamp(smoothstep(0.6, 1.0, lum) *
                          protectHighlights * 0.01 +
                          (1.0 - smoothstep(0.0, 0.3, lum)) *
                          protectHighlights * 0.008, 0.0, 0.9);
    rgb = mix(selective, orig.rgb, protect * 0.7);
    // split toning + gradient map
    float balance = splitBalance * 0.01;
    float shW = pow(clamp(1.0 - lum / max(balance, 0.05), 0.0, 1.0), 1.6);
    float hiW = pow(clamp((lum - balance) / max(1.0 - balance, 0.05),
                          0.0, 1.0), 1.6);
    rgb = mix(rgb, splitShadowColor.rgb * (0.25 + lum * 1.1),
              shW * splitAmount * 0.01);
    rgb = mix(rgb, splitHighlightColor.rgb * (0.2 + lum * 1.05),
              hiW * splitAmount * 0.01);
    if (gradientAmount > 0.01) {
        vec3 grad = colorGradient(lum).rgb * (0.25 + lum * 1.15);
        rgb = mix(rgb, grad, gradientAmount * 0.01);
    }
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = fx_lin(fx_hsv2rgb(vec3(hsv.x, 0.9, 0.35 + hsv.y * 0.65)));
    } else if (view == 2) {
        rgb = mix(orig.rgb * 0.35, vec3(1.0, 0.45, 0.3), skinMask);
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < 0.5 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=64, blur_radius_param="glowRadius",
    common_kw=dict(glow_amount=12, grain_amount=6, vignette_amount=12),
)


# ==========================================================================
# 7. DeepClear - compression / banding deep cleanup (temporal aware)
# ==========================================================================
plugin(
    slug="deepclear", name="DeepClear", category="Vimager Enhance",
    summary=("Deep cleanup of compression artefacts: block-boundary "
             "smoothing, debanding with dither, mosquito-noise and "
             "ringing suppression, chroma bleed repair and temporal "
             "stabilising on static areas."),
    core_params=[
        E("viewMode", "View", ["Result", "Block Map", "Banding Map",
                               "Split Compare"], 0),
        F("cleanupStrength", "Cleanup Strength (%)", 70, 0, 100),
        F("deblockAmount", "Deblock Amount (%)", 65, 0, 100),
        F("blockSize", "Block Size (px)", 8, 4, 32),
        F("blockEdgeSoftness", "Block Edge Softness (%)", 45, 0, 100),
        F("debandAmount", "Deband Amount (%)", 60, 0, 100),
        F("debandRadius", "Deband Radius (px)", 22, 2, 100),
        F("gradientThreshold", "Gradient Threshold (%)", 14, 0, 80),
        F("ditherStrength", "Deband Dither (%)", 45, 0, 100),
        F("mosquitoAmount", "Mosquito Suppress (%)", 60, 0, 100),
        F("mosquitoRadius", "Mosquito Radius (px)", 2.2, 0.5, 10),
        F("chromaCleanup", "Chroma Cleanup (%)", 65, 0, 100),
        F("chromaSmooth", "Chroma Smooth (%)", 55, 0, 100),
        F("colorBleedReduce", "Colour Bleed Reduce (%)", 45, 0, 100),
        F("ringingAmount", "Ringing Suppress (%)", 55, 0, 100),
        F("detailPreserve", "Detail Preserve (%)", 65, 0, 100),
        F("edgePreserve", "Edge Preserve (%)", 80, 0, 100),
        F("flatSmooth", "Flat Area Smooth (%)", 60, 0, 100),
        F("textureRestore", "Texture Restore (%)", 45, 0, 200),
        F("shadowCleanup", "Shadow Cleanup (%)", 75, 0, 100),
        F("highlightCleanup", "Highlight Cleanup (%)", 40, 0, 100),
        F("quantizeSmooth", "Quantize Step Smooth (%)", 50, 0, 100),
        F("stepThreshold", "Step Threshold (%)", 10, 0, 60),
        F("temporalCleanup", "Temporal Cleanup (%)", 50, 0, 100),
        F("motionThreshold", "Motion Threshold (%)", 12, 0, 80),
        F("sharpenAmount", "Sharpen Amount (%)", 35, 0, 200),
        F("clarityAmount", "Clarity (%)", 30, 0, 200),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Streaming Rescue", {"cleanupStrength": 90, "deblockAmount": 85,
                              "mosquitoAmount": 85, "debandAmount": 75,
                              "temporalCleanup": 70,
                              "detailPreserve": 55}),
        ("Sky Deband", {"debandAmount": 95, "debandRadius": 48,
                        "ditherStrength": 80, "flatSmooth": 85,
                        "gradientThreshold": 22, "ditherAmount": 25}),
        ("Dark Scene", {"shadowCleanup": 95, "cleanupStrength": 85,
                        "debandAmount": 80, "chromaCleanup": 85,
                        "detailPreserve": 50}),
        ("Animation Flat", {"flatSmooth": 90, "debandAmount": 85,
                            "edgePreserve": 95, "deblockAmount": 70,
                            "sharpenAmount": 50}),
        ("Old Web Video", {"blockSize": 16, "deblockAmount": 90,
                           "mosquitoAmount": 90, "chromaCleanup": 85,
                           "colorBleedReduce": 70,
                           "cleanupStrength": 92}),
        ("Chroma Bleed Fix", {"colorBleedReduce": 90,
                              "chromaCleanup": 80, "chromaSmooth": 35,
                              "edgePreserve": 90}),
        ("Gentle Polish", {"cleanupStrength": 45, "deblockAmount": 40,
                           "debandAmount": 45, "detailPreserve": 85,
                           "textureRestore": 65}),
        ("Texture Keep", {"detailPreserve": 95, "textureRestore": 95,
                          "cleanupStrength": 55, "flatSmooth": 35,
                          "sharpenAmount": 60}),
        ("Temporal Stable", {"temporalCleanup": 90,
                             "motionThreshold": 8,
                             "cleanupStrength": 65,
                             "debandAmount": 65}),
        ("Gradient Master", {"debandAmount": 100, "debandRadius": 70,
                             "quantizeSmooth": 85,
                             "ditherStrength": 90,
                             "gradientThreshold": 28}),
        ("Highlight Clean", {"highlightCleanup": 85,
                             "ringingAmount": 80,
                             "mosquitoAmount": 75,
                             "cleanupStrength": 70}),
        ("Print Prep", {"cleanupStrength": 75, "sharpenAmount": 70,
                        "clarityAmount": 60, "detailPreserve": 80,
                        "contrast": 12}),
        ("Block Debug", {"viewMode": 1, "deblockAmount": 90}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    vec2 px = fx_px(uv);
    float lum = fx_luma(orig.rgb);
    float edge = vm_edge(uv, 2.0);
    float strength = cleanupStrength * 0.01;
    vec3 rgb = orig.rgb;
    // --- deblocking: smooth across block boundaries -------------------------
    vec2 blockF = fract(px / max(blockSize, 1.0));
    vec2 blockDist = min(blockF, 1.0 - blockF) * blockSize;
    float boundary = 1.0 - smoothstep(0.0,
                                      1.0 + blockEdgeSoftness * 0.06,
                                      min(blockDist.x, blockDist.y));
    float edgeGate = 1.0 - edge * edgePreserve * 0.008;
    rgb = mix(rgb, blur.rgb,
              clamp(boundary * deblockAmount * 0.01 * strength *
                    edgeGate, 0.0, 0.92));
    // --- debanding + quantize-step smoothing ----------------------------------
    float gradientMag = length(orig.rgb - blur.rgb);
    float lowGrad = 1.0 - smoothstep(gradientThreshold * 0.003,
                                     gradientThreshold * 0.003 + 0.09,
                                     gradientMag);
    float stepMask = smoothstep(stepThreshold * 0.002,
                                stepThreshold * 0.002 + 0.05,
                                gradientMag) * lowGrad;
    rgb = mix(rgb, blur.rgb,
              clamp((debandAmount * 0.008 * lowGrad +
                     quantizeSmooth * 0.007 * stepMask) * strength *
                    edgeGate, 0.0, 0.92));
    float dith = (fx_hash(px + float(seed) * 2.17) - 0.5) +
                 (fx_hash(px * 0.5 + float(seed)) - 0.5) * 0.6;
    rgb += vec3(dith * ditherStrength * 0.004 * lowGrad * strength);
    // --- mosquito / ringing -------------------------------------------------------
    vec2 mo = fx_uv(vec2(mosquitoRadius, mosquitoRadius));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 highFreq = orig.rgb - microAvg;
    rgb -= highFreq * mosquitoAmount * 0.009 * strength * edge;
    float ring = clamp(length(rgb - orig.rgb) * 2.2, 0.0, 1.0);
    rgb = mix(rgb, orig.rgb,
              ringingAmount * 0.006 * ring * edge * strength);
    // --- chroma cleanup + bleed repair ----------------------------------------------
    float lumC = fx_luma(rgb);
    vec3 chroma = rgb - vec3(lumC);
    vec3 blurChroma = blur.rgb - vec3(fx_luma(blur.rgb));
    chroma = mix(chroma, blurChroma,
                 clamp(chromaSmooth * 0.008 * strength, 0.0, 0.92));
    chroma += (chroma - blurChroma) * colorBleedReduce * 0.008 * edge;
    rgb = vec3(lumC) + chroma;
    rgb = mix(rgb, vec3(fx_luma(rgb)) + blurChroma,
              chromaCleanup * 0.004 * lowGrad * strength);
    // --- zone cleanup / flat smoothing ------------------------------------------------
    float shadowW = pow(clamp(1.0 - lum, 0.0, 1.0), 1.6);
    float hiW = smoothstep(0.55, 1.0, lum);
    float zone = mix(1.0, shadowCleanup / 70.0, shadowW) *
                 mix(1.0, highlightCleanup / 70.0, hiW);
    float flatMask = lowGrad * (1.0 - edge);
    rgb = mix(rgb, blur.rgb,
              clamp(flatSmooth * 0.006 * flatMask * zone * strength,
                    0.0, 0.9));
    // --- temporal stabilise -------------------------------------------------------------
    float frameDiff = length(orig.rgb - hist.rgb);
    float staticMask = 1.0 - smoothstep(motionThreshold * 0.004,
                                        motionThreshold * 0.004 + 0.14,
                                        frameDiff);
    rgb = mix(rgb, hist.rgb,
              clamp(temporalCleanup * 0.007 * staticMask * strength,
                    0.0, 0.85));
    // --- detail / texture restore ---------------------------------------------------------
    vec3 detail = orig.rgb - blur.rgb;
    rgb += detail * detailPreserve * 0.007 *
           clamp(gradientMag * 5.0, 0.0, 1.0);
    rgb += highFreq * textureRestore * 0.007 *
           clamp(length(highFreq) * 5.0, 0.0, 1.0) * (1.0 - edge * 0.5);
    rgb += highFreq * sharpenAmount * 0.009;
    rgb += detail * clarityAmount * 0.007 *
           (1.0 - abs(clamp(lum, 0.0, 1.0) - 0.5) * 1.4);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = mix(orig.rgb * 0.4, vec3(1.0, 0.3, 0.2), boundary);
    } else if (view == 2) {
        rgb = vec3(lowGrad * (1.0 - edge));
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=160, blur_radius_param="debandRadius",
    common_kw=dict(glow_amount=8, grain_amount=5, vignette_amount=8),
    uses=["history"],
)


# ==========================================================================
# 8. FacePro - portrait enhancement (no face detection; colour/region)
# ==========================================================================
plugin(
    slug="facepro", name="FacePro", category="Vimager Portrait",
    summary=("Portrait enhancement from a skin-tone mask: smoothing with "
             "detail and freckle retention, blemish softening, face "
             "light, eye and teeth whitening, lip and blush colour, hair "
             "detail and background separation."),
    core_params=[
        E("viewMode", "View", ["Result", "Skin Mask", "Detail Map",
                               "Split Compare"], 0),
        F("skinSmooth", "Skin Smooth (%)", 55, 0, 100),
        F("skinRadius", "Skin Smooth Radius (px)", 18, 2, 90),
        F("skinDetailKeep", "Skin Detail Keep (%)", 45, 0, 100),
        F("blemishSoften", "Blemish Soften (%)", 50, 0, 100),
        F("skinToneEven", "Skin Tone Even (%)", 40, 0, 100),
        F("skinSensitivity", "Skin Sensitivity (%)", 55, 0, 100),
        F("skinWarmth", "Skin Warmth (%)", 12, -100, 100),
        F("skinBrightness", "Skin Brightness (%)", 8, -50, 80),
        F("faceLightAmount", "Face Light (%)", 35, 0, 150),
        Pt("faceLightCenter", "Face Light Centre", [0.5, 0.42]),
        F("faceLightRadius", "Face Light Radius (%)", 55, 10, 150),
        C("faceLightColor", "Face Light Colour", "#FFE9D2"),
        F("eyeWhiten", "Eye Whiten (%)", 40, 0, 100),
        F("eyeSharpen", "Eye Sharpen (%)", 45, 0, 200),
        F("teethWhiten", "Teeth Whiten (%)", 40, 0, 100),
        C("lipColor", "Lip Colour", "#C24A5E"),
        F("lipAmount", "Lip Amount (%)", 35, 0, 100),
        C("blushColor", "Blush Colour", "#E88A7A"),
        F("blushAmount", "Blush Amount (%)", 25, 0, 100),
        Pt("cheekLeft", "Cheek Left", [0.38, 0.55]),
        Pt("cheekRight", "Cheek Right", [0.62, 0.55]),
        F("blushRadius", "Blush Radius (%)", 22, 4, 80),
        F("hairDetail", "Hair Detail (%)", 50, 0, 200),
        F("hairShine", "Hair Shine (%)", 35, 0, 200),
        F("backgroundBlur", "Background Blur (%)", 35, 0, 100),
        F("backgroundDesat", "Background Desaturate (%)", 25, 0, 100),
        F("jawShadow", "Jaw Shadow (%)", 20, 0, 100),
        F("foreheadShine", "Forehead Shine Reduce (%)", 40, 0, 100),
        F("poreDetail", "Pore Detail (%)", 35, 0, 200),
        F("freckleKeep", "Freckle Keep (%)", 55, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Natural Beauty", {"skinSmooth": 45, "skinDetailKeep": 65,
                            "blemishSoften": 45, "faceLightAmount": 30,
                            "eyeWhiten": 35, "saturation": 105}),
        ("Studio Portrait", {"skinSmooth": 65, "faceLightAmount": 70,
                             "backgroundBlur": 65,
                             "backgroundDesat": 45,
                             "eyeSharpen": 80, "contrast": 16,
                             "vignetteAmount": 38}),
        ("Glamour", {"skinSmooth": 85, "skinDetailKeep": 25,
                     "lipAmount": 75, "blushAmount": 55,
                     "eyeWhiten": 70, "teethWhiten": 70,
                     "glowAmount": 55, "saturation": 116}),
        ("Fresh Daylight", {"skinBrightness": 16, "skinWarmth": 18,
                            "faceLightAmount": 45, "eyeWhiten": 50,
                            "brightness": 7, "temperature": 10}),
        ("Warm Sunset", {"skinWarmth": 45, "faceLightColor": "#FFC37A",
                         "faceLightAmount": 65, "blushAmount": 45,
                         "temperature": 26, "glowAmount": 50}),
        ("Cool Editorial", {"skinWarmth": -25, "contrast": 24,
                            "saturation": 88, "backgroundDesat": 60,
                            "jawShadow": 45, "temperature": -16}),
        ("Freckle Keep", {"freckleKeep": 95, "skinSmooth": 40,
                          "poreDetail": 70, "blemishSoften": 25,
                          "skinDetailKeep": 80}),
        ("Hair Focus", {"hairDetail": 110, "hairShine": 85,
                        "skinSmooth": 40, "backgroundBlur": 50}),
        ("Teeth Smile", {"teethWhiten": 90, "lipAmount": 60,
                         "skinSmooth": 55, "eyeWhiten": 65,
                         "brightness": 6}),
        ("Soft Dream", {"skinSmooth": 75, "glowAmount": 75,
                        "glowThreshold": 40, "backgroundBlur": 70,
                        "brightness": 10, "contrast": -12}),
        ("Mature Skin", {"skinSmooth": 60, "blemishSoften": 70,
                         "foreheadShine": 70, "skinToneEven": 65,
                         "poreDetail": 20, "faceLightAmount": 50}),
        ("Background Pop", {"backgroundBlur": 85,
                            "backgroundDesat": 70,
                            "faceLightAmount": 55, "skinSmooth": 50,
                            "saturation": 112}),
        ("Mask Debug", {"viewMode": 1, "skinSensitivity": 70}),
    ),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = textureLod(fxb, uv, 0.0);
    vec2 px = fx_px(uv);
    vec2 layerUv = aurea_layer_uv(uv);
    float lum = fx_luma(orig.rgb);
    float edge = vm_edge(uv, 2.0);
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
    float sens = 0.6 + skinSensitivity * 0.008;
    float skinMask = smoothstep(0.17 * sens, 0.04, abs(hsv.x - 0.07)) *
                     smoothstep(0.06, 0.28, hsv.y) *
                     smoothstep(0.18, 0.45, hsv.z) *
                     (1.0 - smoothstep(0.55, 0.85, hsv.y));
    skinMask = clamp(skinMask, 0.0, 1.0);
    vec3 rgb = orig.rgb;
    // --- background separation -------------------------------------------------
    float bgMask = (1.0 - skinMask) * (1.0 - edge * 0.5);
    rgb = mix(rgb, blur.rgb, backgroundBlur * 0.008 * bgMask);
    float bgLum = fx_luma(rgb);
    rgb = mix(rgb, mix(vec3(bgLum), rgb,
                       1.0 - backgroundDesat * 0.01),
              bgMask);
    // --- skin smoothing with detail / freckle retention --------------------------
    vec3 detail = orig.rgb - blur.rgb;
    float deviation = length(detail);
    float blemishMask = skinMask * (1.0 - edge) *
                        smoothstep(0.03, 0.16, deviation);
    vec3 skinBase = mix(orig.rgb, blur.rgb,
                        clamp(skinSmooth * 0.01, 0.0, 0.95));
    skinBase = mix(skinBase, blur.rgb,
                   blemishSoften * 0.008 * blemishMask);
    skinBase += detail * skinDetailKeep * 0.008;
    skinBase += detail * freckleKeep * 0.006 *
                clamp(deviation * 5.0, 0.0, 1.0);
    vec2 mo = fx_uv(vec2(1.4, 1.4));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    skinBase += (orig.rgb - microAvg) * poreDetail * 0.007;
    // tone evening + warmth + brightness
    vec3 evenTone = blur.rgb * (0.55 + lum * 0.75);
    skinBase = mix(skinBase, evenTone, skinToneEven * 0.006);
    skinBase *= vec3(1.0 + skinWarmth * 0.0022, 1.0,
                     1.0 - skinWarmth * 0.0022);
    skinBase *= 1.0 + skinBrightness * 0.01;
    // forehead shine: compress highlights on skin
    float shineMask = skinMask * smoothstep(0.55, 0.95, lum);
    skinBase = mix(skinBase,
                   skinBase / (skinBase + vec3(0.55)) * 1.4,
                   foreheadShine * 0.01 * shineMask);
    rgb = mix(rgb, skinBase, skinMask);
    // --- face light + jaw shadow ----------------------------------------------------
    vec2 lightDelta = layerUv - aurea_layer_uv(faceLightCenter);
    lightDelta.x *= max(aurea.region.z / max(aurea.region.w, 1.0), 0.2);
    float lightFall = 1.0 - smoothstep(0.0, faceLightRadius * 0.01,
                                       length(lightDelta));
    rgb += faceLightColor.rgb * lightFall * faceLightAmount * 0.004 *
           (0.35 + skinMask * 0.65);
    float jaw = smoothstep(aurea_layer_uv(faceLightCenter).y + 0.18,
                           aurea_layer_uv(faceLightCenter).y + 0.55,
                           layerUv.y) * lightFall;
    rgb *= 1.0 - jaw * jawShadow * 0.004;
    // --- eyes / teeth (bright, low-saturation regions) --------------------------------
    float brightMask = smoothstep(0.55, 0.9, hsv.z) *
                       (1.0 - smoothstep(0.12, 0.4, hsv.y));
    rgb = mix(rgb, rgb * 1.12 + vec3(0.035),
              eyeWhiten * 0.008 * brightMask * (1.0 - skinMask));
    rgb += (orig.rgb - microAvg) * eyeSharpen * 0.01 * brightMask;
    float teethMask = smoothstep(0.5, 0.85, hsv.z) *
                      smoothstep(0.2, 0.05, abs(hsv.x - 0.13)) *
                      smoothstep(0.05, 0.25, hsv.y) *
                      (1.0 - smoothstep(0.45, 0.7, hsv.y));
    vec3 teethCol = mix(rgb, vec3(fx_luma(rgb)) * 1.1 + vec3(0.03),
                        0.75);
    rgb = mix(rgb, teethCol, teethWhiten * 0.009 * teethMask);
    // --- lips + blush ---------------------------------------------------------------------
    float lipMask = smoothstep(0.09, 0.02,
                               min(abs(hsv.x - 0.98), abs(hsv.x - 0.02))) *
                    smoothstep(0.25, 0.55, hsv.y) *
                    smoothstep(0.15, 0.4, hsv.z);
    rgb = mix(rgb, lipColor.rgb * (0.35 + lum * 1.15),
              lipAmount * 0.009 * lipMask);
    vec2 cheekL = layerUv - aurea_layer_uv(cheekLeft);
    vec2 cheekR = layerUv - aurea_layer_uv(cheekRight);
    float blushFall = exp(-dot(cheekL, cheekL) /
                          max(blushRadius * blushRadius * 0.0001, 0.0004)) +
                      exp(-dot(cheekR, cheekR) /
                          max(blushRadius * blushRadius * 0.0001, 0.0004));
    rgb = mix(rgb, blushColor.rgb * (0.4 + lum),
              clamp(blushFall, 0.0, 1.0) * blushAmount * 0.008 *
              (0.3 + skinMask * 0.7));
    // --- hair (dark, detailed, non-skin) -----------------------------------------------------
    float hairMask = (1.0 - skinMask) *
                     (1.0 - smoothstep(0.25, 0.6, lum)) *
                     clamp(edge * 1.6, 0.0, 1.0);
    rgb += detail * hairDetail * 0.009 * hairMask;
    float hairHi = smoothstep(0.18, 0.55, lum) * hairMask;
    rgb += vec3(hairHi * hairShine * 0.0022);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = mix(orig.rgb * 0.35, vec3(1.0, 0.5, 0.35), skinMask);
    } else if (view == 2) {
        rgb = vec3(0.5) + detail * 2.4;
    } else if (view == 3) {
        rgb = layerUv.x < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=140, blur_radius_param="skinRadius",
    common_kw=dict(glow_amount=18, grain_amount=5, vignette_amount=16),
)


# ---- emitter -------------------------------------------------------------
def check_plugin(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    bodies = "\n".join(body for body, _s, _i in p["passes"])
    for q in p["params"]:
        assert len(q["label"]) <= 48, (p["slug"], q["label"])
        assert len(q["id"]) <= 32, (p["slug"], q["id"])
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for preset in p["presets"]:
        for key, val in preset["set"].items():
            assert key in by_id, (p["slug"], preset["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (key, val)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (key, val)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (key, val)


def main():
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in PLUGINS:
        check_plugin(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        for idx, (body, scale, inputs) in enumerate(p["passes"]):
            fname = f"pass{idx + 1}.frag"
            header = (f"// {p['name']} - {fname}\n"
                      f"// Generated by tools/batches/vimager.py; "
                      f"edit that generator, not this file.\n")
            (folder / fname).write_text(
                header + SHARED + "\n" + body.strip() + "\n",
                encoding="utf-8")
            entry = {"shader": fname}
            if inputs:
                entry["inputs"] = {name: name for name in inputs}
            if idx < len(p["passes"]) - 1:
                entry["target"] = targets[idx]
                if scale:
                    entry["scale"] = scale
            passes.append(entry)
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.vimager.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": desc(p["summary"], p["name"]),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in manifest.get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {_p["id"]: _p["default"] for _p in manifest["params"]
                              if _p["type"] not in ("curve", "gradient", "layerImage", "layer")
                              and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {len(passes)} pass(es)")


if __name__ == "__main__":
    main()
