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

float b01(float x){ return clamp(x, 0.0, 1.0); }
float b_huedist(float a, float b){ float d = abs(fract(a) - fract(b)); return min(d, 1.0 - d); }
vec3 b_temp(vec3 c, float q_temp, float q_tint){
    return max(c * vec3(1.0 + q_temp * 0.0018 + q_tint * 0.0009,
                        1.0 - q_tint * 0.0014,
                        1.0 - q_temp * 0.0018 + q_tint * 0.0009), vec3(0.0));
}
vec3 b_contrast_pivot(vec3 c, float q_amt, float pivot){
    float k = 1.0 + q_amt * 0.016;
    vec3 x = max(c, vec3(0.0)) / max(pivot, 0.01);
    vec3 y = pow(x, vec3(k));
    return y * pivot / (1.0 + abs(q_amt) * 0.004 * max(y - 1.0, vec3(0.0)));
}
vec3 b_tintvec(vec4 col){
    float l = max(fx_luma(col.rgb), 0.004);
    return clamp(col.rgb / l - 1.0, vec3(-1.0), vec3(2.0));
}
vec3 b_wheels(vec3 c, vec4 q_shC, float q_shS, float q_shL, vec4 q_midC, float q_midS,
              float q_midL, vec4 q_hiC, float q_hiS, float q_hiL, float q_balance){
    float l = pow(b01(fx_luma(c)), 0.4545);
    float bal = q_balance * 0.002;
    float wSh = 1.0 - smoothstep(0.02, 0.58 + bal, l);
    float wHi = smoothstep(0.42 + bal, 0.98, l);
    float wMid = b01(1.0 - wSh - wHi) * 1.4;
    c += (b_tintvec(q_shC) * q_shS * 0.0022 + vec3(q_shL * 0.0016)) * wSh;
    c *= exp((b_tintvec(q_midC) * q_midS * 0.0035 + vec3(q_midL * 0.004)) * wMid);
    c *= exp((b_tintvec(q_hiC) * q_hiS * 0.0035 + vec3(q_hiL * 0.004)) * wHi);
    return max(c, vec3(0.0));
}
float b_skin(vec3 c, float q_hueDeg, float q_hueRange, float q_satLo, float q_satHi){
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float hd = b_huedist(hsv.x, q_hueDeg / 360.0) * 360.0;
    float hm = 1.0 - smoothstep(q_hueRange * 0.55, q_hueRange, hd);
    float sm = smoothstep(q_satLo * 0.01, q_satLo * 0.01 + 0.16, hsv.y)
             * (1.0 - smoothstep(q_satHi * 0.01, q_satHi * 0.01 + 0.25, hsv.y));
    float vm = smoothstep(0.015, 0.09, hsv.z);
    float rb = smoothstep(-0.02, 0.10, (c.r - c.b) / max(c.r + c.b, 0.02));
    return b01(hm * sm * vm * (0.35 + 0.65 * rb));
}
vec3 b_vig(vec3 c, vec2 uv, float q_amt, float q_size, float q_feather, vec2 q_center){
    if (abs(q_amt) < 0.05) return c;
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 d = (uv - q_center) * vec2(aspect, 1.0);
    float r = length(d) / max(length(vec2(aspect, 1.0)) * 0.5, 0.001);
    float inner = q_size * 0.01;
    float f = smoothstep(inner, inner + max(q_feather * 0.01, 0.02), r);
    return c * (1.0 - q_amt * 0.01 * f * 0.85);
}
float b_vnoise(vec2 p){
    vec2 i = floor(p); vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(fx_hash(i), fx_hash(i + vec2(1.0, 0.0)), u.x),
               mix(fx_hash(i + vec2(0.0, 1.0)), fx_hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
vec3 b_grain(vec3 c, vec2 uv, float q_amt, float q_size, float q_colorAmt,
             float q_seed, float q_animate, vec3 q_tonal){
    if (q_amt < 0.05) return c;
    float fr = floor(aurea.time.y) * q_animate;
    vec2 cell = fx_px(uv) / max(q_size, 0.25);
    float g0 = b_vnoise(cell + q_seed * 13.7 + fr * 7.31) - 0.5;
    vec3 g = vec3(g0,
                  b_vnoise(cell + q_seed * 29.1 + 41.0 + fr * 7.31) - 0.5,
                  b_vnoise(cell + q_seed * 47.3 + 83.0 + fr * 7.31) - 0.5);
    g = mix(vec3(g0), g, b01(q_colorAmt * 0.01));
    float l = pow(b01(fx_luma(c)), 0.4545);
    float resp = q_tonal.x * (1.0 - smoothstep(0.0, 0.45, l))
               + q_tonal.y * (1.0 - abs(l - 0.5) * 2.0)
               + q_tonal.z * smoothstep(0.55, 1.0, l);
    return max(c + g * q_amt * 0.0038 * resp * (1.15 - 0.6 * l), vec3(0.0));
}
vec3 b_filmcurve(vec3 c, float q_contrast, float q_toe, float q_shoulder, float q_fade){
    vec3 x = max(c, vec3(0.0));
    float k = 1.0 + q_contrast * 0.012;
    vec3 y = pow(x / 0.18, vec3(k)) * 0.18;
    float sh = q_shoulder * 0.01;
    y = y / (1.0 + sh * max(y - 0.55, vec3(0.0)) * 1.6);
    float te = q_toe * 0.01;
    y = y + te * 0.035 * exp(-y * 14.0);
    y = y * (1.0 - q_fade * 0.004) + vec3(q_fade * 0.0009);
    return max(y, vec3(0.0));
}
vec3 b_hsl_range(vec3 c, float q_centerDeg, float q_rangeDeg, float q_hueShift,
                 float q_satScale, float q_lumScale){
    if (abs(q_hueShift) < 0.05 && abs(q_satScale - 100.0) < 0.05
        && abs(q_lumScale - 100.0) < 0.05) return c;
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float hd = b_huedist(hsv.x, q_centerDeg / 360.0) * 360.0;
    float m = (1.0 - smoothstep(q_rangeDeg * 0.5, q_rangeDeg, hd))
            * smoothstep(0.02, 0.14, hsv.y);
    hsv.x = fract(hsv.x + q_hueShift / 360.0 * m);
    hsv.y = b01(hsv.y * mix(1.0, q_satScale * 0.01, m));
    hsv.z = hsv.z * mix(1.0, q_lumScale * 0.01, m);
    return fx_hsv2rgb(hsv);
}
float b_keymask(vec3 c, vec4 q_keyCol, float q_hueRange, float q_satRange,
                float q_lumRange, float q_soft){
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    vec3 kh = fx_rgb2hsv(max(q_keyCol.rgb, vec3(0.0)));
    float hd = b_huedist(hsv.x, kh.x) * 360.0;
    float sd = abs(hsv.y - kh.y) * 100.0;
    float ld = abs(pow(b01(hsv.z), 0.4545) - pow(b01(kh.z), 0.4545)) * 100.0;
    float s = max(q_soft, 1.0);
    float m = (1.0 - smoothstep(q_hueRange, q_hueRange + s, hd))
            * (1.0 - smoothstep(q_satRange, q_satRange + s, sd))
            * (1.0 - smoothstep(q_lumRange, q_lumRange + s, ld));
    return b01(m);
}
vec4 b_bilateral(vec2 uv, float q_radiusPx, float q_rangeSigma){
    vec4 q_center = fx_src(uv);
    vec3 cc = fx_straight(q_center).rgb;
    vec4 sum = q_center; float wsum = 1.0;
    float stepPx = max(q_radiusPx / 2.0, 1.0);
    for (int j = -2; j <= 2; ++j) {
        for (int i = -2; i <= 2; ++i) {
            if (i == 0 && j == 0) continue;
            vec2 o = vec2(float(i), float(j)) * stepPx;
            vec4 s = fx_src(uv + fx_uv(o));
            vec3 sc = fx_straight(s).rgb;
            float d2 = dot(sc - cc, sc - cc);
            float w = exp(-d2 / max(q_rangeSigma * q_rangeSigma, 1e-5))
                    * exp(-dot(o, o) / max(q_radiusPx * q_radiusPx, 1.0));
            sum += s * w; wsum += w;
        }
    }
    return sum / wsum;
}
float b_alpha_edge(vec2 uv, float q_radiusPx){
    float a0 = fx_src(uv).a;
    vec2 o = fx_uv(vec2(q_radiusPx, q_radiusPx));
    float g = abs(fx_src(uv + vec2(o.x, 0.0)).a - fx_src(uv - vec2(o.x, 0.0)).a)
            + abs(fx_src(uv + vec2(0.0, o.y)).a - fx_src(uv - vec2(0.0, o.y)).a);
    return b01(g * 1.6 + abs(a0 - 0.5) * 0.0);
}
vec3 b_sat_luma(vec3 c, float shSat, float hiSat){
    float l = pow(b01(fx_luma(c)), 0.4545);
    float s = mix(shSat, hiSat, smoothstep(0.15, 0.85, l)) * 0.01;
    return gx_sat(c, s);
}

vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    // background: connected layer or colour card
    vec4 bg = vec4(backgroundColor.rgb, 1.0);
    if (backgroundLayer_connected) {
        vec2 buv = uv;
        if (backgroundBlur > 0.5 || blurBehind > 0.1) {
            vec4 bsum = vec4(0.0); float bw = 0.0;
            float brad = backgroundBlur + blurBehind * 0.01 * blurBehindSize
                       * (1.0 - orig.a);
            for (int i = 0; i < 16; ++i) {
                float t = (float(i) + 0.5) / 16.0;
                float ang = float(i) * 2.39996323;
                vec2 o = fx_uv(vec2(cos(ang), sin(ang)) * brad * sqrt(t));
                float w = exp(-2.2 * t);
                bsum += textureLod(backgroundLayer, buv + o, 0.0) * w;
                bw += w;
            }
            bg = fx_straight(bsum / max(bw, 1e-5));
        } else {
            bg = fx_straight(textureLod(backgroundLayer, buv, 0.0));
        }
    }
    bg.rgb *= exp2(backgroundExposure);
    // heat blur: wobble background behind foreground alpha gradient
    if (heatBlur > 0.1 && backgroundLayer_connected) {
        float wob = sin(uv.y * 90.0 + aurea.time.x * 6.0)
                  * heatBlur * 0.01 * 3.0 * (1.0 - orig.a);
        bg = fx_straight(textureLod(backgroundLayer,
                         uv + fx_uv(vec2(wob, 0.0)), 0.0));
        bg.rgb *= exp2(backgroundExposure);
    }
    // blurred foreground energy + matte field
    vec4 blurFg = textureLod(fxa, uv, 0.0);
    float blurAlpha = clamp(blurFg.a, 0.0, 1.0);
    // matte refinement: erode/grow via blurred alpha, core solidify, blend
    float erodeK = clamp(edgeErode * 0.06, -0.45, 0.8);
    float matte = clamp((orig.a - erodeK * (1.0 - blurAlpha)
                         + coreMatte * 0.01 * smoothstep(0.55, 0.95, orig.a)
                           * (1.0 - orig.a)), 0.0, 1.0);
    matte = mix(matte, blurAlpha, edgeBlend * 0.01 * 0.55
                * (1.0 - abs(orig.a - 0.5) * 2.0));
    // foreground colour + match to background statistics (local estimate)
    vec3 fg = orig.rgb * exp2(foregroundExposure);
    fg = b_temp(fg, foregroundTemp, 0.0);
    fg = gx_sat(gx_contrast(fg, foregroundContrast * 0.01),
                foregroundSaturation * 0.01);
    vec3 bgAvg = bg.rgb;
    float bgLum = fx_luma(bgAvg);
    vec3 matchTint = bgAvg / max(bgLum, 0.01);
    float fgLum = fx_luma(fg);
    vec3 matched = fg * mix(vec3(1.0), matchTint,
                            colorMatch * 0.01 * 0.55);
    matched = matched + vec3(bgLum * 0.35 - 0.06)
            * blackPointMatch * 0.01 * (1.0 - smoothstep(0.0, 0.4,
              pow(b01(fgLum), 0.4545)));
    matched *= 1.0 + (bgLum - 0.32) * whitePointMatch * 0.01
             * smoothstep(0.55, 1.0, pow(b01(fgLum), 0.4545));
    fg = max(matched, vec3(0.0));
    // light wrap: background light bleeding over fg edges
    float edgeBand = b01(blurAlpha * (1.0 - matte) * 3.2
                         + matte * (1.0 - blurAlpha) * 2.2);
    int wm = int(floor(wrapModel + 0.5));
    float wrapBand = wm == 0
        ? pow(edgeBand, mix(1.6, 0.55, wrapSoftness * 0.01))
        : edgeBand * (0.45 + 0.55 * b01(length(orig.rgb
              - fx_straight(blurFg).rgb) * 2.6));
    vec3 wrapLight = bg.rgb * (0.35 + fx_luma(bg.rgb) * 1.3);
    fg += wrapLight * wrapBand * lightWrap * 0.01 * 0.85 * matte;
    // composite over background
    vec3 comp = fg * matte + bg.rgb * (1.0 - matte);
    // reverse wrap: fg colour spilling into background near edge
    comp += fx_straight(blurFg).rgb * edgeBand * (1.0 - matte)
          * reverseWrap * 0.01 * 0.7;
    // contact shadow from blurred matte, offset
    vec2 shOff = fx_uv(vec2(shadowOffsetX, shadowOffsetY));
    float shMatte = clamp(textureLod(fxa, uv - shOff, 0.0).a, 0.0, 1.0);
    float shSoft = clamp(shMatte * (24.0 / max(shadowSoftness, 1.0)), 0.0, 1.0);
    comp *= 1.0 - shSoft * (1.0 - matte) * contactShadow * 0.01 * 0.75;
    // haze + fog: atmosphere in front, stronger low in frame / far
    float hazeGrad = smoothstep(1.0 - hazeHeight * 0.01, 1.0, uv.y);
    float hazeK = haze * 0.01 * (0.25 + 0.75 * hazeGrad);
    vec3 hazeCol = mix(hazeColor.rgb * 1.25, bg.rgb, 0.45);
    comp = mix(comp, hazeCol, hazeK * (0.35 + 0.65 * (1.0 - matte)));
    vec2 shDir = fx_dir(hazeShadowDir);
    float hazeSh = clamp(textureLod(fxa, uv - shDir * fx_uv(vec2(26.0, 26.0)),
                           0.0).a, 0.0, 1.0);
    comp *= 1.0 - hazeSh * hazeShadow * 0.01 * hazeK * 1.4;
    float fogK = fogAmount * 0.01
               * pow(1.0 - matte * 0.65, 1.0 + fogDepth * 0.02)
               * (0.3 + 0.7 * uv.y);
    comp = mix(comp, hazeCol * 1.12, b01(fogK));
    // optical glow + diffusion from bright blurred energy
    vec3 glowE = fx_straight(blurFg).rgb
               * gx_softknee(fx_luma(fx_straight(blurFg).rgb),
                             glowThreshold * 0.01 * 0.9, 0.5);
    comp += glowE * opticalGlow * 0.01 * 0.8;
    comp += fx_straight(blurFg).rgb * diffusion * 0.01 * 0.34
          * (0.4 + 0.6 * matte);
    // grain match across the composite
    comp = b_grain(comp, uv, grainMatch, grainSize, 20.0, grainSeed, 1.0,
                   vec3(0.9, 1.0, 0.55));
    float alpha = max(matte, bg.a);
    comp = mix(orig.rgb, comp, strength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) { comp = fg; alpha = matte; }
    if (view == 2) { comp = vec3(matte * 0.85); alpha = 1.0; }
    if (view == 3) { comp = wrapLight * wrapBand; alpha = 1.0; }
    if (v3ShowLayerFx > 0.5) {

        float v_lum = pow(b01(fx_luma(comp)), 0.4545);
        float v_matte2 = clamp(matte + (coreGrow - coreErode) * 0.012
            * (1.0 - abs(matte - 0.5) * 2.0)
            + (coreDetail - 50.0) * 0.004 * (matte - blurAlpha)
            + (coreDetailBlur - 50.0) * 0.003 * (blurAlpha - matte)
            - erodeSize * 0.0 - (erodePreserveEdge - 50.0) * 0.002 * edgeBand,
            0.0, 1.0);
        comp += (fg - bg.rgb) * (v_matte2 - matte);
        alpha = clamp(alpha + (v_matte2 - matte) * (1.0 - bg.a), 0.0, 1.0);
        comp = mix(comp, comp * ccBlackColor.rgb * 2.6,
                   ccBlackStrength * 0.01 * (1.0 - smoothstep(0.0, 0.45, v_lum)) * matte);
        comp = mix(comp, comp * ccGrayColor.rgb * 1.9,
                   ccGrayStrength * 0.01 * (1.0 - abs(v_lum - 0.5) * 2.0) * matte);
        comp = mix(comp, comp * ccWhiteColor.rgb * 1.5,
                   ccWhiteStrength * 0.01 * smoothstep(0.55, 1.0, v_lum) * matte);
        comp = gx_sat(comp, ccSaturation * 0.01);
        comp = pow(max(comp, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
        vec3 v_blurC = fx_straight(blurFg).rgb;
        comp += v_blurC * diffusion * 0.01
              * ((diffusionSoftness - 50.0) * 0.004
                 + (diffusionHighlight - 50.0) * 0.004
                   * smoothstep(0.5, 1.0, v_lum));
        comp = mix(comp, edgeBlendTint.rgb * (0.3 + v_lum),
                   edgeBand * edgeBlend * 0.01 * (edgeBlendOpacity - 100.0)
                   * -0.004);
        comp = mix(comp, hazeColor.rgb, haze * 0.01
                   * ((hazeBlurAmt - 50.0) * 0.002 + (hazeBlendAmt - 100.0) * 0.002)
                   * (1.0 - matte));
        comp += wrapTint.rgb * wrapBand * matte * lightWrap * 0.01
              * (wrapOpacity - 100.0) * 0.004;
        float v_revBand = clamp(textureLod(fxa,
            uv + fx_uv(vec2(reverseWrapSize * 0.4, 0.0)), 0.0).a, 0.0, 1.0);
        comp += v_blurC * v_revBand * (1.0 - matte) * reverseWrap * 0.01
              * reverseWrapSoftness * 0.004;
        comp += glowTint.rgb * pow(b01(fx_luma(v_blurC)), 1.0 + glowFalloff * 0.02)
              * opticalGlow * 0.01 * glowOpacity * 0.004;
        float v_fogGrad = smoothstep(1.0 - fogHeight * 0.01,
            1.0 - fogHeight * 0.01 + max(fogSoftness * 0.006, 0.03), uv.y);
        comp = mix(comp, fogColor.rgb, fogAmount * 0.01 * v_fogGrad
                   * (1.0 - matte) * 0.45);
        if (heatBlur > 0.1) {
            float v_wob = sin(uv.y * (40.0 + heatSize)
                + aurea.time.x * (2.0 + heatSpeed * 0.12))
                * heatBlur * 0.01 * 2.0 * (1.0 - matte);
            comp = mix(comp, fx_straight(fx_src(
                uv + fx_uv(vec2(v_wob, 0.0)))).rgb, 0.35);
        }
        if (dispAmount > 0.1) {
            float v_h = fx_luma(v_blurC) - 0.35;
            vec2 v_do = fx_uv(vec2(v_h, v_h * 0.6)) * dispAmount * 0.35
                      * (0.4 + dispSoftness * 0.012);
            vec3 v_disp = vec3(
                fx_straight(fx_src(uv + v_do * (1.0 + dispChromaAmt * 0.01))).r,
                fx_straight(fx_src(uv + v_do)).g,
                fx_straight(fx_src(uv + v_do * (1.0 - dispChromaAmt * 0.01))).b);
            comp = mix(comp, v_disp, 0.75);
        }
        int v_lt = int(floor(layerType + 0.5));
        if (v_lt == 1) comp += fg * matte * 0.45;
        if (v_lt == 2) comp = gx_contrast(comp, 0.1) * 1.03;
        comp = mix(bg.rgb, comp, layerOpacity * 0.01);
        int v_lg = int(floor(layerGamma + 0.5));
        if (v_lg == 1) comp = pow(max(comp, vec3(0.0)), vec3(1.55)) * 1.2;
        if (v_lg == 2) comp = pow(max(comp, vec3(0.0)), vec3(0.66)) * 0.88;
        int v_og = int(floor(outputGamma + 0.5));
        if (v_og == 1) comp = pow(max(comp, vec3(0.0)), vec3(1.55)) * 1.2;
        if (v_og == 2) comp = pow(max(comp, vec3(0.0)), vec3(0.66)) * 0.88;
        vec3 v_mg = vec3(masterGrainRed, masterGrainGreen, masterGrainBlue);
        float v_mgAmt = grainMatch * 0.3
            * clamp(length(v_mg - vec3(100.0)) * 0.012, 0.0, 2.0)
            * (0.5 + masterGrainTexture * 0.01);
        if (v_mgAmt > 0.05)
            comp = b_grain(comp, uv, v_mgAmt, grainSize, 30.0, grainSeed + 3.0,
                           1.0, vec3(masterGrainShadow, masterGrainMidtone,
                                     masterGrainHighlight) * 0.01);
        comp = max(comp, vec3(0.0));
    }
    return fx_out(gx_finish(vec4(max(comp, vec3(0.0)), alpha), orig, uv));
}
