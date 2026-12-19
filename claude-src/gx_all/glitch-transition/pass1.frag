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

float gt_hash(vec2 q_c, float q_salt) {
    return fx_hash(q_c + float(seed) * 7.13 + q_salt * 31.7);
}
vec4 gt_clip(vec2 q_uv, float q_m) { return tr_clip(q_uv, q_m); }
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    if (freezeSteps > 0) {
        float q_n = float(freezeSteps);
        q_t = floor(q_t * q_n + 0.5) / q_n;
    }
    float q_peak = tr_peak(q_t);
    int q_style = int(floor(transStyle + 0.5));
    float q_w_comp = (q_style == 0 || q_style == 1 || q_style == 5) ? 1.0 : 0.35;
    float q_w_block = (q_style == 0 || q_style == 2 || q_style == 5) ? 1.0 : 0.4;
    float q_w_rgb = (q_style == 0 || q_style == 3) ? 1.0 : 0.45;
    float q_w_slice = (q_style == 0 || q_style == 4) ? 1.0 : 0.4;
    float q_w_chroma = (q_style == 0 || q_style == 6) ? 1.0 : 0.3;
    float q_w_sort = q_style == 7 ? 1.0 : 0.0;
    float q_frame = floor(aurea.time.y * 0.5) + floor(q_t * 24.0);
    vec2 q_px = fx_px(uv);
    float q_gs = glitchSize * 0.01;
    vec2 q_cell = floor(q_px / max(vec2(blockWidth, blockHeight) * q_gs,
                                   vec2(2.0)));
    float q_cell_h = gt_hash(q_cell, q_frame);
    float q_switch = smoothstep(q_t - blockSwitch * 0.005,
                                q_t + blockSwitch * 0.005,
                                1.0 - q_cell_h * 0.9);
    float q_m = tr_diss(q_t);
    q_m = mix(q_m, q_switch, q_w_block * 0.75 * q_peak + q_w_block * 0.25);
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    vec2 q_off = vec2(0.0);
    float q_small = step(1.0 - smallGlitches * 0.01 * q_peak,
                         gt_hash(q_cell, q_frame + 3.0));
    q_off += (vec2(gt_hash(q_cell, 5.0), gt_hash(q_cell, 6.0)) - 0.5)
             * displacement * q_w_block * q_peak * (0.3 + q_small);
    float q_row = floor(uv.y * float(sliceCount));
    float q_wide = step(1.0 - wideGlitches * 0.01 * q_peak,
                        gt_hash(vec2(q_row, 1.0), q_frame + 7.0));
    q_off.x += (gt_hash(vec2(q_row, 2.0), q_frame) - 0.5)
               * sliceAmount * q_w_slice * q_peak * (0.25 + q_wide);
    float q_tear = smoothstep(0.92, 1.0,
                     fx_noise(vec2(uv.y * 60.0, q_frame * 0.37)));
    q_off.x += q_tear * tearAmount * 1.6 * q_peak * q_w_slice;
    if (q_w_sort > 0.5) {
        float q_l = fx_luma(tr_clip(uv, q_m).rgb);
        q_off.y += (q_l - 0.5) * 120.0 * q_peak;
        q_off.x += sin(uv.y * 90.0 + q_frame) * 18.0 * q_peak;
    }
    vec2 q_uv = uv + fx_uv(q_off);
    float q_pix = pixelate * q_peak * q_w_comp
                  * (0.4 + compressionMax * 0.01);
    if (q_pix > 0.6) {
        vec2 q_grid = max(aurea.region.zw / q_pix, vec2(1.0));
        q_uv = (floor(q_uv * q_grid) + 0.5) / q_grid;
    }
    float q_split = rgbSplitMax * q_peak * q_w_rgb;
    vec2 q_soff = fx_uv(vec2(q_split, q_split * 0.18));
    vec4 q_res = gt_clip(q_uv, q_m);
    if (q_split > 0.1) {
        q_res.r = gt_clip(q_uv + q_soff, q_m).r;
        q_res.b = gt_clip(q_uv - q_soff, q_m).b;
    }
    float q_comp = compressionMax * 0.01 * q_peak * q_w_comp;
    vec3 q_col = q_res.rgb;
    if (compressionLast < 0.5) {
        float q_levels = mix(64.0, 5.0, q_comp);
        q_col = floor(q_col * q_levels + 0.5) / q_levels;
        q_col = gx_sat(q_col, 1.0 - q_comp * 0.55);
    }
    float q_chroma_on = step(1.0 - 0.45 * q_peak * q_w_chroma,
                             gt_hash(q_cell, q_frame + 11.0));
    if (q_chroma_on > 0.5 && q_peak > 0.02) {
        vec3 q_gc = fx_hsv2rgb(vec3(gt_hash(q_cell, 13.0), 0.85, 0.9));
        q_gc = gx_sat(q_gc, colorSaturation * 0.01);
        q_gc = gx_hue(q_gc, hueShiftGlitch);
        vec3 q_blended = fx_blend(q_col, q_gc, gx_blend_mode(colorMode));
        q_col = mix(q_col, q_blended,
                    clamp(0.55 * q_peak * q_w_chroma, 0.0, 1.0));
    }
    if (compressionLast > 0.5) {
        float q_levels = mix(64.0, 5.0, q_comp);
        q_col = floor(q_col * q_levels + 0.5) / q_levels;
        q_col = gx_sat(q_col, 1.0 - q_comp * 0.55);
    }
    if (noiseAmount > 0.1) {
        float q_n = fx_hash(floor(q_px * 0.5) + q_frame * 13.1) - 0.5;
        q_col = max(q_col + q_n * noiseAmount * 0.006 * q_peak, vec3(0.0));
    }
    if (scanlineAmount > 0.1) {
        float q_sl = 0.5 + 0.5 * sin(q_px.y * 3.14159265);
        q_col *= 1.0 - scanlineAmount * 0.01 * q_peak * q_sl * 0.6;
    }
    q_res.rgb = gx_sat(q_col, mix(1.0, colorSaturation * 0.01,
                                  q_peak * 0.4));
    return tr_done(q_res, uv, q_peak, q_m);
}
