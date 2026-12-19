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

float poly_shape(vec2 q_p, float q_sides, float q_rot) {
    float q_a = atan(q_p.y, q_p.x) + q_rot;
    float q_seg = 6.2831853 / q_sides;
    float q_d = cos(mod(q_a, q_seg) - q_seg * 0.5);
    return length(q_p) * q_d;
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    if (inputIsLinear < 0.5) src.rgb = fx_lin(fx_srgb(src.rgb));
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_p = (uv - position) * vec2(q_aspect, 1.0);
    q_p = fx_rot(q_p, angle);
    q_p.x *= 100.0 / max(aspect, 1.0);
    float q_scale = scale / 100.0;
    float q_r = length(q_p) / max(q_scale, 0.01);
    float q_ang = atan(q_p.y, q_p.x);
    float q_soft = mix(0.6, 3.0, softness / 100.0);
    vec3 q_flare = vec3(0.0);
    vec3 q_tint = flareColor.rgb;
    if (extFlareOn > 0.5) q_tint = cx_temp(q_tint, extWarmth / 100.0);
    float q_seed = extFlareOn > 0.5 ? extSeedFlare : 7.0;
    float q_blades = extFlareOn > 0.5 ? float(extIrisBlades) : 6.0;
    if (elHotSpot > 0.5) {
        q_flare += q_tint * exp(-q_r * q_r * 90.0 / q_soft) * 2.2;
        q_flare += q_tint * exp(-q_r * 7.0 / q_soft) * 0.55;
    }
    if (elDisc > 0.5) {
        float q_d = smoothstep(0.34, 0.30, q_r) * (0.35 + 0.65 * smoothstep(0.05, 0.32, q_r));
        q_flare += mix(q_tint, vec3(0.45, 0.65, 1.0), 0.45) * q_d * 0.35;
    }
    if (elRing > 0.5) {
        float q_hw = extFlareOn > 0.5 ? extHaloWidth / 30.0 : 1.0;
        float q_ring = exp(-pow((q_r - 0.42) * 14.0 / (q_soft * q_hw), 2.0));
        q_flare += mix(q_tint, vec3(1.0, 0.6, 0.35), 0.4) * q_ring * 0.5;
    }
    if (elChromaRing > 0.5) {
        float q_ca = extFlareOn > 0.5 ? extChromaAmount / 100.0 : 0.5;
        vec3 q_cr = vec3(exp(-pow((q_r - 0.50) * 16.0, 2.0)),
                         exp(-pow((q_r - 0.53) * 16.0, 2.0)),
                         exp(-pow((q_r - 0.56) * 16.0, 2.0)));
        q_flare += q_cr * q_ca * 0.6;
    }
    if (elChromaBands > 0.5) {
        float q_bands = 0.5 + 0.5 * sin(q_r * 46.0);
        q_flare += fx_hsv2rgb(vec3(fract(q_r * 1.7), 0.75, 1.0)) * q_bands
                   * exp(-q_r * 2.4) * 0.22;
    }
    if (elCircle > 0.5) {
        vec2 q_c = (uv - mix(position, pivot, 0.55)) * vec2(q_aspect, 1.0);
        float q_cr2 = length(q_c) / max(q_scale, 0.01);
        q_flare += vec3(0.5, 0.75, 1.0) * exp(-pow((q_cr2 - 0.16) * 22.0, 2.0)) * 0.4;
    }
    float q_ghosts = extFlareOn > 0.5 ? extGhostCount : 6.0;
    if (elCircles > 0.5 || elPolygons > 0.5) {
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (float(q_i) >= q_ghosts) break;
            float q_f = (float(q_i) + 1.0) / (q_ghosts + 1.0);
            float q_spread = extFlareOn > 0.5 ? extGhostSpread / 100.0 : 1.0;
            vec2 q_c = (uv - mix(position, pivot * 2.0 - position, q_f * q_spread))
                       * vec2(q_aspect, 1.0);
            float q_gs = (extFlareOn > 0.5 ? extGhostSize / 100.0 : 0.6)
                         * (0.10 + 0.16 * fx_hash1(float(q_i) + q_seed));
            float q_d = elPolygons > 0.5
                ? poly_shape(q_c, q_blades, float(q_i) * 0.4)
                : length(q_c);
            float q_g = smoothstep(q_gs, q_gs * 0.72, q_d / max(q_scale, 0.01));
            vec3 q_gc = fx_hsv2rgb(vec3(fract(0.55 + float(q_i) * 0.13 + q_seed * 0.01),
                                        extFlareOn > 0.5 ? extGhostSaturation / 160.0 : 0.4, 1.0));
            q_flare += q_gc * q_g * 0.16 * (1.0 - q_f * 0.45);
        }
    }
    if (elPolygon > 0.5) {
        vec2 q_c = (uv - mix(position, pivot, 1.35)) * vec2(q_aspect, 1.0);
        float q_d = poly_shape(q_c, q_blades,
                               extFlareOn > 0.5 ? radians(extIrisRotation) : 0.0);
        q_flare += mix(q_tint, vec3(0.4, 0.9, 0.6), 0.5)
                   * smoothstep(0.20, 0.16, q_d / max(q_scale, 0.01)) * 0.28;
    }
    if (elEllipse > 0.5) {
        float q_e = length(q_p * vec2(0.55, 1.6)) / max(q_scale, 0.01);
        q_flare += q_tint * exp(-pow((q_e - 0.3) * 10.0, 2.0)) * 0.3;
    }
    if (elCaustic > 0.5) {
        float q_ca2 = pow(abs(sin(q_ang * 3.0 + q_r * 9.0)), 6.0) * exp(-q_r * 3.2);
        q_flare += q_tint * q_ca2 * 0.5;
    }
    if (elStarCaustic > 0.5) {
        float q_sc = pow(abs(cos(q_ang * q_blades * 0.5)), 24.0) * exp(-q_r * 2.2);
        q_flare += q_tint * q_sc * 0.7;
    }
    if (elStar > 0.5 || elSpikes > 0.5 || elRandomSpikes > 0.5) {
        float q_n = elStar > 0.5 ? q_blades : 4.0;
        float q_spike = pow(abs(cos(q_ang * q_n * 0.5)), 60.0);
        if (elRandomSpikes > 0.5) {
            q_spike *= 0.5 + fx_hash(vec2(floor((q_ang + 3.14159) * 4.0), q_seed));
        }
        q_flare += q_tint * q_spike * exp(-q_r * 1.7) * 0.85;
    }
    if (elFanRays > 0.5) {
        float q_fan = pow(0.5 + 0.5 * sin(q_ang * 18.0 + q_seed), 3.0);
        q_flare += q_tint * q_fan * exp(-q_r * 2.6) * 0.35;
    }
    if (elRadialStreaks > 0.5) {
        float q_rs = pow(0.5 + 0.5 * sin(q_ang * 42.0), 8.0);
        q_flare += q_tint * q_rs * exp(-q_r * 3.4) * 0.4;
    }
    if (elSpiralRays > 0.5) {
        float q_sp = pow(0.5 + 0.5 * sin(q_ang * 5.0 + q_r * 22.0), 4.0);
        q_flare += q_tint * q_sp * exp(-q_r * 2.8) * 0.35;
    }
    if (elStripe > 0.5 || elEdgeStreak > 0.5) {
        float q_len = extFlareOn > 0.5 ? extStreakLength / 100.0 : 1.6;
        float q_amt = extFlareOn > 0.5 ? extStreakAmount / 100.0 : 0.5;
        float q_streak = exp(-abs(q_p.y) * 90.0 / q_soft)
                         * exp(-abs(q_p.x) / max(q_len * q_scale, 0.01));
        q_flare += mix(q_tint, vec3(0.55, 0.75, 1.0), 0.45) * q_streak * q_amt * 1.4;
        if (elEdgeStreak > 0.5) {
            float q_edge = exp(-abs(uv.y - position.y) * 60.0)
                           * smoothstep(0.0, 0.25, abs(uv.x - position.x));
            q_flare += vec3(0.6, 0.8, 1.0) * q_edge * 0.3;
        }
    }
    if (extFlareOn > 0.5 && extDirtAmount > 0.01) {
        float q_dirt = fx_fbm(fx_px(uv) / max(extDirtSize, 1.0) + q_seed, 4);
        q_flare *= 1.0 + smoothstep(0.55, 0.9, q_dirt) * extDirtAmount / 100.0 * 1.6
                   * exp(-q_r * 1.5);
    }
    float q_occ = 1.0;
    vec4 q_occ_src = occlusionSource_connected
        ? fx_straight(textureLod(occlusionSource, position, 0.0)) : cx_straight(position);
    float q_occ_v = cx_chan(q_occ_src, occlusionChannel == 4.0 ? 4.0 : occlusionChannel + 0.0);
    if (occlusionChannel < 0.5) q_occ_v = fx_luma(q_occ_src.rgb);
    if (occlusionInvert > 0.5) q_occ_v = 1.0 - q_occ_v;
    q_occ = smoothstep(occlusionThreshold / 100.0 - occlusionSoftness / 200.0,
                       occlusionThreshold / 100.0 + occlusionSoftness / 200.0 + 0.001,
                       q_occ_v);
    q_occ = mix(0.25, 1.0, q_occ);
    float q_flick = 1.0 + (fx_noise(vec2(t * flickerSpeed / 10.0, q_seed)) - 0.5)
                    * flickerAmount / 100.0;
    q_flare *= brightness / 100.0 * q_occ * q_flick;
    vec3 col = blend < 0.5 ? src.rgb + q_flare : fx_blend(src.rgb, q_flare, 3.0);
    float q_a = src.a;
    if (extFlareOn > 0.5) {
        q_a = clamp(src.a + fx_luma(q_flare) * extPreserveAlpha / 100.0 * (1.0 - src.a), 0.0, 1.0);
        col = mix(col, src.rgb, extMixOriginalFlare / 100.0);
    } else {
        q_a = clamp(src.a + fx_luma(q_flare) * (1.0 - src.a), 0.0, 1.0);
    }
    return fx_out(vec4(col, q_a));
}
