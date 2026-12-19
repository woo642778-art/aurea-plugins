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

float gx_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
int gx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 12;
    if (q_i == 1) return 24;
    if (q_i == 2) return 40;
    return 56;
}
vec2 gx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
vec3 gx_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 gx_hue(vec3 q_c, float q_deg) {
    if (abs(q_deg) < 0.01) return q_c;
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_deg / 360.0);
    return fx_hsv2rgb(q_hsv);
}
vec3 gx_contrast(vec3 q_c, float q_amt) {
    // q_amt -1..1, filmic-ish S around 0.18 linear pivot
    float q_k = 1.0 + q_amt * 1.6;
    vec3 q_x = max(q_c, vec3(0.0)) / 0.18;
    vec3 q_y = pow(q_x, vec3(q_k));
    return q_y * 0.18 / (1.0 + abs(q_amt) * 0.35 * max(q_y - 1.0, vec3(0.0)));
}
float gx_softknee(float q_x, float q_thresh, float q_soft) {
    return smoothstep(q_thresh, q_thresh + max(q_soft, 0.001), q_x);
}
vec4 gx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    q_c *= exp2(finishExposure);
    q_c = gx_contrast(q_c, finishContrast * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(finishGamma, 0.05)));
    q_c *= vec3(1.0 + finishTemp * 0.0018, 1.0, 1.0 - finishTemp * 0.0018);
    q_c = gx_sat(q_c, finishSaturation * 0.01);
    q_c = gx_hue(q_c, finishHue);
    if (finishGlow > 0.1) {
        vec4 q_blur = fx_straight(fx_blur_src(q_uv, 26.0, 20));
        vec3 q_bright = q_blur.rgb * gx_softknee(fx_luma(q_blur.rgb), 0.25, 0.6);
        q_c += q_bright * finishGlow * 0.01;
        q_a = max(q_a, clamp(q_blur.a * finishGlow * 0.004, 0.0, 1.0));
    }
    if (finishGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(q_uv)) + finishSeed * 17.31
                            + floor(aurea.time.y) * 0.37) - 0.5;
        float q_l = fx_luma(q_c);
        q_c = max(q_c + q_g * finishGrain * 0.004 * (1.2 - clamp(q_l, 0.0, 1.0)), vec3(0.0));
    }
    if (finishVignette > 0.1) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_v = smoothstep(0.95, 0.35, length(q_d) * 1.35);
        q_c *= mix(1.0, q_v, finishVignette * 0.01);
    }
    if (finishFade > 0.1) {
        float q_f = finishFade * 0.01;
        q_c = q_c * (1.0 - q_f * 0.55) + vec3(0.09) * q_f;
    }
    vec4 q_out = vec4(q_c, q_a);
    float q_m = clamp(mixAmount * 0.01, 0.0, 1.0);
    return mix(q_orig, q_out, q_m);
}

float ps_key(vec3 q_c) {
    int q_m = int(floor(sortBy + 0.5));
    if (q_m == 1) return fx_rgb2hsv(max(q_c, vec3(0.0))).x;
    if (q_m == 2) return fx_rgb2hsv(max(q_c, vec3(0.0))).y;
    if (q_m == 3) return clamp(q_c.r, 0.0, 1.0);
    if (q_m == 4) return clamp(q_c.g, 0.0, 1.0);
    if (q_m == 5) return clamp(q_c.b, 0.0, 1.0);
    if (q_m == 6) return clamp(max(max(q_c.r, q_c.g), q_c.b), 0.0, 1.0);
    return clamp(fx_luma(q_c) * 1.5, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_dir = fx_dir(sortAngle);
    float q_flow = animateSort > 0.5 ? sin(aurea.time.x * animSpeed * 6.2831853)
                 * flowAmt * 0.6 : flowAmt * 0.2;
    vec2 q_px = fx_px(uv);
    float q_breakId = floor(dot(q_px, vec2(-q_dir.y, q_dir.x))
                      / max(breakSize, 1.0));
    float q_break = step(1.0 - spanBreaks * 0.008,
                    fx_hash(vec2(q_breakId + seedVal,
                    floor(dot(q_px, q_dir) / max(breakSize * 2.0, 1.0)))));
    float q_span = maxSpan * (1.0 - q_break * 0.72);
    int q_taps = 24;
    vec3 q_cols[24];
    float q_keys[24];
    float q_alphas[24];
    float q_centerKey = ps_key(q_orig.rgb);
    int q_sm = int(floor(spanMode + 0.5));
    float q_lo = lowerThresh * 0.01;
    float q_hi = upperThresh * 0.01;
    if (q_sm == 1) { q_lo = max(q_lo, 0.45); q_hi = 1.0; }
    if (q_sm == 2) { q_lo = 0.0; q_hi = min(q_hi, 0.55); }
    if (q_sm == 3) { q_lo = 0.0; q_hi = 1.0; }
    float q_bandC = (q_lo + q_hi) * 0.5;
    float q_bandW = max((q_hi - q_lo) * 0.5 * bandWidth * 0.01, 0.01);
    q_lo = q_bandC - q_bandW; q_hi = q_bandC + q_bandW;
    float q_soft = max(thresholdSoft * 0.004, 0.005);
    float q_mask = smoothstep(q_lo - q_soft, q_lo + q_soft, q_centerKey)
                 * smoothstep(q_hi + q_soft, q_hi - q_soft, q_centerKey);
    if (invertThresh > 0.5) q_mask = 1.0 - q_mask;
    float q_edge = length(vec2(
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(2.0, 0.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(2.0, 0.0)))).rgb),
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, 2.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(0.0, 2.0)))).rgb)));
    q_mask *= 1.0 - clamp(q_edge * 3.0, 0.0, 1.0) * edgeProtect * 0.008;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) / 23.0 - 0.5) * q_span
                  + offsetAmt + q_flow;
        vec2 q_suv = uv + fx_uv(q_dir * q_t);
        vec4 q_s = fx_straight(fx_src(q_suv));
        q_cols[q_i] = q_s.rgb;
        q_alphas[q_i] = q_s.a;
        float q_k = ps_key(q_s.rgb);
        float q_in = smoothstep(q_lo - q_soft, q_lo + q_soft, q_k)
                   * smoothstep(q_hi + q_soft, q_hi - q_soft, q_k);
        if (invertThresh > 0.5) q_in = 1.0 - q_in;
        if (q_sm == 3) q_in = 1.0;
        q_keys[q_i] = mix(reverseOrder > 0.5 ? 2.0 : -1.0, q_k, q_in);
    }
    for (int q_i = 0; q_i < 24; ++q_i) {
        for (int q_j = q_i + 1; q_j < 24; ++q_j) {
            bool q_swap = reverseOrder > 0.5 ? (q_keys[q_j] > q_keys[q_i])
                                       : (q_keys[q_j] < q_keys[q_i]);
            if (q_swap) {
                float q_tk = q_keys[q_i]; q_keys[q_i] = q_keys[q_j]; q_keys[q_j] = q_tk;
                vec3 q_tc = q_cols[q_i]; q_cols[q_i] = q_cols[q_j]; q_cols[q_j] = q_tc;
                float q_ta = q_alphas[q_i]; q_alphas[q_i] = q_alphas[q_j]; q_alphas[q_j] = q_ta;
            }
        }
    }
    float q_pos = clamp((q_centerKey - q_lo) / max(q_hi - q_lo, 0.01), 0.0, 1.0);
    if (reverseOrder > 0.5) q_pos = 1.0 - q_pos;
    float q_idxF = q_pos * 23.0;
    int q_idx = int(floor(q_idxF));
    int q_idx2 = min(q_idx + 1, 23);
    vec3 q_sorted = mix(q_cols[q_idx], q_cols[q_idx2], fract(q_idxF));
    float q_sortedA = mix(q_alphas[q_idx], q_alphas[q_idx2], fract(q_idxF));
    vec4 q_blur = fx_straight(fx_blur_src(uv, 6.0, gx_taps(quality)));
    q_sorted = mix(q_sorted, q_blur.rgb, streakSmooth * 0.0035);
    q_sorted = mix(q_sorted, gx_sat(q_sorted, 1.5), chromaStretch * 0.004);
    float q_glitchRow = step(1.0 - glitchRows * 0.006,
        fx_hash(vec2(floor(q_px.y / 6.0), floor(aurea.time.y) + seedVal)));
    q_mask = max(q_mask, q_glitchRow * 0.8);
    q_mask = clamp(q_mask * (1.0 + maskFeather * 0.004), 0.0, 1.0);
    q_mask *= sortAmount * 0.01;
    q_mask = max(q_mask, dripAmt * 0.004 * q_mask);
    vec3 q_rgb = mix(q_orig.rgb, q_sorted, q_mask);
    q_rgb = mix(q_rgb, q_orig.rgb, mixOriginal * 0.01 * (1.0 - q_mask * 0.5));
    float q_levels = mix(64.0, 5.0, posterizeAmt * 0.01);
    q_rgb = mix(q_rgb, floor(q_rgb * q_levels + 0.5) / q_levels,
                posterizeAmt * 0.008);
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb = gx_hue(q_rgb, hueShift);
    if (streakGlow > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(uv, glowSize, 24));
        q_rgb += q_glow.rgb * streakGlow * 0.005 * q_mask;
    }
    q_rgb = max(q_rgb + (fx_hash(floor(q_px) + seedVal
              + floor(aurea.time.y) * 0.43) - 0.5) * noiseAmt * 0.005,
              vec3(0.0));
    float q_a = mix(q_orig.a, q_sortedA, q_mask * alphaSort * 0.01);
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.6, 0.0, 1.0);
    if (viewMode > 0.5) { q_rgb = vec3(q_mask, q_centerKey, q_break); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(q_rgb, q_a), amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
