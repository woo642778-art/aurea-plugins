"""Zaebects Modulation counterpart: the picture as frequency-modulated waves.

Every scan band (Distortion = number of bands across the frame) carries one wave per colour channel. The channel
value (Greyscale, RGB, CMY, CMYK or HSV) sets the wave's instantaneous frequency: Omega is the base wavelength,
Phase how strongly the colour bends the frequency. The phase is the running integral of the frequency along the
scan, computed exactly with a Hillis-Steele prefix sum (11 doubling passes on a scan-aligned grid, phases kept as
fractions of a cycle so precision does not drift). The waves are drawn as traces, stripes, filled bars or pulse
width (duty cycle = value), recombined in the colour mode's own space (CMY subtracts inks from white so the key
appears where all three overlap; CMYK modulates K on its own), and low-passed along the scan by three fixed filters
and one adjustable filter (a very low cutoff smears the waves back into a soft picture).
"""
from lib import F, I, A, C, B, E, vis
from px_common import G, PX, fx, dir_gauss

NPREFIX = 11

MCOMMON = PX + r"""
const float ZM_TAU = 6.28318531;
vec2 zm_dir() {
    float q_a = (direction > 0.5 ? 1.5707963 : 0.0) + scanAngle;
    vec2 q_d = vec2(cos(q_a), sin(q_a));
    return reverse > 0.5 ? -q_d : q_d;
}
vec2 zm_nrm() { vec2 q_d = zm_dir(); return vec2(-q_d.y, q_d.x); }
vec2 zm_c() { return aurea.layer.xy * 0.5; }
float zm_diag() { return length(aurea.layer.xy); }
float zm_bandh() {                    // band height: the frame's extent across the scan, split in Distortion bands
    vec2 q_n = abs(zm_nrm());
    return (q_n.x * aurea.layer.x + q_n.y * aurea.layer.y) / max(distortion, 1.0);
}
float zm_omega() { return max(omega * aurea.layer.x / 1920.0, 0.5); }      // base wavelength (layer px)
// channel values of the picture at layer px q_p in the chosen colour mode
vec4 zm_values(vec2 q_p) {
    vec4 q_c = texture(aurea_source, px_uv(q_p));
    vec3 q_rgb = clamp(px_tosrgb(aurea_unpremultiply(q_c).rgb), 0.0, 1.0) * q_c.a;
    if (invertInput > 0.5) q_rgb = 1.0 - q_rgb;
    int q_m = int(colorMode + 0.5);
    vec4 q_v;
    if (q_m == 0) q_v = vec4(px_l(q_rgb));
    else if (q_m == 1) q_v = vec4(q_rgb, 0.0);
    else if (q_m == 2) q_v = vec4(1.0 - q_rgb, 0.0);
    else if (q_m == 3) {
        float q_k = 1.0 - max(max(q_rgb.r, q_rgb.g), q_rgb.b);
        vec3 q_cmy = (1.0 - q_rgb - q_k) / max(1.0 - q_k, 1e-4);
        q_v = vec4(q_cmy, q_k);
    } else {
        float q_mx = max(max(q_rgb.r, q_rgb.g), q_rgb.b), q_mn = min(min(q_rgb.r, q_rgb.g), q_rgb.b);
        float q_d = q_mx - q_mn, q_h = 0.0;
        if (q_d > 1e-5) {
            if (q_mx == q_rgb.r) q_h = mod((q_rgb.g - q_rgb.b) / q_d, 6.0);
            else if (q_mx == q_rgb.g) q_h = (q_rgb.b - q_rgb.r) / q_d + 2.0;
            else q_h = (q_rgb.r - q_rgb.g) / q_d + 4.0;
        }
        q_v = vec4(q_h / 6.0, q_mx > 0.0 ? q_d / q_mx : 0.0, q_mx, 0.0);
    }
    // channel switching
    int q_sw = int(channelOrder + 0.5);
    if (q_sw == 1) q_v.xyz = q_v.xzy; else if (q_sw == 2) q_v.xyz = q_v.yxz;
    else if (q_sw == 3) q_v.xyz = q_v.yzx; else if (q_sw == 4) q_v.xyz = q_v.zxy; else if (q_sw == 5) q_v.xyz = q_v.zyx;
    return clamp(q_v, 0.0, 1.0);
}
// scan space: the work grid's uv maps to (s along the scan, r across it), both spanning the layer diagonal
vec2 zm_scan_to_px(vec2 q_sr) { return zm_c() + zm_dir() * q_sr.x + zm_nrm() * q_sr.y; }
vec2 zm_px_to_scan(vec2 q_p) { vec2 q_o = q_p - zm_c(); return vec2(dot(q_o, zm_dir()), dot(q_o, zm_nrm())); }
float zm_band_c(float q_r) { float q_h = zm_bandh(); return (floor(q_r / q_h) + 0.5) * q_h; }
"""

# value pass: per scan texel, the phase increment (cycles) of each channel over one texel step
VALUE = MCOMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_sz = vec2(textureSize(aurea_source, 0)) * 0.5;
    float q_D = zm_diag();
    vec2 q_sr = (uv - 0.5) * q_D;
    float q_rc = zm_band_c(q_sr.y);
    vec2 q_p = zm_scan_to_px(vec2(q_sr.x, q_rc));
    if (q_p.x < 0.0 || q_p.y < 0.0 || q_p.x > aurea.layer.x || q_p.y > aurea.layer.y) return vec4(0.0);
    vec4 q_v = zm_values(q_p);
    float q_step = q_D / max(q_sz.x, 1.0);                           // layer px per scan texel
    return fract(q_v * phase * 0.01 * q_step / zm_omega());
}
"""


def prefix_body(k, src):
    return MCOMMON + f"""
vec4 aurea_main(vec2 uv) {{
    ivec2 q_sz = textureSize({src}, 0);
    ivec2 q_i = ivec2(floor(uv * vec2(q_sz)));
    q_i = clamp(q_i, ivec2(0), q_sz - 1);
    vec4 q_a = texelFetch({src}, q_i, 0);
    int q_o = q_i.x - {1 << k};
    if (q_o < 0) return q_a;
    return fract(q_a + texelFetch({src}, ivec2(q_o, q_i.y), 0));
}}"""


RENDER = MCOMMON + r"""
// prefix (cycles, fraction) at scan coordinate s on the row of band centre r, unwrapped linear interpolation
vec4 zm_phase(vec2 q_sr) {
    ivec2 q_sz = textureSize(PREFIX, 0);
    float q_D = zm_diag();
    vec2 q_t = (q_sr / q_D + 0.5) * vec2(q_sz) - 0.5;
    ivec2 q_i = clamp(ivec2(floor(q_t)), ivec2(0), q_sz - 2);
    float q_f = clamp(q_t.x - float(q_i.x), 0.0, 1.0);
    int q_row = clamp(int(floor(q_t.y + 0.5)), 0, q_sz.y - 1);
    vec4 q_a = texelFetch(PREFIX, ivec2(q_i.x, q_row), 0);
    vec4 q_b = texelFetch(PREFIX, ivec2(q_i.x + 1, q_row), 0);
    vec4 q_d = q_b - q_a; q_d -= floor(q_d + 0.5);                      // shortest way round the cycle
    return q_a + q_d * q_f;
}
float zm_wave(float q_ph) {
    int q_w = int(waveShape + 0.5);
    float q_f = fract(q_ph);
    if (q_w == 1) return 1.0 - 4.0 * abs(q_f - 0.5);                   // triangle
    if (q_w == 2) return q_f < 0.5 ? 1.0 : -1.0;                        // square
    if (q_w == 3) return 2.0 * q_f - 1.0;                               // saw
    return sin(ZM_TAU * q_ph);
}
float zm_dwave(float q_ph) {                                             // derivative per cycle (for line width)
    int q_w = int(waveShape + 0.5);
    if (q_w == 1) return 4.0; if (q_w == 2) return 0.0; if (q_w == 3) return 2.0;
    return ZM_TAU * cos(ZM_TAU * q_ph);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec2 q_sr = zm_px_to_scan(q_p);
    float q_h = zm_bandh();
    float q_rc = zm_band_c(q_sr.y);
    float q_loc = (q_sr.y - q_rc) / (0.5 * q_h);                       // -1..1 across the band
    vec2 q_pc = zm_scan_to_px(vec2(q_sr.x, q_rc));
    vec4 q_val = zm_values(q_pc);
    vec4 q_m = zm_phase(vec2(q_sr.x, q_rc));
    float q_base = q_sr.x / zm_omega() + aurea.time.x * waveSpeed + evolution / ZM_TAU;
    vec4 q_ph = q_base + q_m + vec4(0.0, 1.0, 2.0, 3.0) * channelSpread * 0.01 / 4.0;
    float q_amp = amplitude * 0.01;
    float q_thick = max(lineWidth * px_k(), 0.3);
    vec4 q_out;
    int q_st = int(style + 0.5);
    for (int q_k = 0; q_k < 4; ++q_k) {
        float q_ch = q_k == 0 ? q_ph.x : q_k == 1 ? q_ph.y : q_k == 2 ? q_ph.z : q_ph.w;
        float q_v = q_k == 0 ? q_val.x : q_k == 1 ? q_val.y : q_k == 2 ? q_val.z : q_val.w;
        float q_w = zm_wave(q_ch);
        float q_s;
        if (q_st == 0) {                   // trace: a line deflected inside the band
            float q_freq = (1.0 + q_v * phase * 0.01) / zm_omega();        // cycles per px
            float q_slope = q_amp * 0.5 * q_h * zm_dwave(q_ch) * q_freq;
            float q_d = abs((q_loc - q_amp * q_w) * 0.5 * q_h) / sqrt(1.0 + q_slope * q_slope);
            q_s = 1.0 - smoothstep(q_thick * 0.5 - 0.6, q_thick * 0.5 + 0.6, q_d);
        } else if (q_st == 1) {            // stripes (mean 1, so a low-pass gives the value back)
            q_s = 1.0 + q_w;
        } else if (q_st == 2) {            // filled bars under the wave
            float q_e = q_amp * q_w;
            float q_aa = 1.5 / (0.5 * q_h);
            q_s = smoothstep(min(0.0, q_e) - q_aa, min(0.0, q_e), q_loc) * (1.0 - smoothstep(max(0.0, q_e), max(0.0, q_e) + q_aa, q_loc));
        } else {                           // pulse width: duty cycle = value
            q_s = step(0.5 + 0.5 * q_w, q_v);
        }
        // amplitude: waves carry the channel value as well as its frequency (pulse width already does)
        if (q_st != 3) q_s *= mix(1.0, q_v, valueWeight * 0.01);
        if (q_k == 0) q_out.x = q_s; else if (q_k == 1) q_out.y = q_s; else if (q_k == 2) q_out.z = q_s; else q_out.w = q_s;
    }
    return q_out;
}
"""

FINAL = MCOMMON + r"""
vec3 zm_hsv(vec3 q_c) { return q_c.z * mix(vec3(1.0), px_hue(q_c.x), q_c.y); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_s = texture(LOWPASS, uv);
    int q_m = int(colorMode + 0.5);
    vec3 q_rgb;
    if (q_m == 0) q_rgb = mix(bgColor.rgb, inkColor.rgb, q_s.x);
    else if (q_m == 1) q_rgb = q_s.xyz;
    else if (q_m == 2) q_rgb = 1.0 - clamp(q_s.xyz * gain * 0.01, 0.0, 1.0);
    else if (q_m == 3) q_rgb = (1.0 - clamp(q_s.xyz * gain * 0.01, 0.0, 1.0)) * (1.0 - clamp(q_s.w * gain * 0.01, 0.0, 1.0));
    else {
        vec2 q_p = px_px(uv);
        vec2 q_sr = zm_px_to_scan(q_p);
        vec4 q_v = zm_values(zm_scan_to_px(vec2(q_sr.x, zm_band_c(q_sr.y))));
        q_rgb = zm_hsv(vec3(q_v.x + (q_s.x - 0.5) * hueSwing * 0.01, q_v.y * q_s.y, q_s.z));
    }
    if (q_m < 2) q_rgb *= gain * 0.01;
    if (invertOutput > 0.5) q_rgb = 1.0 - q_rgb;
    q_rgb = (q_rgb - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01;
    q_rgb = clamp(q_rgb, 0.0, 1.0);
    vec3 q_lin = px_tolin(q_rgb);
    float q_a = 1.0;
    if (keepAlpha > 0.5) q_a = q_src.a;
    vec4 q_out = vec4(q_lin * q_a, q_a);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def modulation():
    g = G()
    g.add(VALUE, "zv", 0.5)
    src = "zv"
    for k in range(NPREFIX):
        name = f"zp{k}"
        g.add(prefix_body(k, src), name, 0.5, [src])
        src = name
    g.add(RENDER.replace("PREFIX", src), "zr", 1.0, [src])
    sigma = ("sqrt((lowpass1 > 0.5 ? 2.25 : 0.0) + (lowpass2 > 0.5 ? 16.0 : 0.0) + (lowpass3 > 0.5 ? 100.0 : 0.0)"
             " + (lowpass4 > 0.5 ? pow(0.25 / max(lowpass4Cutoff, 1e-5), 2.0) : 0.0)) * px_k()")
    out = dir_gauss(g, "zl", "zr", sigma, "zm_dir()", "vec2(0.0)", 1.0, prelude=MCOMMON)
    g.final(FINAL.replace("LOWPASS", out), [out])
    params = [
        F("omega", "Omega (wavelength)", 14, 1, 400),
        F("phase", "Phase", 120, 0, 2000),
        F("distortion", "Distortion (number of waves)", 90, 1, 2000),
        E("colorMode", "Colour Mode", ["Greyscale", "RGB", "CMY", "CMYK", "HSV"], 1),
        E("style", "Wave Style", ["Lines", "Stripes", "Bars", "Pulse Width"], 0),
        E("waveShape", "Wave Shape", ["Sine", "Triangle", "Square", "Saw"], 0),
        F("amplitude", "Amplitude (%)", 85, 0, 200),
        F("lineWidth", "Line Width (px)", 2, 0.3, 40),
        E("direction", "Direction", ["Horizontal", "Vertical"], 0),
        A("scanAngle", "Angle", 0),
        B("reverse", "Reverse Orientation", False),
        E("channelOrder", "Channel Switch", ["1 2 3", "1 3 2", "2 1 3", "2 3 1", "3 1 2", "3 2 1"], 0),
        F("channelSpread", "Channel Phase Spread (%)", 0, 0, 400),
        B("invertInput", "Invert Input", False),
        B("invertOutput", "Invert", False),
        B("lowpass1", "Lowpass 1", False),
        B("lowpass2", "Lowpass 2", False),
        B("lowpass3", "Lowpass 3", False),
        B("lowpass4", "Lowpass 4", False),
        F("lowpass4Cutoff", "Lowpass 4 Cutoff", 0.05, 0.0002, 0.5),
        F("valueWeight", "Amplitude From Colour (%)", 100, 0, 100),
        F("gain", "Gain (%)", 100, 0, 800),
        vis(C("inkColor", "Wave Colour", "#FFFFFF"), "colorMode", 0),
        vis(C("bgColor", "Background", "#000000"), "colorMode", 0),
        vis(F("hueSwing", "Hue Swing (%)", 20, 0, 200), "colorMode", 4),
        F("waveSpeed", "Wave Speed (cycles/s)", 0, -50, 50),
        A("evolution", "Evolution", 0),
        F("contrast", "Contrast (%)", 100, 0, 300),
        F("brightness", "Brightness (%)", 0, -100, 100),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "RGB Waves", "set": {}},
        {"name": "Greyscale Oscilloscope", "set": {"colorMode": 0, "inkColor": "#7CFFB2", "lineWidth": 1.5,
                                                     "distortion": 70}},
        {"name": "CMY Print", "set": {"colorMode": 2, "lineWidth": 2.5, "distortion": 80}},
        {"name": "CMYK Separation", "set": {"colorMode": 3, "lineWidth": 2.5, "distortion": 90}},
        {"name": "HSV Wave", "set": {"colorMode": 4, "style": 1, "distortion": 200}},
        {"name": "FM Stripes", "set": {"style": 1, "distortion": 300, "omega": 8}},
        {"name": "Pulse Halftone", "set": {"style": 3, "colorMode": 0, "omega": 6, "distortion": 200,
                                             "inkColor": "#FFFFFF"}},
        {"name": "Fat Bars", "set": {"style": 2, "distortion": 40, "omega": 20}},
        {"name": "Vertical Signal", "set": {"direction": 1, "distortion": 120}},
        {"name": "Blurry Transmission", "set": {"style": 1, "distortion": 1000, "lowpass4": True,
                                                  "lowpass4Cutoff": 0.004, "lowpass1": True}},
        {"name": "Soft Lowpass", "set": {"lowpass1": True, "lowpass2": True, "distortion": 160}},
        {"name": "Drifting Carrier", "set": {"waveSpeed": 1.5, "channelSpread": 60}},
    ]
    return fx("zb-modulation", "Modulation", "Modulation", "Stylize",
              "The picture as frequency-modulated waves: each band (Distortion) carries one wave per channel"
              " (Greyscale, RGB, CMY, CMYK, HSV) whose frequency follows the channel value (Omega = wavelength,"
              " Phase = how strongly colour bends it), integrated exactly by a GPU prefix sum along the scan."
              " Lines, stripes, bars or pulse width; sine, triangle, square, saw; direction, angle, orientation,"
              " channel switching; three fixed low-pass filters and one adjustable cutoff for the soft, blurry look.",
              params, g.passes, presets=presets)


EFFECTS = [modulation()]
