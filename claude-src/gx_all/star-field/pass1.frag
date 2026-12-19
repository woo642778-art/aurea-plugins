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
    float q_temp = clamp((colorTemperature - 1000.0) / 19000.0, 0.0, 1.0);
    vec3 q_tint = mix(vec3(1.0, 0.62, 0.35), vec3(0.72, 0.85, 1.15), q_temp);
    float q_star = gx_softknee(fx_luma(q_c), 0.35, 0.5);
    q_c = mix(q_c, q_c * q_tint, q_star * 0.75);
    vec2 q_d = q_uv - vanishPoint;
    float q_rad = length(q_d);
    q_c *= 1.0 + q_rad * warpStretch * 0.004 * q_star;
    float q_bg = step(0.9985, fx_hash(floor(fx_px(q_uv) / 2.0)));
    q_c += vec3(q_bg * backgroundStars * 0.01);
    float q_neb = fx_fbm(q_uv * (3.0 + nebulaDetail * 0.08)
                  + aurea.time.x * 0.01, 4);
    q_c += milkyWayColor.rgb * q_neb * nebulaAmt * 0.0015;
    q_c *= 1.0 + sin(aurea.time.x * twinkleSpeed + twinklePhase * 0.0174533)
           * twinkleAmt * 0.002 * q_star;
    q_c *= 0.92 + parallaxAmt * 0.0016;
    q_c += vec3(exp(-abs(q_d.y) * 30.0) * shootingTrail * 0.001);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(starGamma, 0.05)));
    q_a = mix(q_o.a, q_a, clamp(alphaStars * 0.01, 0.0, 1.0));
    q_a = max(q_a, clamp(q_star * 0.8, 0.0, 1.0));
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    if (viewStarMask > 0.5) return vec4(vec3(q_star), 1.0);
    return mix(q_out, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}

float str_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a;
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    float q_t = aurea.time.x;
    int q_mode = int(floor(starMode + 0.5));
    vec2 q_c = vanishPoint;
    vec2 q_p = (uv - q_c) * vec2(q_aspect, 1.0);
    q_p = fx_rot(q_p, rotationSpeed * 0.0174533 * q_t);
    vec3 q_rgb = vec3(0.0);
    float q_alpha = 0.0;
    // nebula + milky way (behind stars)
    vec2 q_np = q_p * nebulaScale + vec2(q_t * nebulaSpeed, q_t * nebulaSpeed * 0.6)
              + seed * 0.37;
    float q_neb = fx_fbm(q_np, 4);
    float q_neb2 = fx_fbm(q_np * 1.7 + 13.1, 4);
    vec3 q_nebCol = mix(nebulaColor1.rgb, nebulaColor2.rgb,
                        clamp(q_neb2 * 1.4 - 0.2, 0.0, 1.0));
    float q_nebAmt = pow(clamp(q_neb * 1.5 - 0.32, 0.0, 1.0), 1.6) * nebulaAmt * 0.01;
    q_rgb += q_nebCol * q_nebAmt * 0.55;
    q_alpha = max(q_alpha, clamp(q_nebAmt * 0.8, 0.0, 1.0));
    vec2 q_mw = fx_rot(q_p, -milkyWayAngle);
    float q_band = exp(-pow(q_mw.y / max(milkyWayWidth * 0.01, 0.01), 2.0));
    float q_mwTex = fx_fbm(vec2(q_mw.x * 3.0, q_mw.y * 9.0) + seed, 4);
    float q_mwAmt = q_band * clamp(q_mwTex * 1.6 - 0.35, 0.0, 1.0)
                  * milkyWayAmt * 0.01;
    q_rgb += mix(nebulaColor2.rgb, vec3(0.75, 0.8, 0.95), 0.55) * q_mwAmt * 0.4;
    q_alpha = max(q_alpha, clamp(q_mwAmt * 0.7, 0.0, 1.0));
    // dust motes: very dim dense cells
    if (dustAmt > 0.1) {
        vec2 q_dp = q_p * 90.0 + vec2(q_t * 0.01, 0.0) + seed;
        vec2 q_dc = floor(q_dp);
        vec2 q_dh = fx_hash2(q_dc);
        float q_dd = length(fract(q_dp) - q_dh);
        float q_dust = smoothstep(0.10, 0.0, q_dd) * step(0.72, q_dh.x)
                     * dustAmt * 0.01 * 0.25;
        q_rgb += vec3(0.8, 0.85, 1.0) * q_dust;
        q_alpha = max(q_alpha, q_dust);
    }
    vec2 q_drift = fx_dir(driftAngle);
    int q_layers = int(floor(clamp(float(layerCount), 1.0, 6.0) + 0.5));
    for (int q_li = 0; q_li < 6; ++q_li) {
        if (q_li >= q_layers) break;
        float q_lf = float(q_li) / max(float(q_layers - 1), 1.0); // 0 far 1 near
        float q_depth = mix(0.25, 1.0, q_lf) * depthRange * 0.01;
        vec2 q_lp = q_p;
        float q_scale = 1.0;
        float q_zFade = 1.0;
        float q_streak = streakLength * 0.01;
        if (q_mode == 0 || q_mode == 3) { // fly / warp: radial expansion cycles
            float q_cyc = fract(q_t * speed * (q_mode == 3 ? 0.30 : 0.10)
                                + float(q_li) / float(q_layers));
            q_scale = mix(0.22, 2.6, pow(q_cyc, 1.35));
            q_lp = q_p / q_scale;
            q_zFade = smoothstep(0.0, fadeFar * 0.01 + 0.02, q_cyc)
                    * (1.0 - smoothstep(1.0 - fadeNear * 0.01 - 0.02, 1.0, q_cyc));
            q_streak *= (q_mode == 3 ? 2.6 : 1.0) * q_cyc;
        } else if (q_mode == 1) { // parallax drift
            q_lp = q_p + q_drift * q_t * speed * 0.05 * q_depth;
            q_streak *= 0.25;
        } else {
            q_streak = 0.0;
        }
        float q_cells = mix(26.0, 9.0, q_lf) * (0.45 + density * 0.011);
        vec2 q_gp = q_lp * q_cells + seed * (3.0 + float(q_li) * 17.0);
        vec2 q_cell = floor(q_gp);
        for (int q_ny = -1; q_ny <= 1; ++q_ny) {
            for (int q_nx = -1; q_nx <= 1; ++q_nx) {
                vec2 q_id = q_cell + vec2(float(q_nx), float(q_ny));
                vec2 q_h = fx_hash2(q_id + float(q_li) * 61.7);
                if (q_h.x > 0.42 + density * 0.004) continue;
                vec2 q_starGP = q_id + 0.15 + q_h * 0.7;
                vec2 q_starP = (q_starGP - seed * (3.0 + float(q_li) * 17.0)) / q_cells;
                if (q_mode == 0 || q_mode == 3) q_starP *= q_scale;
                else if (q_mode == 1) q_starP -= q_drift * q_t * speed * 0.05 * q_depth;
                float q_mag = pow(fx_hash(q_id + 91.3), 2.6); // few bright stars
                float q_rPx = starSize * (0.35 + q_mag * 1.5)
                            * mix(1.0, 0.4 + q_h.y * 1.3, sizeVariation * 0.01)
                            * mix(0.55, 1.35, q_lf)
                            * ((q_mode == 0 || q_mode == 3) ? (0.4 + q_scale * 0.55) : 1.0);
                float q_r = max(q_rPx, 0.35) / q_res.y;
                vec2 q_d = q_p - q_starP;
                float q_dist = length(q_d);
                float q_core = exp(-q_dist * q_dist / max(q_r * q_r, 1e-8));
                float q_halo = exp(-q_dist / max(q_r * 4.5, 1e-6)) * glowAmt * 0.01 * 0.35;
                float q_tw = 1.0 - twinkleAmt * 0.01 * 0.5
                           * (0.5 + 0.5 * sin(q_t * twinkleSpeed * 6.2831
                                              * (0.6 + q_h.y) + q_h.x * 40.0));
                float q_bright = (0.16 + q_mag * 2.3) * brightness * 0.01
                               * q_tw * q_zFade * mix(0.45, 1.15, q_lf);
                vec3 q_scol = mix(coolColor.rgb, warmColor.rgb,
                                  clamp(0.5 + (q_h.y - 0.5) * tempVariation * 0.02,
                                        0.0, 1.0)) * tintColor.rgb;
                float q_inten = (q_core + q_halo) * q_bright;
                // radial streak (motion) / drift streak
                if (q_streak > 0.01 && q_mag > 0.12) {
                    vec2 q_dir = (q_mode == 1) ? -q_drift
                                 : normalize(q_starP + vec2(0.0001));
                    float q_len = q_streak * (0.05 + length(q_starP) * 0.55)
                                * (0.4 + q_mag);
                    float q_sd = str_seg(q_p, q_starP, q_starP + q_dir * q_len);
                    q_inten += exp(-q_sd * q_sd / max(q_r * q_r * 0.7, 1e-8))
                             * q_bright * 0.55;
                }
                // diffraction spikes on bright stars
                if (spikeAmt > 0.1 && q_mag > 0.45) {
                    float q_sl = spikeLength / q_res.y * (0.5 + q_mag);
                    float q_sx = exp(-abs(q_d.y) / max(q_r * 0.55, 1e-6))
                               * exp(-abs(q_d.x) / max(q_sl, 1e-6));
                    float q_sy = exp(-abs(q_d.x) / max(q_r * 0.55, 1e-6))
                               * exp(-abs(q_d.y) / max(q_sl, 1e-6));
                    q_inten += (q_sx + q_sy) * spikeAmt * 0.01 * q_bright * 0.5;
                }
                q_rgb += q_scol * q_inten;
                q_alpha = max(q_alpha, clamp(q_inten, 0.0, 1.0));
            }
        }
    }
    // shooting stars
    if (shootingFreq > 0.05) {
        float q_period = 60.0 / max(shootingFreq, 0.1);
        float q_cyc = floor(q_t / q_period + seed);
        float q_ph = fract(q_t / q_period + seed) * q_period; // seconds in cycle
        vec2 q_h = fx_hash2(vec2(q_cyc, seed * 3.0));
        float q_dur = 0.9 / max(shootingSpeed, 0.05);
        if (q_ph < q_dur) {
            float q_k = q_ph / q_dur;
            vec2 q_start = vec2(mix(-0.7, 0.7, q_h.x) * q_aspect, mix(-0.45, 0.05, q_h.y));
            vec2 q_vel = normalize(vec2(mix(-1.0, 1.0, step(0.5, q_h.y)), 0.55)) * 1.15;
            vec2 q_head = q_start + q_vel * q_k;
            float q_sd = str_seg(q_p, q_head, q_head - q_vel * 0.30);
            float q_fade = sin(q_k * 3.14159);
            float q_si = exp(-q_sd * q_sd / 0.000012) * q_fade
                       * shootingBright * 0.01;
            q_rgb += vec3(0.9, 0.95, 1.0) * q_si;
            q_alpha = max(q_alpha, clamp(q_si, 0.0, 1.0));
        }
    }
    int q_bg = int(floor(backgroundMode + 0.5));
    vec4 q_back = vec4(bgColor.rgb, 1.0);
    if (q_bg == 1) q_back = vec4(0.0);
    else if (q_bg == 2) q_back = q_orig;
    else if (q_bg == 3) q_back = vec4(mix(bgColor2.rgb, bgColor.rgb, uv.y), 1.0);
    vec3 q_mixed = fx_blend(q_back.rgb, q_back.rgb + q_rgb, gx_blend_mode(blendMode));
    float q_a = clamp(max(q_alpha, q_back.a), 0.0, 1.0);
    vec3 q_outRGB = (blendMode < 0.5) ? q_back.rgb + q_rgb
                                      : mix(q_back.rgb, q_mixed, clamp(q_alpha + 0.35, 0.0, 1.0));
    if (q_bg == 1) { q_outRGB = q_rgb; q_a = clamp(q_alpha, 0.0, 1.0); }
    return fx_out(gx_finish(v3_apply(vec4(q_outRGB, q_a), q_orig, uv), q_orig, uv));
}
