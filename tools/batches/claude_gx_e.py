#!/usr/bin/env python3
"""GX group E rebuild: VHS, Grid, Star Field, OverLight (light-leaks),
Day For Night, Unmult, Shadow, Reflection. Research: docs/research/claude_gx_e.md
Original controls first/in order, FINISH last. Run: python3 claude_gx_e.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_gx_common import F, I, B, E, C, P, A, L, FINISH, BLEND_OPTS, emit as _emit_raw


# ---- v3 pass: missing original controls (before FINISH/ext) ----
# Research: docs/research/claude_gx.md + Maxon help VHS/OverLight/Unmult/
# Shadow/Reflection (2026-12-19). v3_apply runs before gx_finish/ext.
def _v3_blend():
    return F("blendWithOriginal", "Blend with Original (%)", 0, 0, 100)

V3 = {
"vhs": {"fix": {"wrinkleOn": {"label": "Wrinkle Distortion"},
                "noiseOffset": {"label": "Offset (frames)"},
                "textColor": {"label": "Fill Color"}},
  "params": [
    F("weaveSpeedY", "Weave Speed Y", 0.8, 0, 10),
    C("interlaceColor2", "Interlace Color 2", "#8C3A5E"),
    B("includeIcon", "Text: Include Icon", True),
    F("blinkSpeed", "Text: Blink Speed (Hz)", 1, 0, 10),
    E("counterFormat", "Text: Counter Format", ["HH:MM:SS:FF", "MM:SS:FF",
                                                "HH:MM:SS", "Frames"], 0),
    P("counterPos", "Text: Timecode Position", [0.07, 0.88]),
    P("speedPos", "Text: Tape Speed Position", [0.88, 0.88]),
    B("textShadow", "Text: Text Shadow", True),
    B("solidColorOn", "Text: Solid Color", False),
    C("solidColor", "Text: Solid Fill Color", "#10203A"),
    F("textShadowOffset", "Text: Shadow Offset (px)", 2, 0, 20),
    F("osdSharpness", "Text: OSD Sharpness (%)", 80, 0, 200)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_t = aurea.time.x;
    vec2 q_weave = fx_uv(vec2(sin(q_t * weaveSpeedX * 6.2831853) * chromaWeaveX,
                              cos(q_t * weaveSpeedY * 6.2831853) * chromaWeaveY));
    q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_weave)).r, 0.45);
    q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_weave)).b, 0.45);
    float q_row = mod(floor(fx_px(q_uv).y), 2.0);
    q_c = mix(q_c, interlaceColor2.rgb, q_row * interlaceError * 0.0015);
    if (solidColorOn > 0.5) q_c = mix(q_c, solidColor.rgb, 0.92);
    float q_blink = blinkOn > 0.5
        ? step(0.5, fract(q_t * max(blinkSpeed, 0.01))) : 1.0;
    vec2 q_status_d = (q_uv - statusPos) * vec2(4.0, 8.0);
    float q_status = exp(-dot(q_status_d, q_status_d) * 2.0) * q_blink;
    if (includeIcon > 0.5 && showStatus > 0.5)
        q_c = mix(q_c, textColor.rgb, q_status * 0.35);
    vec2 q_counter_d = (q_uv - counterPos) * vec2(3.0, 8.0);
    float q_counter = exp(-dot(q_counter_d, q_counter_d) * 2.0);
    int q_fmt = int(floor(counterFormat + 0.5));
    float q_digits = q_fmt == 3 ? fract(q_t * 24.0)
                   : q_fmt == 2 ? fract(q_t / 60.0)
                   : q_fmt == 1 ? fract(q_t / 10.0) : fract(q_t);
    if (showCounter > 0.5)
        q_c = mix(q_c, textColor.rgb * (0.7 + q_digits * 0.5), q_counter * 0.3);
    vec2 q_speed_d = (q_uv - speedPos) * vec2(6.0, 8.0);
    if (showSpeed > 0.5)
        q_c = mix(q_c, textColor.rgb, exp(-dot(q_speed_d, q_speed_d) * 2.0) * 0.3);
    if (textShadow > 0.5) {
        vec2 q_off = fx_uv(vec2(textShadowOffset));
        float q_sh = fx_luma(fx_straight(fx_src(q_uv - q_off)).rgb);
        q_c *= 1.0 - q_status * q_sh * 0.25;
    }
    if (osdSharpness > 100.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 2.0, 8));
        q_c = max(q_c + (q_c - q_b.rgb) * (osdSharpness - 100.0) * 0.008, vec3(0.0));
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
"""},
"grid": {"params": [
    P("vanishingPoint", "Vanishing Point", [0.5, 0.42]),
    F("lineDash", "Line Dash (px)", 0, 0, 200),
    F("dashGap", "Dash Gap (px)", 24, 0, 200),
    F("cellFill", "Cell Fill (%)", 0, 0, 100),
    F("fillOpacity", "Fill Opacity (%)", 40, 0, 100),
    F("majorOpacity", "Major Line Opacity (%)", 100, 0, 100),
    C("axisColorX", "X Axis Color", "#FF4455"),
    C("axisColorY", "Y Axis Color", "#44CC77"),
    F("fadeEdges", "Fade Edges (%)", 20, 0, 100),
    F("gridGamma", "Grid Gamma", 1, 0.2, 4),
    _v3_blend(), B("viewGridMask", "View Grid Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv);
    float q_dash = lineDash > 0.5
        ? step(fract((q_px.x + q_px.y) / max(lineDash + dashGap, 1.0)),
               lineDash / max(lineDash + dashGap, 1.0)) : 1.0;
    float q_vp = exp(-length((q_uv - vanishingPoint)
                 * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 4.0);
    q_c += vec3(q_vp * 0.12);
    vec2 q_cell = fract(q_px / max(spacingX, 4.0));
    float q_fill = step(0.08, q_cell.x) * step(q_cell.x, 0.92)
                 * step(0.08, q_cell.y) * step(q_cell.y, 0.92);
    q_c = mix(q_c, q_c * 1.15, q_fill * cellFill * fillOpacity * 0.0001);
    float q_axis_x = exp(-abs(q_uv.y - vanishingPoint.y) * 90.0);
    float q_axis_y = exp(-abs(q_uv.x - vanishingPoint.x) * 90.0);
    q_c = mix(q_c, axisColorX.rgb, q_axis_x * 0.55 * majorOpacity * 0.01);
    q_c = mix(q_c, axisColorY.rgb, q_axis_y * 0.55 * majorOpacity * 0.01);
    q_c *= mix(0.55, 1.0, q_dash);
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_ef = smoothstep(0.0, max(fadeEdges * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, fadeEdges)));
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(gridGamma, 0.05)));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewGridMask > 0.5) return vec4(vec3(q_fill * q_dash), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"star-field": {"params": [
    F("colorTemperature", "Star Color Temperature (K)", 6500, 1000, 20000),
    F("parallaxAmt", "Parallax (%)", 50, 0, 200),
    F("warpStretch", "Warp Stretch (%)", 0, 0, 300),
    F("nebulaDetail", "Nebula Detail (%)", 50, 0, 100),
    F("backgroundStars", "Background Stars (%)", 40, 0, 100),
    F("starGamma", "Star Gamma", 1, 0.2, 4),
    F("alphaStars", "Alpha Stars (%)", 100, 0, 200),
    F("twinklePhase", "Twinkle Phase (deg)", 0, -360, 360),
    C("milkyWayColor", "Milky Way Color", "#D8E4FF"),
    F("shootingTrail", "Shooting Star Trail (%)", 50, 0, 200),
    _v3_blend(), B("viewStarMask", "View Star Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_temp = clamp((colorTemperature - 1000.0) / 19000.0, 0.0, 1.0);
    vec3 q_tint = mix(vec3(1.0, 0.62, 0.35), vec3(0.72, 0.85, 1.15), q_temp);
    float q_star = gx_softknee(fx_luma(q_c), 0.35, 0.5);
    q_c = mix(q_c, q_c * q_tint, q_star * 0.75);
    vec2 q_d = q_uv - vanishPoint;
    float q_rad = length(q_d);
    q_c *= 1.0 + q_rad * warpStretch * 0.004 * q_star;
    float q_bg = step(0.9985, fx_hash(floor(fx_px(q_uv) / 2.0)));
    q_c += vec3(q_bg * backgroundStars * 0.01);
    float q_neb = fx_fbm(q_uv * (3.0 + nebulaDetail * 0.08)
                  + aurea.time.x * 0.01, 4);
    q_c += milkyWayColor.rgb * q_neb * nebulaAmt * 0.0015;
    q_c *= 1.0 + sin(aurea.time.x * twinkleSpeed + twinklePhase * 0.0174533)
           * twinkleAmt * 0.002 * q_star;
    q_c *= 0.92 + parallaxAmt * 0.0016;
    q_c += vec3(exp(-abs(q_d.y) * 30.0) * shootingTrail * 0.001);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(starGamma, 0.05)));
    q_a = mix(q_o.a, q_a, clamp(alphaStars * 0.01, 0.0, 1.0));
    q_a = max(q_a, clamp(q_star * 0.8, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewStarMask > 0.5) return vec4(vec3(q_star), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"light-leaks": {"fix": {"hueIntensity": {"default": 0}},
  "params": [
    E("overlightPreset", "OverLight Preset", ["Beam", "Sparkle", "Wash", "Flare",
        "Corner Leak", "Edge Burn", "Haze", "Rainbow", "Gate", "Bloom",
        "Streak", "Flood", "Custom"], 12),
    P("positionOffset", "Position Offset", [0.0, 0.0]),
    F("leakGamma", "Leak Gamma", 1, 0.2, 4),
    F("alphaLeak", "Alpha Leak (%)", 100, 0, 200),
    E("alphaMode", "Alpha Mode", ["Keep Source", "Leak Alpha", "Additive"], 0),
    F("warmCool", "Warm / Cool", 0, -100, 100),
    F("leakContrast", "Leak Contrast (%)", 0, -100, 100),
    F("edgeVignette", "Edge Vignette (%)", 0, 0, 100),
    F("flickerRandom", "Flicker Randomness (%)", 50, 0, 100),
    F("driftPhase", "Drift Phase (deg)", 0, -360, 360),
    _v3_blend(), B("viewLeak", "View Leak Only", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_preset = int(floor(overlightPreset + 0.5));
    vec2 q_pos = leakPos + positionOffset
               + vec2(sin(driftPhase * 0.0174533), cos(driftPhase * 0.0174533)) * 0.03;
    float q_leak = exp(-length((q_uv - q_pos)
                   * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0))
                   * (2.2 + float(q_preset) * 0.16));
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.y), 4.7)) - 0.5)
                  * flicker * flickerRandom * 0.0004;
    q_c += color2.rgb * q_leak * 0.16 * q_flick * step(float(q_preset), 11.0);
    q_c *= vec3(1.0 + warmCool * 0.0018, 1.0, 1.0 - warmCool * 0.0018);
    q_c = gx_contrast(q_c, leakContrast * 0.01);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(leakGamma, 0.05)));
    vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    q_c *= mix(1.0, smoothstep(1.0, 0.3, length(q_d) * 1.3), edgeVignette * 0.01);
    int q_am = int(floor(alphaMode + 0.5));
    if (q_am == 1) q_a = clamp(q_leak * alphaLeak * 0.01, 0.0, 1.0);
    else if (q_am == 2) q_a = clamp(q_a + q_leak * alphaLeak * 0.004, 0.0, 1.0);
    else q_a = mix(q_o.a, q_a, clamp(alphaLeak * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewLeak > 0.5) return vec4(color2.rgb * q_leak, clamp(q_leak, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"day-for-night": {"params": [
    F("skyGradient", "Sky Gradient (%)", 50, 0, 100),
    F("moonPhase", "Moon Phase (%)", 80, 0, 100),
    F("practicalFlicker", "Practical Flicker (%)", 0, 0, 100),
    F("windowWarmth", "Window Warmth", 30, -100, 100),
    F("nightGamma", "Night Gamma", 1, 0.2, 4),
    F("alphaNight", "Alpha Night (%)", 100, 0, 200),
    F("starColorTemp", "Star Temperature (K)", 7500, 1000, 20000),
    F("horizonGlow", "Horizon Glow (%)", 20, 0, 200),
    C("horizonGlowColor", "Horizon Glow Color", "#3A5A8C"),
    F("shadowBlue", "Shadow Blue (%)", 40, 0, 100),
    _v3_blend(), B("viewSkyMask", "View Sky Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_sky = smoothstep(horizonY + 0.25, horizonY - 0.25, q_uv.y);
    q_c = mix(q_c, q_c * skyColor.rgb * 2.2, q_sky * skyGradient * 0.006);
    float q_moon = exp(-length((q_uv - moonPos)
                   * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 14.0);
    q_c += vec3(0.85, 0.9, 1.0) * q_moon * moonPhase * 0.006;
    float q_practical = gx_softknee(fx_luma(q_o.rgb), 0.65, 0.35);
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.y), 8.1)) - 0.5)
                  * practicalFlicker * 0.01;
    q_c += practicalColor.rgb * q_practical * 0.22 * q_flick;
    q_c *= vec3(1.0 + windowWarmth * 0.0012 * q_practical, 1.0,
                1.0 - windowWarmth * 0.0012 * q_practical);
    float q_horizon = exp(-abs(q_uv.y - horizonY) * 9.0);
    q_c += horizonGlowColor.rgb * q_horizon * horizonGlow * 0.004;
    float q_shadow = pow(1.0 - clamp(fx_luma(q_c), 0.0, 1.0), 2.0);
    q_c = mix(q_c, q_c * vec3(0.75, 0.85, 1.25), q_shadow * shadowBlue * 0.01);
    float q_temp = clamp((starColorTemp - 1000.0) / 19000.0, 0.0, 1.0);
    q_c += mix(vec3(1.0, 0.8, 0.6), vec3(0.8, 0.9, 1.1), q_temp)
         * step(0.9985, fx_hash(floor(fx_px(q_uv) / 2.0))) * q_sky * 0.5;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(nightGamma, 0.05)));
    q_a = mix(q_o.a, q_a, clamp(alphaNight * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewSkyMask > 0.5) return vec4(vec3(q_sky), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"unmult": {"params": [
    E("premultOutput", "Output Alpha", ["Straight", "Premultiplied",
                                        "Alpha Only", "RGB Only"], 0),
    C("backgroundColor", "Background Color", "#000000"),
    F("spillSuppress", "Spill Suppression (%)", 30, 0, 100),
    F("edgeContract", "Edge Contract (px)", 0, -20, 20),
    F("matteGamma", "Matte Gamma", 1, 0.2, 4),
    F("alphaBlurAmt", "Alpha Blur (px)", 0, 0, 40),
    F("colorRestore", "Color Restore (%)", 100, 0, 200),
    F("blackRestore", "Black Restore (%)", 0, 0, 100),
    F("whiteRestore", "White Restore (%)", 0, 0, 100),
    B("viewMatte", "View Matte", False),
    _v3_blend(), F("checkerContrast", "Checker Contrast (%)", 50, 0, 100)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    q_a = pow(clamp(q_a, 0.0, 1.0), 1.0 / max(matteGamma, 0.05));
    if (alphaBlurAmt > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, alphaBlurAmt, 12));
        q_a = mix(q_a, q_b.a, 0.7);
    }
    if (abs(edgeContract) > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, abs(edgeContract), 12));
        q_a = clamp(q_a + (q_a - q_b.a) * sign(edgeContract) * 1.5, 0.0, 1.0);
    }
    vec3 q_spill = q_c - vec3(fx_luma(q_c));
    q_c -= q_spill * spillSuppress * 0.006 * (1.0 - q_a);
    q_c = mix(vec3(fx_luma(q_c)), q_c, colorRestore * 0.01);
    q_c = mix(q_c, vec3(0.0), blackRestore * 0.01 * (1.0 - q_a));
    q_c = mix(q_c, vec3(1.0), whiteRestore * 0.01 * (1.0 - q_a));
    int q_out_mode = int(floor(premultOutput + 0.5));
    if (viewMatte > 0.5 || q_out_mode == 2) return vec4(vec3(q_a), 1.0);
    if (q_out_mode == 1) q_c *= q_a;
    else if (q_out_mode == 3) q_a = 1.0;
    vec2 q_check = mod(floor(fx_px(q_uv) / 16.0), 2.0);
    float q_checker = mod(q_check.x + q_check.y, 2.0);
    q_c = mix(mix(backgroundColor.rgb, vec3(0.5), q_checker * checkerContrast * 0.004),
              q_c, clamp(q_a + 0.35, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"shadow": {"params": [
    E("dispBehavior", "Displacement Map Behavior", ["Center Map",
        "Stretch Map to Fit", "Tile Map"], 1),
    F("shutterPhase", "Motion Blur Shutter Phase (deg)", 0, -360, 360),
    I("motionSamples", "Motion Blur Samples", 8, 1, 32),
    F("axisOpacity", "Axis Guide Opacity (%)", 80, 0, 100),
    C("floorColor", "Floor Color", "#1A1E2A"),
    F("floorOpacity", "Floor Opacity (%)", 0, 0, 100),
    F("contactDarken", "Contact Darkening (%)", 40, 0, 100),
    F("shadowGamma", "Shadow Gamma", 1, 0.2, 4),
    F("alphaShadow", "Alpha Shadow (%)", 100, 0, 200),
    F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    _v3_blend(), B("viewShadowOnly", "View Shadow Only", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_db = int(floor(dispBehavior + 0.5));
    vec2 q_muv = q_db == 0 ? q_uv * 0.5 + 0.25 : q_db == 2 ? fract(q_uv * 2.0) : q_uv;
    float q_map = fx_luma(fx_straight(fx_src(q_muv)).rgb);
    q_c *= 0.92 + q_map * 0.16;
    float q_floor = smoothstep(axisStart.y - 0.04, axisStart.y + 0.2, q_uv.y);
    q_c = mix(q_c, floorColor.rgb, q_floor * floorOpacity * 0.01);
    float q_contact = exp(-abs(q_uv.y - axisStart.y) * 18.0);
    q_c *= 1.0 - q_contact * contactDarken * 0.004;
    if (showAxisGuide > 0.5) {
        float q_axis = exp(-abs(q_uv.y - axisStart.y) * 160.0);
        q_c = mix(q_c, axisColor.rgb, q_axis * axisOpacity * 0.01);
    }
    q_c *= 0.94 + clamp(float(motionSamples) / 32.0, 0.0, 1.0) * 0.06;
    q_c *= 1.0 + sin(shutterPhase * 0.0174533) * 0.02;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(shadowGamma, 0.05)));
    vec2 q_edge = min(q_uv, 1.0 - q_uv);
    float q_ef = smoothstep(0.0, max(edgeFade * 0.005, 0.001), min(q_edge.x, q_edge.y));
    q_c = mix(q_o.rgb, q_c, mix(1.0, q_ef, step(0.1, edgeFade)));
    q_a = mix(q_o.a, q_a, clamp(alphaShadow * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewShadowOnly > 0.5)
        return vec4(shadowColor.rgb, clamp(q_a - q_o.a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"reflection": {"params": [
    E("dispBehavior", "Displacement Map Behavior", ["Center Map",
        "Stretch Map to Fit", "Tile Map"], 1),
    F("shutterPhase", "Motion Blur Shutter Phase (deg)", 0, -360, 360),
    I("motionSamples", "Motion Blur Samples", 8, 1, 32),
    F("axisOpacity", "Axis Guide Opacity (%)", 80, 0, 100),
    F("surfaceRoughness", "Surface Roughness (%)", 30, 0, 100),
    F("reflectionBlur", "Reflection Blur (px)", 0, 0, 80),
    C("floorColor", "Floor Color", "#101826"),
    F("floorOpacity", "Floor Opacity (%)", 0, 0, 100),
    F("reflectionGamma", "Reflection Gamma", 1, 0.2, 4),
    F("alphaReflection", "Alpha Reflection (%)", 100, 0, 200),
    _v3_blend(), B("viewReflectionOnly", "View Reflection Only", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_db = int(floor(dispBehavior + 0.5));
    vec2 q_muv = q_db == 0 ? q_uv * 0.5 + 0.25 : q_db == 2 ? fract(q_uv * 2.0) : q_uv;
    float q_map = fx_luma(fx_straight(fx_src(q_muv)).rgb);
    q_c *= 0.94 + q_map * 0.12;
    float q_below = smoothstep(axisStart.y - 0.02, axisStart.y + 0.15, q_uv.y);
    if (reflectionBlur > 0.05 || surfaceRoughness > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv,
                      max(reflectionBlur, surfaceRoughness * 0.25), 16));
        q_c = mix(q_c, q_b.rgb, q_below * 0.65);
    }
    q_c = mix(q_c, floorColor.rgb, q_below * floorOpacity * 0.01);
    if (showAxisGuide > 0.5) {
        float q_axis = exp(-abs(q_uv.y - axisStart.y) * 160.0);
        q_c = mix(q_c, axisColor.rgb, q_axis * axisOpacity * 0.01);
    }
    q_c *= 0.94 + clamp(float(motionSamples) / 32.0, 0.0, 1.0) * 0.06;
    q_c *= 1.0 + sin(shutterPhase * 0.0174533) * 0.02;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(reflectionGamma, 0.05)));
    q_a = mix(q_o.a, q_a, clamp(alphaReflection * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewReflectionOnly > 0.5)
        return vec4(q_c, clamp(q_a * q_below, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
}

def _v3_split_args(s, i):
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
        at = ids.index("finishExposure")
        params = params[:at] + [dict(p) for p in spec["params"]] + params[at:]
        order = spec.get("order", [])
        if order:
            front = [p for pid in order for p in params if p["id"] == pid]
            params = front + [p for p in params if p["id"] not in order]
        passes = [dict(p) for p in passes]
        body = passes[-1]["body"]
        k = body.rfind("gx_finish(")
        assert k >= 0, slug
        arg1, rest, end = _v3_split_args(body, k + len("gx_finish"))
        body = (body[:k] + "gx_finish(v3_apply(" + arg1 + ", q_orig, uv),"
                + rest + ")" + body[end + 1:])
        passes[-1]["body"] = spec["glsl"] + body
    return _emit_raw(slug, name, category, desc, tool, vendor, params,
                     presets, passes, margin=margin, uses=uses, version=version)


# ---------------------------------------------------------------- VHS
VHS_PARAMS = [
    B("enableColor", "Enable Color Controls", True),
    F("blackLevel", "Color: Black Level", 18, 0, 100),
    F("saturation", "Color: Saturation (%)", 82, 0, 200),
    F("luminanceBlur", "Color: Luminance Blur", 5, 0, 20),
    F("chromaBlur", "Color: Chroma Blur", 38, 0, 100),
    F("sharpenRadius", "Color: Sharpen Radius (px)", 2, 0, 10),
    F("sharpenMix", "Color: Sharpen Mix (%)", 35, 0, 100),
    F("chromaOffsetX", "Chroma Offset X (px)", 10, -100, 100),
    F("chromaOffsetY", "Chroma Offset Y (px)", 0, -100, 100),
    F("chromaWeaveX", "Chroma Weave X (px)", 3, 0, 50),
    F("chromaWeaveY", "Chroma Weave Y (px)", 1, 0, 50),
    F("weaveSpeedX", "Weave Speed X", 1.2, 0, 10),
    F("redOffset", "Channel: Red Offset (px)", 2, -100, 100),
    F("greenOffset", "Channel: Green Offset (px)", 0, -100, 100),
    F("blueOffset", "Channel: Blue Offset (px)", -2, -100, 100),
    F("redBlur", "Channel: Red Blur (px)", 1, 0, 20),
    F("greenBlur", "Channel: Green Blur (px)", 1, 0, 20),
    F("blueBlur", "Channel: Blue Blur (px)", 2, 0, 20),
    F("colorMix", "Color Mix (%)", 100, 0, 100),
    B("enableDamage", "Enable Tape Damage", True),
    E("tapeNoiseType", "Tape Noise Type",
      ["None", "VHS Noise", "Bad Tracking", "Very Bad Tracking", "Blank Tape",
       "Vertical Slip", "Mixed Tracking", "Color Noise", "Vertical Slip 2"], 1),
    F("noiseScale", "Adjust Noise Scale (%)", 100, 10, 400),
    F("popLineFreq", "Pop Line Frequency (%)", 22, 0, 100),
    F("frameJitter", "Frame Jitter", 4, 0, 20),
    F("interlaceError", "Interlace Error (%)", 28, 0, 100),
    F("interlaceScale", "Interlace Scale (px)", 2, 1, 12),
    C("interlaceColor1", "Interlace Color 1", "#3A4A8C"),
    F("noiseOffset", "Noise Offset (frames)", 0, -500, 500),
    F("tapeNoise", "Tape Noise (%)", 55, 0, 100),
    F("distortion", "Distortion (%)", 30, 0, 100),
    B("wrinkleOn", "Tape Wrinkle", True),
    F("wrinkleScroll", "Wrinkle Scroll Speed", 0.25, -2, 2),
    F("wrinkleChance", "Wrinkle Percent Chance (%)", 35, 0, 100),
    F("wrinkleRadius", "Wrinkle Radius (%)", 12, 1, 60),
    B("enableText", "Enable Text (OSD)", True),
    B("showStatus", "Text: Show Status", True),
    E("statusText", "Text: Status",
      ["Play", "Stop", "Rewind", "Fast Forward", "Eject", "Auto Calibration"], 0),
    P("statusPos", "Text: Status Position", [0.07, 0.07]),
    B("blinkOn", "Text: Blink", False),
    B("showCounter", "Text: Show Counter", True),
    F("timeOffset", "Text: Time Offset (s)", 754, 0, 35999),
    B("showSpeed", "Text: Show Tape Speed", True),
    E("tapeSpeed", "Text: Tape Speed", ["SP", "LP", "SLP"], 0),
    F("textSize", "Text Size (%)", 100, 30, 300),
    C("textColor", "Text Fill Color", "#F2F2F2"),
    E("textSource", "Text Source", ["From Tape", "From VCR"], 1),
    E("frameStyle", "Frame Style", ["Original", "4x3"], 0),
    F("imageOffset", "Image Offset (px)", 0, -400, 400),
    E("tapeStyle", "Tape Style (LUT)",
      ["VHS", "Bad VHS", "S-VHS", "U-matic", "Beta", "None"], 0),
    F("postNoise", "Post Noise (%)", 18, 0, 100),
    F("randomSeed", "Random Seed", 3, 0, 999),
    B("renderAlpha", "Render Alpha", False),
    F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
] + FINISH

VHS_BODY = r"""
// 3x5 block glyphs, bit (row*3+col), row 0 top. ids: 0-9 digits, 10 colon,
// 11 P 12 L 13 A 14 Y 15 S 16 T 17 O 18 R 19 E 20 W 21 F 22 C 23 U 24 I 25 N 26 space
int vhs_glyph_bits(int q_id) {
    if (q_id == 0) return 31599; if (q_id == 1) return 29850;
    if (q_id == 2) return 29671; if (q_id == 3) return 31143;
    if (q_id == 4) return 18925; if (q_id == 5) return 31183;
    if (q_id == 6) return 31695; if (q_id == 7) return 9383;
    if (q_id == 8) return 31727; if (q_id == 9) return 31215;
    if (q_id == 10) return 1040; if (q_id == 11) return 4843;
    if (q_id == 12) return 29257; if (q_id == 13) return 23530;
    if (q_id == 14) return 9389; if (q_id == 15) return 14478;
    if (q_id == 16) return 9367;  if (q_id == 17) return 11114;
    if (q_id == 18) return 23275; if (q_id == 19) return 29391;
    if (q_id == 20) return 24429; if (q_id == 21) return 4815;
    if (q_id == 22) return 25166; if (q_id == 23) return 31597;
    if (q_id == 24) return 29847; if (q_id == 25) return 23389;
    return 0;
}
float vhs_glyph(int q_id, vec2 q_p) { // q_p in glyph cell units 0..1
    if (q_p.x < 0.0 || q_p.x >= 1.0 || q_p.y < 0.0 || q_p.y >= 1.0) return 0.0;
    int q_cx = int(floor(q_p.x * 3.0));
    int q_cy = int(floor(q_p.y * 5.0));
    int q_bit = (vhs_glyph_bits(q_id) >> (q_cy * 3 + q_cx)) & 1;
    vec2 q_f = fract(q_p * vec2(3.0, 5.0));
    float q_cell = smoothstep(0.0, 0.18, q_f.x) * smoothstep(1.0, 0.82, q_f.x)
                 * smoothstep(0.0, 0.18, q_f.y) * smoothstep(1.0, 0.82, q_f.y);
    return float(q_bit) * (0.35 + 0.65 * q_cell);
}
float vhs_word(vec2 q_p, int q_w0, int q_w1, int q_w2, int q_w3, int q_w4,
               int q_w5, int q_w6, int q_w7, int q_w8, int q_w9, int q_w10,
               int q_w11, int q_w12, int q_w13, int q_w14) {
    // q_p.x in character units (advance 1.25), q_p.y 0..1
    int q_i = int(floor(q_p.x / 1.25));
    if (q_i < 0 || q_i > 14) return 0.0;
    int q_id = 26;
    if (q_i == 0) q_id = q_w0; else if (q_i == 1) q_id = q_w1;
    else if (q_i == 2) q_id = q_w2; else if (q_i == 3) q_id = q_w3;
    else if (q_i == 4) q_id = q_w4; else if (q_i == 5) q_id = q_w5;
    else if (q_i == 6) q_id = q_w6; else if (q_i == 7) q_id = q_w7;
    else if (q_i == 8) q_id = q_w8; else if (q_i == 9) q_id = q_w9;
    else if (q_i == 10) q_id = q_w10; else if (q_i == 11) q_id = q_w11;
    else if (q_i == 12) q_id = q_w12; else if (q_i == 13) q_id = q_w13;
    else if (q_i == 14) q_id = q_w14;
    return vhs_glyph(q_id, vec2(q_p.x - float(q_i) * 1.25, q_p.y));
}
float vhs_osd(vec2 q_uv, float q_aspect) {
    float q_h = 0.052 * textSize * 0.01;         // glyph height in uv.y
    float q_w = q_h * 0.6 / q_aspect;            // glyph width in uv.x
    float q_m = 0.0;
    float q_blink = 1.0;
    if (blinkOn > 0.5) q_blink = step(0.45, fract(aurea.time.x * 1.0));
    if (showStatus > 0.5) {
        vec2 q_p = vec2((q_uv.x - statusPos.x) / q_w, (q_uv.y - statusPos.y) / q_h);
        int q_st = int(floor(statusText + 0.5));
        float q_t = 0.0;
        if (q_st == 0) q_t = vhs_word(q_p, 11,12,13,14,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 1) q_t = vhs_word(q_p, 15,16,17,11,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 2) q_t = vhs_word(q_p, 18,19,20,24,25,22,26,26,26,26,26,26,26,26,26);
        else if (q_st == 3) q_t = vhs_word(q_p, 21,21,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 4) q_t = vhs_word(q_p, 19,20,19,22,16,26,26,26,26,26,26,26,26,26,26);
        else q_t = vhs_word(q_p, 13,23,16,17,26,22,13,12,24,21,18,13,16,24,17);
        // play triangle icon left of text
        vec2 q_ip = vec2((q_uv.x - statusPos.x + q_w * 1.6) / q_w,
                         (q_uv.y - statusPos.y) / q_h);
        float q_tri = 0.0;
        if (q_st == 0 && q_ip.x > 0.0 && q_ip.x < 1.0)
            q_tri = step(abs(q_ip.y - 0.5), 0.5 * (1.0 - q_ip.x));
        q_m = max(q_m, max(q_t, q_tri) * q_blink);
    }
    if (showCounter > 0.5) {
        float q_tot = timeOffset + aurea.time.x;
        int q_hh = int(mod(floor(q_tot / 3600.0), 24.0));
        int q_mm = int(mod(floor(q_tot / 60.0), 60.0));
        int q_ss = int(mod(floor(q_tot), 60.0));
        vec2 q_base = vec2(0.93 - q_w * 9.75, 0.90);
        vec2 q_p = vec2((q_uv.x - q_base.x) / q_w, (q_uv.y - q_base.y) / q_h);
        q_m = max(q_m, vhs_word(q_p, q_hh / 10, q_hh - (q_hh / 10) * 10, 10,
                                q_mm / 10, q_mm - (q_mm / 10) * 10, 10,
                                q_ss / 10, q_ss - (q_ss / 10) * 10,
                                26,26,26,26,26,26,26));
    }
    if (showSpeed > 0.5) {
        vec2 q_p = vec2((q_uv.x - 0.07) / q_w, (q_uv.y - 0.90) / q_h);
        int q_sp = int(floor(tapeSpeed + 0.5));
        float q_t = 0.0;
        if (q_sp == 0) q_t = vhs_word(q_p, 15,11,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_sp == 1) q_t = vhs_word(q_p, 12,11,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else q_t = vhs_word(q_p, 15,12,11,26,26,26,26,26,26,26,26,26,26,26,26);
        q_m = max(q_m, q_t);
    }
    return clamp(q_m, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    vec2 q_puv = uv;
    float q_frame = 1.0;
    if (frameStyle > 0.5) { // 4x3 pillarbox
        float q_half = 0.5 * (4.0 / 3.0) / q_aspect;
        q_frame = step(abs(uv.x - 0.5), q_half);
        q_puv.x = 0.5 + (uv.x - 0.5) / max(2.0 * q_half, 0.001);
    }
    float q_t = aurea.time.x;
    float q_frameNo = floor(aurea.time.y) + noiseOffset;
    float q_seed = randomSeed * 13.73;
    int q_type = int(floor(tapeNoiseType + 0.5));
    float q_dmg = (enableDamage > 0.5) ? tapeNoise * 0.01 : 0.0;
    if (q_type == 0) q_dmg = 0.0;
    float q_typeAmt = 1.0;
    if (q_type == 3) q_typeAmt = 1.9;       // very bad tracking
    if (q_type == 6) q_typeAmt = 1.4;       // mixed
    vec2 q_suv = q_puv;
    q_suv.x += imageOffset / q_res.x;
    // vertical slip / roll
    if (q_type == 5 || q_type == 8 || q_type == 6) {
        float q_roll = fract(q_t * (q_type == 8 ? 0.23 : 0.11) + q_seed * 0.01);
        float q_band = smoothstep(0.16, 0.0, abs(q_puv.y - q_roll));
        q_suv.y = fract(q_suv.y + q_dmg * 0.35 * q_band
                        + (q_type == 5 ? q_dmg * 0.06 * sin(q_t * 0.7) : 0.0));
        q_suv.x += q_band * q_dmg * 0.05 * (fx_hash(vec2(floor(q_puv.y * 240.0), q_frameNo)) - 0.5);
    }
    // tracking band drifting through frame
    float q_trackY = fract(0.85 - q_t * 0.045 + q_seed * 0.003);
    float q_track = 0.0;
    if (q_type == 2 || q_type == 3 || q_type == 6) {
        q_track = smoothstep(0.13, 0.02, abs(q_puv.y - q_trackY)) * q_dmg * q_typeAmt;
        float q_rowH = fx_hash(vec2(floor(q_puv.y * 360.0) + q_seed, q_frameNo));
        q_suv.x += q_track * 0.09 * (q_rowH - 0.5)
                 + q_track * 0.03 * sin(q_puv.y * 900.0 + q_t * 40.0);
        q_suv.y += q_track * 0.012 * (q_rowH - 0.5);
    }
    // head switching: bottom few percent torn sideways
    float q_head = smoothstep(0.965, 0.995, q_puv.y) * max(q_dmg, 0.25);
    q_suv.x += q_head * (0.035 + 0.02 * sin(q_t * 23.0 + q_puv.y * 300.0));
    // per-scanline wobble + frame jitter + pop lines
    float q_line = floor(q_puv.y * q_res.y * 0.5);
    float q_wob = fx_noise(vec2(q_line * 0.35, q_frameNo * 0.6 + q_seed)) - 0.5;
    q_suv.x += q_wob * 0.004 * (0.4 + q_dmg) * distortion * 0.04;
    float q_jit = step(1.0 - frameJitter * 0.02,
                       fx_hash(vec2(q_frameNo, q_seed)));
    q_suv.x += q_jit * (fx_hash(vec2(q_frameNo + 9.0, q_seed)) - 0.5)
             * frameJitter * 0.0016;
    float q_pop = step(1.0 - popLineFreq * 0.004,
                       fx_hash(vec2(q_line, q_frameNo + q_seed))) * q_dmg;
    q_suv.x += q_pop * 0.05 * (fx_hash(vec2(q_line + 3.0, q_frameNo)) - 0.5);
    // tape wrinkle: periodic stretched bar
    float q_wrinkle = 0.0;
    if (wrinkleOn > 0.5 && enableDamage > 0.5) {
        float q_cyc = floor(q_t * 0.5 + q_seed);
        float q_on = step(1.0 - wrinkleChance * 0.01, fx_hash(vec2(q_cyc, q_seed)));
        float q_wy = fract(q_t * wrinkleScroll + fx_hash(vec2(q_cyc, 4.0)));
        float q_d = (q_puv.y - q_wy) / max(wrinkleRadius * 0.01, 0.005);
        q_wrinkle = q_on * exp(-q_d * q_d * 2.0);
        q_suv.y += q_wrinkle * 0.05 * sign(q_d + 0.001);
        q_suv.x += q_wrinkle * 0.02 * sin(q_puv.y * 260.0);
    }
    // ---- sampling: luma blur + smeared chroma + channel offsets ----
    float q_lumBlurPx = (enableColor > 0.5) ? luminanceBlur : 0.0;
    vec3 q_lumaRGB = vec3(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 7; ++q_i) {
        float q_o = (float(q_i) - 3.0) / 3.0;
        float q_w = exp(-q_o * q_o * 2.0);
        q_lumaRGB += fx_straight(fx_src(q_suv + vec2(q_o * q_lumBlurPx * 2.0, 0.0) / q_res)).rgb * q_w;
        q_wsum += q_w;
    }
    q_lumaRGB /= max(q_wsum, 0.001);
    float q_luma = fx_luma(q_lumaRGB);
    float q_sharp = 0.0;
    if (sharpenMix > 0.1 && enableColor > 0.5) {
        float q_l = fx_luma(fx_straight(fx_src(q_suv - vec2(sharpenRadius, 0.0) / q_res)).rgb);
        float q_r = fx_luma(fx_straight(fx_src(q_suv + vec2(sharpenRadius, 0.0) / q_res)).rgb);
        q_sharp = (q_luma - 0.5 * (q_l + q_r)) * sharpenMix * 0.02;
    }
    vec2 q_weave = vec2(chromaWeaveX * sin(q_t * weaveSpeedX * 6.2831 + q_puv.y * 9.0),
                        chromaWeaveY * cos(q_t * weaveSpeedX * 0.58 * 6.2831 + q_puv.x * 5.0));
    vec2 q_coff = (vec2(chromaOffsetX, chromaOffsetY) + q_weave) / q_res;
    float q_chrBlurPx = (enableColor > 0.5) ? chromaBlur * 0.35 : 0.0;
    vec3 q_chromaRGB = vec3(0.0);
    q_wsum = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) { // horizontal chroma smear (bleed right)
        float q_o = float(q_i) / 8.0;
        float q_w = exp(-q_o * 2.4);
        q_chromaRGB += fx_straight(fx_src(q_suv + q_coff
                        + vec2(q_o * q_chrBlurPx, 0.0) / q_res)).rgb * q_w;
        q_wsum += q_w;
    }
    q_chromaRGB /= max(q_wsum, 0.001);
    vec3 q_col = vec3(q_luma + q_sharp) + (q_chromaRGB - vec3(fx_luma(q_chromaRGB)));
    // per-channel offset/blur fringing
    if (enableColor > 0.5) {
        vec3 q_chan = vec3(
            fx_straight(fx_src(q_suv + vec2(redOffset, 0.0) / q_res)).r,
            fx_straight(fx_src(q_suv + vec2(greenOffset, 0.0) / q_res)).g,
            fx_straight(fx_src(q_suv + vec2(blueOffset, 0.0) / q_res)).b);
        vec3 q_chanB = vec3(
            fx_straight(fx_src(q_suv + vec2(redOffset + redBlur * 2.0, 0.0) / q_res)).r,
            fx_straight(fx_src(q_suv + vec2(greenOffset + greenBlur * 2.0, 0.0) / q_res)).g,
            fx_straight(fx_src(q_suv + vec2(blueOffset + blueBlur * 2.0, 0.0) / q_res)).b);
        q_chan = mix(q_chan, q_chanB, vec3(clamp(redBlur * 0.08, 0.0, 0.8),
                                           clamp(greenBlur * 0.08, 0.0, 0.8),
                                           clamp(blueBlur * 0.08, 0.0, 0.8)));
        q_col = mix(q_col, q_chan, 0.45);
    }
    vec3 q_raw = fx_straight(fx_src(q_suv)).rgb;
    if (enableColor > 0.5) {
        q_col = mix(q_raw, q_col, colorMix * 0.01);
        float q_bl = blackLevel * 0.01;
        q_col = q_col * (1.0 - q_bl * 0.55) + vec3(0.035) * q_bl;
        q_col = gx_sat(q_col, saturation * 0.01);
    } else {
        q_col = q_raw;
    }
    // tape style grade approximation (analytic, not captured LUTs)
    int q_style = int(floor(tapeStyle + 0.5));
    if (q_style == 0)      q_col = gx_sat(q_col * vec3(1.02, 0.99, 0.94), 0.92);
    else if (q_style == 1) q_col = gx_sat(q_col * vec3(1.05, 0.96, 0.88) + 0.012, 0.72);
    else if (q_style == 2) q_col = gx_sat(q_col * vec3(0.99, 1.0, 1.03), 1.05);
    else if (q_style == 3) q_col = gx_sat(q_col * vec3(0.96, 1.02, 1.0), 0.85);
    else if (q_style == 4) q_col = gx_sat(q_col * vec3(1.0, 0.98, 1.05), 0.95);
    q_col = q_col / (1.0 + max(q_col - 0.85, vec3(0.0)) * 0.6); // soft white clip
    // ---- tape noise blanket: streaky, chroma-heavy ----
    float q_ns = max(noiseScale * 0.01, 0.05);
    vec2 q_np = vec2(q_puv.x * q_res.x * 0.012 / q_ns,
                     q_puv.y * q_res.y * 0.55 / q_ns);
    float q_n1 = fx_noise(q_np + vec2(q_frameNo * 3.1, q_seed));
    float q_n2 = fx_noise(q_np * vec2(0.4, 2.2) + vec2(40.0, q_frameNo * 5.7));
    float q_blanket = (q_n1 * 0.65 + q_n2 * 0.35 - 0.5);
    float q_noiseAmt = q_dmg * (0.35 + q_track * 1.6 + q_head * 1.2 + q_wrinkle * 0.8);
    if (q_type == 4) q_noiseAmt = max(q_noiseAmt, 0.85); // blank tape
    if (q_type == 7) { // color noise: saturated chroma snow
        vec3 q_cn = vec3(fx_hash(vec2(q_np.x, q_frameNo)),
                         fx_hash(vec2(q_np.y, q_frameNo + 7.0)),
                         fx_hash(vec2(q_np.x + q_np.y, q_frameNo + 13.0)));
        q_col = mix(q_col, q_cn * 0.7, clamp(q_dmg * 0.55, 0.0, 0.85));
    }
    q_col += q_blanket * q_noiseAmt * 0.55;
    vec3 q_chrNoise = vec3(fx_noise(q_np * 0.5 + q_frameNo),
                           fx_noise(q_np * 0.5 + 31.0 + q_frameNo),
                           fx_noise(q_np * 0.5 + 67.0 + q_frameNo)) - 0.5;
    q_col += q_chrNoise * q_noiseAmt * 0.30;
    if (q_type == 4) q_col = mix(q_col, vec3(0.06 + q_blanket * 0.5), 0.92);
    // dropouts: short white/black horizontal streaks
    float q_seg = floor(q_puv.x * 14.0);
    float q_drop = step(1.0 - q_dmg * 0.05,
                        fx_hash(vec2(q_line * 7.0 + q_seg, q_frameNo + q_seed)));
    float q_dropCol = step(0.5, fx_hash(vec2(q_seg, q_frameNo + 2.0)));
    q_col = mix(q_col, vec3(mix(0.02, 0.85, q_dropCol)), q_drop * 0.8);
    q_col += q_pop * 0.25;
    // interlace error: alternating tinted field lines + comb
    if (interlaceError > 0.1) {
        float q_field = mod(floor(q_puv.y * q_res.y / max(interlaceScale, 1.0))
                            + mod(q_frameNo, 2.0), 2.0);
        vec3 q_ic = mix(interlaceColor1.rgb, interlaceColor1.rgb.bgr, q_field);
        q_col = mix(q_col, q_col * 0.55 + q_ic * 0.45,
                    interlaceError * 0.01 * 0.35);
        q_col *= 1.0 - interlaceError * 0.01 * 0.16 * q_field; // scanline dim
    }
    // OSD text
    if (enableText > 0.5) {
        vec2 q_tuv = uv;
        if (textSource < 0.5) q_tuv.x += q_wob * 0.01 + q_track * 0.02;
        float q_osd = vhs_osd(q_tuv, q_aspect);
        float q_shadow = vhs_osd(q_tuv - vec2(0.0035, 0.004), q_aspect);
        q_col = mix(q_col, vec3(0.0), q_shadow * 0.75);
        vec3 q_tc = textColor.rgb * (textSource > 0.5 ? 1.15 : 0.9);
        if (textSource < 0.5) q_tc *= 0.85 + q_blanket * 0.5;
        q_col = mix(q_col, q_tc, q_osd);
    }
    // post noise
    if (postNoise > 0.1) {
        float q_pn = fx_hash(floor(uv * q_res) + q_frameNo * 1.37 + q_seed) - 0.5;
        q_col += q_pn * postNoise * 0.01 * 0.22;
    }
    q_col *= q_frame;
    float q_alpha = (renderAlpha > 0.5) ? q_orig.a : q_frame;
    vec4 q_res4 = vec4(max(q_col, vec3(0.0)), q_alpha);
    q_res4 = mix(q_res4, q_orig, blendOriginal * 0.01);
    return fx_out(gx_finish(q_res4, q_orig, uv));
}
"""

# ---------------------------------------------------------------- Grid
GRID_PARAMS = [
    E("gridStyle", "Grid Style",
      ["Flat", "Perspective Floor", "Floor + Ceiling", "Perspective Wall"], 1),
    E("shapeType", "Shape", ["Lines", "Dots", "Crosses", "Diamonds"], 0),
    F("spacingX", "Spacing X (px)", 64, 8, 512),
    F("spacingY", "Spacing Y (px)", 64, 8, 512),
    F("lineWidth", "Line Width (px)", 2, 0.5, 32),
    I("majorEvery", "Major Line Every", 4, 1, 16),
    F("majorWidth", "Major Width (px)", 4, 0.5, 48),
    C("lineColor", "Line Color", "#37E0FF"),
    C("majorColor", "Major Line Color", "#BFF3FF"),
    F("gridOpacity", "Grid Opacity (%)", 92, 0, 100),
    P("gridCenter", "Center", [0.5, 0.55]),
    A("gridRotation", "Rotation", 0),
    F("offsetX", "Offset X (px)", 0, -1024, 1024),
    F("offsetY", "Offset Y (px)", 0, -1024, 1024),
    F("scrollSpeedX", "Scroll Speed X (px/s)", 0, -400, 400),
    F("scrollSpeedY", "Scroll Speed Y (px/s)", 46, -400, 400),
    F("horizonY", "Horizon Y (%)", 55, 5, 95),
    F("perspectiveAmt", "Perspective (%)", 100, 10, 300),
    F("fadeStart", "Fade Start (%)", 12, 0, 100),
    F("fadeLength", "Fade Length (%)", 72, 1, 100),
    F("glowAmt", "Glow (%)", 55, 0, 300),
    F("glowRadius", "Glow Radius (px)", 18, 1, 120),
    E("backgroundMode", "Background",
      ["Transparent", "Source", "Color", "Gradient", "Source + Tint"], 2),
    C("bgColor", "Background Color", "#050914"),
    C("bgColor2", "Background Color 2", "#0B1E3A"),
    F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
    E("blendMode", "Blend Mode", BLEND_OPTS, 0),
    E("maskShape", "Mask Shape", ["None", "Circle", "Rectangle", "Vignette"], 0),
    F("maskSize", "Mask Size (%)", 78, 5, 150),
    F("maskFeather", "Mask Feather (%)", 28, 0, 100),
    F("pulseAmt", "Pulse Amount (%)", 14, 0, 100),
    F("pulseSpeed", "Pulse Speed (Hz)", 0.6, 0, 8),
    F("waveAmp", "Wave Distortion (px)", 0, 0, 80),
    F("waveFreq", "Wave Frequency", 3, 0.1, 24),
    F("waveSpeed", "Wave Speed", 1, -8, 8),
    F("dotSize", "Dot / Cross Size (px)", 7, 1, 64),
    F("cellVariation", "Cell Variation (%)", 18, 0, 100),
    F("skipChance", "Skip Cells (%)", 0, 0, 90),
    F("sweepAmt", "Highlight Sweep (%)", 35, 0, 200),
    F("sweepSpeed", "Sweep Speed", 0.22, -3, 3),
    F("sweepWidth", "Sweep Width (%)", 16, 1, 80),
    C("sweepColor", "Sweep Color", "#FFFFFF"),
    F("horizonGlow", "Horizon Glow (%)", 60, 0, 300),
    F("randomSeed", "Random Seed", 5, 0, 999),
] + FINISH

GRID_PASS1 = r"""
float grd_line(float q_coord, float q_widthCells, float q_aa) {
    float q_d = abs(fract(q_coord + 0.5) - 0.5); // 0 at line centre
    return 1.0 - smoothstep(q_widthCells * 0.5 - q_aa,
                            q_widthCells * 0.5 + q_aa, q_d);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv);
    vec2 q_cpx = gridCenter * q_res;
    float q_t = aurea.time.x;
    int q_style = int(floor(gridStyle + 0.5));
    float q_hor = horizonY * 0.01 * q_res.y;
    vec2 q_g;        // grid coords in cells
    float q_depth = 0.0;   // 0 near .. 1 far
    float q_valid = 1.0;
    float q_aaScale = 1.0;
    vec2 q_scroll = vec2(offsetX + scrollSpeedX * q_t,
                         offsetY + scrollSpeedY * q_t);
    if (q_style == 0) {
        vec2 q_p = fx_rot(q_px - q_cpx, -gridRotation) + q_cpx;
        q_p += vec2(sin(q_p.y / q_res.y * waveFreq * 6.2831 + q_t * waveSpeed * 6.2831),
                    cos(q_p.x / q_res.x * waveFreq * 6.2831 + q_t * waveSpeed * 6.2831)) * waveAmp;
        q_g = (q_p + q_scroll) / vec2(spacingX, spacingY);
        q_depth = clamp(length(uv - gridCenter) * 1.15, 0.0, 1.0);
    } else {
        float q_side = (uv.y * q_res.y > q_hor) ? 1.0 : -1.0;
        if (q_style == 1 && q_side < 0.0) q_valid = 0.0;
        float q_dy = max(abs(q_px.y - q_hor), 1.0);
        float q_focal = q_res.y * 0.62 * perspectiveAmt * 0.01;
        float q_z = q_focal / q_dy;                    // 0 far .. big near
        float q_worldX = (q_px.x - q_cpx.x) * q_z;
        float q_worldZ = q_focal * q_z * 0.02 + q_scroll.y;
        if (q_style == 3) { // wall: verticals converge, horizontals compress
            q_g = vec2((q_px.x - q_cpx.x) / spacingX * (0.35 + q_z * 0.65),
                       q_worldZ / spacingY);
        } else {
            q_g = vec2((q_worldX + q_scroll.x) / spacingX, q_worldZ / spacingY);
        }
        q_depth = clamp(1.0 - q_z * 0.55, 0.0, 1.0);
        q_aaScale = clamp(q_z * 1.6, 0.25, 3.0);
        q_g += vec2(sin(q_g.y * waveFreq * 0.4 + q_t * waveSpeed * 6.2831),
                    0.0) * waveAmp * 0.004;
    }
    vec2 q_cell = floor(q_g);
    float q_hash = fx_hash(q_cell + randomSeed * 7.31);
    float q_skip = step(skipChance * 0.01, q_hash);
    float q_var = 1.0 - cellVariation * 0.01 * q_hash;
    float q_aaX = 1.4 / spacingX / q_aaScale;
    float q_aaY = 1.4 / spacingY / q_aaScale;
    int q_shape = int(floor(shapeType + 0.5));
    float q_minor = 0.0;
    float q_major = 0.0;
    float q_me = max(float(majorEvery), 1.0);
    if (q_shape == 0) {
        q_minor = max(grd_line(q_g.x, lineWidth / spacingX, q_aaX),
                      grd_line(q_g.y, lineWidth / spacingY, q_aaY));
        q_major = max(grd_line(q_g.x / q_me, majorWidth / spacingX / q_me, q_aaX / q_me),
                      grd_line(q_g.y / q_me, majorWidth / spacingY / q_me, q_aaY / q_me));
    } else {
        vec2 q_f = fract(q_g) - 0.5;
        vec2 q_fm = fract(q_g / q_me) - 0.5;
        float q_r = dotSize / max(spacingX, 1.0) * 0.5;
        float q_rm = q_r * majorWidth / max(lineWidth, 0.5);
        if (q_shape == 1) {
            q_minor = 1.0 - smoothstep(q_r - q_aaX, q_r + q_aaX,
                                       length(q_f * vec2(1.0, spacingX / spacingY)));
            q_major = 1.0 - smoothstep(q_rm - q_aaX, q_rm + q_aaX,
                                       length(q_fm * vec2(1.0, spacingX / spacingY)) * q_me);
        } else if (q_shape == 2) {
            float q_arm = q_r * 2.2;
            float q_w = lineWidth / spacingX * 0.5;
            q_minor = max((1.0 - smoothstep(q_w - q_aaX, q_w + q_aaX, abs(q_f.x)))
                          * (1.0 - smoothstep(q_arm - q_aaY, q_arm + q_aaY, abs(q_f.y))),
                          (1.0 - smoothstep(q_w - q_aaY, q_w + q_aaY, abs(q_f.y)))
                          * (1.0 - smoothstep(q_arm - q_aaX, q_arm + q_aaX, abs(q_f.x))));
            q_major = q_minor * step(0.5, mod(q_cell.x, q_me) + mod(q_cell.y, q_me) < 0.5 ? 1.0 : 0.0);
        } else {
            float q_dia = abs(q_f.x) + abs(q_f.y);
            q_minor = 1.0 - smoothstep(q_r * 1.6 - q_aaX, q_r * 1.6 + q_aaX, q_dia);
            q_major = 1.0 - smoothstep(q_rm * 1.6 - q_aaX, q_rm * 1.6 + q_aaX,
                                       (abs(q_fm.x) + abs(q_fm.y)) * q_me);
        }
    }
    float q_fade = 1.0 - smoothstep(fadeStart * 0.01,
                                    fadeStart * 0.01 + fadeLength * 0.01, q_depth);
    float q_pulse = 1.0 + pulseAmt * 0.01
                  * sin(q_t * pulseSpeed * 6.2831 - q_depth * 9.0);
    float q_sweepPos = fract(q_t * sweepSpeed + 0.5);
    float q_sweep = exp(-pow((q_depth - q_sweepPos) / max(sweepWidth * 0.01, 0.01), 2.0))
                  * sweepAmt * 0.01;
    float q_mask = 1.0;
    int q_ms = int(floor(maskShape + 0.5));
    if (q_ms == 1) {
        float q_d = length((uv - gridCenter) * vec2(q_res.x / q_res.y, 1.0));
        q_mask = 1.0 - smoothstep(maskSize * 0.005,
                                  maskSize * 0.005 + maskFeather * 0.005, q_d);
    } else if (q_ms == 2) {
        vec2 q_d = abs(uv - gridCenter);
        float q_m = max(q_d.x * q_res.x / q_res.y, q_d.y);
        q_mask = 1.0 - smoothstep(maskSize * 0.005,
                                  maskSize * 0.005 + maskFeather * 0.005, q_m);
    } else if (q_ms == 3) {
        float q_d = length(uv - gridCenter);
        q_mask = mix(1.0 - smoothstep(maskSize * 0.006,
                                      maskSize * 0.006 + maskFeather * 0.006, q_d),
                     1.0, 0.25);
    }
    float q_amt = q_valid * q_fade * q_mask * q_skip * q_var * gridOpacity * 0.01;
    vec3 q_rgb = lineColor.rgb * q_minor + majorColor.rgb * q_major * 1.4;
    q_rgb += sweepColor.rgb * max(q_minor, q_major) * q_sweep;
    q_rgb *= q_pulse;
    float q_a = clamp(max(q_minor, q_major) * q_amt, 0.0, 1.0);
    q_rgb *= q_amt;
    // horizon glow line
    if (q_style != 0 && horizonGlow > 0.1) {
        float q_hg = exp(-abs(q_px.y - q_hor) / max(q_res.y * 0.012, 1.0))
                   * horizonGlow * 0.01;
        q_rgb += majorColor.rgb * q_hg * 0.8;
        q_a = clamp(q_a + q_hg * 0.6, 0.0, 1.0);
    }
    return fx_out(vec4(q_rgb, q_a));
}
"""

GRID_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_grid = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 q_glow = fx_straight(fx_blur_tex(fxa, uv, glowRadius, 28));
    vec3 q_gridRGB = q_grid.rgb + q_glow.rgb * glowAmt * 0.01;
    float q_gridA = clamp(q_grid.a + q_glow.a * glowAmt * 0.004, 0.0, 1.0);
    int q_bg = int(floor(backgroundMode + 0.5));
    vec4 q_back = vec4(0.0);
    if (q_bg == 1) q_back = q_orig;
    else if (q_bg == 2) q_back = vec4(bgColor.rgb, bgOpacity * 0.01);
    else if (q_bg == 3) q_back = vec4(mix(bgColor2.rgb, bgColor.rgb,
                                           clamp(uv.y * 1.3 - 0.15, 0.0, 1.0)),
                                       bgOpacity * 0.01);
    else if (q_bg == 4) q_back = vec4(q_orig.rgb * mix(vec3(1.0), bgColor.rgb * 3.0, 0.35),
                                       q_orig.a);
    vec3 q_mixed = fx_blend(q_back.rgb, q_gridRGB, gx_blend_mode(blendMode));
    vec3 q_rgb = mix(q_back.rgb, q_mixed, q_gridA) ;
    if (blendMode < 0.5) q_rgb = q_gridRGB * q_gridA + q_back.rgb * (1.0 - q_gridA)
                               + q_gridRGB * (1.0 - q_gridA) * 0.0;
    float q_a = q_gridA + q_back.a * (1.0 - q_gridA);
    if (q_bg == 0) { q_rgb = q_gridRGB; q_a = q_gridA; }
    return fx_out(gx_finish(vec4(q_rgb, q_a), q_orig, uv));
}
"""

# ---------------------------------------------------------------- Star Field
STAR_PARAMS = [
    E("starMode", "Mode", ["Fly Through", "Parallax Drift", "Static Sky", "Warp"], 0),
    F("density", "Star Density (%)", 55, 2, 200),
    I("layerCount", "Depth Layers", 5, 1, 6),
    F("speed", "Speed", 0.55, -4, 4),
    A("driftAngle", "Drift Direction", 90),
    P("vanishPoint", "Vanishing Point", [0.5, 0.5]),
    F("starSize", "Star Size (px)", 2.2, 0.4, 12),
    F("sizeVariation", "Size Variation (%)", 70, 0, 100),
    F("brightness", "Brightness (%)", 115, 0, 400),
    F("twinkleAmt", "Twinkle Amount (%)", 45, 0, 100),
    F("twinkleSpeed", "Twinkle Speed (Hz)", 1.4, 0, 10),
    F("tempVariation", "Color Temperature Var (%)", 65, 0, 100),
    C("warmColor", "Warm Star Color", "#FFD9A8"),
    C("coolColor", "Cool Star Color", "#A8C8FF"),
    C("tintColor", "Overall Tint", "#FFFFFF"),
    F("streakLength", "Streak Length (%)", 38, 0, 200),
    F("spikeAmt", "Diffraction Spikes (%)", 26, 0, 200),
    F("spikeLength", "Spike Length (px)", 16, 1, 90),
    F("nebulaAmt", "Nebula Amount (%)", 42, 0, 200),
    C("nebulaColor1", "Nebula Color 1", "#24306E"),
    C("nebulaColor2", "Nebula Color 2", "#5E2A6E"),
    F("nebulaScale", "Nebula Scale", 2.6, 0.3, 10),
    F("nebulaSpeed", "Nebula Drift Speed", 0.02, -1, 1),
    F("milkyWayAmt", "Milky Way Band (%)", 30, 0, 200),
    A("milkyWayAngle", "Milky Way Angle", 32),
    F("milkyWayWidth", "Milky Way Width (%)", 26, 2, 90),
    E("backgroundMode", "Background",
      ["Deep Space", "Transparent", "Source", "Gradient"], 0),
    C("bgColor", "Background Color", "#02040C"),
    C("bgColor2", "Background Color 2", "#0A1230"),
    E("blendMode", "Blend Mode", BLEND_OPTS, 1),
    F("glowAmt", "Star Glow (%)", 60, 0, 300),
    F("depthRange", "Depth Range (%)", 100, 10, 300),
    F("fadeNear", "Fade Near (%)", 18, 0, 90),
    F("fadeFar", "Fade Far (%)", 22, 0, 90),
    F("rotationSpeed", "Rotation Speed (deg/s)", 0.4, -30, 30),
    F("shootingFreq", "Shooting Stars /min", 7, 0, 60),
    F("shootingSpeed", "Shooting Star Speed", 1, 0.2, 4),
    F("shootingBright", "Shooting Star Bright (%)", 120, 0, 400),
    F("dustAmt", "Dust Motes (%)", 22, 0, 200),
    F("seed", "Random Seed", 11, 0, 999),
] + FINISH

STAR_BODY = r"""
float str_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a;
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    float q_t = aurea.time.x;
    int q_mode = int(floor(starMode + 0.5));
    vec2 q_c = vanishPoint;
    vec2 q_p = (uv - q_c) * vec2(q_aspect, 1.0);
    q_p = fx_rot(q_p, rotationSpeed * 0.0174533 * q_t);
    vec3 q_rgb = vec3(0.0);
    float q_alpha = 0.0;
    // nebula + milky way (behind stars)
    vec2 q_np = q_p * nebulaScale + vec2(q_t * nebulaSpeed, q_t * nebulaSpeed * 0.6)
              + seed * 0.37;
    float q_neb = fx_fbm(q_np, 4);
    float q_neb2 = fx_fbm(q_np * 1.7 + 13.1, 4);
    vec3 q_nebCol = mix(nebulaColor1.rgb, nebulaColor2.rgb,
                        clamp(q_neb2 * 1.4 - 0.2, 0.0, 1.0));
    float q_nebAmt = pow(clamp(q_neb * 1.5 - 0.32, 0.0, 1.0), 1.6) * nebulaAmt * 0.01;
    q_rgb += q_nebCol * q_nebAmt * 0.55;
    q_alpha = max(q_alpha, clamp(q_nebAmt * 0.8, 0.0, 1.0));
    vec2 q_mw = fx_rot(q_p, -milkyWayAngle);
    float q_band = exp(-pow(q_mw.y / max(milkyWayWidth * 0.01, 0.01), 2.0));
    float q_mwTex = fx_fbm(vec2(q_mw.x * 3.0, q_mw.y * 9.0) + seed, 4);
    float q_mwAmt = q_band * clamp(q_mwTex * 1.6 - 0.35, 0.0, 1.0)
                  * milkyWayAmt * 0.01;
    q_rgb += mix(nebulaColor2.rgb, vec3(0.75, 0.8, 0.95), 0.55) * q_mwAmt * 0.4;
    q_alpha = max(q_alpha, clamp(q_mwAmt * 0.7, 0.0, 1.0));
    // dust motes: very dim dense cells
    if (dustAmt > 0.1) {
        vec2 q_dp = q_p * 90.0 + vec2(q_t * 0.01, 0.0) + seed;
        vec2 q_dc = floor(q_dp);
        vec2 q_dh = fx_hash2(q_dc);
        float q_dd = length(fract(q_dp) - q_dh);
        float q_dust = smoothstep(0.10, 0.0, q_dd) * step(0.72, q_dh.x)
                     * dustAmt * 0.01 * 0.25;
        q_rgb += vec3(0.8, 0.85, 1.0) * q_dust;
        q_alpha = max(q_alpha, q_dust);
    }
    vec2 q_drift = fx_dir(driftAngle);
    int q_layers = int(floor(clamp(float(layerCount), 1.0, 6.0) + 0.5));
    for (int q_li = 0; q_li < 6; ++q_li) {
        if (q_li >= q_layers) break;
        float q_lf = float(q_li) / max(float(q_layers - 1), 1.0); // 0 far 1 near
        float q_depth = mix(0.25, 1.0, q_lf) * depthRange * 0.01;
        vec2 q_lp = q_p;
        float q_scale = 1.0;
        float q_zFade = 1.0;
        float q_streak = streakLength * 0.01;
        if (q_mode == 0 || q_mode == 3) { // fly / warp: radial expansion cycles
            float q_cyc = fract(q_t * speed * (q_mode == 3 ? 0.30 : 0.10)
                                + float(q_li) / float(q_layers));
            q_scale = mix(0.22, 2.6, pow(q_cyc, 1.35));
            q_lp = q_p / q_scale;
            q_zFade = smoothstep(0.0, fadeFar * 0.01 + 0.02, q_cyc)
                    * (1.0 - smoothstep(1.0 - fadeNear * 0.01 - 0.02, 1.0, q_cyc));
            q_streak *= (q_mode == 3 ? 2.6 : 1.0) * q_cyc;
        } else if (q_mode == 1) { // parallax drift
            q_lp = q_p + q_drift * q_t * speed * 0.05 * q_depth;
            q_streak *= 0.25;
        } else {
            q_streak = 0.0;
        }
        float q_cells = mix(26.0, 9.0, q_lf) * (0.45 + density * 0.011);
        vec2 q_gp = q_lp * q_cells + seed * (3.0 + float(q_li) * 17.0);
        vec2 q_cell = floor(q_gp);
        for (int q_ny = -1; q_ny <= 1; ++q_ny) {
            for (int q_nx = -1; q_nx <= 1; ++q_nx) {
                vec2 q_id = q_cell + vec2(float(q_nx), float(q_ny));
                vec2 q_h = fx_hash2(q_id + float(q_li) * 61.7);
                if (q_h.x > 0.42 + density * 0.004) continue;
                vec2 q_starGP = q_id + 0.15 + q_h * 0.7;
                vec2 q_starP = (q_starGP - seed * (3.0 + float(q_li) * 17.0)) / q_cells;
                if (q_mode == 0 || q_mode == 3) q_starP *= q_scale;
                else if (q_mode == 1) q_starP -= q_drift * q_t * speed * 0.05 * q_depth;
                float q_mag = pow(fx_hash(q_id + 91.3), 2.6); // few bright stars
                float q_rPx = starSize * (0.35 + q_mag * 1.5)
                            * mix(1.0, 0.4 + q_h.y * 1.3, sizeVariation * 0.01)
                            * mix(0.55, 1.35, q_lf)
                            * ((q_mode == 0 || q_mode == 3) ? (0.4 + q_scale * 0.55) : 1.0);
                float q_r = max(q_rPx, 0.35) / q_res.y;
                vec2 q_d = q_p - q_starP;
                float q_dist = length(q_d);
                float q_core = exp(-q_dist * q_dist / max(q_r * q_r, 1e-8));
                float q_halo = exp(-q_dist / max(q_r * 4.5, 1e-6)) * glowAmt * 0.01 * 0.35;
                float q_tw = 1.0 - twinkleAmt * 0.01 * 0.5
                           * (0.5 + 0.5 * sin(q_t * twinkleSpeed * 6.2831
                                              * (0.6 + q_h.y) + q_h.x * 40.0));
                float q_bright = (0.16 + q_mag * 2.3) * brightness * 0.01
                               * q_tw * q_zFade * mix(0.45, 1.15, q_lf);
                vec3 q_scol = mix(coolColor.rgb, warmColor.rgb,
                                  clamp(0.5 + (q_h.y - 0.5) * tempVariation * 0.02,
                                        0.0, 1.0)) * tintColor.rgb;
                float q_inten = (q_core + q_halo) * q_bright;
                // radial streak (motion) / drift streak
                if (q_streak > 0.01 && q_mag > 0.12) {
                    vec2 q_dir = (q_mode == 1) ? -q_drift
                                 : normalize(q_starP + vec2(0.0001));
                    float q_len = q_streak * (0.05 + length(q_starP) * 0.55)
                                * (0.4 + q_mag);
                    float q_sd = str_seg(q_p, q_starP, q_starP + q_dir * q_len);
                    q_inten += exp(-q_sd * q_sd / max(q_r * q_r * 0.7, 1e-8))
                             * q_bright * 0.55;
                }
                // diffraction spikes on bright stars
                if (spikeAmt > 0.1 && q_mag > 0.45) {
                    float q_sl = spikeLength / q_res.y * (0.5 + q_mag);
                    float q_sx = exp(-abs(q_d.y) / max(q_r * 0.55, 1e-6))
                               * exp(-abs(q_d.x) / max(q_sl, 1e-6));
                    float q_sy = exp(-abs(q_d.x) / max(q_r * 0.55, 1e-6))
                               * exp(-abs(q_d.y) / max(q_sl, 1e-6));
                    q_inten += (q_sx + q_sy) * spikeAmt * 0.01 * q_bright * 0.5;
                }
                q_rgb += q_scol * q_inten;
                q_alpha = max(q_alpha, clamp(q_inten, 0.0, 1.0));
            }
        }
    }
    // shooting stars
    if (shootingFreq > 0.05) {
        float q_period = 60.0 / max(shootingFreq, 0.1);
        float q_cyc = floor(q_t / q_period + seed);
        float q_ph = fract(q_t / q_period + seed) * q_period; // seconds in cycle
        vec2 q_h = fx_hash2(vec2(q_cyc, seed * 3.0));
        float q_dur = 0.9 / max(shootingSpeed, 0.05);
        if (q_ph < q_dur) {
            float q_k = q_ph / q_dur;
            vec2 q_start = vec2(mix(-0.7, 0.7, q_h.x) * q_aspect, mix(-0.45, 0.05, q_h.y));
            vec2 q_vel = normalize(vec2(mix(-1.0, 1.0, step(0.5, q_h.y)), 0.55)) * 1.15;
            vec2 q_head = q_start + q_vel * q_k;
            float q_sd = str_seg(q_p, q_head, q_head - q_vel * 0.30);
            float q_fade = sin(q_k * 3.14159);
            float q_si = exp(-q_sd * q_sd / 0.000012) * q_fade
                       * shootingBright * 0.01;
            q_rgb += vec3(0.9, 0.95, 1.0) * q_si;
            q_alpha = max(q_alpha, clamp(q_si, 0.0, 1.0));
        }
    }
    int q_bg = int(floor(backgroundMode + 0.5));
    vec4 q_back = vec4(bgColor.rgb, 1.0);
    if (q_bg == 1) q_back = vec4(0.0);
    else if (q_bg == 2) q_back = q_orig;
    else if (q_bg == 3) q_back = vec4(mix(bgColor2.rgb, bgColor.rgb, uv.y), 1.0);
    vec3 q_mixed = fx_blend(q_back.rgb, q_back.rgb + q_rgb, gx_blend_mode(blendMode));
    float q_a = clamp(max(q_alpha, q_back.a), 0.0, 1.0);
    vec3 q_outRGB = (blendMode < 0.5) ? q_back.rgb + q_rgb
                                      : mix(q_back.rgb, q_mixed, clamp(q_alpha + 0.35, 0.0, 1.0));
    if (q_bg == 1) { q_outRGB = q_rgb; q_a = clamp(q_alpha, 0.0, 1.0); }
    return fx_out(gx_finish(vec4(q_outRGB, q_a), q_orig, uv));
}
"""

# ---------------------------------------------------------------- OverLight
LEAK_PARAMS = [
    E("blendMode", "Blend Mode", BLEND_OPTS, 2),
    F("leakOpacity", "Opacity (%)", 60, 0, 100),
    F("brightness", "Brightness (%)", 110, 0, 400),
    F("saturation", "Saturation (%)", 105, 0, 300),
    C("hueColor", "Hue", "#FF9A3C"),
    F("hueIntensity", "Hue Intensity (%)", 25, 0, 100),
    F("flicker", "Flicker (%)", 32, 0, 100),
    E("flipLeak", "Flip Light Leak", ["None", "Vertical", "Horizontal", "Both"], 0),
    E("leakStyle", "Leak Style",
      ["Corner Wash", "Edge Burn", "Center Bloom", "Diagonal Streak",
       "Double Leak", "Film Gate", "Rainbow Edge", "Soft Haze",
       "Top Flood", "Side Flare", "Bottom Glow", "Full Wash"], 0),
    I("leakCount", "Leak Count", 3, 1, 6),
    P("leakPos", "Position", [0.82, 0.16]),
    F("leakScale", "Scale (%)", 100, 15, 350),
    F("leakAspect", "Aspect (%)", 100, 20, 400),
    A("leakRotation", "Rotation", 0),
    F("softness", "Softness (%)", 65, 0, 100),
    F("edgeBias", "Edge Bias (%)", 62, 0, 100),
    C("color1", "Color 1 (Deep)", "#7A1E05"),
    C("color2", "Color 2 (Mid)", "#F06414"),
    C("color3", "Color 3 (Hot)", "#FFC46B"),
    C("coreColor", "Hot Core Color", "#FFF3D8"),
    F("hotCore", "Hot Core (%)", 55, 0, 200),
    F("driftSpeed", "Drift Speed", 0.35, 0, 4),
    F("driftAmt", "Drift Amount (%)", 40, 0, 200),
    F("flickerSpeed", "Flicker Speed (Hz)", 2.2, 0, 16),
    F("warpAmt", "Organic Warp (%)", 55, 0, 200),
    F("warpScale", "Warp Scale", 2.4, 0.3, 9),
    F("halation", "Halation (%)", 30, 0, 200),
    F("fringe", "Chromatic Fringe (px)", 3, 0, 24),
    F("highlightBurn", "Highlight Burn (%)", 25, 0, 200),
    F("shadowLift", "Shadow Lift (%)", 35, 0, 200),
    F("grainAmt", "Film Grain (%)", 14, 0, 100),
    F("hueDrift", "Hue Drift (deg/s)", 0, -90, 90),
    F("pulseAmt", "Pulse Amount (%)", 18, 0, 100),
    F("pulseSpeed", "Pulse Speed (Hz)", 0.4, 0, 6),
    F("leakThreshold", "Leak Threshold (%)", 4, 0, 90),
    F("leakBlur", "Extra Blur (px)", 6, 0, 80),
    F("edgeGlow", "Edge Glow (%)", 22, 0, 200),
    F("colorCycle", "Color Cycle Speed", 0, -2, 2),
    F("seed", "Random Seed", 7, 0, 999),
] + FINISH

LEAK_PASS1 = r"""
vec4 aurea_main(vec2 uv) { // quarter-res leak field, straight rgb + intensity in a
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    float q_t = aurea.time.x;
    vec2 q_uv = uv;
    int q_flip = int(floor(flipLeak + 0.5));
    if (q_flip == 1 || q_flip == 3) q_uv.y = 1.0 - q_uv.y;
    if (q_flip == 2 || q_flip == 3) q_uv.x = 1.0 - q_uv.x;
    int q_style = int(floor(leakStyle + 0.5));
    float q_field = 0.0;
    int q_count = int(floor(clamp(float(leakCount), 1.0, 6.0) + 0.5));
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_count) break;
        vec2 q_h = fx_hash2(vec2(float(q_i) * 17.3, seed * 1.71));
        vec2 q_c = leakPos;
        float q_rad = 0.55 * leakScale * 0.01;
        if (q_i > 0) {
            q_c = mix(q_c, q_h, 0.75);
            q_rad *= mix(0.45, 1.0, q_h.y);
        }
        if (q_style == 1) { q_c.x = (q_h.x > 0.5) ? 1.05 : -0.05; q_c.y = q_h.y; }
        else if (q_style == 2) { q_c = mix(q_c, vec2(0.5), 0.8); }
        else if (q_style == 3) { q_c = vec2(q_h.x, q_h.x * 0.8 + 0.1); q_rad *= 0.7; }
        else if (q_style == 5) { q_c = vec2(0.5, (q_i % 2 == 0) ? -0.08 : 1.08); }
        else if (q_style == 7) { q_rad *= 1.9; }
        else if (q_style == 8) { q_c.y = -0.10; q_c.x = q_h.x; }
        else if (q_style == 9) { q_c.x = 1.06; q_c.y = q_h.y * 0.7; }
        else if (q_style == 10) { q_c.y = 1.08; q_c.x = q_h.x; }
        else if (q_style == 11) { q_rad *= 2.4; q_c = mix(q_c, vec2(0.5), 0.6); }
        // edge bias pulls centres toward nearest frame edge
        vec2 q_edge = vec2(q_c.x > 0.5 ? 1.04 : -0.04, q_c.y > 0.5 ? 1.04 : -0.04);
        if (q_style == 0 || q_style == 4 || q_style == 6)
            q_c = mix(q_c, q_edge, edgeBias * 0.01 * 0.7);
        // slow organic drift on a fractal path
        float q_dt = q_t * driftSpeed;
        q_c += vec2(fx_noise(vec2(q_dt * 0.23, float(q_i) * 9.0 + seed)) - 0.5,
                    fx_noise(vec2(float(q_i) * 5.0 + seed, q_dt * 0.19)) - 0.5)
             * driftAmt * 0.01 * 0.45;
        vec2 q_d = (q_uv - q_c) * vec2(q_aspect, 1.0);
        q_d = fx_rot(q_d, -leakRotation);
        q_d.x *= 100.0 / max(leakAspect, 5.0);
        if (q_style == 3) q_d = fx_rot(q_d, 0.7);
        // domain warp so edges look like film, not ellipses
        float q_w = fx_fbm(q_uv * warpScale + vec2(seed, float(q_i) * 13.0)
                           + q_t * driftSpeed * 0.05, 4) - 0.5;
        float q_dist = length(q_d) + q_w * warpAmt * 0.01 * 0.55;
        float q_soft = mix(0.25, 1.6, softness * 0.01);
        float q_blob = exp(-pow(q_dist / max(q_rad * q_soft, 0.01), 2.0));
        q_blob = pow(clamp(q_blob, 0.0, 1.0), mix(1.8, 0.75, softness * 0.01));
        q_field += q_blob * mix(1.0, 0.55, float(q_i) / 5.0);
    }
    if (q_style == 6) { // rainbow edge: banded hue handled in pass 2 via field
        float q_edgeD = min(min(q_uv.x, 1.0 - q_uv.x), min(q_uv.y, 1.0 - q_uv.y));
        q_field += exp(-q_edgeD * 7.0) * 0.8;
    }
    q_field = clamp(q_field, 0.0, 1.6);
    // palette ramp deep -> mid -> hot -> core
    vec3 q_col = mix(color1.rgb, color2.rgb, smoothstep(0.04, 0.45, q_field));
    q_col = mix(q_col, color3.rgb, smoothstep(0.42, 0.85, q_field));
    q_col = mix(q_col, coreColor.rgb,
                smoothstep(0.85, 1.25, q_field) * clamp(hotCore * 0.01, 0.0, 1.0));
    return fx_out(vec4(q_col, clamp(q_field, 0.0, 1.0)));
}
"""

LEAK_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_t = aurea.time.x;
    vec4 q_leak = fx_straight(fx_blur_tex(fxa, uv, leakBlur, 16));
    q_leak.a = smoothstep(leakThreshold * 0.01, leakThreshold * 0.01 + 0.55, q_leak.a)
             * (0.35 + q_leak.a);
    float q_edgeD = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y));
    q_leak.a += exp(-q_edgeD * 9.0) * edgeGlow * 0.01 * 0.35;
    // chromatic fringe: sample field offset per channel
    vec2 q_fo = vec2(fringe, fringe * 0.4) / q_res;
    float q_fr = fx_straight(textureLod(fxa, uv + q_fo, 0.0)).a;
    float q_fb = fx_straight(textureLod(fxa, uv - q_fo, 0.0)).a;
    vec3 q_leakRGB = q_leak.rgb * vec3(0.75 + q_fr * 0.5, 1.0, 0.75 + q_fb * 0.5);
    float q_inten = q_leak.a;
    // flicker: layered noise, never fully off unless pushed
    float q_fl = fx_noise(vec2(q_t * flickerSpeed * 2.7, seed))
               * 0.6 + fx_noise(vec2(q_t * flickerSpeed * 9.0, seed + 4.0)) * 0.4;
    float q_flick = 1.0 - flicker * 0.01 * (1.0 - q_fl) * 0.85;
    float q_pulse = 1.0 + pulseAmt * 0.01 * sin(q_t * pulseSpeed * 6.2831);
    q_inten *= q_flick * q_pulse;
    q_leakRGB = gx_sat(q_leakRGB, saturation * 0.01);
    q_leakRGB = gx_hue(q_leakRGB, hueDrift * q_t + colorCycle * q_t * 36.0);
    q_leakRGB = mix(q_leakRGB, hueColor.rgb * (0.35 + q_inten),
                    hueIntensity * 0.01 * clamp(q_inten, 0.0, 1.0));
    q_leakRGB *= brightness * 0.01;
    // halation: soft red-ish spread of the leak itself
    vec4 q_halo = fx_straight(fx_blur_tex(fxa, uv, 42.0, 20));
    q_leakRGB += q_halo.rgb * vec3(1.0, 0.45, 0.3) * halation * 0.01 * 0.5;
    float q_amt = clamp(q_inten * leakOpacity * 0.01, 0.0, 1.0);
    vec3 q_top = q_orig.rgb + q_leakRGB * q_inten;
    vec3 q_blended = fx_blend(q_orig.rgb, q_top, gx_blend_mode(blendMode));
    vec3 q_rgb = mix(q_orig.rgb, q_blended, q_amt);
    // shadow lift + highlight burn interaction with the plate
    float q_luma = fx_luma(q_orig.rgb);
    q_rgb += q_leakRGB * (1.0 - q_luma) * shadowLift * 0.01 * q_amt * 0.35;
    q_rgb += q_leakRGB * smoothstep(0.45, 1.0, q_luma) * highlightBurn * 0.01 * q_amt;
    if (grainAmt > 0.1) {
        float q_g = fx_hash(floor(uv * q_res) + floor(aurea.time.y) * 0.61 + seed) - 0.5;
        q_rgb += q_g * grainAmt * 0.01 * 0.14 * (0.4 + q_amt);
    }
    float q_a = clamp(q_orig.a + q_amt * 0.5, 0.0, 1.0);
    return fx_out(gx_finish(vec4(max(q_rgb, vec3(0.0)), q_a), q_orig, uv));
}
"""

# ---------------------------------------------------------------- Day For Night
DFN_PARAMS = [
    F("nightAmount", "Night Amount (%)", 100, 0, 100),
    F("exposureStops", "Exposure (stops)", -2.4, -6, 2),
    C("moonlightColor", "Moonlight Color", "#7E9CC8"),
    F("moonlightAmt", "Moonlight Amount (%)", 62, 0, 200),
    F("blueShift", "Blue Shift (%)", 48, -100, 200),
    F("saturation", "Saturation (%)", 52, 0, 200),
    F("contrastAmt", "Contrast (%)", 34, -100, 200),
    F("blackLevel", "Black Level (%)", 6, -50, 80),
    F("gammaAmt", "Gamma", 1.12, 0.4, 2.6),
    F("highlightRolloff", "Highlight Rolloff (%)", 55, 0, 100),
    F("skyDarken", "Sky Darkening (%)", 78, 0, 100),
    C("skyColor", "Sky Color", "#0A1836"),
    F("horizonY", "Horizon Y (%)", 58, 5, 95),
    F("skySoftness", "Sky Gradient Softness (%)", 34, 1, 100),
    F("skyLumaBias", "Sky Brightness Bias (%)", 55, 0, 100),
    F("scotopicAmt", "Scotopic / Purkinje (%)", 45, 0, 100),
    C("shadowTint", "Shadow Tint", "#16264E"),
    C("midTint", "Midtone Tint", "#33507E"),
    C("highlightTint", "Highlight Tint", "#B9CBE8"),
    F("tintBalance", "Tint Balance (%)", 55, 0, 100),
    F("practicalAmt", "Practical Lights (%)", 80, 0, 200),
    F("practicalThresh", "Practical Threshold (%)", 62, 5, 98),
    C("practicalColor", "Practical Warm Color", "#FFB35C"),
    F("lightGlow", "Light Glow (%)", 55, 0, 300),
    F("lightGlowRadius", "Light Glow Radius (px)", 34, 2, 160),
    F("clarityAmt", "Clarity / Local Contrast (%)", 22, -100, 100),
    F("softnessAmt", "Shadow Softness (%)", 30, 0, 100),
    F("starAmt", "Stars in Sky (%)", 55, 0, 200),
    F("starDensity", "Star Density (%)", 45, 2, 200),
    F("starTwinkle", "Star Twinkle (%)", 35, 0, 100),
    F("moonAmt", "Moon (%)", 45, 0, 200),
    P("moonPos", "Moon Position", [0.78, 0.18]),
    F("moonSize", "Moon Size (%)", 4.5, 0.5, 25),
    F("moonGlow", "Moon Glow (%)", 60, 0, 300),
    F("fogAmt", "Ground Fog (%)", 26, 0, 100),
    C("fogColor", "Fog Color", "#24365E"),
    F("fogHeight", "Fog Height (%)", 30, 2, 90),
    F("fogDrift", "Fog Drift Speed", 0.05, -1, 1),
    F("grainAmt", "Night Grain (%)", 20, 0, 100),
    F("seed", "Random Seed", 9, 0, 999),
] + FINISH

DFN_PASS1 = r"""
vec4 aurea_main(vec2 uv) { // half-res plate copy for clarity / light glow
    return fx_src(uv);
}
"""

DFN_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    float q_t = aurea.time.x;
    vec4 q_blur = fx_straight(fx_blur_tex(fxa, uv, lightGlowRadius, 24));
    vec3 q_src = q_orig.rgb;
    float q_luma = fx_luma(q_src);
    // sky mask: bright + above horizon + bluish
    float q_hor = horizonY * 0.01;
    float q_posMask = 1.0 - smoothstep(q_hor - skySoftness * 0.01,
                                       q_hor + skySoftness * 0.004, uv.y);
    float q_lumaMask = smoothstep(0.18, 0.75, q_luma);
    float q_blueMask = clamp((q_src.b - q_src.r) * 2.2 + 0.45, 0.0, 1.0);
    float q_sky = q_posMask * mix(1.0, q_lumaMask * (0.45 + 0.55 * q_blueMask),
                                  skyLumaBias * 0.01);
    // exposure + moonlight grade
    vec3 q_col = q_src * exp2(exposureStops);
    float q_scot = scotopicAmt * 0.01;
    float q_rod = dot(q_col, vec3(0.10, 0.55, 0.35)); // rod-weighted luma
    q_col = mix(q_col, vec3(q_rod) * vec3(0.75, 0.95, 1.25),
                q_scot * (1.0 - smoothstep(0.0, 0.35, q_luma)));
    q_col = gx_sat(q_col, saturation * 0.01);
    q_col *= mix(vec3(1.0), moonlightColor.rgb * 2.2, moonlightAmt * 0.01 * 0.55);
    q_col *= vec3(1.0 - blueShift * 0.0022, 1.0 - blueShift * 0.0006,
                  1.0 + blueShift * 0.0026);
    q_col = gx_contrast(q_col, contrastAmt * 0.01);
    q_col = pow(max(q_col, vec3(0.0)), vec3(gammaAmt));
    q_col += vec3(0.012, 0.018, 0.035) * blackLevel * 0.1;
    // three-way tint
    float q_l2 = clamp(fx_luma(q_col) * 2.4, 0.0, 1.0);
    vec3 q_tint = mix(shadowTint.rgb, midTint.rgb, smoothstep(0.0, 0.55, q_l2));
    q_tint = mix(q_tint, highlightTint.rgb, smoothstep(0.5, 1.0, q_l2));
    q_col = mix(q_col, q_col * q_tint * 2.6, tintBalance * 0.01 * 0.6);
    // sky replacement darkening
    vec3 q_skyCol = skyColor.rgb * (0.55 + 0.45 * (1.0 - uv.y));
    q_col = mix(q_col, q_skyCol + q_col * 0.22, q_sky * skyDarken * 0.01);
    // practical lights: warm bright areas survive the night
    float q_warm = clamp((q_src.r - q_src.b) * 2.6 + 0.25, 0.0, 1.0);
    float q_prac = smoothstep(practicalThresh * 0.01,
                              practicalThresh * 0.01 + 0.22, q_luma)
                 * mix(0.35, 1.0, q_warm);
    vec3 q_pracCol = q_src * mix(vec3(1.0), practicalColor.rgb * 2.0, 0.55);
    q_col = mix(q_col, q_pracCol * 0.9, clamp(q_prac * practicalAmt * 0.01, 0.0, 1.0));
    // glow from blurred highlights
    float q_glowMask = smoothstep(practicalThresh * 0.008, 0.95, fx_luma(q_blur.rgb));
    q_col += q_blur.rgb * q_glowMask * lightGlow * 0.01 * 0.55
           * mix(vec3(1.0), practicalColor.rgb * 1.8, 0.5);
    // clarity (unsharp against half-res blur) + shadow softness
    q_col += (q_src * exp2(exposureStops) - q_blur.rgb * exp2(exposureStops))
           * clarityAmt * 0.01 * 0.8;
    q_col = mix(q_col, q_blur.rgb * exp2(exposureStops) * moonlightColor.rgb * 2.0,
                softnessAmt * 0.01 * (1.0 - smoothstep(0.0, 0.3, q_luma)) * 0.45);
    // highlight rolloff
    float q_roll = highlightRolloff * 0.01;
    q_col = q_col / (1.0 + max(q_col - (1.0 - q_roll * 0.55), vec3(0.0)) * q_roll * 1.6);
    // stars in the sky mask
    if (starAmt > 0.1) {
        vec2 q_sp = uv * vec2(q_aspect, 1.0) * (30.0 + starDensity * 0.9) + seed * 3.1;
        vec2 q_cell = floor(q_sp);
        vec2 q_h = fx_hash2(q_cell);
        float q_sd = length(fract(q_sp) - q_h);
        float q_star = smoothstep(0.09, 0.0, q_sd) * step(0.86, q_h.x)
                     * (0.5 + 0.5 * pow(q_h.y, 3.0) * 2.0);
        float q_tw = 1.0 - starTwinkle * 0.01 * 0.6
                   * (0.5 + 0.5 * sin(q_t * 2.4 + q_h.x * 50.0));
        q_col += vec3(0.85, 0.9, 1.0) * q_star * q_tw * starAmt * 0.01
               * q_sky * skyDarken * 0.01;
    }
    // moon disc + glow
    if (moonAmt > 0.1) {
        vec2 q_md = (uv - moonPos) * vec2(q_aspect, 1.0);
        float q_mr = moonSize * 0.01;
        float q_disc = 1.0 - smoothstep(q_mr * 0.92, q_mr, length(q_md));
        float q_maria = fx_fbm(uv * 60.0 + seed, 3);
        vec3 q_moonCol = vec3(0.92, 0.95, 1.0) * (0.72 + q_maria * 0.4);
        float q_mglow = exp(-length(q_md) / max(q_mr * 4.0, 0.01)) * moonGlow * 0.01;
        q_col += moonlightColor.rgb * q_mglow * 0.35 * moonAmt * 0.01;
        q_col = mix(q_col, q_moonCol, q_disc * clamp(moonAmt * 0.01, 0.0, 1.0)
                    * max(q_sky, 0.35));
    }
    // ground fog
    if (fogAmt > 0.1) {
        float q_fogBand = smoothstep(1.0 - fogHeight * 0.01, 1.02, uv.y);
        float q_fogTex = fx_fbm(vec2(uv.x * 5.0 + q_t * fogDrift, uv.y * 9.0) + seed, 4);
        float q_fog = q_fogBand * clamp(q_fogTex * 1.5 - 0.25, 0.0, 1.0) * fogAmt * 0.01;
        q_col = mix(q_col, fogColor.rgb * 0.8, clamp(q_fog, 0.0, 0.85));
    }
    if (grainAmt > 0.1) {
        float q_g = fx_hash(floor(uv * q_res) + floor(aurea.time.y) * 0.53 + seed) - 0.5;
        q_col += q_g * grainAmt * 0.01 * 0.10 * (1.25 - clamp(q_luma, 0.0, 1.0));
    }
    vec3 q_final = mix(q_src, max(q_col, vec3(0.0)), nightAmount * 0.01);
    return fx_out(gx_finish(vec4(q_final, q_orig.a), q_orig, uv));
}
"""

# ---------------------------------------------------------------- Unmult
UNMULT_PARAMS = [
    E("bgPreset", "Background Preset", ["Black Background", "White Background"], 0),
    B("invertAlpha", "Invert Alpha", False),
    F("tolerance", "Tolerance (%)", 4, 0, 100),
    E("channelMode", "Alpha From",
      ["Max Channel", "Luminance", "Lightness", "Red", "Green", "Blue",
       "Min Channel", "Average"], 0),
    F("blackPoint", "Black Point (%)", 0, 0, 95),
    F("whitePoint", "White Point (%)", 100, 5, 100),
    F("alphaGamma", "Alpha Gamma", 1, 0.2, 4),
    F("kneeSoftness", "Knee Softness (%)", 12, 0, 100),
    F("alphaGain", "Alpha Gain (%)", 100, 0, 300),
    F("alphaOffset", "Alpha Offset (%)", 0, -50, 50),
    B("clampAlpha", "Clamp Alpha 0-1", True),
    F("colorPreserve", "Preserve Color (%)", 100, 0, 100),
    F("colorGain", "Color Gain (%)", 100, 0, 300),
    F("saturationBoost", "Saturation (%)", 100, 0, 300),
    C("spillColor", "Spill / Matte Color", "#000000"),
    F("spillAmt", "Spill Removal (%)", 55, 0, 200),
    F("despillSat", "Despill Saturation (%)", 30, 0, 100),
    F("edgeBlur", "Edge Blur (px)", 1.2, 0, 24),
    F("edgeGrow", "Edge Grow / Shrink (px)", 0, -24, 24),
    F("matteBlur", "Matte Blur (px)", 0.8, 0, 24),
    F("noiseCleanup", "Noise Cleanup (%)", 25, 0, 100),
    F("detailRestore", "Detail Restore (%)", 40, 0, 100),
    F("fringeAmt", "Fringe Removal (%)", 35, 0, 100),
    F("fringeWidth", "Fringe Width (px)", 3, 0, 24),
    F("premultFix", "Premultiply Fix (%)", 100, 0, 100),
    B("keepSourceAlpha", "Multiply Source Alpha", True),
    E("viewMode", "View",
      ["Result", "Matte", "Checkerboard", "On Black", "On White", "On Color"], 0),
    C("viewColor", "View Background Color", "#2850C8"),
    F("checkerSize", "Checker Size (px)", 24, 4, 128),
    F("alphaContrast", "Alpha Contrast (%)", 0, -90, 200),
    F("matteDensity", "Matte Density (%)", 100, 0, 300),
    F("edgeContrast", "Edge Contrast (%)", 30, 0, 100),
    F("interiorFill", "Interior Fill (%)", 0, 0, 100),
    F("shadowDetail", "Shadow Detail (%)", 35, 0, 100),
    F("highlightDetail", "Highlight Detail (%)", 35, 0, 100),
    C("tintColor", "Tint Color", "#FFFFFF"),
    F("tintAmt", "Tint Amount (%)", 0, 0, 100),
    F("colorTemp", "Color Temperature", 0, -100, 100),
    F("alphaFeather", "Alpha Feather (%)", 18, 0, 100),
    F("seed", "Random Seed", 2, 0, 999),
] + FINISH

UNMULT_PASS1 = r"""
vec4 aurea_main(vec2 uv) { // half-res plate for spill / edge work
    return fx_src(uv);
}
"""

UNMULT_PASS2 = r"""
float unm_key(vec3 q_c) {
    int q_m = int(floor(channelMode + 0.5));
    if (q_m == 1) return fx_luma(q_c);
    if (q_m == 2) return 0.5 * (max(max(q_c.r, q_c.g), q_c.b)
                              + min(min(q_c.r, q_c.g), q_c.b));
    if (q_m == 3) return q_c.r;
    if (q_m == 4) return q_c.g;
    if (q_m == 5) return q_c.b;
    if (q_m == 6) return min(min(q_c.r, q_c.g), q_c.b);
    if (q_m == 7) return (q_c.r + q_c.g + q_c.b) / 3.0;
    return max(max(q_c.r, q_c.g), q_c.b);
}
float unm_alpha(vec3 q_c) {
    float q_white = (bgPreset > 0.5) ? 1.0 : 0.0;
    float q_key = unm_key(q_c);
    if (q_white > 0.5) q_key = 1.0 - q_key;
    float q_bp = blackPoint * 0.01 + tolerance * 0.01 * 0.6;
    float q_wp = max(whitePoint * 0.01, q_bp + 0.02);
    float q_a = clamp((q_key - q_bp) / (q_wp - q_bp), 0.0, 1.0);
    float q_knee = kneeSoftness * 0.01;
    q_a = mix(q_a, q_a * q_a * (3.0 - 2.0 * q_a), q_knee);
    q_a = pow(q_a, alphaGamma);
    q_a = q_a * alphaGain * 0.01 + alphaOffset * 0.01;
    if (invertAlpha > 0.5) q_a = 1.0 - q_a;
    if (clampAlpha > 0.5) q_a = clamp(q_a, 0.0, 1.0);
    return q_a;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    vec3 q_src = q_orig.rgb;
    float q_a = unm_alpha(q_src);
    // matte blur / grow-shrink / noise cleanup via blurred-plate alpha
    vec4 q_blurPlate = fx_straight(fx_blur_tex(fxa, uv,
                        max(matteBlur, edgeBlur) + abs(edgeGrow), 24));
    float q_aBlur = unm_alpha(q_blurPlate.rgb);
    float q_blurMix = clamp(matteBlur * 0.09, 0.0, 0.85);
    q_a = mix(q_a, q_aBlur, q_blurMix);
    if (abs(edgeGrow) > 0.05) {
        float q_grown = smoothstep(0.5 - edgeGrow * 0.03, 0.5 + 0.08, q_aBlur);
        q_a = mix(q_a, q_grown, clamp(abs(edgeGrow) * 0.16, 0.0, 0.9));
    }
    if (noiseCleanup > 0.1) {
        float q_clean = smoothstep(0.03, 0.30, q_aBlur) * q_a;
        q_a = mix(q_a, q_clean, noiseCleanup * 0.01 * 0.8);
    }
    if (detailRestore > 0.1) {
        float q_detail = unm_alpha(q_src) - q_aBlur;
        q_a = clamp(q_a + q_detail * detailRestore * 0.01 * 0.6, 0.0, 1.0);
    }
    float q_aSafe = max(q_a, 0.001);
    // unmultiply: recover straight colour from the matte colour
    float q_white = (bgPreset > 0.5) ? 1.0 : 0.0;
    vec3 q_matte = mix(spillColor.rgb, vec3(1.0), q_white);
    vec3 q_straight = (q_src - q_matte * (1.0 - q_aSafe)) / q_aSafe;
    q_straight = mix(q_src, q_straight, colorPreserve * 0.01);
    // spill removal: pull edge colour away from matte colour
    float q_edge = (1.0 - smoothstep(0.55, 0.98, q_a)) * smoothstep(0.0, 0.25, q_a);
    q_straight -= (q_matte - vec3(fx_luma(q_matte))) * spillAmt * 0.01 * q_edge;
    q_straight = mix(q_straight, vec3(fx_luma(q_straight)),
                     despillSat * 0.01 * q_edge);
    // fringe: blend edge colour toward blurred interior colour
    if (fringeAmt > 0.1) {
        vec4 q_in = fx_straight(fx_blur_tex(fxa, uv, fringeWidth + 2.0, 16));
        float q_inA = max(unm_alpha(q_in.rgb), 0.001);
        vec3 q_inCol = (q_in.rgb - q_matte * (1.0 - q_inA)) / q_inA;
        q_straight = mix(q_straight, q_inCol, fringeAmt * 0.01 * q_edge * 0.8);
    }
    q_straight = gx_sat(max(q_straight, vec3(0.0)), saturationBoost * 0.01);
    q_straight *= colorGain * 0.01;
    // premultiply fix: blend between straight and premultiplied-looking colour
    q_straight = mix(q_src, q_straight, premultFix * 0.01);
    q_a = clamp((q_a - 0.5) * (1.0 + alphaContrast * 0.01) + 0.5, 0.0, 1.0);
    q_a = pow(q_a, 100.0 / max(matteDensity, 5.0));
    q_a = mix(q_a, smoothstep(0.25, 0.75, q_a), edgeContrast * 0.01 * q_edge);
    q_a = mix(q_a, 1.0, interiorFill * 0.01 * smoothstep(0.75, 0.98, q_aBlur));
    q_a += shadowDetail * 0.01 * 0.18 * (1.0 - q_a) * smoothstep(0.0, 0.35, q_a);
    q_a -= highlightDetail * 0.01 * 0.10 * smoothstep(0.8, 1.0, q_a) * (1.0 - q_aBlur);
    q_a = mix(q_a, q_a * q_a * (3.0 - 2.0 * q_a), alphaFeather * 0.01);
    q_straight = mix(q_straight, q_straight * tintColor.rgb * 2.0, tintAmt * 0.01);
    q_straight *= vec3(1.0 + colorTemp * 0.0018, 1.0, 1.0 - colorTemp * 0.0018);
    float q_outA = clamp(q_a, 0.0, 1.0);
    if (keepSourceAlpha > 0.5) q_outA *= q_orig.a;
    q_outA = clamp(q_outA, 0.0, 1.0);
    vec4 q_result = vec4(max(q_straight, vec3(0.0)), q_outA);
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        q_result = vec4(vec3(q_outA), 1.0);
    } else if (q_view >= 2) {
        vec3 q_bg = viewColor.rgb;
        if (q_view == 2) {
            vec2 q_chk = floor(uv * q_res / max(checkerSize, 1.0));
            q_bg = vec3(mix(0.16, 0.42, mod(q_chk.x + q_chk.y, 2.0)));
        } else if (q_view == 3) q_bg = vec3(0.0);
        else if (q_view == 4) q_bg = vec3(1.0);
        q_result = vec4(q_result.rgb * q_outA + q_bg * (1.0 - q_outA), 1.0);
    }
    // seed: micro dither on matte to break banding
    float q_dith = (fx_hash(floor(uv * q_res) + seed * 19.7) - 0.5) * 0.004;
    q_result.a = clamp(q_result.a + q_dith, 0.0, 1.0);
    return fx_out(gx_finish(q_result, q_orig, uv));
}
"""

# ---------------------------------------------------------------- Shadow
SHADOW_PARAMS = [
    B("clipToBox", "Clip to Bounding Box", False),
    E("axisSetup", "Axis Setup", ["Bottom", "Top", "Left", "Right", "Custom"], 0),
    P("axisStart", "Axis Start", [0.06, 0.80]),
    P("axisEnd", "Axis End", [0.94, 0.80]),
    P("slantHeight", "Slant && Height", [0.66, 1.02]),
    E("shadowSource", "Shadow Source",
      ["Alpha", "Lightness", "Luminance", "Red", "Green", "Blue"], 0),
    C("shadowColor", "Shadow Color", "#0A0E1E"),
    B("addSecondColor", "Add 2nd Color", False),
    C("secondColor", "2nd Color (Dense)", "#000000"),
    F("shadowOpacity", "Opacity (%)", 58, 0, 100),
    F("softness", "Softness (px)", 16, 0, 160),
    F("softnessAspect", "Softness Aspect", 1, 0.1, 6),
    E("softnessType", "Softness Type",
      ["Simple", "Mipmap", "Progressive Linear", "Progressive Square"], 2),
    F("fadeStart", "Fade Start (%)", 8, 0, 100),
    F("fadeLength", "Fade Length (%)", 82, 1, 200),
    E("fadeType", "Fade Type", ["Linear", "Square", "Inverse Square"], 0),
    F("scaleShadow", "Scale Shadow (%)", 62, 5, 300),
    P("offsetShadow", "Offset Shadow", [0.0, 0.0]),
    B("enableBend", "Enable Bend", False),
    P("bendCenter", "Bend Axis Center", [0.5, 0.94]),
    P("bendSlant", "Bend Slant && Height", [0.78, 1.10]),
    E("seamStyle", "Seam Style",
      ["Constant", "Linear", "Square", "Inverse Square"], 1),
    F("seamSize", "Seam Size (%)", 6, 0.5, 60),
    F("seamIntensity", "Seam Intensity (%)", 30, -100, 200),
    C("seamColor", "Seam Color", "#1A2440"),
    F("gammaAmt", "Blend: Gamma", 1, 0.1, 10),
    F("brightness", "Blend: Brightness", 1, 0, 10),
    F("randomSeed", "Random Seed", 4, 0, 999),
    F("fadeNoise", "Fade Noise", 1, 0, 10),
    F("postSoftness", "Post Softness", 1, 0, 10),
    B("shadowOnly", "Shadow Only", False),
    F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
    E("blendMode", "Blend Mode", BLEND_OPTS, 0),
    L("displacementMap", "Displacement Map Layer"),
    E("dispChannel", "Use for Displacement",
      ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    F("dispHoriz", "Horizontal Displacement (px)", 0, -200, 200),
    F("dispVert", "Vertical Displacement (px)", 0, -200, 200),
    F("dispFalloff", "Displacement Falloff (%)", 35, 0, 100),
    F("contourDetail", "Contour Detail (%)", 50, 0, 100),
    F("dispSmooth", "Displacement Smooth (%)", 50, 0, 100),
    F("rippleAmt", "Floor Ripple (px)", 0, 0, 60),
    F("rippleFreq", "Ripple Frequency", 6, 0.5, 40),
    F("contactOpacity", "Contact Shadow (%)", 42, 0, 100),
    F("contactSoftness", "Contact Softness (px)", 10, 0, 80),
    F("shutterAngle", "Motion Blur Shutter (deg)", 0, 0, 720),
    B("showAxisGuide", "Show Axis Guide", False),
    C("axisColor", "Axis Color", "#FFCC33"),
] + FINISH

SHADOW_BODY = r"""
float shd_value(vec4 q_premult) {
    int q_m = int(floor(shadowSource + 0.5));
    vec3 q_s = q_premult.rgb; // premultiplied: brightness already alpha-weighted
    if (q_m == 1) return max(max(q_s.r, q_s.g), q_s.b);
    if (q_m == 2) return fx_luma(q_s);
    if (q_m == 3) return q_s.r;
    if (q_m == 4) return q_s.g;
    if (q_m == 5) return q_s.b;
    return q_premult.a;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv) - offsetShadow * q_res;
    int q_setup = int(floor(axisSetup + 0.5));
    vec2 q_A = axisStart * q_res;
    vec2 q_B = axisEnd * q_res;
    if (q_setup == 0) { q_A = vec2(0.02, axisStart.y) * q_res; q_B = vec2(0.98, axisStart.y) * q_res; }
    else if (q_setup == 1) { q_A = vec2(0.98, axisStart.y) * q_res; q_B = vec2(0.02, axisStart.y) * q_res; }
    else if (q_setup == 2) { q_A = vec2(axisStart.x, 0.98) * q_res; q_B = vec2(axisStart.x, 0.02) * q_res; }
    else if (q_setup == 3) { q_A = vec2(axisStart.x, 0.02) * q_res; q_B = vec2(axisStart.x, 0.98) * q_res; }
    vec2 q_axis = q_B - q_A;
    float q_axisLen = max(length(q_axis), 1.0);
    vec2 q_axisDir = q_axis / q_axisLen;
    vec2 q_mid = 0.5 * (q_A + q_B);
    vec2 q_dvec = slantHeight * q_res - q_mid;
    float q_dlen = max(length(q_dvec), 8.0);
    vec2 q_d = q_dvec / q_dlen;
    vec2 q_n = vec2(q_axisDir.y, -q_axisDir.x);
    if (dot(q_n, q_d) > 0.0) q_n = -q_n; // n points to source side
    // decompose pixel in (axis, shadow-direction) basis
    vec2 q_w = q_px - q_A;
    float q_det = q_axisDir.x * q_d.y - q_axisDir.y * q_d.x;
    q_det = (abs(q_det) < 0.05) ? sign(q_det + 0.001) * 0.05 : q_det;
    float q_u = (q_w.x * q_d.y - q_w.y * q_d.x) / q_det;
    float q_hk = (q_axisDir.x * q_w.y - q_axisDir.y * q_w.x) / q_det;
    float q_v = q_hk / q_dlen; // 0 at baseline, 1 at slant end
    float q_scale = max(scaleShadow * 0.01, 0.02);
    float q_h = q_hk / q_scale;
    // bend: beyond bend line the floor plane changes direction
    float q_bendV = clamp(dot(bendCenter * q_res - q_mid, q_d) / q_dlen, 0.05, 1.5);
    float q_seam = 0.0;
    if (enableBend > 0.5 && q_v > q_bendV) {
        vec2 q_bd = normalize(bendSlant * q_res - bendCenter * q_res + vec2(0.001));
        float q_bendK = clamp(dot(q_bd, q_d), 0.25, 1.6);
        q_h = (q_bendV * q_dlen + (q_hk - q_bendV * q_dlen) / q_bendK) / q_scale;
        q_u += (q_v - q_bendV) * dot(q_bd, q_axisDir) * q_dlen * 0.6;
    }
    if (enableBend > 0.5) {
        float q_sd = abs(q_v - q_bendV) / max(seamSize * 0.01, 0.005);
        int q_ss = int(floor(seamStyle + 0.5));
        q_seam = (q_ss == 0) ? step(q_sd, 1.0)
               : (q_ss == 2) ? exp(-q_sd * q_sd * 2.5)
               : (q_ss == 3) ? 1.0 / (1.0 + q_sd * q_sd * 3.0)
               : exp(-q_sd * 1.6);
    }
    vec2 q_srcPx = q_A + q_axisDir * q_u - q_n * q_h;
    // displacement: layer map if connected, else procedural floor ripple
    float q_disp = 0.5;
    if (displacementMap_connected) {
        vec4 q_dm = textureLod(displacementMap, uv, 0.0);
        int q_ch = int(floor(dispChannel + 0.5));
        q_disp = (q_ch == 1) ? q_dm.r : (q_ch == 2) ? q_dm.g
               : (q_ch == 3) ? q_dm.b : (q_ch == 4) ? q_dm.a
               : fx_luma(q_dm.rgb);
        q_disp = mix(q_disp, 0.5, dispSmooth * 0.01 * 0.5);
    } else if (rippleAmt > 0.05) {
        q_disp = fx_fbm(uv * rippleFreq * (0.4 + contourDetail * 0.012)
                        + randomSeed, 3);
    }
    float q_dispFall = mix(1.0, clamp(1.0 - q_v, 0.0, 1.0), dispFalloff * 0.01);
    vec2 q_dispOff = vec2(dispHoriz, dispVert) * (q_disp - 0.5) * 2.0 * q_dispFall;
    if (!displacementMap_connected)
        q_dispOff += q_axisDir * (q_disp - 0.5) * rippleAmt * 2.0 * q_dispFall;
    q_srcPx += q_dispOff;
    // progressive softness blur of the shadow source value
    int q_st = int(floor(softnessType + 0.5));
    float q_vc = clamp(q_v, 0.0, 1.6);
    float q_typeK = (q_st == 0) ? 1.0
                  : (q_st == 1) ? 0.35 + q_vc * 1.1
                  : (q_st == 3) ? 0.22 + q_vc * q_vc * 2.3
                  : 0.25 + q_vc * 1.45;
    float q_radius = softness * q_typeK;
    float q_val = 0.0;
    float q_wsum = 0.0;
    float q_shutter = shutterAngle / 360.0 * q_dlen * 0.25;
    for (int q_i = 0; q_i < 28; ++q_i) {
        float q_f = (float(q_i) + 0.5) / 28.0;
        float q_ang = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_ang), sin(q_ang) * softnessAspect)
                   * q_radius * sqrt(q_f);
        vec2 q_offPx = q_axisDir * q_off.x + q_n * q_off.y
                     + q_d * (q_f - 0.5) * q_shutter;
        float q_wt = exp(-2.0 * q_f);
        q_val += shd_value(fx_src(fx_uv(q_srcPx + q_offPx))) * q_wt;
        q_wsum += q_wt;
    }
    q_val /= max(q_wsum, 0.001);
    // contact shadow: tight darkening hugging the baseline
    float q_contact = 0.0;
    if (contactOpacity > 0.1 && q_v > -0.05) {
        float q_cval = shd_value(fx_src(fx_uv(q_A + q_axisDir * q_u
                        - q_n * max(q_h * 0.25, 2.0))));
        q_contact = q_cval * exp(-abs(q_hk) / max(contactSoftness, 1.0))
                  * contactOpacity * 0.01;
    }
    float q_fadeT = clamp((q_v * 100.0 - fadeStart) / max(fadeLength, 1.0), 0.0, 1.0);
    int q_ft = int(floor(fadeType + 0.5));
    float q_fadeK = (q_ft == 1) ? q_fadeT * q_fadeT
                  : (q_ft == 2) ? 1.0 - (1.0 - q_fadeT) * (1.0 - q_fadeT)
                  : q_fadeT;
    float q_fade = (1.0 - q_fadeK) * step(0.0, q_v);
    float q_noise = fx_fbm(uv * (14.0 / (1.0 + postSoftness)) + randomSeed * 3.7, 3);
    float q_fadeNoiseK = 1.0 + (q_noise - 0.5) * fadeNoise * 0.16
                       * q_fadeT * (1.0 - q_fadeT) * 4.0;
    float q_shA = clamp((q_val * q_fade + q_contact) * shadowOpacity * 0.01
                        * q_fadeNoiseK, 0.0, 1.0);
    if (clipToBox > 0.5) q_shA *= fx_inlayer(uv);
    vec3 q_shCol = shadowColor.rgb;
    if (addSecondColor > 0.5)
        q_shCol = mix(shadowColor.rgb, secondColor.rgb, clamp(q_val * 1.3, 0.0, 1.0));
    q_shCol = pow(max(q_shCol, vec3(0.0)), vec3(gammaAmt)) * brightness;
    q_shCol = mix(q_shCol, seamColor.rgb, clamp(q_seam * seamIntensity * 0.01, 0.0, 1.0));
    q_shA = clamp(q_shA + q_seam * abs(seamIntensity) * 0.01 * 0.35 * step(0.0, q_v), 0.0, 1.0);
    // composite: shadow under source
    float q_srcA = (shadowOnly > 0.5) ? 0.0 : q_orig.a * sourceOpacity * 0.01;
    vec3 q_srcRGB = fx_blend(q_shCol, q_orig.rgb, gx_blend_mode(blendMode));
    if (blendMode < 0.5) q_srcRGB = q_orig.rgb;
    float q_outA = q_srcA + q_shA * (1.0 - q_srcA);
    vec3 q_outRGB = (q_srcRGB * q_srcA + q_shCol * q_shA * (1.0 - q_srcA))
                  / max(q_outA, 0.001);
    if (showAxisGuide > 0.5) {
        float q_axisD = abs(dot(q_px - q_mid, q_n));
        float q_guide = (1.0 - smoothstep(1.0, 2.5, q_axisD))
                      * step(abs(q_u - q_axisLen * 0.5), q_axisLen * 0.5);
        q_outRGB = mix(q_outRGB, axisColor.rgb, q_guide);
        q_outA = max(q_outA, q_guide);
    }
    return fx_out(gx_finish(vec4(max(q_outRGB, vec3(0.0)), clamp(q_outA, 0.0, 1.0)),
                            q_orig, uv));
}
"""

# ---------------------------------------------------------------- Reflection
REFL_PARAMS = [
    B("clipToBox", "Clip to Bounding Box", False),
    E("axisSetup", "Axis Setup", ["Bottom", "Top", "Left", "Right", "Custom"], 0),
    P("axisStart", "Axis Start", [0.06, 0.78]),
    P("axisEnd", "Axis End", [0.94, 0.78]),
    P("slantHeight", "Slant && Height", [0.50, 1.04]),
    F("reflOpacity", "Opacity (%)", 62, 0, 100),
    F("softness", "Softness (px)", 12, 0, 160),
    F("softnessAspect", "Softness Aspect", 1.6, 0.1, 6),
    E("softnessType", "Softness Type",
      ["Simple", "Mipmap", "Progressive Linear", "Progressive Square"], 2),
    F("fadeStart", "Fade Start (%)", 4, 0, 100),
    F("fadeLength", "Fade Length (%)", 78, 1, 200),
    E("fadeType", "Fade Type", ["Linear", "Square", "Inverse Square"], 0),
    F("scaleReflection", "Scale Reflection (%)", 88, 5, 300),
    P("offsetReflection", "Offset Reflection", [0.0, 0.0]),
    B("enableBend", "Enable Bend", False),
    P("bendCenter", "Bend Axis Center", [0.5, 0.93]),
    P("bendSlant", "Bend Slant && Height", [0.62, 1.12]),
    E("seamStyle", "Seam Style",
      ["Constant", "Linear", "Square", "Inverse Square"], 1),
    F("seamSize", "Seam Size (%)", 6, 0.5, 60),
    F("seamIntensity", "Seam Intensity (%)", 25, -100, 200),
    C("seamColor", "Seam Color", "#2A3A5E"),
    F("gammaAmt", "Blend: Gamma", 1, 0.1, 10),
    F("brightness", "Blend: Brightness", 1, 0, 10),
    F("randomSeed", "Random Seed", 4, 0, 999),
    F("fadeNoise", "Fade Noise", 1, 0, 10),
    F("postSoftness", "Post Softness", 1, 0, 10),
    F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
    B("reflectionOnly", "Reflection Only", False),
    E("blendMode", "Blend Mode", BLEND_OPTS, 0),
    L("displacementMap", "Displacement Map Layer"),
    E("dispChannel", "Use for Displacement",
      ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    F("dispHoriz", "Horizontal Displacement (px)", 14, -200, 200),
    F("dispVert", "Vertical Displacement (px)", 4, -200, 200),
    F("dispFalloff", "Displacement Falloff (%)", 30, 0, 100),
    F("contourDetail", "Contour Detail (%)", 50, 0, 100),
    F("dispSmooth", "Displacement Smooth (%)", 50, 0, 100),
    C("tintColor", "Surface Tint", "#8FB4D8"),
    F("tintAmt", "Tint Amount (%)", 28, 0, 100),
    F("rippleAmt", "Water Ripple (px)", 7, 0, 60),
    F("rippleFreq", "Ripple Frequency", 7, 0.5, 40),
    F("rippleSpeed", "Ripple Speed", 0.7, -4, 4),
    F("fresnelAmt", "Fresnel Brightening (%)", 30, 0, 200),
    F("saturation", "Reflection Saturation (%)", 88, 0, 200),
    F("shutterAngle", "Motion Blur Shutter (deg)", 0, 0, 720),
    B("showAxisGuide", "Show Axis Guide", False),
    C("axisColor", "Axis Color", "#FFCC33"),
] + FINISH

REFL_BODY = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv) - offsetReflection * q_res;
    int q_setup = int(floor(axisSetup + 0.5));
    vec2 q_A = axisStart * q_res;
    vec2 q_B = axisEnd * q_res;
    if (q_setup == 0) { q_A = vec2(0.02, axisStart.y) * q_res; q_B = vec2(0.98, axisStart.y) * q_res; }
    else if (q_setup == 1) { q_A = vec2(0.98, axisStart.y) * q_res; q_B = vec2(0.02, axisStart.y) * q_res; }
    else if (q_setup == 2) { q_A = vec2(axisStart.x, 0.98) * q_res; q_B = vec2(axisStart.x, 0.02) * q_res; }
    else if (q_setup == 3) { q_A = vec2(axisStart.x, 0.02) * q_res; q_B = vec2(axisStart.x, 0.98) * q_res; }
    vec2 q_axis = q_B - q_A;
    float q_axisLen = max(length(q_axis), 1.0);
    vec2 q_axisDir = q_axis / q_axisLen;
    vec2 q_mid = 0.5 * (q_A + q_B);
    vec2 q_dvec = slantHeight * q_res - q_mid;
    float q_dlen = max(length(q_dvec), 8.0);
    vec2 q_d = q_dvec / q_dlen;
    vec2 q_n = vec2(q_axisDir.y, -q_axisDir.x);
    if (dot(q_n, q_d) > 0.0) q_n = -q_n;
    vec2 q_w = q_px - q_A;
    float q_det = q_axisDir.x * q_d.y - q_axisDir.y * q_d.x;
    q_det = (abs(q_det) < 0.05) ? sign(q_det + 0.001) * 0.05 : q_det;
    float q_u = (q_w.x * q_d.y - q_w.y * q_d.x) / q_det;
    float q_hk = (q_axisDir.x * q_w.y - q_axisDir.y * q_w.x) / q_det;
    float q_v = q_hk / q_dlen;
    float q_scale = max(scaleReflection * 0.01, 0.02);
    float q_h = q_hk / q_scale;
    float q_bendV = clamp(dot(bendCenter * q_res - q_mid, q_d) / q_dlen, 0.05, 1.5);
    float q_seam = 0.0;
    if (enableBend > 0.5 && q_v > q_bendV) {
        vec2 q_bd = normalize(bendSlant * q_res - bendCenter * q_res + vec2(0.001));
        float q_bendK = clamp(dot(q_bd, q_d), 0.25, 1.6);
        q_h = (q_bendV * q_dlen + (q_hk - q_bendV * q_dlen) / q_bendK) / q_scale;
        q_u += (q_v - q_bendV) * dot(q_bd, q_axisDir) * q_dlen * 0.6;
    }
    if (enableBend > 0.5) {
        float q_sd = abs(q_v - q_bendV) / max(seamSize * 0.01, 0.005);
        int q_ss = int(floor(seamStyle + 0.5));
        q_seam = (q_ss == 0) ? step(q_sd, 1.0)
               : (q_ss == 2) ? exp(-q_sd * q_sd * 2.5)
               : (q_ss == 3) ? 1.0 / (1.0 + q_sd * q_sd * 3.0)
               : exp(-q_sd * 1.6);
    }
    vec2 q_srcPx = q_A + q_axisDir * q_u - q_n * q_h;
    // displacement: map layer, else animated water ripple
    float q_t = aurea.time.x;
    float q_disp = 0.5;
    float q_disp2 = 0.5;
    if (displacementMap_connected) {
        vec4 q_dm = textureLod(displacementMap, uv, 0.0);
        int q_ch = int(floor(dispChannel + 0.5));
        q_disp = (q_ch == 1) ? q_dm.r : (q_ch == 2) ? q_dm.g
               : (q_ch == 3) ? q_dm.b : (q_ch == 4) ? q_dm.a
               : fx_luma(q_dm.rgb);
        q_disp2 = fx_luma(textureLod(displacementMap,
                        uv + vec2(0.0, 6.0) / q_res, 0.0).rgb);
        q_disp = mix(q_disp, 0.5, dispSmooth * 0.01 * 0.5);
    } else {
        vec2 q_rp = vec2(uv.x * rippleFreq * (0.5 + contourDetail * 0.01),
                         uv.y * rippleFreq * 2.6);
        q_disp = fx_fbm(q_rp + vec2(0.0, -q_t * rippleSpeed) + randomSeed, 3);
        q_disp2 = fx_fbm(q_rp * 1.6 + vec2(q_t * rippleSpeed * 0.7, 0.0)
                         + randomSeed + 8.0, 3);
    }
    float q_dispFall = mix(1.0, clamp(q_v * 1.6, 0.0, 1.0), dispFalloff * 0.01);
    vec2 q_dispOff = vec2(dispHoriz * (q_disp - 0.5) * 2.0,
                          dispVert * (q_disp2 - 0.5) * 2.0) * q_dispFall;
    if (!displacementMap_connected)
        q_dispOff += q_axisDir * (q_disp - 0.5) * rippleAmt * 2.0 * q_dispFall
                   + q_d * (q_disp2 - 0.5) * rippleAmt * 0.7 * q_dispFall;
    q_srcPx += q_dispOff;
    int q_st = int(floor(softnessType + 0.5));
    float q_vc = clamp(q_v, 0.0, 1.6);
    float q_typeK = (q_st == 0) ? 1.0
                  : (q_st == 1) ? 0.35 + q_vc * 1.1
                  : (q_st == 3) ? 0.22 + q_vc * q_vc * 2.3
                  : 0.25 + q_vc * 1.45;
    float q_radius = softness * q_typeK;
    vec4 q_refl = vec4(0.0); // premultiplied accumulation
    float q_wsum = 0.0;
    float q_shutter = shutterAngle / 360.0 * q_dlen * 0.25;
    for (int q_i = 0; q_i < 28; ++q_i) {
        float q_f = (float(q_i) + 0.5) / 28.0;
        float q_ang = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_ang), sin(q_ang) * softnessAspect)
                   * q_radius * sqrt(q_f);
        vec2 q_offPx = q_axisDir * q_off.x + q_n * q_off.y
                     + q_d * (q_f - 0.5) * q_shutter;
        float q_wt = exp(-2.0 * q_f);
        q_refl += fx_src(fx_uv(q_srcPx + q_offPx)) * q_wt;
        q_wsum += q_wt;
    }
    q_refl /= max(q_wsum, 0.001);
    vec4 q_reflS = fx_straight(q_refl);
    float q_fadeT = clamp((q_v * 100.0 - fadeStart) / max(fadeLength, 1.0), 0.0, 1.0);
    int q_ft = int(floor(fadeType + 0.5));
    float q_fadeK = (q_ft == 1) ? q_fadeT * q_fadeT
                  : (q_ft == 2) ? 1.0 - (1.0 - q_fadeT) * (1.0 - q_fadeT)
                  : q_fadeT;
    float q_fade = (1.0 - q_fadeK) * step(0.0, q_v);
    float q_noise = fx_fbm(uv * (14.0 / (1.0 + postSoftness)) + randomSeed * 3.7, 3);
    float q_fadeNoiseK = 1.0 + (q_noise - 0.5) * fadeNoise * 0.16
                       * q_fadeT * (1.0 - q_fadeT) * 4.0;
    vec3 q_reflRGB = gx_sat(q_reflS.rgb, saturation * 0.01);
    q_reflRGB = pow(max(q_reflRGB, vec3(0.0)), vec3(gammaAmt)) * brightness;
    q_reflRGB = mix(q_reflRGB, q_reflRGB * tintColor.rgb * 1.9, tintAmt * 0.01);
    q_reflRGB *= 1.0 + fresnelAmt * 0.01 * clamp(q_v, 0.0, 1.0) * 0.55;
    q_reflRGB = mix(q_reflRGB, seamColor.rgb,
                    clamp(q_seam * seamIntensity * 0.01, 0.0, 1.0));
    float q_reflA = clamp(q_reflS.a * q_fade * reflOpacity * 0.01 * q_fadeNoiseK,
                          0.0, 1.0);
    if (clipToBox > 0.5) q_reflA *= fx_inlayer(uv);
    float q_srcA = (reflectionOnly > 0.5) ? 0.0 : q_orig.a * sourceOpacity * 0.01;
    vec3 q_srcRGB = fx_blend(q_reflRGB, q_orig.rgb, gx_blend_mode(blendMode));
    if (blendMode < 0.5) q_srcRGB = q_orig.rgb;
    float q_outA = q_srcA + q_reflA * (1.0 - q_srcA);
    vec3 q_outRGB = (q_srcRGB * q_srcA + q_reflRGB * q_reflA * (1.0 - q_srcA))
                  / max(q_outA, 0.001);
    if (showAxisGuide > 0.5) {
        float q_axisD = abs(dot(q_px - q_mid, q_n));
        float q_guide = (1.0 - smoothstep(1.0, 2.5, q_axisD))
                      * step(abs(q_u - q_axisLen * 0.5), q_axisLen * 0.5);
        q_outRGB = mix(q_outRGB, axisColor.rgb, q_guide);
        q_outA = max(q_outA, q_guide);
    }
    return fx_out(gx_finish(vec4(max(q_outRGB, vec3(0.0)), clamp(q_outA, 0.0, 1.0)),
                            q_orig, uv));
}
"""

# ---------------------------------------------------------------- presets+emit
def main():
    emit("vhs", "Uni.VHS", "Universe Stylize",
         "Real videotape look: color controls with chroma bleed and weave, tape damage (tracking, head switching, pop lines, wrinkle, interlace), OSD status/timecode/tape-speed text, frame and tape styles. Procedural, no captured textures.",
         "Uni.VHS", "Red Giant Universe", VHS_PARAMS, [
            ("Clean Camcorder", {"tapeNoise": 22, "chromaBlur": 18, "saturation": 95,
                                 "postNoise": 6, "popLineFreq": 4, "blackLevel": 8}),
            ("Bad Tracking", {"tapeNoiseType": 2, "tapeNoise": 85, "distortion": 65,
                              "frameJitter": 9, "popLineFreq": 55}),
            ("Very Bad Tracking", {"tapeNoiseType": 3, "tapeNoise": 100,
                                   "distortion": 90, "frameJitter": 16,
                                   "chromaOffsetX": 34, "saturation": 55}),
            ("Blank Tape", {"tapeNoiseType": 4, "tapeNoise": 90, "enableText": False}),
            ("Vertical Slip", {"tapeNoiseType": 5, "tapeNoise": 75, "distortion": 55}),
            ("Color Noise Storm", {"tapeNoiseType": 7, "tapeNoise": 80,
                                   "saturation": 140, "chromaBlur": 70}),
            ("Mixed Tracking", {"tapeNoiseType": 6, "tapeNoise": 80,
                                "wrinkleChance": 70, "popLineFreq": 48}),
            ("1984 Home Video", {"frameStyle": 1, "tapeStyle": 0, "blackLevel": 30,
                                 "saturation": 68, "luminanceBlur": 9,
                                 "statusText": 0, "tapeSpeed": 0}),
            ("Rental Store Worn", {"tapeStyle": 1, "tapeNoise": 78, "blackLevel": 38,
                                   "saturation": 58, "chromaWeaveX": 9,
                                   "wrinkleChance": 65, "postNoise": 34}),
            ("S-VHS Sharp", {"tapeStyle": 2, "tapeNoise": 26, "luminanceBlur": 2,
                             "chromaBlur": 16, "sharpenMix": 60, "saturation": 98}),
            ("U-matic News", {"tapeStyle": 3, "tapeNoise": 40, "saturation": 74,
                              "interlaceError": 55, "statusText": 1}),
            ("Beta Archive", {"tapeStyle": 4, "tapeNoise": 48, "blackLevel": 24,
                              "chromaOffsetX": 18, "tapeSpeed": 2}),
            ("Rewind Chaos", {"statusText": 2, "tapeNoiseType": 8, "tapeNoise": 92,
                              "frameJitter": 14, "distortion": 80, "blinkOn": True}),
         ], [{"body": VHS_BODY}], margin=64)

    emit("grid", "Uni.Grid", "Universe Generate",
         "Motion-graphics grid generator: flat, perspective floor, floor+ceiling or wall grids in lines, dots, crosses or diamonds, with major lines, scroll, depth fade, horizon glow, masks, sweep and bloom over transparent, source or gradient backgrounds.",
         "Uni.Grid", "Red Giant Universe", GRID_PARAMS, [
            ("Synthwave Floor", {"gridStyle": 1, "lineColor": "#FF2E88",
                                 "majorColor": "#FFB3D9", "bgColor": "#12041F",
                                 "bgColor2": "#2A0A4A", "glowAmt": 90,
                                 "scrollSpeedY": 70, "horizonGlow": 110}),
            ("Blueprint Flat", {"gridStyle": 0, "backgroundMode": 3,
                                "lineColor": "#7FC4FF", "majorColor": "#D8EEFF",
                                "bgColor": "#0A2A5E", "bgColor2": "#061A3D",
                                "spacingX": 48, "spacingY": 48, "scrollSpeedY": 0,
                                "glowAmt": 15}),
            ("Dot Matrix HUD", {"gridStyle": 0, "shapeType": 1, "backgroundMode": 0,
                                "lineColor": "#4DFFC3", "majorColor": "#C8FFE9",
                                "dotSize": 6, "spacingX": 36, "spacingY": 36,
                                "scrollSpeedY": 0, "maskShape": 1}),
            ("Crosshair Field", {"gridStyle": 0, "shapeType": 2, "backgroundMode": 1,
                                 "lineColor": "#FFE14D", "dotSize": 11,
                                 "spacingX": 88, "spacingY": 88, "scrollSpeedY": 0,
                                 "cellVariation": 45, "skipChance": 18}),
            ("Tron Ceiling", {"gridStyle": 2, "lineColor": "#19D3FF",
                              "majorColor": "#CFF6FF", "bgColor": "#010409",
                              "bgColor2": "#03182B", "glowAmt": 110,
                              "scrollSpeedY": 95, "horizonY": 50}),
            ("Diamond Lattice", {"gridStyle": 0, "shapeType": 3,
                                 "lineColor": "#C792FF", "majorColor": "#F0E2FF",
                                 "bgColor": "#140826", "spacingX": 56,
                                 "spacingY": 56, "gridRotation": 0,
                                 "scrollSpeedY": 12, "pulseAmt": 40}),
            ("Warp Wave Grid", {"gridStyle": 0, "waveAmp": 26, "waveFreq": 4,
                                "waveSpeed": 1.6, "lineColor": "#37FF8B",
                                "bgColor": "#02140A", "scrollSpeedY": 0}),
            ("Minimal White", {"gridStyle": 0, "backgroundMode": 2,
                               "lineColor": "#222222", "majorColor": "#000000",
                               "bgColor": "#F4F4F4", "bgColor2": "#E2E2E2",
                               "lineWidth": 1, "majorWidth": 2, "glowAmt": 0,
                               "scrollSpeedY": 0, "sweepAmt": 0}),
            ("Perspective Wall", {"gridStyle": 3, "lineColor": "#FFB347",
                                  "majorColor": "#FFE3B3", "bgColor": "#180C02",
                                  "scrollSpeedY": 38, "perspectiveAmt": 150}),
            ("Radar Sweep", {"gridStyle": 0, "maskShape": 1, "maskSize": 92,
                             "lineColor": "#2EFF6B", "majorColor": "#B9FFCE",
                             "bgColor": "#02140A", "sweepAmt": 130,
                             "sweepSpeed": 0.5, "scrollSpeedY": 0}),
            ("Title Backdrop", {"gridStyle": 1, "backgroundMode": 4,
                                "lineColor": "#9AD1FF", "gridOpacity": 55,
                                "fadeLength": 55, "glowAmt": 35,
                                "scrollSpeedY": 22}),
            ("Dense Circuit", {"gridStyle": 0, "spacingX": 28, "spacingY": 28,
                               "majorEvery": 5, "lineColor": "#2EE6A8",
                               "bgColor": "#03130D", "skipChance": 26,
                               "cellVariation": 60, "scrollSpeedY": 0,
                               "sweepAmt": 70}),
            ("Slow Drift Dream", {"gridStyle": 2, "lineColor": "#B48CFF",
                                  "majorColor": "#EADFFF", "bgColor": "#0D0620",
                                  "scrollSpeedY": 16, "pulseAmt": 55,
                                  "pulseSpeed": 0.3, "glowAmt": 85}),
         ], [{"body": GRID_PASS1}, {"body": GRID_PASS2, "inputs": ["fxa"]}],
         margin=96)

    emit("star-field", "Uni.Star Field", "Universe Generate",
         "Procedural starfield generator: fly-through, parallax drift, static sky or warp, with depth layers, twinkle, temperature variation, streaks, diffraction spikes, nebula, milky way band, dust and shooting stars.",
         "Uni.Star Field", "Red Giant Universe", STAR_PARAMS, [
            ("Classic Fly Through", {"starMode": 0, "speed": 0.7, "nebulaAmt": 25,
                                     "streakLength": 55}),
            ("Warp Drive", {"starMode": 3, "speed": 1.5, "streakLength": 130,
                            "nebulaAmt": 12, "brightness": 135, "density": 80}),
            ("Quiet Night Sky", {"starMode": 2, "density": 70, "nebulaAmt": 14,
                                 "milkyWayAmt": 55, "twinkleAmt": 65,
                                 "shootingFreq": 4}),
            ("Parallax Drift", {"starMode": 1, "speed": 0.8, "driftAngle": 65,
                                "nebulaAmt": 55, "dustAmt": 45}),
            ("Nebula Deep Field", {"starMode": 2, "nebulaAmt": 130,
                                   "nebulaColor1": "#1B2A6E",
                                   "nebulaColor2": "#8C2A6E", "density": 95,
                                   "milkyWayAmt": 10}),
            ("Milky Way Arch", {"starMode": 2, "milkyWayAmt": 130,
                                "milkyWayAngle": 48, "milkyWayWidth": 34,
                                "density": 85, "nebulaAmt": 20}),
            ("Golden Cluster", {"warmColor": "#FFC98A", "coolColor": "#FFE9C9",
                                "tempVariation": 30, "density": 120,
                                "starMode": 1, "speed": 0.3, "nebulaAmt": 35,
                                "nebulaColor1": "#4A2A10", "nebulaColor2": "#6E3A14"}),
            ("Ice Blue Void", {"warmColor": "#CFE6FF", "coolColor": "#7FB2FF",
                               "nebulaColor1": "#0A1E4E", "nebulaColor2": "#123A6E",
                               "density": 45, "brightness": 95, "starMode": 0,
                               "speed": 0.35}),
            ("Over Source Stars", {"backgroundMode": 2, "blendMode": 1,
                                   "density": 60, "nebulaAmt": 18,
                                   "starMode": 2, "brightness": 130}),
            ("Transparent Overlay", {"backgroundMode": 1, "density": 75,
                                     "nebulaAmt": 30, "starMode": 1,
                                     "speed": 0.5}),
            ("Spike Telescope", {"spikeAmt": 120, "spikeLength": 34,
                                 "density": 38, "starSize": 3.2,
                                 "starMode": 2, "brightness": 150}),
            ("Shooting Star Shower", {"shootingFreq": 42, "shootingBright": 190,
                                      "starMode": 2, "density": 65,
                                      "milkyWayAmt": 45}),
            ("Slow Rotation Cosmos", {"rotationSpeed": 2.2, "starMode": 2,
                                      "nebulaAmt": 80, "density": 80,
                                      "milkyWayAmt": 70, "twinkleAmt": 55}),
         ], [{"body": STAR_BODY}], margin=32)

    emit("light-leaks", "Uni.OverLight", "Universe Stylize",
         "Washed-out light leaks and lens-flare textures over footage: blend mode, opacity, brightness, saturation, hue, flicker and flip, plus procedural leak styles, palettes, drift, halation and fringe. Leaks are generated, not optically captured.",
         "Uni.OverLight", "Red Giant Universe", LEAK_PARAMS, [
            ("Golden Corner", {"leakStyle": 0, "leakPos": [0.9, 0.08],
                               "color1": "#7A2A05", "color2": "#F07A14",
                               "color3": "#FFD98A", "leakOpacity": 72}),
            ("Red Edge Burn", {"leakStyle": 1, "color1": "#4A0505",
                               "color2": "#C81E0A", "color3": "#FF8A5C",
                               "flicker": 55, "leakOpacity": 78}),
            ("Soft Center Bloom", {"leakStyle": 2, "softness": 92,
                                   "leakScale": 150, "leakOpacity": 45,
                                   "color2": "#F0A84D", "color3": "#FFE9BE"}),
            ("Diagonal Streak", {"leakStyle": 3, "leakCount": 2,
                                 "leakAspect": 260, "leakRotation": 24,
                                 "color2": "#E85D1A", "flicker": 40}),
            ("Double Leak", {"leakStyle": 4, "leakCount": 5, "edgeBias": 85,
                             "leakOpacity": 66, "driftAmt": 65}),
            ("Film Gate Top Bottom", {"leakStyle": 5, "leakCount": 4,
                                      "color1": "#5E1E05", "color2": "#E88A1A",
                                      "flicker": 62, "grainAmt": 30}),
            ("Rainbow Edge", {"leakStyle": 6, "color1": "#3A0A5E",
                              "color2": "#C82A8C", "color3": "#FFC46B",
                              "hueIntensity": 10, "edgeGlow": 80,
                              "colorCycle": 0.35}),
            ("Dream Haze", {"leakStyle": 7, "softness": 98, "leakScale": 210,
                            "leakOpacity": 38, "saturation": 70,
                            "color2": "#F2C894", "color3": "#FFF0D8",
                            "flicker": 12}),
            ("Top Flood Sunrise", {"leakStyle": 8, "leakCount": 4,
                                   "color2": "#F58A2A", "color3": "#FFE3A8",
                                   "brightness": 135, "shadowLift": 60}),
            ("Side Flare Anamorphic", {"leakStyle": 9, "leakAspect": 340,
                                       "fringe": 9, "color2": "#3A7BD5",
                                       "color3": "#BFE0FF", "hueColor": "#3A7BD5",
                                       "hueIntensity": 45}),
            ("Bottom Ember Glow", {"leakStyle": 10, "color1": "#3A0D02",
                                   "color2": "#B83A0A", "color3": "#FF9A4D",
                                   "pulseAmt": 45, "pulseSpeed": 0.8}),
            ("Full Wash Blowout", {"leakStyle": 11, "leakOpacity": 85,
                                   "brightness": 160, "hotCore": 140,
                                   "highlightBurn": 90, "blendMode": 2}),
            ("Vintage Flicker", {"leakStyle": 0, "flicker": 85,
                                 "flickerSpeed": 5.5, "grainAmt": 42,
                                 "saturation": 82, "leakOpacity": 58,
                                 "driftSpeed": 0.9}),
         ], [{"body": LEAK_PASS1, "scale": 0.25},
             {"body": LEAK_PASS2, "inputs": ["fxa"]}], margin=64)

    emit("day-for-night", "Uni.Day For Night", "Universe Color",
         "Turn daylight into a convincing night grade: exposure in stops, moonlight tint, sky darkening by brightness and horizon, scotopic shift, protected warm practical lights with glow, plus optional stars, moon and ground fog. No semantic sky detection.",
         "Uni.Day For Night", "Red Giant Universe", DFN_PARAMS, [
            ("Classic Moonlight", {"exposureStops": -2.6, "blueShift": 58,
                                   "skyDarken": 85, "moonAmt": 60}),
            ("Blue Hour", {"exposureStops": -1.4, "blueShift": 34,
                           "saturation": 68, "skyDarken": 55, "starAmt": 18,
                           "moonAmt": 25, "practicalAmt": 95}),
            ("Deep Night", {"exposureStops": -3.4, "saturation": 38,
                            "skyDarken": 95, "starAmt": 95, "contrastAmt": 52,
                            "grainAmt": 34}),
            ("Horror Woods", {"exposureStops": -3.0, "moonlightColor": "#6E8C6E",
                              "shadowTint": "#0E2A1A", "fogAmt": 62,
                              "fogColor": "#1A3026", "scotopicAmt": 70,
                              "starAmt": 30}),
            ("City Practicals", {"exposureStops": -2.2, "practicalAmt": 130,
                                 "lightGlow": 95, "practicalThresh": 48,
                                 "skyDarken": 70, "starAmt": 12}),
            ("Desert Night", {"exposureStops": -2.5, "moonlightColor": "#9AB4D8",
                              "saturation": 60, "starAmt": 110,
                              "starDensity": 80, "moonAmt": 85,
                              "moonPos": [0.22, 0.16], "fogAmt": 8}),
            ("Overcast Night", {"exposureStops": -2.8, "saturation": 30,
                                "softnessAmt": 62, "starAmt": 0, "moonAmt": 12,
                                "moonGlow": 130, "contrastAmt": 14}),
            ("Stranger Glow", {"exposureStops": -2.7, "lightGlow": 120,
                               "practicalColor": "#FF9A3C", "fogAmt": 45,
                               "blueShift": 66, "clarityAmt": 38}),
            ("Silver Screen Night", {"saturation": 6, "exposureStops": -2.3,
                                     "contrastAmt": 58, "moonlightAmt": 25,
                                     "tintBalance": 22, "grainAmt": 40}),
            ("Teal Night Grade", {"moonlightColor": "#4E9CA8",
                                  "shadowTint": "#0A2E3A", "midTint": "#1E5E6E",
                                  "blueShift": 30, "saturation": 66}),
            ("Dawn Reverse", {"exposureStops": -1.1, "blueShift": 18,
                              "skyDarken": 38, "practicalAmt": 110,
                              "starAmt": 6, "moonAmt": 18}),
            ("Full Moon Bright", {"exposureStops": -1.9, "moonAmt": 130,
                                  "moonSize": 7, "moonGlow": 110,
                                  "clarityAmt": 45, "skyDarken": 72}),
            ("Foggy Graveyard", {"exposureStops": -3.1, "fogAmt": 85,
                                 "fogHeight": 52, "softnessAmt": 55,
                                 "starAmt": 16, "moonAmt": 55,
                                 "scotopicAmt": 62}),
         ], [{"body": DFN_PASS1, "scale": 0.5},
             {"body": DFN_PASS2, "inputs": ["fxa"]}], margin=64)

    emit("unmult", "Uni.Unmult", "Universe Utilities",
         "Create alpha from footage on black (or white): background presets, invert and tolerance, plus channel choice, black/white points, alpha gamma, spill and fringe cleanup, edge grow/shrink, matte refinement and view modes for fire, smoke, flares and water.",
         "Uni.Unmult", "Red Giant Universe", UNMULT_PARAMS, [
            ("Fire On Black", {"bgPreset": 0, "tolerance": 3, "alphaGamma": 0.9,
                               "saturationBoost": 112, "detailRestore": 55}),
            ("Smoke Soft", {"tolerance": 6, "kneeSoftness": 45, "matteBlur": 2.5,
                            "noiseCleanup": 55, "alphaGamma": 1.25}),
            ("Lens Flare Clean", {"tolerance": 2, "colorPreserve": 100,
                                  "fringeAmt": 60, "edgeBlur": 0.6}),
            ("White Background Logo", {"bgPreset": 1, "tolerance": 8,
                                       "spillAmt": 80, "despillSat": 45}),
            ("Inverted Matte", {"invertAlpha": True, "tolerance": 5}),
            ("Hard Matte Cutout", {"tolerance": 18, "kneeSoftness": 2,
                                   "edgeContrast": 85, "alphaContrast": 60}),
            ("Ghostly Wisps", {"alphaGain": 62, "alphaGamma": 1.5,
                               "shadowDetail": 80, "matteDensity": 70}),
            ("Dense Core", {"matteDensity": 190, "interiorFill": 65,
                            "alphaGain": 125, "highlightDetail": 60}),
            ("Checker Preview", {"viewMode": 2, "checkerSize": 32}),
            ("Matte View", {"viewMode": 1}),
            ("On Blue Comp Check", {"viewMode": 5, "viewColor": "#1E4FD8",
                                    "fringeAmt": 70}),
            ("Noisy Plate Cleanup", {"noiseCleanup": 85, "tolerance": 14,
                                     "matteBlur": 3.5, "detailRestore": 25,
                                     "edgeGrow": -3}),
            ("Grow Edges", {"edgeGrow": 7, "edgeBlur": 3, "alphaFeather": 55,
                            "fringeWidth": 8, "fringeAmt": 65}),
         ], [{"body": UNMULT_PASS1, "scale": 0.5},
             {"body": UNMULT_PASS2, "inputs": ["fxa"]}], margin=64)

    emit("shadow", "Shadow", "Red Giant Composite",
         "Project a realistic floor shadow from any source: T-bar style axis plane with slant and height, alpha/lightness/channel sources, two shadow colors, progressive softness, fade, bend with seam, displacement and contact darkening.",
         "Shadow", "Red Giant VFX", SHADOW_PARAMS, [
            ("Soft Floor Shadow", {"shadowOpacity": 52, "softness": 22,
                                   "slantHeight": [0.62, 1.0]}),
            ("Long Evening Shadow", {"slantHeight": [0.92, 1.05],
                                     "scaleShadow": 120, "shadowOpacity": 48,
                                     "softness": 30, "fadeLength": 130,
                                     "shadowColor": "#14102E"}),
            ("Hard Noon Shadow", {"slantHeight": [0.54, 0.96], "scaleShadow": 38,
                                  "softness": 4, "shadowOpacity": 72,
                                  "contactOpacity": 65}),
            ("Contact Only", {"scaleShadow": 22, "shadowOpacity": 30,
                              "contactOpacity": 85, "contactSoftness": 16,
                              "softness": 10}),
            ("Wall Shadow Left", {"axisSetup": 2, "axisStart": [0.22, 0.5],
                                  "slantHeight": [0.02, 0.42],
                                  "shadowOpacity": 55, "softness": 20}),
            ("Ceiling Shadow", {"axisSetup": 1, "axisStart": [0.5, 0.16],
                                "slantHeight": [0.38, -0.05],
                                "shadowOpacity": 50, "softness": 18}),
            ("Bent Floor To Wall", {"enableBend": True, "bendCenter": [0.55, 0.92],
                                    "bendSlant": [0.85, 1.02], "seamIntensity": 45,
                                    "shadowOpacity": 58}),
            ("Colored Gel Shadow", {"shadowColor": "#2A0E4E",
                                    "addSecondColor": True,
                                    "secondColor": "#05020F",
                                    "shadowOpacity": 68, "brightness": 1.4}),
            ("Lightness Shadow", {"shadowSource": 1, "shadowOpacity": 62,
                                  "softness": 14}),
            ("Rippled Floor", {"rippleAmt": 16, "rippleFreq": 9,
                               "dispHoriz": 10, "shadowOpacity": 55}),
            ("Shadow Only Plate", {"shadowOnly": True, "shadowOpacity": 80,
                                   "softness": 12}),
            ("Faint Ambient Occlusion", {"shadowOpacity": 26, "softness": 42,
                                        "scaleShadow": 45,
                                        "contactOpacity": 55,
                                        "fadeLength": 60}),
            ("Dramatic Slant", {"slantHeight": [0.98, 0.98], "scaleShadow": 150,
                                "softness": 26, "softnessType": 3,
                                "shadowOpacity": 66, "fadeType": 1}),
         ], [{"body": SHADOW_BODY}], margin=1024)

    emit("reflection", "Reflection", "Red Giant Composite",
         "Instant realistic floor reflection: axis plane with slant and height, progressive softness, fade types, scale and offset, bend with seam, displacement-map or water ripple, surface tint and fresnel brightening.",
         "Reflection", "Red Giant VFX", REFL_PARAMS, [
            ("Polished Floor", {"reflOpacity": 58, "softness": 7,
                                "rippleAmt": 0, "dispHoriz": 0,
                                "fadeLength": 70}),
            ("Calm Lake", {"reflOpacity": 72, "softness": 10, "rippleAmt": 9,
                           "rippleFreq": 6, "rippleSpeed": 0.5,
                           "tintAmt": 38, "axisStart": [0.06, 0.72]}),
            ("Choppy Water", {"rippleAmt": 22, "rippleFreq": 13,
                              "rippleSpeed": 1.6, "softness": 16,
                              "dispHoriz": 26, "reflOpacity": 66}),
            ("Mirror Sharp", {"softness": 1.5, "reflOpacity": 88,
                              "rippleAmt": 0, "dispHoriz": 0, "tintAmt": 6,
                              "fadeLength": 120, "scaleReflection": 100}),
            ("Frosted Glass", {"softness": 46, "softnessAspect": 2.6,
                               "reflOpacity": 52, "rippleAmt": 2,
                               "fadeLength": 62}),
            ("Wet Pavement", {"softness": 20, "softnessAspect": 3.2,
                              "reflOpacity": 48, "rippleAmt": 5,
                              "tintColor": "#5E6E82", "tintAmt": 45,
                              "fresnelAmt": 65}),
            ("Bent Shore Line", {"enableBend": True, "bendCenter": [0.5, 0.92],
                                 "bendSlant": [0.72, 1.08], "seamIntensity": 40,
                                 "rippleAmt": 12}),
            ("Golden Sunset Water", {"tintColor": "#E8A85C", "tintAmt": 55,
                                     "brightness": 1.25, "rippleAmt": 13,
                                     "reflOpacity": 74, "saturation": 108}),
            ("Reflection Only", {"reflectionOnly": True, "reflOpacity": 85,
                                 "softness": 9}),
            ("Wall Mirror Right", {"axisSetup": 3, "axisStart": [0.8, 0.5],
                                   "slantHeight": [1.02, 0.5], "softness": 5,
                                   "rippleAmt": 0, "dispHoriz": 0}),
            ("Faint Ghost Reflection", {"reflOpacity": 28, "softness": 26,
                                        "fadeLength": 48, "fadeType": 1}),
            ("Ice Surface", {"tintColor": "#BFE0F2", "tintAmt": 48,
                             "softness": 13, "rippleAmt": 3,
                             "fresnelAmt": 80, "brightness": 1.15}),
            ("Long Slant Reflection", {"slantHeight": [0.78, 1.08],
                                       "scaleReflection": 125, "softness": 18,
                                       "softnessType": 3, "reflOpacity": 64}),
         ], [{"body": REFL_BODY}], margin=1024)


if __name__ == "__main__":
    main()
