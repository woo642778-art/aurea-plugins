"""Rowbyte free TV tools: Data Glitch, Bad TV, TVPixel, Dot Pixels and Separate RGB counterparts.

Data Glitch: two nested block grids (large and small) that, per random draw, displace, repeat their first column or
row, shift channels, corrupt colour as an 8-bit stream does (bit shift, XOR, quantise, swap), invert, or tear a line
band; a sticky hold keeps a glitch for several draws and the draw rate is per second.
Bad TV: an analog set going wrong: vertical roll with a blanking bar, horizontal sync wobble (sine + noise), thick
and fine distortion bands, static, interference bars, ghosting, colour bleed, RGB offset, scan lines, flicker,
vignette and desaturation.
TVPixel: the picture as seen on a display up close: a pixel grid sampled at cell centres, with aperture-grille,
shadow-mask, slot-mask, LCD stripe or LED masks, gaps, brightness compensation, bloom, scan lines and curvature.
Dot Pixels: an LED dot matrix: square or hex grid, dot shapes, size from luminance, lit colour from the source, a
mono colour or a gradient, unlit dots, bevel highlight and glow.
Separate RGB: an independent transform (offset, scale, rotation, opacity) per channel around a shared anchor, optional
radial lens split and wobble, recombined additively or by screen, with custom channel colours.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis
from px_common import G, PX, fx, dir_gauss

# ======================================================================== Data Glitch
DG = PX + r"""
vec3 dg_h(vec2 q_c, float q_s) { return q_hash3(vec3(q_c, q_s)); }
vec3 dg_corrupt(vec3 q_c, float q_m, vec3 q_h) {     // q_c display-space 0..1
    vec3 q_b = floor(clamp(q_c, 0.0, 1.0) * 255.0 + 0.5);
    if (q_m < 1.0) {                                  // bit shift left (wraps)
        float q_k = 1.0 + floor(q_h.x * 3.0);
        q_b = mod(q_b * exp2(q_k), 256.0);
    } else if (q_m < 2.0) {                           // xor-like bit flip of high bits
        float q_k = exp2(4.0 + floor(q_h.y * 4.0));
        q_b = mod(q_b + q_k, 256.0);
    } else if (q_m < 3.0) {                           // coarse quantise
        float q_k = exp2(2.0 + floor(q_h.z * 5.0));
        q_b = floor(q_b / q_k) * q_k;
    } else {                                          // channel swap
        q_b = q_h.x < 0.33 ? q_b.brg : (q_h.x < 0.66 ? q_b.gbr : q_b.bgr);
    }
    return q_b / 255.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_t = rate > 0.0 ? floor(aurea.time.x * rate + 1e-3) : 0.0;
    float q_hold = max(floor(hold + 0.5), 1.0);
    vec2 q_samp = q_p;
    vec3 q_mod = vec3(-1.0);         // which corruption, and its hash
    float q_inv = 0.0;
    float q_cs = 0.0;                // channel shift in px
    // two nested grids: large blocks first, small blocks override
    for (int q_l = 0; q_l < 2; ++q_l) {
        vec2 q_bs = (q_l == 0 ? vec2(blockW, blockH) : vec2(blockW, blockH) * smallScale * 0.01) * px_k();
        q_bs = max(q_bs, vec2(1.0));
        vec2 q_b = floor(q_p / q_bs);
        float q_tt = floor(q_t / q_hold) + float(q_l) * 31.0;
        vec3 q_h = dg_h(q_b, q_tt + seed * 7.3);
        vec3 q_h2 = dg_h(q_b + 17.0, q_tt + seed * 3.1);
        float q_amt = (q_l == 0 ? amount : smallAmount) * 0.01;
        if (q_h.x > q_amt) continue;
        // displacement
        q_samp = q_p + (q_h2.xy - 0.5) * 2.0 * vec2(displaceX, displaceY) * px_k();
        // repeat the first column / row of the block (smear)
        if (q_h2.z < repeat * 0.01) {
            vec2 q_o = q_b * q_bs;
            if (q_h.y < 0.5) q_samp.x = q_o.x + 0.5; else q_samp.y = q_o.y + 0.5;
        }
        if (q_h.z < corruption * 0.01) q_mod = vec3(floor(q_h2.x * 4.0 * (corruptMode > 3.5 ? 1.0 : 0.0) + (corruptMode > 3.5 ? 0.0 : corruptMode)), q_h2.yz);
        if (q_h2.y < invertChance * 0.01) q_inv = 1.0;
        q_cs = (q_h.y - 0.5) * 2.0 * channelShift * px_k();
    }
    // line tears: thin horizontal bands slid sideways
    float q_lh = max(tearHeight * px_k(), 1.0);
    float q_li = floor(q_p.y / q_lh);
    vec3 q_lt = dg_h(vec2(q_li, 3.0), floor(q_t / q_hold) + seed);
    if (q_lt.x < tears * 0.01) q_samp.x += (q_lt.y - 0.5) * 2.0 * tearShift * px_k();
    // interlace: every other line from a delayed position
    if (interlace > 0.0 && mod(floor(q_p.y / max(px_k(), 1.0)), 2.0) < 1.0) q_samp.x += interlace * px_k();
    if (wrap > 0.5) q_samp = mod(q_samp, aurea.layer.xy);
    vec4 q_c = texture(aurea_source, px_uv(q_samp));
    if (q_cs != 0.0) {
        q_c.r = texture(aurea_source, px_uv(q_samp + vec2(q_cs, 0.0))).r;
        q_c.b = texture(aurea_source, px_uv(q_samp - vec2(q_cs, 0.0))).b;
    }
    vec3 q_s = px_tosrgb(aurea_unpremultiply(q_c).rgb);
    if (q_mod.x >= 0.0) q_s = dg_corrupt(q_s, q_mod.x, vec3(q_mod.yz, q_mod.y * 0.7));
    if (q_inv > 0.5) q_s = 1.0 - q_s;
    vec4 q_out = vec4(px_tolin(q_s) * q_c.a, q_c.a);
    if (keepAlpha > 0.5) q_out *= q_src.a / max(q_c.a, 1e-4);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def data_glitch():
    g = G()
    g.final(DG)
    params = [
        F("amount", "Amount (%)", 25, 0, 100),
        F("blockW", "Block Width (px)", 160, 2, 2000), F("blockH", "Block Height (px)", 40, 2, 2000),
        F("smallAmount", "Small Blocks Amount (%)", 15, 0, 100),
        F("smallScale", "Small Block Size (%)", 25, 2, 100),
        F("displaceX", "Displace X (px)", 80, 0, 2000), F("displaceY", "Displace Y (px)", 0, 0, 2000),
        F("repeat", "Repeat Edge (%)", 30, 0, 100),
        F("channelShift", "Channel Shift (px)", 12, 0, 400),
        F("corruption", "Colour Corruption (%)", 25, 0, 100),
        E("corruptMode", "Corruption", ["Bit Shift", "Bit Flip", "Quantise", "Channel Swap", "Random"], 4),
        F("invertChance", "Invert Blocks (%)", 3, 0, 100),
        F("tears", "Line Tears (%)", 8, 0, 100),
        F("tearHeight", "Tear Height (px)", 6, 1, 200), F("tearShift", "Tear Shift (px)", 120, 0, 2000),
        F("interlace", "Interlace Offset (px)", 0, 0, 100),
        F("rate", "Glitches Per Second", 12, 0, 60),
        I("hold", "Hold (draws)", 1, 1, 60),
        B("wrap", "Wrap Edges", True),
        I("seed", "Random Seed", 1, 0, 9999),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Data Corruption", "set": {}},
        {"name": "Light Glitch", "set": {"amount": 8, "smallAmount": 5, "corruption": 10, "tears": 3}},
        {"name": "Heavy Datamosh Blocks", "set": {"amount": 60, "smallAmount": 40, "repeat": 60, "corruption": 50}},
        {"name": "Horizontal Tears", "set": {"amount": 0, "smallAmount": 0, "tears": 35, "tearShift": 250}},
        {"name": "Pixel Smear", "set": {"repeat": 100, "corruption": 0, "displaceX": 0}},
        {"name": "Bit Crush Colour", "set": {"corruption": 80, "corruptMode": 0, "displaceX": 20}},
        {"name": "Channel Chaos", "set": {"corruptMode": 3, "corruption": 60, "channelShift": 40}},
        {"name": "Vertical Drift", "set": {"displaceX": 0, "displaceY": 150, "blockW": 40, "blockH": 300}},
        {"name": "Sticky Glitch", "set": {"hold": 8, "rate": 24}},
        {"name": "Interlaced Error", "set": {"interlace": 6, "amount": 15}},
    ]
    return fx("data-glitch", "Data Glitch", "Data Glitch", "Stylize",
              "Digital data errors: large and small nested blocks that displace, repeat their edge, shift channels,"
              " corrupt colour like an 8-bit stream (bit shift, bit flip, quantise, channel swap), invert or tear"
              " into sliding line bands; interlace offset, draws per second with hold, wrap and seed.",
              params, g.passes, presets=presets)


# ======================================================================== Bad TV
BT = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_L = aurea.layer.xy;
    float q_t = aurea.time.x * speed;
    float q_fr = floor(aurea.time.y + 1e-3);
    // vertical roll with a blanking bar
    float q_roll = fract(q_t * rollSpeed * 0.1) * q_L.y;
    vec2 q_s = q_p;
    q_s.y = mod(q_s.y + q_roll, q_L.y);
    float q_bar = (1.0 - smoothstep(0.0, rollBar * px_k() + 1.0, min(q_s.y, q_L.y - q_s.y))) * step(0.001, abs(rollSpeed));
    // horizontal sync wobble and distortion bands
    float q_yn = q_p.y / q_L.y;
    float q_wob = sin(q_yn * 40.0 * wobbleFreq * 0.1 + q_t * 6.0) * wobble;
    q_wob += (q_noise(vec3(q_yn * 30.0, q_t * 3.0, seed)) ) * wobble * 0.8;
    float q_thick = q_noise(vec3(q_yn * 3.0 * thickFreq, q_t * 0.7, seed + 2.0));
    q_thick = sign(q_thick) * pow(abs(q_thick), 3.0) * thickDistort * 8.0;
    float q_fine = (q_hash1(vec3(floor(q_p.y / max(px_k(), 1.0)), q_fr, seed)) - 0.5) * fineDistort;
    q_s.x += (q_wob + q_thick + q_fine) * px_k();
    // ghosting and colour bleed
    vec4 q_c = texture(aurea_source, px_uv(q_s));
    vec2 q_ro = vec2(rgbOffset * px_k(), 0.0);
    q_c.r = texture(aurea_source, px_uv(q_s + q_ro)).r;
    q_c.b = texture(aurea_source, px_uv(q_s - q_ro)).b;
    if (ghost > 0.0) q_c += texture(aurea_source, px_uv(q_s - vec2(ghostOffset * px_k(), 0.0))) * ghost * 0.01;
    if (bleed > 0.0) {
        vec3 q_acc = vec3(0.0);
        for (int q_i = 1; q_i <= 6; ++q_i) q_acc += texture(aurea_source, px_uv(q_s - vec2(float(q_i) * bleed * px_k() / 6.0, 0.0))).rgb;
        vec3 q_y = vec3(px_l(q_c.rgb));
        q_c.rgb = q_y + (mix(q_c.rgb, q_acc / 6.0, 0.7) - vec3(px_l(q_acc / 6.0)));
    }
    vec3 q_d = px_tosrgb(aurea_unpremultiply(max(q_c, 0.0)).rgb);
    // static, interference bars, scan lines, flicker
    float q_n = q_hash1(vec3(floor(q_p / max(noiseSize * px_k(), 1.0)), q_fr + seed));
    q_d = mix(q_d, vec3(q_n), noiseAmount * 0.01);
    float q_ib = sin(q_yn * interferenceFreq + q_t * 10.0) * 0.5 + 0.5;
    q_d += vec3(pow(q_ib, 12.0) * interference * 0.01);
    float q_sl = 0.5 + 0.5 * cos(q_p.y / max(scanSize * px_k(), 0.5) * 3.14159265);
    q_d *= 1.0 - scanlines * 0.01 * q_sl;
    q_d *= 1.0 + (q_hash1(vec3(q_fr, 7.0, seed)) - 0.5) * flicker * 0.02;
    q_d *= mix(1.0, 0.0, q_bar * rollDark * 0.01);
    q_d = mix(vec3(px_l(q_d)), q_d, 1.0 - desaturate * 0.01);
    q_d = (q_d - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01;
    vec2 q_v = q_p / q_L - 0.5;
    q_d *= 1.0 - dot(q_v, q_v) * vignette * 0.03;
    float q_a = keepAlpha > 0.5 ? q_src.a : 1.0;
    vec4 q_out = vec4(px_tolin(clamp(q_d, 0.0, 1.0)) * q_a, q_a);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def bad_tv():
    g = G()
    g.final(BT)
    params = [
        F("speed", "Speed", 1, 0, 10),
        F("rollSpeed", "Vertical Roll", 0, -50, 50),
        F("rollBar", "Roll Bar Height (px)", 60, 0, 600), F("rollDark", "Roll Bar Darkness (%)", 80, 0, 100),
        F("wobble", "Sync Wobble (px)", 4, 0, 200), F("wobbleFreq", "Wobble Frequency", 10, 0, 200),
        F("thickDistort", "Thick Distortion (px)", 10, 0, 400), F("thickFreq", "Thick Frequency", 1, 0.1, 20),
        F("fineDistort", "Fine Distortion (px)", 2, 0, 100),
        F("rgbOffset", "RGB Offset (px)", 3, 0, 100),
        F("ghost", "Ghosting (%)", 12, 0, 100), F("ghostOffset", "Ghost Offset (px)", 24, 0, 400),
        F("bleed", "Colour Bleed (px)", 8, 0, 200),
        F("noiseAmount", "Static (%)", 12, 0, 100), F("noiseSize", "Static Size (px)", 1.5, 0.5, 20),
        F("interference", "Interference Bars (%)", 10, 0, 200), F("interferenceFreq", "Interference Frequency", 7, 0, 100),
        F("scanlines", "Scan Lines (%)", 30, 0, 100), F("scanSize", "Scan Line Size (px)", 2, 0.5, 20),
        F("flicker", "Flicker (%)", 5, 0, 100),
        F("desaturate", "Desaturate (%)", 15, 0, 100),
        F("contrast", "Contrast (%)", 100, 0, 300), F("brightness", "Brightness (%)", 0, -100, 100),
        F("vignette", "Vignette (%)", 40, 0, 200),
        I("seed", "Random Seed", 1, 0, 9999),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Bad Reception", "set": {}},
        {"name": "Rolling Picture", "set": {"rollSpeed": 3}},
        {"name": "Snowy Channel", "set": {"noiseAmount": 55, "ghost": 30, "desaturate": 50}},
        {"name": "Sync Loss", "set": {"wobble": 40, "thickDistort": 60, "fineDistort": 10}},
        {"name": "Old Black And White", "set": {"desaturate": 100, "scanlines": 50, "flicker": 20, "vignette": 90}},
        {"name": "Interference", "set": {"interference": 120, "interferenceFreq": 25, "noiseAmount": 20}},
        {"name": "Subtle CRT", "set": {"wobble": 1, "thickDistort": 0, "fineDistort": 0.5, "noiseAmount": 4,
                                         "ghost": 4, "bleed": 3}},
        {"name": "Broken Set", "set": {"rollSpeed": 12, "wobble": 25, "thickDistort": 120, "noiseAmount": 35,
                                         "rgbOffset": 15}},
    ]
    return fx("bad-tv", "Bad TV", "Bad TV", "Stylize",
              "An analog TV going wrong: vertical roll with a dark blanking bar, horizontal sync wobble, thick and fine"
              " distortion, RGB offset, ghosting, colour bleed, static, interference bars, scan lines, flicker,"
              " desaturation, contrast and vignette.", params, g.passes, presets=presets)


# ======================================================================== TVPixel
TP = PX + r"""
vec2 tp_curve(vec2 q_p) {
    vec2 q_c = q_p / aurea.layer.xy * 2.0 - 1.0;
    q_c *= 1.0 + dot(q_c, q_c) * curvature * 0.001;
    return (q_c * 0.5 + 0.5) * aurea.layer.xy;
}
vec3 tp_mask(vec2 q_f, vec2 q_ci) {         // q_f: position inside the cell 0..1
    int q_m = int(maskType + 0.5);
    float q_g = gap * 0.01;
    vec3 q_k = vec3(0.0);
    if (q_m == 0 || q_m == 3) {             // aperture grille / LCD: vertical RGB stripes
        float q_x = q_f.x * 3.0;
        float q_i = floor(q_x), q_fx = fract(q_x);
        float q_on = smoothstep(0.0, 0.15, q_fx - q_g * 0.5) * smoothstep(0.0, 0.15, 1.0 - q_g * 0.5 - q_fx);
        if (q_m == 3) q_on *= smoothstep(0.0, 0.1, q_f.y - q_g * 0.5) * smoothstep(0.0, 0.1, 1.0 - q_g * 0.5 - q_f.y);
        q_k = (q_i < 0.5 ? vec3(1.0, 0.0, 0.0) : (q_i < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0))) * q_on;
    } else if (q_m == 1) {                   // shadow mask: triads of round dots, offset every other row
        vec2 q_o[3]; q_o[0] = vec2(0.25, 0.3); q_o[1] = vec2(0.75, 0.3); q_o[2] = vec2(0.5, 0.75);
        float q_r = 0.22 * (1.0 - q_g * 0.6);
        q_k.r = 1.0 - smoothstep(q_r * 0.8, q_r, length(q_f - q_o[0]));
        q_k.g = 1.0 - smoothstep(q_r * 0.8, q_r, length(q_f - q_o[1]));
        q_k.b = 1.0 - smoothstep(q_r * 0.8, q_r, length(q_f - q_o[2]));
    } else if (q_m == 2) {                   // slot mask: stripes broken into slots, staggered per column
        float q_x = q_f.x * 3.0;
        float q_i = floor(q_x), q_fx = fract(q_x);
        float q_y = fract(q_f.y + (mod(q_ci.x, 2.0) < 1.0 ? 0.0 : 0.5));
        float q_on = smoothstep(0.0, 0.15, q_fx - q_g * 0.5) * smoothstep(0.0, 0.15, 1.0 - q_g * 0.5 - q_fx)
                   * smoothstep(0.0, 0.08, q_y - q_g * 0.4) * smoothstep(0.0, 0.08, 1.0 - q_g * 0.4 - q_y);
        q_k = (q_i < 0.5 ? vec3(1.0, 0.0, 0.0) : (q_i < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0))) * q_on;
    } else {                                 // LED: one round dot per pixel showing the full colour
        float q_r = 0.5 * (1.0 - q_g);
        q_k = vec3(1.0 - smoothstep(q_r * 0.85, q_r, length(q_f - 0.5)));
    }
    return q_k;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = tp_curve(px_px(uv));
    if (q_p.x < 0.0 || q_p.y < 0.0 || q_p.x > aurea.layer.x || q_p.y > aurea.layer.y) return vec4(0.0);
    float q_s = max(pixelSize * px_k(), 1.0);
    vec2 q_ci = floor(q_p / q_s);
    vec2 q_f = fract(q_p / q_s);
    vec4 q_c = sampleMode > 0.5 ? texture(tpbb, px_uv((q_ci + 0.5) * q_s)) : texture(aurea_source, px_uv((q_ci + 0.5) * q_s));
    vec3 q_k = tp_mask(q_f, q_ci);
    int q_m = int(maskType + 0.5);
    float q_comp = q_m == 4 ? 1.0 / 0.6 : (q_m == 1 ? 1.0 / 0.35 : 3.0 / 1.0);
    q_comp = mix(1.0, q_comp, compensation * 0.01);
    vec3 q_out = q_c.rgb * mix(vec3(1.0), q_k, maskStrength * 0.01) * mix(1.0, q_comp, maskStrength * 0.01);
    // scan lines across the cells
    if (scanlines > 0.0) q_out *= 1.0 - scanlines * 0.01 * pow(abs(q_f.y - 0.5) * 2.0, 2.0);
    // bloom from a blurred copy of the source
    q_out += texture(tpgb, uv).rgb * bloom * 0.01;
    vec2 q_v = q_p / aurea.layer.xy - 0.5;
    q_out *= 1.0 - dot(q_v, q_v) * vignette * 0.03;
    vec4 q_res = vec4(q_out * brightness * 0.01, keepAlpha > 0.5 ? q_c.a : 1.0);
    return mix(q_src, q_res, mixAmount * 0.01);
}
"""


def tv_pixel():
    g = G()
    dir_gauss(g, "tpb", "aurea_source", "pixelSize * 0.35 * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5,
              active="sampleMode > 0.5", prelude=PX)
    dir_gauss(g, "tpg", "aurea_source", "bloomRadius * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25,
              active="bloom > 0.0", prelude=PX)
    g.final(TP, ["tpbb", "tpgb"])
    params = [
        F("pixelSize", "Pixel Size (px)", 9, 1, 200),
        E("maskType", "Mask", ["Aperture Grille", "Shadow Mask", "Slot Mask", "LCD", "LED"], 0),
        F("gap", "Gap (%)", 20, 0, 90),
        F("maskStrength", "Mask Strength (%)", 100, 0, 100),
        F("compensation", "Brightness Compensation (%)", 70, 0, 100),
        E("sampleMode", "Sampling", ["Pixel Centre", "Averaged"], 1),
        F("scanlines", "Scan Lines (%)", 25, 0, 100),
        F("bloom", "Bloom (%)", 35, 0, 400), F("bloomRadius", "Bloom Radius (px)", 14, 0, 300),
        F("curvature", "Screen Curvature", 0, 0, 300),
        F("vignette", "Vignette (%)", 0, 0, 200),
        F("brightness", "Brightness (%)", 100, 0, 400),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Trinitron", "set": {}},
        {"name": "Shadow Mask CRT", "set": {"maskType": 1, "pixelSize": 10, "curvature": 60, "vignette": 50}},
        {"name": "Slot Mask Arcade", "set": {"maskType": 2, "pixelSize": 8, "bloom": 60, "curvature": 40}},
        {"name": "LCD Close-Up", "set": {"maskType": 3, "pixelSize": 18, "bloom": 10, "scanlines": 0}},
        {"name": "LED Wall", "set": {"maskType": 4, "pixelSize": 14, "gap": 35, "bloom": 80, "scanlines": 0}},
        {"name": "Fine Phosphor", "set": {"pixelSize": 4, "bloom": 50}},
        {"name": "Giant Pixels", "set": {"pixelSize": 40, "sampleMode": 0}},
    ]
    return fx("tvpixel", "TVPixel", "TVPixel", "Stylize",
              "A display seen up close: the picture sampled per cell (centre or averaged) through aperture-grille,"
              " shadow-mask, slot-mask, LCD or LED subpixel masks with gap, strength and brightness compensation, scan"
              " lines, bloom, screen curvature and vignette.", params, g.passes, presets=presets)


# ======================================================================== Dot Pixels
DP = PX + r"""
float dp_shape(vec2 q_d, float q_r) {        // signed distance-like coverage for the dot shape, q_d in px from centre
    int q_s = int(dotShape + 0.5);
    float q_dd;
    if (q_s == 0) q_dd = length(q_d);
    else if (q_s == 1) q_dd = max(abs(q_d.x), abs(q_d.y));
    else if (q_s == 2) { vec2 q_q = abs(q_d) - vec2(q_r * 0.55); q_dd = length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) + q_r * 0.45; }
    else if (q_s == 3) q_dd = (abs(q_d.x) + abs(q_d.y)) * 0.7071;
    else if (q_s == 4) q_dd = min(max(abs(q_d.x) * 3.0, abs(q_d.y)), max(abs(q_d.x), abs(q_d.y) * 3.0));
    else q_dd = abs(length(q_d) - q_r * 0.7) + q_r * 0.7;      // ring
    return 1.0 - smoothstep(q_r - 0.8, q_r + 0.4, q_dd);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_rot(px_px(uv) - aurea.layer.xy * 0.5, -gridAngle) + aurea.layer.xy * 0.5;
    float q_s = max(spacing * px_k(), 2.0);
    vec2 q_ci, q_ctr;
    if (gridType > 0.5) {                     // hex grid
        vec2 q_r = vec2(1.0, 0.8660254) * q_s;
        float q_row = floor(q_p.y / q_r.y);
        float q_off = mod(q_row, 2.0) < 1.0 ? 0.0 : 0.5;
        float q_col = floor(q_p.x / q_r.x - q_off);
        // check the two candidate rows
        float q_best = 1e9;
        for (int q_j = -1; q_j <= 1; ++q_j) for (int q_i = -1; q_i <= 1; ++q_i) {
            float q_rr = q_row + float(q_j);
            float q_oo = mod(q_rr, 2.0) < 1.0 ? 0.0 : 0.5;
            vec2 q_c = vec2((floor(q_p.x / q_r.x - q_oo) + float(q_i) + 0.5 + q_oo) * q_r.x, (q_rr + 0.5) * q_r.y);
            float q_d = length(q_p - q_c);
            if (q_d < q_best) { q_best = q_d; q_ctr = q_c; q_ci = vec2(q_col, q_rr); }
        }
    } else {
        q_ci = floor(q_p / q_s);
        q_ctr = (q_ci + 0.5) * q_s;
    }
    vec2 q_su = px_uv(px_rot(q_ctr - aurea.layer.xy * 0.5, gridAngle) + aurea.layer.xy * 0.5);
    vec4 q_c = sampleMode > 0.5 ? texture(dpbb, q_su) : texture(aurea_source, q_su);
    vec3 q_st = px_tosrgb(aurea_unpremultiply(q_c).rgb);
    float q_l = px_l(q_st) * q_c.a;
    float q_r = q_s * 0.5 * dotSize * 0.01;
    if (sizeFromLuma > 0.0) q_r *= mix(1.0, sqrt(clamp(invertSize > 0.5 ? 1.0 - q_l : q_l, 0.0, 1.0)), sizeFromLuma * 0.01);
    float q_cov = dp_shape(q_p - q_ctr, q_r);
    float q_off = dp_shape(q_p - q_ctr, q_s * 0.5 * dotSize * 0.01);
    vec3 q_lit;
    int q_cm = int(colorMode + 0.5);
    if (q_cm == 0) q_lit = q_c.rgb / max(q_c.a, 1e-4);
    else if (q_cm == 1) q_lit = px_tolin(dotColor.rgb) * q_l * 1.5;
    else q_lit = px_tolin(dotGradient(clamp(q_l, 0.0, 1.0)).rgb);
    q_lit = floor(px_tosrgb(q_lit) * max(levels, 1.0) + 0.5) / max(levels, 1.0);
    q_lit = px_tolin(q_lit) * brightness * 0.01;
    // bevel highlight: lighter towards the upper left of each dot
    vec2 q_dn = (q_p - q_ctr) / max(q_r, 1e-3);
    q_lit *= 1.0 + bevel * 0.01 * (0.5 - 0.5 * dot(normalize(q_dn + 1e-5), vec2(0.7071))) * length(q_dn) * 0.6;
    vec3 q_bg = px_tolin(bgColor.rgb);
    vec3 q_unlit = px_tolin(offColor.rgb);
    vec3 q_out = mix(q_bg, q_unlit, q_off * offDots * 0.01);
    q_out = mix(q_out, q_lit, q_cov);
    q_out += texture(dpgb, uv).rgb * glow * 0.01;
    float q_a = transparentBg > 0.5 ? max(q_cov, q_off * offDots * 0.01) : 1.0;
    vec4 q_res = transparentBg > 0.5 ? vec4(q_out * q_a, q_a) : vec4(q_out, 1.0);
    return mix(q_src, q_res, mixAmount * 0.01);
}
"""


def dot_pixels():
    g = G()
    dir_gauss(g, "dpb", "aurea_source", "spacing * 0.3 * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5,
              active="sampleMode > 0.5", prelude=PX)
    dir_gauss(g, "dpg", "aurea_source", "glowRadius * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25,
              active="glow > 0.0", prelude=PX)
    g.final(DP, ["dpbb", "dpgb"])
    params = [
        F("spacing", "Dot Spacing (px)", 12, 2, 400),
        F("dotSize", "Dot Size (%)", 80, 1, 150),
        E("dotShape", "Dot Shape", ["Circle", "Square", "Rounded Square", "Diamond", "Cross", "Ring"], 0),
        E("gridType", "Grid", ["Square", "Hexagonal"], 0),
        A("gridAngle", "Grid Angle", 0),
        F("sizeFromLuma", "Size From Brightness (%)", 0, 0, 100),
        B("invertSize", "Bigger Dots In Dark Areas", False),
        E("sampleMode", "Sampling", ["Dot Centre", "Averaged"], 1),
        E("colorMode", "Colour", ["Source", "Mono", "Gradient"], 0),
        C("dotColor", "Mono Colour", "#FF7A1A"),
        GR("dotGradient", "Gradient"),
        F("levels", "Colour Levels", 255, 1, 255),
        F("brightness", "Brightness (%)", 100, 0, 400),
        F("bevel", "Bevel Highlight (%)", 0, 0, 200),
        C("offColor", "Unlit Dot Colour", "#1A1A1A"), F("offDots", "Unlit Dots (%)", 60, 0, 100),
        C("bgColor", "Background", "#050505"),
        B("transparentBg", "Transparent Background", False),
        F("glow", "Glow (%)", 25, 0, 400), F("glowRadius", "Glow Radius (px)", 10, 0, 300),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "LED Matrix", "set": {}},
        {"name": "Amber Dot Display", "set": {"colorMode": 1, "spacing": 10, "glow": 50}},
        {"name": "Halftone Dots", "set": {"sizeFromLuma": 100, "invertSize": True, "dotSize": 120, "offDots": 0, "bgColor": "#FFFFFF",
                                            "colorMode": 1, "dotColor": "#111111", "glow": 0}},
        {"name": "Hex LED", "set": {"gridType": 1, "spacing": 14}},
        {"name": "Square Pixels", "set": {"dotShape": 1, "dotSize": 92, "glow": 0, "offDots": 0}},
        {"name": "Stadium Screen", "set": {"spacing": 6, "glow": 60, "levels": 32}},
        {"name": "Ring Lights", "set": {"dotShape": 5, "spacing": 22, "glow": 70}},
        {"name": "Retro 8 Colours", "set": {"levels": 1, "spacing": 16, "dotShape": 2, "bevel": 60}},
    ]
    return fx("dot-pixels", "Dot Pixels", "Dot Pixels", "Stylize",
              "LED dot matrix: square or hexagonal grid at any angle, circle / square / rounded / diamond / cross / ring"
              " dots, size from brightness, centre or averaged sampling, source / mono / gradient colour with level"
              " quantisation, bevel highlight, unlit dots, background, transparency and glow.",
              params, g.passes, presets=presets)


# ======================================================================== Separate RGB
SR = PX + r"""
vec2 sr_xf(vec2 q_p, vec2 q_off, float q_sc, float q_rot, float q_k) {
    vec2 q_a = px_pt(anchor);
    vec2 q_d = q_p - q_a;
    // radial lens split: channels scale away from the anchor more towards the edge
    q_d *= 1.0 + q_k * radialSplit * 0.00005 * length(q_d) / max(aurea.layer.x * 0.5, 1.0);
    float q_t = aurea.time.x * wobbleSpeed;
    vec2 q_w = vec2(q_noise(vec3(q_t, q_k * 3.1, seed)), q_noise(vec3(q_t + 5.0, q_k * 3.1, seed))) * wobble;
    q_d = px_rot(q_d - (q_off + q_w) * px_k(), -q_rot) / max(q_sc * 0.01, 1e-3);
    return q_a + q_d;
}
vec4 sr_get(vec2 q_p) {
    if (edges > 0.5) q_p = clamp(q_p, vec2(0.5), aurea.layer.xy - 0.5);
    return texture(aurea_source, px_uv(q_p));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec4 q_r = sr_get(sr_xf(q_p, redOffset, redScale, redRotation, -1.0));
    vec4 q_g = sr_get(sr_xf(q_p, greenOffset, greenScale, greenRotation, 0.0));
    vec4 q_b = sr_get(sr_xf(q_p, blueOffset, blueScale, blueRotation, 1.0));
    vec3 q_cr = px_tolin(colorR.rgb), q_cg = px_tolin(colorG.rgb), q_cb = px_tolin(colorB.rgb);
    // each separated copy carries one channel, tinted by its channel colour
    vec3 q_er = q_r.r * q_cr * redOpacity * 0.01;
    vec3 q_eg = q_g.g * q_cg * greenOpacity * 0.01;
    vec3 q_eb = q_b.b * q_cb * blueOpacity * 0.01;
    float q_ar = q_r.a * redOpacity * 0.01, q_ag = q_g.a * greenOpacity * 0.01, q_ab = q_b.a * blueOpacity * 0.01;
    vec4 q_out;
    if (combine < 0.5) {
        q_out = vec4(q_er + q_eg + q_eb, max(max(q_ar, q_ag), q_ab));
    } else {
        vec3 q_x = vec3(0.0);
        q_x = q_x + q_er - q_x * q_er; q_x = q_x + q_eg - q_x * q_eg; q_x = q_x + q_eb - q_x * q_eb;
        q_out = vec4(q_x, max(max(q_ar, q_ag), q_ab));
    }
    if (bgBlack > 0.5) q_out = vec4(q_out.rgb, 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def separate_rgb():
    # offsets are plain numbers per axis (point params are positions in layer space)
    params = [
        PT("anchor", "Anchor", (0.5, 0.5)),
        F("redX", "Red Offset X (px)", -8, -2000, 2000), F("redY", "Red Offset Y (px)", 0, -2000, 2000),
        F("redScale", "Red Scale (%)", 100, 1, 1000), A("redRotation", "Red Rotation", 0),
        F("redOpacity", "Red Opacity (%)", 100, 0, 100),
        F("greenX", "Green Offset X (px)", 0, -2000, 2000), F("greenY", "Green Offset Y (px)", 0, -2000, 2000),
        F("greenScale", "Green Scale (%)", 100, 1, 1000), A("greenRotation", "Green Rotation", 0),
        F("greenOpacity", "Green Opacity (%)", 100, 0, 100),
        F("blueX", "Blue Offset X (px)", 8, -2000, 2000), F("blueY", "Blue Offset Y (px)", 0, -2000, 2000),
        F("blueScale", "Blue Scale (%)", 100, 1, 1000), A("blueRotation", "Blue Rotation", 0),
        F("blueOpacity", "Blue Opacity (%)", 100, 0, 100),
        F("radialSplit", "Radial Lens Split", 0, -1000, 1000),
        F("wobble", "Wobble (px)", 0, 0, 400), F("wobbleSpeed", "Wobble Speed", 2, 0, 30),
        C("colorR", "Red Channel Colour", "#FF0000"), C("colorG", "Green Channel Colour", "#00FF00"),
        C("colorB", "Blue Channel Colour", "#0000FF"),
        E("combine", "Combine", ["Add", "Screen"], 0),
        B("edges", "Repeat Edges", False),
        B("bgBlack", "Black Background", False),
        I("seed", "Random Seed", 1, 0, 9999),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    body = SR.replace("redOffset", "vec2(redX, redY)").replace("greenOffset", "vec2(greenX, greenY)") \
             .replace("blueOffset", "vec2(blueX, blueY)")
    g = G()
    g.final(body)
    presets = [
        {"name": "Classic Split", "set": {}},
        {"name": "Vertical Split", "set": {"redX": 0, "redY": -10, "blueX": 0, "blueY": 10}},
        {"name": "Lens Fringe", "set": {"redX": 0, "blueX": 0, "radialSplit": 400}},
        {"name": "Zoom Split", "set": {"redX": 0, "blueX": 0, "redScale": 103, "blueScale": 97}},
        {"name": "Twisted Channels", "set": {"redX": 0, "blueX": 0, "redRotation": -3, "blueRotation": 3}},
        {"name": "Shaky Channels", "set": {"wobble": 12, "wobbleSpeed": 6}},
        {"name": "Cyan Magenta Yellow", "set": {"colorR": "#00FFFF", "colorG": "#FF00FF", "colorB": "#FFFF00",
                                                  "combine": 1, "bgBlack": True}},
        {"name": "Wide Split", "set": {"redX": -40, "blueX": 40, "greenY": 10}},
    ]
    return fx("separate-rgb", "Separate RGB", "Separate RGB", "Stylize",
              "Splits the picture into red, green and blue copies with their own offset, scale, rotation and opacity"
              " around a shared anchor, an optional radial lens split and noise wobble, custom channel colours and add"
              " or screen recombination.", params, g.passes, presets=presets)


EFFECTS = [data_glitch(), bad_tv(), tv_pixel(), dot_pixels(), separate_rgb()]
