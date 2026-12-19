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


float sm_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0; if (q_i == 2) return 3.0; if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0; if (q_i == 5) return 8.0; if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sm_sat(vec3 q_c, float q_a) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_a), vec3(0.0));
}
vec4 sm_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_pulse = 1.0 + pulseAmount * 0.01 * 0.25 *
        sin(aurea.time.x * 6.2831853 * 0.5);
    q_c *= gradeBrightness * 0.01 * q_pulse;
    q_c = max((q_c - 0.18) * (gradeContrast * 0.01) + 0.18, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = sm_sat(q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_h = fx_rgb2hsv(q_c);
        q_h.x = fract(q_h.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_h);
    }
    q_c.r *= 1.0 + gradeTemperature * 0.002;
    q_c.b *= 1.0 - gradeTemperature * 0.002;
    q_c.g *= 1.0 - gradeTint * 0.0015;
    q_c.r *= 1.0 + gradeTint * 0.0008;
    q_c.b *= 1.0 + gradeTint * 0.0008;
    float q_gl = smoothstep(glowThreshold * 0.01, 1.0, fx_luma(q_c));
    q_c += q_c * q_gl * highlightGlow * 0.01;
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + floor(aurea.time.x * 24.0) * 17.31) - 0.5;
        q_c += vec3(q_g) * grainAmount * 0.004;
    }
    float q_vd = length((q_uv - vec2(0.5)) * vec2(1.15, 1.0));
    float q_v = 1.0 - vignetteAmount * 0.01 *
        smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.01 + 0.45, q_vd);
    q_c *= q_v;
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_res.a, 0.0, 1.0));
    float q_mix = masterMix * 0.01;
    vec3 q_bl = fx_blend(max(q_orig.rgb, vec3(0.0)), q_out.rgb,
                         sm_blend_mode(masterBlendMode));
    q_out.rgb = mix(q_orig.rgb, mix(q_out.rgb, q_bl, step(0.5, masterBlendMode)
                        * q_orig.a), q_mix);
    q_out.a = mix(q_orig.a, q_out.a, q_mix);
    return fx_out(q_out);
}
float sm_chan(vec4 q_c, float q_mode) {
    int q_i = int(floor(q_mode + 0.5));
    if (q_i == 1) return q_c.r; if (q_i == 2) return q_c.g;
    if (q_i == 3) return q_c.b; if (q_i == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}

float vs_key(vec4 q_c) {
    int q_k = int(floor(sortKey + 0.5));
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    if (q_k == 1) return fx_rgb2hsv(q_rgb).x;
    if (q_k == 2) return fx_rgb2hsv(q_rgb).y;
    if (q_k == 3) return q_rgb.r;
    if (q_k == 4) return q_rgb.g;
    if (q_k == 5) return q_rgb.b;
    if (q_k == 6) return q_c.a;
    return fx_luma(q_rgb);
}
vec2 vs_edge(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cpx = fx_px(center);
    vec2 q_rel = q_px - q_cpx;
    float q_aspect_fix = aurea.region.z / max(aurea.region.w, 1.0);
    float q_rad = length(q_rel);
    float q_max_rad = max(length(aurea.region.zw) * 0.5, 1.0);
    float q_rad_n = q_rad / q_max_rad;
    vec2 q_radial = q_rel / max(q_rad, 1.0);
    float q_dir_sign = direction > 0.5 ? -1.0 : 1.0;
    vec2 q_tangent = vec2(-q_radial.y, q_radial.x) * q_dir_sign;
    float q_tw = twist * 0.01;
    vec2 q_sort_dir = normalize(q_tangent * q_tw +
        q_radial * (radialAmount * 0.01 + 0.02) + vec2(1e-5));
    float q_rot = (phase * 0.01 + aurea.time.x * animateSpeed * 0.06) *
        6.2831853 + q_rad_n * spiralTightness * 0.01 * 2.4 * q_dir_sign;
    q_sort_dir = fx_rot(q_sort_dir, q_rot * 0.22);
    float q_mask = 1.0;
    if (maskLayer_connected) {
        vec4 q_m = fx_straight(textureLod(maskLayer, uv, 0.0));
        q_mask = sm_chan(q_m, maskChannel);
        if (invertMask > 0.5) q_mask = 1.0 - q_mask;
    }
    float q_radial_mask =
        smoothstep(innerRadius * 0.01, innerRadius * 0.01 +
                   radiusFalloff * 0.01 * 0.4 + 0.001, q_rad_n) *
        (1.0 - smoothstep(outerRadius * 0.01 -
                   radiusFalloff * 0.01 * 0.4, outerRadius * 0.01 + 0.001,
                   q_rad_n));
    float q_gate = mix(1.0, clamp(q_mask, 0.0, 1.0), maskAmount * 0.01) *
                   q_radial_mask;
    float q_block = max(blockSize, 1.0);
    vec2 q_block_px = q_px;
    if (q_block > 1.5) {
        vec2 q_cell = vec2(q_block);
        int q_bs = int(floor(blockShape + 0.5));
        if (q_bs == 1) q_cell = vec2(q_block * 2.2, q_block * 0.6);
        else if (q_bs == 2) q_cell = vec2(q_block * 0.6, q_block * 2.2);
        else if (q_bs == 3) q_cell = vec2(q_block * 1.4);
        q_block_px = (floor(q_px / q_cell) + 0.5) * q_cell;
        if (q_bs == 3) {
            vec2 q_off = q_px - q_block_px;
            q_block_px += vec2(sign(q_off.x) * abs(q_off.y),
                               sign(q_off.y) * abs(q_off.x)) * 0.18;
        }
    }
    vec2 q_base_uv = fx_uv(q_block_px);
    int q_n = 12 + int(floor(quality + 0.5)) * 4;
    float q_span = sortSpan * (0.35 + 0.65 * q_gate);
    float q_noise = fx_hash(floor(q_px / max(q_block, 1.0)) + seed * 13.7);
    q_span *= 1.0 + (q_noise - 0.5) * noiseBreakup * 0.01 * 1.4;
    vec4 q_cols[24];
    float q_keys[24];
    float q_inrange[24];
    float q_lo = min(thresholdLow, thresholdHigh) * 0.01;
    float q_hi = max(thresholdLow, thresholdHigh) * 0.01;
    float q_soft = max(edgeSoftness * 0.01, 0.001);
    int q_center_idx = q_n / 2;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) - float(q_center_idx)) /
                    max(float(q_n - 1), 1.0);
        vec2 q_off_px = q_sort_dir * q_t * q_span +
            q_radial * centerPull * 0.01 * q_t * 60.0;
        vec2 q_suv = vs_edge(q_base_uv + fx_uv(q_off_px));
        vec4 q_s = fx_straight(fx_src(q_suv));
        q_cols[q_i] = q_s;
        float q_k = vs_key(q_s);
        if (maskLayer_connected && maskAmount > 0.5) {
            vec4 q_m = fx_straight(textureLod(maskLayer, q_suv, 0.0));
            q_k = mix(q_k, sm_chan(q_m, maskChannel), maskAmount * 0.01);
        }
        q_keys[q_i] = reverseSort > 0.5 ? 1.0 - q_k : q_k;
        q_inrange[q_i] = smoothstep(q_lo - q_soft, q_lo + q_soft, q_k) *
                         (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_k));
    }
    float q_center_key = q_keys[q_center_idx];
    float q_center_gate = q_inrange[q_center_idx];
    int q_rank = 0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        if (q_keys[q_i] < q_center_key ||
            (abs(q_keys[q_i] - q_center_key) < 1e-6 && q_i < q_center_idx))
            q_rank += 1;
    }
    vec4 q_sorted = q_orig;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        int q_r = 0;
        for (int q_j = 0; q_j < 24; ++q_j) {
            if (q_j >= q_n) break;
            if (q_keys[q_j] < q_keys[q_i] ||
                (abs(q_keys[q_j] - q_keys[q_i]) < 1e-6 && q_j < q_i))
                q_r += 1;
        }
        if (q_r == q_center_idx) q_sorted = q_cols[q_i];
    }
    float q_amt = sortAmount * 0.01 * q_gate *
        mix(0.25, 1.0, q_center_gate);
    vec4 q_res = mix(q_orig, q_sorted, clamp(q_amt, 0.0, 1.0));
    if (channelShift > 0.5) {
        vec2 q_sh = fx_uv(q_sort_dir * channelShift);
        q_res.r = mix(q_res.r,
            fx_straight(fx_src(vs_edge(uv + q_sh))).r, q_amt * 0.8);
        q_res.b = mix(q_res.b,
            fx_straight(fx_src(vs_edge(uv - q_sh))).b, q_amt * 0.8);
    }
    if (streakGlow > 0.5) {
        vec4 q_blur = fx_blur_src(uv, 18.0, 24);
        q_res.rgb += fx_straight(q_blur).rgb * streakGlow * 0.01 * q_amt *
                     smoothstep(0.45, 1.0, fx_luma(q_res.rgb));
    }
    if (preBlur > 0.5) {
        vec3 q_pb = fx_straight(fx_blur_src(uv, preBlur, 24)).rgb;
        q_res.rgb = mix(q_res.rgb, q_pb, clamp(preBlur / 14.0, 0.0, 0.75) * q_amt);
    }
    if (postSharpen > 0.5) {
        vec3 q_pb2 = fx_straight(fx_blur_src(uv, 2.4, 16)).rgb;
        q_res.rgb += (q_res.rgb - q_pb2) * postSharpen * 0.01 * 0.8;
    }
    if (colorizeAmount > 0.5) {
        float q_ck = vs_key(q_res);
        vec3 q_tint = mix(colorizeColor.rgb * 0.25, colorizeColor.rgb * 1.7, q_ck);
        q_res.rgb = mix(q_res.rgb, q_tint * (0.35 + fx_luma(q_res.rgb)),
                        colorizeAmount * 0.01 * q_amt);
    }
    if (alphaThreshold > 0.5) {
        q_res.a *= smoothstep(alphaThreshold * 0.01,
                              alphaThreshold * 0.01 + 0.12, q_orig.a);
    }
    if (preserveAlpha > 0.5) q_res.a = q_orig.a;
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_res = vec4(vec3(vs_key(q_orig)), 1.0);
    else if (q_vm == 2) q_res = vec4(vec3(q_gate), 1.0);
    return sm_finish(q_res, q_orig, uv);
}
