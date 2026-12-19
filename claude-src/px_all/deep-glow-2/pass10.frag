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

// ---- own finishing helpers (neutral at defaults) ----
vec3 px_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 px_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float px_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 2.0;
    if (q_i == 4) return 4.0;
    if (q_i == 5) return 5.0;
    if (q_i == 6) return 8.0;
    if (q_i == 7) return 7.0;
    return 0.0;
}
// Grade + grain + vignette, then blend/mix with the original layer.
vec4 px_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = px_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = px_sat(q_rgb, q_vib);
    q_rgb = px_hue(q_rgb, finHue);
    q_rgb *= vec3(1.0 + finTemperature / 250.0, 1.0, 1.0 - finTemperature / 250.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25)) + float(grainSeed) * 13.7;
        float q_g = fx_hash(q_gp) - 0.5;
        q_rgb += q_g * (grainAmount / 100.0) * 0.35 * q_c.a;
    }
    if (abs(vignetteAmount) > 0.01) {
        vec2 q_d = q_uv - vec2(0.5);
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.25 + vignetteSoftness / 100.0, length(q_d));
        q_rgb *= 1.0 - (vignetteAmount / 100.0) * q_v * 0.85;
    }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), q_c.a));
    float q_mix = clamp(masterMix / 100.0, 0.0, 1.0);
    if (q_mix >= 0.999 && blendOriginal < 0.5) return q_out;
    vec4 q_orig = fx_src(q_uv);
    vec4 q_blended = fx_composite(q_out, q_orig, px_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float px_ease(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    if (q_m == 3) return q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_m == 4) return q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0);
    if (q_m == 5) return 1.0 - pow(1.0 - q_t, 3.0);
    if (q_m == 6) return pow(q_t, 3.0);
    return q_t;
}
float px_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    if (q_m == 0) return q_s.r;
    if (q_m == 1) return q_s.g;
    if (q_m == 2) return q_s.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_s.rgb);
    vec3 q_h = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    if (q_m == 5) return q_h.x;
    if (q_m == 6) return q_h.y;
    return q_h.z;
}

// Soft-knee excess over threshold (own maths): quadratic knee below/above
// the threshold, linear excess above it. Scaling colour by excess/key keeps
// the highlight hue/saturation instead of greying it toward white.
float px_excess(float q_key, float q_thr, float q_knee) {
    float q_k = max(q_knee, 0.001);
    float q_x = q_key - q_thr;
    float q_soft = clamp((q_x + q_k) / (2.0 * q_k), 0.0, 1.0);
    return max(max(q_x, q_soft * q_soft * q_k - q_k * 0.5 + q_x * q_soft), 0.0);
}
float px_karis(vec3 q_c) { return 1.0 / (1.0 + fx_luma(max(q_c, vec3(0.0)))); }
// Karis-weighted tent gather of the source: kills single-pixel fireflies
// before the pyramid so highlights bloom as smooth energy, not sparkle noise.
vec4 px_tent_src(vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(q_r));
    vec4 q_c = fx_src(q_uv);
    vec4 q_sum = q_c * 4.0 * px_karis(q_c.rgb);
    float q_w = 4.0 * px_karis(q_c.rgb);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0, q_i < 2 ? 1.0 : -1.0);
        vec4 q_s = fx_src(q_uv + q_d * q_o);
        float q_kw = px_karis(q_s.rgb);
        q_sum += q_s * q_kw; q_w += q_kw;
    }
    return q_sum / max(q_w, 1e-5);
}
// Tent upsample of a pyramid level (smooths the coarse texel grid).
vec4 px_tent(sampler2D q_s, vec2 q_uv, float q_r) {
    vec2 q_o = fx_uv(vec2(max(q_r, 0.5)));
    vec4 q_sum = textureLod(q_s, q_uv, 0.0) * 0.5;
    q_sum += (textureLod(q_s, q_uv + vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv - vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv + vec2(0.0, q_o.y), 0.0)
            + textureLod(q_s, q_uv - vec2(0.0, q_o.y), 0.0)) * 0.125;
    return q_sum;
}
// Hue-preserving soft clip: roll the glow luminance off, keep its colour.
vec3 px_rolloff(vec3 q_c, float q_roll) {
    float q_l = fx_luma(q_c);
    return q_c / (1.0 + q_l * q_roll);
}

vec4 v3_core(vec2 uv) {
    vec4 q_src = fx_src(uv);
    // Octave weights: bright core falling to a long tail; Spread tilts the
    // balance (33 = promo balance), Core/Halo Boost trim the end octaves.
    float q_spread = (spread / 100.0 - 0.33) * 1.7;
    vec2 q_ca_dir = (uv - caCenter) * aurea.region.zw;
    q_ca_dir = q_ca_dir / max(length(q_ca_dir), 1.0);
    float q_ca = (0.55 + chromaticAberration * 0.30)
               * clamp(radius / 150.0, 0.6, 1.8);
    vec3 q_glow = vec3(0.0);
    float q_ga = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        float q_w = exp2(q_spread * (float(q_k) - 1.5))
                  * (q_k == 0 ? 1.00 : q_k == 1 ? 0.85 : q_k == 2 ? 0.70 : 0.60);
        if (q_k == 0) q_w *= coreBoost / 100.0;
        if (q_k == 3) q_w *= haloBoost / 100.0;
        vec3 q_wvec = vec3(q_w);
        // Tent radius capped near the level's texel size (2/4/8/8 px at
        // scales .5/.25/.125/.125): a wider cross-tent comb-samples the
        // coarse level and punches holes in the halo.
        float q_tent_r = clamp(radius * (q_k == 0 ? 0.010 : q_k == 1 ? 0.026
                                     : q_k == 2 ? 0.062 : 0.145), 1.5,
                               q_k == 0 ? 2.5 : q_k == 1 ? 5.0 : 9.0);
        vec2 q_o = fx_uv(q_ca_dir * q_ca * (0.45 + 0.55 * float(q_k) / 3.0));
        vec4 q_lv;
        if (q_k == 0) { q_lv = px_tent(dgL0, uv, q_tent_r);
            q_lv.r = mix(q_lv.r, textureLod(dgL0, uv + q_o, 0.0).r, 0.65);
            q_lv.b = mix(q_lv.b, textureLod(dgL0, uv - q_o, 0.0).b, 0.65); }
        else if (q_k == 1) { q_lv = px_tent(dgL1, uv, q_tent_r);
            q_lv.r = mix(q_lv.r, textureLod(dgL1, uv + q_o, 0.0).r, 0.65);
            q_lv.b = mix(q_lv.b, textureLod(dgL1, uv - q_o, 0.0).b, 0.65); }
        else if (q_k == 2) { q_lv = px_tent(dgL2, uv, q_tent_r);
            q_lv.r = mix(q_lv.r, textureLod(dgL2, uv + q_o, 0.0).r, 0.65);
            q_lv.b = mix(q_lv.b, textureLod(dgL2, uv - q_o, 0.0).b, 0.65); }
        else { q_lv = px_tent(dgL3, uv, q_tent_r);
            q_lv.r = mix(q_lv.r, textureLod(dgL3, uv + q_o, 0.0).r, 0.65);
            q_lv.b = mix(q_lv.b, textureLod(dgL3, uv - q_o, 0.0).b, 0.65); }
        
        // RGB radius multipliers shift each channel's energy between octaves:
        // >1 pushes that channel toward the wide levels (larger glow).
        q_wvec *= pow(vec3(clamp(rgbMultR, 0.1, 4.0), clamp(rgbMultG, 0.1, 4.0),
                           clamp(rgbMultB, 0.1, 4.0)),
                      vec3((float(q_k) - 1.5) * 0.55));
        if (multicolorOn > 0.5) {
            vec3 q_tint = mix(fx_lin(multicolorInner.rgb), fx_lin(multicolorOuter.rgb),
                              float(q_k) / 3.0);
            float q_ll = fx_luma(q_lv.rgb);
            q_lv.rgb = mix(q_lv.rgb, q_tint * q_ll * 2.4, 0.85);
        }
        if (dirtAmount > 0.01) {
            float q_dirt;
            if (dirtLayer_connected) {
                q_dirt = fx_luma(fx_straight(textureLod(dirtLayer, uv, 0.0)).rgb);
            } else {
                vec2 q_dp = fx_px(uv) / 90.0 + dirtSpecks * 0.731;
                q_dirt = fx_fbm(q_dp, 4) * 0.7
                       + step(0.93, fx_hash(floor(q_dp * 3.0))) * dirtSpecks / 100.0;
            }
            // Lens dirt mostly modulates the wide halo, not the core.
            q_lv.rgb *= 1.0 + (q_dirt - 0.45) * (dirtAmount / 100.0) * 1.6
                        * (0.25 + 0.75 * float(q_k) / 3.0);
        }
        q_glow += max(q_lv.rgb, vec3(0.0)) * q_wvec;
        q_ga += q_lv.a * q_w;
    }
    q_ga = clamp(q_ga * 0.55, 0.0, 1.0);
    float q_gain = pow(max(exp2(exposure) * (intensity / 100.0), 0.0),
                       1.0) * 0.34;
    q_glow *= q_gain;
    
    
    
    if (irisAmount > 0.01 && irisLayer_connected) {
        vec3 q_iris = fx_straight(textureLod(irisLayer, uv, 0.0)).rgb;
        float q_il = fx_luma(q_glow);
        q_glow = mix(q_glow, q_iris * q_il * 2.2, clamp(irisAmount / 100.0, 0.0, 1.0));
    }
    // Tonemapping as highlight rolloff only (shadows/halo untouched).
    int q_tmm = int(floor(tonemapMode + 0.5));
    if (q_tmm > 0) {
        vec3 q_x = q_glow * 1.35;
        vec3 q_tm = q_x;
        if (q_tmm == 1) q_tm = q_x / (1.0 + q_x);
        if (q_tmm == 2) q_tm = clamp((q_x * (2.51 * q_x + 0.03)) /
                                    (q_x * (2.43 * q_x + 0.59) + 0.14), 0.0, 1.0);
        if (q_tmm == 3) q_tm = 1.0 - exp(-q_x);
        if (q_tmm == 4) q_tm = clamp(q_x, 0.0, 1.0);
        float q_amt = clamp(tonemapAmount / 100.0, 0.0, 1.0)
                    * smoothstep(0.25, 1.10, fx_luma(q_glow));
        q_glow = mix(q_glow, q_tm, q_amt);
    }
    if (tintAmount > 0.01) {
        vec3 q_tint = fx_lin(tintColor.rgb);
        int q_tm2 = int(floor(tintMode + 0.5));
        float q_l = fx_luma(q_glow);
        vec3 q_tinted = q_tint * q_l * 2.4;
        if (q_tm2 == 1) q_tinted = q_glow * q_tint * 2.2;
        if (q_tm2 == 2) q_tinted = mix(q_glow, q_tint * max(q_l, 0.15),
                                       clamp(q_l, 0.0, 1.0));
        q_glow = mix(q_glow, q_tinted, clamp(tintAmount / 100.0, 0.0, 1.0));
    }
    if (gammaCorrection > 0.5) {
        // Gamma shapes the halo falloff (higher = lifted, dreamier tail),
        // neutral at 2.2 instead of washing the whole glow out.
        float q_ge = pow(2.2 / max(gammaValue, 0.1), 0.35);
        q_glow = pow(max(q_glow, vec3(0.0)), vec3(q_ge));
    }
    // Saturation preservation: faint halo keeps its colour, core stays clean.
    float q_gl = fx_luma(q_glow);
    q_glow = px_sat(q_glow, 1.0 + 0.24 * (1.0 - clamp(q_gl, 0.0, 1.0)));
    q_glow = px_rolloff(q_glow, smoothBlending > 0.5 ? 0.20 : 0.05);
    q_glow *= glowOpacity / 100.0;
    // Premultiplied composite (SDK soft-glow / Optical Flares pattern):
    // q_glow is already premultiplied energy (blurred premultiplied
    // extract), so it is added to the premultiplied base and alpha
    // expands by the glow's own coverage. The old straight-alpha screen
    // + fx_out multiplied the halo by its alpha a second time (halo fell
    // off quadratically, corners cut into a blob), the blurred-alpha
    // q_ga ran ~2.6x the glow rgb at the edge so the halo was a
    // semi-opaque grey veil occluding the background, and the
    // smoothBlending rolloff on the composite greyed the white core.
    float q_glow_a = clamp(max(q_glow.r, max(q_glow.g, q_glow.b)), 0.0, 1.0);
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) return px_finish(vec4(max(q_glow, vec3(0.0)), q_glow_a), uv);
    if (q_view == 2) return px_finish(textureLod(dgE, uv, 0.0), uv);
    vec4 q_base = q_src * (sourceOpacity / 100.0);
    vec3 q_comp;
    int q_bm = int(floor(blendMode + 0.5));
    if (q_bm == 1) q_comp = q_base.rgb + q_glow;
    else if (q_bm == 2) q_comp = max(q_base.rgb, q_glow);
    else q_comp = q_base.rgb + q_glow * (1.0 - clamp(q_base.rgb, 0.0, 1.0));
    float q_alpha = q_base.a;
    int q_am = int(floor(glowAlphaMode + 0.5));
    if (q_am == 0) q_alpha = clamp(q_base.a + q_glow_a * (1.0 - q_base.a),
                                   0.0, 1.0);
    if (q_am == 2) q_alpha = clamp(max(q_base.a, q_glow_a), 0.0, 1.0);
    vec4 q_out = vec4(max(q_comp, vec3(0.0)), q_alpha);
    if (ditherAmount > 0.01) {
        float q_d = (fx_hash(floor(fx_px(uv)) + float(ditherSeed)) - 0.5)
                  * (ditherAmount / 100.0) / 255.0 * 2.0;
        q_out.rgb += q_d * q_out.a;
    }
    return px_finish(q_out, uv);
}

// ---- V3 extension pipeline (own maths, neutral defaults) ----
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

vec2 v3_xform_uv(vec2 q_uv){
    vec2 q_p = q_uv - vec2(v3AnchorX, v3AnchorY);
    float q_ar = aurea.region.z / max(aurea.region.w, 1.0);
    q_p.x *= q_ar;
    float q_ca = cos(-v3Rot * 0.0174533), q_sa = sin(-v3Rot * 0.0174533);
    q_p = mat2(q_ca, -q_sa, q_sa, q_ca) * q_p;
    q_p /= vec2(max(v3ScaleX,1.0)/100.0, max(v3ScaleY,1.0)/100.0);
    int q_fl = int(floor(v3Flip + 0.5));
    if (q_fl == 1 || q_fl == 3) q_p.x = -q_p.x;
    if (q_fl == 2 || q_fl == 3) q_p.y = -q_p.y;
    q_p.x /= q_ar;
    q_p += vec2(v3AnchorX, v3AnchorY);
    q_p -= fx_uv(vec2(v3OffX, v3OffY));
    int q_em = int(floor(v3EdgeMode + 0.5));
    if (q_em == 1) q_p = clamp(q_p, 0.0, 1.0);
    else if (q_em == 2) q_p = fract(q_p);
    else if (q_em == 3) q_p = 1.0 - abs(1.0 - mod(q_p, 2.0));
    return q_p;
}
vec4 v3_light_view(vec4 q_out, vec2 q_uv){
    vec3 q_c = q_out.a > 0.001 ? q_out.rgb / q_out.a : q_out.rgb;
    float q_a = q_out.a;
    if (v3LightAmt > 0.01 || abs(v3Ambient - 100.0) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_lx = v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb);
        float q_ly = v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb);
        vec3 q_n = normalize(vec3(-q_lx * v3BumpScale * 8.0, q_ly * v3BumpScale * 8.0, 1.0));
        float q_ang = v3LightAngle * 0.0174533;
        vec3 q_ld = normalize(vec3(cos(q_ang), -sin(q_ang), max(v3LightHeight,0.05)));
        float q_diff = max(dot(q_n, q_ld), 0.0);
        vec3 q_h = normalize(q_ld + vec3(0.0,0.0,1.0));
        float q_spec = pow(max(dot(q_n, q_h), 0.0), v3SpecPower);
        float q_k = v3LightAmt / 100.0;
        q_c *= (v3Ambient/100.0) * mix(1.0, 0.35 + 0.85*q_diff, clamp(q_k,0.0,1.0));
        q_c += v3LightColor.rgb * q_spec * (v3Specular/100.0) * q_k;
        q_c = mix(q_c, q_c * v3LightColor.rgb * 1.6, clamp(q_k,0.0,1.0)*0.35);
    }
    if (v3Dither > 0.01) {
        float q_d = (fx_hash(floor(fx_px(q_uv)) + float(v3Seed)) - 0.5) / 255.0;
        q_c += q_d * (v3Dither/100.0) * (1.0 + v3Quality);
    }
    if (v3ClampHi > 0.001) q_c = min(q_c, vec3(1.0 - v3ClampHi*0.5 + v3ClampHi*0.5));
    if (v3ClampLo > 0.001) q_c = max(q_c, vec3(v3ClampLo * 0.25));
    int q_vm = int(floor(v3ViewMode + 0.5));
    vec4 q_src = textureLod(aurea_source, q_uv, 0.0);
    if (q_vm == 1) return q_src;
    if (q_vm == 2) return vec4(vec3(q_a), 1.0);
    if (q_vm == 3) { float q_l = v3_lum(q_c); return vec4(vec3(q_l), 1.0); }
    if (q_vm == 4 && q_uv.x > v3SplitPos) return q_src;
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}

vec4 aurea_main(vec2 uv){ return v3_light_view(sx_v3_post(v3_core(v3_xform_uv(uv)), uv), uv); }
