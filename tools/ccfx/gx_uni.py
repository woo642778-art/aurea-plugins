"""GX Universe-style effects (independent counterparts of a selection of Red Giant Universe tools), v2.

The Universe catalogue changes between releases and no complete current list could be confirmed, so this module
covers well-known Universe tools by function. v2 rebuilds every tool as a multi-pass renderer:

  Glitch            two-scale block displacement, slice tears, wave, jitter, pixel stretch, RGB split, then a real
                    8x8 DCT codec pass (quantisation + coefficient-domain block corruption), mosaic blocks, colour
                    corruption, scan bars, interlace and noise.
  Datamosh          optical flow between the frame and its reference (previous output, or a previous-frame layer)
                    drives macroblock motion compensation of the stale image, P-frame residual bleed, intra refresh
                    and keyframes, then DCT compression.
  VHS               YIQ tape model: wobble, roll, tracking band, head switching, ghost echo, band-limited chroma with
                    delay line, luma bandwidth with peaking halo, streaky chroma noise, dropouts, lifted blacks.
  Retrograde        old film: softness, colour bleed, halation pyramid, gate weave and frame slip, faded print
                    curve, flicker, two-octave plate grain, shaped dust, hairs, scratches, rounded gate.
  Holomatrix        hologram with gradient tint, scanlines, interference band, ripple, glitch slices, Sobel alpha
                    edges, chromatic split, noise and a nine-level glow.
  Pixel Sort        threshold mask with random span breaks, span ends found per pixel (coarse march + bisection),
                    32 ranked samples with interpolation between order statistics.
  Point Zoom        three geometric radial chains (per-channel chromatic zoom), threshold rays, glow.
  Chromatic Glow    six spectral bands of a nine-level glow.
  Unmult            black to alpha.
  Prism             up to 64 jittered spectral samples with spectral weights.
  Camera Shake      smooth / jerky / jitter shake with motion blur.
  Light Leaks       domain-warped leak field at quarter resolution, softened, colour ramp with hot core, five
                    composite modes and highlight burn.
  Toonit            Kuwahara smoothing, XDoG ink, anti-aliased posterisation, toon / paint / comic / hatch / outline.
  Long Shadow       exact long shadow by thirteen doubling passes (up to 8191 px) with fade, gradient and softness.
  Swish Pan         whip-pan transition with two-pass centred motion blur and easing.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv, bloom_stack, radial_chain
from cx_film import FL, ART_FN, kuwahara, art_edges
from rx_motion import flow_graph, flow_params
from gx_jpeg import jpeg_graph
from gx_common import G, GL, fx, T_GRAIN, T_BN

K = "aurea.layer.x / 1920.0"


# ======================================================================== Glitch
GLI = r"""
float gg_h(vec3 q_p) { return q_hash3(q_p).x; }
float gg_tick() { return floor(aurea.time.x * max(glitchRate, 0.01)) + seed * 17.0; }
float gg_amt() {
    float q_on = gg_h(vec3(gg_tick(), 1.0, 3.0)) < frequency * 0.01 ? 1.0 : 0.0;
    return amount * 0.01 * mix(q_on, 1.0, steady * 0.01);
}
// primary glitch block of layer px q_px: x = selected, yzw = random values of the block
vec4 gg_block(vec2 q_px) {
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_bs = vec2(blockW, blockH) * q_k + 1.0;
    vec3 q_h = q_hash3(vec3(floor(q_px / q_bs), gg_tick()));
    return vec4(step(1.0 - blockAmt * 0.01 * gg_amt(), q_h.x), q_h.y, q_h.z, fract(q_h.x * 7.31 + q_h.y * 3.17));
}
"""
GL_DISP = GLI + r"""
vec4 gg_tap(vec2 q_p) {
    vec2 q_l = q_p / aurea.layer.xy;
    int q_e = int(edgeMode + 0.5);
    if (q_e == 1) q_l = fract(q_l);
    else if (q_e == 2) q_l = clamp(q_l, 0.0, 1.0);
    else if (any(lessThan(q_l, vec2(0.0))) || any(greaterThan(q_l, vec2(1.0)))) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(q_l));
}
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_t = gg_tick(); float q_amt = gg_amt();
    vec2 q_px = gx_px(uv);
    vec4 q_b = gg_block(q_px);
    vec2 q_d = vec2(0.0);
    if (q_b.x > 0.5) q_d += (q_b.yz - 0.5) * vec2(dispX, dispY) * q_k;
    // secondary fine blocks
    vec2 q_bs2 = vec2(blockW, blockH) * q_k * 0.31 + 1.0;
    vec3 q_h2 = q_hash3(vec3(floor(q_px / q_bs2) + 57.0, q_t));
    if (q_h2.x > 1.0 - blockAmt * 0.006 * q_amt) q_d += (q_h2.yz - 0.5) * vec2(dispX, dispY) * q_k * 0.5;
    // slice tears
    float q_row = floor(q_px.y / max(sliceH * q_k, 1.0));
    if (gg_h(vec3(q_row, q_t, 7.0)) > 1.0 - sliceAmt * 0.01 * q_amt)
        q_d.x += (gg_h(vec3(q_row, q_t, 9.0)) - 0.5) * sliceShift * q_k;
    // sine wave and scanline jitter
    q_d.x += sin(q_px.y / max(waveLen * q_k, 1.0) * 6.2831853 + aurea.time.x * 9.0) * waveAmp * q_k * q_amt;
    q_d.x += (gg_h(vec3(floor(q_px.y), q_t, 4.0)) - 0.5) * jitter * q_k * q_amt;
    vec2 q_sp = q_px - q_d;
    // pixel stretch: chosen blocks repeat their first column
    if (q_b.x > 0.5 && q_b.w < stretch * 0.01) {
        float q_bw = blockW * q_k + 1.0;
        q_sp.x = floor(q_px.x / q_bw) * q_bw - q_d.x;
    }
    vec2 q_ca = vec2(cos(splitAngle), sin(splitAngle)) * rgbSplit * q_k * (0.35 + q_amt) * (q_b.x > 0.5 ? 2.0 : 1.0);
    vec4 q_c = gg_tap(q_sp);
    return vec4(gg_tap(q_sp + q_ca).r, q_c.g, gg_tap(q_sp - q_ca).b, q_c.a);
}
"""
GL_FINAL = GLI + r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_t = gg_tick(); float q_amt = gg_amt();
    vec2 q_px = gx_px(uv);
    vec4 q_b = gg_block(q_px);
    bool q_jp = compression > 0.0;
    vec4 q_c = q_jp ? texture(JPG, uv) : texture(gd, uv);
    if (q_b.x > 0.5 && q_b.y < pixelate * 0.01) {
        float q_ps = max(pixelSize * q_k, 1.0);
        vec2 q_q = aurea_uv_from_layer((floor(q_px / q_ps) + 0.5) * q_ps / aurea.layer.xy);
        q_c = q_jp ? texture(JPG, q_q) : texture(gd, q_q);
    }
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_o = q_u.rgb;
    if (q_b.x > 0.5 && q_b.z < colorCorrupt * 0.01) {
        int q_m = int(q_b.w * 5.0);
        vec3 q_e = q_tosrgb(clamp(q_o, 0.0, 1.0));
        if (q_m == 0) q_o = q_o.gbr;
        else if (q_m == 1) q_o = q_tolin(1.0 - q_e);
        else if (q_m == 2) q_o = q_tolin(floor(q_e * 3.0 + 0.5) / 3.0);
        else if (q_m == 3) q_o = q_o.bgr;
        else q_o = vec3(0.2, 1.0, 0.45) * dot(q_o, vec3(0.3333));
    }
    float q_rb = floor(q_px.y / max(8.0 * q_k, 1.0));
    if (gg_h(vec3(q_rb, q_t, 11.0)) < scanBars * 0.003 * q_amt) q_o = mix(q_o, vec3(dot(q_o, vec3(0.3333)) + 0.35), 0.6);
    float q_line = mod(floor(q_px.y / max(q_k * 2.0, 1.0)), 2.0);
    q_o *= 1.0 - interlace * 0.01 * q_line * 0.5 * (0.3 + q_amt);
    if (noise > 0.0) q_o += (gg_h(vec3(floor(q_px), q_t * 3.1)) - 0.5) * noise * 0.01 * q_amt;
    return vec4(max(q_o, 0.0) * q_u.a, q_u.a);
}
"""


def glitch():
    g = G()
    g.add(GL_DISP, "gd", 1.0)
    jp = jpeg_graph(g, "gj", "gd", active="compression > 0.0", block="compressBlock",
                    quality="mix(96.0, 1.0, sqrt(compression * 0.01) * (0.35 + 0.65 * gg_amt()))",
                    corrupt="corrupt * 0.01 * gg_amt() * 0.6", seed="gg_tick()", prelude=GLI)
    passes = g.final(GL_FINAL.replace("JPG", jp), ["gd", jp])
    p = [F("amount", "Amount", 60, 0, 100), F("frequency", "Frequency", 60, 0, 100), F("glitchRate", "Glitch Rate", 12, 0.1, 60),
         F("steady", "Steady Glitch", 0, 0, 100), F("seed", "Random Seed", 1, 0, 1000),
         F("blockAmt", "Block Amount", 40, 0, 100), F("blockW", "Block Width", 120, 2, 2000), F("blockH", "Block Height", 40, 2, 2000),
         F("dispX", "Block Displace X", 120, 0, 2000), F("dispY", "Block Displace Y", 10, 0, 2000),
         F("stretch", "Pixel Stretch", 25, 0, 100),
         F("sliceAmt", "Slice Amount", 30, 0, 100), F("sliceH", "Slice Height", 12, 1, 500), F("sliceShift", "Slice Shift", 200, 0, 4000),
         F("waveAmp", "Wave Amplitude", 0, 0, 500), F("waveLen", "Wave Length", 120, 2, 4000),
         F("jitter", "Scanline Jitter", 6, 0, 200), F("rgbSplit", "RGB Split", 8, 0, 200), A("splitAngle", "RGB Split Angle", 0),
         F("compression", "Compression Artifacts", 45, 0, 100), F("compressBlock", "Macroblock Scale", 2, 1, 32),
         F("corrupt", "Block Corruption", 35, 0, 100),
         F("colorCorrupt", "Color Corruption", 30, 0, 100), F("pixelate", "Pixelate Blocks", 15, 0, 100),
         F("pixelSize", "Pixelate Size", 24, 2, 400),
         F("scanBars", "Scan Bars", 20, 0, 100), F("interlace", "Interlace", 20, 0, 100), F("noise", "Noise", 20, 0, 100),
         E("edgeMode", "Edges", ["Transparent", "Wrap", "Clamp"], 1)]
    presets = [{"id": "soft", "name": "Soft Digital", "set": {"amount": 30, "blockAmt": 15, "colorCorrupt": 0, "corrupt": 10}},
               {"id": "heavy", "name": "Heavy Corruption", "set": {"amount": 100, "frequency": 90, "blockAmt": 70,
                                                                   "colorCorrupt": 70, "corrupt": 80, "compression": 80}},
               {"id": "signal", "name": "Signal Loss", "set": {"sliceAmt": 70, "jitter": 30, "blockAmt": 5, "interlace": 60,
                                                               "compression": 0}},
               {"id": "codec", "name": "Codec Breakdown", "set": {"compression": 95, "compressBlock": 4, "corrupt": 60,
                                                                  "blockAmt": 25, "rgbSplit": 2}},
               {"id": "stretch", "name": "Pixel Drag", "set": {"stretch": 90, "blockAmt": 50, "blockH": 18, "blockW": 400}},
               {"id": "rgb", "name": "RGB Shift Only", "set": {"blockAmt": 0, "sliceAmt": 0, "jitter": 0, "rgbSplit": 30,
                                                               "colorCorrupt": 0, "interlace": 0, "noise": 0, "compression": 0}}]
    return fx("glitch", "GX Glitch", "Red Giant Universe Glitch", "Stylize",
              "Digital corruption: two-scale block displacement, slice tears, wave, jitter, pixel stretch and RGB split, "
              "followed by a real 8x8 DCT codec with quality, macroblock scale and coefficient-domain block "
              "corruption, then mosaic blocks, colour corruption, scan bars, interlace and noise.",
              p, passes, presets=presets)


# ======================================================================== Datamosh
DM_REF = r"""
vec4 dm_ref(vec2 q_u) {
    if (refMode > 0.5 && prevLayer_connected) return texture(prevLayer, aurea_layer_uv(q_u));
#ifdef AUREA_HISTORY
    return texture(aurea_history, q_u);
#else
    return texture(aurea_source, q_u);
#endif
}
"""
DM_MOSH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
#ifdef AUREA_HISTORY
    float q_k = aurea.layer.x / 1920.0;
    float q_fr = floor(aurea.time.x * max(frameRate, 1.0) + 1e-3);
    float q_ki = max(keyInterval, 1.0);
    if (iFrameReset > 0.5 && mod(q_fr, q_ki) < 0.5) return q_s;
    vec2 q_px = gx_px(uv);
    float q_bs = max(blockSize * q_k, 2.0);
    vec2 q_b = floor(q_px / q_bs);
    vec2 q_bc = aurea_uv_from_layer((q_b + 0.5) * q_bs / aurea.layer.xy);
    vec2 q_v = mix(texture(FLOW, uv).rg, texture(FLOW, q_bc).rg, blockiness * 0.01);
    vec3 q_r = q_hash3(vec3(q_b, seed + floor(q_fr / q_ki)));
    q_v = q_v * motionAmp + (q_r.xy - 0.5) * drift * q_k;
    vec2 q_mv = aurea_px_to_uv(q_v);
    vec4 q_p = texture(aurea_history, q_clampl(uv + q_mv));
    // block-level prediction error decides intra refresh
    float q_e = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_o = aurea_px_to_uv((vec2(float(q_i - (q_i / 2) * 2), float(q_i / 2)) - 0.5) * 0.5 * q_bs);
        q_e += length(texture(aurea_source, q_bc + q_o).rgb - texture(aurea_history, q_clampl(q_bc + q_o + q_mv)).rgb);
    }
    q_e *= 0.25;
    float q_hold = step(q_r.z, mosh * 0.01);
    float q_keep = 1.0 - smoothstep(refresh * 0.01, refresh * 0.01 + 0.1, q_e * (1.0 - bleed * 0.01));
    float q_m = clamp(q_hold * q_keep, 0.0, 1.0);
    vec4 q_o = mix(q_s, q_p, q_m);
    // P-frame residual: the new frame's motion-compensated difference leaks into held blocks
    q_o.rgb += (q_s.rgb - texture(aurea_source, q_clampl(uv + q_mv)).rgb) * residual * 0.01 * q_m;
    return max(q_o, vec4(0.0));
#else
    return q_s;
#endif
}
"""
DM_FINAL = r"""
vec4 aurea_main(vec2 uv) { return compression > 0.0 ? texture(JPG, uv) : texture(dmm, uv); }
"""


def datamosh():
    g = G()
    fl = flow_graph(g, "dmf", "dm_ref(q_u)")
    g.add(DM_MOSH.replace("FLOW", fl), "dmm", 1.0, [fl])
    jp = jpeg_graph(g, "dj", "dmm", active="compression > 0.0", block="compressBlock",
                    quality="mix(96.0, 2.0, compression * 0.01)", corrupt="0.0")
    passes = g.final(DM_FINAL.replace("JPG", jp), ["dmm", jp])
    for ps in passes:
        ps["body"] = DM_REF + ps["body"]
    p = [F("mosh", "Mosh Amount", 85, 0, 100), F("blockSize", "Macroblock Size", 16, 2, 256),
         F("blockiness", "Block Motion", 70, 0, 100), F("motionAmp", "Motion Amplify", 1.2, 0, 10),
         F("drift", "Block Drift", 3, 0, 200), F("residual", "P-Frame Residual", 35, 0, 200),
         F("bleed", "Bleed", 60, 0, 100), F("refresh", "Refresh Threshold", 30, 0, 100),
         F("keyInterval", "Keyframe Interval (frames)", 240, 1, 2000), B("iFrameReset", "Reset on Keyframe", True),
         F("frameRate", "Frame Rate", 30, 1, 120), F("compression", "Compression", 40, 0, 100),
         F("compressBlock", "Compression Block Scale", 2, 1, 16), F("seed", "Random Seed", 1, 0, 1000),
         E("refMode", "Motion Reference", ["Previous Output", "Previous Frame Layer"], 0),
         vis(LI("prevLayer", "Previous Frame Layer"), "refMode", 1)] + flow_params(48)
    presets = [{"id": "melt", "name": "Melt", "set": {"mosh": 100, "bleed": 90, "drift": 1, "residual": 60}},
               {"id": "bloom", "name": "Pixel Bloom", "set": {"motionAmp": 2.5, "residual": 120, "blockiness": 90}},
               {"id": "blocks", "name": "Blocky", "set": {"blockSize": 48, "drift": 20, "compression": 80, "compressBlock": 4}},
               {"id": "subtle", "name": "Subtle Smear", "set": {"mosh": 40, "refresh": 50, "compression": 20}}]
    return fx("datamosh", "GX Datamosh", "Red Giant Universe Datamosh", "Stylize",
              "Compression datamosh: optical flow between the frame and its reference drives macroblock motion "
              "compensation of the stale image, with P-frame residual bleed, intra refresh threshold, keyframe "
              "interval and DCT compression. The reference is the previous output (sequential playback) or a "
              "layer holding the previous frame.", p, passes, uses=["history"], presets=presets)


# ======================================================================== VHS
VH_COM = r"""
vec3 vh_yiq(vec3 q_c) { return mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312) * q_c; }
vec3 vh_rgb(vec3 q_c) { return mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703) * q_c; }
float vh_fr() { return floor(aurea.time.x * 29.97 + 1e-3); }
float vh_band(float q_y) {
    float q_d = abs(q_y - fract(aurea.time.x * trackingSpeed * 0.1 + seed * 0.37)); q_d = min(q_d, 1.0 - q_d);
    return 1.0 - smoothstep(0.0, 0.02 + trackingWidth * 0.002, q_d);
}
"""
VH_W = VH_COM + r"""
vec4 vh_tap(vec2 q_p) {
    vec2 q_l = q_p / aurea.layer.xy; q_l = vec2(clamp(q_l.x, 0.0, 1.0), fract(q_l.y));
    return texture(aurea_source, aurea_uv_from_layer(q_l));
}
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv); vec2 q_l = aurea_layer_uv(uv);
    float q_t = aurea.time.x; float q_fr = vh_fr();
    float q_roll = rollSpeed * q_t * 0.05 + (q_hash3(vec3(q_fr, 3.0, seed)).x - 0.5) * vJitter * 0.0015;
    float q_wb = q_noise(vec3(q_px.y * 0.004 / q_k, q_t * 1.3, seed)) * wobble * q_k
               + q_noise(vec3(q_px.y * 0.05 / q_k, q_t * 7.0, seed + 3.0)) * wobble * 0.25 * q_k;
    float q_band = vh_band(q_l.y);
    q_wb += q_band * trackingNoise * 0.01 * q_k * (q_hash3(vec3(floor(q_px.y / max(q_k, 0.5)), q_fr, 2.0)).x - 0.5) * 60.0;
    float q_hs = smoothstep(1.0 - headSwitch * 0.0006, 1.0, q_l.y);
    q_wb += q_hs * q_hs * 40.0 * q_k * (0.6 + q_hash3(vec3(floor(q_px.y / max(q_k, 0.5)), q_fr, 5.0)).x);
    vec2 q_p = vec2(q_px.x - q_wb, q_px.y + q_roll * aurea.layer.y);
    vec4 q_s = vh_tap(q_p);
    vec3 q_y = vh_yiq(q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0)));
    if (ghost > 0.0) {
        vec4 q_g = vh_tap(q_p - vec2(ghostOff * q_k, 0.0));
        q_y.x += (vh_yiq(q_tosrgb(clamp(aurea_unpremultiply(q_g).rgb, 0.0, 1.0))).x - q_y.x) * ghost * 0.005;
    }
    return vec4(q_y, q_s.a);
}
"""
VH_C = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_sg = max(chromaBleed * q_k, 0.5);
    vec2 q_st = aurea_px_to_uv(vec2(q_sg / 6.0, 0.0)); vec2 q_sh = aurea_px_to_uv(vec2(chromaShift * q_k, 0.0));
    vec2 q_vy = aurea_px_to_uv(vec2(0.0, 2.0 * q_k + 1.0));
    vec2 q_acc = vec2(0.0); float q_ws = 0.0;
    for (int q_i = -12; q_i <= 12; ++q_i) {
        float q_w = exp(-float(q_i * q_i) / 72.0);
        vec2 q_u = uv + q_sh + q_st * float(q_i);
        q_acc += mix(texture(vw, q_u).yz, texture(vw, q_u - q_vy).yz, chromaDelay * 0.005) * q_w; q_ws += q_w;
    }
    return vec4(0.0, q_acc / q_ws, 1.0);
}
"""
VH_L = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_s1 = max(lumaBlur * q_k, 0.35); float q_s2 = q_s1 * 3.0;
    vec2 q_st = aurea_px_to_uv(vec2(q_s2 * 3.0 / 8.0, 0.0)); float q_sp = q_s2 * 3.0 / 8.0;
    float q_a = 0.0; float q_wa = 0.0; float q_b = 0.0; float q_wb = 0.0;
    for (int q_i = -8; q_i <= 8; ++q_i) {
        float q_x = float(q_i) * q_sp;
        float q_y = texture(vw, uv + q_st * float(q_i)).r;
        float q_w1 = exp(-q_x * q_x / (2.0 * q_s1 * q_s1)); float q_w2 = exp(-q_x * q_x / (2.0 * q_s2 * q_s2));
        q_a += q_y * q_w1; q_wa += q_w1; q_b += q_y * q_w2; q_wb += q_w2;
    }
    q_a /= q_wa; q_b /= q_wb;
    return vec4(q_a + (q_a - q_b) * sharpenHalo * 0.02, 0.0, 0.0, 1.0);
}
"""
VH_FINAL = VH_COM + r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv); vec2 q_l = aurea_layer_uv(uv); float q_fr = vh_fr();
    float q_Y = texture(vl, uv).r; vec2 q_iq = q_up(vc, uv).yz;
    q_Y += (q_hash3(vec3(q_px, q_fr)).x - 0.5) * lumaNoise * 0.005;
    float q_ln = floor(q_px.y / max(q_k, 0.5)) * 0.93;
    q_iq += vec2(q_noise(vec3(q_px.x * 0.03 / q_k, q_ln, q_fr * 1.7)), q_noise(vec3(q_px.x * 0.03 / q_k + 40.0, q_ln, q_fr * 1.7)))
          * chromaNoise * 0.0015;
    // dropouts
    float q_row = floor(q_px.y / max(q_k * 1.5, 0.75));
    vec3 q_dh = q_hash3(vec3(q_row, q_fr, 13.0));
    if (q_dh.x < dropouts * 0.0015) {
        float q_d = (q_px.x - q_dh.y * aurea.layer.x) / ((20.0 + q_dh.z * 220.0) * q_k);
        float q_w = smoothstep(0.0, 0.1, q_d) * (1.0 - smoothstep(0.6, 1.0, q_d));
        q_Y = mix(q_Y, 0.95, q_w); q_iq *= 1.0 - q_w;
    }
    // tracking snow and head switching
    float q_band = vh_band(q_l.y);
    float q_sn = step(1.0 - q_band * trackingNoise * 0.006, q_hash3(vec3(floor(q_px * vec2(0.08, 1.0) / q_k), q_fr)).x);
    q_Y = mix(q_Y, 0.9, q_sn);
    float q_hs = smoothstep(1.0 - headSwitch * 0.0006, 1.0, q_l.y);
    q_Y += q_hs * (q_hash3(vec3(q_px * 0.5, q_fr)).x - 0.5) * 0.4; q_iq *= 1.0 - q_hs * 0.6;
    // tape levels
    q_Y = blackLevel * 0.001 + q_Y * (1.0 - blackLevel * 0.001);
    q_Y = q_Y > 0.85 ? 0.85 + (1.0 - exp(-(q_Y - 0.85) * 4.0)) * 0.15 : q_Y;
    q_iq *= saturation * 0.01;
    vec3 q_c = vh_rgb(vec3(q_Y, q_iq));
    q_c = mix(q_c, q_c * vec3(1.04, 0.98, 1.1) + vec3(0.0, 0.01, 0.02), tint * 0.01);
    q_c *= 1.0 - scanlines * 0.005 * (1.0 - cos(q_px.y / max(q_k * 2.0, 0.5) * 3.14159));
    vec2 q_v = q_l - 0.5; q_c *= 1.0 - vignette * 0.02 * dot(q_v, q_v);
    float q_a = texture(vw, uv).a;
    return vec4(q_tolin(clamp(q_c, 0.0, 1.0)) * q_a, q_a);
}
"""


def vhs():
    g = G()
    g.add(VH_W, "vw", 1.0)
    g.add(VH_C, "vc", 0.5, ["vw"])
    g.add(VH_L, "vl", 1.0, ["vw"])
    passes = g.final(VH_FINAL, ["vl", "vc", "vw"])
    p = [F("chromaBleed", "Chroma Bleed", 12, 0, 100), F("chromaShift", "Chroma Shift", 4, -50, 50),
         F("chromaDelay", "Chroma Delay Line", 50, 0, 100), F("lumaBlur", "Luma Softness", 1.2, 0, 10),
         F("sharpenHalo", "Sharpening Halo", 40, 0, 200), F("ghost", "Ghosting", 15, 0, 100), F("ghostOff", "Ghost Offset", 14, 0, 200),
         F("wobble", "Wobble", 2, 0, 50), F("rollSpeed", "Vertical Roll", 0, -50, 50), F("vJitter", "Vertical Jitter", 10, 0, 100),
         F("trackingNoise", "Tracking Noise", 30, 0, 100), F("trackingSpeed", "Tracking Speed", 1, 0, 20),
         F("trackingWidth", "Tracking Band Width", 10, 0, 100), F("headSwitch", "Head Switching", 25, 0, 100),
         F("lumaNoise", "Luma Noise", 10, 0, 100), F("chromaNoise", "Chroma Noise", 30, 0, 100), F("dropouts", "Dropouts", 20, 0, 100),
         F("blackLevel", "Black Level Lift", 40, 0, 200), F("saturation", "Saturation", 85, 0, 200), F("tint", "Tape Tint", 40, 0, 100),
         F("scanlines", "Scanlines", 15, 0, 100), F("vignette", "Vignette", 25, 0, 100), F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "clean", "name": "Clean Tape", "set": {"trackingNoise": 5, "headSwitch": 10, "lumaNoise": 4, "dropouts": 3}},
               {"id": "worn", "name": "Worn Tape", "set": {"trackingNoise": 70, "wobble": 6, "chromaBleed": 25, "lumaNoise": 25,
                                                          "dropouts": 70, "ghost": 30}},
               {"id": "cam", "name": "Home Camcorder", "set": {"saturation": 110, "sharpenHalo": 90, "chromaShift": 6}},
               {"id": "nth", "name": "Nth Generation Dub", "set": {"chromaBleed": 40, "lumaBlur": 2.5, "ghost": 45,
                                                                   "saturation": 60, "blackLevel": 100, "chromaNoise": 70}},
               {"id": "roll", "name": "Rolling Picture", "set": {"rollSpeed": 4, "vJitter": 40, "trackingNoise": 50}}]
    return fx("vhs", "GX VHS", "Red Giant Universe VHS", "Stylize",
              "Videotape model in YIQ: wobble, vertical roll and jitter, tracking band, head switching and ghost echo, "
              "band-limited chroma with shift and delay line, luma bandwidth with peaking halo, streaky chroma noise, "
              "dropouts, lifted blacks with soft white clip, tint, scanlines and vignette.", p, passes, presets=presets)


# ======================================================================== Retrograde
RT_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = smoothstep(halThresh * 0.01, halThresh * 0.01 + 0.25, gx_l(aurea_unpremultiply(q_s).rgb));
    return q_s * q_k;
}
"""
RETRO = r"""
float rt_box(vec2 q_p, vec2 q_b, float q_r) { vec2 q_q = abs(q_p) - q_b + q_r; return length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) - q_r; }
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_t = aurea.time.x; float q_f = floor(q_t * max(fps, 1.0) + 1e-3);
    vec2 q_w = vec2(q_noise(vec3(q_t * 1.3, 1.0, seed)), q_noise(vec3(q_t * 1.1, 5.0, seed))) * weave * q_k
             + (q_hash3(vec3(q_f, 3.0, seed)).xy - 0.5) * jitter * q_k;
    float q_slip = 0.0;
    vec3 q_sh = q_hash3(vec3(floor(q_f / 6.0), 11.0, seed));
    if (q_sh.x < frameSlip * 0.01) q_slip = (q_sh.y * 0.5 + 0.1) * aurea.layer.y * (1.0 - fract(q_f / 6.0));
    vec2 q_px = gx_px(uv) - q_w;
    float q_H = aurea.layer.y; float q_gap = 0.06 * q_H;
    float q_yy = mod(q_px.y + q_slip, q_H + q_gap);
    float q_bar = step(q_H, q_yy);
    vec2 q_u = aurea_uv_from_layer(vec2(q_px.x, min(q_yy, q_H - 0.5)) / aurea.layer.xy);
    vec2 q_cs = aurea_px_to_uv(vec2(colorBleed * q_k, colorBleed * q_k * 0.4));
    vec4 q_c = texture(RB, q_u);
    q_c.r = texture(RB, q_u + q_cs).r; q_c.b = texture(RB, q_u - q_cs).b;
    vec3 q_lin = aurea_unpremultiply(q_c).rgb + q_up(rhc, q_u).rgb * halation * 0.02 * halColor.rgb;
    vec3 q_e = q_tosrgb(clamp(q_lin, 0.0, 1.0));
    q_e = fadeBlack * 0.0025 + q_e * (1.0 - fadeBlack * 0.0025);
    q_e = mix(vec3(dot(q_e, vec3(0.3, 0.59, 0.11))), q_e, saturation * 0.01);
    q_e = mix(q_e, q_e * vec3(1.08, 0.97, 0.82) + vec3(0.04, 0.02, 0.0), warmth * 0.01);
    q_e = (q_e - 0.5) * (1.0 + contrast * 0.01) + 0.5;
    vec2 q_lp = gx_px(uv);
    q_e *= 1.0 + (q_hash3(vec3(q_f, 7.0, seed)).x - 0.5) * flicker * 0.01 + q_noise(vec3(q_lp * 0.002 / q_k, q_f * 0.3 + seed)) * flicker * 0.002;
    vec2 q_gp = q_lp / max(q_k, 1e-3) * (100.0 / max(grainSize, 1.0));
    vec2 q_go = q_hash3(vec3(q_f, 1.0, 1.0)).xy * 1024.0;
    float q_g = (texture(grainTex, (q_gp + q_go) / 1024.0).r - 0.5) + 0.5 * (texture(grainTex, (q_gp * 0.5 + q_go.yx) / 1024.0).g - 0.5);
    q_e += q_g * grain * 0.006 * (1.0 - abs(q_e - 0.5) * 1.2);
    // dust specks and hairs, new every frame
    vec2 q_dp = q_lp / q_k;
    for (int q_i = 0; q_i < 2; ++q_i) {
        float q_cell = q_i == 0 ? 90.0 : 260.0;
        vec2 q_ci = floor(q_dp / q_cell);
        vec3 q_h = q_hash3(vec3(q_ci, q_f * 1.7 + float(q_i) * 9.0 + seed));
        if (q_h.x < dust * 0.01 * (q_i == 0 ? 0.08 : 0.04)) {
            vec2 q_c0 = (q_ci + 0.2 + q_h.yz * 0.6) * q_cell;
            vec2 q_d = q_dp - q_c0;
            float q_sd;
            if (q_i == 0) {
                float q_r = (1.5 + q_h.y * 4.0) * (1.0 + 0.35 * q_noise(vec3(normalize(q_d + 1e-4) * 2.0, q_h.z * 9.0)));
                q_sd = length(q_d) - q_r;
            } else {
                float q_R = 30.0 + q_h.y * 80.0; vec2 q_cc = q_c0 + vec2(q_R, 0.0);
                vec2 q_dd = q_dp - q_cc; float q_an = atan(q_dd.y, q_dd.x) - 3.14159 - (q_h.z - 0.5) * 2.0;
                float q_da = abs(atan(sin(q_an), cos(q_an)));
                q_sd = q_da < 0.5 ? abs(length(q_dd) - q_R) - 0.6 : 1e3;
            }
            float q_cov = 1.0 - smoothstep(-0.7, 0.7, q_sd);
            q_e = mix(q_e, q_h.z > 0.7 ? vec3(0.95) : vec3(0.04), q_cov * 0.9);
        }
    }
    // scratches
    for (int q_i = 0; q_i < 3; ++q_i) {
        vec3 q_h = q_hash3(vec3(float(q_i), floor(q_t * 0.5 + float(q_i) * 0.37), seed + 21.0));
        if (q_h.x < scratches * 0.01) {
            float q_x = (q_h.y + q_noise(vec3(q_t * 0.7, float(q_i), seed)) * 0.02) * aurea.layer.x;
            float q_d = abs(q_lp.x - q_x) / q_k;
            float q_on = step(0.35, q_hash3(vec3(q_f, float(q_i), 4.0)).x) * smoothstep(-0.2, 0.3, q_noise(vec3(q_lp.y * 0.004 / q_k, q_f * 0.2, float(q_i))));
            q_e = mix(q_e, vec3(0.92), (1.0 - smoothstep(0.3, 1.2, q_d)) * q_on * 0.7);
        }
    }
    vec2 q_l = aurea_layer_uv(uv) - 0.5; vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    if (gateOn > 0.5) {
        float q_gd = rt_box(q_l * q_a, vec2(0.5, 0.5 * q_a.y) * (1.0 - gateSize * 0.006), gateRound * 0.001);
        q_e *= 1.0 - smoothstep(-gateSoft * 0.0005 - 0.0005, gateSoft * 0.0005 + 0.0005, q_gd);
    }
    q_e *= 1.0 - vignette * 0.025 * dot(q_l * q_a, q_l * q_a);
    q_e *= 1.0 - q_bar;
    float q_al = texture(aurea_source, uv).a;
    return vec4(q_tolin(clamp(q_e, 0.0, 1.0)) * q_al, q_al);
}
"""


def retrograde():
    g = G()
    rb = gauss_hv(g, "rb", "aurea_source", f"blur * {K}", 1.0)
    hg, hin = bloom_stack(g, "rh", RT_EX)
    g.add(hg + f"vec4 aurea_main(vec2 uv) {{ return rh_bloom(uv, max(halSize, 1.0) * {K}, 0.6); }}", "rhc", 0.5, hin)
    passes = g.final(RETRO.replace("RB", rb), [rb, "rhc"])
    p = [F("blur", "Softness", 1.2, 0, 30), F("colorBleed", "Color Bleed", 2, 0, 40),
         F("halation", "Halation", 40, 0, 300), F("halThresh", "Halation Threshold", 60, 0, 100),
         F("halSize", "Halation Size", 25, 1, 400), C("halColor", "Halation Color", "#FF5A28"),
         F("weave", "Gate Weave", 2, 0, 60), F("jitter", "Frame Jitter", 2, 0, 60), F("frameSlip", "Frame Slip", 0, 0, 100),
         F("fps", "Film Frame Rate", 18, 1, 60),
         F("saturation", "Saturation", 75, 0, 200), F("warmth", "Warmth", 50, 0, 100), F("contrast", "Contrast", 15, -100, 100),
         F("fadeBlack", "Faded Blacks", 30, 0, 100), F("flicker", "Flicker", 10, 0, 100),
         F("grain", "Grain", 40, 0, 100), F("grainSize", "Grain Size", 100, 20, 400),
         F("dust", "Dust", 25, 0, 100), F("scratches", "Scratches", 30, 0, 100),
         B("gateOn", "Film Gate", True), F("gateSize", "Gate Inset", 5, 0, 30), F("gateRound", "Gate Roundness", 40, 0, 100),
         F("gateSoft", "Gate Softness", 8, 0, 100), F("vignette", "Vignette", 40, 0, 100), F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "8mm", "name": "Home Movie 8mm", "set": {"blur": 2.5, "jitter": 6, "weave": 6, "grain": 70, "gateSize": 10,
                                                              "frameSlip": 5}},
               {"id": "16mm", "name": "16mm", "set": {"blur": 1, "jitter": 2, "grain": 45, "gateOn": False, "fps": 24}},
               {"id": "faded", "name": "Faded Print", "set": {"saturation": 45, "warmth": 80, "contrast": -10, "fadeBlack": 70}},
               {"id": "silent", "name": "Silent Era", "set": {"saturation": 0, "flicker": 45, "scratches": 80, "dust": 70,
                                                             "fps": 16, "weave": 8}},
               {"id": "hal", "name": "Halation Glow", "set": {"halation": 180, "halThresh": 45, "halSize": 40}}]
    return fx("retrograde", "GX Retrograde", "Red Giant Universe Retrograde", "Stylize",
              "Old small-gauge film: softness, colour bleed, halation from a nine-level glow, gate weave, frame jitter "
              "and frame slip, faded print curve, flicker, two-octave grain, shaped dust, hairs, scratches, rounded "
              "gate and vignette.", p, passes, textures=dict(T_GRAIN), presets=presets)


# ======================================================================== Holomatrix
HOLO_B = r"""
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0; float q_t = aurea.time.x;
    vec2 q_px = gx_px(uv);
    float q_row = floor(q_px.y / max(sliceH * q_k, 1.0)); float q_gt = floor(q_t * glitchRate);
    float q_off = q_hash3(vec3(q_row, q_gt, 3.0)).x > 1.0 - glitch * 0.01 ? (q_hash3(vec3(q_row, q_gt, 5.0)).x - 0.5) * sliceShift * q_k : 0.0;
    q_off += sin(q_px.y / max(rippleLen * q_k, 1.0) * 6.2831853 - q_t * rippleSpeed) * ripple * q_k;
    vec2 q_u = uv + aurea_px_to_uv(vec2(q_off, 0.0));
    vec4 q_s = texture(aurea_source, q_u);
    vec3 q_sc = aurea_unpremultiply(q_s).rgb;
    float q_l = clamp(gx_l(q_tosrgb(clamp(q_sc, 0.0, 1.0))), 0.0, 1.0);
    vec3 q_c = mix(colorDark.rgb, holoColor.rgb, smoothstep(0.0, 1.0, q_l)) * (0.3 + q_l * brightness * 0.01);
    q_c = mix(q_c, q_sc * holoColor.rgb * 1.5, keepColor * 0.01);
    float q_sl = 0.5 + 0.5 * sin((q_px.y / max(lineSpacing * q_k, 0.5) - q_t * lineSpeed) * 6.2831853);
    float q_scan = mix(1.0, smoothstep(0.15, 0.85, q_sl), lines * 0.01);
    float q_bp = fract(q_t * bandSpeed * 0.1);
    float q_dy = abs(aurea_layer_uv(uv).y - q_bp); q_dy = min(q_dy, 1.0 - q_dy);
    float q_band = exp(-q_dy * q_dy / 0.0016) * band * 0.01;
    vec2 q_e = aurea_px_to_uv(vec2(edgeWidth * q_k + 0.5));
    float q_a[9];
    for (int q_i = 0; q_i < 9; ++q_i) q_a[q_i] = texture(aurea_source, q_u + vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * q_e).a;
    float q_gx = q_a[2] + 2.0 * q_a[5] + q_a[8] - q_a[0] - 2.0 * q_a[3] - q_a[6];
    float q_gy = q_a[6] + 2.0 * q_a[7] + q_a[8] - q_a[0] - 2.0 * q_a[1] - q_a[2];
    float q_ed = clamp(length(vec2(q_gx, q_gy)) * 0.35, 0.0, 1.0);
    float q_fl = 1.0 - flicker * 0.006 * step(0.82, q_hash3(vec3(floor(q_t * 24.0), 1.0, 9.0)).x);
    float q_n = (q_hash3(vec3(floor(q_px / max(2.0 * q_k, 1.0)), floor(q_t * 24.0))).x - 0.5) * noise * 0.01;
    float q_al = q_s.a * q_scan * q_fl * (1.0 + q_band);
    vec3 q_o = (q_c * (1.0 + q_band * 2.0) + q_n) * q_al + holoColor.rgb * q_ed * edgeGlow * 0.01;
    vec2 q_ca = aurea_px_to_uv(vec2(chroma * q_k, 0.0));
    q_o += vec3(texture(aurea_source, q_u + q_ca).a, 0.0, texture(aurea_source, q_u - q_ca).a) * holoColor.rgb * 0.35 * chromaAmt * 0.01 * (1.0 - q_s.a * 0.5);
    if (gridAmt > 0.0) {
        float q_gs = max(gridSize * q_k, 2.0);
        float q_gr = 1.0 - smoothstep(0.0, 1.2, min(mod(q_px.x, q_gs), mod(q_px.y, q_gs)));
        q_o += holoColor.rgb * q_gr * gridAmt * 0.01 * q_s.a;
    }
    float q_ao = clamp(max(q_al, gx_mx(q_o)), 0.0, 1.0);
    return vec4(max(q_o, 0.0), q_ao) * opacity * 0.01;
}
"""
HOLO_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_h = texture(hb, uv);
    vec3 q_g = q_up(hgc, uv).rgb * glowAmt * 0.01;
    vec4 q_o = vec4(q_h.rgb + q_g, clamp(max(q_h.a, gx_mx(q_g)), 0.0, 1.0));
    vec4 q_s = texture(aurea_source, uv);
    return q_o + q_s * origOpacity * 0.01 * (1.0 - q_o.a);
}
"""


def holomatrix():
    g = G()
    g.add(HOLO_B, "hb", 1.0)
    hg, hin = bloom_stack(g, "hg", "vec4 aurea_main(vec2 uv) { return texture(hb, uv); }", extract_inputs=["hb"])
    g.add(hg + f"vec4 aurea_main(vec2 uv) {{ return hg_bloom(uv, max(glowSize, 1.0) * {K}, 0.5); }}", "hgc", 0.5, hin)
    passes = g.final(HOLO_FINAL, ["hb", "hgc"])
    p = [C("holoColor", "Hologram Color", "#4CC8FF"), C("colorDark", "Shadow Color", "#0A2A6E"),
         F("brightness", "Brightness", 120, 0, 400), F("keepColor", "Keep Source Color", 0, 0, 100),
         F("opacity", "Opacity", 85, 0, 100), F("origOpacity", "Show Original", 0, 0, 100),
         F("lines", "Scanlines", 60, 0, 100), F("lineSpacing", "Line Spacing", 4, 1, 100), F("lineSpeed", "Line Speed", 2, -50, 50),
         F("band", "Interference Band", 60, 0, 300), F("bandSpeed", "Band Speed", 2, -50, 50),
         F("ripple", "Ripple", 2, 0, 100), F("rippleLen", "Ripple Length", 180, 4, 4000), F("rippleSpeed", "Ripple Speed", 4, -50, 50),
         F("edgeGlow", "Edge Glow", 80, 0, 400), F("edgeWidth", "Edge Width", 2, 0, 30),
         F("chroma", "Chromatic Offset", 4, 0, 100), F("chromaAmt", "Chromatic Amount", 60, 0, 200),
         F("glitch", "Glitch Slices", 15, 0, 100), F("sliceH", "Slice Height", 20, 1, 400), F("sliceShift", "Slice Shift", 60, 0, 1000),
         F("glitchRate", "Glitch Rate", 8, 0.1, 60), F("flicker", "Flicker", 30, 0, 100), F("noise", "Noise", 15, 0, 100),
         F("glowAmt", "Glow", 60, 0, 500), F("glowSize", "Glow Size", 40, 1, 600),
         F("gridAmt", "Grid", 0, 0, 100), F("gridSize", "Grid Size", 40, 2, 500)]
    presets = [{"id": "blue", "name": "Classic Blue Hologram", "set": {}},
               {"id": "green", "name": "Green Terminal", "set": {"holoColor": "#40FF90", "colorDark": "#003818", "gridAmt": 20}},
               {"id": "red", "name": "Warning Red", "set": {"holoColor": "#FF4040", "colorDark": "#300000", "glitch": 40, "flicker": 60}},
               {"id": "ghost", "name": "Ghost Projection", "set": {"opacity": 55, "glowAmt": 150, "band": 120, "origOpacity": 0}},
               {"id": "over", "name": "Hologram Over Original", "set": {"origOpacity": 60, "opacity": 60}}]
    return fx("holomatrix", "GX Holomatrix", "Red Giant Universe Holomatrix", "Stylize",
              "Hologram: luminance mapped to a two-colour ramp, moving scanlines, travelling interference band, "
              "ripple and glitch slices, Sobel alpha-edge glow, chromatic split, noise, flicker, grid and a "
              "nine-level glow, optionally over the original.", p, passes, presets=presets)


# ======================================================================== Pixel Sort
PS_KEY = r"""
float ps_key(vec4 q_s) {
    vec3 q_c = q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0)); int q_m = int(sortBy + 0.5);
    if (q_m == 1) return cc_rgb2hsv(q_c).x;
    if (q_m == 2) return cc_rgb2hsv(q_c).y;
    if (q_m == 3) return q_c.r;
    if (q_m == 4) return q_c.g;
    if (q_m == 5) return q_c.b;
    return dot(q_c, vec3(0.2126, 0.7152, 0.0722));
}
"""
PS_MASK = PS_KEY + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_v = ps_key(q_s);
    float q_m = (q_v >= lowThr * 0.01 && q_v <= highThr * 0.01) ? 1.0 : 0.0;
    if (invertMask > 0.5) q_m = 1.0 - q_m;
    if (q_s.a < 0.01) q_m = 0.0;
    if (breakLen > 0.0) {
        vec2 q_d = vec2(cos(angle), sin(angle)); vec2 q_px = gx_px(uv);
        float q_line = floor(dot(q_px, vec2(-q_d.y, q_d.x)));
        vec3 q_h = q_hash3(vec3(q_line, seed, 1.0));
        float q_L = breakLen * aurea.layer.x / 1920.0 * (0.4 + q_h.x * 1.2);
        if (mod(dot(q_px, q_d) + q_h.y * q_L, q_L) < 1.0) q_m = 0.0;
    }
    if (maskLayer_connected) q_m *= step(0.5, texture(maskLayer, aurea_layer_uv(uv)).a);
    return vec4(q_v, q_m, 0.0, 1.0);
}
"""
PS_SPAN = r"""
float ps_m(vec2 q_u) {
    vec2 q_l = aurea_layer_uv(q_u);
    if (any(lessThan(q_l, vec2(0.0))) || any(greaterThan(q_l, vec2(1.0)))) return 0.0;
    return texture(pm, q_u).g;
}
float ps_ext(vec2 uv, vec2 q_dir, float q_L) {
    float q_st = q_L / 32.0; float q_in = 0.0;
    for (int q_i = 1; q_i <= 32; ++q_i) {
        if (ps_m(uv + aurea_px_to_uv(q_dir * float(q_i) * q_st)) < 0.5) break;
        q_in = float(q_i) * q_st;
    }
    if (q_in >= q_L - 1e-3) return q_L;
    float q_lo = q_in; float q_hi = q_in + q_st;
    for (int q_j = 0; q_j < 7; ++q_j) {
        float q_mid = 0.5 * (q_lo + q_hi);
        if (ps_m(uv + aurea_px_to_uv(q_dir * q_mid)) > 0.5) q_lo = q_mid; else q_hi = q_mid;
    }
    return q_lo;
}
vec4 aurea_main(vec2 uv) {
    if (texture(pm, uv).g < 0.5) return vec4(0.0);
    vec2 q_d = vec2(cos(angle), sin(angle)); float q_L = maxLength * aurea.layer.x / 1920.0;
    return vec4(ps_ext(uv, -q_d, q_L), ps_ext(uv, q_d, q_L), 1.0, 1.0);
}
"""
PS_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_sp = texture(ps, uv);
    if (q_sp.b < 0.5) return q_s;
    float q_a = q_sp.r; float q_span = q_sp.r + q_sp.g;
    if (q_span < 1.5) return q_s;
    vec2 q_d = vec2(cos(angle), sin(angle));
    float q_f = q_a / q_span; if (reverse > 0.5) q_f = 1.0 - q_f;
    float q_kv[32];
    for (int q_i = 0; q_i < 32; ++q_i) q_kv[q_i] = texture(pm, uv + aurea_px_to_uv(q_d * ((float(q_i) + 0.5) / 32.0 * q_span - q_a))).r;
    float q_tg = q_f * 31.0; float q_r0 = floor(q_tg); float q_r1 = min(q_r0 + 1.0, 31.0);
    int q_lo = 0; int q_hi = 0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        float q_r = 0.0;
        for (int q_j = 0; q_j < 32; ++q_j) q_r += (q_kv[q_j] < q_kv[q_i] || (q_kv[q_j] == q_kv[q_i] && q_j < q_i)) ? 1.0 : 0.0;
        if (abs(q_r - q_r0) < 0.5) q_lo = q_i;
        if (abs(q_r - q_r1) < 0.5) q_hi = q_i;
    }
    vec4 q_cl = texture(aurea_source, uv + aurea_px_to_uv(q_d * ((float(q_lo) + 0.5) / 32.0 * q_span - q_a)));
    vec4 q_ch = texture(aurea_source, uv + aurea_px_to_uv(q_d * ((float(q_hi) + 0.5) / 32.0 * q_span - q_a)));
    vec4 q_o = mix(q_cl, q_ch, smoothSort > 0.5 ? fract(q_tg) : step(0.5, fract(q_tg)));
    return mix(q_s, q_o, mixAmt * 0.01);
}
"""


def pixel_sort():
    g = G()
    g.add(PS_MASK, "pm", 1.0)
    g.add(PS_SPAN, "ps", 1.0, ["pm"])
    passes = g.final(PS_FINAL, ["pm", "ps"])
    p = [A("angle", "Sort Direction", 90), E("sortBy", "Sort By", ["Brightness", "Hue", "Saturation", "Red", "Green", "Blue"], 0),
         F("lowThr", "Lower Threshold", 25, 0, 100), F("highThr", "Upper Threshold", 100, 0, 100),
         B("invertMask", "Invert Threshold", False), F("maxLength", "Max Span Length", 300, 4, 3000),
         F("breakLen", "Random Span Breaks", 0, 0, 2000), F("seed", "Random Seed", 1, 0, 1000),
         B("reverse", "Reverse Order", False), B("smoothSort", "Smooth Gradient", True),
         LI("maskLayer", "Sort Mask Layer"), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "melt", "name": "Melting Down", "set": {"angle": 90, "lowThr": 30}},
               {"id": "rain", "name": "Horizontal Streaks", "set": {"angle": 0, "lowThr": 50, "maxLength": 600}},
               {"id": "shadow", "name": "Shadow Sort", "set": {"lowThr": 0, "highThr": 40, "angle": 270}},
               {"id": "shards", "name": "Broken Shards", "set": {"breakLen": 120, "lowThr": 15, "maxLength": 800}},
               {"id": "hue", "name": "Hue Bands", "set": {"sortBy": 1, "lowThr": 0, "angle": 0}}]
    return fx("pixel-sort", "GX Pixel Sort", "Red Giant Universe Pixel Sort", "Stylize",
              "Sorts spans of pixels between two thresholds along any direction by brightness, hue, saturation or a "
              "channel. Span ends are found per pixel (32-step march plus bisection), 32 samples are ranked and the "
              "output interpolates between order statistics for smooth sorted gradients; random span breaks, mask "
              "layer, reverse order and mix.", p, passes, presets=presets)


# ======================================================================== Point Zoom
PZ_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_t = threshold * 0.01;
    return q_s * (q_t <= 0.0 ? 1.0 : smoothstep(q_t - 0.05, q_t + 0.05, gx_l(q_s.rgb)));
}
"""
PZ_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_z = q_up(PZG, uv);
    if (chromaZoom > 0.0) { q_z.r = q_up(PZR, uv).r; q_z.b = q_up(PZB, uv).b; }
    q_z *= brightness * 0.01; q_z.rgb *= tint.rgb;
    int q_m = int(compMode + 0.5);
    if (q_m == 2) return q_z;
    if (q_m == 1) return vec4(q_s.rgb + q_z.rgb, max(q_s.a, q_z.a));
    if (q_m == 3) return vec4(q_s.rgb + q_z.rgb - q_s.rgb * clamp(q_z.rgb, 0.0, 1.0), max(q_s.a, q_z.a));
    return mix(q_s, q_z, mixAmt * 0.01);
}
"""


def point_zoom():
    g = G()
    g.add(PZ_EX, "pze", 0.5)
    amt = "clamp(zoomLen * 0.01{m}, 0.0, 0.985)"
    rz = radial_chain(g, "pzg", "pze", "center", amt.format(m=""), "zoom", 0.5, "decay", taps=16)
    rr = radial_chain(g, "pzr", "pze", "center", amt.format(m=" * (1.0 + chromaZoom * 0.01)"), "zoom", 0.5, "decay",
                      active="chromaZoom > 0.0", taps=16)
    rb = radial_chain(g, "pzb", "pze", "center", amt.format(m=" * max(1.0 - chromaZoom * 0.006, 0.0)"), "zoom", 0.5,
                      "decay", active="chromaZoom > 0.0", taps=16)
    passes = g.final(PZ_FINAL.replace("PZG", rz).replace("PZR", rr).replace("PZB", rb), [rz, rr, rb])
    p = [PT("center", "Zoom Point"), F("zoomLen", "Length", 20, 0, 98.5), F("decay", "Falloff", 0, 0, 8),
         F("chromaZoom", "Chromatic Zoom", 0, 0, 100),
         F("threshold", "Threshold", 0, 0, 100), F("brightness", "Brightness", 100, 0, 800), C("tint", "Tint", "#FFFFFF"),
         E("compMode", "Composite", ["Replace (mix)", "Add Over Source", "Zoom Only", "Screen Over Source"], 0),
         F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "speed", "name": "Speed Zoom", "set": {"zoomLen": 50}},
               {"id": "rays", "name": "Light Rays", "set": {"threshold": 60, "compMode": 1, "brightness": 250, "decay": 1.5}},
               {"id": "chroma", "name": "Chromatic Zoom", "set": {"zoomLen": 35, "chromaZoom": 40}},
               {"id": "punch", "name": "Punch In", "set": {"zoomLen": 20}}]
    return fx("point-zoom", "GX Point Zoom", "Red Giant Universe Point Zoom", "Blur",
              "Zoom blur toward any point accumulated geometrically over three passes (4096 effective samples), with "
              "per-channel chromatic zoom, falloff, threshold for light rays, brightness, tint and four composite "
              "modes.", p, passes, presets=presets)


# ======================================================================== Chromatic Glow
CG_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_l = gx_l(q_s.rgb); float q_t = threshold * 0.01;
    return q_s * smoothstep(q_t - 0.1, q_t + 0.1, q_l);
}
"""
CG_FINAL = r"""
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
    return fx("unmult", "GX Knoll Unmult", "Knoll Unmult (Red Giant Universe)", "Utility",
              "Turns black into transparency using the brightest channel (light elements on black become screen-free "
              "layers) with black / white points, gamma and colour preservation.", p, G().final(UNMULT))


# ======================================================================== Prism
PRISM = r"""
vec3 pr_spec(float q_t) {
    float q_l = 400.0 + q_t * 300.0;
    return vec3(exp(-pow((q_l - 605.0) / 55.0, 2.0)) + 0.3 * exp(-pow((q_l - 440.0) / 30.0, 2.0)),
                exp(-pow((q_l - 540.0) / 55.0, 2.0)), exp(-pow((q_l - 450.0) / 45.0, 2.0)));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv); vec2 q_c = aurea_layer_uv(center);
    vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    vec2 q_v = (q_l - q_c) * q_a; float q_r = length(q_v);
    float q_amt = amount * 0.0005 * pow(q_r * 2.0, falloff);
    int q_n = clamp(int(samples + 0.5), 3, 64);
    float q_j = q_jit0();
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_aa = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) + q_j) / float(q_n);
        vec3 q_w = pr_spec(q_t);
        float q_s = 1.0 - q_amt * (q_t - 0.5) * 2.0;
        float q_an = twist * 0.001 * (q_t - 0.5);
        vec2 q_p = q_v * q_s; q_p = vec2(cos(q_an) * q_p.x - sin(q_an) * q_p.y, sin(q_an) * q_p.x + cos(q_an) * q_p.y);
        q_p += vec2(cos(angle), sin(angle)) * linear * 0.001 * (q_t - 0.5);
        vec4 q_x = texture(aurea_source, aurea_uv_from_layer(clamp(q_c + q_p / q_a, 0.0, 1.0)));
        q_acc += q_x.rgb * q_w; q_ws += q_w; q_aa += q_x.a;
    }
    vec4 q_o = vec4(q_acc / q_ws, q_aa / float(q_n));
    q_o.rgb = max(mix(vec3(gx_l(q_o.rgb)), q_o.rgb, 1.0 + saturationBoost * 0.01), 0.0);
    return mix(texture(aurea_source, uv), q_o, mixAmt * 0.01);
}
"""


def prism():
    p = [PT("center", "Center"), F("amount", "Radial Amount", 40, -500, 500), F("falloff", "Edge Falloff", 1.5, 0, 6),
         F("linear", "Linear Dispersion", 0, -1000, 1000), A("angle", "Linear Angle", 0),
         I("samples", "Spectrum Samples", 24, 3, 64), F("twist", "Twist", 0, -2000, 2000),
         F("saturationBoost", "Saturation Boost", 0, -100, 200), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "lens", "name": "Cheap Lens", "set": {"amount": 25}},
               {"id": "trip", "name": "Trippy Prism", "set": {"amount": 160, "falloff": 0.5, "twist": 400}},
               {"id": "split", "name": "Horizontal Prism", "set": {"amount": 0, "linear": 300}}]
    return fx("prism", "GX Prism", "Red Giant Universe Prism", "Distort",
              "Spectral dispersion with up to 64 dithered wavelength samples: radial scaling with edge falloff, "
              "linear dispersion along an angle and twist, recombined with spectral weights.",
              p, G().final(PRISM), presets=presets)


# ======================================================================== Camera Shake
SHAKE = r"""
vec3 sk_h(float q_i) { return (q_hash3(vec3(q_i, seed, 1.7)) - 0.5) * 2.0; }
vec3 sk_off(float q_t) {
    int q_st = int(style + 0.5);
    if (q_st == 1) { float q_s = q_t * frequency; float q_i = floor(q_s); float q_f = fract(q_s);
        return mix(sk_h(q_i), sk_h(q_i + 1.0), q_f * q_f * (3.0 - 2.0 * q_f)); }
    if (q_st == 2) return sk_h(floor(q_t * max(frequency * 6.0, 1.0)));
    return vec3(q_fbm(vec3(q_t * frequency, 1.3, seed), 3, 0.5, 2.0), q_fbm(vec3(q_t * frequency, 7.9, seed), 3, 0.5, 2.0),
                q_fbm(vec3(q_t * frequency, 13.1, seed), 3, 0.5, 2.0));
}
vec4 sk_at(vec2 uv, float q_t) {
    float q_k = aurea.layer.x / 1920.0;
    vec3 q_n = sk_off(q_t);
    float q_env = decayTime > 0.0 ? exp(-max(q_t - decayStart, 0.0) / decayTime) : 1.0;
    vec2 q_o = vec2(q_n.x * ampX, q_n.y * ampY) * q_k * amount * 0.01 * q_env;
    float q_r = radians(q_n.z * rotAmp * amount * 0.01 * q_env);
    float q_z = 1.0 + zoomAmp * 0.01 * q_fbm(vec3(q_t * frequency * 0.7, 21.0, seed), 2, 0.5, 2.0) * amount * 0.01 * q_env + autoScale * 0.01;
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
    int q_n = motionBlur > 0.0 ? 12 : 1;
    float q_j = q_jit0();
    vec4 q_a = vec4(0.0);
    for (int q_i = 0; q_i < 12; ++q_i) {
        if (q_i >= q_n) break;
        float q_d = q_n > 1 ? ((float(q_i) + q_j) / 12.0 - 0.5) * motionBlur * 0.01 / 30.0 : 0.0;
        q_a += sk_at(uv, q_t + q_d);
    }
    return q_a / float(q_n);
}
"""


def camera_shake():
    p = [F("amount", "Amount", 100, 0, 500), E("style", "Shake Style", ["Smooth", "Jerky", "Jitter"], 0),
         F("frequency", "Frequency", 2, 0.05, 30),
         F("ampX", "Horizontal Amplitude", 25, 0, 1000), F("ampY", "Vertical Amplitude", 18, 0, 1000),
         F("rotAmp", "Rotation Amplitude", 1.5, 0, 45), F("zoomAmp", "Zoom Amplitude", 2, 0, 50),
         F("autoScale", "Overscan Scale", 4, 0, 50), F("motionBlur", "Motion Blur (shutter %)", 50, 0, 200),
         F("decayStart", "Decay Start (s)", 0, 0, 600), F("decayTime", "Decay Time (s, 0 = none)", 0, 0, 60),
         E("edgeMode", "Edges", ["Transparent", "Mirror", "Clamp"], 1), F("seed", "Random Seed", 1, 0, 1000)]
    presets = [{"id": "hand", "name": "Handheld", "set": {"frequency": 1.2, "ampX": 12, "ampY": 10, "rotAmp": 0.8}},
               {"id": "walk", "name": "Walking", "set": {"frequency": 2.2, "ampY": 30, "ampX": 14}},
               {"id": "quake", "name": "Earthquake", "set": {"frequency": 9, "ampX": 60, "ampY": 60, "rotAmp": 3, "motionBlur": 120}},
               {"id": "impact", "name": "Impact Hit", "set": {"frequency": 14, "amount": 200, "zoomAmp": 8, "decayTime": 0.6}},
               {"id": "jerky", "name": "Jerky Cam", "set": {"style": 1, "frequency": 6, "ampX": 30, "ampY": 20}}]
    return fx("camera-shake", "GX Camera Shake", "Red Giant Universe Camera Shake", "Distort",
              "Camera shake (position, rotation, zoom) in smooth fractal, jerky or per-frame jitter styles, with "
              "decay envelope for impacts, overscan, twelve-sample dithered motion blur along the shake path and "
              "edge handling.", p, G().final(SHAKE), presets=presets)


# ======================================================================== Light Leaks
LL_FIELD = r"""
vec3 ll_grad(float q_v) {
    vec3 q_c = mix(color3.rgb, color1.rgb, smoothstep(0.0, 0.35, q_v));
    q_c = mix(q_c, color2.rgb, smoothstep(0.35, 0.7, q_v));
    return mix(q_c, vec3(1.0, 0.97, 0.9), smoothstep(0.75, 1.0, q_v) * hotCore * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv); vec2 q_a = vec2(1.0, aurea.layer.y / aurea.layer.x);
    float q_t = aurea.time.x * speed * 0.1 + evolution;
    float q_acc = 0.0;
    int q_n = clamp(int(count + 0.5), 1, 6);
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_n) break;
        float q_fi = float(q_i);
        vec3 q_h = q_hash3(vec3(q_fi, seed, 3.0));
        vec2 q_c = q_h.xy + vec2(q_fbm(vec3(q_t * 0.3, q_fi * 5.1, seed), 2, 0.5, 2.0), q_fbm(vec3(q_t * 0.27, q_fi * 9.3 + 2.0, seed), 2, 0.5, 2.0)) * 0.6;
        q_c.x = mix(q_c.x, q_h.z < 0.5 ? -0.05 : 1.05, edgeBias * 0.01);
        vec2 q_d = (q_l - q_c) * q_a; q_d.x /= max(shapeAspect, 0.05);
        vec2 q_wp = q_d * 3.0 / max(scale * 0.01, 0.05);
        q_d += vec2(q_fbm(vec3(q_wp, q_t + q_fi), 4, 0.5, 2.0), q_fbm(vec3(q_wp + 7.3, q_t + q_fi), 4, 0.5, 2.0)) * turbulence * 0.0025;
        float q_r = length(q_d) / max(size * 0.0035 * (0.6 + q_h.y * 0.8), 0.01);
        q_acc += exp(-q_r * q_r) * (0.6 + 0.4 * q_h.x);
    }
    float q_fl = 1.0 + flicker * 0.005 * q_noise(vec3(aurea.time.x * 8.0, 2.0, seed));
    float q_v = (1.0 - exp(-q_acc * 1.2)) * q_fl;
    return vec4(ll_grad(clamp(q_v, 0.0, 1.0)) * q_v, 1.0);
}
"""
LL_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_lk = q_up(LLG, uv).rgb * intensity * 0.01;
    if (leaksOnly > 0.5) return vec4(q_lk, clamp(gx_mx(q_lk), 0.0, 1.0));
    vec3 q_b = q_s.rgb; vec3 q_o;
    int q_m = int(compMode + 0.5);
    if (q_m == 0) q_o = q_b + q_lk - q_b * clamp(q_lk, 0.0, 1.0);
    else if (q_m == 1) q_o = q_b + q_lk;
    else if (q_m == 2 || q_m == 3) {
        vec3 q_e = q_tosrgb(clamp(q_b, 0.0, 1.0)); vec3 q_l = q_tosrgb(clamp(q_lk, 0.0, 1.0));
        vec3 q_r = q_m == 2 ? mix(2.0 * q_e * q_l, 1.0 - 2.0 * (1.0 - q_e) * (1.0 - q_l), step(0.5, q_e))
                            : mix(q_e - (1.0 - 2.0 * q_l) * q_e * (1.0 - q_e), q_e + (2.0 * q_l - 1.0) * (sqrt(q_e) - q_e), step(0.5, q_l));
        q_o = q_tolin(clamp(q_r, 0.0, 1.0)) + max(q_lk - 1.0, 0.0);
    } else q_o = max(q_b, q_lk);
    q_o += q_lk * gx_l(q_b) * burn * 0.01;
    return vec4(q_o, max(q_s.a, clamp(gx_mx(q_lk), 0.0, 1.0)));
}
"""


def light_leaks():
    g = G()
    g.add(LL_FIELD, "llf", 0.25)
    lg = gauss_hv(g, "llg", "llf", f"softness * {K}", 0.25)
    passes = g.final(LL_FINAL.replace("LLG", lg), [lg])
    p = [C("color1", "Color 1", "#FF5A1E"), C("color2", "Color 2", "#FFB432"), C("color3", "Edge Color", "#FF2A6A"),
         F("hotCore", "Hot Core", 60, 0, 100), I("count", "Leak Count", 3, 1, 6),
         F("intensity", "Intensity", 55, 0, 500), F("size", "Size", 100, 10, 400), F("shapeAspect", "Shape Aspect", 1, 0.2, 5),
         F("scale", "Turbulence Scale", 100, 10, 500), F("turbulence", "Turbulence", 100, 0, 400),
         F("softness", "Softness", 20, 0, 300), F("edgeBias", "Edge Bias", 60, 0, 100),
         F("speed", "Speed", 3, 0, 50), F("evolution", "Evolution", 0, -1000, 1000), F("flicker", "Flicker", 10, 0, 100),
         F("burn", "Highlight Burn", 20, 0, 300), F("seed", "Random Seed", 1, 0, 1000),
         E("compMode", "Composite", ["Screen", "Add", "Overlay", "Soft Light", "Lighten"], 0), B("leaksOnly", "Leaks Only", False)]
    presets = [{"id": "warm", "name": "Warm Burn", "set": {}},
               {"id": "cool", "name": "Cool Leak", "set": {"color1": "#3A7BFF", "color2": "#7AE0FF", "color3": "#B05AFF"}},
               {"id": "pastel", "name": "Pastel", "set": {"color1": "#FFB0C8", "color2": "#FFE6A0", "color3": "#B8E0FF",
                                                          "intensity": 50, "compMode": 3}},
               {"id": "burnout", "name": "Film Burnout", "set": {"intensity": 160, "hotCore": 100, "burn": 120, "count": 5}},
               {"id": "streak", "name": "Side Streak", "set": {"shapeAspect": 0.35, "edgeBias": 90, "count": 2}}]
    return fx("light-leaks", "GX Light Leaks", "Red Giant Universe Light Leaks", "Light",
              "Organic light leaks: up to six domain-warped blooms drifting on fractal paths, rendered at quarter "
              "resolution and softened, coloured by a ramp with a hot core, with edge bias, shape aspect, flicker, "
              "highlight burn and screen / add / overlay / soft light / lighten composite.", p, passes, presets=presets)


# ======================================================================== Toonit
TOON = FL + ART_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_k = texture(tk, uv);
    vec3 q_e = q_tosrgb(clamp(aurea_unpremultiply(q_k).rgb, 0.0, 1.0));
    int q_m = int(style + 0.5);
    vec3 q_h = cc_rgb2hsv(q_e);
    float q_n = max(levels, 2.0);
    float q_q = q_h.z * (q_n - 1.0); float q_fi = floor(q_q); float q_ff = q_q - q_fi;
    float q_w = clamp(fwidth(q_q) * 0.75 + bandSoft * 0.005, 0.02, 0.5);
    float q_v = (q_fi + smoothstep(0.5 - q_w, 0.5 + q_w, q_ff)) / (q_n - 1.0);
    if (q_m == 1) q_v = q_h.z;
    q_v = mix(q_h.z, q_v, posterize * 0.01);
    q_h.y = clamp(q_h.y * saturation * 0.01, 0.0, 1.0);
    vec3 q_t = cc_hsv2rgb(vec3(q_h.x, q_h.y, q_v));
    vec2 q_px = gx_px(uv);
    float q_lum = dot(q_e, FL_Y);
    float q_sz = max(dotSize * aurea.layer.x / 1920.0, 2.0);
    if (q_m == 2) {
        vec2 q_f = fract(fl_rot(q_px, 0.785398) / q_sz) - 0.5;
        float q_rad = sqrt(clamp(1.0 - q_lum * 1.4, 0.0, 1.0)) * 0.55;
        float q_dot = 1.0 - smoothstep(q_rad - 0.06, q_rad + 0.06, length(q_f));
        q_t = mix(q_t, q_t * 0.25, q_dot * shading * 0.01);
    } else if (q_m == 3) {
        float q_ink = 0.0;
        for (int q_i = 0; q_i < 3; ++q_i) {
            float q_an = 0.785398 + float(q_i) * 1.0471976;
            float q_c = dot(q_px, vec2(cos(q_an), sin(q_an))) / (q_sz * 0.6);
            float q_line = 1.0 - smoothstep(0.08, 0.22, abs(fract(q_c) - 0.5));
            float q_th = 0.75 - float(q_i) * 0.22;
            q_ink = max(q_ink, q_line * smoothstep(q_th, q_th - 0.08, q_lum));
        }
        q_t = mix(mix(vec3(0.97, 0.95, 0.9), q_t, colorKeep * 0.01), q_tosrgb(lineColor.rgb), q_ink * shading * 0.01);
    } else if (q_m == 4) q_t = mix(vec3(1.0), q_e, colorKeep * 0.01);
    float q_ink = al_morph(uv, clamp(100.0 - lineThreshold, 0.0, 100.0), lineSoft, lineDetail, 0.0, lineThick);
    q_ink = clamp(q_ink * lineAmount * 0.01 * (q_m == 1 ? 0.5 : 1.0), 0.0, 1.0);
    q_t = mix(q_t, q_tosrgb(lineColor.rgb), q_ink);
    vec3 q_o = mix(q_tosrgb(clamp(aurea_unpremultiply(q_src).rgb, 0.0, 1.0)), q_t, mixAmt * 0.01);
    return vec4(q_tolin(clamp(q_o, 0.0, 1.0)) * q_src.a, q_src.a);
}
"""


def toonit():
    g = G()
    g.add(kuwahara("aurea_source", f"smoothAmt * {K} + 0.5", "detail"), "tk", 1.0)
    edges = art_edges(g, "tk", f"lineWidth * {K} + 0.8")
    passes = g.final(TOON, ["tk"] + edges)
    p = [E("style", "Style", ["Toon", "Paint", "Comic", "Hatch", "Outline"], 0),
         F("smoothAmt", "Smoothness", 6, 0, 60), F("detail", "Detail Preservation", 40, 1, 200),
         F("levels", "Color Levels", 6, 2, 32), F("posterize", "Posterize Amount", 80, 0, 100),
         F("bandSoft", "Band Softness", 10, 0, 100), F("saturation", "Saturation", 120, 0, 300),
         F("shading", "Shading Amount", 80, 0, 100), F("dotSize", "Dot / Hatch Size", 8, 2, 100),
         F("colorKeep", "Keep Color", 30, 0, 100),
         F("lineAmount", "Line Amount", 100, 0, 100), F("lineWidth", "Line Width", 1.5, 0, 20),
         F("lineThreshold", "Line Threshold", 15, 0, 100), F("lineSoft", "Line Softness", 30, 0, 100),
         F("lineDetail", "Line Detail", 20, 0, 100), F("lineThick", "Line Thickness", 0, -2, 3),
         C("lineColor", "Line Color", "#101010"), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "comic", "name": "Comic", "set": {"style": 2, "levels": 4, "lineWidth": 2.5, "saturation": 150}},
               {"id": "anime", "name": "Cel Shade", "set": {"levels": 3, "smoothAmt": 10, "lineWidth": 1.2, "bandSoft": 2}},
               {"id": "soft", "name": "Soft Paint", "set": {"style": 1, "lineAmount": 30, "smoothAmt": 14}},
               {"id": "hatch", "name": "Pen Hatching", "set": {"style": 3, "colorKeep": 0, "dotSize": 6}},
               {"id": "ink", "name": "Ink Outline", "set": {"style": 4, "colorKeep": 0, "lineThick": 0.8}}]
    return fx("toonit", "GX Toonit", "Red Giant Universe Toonit", "Stylize",
              "Cartoon rendering: 8-sector Kuwahara smoothing, XDoG ink lines with width, threshold, softness, "
              "detail and thickness, anti-aliased value posterisation, and toon, paint, comic (halftone shading), "
              "hatch and outline styles.", p, passes, presets=presets)


# ======================================================================== Long Shadow
LS0 = "vec4 aurea_main(vec2 uv) { return vec4(texture(aurea_source, uv).a, 0.0, 0.0, 1.0); }"
LSK = r"""
float ls_f(float q_d, float q_L) { return 1.0 - q_d / q_L * fade * 0.01; }
vec4 aurea_main(vec2 uv) {
    vec4 q_a = texture(PREV, uv);
    float q_L = max(shadowLen, 1.0);
    if (STEP >= q_L) return q_a;
    vec2 q_dir = vec2(cos(angle), sin(angle));
    vec4 q_b = texture(PREV, uv - aurea_px_to_uv(q_dir * STEP));
    float q_db = q_b.g + STEP;
    if (q_db > q_L) return q_a;
    return q_b.r * ls_f(q_db, q_L) > q_a.r * ls_f(q_a.g, q_L) ? vec4(q_b.r, q_db, 0.0, 1.0) : q_a;
}
"""
LS_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_r = texture(LSL, uv);
    if (shadowSoft > 0.0) q_r.r = texture(LSB, uv).r;
    float q_L = max(shadowLen, 1.0);
    float q_t = clamp(q_r.g / q_L, 0.0, 1.0);
    float q_a = clamp(q_r.r * (1.0 - q_t * fade * 0.01), 0.0, 1.0);
    vec3 q_c = mix(shadowColor.rgb, shadowColor2.rgb, gradientOn > 0.5 ? q_t : 0.0);
    vec4 q_sh = vec4(q_c, 1.0) * q_a * opacity * 0.01;
    if (shadowOnly > 0.5) return q_sh * (1.0 - q_s.a);
    return q_s + q_sh * (1.0 - q_s.a);
}
"""


def long_shadow():
    g = G()
    g.add(LS0, "ls0", 1.0)
    prev = "ls0"
    for k in range(13):
        g.add(LSK.replace("PREV", prev).replace("STEP", f"{2.0 ** k:.1f}"), f"ls{k + 1}", 1.0, [prev])
        prev = f"ls{k + 1}"
    lb = gauss_hv(g, "lsb", prev, f"shadowSoft * {K}", 1.0, active="shadowSoft > 0.0")
    passes = g.final(LS_FINAL.replace("LSL", prev).replace("LSB", lb), [prev, lb])
    p = [A("angle", "Direction", 45), F("shadowLen", "Length", 400, 0, 8000), C("shadowColor", "Color", "#000000"),
         B("gradientOn", "Gradient Along Shadow", False), vis(C("shadowColor2", "End Color", "#404040"), "gradientOn", True),
         F("opacity", "Opacity", 40, 0, 100), F("fade", "Fade", 100, 0, 100), F("shadowSoft", "Softness", 0, 0, 100),
         B("shadowOnly", "Shadow Only", False)]
    presets = [{"id": "flat", "name": "Flat Design", "set": {"fade": 0, "opacity": 25}},
               {"id": "fade", "name": "Fading", "set": {"fade": 100, "opacity": 50}},
               {"id": "soft", "name": "Soft Long Shadow", "set": {"shadowSoft": 6, "opacity": 45}},
               {"id": "grad", "name": "Gradient Shadow", "set": {"gradientOn": True, "shadowColor": "#3A1A6E",
                                                                 "shadowColor2": "#E85A9A", "fade": 0, "opacity": 70}}]
    return fx("long-shadow", "GX Long Shadow", "Red Giant Universe Long Shadow", "Stylize",
              "Exact flat-design long shadow: thirteen doubling passes extend the layer alpha up to 8191 px along a "
              "direction without gaps, with linear fade, colour gradient along the shadow, softness and shadow-only "
              "output.", p, passes, presets=presets)


# ======================================================================== Swish Pan (transition)
SW_EASE = r"""
float sw_e() {
    float q_c = clamp(completion * 0.01, 0.0, 1.0); int q_m = int(ease + 0.5);
    if (q_m == 1) return q_c;
    if (q_m == 2) return q_c * q_c * q_c;
    if (q_m == 3) return 1.0 - pow(1.0 - q_c, 3.0);
    if (q_m == 4) return q_c < 0.5 ? 0.5 * pow(2.0 * q_c, 4.0) : 1.0 - 0.5 * pow(2.0 - 2.0 * q_c, 4.0);
    return q_c * q_c * (3.0 - 2.0 * q_c);
}
float sw_len() { return pow(sin(clamp(completion * 0.01, 0.0, 1.0) * 3.14159265), 0.7) * blurAmount * aurea.layer.x / 1920.0; }
"""
SW_COMP = SW_EASE + r"""
vec4 aurea_main(vec2 uv) {
    float q_e = sw_e();
    vec2 q_dir = vec2(cos(angle), sin(angle)) * travel * 0.01;
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_pa = q_l + q_dir * q_e; vec2 q_pb = q_pa - q_dir;
    vec4 q_a = texture(aurea_source, aurea_uv_from_layer(fract(q_pa)));
    vec4 q_b = destLayer_connected ? texture(destLayer, fract(q_pb)) : vec4(0.0);
    if (int(style + 0.5) == 1) {
        bool q_in = all(greaterThanEqual(q_pa, vec2(0.0))) && all(lessThanEqual(q_pa, vec2(1.0)));
        return q_in ? q_a : q_b;
    }
    return mix(q_a, q_b, smoothstep(0.45, 0.55, q_e));
}
"""
SW_B1 = SW_EASE + r"""
vec4 aurea_main(vec2 uv) {
    float q_L = sw_len();
    if (q_L < 0.5) return texture(swc, uv);
    vec2 q_d = vec2(cos(angle), sin(angle)); float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) q_acc += texture(swc, uv + aurea_px_to_uv(q_d * ((float(q_i) + q_j) / 24.0 - 0.5) * q_L));
    return q_acc / 24.0;
}
"""
SW_B2 = SW_EASE + r"""
vec4 aurea_main(vec2 uv) {
    float q_L = sw_len() / 24.0;
    if (q_L < 0.5) return texture(swb1, uv);
    vec2 q_d = vec2(cos(angle), sin(angle));
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 12; ++q_i) q_acc += texture(swb1, uv + aurea_px_to_uv(q_d * ((float(q_i) + 0.5) / 12.0 - 0.5) * q_L));
    return q_acc / 12.0;
}
"""
SW_FINAL = SW_EASE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_b = q_up(swb2, uv);
    float q_s = sin(clamp(completion * 0.01, 0.0, 1.0) * 3.14159265);
    q_b.rgb *= 1.0 + exposure * 0.01 * q_s;
    return q_b;
}
"""


def swish_pan():
    g = G()
    g.add(SW_COMP, "swc", 0.5)
    g.add(SW_B1, "swb1", 0.5, ["swc"])
    g.add(SW_B2, "swb2", 0.5, ["swb1"])
    passes = g.final(SW_FINAL, ["swb2"])
    p = [F("completion", "Transition Completion", 0, 0, 100), LI("destLayer", "Incoming Layer"),
         A("angle", "Direction", 0), F("blurAmount", "Blur Amount", 600, 0, 5000), F("travel", "Travel", 100, 0, 300),
         E("ease", "Easing", ["Smooth", "Linear", "Ease In", "Ease Out", "Sharp"], 4),
         E("style", "Switch", ["Cut at Middle", "Slide"], 0), F("exposure", "Exposure Boost", 10, -100, 200)]
    presets = [{"id": "fast", "name": "Fast Whip", "set": {"blurAmount": 1200, "ease": 4}},
               {"id": "vert", "name": "Vertical Whip", "set": {"angle": 90}},
               {"id": "slide", "name": "Blur Slide", "set": {"style": 1, "ease": 0, "blurAmount": 400}}]
    return fx("swish-pan", "GX Swish Pan", "Red Giant Universe Swish Pan", "Transition",
              "Whip-pan transition to an incoming layer: both images travel along a direction with a two-pass centred "
              "motion blur (288 effective samples) peaking mid-transition, five easings, cut or slide switch and "
              "exposure boost. Animate Transition Completion from 0 to 100.", p, passes, presets=presets)


EFFECTS = [glitch(), datamosh(), vhs(), retrograde(), holomatrix(), pixel_sort(), point_zoom(), chromatic_glow(),
           unmult(), prism(), camera_shake(), light_leaks(), toonit(), long_shadow(), swish_pan()]
