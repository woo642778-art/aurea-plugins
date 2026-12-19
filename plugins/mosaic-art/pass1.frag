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
    int q_shape = int(floor(tileShape + 0.5));
    vec2 q_p = q_px;
    if (q_shape == 2) q_p = fx_rot(q_px, 0.7853981);
    vec2 q_id; vec2 q_local; float q_edge;
    if (q_shape == 4) {
        vec2 q_vid; float q_vedge;
        fx_voronoi(q_px / max(tileSize, 1.0) + seed * 0.29, q_vid, q_vedge);
        q_id = q_vid;
        q_local = vec2(0.0);
        q_edge = q_vedge * tileSize;
    } else {
        vec2 q_pp = q_p;
        if (q_shape == 1) {
            float q_row = floor(q_pp.y / (tileSize * 0.866));
            q_pp.x += mod(q_row, 2.0) * tileSize * 0.5;
            q_pp.y = q_pp.y / 0.866;
        }
        q_id = floor(q_pp / max(tileSize, 1.0));
        q_local = (fract(q_pp / max(tileSize, 1.0)) - 0.5) * tileSize;
        if (q_shape == 3) {
            q_edge = tileSize * 0.5 - length(q_local);
        } else {
            float q_r = tileRoundness * 0.01 * tileSize * 0.5;
            vec2 q_d = abs(q_local) - (tileSize * 0.5 - q_r);
            q_edge = q_r - length(max(q_d, vec2(0.0))) - min(max(q_d.x, q_d.y), 0.0);
        }
    }
    vec2 q_h = fx_hash2(q_id + seed * 3.17);
    vec2 q_center = (q_id + 0.5) * tileSize;
    if (q_shape == 2) q_center = fx_rot(q_center, -0.7853981);
    if (q_shape == 1) q_center = vec2(q_center.x - mod(q_id.y, 2.0) * tileSize * 0.5,
                                       q_center.y * 0.866);
    if (q_shape == 4) q_center = (q_id + fx_hash2(q_id + seed * 0.29)) * tileSize;
    vec2 q_samp = q_center + fx_rot(q_px - q_center,
                      (q_h.y - 0.5) * rotationJitter * 0.02) * sampleSpread * 0.01;
    vec4 q_tile = fx_src(fx_uv(q_samp));
    vec4 q_st = fx_straight(q_tile);
    vec3 q_rgb = q_st.rgb * (1.0 + (q_h.x - 0.5) * colorJitter * 0.01);
    q_rgb = fx_hsv2rgb(fx_rgb2hsv(max(q_rgb, vec3(0.0)))
                       + vec3((q_h.y - 0.5) * hueJitter * 0.003, 0.0, 0.0));
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, gradeSaturation * 0.01);
    q_rgb = (q_rgb - 0.18) * gradeContrast * 0.01 + 0.18;
    vec2 q_ld = fx_dir(lightAngle);
    float q_bev = clamp(dot(normalize(q_local + vec2(0.001)), q_ld), -1.0, 1.0)
                * smoothstep(tileSize * 0.5, groutWidth, q_edge);
    q_rgb *= 1.0 + q_bev * bevel * 0.004;
    q_rgb += pow(max(q_bev, 0.0), 3.0) * specularAmount * 0.004;
    vec2 q_sd = fx_dir(shadowAngle);
    float q_shadow = smoothstep(tileSize * 0.5, groutWidth, q_edge)
                   * clamp(dot(normalize(q_local + vec2(0.001)), q_sd), 0.0, 1.0);
    q_rgb *= 1.0 - q_shadow * tileShadow * 0.005;
    int q_pm = int(floor(paletteMode + 0.5));
    if (q_pm == 1) q_rgb *= vec3(1.12, 1.0, 0.82);
    else if (q_pm == 2) q_rgb *= vec3(0.82, 0.98, 1.14);
    else if (q_pm == 3) q_rgb = vec3(fx_luma(q_rgb));
    else if (q_pm == 4) q_rgb = mix(fx_lin(paletteColor1.rgb),
                                     fx_lin(paletteColor2.rgb),
                                     clamp(fx_luma(q_rgb) * 1.5, 0.0, 1.0));
    q_rgb *= 1.0 + shimmerAmount * 0.004
           * sin(aurea.time.x * shimmerSpeed * 0.06 + q_h.x * 6.2831);
    float q_grout = smoothstep(groutWidth * 0.5 + 1.0, groutWidth * 0.5 - 1.0, q_edge)
                  * groutOpacity * 0.01;
    float q_missing = step(q_h.x * 100.0, missingTiles);
    q_grout = max(q_grout, q_missing);
    vec3 q_grout_rgb = fx_lin(groutColor.rgb)
        * (0.75 + 0.5 * fx_noise(q_px * 0.35 + seed) * groutTexture * 0.01
           + (1.0 - groutTexture * 0.01) * 0.25);
    vec3 q_out = mix(max(q_rgb, vec3(0.0)), q_grout_rgb, q_grout);
    vec4 q_src = fx_src(uv);
    float q_a = respectAlpha > 0.5 ? max(q_st.a, q_src.a * q_grout) : fx_inlayer(uv);
    vec4 q_res = fx_out(vec4(q_out, q_a));
    return q_res;
}
