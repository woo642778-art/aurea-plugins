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

float cx_time() { return aurea.time.x; }
int cx_taps() { return 48; }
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
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}


vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.32) * vec3(1.05, 1.0, 0.92), s.a);
}

// ---- v3 original wipe groups: Pattern / Influence / Texture / Borders /
// Post Process / Composite / Animation Tuning (own maths) ----
float w3_ease(float q_p) {
    float q_exp = clamp(1.0 + (easeOut - easeIn) * 0.01, 0.3, 3.0);
    return pow(clamp(q_p, 0.0, 1.0), q_exp);
}
float w3_pattern(float q_coord) {
    int q_m = int(floor(patternMode + 0.5));
    if (q_m == 0 || patternAmount < 0.01) return 0.0;
    float q_x = q_coord * max(patternDetail, 0.1) + patternMotion * aurea.time.x
              + patternVariation * 0.037;
    float q_v;
    if (q_m == 6 || q_m == 7 || q_m == 8 || q_m == 11 || q_m == 12 || q_m == 13 || q_m == 14) {
        q_v = sin(q_x * 6.2831853);
        if (q_m == 12) q_v = abs(fract(q_x) * 2.0 - 1.0) * 2.0 - 1.0;
        if (q_m == 13) q_v = fract(q_x) * 2.0 - 1.0;
        if (q_m == 14) q_v = sin(q_x * 6.2831853) * 0.6 + sin(q_x * 12.5663706 + 1.7) * 0.4;
    } else if (q_m >= 15) {
        q_v = (fx_fbm(vec2(q_x * 2.0, patternVariation * 0.11), 4) * 2.0 - 1.0) * 0.6
            + sin(q_x * 6.2831853 * (1.0 + patternVariation * 0.01)) * 0.4;
    } else {
        q_v = fx_fbm(vec2(q_x * (1.0 + float(q_m) * 0.35), seed * 0.31), 4) * 2.0 - 1.0;
    }
    return q_v * patternAmount * 0.01;
}
float w3_inf_chan(vec4 q_c) {
    int q_m = int(floor(influenceChannel + 0.5));
    vec4 q_s = fx_straight(fx_src(vec2(0.5)));
    if (q_m == 0) return q_c.a;
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return 1.0 - fx_luma(q_c.rgb);
    if (q_m == 6) return 1.0 - q_c.a;
    if (q_m == 7) return abs(fx_luma(q_c.rgb) - fx_luma(q_s.rgb));
    if (q_m == 8) return max(fx_luma(q_c.rgb), fx_luma(q_s.rgb));
    if (q_m == 9) return min(fx_luma(q_c.rgb), fx_luma(q_s.rgb));
    return fx_luma(q_c.rgb);
}
float w3_field_offset(vec2 q_uv, float q_coord, float q_scale) {
    float q_off = w3_pattern(q_coord) * q_scale;
    if (influenceMode > 0.5) {
        vec4 q_ic = influenceLayer_connected
            ? fx_straight(textureLod(influenceLayer, q_uv, 0.0)) : fx_straight(fx_src(q_uv));
        if (infBlur > 0.01) q_ic = fx_straight(fx_blur_src(q_uv, infBlur, 16));
        float q_v = w3_inf_chan(q_ic) * 255.0 + infChoke * 2.0;
        float q_m = smoothstep(infThreshold - max(infSoftness, 1.0),
                               infThreshold + max(infSoftness, 1.0), q_v);
        float q_signed = bidirInfluence > 0.5 ? q_m * 2.0 - 1.0 : q_m;
        q_off -= q_signed * influenceIntensity * 0.01 * q_scale;
    }
    if (textureMode > 0.5 && abs(textureIntensity) > 0.01) {
        float q_ds = downsample < 0.5 ? 1.0 : (downsample < 1.5 ? 0.5 : 0.25);
        vec2 q_tp = floor(fx_px(q_uv) * q_ds) / max(q_ds, 0.01);
        vec2 q_flow = fx_dir(fractalFlowDir) * fractalFlowRate * aurea.time.x * 40.0;
        float q_fr = fx_fbm((q_tp + q_flow) / max(fractalScale * 1.6, 4.0)
                            + vec2(seed + fractalMorphStart * 0.13
                                   + fractalMorphRate * aurea.time.x), 4);
        if (fractalType > 1.5) q_fr = abs(q_fr * 2.0 - 1.0);
        else if (fractalType > 0.5) q_fr = smoothstep(0.25, 0.85, q_fr);
        float q_wn = fx_hash(floor(q_tp / max(1.0 + noiseSoftness * 0.08, 1.0))
                             + noiseSeed + floor(noiseMorphRate * aurea.time.x * 8.0) * 13.7);
        float q_tex = textureMode < 1.5 ? (q_fr * 2.0 - 1.0) * fractalIntensity * 0.01
                    : textureMode < 2.5 ? (q_wn * 2.0 - 1.0) * noiseIntensity * 0.01
                    : ((q_fr * 2.0 - 1.0) * fractalIntensity
                       + (q_wn * 2.0 - 1.0) * noiseIntensity) * 0.005;
        if (bidirTextures < 0.5) q_tex = abs(q_tex) * sign(textureIntensity);
        q_off += q_tex * textureIntensity * 0.01 * q_scale;
    }
    return q_off;
}
vec4 w3_border(vec2 q_uv, float q_dist_px, float q_on, float q_thick, float q_opacity,
               vec3 q_color, float q_soft, float q_balance, float q_offset, vec4 q_layer) {
    if (q_on < 0.5 || bordersOn < 0.5) return vec4(0.0);
    float q_t = q_thick * masterThickness * 0.01;
    float q_d = q_dist_px - (q_offset + masterOffset);
    float q_soft_px = max(q_t * q_soft * 0.01
        * (q_d > 0.0 ? 1.0 + q_balance * 0.01 : 1.0 - q_balance * 0.01), 0.5);
    float q_band = smoothstep(q_t * 0.5 + q_soft_px, max(q_t * 0.5 - q_soft_px, 0.0), abs(q_d));
    vec3 q_col = q_layer.a > 0.001 ? q_layer.rgb : q_color;
    return vec4(q_col, q_band * q_opacity * 0.01 * masterOpacity * 0.01);
}
vec4 w3_finish(vec2 q_uv, vec3 q_col, float q_alpha, float q_mix_t,
               float q_field, float q_thresh, float q_px_scale) {
    float q_dist = (q_field - q_thresh) * q_px_scale;
    vec4 q_b1 = w3_border(q_uv, q_dist, border1On, border1Thickness, border1Opacity,
        border1Color.rgb, border1Softness, border1Balance, border1Offset,
        border1Layer_connected ? fx_straight(textureLod(border1Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_b2 = w3_border(q_uv, q_dist, border2On, border2Thickness, border2Opacity,
        border2Color.rgb, border2Softness, border2Balance, border2Offset,
        border2Layer_connected ? fx_straight(textureLod(border2Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_b3 = w3_border(q_uv, q_dist, border3On, border3Thickness, border3Opacity,
        border3Color.rgb, border3Softness, border3Balance, border3Offset,
        border3Layer_connected ? fx_straight(textureLod(border3Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_bord = q_b1;
    q_bord = vec4(mix(q_bord.rgb, q_b2.rgb, q_b2.a), max(q_bord.a, q_b2.a));
    q_bord = vec4(mix(q_bord.rgb, q_b3.rgb, q_b3.a), max(q_bord.a, q_b3.a));
    float q_blend_w = q_mix_t * (1.0 - q_mix_t) * 4.0;
    q_col *= 1.0 + blendBrightness * 0.01 * q_blend_w;
    q_col = (q_col - 0.18) * (1.0 + blendContrast * 0.01 * q_blend_w) + 0.18;
    if (postBlur > 0.01) {
        vec3 q_bl = fx_straight(fx_blur_src(q_uv, postBlur, 16)).rgb;
        q_col = mix(q_col, q_bl, clamp(postBlur * 0.01, 0.0, 0.8)
                    * smoothstep(60.0, 0.0, abs(q_dist)));
    }
    if (abs(postChoke) > 0.01) {
        float q_ch = clamp(postChoke * 0.01, -0.9, 0.9);
        q_alpha = clamp(q_alpha + q_ch * q_mix_t * (1.0 - q_mix_t) * 2.0, 0.0, 1.0);
        q_col = mix(q_col, fx_straight(fx_src(q_uv)).rgb, max(q_ch, 0.0) * 0.5 * (1.0 - q_mix_t));
    }
    q_alpha = clamp(pow(clamp(q_alpha, 0.0, 1.0), 1.0 / max(postGamma, 0.05))
                    + alphaOffset / 255.0, 0.0, 1.0);
    q_col = mix(q_col, q_bord.rgb, clamp(q_bord.a, 0.0, 1.0));
    q_alpha = max(q_alpha, q_bord.a * q_alpha);
    int q_out = int(floor(outputMode + 0.5));
    vec4 q_src = fx_straight(fx_src(q_uv));
    if (influenceMode > 1.5) {
        vec4 q_ic = influenceLayer_connected
            ? fx_straight(textureLod(influenceLayer, q_uv, 0.0)) : q_src;
        return vec4(vec3(w3_inf_chan(q_ic)), 1.0);
    }
    if (q_out == 1) return vec4(vec3(q_mix_t), 1.0);
    if (q_out == 2) q_alpha = q_mix_t;
    else if (q_out == 3) q_alpha = max(q_alpha, q_mix_t);
    else if (q_out == 4) q_alpha = clamp(q_src.a - q_mix_t, 0.0, 1.0);
    else if (q_out == 5 || q_out == 6) {
        vec2 q_z = vec2(0.5) + (q_uv - vec2(0.5)) * mix(1.0, 0.3, q_mix_t);
        if (q_out == 6) q_z.y = 0.5 + (q_uv.y - 0.5) * mix(1.0, 0.55, q_mix_t);
        q_col = fx_straight(fx_src(q_z)).rgb;
    } else if (q_out == 7) return vec4(q_bord.rgb, q_bord.a);
    else if (q_out == 8) return vec4(mix(q_src.rgb, q_bord.rgb, q_bord.a), q_src.a);
    if (viewEaseCurve > 0.5) {
        float q_curve = w3_ease(q_uv.x);
        float q_line = smoothstep(0.012, 0.0, abs(q_uv.y - (1.0 - q_curve)));
        q_col = mix(q_col, vec3(0.2, 1.0, 0.4), q_line * 0.85);
    }
    return vec4(max(q_col, vec3(0.0)), q_alpha);
}

vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animationMode > 0.5 && animationMode < 1.5) p = clamp(aurea.time.x / 2.0, 0.0, 1.0);
    if (reverse > 0.5 && animationMode > 0.5) p = 1.0 - p;
    p = w3_ease(p);
    vec2 d = uv - center;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float sa = stretchAngle + radians(rotationRate) * t;
    vec2 rd = fx_rot(d, -sa);
    rd.x /= max(stretch * 0.01, 0.05);
    d = fx_rot(rd, sa);
    float distPct = length(d) * aurea.region.w / max(aurea.region.z, 1.0) * 100.0;
    float ang01 = fract(atan(d.x, -d.y) / 6.2831853 + startAngle / 6.2831853);
    float field = distPct + w3_field_offset(uv, ang01, 26.0);
    float thresh = mix(-4.0, 82.0, p) + (midpoint / 100.0 - 0.5) * 10.0;
    if (animationMode < 0.5) {
        thresh = radius;
        if (reverse > 0.5) thresh = 82.0 - thresh;
    }
    float featherFrac = max(feather, 0.1) * 0.35;
    if (scaleOthers > 0.5 && animationMode < 0.5)
        featherFrac *= clamp(thresh / 50.0, 0.1, 3.0);
    float mixT = smoothstep(thresh + featherFrac, thresh - featherFrac, field);
    float edgeBand = smoothstep(featherFrac + edgeGlowWidth * 0.22, 0.0, abs(field - thresh));
    edgeBand *= smoothstep(0.2, 2.0, distPct);
    vec4 src = blurEdge > 0.5 ? fx_straight(cx_blur(uv, blurEdge * edgeBand)) : cx_straight(uv);
    vec4 rev = cx_reveal(uv);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    if (chromaAmt > 0.01) {
        vec2 tangent = normalize(d + vec2(0.0001));
        vec2 coff = fx_uv(tangent * chromaAmt * edgeBand);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.7 * edgeBand + 0.12);
        col.b = mix(col.b, cx_reveal(uv - coff).b, 0.7 * edgeBand + 0.12);
    }
    col = cx_sat(col, 1.0 + (saturationEdge / 100.0) * edgeBand);
    col *= 1.0 + (brightnessEdge / 100.0) * edgeBand;
    col += edgeColor.rgb * edgeBand * (edgeGlowAmt / 100.0) * 0.85;
    float lineBand = smoothstep(edgeLineWidth * 0.4, 0.0, abs(field - thresh)) * smoothstep(0.01, 0.05, length(d));
    col = mix(col, edgeLineColor.rgb, lineBand * (edgeLineAmt / 100.0));
    if (shadowAmt > 0.01) {
        float shadowBand = smoothstep(featherFrac * 2.6, featherFrac * 0.7, field - thresh);
        col *= 1.0 - shadowBand * (1.0 - mixT) * (shadowAmt / 100.0) * 0.6;
    }
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 wf = w3_finish(uv, col, alpha, mixT, field, thresh, aurea.region.z * 0.01);
    col = wf.rgb; alpha = wf.a;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(blended, alpha);
}
vec4 v3_core_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }

// ---- v3: original BCC controls + functional extensions ----
#define x3ShapeHeight (200.0)
#define x3HslRedSat (0.0)
#define x3HslYellowSat (0.0)
#define x3HslGreenSat (0.0)
#define x3HslCyanSat (0.0)
#define x3HslBlueSat (0.0)
#define x3HslMagentaSat (0.0)
#define x3XfAnchor (vec2(0.5))
#define x3XfSkewX (0.0)
#define x3XfSkewY (0.0)
#define x3XfOpacity (100.0)
#define x3PulsePhase (0.0)
#define x3HueCycle (0.0)
#define x3StrobeAmt (0.0)
#define x3StrobeSpeed (6.0)
#define x3DriftX (0.0)
#define x3DriftY (0.0)
#define x3QuantLevels (32.0)
#define x3AlphaGamma (1.0)
#define x3BlackPt (0.0)
#define x3WhitePt (1.0)
// ---- v3 extension sections (neutral defaults; toggles gate the work) ----
vec3 v3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 v3_hue(vec3 q_c, float q_deg) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0);
    return fx_hsv2rgb(q_h);
}
float v3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_luma(q_c.rgb);
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 7) return fx_rgb2hsv(max(q_c.rgb, vec3(0.0))).x;
    return 1.0;
}
vec2 v3_ext_uv(vec2 q_uv) {
    vec2 q_p = q_uv;
    if (x3ShowAnim > 0.5) q_p -= fx_uv(vec2(x3DriftX, x3DriftY) * aurea.time.x);
    if (x3ShowXform > 0.5) {
        vec2 q_d = q_p - x3XfAnchor;
        float q_ca = cos(-x3XfRotate); float q_sa = sin(-x3XfRotate);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x -= q_d.y * x3XfSkewX * 0.01; q_d.y -= q_d.x * x3XfSkewY * 0.01;
        q_d /= max(vec2(x3XfScaleX, x3XfScaleY) * 0.01, vec2(0.01)) * sign(vec2(x3XfScaleX, x3XfScaleY) + vec2(0.0001));
        q_p = x3XfAnchor + q_d - (x3XfOffset - vec2(0.5));
    }
    return q_p;
}
vec3 v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float v3_matte(vec2 q_uv, vec4 q_src) {
    float q_m = 1.0;
    if (x3MatteMode > 0.5) {
        float q_v = v3_chan(q_src, x3MatteMode);
        if (abs(x3MatteChoke) > 0.01 || x3MatteBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(abs(x3MatteChoke), x3MatteBlur), 16));
            q_v = mix(q_v, v3_chan(q_b, x3MatteMode), 0.75);
            q_v += x3MatteChoke * 0.004;
        }
        float q_s = max(x3MatteSoft * 0.01, 0.001);
        q_m = smoothstep(x3MatteThresh * 0.01 - q_s, x3MatteThresh * 0.01 + q_s, q_v);
        if (x3MatteInvert > 0.5) q_m = 1.0 - q_m;
        q_m = clamp(q_m * x3MatteGain * 0.01, 0.0, 1.0);
    }
    vec2 q_d = (q_uv - x3ShapeCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_r = vec2(x3ShapeWidth, x3ShapeHeight) * 0.005;
    float q_e = length(q_d / max(q_r, vec2(0.001)));
    float q_sh = 1.0 - smoothstep(1.0 - x3ShapeFeather * 0.01, 1.0, q_e);
    return clamp(q_m * q_sh, 0.0, 1.0);
}
vec4 v3_ext_apply(vec4 q_res, vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (x3ShowGrade > 0.5) {
        float q_l = fx_luma(q_c);
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0) / max(vec3(x3GammaR, x3GammaG, x3GammaB), vec3(0.05)));
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB)
            + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = v3_sat(q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Temp * 0.0016 + x3Tint * 0.0008, 1.0 - x3Tint * 0.0012,
                    1.0 - x3Temp * 0.0016 + x3Tint * 0.0008);
        q_c = mix(q_c, vec3(fx_luma(q_c)), x3MonoAmt * 0.01);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat);
        q_c = v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat);
        q_c = v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat);
        q_c = v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat);
        q_c = v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat);
        q_c = v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            float q_rad = x3SoftBlur > 0.01 ? x3SoftRadius : x3SharpenRadius;
            vec3 q_b = fx_straight(fx_blur_src(q_uv, q_rad, 20)).rgb;
            vec3 q_diff = q_src.rgb - q_b;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b, x3SoftBlur * 0.01);
        }
        if (x3CaAmt > 0.01) {
            vec2 q_off = fx_dir(x3CaAngle) * fx_uv(vec2(x3CaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt * 0.003, 0.0, 1.0));
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowAnim > 0.5) {
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853 + radians(x3PulsePhase));
        if (abs(x3HueCycle) > 0.01) q_c = v3_hue(q_c, x3HueCycle * aurea.time.x);
        if (x3StrobeAmt > 0.01) {
            float q_st = step(0.5, fract(aurea.time.x * x3StrobeSpeed));
            q_c *= 1.0 - x3StrobeAmt * 0.01 * q_st;
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMatte > 0.5) {
        float q_m = v3_matte(q_uv, q_src);
        q_c = mix(q_src.rgb, q_c, q_m);
        q_a = mix(q_src.a, q_a, q_m);
    }
    if (x3ShowXform > 0.5) {
        q_c = mix(q_src.rgb, q_c, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
        q_a = mix(q_src.a, q_a, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
    }
    if (x3ShowOutput > 0.5) {
        q_c = clamp((q_c - x3BlackPt) / max(x3WhitePt - x3BlackPt, 0.001), 0.0, 4.0);
        if (x3QuantMix > 0.01) {
            vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * x3QuantLevels) / max(x3QuantLevels - 1.0, 1.0);
            q_c = mix(q_c, q_q, x3QuantMix * 0.01);
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        int q_vm = int(floor(x3ViewMode + 0.5));
        if (q_vm == 1) { float q_m = v3_matte(q_uv, q_src); q_c = vec3(q_m); q_a = 1.0; }
        else if (q_vm == 2) { q_c = vec3(q_a); q_a = 1.0; }
        else if (q_vm == 3) { q_c = vec3(fx_luma(q_c)); q_a = 1.0; }
        else if (q_vm == 4) {
            vec2 q_cell = floor(fx_px(q_uv) / 12.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0) * 0.35 + 0.45;
            q_c = mix(vec3(q_chk), q_c, q_a); q_a = 1.0;
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) { return q_res; }

vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls;
    vec2 quv = v3_ext_uv(uv);
    vec4 res = fx_straight(v3_core_main(quv));
    res = v3_orig(res, uv, quv);
    res = v3_ext_apply(res, uv);
    return fx_out(res);
}
