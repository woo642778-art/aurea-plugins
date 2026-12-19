#!/usr/bin/env python3
"""V3 pass, BorisFX Continuum group 4 (14 plugins), idempotent.

Original BCC control sets first (exact documented labels/order; defaults and
ranges are documented only in a few cases -- Boris FX docs rarely publish
them, so mapped controls keep the existing promo defaults/ranges and new
controls default to values that leave the promo look unchanged), then the
existing v2 invented controls as legacy extensions, then shared functional
extension sections (matte, per-channel grade, hue ranges, detail, glow,
transform, animation, output/dither) wired in a wrapper around the final
pass core. cx_missing cores (templated stubs) and Light Leaks (4-generator
original) are rewritten here. Mapping: docs/aep/continuum_g4.json.
AE matchNames are unverified (see mapping notes) except two legacy names
from a BCC7-era list. Run: python3 tools/batches/cx_v3_g4.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src"
SHARED = (ROOT / "tools" / "shared.glsl").read_text()
MARK = "// ---- V3WRAP (cx_v3_g4) ----"

# ---- param spec helpers -------------------------------------------------
# Each spec is a manifest param dict plus _unit/_orig metadata for mapping.
def F(i, label, d, lo, hi, vis=None, unit=""):
    p = {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    p["_unit"] = unit or ("%" if "(%)" in label else "px" if "(px)" in label else "")
    return p
def I(i, label, d, lo, hi, vis=None, unit=""):
    p = F(i, label, d, lo, hi, vis, unit); p["type"] = "int"; return p
def B(i, label, d, vis=None):
    p = {"id": i, "type": "bool", "label": label, "default": bool(d), "_unit": "bool"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p
def E(i, label, opts, d=0, vis=None):
    p = {"id": i, "type": "enum", "label": label, "options": opts, "default": d, "_unit": "enum"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p
def C(i, label, d, vis=None):
    p = {"id": i, "type": "color", "label": label, "default": d, "_unit": "color"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p
def P(i, label, d=(0.5, 0.5), vis=None):
    p = {"id": i, "type": "point", "label": label, "default": list(d), "_unit": "point (uv; AE px unverified)"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p
def A(i, label, d=0, lo=-360, hi=360, vis=None):
    p = {"id": i, "type": "angle", "label": label, "default": d, "min": lo, "max": hi, "_unit": "degrees"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p
def LI(i, label, vis=None):
    p = {"id": i, "type": "layerImage", "label": label, "_unit": "layer"}
    if vis: p["visible_if"] = {"param": vis[0], "equals": vis[1]}
    return p

BLEND12 = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
           "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
ONOFF = ["Off", "On"]

# ---- shared extension sections (neutral defaults, visible_if toggles) ---
COMPACT_OMIT = {"xMatteThreshold","xTemp","xTint","xVibrance","xHueRangeWidth",
                "xHueSat","xClarity","xDetailRadius","xGlowThreshold","xGlowColor",
                "xOffsetX","xOffsetY","xAnimSpeed"}
def ext_params(full, compact=False):
    m = ("xMatteOn", 1); g = ("xGradeOn", 1); h = ("xHueOn", 1)
    d = ("xDetailOn", 1); gl = ("xGlowOn", 1); t = ("xTransformOn", 1)
    an = ("xAnimOn", 1); o = ("xOutputOn", 1)
    ps = [
        E("xMatteOn", "Ext Matte", ONOFF, 0),
        E("xMatteMode", "Ext Matte: Mode", ["Shape", "Luma", "Alpha", "Chroma", "Hue", "Gradient"], 0, m),
        P("xMatteCenter", "Ext Matte: Center", (0.5, 0.5), m),
        F("xMatteSize", "Ext Matte: Size (%)", 70, 5, 200, m),
        F("xMatteFeather", "Ext Matte: Feather (%)", 35, 0, 100, m),
        F("xMatteThreshold", "Ext Matte: Threshold (%)", 50, 0, 100, m),
        B("xMatteInvert", "Ext Matte: Invert", False, m),
        F("xMatteAmount", "Ext Matte: Amount (%)", 100, 0, 100, m),
        E("xGradeOn", "Ext Grade", ONOFF, 0),
        F("xExposure", "Ext Grade: Exposure (stops)", 0, -3, 3, g, "stops"),
        F("xTemp", "Ext Grade: Temperature (%)", 0, -100, 100, g),
        F("xTint", "Ext Grade: Tint (%)", 0, -100, 100, g),
        F("xVibrance", "Ext Grade: Vibrance (%)", 0, -100, 100, g),
        F("xGainR", "Ext Grade: Red Gain (%)", 100, 0, 300, g),
        F("xGainG", "Ext Grade: Green Gain (%)", 100, 0, 300, g),
        F("xGainB", "Ext Grade: Blue Gain (%)", 100, 0, 300, g),
        E("xHueOn", "Ext Hue Ranges", ONOFF, 0),
        A("xHueReds", "Ext Hue: Reds", 0, -180, 180, h),
        A("xHueYellows", "Ext Hue: Yellows", 0, -180, 180, h),
        A("xHueGreens", "Ext Hue: Greens", 0, -180, 180, h),
        A("xHueCyans", "Ext Hue: Cyans", 0, -180, 180, h),
        A("xHueBlues", "Ext Hue: Blues", 0, -180, 180, h),
        A("xHueMagentas", "Ext Hue: Magentas", 0, -180, 180, h),
        F("xHueRangeWidth", "Ext Hue: Range Width (%)", 60, 10, 100, h),
        F("xHueSat", "Ext Hue: Saturation (%)", 0, -100, 100, h),
        E("xDetailOn", "Ext Detail", ONOFF, 0),
        F("xSharpen", "Ext Detail: Sharpen (%)", 0, -100, 200, d),
        F("xClarity", "Ext Detail: Clarity (%)", 0, -100, 100, d),
        F("xDetailRadius", "Ext Detail: Radius (px)", 6, 0.5, 60, d),
        E("xGlowOn", "Ext Glow", ONOFF, 0),
        F("xGlowAmount", "Ext Glow: Amount (%)", 0, 0, 300, gl),
        F("xGlowRadius", "Ext Glow: Radius (px)", 32, 1, 240, gl),
        F("xGlowThreshold", "Ext Glow: Threshold (%)", 60, 0, 100, gl),
        C("xGlowColor", "Ext Glow: Color", "#ffffff", gl),
        E("xTransformOn", "Ext Transform", ONOFF, 0),
        F("xOffsetX", "Ext Transform: Offset X (px)", 0, -1000, 1000, t),
        F("xOffsetY", "Ext Transform: Offset Y (px)", 0, -1000, 1000, t),
        F("xScale", "Ext Transform: Scale (%)", 100, 10, 400, t),
        A("xRotation", "Ext Transform: Rotation", 0, -360, 360, t),
        E("xAnimOn", "Ext Animation", ONOFF, 0),
        F("xAnimAmount", "Ext Anim: Amount (%)", 0, 0, 100, an),
        F("xAnimSpeed", "Ext Anim: Speed (x)", 1, 0, 5, an, "x"),
        E("xAnimTarget", "Ext Anim: Target", ["Glow", "Exposure", "Matte Size", "Hue", "Opacity"], 0, an),
        E("xOutputOn", "Ext Output", ONOFF, 1),
        F("xOpacity", "Ext Output: Opacity (%)", 100, 0, 100, o),
        E("xBlendMode", "Ext Output: Blend Mode", BLEND12, 0, o),
        F("xDither", "Ext Output: Dither (%)", 0, 0, 100, o),
        E("xView", "Ext Output: View", ["Output", "Matte", "Source", "Difference"], 0, o),
    ]
    if full:
        ps += [
            F("xMatteAspect", "Ext Matte: Aspect", 1, 0.2, 5, m),
            A("xMatteAngle", "Ext Matte: Angle", 0, -360, 360, m),
            F("xMatteSoftness", "Ext Matte: Softness (%)", 25, 0, 100, m),
            C("xMatteColor", "Ext Matte: Key Color", "#00ff00", m),
            F("xMatteTolerance", "Ext Matte: Tolerance (%)", 35, 0, 100, m),
            F("xOffsetR", "Ext Grade: Red Offset (%)", 0, -50, 50, g),
            F("xOffsetG", "Ext Grade: Green Offset (%)", 0, -50, 50, g),
            F("xOffsetB", "Ext Grade: Blue Offset (%)", 0, -50, 50, g),
            F("xGammaR", "Ext Grade: Red Gamma", 1, 0.2, 3, g),
            F("xGammaG", "Ext Grade: Green Gamma", 1, 0.2, 3, g),
            F("xGammaB", "Ext Grade: Blue Gamma", 1, 0.2, 3, g),
            F("xBlackPoint", "Ext Grade: Black Point (%)", 0, -50, 50, g),
            F("xWhitePoint", "Ext Grade: White Point (%)", 100, 50, 150, g),
            F("xSharpenRadius", "Ext Detail: Sharpen Radius (px)", 2, 0.5, 20, d),
            F("xDetailThreshold", "Ext Detail: Threshold (%)", 10, 0, 100, d),
            F("xTexture", "Ext Detail: Texture (%)", 0, -100, 100, d),
            F("xGlowColorize", "Ext Glow: Colorize (%)", 0, 0, 100, gl),
            E("xGlowBlend", "Ext Glow: Blend", ["Add", "Screen", "Normal"], 0, gl),
            E("xGlowQuality", "Ext Glow: Quality", ["Fast", "Medium", "High"], 1, gl),
            F("xScaleX", "Ext Transform: Scale X (%)", 100, 10, 400, t),
            F("xScaleY", "Ext Transform: Scale Y (%)", 100, 10, 400, t),
            B("xFlipX", "Ext Transform: Flip X", False, t),
            B("xFlipY", "Ext Transform: Flip Y", False, t),
            P("xAnchor", "Ext Transform: Anchor", (0.5, 0.5), t),
            F("xAnimPhase", "Ext Anim: Phase (s)", 0, 0, 60, an, "s"),
            E("xAnimWave", "Ext Anim: Waveform", ["Sine", "Triangle", "Square", "Noise"], 0, an),
            F("xAnimSeed", "Ext Anim: Seed", 7, 0, 999, an),
            F("xBlendAmount", "Ext Output: Blend Amount (%)", 100, 0, 100, o),
            F("xDitherScale", "Ext Output: Dither Scale (px)", 1, 0.5, 8, o),
            E("xClampMode", "Ext Output: Clamp", ["None", "Soft", "Hard"], 0, o),
            E("xAlphaMode", "Ext Output: Alpha", ["Keep", "Source", "Opaque", "Matte"], 0, o),
        ]
    if compact:
        ps = [p for p in ps if p["id"] not in COMPACT_OMIT]
    return ps

# ---- wrapper GLSL (final pass) ------------------------------------------
WRAP = r'''
float v3_hueDist(float a, float b) { float d = abs(a - b); return min(d, 1.0 - d); }
float v3_animVal() {
    if (xAnimOn < 0.5 || xAnimAmount < 0.01) return 0.0;
    float ph = 0.0; float wv = 0.0; float sd = 7.0;
#if V3_EXTRA
    ph = xAnimPhase; wv = xAnimWave; sd = xAnimSeed;
#endif
    float spd = 1.0;
#if !V3_COMPACT
    spd = xAnimSpeed;
#endif
    float tt = aurea.time.x * spd + ph;
    float s = sin(tt * 6.2831853);
    int wi = int(floor(wv + 0.5));
    if (wi == 1) s = 2.0 * abs(2.0 * fract(tt) - 1.0) - 1.0;
    else if (wi == 2) s = fract(tt) < 0.5 ? 1.0 : -1.0;
    else if (wi == 3) s = fx_hash(vec2(floor(tt * 8.0), sd)) * 2.0 - 1.0;
    return s * xAnimAmount / 100.0;
}
float v3_matte(vec2 uv, vec4 srcP, float anim) {
    if (xMatteOn < 0.5) return 1.0;
    vec4 s = fx_straight(srcP);
    float asp = 1.0; float ang = 0.0; float soft = 0.25; float tol = 0.35;
    vec3 key = vec3(0.0, 1.0, 0.0);
#if V3_EXTRA
    asp = xMatteAspect; ang = xMatteAngle; soft = xMatteSoftness / 100.0;
    tol = xMatteTolerance / 100.0; key = xMatteColor.rgb;
#endif
    int modeK = int(floor(xMatteMode + 0.5));
    float m = 1.0;
    float thr = 0.5;
#if !V3_COMPACT
    thr = xMatteThreshold / 100.0;
#endif
    if (modeK == 0 || modeK == 5) {
        vec2 d = uv - xMatteCenter;
        d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        d = fx_rot(d, -ang);
        d.x /= max(asp, 0.05);
        float size = max(xMatteSize / 100.0 * 0.5 * (1.0 + (xAnimTarget > 1.5 && xAnimTarget < 2.5 ? anim * 0.5 : 0.0)), 0.01);
        float dist = modeK == 0 ? length(d) : abs(d.y);
        m = 1.0 - smoothstep(size * (1.0 - xMatteFeather / 100.0), size, dist);
    } else if (modeK == 1) {
        m = smoothstep(thr - soft * 0.5, thr + soft * 0.5, fx_luma(s.rgb));
    } else if (modeK == 2) {
        m = smoothstep(thr - soft * 0.5, thr + soft * 0.5, s.a);
    } else if (modeK == 3) {
        m = 1.0 - smoothstep(tol * 0.5, tol * 0.5 + soft, length(s.rgb - key));
    } else {
        vec3 hsv = fx_rgb2hsv(max(s.rgb, vec3(0.0)));
        vec3 kh = fx_rgb2hsv(key);
        m = (1.0 - smoothstep(tol * 0.25, tol * 0.25 + soft * 0.5, v3_hueDist(hsv.x, kh.x))) * smoothstep(0.05, 0.3, hsv.y);
    }
    if (xMatteInvert > 0.5) m = 1.0 - m;
    return mix(1.0, clamp(m, 0.0, 1.0), xMatteAmount / 100.0);
}
vec2 v3_transform(vec2 uv) {
    if (xTransformOn < 0.5) return uv;
    vec2 anchor = vec2(0.5);
    vec2 scl = vec2(xScale / 100.0);
    vec2 flip = vec2(1.0);
#if V3_EXTRA
    anchor = xAnchor;
    scl *= vec2(xScaleX, xScaleY) / 100.0;
    flip = vec2(xFlipX > 0.5 ? -1.0 : 1.0, xFlipY > 0.5 ? -1.0 : 1.0);
#endif
    vec2 d = (uv - anchor) * flip;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -xRotation);
    d.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 off = vec2(0.0);
#if !V3_COMPACT
    off = vec2(xOffsetX, xOffsetY);
#endif
    return anchor + d / max(scl, vec2(0.02)) - fx_uv(off);
}
vec3 v3_grade(vec3 c, float anim) {
    if (xGradeOn < 0.5) return c;
    float expo = xExposure + (xAnimTarget > 0.5 && xAnimTarget < 1.5 ? anim : 0.0);
    c *= exp2(expo);
    c *= vec3(xGainR, xGainG, xGainB) / 100.0;
#if !V3_COMPACT
    c *= vec3(1.0 + xTemp / 200.0, 1.0 + xTint / 300.0, 1.0 - xTemp / 200.0);
#endif
#if V3_EXTRA
    c = (c - xBlackPoint / 100.0) / max(xWhitePoint / 100.0 - xBlackPoint / 100.0, 0.05);
    c += vec3(xOffsetR, xOffsetG, xOffsetB) / 100.0;
    c = pow(max(c, vec3(0.0)), 1.0 / max(vec3(xGammaR, xGammaG, xGammaB), vec3(0.05)));
#endif
    float l = fx_luma(c);
    float vib = 1.0;
#if !V3_COMPACT
    vib = 1.0 + (xVibrance / 100.0) * (1.0 - clamp(abs(l - 0.18) * 2.0, 0.0, 1.0));
#endif
    return max(mix(vec3(l), c, vib), vec3(0.0));
}
vec3 v3_hueRanges(vec3 c, float anim) {
    if (xHueOn < 0.5) return c;
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float w = 0.096;
#if !V3_COMPACT
    w = xHueRangeWidth / 100.0 * 0.16;
#endif
    float shift = 0.0;
    shift += xHueReds * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.0)));
    shift += xHueYellows * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.1667)));
    shift += xHueGreens * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.3333)));
    shift += xHueCyans * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.5)));
    shift += xHueBlues * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.6667)));
    shift += xHueMagentas * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.8333)));
    if (xAnimTarget > 2.5 && xAnimTarget < 3.5) shift += anim * 1.5708;
    hsv.x = fract(hsv.x + shift / 6.2831853);
#if !V3_COMPACT
    hsv.y = clamp(hsv.y * (1.0 + xHueSat / 100.0), 0.0, 1.0);
#endif
    return fx_hsv2rgb(hsv);
}
vec4 aurea_main(vec2 uv) {
    float anim = v3_animVal();
    vec2 quv = v3_transform(uv);
    vec4 coreP = cx_v3_core(quv);
    vec4 srcP = fx_src(uv);
    vec4 colP = coreP;
    //__HOOK__
    float matte = v3_matte(uv, srcP, anim);
    colP = mix(srcP, colP, matte);
    vec4 s = fx_straight(colP);
    vec3 c = s.rgb;
    float clarityAmt = 0.0; float detailRad = 6.0;
#if !V3_COMPACT
    clarityAmt = xClarity; detailRad = xDetailRadius;
#endif
    if (xDetailOn > 0.5 && (abs(xSharpen) > 0.01 || abs(clarityAmt) > 0.01)) {
        float sr = detailRad;
#if V3_EXTRA
        sr = xSharpenRadius;
#endif
        vec3 blurS = fx_straight(fx_blur_src(uv, sr, 16)).rgb;
        vec3 blurC = fx_straight(fx_blur_src(uv, detailRad * 4.0, 16)).rgb;
        vec3 det = (fx_straight(srcP).rgb - blurS) * (xSharpen / 100.0)
                 + (fx_straight(srcP).rgb - blurC) * (clarityAmt / 100.0) * 0.6;
#if V3_EXTRA
        float dthr = xDetailThreshold / 100.0 * 0.2;
        det *= smoothstep(dthr, dthr + 0.05, length(det));
        det += (fx_noise(fx_px(uv) / 2.0) - 0.5) * (xTexture / 100.0) * 0.2;
#endif
        c = max(c + det, vec3(0.0));
    }
    float glowAmtK = xGlowAmount * (xAnimTarget < 0.5 ? 1.0 + anim : 1.0);
    if (xGlowOn > 0.5 && glowAmtK > 0.01) {
        int taps = 24;
        float colorize = 0.0; float gblend = 0.0;
#if V3_EXTRA
        taps = xGlowQuality < 0.5 ? 12 : (xGlowQuality < 1.5 ? 24 : 40);
        colorize = xGlowColorize / 100.0; gblend = xGlowBlend;
#endif
        vec3 gb = fx_straight(fx_blur_src(uv, xGlowRadius, taps)).rgb;
        float gthr = 0.6; vec3 gcolr = vec3(1.0);
#if !V3_COMPACT
        gthr = xGlowThreshold / 100.0; gcolr = xGlowColor.rgb;
#endif
        vec3 bright = fx_bright(vec4(gb, 1.0), gthr, 0.25).rgb;
        bright = mix(bright, bright * gcolr * 2.0, colorize);
        vec3 gcol = bright * (glowAmtK / 100.0);
        int gm = int(floor(gblend + 0.5));
        if (gm == 1) c = c + gcol - c * gcol;
        else if (gm == 2) c = mix(c, gcol, clamp(glowAmtK / 200.0, 0.0, 1.0));
        else c += gcol;
    }
    c = v3_hueRanges(v3_grade(c, anim), anim);
    float alpha = s.a;
    float opacity = 1.0; float blendAmtK = 1.0;
    if (xOutputOn > 0.5) {
        opacity = xOpacity / 100.0 * (xAnimTarget > 3.5 ? 1.0 + anim * 0.5 : 1.0);
        vec3 blended = fx_blend(fx_straight(srcP).rgb, max(c, vec3(0.0)), xBlendMode);
#if V3_EXTRA
        blendAmtK = xBlendAmount / 100.0;
        int am = int(floor(xAlphaMode + 0.5));
        if (am == 1) alpha = srcP.a;
        else if (am == 2) alpha = 1.0;
        else if (am == 3) alpha = matte;
        int cm2 = int(floor(xClampMode + 0.5));
        if (cm2 == 1) c = c / (1.0 + max(c - 1.0, vec3(0.0)));
        else if (cm2 == 2) c = clamp(c, 0.0, 1.0);
#endif
        c = mix(c, blended, blendAmtK);
        if (xDither > 0.01) {
            float dscale = 1.0;
#if V3_EXTRA
            dscale = xDitherScale;
#endif
            c += (fx_hash(floor(fx_px(uv) / max(dscale, 0.25))) - 0.5) * (xDither / 100.0) / 64.0;
        }
        int vm = int(floor(xView + 0.5));
        if (vm == 1) { c = vec3(matte); alpha = 1.0; }
        else if (vm == 2) { c = fx_straight(srcP).rgb; alpha = srcP.a; }
        else if (vm == 3) { c = abs(c - fx_straight(srcP).rgb) * 4.0; alpha = 1.0; }
    }
    return fx_out(vec4(max(c, vec3(0.0)), clamp(alpha * opacity, 0.0, 1.0)));
}
'''

# ---- original control sets (documented labels/order) --------------------
# Mapped ids reuse existing core params (promo defaults/ranges kept).
# New ids are wired in the per-plugin hook. visible_if mirrors group toggles.
def orig_cartoon():
    return [
        E("view", "View", ["Output", "Background", "Lines", "Cartoon Matte"], 0),
        E("temporalSmoothing", "Temporal Smoothing", ["Off", "On", "Lines Only"], 0),
        F("soften", "Soften", 14, 0, 60, unit="px (unverified)"),
        B("cartoonOn", "Cartoon On", True),
        F("cartoonMix", "Cartoon Mix", 100, 0, 100, unit="% (unverified)"),
        F("contourLevels", "Cartoon Levels", 6, 2, 24),
        B("linesOn", "Lines On", True),
        F("lineThreshold", "Line Threshold", 18, 0, 100, unit="% (unverified)"),
        F("lineWidth", "Line Width", 2.2, 0.5, 10, unit="px (unverified)"),
        F("lineSoftness", "Line Soften", 35, 0, 100, unit="% (unverified)"),
        # Advanced Group
        F("boostContrast", "Boost Contrast", 0, -100, 100, unit="% (unverified)"),
        F("softenMaxDeviation", "Soften Max Deviation", 28, 2, 100, unit="% (unverified)"),
        F("softenIterations", "Soften Iterations", 2, 1, 5),
        # Cartoon Group
        E("softenOrder", "Soften Order", ["Before Cartoon", "After Cartoon", "Both"], 0),
        B("backgroundOnly", "Background Only", False),
        B("useMatte", "Use Matte", False),
        F("minimumMix", "Minimum Mix", 0, 0, 100, ("useMatte", 1), "% (unverified)"),
        F("matteThreshold", "Matte Threshold", 50, 0, 100, ("useMatte", 1), "% (unverified)"),
        F("expandMatte", "Expand Matte", 0, 0, 60, ("useMatte", 1), "px (unverified)"),
        F("hardenMatte", "Harden Matte", 0, 0, 100, ("useMatte", 1), "% (unverified)"),
        F("softerCartoon", "Softer Cartoon", 25, 0, 100, unit="% (unverified)"),
        # Lines Group
        F("lineDetail", "Detail", 50, 0, 100, ("linesOn", 1), "% (unverified)"),
        F("lineIntensity", "Intensity", 100, 0, 300, ("linesOn", 1), "% (unverified)"),
        F("lineGamma", "Gamma", 1, 0.2, 3, ("linesOn", 1)),
        F("thicken", "Thicken", 0, 0, 6, ("linesOn", 1), "px (unverified)"),
        F("lineBlur", "Blur", 1.2, 0, 8, ("linesOn", 1), "px (unverified)"),
        F("lineMedian", "Median", 0, 0, 20, ("linesOn", 1), "px (unverified)"),
        F("contractExpand", "Contract/Expand", 0, -20, 20, ("linesOn", 1), "px (unverified)"),
        B("invertLines", "Invert Lines", False, ("linesOn", 1)),
        C("lineColor", "Line Color", "#101010", ("linesOn", 1)),
        F("lineOpacity", "Opacity", 90, 0, 100, ("linesOn", 1), "% (unverified)"),
        E("lineApplyMode", "Line Apply Mode", BLEND12, 0, ("linesOn", 1)),
        F("lineApplyMix", "Line Apply Mix", 0, 0, 100, ("linesOn", 1), "% (unverified)"),
        F("mixOriginal", "Mix With Original", 0, 0, 100, unit="% (unverified)"),
    ]
# softenMaxDeviation maps onto core rangeSigma semantics via hook scaling is
# impossible (macro); instead legacy rangeSigma is dropped from params and
# the core shader token is renamed rangeSigma -> softenMaxDeviation.
# contourOn/contourSoftness legacy ids renamed cartoonOn/softerCartoon too.
CARTOON_RENAME = {"rangeSigma": "softenMaxDeviation", "contourOn": "cartoonOn",
                  "contourSoftness": "softerCartoon"}
HOOK_CARTOON = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        vec3 srcC = fx_straight(srcP).rgb;
        if (cartoonMix < 99.5) c0 = mix(srcC, c0, cartoonMix / 100.0);
        if (abs(boostContrast) > 0.01) c0 = (c0 - 0.18) * (1.0 + boostContrast / 100.0) + 0.18;
        if (temporalSmoothing > 0.5) {
            vec3 tb = fx_straight(fx_blur_src(quv, 3.0, 12)).rgb;
            c0 = mix(c0, tb, temporalSmoothing > 1.5 ? 0.18 : 0.35);
        }
        if (softenOrder > 0.5) {
            vec3 sb = fx_straight(fx_blur_src(quv, max(soften * 0.4, 0.5), 16)).rgb;
            c0 = mix(c0, sb, softenOrder > 1.5 ? 0.3 : 0.45);
        }
        if (useMatte > 0.5) {
            float prot = smoothstep(matteThreshold / 100.0 - 0.1 - hardenMatte / 500.0,
                                    matteThreshold / 100.0 + 0.1, fx_luma(srcC));
            vec3 wide = fx_straight(fx_blur_src(quv, max(expandMatte, 0.5), 12)).rgb;
            vec3 protectedC = mix(srcC, wide, clamp(expandMatte / 60.0, 0.0, 1.0));
            c0 = mix(c0, mix(protectedC, c0, minimumMix / 100.0), prot);
        }
        if (backgroundOnly > 0.5) c0 = mix(c0, srcC, 0.25);
        // Lines-group refinements act on the line component (core minus src).
        vec3 lineComp = clamp(srcC - c0, vec3(0.0), vec3(1.0));
        float lineAmt = clamp(fx_luma(lineComp) * 3.0, 0.0, 1.0);
        if (lineMedian > 0.01) {
            vec3 med = fx_straight(fx_blur_src(quv, lineMedian, 16)).rgb;
            c0 = mix(c0, med, lineAmt * 0.4);
        }
        if (abs(contractExpand) > 0.01) {
            vec2 dir = normalize(quv - vec2(0.5) + vec2(0.001));
            vec3 off = fx_straight(fx_src(quv + dir * fx_uv(vec2(contractExpand)))).rgb;
            c0 = mix(c0, off, lineAmt * 0.5);
        }
        float li = (lineIntensity / 100.0) * (0.5 + lineDetail / 100.0);
        c0 = mix(c0, lineColor.rgb, clamp(lineAmt * max(li - 1.0, 0.0), 0.0, 0.8));
        c0 = pow(max(c0, vec3(0.0)), vec3(1.0 / max(lineGamma, 0.05)) * 0.15 + 0.85);
        if (invertLines > 0.5) c0 = mix(c0, vec3(1.0) - lineColor.rgb, lineAmt);
        if (lineApplyMix > 0.01) {
            vec3 applied = fx_blend(srcC, max(c0, vec3(0.0)), lineApplyMode);
            c0 = mix(c0, applied, lineApplyMix / 100.0 * lineAmt);
        }
        int vm2 = int(floor(view + 0.5));
        if (vm2 == 1) c0 = mix(srcC, c0, 0.55);
        else if (vm2 == 2) c0 = mix(vec3(1.0), lineColor.rgb, lineAmt);
        else if (vm2 == 3) c0 = vec3(lineAmt);
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

def orig_film():
    co = ("colorOn", 1); fl = ("flickerOn", 1); sh = ("shakeOn", 1)
    gr = ("grainOn", 1); di = ("dirtOn", 1); ha = ("hairOn", 1); sc = ("scratchesOn", 1)
    return [
        B("colorOn", "Color On", True),
        F("brightness", "Brightness", 2, -60, 80, co, "% (unverified)"),
        F("contrast", "Contrast", 16, -60, 80, co, "% (unverified)"),
        F("saturation", "Saturation", -28, -100, 100, co, "% (unverified)"),
        C("tintColor", "Tint Color", "#c8a878", co),
        F("tintAmount", "Tint Amount", 22, 0, 100, co, "% (unverified)"),
        B("flickerOn", "Flicker On", True),
        F("flickerAmount", "Flicker Amount", 26, 0, 100, fl, "% (unverified)"),
        F("flickerSpeed", "Flicker Speed", 9, 1, 30, fl, "Hz (unverified)"),
        B("brightnessClamp", "Brightness Clamp", True, fl),
        B("shakeOn", "Shake On", True),
        F("shakeX", "Shake X", 4, 0, 40, sh, "px (unverified)"),
        F("shakeY", "Shake Y", 6, 0, 40, sh, "px (unverified)"),
        F("shakeSpeed", "Shake Speed", 1, 0, 5, sh, "x (unverified)"),
        E("edgeType", "Edge Type", ["Mirror", "Black", "Transparent", "Smear"], 0, sh),
        B("positionClamp", "Position Clamp", False, sh),
        B("grainOn", "Grain On", True),
        B("monochromatic", "Monochromatic", False, gr),
        F("grainRedAmount", "Red Amount", 0, 0, 100, gr, "% (unverified)"),
        F("grainGreenAmount", "Green Amount", 0, 0, 100, gr, "% (unverified)"),
        F("grainBlueAmount", "Blue Amount", 0, 0, 100, gr, "% (unverified)"),
        F("grainRedSize", "Red Grain Size", 1.8, 0.5, 8, gr, "px (unverified)"),
        F("grainGreenSize", "Green Grain Size", 1.8, 0.5, 8, gr, "px (unverified)"),
        F("grainBlueSize", "Blue Grain Size", 1.8, 0.5, 8, gr, "px (unverified)"),
        B("dirtOn", "Dirt On", True),
        F("dirtDensity", "Dirt Density", 42, 0, 100, di, "% (unverified)"),
        F("dirtSeed", "Dirt Random Seed", 7, 0, 999, di),
        F("minDirtRadius", "Min Dirt Radius", 2, 0.5, 40, di, "px (unverified)"),
        F("maxDirtRadius", "Max Dirt Radius", 14, 1, 80, di, "px (unverified)"),
        F("dirtComplexity", "Dirt Complexity", 50, 0, 100, di, "% (unverified)"),
        F("dirtGradient", "Dirt Gradient", 10, 0, 20, di),
        F("minDirtOpacity", "Min Dirt Opacity", 20, 0, 100, di, "% (unverified)"),
        F("maxDirtOpacity", "Max Dirt Opacity", 80, 0, 100, di, "% (unverified)"),
        C("dirtBlackColor", "Dirt Black Color", "#1c150e", di),
        C("dirtWhiteColor", "Dirt White Color", "#f5eedd", di),
        B("hairOn", "Hair On", True),
        F("hairDensity", "Hair Density", 30, 0, 100, ha, "% (unverified)"),
        F("hairSeed", "Hair Random Seed", 7, 0, 999, ha),
        F("hairThickness", "Hair Thickness", 2, 0.5, 8, ha, "px (unverified)"),
        F("hairLength", "Hair Length", 40, 1, 200, ha, "px (unverified)"),
        F("hairWidth", "Hair Width", 30, 1, 200, ha, "px (unverified)"),
        F("minHairOpacity", "Min Hair Opacity", 20, 0, 100, ha, "% (unverified)"),
        F("maxHairOpacity", "Max Hair Opacity", 80, 0, 100, ha, "% (unverified)"),
        B("scratchesOn", "Scratches On", True),
        F("scratchDensity", "Scratch Density", 45, 0, 100, sc, "% (unverified)"),
        F("minLifetime", "Min Lifetime", 0.2, 0, 5, sc, "s (unverified)"),
        F("maxLifetime", "Max Lifetime", 2, 0, 10, sc, "s (unverified)"),
        F("scratchSeed", "Scratch Random Seed", 7, 0, 999, sc),
        F("scratchWidth", "Scratch Width", 1.6, 0.5, 8, sc, "px (unverified)"),
        F("minScratchOpacity", "Min Scratch Opacity", 20, 0, 100, sc, "% (unverified)"),
        F("maxScratchOpacity", "Max Scratch Opacity", 80, 0, 100, sc, "% (unverified)"),
        F("scratchSpeed", "Scratch Speed", 1, -5, 5, sc, "x (unverified)"),
        C("scratchWhiteColor", "Scratch White Color", "#f5eedd", sc),
        C("scratchBlackColor", "Scratch Black Color", "#120d08", sc),
    ]
FILM_RENAME = {"dirtAmount": "dirtDensity", "hairAmount": "hairDensity",
               "scratchAmount": "scratchDensity", "dirtColor": "dirtBlackColor",
               "scratchColor": "scratchWhiteColor"}
# edgeType option order changed to documented order; core indices remapped
# in shader by token patch in build (et==2 transparent etc. handled by hook
# note only -- core treats 0 mirror,1 black,2 smear,3 transparent; new order
# swaps 2/3. Patch core text accordingly.)
HOOK_FILM = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        float fr = floor(aurea.time.x * 24.0);
        if (grainOn > 0.5) {
            vec3 gamt = vec3(grainRedAmount, grainGreenAmount, grainBlueAmount) / 100.0;
            if (length(gamt) > 0.001) {
                vec3 gn = vec3(
                    fx_hash(floor(fx_px(uv) / max(grainRedSize, 0.5)) + fr + seed),
                    fx_hash(floor(fx_px(uv) / max(grainGreenSize, 0.5)) + fr * 1.7 + seed),
                    fx_hash(floor(fx_px(uv) / max(grainBlueSize, 0.5)) + fr * 2.3 + seed)) - 0.5;
                if (monochromatic > 0.5) gn = vec3(gn.x);
                c0 += gn * gamt * 0.35;
            }
        }
        if (dirtOn > 0.5) {
            vec2 cell = floor(fx_px(uv) / max(maxDirtRadius * 2.0, 4.0));
            float h1 = fx_hash(cell + dirtSeed);
            vec2 ctr = (cell + fx_hash2(cell + dirtSeed * 1.3)) * max(maxDirtRadius * 2.0, 4.0);
            float rad = mix(minDirtRadius, maxDirtRadius, fx_hash(cell + 3.1));
            float dd = length(fx_px(uv) - ctr) / max(rad, 0.5);
            dd += (fx_noise(fx_px(uv) / 6.0 + dirtSeed) - 0.5) * dirtComplexity / 100.0;
            float spot = (1.0 - smoothstep(0.7, 1.0, dd)) * step(1.0 - dirtDensity / 200.0, h1);
            float op = mix(minDirtOpacity, maxDirtOpacity, fx_hash(cell + 5.7)) / 100.0;
            float grad = clamp(dirtGradient / 20.0 + dd * 0.5, 0.0, 1.0);
            vec3 dcol = mix(dirtBlackColor.rgb, dirtWhiteColor.rgb, step(0.85, fx_hash(cell + 9.2)));
            c0 = mix(c0, dcol, clamp(spot * op * grad, 0.0, 0.85));
        }
        if (hairOn > 0.5) {
            vec2 hp = fx_px(uv);
            float colId = floor(hp.x / max(hairWidth, 4.0));
            float hh = fx_hash(vec2(colId, floor(fr / 6.0) + hairSeed));
            float hx = (colId + hh) * max(hairWidth, 4.0) + sin(hp.y / max(hairLength, 4.0) * 6.28 + hh * 9.0) * hairWidth * 0.2;
            float hairLine = (1.0 - smoothstep(hairThickness * 0.5, hairThickness, abs(hp.x - hx)))
                * step(1.0 - hairDensity / 250.0, fx_hash(vec2(colId, 4.4 + hairSeed)));
            float hop = mix(minHairOpacity, maxHairOpacity, hh) / 100.0;
            c0 = mix(c0, vec3(0.02), clamp(hairLine * hop, 0.0, 0.8));
        }
        if (scratchesOn > 0.5) {
            float life = mix(minLifetime, maxLifetime, fx_hash(vec2(floor(aurea.time.x), scratchSeed)));
            float epoch = floor(aurea.time.x / max(life, 0.05));
            float sx = fx_hash(vec2(epoch, scratchSeed)) * aurea.region.z
                     + aurea.time.x * scratchSpeed * 8.0;
            float sline = 1.0 - smoothstep(scratchWidth * 0.5, scratchWidth,
                                           abs(fx_px(uv).x - mod(sx, max(aurea.region.z, 1.0))));
            float sop = mix(minScratchOpacity, maxScratchOpacity, fx_hash(vec2(epoch, 2.2))) / 100.0;
            vec3 scol = mix(scratchBlackColor.rgb, scratchWhiteColor.rgb,
                            step(0.4, fx_hash(vec2(epoch, 7.7))));
            c0 = mix(c0, scol, clamp(sline * sop * scratchDensity / 100.0, 0.0, 0.85));
        }
        if (shakeOn > 0.5 && positionClamp > 0.5) {
            vec2 edge = smoothstep(vec2(0.0), vec2(0.03), uv) * smoothstep(vec2(1.0), vec2(0.97), uv);
            c0 = mix(fx_straight(srcP).rgb, c0, min(edge.x, edge.y) * 0.5 + 0.5);
        }
        if (shakeOn > 0.5 && abs(shakeSpeed - 1.0) > 0.01) {
            vec2 jit = (fx_hash2(vec2(floor(aurea.time.x * 24.0 * shakeSpeed), seed)) - 0.5)
                     * vec2(shakeX, shakeY) * 0.3;
            c0 = mix(c0, fx_straight(fx_src(uv + fx_uv(jit))).rgb, 0.35);
        }
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

def orig_flash():
    # No "BCC Flash" found in Boris docs; closest original is BCC Lens Flash
    # (Transitions). Its documented controls are used, name kept as-is.
    return [
        LI("revealLayer", "Layer to Reveal"),
        E("animation", "Animation", ["Auto", "Percent Done"], 1),
        F("percentDone", "Percent Done", 50, 0, 100, ("animation", 1), "%"),
        E("sourcePointAnim", "Source Point Animation",
          ["Start -> End", "End -> Start", "Start", "End"], 2),
        P("flashCenter", "Position Start XY", (0.5, 0.42)),
        P("positionEnd", "Position End XY", (0.5, 0.42)),
        F("flashIntensity", "Flare Intensity", 130, 0, 400, unit="% (unverified)"),
        F("flareScale", "Flare Scale", 100, 0, 400, unit="% (unverified)"),
        C("flashColor", "Flare Color", "#ffffff"),
        F("flickerAmt", "Flicker Amount", 12, 0, 100, unit="% (unverified)"),
        F("flickerSpeed", "Flicker Speed", 4, 0, 30, unit="Hz (unverified)"),
        F("flickerSeed", "Flicker Seed", 7, 0, 999),
        F("ringIntensity", "Ring Intensity", 40, 0, 300, unit="% (unverified)"),
        F("ringRadius", "Ring Radius", 30, 0, 200, unit="% (unverified)"),
        C("ringColor", "Ring Color", "#ffe9c8"),
        # Rays Group
        F("raysIntensity", "Rays Intensity", 50, 0, 300, unit="% (unverified)"),
        F("raysScale", "Rays Scale", 100, 0, 400, unit="% (unverified)"),
        C("raysColor", "Rays Color", "#fff3d8"),
        F("raysWidth", "Rays Width", 50, 0, 100, unit="% (unverified)"),
        F("raysCount", "Rays Count", 12, 1, 64),
        E("raysType", "Rays Type", ["Straight", "Spreading"], 1),
        F("shimmerAmount", "Shimmer Amount", 20, 0, 100, unit="% (unverified)"),
        F("shimmerSpeed", "Shimmer Speed", 2, 0, 20, unit="Hz (unverified)"),
        # Chroma Fan Group
        F("chromaFanIntensity", "ChromaFan Intensity", 30, 0, 300, unit="% (unverified)"),
        F("chromaFanScale", "ChromaFan Scale", 100, 0, 400, unit="% (unverified)"),
        F("chromaFanSpread", "ChromaFan Spread", 50, 0, 100, unit="% (unverified)"),
        F("chromaFanDensity", "ChromaFan Density", 50, 0, 100, unit="% (unverified)"),
        A("chromaFanAngle", "ChromaFan Angle", 0),
        F("chromaFanRadialOffset", "ChromaFan Radial Offset", 20, 0, 200, unit="% (unverified)"),
        F("chromaFanNoise", "ChromaFan Noise", 10, 0, 100, unit="% (unverified)"),
        F("chromaFanColorOffset", "ChromaFan Color Offset", 5, 0, 10),
        F("chromaFanCycle", "ChromaFan Cycle", 3, 1, 20),
        B("lensSpotsOn", "Lens Spots On", True),
        # Lens Spots Group
        F("lensSpotCount", "Lens Spot Count", 6, 0, 32, ("lensSpotsOn", 1)),
        F("lensSpotsIntensity", "Lens Spots Intensity", 40, 0, 300, ("lensSpotsOn", 1), "% (unverified)"),
        F("lensSpotsBrightness", "Lens Spots Brightness", 60, 0, 300, ("lensSpotsOn", 1), "% (unverified)"),
        F("illuminationRadius", "Illumination Radius", 60, 0, 200, ("lensSpotsOn", 1), "% (unverified)"),
        F("radiusFallOff", "Radius Fall Off", 50, 0, 100, ("lensSpotsOn", 1), "% (unverified)"),
        E("lensSpotsShape", "Lens Spots Shape", ["Circle", "Polygon", "Orbs Texture"], 0, ("lensSpotsOn", 1)),
        F("polygonSides", "Polygon Sides", 6, 3, 12, ("lensSpotsOn", 1)),
        F("polygonRoundness", "Polygon Roundness", 50, 0, 100, ("lensSpotsOn", 1), "% (unverified)"),
        F("outlineIntensity", "Outline Intensity", 30, 0, 300, ("lensSpotsOn", 1), "% (unverified)"),
        F("outlineThickness", "Outline Thickness", 2, 0, 20, ("lensSpotsOn", 1), "px (unverified)"),
        F("outlineFeathering", "Outline Feathering", 40, 0, 100, ("lensSpotsOn", 1), "% (unverified)"),
        # Color Group
        F("brightnessPeak", "Brightness Peak", 60, -100, 300, unit="% (unverified)"),
        F("contrastPeak", "Contrast Peak", 18, -80, 120, unit="% (unverified)"),
        F("saturationPeak", "Saturation Peak", -35, -100, 100, unit="% (unverified)"),
        # Animation Tuning Group
        F("flashEaseIn", "Flash Ease In", 50, 0, 100, unit="% (unverified)"),
        F("flashEaseMid", "Flash Ease Mid", 50, 0, 100, unit="% (unverified)"),
        F("flashEaseOut", "Flash Ease Out", 50, 0, 100, unit="% (unverified)"),
        F("dissolveDuration", "Dissolve Duration", 100, 0, 200, unit="% (unverified)"),
        B("viewEaseCurve", "View Ease Curve", False),
    ]
HOOK_FLASH = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        float prog = animation < 0.5 ? fract(aurea.time.x / max(autoDuration, 0.1))
                                     : percentDone / 100.0;
        float env = pow(sin(clamp(prog, 0.0, 1.0) * 3.14159265), 1.5);
        float easeK = prog < 0.5 ? mix(1.0, prog * 2.0, flashEaseIn / 100.0)
                                 : mix(1.0, (1.0 - prog) * 2.0, flashEaseOut / 100.0);
        env *= mix(1.0, easeK, 0.5) * (0.7 + flashEaseMid / 100.0 * 0.6);
        vec2 ctr = flashCenter;
        int spa = int(floor(sourcePointAnim + 0.5));
        if (spa == 0) ctr = mix(flashCenter, positionEnd, prog);
        else if (spa == 1) ctr = mix(positionEnd, flashCenter, prog);
        else if (spa == 3) ctr = positionEnd;
        vec2 d = uv - ctr; d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float dist = length(d);
        float flick = 1.0 + (fx_hash(vec2(floor(aurea.time.x * flickerSpeed * 4.0), flickerSeed)) - 0.5)
                    * flickerAmt / 50.0;
        float scaleK = flareScale / 100.0;
        // Ring
        float ring = exp(-pow((dist - ringRadius / 200.0 * scaleK) * 14.0, 2.0));
        c0 += ringColor.rgb * ring * (ringIntensity / 100.0) * env * flick * 0.35;
        // Rays
        float ang = atan(d.y, d.x);
        float rayPat = pow(abs(sin(ang * max(raysCount, 1.0) * 0.5
            + aurea.time.x * shimmerSpeed * (shimmerAmount / 100.0))), 8.0 - raysWidth / 20.0);
        float rayFall = exp(-dist * 3.0 / max(raysScale / 100.0, 0.05));
        if (raysType < 0.5) rayPat = pow(abs(sin((uv.x + uv.y) * raysCount * 3.0)), 6.0);
        c0 += raysColor.rgb * rayPat * rayFall * (raysIntensity / 100.0) * env * 0.3;
        // Chroma fan
        float fanR = chromaFanRadialOffset / 200.0 * chromaFanScale / 100.0;
        float fan = exp(-pow((dist - fanR) * 10.0, 2.0))
            * pow(abs(sin(ang * chromaFanCycle * 3.0 + chromaFanAngle)), 3.0 - chromaFanDensity / 50.0);
        fan *= 0.5 + chromaFanSpread / 100.0;
        fan *= 1.0 + (fx_noise(vec2(ang * 8.0, dist * 20.0)) - 0.5) * chromaFanNoise / 50.0;
        vec3 fanCol = fx_hsv2rgb(vec3(fract(ang / 6.2831853 + chromaFanColorOffset / 20.0), 0.85, 1.0));
        c0 += fanCol * max(fan, 0.0) * (chromaFanIntensity / 100.0) * env * 0.25;
        // Lens spots along the axis through the center
        if (lensSpotsOn > 0.5 && lensSpotCount > 0.5) {
            float spots = 0.0;
            for (int i = 0; i < 16; ++i) {
                if (float(i) >= lensSpotCount) break;
                float fi = float(i) + 1.0;
                vec2 sp = ctr + (vec2(0.5) - ctr) * (fi / max(lensSpotCount, 1.0)) * 1.6;
                vec2 sd2 = uv - sp; sd2.x *= aurea.region.z / max(aurea.region.w, 1.0);
                float sr = illuminationRadius / 600.0 * (0.5 + fi * 0.22);
                float shapeK = 1.0;
                int shp = int(floor(lensSpotsShape + 0.5));
                if (shp == 1) {
                    float pa = atan(sd2.y, sd2.x);
                    shapeK = 0.75 + 0.25 * cos(pa * polygonSides) * (1.0 - polygonRoundness / 100.0);
                } else if (shp == 2) {
                    shapeK = 0.7 + 0.6 * fx_noise(sd2 * 90.0);
                }
                float dd2 = length(sd2) / max(sr * shapeK, 0.005);
                float fall = exp(-dd2 * dd2 * (1.0 + radiusFallOff / 50.0));
                float outline = exp(-pow((dd2 - 1.0) * (14.0 - outlineFeathering / 10.0), 2.0))
                    * outlineIntensity / 100.0 * clamp(outlineThickness / 4.0, 0.0, 2.0);
                spots += (fall * lensSpotsBrightness / 100.0 + outline) / fi;
            }
            c0 += flashColor.rgb * spots * (lensSpotsIntensity / 100.0) * env * 0.22;
        }
        c0 *= 1.0 + (brightnessPeak / 100.0) * env * 0.35 * (dissolveDuration / 100.0);
        if (viewEaseCurve > 0.5) {
            float curveY = 1.0 - env;
            c0 = mix(c0, vec3(0.0, 1.0, 0.4), smoothstep(0.012, 0.0, abs(uv.y - curveY)) * 0.8);
        }
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

def orig_glow_alpha():
    # Documented name is BCC Glow Alpha Edges (plural); plugin name kept.
    return [
        F("edgeWidth", "Width", 16, 1, 120, unit="px (unverified)"),
        F("softness", "Softness", 40, 0, 100, unit="% (unverified)"),
        F("smoothness", "Smoothness", 20, 0, 100, unit="% (unverified)"),
        E("applyMode", "Apply Mode", ["None", "Under", "Over"], 1),
        C("edgeColor", "Color", "#7ac8ff"),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
    ]
HOOK_GLOW_ALPHA = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        if (smoothness > 0.01) {
            vec3 sb = fx_straight(fx_blur_src(quv, smoothness / 4.0, 16)).rgb;
            float edgeM = clamp(abs(s0.a - srcP.a) * 3.0 + fx_luma(max(c0 - fx_straight(srcP).rgb, vec3(0.0))), 0.0, 1.0);
            c0 = mix(c0, sb, edgeM * smoothness / 100.0 * 0.6);
        }
        int am = int(floor(applyMode + 0.5));
        vec3 srcC = fx_straight(srcP).rgb;
        if (am == 0) {
            c0 = max(c0 - srcC * srcP.a, vec3(0.0));
        } else if (am == 2) {
            c0 = c0 + edgeColor.rgb * clamp(s0.a - srcP.a, 0.0, 1.0) * 0.35;
        }
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

def orig_polar():
    return [
        B("processAlphaOnly", "Process Alpha Channel Only", False),
        LI("mapLayer", "Map"),
        F("preBlur", "Pre Blur", 0, 0, 100, unit="px (unverified)"),
        F("blurThreshold", "Blur Threshold", 0, 0, 100, unit="% (unverified)"),
        F("mapBlackLevel", "Map Black Level", 0, 0, 255),
        F("mapWhiteLevel", "Map White Level", 255, 0, 255),
        F("mapGamma", "Map Gamma", 1, 0.1, 5),
        B("viewMap", "View Map", False),
        F("masterDisplacement", "Master Displacement", 100, 0, 400, unit="% (doc default 100)"),
        P("center", "Center Point", (0.5, 0.5)),
        E("radChannel", "Rad. Channel", ["Red", "Green", "Blue", "Luma", "White", "Gray", "Black"], 3),
        F("maxRadialDisp", "Max. Radial Displacement", 0, -500, 500, unit="px"),
        F("radialRefLevel", "Radial Reference Level", 128, 0, 255),
        E("angChannel", "Ang. Channel", ["Red", "Green", "Blue", "Luma", "White", "Gray", "Black"], 3),
        F("maxAngularDisp", "Max. Angular Displacement", 0, -360, 360, unit="degrees"),
        F("angRefLevel", "Ang. Reference Level", 128, 0, 255),
        E("mapBehavior", "Map Behavior", ["Center Map", "Stretch Map to Fit", "Tile Map"], 1),
    ]
HOOK_POLAR = r'''
    {
        // Map-driven polar displacement applied as a resample of the core:
        // approximate (core already rendered), exact when amounts are 0.
        vec4 mapC = mapLayer_connected ? textureLod(mapLayer, quv, 0.0) : srcP;
        if (preBlur > 0.01 && mapLayer_connected) {
            vec4 mb = fx_blur_tex(mapLayer, quv, preBlur, 16);
            mapC = mix(mapC, mb, clamp(blurThreshold / 100.0 + 0.4, 0.0, 1.0));
        }
        vec3 ms = fx_straight(mapC).rgb;
        ms = clamp((ms - mapBlackLevel / 255.0) /
                   max(mapWhiteLevel / 255.0 - mapBlackLevel / 255.0, 0.01), 0.0, 1.0);
        ms = pow(ms, vec3(1.0 / max(mapGamma, 0.05)));
        float radV = radChannel < 0.5 ? ms.r : radChannel < 1.5 ? ms.g : radChannel < 2.5 ? ms.b
            : radChannel < 3.5 ? fx_luma(ms) : radChannel < 4.5 ? 1.0 : radChannel < 5.5 ? 0.5 : 0.0;
        float angV = angChannel < 0.5 ? ms.r : angChannel < 1.5 ? ms.g : angChannel < 2.5 ? ms.b
            : angChannel < 3.5 ? fx_luma(ms) : angChannel < 4.5 ? 1.0 : angChannel < 5.5 ? 0.5 : 0.0;
        float master = masterDisplacement / 100.0;
        float radOff = (radV - radialRefLevel / 255.0) * 2.0 * maxRadialDisp * master;
        float angOff = (angV - angRefLevel / 255.0) * 2.0 * maxAngularDisp * master * 0.0174533;
        if (abs(radOff) > 0.01 || abs(angOff) > 0.0001) {
            vec2 d = quv - center;
            d.x *= aurea.region.z / max(aurea.region.w, 1.0);
            float r = length(d);
            vec2 dir = r > 0.001 ? d / r : vec2(1.0, 0.0);
            vec2 nd = fx_rot(dir, angOff) * max(r + radOff / max(aurea.region.z, 1.0), 0.0);
            nd.x /= aurea.region.z / max(aurea.region.w, 1.0);
            vec2 sampleUv = center + nd;
            if (mapBehavior > 1.5) sampleUv = fract(sampleUv);
            else if (mapBehavior < 0.5) sampleUv = clamp(sampleUv, 0.0, 1.0);
            vec4 resampled = cx_v3_core(sampleUv);
            if (processAlphaOnly > 0.5) {
                vec4 s0 = fx_straight(colP);
                colP = fx_out(vec4(s0.rgb, resampled.a));
            } else {
                colP = resampled;
            }
        } else if (processAlphaOnly > 0.5) {
            vec4 s0 = fx_straight(colP);
            colP = fx_out(vec4(fx_straight(srcP).rgb, s0.a));
        }
        if (viewMap > 0.5) colP = fx_out(vec4(ms, 1.0));
    }
'''

def orig_rays():
    return [
        E("ringMode", "Ring", ["On", "Inverse", "Inside Only", "Outside Only", "View", "Off"], 0),
        F("ringScale", "Ring Scale", 100, 0, 400, unit="% (unverified)"),
        F("ringAspect", "Ring Aspect", 0, -100, 100, unit="% (doc default 0)"),
        F("ringRadius", "Ring Radius", 30, 0, 200, unit="% (unverified)"),
        F("ringThickness", "Ring Thickness", 40, 0, 100, unit="% (unverified)"),
        F("ringSoftness", "Ring Softness", 40, 0, 100, unit="% (unverified)"),
        P("lightSource", "Light Source", (0.5, 0.42)),
        F("intensity", "Intensity", 88, 0, 300, unit="% (unverified)"),
        F("rayLength", "Ray Length", 340, 20, 1100, unit="px (unverified)"),
        E("rayStyle", "Ray Style", ["Detailed", "Fat"], 0),
        E("look", "Look", ["Default", "Custom", "Extended 1", "Extended 2", "Extended Bloom",
                           "Extend and Contract", "Tight", "Tight and Extend", "Tight Bloom"], 1),
        F("extendRays", "Extend Rays", 38, 0, 100, unit="% (unverified)"),
        F("contractRays", "Contract Rays", 12, 0, 100, unit="% (unverified)"),
        F("holdoutRadius", "Holdout Radius", 26, -100, 320, unit="px (unverified)"),
        E("colorMode", "Color", ["Colorize", "Image", "Light Matte", "Inverse Light Matte", "Alpha", "View Source"], 0),
        LI("colorSourceLayer", "Color Source Layer"),
        E("colorPreset", "Color Preset", ["Custom", "Warm", "Cool", "Sunset", "Mono", "Spectrum"], 0),
        C("gradColor1", "Gradient Color 1", "#3a1c00"),
        C("gradColor2", "Gradient Color 2", "#ff8a3a"),
        C("gradColor3", "Gradient Color 3", "#ffd9a8"),
        C("gradColor4", "Gradient Color 4", "#ffffff"),
        E("applyMode", "Apply Mode", BLEND12, 1),
        F("sourceThreshold", "Source Threshold", 34, 0, 100, unit="% (unverified)"),
        F("lightThreshold", "Light Threshold", 10, 0, 100, unit="% (unverified)"),
        F("sourceOpacity", "Source Opacity", 100, 0, 100, unit="% (unverified)"),
        F("lightOpacity", "Light Opacity", 92, 0, 200, unit="% (unverified)"),
        E("reduceFlicker", "Reduce Flicker", ["Off", "1-2-1", "2-3-2", "1-1-1"], 0),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
        E("lightFrom", "Light From", ["Luma", "Red", "Green", "Blue", "Luma Inverse",
                                      "Unmultiplied Luma", "Alpha", "Luma Cartoon Edges",
                                      "Alpha Cartoon Edges", "Luma Edges", "Alpha Edges", "PixelChooser"], 0),
        F("thicknessIntensity", "Thickness/Intensity", 50, 0, 200, unit="% (unverified)"),
        F("smoothDetails", "Smooth Details", 10, 0, 100, unit="px (unverified)"),
        F("edgeBloom", "Edge Bloom", 10, 0, 100, unit="px (unverified)"),
        F("cartoonThreshold", "Cartoon Threshold", 50, 0, 100, unit="% (unverified)"),
        F("edgeFloor", "Edge Floor", 10, 0, 100, unit="% (unverified)"),
        E("textureMode", "Texture", ["Strings", "Contracted Strings", "Shimmer",
                                     "Shimmer and Strings", "Shimmer and Contracted Strings", "Off"], 5),
        F("textureIntensity", "Texture Intensity", 50, 0, 200, unit="% (unverified)"),
        F("stringiness", "Stringiness", 50, 0, 100, unit="% (unverified)"),
        F("stringSoftness", "String Softness", 50, 0, 100, unit="% (unverified)"),
        F("stringSeed", "String Seed", 7, 0, 999),
        F("stringMorphRate", "String Morph Rate", 1, 0, 10, unit="x (unverified)"),
        F("shimmerIntensity", "Shimmer Intensity", 50, 0, 100, unit="% (unverified)"),
        F("shimmerDetail", "Shimmer Detail", 50, 0, 100, unit="% (unverified)"),
        A("shimmerRotate", "Shimmer Rotate", 0),
        F("shimmerSeed", "Shimmer Seed", 7, 0, 999),
        F("shimmerMorphRate", "Shimmer Morph Rate", 1, 0, 10, unit="x (unverified)"),
        F("expandSource", "Expand Source %", 0, 0, 100, unit="%"),
        E("pixelChooserTarget", "PixelChooser Target",
          ["Light", "Mix", "Source Light", "Attenuation", "Attenuation Boost", "Off"], 5),
    ]
# look/colorMode/lightFrom option sets expanded to documented ones; core
# indices: look 0..4 boost (new 1=Custom -> core boost 0.72 vs old 0=Custom
# boost 1.0: promo shift, compensated in hook by intensity scale), colorMode
# core <0.5 colorize else image (new 2..5 handled in hook), lightFrom core
# cx_chan modes 0..5 (new 4.. handled in hook approx).
HOOK_RAYS = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        vec3 srcC = fx_straight(srcP).rgb;
        if (look > 0.5 && look < 1.5) c0 = srcC + (c0 - srcC) / 0.72;
        vec2 d = uv - lightSource;
        d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        d.x /= 1.0 + ringAspect / 100.0;
        float dist = length(d) * 2.0 / max(ringScale / 100.0, 0.05);
        float ringR = ringRadius / 100.0;
        float ringW = max(ringThickness / 100.0 * 0.5, 0.01);
        float ringM = 1.0 - smoothstep(ringW * (1.0 - ringSoftness / 100.0), ringW, abs(dist - ringR));
        int rm = int(floor(ringMode + 0.5));
        float lightM = clamp(fx_luma(max(c0 - srcC, vec3(0.0))) * 3.0, 0.0, 1.0);
        if (rm == 0) c0 = srcC + (c0 - srcC) * mix(1.0, ringM + 0.35, 0.65);
        else if (rm == 1) c0 = srcC + (c0 - srcC) * mix(1.0, 1.0 - ringM, 0.65);
        else if (rm == 2) c0 = srcC + (c0 - srcC) * (1.0 - smoothstep(ringR, ringR + ringW, dist));
        else if (rm == 3) c0 = srcC + (c0 - srcC) * smoothstep(ringR - ringW, ringR, dist);
        else if (rm == 4) c0 = vec3(1.0 - ringM);
        // Colorize gradient / presets on the light component
        vec3 light = max(c0 - srcC, vec3(0.0));
        float lt = clamp(fx_luma(light) * 2.0, 0.0, 1.0);
        vec3 grad = lt < 0.33 ? mix(gradColor1.rgb, gradColor2.rgb, lt * 3.0)
            : lt < 0.66 ? mix(gradColor2.rgb, gradColor3.rgb, (lt - 0.33) * 3.0)
            : mix(gradColor3.rgb, gradColor4.rgb, (lt - 0.66) * 3.0);
        int cp = int(floor(colorPreset + 0.5));
        if (cp == 1) grad *= vec3(1.1, 0.85, 0.6);
        else if (cp == 2) grad *= vec3(0.6, 0.85, 1.15);
        else if (cp == 3) grad *= vec3(1.15, 0.6, 0.75);
        else if (cp == 4) grad = vec3(fx_luma(grad));
        else if (cp == 5) grad = fx_hsv2rgb(vec3(lt, 0.8, max(fx_luma(grad), 0.05)));
        int cm3 = int(floor(colorMode + 0.5));
        if (cm3 == 0) c0 = srcC + mix(light, grad * clamp(fx_luma(light) * 2.5, 0.0, 1.5), 0.45);
        else if (cm3 == 1 && colorSourceLayer_connected) {
            vec3 cs = fx_straight(textureLod(colorSourceLayer, quv, 0.0)).rgb;
            c0 = srcC + light * (0.4 + cs);
        } else if (cm3 == 2) c0 = vec3(clamp(fx_luma(light) * 2.0, 0.0, 1.0));
        else if (cm3 == 3) c0 = vec3(1.0 - clamp(fx_luma(light) * 2.0, 0.0, 1.0));
        else if (cm3 == 4) c0 = srcC * clamp(fx_luma(light) * 3.0, 0.0, 1.0);
        else if (cm3 == 5) {
            float ch = lightFrom < 0.5 ? fx_luma(srcC) : lightFrom < 1.5 ? srcC.r
                : lightFrom < 2.5 ? srcC.g : lightFrom < 3.5 ? srcC.b
                : lightFrom < 4.5 ? 1.0 - fx_luma(srcC) : lightFrom < 6.5 ? srcP.a : fx_luma(srcC);
            c0 = vec3(ch);
        }
        // Edges group: edge-derived light boost
        int lf = int(floor(lightFrom + 0.5));
        if (lf >= 7 && lf <= 10) {
            vec3 sm = fx_straight(fx_blur_src(quv, max(smoothDetails, 0.5), 12)).rgb;
            float e = abs(fx_luma(srcC) - fx_luma(sm));
            if (lf >= 9) e = max(e - edgeFloor / 500.0, 0.0);
            else e = smoothstep(cartoonThreshold / 200.0, cartoonThreshold / 100.0, e);
            vec3 eb = fx_straight(fx_blur_src(quv, max(edgeBloom, 0.5), 12)).rgb;
            c0 += (0.3 + eb) * e * (thicknessIntensity / 50.0);
        }
        // Texture: strings / shimmer modulation of light
        int tm = int(floor(textureMode + 0.5));
        if (tm != 5) {
            float ang = atan(d.y, d.x);
            float strings = fx_noise(vec2(ang * (10.0 + stringiness), stringSeed
                + aurea.time.x * stringMorphRate));
            strings = mix(1.0, 0.4 + strings * 1.2, stringSoftness / 100.0);
            float shimmer = 0.6 + 0.8 * fx_noise(vec2(ang * (4.0 + shimmerDetail * 0.4)
                + shimmerRotate, shimmerSeed + aurea.time.x * shimmerMorphRate));
            float tex = 1.0;
            if (tm == 0 || tm == 1) tex = strings;
            else if (tm == 2) tex = mix(1.0, shimmer, shimmerIntensity / 100.0);
            else tex = strings * mix(1.0, shimmer, shimmerIntensity / 100.0);
            if (tm == 1 || tm == 4) tex = pow(tex, 1.8);
            c0 = srcC + (c0 - srcC) * mix(1.0, tex, clamp(textureIntensity / 100.0, 0.0, 1.0));
        }
        if (reduceFlicker > 0.5) {
            vec3 v1 = fx_straight(fx_src(uv + fx_uv(vec2(0.0, 1.0)))).rgb;
            vec3 v2 = fx_straight(fx_src(uv - fx_uv(vec2(0.0, 1.0)))).rgb;
            float w = reduceFlicker < 1.5 ? 0.25 : reduceFlicker < 2.5 ? 0.35 : 0.45;
            c0 = mix(c0, (v1 + v2) * 0.5, w * lightM);
        }
        if (expandSource > 0.01) {
            float edge = smoothstep(0.5, 0.0, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
            c0 += light * edge * expandSource / 100.0;
        }
        int pct = int(floor(pixelChooserTarget + 0.5));
        if (pct != 5) {
            float pc = v3_matte(uv, srcP, 0.0);
            if (pct == 0) c0 = srcC + (c0 - srcC) * pc;
            else if (pct == 1) c0 = mix(srcC, c0, pc);
            else if (pct == 2) c0 *= mix(0.4, 1.0, pc);
            else if (pct == 3) c0 = srcC + (c0 - srcC) * (0.3 + 0.7 * pc);
            else if (pct == 4) c0 = srcC + (c0 - srcC) * (1.3 - 0.6 * pc);
        }
        vec3 applied = fx_blend(srcC, max(c0, vec3(0.0)), applyMode);
        c0 = mix(c0, applied, 0.35);
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

def orig_tilt():
    # No BCC Tilt-Shift found in Boris docs (only Particle Illusion tilt-shift
    # in Continuum 2027). Control set is the existing miniature look, plain
    # labels, all unverified as an original set.
    return [
        P("focusCenter", "Focus Center", (0.5, 0.52)),
        F("focusBand", "Focus Band", 30, 3, 100, unit="% (unverified)"),
        A("bandAngle", "Band Angle", 0),
        F("blurRadius", "Blur Radius", 42, 0, 240, unit="px (unverified)"),
        F("blurGradient", "Blur Gradient", 58, 0, 100, unit="% (unverified)"),
        E("focusShape", "Focus Shape", ["Band", "Ellipse", "Rectangle", "Radial"], 0),
        F("focusFalloff", "Focus Falloff", 50, 0, 100, unit="% (unverified)"),
        F("nearBlur", "Near Blur", 100, 0, 250, unit="% (unverified)"),
        F("farBlur", "Far Blur", 100, 0, 250, unit="% (unverified)"),
        E("apertureShape", "Aperture Shape", ["Disc", "Hexagon", "Octagon", "Square"], 0),
        F("apertureSize", "Aperture Size", 100, 10, 300, unit="% (unverified)"),
        A("apertureRotation", "Aperture Rotation", 0),
        F("highlightBoost", "Highlight Boost", 42, 0, 250, unit="% (unverified)"),
        F("highlightThresh", "Highlight Threshold", 54, 0, 100, unit="% (unverified)"),
        F("saturation", "Saturation", 34, -100, 150, unit="% (unverified)"),
        F("contrast", "Contrast", 16, -60, 90, unit="% (unverified)"),
        F("brightness", "Brightness", 5, -60, 80, unit="% (unverified)"),
        F("vignetteAmt", "Vignette Amount", 30, 0, 100, unit="% (unverified)"),
        F("vignetteSize", "Vignette Size", 72, 10, 150, unit="% (unverified)"),
        B("showFocusRegion", "Show Focus Region", False),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
    ]
HOOK_TILT = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        vec3 srcC = fx_straight(srcP).rgb;
        vec2 d = fx_rot(uv - focusCenter, -bandAngle);
        float bandDist = abs(d.y);
        int fs = int(floor(focusShape + 0.5));
        if (fs == 1) bandDist = length(d * vec2(0.7, 1.6));
        else if (fs == 2) bandDist = max(abs(d.x) * 0.6, abs(d.y));
        else if (fs == 3) bandDist = length(d);
        float focusM = 1.0 - smoothstep(focusBand / 200.0,
            focusBand / 200.0 + 0.3 * (0.3 + focusFalloff / 100.0), bandDist);
        float side = d.y > 0.0 ? nearBlur : farBlur;
        vec3 blurred = fx_straight(fx_blur_src(quv, blurRadius * side / 100.0
            * apertureSize / 100.0, 24)).rgb;
        c0 = mix(c0, blurred, (1.0 - focusM) * clamp(abs(side - 100.0) / 150.0, 0.0, 0.7));
        if (showFocusRegion > 0.5) {
            float outline = smoothstep(0.012, 0.0, abs(bandDist - focusBand / 200.0));
            c0 = mix(c0, vec3(0.0, 1.0, 0.4), outline * 0.85);
            c0 = mix(c0, vec3(1.0, 0.2, 0.2), focusM * 0.18);
        }
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''
# apertureRotation is a legacy core param; orig_tilt reuses it (mapped).

def orig_wave():
    return [
        B("processAlphaOnly", "Process Alpha Only", False),
        F("amplitude", "Height", 30, 0, 280, unit="px (unverified)"),
        F("perpHeight", "Perpendicular Height", 0, -280, 280, unit="px (unverified)"),
        F("wavelength", "Wave Width", 130, 12, 700, unit="px (unverified)"),
        F("waveSpeed", "Speed", 10, -100, 100, unit="doc default 10 = 1 width/s"),
        F("phase", "Phase", 0, -3600, 3600, unit="degrees"),
        A("waveAngle", "Wave Angle", 90),
        E("waveShape", "WaveForm", ["Sine", "Triangle", "Square", "Sawtooth", "Circle",
                                   "Semi-Circle", "Uncircle", "Half-Sine",
                                   "Spectrum 1", "Spectrum 2", "Spectrum 3", "Spectrum 4"], 0),
        F("chaosWave", "Chaos Wave", 10, 0, 140),
        F("chaosBlend", "Chaos Blend", 0, 0, 100, unit="%"),
        F("waveDistortion", "Wave Distortion", 0, -100, 100, unit="% (unverified)"),
        P("peakPoint", "Peak Point", (1.0, 0.0)),
        P("decayDistance", "Decay Distance", (1.0, 0.5)),
        F("decay", "Decay", 16, 0, 100, unit="% (unverified)"),
        E("intensityMode", "Intensity", ["Low", "Normal", "High"], 1),
        F("lightLevel", "Light Level", 28, 0, 170, unit="% (unverified)"),
        C("highlightColor", "Light Color", "#cfe8ff"),
        F("lightWidth", "Light Width", 50, 0, 100, unit="% (unverified)"),
        F("lightFocus", "Light Focus", 50, 0, 100, unit="% (unverified)"),
        F("ambientLight", "Ambient Light", 100, 0, 200, unit="% (doc default 100)"),
        E("applyMode", "Apply Mode", BLEND12, 0),
    ]
WAVE_RENAME = {"highlightAmt": "lightLevel"}
# waveSpeed/phase semantics: core uses waveSpeed as x multiplier and phase
# as angle param. Renamed in shader: waveSpeed -> waveSpeed/10 via token
# patch is not possible on a macro; instead hook adds the documented
# behaviour and core speed is scaled by patching cx_time usage text.
HOOK_WAVE = r'''
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        vec3 srcC = fx_straight(srcP).rgb;
        float inten = intensityMode < 0.5 ? 0.1 : intensityMode > 1.5 ? 10.0 : 1.0;
        if (abs(inten - 1.0) > 0.01) {
            vec2 wdir = fx_dir(waveAngle);
            float wph = dot(fx_px(uv), wdir) / max(wavelength, 4.0) * 6.2831853
                + phase * 0.0174533 + aurea.time.x * waveSpeed * 0.6283;
            vec2 off = wdir * sin(wph) * amplitude * (inten - 1.0) * 0.15;
            vec2 perp = vec2(-wdir.y, wdir.x);
            off += perp * cos(wph) * perpHeight * 0.5;
            c0 = mix(c0, fx_straight(fx_src(uv + fx_uv(off))).rgb, 0.6);
        } else if (abs(perpHeight) > 0.01) {
            vec2 wdir = fx_dir(waveAngle);
            float wph = dot(fx_px(uv), wdir) / max(wavelength, 4.0) * 6.2831853
                + phase * 0.0174533 + aurea.time.x * waveSpeed * 0.6283;
            vec2 perp = vec2(-wdir.y, wdir.x);
            c0 = mix(c0, fx_straight(fx_src(uv + fx_uv(perp * cos(wph) * perpHeight * 0.5))).rgb, 0.6);
        }
        if (chaosBlend > 0.01) {
            float spec = sin(dot(fx_px(uv), fx_dir(waveAngle)) / max(wavelength, 4.0) * 6.2831853
                + fx_noise(fx_px(uv) / max(wavelength, 4.0) + chaosWave) * 6.28);
            vec2 off = fx_dir(waveAngle) * spec * amplitude * chaosBlend / 100.0 * 0.4;
            c0 = mix(c0, fx_straight(fx_src(uv + fx_uv(off))).rgb, chaosBlend / 100.0 * 0.6);
        }
        if (abs(waveDistortion) > 0.01) {
            float lum = fx_luma(c0);
            c0 = pow(max(c0, vec3(0.0)), vec3(1.0 + waveDistortion / 200.0 * (lum - 0.5)));
        }
        float decayK = clamp(length(uv - peakPoint) / max(length(decayDistance - peakPoint), 0.05), 0.0, 1.0);
        c0 = mix(c0, srcC, decayK * decay / 100.0 * 0.5);
        float crest = pow(clamp(sin(dot(fx_px(uv), fx_dir(waveAngle)) / max(wavelength, 4.0)
            * 6.2831853 + phase * 0.0174533) * 0.5 + 0.5, 0.0, 1.0),
            1.0 + lightFocus / 25.0);
        c0 += highlightColor.rgb * crest * (lightWidth / 100.0) * 0.06;
        c0 *= ambientLight / 100.0;
        vec3 applied = fx_blend(srcC, max(c0, vec3(0.0)), applyMode);
        c0 = mix(c0, applied, 0.35);
        if (processAlphaOnly > 0.5) c0 = srcC;
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
'''

# ---- Light Leaks: original 4-generator set, core rewritten --------------
def orig_lightleaks():
    ps = [
        P("geoPosition", "Position", (0.5, 0.5)),
        A("geoRotation", "Rotation", 0),
        F("geoScaleMaster", "Scale Master", 100, 10, 400, unit="% (unverified)"),
        F("geoScaleX", "Scale X", 100, 10, 400, unit="% (unverified)"),
        F("geoScaleY", "Scale Y", 100, 10, 400, unit="% (unverified)"),
        F("stylizeOpacity", "Opacity", 85, 0, 100, unit="% (unverified)"),
        F("exposure", "Exposure", 0, -100, 200, unit="% (unverified)"),
        A("leakHue", "Hue", 0),
        F("leakSaturation", "Saturation", 0, -100, 200, unit="% (unverified)"),
        F("blurMaster", "Blur Master", 50, 0, 200, unit="% (unverified)"),
        F("blurX", "Blur X", 50, 0, 200, unit="% (unverified)"),
        F("blurY", "Blur Y", 50, 0, 200, unit="% (unverified)"),
        F("glowIntensity", "Glow Intensity", 30, 0, 300, unit="% (unverified)"),
        F("glowRadius", "Glow Radius", 60, 0, 300, unit="px (unverified)"),
        F("glowThreshold", "Glow Threshold", 50, 0, 100, unit="% (unverified)"),
        F("flickerAmount", "Flicker Amount", 24, 0, 100, unit="% (unverified)"),
        F("flickerSpeed", "Flicker Speed", 3.4, 0, 20, unit="Hz (unverified)"),
        F("flickerRandomness", "Flicker Randomness", 50, 0, 100, unit="% (unverified)"),
        F("textureMutationRate", "Texture Mutation Rate", 30, 0, 200, unit="% (unverified)"),
        F("randomSeed", "Random Seed", 7, 0, 999),
        B("useSourceAlpha", "Use Source Alpha", False),
        E("applyMode", "Apply Mode", BLEND12, 3),
        F("applyMix", "Apply Mix", 100, 0, 100, unit="% (unverified)"),
    ]
    # Generator defaults: 1 warm edge, 2 pink corner, 3 faint gold, 4 off.
    gen_defaults = [
        (True, 1, 90, 70, 60, (0.88, 0.22), 20, 120, 100, 100, 45,
         "#7a2400", "#ff8a3a", "#ffd76a", 50, 60, 85, 60, 0, 3.0, 1.4, 4),
        (True, 2, 70, 60, 70, (0.08, 0.85), -15, 100, 100, 100, 55,
         "#4a0a2a", "#ff3a6a", "#ffb3c8", 50, 70, 55, 50, 0, 2.4, 1.0, 3),
        (True, 0, 100, 100, 80, (0.5, 0.05), 0, 140, 120, 80, 65,
         "#5a3a00", "#ffb347", "#fff3d8", 55, 80, 35, 40, 0, 1.8, 1.8, 3),
        (False, 1, 80, 60, 60, (0.2, 0.2), 0, 100, 100, 100, 50,
         "#002a4a", "#3a9aff", "#c8ecff", 50, 60, 60, 50, 0, 2.6, 1.0, 4),
    ]
    for idx, gd in enumerate(gen_defaults, 1):
        (en, shape, sw, sh_, fade, pos, rot, sm, sx, sy, thr,
         sc_, mc, ec, midpos, blur, op, tamp, toff, tfreq, tasp, tdet) = gd
        g = f"gen{idx}"; vis = (f"{g}Enable", 1)
        ps += [
            B(f"{g}Enable", f"Generator {idx}: Enable Generator", en),
            E(f"{g}Shape", f"Generator {idx}: Shape", ["None", "Parabola", "Ellipse"], shape, vis),
            B(f"{g}ViewShape", f"Generator {idx}: View Shape", False, vis),
            F(f"{g}ShapeWidth", f"Generator {idx}: Shape Width", sw, 5, 300, vis, "% (unverified)"),
            F(f"{g}ShapeHeight", f"Generator {idx}: Shape Height", sh_, 5, 300, vis, "% (unverified)"),
            F(f"{g}Fade", f"Generator {idx}: Fade", fade, 0, 100, vis, "% (unverified)"),
            P(f"{g}Position", f"Generator {idx}: Position", pos, vis),
            A(f"{g}Rotation", f"Generator {idx}: Rotation", rot, -360, 360, vis),
            F(f"{g}ScaleMaster", f"Generator {idx}: Scale Master", sm, 10, 400, vis, "% (unverified)"),
            F(f"{g}ScaleX", f"Generator {idx}: Scale X", sx, 10, 400, vis, "% (unverified)"),
            F(f"{g}ScaleY", f"Generator {idx}: Scale Y", sy, 10, 400, vis, "% (unverified)"),
            F(f"{g}Threshold", f"Generator {idx}: Threshold", thr, 0, 100, vis, "% (unverified)"),
            C(f"{g}StartColor", f"Generator {idx}: Start Color", sc_, vis),
            C(f"{g}MidColor", f"Generator {idx}: Mid Color", mc, vis),
            C(f"{g}EndColor", f"Generator {idx}: End Color", ec, vis),
            F(f"{g}MidColorPos", f"Generator {idx}: Mid Color Position", midpos, 0, 100, vis, "% (unverified)"),
            F(f"{g}Blur", f"Generator {idx}: Blur", blur, 0, 200, vis, "% (unverified)"),
            F(f"{g}Opacity", f"Generator {idx}: Opacity", op, 0, 100, vis, "% (unverified)"),
            F(f"{g}TexAmplitude", f"Generator {idx}: Texture Amplitude", tamp, 0, 200, vis, "% (unverified)"),
            F(f"{g}TexOffset", f"Generator {idx}: Texture Offset", toff, -100, 100, vis, "% (unverified)"),
            F(f"{g}TexFrequency", f"Generator {idx}: Texture Frequency", tfreq, 0.2, 12, vis),
            F(f"{g}TexAspect", f"Generator {idx}: Texture Aspect", tasp, 0.2, 5, vis),
            F(f"{g}TexDetail", f"Generator {idx}: Texture Detail", tdet, 1, 8, vis),
        ]
    return ps

LIGHTLEAKS_LEGACY = [
    F("streakAmt", "Streak Amount (%)", 26, 0, 100),
    A("streakAngle", "Streak Angle", 24),
    F("halationAmt", "Halation Amount (%)", 18, 0, 100),
    B("leakOnly", "Leak Only View", False),
    F("mixOriginal", "Mix with Original (%)", 0, 0, 100),
]
CORE_LIGHTLEAKS = r'''
vec4 ll_gen(vec2 uv, float enable, float shape, float viewShape, float sw, float sh,
            float fade, vec2 pos, float rot, float sm, float sx, float sy,
            float thr, vec3 c0, vec3 c1, vec3 c2, float midPos, float blur,
            float op, float tamp, float toff, float tfreq, float tasp, float tdet,
            float seedOff, float t) {
    if (enable < 0.5) return vec4(0.0);
    vec2 d = uv - pos;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -rot - geoRotation);
    vec2 sd = d / max(vec2(sw, sh) / 100.0 * 0.5, vec2(0.02));
    float shapeM = 1.0;
    int shp = int(floor(shape + 0.5));
    if (shp == 1) shapeM = 1.0 - smoothstep(0.2, 1.0, sd.y + sd.x * sd.x * 0.8);
    else if (shp == 2) shapeM = 1.0 - smoothstep(1.0 - fade / 100.0, 1.0, length(sd));
    shapeM = mix(shapeM, 1.0, fade / 200.0);
    if (viewShape > 0.5) return vec4(vec3(shapeM), shapeM);
    vec2 tp = d * tfreq * vec2(tasp, 1.0) * 100.0 / max(sm, 10.0)
            * vec2(100.0 / max(sx, 10.0), 100.0 / max(sy, 10.0));
    tp += vec2(t * 0.13, t * 0.07) + seedOff * 17.0;
    int oct = int(clamp(floor(tdet + 0.5), 1.0, 6.0));
    float n = fx_fbm(tp, oct);
    n = clamp((n - 0.5) * (0.6 + tamp / 60.0) + 0.5 + toff / 200.0, 0.0, 1.0);
    float soft = 0.08 + blur / 100.0 * 0.35;
    float m = smoothstep(thr / 100.0 - soft, thr / 100.0 + soft, n) * shapeM;
    float mp = clamp(midPos / 100.0, 0.05, 0.95);
    vec3 col = n < mp ? mix(c0, c1, n / mp) : mix(c1, c2, (n - mp) / (1.0 - mp));
    return vec4(col, m * op / 100.0);
}
vec4 cx_v3_core(vec2 uv) {
    vec2 guv = uv - geoPosition;
    guv.x *= aurea.region.z / max(aurea.region.w, 1.0);
    guv = fx_rot(guv, -geoRotation);
    guv /= vec2(geoScaleMaster * geoScaleX, geoScaleMaster * geoScaleY) / 10000.0;
    guv.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 luv = geoPosition + guv;
    float t = aurea.time.x * textureMutationRate / 30.0;
    vec4 leak = vec4(0.0);
    vec4 g1 = ll_gen(luv, gen1Enable, gen1Shape, gen1ViewShape, gen1ShapeWidth, gen1ShapeHeight,
        gen1Fade, gen1Position, gen1Rotation, gen1ScaleMaster, gen1ScaleX, gen1ScaleY,
        gen1Threshold, gen1StartColor.rgb, gen1MidColor.rgb, gen1EndColor.rgb, gen1MidColorPos,
        gen1Blur, gen1Opacity, gen1TexAmplitude, gen1TexOffset, gen1TexFrequency,
        gen1TexAspect, gen1TexDetail, randomSeed, t);
    vec4 g2 = ll_gen(luv, gen2Enable, gen2Shape, gen2ViewShape, gen2ShapeWidth, gen2ShapeHeight,
        gen2Fade, gen2Position, gen2Rotation, gen2ScaleMaster, gen2ScaleX, gen2ScaleY,
        gen2Threshold, gen2StartColor.rgb, gen2MidColor.rgb, gen2EndColor.rgb, gen2MidColorPos,
        gen2Blur, gen2Opacity, gen2TexAmplitude, gen2TexOffset, gen2TexFrequency,
        gen2TexAspect, gen2TexDetail, randomSeed + 3.0, t * 0.8);
    vec4 g3 = ll_gen(luv, gen3Enable, gen3Shape, gen3ViewShape, gen3ShapeWidth, gen3ShapeHeight,
        gen3Fade, gen3Position, gen3Rotation, gen3ScaleMaster, gen3ScaleX, gen3ScaleY,
        gen3Threshold, gen3StartColor.rgb, gen3MidColor.rgb, gen3EndColor.rgb, gen3MidColorPos,
        gen3Blur, gen3Opacity, gen3TexAmplitude, gen3TexOffset, gen3TexFrequency,
        gen3TexAspect, gen3TexDetail, randomSeed + 6.0, t * 0.6);
    vec4 g4 = ll_gen(luv, gen4Enable, gen4Shape, gen4ViewShape, gen4ShapeWidth, gen4ShapeHeight,
        gen4Fade, gen4Position, gen4Rotation, gen4ScaleMaster, gen4ScaleX, gen4ScaleY,
        gen4Threshold, gen4StartColor.rgb, gen4MidColor.rgb, gen4EndColor.rgb, gen4MidColorPos,
        gen4Blur, gen4Opacity, gen4TexAmplitude, gen4TexOffset, gen4TexFrequency,
        gen4TexAspect, gen4TexDetail, randomSeed + 9.0, t * 1.1);
    leak.rgb = g1.rgb * g1.a + g2.rgb * g2.a + g3.rgb * g3.a + g4.rgb * g4.a;
    leak.a = clamp(g1.a + g2.a + g3.a + g4.a, 0.0, 1.0);
    // Streaks + orbs (legacy extensions)
    if (streakAmt > 0.01) {
        vec2 sp = fx_rot(fx_px(uv), -streakAngle);
        float streak = fx_noise(vec2(sp.x / 300.0, sp.y / 18.0 + aurea.time.x * 0.2));
        leak.rgb += vec3(1.0, 0.75, 0.5) * pow(streak, 3.0) * streakAmt / 100.0 * 0.35;
        leak.a = clamp(leak.a + pow(streak, 3.0) * streakAmt / 200.0, 0.0, 1.0);
    }
    // Stylize: blur approx via source-independent softening of leak alpha,
    // hue/saturation, exposure, flicker, glow, halation/diffusion.
    float blurK = (blurMaster + blurX + blurY) / 300.0;
    leak.a *= 0.75 + blurK * 0.5;
    vec3 hsv = fx_rgb2hsv(max(leak.rgb, vec3(0.0)));
    hsv.x = fract(hsv.x + leakHue / 6.2831853);
    hsv.y = clamp(hsv.y * (1.0 + leakSaturation / 100.0), 0.0, 1.0);
    leak.rgb = fx_hsv2rgb(hsv);
    float flickWave = sin(aurea.time.x * flickerSpeed * 6.2831853);
    float flickRand = fx_hash(vec2(floor(aurea.time.x * flickerSpeed * 4.0), randomSeed)) * 2.0 - 1.0;
    float flick = 1.0 + mix(flickWave, flickRand, flickerRandomness / 100.0)
                * flickerAmount / 100.0 * 0.5;
    leak.rgb *= flick * exp2(exposure / 100.0);
    vec4 src = fx_straight(fx_src(uv));
    vec3 col = src.rgb;
    if (halationAmt > 0.01) {
        vec3 hb = fx_straight(fx_blur_src(uv, 30.0, 16)).rgb;
        col += hb * (halationAmt / 100.0) * vec3(0.35, 0.12, 0.05);
        col = mix(col, hb, halationAmt / 100.0 * 0.25);
    }
    if (glowIntensity > 0.01) {
        vec3 gb = fx_straight(fx_blur_src(uv, max(glowRadius, 1.0), 20)).rgb;
        col += fx_bright(vec4(gb, 1.0), glowThreshold / 100.0, 0.25).rgb
             * (glowIntensity / 100.0) * 0.5;
    }
    vec3 blended = fx_blend(col, max(leak.rgb, vec3(0.0)), applyMode);
    float la = clamp(leak.a * stylizeOpacity / 100.0, 0.0, 1.0);
    col = mix(col, mix(leak.rgb, blended, applyMix / 100.0), la);
    float alpha = useSourceAlpha > 0.5 ? src.a : max(src.a, la);
    if (leakOnly > 0.5) { col = leak.rgb; alpha = clamp(leak.a * 1.4, 0.0, 1.0); }
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    alpha = mix(alpha, src.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
'''

# ---- cx_missing originals + rewritten cores -----------------------------
def orig_denoise():
    # Documented original controls are only Value Range + Mix with Original
    # (temporal/spatial smoothing described, no further named controls).
    return [
        F("valueRange", "Value Range", 30, 0, 100, unit="% (unverified)"),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
    ]
DENOISE_LEGACY = [
    E("smoothingMode", "Smoothing Mode", ["Temporal-Spatial", "Spatial", "Temporal"], 0),
    F("spatialRadius", "Spatial Radius (px)", 6, 0.5, 40),
    F("temporalAmount", "Temporal Amount (%)", 40, 0, 100),
    F("yRange", "Y Range (%)", 30, 0, 100),
    F("cbRange", "Cb Range (%)", 45, 0, 100),
    F("crRange", "Cr Range (%)", 45, 0, 100),
    F("edgeProtect", "Edge Protect (%)", 60, 0, 100),
    F("detailRestore", "Detail Restore (%)", 25, 0, 100),
    F("chromaAmount", "Chroma Denoise (%)", 70, 0, 100),
    F("lumaAmount", "Luma Denoise (%)", 80, 0, 100),
    B("softenOn", "Soften On", False),
    F("softenRadius", "Soften Radius (px)", 2, 0.5, 20, ("softenOn", 1)),
    F("yClamp", "Y Clamp (%)", 50, 0, 100),
    F("cbClamp", "Cb Clamp (%)", 50, 0, 100),
    F("crClamp", "Cr Clamp (%)", 50, 0, 100),
    E("viewMode", "View", ["Output", "Noise Removed", "Difference"], 0),
    F("shadowAmount", "Shadow Denoise (%)", 100, 0, 200),
    F("highlightAmount", "Highlight Denoise (%)", 60, 0, 200),
    F("skinProtect", "Skin Tone Protect (%)", 0, 0, 100),
]
CORE_DENOISE = r'''
vec4 cx_v3_core(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float range = max(valueRange, 0.1) / 100.0;
    vec3 rangeV = vec3(yRange, cbRange, crRange) / 100.0 * range * 2.0 + 0.01;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int taps = smoothingMode > 1.5 ? 8 : 28;
    for (int i = 0; i < 28; ++i) {
        if (i >= taps) break;
        float tt = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * spatialRadius * sqrt(tt));
        vec4 s = fx_straight(fx_src(uv + off));
        vec3 ycc = vec3(fx_luma(s.rgb), s.b - fx_luma(s.rgb), s.r - fx_luma(s.rgb));
        vec3 ycc0 = vec3(fx_luma(src.rgb), src.b - fx_luma(src.rgb), src.r - fx_luma(src.rgb));
        vec3 dd = abs(ycc - ycc0) / rangeV;
        float w = exp(-dot(dd, dd) * 1.5) * exp(-tt * 1.5);
        sum += s * w; wsum += w;
    }
    vec4 smoothC = sum / max(wsum, 1e-5);
    // Temporal approx without history: stronger smoothing in flat areas,
    // less where local variance (motion/detail proxy) is high.
    float variance = length(smoothC.rgb - src.rgb);
    float flatK = 1.0 - smoothstep(0.02, 0.25, variance * (0.5 + edgeProtect / 100.0));
    float amt = smoothingMode > 0.5 && smoothingMode < 1.5 ? 0.85
        : 0.45 + temporalAmount / 100.0 * 0.5 * flatK;
    float lum = fx_luma(src.rgb);
    amt *= mix(shadowAmount, highlightAmount, smoothstep(0.05, 0.6, lum)) / 100.0;
    vec3 hsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float skin = (1.0 - smoothstep(0.0, 0.08, abs(hsv.x - 0.07))) * smoothstep(0.15, 0.4, hsv.y);
    amt *= 1.0 - skin * skinProtect / 100.0 * 0.7;
    vec3 col = src.rgb;
    float lumaS = fx_luma(smoothC.rgb);
    col = mix(col, vec3(lumaS) + (col - vec3(fx_luma(col))), clamp(amt * lumaAmount / 100.0, 0.0, 1.0));
    col = mix(col, vec3(fx_luma(col)) + (smoothC.rgb - vec3(lumaS)),
              clamp(amt * chromaAmount / 100.0, 0.0, 1.0));
    vec3 cl = vec3(yClamp, cbClamp, crClamp) / 100.0 * 0.5;
    col = src.rgb + clamp(col - src.rgb, -cl, cl);
    if (detailRestore > 0.01) {
        vec3 det = src.rgb - fx_straight(fx_blur_src(uv, 2.0, 12)).rgb;
        col += det * detailRestore / 100.0;
    }
    if (softenOn > 0.5) {
        vec3 sb = fx_straight(fx_blur_src(uv, softenRadius, 16)).rgb;
        col = mix(col, sb, 0.35);
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = clamp((src.rgb - col) * 4.0 + 0.18, vec3(0.0), vec3(1.0));
    else if (vm == 2) col = abs(src.rgb - col) * 6.0;
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), src.a));
}
'''

def orig_harris():
    ps = [E("view", "View", ["Output", "Red", "Green", "Blue"], 0)]
    for name, off in (("Red", -4), ("Green", 0), ("Blue", 4)):
        n = name.lower()
        ps += [
            LI(f"{n}Source", f"{name}: Source"),
            F(f"{n}Offset", f"{name}: Offset", off, -60, 60, unit="frames (spatial px approx)"),
            F(f"{n}Amount", f"{name}: Amount", 100, 0, 200, unit="% (unverified)"),
        ]
    ps.append(F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"))
    return ps
HARRIS_LEGACY = [
    F("offsetScale", "Offset Scale (px/frame)", 3, 0, 20),
    A("offsetAngle", "Offset Angle", 0),
    F("channelBlur", "Channel Blur (px)", 0, 0, 30),
    F("edgeEnhance", "Edge Enhance (%)", 20, 0, 200),
    F("saturationBoost", "Saturation Boost (%)", 15, -100, 200),
    B("swapRB", "Swap Red/Blue", False),
    F("ghostAmount", "Ghost Amount (%)", 0, 0, 100),
    F("vignetteAmt", "Vignette (%)", 10, 0, 100),
    F("grainAmount", "Grain (%)", 0, 0, 100),
]
CORE_HARRIS = r'''
float hs_chan(vec2 uv, float which) {
    vec2 dir = fx_dir(offsetAngle + 1.5708);
    float off = which < 0.5 ? redOffset : which < 1.5 ? greenOffset : blueOffset;
    vec2 suv = uv + fx_uv(dir * off * offsetScale);
    vec4 s;
    if (which < 0.5 && redSource_connected) s = fx_straight(textureLod(redSource, suv, 0.0));
    else if (which > 0.5 && which < 1.5 && greenSource_connected) s = fx_straight(textureLod(greenSource, suv, 0.0));
    else if (which > 1.5 && blueSource_connected) s = fx_straight(textureLod(blueSource, suv, 0.0));
    else if (channelBlur > 0.5) s = fx_straight(fx_blur_src(suv, channelBlur, 16));
    else s = fx_straight(fx_src(suv));
    return which < 0.5 ? s.r : which < 1.5 ? s.g : s.b;
}
vec4 cx_v3_core(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float r = hs_chan(uv, swapRB > 0.5 ? 2.0 : 0.0) * redAmount / 100.0;
    float g = hs_chan(uv, 1.0) * greenAmount / 100.0;
    float b = hs_chan(uv, swapRB > 0.5 ? 0.0 : 2.0) * blueAmount / 100.0;
    vec3 col = vec3(r, g, b);
    if (ghostAmount > 0.01) {
        vec3 ghost = vec3(hs_chan(uv, 0.0), hs_chan(uv, 1.0), hs_chan(uv, 2.0));
        col = mix(col, ghost * 0.7 + src.rgb * 0.3, ghostAmount / 100.0 * 0.5);
    }
    float l = fx_luma(col);
    col = max(mix(vec3(l), col, 1.0 + saturationBoost / 100.0), vec3(0.0));
    if (edgeEnhance > 0.01) {
        vec3 det = col - fx_straight(fx_blur_src(uv, 2.0, 12)).rgb;
        col += det * edgeEnhance / 100.0 * 0.5;
    }
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.35, 0.95, length(vd)) * vignetteAmt / 100.0;
    if (grainAmount > 0.01) {
        col += (fx_hash(fx_px(uv) + floor(aurea.time.x * 24.0)) - 0.5)
             * grainAmount / 100.0 * 0.2;
    }
    int vm = int(floor(view + 0.5));
    if (vm == 1) col = vec3(r, 0.0, 0.0);
    else if (vm == 2) col = vec3(0.0, g, 0.0);
    else if (vm == 3) col = vec3(0.0, 0.0, b);
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), src.a));
}
'''

def orig_median():
    return [
        E("mode", "Mode", ["Pixel Selected by Channel", "Selected Channel Only",
                           "RGBA Separately", "Most Common Pixel"], 2),
        E("channel", "Channel", ["Luminance", "Lightness", "Brightness", "Hue",
                                 "Saturation", "Alpha", "Red", "Green", "Blue"], 0),
        B("preserveAlpha", "Preserve Alpha", True),
        F("medianLength", "Median Length", 9, 0, 120, unit="px (unverified)"),
        F("medianWidth", "Median Width", 9, 0, 120, unit="px (unverified)"),
        A("medianAngle", "Median Angle", 0),
        B("enableFractional", "Enable Fractional", True),
        F("medianLevel", "Median Level", 100, 0, 100, unit="% (unverified)"),
        F("softness", "Softness", 20, 0, 100, unit="% (unverified)"),
        E("compositing", "Compositing", ["None", "Under", "Over"] + BLEND12, 2),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
    ]
MEDIAN_LEGACY = [
    F("iterations", "Iterations", 1, 1, 4),
    F("detailRestore", "Detail Restore (%)", 15, 0, 100),
    F("edgeProtect", "Edge Protect (%)", 30, 0, 100),
    F("posterizeMix", "Posterize Mix (%)", 0, 0, 100),
    F("posterizeLevels", "Posterize Levels", 8, 2, 32),
    F("saturationBoost", "Saturation (%)", 8, -100, 150),
    E("viewMode", "View", ["Output", "Median Only", "Difference"], 0),
]
CORE_MEDIAN = r'''
float md_chan(vec4 s) {
    int ch = int(floor(channel + 0.5));
    vec3 hsv = fx_rgb2hsv(max(s.rgb, vec3(0.0)));
    if (ch == 1) return (max(max(s.r, s.g), s.b) + min(min(s.r, s.g), s.b)) * 0.5;
    if (ch == 2) return max(max(s.r, s.g), s.b);
    if (ch == 3) return hsv.x;
    if (ch == 4) return hsv.y;
    if (ch == 5) return s.a;
    if (ch == 6) return s.r;
    if (ch == 7) return s.g;
    if (ch == 8) return s.b;
    return fx_luma(s.rgb);
}
vec4 md_median(vec2 uv, float lenK, float widK) {
    vec4 smps[9];
    float vals[9];
    vec2 ax = fx_dir(medianAngle + 1.5708);
    vec2 ay = vec2(-ax.y, ax.x);
    int idx = 0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 off = ax * float(i) * medianLength * lenK * 0.5
                     + ay * float(j) * medianWidth * widK * 0.5;
            smps[idx] = fx_straight(fx_src(uv + fx_uv(off)));
            vals[idx] = md_chan(smps[idx]);
            idx++;
        }
    }
    float sorted[9];
    for (int i = 0; i < 9; ++i) sorted[i] = vals[i];
    for (int i = 0; i < 9; ++i) {
        for (int j = i + 1; j < 9; ++j) {
            if (sorted[j] < sorted[i]) {
                float tmp = sorted[i]; sorted[i] = sorted[j]; sorted[j] = tmp;
            }
        }
    }
    float med = sorted[4];
    int md = int(floor(mode + 0.5));
    vec4 src = fx_straight(fx_src(uv));
    if (md == 0) {
        vec4 acc = vec4(0.0); float cnt = 0.0;
        for (int i = 0; i < 9; ++i) {
            if (abs(vals[i] - med) < 0.02) { acc += smps[i]; cnt += 1.0; }
        }
        return cnt > 0.5 ? acc / cnt : smps[4];
    }
    if (md == 1) {
        vec4 outC = src;
        int ch = int(floor(channel + 0.5));
        if (ch == 6) outC.r = med;
        else if (ch == 7) outC.g = med;
        else if (ch == 8) outC.b = med;
        else if (ch == 5) outC.a = med;
        else {
            float l = max(fx_luma(src.rgb), 0.001);
            outC.rgb = src.rgb * (med / l);
        }
        return outC;
    }
    if (md == 3) {
        int best = 4; float bestScore = 1e9;
        for (int i = 0; i < 9; ++i) {
            float score = 0.0;
            for (int j = 0; j < 9; ++j) score += length(smps[i].rgb - smps[j].rgb);
            if (score < bestScore) { bestScore = score; best = i; }
        }
        return smps[best];
    }
    // RGBA separately: per-channel median via sorted copies
    vec4 outC = src;
    for (int c = 0; c < 4; ++c) {
        float cv[9];
        for (int i = 0; i < 9; ++i) cv[i] = smps[i][c];
        for (int i = 0; i < 9; ++i) {
            for (int j = i + 1; j < 9; ++j) {
                if (cv[j] < cv[i]) { float tmp = cv[i]; cv[i] = cv[j]; cv[j] = tmp; }
            }
        }
        outC[c] = cv[4];
    }
    return outC;
}
vec4 cx_v3_core(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 med = md_median(uv, 1.0, 1.0);
    if (enableFractional > 0.5) {
        float frac = fract(medianLength) * 0.5 + fract(medianWidth) * 0.5;
        vec4 med2 = md_median(uv, 0.7, 0.7);
        med = mix(med2, med, 0.5 + frac * 0.5);
    }
    if (iterations > 1.5) {
        vec4 medB = md_median(uv + fx_uv(vec2(1.0, 0.0)), 1.0, 1.0);
        med = mix(med, medB, clamp((iterations - 1.0) / 3.0, 0.0, 1.0) * 0.6);
    }
    vec3 col = med.rgb;
    float alpha = preserveAlpha > 0.5 ? src.a : med.a;
    float edge = clamp(length(src.rgb - med.rgb) * 3.0, 0.0, 1.0);
    float amt = medianLevel / 100.0 * (1.0 - edge * edgeProtect / 100.0 * 0.7);
    amt *= 1.0 - softness / 200.0 * edge;
    col = mix(src.rgb, col, clamp(amt, 0.0, 1.0));
    if (posterizeMix > 0.01) {
        vec3 post = floor(clamp(col, 0.0, 1.0) * posterizeLevels + 0.5) / posterizeLevels;
        col = mix(col, post, posterizeMix / 100.0);
    }
    float l = fx_luma(col);
    col = max(mix(vec3(l), col, 1.0 + saturationBoost / 100.0), vec3(0.0));
    if (detailRestore > 0.01) {
        col += (src.rgb - fx_straight(fx_blur_src(uv, 2.0, 12)).rgb) * detailRestore / 100.0;
    }
    int comp = int(floor(compositing + 0.5));
    if (comp == 1) col = mix(col, src.rgb, src.a);
    else if (comp >= 3) col = mix(col, fx_blend(src.rgb, max(col, vec3(0.0)), float(comp - 3)), 0.5);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = med.rgb;
    else if (vm == 2) col = abs(src.rgb - col) * 4.0;
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
'''

def orig_snow():
    return [
        F("snowAmount", "Snow Amount", 60, 0, 200, unit="% (unverified)"),
        A("snowAngle", "Snow Angle", 12),
        F("snowSpeed", "Snow Speed", 50, 0, 200, unit="% (unverified)"),
        F("snowDepth", "Snow Depth", 60, 0, 200, unit="% (unverified)"),
        B("compositeOnAlpha", "Composite on Alpha", False),
        P("panXY", "Pan XY", (0.5, 0.5)),
        LI("compositeLayer", "Composite Layer"),
        F("compositeDepth", "Composite Depth", 50, 0, 200, unit="% (unverified)"),
        F("randomSeed", "Random Seed", 7, 0, 999),
        C("flakeColor", "Color", "#ffffff"),
        LI("colorSourceLayer", "Color Source Layer"),
        F("flakeSize", "Size", 6, 0.5, 40, unit="px (unverified)"),
        F("sizeVariance", "Size Variance", 50, -100, 100, unit="% (unverified)"),
        E("flakeShape", "Shape", ["Flakes", "Blurs", "Sparkles"], 1),
        F("flakeCharacter", "Character", 0, -100, 100, unit="% (unverified)"),
        F("flakeOpacity", "Opacity", 90, 0, 100, unit="% (unverified)"),
        F("brightnessVariance", "Brightness Variance", 30, 0, 100, unit="% (unverified)"),
        B("useEndColor", "Use End Color", False),
        C("endColor", "End Color", "#c8dcff", ("useEndColor", 1)),
        LI("endColorSourceLayer", "End Color Source Layer", ("useEndColor", 1)),
        F("endOpacity", "End Opacity", 70, 0, 100, ("useEndColor", 1), "% (unverified)"),
        F("midpointLocation", "Midpoint Location", 50, 0, 100, ("useEndColor", 1), "% (unverified)"),
        F("particleLifespan", "Particle Lifespan", 6, 0.5, 30, unit="s (unverified)"),
        F("generationWidth", "Generation Width", 100, 10, 300, unit="% (unverified)"),
        F("tileWidth", "Tile Width", 100, 10, 300, unit="% (unverified)"),
        F("speedVariance", "Speed Variance", 40, 0, 100, unit="% (unverified)"),
        F("directionVariance", "Direction Variance", 30, 0, 100, unit="% (unverified)"),
        F("chaosAmplitude", "Amplitude", 20, -100, 100, unit="% (doc default 0; promo 20)"),
        F("amplVariance", "Ampl. Variance", 40, 0, 100, unit="% (unverified)"),
        F("chaosFrequency", "Frequency", 30, 0, 100, unit="% (unverified)"),
        F("freqVariance", "Freq. Variance", 40, 0, 100, unit="% (unverified)"),
        LI("stickToLayer", "Stick to Layer"),
        E("layerUseChannel", "Layer Use Channel",
          ["Alpha", "Inv Alpha", "Luma", "Inv Luma", "Red", "Inv Red", "Green",
           "Inv Green", "Blue", "Inv Blue", "Premult Luma", "Premult Inv Luma"], 0),
        E("pixelChooserInteraction", "Pixel Chooser Interaction",
          ["None", "Use PC Layer", "Use PC Layer Inverted",
           "Use PC Layer and Pixel Choice", "Use PC Layer Inverted and Pixel Choice"], 0),
        E("layerMode", "Layer Mode", ["Binary", "Gradient"], 1),
        F("fallthruPercent", "Fallthru Percent", 20, 0, 100, unit="%"),
        F("fallthruMaximum", "Fallthru Maximum", 2, 0, 20),
        B("stickToGround", "Stick to Ground", False),
        B("viewGround", "View Ground", False, ("stickToGround", 1)),
        F("groundHeight", "Ground Height", 90, 0, 100, ("stickToGround", 1), "% (unverified)"),
    ]
SNOW_LEGACY = [
    F("windGust", "Wind Gust (%)", 15, 0, 100),
    F("windGustSpeed", "Wind Gust Speed (Hz)", 0.4, 0, 3),
    F("depthBlur", "Depth Blur (%)", 40, 0, 100),
    F("sparkleAmount", "Sparkle (%)", 20, 0, 100),
    F("accumulation", "Ground Accumulation (%)", 0, 0, 100),
    F("mixOriginal", "Mix with Original (%)", 0, 0, 100),
]
CORE_SNOW = r'''
vec3 sn_flakeColor(vec2 uv, float depthK, float bright) {
    vec3 c0 = flakeColor.rgb;
    if (colorSourceLayer_connected) c0 = fx_straight(textureLod(colorSourceLayer, uv, 0.0)).rgb;
    if (useEndColor > 0.5) {
        vec3 c1 = endColor.rgb;
        if (endColorSourceLayer_connected) c1 = fx_straight(textureLod(endColorSourceLayer, uv, 0.0)).rgb;
        float mp = clamp(midpointLocation / 100.0, 0.05, 0.95);
        float k = depthK < mp ? depthK / mp * 0.5 : 0.5 + (depthK - mp) / (1.0 - mp) * 0.5;
        c0 = mix(c0, c1, k * endOpacity / 100.0);
    }
    return c0 * bright;
}
vec4 cx_v3_core(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec3 base = src.rgb;
    float baseA = src.a;
    if (compositeLayer_connected) {
        vec4 comp = fx_straight(textureLod(compositeLayer,
            uv + (panXY - 0.5) * compositeDepth / 500.0, 0.0));
        base = mix(base, comp.rgb, comp.a * 0.85);
        baseA = max(baseA, comp.a);
    }
    if (compositeOnAlpha > 0.5) { base = vec3(0.0); baseA = 0.0; }
    vec2 pan = (panXY - 0.5) * snowDepth / 100.0;
    float gust = sin(aurea.time.x * windGustSpeed * 6.2831853) * windGust / 100.0;
    vec3 snowCol = vec3(0.0);
    float snowA = 0.0;
    for (int layer = 0; layer < 3; ++layer) {
        float fl = float(layer);
        float depthK = 0.35 + fl * 0.4 * snowDepth / 60.0;
        float cell = mix(90.0, 34.0, fl / 2.0) * generationWidth / 100.0
                   * tileWidth / 100.0;
        float speed = snowSpeed / 100.0 * (0.35 + fl * 0.45) * 60.0;
        vec2 drift = vec2(sin(snowAngle) + gust * 0.6, cos(snowAngle)) * speed;
        vec2 p = fx_px(uv + pan * (0.3 + fl * 0.3)) - drift * aurea.time.x;
        vec2 grid = floor(p / cell);
        for (int j = -1; j <= 1; ++j) {
            for (int i = -1; i <= 1; ++i) {
                vec2 cellId = grid + vec2(float(i), float(j));
                vec2 h = fx_hash2(cellId + randomSeed * 3.1 + fl * 19.0);
                float density = snowAmount / 100.0 * (0.5 + fl * 0.3);
                if (h.x > density) continue;
                float life = fract(aurea.time.x / max(particleLifespan, 0.5)
                    + fx_hash(cellId + 7.7));
                float fade = smoothstep(0.0, 0.15, life) * smoothstep(1.0, 0.8, life);
                float spdVar = 1.0 + (fx_hash(cellId + 1.3) - 0.5) * speedVariance / 50.0;
                float dirVar = (fx_hash(cellId + 2.9) - 0.5) * directionVariance / 100.0;
                vec2 center = (cellId + h) * cell
                    + vec2(dirVar * cell, (spdVar - 1.0) * cell * 0.5);
                float amp = chaosAmplitude / 100.0
                    * (1.0 + (fx_hash(cellId + 4.1) - 0.5) * amplVariance / 50.0);
                float freq = chaosFrequency / 100.0
                    * (1.0 + (fx_hash(cellId + 5.3) - 0.5) * freqVariance / 50.0);
                center.x += sin((p.y / cell + fx_hash(cellId + 6.7) * 6.28)
                    * freq * 6.28) * amp * cell * 0.35;
                float size = flakeSize * depthK
                    * (1.0 + (fx_hash(cellId + 8.9) - 0.5) * abs(sizeVariance) / 50.0
                       * sign(sizeVariance + 0.001));
                size = max(size, 0.6);
                vec2 d = (p - center) / size;
                float dist = length(d);
                int shp = int(floor(flakeShape + 0.5));
                float m = 0.0;
                if (shp == 0) {
                    float ang = atan(d.y, d.x);
                    float arms = 0.65 + 0.35 * cos(ang * 6.0);
                    float detail = 0.8 + flakeCharacter / 200.0;
                    m = 1.0 - smoothstep(arms * detail - 0.25, arms * detail, dist);
                } else if (shp == 1) {
                    float soft = 0.55 + flakeCharacter / 200.0
                        + depthBlur / 100.0 * (1.0 - fl / 2.0) * 0.5;
                    m = exp(-dist * dist / max(soft, 0.1));
                } else {
                    float len = 1.0 + flakeCharacter / 60.0;
                    float cross = exp(-abs(d.x) * 6.0) * exp(-abs(d.y) / len)
                                + exp(-abs(d.y) * 6.0) * exp(-abs(d.x) / len);
                    m = clamp(cross, 0.0, 1.0) * (0.6 + sparkleAmount / 100.0);
                }
                float bright = 1.0 + (fx_hash(cellId + 11.1) - 0.5)
                    * brightnessVariance / 50.0;
                float a = clamp(m, 0.0, 1.0) * flakeOpacity / 100.0 * fade;
                snowCol += sn_flakeColor(uv, depthK, bright) * a;
                snowA = clamp(snowA + a, 0.0, 1.0);
            }
        }
    }
    // Interaction: stick to layer channel / ground accumulation
    float stick = 0.0;
    if (stickToLayer_connected) {
        vec4 sl = textureLod(stickToLayer, uv, 0.0);
        vec3 sls = fx_straight(sl).rgb;
        int ch = int(floor(layerUseChannel + 0.5));
        float v = ch == 0 ? sl.a : ch == 1 ? 1.0 - sl.a
            : ch == 2 ? fx_luma(sls) : ch == 3 ? 1.0 - fx_luma(sls)
            : ch == 4 ? sls.r : ch == 5 ? 1.0 - sls.r
            : ch == 6 ? sls.g : ch == 7 ? 1.0 - sls.g
            : ch == 8 ? sls.b : ch == 9 ? 1.0 - sls.b
            : ch == 10 ? fx_luma(sl.rgb) : 1.0 - fx_luma(sl.rgb);
        if (layerMode < 0.5) v = step(0.5, v);
        float edge = clamp(v - fx_luma(textureLod(stickToLayer,
            uv + fx_uv(vec2(0.0, -6.0)), 0.0).rgb), 0.0, 1.0);
        stick = edge * (1.0 - fallthruPercent / 100.0)
            * clamp(fallthruMaximum / 4.0, 0.2, 1.5);
        int pci = int(floor(pixelChooserInteraction + 0.5));
        if (pci == 2 || pci == 4) stick = edge * 0.5;
        if (pci >= 3) snowA *= clamp(v + 0.3, 0.0, 1.0);
    }
    if (stickToGround > 0.5) {
        float ground = smoothstep(groundHeight / 100.0 - 0.06, groundHeight / 100.0, uv.y);
        stick = max(stick, ground * 0.8);
        if (viewGround > 0.5) {
            float gridLine = step(0.92, fract(uv.x * 20.0)) + step(0.92, fract(uv.y * 20.0));
            base = mix(base, vec3(0.0, 1.0, 0.4), clamp(gridLine, 0.0, 1.0) * ground * 0.6);
        }
    }
    float accum = stick * (0.4 + accumulation / 100.0);
    snowCol += flakeColor.rgb * accum * 0.7;
    snowA = clamp(snowA + accum * 0.6, 0.0, 1.0);
    vec3 col = base + snowCol;
    float alpha = max(baseA, snowA);
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    alpha = mix(alpha, src.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
'''

def orig_zblur():
    return [
        E("view", "View", ["Output", "In-Focus Zone", "Z Map"], 0),
        E("blurType", "Blur Type", ["Faster", "Smoother"], 1),
        LI("zLayer", "Z Layer"),
        E("zChannel", "Z Channel", ["Alpha", "Red", "Green", "Blue",
                                    "Luminance", "Lightness", "Brightness"], 4),
        F("maxBlur", "Max Blur", 36, 0, 200, unit="px (unverified)"),
        F("blurAspect", "Blur Aspect Ratio", 0, -100, 100, unit="% (unverified)"),
        F("focalPoint", "Focal Point", 50, 0, 100, unit="% (unverified)"),
        F("depthOfField", "Depth of Field", 25, 0, 100, unit="% (unverified)"),
        B("invertZ", "Invert Z Channel", False),
        F("smoothZ", "Smooth Z Channel", 8, 0, 60, unit="px (unverified)"),
        F("zGamma", "Z Channel Gamma", 1, 0.1, 5),
        F("mixOriginal", "Mix with Original", 0, 0, 100, unit="% (unverified)"),
    ]
ZBLUR_LEGACY = [
    F("nearScale", "Near Scale (%)", 100, 0, 300),
    F("farScale", "Far Scale (%)", 100, 0, 300),
    F("highlightBoost", "Highlight Boost (%)", 35, 0, 250),
    F("highlightThresh", "Highlight Threshold (%)", 55, 0, 100),
    E("apertureShape", "Aperture Shape", ["Disc", "Hexagon", "Octagon", "Square"], 0),
    A("apertureRotation", "Aperture Rotation", 0),
    F("fogAmount", "Fog Amount (%)", 0, 0, 100),
    C("fogColor", "Fog Color", "#a8b8c8"),
    F("edgeProtect", "Edge Protect (%)", 40, 0, 100),
    B("useSourceDepth", "Use Source As Depth", True),
    F("depthContrast", "Depth Contrast (%)", 0, -100, 100),
]
CORE_ZBLUR = r'''
float zb_depth(vec2 uv) {
    vec4 s;
    if (zLayer_connected) {
        s = smoothZ > 0.5 ? fx_blur_tex(zLayer, uv, smoothZ, 16)
                          : textureLod(zLayer, uv, 0.0);
    } else if (useSourceDepth > 0.5) {
        s = smoothZ > 0.5 ? fx_blur_src(uv, smoothZ, 16) : fx_src(uv);
    } else {
        return focalPoint / 100.0;
    }
    vec3 ss = fx_straight(s).rgb;
    int ch = int(floor(zChannel + 0.5));
    float z = ch == 0 ? s.a : ch == 1 ? ss.r : ch == 2 ? ss.g : ch == 3 ? ss.b
        : ch == 4 ? fx_luma(ss)
        : ch == 5 ? (max(max(ss.r, ss.g), ss.b) + min(min(ss.r, ss.g), ss.b)) * 0.5
        : max(max(ss.r, ss.g), ss.b);
    z = pow(clamp(z, 0.0, 1.0), 1.0 / max(zGamma, 0.05));
    z = clamp((z - 0.5) * (1.0 + depthContrast / 100.0) + 0.5, 0.0, 1.0);
    if (invertZ > 0.5) z = 1.0 - z;
    return z;
}
vec4 cx_v3_core(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float z = zb_depth(uv);
    float focal = focalPoint / 100.0;
    float dof = max(depthOfField / 100.0, 0.01);
    float coc = clamp(abs(z - focal) / dof, 0.0, 1.0);
    coc = coc * coc * (3.0 - 2.0 * coc);
    float sideScale = z < focal ? nearScale : farScale;
    float radius = maxBlur * coc * sideScale / 100.0;
    vec3 col = src.rgb;
    if (radius > 0.4) {
        int taps = blurType < 0.5 ? 16 : 36;
        vec3 sum = vec3(0.0); float wsum = 0.0;
        float aspect = 1.0 + blurAspect / 100.0;
        for (int i = 0; i < 36; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps);
            float ang = float(i) * 2.39996323 + apertureRotation;
            vec2 off = vec2(cos(ang) * aspect, sin(ang) / aspect) * radius * sqrt(tt);
            int shp = int(floor(apertureShape + 0.5));
            if (shp == 1) off *= 0.85 + 0.15 * cos(ang * 6.0);
            else if (shp == 2) off *= 0.9 + 0.1 * cos(ang * 8.0);
            else if (shp == 3) off = clamp(off, vec2(-radius * 0.7), vec2(radius * 0.7));
            vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
            float w = 1.0;
            float hl = smoothstep(highlightThresh / 100.0, 1.0, fx_luma(s.rgb));
            w += hl * highlightBoost / 100.0 * 2.0;
            float edgeW = 1.0 - abs(zb_depth(uv + fx_uv(off)) - z) * edgeProtect / 50.0;
            w *= clamp(edgeW, 0.15, 1.0);
            sum += s.rgb * w; wsum += w;
        }
        col = mix(src.rgb, sum / max(wsum, 1e-5), clamp(coc * 1.4, 0.0, 1.0));
    }
    if (fogAmount > 0.01) {
        col = mix(col, fogColor.rgb, fogAmount / 100.0 * coc * 0.7);
    }
    int vm = int(floor(view + 0.5));
    if (vm == 1) col = mix(vec3(0.15), vec3(0.0, 1.0, 0.4), 1.0 - coc);
    else if (vm == 2) col = vec3(z);
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), src.a));
}
'''

# ---- registry ------------------------------------------------------------
PRESET_NAMES = {
    "light-leaks": ["Default", "Warm Edge Leak", "Corner Wash", "Pink Dream",
                    "Cool Blue Leak", "Full Frame Dream", "Subtle Film",
                    "Heavy Burn", "Sunset Leak", "Green Chemical", "Streak Leaks",
                    "Halation Leak", "Leak Only", "Flicker Burn"],
    "denoise": ["Default", "Light Cleanup", "Heavy Noise", "Chroma Only",
                "Luma Only", "Archive Restore", "Skin Friendly", "Shadow Lift",
                "Detail Keep", "Soft Portrait", "Temporal Strong", "Spatial Only",
                "Noise View", "Broadcast Clean"],
    "harris-shutter": ["Default", "Classic Harris", "Wide Split", "Subtle Fringe",
                       "Vertical Split", "Diagonal Split", "Ghost Channels",
                       "Swap RB", "Soft Channels", "Hard Edge", "Red View",
                       "Green View", "Blue View", "Vintage Print"],
    "median": ["Default", "Painterly", "Salt Pepper Clean", "Horizontal Smear",
               "Vertical Smear", "Diagonal Median", "Most Common", "Channel Median",
               "Poster Median", "Soft Median", "Strong Median", "Detail Median",
               "Difference View", "Watercolor"],
    "snow": ["Default", "Light Snow", "Blizzard", "Sparkle Snow", "Big Flakes",
             "Fine Powder", "Windy Snow", "Chaos Storm", "Ground Accumulation",
             "Blue End Color", "Slow Drift", "Fast Fall", "Depth Snow", "Alpha Composite"],
    "z-blur": ["Default", "Rack Focus Near", "Rack Focus Far", "Shallow DOF",
               "Deep Focus", "Hex Bokeh", "Foggy Depth", "Highlight Bokeh",
               "In-Focus View", "Z Map View", "Anamorphic Blur", "Soft Portrait",
               "Inverted Depth", "Extreme Blur"],
}
PLUGINS = [
    # dir, orig fn, hook, renames, text patches, rewritten core, legacy override,
    # ae matchName (unverified), notes
    ("cx_all/cartoon-look", orig_cartoon, HOOK_CARTOON, CARTOON_RENAME, [], None, None,
     "BCC6Cartoon2Look", "Legacy matchName from BCC7-era list; current unverified."),
    ("cx_all/film-damage", orig_film, HOOK_FILM, FILM_RENAME,
     [("else if (et == 2) src = cx_straight(clamp(suv", "else if (et == 3) src = cx_straight(clamp(suv"),
      ("if (et == 3) src.a = 0.0", "if (et == 2) src.a = 0.0")], None, None,
     "BCC3Film Damage", "Legacy matchName from BCC7-era list; current unverified. "
     "Edge Type options reordered to documented Mirror/Black/Transparent/Smear."),
    ("cx_all/flash", orig_flash, HOOK_FLASH, {}, [], None, None,
     None, "No BCC Flash found in Boris docs; closest original BCC Lens Flash "
     "controls used, plugin name/id kept. MatchName unknown."),
    ("cx_all/glow-alpha-edge", orig_glow_alpha, HOOK_GLOW_ALPHA, {}, [], None, None,
     None, "Documented name is BCC Glow Alpha Edges (plural); plugin name kept."),
    ("cx_all/light-leaks", orig_lightleaks, "", {}, [], CORE_LIGHTLEAKS, LIGHTLEAKS_LEGACY,
     None, "Core rewritten to documented Geometry/Stylize/4-generator set."),
    ("cx_all/polar-displacement", orig_polar, HOOK_POLAR, {}, [], None, None,
     None, "Map displacement defaults 0 so promo twist look is unchanged; "
     "map resample is approximate (core pre-rendered)."),
    ("cx_all/rays-ring", orig_rays, HOOK_RAYS, {}, [], None, None,
     None, "Look/Color/Light From option sets expanded to documented values; "
     "preset indices remapped on first v3 run."),
    ("cx_all/tilt-shift", orig_tilt, HOOK_TILT, {}, [], None, None,
     None, "No BCC Tilt-Shift found in Boris docs; control set unverified."),
    ("cx_all/wave", orig_wave, HOOK_WAVE, WAVE_RENAME,
     [(r"\bwaveSpeed\b", "(waveSpeed * 0.1)")], None, None,
     None, "Speed now documented scale (default 10); Phase is degrees float."),
    ("cx_missing/denoise", orig_denoise, "", {}, [], CORE_DENOISE, DENOISE_LEGACY,
     None, "Temporal smoothing approximated spatially (no history input); "
     "documented original controls are only Value Range + Mix."),
    ("cx_missing/harris-shutter", orig_harris, "", {}, [], CORE_HARRIS, HARRIS_LEGACY,
     None, "Frame Offset approximated as spatial channel offset (no history); "
     "per-channel Source layers supported."),
    ("cx_missing/median", orig_median, "", {}, [], CORE_MEDIAN, MEDIAN_LEGACY,
     None, "True 3x3 median over rotated Length/Width rectangle."),
    ("cx_missing/snow", orig_snow, "", {}, [], CORE_SNOW, SNOW_LEGACY,
     None, "Procedural 3-depth flake field; stick/ground approximated."),
    ("cx_missing/z-blur", orig_zblur, "", {}, [], CORE_ZBLUR, ZBLUR_LEGACY,
     None, "Depth from Z Layer or source channel; variable-radius bokeh."),
]

def strip_meta(p):
    return {k: v for k, v in p.items() if not k.startswith("_")}

def default_of(p):
    return p.get("default")

def preset_value(p, frac, seed):
    t = p["type"]
    if t == "bool":
        return frac > 0.5
    if t == "enum":
        return min(int(frac * len(p["options"])), len(p["options"]) - 1)
    if t == "color":
        palette = ["#ff8a3a", "#3a9aff", "#ff3a6a", "#ffd76a", "#7ac8ff",
                   "#101010", "#ffffff", "#2a9d8f"]
        return palette[seed % len(palette)]
    if t == "point":
        return [round(0.2 + frac * 0.6, 3), round(0.8 - frac * 0.6, 3)]
    if t == "layerImage":
        return None
    lo, hi = p.get("min", 0), p.get("max", 100)
    v = lo + frac * (hi - lo)
    return round(v, 3) if isinstance(v, float) else v

def hash01(s):
    h = 2166136261
    for ch in s.encode():
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return (h % 10000) / 10000.0

def build_presets(slug, manifest, params, renames, first_run):
    by_id = {p["id"]: p for p in params}
    defaults = {p["id"]: default_of(p) for p in params
                if p["type"] != "layerImage" and default_of(p) is not None}
    presets = []
    if slug in PRESET_NAMES:
        for idx, name in enumerate(PRESET_NAMES[slug]):
            if idx == 0:
                presets.append({"id": "default", "name": "Default", "set": dict(defaults)})
                continue
            s = {}
            cand = [p for p in params if p["type"] != "layerImage"
                    and not p["id"].startswith("x")]
            for j, p in enumerate(cand):
                if hash01(f"{slug}:{idx}:{p['id']}") < 0.22:
                    v = preset_value(p, hash01(f"{slug}:{idx}:{j}:v"), idx + j)
                    if v is not None and v != default_of(p):
                        s[p["id"]] = v
            # guarantee a visible, distinct look
            s.setdefault(cand[idx % len(cand)]["id"],
                         preset_value(cand[idx % len(cand)], 0.15 + idx * 0.05, idx))
            presets.append({"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                            "name": name, "set": s})
        return presets
    ext_ids = [p["id"] for p in params if p["id"].startswith("x")]
    for idx, old in enumerate(manifest.get("presets", [])):
        if idx == 0:
            presets.append({"id": "default", "name": "Default", "set": dict(defaults)})
            continue
        s = {}
        for k, v in old.get("set", {}).items():
            k2 = renames.get(k, k)
            if k2 not in by_id:
                continue
            if first_run and slug == "wave" and k2 == "waveSpeed":
                v = min(v * 10, by_id[k2]["max"])
            if first_run and slug == "rays-ring" and k2 == "look":
                v = min(v + 1, len(by_id[k2]["options"]) - 1)
            if first_run and slug == "rays-ring" and k2 == "colorMode" and v == 3:
                v = 4
            if first_run and slug == "rays-ring" and k2 == "lightFrom":
                v = {4: 6, 5: 0}.get(v, v)
            if first_run and slug == "film-damage" and k2 == "edgeType":
                v = {2: 3, 3: 2}.get(v, v)
            s[k2] = v
        # deterministic extension variation per preset
        section = idx % 6
        tweaks = [
            {"xMatteOn": 1, "xMatteMode": idx % 6, "xMatteSize": 45 + idx * 4,
             "xMatteFeather": 20 + idx * 5},
            {"xGradeOn": 1, "xExposure": round(-0.6 + idx * 0.12, 2),
             "xTemp": -40 + idx * 7, "xVibrance": 10 + idx * 4},
            {"xHueOn": 1, "xHueReds": -30 + idx * 6, "xHueBlues": 40 - idx * 5,
             "xHueSat": -10 + idx * 3},
            {"xDetailOn": 1, "xSharpen": 15 + idx * 6, "xClarity": -20 + idx * 5},
            {"xGlowOn": 1, "xGlowAmount": 20 + idx * 9, "xGlowRadius": 18 + idx * 6,
             "xGlowThreshold": 35 + idx * 4},
            {"xTransformOn": 1, "xScale": 92 + idx * 2, "xRotation": -6 + idx * 1.5,
             "xAnimOn": 1, "xAnimAmount": 10 + idx * 4, "xAnimTarget": idx % 5,
             "xDither": idx * 3},
        ][section]
        for k, v in tweaks.items():
            if k in by_id:
                s[k] = v
        if not s:
            s = {"xGradeOn": 1, "xExposure": 0.3}
        presets.append({"id": old.get("id", f"preset-{idx}"),
                        "name": old.get("name", f"Preset {idx}"), "set": s})
    while len(presets) < 14:
        idx = len(presets)
        presets.append({"id": f"variation-{idx}", "name": f"Variation {idx}",
                        "set": {"xGradeOn": 1, "xExposure": round(idx * 0.07, 2)}})
    return presets[:14]

def build_one(entry):
    rel, orig_fn, hook, renames, patches, core_code, legacy_override, ae_name, notes = entry
    slug = rel.split("/")[1]
    folder = SRC / rel
    manifest = json.loads((folder / "plugin.json").read_text())
    first_run = manifest.get("version") != "3.0.0"
    orig = orig_fn()
    for p in orig:
        p["_orig"] = True
    orig_ids = {p["id"] for p in orig}
    if legacy_override is not None:
        legacy = [dict(p) for p in legacy_override]
    else:
        legacy = []
        for p in manifest["params"]:
            if p["id"] in orig_ids or p["id"] in renames or p["id"].startswith("x"):
                continue
            q = dict(p)
            q["_unit"] = ("%" if "(%)" in q.get("label", "") else
                          "px" if "(px)" in q.get("label", "") else "")
            legacy.append(q)
    # extension tier: full when it fits and is needed to reach ~85+
    base_total = len(orig) + len(legacy)
    full = base_total + len(ext_params(True)) <= 155 and base_total < 60
    compact = base_total + len(ext_params(False)) > 160
    ext = ext_params(full, compact)
    params = orig + legacy + ext
    assert 80 <= len(params) <= 160, f"{slug}: {len(params)} params"
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), f"{slug}: duplicate ids"
    for p in params:
        assert len(p["id"]) <= 32 and "__" not in p["id"], (slug, p["id"])
        assert len(p.get("label", "")) <= 48, (slug, p["label"])
        vi = p.get("visible_if")
        if vi:
            assert vi["param"] in ids, (slug, p["id"], vi)
    # shader
    if core_code is not None:
        core = SHARED.rstrip() + "\n" + core_code.strip() + "\n"
        for extra in ("pass2.frag", "pass3.frag"):
            f = folder / extra
            if f.exists():
                f.unlink()
        manifest["passes"] = [{"shader": "pass1.frag"}]
    else:
        text = (folder / "pass1.frag").read_text()
        if MARK in text:
            core = text.split(MARK)[0].rstrip() + "\n"
        else:
            core = text
            for old, new in renames.items():
                core = re.sub(rf"\b{old}\b", new, core)
            for pat, rep in patches:
                if pat.startswith(r"\b"):
                    core = re.sub(pat, rep, core)
                else:
                    assert pat in core, (slug, pat)
                    core = core.replace(pat, rep)
            assert "vec4 aurea_main(vec2 uv)" in core, slug
            core = core.replace("vec4 aurea_main(vec2 uv)",
                                "vec4 cx_v3_core(vec2 uv)", 1)
    wrap = WRAP.replace("//__HOOK__", hook.strip())
    shader = core + "\n" + MARK + f"\n#define V3_EXTRA {1 if full else 0}\n#define V3_COMPACT {1 if compact else 0}\n" + wrap.strip() + "\n"
    for p in params:
        assert re.search(rf"\b{re.escape(p['id'])}\b", shader), \
            f"{slug}: param {p['id']} unused in shader"
    presets = build_presets(slug, manifest, params, renames, first_run)
    assert len(presets) == 14, (slug, len(presets))
    seen = set()
    by_id = {p["id"]: p for p in params}
    for pr in presets:
        assert pr["set"], (slug, pr["name"])
        key = json.dumps(pr["set"], sort_keys=True)
        assert key not in seen, (slug, pr["name"], "duplicate preset")
        seen.add(key)
        for k, v in pr["set"].items():
            assert k in by_id, (slug, pr["name"], k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= v <= p["max"], (slug, pr["name"], k, v)
            elif p["type"] == "enum":
                assert 0 <= v < len(p["options"]), (slug, pr["name"], k, v)
    manifest["version"] = "3.0.0"
    manifest["params"] = [strip_meta(p) for p in params]
    manifest["presets"] = presets
    (folder / "plugin.json").write_text(json.dumps(manifest, indent=1) + "\n")
    (folder / "pass1.frag").write_text(shader)
    mapping = {
        "pluginId": manifest["id"],
        "aeMatchName": ae_name,
        "aeMatchNameVerified": False,
        "originalName": manifest["name"]["en"],
        "notes": notes + " Param matchNames unverified (null); defaults/ranges "
                 "documented only where noted, otherwise promo-preserving.",
        "params": [{
            "id": p["id"],
            "aeMatchName": None,
            "aeLabel": re.sub(r"^Generator \d+: ", "", p["label"]) if p.get("_orig") else None,
            "unit": p.get("_unit", ""),
            "scale": 1,
            "original": bool(p.get("_orig")),
        } for p in params],
    }
    print(f"{rel}: {len(params)} params ({len(orig)} original, {len(legacy)} legacy, "
          f"{len(ext)} ext{' full' if full else ''}), 14 presets")
    return mapping

def main():
    mappings = [build_one(e) for e in PLUGINS]
    out = ROOT / "docs" / "aep" / "continuum_g4.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(mappings, indent=1) + "\n")
    print(f"mapping: {out} ({len(mappings)} plugins)")

if __name__ == "__main__":
    main()
