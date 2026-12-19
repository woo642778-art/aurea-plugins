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

float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}

vec3 cx_colorcorrect(vec3 q_c) {
    vec3 q = cx_hue(q_c, ccHue);
    q = cx_sat(q, 1.0 + ccSaturation / 100.0);
    q = q * (1.0 + ccBrightness / 100.0);
    q = (q - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
    q = pow(max(q, vec3(0.0)), vec3(exp2(-ccGamma / 100.0)));
    q = cx_temp(q, ccTemperature / 100.0);
    q = max(q + vec3(-ccCyanMagenta, ccCyanMagenta, -ccCyanMagenta) * 0.002, vec3(0.0));
    q = max(q + vec3(ccRed, ccGreen, ccBlue) * 0.004, vec3(0.0));
    return q;
}

float cx_matte(vec2 q_uv) {
    vec4 q_b = fx_blur_src(q_uv, matteBlur * 0.6, 20);
    float q_l = fx_luma(fx_straight(q_b).rgb);
    float q_d = abs(q_l - mattePosition / 100.0);
    return 1.0 - smoothstep(matteRange / 200.0, matteRange / 100.0 + 0.001, q_d);
}

vec4 aurea_main(vec2 uv) {
    vec4 src = cx_straight(uv);
    if (view > 0.5) {
        float q_m = cx_matte(uv);
        return fx_out(vec4(vec3(q_m), max(src.a, 0.001)));
    }
    float q_by = blurGang > 0.5 ? blurX : blurY;
    float q_radius = (blurX + q_by) * 0.5;
    vec4 q_emit = textureLod(fxa, uv, 0.0);
    vec4 q_blur = fx_blur_tex(fxa, uv, q_radius, cx_taps());
    vec3 q_glow = q_blur.rgb;
    if (extGlowDetailOn > 0.5) {
        vec4 q_wide = fx_blur_tex(fxa, uv, q_radius * (1.0 + extRadiusSpread / 50.0), cx_taps());
        q_glow = mix(q_glow, q_wide.rgb, extRadiusSpread / 100.0 * 0.6);
        float q_soft = mix(0.02, 0.7, extThresholdSoft / 100.0);
        q_glow *= smoothstep(0.0, q_soft, fx_luma(q_glow) + 0.001);
        q_glow *= vec3(extRedAmount, extGreenAmount, extBlueAmount) / 100.0;
        q_glow = cx_sat(q_glow, 1.0 + extGlowSaturation / 100.0);
        q_glow = q_glow / (1.0 + q_glow * extHighlightRolloff / 100.0);
        int q_shape = int(floor(extGlowShape + 0.5));
        if (q_shape > 0 && extStreakAmount > 0.01) {
            vec2 q_dir = fx_dir(extStreakAngle);
            if (q_shape == 2) q_dir = vec2(0.0, 1.0);
            vec3 q_streak = vec3(0.0);
            for (int q_i = 1; q_i <= 8; ++q_i) {
                float q_f = float(q_i) / 8.0;
                vec2 q_off = fx_uv(q_dir * extStreakLength * q_f);
                q_streak += textureLod(fxa, uv + q_off, 0.0).rgb * (1.0 - q_f);
                q_streak += textureLod(fxa, uv - q_off, 0.0).rgb * (1.0 - q_f);
                if (q_shape == 3 || q_shape == 4) {
                    vec2 q_off2 = fx_uv(vec2(-q_dir.y, q_dir.x) * extStreakLength * q_f * 0.6);
                    q_streak += textureLod(fxa, uv + q_off2, 0.0).rgb * (1.0 - q_f) * 0.7;
                    q_streak += textureLod(fxa, uv - q_off2, 0.0).rgb * (1.0 - q_f) * 0.7;
                }
            }
            q_glow += q_streak / 8.0 * extStreakAmount / 100.0;
        }
    }
    float q_colorize = extGlowDetailOn > 0.5 ? extColorizeAmt / 100.0 : 0.35;
    q_glow = mix(q_glow, vec3(fx_luma(q_glow)) * glowColor.rgb * 1.7, q_colorize);
    q_glow *= glowBrightness / 100.0;
    if (extGlowDetailOn > 0.5) q_glow *= extGlowOpacity / 100.0;
    if (extHaloOn > 0.5 && extHaloAmount > 0.01) {
        vec4 q_halo = fx_blur_tex(fxa, uv, extHaloRadius, cx_taps());
        vec4 q_hb = fx_bright(q_halo, extBloomThreshold / 100.0, 0.35);
        q_glow += mix(q_hb.rgb, vec3(fx_luma(q_hb.rgb)) * extHaloColor.rgb * 1.6, 0.5)
                  * extHaloAmount / 100.0;
    }
    if (extHaloOn > 0.5 && extDiffusion > 0.01) {
        vec4 q_diff = fx_blur_src(uv, 18.0, cx_taps());
        src.rgb = mix(src.rgb, fx_straight(q_diff).rgb, extDiffusion / 100.0 * 0.55);
    }
    vec3 q_base = cx_colorcorrect(src.rgb);
    float q_src_op = extGlowDetailOn > 0.5 ? extSourceOpacity / 100.0 : 1.0;
    vec3 col;
    float q_under = glowUnderSource / 100.0;
    if (blend < 0.5) col = q_base * q_src_op + q_glow * mix(1.0, 1.0 - src.a, q_under);
    else col = fx_blend(q_base * q_src_op, q_glow, 3.0);
    float q_a = clamp(src.a + fx_luma(q_glow) * (1.0 - src.a), 0.0, 1.0);
    if (extGlowDetailOn > 0.5 && extGlowOnly > 0.5) {
        col = q_glow;
        q_a = clamp(fx_luma(q_glow), 0.0, 1.0);
    }
    vec4 outc = vec4(col, q_a);
    outc = mix(outc, src, mixWithOriginal / 100.0);
    outc = cx_quantize(outc, gpuRendering);
    return fx_out(outc);
}
