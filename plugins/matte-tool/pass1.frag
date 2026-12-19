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

float mt_key_matte(vec4 q_src) {
    int q_mode = int(floor(keyMode + 0.5));
    if (q_mode == 0) return q_src.a;
    vec3 q_srgb = fx_srgb(q_src.rgb);
    float q_dist;
    if (q_mode == 2) {
        q_dist = clamp(0.5 - (q_srgb.g - max(q_srgb.r, q_srgb.b)) * 1.7, 0.0, 1.0);
    } else if (q_mode == 3) {
        q_dist = clamp(0.5 - (q_srgb.b - max(q_srgb.r, q_srgb.g)) * 1.7, 0.0, 1.0);
    } else if (q_mode == 1) {
        float q_green = clamp(0.5 - (q_srgb.g - max(q_srgb.r, q_srgb.b)) * 1.7, 0.0, 1.0);
        float q_blue = clamp(0.5 - (q_srgb.b - max(q_srgb.r, q_srgb.g)) * 1.7, 0.0, 1.0);
        q_dist = min(q_green, q_blue);
    } else {
        vec3 q_key = fx_srgb(keyColor.rgb);
        vec2 q_c1 = vec2(dot(q_srgb, vec3(-0.1687, -0.3313, 0.5)),
                         dot(q_srgb, vec3(0.5, -0.4187, -0.0813)));
        vec2 q_c2 = vec2(dot(q_key, vec3(-0.1687, -0.3313, 0.5)),
                         dot(q_key, vec3(0.5, -0.4187, -0.0813)));
        q_dist = length(q_c1 - q_c2) * 1.9;
    }
    float q_tol = keyTolerance * 0.01;
    float q_soft = max(keySoftness * 0.01, 0.002);
    float q_m = smoothstep(q_tol - q_soft, q_tol + q_soft, q_dist);
    return q_m * q_src.a;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_matte_src = matteLayer_connected
        ? fx_straight(textureLod(matteLayer, uv, 0.0)) : q_orig;
    float q_a = q_orig.a;
    float q_b = q_matte_src.a;
    float q_luma_b = fx_luma(q_matte_src.rgb) * q_b;
    int q_mode = int(floor(matteMode + 0.5));
    float q_matte;
    if (q_mode == 0) q_matte = max(q_a, q_b);
    else if (q_mode == 1) q_matte = clamp(q_a - q_b, 0.0, 1.0);
    else if (q_mode == 2) q_matte = min(q_a, q_b);
    else if (q_mode == 3) q_matte = abs(q_a - q_b);
    else if (q_mode == 4) q_matte = q_b;
    else if (q_mode == 5) q_matte = q_luma_b;
    else if (q_mode == 6) q_matte = q_a * (1.0 - q_b);
    else if (q_mode == 7) q_matte = q_a * (1.0 - q_luma_b);
    else q_matte = mt_key_matte(q_orig);
    if (q_mode != 8 && keyMode > 0.5) q_matte = min(q_matte, mt_key_matte(q_orig));
    q_matte = pow(clamp(q_matte * matteStrength * 0.01, 0.0, 1.0),
                  1.0 / max(matteGamma, 0.05));
    // Fade transparency: linear ramp between two points.
    if (fadeEnabled > 0.5) {
        vec2 q_axis = fadeEnd - fadeStart;
        float q_t = dot(uv - fadeStart, q_axis) / max(dot(q_axis, q_axis), 1e-5);
        float q_soft = fadeSoftness * 0.005;
        float q_fade = smoothstep(0.5 - q_soft - 0.5, 0.5 + q_soft + 0.5, q_t);
        q_fade = clamp(q_t + (q_fade - q_t) * fadeSoftness * 0.01, 0.0, 1.0);
        if (fadeInvert > 0.5) q_fade = 1.0 - q_fade;
        q_matte *= q_fade;
    }
    // Split / blending reveal.
    int q_split = int(floor(splitMode + 0.5));
    if (q_split > 0) {
        vec2 q_luv = aurea_layer_uv(uv);
        float q_prog = splitProgress * 0.01;
        float q_reveal = 1.0;
        if (q_split <= 3) {
            vec2 q_cells = vec2(q_split == 2 ? splitColumns : splitColumns,
                                q_split == 3 ? splitRows : splitRows);
            if (q_split == 2) q_cells.y = 1.0;
            if (q_split == 3) q_cells.x = 1.0;
            vec2 q_cell = floor(q_luv * q_cells);
            vec2 q_local = fract(q_luv * q_cells);
            float q_order = (q_cell.x + q_cell.y * q_cells.x)
                          / max(q_cells.x * q_cells.y, 1.0);
            float q_thresh = mix(q_prog, q_prog * 1.6 - q_order * 0.6,
                                 splitStagger * 0.01);
            q_reveal = smoothstep(q_thresh - 0.08, q_thresh + 0.08,
                                  1.0 - length(q_local - 0.5));
            vec2 q_gap = vec2(splitGap) / max(aurea.layer.xy, vec2(1.0)) * q_cells;
            vec2 q_edge = smoothstep(vec2(0.0), q_gap + splitFeather * 0.002, q_local)
                        * smoothstep(vec2(1.0), vec2(1.0) - q_gap
                                     - splitFeather * 0.002, q_local);
            q_reveal *= q_edge.x * q_edge.y;
        } else {
            float q_d = length((q_luv - revealCenter)
                               * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0)));
            float q_r = revealRadius * 0.01 * (q_split == 4 ? q_prog : 1.0);
            q_reveal = smoothstep(q_r, q_r - revealSoftness * 0.004, q_d);
            if (q_split == 4) {
                float q_n = fx_fbm(fx_px(uv) * 0.008 + float(seed) * 0.19, 4);
                q_reveal *= smoothstep(q_prog - 0.25, q_prog + 0.05, q_n + q_prog * 0.4);
            }
        }
        q_matte *= clamp(q_reveal, 0.0, 1.0);
    }
    // Edge refine: choke by neighbour matte, feather by blur (approx in one
    // pass using source alpha neighbours).
    if (abs(chokeAmount) > 0.05 || matteFeather > 0.05) {
        float q_r = max(abs(chokeAmount), matteFeather);
        float q_acc = chokeAmount > 0.0 ? 1.0 : 0.0;
        float q_sum = 0.0;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * AUREA_PI * 0.25;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r);
            float q_na = sc_alpha_at(uv + q_off);
            q_acc = chokeAmount > 0.0 ? min(q_acc, q_na) : max(q_acc, q_na);
            q_sum += q_na;
        }
        float q_blurred = q_sum * 0.125;
        q_matte = mix(q_matte, q_matte * q_acc / max(q_a, 0.001),
                      clamp(abs(chokeAmount) / 4.0, 0.0, 1.0));
        q_matte = mix(q_matte, q_matte * q_blurred / max(q_a, 0.001),
                      clamp(matteFeather / 6.0, 0.0, 0.8));
    }
    float q_lo = blackClip * 0.01;
    float q_hi = max(whiteClip * 0.01, q_lo + 0.01);
    q_matte = clamp((q_matte - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_matte = pow(q_matte, edgeContrast * 0.01);
    // Despill + foreground grade.
    vec3 q_rgb = q_orig.rgb;
    if (keyMode > 0.5 && despillAmount > 0.01) {
        float q_w = despillAmount * 0.01 * (1.0 - q_matte * 0.5);
        vec3 q_srgb = fx_srgb(q_rgb);
        if (q_srgb.g >= q_srgb.b) {
            float q_cap = max(q_rgb.r, q_rgb.b);
            q_rgb.g = mix(q_rgb.g, min(q_rgb.g, q_cap * 1.04), q_w);
        } else {
            float q_cap = max(q_rgb.r, q_rgb.g);
            q_rgb.b = mix(q_rgb.b, min(q_rgb.b, q_cap * 1.04), q_w);
        }
        float q_l = fx_luma(q_rgb);
        q_rgb = mix(q_rgb, vec3(q_l),
                    clamp(despillDesaturate * 0.01 * (1.0 - q_matte), 0.0, 1.0));
    }
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, foregroundSaturation * 0.01)
          * (foregroundBrightness * 0.01);
    float q_band = q_matte * (1.0 - q_matte) * 4.0;
    q_rgb = mix(q_rgb, edgeWrapColor.rgb, clamp(q_band * edgeWrap * 0.01, 0.0, 1.0));
    float q_out_a = premultiplyMatte > 0.5 ? clamp(q_matte, 0.0, 1.0) : q_a;
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), q_out_a);
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_result = vec4(vec3(q_matte), 1.0);
    else if (q_view == 2) q_result = vec4(mix(backgroundColor.rgb, q_rgb, q_matte), 1.0);
    else if (q_view == 3) {
        vec3 q_srgb = fx_srgb(q_orig.rgb);
        float q_spill = clamp(max(q_srgb.g, q_srgb.b) - q_srgb.r, 0.0, 1.0);
        q_result = vec4(vec3(q_spill, q_spill * 0.35, 0.0), 1.0);
    } else if (q_view == 4) {
        q_result = aurea_layer_uv(uv).x < 0.5 ? q_orig : q_result;
    }
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
