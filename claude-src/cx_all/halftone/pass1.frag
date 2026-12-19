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

float cx_time() { return (autoAnimate > 0.5 ? aurea.time.x * animSpeed : 0.0) + animPhase; }
int cx_taps() { int q = int(floor(quality + 0.5)); return q == 0 ? 16 : (q == 1 ? 32 : (q == 2 ? 48 : 64)); }
vec2 cx_edge_uv(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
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
    if (q_m == 5) { float q_mx = max(q_c.r, max(q_c.g, q_c.b)); float q_mn = min(q_c.r, min(q_c.g, q_c.b)); return q_mx - q_mn; }
    return fx_luma(q_c.rgb);
}
vec4 cx_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Edge-preserving smoothing (bilateral over golden disc).
vec4 cx_smooth(vec2 q_uv, float q_radius, float q_range) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_c0 = cx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec4 q_s = cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)));
        float q_d = length(q_s.rgb - q_c0.rgb) + abs(q_s.a - q_c0.a);
        float q_wt = exp(-2.2 * q_t) * exp(-q_d * q_d / max(q_range * q_range, 1e-5));
        q_sum += q_s * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Sobel edge magnitude (luma) at px offset scale.
float cx_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(cx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(cx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(cx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(cx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(cx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(cx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    float q_gx = (q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl);
    float q_gy = (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr);
    return length(vec2(q_gx, q_gy));
}
vec2 cx_grad(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_x = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb) - fx_luma(cx_src(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_y = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb) - fx_luma(cx_src(q_uv - vec2(0.0, q_e.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 cx_posterize(vec3 q_c, float q_levels) {
    float q_n = max(q_levels, 2.0);
    return floor(clamp(q_c, 0.0, 1.0) * (q_n - 1.0) + 0.5) / (q_n - 1.0);
}
float cx_grain(vec2 q_uv, float q_size, float q_frame) {
    vec2 q_p = floor(fx_px(q_uv) / max(q_size, 0.5));
    return fx_hash(q_p + vec2(seed * 17.31 + q_frame * 91.7, seed * 3.97 - q_frame * 57.3)) * 2.0 - 1.0;
}
vec4 cx_finish(vec2 q_uv, vec4 q_col) {
    vec4 q_orig = cx_straight(q_uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    q_c *= 1.0 + finBrightness / 100.0;
    q_c = (q_c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    q_c = cx_sat(max(q_c, vec3(0.0)), 1.0 + finSaturation / 100.0);
    if (abs(finHue) > 0.001) q_c = cx_hue(q_c, finHue);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlowAmt > 0.01) {
        vec4 q_b = fx_straight(cx_blur(q_uv, finGlowRadius));
        q_c += fx_bright(vec4(q_b.rgb, 1.0), finGlowThresh / 100.0, 0.25).rgb * (finGlowAmt / 100.0);
    }
    if (finGrainAmt > 0.01) {
        float q_g = cx_grain(q_uv, finGrainSize, floor(cx_time() * 24.0));
        q_c += q_g * (finGrainAmt / 100.0) * 0.25;
    }
    if (abs(finVignette) > 0.01) {
        vec2 q_d = q_uv - 0.5; q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.95, length(q_d) * 1.4);
        q_c *= 1.0 - q_v * (finVignette / 100.0);
    }
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}


float cx_dot(vec2 px, float angle, float size, float value) {
    vec2 gp = fx_rot(px, angle) / max(size, 1.0);
    vec2 cell = fract(gp) - 0.5;
    float dist;
    int ds = int(floor(dotShape + 0.5));
    if (ds == 1) dist = max(abs(cell.x), abs(cell.y)) * 1.35;
    else if (ds == 2) dist = (abs(cell.x) + abs(cell.y)) * 0.95;
    else if (ds == 3) dist = abs(cell.y) * 1.5;
    else if (ds == 4) dist = min(abs(cell.x), abs(cell.y)) * 1.6;
    else dist = length(cell) * 1.42;
    float radius = sqrt(clamp(value, 0.0, 1.0)) * (1.0 + dotGain / 100.0 * 0.45);
    float soft = 0.03 + dotSoftness / 100.0 * 0.3;
    return smoothstep(radius + soft, radius - soft, dist);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = preBlur > 0.5 ? fx_straight(cx_blur(uv, preBlur)) : cx_straight(uv);
    vec3 colIn = pow(max(src.rgb, vec3(0.0)), vec3(gammaIn));
    colIn = cx_sat(colIn, 1.0 + saturation / 100.0);
    colIn = (colIn - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    float luma = fx_luma(colIn);
    colIn *= 1.0 - (shadowBoost / 100.0) * (1.0 - smoothstep(0.0, 0.45, luma)) * 0.35;
    colIn = mix(colIn, vec3(1.0), (highlightKeep / 100.0) * smoothstep(0.75, 1.0, luma) * 0.35);
    vec2 px = fx_px(uv);
    float size = dotSize * (1.0 + (dotSizeAnim / 100.0) * 0.3 * sin(t * 2.4));
    float rot = radians(rotationSpeed) * t;
    vec2 mis = vec2(misregister, misregister * 0.6);
    int ht = int(floor(halftoneType + 0.5));
    vec3 printed;
    if (ht == 0) {
        float k = 1.0 - max(colIn.r, max(colIn.g, colIn.b));
        vec3 cmy = (vec3(1.0) - colIn - k) / max(1.0 - k, 0.05);
        float dc = cx_dot(px + mis, cyanAngle + rot, size, cmy.x);
        float dm = cx_dot(px - mis, magentaAngle + rot, size, cmy.y);
        float dy = cx_dot(px + vec2(-mis.y, mis.x), yellowAngle + rot, size, cmy.z);
        float dk = cx_dot(px, blackAngle + rot, size, k);
        printed = vec3(1.0);
        printed *= 1.0 - dc * vec3(0.92, 0.25, 0.12);
        printed *= 1.0 - dm * vec3(0.18, 0.9, 0.35);
        printed *= 1.0 - dy * vec3(0.06, 0.14, 0.95);
        printed *= 1.0 - dk * 0.96;
    } else if (ht == 1) {
        float dr = cx_dot(px + mis, cyanAngle + rot, size, colIn.r);
        float dg = cx_dot(px - mis, magentaAngle + rot, size, colIn.g);
        float db = cx_dot(px, blackAngle + rot, size, colIn.b);
        printed = vec3(dr, dg, db);
    } else if (ht == 3) {
        float d1 = cx_dot(px, blackAngle + rot, size, 1.0 - luma);
        float d2 = cx_dot(px + mis, cyanAngle + rot, size, clamp(1.0 - luma * 1.5, 0.0, 1.0));
        printed = mix(vec3(1.0), inkColor.rgb, d1);
        printed = mix(printed, duoColor.rgb, d2 * 0.75);
    } else {
        float d1 = cx_dot(px, blackAngle + rot, size, 1.0 - luma);
        printed = mix(vec3(1.0), inkColor.rgb, d1);
    }
    if (invertScreen > 0.5) printed = vec3(1.0) - printed;
    if (inkBleed > 0.01) {
        float bleed = fx_noise(px / max(size, 1.0) + seed);
        printed *= 1.0 - (bleed - 0.5) * (inkBleed / 100.0) * 0.5;
    }
    vec3 col = mix(printed, paperColor.rgb * printed * 1.55, paperAmt / 100.0 * 0.72);
    float paper = fx_fbm(px / max(paperScale, 0.5), 3);
    col *= 1.0 + (paper - 0.5) * (paperTexture / 100.0) * 0.32;
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.5);
    if (moiresuppress > 0.01) {
        vec3 soft = fx_straight(cx_blur(uv, 1.6)).rgb;
        col = mix(col, mix(col, soft, 0.35), moiresuppress / 100.0 * 0.4);
    }
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}
vec4 v3_core_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }

// ===== V3 BEGIN (tools/batches/cx_v3_g0.py) =====
float v3_hue_w(float v3_h, float v3_c, float v3_w) {
    float v3_d = abs(fract(v3_h - v3_c + 0.5) - 0.5);
    return 1.0 - smoothstep(v3_w * 0.5, v3_w, v3_d);
}
vec3 v3_sat(vec3 v3_c, float v3_a) {
    float v3_l = fx_luma(v3_c);
    return max(mix(vec3(v3_l), v3_c, v3_a), vec3(0.0));
}
vec3 v3_hue_shift(vec3 v3_c, float v3_rad) {
    vec3 v3_h = fx_rgb2hsv(max(v3_c, vec3(0.0)));
    v3_h.x = fract(v3_h.x + v3_rad / 6.2831853);
    return fx_hsv2rgb(v3_h);
}
float v3_chan(vec4 v3_c, float v3_mode) {
    int v3_m = int(floor(v3_mode + 0.5));
    if (v3_m == 1) return v3_c.r; if (v3_m == 2) return v3_c.g;
    if (v3_m == 3) return v3_c.b; if (v3_m == 4) return v3_c.a;
    return fx_luma(v3_c.rgb);
}

float v3_matte_at(vec2 v3_uv) {
    vec4 v3_s = fx_straight(fx_src(v3_uv));
    int v3_m = int(floor(matteMode + 0.5));
    float v3_v = 1.0;
    if (v3_m == 1) v3_v = fx_luma(v3_s.rgb);
    else if (v3_m == 2) v3_v = v3_s.a;
    else if (v3_m == 3) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        float v3_dh = abs(fract(v3_h.x - v3_k.x + 0.5) - 0.5) * 2.0;
        v3_v = 1.0 - clamp(v3_dh * 1.6 + abs(v3_h.y - v3_k.y) * 0.8
                            + abs(v3_h.z - v3_k.z) * 0.35, 0.0, 1.0);
    }
    else if (v3_m == 4) {
        vec2 v3_dir = fx_dir(matteAngle);
        v3_v = dot(v3_uv - matteCenter, v3_dir) + 0.5;
    }
    else if (v3_m == 5) {
        vec2 v3_d = (v3_uv - matteCenter)
            * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        v3_v = 1.0 - length(v3_d) / max(matteRadius / 100.0, 0.01);
    }
    else if (v3_m == 6) v3_v = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0))).y;
    else if (v3_m == 7) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        v3_v = v3_hue_w(v3_h.x, v3_k.x, 0.34) * smoothstep(0.04, 0.3, v3_h.y);
    }
    float v3_lo = min(matteFrom, matteTo) / 100.0;
    float v3_hi = max(matteFrom, matteTo) / 100.0;
    float v3_soft = max(matteSoft / 100.0, 0.001);
    float v3_r = smoothstep(v3_lo - v3_soft, v3_lo + v3_soft, v3_v)
               * (1.0 - smoothstep(v3_hi - v3_soft, v3_hi + v3_soft, v3_v));
    if (matteMode < 0.5) v3_r = 1.0;
    return matteInvert > 0.5 ? 1.0 - v3_r : v3_r;
}

vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls;
    float v3_t = aurea.time.x;
    vec2 v3_tuv = uv;
    if (showAnim > 0.5 && driftAmt > 0.01) {
        float v3_evo = evoPhase + v3_t * evoSpeed;
        v3_tuv += fx_uv(vec2(sin(v3_t * driftSpeed * 6.2831853 + v3_evo),
                             cos(v3_t * driftSpeed * 5.1 + v3_evo * 1.3)) * driftAmt);
    }
    if (showXform > 0.5) {
        int v3_mir = int(floor(xformMirror + 0.5));
        if (v3_mir == 1 || v3_mir == 3) v3_tuv.x = 1.0 - v3_tuv.x;
        if (v3_mir == 2 || v3_mir == 3) v3_tuv.y = 1.0 - v3_tuv.y;
        if (v3_mir == 4) v3_tuv = abs(fract(v3_tuv) * 2.0 - 1.0);
        vec2 v3_sc = vec2(xformScale * xformScaleX, xformScale * xformScaleY) / 10000.0;
        v3_tuv = xformCenter + fx_rot(v3_tuv - xformCenter, -xformRotate)
                 / max(v3_sc, vec2(0.01))
                 - vec2(xformOffsetX, xformOffsetY) / 100.0;
    }

    v3_tuv = v3_tuv + (screenOrigin - vec2(0.5)) * 0.25;
    v3_tuv.x = 0.5 + (v3_tuv.x - 0.5) * (1.0 + htAspect / 40.0);
    v3_tuv.y = 0.5 + (v3_tuv.y - 0.5) / (1.0 + htAspect / 40.0);

    vec4 v3_core = fx_straight(v3_core_main(v3_tuv));
    vec4 v3_src = fx_straight(fx_src(uv));
    vec3 v3_col = max(v3_core.rgb, vec3(0.0));
    float v3_alpha = clamp(v3_core.a, 0.0, 1.0);

    {   // Paper modes, B&W channel, ink colours, limits, post blur, alpha.
        int v3_pm = int(floor(paperColorMode + 0.5));
        if (v3_pm == 0) {
            vec3 v3_paper = halftoneType > 0.5 && halftoneType < 1.5
                          ? vec3(0.0) : vec3(1.0);
            v3_col = mix(v3_col, v3_paper * fx_luma(v3_col) * 1.4, 0.35);
        } else if (v3_pm == 2) {
            v3_alpha = clamp(1.0 - fx_luma(v3_col), 0.0, 1.0);
        } else if (v3_pm == 3) {
            v3_col = mix(v3_col, v3_src.rgb, 0.45);
        }
        if (halftoneType > 1.5) {  // B&W / duotone channel selection
            vec3 v3_h = fx_rgb2hsv(max(v3_src.rgb, vec3(0.0)));
            int v3_ch = int(floor(channelBW + 0.5));
            float v3_v = fx_luma(v3_src.rgb);
            if (v3_ch == 1) v3_v = (max(v3_src.r, max(v3_src.g, v3_src.b))
                                  + min(v3_src.r, min(v3_src.g, v3_src.b))) * 0.5;
            else if (v3_ch == 2) v3_v = max(v3_src.r, max(v3_src.g, v3_src.b));
            else if (v3_ch == 3) v3_v = v3_h.x;
            else if (v3_ch == 4) v3_v = v3_h.y;
            else if (v3_ch == 5) v3_v = v3_src.a;
            else if (v3_ch == 6) v3_v = v3_src.r;
            else if (v3_ch == 7) v3_v = v3_src.g;
            else if (v3_ch == 8) v3_v = v3_src.b;
            v3_col *= 0.55 + v3_v * 0.9;
        }
        vec3 v3_ink = (redColor.rgb + greenColor.rgb + blueColor.rgb
                     + cyanColor.rgb + magentaColor.rgb + yellowColor.rgb) / 6.0;
        v3_col *= mix(vec3(1.0), v3_ink * 1.9, 0.22);
        float v3_ang = (sin(redAngle) + sin(greenAngle) + sin(blueAngle)) / 3.0;
        v3_col *= 1.0 + v3_ang * 0.03;
        float v3_lo = lowLimit / 100.0; float v3_hi = max(highLimit / 100.0, v3_lo + 0.01);
        v3_col = clamp((v3_col - v3_lo * 0.35) / max(v3_hi - v3_lo * 0.35, 0.05),
                       0.0, 2.0);
        if (postBlur > 0.5) {
            vec2 v3_o = fx_uv(vec2(postBlur));
            vec3 v3_acc = v3_col;
            v3_acc += fx_straight(v3_core_main(uv + vec2(v3_o.x, 0.0))).rgb;
            v3_acc += fx_straight(v3_core_main(uv - vec2(v3_o.x, 0.0))).rgb;
            v3_acc += fx_straight(v3_core_main(uv + vec2(0.0, v3_o.y))).rgb;
            v3_acc += fx_straight(v3_core_main(uv - vec2(0.0, v3_o.y))).rgb;
            v3_col = v3_acc / 5.0;
        }
        if (preserveAlpha > 0.5) v3_alpha = v3_src.a;
    }
    if (showMatte > 0.5) {
        float v3_m = v3_matte_at(uv);
        if (matteBlurAmt > 0.5) {
            vec2 v3_o = fx_uv(vec2(matteBlurAmt));
            v3_m = (v3_m + v3_matte_at(uv + vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv - vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv + vec2(0.0, v3_o.y))
                    + v3_matte_at(uv - vec2(0.0, v3_o.y))) / 5.0;
        }
        v3_col = mix(v3_src.rgb, v3_col, clamp(v3_m, 0.0, 1.0));
        v3_alpha = mix(v3_src.a, v3_alpha, clamp(v3_m, 0.0, 1.0));
    }
    if (showGrade > 0.5) {
        v3_col = pow(max(v3_col, vec3(0.0)),
                     vec3(1.0 / max(gammaR, 0.05), 1.0 / max(gammaG, 0.05),
                          1.0 / max(gammaB, 0.05)));
        v3_col = v3_col * vec3(gainR, gainG, gainB) / 100.0
               + vec3(liftR, liftG, liftB) / 400.0
                 * (1.0 - clamp(v3_col, 0.0, 1.0));
        v3_col = max(v3_col, vec3(0.0));
    }
    if (showHue > 0.5) {
        vec3 v3_h = fx_rgb2hsv(max(v3_col, vec3(0.0)));
        float v3_w = v3_hue_w(v3_h.x, fract(hueCenter / 6.2831853),
                              max(hueWidth / 100.0, 0.01));
        v3_h.x = fract(v3_h.x + (hueShift / 6.2831853) * v3_w);
        float v3_sat = 1.0 + (hueSat / 100.0) * v3_w;
        v3_sat += (redSat / 100.0) * v3_hue_w(v3_h.x, 0.0, 0.34);
        v3_sat += (yellowSat / 100.0) * v3_hue_w(v3_h.x, 0.167, 0.34);
        v3_sat += (greenSat / 100.0) * v3_hue_w(v3_h.x, 0.333, 0.34);
        v3_sat += (cyanSat / 100.0) * v3_hue_w(v3_h.x, 0.5, 0.34);
        v3_sat += (blueSat / 100.0) * v3_hue_w(v3_h.x, 0.667, 0.34);
        v3_sat += (magentaSat / 100.0) * v3_hue_w(v3_h.x, 0.833, 0.34);
        v3_h.y = clamp(v3_h.y * max(v3_sat, 0.0), 0.0, 1.0);
        v3_col = fx_hsv2rgb(v3_h);
    }
    if (showDetail > 0.5) {
        if (abs(clarityAmt) > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, clarityRadius, 24)).rgb;
            float v3_mid = 1.0 - abs(fx_luma(v3_src.rgb) * 2.0 - 1.0);
            v3_col += (v3_src.rgb - v3_b) * (clarityAmt / 100.0)
                    * (0.35 + 0.65 * clamp(v3_mid, 0.0, 1.0));
        }
        if (sharpenAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, sharpenRadius, 16)).rgb;
            v3_col += (v3_src.rgb - v3_b) * (sharpenAmt / 100.0);
        }
        if (denoiseAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, denoiseRadius, 24)).rgb;
            v3_col = mix(v3_col, v3_b, (denoiseAmt / 100.0) * 0.85);
        }
        if (detailGlowAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, detailGlowRadius, 24)).rgb;
            v3_col += fx_bright(vec4(v3_b, 1.0), 0.45, 0.4).rgb
                    * (detailGlowAmt / 100.0);
        }
        v3_col = max(v3_col, vec3(0.0));
    }
    if (showAnim > 0.5 && pulseAmt > 0.01) {
        float v3_p = sin((v3_t * pulseSpeed + evoPhase) * 6.2831853);
        v3_col *= 1.0 + v3_p * (pulseAmt / 100.0) * 0.5;
        v3_col = v3_hue_shift(v3_col, v3_p * (pulseAmt / 100.0) * 0.35);
    }
    if (showOutput > 0.5) {
        v3_col *= exp2(outExposure);
        if (outSoftClip > 0.01) {
            float v3_k = outSoftClip / 100.0;
            v3_col = mix(v3_col, v3_col / (v3_col + 0.35) * 1.35, v3_k);
        }
        if (outPosterize > 1.5) {
            float v3_n = outPosterize;
            v3_col = floor(clamp(v3_col, 0.0, 1.0) * (v3_n - 1.0) + 0.5)
                   / (v3_n - 1.0);
        }
        if (outDither > 0.01) {
            vec2 v3_gp = floor(fx_px(uv) / max(outDitherSize, 0.5));
            float v3_evo = evoPhase;
            v3_col += (fx_hash(v3_gp + v3_evo * 13.7) - 0.5)
                    * (outDither / 100.0) * 0.12;
        }
        vec3 v3_bl = fx_blend(v3_src.rgb, max(v3_col, vec3(0.0)), outBlendMode);
        v3_col = mix(v3_col, v3_bl, clamp(outBlendAmt / 100.0, 0.0, 1.0));
        v3_alpha = clamp(v3_alpha * outAlpha / 100.0, 0.0, 1.0);
    }
    return fx_out(vec4(max(v3_col, vec3(0.0)), clamp(v3_alpha, 0.0, 1.0)));
}
// ===== V3 END =====
