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

vec4 fk_sample(vec2 uv, float dyPx) {
    return rx_src_e(uv + fx_uv(vec2(0.0, dyPx)), edgeMode);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 px = fx_px(uv);
    float row = floor(px.y) + float(linePairOffset);
    float parity = mod(row, 2.0);
    float dom = dominance;
    if (autoDominance > 0.5) {
        // comb energy: vertical gradient mismatch of the two parities
        vec4 up = fk_sample(uv, -1.0); vec4 dn = fk_sample(uv, 1.0);
        float comb = length(fx_straight(up).rgb - fx_straight(dn).rgb);
        dom = comb > 0.25 ? 1.0 - dominance : dominance;
    }
    float keepField = outputField < 0.5 ? parity :
                      (outputField < 1.5 ? 0.0 : 1.0);
    float isKept = 1.0 - abs(parity - keepField);
    if (outputField > 0.5) isKept = parity == keepField ? 1.0 : 0.0;
    vec4 up1 = fk_sample(uv, -1.0 + phaseOffset);
    vec4 dn1 = fk_sample(uv, 1.0 + phaseOffset);
    vec4 up2 = fk_sample(uv, -2.0);
    vec4 dn2 = fk_sample(uv, 2.0);
    // edge-directed interpolation: pick diagonal with least difference
    vec4 dl = rx_src_e(uv + fx_uv(vec2(-1.0, -1.0)), edgeMode);
    vec4 dr = rx_src_e(uv + fx_uv(vec2(1.0, 1.0)), edgeMode);
    vec4 dl2 = rx_src_e(uv + fx_uv(vec2(1.0, -1.0)), edgeMode);
    vec4 dr2 = rx_src_e(uv + fx_uv(vec2(-1.0, 1.0)), edgeMode);
    float costA = length(fx_straight(dl).rgb - fx_straight(dr).rgb);
    float costB = length(fx_straight(dl2).rgb - fx_straight(dr2).rgb);
    vec4 edgeInterp = costA < costB ? (dl + dr) * 0.5 : (dl2 + dr2) * 0.5;
    vec4 bob = (up1 + dn1) * 0.5;
    vec4 interp = mix(bob, edgeInterp, edgeDirAmt / 100.0);
    // vertical detail from same-field lines
    vec3 detail = fx_straight(orig).rgb -
                  fx_straight((up2 + dn2) * 0.5).rgb;
    // motion from history
    float motion = 0.0;
    vec4 hist = orig;
    if (useHistory > 0.5) {
        hist = textureLod(aurea_history, uv, 0.0);
        motion = smoothstep(motionThr / 100.0,
            motionThr / 100.0 + max(motionSoft / 100.0, 0.01),
            length(fx_straight(orig).rgb - fx_straight(hist).rgb));
    }
    vec4 recon;
    if (method < 0.5) {                    // motion adaptive
        vec4 weave = orig;
        vec4 moving = mix(interp, hist, temporalAmt / 100.0 * 0.5);
        recon = isKept > 0.5 ? orig : mix(weave, moving, motion);
        recon = mix(recon, interp, combReduce / 100.0 * motion *
                    (1.0 - isKept));
    } else if (method < 1.5) {             // bob
        recon = isKept > 0.5 ? orig : interp;
    } else if (method < 2.5) {             // weave
        recon = orig;
    } else if (method < 3.5) {             // edge directed
        recon = isKept > 0.5 ? orig : edgeInterp;
    } else {                               // blend fields
        recon = (orig + bob) * 0.5;
    }
    vec3 rgb = fx_straight(recon).rgb;
    rgb += detail * (verticalDetail / 100.0 - 1.0) * 0.5;
    // luma/chroma field amounts
    vec3 oy = rx_yuv(fx_straight(orig).rgb);
    vec3 ry = rx_yuv(rgb);
    ry.x = mix(oy.x, ry.x, lumaFieldAmt / 100.0);
    ry.yz = mix(oy.yz, ry.yz, chromaFieldAmt / 100.0);
    rgb = rx_unyuv(ry);
    if (aliasReduce > 0.5) {
        vec4 bl = fx_blur_src(uv, 1.5, int(clamp(qualityTaps, 4.0, 24.0)));
        rgb = mix(rgb, fx_straight(bl).rgb,
                  aliasReduce / 100.0 * 0.35 * (1.0 - isKept));
    }
    if (noiseReduce > 0.5) {
        vec4 bl = fx_blur_src(uv, 2.5, 12);
        rgb = mix(rgb, fx_straight(bl).rgb, noiseReduce / 100.0 * 0.4);
    }
    if (flickerReduce > 0.5 && useHistory > 0.5) {
        rgb = mix(rgb, fx_straight(hist).rgb,
                  flickerReduce / 100.0 * 0.3 * (1.0 - motion));
    }
    if (ghostReduce > 0.5) {
        rgb = mix(rgb, fx_straight(interp).rgb,
                  ghostReduce / 100.0 * motion * 0.4 * (1.0 - isKept));
    }
    if (sharpenAmt > 0.5) {
        vec4 bl = fx_blur_src(uv, sharpenRadius, 12);
        rgb += (rgb - fx_straight(bl).rgb) * (sharpenAmt / 100.0) * 0.6;
    }
    float alpha = recon.a;
    if (mode > 0.5 && mode < 1.5) {        // reinterlace
        float gap = 1.0 - isKept;
        rgb = mix(rgb, fieldGapColor.rgb,
                  gap * scanlineDarken / 100.0);
        alpha = mix(alpha, alpha * (1.0 - scanlineDarken / 100.0), gap);
    } else if (mode > 1.5 && mode < 2.5) { // field shift
        vec4 shifted = fk_sample(uv, (parity < 0.5 ? fieldShift :
                                      -fieldShift) + dom * 0.0);
        rgb = mix(rgb, fx_straight(shifted).rgb, 0.85);
        alpha = mix(alpha, shifted.a, 0.85);
    } else if (mode > 2.5 && mode < 3.5) { // field blend
        rgb = mix(rgb, fx_straight(bob).rgb, 0.5);
    } else if (mode > 3.5) {               // order convert: swap lines
        vec4 swapped = fk_sample(uv, parity < 0.5 ? 1.0 : -1.0);
        rgb = mix(rgb, fx_straight(swapped).rgb,
                  dom < 0.5 ? 0.9 : 0.1);
        alpha = mix(alpha, swapped.a, 0.9);
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), alpha));
    return rx_tail(col, uv, orig, col - orig);
}
