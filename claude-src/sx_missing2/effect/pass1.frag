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

vec2 b3_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(max(q_px, 0.25)));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb)
              - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb)
              - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
float b3_edge(vec2 q_uv, float q_px) { return length(b3_grad(q_uv, q_px)); }
vec4 b3_blurS(vec2 q_uv, float q_rad, int q_taps) {
    return fx_straight(fx_blur_src(q_uv, q_rad, q_taps));
}
vec4 b3_histS(vec2 q_uv) {
#ifdef AUREA_HISTORY
    return fx_straight(textureLod(aurea_history, q_uv, 0.0));
#else
    return sx_srcS(q_uv);
#endif
}
vec3 b3_hueRot(vec3 q_c, float q_ang) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float b3_gate(float q_e, float q_thr, float q_soft) {
    return smoothstep(q_thr, q_thr + max(q_soft, 0.001), q_e);
}

float sx_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(maskLayer, q_uv, 0.0));
    float q_v = maskUse < 0.5 ? sx_lum(q_m.rgb) : maskUse < 1.5 ? q_m.a :
                maskUse < 2.5 ? q_m.r : maskUse < 3.5 ? q_m.g : q_m.b;
    q_v = mix(q_v, 1.0 - q_v, (invertMask > 0.5) ? 1.0 : 0.0);
    return clamp(q_v * (1.0 + blurMask), 0.0, 1.0);
}
vec4 sx_maskMix(vec4 q_res, vec2 q_uv) {
    vec4 q_r = fx_straight(q_res);
    vec4 q_s = sx_srcS(q_uv);
    float q_k = sx_mask(q_uv) * (1.0 - mixAmt);
    return fx_out(vec4(mix(q_s.rgb, q_r.rgb, q_k), mix(q_s.a, q_r.a, q_k)));
}

vec3 b3_op(vec3 q_c, vec2 q_uv, vec4 q_src, float q_op, float q_amt, float q_par) {
    int q_o = int(floor(q_op + 0.5));
    if (q_o == 0 || q_amt < 0.001) return q_c;
    vec3 q_r = q_c;
    if (q_o == 1) q_r = b3_blurS(q_uv, 2.0 + q_par * 46.0, 24).rgb;
    else if (q_o == 2) {
        vec3 q_b = b3_blurS(q_uv, 2.0 + q_par * 14.0, 20).rgb;
        q_r = q_c + (q_c - q_b) * (0.5 + q_par * 2.0);
    } else if (q_o == 3) {
        float q_e = b3_gate(b3_edge(q_uv, 1.0 + q_par * 5.0) * 2.2, 0.05, 0.15);
        q_r = mix(q_c * 0.25, vec3(1.0), q_e);
    } else if (q_o == 4) {
        vec2 q_g = b3_grad(q_uv, 1.5 + q_par * 4.0);
        q_r = vec3(0.5 + (q_g.x - q_g.y) * (1.5 + q_par * 4.0)) * (0.4 + sx_lum(q_c));
    } else if (q_o == 5) {
        vec4 q_b = b3_blurS(q_uv, 6.0 + q_par * 60.0, 24);
        q_r = q_c + q_b.rgb * smoothstep(0.35, 0.9, sx_lum(q_b.rgb)) * 1.4;
    } else if (q_o == 6) {
        float q_steps = mix(24.0, 3.0, q_par);
        q_r = floor(clamp(q_c, 0.0, 1.0) * q_steps + 0.5) / q_steps;
    } else if (q_o == 7) q_r = b3_hueRot(q_c, (q_par - 0.25) * 6.28318);
    else if (q_o == 8) q_r = 1.0 - clamp(q_c, 0.0, 1.0);
    else if (q_o == 9) {
        float q_t = mix(0.15, 0.85, q_par);
        q_r = mix(q_c, 1.0 - clamp(q_c, 0.0, 1.0), step(vec3(q_t), q_c));
    } else if (q_o == 10) {
        float q_n = fx_hash(floor(fx_px(q_uv) / (0.5 + q_par * 3.0))
                            + floor(aurea.time.y) * 0.37 + seed * 31.0) - 0.5;
        q_r = q_c + q_n * 0.45;
    } else if (q_o == 11) {
        float q_d = length((q_uv - 0.5) * vec2(1.2, 1.0)) * 1.4142;
        q_r = q_c * (1.0 - smoothstep(mix(1.1, 0.35, q_par), 1.35, q_d) * 0.9);
    } else if (q_o == 12) {
        vec2 q_off = fx_uv(vec2(q_par * 22.0 * (q_uv.x - 0.5) * 2.0, 0.0));
        q_r = vec3(sx_srcS(q_uv + q_off).r, q_c.g, sx_srcS(q_uv - q_off).b);
    } else if (q_o == 13) {
        float q_cell = mix(4.0, 90.0, q_par);
        vec2 q_puv = (floor(q_uv * q_cell) + 0.5) / q_cell;
        q_r = sx_srcS(q_puv).rgb;
    } else if (q_o == 14) q_r = sx_hsvAdj(q_c, 0.0, q_par * 3.0);
    else if (q_o == 15) q_r = (q_c - 0.18) * (0.4 + q_par * 2.2) + 0.18;
    else if (q_o == 16) {
        float q_l = sx_lum(q_c);
        q_r = mix(vec3(0.05, 0.02, 0.18), vec3(1.0, 0.55, 0.15),
                  smoothstep(0.0, 0.65, q_l));
        q_r = mix(q_r, vec3(1.0, 0.95, 0.8), smoothstep(0.65, 1.0, q_l));
        q_r *= 0.35 + q_par * 1.3;
    } else if (q_o == 17) {
        vec2 q_d = q_uv - 0.5;
        float q_ang = atan(q_d.y, q_d.x);
        float q_seg = 3.14159 / (2.0 + floor(q_par * 6.0));
        q_ang = abs(mod(q_ang, 2.0 * q_seg) - q_seg);
        vec2 q_kuv = 0.5 + vec2(cos(q_ang), sin(q_ang)) * length(q_d);
        q_r = sx_srcS(q_kuv).rgb;
    }
    return mix(q_c, max(q_r, vec3(0.0)), clamp(q_amt, 0.0, 1.0));
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_c = q_src.rgb;
    int q_om = int(floor(orderMode + 0.5));
    if (q_om == 2) {
        vec3 q_sum = q_c; float q_n = 1.0;
        if (op1On > 0.5) { q_sum += b3_op(q_c, uv, q_src, op1, op1Amt, op1Par); q_n += 1.0; }
        if (op2On > 0.5) { q_sum += b3_op(q_c, uv, q_src, op2, op2Amt, op2Par); q_n += 1.0; }
        if (op3On > 0.5) { q_sum += b3_op(q_c, uv, q_src, op3, op3Amt, op3Par); q_n += 1.0; }
        if (op4On > 0.5) { q_sum += b3_op(q_c, uv, q_src, op4, op4Amt, op4Par); q_n += 1.0; }
        q_c = q_sum / q_n * 1.35;
    } else if (q_om == 1) {
        if (op4On > 0.5) q_c = b3_op(q_c, uv, q_src, op4, op4Amt, op4Par);
        if (op3On > 0.5) q_c = b3_op(q_c, uv, q_src, op3, op3Amt, op3Par);
        if (op2On > 0.5) q_c = b3_op(q_c, uv, q_src, op2, op2Amt, op2Par);
        if (op1On > 0.5) q_c = b3_op(q_c, uv, q_src, op1, op1Amt, op1Par);
    } else {
        if (op1On > 0.5) q_c = b3_op(q_c, uv, q_src, op1, op1Amt, op1Par);
        if (op2On > 0.5) q_c = b3_op(q_c, uv, q_src, op2, op2Amt, op2Par);
        if (op3On > 0.5) q_c = b3_op(q_c, uv, q_src, op3, op3Amt, op3Par);
        if (op4On > 0.5) q_c = b3_op(q_c, uv, q_src, op4, op4Amt, op4Par);
    }
    q_c = mix(q_src.rgb, q_c, masterAmt);
    return sx_maskMix(fx_out(vec4(max(q_c, vec3(0.0)), q_src.a)), uv);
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

vec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }
