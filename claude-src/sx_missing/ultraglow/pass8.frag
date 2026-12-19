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


// Soft-knee excess over threshold (own maths): quadratic knee below/above
// the threshold, linear excess above it. Scaling colour by excess/key keeps
// the highlight hue/saturation instead of greying it toward white.
float ug_excess(float q_key, float q_thr, float q_knee) {
    float q_k = max(q_knee, 0.001);
    float q_x = q_key - q_thr;
    float q_soft = clamp((q_x + q_k) / (2.0 * q_k), 0.0, 1.0);
    return max(max(q_x, q_soft * q_soft * q_k - q_k * 0.5 + q_x * q_soft), 0.0);
}
float ug_karis(vec3 q_c) { return 1.0 / (1.0 + fx_luma(max(q_c, vec3(0.0)))); }
// Karis-weighted tent gather of the source: kills single-pixel fireflies
// before the pyramid so highlights bloom as smooth energy, not sparkle noise.
vec4 ug_tent_src(vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(q_r));
    vec4 q_c = fx_src(q_uv);
    vec4 q_sum = q_c * 4.0 * ug_karis(q_c.rgb);
    float q_w = 4.0 * ug_karis(q_c.rgb);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0, q_i < 2 ? 1.0 : -1.0);
        vec4 q_s = fx_src(q_uv + q_d * q_o);
        float q_kw = ug_karis(q_s.rgb);
        q_sum += q_s * q_kw; q_w += q_kw;
    }
    return q_sum / max(q_w, 1e-5);
}
// Tent upsample of a pyramid level (smooths the coarse texel grid).
vec4 ug_tent(sampler2D q_s, vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(max(q_r, 0.5)));
    vec4 q_sum = textureLod(q_s, q_uv, 0.0) * 0.5;
    q_sum += (textureLod(q_s, q_uv + vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv - vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv + vec2(0.0, q_o.y), 0.0)
            + textureLod(q_s, q_uv - vec2(0.0, q_o.y), 0.0)) * 0.125;
    return q_sum;
}
// Hue-preserving soft clip: roll the glow luminance off, keep its colour.
vec3 ug_rolloff(vec3 q_c, float q_roll) {
    float q_l = fx_luma(q_c);
    return q_c / (1.0 + q_l * q_roll);
}

// S_UltraGlow core: thresholded multi-scale pyramid + after-glow + streaks.
// Combine / background / matte are applied exactly once, here.
vec4 sx_p5_core(vec2 uv) {
    vec4 q_src_p = fx_src(uv);
    vec4 q_src = fx_straight(q_src_p);
    vec3 q_glow = vec3(0.0);
    float q_ga = 0.0;
    for (int q_k = 0; q_k < 3; ++q_k) {
        float q_w = (q_k == 0 ? 1.00 : q_k == 1 ? 0.78 : 0.58)
                  * pow(1.35, glowFalloff * (float(q_k) - 1.0))
                  * exp(glowBias * 0.25 * (float(q_k) - 1.0));
        vec3 q_wvec = vec3(q_w) * pow(vec3(clamp(widthRed, 0.05, 4.0),
                                            clamp(widthGreen, 0.05, 4.0),
                                            clamp(widthBlue, 0.05, 4.0)),
                                       vec3((float(q_k) - 1.0) * 0.55));
        // Tent radius capped near the level's texel size (see Deep Glow).
        float q_tr = clamp(glowWidth * 420.0 * (q_k == 0 ? 0.012 : q_k == 1 ? 0.032 : 0.076),
                           1.5, q_k == 0 ? 2.5 : q_k == 1 ? 5.0 : 9.0);
        vec4 q_lv = q_k == 0 ? ug_tent(fxc, uv, q_tr)
                  : q_k == 1 ? ug_tent(fxe, uv, q_tr) : ug_tent(fxg, uv, q_tr);
        q_glow += max(q_lv.rgb, vec3(0.0)) * q_wvec;
        q_ga += q_lv.a * q_w;
    }
    q_ga = clamp(q_ga * 0.55, 0.0, 1.0);
    // After-glow: a second, wider, anisotropic halo gathered from the wide
    // level, thresholded on its own luminance.
    {
        vec2 q_ar = vec2(afterWidth * 95.0 * max(afterStretchX, 0.02),
                         afterWidth * 95.0 * max(afterStretchY, 0.02));
        vec3 q_after = ug_tent(fxg, uv, max(q_ar.x, 1.0)).rgb * 0.5
            + (textureLod(fxg, uv + fx_uv(vec2(q_ar.x, 0.0)), 0.0).rgb
             + textureLod(fxg, uv - fx_uv(vec2(q_ar.x, 0.0)), 0.0).rgb
             + textureLod(fxg, uv + fx_uv(vec2(0.0, q_ar.y)), 0.0).rgb
             + textureLod(fxg, uv - fx_uv(vec2(0.0, q_ar.y)), 0.0).rgb) * 0.125;
        float q_ak = smoothstep(threshold * 0.35, threshold * 0.35 + 0.30,
                                fx_luma(q_after));
        q_glow += q_after * q_ak * afterBright * afterColor.rgb * 1.4;
    }
    // Anamorphic streaks: exponential line gathers from the mid level.
    if (horizontalStreaks > 0.005 || verticalStreaks > 0.005) {
        vec3 q_hs = vec3(0.0); vec3 q_vs = vec3(0.0);
        float q_hw = 0.0; float q_vw = 0.0;
        for (int q_i = -6; q_i <= 6; ++q_i) {
            float q_t = float(q_i) / 6.0;
            float q_w = exp(-1.9 * abs(q_t));
            q_hs += textureLod(fxe, uv + fx_uv(vec2(q_t * horizontalStreaks * 300.0, 0.0)), 0.0).rgb * q_w;
            q_vs += textureLod(fxe, uv + fx_uv(vec2(0.0, q_t * verticalStreaks * 300.0)), 0.0).rgb * q_w;
            q_hw += q_w; q_vw += q_w;
        }
        q_glow += (q_hs / max(q_hw, 1e-5)) * horizontalStreaks * 1.15
                + (q_vs / max(q_vw, 1e-5)) * verticalStreaks * 1.15;
    }
    // Core highlight energy straight from the extract level.
    q_glow += textureLod(fxa, uv, 0.0).rgb * highlightAmt * 0.55;
    q_glow *= brightness * 0.34 * glowColor.rgb;
    // Saturation preservation in the faint halo.
    float q_gl = fx_luma(q_glow);
    float q_sat_l = fx_luma(q_glow);
    q_glow = max(mix(vec3(q_sat_l), q_glow,
                     1.0 + 0.26 * (1.0 - clamp(q_gl, 0.0, 1.0))), vec3(0.0));
    q_glow = ug_rolloff(q_glow, 0.18);
    // Matte gates the glow itself (not the finished picture).
    if (matteLayer_connected) {
        vec2 q_bo = fx_uv(vec2(blurMatte * 40.0));
        vec4 q_m = fx_straight(textureLod(matteLayer, uv, 0.0));
        if (blurMatte > 0.005) {
            q_m = fx_straight((textureLod(matteLayer, uv + q_bo, 0.0)
                             + textureLod(matteLayer, uv - q_bo, 0.0)
                             + textureLod(matteLayer, uv + vec2(q_bo.x, -q_bo.y), 0.0)
                             + textureLod(matteLayer, uv + vec2(-q_bo.x, q_bo.y), 0.0)) * 0.25);
        }
        int q_mu = int(floor(matteUse + 0.5));
        float q_mv = q_mu == 1 ? q_m.a : q_mu == 2 ? max(q_m.r, max(q_m.g, q_m.b))
                                                  : fx_luma(q_m.rgb);
        if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
        q_glow *= clamp(q_mv, 0.0, 1.0);
        q_ga *= clamp(q_mv, 0.0, 1.0);
    }
    vec4 q_bg_p = bgLayer_connected ? textureLod(bgLayer, uv, 0.0) : q_src_p;
    vec4 q_bg = fx_straight(q_bg_p);
    vec3 q_base = q_bg.rgb * bgBrightness;
    vec3 q_res;
    int q_cm = int(floor(combine + 0.5));
    if (q_cm == 5) q_res = q_glow;
    else if (q_cm == 1) q_res = q_base + q_glow;
    else if (q_cm == 2) q_res = q_base * (0.35 + q_glow);
    else if (q_cm == 3) q_res = abs(q_base - q_glow);
    else if (q_cm == 4) q_res = fx_blend(q_base, q_base + q_glow, 4.0);
    else q_res = q_base + q_glow - q_base * clamp(q_glow, 0.0, 1.0);
    if (glowUnder > 0.5 && q_cm != 5) q_res = mix(q_res, q_src.rgb, q_src.a);
    if (showMode > 0.5) {
        float q_key = fx_luma(max(q_src.rgb + threshAdd.rgb, vec3(0.0)));
        float q_knee = 0.02 + softness * 0.35;
        q_res = vec3(clamp(ug_excess(q_key, threshold, q_knee)
                           / max(q_key, 1e-4), 0.0, 1.0));
    }
    // Alpha expands by the glow's own coverage (max channel), not the
    // blurred extract alpha q_ga, which ran far above the glow rgb and
    // made a grey veil; see the premultiplied return below.
    float q_glow_a = clamp(max(q_glow.r, max(q_glow.g, q_glow.b)), 0.0, 1.0);
    float q_a = clamp(q_bg.a + q_glow_a * clamp(affectAlpha, 0.0, 1.0)
                      * (1.0 - q_bg.a), 0.0, 1.0);
    vec4 q_c = vec4(max(q_res, vec3(0.0)), q_a);
    // Detail / finishing section (neutral at defaults).
    if (detailSmooth > 0.001 || abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec3 q_b = fx_straight(fx_blur_src(uv, detailRadius, 24)).rgb;
        q_c.rgb = mix(q_c.rgb, q_b, detailSmooth * 0.8);
        q_c.rgb += (q_src.rgb - q_b) * detailAmount;
        q_c.rgb += vec3(sx_edge(uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    if (finGlow > 0.001) {
        vec4 q_g = ug_tent(fxe, uv, max(finGlowWidth, 1.0));
        q_c.rgb += q_g.rgb * finGlow * 0.8;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.4, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.18) * finContrast + 0.18;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.30
                 * (1.2 - clamp(fx_luma(q_c.rgb), 0.0, 1.0));
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, clamp(mixSource, 0.0, 1.0));
    q_c.a = clamp(mix(q_c.a, q_src.a, clamp(mixSource, 0.0, 1.0)) * opacity, 0.0, 1.0);
    // Premultiplied output: q_c.rgb is the straight composite, but the
    // halo part is already premultiplied energy, so outside the layer
    // (q_bg.a = 0) the contribution q_c.rgb - q_base IS the premultiplied
    // rgb. fx_out(q_c) multiplied it by the halo alpha again, so the
    // halo fell off quadratically and read as a small tight ring.
    vec3 q_premult = mix(q_c.rgb - q_base, q_c.rgb, clamp(q_bg.a, 0.0, 1.0));
    return vec4(max(q_premult, vec3(0.0)) * clamp(opacity, 0.0, 1.0), q_c.a);
}

// Overlays that sit on top of the composited glow: edge work, atmosphere
// modulation of the halo, highlight texture. No re-combining here.
vec4 sx_p5_post(vec4 q_in, vec2 q_uv) {
    // Premultiplied space throughout: q_in.rgb is premultiplied (base +
    // halo energy) and q_in.a is the expanded coverage. Working in
    // straight alpha here would normalise the faint halo to full-strength
    // colour (rgb / alpha), so the atmosphere/edge terms below would
    // blow up far outside the layer where the halo is nearly invisible.
    vec4 q_c = q_in;
    vec4 q_src_p = fx_src(q_uv);
    vec4 q_src = fx_straight(q_src_p);
    vec3 q_glow = max(q_c.rgb - q_src_p.rgb, vec3(0.0));
    if (edgeEnhance > 0.5) {
        float q_e = sx_edge(q_uv, 2.0) * edgeAmount * 0.45;
        q_c.rgb += vec3(q_e);
        q_c.a = clamp(max(q_c.a, q_e), 0.0, 1.0);
    }
    if (edgeDetect > 0.5) {
        vec2 q_euv = q_uv;
        if (edgeMode > 1.5) q_euv = fract(q_uv);
        float q_edge = length(q_src.rgb - fx_straight(fx_src(
            q_euv + fx_uv(vec2(2.0 + edgeSmooth * 30.0, 0.0)))).rgb);
        q_edge = clamp(q_edge * 2.2 - edgeThin, 0.0, 1.0);
        if (edgeFill > 0.5) q_edge = max(q_edge, clamp(q_src.a, 0.0, 1.0) * 0.20);
        if (edgeMode > 0.5 && edgeMode < 1.5)
            q_edge *= step(0.02, q_uv.x) * step(q_uv.x, 0.98)
                    * step(0.02, q_uv.y) * step(q_uv.y, 0.98);
        if (edgeCombine < 0.5) {
            q_c.rgb = vec3(q_edge);
            q_c.a = clamp(max(q_src_p.a, q_edge), 0.0, 1.0);
        } else if (edgeCombine < 1.5) {
            q_c.rgb = q_c.rgb + vec3(q_edge) * (1.0 - clamp(q_c.rgb, 0.0, 1.0));
            q_c.a = clamp(max(q_c.a, q_edge), 0.0, 1.0);
        } else {
            q_c.rgb += vec3(q_edge);
            q_c.a = clamp(max(q_c.a, q_edge), 0.0, 1.0);
        }
    }
    if (atmosphereOn > 0.5 || atmosphere > 0.001) {
        float q_n = fx_fbm(q_uv * atmosphereFreq + seed * 61.0
                    + aurea.time.x * atmosSpeed * 0.1, 4);
        q_n = mix(q_n, fx_noise(q_uv * atmosphereFreq * 3.0), atmosphereDetail);
        // Atmosphere breaks up the halo (density variation), it is not a
        // flat light added over the whole frame.
        float q_amp = atmosphereOn > 0.5 ? atmosphereAmp : atmosphere;
        q_c.rgb += q_glow * (q_n - 0.5) * q_amp * (applyPreGlow > 0.5 ? 0.5 : 1.0)
                 + vec3(atmosphereLights * 0.04) * q_n * fx_luma(q_glow);
        float q_at = fx_fbm(q_uv * atmosScale * 6.0 + seed * 31.0
                     + aurea.time.x * atmosSpeed, 4);
        q_c.rgb += q_glow * (q_at - 0.5) * atmosphere * 0.8;
    }
    if (highlightsOn > 0.5) {
        vec2 q_hp = q_uv * vec2(highlightsFreq * highlightsFreqRelX, highlightsFreq) * 8.0;
        float q_h = highlightsTexture < 0.5 ? fx_fbm(q_hp, 3)
                  : highlightsTexture < 1.5 ? fx_hash(floor(q_hp * 4.0))
                  : abs(sin(q_hp.x * 3.0) * sin(q_hp.y * 3.0));
        float q_add = pow(q_h, 3.0)
                    * smoothstep(threshold, 1.0, fx_luma(q_src.rgb)) * 0.35;
        q_c.rgb += vec3(q_add);
        q_c.a = clamp(max(q_c.a, q_add), 0.0, 1.0);
    }
    q_c.a = clamp(q_c.a + clamp(max(q_glow.r, max(q_glow.g, q_glow.b)), 0.0, 1.0)
                  * clamp(affectAlpha, 0.0, 1.0) * 0.15 * (1.0 - q_c.a),
                  0.0, 1.0);
    return vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0));
}

vec4 sx_v3_core(vec2 uv) { return sx_p5_post(sx_p5_core(uv), uv); }

float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 sx_v3_post(vec4 q_premul, vec2 q_uv){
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

vec4 aurea_main(vec2 uv){ return sx_v3_post(sx_v3_core(uv), uv); }
