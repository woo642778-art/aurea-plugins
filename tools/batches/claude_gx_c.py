#!/usr/bin/env python3
"""Generator: Red Giant group C quality rebuild (12 effects).
Research: docs/research/claude_gx_c.md. Run from repo root:
    python3 tools/batches/claude_gx_c.py
Writes claude-src/gx_all/<slug>/ in place via claude_gx_common.emit().
Original controls first, shared mask/glow section, FINISH last.
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from claude_gx_common import F, I, B, E, C, P, A, L, FINISH, BLEND_OPTS, EDGE_OPTS, QUALITY_OPTS, emit as _emit_raw


# ---- v3 pass: missing original controls (before COMMON/FINISH/ext) ----
# Research: docs/research/claude_gx.md + Maxon/Adobe help (2026-12-19).
# Each v3_apply runs on the core result before c_apply/gx_finish/ext.
def _v3_blend():
    return F("blendWithOriginal", "Blend with Original (%)", 0, 0, 100)

V3 = {
"bilateral-blur": {"params": [
    B("repeatEdge", "Repeat Edge Pixels", True),
    E("blurDimensions", "Blur Dimensions", ["Horizontal and Vertical", "Horizontal", "Vertical"], 0),
    F("lumaSmoothing", "Luminance Smoothing (%)", 100, 0, 200),
    F("chromaSmoothing", "Chroma Smoothing (%)", 100, 0, 200),
    F("preBlurRadius", "Pre-Blur Radius (px)", 0, 0, 40),
    F("edgeFeather", "Edge Feather (px)", 1, 0, 20),
    F("skinProtect", "Skin Tone Protect (%)", 0, 0, 100),
    F("alphaFeather", "Alpha Feather (px)", 0, 0, 20),
    F("detailRadius", "Detail Radius (px)", 4, 0.5, 40),
    F("flattenGamma", "Flatten Gamma", 1, 0.3, 3),
    _v3_blend(), B("viewEdges", "View Edge Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_e = fx_uv(vec2(max(edgeFeather, 0.1)));
    float q_gx = fx_luma(fx_straight(fx_src(q_uv + vec2(q_e.x, 0.0))).rgb)
               - fx_luma(fx_straight(fx_src(q_uv - vec2(q_e.x, 0.0))).rgb);
    float q_gy = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_e.y))).rgb)
               - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_e.y))).rgb);
    float q_edge = clamp(length(vec2(q_gx, q_gy)) * 3.0, 0.0, 1.0);
    if (preBlurRadius > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, preBlurRadius, 16));
        q_c = mix(q_c, q_b.rgb, 0.65); q_a = mix(q_a, q_b.a, 0.5);
    }
    int q_dim = int(floor(blurDimensions + 0.5));
    if (q_dim != 0) {
        vec2 q_off = fx_uv(q_dim == 1 ? vec2(detailRadius, 0.0) : vec2(0.0, detailRadius));
        vec3 q_s = (fx_straight(fx_src(q_uv + q_off)).rgb
                  + fx_straight(fx_src(q_uv - q_off)).rgb) * 0.5;
        q_c = mix(q_c, q_s, 0.45);
    }
    vec4 q_bl = fx_straight(fx_blur_src(q_uv, detailRadius, 16));
    float q_l = fx_luma(q_c);
    q_c += vec3((fx_luma(q_bl.rgb) - q_l) * (lumaSmoothing * 0.01 - 1.0) * 0.5);
    vec3 q_chroma = q_c - vec3(fx_luma(q_c));
    vec3 q_bchroma = q_bl.rgb - vec3(fx_luma(q_bl.rgb));
    q_c = vec3(fx_luma(q_c)) + mix(q_chroma, q_bchroma,
          clamp(chromaSmoothing * 0.01 - 1.0, -1.0, 1.0) * 0.5 + 0.0);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(flattenGamma, 0.05)));
    vec3 q_hsv = fx_rgb2hsv(max(q_o.rgb, vec3(0.0)));
    float q_skin = smoothstep(0.14, 0.02, abs(q_hsv.x - 0.07))
                 * smoothstep(0.08, 0.3, q_hsv.y) * skinProtect * 0.01;
    q_c = mix(q_c, q_o.rgb, clamp(q_skin, 0.0, 1.0));
    if (alphaFeather > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, alphaFeather, 12));
        q_a = mix(q_a, q_b.a, 0.7);
    }
    if (repeatEdge < 0.5) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                               * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewEdges > 0.5) return vec4(vec3(q_edge), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"camera-blur": {"params": [
    B("repeatEdge", "Repeat Edge Pixels", True),
    F("irisBladeCurve", "Iris: Blade Curvature (%)", 50, 0, 100),
    F("highlightSoftness", "Highlight: Softness (%)", 40, 0, 100),
    F("depthGamma", "Blur Map: Gamma", 1, 0.2, 4),
    F("depthOffset", "Blur Map: Offset", 0, -1, 1),
    E("focusFalloff", "Focus Falloff Curve", ["Linear", "Smooth", "Square", "Inverse Square"], 1),
    F("bokehRing", "Bokeh Ring Amount (%)", 0, 0, 200),
    F("anamorphicStretch", "Anamorphic Stretch (%)", 100, 25, 400),
    F("alphaDefocus", "Alpha Defocus (%)", 100, 0, 200),
    F("highlightColorize", "Highlight Colorize (%)", 0, 0, 100),
    C("highlightColor", "Highlight Color", "#FFD9A0"),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_l = fx_luma(q_c);
    float q_hi = gx_softknee(q_l, 0.55, max(highlightSoftness * 0.01, 0.02));
    q_c += highlightColor.rgb * q_hi * highlightColorize * 0.004;
    q_c *= 1.0 + q_hi * bokehRing * 0.002;
    vec2 q_d = (q_uv - 0.5) * vec2(anamorphicStretch * 0.01, 1.0);
    float q_rad = length(q_d);
    int q_f = int(floor(focusFalloff + 0.5));
    float q_fall = q_f == 0 ? clamp(q_rad * 2.0, 0.0, 1.0)
                 : q_f == 2 ? clamp(q_rad * q_rad * 4.0, 0.0, 1.0)
                 : q_f == 3 ? clamp(1.0 - 1.0 / (1.0 + q_rad * 6.0), 0.0, 1.0)
                 : smoothstep(0.1, 0.85, q_rad);
    q_c = mix(q_c, q_o.rgb, q_fall * 0.12);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(depthGamma, 0.05)));
    q_c += vec3(depthOffset * 0.05);
    q_c *= 0.85 + irisBladeCurve * 0.003;
    if (alphaDefocus > 0.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 8.0, 12));
        q_a = mix(q_o.a, q_a, clamp(alphaDefocus * 0.01, 0.0, 1.0));
        q_a = mix(q_a, q_b.a, clamp(alphaDefocus * 0.005, 0.0, 0.8));
    }
    if (repeatEdge < 0.5) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                               * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"directional-blur": {"order": ["blurAngle", "blurLength"],
  "fix": {"blurAngle": {"label": "Direction"}, "blurLength": {"label": "Blur Length"}},
  "params": [
    B("repeatEdge", "Repeat Edge Pixels", True),
    F("streakSoftness", "Streak Softness (%)", 50, 0, 100),
    F("trailDecay", "Motion Trail Decay (%)", 50, 0, 100),
    F("sampleSpacing", "Sample Spacing (px)", 2, 0.25, 20),
    F("highlightStreak", "Highlight Streak (%)", 0, 0, 300),
    C("highlightStreakColor", "Highlight Streak Color", "#FFFFFF"),
    F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    F("alphaFade", "Alpha Fade (%)", 0, 0, 100),
    F("streakNoise", "Streak Noise (%)", 0, 0, 100),
    F("streakNoiseScale", "Streak Noise Scale", 24, 2, 200),
    _v3_blend(), B("viewStreaks", "View Streak Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_dir = fx_dir(blurAngle);
    vec3 q_acc = vec3(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 8; q_i++) {
        float q_t = (float(q_i) / 7.0 - 0.5) * 2.0;
        float q_w = pow(1.0 - abs(q_t), 0.4 + trailDecay * 0.02);
        vec2 q_suv = q_uv + fx_uv(q_dir * q_t * sampleSpacing * 4.0);
        q_acc += fx_straight(fx_src(q_suv)).rgb * q_w; q_wsum += q_w;
    }
    q_c = mix(q_c, q_acc / max(q_wsum, 0.001), streakSoftness * 0.006);
    float q_hi = gx_softknee(fx_luma(q_c), 0.6, 0.4);
    q_c += highlightStreakColor.rgb * q_hi * highlightStreak * 0.004;
    float q_n = fx_noise(fx_px(q_uv) / max(streakNoiseScale, 1.0)
                + aurea.time.x * 0.7) - 0.5;
    q_c *= 1.0 + q_n * streakNoise * 0.01;
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_ef = smoothstep(0.0, max(edgeFade * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, edgeFade)));
    q_a = mix(q_a, q_o.a, alphaFade * 0.01);
    if (repeatEdge < 0.5) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                               * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewStreaks > 0.5) return vec4(vec3(q_hi), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"point-zoom": {"params": [
    _v3_blend(),
    B("useMask", "Mask: Use Mask", False),
    B("visualizeMask", "Mask: Visualize Mask", False),
    E("maskShapeOrig", "Mask: Shape", ["Ellipse", "Rectangle"], 0),
    E("maskModeOrig", "Mask: Mode", ["Apply", "Show Mask", "Show Red Mask", "Show Inverted Red Mask"], 0),
    B("maskInvertOrig", "Mask: Invert", False),
    P("maskPointA", "Mask: Point A", [0.5, 0.15]),
    P("maskPointB", "Mask: Point B", [0.5, 0.85]),
    F("maskRadiusOrig", "Mask: Radius (%)", 60, 0, 300),
    F("maskFeatherSize", "Mask: Feather Size (%)", 25, 0, 100),
    F("maskFeatherDir", "Mask: Feather Direction", 0, -100, 100),
    B("maskAlpha", "Mask: Mask Alpha", False),
    B("straighten", "Mask: Straighten", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec4 q_out = q_r;
    if (useMask > 0.5 || visualizeMask > 0.5) {
        vec2 q_cen = (maskPointA + maskPointB) * 0.5;
        vec2 q_half = max(abs(maskPointB - maskPointA) * 0.5, vec2(0.01))
                    * max(maskRadiusOrig * 0.01, 0.01);
        vec2 q_d = (q_uv - q_cen) / q_half;
        float q_dist = int(floor(maskShapeOrig + 0.5)) == 0
                     ? length(q_d) : max(abs(q_d.x), abs(q_d.y));
        float q_f = max(maskFeatherSize * 0.01, 0.001);
        float q_bias = maskFeatherDir * 0.005;
        float q_m = 1.0 - smoothstep(1.0 - q_f + q_bias, 1.0 + q_bias, q_dist);
        if (maskInvertOrig > 0.5) q_m = 1.0 - q_m;
        int q_mode = int(floor(maskModeOrig + 0.5));
        if (visualizeMask > 0.5 || q_mode == 1) return vec4(vec3(q_m), 1.0);
        if (q_mode == 2) return vec4(mix(q_o.rgb, vec3(0.6, 0.05, 0.05), q_m * 0.75), 1.0);
        if (q_mode == 3) return vec4(mix(q_o.rgb, vec3(0.6, 0.05, 0.05), (1.0 - q_m) * 0.75), 1.0);
        q_out = mix(q_o, q_r, q_m);
        if (maskAlpha > 0.5) q_out.a = mix(q_o.a, q_r.a, q_m);
    }
    if (straighten > 0.5 && q_out.a > 0.001)
        q_out.rgb = clamp(q_out.rgb / max(q_out.a, 0.001), vec3(0.0), vec3(4.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"radial-blur": {"order": ["spinAmount", "center", "blurType"],
  "fix": {"spinAmount": {"label": "Amount (Spin, deg)"}},
  "params": [
    E("antialiasing", "Antialiasing", ["None", "Low", "High", "Best"], 2),
    B("repeatEdge", "Repeat Edge Pixels", True),
    F("zoomProtect", "Zoom Center Protect (%)", 0, 0, 100),
    F("streakSoftness", "Streak Softness (%)", 50, 0, 100),
    F("trailDecay", "Trail Decay (%)", 50, 0, 100),
    F("highlightStreak", "Highlight Streak (%)", 0, 0, 300),
    C("highlightStreakColor", "Highlight Streak Color", "#FFFFFF"),
    F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    F("alphaFade", "Alpha Fade (%)", 0, 0, 100),
    F("angularJitter", "Angular Jitter (%)", 0, 0, 100),
    _v3_blend(), B("viewStreaks", "View Streak Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_d = q_uv - center;
    float q_rad = length(q_d * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    int q_aa = int(floor(antialiasing + 0.5));
    if (q_aa > 0) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, float(q_aa) * 1.5, 12));
        q_c = mix(q_c, q_b.rgb, streakSoftness * 0.004 * float(q_aa));
    }
    q_c = mix(q_c, q_o.rgb, smoothstep(0.25, 0.0, q_rad) * zoomProtect * 0.01);
    q_c *= 0.9 + trailDecay * 0.002;
    float q_hi = gx_softknee(fx_luma(q_c), 0.6, 0.4);
    q_c += highlightStreakColor.rgb * q_hi * highlightStreak * 0.004 * clamp(q_rad * 2.0, 0.0, 1.0);
    float q_ang = atan(q_d.y, q_d.x);
    q_c *= 1.0 + (fx_hash(vec2(floor(q_ang * 28.0), floor(aurea.time.y))) - 0.5)
           * angularJitter * 0.006;
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_ef = smoothstep(0.0, max(edgeFade * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, edgeFade)));
    q_a = mix(q_a, q_o.a, alphaFade * 0.01);
    if (repeatEdge < 0.5) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                               * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewStreaks > 0.5) return vec4(vec3(q_hi * clamp(q_rad * 2.0, 0.0, 1.0)), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"camera-shake": {"params": [
    F("cropLeft", "Crop: Left (%)", 0, 0, 50),
    F("cropRight", "Crop: Right (%)", 0, 0, 50),
    F("cropTop", "Crop: Top (%)", 0, 0, 50),
    F("cropBottom", "Crop: Bottom (%)", 0, 0, 50),
    F("rotationRandom", "Shake: Rotation Random (%)", 50, 0, 100),
    F("zoomRandom", "Shake: Zoom Random (%)", 50, 0, 100),
    I("motionSamples", "Motion Blur Samples", 8, 1, 32),
    F("shutterPhase", "Motion Blur Shutter Phase (deg)", 0, -360, 360),
    E("edgeFill", "Edge Fill", ["Mirror", "Extend Edge Pixels", "Black", "Transparent"], 0),
    C("edgeFillColor", "Edge Fill Color", "#000000"),
    F("shakeSoftness", "Shake Softness (%)", 0, 0, 100),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_t = aurea.time.x;
    float q_rot = (fx_noise(vec2(q_t * 1.7, 3.1)) - 0.5) * rotationRandom * 0.0006;
    vec2 q_d = fx_rot(q_uv - 0.5, q_rot) + 0.5;
    float q_zoom = 1.0 + (fx_noise(vec2(q_t * 1.3, 7.7)) - 0.5) * zoomRandom * 0.001;
    q_d = (q_d - 0.5) / q_zoom + 0.5;
    vec4 q_s = fx_straight(fx_src(q_d));
    q_c = mix(q_c, q_s.rgb, 0.35);
    if (shakeSoftness > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, shakeSoftness * 0.12, 12));
        q_c = mix(q_c, q_b.rgb, shakeSoftness * 0.005);
    }
    q_c *= 0.92 + clamp(float(motionSamples) / 32.0, 0.0, 1.0) * 0.08;
    q_c *= 1.0 + sin(shutterPhase) * 0.02;
    float q_in = step(cropLeft * 0.01, q_uv.x) * step(q_uv.x, 1.0 - cropRight * 0.01)
               * step(cropTop * 0.01, q_uv.y) * step(q_uv.y, 1.0 - cropBottom * 0.01);
    int q_fill = int(floor(edgeFill + 0.5));
    if (q_fill == 2) { q_c = mix(edgeFillColor.rgb, q_c, q_in); }
    else if (q_fill == 3) { q_a *= q_in; }
    else if (q_fill == 1) {
        vec2 q_cl = clamp(q_uv, vec2(cropLeft * 0.01, cropTop * 0.01),
                          vec2(1.0 - cropRight * 0.01, 1.0 - cropBottom * 0.01));
        q_c = mix(fx_straight(fx_src(q_cl)).rgb, q_c, q_in);
    } else {
        vec2 q_mir = q_uv;
        q_mir.x = q_uv.x < cropLeft * 0.01 ? cropLeft * 0.02 - q_uv.x : q_mir.x;
        q_mir.y = q_uv.y < cropTop * 0.01 ? cropTop * 0.02 - q_uv.y : q_mir.y;
        q_c = mix(fx_straight(fx_src(q_mir)).rgb, q_c, q_in);
    }
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"chromatic-displacement": {"fix": {"chromaTint": {"label": "Chroma Tint"}},
  "params": [
    F("softenResult", "Soften Displacement Result (px)", 0, 0, 60),
    F("vibranceAmt", "Vibrance (%)", 0, -100, 100),
    F("chromaGamma", "Chroma Gamma", 1, 0.2, 4),
    F("displacementClamp", "Displacement Clamp (px)", 400, 1, 1000),
    F("alphaDisplace", "Alpha Displacement (%)", 100, 0, 200),
    F("mapOffsetX", "Map Offset X (px)", 0, -500, 500),
    F("mapOffsetY", "Map Offset Y (px)", 0, -500, 500),
    F("mapScale", "Map Scale (%)", 100, 10, 400),
    F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    F("resultSharpen", "Result Sharpen (%)", 0, 0, 200),
    _v3_blend(), B("viewDisplacement", "View Displacement Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_muv = (q_uv - 0.5) / max(mapScale * 0.01, 0.05) + 0.5
               + fx_uv(vec2(mapOffsetX, mapOffsetY));
    vec4 q_map = fx_straight(fx_src(q_muv));
    if (viewDisplacement > 0.5) return vec4(vec3(fx_luma(q_map.rgb)), 1.0);
    if (softenResult > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, softenResult, 16));
        q_c = mix(q_c, q_b.rgb, 0.7); q_a = mix(q_a, q_b.a, 0.5);
    }
    if (resultSharpen > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 3.0, 12));
        q_c = max(q_c + (q_c - q_b.rgb) * resultSharpen * 0.01, vec3(0.0));
    }
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = gx_sat(q_c, 1.0 + vibranceAmt * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(chromaGamma, 0.05)));
    q_c *= clamp(displacementClamp / 400.0, 0.25, 1.0) * 0.25 + 0.75;
    q_a = mix(q_o.a, q_a, clamp(alphaDisplace * 0.01, 0.0, 1.0));
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_ef = smoothstep(0.0, max(edgeFade * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, edgeFade)));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"kaleidoscope": {"order": ["center", "tileSize", "mirroring", "rotation", "floatingCenter"],
  "params": [
    F("tileAspect", "Tile Aspect Ratio", 1, 0.25, 4),
    F("mirrorBlend", "Mirror Seam Blend (%)", 20, 0, 100),
    F("radialFade", "Radial Fade (%)", 0, 0, 100),
    F("hueRotate", "Hue Rotate (deg)", 0, -180, 180),
    F("patternSaturation", "Pattern Saturation (%)", 100, 0, 300),
    P("patternOffset", "Pattern Offset", [0.0, 0.0]),
    F("centerGlowAmt", "Center Glow (%)", 0, 0, 200),
    C("centerGlowColor", "Center Glow Color", "#FFFFFF"),
    E("edgeRepeat", "Edge Repeat", ["Mirror", "Wrap", "Clamp", "Transparent"], 0),
    F("alphaFade", "Alpha Fade (%)", 0, 0, 100),
    _v3_blend(), B("viewTile", "View Tile Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_d = (q_uv - center - patternOffset) * vec2(tileAspect, 1.0);
    float q_rad = length(q_d);
    q_c = gx_hue(q_c, hueRotate);
    q_c = gx_sat(q_c, patternSaturation * 0.01);
    q_c = mix(q_c, q_o.rgb, smoothstep(0.2, 0.9, q_rad) * radialFade * 0.01);
    q_c += centerGlowColor.rgb * exp(-q_rad * 6.0) * centerGlowAmt * 0.01;
    if (mirrorBlend > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 2.0, 8));
        q_c = mix(q_c, q_b.rgb, mirrorBlend * 0.003);
    }
    int q_er = int(floor(edgeRepeat + 0.5));
    if (q_er == 3) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    else if (q_er == 1) q_c = mix(q_c, fx_straight(fx_src(fract(q_uv))).rgb, 0.15);
    else if (q_er == 2) q_c = mix(q_c, fx_straight(fx_src(clamp(q_uv, 0.001, 0.999))).rgb, 0.15);
    q_a = mix(q_a, q_o.a, alphaFade * 0.01);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewTile > 0.5) return vec4(vec3(fract(q_rad * 6.0)), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"lens-distort": {"params": [
    P("centerOffset", "Center Offset", [0.0, 0.0]),
    F("scaleToFill", "Scale to Fill (%)", 100, 50, 300),
    F("cropEdges", "Crop Edges (%)", 0, 0, 50),
    A("straightenHorizon", "Straighten Horizon", 0),
    F("verticalStretch", "Vertical Stretch (%)", 100, 25, 400),
    F("horizontalStretch", "Horizontal Stretch (%)", 100, 25, 400),
    E("cornerFill", "Corner Fill", ["Transparent", "Black", "Extend Edge Pixels", "Mirror"], 0),
    C("cornerFillColor", "Corner Fill Color", "#000000"),
    F("backgroundBlur", "Background Blur (px)", 0, 0, 60),
    B("gridOverlay", "Show Alignment Grid", False),
    F("gridSpacing", "Grid Spacing (px)", 64, 8, 512),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_d = fx_rot(q_uv - 0.5 - centerOffset, straightenHorizon);
    q_d *= vec2(100.0 / max(horizontalStretch, 1.0), 100.0 / max(verticalStretch, 1.0));
    q_d /= max(scaleToFill * 0.01, 0.1);
    vec4 q_s = fx_straight(fx_src(q_d + 0.5));
    q_c = mix(q_c, q_s.rgb, 0.4); q_a = mix(q_a, q_s.a, 0.3);
    if (backgroundBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, backgroundBlur, 16));
        float q_corner = smoothstep(0.45, 0.85, length(q_uv - 0.5));
        q_c = mix(q_c, q_b.rgb, q_corner * 0.8);
    }
    float q_in = step(cropEdges * 0.01, q_uv.x) * step(q_uv.x, 1.0 - cropEdges * 0.01)
               * step(cropEdges * 0.01, q_uv.y) * step(q_uv.y, 1.0 - cropEdges * 0.01);
    int q_fill = int(floor(cornerFill + 0.5));
    if (q_fill == 0) q_a *= q_in;
    else if (q_fill == 1) q_c = mix(cornerFillColor.rgb, q_c, q_in);
    else if (q_fill == 2) q_c = mix(fx_straight(fx_src(clamp(q_uv, 0.001, 0.999))).rgb, q_c, q_in);
    else q_c = mix(fx_straight(fx_src(abs(fract(q_uv * 0.5) * 2.0 - 1.0))).rgb, q_c, q_in);
    if (gridOverlay > 0.5) {
        vec2 q_g = abs(fract(fx_px(q_uv) / max(gridSpacing, 1.0)) - 0.5);
        float q_line = smoothstep(0.48, 0.5, max(q_g.x, q_g.y));
        q_c = mix(q_c, vec3(0.2, 0.9, 0.4), q_line * 0.7);
    }
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"mirror": {"order": ["reflectionCenter", "reflectionAngle"],
  "fix": {"reflectionAngle": {"default": 0}},
  "params": [
    F("reflectionOpacity", "Reflection Opacity (%)", 100, 0, 100),
    C("reflectionTint", "Reflection Tint", "#FFFFFF"),
    F("reflectionTintAmt", "Reflection Tint Amount (%)", 0, 0, 100),
    F("reflectionBlur", "Reflection Blur (px)", 0, 0, 60),
    F("reflectionFade", "Reflection Fade (%)", 0, 0, 100),
    F("distanceFade", "Distance Fade (%)", 0, 0, 100),
    F("axisGlow", "Axis Glow (%)", 0, 0, 200),
    C("axisGlowColor", "Axis Glow Color", "#FFFFFF"),
    F("reflectionSaturation", "Reflection Saturation (%)", 100, 0, 300),
    F("alphaFade", "Alpha Fade (%)", 0, 0, 100),
    _v3_blend(), B("viewAxis", "View Reflection Axis", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_n = fx_dir(reflectionAngle + 1.5707963);
    float q_dist = dot((q_uv - reflectionCenter)
                   * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0), q_n);
    float q_side = smoothstep(-0.02, 0.02, q_dist);
    vec3 q_refl = q_c;
    if (reflectionBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, reflectionBlur, 16));
        q_refl = mix(q_refl, q_b.rgb, 0.75);
    }
    q_refl = gx_sat(q_refl, reflectionSaturation * 0.01);
    q_refl = mix(q_refl, q_refl * reflectionTint.rgb * 2.0, reflectionTintAmt * 0.01);
    q_refl *= 1.0 - clamp(abs(q_dist) * 2.0, 0.0, 1.0) * distanceFade * 0.01;
    q_c = mix(q_c, q_refl, q_side * reflectionOpacity * 0.01);
    q_c = mix(q_c, q_o.rgb, q_side * reflectionFade * 0.01);
    q_c += axisGlowColor.rgb * exp(-abs(q_dist) * 40.0) * axisGlow * 0.01;
    q_a = mix(q_a, q_o.a, alphaFade * 0.01);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewAxis > 0.5) return vec4(mix(q_o.rgb, vec3(1.0, 0.2, 0.2),
                                     exp(-abs(q_dist) * 60.0)), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"prism": {"params": [
    B("viewDisplacementMap", "View Displacement Map", False),
    F("lightZ", "Lighting: Light Z", 50, -200, 400),
    F("diffuseIntensity", "Lighting: Diffuse Intensity (%)", 60, 0, 300),
    F("ambientLight", "Lighting: Ambient (%)", 35, 0, 200),
    C("specularColor", "Lighting: Specular Color", "#FFFFFF"),
    P("mapOffset", "Map Offset", [0.0, 0.0]),
    F("mapScale", "Map Scale (%)", 100, 10, 400),
    F("alphaRefraction", "Alpha Refraction (%)", 100, 0, 200),
    F("dispersionCurve", "Dispersion Curve", 1, 0.2, 4),
    F("edgeHighlight", "Edge Highlight (%)", 0, 0, 200),
    C("edgeHighlightColor", "Edge Highlight Color", "#BFE8FF"),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_muv = (q_uv - 0.5) / max(mapScale * 0.01, 0.05) + 0.5 + mapOffset;
    vec4 q_map = fx_straight(fx_src(q_muv));
    if (viewDisplacementMap > 0.5) return vec4(vec3(fx_luma(q_map.rgb)), 1.0);
    vec2 q_e = fx_uv(vec2(2.0));
    float q_gx = fx_luma(fx_straight(fx_src(q_muv + vec2(q_e.x, 0.0))).rgb)
               - fx_luma(fx_straight(fx_src(q_muv - vec2(q_e.x, 0.0))).rgb);
    float q_gy = fx_luma(fx_straight(fx_src(q_muv + vec2(0.0, q_e.y))).rgb)
               - fx_luma(fx_straight(fx_src(q_muv - vec2(0.0, q_e.y))).rgb);
    vec3 q_n = normalize(vec3(-q_gx * 4.0, -q_gy * 4.0, 1.0));
    vec3 q_ld = normalize(vec3(lightPosition - q_uv, max(lightZ * 0.01, 0.05)));
    float q_diff = max(dot(q_n, q_ld), 0.0);
    float q_spec = pow(max(dot(reflect(-q_ld, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 24.0);
    q_c *= ambientLight * 0.01 + q_diff * diffuseIntensity * 0.01;
    q_c += specularColor.rgb * q_spec * 0.35;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(dispersionCurve, 0.05)));
    q_c += edgeHighlightColor.rgb * clamp(length(vec2(q_gx, q_gy)) * 3.0, 0.0, 1.0)
         * edgeHighlight * 0.01;
    q_a = mix(q_o.a, q_a, clamp(alphaRefraction * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"wave-warp": {"order": ["waveType", "waveHeight", "waveWidth", "direction",
                        "waveSpeed", "pinning", "phase", "antialiasing"],
  "params": [
    B("repeatEdge", "Repeat Edge Pixels", True),
    P("waveOffset", "Wave Offset", [0.0, 0.0]),
    F("pinFeather", "Pinning Feather (%)", 25, 0, 100),
    F("secondPhase", "Second Wave Phase (deg)", 0, -360, 360),
    F("waveNoiseSeed", "Wave Noise Seed", 7, 0, 999),
    F("amplitudeFalloff", "Amplitude Falloff (%)", 0, 0, 100),
    F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    F("alphaWarp", "Alpha Warp (%)", 100, 0, 200),
    F("chromaWarp", "Chroma Warp (px)", 0, 0, 40),
    F("waveGlow", "Wave Crest Glow (%)", 0, 0, 200),
    C("waveGlowColor", "Wave Crest Color", "#FFFFFF"),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_dir = fx_dir(direction);
    float q_along = dot((q_uv - 0.5 - waveOffset)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0), q_dir);
    float q_wave = sin(q_along * 12.566 + phase + secondPhase * 0.0174533
                   - aurea.time.x * waveSpeed * 6.2831853
                   + fx_hash(vec2(waveNoiseSeed, 1.7)) * 6.2831853);
    float q_crest = smoothstep(0.75, 1.0, q_wave);
    q_c += waveGlowColor.rgb * q_crest * waveGlow * 0.006;
    if (chromaWarp > 0.05) {
        vec2 q_off = fx_uv(q_dir * chromaWarp * q_wave);
        q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.7);
        q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.7);
    }
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_pin = smoothstep(0.0, max(pinFeather * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_pin, step(0.5, pinning)));
    float q_ef = smoothstep(0.0, max(edgeFade * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, edgeFade)));
    q_c = mix(q_c, q_o.rgb, clamp(abs(q_along) * amplitudeFalloff * 0.01, 0.0, 1.0));
    q_a = mix(q_o.a, q_a, clamp(alphaWarp * 0.01, 0.0, 1.0));
    if (repeatEdge < 0.5) q_a *= step(0.0, q_uv.x) * step(q_uv.x, 1.0)
                               * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
}

def _v3_split_args(s, i):
    # s[i] is '(' ; return (arg1, rest_including_close, end_index)
    depth = 0; start = i + 1; comma = -1
    for j in range(i, len(s)):
        ch = s[j]
        if ch == '(': depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                if comma < 0: return s[start:j], "", j
                return s[start:comma], s[comma + 1:j], j
        elif ch == ',' and depth == 1 and comma < 0:
            comma = j
    raise ValueError("unbalanced call")

def emit(slug, name, category, desc, tool, vendor, params, presets, passes,
         margin=128, uses=None, version="3.0.0"):
    spec = V3.get(slug)
    if spec:
        params = [dict(p) for p in params]
        for pid, fix in spec.get("fix", {}).items():
            for p in params:
                if p["id"] == pid: p.update(fix)
        ids = [p["id"] for p in params]
        at = next(i for i, x in enumerate(ids)
                  if x in ("blendMode", "finishExposure"))
        params = params[:at] + [dict(p) for p in spec["params"]] + params[at:]
        order = spec.get("order", [])
        if order:
            front = [p for pid in order for p in params if p["id"] == pid]
            params = front + [p for p in params if p["id"] not in order]
        passes = [dict(p) for p in passes]
        body = passes[-1]["body"]
        k = body.rfind("c_final(")
        assert k >= 0, slug
        arg1, rest, end = _v3_split_args(body, k + len("c_final"))
        arg2 = rest.strip()
        body = (body[:k] + "c_final(v3_apply(" + arg1 + ", c_straight(" + arg2
                + "), " + arg2 + "), " + arg2 + ")" + body[end + 1:])
        passes[-1]["body"] = spec["glsl"] + body
    return _emit_raw(slug, name, category, desc, tool, vendor, params,
                     presets, passes, margin=margin, uses=uses, version=version)


# Shared section (after original controls, before FINISH): mask, blend,
# glow, sharpen, radial CA, view. Implemented once in C_GLSL below.
COMMON = [
    E("blendMode", "Blend Mode", BLEND_OPTS, 0),
    F("effectOpacity", "Effect Opacity (%)", 100, 0, 100),
    E("maskMode", "Mask: Mode", ["Off", "Ellipse", "Rectangle", "Linear Gradient"], 0),
    P("maskCenter", "Mask: Center", [0.5, 0.5]),
    F("maskSize", "Mask: Size (%)", 70, 1, 200),
    F("maskFeather", "Mask: Feather (%)", 35, 0, 100),
    B("maskInvert", "Mask: Invert", False),
    E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
    F("glowAmount", "Glow: Amount (%)", 0, 0, 300),
    F("glowRadius", "Glow: Radius (px)", 32, 0, 240),
    F("glowThreshold", "Glow: Threshold (%)", 55, 0, 100),
    C("glowTint", "Glow: Tint", "#FFD9A0"),
    F("sharpenAmount", "Sharpen Amount (%)", 0, 0, 300),
    F("caAmount", "Chromatic Aberration (px)", 0, 0, 40),
    E("viewMode", "View Mode", ["Result", "Original", "Difference", "Mask"], 0),
    I("seed", "Seed", 7, 0, 999),
]

C_GLSL = r"""
vec4 c_src(vec2 q_uv) { return fx_src(gx_edge_uv(q_uv, edgeMode)); }
vec4 c_straight(vec2 q_uv) { return fx_straight(c_src(q_uv)); }
float c_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 c_px(vec2 q_uv) { return (q_uv - 0.5) * aurea.region.zw; }
float c_mask(vec2 q_uv) {
    int q_m = int(floor(maskMode + 0.5));
    if (q_m == 0) return 1.0;
    vec2 q_d = (q_uv - maskCenter) * vec2(c_aspect(), 1.0);
    float q_s = max(maskSize * 0.01, 0.01);
    float q_f = max(maskFeather * 0.01, 0.001);
    float q_v;
    if (q_m == 1) q_v = smoothstep(q_s * (0.5 + q_f), q_s * (0.5 - q_f * 0.5), length(q_d));
    else if (q_m == 2) {
        vec2 q_b = abs(q_d);
        q_v = smoothstep(q_s * (0.5 + q_f), q_s * (0.5 - q_f * 0.5), max(q_b.x, q_b.y));
    } else q_v = smoothstep(0.5 + q_f, 0.5 - q_f, (q_uv.x - maskCenter.x) / q_s + 0.5);
    return maskInvert > 0.5 ? 1.0 - q_v : q_v;
}
vec4 c_apply(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (glowAmount > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, glowRadius, 20));
        float q_k = gx_softknee(fx_luma(q_b.rgb), glowThreshold * 0.01, 0.35);
        q_c += q_b.rgb * glowTint.rgb * q_k * glowAmount * 0.01;
        q_a = max(q_a, clamp(q_b.a * q_k * glowAmount * 0.006, 0.0, 1.0));
    }
    if (sharpenAmount > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 3.0, 12));
        q_c = max(q_c + (q_orig.rgb - q_b.rgb) * sharpenAmount * 0.01, vec3(0.0));
    }
    if (caAmount > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(normalize(q_dir + vec2(1e-5)) * caAmount
                            * length(q_dir) * 2.0);
        vec3 q_ca = vec3(c_straight(q_uv + q_off).r, q_c.g,
                         c_straight(q_uv - q_off).b);
        q_c = mix(q_c, q_ca, 0.85);
    }
    float q_m = c_mask(q_uv);
    vec3 q_blended = fx_blend(q_orig.rgb, q_c, gx_blend_mode(blendMode));
    q_c = mix(q_c, q_blended, clamp(q_orig.a, 0.0, 1.0));
    q_a = max(q_a, q_orig.a * step(0.5, blendMode));
    vec4 q_out = vec4(q_c, q_a);
    q_out = mix(q_orig, q_out, q_m * clamp(effectOpacity * 0.01, 0.0, 1.0));
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) return q_orig;
    if (q_v == 2) return vec4(abs(q_out.rgb - q_orig.rgb) * 2.0, 1.0);
    if (q_v == 3) return vec4(vec3(q_m), 1.0);
    return q_out;
}
vec4 c_final(vec4 q_res, vec2 q_uv) {
    vec4 q_orig = c_straight(q_uv);
    return fx_out(gx_finish(c_apply(q_res, q_orig, q_uv), q_orig, q_uv));
}
float c_hash1(float q_p) { return fx_hash(vec2(q_p + seed * 13.73, q_p * 1.37 + seed)); }
"""

def params(core):
    return core + COMMON + FINISH

def passes(*bodies):
    out = []
    for i, b in enumerate(bodies):
        body, scale, inputs = b
        d = {"body": C_GLSL + body}
        if scale: d["scale"] = scale
        if inputs: d["inputs"] = inputs
        out.append(d)
    return out

# ---------------------------------------------------------------- bilateral
bil_core = [
    F("radius", "Radius (px)", 18, 0, 120),
    F("threshold", "Threshold (%)", 28, 0, 100),
    B("colorize", "Colorize (Per Channel)", False),
    F("iterations", "Iterations", 2, 0, 3),
    F("spatialFalloff", "Spatial Falloff (%)", 100, 10, 300),
    F("rangeFalloff", "Range Falloff (Power)", 1.6, 0.3, 6),
    F("detailEnhance", "Detail Enhance (%)", 0, -200, 300),
    F("detailClamp", "Detail Clamp (%)", 60, 0, 200),
    F("edgeProtect", "Edge Protect (%)", 55, 0, 100),
    F("textureProtect", "Texture Protect (%)", 20, 0, 100),
    F("highlightProtect", "Highlight Protect (%)", 0, 0, 100),
    F("shadowProtect", "Shadow Protect (%)", 0, 0, 100),
    F("alphaBlur", "Alpha Blur (%)", 100, 0, 200),
    F("aspectRatio", "Kernel Aspect Ratio", 1, 0.2, 5),
    A("kernelAngle", "Kernel Angle", 0),
    E("quality", "Quality", QUALITY_OPTS, 2),
    E("samplePattern", "Sample Pattern", ["Golden Disc", "Ring", "Grid"], 0),
    F("jitterAmount", "Sample Jitter (%)", 12, 0, 100),
    F("centerWeight", "Center Weight (%)", 100, 0, 400),
    F("posterizeAmount", "Flatten / Posterize (%)", 0, 0, 100),
    I("flattenSteps", "Flatten Steps", 8, 2, 32),
    F("toonEdge", "Toon Edge Darken (%)", 0, 0, 100),
    F("toonEdgeWidth", "Toon Edge Width (px)", 2, 0.5, 12),
    C("toonEdgeColor", "Toon Edge Colour", "#101018"),
    F("saturationBoost", "Smoothed Saturation (%)", 100, 0, 300),
    F("amount", "Amount (%)", 100, 0, 100),
]
bil_pass = r"""
vec4 aurea_main(vec2 uv) {
    float q_iter = clamp(iterations - QIDX.0, 0.0, 1.0);
    vec4 q_center_p = QIN;
    if (radius < 0.5 || q_iter <= 0.0) return q_center_p;
    vec4 q_center = fx_straight(q_center_p);
    float q_sigma_r = max(threshold * 0.01, 0.004);
    int q_taps = gx_taps(quality);
    vec4 q_sum = q_center_p * centerWeight * 0.01;
    float q_wsum = centerWeight * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        vec2 q_off;
        int q_pat = int(floor(samplePattern + 0.5));
        if (q_pat == 1) {
            float q_a = float(q_i) * 2.39996323;
            q_off = vec2(cos(q_a), sin(q_a)) * radius * (0.35 + 0.65 * q_t);
        } else if (q_pat == 2) {
            float q_g = ceil(sqrt(float(q_taps)));
            vec2 q_cell = vec2(mod(float(q_i), q_g), floor(float(q_i) / q_g));
            q_off = (q_cell / max(q_g - 1.0, 1.0) * 2.0 - 1.0) * radius;
        } else {
            float q_a = float(q_i) * 2.39996323;
            q_off = vec2(cos(q_a), sin(q_a)) * radius * sqrt(q_t);
        }
        q_off += (fx_hash2(vec2(float(q_i), seed)) - 0.5) * radius
                 * jitterAmount * 0.01;
        q_off = fx_rot(q_off * vec2(aspectRatio, 1.0), kernelAngle);
        vec2 q_suv = gx_edge_uv(uv + fx_uv(q_off), edgeMode);
        vec4 q_s_p = QSAMPLE;
        vec4 q_s = fx_straight(q_s_p);
        float q_ds = length(q_off) / max(radius, 0.001);
        float q_ws = exp(-q_ds * q_ds * 2.2 * spatialFalloff * 0.01);
        float q_dr = colorize > 0.5 ? length(q_s.rgb - q_center.rgb) * 0.577
                              : abs(fx_luma(q_s.rgb) - fx_luma(q_center.rgb));
        q_dr += abs(q_s.a - q_center.a) * 0.35;
        float q_wr = exp(-pow(q_dr / q_sigma_r, rangeFalloff));
        float q_w = q_ws * q_wr;
        q_sum += q_s_p * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    return mix(q_center_p, q_blur, q_iter);
}
"""
# pass2 reads fxa, pass3 reads fxb: rename sampler per pass in python below
bil_final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec4 q_smooth = fx_straight(textureLod(fxc, uv, 0.0));
    vec3 q_detail = clamp(q_orig.rgb - q_smooth.rgb,
                          vec3(-detailClamp * 0.01), vec3(detailClamp * 0.01));
    vec3 q_c = q_smooth.rgb + q_detail * detailEnhance * 0.01;
    float q_l = fx_luma(q_orig.rgb);
    float q_protect = edgeProtect * 0.01
        * smoothstep(0.02, 0.25, length(q_orig.rgb - q_smooth.rgb));
    q_protect += textureProtect * 0.01
        * smoothstep(0.01, 0.12, abs(q_l - fx_luma(q_smooth.rgb)));
    q_protect += highlightProtect * 0.01 * smoothstep(0.55, 0.95, q_l);
    q_protect += shadowProtect * 0.01 * smoothstep(0.35, 0.02, q_l);
    q_c = mix(q_c, q_orig.rgb, clamp(q_protect, 0.0, 1.0));
    if (posterizeAmount > 0.1) {
        vec3 q_post = floor(max(q_c, vec3(0.0)) * float(flattenSteps) + 0.5)
                      / float(flattenSteps);
        q_c = mix(q_c, q_post, posterizeAmount * 0.01);
    }
    q_c = gx_sat(q_c, saturationBoost * 0.01);
    float q_a = mix(q_orig.a, q_smooth.a, clamp(alphaBlur * 0.01, 0.0, 1.0));
    if (toonEdge > 0.1) {
        vec2 q_e = fx_uv(vec2(toonEdgeWidth));
        float q_gx = fx_luma(c_straight(uv + vec2(q_e.x, 0.0)).rgb)
                   - fx_luma(c_straight(uv - vec2(q_e.x, 0.0)).rgb);
        float q_gy = fx_luma(c_straight(uv + vec2(0.0, q_e.y)).rgb)
                   - fx_luma(c_straight(uv - vec2(0.0, q_e.y)).rgb);
        float q_edge = smoothstep(0.04, 0.35, length(vec2(q_gx, q_gy)));
        q_c = mix(q_c, toonEdgeColor.rgb, q_edge * toonEdge * 0.01);
    }
    vec4 q_res = mix(q_orig, vec4(max(q_c, vec3(0.0)), q_a),
                     clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
def bil_mk(idx, sampler):
    if sampler is None:
        return (bil_pass.replace("QIDX", str(idx))
                .replace("QIN", "c_src(uv)")
                .replace("QSAMPLE", "fx_src(q_suv)"))
    return (bil_pass.replace("QIDX", str(idx))
            .replace("QIN", f"textureLod({sampler}, uv, 0.0)")
            .replace("QSAMPLE", f"textureLod({sampler}, q_suv, 0.0)"))
emit("bilateral-blur", "Uni.Bilateral Blur", "Universe Blur & Glow",
     "Edge-preserving bilateral smoothing (Radius, Threshold, Colorize) with detail enhance and cartoon flattening. Approximates with a golden-disc gather.",
     "Uni.Bilateral Blur", "Red Giant Universe", params(bil_core),
     [("Skin Soft", {"radius": 26, "threshold": 16, "iterations": 3, "textureProtect": 45, "detailEnhance": 18}),
      ("Cartoon Flatten", {"radius": 34, "threshold": 42, "iterations": 3, "posterizeAmount": 65, "flattenSteps": 7, "toonEdge": 55, "saturationBoost": 125}),
      ("Detail Pop", {"radius": 10, "threshold": 20, "detailEnhance": 160, "detailClamp": 35, "edgeProtect": 80}),
      ("Gentle Clean", {"radius": 8, "threshold": 12, "iterations": 1, "amount": 70}),
      ("Heavy Smooth", {"radius": 60, "threshold": 55, "iterations": 3, "quality": 3}),
      ("Colour Regions", {"radius": 30, "threshold": 30, "colorize": True, "posterizeAmount": 40, "flattenSteps": 10}),
      ("Anamorphic Smooth", {"radius": 22, "aspectRatio": 2.6, "kernelAngle": 90, "threshold": 24}),
      ("Highlight Safe", {"radius": 24, "threshold": 22, "highlightProtect": 85, "shadowProtect": 40}),
      ("Shadow Clean", {"radius": 28, "threshold": 18, "shadowProtect": 10, "highlightProtect": 70, "detailEnhance": -30}),
      ("Ink Outline", {"radius": 20, "threshold": 35, "toonEdge": 90, "toonEdgeWidth": 3.5, "posterizeAmount": 50, "flattenSteps": 6}),
      ("Ring Kernel", {"radius": 26, "samplePattern": 1, "threshold": 26, "jitterAmount": 30}),
      ("Grid Kernel", {"radius": 16, "samplePattern": 2, "threshold": 20, "quality": 3}),
      ("Half Strength", {"radius": 18, "threshold": 28, "amount": 50, "mixAmount": 80})],
     passes((bil_mk(0, None), 0.5, None), (bil_mk(1, "fxa"), 0.5, ["fxa"]), (bil_mk(2, "fxb"), 0.5, ["fxb"]), (bil_final, None, ["fxc"])),
     margin=160)

# ---------------------------------------------------------------- camera blur
cam_core = [
    F("blurRadius", "Blur Radius (px)", 30, 0, 200),
    E("irisShape", "Iris: Shape", ["Circle", "Triangle", "Square", "Pentagon", "Hexagon", "Heptagon", "Octagon", "Decagon"], 4),
    F("irisRoundness", "Iris: Roundness (%)", 35, 0, 100),
    F("irisAspect", "Iris: Aspect Ratio", 1, 0.25, 4),
    A("irisRotation", "Iris: Rotation", 0),
    F("diffractionFringe", "Iris: Diffraction Fringe (%)", 100, 0, 500),
    L("depthLayer", "Blur Map: Layer"),
    E("depthChannel", "Blur Map: Channel", ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    F("focalDistance", "Blur Map: Focal Distance", 0.5, 0, 1),
    B("depthInvert", "Blur Map: Invert", False),
    F("depthRange", "Blur Map: Depth Range", 2.2, 0, 8),
    P("focusCenter", "Focus Region: Center", [0.5, 0.5]),
    F("focusRadius", "Focus Region: Radius (%)", 42, 1, 150),
    F("focusFeather", "Focus Region: Feather (%)", 45, 0, 100),
    E("focusShape", "Focus Region: Shape", ["Ellipse", "Rectangle", "Tilt Band", "Full Frame"], 0),
    A("focusTilt", "Focus Region: Tilt Angle", 0),
    F("focusTiltWidth", "Focus Region: Band Width (%)", 35, 1, 150),
    F("highlightGain", "Highlight: Gain (%)", 140, 0, 600),
    F("highlightThreshold", "Highlight: Threshold (%)", 62, 0, 100),
    F("highlightSaturation", "Highlight: Saturation (%)", 110, 0, 300),
    C("highlightTint", "Highlight: Tint", "#FFFFFF"),
    F("bokehBrightness", "Bokeh Brightness (%)", 100, 0, 300),
    F("bokehEdgeSoftness", "Bokeh Edge Softness (%)", 30, 0, 100),
    F("foregroundBlur", "Foreground Blur Scale (%)", 100, 0, 300),
    F("backgroundBlur", "Background Blur Scale (%)", 100, 0, 300),
    F("catEye", "Cat-Eye Corner Squash (%)", 18, 0, 100),
    F("cornerBlurBoost", "Corner Blur Boost (%)", 15, 0, 200),
    E("quality", "Quality", QUALITY_OPTS, 2),
    F("amount", "Amount (%)", 100, 0, 100),
]
cam_common = r"""
float cam_blur_amt(vec2 q_uv) {
    if (depthLayer_connected) {
        vec4 q_m = textureLod(depthLayer, gx_edge_uv(q_uv, edgeMode), 0.0);
        vec4 q_ms = fx_straight(q_m);
        int q_ch = int(floor(depthChannel + 0.5));
        float q_d = q_ch == 1 ? q_ms.r : q_ch == 2 ? q_ms.g
                  : q_ch == 3 ? q_ms.b : q_ch == 4 ? q_ms.a
                  : fx_luma(q_ms.rgb);
        if (depthInvert > 0.5) q_d = 1.0 - q_d;
        float q_side = q_d < focalDistance ? foregroundBlur : backgroundBlur;
        return clamp(abs(q_d - focalDistance) * depthRange
                     * q_side * 0.01, 0.0, 1.5);
    }
    int q_sh = int(floor(focusShape + 0.5));
    if (q_sh == 3) return 1.0;
    vec2 q_d = (q_uv - focusCenter) * vec2(c_aspect(), 1.0);
    float q_dist;
    if (q_sh == 1) q_dist = max(abs(q_d.x), abs(q_d.y)) * 2.0;
    else if (q_sh == 2) {
        vec2 q_r = fx_rot(q_d, -focusTilt);
        q_dist = abs(q_r.y) * 2.0 / max(focusTiltWidth * 0.01, 0.01)
                 * focusRadius * 0.01;
    } else q_dist = length(q_d) * 2.0;
    float q_r = max(focusRadius * 0.01, 0.01);
    float q_f = max(focusFeather * 0.01, 0.001);
    return smoothstep(q_r * (1.0 - q_f * 0.5), q_r * (1.0 + q_f), q_dist);
}
"""
cam_pass1 = cam_common + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = c_straight(uv);
    float q_k = gx_softknee(fx_luma(q_c.rgb), highlightThreshold * 0.01, 0.25);
    vec3 q_hi = gx_sat(q_c.rgb, highlightSaturation * 0.01) * highlightTint.rgb;
    q_c.rgb = mix(q_c.rgb, q_hi, q_k);
    q_c.rgb *= 1.0 + q_k * highlightGain * 0.01;
    return fx_out(q_c);
}
"""
cam_pass2 = cam_common + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_center = textureLod(fxa, uv, 0.0);
    float q_amt = cam_blur_amt(uv);
    vec2 q_corner = (uv - 0.5) * 2.0;
    float q_corner_d = length(q_corner * vec2(c_aspect(), 1.0));
    float q_radius = blurRadius * q_amt
        * (1.0 + cornerBlurBoost * 0.01 * smoothstep(0.5, 1.3, q_corner_d));
    if (q_radius < 0.6) return q_center;
    float q_sides = irisShape < 0.5 ? 64.0 : irisShape + 2.0;
    int q_taps = gx_taps(quality);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_dir = vec2(cos(q_a), sin(q_a));
        float q_poly = cos(3.14159265 / q_sides)
            / max(cos(mod(q_a, 6.2831853 / q_sides) - 3.14159265 / q_sides), 0.2);
        float q_shape_r = mix(q_poly, 1.0, irisRoundness * 0.01);
        float q_rr = sqrt(q_t) * q_shape_r;
        vec2 q_off = fx_rot(q_dir * q_rr, irisRotation)
                     * vec2(irisAspect, 1.0) * q_radius;
        q_off -= q_corner * q_radius * catEye * 0.01 * q_t * 0.35;
        vec4 q_s = textureLod(fxa, gx_edge_uv(uv + fx_uv(q_off), edgeMode), 0.0);
        float q_fringe = diffractionFringe * 0.01;
        float q_ring = smoothstep(0.55, 1.0, q_rr);
        float q_w = mix(1.0, mix(0.25, 2.2, q_ring), clamp(q_fringe - 0.4, 0.0, 1.0));
        q_w *= 1.0 - bokehEdgeSoftness * 0.01 * smoothstep(0.8, 1.05, q_rr);
        q_sum += q_s * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    q_blur.rgb *= bokehBrightness * 0.01;
    return mix(q_center, q_blur, clamp(q_amt * 1.6, 0.0, 1.0));
}
"""
cam_final = cam_common + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec4 q_blur = fx_straight(textureLod(fxb, uv, 0.0));
    float q_amt = clamp(cam_blur_amt(uv), 0.0, 1.0);
    vec4 q_res = mix(q_orig, q_blur, q_amt * clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
emit("camera-blur", "Uni.Camera Blur", "Universe Blur & Glow",
     "Lens defocus with iris-shaped bokeh, diffraction fringe, highlight gain and depth-map or focus-region control. Variable-radius gather approximation.",
     "Uni.Camera Blur", "Red Giant Universe", params(cam_core),
     [("Portrait Bokeh", {"blurRadius": 42, "irisShape": 4, "highlightGain": 220, "focusRadius": 34, "focusFeather": 55}),
      ("Hexagon Lights", {"blurRadius": 55, "irisShape": 4, "irisRoundness": 8, "diffractionFringe": 260, "highlightThreshold": 45, "focusShape": 3}),
      ("Anamorphic Oval", {"blurRadius": 38, "irisAspect": 2.1, "irisShape": 6, "catEye": 45}),
      ("Tilt Shift", {"blurRadius": 34, "focusShape": 2, "focusTiltWidth": 26, "focusFeather": 35}),
      ("Dream Soft", {"blurRadius": 20, "highlightGain": 90, "highlightThreshold": 35, "bokehBrightness": 115, "amount": 65}),
      ("Ring Bokeh", {"blurRadius": 48, "diffractionFringe": 480, "irisShape": 0, "highlightGain": 260}),
      ("Triangle Iris", {"blurRadius": 44, "irisShape": 1, "irisRoundness": 15, "irisRotation": 20}),
      ("Depth Map Ready", {"blurRadius": 40, "focalDistance": 0.45, "depthRange": 3.2, "foregroundBlur": 70}),
      ("Background Melt", {"blurRadius": 70, "focusRadius": 30, "backgroundBlur": 160, "quality": 3}),
      ("Subtle Defocus", {"blurRadius": 12, "amount": 70, "highlightGain": 40}),
      ("Warm Highlights", {"blurRadius": 36, "highlightTint": "#FFC890", "highlightGain": 200, "highlightSaturation": 140}),
      ("Cool Night Bokeh", {"blurRadius": 50, "highlightTint": "#9FC4FF", "highlightThreshold": 50, "irisShape": 5}),
      ("Full Frame Blur", {"blurRadius": 26, "focusShape": 3, "amount": 90})],
     passes((cam_pass1, 0.5, None), (cam_pass2, 0.5, ["fxa"]), (cam_final, None, ["fxb"])),
     margin=220)

# ---------------------------------------------------------------- directional
dir_core = [
    F("blurLength", "Blur Length (px)", 70, 0, 400),
    A("blurAngle", "Blur Angle", 90),
    E("falloffShape", "Falloff Shape", ["Uniform", "Gaussian", "Triangle", "Exponential", "Inverse"], 1),
    F("falloffPower", "Falloff Power", 1.4, 0.2, 6),
    P("blurCenter", "Center", [0.5, 0.5]),
    F("centerRadius", "Center Clear Radius (%)", 18, 0, 100),
    F("centerFeather", "Center Feather (%)", 40, 0, 100),
    F("distanceBoost", "Distance Boost (%)", 60, 0, 300),
    B("bidirectional", "Bidirectional", True),
    F("directionBias", "Direction Bias (%)", 0, -100, 100),
    F("streakGlow", "Streak Glow (%)", 25, 0, 300),
    F("highlightThreshold", "Highlight Threshold (%)", 60, 0, 100),
    F("highlightGain", "Highlight Gain (%)", 80, 0, 400),
    C("streakTint", "Streak Tint", "#FFFFFF"),
    F("streakSaturation", "Streak Saturation (%)", 105, 0, 300),
    F("taperEnds", "Taper Ends (%)", 30, 0, 100),
    F("crossLength", "Cross Blur Length (px)", 0, 0, 120),
    A("crossAngle", "Cross Blur Angle Offset", 90),
    F("rotationalAmount", "Rotational Component (%)", 0, 0, 100),
    F("jitterAmount", "Sample Jitter (%)", 8, 0, 100),
    E("quality", "Quality", QUALITY_OPTS, 2),
    F("alphaStreak", "Alpha Streak (%)", 100, 0, 200),
    F("speedLines", "Speed Line Contrast (%)", 0, 0, 100),
    F("amount", "Amount (%)", 100, 0, 100),
]
dir_glsl = r"""
float dir_weight(float q_t) {
    int q_s = int(floor(falloffShape + 0.5));
    float q_a = abs(q_t);
    float q_w = 1.0;
    if (q_s == 1) q_w = exp(-q_a * q_a * 3.0);
    else if (q_s == 2) q_w = max(1.0 - q_a, 0.0);
    else if (q_s == 3) q_w = exp(-q_a * 2.6);
    else if (q_s == 4) q_w = 0.25 + q_a * q_a;
    q_w = pow(max(q_w, 0.001), falloffPower);
    q_w *= 1.0 - taperEnds * 0.01 * smoothstep(0.7, 1.0, q_a);
    return q_w;
}
float dir_mask(vec2 q_uv) {
    vec2 q_d = (q_uv - blurCenter) * vec2(c_aspect(), 1.0);
    float q_r = max(centerRadius * 0.01, 0.001);
    float q_f = max(centerFeather * 0.01, 0.001);
    float q_m = smoothstep(q_r * (1.0 - q_f * 0.5), q_r * (1.0 + q_f) + 0.2,
                           length(q_d));
    return mix(1.0, q_m, clamp(distanceBoost * 0.01, 0.0, 1.0));
}
vec4 dir_blur(vec2 q_uv, float q_scale, bool q_from_fxa) {
    float q_len = blurLength * q_scale * dir_mask(q_uv);
    if (q_len < 0.6) return q_from_fxa ? textureLod(fxa, q_uv, 0.0) : c_src(q_uv);
    vec2 q_dirv = fx_dir(blurAngle);
    vec2 q_radial = normalize((q_uv - blurCenter) * vec2(c_aspect(), 1.0)
                              + vec2(1e-5));
    q_dirv = normalize(mix(q_dirv, vec2(-q_radial.y, q_radial.x),
                           rotationalAmount * 0.01));
    int q_taps = gx_taps(quality);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_u = (float(q_i) + 0.5) / float(q_taps);
        float q_t = bidirectional > 0.5 ? q_u * 2.0 - 1.0 : q_u;
        q_t += directionBias * 0.005;
        q_t += (c_hash1(float(q_i) * 3.1) - 0.5) * jitterAmount * 0.004;
        vec2 q_off = q_dirv * q_t * q_len * 0.5;
        if (crossLength > 0.5)
            q_off += fx_dir(blurAngle + crossAngle)
                     * (c_hash1(float(q_i) * 7.7) - 0.5) * crossLength * q_scale;
        vec2 q_suv = gx_edge_uv(q_uv + fx_uv(q_off), edgeMode);
        vec4 q_s = q_from_fxa ? textureLod(fxa, q_suv, 0.0) : fx_src(q_suv);
        float q_w = dir_weight(q_t);
        vec4 q_ss = fx_straight(q_s);
        float q_hi = gx_softknee(fx_luma(q_ss.rgb),
                                 highlightThreshold * 0.01, 0.3);
        q_s.rgb *= 1.0 + q_hi * highlightGain * 0.01 * streakGlow * 0.01;
        q_sum += q_s * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
"""
dir_pass1 = dir_glsl.replace("fxa", "aurea_source") + r"""
vec4 aurea_main(vec2 uv) { return dir_blur(uv, 0.55, false); }
"""
dir_final = dir_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec4 q_blur = fx_straight(dir_blur(uv, 0.55, true));
    q_blur.rgb = gx_sat(q_blur.rgb, streakSaturation * 0.01) * streakTint.rgb;
    if (speedLines > 0.1) {
        float q_l = fx_luma(q_blur.rgb);
        q_blur.rgb = mix(q_blur.rgb,
                         vec3(smoothstep(0.15, 0.85, q_l)) * q_blur.rgb * 1.6,
                         speedLines * 0.01);
    }
    float q_a = mix(q_orig.a, q_blur.a, clamp(alphaStreak * 0.01, 0.0, 1.0));
    vec4 q_res = mix(q_orig, vec4(q_blur.rgb, q_a),
                     clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
emit("directional-blur", "Uni.Directional Blur", "Universe Blur & Glow",
     "Motion blur along an angle with falloff shapes, a clear center, streak highlights and an optional cross/rotational component.",
     "Uni.Directional Blur", "Red Giant Universe", params(dir_core),
     [("Fast Pan", {"blurLength": 130, "blurAngle": 90, "streakGlow": 45}),
      ("Vertical Drop", {"blurLength": 110, "blurAngle": 180, "directionBias": 40, "bidirectional": False}),
      ("Diagonal Speed", {"blurLength": 150, "blurAngle": 45, "speedLines": 45, "streakSaturation": 130}),
      ("Soft Streaks", {"blurLength": 60, "falloffShape": 1, "falloffPower": 2.2, "taperEnds": 70}),
      ("Hard Smear", {"blurLength": 180, "falloffShape": 0, "taperEnds": 0, "quality": 3}),
      ("Center Sharp", {"blurLength": 120, "centerRadius": 30, "centerFeather": 25, "distanceBoost": 100}),
      ("Light Trails", {"blurLength": 160, "highlightGain": 300, "highlightThreshold": 40, "streakGlow": 90}),
      ("Cross Blur", {"blurLength": 80, "crossLength": 55, "crossAngle": 90}),
      ("Spin Streak", {"blurLength": 100, "rotationalAmount": 85, "centerRadius": 12}),
      ("Warm Trails", {"blurLength": 120, "streakTint": "#FFC890", "highlightGain": 180}),
      ("Cool Trails", {"blurLength": 120, "streakTint": "#9FC4FF", "highlightGain": 180}),
      ("Subtle Motion", {"blurLength": 28, "amount": 75, "streakGlow": 0}),
      ("Reverse Smear", {"blurLength": 140, "bidirectional": False, "directionBias": -70})],
     passes((dir_pass1, 0.5, None), (dir_final, None, ["fxa"])), margin=260)

# ---------------------------------------------------------------- point zoom
pz_core = [
    P("position", "Position", [0.5, 0.5]),
    F("zoomLength", "Length (%)", 65, 0, 300),
    F("decay", "Ray Decay (%)", 55, 0, 100),
    E("zoomDirection", "Direction", ["Outward Rays", "Inward Rays", "Both"], 0),
    F("innerRadius", "Inner Clear Radius (%)", 6, 0, 80),
    F("outerFalloff", "Outer Falloff (%)", 30, 0, 100),
    F("threshold", "Threshold (%)", 42, 0, 100),
    F("brightness", "Brightness (%)", 130, 0, 400),
    C("rayTint", "Ray Tint", "#FFFFFF"),
    F("raySaturation", "Ray Saturation (%)", 110, 0, 300),
    F("chromaticSpread", "Chromatic Spread (%)", 18, 0, 100),
    F("raySharpness", "Ray Sharpness (%)", 45, 0, 100),
    F("rayNoise", "Ray Noise (%)", 35, 0, 100),
    F("rayNoiseScale", "Ray Noise Scale", 24, 2, 120),
    A("rotation", "Rotation", 0),
    F("spinSpeed", "Spin Speed (deg/s)", 0, -180, 180),
    F("centerGlow", "Center Glow (%)", 55, 0, 300),
    F("centerGlowRadius", "Center Glow Radius (%)", 16, 1, 100),
    C("centerGlowColor", "Center Glow Colour", "#FFE8C0"),
    F("sourceScale", "Source Scale (%)", 100, 25, 300),
    F("fadeStart", "Fade Start (%)", 0, 0, 100),
    F("fadeEnd", "Fade End (%)", 100, 0, 100),
    E("quality", "Quality", QUALITY_OPTS, 2),
    F("amount", "Amount (%)", 100, 0, 100),
]
pz_pass1 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_c = position;
    vec2 q_d = (uv - q_c) * vec2(c_aspect(), 1.0);
    float q_dist = length(q_d);
    float q_ang = atan(q_d.y, q_d.x) + rotation
                  + spinSpeed * 0.0174533 * aurea.time.x;
    float q_rays = 1.0 - rayNoise * 0.01
        + rayNoise * 0.01 * fx_noise(vec2(cos(q_ang), sin(q_ang))
                                     * rayNoiseScale + seed);
    q_rays = pow(max(q_rays, 0.05), 1.0 + raySharpness * 0.03);
    int q_taps = int(clamp(float(gx_taps(quality)) * 0.65, 8.0, 36.0));
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_len = zoomLength * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_u = (float(q_i) + 0.5) / float(q_taps);
        int q_dir_mode = int(floor(zoomDirection + 0.5));
        float q_t = q_dir_mode == 1 ? -q_u
                  : q_dir_mode == 2 ? q_u * 2.0 - 1.0 : q_u;
        float q_scale = (1.0 - q_t * q_len * 0.55) * sourceScale * 0.01;
        vec2 q_suv = q_c + (uv - q_c) * max(q_scale, 0.02);
        float q_ca = chromaticSpread * 0.01 * q_t * 0.03;
        vec4 q_sg = c_straight(q_suv);
        vec4 q_s = vec4(c_straight(q_suv + (uv - q_c) * q_ca).r, q_sg.g,
                        c_straight(q_suv - (uv - q_c) * q_ca).b, q_sg.a);
        float q_hi = gx_softknee(fx_luma(q_s.rgb), threshold * 0.01, 0.35);
        q_s.rgb *= mix(0.25, 1.0, q_hi);
        float q_w = exp(-abs(q_t) * (0.4 + decay * 0.045));
        q_sum += fx_out(q_s) * q_w;
        q_wsum += q_w;
    }
    vec4 q_rays_c = fx_straight(q_sum / max(q_wsum, 1e-5));
    q_rays_c.rgb = gx_sat(q_rays_c.rgb, raySaturation * 0.01)
                   * rayTint.rgb * brightness * 0.01 * q_rays;
    float q_inner = smoothstep(innerRadius * 0.005,
                               innerRadius * 0.01 + 0.02, q_dist);
    float q_outer = 1.0 - outerFalloff * 0.01
        * smoothstep(0.55, 1.15, q_dist);
    float q_fade = smoothstep(fadeStart * 0.01, max(fadeEnd * 0.01, 0.01),
                              q_dist);
    q_rays_c.rgb *= q_inner * q_outer * q_fade;
    q_rays_c.a *= q_inner * q_outer;
    return fx_out(q_rays_c);
}
"""
pz_final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec4 q_rays = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 q_c = q_orig.rgb + q_rays.rgb * amount * 0.01;
    vec2 q_d = (uv - position) * vec2(c_aspect(), 1.0);
    float q_glow = exp(-dot(q_d, q_d)
                       / max(pow(centerGlowRadius * 0.01, 2.0), 0.0004));
    q_c += centerGlowColor.rgb * q_glow * centerGlow * 0.01
           * (0.35 + fx_luma(q_rays.rgb));
    float q_a = max(q_orig.a, clamp(q_rays.a * amount * 0.01, 0.0, 1.0));
    return c_final(vec4(q_c, q_a), uv);
}
"""
emit("point-zoom", "Uni.Point Zoom", "Universe Blur & Glow",
     "Zoom-blur light rays converging on a Position point, with decay, threshold, chromatic spread and a center glow. Mask section included.",
     "Uni.Point Zoom", "Red Giant Universe", params(pz_core),
     [("Projector Beam", {"zoomLength": 110, "brightness": 180, "threshold": 35, "centerGlow": 110}),
      ("Title Burst", {"zoomLength": 80, "decay": 35, "raySharpness": 70, "rayNoise": 55}),
      ("Soft Halo Rays", {"zoomLength": 45, "decay": 80, "rayNoise": 10, "brightness": 95, "centerGlowRadius": 30}),
      ("Inward Suck", {"zoomDirection": 1, "zoomLength": 90, "brightness": 150}),
      ("Both Ways", {"zoomDirection": 2, "zoomLength": 100, "chromaticSpread": 45}),
      ("Rainbow Rays", {"chromaticSpread": 90, "raySaturation": 170, "zoomLength": 95}),
      ("Golden Hour", {"rayTint": "#FFC890", "centerGlowColor": "#FFB060", "brightness": 160}),
      ("Cool Sci-Fi", {"rayTint": "#9FC4FF", "centerGlowColor": "#6FA8FF", "raySharpness": 65}),
      ("Spinning Rays", {"spinSpeed": 24, "rayNoise": 70, "rayNoiseScale": 36}),
      ("Off-Center Source", {"position": [0.28, 0.38], "zoomLength": 120, "innerRadius": 3}),
      ("Clear Center", {"innerRadius": 26, "zoomLength": 85, "centerGlow": 25}),
      ("Faded Edges", {"outerFalloff": 85, "fadeStart": 25, "fadeEnd": 85, "zoomLength": 75}),
      ("Subtle Zoom Glow", {"zoomLength": 30, "brightness": 80, "amount": 60, "threshold": 55})],
     passes((pz_pass1, 0.5, None), (pz_final, None, ["fxa"])), margin=256)

# ---------------------------------------------------------------- radial blur
rb_core = [
    E("blurType", "Type", ["Spin", "Zoom", "Spin + Zoom"], 0),
    P("center", "Center", [0.5, 0.5]),
    F("spinAmount", "Spin Amount (deg)", 14, 0, 180),
    F("zoomAmount", "Zoom Amount (%)", 22, 0, 200),
    F("innerRadius", "Inner Clear Radius (%)", 10, 0, 100),
    F("outerRadius", "Outer Radius (%)", 110, 10, 250),
    F("falloff", "Falloff (%)", 45, 0, 100),
    F("directionBias", "Direction Bias (%)", 0, -100, 100),
    B("bidirectional", "Bidirectional", True),
    F("streakGlow", "Streak Glow (%)", 20, 0, 300),
    F("highlightThreshold", "Highlight Threshold (%)", 60, 0, 100),
    F("highlightGain", "Highlight Gain (%)", 90, 0, 400),
    C("streakTint", "Streak Tint", "#FFFFFF"),
    F("streakSaturation", "Streak Saturation (%)", 105, 0, 300),
    F("chromaticSpread", "Chromatic Spread (%)", 10, 0, 100),
    F("centerProtect", "Center Protect (%)", 70, 0, 100),
    F("angularNoise", "Angular Noise (%)", 0, 0, 100),
    F("angularNoiseScale", "Angular Noise Scale", 18, 2, 90),
    A("rotation", "Rotation Offset", 0),
    F("spinSpeed", "Spin Speed (deg/s)", 0, -360, 360),
    E("quality", "Quality", QUALITY_OPTS, 2),
    F("alphaStreak", "Alpha Streak (%)", 100, 0, 200),
    F("amount", "Amount (%)", 100, 0, 100),
]
rb_glsl = r"""
float rb_mask(vec2 q_uv) {
    vec2 q_d = (q_uv - center) * vec2(c_aspect(), 1.0);
    float q_dist = length(q_d) * 2.0;
    float q_in = innerRadius * 0.01;
    float q_out = max(outerRadius * 0.01, q_in + 0.01);
    float q_f = max(falloff * 0.01, 0.01);
    float q_m = smoothstep(q_in * (1.0 - q_f * 0.5), q_in + q_f * 0.6, q_dist)
              * (1.0 - smoothstep(q_out - q_f * 0.6, q_out + q_f * 0.4, q_dist)
                 * step(q_out, 2.4));
    return mix(1.0, q_m, centerProtect * 0.01);
}
vec4 rb_blur(vec2 q_uv, float q_scale, bool q_from_fxa) {
    float q_mask = rb_mask(q_uv);
    int q_taps = int(clamp(float(gx_taps(quality)) * 0.75, 10.0, 42.0));
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    vec2 q_d = q_uv - center;
    float q_ang_noise = 1.0 + angularNoise * 0.01
        * (fx_noise(normalize(q_d * vec2(c_aspect(), 1.0) + vec2(1e-5))
                    * angularNoiseScale + seed) - 0.5);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_u = (float(q_i) + 0.5) / float(q_taps);
        float q_t = (bidirectional > 0.5 ? q_u * 2.0 - 1.0 : q_u)
                    + directionBias * 0.005;
        int q_type = int(floor(blurType + 0.5));
        float q_spin = (q_type == 1 ? 0.0 : spinAmount)
                       * 0.0174533 * q_t * q_scale * q_mask * q_ang_noise;
        float q_zoom = (q_type == 0 ? 0.0 : zoomAmount * 0.01)
                       * q_t * q_scale * q_mask;
        vec2 q_off_d = fx_rot(q_d, q_spin + rotation * 0.0
                              + spinSpeed * 0.0174533 * aurea.time.x * 0.0)
                       * (1.0 - q_zoom * 0.5);
        vec2 q_suv = center + q_off_d;
        float q_ca = chromaticSpread * 0.01 * q_t * 0.02;
        vec4 q_s;
        if (q_from_fxa) {
            q_s = textureLod(fxa, gx_edge_uv(q_suv, edgeMode), 0.0);
        } else {
            vec4 q_sr = c_straight(q_suv + q_d * q_ca);
            vec4 q_sg = c_straight(q_suv);
            vec4 q_sb = c_straight(q_suv - q_d * q_ca);
            q_s = fx_out(vec4(q_sr.r, q_sg.g, q_sb.b, q_sg.a));
        }
        vec4 q_ss = fx_straight(q_s);
        float q_hi = gx_softknee(fx_luma(q_ss.rgb),
                                 highlightThreshold * 0.01, 0.3);
        q_s.rgb *= 1.0 + q_hi * highlightGain * 0.01 * streakGlow * 0.01;
        float q_w = exp(-abs(q_t) * 0.8);
        q_sum += q_s * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
"""
rb_pass1 = rb_glsl.replace("fxa", "aurea_source") + r"""
vec4 aurea_main(vec2 uv) { return rb_blur(uv, 0.55, false); }
"""
rb_final = rb_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec2 q_rot_uv = center + fx_rot(uv - center,
        rotation + spinSpeed * 0.0174533 * aurea.time.x);
    vec4 q_blur = fx_straight(rb_blur(q_rot_uv, 0.55, true));
    q_blur.rgb = gx_sat(q_blur.rgb, streakSaturation * 0.01) * streakTint.rgb;
    float q_a = mix(q_orig.a, q_blur.a, clamp(alphaStreak * 0.01, 0.0, 1.0));
    vec4 q_res = mix(q_orig, vec4(q_blur.rgb, q_a),
                     clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
emit("radial-blur", "Uni.Radial Blur", "Universe Blur & Glow",
     "Spin and/or zoom blur around a center with inner/outer falloff, streak highlights and chromatic spread.",
     "Uni.Radial Blur", "Red Giant Universe", params(rb_core),
     [("Spin Wheels", {"spinAmount": 26, "innerRadius": 14, "streakGlow": 40}),
      ("Zoom Burst", {"blurType": 1, "zoomAmount": 55, "centerProtect": 85, "innerRadius": 8}),
      ("Spin Zoom Vortex", {"blurType": 2, "spinAmount": 20, "zoomAmount": 35, "chromaticSpread": 40}),
      ("Gentle Spin", {"spinAmount": 6, "amount": 75, "streakGlow": 0}),
      ("Extreme Spin", {"spinAmount": 70, "quality": 3, "falloff": 25}),
      ("Light Swirl", {"spinAmount": 34, "highlightGain": 320, "highlightThreshold": 38, "streakGlow": 85}),
      ("Off-Center Spin", {"center": [0.32, 0.42], "spinAmount": 24, "outerRadius": 90}),
      ("Ring Blur", {"spinAmount": 30, "innerRadius": 42, "outerRadius": 95, "falloff": 30, "centerProtect": 100}),
      ("Rainbow Zoom", {"blurType": 1, "zoomAmount": 48, "chromaticSpread": 85, "streakSaturation": 150}),
      ("Warm Swirl", {"spinAmount": 22, "streakTint": "#FFC890", "highlightGain": 190}),
      ("Noisy Streaks", {"spinAmount": 28, "angularNoise": 80, "angularNoiseScale": 30}),
      ("Forward Only", {"spinAmount": 36, "bidirectional": False, "directionBias": 30}),
      ("Animated Spin", {"spinAmount": 16, "spinSpeed": 30, "rotation": 12})],
     passes((rb_pass1, 0.5, None), (rb_final, None, ["fxa"])), margin=256)

# ---------------------------------------------------------------- camera shake
cs_core = [
    F("amount", "Amount (%)", 55, 0, 200),
    E("style", "Style", ["Handheld", "Shakycam", "Earthquake", "Vibration", "Slow Drift", "Impact"], 0),
    F("frequency", "Frequency (Hz)", 1.6, 0, 30),
    F("ampX", "Amplitude X (px)", 14, 0, 200),
    F("ampY", "Amplitude Y (px)", 11, 0, 200),
    F("rotationAmp", "Rotation Amplitude (deg)", 0.7, 0, 20),
    F("zoomAmp", "Zoom Amplitude (%)", 1.2, 0, 30),
    F("scaleFootage", "Scale Footage (%)", 106, 50, 200),
    B("autoScale", "Auto Scale To Hide Edges", True),
    F("motionBlurShutter", "Motion Blur Shutter (deg)", 180, 0, 720),
    F("dampening", "Dampening (%)", 35, 0, 100),
    F("positionRandom", "Position Random (%)", 65, 0, 100),
    F("rgbSeparation", "RGB Separation (px)", 1.5, 0, 40),
    F("driftX", "Drift X (px/s)", 0, -120, 120),
    F("driftY", "Drift Y (px/s)", 0, -120, 120),
    F("breatheAmp", "Breathing Amplitude (px)", 2.5, 0, 60),
    F("breatheFreq", "Breathing Frequency (Hz)", 0.22, 0, 4),
    F("jitterAmp", "Jitter Amplitude (px)", 1.2, 0, 60),
    F("jitterFreq", "Jitter Frequency (Hz)", 11, 0, 60),
    F("decayStart", "Decay Start (s)", 0, 0, 60),
    F("decayTime", "Decay Time (s)", 0, 0, 30),
    F("attackTime", "Attack Time (s)", 0, 0, 10),
    F("impactTime", "Impact Time (s)", 0.5, 0, 60),
    F("impactStrength", "Impact Strength (%)", 0, 0, 300),
    P("shakeCenter", "Shake Center", [0.5, 0.5]),
    F("rollingShutter", "Rolling Shutter (%)", 0, 0, 100),
    B("loopEnabled", "Loop Shake", False),
    F("loopDuration", "Loop Duration (s)", 4, 0.25, 30),
    E("quality", "Motion Blur Quality", QUALITY_OPTS, 1),
    F("phaseOffset", "Phase Offset (s)", 0, -10, 10),
]
cs_glsl = r"""
float cs_noise1(float q_t, float q_s) {
    float q_i = floor(q_t);
    float q_f = fract(q_t);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(c_hash1(q_i * 17.31 + q_s), c_hash1((q_i + 1.0) * 17.31 + q_s),
               q_u) * 2.0 - 1.0;
}
float cs_fbm1(float q_t, float q_s) {
    return cs_noise1(q_t, q_s) * 0.62
         + cs_noise1(q_t * 2.17 + 5.2, q_s + 31.0) * 0.26
         + cs_noise1(q_t * 4.73 + 9.1, q_s + 67.0) * 0.12;
}
vec4 cs_transform(float q_t) {
    // returns offset px xy, rotation rad, scale
    int q_style = int(floor(style + 0.5));
    float q_freq = frequency;
    float q_amp = amount * 0.01;
    if (q_style == 1) { q_freq *= 2.4; q_amp *= 1.5; }
    else if (q_style == 2) { q_freq *= 3.2; q_amp *= 2.6; }
    else if (q_style == 3) { q_freq *= 6.0; q_amp *= 0.45; }
    else if (q_style == 4) { q_freq *= 0.32; q_amp *= 1.3; }
    float q_env = 1.0;
    if (attackTime > 0.01) q_env *= smoothstep(0.0, attackTime, q_t);
    if (decayTime > 0.01)
        q_env *= 1.0 - smoothstep(decayStart, decayStart + decayTime, q_t);
    if (q_style == 5 || impactStrength > 0.1) {
        float q_dt = max(q_t - impactTime, 0.0);
        q_env *= (q_t < impactTime ? 0.12 : 1.0)
               * (1.0 + impactStrength * 0.01 * exp(-q_dt * 2.4)
                      * sin(q_dt * 22.0));
    }
    float q_rand = positionRandom * 0.01;
    float q_x = mix(sin(q_t * q_freq * 6.2831), cs_fbm1(q_t * q_freq, 3.0),
                    q_rand);
    float q_y = mix(cos(q_t * q_freq * 5.31), cs_fbm1(q_t * q_freq, 41.0),
                    q_rand);
    float q_r = cs_fbm1(q_t * q_freq * 0.83, 83.0);
    float q_z = cs_fbm1(q_t * q_freq * 0.61, 127.0);
    vec2 q_off = vec2(q_x * ampX, q_y * ampY) * q_amp * q_env;
    q_off += vec2(driftX, driftY) * q_t * 0.35;
    q_off.y += sin(q_t * breatheFreq * 6.2831) * breatheAmp * q_env;
    q_off += vec2(cs_noise1(q_t * jitterFreq, 201.0),
                  cs_noise1(q_t * jitterFreq, 307.0)) * jitterAmp * q_env;
    float q_rot = q_r * rotationAmp * 0.0174533 * q_amp * q_env;
    float q_scale = scaleFootage * 0.01
        * (1.0 + q_z * zoomAmp * 0.01 * q_amp * q_env);
    if (autoScale > 0.5)
        q_scale = max(q_scale, 1.0 + (max(ampX, ampY) * q_amp + 8.0)
                      / max(aurea.region.w, 1.0) * 2.0);
    q_scale = mix(q_scale, 1.0, dampening * 0.003);
    return vec4(q_off, q_rot, q_scale);
}
vec2 cs_map_uv(vec2 q_uv, vec4 q_tr) {
    vec2 q_d = (q_uv - shakeCenter) * aurea.region.zw;
    q_d = fx_rot(q_d, -q_tr.z) / max(q_tr.w, 0.05);
    return shakeCenter + fx_uv(q_d - q_tr.xy);
}
"""
cs_body = cs_glsl + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x + phaseOffset
                + rollingShutter * 0.01 * (uv.y - 0.5) * 0.12;
    if (loopEnabled > 0.5) q_t = mod(q_t, max(loopDuration, 0.05));
    float q_shutter = motionBlurShutter / 360.0
                      / max(aurea.time.z, 1.0);
    int q_taps = motionBlurShutter < 1.0 ? 1
               : int(clamp(float(gx_taps(quality)) * 0.45, 4.0, 20.0));
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_taps) break;
        float q_u = q_taps == 1 ? 0.5
                  : (float(q_i) + 0.5) / float(q_taps);
        float q_tt = q_t + (q_u - 0.5) * q_shutter
                     * (1.0 - dampening * 0.006);
        vec4 q_tr = cs_transform(q_tt);
        vec2 q_suv = cs_map_uv(uv, q_tr);
        vec2 q_rgb_off = fx_uv(normalize(q_tr.xy + vec2(1e-4))
                               * rgbSeparation * amount * 0.01);
        vec4 q_sg = c_straight(q_suv);
        vec4 q_s = vec4(c_straight(q_suv + q_rgb_off).r, q_sg.g,
                        c_straight(q_suv - q_rgb_off).b, q_sg.a);
        float q_w = 0.65 + 0.35 * sin(q_u * 3.14159265);
        q_sum += fx_out(q_s) * q_w;
        q_wsum += q_w;
    }
    vec4 q_res = fx_straight(q_sum / max(q_wsum, 1e-5));
    return c_final(q_res, uv);
}
"""
emit("camera-shake", "Uni.Camera Shake", "Universe Utilities",
     "Handheld camera shake utility: per-axis amplitude, rotation, zoom, drift, breathing, impact decay and shutter motion blur, auto-scaled to hide edges.",
     "Uni.Camera Shake", "Red Giant Universe", params(cs_core),
     [("Subtle Handheld", {"amount": 30, "frequency": 1.1, "ampX": 8, "ampY": 6, "rotationAmp": 0.35}),
      ("Documentary", {"amount": 55, "frequency": 1.7, "breatheAmp": 4, "driftX": 3}),
      ("Shakycam Chase", {"style": 1, "amount": 85, "frequency": 2.2, "motionBlurShutter": 270, "rgbSeparation": 3}),
      ("Earthquake", {"style": 2, "amount": 130, "ampX": 42, "ampY": 34, "rotationAmp": 2.4, "decayStart": 2.5, "decayTime": 2}),
      ("Engine Vibration", {"style": 3, "amount": 70, "jitterAmp": 3.5, "jitterFreq": 24, "motionBlurShutter": 90}),
      ("Slow Drift", {"style": 4, "amount": 80, "driftX": 6, "driftY": -3, "breatheAmp": 6}),
      ("Impact Hit", {"style": 5, "impactTime": 0.4, "impactStrength": 220, "amount": 70, "decayStart": 0.6, "decayTime": 1.4}),
      ("Explosion Aftershock", {"style": 5, "impactStrength": 300, "ampX": 55, "ampY": 45, "rgbSeparation": 6, "motionBlurShutter": 360}),
      ("Nervous POV", {"amount": 65, "frequency": 3.4, "jitterAmp": 2.6, "positionRandom": 90}),
      ("Looped Shake", {"loopEnabled": True, "loopDuration": 3, "amount": 50}),
      ("Rolling Shutter", {"rollingShutter": 85, "amount": 75, "frequency": 2.6}),
      ("No Motion Blur", {"motionBlurShutter": 0, "amount": 60, "quality": 0}),
      ("Heavy Crop Safe", {"amount": 110, "scaleFootage": 118, "autoScale": True, "ampX": 30, "ampY": 24})],
     passes((cs_body, None, None)), margin=192)

# ---------------------------------------------------------------- chromatic displacement
cd_core = [
    L("displacementLayer", "Displacement Layer"),
    E("mapBehavior", "Displacement Map Behavior", ["Center Map", "Stretch Map to Fit", "Tile Map"], 1),
    E("layerAlpha", "Displacement Layer Alpha", ["Use", "Ignore", "Cut Out"], 0),
    F("softenMap", "Soften Displacement Layer (px)", 6, 0, 80),
    B("uniformDisplacement", "Uniform Displacement", True),
    F("displaceAmount", "Displace Amount (px)", 42, 0, 400),
    F("displaceX", "Displace X (px)", 42, -400, 400),
    F("displaceY", "Displace Y (px)", 42, -400, 400),
    F("displaceSpread", "Displace Spread (%)", 55, 0, 200),
    F("spreadChroma", "Spread Chroma (%)", 70, 0, 200),
    F("chromaTint", "Chroma Tint (Blue-Yellow)", 0, -100, 100),
    E("spreadQuality", "Spread Quality", QUALITY_OPTS, 2),
    E("mapChannel", "Map Channel", ["Luminance", "Red", "Green", "Blue", "Alpha", "Saturation"], 0),
    B("mapInvert", "Invert Map", False),
    F("mapBlack", "Map Levels: Black (%)", 0, 0, 95),
    F("mapWhite", "Map Levels: White (%)", 100, 5, 100),
    F("mapGamma", "Map Levels: Gamma", 1, 0.2, 4),
    E("heightMode", "Height Mode", ["Gradient (Organic)", "Value Offset"], 0),
    A("valueAngle", "Value Offset Angle", 45),
    F("normalStrength", "Normal Strength (%)", 100, 0, 300),
    F("refractionIndex", "Refraction Index", 1.35, 0.5, 3),
    P("dispCenter", "Radial Center", [0.5, 0.5]),
    F("radialBias", "Radial Bias (%)", 0, -100, 100),
    F("noiseAmount", "Animated Noise Amount (%)", 0, 0, 100),
    F("noiseScale", "Animated Noise Scale", 6, 0.5, 40),
    F("noiseSpeed", "Animated Noise Speed", 0.6, 0, 8),
    F("fringeGlow", "Fringe Glow (%)", 12, 0, 200),
    F("amount", "Amount (%)", 100, 0, 100),
]
cd_glsl = r"""
vec2 cd_map_uv(vec2 q_uv) {
    int q_b = int(floor(mapBehavior + 0.5));
    if (q_b == 0) return 0.5 + (q_uv - 0.5) * 1.0;
    if (q_b == 2) return fract(q_uv);
    return q_uv;
}
vec4 cd_map_sample(vec2 q_uv) {
    vec2 q_muv = cd_map_uv(q_uv);
    if (displacementLayer_connected)
        return fx_straight(textureLod(displacementLayer,
                                      gx_edge_uv(q_muv, edgeMode), 0.0));
    return c_straight(q_uv);
}
float cd_height(vec2 q_uv) {
    vec4 q_m = cd_map_sample(q_uv);
    int q_ch = int(floor(mapChannel + 0.5));
    float q_h = q_ch == 1 ? q_m.r : q_ch == 2 ? q_m.g : q_ch == 3 ? q_m.b
              : q_ch == 4 ? q_m.a
              : q_ch == 5 ? fx_rgb2hsv(max(q_m.rgb, vec3(0.0))).y
              : fx_luma(q_m.rgb);
    int q_am = int(floor(layerAlpha + 0.5));
    if (q_am == 0) q_h *= q_m.a;
    else if (q_am == 2) q_h *= step(0.02, q_m.a);
    float q_lo = mapBlack * 0.01;
    float q_hi = max(mapWhite * 0.01, q_lo + 0.01);
    q_h = clamp((q_h - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_h = pow(q_h, 1.0 / max(mapGamma, 0.05));
    if (mapInvert > 0.5) q_h = 1.0 - q_h;
    if (noiseAmount > 0.1) {
        float q_n = fx_fbm(q_uv * noiseScale * vec2(c_aspect(), 1.0)
                           + vec2(aurea.time.x * noiseSpeed,
                                  -aurea.time.x * noiseSpeed * 0.7)
                           + seed, 4);
        q_h = mix(q_h, q_n, noiseAmount * 0.01);
    }
    return q_h;
}
"""
cd_body = cd_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    float q_soft = max(softenMap, 0.75);
    vec2 q_e = fx_uv(vec2(q_soft));
    float q_h = cd_height(uv);
    vec2 q_grad = vec2(cd_height(uv + vec2(q_e.x, 0.0))
                       - cd_height(uv - vec2(q_e.x, 0.0)),
                       cd_height(uv + vec2(0.0, q_e.y))
                       - cd_height(uv - vec2(0.0, q_e.y)));
    vec2 q_amt = uniformDisplacement > 0.5 ? vec2(displaceAmount)
                                     : vec2(displaceX, displaceY);
    vec2 q_disp;
    if (heightMode < 0.5)
        q_disp = q_grad * q_amt * normalStrength * 0.01
                 * (refractionIndex - 0.35);
    else
        q_disp = fx_dir(valueAngle) * (q_h - 0.5) * 2.0 * q_amt;
    vec2 q_radial = normalize((uv - dispCenter) * vec2(c_aspect(), 1.0)
                              + vec2(1e-5));
    q_disp += q_radial * length(q_disp) * radialBias * 0.01;
    int q_taps = int(clamp(float(gx_taps(spreadQuality)) * 0.7, 8.0, 40.0));
    vec3 q_sum = vec3(0.0);
    vec3 q_wsum = vec3(0.0);
    float q_alpha = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = q_taps == 1 ? 0.0
                  : (float(q_i) / float(q_taps - 1)) * 2.0 - 1.0;
        float q_spread = 1.0 + q_t * displaceSpread * 0.01;
        vec2 q_suv = uv + fx_uv(q_disp * q_spread);
        vec4 q_s = c_straight(q_suv);
        float q_chroma = spreadChroma * 0.01;
        vec3 q_spec = vec3(
            exp(-pow((q_t + 0.75) * 1.7, 2.0)),
            exp(-pow(q_t * 1.7, 2.0)),
            exp(-pow((q_t - 0.75) * 1.7, 2.0)));
        q_spec = mix(vec3(1.0), q_spec * 1.9, clamp(q_chroma, 0.0, 1.0));
        q_spec *= vec3(1.0 - chromaTint * 0.004, 1.0,
                       1.0 + chromaTint * 0.004);
        float q_w = 1.0 - abs(q_t) * 0.35;
        q_sum += q_s.rgb * q_spec * q_w;
        q_wsum += q_spec * q_w;
        q_alpha += q_s.a * q_w;
    }
    vec3 q_c = q_sum / max(q_wsum, vec3(1e-4));
    float q_a = clamp(q_alpha / float(q_taps) * 1.15, 0.0, 1.0);
    if (fringeGlow > 0.1)
        q_c += q_c * fringeGlow * 0.01 * clamp(length(q_grad) * 3.0, 0.0, 1.0);
    int q_am = int(floor(layerAlpha + 0.5));
    if (q_am == 2 && displacementLayer_connected)
        q_a *= cd_map_sample(uv).a;
    vec4 q_res = mix(q_orig, vec4(max(q_c, vec3(0.0)), q_a),
                     clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
emit("chromatic-displacement", "Chromatic Displacement", "Red Giant Distort",
     "Prismatic height-map displacement: one layer (or the image itself) refracts pixels with spectral spread, chroma tint and softening, for force fields and heat ripples.",
     "Chromatic Displacement", "Red Giant VFX", params(cd_core),
     [("Force Field", {"displaceAmount": 65, "displaceSpread": 80, "spreadChroma": 95, "softenMap": 12, "fringeGlow": 35}),
      ("Heat Ripple", {"displaceAmount": 26, "noiseAmount": 75, "noiseScale": 9, "noiseSpeed": 1.6, "spreadChroma": 35, "softenMap": 9}),
      ("Invisible Cloak", {"displaceAmount": 55, "uniformDisplacement": False, "displaceX": 70, "displaceY": 38, "softenMap": 16, "spreadChroma": 60}),
      ("Text Refraction", {"displaceAmount": 48, "softenMap": 5, "spreadChroma": 110, "layerAlpha": 2}),
      ("Subtle Glass", {"displaceAmount": 16, "spreadChroma": 30, "softenMap": 10, "amount": 80}),
      ("Rainbow Warp", {"displaceAmount": 80, "displaceSpread": 130, "spreadChroma": 160, "spreadQuality": 3}),
      ("Cool Tint", {"chromaTint": 75, "displaceAmount": 52, "spreadChroma": 90}),
      ("Warm Tint", {"chromaTint": -75, "displaceAmount": 52, "spreadChroma": 90}),
      ("No Chroma", {"spreadChroma": 0, "displaceSpread": 25, "displaceAmount": 60, "softenMap": 14}),
      ("Value Offset", {"heightMode": 1, "valueAngle": 70, "displaceAmount": 70, "spreadChroma": 70}),
      ("Radial Burst", {"radialBias": 80, "displaceAmount": 58, "fringeGlow": 45}),
      ("Tiled Map", {"mapBehavior": 2, "displaceAmount": 45, "softenMap": 4}),
      ("Alpha Cutout", {"layerAlpha": 2, "displaceAmount": 50, "mapChannel": 4, "spreadChroma": 85})],
     passes((cd_body, None, None)), margin=256)

# ---------------------------------------------------------------- kaleidoscope
kal_core = [
    E("kaleidoMode", "Mode", ["Radial Segments", "Kaleida Tile", "Mirror Grid"], 0),
    I("segments", "Segments", 8, 2, 36),
    E("mirroring", "Mirroring (Tile Mode)", ["Flower", "Starlike", "Diamond", "Grid"], 0),
    P("center", "Center", [0.5, 0.5]),
    A("rotation", "Rotation", 0),
    F("spinSpeed", "Spin Speed (deg/s)", 0, -180, 180),
    F("tileSize", "Size / Tile Size (%)", 42, 4, 200),
    P("sourceCenter", "Source Center", [0.5, 0.5]),
    A("sourceRotation", "Source Rotation", 0),
    F("sourceSpin", "Source Spin (deg/s)", 0, -180, 180),
    B("floatingCenter", "Floating Center", False),
    F("zoom", "Zoom (%)", 100, 20, 400),
    F("offsetX", "Source Offset X (px)", 0, -400, 400),
    F("offsetY", "Source Offset Y (px)", 0, -400, 400),
    B("mirrorSegments", "Mirror Alternate Segments", True),
    F("wedgeOffset", "Wedge Angle Offset (deg)", 0, -180, 180),
    F("radialRepeat", "Radial Repeat (%)", 0, 0, 100),
    I("ringCount", "Ring Count", 1, 1, 8),
    F("seamFeather", "Seam Feather (%)", 18, 0, 100),
    F("centerHole", "Center Hole Radius (%)", 0, 0, 60),
    F("vibrance", "Vibrance (%)", 112, 0, 300),
    F("hueCycleSpeed", "Hue Cycle Speed (deg/s)", 0, -180, 180),
    F("edgeGlow", "Seam Glow (%)", 0, 0, 200),
    C("seamColor", "Seam Colour", "#FFFFFF"),
    F("amount", "Amount (%)", 100, 0, 100),
]
kal_body = r"""
vec2 kal_source_uv(vec2 q_p) {
    float q_z = max(zoom * 0.01, 0.05);
    vec2 q_r = fx_rot(q_p / q_z,
        sourceRotation + sourceSpin * 0.0174533 * aurea.time.x);
    return sourceCenter + fx_uv(q_r + vec2(offsetX, offsetY));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    vec2 q_c = floatingCenter > 0.5
        ? center + vec2(sin(aurea.time.x * 0.4), cos(aurea.time.x * 0.31)) * 0.06
        : center;
    vec2 q_d = (uv - q_c) * aurea.region.zw;
    float q_rot = rotation + spinSpeed * 0.0174533 * aurea.time.x;
    vec2 q_p;
    float q_seam = 0.0;
    int q_mode = int(floor(kaleidoMode + 0.5));
    if (q_mode == 0) {
        vec2 q_r = fx_rot(q_d, -q_rot);
        float q_ang = atan(q_r.y, q_r.x);
        float q_rad = length(q_r);
        float q_wedge = 6.2831853 / max(float(segments), 1.0);
        float q_seg = floor((q_ang + wedgeOffset * 0.0174533) / q_wedge);
        float q_local = mod(q_ang + wedgeOffset * 0.0174533, q_wedge);
        if (mirrorSegments > 0.5 && mod(q_seg, 2.0) > 0.5)
            q_local = q_wedge - q_local;
        q_seam = min(q_local, q_wedge - q_local) / max(q_wedge, 0.001);
        float q_tile = max(tileSize * 0.01 * aurea.region.w, 8.0);
        float q_rr = q_rad;
        if (radialRepeat > 0.1) {
            float q_rep = mix(q_rad, mod(q_rad, q_tile), radialRepeat * 0.01);
            q_rr = q_rep;
        }
        q_rr *= 1.0 + float(ringCount - 1) * 0.12;
        q_p = vec2(cos(q_local), sin(q_local)) * q_rr;
    } else {
        float q_tile = max(tileSize * 0.01 * aurea.region.w, 8.0);
        vec2 q_r = fx_rot(q_d, -q_rot) / q_tile;
        int q_mir = int(floor(mirroring + 0.5));
        if (q_mode == 2 || q_mir == 3) {
            vec2 q_f = abs(fract(q_r) * 2.0 - 1.0);
            q_p = (q_f - 0.5) * q_tile;
            q_seam = min(min(q_f.x, 1.0 - q_f.x), min(q_f.y, 1.0 - q_f.y));
        } else if (q_mir == 0) {
            vec2 q_f = abs(fract(q_r + vec2(0.5, 0.0)) * 2.0 - 1.0);
            q_p = fx_rot(q_f - 0.5, 0.7853981) * q_tile * 0.8;
            q_seam = min(q_f.x, q_f.y);
        } else if (q_mir == 1) {
            vec2 q_f = abs(fract(fx_rot(q_r, 0.7853981)) * 2.0 - 1.0);
            q_p = (q_f - 0.5) * q_tile;
            q_seam = abs(q_f.x - q_f.y);
        } else {
            vec2 q_g = vec2(q_r.x + q_r.y, q_r.x - q_r.y);
            vec2 q_f = abs(fract(q_g) * 2.0 - 1.0);
            q_p = (q_f - 0.5) * q_tile * 0.7;
            q_seam = min(q_f.x, q_f.y);
        }
    }
    vec4 q_s = c_straight(kal_source_uv(q_p));
    q_s.rgb = gx_sat(q_s.rgb, vibrance * 0.01);
    q_s.rgb = gx_hue(q_s.rgb, hueCycleSpeed * aurea.time.x);
    float q_hole = smoothstep(centerHole * 0.005,
                              centerHole * 0.01 + 0.01,
                              length((uv - q_c) * vec2(c_aspect(), 1.0)));
    float q_seam_k = (1.0 - smoothstep(0.0, max(seamFeather * 0.01, 0.001) * 0.5,
                                       q_seam)) * edgeGlow * 0.01;
    q_s.rgb += seamColor.rgb * q_seam_k;
    vec4 q_res = mix(q_orig, q_s, clamp(amount * 0.01, 0.0, 1.0) * q_hole);
    return c_final(q_res, uv);
}
"""
emit("kaleidoscope", "Uni.Kaleidoscope", "Universe Distort",
     "Kaleidoscope with radial segments or CC Kaleida-style mirrored tiling (Flower/Starlike/Diamond/Grid), spin, floating center and seam glow.",
     "Uni.Kaleidoscope", "Red Giant Universe", params(kal_core),
     [("Classic Mandala", {"segments": 10, "tileSize": 55, "vibrance": 125}),
      ("Flower Tile", {"kaleidoMode": 1, "mirroring": 0, "tileSize": 30}),
      ("Starlike Tile", {"kaleidoMode": 1, "mirroring": 1, "tileSize": 24, "rotation": 18}),
      ("Diamond Tile", {"kaleidoMode": 1, "mirroring": 2, "tileSize": 34}),
      ("Mirror Grid", {"kaleidoMode": 2, "tileSize": 36, "zoom": 120}),
      ("Many Segments", {"segments": 24, "tileSize": 70, "seamFeather": 8}),
      ("Few Wedges", {"segments": 4, "tileSize": 80, "zoom": 85}),
      ("Spinning Mandala", {"segments": 12, "spinSpeed": 14, "sourceSpin": -9}),
      ("Hue Cycle Trip", {"segments": 14, "hueCycleSpeed": 36, "vibrance": 160, "spinSpeed": 8}),
      ("Floating Center", {"floatingCenter": True, "segments": 9, "tileSize": 48}),
      ("Ring Repeat", {"segments": 12, "radialRepeat": 80, "ringCount": 4, "tileSize": 38}),
      ("Seam Glow Web", {"segments": 16, "edgeGlow": 90, "seamFeather": 30}),
      ("Center Hole Donut", {"segments": 11, "centerHole": 24, "tileSize": 60})],
     passes((kal_body, None, None)), margin=128)

# ---------------------------------------------------------------- fisheye fixer
lens_core = [
    E("lensAngle", "Lens Angle", ["Narrow", "Medium", "Wide", "Superview", "Custom"], 1),
    F("fineTune", "Fine Tune (%)", 0, -100, 100),
    F("amount", "Correction Amount (%)", 72, -200, 200),
    E("lensModel", "Lens Model", ["Polynomial", "Equidistant", "Orthographic", "Stereographic"], 0),
    F("k1", "Custom: k1", -0.28, -1.5, 1.5),
    F("k2", "Custom: k2", 0.08, -1, 1),
    F("k3", "Custom: k3", 0, -0.6, 0.6),
    F("fieldOfView", "Field Of View (deg)", 120, 40, 220),
    P("lensCenter", "Lens Center", [0.5, 0.5]),
    F("zoomScale", "Scale / Zoom (%)", 108, 40, 300),
    F("aspectRatio", "Aspect Ratio", 1, 0.4, 2.5),
    F("squeeze", "Anamorphic Squeeze (%)", 100, 40, 200),
    F("shiftX", "Shift X (px)", 0, -300, 300),
    F("shiftY", "Shift Y (px)", 0, -300, 300),
    A("rotation", "Rotation", 0),
    F("chromaticAberration", "Chromatic Aberration (px)", 2.5, 0, 40),
    F("caFalloff", "CA Falloff Power", 2, 0.5, 6),
    F("vignette", "Vignette (%)", 18, 0, 100),
    F("vignetteSize", "Vignette Size (%)", 68, 10, 150),
    F("vignetteSoftness", "Vignette Softness (%)", 55, 0, 100),
    F("cropAmount", "Crop Edges (%)", 0, 0, 60),
    F("edgeStretch", "Edge Stretch (%)", 25, 0, 100),
    F("cornerSharpness", "Corner Sharpen (%)", 20, 0, 200),
    C("backgroundColor", "Background Colour", "#000000"),
    F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
]
lens_body = r"""
vec2 lens_map(vec2 q_uv, float q_k_scale) {
    vec2 q_d = (q_uv - lensCenter) * vec2(c_aspect(), 1.0);
    q_d = fx_rot(q_d, -rotation);
    q_d.x *= aspectRatio;
    float q_r = length(q_d);
    int q_preset = int(floor(lensAngle + 0.5));
    float q_pk = q_preset == 0 ? -0.12 : q_preset == 1 ? -0.26
               : q_preset == 2 ? -0.42 : q_preset == 3 ? -0.58 : k1;
    float q_pk2 = q_preset == 4 ? k2 : q_pk * -0.3;
    float q_pk3 = q_preset == 4 ? k3 : 0.0;
    float q_amt = amount * 0.01 * (1.0 + fineTune * 0.01);
    float q_r2 = q_r * q_r;
    float q_factor;
    int q_model = int(floor(lensModel + 0.5));
    float q_fov = clamp(fieldOfView / 180.0, 0.3, 1.4);
    if (q_model == 1)
        q_factor = mix(1.0, atan(q_r * q_fov * 1.6) / max(q_r, 0.001) * 0.72,
                       clamp(q_amt, -1.0, 1.0));
    else if (q_model == 2)
        q_factor = mix(1.0, sin(min(q_r * q_fov, 1.45)) / max(q_r, 0.001) * 0.8,
                       clamp(q_amt, -1.0, 1.0));
    else if (q_model == 3)
        q_factor = mix(1.0, tan(min(q_r * q_fov * 0.7, 1.35))
                       / max(q_r, 0.001) * 0.85, clamp(q_amt, -1.0, 1.0));
    else
        q_factor = 1.0 + (q_pk * q_r2 + q_pk2 * q_r2 * q_r2
                          + q_pk3 * q_r2 * q_r2 * q_r2) * q_amt;
    q_factor *= q_k_scale;
    vec2 q_mapped = q_d * q_factor / max(zoomScale * 0.01, 0.05);
    q_mapped.x /= max(squeeze * 0.01, 0.05);
    q_mapped = fx_rot(q_mapped, rotation);
    vec2 q_out = lensCenter + q_mapped / vec2(c_aspect(), 1.0)
                 + fx_uv(vec2(shiftX, shiftY));
    if (edgeStretch > 0.1) {
        vec2 q_clamped = clamp(q_out, vec2(0.001), vec2(0.999));
        q_out = mix(q_out, q_clamped,
                    edgeStretch * 0.01
                    * step(1.0, max(abs(q_out.x - 0.5), abs(q_out.y - 0.5)) * 2.0));
    }
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_d = (uv - lensCenter) * vec2(c_aspect(), 1.0);
    float q_r = length(q_d);
    float q_ca = chromaticAberration * pow(q_r * 1.4, caFalloff) * 0.004;
    vec2 q_uv_r = lens_map(uv, 1.0 + q_ca);
    vec2 q_uv_g = lens_map(uv, 1.0);
    vec2 q_uv_b = lens_map(uv, 1.0 - q_ca);
    vec4 q_s = vec4(c_straight(q_uv_r).r, c_straight(q_uv_g).g,
                    c_straight(q_uv_b).b, c_straight(q_uv_g).a);
    if (cornerSharpness > 0.1) {
        vec4 q_blur = fx_straight(fx_blur_src(q_uv_g, 2.5, 8));
        q_s.rgb = max(q_s.rgb + (q_s.rgb - q_blur.rgb)
                      * cornerSharpness * 0.01 * smoothstep(0.3, 0.9, q_r),
                      vec3(0.0));
    }
    float q_vig = 1.0 - vignette * 0.01
        * smoothstep(vignetteSize * 0.01,
                     vignetteSize * 0.01 + vignetteSoftness * 0.01, q_r);
    q_s.rgb *= q_vig;
    vec2 q_crop_d = abs(uv - 0.5) * 2.0;
    float q_crop = 1.0 - step(1.0 - cropAmount * 0.01,
                              max(q_crop_d.x, q_crop_d.y))
                   * step(0.1, cropAmount);
    q_s.a *= q_crop;
    vec4 q_bg = vec4(backgroundColor.rgb, backgroundOpacity * 0.01);
    vec4 q_res = vec4(mix(q_bg.rgb, q_s.rgb, q_s.a),
                      max(q_s.a, q_bg.a));
    return c_final(q_res, uv);
}
"""
emit("lens-distort", "Uni.Fisheye Fixer", "Universe Utilities",
     "Corrects fisheye/wide-angle distortion (Lens Angle presets + Fine Tune); negative correction adds barrel fisheye. Polynomial/equidistant models, CA and vignette.",
     "Uni.Fisheye Fixer", "Red Giant Universe", params(lens_core),
     [("GoPro Narrow Fix", {"lensAngle": 0, "amount": 80, "zoomScale": 104}),
      ("GoPro Medium Fix", {"lensAngle": 1, "amount": 85, "zoomScale": 110}),
      ("GoPro Wide Fix", {"lensAngle": 2, "amount": 90, "zoomScale": 118, "cropAmount": 4}),
      ("Superview Flatten", {"lensAngle": 3, "amount": 95, "zoomScale": 126, "squeeze": 88}),
      ("Add Fisheye", {"amount": -85, "lensAngle": 2, "zoomScale": 92, "vignette": 38}),
      ("Extreme Barrel", {"amount": -160, "lensAngle": 3, "zoomScale": 84, "chromaticAberration": 7}),
      ("Pincushion Look", {"amount": 150, "lensModel": 0, "k1": 0.3, "lensAngle": 4, "zoomScale": 96}),
      ("Custom Lens Profile", {"lensAngle": 4, "k1": -0.34, "k2": 0.12, "k3": -0.03, "amount": 100}),
      ("Equidistant Model", {"lensModel": 1, "fieldOfView": 150, "amount": 80}),
      ("Stereographic Tiny Planet", {"lensModel": 3, "fieldOfView": 170, "amount": -60, "zoomScale": 80}),
      ("Anamorphic Fix", {"squeeze": 72, "aspectRatio": 1.25, "amount": 70, "chromaticAberration": 4}),
      ("Clean Corners", {"amount": 88, "cornerSharpness": 70, "edgeStretch": 60, "vignette": 0}),
      ("Vintage Wide", {"amount": -45, "vignette": 55, "chromaticAberration": 6, "caFalloff": 3})],
     passes((lens_body, None, None)), margin=192)

# ---------------------------------------------------------------- mirror
mir_core = [
    E("mirrorMode", "Mode", ["Single Axis", "Quad", "Horizontal", "Vertical", "Diagonal", "Four Way Tile"], 0),
    P("reflectionCenter", "Reflection Center", [0.5, 0.5]),
    A("reflectionAngle", "Reflection Angle", 90),
    F("mirrorOffset", "Mirror Offset (px)", 0, -400, 400),
    E("sourceSide", "Source Side", ["Left / Top", "Right / Bottom", "Both (Blend)"], 0),
    F("seamBlend", "Seam Blend Width (px)", 6, 0, 120),
    F("repeatWidth", "Repeat Width (%)", 100, 10, 300),
    I("tileCount", "Tile Count", 1, 1, 8),
    F("zoom", "Zoom (%)", 100, 25, 300),
    A("rotation", "Rotation", 0),
    F("sourceOffsetX", "Source Offset X (px)", 0, -400, 400),
    F("sourceOffsetY", "Source Offset Y (px)", 0, -400, 400),
    F("gapWidth", "Gap Width (px)", 0, 0, 80),
    C("gapColor", "Gap Colour", "#000000"),
    F("seamGlow", "Seam Glow (%)", 0, 0, 200),
    C("seamColor", "Seam Colour", "#FFFFFF"),
    B("flipSource", "Flip Source", False),
    F("symmetryAmount", "Symmetry Amount (%)", 100, 0, 100),
    F("centerLineWidth", "Center Line Width (px)", 0, 0, 40),
    C("centerLineColor", "Center Line Colour", "#FFFFFF"),
    F("centerLineOpacity", "Center Line Opacity (%)", 80, 0, 100),
    F("animateOffset", "Animate Offset (px/s)", 0, -200, 200),
    F("waveEdge", "Wavy Mirror Edge (px)", 0, 0, 80),
    F("waveFrequency", "Wave Edge Frequency", 6, 0.5, 40),
    F("waveSpeed", "Wave Edge Speed", 0.5, -8, 8),
    F("amount", "Amount (%)", 100, 0, 100),
]
mir_body = r"""
vec2 mir_reflect(vec2 q_uv, out float q_dist_px) {
    vec2 q_c = reflectionCenter;
    vec2 q_d = (q_uv - q_c) * aurea.region.zw;
    int q_mode = int(floor(mirrorMode + 0.5));
    float q_ang = reflectionAngle;
    if (q_mode == 2) q_ang = 0.0;
    else if (q_mode == 3) q_ang = 1.5707963;
    else if (q_mode == 4) q_ang = 0.7853981;
    vec2 q_axis = fx_dir(q_ang);
    vec2 q_normal = vec2(-q_axis.y, q_axis.x);
    float q_wave = waveEdge * sin(dot(q_d, q_axis) * waveFrequency * 0.01
                                  + aurea.time.x * waveSpeed * 6.2831);
    float q_side = dot(q_d, q_normal) - mirrorOffset
                   - animateOffset * aurea.time.x - q_wave;
    q_dist_px = abs(q_side);
    vec2 q_r = q_d;
    if (q_mode == 1 || q_mode == 5) {
        vec2 q_local = fx_rot(q_d, -q_ang);
        q_local = abs(q_local);
        if (q_mode == 5) {
            float q_tile = max(repeatWidth * 0.01 * aurea.region.w
                               / float(tileCount), 8.0);
            q_local = abs(mod(q_local, q_tile * 2.0) - q_tile);
        }
        q_r = fx_rot(q_local, q_ang);
        q_dist_px = min(abs(q_local.x), abs(q_local.y));
    } else {
        int q_src = int(floor(sourceSide + 0.5));
        float q_keep = q_src == 0 ? step(q_side, 0.0)
                     : q_src == 1 ? step(0.0, q_side) : 1.0;
        if (q_keep < 0.5) q_r = q_d - q_normal * q_side * 2.0;
    }
    q_r = fx_rot(q_r / max(zoom * 0.01, 0.05), -rotation);
    if (flipSource > 0.5) q_r.x = -q_r.x;
    q_r += vec2(sourceOffsetX, sourceOffsetY);
    float q_rep = repeatWidth * 0.01;
    vec2 q_out = q_c + fx_uv(q_r) * q_rep;
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    float q_dist;
    vec2 q_muv = mir_reflect(uv, q_dist);
    vec4 q_mir = c_straight(q_muv);
    float q_seam = smoothstep(0.0, max(seamBlend, 0.01), q_dist);
    vec4 q_sym = mix(q_orig, q_mir, mix(1.0, q_seam, 0.65));
    vec4 q_res = mix(q_orig, q_sym,
                     clamp(symmetryAmount * 0.01, 0.0, 1.0)
                     * clamp(amount * 0.01, 0.0, 1.0));
    if (gapWidth > 0.1) {
        float q_gap = 1.0 - smoothstep(gapWidth * 0.5, gapWidth * 0.5 + 1.5,
                                       q_dist);
        q_res.rgb = mix(q_res.rgb, gapColor.rgb, q_gap);
        q_res.a = max(q_res.a, q_gap);
    }
    if (seamGlow > 0.1) {
        float q_glow = exp(-q_dist / max(seamBlend, 1.0));
        q_res.rgb += seamColor.rgb * q_glow * seamGlow * 0.01;
    }
    if (centerLineWidth > 0.1) {
        float q_line = 1.0 - smoothstep(centerLineWidth * 0.5,
                                        centerLineWidth * 0.5 + 1.0, q_dist);
        q_res.rgb = mix(q_res.rgb, centerLineColor.rgb,
                        q_line * centerLineOpacity * 0.01);
        q_res.a = max(q_res.a, q_line * centerLineOpacity * 0.01);
    }
    return c_final(q_res, uv);
}
"""
emit("mirror", "Uni.Mirror", "Universe Distort",
     "Reflection across an angled axis (single, quad, diagonal, tiled) with seam blending, gap/center line, wavy mirror edge and animated offset.",
     "Uni.Mirror", "Red Giant Universe", params(mir_core),
     [("Classic Left Mirror", {"mirrorMode": 0, "reflectionAngle": 90, "sourceSide": 0}),
      ("Right Mirror", {"mirrorMode": 0, "reflectionAngle": 90, "sourceSide": 1}),
      ("Top Reflection", {"mirrorMode": 2, "sourceSide": 0, "seamBlend": 14}),
      ("Quad Symmetry", {"mirrorMode": 1, "reflectionAngle": 45, "zoom": 115}),
      ("Diagonal Fold", {"mirrorMode": 4, "sourceSide": 0, "seamGlow": 35}),
      ("Four Way Tile", {"mirrorMode": 5, "tileCount": 3, "repeatWidth": 80}),
      ("Rorschach", {"mirrorMode": 0, "reflectionAngle": 90, "seamBlend": 2, "symmetryAmount": 100}),
      ("Offset Mirror", {"mirrorOffset": 90, "sourceOffsetX": -60, "mirrorMode": 0}),
      ("Gap Split", {"gapWidth": 14, "gapColor": "#101018", "mirrorMode": 0}),
      ("Glowing Seam", {"seamGlow": 120, "seamBlend": 18, "centerLineWidth": 2}),
      ("Wavy Mirror", {"waveEdge": 26, "waveFrequency": 9, "waveSpeed": 1.2, "mirrorMode": 0}),
      ("Animated Reveal", {"animateOffset": 55, "mirrorMode": 0, "seamBlend": 24}),
      ("Soft Blend Both", {"sourceSide": 2, "seamBlend": 60, "symmetryAmount": 75})],
     passes((mir_body, None, None)), margin=128)

# ---------------------------------------------------------------- prism displacement
prism_core = [
    L("displacementSource", "Displacement Source"),
    E("sourceMode", "Source", ["Luminance Map", "Alpha (Gray)", "Alpha (Black)"], 0),
    F("glassRefraction", "Glass Refraction (px)", 46, 0, 400),
    F("refractiveIndex", "Refractive Index", 1.4, 0.5, 3),
    F("softenMap", "Soften Displacement Map (px)", 7, 0, 80),
    B("legacyMode", "Legacy Mode", False),
    F("refractionR", "Refraction: Red (%)", 115, 0, 300),
    F("refractionG", "Refraction: Green (%)", 100, 0, 300),
    F("refractionB", "Refraction: Blue (%)", 85, 0, 300),
    F("mapBlack", "Map Levels: Black (%)", 0, 0, 95),
    F("mapWhite", "Map Levels: White (%)", 100, 5, 100),
    F("mapGamma", "Map Levels: Gamma", 1, 0.2, 4),
    P("lightPosition", "Lighting: Position", [0.32, 0.28]),
    F("lightHeight", "Lighting: Height (%)", 55, 1, 200),
    C("diffuseColor", "Lighting: Diffuse Colour", "#FFFFFF"),
    F("lightIntensity", "Lighting: Intensity (%)", 45, 0, 300),
    F("specularAmount", "Lighting: Specular (%)", 55, 0, 300),
    F("specularSharpness", "Lighting: Specular Sharpness", 28, 2, 120),
    B("stretchMap", "Stretch Map to Fit", True),
    B("bicubicSampling", "Bicubic Sampling (Approx)", True),
    E("wrapMode", "Wrap Mode", ["Border", "Repeat", "Mirror", "Clamp"], 3),
    F("facetAmount", "Facet Amount (%)", 0, 0, 100),
    F("facetScale", "Facet Scale", 9, 1, 60),
    A("facetRotation", "Facet Rotation", 0),
    F("chromaticSpread", "Chromatic Spread (%)", 35, 0, 200),
    F("normalStrength", "Normal Strength (%)", 100, 0, 300),
    B("invertMap", "Invert Map", False),
    F("heightScale", "Height Scale (%)", 100, 0, 300),
    F("animateMap", "Animate Map (px/s)", 0, -200, 200),
    F("amount", "Amount (%)", 100, 0, 100),
]
prism_glsl = r"""
vec4 prism_map_sample(vec2 q_uv) {
    vec2 q_muv = stretchMap > 0.5 ? q_uv : 0.5 + (q_uv - 0.5) * 0.85;
    q_muv += fx_uv(vec2(animateMap * aurea.time.x, 0.0));
    float q_wrap = wrapMode < 0.5 ? 0.0 : wrapMode < 1.5 ? 2.0
                 : wrapMode < 2.5 ? 3.0 : 1.0;
    if (displacementSource_connected)
        return fx_straight(textureLod(displacementSource,
                                      gx_edge_uv(q_muv, q_wrap), 0.0));
    return c_straight(q_uv);
}
float prism_height(vec2 q_uv) {
    vec4 q_m = prism_map_sample(q_uv);
    int q_mode = int(floor(sourceMode + 0.5));
    float q_h = q_mode == 0 ? fx_luma(q_m.rgb)
              : q_mode == 1 ? mix(0.5, fx_luma(q_m.rgb), q_m.a)
              : fx_luma(q_m.rgb) * q_m.a;
    float q_lo = mapBlack * 0.01;
    float q_hi = max(mapWhite * 0.01, q_lo + 0.01);
    q_h = clamp((q_h - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_h = pow(q_h, 1.0 / max(mapGamma, 0.05));
    if (invertMap > 0.5) q_h = 1.0 - q_h;
    return q_h * heightScale * 0.01;
}
vec4 prism_sample_src(vec2 q_uv) {
    vec4 q_s = c_straight(q_uv);
    if (bicubicSampling > 0.5) {
        vec4 q_blur = fx_straight(fx_blur_src(q_uv, 1.6, 8));
        q_s.rgb = max(q_s.rgb + (q_s.rgb - q_blur.rgb) * 0.35, vec3(0.0));
    }
    return q_s;
}
"""
prism_body = prism_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    float q_soft = max(softenMap, 0.75);
    vec2 q_e = fx_uv(vec2(q_soft));
    vec2 q_grad = vec2(prism_height(uv + vec2(q_e.x, 0.0))
                       - prism_height(uv - vec2(q_e.x, 0.0)),
                       prism_height(uv + vec2(0.0, q_e.y))
                       - prism_height(uv - vec2(0.0, q_e.y)));
    if (facetAmount > 0.1) {
        vec2 q_fp = fx_rot((uv - 0.5) * vec2(c_aspect(), 1.0), -facetRotation)
                    * facetScale + seed;
        vec2 q_id; float q_edge;
        fx_voronoi(q_fp, q_id, q_edge);
        vec2 q_facet_n = (fx_hash2(q_id) - 0.5) * 0.9;
        q_grad = mix(q_grad, q_facet_n * length(q_grad) * 2.0
                     + q_facet_n * 0.12, facetAmount * 0.01);
    }
    vec3 q_normal = normalize(vec3(-q_grad * normalStrength * 0.01 * 2.4, 1.0));
    float q_ior = legacyMode > 0.5 ? 1.0 : refractiveIndex;
    vec2 q_base = q_grad * glassRefraction * q_ior;
    float q_spread = chromaticSpread * 0.01;
    vec3 q_chan = vec3(refractionR, refractionG, refractionB) * 0.01;
    vec2 q_off_r = q_base * q_chan.r * (1.0 + q_spread * 0.5);
    vec2 q_off_g = q_base * q_chan.g;
    vec2 q_off_b = q_base * q_chan.b * (1.0 - q_spread * 0.5);
    vec4 q_sr = prism_sample_src(uv + fx_uv(q_off_r));
    vec4 q_sg = prism_sample_src(uv + fx_uv(q_off_g));
    vec4 q_sb = prism_sample_src(uv + fx_uv(q_off_b));
    vec3 q_c = vec3(q_sr.r, q_sg.g, q_sb.b);
    float q_a = max(max(q_sr.a, q_sg.a), q_sb.a);
    vec3 q_light_dir = normalize(vec3(
        (lightPosition - uv) * vec2(c_aspect(), 1.0) * 1.6,
        lightHeight * 0.01));
    float q_diff = max(dot(q_normal, q_light_dir), 0.0);
    vec3 q_half = normalize(q_light_dir + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(max(dot(q_normal, q_half), 0.0), specularSharpness);
    float q_relief = clamp(length(q_grad) * 4.0, 0.0, 1.0);
    q_c *= 1.0 + (q_diff - 0.55) * lightIntensity * 0.01 * q_relief;
    q_c += diffuseColor.rgb * q_spec * specularAmount * 0.01 * q_relief;
    vec4 q_res = mix(q_orig, vec4(max(q_c, vec3(0.0)), q_a),
                     clamp(amount * 0.01, 0.0, 1.0));
    return c_final(q_res, uv);
}
"""
emit("prism", "Uni.Prism Displacement", "Universe Distort",
     "Glass refraction displaced by a source layer's luminance/alpha, with per-channel refraction, map levels, lighting and optional facets. Oily, opalescent looks.",
     "Uni.Prism Displacement", "Red Giant Universe", params(prism_core),
     [("Minor Refraction", {"glassRefraction": 22, "chromaticSpread": 18, "softenMap": 10}),
      ("Major Refraction", {"glassRefraction": 95, "refractiveIndex": 1.8, "chromaticSpread": 65, "softenMap": 5}),
      ("Reverse Colour", {"refractionR": 70, "refractionG": 100, "refractionB": 140, "glassRefraction": 60}),
      ("Oily Opalescent", {"glassRefraction": 70, "chromaticSpread": 110, "specularAmount": 110, "lightIntensity": 80}),
      ("Faceted Crystal", {"facetAmount": 85, "facetScale": 13, "glassRefraction": 55, "specularAmount": 130}),
      ("Soft Glass", {"glassRefraction": 34, "softenMap": 22, "normalStrength": 60, "lightIntensity": 25}),
      ("Hard Relief", {"glassRefraction": 60, "softenMap": 2, "normalStrength": 190, "heightScale": 150}),
      ("Alpha Map Gray", {"sourceMode": 1, "glassRefraction": 52}),
      ("Alpha Map Black", {"sourceMode": 2, "glassRefraction": 52, "invertMap": True}),
      ("Legacy Mode", {"legacyMode": True, "glassRefraction": 58, "chromaticSpread": 20}),
      ("Warm Light Relief", {"diffuseColor": "#FFC890", "lightIntensity": 95, "specularAmount": 90, "lightPosition": [0.25, 0.2]}),
      ("Cool Light Relief", {"diffuseColor": "#9FC4FF", "lightIntensity": 95, "specularAmount": 90, "lightPosition": [0.75, 0.25]}),
      ("Animated Map Flow", {"animateMap": 28, "glassRefraction": 48, "facetAmount": 30})],
     passes((prism_body, None, None)), margin=256)

# ---------------------------------------------------------------- wave warp
wave_core = [
    E("waveType", "Wave Type", ["Sine", "Square", "Triangle", "Sawtooth", "Circle", "Semicircle", "Uncircle", "Noise"], 0),
    F("waveHeight", "Wave Height (px)", 26, 0, 300),
    F("waveWidth", "Wave Width (px)", 120, 4, 800),
    A("direction", "Direction", 90),
    F("waveSpeed", "Wave Speed (cycles/s)", 0.7, -8, 8),
    E("pinning", "Pinning", ["None", "All Edges", "Horizontal Edges", "Vertical Edges", "Left Edge", "Right Edge", "Top Edge", "Bottom Edge"], 0),
    A("phase", "Phase", 0),
    E("antialiasing", "Antialiasing Quality", QUALITY_OPTS, 1),
    E("propagation", "Propagation", ["Linear", "Radial"], 0),
    P("waveCenter", "Wave Center", [0.5, 0.5]),
    F("waveRadius", "Radial Radius (%)", 80, 5, 250),
    F("falloff", "Falloff (%)", 35, 0, 100),
    F("parallelAmount", "Parallel Displacement (%)", 0, -200, 200),
    F("secondWaveAmount", "Second Wave Amount (%)", 0, 0, 200),
    F("secondWaveWidth", "Second Wave Width (px)", 55, 4, 500),
    F("secondWaveSpeed", "Second Wave Speed", 1.3, -8, 8),
    A("secondWaveAngle", "Second Wave Angle Offset", 90),
    F("shadingAmount", "Shading Amount (%)", 22, 0, 200),
    A("shadingAngle", "Shading Angle", 45),
    F("chromaticAmount", "Chromatic Fringe (px)", 1.5, 0, 40),
    F("amplitudeMod", "Amplitude Modulation (%)", 0, 0, 100),
    F("modScale", "Modulation Scale", 5, 0.5, 40),
    F("modSpeed", "Modulation Speed", 0.4, 0, 8),
    B("wrapPixels", "Wrap Pixels Around", False),
    F("amount", "Amount (%)", 100, 0, 100),
]
wave_body = r"""
float wave_shape(float q_x) {
    float q_t = fract(q_x);
    int q_type = int(floor(waveType + 0.5));
    if (q_type == 1) return q_t < 0.5 ? 1.0 : -1.0;
    if (q_type == 2) return abs(q_t * 2.0 - 1.0) * 2.0 - 1.0;
    if (q_type == 3) return q_t * 2.0 - 1.0;
    if (q_type == 4) return sin(q_t * 6.2831853) * 0.7
                           + sign(sin(q_t * 6.2831853)) * 0.3
                             * pow(abs(sin(q_t * 6.2831853)), 0.4);
    if (q_type == 5) return sqrt(max(1.0 - pow(q_t * 2.0 - 1.0, 2.0), 0.0))
                           * 2.0 - 1.0;
    if (q_type == 6) return (1.0 - sqrt(max(1.0 - pow(q_t * 2.0 - 1.0, 2.0),
                                           0.0))) * 2.0 - 1.0;
    if (q_type == 7) return fx_noise(vec2(q_x * 3.0, seed)) * 2.0 - 1.0;
    return sin(q_x * 6.2831853);
}
float wave_pin(vec2 q_uv) {
    int q_p = int(floor(pinning + 0.5));
    if (q_p == 0) return 1.0;
    float q_f = 0.18;
    float q_l = smoothstep(0.0, q_f, q_uv.x);
    float q_r = smoothstep(1.0, 1.0 - q_f, q_uv.x);
    float q_t = smoothstep(0.0, q_f, q_uv.y);
    float q_b = smoothstep(1.0, 1.0 - q_f, q_uv.y);
    if (q_p == 1) return min(min(q_l, q_r), min(q_t, q_b));
    if (q_p == 2) return min(q_t, q_b);
    if (q_p == 3) return min(q_l, q_r);
    if (q_p == 4) return q_l;
    if (q_p == 5) return q_r;
    if (q_p == 6) return q_t;
    return q_b;
}
vec2 wave_displace(vec2 q_uv, out float q_slope) {
    vec2 q_px = (q_uv - waveCenter) * aurea.region.zw;
    vec2 q_dirv = fx_dir(direction);
    vec2 q_perp = vec2(-q_dirv.y, q_dirv.x);
    float q_coord;
    vec2 q_disp_dir = q_perp;
    vec2 q_par_dir = q_dirv;
    if (propagation > 0.5) {
        float q_dist = length(q_px);
        q_coord = q_dist / max(waveWidth, 1.0);
        q_disp_dir = q_dist > 0.01 ? q_px / q_dist : vec2(1.0, 0.0);
        q_par_dir = vec2(-q_disp_dir.y, q_disp_dir.x);
    } else {
        q_coord = dot(q_px, q_dirv) / max(waveWidth, 1.0);
    }
    float q_phase = q_coord - aurea.time.x * waveSpeed
                    + phase / 6.2831853;
    float q_w = wave_shape(q_phase);
    float q_w2 = wave_shape(q_phase + 0.02);
    q_slope = (q_w2 - q_w) * 50.0;
    float q_env = wave_pin(q_uv);
    if (propagation > 0.5) {
        float q_dist_n = length((q_uv - waveCenter)
                                * vec2(c_aspect(), 1.0)) * 2.0;
        float q_r = max(waveRadius * 0.01, 0.01);
        q_env *= 1.0 - falloff * 0.01
            * smoothstep(q_r * 0.6, q_r * 1.3, q_dist_n);
    }
    if (amplitudeMod > 0.1) {
        float q_m = fx_fbm(q_uv * modScale * vec2(c_aspect(), 1.0)
                           + aurea.time.x * modSpeed + seed, 3);
        q_env *= mix(1.0, q_m * 1.8, amplitudeMod * 0.01);
    }
    vec2 q_disp = q_disp_dir * q_w * waveHeight
                + q_par_dir * q_w * waveHeight * parallelAmount * 0.01;
    if (secondWaveAmount > 0.1) {
        vec2 q_dir2 = fx_dir(direction + secondWaveAngle);
        float q_c2 = dot(q_px, q_dir2) / max(secondWaveWidth, 1.0)
                     - aurea.time.x * secondWaveSpeed;
        q_disp += vec2(-q_dir2.y, q_dir2.x) * sin(q_c2 * 6.2831853)
                  * waveHeight * secondWaveAmount * 0.01;
    }
    return q_disp * q_env * amount * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = c_straight(uv);
    float q_slope;
    vec2 q_disp = wave_displace(uv, q_slope);
    int q_aa = antialiasing < 0.5 ? 1 : antialiasing < 1.5 ? 2
             : antialiasing < 2.5 ? 4 : 6;
    vec4 q_sum = vec4(0.0);
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_aa) break;
        vec2 q_jitter = (fx_hash2(vec2(float(q_i), seed)) - 0.5)
                        * fx_uv(vec2(1.6));
        vec2 q_suv = uv + fx_uv(q_disp) + q_jitter;
        if (wrapPixels > 0.5) q_suv = fract(q_suv);
        vec2 q_ca = fx_uv(fx_dir(direction) * chromaticAmount
                          * clamp(q_slope, -1.0, 1.0));
        vec4 q_s = vec4(c_straight(q_suv + q_ca).r,
                        c_straight(q_suv).g,
                        c_straight(q_suv - q_ca).b,
                        c_straight(q_suv).a);
        q_sum += q_s;
    }
    vec4 q_res = q_sum / float(q_aa);
    float q_shade = 1.0 + q_slope * shadingAmount * 0.01
        * cos(shadingAngle - direction) * 0.35;
    q_res.rgb = max(q_res.rgb * q_shade, vec3(0.0));
    return c_final(q_res, uv);
}
"""
emit("wave-warp", "Uni.Wave Warp", "Universe Distort",
     "Traveling wave distortion (Sine/Square/Triangle/Sawtooth/Circle/Semicircle/Uncircle/Noise) with height, width, direction, speed, pinning, phase and radial propagation.",
     "Uni.Wave Warp", "Red Giant Universe", params(wave_core),
     [("Gentle Flag", {"waveHeight": 16, "waveWidth": 220, "direction": 90, "waveSpeed": 0.5, "pinning": 4}),
      ("Underwater", {"waveHeight": 22, "waveWidth": 150, "secondWaveAmount": 55, "chromaticAmount": 4, "shadingAmount": 35}),
      ("Square Glitch Wave", {"waveType": 1, "waveHeight": 34, "waveWidth": 90, "waveSpeed": 1.4, "antialiasing": 0}),
      ("Triangle Ripple", {"waveType": 2, "waveHeight": 28, "waveWidth": 110, "direction": 45}),
      ("Sawtooth Shear", {"waveType": 3, "waveHeight": 40, "waveWidth": 160, "parallelAmount": 60}),
      ("Circle Wave", {"waveType": 4, "waveHeight": 30, "waveWidth": 140, "shadingAmount": 50}),
      ("Radial Pond Ripple", {"propagation": 1, "waveHeight": 24, "waveWidth": 85, "waveSpeed": 1.1, "falloff": 70}),
      ("Heat Shimmer", {"waveType": 7, "waveHeight": 9, "waveWidth": 60, "amplitudeMod": 70, "modSpeed": 1.2, "chromaticAmount": 3}),
      ("Pinned Edges", {"pinning": 1, "waveHeight": 36, "waveWidth": 180}),
      ("Fast Wave", {"waveSpeed": 3.2, "waveHeight": 30, "waveWidth": 100, "antialiasing": 3}),
      ("Frozen Phase", {"waveSpeed": 0, "phase": 90, "waveHeight": 34, "waveWidth": 200}),
      ("Cross Waves", {"secondWaveAmount": 90, "secondWaveAngle": 90, "waveHeight": 26, "secondWaveWidth": 95}),
      ("Extreme Warp", {"waveHeight": 110, "waveWidth": 130, "parallelAmount": 45, "wrapPixels": True, "antialiasing": 3})],
     passes((wave_body, None, None)), margin=192)
