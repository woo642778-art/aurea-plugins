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
    vec4 q_out = vec4(q_c, q_a);
    float q_m = clamp(mixAmount * 0.01, 0.0, 1.0);
    return mix(q_orig, q_out, q_m);
}

float tr_ease(float q_t) {
    int q_m = int(floor(animCurve + 0.5));
    float q_e = q_t;
    if (q_m == 1) q_e = q_t * q_t;
    else if (q_m == 2) q_e = 1.0 - (1.0 - q_t) * (1.0 - q_t);
    else if (q_m == 3) q_e = q_t * q_t * (3.0 - 2.0 * q_t);
    else if (q_m == 4) q_e = q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0);
    else if (q_m == 5) {
        float q_u = q_t - 1.0;
        q_e = 1.0 + 2.7 * q_u * q_u * q_u + 1.7 * q_u * q_u;
    }
    return mix(q_t, q_e, clamp(easeAmount * 0.01, 0.0, 1.0));
}
float tr_t() {
    float q_t = clamp(progress * 0.01, 0.0, 1.0);
    if (reverseTrans > 0.5) q_t = 1.0 - q_t;
    return clamp(tr_ease(q_t), 0.0, 1.0);
}
float tr_peak(float q_t) {
    return pow(max(sin(3.14159265 * clamp(q_t, 0.0, 1.0)), 0.0),
               max(peakCurve, 0.05));
}
float tr_diss(float q_t) {
    float q_a = dissolveStart * 0.01;
    float q_b = max(dissolveEnd * 0.01, q_a + 0.001);
    return smoothstep(q_a, q_b, q_t);
}
float tr_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec4 tr_bg() {
    int q_m = int(floor(background + 0.5));
    float q_a = clamp(bgAlpha * 0.01, 0.0, 1.0);
    if (q_m == 0) return vec4(0.0);
    if (q_m == 1) return vec4(vec3(0.0), q_a);
    if (q_m == 2) return vec4(vec3(1.0), q_a);
    return vec4(max(bgColor.rgb, vec3(0.0)), q_a);
}
vec4 tr_from(vec2 q_uv) {
    return fx_straight(fx_src(gx_edge_uv(q_uv, edgeMode)));
}
vec4 tr_to(vec2 q_uv) {
    if (!toLayer_connected) return tr_bg();
    return fx_straight(textureLod(toLayer, gx_edge_uv(q_uv, edgeMode), 0.0));
}
vec4 tr_mix(vec4 q_a, vec4 q_b, float q_m) {
    vec4 q_pa = vec4(q_a.rgb * q_a.a, q_a.a);
    vec4 q_pb = vec4(q_b.rgb * q_b.a, q_b.a);
    return fx_straight(mix(q_pa, q_pb, clamp(q_m, 0.0, 1.0)));
}
vec4 tr_clip(vec2 q_uv, float q_m) {
    return tr_mix(tr_from(q_uv), tr_to(q_uv), q_m);
}
int tr_taps() { return gx_taps(quality); }
vec4 tr_done(vec4 q_res, vec2 q_uv, float q_peak, float q_mask) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    q_c *= exp2(peakExposure * q_peak);
    q_c = gx_contrast(q_c, peakContrast * 0.01 * q_peak);
    q_c = gx_sat(q_c, mix(1.0, peakSaturation * 0.01, q_peak));
    q_c *= vec3(1.0 + peakWarmth * 0.002 * q_peak, 1.0,
                1.0 - peakWarmth * 0.002 * q_peak);
    float q_tint = peakTintAmount * 0.01 * q_peak;
    if (q_tint > 0.001) {
        vec3 q_tc = max(peakTintColor.rgb, vec3(0.0));
        float q_tl = max(fx_luma(q_tc), 0.001);
        q_c = mix(q_c, q_c * (q_tc / q_tl) * 0.55, clamp(q_tint, 0.0, 1.0));
    }
    if (peakVignette > 0.1) {
        vec2 q_d = (q_uv - 0.5) * vec2(tr_aspect(), 1.0);
        float q_v = smoothstep(1.0, 0.3, length(q_d) * 1.3);
        q_c *= mix(1.0, q_v, peakVignette * 0.01 * q_peak);
    }
    if (peakGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(q_uv)) + float(seed) * 19.7
                            + floor(aurea.time.y) * 0.61) - 0.5;
        q_c = max(q_c + q_g * peakGrain * 0.005 * q_peak, vec3(0.0));
    }
    vec4 q_out = vec4(q_c, q_a);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_out = vec4(vec3(clamp(q_mask, 0.0, 1.0)), 1.0);
    else if (q_vm == 2) q_out = tr_to(q_uv);
    else if (q_vm == 3) q_out = tr_from(q_uv);
    return fx_out(gx_finish(q_out, tr_from(q_uv), q_uv));
}

vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_style = int(floor(stripeStyle + 0.5));
    int q_dir = int(floor(direction + 0.5));
    vec2 q_axis = q_dir == 0 ? vec2(1.0, 0.0)
                  : q_dir == 1 ? vec2(-1.0, 0.0)
                  : q_dir == 2 ? vec2(0.0, 1.0)
                  : q_dir == 3 ? vec2(0.0, -1.0)
                  : normalize(vec2(1.0, 0.65));
    vec2 q_perp = vec2(-q_axis.y, q_axis.x);
    vec2 q_c = uv - 0.5;
    q_c += q_perp * dot(q_c, q_axis) * tan(skewAngle * 0.0174533) * 0.4;
    float q_across = dot(q_c, q_perp) + 0.5;
    float q_along = dot(q_c, q_axis) + 0.5;
    float q_tile_f = q_across * float(tiles);
    float q_tile = floor(q_tile_f);
    float q_tile_frac = fract(q_tile_f);
    float q_order_v;
    int q_order = int(floor(order + 0.5));
    float q_norm = float(tiles) > 1.0 ? q_tile / (float(tiles) - 1.0) : 0.5;
    if (q_order == 1) q_order_v = abs(q_norm - 0.5) * 2.0;
    else if (q_order == 2) q_order_v = 1.0 - abs(q_norm - 0.5) * 2.0;
    else if (q_order == 3) q_order_v = fx_hash(vec2(q_tile, float(seed)));
    else if (q_order == 4) q_order_v = mod(q_tile, 2.0) * 0.7
                                       + q_norm * 0.3;
    else q_order_v = q_norm;
    float q_stagger = stagger * 0.01;
    float q_local = clamp((q_t - q_order_v * q_stagger * 0.75)
                          / max(1.0 - q_stagger * 0.75, 0.05), 0.0, 1.0);
    float q_alt = (alternateDir > 0.5 || q_style == 3)
                  && mod(q_tile, 2.0) > 0.5 ? 1.0 : 0.0;
    float q_pos = q_alt > 0.5 ? 1.0 - q_along : q_along;
    float q_feather = 0.01 + feather * 0.004 + revealSoft * 0.002;
    float q_m;
    if (q_style == 1) {
        q_m = smoothstep(0.35, 0.65, q_local);
    } else {
        q_m = smoothstep(q_local + q_feather, q_local - q_feather, q_pos);
    }
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    float q_zoom = 1.0 + dollyZoom * 0.01 * q_peak;
    vec2 q_suv = 0.5 + (uv - 0.5) / q_zoom;
    vec4 q_res = tr_clip(q_suv, q_m);
    if (motionBlur > 0.5 && q_peak > 0.01) {
        vec4 q_sum = q_res; float q_w = 1.0;
        for (int q_i = 1; q_i <= 10; ++q_i) {
            float q_f = float(q_i) / 10.0 - 0.5;
            vec2 q_off = fx_uv(q_axis * motionBlur * q_f * q_peak);
            float q_wt = exp(-3.0 * abs(q_f));
            q_sum += tr_clip(q_suv + q_off, q_m) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    float q_front_d = abs(q_pos - q_local);
    if (q_style == 0 || q_style == 3) {
        int q_ci = int(mod(q_tile, 3.0));
        vec3 q_sc = q_ci == 0 ? max(stripeColor1.rgb, vec3(0.0))
                    : q_ci == 1 ? max(stripeColor2.rgb, vec3(0.0))
                    : max(stripeColor3.rgb, vec3(0.0));
        float q_band = exp(-q_front_d * (9.0 - feather * 0.05))
                       * q_peak;
        q_res.rgb = mix(q_res.rgb, q_sc,
                        clamp(q_band * colorAmount * 0.01, 0.0, 1.0));
        q_res.a = max(q_res.a, clamp(q_band * colorAmount * 0.01,
                                     0.0, 1.0));
    }
    if (q_style == 1) {
        float q_flip = sin(q_local * 3.14159265);
        float q_shade = 1.0 - flipShading * 0.01 * q_flip
                        * (0.35 + 0.65 * abs(q_tile_frac - 0.5) * 2.0);
        q_res.rgb *= max(q_shade, 0.05);
        q_res.rgb *= 1.0 + lightIntensity * 0.01 * q_flip
                     * smoothstep(0.5, 0.0, q_tile_frac) * 0.5;
        q_res.rgb *= 1.0 - shadowAmount * 0.01 * q_flip
                     * smoothstep(0.5, 1.0, q_tile_frac) * 0.7;
    }
    float q_gap = smoothstep(0.0, gapWidth * 0.01 + 0.001,
                             min(q_tile_frac, 1.0 - q_tile_frac));
    q_res.rgb *= mix(1.0, q_gap, q_peak * 0.85);
    if (borderWidth > 0.05) {
        float q_b = smoothstep(borderWidth / max(aurea.region.w, 1.0) * 2.0,
                               0.0, q_front_d) * q_peak;
        q_res.rgb = mix(q_res.rgb, max(borderColor.rgb, vec3(0.0)),
                        clamp(q_b, 0.0, 1.0));
        q_res.a = max(q_res.a, q_b);
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
