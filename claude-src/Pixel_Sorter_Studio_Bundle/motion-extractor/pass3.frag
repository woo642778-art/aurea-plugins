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
vec3 ps_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 ps_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float ps_blend_mode(float q_m) {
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
vec4 ps_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = ps_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = ps_sat(q_rgb, q_vib);
    q_rgb = ps_hue(q_rgb, finHue);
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
    vec4 q_blended = fx_composite(q_out, q_orig, ps_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float ps_chan(vec4 q_c, float q_mode) {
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
// Sort/trigger key: 0 Luminosity 1 Red 2 Green 3 Blue 4 Minimum 5 Maximum
// 6 Saturation 7 Hue 8 Lightness 9 Alpha. Worked in sRGB-ish space so
// thresholds behave like the originals' 0..1 controls.
float ps_key(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    vec3 q_rgb = fx_srgb(q_s.rgb);
    if (q_m == 1) return q_rgb.r;
    if (q_m == 2) return q_rgb.g;
    if (q_m == 3) return q_rgb.b;
    if (q_m == 4) return min(q_rgb.r, min(q_rgb.g, q_rgb.b));
    if (q_m == 5) return max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    vec3 q_h = fx_rgb2hsv(q_rgb);
    if (q_m == 6) return q_h.y;
    if (q_m == 7) return q_h.x;
    if (q_m == 8) return 0.5 * (max(q_rgb.r, max(q_rgb.g, q_rgb.b)) +
                                min(q_rgb.r, min(q_rgb.g, q_rgb.b)));
    if (q_m == 9) return q_c.a;
    return dot(q_rgb, vec3(0.2126, 0.7152, 0.0722));
}
vec4 me_prev(vec2 q_uv) {
    if (refLayer_connected)
        return mix(fx_src(q_uv), textureLod(refLayer, q_uv, 0.0), refOpacity / 100.0);
    return textureLod(aurea_history, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_motion_tex = textureLod(fxa, uv, 0.0);
    vec4 q_blur_tex = textureLod(fxb, uv, 0.0);
    vec2 q_vec = (q_motion_tex.rg - 0.5) * 128.0;
    vec4 q_prev = me_prev(uv);
    vec3 q_cur = fx_straight(q_src).rgb;
    vec3 q_old = fx_straight(q_prev).rgb;
    int q_algo = int(floor(diffAlgorithm + 0.5));
    vec3 q_diff_rgb = abs(q_cur - q_old);
    if (q_algo == 1) q_diff_rgb = max(q_cur - q_old, vec3(0.0));
    if (q_algo == 2) q_diff_rgb = q_cur - q_old + 0.5;
    if (lumaOnly > 0.5) q_diff_rgb = vec3(fx_luma(q_diff_rgb));
    float q_mag = clamp(length(q_diff_rgb) * 0.9 + q_motion_tex.a * 0.45, 0.0, 1.5);
    // Denoise: trust the blurred field where the raw diff is speckly.
    q_mag = mix(q_mag, q_blur_tex.a * 1.4, clamp(denoise / 18.0, 0.0, 0.8));
    float q_thr = threshold / 100.0;
    float q_soft = max(softness / 100.0 * 0.35, 0.001);
    float q_gate = smoothstep(q_thr, q_thr + q_soft, q_mag);
    q_gate = max(q_gate, motionFloor / 100.0);
    vec3 q_motion_img = q_diff_rgb * gain / 100.0 * q_gate;
    // Accumulate echoes of the diff field along the motion (Frames/offset),
    // warped by Motion Amplification.
    vec2 q_dir = length(q_vec) > 0.5 ? normalize(q_vec) : vec2(0.0, 1.0);
    float q_amp = 1.0 + motionAmplification / 100.0;
    vec3 q_trail = q_motion_img;
    float q_fade = pow(1.0 - framesFade / 100.0, 0.55);
    int q_echoes = int(clamp(float(frames) / 2.0, 2.0, 14.0));
    for (int q_i = 1; q_i < 14; ++q_i) {
        if (q_i >= q_echoes) break;
        float q_k = float(q_i);
        vec2 q_euv = uv - fx_uv(q_dir * echoSpacing * framesOffset * q_k * q_amp +
                                q_vec * 0.22 * q_k +
                                (fx_hash2(vec2(q_k, float(seed))) - 0.5) * 2.0);
        vec4 q_et = textureLod(fxa, q_euv, 0.0);
        vec3 q_echo = vec3(q_et.a) * q_cur * 1.6 * gain / 100.0;
        float q_w = pow(q_fade, q_k) * (1.0 - q_k / float(q_echoes + 1));
        int q_bm = int(floor(blendingMode + 0.5));
        if (q_bm == 0) q_trail += q_echo * q_w;
        else if (q_bm == 1) q_trail = q_trail + q_echo * q_w - q_trail * q_echo * q_w;
        else if (q_bm == 2) q_trail = max(q_trail, q_echo * q_w * 1.4);
        else q_trail = mix(q_trail, q_echo, q_w * 0.5);
    }
    // Chromatic aberration split along motion.
    if (chromaticAberration > 0.01) {
        vec2 q_co = fx_uv(q_dir * chromaticAberration);
        q_trail.r = textureLod(fxa, uv + q_co, 0.0).a * gain / 100.0 * q_cur.r * 1.7 +
                    q_trail.r * 0.45;
        q_trail.b = textureLod(fxa, uv - q_co, 0.0).a * gain / 100.0 * q_cur.b * 1.7 +
                    q_trail.b * 0.45;
    }
    if (normalizeMotion > 0.5) q_trail = q_trail / (0.35 + q_trail) * 1.15;
    q_trail *= 1.0 + highlightBoost / 100.0 * smoothstep(0.5, 1.0, fx_luma(q_trail));
    // Edge emphasis on the moving contours.
    float q_edge = clamp(abs(q_motion_tex.a - q_blur_tex.a) * 5.0, 0.0, 1.0);
    q_trail += edgeColor.rgb * q_edge * edgeBoost / 100.0 * 0.6;
    // Glow from the blurred field.
    q_trail += q_blur_tex.a * glowAmount / 100.0 * vec3(0.75, 0.85, 1.0) *
               clamp(glowRadius / 30.0, 0.2, 1.6) * q_cur * 2.0;
    q_trail = ps_hue(q_trail, radians(trailHue));
    q_trail = ps_sat(q_trail, trailSaturation / 100.0);
    q_trail = (q_trail - 0.5) * (1.0 + trailContrast / 100.0) + 0.5;
    if (tintAmount > 0.01)
        q_trail = mix(q_trail, tintColor.rgb * fx_luma(q_trail) * 2.0,
                      tintAmount / 100.0);
    float q_matte = clamp(fx_luma(max(q_trail, vec3(0.0))) * 1.6 + q_gate * 0.35,
                          0.0, 1.0);
    if (invertMotion > 0.5) { q_trail = vec3(1.0) - clamp(q_trail, 0.0, 1.0);
                               q_matte = 1.0 - q_matte; }
    int q_bg = int(floor(background + 0.5));
    vec3 q_bg_rgb = bgColor.rgb;
    float q_bg_a = 1.0;
    if (q_bg == 1) q_bg_a = 0.0;
    if (q_bg == 2) { q_bg_rgb = q_cur * (1.0 - staticDim / 100.0); q_bg_a = q_src.a; }
    if (q_bg == 3) q_bg_rgb = vec3(0.18);
    int q_out_mode = int(floor(outputMode + 0.5));
    vec3 q_rgb;
    float q_a;
    if (q_out_mode == 1) {          // Source: footage only where it moves
        q_rgb = mix(q_bg_rgb, q_cur * (0.6 + q_trail), q_matte);
        q_a = mix(q_bg_a, q_src.a, q_matte);
    } else if (q_out_mode == 2) {   // Luma matte
        q_rgb = vec3(q_matte); q_a = 1.0;
    } else if (q_out_mode == 3) {   // Matte as alpha
        q_rgb = q_cur; q_a = q_matte;
    } else if (q_out_mode == 4) {   // Signed relief
        q_rgb = clamp(q_cur - q_old + 0.5, 0.0, 1.0) * q_gate + q_bg_rgb * (1.0 - q_gate);
        q_a = 1.0;
    } else {                        // Motion
        q_rgb = q_bg_rgb + q_trail;
        q_a = clamp(q_bg_a + q_matte * (1.0 - q_bg_a), 0.0, 1.0);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_ang = atan(q_vec.y, q_vec.x) / 6.2831853 + 0.5;
        q_rgb = fx_hsv2rgb(vec3(q_ang, 0.85, clamp(q_motion_tex.b * 1.6, 0.0, 1.0)));
        q_a = 1.0;
    }
    if (q_view == 2) { q_rgb = q_diff_rgb * gain / 100.0; q_a = 1.0; }
    if (keepAlpha > 0.5) q_a = q_src.a;
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
