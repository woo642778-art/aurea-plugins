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


// ---- rx common helpers (own maths) ----
vec2 rx_edge_uv(vec2 q_uv, float q_mode) {
    if (q_mode > 0.5 && q_mode < 1.5) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_mode > 1.5 && q_mode < 2.5) {
        vec2 q_m = mod(q_uv, 2.0);
        return mix(q_m, 2.0 - q_m, step(1.0, q_m));
    }
    if (q_mode > 2.5) return fract(q_uv);
    return q_uv;
}
vec4 rx_src_e(vec2 q_uv, float q_mode) {
    return textureLod(aurea_source, rx_edge_uv(q_uv, q_mode), 0.0);
}
float rx_chan_of(vec4 q_c, float q_ch) {
    vec4 q_s = fx_straight(q_c);
    if (q_ch < 0.5) return q_c.a;
    if (q_ch < 1.5) return q_s.r;
    if (q_ch < 2.5) return q_s.g;
    if (q_ch < 3.5) return q_s.b;
    return fx_luma(q_s.rgb);
}
vec3 rx_yuv(vec3 q_c) {
    float q_y = fx_luma(q_c);
    return vec3(q_y, (q_c.b - q_y) * 0.5389, (q_c.r - q_y) * 0.6350);
}
vec3 rx_unyuv(vec3 q_c) {
    float q_r = q_c.x + q_c.z / 0.6350;
    float q_b = q_c.x + q_c.y / 0.5389;
    float q_g = (q_c.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152;
    return vec3(q_r, q_g, q_b);
}
float rx_region_mask(vec2 q_uv) {
    if (regionEnable < 0.5) return 1.0;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_half = vec2(regionSize / 200.0 * q_asp, regionSize / 200.0);
    vec2 q_d = abs(q_uv - regionCenter) - q_half;
    float q_soft = max(regionSoft, 0.5) / max(aurea.region.w, 1.0);
    float q_m = 1.0 - smoothstep(-q_soft, q_soft, max(q_d.x, q_d.y));
    return regionInvert > 0.5 ? 1.0 - q_m : q_m;
}
vec4 rx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (glowAmt > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, glowRadius, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, brightness * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + contrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                            vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (grainAmt / 100.0) * 0.35 * q_col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) *
            vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (vignetteAmt / 100.0) *
            smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (opacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, blendMode);
    return mix(q_orig, q_comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
vec4 rx_tail(vec4 q_col, vec2 q_uv, vec4 q_orig, vec4 q_diff) {
    vec4 q_c = q_col;
    q_c.rgb *= vec3(chanR, chanG, chanB) / 100.0;
    float q_af = chanA / 100.0;
    q_c = vec4(q_c.rgb * q_af, clamp(q_c.a * q_af, 0.0, 1.0));
    q_c = mix(q_orig, q_c, rx_region_mask(q_uv));
    if (viewMode > 0.5 && viewMode < 1.5) return q_orig;
    if (viewMode > 1.5 && viewMode < 2.5)
        return vec4(abs(q_diff.rgb) * viewGain, 1.0);
    if (viewMode > 2.5 && viewMode < 3.5)
        return vec4(vec3(q_c.a), 1.0);
    if (viewMode > 3.5) return vec4(vec3(fx_luma(q_c.rgb)), 1.0);
    return rx_finish(q_c, q_uv, q_orig);
}

float rx_prep_luma(vec4 q_c) {
    vec3 q_s = fx_straight(q_c).rgb;
    float q_l = fx_luma(q_s);
    if (imagePrep > 0.5 && imagePrep < 1.5)       // Contrast/Edge Enhance
        q_l = clamp((q_l - 0.18) * (1.0 + prepContrast / 100.0) + 0.18,
                    0.0, 2.0);
    if (imagePrep > 1.5)                          // Smoothed / Gamma
        q_l = pow(max(q_l, 0.0), 1.0 / max(prepGamma, 0.05));
    return q_l;
}
vec3 rx_lk_flow(vec2 q_uv, sampler2D q_other, float q_sign) {
    float q_step = clamp(vectorDetail, 1.0, 24.0);
    float q_sxx = 0.0; float q_sxy = 0.0; float q_syy = 0.0;
    float q_sxt = 0.0; float q_syt = 0.0;
    for (int q_j = -1; q_j <= 1; ++q_j) {
        for (int q_i = -1; q_i <= 1; ++q_i) {
            vec2 q_c = q_uv + fx_uv(vec2(float(q_i), float(q_j)) * q_step);
            vec2 q_e = rx_edge_uv(q_c, edgeMode);
            float q_l0 = rx_prep_luma(textureLod(aurea_source, q_e, 0.0));
            float q_lo = rx_prep_luma(textureLod(q_other, q_e, 0.0));
            float q_lx1 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c + fx_uv(vec2(1.0, 0.0)), edgeMode), 0.0));
            float q_lx0 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c - fx_uv(vec2(1.0, 0.0)), edgeMode), 0.0));
            float q_ly1 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c + fx_uv(vec2(0.0, 1.0)), edgeMode), 0.0));
            float q_ly0 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c - fx_uv(vec2(0.0, 1.0)), edgeMode), 0.0));
            float q_gx = (q_lx1 - q_lx0) * 0.5;
            float q_gy = (q_ly1 - q_ly0) * 0.5;
            float q_gt = (q_l0 - q_lo) * q_sign;
            float q_w = (q_i == 0 && q_j == 0) ? 2.0 : 1.0;
            q_sxx += q_w * q_gx * q_gx; q_sxy += q_w * q_gx * q_gy;
            q_syy += q_w * q_gy * q_gy;
            q_sxt += q_w * q_gx * q_gt; q_syt += q_w * q_gy * q_gt;
        }
    }
    float q_reg = 0.002 + 0.02 * (1.0 - clamp(motionSensitivity, 0.0, 200.0)
                                   / 200.0);
    float q_a = q_sxx + q_reg; float q_d = q_syy + q_reg;
    float q_det = q_a * q_d - q_sxy * q_sxy;
    vec2 q_flow = vec2(0.0);
    if (abs(q_det) > 1e-7) {
        q_flow = vec2((-q_sxt * q_d + q_syt * q_sxy) / q_det,
                      (-q_syt * q_a + q_sxt * q_sxy) / q_det);
    }
    float q_max = maxDisplace * clamp(motionSensitivity / 70.0, 0.05, 3.0);
    float q_len = length(q_flow);
    if (q_len > q_max) q_flow *= q_max / q_len;
    float q_conf = clamp((q_sxx + q_syy) * 60.0, 0.0, 1.0) *
                   clamp(1.0 - q_len / max(q_max * 1.5, 1.0), 0.0, 1.0);
    return vec3(q_flow, q_conf);
}
vec2 rx_decode_flow(vec4 q_c) {
    return (q_c.rg - 0.5) * 2.0 * maxDisplace;
}
vec4 rx_encode_flow(vec3 q_f) {
    return vec4(q_f.xy / (2.0 * max(maxDisplace, 1.0)) + 0.5,
                q_f.z, fx_luma(fx_straight(fx_src(vec2(0.5))).rgb));
}

// B2: hierarchical block-matching flow (diamond search, 5-tap patch SAD on
// prep luma) combined with the Lucas-Kanade estimate above. Block search
// captures large displacement LK cannot; LK gives sub-pixel smoothness.
// flow = displacement of current content vs the other frame; the matching
// point in the other frame is uv - sign*flow (history sign=+1, next=-1).
float rx_patch_cost(vec2 q_uv, sampler2D q_other, float q_sign, vec2 q_flow) {
    float q_d = clamp(vectorDetail, 1.0, 24.0) * 1.5;
    float q_cost = 0.0;
    for (int q_k = 0; q_k < 5; ++q_k) {
        vec2 q_off = vec2(0.0);
        if (q_k == 1) q_off = vec2(q_d, 0.0);
        if (q_k == 2) q_off = vec2(-q_d, 0.0);
        if (q_k == 3) q_off = vec2(0.0, q_d);
        if (q_k == 4) q_off = vec2(0.0, -q_d);
        float q_a = rx_prep_luma(textureLod(aurea_source,
            rx_edge_uv(q_uv + fx_uv(q_off), edgeMode), 0.0));
        float q_b = rx_prep_luma(textureLod(q_other,
            rx_edge_uv(q_uv + fx_uv(q_off - q_sign * q_flow), edgeMode), 0.0));
        q_cost += abs(q_a - q_b);
    }
    // mild preference for smaller vectors (aperture / flat-area stability)
    q_cost += length(q_flow) / max(maxDisplace, 1.0) * 0.012
            * (1.0 - clamp(motionSensitivity, 0.0, 200.0) / 260.0);
    return q_cost;
}
vec3 rx_block_flow(vec2 q_uv, sampler2D q_other, float q_sign) {
    vec2 q_best = vec2(0.0);
    float q_best_cost = rx_patch_cost(q_uv, q_other, q_sign, q_best);
    float q_zero_cost = q_best_cost;
    float q_step = maxDisplace * 0.5;
    for (int q_level = 0; q_level < 6; ++q_level) {
        for (int q_i = 0; q_i < 8; ++q_i) {
            if (q_i >= 4 && q_level > 0) continue;
                float q_ang = float(q_i - (q_i / 4) * 4) * AUREA_PI * 0.5 + (q_i >= 4 ? AUREA_PI * 0.25 : 0.0);
            vec2 q_cand = q_best + vec2(cos(q_ang), sin(q_ang)) * q_step;
            if (length(q_cand) > maxDisplace * 1.05) continue;
            float q_c = rx_patch_cost(q_uv, q_other, q_sign, q_cand);
            if (q_c < q_best_cost) { q_best_cost = q_c; q_best = q_cand; }
        }
        q_step *= 0.5;
    }
    // confidence: absolute match quality + improvement over zero motion
    float q_conf = 1.0 / (1.0 + q_best_cost * 7.0);
    q_conf *= clamp(0.35 + (q_zero_cost - q_best_cost) * 3.0, 0.15, 1.0);
    if (length(q_best) < 0.75 && q_zero_cost < 0.06) q_best = vec2(0.0);
    return vec3(q_best, clamp(q_conf, 0.0, 1.0));
}
vec3 rx_hybrid_flow(vec2 q_uv, sampler2D q_other, float q_sign) {
    vec3 q_lk = rx_lk_flow(q_uv, q_other, q_sign);
    vec3 q_blk = rx_block_flow(q_uv, q_other, q_sign);
    float q_lk_cost = rx_patch_cost(q_uv, q_other, q_sign, q_lk.xy);
    float q_blk_cost = rx_patch_cost(q_uv, q_other, q_sign, q_blk.xy);
    // LK wins ties (smoother); block wins when clearly better (large motion)
    float q_w = smoothstep(0.85, 1.35,
        q_lk_cost / max(q_blk_cost, 0.0001));
    vec2 q_flow = mix(q_lk.xy, q_blk.xy, q_w);
    float q_conf = max(mix(q_lk.z, q_blk.z, q_w),
                       1.0 / (1.0 + min(q_lk_cost, q_blk_cost) * 7.0) * 0.9);
    return vec3(q_flow, clamp(q_conf, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    vec3 f;
    if (nextLayer_connected) {
        // flow current -> next: LK with next as "other", sign flips
        f = rx_hybrid_flow(uv, nextLayer, -1.0);
    } else if (altMotionLayer_connected) {
        f = rx_hybrid_flow(uv, altMotionLayer, 1.0);
    } else {
        f = rx_hybrid_flow(uv, aurea_history, 1.0);
    }
    if (motionVectors > 1.5) f = vec3(0.0, 0.0, 0.0);
    if (motionVectors > 0.5 && motionVectors < 1.5) f.xy *= 0.8;
    vec4 enc = rx_encode_flow(f);
    enc.a = rx_prep_luma(fx_src(uv));
    return enc;
}
