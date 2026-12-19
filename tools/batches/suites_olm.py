#!/usr/bin/env python3
"""OLM OpenTools (omitted by Claude). Anime compositing tools."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from suites_common import F, I, B, E, C, P, A, plug, presets13, write_plugins

V, VD, CAT = "olm", "OLM Digital", "OLM Plug-ins"
PLUGINS = []

def add(slug, name, summary, params, presets, body, margin=96):
    PLUGINS.append(plug(slug, name, V, VD, CAT, summary, params,
                        presets13(presets), body, margin=margin))

add("olm-blur", "OLM Blur",
    "Blur that melts color borders for cel animation, preserving flat "
    "color areas and line intensity.",
    [F("blurRadius", "Blur Radius (px)", 14, 0, 200),
     F("amount", "Amount (%)", 85, 0, 100),
     F("edgePreserve", "Edge Preserve (%)", 45, 0, 100),
     F("colorThreshold", "Color Threshold (%)", 28, 0, 100),
     F("iterations", "Iterations", 2, 1, 6),
     B("alphaBlur", "Blur Alpha", True),
     F("lineProtect", "Line Protect (%)", 40, 0, 100),
     F("saturationKeep", "Saturation Keep (%)", 70, 0, 150),
     E("blurShape", "Blur Shape", ["Disc", "Box", "Cross", "Diamond"], 0),
     F("aspectRatio", "Aspect Ratio (%)", 100, 10, 400)],
    [("Soft Cel", dict(blurRadius=22, edgePreserve=60)),
     ("Melt Borders", dict(blurRadius=40, colorThreshold=55, amount=100)),
     ("Light Soften", dict(blurRadius=6, amount=60)),
     ("Line Safe", dict(lineProtect=90, edgePreserve=80, blurRadius=18)),
     ("Dream Blur", dict(blurRadius=55, saturationKeep=110)),
     ("Box Melt", dict(blurShape=1, blurRadius=26)),
     ("Cross Blur", dict(blurShape=2, blurRadius=30)),
     ("Horizontal Smear", dict(aspectRatio=320, blurRadius=24)),
     ("Vertical Smear", dict(aspectRatio=28, blurRadius=24)),
     ("No Alpha Blur", dict(alphaBlur=False, blurRadius=20)),
     ("Heavy Iterations", dict(iterations=6, blurRadius=16)),
     ("Flat Keep", dict(colorThreshold=75, edgePreserve=85)),
     ("Full Melt", dict(amount=100, blurRadius=80, edgePreserve=10))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_aspect = vec2(aspectRatio * 0.01, 1.0);
    vec4 q_acc = q_src; float q_wsum = 1.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * blurRadius * sqrt(q_t);
        int q_shape = int(floor(blurShape + 0.5));
        if (q_shape == 1) q_off = (fx_hash2(vec2(float(q_i), seed)) - 0.5) * 2.0 * blurRadius;
        else if (q_shape == 2) q_off = (q_i % 2 == 0 ? vec2(q_off.x, 0.0) : vec2(0.0, q_off.y));
        else if (q_shape == 3) q_off *= 1.0 - abs(sin(q_a * 2.0)) * 0.45;
        vec4 q_s = fx_straight(fx_src(uv + fx_uv(q_off * q_aspect)));
        float q_cd = length(q_s.rgb - q_src.rgb);
        float q_w = exp(-2.0 * q_t)
                  * mix(1.0, exp(-q_cd * q_cd * 14.0), edgePreserve * 0.01)
                  * mix(1.0, smoothstep(colorThreshold * 0.01, 0.0, q_cd), 0.6);
        q_acc += q_s * q_w; q_wsum += q_w;
    }
    vec4 q_blur = q_acc / q_wsum;
    q_blur.rgb = mix(q_blur.rgb, q_blur.rgb * (0.7 + fx_luma(q_src.rgb) * 0.5),
                     saturationKeep * 0.003);
    float q_line = smoothstep(0.35, 0.05, fx_luma(q_src.rgb)) * q_src.a;
    vec3 q_col = mix(q_blur.rgb, q_src.rgb, q_line * lineProtect * 0.01);
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    float q_a = alphaBlur > 0.5 ? mix(q_src.a, q_blur.a, amount * 0.01) : q_src.a;
    float q_it = clamp(iterations, 1.0, 6.0);
    q_col = mix(q_col, q_blur.rgb, (q_it - 1.0) * 0.09 * amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""")

add("olm-directional-blur", "OLM DirectionalBlur",
    "Directional motion blur for anime that preserves color intensity, "
    "with optional noise motion lines.",
    [A("direction", "Direction", 90),
     F("blurLength", "Blur Length (px)", 42, 0, 600),
     F("amount", "Amount (%)", 90, 0, 100),
     F("noiseAmount", "Motion Line Noise (%)", 35, 0, 100),
     F("noiseScale", "Noise Scale (px)", 3, 0.5, 40),
     F("intensityKeep", "Intensity Keep (%)", 75, 0, 100),
     F("centerBias", "Center Bias (%)", 50, 0, 100),
     B("alphaBlur", "Blur Alpha", True),
     F("lineProtect", "Line Protect (%)", 30, 0, 100),
     F("falloff", "Falloff (%)", 45, 0, 100)],
    [("Speed Lines H", dict(direction=90, blurLength=90, noiseAmount=70)),
     ("Speed Lines V", dict(direction=0, blurLength=90, noiseAmount=70)),
     ("Diagonal Dash", dict(direction=45, blurLength=120)),
     ("Soft Motion", dict(blurLength=26, noiseAmount=8, falloff=80)),
     ("Extreme Smear", dict(blurLength=320, amount=100)),
     ("Clean Blur", dict(noiseAmount=0, blurLength=55)),
     ("Noisy Lines", dict(noiseAmount=100, noiseScale=1.6, blurLength=70)),
     ("Forward Bias", dict(centerBias=88, blurLength=80)),
     ("Backward Bias", dict(centerBias=12, blurLength=80)),
     ("Line Safe", dict(lineProtect=90, blurLength=48)),
     ("Intensity Max", dict(intensityKeep=100, blurLength=100)),
     ("Subtle", dict(blurLength=14, amount=65)),
     ("Reverse Direction", dict(direction=-90, blurLength=85))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_dir = fx_dir(direction);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_line_id = floor(dot(fx_px(uv), q_perp) / max(noiseScale, 0.2));
    float q_nlen = 1.0 + (fx_hash(vec2(q_line_id, seed)) - 0.5) * noiseAmount * 0.02;
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1));
        float q_pos = (q_t - centerBias * 0.01) * blurLength * q_nlen;
        float q_w = mix(1.0, exp(-abs(q_t - 0.5) * 4.0), falloff * 0.01);
        q_acc += fx_straight(fx_src(uv + fx_uv(q_dir * q_pos))) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_acc / max(q_wsum, 1e-5);
    float q_boost = 1.0 + intensityKeep * 0.004;
    q_blur.rgb *= q_boost;
    float q_line = smoothstep(0.35, 0.05, fx_luma(q_src.rgb)) * q_src.a;
    vec3 q_col = mix(q_blur.rgb, q_src.rgb, q_line * lineProtect * 0.01);
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    float q_a = alphaBlur > 0.5 ? mix(q_src.a, q_blur.a, amount * 0.01) : q_src.a;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=320)

add("olm-radial-blur", "OLM RadialBlur",
    "Radial zoom blur for anime impact frames, preserving intensity "
    "with optional noise streaks.",
    [P("center", "Center", [0.5, 0.5]),
     F("blurAmount", "Blur Amount (%)", 16, 0, 120),
     F("amount", "Amount (%)", 90, 0, 100),
     F("noiseAmount", "Streak Noise (%)", 35, 0, 100),
     F("noiseScale", "Noise Scale (deg)", 2.5, 0.2, 30),
     F("intensityKeep", "Intensity Keep (%)", 75, 0, 100),
     F("innerRadius", "Inner Radius (%)", 12, 0, 90),
     B("alphaBlur", "Blur Alpha", True),
     F("lineProtect", "Line Protect (%)", 30, 0, 100),
     F("falloff", "Falloff (%)", 45, 0, 100)],
    [("Impact Frame", dict(blurAmount=34, noiseAmount=75, innerRadius=6)),
     ("Zoom Burst", dict(blurAmount=60, amount=100)),
     ("Soft Zoom", dict(blurAmount=9, noiseAmount=5, falloff=85)),
     ("Clean Radial", dict(noiseAmount=0, blurAmount=22)),
     ("Streak Storm", dict(noiseAmount=100, noiseScale=1.2, blurAmount=30)),
     ("Off Center", dict(center=[0.28, 0.4], blurAmount=28)),
     ("Protected Center", dict(innerRadius=45, blurAmount=36)),
     ("Line Safe", dict(lineProtect=90, blurAmount=24)),
     ("Intensity Max", dict(intensityKeep=100, blurAmount=40)),
     ("Subtle", dict(blurAmount=6, amount=65)),
     ("Corner Zoom", dict(center=[0.85, 0.15], blurAmount=30)),
     ("No Alpha", dict(alphaBlur=False, blurAmount=26)),
     ("Extreme", dict(blurAmount=110, noiseAmount=60))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_rel = uv - center;
    float q_dist = length(q_rel);
    float q_ang = atan(q_rel.y, q_rel.x);
    float q_id = floor(q_ang / max(noiseScale * 0.0174533, 0.001));
    float q_nlen = 1.0 + (fx_hash(vec2(q_id, seed)) - 0.5) * noiseAmount * 0.02;
    float q_mask = smoothstep(innerRadius * 0.01, innerRadius * 0.01 + 0.18, q_dist);
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1));
        float q_s = 1.0 + (q_t - 0.5) * blurAmount * 0.01 * q_nlen * q_mask;
        float q_w = mix(1.0, exp(-abs(q_t - 0.5) * 4.0), falloff * 0.01);
        q_acc += fx_straight(fx_src(center + q_rel * q_s)) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_acc / max(q_wsum, 1e-5);
    q_blur.rgb *= 1.0 + intensityKeep * 0.004;
    float q_line = smoothstep(0.35, 0.05, fx_luma(q_src.rgb)) * q_src.a;
    vec3 q_col = mix(q_blur.rgb, q_src.rgb, q_line * lineProtect * 0.01);
    q_col = mix(q_src.rgb, q_col, amount * 0.01 * q_mask + (1.0 - q_mask) * 0.0);
    q_col = mix(q_src.rgb, q_col, q_mask);
    float q_a = alphaBlur > 0.5 ? mix(q_src.a, q_blur.a, amount * 0.01) : q_src.a;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=192)

add("olm-color-key", "OLM Color Key",
    "Key out specific flat colors from cel artwork with tolerance, "
    "softness and multiple key colors.",
    [C("keyColor1", "Key Color 1", "#FFFFFF"),
     F("tolerance1", "Tolerance 1 (%)", 18, 0, 100),
     C("keyColor2", "Key Color 2", "#00FF00"),
     F("tolerance2", "Tolerance 2 (%)", 0, 0, 100),
     C("keyColor3", "Key Color 3", "#FF00FF"),
     F("tolerance3", "Tolerance 3 (%)", 0, 0, 100),
     F("softness", "Softness (%)", 22, 0, 100),
     B("invertKey", "Invert Key", False),
     F("despill", "Despill (%)", 30, 0, 100),
     F("edgeShrink", "Edge Shrink (px)", 0, -10, 10),
     E("outputMode", "Output", ["Keyed", "Matte", "Key Color Only"], 0),
     F("amount", "Amount (%)", 100, 0, 100)],
    [("White Key", dict(keyColor1="#FFFFFF", tolerance1=22)),
     ("Green Screen Cel", dict(keyColor1="#00E600", tolerance1=38, despill=70)),
     ("Blue Key", dict(keyColor1="#0040FF", tolerance1=35, despill=60)),
     ("Black Key", dict(keyColor1="#000000", tolerance1=20)),
     ("Two Colors", dict(tolerance2=30, keyColor2="#FFD8E8")),
     ("Three Colors", dict(tolerance2=28, tolerance3=28)),
     ("Hard Key", dict(softness=2, tolerance1=30)),
     ("Soft Key", dict(softness=80, tolerance1=26)),
     ("Invert Isolate", dict(invertKey=True, tolerance1=30)),
     ("Matte View", dict(outputMode=1)),
     ("Shrink Edge", dict(edgeShrink=2.5, tolerance1=28)),
     ("Grow Edge", dict(edgeShrink=-2.5, tolerance1=28)),
     ("Skin Tone Key", dict(keyColor1="#FFD9C0", tolerance1=24))],
    r"""
float sm_keydist(vec3 q_c, vec3 q_k) {
    vec3 q_d = (q_c - q_k) * vec3(0.9, 1.1, 0.8);
    return length(q_d);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_uv = uv;
    if (abs(edgeShrink) > 0.05)
        q_uv += fx_uv(vec2(edgeShrink * 0.4)) * sign(fx_luma(fx_straight(fx_src(uv)).rgb) - 0.5);
    vec4 q_src = fx_straight(fx_src(q_uv));
    float q_soft = max(softness * 0.004, 0.004);
    float q_m = 1.0;
    q_m = min(q_m, smoothstep(tolerance1 * 0.008 - q_soft,
                              tolerance1 * 0.008 + q_soft,
                              sm_keydist(q_src.rgb, keyColor1.rgb)));
    if (tolerance2 > 0.5)
        q_m = min(q_m, smoothstep(tolerance2 * 0.008 - q_soft,
                                  tolerance2 * 0.008 + q_soft,
                                  sm_keydist(q_src.rgb, keyColor2.rgb)));
    if (tolerance3 > 0.5)
        q_m = min(q_m, smoothstep(tolerance3 * 0.008 - q_soft,
                                  tolerance3 * 0.008 + q_soft,
                                  sm_keydist(q_src.rgb, keyColor3.rgb)));
    if (invertKey > 0.5) q_m = 1.0 - q_m;
    vec3 q_col = q_src.rgb;
    float q_spill = clamp(1.0 - q_m, 0.0, 1.0) * despill * 0.01;
    q_col = mix(q_col, vec3(fx_luma(q_col)), q_spill * 0.7);
    int q_out = int(floor(outputMode + 0.5));
    if (q_out == 1) return fx_out(vec4(vec3(q_m), 1.0));
    if (q_out == 2) q_col = mix(q_col, keyColor1.rgb, 1.0 - q_m);
    float q_a = mix(q_src.a, q_src.a * q_m, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=32)

add("olm-color-keep", "OLM Color Keep",
    "Keep selected colors in color while the rest goes monochrome, "
    "for anime color isolation and recolor prep.",
    [C("keepColor1", "Keep Color 1", "#3A7BD5"),
     F("range1", "Range 1 (%)", 32, 0, 100),
     C("keepColor2", "Keep Color 2", "#E64545"),
     F("range2", "Range 2 (%)", 0, 0, 100),
     C("keepColor3", "Keep Color 3", "#FFD23A"),
     F("range3", "Range 3 (%)", 0, 0, 100),
     F("softness", "Softness (%)", 30, 0, 100),
     F("monoSaturation", "Mono Saturation (%)", 0, 0, 100),
     C("monoTint", "Mono Tint", "#B8C4D4"),
     F("keepSaturation", "Kept Saturation (%)", 115, 0, 300),
     F("keepBrightness", "Kept Brightness (%)", 105, 0, 300),
     F("amount", "Amount (%)", 100, 0, 100)],
    [("Keep Blue Hair", dict(keepColor1="#3A7BD5", range1=42)),
     ("Keep Red", dict(keepColor1="#E64545", range1=40)),
     ("Keep Skin", dict(keepColor1="#FFD9C0", range1=34)),
     ("Two Colors", dict(range2=36)),
     ("Three Colors", dict(range2=34, range3=34)),
     ("Hard Isolation", dict(softness=4, range1=38)),
     ("Soft Isolation", dict(softness=85, range1=40)),
     ("Warm Mono", dict(monoTint="#D8C0A0", monoSaturation=18)),
     ("Cool Mono", dict(monoTint="#9AB8D8", monoSaturation=15)),
     ("Punchy Keep", dict(keepSaturation=185, keepBrightness=118)),
     ("Muted Keep", dict(keepSaturation=70, monoSaturation=35)),
     ("Keep Green", dict(keepColor1="#3AD56A", range1=42)),
     ("Keep Pink", dict(keepColor1="#FF9AD5", range1=40))],
    r"""
float sm_keep(vec3 q_c, vec3 q_k, float q_range, float q_soft) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    vec3 q_khsv = fx_rgb2hsv(max(q_k, vec3(0.0)));
    float q_dh = abs(q_hsv.x - q_khsv.x);
    q_dh = min(q_dh, 1.0 - q_dh) * 2.0;
    float q_d = q_dh * 0.75 + abs(q_hsv.y - q_khsv.y) * 0.35;
    return smoothstep(q_range * 0.008 + q_soft, q_range * 0.008 - q_soft, q_d)
         * smoothstep(0.03, 0.16, q_hsv.y);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    float q_soft = max(softness * 0.003, 0.004);
    float q_m = sm_keep(q_src.rgb, keepColor1.rgb, range1, q_soft);
    if (range2 > 0.5) q_m = max(q_m, sm_keep(q_src.rgb, keepColor2.rgb, range2, q_soft));
    if (range3 > 0.5) q_m = max(q_m, sm_keep(q_src.rgb, keepColor3.rgb, range3, q_soft));
    float q_l = fx_luma(q_src.rgb);
    vec3 q_mono = mix(vec3(q_l), monoTint.rgb * (q_l * 1.6), 0.55);
    q_mono = mix(vec3(q_l), q_mono, 1.0 - monoSaturation * 0.005);
    q_mono = mix(q_mono, q_src.rgb, monoSaturation * 0.01);
    vec3 q_hsv = fx_rgb2hsv(max(q_src.rgb, vec3(0.0)));
    q_hsv.y = clamp(q_hsv.y * keepSaturation * 0.01, 0.0, 1.0);
    vec3 q_kept = fx_hsv2rgb(q_hsv) * keepBrightness * 0.01;
    vec3 q_col = mix(q_mono, q_kept, q_m);
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=16)

add("distance-gradation", "Distance Gradation",
    "Light aura gradation based on gradDistance from bright or colored "
    "areas, for anime glow and atmosphere.",
    [F("gradDistance", "Distance (px)", 60, 1, 600),
     F("amount", "Amount (%)", 75, 0, 200),
     C("gradColor", "Gradation Color", "#FFE9B8"),
     F("threshold", "Source Threshold (%)", 55, 0, 100),
     C("sourceColor", "Source Color", "#FFFFFF"),
     F("colorRange", "Color Range (%)", 0, 0, 100),
     E("falloffCurve", "Falloff", ["Smooth", "Linear", "Exponential", "Step"], 0),
     F("innerGlow", "Inner Glow (%)", 35, 0, 100),
     E("blendMode2", "Blend", ["Screen", "Add", "Normal", "Multiply"], 0),
     F("softness", "Softness (%)", 50, 0, 100),
     B("invertSource", "Invert Source", False),
     F("steps", "Gradation Steps", 0, 0, 24)],
    [("Soft Aura", dict(gradDistance=90, amount=85)),
     ("Tight Glow", dict(gradDistance=26, amount=110)),
     ("Wide Atmosphere", dict(gradDistance=240, amount=65, softness=90)),
     ("Blue Aura", dict(gradColor="#8AC8FF")),
     ("Pink Aura", dict(gradColor="#FFB7E6")),
     ("Stepped Cel", dict(steps=5, falloffCurve=3, gradDistance=110)),
     ("Exponential", dict(falloffCurve=2, gradDistance=130)),
     ("Linear Ramp", dict(falloffCurve=1, gradDistance=150)),
     ("Dark Source", dict(invertSource=True, threshold=35, gradColor="#2A3A5A")),
     ("Color Source", dict(colorRange=55, sourceColor="#FFD23A", gradColor="#FFE9A8")),
     ("Inner Only", dict(innerGlow=100, gradDistance=40)),
     ("Multiply Shade", dict(blendMode2=3, gradColor="#5A6B82", amount=80)),
     ("Subtle Haze", dict(amount=32, gradDistance=170, softness=95))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    float q_best = 1e6;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_r = gradDistance * sqrt(q_t);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_r;
        vec4 q_s = fx_straight(fx_src(uv + fx_uv(q_off)));
        float q_l = fx_luma(q_s.rgb) * q_s.a;
        float q_hit = smoothstep(threshold * 0.01 - 0.12, threshold * 0.01 + 0.12, q_l);
        if (colorRange > 0.5) {
            float q_cd = length(q_s.rgb - sourceColor.rgb);
            q_hit = max(q_hit, smoothstep(colorRange * 0.008, 0.0, q_cd) * q_s.a);
        }
        if (invertSource > 0.5) q_hit = (1.0 - q_hit) * step(0.02, q_s.a);
        if (q_hit > 0.5) q_best = min(q_best, q_r);
    }
    float q_self = smoothstep(threshold * 0.01 - 0.12, threshold * 0.01 + 0.12,
                              fx_luma(q_src.rgb) * q_src.a);
    if (invertSource > 0.5) q_self = 1.0 - q_self;
    if (q_self > 0.5) q_best = 0.0;
    float q_d = clamp(q_best / max(gradDistance, 1.0), 0.0, 1.0);
    float q_fall;
    int q_curve = int(floor(falloffCurve + 0.5));
    if (q_curve == 1) q_fall = 1.0 - q_d;
    else if (q_curve == 2) q_fall = exp(-q_d * 4.5);
    else if (q_curve == 3) q_fall = floor((1.0 - q_d) * 5.0) / 5.0;
    else q_fall = pow(1.0 - q_d, mix(1.2, 3.2, softness * 0.01));
    if (steps > 1.5) q_fall = floor(q_fall * steps + 0.5) / steps;
    q_fall *= amount * 0.01;
    q_fall = max(q_fall, q_self * innerGlow * 0.01);
    vec3 q_col;
    int q_bl = int(floor(blendMode2 + 0.5));
    if (q_bl == 1) q_col = q_src.rgb + gradColor.rgb * q_fall;
    else if (q_bl == 2) q_col = mix(q_src.rgb, gradColor.rgb, clamp(q_fall, 0.0, 1.0));
    else if (q_bl == 3) q_col = mix(q_src.rgb, q_src.rgb * gradColor.rgb * 1.6, clamp(q_fall, 0.0, 1.0));
    else q_col = q_src.rgb + gradColor.rgb * q_fall * (1.0 - clamp(q_src.rgb, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_fall, 0.0, 1.0))));
}
""", margin=320)

add("olm-smoother-v2", "OLM Smoother v2",
    "Anti-aliasing smoother for scanned line art and pixelated cel "
    "lines, color-space aware edge smoothing.",
    [F("amount", "Amount (%)", 80, 0, 100),
     F("radius", "Radius (px)", 2.2, 0.3, 16),
     F("smoothThreshold", "Edge Threshold (%)", 22, 0, 100),
     F("lineDarkness", "Line Darkness (%)", 55, 0, 100),
     B("colorAware", "Color Space Aware", True),
     F("alphaSmooth", "Alpha Smooth (%)", 60, 0, 100),
     F("iterations", "Iterations", 2, 1, 6),
     F("detailKeep", "Detail Keep (%)", 55, 0, 100),
     E("mode", "Mode", ["Smooth", "MLAA Style", "Bilateral", "Crisp"], 0),
     F("contrastRestore", "Contrast Restore (%)", 30, 0, 100)],
    [("Scanned Lines", dict(amount=90, radius=2.8, lineDarkness=70)),
     ("Pixel Art Smooth", dict(radius=3.6, amount=95, mode=1)),
     ("Light AA", dict(amount=45, radius=1.4)),
     ("Heavy Smooth", dict(amount=100, radius=5.5, iterations=4)),
     ("Crisp Lines", dict(mode=3, lineDarkness=90, detailKeep=85)),
     ("Bilateral", dict(mode=2, radius=3.2)),
     ("Alpha Only Feel", dict(alphaSmooth=100, amount=70)),
     ("Detail Keeper", dict(detailKeep=92, smoothThreshold=12)),
     ("Soft Cel", dict(radius=4.2, contrastRestore=12, amount=88)),
     ("Contrast Back", dict(contrastRestore=85, amount=90)),
     ("No Color Aware", dict(colorAware=False, radius=3)),
     ("Threshold High", dict(smoothThreshold=65, amount=85)),
     ("Maximum", dict(amount=100, radius=8, iterations=6, mode=1))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_o = fx_uv(vec2(radius));
    vec4 q_n = fx_straight(fx_src(uv + vec2(0.0, -q_o.y)));
    vec4 q_s = fx_straight(fx_src(uv + vec2(0.0, q_o.y)));
    vec4 q_e = fx_straight(fx_src(uv + vec2(q_o.x, 0.0)));
    vec4 q_w = fx_straight(fx_src(uv + vec2(-q_o.x, 0.0)));
    vec4 q_ne = fx_straight(fx_src(uv + q_o * vec2(1.0, -1.0)));
    vec4 q_sw = fx_straight(fx_src(uv + q_o * vec2(-1.0, 1.0)));
    vec4 q_nw = fx_straight(fx_src(uv - q_o));
    vec4 q_se = fx_straight(fx_src(uv + q_o));
    float q_th = smoothThreshold * 0.01;
    int q_mode = int(floor(mode + 0.5));
    vec4 q_acc = q_src; float q_wsum = 1.0;
    vec4 q_nb[8] = vec4[8](q_n, q_s, q_e, q_w, q_ne, q_sw, q_nw, q_se);
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_cd = length(q_nb[q_i].rgb - q_src.rgb)
                   + abs(q_nb[q_i].a - q_src.a) * 0.8;
        float q_wt = exp(-q_cd * q_cd * mix(6.0, 26.0, detailKeep * 0.01));
        if (q_mode == 1) q_wt = smoothstep(q_th + 0.35, q_th, q_cd) * 1.4;
        else if (q_mode == 3) q_wt *= 0.45;
        if (colorAware < 0.5) q_wt = 0.55;
        q_acc += q_nb[q_i] * q_wt; q_wsum += q_wt;
    }
    vec4 q_smooth = q_acc / q_wsum;
    float q_edge = sm_edge(uv, max(radius, 1.0));
    float q_m = clamp(amount * 0.01 * smoothstep(q_th * 0.4, q_th + 0.3, q_edge + 0.12), 0.0, 1.0);
    q_m *= clamp(iterations, 1.0, 6.0) * 0.42 + 0.35;
    vec3 q_col = mix(q_src.rgb, q_smooth.rgb, clamp(q_m, 0.0, 1.0));
    float q_line = smoothstep(0.4, 0.05, fx_luma(q_src.rgb));
    q_col *= 1.0 - q_line * lineDarkness * 0.0022;
    q_col = (q_col - vec3(0.42)) * (1.0 + contrastRestore * 0.004) + vec3(0.42);
    float q_a = mix(q_src.a, q_smooth.a, alphaSmooth * 0.01 * clamp(q_m, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=32)

add("olm-toon-dilate", "OLM Toon Dilate",
    "Dilate or erode toon shading areas and line art by color, for "
    "anime shadow expansion and line thickening.",
    [F("dilateAmount", "Dilate Amount (px)", 6, -60, 60),
     C("targetColor", "Target Color", "#2A2A33"),
     F("colorRange", "Color Range (%)", 45, 0, 100),
     F("softness", "Softness (%)", 35, 0, 100),
     E("mode", "Mode", ["Dilate Color", "Erode Color", "Dilate Alpha", "Erode Alpha"], 0),
     F("amount", "Amount (%)", 100, 0, 100),
     B("keepLines", "Keep Line Art", True),
     F("lineThreshold", "Line Threshold (%)", 30, 0, 100),
     F("cornerRound", "Corner Rounding (%)", 40, 0, 100)],
    [("Thicken Lines", dict(dilateAmount=3, mode=0, targetColor="#14141A")),
     ("Expand Shadow", dict(targetColor="#7A86A8", dilateAmount=12, colorRange=55)),
     ("Shrink Shadow", dict(mode=1, dilateAmount=10, targetColor="#7A86A8")),
     ("Grow Alpha", dict(mode=2, dilateAmount=14)),
     ("Shrink Alpha", dict(mode=3, dilateAmount=10)),
     ("Bold Outline", dict(dilateAmount=7, targetColor="#000000", colorRange=60)),
     ("Thin Lines", dict(mode=1, dilateAmount=2.5, targetColor="#14141A")),
     ("Soft Dilate", dict(softness=90, dilateAmount=16)),
     ("Hard Dilate", dict(softness=4, dilateAmount=9)),
     ("Highlight Expand", dict(targetColor="#FFF3C8", dilateAmount=10, colorRange=50)),
     ("Skin Shadow Grow", dict(targetColor="#E8A888", dilateAmount=9)),
     ("No Line Keep", dict(keepLines=False, dilateAmount=12)),
     ("Extreme Grow", dict(dilateAmount=42, mode=2))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    int q_mode = int(floor(mode + 0.5));
    float q_sign = (q_mode == 1 || q_mode == 3) ? -1.0 : 1.0;
    float q_rad = abs(dilateAmount);
    float q_best = q_sign > 0.0 ? 0.0 : 1.0;
    vec3 q_bestcol = q_src.rgb;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_rad * sqrt(q_t)
                   * (1.0 - cornerRound * 0.002 * abs(sin(q_a * 2.0)));
        vec4 q_s = fx_straight(fx_src(uv + fx_uv(q_off)));
        float q_hit;
        if (q_mode >= 2) q_hit = q_s.a;
        else {
            float q_cd = length(q_s.rgb - targetColor.rgb);
            q_hit = smoothstep(colorRange * 0.01 + softness * 0.004,
                               colorRange * 0.01 - softness * 0.004, q_cd) * q_s.a;
        }
        q_hit *= 1.0 - q_t * softness * 0.006;
        if (q_sign > 0.0 && q_hit > q_best) { q_best = q_hit; q_bestcol = q_s.rgb; }
        if (q_sign < 0.0 && q_hit < q_best) { q_best = q_hit; q_bestcol = q_s.rgb; }
    }
    float q_self;
    if (q_mode >= 2) q_self = q_src.a;
    else q_self = smoothstep(colorRange * 0.01, colorRange * 0.01 - 0.2,
                             length(q_src.rgb - targetColor.rgb)) * q_src.a;
    float q_m = q_sign > 0.0 ? clamp(q_best - q_self, 0.0, 1.0)
                             : clamp(q_self - q_best, 0.0, 1.0);
    vec3 q_col = q_src.rgb; float q_a = q_src.a;
    if (q_sign > 0.0) {
        q_col = mix(q_col, q_mode >= 2 ? q_bestcol : targetColor.rgb, q_m * amount * 0.01);
        q_a = max(q_a, q_m * amount * 0.01);
    } else {
        q_a = mix(q_a, q_a * (1.0 - q_m), amount * 0.01);
        q_col = mix(q_col, q_bestcol, q_m * 0.6 * amount * 0.01);
    }
    if (keepLines > 0.5) {
        float q_line = smoothstep(lineThreshold * 0.01 + 0.2,
                                  lineThreshold * 0.01 - 0.1,
                                  fx_luma(q_src.rgb)) * q_src.a;
        q_col = mix(q_col, q_src.rgb, q_line);
        q_a = max(q_a, q_line * q_src.a);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=128)

add("olm-kira-kira", "OLM Kira Kira",
    "Sparkly star glow generated from highlight areas, the classic "
    "anime kira-kira shimmer.",
    [F("threshold", "Highlight Threshold (%)", 62, 0, 100),
     F("amount", "Amount (%)", 85, 0, 300),
     F("starSize", "Star Size (px)", 46, 2, 300),
     F("starPoints", "Star Points", 4, 2, 12),
     A("starAngle", "Star Angle"),
     C("sparkleColor", "Sparkle Color", "#FFF6D8"),
     F("twinkleSpeed", "Twinkle Speed (Hz)", 2.4, 0, 16),
     F("twinkleAmount", "Twinkle (%)", 55, 0, 100),
     F("density", "Sparkle Density (%)", 55, 1, 100),
     F("glowAmount", "Glow (%)", 55, 0, 200),
     F("glowRadius", "Glow Radius (px)", 30, 0, 200),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Classic Kira", dict(amount=110, starSize=60, twinkleSpeed=3)),
     ("Eye Sparkle", dict(threshold=78, starSize=34, density=35)),
     ("Water Glitter", dict(threshold=48, density=90, starSize=38)),
     ("Big Stars", dict(starSize=120, amount=130, density=40)),
     ("Six Point", dict(starPoints=6, starSize=70)),
     ("Eight Point", dict(starPoints=8, starSize=80, amount=100)),
     ("Pink Kira", dict(sparkleColor="#FFC8E8")),
     ("Blue Kira", dict(sparkleColor="#B8E2FF")),
     ("Golden Kira", dict(sparkleColor="#FFD76A", glowAmount=90)),
     ("Fast Twinkle", dict(twinkleSpeed=8, twinkleAmount=95)),
     ("Still Sparkle", dict(twinkleAmount=5, amount=95)),
     ("Dense Glitter", dict(density=100, threshold=40, starSize=30)),
     ("Subtle Shine", dict(amount=38, threshold=72, glowAmount=30))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    float q_cell_size = max(starSize * 1.7, 8.0);
    vec2 q_cell = floor(q_px / q_cell_size);
    vec3 q_add = vec3(0.0); float q_alpha = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_c + seed);
            if (q_h.x > density * 0.01) continue;
            vec2 q_p = (q_c + 0.2 + q_h * 0.6) * q_cell_size;
            vec4 q_at = fx_straight(fx_src(fx_uv(q_p)));
            float q_hi = smoothstep(threshold * 0.01 - 0.08,
                                    threshold * 0.01 + 0.15,
                                    fx_luma(q_at.rgb) * q_at.a);
            if (q_hi < 0.02) continue;
            vec2 q_rel = q_px - q_p;
            float q_d = length(q_rel);
            float q_ang = atan(q_rel.y, q_rel.x) - starAngle;
            float q_spike = pow(abs(cos(q_ang * starPoints * 0.5)), 14.0);
            float q_star = q_spike * exp(-q_d / max(starSize * 0.42, 1.0))
                         + exp(-q_d / max(starSize * 0.1, 0.6)) * 1.3;
            float q_tw = 1.0 - twinkleAmount * 0.01
                       + twinkleAmount * 0.01 * (0.5 + 0.5 * sin(q_t * twinkleSpeed * 6.28 + q_h.y * 80.0));
            float q_i = q_star * q_hi * q_tw * amount * 0.012;
            q_add += sparkleColor.rgb * q_i;
            q_alpha = max(q_alpha, clamp(q_i, 0.0, 1.0));
        }
    }
    vec4 q_blur = fx_straight(fx_blur_src(uv, glowRadius, 20));
    float q_glow = smoothstep(threshold * 0.01, 1.05, fx_luma(q_blur.rgb))
                 * glowAmount * 0.008;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01) + q_add
               + sparkleColor.rgb * q_glow;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_alpha + q_glow, 0.0, 1.0))));
}
""", margin=192)

add("olm-anti-anti-alias", "OLM Anti Anti Alias",
    "Re-sharpen over-smoothed lines: restore crisp aliased edges from "
    "anti-aliased cel artwork.",
    [F("amount", "Amount (%)", 75, 0, 100),
     F("threshold", "Threshold (%)", 50, 1, 99),
     F("edgeWidth", "Edge Width (px)", 1.6, 0.3, 12),
     F("colorSteps", "Color Steps", 0, 0, 32),
     B("alphaCrisp", "Crisp Alpha", True),
     F("lineBoost", "Line Boost (%)", 40, 0, 100),
     F("haloRemove", "Halo Remove (%)", 45, 0, 100),
     E("mode", "Mode", ["Threshold", "Posterize Edge", "Deconvolve"], 0),
     F("contrast", "Contrast (%)", 35, 0, 100)],
    [("Crisp Lines", dict(amount=90, threshold=52, lineBoost=65)),
     ("Pixel Restore", dict(mode=1, colorSteps=8, amount=95)),
     ("Deconvolve", dict(mode=2, amount=85, edgeWidth=2.4)),
     ("Light Crisp", dict(amount=40, threshold=55)),
     ("Hard Threshold", dict(threshold=38, amount=100, haloRemove=80)),
     ("Soft Threshold", dict(threshold=68, amount=70)),
     ("Alpha Crisp Only", dict(alphaCrisp=True, amount=85, lineBoost=15)),
     ("No Alpha Crisp", dict(alphaCrisp=False, amount=85)),
     ("Poster Cel", dict(colorSteps=5, mode=1, contrast=60)),
     ("Halo Killer", dict(haloRemove=100, amount=90)),
     ("Wide Edge", dict(edgeWidth=4.5, amount=80)),
     ("Fine Edge", dict(edgeWidth=0.7, amount=88)),
     ("Maximum Crisp", dict(amount=100, contrast=80, lineBoost=90))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(fx_blur_src(uv, edgeWidth * 2.2, 16));
    int q_mode = int(floor(mode + 0.5));
    vec3 q_col;
    if (q_mode == 2) {
        q_col = q_src.rgb + (q_src.rgb - q_blur.rgb) * (1.2 + amount * 0.02);
    } else {
        float q_edge = sm_edge(uv, max(edgeWidth, 0.6));
        vec3 q_sharp = q_src.rgb + (q_src.rgb - q_blur.rgb) * 2.4;
        float q_th = threshold * 0.01;
        vec3 q_hard = mix(q_blur.rgb, q_sharp,
                          smoothstep(q_th - 0.25, q_th + 0.25, fx_luma(q_src.rgb)));
        q_col = mix(q_src.rgb, q_hard, clamp(q_edge * 2.2, 0.0, 1.0));
        if (q_mode == 1 && colorSteps > 1.5)
            q_col = floor(q_col * colorSteps + 0.5) / colorSteps;
    }
    if (colorSteps > 1.5 && q_mode != 1)
        q_col = mix(q_col, floor(q_col * colorSteps + 0.5) / colorSteps, 0.55);
    float q_halo = clamp(length(q_src.rgb - q_blur.rgb) * 2.0, 0.0, 1.0);
    q_col = mix(q_col, q_src.rgb, q_halo * haloRemove * 0.004);
    float q_line = smoothstep(0.42, 0.05, fx_luma(q_src.rgb));
    q_col *= 1.0 - q_line * lineBoost * 0.0035;
    q_col = (q_col - vec3(0.42)) * (1.0 + contrast * 0.005) + vec3(0.42);
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    float q_a = q_src.a;
    if (alphaCrisp > 0.5) {
        float q_hard_a = smoothstep(threshold * 0.01 - 0.18,
                                    threshold * 0.01 + 0.18, q_src.a);
        q_a = mix(q_a, q_hard_a, amount * 0.01);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=32)

add("olm-uv-map", "OLM UV Map",
    "Displace the layer by its own color channels as a UV map, or "
    "generate UV gradient maps for compositing.",
    [E("mode", "Mode", ["Displace by Color", "Show UV Map", "Gradient Warp"], 0),
     F("displaceX", "Displace X (px)", 60, -600, 600),
     F("displaceY", "Displace Y (px)", 60, -600, 600),
     E("channelX", "X Channel", ["Red", "Green", "Blue", "Luma", "Alpha"], 0),
     E("channelY", "Y Channel", ["Red", "Green", "Blue", "Luma", "Alpha"], 1),
     F("amount", "Amount (%)", 90, 0, 100),
     F("blurMap", "Blur Map (px)", 4, 0, 80),
     F("offsetX", "Offset X (%)", 0, -100, 100),
     F("offsetY", "Offset Y (%)", 0, -100, 100),
     B("wrapEdges", "Wrap Edges", False),
     F("gradientScale", "Gradient Scale (%)", 100, 10, 400),
     A("gradientAngle", "Gradient Angle")],
    [("Color Displace", dict(displaceX=110, displaceY=110)),
     ("Show UV", dict(mode=1)),
     ("Gradient Warp", dict(mode=2, displaceX=90, gradientAngle=30)),
     ("Subtle Warp", dict(displaceX=22, displaceY=22, amount=70)),
     ("Extreme Warp", dict(displaceX=340, displaceY=340, blurMap=10)),
     ("Luma Displace", dict(channelX=3, channelY=3, displaceX=140)),
     ("Alpha Displace", dict(channelX=4, channelY=4, displaceX=120)),
     ("X Only", dict(displaceY=0, displaceX=160)),
     ("Y Only", dict(displaceX=0, displaceY=160)),
     ("Smooth Map", dict(blurMap=26, displaceX=130, displaceY=130)),
     ("Wrap Warp", dict(wrapEdges=True, displaceX=200, displaceY=200)),
     ("Offset Shift", dict(offsetX=18, offsetY=-12, displaceX=70)),
     ("Fine Gradient", dict(mode=2, gradientScale=45, displaceX=60))],
    r"""
float sm_chan(vec4 q_c, float q_ch) {
    int q_i = int(floor(q_ch + 0.5));
    if (q_i == 0) return q_c.r;
    if (q_i == 1) return q_c.g;
    if (q_i == 2) return q_c.b;
    if (q_i == 3) return fx_luma(q_c.rgb);
    return q_c.a;
}
vec4 aurea_main(vec2 uv) {
    int q_mode = int(floor(mode + 0.5));
    if (q_mode == 1) {
        vec2 q_g = fx_rot(uv - 0.5, gradientAngle) * gradientScale * 0.01 + 0.5;
        return fx_out(vec4(clamp(q_g.x, 0.0, 1.0), clamp(q_g.y, 0.0, 1.0),
                           0.0, 1.0));
    }
    vec4 q_map = fx_straight(fx_blur_src(uv, blurMap, 16));
    vec2 q_disp;
    if (q_mode == 2) {
        vec2 q_g = fx_rot(uv - 0.5, gradientAngle) * gradientScale * 0.01;
        q_disp = vec2(q_g.x * displaceX, q_g.y * displaceY);
    } else {
        q_disp = vec2((sm_chan(q_map, channelX) - 0.5) * 2.0 * displaceX,
                      (sm_chan(q_map, channelY) - 0.5) * 2.0 * displaceY);
    }
    vec2 q_uv = uv + fx_uv(q_disp * amount * 0.01)
              + vec2(offsetX, offsetY) * 0.01;
    if (wrapEdges > 0.5) q_uv = fract(q_uv);
    vec4 q_c = fx_straight(fx_src(q_uv));
    vec4 q_src = fx_straight(fx_src(uv));
    q_c = mix(q_src, q_c, amount * 0.01);
    return fx_out(q_c);
}
""", margin=320)

if __name__ == "__main__":
    write_plugins(PLUGINS)
