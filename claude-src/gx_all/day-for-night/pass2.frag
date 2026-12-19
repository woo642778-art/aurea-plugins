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

vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    float q_t = aurea.time.x;
    vec4 q_blur = fx_straight(fx_blur_tex(fxa, uv, lightGlowRadius, 24));
    vec3 q_src = q_orig.rgb;
    float q_luma = fx_luma(q_src);
    // sky mask: bright + above horizon + bluish
    float q_hor = horizonY * 0.01;
    float q_posMask = 1.0 - smoothstep(q_hor - skySoftness * 0.01,
                                       q_hor + skySoftness * 0.004, uv.y);
    float q_lumaMask = smoothstep(0.18, 0.75, q_luma);
    float q_blueMask = clamp((q_src.b - q_src.r) * 2.2 + 0.45, 0.0, 1.0);
    float q_sky = q_posMask * mix(1.0, q_lumaMask * (0.45 + 0.55 * q_blueMask),
                                  skyLumaBias * 0.01);
    // exposure + moonlight grade
    vec3 q_col = q_src * exp2(exposureStops);
    float q_scot = scotopicAmt * 0.01;
    float q_rod = dot(q_col, vec3(0.10, 0.55, 0.35)); // rod-weighted luma
    q_col = mix(q_col, vec3(q_rod) * vec3(0.75, 0.95, 1.25),
                q_scot * (1.0 - smoothstep(0.0, 0.35, q_luma)));
    q_col = gx_sat(q_col, saturation * 0.01);
    q_col *= mix(vec3(1.0), moonlightColor.rgb * 2.2, moonlightAmt * 0.01 * 0.55);
    q_col *= vec3(1.0 - blueShift * 0.0022, 1.0 - blueShift * 0.0006,
                  1.0 + blueShift * 0.0026);
    q_col = gx_contrast(q_col, contrastAmt * 0.01);
    q_col = pow(max(q_col, vec3(0.0)), vec3(gammaAmt));
    q_col += vec3(0.012, 0.018, 0.035) * blackLevel * 0.1;
    // three-way tint
    float q_l2 = clamp(fx_luma(q_col) * 2.4, 0.0, 1.0);
    vec3 q_tint = mix(shadowTint.rgb, midTint.rgb, smoothstep(0.0, 0.55, q_l2));
    q_tint = mix(q_tint, highlightTint.rgb, smoothstep(0.5, 1.0, q_l2));
    q_col = mix(q_col, q_col * q_tint * 2.6, tintBalance * 0.01 * 0.6);
    // sky replacement darkening
    vec3 q_skyCol = skyColor.rgb * (0.55 + 0.45 * (1.0 - uv.y));
    q_col = mix(q_col, q_skyCol + q_col * 0.22, q_sky * skyDarken * 0.01);
    // practical lights: warm bright areas survive the night
    float q_warm = clamp((q_src.r - q_src.b) * 2.6 + 0.25, 0.0, 1.0);
    float q_prac = smoothstep(practicalThresh * 0.01,
                              practicalThresh * 0.01 + 0.22, q_luma)
                 * mix(0.35, 1.0, q_warm);
    vec3 q_pracCol = q_src * mix(vec3(1.0), practicalColor.rgb * 2.0, 0.55);
    q_col = mix(q_col, q_pracCol * 0.9, clamp(q_prac * practicalAmt * 0.01, 0.0, 1.0));
    // glow from blurred highlights
    float q_glowMask = smoothstep(practicalThresh * 0.008, 0.95, fx_luma(q_blur.rgb));
    q_col += q_blur.rgb * q_glowMask * lightGlow * 0.01 * 0.55
           * mix(vec3(1.0), practicalColor.rgb * 1.8, 0.5);
    // clarity (unsharp against half-res blur) + shadow softness
    q_col += (q_src * exp2(exposureStops) - q_blur.rgb * exp2(exposureStops))
           * clarityAmt * 0.01 * 0.8;
    q_col = mix(q_col, q_blur.rgb * exp2(exposureStops) * moonlightColor.rgb * 2.0,
                softnessAmt * 0.01 * (1.0 - smoothstep(0.0, 0.3, q_luma)) * 0.45);
    // highlight rolloff
    float q_roll = highlightRolloff * 0.01;
    q_col = q_col / (1.0 + max(q_col - (1.0 - q_roll * 0.55), vec3(0.0)) * q_roll * 1.6);
    // stars in the sky mask
    if (starAmt > 0.1) {
        vec2 q_sp = uv * vec2(q_aspect, 1.0) * (30.0 + starDensity * 0.9) + seed * 3.1;
        vec2 q_cell = floor(q_sp);
        vec2 q_h = fx_hash2(q_cell);
        float q_sd = length(fract(q_sp) - q_h);
        float q_star = smoothstep(0.09, 0.0, q_sd) * step(0.86, q_h.x)
                     * (0.5 + 0.5 * pow(q_h.y, 3.0) * 2.0);
        float q_tw = 1.0 - starTwinkle * 0.01 * 0.6
                   * (0.5 + 0.5 * sin(q_t * 2.4 + q_h.x * 50.0));
        q_col += vec3(0.85, 0.9, 1.0) * q_star * q_tw * starAmt * 0.01
               * q_sky * skyDarken * 0.01;
    }
    // moon disc + glow
    if (moonAmt > 0.1) {
        vec2 q_md = (uv - moonPos) * vec2(q_aspect, 1.0);
        float q_mr = moonSize * 0.01;
        float q_disc = 1.0 - smoothstep(q_mr * 0.92, q_mr, length(q_md));
        float q_maria = fx_fbm(uv * 60.0 + seed, 3);
        vec3 q_moonCol = vec3(0.92, 0.95, 1.0) * (0.72 + q_maria * 0.4);
        float q_mglow = exp(-length(q_md) / max(q_mr * 4.0, 0.01)) * moonGlow * 0.01;
        q_col += moonlightColor.rgb * q_mglow * 0.35 * moonAmt * 0.01;
        q_col = mix(q_col, q_moonCol, q_disc * clamp(moonAmt * 0.01, 0.0, 1.0)
                    * max(q_sky, 0.35));
    }
    // ground fog
    if (fogAmt > 0.1) {
        float q_fogBand = smoothstep(1.0 - fogHeight * 0.01, 1.02, uv.y);
        float q_fogTex = fx_fbm(vec2(uv.x * 5.0 + q_t * fogDrift, uv.y * 9.0) + seed, 4);
        float q_fog = q_fogBand * clamp(q_fogTex * 1.5 - 0.25, 0.0, 1.0) * fogAmt * 0.01;
        q_col = mix(q_col, fogColor.rgb * 0.8, clamp(q_fog, 0.0, 0.85));
    }
    if (grainAmt > 0.1) {
        float q_g = fx_hash(floor(uv * q_res) + floor(aurea.time.y) * 0.53 + seed) - 0.5;
        q_col += q_g * grainAmt * 0.01 * 0.10 * (1.25 - clamp(q_luma, 0.0, 1.0));
    }
    vec3 q_final = mix(q_src, max(q_col, vec3(0.0)), nightAmount * 0.01);
    return fx_out(gx_finish(vec4(q_final, q_orig.a), q_orig, uv));
}
