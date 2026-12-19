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
    float q_t = aurea.time.x;
    vec2 q_weave = fx_uv(vec2(sin(q_t * weaveSpeedX * 6.2831853) * chromaWeaveX,
                              cos(q_t * weaveSpeedY * 6.2831853) * chromaWeaveY));
    q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_weave)).r, 0.45);
    q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_weave)).b, 0.45);
    float q_row = mod(floor(fx_px(q_uv).y), 2.0);
    q_c = mix(q_c, interlaceColor2.rgb, q_row * interlaceError * 0.0015);
    if (solidColorOn > 0.5) q_c = mix(q_c, solidColor.rgb, 0.92);
    float q_blink = blinkOn > 0.5
        ? step(0.5, fract(q_t * max(blinkSpeed, 0.01))) : 1.0;
    vec2 q_status_d = (q_uv - statusPos) * vec2(4.0, 8.0);
    float q_status = exp(-dot(q_status_d, q_status_d) * 2.0) * q_blink;
    if (includeIcon > 0.5 && showStatus > 0.5)
        q_c = mix(q_c, textColor.rgb, q_status * 0.35);
    vec2 q_counter_d = (q_uv - counterPos) * vec2(3.0, 8.0);
    float q_counter = exp(-dot(q_counter_d, q_counter_d) * 2.0);
    int q_fmt = int(floor(counterFormat + 0.5));
    float q_digits = q_fmt == 3 ? fract(q_t * 24.0)
                   : q_fmt == 2 ? fract(q_t / 60.0)
                   : q_fmt == 1 ? fract(q_t / 10.0) : fract(q_t);
    if (showCounter > 0.5)
        q_c = mix(q_c, textColor.rgb * (0.7 + q_digits * 0.5), q_counter * 0.3);
    vec2 q_speed_d = (q_uv - speedPos) * vec2(6.0, 8.0);
    if (showSpeed > 0.5)
        q_c = mix(q_c, textColor.rgb, exp(-dot(q_speed_d, q_speed_d) * 2.0) * 0.3);
    if (textShadow > 0.5) {
        vec2 q_off = fx_uv(vec2(textShadowOffset));
        float q_sh = fx_luma(fx_straight(fx_src(q_uv - q_off)).rgb);
        q_c *= 1.0 - q_status * q_sh * 0.25;
    }
    if (osdSharpness > 100.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, 2.0, 8));
        q_c = max(q_c + (q_c - q_b.rgb) * (osdSharpness - 100.0) * 0.008, vec3(0.0));
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}

// 3x5 block glyphs, bit (row*3+col), row 0 top. ids: 0-9 digits, 10 colon,
// 11 P 12 L 13 A 14 Y 15 S 16 T 17 O 18 R 19 E 20 W 21 F 22 C 23 U 24 I 25 N 26 space
int vhs_glyph_bits(int q_id) {
    if (q_id == 0) return 31599; if (q_id == 1) return 29850;
    if (q_id == 2) return 29671; if (q_id == 3) return 31143;
    if (q_id == 4) return 18925; if (q_id == 5) return 31183;
    if (q_id == 6) return 31695; if (q_id == 7) return 9383;
    if (q_id == 8) return 31727; if (q_id == 9) return 31215;
    if (q_id == 10) return 1040; if (q_id == 11) return 4843;
    if (q_id == 12) return 29257; if (q_id == 13) return 23530;
    if (q_id == 14) return 9389; if (q_id == 15) return 14478;
    if (q_id == 16) return 9367;  if (q_id == 17) return 11114;
    if (q_id == 18) return 23275; if (q_id == 19) return 29391;
    if (q_id == 20) return 24429; if (q_id == 21) return 4815;
    if (q_id == 22) return 25166; if (q_id == 23) return 31597;
    if (q_id == 24) return 29847; if (q_id == 25) return 23389;
    return 0;
}
float vhs_glyph(int q_id, vec2 q_p) { // q_p in glyph cell units 0..1
    if (q_p.x < 0.0 || q_p.x >= 1.0 || q_p.y < 0.0 || q_p.y >= 1.0) return 0.0;
    int q_cx = int(floor(q_p.x * 3.0));
    int q_cy = int(floor(q_p.y * 5.0));
    int q_bit = (vhs_glyph_bits(q_id) >> (q_cy * 3 + q_cx)) & 1;
    vec2 q_f = fract(q_p * vec2(3.0, 5.0));
    float q_cell = smoothstep(0.0, 0.18, q_f.x) * smoothstep(1.0, 0.82, q_f.x)
                 * smoothstep(0.0, 0.18, q_f.y) * smoothstep(1.0, 0.82, q_f.y);
    return float(q_bit) * (0.35 + 0.65 * q_cell);
}
float vhs_word(vec2 q_p, int q_w0, int q_w1, int q_w2, int q_w3, int q_w4,
               int q_w5, int q_w6, int q_w7, int q_w8, int q_w9, int q_w10,
               int q_w11, int q_w12, int q_w13, int q_w14) {
    // q_p.x in character units (advance 1.25), q_p.y 0..1
    int q_i = int(floor(q_p.x / 1.25));
    if (q_i < 0 || q_i > 14) return 0.0;
    int q_id = 26;
    if (q_i == 0) q_id = q_w0; else if (q_i == 1) q_id = q_w1;
    else if (q_i == 2) q_id = q_w2; else if (q_i == 3) q_id = q_w3;
    else if (q_i == 4) q_id = q_w4; else if (q_i == 5) q_id = q_w5;
    else if (q_i == 6) q_id = q_w6; else if (q_i == 7) q_id = q_w7;
    else if (q_i == 8) q_id = q_w8; else if (q_i == 9) q_id = q_w9;
    else if (q_i == 10) q_id = q_w10; else if (q_i == 11) q_id = q_w11;
    else if (q_i == 12) q_id = q_w12; else if (q_i == 13) q_id = q_w13;
    else if (q_i == 14) q_id = q_w14;
    return vhs_glyph(q_id, vec2(q_p.x - float(q_i) * 1.25, q_p.y));
}
float vhs_osd(vec2 q_uv, float q_aspect) {
    float q_h = 0.052 * textSize * 0.01;         // glyph height in uv.y
    float q_w = q_h * 0.6 / q_aspect;            // glyph width in uv.x
    float q_m = 0.0;
    float q_blink = 1.0;
    if (blinkOn > 0.5) q_blink = step(0.45, fract(aurea.time.x * 1.0));
    if (showStatus > 0.5) {
        vec2 q_p = vec2((q_uv.x - statusPos.x) / q_w, (q_uv.y - statusPos.y) / q_h);
        int q_st = int(floor(statusText + 0.5));
        float q_t = 0.0;
        if (q_st == 0) q_t = vhs_word(q_p, 11,12,13,14,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 1) q_t = vhs_word(q_p, 15,16,17,11,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 2) q_t = vhs_word(q_p, 18,19,20,24,25,22,26,26,26,26,26,26,26,26,26);
        else if (q_st == 3) q_t = vhs_word(q_p, 21,21,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_st == 4) q_t = vhs_word(q_p, 19,20,19,22,16,26,26,26,26,26,26,26,26,26,26);
        else q_t = vhs_word(q_p, 13,23,16,17,26,22,13,12,24,21,18,13,16,24,17);
        // play triangle icon left of text
        vec2 q_ip = vec2((q_uv.x - statusPos.x + q_w * 1.6) / q_w,
                         (q_uv.y - statusPos.y) / q_h);
        float q_tri = 0.0;
        if (q_st == 0 && q_ip.x > 0.0 && q_ip.x < 1.0)
            q_tri = step(abs(q_ip.y - 0.5), 0.5 * (1.0 - q_ip.x));
        q_m = max(q_m, max(q_t, q_tri) * q_blink);
    }
    if (showCounter > 0.5) {
        float q_tot = timeOffset + aurea.time.x;
        int q_hh = int(mod(floor(q_tot / 3600.0), 24.0));
        int q_mm = int(mod(floor(q_tot / 60.0), 60.0));
        int q_ss = int(mod(floor(q_tot), 60.0));
        vec2 q_base = vec2(0.93 - q_w * 9.75, 0.90);
        vec2 q_p = vec2((q_uv.x - q_base.x) / q_w, (q_uv.y - q_base.y) / q_h);
        q_m = max(q_m, vhs_word(q_p, q_hh / 10, q_hh - (q_hh / 10) * 10, 10,
                                q_mm / 10, q_mm - (q_mm / 10) * 10, 10,
                                q_ss / 10, q_ss - (q_ss / 10) * 10,
                                26,26,26,26,26,26,26));
    }
    if (showSpeed > 0.5) {
        vec2 q_p = vec2((q_uv.x - 0.07) / q_w, (q_uv.y - 0.90) / q_h);
        int q_sp = int(floor(tapeSpeed + 0.5));
        float q_t = 0.0;
        if (q_sp == 0) q_t = vhs_word(q_p, 15,11,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else if (q_sp == 1) q_t = vhs_word(q_p, 12,11,26,26,26,26,26,26,26,26,26,26,26,26,26);
        else q_t = vhs_word(q_p, 15,12,11,26,26,26,26,26,26,26,26,26,26,26,26);
        q_m = max(q_m, q_t);
    }
    return clamp(q_m, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_res = max(aurea.region.zw, vec2(1.0));
    float q_aspect = q_res.x / q_res.y;
    vec2 q_puv = uv;
    float q_frame = 1.0;
    if (frameStyle > 0.5) { // 4x3 pillarbox
        float q_half = 0.5 * (4.0 / 3.0) / q_aspect;
        q_frame = step(abs(uv.x - 0.5), q_half);
        q_puv.x = 0.5 + (uv.x - 0.5) / max(2.0 * q_half, 0.001);
    }
    float q_t = aurea.time.x;
    float q_frameNo = floor(aurea.time.y) + noiseOffset;
    float q_seed = randomSeed * 13.73;
    int q_type = int(floor(tapeNoiseType + 0.5));
    float q_dmg = (enableDamage > 0.5) ? tapeNoise * 0.01 : 0.0;
    if (q_type == 0) q_dmg = 0.0;
    float q_typeAmt = 1.0;
    if (q_type == 3) q_typeAmt = 1.9;       // very bad tracking
    if (q_type == 6) q_typeAmt = 1.4;       // mixed
    vec2 q_suv = q_puv;
    q_suv.x += imageOffset / q_res.x;
    // vertical slip / roll
    if (q_type == 5 || q_type == 8 || q_type == 6) {
        float q_roll = fract(q_t * (q_type == 8 ? 0.23 : 0.11) + q_seed * 0.01);
        float q_band = smoothstep(0.16, 0.0, abs(q_puv.y - q_roll));
        q_suv.y = fract(q_suv.y + q_dmg * 0.35 * q_band
                        + (q_type == 5 ? q_dmg * 0.06 * sin(q_t * 0.7) : 0.0));
        q_suv.x += q_band * q_dmg * 0.05 * (fx_hash(vec2(floor(q_puv.y * 240.0), q_frameNo)) - 0.5);
    }
    // tracking band drifting through frame
    float q_trackY = fract(0.85 - q_t * 0.045 + q_seed * 0.003);
    float q_track = 0.0;
    if (q_type == 2 || q_type == 3 || q_type == 6) {
        q_track = smoothstep(0.13, 0.02, abs(q_puv.y - q_trackY)) * q_dmg * q_typeAmt;
        float q_rowH = fx_hash(vec2(floor(q_puv.y * 360.0) + q_seed, q_frameNo));
        q_suv.x += q_track * 0.09 * (q_rowH - 0.5)
                 + q_track * 0.03 * sin(q_puv.y * 900.0 + q_t * 40.0);
        q_suv.y += q_track * 0.012 * (q_rowH - 0.5);
    }
    // head switching: bottom few percent torn sideways
    float q_head = smoothstep(0.965, 0.995, q_puv.y) * max(q_dmg, 0.25);
    q_suv.x += q_head * (0.035 + 0.02 * sin(q_t * 23.0 + q_puv.y * 300.0));
    // per-scanline wobble + frame jitter + pop lines
    float q_line = floor(q_puv.y * q_res.y * 0.5);
    float q_wob = fx_noise(vec2(q_line * 0.35, q_frameNo * 0.6 + q_seed)) - 0.5;
    q_suv.x += q_wob * 0.004 * (0.4 + q_dmg) * distortion * 0.04;
    float q_jit = step(1.0 - frameJitter * 0.02,
                       fx_hash(vec2(q_frameNo, q_seed)));
    q_suv.x += q_jit * (fx_hash(vec2(q_frameNo + 9.0, q_seed)) - 0.5)
             * frameJitter * 0.0016;
    float q_pop = step(1.0 - popLineFreq * 0.004,
                       fx_hash(vec2(q_line, q_frameNo + q_seed))) * q_dmg;
    q_suv.x += q_pop * 0.05 * (fx_hash(vec2(q_line + 3.0, q_frameNo)) - 0.5);
    // tape wrinkle: periodic stretched bar
    float q_wrinkle = 0.0;
    if (wrinkleOn > 0.5 && enableDamage > 0.5) {
        float q_cyc = floor(q_t * 0.5 + q_seed);
        float q_on = step(1.0 - wrinkleChance * 0.01, fx_hash(vec2(q_cyc, q_seed)));
        float q_wy = fract(q_t * wrinkleScroll + fx_hash(vec2(q_cyc, 4.0)));
        float q_d = (q_puv.y - q_wy) / max(wrinkleRadius * 0.01, 0.005);
        q_wrinkle = q_on * exp(-q_d * q_d * 2.0);
        q_suv.y += q_wrinkle * 0.05 * sign(q_d + 0.001);
        q_suv.x += q_wrinkle * 0.02 * sin(q_puv.y * 260.0);
    }
    // ---- sampling: luma blur + smeared chroma + channel offsets ----
    float q_lumBlurPx = (enableColor > 0.5) ? luminanceBlur : 0.0;
    vec3 q_lumaRGB = vec3(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 7; ++q_i) {
        float q_o = (float(q_i) - 3.0) / 3.0;
        float q_w = exp(-q_o * q_o * 2.0);
        q_lumaRGB += fx_straight(fx_src(q_suv + vec2(q_o * q_lumBlurPx * 2.0, 0.0) / q_res)).rgb * q_w;
        q_wsum += q_w;
    }
    q_lumaRGB /= max(q_wsum, 0.001);
    float q_luma = fx_luma(q_lumaRGB);
    float q_sharp = 0.0;
    if (sharpenMix > 0.1 && enableColor > 0.5) {
        float q_l = fx_luma(fx_straight(fx_src(q_suv - vec2(sharpenRadius, 0.0) / q_res)).rgb);
        float q_r = fx_luma(fx_straight(fx_src(q_suv + vec2(sharpenRadius, 0.0) / q_res)).rgb);
        q_sharp = (q_luma - 0.5 * (q_l + q_r)) * sharpenMix * 0.02;
    }
    vec2 q_weave = vec2(chromaWeaveX * sin(q_t * weaveSpeedX * 6.2831 + q_puv.y * 9.0),
                        chromaWeaveY * cos(q_t * weaveSpeedX * 0.58 * 6.2831 + q_puv.x * 5.0));
    vec2 q_coff = (vec2(chromaOffsetX, chromaOffsetY) + q_weave) / q_res;
    float q_chrBlurPx = (enableColor > 0.5) ? chromaBlur * 0.35 : 0.0;
    vec3 q_chromaRGB = vec3(0.0);
    q_wsum = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) { // horizontal chroma smear (bleed right)
        float q_o = float(q_i) / 8.0;
        float q_w = exp(-q_o * 2.4);
        q_chromaRGB += fx_straight(fx_src(q_suv + q_coff
                        + vec2(q_o * q_chrBlurPx, 0.0) / q_res)).rgb * q_w;
        q_wsum += q_w;
    }
    q_chromaRGB /= max(q_wsum, 0.001);
    vec3 q_col = vec3(q_luma + q_sharp) + (q_chromaRGB - vec3(fx_luma(q_chromaRGB)));
    // per-channel offset/blur fringing
    if (enableColor > 0.5) {
        vec3 q_chan = vec3(
            fx_straight(fx_src(q_suv + vec2(redOffset, 0.0) / q_res)).r,
            fx_straight(fx_src(q_suv + vec2(greenOffset, 0.0) / q_res)).g,
            fx_straight(fx_src(q_suv + vec2(blueOffset, 0.0) / q_res)).b);
        vec3 q_chanB = vec3(
            fx_straight(fx_src(q_suv + vec2(redOffset + redBlur * 2.0, 0.0) / q_res)).r,
            fx_straight(fx_src(q_suv + vec2(greenOffset + greenBlur * 2.0, 0.0) / q_res)).g,
            fx_straight(fx_src(q_suv + vec2(blueOffset + blueBlur * 2.0, 0.0) / q_res)).b);
        q_chan = mix(q_chan, q_chanB, vec3(clamp(redBlur * 0.08, 0.0, 0.8),
                                           clamp(greenBlur * 0.08, 0.0, 0.8),
                                           clamp(blueBlur * 0.08, 0.0, 0.8)));
        q_col = mix(q_col, q_chan, 0.45);
    }
    vec3 q_raw = fx_straight(fx_src(q_suv)).rgb;
    if (enableColor > 0.5) {
        q_col = mix(q_raw, q_col, colorMix * 0.01);
        float q_bl = blackLevel * 0.01;
        q_col = q_col * (1.0 - q_bl * 0.55) + vec3(0.035) * q_bl;
        q_col = gx_sat(q_col, saturation * 0.01);
    } else {
        q_col = q_raw;
    }
    // tape style grade approximation (analytic, not captured LUTs)
    int q_style = int(floor(tapeStyle + 0.5));
    if (q_style == 0)      q_col = gx_sat(q_col * vec3(1.02, 0.99, 0.94), 0.92);
    else if (q_style == 1) q_col = gx_sat(q_col * vec3(1.05, 0.96, 0.88) + 0.012, 0.72);
    else if (q_style == 2) q_col = gx_sat(q_col * vec3(0.99, 1.0, 1.03), 1.05);
    else if (q_style == 3) q_col = gx_sat(q_col * vec3(0.96, 1.02, 1.0), 0.85);
    else if (q_style == 4) q_col = gx_sat(q_col * vec3(1.0, 0.98, 1.05), 0.95);
    q_col = q_col / (1.0 + max(q_col - 0.85, vec3(0.0)) * 0.6); // soft white clip
    // ---- tape noise blanket: streaky, chroma-heavy ----
    float q_ns = max(noiseScale * 0.01, 0.05);
    vec2 q_np = vec2(q_puv.x * q_res.x * 0.012 / q_ns,
                     q_puv.y * q_res.y * 0.55 / q_ns);
    float q_n1 = fx_noise(q_np + vec2(q_frameNo * 3.1, q_seed));
    float q_n2 = fx_noise(q_np * vec2(0.4, 2.2) + vec2(40.0, q_frameNo * 5.7));
    float q_blanket = (q_n1 * 0.65 + q_n2 * 0.35 - 0.5);
    float q_noiseAmt = q_dmg * (0.35 + q_track * 1.6 + q_head * 1.2 + q_wrinkle * 0.8);
    if (q_type == 4) q_noiseAmt = max(q_noiseAmt, 0.85); // blank tape
    if (q_type == 7) { // color noise: saturated chroma snow
        vec3 q_cn = vec3(fx_hash(vec2(q_np.x, q_frameNo)),
                         fx_hash(vec2(q_np.y, q_frameNo + 7.0)),
                         fx_hash(vec2(q_np.x + q_np.y, q_frameNo + 13.0)));
        q_col = mix(q_col, q_cn * 0.7, clamp(q_dmg * 0.55, 0.0, 0.85));
    }
    q_col += q_blanket * q_noiseAmt * 0.55;
    vec3 q_chrNoise = vec3(fx_noise(q_np * 0.5 + q_frameNo),
                           fx_noise(q_np * 0.5 + 31.0 + q_frameNo),
                           fx_noise(q_np * 0.5 + 67.0 + q_frameNo)) - 0.5;
    q_col += q_chrNoise * q_noiseAmt * 0.30;
    if (q_type == 4) q_col = mix(q_col, vec3(0.06 + q_blanket * 0.5), 0.92);
    // dropouts: short white/black horizontal streaks
    float q_seg = floor(q_puv.x * 14.0);
    float q_drop = step(1.0 - q_dmg * 0.05,
                        fx_hash(vec2(q_line * 7.0 + q_seg, q_frameNo + q_seed)));
    float q_dropCol = step(0.5, fx_hash(vec2(q_seg, q_frameNo + 2.0)));
    q_col = mix(q_col, vec3(mix(0.02, 0.85, q_dropCol)), q_drop * 0.8);
    q_col += q_pop * 0.25;
    // interlace error: alternating tinted field lines + comb
    if (interlaceError > 0.1) {
        float q_field = mod(floor(q_puv.y * q_res.y / max(interlaceScale, 1.0))
                            + mod(q_frameNo, 2.0), 2.0);
        vec3 q_ic = mix(interlaceColor1.rgb, interlaceColor1.rgb.bgr, q_field);
        q_col = mix(q_col, q_col * 0.55 + q_ic * 0.45,
                    interlaceError * 0.01 * 0.35);
        q_col *= 1.0 - interlaceError * 0.01 * 0.16 * q_field; // scanline dim
    }
    // OSD text
    if (enableText > 0.5) {
        vec2 q_tuv = uv;
        if (textSource < 0.5) q_tuv.x += q_wob * 0.01 + q_track * 0.02;
        float q_osd = vhs_osd(q_tuv, q_aspect);
        float q_shadow = vhs_osd(q_tuv - vec2(0.0035, 0.004), q_aspect);
        q_col = mix(q_col, vec3(0.0), q_shadow * 0.75);
        vec3 q_tc = textColor.rgb * (textSource > 0.5 ? 1.15 : 0.9);
        if (textSource < 0.5) q_tc *= 0.85 + q_blanket * 0.5;
        q_col = mix(q_col, q_tc, q_osd);
    }
    // post noise
    if (postNoise > 0.1) {
        float q_pn = fx_hash(floor(uv * q_res) + q_frameNo * 1.37 + q_seed) - 0.5;
        q_col += q_pn * postNoise * 0.01 * 0.22;
    }
    q_col *= q_frame;
    float q_alpha = (renderAlpha > 0.5) ? q_orig.a : q_frame;
    vec4 q_res4 = vec4(max(q_col, vec3(0.0)), q_alpha);
    q_res4 = mix(q_res4, q_orig, blendOriginal * 0.01);
    return fx_out(gx_finish(v3_apply(q_res4, q_orig, uv), q_orig, uv));
}
