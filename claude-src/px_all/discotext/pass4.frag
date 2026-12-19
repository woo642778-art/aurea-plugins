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

// ---- own finishing helpers (neutral at defaults) ----
vec3 px_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 px_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float px_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 2.0;
    if (q_i == 4) return 4.0;
    if (q_i == 5) return 5.0;
    if (q_i == 6) return 8.0;
    if (q_i == 7) return 7.0;
    return 0.0;
}
// Grade + grain + vignette, then blend/mix with the original layer.
vec4 px_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = px_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = px_sat(q_rgb, q_vib);
    q_rgb = px_hue(q_rgb, finHue);
    q_rgb *= vec3(1.0 + finTemperature / 250.0, 1.0, 1.0 - finTemperature / 250.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25)) + float(grainSeed) * 13.7;
        float q_g = fx_hash(q_gp) - 0.5;
        q_rgb += q_g * (grainAmount / 100.0) * 0.35 * q_c.a;
    }
    if (abs(vignetteAmount) > 0.01) {
        vec2 q_d = q_uv - vec2(0.5);
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.25 + vignetteSoftness / 100.0, length(q_d));
        q_rgb *= 1.0 - (vignetteAmount / 100.0) * q_v * 0.85;
    }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), q_c.a));
    float q_mix = clamp(masterMix / 100.0, 0.0, 1.0);
    if (q_mix >= 0.999 && blendOriginal < 0.5) return q_out;
    vec4 q_orig = fx_src(q_uv);
    vec4 q_blended = fx_composite(q_out, q_orig, px_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float px_ease(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    if (q_m == 3) return q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_m == 4) return q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0);
    if (q_m == 5) return 1.0 - pow(1.0 - q_t, 3.0);
    if (q_m == 6) return pow(q_t, 3.0);
    return q_t;
}
float px_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    if (q_m == 0) return q_s.r;
    if (q_m == 1) return q_s.g;
    if (q_m == 2) return q_s.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_s.rgb);
    vec3 q_h = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    if (q_m == 5) return q_h.x;
    if (q_m == 6) return q_h.y;
    return q_h.z;
}
float dt_order(vec2 q_uv) {
    int q_mode = int(floor(orderMode + 0.5));
    vec2 q_c = q_uv - vec2(0.5);
    if (q_mode == 1) return 1.0 - q_uv.x;
    if (q_mode == 2) return clamp(length(q_c) * 1.7, 0.0, 1.0);
    if (q_mode == 3) return clamp(1.0 - length(q_c) * 1.7, 0.0, 1.0);
    if (q_mode == 4) return clamp(atan(q_c.y, q_c.x) / 6.2831853 + 0.5, 0.0, 1.0);
    if (q_mode == 5) return q_uv.y;
    if (q_mode == 6) {
        vec2 q_cell = floor(fx_px(q_uv) / max(unitSize, 8.0));
        return fx_hash(q_cell + float(orderSeed) * 3.17);
    }
    return clamp(q_uv.x * 0.82 + q_uv.y * 0.18, 0.0, 1.0);  // reading order
}
float dt_trim_mask(float q_order, float q_unit, float q_trim_off) {
    float q_start = trimStart / 100.0;
    float q_end = trimEnd / 100.0;
    float q_off = trimOffset / 100.0 + q_trim_off;
    float q_pos = fract(q_order + q_off + q_unit * stagger / 100.0);
    float q_lo = min(q_start, q_end);
    float q_hi = max(q_start, q_end);
    float q_soft = max(capSoftness / 100.0 * 0.08, 0.0015);
    int q_cap = int(floor(capStyle + 0.5));
    if (q_cap == 1) q_soft *= 2.2;        // round caps: softer ends
    if (q_cap == 2) q_soft *= 0.35;       // square caps: harder ends
    float q_m = smoothstep(q_lo - q_soft, q_lo + q_soft, q_pos) *
                (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_pos));
    if (dashOn > 0.5) {
        float q_period = max(dashLength + gapLength, 0.01);
        float q_dp = fract((q_pos * 100.0 + dashOffset) / q_period);
        float q_duty = dashLength / q_period;
        q_m *= smoothstep(q_duty + 0.04, q_duty - 0.04, q_dp);
    }
    return q_m;
}
vec4 dt_layer(vec2 q_uv, float q_clone_idx) {
    vec4 q_field = textureLod(dtBand, q_uv, 0.0);
    vec4 q_src = textLayer_connected ? textureLod(textLayer, q_uv, 0.0) : fx_src(q_uv);
    float q_order = dt_order(q_uv);
    float q_unit = floor(fx_px(q_uv).x / max(unitSize, 8.0)) +
                   floor(fx_px(q_uv).y / max(unitSize * 1.6, 8.0)) * 7.0;
    if (staggerReverse > 0.5) q_unit = -q_unit;
    float q_trim = dt_trim_mask(q_order, q_unit, q_clone_idx * cloneTrim / 100.0);
    float q_stroke_a = clamp(q_field.g * 1.5, 0.0, 1.0) * q_trim;
    vec3 q_stroke_col = fx_lin(strokeColor.rgb);
    if (gradientOn > 0.5) {
        q_stroke_col = mix(q_stroke_col, fx_lin(strokeColor2.rgb), clamp(q_order, 0.0, 1.0));
    }
    if (q_clone_idx > 0.5) {
        q_stroke_col = mix(q_stroke_col, fx_lin(cloneColor.rgb),
                           clamp(cloneTint / 100.0, 0.0, 1.0));
    }
    float q_fill_prog = clamp((trimEnd / 100.0 - fillDelay / 100.0) /
                              max(fillReveal / 100.0, 0.01), 0.0, 1.0);
    float q_fill_a = q_src.a * (fillOpacity / 100.0) *
                     smoothstep(q_order - 0.05, q_order + 0.05, q_fill_prog * 1.1);
    vec4 q_fill = fx_out(vec4(fx_straight(q_src).rgb, q_fill_a));
    if (fillColorOn > 0.5) {
        q_fill = fx_out(vec4(mix(fx_straight(q_src).rgb, fx_lin(fillColor.rgb),
                                 clamp(fillColorAmount / 100.0, 0.0, 1.0)), q_fill_a));
    }
    vec4 q_stroke = fx_out(vec4(q_stroke_col, q_stroke_a * (strokeOpacity / 100.0)));
    return fx_composite(q_stroke, q_fill, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_out = vec4(0.0);
    int q_clones = int(clamp(cloneCount, 0.0, 12.0));
    // Clones back-to-front, each offset/rotated/scaled (faux-3D stack).
    for (int q_i = 12; q_i >= 0; --q_i) {
        if (q_i > q_clones) continue;
        float q_f = float(q_i);
        vec2 q_anchor = fx_px(vec2(0.5));
        vec2 q_rel = fx_px(uv) - q_anchor - vec2(cloneOffsetX, cloneOffsetY) * q_f;
        q_rel = fx_rot(q_rel, -radians(cloneRotation) * q_f);
        q_rel /= pow(max(cloneScale / 100.0, 0.05), q_f);
        vec2 q_cuv = fx_uv(q_anchor + q_rel);
        vec4 q_layer = dt_layer(q_cuv, q_f);
        float q_op = q_i == 0 ? 1.0 : pow(clamp(cloneOpacity / 100.0, 0.0, 1.0), q_f);
        q_out = fx_composite(q_layer * q_op, q_out, 0.0);
    }
    // Motion blur: blend trimmed states either side of the current trim.
    if (motionBlurOn > 0.5 && mbSamples > 1.5) {
        vec4 q_acc = q_out;
        int q_n = int(clamp(mbSamples, 2.0, 8.0));
        for (int q_i = 1; q_i < 8; ++q_i) {
            if (q_i >= q_n) break;
            float q_shift = (float(q_i) / float(q_n) - 0.5 + mbPhase / 720.0) * (mbAngle / 360.0) * 0.2;
            vec4 q_s = dt_layer(uv + fx_uv(vec2(q_shift * aurea.region.z * 0.1, 0.0)), 0.0);
            q_acc = mix(q_acc, q_s, 0.35);
        }
        q_out = q_acc;
    }
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 1) q_out = fx_composite(q_out, q_src, 0.0);
    if (q_comp == 2) q_out = fx_composite(q_src, q_out, 0.0);
    return px_finish(q_out, uv);
}
