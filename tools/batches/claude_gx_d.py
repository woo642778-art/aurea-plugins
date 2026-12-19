#!/usr/bin/env python3
"""Group D rebuild: 12 Red Giant Universe stylize/glow effects."""
from claude_gx_common import F, I, B, E, C, P, A, FINISH, emit as _emit_raw

STY = "Universe Stylize"
GLOW = "Universe Blur & Glow"
V = "Red Giant Universe"


def pr(*items):
    assert len(items) == 13, len(items)
    return list(items)



# ---- v3 pass: missing original controls (before FINISH/ext) ----
# Research: docs/research/claude_gx.md + Maxon help Analog/Glitch/
# Holomatrix II/Retrograde/Long Shadow (2026-12-19). v3_apply runs on the
# core result before gx_finish/ext.
def _v3_blend():
    return F("blendWithOriginal", "Blend with Original (%)", 0, 0, 100)

V3 = {
"crt": {"fix": {"aspectMode": {"options": ["4:3 CRT", "1:1 Square", "16:9 Widescreen",
                                           "5:4 PC", "16:10 Widescreen PC"],
                               "default": 0},
                "temperature": {"label": "Temperature"},
                "staticNoise": {"label": "Static Amount (%)"}},
  "params": [
    F("phaseAmt", "Phase", 0, -100, 100),
    F("filterAmt", "Filter", 0, -100, 100),
    F("imageContrast", "Image Contrast (%)", 0, -100, 100),
    F("chromaSplit", "Chroma Split (px)", 0, -40, 40),
    F("lumaContrast", "Luma Contrast (%)", 0, -100, 100),
    F("blackLevel", "Black Level", 0, 0, 100),
    F("screenBrightness", "Screen Brightness (%)", 100, 0, 300),
    F("sharpnessAmt", "Sharpness (%)", 100, 0, 200),
    C("analogTint", "Tint Color", "#FFFFFF"),
    F("analogTintAmt", "Tint Amount (%)", 0, 0, 100),
    F("staticDisplacement", "Static Displacement (%)", 0, 0, 100),
    F("scrambleAmount", "Scramble Amount (%)", 0, 0, 100),
    F("scrambleScale", "Scramble Scale", 24, 2, 200),
    F("scrambleSpeed", "Scramble Speed", 1, 0, 10)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    float q_t = aurea.time.x;
    if (scrambleAmount > 0.1 || staticDisplacement > 0.1) {
        vec2 q_n = vec2(fx_noise(fx_px(q_uv) / max(scrambleScale, 1.0)
                        + q_t * scrambleSpeed),
                        fx_noise(fx_px(q_uv) / max(scrambleScale, 1.0) + 31.7
                        - q_t * scrambleSpeed)) - 0.5;
        vec2 q_off = fx_uv(q_n * (scrambleAmount * 0.6 + staticDisplacement * 0.3));
        q_c = mix(q_c, fx_straight(fx_src(q_uv + q_off)).rgb, 0.8);
    }
    if (abs(chromaSplit) > 0.05) {
        vec2 q_off = fx_uv(vec2(chromaSplit, 0.0));
        q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.75);
        q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.75);
    }
    q_c = gx_hue(q_c, phaseAmt * 0.9);
    float q_l = fx_luma(q_c);
    q_c += vec3((q_l - 0.5) * filterAmt * 0.004);
    q_c = gx_contrast(q_c, imageContrast * 0.01);
    q_c = mix(q_c, vec3(pow(clamp(q_l, 0.0, 1.0), 1.0 + lumaContrast * 0.01))
            * (q_c / max(vec3(q_l), vec3(0.001))), 0.6);
    q_c = q_c * (1.0 - blackLevel * 0.006) + vec3(blackLevel * 0.004);
    q_c *= screenBrightness * 0.01;
    if (sharpnessAmt < 99.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 4.0, 12));
        q_c = mix(q_b.rgb, q_c, clamp(sharpnessAmt * 0.01, 0.0, 1.0));
    } else if (sharpnessAmt > 100.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 3.0, 12));
        q_c = max(q_c + (q_c - q_b.rgb) * (sharpnessAmt - 100.0) * 0.01, vec3(0.0));
    }
    q_c = mix(q_c, q_c * analogTint.rgb * 2.0, analogTintAmt * 0.01);
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
"""},
"datamosh": {"params": [
    F("vectorQuantize", "Motion Vector Quantize (%)", 50, 0, 100),
    F("dctBlockSize", "DCT Block Size (px)", 8, 2, 64),
    F("dctQuality", "DCT Quality (%)", 55, 0, 100),
    F("motionSearchRadius", "Motion Search Radius (px)", 32, 1, 256),
    F("skipBlockAmt", "Skip Blocks (%)", 30, 0, 100),
    F("intraRefresh", "Intra Refresh (%)", 8, 0, 100),
    I("sliceCount", "Slice Count", 8, 1, 64),
    F("errorConcealment", "Error Concealment (%)", 40, 0, 100),
    F("residualGain", "Residual Gain (%)", 100, 0, 300),
    F("chromaMelt", "Chroma Melt (%)", 30, 0, 100),
    _v3_blend(), B("viewVectors", "View Motion Vectors", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv);
    vec2 q_block = floor(q_px / max(dctBlockSize, 1.0));
    float q_hash = fx_hash(q_block + floor(aurea.time.y * 0.5));
    float q_skip = step(q_hash, skipBlockAmt * 0.01);
    float q_intra = step(1.0 - intraRefresh * 0.01, q_hash);
    q_c = mix(q_c, q_o.rgb, q_intra * 0.85);
    q_c = mix(q_c, q_c * 0.92 + q_o.rgb * 0.08, q_skip * 0.5);
    float q_slice = floor(q_uv.y * float(sliceCount));
    float q_sh = fx_hash(vec2(q_slice, floor(aurea.time.y)));
    vec2 q_off = fx_uv(vec2((q_sh - 0.5) * motionSearchRadius
                    * vectorQuantize * 0.01, 0.0));
    q_c = mix(q_c, fx_straight(fx_src(q_uv + q_off)).rgb,
              step(0.75, q_sh) * 0.55);
    float q_steps = mix(4.0, 64.0, dctQuality * 0.01);
    q_c = mix(q_c, floor(clamp(q_c, 0.0, 1.0) * q_steps) / q_steps,
              (1.0 - dctQuality * 0.01) * 0.7);
    q_c += (q_c - q_o.rgb) * (residualGain * 0.01 - 1.0) * 0.5;
    vec3 q_chroma = q_c - vec3(fx_luma(q_c));
    vec4 q_bl = fx_straight(fx_blur_src(q_uv, 10.0, 12));
    q_c = vec3(fx_luma(q_c)) + mix(q_chroma, q_bl.rgb - vec3(fx_luma(q_bl.rgb)),
          chromaMelt * 0.01);
    if (errorConcealment > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 6.0, 12));
        q_c = mix(q_c, q_b.rgb, errorConcealment * 0.003 * q_skip);
    }
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewVectors > 0.5) return vec4(q_hash, q_sh, q_skip, 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"edge-glow": {"params": [
    E("inputChannel", "Input Channel", ["RGB and Alpha", "Red", "Green", "Blue",
                                        "Alpha", "Lightness", "Luminance"], 0),
    F("glowIntensity", "Intensity (%)", 100, 0, 300),
    F("glowWidth", "Glow Width (%)", 100, 10, 400),
    F("glowHeight", "Glow Height (%)", 100, 10, 400),
    F("glowGamma", "Gamma", 1, 0.2, 4),
    F("colorStrength", "Color Strength (%)", 60, 0, 100),
    F("aberrationX", "Aberration X (px)", 0, -40, 40),
    F("aberrationY", "Aberration Y (px)", 0, -40, 40),
    F("redScale", "Aberration Red Scale (%)", 100, 0, 300),
    F("greenScale", "Aberration Green Scale (%)", 100, 0, 300),
    F("blueScale", "Aberration Blue Scale (%)", 100, 0, 300),
    F("chromaticSaturation", "Chromatic Saturation (%)", 100, 0, 300)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_ch = int(floor(inputChannel + 0.5));
    float q_sel = q_ch == 1 ? q_o.r : q_ch == 2 ? q_o.g : q_ch == 3 ? q_o.b
                : q_ch == 4 ? q_o.a : fx_luma(q_o.rgb);
    vec2 q_off = fx_uv(vec2(aberrationX, aberrationY));
    vec3 q_ab = vec3(fx_straight(fx_src(q_uv + q_off * redScale * 0.01)).r,
                     fx_straight(fx_src(q_uv + q_off * greenScale * 0.01)).g,
                     fx_straight(fx_src(q_uv - q_off * blueScale * 0.01)).b);
    q_c = mix(q_c, q_ab, clamp(length(q_off) * 400.0, 0.0, 0.8));
    q_c = gx_sat(q_c, chromaticSaturation * 0.01);
    vec4 q_bx = fx_straight(fx_blur_src(q_uv, max(glowWidth * 0.08, 0.5), 12));
    vec4 q_by = fx_straight(fx_blur_src(q_uv, max(glowHeight * 0.08, 0.5), 12));
    vec3 q_glow = (q_bx.rgb + q_by.rgb) * 0.5 * q_sel;
    q_c += q_glow * glowIntensity * 0.003 * colorStrength * 0.01;
    q_a = max(q_a, clamp(q_sel * glowIntensity * 0.002, 0.0, 1.0));
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(glowGamma, 0.05)));
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
"""},
"glitch": {"fix": {"colorDisplace": {"label": "WG - Color Displacement"}},
  "params": [
    F("sgPatternSize", "SG - Pattern Size (px)", 12, 1, 100),
    F("sgDiffGlitches", "SG - Difference Glitches (%)", 20, 0, 100),
    B("sgColorDisplace", "SG - Color Displacement", True),
    B("sgDiffDisplace", "SG - Difference Displacement", False),
    F("wgPatternSize", "WG - Pattern Size (px)", 18, 1, 100),
    B("wgDiffDisplace", "WG - Difference Displacement", False),
    F("glitchSize", "Glitch Size (%)", 100, 10, 400),
    F("colorSaturation", "Color Saturation (%)", 100, 0, 300),
    F("displacementAmt", "Displacement (%)", 50, 0, 200),
    E("colorMode", "Color Mode", ["Source", "Saturated", "Inverted", "Mono"], 0),
    _v3_blend(), B("viewGlitchMask", "View Glitch Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv);
    float q_frame = floor(aurea.time.y);
    float q_sg = step(0.72, fx_hash(vec2(floor(q_px.y / max(sgPatternSize, 1.0)),
                                         q_frame)));
    float q_wg = step(0.8, fx_hash(vec2(floor(q_px.y / max(wgPatternSize, 1.0)),
                                        q_frame + 13.0)));
    float q_mask = clamp(q_sg * 0.6 + q_wg, 0.0, 1.0) * glitchSize * 0.01;
    if (sgColorDisplace > 0.5) {
        vec2 q_off = fx_uv(vec2((fx_hash(vec2(q_frame, 3.0)) - 0.5)
                        * displacementAmt * 0.4 * q_sg, 0.0));
        q_c = mix(q_c, fx_straight(fx_src(q_uv + q_off)).rgb, q_sg * 0.7);
    }
    if (sgDiffDisplace > 0.5)
        q_c = mix(q_c, abs(q_c - q_o.rgb), q_sg * sgDiffGlitches * 0.01);
    if (wgDiffDisplace > 0.5)
        q_c = mix(q_c, abs(q_c - vec3(0.5)) * 2.0, q_wg * 0.6);
    int q_cm = int(floor(colorMode + 0.5));
    if (q_cm == 1) q_c = gx_sat(q_c, 1.8);
    else if (q_cm == 2) q_c = mix(q_c, max(vec3(1.0) - q_c, vec3(0.0)), q_mask * 0.7);
    else if (q_cm == 3) q_c = mix(q_c, vec3(fx_luma(q_c)), q_mask * 0.8);
    q_c = gx_sat(q_c, colorSaturation * 0.01);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewGlitchMask > 0.5) return vec4(vec3(clamp(q_mask, 0.0, 1.0)), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"halftone": {"params": [
    E("patternType", "Pattern Type", ["CMYK Printer", "Monitor", "LED Screen",
                                      "Newsprint", "Pointillism"], 0),
    F("dotSpacing", "Dot Spacing (px)", 10, 2, 80),
    A("screenAngle", "Screen Angle", 0),
    F("inkOpacity", "Ink Opacity (%)", 100, 0, 100),
    F("paperBrightness", "Paper Brightness (%)", 100, 0, 200),
    F("dotOverlap", "Dot Overlap (%)", 20, 0, 100),
    F("channelOffset", "Channel Offset (px)", 0, -20, 20),
    F("thresholdLevel", "Threshold Level (%)", 50, 0, 100),
    F("dotGamma", "Dot Gamma", 1, 0.2, 4),
    F("blendOriginalAmt", "Blend with Original (%)", 0, 0, 100),
    B("viewPlates", "View Plates", False),
    F("alphaDots", "Alpha Dots (%)", 100, 0, 100)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_p = fx_rot(fx_px(q_uv), screenAngle);
    vec2 q_cell = fract(q_p / max(dotSpacing, 1.0)) - 0.5;
    float q_dot = smoothstep(0.5, 0.1, length(q_cell));
    int q_pt = int(floor(patternType + 0.5));
    float q_pat = q_pt == 1 ? smoothstep(0.5, 0.0, abs(q_cell.x))
                : q_pt == 2 ? step(0.35, q_dot)
                : q_pt == 3 ? q_dot * 0.85
                : q_pt == 4 ? smoothstep(0.7, 0.0, length(q_cell)) : q_dot;
    q_c = mix(q_c * paperBrightness * 0.01, q_c,
              mix(1.0, q_pat, dotOverlap * 0.01));
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(dotGamma, 0.05)));
    if (abs(channelOffset) > 0.05) {
        vec2 q_off = fx_uv(vec2(channelOffset, 0.0));
        q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.6);
        q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.6);
    }
    q_c *= inkOpacity * 0.01;
    q_c = mix(vec3(step(thresholdLevel * 0.01, fx_luma(q_c))), q_c, 0.85);
    q_a = mix(q_o.a, q_a * mix(1.0, q_pat, 0.5), clamp(alphaDots * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewPlates > 0.5) return vec4(vec3(q_pat), 1.0);
    return mix(q_out, q_o, clamp(blendOriginalAmt * 0.01, 0.0, 1.0));
}
"""},
"hex-tile": {"params": [
    F("tileDepth", "Tile Depth (%)", 30, 0, 100),
    F("groutGlow", "Grout Glow (%)", 0, 0, 200),
    C("groutGlowColor", "Grout Glow Color", "#7FD4FF"),
    F("randomRotation", "Random Tile Rotation (deg)", 0, 0, 180),
    F("cellWarp", "Cell Warp (%)", 0, 0, 100),
    F("mosaicBlend", "Mosaic Blend (%)", 100, 0, 100),
    F("edgeHighlight", "Edge Highlight (%)", 30, 0, 200),
    F("shadowDirection", "Shadow Direction (deg)", 135, -360, 360),
    F("tileSaturation", "Tile Saturation (%)", 100, 0, 300),
    F("alphaTiles", "Alpha Tiles (%)", 100, 0, 100),
    _v3_blend(), B("viewCells", "View Cell Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv);
    vec2 q_cell = floor(q_px / 36.0);
    float q_h = fx_hash(q_cell);
    vec2 q_f = fract(q_px / 36.0) - 0.5;
    float q_edge = smoothstep(0.42, 0.5, max(abs(q_f.x), abs(q_f.y)));
    q_c *= 1.0 - q_edge * tileDepth * 0.004;
    q_c += groutGlowColor.rgb * q_edge * groutGlow * 0.01;
    vec2 q_dir = vec2(cos(shadowDirection * 0.0174533),
                      sin(shadowDirection * 0.0174533));
    q_c *= 1.0 + dot(q_f, q_dir) * edgeHighlight * 0.004;
    q_c = gx_hue(q_c, (q_h - 0.5) * randomRotation * 0.4);
    if (cellWarp > 0.1) {
        vec2 q_off = fx_uv((vec2(fx_noise(q_px * 0.02), fx_noise(q_px * 0.02 + 9.0))
                     - 0.5) * cellWarp * 0.3);
        q_c = mix(q_c, fx_straight(fx_src(q_uv + q_off)).rgb, 0.6);
    }
    q_c = gx_sat(q_c, tileSaturation * 0.01);
    q_c = mix(q_o.rgb, q_c, mosaicBlend * 0.01);
    q_a = mix(q_o.a, q_a, clamp(alphaTiles * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewCells > 0.5) return vec4(vec3(q_h), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"holomatrix": {"params": [
    _v3_blend(),
    B("colorizationOn", "Colorization", True),
    F("sourceBrightness", "Source Brightness", 0, -100, 100),
    F("sourceContrast", "Source Contrast", 0, -100, 100),
    C("colorHighlights", "Color - Highlights", "#BFE8FF"),
    C("colorMidtones", "Color - Midtones", "#2F7BFF"),
    C("colorShadows", "Color - Shadows", "#000000"),
    F("colorizeAmt", "Colorize (%)", 65, 0, 100),
    F("glowThreshold", "Glow Threshold (%)", 45, 0, 100),
    F("glowIntensity", "Glow Intensity (%)", 55, 0, 100),
    F("secondaryGlowRadius", "Secondary Glow Radius (px)", 42, 0, 240),
    E("scanDirection", "Scan Lines Direction", ["Horizontal", "Vertical",
                                                 "Horizontal and Vertical"], 0),
    B("scanLineFix", "Scan Line Fix", False),
    B("disableScaling", "Disable Scaling", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    q_c += vec3(sourceBrightness * 0.003);
    q_c = gx_contrast(q_c, sourceContrast * 0.01);
    if (colorizationOn > 0.5) {
        float q_l = clamp(fx_luma(q_c), 0.0, 1.0);
        vec3 q_grad = mix(colorShadows.rgb, colorMidtones.rgb,
                          smoothstep(0.0, 0.55, q_l));
        q_grad = mix(q_grad, colorHighlights.rgb, smoothstep(0.5, 1.0, q_l));
        q_c = mix(q_c, q_grad * (0.35 + q_l), colorizeAmt * 0.01);
    }
    vec4 q_b = fx_straight(fx_blur_src(q_uv, max(secondaryGlowRadius, 1.0), 16));
    float q_hi = gx_softknee(fx_luma(q_b.rgb), glowThreshold * 0.01, 0.4);
    q_c += q_b.rgb * q_hi * glowIntensity * 0.008;
    q_a = max(q_a, clamp(q_b.a * q_hi * glowIntensity * 0.004, 0.0, 1.0));
    vec2 q_px = fx_px(q_uv);
    float q_pitch = disableScaling > 0.5 ? 3.0 : 4.0;
    if (scanLineFix > 0.5) q_pitch = floor(q_pitch);
    int q_sd = int(floor(scanDirection + 0.5));
    float q_line = 1.0;
    if (q_sd == 0 || q_sd == 2)
        q_line *= 0.75 + 0.25 * smoothstep(0.0, 0.5, fract(q_px.y / q_pitch));
    if (q_sd == 1 || q_sd == 2)
        q_line *= 0.75 + 0.25 * smoothstep(0.0, 0.5, fract(q_px.x / q_pitch));
    q_c *= q_line;
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"long-shadow": {"fix": {"shadowColor": {"label": "Color"},
                        "maskFeather": {"label": "Mask Feather Size (%)"},
                        "endColor": {"label": "End Color"}},
  "params": [
    B("showMask", "Mask: Show Mask", False),
    E("maskShape", "Mask: Shape", ["Rectangle", "Ellipse"], 0),
    A("maskAngle", "Mask: Angle", 0),
    F("maskHeight", "Mask: Height (%)", 70, 1, 300),
    B("maskInvert", "Mask: Invert", False),
    F("cropFeather", "Source Crop Feather (%)", 10, 0, 100),
    F("shadowBlur", "Shadow Blur (px)", 0, 0, 80),
    F("shadowSaturation", "Shadow Saturation (%)", 100, 0, 300),
    F("sourceSharpness", "Source Sharpness (%)", 100, 0, 200),
    F("alphaShadow", "Alpha Shadow (%)", 100, 0, 200),
    _v3_blend(), B("viewShadowMask", "View Shadow Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_d = fx_rot(q_uv - maskPos, maskAngle);
    vec2 q_half = vec2(maskWidth, maskHeight) * 0.005;
    float q_dist = int(floor(maskShape + 0.5)) == 1
                 ? length(q_d / max(q_half, vec2(0.01)))
                 : max(abs(q_d.x) / max(q_half.x, 0.01),
                       abs(q_d.y) / max(q_half.y, 0.01));
    float q_m = 1.0 - smoothstep(1.0 - maskFeather * 0.01, 1.0, q_dist);
    if (maskInvert > 0.5) q_m = 1.0 - q_m;
    if (showMask > 0.5 || viewShadowMask > 0.5)
        return vec4(mix(q_o.rgb, vec3(0.7, 0.1, 0.1), q_m * 0.7), 1.0);
    if (enableMask > 0.5) q_c = mix(q_o.rgb, q_c, q_m);
    float q_crop = smoothstep(crop1 * 0.01, crop1 * 0.01 + cropFeather * 0.005, q_uv.x)
                 * smoothstep(crop2 * 0.01, crop2 * 0.01 - cropFeather * 0.005, q_uv.x);
    if (enableCrop > 0.5) q_c = mix(q_o.rgb, q_c, q_crop);
    if (shadowBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, shadowBlur, 16));
        q_c = mix(q_c, q_b.rgb, 0.55); q_a = mix(q_a, q_b.a, 0.4);
    }
    q_c = gx_sat(q_c, shadowSaturation * 0.01);
    if (sourceSharpness > 100.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 3.0, 12));
        q_c = max(q_c + (q_o.rgb - q_b.rgb) * (sourceSharpness - 100.0) * 0.01,
                  vec3(0.0));
    }
    q_a = mix(q_o.a, q_a, clamp(alphaShadow * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"pixel-sort": {"params": [
    E("thresholdMode", "Threshold Mode", ["Brightness", "Saturation", "Hue",
                                          "Red", "Green", "Blue", "Alpha"], 0),
    E("sortDirection", "Sort Direction", ["Along Angle", "Horizontal",
                                          "Vertical", "Radial"], 0),
    F("spanRandom", "Span Randomness (%)", 30, 0, 100),
    F("colorSortWeight", "Color Sort Weight (%)", 50, 0, 100),
    F("streakFade", "Streak Fade (%)", 40, 0, 100),
    F("sortGamma", "Sort Gamma", 1, 0.2, 4),
    F("edgeThreshold", "Edge Threshold (%)", 25, 0, 100),
    F("alphaStreaks", "Alpha Streaks (%)", 100, 0, 200),
    F("streakSaturation", "Streak Saturation (%)", 100, 0, 300),
    F("sortBlur", "Sort Blur (px)", 0, 0, 40),
    _v3_blend(), B("viewSortMask", "View Sort Mask", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_tm = int(floor(thresholdMode + 0.5));
    vec3 q_hsv = fx_rgb2hsv(max(q_o.rgb, vec3(0.0)));
    float q_key = q_tm == 1 ? q_hsv.y : q_tm == 2 ? q_hsv.x
                : q_tm == 3 ? q_o.r : q_tm == 4 ? q_o.g
                : q_tm == 5 ? q_o.b : q_tm == 6 ? q_o.a : fx_luma(q_o.rgb);
    float q_mask = smoothstep(edgeThreshold * 0.01, edgeThreshold * 0.01 + 0.25, q_key);
    int q_sd = int(floor(sortDirection + 0.5));
    vec2 q_dir = q_sd == 1 ? vec2(1.0, 0.0) : q_sd == 2 ? vec2(0.0, 1.0)
               : q_sd == 3 ? normalize(q_uv - 0.5 + vec2(1e-5)) : fx_dir(sortAngle);
    float q_rand = fx_hash(floor(fx_px(q_uv) / 24.0) + floor(aurea.time.y * 0.25));
    vec2 q_off = fx_uv(q_dir * (20.0 + q_rand * spanRandom * 1.2) * q_mask);
    vec3 q_streak = fx_straight(fx_src(q_uv + q_off)).rgb;
    q_c = mix(q_c, q_streak, q_mask * streakFade * 0.008);
    q_c = mix(q_c, gx_sat(q_c, 1.6), colorSortWeight * 0.004 * q_mask);
    q_c = gx_sat(q_c, streakSaturation * 0.01);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(sortGamma, 0.05)));
    if (sortBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, sortBlur, 12));
        q_c = mix(q_c, q_b.rgb, 0.6);
    }
    q_a = mix(q_o.a, q_a, clamp(alphaStreaks * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewSortMask > 0.5) return vec4(vec3(q_mask), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"retro-pixel": {"params": [
    I("paletteCount", "Palette Colors", 16, 2, 256),
    F("pixelDensity", "Pixel Density (%)", 100, 5, 400),
    E("ditherPattern", "Dither Pattern", ["Ordered", "Error Diffuse (Approx)",
                                          "Threshold", "Custom", "Halftone"], 0),
    F("thresholdLevel", "Threshold Level (%)", 50, 0, 100),
    F("customPatternScale", "Custom Pattern Scale", 8, 1, 64),
    C("paletteColor5", "Custom Palette Color 5", "#3A6EA5"),
    C("paletteColor6", "Custom Palette Color 6", "#C0D6DF"),
    F("paletteGamma", "Palette Gamma", 1, 0.2, 4),
    F("alphaPixels", "Alpha Pixels (%)", 100, 0, 200),
    F("crtCurvature", "CRT Curvature (%)", 0, 0, 100),
    _v3_blend(), B("viewPalette", "View Palette Map", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv) * pixelDensity * 0.01;
    int q_dp = int(floor(ditherPattern + 0.5));
    float q_bayer = fract(dot(floor(mod(q_px, 4.0)), vec2(0.25, 0.0625)) * 4.0);
    float q_dith = q_dp == 1 ? fx_hash(floor(q_px)) - 0.5
                 : q_dp == 2 ? step(thresholdLevel * 0.01, fx_luma(q_c)) - 0.5
                 : q_dp == 3 ? sin(q_px.x / max(customPatternScale, 1.0) * 6.2831853) * 0.5
                 : q_dp == 4 ? smoothstep(0.5, 0.0, length(fract(q_px / 6.0) - 0.5)) - 0.5
                 : q_bayer - 0.5;
    float q_steps = clamp(float(paletteCount), 2.0, 64.0);
    q_c = floor(clamp(q_c + vec3(q_dith * 0.06), 0.0, 1.0) * q_steps) / q_steps;
    float q_l = fx_luma(q_c);
    q_c = mix(q_c, mix(paletteColor5.rgb, paletteColor6.rgb, q_l), 0.18);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(paletteGamma, 0.05)));
    if (crtCurvature > 0.1) {
        vec2 q_d = q_uv - 0.5;
        float q_v = smoothstep(0.95, 0.3, length(q_d) * (1.2 + crtCurvature * 0.01));
        q_c *= mix(1.0, q_v, crtCurvature * 0.01);
    }
    q_a = mix(q_o.a, q_a, clamp(alphaPixels * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewPalette > 0.5) return vec4(vec3(q_l), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"retrograde": {"fix": {"edgeStyle": {"options": ["Clean", "Cutout", "Faded",
                                                  "Projector", "Sprockets Both"]}},
  "params": [
    F("hairScale", "Grime: Hair Scale", 1, 0.1, 6),
    F("splotchScale", "Grime: Splotch Scale", 1, 0.1, 6),
    F("splotchOpacity", "Grime: Splotch Opacity (%)", 55, 0, 100),
    F("splotchLightness", "Grime: Splotch Lightness (%)", 35, 0, 100),
    F("dustOpacity", "Grime: Dust Opacity (%)", 70, 0, 100),
    F("grainSoftness", "Grain Softness (%)", 40, 0, 100),
    F("vignetteSize", "Vignette Size (%)", 60, 0, 200),
    F("lightLeakIntensity", "Light Leak Intensity (%)", 50, 0, 300),
    F("motionBlurAmt", "Motion Blur (%)", 0, 0, 100),
    C("backgroundColor", "Background Color", "#000000"),
    F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
    _v3_blend()],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    vec2 q_px = fx_px(q_uv);
    float q_frame = floor(aurea.time.y * 0.75);
    float q_splotch = smoothstep(0.82, 0.98,
        fx_noise(q_px / max(90.0 * splotchScale, 4.0) + q_frame * 3.7));
    q_c = mix(q_c, vec3(splotchLightness * 0.01), q_splotch * splotchOpacity * 0.01);
    float q_dust = step(0.997, fx_hash(floor(q_px / max(dustScale, 0.5)) + q_frame));
    q_c = mix(q_c, vec3(0.9), q_dust * dustOpacity * 0.01);
    float q_hair = step(0.995, fx_hash(vec2(floor(q_px.x / max(hairScale, 0.2)),
                                            q_frame)));
    q_c *= 1.0 - q_hair * 0.55;
    if (grainSoftness > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 2.5, 8));
        q_c = mix(q_c, q_b.rgb, grainSoftness * 0.004);
    }
    if (motionBlurAmt > 0.1) {
        vec3 q_acc = vec3(0.0);
        for (int q_i = 0; q_i < 6; q_i++) {
            vec2 q_off = fx_uv(vec2((float(q_i) - 2.5) * motionBlurAmt * 0.08, 0.0));
            q_acc += fx_straight(fx_src(q_uv + q_off)).rgb;
        }
        q_c = mix(q_c, q_acc / 6.0, 0.65);
    }
    vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_v = smoothstep(1.05, 0.3, length(q_d) * (1.7 - vignetteSize * 0.006));
    q_c *= mix(1.0, q_v, 0.55);
    q_c += leakColor.rgb * exp(-length(q_uv - vec2(0.9, 0.1)) * 3.0)
         * lightLeakIntensity * 0.002;
    q_c = mix(backgroundColor.rgb, q_c, backgroundOpacity * 0.01);
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""},
"toonit": {"params": [
    F("supersmartBlur", "Supersmart Blur (px)", 6, 0, 60),
    E("outlineStyle", "Outline Style", ["Ink", "Sketch", "Marker", "Pencil",
                                        "Woodcut", "None"], 0),
    F("retouchAmt", "Retouch (%)", 30, 0, 100),
    F("paintTexture", "Paint Texture (%)", 20, 0, 100),
    F("canvasScale", "Canvas Scale", 18, 2, 120),
    F("colorHarmony", "Color Harmony (%)", 0, 0, 100),
    F("shadowSoftness", "Shadow Softness (%)", 50, 0, 100),
    F("highlightSoftness", "Highlight Softness (%)", 50, 0, 100),
    F("alphaInk", "Alpha Ink (%)", 100, 0, 200),
    F("toonGamma", "Toon Gamma", 1, 0.2, 4),
    _v3_blend(), B("viewOutlines", "View Outlines", False)],
  "glsl": r"""
vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    if (supersmartBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, supersmartBlur, 16));
        float q_edge = clamp(abs(fx_luma(q_o.rgb) - fx_luma(q_b.rgb)) * 4.0, 0.0, 1.0);
        q_c = mix(q_c, q_b.rgb, (1.0 - q_edge) * 0.55);
    }
    vec2 q_e = fx_uv(vec2(1.5));
    float q_gx = fx_luma(fx_straight(fx_src(q_uv + vec2(q_e.x, 0.0))).rgb)
               - fx_luma(fx_straight(fx_src(q_uv - vec2(q_e.x, 0.0))).rgb);
    float q_gy = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_e.y))).rgb)
               - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_e.y))).rgb);
    float q_line = smoothstep(0.06, 0.4, length(vec2(q_gx, q_gy)));
    int q_os = int(floor(outlineStyle + 0.5));
    float q_ink = q_os == 5 ? 0.0 : q_os == 1 ? q_line * 0.6
                : q_os == 2 ? pow(q_line, 0.6) : q_os == 3 ? q_line * 0.45
                : q_os == 4 ? step(0.35, q_line) : q_line;
    q_c = mix(q_c, lineColor.rgb, clamp(q_ink, 0.0, 1.0) * 0.75);
    float q_canvas = fx_noise(fx_px(q_uv) / max(canvasScale, 1.0));
    q_c *= 1.0 + (q_canvas - 0.5) * paintTexture * 0.006;
    q_c = mix(q_c, q_o.rgb, retouchAmt * 0.004);
    q_c = gx_sat(q_c, 1.0 + colorHarmony * 0.006);
    float q_l = fx_luma(q_c);
    q_c *= 0.9 + shadowSoftness * 0.001 + highlightSoftness * 0.001 * q_l;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(toonGamma, 0.05)));
    q_a = mix(q_o.a, q_a, clamp(alphaInk * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewOutlines > 0.5) return vec4(vec3(1.0 - clamp(q_ink, 0.0, 1.0)), 1.0);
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


# ---------------------------------------------------------------- CRT
emit("crt", "Uni.CRT", STY,
     "CRT monitor: curved glass, scanlines, aperture grille or shadow mask, "
     "chroma bleed, rolling bar, flicker, phosphor glow and vignette.",
     "CRT", V,
     [F("amount", "Amount (%)", 100, 0, 100),
      E("aspectMode", "Aspect Ratio", ["Native", "4:3 TV", "5:4 Monitor", "16:9 Wide"], 0),
      F("curvature", "Curvature (%)", 18, 0, 100),
      F("overscan", "Overscan (%)", 102, 80, 130),
      F("cornerRadius", "Corner Radius (%)", 6, 0, 40),
      C("bezelColor", "Bezel Color", "#050607"),
      F("bezelOpacity", "Bezel Opacity (%)", 100, 0, 100),
      E("scanMode", "Scan Line Direction", ["Horizontal", "Vertical", "Squares", "TV CRT", "PC CRT"], 3),
      F("scanScale", "Scan Line Scale", 5, 0, 200),
      F("scanSpacing", "Scan Line Spacing", 3, 0, 200),
      F("scanFeather", "Scan Line Feather", 3, 0, 100),
      F("scanAmount", "Scan Line Amount (%)", 55, 0, 100),
      F("beamWidth", "Beam Width (%)", 55, 0, 100),
      E("maskType", "Phosphor Mask", ["Aperture Grille", "Shadow Mask", "Slot Mask", "None"], 0),
      F("maskPitch", "Mask Pitch (px)", 3, 1, 12),
      F("maskStrength", "Mask Strength (%)", 45, 0, 100),
      F("maskSharpness", "Mask Sharpness (%)", 60, 0, 100),
      F("maskBrightness", "Mask Brightness (%)", 115, 50, 250),
      F("hResolution", "Horizontal Resolution (%)", 70, 5, 100),
      F("chromaBleed", "Chroma Bleed (px)", 2.5, 0, 20),
      F("convergenceR", "Red Convergence (px)", 0.6, -8, 8),
      F("convergenceB", "Blue Convergence (px)", -0.6, -8, 8),
      F("interference", "Interference (%)", 12, 0, 100),
      F("interfThick", "Interference Thickness (%)", 18, 1, 100),
      F("rollBar", "Rolling Bar (%)", 18, 0, 100),
      F("rollSpeed", "Rolling Bar Speed", 0.35, -3, 3),
      C("rollColor", "Rolling Bar Color", "#cfe8ff"),
      F("flickerAmt", "Flicker (%)", 6, 0, 100),
      F("flickerRate", "Flicker Rate (Hz)", 24, 1, 120),
      F("staticNoise", "Static Noise (%)", 4, 0, 100),
      F("phosphorGlow", "Phosphor Glow (%)", 35, 0, 200),
      F("glowSize", "Glow Size (px)", 14, 0, 80),
      F("brightness", "Brightness (%)", 108, 0, 300),
      F("contrastAmt", "Contrast (%)", 8, -100, 100),
      F("saturationAmt", "Saturation (%)", 112, 0, 300),
      F("temperature", "Temperature", 8, -100, 100),
      F("vignetteAmt", "Vignette (%)", 38, 0, 100),
      F("reflection", "Glass Reflection (%)", 6, 0, 100),
      P("reflectionPos", "Reflection Position", [0.3, 0.22]),
      F("seedVal", "Random Seed", 3, 0, 999),
      B("unmult", "Unmult", False)] + FINISH,
     pr(("Arcade Cabinet", {"curvature": 30, "scanAmount": 70, "maskStrength": 65, "saturationAmt": 135, "phosphorGlow": 55}),
        ("Broadcast Monitor", {"curvature": 6, "scanAmount": 35, "maskType": 1, "maskPitch": 2, "hResolution": 92, "flickerAmt": 2}),
        ("Vintage TV 1954", {"aspectMode": 0, "saturationAmt": 0, "curvature": 42, "scanAmount": 65, "staticNoise": 14, "rollBar": 35}),
        ("PC Monitor 1998", {"aspectMode": 3, "scanMode": 4, "maskType": 1, "curvature": 10, "hResolution": 95, "maskPitch": 2}),
        ("Broken Tube", {"interference": 70, "rollBar": 65, "flickerAmt": 45, "convergenceR": 3.5, "convergenceB": -3, "staticNoise": 25}),
        ("Green Terminal", {"saturationAmt": 20, "temperature": -60, "maskType": 3, "scanAmount": 60, "phosphorGlow": 70, "brightness": 95}),
        ("Amber Terminal", {"temperature": 85, "saturationAmt": 45, "scanAmount": 55, "curvature": 25, "phosphorGlow": 60}),
        ("Slot Mask Console", {"maskType": 2, "maskPitch": 4, "scanAmount": 62, "curvature": 22, "saturationAmt": 125}),
        ("Flat Panel Fake", {"curvature": 0, "cornerRadius": 0, "scanAmount": 22, "maskStrength": 25, "vignetteAmt": 8, "reflection": 14}),
        ("Security Camera", {"saturationAmt": 35, "staticNoise": 30, "interference": 45, "scanAmount": 75, "brightness": 90, "contrastAmt": 25}),
        ("Warm Living Room", {"temperature": 35, "curvature": 28, "reflection": 22, "phosphorGlow": 48, "saturationAmt": 120}),
        ("Heavy Scanlines", {"scanAmount": 90, "scanScale": 9, "beamWidth": 30, "maskStrength": 70, "brightness": 130}),
        ("Subtle Retro", {"amount": 65, "curvature": 8, "scanAmount": 28, "maskStrength": 22, "flickerAmt": 0, "rollBar": 0})),
     [{"body": r"""
vec2 crt_curve(vec2 q_uv) {
    vec2 q_c = q_uv * 2.0 - 1.0;
    float q_k = curvature * 0.01;
    q_c *= 1.0 + q_k * 0.16 * vec2(q_c.y * q_c.y, q_c.x * q_c.x);
    return q_c * 0.5 + 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_uv = uv;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    float q_target = q_asp;
    int q_am = int(floor(aspectMode + 0.5));
    if (q_am == 0) q_target = 4.0 / 3.0;
    if (q_am == 1) q_target = 1.0;
    if (q_am == 2) q_target = 16.0 / 9.0;
    if (q_am == 3) q_target = 5.0 / 4.0;
    if (q_am == 4) q_target = 16.0 / 10.0;
    vec2 q_fit = vec2(min(1.0, q_target / q_asp), min(1.0, q_asp / q_target));
    vec2 q_local = (uv - 0.5) / max(q_fit, vec2(0.01)) + 0.5;
    float q_in = step(0.0, q_local.x) * step(q_local.x, 1.0)
               * step(0.0, q_local.y) * step(q_local.y, 1.0);
    q_uv = crt_curve(q_local);
    q_uv = (q_uv - 0.5) / max(overscan * 0.01, 0.1) + 0.5;
    float q_t = aurea.time.x;
    float q_row = floor(fx_px(q_uv).y);
    float q_jit = (fx_hash(vec2(q_row, floor(q_t * 24.0) + seedVal)) - 0.5)
                * interference * 0.0006;
    float q_band = exp(-pow((fract(q_uv.y - q_t * rollSpeed * 0.12) - 0.5)
                     / max(interfThick * 0.004, 0.01), 2.0));
    q_uv.x += q_jit * (0.3 + q_band);
    float q_hres = max(hResolution * 0.01, 0.03);
    vec2 q_suv = q_uv;
    q_suv.x = (floor(q_uv.x * aurea.region.z * q_hres) + 0.5)
            / max(aurea.region.z * q_hres, 1.0);
    float q_bleed = chromaBleed;
    vec4 q_c = fx_straight(fx_src(q_suv));
    vec4 q_cl = fx_straight(fx_src(q_suv + fx_uv(vec2(-q_bleed + convergenceR, 0.0))));
    vec4 q_cr = fx_straight(fx_src(q_suv + fx_uv(vec2(q_bleed + convergenceB, 0.0))));
    vec3 q_rgb = vec3(mix(q_c.r, q_cl.r, 0.65), q_c.g, mix(q_c.b, q_cr.b, 0.65));
    float q_alpha = max(q_c.a, max(q_cl.a, q_cr.a) * 0.7);
    vec2 q_px = fx_px(q_local);
    float q_lum = fx_luma(q_rgb);
    float q_beam = mix(0.35, 1.0, beamWidth * 0.01) + q_lum * 0.45;
    float q_pitch = max(scanSpacing + scanScale * 0.35, 0.5);
    float q_feather = clamp(1.2 - scanFeather * 0.01, 0.15, 1.2);
    int q_sm = int(floor(scanMode + 0.5));
    float q_line = 1.0;
    if (q_sm == 0 || q_sm == 3 || q_sm == 4) {
        float q_ph = fract(q_px.y / q_pitch);
        q_line = smoothstep(0.0, q_beam * q_feather, q_ph)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph);
    }
    if (q_sm == 1) {
        float q_ph = fract(q_px.x / q_pitch);
        q_line = smoothstep(0.0, q_beam * q_feather, q_ph)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph);
    }
    if (q_sm == 2) {
        vec2 q_ph = fract(q_px / q_pitch);
        q_line = smoothstep(vec2(0.0), vec2(q_beam * q_feather), q_ph).x
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph.x)
               * smoothstep(0.0, q_beam * q_feather, q_ph.y)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph.y);
    }
    q_rgb *= mix(1.0, 0.25 + 0.75 * q_line, scanAmount * 0.01);
    int q_mt = int(floor(maskType + 0.5));
    if (q_mt != 3) {
        float q_mp = max(maskPitch, 1.0);
        float q_col = floor(q_px.x / q_mp);
        if (q_mt == 1) q_col += mod(floor(q_px.y / (q_mp * 1.5)), 2.0);
        if (q_mt == 2) q_col += mod(floor(q_px.y / (q_mp * 2.2)), 2.0) * 0.5;
        float q_sel = mod(q_col, 3.0);
        vec3 q_mask = vec3(step(q_sel, 0.5), step(0.5, q_sel) * step(q_sel, 1.5),
                           step(1.5, q_sel));
        float q_sharp = mix(0.35, 1.0, maskSharpness * 0.01);
        q_mask = mix(vec3(1.0), q_mask * 1.9, q_sharp);
        q_rgb *= mix(vec3(1.0), q_mask, maskStrength * 0.01)
               * maskBrightness * 0.01;
    }
    if (phosphorGlow > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(q_suv, glowSize, 28));
        q_rgb += q_glow.rgb * phosphorGlow * 0.006 * (0.4 + q_lum);
    }
    float q_roll = exp(-pow((fract(q_local.y - q_t * rollSpeed * 0.1) - 0.5) * 6.0, 2.0));
    q_rgb += rollColor.rgb * q_roll * rollBar * 0.004;
    q_rgb *= 1.0 + (fx_hash(vec2(floor(q_t * flickerRate) + seedVal, 3.7)) - 0.5)
           * flickerAmt * 0.006;
    float q_noise = fx_hash(floor(q_px) + floor(q_t * 30.0) * 7.13 + seedVal) - 0.5;
    q_rgb = max(q_rgb + q_noise * staticNoise * 0.004, vec3(0.0));
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb *= vec3(1.0 + temperature * 0.0016, 1.0, 1.0 - temperature * 0.0016);
    vec2 q_d = (q_local - 0.5) * vec2(q_asp, 1.0);
    q_rgb *= mix(1.0, smoothstep(1.05, 0.35, length(q_d) * 1.25), vignetteAmt * 0.01);
    float q_refl = exp(-length((q_local - reflectionPos) * vec2(q_asp, 1.6)) * 3.2);
    q_rgb += vec3(0.9, 0.95, 1.0) * q_refl * reflection * 0.003;
    vec2 q_corner = abs(q_local - 0.5) - vec2(0.5 - cornerRadius * 0.01);
    float q_round = smoothstep(0.012, -0.012,
        length(max(q_corner, vec2(0.0))) + min(max(q_corner.x, q_corner.y), 0.0)
        - cornerRadius * 0.01);
    float q_screen = q_in * q_round;
    vec3 q_bezel = bezelColor.rgb;
    vec3 q_final = mix(q_bezel, q_rgb, q_screen);
    float q_a = mix(bezelOpacity * 0.01, max(q_alpha, 0.98), q_screen);
    if (unmult > 0.5) q_a = q_alpha * q_screen;
    vec4 q_res = vec4(q_final, clamp(q_a, 0.0, 1.0));
    q_res = mix(q_orig, q_res, amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=96)

# ---------------------------------------------------------------- Datamosh
emit("datamosh", "Uni.Datamosh", STY,
     "Codec datamosh: macroblocks of the previous frame smear along motion, "
     "melt, bleed colour and refresh on keyframes. Uses frame history.",
     "Datamosh", V,
     [F("amount", "Amount (%)", 100, 0, 100),
      F("moshAmt", "Mosh Amount (%)", 72, 0, 100),
      F("blockSize", "Macroblock Size (px)", 16, 4, 96),
      F("blockMotion", "Block Motion (%)", 80, 0, 200),
      F("motionAmplify", "Motion Amplify (%)", 130, 0, 400),
      A("driftAngle", "Drift Direction", 90),
      F("driftAmt", "Block Drift (px)", 6, 0, 120),
      F("meltAmt", "Melt (%)", 55, 0, 100),
      F("bleedAmt", "Colour Bleed (%)", 45, 0, 100),
      F("residualAmt", "P-Frame Residual (%)", 35, 0, 100),
      F("refreshThresh", "Refresh Threshold (%)", 38, 0, 100),
      F("keyInterval", "Keyframe Interval (frames)", 48, 0, 600),
      B("resetKey", "Reset on Keyframe", True),
      F("frameHold", "Frame Hold (frames)", 1, 1, 12),
      F("compression", "Compression (%)", 45, 0, 100),
      F("compBlockScale", "Compression Block Scale", 1, 0.25, 4),
      F("vectorDetail", "Vector Detail (%)", 60, 0, 100),
      F("vectorSmooth", "Vector Smoothing (%)", 55, 0, 100),
      F("zeroBias", "Zero Motion Bias (%)", 25, 0, 100),
      F("maxDisplace", "Maximum Displacement (px)", 90, 0, 400),
      E("motionRef", "Motion Reference", ["History Frame", "Procedural Drift", "Mixed"], 2),
      F("historyMix", "History Mix (%)", 78, 0, 100),
      F("smearLength", "Smear Length (px)", 42, 0, 240),
      F("smearFalloff", "Smear Falloff (%)", 55, 0, 100),
      F("blockJitter", "Block Jitter (%)", 22, 0, 100),
      F("sliceTear", "Slice Tear (%)", 18, 0, 100),
      F("chromaShift", "Chroma Shift (px)", 3, 0, 32),
      F("posterizeAmt", "Posterize (%)", 22, 0, 100),
      F("saturationAmt", "Saturation (%)", 112, 0, 300),
      F("contrastAmt", "Contrast (%)", 10, -100, 100),
      F("brightness", "Brightness (%)", 102, 0, 300),
      F("noiseAmt", "Codec Noise (%)", 8, 0, 100),
      F("edgeCrush", "Edge Crush (%)", 30, 0, 100),
      F("alphaMosh", "Alpha Mosh (%)", 60, 0, 100),
      F("seedVal", "Random Seed", 11, 0, 999),
      B("freezeBlocks", "Freeze Random Blocks", False),
      F("freezeChance", "Freeze Chance (%)", 18, 0, 100),
      F("viewMode", "View (0=Result 1=Blocks)", 0, 0, 1),
      B("unmult", "Unmult", False)] + FINISH,
     pr(("Classic Melt", {"moshAmt": 88, "meltAmt": 80, "blockSize": 20, "historyMix": 88}),
        ("Subtle Smear", {"moshAmt": 38, "meltAmt": 30, "historyMix": 55, "compression": 25}),
        ("Destroyed Stream", {"moshAmt": 100, "compression": 85, "blockJitter": 60, "sliceTear": 55, "posterizeAmt": 55}),
        ("Frozen Blocks", {"freezeBlocks": True, "freezeChance": 55, "moshAmt": 80}),
        ("Liquid Drift", {"driftAmt": 42, "meltAmt": 85, "smearLength": 110, "blockMotion": 120}),
        ("Keyframe Pop", {"keyInterval": 18, "refreshThresh": 70, "moshAmt": 82}),
        ("No Keyframes", {"keyInterval": 0, "resetKey": False, "moshAmt": 92, "historyMix": 92}),
        ("Macroblock Soup", {"blockSize": 48, "compression": 70, "compBlockScale": 2, "posterizeAmt": 45}),
        ("Fine Grain Mosh", {"blockSize": 8, "vectorDetail": 90, "moshAmt": 65, "noiseAmt": 18}),
        ("Chroma Melt", {"bleedAmt": 90, "chromaShift": 12, "saturationAmt": 165, "meltAmt": 70}),
        ("Vertical Drip", {"driftAngle": 180, "driftAmt": 55, "meltAmt": 75, "smearLength": 140}),
        ("Stutter Hold", {"frameHold": 5, "moshAmt": 70, "blockJitter": 35}),
        ("Clean Codec", {"compression": 15, "moshAmt": 45, "edgeCrush": 10, "posterizeAmt": 0, "noiseAmt": 2})),
     [{"body": r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_frame = floor(aurea.time.y / max(frameHold, 1.0));
    float q_key = 0.0;
    if (resetKey > 0.5 && keyInterval > 0.5)
        q_key = 1.0 - step(0.5, mod(aurea.time.y, floor(keyInterval)));
    vec2 q_px = fx_px(uv);
    float q_bs = max(blockSize, 2.0);
    vec2 q_block = floor(q_px / q_bs);
    vec2 q_bcenter = (q_block + 0.5) * q_bs;
    vec2 q_buv = fx_uv(q_bcenter);
    vec4 q_curB = fx_straight(fx_src(q_buv));
    vec4 q_histB = fx_straight(textureLod(aurea_history, q_buv, 0.0));
    float q_diff = length(q_curB.rgb - q_histB.rgb)
                 + abs(q_curB.a - q_histB.a);
    float q_refresh = smoothstep(refreshThresh * 0.012,
                        refreshThresh * 0.012 + 0.25, q_diff);
    q_refresh = max(q_refresh, q_key);
    vec2 q_grad = vec2(
        fx_luma(fx_straight(fx_src(q_buv + fx_uv(vec2(q_bs, 0.0)))).rgb)
      - fx_luma(fx_straight(fx_src(q_buv - fx_uv(vec2(q_bs, 0.0)))).rgb),
        fx_luma(fx_straight(fx_src(q_buv + fx_uv(vec2(0.0, q_bs)))).rgb)
      - fx_luma(fx_straight(fx_src(q_buv - fx_uv(vec2(0.0, q_bs)))).rgb));
    vec2 q_hashv = fx_hash2(q_block + seedVal * 3.1
                  + floor(q_frame / 6.0) * 0.37) - 0.5;
    vec2 q_motion = q_grad * vectorDetail * 1.6
                  + q_hashv * blockMotion * 0.35;
    q_motion *= mix(1.0, 0.25, zeroBias * 0.01 * (1.0 - clamp(q_diff * 2.0, 0.0, 1.0)));
    q_motion += fx_dir(driftAngle) * driftAmt;
    q_motion *= motionAmplify * 0.01;
    float q_mlen = length(q_motion);
    if (q_mlen > maxDisplace) q_motion *= maxDisplace / max(q_mlen, 0.001);
    int q_mr = int(floor(motionRef + 0.5));
    if (q_mr == 1) q_motion = fx_dir(driftAngle) * driftAmt + q_hashv * blockMotion * 0.5;
    if (q_mr == 2) q_motion *= 0.75;
    vec2 q_jit = (fx_hash2(q_block * 1.7 + q_frame + seedVal) - 0.5)
               * blockJitter * 0.12;
    float q_slice = step(1.0 - sliceTear * 0.004,
        fx_hash(vec2(floor(q_px.y / max(q_bs * 0.5, 2.0)), q_frame + seedVal)));
    q_jit.x += q_slice * (fx_hash(vec2(q_frame, seedVal)) - 0.5) * 90.0;
    vec2 q_suv = uv - fx_uv(q_motion + q_jit) * (moshAmt * 0.01);
    vec2 q_quant = fx_uv(floor(fx_px(q_suv) / q_bs) * q_bs
                 + fract(fx_px(uv) / q_bs) * q_bs);
    q_suv = mix(q_suv, q_quant, clamp(vectorSmooth * 0.01, 0.0, 1.0) * 0.8);
    vec4 q_hist = fx_straight(textureLod(aurea_history, q_suv, 0.0));
    vec4 q_histR = fx_straight(textureLod(aurea_history,
        q_suv + fx_uv(vec2(chromaShift, 0.0)), 0.0));
    vec4 q_histB2 = fx_straight(textureLod(aurea_history,
        q_suv - fx_uv(vec2(chromaShift, 0.0)), 0.0));
    q_hist.rgb = vec3(mix(q_hist.r, q_histR.r, bleedAmt * 0.008),
                      q_hist.g,
                      mix(q_hist.b, q_histB2.b, bleedAmt * 0.008));
    vec3 q_smear = vec3(0.0); float q_wsum = 0.0;
    vec2 q_dir = q_mlen > 0.01 ? q_motion / q_mlen : fx_dir(driftAngle);
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = float(q_i) / 15.0;
        float q_w = exp(-q_t * mix(0.4, 3.5, smearFalloff * 0.01));
        vec4 q_s = fx_straight(textureLod(aurea_history,
            q_suv - fx_uv(q_dir * smearLength * q_t), 0.0));
        q_smear += q_s.rgb * q_w; q_wsum += q_w;
    }
    q_hist.rgb = mix(q_hist.rgb, q_smear / max(q_wsum, 0.001), meltAmt * 0.008);
    float q_freeze = 0.0;
    if (freezeBlocks > 0.5)
        q_freeze = step(1.0 - freezeChance * 0.01,
                        fx_hash(q_block + seedVal * 7.7));
    float q_histAmt = historyMix * 0.01 * moshAmt * 0.01
                    * (1.0 - q_refresh * 0.85);
    q_histAmt = max(q_histAmt, q_freeze * 0.92);
    vec3 q_rgb = mix(q_orig.rgb, q_hist.rgb, clamp(q_histAmt, 0.0, 1.0));
    q_rgb += (q_orig.rgb - q_hist.rgb) * residualAmt * 0.003 * q_refresh;
    float q_cb = max(q_bs * compBlockScale * 0.5, 2.0);
    vec2 q_cuv = fx_uv((floor(q_px / q_cb) + 0.5) * q_cb);
    vec3 q_comp = fx_straight(fx_src(q_cuv)).rgb;
    q_rgb = mix(q_rgb, q_comp, compression * 0.0045);
    float q_levels = mix(64.0, 5.0, posterizeAmt * 0.01);
    q_rgb = mix(q_rgb, floor(q_rgb * q_levels + 0.5) / q_levels,
                posterizeAmt * 0.008);
    vec3 q_edge = fx_straight(fx_blur_src(uv, 3.0, 12)).rgb;
    q_rgb = mix(q_rgb, q_edge, edgeCrush * 0.003);
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb = max(q_rgb + (fx_hash(floor(q_px) + q_frame * 3.3 + seedVal) - 0.5)
                * noiseAmt * 0.004, vec3(0.0));
    float q_a = mix(q_orig.a, q_hist.a, clamp(q_histAmt * alphaMosh * 0.01, 0.0, 1.0));
    if (viewMode > 0.5) {
        q_rgb = vec3(fx_hash(q_block), q_refresh, clamp(q_mlen / 80.0, 0.0, 1.0));
        q_a = 1.0;
    }
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.6, 0.0, 1.0);
    vec4 q_res = mix(q_orig, vec4(q_rgb, q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=160, uses=["history"])

# ---------------------------------------------------------------- Edge Glow
emit("edge-glow", "Uni.Edge Glow", GLOW,
     "Glowing edges and outlines for titles and logos: edge detection with "
     "threshold, tint, brightness, saturation and a soft multi-radius halo.",
     "Edge Glow", V,
     [F("amount", "Amount (%)", 100, 0, 100),
      F("glowAmt", "Glow (%)", 85, 0, 300),
      F("brightness", "Brightness (%)", 120, 0, 400),
      F("saturationAmt", "Saturation (%)", 125, 0, 300),
      C("tintColor", "Tint", "#7fd4ff"),
      F("tintStrength", "Tint Strength (%)", 45, 0, 100),
      F("threshold", "Threshold (%)", 18, 0, 100),
      F("thresholdSoft", "Threshold Softness (%)", 35, 0, 100),
      F("sensitivity", "Sensitivity (%)", 120, 0, 400),
      F("edgeWidth", "Edge Width (px)", 2.2, 0.25, 16),
      F("edgeSmoothing", "Edge Smoothing (px)", 1.6, 0, 24),
      B("alphaEdges", "Include Alpha Edges", True),
      F("alphaWeight", "Alpha Edge Weight (%)", 80, 0, 200),
      E("colorMode", "Edge Colour Mode",
        ["Source Colour", "Tint", "Direction Hue", "Luma Gradient", "Rainbow"], 0),
      C("color1", "Colour 1 (Inner)", "#ffffff"),
      C("color2", "Colour 2 (Outer)", "#2f7bff"),
      F("hueShift", "Hue Shift (deg)", 0, -180, 180),
      F("hueCycle", "Hue Cycle (deg/s)", 0, -360, 360),
      F("glowSize", "Glow Size (px)", 26, 0, 160),
      F("glowFalloff", "Glow Falloff (%)", 55, 0, 100),
      F("innerGlow", "Inner Glow (%)", 45, 0, 200),
      F("outerGlow", "Outer Glow (%)", 80, 0, 200),
      F("haloSoftness", "Halo Softness (%)", 60, 0, 100),
      F("coreIntensity", "Edge Core Intensity (%)", 90, 0, 300),
      F("dimSource", "Dim Source (%)", 12, 0, 100),
      E("backgroundMode", "Background", ["Keep Source", "Black", "Transparent", "Tint Dark"], 0),
      E("blendMode", "Blend Mode",
        ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 1),
      F("aberration", "Chromatic Aberration (px)", 1.2, 0, 24),
      A("aberrAngle", "Aberration Angle", 90),
      F("pulseAmt", "Pulse (%)", 0, 0, 100),
      F("pulseRate", "Pulse Rate (Hz)", 1.2, 0, 12),
      F("flickerAmt", "Flicker (%)", 0, 0, 100),
      F("noiseAmt", "Glow Noise (%)", 0, 0, 100),
      F("seedVal", "Random Seed", 5, 0, 999),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      E("edgeMode", "Edge Detector", ["Sobel", "Gradient", "Laplacian", "Alpha Only"], 0),
      B("invertEdges", "Invert Edges", False),
      F("viewMode", "View (0=Result 1=Edges)", 0, 0, 1)] + FINISH,
     pr(("Neon Sign", {"glowAmt": 150, "tintStrength": 80, "tintColor": "#ff3df2", "glowSize": 42, "dimSource": 55, "backgroundMode": 1}),
        ("Ice Outline", {"tintColor": "#9fe8ff", "tintStrength": 65, "edgeWidth": 1.4, "glowSize": 18}),
        ("Golden Titles", {"tintColor": "#ffb43d", "tintStrength": 70, "brightness": 150, "dimSource": 30}),
        ("Rainbow Edge", {"colorMode": 4, "hueCycle": 45, "glowAmt": 120, "saturationAmt": 180}),
        ("Direction Hue", {"colorMode": 2, "saturationAmt": 170, "coreIntensity": 130}),
        ("Blueprint", {"backgroundMode": 3, "tintColor": "#cfe6ff", "tintStrength": 85, "dimSource": 85, "edgeWidth": 1.2}),
        ("Edges Only", {"backgroundMode": 2, "dimSource": 100, "glowAmt": 110}),
        ("Soft Halo", {"edgeWidth": 4.5, "glowSize": 70, "coreIntensity": 45, "haloSoftness": 90}),
        ("Sharp Laser", {"edgeWidth": 0.8, "glowSize": 10, "coreIntensity": 180, "threshold": 28}),
        ("Pulsing Logo", {"pulseAmt": 55, "pulseRate": 1.6, "glowAmt": 130}),
        ("Broken Neon", {"flickerAmt": 60, "noiseAmt": 35, "aberration": 5, "glowAmt": 140}),
        ("Gradient Fire", {"colorMode": 3, "color1": "#fff3b0", "color2": "#ff4d00", "tintStrength": 30, "glowSize": 38}),
        ("Subtle Rim", {"amount": 70, "glowAmt": 45, "threshold": 34, "dimSource": 0, "glowSize": 14})),
     [{"body": r"""
float eg_luma_at(vec2 q_uv) {
    vec4 q_c = fx_src(q_uv);
    float q_v = fx_luma(fx_straight(q_c).rgb);
    if (alphaEdges > 0.5) q_v += q_c.a * alphaWeight * 0.01;
    return q_v;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_e = fx_uv(vec2(max(edgeWidth, 0.25)));
    float q_tl = eg_luma_at(uv + vec2(-q_e.x, -q_e.y));
    float q_tc = eg_luma_at(uv + vec2(0.0, -q_e.y));
    float q_tr = eg_luma_at(uv + vec2(q_e.x, -q_e.y));
    float q_ml = eg_luma_at(uv + vec2(-q_e.x, 0.0));
    float q_mc = eg_luma_at(uv);
    float q_mr = eg_luma_at(uv + vec2(q_e.x, 0.0));
    float q_bl = eg_luma_at(uv + vec2(-q_e.x, q_e.y));
    float q_bc = eg_luma_at(uv + vec2(0.0, q_e.y));
    float q_br = eg_luma_at(uv + vec2(q_e.x, q_e.y));
    int q_em = int(floor(edgeMode + 0.5));
    vec2 q_grad = vec2((q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl),
                       (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr));
    float q_edge = length(q_grad) * 0.25;
    if (q_em == 1) q_edge = length(vec2(q_mr - q_ml, q_bc - q_tc)) * 0.7;
    if (q_em == 2) q_edge = abs(q_ml + q_mr + q_tc + q_bc - 4.0 * q_mc);
    if (q_em == 3) q_edge = abs(fx_src(uv + vec2(q_e.x, 0.0)).a
                              - fx_src(uv - vec2(q_e.x, 0.0)).a)
                           + abs(fx_src(uv + vec2(0.0, q_e.y)).a
                              - fx_src(uv - vec2(0.0, q_e.y)).a);
    q_edge *= sensitivity * 0.01;
    float q_th = threshold * 0.006;
    q_edge = smoothstep(q_th, q_th + max(thresholdSoft * 0.006, 0.01), q_edge);
    if (invertEdges > 0.5) q_edge = (1.0 - q_edge) * q_orig.a;
    float q_smooth = q_edge;
    if (edgeSmoothing > 0.1) {
        vec4 q_b = fx_blur_src(uv, edgeSmoothing, 16);
        q_smooth = clamp(q_edge * 0.7 + fx_luma(q_b.rgb) * 0.15, 0.0, 1.5);
    }
    int q_cm = int(floor(colorMode + 0.5));
    vec3 q_ecol = q_orig.rgb * 1.4 + 0.12;
    if (q_cm == 1) q_ecol = tintColor.rgb;
    if (q_cm == 2) {
        float q_h = atan(q_grad.y, q_grad.x) / 6.2831853 + 0.5;
        q_ecol = fx_hsv2rgb(vec3(fract(q_h + hueShift / 360.0), 0.85, 1.0));
    }
    if (q_cm == 3) q_ecol = mix(color2.rgb, color1.rgb,
                                 clamp(fx_luma(q_orig.rgb) * 1.6, 0.0, 1.0));
    if (q_cm == 4) {
        float q_h = fract(uv.x * 0.7 + uv.y * 0.4
                    + (hueShift + hueCycle * aurea.time.x) / 360.0);
        q_ecol = fx_hsv2rgb(vec3(q_h, 0.9, 1.0));
    }
    q_ecol = mix(q_ecol, tintColor.rgb, tintStrength * 0.01 * (q_cm == 1 ? 0.0 : 1.0));
    q_ecol = gx_hue(q_ecol, hueShift + hueCycle * aurea.time.x * (q_cm == 4 ? 0.0 : 1.0));
    q_ecol = gx_sat(q_ecol, saturationAmt * 0.01) * brightness * 0.01;
    int q_taps = gx_taps(quality);
    vec4 q_blur1 = fx_straight(fx_blur_src(uv, glowSize * 0.35, q_taps));
    vec4 q_blur2 = fx_straight(fx_blur_src(uv, glowSize, q_taps));
    float q_halo = clamp(fx_luma(q_blur1.rgb) * 0.8 + fx_luma(q_blur2.rgb) * 0.9
                   + (q_blur1.a + q_blur2.a) * 0.22, 0.0, 1.6);
    q_halo *= q_edge * 0.35 + smoothstep(0.02, 0.55, q_halo) * 0.75;
    q_halo = pow(q_halo, mix(1.6, 0.55, haloSoftness * 0.01));
    float q_fall = mix(1.0, 0.45, glowFalloff * 0.01);
    float q_pulse = 1.0 + sin(aurea.time.x * pulseRate * 6.2831853)
                  * pulseAmt * 0.006;
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.x * 24.0) + seedVal, 1.3))
                    - 0.5) * flickerAmt * 0.012;
    float q_gain = glowAmt * 0.01 * q_pulse * q_flick;
    vec2 q_ab = fx_dir(aberrAngle) * aberration;
    vec3 q_aberr = vec3(
        eg_luma_at(uv + fx_uv(q_ab)), q_edge,
        eg_luma_at(uv - fx_uv(q_ab))) * 0.35;
    vec3 q_glowRgb = q_ecol * (q_smooth * coreIntensity * 0.01
                     + q_halo * (innerGlow * 0.006 + outerGlow * 0.008 * q_fall))
                     * q_gain;
    q_glowRgb += q_aberr * q_ecol * aberration * 0.05;
    q_glowRgb *= 1.0 + (fx_hash(floor(fx_px(uv)) + seedVal
                 + floor(aurea.time.y) * 0.61) - 0.5) * noiseAmt * 0.01;
    int q_bg = int(floor(backgroundMode + 0.5));
    vec3 q_base = q_orig.rgb * (1.0 - dimSource * 0.01);
    float q_a = q_orig.a;
    if (q_bg == 1) { q_base = vec3(0.0); q_a = max(q_a, clamp(q_halo, 0.0, 1.0)); }
    if (q_bg == 2) { q_base = vec3(0.0); q_a = clamp(q_smooth + q_halo * 0.8, 0.0, 1.0); }
    if (q_bg == 3) { q_base = tintColor.rgb * 0.06; q_a = max(q_a, 0.95); }
    vec3 q_rgb = fx_blend(q_base, q_base + q_glowRgb, gx_blend_mode(blendMode));
    if (blendMode < 0.5) q_rgb = q_base + q_glowRgb;
    q_a = clamp(max(q_a, clamp(q_halo * q_gain * 0.55, 0.0, 1.0)), 0.0, 1.0);
    if (viewMode > 0.5) { q_rgb = vec3(q_smooth); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=192)

# ---------------------------------------------------------------- Glitch
emit("glitch", "Uni.Glitch", STY,
     "Compressed, glitched video: block corruption, wide and small glitches, "
     "RGB split, slice tears and burst gating like a bad stream.",
     "Glitch", V,
     [F("compression", "Compression (%)", 38, 0, 100),
      B("compressionLast", "Compression Last", False),
      F("glitchFreq", "Glitch Frequency (%)", 55, 0, 100),
      F("glitchSpeed", "Glitch Speed", 1.4, 0, 10),
      F("speedRandom", "Glitch Speed Random (%)", 35, 0, 100),
      B("legacyMode", "Legacy Mode", False),
      F("smallGlitches", "Small Glitches (%)", 55, 0, 100),
      F("smallWidth", "SG - Width (px)", 90, 4, 600),
      F("smallHeight", "SG - Height (px)", 14, 2, 200),
      F("smallDisplace", "SG - Displacement (px)", 26, 0, 240),
      F("smallSaturation", "SG - Saturation (%)", 140, 0, 300),
      E("smallBlend", "SG - Blending Mode",
        ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 0),
      F("wideGlitches", "Wide Glitches (%)", 45, 0, 100),
      F("wideHeight", "WG - Height (px)", 64, 4, 600),
      E("wideBlend", "WG - Blending Mode",
        ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 2),
      F("wideSaturation", "WG - Saturation (%)", 155, 0, 300),
      F("diffGlitches", "WG - Difference Glitches (%)", 30, 0, 100),
      B("colorDisplace", "WG - Colour Displacement", True),
      F("displaceX", "WG - Displacement X (px)", 34, -300, 300),
      F("displaceY", "WG - Displacement Y (px)", 4, -300, 300),
      F("rgbSplit", "RGB Split (px)", 5, 0, 80),
      A("rgbAngle", "RGB Split Angle", 90),
      F("sliceTear", "Slice Tear (%)", 35, 0, 100),
      F("sliceHeight", "Slice Height (px)", 9, 1, 120),
      F("blockCorrupt", "Block Corruption (%)", 32, 0, 100),
      F("blockSize", "Block Size (px)", 18, 4, 128),
      F("pixelStretch", "Pixel Stretch (%)", 22, 0, 100),
      F("scanlineJitter", "Scanline Jitter (px)", 2.5, 0, 40),
      F("interlaceAmt", "Interlace (%)", 18, 0, 100),
      F("noiseAmt", "Noise (%)", 10, 0, 100),
      F("burstGate", "Burst Gating (%)", 45, 0, 100),
      F("burstLength", "Burst Length (frames)", 7, 1, 90),
      F("steadyAmt", "Steady Glitch (%)", 18, 0, 100),
      F("seedVal", "Random Seed", 9, 0, 999),
      B("unmult", "Unmult", False),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Mask)", 0, 0, 1)] + FINISH,
     pr(("Bad Stream", {"compression": 65, "glitchFreq": 75, "wideGlitches": 70, "blockCorrupt": 55}),
        ("Subtle Corruption", {"compression": 22, "glitchFreq": 28, "smallGlitches": 30, "wideGlitches": 18, "rgbSplit": 2.5}),
        ("Total Meltdown", {"compression": 90, "glitchFreq": 100, "smallGlitches": 95, "wideGlitches": 95, "sliceTear": 80, "rgbSplit": 18}),
        ("RGB Split Only", {"compression": 0, "smallGlitches": 0, "wideGlitches": 0, "rgbSplit": 22, "sliceTear": 0, "blockCorrupt": 0}),
        ("Wide Bands", {"wideGlitches": 90, "wideHeight": 150, "smallGlitches": 15, "displaceX": 80}),
        ("Small Blocks", {"smallGlitches": 95, "smallWidth": 40, "smallHeight": 8, "wideGlitches": 10, "blockSize": 10}),
        ("Difference Trip", {"diffGlitches": 90, "wideBlend": 1, "wideSaturation": 220, "compression": 50}),
        ("Legacy Texture", {"legacyMode": True, "compression": 55, "noiseAmt": 28, "interlaceAmt": 45}),
        ("Frozen Burst", {"burstGate": 90, "burstLength": 3, "glitchFreq": 85, "glitchSpeed": 3}),
        ("Slow Decay", {"glitchSpeed": 0.4, "burstLength": 30, "steadyAmt": 45, "compression": 60}),
        ("Pixel Stretch", {"pixelStretch": 85, "sliceTear": 55, "displaceX": 60, "blockCorrupt": 20}),
        ("Broadcast Error", {"interlaceAmt": 70, "scanlineJitter": 9, "compression": 45, "wideGlitches": 55}),
        ("Clean-ish Codec", {"compression": 30, "glitchFreq": 12, "smallGlitches": 12, "wideGlitches": 6, "noiseAmt": 3})),
     [{"body": r"""
vec3 gxgl_compress(vec2 q_uv, float q_amt) {
    float q_bs = mix(4.0, 26.0, q_amt);
    vec2 q_px = fx_px(q_uv);
    vec2 q_cuv = fx_uv((floor(q_px / q_bs) + 0.5) * q_bs);
    vec3 q_block = fx_straight(fx_src(q_cuv)).rgb;
    vec3 q_src = fx_straight(fx_src(q_uv)).rgb;
    float q_levels = mix(48.0, 6.0, q_amt);
    vec3 q_post = floor(q_block * q_levels + 0.5) / q_levels;
    vec3 q_chroma = fx_straight(fx_blur_src(q_uv, q_bs * 0.8, 16)).rgb;
    vec3 q_mixc = mix(q_post, vec3(q_post.g, q_chroma.g, q_post.b), 0.0);
    q_mixc = mix(q_post, q_chroma, q_amt * 0.45);
    return mix(q_src, q_mixc, clamp(q_amt * 1.15, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_t = aurea.time.x * glitchSpeed;
    float q_frame = floor(aurea.time.y);
    float q_burstId = floor(q_frame / max(burstLength, 1.0));
    float q_burstOn = step(1.0 - glitchFreq * 0.01,
                        fx_hash(vec2(q_burstId + seedVal, 4.2)));
    float q_gate = mix(1.0, q_burstOn, burstGate * 0.01);
    q_gate = max(q_gate, steadyAmt * 0.01);
    float q_speedVar = 1.0 + (fx_hash(vec2(q_burstId, seedVal)) - 0.5)
                     * speedRandom * 0.02;
    float q_tick = floor(q_t * 14.0 * q_speedVar);
    vec2 q_px = fx_px(uv);
    vec2 q_uv = uv;
    float q_rowBand = floor(q_px.y / max(sliceHeight, 1.0));
    float q_sliceOn = step(1.0 - sliceTear * 0.006 * q_gate,
                        fx_hash(vec2(q_rowBand, q_tick + seedVal)));
    q_uv.x += q_sliceOn * (fx_hash(vec2(q_rowBand * 3.1, q_tick)) - 0.5)
            * displaceX * 2.2 / max(aurea.region.z, 1.0);
    q_uv.x += (fx_hash(vec2(floor(q_px.y), q_tick + seedVal)) - 0.5)
            * scanlineJitter * 2.0 / max(aurea.region.z, 1.0) * q_gate;
    if (mod(floor(q_px.y), 2.0) > 0.5)
        q_uv.x += interlaceAmt * 0.03 / max(aurea.region.z, 1.0) * 60.0 * q_gate;
    vec2 q_sBlock = vec2(floor(q_px.x / max(smallWidth, 2.0)),
                         floor(q_px.y / max(smallHeight, 1.0)));
    float q_smallOn = step(1.0 - smallGlitches * 0.007 * q_gate,
                        fx_hash(q_sBlock + vec2(q_tick, seedVal)));
    vec2 q_sDisp = (fx_hash2(q_sBlock * 2.3 + q_tick) - 0.5)
                 * smallDisplace * 2.0;
    vec2 q_wBlock = vec2(0.0, floor(q_px.y / max(wideHeight, 2.0)));
    float q_wideOn = step(1.0 - wideGlitches * 0.008 * q_gate,
                       fx_hash(q_wBlock + vec2(q_tick * 0.7, seedVal * 2.0)));
    vec2 q_wDisp = vec2(displaceX, displaceY)
                 * (fx_hash(vec2(q_wBlock.y, q_tick)) - 0.25) * 1.6;
    vec2 q_disp = q_sDisp * q_smallOn + q_wDisp * q_wideOn;
    if (colorDisplace < 0.5) q_disp *= 0.35;
    vec2 q_duv = q_uv + fx_uv(q_disp);
    float q_stretch = pixelStretch * 0.01 * max(q_smallOn, q_wideOn);
    q_duv.x = mix(q_duv.x, fx_uv(vec2(floor(q_px.x / 64.0) * 64.0, q_px.y)).x,
                  q_stretch * 0.55);
    vec3 q_rgb;
    if (compressionLast > 0.5) {
        q_rgb = fx_straight(fx_src(q_duv)).rgb;
    } else {
        q_rgb = gxgl_compress(q_duv, compression * 0.01);
    }
    vec3 q_smallCol = gx_sat(fx_straight(fx_src(q_duv + fx_uv(q_sDisp * 0.5))).rgb,
                             smallSaturation * 0.01);
    q_rgb = mix(q_rgb, fx_blend(q_rgb, q_smallCol, gx_blend_mode(smallBlend)),
                q_smallOn * 0.85);
    vec3 q_wideCol = gx_sat(fx_straight(fx_src(q_duv - fx_uv(q_wDisp * 0.6))).rgb,
                            wideSaturation * 0.01);
    q_rgb = mix(q_rgb, fx_blend(q_rgb, q_wideCol, gx_blend_mode(wideBlend)),
                q_wideOn * 0.8);
    float q_diffOn = q_wideOn * step(1.0 - diffGlitches * 0.01,
                        fx_hash(vec2(q_wBlock.y * 5.0, q_tick + seedVal)));
    q_rgb = mix(q_rgb, abs(q_rgb - q_wideCol), q_diffOn * 0.9);
    vec2 q_bBlock = floor(q_px / max(blockSize, 2.0));
    float q_corrupt = step(1.0 - blockCorrupt * 0.006 * q_gate,
                        fx_hash(q_bBlock + vec2(q_tick * 1.3, seedVal)));
    vec3 q_corruptCol = fx_hsv2rgb(vec3(
        fx_hash(q_bBlock + q_tick), 0.85,
        0.35 + fx_hash(q_bBlock * 3.7 + seedVal) * 0.8));
    q_rgb = mix(q_rgb, q_corruptCol, q_corrupt * 0.75);
    vec2 q_rgbOff = fx_dir(rgbAngle) * rgbSplit * (0.35 + 0.65 * q_gate);
    float q_r = fx_straight(fx_src(q_duv + fx_uv(q_rgbOff))).r;
    float q_b = fx_straight(fx_src(q_duv - fx_uv(q_rgbOff))).b;
    q_rgb = vec3(mix(q_rgb.r, q_r, 0.8), q_rgb.g, mix(q_rgb.b, q_b, 0.8));
    if (compressionLast > 0.5)
        q_rgb = mix(q_rgb, gxgl_compress(q_duv, compression * 0.01),
                    clamp(compression * 0.012, 0.0, 1.0));
    if (legacyMode > 0.5) {
        float q_tex = fx_fbm(q_px * 0.045 + q_tick * 0.13 + seedVal, 3);
        q_rgb *= 0.75 + q_tex * 0.6;
        q_rgb = mix(q_rgb, q_rgb.bgr, step(0.72, q_tex) * 0.5 * q_gate);
    }
    q_rgb = max(q_rgb + (fx_hash(floor(q_px) + q_tick * 9.1 + seedVal) - 0.5)
                * noiseAmt * 0.006, vec3(0.0));
    float q_a = fx_src(q_duv).a;
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.7, 0.0, 1.0);
    if (viewMode > 0.5) {
        q_rgb = vec3(q_smallOn, q_wideOn, q_corrupt);
        q_a = 1.0;
    }
    float q_q = float(gx_taps(quality)) / 56.0;
    q_rgb *= 0.97 + q_q * 0.03;
    vec4 q_res = mix(q_orig, vec4(q_rgb, q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=160)

# ---------------------------------------------------------------- Halftone
emit("halftone", "Uni.Halftone", STY,
     "Print halftone screens: CMYK, RGB or mono dots at classic screen "
     "angles with dot gain, misregistration, ink colours and paper.",
     "Halftone", V,
     [E("colorMode", "Colour Mode", ["CMYK", "RGB", "Mono", "Colour Dots"], 0),
      F("dotSize", "Dot Size (px)", 9, 2, 64),
      E("dotShape", "Dot Shape", ["Round", "Square", "Diamond", "Line", "Cross", "Ellipse"], 0),
      P("screenCenter", "Screen Center", [0.5, 0.5]),
      F("angleC", "Angle C / R (deg)", 15, -90, 90),
      F("angleM", "Angle M / G (deg)", 75, -90, 90),
      F("angleY", "Angle Y / B (deg)", 0, -90, 90),
      F("angleK", "Angle K / Mono (deg)", 45, -90, 90),
      F("dotSoftness", "Dot Softness (%)", 28, 0, 100),
      F("dotGain", "Dot Gain (%)", 18, -50, 100),
      F("contrastAmt", "Contrast (%)", 12, -100, 100),
      F("brightness", "Brightness (%)", 104, 0, 300),
      F("blackGen", "Black Generation (%)", 55, 0, 100),
      F("inkDensity", "Ink Density (%)", 92, 0, 150),
      C("cyanInk", "Cyan Ink", "#00a3e0"),
      C("magentaInk", "Magenta Ink", "#e6007e"),
      C("yellowInk", "Yellow Ink", "#ffe600"),
      C("blackInk", "Black Ink", "#141414"),
      C("monoInk", "Mono Ink", "#1a1a2e"),
      F("dotSaturation", "Dot Saturation (%)", 110, 0, 300),
      B("invertDots", "Invert (Dots on Dark)", False),
      C("paperColor", "Paper Colour", "#f7f2e4"),
      F("paperOpacity", "Paper Opacity (%)", 100, 0, 100),
      F("misreg", "Misregistration (px)", 0.8, 0, 24),
      F("dotRoughness", "Dot Roughness (%)", 12, 0, 100),
      F("paperTexture", "Paper Texture (%)", 14, 0, 100),
      F("cellAverage", "Cell Averaging (%)", 70, 0, 100),
      F("inkBleed", "Ink Bleed (px)", 0.7, 0, 12),
      F("gammaAmt", "Tone Gamma", 1.05, 0.3, 3),
      F("highlightHold", "Highlight Hold (%)", 18, 0, 100),
      F("shadowCrush", "Shadow Crush (%)", 10, 0, 100),
      A("screenRotation", "Screen Rotation", 0),
      F("moiresuppress", "Moire Suppress (%)", 35, 0, 100),
      F("seedVal", "Random Seed", 4, 0, 999),
      B("animateScreen", "Animate Screen", False),
      F("animSpeed", "Animation Speed", 0.4, 0, 5),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Plates)", 0, 0, 1)] + FINISH,
     pr(("Newsprint", {"dotSize": 7, "paperColor": "#efe8d8", "dotGain": 32, "contrastAmt": 22, "paperTexture": 30}),
        ("Comic Book", {"dotSize": 11, "dotSaturation": 150, "inkDensity": 105, "paperColor": "#fff6e0"}),
        ("Mono Poster", {"colorMode": 2, "dotSize": 13, "monoInk": "#101010", "contrastAmt": 30}),
        ("Pop Art", {"colorMode": 3, "dotSize": 16, "dotSaturation": 185, "angleK": 30}),
        ("RGB Screen", {"colorMode": 1, "dotSize": 8, "paperColor": "#0a0a12", "invertDots": True}),
        ("Fine Magazine", {"dotSize": 5, "dotSoftness": 45, "cellAverage": 90, "moiresuppress": 65}),
        ("Coarse Zine", {"dotSize": 18, "dotRoughness": 45, "misreg": 3.5, "paperTexture": 45}),
        ("Square Dots", {"dotShape": 1, "dotSize": 10, "angleC": 0, "angleM": 30, "angleY": 60, "angleK": 45}),
        ("Line Screen", {"dotShape": 3, "dotSize": 8, "colorMode": 2, "angleK": 20}),
        ("Duotone Blue", {"colorMode": 2, "monoInk": "#14407c", "paperColor": "#e8f0fa", "dotSize": 10}),
        ("Misregistered Print", {"misreg": 6, "dotGain": 28, "inkBleed": 2.2}),
        ("Animated Screen", {"animateScreen": True, "animSpeed": 1.2, "dotSize": 10}),
        ("Subtle Print", {"amount": 65, "dotSize": 6, "inkDensity": 70, "paperOpacity": 55})),
     [{"body": r"""
float ht_screen(vec2 q_px, float q_angleDeg, float q_tone, vec2 q_centerPx) {
    float q_a = radians(q_angleDeg) + screenRotation;
    if (animateScreen > 0.5) q_a += aurea.time.x * animSpeed * 0.12;
    vec2 q_p = fx_rot(q_px - q_centerPx, -q_a);
    float q_cell = max(dotSize, 1.5);
    vec2 q_id = floor(q_p / q_cell);
    vec2 q_f = fract(q_p / q_cell) - 0.5;
    float q_rough = (fx_hash(q_id + seedVal) - 0.5) * dotRoughness * 0.006;
    float q_r = sqrt(clamp(q_tone, 0.0, 1.0)) * 0.72
              * (1.0 + dotGain * 0.004) + q_rough;
    int q_shape = int(floor(dotShape + 0.5));
    float q_d = length(q_f);
    if (q_shape == 1) q_d = max(abs(q_f.x), abs(q_f.y)) * 1.25;
    if (q_shape == 2) q_d = (abs(q_f.x) + abs(q_f.y)) * 0.85;
    if (q_shape == 3) q_d = abs(q_f.y) * 1.6;
    if (q_shape == 4) q_d = min(abs(q_f.x), abs(q_f.y)) * 2.2
                          + length(q_f) * 0.35;
    if (q_shape == 5) q_d = length(q_f * vec2(0.72, 1.35));
    float q_soft = mix(0.012, 0.24, dotSoftness * 0.01)
                 + inkBleed / max(dotSize, 1.0) * 0.12;
    return smoothstep(q_r + q_soft, q_r - q_soft, q_d);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_centerPx = fx_px(screenCenter);
    vec4 q_avg = fx_straight(fx_blur_src(uv, dotSize * 0.55, gx_taps(quality)));
    vec3 q_src = mix(q_orig.rgb, q_avg.rgb, cellAverage * 0.01);
    q_src *= brightness * 0.01;
    q_src = gx_contrast(q_src, contrastAmt * 0.01);
    q_src = pow(max(q_src, vec3(0.0)), vec3(1.0 / max(gammaAmt, 0.05)));
    float q_lum = fx_luma(q_src);
    q_src = mix(q_src, q_src * smoothstep(0.0, 0.35, q_lum),
                highlightHold * 0.004);
    q_src = mix(q_src, max(q_src - shadowCrush * 0.0012, vec3(0.0)),
                shadowCrush * 0.006);
    vec3 q_srgb = clamp(fx_srgb(q_src), 0.0, 1.0);
    float q_k = (1.0 - max(max(q_srgb.r, q_srgb.g), q_srgb.b)) * blackGen * 0.01;
    vec3 q_cmy = clamp((vec3(1.0) - q_srgb - q_k) / max(1.0 - q_k, 0.05),
                       0.0, 1.0);
    vec2 q_mis = vec2(misreg, misreg * 0.6);
    float q_dc = ht_screen(q_px + q_mis, angleC, q_cmy.x, q_centerPx);
    float q_dm = ht_screen(q_px - q_mis, angleM, q_cmy.y, q_centerPx);
    float q_dy = ht_screen(q_px + vec2(-q_mis.y, q_mis.x), angleY,
                           q_cmy.z, q_centerPx);
    float q_dk = ht_screen(q_px, angleK, q_k, q_centerPx);
    int q_mode = int(floor(colorMode + 0.5));
    vec3 q_paper = paperColor.rgb;
    float q_tex = fx_fbm(q_px * 0.11 + seedVal, 3);
    q_paper *= 1.0 + (q_tex - 0.5) * paperTexture * 0.006;
    vec3 q_rgb = q_paper;
    float q_dens = inkDensity * 0.01;
    if (q_mode == 0) {
        q_rgb = mix(q_rgb, cyanInk.rgb, clamp(q_dc * q_dens, 0.0, 1.0));
        q_rgb = mix(q_rgb, magentaInk.rgb, clamp(q_dm * q_dens, 0.0, 1.0));
        q_rgb = mix(q_rgb, yellowInk.rgb, clamp(q_dy * q_dens, 0.0, 1.0));
        q_rgb = mix(q_rgb, blackInk.rgb, clamp(q_dk * q_dens, 0.0, 1.0));
        q_rgb *= 1.0 - (q_dc * q_dm + q_dm * q_dy) * 0.12 * q_dens;
    } else if (q_mode == 1) {
        float q_dr = ht_screen(q_px + q_mis, angleC, q_srgb.r, q_centerPx);
        float q_dg = ht_screen(q_px - q_mis, angleM, q_srgb.g, q_centerPx);
        float q_db = ht_screen(q_px, angleY, q_srgb.b, q_centerPx);
        q_rgb = vec3(q_dr, q_dg, q_db) * q_dens + q_paper * 0.05;
    } else if (q_mode == 2) {
        float q_tone = invertDots > 0.5 ? q_lum : 1.0 - clamp(q_lum * 1.5, 0.0, 1.0);
        float q_d = ht_screen(q_px, angleK, q_tone, q_centerPx);
        q_rgb = mix(q_paper, monoInk.rgb, clamp(q_d * q_dens, 0.0, 1.0));
    } else {
        float q_d = ht_screen(q_px, angleK,
                      1.0 - clamp(q_lum * 1.45, 0.0, 1.0), q_centerPx);
        q_rgb = mix(q_paper, gx_sat(q_src * 1.25, dotSaturation * 0.01),
                    clamp(q_d * q_dens, 0.0, 1.0));
    }
    if (invertDots > 0.5 && q_mode == 0) q_rgb = vec3(1.0) - q_rgb * 0.92;
    q_rgb = gx_sat(q_rgb, dotSaturation * 0.01);
    float q_moire = fx_noise(q_px * 0.5 + seedVal);
    q_rgb *= 1.0 + (q_moire - 0.5) * (1.0 - moiresuppress * 0.01) * 0.05;
    float q_a = max(q_orig.a, paperOpacity * 0.01
                * clamp(max(max(q_dc, q_dm), max(q_dy, q_dk)) + 0.35, 0.0, 1.0));
    if (viewMode > 0.5) { q_rgb = vec3(q_dc, q_dm, q_dy) + q_dk * 0.4; q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=64)

# ---------------------------------------------------------------- Hex Tile
emit("hex-tile", "Uni.Hex Tile", STY,
     "Hexagonal tile mosaic with bevelled tiles, grout lines, per-tile "
     "variation and light direction; square, brick and triangle grids too.",
     "Hex Tile", V,
     [E("tileShape", "Tile Shape", ["Hexagon", "Square", "Triangle", "Brick", "Diamond"], 0),
      F("tileSize", "Tile Size (px)", 42, 6, 320),
      A("rotation", "Rotation", 0),
      P("gridOrigin", "Grid Origin", [0.5, 0.5]),
      F("offsetX", "Offset X (px)", 0, -320, 320),
      F("offsetY", "Offset Y (px)", 0, -320, 320),
      E("tileColorMode", "Tile Colour", ["Average", "Centre", "Original Pixels", "Tint Mix"], 0),
      C("tileTint", "Tile Tint", "#4db8ff"),
      F("tintStrength", "Tint Strength (%)", 25, 0, 100),
      F("averaging", "Averaging (%)", 80, 0, 100),
      F("cellRandom", "Cell Randomness (%)", 18, 0, 100),
      F("evolution", "Evolution (px)", 0, 0, 400),
      F("groutWidth", "Grout Width (px)", 3.5, 0, 40),
      C("groutColor", "Grout Colour", "#20242c"),
      F("groutOpacity", "Grout Opacity (%)", 92, 0, 100),
      F("bevelWidth", "Bevel Width (%)", 26, 0, 100),
      F("bevelDepth", "Bevel Depth (%)", 55, 0, 200),
      A("lightAngle", "Light Direction", 315),
      F("lightElevation", "Light Elevation (%)", 55, 0, 100),
      F("highlightAmt", "Highlight (%)", 38, 0, 200),
      F("shadowAmt", "Tile Shadow (%)", 32, 0, 100),
      F("brightVariation", "Brightness Variation (%)", 14, 0, 100),
      F("satVariation", "Saturation Variation (%)", 16, 0, 100),
      F("hueVariation", "Hue Variation (deg)", 6, 0, 180),
      F("tileScaleVar", "Tile Scale Variation (%)", 8, 0, 60),
      F("tileInset", "Tile Inset (%)", 4, 0, 45),
      F("cornerRound", "Corner Rounding (%)", 18, 0, 100),
      F("surfaceRough", "Surface Roughness (%)", 16, 0, 100),
      F("glossAmt", "Gloss (%)", 24, 0, 100),
      F("depthShade", "Depth Shading (%)", 28, 0, 100),
      B("animateTiles", "Animate Tiles", False),
      F("animSpeed", "Animation Speed", 0.6, 0, 6),
      F("waveAmt", "Wave Amount (%)", 0, 0, 100),
      F("seedVal", "Random Seed", 6, 0, 999),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      E("edgeMode", "Edge Mode", EDGE_OPTS := ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
      F("viewMode", "View (0=Result 1=Cells)", 0, 0, 1)] + FINISH,
     pr(("Honeycomb", {"tileSize": 38, "groutColor": "#3a2a12", "bevelDepth": 70, "glossAmt": 45}),
        ("Bathroom Tile", {"tileShape": 1, "tileSize": 64, "groutColor": "#dfe6ea", "tileTint": "#bfe3ea", "tintStrength": 35, "glossAmt": 60}),
        ("Mosaic Art", {"tileSize": 20, "cellRandom": 45, "brightVariation": 35, "satVariation": 40, "groutWidth": 2}),
        ("Brick Wall", {"tileShape": 3, "tileSize": 72, "groutColor": "#cbb9a4", "surfaceRough": 55, "bevelDepth": 35}),
        ("Triangle Pop", {"tileShape": 2, "tileSize": 52, "hueVariation": 28, "satVariation": 45}),
        ("Diamond Grid", {"tileShape": 4, "tileSize": 48, "rotation": 0, "glossAmt": 55}),
        ("Big Hex Poster", {"tileSize": 130, "bevelWidth": 14, "groutWidth": 6, "depthShade": 45}),
        ("Tiny Tiles", {"tileSize": 14, "groutWidth": 1.2, "bevelDepth": 30}),
        ("No Grout", {"groutWidth": 0, "bevelDepth": 25, "tileInset": 0}),
        ("Dark Grout Neon", {"groutColor": "#05070f", "tileTint": "#39d5ff", "tintStrength": 30, "highlightAmt": 80}),
        ("Animated Wave", {"animateTiles": True, "waveAmt": 65, "animSpeed": 1.4}),
        ("Random Shuffle", {"cellRandom": 90, "evolution": 120, "brightVariation": 30}),
        ("Subtle Texture", {"amount": 60, "tileSize": 56, "bevelDepth": 28, "groutOpacity": 55})),
     [{"body": r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_origin = fx_px(gridOrigin) + vec2(offsetX, offsetY);
    vec2 q_p = fx_rot(q_px - q_origin, -rotation);
    float q_size = max(tileSize, 3.0);
    int q_shape = int(floor(tileShape + 0.5));
    vec2 q_id; vec2 q_local; float q_edgeDist;
    if (q_shape == 0) {
        vec2 q_h = vec2(q_size, q_size * 0.8660254);
        vec2 q_a = mod(q_p, q_h * 2.0) - q_h;
        vec2 q_b = mod(q_p - q_h, q_h * 2.0) - q_h;
        vec2 q_gv = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        q_local = q_gv;
        q_id = floor((q_p - q_gv) / q_h);
        vec2 q_ap = abs(q_gv);
        q_edgeDist = q_size * 0.5 - max(dot(q_ap, vec2(0.8660254, 0.5)), q_ap.y);
    } else if (q_shape == 3) {
        vec2 q_cell = vec2(q_size * 1.8, q_size * 0.62);
        float q_row = floor(q_p.y / q_cell.y);
        vec2 q_pp = q_p + vec2(mod(q_row, 2.0) * q_cell.x * 0.5, 0.0);
        q_id = vec2(floor(q_pp.x / q_cell.x), q_row);
        q_local = mod(q_pp, q_cell) - q_cell * 0.5;
        q_edgeDist = min(q_cell.x * 0.5 - abs(q_local.x),
                         q_cell.y * 0.5 - abs(q_local.y));
    } else if (q_shape == 2) {
        vec2 q_cell = vec2(q_size, q_size * 0.8660254);
        vec2 q_g = floor(q_p / q_cell);
        vec2 q_f = fract(q_p / q_cell);
        float q_up = step(q_f.x, 1.0 - q_f.y);
        q_id = q_g + vec2(q_up, 0.0);
        q_local = (q_f - 0.5) * q_cell;
        q_edgeDist = min(q_cell.y * 0.5 - abs(q_local.y),
                    abs(q_f.x + q_f.y - 1.0) * q_size * 0.42);
    } else {
        vec2 q_pp = q_shape == 4 ? fx_rot(q_p, 0.7853981) : q_p;
        q_id = floor(q_pp / q_size);
        q_local = mod(q_pp, q_size) - q_size * 0.5;
        q_edgeDist = q_size * 0.5 - max(abs(q_local.x), abs(q_local.y));
    }
    float q_rand = fx_hash(q_id + seedVal);
    float q_wave = 0.0;
    if (animateTiles > 0.5)
        q_wave = sin(aurea.time.x * animSpeed * 3.0
               + length(q_id) * 0.65 + q_rand * 2.0) * waveAmt * 0.01;
    float q_inset = tileInset * 0.01 * q_size * 0.5
                  + (q_rand - 0.5) * tileScaleVar * 0.01 * q_size * 0.4
                  + q_wave * 4.0;
    float q_dist = q_edgeDist - q_inset;
    vec2 q_centerPx = q_px - fx_rot(q_local, rotation);
    vec2 q_samplePx = q_centerPx
        + (fx_hash2(q_id + seedVal * 2.0) - 0.5) * cellRandom * 0.01 * q_size * 2.2
        + vec2(evolution * (q_rand - 0.5), evolution * (fx_hash(q_id + 9.0) - 0.5));
    vec2 q_suv = gx_edge_uv(fx_uv(q_samplePx), edgeMode);
    int q_cm = int(floor(tileColorMode + 0.5));
    vec4 q_avg = fx_straight(fx_blur_src(q_suv, q_size * 0.42, gx_taps(quality)));
    vec4 q_centre = fx_straight(fx_src(q_suv));
    vec3 q_tile = mix(q_centre.rgb, q_avg.rgb, averaging * 0.01);
    if (q_cm == 1) q_tile = q_centre.rgb;
    if (q_cm == 2) q_tile = q_orig.rgb;
    if (q_cm == 3) q_tile = mix(q_tile, tileTint.rgb, tintStrength * 0.01);
    else q_tile = mix(q_tile, tileTint.rgb * (0.35 + fx_luma(q_tile)),
                      tintStrength * 0.004);
    float q_alpha = max(q_avg.a, q_centre.a);
    q_tile *= 1.0 + (q_rand - 0.5) * brightVariation * 0.012 + q_wave * 0.25;
    q_tile = gx_sat(q_tile, 1.0 + (fx_hash(q_id + 31.0) - 0.5)
                    * satVariation * 0.012);
    q_tile = gx_hue(q_tile, (fx_hash(q_id + 47.0) - 0.5) * hueVariation * 2.0);
    float q_bevelW = max(bevelWidth * 0.01 * q_size * 0.5, 0.5);
    float q_bevel = smoothstep(0.0, q_bevelW, q_dist);
    vec2 q_nrm = normalize(q_local + vec2(0.001));
    vec2 q_light = fx_dir(lightAngle);
    float q_lit = dot(-q_nrm, q_light) * (1.0 - q_bevel)
                * bevelDepth * 0.01 * mix(0.4, 1.0, lightElevation * 0.01);
    q_tile *= 1.0 + q_lit * 0.55;
    q_tile *= mix(1.0 - depthShade * 0.004, 1.0, q_bevel);
    float q_spec = pow(clamp(dot(-q_nrm, q_light), 0.0, 1.0), 3.0)
                 * (1.0 - q_bevel) * glossAmt * 0.01
                 * lightElevation * 0.01;
    q_tile += vec3(1.0) * q_spec * highlightAmt * 0.008;
    q_tile *= 1.0 - shadowAmt * 0.004 * smoothstep(q_bevelW, 0.0, q_dist)
            * clamp(dot(q_nrm, q_light), 0.0, 1.0);
    float q_rough = fx_fbm(q_px * 0.16 + q_rand * 40.0 + seedVal, 3);
    q_tile *= 1.0 + (q_rough - 0.5) * surfaceRough * 0.008;
    float q_round = cornerRound * 0.01 * q_size * 0.16;
    float q_groutMask = smoothstep(groutWidth * 0.5 + q_round + 1.0,
                                   groutWidth * 0.5 + q_round - 1.0, q_dist);
    vec3 q_rgb = mix(q_tile, groutColor.rgb,
                     q_groutMask * groutOpacity * 0.01);
    float q_a = mix(q_alpha, max(q_alpha, groutOpacity * 0.01), q_groutMask);
    if (viewMode > 0.5) {
        q_rgb = vec3(q_rand, fx_hash(q_id + 3.0), clamp(q_dist / q_size, 0.0, 1.0));
        q_a = 1.0;
    }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=96)

# ---------------------------------------------------------------- Holomatrix II
emit("holomatrix", "Uni.Holomatrix II", STY,
     "Sci-fi hologram: scanlines, flicker, chromatic separation, grid, "
     "glow, dropouts and damage bursts at a jerky hologram frame rate.",
     "Holomatrix II", V,
     [F("moreDamage", "More Damage (%)", 45, 0, 100),
      F("moreOften", "More Often (%)", 50, 0, 100),
      B("punchIt", "Punch It", False),
      F("effectScale", "Effect Scale (%)", 100, 10, 400),
      B("unmult", "UnMult", True),
      B("alphaEdgeFix", "Alpha Edge Fix", True),
      F("frameRate", "Frame Rate (fps)", 10, 1, 60),
      B("disableTimeFx", "Disable Time FX", False),
      F("frRandomRange", "Frame Rate Randomness (%)", 35, 0, 100),
      F("frRandomDur", "Frame Rate Random Duration (s)", 2.5, 0, 200),
      C("holoColor", "Hologram Colour", "#57d8ff"),
      C("shadowColor", "Shadow Colour", "#06283d"),
      F("keepSourceColor", "Keep Source Colour (%)", 22, 0, 100),
      F("brightness", "Brightness (%)", 118, 0, 400),
      F("opacityAmt", "Opacity (%)", 92, 0, 100),
      F("showOriginal", "Show Original (%)", 0, 0, 100),
      B("scanLinesOn", "Scan Lines", True),
      F("scanSpacing", "Scan Line Spacing (px)", 4, 1, 40),
      F("scanStrength", "Scan Line Strength (%)", 55, 0, 100),
      F("scanSpeed", "Scan Line Speed", 0.55, -5, 5),
      F("interfBand", "Interference Band (%)", 38, 0, 100),
      F("bandSpeed", "Band Speed", 0.4, -5, 5),
      F("rippleAmt", "Ripple (%)", 26, 0, 100),
      F("rippleLength", "Ripple Length (px)", 90, 8, 600),
      F("rippleSpeed", "Ripple Speed", 1.1, 0, 8),
      B("colorSepOn", "Colour Separation", True),
      F("chromaOffset", "Chromatic Offset (px)", 4.5, 0, 60),
      A("chromaAngle", "Chromatic Angle", 90),
      F("glitchSlices", "Glitch Slices (%)", 42, 0, 100),
      F("sliceHeight", "Slice Height (px)", 16, 2, 200),
      F("sliceShift", "Slice Shift (px)", 38, 0, 300),
      F("distortDuration", "Distortion Duration (%)", 30, 0, 100),
      F("dropoutAmt", "Dropouts (%)", 30, 0, 100),
      F("flickerAmt", "Flicker (%)", 34, 0, 100),
      F("noiseAmt", "Static Noise (%)", 16, 0, 100),
      F("gridAmt", "Grid (%)", 24, 0, 100),
      F("gridSize", "Grid Size (px)", 46, 6, 300),
      F("edgeGlow", "Edge Glow (%)", 55, 0, 200),
      F("glowAmt", "Glow (%)", 60, 0, 250),
      F("glowRadius", "Glow Radius (px)", 22, 0, 120),
      F("secondaryGlow", "Secondary Glow Radius (px)", 55, 0, 240),
      F("seedVal", "Random Seed", 8, 0, 999),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Mask)", 0, 0, 1)] + FINISH,
     pr(("Classic Hologram", {"holoColor": "#57d8ff", "scanStrength": 60, "glowAmt": 75}),
        ("Starship Transmission", {"moreDamage": 70, "moreOften": 75, "flickerAmt": 55, "dropoutAmt": 55}),
        ("Clean HUD", {"moreDamage": 12, "moreOften": 18, "gridAmt": 55, "scanStrength": 32, "flickerAmt": 8}),
        ("Green Matrix", {"holoColor": "#39ff7a", "shadowColor": "#03240f", "gridAmt": 40, "noiseAmt": 26}),
        ("Amber Warning", {"holoColor": "#ffb43d", "shadowColor": "#2e1a03", "moreDamage": 55}),
        ("Red Alert", {"holoColor": "#ff4d4d", "shadowColor": "#2e0505", "flickerAmt": 60, "punchIt": True}),
        ("Ghost Signal", {"opacityAmt": 55, "brightness": 90, "dropoutAmt": 65, "frameRate": 6}),
        ("Punch It Chaos", {"punchIt": True, "moreDamage": 95, "glitchSlices": 90, "chromaOffset": 14}),
        ("Solid Projection", {"opacityAmt": 100, "keepSourceColor": 55, "scanStrength": 25, "moreDamage": 15}),
        ("Retro CRT Holo", {"scanSpacing": 3, "scanStrength": 80, "rippleAmt": 55, "frameRate": 12}),
        ("Fine Scan", {"scanSpacing": 2, "effectScale": 60, "gridSize": 26, "glowRadius": 12}),
        ("Big Projection", {"effectScale": 220, "scanSpacing": 8, "gridSize": 90, "glowRadius": 45}),
        ("Barely There", {"amount": 60, "opacityAmt": 65, "moreDamage": 20, "glowAmt": 35})),
     [{"body": r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_scale = max(effectScale * 0.01, 0.05);
    float q_fr = frameRate;
    if (disableTimeFx < 0.5 && frRandomRange > 0.1) {
        float q_seg = floor(aurea.time.x / max(frRandomDur, 0.1));
        q_fr *= 1.0 + (fx_hash(vec2(q_seg + seedVal, 2.2)) - 0.5)
              * frRandomRange * 0.016;
    }
    float q_t = disableTimeFx > 0.5 ? 0.0 : floor(aurea.time.x * max(q_fr, 0.5))
              / max(q_fr, 0.5);
    float q_tick = floor(q_t * max(q_fr, 0.5));
    float q_chance = punchIt > 0.5 ? 1.0 : moreOften * 0.01;
    float q_burst = step(1.0 - q_chance * (0.35 + distortDuration * 0.01),
                        fx_hash(vec2(q_tick + seedVal, 6.6)));
    if (punchIt > 0.5) q_burst = 1.0;
    float q_damage = moreDamage * 0.01 * (0.25 + 0.75 * q_burst);
    vec2 q_px = fx_px(uv);
    vec2 q_uv = uv;
    float q_ripple = sin((q_px.y / max(rippleLength * q_scale, 2.0)) * 6.2831853
                     - q_t * rippleSpeed * 6.2831853);
    q_uv.x += q_ripple * rippleAmt * 0.01 * 7.0 * q_damage
            / max(aurea.region.z, 1.0);
    float q_bandRow = floor(q_px.y / max(sliceHeight * q_scale, 1.0));
    float q_sliceOn = step(1.0 - glitchSlices * 0.007 * q_burst,
                        fx_hash(vec2(q_bandRow, q_tick + seedVal)));
    q_uv.x += q_sliceOn * (fx_hash(vec2(q_bandRow * 3.7, q_tick)) - 0.5)
            * sliceShift * 2.0 * q_damage / max(aurea.region.z, 1.0);
    vec2 q_chroma = colorSepOn > 0.5 ? fx_dir(chromaAngle) * chromaOffset
                   * (0.4 + q_damage) : vec2(0.0);
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_r = fx_straight(fx_src(q_uv + fx_uv(q_chroma))).r;
    float q_b = fx_straight(fx_src(q_uv - fx_uv(q_chroma))).b;
    vec3 q_src = vec3(q_r, q_c.g, q_b);
    float q_lum = fx_luma(q_src);
    vec3 q_holo = mix(shadowColor.rgb, holoColor.rgb,
                      clamp(pow(q_lum, 0.72) * 1.55, 0.0, 1.0));
    q_holo = mix(q_holo, q_src, keepSourceColor * 0.01);
    q_holo *= brightness * 0.01;
    if (scanLinesOn > 0.5) {
        float q_ph = fract((q_px.y / max(scanSpacing * q_scale, 0.75))
                     - q_t * scanSpeed);
        float q_line = 0.35 + 0.65 * smoothstep(0.0, 0.45, q_ph)
                     * smoothstep(1.0, 0.55, q_ph);
        q_holo *= mix(1.0, q_line, scanStrength * 0.01);
    }
    float q_band = exp(-pow((fract(uv.y - q_t * bandSpeed * 0.16) - 0.5) * 5.0, 2.0));
    q_holo += holoColor.rgb * q_band * interfBand * 0.006
            * (0.4 + q_damage);
    q_holo.x += q_band * q_damage * 0.08;
    vec2 q_grid = abs(fract(q_px / max(gridSize * q_scale, 2.0)) - 0.5);
    float q_gridLine = smoothstep(0.48, 0.5, max(q_grid.x, q_grid.y));
    q_holo += holoColor.rgb * q_gridLine * gridAmt * 0.005;
    float q_drop = step(1.0 - dropoutAmt * 0.004 * q_burst,
        fx_hash(vec2(q_bandRow * 1.3, q_tick * 2.0 + seedVal)));
    q_holo *= 1.0 - q_drop * 0.85;
    float q_flick = 1.0 + (fx_hash(vec2(q_tick + seedVal, 8.8)) - 0.5)
                  * flickerAmt * 0.012 * (0.4 + q_damage);
    q_holo *= q_flick;
    q_holo = max(q_holo + (fx_hash(floor(q_px / q_scale) + q_tick * 7.7
              + seedVal) - 0.5) * noiseAmt * 0.006 * q_c.a, vec3(0.0));
    vec4 q_blur = fx_straight(fx_blur_src(q_uv, glowRadius, gx_taps(quality)));
    vec4 q_blur2 = fx_straight(fx_blur_src(q_uv, secondaryGlow, 20));
    float q_glowMask = clamp(fx_luma(q_blur.rgb) * 1.2 + q_blur.a * 0.35, 0.0, 1.4);
    q_holo += holoColor.rgb * q_glowMask * glowAmt * 0.007;
    q_holo += holoColor.rgb * clamp(fx_luma(q_blur2.rgb), 0.0, 1.0)
            * glowAmt * 0.0035;
    float q_edge = clamp(abs(q_c.a - q_blur.a) * 3.2, 0.0, 1.0);
    q_holo += holoColor.rgb * q_edge * edgeGlow * 0.01;
    float q_a = q_c.a * opacityAmt * 0.01;
    q_a = max(q_a, clamp(q_glowMask * glowAmt * 0.004, 0.0, 0.85));
    if (alphaEdgeFix > 0.5) q_a = clamp(q_a * 1.04, 0.0, 1.0);
    if (unmult < 0.5) q_a = max(q_a, 0.96);
    q_holo = mix(q_holo, q_orig.rgb, showOriginal * 0.01);
    q_a = mix(q_a, q_orig.a, showOriginal * 0.01);
    if (viewMode > 0.5) { q_holo = vec3(q_burst, q_sliceOn, q_drop); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(max(q_holo, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=160)

# ---------------------------------------------------------------- Long Shadow
emit("long-shadow", "Uni.Long Shadow", STY,
     "Flat-design long shadow extruded from the layer alpha at any angle "
     "and length, with fade, gradient, expansion, crop and mask controls.",
     "Long Shadow", V,
     [A("shadowAngle", "Angle", 135),
      F("shadowLength", "Length (px)", 340, 0, 2400),
      C("shadowColor", "Colour", "#2b3a67"),
      F("shadowOpacity", "Shadow Opacity (%)", 72, 0, 100),
      F("expansion", "Expansion (px)", 0, -40, 80),
      F("chokeAmt", "Choke (%)", 0, 0, 100),
      B("enableCrop", "Enable Crop", False),
      F("crop1", "Source Crop 1 (%)", 0, 0, 100),
      F("crop2", "Source Crop 2 (%)", 100, 0, 100),
      B("enableMask", "Enable Mask", False),
      P("maskPos", "Mask Position", [0.5, 0.5]),
      F("maskWidth", "Mask Width (%)", 70, 1, 200),
      F("maskFeather", "Mask Feather (%)", 35, 0, 100),
      B("compositeOver", "Composite Over Source", True),
      B("shadowOnly", "Shadow Only", False),
      F("fadeAmt", "Fade (%)", 55, 0, 100),
      F("fadeCurve", "Fade Curve", 1.15, 0.2, 4),
      C("endColor", "End Colour", "#7fa8e0"),
      F("gradientAmt", "Gradient Along Shadow (%)", 35, 0, 100),
      F("softness", "Softness (px)", 1.5, 0, 60),
      F("edgeSoftness", "Edge Softness (%)", 22, 0, 100),
      E("shadowStyle", "Shadow Style", ["Flat", "Gradient", "Striped", "Dotted", "Outline"], 1),
      F("stripeSize", "Stripe Size (px)", 26, 2, 200),
      F("stripeGap", "Stripe Gap (%)", 45, 0, 95),
      A("stripeAngle", "Stripe Angle", 135),
      F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
      F("sourceTintAmt", "Source Tint (%)", 0, 0, 100),
      C("sourceTint", "Source Tint Colour", "#ffffff"),
      F("ambientAmt", "Ambient Occlusion (%)", 24, 0, 100),
      F("ambientSize", "Ambient Size (px)", 26, 0, 160),
      F("contactShadow", "Contact Shadow (%)", 30, 0, 100),
      F("contactOffset", "Contact Offset (px)", 7, 0, 80),
      F("noiseAmt", "Shadow Noise (%)", 0, 0, 100),
      F("seedVal", "Random Seed", 2, 0, 999),
      B("animateShadow", "Animate Shadow", False),
      F("animSpeed", "Animation Speed", 0.5, 0, 6),
      F("animSwing", "Angle Swing (deg)", 14, 0, 90),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Shadow)", 0, 0, 1)] + FINISH,
     pr(("Classic Flat", {"shadowStyle": 0, "shadowAngle": 135, "shadowLength": 420, "fadeAmt": 25, "shadowOpacity": 85}),
        ("Sunset Gradient", {"shadowColor": "#5b2a86", "endColor": "#ff8c42", "gradientAmt": 90, "shadowLength": 520}),
        ("Short Drop", {"shadowLength": 90, "softness": 10, "shadowOpacity": 55, "fadeAmt": 70}),
        ("Infinite Column", {"shadowLength": 1600, "fadeAmt": 8, "shadowOpacity": 78}),
        ("Striped Retro", {"shadowStyle": 2, "stripeSize": 34, "shadowLength": 560, "shadowColor": "#c73e54"}),
        ("Dotted Halftone", {"shadowStyle": 3, "stripeSize": 18, "shadowLength": 480}),
        ("Outline Echo", {"shadowStyle": 4, "shadowLength": 380, "expansion": 3}),
        ("Shadow Only", {"shadowOnly": True, "compositeOver": False, "shadowLength": 500}),
        ("Soft Studio", {"softness": 28, "edgeSoftness": 70, "shadowOpacity": 48, "ambientAmt": 55}),
        ("Hard Graphic", {"softness": 0, "edgeSoftness": 0, "shadowOpacity": 100, "fadeAmt": 0, "shadowStyle": 0}),
        ("Animated Sun", {"animateShadow": True, "animSwing": 32, "animSpeed": 0.8, "shadowLength": 460}),
        ("Masked Spotlight", {"enableMask": True, "maskWidth": 55, "maskFeather": 55, "shadowLength": 600}),
        ("Cropped Source", {"enableCrop": True, "crop1": 18, "crop2": 82, "shadowLength": 440})),
     [{"body": r"""
float ls_alpha_at(vec2 q_uv) {
    float q_a = fx_src(q_uv).a;
    if (expansion > 0.5 || chokeAmt > 0.5) {
        vec4 q_b = fx_blur_src(q_uv, max(abs(expansion), 1.0), 16);
        if (expansion > 0.5) q_a = max(q_a, q_b.a * clamp(expansion / 24.0, 0.0, 1.0));
        q_a = clamp(q_a - chokeAmt * 0.006, 0.0, 1.0);
    }
    return q_a;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_ang = shadowAngle;
    if (animateShadow > 0.5)
        q_ang += sin(aurea.time.x * animSpeed * 6.2831853)
               * radians(animSwing);
    vec2 q_dir = fx_dir(q_ang);
    float q_len = max(shadowLength, 0.0);
    int q_steps = gx_taps(quality);
    float q_best = 0.0;
    float q_bestT = 1.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(max(q_steps - 1, 1));
        vec2 q_suv = uv - fx_uv(q_dir * q_len * q_t);
        float q_a = ls_alpha_at(q_suv);
        if (enableCrop > 0.5) {
            float q_cx = q_suv.x * 100.0;
            q_a *= step(crop1, q_cx) * step(q_cx, crop2);
        }
        float q_fade = 1.0 - fadeAmt * 0.01 * pow(q_t, fadeCurve);
        float q_v = q_a * q_fade;
        if (q_v > q_best) { q_best = q_v; q_bestT = q_t; }
    }
    float q_shadow = clamp(q_best, 0.0, 1.0) * shadowOpacity * 0.01;
    int q_style = int(floor(shadowStyle + 0.5));
    vec2 q_px = fx_px(uv);
    if (q_style == 2 || q_style == 3) {
        vec2 q_sp = fx_rot(q_px, -stripeAngle);
        float q_pat = fract(q_sp.x / max(stripeSize, 1.0));
        float q_on = step(stripeGap * 0.01, q_pat);
        if (q_style == 3) {
            vec2 q_cell = fract(q_px / max(stripeSize, 1.0)) - 0.5;
            q_on = smoothstep(0.42, 0.3, length(q_cell));
        }
        q_shadow *= mix(0.12, 1.0, q_on);
    }
    if (q_style == 4) {
        float q_inner = ls_alpha_at(uv - fx_uv(q_dir * q_len * 0.92));
        q_shadow *= clamp(1.15 - q_inner, 0.0, 1.0);
    }
    if (softness > 0.5) {
        vec4 q_soft = fx_blur_src(uv - fx_uv(q_dir * q_len * 0.35), softness, 20);
        q_shadow = mix(q_shadow, clamp(q_soft.a, 0.0, 1.0)
                       * shadowOpacity * 0.01, clamp(softness / 60.0, 0.0, 0.65));
    }
    q_shadow *= 1.0 - edgeSoftness * 0.003 * smoothstep(0.15, 0.0, q_shadow);
    if (enableMask > 0.5) {
        float q_md = length((uv - maskPos)
                   * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        float q_m = smoothstep(maskWidth * 0.01,
                      maskWidth * 0.01 * (1.0 - maskFeather * 0.008), q_md);
        q_shadow *= q_m;
    }
    vec3 q_scol = mix(shadowColor.rgb, endColor.rgb,
                      clamp(q_bestT * gradientAmt * 0.01
                      + (q_style == 1 ? q_bestT * 0.55 : 0.0), 0.0, 1.0));
    q_scol *= 1.0 + (fx_hash(floor(q_px) + seedVal) - 0.5) * noiseAmt * 0.01;
    float q_ambient = 0.0;
    if (ambientAmt > 0.1) {
        vec4 q_ab = fx_blur_src(uv, ambientSize, 20);
        q_ambient = clamp(q_ab.a - q_orig.a, 0.0, 1.0) * ambientAmt * 0.01;
    }
    float q_contact = ls_alpha_at(uv - fx_uv(q_dir * contactOffset))
                    * contactShadow * 0.01;
    q_shadow = clamp(q_shadow + q_ambient * 0.6 + q_contact * 0.5, 0.0, 1.0);
    vec3 q_srcRgb = mix(q_orig.rgb, sourceTint.rgb, sourceTintAmt * 0.01);
    float q_srcA = q_orig.a * sourceOpacity * 0.01;
    vec3 q_rgb = q_scol;
    float q_a = q_shadow;
    if (compositeOver > 0.5 && shadowOnly < 0.5) {
        q_rgb = mix(q_scol, q_srcRgb, q_srcA);
        q_a = q_srcA + q_shadow * (1.0 - q_srcA);
    }
    if (shadowOnly > 0.5) { q_rgb = q_scol; q_a = q_shadow; }
    if (viewMode > 0.5) { q_rgb = vec3(q_shadow, q_bestT, q_ambient); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)),
                     amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=512)

# ---------------------------------------------------------------- Pixel Sort
emit("pixel-sort", "Uni.Pixel Sort", STY,
     "Pixel sorting streaks: pixels inside a brightness or colour threshold "
     "band are reordered along a direction into flowing sorted trails.",
     "Pixel Sort", V,
     [A("sortAngle", "Sort Direction", 180),
      E("sortBy", "Sort By", ["Luminance", "Hue", "Saturation", "Red", "Green", "Blue", "Value"], 0),
      F("lowerThresh", "Lower Threshold (%)", 22, 0, 100),
      F("upperThresh", "Upper Threshold (%)", 88, 0, 100),
      B("invertThresh", "Invert Threshold", False),
      F("maxSpan", "Max Span Length (px)", 260, 8, 1200),
      F("sortAmount", "Sort Amount (%)", 88, 0, 100),
      B("reverseOrder", "Reverse Order", False),
      F("spanBreaks", "Random Span Breaks (%)", 22, 0, 100),
      F("breakSize", "Break Size (px)", 36, 2, 300),
      F("seedVal", "Random Seed", 13, 0, 999),
      F("streakSmooth", "Streak Smoothing (%)", 38, 0, 100),
      F("edgeProtect", "Edge Protection (%)", 25, 0, 100),
      F("maskFeather", "Mask Feather (%)", 30, 0, 100),
      F("chromaStretch", "Chroma Stretch (%)", 30, 0, 100),
      F("saturationAmt", "Saturation (%)", 112, 0, 300),
      F("contrastAmt", "Contrast (%)", 8, -100, 100),
      F("brightness", "Brightness (%)", 102, 0, 300),
      F("posterizeAmt", "Posterize (%)", 0, 0, 100),
      F("alphaSort", "Alpha Sorting (%)", 40, 0, 100),
      B("animateSort", "Animate Sort", False),
      F("animSpeed", "Animation Speed", 0.5, 0, 6),
      F("flowAmt", "Flow Amount (%)", 0, 0, 100),
      E("spanMode", "Span Mode", ["Threshold Band", "Bright Streaks", "Dark Streaks", "Full Rows"], 0),
      F("dripAmt", "Drip Amount (%)", 0, 0, 100),
      F("glitchRows", "Glitch Rows (%)", 0, 0, 100),
      F("noiseAmt", "Noise (%)", 0, 0, 100),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Mask)", 0, 0, 1),
      F("thresholdSoft", "Threshold Softness (%)", 24, 0, 100),
      F("hueShift", "Hue Shift (deg)", 0, -180, 180),
      F("streakGlow", "Streak Glow (%)", 0, 0, 200),
      F("glowSize", "Glow Size (px)", 18, 0, 100),
      B("unmult", "Unmult", False),
      F("mixOriginal", "Keep Original Detail (%)", 12, 0, 100),
      F("bandWidth", "Band Width (%)", 100, 5, 200),
      F("offsetAmt", "Sort Offset (px)", 0, -400, 400)] + FINISH,
     pr(("Classic Sort Down", {"sortAngle": 180, "maxSpan": 380, "sortAmount": 95}),
        ("Sort Right", {"sortAngle": 90, "maxSpan": 420, "lowerThresh": 15}),
        ("Bright Streaks", {"spanMode": 1, "lowerThresh": 55, "maxSpan": 520, "streakGlow": 45}),
        ("Dark Drips", {"spanMode": 2, "dripAmt": 70, "sortAngle": 180, "maxSpan": 460}),
        ("Hue Flow", {"sortBy": 1, "saturationAmt": 150, "maxSpan": 340}),
        ("Saturation Sort", {"sortBy": 2, "saturationAmt": 165, "chromaStretch": 65}),
        ("Full Row Melt", {"spanMode": 3, "maxSpan": 700, "spanBreaks": 8, "sortAmount": 100}),
        ("Broken Spans", {"spanBreaks": 75, "breakSize": 22, "glitchRows": 35}),
        ("Diagonal Cascade", {"sortAngle": 135, "maxSpan": 480, "flowAmt": 35, "animateSort": True}),
        ("Animated Flow", {"animateSort": True, "animSpeed": 1.3, "flowAmt": 70, "maxSpan": 400}),
        ("Subtle Streak", {"amount": 65, "sortAmount": 55, "maxSpan": 170, "mixOriginal": 45}),
        ("Poster Sort", {"posterizeAmt": 60, "contrastAmt": 28, "maxSpan": 360}),
        ("Reverse Gravity", {"sortAngle": 0, "reverseOrder": True, "maxSpan": 440, "dripAmt": 40})),
     [{"body": r"""
float ps_key(vec3 q_c) {
    int q_m = int(floor(sortBy + 0.5));
    if (q_m == 1) return fx_rgb2hsv(max(q_c, vec3(0.0))).x;
    if (q_m == 2) return fx_rgb2hsv(max(q_c, vec3(0.0))).y;
    if (q_m == 3) return clamp(q_c.r, 0.0, 1.0);
    if (q_m == 4) return clamp(q_c.g, 0.0, 1.0);
    if (q_m == 5) return clamp(q_c.b, 0.0, 1.0);
    if (q_m == 6) return clamp(max(max(q_c.r, q_c.g), q_c.b), 0.0, 1.0);
    return clamp(fx_luma(q_c) * 1.5, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_dir = fx_dir(sortAngle);
    float q_flow = animateSort > 0.5 ? sin(aurea.time.x * animSpeed * 6.2831853)
                 * flowAmt * 0.6 : flowAmt * 0.2;
    vec2 q_px = fx_px(uv);
    float q_breakId = floor(dot(q_px, vec2(-q_dir.y, q_dir.x))
                      / max(breakSize, 1.0));
    float q_break = step(1.0 - spanBreaks * 0.008,
                    fx_hash(vec2(q_breakId + seedVal,
                    floor(dot(q_px, q_dir) / max(breakSize * 2.0, 1.0)))));
    float q_span = maxSpan * (1.0 - q_break * 0.72);
    int q_taps = 24;
    vec3 q_cols[24];
    float q_keys[24];
    float q_alphas[24];
    float q_centerKey = ps_key(q_orig.rgb);
    int q_sm = int(floor(spanMode + 0.5));
    float q_lo = lowerThresh * 0.01;
    float q_hi = upperThresh * 0.01;
    if (q_sm == 1) { q_lo = max(q_lo, 0.45); q_hi = 1.0; }
    if (q_sm == 2) { q_lo = 0.0; q_hi = min(q_hi, 0.55); }
    if (q_sm == 3) { q_lo = 0.0; q_hi = 1.0; }
    float q_bandC = (q_lo + q_hi) * 0.5;
    float q_bandW = max((q_hi - q_lo) * 0.5 * bandWidth * 0.01, 0.01);
    q_lo = q_bandC - q_bandW; q_hi = q_bandC + q_bandW;
    float q_soft = max(thresholdSoft * 0.004, 0.005);
    float q_mask = smoothstep(q_lo - q_soft, q_lo + q_soft, q_centerKey)
                 * smoothstep(q_hi + q_soft, q_hi - q_soft, q_centerKey);
    if (invertThresh > 0.5) q_mask = 1.0 - q_mask;
    float q_edge = length(vec2(
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(2.0, 0.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(2.0, 0.0)))).rgb),
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, 2.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(0.0, 2.0)))).rgb)));
    q_mask *= 1.0 - clamp(q_edge * 3.0, 0.0, 1.0) * edgeProtect * 0.008;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) / 23.0 - 0.5) * q_span
                  + offsetAmt + q_flow;
        vec2 q_suv = uv + fx_uv(q_dir * q_t);
        vec4 q_s = fx_straight(fx_src(q_suv));
        q_cols[q_i] = q_s.rgb;
        q_alphas[q_i] = q_s.a;
        float q_k = ps_key(q_s.rgb);
        float q_in = smoothstep(q_lo - q_soft, q_lo + q_soft, q_k)
                   * smoothstep(q_hi + q_soft, q_hi - q_soft, q_k);
        if (invertThresh > 0.5) q_in = 1.0 - q_in;
        if (q_sm == 3) q_in = 1.0;
        q_keys[q_i] = mix(reverseOrder > 0.5 ? 2.0 : -1.0, q_k, q_in);
    }
    for (int q_i = 0; q_i < 24; ++q_i) {
        for (int q_j = q_i + 1; q_j < 24; ++q_j) {
            bool q_swap = reverseOrder > 0.5 ? (q_keys[q_j] > q_keys[q_i])
                                       : (q_keys[q_j] < q_keys[q_i]);
            if (q_swap) {
                float q_tk = q_keys[q_i]; q_keys[q_i] = q_keys[q_j]; q_keys[q_j] = q_tk;
                vec3 q_tc = q_cols[q_i]; q_cols[q_i] = q_cols[q_j]; q_cols[q_j] = q_tc;
                float q_ta = q_alphas[q_i]; q_alphas[q_i] = q_alphas[q_j]; q_alphas[q_j] = q_ta;
            }
        }
    }
    float q_pos = clamp((q_centerKey - q_lo) / max(q_hi - q_lo, 0.01), 0.0, 1.0);
    if (reverseOrder > 0.5) q_pos = 1.0 - q_pos;
    float q_idxF = q_pos * 23.0;
    int q_idx = int(floor(q_idxF));
    int q_idx2 = min(q_idx + 1, 23);
    vec3 q_sorted = mix(q_cols[q_idx], q_cols[q_idx2], fract(q_idxF));
    float q_sortedA = mix(q_alphas[q_idx], q_alphas[q_idx2], fract(q_idxF));
    vec4 q_blur = fx_straight(fx_blur_src(uv, 6.0, gx_taps(quality)));
    q_sorted = mix(q_sorted, q_blur.rgb, streakSmooth * 0.0035);
    q_sorted = mix(q_sorted, gx_sat(q_sorted, 1.5), chromaStretch * 0.004);
    float q_glitchRow = step(1.0 - glitchRows * 0.006,
        fx_hash(vec2(floor(q_px.y / 6.0), floor(aurea.time.y) + seedVal)));
    q_mask = max(q_mask, q_glitchRow * 0.8);
    q_mask = clamp(q_mask * (1.0 + maskFeather * 0.004), 0.0, 1.0);
    q_mask *= sortAmount * 0.01;
    q_mask = max(q_mask, dripAmt * 0.004 * q_mask);
    vec3 q_rgb = mix(q_orig.rgb, q_sorted, q_mask);
    q_rgb = mix(q_rgb, q_orig.rgb, mixOriginal * 0.01 * (1.0 - q_mask * 0.5));
    float q_levels = mix(64.0, 5.0, posterizeAmt * 0.01);
    q_rgb = mix(q_rgb, floor(q_rgb * q_levels + 0.5) / q_levels,
                posterizeAmt * 0.008);
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb = gx_hue(q_rgb, hueShift);
    if (streakGlow > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(uv, glowSize, 24));
        q_rgb += q_glow.rgb * streakGlow * 0.005 * q_mask;
    }
    q_rgb = max(q_rgb + (fx_hash(floor(q_px) + seedVal
              + floor(aurea.time.y) * 0.43) - 0.5) * noiseAmt * 0.005,
              vec3(0.0));
    float q_a = mix(q_orig.a, q_sortedA, q_mask * alphaSort * 0.01);
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.6, 0.0, 1.0);
    if (viewMode > 0.5) { q_rgb = vec3(q_mask, q_centerKey, q_break); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(q_rgb, q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=256)

# ---------------------------------------------------------------- Pixel Dither (retro-pixel)
emit("retro-pixel", "Uni.Pixel Dither", STY,
     "Retro pixel art: chunky pixelation, limited palettes, ordered Bayer "
     "dithering and LCD grid for 8-bit and 16-bit game looks.",
     "Pixel Dither", V,
     [F("pixelSize", "Pixel Size (px)", 7, 1, 64),
      F("pixelAspect", "Pixel Aspect", 1, 0.25, 4),
      P("gridOrigin", "Grid Origin", [0.5, 0.5]),
      F("cellAverage", "Cell Averaging (%)", 85, 0, 100),
      E("paletteMode", "Palette", ["Full Colour", "8-Bit RGB", "Game Boy", "NES-ish",
        "C64-ish", "Mono", "Custom 4", "Sepia"], 1),
      F("bitsPerChannel", "Bits per Channel", 3, 1, 8),
      E("colorMapping", "Colour Mapping", ["Nearest Colour", "By Brightness", "Per Channel"], 0),
      C("custom1", "Custom Colour 1", "#0f380f"),
      C("custom2", "Custom Colour 2", "#306230"),
      C("custom3", "Custom Colour 3", "#8bac0f"),
      C("custom4", "Custom Colour 4", "#9bbc0f"),
      E("ditherMode", "Dither", ["None", "Bayer 2x2", "Bayer 4x4", "Bayer 8x8",
        "Checker", "Noise"], 2),
      F("ditherAmt", "Dither Amount (%)", 55, 0, 100),
      F("contrastAmt", "Contrast (%)", 14, -100, 100),
      F("brightness", "Brightness (%)", 104, 0, 300),
      F("saturationAmt", "Saturation (%)", 118, 0, 300),
      F("hueShift", "Hue Shift (deg)", 0, -180, 180),
      F("lcdCells", "LCD Cells (%)", 22, 0, 100),
      F("pixelGrid", "Pixel Grid (%)", 28, 0, 100),
      C("gridColor", "Grid Colour", "#0a0d12"),
      F("scanlines", "Scanlines (%)", 18, 0, 100),
      F("alphaThresh", "Alpha Threshold (%)", 12, 0, 100),
      F("paletteStrength", "Palette Strength (%)", 92, 0, 100),
      F("colorSteps", "Colour Steps", 6, 2, 32),
      F("gammaAmt", "Gamma", 1.05, 0.3, 3),
      F("posterizeAmt", "Posterize (%)", 35, 0, 100),
      B("animatePixels", "Animate Pixels", False),
      F("animSpeed", "Animation Speed", 0.7, 0, 6),
      F("jitterAmt", "Pixel Jitter (%)", 0, 0, 100),
      F("seedVal", "Random Seed", 17, 0, 999),
      F("edgeDarken", "Edge Darken (%)", 16, 0, 100),
      F("glowAmt", "Screen Glow (%)", 14, 0, 200),
      F("glowSize", "Glow Size (px)", 16, 0, 100),
      F("vignetteAmt", "Vignette (%)", 16, 0, 100),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      E("edgeMode", "Edge Mode", ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
      F("viewMode", "View (0=Result 1=Cells)", 0, 0, 1),
      B("unmult", "Unmult", False)] + FINISH,
     pr(("8-Bit Classic", {"pixelSize": 8, "paletteMode": 1, "bitsPerChannel": 2, "ditherMode": 2}),
        ("Game Boy", {"paletteMode": 2, "pixelSize": 6, "ditherMode": 2, "lcdCells": 45, "saturationAmt": 60}),
        ("NES-ish", {"paletteMode": 3, "pixelSize": 7, "saturationAmt": 135, "scanlines": 35}),
        ("C64-ish", {"paletteMode": 4, "pixelSize": 8, "pixelAspect": 1.4, "scanlines": 28}),
        ("Mono 1-Bit", {"paletteMode": 5, "colorSteps": 2, "ditherMode": 3, "ditherAmt": 85, "contrastAmt": 35}),
        ("Chunky Poster", {"pixelSize": 18, "paletteMode": 1, "colorSteps": 4, "posterizeAmt": 70}),
        ("Fine Pixel Art", {"pixelSize": 4, "paletteMode": 0, "posterizeAmt": 45, "pixelGrid": 12}),
        ("Custom Palette", {"paletteMode": 6, "custom1": "#1b1035", "custom2": "#7b2d8b", "custom3": "#ff7b54", "custom4": "#ffe8c9"}),
        ("Sepia Handheld", {"paletteMode": 7, "lcdCells": 55, "vignetteAmt": 35, "pixelSize": 6}),
        ("LCD Screen", {"lcdCells": 80, "pixelGrid": 55, "scanlines": 30, "glowAmt": 30}),
        ("Animated Sprite", {"animatePixels": True, "jitterAmt": 35, "pixelSize": 9}),
        ("No Dither Flat", {"ditherMode": 0, "paletteMode": 1, "colorSteps": 5, "posterizeAmt": 80}),
        ("Subtle Retro", {"amount": 65, "pixelSize": 5, "paletteStrength": 55, "pixelGrid": 10})),
     [{"body": r"""
float rp_bayer(vec2 q_id, int q_n) {
    vec2 q_m = mod(q_id, float(q_n));
    float q_v = 0.0;
    if (q_n == 2) {
        q_v = (q_m.y < 0.5) ? (q_m.x < 0.5 ? 0.0 : 2.0)
                            : (q_m.x < 0.5 ? 3.0 : 1.0);
        return q_v / 4.0;
    }
    float q_x = q_m.x; float q_y = q_m.y;
    float q_bit = 0.0;
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_bx = mod(floor(q_x), 2.0);
        float q_by = mod(floor(q_y), 2.0);
        float q_digit = (q_by < 0.5) ? (q_bx < 0.5 ? 0.0 : 2.0)
                                     : (q_bx < 0.5 ? 3.0 : 1.0);
        q_bit += q_digit * pow(4.0, float(q_i));
        q_x = floor(q_x * 0.5); q_y = floor(q_y * 0.5);
        if (q_n == 4 && q_i >= 1) break;
    }
    return q_bit / float(q_n * q_n);
}
vec3 rp_palette(vec3 q_c, float q_lum) {
    int q_pm = int(floor(paletteMode + 0.5));
    if (q_pm == 0) return q_c;
    vec3 q_pal[8];
    if (q_pm == 2) {
        q_pal[0] = vec3(0.008, 0.035, 0.008); q_pal[1] = vec3(0.03, 0.11, 0.03);
        q_pal[2] = vec3(0.22, 0.38, 0.02); q_pal[3] = vec3(0.32, 0.5, 0.03);
        q_pal[4] = q_pal[3]; q_pal[5] = q_pal[3]; q_pal[6] = q_pal[3]; q_pal[7] = q_pal[3];
    } else if (q_pm == 3) {
        q_pal[0] = vec3(0.0); q_pal[1] = vec3(0.35, 0.02, 0.02);
        q_pal[2] = vec3(0.02, 0.12, 0.55); q_pal[3] = vec3(0.02, 0.4, 0.08);
        q_pal[4] = vec3(0.75, 0.45, 0.05); q_pal[5] = vec3(0.85, 0.75, 0.55);
        q_pal[6] = vec3(0.55, 0.65, 0.95); q_pal[7] = vec3(1.0);
    } else if (q_pm == 4) {
        q_pal[0] = vec3(0.0); q_pal[1] = vec3(0.45, 0.45, 0.45);
        q_pal[2] = vec3(0.35, 0.05, 0.05); q_pal[3] = vec3(0.05, 0.3, 0.35);
        q_pal[4] = vec3(0.45, 0.25, 0.45); q_pal[5] = vec3(0.1, 0.45, 0.15);
        q_pal[6] = vec3(0.15, 0.15, 0.6); q_pal[7] = vec3(0.85, 0.8, 0.4);
    } else if (q_pm == 5) {
        for (int q_i = 0; q_i < 8; ++q_i)
            q_pal[q_i] = vec3(float(q_i) / 7.0);
    } else if (q_pm == 6) {
        q_pal[0] = custom1.rgb; q_pal[1] = custom2.rgb;
        q_pal[2] = custom3.rgb; q_pal[3] = custom4.rgb;
        q_pal[4] = custom4.rgb; q_pal[5] = custom4.rgb;
        q_pal[6] = custom4.rgb; q_pal[7] = custom4.rgb;
    } else if (q_pm == 7) {
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_t = float(q_i) / 7.0;
            q_pal[q_i] = vec3(q_t * 1.05, q_t * 0.82, q_t * 0.55);
        }
    } else {
        return q_c;
    }
    int q_cm = int(floor(colorMapping + 0.5));
    int q_count = (q_pm == 2 || q_pm == 6) ? 4 : 8;
    if (q_cm == 1) {
        int q_idx = int(clamp(floor(q_lum * float(q_count)), 0.0,
                              float(q_count - 1)));
        return q_pal[q_idx];
    }
    vec3 q_best = q_pal[0]; float q_bd = 1e9;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_count) break;
        vec3 q_d = q_c - q_pal[q_i];
        float q_dist = dot(q_d, q_d * vec3(0.3, 0.59, 0.11));
        if (q_dist < q_bd) { q_bd = q_dist; q_best = q_pal[q_i]; }
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_origin = fx_px(gridOrigin);
    vec2 q_cellSize = vec2(max(pixelSize * pixelAspect, 1.0), max(pixelSize, 1.0));
    vec2 q_id = floor((q_px - q_origin) / q_cellSize);
    vec2 q_centerPx = q_origin + (q_id + 0.5) * q_cellSize;
    if (animatePixels > 0.5) {
        float q_j = fx_hash(q_id + floor(aurea.time.x * animSpeed * 8.0) + seedVal);
        q_centerPx += (vec2(q_j, fx_hash(q_id + 5.0 + seedVal)) - 0.5)
                    * jitterAmt * 0.01 * pixelSize;
    }
    vec2 q_suv = gx_edge_uv(fx_uv(q_centerPx), edgeMode);
    vec4 q_avg = fx_straight(fx_blur_src(q_suv, pixelSize * 0.5, gx_taps(quality)));
    vec4 q_centre = fx_straight(fx_src(q_suv));
    vec4 q_cell = mix(q_centre, q_avg, cellAverage * 0.01);
    vec3 q_rgb = q_cell.rgb * brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gammaAmt, 0.05)));
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb = gx_hue(q_rgb, hueShift);
    int q_dm = int(floor(ditherMode + 0.5));
    float q_dith = 0.5;
    if (q_dm == 1) q_dith = rp_bayer(q_id, 2);
    if (q_dm == 2) q_dith = rp_bayer(q_id, 4);
    if (q_dm == 3) q_dith = rp_bayer(q_id, 8);
    if (q_dm == 4) q_dith = mod(q_id.x + q_id.y, 2.0);
    if (q_dm == 5) q_dith = fx_hash(q_id + seedVal);
    float q_dAmt = (q_dm == 0) ? 0.0 : ditherAmt * 0.01;
    float q_steps = max(colorSteps, 2.0);
    vec3 q_dithered = q_rgb + (q_dith - 0.5) * q_dAmt / q_steps * 1.6;
    float q_lum = clamp(fx_luma(q_dithered) * 1.6, 0.0, 1.0);
    vec3 q_pal = rp_palette(clamp(q_dithered, 0.0, 1.2), q_lum);
    float q_levels = pow(2.0, clamp(bitsPerChannel, 1.0, 8.0)) - 1.0;
    vec3 q_quant = floor(clamp(q_dithered, 0.0, 1.0) * q_levels + 0.5)
                 / max(q_levels, 1.0);
    int q_pm = int(floor(paletteMode + 0.5));
    vec3 q_mapped = (q_pm == 1) ? q_quant : q_pal;
    if (colorMapping > 1.5) q_mapped = q_quant;
    q_mapped = mix(q_mapped,
        floor(q_mapped * q_steps + 0.5) / q_steps, posterizeAmt * 0.006);
    q_rgb = mix(q_rgb, q_mapped, paletteStrength * 0.01);
    vec2 q_f = fract((q_px - q_origin) / q_cellSize);
    float q_gridLine = smoothstep(0.06, 0.0, min(min(q_f.x, 1.0 - q_f.x),
                        min(q_f.y, 1.0 - q_f.y)));
    q_rgb = mix(q_rgb, gridColor.rgb, q_gridLine * pixelGrid * 0.01);
    float q_sub = mod(floor((q_px.x - q_origin.x) / max(pixelSize / 3.0, 1.0)), 3.0);
    vec3 q_lcdMask = vec3(step(q_sub, 0.5),
                          step(0.5, q_sub) * step(q_sub, 1.5),
                          step(1.5, q_sub)) * 1.7 + 0.25;
    q_rgb *= mix(vec3(1.0), q_lcdMask, lcdCells * 0.008);
    float q_scan = 0.55 + 0.45 * sin(q_px.y / max(pixelSize, 1.0) * 6.2831853);
    q_rgb *= mix(1.0, q_scan, scanlines * 0.01);
    float q_edge = clamp(abs(q_cell.a - q_avg.a) * 2.5, 0.0, 1.0);
    q_rgb *= 1.0 - q_edge * edgeDarken * 0.006;
    if (glowAmt > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(q_suv, glowSize, 24));
        q_rgb += q_glow.rgb * glowAmt * 0.004;
    }
    vec2 q_d = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    q_rgb *= mix(1.0, smoothstep(1.05, 0.4, length(q_d) * 1.3), vignetteAmt * 0.01);
    float q_a = q_cell.a;
    if (alphaThresh > 0.1)
        q_a = smoothstep(alphaThresh * 0.01 - 0.04, alphaThresh * 0.01 + 0.04, q_a);
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.6, 0.0, 1.0);
    if (viewMode > 0.5) {
        q_rgb = vec3(fx_hash(q_id + seedVal), q_dith, q_lum); q_a = 1.0;
    }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=64)

# ---------------------------------------------------------------- Retrograde
emit("retrograde", "Uni.Retrograde", STY,
     "8mm and 16mm home-movie film: procedural grain, dust, hairs, scratches, "
     "gate weave, flicker, faded colour and rounded frame edges. No scans.",
     "Retrograde", V,
     [E("filmStock", "Film Stock", ["8mm Colour", "16mm Colour", "8mm B&W",
        "16mm B&W", "Super 8", "Faded Print"], 4),
      B("fps18", "18 FPS", True),
      F("frameRate", "Frame Rate (fps)", 18, 6, 30),
      E("frameSize", "Frame Size", ["4:3", "16:9", "Square", "Native"], 0),
      P("imageOffset", "Image Offset", [0.5, 0.5]),
      E("edgeStyle", "Edge Style", ["Rounded Gate", "Hard Gate", "Torn Edge",
        "Sprocket Left", "Sprockets Both"], 0),
      F("gateInset", "Gate Inset (%)", 3.5, 0, 25),
      F("gateRoundness", "Gate Roundness (%)", 45, 0, 100),
      F("gateSoftness", "Gate Softness (%)", 35, 0, 100),
      C("gateColor", "Gate Colour", "#0a0806"),
      F("vignetteAmt", "Vignette (%)", 42, 0, 100),
      F("filmFading", "Film Fading (%)", 38, 0, 100),
      E("colorProcess", "Colour Process", ["Kodachrome-ish", "Ektachrome-ish",
        "Fuji-ish", "Sepia", "B&W"], 0),
      F("saturationAmt", "Saturation (%)", 82, 0, 250),
      F("exposureAmt", "Exposure (%)", 104, 0, 300),
      F("blurAmt", "Blur (px)", 1.6, 0, 24),
      F("warmth", "Warmth", 22, -100, 100),
      F("contrastAmt", "Contrast (%)", -8, -100, 100),
      F("fadedBlacks", "Faded Blacks (%)", 34, 0, 100),
      F("halationAmt", "Halation (%)", 28, 0, 200),
      F("halationSize", "Halation Size (px)", 26, 0, 120),
      C("halationColor", "Halation Colour", "#ff7a33"),
      F("colorBleed", "Colour Bleed (px)", 1.8, 0, 24),
      F("dustCount", "Grime: Dust Count (%)", 34, 0, 100),
      F("dustScale", "Grime: Dust Scale", 1.4, 0.2, 6),
      F("hairCount", "Grime: Hair Count (%)", 22, 0, 100),
      F("splotchCount", "Grime: Splotch Count (%)", 18, 0, 100),
      F("scratchAmt", "Scratches (%)", 26, 0, 100),
      F("scratchCount", "Scratch Count", 5, 0, 40),
      F("grainAmt", "Film Grain (%)", 42, 0, 150),
      F("grainSize", "Grain Size", 1.6, 0.4, 6),
      F("gateWeave", "Gate Weave (px)", 2.2, 0, 30),
      F("frameJitter", "Frame Jitter (px)", 1.4, 0, 30),
      F("frameSlip", "Frame Slip (%)", 10, 0, 100),
      F("flickerAmt", "Flicker (%)", 26, 0, 100),
      F("lightLeak", "Light Leak (%)", 14, 0, 100),
      C("leakColor", "Light Leak Colour", "#ff9a3d"),
      F("seedVal", "Random Seed", 21, 0, 999),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Grime)", 0, 0, 1)] + FINISH,
     pr(("Super 8 Home Movie", {"filmStock": 4, "frameSize": 0, "grainAmt": 55, "dustCount": 45, "flickerAmt": 38}),
        ("16mm Documentary", {"filmStock": 1, "frameSize": 1, "grainAmt": 30, "dustCount": 20, "saturationAmt": 95}),
        ("8mm B&W Archive", {"filmStock": 2, "colorProcess": 4, "scratchAmt": 55, "dustCount": 60, "contrastAmt": 18}),
        ("Faded Family Print", {"filmStock": 5, "filmFading": 75, "fadedBlacks": 65, "saturationAmt": 55, "warmth": 45}),
        ("Kodachrome Vivid", {"colorProcess": 0, "saturationAmt": 125, "contrastAmt": 16, "grainAmt": 28}),
        ("Ektachrome Cool", {"colorProcess": 1, "warmth": -28, "saturationAmt": 105}),
        ("Sepia Memory", {"colorProcess": 3, "vignetteAmt": 60, "blurAmt": 3.2, "lightLeak": 30}),
        ("Damaged Reel", {"scratchAmt": 85, "scratchCount": 16, "hairCount": 65, "splotchCount": 55, "frameSlip": 45}),
        ("Sprocket Strip", {"edgeStyle": 4, "frameSize": 2, "gateInset": 7, "grainAmt": 48}),
        ("Square Vintage", {"frameSize": 2, "gateRoundness": 70, "vignetteAmt": 55}),
        ("Gate Weave Drunk", {"gateWeave": 9, "frameJitter": 6, "frameSlip": 35, "fps18": True}),
        ("Clean 16mm", {"filmStock": 1, "dustCount": 6, "scratchAmt": 4, "grainAmt": 18, "filmFading": 12, "frameSize": 3}),
        ("Light Leak Summer", {"lightLeak": 65, "warmth": 55, "halationAmt": 55, "saturationAmt": 110})),
     [{"body": r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_fps = fps18 > 0.5 ? frameRate : 24.0;
    float q_tick = floor(aurea.time.x * q_fps);
    int q_stock = int(floor(filmStock + 0.5));
    float q_stockGrain = (q_stock == 0 || q_stock == 2 || q_stock == 4) ? 1.35 : 0.8;
    float q_stockSat = (q_stock == 2 || q_stock == 3) ? 0.0 : 1.0;
    if (q_stock == 5) q_stockSat = 0.55;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    int q_fs = int(floor(frameSize + 0.5));
    float q_target = q_asp;
    if (q_fs == 0) q_target = 4.0 / 3.0;
    if (q_fs == 1) q_target = 16.0 / 9.0;
    if (q_fs == 2) q_target = 1.0;
    vec2 q_fit = vec2(min(1.0, q_target / q_asp), min(1.0, q_asp / q_target));
    vec2 q_local = (uv - 0.5) / max(q_fit, vec2(0.01)) + 0.5;
    vec2 q_weave = vec2(
        fx_noise(vec2(q_tick * 0.37 + seedVal, 1.1)) - 0.5,
        fx_noise(vec2(q_tick * 0.41 + seedVal, 7.7)) - 0.5) * gateWeave * 2.0;
    q_weave += (fx_hash2(vec2(q_tick + seedVal, 3.3)) - 0.5) * frameJitter * 2.0;
    float q_slip = step(1.0 - frameSlip * 0.004,
                   fx_hash(vec2(q_tick + seedVal, 9.9)));
    q_weave.y += q_slip * (fx_hash(vec2(q_tick, seedVal)) - 0.5) * 130.0;
    vec2 q_suv = q_local + (imageOffset - 0.5) * 0.35 + fx_uv(q_weave);
    vec4 q_soft = fx_straight(fx_blur_src(q_suv, blurAmt, gx_taps(quality)));
    vec3 q_rgb = q_soft.rgb;
    float q_alpha = q_soft.a;
    vec3 q_bleed = vec3(
        fx_straight(fx_src(q_suv + fx_uv(vec2(colorBleed, 0.0)))).r,
        q_rgb.g,
        fx_straight(fx_src(q_suv - fx_uv(vec2(colorBleed, 0.0)))).b);
    q_rgb = mix(q_rgb, q_bleed, clamp(colorBleed / 8.0, 0.0, 0.8));
    int q_cp = int(floor(colorProcess + 0.5));
    if (q_cp == 0) q_rgb *= vec3(1.08, 0.98, 0.88);
    if (q_cp == 1) q_rgb *= vec3(0.94, 1.0, 1.1);
    if (q_cp == 2) q_rgb *= vec3(0.96, 1.06, 0.94);
    if (q_cp == 3) q_rgb = vec3(fx_luma(q_rgb)) * vec3(1.12, 0.88, 0.58);
    if (q_cp == 4) q_rgb = vec3(fx_luma(q_rgb));
    q_rgb *= exposureAmt * 0.01;
    q_rgb *= vec3(1.0 + warmth * 0.0018, 1.0, 1.0 - warmth * 0.0018);
    float q_fade = filmFading * 0.01;
    q_rgb = q_rgb * (1.0 - q_fade * 0.45) + vec3(0.10, 0.085, 0.06) * q_fade;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01 - q_fade * 0.25);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01 * q_stockSat);
    q_rgb += vec3(0.055, 0.045, 0.035) * fadedBlacks * 0.01
           * (1.0 - clamp(fx_luma(q_rgb) * 2.2, 0.0, 1.0));
    if (halationAmt > 0.1) {
        vec4 q_hal = fx_straight(fx_blur_src(q_suv, halationSize, 24));
        float q_hm = gx_softknee(fx_luma(q_hal.rgb), 0.32, 0.5);
        q_rgb += halationColor.rgb * q_hm * halationAmt * 0.006;
    }
    float q_flick = 1.0 + (fx_hash(vec2(q_tick + seedVal, 5.5)) - 0.5)
                  * flickerAmt * 0.01;
    q_rgb *= q_flick;
    vec2 q_px = fx_px(uv);
    float q_leak = exp(-length((q_local - vec2(0.92, 0.12))
                   * vec2(q_asp, 1.0)) * 2.6)
                 + 0.6 * exp(-length((q_local - vec2(0.05, 0.9))
                   * vec2(q_asp, 1.0)) * 3.2);
    q_rgb += leakColor.rgb * q_leak * lightLeak * 0.007
           * (0.6 + 0.4 * fx_noise(vec2(q_tick * 0.2 + seedVal, 2.0)));
    float q_grain = fx_hash(floor(q_px / max(grainSize, 0.3))
                  + q_tick * 13.7 + seedVal) - 0.5;
    float q_grain2 = fx_fbm(q_px * 0.22 / max(grainSize, 0.3)
                   + q_tick * 3.1 + seedVal, 2) - 0.5;
    q_rgb = max(q_rgb + (q_grain * 0.75 + q_grain2 * 0.6)
              * grainAmt * 0.0038 * q_stockGrain
              * (1.15 - clamp(fx_luma(q_rgb), 0.0, 1.0)), vec3(0.0));
    float q_grime = 0.0;
    vec2 q_dustId = floor(q_px / max(7.0 * dustScale, 1.0));
    float q_dustHash = fx_hash(q_dustId + q_tick * 0.91 + seedVal);
    float q_dustOn = step(1.0 - dustCount * 0.0022, q_dustHash);
    vec2 q_dustF = fract(q_px / max(7.0 * dustScale, 1.0)) - 0.5;
    float q_dust = q_dustOn * smoothstep(0.34, 0.08, length(q_dustF));
    q_grime += q_dust;
    vec2 q_splotchId = floor(q_px / 90.0);
    float q_splotch = step(1.0 - splotchCount * 0.004,
        fx_hash(q_splotchId + floor(q_tick / 3.0) + seedVal))
        * smoothstep(0.5, 0.12, length(fract(q_px / 90.0) - 0.5))
        * (0.5 + fx_fbm(q_px * 0.03 + seedVal, 3));
    q_grime += q_splotch * 0.8;
    float q_hair = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_hx = fx_hash(vec2(float(q_i) + seedVal, q_tick * 0.53)) * aurea.region.z;
        float q_hy = fx_hash(vec2(float(q_i) * 3.1 + seedVal, q_tick * 0.61))
                   * aurea.region.w;
        vec2 q_hp = q_px - vec2(q_hx, q_hy);
        float q_curve = sin(q_hp.y * 0.045 + float(q_i) * 2.0) * 14.0;
        float q_hd = abs(q_hp.x - q_curve);
        float q_hlen = smoothstep(90.0, 30.0, abs(q_hp.y));
        q_hair += smoothstep(1.6, 0.4, q_hd) * q_hlen;
    }
    q_hair *= hairCount * 0.01;
    q_grime += clamp(q_hair, 0.0, 1.0);
    float q_scratch = 0.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        if (float(q_i) >= scratchCount) break;
        float q_sx = fx_hash(vec2(float(q_i) * 7.3 + seedVal,
                             floor(q_tick / 9.0))) * aurea.region.z;
        q_sx += sin(q_px.y * 0.008 + float(q_i)) * 3.0;
        float q_on = step(0.35, fx_hash(vec2(float(q_i), q_tick * 0.77 + seedVal)));
        q_scratch += smoothstep(1.8, 0.3, abs(q_px.x - q_sx)) * q_on;
    }
    q_scratch *= scratchAmt * 0.01;
    q_rgb *= 1.0 - clamp(q_grime, 0.0, 1.0) * 0.82;
    q_rgb = mix(q_rgb, vec3(0.92, 0.88, 0.8), clamp(q_scratch, 0.0, 1.0) * 0.75);
    vec2 q_d = (q_local - 0.5) * vec2(q_asp, 1.0);
    q_rgb *= mix(1.0, smoothstep(1.08, 0.32, length(q_d) * 1.3), vignetteAmt * 0.01);
    int q_es = int(floor(edgeStyle + 0.5));
    float q_inset = gateInset * 0.01;
    vec2 q_gateP = abs(q_local - 0.5) - vec2(0.5 - q_inset);
    float q_round = gateRoundness * 0.01 * 0.14;
    float q_gateDist = length(max(q_gateP + q_round, vec2(0.0)))
                     + min(max(q_gateP.x, q_gateP.y) + q_round, 0.0) - q_round;
    if (q_es == 2) q_gateDist += (fx_fbm(q_px * 0.02 + seedVal, 3) - 0.5) * 0.05;
    float q_soft2 = mix(0.0015, 0.05, gateSoftness * 0.01);
    if (q_es == 1) q_soft2 = 0.0015;
    float q_gate = smoothstep(q_soft2, -q_soft2, q_gateDist);
    vec3 q_final = mix(gateColor.rgb, q_rgb, q_gate);
    float q_a = mix(1.0, max(q_alpha, 0.97), q_gate);
    if (q_es == 3 || q_es == 4) {
        float q_holeY = fract(q_local.y * 9.0);
        float q_hole = smoothstep(0.16, 0.1, abs(q_holeY - 0.5))
                     * smoothstep(0.045, 0.03, abs(q_local.x - 0.035));
        if (q_es == 4)
            q_hole = max(q_hole, smoothstep(0.16, 0.1, abs(q_holeY - 0.5))
                     * smoothstep(0.045, 0.03, abs(q_local.x - 0.965)));
        q_final = mix(q_final, vec3(0.75, 0.72, 0.66), q_hole * 0.9);
        q_a = max(q_a, q_hole);
    }
    if (viewMode > 0.5) {
        q_final = vec3(clamp(q_grime, 0.0, 1.0), clamp(q_scratch, 0.0, 1.0), q_gate);
        q_a = 1.0;
    }
    vec4 q_res = mix(q_orig, vec4(max(q_final, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=96)

# ---------------------------------------------------------------- Toonit
emit("toonit", "Uni.Toonit", STY,
     "Cartoon rendering: edge-preserving smoothing, flat toon shading, "
     "posterised colour fields, ink outlines and halftone comic shading.",
     "Toonit", V,
     [E("styleMode", "Style", ["Flat Cartoon", "Graphic Novel", "Comic Noir",
        "Half-Tone", "Stipple", "Poster Paint", "Marker", "Gouache"], 0),
      F("smoothness", "Smoothness (px)", 7, 0, 40),
      F("detailPreserve", "Detail Preservation (%)", 45, 0, 100),
      F("colorLevels", "Colour Levels", 6, 2, 24),
      F("posterizeAmt", "Posterize (%)", 72, 0, 100),
      F("bandSoftness", "Band Softness (%)", 26, 0, 100),
      F("saturationAmt", "Saturation (%)", 122, 0, 300),
      F("shadingAmt", "Shading Amount (%)", 58, 0, 100),
      F("dotSize", "Dot / Hatch Size (px)", 8, 2, 48),
      F("keepColor", "Keep Colour (%)", 88, 0, 100),
      F("lineAmt", "Line Amount (%)", 78, 0, 150),
      F("lineWidth", "Line Width (px)", 2.1, 0.25, 14),
      F("lineThresh", "Line Threshold (%)", 26, 0, 100),
      F("lineSoftness", "Line Softness (%)", 34, 0, 100),
      F("lineDetail", "Line Detail (%)", 55, 0, 100),
      F("lineThickness", "Line Thickness (%)", 50, 0, 200),
      C("lineColor", "Line Colour", "#14100e"),
      B("sketchOutline", "Sketch Outline", False),
      F("sketchAmt", "Sketch Amount (%)", 35, 0, 100),
      F("contrastAmt", "Contrast (%)", 14, -100, 100),
      F("brightness", "Brightness (%)", 104, 0, 300),
      F("shadowTone", "Shadow Tone (%)", 42, 0, 100),
      C("shadowColor", "Shadow Colour", "#3d4a7a"),
      F("highlightTone", "Highlight Tone (%)", 30, 0, 100),
      C("highlightColor", "Highlight Colour", "#fff2cf"),
      F("hatchAmt", "Hatching (%)", 0, 0, 100),
      A("hatchAngle", "Hatch Angle", 45),
      F("stippleAmt", "Stipple (%)", 0, 0, 100),
      F("paperTexture", "Paper Texture (%)", 12, 0, 100),
      C("paperColor", "Paper Colour", "#f6efdd"),
      F("inkBleed", "Ink Bleed (px)", 0.8, 0, 12),
      F("colorBleed", "Colour Bleed (%)", 18, 0, 100),
      F("flatness", "Flatness (%)", 62, 0, 100),
      F("warmth", "Warmth", 6, -100, 100),
      F("seedVal", "Random Seed", 3, 0, 999),
      F("amount", "Amount (%)", 100, 0, 100),
      E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
      F("viewMode", "View (0=Result 1=Lines)", 0, 0, 1),
      B("outlinesOnly", "Outlines Only", False),
      B("unmult", "Unmult", False)] + FINISH,
     pr(("Flat Cartoon", {"styleMode": 0, "colorLevels": 6, "lineAmt": 85, "saturationAmt": 130}),
        ("Graphic Novel", {"styleMode": 1, "colorLevels": 5, "contrastAmt": 32, "shadowTone": 65, "lineWidth": 3}),
        ("Comic Noir", {"styleMode": 2, "keepColor": 0, "contrastAmt": 45, "colorLevels": 4, "lineAmt": 95}),
        ("Half-Tone Comic", {"styleMode": 3, "dotSize": 9, "shadingAmt": 80, "saturationAmt": 135}),
        ("Stipple Ink", {"styleMode": 4, "stippleAmt": 85, "keepColor": 25, "dotSize": 5}),
        ("Poster Paint", {"styleMode": 5, "smoothness": 12, "colorLevels": 8, "lineAmt": 35, "flatness": 80}),
        ("Marker Sketch", {"styleMode": 6, "sketchOutline": True, "sketchAmt": 70, "lineAmt": 90, "paperTexture": 35}),
        ("Gouache Soft", {"styleMode": 7, "smoothness": 16, "bandSoftness": 70, "lineAmt": 22, "saturationAmt": 112}),
        ("Bold Outline", {"lineWidth": 4.2, "lineThickness": 130, "lineAmt": 110, "colorLevels": 5}),
        ("No Lines Flat", {"lineAmt": 0, "flatness": 90, "colorLevels": 7, "posterizeAmt": 90}),
        ("Outlines Only", {"outlinesOnly": True, "lineAmt": 100, "paperTexture": 25}),
        ("Hatched Shading", {"hatchAmt": 75, "hatchAngle": 35, "shadingAmt": 70, "keepColor": 60}),
        ("Subtle Toon", {"amount": 65, "posterizeAmt": 45, "lineAmt": 45, "smoothness": 5})),
     [{"body": r"""
vec3 tn_kuwahara(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_straight(fx_src(q_uv)).rgb;
    vec3 q_mean[4];
    vec3 q_var[4];
    for (int q_s = 0; q_s < 4; ++q_s) {
        q_mean[q_s] = vec3(0.0); q_var[q_s] = vec3(0.0);
    }
    int q_taps = 24;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius * sqrt((float(q_i) + 0.5) / 24.0);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_r;
        vec3 q_c = fx_straight(fx_src(q_uv + fx_uv(q_off))).rgb;
        int q_sector = int(floor(mod(atan(q_off.y, q_off.x) + 3.14159265,
                                 6.2831853) / 1.5707963));
        q_sector = clamp(q_sector, 0, 3);
        q_mean[q_sector] += q_c;
        q_var[q_sector] += q_c * q_c;
    }
    vec3 q_best = q_mean[0] / 6.0;
    float q_bestVar = 1e9;
    for (int q_s = 0; q_s < 4; ++q_s) {
        vec3 q_m = q_mean[q_s] / 6.0;
        vec3 q_v = abs(q_var[q_s] / 6.0 - q_m * q_m);
        float q_tv = q_v.r + q_v.g + q_v.b;
        if (q_tv < q_bestVar) { q_bestVar = q_tv; q_best = q_m; }
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    int q_style = int(floor(styleMode + 0.5));
    float q_smoothR = smoothness * (q_style == 7 ? 1.5 : 1.0);
    vec3 q_smooth = tn_kuwahara(uv, q_smoothR);
    vec4 q_blur = fx_straight(fx_blur_src(uv, smoothness * 0.7, gx_taps(quality)));
    q_smooth = mix(q_smooth, q_blur.rgb, 0.28);
    q_smooth = mix(q_smooth, q_orig.rgb, detailPreserve * 0.0045);
    vec3 q_rgb = q_smooth * brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb *= vec3(1.0 + warmth * 0.0015, 1.0, 1.0 - warmth * 0.0015);
    float q_lum = clamp(fx_luma(q_rgb) * 1.55, 0.0, 1.0);
    float q_levels = max(colorLevels, 2.0);
    float q_band = floor(q_lum * q_levels) / max(q_levels - 1.0, 1.0);
    float q_frac = fract(q_lum * q_levels);
    float q_softBand = mix(q_band,
        (floor(q_lum * q_levels) + smoothstep(0.5 - bandSoftness * 0.005,
        0.5 + bandSoftness * 0.005, q_frac)) / max(q_levels - 1.0, 1.0),
        bandSoftness * 0.01);
    float q_toonLum = mix(q_lum, clamp(q_softBand, 0.0, 1.0),
                          posterizeAmt * 0.01 * (0.45 + flatness * 0.0055));
    vec3 q_chroma = q_rgb / max(fx_luma(q_rgb), 0.02);
    vec3 q_toon = q_chroma * q_toonLum / 1.55;
    vec3 q_quant = floor(clamp(q_rgb, 0.0, 1.0) * q_levels + 0.5) / q_levels;
    q_toon = mix(q_toon, q_quant, flatness * 0.004);
    q_toon = gx_sat(q_toon, saturationAmt * 0.01);
    float q_shadowMask = smoothstep(0.42, 0.12, q_toonLum)
                       * shadingAmt * 0.01;
    q_toon = mix(q_toon, shadowColor.rgb * (0.35 + q_toonLum),
                 q_shadowMask * shadowTone * 0.008);
    float q_hiMask = smoothstep(0.68, 0.95, q_toonLum) * shadingAmt * 0.01;
    q_toon = mix(q_toon, highlightColor.rgb, q_hiMask * highlightTone * 0.007);
    vec2 q_px = fx_px(uv);
    if (q_style == 3 || hatchAmt > 0.1) {
        vec2 q_hp = fx_rot(q_px, -hatchAngle);
        float q_hatch = smoothstep(0.42, 0.3,
            abs(fract(q_hp.x / max(dotSize, 1.0)) - 0.5))
            * smoothstep(0.55, 0.2, q_toonLum);
        float q_amt = q_style == 3 ? shadingAmt * 0.006 : hatchAmt * 0.008;
        q_toon *= 1.0 - q_hatch * q_amt;
    }
    if (q_style == 3) {
        vec2 q_cell = fract(q_px / max(dotSize, 1.0)) - 0.5;
        float q_dot = smoothstep(0.42, 0.3, length(q_cell))
                    * smoothstep(0.75, 0.25, q_toonLum);
        q_toon = mix(q_toon, q_toon * 0.45, q_dot * shadingAmt * 0.007);
    }
    if (q_style == 4 || stippleAmt > 0.1) {
        vec2 q_id = floor(q_px / max(dotSize * 0.55, 1.0));
        float q_stip = step(fx_hash(q_id + seedVal),
                       (1.0 - q_toonLum) * 0.85)
                     * smoothstep(0.4, 0.15,
                       length(fract(q_px / max(dotSize * 0.55, 1.0)) - 0.5));
        float q_amt = q_style == 4 ? 0.75 : stippleAmt * 0.008;
        q_toon = mix(q_toon, lineColor.rgb, q_stip * q_amt * 0.8);
    }
    q_toon = mix(vec3(q_toonLum / 1.55), q_toon, keepColor * 0.01);
    if (q_style == 2) q_toon = vec3(q_toonLum / 1.55) * 1.35;
    vec2 q_e = fx_uv(vec2(max(lineWidth, 0.25)
              * mix(0.6, 1.7, lineThickness * 0.01)));
    float q_l00 = fx_luma(fx_straight(fx_src(uv + vec2(-q_e.x, -q_e.y))).rgb);
    float q_l10 = fx_luma(fx_straight(fx_src(uv + vec2(0.0, -q_e.y))).rgb);
    float q_l20 = fx_luma(fx_straight(fx_src(uv + vec2(q_e.x, -q_e.y))).rgb);
    float q_l01 = fx_luma(fx_straight(fx_src(uv + vec2(-q_e.x, 0.0))).rgb);
    float q_l21 = fx_luma(fx_straight(fx_src(uv + vec2(q_e.x, 0.0))).rgb);
    float q_l02 = fx_luma(fx_straight(fx_src(uv + vec2(-q_e.x, q_e.y))).rgb);
    float q_l12 = fx_luma(fx_straight(fx_src(uv + vec2(0.0, q_e.y))).rgb);
    float q_l22 = fx_luma(fx_straight(fx_src(uv + vec2(q_e.x, q_e.y))).rgb);
    vec2 q_grad = vec2((q_l20 + 2.0 * q_l21 + q_l22) - (q_l00 + 2.0 * q_l01 + q_l02),
                       (q_l02 + 2.0 * q_l12 + q_l22) - (q_l00 + 2.0 * q_l10 + q_l20));
    float q_edge = length(q_grad) * mix(0.5, 1.6, lineDetail * 0.01);
    float q_th = lineThresh * 0.004;
    float q_line = smoothstep(q_th, q_th + max(lineSoftness * 0.005, 0.01),
                              q_edge);
    q_line *= lineAmt * 0.01;
    if (sketchOutline > 0.5) {
        vec2 q_wob = vec2(fx_noise(q_px * 0.05 + seedVal),
                          fx_noise(q_px * 0.05 + 31.0 + seedVal)) - 0.5;
        float q_sk = fx_luma(fx_straight(fx_src(uv + fx_uv(q_wob * 7.0))).rgb);
        q_line = max(q_line, smoothstep(0.16, 0.02,
                     abs(q_sk - fx_luma(q_orig.rgb))) * sketchAmt * 0.008);
    }
    float q_bleedMask = clamp(q_line + inkBleed * 0.03, 0.0, 1.0);
    q_toon = mix(q_toon, q_blur.rgb, colorBleed * 0.003 * (1.0 - q_line));
    vec3 q_rgb2 = mix(q_toon, lineColor.rgb, clamp(q_bleedMask, 0.0, 1.0));
    float q_paperTex = fx_fbm(q_px * 0.09 + seedVal, 3);
    q_rgb2 = mix(q_rgb2, paperColor.rgb,
                 paperTexture * 0.0035 * (0.4 + q_paperTex));
    q_rgb2 *= 1.0 + (q_paperTex - 0.5) * paperTexture * 0.005;
    float q_a = q_orig.a;
    if (outlinesOnly > 0.5) {
        q_rgb2 = mix(paperColor.rgb, lineColor.rgb, clamp(q_line, 0.0, 1.0));
        q_a = max(q_orig.a, clamp(q_line, 0.0, 1.0));
    }
    if (unmult > 0.5) q_a = clamp(max(q_line, fx_luma(q_rgb2) * 1.4), 0.0, 1.0);
    if (viewMode > 0.5) { q_rgb2 = vec3(clamp(q_line, 0.0, 1.0)); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(max(q_rgb2, vec3(0.0)), q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
"""}],
     margin=96)
