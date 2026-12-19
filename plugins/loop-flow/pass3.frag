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

vec3 v3_hsl_band(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
vec3 v3_grade_ext(vec3 q_rgb) {
    q_rgb = q_rgb * vec3(v3GainR, v3GainG, v3GainB)
          + vec3(v3LiftR, v3LiftG, v3LiftB)
            * (1.0 - clamp(q_rgb, 0.0, 1.0));
    float q_l = clamp(fx_luma(q_rgb), 0.0, 1.0);
    q_rgb += v3Whites * 0.002 * q_l * q_l * q_l;
    q_rgb += v3Blacks * 0.002 * (1.0 - q_l) * (1.0 - q_l) * (1.0 - q_l);
    if (abs(v3Dehaze) > 0.01) {
        float q_min = min(q_rgb.r, min(q_rgb.g, q_rgb.b));
        q_rgb = (q_rgb - q_min * v3Dehaze * 0.004)
              / max(1.0 - v3Dehaze * 0.002, 0.4);
    }
    float q_bal = clamp(q_l + v3SplitBalance * 0.005, 0.0, 1.0);
    q_rgb = mix(q_rgb, q_rgb * fx_lin(v3SplitShadowColor.rgb) * 2.4,
                v3SplitShadowAmt * 0.01 * (1.0 - q_bal) * (1.0 - q_bal));
    q_rgb = mix(q_rgb, q_rgb * fx_lin(v3SplitHighColor.rgb) * 2.4,
                v3SplitHighAmt * 0.01 * q_bal * q_bal);
    if (v3MonoAmt > 0.01) {
        vec3 q_mono = vec3(fx_luma(q_rgb)) * fx_lin(v3MonoColor.rgb) * 1.6;
        q_rgb = mix(q_rgb, q_mono, v3MonoAmt * 0.01);
    }
    return max(q_rgb, vec3(0.0));
}
vec3 v3_hsl_ext(vec3 q_rgb) {
    q_rgb = v3_hsl_band(q_rgb, 0.0, v3HslRedHue, v3HslRedSat);
    q_rgb = v3_hsl_band(q_rgb, 0.1667, v3HslYellowHue, v3HslYellowSat);
    q_rgb = v3_hsl_band(q_rgb, 0.3333, v3HslGreenHue, v3HslGreenSat);
    q_rgb = v3_hsl_band(q_rgb, 0.5, v3HslCyanHue, v3HslCyanSat);
    q_rgb = v3_hsl_band(q_rgb, 0.6667, v3HslBlueHue, v3HslBlueSat);
    q_rgb = v3_hsl_band(q_rgb, 0.8333, v3HslMagentaHue, v3HslMagentaSat);
    return q_rgb;
}

vec3 fin_grade(vec3 q_rgb) {
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_rgb = (q_rgb - 0.18) * gradeContrast * 0.01 + 0.18;
    q_rgb *= gradeBrightness * 0.01;
    q_rgb *= vec3(1.0 + gradeTemperature * 0.0028, 1.0 - gradeTint * 0.0022,
                  1.0 - gradeTemperature * 0.0028);
    float q_l = fx_luma(q_rgb);
    float q_sh = 1.0 - clamp(q_l, 0.0, 1.0);
    q_rgb += gradeShadows * 0.0016 * q_sh * q_sh;
    q_rgb += gradeHighlights * 0.0016 * clamp(q_l, 0.0, 1.0) * clamp(q_l, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + gradeHueShift / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * gradeSaturation * 0.01
                    + gradeVibrance * 0.01 * (1.0 - q_hsv.y) * q_hsv.y, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    if (v3ShowDetail > 0.5) {
        if (v3ChromaAmt > 0.01) {
            vec2 q_caOff = vec2(cos(v3ChromaAngle), sin(v3ChromaAngle))
                         * v3ChromaAmt / aurea.resolution.xy;
            q_base.r = textureLod(fxa, uv + q_caOff, 0.0).r;
            q_base.b = textureLod(fxa, uv - q_caOff, 0.0).b;
        }
        if (v3SoftBlurAmt > 0.01)
            q_base = mix(q_base,
                         fx_blur_tex(fxa, uv, v3SoftRadius, 16),
                         v3SoftBlurAmt * 0.01);
        if (v3SharpenAmt > 0.01) {
            vec4 q_blurS = fx_blur_tex(fxa, uv, v3SharpenRadius, 12);
            vec4 q_diff = q_base - q_blurS;
            float q_gate = smoothstep(v3SharpenThresh,
                                      v3SharpenThresh + 0.05,
                                      fx_luma(abs(q_diff.rgb)));
            q_base += q_diff * v3SharpenAmt * 0.01 * q_gate;
        }
    }
    vec4 q_st = fx_straight(q_base);
    int q_gm = int(floor(glowBlendMode + 0.5));
    vec3 q_rgb = q_st.rgb;
    if (q_gm == 1) q_rgb = q_rgb + q_glow.rgb - q_rgb * q_glow.rgb;
    else if (q_gm == 2) q_rgb = fx_blend(q_rgb, clamp(q_rgb + q_glow.rgb, 0.0, 1.5), 5.0);
    else if (q_gm == 3) q_rgb = max(q_rgb, q_glow.rgb);
    else q_rgb = q_rgb + q_glow.rgb;
    float q_a = clamp(q_base.a + q_glow.a * (1.0 - q_base.a), 0.0, 1.0);
    q_rgb = fin_grade(max(q_rgb, vec3(0.0)));
    if (v3ShowGrade > 0.5) q_rgb = v3_grade_ext(q_rgb);
    if (v3ShowHsl > 0.5) q_rgb = v3_hsl_ext(q_rgb);
    if (v3ShowDetail > 0.5) {
        if (v3PosterizeMix > 0.01) {
            float q_lv = max(v3PosterizeLevels, 2.0);
            vec3 q_post = floor(clamp(q_rgb, 0.0, 1.0) * q_lv) / q_lv;
            q_rgb = mix(q_rgb, q_post, v3PosterizeMix * 0.01);
        }
        if (v3InvertAmt > 0.01)
            q_rgb = mix(q_rgb, max(vec3(0.72) - q_rgb, vec3(0.0)),
                        v3InvertAmt * 0.01);
        if (v3PulseAmt > 0.01)
            q_rgb *= 1.0 + sin(aurea.time.x * v3PulseSpeed * 6.2831853)
                   * v3PulseAmt * 0.005;
        if (v3DitherAmt > 0.01)
            q_rgb += (fx_hash(floor(fx_px(uv)) + seed) - 0.5)
                   * v3DitherAmt * 0.0008;
    }
    vec4 q_effect = fx_out(vec4(q_rgb, q_a));
    vec4 q_src = fx_src(uv);
    vec4 q_comp = fx_composite(q_effect, q_src, finalBlendMode);
    float q_mix = clamp(amount * 0.01 * (1.0 - blendOriginal * 0.01), 0.0, 1.0);
    vec4 q_res = mix(q_src, q_comp, q_mix);
    if (v3ShowMask > 0.5) {
        if (v3BlendAmt > 0.01) {
            float q_bmMap = v3BlendMode < 0.5 ? 0.0
                : v3BlendMode < 1.5 ? 1.0 : v3BlendMode < 2.5 ? 3.0
                : v3BlendMode < 3.5 ? 4.0 : v3BlendMode < 4.5 ? 5.0
                : v3BlendMode < 5.5 ? 8.0 : v3BlendMode < 6.5 ? 2.0 : 9.0;
            q_res = mix(q_res, fx_composite(q_res, q_src, q_bmMap),
                        v3BlendAmt * 0.01);
        }
        vec2 q_luvM = aurea_layer_uv(uv);
        vec2 q_md = (q_luvM - v3MaskCenter)
                  / max(vec2(v3MaskWidth, v3MaskHeight) * 0.005, vec2(0.01));
        float q_m = smoothstep(1.0, 1.0 - v3MaskFeather * 0.01,
                               length(q_md));
        if (v3MaskInvert > 0.5) q_m = 1.0 - q_m;
        q_res = mix(q_src, q_res,
                    mix(1.0, v3MaskInside * 0.01, q_m));
        vec4 q_rstM = fx_straight(q_res);
        q_rstM.a = clamp(pow(clamp(q_rstM.a, 0.0, 1.0),
                             1.0 / max(v3AlphaGamma, 0.05))
                         * v3AlphaGain * 0.01, 0.0, 1.0);
        if (v3VigAmt > 0.01) {
            float q_vd = length((q_luvM - 0.5) * vec2(1.0, 1.15)) * 1.7;
            float q_vv = smoothstep(v3VigMid * 0.011, v3VigMid * 0.011 + 0.45,
                                    q_vd) * v3VigAmt * 0.01;
            q_rstM.rgb = mix(q_rstM.rgb, fx_lin(v3VigColor.rgb),
                             clamp(q_vv, 0.0, 1.0));
        }
        q_res = fx_out(q_rstM);
    }
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(uv) / max(grainSize, 0.25));
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
        vec3 q_hash = vec3(fx_hash(q_gp + seed * 1.31 + q_frame * 17.17),
                           fx_hash(q_gp + 43.7 + seed + q_frame * 29.31),
                           fx_hash(q_gp + 91.3 + seed * 0.71 + q_frame * 41.77));
        vec3 q_soft = vec3(fx_noise(q_gp * 0.85 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 27.9 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 63.4 + q_frame * 3.1));
        vec3 q_grain = mix(q_hash, q_soft, grainSoftness * 0.01) - 0.5;
        q_grain = mix(vec3(q_grain.x), q_grain, grainColorAmount * 0.01);
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = max(q_rst.rgb + q_grain * grainAmount * 0.0035, vec3(0.0));
        q_res = fx_out(q_rst);
    }
    if (vignetteAmount > 0.01) {
        vec2 q_luv = aurea_layer_uv(uv);
        float q_d = length((q_luv - 0.5) * vec2(1.0, 1.15)) * 1.7;
        float q_v = smoothstep(vignetteSize * 0.011,
                               vignetteSize * 0.011 + 0.15 + vignetteSoftness * 0.008,
                               q_d) * vignetteAmount * 0.01;
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = mix(q_rst.rgb, fx_lin(vignetteColor.rgb), clamp(q_v, 0.0, 1.0));
        q_res = fx_out(q_rst);
    }
    return q_res * clamp(finalOpacity * 0.01, 0.0, 1.0);
}
