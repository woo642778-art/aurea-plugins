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
    float q_tnow = aurea.time.x + 1.2; // pre-run
    int q_type = int(floor(particleType + 0.5));
    int q_etype = int(floor(emitterType + 0.5));
    int q_dmode = int(floor(directionMode + 0.5));
    int q_behav = int(floor(emitterBehavior + 0.5));
    for (int q_i = 0; q_i < 512; ++q_i) {  // 512/pass x 3 passes = 1536 analytic particles
        float q_id = float(q_i + 1024) + seed * 131.7;
        float q_active = clamp(particlesPerSec * lifeSec / 1536.0, 0.0, 1.0); // alive = pps*life, capped at 1536
        if (ga_h(q_id + 5.1) > q_active) continue;
        bool q_aux = (1024 >= 1024) && (q_i >= 274) && (auxEmit > 0.5);
        vec3 q_r = ga_r3(q_id);
        vec3 q_r2 = ga_r3(q_id + 91.3);
        float q_life = lifeSec * (1.0 - lifeRandom * 0.01 * q_r.x);
        float q_age;
        if (q_behav == 1) {
            q_age = mod(q_tnow, q_life + 0.6) - q_r.y * 0.12;
        } else {
            q_age = fract(q_tnow / q_life + q_r.y) * q_life;
        }
        if (q_aux) q_age -= 0.55 * q_life * (0.25 + 0.75 * q_r2.x);
        if (q_age < 0.0 || q_age > q_life) continue;
        float q_lt = q_age / q_life;
        // emitter origin (px, y down, origin at emitter point)
        vec3 q_org = vec3(0.0);
        if (q_etype == 1) q_org = (q_r2 - 0.5) * vec3(emitterSizeX, emitterSizeY, emitterSizeZ);
        else if (q_etype == 2) {
            vec3 q_d = normalize(q_r2 * 2.0 - 1.0 + vec3(0.001));
            q_org = q_d * pow(q_r.x, 0.333) * emitterSizeX * 0.5;
        } else if (q_etype == 3) {
            float q_gnx = max(float(gridParticlesX), 1.0);
            float q_gny = max(float(gridParticlesY), 1.0);
            float q_gidx = float(q_i + 1024);
            float q_gx = mod(q_gidx, q_gnx) / max(q_gnx - 1.0, 1.0) - 0.5;
            float q_gy = mod(floor(q_gidx / q_gnx), q_gny) / max(q_gny - 1.0, 1.0) - 0.5;
            float q_gz = floor(q_gidx / (q_gnx * q_gny));
            q_org = vec3(q_gx * emitterSizeX, q_gy * emitterSizeY,
                         (fract(q_gz * 0.6180339 + q_r.z * 0.3) - 0.5) * emitterSizeZ);
        } else if (q_etype == 4 && emitterLayer_connected) {
            vec2 q_luv = q_r2.xy;
            vec4 q_lc = textureLod(emitterLayer, q_luv, 0.0);
            if (q_lc.a < 0.25) continue;
            q_org = vec3((q_luv - emitterPos) * aurea.region.zw, 0.0);
        } else if (q_etype == 5) {
            float q_a = q_r2.x * 6.2831853;
            q_org = vec3(cos(q_a), sin(q_a) * 0.35, sin(q_a)) * emitterSizeX * 0.5 * sqrt(q_r2.y);
        }
        // initial direction
        vec3 q_dir = normalize(q_r * 2.0 - 1.0 + vec3(0.001, 0.37, 0.0));
        vec3 q_main = vec3(sin(directionAngle), -cos(directionAngle), 0.0); // angle param arrives in radians
        if (q_dmode == 1) q_dir = normalize(mix(q_main, q_dir, directionSpread * 0.01));
        else if (q_dmode == 2) q_dir = normalize(mix(q_main * (q_r.z > 0.5 ? 1.0 : -1.0), q_dir, directionSpread * 0.01));
        else if (q_dmode == 3) q_dir = normalize(vec3(q_dir.x, q_dir.y * 0.18, q_dir.z));
        else if (q_dmode == 4) q_dir = normalize(q_org + vec3(0.001, -0.2, 0.0));
        float q_vel = velocity * (1.0 - velocityRandom * 0.01 * (q_r2.z * 2.0 - 1.0));
        if (q_behav == 2) q_vel *= 0.4 + q_r.x;
        vec3 q_v0 = q_dir * q_vel;
        float q_drag = airResistance * 0.012;
        float q_travel = q_drag > 0.001 ? (1.0 - exp(-q_drag * q_age)) / q_drag : q_age;
        vec3 q_pos = q_org + q_v0 * q_travel;
        q_pos += vec3(windX, windY, 0.0) * q_age * (0.35 + airResistance * 0.006);
        q_pos.y += 0.5 * gravity * q_age * q_age * exp(-q_drag * q_age * 0.6);
        // spin around emitter Y axis
        float q_spin = radians(spinAmount) * q_age;
        float q_cs = cos(q_spin); float q_sn = sin(q_spin);
        q_pos.xz = mat2(q_cs, -q_sn, q_sn, q_cs) * q_pos.xz;
        // turbulence, fading in over life
        float q_tfade = smoothstep(0.0, 0.35, q_lt);
        q_pos += ga_turb(q_pos, q_tnow * turbEvolution, q_id) * turbAffectPos * q_tfade * 0.35;
        // spherical field push/pull
        vec2 q_sphPx = sphPos * aurea.region.zw;
        vec3 q_toSph = q_pos + vec3(emitterPos * aurea.region.zw, 0.0)
                      - vec3(q_sphPx, 0.0);
        float q_sd = length(q_toSph);
        q_pos += normalize(q_toSph + vec3(0.001)) * sphStrength
               * exp(-q_sd * q_sd / max(sphRadius * sphRadius, 1.0)) * q_age * 0.4;
        // Floor collision: analytic bounce series on the ballistic
        // Y trajectory (impact times solved exactly, restitution and
        // friction per impact, rest + slide at the end) instead of a
        // single mirrored overshoot that grew with age.
        float q_floor = floorY * 0.01 * aurea.region.w;
        float q_worldY = emitterPos.y * aurea.region.w + q_pos.y;
        float q_bounceVelY = 0.0;
        float q_bounces = 0.0;
        if (bounce > 0.5 && floorMode < 1.5 && gravity > 1.0) {
            float q_y = emitterPos.y * aurea.region.w + q_org.y;
            float q_vy = q_v0.y;
            float q_remain = q_age;
            float q_rest = clamp(bounce * 0.01
                                 * (0.85 + bounceRandom * 0.003 * q_r.x),
                                 0.0, 0.92);
            float q_fricK = clamp(0.94 - bounceRandom * 0.0012, 0.55, 0.98);
            for (int q_k = 0; q_k < 6; ++q_k) {
                float q_dy = (q_floor - particleSize * 0.4) - q_y;
                float q_disc = q_vy * q_vy + 2.0 * gravity * q_dy;
                float q_thit = q_disc > 0.0
                    ? (-q_vy + sqrt(q_disc)) / gravity : 1e5;
                if (q_thit < 0.0 || q_remain < q_thit) {
                    q_y += q_vy * q_remain
                         + 0.5 * gravity * q_remain * q_remain;
                    q_vy += gravity * q_remain;
                    q_remain = 0.0;
                    break;
                }
                q_y = q_floor - particleSize * 0.4;
                q_vy = (q_vy + gravity * q_thit) * -q_rest;
                q_remain -= q_thit;
                q_bounces += 1.0;
                q_pos.x *= q_fricK;
                if (abs(q_vy) < 28.0) {
                    q_vy = 0.0;
                    q_remain = 0.0;
                    break;
                }
            }
            if (q_bounces > 0.5) {
                q_pos.y = q_y - emitterPos.y * aurea.region.w;
                q_worldY = q_y;
                q_bounceVelY = q_vy;
            }
        }
        q_pos = ga_rot(q_pos, 0.0, radians(worldRotY), 0.0);
        float q_persp = (camZoom * 0.01) * 1400.0 / max(1400.0 + q_pos.z, 120.0);
        vec2 q_center = emitterPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        // size / opacity / colour over life
        float q_size = particleSize * (1.0 - sizeRandom * 0.01 * q_r.y)
                     * ga_overlife(sizeOverLife, q_lt);
        q_size *= 1.0 + 0.25 * sin(q_tnow * 2.0 + q_id * 7.0) * q_tfade;
        float q_dof = clamp(abs(q_pos.z - focusDistance) / 900.0, 0.0, 2.0) * aperture * 0.01;
        q_size *= (1.0 + q_dof * 1.6) * q_s * q_persp;
        if (q_aux) q_size *= auxSize * 0.01;
        q_size = max(q_size, 0.6);
        float q_op = particleOpacity * 0.01 * (1.0 - opacityRandom * 0.01 * q_r.z)
                   * ga_overlife(opacityOverLife, q_lt);
        q_op *= exp(-q_dof * 0.9);
        q_op *= smoothstep(1100.0, 275.0, abs(q_pos.z));
        if (q_aux) q_op *= auxOpacity * 0.01;
        vec3 q_col = ga_grad(colorBirth.rgb, colorMid.rgb, colorDeath.rgb, q_lt);
        q_col = gx_hue(q_col, (q_r2.x - 0.5) * 45.0);
        if (q_aux) q_col = mix(q_col, auxColor.rgb, 0.65);
        if (q_op < 0.002) continue;
        // early distance cull before the expensive v3/fbm block; margin covers
        // v3 displacement (turb/spin/velocity-dist/world offset/rotations)
        float q_cullR = q_size * 3.0 + (80.0 + turbAffectPos * 0.9
            + abs(spinAmplitude) + abs(velocity) * 0.28
            + length(vec2(worldOffsetX, worldOffsetY))
            + (abs(emitterRotX) + abs(emitterRotY) + abs(emitterRotZ)
               + abs(worldRotX) + abs(worldRotZ)) * 6.0) * q_s;
        if (length(q_px - q_center) > q_cullR) continue;

        // ---- v3 original controls (functional mapping) ----
        {
            float q_pr = preRun * 0.35;
            q_pos.z += emitterPosZ + windZ * q_age * 0.4;
            q_pos.xy += vec2(worldOffsetX, worldOffsetY);
            q_pos = ga_rot(q_pos, radians(emitterRotX + worldRotX),
                           radians(emitterRotY), radians(emitterRotZ + worldRotZ));
            float q_gridQ = 0.0;
            if (q_etype == 3) {
                vec3 q_cell = vec3(emitterSizeX / max(float(gridParticlesX), 1.0),
                                   emitterSizeY / max(float(gridParticlesY), 1.0),
                                   emitterSizeZ / max(float(gridParticlesZ), 1.0));
                q_gridQ = gridType < 0.5 ? 0.85 : (gridType < 1.5 ? 0.45 : 0.15);
                q_pos = mix(q_pos, floor(q_pos / max(q_cell, vec3(4.0))) * q_cell, q_gridQ * 0.35);
            }
            float q_vdist = velocityDist < 0.5 ? (q_r.x + q_r.y - 1.0)
                          : velocityDist < 1.5 ? (q_r.x * 2.0 - 1.0)
                          : sign(q_r.x - 0.5) * (0.55 + 0.45 * q_r.y);
            q_pos += q_dir * q_vdist * velocity * 0.10 * q_age;
            q_pos += vec3(windX, windY, windZ) * velocityFromMotion * 0.0012 * q_age;
            q_pos.y += physicsModel > 1.5 ? sin(q_age * 2.2 + q_id) * 14.0 * q_lt : 0.0;
            q_pos *= 0.72 + physicsTimeFactor * 0.0028;
            float q_spinFade = smoothstep(0.0, max(fadeInSpin, 0.01), q_age);
            float q_spinAmp = spinAmplitude * q_spinFade
                * sin(q_age * spinFrequency * 6.2831853 + q_id + q_pr);
            q_pos.x += q_spinAmp;
            q_pos.y += q_spinAmp * 0.45 * cos(q_age * spinFrequency * 4.4 + q_id);
            float q_tfade2 = turbFadeCurve < 0.5 ? clamp(q_age / max(turbFadeIn, 0.01), 0.0, 1.0)
                : smoothstep(0.0, max(turbFadeIn, 0.01), q_age);
            if (turbFadeCurve > 2.5) q_tfade2 = sqrt(q_tfade2);
            vec2 q_tuv = q_pos.xy * 0.0011 * turbScale * 0.01
                + vec2(turbOffsetX, turbOffsetY)
                + vec2(windX, windY) * turbMoveWithWind * 0.000012 * q_tnow
                + turbEvolutionOffset;
            float q_tn = fx_fbm(q_tuv + q_pr * 0.13, int(clamp(float(turbComplexity), 1.0, 7.0)));
            q_tn = mix(0.5, q_tn, turbOctaveMult * 0.014)
                 * (0.75 + turbOctaveScale * 0.00125);
            q_pos.xy += (vec2(q_tn, fx_fbm(q_tuv + 31.7, 3)) - 0.5)
                      * turbAffectPos * 0.55 * q_tfade2;
            q_pos.z += (q_tn - 0.5) * turbAffectPos * 0.4 * q_tfade2;
            q_size *= 1.0 + (q_tn - 0.5) * turbAffectSize * 0.016 * q_tfade2;
            q_size *= 0.55 + particleAmount * 0.0045;
            q_size *= 1.0 + (ppsModifier - 100.0) * 0.0006;
            q_size *= 0.72 + sphereFeather * 0.006;
            q_size *= sqrt(clamp(aspectRatio * 0.01, 0.1, 4.0)) * 0.82 + 0.18;
            float q_clip = floor(ga_h(q_id + seed) * float(spriteClips));
            q_col = gx_hue(q_col, q_clip * 22.0
                + (spriteTimeSampling > 1.5 ? fract(q_tnow * 0.7 + q_r.x) * 36.0
                   : spriteTimeSampling > 0.5 ? ga_h(q_id + 8.0) * 30.0 : 0.0));
            if (layerSampling > 0.5) q_col = gx_hue(q_col, (ga_h(q_id + 4.4) - 0.5) * 40.0 * layerSampling);
            if (layerRgbUsage > 0.5) {
                if (layerRgbUsage < 1.5) q_pos.xy += (q_r2.xy - 0.5) * 90.0 * q_age;
                else if (layerRgbUsage < 2.5) q_col = mix(q_col, q_r2, 0.45);
                else q_size *= 0.6 + q_r2.x * 0.9;
            }
            float q_rot = radians(particleRotZ)
                + q_age * radians(rotSpeedX + rotSpeedY + rotSpeedZ) * 0.34
                * (1.0 + (q_r.z - 0.5) * randomSpeedRotate * 0.02)
                + (q_r.x - 0.5) * randomRotation * 0.05;
            if (orientToMotion > 0.5) q_rot += atan(q_v0.y, q_v0.x + 0.001);
            q_col *= 0.82 + 0.28 * cos(q_rot);
            q_size *= 0.9 + 0.18 * abs(sin(q_rot));
            if (setColorMode < 0.5) q_col = colorBirth.rgb;
            else if (setColorMode > 1.5 && setColorMode < 2.5)
                q_col = ga_grad(colorBirth.rgb, colorMid.rgb, colorDeath.rgb, ga_h(q_id + 2.2));
            else if (setColorMode > 2.5) q_col = mix(q_col, q_r, 0.35);
            q_col = gx_hue(q_col, (ga_h(q_id + 6.6) - 0.5) * colorRandom * 1.6);
            if (particleUnmult > 0.5) q_col *= 1.25;
            q_col = fx_blend(q_col, q_col * 1.35, gx_blend_mode(particleBlend)) * 0.82 + q_col * 0.18;
            q_col *= 1.0 + glowOpacity * 0.0022 * glowSize * 0.01;
            q_size *= 0.86 + glowFeather * 0.0022;
            float q_streakK = 0.6 + float(noStreaks) * 0.08;
            q_col *= 1.0 + (ga_h(q_id + seed) - 0.5) * 0.22 * q_streakK;
            q_size *= 0.82 + streakSize * 0.0018;
            if (shadingEnable > 0.5) {
                float q_ld = length(q_pos) + 1.0;
                float q_fall = lightFalloff < 0.5 ? 1.0
                    : lightFalloff < 1.5 ? pow(nominalDistance / (q_ld + nominalDistance * 0.55), 1.4)
                    : nominalDistance / (q_ld + nominalDistance * 0.55);
                float q_shade = shadingAmbient * 0.01
                    + shadingDiffuse * 0.01 * q_fall * (0.45 + 0.55 * clamp(1.0 - q_lt, 0.0, 1.0));
                float q_spec = pow(clamp(1.0 - q_lt, 0.0, 1.0), specularSharpness * 0.12)
                    * specularAmount * 0.006;
                q_col = q_col * clamp(q_shade, 0.08, 2.4)
                      + vec3(q_spec);
                float q_shadowK = (q_aux ? shadowletAux : shadowletMain) * 0.01
                    * shadowletOpacity * 0.01 * smoothstep(0.35, 1.0, q_lt);
                q_col = mix(q_col, shadowletColor.rgb, clamp(q_shadowK, 0.0, 0.75));
            }
            q_op *= smoothstep(farVanish, farStartFade, abs(q_pos.z) + 620.0)
                  * smoothstep(nearVanish, nearStartFade, -abs(q_pos.z) - 120.0 + 900.0);
            q_op *= 1.0 - obscurationAmt * 0.006 * q_r2.y;
            if (renderMode > 2.5) q_op *= 0.55;
            else if (renderMode > 1.5) q_col *= 1.18;
            else if (renderMode > 0.5) q_size *= 1.22;
            if (motionBlur > 0.5) {
                q_size *= 1.0 + shutterAngle * 0.00045 * float(motionBlurLevels);
                q_op *= 0.94 + 0.06 * cos(radians(shutterPhase));
                q_pos.xy += q_v0.xy * (motionBlurType * 0.004 + 0.002) * shutterAngle * 0.01;
            }
            // bounce / collision / floor refinements
            if (floorMode > 1.5) q_pos.y -= max(q_worldY - q_floor, 0.0) * 0.0;
            else if (collisionEvent > 1.5 && collisionEvent < 2.5 && q_worldY > q_floor) q_op *= 0.25;
            else if (collisionEvent > 0.5 && collisionEvent < 1.5 && q_worldY > q_floor)
                q_pos.y = q_floor - emitterPos.y * aurea.region.w;
            q_pos.x += slideAmount * 0.35 * max(q_worldY - q_floor, 0.0) * 0.02
                     * (0.6 + bounceRandom * 0.008);
            q_pos.y -= bounceRandom * 0.12 * ga_h(q_id + 9.1) * max(q_worldY - q_floor, 0.0) * 0.01;
            q_op *= 0.75 + sphFeather * 0.004;
            if (q_aux) {
                float q_auxGate = step(ga_h(q_id + 12.3), auxProbability * 0.01)
                    * step(startEmitLife * 0.01, q_lt) * step(q_lt, stopEmitLife * 0.01);
                q_op *= q_auxGate * (0.35 + auxEmitRate * 0.0065)
                      * ga_overlife(auxOpacityOverLife, clamp(q_age / max(auxLife, 0.05), 0.0, 1.0));
                q_size *= ga_overlife(auxSizeOverLife, clamp(q_age / max(auxLife, 0.05), 0.0, 1.0))
                        * (0.8 + auxFeather * 0.004);
                q_pos += q_v0 * auxVelocity * 0.0016 * q_age * inheritVelocity * 0.01;
                q_pos.y += auxGravity * 0.55 * q_age * q_age;
                q_pos.xy += vec2(windX, windY) * auxWindAffect * 0.0009 * q_age
                          + (ga_r3(q_id + 55.0).xy - 0.5) * auxTurbPosition * 0.9
                          + ga_turb(q_pos, q_tnow, q_id).xy * auxTurbPosition * 0.16;
                q_pos *= 1.0 - auxAirResistance * 0.0012 * q_age;
                q_col = mix(auxColor.rgb, q_col, auxColorFromMain * 0.01);
                q_col = gx_hue(q_col, q_age * auxRotateSpeed * 0.22);
                if (auxType > 1.5 && auxType < 2.5) q_size *= 1.25;
                else if (auxType > 2.5) q_size *= 0.72;
                else if (auxType < 0.5) q_col *= 0.88;
            }
        }
        // screen-space velocity for streaks / motion blur
        q_persp = (camZoom * 0.01) * 1400.0 / max(1400.0 + q_pos.z, 120.0);
        q_center = emitterPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        vec2 q_svel = q_v0.xy * q_s * q_persp;
        q_svel.y += gravity * q_age * q_s * q_persp;
        if (q_bounces > 0.5) q_svel.y = q_bounceVelY * q_s * q_persp;
        vec2 q_d = q_px - q_center;
        float q_dist = length(q_d);
        float q_rad = max(q_size, 0.6);
        float q_extent = q_type == 3
            ? q_rad * 3.0 + length(q_svel) * (0.04 + streakLength * 0.0012)
            : q_type == 2 ? q_rad * 4.0
            : q_type == 4 ? q_rad * 2.0 : q_rad * 3.0;
        if (q_dist > q_extent) continue;  // cull before sprite math
        float q_shape = 0.0;
        if (q_type == 3) {
            float q_tt;
            vec2 q_tail = -q_svel * (0.04 + streakLength * 0.0012);
            float q_sd2 = ga_seg(q_px, q_center, q_center + q_tail, q_tt);
            q_shape = exp(-q_sd2 * q_sd2 / max(q_size * q_size * 0.35, 0.4)) * (1.0 - q_tt * 0.65);
        } else if (q_type == 2) {
            vec2 q_ad = abs(q_d);
            float q_core = exp(-q_dist * q_dist / max(q_size * q_size * 0.5, 0.4));
            float q_spike = exp(-q_ad.y * q_ad.y / max(q_size * 0.35, 0.4)) * exp(-q_ad.x / max(q_size * 3.2, 1.0))
                          + exp(-q_ad.x * q_ad.x / max(q_size * 0.35, 0.4)) * exp(-q_ad.y / max(q_size * 3.2, 1.0));
            q_shape = clamp(q_core + q_spike * 0.8, 0.0, 1.4);
        } else if (q_type == 4 && spriteLayer_connected) {
            vec2 q_suv = q_d / max(q_size * 2.0, 1.0) + 0.5;
            if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) continue;
            vec4 q_sc = fx_straight(textureLod(spriteLayer, q_suv, 0.0));
            q_col = q_sc.rgb; q_shape = q_sc.a;
        } else if (q_type == 5) {
            vec2 q_rd = fx_rot(q_d, q_id + q_age * 0.7);
            vec2 q_ad = abs(q_rd) / max(q_size, 0.6);
            q_shape = smoothstep(1.0, 0.82, max(q_ad.x, q_ad.y));
            q_col *= 0.65 + 0.35 * clamp(1.0 - q_rd.x / max(q_size, 0.6), 0.0, 1.0);
        } else if (q_type == 0) {
            float q_rr = q_dist / max(q_size, 0.6);
            if (q_rr > 1.0) continue;
            vec2 q_lxy = q_d / max(q_size, 0.6);
            float q_nz = sqrt(max(1.0 - q_rr * q_rr, 0.0));
            vec3 q_sn = vec3(q_lxy, q_nz);
            float q_sdiff = clamp(dot(q_sn, normalize(vec3(-0.45, -0.55, 0.70))), 0.0, 1.0);
            q_col *= 0.28 + 0.95 * q_sdiff;
            q_col += vec3(pow(q_sdiff, 18.0) * 0.35);
            q_shape = smoothstep(1.0, 0.9, q_rr)
                    + exp(-q_rr * q_rr * 0.8) * 0.22 * (0.4 + glowAmount * 0.01);
        } else {
            // hot core + soft glow halo + bokeh disc with bright rim
            float q_rr2 = q_dist / q_rad;
            float q_core = exp(-q_rr2 * q_rr2 * 5.5);
            float q_halo = exp(-q_rr2 * q_rr2 * 0.55);
            float q_bokeh = smoothstep(1.15, 0.95, q_rr2)
                          * (0.30 + 0.70 * smoothstep(0.45, 1.0, q_rr2));
            q_shape = q_core * 1.55 + q_halo * (0.38 + glowAmount * 0.006)
                    + q_bokeh * 0.38 * (0.4 + aperture * 0.01);
            float q_hot = max(q_col.r, max(q_col.g, q_col.b));
            q_col = mix(q_col, vec3(1.0, 0.98, 0.94) * q_hot, q_core * 0.55);
            q_col *= 1.0 + glowAmount * 0.012 * q_halo;
        }
        // Signed depth cue: back particles dim and cool, front
        // particles brighten (additive passes have no depth sort).
        float q_depthK = clamp(1.0 - q_pos.z * 0.00042, 0.45, 1.35);
        q_col *= q_depthK;
        q_col = mix(q_col, q_col * vec3(0.72, 0.84, 1.18),
                    clamp(q_pos.z * 0.0009, 0.0, 0.55));
        float q_a = clamp(q_shape * q_op * effectOpacity * 0.01, 0.0, 1.0);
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
