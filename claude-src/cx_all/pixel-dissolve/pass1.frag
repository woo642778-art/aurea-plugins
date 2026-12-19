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

float ease_prog(float q_x) {
    float q_y = q_x;
    q_y = mix(q_y, q_y * q_y, easeIn / 100.0 * 0.6);
    q_y = mix(q_y, q_y * q_y * (3.0 - 2.0 * q_y), easeMid / 100.0 * 0.6);
    q_y = mix(q_y, 1.0 - (1.0 - q_y) * (1.0 - q_y), easeOut / 100.0 * 0.6);
    return clamp(q_y, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    float q_prog = animation < 0.5 ? clamp(t / 4.0, 0.0, 1.0) : percentDone / 100.0;
    q_prog = ease_prog(clamp(q_prog * 100.0 / max(dissolveDuration, 1.0), 0.0, 1.0));
    vec2 q_cell = vec2(size * sizeX / 100.0, size * sizeY / 100.0);
    if (extMosaicOn > 0.5) q_cell.x *= extPixelAspect / 100.0;
    q_cell = max(q_cell, vec2(1.0));
    vec2 q_px = fx_px(uv) + vec2(shiftX, shiftY);
    vec2 q_id = floor(q_px / q_cell);
    vec2 q_cell_uv = fx_uv((q_id + 0.5) * q_cell - vec2(shiftX, shiftY));
    float q_seed = extDissolveOn > 0.5 ? extRandomSeed : 7.0;
    float q_rand = fx_hash(q_id + q_seed);
    float q_order = q_rand;
    if (extDissolveOn > 0.5) {
        int q_om = int(floor(extOrder + 0.5));
        vec2 q_dir = fx_dir(extOrderAngle);
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        if (q_om == 1) q_order = q_cell_uv.x;
        else if (q_om == 2) q_order = 1.0 - q_cell_uv.x;
        else if (q_om == 3) q_order = q_cell_uv.y;
        else if (q_om == 4) q_order = 1.0 - q_cell_uv.y;
        else if (q_om == 5) q_order = clamp(length((q_cell_uv - extCenter) * vec2(q_aspect, 1.0)) * 1.6, 0.0, 1.0);
        else if (q_om == 6) q_order = 1.0 - clamp(length((q_cell_uv - extCenter) * vec2(q_aspect, 1.0)) * 1.6, 0.0, 1.0);
        else if (q_om == 7) q_order = fx_luma(cx_straight(q_cell_uv).rgb);
        q_order = clamp(q_order + dot(q_cell_uv - 0.5, q_dir) * 0.15
                        + (q_rand - 0.5) * 0.25, 0.0, 1.0);
        float q_mid = extMidpoint / 100.0;
        q_order = q_order < q_mid ? q_order / max(q_mid, 0.01) * 0.5
                                  : 0.5 + (q_order - q_mid) / max(1.0 - q_mid, 0.01) * 0.5;
    }
    float q_soft = extDissolveOn > 0.5 ? mix(0.005, 0.22, extCellSoftness / 100.0) : 0.04;
    float q_reveal = smoothstep(q_order - q_soft, q_order + q_soft, q_prog);
    int q_style = int(floor(style + 0.5));
    vec2 q_sample_uv = uv;
    float q_scramble_amt = scramble / 100.0 * sin(q_prog * 3.14159);
    if (q_style == 0 || q_style == 1) {
        q_sample_uv = mix(uv, q_cell_uv, clamp(sin(q_prog * 3.14159) * 1.4, 0.0, 1.0));
    }
    if (q_style == 3 || q_scramble_amt > 0.01) {
        vec2 q_off = (fx_hash2(q_id + q_seed + 3.0) - 0.5) * q_scramble_amt * 0.24;
        q_sample_uv += q_off;
    }
    if (extDissolveOn > 0.5) {
        float q_peak = sin(q_prog * 3.14159);
        if (extBlockScaleAnim > 0.01) {
            q_sample_uv = mix(q_sample_uv, q_cell_uv, q_peak * extBlockScaleAnim / 100.0);
        }
        if (abs(extBlockRotation) > 0.01) {
            vec2 q_local = fx_rot(uv - q_cell_uv, radians(extBlockRotation) * q_peak
                                  * (q_rand - 0.5) * 2.0);
            q_sample_uv = q_cell_uv + q_local;
        }
    }
    vec4 q_src;
    if (colorSmoothness > 0.5) {
        q_src = fx_straight(fx_blur_src(q_sample_uv, colorSmoothness * 0.25, cx_taps()));
        q_src = mix(cx_straight(q_sample_uv), q_src, clamp(sin(q_prog * 3.14159) * 1.3, 0.0, 1.0));
    } else {
        q_src = cx_straight(q_sample_uv);
    }
    vec4 q_reveal_img = vec4(0.0);
    if (layerToReveal_connected) {
        q_reveal_img = fx_straight(textureLod(layerToReveal, q_sample_uv, 0.0));
    }
    vec4 col = mix(q_src, q_reveal_img, q_reveal);
    if (prismEnable > 0.5) {
        float q_prism = prismDepthDelta / 100.0 * sin(q_prog * 3.14159);
        vec2 q_off = fx_uv(vec2(q_prism * 14.0, 0.0));
        if (prismSmoothMode > 1.5) q_off *= 1.8;
        col.r = mix(col.r, cx_straight(q_sample_uv + q_off).r, 0.65);
        col.b = mix(col.b, cx_straight(q_sample_uv - q_off).b, 0.65);
    }
    if (extDissolveOn > 0.5) {
        float q_peak = sin(q_prog * 3.14159);
        float q_edge = q_reveal * (1.0 - q_reveal) * 4.0;
        col.rgb += extEdgeColor.rgb * q_edge * extEdgeGlow / 100.0;
        if (extChromaSplit > 0.01) {
            vec2 q_off = fx_uv(vec2(extChromaSplit * q_peak, 0.0));
            col.r = mix(col.r, cx_straight(uv + q_off).r, 0.7);
            col.b = mix(col.b, cx_straight(uv - q_off).b, 0.7);
        }
        col.rgb *= 1.0 + q_peak * extBrightnessPeak / 100.0 * 0.6;
        col.rgb = cx_sat(col.rgb, 1.0 + q_peak * extSaturationPeak / 100.0 * 0.7);
        if (extDigitalNoise > 0.01) {
            float q_n = fx_hash(floor(fx_px(uv) / 3.0) + floor(t * 18.0));
            col.rgb += (q_n - 0.5) * extDigitalNoise / 100.0 * q_peak * 0.5;
        }
        if (extScanlines > 0.01) {
            col.rgb *= 1.0 - extScanlines / 100.0 * 0.35
                       * (0.5 + 0.5 * sin(fx_px(uv).y * 3.14159));
        }
    }
    if (extMosaicOn > 0.5) {
        if (extColorQuantize > 0.5) {
            col.rgb = floor(col.rgb * extColorQuantize + 0.5) / extColorQuantize;
        }
        if (extDither > 0.01) {
            float q_d = fx_hash(floor(fx_px(uv))) - 0.5;
            col.rgb += q_d * extDither / 100.0 * 0.12;
        }
        if (extGridLines > 0.01) {
            vec2 q_g = fract(q_px / q_cell);
            float q_line = 1.0 - smoothstep(0.0, 0.06, min(min(q_g.x, 1.0 - q_g.x),
                                                           min(q_g.y, 1.0 - q_g.y)));
            col.rgb = mix(col.rgb, extGridColor.rgb, q_line * extGridLines / 100.0);
        }
    }
    col.rgb = cx_colorcorrect(col.rgb);
    return fx_out(col);
}
