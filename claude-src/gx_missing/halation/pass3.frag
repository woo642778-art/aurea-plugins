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

float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}


float gxh_energy(vec3 lin) {
    float m = max(max(lin.r * 1.12, lin.g * 0.92), lin.b * 0.55);
    return pow(max(m, 0.0), 0.4545);
}
float gxh_knee(float e, float thr, float knee) {
    float x = clamp((e - thr) / max(knee, 0.02) * 0.5 + 0.5, 0.0, 1.0);
    float s = x * x * (3.0 - 2.0 * x);
    float over = max(e - thr, 0.0);
    return s * (0.14 + 1.90 * over + 1.10 * over * over);
}
vec4 gxh_extract(vec3 lin, float thr, float knee) {
    float amt = gxh_knee(gxh_energy(lin), thr, knee);
    float mx = max(max(lin.r, lin.g), max(lin.b, 1e-4));
    vec3 tint = mix(vec3(1.0), lin / mx, 0.35);
    return vec4(tint * amt, amt);
}
float gxh_lift(float e, float g) { return pow(clamp(e, 0.0, 1.6), g); }
vec3 gxh_tintN(vec3 c) {
    float m = max(max(c.r, c.g), max(c.b, 1e-4));
    return c / m;
}

vec2 gxh_drift() {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 d = vec2(s5, s6) * 7.0;
    d += vec2(sin(t * 0.7), cos(t * 0.53)) * 2.5;
    return fx_rot(d, angleCtrl);
}
vec4 gxh_gatherMid(vec2 uv, float radiusM) {
    vec2 drift = gxh_drift() * 1.25;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 24; ++i) {
        float t = (float(i) + 0.5) / 24.0;
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * radiusM * sqrt(t) + drift;
        float w = 1.0 / (1.0 + 2.6 * t);
        sum += textureLod(fxa, uv + fx_uv(off), 0.0) * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 gxh_composite(vec2 uv) {
    vec4 src = sx_srcS(uv);
    vec4 tightE = textureLod(fxa, uv, 0.0);
    vec4 wideE = textureLod(fxb, uv, 0.0);
    vec4 midE = gxh_gatherMid(uv, min(radius * scaleAmt
                                      * (0.8 + s4 * 0.35), 180.0));
    float lumP = gxh_energy(src.rgb);
    float coreMask = clamp(gxh_knee(lumP, threshold + 0.10,
                                    0.06 + softness * 0.35), 0.0, 1.0);
    float fg = (0.65 + s2 * 0.45) / (0.70 + s1 * 0.30);
    float eT = gxh_lift(max(tightE.a, tightE.r) * s1, 0.80 * fg);
    float eM = gxh_lift(max(midE.a, midE.r) * s1, 0.64 * fg);
    float eW = gxh_lift(max(wideE.a, wideE.r) * s1,
                        (0.48 - xSoft * 0.0012) * fg);
    float dirt = fx_fbm(uv * vec2(8.0, 6.0) + seed * 1.7, 3);
    eW *= mix(1.0, 0.70 + 0.60 * dirt, clamp(noiseAmt, 0.0, 1.0));
    vec3 tintA = gxh_tintN(colorA.rgb);
    vec3 tintB = gxh_tintN(colorB.rgb);
    vec3 srcTint = gxh_tintN(midE.rgb + vec3(1e-4));
    vec3 cT = mix(mix(vec3(1.0, 0.52, 0.26), tintA, 0.50), srcTint, 0.18);
    vec3 cM = mix(mix(vec3(1.0, 0.30, 0.10), tintA, 0.60), srcTint, 0.15);
    vec3 cW = mix(mix(vec3(1.0, 0.11, 0.035), tintA, 0.70), srcTint, 0.10);
    cW = mix(cW, tintB * vec3(1.0, 0.35, 0.20), 0.14);  // shadow stain
    vec3 halo = cT * eT * 0.85 + cM * eM * 0.72 + cW * eW * 0.52;
    float edge = clamp(sx_edge(uv, 2.0) * 1.6, 0.0, 1.0);
    halo *= 1.0 + edge * edgeAmt * 0.35;
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    float cd = length((uv - centerPt) * vec2(asp, 1.0));
    halo *= 1.0 - 0.30 * smoothstep(0.45, 1.15, cd);
    halo *= (1.20 - 0.85 * smoothstep(0.42, 0.92, lumP))
          * (1.0 - coreMask * 0.60);
    halo *= (0.35 + s3 * 1.15) * clamp(amount, 0.0, 1.0);
    halo = sx_hsvAdj(max(halo, vec3(0.0)), s9, s10);
    float grain = fx_hash(floor(fx_px(uv) / 1.6)
                          + vec2(seed * 13.1, floor(aurea.time.y) * 7.3)) - 0.5;
    halo *= 1.0 + grain * (noiseAmt * 0.30 + xGrain * 0.004);
    vec3 base = src.rgb;
    if (s7 > 0.01) {
        vec3 soft = fx_straight(fx_blur_src(uv, 3.0 + s7 * 14.0, 16)).rgb;
        base = mix(base, soft, clamp(s7, 0.0, 1.0) * coreMask * 0.55);
    }
    vec3 res = base + halo * (1.0 - clamp(base, 0.0, 1.0) * 0.82);
    res += vec3(1.0, 0.93, 0.86) * eT * coreMask
         * (0.06 + s8 * 0.07 + glowAmt * 0.10 + xGlow * 0.0012);
    res += midE.rgb * s4 * 0.045;  // neutral diffusion
    if (invertAmt > 0.5)
        res = mix(res, vec3(1.0) - clamp(res, 0.0, 1.0), 0.85);
    if (modeSel > 2.5) res = mix(res, vec3(sx_lum(res)), 0.7);
    else if (modeSel > 1.5) res = mix(res, res.bgr, 0.55);
    else if (modeSel > 0.5)
        res = sx_hsvAdj(max(res, vec3(0.0)), angleCtrl * 0.35,
                        1.0 + edgeAmt * 0.25);
    res = mix(src.rgb, max(res, vec3(0.0)), clamp(amount, 0.0, 1.0));
    // Premultiplied output with expanded alpha (see S_Halation): alpha
    // from the halo's max channel, not its luminance, and the halo
    // contribution is not multiplied by alpha a second time.
    float haloA = clamp(max(halo.r, max(halo.g, halo.b)), 0.0, 1.0);
    float a = clamp(clamp(src.a + haloA * (1.0 - src.a), 0.0, 1.0)
                    * alphaAmt, 0.0, 1.0);
    vec3 premult = mix(res - src.rgb, res, clamp(src.a, 0.0, 1.0));
    return vec4(max(premult, vec3(0.0)) * clamp(alphaAmt, 0.0, 1.0), a);
}
vec4 sx_extra(vec4 q_in, vec2 q_uv) {
    vec4 q = fx_straight(q_in);
    vec4 q_src = sx_srcS(q_uv);
    
    q.rgb *= exp2(xExposure);
    q.rgb = (q.rgb - 0.18) * (xContrast * 0.01) + 0.18;
    q.rgb = sx_hsvAdj(max(q.rgb, vec3(0.0)), xHue * 0.0174533, xSat * 0.01);
    if (xSoft > 0.1 || xGlow > 0.1) {
        vec4 q_bl = fx_straight(fx_blur_src(q_uv, 18.0, 16));
        q.rgb = mix(q.rgb, q_bl.rgb, clamp(xSoft * 0.01, 0.0, 1.0) * 0.7);
        q.a = clamp(mix(q.a, q_bl.a, clamp(xSoft * 0.01, 0.0, 1.0) * 0.5),
                    0.0, 1.0);
        float q_k = smoothstep(0.35, 1.0, sx_lum(q_bl.rgb));
        q.rgb += q_bl.rgb * q_k * xGlow * 0.01;
        q.a = clamp(max(q.a, q_bl.a * q_k * clamp(xGlow * 0.01, 0.0, 1.0)),
                    0.0, 1.0);
    }
    if (abs(xChroma) > 0.05) {
        vec2 q_off = fx_uv(vec2(xChroma, 0.0));
        q.r = mix(q.r, sx_srcS(q_uv + q_off).r,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
        q.b = mix(q.b, sx_srcS(q_uv - q_off).b,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
    }
    vec3 q_tint = max(xTint.rgb, vec3(0.0));
    q.rgb *= mix(vec3(1.0), q_tint / max(sx_lum(q_tint), 0.001), 0.3);
    if (xVig > 0.1) {
        float q_d = length((q_uv - xPos)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        q.rgb *= mix(1.0, smoothstep(1.0, 0.3, q_d * 1.3), xVig * 0.01);
    }
    if (xScan > 0.1) {
        float q_s = 0.5 + 0.5 * sin(q_uv.y * aurea.region.w * 3.14159265);
        q.rgb *= 1.0 - xScan * 0.01 * q_s * 0.6;
    }
    if (xGrid > 0.5) {
        vec2 q_g = abs(fract(q_uv * xGrid) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        q.rgb *= 1.0 - q_line * 0.35;
        q.a = clamp(max(q.a, q_line * 0.35), 0.0, 1.0);
    }
    if (xGrain > 0.1) {
        float q_n = fx_hash(floor(fx_px(q_uv)) + seed * 13.7
                            + floor(aurea.time.y) * 0.71) - 0.5;
        q.rgb = max(q.rgb + q_n * xGrain * 0.005, vec3(0.0));
    }
    q.rgb = mix(q_src.rgb, max(q.rgb, vec3(0.0)),
                clamp(xMix * 0.01, 0.0, 1.0));
    q.a = clamp(mix(q_src.a, q.a, clamp(xMix * 0.01, 0.0, 1.0)), 0.0, 1.0);
    return fx_out(q);
}

vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}


vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_straight(sx_detail(sx_extra(gxh_composite(uv), uv), uv));
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 24));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    vec3 rolled = q_c.rgb / (1.0 + max(q_c.rgb - vec3(0.74), vec3(0.0)) * 1.7);
    q_c.rgb = mix(q_c.rgb, rolled, 0.45);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    q_c = gx_v3_apply(q_c, q_src, uv);
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
    return fx_out(q_c);
}
