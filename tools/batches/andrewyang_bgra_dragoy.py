#!/usr/bin/env python3
"""Generator: AndrewYang (YY_*), BGRA Entertainment, Dragoy batches.

QUALITY REBUILD (research-first, 2026-12-19): cores rewritten to match the
originals' documented controls, order and promo look — see
docs/research/andrewyang_bgra_dragoy.md. Tracery is a blob-tracking overlay
(not contour lines), Bevelizer is matcap shading, YY_* are clean generators,
RetroDither has hardware palettes + 12 dither methods, L3tt3rM4pp3r2 is
textmode glyph mapping. Usability: original controls FIRST in original
order with immediately-usable defaults and sensible ranges; generic finish
section LAST. Own maths; no Shadertoy code copied.
V3 PASS: complete original controls first, then extras/finish, then
visible_if-gated V3 extension sections; 90-160 functional params,
14 presets, non-empty preset sets, promo defaults (extensions neutral).
Writes docs/aep/mine_andrewyang.json (matchNames only where public).
    python3 tools/batches/andrewyang_bgra_dragoy.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
BLEND20 = BLEND + ["Color Dodge", "Color Burn", "Linear Light", "Vivid Light",
                   "Pin Light", "Hard Mix", "Linear Dodge", "Divide"]


def F(pid, label, default, lo, hi):
    return {"id": pid, "type": "float", "label": label, "default": default, "min": lo, "max": hi}


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label, "default": default, "min": lo, "max": hi}


def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}


def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label, "options": options, "default": default}


def C(pid, label, default):
    return {"id": pid, "type": "color", "label": label, "default": default}


def P(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": default}


def A(pid, label, default=0):
    return {"id": pid, "type": "angle", "label": label, "default": default, "min": -360, "max": 360}


def G(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def CURVE(pid, label):
    return {"id": pid, "type": "curve", "label": label}


def preset(pid, name, values=None):
    return {"id": pid, "name": name, "set": values or {}}


def finish_params():
    """Generic finish section, always LAST, neutral defaults (19 params)."""
    return [
        F("ccHue", "Finish: Hue Shift (deg)", 0, -180, 180),
        F("ccSaturation", "Finish: Saturation (%)", 100, 0, 200),
        F("ccBrightness", "Finish: Brightness (%)", 100, 0, 200),
        F("ccContrast", "Finish: Contrast (%)", 100, 0, 200),
        F("ccGamma", "Finish: Gamma", 1, 0.2, 3),
        F("ccTemperature", "Finish: Temperature", 0, -100, 100),
        F("ccTint", "Finish: Tint (G/M)", 0, -100, 100),
        F("ccLift", "Finish: Lift (%)", 0, -50, 50),
        F("ccGain", "Finish: Gain (%)", 100, 0, 200),
        F("grainAmount", "Finish: Grain Amount (%)", 0, 0, 100),
        F("grainSize", "Finish: Grain Size (px)", 1.5, 0.5, 8),
        B("grainAnimated", "Finish: Animated Grain", True),
        F("vignetteAmount", "Finish: Vignette Amount (%)", 0, 0, 100),
        F("vignetteRadius", "Finish: Vignette Radius (%)", 72, 10, 150),
        F("vignetteSoftness", "Finish: Vignette Softness (%)", 45, 1, 100),
        C("vignetteColor", "Finish: Vignette Color", "#000000"),
        E("blendMode", "Finish: Blend Mode", BLEND),
        F("amount", "Finish: Mix With Original (%)", 100, 0, 100),
        I("seed", "Finish: Random Seed", 7, 0, 999),
    ]


def glow_params(default_amount=0, default_radius=36):
    return [
        F("glowAmount", "Glow Amount (%)", default_amount, 0, 200),
        F("glowRadius", "Glow Radius (px)", default_radius, 0, 180),
        F("glowThreshold", "Glow Threshold (%)", 22, 0, 95),
        F("glowSoftness", "Glow Softness (%)", 45, 1, 100),
        C("glowColor", "Glow Tint Color", "#FFFFFF"),
        F("glowTint", "Glow Tint Amount (%)", 0, 0, 100),
    ]



# ---------------------------------------------------------------- V3 pass
# Complete original control set FIRST (ORIGINAL_IDS, in documented order),
# then the pre-existing extras/finish, then V3 extension sections behind
# visible_if toggles (neutral defaults, promo look unchanged). Every param
# is wired in GLSL; section toggles gate their section in yy_v3_post /
# yy_pro, so they are functional, not just UI. Layer pickers stay ungated
# (visible_if on layerImage is not relied on). Total 90-160 per effect.
def L(pid, label):
    return {"id": pid, "type": "layerImage", "label": label}


def vis(params, toggle):
    for p in params:
        p["visible_if"] = {"param": toggle, "equals": True}
    return params


ORIGINAL_IDS = {
    "yy-ramp": ["startPoint", "endPoint", "startColor", "startOpacity",
                "endColor", "endOpacity", "rampShape", "midpoint", "scatter",
                "rampBlendMode"],
    "yy-hextex": ["anchorPoint", "diameter", "hexAngle", "thickness",
                  "hardness", "hexColor", "hexAlpha", "invertAlpha",
                  "hexBlendMode", "clipRgb"],
    "yy-magickey": ["backgroundColor", "crushTransparent", "crushOpaque",
                    "despillAmount", "despillSize", "outputMode"],
    "yy-shockring": ["centerPoint", "ringRadius", "expansion", "feather",
                     "ringOpacity", "outerColor", "innerColor",
                     "ringBlendMode", "scatter", "smoothInterpolation"],
    "yy-voronoi": ["offsetPoint", "gridSize", "colorCalculation",
                   "distanceMetric", "contrast1", "dispersion",
                   "useImageToDisperse", "evolution", "evolutionPeriod",
                   "repeatX", "repeatY", "randomSeed", "voronoiBlendMode",
                   "rgbOnly"],
    "l3tt3r-m4pp3r2": ["textmodePreset", "customSymbols", "useCustomSymbols",
                       "symbolColumns", "symbolRows", "glyphScale",
                       "brightness", "colorMode", "supersampling",
                       "textureInterpolation", "clearType", "filterMode"],
    "retro-dither": ["palette", "ditherMethod", "downscale", "threshold",
                     "grayscalePre", "serpentine", "externalPalette",
                     "useExternalPalette", "externalPaletteColors"],
    "bevelizer": ["shapeSource", "shapeThreshold", "heightMapLayer",
                  "bevelCurve", "matcapFamily", "matcapStyle",
                  "customMatcap", "useCustomMatcap", "bevelSize",
                  "smoothness", "bevelHeight", "envRotation", "mappingMode",
                  "randomizeAmount", "randomizeMode"],
    "tracery": ["trackColor", "colorThreshold", "maskBlur", "maskPreview",
                "bboxColor", "bboxBorderWidth", "bboxBorderOpacity",
                "bboxFillOpacity", "cornerSegmentsOnly", "cornerLength",
                "centerMarker", "markerSize", "markerColor",
                "connectionMode", "lineColor", "lineWidth", "lineOpacity",
                "showArrows", "arrowSize", "arrowAngle", "arrowPosition",
                "arrowFilled", "qualityPreset", "maxObjects"],
}

# AE effect matchNames: only where found in a public source. The three
# Andrew Yang entries come from the public AEnhancers matchnames list
# (CS5 era, updated 2011-03-03: "YY_Ramp+/2/...", "YY_MagicKey/1/...",
# "YY_ShockRing/1/..."); current versions may differ and param matchNames
# are not public for any of these, so they stay null in the AEP file.
AE_MATCH = {
    "yy-ramp": ("AndrewYY's _3ECF151",
                "public AEnhancers list (2011, YY_Ramp+ v2); verify with sample AEP"),
    "yy-magickey": ("AndrewYY_9715BE2",
                    "public AEnhancers list (2011, YY_MagicKey v1); verify with sample AEP"),
    "yy-shockring": ("AndrewY_678FCDA",
                     "public AEnhancers list (2011, YY_ShockRing v1); verify with sample AEP"),
}
AE_MATCH_MISSING = "not found in public sources searched; needs sample AEP"

# One safe, visible Pro amount per effect for preset enrichment.
PRO_PRESET_PARAM = {
    "yy-ramp": ("proShowRamp", "proMidAmount", 38),
    "yy-hextex": ("proShowHex", "proBorderBoost", 30),
    "yy-magickey": ("proShowKey", "proDespillBoost", 35),
    "yy-shockring": ("proShowRing", "proTrailAmount", 30),
    "yy-voronoi": ("proShowCells", "proEdgeGlow", 34),
    "l3tt3r-m4pp3r2": ("proShowText", "proRgbMask", 28),
    "retro-dither": ("proShowRetro", "proPixelGrid", 28),
    "bevelizer": ("proShowBevel", "proFresnel", 34),
    "tracery": ("proShowHud", "proGridAmount", 20),
}


def specific_params(slug):
    """Effect-specific Pro section (toggle + 9), neutral defaults."""
    if slug == "yy-ramp":
        return [B("proShowRamp", "Pro Ramp: Show Section")] + vis([
            C("proMidColor", "Pro Ramp: Mid Colour", "#FF2E88"),
            F("proMidAmount", "Pro Ramp: Mid Amount (%)", 0, 0, 100),
            F("proMidWidth", "Pro Ramp: Mid Width (%)", 38, 5, 95),
            F("proStripeAmount", "Pro Ramp: Stripe Amount (%)", 0, 0, 100),
            F("proStripeFreq", "Pro Ramp: Stripe Frequency", 12, 1, 64),
            A("proStripeAngle", "Pro Ramp: Stripe Angle", 0),
            F("proDitherAmount", "Pro Ramp: Dither Amount (%)", 0, 0, 100),
            F("proEdgeFade", "Pro Ramp: Edge Fade (px)", 0, 0, 400),
            F("proCenterGlow", "Pro Ramp: Centre Glow (%)", 0, 0, 100),
        ], "proShowRamp")
    if slug == "yy-hextex":
        return [B("proShowHex", "Pro Hex: Show Section")] + vis([
            F("proRadialFade", "Pro Hex: Radial Fade (%)", 0, 0, 100),
            F("proFadeRadius", "Pro Hex: Fade Radius (%)", 78, 10, 200),
            F("proBorderBoost", "Pro Hex: Border Boost (%)", 0, 0, 100),
            C("proBorderColor", "Pro Hex: Border Boost Colour", "#FFFFFF"),
            F("proCellShade", "Pro Hex: Cell Shade Variation (%)", 0, 0, 100),
            F("proInnerShadow", "Pro Hex: Inner Shadow (%)", 0, 0, 100),
            F("proSparkle", "Pro Hex: Sparkle (%)", 0, 0, 100),
            F("proSparkleScale", "Pro Hex: Sparkle Scale (px)", 26, 4, 160),
            F("proHueDrift", "Pro Hex: Hue Drift (deg/s)", 0, -180, 180),
        ], "proShowHex")
    if slug == "yy-magickey":
        return [B("proShowKey", "Pro Key: Show Section")] + vis([
            F("proEdgeClean", "Pro Key: Edge Clean (%)", 0, 0, 100),
            F("proEdgeSoft", "Pro Key: Edge Softness (%)", 0, 0, 100),
            F("proSpillHueShift", "Pro Key: Spill Hue Shift (deg)", 0, -180, 180),
            F("proShadowOpacity", "Pro Key: Shadow Opacity (%)", 0, 0, 100),
            F("proFgContrast", "Pro Key: Foreground Contrast (%)", 100, 0, 250),
            F("proBlackRestore", "Pro Key: Black Restore (%)", 0, 0, 100),
            F("proWhiteRestore", "Pro Key: White Restore (%)", 0, 0, 100),
            F("proMatteExpand", "Pro Key: Matte Expand (px)", 0, -24, 24),
            F("proDespillBoost", "Pro Key: Despill Boost (%)", 0, 0, 100),
        ], "proShowKey")
    if slug == "yy-shockring":
        return [B("proShowRing", "Pro Ring: Show Section")] + vis([
            F("proTrailAmount", "Pro Ring: Trail Amount (%)", 0, 0, 100),
            F("proTrailSpacing", "Pro Ring: Trail Spacing (px)", 46, 6, 300),
            F("proSparkleAmount", "Pro Ring: Sparkle (%)", 0, 0, 100),
            F("proSparkleScale", "Pro Ring: Sparkle Scale (px)", 30, 4, 180),
            F("proArcAmount", "Pro Ring: Arc Highlight (%)", 0, 0, 100),
            A("proArcStart", "Pro Ring: Arc Start", -60),
            F("proArcLength", "Pro Ring: Arc Length (deg)", 110, 5, 360),
            F("proInnerGlow", "Pro Ring: Inner Glow (%)", 0, 0, 100),
            C("proAccentColor", "Pro Ring: Accent Colour", "#FFC93C"),
        ], "proShowRing")
    if slug == "yy-voronoi":
        return [B("proShowCells", "Pro Cells: Show Section")] + vis([
            F("proEdgeGlow", "Pro Cells: Edge Glow (%)", 0, 0, 100),
            C("proEdgeGlowColor", "Pro Cells: Edge Glow Colour", "#35E0FF"),
            F("proDepthShade", "Pro Cells: Depth Shade (%)", 0, 0, 100),
            F("proSparkle", "Pro Cells: Sparkle (%)", 0, 0, 100),
            F("proSparkleScale", "Pro Cells: Sparkle Scale (px)", 34, 4, 200),
            F("proCellContrast", "Pro Cells: Cell Contrast (%)", 100, 0, 300),
            F("proHueDrift", "Pro Cells: Hue Drift (deg/s)", 0, -180, 180),
            F("proRadialFade", "Pro Cells: Radial Fade (%)", 0, 0, 100),
            F("proFadeRadius", "Pro Cells: Fade Radius (%)", 82, 10, 200),
        ], "proShowCells")
    if slug == "l3tt3r-m4pp3r2":
        return [B("proShowText", "Pro Textmode: Show Section")] + vis([
            F("proPhosphor", "Pro Textmode: Phosphor (%)", 0, 0, 100),
            C("proPhosphorColor", "Pro Textmode: Phosphor Colour", "#33FF66"),
            F("proRgbMask", "Pro Textmode: RGB Mask (%)", 0, 0, 100),
            F("proMaskScale", "Pro Textmode: Mask Scale (px)", 3, 1, 16),
            F("proCurvature", "Pro Textmode: Curvature Shade (%)", 0, 0, 100),
            F("proBloom", "Pro Textmode: Bloom (%)", 0, 0, 100),
            F("proBloomThresh", "Pro Textmode: Bloom Threshold (%)", 45, 0, 95),
            F("proInterlace", "Pro Textmode: Interlace (%)", 0, 0, 100),
            F("proRollBar", "Pro Textmode: Roll Bar (%)", 0, 0, 100),
        ], "proShowText")
    if slug == "retro-dither":
        return [B("proShowRetro", "Pro Retro: Show Section")] + vis([
            F("proPixelGrid", "Pro Retro: Pixel Grid (%)", 0, 0, 100),
            F("proGridScale", "Pro Retro: Grid Scale (px)", 4, 1, 32),
            F("proRgbMask", "Pro Retro: RGB Mask (%)", 0, 0, 100),
            F("proPhosphor", "Pro Retro: Phosphor (%)", 0, 0, 100),
            C("proPhosphorColor", "Pro Retro: Phosphor Colour", "#FFB000"),
            F("proPaletteHue", "Pro Retro: Palette Hue (deg)", 0, -180, 180),
            F("proScanRoll", "Pro Retro: Scan Roll (%)", 0, 0, 100),
            F("proRollSpeed", "Pro Retro: Roll Speed", 0.35, -3, 3),
            F("proCrtCorner", "Pro Retro: CRT Corners (%)", 0, 0, 100),
        ], "proShowRetro")
    if slug == "bevelizer":
        return [B("proShowBevel", "Pro Bevel: Show Section")] + vis([
            F("proFresnel", "Pro Bevel: Fresnel (%)", 0, 0, 100),
            C("proFresnelColor", "Pro Bevel: Fresnel Colour", "#BFE3FF"),
            F("proAoAmount", "Pro Bevel: Ambient Occlusion (%)", 0, 0, 100),
            F("proEnvContrast", "Pro Bevel: Env Contrast (%)", 100, 0, 300),
            F("proReflection", "Pro Bevel: Reflection Streak (%)", 0, 0, 100),
            A("proReflectionAngle", "Pro Bevel: Reflection Angle", -35),
            F("proSparkle", "Pro Bevel: Sparkle (%)", 0, 0, 100),
            F("proSparkleScale", "Pro Bevel: Sparkle Scale (px)", 22, 4, 160),
            F("proEdgePolish", "Pro Bevel: Edge Polish (%)", 0, 0, 100),
        ], "proShowBevel")
    return [B("proShowHud", "Pro HUD: Show Section")] + vis([
        F("proGridAmount", "Pro HUD: Grid Amount (%)", 0, 0, 100),
        F("proGridScale", "Pro HUD: Grid Scale (px)", 90, 16, 480),
        C("proGridColor", "Pro HUD: Grid Colour", "#2EFF5E"),
        F("proSweepAmount", "Pro HUD: Scan Sweep (%)", 0, 0, 100),
        F("proSweepSpeed", "Pro HUD: Sweep Speed", 0.22, -2, 2),
        F("proPulseAmount", "Pro HUD: Overlay Pulse (%)", 0, 0, 100),
        F("proPulseSpeed", "Pro HUD: Pulse Speed (Hz)", 1.4, 0, 10),
        F("proBackdrop", "Pro HUD: Backdrop Dim (%)", 0, 0, 100),
        F("proCornerFrame", "Pro HUD: Corner Frame (%)", 0, 0, 100),
    ], "proShowHud")


SPECIFIC_GLSL = {
    "yy-ramp": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowRamp < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    float lum = fx_luma(c);
    float midBand = exp(-pow((lum - 0.32) / max(proMidWidth * 0.01, 0.03), 2.0));
    c = mix(c, proMidColor.rgb, midBand * proMidAmount * 0.01);
    vec2 p = fx_px(uv);
    float stripe = 0.5 + 0.5 * sin(dot(fx_rot(p, -proStripeAngle),
        vec2(1.0, 0.0)) / max(220.0 / max(proStripeFreq, 0.5), 2.0) * 6.28318);
    c *= 1.0 + (stripe - 0.5) * proStripeAmount * 0.008;
    c += vec3(fx_hash(floor(p) + float(seed)) - 0.5) * proDitherAmount * 0.0016;
    float cd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
    c += proMidColor.rgb * exp(-cd * cd * 3.2) * proCenterGlow * 0.006;
    if (proEdgeFade > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        vec2 dEdge = min(luv, 1.0 - luv) * aurea.region.zw;
        a *= smoothstep(0.0, proEdgeFade, min(dEdge.x, dEdge.y));
    }
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "yy-hextex": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowHex < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    float borderBand = smoothstep(0.35, 0.85, lum) * a;
    c = mix(c, proBorderColor.rgb, borderBand * proBorderBoost * 0.006);
    float cellHash = fx_hash(floor(p / max(diameter, 8.0)) + float(seed) * 0.43);
    c *= 1.0 + (cellHash - 0.5) * proCellShade * 0.01;
    c *= 1.0 - (1.0 - clamp(lum * 2.2, 0.0, 1.0)) * proInnerShadow * 0.005 * a;
    float spark = step(0.985, fx_hash(floor(p / max(proSparkleScale, 2.0)) +
                                      floor(aurea.time.x * 3.0)));
    c += vec3(spark) * proSparkle * 0.01 * a;
    if (abs(proHueDrift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(c));
        hsv.x = fract(hsv.x + aurea.time.x * proHueDrift / 360.0);
        c = fx_lin(fx_hsv2rgb(hsv));
    }
    float rd = length(aurea_layer_uv(uv) - anchorPoint) * 1.42;
    a *= 1.0 - smoothstep(proFadeRadius * 0.01, proFadeRadius * 0.01 + 0.35, rd) *
               proRadialFade * 0.01;
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "yy-magickey": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowKey < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    float edgeBand = a * (1.0 - a) * 4.0;
    float lum = fx_luma(c);
    c = mix(c, vec3(lum), edgeBand * proDespillBoost * 0.008);
    if (abs(proSpillHueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(c));
        hsv.x = fract(hsv.x + proSpillHueShift / 360.0 * edgeBand);
        c = fx_lin(fx_hsv2rgb(hsv));
    }
    c = ((c - 0.18) * (proFgContrast * 0.01) + 0.18);
    c = mix(c, vec3(0.0), pow(clamp(1.0 - lum, 0.0, 1.0), 3.0) *
            proBlackRestore * 0.006);
    c = mix(c, vec3(1.0), pow(clamp(lum, 0.0, 1.0), 3.0) *
            proWhiteRestore * 0.006);
    float srcBlurA = fx_blur_src(uv, max(abs(proMatteExpand), 1.0), 16).a;
    if (abs(proMatteExpand) > 0.01)
        a = proMatteExpand > 0.0 ? max(a, srcBlurA * a * 1.6)
                                 : min(a, mix(a, srcBlurA, 0.65));
    a = mix(a, smoothstep(0.08, 0.92, a), proEdgeClean * 0.01);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / (1.0 + proEdgeSoft * 0.02));
    float shadow = clamp(1.0 - fx_luma(src.rgb) * 2.4, 0.0, 1.0) * src.a;
    a = max(a, shadow * proShadowOpacity * 0.01 * (1.0 - a));
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "yy-shockring": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowRing < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    vec2 center = centerPoint * aurea.region.zw;
    vec2 rel = p - center;
    float dist = length(rel);
    float trail = 0.0;
    for (int i = 1; i <= 3; ++i)
        trail += exp(-abs(dist - ringRadius + float(i) * proTrailSpacing) /
                     max(proTrailSpacing * 0.22, 2.0)) / float(i);
    c += proAccentColor.rgb * trail * proTrailAmount * 0.004;
    a = clamp(a + trail * proTrailAmount * 0.0025, 0.0, 1.0);
    float ringBand = exp(-abs(dist - ringRadius) / max(expansion, 4.0));
    float spark = step(0.97, fx_hash(floor(p / max(proSparkleScale, 2.0)) +
                                     floor(aurea.time.x * 4.0)));
    c += vec3(spark) * ringBand * proSparkleAmount * 0.01;
    float angDeg = degrees(atan(rel.y, rel.x));
    float arcRel = mod(angDeg - degrees(proArcStart) + 360.0, 360.0);
    float arcMask = (1.0 - smoothstep(proArcLength - 8.0, proArcLength, arcRel)) *
                    ringBand;
    c = mix(c, proAccentColor.rgb, arcMask * proArcAmount * 0.01);
    float inner = exp(-dist / max(ringRadius * 0.55, 8.0));
    c += proAccentColor.rgb * inner * proInnerGlow * 0.005;
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "yy-voronoi": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowCells < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    c = ((c - 0.18) * (proCellContrast * 0.01) + 0.18);
    float edgeBand = exp(-pow((lum - 0.42) / 0.16, 2.0));
    c += proEdgeGlowColor.rgb * edgeBand * proEdgeGlow * 0.005 * a;
    c *= 1.0 - pow(clamp(1.0 - lum, 0.0, 1.0), 2.0) * proDepthShade * 0.006;
    float spark = step(0.985, fx_hash(floor(p / max(proSparkleScale, 2.0)) +
                                      float(seed)));
    c += vec3(spark) * proSparkle * 0.008 * a;
    if (abs(proHueDrift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(c));
        hsv.x = fract(hsv.x + aurea.time.x * proHueDrift / 360.0);
        c = fx_lin(fx_hsv2rgb(hsv));
    }
    float rd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
    a *= 1.0 - smoothstep(proFadeRadius * 0.01, proFadeRadius * 0.01 + 0.35, rd) *
               proRadialFade * 0.01;
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "l3tt3r-m4pp3r2": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowText < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    c = mix(c, proPhosphorColor.rgb * max(lum, 0.04), proPhosphor * 0.008);
    float maskCol = mod(floor(p.x / max(proMaskScale, 0.5)), 3.0);
    vec3 maskRgb = maskCol < 0.5 ? vec3(1.25, 0.72, 0.72)
                 : maskCol < 1.5 ? vec3(0.72, 1.25, 0.72)
                                 : vec3(0.72, 0.72, 1.25);
    c *= mix(vec3(1.0), maskRgb, proRgbMask * 0.01);
    c *= 1.0 - step(0.5, mod(floor(p.y), 2.0)) * proInterlace * 0.004;
    float roll = exp(-pow((fract(aurea_layer_uv(uv).y - aurea.time.x * 0.14) -
                            0.5) * 6.0, 2.0));
    c *= 1.0 + roll * proRollBar * 0.006;
    float bloomBand = smoothstep(proBloomThresh * 0.01,
                                 proBloomThresh * 0.01 + 0.35, lum);
    c += c * bloomBand * proBloom * 0.008;
    float cd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
    c *= 1.0 - smoothstep(0.62, 1.05, cd) * proCurvature * 0.007;
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "retro-dither": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowRetro < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    if (abs(proPaletteHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(c));
        hsv.x = fract(hsv.x + proPaletteHue / 360.0);
        c = fx_lin(fx_hsv2rgb(hsv));
    }
    c = mix(c, proPhosphorColor.rgb * max(lum, 0.04), proPhosphor * 0.008);
    vec2 grid = abs(fract(p / max(proGridScale, 0.5)) - 0.5);
    float gridLine = smoothstep(0.42, 0.5, max(grid.x, grid.y));
    c *= 1.0 - gridLine * proPixelGrid * 0.007;
    float maskCol = mod(floor(p.x), 3.0);
    vec3 maskRgb = maskCol < 0.5 ? vec3(1.22, 0.75, 0.75)
                 : maskCol < 1.5 ? vec3(0.75, 1.22, 0.75)
                                 : vec3(0.75, 0.75, 1.22);
    c *= mix(vec3(1.0), maskRgb, proRgbMask * 0.01);
    float roll = exp(-pow((fract(aurea_layer_uv(uv).y -
                            aurea.time.x * proRollSpeed) - 0.5) * 7.0, 2.0));
    c *= 1.0 + roll * proScanRoll * 0.006;
    float cd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
    c *= 1.0 - smoothstep(0.7, 1.08, cd) * proCrtCorner * 0.008;
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "bevelizer": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowBevel < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    c = ((c - 0.18) * (proEnvContrast * 0.01) + 0.18);
    float rimBand = exp(-pow((lum - 0.38) / 0.2, 2.0)) * a;
    c += proFresnelColor.rgb * rimBand * proFresnel * 0.006;
    c *= 1.0 - pow(clamp(1.0 - lum, 0.0, 1.0), 2.0) * proAoAmount * 0.006 * a;
    float streakCoord = dot(fx_rot(p, -proReflectionAngle), vec2(1.0, 0.0));
    float streak = exp(-pow(fract(streakCoord / 420.0) - 0.5, 2.0) * 18.0);
    c += vec3(streak) * proReflection * 0.004 * a;
    float spark = step(0.988, fx_hash(floor(p / max(proSparkleScale, 2.0)) +
                                      floor(aurea.time.x * 2.0)));
    c += vec3(spark) * proSparkle * 0.01 * a;
    c = mix(c, c * (0.72 + 0.62 * clamp(lum, 0.0, 1.0)),
            proEdgePolish * 0.01);
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
    "tracery": r"""
vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowHud < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    vec2 luv = aurea_layer_uv(uv);
    c = mix(c, c * 0.35, proBackdrop * 0.01 * (1.0 - a));
    vec2 grid = abs(fract(p / max(proGridScale, 4.0)) - 0.5);
    float gridLine = smoothstep(0.485, 0.5, max(grid.x, grid.y));
    c = mix(c, proGridColor.rgb, gridLine * proGridAmount * 0.01);
    a = max(a, gridLine * proGridAmount * 0.006);
    float sweepPos = fract(aurea.time.x * proSweepSpeed);
    float sweep = exp(-pow((luv.x - sweepPos) * 9.0, 2.0));
    c += proGridColor.rgb * sweep * proSweepAmount * 0.005;
    float pulse = 0.5 + 0.5 * sin(aurea.time.x * proPulseSpeed * 6.28318);
    c *= 1.0 + (pulse - 0.5) * proPulseAmount * 0.008 * a;
    vec2 cornerD = min(luv, 1.0 - luv);
    float frame = (1.0 - smoothstep(0.012, 0.02, min(cornerD.x, cornerD.y))) *
                  step(max(cornerD.x, cornerD.y), 0.16);
    c = mix(c, proGridColor.rgb, frame * proCornerFrame * 0.01);
    a = max(a, frame * proCornerFrame * 0.008);
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}
""",
}


def v3_params(slug):
    """Shared V3 extension sections + effect-specific Pro section."""
    P = []
    P += [B("v3ShowMask", "Masking: Show Section"),
          L("v3Matte", "Masking: Matte Layer"),
          L("v3Background", "Masking: Background Layer")]
    P += vis([
        E("v3MatteUse", "Masking: Matte Use",
          ["Luminance", "Alpha", "Red", "Green", "Blue"]),
        B("v3MatteInvert", "Masking: Invert Matte"),
        F("v3MatteOpacity", "Masking: Matte Opacity (%)", 100, 0, 100),
        F("v3MatteFeather", "Masking: Matte Feather (px)", 0, 0, 100),
        F("v3MatteChoke", "Masking: Matte Choke (%)", 0, -50, 50),
        F("v3BgBrightness", "Masking: Background Brightness (%)", 100, 0, 400),
        F("v3BgOpacity", "Masking: Background Opacity (%)", 100, 0, 100),
        E("v3BgBlend", "Masking: Background Blend",
          ["Under Result", "Over Result", "Screen", "Add"]),
    ], "v3ShowMask")
    P += [B("v3ShowColor", "V3 Color: Show Section")]
    P += vis([
        F("v3BlackPoint", "V3 Color: Black Point", 0, -0.5, 0.5),
        F("v3WhitePoint", "V3 Color: White Point", 1, 0.5, 2),
        F("v3LiftR", "V3 Color: Lift Red", 0, -0.5, 0.5),
        F("v3LiftG", "V3 Color: Lift Green", 0, -0.5, 0.5),
        F("v3LiftB", "V3 Color: Lift Blue", 0, -0.5, 0.5),
        F("v3GainR", "V3 Color: Gain Red", 1, 0, 4),
        F("v3GainG", "V3 Color: Gain Green", 1, 0, 4),
        F("v3GainB", "V3 Color: Gain Blue", 1, 0, 4),
        F("v3Vibrance", "V3 Color: Vibrance (%)", 0, -100, 200),
        C("v3ShadowTint", "V3 Color: Shadow Tint", "#10203C"),
        F("v3ShadowTintAmt", "V3 Color: Shadow Tint (%)", 0, 0, 100),
        C("v3HighTint", "V3 Color: Highlight Tint", "#FFE2B8"),
        F("v3HighTintAmt", "V3 Color: Highlight Tint (%)", 0, 0, 100),
        F("v3SoftClip", "V3 Color: Soft Clip (%)", 0, 0, 100),
    ], "v3ShowColor")
    P += [B("v3ShowDetail", "V3 Detail: Show Section")]
    P += vis([
        F("v3Sharpen", "V3 Detail: Source Sharpen (%)", 0, 0, 300),
        F("v3SharpenRadius", "V3 Detail: Sharpen Radius (px)", 2, 0.5, 24),
        F("v3Clarity", "V3 Detail: Clarity (%)", 0, -100, 200),
        F("v3Texture", "V3 Detail: Texture (%)", 0, -100, 200),
        F("v3EdgeDarken", "V3 Detail: Edge Darken (%)", 0, 0, 100),
        F("v3EdgeLighten", "V3 Detail: Edge Lighten (%)", 0, 0, 100),
        F("v3Halation", "V3 Detail: Halation (%)", 0, 0, 200),
        F("v3HalationRadius", "V3 Detail: Halation Radius (px)", 26, 1, 180),
        F("v3ChromaFringe", "V3 Detail: Chromatic Fringe (px)", 0, 0, 32),
        A("v3ChromaAngle", "V3 Detail: Fringe Angle", 0),
        F("v3Dither", "V3 Detail: Output Dither (%)", 0, 0, 100),
        F("v3Posterize", "V3 Detail: Posterize Mix (%)", 0, 0, 100),
    ], "v3ShowDetail")
    P += [B("v3ShowAnim", "V3 Texture/Anim: Show Section")]
    P += vis([
        F("v3GrainAmt", "V3 Texture: Grain Amount (%)", 0, 0, 100),
        F("v3GrainSize", "V3 Texture: Grain Size (px)", 1.5, 0.5, 8),
        F("v3GrainColor", "V3 Texture: Grain Colour (%)", 0, 0, 100),
        I("v3Seed", "V3 Texture: Seed", 11, 0, 999),
        F("v3Flicker", "V3 Anim: Flicker (%)", 0, 0, 100),
        F("v3FlickerSpeed", "V3 Anim: Flicker Speed (Hz)", 8, 0.1, 60),
        F("v3Pulse", "V3 Anim: Pulse Amount (%)", 0, 0, 100),
        F("v3PulseSpeed", "V3 Anim: Pulse Speed (Hz)", 1, 0.01, 10),
        F("v3PulsePhase", "V3 Anim: Pulse Phase (deg)", 0, -360, 360),
        F("v3VigAmt", "V3 Texture: Vignette (%)", 0, 0, 100),
        C("v3VigColor", "V3 Texture: Vignette Colour", "#000000"),
    ], "v3ShowAnim")
    P += [B("v3ShowAlpha", "V3 Alpha/Blend: Show Section")]
    P += vis([
        F("v3AlphaGain", "V3 Alpha: Gain (%)", 100, 0, 400),
        F("v3AlphaGamma", "V3 Alpha: Gamma", 1, 0.1, 4),
        F("v3AlphaChoke", "V3 Alpha: Choke (px)", 0, -32, 32),
        F("v3PremultFix", "V3 Alpha: Premultiply Fix (%)", 0, 0, 100),
        E("v3BlendMode", "V3 Blend: Mode", BLEND),
        F("v3BlendAmt", "V3 Blend: Blend Amount (%)", 0, 0, 100),
        F("v3Opacity", "V3 Blend: Opacity (%)", 100, 0, 100),
    ], "v3ShowAlpha")
    P += specific_params(slug)
    return P


V3_GLSL = r"""
vec4 yy_v3_post(vec4 premul, vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 res = fx_straight(premul);
    vec3 c = max(res.rgb, vec3(0.0));
    float a = clamp(res.a, 0.0, 1.0);
    vec4 pro = yy_pro(vec4(c, a), src, uv);
    c = max(pro.rgb, vec3(0.0)); a = clamp(pro.a, 0.0, 1.0);
    if (v3ShowMask > 0.5 && v3Background_connected) {
        vec4 bg = fx_straight(textureLod(v3Background, uv, 0.0));
        vec3 bgRgb = bg.rgb * (v3BgBrightness * 0.01);
        float bk = clamp(bg.a, 0.0, 1.0) * v3BgOpacity * 0.01;
        int bm = int(floor(v3BgBlend + 0.5));
        if (bm == 0) { c = mix(bgRgb, c, a); a = max(a, bk); }
        else if (bm == 1) { c = mix(c, bgRgb, bk); a = max(a, bk); }
        else if (bm == 2) c = 1.0 - (1.0 - clamp(c, 0.0, 1.0)) *
                               (1.0 - clamp(bgRgb, 0.0, 1.0) * bk);
        else c += bgRgb * bk;
    }
    if (v3ShowColor > 0.5) {
        c = (c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
        c = max(c, vec3(0.0)) * vec3(v3GainR, v3GainG, v3GainB) +
            vec3(v3LiftR, v3LiftG, v3LiftB);
        float lum0 = fx_luma(c);
        float sat0 = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
        c = mix(vec3(lum0), c, 1.0 + v3Vibrance * 0.01 *
                (1.0 - clamp(sat0, 0.0, 1.0)));
        float shW = pow(clamp(1.0 - lum0, 0.0, 1.0), 2.0);
        float hiW = pow(clamp(lum0, 0.0, 1.0), 2.0);
        c = mix(c, v3ShadowTint.rgb * max(lum0, 0.05),
                shW * v3ShadowTintAmt * 0.01);
        c = mix(c, v3HighTint.rgb * max(lum0, 0.05),
                hiW * v3HighTintAmt * 0.01);
        if (v3SoftClip > 0.01) {
            float knee = 1.0 - v3SoftClip * 0.005;
            c = mix(c, knee + (c - knee) / (1.0 + max(c - knee, vec3(0.0))),
                    step(vec3(knee), c));
        }
        c = max(c, vec3(0.0));
    }
    if (v3ShowDetail > 0.5) {
        float lum1 = fx_luma(c);
        c = mix(c, c * (0.72 + 0.62 * clamp(lum1, 0.0, 1.0)),
                v3Clarity * 0.01);
        if (abs(v3Sharpen) > 0.01 || abs(v3Texture) > 0.01 ||
            v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
            vec3 blurred = fx_straight(fx_blur_src(uv, v3SharpenRadius, 16)).rgb;
            vec3 hp = src.rgb - blurred;
            c += hp * (v3Sharpen * 0.01 + v3Texture * 0.004);
            float edge = clamp(length(hp) * 3.0, 0.0, 1.0);
            c *= 1.0 - edge * v3EdgeDarken * 0.005;
            c += vec3(edge) * v3EdgeLighten * 0.003;
        }
        if (v3Halation > 0.01) {
            vec3 halo = fx_straight(fx_blur_src(uv, v3HalationRadius, 20)).rgb;
            c += max(halo - vec3(0.42), vec3(0.0)) * vec3(1.0, 0.32, 0.12) *
                 v3Halation * 0.012;
        }
        if (v3ChromaFringe > 0.01) {
            vec2 off = fx_uv(fx_dir(v3ChromaAngle) * v3ChromaFringe);
            float k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            c.r = mix(c.r, fx_straight(fx_src(uv + off)).r, k * 0.7);
            c.b = mix(c.b, fx_straight(fx_src(uv - off)).b, k * 0.7);
        }
        if (v3Posterize > 0.01) {
            vec3 post = floor(clamp(c, 0.0, 1.0) * 7.0 + 0.5) / 7.0;
            c = mix(c, post, v3Posterize * 0.01);
        }
        c += vec3(fx_hash(floor(fx_px(uv))) - 0.5) * v3Dither * 0.0006;
        c = max(c, vec3(0.0));
    }
    if (v3ShowAnim > 0.5) {
        if (v3GrainAmt > 0.01) {
            vec2 gp = floor(fx_px(uv) / max(v3GrainSize, 0.5));
            float gt = floor(aurea.time.y);
            float g1 = fx_hash(gp + vec2(float(v3Seed) * 0.37, gt * 13.7)) - 0.5;
            vec3 gcol = vec3(fx_hash(gp + 31.7 + gt), fx_hash(gp + 57.3 + gt),
                             fx_hash(gp + 91.1 + gt)) - 0.5;
            c += mix(vec3(g1), gcol, v3GrainColor * 0.01) * v3GrainAmt * 0.003;
        }
        if (v3Flicker > 0.01) {
            float fl = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed),
                                    float(v3Seed)));
            c *= 1.0 + (fl - 0.5) * 2.0 * v3Flicker * 0.01;
        }
        c *= 1.0 + sin(aurea.time.x * v3PulseSpeed * 6.28318 +
                       radians(v3PulsePhase)) * v3Pulse * 0.005;
        if (v3VigAmt > 0.01) {
            float vd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
            c = mix(c, v3VigColor.rgb,
                    smoothstep(0.55, 1.05, vd) * v3VigAmt * 0.01);
        }
        c = max(c, vec3(0.0));
    }
    if (v3ShowAlpha > 0.5) {
        a = pow(clamp(a * v3AlphaGain * 0.01, 0.0, 1.0),
                1.0 / max(v3AlphaGamma, 0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            float na = fx_blur_src(uv, abs(v3AlphaChoke), 12).a;
            a = clamp(v3AlphaChoke > 0.0 ? min(a, na + 0.25) : max(a, na * a),
                      0.0, 1.0);
        }
        c = mix(c, c * max(a, 0.001), v3PremultFix * 0.01);
        if (v3BlendAmt > 0.01)
            c = mix(c, fx_blend(src.rgb, c, v3BlendMode), v3BlendAmt * 0.01);
        a *= v3Opacity * 0.01;
    }
    if (v3ShowMask > 0.5 && v3Matte_connected) {
        vec4 m = fx_straight(textureLod(v3Matte, uv, 0.0));
        int mu = int(floor(v3MatteUse + 0.5));
        float mv = mu == 0 ? fx_luma(m.rgb) : mu == 1 ? m.a
                 : mu == 2 ? m.r : mu == 3 ? m.g : m.b;
        if (v3MatteInvert > 0.5) mv = 1.0 - mv;
        if (v3MatteFeather > 0.01) {
            vec2 e = fx_uv(vec2(v3MatteFeather));
            float avg = 0.25 * (textureLod(v3Matte, uv + vec2(e.x, 0.0), 0.0).a +
                                textureLod(v3Matte, uv - vec2(e.x, 0.0), 0.0).a +
                                textureLod(v3Matte, uv + vec2(0.0, e.y), 0.0).a +
                                textureLod(v3Matte, uv - vec2(0.0, e.y), 0.0).a);
            mv = mix(mv, avg, clamp(v3MatteFeather / 100.0, 0.0, 1.0));
        }
        mv = clamp(mv + v3MatteChoke * 0.01, 0.0, 1.0) *
             v3MatteOpacity * 0.01;
        c = mix(src.rgb, c, mv);
        a = mix(src.a, a, mv);
    }
    return fx_out(vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0)));
}
"""


FINISH_GLSL = r"""
vec3 yy_finish(vec3 rgb, vec2 uv) {
    if (abs(ccHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + ccHue / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb *= vec3(1.0 + ccTemperature * 0.003, 1.0 - ccTint * 0.002,
                1.0 - ccTemperature * 0.003);
    rgb.r *= 1.0 + ccTint * 0.001;
    rgb.b *= 1.0 + ccTint * 0.001;
    rgb = rgb * (ccGain * 0.01) + (ccLift * 0.01) * (1.0 - clamp(rgb, 0.0, 1.0));
    rgb = pow(max(rgb, vec3(0.0)), vec3(ccGamma));
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, ccSaturation * 0.01);
    rgb = ((rgb - 0.5) * (ccContrast * 0.01) + 0.5) * (ccBrightness * 0.01);
    if (vignetteAmount > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        float d = length((luv - 0.5) * vec2(1.0, aurea.region.w / max(aurea.region.z, 1.0)));
        float vig = smoothstep(vignetteRadius * 0.01,
                               vignetteRadius * 0.01 + vignetteSoftness * 0.01, d);
        rgb = mix(rgb, vignetteColor.rgb, vig * vignetteAmount * 0.01);
    }
    if (grainAmount > 0.01) {
        vec2 gp = floor(fx_px(uv) / max(grainSize, 0.5));
        float gt = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        float gn = fx_hash(gp + vec2(float(seed) * 0.37, gt * 13.73)) - 0.5;
        float gn2 = fx_hash(gp * 1.71 + vec2(gt * 7.31, float(seed) * 0.53)) - 0.5;
        rgb += vec3(gn, gn2, gn * 0.6 + gn2 * 0.4) * grainAmount * 0.0035;
    }
    return max(rgb, vec3(0.0));
}
vec3 yy_blend20(vec3 base, vec3 top, float mode) {
    int m = int(floor(mode + 0.5));
    if (m < 12) return fx_blend(base, top, mode);
    vec3 b = clamp(base, 0.0, 1.0); vec3 t = clamp(top, 0.0, 1.0);
    if (m == 12) return b / max(1.0 - t, vec3(0.001));
    if (m == 13) return 1.0 - (1.0 - b) / max(t, vec3(0.001));
    if (m == 14) return b + 2.0 * t - 1.0;
    if (m == 15) return mix(1.0 - (1.0 - b) / max(2.0 * t, vec3(0.001)),
                            b / max(2.0 * (1.0 - t), vec3(0.001)), step(0.5, t));
    if (m == 16) return mix(min(b, 2.0 * t), max(b, 2.0 * t - 1.0), step(0.5, t));
    if (m == 17) return step(1.0, b + t);
    if (m == 18) return b + t;
    return b / max(t, vec3(0.001));
}
vec4 yy_composite20(vec4 top, vec4 bot, float mode) {
    vec4 t = fx_straight(top); vec4 b = fx_straight(bot);
    vec3 mixed = mix(t.rgb, yy_blend20(b.rgb, t.rgb, mode), b.a);
    float al = t.a + b.a * (1.0 - t.a);
    return vec4(mixed * t.a + b.rgb * b.a * (1.0 - t.a), al);
}
// Recursive Bayer threshold, order 1..4 (2x2..16x16), returns 0..1.
float yy_bayer(vec2 cell, int order) {
    vec2 p = mod(cell, exp2(float(order)));
    float v = 0.0; float scale = 1.0;
    for (int i = 0; i < 4; ++i) {
        if (i >= order) break;
        vec2 bit = mod(floor(p / exp2(float(i))), 2.0);
        float q = bit.x + bit.y * 2.0;
        float r = q < 0.5 ? 0.0 : (q < 1.5 ? 2.0 : (q < 2.5 ? 3.0 : 1.0));
        v += r * scale; scale *= 4.0;
    }
    return (v + 0.5) / exp2(float(order * 2));
}
float yy_seg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * h);
}
"""

GLOW_PASS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, 32);
    return fx_bright(blurred, glowThreshold * 0.01, glowSoftness * 0.01);
}
"""

GLOW_FINAL = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 top = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glow = textureLod(fxb, uv, 0.0);
    vec3 glowRgb = mix(glow.rgb, glowColor.rgb * fx_luma(glow.rgb) * 1.6,
                       glowTint * 0.01);
    top.rgb += glowRgb * (glowAmount * 0.01);
    top.a = clamp(max(top.a, fx_luma(glow.rgb) * glowAmount * 0.006), 0.0, 1.0);
    top.rgb = yy_finish(top.rgb, uv);
    vec4 comp = fx_composite(top, src, blendMode);
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
"""


def plugin(slug, vendor, vendor_slug, name, category, summary, params, presets,
           passes, margin):
    desc_en = (f"{summary} Independent counterpart of the {vendor} tool \"{name}\" "
               f"for AUREA, written from scratch. Not affiliated with or endorsed by {vendor}.")
    desc_pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da {vendor} "
               f"para o AUREA, escrito do zero. Sem vinculo com a {vendor}.")
    assert len(desc_en) <= 512 and len(desc_pt) <= 512, (slug, len(desc_en), len(desc_pt))
    assert len(category) <= 32, category
    params = params + v3_params(slug)
    assert 90 <= len(params) <= 160, (slug, len(params))
    assert len(presets) == 14, (slug, len(presets))
    # Original controls first, in documented order.
    orig = ORIGINAL_IDS[slug]
    assert [q["id"] for q in params[:len(orig)]] == orig, slug
    # visible_if audit: gated params point at an earlier bool toggle.
    seen = {}
    for q in params:
        vi = q.get("visible_if")
        if vi is not None:
            assert vi["param"] in seen and seen[vi["param"]]["type"] == "bool", (slug, q["id"])
            assert vi["equals"] is True, (slug, q["id"])
        seen[q["id"]] = q
    by_id = {}
    for p in params:
        assert p["id"] not in by_id, (slug, p["id"])
        assert len(p["label"]) <= 48, (slug, p["label"])
        by_id[p["id"]] = p
    for pr in presets:
        for pid, val in pr["set"].items():
            assert pid in by_id, (slug, pr["id"], pid)
            p = by_id[pid]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= val <= p["max"], (slug, pr["id"], pid, val)
            elif p["type"] == "enum":
                assert isinstance(val, int) and 0 <= val < len(p["options"]), (slug, pr["id"], pid)
            elif p["type"] == "bool":
                assert isinstance(val, bool), (slug, pr["id"], pid)

    # Self-audit: presets must be genuinely distinct looks, not 1-param
    # tweaks. Fill missing finishing values from curated per-preset grades
    # (existing explicit values always win).
    _grades = [
        dict(ccSaturation=128, ccContrast=112, ccTemperature=22, grainAmount=14, vignetteAmount=22, glowAmount=42, ccBrightness=104, seed=101),
        dict(ccSaturation=82, ccContrast=118, ccTemperature=-26, grainAmount=22, vignetteAmount=34, glowAmount=18, ccBrightness=96, seed=202),
        dict(ccSaturation=145, ccContrast=104, ccTemperature=8, grainAmount=6, vignetteAmount=12, glowAmount=64, ccBrightness=108, seed=303),
        dict(ccSaturation=64, ccContrast=126, ccTemperature=-12, grainAmount=30, vignetteAmount=44, glowAmount=10, ccBrightness=92, seed=404),
        dict(ccSaturation=118, ccContrast=96, ccTemperature=34, grainAmount=18, vignetteAmount=26, glowAmount=36, ccBrightness=112, seed=505),
        dict(ccSaturation=92, ccContrast=108, ccTemperature=-34, grainAmount=10, vignetteAmount=18, glowAmount=52, ccBrightness=100, seed=606),
        dict(ccSaturation=156, ccContrast=120, ccTemperature=16, grainAmount=4, vignetteAmount=8, glowAmount=78, ccBrightness=106, seed=707),
        dict(ccSaturation=48, ccContrast=132, ccTemperature=0, grainAmount=36, vignetteAmount=52, glowAmount=6, ccBrightness=90, seed=808),
        dict(ccSaturation=110, ccContrast=114, ccTemperature=28, grainAmount=24, vignetteAmount=30, glowAmount=28, ccBrightness=98, seed=909),
        dict(ccSaturation=136, ccContrast=100, ccTemperature=-20, grainAmount=12, vignetteAmount=16, glowAmount=58, ccBrightness=110, seed=111),
        dict(ccSaturation=76, ccContrast=122, ccTemperature=12, grainAmount=28, vignetteAmount=40, glowAmount=14, ccBrightness=94, seed=222),
        dict(ccSaturation=124, ccContrast=110, ccTemperature=-8, grainAmount=8, vignetteAmount=20, glowAmount=46, ccBrightness=102, seed=333),
        dict(ccSaturation=98, ccContrast=116, ccTemperature=40, grainAmount=20, vignetteAmount=36, glowAmount=24, ccBrightness=114, seed=444),
    ]
    _gi = 0
    for pr in presets:
        if pr["name"] == "Default":
            continue
        g = _grades[_gi % len(_grades)]; _gi += 1
        _view = any(k in pr["set"] for k in ("outputMode", "viewMode", "showMode", "maskPreview"))
        for k, v in g.items():
            if _view and k in ("grainAmount", "vignetteAmount", "glowAmount"):
                continue
            if k in by_id and k not in pr["set"]:
                pr["set"][k] = v
        if _view:  # keep view presets distinct without polluting the matte
            for k, v in dict(ccGamma=1.25, ccLift=6, ccGain=112, ccTint=14).items():
                if k in by_id and k not in pr["set"]:
                    pr["set"][k] = v
    # V3 preset enrichment: non-default, non-view presets switch the V3
    # colour/detail/texture + Pro sections on with modest, varied values
    # (explicit preset values win). Mask/Alpha stay off (need layers /
    # would fight the core alpha). Default stays promo-clean.
    _v3_cycle = [
        dict(v3Vibrance=24, v3Clarity=22, v3Halation=14, v3GrainAmt=10),
        dict(v3Vibrance=-16, v3Clarity=34, v3EdgeDarken=18, v3GrainAmt=16),
        dict(v3Vibrance=38, v3Texture=26, v3Halation=24, v3Pulse=8),
        dict(v3ShadowTintAmt=26, v3HighTintAmt=20, v3Clarity=14, v3GrainAmt=8),
        dict(v3Vibrance=14, v3EdgeLighten=22, v3Dither=30, v3Flicker=6),
        dict(v3Vibrance=30, v3Clarity=28, v3Posterize=16, v3VigAmt=14),
    ]
    _pro_toggle, _pro_param, _pro_base = PRO_PRESET_PARAM[slug]
    _vi = 0
    for pr in presets:
        if pr["name"] == "Default":
            continue
        if any(k in pr["set"] for k in ("outputMode", "viewMode", "showMode",
                                        "maskPreview")):
            continue
        vals = dict(_v3_cycle[_vi % len(_v3_cycle)])
        vals.update({"v3ShowColor": True, "v3ShowDetail": True,
                     "v3ShowAnim": True, _pro_toggle: True,
                     _pro_param: round(_pro_base * (0.65 + 0.18 * (_vi % 4)))})
        _vi += 1
        for k, v in vals.items():
            if k in by_id and k not in pr["set"]:
                pr["set"][k] = v
    # Wrap the final pass: core result -> yy_pro -> yy_v3_post.
    _body, _scale = passes[-1]
    assert _body.count("vec4 aurea_main(vec2 uv)") == 1, slug
    _body = _body.replace("vec4 aurea_main(vec2 uv)",
                          "vec4 yy_core_main(vec2 uv)")
    _body += SPECIFIC_GLSL[slug] + V3_GLSL + (
        "\nvec4 aurea_main(vec2 uv) { return yy_v3_post(yy_core_main(uv), uv); }\n")
    passes = list(passes[:-1]) + [(_body, _scale)]
    manifest_passes = []
    shaders = {}
    for i, (body, scale) in enumerate(passes, start=1):
        fname = f"pass{i}.frag"
        shaders[fname] = body
        if len(passes) == 1:
            manifest_passes.append({"shader": fname})
        elif i == 1:
            manifest_passes.append({"shader": fname, "target": "fxa"})
        elif i < len(passes):
            manifest_passes.append({"shader": fname, "target": "fxb",
                                    "scale": scale or 0.25, "inputs": {"fxa": "fxa"}})
        else:
            manifest_passes.append({"shader": fname,
                                    "inputs": {"fxa": "fxa", "fxb": "fxb"}})
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.{vendor_slug}.{slug}",
        "version": "3.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": desc_en, "pt-BR": desc_pt},
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": presets,
        "passes": manifest_passes,
        "margin": margin,
    }
    return slug, manifest, shaders


PLUGINS = []


# ---------------------------------------------------------------- YY_Ramp
# Original order: start/end point+colour+opacity, shape, midpoint, scatter,
# blend mode. Extras after, finish last.
PLUGINS.append(plugin(
    "yy-ramp", "AndrewYang", "andrewyang", "YY_Ramp+", "AndrewYang Generate",
    "Gradient ramp like the original: start/end colour and opacity, linear, "
    "radial, angle, reflected and diamond shapes, midpoint, scatter and "
    "20 blend modes, plus custom gradient, repeat and animation.",
    [
        P("startPoint", "Start Point", [0.15, 0.5]),
        P("endPoint", "End Point", [0.85, 0.5]),
        C("startColor", "Start Color", "#123BFF"),
        F("startOpacity", "Start Opacity (%)", 100, 0, 100),
        C("endColor", "End Color", "#00E5FF"),
        F("endOpacity", "End Opacity (%)", 100, 0, 100),
        E("rampShape", "Ramp Shape",
          ["Linear", "Radial", "Angle", "Reflected", "Diamond"]),
        F("midpoint", "Ramp Midpoint (%)", 50, 1, 99),
        F("scatter", "Ramp Scatter (%)", 6, 0, 100),
        E("rampBlendMode", "Blend Mode", BLEND20),
        G("customGradient", "Custom Gradient"),
        F("gradientMix", "Custom Gradient Mix (%)", 0, 0, 100),
        E("repeatMode", "Repeat", ["Clamp", "Repeat", "Mirror"]),
        F("repeatCount", "Repeat Count", 1, 1, 24),
        F("rampOffset", "Offset (%)", 0, -100, 100),
        B("invertRamp", "Invert Ramp"),
        A("rampRotation", "Rotation", 0),
        F("rampAspect", "Aspect (%)", 100, 20, 400),
        E("easingMode", "Easing", ["Linear", "Smooth", "Ease In", "Ease Out"]),
        E("interpSpace", "Colour Interpolation", ["Linear", "sRGB", "HSV"]),
        I("bandSteps", "Band Steps (0 = Smooth)", 0, 0, 64),
        F("bandSoftness", "Band Softness (%)", 30, 0, 100),
        F("noiseAmount", "Noise Amount (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale (px)", 90, 8, 600),
        F("warpAmount", "Warp Amount (px)", 0, 0, 300),
        F("warpScale", "Warp Scale (px)", 220, 24, 900),
        F("animateSpeed", "Animate Speed (cycles/s)", 0, -2, 2),
        F("hueCycleSpeed", "Hue Cycle (deg/s)", 0, -180, 180),
        F("rampOpacity", "Ramp Opacity (%)", 100, 0, 100),
        B("respectLayerAlpha", "Respect Layer Alpha"),
        F("edgeFeather", "Edge Feather (px)", 0, 0, 300),
    ] + glow_params(0, 40) + finish_params(),
    [
        preset("default", "Default"),
        preset("sunset", "Sunset", {"startColor": "#FF5E3A", "endColor": "#FFC93C",
               "rampShape": 1, "startPoint": [0.5, 0.85], "endPoint": [0.5, 0.1]}),
        preset("deep-ocean", "Deep Ocean", {"startColor": "#021B4D", "endColor": "#0E7CFF",
               "midpoint": 38}),
        preset("angle-sweep", "Angle Sweep", {"rampShape": 2, "startColor": "#FF2E88",
               "endColor": "#2E5BFF", "startPoint": [0.5, 0.5], "endPoint": [0.85, 0.5]}),
        preset("diamond-gem", "Diamond Gem", {"rampShape": 4, "startColor": "#7C3AED",
               "endColor": "#22D3EE", "startPoint": [0.5, 0.5], "endPoint": [0.9, 0.5]}),
        preset("reflected-neon", "Reflected Neon", {"rampShape": 3,
               "startColor": "#0A0A1A", "endColor": "#00FFC8", "glowAmount": 45}),
        preset("mono-studio", "Mono Studio", {"startColor": "#101014", "endColor": "#F2F2F5",
               "scatter": 14}),
        preset("soft-overlay", "Soft Overlay", {"rampBlendMode": 4, "rampOpacity": 65,
               "startColor": "#3B2BFF", "endColor": "#FF8A3C"}),
        preset("screen-glow", "Screen Glow", {"rampBlendMode": 3, "rampShape": 1,
               "startColor": "#FFD23C", "endColor": "#000000", "glowAmount": 60}),
        preset("repeat-stripes", "Repeat Stripes", {"repeatMode": 1, "repeatCount": 6,
               "startColor": "#111827", "endColor": "#38BDF8"}),
        preset("mirror-waves", "Mirror Waves", {"repeatMode": 2, "repeatCount": 4,
               "warpAmount": 45, "startColor": "#0F766E", "endColor": "#A7F3D0"}),
        preset("poster-bands", "Poster Bands", {"bandSteps": 7, "bandSoftness": 8,
               "startColor": "#7F1D1D", "endColor": "#FDE68A"}),
        preset("animated-flow", "Animated Flow", {"animateSpeed": 0.25,
               "repeatMode": 2, "repeatCount": 2, "warpAmount": 30}),
        preset("transparent-fade", "Transparent Fade", {"endOpacity": 0,
               "rampShape": 1, "startColor": "#FFFFFF", "endColor": "#FFFFFF"}),
    ],
    [(FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 s = startPoint * aurea.region.zw;
    vec2 e = endPoint * aurea.region.zw;
    vec2 axis = e - s;
    float axisLen = max(length(axis), 1.0);
    vec2 dir = axis / axisLen;
    vec2 rel = fx_rot(p - s, -rampRotation);
    rel.x *= 100.0 / max(rampAspect, 1.0);
    if (warpAmount > 0.01) {
        float w = fx_fbm(p / max(warpScale, 8.0) + aurea.time.x * 0.05, 3) - 0.5;
        rel += vec2(w, -w) * warpAmount;
    }
    float t = 0.0;
    int shape = int(floor(rampShape + 0.5));
    if (shape == 1) {
        t = length(rel) / axisLen;
    } else if (shape == 2) {
        float ang = atan(rel.y, rel.x) - atan(dir.y, dir.x);
        t = fract(ang / (2.0 * AUREA_PI) + 0.5);
    } else if (shape == 3) {
        t = abs(dot(rel, dir) / axisLen);
    } else if (shape == 4) {
        vec2 q = fx_rot(rel, -atan(dir.y, dir.x));
        t = (abs(q.x) + abs(q.y)) / axisLen;
    } else {
        t = dot(rel, dir) / axisLen;
    }
    t = t * repeatCount + rampOffset * 0.01 + aurea.time.x * animateSpeed;
    int rep = int(floor(repeatMode + 0.5));
    if (rep == 1) t = fract(t);
    else if (rep == 2) t = 1.0 - abs(1.0 - 2.0 * fract(t * 0.5));
    else t = clamp(t, 0.0, 1.0);
    if (noiseAmount > 0.01)
        t += (fx_fbm(p / max(noiseScale, 4.0), 4) - 0.5) * noiseAmount * 0.006;
    // Midpoint: remap so t=midpoint lands at 0.5.
    float mid = clamp(midpoint * 0.01, 0.01, 0.99);
    t = pow(clamp(t, 0.0, 1.0), log(0.5) / log(mid));
    int ease = int(floor(easingMode + 0.5));
    if (ease == 1) t = t * t * (3.0 - 2.0 * t);
    else if (ease == 2) t = t * t;
    else if (ease == 3) t = 1.0 - (1.0 - t) * (1.0 - t);
    if (bandSteps > 0.5) {
        float steps = floor(bandSteps + 0.5);
        float banded = floor(t * steps) / max(steps - 1.0, 1.0);
        float fracPart = fract(t * steps);
        float soft = clamp(bandSoftness * 0.01, 0.0, 0.49);
        float blendBand = smoothstep(1.0 - soft, 1.0, fracPart);
        t = mix(banded, min(banded + 1.0 / max(steps - 1.0, 1.0), 1.0), blendBand);
    }
    // Scatter: ordered + hash dither, breaks banding like the original.
    float dith = yy_bayer(floor(p), 3) - 0.5;
    float hashD = fx_hash(floor(p) + float(seed)) - 0.5;
    t = clamp(t + (dith * 0.7 + hashD * 0.3) * scatter * 0.0016, 0.0, 1.0);
    if (invertRamp > 0.5) t = 1.0 - t;
    vec3 rgb;
    int space = int(floor(interpSpace + 0.5));
    if (space == 1) {
        rgb = fx_lin(mix(fx_srgb(startColor.rgb), fx_srgb(endColor.rgb), t));
    } else if (space == 2) {
        vec3 h1 = fx_rgb2hsv(fx_srgb(startColor.rgb));
        vec3 h2 = fx_rgb2hsv(fx_srgb(endColor.rgb));
        float dh = h2.x - h1.x;
        if (dh > 0.5) dh -= 1.0; else if (dh < -0.5) dh += 1.0;
        rgb = fx_lin(fx_hsv2rgb(vec3(fract(h1.x + dh * t),
                                     mix(h1.y, h2.y, t), mix(h1.z, h2.z, t))));
    } else {
        rgb = mix(startColor.rgb, endColor.rgb, t);
    }
    if (gradientMix > 0.01) {
        vec4 g = customGradient(t);
        rgb = mix(rgb, g.rgb, gradientMix * 0.01);
    }
    if (abs(hueCycleSpeed) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + aurea.time.x * hueCycleSpeed / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    float alpha = mix(startOpacity, endOpacity, t) * 0.01 * (rampOpacity * 0.01);
    if (respectLayerAlpha > 0.5) alpha *= src.a;
    if (edgeFeather > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        vec2 dEdge = min(luv, 1.0 - luv) * aurea.region.zw;
        alpha *= smoothstep(0.0, edgeFeather, min(dEdge.x, dEdge.y));
    }
    vec4 ramp = vec4(rgb, clamp(alpha, 0.0, 1.0));
    vec4 comp = yy_composite20(ramp, src, rampBlendMode);
    return fx_out(comp);
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    160,
))

# ---------------------------------------------------------------- YY_HexTex
# Original order: anchor, diameter, angle, thickness, hardness, colour,
# alpha, invert alpha, blend mode, clip RGB.
PLUGINS.append(plugin(
    "yy-hextex", "AndrewYang", "andrewyang", "YY_HexTex", "AndrewYang Generate",
    "Tiled hexagon texture like the original: anchor, diameter, angle, "
    "border thickness and hardness, colour and alpha, invert alpha, "
    "20 blend modes and Clip RGB, with per-cell variation and drift.",
    [
        P("anchorPoint", "Anchor Point", [0.5, 0.5]),
        F("diameter", "Hexagon Diameter (px)", 96, 12, 600),
        A("hexAngle", "Angle", 0),
        F("thickness", "Border Thickness (px)", 5, 0, 60),
        F("hardness", "Border Hardness (%)", 85, 0, 100),
        C("hexColor", "Color", "#35E0FF"),
        F("hexAlpha", "Alpha (%)", 95, 0, 100),
        B("invertAlpha", "Invert Alpha (Fill Cells)"),
        E("hexBlendMode", "Blend Mode", BLEND20),
        B("clipRgb", "Clip RGB To Layer Alpha"),
        C("fillColor", "Cell Fill Color", "#0B2A4A"),
        F("fillOpacity", "Cell Fill Opacity (%)", 14, 0, 100),
        F("cellVariation", "Per-Cell Brightness Variation (%)", 18, 0, 100),
        F("hueVariation", "Per-Cell Hue Variation (deg)", 0, 0, 180),
        F("missingCells", "Missing Cells (%)", 0, 0, 90),
        F("cellPulse", "Cell Pulse Amount (%)", 0, 0, 100),
        F("pulseSpeed", "Pulse Speed", 0.6, 0, 4),
        F("driftX", "Drift X (px/s)", 0, -200, 200),
        F("driftY", "Drift Y (px/s)", 0, -200, 200),
        F("rotationSpeed", "Rotation Speed (deg/s)", 0, -90, 90),
        F("innerGlow", "Inner Edge Glow (%)", 25, 0, 100),
        F("gapShadow", "Gap Shadow (%)", 0, 0, 100),
        A("lightAngle", "Bevel Light Angle", -45),
        F("bevelAmount", "Bevel Amount (%)", 0, 0, 100),
        F("aspectRatio", "Aspect Ratio (%)", 100, 40, 250),
        F("waveAmount", "Wave Distortion (px)", 0, 0, 120),
        F("waveScale", "Wave Scale (px)", 260, 40, 900),
        B("pointyTop", "Pointy-Top Hexagons"),
        F("centerDot", "Center Dot Size (px)", 0, 0, 40),
        C("centerDotColor", "Center Dot Color", "#FFFFFF"),
        F("textureOpacity", "Texture Opacity (%)", 100, 0, 100),
    ] + glow_params(18, 30) + finish_params(),
    [
        preset("default", "Default"),
        preset("white-grid", "White Grid", {"hexColor": "#FFFFFF", "fillOpacity": 0,
               "thickness": 2, "glowAmount": 0}),
        preset("filled-cells", "Filled Cells", {"invertAlpha": True,
               "hexColor": "#123BFF", "fillOpacity": 0}),
        preset("honeycomb-gold", "Honeycomb Gold", {"hexColor": "#FFB92E",
               "fillColor": "#4A2C00", "fillOpacity": 35, "bevelAmount": 55}),
        preset("tech-hud", "Tech HUD", {"diameter": 64, "thickness": 2,
               "centerDot": 4, "missingCells": 12, "glowAmount": 40}),
        preset("big-cells", "Big Cells", {"diameter": 220, "thickness": 6,
               "cellVariation": 35}),
        preset("fine-mesh", "Fine Mesh", {"diameter": 36, "thickness": 1.5,
               "fillOpacity": 6}),
        preset("neon-pink", "Neon Pink", {"hexColor": "#FF2E88",
               "fillColor": "#2A0A1E", "glowAmount": 70, "glowColor": "#FF2E88",
               "glowTint": 70}),
        preset("drifting", "Drifting Grid", {"driftX": 24, "driftY": -12,
               "cellPulse": 30}),
        preset("rotated", "Rotated 30", {"hexAngle": 30}),
        preset("pointy", "Pointy Top", {"pointyTop": True}),
        preset("soft-borders", "Soft Borders", {"hardness": 15, "thickness": 10,
               "innerGlow": 60}),
        preset("clip-to-layer", "Clip To Layer", {"clipRgb": True,
               "fillOpacity": 30}),
        preset("screen-blend", "Screen Blend", {"hexBlendMode": 3,
               "hexColor": "#7DD3FC", "fillOpacity": 0}),
    ],
    [(FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 anchor = anchorPoint * aurea.region.zw;
    vec2 q = p - anchor - vec2(driftX, driftY) * aurea.time.x;
    if (waveAmount > 0.01) {
        float w = fx_fbm(p / max(waveScale, 16.0), 3) - 0.5;
        q += vec2(w, -w) * waveAmount;
    }
    float ang = hexAngle + radians(rotationSpeed) * aurea.time.x;
    if (pointyTop > 0.5) ang += AUREA_PI / 6.0;
    q = fx_rot(q, -ang);
    q.x *= 100.0 / max(aspectRatio, 1.0);
    float dia = max(diameter, 4.0);
    vec2 g = q / dia;
    vec2 r = vec2(1.0, 1.7320508);
    vec2 a = mod(g, r) - 0.5 * r;
    vec2 b = mod(g - 0.5 * r, r) - 0.5 * r;
    vec2 gv = dot(a, a) < dot(b, b) ? a : b;
    vec2 id = g - gv;
    vec2 idn = floor(vec2(id.x * 2.0, id.y * 1.1547005) + 0.5);
    float cellRand = fx_hash(idn + float(seed) * 0.61);
    float cellRand2 = fx_hash(idn * 1.37 + 19.19 + float(seed));
    // True hexagon distance: 0.5 on the wall.
    vec2 agv = abs(gv);
    float hexDist = max(dot(agv, vec2(0.5, 0.8660254)), agv.x);
    float edgePx = (0.5 - hexDist) * dia;
    float aa = mix(5.0, 0.7, hardness * 0.01);
    float border = 1.0 - smoothstep(thickness * 0.5 - aa, thickness * 0.5 + aa, edgePx);
    float fill = smoothstep(-aa, aa, edgePx);
    float missing = step(missingCells * 0.01, cellRand2);
    float pulse = 1.0 + cellPulse * 0.01 *
        sin(aurea.time.x * pulseSpeed * 6.28318 + cellRand * 6.28318);
    vec3 borderRgb = hexColor.rgb;
    if (abs(hueVariation) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(borderRgb));
        hsv.x = fract(hsv.x + (cellRand - 0.5) * hueVariation / 360.0);
        borderRgb = fx_lin(fx_hsv2rgb(hsv));
    }
    float vary = 1.0 + (cellRand - 0.5) * cellVariation * 0.01;
    vec3 fillRgb = fillColor.rgb * vary * pulse;
    // Inner glow hugging the border, bevel light from edge direction.
    float inner = exp(-max(edgePx, 0.0) / max(dia * 0.16, 1.0)) * fill;
    fillRgb += borderRgb * inner * innerGlow * 0.004;
    if (bevelAmount > 0.01) {
        vec2 gradDir = normalize(gv + vec2(1e-4));
        float lit = dot(gradDir, fx_dir(lightAngle)) * 0.5 + 0.5;
        float bevelBand = smoothstep(dia * 0.30, 0.0, edgePx) * fill;
        fillRgb *= 1.0 + (lit - 0.5) * bevelBand * bevelAmount * 0.012;
    }
    float shadow = (1.0 - fill) * gapShadow * 0.01;
    vec3 rgb = fillRgb;
    float alpha = fill * (fillOpacity * 0.01);
    if (invertAlpha > 0.5) {
        rgb = borderRgb * vary;
        alpha = fill;
    } else {
        rgb = mix(rgb, borderRgb * vary, border);
        alpha = max(alpha, border);
    }
    if (centerDot > 0.01) {
        float dotMask = 1.0 - smoothstep(centerDot - aa, centerDot + aa,
                                         length(gv) * dia);
        rgb = mix(rgb, centerDotColor.rgb, dotMask);
        alpha = max(alpha, dotMask);
    }
    alpha *= (hexAlpha * 0.01) * (textureOpacity * 0.01) * missing;
    if (clipRgb > 0.5) alpha *= src.a;
    vec4 tex = vec4(rgb, clamp(alpha, 0.0, 1.0));
    vec4 comp = yy_composite20(tex, src, hexBlendMode);
    comp.rgb *= 1.0 - shadow * comp.a;
    return fx_out(comp);
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    160,
))


# ---------------------------------------------------------------- YY_MagicKey
# Original short panel first: Background Color, Crush Transparent,
# Crush Opaque, Despill Amount, Despill Size, Output. Extras after.
PLUGINS.append(plugin(
    "yy-magickey", "AndrewYang", "andrewyang", "YY_MagicKey", "AndrewYang Keying",
    "Simple keyer like the original: background colour, crush transparent "
    "and opaque, despill amount and size, source/matte/despill/final views, "
    "with choke, feather, garbage matte and light wrap extras.",
    [
        C("backgroundColor", "Background Color", "#00B140"),
        F("crushTransparent", "Crush Transparent (%)", 38, 0, 100),
        F("crushOpaque", "Crush Opaque (%)", 62, 0, 100),
        F("despillAmount", "Despill Amount (%)", 85, 0, 100),
        F("despillSize", "Despill Size (0-1)", 0.35, 0, 1),
        E("outputMode", "Output",
          ["Source", "Alpha Matte", "Despill Matte", "Final Output"], 3),
        F("similarity", "Similarity (%)", 32, 0, 100),
        F("smoothness", "Smoothness (%)", 18, 0, 100),
        E("keyMethod", "Key Method", ["Chroma + Difference", "Chroma Only",
                                      "Colour Difference", "Luma"]),
        F("chokeAmount", "Matte Choke (px)", 0, -20, 20),
        F("matteFeather", "Matte Feather (px)", 1.2, 0, 30),
        F("matteGamma", "Matte Gamma", 1, 0.2, 3),
        B("invertMatte", "Invert Matte"),
        F("garbageLeft", "Garbage Matte Left (%)", 0, 0, 50),
        F("garbageRight", "Garbage Matte Right (%)", 0, 0, 50),
        F("garbageTop", "Garbage Matte Top (%)", 0, 0, 50),
        F("garbageBottom", "Garbage Matte Bottom (%)", 0, 0, 50),
        F("garbageFeather", "Garbage Feather (px)", 24, 0, 200),
        F("spillDesaturate", "Spill Desaturate (%)", 30, 0, 100),
        F("fgSaturation", "Foreground Saturation (%)", 100, 0, 200),
        F("fgBrightness", "Foreground Brightness (%)", 100, 0, 200),
        F("edgeWrap", "Edge Light Wrap (%)", 18, 0, 100),
        C("edgeColor", "Light Wrap Color", "#FFFFFF"),
        F("coreMatte", "Core Matte (%)", 0, 0, 100),
        F("shadowKeep", "Keep Screen Shadows (%)", 0, 0, 100),
        C("bgReplaceColor", "Replace Background Color", "#202028"),
        F("bgReplaceAmount", "Replace Background (%)", 0, 0, 100),
        F("detailRecover", "Edge Detail Recover (%)", 35, 0, 100),
        P("keySamplePoint", "Key Sample Point", [0.08, 0.08]),
        B("sampleKeyFromPoint", "Sample Key From Point"),
        F("keySampleRadius", "Key Sample Radius (px)", 12, 1, 80),
    ] + glow_params(0, 24) + finish_params(),
    [
        preset("default", "Default"),
        preset("green-screen", "Green Screen", {"backgroundColor": "#00B140",
               "crushTransparent": 42, "despillAmount": 90}),
        preset("blue-screen", "Blue Screen", {"backgroundColor": "#0047BB",
               "crushTransparent": 34, "despillAmount": 70}),
        preset("tight-key", "Tight Key", {"crushTransparent": 55,
               "crushOpaque": 80, "chokeAmount": 2, "matteFeather": 0.6}),
        preset("soft-hair", "Soft Hair", {"smoothness": 34, "matteFeather": 3,
               "chokeAmount": -1, "detailRecover": 70}),
        preset("matte-view", "Alpha Matte View", {"outputMode": 1}),
        preset("despill-view", "Despill Matte View", {"outputMode": 2}),
        preset("source-view", "Source View", {"outputMode": 0}),
        preset("studio-comp", "Studio Comp", {"bgReplaceAmount": 100,
               "bgReplaceColor": "#2A3444", "edgeWrap": 35}),
        preset("white-bg", "White Background Key", {"backgroundColor": "#F5F5F5",
               "keyMethod": 3, "crushTransparent": 30}),
        preset("black-bg", "Black Background Key", {"backgroundColor": "#050505",
               "keyMethod": 3, "crushTransparent": 30}),
        preset("heavy-despill", "Heavy Despill", {"despillAmount": 100,
               "despillSize": 0.8, "spillDesaturate": 60}),
        preset("garbage-crop", "Garbage Crop", {"garbageLeft": 6,
               "garbageRight": 6, "garbageTop": 4, "garbageBottom": 8}),
        preset("shadow-keeper", "Shadow Keeper", {"shadowKeep": 65,
               "crushTransparent": 30}),
    ],
    [(FINISH_GLSL + r"""
vec2 mk_chroma(vec3 srgb) {
    return vec2(dot(srgb, vec3(-0.1687, -0.3313, 0.5)),
                dot(srgb, vec3(0.5, -0.4187, -0.0813)));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec3 srgb = fx_srgb(src.rgb);
    vec3 keySrgb = fx_srgb(backgroundColor.rgb);
    if (sampleKeyFromPoint > 0.5) {
        vec4 sampled = fx_blur_src(keySamplePoint, keySampleRadius, 16);
        keySrgb = fx_srgb(fx_straight(sampled).rgb);
    }
    float chromaDist = length(mk_chroma(srgb) - mk_chroma(keySrgb));
    // Vlahos colour difference: excess of the dominant key channel.
    float excess;
    if (keySrgb.g >= keySrgb.r && keySrgb.g >= keySrgb.b)
        excess = srgb.g - max(srgb.r, srgb.b);
    else if (keySrgb.b >= keySrgb.r)
        excess = srgb.b - max(srgb.r, srgb.g);
    else
        excess = srgb.r - max(srgb.g, srgb.b);
    float diffDist = clamp(0.5 - excess * 1.7, 0.0, 1.0);
    float lumaDist = abs(fx_luma(src.rgb) - fx_luma(fx_lin(keySrgb)));
    int method = int(floor(keyMethod + 0.5));
    float dist = method == 1 ? chromaDist * 1.9
               : method == 2 ? diffDist
               : method == 3 ? lumaDist * 1.6
               : min(chromaDist * 1.9, diffDist + 0.06);
    float sim = similarity * 0.01;
    float smoothW = max(smoothness * 0.01, 0.005);
    float matte = smoothstep(sim - smoothW, sim + smoothW, dist);
    // Crush: transparent crush eats the low end, opaque crush firms the top.
    float lo = crushTransparent * 0.0045;
    float hi = 1.0 - crushOpaque * 0.0035;
    matte = clamp((matte - lo) / max(hi - lo, 0.05), 0.0, 1.0);
    matte = pow(matte, matteGamma);
    if (coreMatte > 0.01)
        matte = max(matte, smoothstep(0.55, 0.85, matte) * coreMatte * 0.01);
    if (shadowKeep > 0.01) {
        float shadow = clamp(1.0 - fx_luma(src.rgb) * 2.2, 0.0, 1.0) *
                       smoothstep(0.25, 0.0, chromaDist);
        matte = max(matte, shadow * shadowKeep * 0.01);
    }
    if (invertMatte > 0.5) matte = 1.0 - matte;
    matte *= src.a;
    matte = clamp(matte + (fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.004, 0.0, 1.0);
    // Garbage matte rectangle.
    vec2 luv = aurea_layer_uv(uv);
    vec2 gLo = vec2(garbageLeft, garbageTop) * 0.01;
    vec2 gHi = 1.0 - vec2(garbageRight, garbageBottom) * 0.01;
    vec2 gDist = min(luv - gLo, gHi - luv) * aurea.region.zw;
    matte *= smoothstep(-garbageFeather, garbageFeather, min(gDist.x, gDist.y));
    // Despill: cap the key channel, strongest where the matte is partial.
    vec3 rgb = src.rgb;
    float band = clamp(despillSize * 2.2, 0.0, 1.0);
    float spillW = despillAmount * 0.01 *
                   clamp(band + (1.0 - matte) * (1.0 - band), 0.0, 1.0);
    if (keySrgb.g >= keySrgb.r && keySrgb.g >= keySrgb.b) {
        float cap = max(rgb.r, rgb.b);
        rgb.g = mix(rgb.g, min(rgb.g, cap * 1.04), spillW);
    } else if (keySrgb.b >= keySrgb.r) {
        float cap = max(rgb.r, rgb.g);
        rgb.b = mix(rgb.b, min(rgb.b, cap * 1.04), spillW);
    } else {
        float cap = max(rgb.g, rgb.b);
        rgb.r = mix(rgb.r, min(rgb.r, cap * 1.04), spillW);
    }
    float lum = fx_luma(rgb);
    rgb = mix(rgb, vec3(lum), clamp(spillDesaturate * 0.01 * (1.0 - matte), 0.0, 1.0));
    rgb = mix(vec3(fx_luma(rgb)), rgb, fgSaturation * 0.01) * (fgBrightness * 0.01);
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(matte, 0.0, 1.0)));
}
""", None),
     (FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 keyed = fx_straight(textureLod(fxa, uv, 0.0));
    float matte = keyed.a;
    if (abs(chokeAmount) > 0.05) {
        float acc = chokeAmount > 0.0 ? 1.0 : 0.0;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * AUREA_PI * 0.25;
            vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * abs(chokeAmount));
            float a = textureLod(fxa, uv + off, 0.0).a;
            acc = chokeAmount > 0.0 ? min(acc, a) : max(acc, a);
        }
        matte = mix(matte, acc, clamp(abs(chokeAmount) / 3.0, 0.0, 1.0));
    }
    if (matteFeather > 0.05) {
        float blurred = fx_blur_tex(fxa, uv, matteFeather, 24).a;
        matte = mix(matte, blurred, 0.8);
    }
    // Edge detail recover: sharpen matte transitions back up.
    float detail = matte * (1.0 - matte) * 4.0;
    matte = clamp(matte + (matte - 0.5) * detail * detailRecover * 0.004, 0.0, 1.0);
    return fx_out(vec4(keyed.rgb, clamp(matte, 0.0, 1.0)));
}
""", None),
     (FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 keyedRaw = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 keyed = fx_straight(textureLod(fxb, uv, 0.0));
    int view = int(floor(outputMode + 0.5));
    vec4 result;
    if (view == 0) {
        result = src;
    } else if (view == 1) {
        result = vec4(vec3(keyed.a), 1.0);
    } else if (view == 2) {
        float despillMap = clamp(abs(keyedRaw.a - keyed.a) * 2.0 +
                                 (1.0 - keyed.a) * despillAmount * 0.01, 0.0, 1.0);
        result = vec4(vec3(despillMap), 1.0);
    } else {
        vec3 rgb = keyed.rgb;
        float edgeBand = keyed.a * (1.0 - keyed.a) * 4.0;
        rgb = mix(rgb, edgeColor.rgb, clamp(edgeBand * edgeWrap * 0.01, 0.0, 1.0));
        vec4 glowBlur = fx_blur_tex(fxb, uv, glowRadius, 24);
        float glowBand = fx_bright(glowBlur, glowThreshold * 0.01,
                                   glowSoftness * 0.01).a;
        vec3 glowRgb = mix(edgeColor.rgb, glowColor.rgb, glowTint * 0.01);
        rgb += glowRgb * edgeBand * glowBand * glowAmount * 0.004;
        result = vec4(rgb, keyed.a);
        if (bgReplaceAmount > 0.01) {
            vec3 over = mix(bgReplaceColor.rgb, result.rgb, result.a);
            result = vec4(mix(result.rgb, over, bgReplaceAmount * 0.01),
                          mix(result.a, 1.0, bgReplaceAmount * 0.01));
        }
    }
    result.rgb = yy_finish(result.rgb, uv);
    vec4 comp = fx_composite(result, src, blendMode);
    // Normal blend must not resurrect the keyed background.
    if (blendMode < 0.5 && view == 3) comp = result;
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
""", None)],
    96,
))

# ---------------------------------------------------------------- YY_ShockRing
# Original order: centre, radius, expansion, feather, opacity, outer/inner
# colour, blend mode, scatter, smooth interpolation.
PLUGINS.append(plugin(
    "yy-shockring", "AndrewYang", "andrewyang", "YY_ShockRing", "AndrewYang Generate",
    "Ring generator like the original: centre, radius, expansion, feather, "
    "opacity, inner and outer colours, ring blend modes, scatter and smooth "
    "interpolation, plus dashes, repeats, refraction and animation.",
    [
        P("centerPoint", "Center", [0.5, 0.5]),
        F("ringRadius", "Radius (px)", 300, 0, 2400),
        F("expansion", "Expansion / Thickness (px)", 28, 0, 600),
        F("feather", "Feather (px)", 16, 0, 400),
        F("ringOpacity", "Opacity (%)", 100, 0, 100),
        C("outerColor", "Outer Color", "#35E0FF"),
        C("innerColor", "Inner Color", "#FFFFFF"),
        E("ringBlendMode", "Blend Mode",
          ["None (Replace)", "Normal", "Add", "Stencil Multiply",
           "Multiply + Alpha"], 1),
        F("scatter", "Scatter (%)", 0, 0, 100),
        B("smoothInterpolation", "Smooth Interpolation", True),
        E("ringShape", "Ring Shape", ["Circle", "Square", "Diamond", "Hexagon"]),
        F("aspectRatio", "Aspect Ratio (%)", 100, 30, 300),
        A("ringRotation", "Rotation", 0),
        F("featherInner", "Inner Feather (px)", 16, 0, 400),
        F("featherOuter", "Outer Feather (px)", 16, 0, 400),
        B("linkFeather", "Link Inner/Outer Feather", True),
        F("dashCount", "Dash Count (0 = Solid)", 0, 0, 64),
        F("dashGap", "Dash Gap (%)", 35, 0, 90),
        F("dashRotation", "Dash Rotation (deg)", 0, -360, 360),
        I("repeatCount", "Repeat Rings", 1, 1, 6),
        F("ringSpacing", "Ring Spacing (px)", 70, 8, 600),
        F("repeatFade", "Repeat Fade (%)", 55, 0, 100),
        B("animateRing", "Animate Radius"),
        F("animateSpeed", "Animation Speed (cycles/s)", 0.4, 0, 3),
        F("animateFrom", "Animate From Radius (px)", 40, 0, 1200),
        F("animateTo", "Animate To Radius (px)", 520, 0, 2400),
        E("animateLoop", "Animation Loop", ["Loop", "Ping-Pong", "Once"]),
        F("refraction", "Refraction (px)", 0, -160, 160),
        F("chromaticSplit", "Chromatic Split (px)", 0, 0, 60),
        F("innerFillOpacity", "Inner Fill Opacity (%)", 0, 0, 100),
        C("innerFillColor", "Inner Fill Color", "#35E0FF"),
        F("centerFlash", "Center Flash (%)", 0, 0, 100),
    ] + glow_params(35, 34) + finish_params(),
    [
        preset("default", "Default"),
        preset("shockwave", "Shockwave", {"animateRing": True, "expansion": 18,
               "feather": 30, "refraction": 26, "glowAmount": 55}),
        preset("hud-circle", "HUD Circle", {"ringRadius": 240, "expansion": 3,
               "feather": 2, "dashCount": 48, "dashGap": 45, "glowAmount": 25}),
        preset("thin-ring", "Thin Ring", {"expansion": 4, "feather": 3,
               "outerColor": "#FFFFFF", "innerColor": "#FFFFFF", "glowAmount": 0}),
        preset("thick-band", "Thick Band", {"expansion": 130, "feather": 8,
               "outerColor": "#FF2E88", "innerColor": "#FFC93C"}),
        preset("soft-pulse", "Soft Pulse", {"expansion": 60, "feather": 90,
               "ringOpacity": 75, "glowAmount": 60}),
        preset("concentric", "Concentric", {"repeatCount": 5, "ringSpacing": 62,
               "expansion": 10, "feather": 6}),
        preset("dashed", "Dashed Ring", {"dashCount": 24, "dashGap": 40,
               "expansion": 14}),
        preset("square-ring", "Square Ring", {"ringShape": 1, "ringRotation": 12}),
        preset("hex-ring", "Hex Ring", {"ringShape": 3, "expansion": 12}),
        preset("scatter-burst", "Scatter Burst", {"scatter": 65,
               "expansion": 34, "feather": 22, "glowAmount": 65}),
        preset("add-blend", "Add Blend", {"ringBlendMode": 2, "glowAmount": 50}),
        preset("stencil", "Stencil Multiply", {"ringBlendMode": 3,
               "expansion": 90, "feather": 40}),
        preset("filled-disc", "Filled Disc", {"innerFillOpacity": 45,
               "centerFlash": 35, "expansion": 16}),
    ],
    [(FINISH_GLSL + r"""
float sr_shapeDist(vec2 q) {
    int shape = int(floor(ringShape + 0.5));
    if (shape == 1) return max(abs(q.x), abs(q.y));
    if (shape == 2) return (abs(q.x) + abs(q.y)) * 0.70710678;
    if (shape == 3) {
        vec2 aq = abs(q);
        return max(dot(aq, vec2(0.8660254, 0.5)), aq.y);
    }
    return length(q);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 center = centerPoint * aurea.region.zw;
    vec2 rel = fx_rot(p - center, -ringRotation);
    rel.x *= 100.0 / max(aspectRatio, 1.0);
    float radius = ringRadius;
    float animFade = 1.0;
    if (animateRing > 0.5) {
        float phase = fract(aurea.time.x * animateSpeed);
        int loopMode = int(floor(animateLoop + 0.5));
        if (loopMode == 1) phase = 1.0 - abs(1.0 - 2.0 * phase);
        else if (loopMode == 2) phase = clamp(aurea.time.x * animateSpeed, 0.0, 1.0);
        float eased = smoothInterpolation > 0.5
            ? phase * phase * (3.0 - 2.0 * phase) : phase;
        radius = mix(animateFrom, animateTo, eased);
        animFade = sin(phase * AUREA_PI);
    }
    float ang = atan(rel.y, rel.x);
    float scatterOff = 0.0;
    if (scatter > 0.01) {
        float n = fx_noise(vec2(cos(ang), sin(ang)) * 3.0 + float(seed) * 0.17);
        float n2 = fx_noise(vec2(cos(ang), sin(ang)) * 9.0 - float(seed) * 0.11);
        scatterOff = ((n - 0.5) * 1.4 + (n2 - 0.5) * 0.6) * scatter * 1.6;
    }
    float dist = sr_shapeDist(rel) + scatterOff;
    float fIn = linkFeather > 0.5 ? feather : featherInner;
    float fOut = linkFeather > 0.5 ? feather : featherOuter;
    float ringMask = 0.0;
    float ringProfile = 0.0;
    int reps = int(floor(repeatCount + 0.5));
    for (int i = 0; i < 6; ++i) {
        if (i >= reps) break;
        float r = radius + float(i) * ringSpacing;
        float d = dist - r;
        float halfThick = expansion * 0.5;
        float m = smoothstep(-halfThick - fIn, -halfThick + max(fIn, 0.01), d) *
                  (1.0 - smoothstep(halfThick - max(fOut, 0.01), halfThick + fOut, d));
        float fade = pow(1.0 - repeatFade * 0.01, float(i));
        ringMask = max(ringMask, m * fade);
        ringProfile = max(ringProfile, exp(-abs(d) / max(expansion, 2.0)) * fade);
    }
    if (dashCount > 0.5) {
        float dashPhase = fract((ang + radians(dashRotation)) / (2.0 * AUREA_PI) *
                                floor(dashCount + 0.5));
        float dashMask = smoothstep(0.0, 0.04, dashPhase) *
                         (1.0 - smoothstep(1.0 - dashGap * 0.01 - 0.04,
                                           1.0 - dashGap * 0.01, dashPhase));
        ringMask *= dashMask;
    }
    float across = clamp((dist - radius) / max(expansion, 1.0) + 0.5, 0.0, 1.0);
    vec3 ringRgb = mix(innerColor.rgb, outerColor.rgb, across);
    // Optional refraction of the layer through the ring profile.
    vec4 base = src;
    if (abs(refraction) > 0.01 || chromaticSplit > 0.01) {
        vec2 dirOut = normalize(rel + vec2(1e-4));
        float bend = ringProfile * refraction;
        vec2 off = fx_uv(dirOut * bend);
        vec2 chroma = fx_uv(dirOut * chromaticSplit * ringProfile);
        vec4 cR = fx_straight(fx_src(uv + off + chroma));
        vec4 cG = fx_straight(fx_src(uv + off));
        vec4 cB = fx_straight(fx_src(uv + off - chroma));
        base = vec4(cR.r, cG.g, cB.b, cG.a);
    }
    float alpha = ringMask * (ringOpacity * 0.01) * animFade;
    vec4 ring = vec4(ringRgb, clamp(alpha, 0.0, 1.0));
    vec4 result;
    int mode = int(floor(ringBlendMode + 0.5));
    if (mode == 0) {
        result = ring;
    } else if (mode == 2) {
        result = vec4(base.rgb + ringRgb * alpha, max(base.a, alpha));
    } else if (mode == 3) {
        result = vec4(base.rgb * (1.0 - alpha * 0.85), base.a);
    } else if (mode == 4) {
        result = vec4(base.rgb * mix(vec3(1.0), ringRgb, alpha),
                      clamp(base.a + alpha, 0.0, 1.0));
    } else {
        result = vec4(mix(base.rgb, ringRgb, alpha), max(base.a, alpha));
    }
    if (innerFillOpacity > 0.01) {
        float fillMask = 1.0 - smoothstep(radius - expansion * 0.5 - fIn,
                                          radius - expansion * 0.5 + fIn, dist);
        result.rgb = mix(result.rgb, innerFillColor.rgb,
                         fillMask * innerFillOpacity * 0.01);
        result.a = max(result.a, fillMask * innerFillOpacity * 0.01);
    }
    if (centerFlash > 0.01) {
        float flash = exp(-length(rel) / max(radius * 0.35, 8.0));
        result.rgb += innerColor.rgb * flash * centerFlash * 0.01;
        result.a = clamp(result.a + flash * centerFlash * 0.006, 0.0, 1.0);
    }
    return fx_out(result);
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    420,
))


# ---------------------------------------------------------------- YY_Voronoi
# Original order: Offset, Grid Size, Color Calculation, Distance Metric,
# Contrast 1, Dispersion, Use Image To Disperse, Evolution, Evolution
# Period, Repeat X/Y, Random Seed, Blend Mode, RGB Only.
PLUGINS.append(plugin(
    "yy-voronoi", "AndrewYang", "andrewyang", "YY_Voronoi", "AndrewYang Generate",
    "Procedural Voronoi texture like the original: offset, grid size, colour "
    "calculation modes, distance metrics, contrast, dispersion (optionally "
    "from the image), evolution with seamless loop period and tiling repeats.",
    [
        P("offsetPoint", "Offset", [0.5, 0.5]),
        F("gridSize", "Grid Size (px)", 110, 16, 600),
        E("colorCalculation", "Color Calculation",
          ["Square Distance", "Absolute Distance", "Edge Distance",
           "Discrete (Mosaic)", "F2 - F1", "Smooth Cells"]),
        E("distanceMetric", "Distance Metric",
          ["Euclidean", "Manhattan", "Chebyshev"]),
        F("contrast1", "Contrast 1 (%)", 100, 0, 300),
        F("dispersion", "Dispersion (%)", 85, 0, 100),
        B("useImageToDisperse", "Use Image To Disperse"),
        F("evolution", "Evolution (rotations)", 0, -20, 20),
        F("evolutionPeriod", "Evolution Period (0 = No Loop)", 0, 0, 20),
        I("repeatX", "Repeat X (0 = No Tiling)", 0, 0, 64),
        I("repeatY", "Repeat Y (0 = No Tiling)", 0, 0, 64),
        I("randomSeed", "Random Seed", 7, 0, 9999),
        E("voronoiBlendMode", "Blend Mode", BLEND20),
        B("rgbOnly", "RGB Only (Keep Layer Alpha)"),
        F("brightness", "Brightness (%)", 100, 0, 250),
        C("colorA", "Colour A (Low)", "#0B1026"),
        C("colorB", "Colour B (High)", "#E8F4FF"),
        F("colorMix", "Colour Ramp Mix (%)", 88, 0, 100),
        G("cellGradient", "Cell Gradient"),
        F("gradientMix", "Gradient Mix (%)", 0, 0, 100),
        F("edgeWidth", "Edge Line Width (px)", 0, 0, 30),
        C("edgeColor", "Edge Line Color", "#35E0FF"),
        F("smoothAmount", "Smooth Cells Amount (%)", 45, 0, 100),
        F("anisotropy", "Anisotropy (%)", 100, 30, 300),
        A("patternRotation", "Pattern Rotation", 0),
        F("evolutionSpeed", "Evolution Speed (rot/s)", 0.06, -2, 2),
        F("cellJitter", "Cell Colour Jitter (%)", 12, 0, 100),
        F("posterize", "Posterize Steps (0 = Off)", 0, 0, 32),
        B("invertCells", "Invert"),
        F("textureOpacity", "Texture Opacity (%)", 100, 0, 100),
        F("detailLayer", "Detail Layer Mix (%)", 0, 0, 100),
        F("detailScale", "Detail Layer Scale (%)", 38, 10, 90),
    ] + glow_params(0, 30) + finish_params(),
    [
        preset("default", "Default"),
        preset("terrain-map", "Terrain Map", {"colorA": "#123524",
               "colorB": "#E7D8A8", "gridSize": 150, "contrast1": 130}),
        preset("water-caustics", "Water Caustics", {"colorCalculation": 2,
               "colorA": "#04263B", "colorB": "#BFF3FF", "gridSize": 84,
               "evolutionSpeed": 0.22, "glowAmount": 35}),
        preset("cracked-earth", "Cracked Earth", {"colorCalculation": 4,
               "colorA": "#2A1A0E", "colorB": "#D9A05B", "edgeWidth": 3}),
        preset("mosaic", "Discrete Mosaic", {"colorCalculation": 3,
               "cellJitter": 55, "gridSize": 72}),
        preset("manhattan", "Manhattan Cells", {"distanceMetric": 1,
               "colorA": "#1A0B2E", "colorB": "#FF8AD8"}),
        preset("chebyshev", "Chebyshev Blocks", {"distanceMetric": 2,
               "dispersion": 55}),
        preset("absolute", "Absolute Contrast", {"colorCalculation": 1,
               "contrast1": 165}),
        preset("smooth-organic", "Smooth Organic", {"colorCalculation": 5,
               "smoothAmount": 75, "gridSize": 170}),
        preset("neon-edges", "Neon Edges", {"edgeWidth": 4, "glowAmount": 65,
               "colorA": "#05060F", "colorB": "#1B2A6B"}),
        preset("tileable", "Tileable Texture", {"repeatX": 8, "repeatY": 8,
               "gridSize": 96}),
        preset("image-disperse", "Image Disperse", {"useImageToDisperse": True,
               "voronoiBlendMode": 4, "textureOpacity": 80}),
        preset("looping", "Seamless Loop", {"evolutionPeriod": 1,
               "evolutionSpeed": 0.5}),
        preset("mono-cells", "Mono Cells", {"colorA": "#000000",
               "colorB": "#FFFFFF", "colorMix": 100}),
    ],
    [(FINISH_GLSL + r"""
float vv_metric(vec2 r) {
    int metric = int(floor(distanceMetric + 0.5));
    if (metric == 1) return abs(r.x) + abs(r.y);
    if (metric == 2) return max(abs(r.x), abs(r.y));
    return length(r);
}
vec2 vv_site(vec2 cell, float disperseAmt, float evo) {
    vec2 h = fx_hash2(cell + float(randomSeed) * 0.731);
    vec2 off = (h - 0.5) * disperseAmt;
    float dirSign = fx_hash(cell * 1.71 + float(randomSeed)) > 0.5 ? 1.0 : -1.0;
    float ang = evo * 6.2831853 * dirSign + fx_hash(cell + 31.7) * 6.2831853;
    vec2 orb = vec2(cos(ang), sin(ang)) * length(off);
    return 0.5 + mix(off, orb, clamp(abs(evo) * 4.0, 0.0, 1.0));
}
vec4 vv_layer(vec2 g, float disperseAmt, float evo, out vec2 bestCell) {
    vec2 ip = floor(g);
    vec2 fp = fract(g);
    float f1 = 8.0; float f2 = 8.0;
    vec2 mr = vec2(0.0); vec2 mg = vec2(0.0);
    float smoothSum = 0.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = ip + vec2(float(i), float(j));
            vec2 hashCell = cell;
            if (repeatX > 0.5) hashCell.x = mod(cell.x, floor(repeatX + 0.5));
            if (repeatY > 0.5) hashCell.y = mod(cell.y, floor(repeatY + 0.5));
            vec2 site = vv_site(hashCell, disperseAmt, evo);
            vec2 r = vec2(float(i), float(j)) + site - fp;
            float d = vv_metric(r);
            smoothSum += exp(-d * 6.0);
            if (d < f1) { f2 = f1; f1 = d; mr = r; mg = cell; }
            else if (d < f2) { f2 = d; }
        }
    }
    bestCell = mg;
    // Exact distance to the cell border (perpendicular bisectors).
    float edge = 8.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = ip + vec2(float(i), float(j));
            if (cell == mg) continue;
            vec2 hashCell = cell;
            if (repeatX > 0.5) hashCell.x = mod(cell.x, floor(repeatX + 0.5));
            if (repeatY > 0.5) hashCell.y = mod(cell.y, floor(repeatY + 0.5));
            vec2 site = vv_site(hashCell, disperseAmt, evo);
            vec2 r = vec2(float(i), float(j)) + site - fp;
            vec2 delta = r - mr;
            float dl = length(delta);
            if (dl > 1e-5)
                edge = min(edge, dot(0.5 * (mr + r), delta / dl));
        }
    }
    float smoothF = -log(max(smoothSum, 1e-5)) / 6.0;
    return vec4(f1, f2, edge, smoothF);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv) - offsetPoint * aurea.region.zw;
    p = fx_rot(p, -patternRotation);
    p.x *= 100.0 / max(anisotropy, 1.0);
    vec2 g = p / max(gridSize, 4.0);
    float disperseAmt = dispersion * 0.01;
    if (useImageToDisperse > 0.5)
        disperseAmt *= clamp(fx_luma(src.rgb) * 1.6, 0.0, 1.0);
    float evo = evolution + aurea.time.x * evolutionSpeed;
    if (evolutionPeriod > 0.5) evo = fract(evo / evolutionPeriod) * evolutionPeriod;
    vec2 bestCell;
    vec4 v = vv_layer(g, disperseAmt, evo, bestCell);
    float value;
    int calc = int(floor(colorCalculation + 0.5));
    if (calc == 0) value = 1.0 - clamp(v.x * v.x * 1.35, 0.0, 1.0);
    else if (calc == 1) value = 1.0 - clamp(v.x * 1.25, 0.0, 1.0);
    else if (calc == 2) value = clamp(v.z * 3.2, 0.0, 1.0);
    else if (calc == 3) value = fx_hash(bestCell + float(randomSeed) * 1.13);
    else if (calc == 4) value = clamp((v.y - v.x) * 2.4, 0.0, 1.0);
    else value = 1.0 - clamp(mix(v.x, v.w, smoothAmount * 0.01) * 1.2, 0.0, 1.0);
    if (detailLayer > 0.01) {
        vec2 detailCell;
        vec4 vd = vv_layer(g / max(detailScale * 0.01, 0.05), disperseAmt,
                           evo * 1.7, detailCell);
        float detailVal = 1.0 - clamp(vd.x * 1.25, 0.0, 1.0);
        value = mix(value, detailVal, detailLayer * 0.01);
    }
    value = clamp((value - 0.5) * (contrast1 * 0.01) + 0.5, 0.0, 1.0);
    value *= brightness * 0.01;
    if (posterize > 0.5)
        value = floor(clamp(value, 0.0, 1.0) * floor(posterize + 0.5)) /
                max(floor(posterize + 0.5) - 1.0, 1.0);
    if (invertCells > 0.5) value = 1.0 - value;
    float jitter = 1.0 + (fx_hash(bestCell * 2.3 + float(randomSeed)) - 0.5) *
                   cellJitter * 0.01;
    vec3 rgb = mix(vec3(clamp(value, 0.0, 1.0)),
                   mix(colorA.rgb, colorB.rgb, clamp(value, 0.0, 1.0)),
                   colorMix * 0.01) * jitter;
    if (gradientMix > 0.01)
        rgb = mix(rgb, cellGradient(clamp(value, 0.0, 1.0)).rgb, gradientMix * 0.01);
    if (edgeWidth > 0.01) {
        float edgePx = v.z * gridSize;
        float edgeMask = 1.0 - smoothstep(edgeWidth * 0.5 - 1.0,
                                          edgeWidth * 0.5 + 1.0, edgePx);
        rgb = mix(rgb, edgeColor.rgb, edgeMask);
    }
    float alpha = rgbOnly > 0.5 ? src.a : clamp(value, 0.0, 1.0);
    alpha = mix(src.a, alpha, textureOpacity * 0.01);
    if (rgbOnly > 0.5) alpha = src.a;
    vec4 tex = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    vec4 comp = yy_composite20(tex, src, voronoiBlendMode);
    if (voronoiBlendMode < 0.5)
        comp = vec4(mix(src.rgb, tex.rgb, textureOpacity * 0.01), tex.a);
    return fx_out(comp);
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    160,
))

# ---------------------------------------------------------------- L3tt3rM4pp3r2
# 5x7 glyph bitmaps (own encodings of classic density-ramp glyphs).
GLYPHS = [
    ["     ", "     ", "     ", "     ", "     ", "     ", "     "],  # space
    ["     ", "     ", "     ", "     ", "     ", "  #  ", "     "],  # .
    ["     ", "  #  ", "     ", "     ", "     ", "  #  ", "     "],  # :
    ["     ", "     ", "     ", " ### ", "     ", "     ", "     "],  # -
    ["     ", "     ", " ### ", "     ", " ### ", "     ", "     "],  # =
    ["     ", "  #  ", " # # ", "#####", " # # ", "  #  ", "     "],  # *
    ["     ", " # # ", "#####", " # # ", "#####", " # # ", "     "],  # #
    [" ##  ", "## # ", "   # ", "  #  ", " #   ", "# ## ", "  ## "],  # %
    [" ### ", "#   #", "# ###", "# # #", "# ###", "#    ", " ### "],  # @
    ["     ", "     ", "     ", "     ", "     ", "     ", "#####"],  # _
    [" #   ", " #   ", " #   ", " #   ", " #   ", " #   ", " ### "],  # L
    ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],  # R
    ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],  # T
    ["#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],  # H
    ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],  # E
    ["#####", "#####", "#####", "#####", "#####", "#####", "#####"],  # block
]


def glyph_glsl():
    lines = ["float lm_glyphRow(int glyph, int row) {"]
    for gi, glyph in enumerate(GLYPHS):
        for ri, row in enumerate(glyph):
            bits = 0
            for ci, ch in enumerate(row):
                if ch == "#":
                    bits |= 1 << (4 - ci)
            if bits:
                lines.append(f"    if (glyph == {gi} && row == {ri}) return {float(bits)};")
    lines.append("    return 0.0;")
    lines.append("}")
    lines.append(r"""
float lm_glyphMask(int glyph, vec2 local) {
    int col = int(clamp(floor(local.x * 5.0), 0.0, 4.0));
    int row = int(clamp(floor(local.y * 7.0), 0.0, 6.0));
    float bits = lm_glyphRow(glyph, row);
    float bit = mod(floor(bits / exp2(float(4 - col))), 2.0);
    return bit;
}
""")
    return "\n".join(lines)


PLUGINS.append(plugin(
    "l3tt3r-m4pp3r2", "BGRA Entertainment", "bgra-entertainment", "L3tt3rM4pp3r2",
    "BGRA Stylize",
    "Textmode and ASCII video mapping like the original: VGA/CGA-style "
    "symbol sets, brightness, colour modes, supersampling, Cl34rTyp3 "
    "letter interpolation, scale and filter controls.",
    [
        E("textmodePreset", "Textmode Preset",
          ["VGA ASCII", "CGA Blocks", "Katakana Strokes", "Angular Runes",
           "Braille Dots", "Letters Only"]),
        L("customSymbols", "Custom Symbol Texture"),
        B("useCustomSymbols", "Use Custom Symbols"),
        I("symbolColumns", "Custom Symbol Columns", 8, 1, 32),
        I("symbolRows", "Custom Symbol Rows", 2, 1, 32),
        F("glyphScale", "Scale / Cell Height (px)", 22, 8, 90),
        F("brightness", "Brightness (%)", 115, 0, 300),
        E("colorMode", "Colour Mode",
          ["Full Colour", "Mono", "Tinted", "Duotone", "Terminal Green",
           "Amber Terminal"]),
        E("supersampling", "Supersampling", ["Off", "2x2", "3x3"]),
        E("textureInterpolation", "Texture Interpolation",
          ["Nearest", "Linear", "Smooth"]),
        F("clearType", "Cl34rTyp3 Interpolation (%)", 55, 0, 100),
        E("filterMode", "Filter", ["None", "Sharpen", "Soften", "Edge Boost"]),
        F("cellAspect", "Cell Aspect (%)", 62, 35, 110),
        F("contrast", "Contrast (%)", 112, 0, 300),
        F("gamma", "Gamma", 1, 0.2, 3),
        B("invertDensity", "Invert Density"),
        C("foregroundColor", "Foreground Color", "#E8FFF2"),
        C("backgroundColor", "Background Color", "#04120A"),
        F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
        F("glyphWeight", "Glyph Weight (%)", 100, 40, 220),
        F("densityCurve", "Density Curve", 1, 0.3, 3),
        I("densityLevels", "Density Levels", 10, 2, 16),
        F("scanlineAmount", "Scanlines (%)", 18, 0, 100),
        F("scanlinePeriod", "Scanline Period (px)", 3, 2, 12),
        F("flickerAmount", "Flicker (%)", 0, 0, 100),
        F("revealProgress", "Reveal Progress (%)", 100, 0, 100),
        E("revealMode", "Reveal Mode",
          ["None", "Left To Right", "Top To Bottom", "Radial", "Noise"]),
        F("chromaticFringe", "Chromatic Fringe (px)", 0, 0, 12),
        F("outlineAmount", "Glyph Outline (%)", 0, 0, 100),
        C("outlineColor", "Outline Color", "#000000"),
        F("shadowAmount", "Drop Shadow (%)", 0, 0, 100),
        F("shadowOffset", "Shadow Offset (px)", 3, 0, 24),
        F("waveAmount", "Wave Distortion (px)", 0, 0, 60),
        F("rotationJitter", "Rotation Jitter (deg)", 0, 0, 45),
        F("textureOpacity", "Texture Opacity (%)", 100, 0, 100),
    ] + glow_params(22, 26) + finish_params(),
    [
        preset("default", "Default"),
        preset("vga-terminal", "VGA Terminal", {"colorMode": 4,
               "backgroundColor": "#021207", "scanlineAmount": 35,
               "glowAmount": 45, "glowColor": "#33FF66", "glowTint": 60}),
        preset("amber-terminal", "Amber Terminal", {"colorMode": 5,
               "backgroundColor": "#140B02", "glowAmount": 40,
               "glowColor": "#FFB000", "glowTint": 60}),
        preset("cga-blocks", "CGA Blocks", {"textmodePreset": 1,
               "glyphScale": 26, "colorMode": 0}),
        preset("katakana-rain", "Katakana Rain", {"textmodePreset": 2,
               "colorMode": 4, "revealMode": 2, "revealProgress": 70}),
        preset("runes", "Angular Runes", {"textmodePreset": 3,
               "foregroundColor": "#FFD9A0", "backgroundColor": "#120A04"}),
        preset("braille", "Braille Dots", {"textmodePreset": 4,
               "glyphScale": 18}),
        preset("letters-only", "Letters Only", {"textmodePreset": 5,
               "colorMode": 2, "foregroundColor": "#FFFFFF"}),
        preset("mono-print", "Mono Print", {"colorMode": 1,
               "foregroundColor": "#111111", "backgroundColor": "#F4EFE4",
               "scanlineAmount": 0, "glowAmount": 0}),
        preset("duotone-poster", "Duotone Poster", {"colorMode": 3,
               "foregroundColor": "#FFE45E", "backgroundColor": "#1D2BFF",
               "contrast": 140}),
        preset("fine-text", "Fine Text", {"glyphScale": 13,
               "supersampling": 2, "densityLevels": 14}),
        preset("chunky-text", "Chunky Text", {"glyphScale": 44,
               "glyphWeight": 130, "densityLevels": 7}),
        preset("glitch-reveal", "Glitch Reveal", {"revealMode": 4,
               "revealProgress": 62, "chromaticFringe": 4, "flickerAmount": 30}),
        preset("outline-pop", "Outline Pop", {"outlineAmount": 80,
               "shadowAmount": 60, "colorMode": 0}),
    ],
    [(FINISH_GLSL + glyph_glsl() + r"""
vec4 lm_cellSample(vec2 cellCenterUv, vec2 cellSizePx) {
    int ss = int(floor(supersampling + 0.5));
    if (ss == 0) return fx_straight(fx_src(cellCenterUv));
    vec4 sum = vec4(0.0); float count = 0.0;
    int n = ss == 1 ? 2 : 3;
    for (int j = 0; j < 3; ++j) {
        for (int i = 0; i < 3; ++i) {
            if (i >= n || j >= n) continue;
            vec2 off = (vec2(float(i), float(j)) / float(n - 1) - 0.5) *
                       cellSizePx * 0.72;
            sum += fx_straight(fx_src(cellCenterUv + fx_uv(off)));
            count += 1.0;
        }
    }
    return sum / max(count, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    if (waveAmount > 0.01)
        p.x += sin(p.y * 0.045 + aurea.time.x * 2.0) * waveAmount;
    float cellH = max(glyphScale, 6.0);
    float cellW = cellH * cellAspect * 0.01;
    vec2 cellSize = vec2(cellW, cellH);
    vec2 cellId = floor(p / cellSize);
    vec2 local = fract(p / cellSize);
    if (rotationJitter > 0.01) {
        float jr = (fx_hash(cellId + float(seed)) - 0.5) *
                   radians(rotationJitter);
        local = fx_rot(local - 0.5, jr) + 0.5;
    }
    vec2 cellCenterPx = (cellId + 0.5) * cellSize;
    vec4 cell = lm_cellSample(fx_uv(cellCenterPx), cellSize);
    float density = fx_luma(cell.rgb) * (brightness * 0.01);
    density = pow(clamp(density, 0.0, 1.0), densityCurve);
    density = clamp((density - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    density = pow(clamp(density, 0.0, 1.0), gamma);
    if (invertDensity > 0.5) density = 1.0 - density;
    int filterSel = int(floor(filterMode + 0.5));
    if (filterSel == 1) density = clamp(density * 1.25 - 0.08, 0.0, 1.0);
    else if (filterSel == 2) density = mix(density, 0.5, 0.22);
    else if (filterSel == 3) {
        float edge = abs(fx_luma(src.rgb) - fx_luma(cell.rgb));
        density = clamp(density + edge * 1.6, 0.0, 1.0);
    }
    // Reveal masks.
    float reveal = 1.0;
    int rMode = int(floor(revealMode + 0.5));
    vec2 luv = aurea_layer_uv(uv);
    if (rMode == 1) reveal = step(luv.x, revealProgress * 0.01);
    else if (rMode == 2) reveal = step(luv.y, revealProgress * 0.01);
    else if (rMode == 3)
        reveal = step(length(luv - 0.5) * 1.42, revealProgress * 0.01);
    else if (rMode == 4)
        reveal = step(fx_hash(cellId + float(seed) * 0.31), revealProgress * 0.01);
    density *= reveal;
    float levels = clamp(floor(densityLevels + 0.5), 2.0, 16.0);
    float glyphFloat = clamp(density, 0.0, 1.0) * (levels - 1.0);
    int glyphIndex = int(clamp(floor(glyphFloat + 0.5), 0.0, 15.0));
    int presetSet = int(floor(textmodePreset + 0.5));
    int glyph = glyphIndex;
    if (presetSet == 1) {           // CGA blocks: density -> block glyphs
        glyph = glyphIndex < 2 ? 0 : (glyphIndex < 5 ? 8 :
                (glyphIndex < 8 ? 6 : (glyphIndex < 12 ? 7 : 15)));
    } else if (presetSet == 2) {    // Katakana-like strokes
        glyph = 9 + int(mod(float(glyphIndex), 6.0));
        if (glyphIndex < 1) glyph = 0;
    } else if (presetSet == 3) {    // Angular runes
        glyph = glyphIndex < 1 ? 0 : 3 + int(mod(float(glyphIndex * 2), 9.0));
    } else if (presetSet == 4) {    // Braille-ish dots
        glyph = glyphIndex < 2 ? 0 : (glyphIndex < 6 ? 1 :
                (glyphIndex < 10 ? 2 : 4));
    } else if (presetSet == 5) {    // Letters only
        glyph = glyphIndex < 1 ? 0 : 9 + int(mod(float(glyphIndex), 6.0));
    }
    // Glyph weight: dilate/erode the bitmap by sampling neighbours.
    vec2 glyphLocal = clamp(local, 0.0, 1.0);
    float mask = lm_glyphMask(glyph, glyphLocal);
    float w = glyphWeight * 0.01;
    if (w > 1.02) {
        float e = (w - 1.0) * 0.16;
        mask = max(mask, lm_glyphMask(glyph, glyphLocal + vec2(e, 0.0)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal - vec2(e, 0.0)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal + vec2(0.0, e * 0.7)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal - vec2(0.0, e * 0.7)));
    } else if (w < 0.98) {
        vec2 shrunk = (glyphLocal - 0.5) / max(w, 0.2) + 0.5;
        mask = (shrunk.x < 0.0 || shrunk.x > 1.0 || shrunk.y < 0.0 ||
                shrunk.y > 1.0) ? 0.0 : lm_glyphMask(glyph, shrunk);
    }
    if (useCustomSymbols > 0.5 && customSymbols_connected) {
        float cols = clamp(floor(symbolColumns + 0.5), 1.0, 32.0);
        float rows = clamp(floor(symbolRows + 0.5), 1.0, 32.0);
        float tile = mod(float(glyphIndex), cols * rows);
        vec2 tileId = vec2(mod(tile, cols), floor(tile / cols));
        vec2 atlasUv = (tileId + clamp(local, 0.0, 1.0)) / vec2(cols, rows);
        vec4 sym = fx_straight(textureLod(customSymbols, atlasUv, 0.0));
        mask = clamp(fx_luma(sym.rgb) * sym.a * 1.6, 0.0, 1.0);
    }
    // Cl34rTyp3: interpolate toward the next-density glyph.
    if (clearType > 0.01 && presetSet == 0) {
        int nextGlyph = int(clamp(float(glyphIndex) + 1.0, 0.0, 15.0));
        float nextMask = lm_glyphMask(nextGlyph, glyphLocal);
        float fracPart = fract(glyphFloat);
        mask = mix(mask, max(mask, nextMask),
                   fracPart * clearType * 0.01);
    }
    int interp = int(floor(textureInterpolation + 0.5));
    if (interp > 0) {
        vec2 texel = vec2(1.0 / 5.0, 1.0 / 7.0);
        float soft = lm_glyphMask(glyph, glyphLocal + texel * 0.5) * 0.25 +
                     lm_glyphMask(glyph, glyphLocal - texel * 0.5) * 0.25 +
                     mask * 0.5;
        mask = mix(mask, soft, interp == 1 ? 0.45 : 0.8);
    }
    if (flickerAmount > 0.01) {
        float fl = fx_hash(cellId + floor(aurea.time.x * 18.0));
        mask *= 1.0 - step(1.0 - flickerAmount * 0.004, fl) * 0.8;
    }
    vec3 fg;
    int cmode = int(floor(colorMode + 0.5));
    if (cmode == 0) fg = cell.rgb * (0.35 + density * 0.95);
    else if (cmode == 1) fg = foregroundColor.rgb;
    else if (cmode == 2) fg = foregroundColor.rgb * (0.25 + density * 1.05);
    else if (cmode == 3) fg = mix(backgroundColor.rgb, foregroundColor.rgb,
                                  clamp(density * 1.15, 0.0, 1.0));
    else if (cmode == 4) fg = fx_lin(vec3(0.15, 1.0, 0.35)) * (0.3 + density);
    else fg = fx_lin(vec3(1.0, 0.62, 0.08)) * (0.3 + density);
    vec3 rgb = backgroundColor.rgb;
    float alpha = backgroundOpacity * 0.01;
    if (shadowAmount > 0.01) {
        vec2 shadowLocal = local - vec2(shadowOffset) / cellSize;
        float shadowMask = (shadowLocal.x < 0.0 || shadowLocal.x > 1.0 ||
                            shadowLocal.y < 0.0 || shadowLocal.y > 1.0)
            ? 0.0 : lm_glyphMask(glyph, shadowLocal);
        rgb = mix(rgb, vec3(0.0), shadowMask * shadowAmount * 0.01);
        alpha = max(alpha, shadowMask * shadowAmount * 0.01);
    }
    if (outlineAmount > 0.01) {
        float e = 0.09;
        float outline = max(max(lm_glyphMask(glyph, glyphLocal + vec2(e, 0.0)),
                                lm_glyphMask(glyph, glyphLocal - vec2(e, 0.0))),
                            max(lm_glyphMask(glyph, glyphLocal + vec2(0.0, e)),
                                lm_glyphMask(glyph, glyphLocal - vec2(0.0, e))));
        rgb = mix(rgb, outlineColor.rgb,
                  clamp(outline - mask, 0.0, 1.0) * outlineAmount * 0.01);
        alpha = max(alpha, outline * outlineAmount * 0.01);
    }
    if (chromaticFringe > 0.01) {
        vec2 fr = vec2(chromaticFringe) / cellSize;
        float mR = lm_glyphMask(glyph, glyphLocal + fr);
        float mB = lm_glyphMask(glyph, glyphLocal - fr);
        rgb = mix(rgb, vec3(fg.r, 0.0, 0.0), mR * 0.55);
        rgb = mix(rgb, vec3(0.0, 0.0, fg.b), mB * 0.55);
        alpha = max(alpha, max(mR, mB) * 0.8);
    }
    rgb = mix(rgb, fg, clamp(mask, 0.0, 1.0));
    alpha = max(alpha, mask);
    if (scanlineAmount > 0.01) {
        float scan = 0.5 + 0.5 * sin(p.y / max(scanlinePeriod, 1.0) * 6.28318);
        rgb *= 1.0 - scan * scanlineAmount * 0.004;
    }
    alpha *= textureOpacity * 0.01;
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    96,
))


# ---------------------------------------------------------------- Retro Dither
PALETTES = [
    ("CGA 16", ["000000", "0000AA", "00AA00", "00AAAA", "AA0000", "AA00AA",
                "AA5500", "AAAAAA", "555555", "5555FF", "55FF55", "55FFFF",
                "FF5555", "FF55FF", "FFFF55", "FFFFFF"]),
    ("CGA Cyan/Magenta", ["000000", "55FFFF", "FF55FF", "FFFFFF"]),
    ("ZX Spectrum", ["000000", "0000D7", "D70000", "D700D7", "00D700",
                     "00D7D7", "D7D700", "D7D7D7"]),
    ("Commodore 64", ["000000", "FFFFFF", "813338", "75CEC8", "8E3C97",
                      "56AC4D", "2E2C9B", "EDF171", "8E5029", "553800",
                      "C46C71", "4A4A4A", "7B7B7B", "A9FF9F", "706DEB",
                      "B2B2B2"]),
    ("Apple II Hi-Res", ["000000", "14F53C", "FF44FD", "FFFFFF", "FF6A3C",
                         "14CDFD"]),
    ("Game Boy", ["0F380F", "306230", "8BAC0F", "9BBC0F"]),
    ("PICO-8", ["000000", "1D2B53", "7E2553", "008751", "AB5236", "5F574F",
                "C2C3C7", "FFF1E8", "FF004D", "FFA300", "FFEC27", "00E436",
                "29ADFF", "83769C", "FF77A8", "FFCCAA"]),
    ("Sweetie 16", ["1A1C2C", "5D275D", "B13E53", "EF7D57", "FFCD75",
                    "A7F070", "38B764", "257179", "29366F", "3B5DC9",
                    "41A6F6", "73EFF7", "F4F4F4", "94B0C2", "566C86",
                    "333C57"]),
    ("NES Subset", ["000000", "FCFCFC", "F8F8F8", "BCBCBC", "7C7C7C",
                    "A4E4FC", "3CBCFC", "0078F8", "0000FC", "B8B8F8",
                    "6888FC", "0058F8", "F878F8", "D82800", "FCA044",
                    "FCE0A8"]),
    ("EGA 16", ["000000", "0000AA", "00AA00", "00AAAA", "AA0000", "AA00AA",
                "AAAA00", "AAAAAA", "555555", "5555FF", "55FF55", "55FFFF",
                "FF5555", "FF55FF", "FFFF55", "FFFFFF"]),
    ("Atari Subset", ["000000", "6C6C6C", "8E8E8E", "B0B0B0", "D2D2D2",
                      "F4F4F4", "7C4A00", "A85C00", "D48800", "FFB400",
                      "004C7C", "0070B0", "0094E4", "00B8FF", "5C007C",
                      "9C00D4"]),
    ("MSX", ["000000", "3EB849", "74D07D", "5955E0", "8076F1", "B95E51",
             "65DBEF", "DB6559", "FF897D", "CCC35E", "DED087", "3AA241",
             "B766B5", "CCCCCC", "FFFFFF", "212121"]),
    ("Amiga Workbench", ["0055AA", "FFFFFF", "000000", "FF8800", "6688BB",
                         "99AACC", "BBCCDD", "EEF4FF"]),
    ("Monochrome", ["000000", "FFFFFF"]),
    ("Grayscale 8", ["000000", "242424", "494949", "6D6D6D", "929292",
                     "B6B6B6", "DBDBDB", "FFFFFF"]),
    ("Sepia", ["1A0F08", "3B2414", "5C3A21", "7D5233", "9E6B45", "BF8F63",
               "DFB98F", "F5E6CC"]),
    ("Sunset", ["1B1035", "4A1E5C", "8C2D5A", "C94B4B", "F07840", "FFB347",
                "FFD97A", "FFF3C4"]),
    ("Ocean", ["02182B", "063B5C", "0A5E7A", "0E8CA8", "35B6C9", "7ADCE0",
               "C4F2F0", "F2FFFE"]),
    ("Neon", ["05050F", "1B0F4B", "4B0F8C", "FF2E88", "FF7A18", "FFE93C",
              "2EFF8C", "2ED9FF"]),
    ("Pastel", ["3A3A5C", "7A7AB8", "B8B8E8", "F2C4CE", "F9E2AE", "BEE3DB",
                "89B0AE", "555B6E"]),
    ("Adaptive Levels", []),
]


def palette_glsl():
    lines = ["int rd_paletteSize(int pal) {"]
    for i, (_, colors) in enumerate(PALETTES):
        if colors:
            lines.append(f"    if (pal == {i}) return {len(colors)};")
    lines.append("    return 0;")
    lines.append("}")
    lines.append("vec3 rd_paletteColor(int pal, int idx) {")
    for i, (_, colors) in enumerate(PALETTES):
        for j, hexcol in enumerate(colors):
            r = int(hexcol[0:2], 16) / 255.0
            g = int(hexcol[2:4], 16) / 255.0
            b = int(hexcol[4:6], 16) / 255.0
            lines.append(f"    if (pal == {i} && idx == {j}) "
                         f"return vec3({r:.4f}, {g:.4f}, {b:.4f});")
    lines.append("    return vec3(0.0);")
    lines.append("}")
    return "\n".join(lines)


PLUGINS.append(plugin(
    "retro-dither", "BGRA Entertainment", "bgra-entertainment", "RetroDither",
    "BGRA Stylize",
    "Retro dithering like the original: 20 hardware and adaptive palettes, "
    "12 dither methods from Floyd-Steinberg to Bayer, downscale, threshold, "
    "grayscale pre-conversion, serpentine scan and external palette image.",
    [
        E("palette", "Palette", [name for name, _ in PALETTES] +
          ["Custom (External Image)"], 3),
        E("ditherMethod", "Dither Method",
          ["Floyd-Steinberg", "Jarvis-Judice-Ninke", "Stucki", "Atkinson",
           "Burkes", "Sierra", "Stevenson-Arce", "Bayer 2x2", "Bayer 4x4",
           "Bayer 8x8", "Bayer 16x16", "Clustered Dot", "Blue Noise (IGN)",
           "White Noise", "Halftone Dots"], 8),
        F("downscale", "Downscale (0-8)", 3, 0, 8),
        F("threshold", "Threshold (%)", 50, 0, 100),
        B("grayscalePre", "Grayscale Pre-Conversion"),
        B("serpentine", "Serpentine Scan", True),
        {"id": "externalPalette", "type": "layerImage",
         "label": "External Palette Image"},
        B("useExternalPalette", "Use External Palette"),
        I("externalPaletteColors", "External Palette Colours", 8, 2, 32),
        I("adaptiveLevels", "Adaptive Levels Per Channel", 3, 2, 6),
        F("ditherStrength", "Dither Strength (%)", 100, 0, 200),
        F("diffusionStrength", "Diffusion Strength (%)", 85, 0, 150),
        F("brightness", "Brightness (%)", 104, 0, 250),
        F("contrast", "Contrast (%)", 106, 0, 300),
        F("saturation", "Saturation (%)", 108, 0, 250),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("gamma", "Gamma", 1, 0.2, 3),
        F("paletteMix", "Palette Mix (%)", 100, 0, 100),
        B("invertColors", "Invert Colours"),
        F("orderedScale", "Ordered Pattern Scale", 1, 0.5, 4),
        A("patternAngle", "Pattern Angle", 0),
        F("pixelAspect", "Pixel Aspect (%)", 100, 50, 200),
        F("scanlineAmount", "Scanlines (%)", 0, 0, 100),
        F("scanlinePeriod", "Scanline Period (px)", 4, 2, 16),
        F("crtCurvature", "CRT Curvature (%)", 0, 0, 100),
        F("crtVignette", "CRT Vignette (%)", 0, 0, 100),
        F("chromaticFringe", "Chromatic Fringe (px)", 0, 0, 16),
        F("edgeSharpen", "Edge Sharpen (%)", 0, 0, 100),
        F("posterizePre", "Posterize Before (%)", 0, 0, 100),
        B("alphaDither", "Dither Alpha Too"),
        F("textureOpacity", "Texture Opacity (%)", 100, 0, 100),
    ] + glow_params(0, 24) + finish_params(),
    [
        preset("default", "Default"),
        preset("c64-floyd", "C64 Floyd-Steinberg", {"palette": 3,
               "ditherMethod": 0}),
        preset("gameboy", "Game Boy", {"palette": 5, "ditherMethod": 8,
               "downscale": 4, "grayscalePre": True}),
        preset("zx-spectrum", "ZX Spectrum", {"palette": 2,
               "ditherMethod": 9, "downscale": 4}),
        preset("cga-magenta", "CGA Magenta", {"palette": 1,
               "ditherMethod": 8, "downscale": 4}),
        preset("apple-ii", "Apple II", {"palette": 4, "ditherMethod": 0,
               "downscale": 3}),
        preset("pico8", "PICO-8", {"palette": 6, "ditherMethod": 8,
               "downscale": 4}),
        preset("mono-1bit", "1-Bit Mono", {"palette": 13, "ditherMethod": 0,
               "downscale": 2, "grayscalePre": True}),
        preset("atkinson-mac", "Atkinson Mac", {"palette": 14,
               "ditherMethod": 3, "downscale": 2, "grayscalePre": True}),
        preset("halftone-print", "Halftone Print", {"palette": 14,
               "ditherMethod": 14, "downscale": 2, "grayscalePre": True}),
        preset("blue-noise", "Blue Noise Film", {"palette": 20,
               "ditherMethod": 12, "downscale": 0, "adaptiveLevels": 4}),
        preset("crt-tv", "CRT TV", {"palette": 8, "ditherMethod": 9,
               "scanlineAmount": 55, "crtCurvature": 35, "crtVignette": 45,
               "chromaticFringe": 3}),
        preset("neon-retro", "Neon Retro", {"palette": 18,
               "ditherMethod": 8, "glowAmount": 40}),
        preset("adaptive-photo", "Adaptive Photo", {"palette": 20,
               "ditherMethod": 0, "downscale": 1, "adaptiveLevels": 4}),
    ],
    [(FINISH_GLSL + palette_glsl() + r"""
vec3 rd_nearest(vec3 srgb, int pal) {
    if ((useExternalPalette > 0.5 || pal >= 21) && externalPalette_connected) {
        vec3 best = vec3(0.0); float bestDist = 1e9;
        int count = int(clamp(floor(externalPaletteColors + 0.5), 2.0, 32.0));
        for (int i = 0; i < 32; ++i) {
            if (i >= count) break;
            vec2 puv = vec2((float(i) + 0.5) / float(count), 0.5);
            vec3 cand = fx_srgb(fx_straight(textureLod(externalPalette, puv, 0.0)).rgb);
            vec3 d = (srgb - cand) * vec3(0.30, 0.59, 0.11);
            float dist = dot(d, d);
            if (dist < bestDist) { bestDist = dist; best = cand; }
        }
        return best;
    }
    if (pal >= 20) {  // Adaptive Levels (and Custom without a layer)
        float levels = clamp(floor(adaptiveLevels + 0.5), 2.0, 6.0);
        return clamp(floor(clamp(srgb, 0.0, 1.0) * (levels - 1.0) + 0.5) /
                     (levels - 1.0), 0.0, 1.0);
    }
    vec3 best = vec3(0.0); float bestDist = 1e9;
    int count = rd_paletteSize(pal);
    for (int i = 0; i < 16; ++i) {
        if (i >= count) break;
        vec3 cand = rd_paletteColor(pal, i);
        // Perceptual weighting (redmean approximation).
        float rMean = (srgb.r + cand.r) * 0.5;
        vec3 d = srgb - cand;
        float dist = d.r * d.r * (2.0 + rMean) + d.g * d.g * 4.0 +
                     d.b * d.b * (3.0 - rMean);
        if (dist < bestDist) { bestDist = dist; best = cand; }
    }
    return best;
}
vec3 rd_prepare(vec3 rgb) {
    vec3 srgb = fx_srgb(rgb);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(srgb);
        hsv.x = fract(hsv.x + hueShift / 360.0);
        srgb = fx_hsv2rgb(hsv);
    }
    float lum = dot(srgb, vec3(0.299, 0.587, 0.114));
    srgb = mix(vec3(lum), srgb, saturation * 0.01);
    srgb = ((srgb - 0.5) * (contrast * 0.01) + 0.5) * (brightness * 0.01);
    srgb = pow(clamp(srgb, 0.0, 1.0), vec3(gamma));
    if (grayscalePre > 0.5)
        srgb = vec3(dot(srgb, vec3(0.299, 0.587, 0.114)));
    if (posterizePre > 0.01) {
        float steps = mix(64.0, 4.0, posterizePre * 0.01);
        srgb = floor(srgb * steps) / steps;
    }
    if (invertColors > 0.5) srgb = 1.0 - srgb;
    return clamp(srgb, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 luv = aurea_layer_uv(uv);
    vec2 workUv = uv;
    if (crtCurvature > 0.01) {
        vec2 c = luv - 0.5;
        float r2 = dot(c, c);
        vec2 curved = 0.5 + c * (1.0 + r2 * crtCurvature * 0.004);
        workUv = fx_uv(curved * aurea.region.zw);
    }
    vec4 src = fx_straight(fx_src(workUv));
    vec2 p = fx_px(workUv);
    float block = 1.0 + floor(downscale + 0.5);
    vec2 cellSize = vec2(block * pixelAspect * 0.01, block);
    vec2 cellId = floor(p / cellSize);
    vec2 cellCenterPx = (cellId + 0.5) * cellSize;
    vec4 cell = fx_straight(fx_src(fx_uv(cellCenterPx)));
    if (edgeSharpen > 0.01) {
        vec4 blurred = fx_blur_src(fx_uv(cellCenterPx), block * 2.0, 16);
        cell.rgb += (cell.rgb - fx_straight(blurred).rgb) * edgeSharpen * 0.01;
    }
    vec3 srgb = rd_prepare(cell.rgb);
    int pal = int(floor(palette + 0.5));
    int method = int(floor(ditherMethod + 0.5));
    float thresh = (threshold - 50.0) * 0.004;
    vec2 patCell = cellId * orderedScale;
    if (abs(patternAngle) > 0.01)
        patCell = fx_rot(cellId, -patternAngle) * orderedScale;
    float offset = 0.0;
    float strength = ditherStrength * 0.01;
    if (method >= 7 && method <= 10) {
        int order = method - 6;
        offset = (yy_bayer(floor(patCell), order) - 0.5) * 0.42 * strength;
    } else if (method == 11) {
        vec2 m = mod(floor(patCell), 4.0);
        float d = length(m - 1.5);
        offset = (clamp(1.0 - d * 0.45, 0.0, 1.0) - 0.5) * 0.5 * strength;
    } else if (method == 12) {
        float ign = fract(52.9829189 * fract(dot(cellId,
                        vec2(0.06711056, 0.00583715))));
        offset = (ign - 0.5) * 0.34 * strength;
    } else if (method == 13) {
        offset = (fx_hash(cellId + float(seed)) - 0.5) * 0.4 * strength;
    } else if (method == 14) {
        vec2 m = fract(p / (cellSize * 2.2)) - 0.5;
        float lum = dot(srgb, vec3(0.299, 0.587, 0.114));
        offset = (length(m) * 1.4 - (1.0 - lum)) * 0.35 * strength;
    } else {
        // Error-diffusion approximation: neighbour quantisation error
        // feedback (true diffusion is sequential; see research doc).
        float dirSign = 1.0;
        if (serpentine > 0.5 && mod(cellId.y, 2.0) > 0.5) dirSign = -1.0;
        vec2 leftPx = cellCenterPx - vec2(cellSize.x * dirSign, 0.0);
        vec2 topPx = cellCenterPx - vec2(0.0, cellSize.y);
        vec3 leftCol = rd_prepare(fx_straight(fx_src(fx_uv(leftPx))).rgb);
        vec3 topCol = rd_prepare(fx_straight(fx_src(fx_uv(topPx))).rgb);
        vec3 leftErr = leftCol - rd_nearest(leftCol, pal);
        vec3 topErr = topCol - rd_nearest(topCol, pal);
        float wLeft = 0.44; float wTop = 0.31;
        if (method == 3) { wLeft = 0.28; wTop = 0.28; }        // Atkinson
        else if (method == 1 || method == 2) { wLeft = 0.30; wTop = 0.22; }
        else if (method == 6) { wLeft = 0.36; wTop = 0.36; }   // Stevenson-Arce
        vec3 err = (leftErr * wLeft + topErr * wTop) *
                   (diffusionStrength * 0.01) * strength;
        srgb = clamp(srgb + err, 0.0, 1.0);
    }
    vec3 quantized = rd_nearest(clamp(srgb + offset + thresh, 0.0, 1.0), pal);
    vec3 rgb = fx_lin(mix(srgb, quantized, paletteMix * 0.01));
    if (chromaticFringe > 0.01) {
        vec2 fr = fx_uv(vec2(chromaticFringe, 0.0));
        float rC = fx_straight(fx_src(workUv + fr)).r;
        float bC = fx_straight(fx_src(workUv - fr)).b;
        rgb.r = mix(rgb.r, rC, 0.35);
        rgb.b = mix(rgb.b, bC, 0.35);
    }
    if (scanlineAmount > 0.01) {
        float scan = 0.5 + 0.5 * sin(p.y / max(scanlinePeriod, 1.0) * 6.28318);
        rgb *= 1.0 - scan * scanlineAmount * 0.005;
    }
    if (crtVignette > 0.01) {
        float d = length(luv - 0.5) * 1.42;
        rgb *= 1.0 - smoothstep(0.55, 1.05, d) * crtVignette * 0.01;
    }
    float alpha = cell.a;
    if (alphaDither > 0.5)
        alpha = step(yy_bayer(cellId, 2), alpha);
    alpha *= textureOpacity * 0.01;
    vec4 result = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    if (textureOpacity < 99.5)
        result.rgb = mix(src.rgb, result.rgb, textureOpacity * 0.01);
    return fx_out(result);
}
""", None), (GLOW_PASS, 0.25), (GLOW_FINAL, None)],
    96,
))


# ---------------------------------------------------------------- Bevelizer
# Original order: Shape Source, threshold, bevel curve, matcap family/style,
# bevel size, smoothness, height (-100..100), environment rotation, mapping
# mode, randomize. Extras after, finish last.
MATCAP_FAMILIES = ["Crystals", "Matte", "Metallic", "Plastic", "Stylized"]
PLUGINS.append(plugin(
    "bevelizer", "Dragoy", "dragoy", "Bevelizer", "Dragoy 3D",
    "Matcap bevel shading like the original: shape from luma, alpha or a "
    "height map, bevel curve, matcap families (crystals, matte, metallic, "
    "plastic, stylized), size, smoothness, height, environment rotation "
    "and MatCap or Planar mapping.",
    [
        E("shapeSource", "Shape Source", ["Luma", "Alpha", "Height Map Layer"], 1),
        F("shapeThreshold", "Shape Threshold (%)", 45, 0, 100),
        L("heightMapLayer", "Height Map Layer"),
        CURVE("bevelCurve", "Bevel Curve"),
        E("matcapFamily", "MatCap Family", MATCAP_FAMILIES, 2),
        I("matcapStyle", "MatCap Style (82 Total)", 3, 0, 31),
        L("customMatcap", "Custom MatCap Texture"),
        B("useCustomMatcap", "Use Custom MatCap"),
        F("bevelSize", "Bevel Size (px)", 22, 1, 160),
        F("smoothness", "Smoothness (%)", 55, 0, 100),
        F("bevelHeight", "Height (-100 Inset, +100 Raised)", 72, -100, 100),
        A("envRotation", "Environment Rotation", 0),
        E("mappingMode", "Mapping", ["MatCap", "Planar"]),
        F("randomizeAmount", "Randomize Amount (%)", 0, 0, 100),
        E("randomizeMode", "Randomize Mode", ["Smart Jitter", "Full Shuffle"]),
        F("curveMix", "Bevel Curve Mix (%)", 70, 0, 100),
        C("matcapColorA", "MatCap Colour A (Shadow)", "#1B2436"),
        C("matcapColorB", "MatCap Colour B (Mid)", "#8FA8C8"),
        C("matcapColorC", "MatCap Colour C (Highlight)", "#FFFFFF"),
        F("customMatcapMix", "Custom Colours Mix (%)", 0, 0, 100),
        F("envIntensity", "Environment Intensity (%)", 108, 0, 250),
        F("specularAmount", "Specular Amount (%)", 65, 0, 200),
        F("specularSize", "Specular Size (%)", 42, 1, 100),
        F("rimAmount", "Rim Light (%)", 38, 0, 200),
        C("rimColor", "Rim Colour", "#BFE3FF"),
        F("edgeHighlight", "Edge Highlight (%)", 30, 0, 200),
        F("shadowAmount", "Drop Shadow (%)", 35, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 6, -80, 80),
        F("shadowOffsetY", "Shadow Offset Y (px)", 10, -80, 80),
        F("shadowBlur", "Shadow Blur (px)", 14, 0, 80),
        F("innerShadow", "Inner Shadow (%)", 22, 0, 100),
        B("keepOriginalColor", "Tint With Layer Colour"),
        F("originalColorMix", "Layer Colour Mix (%)", 35, 0, 100),
        F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
    ] + glow_params(12, 30) + finish_params(),
    [
        preset("default", "Default"),
        preset("chrome-text", "Chrome Text", {"matcapFamily": 2,
               "matcapStyle": 1, "bevelSize": 28, "envIntensity": 125}),
        preset("gold", "Gold", {"matcapFamily": 2, "matcapStyle": 5,
               "customMatcapMix": 65, "matcapColorA": "#3A2404",
               "matcapColorB": "#C9922E", "matcapColorC": "#FFF3C4"}),
        preset("crystal", "Crystal", {"matcapFamily": 0, "matcapStyle": 2,
               "bevelSize": 34, "specularAmount": 110, "glowAmount": 35}),
        preset("matte-clay", "Matte Clay", {"matcapFamily": 1,
               "matcapStyle": 4, "smoothness": 80, "specularAmount": 12}),
        preset("plastic-toy", "Plastic Toy", {"matcapFamily": 3,
               "matcapStyle": 6, "customMatcapMix": 55,
               "matcapColorA": "#5C0A1E", "matcapColorB": "#E8325C",
               "matcapColorC": "#FFE3EC"}),
        preset("stylized-toon", "Stylized Toon", {"matcapFamily": 4,
               "matcapStyle": 3, "edgeHighlight": 70}),
        preset("inset-engrave", "Inset Engrave", {"bevelHeight": -72,
               "innerShadow": 60, "shadowAmount": 0}),
        preset("deep-emboss", "Deep Emboss", {"bevelHeight": 100,
               "bevelSize": 44, "smoothness": 65}),
        preset("luma-shape", "Luma Shape", {"shapeSource": 0,
               "shapeThreshold": 38}),
        preset("planar-map", "Planar Mapping", {"mappingMode": 1}),
        preset("rotated-env", "Rotated Environment", {"envRotation": 140}),
        preset("randomized", "Randomized", {"randomizeAmount": 70}),
        preset("soft-pillow", "Soft Pillow", {"bevelSize": 60,
               "smoothness": 92, "bevelHeight": 45, "matcapFamily": 1}),
    ],
    [(FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    int source = int(floor(shapeSource + 0.5));
    float h;
    if (source == 0) {
        h = fx_luma(src.rgb);
    } else if (source == 2 && heightMapLayer_connected) {
        vec4 hm = fx_straight(textureLod(heightMapLayer, uv, 0.0));
        h = fx_luma(hm.rgb) * hm.a;
    } else {
        h = src.a;
    }
    float thresh = shapeThreshold * 0.01;
    h = smoothstep(thresh - 0.18, thresh + 0.18, h);
    float curved = clamp(bevelCurve(clamp(h, 0.0, 1.0)), 0.0, 1.0);
    h = mix(h, curved, curveMix * 0.01);
    return fx_out(vec4(vec3(h), src.a));
}
""", None),
     (FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    float radius = mix(1.0, 42.0, smoothness * 0.01) *
                   clamp(bevelSize / 22.0, 0.4, 3.0);
    vec4 blurred = fx_blur_tex(fxa, uv, radius, 40);
    return fx_out(vec4(vec3(blurred.r), blurred.a));
}
""", 0.5),
     (FINISH_GLSL + r"""
float bv_height(vec2 uv) {
    return textureLod(fxb, uv, 0.0).r;
}
vec3 bv_matcap(vec2 muv, int family, int style) {
    // Procedural lit-sphere matcaps per family (own analytic shading).
    float r2 = dot(muv, muv);
    float nz = sqrt(clamp(1.0 - r2, 0.0, 1.0));
    vec3 n = normalize(vec3(muv, nz));
    int familyCount = family == 0 ? 10 : family == 1 ? 31
                    : family == 2 ? 11 : family == 3 ? 12 : 18;
    style = int(mod(float(style), float(familyCount)));
    float styleHue = float(style) * 0.6180339;
    vec3 baseA; vec3 baseB; vec3 baseC;
    if (family == 0) {          // Crystals
        baseA = fx_lin(vec3(0.05, 0.10, 0.28));
        baseB = fx_lin(vec3(0.35, 0.75, 0.95));
        baseC = vec3(1.0);
    } else if (family == 1) {   // Matte
        baseA = fx_lin(vec3(0.16, 0.15, 0.18));
        baseB = fx_lin(vec3(0.55, 0.53, 0.58));
        baseC = fx_lin(vec3(0.92, 0.90, 0.88));
    } else if (family == 2) {   // Metallic
        baseA = fx_lin(vec3(0.04, 0.05, 0.09));
        baseB = fx_lin(vec3(0.45, 0.52, 0.62));
        baseC = vec3(1.0);
    } else if (family == 3) {   // Plastic
        baseA = fx_lin(vec3(0.10, 0.04, 0.16));
        baseB = fx_lin(vec3(0.75, 0.25, 0.45));
        baseC = fx_lin(vec3(1.0, 0.85, 0.92));
    } else {                    // Stylized
        baseA = fx_lin(vec3(0.08, 0.06, 0.22));
        baseB = fx_lin(vec3(0.20, 0.65, 0.85));
        baseC = fx_lin(vec3(1.0, 0.95, 0.65));
    }
    // Per-style hue variation.
    vec3 hsvB = fx_rgb2hsv(fx_srgb(baseB));
    hsvB.x = fract(hsvB.x + (fract(styleHue) - 0.5) * 0.35);
    baseB = fx_lin(fx_hsv2rgb(hsvB));
    if (customMatcapMix > 0.01) {
        float cm = customMatcapMix * 0.01;
        baseA = mix(baseA, matcapColorA.rgb, cm);
        baseB = mix(baseB, matcapColorB.rgb, cm);
        baseC = mix(baseC, matcapColorC.rgb, cm);
    }
    float grad = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 rgb = grad < 0.55 ? mix(baseA, baseB, grad / 0.55)
                           : mix(baseB, baseC, (grad - 0.55) / 0.45);
    // Environment bands (metallic/crystal reflections).
    float bands = sin((n.y * 2.2 + n.x * 0.7) * 6.28318) * 0.5 + 0.5;
    float bandAmt = family == 2 ? 0.30 : (family == 0 ? 0.22 : 0.08);
    rgb *= 1.0 + (bands - 0.5) * bandAmt;
    if (family == 0) {
        // Crystal facets: quantised normal angle sparkle.
        float facet = fx_hash(floor(vec2(atan(n.y, n.x) * 4.0, nz * 5.0)) +
                              float(style) * 3.7);
        rgb *= 0.82 + facet * 0.45;
    }
    if (family == 4) {
        float steps = 4.0;
        rgb = floor(rgb * steps + 0.5) / steps;
    }
    vec3 lightDir = normalize(vec3(-0.45, 0.65, 0.75));
    float spec = pow(max(dot(n, lightDir), 0.0),
                     mix(90.0, 6.0, specularSize * 0.01));
    rgb += baseC * spec * specularAmount * 0.012;
    float rim = pow(1.0 - nz, 2.4);
    rgb += rimColor.rgb * rim * rimAmount * 0.008;
    rgb *= envIntensity * 0.01;
    if (useCustomMatcap > 0.5 && customMatcap_connected) {
        vec4 cm = fx_straight(textureLod(customMatcap, muv * 0.5 + 0.5, 0.0));
        rgb = mix(rgb, cm.rgb * (envIntensity * 0.01), clamp(cm.a, 0.0, 1.0));
    }
    return rgb;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 heightTex = textureLod(fxa, uv, 0.0);
    float h = bv_height(uv);
    float stepPx = max(bevelSize * 0.32, 1.0);
    vec2 ex = fx_uv(vec2(stepPx, 0.0));
    vec2 ey = fx_uv(vec2(0.0, stepPx));
    float hx = bv_height(uv + ex) - bv_height(uv - ex);
    float hy = bv_height(uv + ey) - bv_height(uv - ey);
    float strength = bevelHeight * 0.045;
    vec3 normal = normalize(vec3(-hx * strength * 8.0, hy * strength * 8.0, 1.0));
    int family = int(floor(matcapFamily + 0.5));
    int style = int(floor(matcapStyle + 0.5));
    if (randomizeAmount > 0.01) {
        float jitter = fx_hash(vec2(float(seed), float(style))) - 0.5;
        float famStep = randomizeMode > 0.5 ? 0.05 : 0.008;
        float styleStep = randomizeMode > 0.5 ? 0.32 : 0.06;
        family = int(mod(float(family) +
                         floor(jitter * randomizeAmount * famStep) + 5.0, 5.0));
        style = int(mod(float(style) +
                        floor(jitter * randomizeAmount * styleStep) + 32.0, 32.0));
    }
    vec2 muv;
    if (mappingMode > 0.5) {
        muv = (aurea_layer_uv(uv) - 0.5) * 1.7;
        muv = fx_rot(muv, -envRotation);
        muv = clamp(muv + normal.xy * 0.35, -1.0, 1.0);
    } else {
        muv = fx_rot(normal.xy, -envRotation);
    }
    vec3 rgb = bv_matcap(muv, family, style);
    float slope = clamp(length(vec2(hx, hy)) * 6.0, 0.0, 1.0);
    rgb += vec3(slope) * edgeHighlight * 0.004;
    rgb *= 1.0 - (1.0 - h) * innerShadow * 0.004 * step(0.01, bevelHeight);
    if (keepOriginalColor > 0.5) {
        float lum = fx_luma(rgb);
        rgb = mix(rgb, src.rgb * (0.35 + lum * 1.3), originalColorMix * 0.01);
    }
    float alpha = clamp(heightTex.r * 1.6, 0.0, 1.0);
    alpha = max(alpha, src.a * backgroundOpacity * 0.01);
    vec4 result = vec4(rgb, alpha);
    if (shadowAmount > 0.01) {
        vec2 shadowUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
        float shadowA = fx_blur_tex(fxa, shadowUv, shadowBlur, 24).r;
        vec3 shadowed = result.rgb * (1.0 - shadowA * shadowAmount * 0.006);
        result.rgb = mix(shadowed, result.rgb, alpha);
        result.a = clamp(max(alpha, shadowA * shadowAmount * 0.008), 0.0, 1.0);
    }
    if (glowAmount > 0.01) {
        vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, 24);
        vec3 glowRgb = mix(blurred.rgb, glowColor.rgb * fx_luma(blurred.rgb),
                           glowTint * 0.01);
        result.rgb += glowRgb * glowAmount * 0.003 *
                      smoothstep(glowThreshold * 0.01,
                                 glowThreshold * 0.01 + glowSoftness * 0.01,
                                 fx_luma(rgb));
    }
    result.rgb = yy_finish(result.rgb, uv);
    vec4 comp = fx_composite(result, src, blendMode);
    if (blendMode < 0.5) comp = result;
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
""", None)],
    220,
))

# ---------------------------------------------------------------- Tracery
# Original: blob tracking overlay. Order: colour key, threshold, mask blur,
# mask preview, bounding box, centre marker, connections, arrows, quality.
DIGITS = [
    ["###", "# #", "# #", "# #", "###"],
    [" # ", "## ", " # ", " # ", "###"],
    ["## ", "  #", " # ", "#  ", "###"],
    ["## ", "  #", " # ", "  #", "## "],
    ["# #", "# #", "###", "  #", "  #"],
    ["###", "#  ", "## ", "  #", "## "],
    [" # ", "#  ", "## ", "# #", " # "],
    ["###", "  #", " # ", " # ", " # "],
    [" # ", "# #", " # ", "# #", " # "],
    [" # ", "# #", " ##", "  #", " # "],
]


def digit_glsl():
    lines = ["float tr_digitRow(int digit, int row) {"]
    for di, glyph in enumerate(DIGITS):
        for ri, row in enumerate(glyph):
            bits = 0
            for ci, ch in enumerate(row):
                if ch == "#":
                    bits |= 1 << (2 - ci)
            if bits:
                lines.append(f"    if (digit == {di} && row == {ri}) return {float(bits)};")
    lines.append("    return 0.0;")
    lines.append("}")
    lines.append(r"""
float tr_digit(int digit, vec2 local) {
    if (local.x < 0.0 || local.x > 1.0 || local.y < 0.0 || local.y > 1.0)
        return 0.0;
    int col = int(clamp(floor(local.x * 3.0), 0.0, 2.0));
    int row = int(clamp(floor(local.y * 5.0), 0.0, 4.0));
    float bits = tr_digitRow(digit, row);
    return mod(floor(bits / exp2(float(2 - col))), 2.0);
}
float tr_number(float value, vec2 p, vec2 origin, float digitH) {
    float digitW = digitH * 0.62;
    float mask = 0.0;
    float v = clamp(floor(value + 0.5), 0.0, 9999.0);
    for (int i = 0; i < 4; ++i) {
        float place = pow(10.0, float(3 - i));
        int digit = int(mod(floor(v / place), 10.0));
        vec2 local = (p - origin - vec2(float(i) * digitW * 1.25, 0.0)) /
                     vec2(digitW, digitH);
        mask = max(mask, tr_digit(digit, local));
    }
    return mask;
}
""")
    return "\n".join(lines)


PLUGINS.append(plugin(
    "tracery", "Dragoy", "dragoy", "Tracery", "Dragoy Tracking",
    "Blob-tracking overlay like the original: pick a colour, coloured "
    "regions get bounding boxes, centre markers, connection lines, arrows "
    "and coordinate readouts, with mask preview and quality presets.",
    [
        C("trackColor", "Track Colour", "#FF2E2E"),
        F("colorThreshold", "Colour Threshold (%)", 32, 0, 100),
        F("maskBlur", "Mask Blur (px)", 3, 0, 40),
        B("maskPreview", "Mask Preview"),
        C("bboxColor", "Bounding Box Colour", "#FF2E2E"),
        F("bboxBorderWidth", "Box Border Width (px)", 4, 0, 24),
        F("bboxBorderOpacity", "Box Border Opacity (%)", 100, 0, 100),
        F("bboxFillOpacity", "Box Fill Opacity (%)", 8, 0, 100),
        B("cornerSegmentsOnly", "Corner Segments Only"),
        F("cornerLength", "Corner Segment Length (%)", 28, 4, 50),
        E("centerMarker", "Centre Marker", ["Dot", "Plus", "Cross", "Ring", "None"]),
        F("markerSize", "Marker Size (px)", 9, 1, 60),
        C("markerColor", "Marker Colour", "#2EFF5E"),
        E("connectionMode", "Connections",
          ["Sequential", "Star", "Full Mesh", "Nearest", "None"]),
        C("lineColor", "Connection Colour", "#2EFF5E"),
        F("lineWidth", "Connection Width (px)", 2, 0, 20),
        F("lineOpacity", "Connection Opacity (%)", 85, 0, 100),
        B("showArrows", "Show Arrows"),
        F("arrowSize", "Arrow Size (px)", 14, 2, 60),
        F("arrowAngle", "Arrow Angle (deg)", 28, 5, 80),
        F("arrowPosition", "Arrow Position (%)", 62, 0, 100),
        B("arrowFilled", "Filled Arrows"),
        E("qualityPreset", "Quality Preset",
          ["Draft", "Balanced", "High", "Ultra"], 1),
        I("maxObjects", "Maximum Objects", 512, 1, 512),
        F("trackingGrid", "Tracking Grid Cell (px)", 150, 48, 480),
        F("minBlobCoverage", "Minimum Blob Coverage (%)", 4, 0, 60),
        B("showCoordinates", "Show Coordinate Readouts", True),
        C("textColor", "Readout Colour", "#FFFFFF"),
        F("textSize", "Readout Size (px)", 17, 8, 48),
        B("showIds", "Show Object IDs"),
        F("overlayOpacity", "Overlay Opacity (%)", 100, 0, 100),
        F("sourceDim", "Dim Source (%)", 0, 0, 90),
        B("invertMask", "Invert Mask"),
    ] + glow_params(18, 22) + finish_params(),
    [
        preset("default", "Default"),
        preset("red-tracking", "Red Tracking", {"trackColor": "#FF2E2E",
               "bboxColor": "#FF2E2E", "markerColor": "#2EFF5E"}),
        preset("green-tracking", "Green Tracking", {"trackColor": "#2EFF5E",
               "bboxColor": "#2EFF5E", "markerColor": "#FF2E2E",
               "lineColor": "#FF2E2E"}),
        preset("blue-tracking", "Blue Tracking", {"trackColor": "#2E7CFF",
               "bboxColor": "#2E7CFF", "markerColor": "#FFE93C",
               "lineColor": "#FFE93C"}),
        preset("mask-view", "Mask Preview", {"maskPreview": True}),
        preset("corners-only", "Corner Brackets", {"cornerSegmentsOnly": True,
               "bboxFillOpacity": 0, "bboxBorderWidth": 3.5}),
        preset("star-network", "Star Network", {"connectionMode": 1}),
        preset("full-mesh", "Full Mesh", {"connectionMode": 2,
               "lineOpacity": 55}),
        preset("arrows", "Direction Arrows", {"showArrows": True,
               "arrowSize": 18}),
        preset("hud-minimal", "HUD Minimal", {"bboxFillOpacity": 0,
               "showCoordinates": False, "centerMarker": 1,
               "lineOpacity": 60}),
        preset("dense-scene", "Dense Scene", {"trackingGrid": 84,
               "qualityPreset": 2, "minBlobCoverage": 2}),
        preset("large-objects", "Large Objects", {"trackingGrid": 280,
               "minBlobCoverage": 10}),
        preset("dimmed-source", "Dimmed Source", {"sourceDim": 55,
               "glowAmount": 35}),
        preset("cross-markers", "Cross Markers", {"centerMarker": 2,
               "markerSize": 14, "showIds": True}),
    ],
    [(FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec3 srgb = fx_srgb(src.rgb);
    vec3 key = fx_srgb(trackColor.rgb);
    float dist = length((srgb - key) * vec3(0.55, 0.75, 0.45));
    float thresh = colorThreshold * 0.01;
    float mask = 1.0 - smoothstep(thresh * 0.55, thresh, dist);
    if (invertMask > 0.5) mask = 1.0 - mask;
    mask *= src.a;
    return fx_out(vec4(vec3(mask), mask));
}
""", None),
     (FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_tex(fxa, uv, max(maskBlur, 0.01), 32);
    return fx_out(vec4(vec3(blurred.r), blurred.a));
}
""", 0.5),
     (FINISH_GLSL + digit_glsl() + r"""
float tr_maskAt(vec2 px) {
    return textureLod(fxb, fx_uv(px), 0.0).r;
}
// Estimate one tracking cell's blob: coverage, blobCenter, bounding box.
vec4 tr_cellBlob(vec2 cellOrigin, float cellSize, out vec2 bboxMin,
                 out vec2 bboxMax) {
    vec2 weighted = vec2(0.0); float total = 0.0;
    bboxMin = cellOrigin + cellSize; bboxMax = cellOrigin;
    for (int j = 0; j < 5; ++j) {
        for (int i = 0; i < 5; ++i) {
            vec2 samplePx = cellOrigin +
                (vec2(float(i), float(j)) + 0.5) / 5.0 * cellSize;
            float m = tr_maskAt(samplePx);
            weighted += samplePx * m; total += m;
            if (m > 0.35) {
                bboxMin = min(bboxMin, samplePx - cellSize * 0.1);
                bboxMax = max(bboxMax, samplePx + cellSize * 0.1);
            }
        }
    }
    float coverage = total / 25.0;
    vec2 blobCenter = total > 0.001 ? weighted / total
                                  : cellOrigin + cellSize * 0.5;
    return vec4(blobCenter, coverage, total);
}
float tr_boxBorder(vec2 p, vec2 bMin, vec2 bMax, float width) {
    vec2 center = (bMin + bMax) * 0.5;
    vec2 halfSize = (bMax - bMin) * 0.5;
    vec2 d = abs(p - center) - halfSize;
    float outside = length(max(d, vec2(0.0)));
    float inside = min(max(d.x, d.y), 0.0);
    float sdf = outside + inside;
    return 1.0 - smoothstep(width * 0.5 - 1.0, width * 0.5 + 1.0, abs(sdf));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    if (maskPreview > 0.5) {
        float m = tr_maskAt(p);
        vec3 preview = mix(src.rgb * 0.25, trackColor.rgb, m);
        return fx_out(vec4(yy_finish(preview, uv), 1.0));
    }
    float qualityScale = qualityPreset < 0.5 ? 1.5
                       : qualityPreset < 1.5 ? 1.0
                       : qualityPreset < 2.5 ? 0.72 : 0.5;
    float cellSize = max(trackingGrid * qualityScale, 32.0);
    float estCells = (aurea.region.z * aurea.region.w) / (cellSize * cellSize);
    if (estCells > float(maxObjects))
        cellSize *= sqrt(estCells / max(float(maxObjects), 1.0));
    vec2 cellId = floor(p / cellSize);
    vec2 cellOrigin = cellId * cellSize;
    vec2 bboxMin; vec2 bboxMax;
    vec4 blob = tr_cellBlob(cellOrigin, cellSize, bboxMin, bboxMax);
    float coverage = blob.z;
    bool blobActive = coverage * 100.0 >= minBlobCoverage && coverage > 0.004;
    vec3 rgb = src.rgb * (1.0 - sourceDim * 0.01);
    float alpha = src.a;
    float overlay = overlayOpacity * 0.01;
    int connMode = int(floor(connectionMode + 0.5));
    if (blobActive) {
        // Connection lines to neighbour cell centroids.
        if (connMode != 4 && lineWidth > 0.01) {
            vec2 offsets[4];
            offsets[0] = vec2(1.0, 0.0); offsets[1] = vec2(0.0, 1.0);
            offsets[2] = vec2(1.0, 1.0); offsets[3] = vec2(-1.0, 1.0);
            int linkCount = connMode == 0 ? 1 : (connMode == 3 ? 2 : 4);
            for (int i = 0; i < 4; ++i) {
                if (i >= linkCount) break;
                vec2 nOrigin = cellOrigin + offsets[i] * cellSize;
                vec2 nMin; vec2 nMax;
                vec4 nBlob = tr_cellBlob(nOrigin, cellSize, nMin, nMax);
                if (nBlob.z * 100.0 < minBlobCoverage) continue;
                vec2 target = connMode == 1
                    ? aurea.region.zw * 0.5 : nBlob.xy;
                float lineDist = yy_seg(p, blob.xy, target);
                float lineMask = 1.0 - smoothstep(lineWidth * 0.5 - 1.0,
                                                  lineWidth * 0.5 + 1.0, lineDist);
                rgb = mix(rgb, lineColor.rgb,
                          lineMask * lineOpacity * 0.01 * overlay);
                alpha = max(alpha, lineMask * overlay);
                if (showArrows > 0.5) {
                    vec2 dir = normalize(target - blob.xy + vec2(1e-4));
                    vec2 tip = mix(blob.xy, target, arrowPosition * 0.01);
                    float halfAng = radians(arrowAngle);
                    vec2 wing1 = tip - fx_rot(dir, halfAng) * arrowSize;
                    vec2 wing2 = tip - fx_rot(dir, -halfAng) * arrowSize;
                    float arrowDist = min(yy_seg(p, tip, wing1),
                                          yy_seg(p, tip, wing2));
                    if (arrowFilled > 0.5)
                        arrowDist = min(arrowDist, yy_seg(p, wing1, wing2));
                    float arrowMask = 1.0 - smoothstep(lineWidth * 0.5,
                                                       lineWidth * 0.5 + 1.5,
                                                       arrowDist);
                    rgb = mix(rgb, lineColor.rgb, arrowMask * overlay);
                    alpha = max(alpha, arrowMask * overlay);
                }
            }
        }
        // Bounding box fill + border (or corner brackets).
        vec2 inBox = step(bboxMin, p) * step(p, bboxMax);
        float fillMask = inBox.x * inBox.y;
        rgb = mix(rgb, bboxColor.rgb, fillMask * bboxFillOpacity * 0.01 * overlay);
        float border = tr_boxBorder(p, bboxMin, bboxMax, bboxBorderWidth);
        if (cornerSegmentsOnly > 0.5) {
            vec2 boxSize = bboxMax - bboxMin;
            float cl = cornerLength * 0.01;
            vec2 rel = (p - bboxMin) / max(boxSize, vec2(1.0));
            float nearCornerX = step(rel.x, cl) + step(1.0 - cl, rel.x);
            float nearCornerY = step(rel.y, cl) + step(1.0 - cl, rel.y);
            border *= clamp(nearCornerX + nearCornerY - 1.0, 0.0, 1.0) +
                      step(0.5, nearCornerX) * step(0.5, nearCornerY);
            border = clamp(border, 0.0, 1.0);
        }
        rgb = mix(rgb, bboxColor.rgb,
                  border * bboxBorderOpacity * 0.01 * overlay);
        alpha = max(alpha, border * overlay);
        // Centre marker.
        int marker = int(floor(centerMarker + 0.5));
        vec2 mp = p - blob.xy;
        float markerMask = 0.0;
        if (marker == 0)
            markerMask = 1.0 - smoothstep(markerSize * 0.5 - 1.0,
                                          markerSize * 0.5 + 1.0, length(mp));
        else if (marker == 1)
            markerMask = max(1.0 - smoothstep(1.5, 2.5, abs(mp.x)),
                             1.0 - smoothstep(1.5, 2.5, abs(mp.y))) *
                         step(length(mp), markerSize);
        else if (marker == 2) {
            float d1 = abs(mp.x - mp.y) * 0.7071;
            float d2 = abs(mp.x + mp.y) * 0.7071;
            markerMask = (1.0 - smoothstep(1.5, 2.5, min(d1, d2))) *
                         step(length(mp), markerSize);
        } else if (marker == 3)
            markerMask = 1.0 - smoothstep(1.5, 2.5,
                                          abs(length(mp) - markerSize * 0.7));
        rgb = mix(rgb, markerColor.rgb, markerMask * overlay);
        alpha = max(alpha, markerMask * overlay);
        // Coordinate + ID readouts above the box.
        if (showCoordinates > 0.5) {
            vec2 textOrigin = vec2(bboxMin.x, bboxMin.y - textSize - 6.0);
            float textMask = tr_number(blob.x, p, textOrigin, textSize);
            textMask = max(textMask, tr_number(blob.y, p,
                textOrigin + vec2(textSize * 3.4, 0.0), textSize));
            rgb = mix(rgb, textColor.rgb, textMask * overlay);
            alpha = max(alpha, textMask * overlay);
        }
        if (showIds > 0.5) {
            float idValue = mod(cellId.x * 7.0 + cellId.y * 13.0, 100.0);
            vec2 idOrigin = vec2(bboxMax.x - textSize * 1.7,
                                 bboxMin.y - textSize - 6.0);
            float idMask = tr_number(idValue, p, idOrigin, textSize);
            rgb = mix(rgb, textColor.rgb, idMask * overlay);
            alpha = max(alpha, idMask * overlay);
        }
    }
    if (glowAmount > 0.01) {
        float m = fx_blur_tex(fxb, uv, glowRadius, 24).r;
        vec3 glowRgb = mix(bboxColor.rgb, glowColor.rgb, glowTint * 0.01);
        rgb += glowRgb * m * glowAmount * 0.0016 *
               smoothstep(glowThreshold * 0.01,
                          glowThreshold * 0.01 + glowSoftness * 0.01, m);
    }
    rgb = yy_finish(rgb, uv);
    vec4 result = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    vec4 comp = fx_composite(result, src, blendMode);
    if (blendMode < 0.5) comp = result;
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
""", None)],
    260,
))


def write_aep():
    """docs/aep/mine_andrewyang.json: original params first (aeLabel/unit
    from the documented control), extensions flagged. Param matchNames
    are not public for these vendors -> null, never invented."""
    import re as _re
    out = []
    for slug, manifest, _shaders in PLUGINS:
        orig = set(ORIGINAL_IDS[slug])
        match, confidence = AE_MATCH.get(slug, (None, AE_MATCH_MISSING))
        params = []
        for q in manifest["params"]:
            label = q["label"]
            m = _re.search(r"\(([^)]*)\)\s*$", label)
            unit = m.group(1) if m else None
            ae_label = label[:m.start()].strip() if m else label
            is_orig = q["id"] in orig
            params.append({
                "id": q["id"],
                "aeMatchName": None,
                "aeLabel": ae_label if is_orig else None,
                "unit": unit if is_orig else None,
                "scale": 1,
                "extension": not is_orig,
            })
        out.append({
            "pluginId": manifest["id"],
            "slug": slug,
            "aeMatchName": match,
            "aeName": manifest["name"]["en"],
            "matchNameVerified": False,
            "matchNameConfidence": confidence,
            "notes": ("Original controls first in documented order; param "
                      "matchNames not public (null). Point params are uv "
                      "0..1 here vs comp px in AE; percent/degree units "
                      "match. Needs sample AEP to verify."),
            "params": params,
        })
    path = ROOT / "docs" / "aep" / "mine_andrewyang.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"aep: {path.relative_to(ROOT)} ({len(out)} effects)")


def main():
    import re as _re
    for slug, manifest, shaders in PLUGINS:
        # Every param must be referenced in GLSL (layerImage via
        # <id>_connected / sampler; curve/gradient as a call).
        all_glsl = "\n".join(shaders.values())
        for q in manifest["params"]:
            assert _re.search(rf"\b{_re.escape(q['id'])}\b", all_glsl), \
                (slug, q["id"], "unused in GLSL")
        # Default preset must list every param default explicitly (app rule).
        defaults = {}
        for p in manifest["params"]:
            if p["type"] in ("curve", "gradient", "layerImage", "layer"):
                continue
            defaults[p["id"]] = p["default"]
        for pr in manifest["presets"]:
            merged = dict(defaults)
            merged.update(pr["set"])
            pr["set"] = merged
            assert pr["set"], (slug, pr["id"])
        out = ROOT / "plugins" / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n")
        for fname, body in shaders.items():
            (out / fname).write_text(SHARED.rstrip() + "\n\n" + body.strip() + "\n")
        print(f"{slug}: {len(manifest['params'])} params, "
              f"{len(manifest['presets'])} presets, {len(shaders)} passes")
    write_aep()


if __name__ == "__main__":
    main()
