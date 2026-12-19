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

vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_warp = (vec2(fx_fbm(q_px / max(warpScale, 1.0) + seed * 0.61, 3),
                        fx_fbm(q_px / max(warpScale, 1.0) + 47.3 + seed * 0.61, 3)) - 0.5)
                  * warpAmount * 2.0;
    vec2 q_p = q_px + q_warp;
    vec2 q_pts[6];
    q_pts[0] = fx_px(point1); q_pts[1] = fx_px(point2); q_pts[2] = fx_px(point3);
    q_pts[3] = fx_px(point4); q_pts[4] = fx_px(point5); q_pts[5] = fx_px(point6);
    vec3 q_cols[6];
    q_cols[0] = color1.rgb; q_cols[1] = color2.rgb; q_cols[2] = color3.rgb;
    q_cols[3] = color4.rgb; q_cols[4] = color5.rgb; q_cols[5] = color6.rgb;
    vec2 q_ctr = fx_px(centerOffset);
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_ph = float(q_i) * 2.39996 + seed;
        q_pts[q_i] += vec2(cos(aurea.time.x * animateSpeed * 0.05 + q_ph),
                           sin(aurea.time.x * animateSpeed * 0.037 + q_ph * 1.7))
                      * animateAmount;
        q_pts[q_i] = q_ctr + fx_rot(q_pts[q_i] - q_ctr, gradientRotation)
                     * gradientScale * 0.01;
    }
    int q_csm = int(floor(colorSpaceMode + 0.5));
    if (q_csm == 1) { for (int q_i = 0; q_i < 6; ++q_i) q_cols[q_i] = fx_rgb2hsv(q_cols[q_i]); }
    if (q_csm == 2) { for (int q_i = 0; q_i < 6; ++q_i) q_cols[q_i] = fx_srgb(q_cols[q_i]); }
    float q_diag = max(length(aurea.layer.xy), 1.0);
    float q_pow = mix(falloff, 0.6, softness * 0.01);
    vec3 q_sum = vec3(0.0); float q_wsum = 0.0;
    int q_gm2 = int(floor(gradientMode + 0.5));
    float q_best = 1e9; vec3 q_nearest = q_cols[0];
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (float(q_i) >= pointCount) break;
        float q_d = length(q_p - q_pts[q_i]) / q_diag + 0.015;
        float q_w = 1.0 / pow(q_d, q_pow);
        if (q_gm2 == 1) q_w = exp(-q_d * q_d * q_pow * 14.0);
        else if (q_gm2 == 3) q_w = max(0.0, 1.0 - q_d * q_pow * 0.85);
        if (q_d < q_best) { q_best = q_d; q_nearest = q_cols[q_i]; }
        q_sum += q_cols[q_i] * q_w; q_wsum += q_w;
    }
    vec3 q_grad = q_gm2 == 2 ? q_nearest : q_sum / max(q_wsum, 1e-5);
    if (q_csm == 1) q_grad = fx_hsv2rgb(vec3(fract(q_grad.x), clamp(q_grad.y, 0.0, 1.0), q_grad.z));
    if (q_csm == 2) q_grad = fx_lin(clamp(q_grad, 0.0, 1.0));
    float q_l = fx_luma(q_grad);
    q_grad = mix(vec3(q_l), q_grad, gradeSaturation * 0.01);
    q_grad = pow(max(q_grad, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05))) * gradeBrightness * 0.01;
    if (posterizeBands > 1.5)
        q_grad = floor(clamp(q_grad, 0.0, 1.0) * posterizeBands + 0.5) / posterizeBands;
    if (contourAmount > 0.5) {
        float q_band = fract(fx_luma(q_grad) * 14.0);
        float q_line = smoothstep(contourWidth * 0.01, 0.0, min(q_band, 1.0 - q_band));
        q_grad *= 1.0 - q_line * contourAmount * 0.008;
    }
    q_grad += (fx_hash(q_px + fract(aurea.time.x) * 91.7) - 0.5) * dither * 0.004;
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    float q_a = (useLayerAlpha > 0.5 ? q_st.a : fx_inlayer(uv)) * opacity * 0.01;
    vec3 q_blended = fx_blend(q_st.rgb, max(q_grad, vec3(0.0)), blendMode);
    vec3 q_rgb = mix(q_st.rgb, q_blended, mixLayer * 0.01);
    vec4 q_res = fx_out(vec4(q_rgb, max(q_a, q_st.a * (1.0 - mixLayer * 0.01))));
    return q_res;
}
