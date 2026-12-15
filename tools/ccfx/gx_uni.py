"""GX Universe-style effects (independent counterparts of a selection of Red Giant Universe tools).

The Universe catalogue changes between releases and no complete current list could be confirmed, so this module
covers well-known Universe tools by function: glitch / datamosh / VHS / retro film / hologram stylisers, pixel
sorting, point zoom, chromatic glow, unmultiply, prism, camera shake, light leaks, cartoon, long shadow and a swish
pan transition.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv, bloom_stack, radial_chain
from cx_film import bilateral
from gx_common import G, GL, fx, T_GRAIN, T_BN

K = "aurea.layer.x / 1920.0"


# ======================================================================== Glitch
GLITCH = r"""
float gu_h(vec3 q_p) { return q_hash3(q_p).x; }
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_t = floor(aurea.time.x * max(glitchRate, 0.01)) + seed * 17.0;
    float q_on = gu_h(vec3(q_t, 1.0, 3.0)) < frequency * 0.01 ? 1.0 : 0.0;
    float q_amt = amount * 0.01 * (q_on * 0.85 + 0.15 * steady * 0.01);
    vec2 q_px = gx_px(uv);
    // block displacement
    vec2 q_bs = vec2(blockW, blockH) * q_k + 1.0;
    vec2 q_b = floor(q_px / q_bs);
    vec3 q_r = q_hash3(vec3(q_b, q_t));
    float q_sel = step(1.0 - blockAmt * 0.01 * q_amt, q_r.x);
    vec2 q_disp = (q_r.yz - 0.5) * vec2(dispX, dispY) * q_k * q_sel;
    // horizontal slice tear
    float q_row = floor(q_px.y / max(sliceH * q_k, 1.0));
    float q_sr = gu_h(vec3(q_row, q_t, 7.0));
    q_disp.x += (q_sr > 1.0 - sliceAmt * 0.01 * q_amt ? (gu_h(vec3(q_row, q_t, 9.0)) - 0.5) * sliceShift * q_k : 0.0);
    // scanline jitter
    q_disp.x += (gu_h(vec3(floor(q_px.y), q_t, 4.0)) - 0.5) * jitter * q_k * q_amt;
    vec2 q_d = aurea_px_to_uv(q_disp);
    vec2 q_ca = aurea_px_to_uv(vec2(rgbSplit * q_k * (0.3 + q_amt), 0.0) * (q_sel > 0.5 ? 2.0 : 1.0));
    vec4 q_c = texture(aurea_source, q_clampl(uv + q_d));
    float q_rr = texture(aurea_source, q_clampl(uv + q_d + q_ca)).r;
    float q_bb = texture(aurea_source, q_clampl(uv + q_d - q_ca)).b;
    vec3 q_o = vec3(q_rr, q_c.g, q_bb);
    // colour corruption in selected blocks
    if (q_sel > 0.5 && q_r.y < colorCorrupt * 0.01) {
        int q_m = int(q_r.z * 4.0);
        q_o = q_m == 0 ? q_o.gbr : (q_m == 1 ? vec3(1.0) - q_o : (q_m == 2 ? floor(q_o * 3.0) / 3.0 : q_o.bgr));
    }
    // interlace / dead lines
    float q_line = mod(floor(q_px.y / max(q_k * 2.0, 1.0)), 2.0);
    q_o *= 1.0 - interlace * 0.01 * q_line * 0.5;
    if (noise > 0.0) q_o += (gu_h(vec3(q_px, q_t * 3.1)) - 0.5) * noise * 0.01 * q_amt;
    return vec4(q_o, q_c.a);
}
"""


def glitch():
    p = [F("amount", "Amount", 60, 0, 100), F("frequency", "Frequency", 60, 0, 100), F("glitchRate", "Glitch Rate", 12, 0.1, 60),
         F("steady", "Steady Glitch", 0, 0, 100), F("seed", "Random Seed", 1, 0, 1000),
         F("blockAmt", "Block Amount", 40, 0, 100), F("blockW", "Block Width", 120, 2, 2000), F("blockH", "Block Height", 40, 2, 2000),
         F("dispX", "Block Displace X", 120, 0, 2000), F("dispY", "Block Displace Y", 10, 0, 2000),
         F("sliceAmt", "Slice Amount", 30, 0, 100), F("sliceH", "Slice Height", 12, 1, 500), F("sliceShift", "Slice Shift", 200, 0, 4000),
         F("jitter", "Scanline Jitter", 6, 0, 200), F("rgbSplit", "RGB Split", 8, 0, 200),
         F("colorCorrupt", "Color Corruption", 30, 0, 100), F("interlace", "Interlace", 20, 0, 100),
         F("noise", "Noise", 20, 0, 100)]
    presets = [{"id": "soft", "name": "Soft Digital", "set": {"amount": 30, "blockAmt": 15, "colorCorrupt": 0}},
               {"id": "heavy", "name": "Heavy Corruption", "set": {"amount": 100, "frequency": 90, "blockAmt": 70, "colorCorrupt": 70}},
               {"id": "signal", "name": "Signal Loss", "set": {"sliceAmt": 70, "jitter": 30, "blockAmt": 5, "interlace": 60}},
               {"id": "rgb", "name": "RGB Shift Only", "set": {"blockAmt": 0, "sliceAmt": 0, "jitter": 0, "rgbSplit": 30,
                                                               "colorCorrupt": 0, "interlace": 0, "noise": 0}}]
    return fx("glitch", "GX Glitch", "Red Giant Universe Glitch", "Stylize",
              "Animated digital corruption: random block displacement, slice tears, scanline jitter, RGB split, colour "
              "corruption, interlace lines and noise, with frequency, rate and seed.", p, G().final(GLITCH), presets=presets)


# ======================================================================== Datamosh
DATAMOSH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
#ifdef AUREA_HISTORY
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv);
    float q_bs = max(blockSize * q_k, 2.0);
    vec2 q_b = floor(q_px / q_bs);
    float q_t = floor(aurea.time.x * 30.0 / max(keyInterval, 1.0));
    float q_key = fract(aurea.time.x * 30.0 / max(keyInterval, 1.0)) < 1.0 / max(keyInterval, 1.0) ? 1.0 : 0.0;
    if (q_key > 0.5 && iFrameReset > 0.5) return q_s;
    // block motion estimate: best of 9 offsets between the current frame and the history
    vec2 q_bc = aurea_uv_from_layer((q_b + 0.5) * q_bs / aurea.layer.xy);
    vec2 q_st = aurea_px_to_uv(vec2(q_bs * 0.5));
    vec2 q_best = vec2(0.0); float q_be = 1e9;
    for (int q_i = 0; q_i < 9; ++q_i) {
        vec2 q_o = vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * q_st;
        vec3 q_d = texture(aurea_history, q_bc + q_o).rgb - texture(aurea_source, q_bc).rgb;
        float q_e = dot(abs(q_d), vec3(1.0));
        if (q_e < q_be) { q_be = q_e; q_best = q_o; }
    }
    vec3 q_r = q_hash3(vec3(q_b, seed));
    vec2 q_drift = (q_r.xy - 0.5) * aurea_px_to_uv(vec2(drift * q_k));
    vec2 q_mv = (q_best * motionAmp + q_drift);
    vec4 q_h = texture(aurea_history, q_clampl(uv + q_mv));
    float q_hold = step(q_r.z, mosh * 0.01);
    float q_diff = dot(abs(q_s.rgb - texture(aurea_history, uv).rgb), vec3(0.333));
    float q_m = q_hold * (1.0 - smoothstep(refresh * 0.01, refresh * 0.01 + 0.1, q_diff * (1.0 - bleed * 0.01)));
    return mix(q_s, q_h, clamp(q_m, 0.0, 1.0));
#else
    return q_s;
#endif
}
"""


def datamosh():
    p = [F("mosh", "Mosh Amount", 80, 0, 100), F("blockSize", "Block Size", 16, 2, 256),
         F("motionAmp", "Motion Amplify", 1.5, 0, 10), F("drift", "Block Drift", 6, 0, 200),
         F("bleed", "Bleed", 60, 0, 100), F("refresh", "Refresh Threshold", 25, 0, 100),
         F("keyInterval", "Keyframe Interval (frames)", 120, 1, 1000), B("iFrameReset", "Reset on Keyframe", True),
         F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "melt", "name": "Melt", "set": {"mosh": 100, "bleed": 90, "drift": 2}},
               {"id": "blocks", "name": "Blocky", "set": {"blockSize": 48, "drift": 20}},
               {"id": "subtle", "name": "Subtle Smear", "set": {"mosh": 40, "refresh": 50}}]
    return fx("datamosh", "GX Datamosh", "Red Giant Universe Datamosh", "Stylize",
              "Compression-style datamosh: per-block motion estimated against the previous output, held blocks "
              "dragged along that motion with drift and bleed, refresh threshold and periodic keyframe reset. Needs "
              "sequential playback (uses the previous frame).", p, G().final(DATAMOSH), uses=["history"], presets=presets)


# ======================================================================== VHS
VHS = r"""
vec3 vh_yiq(vec3 q_c) { return mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312) * q_c; }
vec3 vh_rgb(vec3 q_c) { return mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703) * q_c; }
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv); vec2 q_l = aurea_layer_uv(uv);
    float q_t = aurea.time.x;
    // wobble and tracking
    float q_wb = (q_noise(vec3(q_px.y * 0.01 / q_k, q_t * 2.0, 1.0)) * wobble + sin(q_px.y * 0.05 / q_k + q_t * 30.0) * wobble * 0.15) * q_k;
    float q_tp = fract(q_t * trackingSpeed * 0.1 + seed * 0.37);
    float q_tb = smoothstep(0.0, 0.02, abs(q_l.y - q_tp)) ; float q_band = 1.0 - q_tb;
    q_wb += q_band * trackingNoise * 0.5 * q_k * (q_hash3(vec3(floor(q_px.y), floor(q_t * 30.0), 2.0)).x - 0.5) * 40.0;
    float q_hs = smoothstep(1.0 - headSwitch * 0.0008, 1.0, q_l.y);
    q_wb += q_hs * 30.0 * q_k * (q_hash3(vec3(floor(q_px.y), floor(q_t * 30.0), 5.0)).x);
    vec2 q_u = uv + aurea_px_to_uv(vec2(q_wb, 0.0));
    // luma at full bandwidth, chroma smeared horizontally
    vec3 q_y = vh_yiq(texture(aurea_source, q_clampl(q_u)).rgb);
    vec2 q_iq = vec2(0.0); float q_ws = 0.0;
    float q_cb = max(chromaBleed * q_k, 0.5);
    for (int q_i = -6; q_i <= 6; ++q_i) {
        float q_o = float(q_i) * q_cb / 6.0; float q_w = exp(-float(q_i * q_i) / 18.0);
        q_iq += vh_yiq(texture(aurea_source, q_clampl(q_u + aurea_px_to_uv(vec2(q_o + chromaShift * q_k, 0.0)))).rgb).yz * q_w;
        q_ws += q_w;
    }
    q_iq /= q_ws;
    // luma softness + sharpening halo
    float q_yb = 0.0;
    for (int q_i = -2; q_i <= 2; ++q_i) q_yb += vh_yiq(texture(aurea_source, q_clampl(q_u + aurea_px_to_uv(vec2(float(q_i) * 1.5 * q_k, 0.0)))).rgb).x;
    q_yb /= 5.0;
    float q_Y = mix(q_y.x, q_yb, softness * 0.01);
    q_Y += (q_Y - q_yb) * sharpenHalo * 0.02;
    q_Y += (q_hash3(vec3(q_px, floor(q_t * 30.0))).x - 0.5) * lumaNoise * 0.01;
    q_iq *= saturation * 0.01;
    vec3 q_c = vh_rgb(vec3(q_Y, q_iq));
    q_c += vec3(q_band * trackingNoise * 0.01 * step(0.85, q_hash3(vec3(floor(q_px * vec2(0.05, 1.0)), floor(q_t * 30.0))).x));
    q_c = mix(q_c, q_c * vec3(1.05, 0.98, 1.08), tint * 0.01);
    float q_sl = 1.0 - scanlines * 0.01 * 0.5 * (1.0 - cos(q_px.y / max(q_k * 2.0, 0.5) * 3.14159));
    q_c *= q_sl;
    vec2 q_v = q_l - 0.5; q_c *= 1.0 - vignette * 0.01 * dot(q_v, q_v) * 2.0;
    return vec4(max(q_c, 0.0), texture(aurea_source, uv).a);
}
"""


def vhs():
    p = [F("chromaBleed", "Chroma Bleed", 12, 0, 100), F("chromaShift", "Chroma Shift", 4, -50, 50),
         F("softness", "Luma Softness", 40, 0, 100), F("sharpenHalo", "Sharpening Halo", 30, 0, 100),
         F("wobble", "Wobble", 2, 0, 50), F("trackingNoise", "Tracking Noise", 30, 0, 100),
         F("trackingSpeed", "Tracking Speed", 1, 0, 20), F("headSwitch", "Head Switching", 25, 0, 100),
         F("lumaNoise", "Noise", 12, 0, 100), F("saturation", "Saturation", 85, 0, 200), F("tint", "Tape Tint", 40, 0, 100),
         F("scanlines", "Scanlines", 15, 0, 100), F("vignette", "Vignette", 25, 0, 100), F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "clean", "name": "Clean Tape", "set": {"trackingNoise": 5, "headSwitch": 10, "lumaNoise": 5}},
               {"id": "worn", "name": "Worn Tape", "set": {"trackingNoise": 70, "wobble": 6, "chromaBleed": 25, "lumaNoise": 25}},
               {"id": "cam", "name": "Home Camcorder", "set": {"saturation": 110, "sharpenHalo": 60, "chromaShift": 6}}]
    return fx("vhs", "GX VHS", "Red Giant Universe VHS", "Stylize",
              "Videotape look in YIQ: band-limited smeared chroma with shift, soft luma with sharpening halo, "
              "wobble, rolling tracking noise band, head-switching noise, tape noise, tint, scanlines and vignette.",
              p, G().final(VHS), presets=presets)


# ======================================================================== Retrograde
RETRO = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_t = aurea.time.x; float q_f = floor(q_t * 18.0);
    vec2 q_j = (q_hash3(vec3(q_f, 3.0, seed)).xy - 0.5) * jitter * q_k;
    vec2 q_u = uv + aurea_px_to_uv(q_j);
    vec4 q_c = q_up(rb, q_u);
    vec2 q_cs = aurea_px_to_uv(vec2(colorBleed * q_k, colorBleed * q_k * 0.4));
    q_c.r = q_up(rb, q_u + q_cs).r; q_c.b = q_up(rb, q_u - q_cs).b;
    vec3 q_e = q_tosrgb(clamp(q_c.rgb, 0.0, 1.0));
    q_e = mix(vec3(dot(q_e, vec3(0.3, 0.59, 0.11))), q_e, saturation * 0.01);
    q_e = mix(q_e, q_e * vec3(1.08, 0.97, 0.82) + vec3(0.04, 0.02, 0.0), warmth * 0.01);
    q_e = (q_e - 0.5) * (1.0 + contrast * 0.01) + 0.5;
    float q_fl = 1.0 + (q_hash3(vec3(q_f, 7.0, seed)).x - 0.5) * flicker * 0.01;
    q_e *= q_fl;
    vec2 q_gu = gx_px(uv) / max(q_k, 1e-3) / 1024.0 * (100.0 / max(grainSize, 1.0)) + q_hash3(vec3(q_f, 1.0, 1.0)).xy;
    float q_g = texture(grainTex, q_gu).r - 0.5;
    q_e += q_g * grain * 0.004 * (1.0 - abs(q_e - 0.5) * 1.2);
    // gate: rounded frame with soft dark edges
    vec2 q_l = aurea_layer_uv(uv) - 0.5; vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    vec2 q_q = abs(q_l) * 2.0 - (1.0 - gateSize * 0.01 * vec2(0.6, 0.8));
    float q_r = gateRound * 0.01 * 0.3;
    float q_d = length(max(q_q + q_r, 0.0)) - q_r;
    float q_gate = 1.0 - smoothstep(-gateSoft * 0.002 - 0.001, gateSoft * 0.002 + 0.001, q_d);
    q_e *= mix(1.0, q_gate, gateOn > 0.5 ? 1.0 : 0.0);
    q_e *= 1.0 - vignette * 0.01 * dot(q_l * q_a, q_l * q_a) * 2.5;
    // dust and hair
    vec3 q_h = q_hash3(vec3(floor(gx_px(uv) / (6.0 * q_k)), q_f));
    q_e = mix(q_e, vec3(0.05), step(1.0 - dust * 0.00004, q_h.x));
    return vec4(q_tolin(max(q_e, 0.0)), texture(aurea_source, uv).a);
}
"""


def retrograde():
    g = G()
    rb = gauss_hv(g, "rb", "aurea_source", f"blur * {K}", 1.0, active="true")
    passes = g.final(RETRO.replace("q_up(rb,", f"q_up({rb},"), [rb])
    p = [F("blur", "Blur", 1.2, 0, 30), F("colorBleed", "Color Bleed", 2, 0, 40), F("jitter", "Gate Jitter", 3, 0, 60),
         F("saturation", "Saturation", 75, 0, 200), F("warmth", "Warmth", 50, 0, 100), F("contrast", "Contrast", 15, -100, 100),
         F("flicker", "Flicker", 10, 0, 100), F("grain", "Grain", 40, 0, 100), F("grainSize", "Grain Size", 100, 20, 400),
         B("gateOn", "Film Gate", True), F("gateSize", "Gate Inset", 5, 0, 30), F("gateRound", "Gate Roundness", 40, 0, 100),
         F("gateSoft", "Gate Softness", 8, 0, 100), F("vignette", "Vignette", 40, 0, 100), F("dust", "Dust", 20, 0, 100),
         F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "8mm", "name": "Home Movie 8mm", "set": {"blur": 2.5, "jitter": 6, "grain": 70, "gateSize": 10}},
               {"id": "16mm", "name": "16mm", "set": {"blur": 1, "jitter": 2, "grain": 45, "gateOn": False}},
               {"id": "faded", "name": "Faded Print", "set": {"saturation": 45, "warmth": 80, "contrast": -10}}]
    return fx("retrograde", "GX Retrograde", "Red Giant Universe Retrograde", "Stylize",
              "Old small-gauge film: softness, colour bleed, gate jitter, faded warm colour, flicker, grain, rounded "
              "film gate, vignette and dust.", p, passes, textures=dict(T_GRAIN), presets=presets)


# ======================================================================== Holomatrix
HOLO = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0; float q_t = aurea.time.x;
    vec2 q_px = gx_px(uv);
    float q_row = floor(q_px.y / max(sliceH * q_k, 1.0));
    float q_g = q_hash3(vec3(q_row, floor(q_t * glitchRate), 3.0)).x;
    float q_off = q_g > 1.0 - glitch * 0.01 ? (q_hash3(vec3(q_row, floor(q_t * glitchRate), 5.0)).x - 0.5) * sliceShift * q_k : 0.0;
    vec2 q_u = uv + aurea_px_to_uv(vec2(q_off, 0.0));
    vec2 q_ca = aurea_px_to_uv(vec2(chroma * q_k, 0.0));
    vec4 q_s = texture(aurea_source, q_u);
    float q_r = texture(aurea_source, q_u + q_ca).a; float q_b = texture(aurea_source, q_u - q_ca).a;
    float q_l = gx_l(aurea_unpremultiply(q_s).rgb);
    vec3 q_c = holoColor.rgb * (0.35 + q_l * 1.2);
    q_c = mix(q_c, aurea_unpremultiply(q_s).rgb * holoColor.rgb * 1.5, keepColor * 0.01);
    float q_sl = 0.5 + 0.5 * sin((q_px.y / max(lineSpacing * q_k, 0.5) - q_t * lineSpeed) * 6.2831853);
    float q_scan = mix(1.0, smoothstep(0.2, 0.8, q_sl), lines * 0.01);
    // edge glow from the alpha gradient
    vec2 q_e = aurea_px_to_uv(vec2(edgeWidth * q_k + 0.5));
    float q_ed = abs(texture(aurea_source, q_u + vec2(q_e.x, 0.0)).a - texture(aurea_source, q_u - vec2(q_e.x, 0.0)).a)
               + abs(texture(aurea_source, q_u + vec2(0.0, q_e.y)).a - texture(aurea_source, q_u - vec2(0.0, q_e.y)).a);
    float q_fl = 1.0 - flicker * 0.01 * step(0.85, q_hash3(vec3(floor(q_t * 24.0), 1.0, 9.0)).x) * 0.6;
    float q_a = q_s.a * q_scan * opacity * 0.01 * q_fl;
    vec3 q_o = q_c * q_a + holoColor.rgb * q_ed * edgeGlow * 0.01;
    vec3 q_split = vec3(q_r, 0.0, q_b) * holoColor.rgb * 0.35 * chromaAmt * 0.01;
    q_o += q_split;
    float q_gr = gridAmt > 0.0 ? (1.0 - smoothstep(0.0, 1.2, min(mod(q_px.x, gridSize * q_k), mod(q_px.y, gridSize * q_k)))) * gridAmt * 0.01 * q_s.a : 0.0;
    q_o += holoColor.rgb * q_gr;
    return vec4(q_o, clamp(max(q_a, gx_mx(q_o)), 0.0, 1.0));
}
"""


def holomatrix():
    p = [C("holoColor", "Hologram Color", "#4CC8FF"), F("keepColor", "Keep Source Color", 0, 0, 100),
         F("opacity", "Opacity", 85, 0, 100), F("lines", "Scanlines", 60, 0, 100), F("lineSpacing", "Line Spacing", 4, 1, 100),
         F("lineSpeed", "Line Speed", 2, -50, 50), F("edgeGlow", "Edge Glow", 80, 0, 400), F("edgeWidth", "Edge Width", 2, 0, 30),
         F("chroma", "Chromatic Offset", 4, 0, 100), F("chromaAmt", "Chromatic Amount", 60, 0, 200),
         F("glitch", "Glitch Slices", 15, 0, 100), F("sliceH", "Slice Height", 20, 1, 400), F("sliceShift", "Slice Shift", 60, 0, 1000),
         F("glitchRate", "Glitch Rate", 8, 0.1, 60), F("flicker", "Flicker", 30, 0, 100),
         F("gridAmt", "Grid", 0, 0, 100), F("gridSize", "Grid Size", 40, 2, 500)]
    presets = [{"id": "blue", "name": "Classic Blue Hologram", "set": {}},
               {"id": "green", "name": "Green Terminal", "set": {"holoColor": "#40FF90", "gridAmt": 20}},
               {"id": "red", "name": "Warning Red", "set": {"holoColor": "#FF4040", "glitch": 40, "flicker": 60}}]
    return fx("holomatrix", "GX Holomatrix", "Red Giant Universe Holomatrix", "Stylize",
              "Hologram look: tinted luminance with moving scanlines, alpha-edge glow, chromatic split, glitch "
              "slices, flicker and an optional grid.", p, G().final(HOLO), presets=presets)


# ======================================================================== Pixel Sort
PSORT = r"""
float ps_key(vec4 q_s) {
    vec3 q_c = aurea_unpremultiply(q_s).rgb; int q_m = int(sortBy + 0.5);
    if (q_m == 1) { vec3 q_h = cc_rgb2hsv(q_tosrgb(clamp(q_c, 0.0, 1.0))); return q_h.x; }
    if (q_m == 2) { vec3 q_h = cc_rgb2hsv(q_tosrgb(clamp(q_c, 0.0, 1.0))); return q_h.y; }
    return gx_l(q_tosrgb(clamp(q_c, 0.0, 1.0)));
}
bool ps_in(float q_v) { return q_v >= lowThr * 0.01 && q_v <= highThr * 0.01; }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_v0 = ps_key(q_s);
    if (!ps_in(q_v0) != (invertMask > 0.5)) return q_s;
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_dir = vec2(cos(angle), sin(angle));
    float q_L = maxLength * q_k; float q_st = q_L / 24.0;
    // span limits in both directions
    float q_a = 0.0; float q_b = 0.0;
    for (int q_i = 1; q_i <= 24; ++q_i) {
        vec2 q_u = uv - aurea_px_to_uv(q_dir * float(q_i) * q_st);
        if ((!ps_in(ps_key(texture(aurea_source, q_u))) != (invertMask > 0.5)) || any(lessThan(aurea_layer_uv(q_u), vec2(0.0))) || any(greaterThan(aurea_layer_uv(q_u), vec2(1.0)))) break;
        q_a = float(q_i) * q_st;
    }
    for (int q_i = 1; q_i <= 24; ++q_i) {
        vec2 q_u = uv + aurea_px_to_uv(q_dir * float(q_i) * q_st);
        if ((!ps_in(ps_key(texture(aurea_source, q_u))) != (invertMask > 0.5)) || any(lessThan(aurea_layer_uv(q_u), vec2(0.0))) || any(greaterThan(aurea_layer_uv(q_u), vec2(1.0)))) break;
        q_b = float(q_i) * q_st;
    }
    float q_span = q_a + q_b;
    if (q_span < 1.0) return q_s;
    float q_f = q_a / q_span; if (reverse > 0.5) q_f = 1.0 - q_f;
    // sample the span, then pick the sample whose rank matches this pixel's position
    vec4 q_c[16]; float q_kv[16];
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 16.0 * q_span - q_a;
        q_c[q_i] = texture(aurea_source, uv + aurea_px_to_uv(q_dir * q_t)); q_kv[q_i] = ps_key(q_c[q_i]);
    }
    float q_target = q_f * 15.0; vec4 q_o = q_s; float q_bd = 1e9;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_r = 0.0;
        for (int q_j = 0; q_j < 16; ++q_j) q_r += (q_kv[q_j] < q_kv[q_i] || (q_kv[q_j] == q_kv[q_i] && q_j < q_i)) ? 1.0 : 0.0;
        float q_d = abs(q_r - q_target);
        if (q_d < q_bd) { q_bd = q_d; q_o = q_c[q_i]; }
    }
    return mix(q_s, q_o, mixAmt * 0.01);
}
"""


def pixel_sort():
    p = [A("angle", "Sort Direction", 90), E("sortBy", "Sort By", ["Brightness", "Hue", "Saturation"], 0),
         F("lowThr", "Lower Threshold", 25, 0, 100), F("highThr", "Upper Threshold", 100, 0, 100),
         B("invertMask", "Invert Threshold", False), F("maxLength", "Max Span Length", 300, 4, 3000),
         B("reverse", "Reverse Order", False), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "melt", "name": "Melting Down", "set": {"angle": 90, "lowThr": 30}},
               {"id": "rain", "name": "Horizontal Streaks", "set": {"angle": 0, "lowThr": 50, "maxLength": 600}},
               {"id": "shadow", "name": "Shadow Sort", "set": {"lowThr": 0, "highThr": 40, "angle": 270}}]
    return fx("pixel-sort", "GX Pixel Sort", "Red Giant Universe Pixel Sort", "Stylize",
              "Sorts spans of pixels that fall between two thresholds along any direction by brightness, hue or "
              "saturation (16 ranked samples per span), with span length limit, inversion and reverse order.",
              p, G().final(PSORT), presets=presets)


# ======================================================================== Point Zoom
PZ_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_l = gx_l(q_s.rgb); float q_t = threshold * 0.01;
    return q_s * smoothstep(q_t - 0.05, q_t + 0.05, q_l + (q_t <= 0.0 ? 1.0 : 0.0));
}
"""
PZ_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_z = q_up(PZT, uv) * brightness * 0.01;
    q_z.rgb *= tint.rgb;
    int q_m = int(compMode + 0.5);
    if (q_m == 2) return q_z;
    if (q_m == 1) return vec4(q_s.rgb + q_z.rgb, max(q_s.a, q_z.a));
    return mix(q_s, q_z, mixAmt * 0.01);
}
"""


def point_zoom():
    g = G()
    g.add(PZ_EX, "pze", 0.5)
    rz = radial_chain(g, "pzr", "pze", "center", "clamp(zoomLen * 0.01, 0.0, 0.985)", "zoom", 0.5, "decay", taps=16,
                      outward=False)
    passes = g.final(PZ_FINAL.replace("PZT", rz), [rz])
    p = [PT("center", "Zoom Point"), F("zoomLen", "Length", 20, 0, 98.5), F("decay", "Falloff", 0, 0, 8),
         F("threshold", "Threshold", 0, 0, 100), F("brightness", "Brightness", 100, 0, 800), C("tint", "Tint", "#FFFFFF"),
         E("compMode", "Composite", ["Replace (mix)", "Add Over Source", "Zoom Only"], 0), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "speed", "name": "Speed Zoom", "set": {"zoomLen": 50}},
               {"id": "rays", "name": "Light Rays", "set": {"threshold": 60, "compMode": 1, "brightness": 250, "decay": 1.5}},
               {"id": "punch", "name": "Punch In", "set": {"zoomLen": 20}}]
    return fx("point-zoom", "GX Point Zoom", "Red Giant Universe Point Zoom", "Blur",
              "Zoom blur toward any point accumulated geometrically over three passes (4096 effective samples), with "
              "falloff, threshold for light rays, brightness, tint and composite modes.", p, passes, presets=presets)


# ======================================================================== Chromatic Glow
CG_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_l = gx_l(q_s.rgb); float q_t = threshold * 0.01;
    return q_s * smoothstep(q_t - 0.1, q_t + 0.1, q_l);
}
"""
CG_FINAL = r"""
vec3 cg_hue(float q_h) { return clamp(abs(fract(q_h + vec3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_g = q_up(cgc, uv).rgb * intensity * 0.01;
    if (glowOnly > 0.5) return vec4(q_g, clamp(gx_mx(q_g), 0.0, 1.0));
    return vec4(q_s.rgb + q_g - q_s.rgb * clamp(q_g, 0.0, 1.0), max(q_s.a, clamp(gx_mx(q_g), 0.0, 1.0)));
}
"""


def chromatic_glow():
    g = G()
    cg, cg_in = bloom_stack(g, "cg", CG_EX)
    g.add(cg + f"""
vec3 cgx_hue(float q_h) {{ return clamp(abs(fract(q_h + vec3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }}
vec4 aurea_main(vec2 uv) {{
    float q_R = max(radius, 0.5) * {K};
    vec3 q_acc = vec3(0.0); vec3 q_w = vec3(0.0);
    for (int q_i = 0; q_i < 6; ++q_i) {{
        float q_t = (float(q_i) + 0.5) / 6.0;
        vec3 q_c = cgx_hue(hueOffset / 360.0 + q_t * spread * 0.01);
        float q_r = q_R * (1.0 + (q_t - 0.5) * sizeSpread * 0.02);
        q_acc += cg_bloom(uv, q_r, 0.5).rgb * q_c; q_w += q_c;
    }}
    vec3 q_g = q_acc / max(q_w, vec3(1e-3));
    vec3 q_base = cg_bloom(uv, q_R, 0.5).rgb;
    return vec4(mix(q_base, q_g * gx_l(q_base) / max(gx_l(q_g), 1e-4), chromaAmt * 0.01), 1.0);
}}""", "cgc", 0.5, cg_in)
    passes = g.final(CG_FINAL, ["cgc"])
    p = [F("threshold", "Threshold", 50, 0, 100), F("radius", "Radius", 60, 1, 600), F("intensity", "Intensity", 150, 0, 1000),
         F("chromaAmt", "Chromatic Amount", 80, 0, 100), F("spread", "Spectrum Spread", 100, 0, 300),
         F("sizeSpread", "Size Spread", 60, 0, 100), F("hueOffset", "Hue Offset", 0, 0, 360), B("glowOnly", "Glow Only", False)]
    presets = [{"id": "rainbow", "name": "Rainbow Halo", "set": {"spread": 150, "sizeSpread": 90}},
               {"id": "neon", "name": "Neon Glow", "set": {"threshold": 30, "radius": 25, "intensity": 250}}]
    return fx("chromatic-glow", "GX Chromatic Glow", "Red Giant Universe Chromatic Glow", "Light",
              "Glow split into six spectral bands with different radii (size spread), hue offset and spectrum spread, "
              "screened over the layer.", p, passes, presets=presets)


# ======================================================================== Unmult
UNMULT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = q_s.a > 0.0 ? q_s.rgb / q_s.a : vec3(0.0);
    vec3 q_e = q_tosrgb(max(q_c, 0.0));
    float q_m = gx_mx(q_e);
    float q_a = clamp((q_m - blackPoint * 0.01) / max((whitePoint - blackPoint) * 0.01, 1e-3), 0.0, 1.0);
    q_a = pow(q_a, 1.0 / max(gamma, 0.01));
    vec3 q_u = q_a > 1e-4 ? q_e / max(q_m, 1e-4) * min(q_m, 1.0) : vec3(0.0);
    q_u = mix(q_u, q_e, preserve * 0.01);
    float q_ao = q_a * q_s.a;
    return vec4(q_tolin(q_u) * q_ao, q_ao);
}
"""


def unmult():
    p = [F("blackPoint", "Black Point", 0, 0, 99), F("whitePoint", "White Point", 100, 1, 100), F("gamma", "Gamma", 1, 0.1, 5),
         F("preserve", "Preserve Color", 0, 0, 100)]
    return fx("unmult", "GX Unmult", "Knoll Unmult (Red Giant Universe)", "Utility",
              "Turns black into transparency using the brightest channel (light elements on black become screen-free "
              "layers) with black / white points, gamma and colour preservation.", p, G().final(UNMULT))


# ======================================================================== Prism
PRISM = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv); vec2 q_c = aurea_layer_uv(center);
    vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    vec2 q_v = (q_l - q_c) * q_a; float q_r = length(q_v);
    float q_amt = amount * 0.0005 * pow(q_r * 2.0, falloff);
    int q_n = clamp(int(samples + 0.5), 3, 24);
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_aa = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = float(q_i) / float(q_n - 1);
        vec3 q_w = vec3(exp(-pow((q_t - 0.1) / 0.25, 2.0)), exp(-pow((q_t - 0.5) / 0.23, 2.0)), exp(-pow((q_t - 0.9) / 0.25, 2.0)));
        float q_s = 1.0 - q_amt * (q_t - 0.5) * 2.0;
        vec2 q_rot = vec2(cos(twist * 0.001 * (q_t - 0.5)), sin(twist * 0.001 * (q_t - 0.5)));
        vec2 q_p = q_v * q_s; q_p = vec2(q_rot.x * q_p.x - q_rot.y * q_p.y, q_rot.y * q_p.x + q_rot.x * q_p.y);
        vec2 q_u = q_c + q_p / q_a;
        vec4 q_x = texture(aurea_source, aurea_uv_from_layer(clamp(q_u, 0.0, 1.0)));
        q_acc += q_x.rgb * q_w; q_ws += q_w; q_aa += q_x.a;
    }
    vec4 q_o = vec4(q_acc / q_ws, q_aa / float(q_n));
    q_o.rgb = mix(vec3(gx_l(q_o.rgb)), q_o.rgb, 1.0 + saturationBoost * 0.01);
    return mix(texture(aurea_source, uv), q_o, mixAmt * 0.01);
}
"""


def prism():
    p = [PT("center", "Center"), F("amount", "Amount", 40, -500, 500), F("falloff", "Edge Falloff", 1.5, 0, 6),
         I("samples", "Spectrum Samples", 12, 3, 24), F("twist", "Twist", 0, -2000, 2000),
         F("saturationBoost", "Saturation Boost", 0, -100, 200), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "lens", "name": "Cheap Lens", "set": {"amount": 25}},
               {"id": "trip", "name": "Trippy Prism", "set": {"amount": 160, "falloff": 0.5, "twist": 400}}]
    return fx("prism", "GX Prism", "Red Giant Universe Prism", "Distort",
              "Spectral radial split: each of up to 24 spectral samples is scaled (and optionally twisted) about the "
              "centre with an edge falloff, recombined with spectral weights.", p, G().final(PRISM), presets=presets)


# ======================================================================== Camera Shake
SHAKE = r"""
vec3 sk_off(float q_t) {
    float q_f = frequency;
    vec3 q_n = vec3(q_fbm(vec3(q_t * q_f, 1.3, seed), 3, 0.5, 2.0), q_fbm(vec3(q_t * q_f, 7.9, seed), 3, 0.5, 2.0),
                    q_fbm(vec3(q_t * q_f, 13.1, seed), 3, 0.5, 2.0));
    return q_n;
}
vec4 sk_at(vec2 uv, float q_t) {
    float q_k = aurea.layer.x / 1920.0;
    vec3 q_n = sk_off(q_t);
    vec2 q_o = vec2(q_n.x * ampX, q_n.y * ampY) * q_k * amount * 0.01;
    float q_r = radians(q_n.z * rotAmp * amount * 0.01);
    float q_z = 1.0 + zoomAmp * 0.01 * q_fbm(vec3(q_t * frequency * 0.7, 21.0, seed), 2, 0.5, 2.0) * amount * 0.01 + autoScale * 0.01;
    vec2 q_px = gx_px(uv) - aurea.layer.xy * 0.5;
    vec2 q_p = vec2(cos(q_r) * q_px.x + sin(q_r) * q_px.y, -sin(q_r) * q_px.x + cos(q_r) * q_px.y) / q_z - q_o;
    vec2 q_l = (q_p + aurea.layer.xy * 0.5) / aurea.layer.xy;
    int q_e = int(edgeMode + 0.5);
    if (q_e == 1) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (q_e == 2) q_l = clamp(q_l, 0.0, 1.0);
    else if (any(lessThan(q_l, vec2(0.0))) || any(greaterThan(q_l, vec2(1.0)))) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(q_l));
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x;
    int q_n = motionBlur > 0.0 ? 8 : 1;
    vec4 q_a = vec4(0.0);
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_n) break;
        float q_d = q_n > 1 ? (float(q_i) / 7.0 - 0.5) * motionBlur * 0.01 / 30.0 : 0.0;
        q_a += sk_at(uv, q_t + q_d);
    }
    return q_a / float(q_n);
}
"""


def camera_shake():
    p = [F("amount", "Amount", 100, 0, 500), F("frequency", "Frequency", 2, 0.05, 30),
         F("ampX", "Horizontal Amplitude", 25, 0, 1000), F("ampY", "Vertical Amplitude", 18, 0, 1000),
         F("rotAmp", "Rotation Amplitude", 1.5, 0, 45), F("zoomAmp", "Zoom Amplitude", 2, 0, 50),
         F("autoScale", "Overscan Scale", 4, 0, 50), F("motionBlur", "Motion Blur (shutter %)", 50, 0, 200),
         E("edgeMode", "Edges", ["Transparent", "Mirror", "Clamp"], 1), F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "hand", "name": "Handheld", "set": {"frequency": 1.2, "ampX": 12, "ampY": 10, "rotAmp": 0.8}},
               {"id": "walk", "name": "Walking", "set": {"frequency": 2.2, "ampY": 30, "ampX": 14}},
               {"id": "quake", "name": "Earthquake", "set": {"frequency": 9, "ampX": 60, "ampY": 60, "rotAmp": 3, "motionBlur": 120}},
               {"id": "impact", "name": "Impact Hit", "set": {"frequency": 14, "amount": 200, "zoomAmp": 8}}]
    return fx("camera-shake", "GX Camera Shake", "Red Giant Universe Camera Shake", "Distort",
              "Fractal camera shake (position, rotation, zoom) with overscan, eight-sample motion blur along the shake "
              "path and edge handling.", p, G().final(SHAKE), presets=presets)


# ======================================================================== Light Leaks
LEAKS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_l = aurea_layer_uv(uv); vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    float q_t = aurea.time.x * speed * 0.1 + evolution;
    vec3 q_acc = vec3(0.0);
    vec3 q_cols[3] = vec3[3](color1.rgb, color2.rgb, color3.rgb);
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_fi = float(q_i);
        vec2 q_c = vec2(0.5) + vec2(q_fbm(vec3(q_t * 0.4, q_fi * 5.1, seed), 2, 0.5, 2.0), q_fbm(vec3(q_t * 0.35, q_fi * 9.3 + 2.0, seed), 2, 0.5, 2.0)) * 0.9;
        q_c.x = mix(q_c.x, q_fi < 1.5 ? 0.0 : 1.0, edgeBias * 0.01);
        vec2 q_d = (q_l - q_c) * q_a;
        float q_w = q_fbm(vec3(q_d * 2.5 / max(scale * 0.01, 0.05), q_t + q_fi), 4, 0.5, 2.0) * 0.35;
        float q_r = length(q_d) + q_w;
        float q_b = exp(-q_r * q_r / pow(0.35 * size * 0.01, 2.0));
        q_acc += q_cols[q_i] * q_b;
    }
    q_acc *= intensity * 0.01;
    float q_fl = 1.0 + flicker * 0.01 * (q_noise(vec3(aurea.time.x * 8.0, 2.0, seed)) * 0.5);
    q_acc *= q_fl;
    if (leaksOnly > 0.5) return vec4(q_acc, clamp(gx_mx(q_acc), 0.0, 1.0));
    vec3 q_o = int(compMode + 0.5) == 0 ? q_s.rgb + q_acc - q_s.rgb * clamp(q_acc, 0.0, 1.0) : q_s.rgb + q_acc;
    return vec4(q_o, max(q_s.a, clamp(gx_mx(q_acc), 0.0, 1.0)));
}
"""


def light_leaks():
    p = [C("color1", "Color 1", "#FF5A1E"), C("color2", "Color 2", "#FFB432"), C("color3", "Color 3", "#FF2A6A"),
         F("intensity", "Intensity", 55, 0, 500), F("size", "Size", 100, 10, 400), F("scale", "Turbulence Scale", 100, 10, 500),
         F("edgeBias", "Edge Bias", 60, 0, 100), F("speed", "Speed", 3, 0, 50), F("evolution", "Evolution", 0, -1000, 1000),
         F("flicker", "Flicker", 10, 0, 100), F("seed", "Random Seed", 1, 0, 1000),
         E("compMode", "Composite", ["Screen", "Add"], 0), B("leaksOnly", "Leaks Only", False)]
    presets = [{"id": "warm", "name": "Warm Burn", "set": {}},
               {"id": "cool", "name": "Cool Leak", "set": {"color1": "#3A7BFF", "color2": "#7AE0FF", "color3": "#B05AFF"}},
               {"id": "pastel", "name": "Pastel", "set": {"color1": "#FFB0C8", "color2": "#FFE6A0", "color3": "#B8E0FF",
                                                          "intensity": 50}}]
    return fx("light-leaks", "GX Light Leaks", "Red Giant Universe Light Leaks", "Light",
              "Animated organic light leaks: three turbulent colour blooms drifting with fractal paths, edge bias, "
              "flicker and screen / add composite.", p, G().final(LEAKS), presets=presets)


# ======================================================================== Toonit
TOON = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_b = texture(tb2, uv);
    vec3 q_c = q_tosrgb(clamp(aurea_unpremultiply(q_b).rgb, 0.0, 1.0));
    float q_lv = max(levels, 2.0);
    vec3 q_h = cc_rgb2hsv(q_c);
    float q_v = floor(q_h.z * q_lv + 0.5) / q_lv;
    q_v = mix(q_h.z, q_v, posterize * 0.01);
    q_h.y = clamp(q_h.y * saturation * 0.01, 0.0, 1.0);
    vec3 q_t = cc_hsv2rgb(vec3(q_h.x, q_h.y, q_v));
    // ink lines: Sobel on the smoothed luminance
    vec2 q_e = aurea_px_to_uv(vec2(lineWidth * aurea.layer.x / 1920.0 + 0.5));
    float q_l[9];
    for (int q_i = 0; q_i < 9; ++q_i) {
        vec2 q_o = vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * q_e;
        q_l[q_i] = gx_l(q_tosrgb(clamp(texture(tb2, uv + q_o).rgb, 0.0, 1.0)));
    }
    float q_gx = q_l[2] + 2.0 * q_l[5] + q_l[8] - q_l[0] - 2.0 * q_l[3] - q_l[6];
    float q_gy = q_l[6] + 2.0 * q_l[7] + q_l[8] - q_l[0] - 2.0 * q_l[1] - q_l[2];
    float q_g = length(vec2(q_gx, q_gy));
    float q_ink = smoothstep(lineThreshold * 0.01, lineThreshold * 0.01 + 0.08 + lineSoft * 0.002, q_g) * lineAmount * 0.01;
    q_t = mix(q_t, lineColor.rgb, q_ink);
    vec3 q_o = mix(q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0)), q_t, mixAmt * 0.01);
    return vec4(q_tolin(q_o) * q_s.a, q_s.a);
}
"""


def toonit():
    g = G()
    g.add(bilateral("aurea_source", f"smoothAmt * {K} + 0.5", "detail * 0.01 + 0.02"), "tb1", 1.0)
    g.add(bilateral("tb1", f"smoothAmt * 1.6 * {K} + 0.5", "detail * 0.01 + 0.02"), "tb2", 1.0, ["tb1"])
    passes = g.final(TOON, ["tb2"])
    p = [F("smoothAmt", "Smoothness", 6, 0, 60), F("detail", "Color Tolerance", 12, 0, 100),
         F("levels", "Color Levels", 6, 2, 32), F("posterize", "Posterize Amount", 80, 0, 100),
         F("saturation", "Saturation", 120, 0, 300),
         F("lineAmount", "Line Amount", 100, 0, 100), F("lineWidth", "Line Width", 1.5, 0, 20),
         F("lineThreshold", "Line Threshold", 15, 0, 100), F("lineSoft", "Line Softness", 20, 0, 100),
         C("lineColor", "Line Color", "#101010"), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "comic", "name": "Comic", "set": {"levels": 4, "lineWidth": 2.5, "saturation": 150}},
               {"id": "anime", "name": "Cel Shade", "set": {"levels": 3, "smoothAmt": 10, "lineWidth": 1.2}},
               {"id": "soft", "name": "Soft Paint", "set": {"lineAmount": 30, "levels": 10, "smoothAmt": 14}}]
    return fx("toonit", "GX Toonit", "Red Giant Universe Toonit", "Stylize",
              "Cartoon rendering: two-pass edge-preserving bilateral smoothing, value posterisation in HSV, "
              "saturation and Sobel ink lines with width, threshold, softness and colour.", p, passes, presets=presets)


# ======================================================================== Long Shadow
LONG = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_dir = aurea_px_to_uv(vec2(cos(angle), sin(angle)));
    float q_L = shadowLen * q_k;
    float q_a = 0.0; float q_hit = 1.0;
    for (int q_i = 1; q_i <= 64; ++q_i) {
        float q_t = pow(float(q_i) / 64.0, 1.5) * q_L;
        float q_v = texture(aurea_source, uv - q_dir * q_t).a;
        float q_f = mix(1.0, 1.0 - q_t / max(q_L, 1.0), fade * 0.01);
        if (q_v * q_f > q_a) { q_a = q_v * q_f; q_hit = q_t / max(q_L, 1.0); }
    }
    vec3 q_c = mix(shadowColor.rgb, shadowColor2.rgb, gradientOn > 0.5 ? q_hit : 0.0);
    vec4 q_sh = vec4(q_c, 1.0) * q_a * opacity * 0.01;
    if (shadowOnly > 0.5) return q_sh * (1.0 - q_s.a);
    return q_s + q_sh * (1.0 - q_s.a);
}
"""


def long_shadow():
    p = [A("angle", "Direction", 45), F("shadowLen", "Length", 400, 0, 5000), C("shadowColor", "Color", "#000000"),
         B("gradientOn", "Gradient Along Shadow", False), vis(C("shadowColor2", "End Color", "#404040"), "gradientOn", True),
         F("opacity", "Opacity", 40, 0, 100), F("fade", "Fade", 100, 0, 100), B("shadowOnly", "Shadow Only", False)]
    presets = [{"id": "flat", "name": "Flat Design", "set": {"fade": 0, "opacity": 25}},
               {"id": "fade", "name": "Fading", "set": {"fade": 100, "opacity": 50}}]
    return fx("long-shadow", "GX Long Shadow", "Red Giant Universe Long Shadow", "Stylize",
              "Flat-design long shadow of the layer alpha marched 64 steps along a direction, with length, fade, a "
              "colour gradient along the shadow and shadow-only output.", p, G().final(LONG), presets=presets)


# ======================================================================== Swish Pan (transition)
SWISH = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_c = clamp(completion * 0.01, 0.0, 1.0);
    float q_e = q_c * q_c * (3.0 - 2.0 * q_c);
    vec2 q_dir = vec2(cos(angle), sin(angle));
    float q_blur = sin(q_c * 3.14159265) * blurAmount * q_k;
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) / 23.0 - 0.5);
        vec2 q_o = q_dir * q_t * q_blur / aurea.layer.xy;
        vec2 q_pa = q_l + q_dir * q_e * vec2(1.0, aurea.layer.x / aurea.layer.y) * travel * 0.01 * vec2(1.0) + q_o;
        vec2 q_pb = q_pa - q_dir * travel * 0.01;
        vec4 q_a = texture(aurea_source, aurea_uv_from_layer(fract(q_pa)));
        vec4 q_b = destLayer_connected ? texture(destLayer, fract(q_pb)) : vec4(0.0);
        float q_in = clamp((q_e - 0.5) * 8.0 + 0.5, 0.0, 1.0);
        q_acc += mix(q_a, q_b, q_in);
    }
    return q_acc / 24.0;
}
"""


def swish_pan():
    p = [F("completion", "Transition Completion", 0, 0, 100), LI("destLayer", "Incoming Layer"),
         A("angle", "Direction", 0), F("blurAmount", "Blur Amount", 600, 0, 5000), F("travel", "Travel", 100, 0, 300)]
    return fx("swish-pan", "GX Swish Pan", "Red Giant Universe Swish Pan", "Transition",
              "Whip-pan transition to an incoming layer: both images slide along a direction with heavy directional "
              "motion blur peaking mid-transition.", p, G().final(SWISH))


EFFECTS = [glitch(), datamosh(), vhs(), retrograde(), holomatrix(), pixel_sort(), point_zoom(), chromatic_glow(),
           unmult(), prism(), camera_shake(), light_leaks(), toonit(), long_shadow(), swish_pan()]
