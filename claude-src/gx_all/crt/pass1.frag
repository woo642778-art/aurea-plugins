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

vec2 crt_curve(vec2 q_uv) {
    vec2 q_c = q_uv * 2.0 - 1.0;
    float q_k = curvature * 0.01;
    q_c *= 1.0 + q_k * 0.16 * vec2(q_c.y * q_c.y, q_c.x * q_c.x);
    return q_c * 0.5 + 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_uv = uv;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    float q_target = q_asp;
    int q_am = int(floor(aspectMode + 0.5));
    if (q_am == 1) q_target = 4.0 / 3.0;
    if (q_am == 2) q_target = 5.0 / 4.0;
    if (q_am == 3) q_target = 16.0 / 9.0;
    vec2 q_fit = vec2(min(1.0, q_target / q_asp), min(1.0, q_asp / q_target));
    vec2 q_local = (uv - 0.5) / max(q_fit, vec2(0.01)) + 0.5;
    float q_in = step(0.0, q_local.x) * step(q_local.x, 1.0)
               * step(0.0, q_local.y) * step(q_local.y, 1.0);
    q_uv = crt_curve(q_local);
    q_uv = (q_uv - 0.5) / max(overscan * 0.01, 0.1) + 0.5;
    float q_t = aurea.time.x;
    float q_row = floor(fx_px(q_uv).y);
    float q_jit = (fx_hash(vec2(q_row, floor(q_t * 24.0) + seedVal)) - 0.5)
                * interference * 0.0006;
    float q_band = exp(-pow((fract(q_uv.y - q_t * rollSpeed * 0.12) - 0.5)
                     / max(interfThick * 0.004, 0.01), 2.0));
    q_uv.x += q_jit * (0.3 + q_band);
    float q_hres = max(hResolution * 0.01, 0.03);
    vec2 q_suv = q_uv;
    q_suv.x = (floor(q_uv.x * aurea.region.z * q_hres) + 0.5)
            / max(aurea.region.z * q_hres, 1.0);
    float q_bleed = chromaBleed;
    vec4 q_c = fx_straight(fx_src(q_suv));
    vec4 q_cl = fx_straight(fx_src(q_suv + fx_uv(vec2(-q_bleed + convergenceR, 0.0))));
    vec4 q_cr = fx_straight(fx_src(q_suv + fx_uv(vec2(q_bleed + convergenceB, 0.0))));
    vec3 q_rgb = vec3(mix(q_c.r, q_cl.r, 0.65), q_c.g, mix(q_c.b, q_cr.b, 0.65));
    float q_alpha = max(q_c.a, max(q_cl.a, q_cr.a) * 0.7);
    vec2 q_px = fx_px(q_local);
    float q_lum = fx_luma(q_rgb);
    float q_beam = mix(0.35, 1.0, beamWidth * 0.01) + q_lum * 0.45;
    float q_pitch = max(scanSpacing + scanScale * 0.35, 0.5);
    float q_feather = clamp(1.2 - scanFeather * 0.01, 0.15, 1.2);
    int q_sm = int(floor(scanMode + 0.5));
    float q_line = 1.0;
    if (q_sm == 0 || q_sm == 3 || q_sm == 4) {
        float q_ph = fract(q_px.y / q_pitch);
        q_line = smoothstep(0.0, q_beam * q_feather, q_ph)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph);
    }
    if (q_sm == 1) {
        float q_ph = fract(q_px.x / q_pitch);
        q_line = smoothstep(0.0, q_beam * q_feather, q_ph)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph);
    }
    if (q_sm == 2) {
        vec2 q_ph = fract(q_px / q_pitch);
        q_line = smoothstep(vec2(0.0), vec2(q_beam * q_feather), q_ph).x
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph.x)
               * smoothstep(0.0, q_beam * q_feather, q_ph.y)
               * smoothstep(1.0, 1.0 - q_beam * q_feather, q_ph.y);
    }
    q_rgb *= mix(1.0, 0.25 + 0.75 * q_line, scanAmount * 0.01);
    int q_mt = int(floor(maskType + 0.5));
    if (q_mt != 3) {
        float q_mp = max(maskPitch, 1.0);
        float q_col = floor(q_px.x / q_mp);
        if (q_mt == 1) q_col += mod(floor(q_px.y / (q_mp * 1.5)), 2.0);
        if (q_mt == 2) q_col += mod(floor(q_px.y / (q_mp * 2.2)), 2.0) * 0.5;
        float q_sel = mod(q_col, 3.0);
        vec3 q_mask = vec3(step(q_sel, 0.5), step(0.5, q_sel) * step(q_sel, 1.5),
                           step(1.5, q_sel));
        float q_sharp = mix(0.35, 1.0, maskSharpness * 0.01);
        q_mask = mix(vec3(1.0), q_mask * 1.9, q_sharp);
        q_rgb *= mix(vec3(1.0), q_mask, maskStrength * 0.01)
               * maskBrightness * 0.01;
    }
    if (phosphorGlow > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_src(q_suv, glowSize, 28));
        q_rgb += q_glow.rgb * phosphorGlow * 0.006 * (0.4 + q_lum);
    }
    float q_roll = exp(-pow((fract(q_local.y - q_t * rollSpeed * 0.1) - 0.5) * 6.0, 2.0));
    q_rgb += rollColor.rgb * q_roll * rollBar * 0.004;
    q_rgb *= 1.0 + (fx_hash(vec2(floor(q_t * flickerRate) + seedVal, 3.7)) - 0.5)
           * flickerAmt * 0.006;
    float q_noise = fx_hash(floor(q_px) + floor(q_t * 30.0) * 7.13 + seedVal) - 0.5;
    q_rgb = max(q_rgb + q_noise * staticNoise * 0.004, vec3(0.0));
    q_rgb *= brightness * 0.01;
    q_rgb = gx_contrast(q_rgb, contrastAmt * 0.01);
    q_rgb = gx_sat(q_rgb, saturationAmt * 0.01);
    q_rgb *= vec3(1.0 + temperature * 0.0016, 1.0, 1.0 - temperature * 0.0016);
    vec2 q_d = (q_local - 0.5) * vec2(q_asp, 1.0);
    q_rgb *= mix(1.0, smoothstep(1.05, 0.35, length(q_d) * 1.25), vignetteAmt * 0.01);
    float q_refl = exp(-length((q_local - reflectionPos) * vec2(q_asp, 1.6)) * 3.2);
    q_rgb += vec3(0.9, 0.95, 1.0) * q_refl * reflection * 0.003;
    vec2 q_corner = abs(q_local - 0.5) - vec2(0.5 - cornerRadius * 0.01);
    float q_round = smoothstep(0.012, -0.012,
        length(max(q_corner, vec2(0.0))) + min(max(q_corner.x, q_corner.y), 0.0)
        - cornerRadius * 0.01);
    float q_screen = q_in * q_round;
    vec3 q_bezel = bezelColor.rgb;
    vec3 q_final = mix(q_bezel, q_rgb, q_screen);
    float q_a = mix(bezelOpacity * 0.01, max(q_alpha, 0.98), q_screen);
    if (unmult > 0.5) q_a = q_alpha * q_screen;
    vec4 q_res = vec4(q_final, clamp(q_a, 0.0, 1.0));
    q_res = mix(q_orig, q_res, amount * 0.01);
    return fx_out(gx_finish(q_res, q_orig, uv));
}
