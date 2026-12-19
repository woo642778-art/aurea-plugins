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

vec3 sx_kuwahara(vec2 q_uv, float q_rPx) {
    // 4-quadrant Kuwahara: pick the quadrant with least variance, so flat
    // areas flatten into paint while edges stay sharp.
    vec3 q_best = vec3(0.0); float q_bestVar = 1e9;
    for (int q_q = 0; q_q < 4; ++q_q) {
        vec2 q_sgn = vec2((q_q == 1 || q_q == 3) ? 1.0 : -1.0,
                          q_q >= 2 ? 1.0 : -1.0);
        vec3 q_mean = vec3(0.0); vec3 q_sq = vec3(0.0); float q_w = 0.0;
        for (int q_j = 0; q_j < 3; ++q_j) {
            for (int q_i = 0; q_i < 3; ++q_i) {
                vec2 q_off = q_sgn * vec2(float(q_i), float(q_j)) * 0.5 * q_rPx;
                vec4 q_s = fx_src(q_uv + fx_uv(q_off));
                float q_ww = 0.25 + 0.75 * q_s.a;
                q_mean += q_s.rgb * q_ww;
                q_sq += q_s.rgb * q_s.rgb * q_ww;
                q_w += q_ww;
            }
        }
        q_mean /= max(q_w, 1e-5); q_sq /= max(q_w, 1e-5);
        float q_var = dot(max(q_sq - q_mean * q_mean, vec3(0.0)), vec3(1.0));
        if (q_var < q_bestVar) { q_bestVar = q_var; q_best = q_mean; }
    }
    return q_best;
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_jit = jitterFrames > 0 ? floor(aurea.time.y / float(jitterFrames)) * 3.7 : 0.0;
    float q_cellPx = clamp(aurea.region.w / max(frequency, 1.0), 4.0, 90.0);
    // Multi-scale Kuwahara base (fine + coarse), coarse wins in flat areas.
    vec3 q_fine = sx_kuwahara(uv, q_cellPx * 0.85);
    vec3 q_coarse = sx_kuwahara(uv, q_cellPx * 2.1);
    float q_edge = sx_edge(uv, 2.0);
    vec3 q_base = mix(q_coarse, q_fine, clamp(q_edge * 2.4, 0.15, 1.0));
    if (smoothColors > 0.001) {
        vec3 q_b = fx_straight(fx_blur_src(uv, smoothColors * 22.0, 20)).rgb;
        q_base = mix(q_base, q_b, clamp(smoothColors, 0.0, 0.7));
    }
    // Local stroke direction: along the edge (perpendicular to gradient),
    // swirled by low-frequency noise for the Van Gogh flow.
    vec2 q_grad = sx_grad(uv, max(q_cellPx * 0.35, 1.5));
    float q_ang = atan(q_grad.y, q_grad.x) + 1.5707963;
    q_ang += swirl * (fx_fbm(uv * 3.0 + seed, 3) - 0.5) * 2.2;
    // Overlapping brush strokes from the 3x3 neighbouring cells: no hard
    // grid, strokes layer over each other like real dabs of paint.
    vec2 q_cell = vec2(aurea.region.z, aurea.region.w) / q_cellPx;
    vec2 q_id = floor(uv * q_cell);
    float q_lenMul = style < 0.5 ? 1.5 : style < 1.5 ? 2.2 : style < 2.5 ? 0.55
                   : style < 3.5 ? 0.9 : style < 4.5 ? 1.3 : style < 5.5 ? 1.7 : 1.1;
    float q_widMul = style < 0.5 ? 0.85 : style < 1.5 ? 0.35 : style < 2.5 ? 0.8
                   : style < 3.5 ? 0.7 : style < 4.5 ? 1.25 : style < 5.5 ? 1.0 : 0.4;
    vec3 q_paint = q_base; float q_cov = 0.0;
    for (int q_j = -1; q_j <= 1; ++q_j) {
        for (int q_i = -1; q_i <= 1; ++q_i) {
            vec2 q_cid = q_id + vec2(float(q_i), float(q_j));
            float q_h = fx_hash(q_cid + seed * 71.0 + q_jit);
            vec2 q_center = (q_cid + 0.5 + (fx_hash2(q_cid * 1.7 + seed) - 0.5) * 0.7) / q_cell;
            float q_a = q_ang + (q_h - 0.5) * (1.5 - clamp(strokeAlign, 0.0, 2.0) * 0.65);
            vec2 q_dir = vec2(cos(q_a), sin(q_a));
            vec2 q_local = fx_px(uv - q_center);
            float q_along = dot(q_local, q_dir);
            float q_across = dot(q_local, vec2(-q_dir.y, q_dir.x));
            float q_len = q_cellPx * max(strokeLength, 0.1) * 0.62 * q_lenMul
                        * (0.7 + 0.6 * fx_hash(q_cid + 9.0));
            float q_wid = q_cellPx * 0.52 * max(strokeWidth, 0.05) * q_widMul;
            // Capsule with tapered, slightly ragged ends (dry brush).
            float q_rag = 0.82 + 0.36 * fx_noise(fx_px(uv) * 0.35 + q_h * 40.0);
            float q_shape = smoothstep(q_len, q_len * 0.30, abs(q_along))
                          * smoothstep(q_wid * q_rag, q_wid * 0.25, abs(q_across));
            q_shape *= 0.55 + 0.45 * q_h;
            if (q_shape < 0.01) continue;
            vec3 q_col = fx_straight(fx_blur_src(q_center, q_cellPx * 0.55, 12)).rgb;
            q_col = sx_hsvAdj(q_col, (fx_hash(q_cid * 2.3 + seed) - 0.5) * hueVar * 2.0, colorBoost);
            // Impasto: light catches one side of the stroke.
            q_col *= 1.0 + lightDir * clamp(q_across / max(q_wid, 1.0), -1.0, 1.0) * 0.10;
            q_col *= 1.0 - dryBrush * 0.35 * smoothstep(0.6, 0.95, fx_noise(fx_px(uv) * 0.6 + q_h * 17.0));
            float q_w = q_shape * paintOpacity;
            q_paint = mix(q_paint, q_col, clamp(q_w, 0.0, 1.0));
            q_cov = max(q_cov, q_w);
        }
    }
    vec3 q_res = mix(q_base, q_paint, clamp(q_cov + 0.35, 0.0, 1.0));
    q_res = sx_hsvAdj(max(q_res, vec3(0.0)), 0.0, 1.0 + (colorBoost - 1.0) * 0.35);
    q_res *= 1.0 - edgeDarken * clamp(q_edge * 1.9, 0.0, 0.7);
    // Canvas weave.
    vec2 q_wp = fx_px(uv);
    float q_weave = sin(q_wp.x * 2.4) * sin(q_wp.y * 2.4);
    float q_canvas = fx_noise(uv * canvasScale) * fx_noise(uv * canvasScale * 0.37 + 9.0);
    q_res *= 1.0 - canvasAmt * (0.35 - q_canvas) - canvasAmt * q_weave * 0.06;
    if (style > 3.5 && style < 4.5)  // Watercolor: lift toward paper
        q_res = mix(q_res, vec3(0.93, 0.91, 0.86), 0.16 + 0.20 * (1.0 - fx_luma(q_res)));
    if (sharpen > 0.001) {
        vec3 q_b = fx_straight(fx_blur_src(uv, sharpenWidth * 60.0 + 1.0, 12)).rgb;
        q_res += (q_res - q_b) * sharpen * 0.22;
    }
    float q_a = q_src.a;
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
