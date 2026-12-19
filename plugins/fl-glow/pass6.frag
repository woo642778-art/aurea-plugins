// ---- aurea-plugins shared helpers (prepended to every pass) ----
// Colour: linear RGB, premultiplied alpha in/out; fx_straight/fx_out convert.
vec2 fx_px(vec2 q_uv) { return q_uv * aurea.region.zw; }
vec2 fx_uv(vec2 q_px) { return q_px / max(aurea.region.zw, vec2(1.0)); }
vec4 fx_src(vec2 q_uv) { return textureLod(aurea_source, q_uv, 0.0); }
vec4 fx_straight(vec4 q_c) { return aurea_unpremultiply(q_c); }
vec4 fx_out(vec4 q_c) { return aurea_premultiply(vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0))); }
float fx_luma(vec3 q_c) { return aurea_luma(max(q_c, vec3(0.0))); }
vec3 fx_srgb(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, vec3(0.0))); }
vec3 fx_lin(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, vec3(0.0))); }
float fx_hash(vec2 q_p) { return aurea_hash(q_p); }
float fx_hash1(float q_p) { return aurea_hash(vec2(q_p, q_p * 1.37 + 11.1)); }
vec2 fx_hash2(vec2 q_p) { return aurea_hash2(q_p); }
float fx_noise(vec2 q_p) { return aurea_noise(q_p); }
float fx_fbm(vec2 q_p, int q_oct) { return aurea_fbm(q_p, q_oct); }
vec2 fx_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
// AE direction convention: 0 = up, clockwise, y down.
vec2 fx_dir(float q_a) { return vec2(sin(q_a), -cos(q_a)); }
float fx_inlayer(vec2 q_uv) {
    vec2 q_l = aurea_layer_uv(q_uv);
    return step(0.0, q_l.x) * step(q_l.x, 1.0) * step(0.0, q_l.y) * step(q_l.y, 1.0);
}
vec3 fx_rgb2hsv(vec3 q_c) {
    vec4 q_K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 q_p = mix(vec4(q_c.bg, q_K.wz), vec4(q_c.gb, q_K.xy), step(q_c.b, q_c.g));
    vec4 q_q = mix(vec4(q_p.xyw, q_c.r), vec4(q_c.r, q_p.yzx), step(q_p.x, q_c.r));
    float q_d = q_q.x - min(q_q.w, q_q.y);
    return vec3(abs(q_q.z + (q_q.w - q_q.y) / (6.0 * q_d + 1e-6)), q_d / (q_q.x + 1e-6), q_q.x);
}
vec3 fx_hsv2rgb(vec3 q_c) {
    vec3 q_p = abs(fract(q_c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return q_c.z * mix(vec3(1.0), clamp(q_p - 1.0, 0.0, 1.0), q_c.y);
}
// Blend modes on straight-alpha linear colours. 0 Normal 1 Add 2 Multiply
// 3 Screen 4 Overlay 5 Soft Light 6 Hard Light 7 Darken 8 Lighten
// 9 Difference 10 Exclusion 11 Subtract
vec3 fx_blend(vec3 q_base, vec3 q_top, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_base + q_top;
    if (q_m == 2) return q_base * q_top;
    if (q_m == 3) return q_base + q_top - q_base * q_top;
    if (q_m == 4) return mix(2.0 * q_base * q_top, 1.0 - 2.0 * (1.0 - q_base) * (1.0 - q_top), step(0.5, q_base));
    if (q_m == 5) return mix(q_base - (1.0 - 2.0 * q_top) * q_base * (1.0 - q_base),
                             q_base + (2.0 * q_top - 1.0) * (sqrt(max(q_base, 0.0)) - q_base), step(0.5, q_top));
    if (q_m == 6) return mix(2.0 * q_base * q_top, 1.0 - 2.0 * (1.0 - q_base) * (1.0 - q_top), step(0.5, q_top));
    if (q_m == 7) return min(q_base, q_top);
    if (q_m == 8) return max(q_base, q_top);
    if (q_m == 9) return abs(q_base - q_top);
    if (q_m == 10) return q_base + q_top - 2.0 * q_base * q_top;
    if (q_m == 11) return max(q_base - q_top, 0.0);
    return q_top;
}
vec4 fx_composite(vec4 q_top, vec4 q_bot, float q_mode) {
    vec4 q_t = fx_straight(q_top); vec4 q_b = fx_straight(q_bot);
    vec3 q_mixed = mix(q_t.rgb, fx_blend(q_b.rgb, q_t.rgb, q_mode), q_b.a);
    float q_al = q_t.a + q_b.a * (1.0 - q_t.a);
    return vec4(q_mixed * q_t.a + q_b.rgb * q_b.a * (1.0 - q_t.a), q_al);
}
// Golden-angle disc blur of the source, radius in layer px. q_taps <= 64.
vec4 fx_blur_src(vec2 q_uv, float q_radius_px, int q_taps) {
    if (q_radius_px < 0.5) return fx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius_px * sqrt(q_t);
        float q_w = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r)) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Same disc blur for an arbitrary sampler (previous pass).
vec4 fx_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius_px, int q_taps) {
    if (q_radius_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius_px * sqrt(q_t);
        float q_w = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Soft thresholded highlights (premultiplied), for glow/flare passes.
vec4 fx_bright(vec4 q_c, float q_thresh, float q_soft) {
    float q_l = fx_luma(q_c.rgb);
    float q_k = smoothstep(q_thresh, q_thresh + max(q_soft, 0.001), q_l);
    return q_c * q_k;
}
float fx_voronoi(vec2 q_p, out vec2 q_id, out float q_edge) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    float q_f1 = 8.0; float q_f2 = 8.0; vec2 q_best = vec2(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_g = vec2(float(q_x), float(q_y));
            vec2 q_o = fx_hash2(q_i + q_g);
            vec2 q_r = q_g + q_o - q_f;
            float q_d = dot(q_r, q_r);
            if (q_d < q_f1) { q_f2 = q_f1; q_f1 = q_d; q_best = q_i + q_g; }
            else if (q_d < q_f2) { q_f2 = q_d; }
        }
    }
    q_id = q_best;
    q_edge = sqrt(q_f2) - sqrt(q_f1);
    return sqrt(q_f1);
}

// FL Glow - pass1.frag
// Generated by tools/batches/frischluft.py; edit that generator, not this file.

float own_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 0) return 1.0;
    if (q_i == 1) return 3.0;
    if (q_i == 2) return 0.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 6) return 2.0;
    if (q_i == 7) return 9.0;
    if (q_i == 8) return 10.0;
    if (q_i == 9) return 7.0;
    if (q_i == 11) return 11.0;
    if (q_i == 13 || q_i == 10) return 8.0;
    if (q_i == 14) return 7.0;
    return 0.0;
}
vec3 own_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int own_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}

vec2 own_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float own_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0) * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}

vec4 own_bright_extract(vec4 q_c, float q_thresh, float q_soft, float q_mode) {
    float q_key;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) q_key = max(q_c.r, max(q_c.g, q_c.b));
    else if (q_m == 2) {
        vec3 q_hsv = fx_rgb2hsv(max(fx_straight(q_c).rgb, vec3(0.0)));
        q_key = fx_luma(q_c.rgb) * (0.25 + 0.75 * q_hsv.y);
    } else q_key = fx_luma(q_c.rgb);
    float q_knee = max(q_soft, 0.001);
    float q_t = clamp((q_key - q_thresh + q_knee) / (2.0 * q_knee), 0.0, 1.0);
    float q_curve = q_t * q_t * (3.0 - 2.0 * q_t);
    float q_contrib = max(q_key - q_thresh, q_curve * q_knee)
                    / max(q_key, 1e-4);
    return q_c * clamp(q_contrib, 0.0, 4.0);
}
float own_karis(vec4 q_c) {
    return 1.0 / (1.0 + fx_luma(max(q_c.rgb, vec3(0.0))));
}
vec4 own_tent(sampler2D q_s, vec2 q_uv, float q_radius_px) {
    vec2 q_o = fx_uv(vec2(q_radius_px));
    vec4 q_sum = textureLod(q_s, q_uv, 0.0) * 4.0;
    q_sum += (textureLod(q_s, q_uv + vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv - vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv + vec2(0.0, q_o.y), 0.0)
            + textureLod(q_s, q_uv - vec2(0.0, q_o.y), 0.0)) * 2.0;
    q_sum += textureLod(q_s, q_uv + q_o, 0.0)
           + textureLod(q_s, q_uv - q_o, 0.0)
           + textureLod(q_s, q_uv + vec2(q_o.x, -q_o.y), 0.0)
           + textureLod(q_s, q_uv + vec2(-q_o.x, q_o.y), 0.0);
    return q_sum / 16.0;
}
vec4 own_down(sampler2D q_s, vec2 q_uv, float q_radius_px) {
    // 13-tap overlapping-box downsample (anti-flicker), own weights.
    vec2 q_o = fx_uv(vec2(q_radius_px));
    vec4 q_c = textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = q_c * 0.125 * own_karis(q_c);
    float q_w = 0.125 * own_karis(q_c);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0,
                        q_i < 2 ? 1.0 : -1.0);
        vec4 q_a = textureLod(q_s, q_uv + q_d * q_o, 0.0);
        vec4 q_b = textureLod(q_s, q_uv + q_d * q_o * 2.0, 0.0);
        vec4 q_e = textureLod(q_s, q_uv + vec2(q_d.x * 2.0, 0.0) * q_o, 0.0);
        q_sum += q_a * 0.125 * own_karis(q_a)
               + q_b * 0.03125 * own_karis(q_b)
               + q_e * 0.0625 * own_karis(q_e);
        q_w += 0.125 * own_karis(q_a) + 0.03125 * own_karis(q_b)
             + 0.0625 * own_karis(q_e);
    }
    return q_sum / max(q_w, 1e-5);
}
float own_selection(vec4 q_c, float q_start, float q_end, float q_climax,
                    float q_soften, float q_offset) {
    vec3 q_s = fx_srgb(fx_straight(q_c).rgb);
    float q_l = 0.5 * (max(max(q_s.r, q_s.g), q_s.b)
                     + min(min(q_s.r, q_s.g), q_s.b));
    float q_lo = clamp(q_start + q_offset, 0.0, 1.0);
    float q_hi = clamp(q_end + q_offset, q_lo + 0.001, 1.0);
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_l))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_l));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_l - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
vec3 own_aberrate(vec3 q_c, float q_amt) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_amt);
    q_hsv.y = clamp(q_hsv.y * (1.0 + abs(q_amt) * 2.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv) * step(0.0001, fx_luma(q_c))
         + q_c * (1.0 - step(0.0001, fx_luma(q_c)));
}
vec3 own_low_high(vec3 q_c, vec3 q_low, vec3 q_high, float q_balance) {
    float q_l = clamp(fx_luma(q_c), 0.0, 1.5);
    float q_t = clamp(q_l * 0.8 + q_balance * 0.5, 0.0, 1.0);
    return q_c * mix(q_low, q_high, q_t) * 1.6;
}
float own_aperture_r(float q_angle, float q_shape, float q_rot) {
    int q_s = int(floor(q_shape + 0.5));
    if (q_s == 0) return 1.0;
    float q_sides = 6.0;
    if (q_s == 1) q_sides = 5.0;
    if (q_s == 2) q_sides = 6.0;
    if (q_s == 3) q_sides = 8.0;
    if (q_s == 4) q_sides = 4.0;
    if (q_s == 5) q_sides = 3.0;
    float q_sector = 6.2831853 / q_sides;
    float q_m = mod(q_angle + q_rot, q_sector) - q_sector * 0.5;
    return cos(q_sector * 0.5) / max(cos(q_m), 0.25);
}

vec3 ownl_rgb2hsl(vec3 q_c) {
    float q_mx = max(max(q_c.r, q_c.g), q_c.b);
    float q_mn = min(min(q_c.r, q_c.g), q_c.b);
    float q_l = 0.5 * (q_mx + q_mn);
    float q_d = q_mx - q_mn;
    if (q_d < 1e-6) return vec3(0.0, 0.0, q_l);
    float q_s = q_d / max(1.0 - abs(2.0 * q_l - 1.0), 1e-6);
    float q_h;
    if (q_mx == q_c.r) q_h = mod((q_c.g - q_c.b) / q_d, 6.0);
    else if (q_mx == q_c.g) q_h = (q_c.b - q_c.r) / q_d + 2.0;
    else q_h = (q_c.r - q_c.g) / q_d + 4.0;
    return vec3(q_h / 6.0, clamp(q_s, 0.0, 1.0), q_l);
}
vec3 ownl_hsl2rgb(vec3 q_c) {
    float q_ch = (1.0 - abs(2.0 * q_c.z - 1.0)) * q_c.y;
    float q_x = q_ch * (1.0 - abs(mod(q_c.x * 6.0, 2.0) - 1.0));
    float q_m = q_c.z - q_ch * 0.5;
    vec3 q_rgb;
    float q_h6 = fract(q_c.x) * 6.0;
    if (q_h6 < 1.0) q_rgb = vec3(q_ch, q_x, 0.0);
    else if (q_h6 < 2.0) q_rgb = vec3(q_x, q_ch, 0.0);
    else if (q_h6 < 3.0) q_rgb = vec3(0.0, q_ch, q_x);
    else if (q_h6 < 4.0) q_rgb = vec3(0.0, q_x, q_ch);
    else if (q_h6 < 5.0) q_rgb = vec3(q_x, 0.0, q_ch);
    else q_rgb = vec3(q_ch, 0.0, q_x);
    return q_rgb + vec3(q_m);
}
// Frischluft Color Bias: hue (deg), saturation (%), lightness (%).
vec3 ownl_bias(vec3 q_c, float q_hue_deg, float q_sat, float q_light) {
    if (biasEnable < 0.5) return q_c;
    if (abs(q_hue_deg) < 0.01 && abs(q_sat - 100.0) < 0.01
        && abs(q_light - 100.0) < 0.01) return q_c;
    float q_scale = max(max(q_c.r, q_c.g), q_c.b);
    if (q_scale < 1e-6) return q_c;
    vec3 q_hsl = ownl_rgb2hsl(q_c / q_scale);
    q_hsl.x = fract(q_hsl.x + q_hue_deg / 360.0);
    q_hsl.y = clamp(q_hsl.y * (q_sat * 0.01), 0.0, 1.0);
    q_hsl.z = clamp(q_hsl.z * (q_light * 0.01), 0.0, 1.0);
    return ownl_hsl2rgb(q_hsl) * q_scale;
}
// Frischluft Channel Control: R/G/B/A multipliers in percent.
vec4 ownl_chan(vec4 q_c, float q_r, float q_g, float q_b, float q_a) {
    if (chanEnable < 0.5) return q_c;
    return q_c * vec4(q_r, q_g, q_b, q_a) * 0.01;
}
// Scalar start/end/climax/soften selection window (transparency etc.).
float ownl_range_select(float q_v, float q_start, float q_end,
                        float q_climax, float q_soften) {
    float q_lo = clamp(q_start, 0.0, 1.0);
    float q_hi = clamp(q_end, q_lo + 0.001, 1.0);
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_v))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_v));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_v - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
// Soft-knee bright extract gated by the lightness Selection controls.
// Selection values arrive normalised (0..1); soft knee / clamp raw.
float ownl_hsl_select(vec4 q_c) {
    // Flair Selection hue + saturation windows (start/end/climax/soften/
    // offset each), evaluated on the alternative selection layer if set.
    vec3 q_s = fx_srgb(fx_straight(q_c).rgb);
    vec3 q_hsl = ownl_rgb2hsl(clamp(q_s, vec3(0.0), vec3(1.0)));
    float q_h = ownl_range_select(q_hsl.x,
        clamp(selHueStart * 0.01 + selHueOffset * 0.01, 0.0, 1.0),
        clamp(selHueEnd * 0.01 + selHueOffset * 0.01, 0.0, 1.0),
        selHueClimax * 0.01, selHueSoften * 0.01);
    float q_sat = ownl_range_select(q_hsl.y,
        clamp(selSatStart * 0.01 + selSatOffset * 0.01, 0.0, 1.0),
        clamp(selSatEnd * 0.01 + selSatOffset * 0.01, 0.0, 1.0),
        selSatClimax * 0.01, selSatSoften * 0.01);
    return q_h * q_sat;
}
vec4 ownl_extract(vec4 q_c, vec2 q_uv, float q_start, float q_end,
                  float q_climax, float q_soften, float q_offset,
                  float q_soft_knee, float q_clamp) {
    vec4 q_basis = altSelLayer_connected
        ? textureLod(altSelLayer, q_uv, 0.0) : q_c;
    float q_sel = selEnable > 0.5
        ? own_selection(q_basis, q_start, q_end, q_climax, q_soften,
                        q_offset) * ownl_hsl_select(q_basis)
        : 1.0;
    float q_thresh = selEnable > 0.5
        ? pow(clamp(q_start + q_offset, 0.0, 1.0), 2.2) * 0.85 : 0.0;
    float q_soft = 0.02 + q_soft_knee * 0.004;
    vec4 q_e = own_bright_extract(
        vec4(min(q_c.rgb, vec3(q_clamp)), q_c.a), q_thresh, q_soft, 0.0);
    return vec4(q_e.rgb * q_sel, q_c.a * q_sel);
}
// Plain soft-knee bright extract (threshold / soft knee in percent).
vec4 ownl_bright(vec4 q_c, float q_thresh_pct, float q_soft_knee,
                 float q_clamp) {
    float q_thresh = pow(clamp(q_thresh_pct * 0.01, 0.0, 1.0), 2.2) * 0.9;
    float q_soft = 0.02 + q_soft_knee * 0.004;
    return own_bright_extract(vec4(min(q_c.rgb, vec3(q_clamp)), q_c.a),
                              q_thresh, q_soft, 0.0);
}
vec2 ownl_aspect_off(vec2 q_off_px, float q_aspect, float q_angle) {
    return fx_rot(vec2(q_off_px.x * max(q_aspect, 0.05), q_off_px.y),
                  q_angle);
}
vec4 ownl_sample(sampler2D q_s, vec2 q_uv, vec2 q_off_px, float q_aspect,
                 float q_angle, float q_edge) {
    vec2 q_p = q_uv + fx_uv(ownl_aspect_off(q_off_px, q_aspect, q_angle));
    return textureLod(q_s, own_edge_uv(q_p, q_edge), 0.0);
}
// Pyramid blur kernel. Mode: 0 standard (13-tap Karis downsample),
// 1 angular (elongated axis gather), 2 box (uniform 5x5),
// 3 aberrative (standard kernel; HSL spread applied per level later).
vec4 ownl_kernel(sampler2D q_s, vec2 q_uv, float q_r, float q_mode,
                 float q_aspect, float q_angle, float q_edge) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 2) {
        vec4 q_sum = vec4(0.0);
        for (int q_j = -2; q_j <= 2; ++q_j) {
            for (int q_i = -2; q_i <= 2; ++q_i) {
                q_sum += ownl_sample(q_s, q_uv,
                    vec2(float(q_i), float(q_j)) * q_r * 0.9,
                    q_aspect, q_angle, q_edge);
            }
        }
        return q_sum / 25.0;
    }
    if (q_m == 1) {
        vec4 q_sum = vec4(0.0);
        float q_wsum = 0.0;
        for (int q_i = -4; q_i <= 4; ++q_i) {
            float q_t = float(q_i) * 0.25;
            float q_w = exp(-2.0 * q_t * q_t);
            vec4 q_c = ownl_sample(q_s, q_uv, vec2(q_t * q_r * 3.4, 0.0),
                                   q_aspect, q_angle, q_edge);
            q_sum += q_c * q_w * own_karis(q_c);
            q_wsum += q_w * own_karis(q_c);
        }
        for (int q_i = -1; q_i <= 1; q_i += 2) {
            vec4 q_c = ownl_sample(q_s, q_uv,
                vec2(0.0, float(q_i) * q_r * 0.7),
                q_aspect, q_angle, q_edge);
            q_sum += q_c * 0.35 * own_karis(q_c);
            q_wsum += 0.35 * own_karis(q_c);
        }
        return q_sum / max(q_wsum, 1e-5);
    }
    vec4 q_c0 = textureLod(q_s, own_edge_uv(q_uv, q_edge), 0.0);
    vec4 q_sum = q_c0 * 0.2 * own_karis(q_c0);
    float q_wsum = 0.2 * own_karis(q_c0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0,
                        q_i < 2 ? 1.0 : -1.0);
        vec4 q_a = ownl_sample(q_s, q_uv, q_d * q_r,
                               q_aspect, q_angle, q_edge);
        vec4 q_b = ownl_sample(q_s, q_uv, vec2(q_d.x * 1.6, 0.0) * q_r,
                               q_aspect, q_angle, q_edge);
        vec4 q_e = ownl_sample(q_s, q_uv, q_d * q_r * 2.2,
                               q_aspect, q_angle, q_edge);
        q_sum += q_a * 0.1 * own_karis(q_a)
               + q_b * 0.075 * own_karis(q_b)
               + q_e * 0.025 * own_karis(q_e);
        q_wsum += 0.1 * own_karis(q_a) + 0.075 * own_karis(q_b)
                + 0.025 * own_karis(q_e);
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Tent upsample with aspect/angle/edge handling; box mode upsamples
// with a uniform 3x3 so the boxy kernel character survives compositing.
vec4 ownl_tent(sampler2D q_s, vec2 q_uv, float q_r, float q_mode,
               float q_aspect, float q_angle, float q_edge) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 2) {
        vec4 q_sum = vec4(0.0);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                q_sum += ownl_sample(q_s, q_uv,
                    vec2(float(q_i), float(q_j)) * q_r,
                    q_aspect, q_angle, q_edge);
            }
        }
        return q_sum / 9.0;
    }
    float q_asp = q_aspect;
    if (q_m == 1) q_asp *= 2.2;
    vec4 q_sum = textureLod(q_s, own_edge_uv(q_uv, q_edge), 0.0) * 4.0;
    q_sum += (ownl_sample(q_s, q_uv, vec2(q_r, 0.0), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(-q_r, 0.0), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(0.0, q_r), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(0.0, -q_r), q_asp, q_angle, q_edge)) * 2.0;
    q_sum += ownl_sample(q_s, q_uv, vec2(q_r, q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(-q_r, -q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(q_r, -q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(-q_r, q_r), q_asp, q_angle, q_edge);
    return q_sum / 16.0;
}
// Blend an additive-light effect over the footage. ownl_BLEND_OPTS order.
vec3 ownl_blend_light(vec3 q_base, vec4 q_eff, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_base + q_eff.rgb;
    if (q_m == 1) {
        vec3 q_t = clamp(q_eff.rgb, vec3(0.0), vec3(1.0));
        return q_base + q_t - q_base * q_t;
    }
    if (q_m == 2) {
        vec3 q_straight = min(q_eff.rgb / max(q_eff.a, 0.02), vec3(2.0));
        return mix(q_base, q_straight, clamp(q_eff.a, 0.0, 1.0));
    }
    vec3 q_top = q_base + q_eff.rgb;
    if (q_m == 10) {  // max weight
        float q_w = clamp(max(q_eff.r, max(q_eff.g, q_eff.b)), 0.0, 1.0);
        return mix(q_base, q_top, q_w);
    }
    if (q_m == 11) return max(q_base - q_eff.rgb, vec3(0.0));
    if (q_m == 12) return q_base / max(vec3(1.0) - clamp(q_eff.rgb, vec3(0.0), vec3(0.95)), vec3(0.05));
    if (q_m == 13) return max(q_base, q_top);
    if (q_m == 14) return min(q_base, q_top);
    if (q_m >= 15 && q_m <= 18) {  // hue/saturation/color/luminosity
        vec3 q_b = ownl_rgb2hsl(clamp(q_base, vec3(0.0), vec3(1.0)));
        vec3 q_t = ownl_rgb2hsl(clamp(q_top, vec3(0.0), vec3(1.0)));
        vec3 q_r = q_b;
        if (q_m == 15) q_r.x = q_t.x;
        if (q_m == 16) q_r.y = q_t.y;
        if (q_m == 17) { q_r.x = q_t.x; q_r.y = q_t.y; }
        if (q_m == 18) q_r.z = q_t.z;
        return ownl_hsl2rgb(q_r);
    }
    if (q_m >= 19 && q_m <= 22) return q_base;  // alpha modes: colour kept
    if (q_m == 23) return q_eff.rgb / max(q_eff.a, 0.02);
    float q_fx = 4.0;
    if (q_m == 4) q_fx = 5.0;
    if (q_m == 5) q_fx = 8.0;
    if (q_m == 6) q_fx = 2.0;
    if (q_m == 7) q_fx = 9.0;
    if (q_m == 8) q_fx = 10.0;
    if (q_m == 9) q_fx = 7.0;
    return fx_blend(q_base, q_top, q_fx);
}
// Show / blend / opacity composite shared by the four light effects.
// q_show: 0 normal, 1 effect only, 2 selection only (q_vis preview).
vec4 ownl_composite(vec4 q_src, vec4 q_eff, float q_blend, float q_opacity,
                    float q_show, vec3 q_vis) {
    float q_op = clamp(q_opacity * 0.01, 0.0, 1.0);
    int q_s = int(floor(q_show + 0.5));
    if (q_s == 1) {
        float q_a = clamp(max(q_eff.a, fx_luma(q_eff.rgb)) * q_op,
                          0.0, 1.0);
        return fx_out(vec4(q_eff.rgb * q_op, q_a));
    }
    if (q_s == 2) {
        return fx_out(vec4(q_vis, max(q_src.a, 0.001)));
    }
    if (q_s == 3) {  // selected footage (manual Show mode)
        float q_sel = clamp(fx_luma(q_vis), 0.0, 1.0);
        return fx_out(vec4(fx_straight(q_src).rgb * q_sel,
                           q_src.a * q_sel));
    }
    vec3 q_base = fx_straight(q_src).rgb;
    vec3 q_col = mix(q_base, ownl_blend_light(q_base, q_eff, q_blend), q_op);
    float q_ea = clamp(max(q_eff.a, fx_luma(q_eff.rgb) * 0.7) * q_op,
                       0.0, 1.0);
    float q_a = clamp(q_src.a + (1.0 - q_src.a) * q_ea, 0.0, 1.0);
    int q_bm = int(floor(q_blend + 0.5));
    float q_eb = clamp(fx_luma(q_eff.rgb), 0.0, 1.0) * q_op;
    if (q_bm == 19) q_a = clamp(q_src.a + q_eb, 0.0, 1.0);
    if (q_bm == 20) q_a = clamp(q_src.a - q_eb, 0.0, 1.0);
    if (q_bm == 21) q_a = clamp(q_src.a * q_eb, 0.0, 1.0);
    if (q_bm == 22) q_a = q_eb;
    if (q_bm == 23) q_a = clamp(q_eff.a * q_op, 0.0, 1.0);
    return fx_out(vec4(q_col, q_a));
}


// Soft-knee excess over threshold (own maths): quadratic knee below/above
// the threshold, linear excess above it. Scaling colour by excess/key keeps
// the highlight hue/saturation instead of greying it toward white.
float fl_excess(float q_key, float q_thr, float q_knee) {
    float q_k = max(q_knee, 0.001);
    float q_x = q_key - q_thr;
    float q_soft = clamp((q_x + q_k) / (2.0 * q_k), 0.0, 1.0);
    return max(max(q_x, q_soft * q_soft * q_k - q_k * 0.5 + q_x * q_soft), 0.0);
}
float fl_karis(vec3 q_c) { return 1.0 / (1.0 + fx_luma(max(q_c, vec3(0.0)))); }
// Karis-weighted tent gather of the source: kills single-pixel fireflies
// before the pyramid so highlights bloom as smooth energy, not sparkle noise.
vec4 fl_tent_src(vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(q_r));
    vec4 q_c = fx_src(q_uv);
    vec4 q_sum = q_c * 4.0 * fl_karis(q_c.rgb);
    float q_w = 4.0 * fl_karis(q_c.rgb);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0, q_i < 2 ? 1.0 : -1.0);
        vec4 q_s = fx_src(q_uv + q_d * q_o);
        float q_kw = fl_karis(q_s.rgb);
        q_sum += q_s * q_kw; q_w += q_kw;
    }
    return q_sum / max(q_w, 1e-5);
}
// Tent upsample of a pyramid level (smooths the coarse texel grid).
vec4 fl_tent(sampler2D q_s, vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(max(q_r, 0.5)));
    vec4 q_sum = textureLod(q_s, q_uv, 0.0) * 0.5;
    q_sum += (textureLod(q_s, q_uv + vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv - vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv + vec2(0.0, q_o.y), 0.0)
            + textureLod(q_s, q_uv - vec2(0.0, q_o.y), 0.0)) * 0.125;
    return q_sum;
}
// Hue-preserving soft clip: roll the glow luminance off, keep its colour.
vec3 fl_rolloff(vec3 q_c, float q_roll) {
    float q_l = fx_luma(q_c);
    return q_c / (1.0 + q_l * q_roll);
}

vec4 own_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    // Three octave levels: extract tent (core), mid pyramid, outer pyramid.
    vec4 q_l1 = mix(fl_tent(fxa, uv, max(radius * 0.055, 2.0)),
                    fl_tent(fxc, uv, max(radius * 0.020, 1.5)), 0.35);
    vec4 q_l2 = fl_tent(fxc, uv, max(radius * 0.038, 1.5));
    vec4 q_l3 = fl_tent(fxe, uv, max(radius * 0.090, 2.0));
    if (glowMode > 2.5) {
        float q_spread = aberrativeSpread / 360.0;
        q_l1.rgb = own_aberrate(max(q_l1.rgb, vec3(0.0)), -q_spread * 0.6);
        q_l2.rgb = own_aberrate(max(q_l2.rgb, vec3(0.0)), q_spread * 0.35);
        q_l3.rgb = own_aberrate(max(q_l3.rgb, vec3(0.0)), q_spread);
    }
    float q_w1 = coreWeight * 0.01;
    float q_w2 = midWeight * 0.01 * pow(0.80, falloff);
    float q_w3 = outerWeight * 0.01 * pow(0.80, falloff * 2.0);
    vec4 q_glow4 = q_l1 * q_w1 + q_l2 * q_w2 + q_l3 * q_w3;
    vec3 q_glow = max(q_glow4.rgb, vec3(0.0));
    // Gamma shapes the falloff: >1 lifts the faint halo (dreamier tail).
    q_glow = pow(q_glow, vec3(pow(1.0 / max(gamma, 0.05), 0.60)));
    q_glow *= amount * 0.0044;
    q_glow *= 1.0 + (flickerAmount * 0.01) * 0.5
            * sin(aurea.time.x * flickerSpeed * 6.2831853
                  + fx_hash1(float(seed)) * 6.2831853);
    if (tintAmount > 0.01)
        q_glow = mix(q_glow, tintColor.rgb * fx_luma(q_glow) * 2.4,
                     tintAmount * 0.01);
    q_glow = ownl_bias(q_glow, biasHue, biasSat, biasLight);
    // Saturation preservation in the halo, then hue-preserving rolloff.
    float q_gl = fx_luma(q_glow);
    q_glow = own_sat(q_glow, 1.0 + 0.24 * (1.0 - clamp(q_gl, 0.0, 1.0)));
    q_glow = fl_rolloff(q_glow, 0.18);
    vec4 q_eff = ownl_chan(vec4(q_glow, clamp(q_glow4.a * 0.55, 0.0, 1.0)),
                           chanR, chanG, chanB, chanA);
    float q_sel = own_selection(q_src, selStart * 0.01, selEnd * 0.01,
                                selClimax * 0.01, selSoften * 0.01,
                                selOffset * 0.01);
    return ownl_composite(q_src, q_eff, blendMode, opacity, showMode,
                          vec3(q_sel));
}

float own_master_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;   // Add
    if (q_i == 2) return 3.0;   // Screen
    if (q_i == 3) return 2.0;   // Multiply
    if (q_i == 4) return 4.0;   // Overlay
    if (q_i == 5) return 5.0;   // Soft Light
    if (q_i == 6) return 8.0;   // Lighten
    return 0.0;                 // Normal
}
vec4 own_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5 && bloomRadius > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec4 q_b = fx_bright(fx_src(q_uv), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, bloomRadius) * 0.7071)), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, bloomRadius) * 0.7071)), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 7.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22,
                    1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = own_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c.rgb = fx_hsv2rgb(q_hsv);
    }
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853
                        + fx_hash1(seed) * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        vec2 q_ctr = q_uv - vec2(0.5);
        float q_d = length(q_ctr) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        float q_v = smoothstep(q_r, q_r + q_soft, q_d);
        q_c.rgb *= 1.0 - q_v * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, seed));
        vec3 q_grain = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_grain * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              own_master_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 v3_finish_main(vec2 uv) {
    return own_finish(own_effect_main(uv), uv);
}

float v3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)),
                                     vec3(0.2126, 0.7152, 0.0722)); }
float v3_range(float q_v, float q_lo, float q_hi, float q_climax,
               float q_soften) {
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_v))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_v));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_v - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
float v3_hsl_mask(vec2 q_uv) {
    if (selEnable < 0.5) return 1.0;
    vec4 q_basis = altSelLayer_connected
        ? textureLod(altSelLayer, q_uv, 0.0) : fx_src(q_uv);
    vec3 q_s = clamp(fx_srgb(fx_straight(q_basis).rgb), vec3(0.0), vec3(1.0));
    vec3 q_hsv = fx_rgb2hsv(q_s);
    float q_mx = max(q_s.r, max(q_s.g, q_s.b));
    float q_mn = min(q_s.r, min(q_s.g, q_s.b));
    float q_light = 0.5 * (q_mx + q_mn);
    float q_sat = (q_mx - q_mn)
                / max(1.0 - abs(2.0 * q_light - 1.0), 1e-4);
    float q_h = v3_range(q_hsv.x,
        clamp((selHueStart + selHueOffset) * 0.01, 0.0, 1.0),
        clamp((selHueEnd + selHueOffset) * 0.01, 0.0, 1.0),
        selHueClimax * 0.01, selHueSoften * 0.01);
    float q_sa = v3_range(q_sat,
        clamp((selSatStart + selSatOffset) * 0.01, 0.0, 1.0),
        clamp((selSatEnd + selSatOffset) * 0.01, 0.0, 1.0),
        selSatClimax * 0.01, selSatSoften * 0.01);
    return q_h * q_sa;
}
vec4 v3_post(vec4 q_premul, vec2 q_uv) {
    vec4 q_src_p = fx_src(q_uv);
    vec3 q_src = fx_straight(q_src_p).rgb;
    float q_a = clamp(q_premul.a, 0.0, 1.0);
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // Selection hue/saturation restricts where the effect applies.
    float q_mask = 1.0;
    q_c = mix(q_src, q_c, q_mask);
    q_a = mix(q_src_p.a, q_a, q_mask);
    
    if (v3ShowMatte > 0.5 && v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = fx_straight(q_bg_p).rgb * (v3BgBrightness * 0.01);
        float q_bk = clamp(q_bg_p.a, 0.0, 1.0) * v3BgOpacity * 0.01;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, q_a); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0))
                                       * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk);
        else q_c += q_bg * q_bk;
    }
    if (v3ShowColor > 0.5) {
        q_c = max((q_c - v3BlackPoint)
                  / max(v3WhitePoint - v3BlackPoint, 0.01), vec3(0.0));
        q_c = pow(q_c, vec3(1.0 / max(v3GammaR, 0.05),
                            1.0 / max(v3GammaG, 0.05),
                            1.0 / max(v3GammaB, 0.05)));
        q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) * 0.01
            + vec3(v3LiftR, v3LiftG, v3LiftB);
        float q_l0 = v3_lum(q_c);
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b))
                     - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(q_l0), q_c,
                  1.0 + (v3Vibrance * 0.01) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
        q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0, 0.05),
                  q_sh * v3ShadowTintAmt * 0.01);
        q_c = mix(q_c, v3HighTint.rgb * max(q_l0, 0.05),
                  q_hi * v3HighTintAmt * 0.01);
        q_c = max((q_c - 0.18) * (v3MidContrast * 0.01) + 0.18, vec3(0.0));
        if (v3SoftClip > 0.01) {
            float q_k = 1.0 - v3SoftClip * 0.005;
            q_c = mix(q_c, vec3(q_k) + (q_c - q_k)
                           / (1.0 + max(q_c - q_k, vec3(0.0))),
                      step(vec3(q_k), q_c));
        }
    }
    if (v3ShowOptics > 0.5) {
        if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01
            || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01
            || v3EdgeLighten > 0.01) {
            vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
            float q_c0 = v3_lum(q_src);
            float q_bl = 0.25 * (
                v3_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb)
              + v3_lum(fx_src(q_uv - vec2(q_e.x, 0.0)).rgb)
              + v3_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb)
              + v3_lum(fx_src(q_uv - vec2(0.0, q_e.y)).rgb));
            float q_hp = q_c0 - q_bl;
            q_c += q_hp * (v3Sharpen * 0.01 + v3Texture * 0.005);
            q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity * 0.005) * 0.25;
            float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
            q_c *= 1.0 - q_edge * v3EdgeDarken * 0.006;
            q_c += q_edge * v3EdgeLighten * 0.0035;
        }
        if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
            vec3 q_glow = vec3(0.0);
            for (int q_i = 0; q_i < 8; ++q_i) {
                float q_ang = float(q_i) * 0.78539816;
                vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang))
                                   * v3GlowRadius * 0.5);
                vec4 q_s = fx_src(q_uv + q_off);
                q_glow += max(fx_straight(q_s).rgb
                              - v3GlowThr * 0.01, vec3(0.0));
            }
            q_glow /= 8.0;
            q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt * 0.01);
            q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation * 0.01);
        }
        if (v3ChromaFringe > 0.01) {
            vec2 q_dir = fx_rot(q_uv - vec2(0.5), v3ChromaAngle);
            float q_r = pow(length(q_dir) * 1.4142,
                            max(v3ChromaFalloff, 0.05));
            vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * q_dir * q_r * 2.0;
            float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, q_k);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, q_k);
        }
    }
    float q_evo = v3EvoPhase + aurea.time.x * v3EvoSpeed;
    if (v3ShowAnim > 0.5) {
        if (v3GrainAmt > 0.01) {
            vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
            float q_t = floor(aurea.time.y) + floor(q_evo * 24.0);
            float q_g = fx_hash(q_gp + q_t * 0.37
                                + float(v3Seed) * 13.7) - 0.5;
            vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t * 0.37),
                             fx_hash(q_gp + 47.3 + q_t * 0.37),
                             fx_hash(q_gp + 23.9 + q_t * 0.37)) - 0.5;
            q_c += mix(vec3(q_g), q_gc, v3GrainColor * 0.01)
                 * (v3GrainAmt * 0.01) * 0.35;
        }
        if (v3Flicker > 0.01) {
            float q_f = fx_hash(vec2(
                floor(aurea.time.x * v3FlickerSpeed + q_evo),
                float(v3Seed)));
            q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker * 0.01;
        }
        if (v3Pulse > 0.01) {
            float q_p = sin((aurea.time.x * v3PulseSpeed + q_evo)
                            * 6.2831853 + v3PulsePhase * 0.0174533);
            q_c *= 1.0 + q_p * v3Pulse * 0.005;
        }
    }
    if (v3ShowAlpha > 0.5) {
        q_c *= exp2(v3Exposure);
        q_a = pow(clamp(q_a * v3AlphaGain * 0.01, 0.0, 1.0),
                  1.0 / max(v3AlphaGamma, 0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
            float q_na = 0.25 * (fx_src(q_uv + vec2(q_e.x, 0.0)).a
                               + fx_src(q_uv - vec2(q_e.x, 0.0)).a
                               + fx_src(q_uv + vec2(0.0, q_e.y)).a
                               + fx_src(q_uv - vec2(0.0, q_e.y)).a);
            q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na);
        }
        if (v3PremultFix > 0.01)
            q_c = mix(q_c, q_c * max(q_a, 0.001), v3PremultFix * 0.01);
        if (v3Posterize > 0.5) {
            float q_lv = max(v3Posterize, 2.0);
            q_c = floor(clamp(q_c, vec3(0.0), vec3(1.0)) * q_lv) / q_lv;
        }
        if (v3Dither > 0.01) {
            float q_d = fx_hash(fx_px(q_uv) + float(v3Seed)) - 0.5;
            q_c += q_d * (v3Dither * 0.01) / 32.0;
        }
    }
    float q_mixk = v3ShowAlpha > 0.5 ? v3Mix * 0.01 : 1.0;
    if (v3ShowMatte > 0.5 && v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu == 0 ? v3_lum(fx_straight(q_m).rgb)
                   : q_mu == 1 ? q_m.a : q_mu == 2 ? q_m.r
                   : q_mu == 3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather,
                                          abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (
                textureLod(v3Matte, q_uv + vec2(q_e.x, 0.0), 0.0).a
              + textureLod(v3Matte, q_uv - vec2(q_e.x, 0.0), 0.0).a
              + textureLod(v3Matte, q_uv + vec2(0.0, q_e.y), 0.0).a
              + textureLod(v3Matte, q_uv - vec2(0.0, q_e.y), 0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather * 0.01, 0.0, 1.0));
            q_mv = clamp(q_mv + v3MatteChoke * 0.01, 0.0, 1.0);
        }
        q_mixk *= clamp(q_mv, 0.0, 1.0) * clamp(v3MatteOpacity * 0.01, 0.0, 1.0);
    }
    vec3 q_blended = q_c;
    if (v3ShowAlpha > 0.5 && abs(v3BlendMode - 2.0) > 0.5) {
        int q_bm = int(floor(v3BlendMode + 0.5));
        float q_fx = q_bm == 0 ? 1.0 : q_bm == 1 ? 3.0 : q_bm == 3 ? 4.0
                   : q_bm == 4 ? 5.0 : q_bm == 5 || q_bm == 10
                   || q_bm == 13 ? 8.0 : q_bm == 6 ? 2.0 : q_bm == 7 ? 9.0
                   : q_bm == 8 ? 10.0 : q_bm == 9 || q_bm == 14 ? 7.0
                   : q_bm == 11 ? 11.0 : 0.0;
        q_blended = q_bm == 12
            ? q_src / max(vec3(1.0) - clamp(q_c, vec3(0.0), vec3(0.95)),
                          vec3(0.05))
            : q_bm >= 19 ? q_src
            : fx_blend(max(q_src, vec3(0.0)), max(q_c, vec3(0.0)), q_fx);
        if (q_bm >= 15 && q_bm <= 18) {
            vec3 q_bh = fx_rgb2hsv(clamp(q_src, vec3(0.0), vec3(1.0)));
            vec3 q_th = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.0)));
            if (q_bm == 15) q_bh.x = q_th.x;
            if (q_bm == 16) q_bh.y = q_th.y;
            if (q_bm == 17) { q_bh.x = q_th.x; q_bh.y = q_th.y; }
            if (q_bm == 18) q_bh.z = q_th.z;
            q_blended = fx_hsv2rgb(q_bh);
        }
    }
    vec3 q_rgb = mix(max(q_src, vec3(0.0)), max(q_blended, vec3(0.0)), q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk);
    if (v3ShowAlpha > 0.5) {
        q_out_a *= v3Opacity * 0.01;
        int q_bm = int(floor(v3BlendMode + 0.5));
        float q_eb = clamp(v3_lum(q_c), 0.0, 1.0);
        if (q_bm == 19) q_out_a = clamp(q_src_p.a + q_eb, 0.0, 1.0);
        if (q_bm == 20) q_out_a = clamp(q_src_p.a - q_eb, 0.0, 1.0);
        if (q_bm == 21) q_out_a = clamp(q_src_p.a * q_eb, 0.0, 1.0);
        if (q_bm == 22) q_out_a = q_eb;
        if (q_bm == 23) q_out_a = q_a;
        int q_cmp = int(floor(v3Compare + 0.5));
        if (q_cmp == 1 && q_uv.x < v3ComparePos * 0.01) {
            q_rgb = q_src; q_out_a = q_src_p.a;
        }
        if (q_cmp == 2) {
            float q_w = smoothstep(v3ComparePos * 0.01 - 0.002,
                                   v3ComparePos * 0.01 + 0.002, q_uv.x);
            q_rgb = mix(q_src, q_rgb, q_w);
            q_out_a = mix(q_src_p.a, q_out_a, q_w);
        }
    }
    return vec4(max(q_rgb, vec3(0.0)) * clamp(q_out_a, 0.0, 1.0),
                clamp(q_out_a, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    return v3_post(v3_finish_main(uv), uv);
}
