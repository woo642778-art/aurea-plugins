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


// ---- Sapphire batch-8 common helpers (own maths) ----
float sx_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 sx_sat(vec3 q_c, float q_amt) {
    return max(mix(vec3(sx_lum(q_c)), q_c, q_amt), vec3(0.0));
}
int sx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 12;
    if (q_i == 1) return 20;
    if (q_i == 2) return 32;
    return 48;
}
vec2 sx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float sx_fbm(vec2 q_p, int q_levels) {
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_levels) break;
        q_v += q_amp * fx_noise(q_p);
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec2(17.3, 9.1);
        q_amp *= 0.5;
    }
    return q_v / max(q_norm, 1e-5);
}
vec4 sx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    if (finSharpen > 0.01) {
        vec2 q_e = fx_uv(vec2(1.5));
        vec3 q_bl = 0.25 * (fx_src(q_uv + vec2(q_e.x, 0.0)).rgb + fx_src(q_uv - vec2(q_e.x, 0.0)).rgb
                          + fx_src(q_uv + vec2(0.0, q_e.y)).rgb + fx_src(q_uv - vec2(0.0, q_e.y)).rgb);
        q_c += (fx_src(q_uv).rgb - q_bl) * (finSharpen / 100.0);
        q_c = max(q_c, vec3(0.0));
    }
    q_c *= finBrightness;
    q_c = max((q_c - 0.18) * finContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, finSaturation);
    if (abs(finHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_c);
        q_hsv.x = fract(q_hsv.x + finHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = pow(q_c, vec3(1.0 / max(finGamma, 0.05)));
    q_c *= vec3(1.0 + finTemp * 0.25, 1.0 - finTint * 0.18, 1.0 - finTemp * 0.25);
    q_c = mix(q_c, vec3(sx_lum(q_c) * 0.85 + 0.08), finFade / 100.0);
    if (finGrain > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(finGrainSize, 0.1));
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_g * (finGrain / 100.0) * 0.35;
    }
    if (finVignette > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(1.0, 1.0 - max(finVigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, finVignette / 100.0);
    }
    vec3 q_blended = fx_blend(max(q_orig.rgb, vec3(0.0)), max(q_c, vec3(0.0)), finBlend);
    float q_a = mix(q_orig.a, q_res.a, finOpacity / 100.0);
    vec3 q_rgb = mix(max(q_orig.rgb, vec3(0.0)), q_blended, finOpacity / 100.0);
    return fx_out(vec4(q_rgb, q_a));
}
float sx_crop_in(vec2 q_uv) {
    return step(cropLeft, q_uv.x) * step(q_uv.x, 1.0 - cropRight)
         * step(cropTop, q_uv.y) * step(q_uv.y, 1.0 - cropBottom);
}

float tr_aspect();
vec2 tr_coord(vec2 q_uv);
vec2 wp_centered(vec2 q_uv, vec2 q_c);
float tr_t();
float tr_env(float q_t);
vec4 tr_adjust(vec4 q_c, float q_bright, float q_sat);
vec4 tr_fg(vec2 q_uv);
vec4 tr_synth(vec2 q_uv);
vec4 tr_bg(vec2 q_uv);
float tr_matte_factor(vec2 q_uv);
float tr_field_mix(float q_field, float q_t, float q_soft);
vec4 tr_mix(vec4 q_fg, vec4 q_bg, float q_m);
float tr_noise_jitter(vec2 q_uv);
vec4 tr_border(vec4 q_res, float q_field, float q_t, vec2 q_uv);
float wp_order(vec2 q_uv, float q_mode, float q_gradAngle, vec2 q_cell, float q_seed);

float zp_seg_dist(vec2 q_p, vec2 q_a, vec2 q_b, out float q_along);
vec2 zp_point(vec2 q_pt);
float zp_bolt_dist(vec2 q_uv, float q_lane, out float q_along);

float wp_field(vec2 q_uv, float q_t) {
    float q_along;
    float q_d = zp_bolt_dist(q_uv, 0.0, q_along);
    float q_radial = clamp(q_d / max(spreadRadius, 0.01), 0.0, 1.0);
    float q_f = mix(q_radial, q_along, clamp(alongMix, 0.0, 1.0));
    q_f = clamp(q_f * 0.85 + q_radial * 0.3, 0.0, 1.0);
    return false ? 1.0 - q_f : q_f;
}
vec2 wp_fg_uv(vec2 q_uv, float q_t, float q_field, float q_m) { return q_uv; }
vec2 wp_bg_uv(vec2 q_uv, float q_t, float q_field, float q_m) { return q_uv; }
vec4 wp_post(vec4 q_res, vec2 q_uv, float q_t, float q_field, float q_m) {
    float q_env = tr_env(q_t);
    float q_along;
    float q_d = zp_bolt_dist(q_uv, 0.0, q_along);
    float q_core = exp(-q_d / max(boltWidth * 0.012, 0.0015));
    float q_halo = exp(-q_d / max(boltWidth * 0.09, 0.01));
    vec3 q_bolt = max(zapColor.rgb, vec3(0.0)) * q_halo * zapGlow
                + vec3(1.0) * q_core * zapBright;
    int q_n = int(floor(bolts + 0.5));
    for (int q_i = 1; q_i < 6; ++q_i) {
        if (q_i >= q_n) break;
        float q_lane = (float(q_i) - float(q_n) * 0.5) * branchiness;
        float q_al2;
        float q_bd = zp_bolt_dist(q_uv, q_lane, q_al2);
        q_bolt += max(zapColor.rgb, vec3(0.0))
                * exp(-q_bd / max(boltWidth * 0.05, 0.005)) * zapGlow * 0.55
                * smoothstep(1.0, 0.55, q_al2);
    }
    float q_flash = flashAmt * exp(-abs(q_t - 0.5) * 7.0);
    q_res.rgb += q_bolt * q_env + vec3(q_flash * 0.35);
    q_res.a = max(q_res.a, clamp((q_core + q_halo * 0.4) * q_env, 0.0, 1.0));
    return q_res;
}

float zp_seg_dist(vec2 q_p, vec2 q_a, vec2 q_b, out float q_along) {
    vec2 q_ab = q_b - q_a;
    q_along = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-5), 0.0, 1.0);
    return length(q_p - (q_a + q_ab * q_along));
}
vec2 zp_point(vec2 q_pt) {
    return vec2((q_pt.x - 0.5) * tr_aspect(), q_pt.y - 0.5);
}
float zp_bolt_dist(vec2 q_uv, float q_lane, out float q_along) {
    vec2 q_p = tr_coord(q_uv);
    vec2 q_a = zp_point(startPoint);
    vec2 q_b = zp_point(endPoint);
    vec2 q_ab = q_b - q_a;
    vec2 q_perp = normalize(vec2(-q_ab.y, q_ab.x) + vec2(0.0001));
    float q_frame = jitterFrames > 0.5
        ? floor(aurea.time.y / max(jitterFrames, 1.0)) : 0.0;
    // Jagged bolt: displace the segment sideways by layered noise along it.
    float q_best = 8.0;
    q_along = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t0 = float(q_i) / 24.0;
        float q_t1 = float(q_i + 1) / 24.0;
        float q_n0 = fx_noise(vec2(q_t0 * wrinkleFreq + randSeed * 9.1 + q_lane * 23.7,
                                   q_frame * 0.61 + q_lane * 7.3)) - 0.5;
        float q_n1 = fx_noise(vec2(q_t1 * wrinkleFreq + randSeed * 9.1 + q_lane * 23.7,
                                   q_frame * 0.61 + q_lane * 7.3)) - 0.5;
        float q_env0 = sin(AUREA_PI * q_t0);
        float q_env1 = sin(AUREA_PI * q_t1);
        vec2 q_s0 = q_a + q_ab * q_t0 + q_perp * (q_n0 * wrinkleAmp * q_env0
                                                  + q_lane * branchSpread);
        vec2 q_s1 = q_a + q_ab * q_t1 + q_perp * (q_n1 * wrinkleAmp * q_env1
                                                  + q_lane * branchSpread);
        float q_al;
        float q_d = zp_seg_dist(q_p, q_s0, q_s1, q_al);
        if (q_d < q_best) { q_best = q_d; q_along = mix(q_t0, q_t1, q_al); }
    }
    return q_best;
}

// ---- transition framework: field 0..1, mix fg -> bg as t passes it ----
float tr_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 tr_coord(vec2 q_uv) { return vec2((q_uv.x - 0.5) * tr_aspect(), q_uv.y - 0.5); }
vec2 wp_centered(vec2 q_uv, vec2 q_c) {
    return vec2((q_uv.x - q_c.x) * tr_aspect(), q_uv.y - q_c.y);
}
float tr_t() {
    float q_p = percent / 100.0;
    if (autoTrans > 0.5)
        q_p = clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0);
    if (transDir > 0.5) q_p = 1.0 - q_p;
    float q_e = q_p * q_p * (3.0 - 2.0 * q_p);
    float q_w = clamp(mix(slowIn, slowOut, q_p), 0.0, 1.0);
    return clamp(mix(q_p, q_e, q_w), 0.0, 1.0);
}
float tr_env(float q_t) { return sin(AUREA_PI * clamp(q_t, 0.0, 1.0)); }
vec4 tr_adjust(vec4 q_c, float q_bright, float q_sat) {
    q_c.rgb = sx_sat(max(q_c.rgb, vec3(0.0)) * q_bright, q_sat);
    return q_c;
}
vec4 tr_fg(vec2 q_uv) {
    vec4 q_c = fx_src(sx_edge_uv(q_uv, edgeMode));
    vec4 q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    return tr_adjust(q_s, fgBrightness, fgSaturation);
}
vec4 tr_synth(vec2 q_uv) {
    // No Background layer: synthesise a visibly different "other clip" from
    // the source (hue-rotated, zoomed, optionally flipped/inverted).
    vec2 q_u = q_uv;
    if (synthFlip > 0.5) q_u.x = 1.0 - q_u.x;
    q_u = (q_u - 0.5) / max(synthZoom, 0.05) + 0.5;
    vec4 q_c = fx_src(sx_edge_uv(q_u, edgeMode));
    vec4 q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    vec3 q_hsv = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + synthHue / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * 1.3, 0.0, 1.0);
    q_s.rgb = fx_hsv2rgb(q_hsv);
    q_s.rgb = mix(q_s.rgb, vec3(1.0) - clamp(q_s.rgb, vec3(0.0), vec3(1.0)), synthInvert);
    return q_s;
}
vec4 tr_bg(vec2 q_uv) {
    vec2 q_u = q_uv - 0.5 - bgOffset;
    q_u = fx_rot(q_u, -bgRotate) / max(bgScale, 0.01) + 0.5;
    vec4 q_s;
    if (bgLayer_connected) {
        vec4 q_c = textureLod(bgLayer, sx_edge_uv(q_u, edgeMode), 0.0);
        q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    } else {
        q_s = tr_synth(q_u);
    }
    return tr_adjust(q_s, bgBrightness, bgSaturation);
}
float tr_matte_factor(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(matteLayer, q_uv, 0.0));
    float q_v = clamp(sx_lum(q_m.rgb) * q_m.a, 0.0, 1.0);
    if (matteInvert > 0.5) q_v = 1.0 - q_v;
    return mix(1.0, q_v, matteAmount);
}
float tr_field_mix(float q_field, float q_t, float q_soft) {
    float q_s = max(q_soft, 0.0015);
    return smoothstep(q_field - q_s, q_field + q_s, q_t * (1.0 + 2.0 * q_s) - q_s);
}
vec4 tr_mix(vec4 q_fg, vec4 q_bg, float q_m) {
    vec3 q_pm = mix(q_fg.rgb * q_fg.a, q_bg.rgb * q_bg.a, q_m);
    float q_a = mix(q_fg.a, q_bg.a, q_m);
    return vec4(q_pm / max(q_a, 1e-5), q_a);
}
float tr_noise_jitter(vec2 q_uv) {
    float q_n = fx_noise(vec2(q_uv.x * tr_aspect(), q_uv.y) * noiseFreq
                         + vec2(aurea.time.x * noiseSpeed, 5.9));
    return (q_n - 0.5) * noiseAmp * 0.004;
}
vec4 tr_border(vec4 q_res, float q_field, float q_t, vec2 q_uv) {
    float q_d = q_t - (q_field + borderShift * 0.05);
    float q_bw = borderW * 0.04;
    float q_soft = max(borderSoft * 0.02, 0.0015);
    float q_band = (1.0 - smoothstep(q_bw, q_bw + q_soft, abs(q_d)))
                 * clamp(q_bw * 60.0, 0.0, 1.0) * tr_env(q_t);
    int q_levels = 1 + int(floor(quality + 0.5));
    float q_n = sx_fbm(vec2(q_uv.x * tr_aspect(), q_uv.y) * noiseFreq
                       + vec2(aurea.time.x * noiseSpeed, 3.7), q_levels);
    float q_nmod = mix(1.0, clamp(q_n * 2.0, 0.0, 2.0), clamp(noiseAmp * 0.35, 0.0, 1.0));
    float q_ba = clamp(q_band * borderOpacity * q_nmod, 0.0, 1.0);
    q_res.rgb = mix(q_res.rgb, max(borderColor.rgb, vec3(0.0)), q_ba);
    q_res.a = max(q_res.a, q_ba);
    vec3 q_gw = max(glowWidth, 0.001) * 0.08
              * vec3(max(widthR, 0.01), max(widthG, 0.01), max(widthB, 0.01));
    vec3 q_glow = exp(-vec3(abs(q_d)) / q_gw) * borderGlow * q_nmod * tr_env(q_t);
    q_res.rgb += max(glowColor.rgb, vec3(0.0)) * q_glow * 0.35;
    q_res.a = max(q_res.a, clamp(max(q_glow.r, max(q_glow.g, q_glow.b)) * 0.5, 0.0, 1.0)
                          * step(0.001, borderGlow));
    return q_res;
}
float wp_order(vec2 q_uv, float q_mode, float q_gradAngle, vec2 q_cell, float q_seed) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_hash(q_cell + q_seed * 17.31);
    if (q_m == 2) return clamp(length(tr_coord(q_uv)) * 1.35, 0.0, 1.0);
    if (q_m == 3) return clamp(0.5 + dot(tr_coord(q_uv), fx_dir(q_gradAngle)) * 0.9, 0.0, 1.0);
    return clamp(0.5 + dot(tr_coord(q_uv), fx_dir(q_gradAngle)) * 0.9, 0.0, 1.0);
}
vec4 sx_core_main(vec2 uv) {
    if (sx_crop_in(uv) < 0.5) return fx_src(uv);
    float q_t = tr_t();
    float q_field = clamp(wp_field(uv, q_t) + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = clamp(q_field + (1.0 - tr_matte_factor(uv)) * 0.6, 0.0, 1.0);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.03 + 0.004);
    vec4 q_fg = tr_fg(wp_fg_uv(uv, q_t, q_field, q_m));
    vec4 q_bg = tr_bg(wp_bg_uv(uv, q_t, q_field, q_m));
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = wp_post(q_res, uv, q_t, q_field, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(clamp(q_field, 0.0, 1.0)), 1.0);
    else if (q_v == 2) q_res = q_fg;
    else if (q_v == 3) q_res = q_bg;
    else if (q_v == 4) q_res = vec4(vec3(q_m), 1.0);
    if (opacityMode < 0.5) q_res.a = 1.0;
    return sx_finish(q_res, fx_straight(fx_src(uv)), uv);
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 sx_v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
    float q_l0 = v3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
    q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
    q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
    if (v3SoftClip > 0.001) {
        float q_k = 1.0 - v3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    // detail from source high-pass
    if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
        float q_c0 = v3_lum(q_src);
        float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
        q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
    }
    // glow / halation (screen-space, thresholded result, radial falloff approx
    // via 8-tap ring at radius)
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - v3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
    }
    // grain / flicker / pulse / vignette
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
    }
    if (v3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
    }
    if (v3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * v3Pulse/200.0;
    }
    if (v3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
        q_c *= mix(1.0, q_v, v3VigAmt/100.0);
    }
    // alpha tools
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
        q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na + (1.0-q_na)*0.0 + q_a*0.0 + min(q_a,q_na)) : max(q_a, q_na);
        q_a = clamp(q_a, 0.0, 1.0);
    }
    if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
    // matte gating (mix result toward source outside matte)
    float q_mixk = v3Mix / 100.0;
    if (v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MochaOpacity, 0.0, 1.0);
    }
    // blend with source + opacity
    vec3 q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * v3Opacity/100.0;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}

vec4 aurea_main(vec2 uv){ return sx_v3_post(sx_core_main(uv), uv); }
