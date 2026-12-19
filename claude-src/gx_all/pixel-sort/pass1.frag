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

vec3 gx_v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat, float q_lum) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01 && abs(q_lum) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    q_h.z = max(q_h.z * (1.0 + q_lum * 0.01 * q_w), 0.0);
    return fx_hsv2rgb(q_h);
}
vec4 gx_v3_apply(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    float q_l = fx_luma(q_c);
    if (x3ShowGrade > 0.5) {
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB) + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        q_c += vec3(x3Whites * 0.002 * q_hi + x3Blacks * 0.002 * q_sh);
        q_c = mix(q_c, q_c * (0.75 + 0.5 * clamp(q_l, 0.0, 1.0)), x3Clarity * 0.01);
        q_c = mix(q_c, max(q_c - vec3(0.08), vec3(0.0)) * 1.18, x3Dehaze * 0.01);
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(fx_luma(q_c)), q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Tint * 0.0012, 1.0 - x3Tint * 0.0012, 1.0 + x3Tint * 0.0006);
        float q_bal = x3SplitBalance * 0.01;
        q_c = mix(q_c, q_c * x3SplitShadow.rgb * 2.0, x3SplitShadowAmt * 0.01 * clamp(q_sh - q_bal, 0.0, 1.0));
        q_c = mix(q_c, q_c * x3SplitHigh.rgb * 2.0, x3SplitHighAmt * 0.01 * clamp(q_hi + q_bal, 0.0, 1.0));
        q_c = mix(q_c, vec3(fx_luma(q_c)) * x3MonoColor.rgb, x3MonoAmt * 0.01);
        q_c = mix(q_c, max(vec3(1.0) - q_c, vec3(0.0)), x3InvertAmt * 0.01);
        if (x3Posterize > 0.01) {
            vec3 q_p = floor(clamp(q_c, 0.0, 1.0) * x3PosterLevels) / max(x3PosterLevels - 1.0, 1.0);
            q_c = mix(q_c, q_p, x3Posterize * 0.01);
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = gx_v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat, x3HslRedLum);
        q_c = gx_v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat, x3HslYellowLum);
        q_c = gx_v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat, x3HslGreenLum);
        q_c = gx_v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat, x3HslCyanLum);
        q_c = gx_v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat, x3HslBlueLum);
        q_c = gx_v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat, x3HslMagentaLum);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(x3SharpenRadius, x3SoftRadius * step(0.01, x3SoftBlur)), 20));
            vec3 q_diff = q_c - q_b.rgb;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b.rgb, x3SoftBlur * 0.01);
        }
        if (x3ChromaAmt > 0.01) {
            vec2 q_off = fx_dir(x3ChromaAngle) * fx_uv(vec2(x3ChromaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt2 > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt2 * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt2 * 0.003, 0.0, 1.0));
        }
        if (x3GrainAmt2 > 0.01) {
            vec2 q_gp = floor(fx_px(q_uv) / max(x3GrainSize, 0.5));
            float q_n = fx_hash(q_gp + floor(aurea.time.y) * 7.13) - 0.5;
            vec3 q_nc = vec3(fx_hash(q_gp + 31.7), fx_hash(q_gp + 57.3), fx_hash(q_gp + 91.1)) - 0.5;
            q_c += mix(vec3(q_n), q_nc, x3GrainColor * 0.01) * x3GrainAmt2 * 0.004;
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMask > 0.5) {
        vec2 q_d = (q_uv - x3MaskCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        vec2 q_r = vec2(x3MaskWidth, x3MaskHeight) * 0.005;
        float q_e = length(q_d / max(q_r, vec2(0.001)));
        float q_m = 1.0 - smoothstep(1.0 - x3MaskFeather * 0.01, 1.0, q_e);
        if (x3MaskInvert > 0.5) q_m = 1.0 - q_m;
        q_m *= x3MaskOpacity * 0.01;
        q_c = mix(q_orig.rgb, q_c, q_m);
        q_a = mix(q_orig.a, q_a, q_m);
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        if (x3BlendAmt > 0.01) {
            float q_bm = x3BlendMode;
            vec3 q_bl = fx_blend(q_orig.rgb, q_c, q_bm == 1.0 ? 1.0 : q_bm == 2.0 ? 3.0 : q_bm == 3.0 ? 4.0 :
                        q_bm == 4.0 ? 5.0 : q_bm == 5.0 ? 8.0 : q_bm == 6.0 ? 2.0 : q_bm == 7.0 ? 9.0 : 0.0);
            q_c = mix(q_c, q_bl, x3BlendAmt * 0.01);
        }
        if (x3VigAmt2 > 0.01) {
            vec2 q_vd = (q_uv - 0.5) * vec2(mix(1.4, 1.0, x3VigRound * 0.01 + 0.5), 1.0);
            float q_v = smoothstep(x3VigMid * 0.01, 1.05, length(q_vd) * 1.35);
            q_c = mix(q_c, x3VigColor.rgb, q_v * x3VigAmt2 * 0.01);
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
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
    vec4 q_out = gx_v3_apply(vec4(q_c, q_a), q_orig, q_uv);
    float q_m = clamp(mixAmount * 0.01, 0.0, 1.0);
    return mix(q_orig, q_out, q_m);
}

vec4 v3_apply(vec4 q_r, vec4 q_o, vec2 q_uv) {
    vec3 q_c = q_r.rgb; float q_a = q_r.a;
    int q_tm = int(floor(thresholdMode + 0.5));
    vec3 q_hsv = fx_rgb2hsv(max(q_o.rgb, vec3(0.0)));
    float q_key = q_tm == 1 ? q_hsv.y : q_tm == 2 ? q_hsv.x
                : q_tm == 3 ? q_o.r : q_tm == 4 ? q_o.g
                : q_tm == 5 ? q_o.b : q_tm == 6 ? q_o.a : fx_luma(q_o.rgb);
    float q_mask = smoothstep(edgeThreshold * 0.01, edgeThreshold * 0.01 + 0.25, q_key);
    int q_sd = int(floor(sortDirection + 0.5));
    vec2 q_dir = q_sd == 1 ? vec2(1.0, 0.0) : q_sd == 2 ? vec2(0.0, 1.0)
               : q_sd == 3 ? normalize(q_uv - 0.5 + vec2(1e-5)) : fx_dir(sortAngle);
    float q_rand = fx_hash(floor(fx_px(q_uv) / 24.0) + floor(aurea.time.y * 0.25));
    vec2 q_off = fx_uv(q_dir * (20.0 + q_rand * spanRandom * 1.2) * q_mask);
    vec3 q_streak = fx_straight(fx_src(q_uv + q_off)).rgb;
    q_c = mix(q_c, q_streak, q_mask * streakFade * 0.008);
    q_c = mix(q_c, gx_sat(q_c, 1.6), colorSortWeight * 0.004 * q_mask);
    q_c = gx_sat(q_c, streakSaturation * 0.01);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(sortGamma, 0.05)));
    if (sortBlur > 0.05) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, sortBlur, 12));
        q_c = mix(q_c, q_b.rgb, 0.6);
    }
    q_a = mix(q_o.a, q_a, clamp(alphaStreaks * 0.01, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewSortMask > 0.5) return vec4(vec3(q_mask), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}

float ps_key(vec3 q_c) {
    int q_m = int(floor(sortBy + 0.5));
    if (q_m == 1) return fx_rgb2hsv(max(q_c, vec3(0.0))).x;
    if (q_m == 2) return fx_rgb2hsv(max(q_c, vec3(0.0))).y;
    if (q_m == 3) return clamp(q_c.r, 0.0, 1.0);
    if (q_m == 4) return clamp(q_c.g, 0.0, 1.0);
    if (q_m == 5) return clamp(q_c.b, 0.0, 1.0);
    if (q_m == 6) return clamp(max(max(q_c.r, q_c.g), q_c.b), 0.0, 1.0);
    return clamp(fx_luma(q_c) * 1.5, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_dir = fx_dir(sortAngle);
    float q_flow = animateSort > 0.5 ? sin(aurea.time.x * animSpeed * 6.2831853)
                 * flowAmt * 0.6 : flowAmt * 0.2;
    vec2 q_px = fx_px(uv);
    float q_breakId = floor(dot(q_px, vec2(-q_dir.y, q_dir.x))
                      / max(breakSize, 1.0));
    float q_break = step(1.0 - spanBreaks * 0.008,
                    fx_hash(vec2(q_breakId + seedVal,
                    floor(dot(q_px, q_dir) / max(breakSize * 2.0, 1.0)))));
    float q_span = maxSpan * (1.0 - q_break * 0.72);
    int q_taps = 24;
    vec3 q_cols[24];
    float q_keys[24];
    float q_alphas[24];
    float q_centerKey = ps_key(q_orig.rgb);
    int q_sm = int(floor(spanMode + 0.5));
    float q_lo = lowerThresh * 0.01;
    float q_hi = upperThresh * 0.01;
    if (q_sm == 1) { q_lo = max(q_lo, 0.45); q_hi = 1.0; }
    if (q_sm == 2) { q_lo = 0.0; q_hi = min(q_hi, 0.55); }
    if (q_sm == 3) { q_lo = 0.0; q_hi = 1.0; }
    float q_bandC = (q_lo + q_hi) * 0.5;
    float q_bandW = max((q_hi - q_lo) * 0.5 * bandWidth * 0.01, 0.01);
    q_lo = q_bandC - q_bandW; q_hi = q_bandC + q_bandW;
    float q_soft = max(thresholdSoft * 0.004, 0.005);
    float q_mask = smoothstep(q_lo - q_soft, q_lo + q_soft, q_centerKey)
                 * smoothstep(q_hi + q_soft, q_hi - q_soft, q_centerKey);
    if (invertThresh > 0.5) q_mask = 1.0 - q_mask;
    float q_edge = length(vec2(
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(2.0, 0.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(2.0, 0.0)))).rgb),
        fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, 2.0)))).rgb)
      - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(0.0, 2.0)))).rgb)));
    q_mask *= 1.0 - clamp(q_edge * 3.0, 0.0, 1.0) * edgeProtect * 0.008;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) / 23.0 - 0.5) * q_span
                  + offsetAmt + q_flow;
        vec2 q_suv = uv + fx_uv(q_dir * q_t);
        vec4 q_s = fx_straight(fx_src(q_suv));
        q_cols[q_i] = q_s.rgb;
        q_alphas[q_i] = q_s.a;
        float q_k = ps_key(q_s.rgb);
        float q_in = smoothstep(q_lo - q_soft, q_lo + q_soft, q_k)
                   * smoothstep(q_hi + q_soft, q_hi - q_soft, q_k);
        if (invertThresh > 0.5) q_in = 1.0 - q_in;
        if (q_sm == 3) q_in = 1.0;
        q_keys[q_i] = mix(reverseOrder > 0.5 ? 2.0 : -1.0, q_k, q_in);
    }
    for (int q_i = 0; q_i < 24; ++q_i) {
        for (int q_j = q_i + 1; q_j < 24; ++q_j) {
            bool q_swap = reverseOrder > 0.5 ? (q_keys[q_j] > q_keys[q_i])
                                       : (q_keys[q_j] < q_keys[q_i]);
            if (q_swap) {
                float q_tk = q_keys[q_i]; q_keys[q_i] = q_keys[q_j]; q_keys[q_j] = q_tk;
                vec3 q_tc = q_cols[q_i]; q_cols[q_i] = q_cols[q_j]; q_cols[q_j] = q_tc;
                float q_ta = q_alphas[q_i]; q_alphas[q_i] = q_alphas[q_j]; q_alphas[q_j] = q_ta;
            }
        }
    }
    float q_pos = clamp((q_centerKey - q_lo) / max(q_hi - q_lo, 0.01), 0.0, 1.0);
    if (reverseOrder > 0.5) q_pos = 1.0 - q_pos;
    float q_idxF = q_pos * 23.0;
    int q_idx = int(floor(q_idxF));
    int q_idx2 = min(q_idx + 1, 23);
    vec3 q_sorted = mix(q_cols[q_idx], q_cols[q_idx2], fract(q_idxF));
    float q_sortedA = mix(q_alphas[q_idx], q_alphas[q_idx2], fract(q_idxF));
    vec4 q_blur = fx_straight(fx_blur_src(uv, 6.0, gx_taps(quality)));
    q_sorted = mix(q_sorted, q_blur.rgb, streakSmooth * 0.0035);
    q_sorted = mix(q_sorted, gx_sat(q_sorted, 1.5), chromaStretch * 0.004);
    float q_glitchRow = step(1.0 - glitchRows * 0.006,
        fx_hash(vec2(floor(q_px.y / 6.0), floor(aurea.time.y) + seedVal)));
    q_mask = max(q_mask, q_glitchRow * 0.8);
    q_mask = clamp(q_mask * (1.0 + maskFeather * 0.004), 0.0, 1.0);
    q_mask *= sortAmount * 0.01;
    q_mask = max(q_mask, dripAmt * 0.004 * q_mask);
    vec3 q_rgb = mix(q_orig.rgb, q_sorted, q_mask);
    q_rgb = mix(q_rgb, q_orig.rgb, mixOriginal * 0.01 * (1.0 - q_mask * 0.5));
    float q_levels = mix(64.0, 5.0, posterizeAmt * 0.01);
    q_rgb = mix(q_rgb, floor(q_rgb * q_levels + 0.5) / q_levels,
                posterizeAmt * 0.008);
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb = gx_hue(q_rgb, hueShift);
    if (streakGlow > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(uv, glowSize, 24));
        q_rgb += q_glow.rgb * streakGlow * 0.005 * q_mask;
    }
    q_rgb = max(q_rgb + (fx_hash(floor(q_px) + seedVal
              + floor(aurea.time.y) * 0.43) - 0.5) * noiseAmt * 0.005,
              vec3(0.0));
    float q_a = mix(q_orig.a, q_sortedA, q_mask * alphaSort * 0.01);
    if (unmult > 0.5) q_a = clamp(fx_luma(q_rgb) * 1.6, 0.0, 1.0);
    if (viewMode > 0.5) { q_rgb = vec3(q_mask, q_centerKey, q_break); q_a = 1.0; }
    vec4 q_res = mix(q_orig, vec4(q_rgb, q_a), amount * 0.01);
    return fx_out(gx_finish(v3_apply(q_res, q_orig, uv), q_orig, uv));
}
