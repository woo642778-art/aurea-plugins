"""VX colour, distortion and glitch tools (independent counterparts of three Video Copilot tools).

Color Vibrance   luminance-preserving colourisation in OKLab: the chosen colour's hue is pushed into the image with a
                 vibrance curve (muted pixels take more colour than already saturated ones), tonal zone weights
                 (shadows / midtones / highlights protection), skin protection, six application modes and a
                 luminance mask view.
Heat Distortion  refractive heat haze: a rising, evolving fractal vector field (gradient of rotated fbm, so the
                 displacement is divergence-rich like real refraction) warps the image; source region from a
                 gradient, an ellipse, the layer's alpha / luminance or another layer; height fall-off, refraction
                 blur along the displacement, chromatic dispersion, shimmer and a debug view.
Twitch           seeded random "twitches": each operator (blur, colour, light, scale, slide, time) fires on its own
                 schedule of events with a rate, duration, amount and randomness; slide has motion blur and RGB
                 split; time freezes or echoes the previous output (frame history); everything can be gated by an
                 Enable control for keyframed hits.

All maths, defaults and presets are written independently.
"""
from lib import F, I, A, PT, C, B, E, LI, CV, vis, visall
from gx_common import G, GL, fx
from qlib import gauss_hv

from vx_common import VX


# ======================================================================== Color Vibrance
CV_BODY = r"""
float cv_zone(float q_y) {   // tonal weight from the zone controls (log-ish lightness)
    float q_v = clamp(pow(max(q_y, 0.0), 1.0 / 2.4), 0.0, 1.0);
    float q_sh = 1.0 - smoothstep(0.0, 0.45, q_v);
    float q_hi = smoothstep(0.55, 1.0, q_v);
    float q_w = 1.0 - shadowProtect * 0.01 * q_sh - highlightProtect * 0.01 * q_hi;
    float q_r = smoothstep(rangeLow * 0.01 - rangeSoft * 0.01, rangeLow * 0.01 + rangeSoft * 0.01 + 1e-4, q_v)
              * (1.0 - smoothstep(rangeHigh * 0.01 - rangeSoft * 0.01 - 1e-4, rangeHigh * 0.01 + rangeSoft * 0.01, q_v));
    return clamp(q_w, 0.0, 1.0) * q_r;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    if (q_s.a <= 0.0) return q_s;
    vec3 q_c = aurea_unpremultiply(q_s).rgb;
    vec3 q_lab = vx_oklab(max(q_c, 0.0));
    vec3 q_t = vx_oklab(max(color.rgb, 1e-5));
    vec2 q_td = q_t.yz; float q_tc = length(q_td);
    vec2 q_dir = q_tc > 1e-5 ? q_td / q_tc : vec2(0.0);
    float q_y = vx_l(q_c);
    float q_ch = length(q_lab.yz);
    // vibrance curve: muted pixels take more colour (0.33 ~ the chroma of a fully saturated primary)
    float q_mute = 1.0 - smoothstep(0.0, 0.33, q_ch);
    float q_vib = vibrance * 0.01 * mix(1.0, q_mute, clamp(vibranceBias * 0.01, 0.0, 1.0));
    // skin protection: hue near the skin line in OKLab (about 50 degrees)
    float q_hue = atan(q_lab.z, q_lab.y);
    float q_skin = q_ch > 0.02 ? exp(-pow((q_hue - 0.87) / 0.35, 2.0)) : 0.0;
    q_vib *= 1.0 - skinProtect * 0.01 * q_skin;
    float q_w = cv_zone(q_y);
    float q_room = 1.0 - smoothstep(0.82, 1.0, q_lab.x) * highlightProtect * 0.01;
    float q_amt = clamp(q_vib * q_w * q_room, -2.0, 4.0);
    int q_m = int(mode + 0.5);
    vec3 q_o;
    if (q_m == 0) {          // Vibrance: add chroma along the colour's hue, keep lightness
        vec2 q_ab = q_lab.yz + q_dir * q_tc * q_amt;
        q_o = vx_linrgb(vec3(q_lab.x, q_ab));
    } else if (q_m == 1) {   // Hue Shift Toward: rotate existing chroma toward the target hue
        float q_th = atan(q_dir.y, q_dir.x);
        float q_d = atan(sin(q_th - q_hue), cos(q_th - q_hue));
        float q_nh = q_hue + q_d * clamp(q_amt, 0.0, 1.0);
        float q_nc = q_ch + q_tc * max(q_amt - 1.0, 0.0) * 0.5;
        q_o = vx_linrgb(vec3(q_lab.x, q_nc * cos(q_nh), q_nc * sin(q_nh)));
    } else if (q_m == 2) {   // Colorize: replace hue, chroma from the colour scaled by amount, keep lightness
        vec2 q_ab = mix(q_lab.yz, q_dir * max(q_tc, q_ch), clamp(q_amt, 0.0, 1.0));
        q_o = vx_linrgb(vec3(q_lab.x, q_ab));
    } else if (q_m == 3) {   // Tint Highlights: light-weighted screen of the colour
        float q_k = clamp(q_amt, 0.0, 4.0) * smoothstep(0.0, 1.0, pow(clamp(q_y, 0.0, 1.0), 0.6));
        q_o = q_c + color.rgb * q_k * (1.0 - clamp(q_c, 0.0, 1.0));
    } else if (q_m == 4) {   // Soft Light
        vec3 q_b = color.rgb; vec3 q_a = clamp(q_c, 0.0, 1.0);
        vec3 q_sl = mix(2.0 * q_a * q_b + q_a * q_a * (1.0 - 2.0 * q_b),
                        sqrt(q_a) * (2.0 * q_b - 1.0) + 2.0 * q_a * (1.0 - q_b), step(0.5, q_b));
        q_o = mix(q_c, q_sl + (q_c - q_a), clamp(q_amt, 0.0, 1.0));
    } else {                 // Color Burn-in: multiply by colour normalised to unit luminance
        vec3 q_n = color.rgb / max(vx_l(color.rgb), 1e-3);
        q_o = mix(q_c, q_c * q_n, clamp(q_amt, 0.0, 1.0));
    }
    if (preserveLum > 0.5 && q_m >= 3) q_o *= q_y / max(vx_l(q_o), 1e-5);
    // saturation and gamut handling
    q_o = vx_l(q_o) + (q_o - vx_l(q_o)) * saturation * 0.01;
    if (gamutSafe > 0.5) {
        float q_mn = min(q_o.r, min(q_o.g, q_o.b));
        if (q_mn < 0.0) { float q_yy = vx_l(q_o); q_o = q_yy + (q_o - q_yy) * (q_yy / max(q_yy - q_mn, 1e-5)); }
    }
    q_o = mix(q_c, q_o, mixAmt * 0.01);
    int q_v = int(view + 0.5);
    if (q_v == 1) q_o = vec3(q_w * (1.0 - skinProtect * 0.01 * q_skin));
    else if (q_v == 2) q_o = q_c;
    return vec4(q_o * q_s.a, q_s.a);
}
"""


def color_vibrance():
    p = [C("color", "Color", "#FF8A2A"),
         F("vibrance", "Vibrance", 30, -100, 400),
         E("mode", "Mode", ["Vibrance", "Hue Shift Toward", "Colorize", "Tint Highlights", "Soft Light",
                            "Color Multiply"], 0),
         F("vibranceBias", "Muted Color Bias", 70, 0, 100),
         F("highlightProtect", "Highlights Protection", 60, 0, 100),
         F("shadowProtect", "Shadows Protection", 25, 0, 100),
         F("skinProtect", "Skin Protection", 0, 0, 100),
         F("rangeLow", "Range Low", 0, 0, 100), F("rangeHigh", "Range High", 100, 0, 100),
         F("rangeSoft", "Range Softness", 10, 0, 50),
         F("saturation", "Saturation", 100, 0, 300),
         B("preserveLum", "Preserve Luminance", True), B("gamutSafe", "Gamut Safe", True),
         F("mixAmt", "Mix", 100, 0, 100),
         E("view", "View", ["Result", "Weight Mask", "Original"], 0)]
    presets = [
        {"id": "warm", "name": "Warm Sun", "set": {"color": "#FF9A3C", "vibrance": 55}},
        {"id": "teal", "name": "Cool Teal", "set": {"color": "#29C3C9", "vibrance": 60, "highlightProtect": 60}},
        {"id": "neon", "name": "Neon Magenta", "set": {"color": "#FF2BD6", "vibrance": 120, "saturation": 120}},
        {"id": "gold", "name": "Gold Highlights", "set": {"color": "#FFC34D", "mode": 3, "vibrance": 60,
                                                         "rangeLow": 45}},
        {"id": "shadows", "name": "Blue Shadows", "set": {"color": "#3557FF", "vibrance": 80, "rangeHigh": 45,
                                                         "highlightProtect": 100, "shadowProtect": 0}},
        {"id": "skin", "name": "Vibrant, Skin Safe", "set": {"color": "#2BB8FF", "vibrance": 90, "skinProtect": 90}},
        {"id": "mono", "name": "Duotone Colorize", "set": {"color": "#FF6A3D", "mode": 2, "vibrance": 100}},
    ]
    return fx("color-vibrance", "VX Color Vibrance", "VC Color Vibrance", "Color",
              "Adds a chosen colour to an image in OKLab while keeping its lightness: a vibrance curve gives muted "
              "pixels more colour than saturated ones, with highlight / shadow protection, a lightness range with "
              "softness, skin protection, six modes (vibrance, hue shift toward, colorize, tint highlights, soft "
              "light, colour multiply), saturation, gamut-safe output, mix and a weight-mask view.",
              p, GL().final(VX + CV_BODY), presets=presets)


# ======================================================================== Heat Distortion
HD_COMMON = VX + r"""
// source weight of the heat (0..1) at layer px q_p
float hd_src(vec2 q_p) {
    int q_m = int(heatSource + 0.5);
    vec2 q_l = q_p / aurea.layer.xy;
    if (q_m == 0) return 1.0;
    if (q_m == 1) {   // rising from a horizon line
        vec2 q_o = aurea_layer_uv(heatOrigin);
        float q_d = (q_o.y - q_l.y) * aurea.layer.y;   // px above the line
        float q_h = max(heatHeight * vx_k(), 1.0);
        float q_b = q_d < 0.0 ? 1.0 - smoothstep(0.0, q_h * 0.15, -q_d) : exp(-q_d / q_h);
        return clamp(q_b, 0.0, 1.0);
    }
    if (q_m == 2) {   // ellipse around a point
        vec2 q_o = aurea_layer_uv(heatOrigin) * aurea.layer.xy;
        vec2 q_d = (q_p - q_o) / max(vec2(heatWidth, heatHeight) * vx_k(), vec2(1.0));
        // heat rises: stretch the region upwards
        if (q_d.y < 0.0) q_d.y *= 1.0 / (1.0 + riseStretch * 0.01);
        return 1.0 - smoothstep(1.0 - heatFeather * 0.01, 1.0, length(q_d));
    }
    vec4 q_s = q_m == 5 && heatLayer_connected ? texture(heatLayer, q_l) : texture(aurea_source, aurea_uv_from_layer(q_l));
    if (q_m == 3) return q_s.a;
    float q_y = vx_l(aurea_unpremultiply(q_s).rgb) * q_s.a;
    if (q_m == 4) return smoothstep(lumaLow * 0.01, lumaHigh * 0.01 + 1e-4, q_y);
    return heatLayerMode < 0.5 ? q_s.a : q_y;
}
// rising fractal potential; its rotated gradient is a divergence-free swirl, the plain gradient a lens field
float hd_pot(vec2 q_p, float q_t) {
    float q_sc = max(scale * vx_k(), 1.0);
    vec2 q_dir = vec2(sin(riseDir), -cos(riseDir));
    vec2 q_q = (q_p - q_dir * riseSpeed * vx_k() * q_t) / q_sc;
    q_q.y *= max(stretch, 0.05);
    int q_o = clamp(int(complexity + 0.5), 1, 7);
    return q_fbm(vec3(q_q, q_t * evolution * 0.01 + seed * 1.37), q_o, 0.55, 2.03);
}
vec2 hd_vec(vec2 q_p, float q_t) {
    float q_e = max(scale * vx_k(), 1.0) * 0.08;
    float q_c = hd_pot(q_p, q_t);
    vec2 q_g = vec2(hd_pot(q_p + vec2(q_e, 0.0), q_t) - q_c, hd_pot(q_p + vec2(0.0, q_e), q_t) - q_c) / q_e;
    q_g *= max(scale * vx_k(), 1.0) * 0.35;
    vec2 q_sw = vec2(q_g.y, -q_g.x);
    return mix(q_g, q_sw, clamp(swirl * 0.01, 0.0, 1.0));
}
"""

HD_FIELD = HD_COMMON + r"""
// displacement field at 1/2 resolution: xy = offset in layer px, z = source weight
vec4 aurea_main(vec2 uv) {
    vec2 q_p = vx_px(uv);
    float q_t = aurea.time.x;
    float q_w = hd_src(q_p) * amount * 0.01;
    vec2 q_v = hd_vec(q_p, q_t);
    // shimmer: fast small-scale flicker riding on the slow field
    if (shimmer > 0.0) {
        float q_sc = max(scale * vx_k() * 0.35, 1.0);
        vec3 q_n = vec3(q_p / q_sc, q_t * shimmerSpeed);
        q_v += vec2(q_noise(q_n), q_noise(q_n + vec3(19.1, 7.3, 3.1))) * shimmer * 0.01;
    }
    return vec4(q_v * q_w * distortion * vx_k(), q_w, 1.0);
}
"""

HD_FINAL = HD_COMMON + r"""
vec4 hd_tap(vec2 q_lu) { return texture(aurea_source, aurea_uv_from_layer(q_lu)); }
vec4 aurea_main(vec2 uv) {
    vec4 q_f = texture(hdf, uv);
    vec2 q_off = q_f.xy;
    vec2 q_lu = aurea_layer_uv(uv);
    vec2 q_ip = 1.0 / aurea.layer.xy;
    int q_view = int(view + 0.5);
    if (q_view == 1) return vec4(vec3(q_f.z), 1.0);
    if (q_view == 2) return vec4(q_off / max(distortion * vx_k(), 1e-3) * 0.5 + 0.5, 0.5, 1.0);
    // refraction blur: taps spread along the displacement plus a small isotropic jitter
    int q_n = clamp(int(blurQuality + 0.5), 1, 16);
    float q_bl = refractBlur * 0.01;
    float q_j = q_ign(gl_FragCoord.xy);
    vec3 q_disp = vec3(1.0 - dispersion * 0.01, 1.0, 1.0 + dispersion * 0.01);
    vec4 q_acc = vec4(0.0);
    float q_ws = 0.0;
    for (int q_k = 0; q_k < 16; ++q_k) {
        if (q_k >= q_n) break;
        float q_u = (float(q_k) + q_j) / float(q_n);
        float q_s = q_n == 1 ? 1.0 : 1.0 + (q_u - 0.5) * 2.0 * q_bl;
        float q_a = 6.2831853 * fract(q_u * 0.618034 + q_j);
        vec2 q_iso = vec2(cos(q_a), sin(q_a)) * length(q_off) * q_bl * 0.35 * sqrt(q_u);
        vec2 q_b = q_off * q_s + (q_n == 1 ? vec2(0.0) : q_iso);
        vec4 q_c;
        if (dispersion > 0.0) {
            q_c.r = hd_tap(q_lu + q_b * q_disp.x * q_ip).r;
            vec4 q_g = hd_tap(q_lu + q_b * q_ip); q_c.g = q_g.g; q_c.a = q_g.a;
            q_c.b = hd_tap(q_lu + q_b * q_disp.z * q_ip).b;
        } else q_c = hd_tap(q_lu + q_b * q_ip);
        q_acc += q_c; q_ws += 1.0;
    }
    vec4 q_o = q_acc / q_ws;
    // faint brightening where the air bends the most (caustic-like shimmer)
    if (brighten != 0.0) {
        float q_d = length(q_off) / max(distortion * vx_k(), 1e-3);
        q_o.rgb *= 1.0 + brighten * 0.01 * (q_d - 0.3) * q_f.z;
    }
    vec4 q_src = texture(aurea_source, uv);
    q_o = mix(q_src, q_o, mixAmt * 0.01);
    return q_view == 3 ? q_src : q_o;
}
"""


def heat_distortion():
    g = GL()
    g.add(HD_FIELD, "hdf", 0.5)
    passes = g.final(HD_FINAL, ["hdf"])
    p = [F("amount", "Amount", 100, 0, 200),
         F("distortion", "Distortion (px)", 14, 0, 200),
         F("scale", "Scale", 90, 4, 2000), F("stretch", "Vertical Stretch", 0.55, 0.05, 4),
         I("complexity", "Complexity", 4, 1, 7),
         F("swirl", "Swirl", 35, 0, 100),
         F("riseSpeed", "Rise Speed (px/s)", 120, -2000, 2000), A("riseDir", "Rise Direction", 0),
         F("evolution", "Evolution Speed", 60, 0, 1000),
         F("shimmer", "Shimmer", 25, 0, 200), F("shimmerSpeed", "Shimmer Speed", 6, 0, 60),
         E("heatSource", "Heat Source", ["Whole Frame", "Rising From Line", "Ellipse", "Layer Alpha",
                                         "Layer Luminance", "Heat Layer"], 1),
         PT("heatOrigin", "Source Position", (0.5, 0.85)),
         F("heatWidth", "Source Width", 700, 1, 10000), F("heatHeight", "Source Height / Fall-off", 380, 1, 10000),
         F("heatFeather", "Source Feather", 60, 0, 100), F("riseStretch", "Rise Stretch", 120, 0, 1000),
         vis(F("lumaLow", "Luminance Low", 50, 0, 100), "heatSource", 4),
         vis(F("lumaHigh", "Luminance High", 90, 0, 100), "heatSource", 4),
         LI("heatLayer", "Heat Layer"),
         vis(E("heatLayerMode", "Heat Layer Uses", ["Alpha", "Luminance"], 1), "heatSource", 5),
         F("refractBlur", "Refraction Blur", 30, 0, 200), I("blurQuality", "Blur Samples", 6, 1, 16),
         F("dispersion", "Chromatic Dispersion", 8, 0, 100),
         F("brighten", "Shimmer Brightness", 10, -100, 100),
         I("seed", "Random Seed", 1, 0, 9999),
         F("mixAmt", "Mix", 100, 0, 100),
         E("view", "View", ["Result", "Heat Mask", "Displacement Field", "Original"], 0)]
    presets = [
        {"id": "road", "name": "Hot Road Haze", "set": {"heatSource": 1, "heatOrigin": [0.5, 0.75], "heatHeight": 260,
                                                       "stretch": 0.35, "distortion": 10, "riseSpeed": 60,
                                                       "scale": 70}},
        {"id": "fire", "name": "Above A Fire", "set": {"heatSource": 2, "heatOrigin": [0.5, 0.8], "heatWidth": 380,
                                                      "heatHeight": 300, "riseStretch": 300, "distortion": 26,
                                                      "riseSpeed": 320, "swirl": 55, "evolution": 140,
                                                      "dispersion": 14}},
        {"id": "exhaust", "name": "Jet Exhaust", "set": {"heatSource": 2, "heatOrigin": [0.25, 0.5], "riseDir": 90,
                                                        "heatWidth": 900, "heatHeight": 140, "riseSpeed": 1400,
                                                        "distortion": 30, "stretch": 1.8, "refractBlur": 60,
                                                        "evolution": 300}},
        {"id": "mirage", "name": "Desert Mirage", "set": {"heatSource": 1, "heatOrigin": [0.5, 0.62],
                                                         "heatHeight": 90, "stretch": 0.2, "scale": 160,
                                                         "distortion": 18, "swirl": 10, "brighten": 25}},
        {"id": "text", "name": "Hot Logo", "set": {"heatSource": 3, "distortion": 12, "riseSpeed": 200,
                                                  "scale": 40}},
        {"id": "subtle", "name": "Subtle Air", "set": {"heatSource": 0, "distortion": 4, "scale": 200,
                                                      "refractBlur": 10, "dispersion": 0, "shimmer": 10}},
    ]
    return fx("heat-distortion", "VX Heat Distortion", "Video Copilot Heat Distortion", "Distort",
              "Refractive heat haze: an evolving fractal field that rises in any direction warps the image, mixed "
              "between lens-like and swirling motion, with shimmer, six heat sources (whole frame, rising from a line "
              "with fall-off, ellipse stretched upwards, layer alpha, layer luminance, another layer), refraction "
              "blur along the displacement, chromatic dispersion, shimmer brightness, seed, mix and debug views.",
              p, passes, presets=presets)


# ======================================================================== Twitch
TW_COMMON = VX + r"""
float pt_fps() { return aurea.time.z > 0.5 ? aurea.time.z : 30.0; }
// Event schedule of an operator: slot length 1/rate, an event in a slot fires with probability chance%,
// lasts dur seconds from a random start inside the slot. Returns envelope 0..1 and a per-event random vec3.
float tw_env(int q_op, float q_rate, float q_dur, out vec3 q_r) {
    q_r = vec3(0.5);
    float q_t = aurea.time.x * max(speed, 0.0) * 0.01;
    float q_rt = max(q_rate, 0.01);
    float q_slot = floor(q_t * q_rt);
    float q_best = 0.0;
    for (int q_k = 0; q_k < 2; ++q_k) {   // the current slot and the previous one (events may spill over)
        float q_s = q_slot - float(q_k);
        vec3 q_h = q_hash3(vec3(q_s, float(q_op) * 31.0 + seed * 7.0, 3.0));
        if (q_h.x * 100.0 >= chance) continue;
        float q_t0 = (q_s + q_h.y * max(1.0 - q_dur * q_rt, 0.0)) / q_rt;
        float q_d = max(q_dur, 1.0 / max(pt_fps(), 1.0));
        float q_u = (q_t - q_t0) / q_d;
        if (q_u < 0.0 || q_u > 1.0) continue;
        float q_e = int(envShape + 0.5) == 0 ? 1.0
                  : (int(envShape + 0.5) == 1 ? 1.0 - q_u : sin(3.14159265 * q_u));
        if (q_e > q_best) { q_best = q_e; q_r = q_hash3(vec3(q_s, float(q_op) * 31.0 + seed * 7.0, 11.0)); }
    }
    return q_best * clamp(enable * 0.01, 0.0, 1.0);
}
float tw_rnd(float q_r) { return mix(1.0, q_r * 2.0, randomness * 0.01); }   // amplitude spread
"""

TW_FINAL = r"""
vec4 tw_samp(vec2 q_lu) {
    vec2 q_u = aurea_uv_from_layer(q_lu);
    int q_e = int(edges + 0.5);
    if (q_e == 1) q_u = aurea_uv_from_layer(abs(mod(q_lu + 1.0, 2.0) - 1.0));
    else if (q_e == 2) q_u = aurea_uv_from_layer(fract(q_lu));
    else if (q_e == 0 && (any(lessThan(q_lu, vec2(0.0))) || any(greaterThan(q_lu, vec2(1.0))))) return vec4(0.0);
    return texture(aurea_source, q_u);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_lu = aurea_layer_uv(uv);
    vec2 q_c = aurea_layer_uv(twCenter);
    float q_asp = aurea.layer.x / aurea.layer.y;
    vec3 q_rb, q_rc, q_rl, q_rs, q_rd, q_rt;
    float q_eb = blurOn > 0.5 ? tw_env(0, blurRate, blurDur, q_rb) : 0.0;
    float q_ec = colorOn > 0.5 ? tw_env(1, colorRate, colorDur, q_rc) : 0.0;
    float q_el = lightOn > 0.5 ? tw_env(2, lightRate, lightDur, q_rl) : 0.0;
    float q_es = scaleOn > 0.5 ? tw_env(3, scaleRate, scaleDur, q_rs) : 0.0;
    float q_ed = slideOn > 0.5 ? tw_env(4, slideRate, slideDur, q_rd) : 0.0;
    float q_et = timeOn > 0.5 ? tw_env(5, timeRate, timeDur, q_rt) : 0.0;
    // geometry: scale jump about the centre, then slide
    float q_sc = 1.0 + q_es * scaleAmt * 0.01 * tw_rnd(q_rs.x) * (q_rs.y < 0.5 && scaleBoth > 0.5 ? -0.5 : 1.0);
    vec2 q_sd = vec2(0.0);
    if (q_ed > 0.0) {
        int q_m = int(slideDir + 0.5);
        float q_sg = q_rd.y < 0.5 ? -1.0 : 1.0;
        vec2 q_d = q_m == 0 ? vec2(q_sg, 0.0) : (q_m == 1 ? vec2(0.0, q_sg)
                 : normalize(vec2(cos(q_rd.z * 6.2831853), sin(q_rd.z * 6.2831853))));
        q_sd = q_d * q_ed * slideAmt * 0.01 * tw_rnd(q_rd.x) * vec2(1.0, q_asp);
    }
    vec2 q_base = (q_lu - q_c) / q_sc + q_c - q_sd;
    // motion blur of the slide / scale plus the blur operator (zoom or directional)
    int q_n = clamp(int(blurSamples + 0.5), 1, 24);
    float q_j = q_ign(gl_FragCoord.xy);
    vec2 q_mv = q_sd * slideBlur * 0.01;
    float q_zb = q_eb * blurAmt * 0.01 * tw_rnd(q_rb.x) * (int(blurType + 0.5) == 0 ? 1.0 : 0.0)
               + (q_sc - 1.0) * slideBlur * 0.01;
    float q_da = q_rb.y * 6.2831853;
    vec2 q_db = int(blurType + 0.5) == 1 ? vec2(cos(q_da), sin(q_da) * q_asp) * q_eb * blurAmt * 0.002 * tw_rnd(q_rb.x)
              : vec2(0.0);
    float q_split = q_ed * rgbSplit * 0.01 * 0.05 * tw_rnd(q_rd.x);
    vec2 q_sv = length(q_sd) > 1e-6 ? normalize(q_sd / vec2(1.0, q_asp)) * vec2(1.0, q_asp) : vec2(1.0, 0.0);
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 24; ++q_k) {
        if (q_k >= q_n) break;
        float q_u = q_n == 1 ? 0.0 : (float(q_k) + q_j) / float(q_n) - 0.5;
        vec2 q_p = q_base + q_mv * q_u + q_db * q_u;
        q_p = (q_p - q_c) * (1.0 - q_zb * q_u) + q_c;
        if (q_split > 0.0) {
            vec4 q_g = tw_samp(q_p);
            q_acc += vec4(tw_samp(q_p - q_sv * q_split).r, q_g.g, tw_samp(q_p + q_sv * q_split).b, q_g.a);
        } else q_acc += tw_samp(q_p);
    }
    vec4 q_o = q_acc / float(q_n);
    vec3 q_rgb = aurea_unpremultiply(q_o).rgb;
    // colour operator
    if (q_ec > 0.0) {
        int q_cm = int(colorMode + 0.5);
        vec3 q_t;
        if (q_cm == 0) q_t = twColor.rgb * (vx_l(q_rgb) / max(vx_l(twColor.rgb), 1e-3));
        else if (q_cm == 1) { vec3 q_lab = vx_oklab(max(q_rgb, 0.0)); float q_a = (q_rc.y - 0.5) * 6.2831853;
            q_t = vx_linrgb(vec3(q_lab.x, mat2(cos(q_a), sin(q_a), -sin(q_a), cos(q_a)) * q_lab.yz)); }
        else if (q_cm == 2) q_t = vec3(1.0) - clamp(q_rgb, 0.0, 1.0);
        else q_t = q_rc.y < 0.33 ? q_rgb.gbr : (q_rc.y < 0.66 ? q_rgb.brg : q_rgb.bgr);
        q_rgb = mix(q_rgb, q_t, q_ec * colorAmt * 0.01);
    }
    // light operator: exposure flash or dip
    if (q_el > 0.0) {
        float q_st = lightAmt * 0.01 * tw_rnd(q_rl.x) * (lightBoth > 0.5 && q_rl.y < 0.4 ? -0.6 : 1.0);
        q_rgb *= exp2(q_el * q_st * 1.5);
        q_rgb += lightColor.rgb * max(q_el * q_st, 0.0) * 0.15;
    }
    q_o = vec4(q_rgb * q_o.a, q_o.a);
    // time operator: freeze (hold the previous output) or echo it
    if (q_et > 0.0 && aurea.time.y > 0.5) {
        vec4 q_h = texture(aurea_history, uv);
        float q_k = int(timeMode + 0.5) == 0 ? 1.0 : 0.5;
        q_o = mix(q_o, q_h, clamp(q_et * timeAmt * 0.01 * q_k, 0.0, 1.0));
    }
    vec4 q_src = texture(aurea_source, uv);
    return mix(q_src, q_o, mixAmt * 0.01);
}
"""


def twitch():
    def op(key, label, on, rate, dur, amt, extra=()):
        return [B(f"{key}On", label, on)] + visall(
            [F(f"{key}Rate", f"{label} Rate (per sec)", rate, 0.05, 60),
             F(f"{key}Dur", f"{label} Duration (sec)", dur, 0.0, 5),
             F(f"{key}Amt", f"{label} Amount", amt, -400 if key == "light" else 0, 400)] + list(extra),
            f"{key}On", True)
    p = [F("enable", "Enable", 100, 0, 100),
         F("speed", "Speed", 100, 0, 1000), F("chance", "Chance", 60, 0, 100),
         F("randomness", "Amount Randomness", 50, 0, 100),
         E("envShape", "Twitch Shape", ["Hold", "Decay", "Pulse"], 1),
         I("seed", "Random Seed", 1, 0, 9999)]
    p += op("blur", "Blur", True, 3, 0.12, 60,
            [E("blurType", "Blur Type", ["Zoom", "Directional"], 0)])
    p += op("color", "Color", False, 2, 0.1, 100,
            [E("colorMode", "Color Mode", ["Tint", "Hue Jump", "Invert", "Channel Swap"], 1),
             C("twColor", "Tint Color", "#3CE7FF")])
    p += op("light", "Light", True, 3, 0.08, 80,
            [B("lightBoth", "Allow Dips", True), C("lightColor", "Light Color", "#FFFFFF")])
    p += op("scale", "Scale", True, 2, 0.1, 18, [B("scaleBoth", "Allow Shrink", True)])
    p += op("slide", "Slide", True, 2, 0.1, 6,
            [E("slideDir", "Slide Direction", ["Horizontal", "Vertical", "Random"], 0),
             F("rgbSplit", "RGB Split", 40, 0, 400)])
    p += op("time", "Time", False, 1, 0.15, 100,
            [E("timeMode", "Time Mode", ["Freeze", "Echo"], 0)])
    p += [F("slideBlur", "Motion Blur", 60, 0, 200), I("blurSamples", "Blur Samples", 12, 1, 24),
          PT("twCenter", "Center", (0.5, 0.5)),
          E("edges", "Edges", ["Transparent", "Mirror", "Repeat", "Clamp"], 1),
          F("mixAmt", "Mix", 100, 0, 100)]
    presets = [
        {"id": "subtle", "name": "Subtle Twitch", "set": {"chance": 35, "blurAmt": 30, "lightAmt": 40, "scaleAmt": 8,
                                                         "slideAmt": 3}},
        {"id": "heavy", "name": "Heavy Glitch Hits", "set": {"chance": 85, "speed": 160, "colorOn": True,
                                                            "rgbSplit": 120, "slideAmt": 12, "scaleAmt": 30}},
        {"id": "flash", "name": "Light Flashes Only", "set": {"blurOn": False, "scaleOn": False, "slideOn": False,
                                                             "lightAmt": 150, "lightRate": 4, "chance": 70}},
        {"id": "slide", "name": "Slide Jitter", "set": {"blurOn": False, "lightOn": False, "scaleOn": False,
                                                       "slideRate": 6, "slideDur": 0.06, "slideAmt": 8,
                                                       "slideDir": 2, "chance": 80}},
        {"id": "freeze", "name": "Time Stutter", "set": {"timeOn": True, "timeRate": 3, "timeDur": 0.2, "chance": 70,
                                                        "blurOn": False, "lightOn": False}},
        {"id": "hit", "name": "Keyframed Hit (animate Enable)", "set": {"enable": 0, "chance": 100, "speed": 300}},
    ]
    return fx("twitch", "VX Twitch", "Video Copilot Twitch", "Stylize",
              "Seeded random twitches: blur (zoom or directional), colour (tint, hue jump, invert, channel swap), "
              "light (flashes and dips), scale jumps, slides with motion blur and RGB split, and time freezes or "
              "echoes from the previous frame. Every operator has its own rate, duration and amount; a global "
              "enable (keyframe it for hits), speed, chance, amount randomness, twitch shape, centre, edge mode "
              "and mix.", p, GL().final(TW_COMMON + TW_FINAL), presets=presets, uses=["history"])


EFFECTS = [color_vibrance(), heat_distortion(), twitch()]
