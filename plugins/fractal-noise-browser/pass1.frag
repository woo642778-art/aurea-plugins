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

vec3 sc_grade(vec3 q_c) {
    q_c = max(q_c, vec3(0.0)) * (gradeBrightness * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = (q_c - 0.18) * (gradeContrast * 0.01) + 0.18;
    float q_l = fx_luma(q_c);
    q_c = mix(vec3(q_l), q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    return max(q_c, vec3(0.0));
}
vec4 sc_finish(vec4 q_straight, vec4 q_orig, vec2 q_uv) {
    vec3 q_rgb = sc_grade(q_straight.rgb);
    float q_a = clamp(q_straight.a, 0.0, 1.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = fx_px(q_uv) / max(grainSize, 0.25);
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 17.31) - 0.5;
        q_rgb = max(q_rgb + q_g * grainAmount * 0.004 * q_a, vec3(0.0));
    }
    if (vignetteAmount > 0.01) {
        vec2 q_c = aurea_layer_uv(q_uv) - 0.5;
        float q_d = length(q_c * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0)));
        float q_v = smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.005, q_d);
        q_rgb *= mix(1.0 - vignetteAmount * 0.01, 1.0, q_v);
    }
    vec4 q_top = vec4(q_rgb, q_a);
    vec4 q_comp = fx_composite(fx_out(q_top), fx_out(q_orig), masterBlendMode);
    float q_pulse = 1.0 + sin(aurea.time.x * 6.2831853) * pulseAmount * 0.005;
    float q_mix = clamp(masterMix * 0.01 * q_pulse, 0.0, 1.0);
    return fx_out(mix(q_orig, fx_straight(q_comp), q_mix));
}
float sc_alpha_at(vec2 q_uv) { return fx_src(q_uv).a; }
vec2 sc_alpha_grad(vec2 q_uv, float q_eps_px) {
    vec2 q_e = fx_uv(vec2(q_eps_px));
    float q_x = sc_alpha_at(q_uv + vec2(q_e.x, 0.0)) - sc_alpha_at(q_uv - vec2(q_e.x, 0.0));
    float q_y = sc_alpha_at(q_uv + vec2(0.0, q_e.y)) - sc_alpha_at(q_uv - vec2(0.0, q_e.y));
    return vec2(q_x, q_y);
}

float fn_value_noise(vec2 q_p, float q_seed) {
    vec2 q_i = floor(q_p);
    vec2 q_f = fract(q_p);
    int q_nt = int(floor(noiseType + 0.5));
    if (q_nt == 0) return fx_hash(q_i + q_seed);
    vec2 q_u;
    if (q_nt == 1) q_u = q_f;
    else if (q_nt == 2) q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    else q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = fx_hash(q_i + q_seed);
    float q_b = fx_hash(q_i + vec2(1.0, 0.0) + q_seed);
    float q_c = fx_hash(q_i + vec2(0.0, 1.0) + q_seed);
    float q_d = fx_hash(q_i + vec2(1.0, 1.0) + q_seed);
    return mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y);
}
float fn_fold(float q_n, int q_type) {
    float q_v = q_n * 2.0 - 1.0;
    if (q_type == 0) return q_n;                                  // Basic
    if (q_type == 1) return 1.0 - abs(q_v);                       // Turbulent Smooth
    if (q_type == 2) return abs(q_v);                             // Turbulent Basic
    if (q_type == 3) return pow(abs(q_v), 0.55);                  // Turbulent Sharp
    if (q_type == 4) return 1.0 - pow(abs(q_v), 1.6);             // Dynamic
    if (q_type == 5) return q_n * q_n * (3.0 - 2.0 * q_n);       // Dyn Progressive
    if (q_type == 6) return 0.5 + 0.5 * sin(q_v * 4.4);           // Dynamic Twist
    if (q_type == 7) return max(q_n, 1.0 - q_n);                  // Max
    if (q_type == 8) return pow(1.0 - abs(q_v), 2.2);             // Rocky (ridged)
    if (q_type == 9) return pow(1.0 - abs(q_v), 7.0);             // Strings
    if (q_type == 10) return 0.5 + 0.5 * sin(q_n * 12.566);       // Swirly
    return pow(q_n, 1.35);                                        // Cloudy
}
float fn_fbm(vec2 q_p, float q_seed, float q_evo) {
    int q_type = int(floor(fractalType + 0.5));
    float q_amp = 1.0;
    float q_sum = 0.0;
    float q_norm = 0.0;
    vec2 q_q = q_p;
    float q_gain = clamp(subInfluence * 0.01, 0.05, 1.0);
    float q_lac = 100.0 / max(subScaling, 1.0);
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_w = clamp(complexity - float(q_i), 0.0, 1.0);
        if (q_w <= 0.001) break;
        // Evolution: drift each octave through seed space on a circle when
        // cycling, so the loop closes exactly.
        vec2 q_drift = cycleEvolution > 0.5
            ? vec2(cos(q_evo), sin(q_evo)) * cyclePeriod * 0.37
            : vec2(q_evo * 0.61, q_evo * 0.43);
        float q_n = fn_value_noise(q_q + q_drift * (0.6 + float(q_i) * 0.22),
                                   q_seed + float(q_i) * 17.31);
        q_sum += fn_fold(q_n, q_type) * q_amp * q_w;
        q_norm += q_amp * q_w;
        q_q = fx_rot(q_q * q_lac, subRotation) + (subOffset - 0.5) * 8.0;
        q_amp *= q_gain;
    }
    return q_norm > 0.001 ? q_sum / q_norm : 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_luv = aurea_layer_uv(uv);
    vec2 q_aspect = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    vec2 q_p = (q_luv - offsetTurbulence) * q_aspect;
    q_p = fx_rot(q_p, -rotation);
    vec2 q_scale = uniformScaling > 0.5
        ? vec2(scale) : vec2(scaleWidth, scaleHeight);
    q_p *= q_scale * 0.045;
    q_p.x += q_p.y * perspectiveOffset * 0.004;
    float q_evo = evolution + (animateEvolution > 0.5
        ? aurea.time.x * evolutionSpeed : 0.0);
    float q_seed = float(randomSeed) * 0.731;
    // Category character: warp / fold tweaks per browser category.
    int q_cat = int(floor(browserCategory + 0.5));
    float q_cat_w = categoryAmount * 0.01;
    float q_warp = domainWarp * 0.01;
    if (q_cat == 1) q_warp += q_cat_w * 1.1;            // Fluid
    if (q_cat == 0) q_warp += q_cat_w * 0.25;           // Atmospheric
    if (q_warp > 0.01) {
        for (int q_wi = 0; q_wi < 3; ++q_wi) {
            if (float(q_wi) >= warpIterations) break;
            vec2 q_w = vec2(
                fn_fbm(q_p * warpScale * 0.01 + vec2(5.2, 1.3), q_seed + 91.0, q_evo),
                fn_fbm(q_p * warpScale * 0.01 + vec2(1.7, 9.2), q_seed + 47.0, q_evo));
            q_p += (q_w - 0.5) * q_warp * 2.4;
        }
    }
    if (tileable > 0.5) q_p = mod(q_p, 8.0);
    float q_n = fn_fbm(q_p, q_seed, q_evo);
    if (q_cat == 2) {                                    // Glitch: quantise rows
        float q_row = floor(q_luv.y * 42.0);
        q_n = mix(q_n, fx_hash(vec2(q_row, floor(q_evo * 3.0)) + q_seed),
                  q_cat_w * step(0.72, fx_hash(vec2(q_row, 3.0) + q_seed)));
    } else if (q_cat == 3) {                             // Granular
        q_n = mix(q_n, fx_hash(floor(fx_px(uv) / 2.0) + q_seed), q_cat_w * 0.55);
    } else if (q_cat == 5) {                             // Organic cells
        q_n = mix(q_n, pow(q_n, 2.6) * 1.7, q_cat_w);
    } else if (q_cat == 7) {                             // Terrain terraces
        q_n = mix(q_n, floor(q_n * 9.0) / 9.0 + fract(q_n * 9.0) * 0.12, q_cat_w);
    } else if (q_cat == 8) {                             // Patterns
        q_n = mix(q_n, 0.5 + 0.5 * sin((q_p.x + q_n * 6.0) * 3.14159), q_cat_w);
    }
    if (detailBoost > 0.01) {
        float q_hi = fn_fbm(q_p * 2.7, q_seed + 23.0, q_evo);
        q_n = clamp(q_n + (q_hi - 0.5) * detailBoost * 0.006, 0.0, 1.0);
    }
    if (invertNoise > 0.5) q_n = 1.0 - q_n;
    q_n = (q_n - 0.5) * (contrast * 0.01) + 0.5 + brightness * 0.01;
    int q_ov = int(floor(overflow + 0.5));
    if (q_ov == 0) q_n = clamp(q_n, 0.0, 1.0);
    else if (q_ov == 1) q_n = 1.0 - abs(1.0 - mod(q_n, 2.0));
    else q_n = q_n / (1.0 + abs(q_n)) * 0.5 + 0.5;
    vec3 q_noise_col = vec3(q_n);
    if (colorizeAmount > 0.01) {
        q_noise_col = mix(q_noise_col,
                          colorizeGradient(clamp(q_n, 0.0, 1.0)).rgb,
                          colorizeAmount * 0.01);
    }
    // Optional displacement of the layer by the same field.
    vec4 q_base = q_orig;
    if (displaceAmount > 0.01) {
        float q_n2 = fn_fbm(q_p + vec2(13.7, 7.9), q_seed + 5.0, q_evo);
        vec2 q_off = (vec2(q_n, q_n2) - 0.5) * displaceAmount;
        q_base = fx_straight(fx_src(uv + fx_uv(q_off)));
    }
    vec3 q_blended = fx_blend(q_base.rgb, q_noise_col, blendMode);
    vec3 q_rgb = mix(q_base.rgb, q_blended,
                     clamp(blendAmount * 0.01, 0.0, 1.0));
    float q_alpha = mix(q_base.a, q_n, alphaFromNoise * 0.01)
                  * (opacity * 0.01);
    if (blendAmount < 99.0) q_alpha = max(q_alpha, q_base.a * (1.0 - blendAmount * 0.01));
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0));
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
