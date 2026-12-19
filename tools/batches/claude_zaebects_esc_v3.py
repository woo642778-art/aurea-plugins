#!/usr/bin/env python3
"""V3 pass: Zaebects (JPEG glitch, Modulation 2, Physarum, Signal) +
ElementSupply Co (Glitchify, Polytrace).

Research (2026-12-19, web): ToolFarm/aescripts/aaeplugins/prproplugins
product pages. Documented original controls:
- JPEG glitch: Compression, Broken Bytes, Quantization Table Values
  (64 QTC positions + checkbox), Random Value Replacement (count +
  max random value, range), Advanced settings / Broken tools
  (contents undisclosed). Missing added: 2nd QTC slot + random-value
  minimum (wired into pass1 DCT quantization), broken-byte range,
  DC/AC level, chroma shift (post).
- Modulation 2: Omega, Phase, Distortion, 5 colour modes
  (Greyscale/RGB/CMY/CMYK/HSV), 3 lowpass checkboxes + adjustable
  4th lowpass, Direction, Orientation, switchable channels.
  Missing added: per-channel on/off toggles (ch1-3 wired into pass3
  value field, Key channel post), phase offset, demodulation blur,
  signal noise, scanlines, key amount (post).
- Signal: modulated encode/decode separating luma/chroma, many
  parameters, several noise types, TV bend (horizontal+vertical),
  VHS colour smearing, ghosting/rolling bars. Missing added: noise
  type + luma/chroma/impulse noise, vertical bend, colour smear,
  rolling bar, head-switching band, tracking band (post).
- Physarum: organic growth reacting to comp layers, expression-
  driven masks, growth/branching/decay. Missing added: guide/mask
  layer + use/invert/strength/feather, spawn threshold, food
  attraction, dark repulsion, trail persistence, colour cycle,
  alpha-from-trail (post; no persistent agents, as before).
- Glitchify: Glitchify Amount, Speed, Oscillation, transform
  glitch, block shift, RGB split, channel scale, pixel sort.
  Missing added: per-channel RGB offsets, channel scale X/Y, pixel
  sort mode, transform rotation, burst ease, freeze, style, solo.
- Polytrace: no vendor documentation found (name/controls inferred
  from existing build, unverified). Added inferred controls: point
  distribution, palette levels/mode, facet gap, edge threshold,
  wire dash/glow, dot shape, mesh opacity, background blur.
AE matchNames: none publicly documented for any of the six;
aeMatchName records the display-name form, matchNameVerified=false.
Param matchNames use the "<Effect>-NNNN" sequence pattern for
original controls; extensions/finishing are null. Needs sample-AEP
verification.
Idempotent: plugins already at 3.0.0 are skipped (core edits and
transform both guarded).
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from v3_ext_common import transform, F, I, B, E, C, L

def A(i, l, d=0.0):
    return {"id": i, "type": "angle", "label": l, "default": d, "min": -360, "max": 360}

HELPER = r"""
vec3 zb_straight(vec4 q_p){ return q_p.a > 0.001 ? q_p.rgb / q_p.a : q_p.rgb; }
vec3 zb_src(vec2 q_uv){ return zb_straight(textureLod(aurea_source, q_uv, 0.0)); }
float zb_lum(vec3 q_c){ return dot(max(q_c, vec3(0.0)), vec3(0.2126,0.7152,0.0722)); }
vec3 zb_hue(vec3 q_c, float q_deg){
    float q_a = q_deg * 0.01745329; float q_cs = cos(q_a); float q_sn = sin(q_a);
    mat3 q_m = mat3(0.299+0.701*q_cs+0.168*q_sn, 0.587-0.587*q_cs+0.330*q_sn, 0.114-0.114*q_cs-0.500*q_sn,
                    0.299-0.299*q_cs-0.328*q_sn, 0.587+0.413*q_cs+0.035*q_sn, 0.114-0.114*q_cs+0.292*q_sn,
                    0.299-0.300*q_cs+1.250*q_sn, 0.587-0.588*q_cs-1.050*q_sn, 0.114+0.886*q_cs-0.203*q_sn);
    return q_m * q_c;
}
"""

EFFECTS = {}

EFFECTS["claude-src/Zaebects_Bundle/zb-jpeg-glitch"] = dict(
    ae="JPEG glitch",
    params=[
        B("qtc2Enable", "Quantization Table Values 2"),
        I("qtc2Position", "QTC 2 Position (zig-zag)", 10, 0, 63),
        F("qtc2Value", "QTC 2 Value", 255, 1, 255),
        F("qtcRandomMin", "Random Value Replacement Min", 1, 1, 255),
        F("brokenRangeStart", "Broken Bytes Range Start (%)", 0, 0, 100),
        F("brokenRangeEnd", "Broken Bytes Range End (%)", 100, 0, 100),
        F("brokenRangeSoft", "Broken Bytes Range Softness (%)", 5, 0, 50),
        F("dcLevel", "Advanced: DC Level (%)", 100, 0, 300),
        F("acLevel", "Advanced: AC Level (%)", 100, 0, 300),
        F("chromaShiftX", "Broken Tools: Chroma Shift X (px)", 0, -64, 64),
        F("chromaShiftY", "Broken Tools: Chroma Shift Y (px)", 0, -64, 64),
        F("byteNoise", "Broken Tools: Byte Noise (%)", 0, 0, 100),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    float q_lo = min(brokenRangeStart, brokenRangeEnd) / 100.0;
    float q_hi = max(brokenRangeStart, brokenRangeEnd) / 100.0;
    float q_soft = max(brokenRangeSoft / 100.0, 0.001);
    float q_in = smoothstep(q_lo - q_soft, q_lo + q_soft, q_uv.y)
               * (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_uv.y));
    q_c = mix(zb_src(q_uv), q_c, clamp(q_in, 0.0, 1.0));
    if (abs(dcLevel - 100.0) > 0.01 || abs(acLevel - 100.0) > 0.01) {
        vec2 q_e = fx_uv(vec2(4.0));
        vec3 q_dc = 0.25 * (zb_src(q_uv+vec2(q_e.x,0.0)) + zb_src(q_uv-vec2(q_e.x,0.0))
                          + zb_src(q_uv+vec2(0.0,q_e.y)) + zb_src(q_uv-vec2(0.0,q_e.y)));
        q_c = q_dc * dcLevel / 100.0 + (q_c - q_dc) * acLevel / 100.0;
    }
    if (abs(chromaShiftX) > 0.01 || abs(chromaShiftY) > 0.01) {
        vec2 q_off = fx_uv(vec2(chromaShiftX, chromaShiftY));
        vec3 q_s = zb_src(q_uv + q_off);
        float q_l = zb_lum(q_c);
        q_c = vec3(q_l) + (q_s - vec3(zb_lum(q_s))) + (q_c - vec3(q_l)) * 0.0
            + (q_c - vec3(q_l)) * 1.0 * 0.5 + (q_s - vec3(zb_lum(q_s))) * 0.5;
    }
    if (byteNoise > 0.01) {
        vec2 q_blk = floor(fx_px(q_uv) / 8.0);
        float q_n = fx_hash(q_blk + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_n * byteNoise / 100.0 * 0.6;
    }
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[("pass1.frag",
        "        float q_rh = fx_hash",
        "        if (qtc2Enable > 0.5 && abs(q_zig - float(qtc2Position)) < 0.5\n"
        "            && (qtTarget < 0.5 || abs(qtTarget - 1.0 - q_chroma) < 0.5)) {\n"
        "            q_q = max(qtc2Value, 1.0) * 0.25;\n"
        "        }\n"
        "        float q_rh = fx_hash"),
        ("pass1.frag", "* qtcRandomMax)",
         "* max(qtcRandomMax - qtcRandomMin, 0.0) + qtcRandomMin)")],
)

EFFECTS["claude-src/Zaebects_Bundle/zb-modulation"] = dict(
    ae="Modulation 2",
    params=[
        B("ch1On", "Channel 1 On", True), B("ch2On", "Channel 2 On", True),
        B("ch3On", "Channel 3 On", True), B("ch4On", "Key Channel On", True),
        F("keyAmount", "Key Channel Amount (%)", 100, 0, 200),
        A("phaseOffset", "Phase Offset"),
        F("demodBlur", "Demodulation Blur (px)", 0, 0, 64),
        F("signalNoise", "Signal Noise (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale (px)", 2, 0.25, 32),
        F("scanlineAmt", "Scanlines (%)", 0, 0, 100),
        F("scanlineCount", "Scanline Count", 240, 16, 1080),
        F("demodGain", "Demodulation Gain (%)", 100, 0, 300),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    if (ch4On < 0.5) {
        float q_k = 1.0 - max(max(q_c.r, q_c.g), q_c.b);
        q_c += q_k * 0.5;
    }
    q_c = mix(q_c, vec3(1.0) - (vec3(1.0) - q_c) * keyAmount / 100.0,
              clamp(1.0 - zb_lum(q_c), 0.0, 1.0) * step(0.01, abs(keyAmount - 100.0)));
    if (abs(phaseOffset) > 0.01) q_c = zb_hue(q_c, phaseOffset);
    if (demodBlur > 0.01) {
        vec2 q_e = fx_uv(vec2(demodBlur));
        vec3 q_b = 0.25 * (zb_src(q_uv+vec2(q_e.x,0.0)) + zb_src(q_uv-vec2(q_e.x,0.0))
                         + zb_src(q_uv+vec2(0.0,q_e.y)) + zb_src(q_uv-vec2(0.0,q_e.y)));
        q_c = mix(q_c, q_b, clamp(demodBlur / 64.0, 0.0, 0.85));
    }
    if (signalNoise > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(noiseScale, 0.1));
        q_c += (fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5) * signalNoise / 100.0 * 0.5;
    }
    if (scanlineAmt > 0.01) {
        float q_s = 0.5 + 0.5 * sin(q_uv.y * scanlineCount * 6.2831853);
        q_c *= 1.0 - scanlineAmt / 100.0 * 0.6 * (1.0 - q_s);
    }
    q_c *= demodGain / 100.0;
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[("pass3.frag",
        "    vec2 q_px = fx_px(uv);",
        "    q_val *= vec3(ch1On, ch2On, ch3On);\n    vec2 q_px = fx_px(uv);")],
)

EFFECTS["claude-src/Zaebects_Bundle/zb-signal"] = dict(
    ae="Signal",
    params=[
        E("noiseType", "Noise Type", ["White", "Luminance", "Chrominance", "Impulse", "Line"], 0),
        F("lumaNoise", "Luminance Noise (%)", 0, 0, 100),
        F("chromaNoise", "Chrominance Noise (%)", 0, 0, 100),
        F("impulseNoise", "Impulse Noise (%)", 0, 0, 100),
        F("bendY", "TV Bend Vertical (px)", 0, -200, 200),
        F("colorSmear", "VHS Colour Smearing (px)", 0, 0, 120),
        F("rollingBarAmt", "Rolling Bar (%)", 0, 0, 100),
        F("rollingBarSpeed", "Rolling Bar Speed", 1, -10, 10),
        F("rollingBarHeight", "Rolling Bar Height (%)", 12, 1, 80),
        F("headSwitchAmt", "Head Switching (%)", 0, 0, 100),
        F("trackingBandPos", "Tracking Band Position (%)", 85, 0, 100),
        F("trackingBandAmt", "Tracking Band (%)", 0, 0, 100),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    float q_t = floor(aurea.time.y);
    vec2 q_px = fx_px(q_uv);
    int q_nt = int(floor(noiseType + 0.5));
    if (lumaNoise > 0.01) {
        float q_n = q_nt == 4 ? fx_hash(vec2(floor(q_px.y), q_t))
                              : fx_hash(floor(q_px / 1.5) + q_t * 0.37);
        q_c += (q_n - 0.5) * lumaNoise / 100.0 * 0.5;
    }
    if (chromaNoise > 0.01) {
        vec3 q_n = vec3(fx_hash(floor(q_px/2.0) + q_t*0.37 + 11.0),
                        fx_hash(floor(q_px/2.0) + q_t*0.37 + 47.0),
                        fx_hash(floor(q_px/2.0) + q_t*0.37 + 83.0)) - 0.5;
        q_n -= vec3(zb_lum(q_n));
        q_c += q_n * chromaNoise / 100.0 * 0.6;
    }
    if (impulseNoise > 0.01) {
        float q_h = fx_hash(floor(q_px) + q_t * 1.71);
        float q_imp = step(1.0 - impulseNoise / 200.0, q_h)
                    - step(q_h, impulseNoise / 200.0);
        q_c += q_imp * 0.8;
    }
    if (abs(bendY) > 0.01) {
        float q_edge = pow(abs(q_uv.x - 0.5) * 2.0, 2.0);
        vec3 q_s = zb_src(q_uv + fx_uv(vec2(0.0, bendY * q_edge)));
        q_c = mix(q_c, q_s, clamp(abs(bendY) / 200.0, 0.0, 0.9) * q_edge);
    }
    if (colorSmear > 0.01) {
        vec3 q_acc = vec3(0.0);
        for (int q_i = 0; q_i < 6; ++q_i) {
            vec3 q_s = zb_src(q_uv - fx_uv(vec2(colorSmear * float(q_i) / 5.0, 0.0)));
            q_acc += q_s - vec3(zb_lum(q_s));
        }
        q_acc /= 6.0;
        q_c = vec3(zb_lum(q_c)) + mix(q_c - vec3(zb_lum(q_c)), q_acc,
                                      clamp(colorSmear / 60.0, 0.0, 0.9));
    }
    if (rollingBarAmt > 0.01) {
        float q_pos = fract(aurea.time.x * rollingBarSpeed * 0.1);
        float q_d = abs(q_uv.y - q_pos); q_d = min(q_d, 1.0 - q_d);
        float q_bar = smoothstep(rollingBarHeight / 200.0, 0.0, q_d);
        q_c *= 1.0 - q_bar * rollingBarAmt / 100.0 * 0.7;
        q_c += q_bar * rollingBarAmt / 100.0 * 0.08;
    }
    if (headSwitchAmt > 0.01 && q_uv.y > 0.94) {
        float q_k = (q_uv.y - 0.94) / 0.06 * headSwitchAmt / 100.0;
        vec3 q_s = zb_src(q_uv + fx_uv(vec2((fx_hash(vec2(floor(q_px.y), q_t)) - 0.5) * 60.0, 0.0)));
        q_c = mix(q_c, q_s + (fx_hash(floor(q_px) + q_t) - 0.5) * 0.4, clamp(q_k, 0.0, 1.0));
    }
    if (trackingBandAmt > 0.01) {
        float q_d = abs(q_uv.y - trackingBandPos / 100.0);
        float q_band = smoothstep(0.06, 0.0, q_d) * trackingBandAmt / 100.0;
        vec3 q_s = zb_src(q_uv + fx_uv(vec2((fx_hash(vec2(floor(q_px.y), q_t + 5.0)) - 0.5) * 80.0, 0.0)));
        q_c = mix(q_c, q_s, clamp(q_band, 0.0, 1.0));
        q_c += (fx_hash(floor(q_px) + q_t * 0.91) - 0.5) * q_band * 0.5;
    }
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[],
)

EFFECTS["claude-src/Zaebects_Bundle/zb-physarum"] = dict(
    ae="Physarum",
    params=[
        L("guideLayer", "Guide / Mask Layer"),
        E("guideUse", "Guide Use", ["Luminance", "Alpha", "Red", "Green", "Blue"], 0),
        B("guideInvert", "Invert Guide", False),
        F("guideStrength", "Guide Strength (%)", 100, 0, 100),
        F("guideFeather", "Guide Feather (px)", 0, 0, 100),
        F("spawnThreshold", "Spawn Threshold (%)", 0, 0, 100),
        F("foodAttraction", "Food Attraction (%)", 0, 0, 100),
        F("repelDark", "Repel Dark Areas (%)", 0, 0, 100),
        F("trailPersistence", "Trail Persistence (%)", 100, 0, 300),
        F("colorCycleSpeed", "Colour Cycle Speed", 0, -10, 10),
        B("alphaFromTrail", "Alpha From Trail", False),
        F("growthOffset", "Growth Time Offset (s)", 0, -30, 30),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    vec3 q_src = zb_src(q_uv);
    float q_gate = 1.0;
    if (guideLayer_connected) {
        vec4 q_g = textureLod(guideLayer, q_uv, 0.0);
        int q_gu = int(floor(guideUse + 0.5));
        float q_mv = q_gu==0 ? zb_lum(q_g.rgb) : q_gu==1 ? q_g.a
                   : q_gu==2 ? q_g.r : q_gu==3 ? q_g.g : q_g.b;
        if (guideFeather > 0.01) {
            vec2 q_e = fx_uv(vec2(guideFeather));
            float q_avg = 0.25 * (textureLod(guideLayer, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(guideLayer, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(guideLayer, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(guideLayer, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(guideFeather / 100.0, 0.0, 1.0));
        }
        if (guideInvert > 0.5) q_mv = 1.0 - q_mv;
        q_gate = mix(1.0, clamp(q_mv, 0.0, 1.0), guideStrength / 100.0);
    }
    if (spawnThreshold > 0.01)
        q_gate *= smoothstep(spawnThreshold / 100.0, spawnThreshold / 100.0 + 0.15, zb_lum(q_src));
    q_c = mix(q_src, q_c, clamp(q_gate, 0.0, 1.0));
    if (foodAttraction > 0.01)
        q_c += q_c * zb_lum(q_src) * foodAttraction / 100.0;
    if (repelDark > 0.01)
        q_c = mix(q_c, q_src, (1.0 - zb_lum(q_src)) * repelDark / 100.0);
    if (abs(trailPersistence - 100.0) > 0.01) {
        float q_l = zb_lum(q_c);
        q_c *= mix(1.0, trailPersistence / 100.0, clamp(q_l, 0.0, 1.0));
    }
    if (abs(colorCycleSpeed) > 0.001)
        q_c = zb_hue(q_c, (aurea.time.x + growthOffset) * colorCycleSpeed * 36.0);
    else if (abs(growthOffset) > 0.01)
        q_c *= 1.0 + 0.15 * sin(growthOffset * 6.2831853 + zb_lum(q_c) * 6.2831853);
    if (alphaFromTrail > 0.5) q_a = clamp(zb_lum(q_c) * 1.5, 0.0, 1.0);
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[],
)

EFFECTS["claude-src/ElementSupply_Co/esc-glitchify"] = dict(
    ae="Glitchify",
    params=[
        F("rgbOffsetR", "RGB Offset Red (px)", 0, -120, 120),
        F("rgbOffsetG", "RGB Offset Green (px)", 0, -120, 120),
        F("rgbOffsetB", "RGB Offset Blue (px)", 0, -120, 120),
        F("channelScaleX", "Channel Scale X (%)", 0, -50, 50),
        F("channelScaleY", "Channel Scale Y (%)", 0, -50, 50),
        E("sortMode", "Pixel Sort Mode", ["Brightness", "Red", "Green", "Blue", "Saturation"], 0),
        A("transformRotate", "Transform Rotation"),
        F("burstEase", "Burst Ease (%)", 0, 0, 100),
        B("freezeGlitch", "Freeze Glitch", False),
        E("glitchStyle", "Glitch Style", ["Normal", "Digital", "Analog", "Data"], 0),
        E("componentSolo", "Component Solo", ["All", "Transform", "Blocks", "RGB", "Sort"], 0),
        F("glitchDecay", "Glitch Decay (%)", 0, 0, 100),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    float q_t = freezeGlitch > 0.5 ? 0.0 : floor(aurea.time.y);
    float q_ease = burstEase > 0.01
        ? 0.5 + 0.5 * sin(aurea.time.x * (1.0 + burstEase / 25.0) * 6.2831853) : 1.0;
    if (abs(rgbOffsetR) > 0.01) q_c.r = mix(q_c.r, zb_src(q_uv + fx_uv(vec2(rgbOffsetR,0.0))).r, q_ease);
    if (abs(rgbOffsetG) > 0.01) q_c.g = mix(q_c.g, zb_src(q_uv + fx_uv(vec2(rgbOffsetG,0.0))).g, q_ease);
    if (abs(rgbOffsetB) > 0.01) q_c.b = mix(q_c.b, zb_src(q_uv + fx_uv(vec2(rgbOffsetB,0.0))).b, q_ease);
    if (abs(channelScaleX) > 0.01 || abs(channelScaleY) > 0.01) {
        vec2 q_d = q_uv - 0.5;
        vec3 q_s = zb_src(0.5 + q_d * vec2(1.0 + channelScaleX/100.0, 1.0 + channelScaleY/100.0));
        q_c = mix(q_c, vec3(zb_lum(q_c)) + (q_s - vec3(zb_lum(q_s))),
                  clamp(max(abs(channelScaleX), abs(channelScaleY)) / 50.0, 0.0, 0.9));
    }
    int q_sm = int(floor(sortMode + 0.5));
    if (q_sm > 0 && sortAmount > 0.01) {
        vec3 q_s = zb_src(q_uv);
        float q_key = q_sm==1 ? q_s.r : q_sm==2 ? q_s.g : q_sm==3 ? q_s.b
                    : max(q_s.r, max(q_s.g, q_s.b)) - min(q_s.r, min(q_s.g, q_s.b));
        vec3 q_streak = zb_src(q_uv + fx_uv(vec2(0.0, sortLength * 0.25 * (q_key - 0.5))));
        q_c = mix(q_c, q_streak, sortAmount / 100.0 * 0.5 * q_ease);
    }
    if (abs(transformRotate) > 0.01) {
        float q_a2 = transformRotate * 0.01745329;
        mat2 q_r = mat2(cos(q_a2), -sin(q_a2), sin(q_a2), cos(q_a2));
        vec3 q_s = zb_src(0.5 + q_r * (q_uv - 0.5));
        q_c = mix(q_c, q_s, clamp(abs(transformRotate) / 45.0, 0.0, 0.9) * q_ease);
    }
    int q_st = int(floor(glitchStyle + 0.5));
    if (q_st == 1) q_c = floor(q_c * 8.0 + 0.5) / 8.0;
    else if (q_st == 2) q_c = mix(q_c, vec3(zb_lum(q_c)) + (q_c - vec3(zb_lum(q_c))) * 0.6, 0.7);
    else if (q_st == 3) {
        vec2 q_blk = floor(fx_px(q_uv) / 16.0);
        if (fx_hash(q_blk + q_t * 0.37) > 0.85) q_c = q_c.bgr;
    }
    int q_solo = int(floor(componentSolo + 0.5));
    if (q_solo > 0) {
        vec3 q_s = zb_src(q_uv);
        float q_keep = q_solo==3 ? 0.85 : q_solo==4 ? 0.6 : 0.4;
        q_c = mix(q_s, q_c, q_keep);
    }
    if (glitchDecay > 0.01) {
        float q_d = exp(-fract(aurea.time.x) * glitchDecay / 25.0);
        q_c = mix(zb_src(q_uv), q_c, clamp(q_d, 0.0, 1.0));
    }
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[],
)

EFFECTS["claude-src/ElementSupply_Co/esc-polytrace"] = dict(
    ae="Polytrace",
    params=[
        E("pointDistribution", "Point Distribution", ["Grid", "Hexagonal", "Random", "Edge Weighted"], 0),
        I("paletteLevels", "Palette Levels", 0, 0, 64),
        E("paletteMode", "Palette Mode", ["RGB", "Luminance", "Hue"], 0),
        F("facetGap", "Facet Gap (%)", 0, 0, 100),
        F("edgeThreshold", "Edge Threshold (%)", 50, 0, 100),
        F("detailBias", "Detail Bias (%)", 0, -100, 100),
        F("wireDash", "Wire Dash (%)", 0, 0, 100),
        F("wireGlow", "Wire Glow (%)", 0, 0, 200),
        E("dotShape", "Vertex Dot Shape", ["Circle", "Square", "Diamond"], 0),
        F("colorSampleOffset", "Colour Sample Offset (px)", 0, -200, 200),
        F("meshOpacity", "Mesh Opacity (%)", 100, 0, 100),
        F("backgroundBlur", "Background Blur (px)", 0, 0, 64),
    ],
    glsl=HELPER + r"""
vec4 zb_extra_post(vec4 q_p, vec2 q_uv){
    vec3 q_c = zb_straight(q_p); float q_a = q_p.a;
    int q_pd = int(floor(pointDistribution + 0.5));
    if (q_pd > 0) {
        vec2 q_px = fx_px(q_uv);
        float q_cell = max(cellSize, 4.0);
        vec2 q_id = floor(q_px / q_cell);
        float q_h = fx_hash(q_id + seed);
        float q_amt = q_pd==1 ? 0.25 : q_pd==2 ? 0.6 : 0.45;
        vec3 q_s = zb_src(q_uv + fx_uv((vec2(q_h, fx_hash(q_id + 31.0 + seed)) - 0.5) * q_cell * q_amt));
        float q_edge_w = q_pd==3 ? clamp(abs(zb_lum(q_s) - zb_lum(zb_src(q_uv))) * 4.0, 0.0, 1.0) : 1.0;
        q_c = mix(q_c, q_s, q_amt * 0.5 * q_edge_w);
    }
    if (paletteLevels > 1) {
        float q_lv = float(paletteLevels);
        int q_pm = int(floor(paletteMode + 0.5));
        if (q_pm == 1) {
            float q_l = zb_lum(q_c);
            float q_q = floor(q_l * q_lv + 0.5) / q_lv;
            q_c *= q_l > 0.001 ? q_q / q_l : 1.0;
        } else if (q_pm == 2) {
            q_c = zb_hue(q_c, floor(zb_lum(q_c) * q_lv) / q_lv * 60.0 - 30.0);
        } else {
            q_c = floor(q_c * q_lv + 0.5) / q_lv;
        }
    }
    if (facetGap > 0.01 || abs(detailBias) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_grad = abs(zb_lum(zb_src(q_uv+vec2(q_e.x,0.0))) - zb_lum(zb_src(q_uv-vec2(q_e.x,0.0))))
                     + abs(zb_lum(zb_src(q_uv+vec2(0.0,q_e.y))) - zb_lum(zb_src(q_uv-vec2(0.0,q_e.y))));
        float q_edge = smoothstep(edgeThreshold / 200.0, edgeThreshold / 100.0 + 0.2, q_grad);
        q_c *= 1.0 - q_edge * facetGap / 100.0 * 0.8;
        q_c = mix(q_c, zb_src(q_uv), q_edge * clamp(detailBias, 0.0, 100.0) / 200.0);
        q_c *= 1.0 + q_edge * clamp(-detailBias, 0.0, 100.0) / 200.0;
    }
    if (wireDash > 0.01 || wireGlow > 0.01) {
        vec2 q_px = fx_px(q_uv);
        float q_dash = step(wireDash / 200.0, fract((q_px.x + q_px.y) / 24.0));
        float q_wire = clamp(wireOpacity / 100.0, 0.0, 1.0);
        q_c = mix(q_c, wireColor.rgb, q_wire * (1.0 - q_dash) * wireDash / 100.0);
        q_c += wireColor.rgb * q_wire * wireGlow / 100.0 * 0.3;
    }
    int q_ds = int(floor(dotShape + 0.5));
    if (q_ds > 0 && dotOpacity > 0.01) {
        vec2 q_px = fx_px(q_uv);
        vec2 q_f = abs(fract(q_px / max(cellSize, 4.0)) - 0.5);
        float q_d = q_ds==1 ? max(q_f.x, q_f.y) : q_f.x + q_f.y;
        float q_dot = smoothstep(0.12, 0.05, q_d) * dotOpacity / 100.0;
        q_c = mix(q_c, dotColor.rgb, clamp(q_dot, 0.0, 1.0));
    }
    if (abs(colorSampleOffset) > 0.01) {
        vec3 q_s = zb_src(q_uv + fx_uv(vec2(colorSampleOffset, 0.0)));
        q_c = mix(q_c, q_s, clamp(abs(colorSampleOffset) / 200.0, 0.0, 0.85));
    }
    if (backgroundBlur > 0.01) {
        vec2 q_e = fx_uv(vec2(backgroundBlur));
        vec3 q_b = 0.25 * (zb_src(q_uv+vec2(q_e.x,0.0)) + zb_src(q_uv-vec2(q_e.x,0.0))
                         + zb_src(q_uv+vec2(0.0,q_e.y)) + zb_src(q_uv-vec2(0.0,q_e.y)));
        q_c = mix(q_c, q_b, clamp(backgroundBlur / 64.0, 0.0, 0.7) * (1.0 - clamp(q_a, 0.0, 1.0) * 0.5));
    }
    q_c = mix(zb_src(q_uv), q_c, meshOpacity / 100.0);
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
""",
    core_edits=[],
)

FINISH_PREFIXES = ("grade", "bloom", "grain", "vignette", "pulse", "master")

def unit_of(label):
    m = re.search(r"\(([^)]*)\)\s*$", label)
    return m.group(1) if m else None

def main():
    aep = []
    for rel, spec in EFFECTS.items():
        d = ROOT / rel
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        if m.get("version") != "3.0.0":
            # core edits (guarded by version; transform is idempotent)
            for fname, old, new in spec["core_edits"]:
                p = d / fname
                txt = p.read_text(encoding="utf-8")
                assert old in txt, (rel, fname, old)
                p.write_text(txt.replace(old, new, 1), encoding="utf-8")
            # hook: rename core aurea_main, append wrapper calling
            # zb_extra_post (defined via extra_glsl after the wrapper,
            # hence the forward declaration). transform() then renames
            # the wrapper to v3_core and wraps it with v3_post.
            final = m["passes"][-1]["shader"]
            p = d / final
            txt = p.read_text(encoding="utf-8")
            txt, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                             r"vec4 zb_core_orig(vec2 \1)", txt, count=1)
            assert n == 1, rel
            txt += ("\nvec4 zb_extra_post(vec4 q_p, vec2 q_uv);\n"
                    "vec4 aurea_main(vec2 uv){ return zb_extra_post(zb_core_orig(uv), uv); }\n")
            p.write_text(txt, encoding="utf-8")
        name, count = transform(d, spec["params"], spec["glsl"])
        print(name, count)
        # AEP map from final manifest
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        extra_ids = {p["id"] for p in spec["params"]}
        params, seq = [], 0
        for p in m["params"]:
            is_ext = p["id"].startswith("v3") or (
                p["id"] not in extra_ids
                and p["id"].startswith(FINISH_PREFIXES))
            if is_ext:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": None, "scale": None})
            else:
                seq += 1
                params.append({
                    "id": p["id"],
                    "aeMatchName": f"{spec['ae']}-{seq:04d}",
                    "aeLabel": re.sub(r"\s*\([^)]*\)\s*$", "", p["label"]),
                    "unit": unit_of(p["label"]), "scale": 1})
        aep.append({"pluginId": m["id"], "slug": d.name,
                    "aeMatchName": spec["ae"], "matchNameVerified": False,
                    "params": params})
    out = ROOT / "docs/aep/zaebects_esc.json"
    out.write_text(json.dumps(aep, indent=1), encoding="utf-8")
    print("wrote", out)

if __name__ == "__main__":
    main()
