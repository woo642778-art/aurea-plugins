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

vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    int q_style = int(floor(shadowStyle + 0.5));
    // --- shadow ---
    float q_blur_r = mix(1.0, 42.0, shadowSoftness * 0.01);
    vec4 q_sh = fx_blur_tex(fxa, uv, q_blur_r, 32);
    float q_shadow = q_sh.a;
    if (shadowNoise > 0.01) {
        float q_n = fx_fbm(q_px / max(shadowNoiseScale, 1.0)
                           + float(seed) * 0.37, 4);
        q_shadow *= mix(1.0, 0.55 + q_n, shadowNoise * 0.01);
    }
    float q_sh_op = shadowOpacity * 0.01;
    if (q_style == 4 || q_style == 5) q_sh_op = 0.0;
    if (q_style == 3) q_sh_op *= 0.8;
    vec3 q_sh_col = mix(shadowColor.rgb, q_sh.rgb, shadowTintFromLayer * 0.01);
    vec4 q_canvas = vec4(q_sh_col, clamp(q_shadow * q_sh_op, 0.0, 1.0));
    // --- contact shadow + AO (blurred alpha hugging the silhouette) ---
    if (contactOpacity > 0.01 || ambientOcclusion > 0.01) {
        float q_contact = fx_blur_src(uv, max(contactRadius, 1.0), 24).a;
        q_contact = clamp(q_contact - q_orig.a, 0.0, 1.0);
        float q_ao = clamp(fx_blur_src(uv, max(contactRadius * 2.6, 2.0), 24).a
                           - q_orig.a, 0.0, 1.0);
        float q_dark = clamp(q_contact * contactOpacity * 0.01
                             + q_ao * ambientOcclusion * 0.006, 0.0, 1.0);
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(shadowColor.rgb, q_dark)), fx_out(q_canvas), 0.0));
    }
    // --- floor reflection ---
    float q_refl_op = reflectionOpacity * 0.01;
    if (q_style == 4) q_refl_op = 0.0;
    if (q_refl_op > 0.003) {
        float q_floor_y = aurea.region.w * floorPosition * 0.01 + floorGap;
        float q_below = q_px.y - q_floor_y;
        if (q_below > 0.0) {
            float q_src_y = q_floor_y - q_below / max(reflectionSquash * 0.01, 0.05);
            float q_wave = sin(q_px.y * 0.11
                               - aurea.time.x * reflectionWaveSpeed * 6.2831853
                               + fx_noise(q_px * 0.02) * 6.0) * reflectionWave;
            vec2 q_ruv = fx_uv(vec2(q_px.x + q_wave, q_src_y));
            vec4 q_refl = fx_straight(fx_blur_src(q_ruv, max(reflectionBlur, 0.5), 24));
            float q_fade = exp(-q_below / max(aurea.region.w, 1.0)
                               * reflectionFade * 0.09);
            q_refl.a *= q_refl_op * q_fade * (1.0 - q_orig.a);
            q_canvas = fx_straight(fx_composite(fx_out(q_refl), fx_out(q_canvas), 0.0));
        }
    }
    // --- object with sun lighting + rim ---
    vec3 q_obj = q_orig.rgb;
    vec2 q_grad = sc_alpha_grad(uv, 2.0);
    vec2 q_light_px = fx_px(lightPosition);
    vec2 q_to_light = normalize(q_light_px - q_px + vec2(0.001));
    float q_edge = clamp(length(q_grad) * 2.4, 0.0, 1.0);
    float q_facing = clamp(dot(normalize(q_grad + vec2(0.0001)), q_to_light)
                           * 0.5 + 0.5, 0.0, 1.0);
    float q_height = clamp(lightHeight * 0.01, 0.02, 2.0);
    float q_diffuse = q_facing * q_height / (q_height + 0.45);
    float q_fall = exp(-length(q_light_px - q_px)
                       / max(aurea.region.z, 1.0) * lightFalloff * 0.03);
    q_diffuse *= mix(1.0, q_fall, 0.75);
    int q_ls = int(floor(lightStyle + 0.5));
    vec3 q_light_col = lightColor.rgb;
    float q_rim_scale = 1.0;
    if (q_ls == 2) q_light_col *= vec3(1.15, 0.82, 0.55);       // Golden Hour
    else if (q_ls == 3) { q_rim_scale = 0.35; q_light_col *= vec3(0.92, 0.97, 1.05); }
    else if (q_ls == 5) q_rim_scale = 2.1;                       // Neon Rim
    else if (q_ls == 6) { q_rim_scale = 0.7; q_light_col *= vec3(0.72, 0.82, 1.15); }
    else if (q_ls == 1) q_rim_scale = 0.8;                       // Window
    else if (q_ls == 4) q_rim_scale = 1.25;                      // Studio
    q_obj *= 1.0 + (q_diffuse - 0.42) * lightIntensity * 0.011;
    q_obj = mix(q_obj, q_obj * q_light_col * 1.6,
                clamp(q_diffuse * lightIntensity * 0.004, 0.0, 0.85));
    float q_rim = pow(q_facing, 3.0) * q_edge * rimLight * 0.01 * q_rim_scale
                * smoothstep(rimWidth * 2.0, 0.0, length(q_grad) * rimWidth);
    q_obj += q_light_col * q_rim;
    if (groundOpacity > 0.01) {
        float q_floor_y2 = aurea.region.w * floorPosition * 0.01 + floorGap;
        float q_ground = smoothstep(q_floor_y2 - 30.0, q_floor_y2 + 60.0, q_px.y);
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(groundColor.rgb,
                        q_ground * groundOpacity * 0.01 * (1.0 - q_orig.a))),
            fx_out(q_canvas), 0.0));
    }
    vec4 q_result = fx_straight(fx_composite(
        fx_out(vec4(max(q_obj, vec3(0.0)), q_orig.a)), fx_out(q_canvas), 0.0));
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_result = q_canvas;
    else if (q_view == 2) q_result = vec4(q_canvas.rgb, q_canvas.a);
    else if (q_view == 3) q_result = vec4(vec3(q_diffuse * q_orig.a
                                              + (1.0 - q_shadow) * 0.25), 1.0);
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
