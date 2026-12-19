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

// ---- cx_missing2 batch5 helpers (own maths) ----
float b5_time() { return aurea.time.x * (xAnimShow > 0.5 ? xAnimSpeed : 1.0)
                        + (xAnimShow > 0.5 ? xAnimPhase : 0.0); }
vec4 b5_src(vec2 q_uv) { return fx_src(q_uv); }
vec4 b5_straight(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec3 b5_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 b5_hue(vec3 q_c, float q_rad) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rad / 6.2831853);
    return fx_hsv2rgb(q_h);
}
vec3 b5_temp(vec3 q_c, float q_t) {  // q_t -1..1, + warmer
    return max(q_c * vec3(1.0 + 0.32 * q_t, 1.0 + 0.06 * q_t, 1.0 - 0.34 * q_t), vec3(0.0));
}
vec3 b5_gel(float q_idx, vec3 q_base) {
    int q_m = int(floor(q_idx + 0.5));
    vec3 q_g = vec3(1.0);
    if (q_m == 1) q_g = vec3(1.0, 0.72, 0.42);
    else if (q_m == 2) q_g = vec3(0.55, 0.75, 1.0);
    else if (q_m == 3) q_g = vec3(1.0, 0.85, 0.45);
    else if (q_m == 4) q_g = vec3(1.0, 0.55, 0.62);
    else if (q_m == 5) q_g = vec3(0.35, 0.95, 1.0);
    else if (q_m == 6) q_g = vec3(0.45, 1.0, 0.55);
    else if (q_m == 7) q_g = vec3(0.72, 0.60, 1.0);
    else if (q_m == 8) q_g = vec3(1.0, 0.62, 0.25);
    else if (q_m == 9) q_g = vec3(1.0, 0.35, 0.85);
    else if (q_m == 10) q_g = vec3(0.45, 0.62, 0.95);
    else if (q_m == 11) q_g = vec3(1.0, 0.42, 0.72);
    return q_base * q_g * (q_m == 0 ? 1.0 : 1.35);
}
// Luma band matte: white near Position, falling off over Range (both %).
float b5_matte_band(float q_v, float q_pos, float q_range) {
    float q_p = q_pos / 100.0;
    float q_r = max(q_range / 100.0, 0.01);
    float q_k = clamp(1.0 - abs(q_v - q_p) / q_r, 0.0, 1.0);
    return q_k * q_k * (3.0 - 2.0 * q_k);
}
vec2 b5_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    if (q_m == 3) return fract(q_uv);
    return q_uv;
}
// Anisotropic golden-angle disc blur of source, radii in layer px.
vec4 b5_blur_src(vec2 q_uv, float q_rx, float q_ry, int q_taps) {
    if (max(q_rx, q_ry) < 0.5) return fx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        vec2 q_off = vec2(cos(q_a) * q_rx, sin(q_a) * q_ry) * sqrt(q_t);
        q_sum += fx_src(q_uv + fx_uv(q_off)) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 b5_blur_tex(sampler2D q_s, vec2 q_uv, float q_rx, float q_ry, int q_taps) {
    if (max(q_rx, q_ry) < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        vec2 q_off = vec2(cos(q_a) * q_rx, sin(q_a) * q_ry) * sqrt(q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_off), 0.0) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Threshold BEFORE blur: each tap is thresholded, then accumulated.
vec3 b5_glow_src(vec2 q_uv, float q_radius, float q_thr, float q_soft, int q_taps) {
    vec3 q_sum = vec3(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t);
        vec4 q_c = fx_straight(fx_src(q_uv + fx_uv(q_off)));
        float q_k = smoothstep(q_thr, q_thr + max(q_soft, 0.01), fx_luma(q_c.rgb));
        q_sum += q_c.rgb * q_k * q_c.a * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float b5_edge_mag(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(max(q_scale, 0.25)));
    float q_tl = fx_luma(b5_straight(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(b5_straight(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(b5_straight(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(b5_straight(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(b5_straight(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(b5_straight(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(b5_straight(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(b5_straight(q_uv + vec2(q_e.x, q_e.y)).rgb);
    return length(vec2((q_tr + 2.0*q_mr + q_br) - (q_tl + 2.0*q_ml + q_bl),
                       (q_bl + 2.0*q_bc + q_br) - (q_tl + 2.0*q_tc + q_tr)));
}
vec2 b5_grad(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(max(q_scale, 0.25)));
    float q_l = fx_luma(b5_straight(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_r = fx_luma(b5_straight(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_u = fx_luma(b5_straight(q_uv - vec2(0.0, q_e.y)).rgb);
    float q_d = fx_luma(b5_straight(q_uv + vec2(0.0, q_e.y)).rgb);
    return vec2(q_r - q_l, q_d - q_u);
}
// Smooth 1D value noise for shake / flicker (own maths).
float b5_noise1(float q_t, float q_seed) {
    float q_i = floor(q_t); float q_f = fract(q_t);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(fx_hash1(q_i + q_seed * 17.31), fx_hash1(q_i + 1.0 + q_seed * 17.31), q_u) * 2.0 - 1.0;
}
float b5_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
// Radial spot: radius/falloff in % of frame height, aspect stretches x.
float b5_spot(vec2 q_uv, vec2 q_center, float q_aspect, float q_radius,
              float q_falloff_radius, float q_falloff) {
    vec2 q_d = (q_uv - q_center) * vec2(b5_aspect() / max(q_aspect, 0.05), 1.0);
    float q_dist = length(q_d) * 100.0;
    float q_r = max(q_radius, 0.1);
    float q_fr = max(q_falloff_radius, 0.1);
    float q_edge = q_r + q_fr * (1.0 - clamp(q_falloff / 100.0, 0.0, 1.0) * 0.8);
    float q_k = 1.0 - smoothstep(q_r - q_fr * clamp(q_falloff / 100.0, 0.0, 1.0), q_edge, q_dist);
    return clamp(q_k, 0.0, 1.0);
}
// Elliptical soft shape in a rotated/scaled frame; q_size in % of height.
float b5_ellipse(vec2 q_uv, vec2 q_center, float q_sx, float q_sy, float q_rot, float q_soft) {
    vec2 q_d = (q_uv - q_center) * vec2(b5_aspect(), 1.0);
    q_d = fx_rot(q_d, -q_rot);
    vec2 q_r = vec2(max(q_sx, 0.1), max(q_sy, 0.1)) / 100.0;
    float q_dist = length(q_d / q_r);
    float q_s = clamp(q_soft / 100.0, 0.01, 1.0);
    return 1.0 - smoothstep(1.0 - q_s, 1.0 + q_s * 0.35, q_dist);
}
// Inverse homography: map output uv back into unit-square source coords
// for quad p0=TL p1=TR p2=BR p3=BL (own maths, analytic 3x3 inverse).
vec2 b5_quad_inv(vec2 q_uv, vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_d1 = q_p1 - q_p2; vec2 q_d2 = q_p3 - q_p2; vec2 q_s = q_p0 - q_p1 + q_p2 - q_p3;
    float q_den = q_d1.x * q_d2.y - q_d1.y * q_d2.x;
    float q_g = abs(q_den) < 1e-6 ? 0.0 : (q_s.x * q_d2.y - q_s.y * q_d2.x) / q_den;
    float q_h = abs(q_den) < 1e-6 ? 0.0 : (q_d1.x * q_s.y - q_d1.y * q_s.x) / q_den;
    float q_a = q_p1.x - q_p0.x + q_g * q_p1.x;
    float q_b = q_p3.x - q_p0.x + q_h * q_p3.x;
    float q_c = q_p0.x;
    float q_d = q_p1.y - q_p0.y + q_g * q_p1.y;
    float q_e = q_p3.y - q_p0.y + q_h * q_p3.y;
    float q_f = q_p0.y;
    // inverse of [[a,b,c],[d,e,f],[g,h,1]] applied to (uv,1)
    float q_A = q_e - q_f * q_h; float q_B = q_c * q_h - q_b;
    float q_D = q_f * q_g - q_d; float q_E = q_a - q_c * q_g;
    float q_G = q_d * q_h - q_e * q_g; float q_H = q_b * q_g - q_a * q_h;
    float q_I = q_a * q_e - q_b * q_d;
    float q_w = q_G * q_uv.x + q_H * q_uv.y + q_I;
    if (abs(q_w) < 1e-7) return vec2(-10.0);
    return vec2((q_A * q_uv.x + q_B * q_uv.y + (q_b * q_f - q_c * q_e)) / q_w,
                (q_D * q_uv.x + q_E * q_uv.y + (q_c * q_d - q_a * q_f)) / q_w);
}
vec3 b5_cc(vec3 q_c) {  // original Color Correct group (cc* params)
    q_c = b5_hue(q_c, ccHue);
    q_c = b5_sat(q_c, 1.0 + ccSaturation / 100.0);
    q_c *= 1.0 + ccBrightness / 100.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
    return b5_temp(max(q_c, vec3(0.0)), ccTemperature / 100.0);
}
vec3 b5_apply_light(vec3 q_base, vec3 q_light, float q_blend) {
    int q_m = int(floor(q_blend + 0.5));
    if (q_m == 1) return 1.0 - (1.0 - clamp(q_base, 0.0, 1.0)) * (1.0 - clamp(q_light, 0.0, 1.0));
    if (q_m == 2) return max(q_base - q_light, vec3(0.0));
    return q_base + q_light;
}

float b5_poly(vec2 q_p, float q_sides, float q_rot) {
    vec2 q = fx_rot(q_p, -q_rot);
    float q_seg = 6.2831853 / q_sides;
    float q_a = mod(atan(q.y, q.x), q_seg) - q_seg * 0.5;
    return length(q) * cos(q_a) / max(cos(q_seg * 0.5), 0.2);
}
vec3 b5_coat(vec3 q_base, float q_hue, float q_sat) {
    vec3 q_hsv = fx_rgb2hsv(max(q_base, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_hue);
    q_hsv.y = clamp(q_hsv.y * q_sat + 0.25, 0.0, 1.0);
    q_hsv.z = max(q_hsv.z, 0.62);
    return fx_hsv2rgb(q_hsv);
}
vec4 b5_flare(vec2 uv, vec2 q_pos, float q_scale_mul) {
    vec4 q_src = b5_straight(uv);
    vec2 q_p = fx_px(uv);
    vec2 q_fp = fx_px(q_pos);
    vec2 q_cp = fx_px(pivot);
    float q_res = clamp(aurea.region.w / 1080.0, 0.4, 2.0);
    float q_sc = scale / 100.0 * q_res * q_scale_mul;
    float q_soft = mix(0.55, 2.0, clamp(softness / 100.0, 0.0, 1.0));
    vec2 q_d = q_p - q_fp;
    vec2 q_dasp = vec2(q_d.x * 100.0 / max(aspect, 1.0), q_d.y);
    float q_dist = length(q_dasp);
    float q_ang = atan(q_dasp.y, q_dasp.x) + angle;
    vec3 q_tint = b5_temp(flareColor.rgb, warmth / 100.0);
    float q_chroma = chromaAmt / 100.0;
    vec3 q_flare = vec3(0.0);
    // Veiling glare, cooling with distance.
    {
        float q_gs = max(460.0 * q_sc * q_soft, 1.0);
        float q_g = 0.75 * exp(-pow(q_dist / (q_gs * 0.3), 1.6))
                  + 0.32 * exp(-q_dist / (q_gs * 0.9))
                  + 0.09 * exp(-q_dist / (q_gs * 2.4));
        vec3 q_gc = mix(q_tint * vec3(1.06, 0.98, 0.9), q_tint * vec3(0.68, 0.84, 1.22),
                        clamp(q_dist / q_gs, 0.0, 1.0));
        q_flare += q_gc * q_g * 0.30;
    }
    if (elHotSpot > 0.5) {
        float q_cs = max(48.0 * q_sc * q_soft, 0.5);
        float q_core = 2.4 * exp(-pow(q_dist / (q_cs * 0.4), 2.0))
                     + 0.85 * exp(-q_dist / (q_cs * 0.95))
                     + 0.30 / (1.0 + pow(q_dist / (q_cs * 1.7), 2.2));
        q_flare += q_tint * q_core * 0.62;
    }
    if (elDisc > 0.5) {
        float q_dr = max(300.0 * q_sc, 1.0);
        float q_pd = q_dist - q_dr;
        float q_fill = 1.0 - smoothstep(-q_dr * 0.3 * q_soft, q_dr * 0.3 * q_soft, q_pd);
        float q_rim = exp(-pow(q_pd / max(q_dr * 0.07 * q_soft, 1.0), 2.0));
        q_flare += mix(q_tint, vec3(0.45, 0.65, 1.0), 0.5)
                 * (q_fill * (0.35 + 0.65 * smoothstep(-q_dr, -q_dr * 0.15, q_pd)) * 0.13
                    + q_rim * 0.2);
    }
    if (elEllipse > 0.5) {
        float q_er = max(210.0 * q_sc, 1.0);
        vec2 q_ed = vec2(q_dasp.x * 0.55, q_dasp.y);
        float q_pd = length(q_ed) - q_er;
        q_flare += b5_coat(q_tint, 0.08, 1.25)
                 * exp(-pow(q_pd / max(q_er * 0.10 * q_soft, 1.0), 2.0)) * 0.22;
    }
    if (elRing > 0.5) {
        float q_hr = 440.0 * q_sc;
        float q_hw = max(26.0 * q_sc * q_soft, 0.5) * (0.4 + haloAmt / 100.0);
        float q_sep = q_hw * 0.45 * q_chroma;
        vec3 q_rings = vec3(exp(-pow((q_dist - q_hr + q_sep) / (q_hw * 0.62), 2.0)),
                            exp(-pow((q_dist - q_hr) / (q_hw * 0.62), 2.0)),
                            exp(-pow((q_dist - q_hr - q_sep) / (q_hw * 0.62), 2.0)));
        float q_coatv = 0.72 + 0.28 * cos(q_ang * 2.0)
                      + 0.18 * fx_noise(vec2(cos(q_ang), sin(q_ang)) * 2.4 + float(seed));
        q_flare += b5_coat(mix(q_tint, vec3(1.0, 0.62, 0.36), 0.35),
                           clamp((q_dist - q_hr) / (q_hw * 3.0), -1.0, 1.0) * 0.08, 1.3)
                 * (q_rings + vec3(exp(-pow((q_dist - q_hr) / (q_hw * 2.0), 2.0)) * 0.32))
                 * q_coatv * 0.30 * haloAmt / 100.0;
    }
    if (elChromaRing > 0.5) {
        float q_hr = 550.0 * q_sc;
        float q_hw = max(13.0 * q_sc * q_soft, 0.5);
        float q_sep = q_hw * (0.6 + q_chroma * 0.9);
        q_flare += vec3(exp(-pow((q_dist - q_hr + q_sep) / q_hw, 2.0)),
                        exp(-pow((q_dist - q_hr) / q_hw, 2.0)),
                        exp(-pow((q_dist - q_hr - q_sep) / q_hw, 2.0))) * q_chroma * 0.16;
    }
    if (elChromaBands > 0.5) {
        float q_bands = 0.5 + 0.5 * sin(q_dist / max(15.0 * q_sc, 1.0));
        q_flare += fx_hsv2rgb(vec3(fract(q_dist / max(640.0 * q_sc, 1.0) + 0.55), 0.8, 1.0))
                 * q_bands * exp(-q_dist / max(580.0 * q_sc, 1.0)) * q_chroma * 0.10;
    }
    // Ghost train along the position -> pivot axis (multi-element reflections).
    {
        int q_n = int(clamp(float(ghostCount), 0.0, 12.0));
        for (int q_i = 0; q_i < 12; ++q_i) {
            if (q_i >= q_n) break;
            float q_t = (float(q_i) + 1.0) / (float(q_n) + 1.0);
            vec2 q_gc = mix(q_fp, q_cp, q_t * 1.65 - 0.18)
                      + (fx_hash2(vec2(float(q_i), float(seed))) - 0.5) * 26.0 * q_sc;
            float q_gr = max((34.0 + fx_hash1(float(q_i) * 3.1 + float(seed)) * 95.0)
                             * q_sc * ghostSize / 100.0, 1.0);
            vec2 q_gd = q_p - q_gc;
            float q_gdist = length(vec2(q_gd.x * 100.0 / max(aspect, 1.0), q_gd.y));
            vec3 q_gcol = b5_coat(q_tint, fx_hash1(float(q_i) * 7.3 + float(seed)) * 0.55 - 0.12,
                                  1.15 + q_chroma * 0.7);
            float q_amt = ghostAmt / 100.0 * (0.5 + 0.5 * fx_hash1(float(q_i) * 5.7));
            if (elCircles > 0.5 || elCircle > 0.5) {
                float q_pd = q_gdist - q_gr;
                float q_fill = 1.0 - smoothstep(-q_gr * 0.55 * q_soft, q_gr * 0.12, q_pd);
                float q_rim = exp(-pow(q_pd / max(q_gr * 0.09 * q_soft, 1.0), 2.0));
                q_flare += q_gcol * (q_fill * 0.10 + q_rim * 0.17) * q_amt;
            }
            if (elPolygons > 0.5 || elPolygon > 0.5) {
                float q_pr = b5_poly(q_gd, clamp(float(irisBlades), 3.0, 16.0),
                                     angle + float(q_i) * 0.37) ;
                float q_pd = q_pr - q_gr * 0.72;
                float q_fill = 1.0 - smoothstep(-q_gr * 0.4 * q_soft, q_gr * 0.08, q_pd);
                float q_rim = exp(-pow(q_pd / max(q_gr * 0.07 * q_soft, 1.0), 2.0));
                q_flare += q_gcol * (q_fill * 0.08 + q_rim * 0.15) * q_amt;
            }
        }
    }
    // Diffraction family.
    {
        float q_fall = exp(-q_dist / max(520.0 * q_sc, 1.0));
        if (elSpikes > 0.5 || elStar > 0.5) {
            float q_spokes = elStar > 0.5 ? clamp(float(irisBlades), 3.0, 16.0) : 4.0;
            float q_spike = pow(abs(cos(q_ang * q_spokes * 0.5)), 42.0);
            float q_spike2 = pow(abs(cos(q_ang * q_spokes * 0.5 + 0.39)), 90.0) * 0.5;
            q_flare += q_tint * (q_spike + q_spike2) * q_fall * spikeAmt / 100.0 * 0.85;
        }
        if (elFanRays > 0.5) {
            float q_fan = pow(0.5 + 0.5 * sin(q_ang * 26.0 + fx_noise(vec2(cos(q_ang), sin(q_ang)) * 3.0) * 3.0), 3.0);
            q_flare += q_tint * q_fan * q_fall * 0.16 * spikeAmt / 100.0;
        }
        if (elRadialStreaks > 0.5) {
            float q_rs = pow(0.5 + 0.5 * sin(q_ang * 72.0 + float(seed)), 6.0);
            q_flare += q_tint * q_rs * exp(-q_dist / max(300.0 * q_sc, 1.0)) * 0.22;
        }
        if (elRandomSpikes > 0.5) {
            float q_rsp = pow(fx_noise(vec2(q_ang * 9.0, float(seed) * 0.37)), 5.0);
            q_flare += q_tint * q_rsp * q_fall * 0.5 * spikeAmt / 100.0;
        }
        if (elSpiralRays > 0.5) {
            float q_sp = pow(0.5 + 0.5 * sin(q_ang * 9.0 + q_dist / max(46.0 * q_sc, 1.0)), 4.0);
            q_flare += b5_coat(q_tint, 0.1, 1.2) * q_sp * q_fall * 0.18;
        }
        if (elCaustic > 0.5 || elStarCaustic > 0.5) {
            vec2 q_w = q_dasp / max(150.0 * q_sc, 1.0);
            float q_ca = sin(q_w.x * 4.2 + sin(q_w.y * 3.6)) * sin(q_w.y * 3.9 + sin(q_w.x * 3.1));
            q_flare += q_tint * pow(clamp(q_ca * 0.5 + 0.5, 0.0, 1.0), 4.0)
                     * exp(-q_dist / max(380.0 * q_sc, 1.0)) * 0.30;
        }
    }
    if (elStripe > 0.5) {
        vec2 q_sd = fx_rot(q_d, -angle);
        float q_th = max(9.0 * q_sc * q_soft, 0.6);
        float q_prof = exp(-pow(q_sd.y / q_th, 2.0))
                     + 0.42 * exp(-pow(q_sd.y / (q_th * 3.5), 2.0))
                     + 0.10 * exp(-abs(q_sd.y) / (q_th * 9.0));
        float q_len = exp(-abs(q_sd.x) / max(620.0 * q_sc, 1.0));
        vec3 q_stripe = vec3(q_prof * exp(-pow((q_sd.y - q_th * q_chroma) / q_th, 2.0)) * 0.6,
                             q_prof, q_prof * 1.15);
        q_flare += mix(q_tint, vec3(0.45, 0.65, 1.0), 0.45) * q_stripe * q_len
                 * streakAmt / 100.0 * 0.55;
    }
    if (elEdgeStreak > 0.5) {
        float q_off = max(max(-q_pos.x, q_pos.x - 1.0), max(-q_pos.y, q_pos.y - 1.0));
        if (q_off > 0.0) {
            vec2 q_edge_p = clamp(q_pos, vec2(0.0), vec2(1.0));
            vec2 q_ed = fx_px(uv - q_edge_p);
            float q_streak = exp(-pow(q_ed.y / max(14.0 * q_sc, 1.0), 2.0))
                           * exp(-abs(q_ed.x) / max(700.0 * q_sc, 1.0));
            q_flare += q_tint * q_streak * clamp(q_off * 3.0, 0.0, 1.0) * streakAmt / 100.0 * 0.7;
        }
    }
    if (dirtAmt > 0.5) {
        float q_dirt = fx_fbm(q_p / max(90.0 * q_res, 1.0) + float(seed) * 3.1, 4);
        q_flare *= 1.0 + (q_dirt - 0.5) * dirtAmt / 100.0 * 0.9;
        q_flare += q_tint * pow(q_dirt, 5.0) * dirtAmt / 100.0 * 0.25
                 * exp(-q_dist / max(600.0 * q_sc, 1.0));
    }
    // Occlusion + flicker + off-frame fade.
    float q_occ = 1.0;
    {
        vec4 q_occ_src = occlusionLayer_connected
            ? fx_straight(textureLod(occlusionLayer, q_pos, 0.0))
            : b5_straight(clamp(q_pos, vec2(0.0), vec2(1.0)));
        float q_chan = fx_luma(q_occ_src.rgb);
        int q_cm = int(floor(occlusionChannel + 0.5));
        if (q_cm == 1) q_chan = q_occ_src.r;
        else if (q_cm == 2) q_chan = q_occ_src.g;
        else if (q_cm == 3) q_chan = q_occ_src.b;
        else if (q_cm == 4) q_chan = q_occ_src.a;
        float q_k = smoothstep(occlusionThreshold / 100.0,
                               occlusionThreshold / 100.0 + max(occlusionSoftness / 100.0, 0.01),
                               q_chan);
        if (occlusionInvert > 0.5) q_k = 1.0 - q_k;
        q_occ = mix(0.25, 1.0, q_k);
    }
    float q_flick = 1.0 + b5_noise1(b5_time() * (2.0 + flickerSpeed / 100.0 * 22.0),
                                    float(seed)) * flickerAmt / 100.0 * 0.55;
    float q_off_frame = clamp(1.25 - max(abs(q_pos.x - 0.5), abs(q_pos.y - 0.5)) * 0.9, 0.25, 1.0);
    q_flare *= brightness / 100.0 * q_occ * q_flick * q_off_frame;
    vec3 q_c = b5_apply_light(q_src.rgb, q_flare, blend);
    return vec4(b5_cc(max(q_c, vec3(0.0))),
                clamp(q_src.a + fx_luma(q_flare) * 0.4, 0.0, 1.0));
}

vec4 b5_core(vec2 uv) {
    float q_z = max(lightZ + cameraDolly, 5.0) / 55.0;
    float q_fov = tan(radians(clamp(cameraFov, 10.0, 120.0)) * 0.5) / tan(radians(21.0));
    vec2 q_proj = useHostLight > 0.5 ? position
                : vec2(0.5) + (position - vec2(0.5)) * q_fov / q_z;
    float q_scale_mul = clamp(1.0 / q_z, 0.25, 3.0);
    vec4 q_c = b5_flare(uv, q_proj, q_scale_mul);
    vec4 q_src = b5_straight(uv);
    float q_fade = mix(1.0, clamp(1.4 / q_z, 0.15, 1.3), depthFade / 100.0);
    q_c.rgb = mix(q_src.rgb, q_c.rgb, clamp(q_fade, 0.0, 1.0));
    // Parallax ghost echo offset by depth.
    vec2 q_echo_pos = q_proj + (pivot - q_proj) * parallaxAmt / 100.0 * 0.22 * (q_z - 1.0);
    vec4 q_echo = b5_flare(uv, q_echo_pos, q_scale_mul * 0.55);
    q_c.rgb += max(q_echo.rgb - q_src.rgb, vec3(0.0)) * 0.35;
    if (inputIsLinear < 0.5) q_c.rgb = fx_lin(fx_srgb(q_c.rgb));
    return q_c;
}

// ---- cx_missing2 finishing pipeline (neutral defaults) ----
float b5_ext_matte(vec2 q_uv, vec4 q_orig) {
    int q_m = int(floor(xMatteMode + 0.5));
    float q_k = 1.0;
    if (q_m == 0) {
        vec2 q_d = (q_uv - xMatteCenter) * vec2(b5_aspect(), 1.0);
        float q_r = length(q_d) * 2.0;
        float q_rad = xMatteRadius / 100.0;
        float q_fe = max(xMatteFeather / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_rad - q_fe, q_rad + q_fe, q_r);
    } else if (q_m == 1) {
        float q_l = fx_luma(q_orig.rgb);
        float q_fe = max(xMatteFeather / 200.0, 0.001);
        q_k = smoothstep(xMatteLumaLo / 100.0 - q_fe, xMatteLumaLo / 100.0 + q_fe, q_l)
            * (1.0 - smoothstep(xMatteLumaHi / 100.0 - q_fe, xMatteLumaHi / 100.0 + q_fe, q_l));
    } else if (q_m == 2) {
        float q_d = distance(q_orig.rgb, xMatteChroma.rgb);
        q_k = 1.0 - smoothstep(xMatteChromaTol / 100.0,
                               xMatteChromaTol / 100.0 + max(xMatteChromaSoft / 100.0, 0.001), q_d);
    } else if (q_m == 3) {
        if (xMatteLayer_connected) {
            vec4 q_ml = textureLod(xMatteLayer, q_uv, 0.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    } else {
        q_k = q_orig.a;
    }
    if (xMatteInvert > 0.5) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = b5_straight(uv);
    vec4 col = b5_core(uv);
    vec3 c = max(col.rgb, vec3(0.0));
    float a = clamp(col.a, 0.0, 1.0);
    if (xMatteShow > 0.5) {
        float q_mk = b5_ext_matte(uv, orig);
        c = mix(orig.rgb, c, q_mk);
        a = mix(orig.a, a, q_mk);
    }
    if (xGradeShow > 0.5) {
        c *= exp2(xExposure);
        c = pow(max(c, vec3(0.0)), vec3(1.0 / max(xGamma, 0.05))) * (xGain / 100.0) + xLift / 100.0;
        c = b5_temp(max(c, vec3(0.0)), xTemp / 100.0);
        c.g *= 1.0 + xTint / 200.0; c.rb *= 1.0 - xTint / 400.0;
        c = (max(c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
        c = b5_sat(max(c, vec3(0.0)), 1.0 + xSaturation / 100.0);
        float q_sat0 = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
        c = mix(vec3(fx_luma(c)), c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        c = b5_hue(max(c, vec3(0.0)), xHueShift);
        if (xSoftClip > 0.01) {
            float q_k = xSoftClip / 100.0;
            c = mix(c, c / (1.0 + max(c - 0.75, vec3(0.0))), q_k);
        }
        c = max(c, vec3(0.0));
    }
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01
                               || xSharpen > 0.01 || xDenoise > 0.01)) {
        vec3 q_blur = fx_straight(b5_blur_src(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 60.0),
                                              max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 60.0), 24)).rgb;
        vec3 q_hp = orig.rgb - q_blur;
        float q_edge = clamp(b5_edge_mag(uv, max(xDetailRadius, 0.5)) * 2.0, 0.0, 1.0);
        float q_protect = 1.0 - q_edge * (xEdgeProtect / 100.0) * 0.9;
        c += q_hp * ((xDetailAmt + xSharpen) / 100.0) * q_protect;
        c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2 * q_protect;
        c = mix(c, q_blur, (xDenoise / 100.0) * (1.0 - q_edge) * 0.85);
        c = max(c, vec3(0.0));
    }
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_glow = b5_glow_src(uv, xGlowRadius, xGlowThresh / 100.0, xGlowSoft / 100.0, 32)
                    + b5_glow_src(uv, xGlowRadius * 0.35, xGlowThresh / 100.0, xGlowSoft / 100.0, 24) * 0.7;
        q_glow = mix(q_glow, vec3(fx_luma(q_glow)) * xGlowColor.rgb * 1.8, xGlowTintAmt / 100.0);
        q_glow += vec3(1.0, 0.32, 0.14) * fx_luma(q_glow) * (xHalation / 100.0) * 0.6;
        c += q_glow * (xGlowAmt / 100.0);
        a = clamp(a + fx_luma(q_glow) * xGlowAmt / 250.0, 0.0, 1.0);
    }
    if (xAnimShow > 0.5) {
        float q_t = b5_time();
        c *= 1.0 + (xPulseAmt / 100.0) * 0.5 * sin(q_t * xPulseSpeed * 6.2831853 + float(xSeed));
        if (xFlickerAmt > 0.01)
            c *= 1.0 + b5_noise1(q_t * 18.0, float(xSeed)) * xFlickerAmt / 200.0;
        if (xGrainAmt > 0.01) {
            vec2 q_gp = fx_px(uv) / max(xGrainSize, 0.25) + float(xSeed) * 13.7
                      + floor(q_t * 24.0) * 7.31;
            float q_g = fx_hash(floor(q_gp)) - 0.5;
            vec3 q_gc = vec3(fx_hash(floor(q_gp) + 7.1), fx_hash(floor(q_gp) + 13.7),
                             fx_hash(floor(q_gp) + 29.3)) - 0.5;
            c += mix(vec3(q_g), q_gc, xGrainChroma / 100.0) * xGrainAmt / 100.0 * 0.35;
        }
        if (abs(xVigAmt) > 0.01) {
            vec2 q_p = (uv - 0.5) * vec2(b5_aspect(), 1.0);
            float q_d = length(q_p) * 2.0;
            float q_v = smoothstep(xVigRadius / 100.0,
                                   xVigRadius / 100.0 + mix(0.05, 1.2, xVigSoft / 100.0), q_d);
            c *= 1.0 - q_v * xVigAmt / 100.0 * 0.85;
        }
        c = max(c, vec3(0.0));
    }
    if (xOutShow > 0.5) {
        if (xBlendMode > 0.5) {
            vec3 q_blended = fx_blend(orig.rgb, c, xBlendMode);
            c = mix(c, q_blended, xBlendAmt / 100.0 * orig.a);
        }
        a = clamp(a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    }
    float q_mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    c = mix(max(c, vec3(0.0)), orig.rgb, q_mo);
    a = mix(a, orig.a, q_mo);
    if (gpuRendering > 2.5) c = fx_lin(floor(fx_srgb(c) * 255.0 + 0.5) / 255.0);
    else if (gpuRendering > 0.5 && gpuRendering < 1.5) c = floor(c * 1024.0 + 0.5) / 1024.0;
    vec4 q_out = fx_out(vec4(max(c, vec3(0.0)), a));
    if (xOutShow > 0.5 && xCompareMode > 0.5) {
        int q_cm = int(floor(xCompareMode + 0.5));
        if (q_cm == 1) {
            vec2 q_uv2 = vec2(fract(uv.x * 2.0), uv.y);
            q_out = uv.x < 0.5 ? fx_src(q_uv2) : q_out;
            if (abs(uv.x - 0.5) < 0.002) q_out = vec4(vec3(1.0), 1.0);
        } else {
            q_out = uv.x < xComparePos / 100.0 ? fx_src(uv) : q_out;
            if (abs(uv.x - xComparePos / 100.0) < 0.002) q_out = vec4(vec3(1.0), 1.0);
        }
    }
    return q_out;
}
