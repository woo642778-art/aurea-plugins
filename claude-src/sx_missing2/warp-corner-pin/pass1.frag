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
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y));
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
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}
vec2 sx_wrapUv(vec2 q_uv, float q_mode) {
    if (q_mode < 0.5) return q_uv;
    if (q_mode < 1.5) return fract(q_uv);
    if (q_mode < 2.5) return 1.0 - abs(1.0 - mod(q_uv, 2.0));
    return clamp(q_uv, 0.001, 0.999);
}
vec4 sx_sample(vec2 q_uv, float q_mode) { return fx_src(sx_wrapUv(q_uv, q_mode)); }
float sx_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 sx_asp(vec2 q_v) { return q_v * vec2(sx_aspect(), 1.0); }
float sx_segDist(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}

vec2 sx_bilinearInv(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d) {
    vec2 q_e = q_b - q_a; vec2 q_f = q_d - q_a; vec2 q_g = q_a - q_b + q_c - q_d;
    vec2 q_h = q_p - q_a;
    float q_k2 = q_g.x * q_f.y - q_g.y * q_f.x;
    float q_k1 = q_e.x * q_f.y - q_e.y * q_f.x + q_h.x * q_g.y - q_h.y * q_g.x;
    float q_k0 = q_h.x * q_e.y - q_h.y * q_e.x;
    float q_v;
    if (abs(q_k2) < 1e-6) q_v = -q_k0 / (q_k1 + sign(q_k1 + 1e-6) * 1e-6);
    else {
        float q_disc = max(q_k1 * q_k1 - 4.0 * q_k2 * q_k0, 0.0);
        q_v = (-q_k1 - sqrt(q_disc)) / (2.0 * q_k2);
        if (q_v < -0.5 || q_v > 1.5) q_v = (-q_k1 + sqrt(q_disc)) / (2.0 * q_k2);
    }
    vec2 q_den = q_e + q_g * q_v;
    float q_u = abs(q_den.x) > abs(q_den.y) ? (q_h.x - q_f.x * q_v) / (q_den.x + sign(q_den.x + 1e-6) * 1e-6)
                                            : (q_h.y - q_f.y * q_v) / (q_den.y + sign(q_den.y + 1e-6) * 1e-6);
    return vec2(q_u, q_v);
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec2 q_p = center + fx_rot(uv - center, angle) / max(scaleAmt, 0.05);
    vec2 q_tl = mix(vec2(0.0, 0.0), cornerTL, perspectiveAmt);
    vec2 q_tr = mix(vec2(1.0, 0.0), cornerTR, perspectiveAmt);
    vec2 q_br = mix(vec2(1.0, 1.0), cornerBR, perspectiveAmt);
    vec2 q_bl = mix(vec2(0.0, 1.0), cornerBL, perspectiveAmt);
    vec2 q_suv = sx_bilinearInv(q_p, q_tl, q_tr, q_br, q_bl);
    float q_inside = smoothstep(-edgeFeather, edgeFeather, q_suv.x) * smoothstep(1.0 + edgeFeather, 1.0 - edgeFeather, q_suv.x)
                   * smoothstep(-edgeFeather, edgeFeather, q_suv.y) * smoothstep(1.0 + edgeFeather, 1.0 - edgeFeather, q_suv.y);
    vec4 q_c = blurAmt > 0.3 ? fx_straight(fx_blur_src(q_suv, blurAmt, 12))
                             : fx_straight(sx_sample(q_suv, edgeMode));
    if (edgeMode < 0.5) { q_c.a *= q_inside; }
    float q_shadow = 0.0;
    vec2 q_shUv = sx_bilinearInv(q_p - shadowOffset, q_tl, q_tr, q_br, q_bl);
    q_shadow = step(0.0, q_shUv.x) * step(q_shUv.x, 1.0) * step(0.0, q_shUv.y) * step(q_shUv.y, 1.0);
    q_shadow *= exp(-shadowBlur * 0.0) * shadowAmt * (1.0 - q_inside);
    vec3 q_res = mix(vec3(0.02), q_c.rgb, clamp(q_c.a + q_inside * 0.0, 0.0, 1.0));
    q_res = mix(q_res, q_c.rgb, q_inside);
    q_res *= 1.0 - clamp(q_shadow, 0.0, 1.0) * 0.55;
    if (gridAmt > 0.001) {
        vec2 q_g = abs(fract(q_suv * float(gridCount)) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y)) * q_inside;
        q_res = mix(q_res, gridColor.rgb, q_line * gridAmt);
    }
    if (showCorners > 0.5) {
        float q_d = min(min(length(sx_asp(uv - cornerTL)), length(sx_asp(uv - cornerTR))),
                        min(length(sx_asp(uv - cornerBR)), length(sx_asp(uv - cornerBL))));
        q_res = mix(q_res, cornerColor.rgb, smoothstep(cornerSize, cornerSize * 0.5, q_d));
    }
    q_res += vec3(fx_hash(floor(fx_px(uv)) + seed) - 0.5) * 0.004;
    q_res = mix(q_res, q_src.rgb, blendSource);
    float q_a = clamp(mix(max(q_c.a * q_inside, clamp(q_shadow, 0.0, 1.0) * 0.6), q_src.a, blendSource) * alphaAmt, 0.0, 1.0);
    if (edgeMode > 0.5) q_a = clamp(max(q_a, q_c.a), 0.0, 1.0);
    return fx_out(vec4(max(q_res, vec3(0.0)), q_a));
}

vec4 sx_tail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    q_c.rgb *= coreBright;
    q_c.rgb = max((q_c.rgb - 0.18) * coreContrast + 0.18, vec3(0.0));
    q_c.rgb = sx_hsvAdj(q_c.rgb, 0.0, coreSat);
    if (tintAmt > 0.001)
        q_c.rgb = mix(q_c.rgb, tintColor.rgb * max(sx_lum(q_c.rgb), 0.02), tintAmt);
    q_c.a = clamp(q_c.a * alphaScale, 0.0, 1.0);
    return fx_out(q_c);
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

vec4 aurea_main(vec2 uv) { return sx_detail(sx_tail(sx_core(uv), uv), uv); }
