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

float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}

float rain_layer(vec2 uv, float q_layer, float t) {
    float q_depth_f = 0.45 + q_layer * 0.38 * rainDepth / 140.0;
    float q_angle = rainAngle + (fx_hash1(q_layer * 7.0 + randomSeed) - 0.5)
                    * directionVariance / 100.0 * 0.35;
    if (extRainOn > 0.5) {
        q_angle += sin(t * extGustRate / 22.0 + q_layer) * extWindGust / 100.0 * 0.28;
    }
    vec2 q_dir = vec2(sin(q_angle), cos(q_angle));
    vec2 q_perp = vec2(q_dir.y, -q_dir.x);
    vec2 q_px = fx_px(uv - panXY + 0.5);
    float q_along = dot(q_px, q_dir);
    float q_across = dot(q_px, q_perp);
    float q_tile = max(tileWidth, 5.0) * q_depth_f;
    float q_gen = max(generationWidth, 5.0);
    float q_col = floor(q_across / (q_tile * 0.16) * (100.0 / q_gen));
    float q_col_x = (q_col + 0.5) * q_tile * 0.16 * q_gen / 100.0;
    float q_speed = rainSpeed * q_depth_f
                    * (1.0 + (fx_hash(vec2(q_col, q_layer + randomSeed)) - 0.5)
                       * speedVariance / 50.0);
    float q_cycle = max(particleLifespan * 4.0, 40.0);
    float q_fall = mod(q_along + t * q_speed
                       + fx_hash(vec2(q_col, q_layer * 3.0 + randomSeed)) * q_cycle,
                       q_cycle);
    float q_len = dropSize * q_depth_f * (0.7 + 0.6 * fx_hash(vec2(q_col, 9.0 + randomSeed)));
    float q_head = q_fall;
    float q_tail = q_fall - q_len;
    float q_in_streak = smoothstep(q_tail, q_head, 0.0) * step(0.0, q_head);
    float q_along_mask = smoothstep(-q_len, 0.0, -q_tail) * step(q_tail, 0.0)
                         * step(0.0, q_head);
    float q_dist_across = abs(q_across - q_col_x);
    float q_width = (dropShape > 0.5 ? 1.15 : 0.75) * q_depth_f + blur * 0.9;
    float q_drop = exp(-q_dist_across * q_dist_across / max(q_width * q_width, 0.05));
    float q_fade = clamp(q_head / max(q_len, 1.0), 0.0, 1.0);
    float q_density = step(fx_hash(vec2(q_col, q_layer * 13.0 + randomSeed)),
                           rainAmount / 130.0);
    float q_bright = 1.0 - brightnessVariance / 100.0
                     * fx_hash(vec2(q_col, 21.0 + randomSeed));
    float q_splash_cut = 1.0;
    if (splashOnGround > 0.5) {
        float q_ground_px = groundHeight / 100.0 * aurea.region.w;
        q_splash_cut = step(fx_px(uv).y, q_ground_px);
    }
    if (splashOnLayer_connected) {
        vec4 q_sl = fx_straight(textureLod(splashOnLayer, uv, 0.0));
        float q_sv = layerUseChannel < 0.5 ? q_sl.a
                     : (layerUseChannel < 1.5 ? fx_luma(q_sl.rgb)
                        : cx_chan(q_sl, layerUseChannel - 1.0));
        if (layerMode < 0.5) q_sv = step(0.5, q_sv);
        float q_fallthru = step(fallthruPercent / 100.0,
                                fx_hash(vec2(q_col, 31.0 + randomSeed)));
        float q_pc = pixelChooserInteraction > 0.5 ? q_sv : 0.0;
        q_splash_cut *= 1.0 - q_sv * q_fallthru
                        * clamp(float(fallthruMaximum) * 0.5 + 0.5, 0.0, 1.0)
                        * (0.5 + q_pc * 0.5);
    }
    return q_drop * q_along_mask * q_fade * q_density * q_bright * q_splash_cut;
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec4 q_bg = src;
    if (compositeLayer_connected) {
        vec2 q_bg_uv = (uv - 0.5) * (100.0 / max(compositeDepth, 1.0)) + 0.5;
        q_bg = fx_straight(textureLod(compositeLayer, q_bg_uv, 0.0));
    }
    if (compositeOnAlpha > 0.5 && !compositeLayer_connected) q_bg = vec4(0.0);
    vec3 q_drop_rgb = dropColor.rgb;
    if (colorSourceLayer_connected) {
        q_drop_rgb = fx_straight(textureLod(colorSourceLayer, uv, 0.0)).rgb;
    }
    float q_layers = extRainOn > 0.5 ? extLayers : 3.0;
    float q_rain = 0.0;
    for (int q_i = 0; q_i < 5; ++q_i) {
        if (float(q_i) >= q_layers) break;
        q_rain += rain_layer(uv, float(q_i), t) * (0.55 + 0.3 * float(q_i));
    }
    q_rain = clamp(q_rain, 0.0, 1.6) * dropOpacity / 100.0;
    vec3 col = q_bg.rgb;
    float q_back = extRainOn > 0.5 ? extBacklight / 100.0 : 0.3;
    vec3 q_rain_col = q_drop_rgb * (0.55 + q_back * fx_luma(q_bg.rgb) * 1.4);
    if (extRainOn > 0.5) {
        col *= 1.0 - extWetLook / 100.0 * 0.35;
        col = cx_sat(col, 1.0 - extWetLook / 100.0 * 0.25);
        float q_mist = fx_fbm(fx_px(uv) * 0.006 + vec2(t * 0.05, 0.0), 4);
        col = mix(col, extMistColor.rgb, q_mist * extMistAmount / 100.0 * 0.4);
        q_rain_col += vec3(extDropGlow / 100.0 * 0.25);
    }
    col = mix(col, q_rain_col, clamp(q_rain, 0.0, 1.0));
    float q_a = clamp(q_bg.a + q_rain * (1.0 - q_bg.a), 0.0, 1.0);
    if (extRainOn > 0.5 && extSplashAmount > 0.01) {
        float q_ground_y = splashOnGround > 0.5 ? groundHeight / 100.0 : 0.92;
        float q_band = exp(-abs(uv.y - q_ground_y) * 46.0);
        vec2 q_sp = vec2(fx_px(uv).x / max(extSplashSize, 1.0), floor(t * 14.0));
        float q_splash = step(0.86, fx_hash(vec2(floor(q_sp.x), q_sp.y)));
        float q_crown = q_band * q_splash * extSplashAmount / 100.0
                        * (0.4 + splashHeight / 100.0)
                        * (0.5 + abs(sin(splashAngle)) * 0.5);
        col += q_drop_rgb * q_crown * 0.8;
        q_a = clamp(q_a + q_crown * 0.5, 0.0, 1.0);
    }
    if (splashOnGround > 0.5 && viewGround > 0.5) {
        float q_gy = groundHeight / 100.0;
        float q_grid = step(0.96, fract(uv.x * 24.0)) + step(0.96, fract(uv.y * 24.0));
        float q_plane = smoothstep(q_gy, q_gy + 0.01, uv.y);
        col = mix(col, vec3(0.75, 0.25, 0.95), q_plane * clamp(q_grid, 0.0, 1.0) * 0.8);
        col = mix(col, vec3(1.0, 0.2, 0.9), (1.0 - smoothstep(0.0, 0.004, abs(uv.y - q_gy))) * 0.9);
        q_a = max(q_a, q_plane * 0.6);
    }
    if (extLensOn > 0.5 && extLensDrops > 0.01) {
        vec2 q_cell = fx_px(uv) / max(extLensDropSize, 2.0);
        vec2 q_id = floor(q_cell);
        vec2 q_center = q_id + 0.25 + 0.5 * fx_hash2(q_id + randomSeed);
        q_center.y += fract(t * 0.03 * (1.0 + extLensTrails / 40.0)
                            + fx_hash(q_id)) * extLensTrails / 100.0 * 2.0;
        float q_d = length((q_cell - q_center) * extLensDropSize);
        float q_drop_mask = smoothstep(extLensDropSize * 0.42, extLensDropSize * 0.30, q_d)
                            * step(fx_hash(q_id + 5.0), extLensDrops / 100.0);
        vec2 q_refract = normalize(q_cell - q_center + vec2(0.001))
                         * fx_uv(vec2(extLensRefraction * 0.12));
        vec3 q_refracted = cx_straight(uv - q_refract).rgb * 1.15;
        col = mix(col, q_refracted, q_drop_mask * 0.85);
        col += vec3(0.35) * pow(q_drop_mask, 3.0);
    }
    return fx_out(vec4(col, q_a));
}
