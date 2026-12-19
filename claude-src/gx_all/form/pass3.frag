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

float ga_h(float q_n) { return fx_hash1(q_n * 0.731 + 3.17); }
vec3 ga_r3(float q_n) {
    return vec3(ga_h(q_n), ga_h(q_n + 19.19), ga_h(q_n + 47.73));
}
float ga_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 ga_c(vec2 q_uv) { return (q_uv - 0.5) * vec2(ga_aspect(), 1.0); }
vec3 ga_grad(vec3 q_a, vec3 q_b, vec3 q_c, float q_t) {
    return q_t < 0.5 ? mix(q_a, q_b, q_t * 2.0) : mix(q_b, q_c, q_t * 2.0 - 1.0);
}
float ga_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_ab = q_b - q_a;
    q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
    return length(q_p - (q_a + q_ab * q_t));
}
vec3 ga_rot(vec3 q_p, float q_rx, float q_ry, float q_rz) {
    float q_c = cos(q_rz); float q_s = sin(q_rz);
    q_p.xy = mat2(q_c, -q_s, q_s, q_c) * q_p.xy;
    q_c = cos(q_ry); q_s = sin(q_ry);
    q_p.xz = mat2(q_c, -q_s, q_s, q_c) * q_p.xz;
    q_c = cos(q_rx); q_s = sin(q_rx);
    q_p.yz = mat2(q_c, -q_s, q_s, q_c) * q_p.yz;
    return q_p;
}
float ga_overlife(float q_mode, float q_t) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return smoothstep(0.0, 0.25, q_t) * (1.0 - smoothstep(0.7, 1.0, q_t));
    if (q_m == 2) return 1.0 - q_t;
    if (q_m == 3) return q_t;
    if (q_m == 4) return sin(q_t * 3.14159265);
    if (q_m == 5) return smoothstep(0.0, 0.08, q_t) * (1.0 - smoothstep(0.92, 1.0, q_t));
    return 1.0;
}
vec3 ga_turb(vec3 q_p, float q_t, float q_seed) {
    return vec3(
        sin(q_p.y * 0.011 + q_t * 1.7 + q_seed) + 0.5 * sin(q_p.z * 0.023 - q_t * 2.3),
        sin(q_p.z * 0.013 - q_t * 1.3 + q_seed * 1.7) + 0.5 * sin(q_p.x * 0.019 + q_t * 1.9),
        sin(q_p.x * 0.012 + q_t * 1.1 + q_seed * 2.3) + 0.5 * sin(q_p.y * 0.021 - q_t * 1.5));
}

vec4 aurea_main(vec2 q_uv) {
    vec4 q_acc = fx_straight(textureLod(fxb, q_uv, 0.0));
    q_acc.rgb *= q_acc.a;
    float q_s = aurea.region.w / 1080.0;
    vec2 q_px = fx_px(q_uv);
    float q_tnow = aurea.time.x;
    int q_shape = int(floor(baseForm + 0.5));
    int q_type = int(floor(particleType + 0.5));
    int q_mapMode = int(floor(mapMode + 0.5));
    float q_nx = max(float(particlesX), 2.0);
    float q_ny = max(float(particlesY), 2.0);
    float q_nz = max(float(particlesZ), 1.0);
    float q_total = q_nx * q_ny * q_nz;
    for (int q_i = 0; q_i < 512; ++q_i) {  // 512/pass x 3 passes = 1536 analytic particles
        float q_slot = float(q_i + 1024);
        float q_idx = floor(q_slot * max(q_total, 1536.0) / 1536.0);
        if (q_total < 1536.0 && q_slot >= q_total) continue;
        float q_id = q_idx + seed * 97.3;
        vec3 q_r = ga_r3(q_id);
        float q_gx = mod(q_idx, q_nx);
        float q_gy = mod(floor(q_idx / q_nx), q_ny);
        float q_gz = floor(q_idx / (q_nx * q_ny));
        vec2 q_gridUV = vec2(q_gx / max(q_nx - 1.0, 1.0), q_gy / max(q_ny - 1.0, 1.0));
        vec3 q_pos;
        if (q_shape == 1) {           // strings: dense rows
            float q_row = mod(q_idx, q_ny);
            float q_col = fract(q_idx * 0.6180339 + q_r.x * 0.02);
            q_gridUV = vec2(q_col, q_row / max(q_ny - 1.0, 1.0));
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_gz / max(q_nz, 1.0) - 0.5) * formSizeZ);
        } else if (q_shape == 2) {    // layered sphere, fibonacci
            float q_f = (q_idx + 0.5) / max(q_total, 1.0);
            float q_phi = acos(clamp(1.0 - 2.0 * q_f, -1.0, 1.0));
            float q_theta = q_idx * 2.39996323;
            float q_layer = 0.55 + 0.45 * fract(q_idx * 0.37);
            q_pos = vec3(sin(q_phi) * cos(q_theta) * formSizeX * 0.5,
                         cos(q_phi) * formSizeY * 0.5,
                         sin(q_phi) * sin(q_theta) * formSizeZ) * q_layer;
            q_gridUV = vec2(fract(q_theta / 6.2831853), q_f);
        } else if (q_shape == 3) {    // cylinder
            float q_a = q_gridUV.x * 6.2831853;
            q_pos = vec3(cos(q_a) * formSizeX * 0.5,
                         (q_gridUV.y - 0.5) * formSizeY,
                         sin(q_a) * formSizeZ * 0.5);
        } else if (q_shape == 4) {    // torus
            float q_a = q_gridUV.x * 6.2831853;
            float q_b = q_gridUV.y * 6.2831853;
            float q_ring = formSizeX * 0.36;
            float q_tube = formSizeY * 0.20;
            q_pos = vec3((q_ring + q_tube * cos(q_b)) * cos(q_a),
                         q_tube * sin(q_b),
                         (q_ring + q_tube * cos(q_b)) * sin(q_a) * formSizeZ / max(formSizeX, 1.0));
        } else {                      // box grid / layer
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_nz > 1.0 ? q_gz / (q_nz - 1.0) - 0.5 : 0.0) * formSizeZ);
        }
        // layer map (colour / displacement / size / audio-style pulse)
        vec3 q_col = mix(particleColor.rgb, colorAlt.rgb, q_gridUV.y);
        float q_mapV = 0.0;
        if (q_mapMode > 0 && mapLayer_connected) {
            vec4 q_mc = fx_straight(textureLod(mapLayer, q_gridUV, 0.0));
            q_mapV = fx_luma(q_mc.rgb) * q_mc.a;
            if (q_shape == 5 && q_mc.a < mapThreshold * 0.01) continue;
            if (q_mapMode == 2) q_col = mix(q_col, q_mc.rgb, clamp(mapStrength * 0.01, 0.0, 1.0));
        } else if (q_mapMode == 3) {
            // no layer: synthetic spectrum bars, audio-reactive feel
            float q_bar = floor(q_gridUV.x * 24.0);
            float q_lvl = 0.5 + 0.5 * sin(q_tnow * (2.0 + ga_h(q_bar) * 5.0) + q_bar * 1.7);
            q_mapV = q_lvl * smoothstep(1.0, 0.15, q_gridUV.y + (1.0 - q_lvl) * 0.55);
        }
        if (q_shape == 5 && !mapLayer_connected) {
            // fallback text-ish mask: ring + bar glyphs from source alpha
            vec4 q_sc = fx_src(q_gridUV);
            if (q_sc.a < mapThreshold * 0.01) continue;
        }
        // early distance cull (approx centre) before fractal fbm + v3 block;
        // margin covers disperse/fractal/spherical/kaleido/v3 displacement
        {
            vec3 q_pre = ga_rot(q_pos, radians(formRotX),
                                radians(formRotY + worldRotY), radians(formRotZ));
            vec2 q_preC = formPos * aurea.region.zw + q_pre.xy * q_s;
            float q_cullR = particleSize * 3.0 * q_s + (95.0 + abs(disperse)
                + abs(fractalDisplace) * 0.4 + abs(sphStrength) + kaleido * 2.2
                + length(vec2(transformOffsetX, transformOffsetY))
                + abs(transformScale - 100.0) * 4.0 + abs(modelScale - 100.0) * 3.0
                + (abs(displaceX) + abs(displaceY)) * 0.6
                + abs(audioDisplace) * 0.5) * q_s;
            if (length(q_px - q_preC) > q_cullR) continue;
        }
        // fractal field displacement
        vec2 q_fp = q_pos.xy * 0.0016 * fractalScale * 0.01
                  + vec2(q_tnow * flowEvolution * 0.22, q_tnow * flowEvolution * 0.13);
        float q_f = fx_fbm(q_fp, int(fractalComplexity + 0.5));
        q_f = pow(clamp(q_f, 0.0, 1.5), fractalGamma);
        float q_disp = (q_f - 0.5) * 2.0 * fractalDisplace;
        if (q_mapMode == 1 || q_mapMode == 3)
            q_disp += (q_mapV - mapThreshold * 0.01) * mapStrength * 2.2;
        q_pos.z += q_disp;
        q_pos.xy += ga_turb(q_pos, q_tnow * flowEvolution, q_id).xy * abs(fractalDisplace) * 0.10;
        // Curl flow: rotate the fractal gradient 90 degrees so
        // particles stream along iso-contours (divergence-free
        // swirl) rather than bunching at noise peaks.
        {
            float q_e2 = 0.035;
            float q_fx = fx_fbm(q_fp + vec2(q_e2, 0.0), 2);
            float q_fy = fx_fbm(q_fp + vec2(0.0, q_e2), 2);
            vec2 q_grad = vec2(q_fx - q_f, q_fy - q_f) / q_e2;
            q_pos.xy += vec2(-q_grad.y, q_grad.x)
                      * fractalDisplace * 0.16
                      * (0.4 + flowEvolution * 0.6);
        }
        // disperse + twist
        q_pos += normalize(q_r * 2.0 - 1.0 + vec3(0.001)) * disperse
               * (0.3 + ga_h(q_id + disperseSeed));
        float q_tw = radians(twist) * (q_pos.y / max(formSizeY, 1.0));
        float q_cs = cos(q_tw); float q_sn = sin(q_tw);
        q_pos.xz = mat2(q_cs, -q_sn, q_sn, q_cs) * q_pos.xz;
        // spherical field
        vec3 q_sph = vec3((sphPos - formPos) * aurea.region.zw / max(q_s, 0.01), 0.0);
        vec3 q_to = q_pos - q_sph;
        float q_sd = length(q_to);
        q_pos += normalize(q_to + vec3(0.001)) * sphStrength
               * exp(-q_sd * q_sd / max(sphRadius * sphRadius, 1.0));
        // kaleidospace fold
        if (kaleido > 0.5) {
            float q_k = kaleido * 0.01;
            q_pos.x = mix(q_pos.x, abs(q_pos.x) - formSizeX * 0.18, q_k);
            q_pos.z = mix(q_pos.z, abs(q_pos.z) - formSizeZ * 0.18, q_k);
        }
        q_pos = ga_rot(q_pos, radians(formRotX), radians(formRotY + worldRotY), radians(formRotZ));
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_pos.z, 140.0);
        vec2 q_center = formPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        float q_size = particleSize * (1.0 - sizeRandom * 0.01 * q_r.y);
        q_size *= 1.0 + fractalAffectSize * 0.01 * (q_f - 0.5);
        if (q_mapMode == 2 || q_mapMode == 3) q_size *= 0.55 + q_mapV * mapStrength * 0.014;
        if (q_shape == 1) q_size *= 0.45 + stringWidth * 0.011;
        float q_dof = dofEnable > 0.5
            ? clamp(abs(q_pos.z - focusDistance) / 900.0, 0.0, 2.0) * aperture * 0.01 : 0.0;
        q_size = max(q_size * (1.0 + q_dof * 1.7) * q_s * q_persp, 0.6);
        float q_op = particleOpacity * 0.01;
        q_op *= 1.0 - fractalAffectOpacity * 0.01 * clamp(0.5 - q_f, 0.0, 1.0);
        q_op *= exp(-q_dof * 0.9) * smoothstep(nearFarFade, nearFarFade * 0.3, abs(q_pos.z));
        q_col = gx_hue(q_col, (q_r.z - 0.5) * colorRandom * 1.8);

        // ---- v3 original controls ----
        {
            float q_audio = 0.0;
            if (audioLayer_connected) {
                vec4 q_ac = fx_straight(textureLod(audioLayer, q_gridUV, 0.0));
                q_audio = fx_luma(q_ac.rgb) * q_ac.a;
            } else {
                float q_band = clamp(log(max(audioFreqHigh, 201.0) / max(audioFreqLow, 20.0)) / 5.0, 0.2, 1.6);
                q_audio = (0.5 + 0.5 * sin(q_tnow * (2.0 + q_band * 4.0) + q_gridUV.x * 18.0))
                        * audioStrength * 0.01;
            }
            q_pos.z += q_audio * audioDisplace * (0.4 + audioFractal * 0.008);
            float q_mapK = mapOver < 0.5 ? 0.0 : 1.0;
            if (q_mapMode > 0 && mapLayer_connected) {
                vec2 q_muv = mapOver < 1.5 ? q_gridUV
                    : mapOver < 2.5 ? vec2(q_gridUV.x, fract(q_pos.z * 0.001 + mapTimeSpan * 0.05))
                    : vec2(q_gridUV.y, fract(q_pos.z * 0.001));
                vec4 q_mc2 = fx_straight(textureLod(mapLayer, q_muv, 0.0));
                float q_ml = fx_luma(q_mc2.rgb);
                if (mapColorFunction < 0.5) q_col = mix(q_col, q_mc2.rgb, 0.55 * q_mapK);
                else if (mapColorFunction < 1.5) { q_col = mix(q_col, q_mc2.rgb, 0.5 * q_mapK); q_op *= mix(1.0, q_mc2.a, 0.6 * q_mapK); }
                else if (mapColorFunction < 2.5) q_op *= mix(1.0, q_mc2.a, 0.8 * q_mapK);
                else q_op *= mix(1.0, q_ml, 0.8 * q_mapK);
                float q_md = mapDispFunction < 0.5 ? q_ml - 0.5
                    : mapDispFunction < 1.5 ? (q_mc2.r - q_mc2.b) : q_mc2.a - 0.5;
                q_pos.z += q_md * mapDispStrength * 1.6 * q_mapK * mapFractalStrength * 0.014;
                q_pos.xy += (q_mc2.rg - 0.5) * mapDisperseStrength * 0.9 * q_mapK;
                q_size *= 1.0 + (q_ml - 0.5) * mapSizeStrength * 0.014 * q_mapK;
                q_col = gx_hue(q_col, q_ml * mapRotateStrength * 0.55 * q_mapK);
            }
            float q_ft2 = flowLoop > 0.5 ? fract(q_tnow / max(loopTime, 0.25)) * loopTime : q_tnow;
            vec2 q_fuv = q_pos.xy * 0.0012 * fractalScale * 0.01
                + vec2(flowX, flowY) * q_ft2 + flowZ * q_ft2 * 0.6 + offsetEvolution;
            float q_fn = fx_fbm(q_fuv, int(clamp(float(fractalComplexity), 1.0, 6.0)));
            if (fractalSum > 0.5 && fractalSum < 1.5) q_fn = abs(q_fn * 2.0 - 1.0);
            else if (fractalSum > 1.5 && fractalSum < 2.5) q_fn = 1.0 - abs(q_fn * 2.0 - 1.0);
            else if (fractalSum > 2.5) q_fn = q_fn * q_fn * 1.5;
            q_fn = clamp(mix(0.5, q_fn, octaveMult * 0.014) * (0.75 + octaveScale * 0.00125)
                   + fractalAddSubtract, fractalMin, fractalMax);
            float q_strOver = fractalStrengthOver < 0.5 ? 1.0
                : fractalStrengthOver < 1.5 ? q_gridUV.x
                : fractalStrengthOver < 2.5 ? q_gridUV.y
                : fractalStrengthOver < 3.5 ? clamp(0.5 + q_pos.z * 0.001, 0.0, 1.0)
                : clamp(length(q_gridUV - 0.5) * 2.0, 0.0, 1.0);
            vec3 q_fdisp = vec3(displaceX, displaceY, displaceZ) * (q_fn - 0.5) * q_strOver;
            if (fractalDispMode > 0.5 && fractalDispMode < 1.5) q_fdisp.xy = vec2(0.0);
            else if (fractalDispMode > 1.5 && fractalDispMode < 2.5) q_fdisp.z = 0.0;
            else if (fractalDispMode > 2.5) q_fdisp = normalize(q_pos + vec3(0.001)) * length(q_fdisp);
            q_pos += q_fdisp * 0.55;
            q_pos += normalize(q_r * 2.0 - 1.0 + vec3(0.001)) * disperse
                   * disperseRandom * 0.006 * ga_h(q_id + 3.3);
            float q_tw2 = radians(twist) * 0.35 * (twistCenter * 0.01 - 0.5);
            if (twistAxis < 0.5) q_pos.xz = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.xz;
            else if (twistAxis < 1.5) q_pos.yz = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.yz;
            else if (twistAxis < 2.5) q_pos.xy = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.xy;
            else q_pos *= 1.0 + q_tw2 * 0.12;
            q_op *= 0.72 + sphFeather * 0.005;
            if (kaleidoX > 0.5) q_pos.x = mix(q_pos.x, abs(q_pos.x) - formSizeX * 0.16, kaleidoX * 0.01);
            if (kaleidoY > 0.5) q_pos.y = mix(q_pos.y, abs(q_pos.y) - formSizeY * 0.16, kaleidoY * 0.01);
            if (kaleidoZ > 0.5) q_pos.z = mix(q_pos.z, abs(q_pos.z) - formSizeZ * 0.16, kaleidoZ * 0.01);
            float q_kseg = float(kaleidoSegments);
            q_col = gx_hue(q_col, sin(atan(q_pos.y, q_pos.x + 0.001) * q_kseg) * kaleido * 0.35);
            q_pos = ga_rot(q_pos, radians(transformRotX), 0.0, radians(transformRotZ));
            q_pos = q_pos * transformScale * 0.01
                  + vec3(transformOffsetX, transformOffsetY, transformOffsetZ);
            if (baseSizeMode > 0.5) q_pos *= baseSizeMode > 1.5 ? 1.08 : 0.94;
            if (q_shape == 1) {
                q_size *= 0.55 + stringSize * 0.011;
                q_op *= stringOpacity * 0.01;
                if (stringType > 0.5) q_pos.xy = stringType > 1.5
                    ? vec2(q_pos.x * 0.7 + q_pos.y * 0.3, q_pos.y) : q_pos.yx;
            }
            q_pos *= 0.72 + modelScale * 0.0028;
            q_size *= 0.8 + modelNormalize * 0.004;
            q_size *= (0.72 + sphereFeather * 0.006)
                    * (sqrt(clamp(aspectRatio * 0.01, 0.1, 4.0)) * 0.82 + 0.18)
                    * (0.55 + particleAmount * 0.0045)
                    * (1.0 + q_audio * audioSize * 0.008);
            q_op *= (1.0 - opacityRandom * 0.01 * q_r.x)
                  * (1.0 + q_audio * audioOpacity * 0.004)
                  * smoothstep(farVanish, farStartFade, abs(q_pos.z) + 620.0)
                  * smoothstep(nearVanish, nearStartFade, -abs(q_pos.z) + 780.0);
            float q_prot = radians(particleRotX + particleRotY + particleRotZ)
                + (q_r.z - 0.5) * randomRotation * 0.05;
            if (orientToMotion > 0.5) q_prot += atan(q_pos.y, q_pos.x + 0.001);
            q_col *= 0.85 + 0.24 * cos(q_prot);
            if (setColorMode < 0.5) q_col = particleColor.rgb;
            else if (setColorMode > 1.5 && setColorMode < 2.5) q_col = gx_hue(q_col, (q_r.x - 0.5) * 160.0);
            else if (setColorMode > 2.5 && mapLayer_connected)
                q_col = mix(q_col, fx_straight(textureLod(mapLayer, q_gridUV, 0.0)).rgb, 0.6);
            if (particleUnmult > 0.5) q_col *= 1.22;
            q_col = fx_blend(q_col, q_col * 1.3, gx_blend_mode(particleBlend)) * 0.85 + q_col * 0.15;
            q_col *= 1.0 + glowOpacity * 0.002 * glowSize * 0.01;
            q_size *= 0.86 + glowFeather * 0.0022;
            if (renderMode > 2.5) q_op *= 0.55;
            else if (renderMode > 1.5) q_col *= 1.16;
            else if (renderMode > 0.5) q_size *= 1.2;
            if (motionBlur > 0.5) {
                q_size *= 1.0 + shutterAngle * 0.0004 * float(motionBlurLevels);
                q_pos.x += sin(q_tnow * 1.7 + q_id) * shutterAngle * 0.012;
            }
            q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_pos.z, 140.0);
            q_center = formPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        }
        vec2 q_d = q_px - q_center;
        float q_dist = length(q_d);
        float q_rad = max(q_size, 0.6);
        float q_extent = q_type == 2 ? q_rad * 4.0
            : q_type == 3 ? q_rad * 5.0
            : q_type == 4 ? q_rad * 2.0 : q_rad * 3.0;
        if (q_dist > q_extent) continue;  // cull before sprite math
        float q_shapeA = 0.0;
        if (q_type == 2) {
            vec2 q_ad = abs(q_d);
            q_shapeA = clamp(exp(-q_dist * q_dist / max(q_size * q_size * 0.5, 0.4))
                + 0.8 * (exp(-q_ad.y * q_ad.y / max(q_size * 0.35, 0.4)) * exp(-q_ad.x / max(q_size * 3.0, 1.0))
                       + exp(-q_ad.x * q_ad.x / max(q_size * 0.35, 0.4)) * exp(-q_ad.y / max(q_size * 3.0, 1.0))), 0.0, 1.4);
        } else if (q_type == 3) {
            float q_tt;
            vec2 q_dir2 = normalize(vec2(q_pos.x, q_pos.y * 0.4) + vec2(0.001));
            float q_sd2 = ga_seg(q_px, q_center - q_dir2 * q_size * 2.4,
                                 q_center + q_dir2 * q_size * 2.4, q_tt);
            q_shapeA = exp(-q_sd2 * q_sd2 / max(q_size * q_size * 0.3, 0.4));
        } else if (q_type == 4 && spriteLayer_connected) {
            vec2 q_suv = q_d / max(q_size * 2.0, 1.0) + 0.5;
            if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) continue;
            vec4 q_sc = fx_straight(textureLod(spriteLayer, q_suv, 0.0));
            q_col = q_sc.rgb; q_shapeA = q_sc.a;
        } else if (q_type == 0) {
            float q_rr = q_dist / max(q_size, 0.6);
            if (q_rr > 1.0) continue;
            vec2 q_lxy = q_d / max(q_size, 0.6);
            float q_nz = sqrt(max(1.0 - q_rr * q_rr, 0.0));
            vec3 q_sn = vec3(q_lxy, q_nz);
            float q_sdiff = clamp(dot(q_sn, normalize(vec3(-0.45, -0.55, 0.70))), 0.0, 1.0);
            q_col *= 0.28 + 0.95 * q_sdiff;
            q_col += vec3(pow(q_sdiff, 18.0) * 0.35);
            q_shapeA = smoothstep(1.0, 0.9, q_rr)
                     + exp(-q_rr * q_rr * 0.8) * 0.22 * (0.4 + glowAmount * 0.01);
        } else {
            // hot core + soft glow halo + bokeh disc with bright rim
            float q_rr2 = q_dist / q_rad;
            float q_core = exp(-q_rr2 * q_rr2 * 5.5);
            float q_halo = exp(-q_rr2 * q_rr2 * 0.55);
            float q_bokeh = smoothstep(1.15, 0.95, q_rr2)
                          * (0.30 + 0.70 * smoothstep(0.45, 1.0, q_rr2));
            q_shapeA = q_core * 1.55 + q_halo * (0.38 + glowAmount * 0.006)
                    + q_bokeh * 0.38 * (0.4 + aperture * 0.01);
            float q_hot = max(q_col.r, max(q_col.g, q_col.b));
            q_col = mix(q_col, vec3(1.0, 0.98, 0.94) * q_hot, q_core * 0.55);
            q_col *= 1.0 + glowAmount * 0.012 * q_halo;
        }
        float q_depthK = clamp(1.0 - q_pos.z * 0.00042, 0.45, 1.35);
        q_col *= q_depthK;
        q_col = mix(q_col, q_col * vec3(0.72, 0.84, 1.18),
                    clamp(q_pos.z * 0.0009, 0.0, 0.55));
        float q_a = clamp(q_shapeA * q_op * effectOpacity * 0.01, 0.0, 1.0);
        if (q_a < 0.0015) continue;
        // additive over source for Add/Screen; premultiplied over otherwise
        vec3 q_under = q_acc.rgb / max(q_acc.a, 1e-4);
        int q_tm = int(floor(transferMode + 0.5));
        if (q_tm == 1) {
            q_acc.rgb += q_col * q_a;
        } else if (q_tm == 2) {
            q_acc.rgb += q_col * (1.0 - clamp(q_under, 0.0, 1.0)) * q_a;
        } else {
            vec3 q_blended = fx_blend(q_under, q_col, gx_blend_mode(transferMode));
            float q_na = clamp(q_acc.a + q_a * (1.0 - q_acc.a), 0.0, 1.0);
            q_acc.rgb = mix(q_acc.rgb, q_blended * q_na, q_a);
        }
        q_acc.a = clamp(q_acc.a + q_a * (1.0 - q_acc.a), 0.0, 1.0);
    }
    return q_acc;
}
