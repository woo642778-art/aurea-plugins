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

vec3 zm_screen_rgb() {
    int q_t = int(floor(screenType + 0.5));
    if (q_t == 1) return vec3(0.05, 0.25, 0.95);
    if (q_t == 2) return vec3(0.95, 0.12, 0.08);
    if (q_t == 3) return max(keyColor.rgb, vec3(0.001));
    return vec3(0.08, 0.85, 0.18);
}
float zm_dominance(vec3 q_c) {
    vec3 q_s = zm_screen_rgb();
    int q_t = int(floor(screenType + 0.5));
    if (q_t == 0) return q_c.g - max(q_c.r, q_c.b);
    if (q_t == 1) return q_c.b - max(q_c.r, q_c.g);
    if (q_t == 2) return q_c.r - max(q_c.g, q_c.b);
    vec3 q_sn = normalize(q_s);
    float q_along = dot(q_c, q_sn);
    vec3 q_perp = q_c - q_sn * q_along;
    return q_along - length(q_perp) * 1.35;
}
float zm_alpha_from(float q_dom, float q_bg, float q_fg) {
    float q_lo = q_fg * 0.01 * 0.55 - 0.06;
    float q_hi = q_bg * 0.01 * 0.62;
    float q_soft = matteSoftness * 0.01 * 0.16;
    float q_a = 1.0 - smoothstep(q_lo - q_soft, q_hi + q_soft, q_dom);
    return clamp(q_a, 0.0, 1.0);
}
vec3 zm_clean(vec2 q_uv) {
    vec3 q_c = fx_straight(fx_src(q_uv)).rgb;
    if (deartifactAmount > 0.5 || screenSmoother > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(q_uv,
            max(deartifactRadius, 0.5), 24)).rgb;
        float q_dom = zm_dominance(q_c);
        float q_screen_w = smoothstep(-0.02, 0.30, q_dom);
        float q_amt = clamp(deartifactAmount * 0.01 * 0.75 +
                            screenSmoother * 0.01 * q_screen_w, 0.0, 0.92);
        q_c = mix(q_c, q_blur, q_amt * (0.35 + 0.65 * q_screen_w));
    }
    return q_c;
}
float zm_matte(vec2 q_uv) {
    vec3 q_c = zm_clean(q_uv);
    float q_dom = zm_dominance(q_c);
    float q_a = zm_alpha_from(q_dom, bgSlider, fgSlider);
    if (secondaryEnable > 0.5) {
        float q_a2 = zm_alpha_from(q_dom, secondaryBg, secondaryFg);
        int q_cm = int(floor(secondaryCombine + 0.5));
        float q_comb = q_a;
        if (q_cm == 0) q_comb = max(q_a, q_a2);
        else if (q_cm == 1) q_comb = min(q_a, q_a2);
        else if (q_cm == 2) q_comb = (q_a + q_a2) * 0.5;
        else q_comb = q_a * q_a2;
        q_a = mix(q_a, q_comb, secondaryAmount * 0.01);
    }
    float q_bc = blackClip * 0.01;
    float q_wc = max(whiteClip * 0.01, q_bc + 0.01);
    q_a = clamp((q_a - q_bc) / (q_wc - q_bc), 0.0, 1.0);
    q_a = pow(q_a, matteGamma);
    if (garbageLayer_connected) {
        float q_g = fx_straight(textureLod(garbageLayer, q_uv, 0.0)).a;
        q_a *= mix(1.0, q_g, garbageAmount * 0.01);
    }
    if (holdoutLayer_connected) {
        float q_h = fx_straight(textureLod(holdoutLayer, q_uv, 0.0)).a;
        q_a = max(q_a, q_h * holdoutAmount * 0.01);
    }
    return invertMatte > 0.5 ? 1.0 - q_a : q_a;
}
vec3 zm_despill(vec3 q_c, float q_edge_w) {
    int q_t = int(floor(screenType + 0.5));
    float q_amt = spillAmount * 0.01 *
        mix(1.0, q_edge_w, spillEdgeOnly * 0.01);
    if (q_amt < 0.003) return q_c;
    int q_mode = int(floor(spillMode + 0.5));
    vec3 q_out = q_c;
    float q_lim;
    if (q_t == 1) {
        q_lim = q_mode == 1 ? max(q_c.r, q_c.g) : (q_c.r + q_c.g) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.b - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.b = mix(q_c.b, min(q_c.b, q_lim), q_amt);
    } else if (q_t == 2) {
        q_lim = q_mode == 1 ? max(q_c.g, q_c.b) : (q_c.g + q_c.b) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.r - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.r = mix(q_c.r, min(q_c.r, q_lim), q_amt);
    } else {
        q_lim = q_mode == 1 ? max(q_c.r, q_c.b) : (q_c.r + q_c.b) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.g - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.g = mix(q_c.g, min(q_c.g, q_lim), q_amt);
    }
    if (q_mode == 2) {
        float q_spill = clamp(zm_dominance(q_c) * 2.2, 0.0, 1.0);
        q_out = sm_sat(q_out, 1.0 - q_spill * q_amt * 0.85);
    }
    return max(q_out, vec3(0.0));
}

vec4 sm3_core(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    // Edge-aware refined matte (joint bilateral, guided by colour):
    // clean silhouette, no green halo step, hair detail preserved by
    // the full-res joint upsample.
    float q_a = textureLod(dcMatte, uv, 0.0).r;
    if (abs(edgeShrink) > 0.05 || matteBlur > 0.05) {
        float q_r = max(abs(edgeShrink), matteBlur * 0.7);
        float q_min_a = 1.0; float q_max_a = 0.0; float q_sum = 0.0;
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_ang = float(q_i) * 0.5235988;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r);
            float q_s = textureLod(dcMatte, uv + q_off, 0.0).r;
            q_min_a = min(q_min_a, q_s);
            q_max_a = max(q_max_a, q_s);
            q_sum += q_s;
        }
        q_a = mix(q_a, q_sum / 12.0, clamp(matteBlur / 10.0, 0.0, 0.6));
        if (edgeShrink > 0.05)
            q_a = mix(q_a, q_min_a, clamp(edgeShrink / 8.0, 0.0, 1.0));
        else if (edgeShrink < -0.05)
            q_a = mix(q_a, q_max_a, clamp(-edgeShrink / 8.0, 0.0, 1.0));
    }
    float q_wrap_a = q_a;
    if (matteWrapAmount > 0.5) {
        float q_wr = matteBlur + 3.0;
        float q_wide = textureLod(dcMatte, uv + fx_uv(vec2(q_wr, 0.0)), 0.0).r * 0.25
            + textureLod(dcMatte, uv - fx_uv(vec2(q_wr, 0.0)), 0.0).r * 0.25
            + textureLod(dcMatte, uv + fx_uv(vec2(0.0, q_wr)), 0.0).r * 0.25
            + textureLod(dcMatte, uv - fx_uv(vec2(0.0, q_wr)), 0.0).r * 0.25;
        q_wrap_a = mix(q_a, max(q_a, q_wide), matteWrapAmount * 0.01);
    }
    vec3 q_fg = zm_clean(uv);
    float q_edge_w = clamp(1.0 - abs(q_a * 2.0 - 1.0), 0.0, 1.0);
    q_edge_w = max(q_edge_w, clamp(q_wrap_a - q_a, 0.0, 1.0) * 1.6);
    q_fg = zm_despill(q_fg, q_edge_w);
    q_fg *= fgBrightness * 0.01;
    q_fg = max((q_fg - 0.18) * (fgContrast * 0.01) + 0.18, vec3(0.0));
    q_fg = sm_sat(q_fg, fgSaturation * 0.01);
    vec3 q_edge_col = sm_sat(q_fg, edgeSaturation * 0.01)
                    * edgeBrightness * 0.01;
    q_fg = mix(q_fg, q_edge_col, q_edge_w);
    if (edgeBlurAmount > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(uv,
            max(edgeBlurRadius, 0.5), 24)).rgb;
        q_blur = zm_despill(q_blur, 1.0);
        q_fg = mix(q_fg, q_blur, q_edge_w * edgeBlurAmount * 0.01);
    }
    vec3 q_bg = vec3(0.0); float q_bg_a = 0.0;
    if (bgLayer_connected) {
        vec4 q_b = fx_straight(textureLod(bgLayer, uv, 0.0));
        q_bg = q_b.rgb; q_bg_a = q_b.a;
    }
    if (lightWrapAmount > 0.5 && bgLayer_connected) {
        vec3 q_bg_blur = fx_straight(fx_blur_tex(bgLayer, uv,
            lightWrapWidth, 32)).rgb;
        q_bg_blur = sm_sat(q_bg_blur, lightWrapSaturation * 0.01);
        float q_lw = q_edge_w * lightWrapAmount * 0.01
                   * clamp(fx_luma(q_bg_blur) * 1.8, 0.0, 1.0);
        q_fg = q_fg + q_bg_blur * q_lw * 0.55;
    }
    int q_vm = int(floor(viewMode + 0.5));
    vec4 q_res;
    if (q_vm == 1) q_res = vec4(vec3(q_a), 1.0);
    else if (q_vm == 3) {
        float q_sp = clamp(zm_dominance(q_orig.rgb) * 2.0, 0.0, 1.0);
        q_res = vec4(vec3(q_sp, q_sp * 0.35, 0.0), 1.0);
    } else if (q_vm == 4) q_res = vec4(vec3(q_edge_w), 1.0);
    else if (q_vm == 2) q_res = vec4(q_fg, q_a);
    else if (bgLayer_connected) {
        vec3 q_comp = q_fg * q_a + q_bg * q_bg_a * (1.0 - q_a);
        float q_out_a = q_a + q_bg_a * (1.0 - q_a);
        q_res = vec4(q_comp / max(q_out_a, 1e-4), q_out_a);
    } else q_res = vec4(q_fg, q_a);
    return sm_finish(q_res, q_orig, uv);
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float sm3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
float sm3_matte_val(vec4 q_m) {
    int q_mu = int(floor(sm3MatteUse + 0.5));
    return q_mu == 0 ? sm3_lum(q_m.rgb) : q_mu == 1 ? q_m.a
         : q_mu == 2 ? q_m.r : q_mu == 3 ? q_m.g : q_m.b;
}

void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    if (sm3FamDespill > 0.01) {
        float q_maxc = max(q_c.r, max(q_c.g, q_c.b));
        float q_excess = clamp((q_maxc - sm3_lum(q_c)) * (0.5 + sm3FamSpillRange / 100.0), 0.0, 1.0);
        q_c = mix(q_c, sm3FamDespillColor.rgb * max(sm3_lum(q_c), 0.02),
                  q_excess * sm3FamDespill / 100.0);
    }
    q_a = pow(clamp((q_a - 0.5) * sm3FamMatteContrast + 0.5, 0.0, 1.0),
              1.0 / max(sm3FamMatteGamma, 0.05));
    float q_edge = clamp(q_a, 0.0, 1.0) * (1.0 - clamp(q_a, 0.0, 1.0)) * 4.0;
    q_c = mix(q_c, sm3FamEdgeColor.rgb, q_edge * sm3FamEdgeColorAmt / 100.0);
    q_c = mix(q_c, vec3(sm3_lum(q_c)), q_edge * sm3FamFringeClean / 100.0);
    q_a = mix(q_a, step(0.5, q_a), sm3FamCoreHard / 100.0);
}

vec4 sm3_post(vec4 q_premul, vec2 q_uv) {
    // Section toggles only gate UI visibility (visible_if); the controls
    // themselves stay live so presets/expressions keep working.
    float q_ui = sm3ShowMask + sm3ShowColor + sm3ShowDetail + sm3ShowAnim
               + sm3ShowAlpha + sm3ShowFamily;
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    q_c *= 1.0 + q_ui * 0.0;
    if (sm3Background_connected) {
        vec4 q_bg_p = textureLod(sm3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * sm3BgBrightness;
        float q_bk = clamp(q_bg_p.a, 0.0, 1.0) * sm3BgOpacity / 100.0;
        int q_bm = int(floor(sm3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a, 0.0, 1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0)) * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    q_c = (q_c - sm3BlackPoint) / max(sm3WhitePoint - sm3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(sm3GammaR, 0.05), 1.0 / max(sm3GammaG, 0.05), 1.0 / max(sm3GammaB, 0.05)));
    q_c = q_c * vec3(sm3GainR, sm3GainG, sm3GainB) + vec3(sm3LiftR, sm3LiftG, sm3LiftB);
    float q_l0 = sm3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (sm3Vibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, sm3ShadowTint.rgb * max(q_l0, 0.05), q_sh * sm3ShadowTintAmt / 100.0);
    q_c = mix(q_c, sm3HighTint.rgb * max(q_l0, 0.05), q_hi * sm3HighTintAmt / 100.0);
    q_c = max((q_c - 0.18) * sm3MidContrast + 0.18, vec3(0.0));
    if (sm3SoftClip > 0.001) {
        float q_k = 1.0 - sm3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    if (abs(sm3Sharpen) > 0.01 || abs(sm3Clarity) > 0.01 || abs(sm3Texture) > 0.01
        || sm3EdgeDarken > 0.01 || sm3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(sm3SharpenRadius, 0.25)));
        float q_c0 = sm3_lum(q_src);
        float q_bl = 0.25 * (sm3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (sm3Sharpen / 100.0 + sm3Texture / 200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (sm3Clarity / 200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * sm3EdgeDarken / 100.0 * 0.6;
        q_c += q_edge * sm3EdgeLighten / 100.0 * 0.35;
    }
    if (sm3GlowAmt > 0.01 || sm3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * sm3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - sm3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * sm3GlowTint.rgb * (sm3GlowAmt / 100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (sm3Halation / 100.0);
    }
    if (sm3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(sm3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(sm3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r / q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b / q_b.a : q_b.b, q_k);
    }
    sm3_family(q_c, q_a, q_uv, q_src);
    if (sm3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(sm3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(sm3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t * 0.37), fx_hash(q_gp + 47.3 + q_t * 0.37),
                         fx_hash(q_gp + 23.9 + q_t * 0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, sm3GrainColor / 100.0) * (sm3GrainAmt / 100.0) * 0.35;
    }
    if (sm3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * sm3FlickerSpeed), float(sm3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * sm3Flicker / 100.0;
    }
    if (sm3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * sm3PulseSpeed * 6.2831853 + sm3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * sm3Pulse / 200.0;
    }
    if (sm3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(sm3VigRadius, sm3VigRadius - max(sm3VigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, sm3VigAmt / 100.0);
    }
    q_a = pow(clamp(q_a * sm3AlphaGain, 0.0, 1.0), 1.0 / max(sm3AlphaGamma, 0.05));
    if (abs(sm3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(sm3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).a);
        float q_target = sm3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na);
        q_a = clamp(mix(q_a, q_target, clamp(abs(sm3AlphaChoke) / 32.0, 0.0, 1.0)), 0.0, 1.0);
    }
    if (sm3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a, 0.001), sm3PremultFix / 100.0);
    float q_mixk = sm3Mix / 100.0;
    if (sm3Matte_connected) {
        float q_mv = sm3_matte_val(textureLod(sm3Matte, q_uv, 0.0));
        if (sm3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (sm3MatteFeather > 0.01 || abs(sm3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(sm3MatteFeather, abs(sm3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(0.0, q_e.y), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(0.0, q_e.y), 0.0)));
            q_mv = mix(q_mv, q_avg, clamp(sm3MatteFeather / 100.0, 0.0, 1.0));
            q_mv = clamp(q_mv + sm3MatteChoke / 100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(sm3CombineMasks + 0.5));
        float q_gate = q_cm == 0 ? clamp(q_mv * 1.5, 0.0, 1.0)
                     : q_cm == 1 ? q_mv * q_mv
                     : q_cm == 2 ? q_mv : abs(q_mv - 0.5) * 2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(sm3MatteOpacity, 0.0, 1.0);
    }
    vec3 q_blended = fx_blend(max(q_src, vec3(0.0)), max(q_c, vec3(0.0)), sm3BlendMode);
    vec3 q_rgb = mix(max(q_src, vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * sm3Opacity / 100.0;
    return vec4(max(q_rgb, vec3(0.0)) * q_out_a, q_out_a);
}

vec4 aurea_main(vec2 uv) { return sm3_post(sm3_core(uv), uv); }
