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


float sm_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0; if (q_i == 2) return 3.0; if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0; if (q_i == 5) return 8.0; if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sm_sat(vec3 q_c, float q_a) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_a), vec3(0.0));
}
vec4 sm_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_pulse = 1.0 + pulseAmount * 0.01 * 0.25 *
        sin(aurea.time.x * 6.2831853 * 0.5);
    q_c *= gradeBrightness * 0.01 * q_pulse;
    q_c = max((q_c - 0.18) * (gradeContrast * 0.01) + 0.18, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = sm_sat(q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_h = fx_rgb2hsv(q_c);
        q_h.x = fract(q_h.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_h);
    }
    q_c.r *= 1.0 + gradeTemperature * 0.002;
    q_c.b *= 1.0 - gradeTemperature * 0.002;
    q_c.g *= 1.0 - gradeTint * 0.0015;
    q_c.r *= 1.0 + gradeTint * 0.0008;
    q_c.b *= 1.0 + gradeTint * 0.0008;
    float q_gl = smoothstep(glowThreshold * 0.01, 1.0, fx_luma(q_c));
    q_c += q_c * q_gl * highlightGlow * 0.01;
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + floor(aurea.time.x * 24.0) * 17.31) - 0.5;
        q_c += vec3(q_g) * grainAmount * 0.004;
    }
    float q_vd = length((q_uv - vec2(0.5)) * vec2(1.15, 1.0));
    float q_v = 1.0 - vignetteAmount * 0.01 *
        smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.01 + 0.45, q_vd);
    q_c *= q_v;
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_res.a, 0.0, 1.0));
    float q_mix = masterMix * 0.01;
    vec3 q_bl = fx_blend(max(q_orig.rgb, vec3(0.0)), q_out.rgb,
                         sm_blend_mode(masterBlendMode));
    q_out.rgb = mix(q_orig.rgb, mix(q_out.rgb, q_bl, step(0.5, masterBlendMode)
                        * q_orig.a), q_mix);
    q_out.a = mix(q_orig.a, q_out.a, q_mix);
    return fx_out(q_out);
}
float sm_chan(vec4 q_c, float q_mode) {
    int q_i = int(floor(q_mode + 0.5));
    if (q_i == 1) return q_c.r; if (q_i == 2) return q_c.g;
    if (q_i == 3) return q_c.b; if (q_i == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}

float dc_depth_raw(vec2 q_uv) {
    float q_d;
    if (depthLayer_connected) {
        q_d = sm_chan(fx_straight(textureLod(depthLayer, q_uv, 0.0)),
                      depthChannel);
    } else {
        q_d = 1.0 - fx_luma(fx_straight(fx_src(q_uv)).rgb);
    }
    if (invertDepth > 0.5) q_d = 1.0 - q_d;
    float q_lo = min(depthNear, depthFar) * 0.01;
    float q_hi = max(depthNear, depthFar) * 0.01;
    q_d = clamp((q_d - q_lo) / max(q_hi - q_lo, 0.01), 0.0, 1.0);
    return pow(q_d, depthGamma);
}
float dc_depth(vec2 q_uv) {
    if (depthBlur < 0.5) return dc_depth_raw(q_uv);
    float q_sum = dc_depth_raw(q_uv) * 2.0;
    float q_w = 2.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_ang = float(q_i) * 0.7853982;
        vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * depthBlur);
        q_sum += dc_depth_raw(q_uv + q_off);
        q_w += 1.0;
    }
    return q_sum / q_w;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_cam = (cameraShift - vec2(0.5)) * 2.0;
    vec2 q_view_uv = vec2(0.5) + fx_rot(uv - vec2(0.5), cameraRoll) /
                     max(cameraZoom * 0.01, 0.05);
    float q_depth0 = dc_depth(q_view_uv);
    vec2 q_para = q_cam * parallaxAmount * 0.01 * 0.09 *
                  (q_depth0 - 0.45);
    vec2 q_src_uv = q_view_uv + q_para;
    float q_depth = dc_depth(q_src_uv);
    vec4 q_src = fx_straight(fx_src(q_src_uv));
    float q_coc = clamp(abs(q_depth - focusDepth * 0.01) -
                        focusRange * 0.01 * 0.5, 0.0, 1.0);
    float q_blur_px = q_coc * dofAmount * 0.01 * 34.0 *
        (q_depth < focusDepth * 0.01 ? nearBlurScale : farBlurScale) * 0.01;
    if (q_blur_px > 0.6) {
        vec4 q_blurred = fx_blur_src(q_src_uv, q_blur_px, 32);
        q_src = fx_straight(q_blurred);
    }
    float q_plane = compositeDepth * 0.01;
    float q_occ_soft = max(occlusionSoftness * 0.01 * 0.35, 0.004);
    float q_behind = smoothstep(q_plane - q_occ_soft,
                                q_plane + q_occ_soft, q_depth);
    vec2 q_bg_uv = q_view_uv + q_cam * bgParallax * 0.01 * 0.05;
    vec3 q_bg;
    float q_bg_a = 1.0;
    if (bgLayer_connected) {
        vec4 q_b = fx_straight(textureLod(bgLayer, q_bg_uv, 0.0));
        q_bg = q_b.rgb; q_bg_a = q_b.a;
    } else {
        q_bg = mix(bgColorTop.rgb, bgColorBottom.rgb,
                   pow(clamp(uv.y, 0.0, 1.0), 1.25));
    }
    if (shadowAmount > 0.5) {
        vec2 q_sh_uv = q_src_uv - (shadowOffset - vec2(0.5)) * 0.22;
        float q_sh_a = fx_blur_src(q_sh_uv, max(shadowSoftness, 0.5), 24).a;
        float q_sh_d = dc_depth(q_sh_uv);
        float q_sh = q_sh_a * shadowAmount * 0.01 *
                     smoothstep(0.02, 0.4, q_depth - q_sh_d + 0.18);
        q_bg *= 1.0 - clamp(q_sh, 0.0, 0.85);
    }
    vec3 q_fg_col = q_src.rgb;
    float q_fg_a = q_src.a;
    if (fgLayer_connected) {
        vec2 q_fg_uv = q_view_uv - q_cam * parallaxAmount * 0.01 * 0.045;
        vec4 q_fg = fx_straight(textureLod(fgLayer, q_fg_uv, 0.0));
        float q_fg_w = q_fg.a * q_behind;
        float q_feather = clamp(edgeFeather / 18.0, 0.0, 0.7);
        if (q_feather > 0.02) {
            float q_blur_a = fx_blur_tex(fgLayer, q_fg_uv,
                max(edgeFeather, 0.5), 24).a;
            q_fg_w = mix(q_fg_w, q_blur_a * q_behind, q_feather);
        }
        int q_bm = int(floor(blendMode + 0.5));
        float q_fx_mode = 0.0;
        if (q_bm == 1) q_fx_mode = 1.0;
        else if (q_bm == 2) q_fx_mode = 3.0;
        else if (q_bm == 3) q_fx_mode = 2.0;
        else if (q_bm == 4) q_fx_mode = 4.0;
        vec3 q_blended = fx_blend(q_fg_col, q_fg.rgb, q_fx_mode);
        q_fg_col = mix(q_fg_col, q_blended, clamp(q_fg_w, 0.0, 1.0));
        q_fg_a = max(q_fg_a, q_fg_w);
    }
    if (lightAmount > 0.5) {
        vec2 q_ld = fx_dir(lightAngle);
        float q_e = 3.0;
        float q_gx = dc_depth(q_src_uv + fx_uv(vec2(q_e, 0.0))) -
                     dc_depth(q_src_uv - fx_uv(vec2(q_e, 0.0)));
        float q_gy = dc_depth(q_src_uv + fx_uv(vec2(0.0, q_e))) -
                     dc_depth(q_src_uv - fx_uv(vec2(0.0, q_e)));
        float q_shade = clamp(1.0 - (q_gx * q_ld.x + q_gy * q_ld.y) *
                              lightAmount * 0.01 * 2.6, 0.25, 1.9);
        q_fg_col *= q_shade;
    }
    float q_fog = fogAmount * 0.01 * smoothstep(fogStart * 0.01,
        max(fogEnd * 0.01, fogStart * 0.01 + 0.01), q_depth);
    q_fg_col = mix(q_fg_col, fogColor.rgb, clamp(q_fog, 0.0, 0.94));
    vec3 q_comp = q_fg_col * q_fg_a + q_bg * q_bg_a * (1.0 - q_fg_a);
    float q_out_a = q_fg_a + q_bg_a * (1.0 - q_fg_a);
    vec4 q_res = vec4(q_comp / max(q_out_a, 1e-4), q_out_a);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_res = vec4(vec3(1.0 - q_depth), 1.0);
    else if (q_vm == 2) q_res = vec4(vec3(q_behind), 1.0);
    else if (q_vm == 3) q_res = vec4(q_fg_col, q_fg_a);
    return sm_finish(q_res, q_orig, uv);
}
