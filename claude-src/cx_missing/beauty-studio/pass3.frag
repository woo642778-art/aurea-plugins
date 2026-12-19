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

vec4 v3_core_main(vec2 uv) {
    vec4 q_core = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_core);
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 32));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
#ifdef AUREA_HISTORY
    // Temporal stabilisation vs previous frame result, motion-gated.
    vec4 q_hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    vec3 q_d = q_c.rgb - q_hist.rgb;
    float q_gate = exp(-dot(q_d, q_d) * 90.0) * step(0.02, q_hist.a);
    q_c.rgb = mix(q_c.rgb, q_hist.rgb, 0.25 * q_gate);
#endif
    return fx_out(q_c);
}

// ===== V3 BEGIN (tools/batches/cx_v3_g0.py) =====
float v3_hue_w(float v3_h, float v3_c, float v3_w) {
    float v3_d = abs(fract(v3_h - v3_c + 0.5) - 0.5);
    return 1.0 - smoothstep(v3_w * 0.5, v3_w, v3_d);
}
vec3 v3_sat(vec3 v3_c, float v3_a) {
    float v3_l = fx_luma(v3_c);
    return max(mix(vec3(v3_l), v3_c, v3_a), vec3(0.0));
}
vec3 v3_hue_shift(vec3 v3_c, float v3_rad) {
    vec3 v3_h = fx_rgb2hsv(max(v3_c, vec3(0.0)));
    v3_h.x = fract(v3_h.x + v3_rad / 6.2831853);
    return fx_hsv2rgb(v3_h);
}
float v3_chan(vec4 v3_c, float v3_mode) {
    int v3_m = int(floor(v3_mode + 0.5));
    if (v3_m == 1) return v3_c.r; if (v3_m == 2) return v3_c.g;
    if (v3_m == 3) return v3_c.b; if (v3_m == 4) return v3_c.a;
    return fx_luma(v3_c.rgb);
}

float v3_matte_at(vec2 v3_uv) {
    vec4 v3_s = fx_straight(fx_src(v3_uv));
    int v3_m = int(floor(matteMode + 0.5));
    float v3_v = 1.0;
    if (v3_m == 1) v3_v = fx_luma(v3_s.rgb);
    else if (v3_m == 2) v3_v = v3_s.a;
    else if (v3_m == 3) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        float v3_dh = abs(fract(v3_h.x - v3_k.x + 0.5) - 0.5) * 2.0;
        v3_v = 1.0 - clamp(v3_dh * 1.6 + abs(v3_h.y - v3_k.y) * 0.8
                            + abs(v3_h.z - v3_k.z) * 0.35, 0.0, 1.0);
    }
    else if (v3_m == 4) {
        vec2 v3_dir = fx_dir(matteAngle);
        v3_v = dot(v3_uv - matteCenter, v3_dir) + 0.5;
    }
    else if (v3_m == 5) {
        vec2 v3_d = (v3_uv - matteCenter)
            * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        v3_v = 1.0 - length(v3_d) / max(matteRadius / 100.0, 0.01);
    }
    else if (v3_m == 6) v3_v = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0))).y;
    else if (v3_m == 7) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        v3_v = v3_hue_w(v3_h.x, v3_k.x, 0.34) * smoothstep(0.04, 0.3, v3_h.y);
    }
    float v3_lo = min(matteFrom, matteTo) / 100.0;
    float v3_hi = max(matteFrom, matteTo) / 100.0;
    float v3_soft = max(matteSoft / 100.0, 0.001);
    float v3_r = smoothstep(v3_lo - v3_soft, v3_lo + v3_soft, v3_v)
               * (1.0 - smoothstep(v3_hi - v3_soft, v3_hi + v3_soft, v3_v));
    if (matteMode < 0.5) v3_r = 1.0;
    return matteInvert > 0.5 ? 1.0 - v3_r : v3_r;
}

vec4 aurea_main(vec2 uv) {
    float v3_t = aurea.time.x;
    vec2 v3_tuv = uv;
    if (showAnim > 0.5 && driftAmt > 0.01) {
        float v3_evo = evoPhase + v3_t * evoSpeed;
        v3_tuv += fx_uv(vec2(sin(v3_t * driftSpeed * 6.2831853 + v3_evo),
                             cos(v3_t * driftSpeed * 5.1 + v3_evo * 1.3)) * driftAmt);
    }
    if (showXform > 0.5) {
        int v3_mir = int(floor(xformMirror + 0.5));
        if (v3_mir == 1 || v3_mir == 3) v3_tuv.x = 1.0 - v3_tuv.x;
        if (v3_mir == 2 || v3_mir == 3) v3_tuv.y = 1.0 - v3_tuv.y;
        if (v3_mir == 4) v3_tuv = abs(fract(v3_tuv) * 2.0 - 1.0);
        vec2 v3_sc = vec2(xformScale * xformScaleX, xformScale * xformScaleY) / 10000.0;
        v3_tuv = xformCenter + fx_rot(v3_tuv - xformCenter, -xformRotate)
                 / max(v3_sc, vec2(0.01))
                 - vec2(xformOffsetX, xformOffsetY) / 100.0;
    }

    vec4 v3_core = fx_straight(v3_core_main(v3_tuv));
    vec4 v3_src = fx_straight(fx_src(uv));
    vec3 v3_col = max(v3_core.rgb, vec3(0.0));
    float v3_alpha = clamp(v3_core.a, 0.0, 1.0);
    if (showMatte > 0.5) {
        float v3_m = v3_matte_at(uv);
        if (matteBlurAmt > 0.5) {
            vec2 v3_o = fx_uv(vec2(matteBlurAmt));
            v3_m = (v3_m + v3_matte_at(uv + vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv - vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv + vec2(0.0, v3_o.y))
                    + v3_matte_at(uv - vec2(0.0, v3_o.y))) / 5.0;
        }
        v3_col = mix(v3_src.rgb, v3_col, clamp(v3_m, 0.0, 1.0));
        v3_alpha = mix(v3_src.a, v3_alpha, clamp(v3_m, 0.0, 1.0));
    }
    if (showGrade > 0.5) {
        v3_col = pow(max(v3_col, vec3(0.0)),
                     vec3(1.0 / max(gammaR, 0.05), 1.0 / max(gammaG, 0.05),
                          1.0 / max(gammaB, 0.05)));
        v3_col = v3_col * vec3(gainR, gainG, gainB) / 100.0
               + vec3(liftR, liftG, liftB) / 400.0
                 * (1.0 - clamp(v3_col, 0.0, 1.0));
        v3_col = max(v3_col, vec3(0.0));
    }
    if (showHue > 0.5) {
        vec3 v3_h = fx_rgb2hsv(max(v3_col, vec3(0.0)));
        float v3_w = v3_hue_w(v3_h.x, fract(hueCenter / 6.2831853),
                              max(hueWidth / 100.0, 0.01));
        v3_h.x = fract(v3_h.x + (hueShift / 6.2831853) * v3_w);
        float v3_sat = 1.0 + (hueSat / 100.0) * v3_w;
        v3_sat += (redSat / 100.0) * v3_hue_w(v3_h.x, 0.0, 0.34);
        v3_sat += (yellowSat / 100.0) * v3_hue_w(v3_h.x, 0.167, 0.34);
        v3_sat += (greenSat / 100.0) * v3_hue_w(v3_h.x, 0.333, 0.34);
        v3_sat += (cyanSat / 100.0) * v3_hue_w(v3_h.x, 0.5, 0.34);
        v3_sat += (blueSat / 100.0) * v3_hue_w(v3_h.x, 0.667, 0.34);
        v3_sat += (magentaSat / 100.0) * v3_hue_w(v3_h.x, 0.833, 0.34);
        v3_h.y = clamp(v3_h.y * max(v3_sat, 0.0), 0.0, 1.0);
        v3_col = fx_hsv2rgb(v3_h);
    }
    if (showDetail > 0.5) {
        if (abs(clarityAmt) > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, clarityRadius, 24)).rgb;
            float v3_mid = 1.0 - abs(fx_luma(v3_src.rgb) * 2.0 - 1.0);
            v3_col += (v3_src.rgb - v3_b) * (clarityAmt / 100.0)
                    * (0.35 + 0.65 * clamp(v3_mid, 0.0, 1.0));
        }
        if (sharpenAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, sharpenRadius, 16)).rgb;
            v3_col += (v3_src.rgb - v3_b) * (sharpenAmt / 100.0);
        }
        if (denoiseAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, denoiseRadius, 24)).rgb;
            v3_col = mix(v3_col, v3_b, (denoiseAmt / 100.0) * 0.85);
        }
        if (detailGlowAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, detailGlowRadius, 24)).rgb;
            v3_col += fx_bright(vec4(v3_b, 1.0), 0.45, 0.4).rgb
                    * (detailGlowAmt / 100.0);
        }
        v3_col = max(v3_col, vec3(0.0));
    }
    if (showAnim > 0.5 && pulseAmt > 0.01) {
        float v3_p = sin((v3_t * pulseSpeed + evoPhase) * 6.2831853);
        v3_col *= 1.0 + v3_p * (pulseAmt / 100.0) * 0.5;
        v3_col = v3_hue_shift(v3_col, v3_p * (pulseAmt / 100.0) * 0.35);
    }
    if (showOutput > 0.5) {
        v3_col *= exp2(outExposure);
        if (outSoftClip > 0.01) {
            float v3_k = outSoftClip / 100.0;
            v3_col = mix(v3_col, v3_col / (v3_col + 0.35) * 1.35, v3_k);
        }
        if (outPosterize > 1.5) {
            float v3_n = outPosterize;
            v3_col = floor(clamp(v3_col, 0.0, 1.0) * (v3_n - 1.0) + 0.5)
                   / (v3_n - 1.0);
        }
        if (outDither > 0.01) {
            vec2 v3_gp = floor(fx_px(uv) / max(outDitherSize, 0.5));
            float v3_evo = evoPhase;
            v3_col += (fx_hash(v3_gp + v3_evo * 13.7) - 0.5)
                    * (outDither / 100.0) * 0.12;
        }
        vec3 v3_bl = fx_blend(v3_src.rgb, max(v3_col, vec3(0.0)), outBlendMode);
        v3_col = mix(v3_col, v3_bl, clamp(outBlendAmt / 100.0, 0.0, 1.0));
        v3_alpha = clamp(v3_alpha * outAlpha / 100.0, 0.0, 1.0);
    }
    return fx_out(vec4(max(v3_col, vec3(0.0)), clamp(v3_alpha, 0.0, 1.0)));
}
// ===== V3 END =====
