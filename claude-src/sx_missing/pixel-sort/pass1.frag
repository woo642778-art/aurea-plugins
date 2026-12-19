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

float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}

float sx_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(maskLayer, q_uv, 0.0));
    float q_v = maskUse < 0.5 ? sx_lum(q_m.rgb) : maskUse < 1.5 ? q_m.a :
                maskUse < 2.5 ? q_m.r : maskUse < 3.5 ? q_m.g : q_m.b;
    q_v = mix(q_v, 1.0 - q_v, (invertMask > 0.5) ? 1.0 : 0.0);
    return clamp(q_v * (1.0 + blurMask), 0.0, 1.0);
}
vec4 sx_maskMix(vec4 q_res, vec2 q_uv) {
    vec4 q_r = fx_straight(q_res);
    vec4 q_s = sx_srcS(q_uv);
    float q_k = sx_mask(q_uv) * (1.0 - mixAmt);
    return fx_out(vec4(mix(q_s.rgb, q_r.rgb, q_k), mix(q_s.a, q_r.a, q_k)));
}

vec4 sx_core(vec2 uv) {
    // True threshold pixel sort: sample a strip along the sort direction,
    // find the contiguous in-threshold run containing this pixel, then take
    // the sample whose rank (by the Sort Type value) matches this pixel's
    // position in the run. That produces ordered streaks, not a smear of
    // the brightest neighbour.
    vec4 q_src = sx_srcS(uv);
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_dir;
    if (mode < 0.5) {
        q_dir = fx_dir(direction);
    } else {
        vec2 q_rel = (uv - sortCenter) * vec2(q_asp, 1.0);
        vec2 q_rad = normalize(q_rel + vec2(1e-5, 0.0));
        q_dir = mode < 1.5 ? q_rad : vec2(-q_rad.y, q_rad.x);
        q_dir = normalize(q_dir / vec2(q_asp, 1.0));
    }
    if (reverse > 0.5) q_dir = -q_dir;
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    // Randomly Restart Sort: each row band gets its own window offset so
    // streaks start at different places instead of one global window.
    float q_band = floor(dot(fx_px(uv), q_perp) / 3.0);
    float q_restart = (fx_hash(vec2(q_band, seed * 91.0 + 3.0)) - 0.5)
                    * (randomlyRestartSort * 0.01);
    float q_jit = 1.0 + jitter * (fx_hash(vec2(q_band, seed * 43.0)) - 0.5) * 0.8;
    float q_lenPx = sortLength * min(aurea.region.z, aurea.region.w) * q_jit;
    if (downsample > 0.5) q_lenPx *= 0.6;
    float q_anim = fract(aurea.time.x * animSpeed) * 0.35;
    vec2 q_center = uv + fx_uv(q_dir * q_lenPx * (q_restart * 0.6 + q_anim * 0.15));
    const int QN = 33;
    float q_vals[33];
    vec4 q_cols[33];
    float q_in[33];
    float q_step = q_lenPx / float(QN - 1);
    for (int q_i = 0; q_i < QN; ++q_i) {
        float q_t = (float(q_i) - 16.0) * q_step;
        vec2 q_p = q_center + fx_uv(q_dir * q_t);
        vec4 q_s = sx_srcS(q_p);
        q_cols[q_i] = q_s;
        vec3 q_srgb = fx_srgb(q_s.rgb);
        float q_lum = fx_luma(q_srgb);
        float q_key = q_lum;
        if (sortType > 0.5 && sortType < 1.5)
            q_key = max(q_srgb.r, max(q_srgb.g, q_srgb.b));
        else if (sortType > 1.5 && sortType < 2.5) q_key = q_srgb.r;
        else if (sortType > 2.5 && sortType < 3.5) q_key = q_srgb.g;
        else if (sortType > 3.5) q_key = q_srgb.b;
        q_vals[q_i] = q_key;
        float q_soft = max(softenThresholdMask, 0.004);
        float q_mask = sortDirection < 0.5
            ? smoothstep(threshold - q_soft, threshold + q_soft, q_lum)
            : 1.0 - smoothstep(threshold - q_soft, threshold + q_soft, q_lum);
        q_in[q_i] = q_mask * step(0.02, q_s.a);
    }
    if (showMode > 0.5) {
        float q_m = q_in[16];
        vec3 q_show = showMode < 1.5 ? vec3(q_m)
                    : mix(q_src.rgb, vec3(1.0, 0.2, 0.6), q_m * 0.75);
        return sx_maskMix(fx_out(vec4(q_show, 1.0)), uv);
    }
    if (q_in[16] < 0.03) return sx_maskMix(fx_out(q_src), uv);
    int q_start = 16; int q_end = 16;
    for (int q_i = 15; q_i >= 0; --q_i) {
        if (q_in[q_i] < 0.5) break;
        q_start = q_i;
    }
    for (int q_i = 17; q_i < QN; ++q_i) {
        if (q_in[q_i] < 0.5) break;
        q_end = q_i;
    }
    float q_span = max(float(q_end - q_start), 1.0);
    float q_pos = clamp((16.0 - float(q_start)) / q_span, 0.0, 1.0);
    // Rank-pick with interpolation between the two nearest ranks so the
    // streak gradient is smooth instead of stepped.
    vec4 q_lo = q_cols[16]; vec4 q_hi = q_cols[16];
    float q_loR = -1.0; float q_hiR = 2.0;
    for (int q_i = 0; q_i < QN; ++q_i) {
        if (q_i < q_start || q_i > q_end) continue;
        float q_below = 0.0; float q_total = 0.0;
        for (int q_j = 0; q_j < QN; ++q_j) {
            if (q_j < q_start || q_j > q_end) continue;
            q_total += 1.0;
            if (q_vals[q_j] < q_vals[q_i]
                    || (q_vals[q_j] == q_vals[q_i] && q_j < q_i))
                q_below += 1.0;
        }
        float q_rank = q_below / max(q_total - 1.0, 1.0);
        if (q_rank <= q_pos && q_rank > q_loR) { q_loR = q_rank; q_lo = q_cols[q_i]; }
        if (q_rank >= q_pos && q_rank < q_hiR) { q_hiR = q_rank; q_hi = q_cols[q_i]; }
    }
    float q_frac = clamp((q_pos - q_loR) / max(q_hiR - q_loR, 1e-4), 0.0, 1.0);
    vec4 q_sorted = mix(q_lo, q_hi, q_frac);
    // Feather where the run ends / threshold is soft so streaks melt into
    // the source instead of cutting hard.
    float q_edgeFade = smoothstep(0.0, 0.10, q_pos)
                     * (1.0 - smoothstep(0.90, 1.0, q_pos));
    float q_mixK = clamp(amount, 0.0, 1.0)
                 * clamp(q_in[16] * 1.6, 0.0, 1.0)
                 * mix(0.55, 1.0, q_edgeFade)
                 * pow(clamp(q_span / 16.0, 0.0, 1.0), falloff * 0.25);
    vec3 q_res = mix(q_src.rgb, q_sorted.rgb, clamp(q_mixK, 0.0, 1.0));
    if (chromaShift > 0.01) {
        vec3 q_chr = sx_srcS(uv + fx_uv(q_dir * chromaShift)).rgb;
        q_res.r = mix(q_res.r, q_chr.r, 0.30 * q_mixK);
        vec3 q_chb = sx_srcS(uv - fx_uv(q_dir * chromaShift)).rgb;
        q_res.b = mix(q_res.b, q_chb.b, 0.30 * q_mixK);
    }
    q_res = sx_hsvAdj(max(q_res, vec3(0.0)), hueShift, satBoost);
    q_res = clamp((q_res - 0.5) * contrastAdj + 0.5, 0.0, 1.0);
    q_res += q_sorted.rgb * glowAmt * q_mixK * 0.10;
    float q_a = mix(q_src.a, q_sorted.a, clamp(q_mixK, 0.0, 1.0));
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_a)), uv);
}


vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}

vec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }
