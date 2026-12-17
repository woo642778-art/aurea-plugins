"""Zaebects Signal counterpart: analog composite video, encoded and decoded for real.

  ze  encode: per scanline (Lines), the picture is sampled through the sync faults (line jitter, TV bend / hook,
      horizontal hold tilt, vertical roll with the blanking bar), converted to YIQ (NTSC) or YUV (PAL) and modulated
      onto a colour subcarrier (Subcarrier Cycles per line; NTSC turns the phase half a cycle every line and frame,
      PAL flips V every line). The transmission then adds AGC gain, black level, white clip, gaussian noise, impulse
      snow, a multipath ghost, an interference carrier and tape dropouts.
  zd  decode: luma separation by low-pass, carrier notch (one carrier period box) or 1-line comb; chroma = composite
      minus luma, demodulated with the decoder's own carrier (hue error, phase noise).
  final: chroma low-pass at its own bandwidth (bleed), chroma delay, PAL delay-line averaging, saturation, peaking
      sharpness, YIQ / YUV -> RGB, optional scanline mask.
"""
from lib import F, I, A, C, B, E, vis
from px_common import G, PX, fx

SCOMMON = PX + r"""
const float SG_TAU = 6.28318531;
float sg_lines() { return max(lines, 16.0); }
float sg_lh() { return aurea.layer.y / sg_lines(); }                    // scanline height (layer px)
float sg_line(vec2 q_p) { return floor(q_p.y / sg_lh()); }
float sg_t() { return aurea.time.x * timeSpeed * 0.01 + timeOffset; }
float sg_frame() { return floor(sg_t() * 29.97); }
float sg_h(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, seed + 0.37)); }
float sg_n1(float q_x, float q_s) {                                    // smooth 1D value noise
    float q_i = floor(q_x), q_f = fract(q_x);
    return mix(sg_h(q_i, q_s), sg_h(q_i + 1.0, q_s), q_f * q_f * (3.0 - 2.0 * q_f)) * 2.0 - 1.0;
}
bool sg_pal() { return standard > 0.5; }
// subcarrier phase at layer px x on line q_l (cycles counted across the active line)
float sg_phase(float q_x, float q_l) {
    float q_ph = q_x / aurea.layer.x * subcarrier;
    if (!sg_pal()) q_ph += 0.5 * q_l + (dotCrawl > 0.5 ? 0.5 * sg_frame() : 0.0);
    else q_ph += 0.25 * q_l + (dotCrawl > 0.5 ? 0.25 * sg_frame() : 0.0);
    return q_ph * SG_TAU;
}
float sg_vsign(float q_l) { return sg_pal() ? (mod(q_l, 2.0) < 0.5 ? 1.0 : -1.0) : 1.0; }
vec3 sg_toyuv(vec3 q_c) {          // display-referred RGB -> Y + (I,Q) for NTSC or (U,V) for PAL
    float q_y = dot(q_c, vec3(0.299, 0.587, 0.114));
    if (sg_pal()) return vec3(q_y, 0.492 * (q_c.b - q_y), 0.877 * (q_c.r - q_y));
    return vec3(q_y, 0.5959 * q_c.r - 0.2746 * q_c.g - 0.3213 * q_c.b, 0.2115 * q_c.r - 0.5227 * q_c.g + 0.3112 * q_c.b);
}
vec3 sg_torgb(vec3 q_v) {
    if (sg_pal()) return vec3(q_v.x + 1.140 * q_v.z, q_v.x - 0.395 * q_v.y - 0.581 * q_v.z, q_v.x + 2.032 * q_v.y);
    return vec3(q_v.x + 0.956 * q_v.y + 0.619 * q_v.z, q_v.x - 0.272 * q_v.y - 0.647 * q_v.z,
                q_v.x - 1.106 * q_v.y + 1.703 * q_v.z);
}
"""

ENCODE = SCOMMON + r"""
// where line q_l samples the picture: sync faults move the read position; returns layer px x offset and blank flag
vec4 sg_fetch(float q_x, float q_l) {
    float q_t = sg_t();
    float q_L = sg_lines();
    // vertical roll: the frame slides up, the blanking interval shows as a black bar
    float q_roll = q_t * rollSpeed;
    float q_lv = q_l + q_roll * q_L;
    float q_period = q_L * (1.0 + blankBar * 0.01);
    float q_lm = mod(q_lv, q_period);
    if (q_lm >= q_L) return vec4(0.0, 0.0, 0.0, 1.0);                 // inside the blanking bar
    float q_y = (q_lm + 0.5) * sg_lh();
    float q_v = q_lm / q_L;
    // horizontal faults
    float q_dx = 0.0;
    q_dx += (sg_h(q_l, sg_frame() + 3.0) * 2.0 - 1.0) * lineJitter * px_k();
    q_dx += sg_n1(q_l * 0.05 + q_t * 3.0, 5.0) * waveJitter * px_k();
    float q_bh = max(bendHeight * 0.01, 0.01);
    q_dx += bendAmount * px_k() * exp(-q_v / q_bh) * (1.0 + 0.35 * sg_n1(q_t * bendWobble, 7.0));
    q_dx += q_lm * hHold * 0.01 * px_k();
    float q_xs = q_x - q_dx;
    float q_W = aurea.layer.x;
    float q_blank = 0.0;
    if (hHold != 0.0) {                                                // lost horizontal hold: lines wrap with a sync bar
        float q_pw = q_W * 1.12;
        q_xs = mod(q_xs, q_pw);
        if (q_xs >= q_W) q_blank = 1.0;
    }
    return vec4(q_xs, q_y, q_blank, 0.0);
}
float sg_comp(float q_x, float q_l) {         // composite signal value at layer px x on line q_l (IRE-like 0..1)
    vec4 q_f = sg_fetch(q_x, q_l);
    if (q_f.w > 0.5) return -0.3;                                       // vertical blanking: sync level
    if (q_f.z > 0.5) return -0.3;
    vec4 q_c = texture(aurea_source, px_uv(q_f.xy));
    vec3 q_rgb = clamp(px_tosrgb(aurea_unpremultiply(q_c).rgb * q_c.a), 0.0, 1.5);
    vec3 q_yuv = sg_toyuv(q_rgb);
    float q_ph = sg_phase(q_x, q_l);
    float q_s = q_yuv.x + chromaLevel * 0.01 * (q_yuv.y * sin(q_ph) + sg_vsign(q_l) * q_yuv.z * cos(q_ph));
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_l = sg_line(q_p);
    float q_x = q_p.x;
    float q_fr = sg_frame();
    float q_s = sg_comp(q_x, q_l);
    // multipath ghost: a delayed, weaker copy of the signal
    if (ghostAmount != 0.0) q_s += ghostAmount * 0.01 * sg_comp(q_x - ghostDelay * px_k(), q_l);
    // AGC and levels
    q_s = q_s * gain * 0.01 + blackLevel * 0.01;
    // interference carrier (diagonal moire bars)
    if (interference > 0.0) {
        vec2 q_d = px_rot(vec2(1.0, 0.0), interferenceAngle);
        float q_ip = dot(vec2(q_x, q_l * sg_lh()), q_d) / max(interferenceSize * px_k(), 0.5);
        q_s += interference * 0.01 * 0.3 * sin(SG_TAU * (q_ip + sg_t() * interferenceSpeed));
    }
    // noise: gaussian (box-muller) per sample and frame, horizontally correlated by the sample width
    float q_sx = floor(q_x / max(noiseGrain * px_k(), 0.5));
    float q_u1 = max(sg_h(q_sx + q_l * 3001.0, q_fr + 11.0), 1e-4), q_u2 = sg_h(q_sx + q_l * 3001.0, q_fr + 12.0);
    q_s += sqrt(-2.0 * log(q_u1)) * cos(SG_TAU * q_u2) * noise * 0.01 * 0.25;
    // impulse snow of a weak signal
    if (snow > 0.0 && sg_h(q_sx * 1.7 + q_l * 911.0, q_fr + 13.0) < snow * 0.0005) q_s += 0.9 * (sg_h(q_sx, q_fr + 14.0) < 0.6 ? 1.0 : -0.6);
    // tape dropouts: random white streaks along a line
    if (dropouts > 0.0) {
        float q_seg = floor(q_x / max(dropLength * px_k(), 1.0));
        float q_dr = sg_h(q_l * 13.0 + q_seg, q_fr + 15.0);
        if (q_dr < dropouts * 0.0008) {
            float q_f = fract(q_x / max(dropLength * px_k(), 1.0));
            q_s = mix(q_s, 1.05, smoothstep(0.0, 0.15, q_f) * smoothstep(1.0, 0.7, q_f));
        }
    }
    // white clip / sync crush
    q_s = clamp(q_s, -0.3, whiteClip * 0.01);
    return vec4(q_s, 0.0, 0.0, 1.0);
}
"""

DECODE = SCOMMON + r"""
float sg_c(float q_x, float q_y) { return texture(ze, px_uv(vec2(q_x, q_y))).r; }
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_l = sg_line(q_p);
    float q_yc = (q_l + 0.5) * sg_lh();
    float q_c = sg_c(q_p.x, q_yc);
    float q_per = aurea.layer.x / max(subcarrier, 1.0);                // one carrier period in layer px
    int q_mode = int(lumaFilter + 0.5);
    float q_y;
    if (q_mode == 2 && !sg_pal()) {
        // 1-line comb: the carrier is inverted on the previous line
        q_y = 0.5 * (q_c + sg_c(q_p.x, q_yc - sg_lh()));
    } else if (q_mode == 1 || q_mode == 2) {
        // notch: average over exactly one carrier period
        float q_acc = 0.0;
        for (int q_i = 0; q_i < 16; ++q_i) q_acc += sg_c(q_p.x + (float(q_i) + 0.5) / 16.0 * q_per - 0.5 * q_per, q_yc);
        q_y = q_acc / 16.0;
    } else {
        // gaussian low-pass, sigma in carrier periods
        float q_sig = max(lumaBandwidth, 0.05) * q_per;
        float q_acc = 0.0, q_w = 0.0;
        for (int q_i = -12; q_i <= 12; ++q_i) {
            float q_o = float(q_i) * q_sig / 4.0;
            float q_k = exp(-0.5 * (q_o * q_o) / (q_sig * q_sig));
            q_acc += sg_c(q_p.x + q_o, q_yc) * q_k; q_w += q_k;
        }
        q_y = q_acc / q_w;
    }
    float q_ch = q_c - q_y;
    // decoder carrier: hue control, phase noise per line
    float q_ph = sg_phase(q_p.x, q_l) + hue
               + (sg_h(q_l, sg_frame() + 21.0) * 2.0 - 1.0) * radians(phaseNoise);
    return vec4(q_y, 2.0 * q_ch * sin(q_ph), 2.0 * q_ch * cos(q_ph) * sg_vsign(q_l), 1.0);
}
"""

FINAL = SCOMMON + r"""
vec3 sg_d(float q_x, float q_y) { return texture(zd, px_uv(vec2(q_x, q_y))).rgb; }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_l = sg_line(q_p);
    float q_yc = (q_l + 0.5) * sg_lh();
    float q_per = aurea.layer.x / max(subcarrier, 1.0);
    // chroma low-pass (bleed) and luma for peaking
    float q_sig = max(chromaBandwidth, 0.2) * q_per;
    vec2 q_uv = vec2(0.0); float q_w = 0.0;
    float q_lb = 0.0, q_lw = 0.0;
    float q_lsig = max(sharpRadius, 0.2) * q_per * 0.5;
    float q_cd = chromaDelay * px_k();                                // chroma arrives late: shift it, not its phase
    for (int q_i = -12; q_i <= 12; ++q_i) {
        float q_o = float(q_i) * q_sig / 4.0;
        float q_k = exp(-0.5 * (q_o * q_o) / (q_sig * q_sig));
        q_uv += sg_d(q_p.x - q_cd + q_o, q_yc).yz * q_k; q_w += q_k;
        float q_o2 = float(q_i) * q_lsig / 4.0;
        float q_k2 = exp(-0.5 * (q_o2 * q_o2) / (q_lsig * q_lsig));
        q_lb += sg_d(q_p.x + q_o2, q_yc).x * q_k2; q_lw += q_k2;
    }
    q_uv /= q_w; q_lb /= q_lw;
    if (sg_pal() && palDelayLine > 0.5) {         // average with the previous line: cancels hue errors
        vec2 q_pv = vec2(0.0); float q_pw = 0.0;
        for (int q_i = -6; q_i <= 6; ++q_i) {
            float q_o = float(q_i) * q_sig / 2.0;
            float q_k = exp(-0.5 * (q_o * q_o) / (q_sig * q_sig));
            q_pv += sg_d(q_p.x - q_cd + q_o, q_yc - sg_lh()).yz * q_k; q_pw += q_k;
        }
        q_uv = 0.5 * (q_uv + q_pv / q_pw);
    }
    float q_y = sg_d(q_p.x, q_yc).x;
    q_y += (q_y - q_lb) * sharpness * 0.01 * 2.0;                     // peaking (ringing when strong)
    q_uv *= saturation * 0.01;
    vec3 q_rgb = sg_torgb(vec3(q_y, q_uv));
    q_rgb = clamp(q_rgb, 0.0, 1.2);
    // scanline mask
    if (scanlines > 0.0) {
        float q_f = fract(q_p.y / sg_lh());
        float q_m = mix(1.0, 0.25 + 0.75 * sin(3.14159265 * q_f), scanlines * 0.01);
        q_rgb *= q_m;
    }
    vec3 q_lin = px_tolin(q_rgb);
    vec4 q_out = vec4(q_lin, 1.0);
    if (keepAlpha > 0.5) q_out = vec4(q_lin * q_src.a, q_src.a);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def signal():
    g = G()
    g.add(ENCODE, "ze", 1.0)
    g.add(DECODE, "zd", 1.0, ["ze"])
    g.final(FINAL, ["zd"])
    params = [
        E("standard", "Standard", ["NTSC", "PAL"], 0),
        F("lines", "Lines", 480, 32, 1200),
        F("subcarrier", "Subcarrier Cycles Per Line", 190, 20, 600),
        B("dotCrawl", "Dot Crawl (frame phase)", True),
        # decoder
        E("lumaFilter", "Luma Separation", ["Low-pass", "Notch", "Comb"], 1),
        vis(F("lumaBandwidth", "Luma Low-pass (carrier periods)", 0.6, 0.05, 8), "lumaFilter", 0),
        F("chromaBandwidth", "Chroma Bandwidth (carrier periods)", 3, 0.2, 40),
        F("chromaLevel", "Chroma Level (%)", 100, 0, 300),
        F("chromaDelay", "Chroma Delay (px)", 6, -100, 100),
        A("hue", "Hue", 0),
        F("phaseNoise", "Phase Noise (degrees)", 4, 0, 180),
        F("saturation", "Saturation (%)", 100, 0, 300),
        vis(B("palDelayLine", "PAL Delay Line", True), "standard", 1),
        F("sharpness", "Sharpness (%)", 35, -100, 300),
        F("sharpRadius", "Sharpness Radius", 1.5, 0.2, 10),
        # transmission
        F("gain", "Gain (%)", 100, 0, 300),
        F("blackLevel", "Black Level (%)", 0, -50, 50),
        F("whiteClip", "White Clip (%)", 110, 50, 150),
        F("noise", "Noise (%)", 12, 0, 300),
        F("noiseGrain", "Noise Grain (px)", 1.5, 0.5, 20),
        F("snow", "Snow (%)", 0, 0, 100),
        F("ghostAmount", "Ghost (%)", 12, -100, 100),
        F("ghostDelay", "Ghost Delay (px)", 30, 0, 600),
        F("interference", "Interference (%)", 0, 0, 100),
        F("interferenceSize", "Interference Size (px)", 9, 1, 400),
        A("interferenceAngle", "Interference Angle", 30),
        F("interferenceSpeed", "Interference Speed", 4, -60, 60),
        F("dropouts", "Dropouts (%)", 0, 0, 100),
        F("dropLength", "Dropout Length (px)", 160, 4, 2000),
        # sync
        F("lineJitter", "Line Jitter (px)", 1.5, 0, 100),
        F("waveJitter", "Wave Jitter (px)", 2, 0, 200),
        F("bendAmount", "TV Bend (px)", 18, -400, 400),
        F("bendHeight", "Bend Height (%)", 8, 1, 100),
        F("bendWobble", "Bend Wobble Speed", 2, 0, 30),
        F("hHold", "Horizontal Hold (px per line)", 0, -40, 40),
        F("rollSpeed", "Vertical Roll (frames per second)", 0, -10, 10),
        F("blankBar", "Blanking Bar (%)", 8, 0, 50),
        # time and output
        F("timeSpeed", "Time Speed (%)", 100, 0, 1000),
        F("timeOffset", "Time Offset (s)", 0, -1000, 1000),
        I("seed", "Random Seed", 1, 0, 9999),
        F("scanlines", "Scanlines (%)", 0, 0, 100),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Composite Cable", "set": {}},
        {"name": "Clean Broadcast", "set": {"noise": 3, "ghostAmount": 0, "lineJitter": 0.3, "waveJitter": 0,
                                              "bendAmount": 0, "phaseNoise": 1, "chromaDelay": 2, "lumaFilter": 2}},
        {"name": "Weak Antenna", "set": {"noise": 90, "snow": 40, "ghostAmount": 35, "ghostDelay": 70,
                                           "chromaLevel": 60, "lineJitter": 4}},
        {"name": "Worn VHS", "set": {"chromaBandwidth": 12, "chromaDelay": 18, "lumaFilter": 0, "lumaBandwidth": 1.6,
                                       "bendAmount": 45, "bendHeight": 10, "dropouts": 25, "noise": 25,
                                       "waveJitter": 6, "sharpness": 80}},
        {"name": "Rainbow Dot Crawl", "set": {"subcarrier": 90, "lumaFilter": 0, "lumaBandwidth": 0.15,
                                                "chromaBandwidth": 1, "chromaLevel": 160}},
        {"name": "Rolling Picture", "set": {"rollSpeed": 1.2, "blankBar": 12, "noise": 30}},
        {"name": "Lost Horizontal Hold", "set": {"hHold": 6, "noise": 30, "lineJitter": 6}},
        {"name": "RF Interference", "set": {"interference": 60, "interferenceSize": 6, "interferenceSpeed": 12,
                                              "noise": 25}},
        {"name": "PAL Broadcast", "set": {"standard": 1, "subcarrier": 230, "lines": 576, "noise": 8}},
        {"name": "PAL Hue Errors", "set": {"standard": 1, "subcarrier": 230, "lines": 576, "palDelayLine": False,
                                             "phaseNoise": 25}},
        {"name": "Low Res Retro Feed", "set": {"lines": 240, "subcarrier": 110, "scanlines": 60, "noise": 18}},
        {"name": "Total Signal Loss", "set": {"noise": 250, "snow": 100, "chromaLevel": 20, "rollSpeed": 3,
                                                "hHold": 12, "dropouts": 60, "gain": 60}},
    ]
    return fx("zb-signal", "Signal", "Signal", "Stylize",
              "Analog composite video encoded and decoded for real: picture sampled per scanline through sync faults"
              " (line jitter, TV bend, horizontal hold, vertical roll and blanking bar), YIQ / YUV onto an NTSC or"
              " PAL colour subcarrier with dot crawl, then gain, black level, white clip, gaussian noise, snow,"
              " multipath ghost, interference and dropouts. The decoder separates luma by low-pass, notch or comb,"
              " demodulates chroma with hue error and phase noise, low-passes it (bleed, delay), applies the PAL"
              " delay line, saturation and peaking, and converts back to RGB.",
              params, g.passes, presets=presets)


EFFECTS = [signal()]
