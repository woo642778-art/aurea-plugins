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

vec3 ga_path(float q_t) {
    float q_a = q_t * 6.2831853;
    int q_shape = int(floor(pathShape + 0.5));
    vec3 q_p;
    if (q_shape == 0) q_p = vec3(cos(q_a), sin(q_a) * 0.72, sin(q_a * 2.0) * 0.22);
    else if (q_shape == 1) q_p = vec3(q_t * 2.0 - 1.0, sin(q_a * 0.5) * 0.12, 0.0);
    else if (q_shape == 3) q_p = vec3(q_t * 2.0 - 1.0, sin(q_a * 2.0) * 0.34, cos(q_a * 2.0) * 0.18);
    else if (q_shape == 4) {
        float q_r = 0.15 + 0.85 * q_t;
        q_p = vec3(cos(q_a * 3.0) * q_r, sin(q_a * 3.0) * q_r * 0.78, (q_t - 0.5) * 0.5);
    } else if (q_shape == 5) {
        q_p = vec3(sin(q_a), sin(q_a * 2.0) * 0.42, cos(q_a) * 0.28);
    } else {
        q_p = vec3(cos(q_a), sin(q_a) * 0.66, sin(q_a * 3.0 + pathSeed) * 0.30);
        vec2 q_n = vec2(fx_fbm(vec2(q_t * 3.0 * fractalLength * 0.01, pathSeed),
                               3) - 0.5,
                        fx_fbm(vec2(pathSeed + 40.0, q_t * 3.0), 3) - 0.5);
        q_p.xy += q_n * 0.55;
    }
    if (gridify > 0.5) q_p = floor(q_p * 7.0 + 0.5) / 7.0;
    q_p *= pathSize * 0.5;
    float q_fa = fractalAmp * (fx_fbm(vec2(q_t * 4.0 * fractalFreq * 0.01,
        aurea.time.x * fractalEvolution * 0.3 + pathSeed), 3) - 0.5);
    q_p.z += q_fa;
    q_p.y += q_fa * 0.4;
    return ga_rot(q_p, radians(worldRotX), radians(worldRotY), 0.0);
}

vec4 aurea_main(vec2 q_uv) {
    vec2 q_px = fx_px(q_uv);
    float q_s = aurea.region.w / 1080.0;
    vec2 q_center = pathCenter * aurea.region.zw;
    float q_best = 1e6; float q_bestT = 0.0; vec3 q_bestP = vec3(0.0);
    float q_bestScore = 1e6; float q_bestSide = 1.0;
    vec2 q_bestTangent = vec2(1.0, 0.0);
    vec2 q_prev = vec2(0.0); bool q_first = true;
    float q_start = startPath * 0.01; float q_end = endPath * 0.01;
    // coarse-to-fine path sampling: 64 coarse segments locate the nearest
    // stretch, then 48 refine segments inside it -> effective path resolution
    // 1/1536 (32x the old 1/48) for ~112 path evals instead of 1536.
    for (int q_i = 0; q_i <= 64; ++q_i) {
        float q_t = float(q_i) / 64.0;
        vec3 q_p3 = ga_path(q_t);
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_p3.z, 160.0);
        vec2 q_sp = q_center + q_p3.xy * q_s * q_persp;
        if (!q_first && q_t >= q_start && q_t <= q_end + 0.016) {
            float q_tt;
            float q_d = ga_seg(q_px, q_prev, q_sp, q_tt);
            // Depth-biased score: at a crossing the front stretch of
            // tube occludes the back one instead of whichever centre
            // line happens to be a pixel closer.
            float q_score = q_d + clamp(q_p3.z, -420.0, 620.0) * 0.030;
            if (q_score < q_bestScore) {
                q_bestScore = q_score;
                q_best = q_d;
                q_bestT = mix(q_t - 1.0 / 64.0, q_t, q_tt);
                q_bestP = q_p3;
                vec2 q_tan = normalize(q_sp - q_prev + vec2(0.001));
                q_bestTangent = q_tan;
                vec2 q_closest = mix(q_prev, q_sp, q_tt);
                q_bestSide = sign(q_tan.x * (q_px.y - q_closest.y)
                                - q_tan.y * (q_px.x - q_closest.x) + 0.001);
            }
        }
        q_prev = q_sp; q_first = false;
    }
    {
        float q_lo = clamp(q_bestT - 1.0 / 64.0, q_start, q_end);
        float q_hi = clamp(q_bestT + 1.0 / 64.0, q_start, q_end);
        vec2 q_rprev = vec2(0.0); bool q_rfirst = true;
        for (int q_i = 0; q_i <= 48; ++q_i) {
            float q_t = mix(q_lo, q_hi, float(q_i) / 48.0);
            vec3 q_p3 = ga_path(q_t);
            float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_p3.z, 160.0);
            vec2 q_sp = q_center + q_p3.xy * q_s * q_persp;
            if (!q_rfirst) {
                float q_tt;
                float q_d = ga_seg(q_px, q_rprev, q_sp, q_tt);
                float q_score = q_d + clamp(q_p3.z, -420.0, 620.0) * 0.030;
                if (q_score < q_bestScore) {
                    q_bestScore = q_score;
                    q_best = q_d;
                    q_bestT = mix(q_t - (q_hi - q_lo) / 48.0, q_t, q_tt);
                    q_bestP = q_p3;
                    vec2 q_tan = normalize(q_sp - q_rprev + vec2(0.001));
                    q_bestTangent = q_tan;
                    vec2 q_closest = mix(q_rprev, q_sp, q_tt);
                    q_bestSide = sign(q_tan.x * (q_px.y - q_closest.y)
                                    - q_tan.y * (q_px.x - q_closest.x) + 0.001);
                }
            }
            q_rprev = q_sp; q_rfirst = false;
        }
    }
    float q_t = q_bestT;
    float q_taper = 1.0;
    if (taperEnable > 0.5) {
        q_taper = smoothstep(q_start, max(startTaper * 0.01, q_start + 0.001), q_t)
                * (1.0 - smoothstep(min(endTaper * 0.01, q_end - 0.001), q_end, q_t));
        q_taper = pow(clamp(q_taper, 0.0, 1.0), 0.65);
    }
    float q_offT = fract(q_t + offsetAmount * 0.01);
    if (offsetSize > 0.5 && taperEnable > 0.5)
        q_taper *= 0.35 + 0.65 * sin(q_offT * 3.14159265);
    int q_mode = int(floor(segmentMode + 0.5));
    float q_segPhase = fract(q_t * float(segments));
    float q_width = segmentSize * 0.5 * q_taper * q_s * (camZoom * 0.01);
    float q_cross = q_best / max(q_width, 0.6);   // 0 centre .. 1 edge
    float q_alpha = 0.0;
    float q_shade = 0.0;
    if (q_mode == 2) {          // repeat spheres: bead profile along path
        float q_bead = sin(q_segPhase * 3.14159265);
        q_width *= 0.35 + 0.65 * q_bead;
        q_cross = q_best / max(q_width, 0.6);
        q_alpha = smoothstep(1.0, 0.86, q_cross);
        q_shade = sqrt(max(1.0 - q_cross * q_cross, 0.0)) * (0.5 + 0.5 * q_bead);
    } else if (q_mode == 1) {   // repeat N-gon blocks
        float q_block = smoothstep(0.0, 0.12, q_segPhase)
                      * (1.0 - smoothstep(0.72, 0.88, q_segPhase));
        float q_facet = abs(fract(q_t * float(sides) + twistZ * q_t / 360.0) - 0.5) * 2.0;
        q_alpha = smoothstep(1.0, 0.9, q_cross) * q_block;
        q_shade = (1.0 - q_cross * 0.7) * (0.55 + 0.45 * q_facet);
    } else if (q_mode == 3) {   // ribbon: twisting flat band
        float q_tw = cos(radians(twistZ) * q_t + q_t * 6.2831853);
        float q_w = q_width * (0.25 + 0.75 * abs(q_tw)) * sizeX * 0.01;
        q_cross = q_best / max(q_w, 0.6);
        q_alpha = smoothstep(1.0, 0.92, q_cross);
        q_shade = clamp(0.35 + 0.65 * abs(q_tw), 0.0, 1.0) * (1.0 - q_cross * 0.35);
        if (q_tw < 0.0) q_shade *= 0.55;   // back face darker
    } else {                    // extruded tube
        float q_facet = abs(fract(atan(q_cross, 1.0) * float(sides) / 3.14159265
                            + twistZ * q_t / 360.0) - 0.5) * 2.0;
        q_alpha = smoothstep(1.0, 0.88, q_cross);
        q_shade = sqrt(max(1.0 - q_cross * q_cross, 0.0));
        if (shaderMode > 0.5 && shaderMode < 1.5) q_shade *= 0.7 + 0.3 * q_facet;
        q_shade *= 1.0 - chamfer * 0.004 * smoothstep(0.75, 1.0, q_cross);
    }
    if (orientPath < 0.5) q_shade *= 0.82;
    q_width *= mix(sizeY, sizeX, 0.5) * 0.01 / max(sizeX * 0.01, 0.05) * 0.5 + 0.5;
    // True tube normal from the signed cross-section: the highlight
    // sits on the lit side of the tube and rolls around it as the
    // path turns, instead of a fixed centre stripe.
    vec2 q_perp = vec2(-q_bestTangent.y, q_bestTangent.x) * q_bestSide;
    float q_crossS = clamp(q_cross, 0.0, 1.0) * q_bestSide;
    vec3 q_normal = normalize(vec3(q_perp * q_crossS,
                                   sqrt(max(1.0 - q_crossS * q_crossS, 0.0))));
    vec3 q_lightDir = normalize(vec3(sin(lightAngle), -0.55,
                                     -cos(lightAngle) * 0.45));
    float q_ndl = clamp(dot(q_normal, q_lightDir), 0.0, 1.0);
    float q_light = 0.25 + 0.75 * q_ndl;
    vec3 q_albedo = mix(materialColor.rgb, colorAlt.rgb,
                        offsetColor > 0.5 ? q_offT : q_t);
    if (textureAmount > 0.5 && textureLayer_connected) {
        vec3 q_tex = fx_straight(textureLod(textureLayer,
            vec2(q_t * 4.0, q_cross * 0.5), 0.0)).rgb;
        q_albedo = mix(q_albedo, q_tex, textureAmount * 0.01);
    }
    vec3 q_col = q_albedo * (ambient * 0.01 + diffuse * 0.01
               * mix(q_shade, q_ndl, 0.72) * (0.55 + 0.45 * q_light));
    q_col += q_albedo * pow(q_ndl, 3.0) * 0.30;
    // soft glow halo outside the silhouette (bokeh-ish falloff)
    float q_halo = exp(-pow(max(q_cross - 1.0, 0.0) * 1.8, 2.0)) * 0.32
                 * (0.35 + finishGlow * 0.01);
    if (q_alpha < q_halo) q_col = mix(q_col, q_albedo * 1.7, 0.65);
    q_alpha = max(q_alpha, q_halo);
    vec3 q_half = normalize(q_lightDir + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(clamp(dot(q_normal, q_half), 0.0, 1.0),
                       24.0 + specularSharpness * 0.6)
                 * specular * 0.01 * (0.4 + 0.6 * q_light);
    q_col += mix(vec3(1.0), q_albedo, metal * 0.01) * q_spec;
    if (shaderMode > 1.5) {
        float q_wire = smoothstep(0.06, 0.0, abs(q_segPhase - 0.5) - 0.42)
                     + smoothstep(0.05, 0.0, abs(q_cross - 0.97));
        q_alpha *= clamp(q_wire, 0.0, 1.0);
        q_col = q_albedo * 1.2;
    }

    // ---- v3 original controls ----
    {
        float q_segId = floor(q_t * float(segments));
        vec3 q_rnd = ga_r3(q_segId + randomSeed + (uniqueSeedsRepeat > 0.5 ? 17.0 : 0.0));
        q_alpha *= clamp(1.0 + (q_rnd.x - 0.5) * randomSize * 0.012, 0.05, 2.0);
        q_col = gx_hue(q_col, (q_rnd.y - 0.5) * randomRotation * 0.55
                     + segmentRotX * 0.08 + segmentRotY * 0.08 + segmentRotZ * 0.08
                     + offsetRotation * q_t + worldRotZ * 0.15
                     + pathRotX * 0.06 + pathRotY * 0.06 + pathRotZ * 0.06);
        q_shade *= 0.9 + segmentSizeZ * 0.001;
        float q_taper2 = taperCurve < 0.5 ? q_taper
            : taperCurve < 1.5 ? sqrt(max(q_taper, 0.0))
            : taperCurve < 2.5 ? q_taper * q_taper
            : sin(clamp(q_t, 0.0, 1.0) * 3.14159265);
        q_alpha *= mix(0.82 + startSize * 0.01, 0.82 + endSize * 0.01, q_t)
                 * (0.55 + 0.45 * q_taper2) * offsetScale * 0.01;
        if (capsEnable > 0.5) q_alpha *= 0.82 + 0.28 * smoothstep(0.0, 0.04, q_t)
                                        * smoothstep(1.0, 0.96, q_t);
        if (breakSides > 0.5) q_col *= 0.92 + 0.16 * abs(fract(q_t * float(sides)) - 0.5) * 2.0;
        q_alpha *= tessellate > 0.5 ? 0.97 : 1.0;
        vec2 q_fuv = vec2(q_t * 5.0 * fractalFreq * 0.01, randomSeed * 0.13);
        float q_fn = fx_fbm(q_fuv + aurea.time.x * fractalEvolution * 0.2,
                            int(clamp(float(fractalComplexity), 1.0, 7.0)));
        q_fn = mix(0.5, q_fn, fractalOctaveMult * 0.014);
        q_alpha *= clamp(1.0 + (q_fn - 0.5) * (abs(fractalDisplaceX) + abs(fractalDisplaceY)) * 0.004, 0.1, 1.8);
        q_col = gx_hue(q_col, (q_fn - 0.5) * 42.0);
        q_col *= lightIntensity * 0.01 * lightColor.rgb
               + ambientColor.rgb * ambient * 0.004;
        float q_fres2 = pow(clamp(q_cross, 0.0, 1.0), 2.0);
        q_col += q_albedo * q_fres2 * fresnelAmount * 0.004
               + vec3(pow(clamp(q_shade, 0.0, 1.0), specularSharpness * 0.14)) * reflectivity * 0.004;
        if (textureAmount > 0.5 && textureLayer_connected) {
            vec2 q_tuv3 = vec2(fract(q_t * textureRepeat + texOffsetPathX * 0.01),
                               fract(q_cross * 0.5 + texOffsetPathY * 0.01))
                        * (100.0 / max(textureScale, 5.0));
            vec3 q_tex3 = fx_straight(textureLod(textureLayer, q_tuv3, 0.0)).rgb;
            q_col *= 1.0 + (fx_luma(q_tex3) - 0.5) * bumpAmount * 0.008;
        }
        q_alpha *= clamp(1.0 - length(vec2(pathOffsetX + worldOffsetX + (q_rnd.x - 0.5) * randomPosX,
                                           pathOffsetY + worldOffsetY + (q_rnd.y - 0.5) * randomPosY
                                           + (q_rnd.z - 0.5) * randomPosZ)) * 0.00005, 0.5, 1.0);
        float q_fog2 = smoothstep(fogStart, max(farVanish, fogStart + 1.0), q_bestP.z + 900.0);
        q_col = mix(q_col, fogColor.rgb, clamp(q_fog2 * fogAmount * 0.01, 0.0, 0.9));
        q_alpha *= smoothstep(nearVanish * 0.4, nearVanish + 60.0, q_bestP.z + 900.0);
        if (debugNormals > 0.5 || (renderMode > 1.5 && renderMode < 2.5))
            q_col = vec3(q_cross, q_shade, 1.0 - q_cross);
        else if (renderMode > 2.5) q_col = vec3(clamp(1.0 - (q_bestP.z + 900.0) / max(farVanish, 1.0), 0.0, 1.0));
        else if (renderMode > 0.5) q_alpha *= clamp(smoothstep(0.06, 0.0, abs(q_segPhase - 0.5) - 0.42)
                                          + smoothstep(0.05, 0.0, abs(q_cross - 0.97)), 0.0, 1.0);
        if (motionBlur > 0.5) q_alpha *= 0.94 + shutterAngle * 0.00033;
    }
    float q_fog = clamp((q_bestP.z + 500.0) / 1600.0, 0.0, 1.0) * fogAmount * 0.01;
    q_col = mix(q_col, fogColor.rgb, q_fog * 0.7);
    return vec4(q_col * q_alpha, q_alpha);
}
