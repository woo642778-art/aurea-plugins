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

vec3 posterize_soft(vec3 q_c, float q_levels, float q_soft) {
    vec3 q_x = clamp(q_c, 0.0, 1.4) * q_levels;
    vec3 q_f = fract(q_x);
    vec3 q_s = smoothstep(0.5 - q_soft * 0.45, 0.5 + q_soft * 0.45, q_f);
    return (floor(q_x) + q_s) / q_levels;
}
float edge_at(vec2 uv, float q_e) {
    float q_l = fx_luma(cx_straight(uv - vec2(q_e, 0.0)).rgb);
    float q_r = fx_luma(cx_straight(uv + vec2(q_e, 0.0)).rgb);
    float q_u = fx_luma(cx_straight(uv - vec2(0.0, q_e)).rgb);
    float q_d = fx_luma(cx_straight(uv + vec2(0.0, q_e)).rgb);
    return length(vec2(q_r - q_l, q_d - q_u));
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec2 q_uv = uv;
    if (extStrokeOn > 0.5 && extBoilAmount > 0.01) {
        float q_frame = floor(t * extBoilRate);
        q_uv += fx_uv((fx_hash2(vec2(q_frame, 3.0)) - 0.5) * extBoilAmount / 100.0 * 4.0);
    }
    if (extStrokeOn > 0.5 && extStrokeAmount > 0.01) {
        vec2 q_sp = fx_rot(fx_px(q_uv), extStrokeAngle);
        float q_warp = fx_noise(vec2(q_sp.x / max(extStrokeScale, 1.0),
                                     q_sp.y / max(extStrokeScale, 1.0) * 0.25)) - 0.5;
        q_uv += fx_uv(fx_dir(extStrokeAngle) * q_warp * extStrokeWarp
                      * extStrokeAmount / 100.0);
    }
    vec4 src = cx_straight(q_uv);
    vec4 q_soft_img = fx_straight(textureLod(fxa, q_uv, 0.0));
    float q_temporal = temporalSmoothing > 0.5 ? 0.35 : 0.0;
    vec3 q_base = mix(src.rgb, q_soft_img.rgb,
                      clamp(soften / 100.0 + q_temporal, 0.0, 1.0));
    if (extPaintOn > 0.5 && extWashBleed > 0.5) {
        vec4 q_bleed = fx_blur_src(q_uv, extWashBleed, cx_taps());
        q_base = mix(q_base, fx_straight(q_bleed).rgb, 0.45);
    }
    vec3 q_cartoon = q_base;
    if (cartoonOn > 0.5) {
        vec3 q_in = softenOrder < 0.5 || softenOrder > 1.5 ? q_base : src.rgb;
        q_cartoon = posterize_soft(q_in, cartoonLevels, softerCartoon / 100.0);
        if (softenOrder > 0.5) {
            q_cartoon = mix(q_cartoon, q_soft_img.rgb, soften / 160.0);
        }
        float q_mix_amt = cartoonMix / 100.0;
        if (useMatte > 0.5) {
            vec4 q_matte_src = fx_blur_src(q_uv, expandMatte * 0.4, 16);
            float q_m = smoothstep(matteThreshold / 100.0 - 0.25,
                                   matteThreshold / 100.0 + 0.25,
                                   fx_luma(fx_straight(q_matte_src).rgb));
            q_m = mix(q_m, step(0.5, q_m), hardenMatte / 100.0);
            q_mix_amt = mix(minimumMix / 100.0, q_mix_amt, q_m);
        }
        q_cartoon = mix(q_base, q_cartoon, q_mix_amt);
    }
    vec3 q_paint = mix(q_cartoon, q_base, 1.0 - paintMix / 100.0);
    q_paint = (q_paint - 0.18) * (1.0 + boostContrast / 100.0) + 0.18;
    q_paint = mix(q_paint, vec3(1.0), whiteBoost / 100.0
                  * smoothstep(0.45, 1.0, fx_luma(q_paint)) * 0.55);
    float q_line = 0.0;
    if (linesOn > 0.5) {
        float q_style_w = lineStyle < 0.5 ? 0.6 : (lineStyle < 1.5 ? 1.0 : 1.7);
        float q_e = (0.0016 + lineWidth / 100.0 * 0.006) * q_style_w
                    * (1.0 + lineThicken / 100.0) * (1.0 + contractExpand / 100.0);
        vec2 q_line_uv = onlyBackground > 0.5 ? q_uv : q_uv;
        q_line = edge_at(q_line_uv, max(q_e, 0.0008));
        float q_med = edge_at(q_line_uv, max(q_e * 2.2, 0.0016));
        q_line = mix(q_line, q_med, lineMedian / 100.0 * 0.6);
        q_line = pow(clamp(q_line * lineIntensity / 28.0, 0.0, 1.6),
                     exp2(-lineGamma / 60.0));
        q_line = smoothstep(lineThreshold / 160.0,
                            lineThreshold / 160.0 + mix(0.02, 0.4, lineSoften / 100.0)
                            + lineBlur / 100.0 * 0.15, q_line);
        if (temporalSmoothing > 1.5) q_line *= 0.85;
    }
    vec3 col = q_paint;
    if (extPaintOn > 0.5) {
        col = cx_sat(col, 1.0 + extSaturationBoost / 100.0);
        float q_hue_var = fx_fbm(fx_px(uv) * 0.012, 3) - 0.5;
        col = cx_hue(col, q_hue_var * extHueVariation / 100.0 * 0.7);
        float q_pool = smoothstep(0.25, 0.75, fx_fbm(fx_px(uv) * 0.02 + 9.0, 4));
        col *= 1.0 - q_pool * extPigmentPooling / 100.0 * 0.22;
        col *= 1.0 - q_line * extEdgeDarkening / 100.0 * 0.35;
        float q_paper = fx_fbm(fx_px(uv) / max(extPaperScale, 0.5), 4);
        float q_gran = fx_hash(floor(fx_px(uv) / 1.7)) - 0.5;
        col = mix(col, col * extPaperColor.rgb * 1.25,
                  extPaperTexture / 100.0 * (0.35 + q_paper * 0.65));
        col += q_gran * extGranulation / 100.0 * 0.10;
        if (extDryBrush > 0.01) {
            float q_dry = smoothstep(0.55, 0.9, fx_fbm(fx_px(uv) * vec2(0.008, 0.06), 3));
            col = mix(col, extPaperColor.rgb, q_dry * extDryBrush / 100.0 * 0.7);
        }
    }
    if (linesOn > 0.5) {
        if (invertLines > 0.5) {
            col = mix(lineColor.rgb, col, q_line * lineOpacity / 100.0);
        } else {
            col = mix(col, lineColor.rgb, q_line * lineOpacity / 100.0);
        }
    }
    vec4 outc = vec4(col, src.a);
    int q_view = int(floor(view + 0.5));
    if (q_view == 1) outc.rgb = q_paint;
    if (q_view == 2) outc.rgb = mix(vec3(1.0), lineColor.rgb, q_line);
    if (q_view == 3) outc.rgb = q_cartoon;
    outc = mix(outc, src, mixWithOriginal / 100.0);
    return fx_out(outc);
}
