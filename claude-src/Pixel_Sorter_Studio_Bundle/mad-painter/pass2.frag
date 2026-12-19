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

// ---- own finishing helpers (neutral at defaults) ----
vec3 ps_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 ps_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float ps_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 2.0;
    if (q_i == 4) return 4.0;
    if (q_i == 5) return 5.0;
    if (q_i == 6) return 8.0;
    if (q_i == 7) return 7.0;
    return 0.0;
}
vec4 ps_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = ps_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = ps_sat(q_rgb, q_vib);
    q_rgb = ps_hue(q_rgb, finHue);
    q_rgb *= vec3(1.0 + finTemperature / 250.0, 1.0, 1.0 - finTemperature / 250.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25)) + float(grainSeed) * 13.7;
        float q_g = fx_hash(q_gp) - 0.5;
        q_rgb += q_g * (grainAmount / 100.0) * 0.35 * q_c.a;
    }
    if (abs(vignetteAmount) > 0.01) {
        vec2 q_d = q_uv - vec2(0.5);
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.25 + vignetteSoftness / 100.0, length(q_d));
        q_rgb *= 1.0 - (vignetteAmount / 100.0) * q_v * 0.85;
    }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), q_c.a));
    float q_mix = clamp(masterMix / 100.0, 0.0, 1.0);
    if (q_mix >= 0.999 && blendOriginal < 0.5) return q_out;
    vec4 q_orig = fx_src(q_uv);
    vec4 q_blended = fx_composite(q_out, q_orig, ps_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float ps_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    if (q_m == 0) return q_s.r;
    if (q_m == 1) return q_s.g;
    if (q_m == 2) return q_s.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_s.rgb);
    vec3 q_h = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    if (q_m == 5) return q_h.x;
    if (q_m == 6) return q_h.y;
    return q_h.z;
}
// Sort/trigger key: 0 Luminosity 1 Red 2 Green 3 Blue 4 Minimum 5 Maximum
// 6 Saturation 7 Hue 8 Lightness 9 Alpha. Worked in sRGB-ish space so
// thresholds behave like the originals' 0..1 controls.
float ps_key(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    vec3 q_rgb = fx_srgb(q_s.rgb);
    if (q_m == 1) return q_rgb.r;
    if (q_m == 2) return q_rgb.g;
    if (q_m == 3) return q_rgb.b;
    if (q_m == 4) return min(q_rgb.r, min(q_rgb.g, q_rgb.b));
    if (q_m == 5) return max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    vec3 q_h = fx_rgb2hsv(q_rgb);
    if (q_m == 6) return q_h.y;
    if (q_m == 7) return q_h.x;
    if (q_m == 8) return 0.5 * (max(q_rgb.r, max(q_rgb.g, q_rgb.b)) +
                                min(q_rgb.r, min(q_rgb.g, q_rgb.b)));
    if (q_m == 9) return q_c.a;
    return dot(q_rgb, vec3(0.2126, 0.7152, 0.0722));
}
// One stroke layer: jittered grid cells, elongated tapered strokes oriented
// by the structure of the blurred image, colour sampled at the stroke centre.
vec4 mp_layer(vec2 q_uv, vec2 q_px, float q_cell, float q_seed,
              float q_cover, out float q_height) {
    vec2 q_id = floor(q_px / q_cell);
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    q_height = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_cid = q_id + vec2(float(q_x), float(q_y));
            vec2 q_rnd = fx_hash2(q_cid + q_seed);
            vec2 q_center = (q_cid + 0.5 + (q_rnd - 0.5) * 0.85) * q_cell;
            vec2 q_cuv = fx_uv(q_center);
            // Flow direction at the stroke centre (contour of blurred image).
            float q_e = max(q_cell * 0.35, 1.5);
            float q_gx = fx_luma(fx_straight(textureLod(fxa, q_cuv + fx_uv(vec2(q_e, 0.0)), 0.0)).rgb)
                       - fx_luma(fx_straight(textureLod(fxa, q_cuv - fx_uv(vec2(q_e, 0.0)), 0.0)).rgb);
            float q_gy = fx_luma(fx_straight(textureLod(fxa, q_cuv + fx_uv(vec2(0.0, q_e)), 0.0)).rgb)
                       - fx_luma(fx_straight(textureLod(fxa, q_cuv - fx_uv(vec2(0.0, q_e)), 0.0)).rgb);
            vec2 q_flow = length(vec2(q_gx, q_gy)) > 1e-4
                ? normalize(vec2(-q_gy, q_gx)) : vec2(1.0, 0.0);
            q_flow = fx_rot(q_flow, angleOffset +
                            (q_rnd.x - 0.5) * randomize / 100.0 * 1.1);
            q_flow = mix(vec2(cos(angleOffset), sin(angleOffset)), q_flow,
                         followEdges / 100.0);
            q_flow = normalize(q_flow + vec2(1e-5));
            vec2 q_perp = vec2(-q_flow.y, q_flow.x);
            vec2 q_d = q_px - q_center;
            float q_along = dot(q_d, q_flow);
            float q_across = dot(q_d, q_perp);
            q_across += curvature / 100.0 * q_along * q_along / max(q_cell * 3.0, 4.0) *
                        (q_rnd.y - 0.5) * 2.0;
            float q_len = q_cell * brushLength / 100.0 *
                          mix(1.0, 0.45 + q_rnd.y, randomize / 100.0);
            float q_wid = q_cell * 0.52 * thickness / 100.0;
            int q_bt = int(floor(brushType + 0.5));
            if (q_bt == 2) q_wid *= 0.72;
            if (q_bt == 5) { q_wid *= 1.25; q_len *= 0.8; }
            float q_u = q_along / max(q_len, 1.0);
            float q_v = q_across / max(q_wid, 0.5);
            float q_shape = 1.0 - (q_u * q_u * mix(0.4, 1.6, taper / 100.0) + q_v * q_v);
            if (q_bt == 1 || q_bt == 6) q_shape = 1.0 - (q_u * q_u + q_v * q_v) * 1.15;
            if (q_bt == 5) q_shape = 1.0 - max(abs(q_u) * 1.5, abs(q_v));
            float q_soft = mix(0.03, 0.45, edgeSoftness / 100.0);
            float q_alpha = smoothstep(0.0, q_soft, q_shape);
            if (q_alpha < 0.003) continue;
            // Bristles + dry brush breakup.
            float q_br = 0.5 + 0.5 * sin(q_v * bristleDensity * 3.14159 +
                                         q_rnd.x * 20.0);
            float q_dry_amt = dryBrush / 100.0 + (q_bt == 3 || q_bt == 6 ? 0.35 : 0.0);
            float q_dry = fx_noise(q_px / 3.1 + q_cid * 7.3);
            q_alpha *= 1.0 - bristles / 100.0 * 0.45 * q_br *
                             (q_bt == 4 ? 1.6 : 1.0);
            q_alpha *= smoothstep(q_dry_amt * 0.75, q_dry_amt * 0.75 + 0.35, q_dry + 0.25);
            q_alpha *= q_cover * strokeOpacity / 100.0;
            // Colour: centre sample, Paint Thickness mixes neighbours,
            // Spill lets it bleed across the edge.
            vec2 q_suv = q_cuv + fx_uv(q_perp * spill / 100.0 * q_cell * 0.4 *
                                       (q_rnd.x - 0.5));
            vec3 q_col = fx_straight(fx_src(q_suv)).rgb;
            vec3 q_neigh = fx_straight(textureLod(fxa, q_suv, 0.0)).rgb;
            q_col = mix(q_col, q_neigh, paintThickness / 100.0 * 0.75);
            if (simplify > 0.5) {
                float q_steps = max(simplify, 2.0);
                q_col = floor(q_col * q_steps + 0.5) / q_steps;
            }
            // Per-stroke colour jitter.
            vec3 q_hsv = fx_rgb2hsv(max(q_col, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + (q_rnd.x - 0.5) * hueJitter / 180.0 *
                            colourJitter / 50.0);
            q_hsv.y = clamp(q_hsv.y * (1.0 + (q_rnd.y - 0.5) * satJitter / 50.0 *
                                       colourJitter / 50.0), 0.0, 1.0);
            q_hsv.z = clamp(q_hsv.z * (1.0 + (fx_hash(q_cid + q_seed + 9.1) - 0.5) *
                                       valueJitter / 50.0 * colourJitter / 50.0), 0.0, 1.0);
            q_col = fx_hsv2rgb(q_hsv);
            // Impasto height: paint piles toward the stroke end.
            float q_h = q_alpha * (0.45 + 0.55 * smoothstep(-0.6, 0.8, q_u)) *
                        impasto / 100.0;
            q_acc += vec4(q_col * q_alpha, q_alpha);
            q_wsum += q_alpha;
            q_height = max(q_height, q_h);
        }
    }
    if (q_wsum < 1e-4) return vec4(0.0);
    return vec4(q_acc.rgb / q_wsum, clamp(q_wsum, 0.0, 1.0));
}
vec4 v3_core(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    float q_boil = boilFps > 0.01 ? floor(aurea.time.x * boilFps) : 0.0;
    float q_seed = float(seed) * 13.73 + q_boil * 5.1;
    // Local detail / contour energy decides which stroke sizes show.
    float q_detail = clamp(abs(fx_luma(fx_straight(q_src).rgb) -
                           fx_luma(fx_straight(textureLod(fxa, uv, 0.0)).rgb)) * 4.0,
                           0.0, 1.0);
    float q_e = 2.0;
    float q_gx = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(q_e, 0.0)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(q_e, 0.0)), 0.0)).rgb);
    float q_gy = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(0.0, q_e)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(0.0, q_e)), 0.0)).rgb);
    float q_contour = clamp(length(vec2(q_gx, q_gy)) * 3.4, 0.0, 1.0);
    float q_amt = paintAmount / 100.0;
    float q_h1; float q_h2; float q_h3;
    vec4 q_fill = mp_layer(uv, q_px, sizeFills, q_seed, q_amt, q_h1);
    float q_cov2 = q_amt * smoothstep(contourThreshold / 100.0 * 0.6,
                                      contourThreshold / 100.0 + 0.35, q_contour + 0.28);
    vec4 q_cont = mp_layer(uv, q_px, sizeContours, q_seed + 41.2, q_cov2, q_h2);
    float q_cov3 = q_amt * smoothstep(detailThreshold / 100.0 * 0.6,
                                      detailThreshold / 100.0 + 0.35, q_detail + 0.22);
    vec4 q_det = mp_layer(uv, q_px, sizeDetails, q_seed + 83.9, q_cov3, q_h3);
    // Canvas weave.
    vec2 q_weave = sin(q_px / max(canvasScale, 0.4) * 3.14159);
    float q_canvas_n = 1.0 + (q_weave.x * q_weave.y) * canvasTexture / 100.0 * 0.14;
    int q_bg = int(floor(background + 0.5));
    vec3 q_rgb = canvasColor.rgb * q_canvas_n;
    float q_a = 1.0;
    if (q_bg == 0) { q_rgb = fx_straight(q_src).rgb; q_a = q_src.a; }
    if (q_bg == 2) { q_rgb = vec3(0.0); q_a = 1.0; }
    if (q_bg == 3) { q_rgb = vec3(0.0); q_a = 0.0; }
    q_rgb = mix(q_rgb, q_fill.rgb, q_fill.a);
    q_rgb = mix(q_rgb, q_cont.rgb, q_cont.a);
    q_rgb = mix(q_rgb, q_det.rgb, q_det.a);
    q_a = clamp(q_a + max(q_fill.a, max(q_cont.a, q_det.a)) * (1.0 - q_a), 0.0, 1.0);
    // Paint over frames: earlier paint smears into this frame (history).
    if (paintFrames > 1.01) {
        vec4 q_hist = fx_straight(textureLod(aurea_history, uv, 0.0));
        float q_smear = clamp((paintFrames - 1.0) / 14.0, 0.0, 0.72);
        q_rgb = mix(q_rgb, q_hist.rgb, q_smear * q_hist.a);
    }
    // Impasto lighting from accumulated paint height.
    if (lightEnabled > 0.5) {
        float q_height = max(q_h1, max(q_h2, q_h3));
        vec2 q_ldir = normalize(lightPosition - uv + vec2(1e-4));
        float q_shade = q_height * normalDepth / 100.0;
        q_rgb *= 1.0 + q_shade * (lightSpread / 100.0 * 0.5 - 0.12);
        float q_spec = pow(clamp(q_height, 0.0, 1.0), 3.0) *
                       lightSpecular / 100.0 * gloss / 100.0;
        q_rgb += vec3(q_spec * 0.55) * (0.5 + 0.5 * q_ldir.x);
    }
    q_rgb *= q_canvas_n * 0.35 + 0.65;
    if (keepAlpha > 0.5 && q_bg != 3) q_a = max(q_a, q_src.a);
    return ps_finish(fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0))), uv);
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
    float q_l0 = v3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
    q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
    q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
    if (v3SoftClip > 0.001) {
        float q_k = 1.0 - v3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    // detail from source high-pass
    if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
        float q_c0 = v3_lum(q_src);
        float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
        q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
    }
    // glow / halation (screen-space, thresholded result, radial falloff approx
    // via 8-tap ring at radius)
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - v3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
    }
    // grain / flicker / pulse / vignette
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
    }
    if (v3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
    }
    if (v3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * v3Pulse/200.0;
    }
    if (v3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
        q_c *= mix(1.0, q_v, v3VigAmt/100.0);
    }
    // alpha tools
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
        q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na + (1.0-q_na)*0.0 + q_a*0.0 + min(q_a,q_na)) : max(q_a, q_na);
        q_a = clamp(q_a, 0.0, 1.0);
    }
    if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
    // matte gating (mix result toward source outside matte)
    float q_mixk = v3Mix / 100.0;
    if (v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MochaOpacity, 0.0, 1.0);
    }
    // blend with source + opacity
    vec3 q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * v3Opacity/100.0;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}

vec4 aurea_main(vec2 uv){ return v3_post(v3_core(uv), uv); }
