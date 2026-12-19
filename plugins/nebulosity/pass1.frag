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
    vec2 q_drift = fx_dir(driftDirection) * aurea.time.x * driftSpeed;
    vec2 q_dom = (q_px + q_drift) / max(gasScale, 1.0) + seed * 0.53;
    float q_warp = fx_fbm(q_dom * 1.7 + 13.1, 3);
    float q_gas = fx_fbm(q_dom + q_warp * gasWarp * 0.02, int(gasDetail + 0.5));
    float q_gas2 = fx_fbm(q_dom * 2.3 - q_warp * 0.6 + 71.7, int(gasDetail + 0.5));
    float q_dust = fx_fbm(q_dom * 3.1 + 37.3, 4);
    float q_g = pow(clamp(q_gas * gasContrast * 0.01, 0.0, 1.5),
                    0.6 + gasSharpness * 0.02)
              * gasDensity * 0.01;
    q_g *= 1.0 - dustLanes * 0.01 * smoothstep(0.45, 0.85, q_dust);
    vec3 q_pal = mix(fx_lin(colorGas1.rgb), fx_lin(colorGas2.rgb),
                     clamp(q_gas2 * 1.6 - 0.3 + (paletteBalance - 50.0) * 0.008, 0.0, 1.0));
    q_pal = mix(q_pal, fx_lin(colorGas3.rgb),
                smoothstep(0.55, 0.95, q_gas) * 0.7);
    vec3 q_neb = fx_lin(colorDeep.rgb) + q_pal * q_g;
    // Stars: two hashed grids, round falloff, optional twinkle.
    float q_stars = 0.0;
    for (int q_l = 0; q_l < 2; ++q_l) {
        float q_cell = q_l == 0 ? 26.0 : 11.0;
        vec2 q_id = floor((q_px + q_drift * (0.3 + 0.4 * float(q_l))) / q_cell);
        vec2 q_h = fx_hash2(q_id + seed * 1.93 + float(q_l) * 91.0);
        if (q_h.x * 100.0 < starDensity) {
            vec2 q_c = (q_id + q_h) * q_cell - q_drift * (0.3 + 0.4 * float(q_l));
            float q_d = length(q_px - q_c);
            float q_tw = 1.0 - twinkle * 0.01 * 0.5
                       * (0.5 + 0.5 * sin(aurea.time.x * (2.0 + q_h.y * 5.0) + q_h.x * 40.0));
            vec2 q_sd2 = abs(q_px - q_c);
            float q_spike = (exp(-q_sd2.y * q_sd2.y / 1.2)
                             * exp(-q_sd2.x / max(spikeLength, 0.5))
                           + exp(-q_sd2.x * q_sd2.x / 1.2)
                             * exp(-q_sd2.y / max(spikeLength, 0.5)))
                          * starSpikes * 0.01;
            q_stars += (exp(-q_d * q_d / max(starSize * starSize, 0.05)) + q_spike)
                     * (0.35 + q_h.y) * q_tw * (q_l == 0 ? 1.0 : 0.55);
        }
    }
    q_neb += fx_lin(starColor.rgb) * 1.25 * q_stars * starBrightness * 0.01
           * (1.0 - clamp(q_g, 0.0, 0.8));
    vec2 q_core_d = (q_px - fx_px(corePoint)) / max(aurea.layer.xy, vec2(1.0));
    q_neb += fx_lin(coreColor.rgb) * coreAmount * 0.01
           * exp(-dot(q_core_d, q_core_d) * 7.0);
    if (shootingStars > 0.5) {
        float q_st2 = fract(aurea.time.x * shootingSpeed * 0.02 + seed * 0.37);
        vec2 q_luv2 = aurea_layer_uv(uv);
        float q_band = abs((q_luv2.x * 0.8 + q_luv2.y * 0.55) - q_st2 * 1.7 + 0.15);
        float q_head = smoothstep(0.35, 0.0, abs(q_luv2.x - (q_st2 * 1.3 - 0.15)));
        q_neb += vec3(0.9, 0.95, 1.0) * exp(-q_band * q_band * 2600.0)
               * q_head * sin(q_st2 * 3.14159) * shootingStars * 0.02;
    }
    vec2 q_luv = aurea_layer_uv(uv);
    float q_vig = 1.0 - vignetteAmount * 0.01
                * smoothstep(0.35, 1.05, length(q_luv - 0.5) * 1.6);
    q_neb *= q_vig;
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_blended = fx_blend(q_st.rgb, max(q_neb, vec3(0.0)), blendMode);
    vec3 q_rgb = mix(q_st.rgb, q_blended, mixLayer * 0.01);
    float q_a = useLayerAlpha > 0.5 ? q_st.a : fx_inlayer(uv);
    vec4 q_res = fx_out(vec4(q_rgb, max(q_a, q_st.a * (1.0 - mixLayer * 0.01))));
    return q_res;
}
