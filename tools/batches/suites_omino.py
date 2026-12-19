#!/usr/bin/env python3
"""Omino Suite (omitted by Claude). David Van Brink's experimental tools."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from suites_common import F, I, B, E, C, P, A, plug, presets13, write_plugins

V, VD, CAT = "omino", "Omino", "Omino Suite"
PLUGINS = []

def add(slug, name, summary, params, presets, body, margin=128):
    PLUGINS.append(plug(slug, name, V, VD, CAT, summary, params,
                        presets13(presets), body, margin=margin))

add("omino-diffusion", "Omino Diffusion",
    "Error-diffusion rendering with exaggerated quantization error: "
    "wavy halftone lines and digital synthesizer distortion.",
    [F("errorAcross", "Error Across", 0.85, -2, 3),
     F("errorAside", "Error Aside", 0.45, -2, 3),
     F("width1", "Width 1 (px)", 6, 1, 64),
     F("width2", "Width 2 (px)", 3, 1, 64),
     F("levels", "Levels", 2, 2, 16),
     B("useColor", "Use Color", False),
     C("inkColor", "Ink Color", "#101014"),
     C("paperColor", "Paper Color", "#F4F1E8"),
     F("threshold", "Threshold (%)", 50, 1, 99),
     A("direction", "Direction", 90),
     F("amount", "Amount (%)", 96, 0, 100),
     F("gammaCurve", "Gamma", 1.0, 0.2, 3)],
    [("Classic Diffusion", dict(errorAcross=1.1, errorAside=0.6, width1=8)),
     ("Synthesizer", dict(errorAcross=1.8, errorAside=1.2, width1=14, width2=7)),
     ("Fine Lines", dict(width1=2, width2=1.5, errorAcross=0.7)),
     ("Coarse Waves", dict(width1=28, width2=16, errorAcross=1.4)),
     ("Color Diffusion", dict(useColor=True, levels=4, errorAcross=1.0)),
     ("Multi Level", dict(levels=6, errorAcross=0.9)),
     ("Inverted", dict(inkColor="#F4F1E8", paperColor="#101014")),
     ("CRT Green", dict(inkColor="#2AFF7A", paperColor="#04140A", width1=5)),
     ("Vertical Flow", dict(direction=0, errorAcross=1.2)),
     ("Diagonal Flow", dict(direction=45, errorAcross=1.3)),
     ("Negative Error", dict(errorAcross=-0.8, errorAside=-0.4)),
     ("Threshold High", dict(threshold=72, errorAcross=1.0)),
     ("Transition Glitch", dict(errorAcross=2.4, errorAside=1.8, width1=20))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_dir = fx_dir(direction);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_along = dot(q_px, q_dir);
    float q_across = dot(q_px, q_perp);
    vec3 q_acc = vec3(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 28; ++q_i) {
        float q_back = float(q_i) * width1 * 0.55;
        vec2 q_p = q_px - q_dir * q_back
                 + q_perp * sin(q_along * 0.02 + float(q_i)) * width2 * 0.4;
        vec4 q_s = fx_straight(fx_src(fx_uv(q_p)));
        float q_w = exp(-float(q_i) * 0.16);
        q_acc += q_s.rgb * q_w;
        q_wsum += q_w;
    }
    vec3 q_avg = q_acc / max(q_wsum, 1e-5);
    float q_wave = sin(q_across / max(width1, 0.5) * 3.14159
                       + (fx_luma(q_avg) - 0.5) * errorAcross * 9.0
                       + fx_fbm(uv * 7.0 + seed, 3) * errorAside * 4.0);
    vec3 q_col;
    if (useColor > 0.5) {
        vec3 q_q = floor(pow(max(q_avg, vec3(0.0)), vec3(gammaCurve))
                         * levels + q_wave * 0.42 * errorAcross) / max(levels - 1.0, 1.0);
        q_col = clamp(q_q, 0.0, 1.0);
    } else {
        float q_v = pow(fx_luma(q_avg), gammaCurve)
                  + q_wave * 0.16 * errorAcross
                  + (fx_hash(floor(q_px / max(width2, 0.5)) + seed) - 0.5)
                    * 0.14 * abs(errorAside);
        float q_step = smoothstep(threshold * 0.01 - 0.08,
                                  threshold * 0.01 + 0.08, q_v);
        float q_lev = floor(q_v * levels + 0.5) / max(levels - 1.0, 1.0);
        float q_mixv = mix(q_step, clamp(q_lev, 0.0, 1.0),
                           clamp((levels - 2.0) * 0.25, 0.0, 1.0));
        q_col = mix(inkColor.rgb, paperColor.rgb, q_mixv);
    }
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=160)

add("omino-halftone", "Omino Halftone",
    "Halftone dot screening with angle, dot shape and CMYK-style "
    "channel screens.",
    [F("dotSize", "Dot Size (px)", 12, 2, 90),
     A("screenAngle", "Screen Angle", 45),
     E("dotShape", "Dot Shape", ["Round", "Square", "Diamond", "Line", "Cross"], 0),
     B("useColor", "CMYK Color", True),
     C("inkColor", "Ink Color", "#14141A"),
     C("paperColor", "Paper Color", "#F7F3E8"),
     F("contrast", "Contrast (%)", 115, 10, 300),
     F("dotGain", "Dot Gain (%)", 18, -50, 100),
     F("amount", "Amount (%)", 96, 0, 100),
     F("channelOffset", "Channel Angle Offset (deg)", 15, 0, 90)],
    [("Newsprint", dict(dotSize=9, useColor=False, screenAngle=45)),
     ("Comic CMYK", dict(dotSize=13, useColor=True, contrast=130)),
     ("Fine Screen", dict(dotSize=5, useColor=True)),
     ("Coarse Poster", dict(dotSize=30, useColor=False, contrast=140)),
     ("Square Dots", dict(dotShape=1, dotSize=16)),
     ("Diamond Dots", dict(dotShape=2, dotSize=16)),
     ("Line Screen", dict(dotShape=3, dotSize=10, screenAngle=0)),
     ("Cross Screen", dict(dotShape=4, dotSize=18)),
     ("Red Ink", dict(useColor=False, inkColor="#C21420")),
     ("Blue Ink", dict(useColor=False, inkColor="#1E4AC8")),
     ("Dot Gain Heavy", dict(dotGain=75, dotSize=14)),
     ("Rotated Screen", dict(screenAngle=18, dotSize=12)),
     ("Subtle Halftone", dict(amount=55, dotSize=8))],
    r"""
float sm_dot(vec2 q_p, float q_size, float q_value, float q_shape) {
    vec2 q_cell = fract(q_p / q_size) - 0.5;
    float q_r = sqrt(clamp(q_value, 0.0, 1.0)) * 0.52;
    int q_s = int(floor(q_shape + 0.5));
    float q_d;
    if (q_s == 1) q_d = max(abs(q_cell.x), abs(q_cell.y));
    else if (q_s == 2) q_d = (abs(q_cell.x) + abs(q_cell.y)) * 0.72;
    else if (q_s == 3) q_d = abs(q_cell.y) * 1.4;
    else if (q_s == 4) q_d = min(abs(q_cell.x), abs(q_cell.y)) * 1.5;
    else q_d = length(q_cell);
    return smoothstep(q_r + 0.06, q_r - 0.06, q_d);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec3 q_col;
    if (useColor > 0.5) {
        vec3 q_cmy = vec3(1.0) - clamp(q_src.rgb * contrast * 0.01, 0.0, 1.0);
        float q_k = min(min(q_cmy.r, q_cmy.g), q_cmy.b);
        vec4 q_cmyk = vec4(q_cmy - q_k, q_k);
        vec3 q_out = vec3(1.0);
        vec3 q_inks[4] = vec3[4](vec3(0.0, 0.75, 0.9), vec3(0.9, 0.05, 0.45),
                                  vec3(0.95, 0.85, 0.05), vec3(0.08));
        for (int q_i = 0; q_i < 4; ++q_i) {
            float q_ang = screenAngle + float(q_i) * channelOffset * 0.0174533;
            vec2 q_p = fx_rot(q_px, q_ang);
            float q_v = clamp(q_cmyk[q_i] * (1.0 + dotGain * 0.01), 0.0, 1.0);
            float q_dot = sm_dot(q_p, dotSize, q_v, dotShape);
            q_out *= mix(vec3(1.0), vec3(1.0) - q_inks[q_i], q_dot);
        }
        q_col = q_out * paperColor.rgb * 1.12;
    } else {
        vec2 q_p = fx_rot(q_px, screenAngle);
        float q_v = clamp((1.0 - fx_luma(q_src.rgb) * contrast * 0.01)
                          * (1.0 + dotGain * 0.01), 0.0, 1.0);
        float q_dot = sm_dot(q_p, dotSize, q_v, dotShape);
        q_col = mix(paperColor.rgb, inkColor.rgb, q_dot);
    }
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=64)

add("omino-kaleidoscope", "Omino Kaleidoscope",
    "Kaleidoscope mirror segments with rotation, zoom and animated "
    "fractal folding.",
    [F("segments", "Segments", 8, 2, 36),
     P("center", "Center", [0.5, 0.5]),
     A("rotation", "Rotation"),
     F("zoom", "Zoom (%)", 100, 10, 600),
     F("offsetX", "Source Offset X (%)", 18, -100, 100),
     F("offsetY", "Source Offset Y (%)", 0, -100, 100),
     F("spinSpeed", "Spin Speed (deg/s)", 0, -180, 180),
     F("amount", "Amount (%)", 100, 0, 100),
     B("mirrorAlternate", "Alternate Mirror", True),
     F("edgeGlow", "Segment Edge Glow (%)", 0, 0, 100),
     C("segmentColor", "Edge Color", "#FFFFFF")],
    [("Classic 8", dict(segments=8, zoom=115)),
     ("Flower 12", dict(segments=12, zoom=140, offsetX=30)),
     ("Triangle Fold", dict(segments=3, zoom=90)),
     ("Mandala 24", dict(segments=24, zoom=170, offsetX=38)),
     ("Spinning", dict(spinSpeed=24, segments=10)),
     ("Slow Spin", dict(spinSpeed=6, segments=8, zoom=125)),
     ("Zoom Deep", dict(zoom=320, segments=9, offsetX=22)),
     ("Zoom Out", dict(zoom=45, segments=7)),
     ("Edge Glow", dict(edgeGlow=80, segments=10)),
     ("No Alternate", dict(mirrorAlternate=False, segments=8)),
     ("Off Center", dict(center=[0.32, 0.4], segments=11)),
     ("Rotated", dict(rotation=38, segments=9)),
     ("Fractal Feel", dict(segments=18, zoom=230, offsetX=44, spinSpeed=10))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_rel = uv - center;
    q_rel.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float q_r = length(q_rel);
    float q_ang = atan(q_rel.y, q_rel.x) - rotation
                - q_t * spinSpeed * 0.0174533;
    float q_seg = 6.2831853 / max(segments, 1.0);
    float q_folded = mod(q_ang, q_seg);
    if (mirrorAlternate > 0.5 && q_folded > q_seg * 0.5)
        q_folded = q_seg - q_folded;
    vec2 q_p = vec2(cos(q_folded), sin(q_folded)) * q_r * (100.0 / max(zoom, 1.0));
    q_p.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_uv = center + q_p + vec2(offsetX, offsetY) * 0.01;
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_edge = smoothstep(0.035, 0.0, min(q_folded, q_seg - q_folded));
    q_c.rgb += segmentColor.rgb * q_edge * edgeGlow * 0.008;
    vec3 q_col = mix(q_src.rgb, q_c.rgb, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, q_c.a * amount * 0.01)));
}
""", margin=128)

add("omino-snake", "Omino Snake",
    "Serpentine slice displacement: the image slithers in animated "
    "horizontal bands like a snake.",
    [F("amplitude", "Amplitude (px)", 42, 0, 500),
     F("wavelength", "Wavelength (px)", 190, 10, 1200),
     F("speed", "Speed (Hz)", 0.9, -8, 8),
     F("bandHeight", "Band Height (px)", 26, 1, 300),
     A("direction", "Direction", 90),
     F("amount", "Amount (%)", 95, 0, 100),
     F("taper", "Taper (%)", 35, 0, 100),
     F("chromaSplit", "Chroma Split (px)", 3, 0, 60),
     B("quantizeBands", "Quantize Bands", True),
     F("secondaryWave", "Secondary Wave (%)", 30, 0, 100)],
    [("Classic Snake", dict(amplitude=60, wavelength=220, speed=1.2)),
     ("Slow Slither", dict(speed=0.35, amplitude=80, wavelength=340)),
     ("Fast Wiggle", dict(speed=3.2, amplitude=28, wavelength=110)),
     ("Fine Bands", dict(bandHeight=7, amplitude=36)),
     ("Chunky Bands", dict(bandHeight=74, amplitude=70)),
     ("Smooth Wave", dict(quantizeBands=False, amplitude=55)),
     ("Vertical Snake", dict(direction=0, amplitude=55)),
     ("Diagonal Snake", dict(direction=45, amplitude=65)),
     ("Extreme Slither", dict(amplitude=190, wavelength=300, speed=1.6)),
     ("Chroma Snake", dict(chromaSplit=16, amplitude=50)),
     ("Tapered Tail", dict(taper=90, amplitude=90)),
     ("Double Wave", dict(secondaryWave=95, amplitude=48)),
     ("Subtle", dict(amplitude=16, speed=0.7, amount=80))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec2 q_px = fx_px(uv);
    vec2 q_dir = fx_dir(direction);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_along = dot(q_px, q_perp);
    float q_band_pos = quantizeBands > 0.5
        ? floor(q_along / max(bandHeight, 0.5)) * bandHeight + bandHeight * 0.5
        : q_along;
    float q_phase = q_band_pos / max(wavelength, 1.0) * 6.28318
                  - q_t * speed * 6.28318;
    float q_taper = mix(1.0, smoothstep(0.0, 0.45, uv.y)
                              * smoothstep(1.0, 0.55, uv.y) * 1.6,
                        taper * 0.01);
    float q_off = sin(q_phase) * amplitude * q_taper
                + sin(q_phase * 2.7 + 1.3) * amplitude
                  * secondaryWave * 0.004 * q_taper;
    vec2 q_uv = uv + fx_uv(q_dir * q_off * amount * 0.01);
    vec2 q_co = fx_uv(q_dir * chromaSplit);
    vec4 q_c = fx_straight(fx_src(q_uv));
    q_c.r = fx_straight(fx_src(q_uv + q_co)).r;
    q_c.b = fx_straight(fx_src(q_uv - q_co)).b;
    return fx_out(q_c);
}
""", margin=256)

add("omino-sphere-map", "Omino Sphere Map",
    "Wrap the layer around a sphere with environment reflection, "
    "rotation and rim light.",
    [P("center", "Center", [0.5, 0.5]),
     F("radius", "Radius (%)", 38, 2, 90),
     A("rotationY", "Rotation Y"),
     A("rotationX", "Rotation X"),
     F("spinSpeed", "Spin Speed (deg/s)", 0, -180, 180),
     F("reflection", "Reflection (%)", 35, 0, 100),
     C("envColor", "Environment Color", "#8AC8FF"),
     F("rimAmount", "Rim Light (%)", 45, 0, 200),
     C("rimColor", "Rim Color", "#FFFFFF"),
     F("shading", "Shading (%)", 55, 0, 100),
     A("lightAngle", "Light Angle", 35),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     B("transparentBg", "Transparent Background", False)],
    [("Globe", dict(radius=42, shading=70, reflection=45)),
     ("Spinning Globe", dict(spinSpeed=36, radius=40)),
     ("Chrome Ball", dict(reflection=95, envColor="#D8E8F5", shading=40)),
     ("Small Orb", dict(radius=18, rimAmount=90)),
     ("Big Sphere", dict(radius=72, shading=65)),
     ("Tilted", dict(rotationX=32, rotationY=48)),
     ("Back Side", dict(rotationY=180)),
     ("Rim Heavy", dict(rimAmount=160, rimColor="#8AC8FF")),
     ("Flat Map Feel", dict(shading=12, reflection=8)),
     ("Golden Orb", dict(envColor="#FFD76A", rimColor="#FFE9B8", reflection=80)),
     ("Transparent BG", dict(transparentBg=True, radius=44)),
     ("Off Center", dict(center=[0.34, 0.42], radius=36)),
     ("Fast Spin", dict(spinSpeed=120, radius=38))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_rel = uv - center;
    q_rel.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float q_r = radius * 0.01 * 1.35;
    float q_d = length(q_rel) / max(q_r, 0.01);
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    float q_a = transparentBg > 0.5 ? 0.0 : q_src.a;
    if (q_d < 1.0) {
        float q_z = sqrt(max(1.0 - q_d * q_d, 0.0));
        vec3 q_n = normalize(vec3(q_rel / max(q_r, 0.01), q_z));
        float q_ry = rotationY + q_t * spinSpeed * 0.0174533;
        float q_lon = atan(q_n.x, q_n.z) + q_ry;
        float q_lat = asin(clamp(q_n.y, -1.0, 1.0)) + rotationX * 0.6;
        vec2 q_uv = vec2(fract(q_lon / 6.28318 + 0.5),
                         clamp(0.5 - q_lat / 3.14159, 0.0, 1.0));
        vec4 q_tex = fx_straight(fx_src(q_uv));
        vec3 q_light = normalize(vec3(fx_dir(lightAngle), 0.75));
        float q_diff = clamp(dot(q_n, q_light), 0.0, 1.0);
        float q_shade = mix(1.0, 0.32 + q_diff * 0.95, shading * 0.01);
        vec3 q_refl = envColor.rgb * pow(1.0 - q_z, 1.6);
        vec3 q_sphere = q_tex.rgb * q_shade
                      + q_refl * reflection * 0.01
                      + rimColor.rgb * pow(1.0 - q_z, 3.0) * rimAmount * 0.008;
        float q_edge = smoothstep(1.0, 0.97, q_d);
        q_col = mix(q_col, q_sphere, q_edge);
        q_a = max(q_a, q_edge * max(q_tex.a, 0.85));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=128)

add("omino-squares", "Omino Squares",
    "Mosaic of squares sampled from the layer, each rotated, scaled "
    "and offset by its color.",
    [F("squareSize", "Square Size (px)", 42, 4, 300),
     F("gap", "Gap (px)", 3, 0, 60),
     C("gapColor", "Gap Color", "#101014"),
     F("rotationAmount", "Rotation by Color (deg)", 38, 0, 360),
     F("scaleAmount", "Scale by Brightness (%)", 45, 0, 100),
     F("offsetAmount", "Offset Amount (px)", 10, 0, 160),
     E("sampleMode", "Sample Mode", ["Average", "Center", "Corner"], 0),
     F("amount", "Amount (%)", 96, 0, 100),
     F("animationSpeed", "Animation Speed (Hz)", 0, -4, 4),
     F("bevelAmount", "Bevel (%)", 35, 0, 100)],
    [("Classic Squares", dict(squareSize=46, rotationAmount=45)),
     ("Fine Mosaic", dict(squareSize=16, gap=1.5)),
     ("Big Tiles", dict(squareSize=110, gap=6)),
     ("No Rotation", dict(rotationAmount=0, squareSize=48)),
     ("Full Spin", dict(rotationAmount=340, squareSize=54)),
     ("Scale Mosaic", dict(scaleAmount=95, squareSize=52)),
     ("Offset Chaos", dict(offsetAmount=52, squareSize=48)),
     ("Animated Squares", dict(animationSpeed=0.8, rotationAmount=90)),
     ("Bevel Tiles", dict(bevelAmount=95, squareSize=64, gap=5)),
     ("White Gaps", dict(gapColor="#F4F1E8", gap=6, squareSize=50)),
     ("No Gaps", dict(gap=0, squareSize=44)),
     ("Center Sample", dict(sampleMode=1, squareSize=50)),
     ("Subtle Squares", dict(amount=55, squareSize=72))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cell = floor(q_px / squareSize);
    vec3 q_col = gapColor.rgb; float q_alpha = 1.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_home = (q_c + 0.5) * squareSize;
            vec4 q_at;
            int q_sm = int(floor(sampleMode + 0.5));
            if (q_sm == 1) q_at = fx_straight(fx_src(fx_uv(q_home)));
            else if (q_sm == 2) q_at = fx_straight(fx_src(fx_uv(q_c * squareSize)));
            else q_at = fx_straight(fx_blur_src(fx_uv(q_home), squareSize * 0.32, 12));
            float q_l = fx_luma(q_at.rgb);
            vec2 q_h = fx_hash2(q_c + seed);
            vec2 q_center = q_home + (q_h - 0.5) * 2.0 * offsetAmount * q_l;
            float q_rot = (q_l - 0.5) * rotationAmount * 0.0174533
                        + q_t * animationSpeed * 6.28 * (q_h.x - 0.5);
            vec2 q_rel = fx_rot(q_px - q_center, -q_rot);
            float q_half = squareSize * 0.5
                         * mix(1.0, 0.35 + q_l * 0.85, scaleAmount * 0.01)
                         - gap * 0.5;
            float q_box = max(abs(q_rel.x), abs(q_rel.y));
            float q_mask = smoothstep(q_half, q_half - 1.6, q_box);
            if (q_mask < 0.01) continue;
            vec3 q_tile = q_at.rgb;
            float q_bevel = smoothstep(q_half, q_half * 0.55, q_box);
            q_tile *= 0.72 + q_bevel * bevelAmount * 0.005;
            q_tile += (q_rel.x - q_rel.y) / max(squareSize, 1.0)
                    * bevelAmount * 0.0022;
            q_col = mix(q_col, q_tile, q_mask * max(q_at.a, 0.25));
            q_alpha = max(q_alpha, q_mask);
        }
    }
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, q_alpha * amount * 0.01)));
}
""", margin=192)

add("omino-color-extract", "Omino Color Extract",
    "Extract a palette from the layer and remap colors to the nearest "
    "swatch, posterizing by hue families.",
    [F("paletteSize", "Palette Size", 8, 2, 32),
     F("amount", "Amount (%)", 92, 0, 100),
     F("hueBands", "Hue Bands", 8, 2, 36),
     F("satLevels", "Saturation Levels", 4, 1, 16),
     F("valueLevels", "Value Levels", 5, 1, 16),
     F("ditherAmount", "Dither (%)", 22, 0, 100),
     F("ditherSize", "Dither Size (px)", 2, 0.5, 16),
     F("saturationBoost", "Saturation Boost (%)", 118, 0, 300),
     B("showPalette", "Show Palette Strip", False),
     F("paletteHeight", "Palette Height (%)", 9, 2, 40)],
    [("8 Color Palette", dict(paletteSize=8, hueBands=8)),
     ("4 Color Poster", dict(paletteSize=4, hueBands=4, valueLevels=3)),
     ("16 Colors", dict(paletteSize=16, hueBands=16, satLevels=6)),
     ("Palette Strip", dict(showPalette=True, paletteSize=10)),
     ("Dithered Palette", dict(ditherAmount=80, paletteSize=6)),
     ("Vivid Extract", dict(saturationBoost=185, paletteSize=9)),
     ("Muted Palette", dict(saturationBoost=68, paletteSize=8)),
     ("Hue Only", dict(satLevels=1, valueLevels=8, hueBands=12)),
     ("Value Only", dict(hueBands=2, valueLevels=7, saturationBoost=40)),
     ("Fine Bands", dict(hueBands=28, satLevels=10, valueLevels=10, paletteSize=24)),
     ("Coarse Bands", dict(hueBands=5, satLevels=2, valueLevels=3)),
     ("Big Dither", dict(ditherAmount=95, ditherSize=5, paletteSize=5)),
     ("Subtle Extract", dict(amount=52, paletteSize=12))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    float q_dither = (fx_hash(floor(fx_px(uv) / max(ditherSize, 0.3)) + seed) - 0.5)
                   * ditherAmount * 0.004;
    vec3 q_hsv = fx_rgb2hsv(max(q_src.rgb, vec3(0.0)));
    float q_hue = floor((q_hsv.x + q_dither) * hueBands + 0.5) / max(hueBands, 1.0);
    float q_sat = floor(q_hsv.y * satLevels + 0.5) / max(satLevels, 1.0);
    float q_val = floor((q_hsv.z + q_dither * 0.6) * valueLevels + 0.5)
                / max(valueLevels, 1.0);
    q_sat = clamp(q_sat * saturationBoost * 0.01, 0.0, 1.0);
    vec3 q_col = fx_hsv2rgb(vec3(fract(q_hue), q_sat, clamp(q_val, 0.0, 1.0)));
    float q_limit = clamp(paletteSize / 16.0, 0.2, 1.6);
    q_col = mix(q_col, floor(q_col * paletteSize + 0.5) / max(paletteSize - 1.0, 1.0),
                clamp(q_limit - 0.35, 0.0, 0.8));
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    if (showPalette > 0.5 && uv.y > 1.0 - paletteHeight * 0.01) {
        float q_idx = floor(uv.x * paletteSize);
        vec3 q_swatch = fx_hsv2rgb(vec3(q_idx / max(paletteSize, 1.0),
                                        0.72, 0.88));
        vec2 q_sample_uv = vec2((q_idx + 0.5) / max(paletteSize, 1.0), 0.5);
        vec4 q_sample = fx_straight(fx_blur_src(q_sample_uv, 60.0, 20));
        q_col = mix(q_swatch, q_sample.rgb, 0.72);
        return fx_out(vec4(q_col, 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=64)

add("omino-glass", "Omino Glass",
    "Layer rendered as glass: bevel height map, refraction, spectral "
    "chromatic aberration and glossy contour.",
    [F("bevel", "Bevel", 0.55, 0, 2),
     F("refraction", "Refraction (px)", 26, -200, 200),
     F("chromaAmount", "Chromatic Aberration (px)", 9, 0, 80),
     A("lightAngle", "Light Angle", 35),
     F("roughness", "Roughness (%)", 28, 0, 100),
     F("highlight", "Highlight (%)", 70, 0, 200),
     C("glassTint", "Glass Tint", "#D8F0F5"),
     F("tintAmount", "Tint Amount (%)", 30, 0, 100),
     B("useLumaHeight", "Luma as Height", True),
     F("heightScale", "Height Scale (%)", 65, 0, 200),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("edgeGlow", "Edge Glow (%)", 40, 0, 100)],
    [("Clear Glass", dict(refraction=34, bevel=0.7, highlight=95)),
     ("Frosted Glass", dict(roughness=88, refraction=20, highlight=45)),
     ("Prism Edge", dict(chromaAmount=34, refraction=48, edgeGlow=85)),
     ("Blue Glass", dict(glassTint="#8AC8FF", tintAmount=75)),
     ("Green Glass", dict(glassTint="#8AE8B8", tintAmount=70)),
     ("Amber Glass", dict(glassTint="#FFC46A", tintAmount=78)),
     ("Deep Bevel", dict(bevel=1.8, refraction=60, heightScale=120)),
     ("Flat Glass", dict(bevel=0.12, refraction=12)),
     ("Alpha Height", dict(useLumaHeight=False, bevel=1.1, refraction=44)),
     ("Negative Refraction", dict(refraction=-52, chromaAmount=18)),
     ("Glossy Contour", dict(highlight=160, edgeGlow=95, roughness=12)),
     ("Subtle Glass", dict(refraction=13, tintAmount=16)),
     ("Spectral", dict(chromaAmount=58, refraction=72, highlight=120))],
    r"""
float sm_height(vec2 q_uv) {
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_h = useLumaHeight > 0.5 ? fx_luma(q_c.rgb) * q_c.a : q_c.a;
    return q_h * heightScale * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    float q_step = mix(2.0, 14.0, bevel * 0.5);
    vec2 q_o = fx_uv(vec2(q_step));
    float q_dx = sm_height(uv + vec2(q_o.x, 0.0)) - sm_height(uv - vec2(q_o.x, 0.0));
    float q_dy = sm_height(uv + vec2(0.0, q_o.y)) - sm_height(uv - vec2(0.0, q_o.y));
    vec2 q_grad = vec2(q_dx, q_dy) * (1.0 + bevel * 2.2);
    vec2 q_refr = q_grad * refraction;
    vec2 q_chroma = q_grad * chromaAmount;
    vec4 q_blur_c = fx_straight(fx_blur_src(uv + fx_uv(q_refr),
                                            roughness * 0.14, 20));
    vec3 q_col;
    q_col.r = fx_straight(fx_src(uv + fx_uv(q_refr + q_chroma))).r;
    q_col.g = q_blur_c.g;
    q_col.b = fx_straight(fx_src(uv + fx_uv(q_refr - q_chroma))).b;
    q_col = mix(q_col, q_blur_c.rgb, roughness * 0.005);
    vec3 q_n = normalize(vec3(-q_grad * 2.4, 1.0));
    vec3 q_light = normalize(vec3(fx_dir(lightAngle), 0.8));
    float q_spec = pow(clamp(dot(q_n, q_light), 0.0, 1.0),
                       mix(90.0, 9.0, roughness * 0.01));
    float q_fresnel = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 2.4);
    q_col = mix(q_col, q_col * glassTint.rgb * 1.65, tintAmount * 0.01);
    q_col += vec3(1.0) * q_spec * highlight * 0.009;
    q_col += glassTint.rgb * q_fresnel * edgeGlow * 0.008;
    q_col = mix(q_src.rgb * (sourceBlend * 0.01), q_col,
                clamp(q_src.a + q_fresnel * 0.6, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_fresnel, 0.0, 1.0))));
}
""", margin=192)

if __name__ == "__main__":
    write_plugins(PLUGINS)
