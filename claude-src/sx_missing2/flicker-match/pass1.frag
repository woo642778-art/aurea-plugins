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

vec2 b3_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(max(q_px, 0.25)));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb)
              - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb)
              - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
float b3_edge(vec2 q_uv, float q_px) { return length(b3_grad(q_uv, q_px)); }
vec4 b3_blurS(vec2 q_uv, float q_rad, int q_taps) {
    return fx_straight(fx_blur_src(q_uv, q_rad, q_taps));
}
vec4 b3_histS(vec2 q_uv) {
#ifdef AUREA_HISTORY
    return fx_straight(textureLod(aurea_history, q_uv, 0.0));
#else
    return sx_srcS(q_uv);
#endif
}
vec3 b3_hueRot(vec3 q_c, float q_ang) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float b3_gate(float q_e, float q_thr, float q_soft) {
    return smoothstep(q_thr, q_thr + max(q_soft, 0.001), q_e);
}
#define B3_MATCH 1
#define B3_COLOR 0
#define B3_MATTE 0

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
    vec4 q_src = sx_srcS(uv);
    vec4 q_hist = useHistory > 0.5 ? b3_histS(uv) : q_src;
    vec4 q_localSrc = b3_blurS(uv, localRadius, 16);
    // local average of history via offset history taps
    vec4 q_localHist = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 12.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * localRadius * sqrt(q_t));
        float q_w = exp(-2.0 * q_t);
        q_localHist += (useHistory > 0.5 ? b3_histS(uv + q_off)
                                         : sx_srcS(uv + q_off)) * q_w;
        q_ws += q_w;
    }
    q_localHist /= max(q_ws, 1e-5);
    int q_refMode = int(floor(referenceMode + 0.5));
    vec4 q_ref = q_hist;
    if (q_refMode == 1) q_ref = mix(q_hist, q_localHist, temporalAmt * 0.6);
    else if (q_refMode == 2) q_ref = q_localHist;
    else if (q_refMode == 3) {
#if B3_MATTE
        if (flickMatte_connected)
            q_ref = fx_straight(textureLod(flickMatte, uv, 0.0));
        else
#endif
            q_ref = q_localHist;
    }
    // flicker vs motion discrimination
    float q_diff = abs(sx_lum(q_src.rgb) - sx_lum(q_hist.rgb));
    float q_flickerK = smoothstep(threshold, threshold + 0.03, q_diff);
    float q_motionK = smoothstep(motionThresh, motionThresh + 0.25, q_diff);
    float q_k = amount * historyMix * adaptSpeed
              * mix(1.0, q_flickerK, 0.75)
              * (1.0 - q_motionK * motionProtect);
#if B3_MATCH
    q_k = clamp(q_k * 1.35 + amount * 0.18, 0.0, 1.0);  // matching is assertive
#else
    q_k *= mix(0.35, 1.0, temporalAmt);                  // removal is gentle
#endif
    // correction gains: local-average ratio (stable) blended with per-pixel
    vec3 q_gainLocal = (q_localHist.rgb + 0.02) / (q_localSrc.rgb + 0.02);
    vec3 q_gainPixel = (q_ref.rgb + 0.02) / (q_src.rgb + 0.02);
    vec3 q_gain = mix(q_gainLocal, q_gainPixel, 0.35);
    float q_gainL = (sx_lum(q_ref.rgb) + 0.02) / (sx_lum(q_src.rgb) + 0.02);
    q_gainL = mix((sx_lum(q_localHist.rgb) + 0.02) / (sx_lum(q_localSrc.rgb) + 0.02),
                  q_gainL, 0.35);
    float q_maxG = max(maxCorrection, 1.0);
#if B3_COLOR
    vec3 q_g = clamp(q_gain, vec3(1.0 / q_maxG), vec3(q_maxG));
    vec3 q_corrected = q_src.rgb * mix(vec3(1.0), q_g, vec3(q_k));
#else
    float q_g = clamp(q_gainL, 1.0 / q_maxG, q_maxG);
    vec3 q_corrected = q_src.rgb * mix(1.0, q_g, q_k);
#endif
    // black / white / gamma matching
    vec3 q_stretched = clamp((q_corrected - blackLevel)
                             / max(whiteLevel - blackLevel, 0.05), 0.0, 4.0);
    q_stretched = pow(max(q_stretched, vec3(0.0)), vec3(1.0 / max(gammaMatch, 0.05)));
#if B3_MATCH
    q_corrected = mix(q_corrected, q_stretched, amount * 0.8);
#else
    q_corrected = mix(q_corrected, q_stretched, amount * 0.3);
#endif
    // saturation / hue toward reference
    vec3 q_hsvC = fx_rgb2hsv(max(q_corrected, vec3(0.0)));
    vec3 q_hsvR = fx_rgb2hsv(max(q_ref.rgb, vec3(0.0)));
    float q_hueDiff = fract(q_hsvR.x - q_hsvC.x + 0.5) - 0.5;
    q_hsvC.x = fract(q_hsvC.x + q_hueDiff * hueMatch * q_k);
    q_hsvC.y = mix(q_hsvC.y, q_hsvR.y, satMatch * q_k * 0.8);
    q_corrected = fx_hsv2rgb(q_hsvC);
    // restore fine detail that temporal smoothing would wash out
    vec3 q_hp = q_src.rgb - q_localSrc.rgb;
    q_corrected += q_hp * detailProtect * q_k * 0.7;
    float q_alpha = q_src.a;
#if B3_MATTE
    float q_matte = 1.0;
    if (flickMatte_connected) {
        vec4 q_m = fx_straight(textureLod(flickMatte, uv, 0.0));
        if (flickMatteBlur > 0.05) {
            vec2 q_o = fx_uv(vec2(flickMatteBlur));
            q_m = (q_m + fx_straight(textureLod(flickMatte, uv + vec2(q_o.x, 0.0), 0.0))
                       + fx_straight(textureLod(flickMatte, uv - vec2(q_o.x, 0.0), 0.0))
                       + fx_straight(textureLod(flickMatte, uv + vec2(0.0, q_o.y), 0.0))
                       + fx_straight(textureLod(flickMatte, uv - vec2(0.0, q_o.y), 0.0)))
                  * 0.2;
        }
        int q_mu = int(floor(flickMatteUse + 0.5));
        q_matte = q_mu == 0 ? sx_lum(q_m.rgb) : q_mu == 1 ? q_m.a
                : q_mu == 2 ? q_m.r : q_mu == 3 ? q_m.g : q_m.b;
        if (flickMatteInvert > 0.5) q_matte = 1.0 - q_matte;
        q_matte = clamp(q_matte, 0.0, 1.0);
    }
    float q_gate = mix(outsideAmt, 1.0, q_matte);
    q_corrected = mix(q_src.rgb, q_corrected, q_gate);
    q_alpha = mix(q_src.a, mix(q_src.a, q_ref.a, alphaMatch * q_k), q_gate);
#endif
    if (showDiff > 0.5) {
        vec3 q_d = abs(q_src.rgb - q_hist.rgb) * diffGain;
        return sx_maskMix(fx_out(vec4(q_d, 1.0)), uv);
    }
    return sx_maskMix(fx_out(vec4(max(q_corrected, vec3(0.0)),
                                  clamp(q_alpha, 0.0, 1.0))), uv);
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
