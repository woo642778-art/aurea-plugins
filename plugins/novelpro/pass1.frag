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

vec3 sc_grade(vec3 q_c) {
    q_c = max(q_c, vec3(0.0)) * (gradeBrightness * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = (q_c - 0.18) * (gradeContrast * 0.01) + 0.18;
    float q_l = fx_luma(q_c);
    q_c = mix(vec3(q_l), q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    return max(q_c, vec3(0.0));
}
vec4 sc_finish(vec4 q_straight, vec4 q_orig, vec2 q_uv) {
    vec3 q_rgb = sc_grade(q_straight.rgb);
    float q_a = clamp(q_straight.a, 0.0, 1.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = fx_px(q_uv) / max(grainSize, 0.25);
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 17.31) - 0.5;
        q_rgb = max(q_rgb + q_g * grainAmount * 0.004 * q_a, vec3(0.0));
    }
    if (vignetteAmount > 0.01) {
        vec2 q_c = aurea_layer_uv(q_uv) - 0.5;
        float q_d = length(q_c * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0)));
        float q_v = smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.005, q_d);
        q_rgb *= mix(1.0 - vignetteAmount * 0.01, 1.0, q_v);
    }
    vec4 q_top = vec4(q_rgb, q_a);
    vec4 q_comp = fx_composite(fx_out(q_top), fx_out(q_orig), masterBlendMode);
    float q_pulse = 1.0 + sin(aurea.time.x * 6.2831853) * pulseAmount * 0.005;
    float q_mix = clamp(masterMix * 0.01 * q_pulse, 0.0, 1.0);
    return fx_out(mix(q_orig, fx_straight(q_comp), q_mix));
}
float sc_alpha_at(vec2 q_uv) { return fx_src(q_uv).a; }
vec2 sc_alpha_grad(vec2 q_uv, float q_eps_px) {
    vec2 q_e = fx_uv(vec2(q_eps_px));
    float q_x = sc_alpha_at(q_uv + vec2(q_e.x, 0.0)) - sc_alpha_at(q_uv - vec2(q_e.x, 0.0));
    float q_y = sc_alpha_at(q_uv + vec2(0.0, q_e.y)) - sc_alpha_at(q_uv - vec2(0.0, q_e.y));
    return vec2(q_x, q_y);
}

vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    // Glitch slices displace whole rows in bursts.
    vec2 q_uv = uv;
    if (glitchAmount > 0.01) {
        float q_row = floor(q_px.y / 14.0);
        float q_tick = floor(aurea.time.x * glitchRate);
        float q_h = fx_hash(vec2(q_row, q_tick) + float(seed) * 0.41);
        float q_burst = step(0.78, fx_hash(vec2(q_tick, 7.0) + float(seed)));
        q_uv.x += (q_h - 0.5) * glitchAmount * 0.0012 * q_burst
                * fx_uv(vec2(aurea.region.z)).x;
    }
    // Colour separation: sample R/B offset along the separation angle.
    vec2 q_sep = fx_uv(fx_dir(separationAngle) * colorSeparation);
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_r = fx_straight(fx_src(q_uv + q_sep)).r;
    float q_b = fx_straight(fx_src(q_uv - q_sep)).b;
    vec3 q_rgb = vec3(q_r, q_c.g, q_b);
    // Exposure, flicker, levels, contrast.
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.x * flickerSpeed),
                                         float(seed))) - 0.5)
                        * flickerAmount * 0.006;
    q_rgb *= (exposure * 0.01) * q_flick;
    q_rgb *= vec3(1.0 + temperature * 0.0016, 1.0,
                  1.0 - temperature * 0.0016);
    float q_lo = blackPoint * 0.01;
    float q_hi = max(whitePoint * 0.01, q_lo + 0.01);
    q_rgb = clamp((q_rgb - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_rgb = clamp((q_rgb - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
    q_rgb = fx_hsv2rgb(q_hsv);
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, saturation * 0.01);
    // Posterize.
    if (posterizeAmount > 0.01) {
        float q_levels = max(posterizeLevels, 2.0);
        vec3 q_post = floor(clamp(q_rgb, 0.0, 1.0) * (q_levels - 1.0) + 0.5)
                    / (q_levels - 1.0);
        q_rgb = mix(q_rgb, q_post, posterizeAmount * 0.01);
    }
    // Halftone: dot size follows darkness in a rotated grid.
    if (halftoneAmount > 0.01) {
        vec2 q_grid = fx_rot(q_px, -halftoneAngle) / max(halftoneSize, 1.0);
        vec2 q_cell = fract(q_grid) - 0.5;
        int q_shape = int(floor(halftoneShape + 0.5));
        float q_d;
        if (q_shape == 0) q_d = length(q_cell) * 2.0;
        else if (q_shape == 1) q_d = max(abs(q_cell.x), abs(q_cell.y)) * 2.0;
        else if (q_shape == 2) q_d = (abs(q_cell.x) + abs(q_cell.y)) * 1.414;
        else q_d = abs(q_cell.y) * 2.0;
        float q_dark = 1.0 - fx_luma(q_rgb);
        float q_dot = smoothstep(q_dark + 0.12, q_dark - 0.12, q_d);
        vec3 q_print = mix(vec3(1.0), halftoneInkColor.rgb, q_dot);
        q_rgb = mix(q_rgb, q_print, halftoneAmount * 0.01 * q_c.a);
    }
    // Ink edges from luma gradient.
    if (inkEdges > 0.01) {
        vec2 q_e = fx_uv(vec2(1.5));
        float q_lx = fx_luma(fx_straight(fx_src(q_uv + vec2(q_e.x, 0.0))).rgb)
                   - fx_luma(fx_straight(fx_src(q_uv - vec2(q_e.x, 0.0))).rgb);
        float q_ly = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_e.y))).rgb)
                   - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_e.y))).rgb);
        float q_edge = smoothstep(inkThreshold * 0.004,
                                  inkThreshold * 0.004 + 0.22,
                                  length(vec2(q_lx, q_ly)));
        q_rgb = mix(q_rgb, inkColor.rgb, q_edge * inkEdges * 0.01 * inkOpacity * 0.01);
    }
    // Duotone, paper, scanlines, bloom-ish lift, sharpen, grain, vignette.
    if (duotoneAmount > 0.01) {
        vec3 q_duo = mix(duotoneShadow.rgb, duotoneHighlight.rgb,
                         clamp(fx_luma(q_rgb), 0.0, 1.0));
        q_rgb = mix(q_rgb, q_duo, duotoneAmount * 0.01);
    }
    if (paperTexture > 0.01) {
        float q_paper = fx_fbm(q_px / max(paperScale, 1.0) + float(seed) * 0.13, 4);
        q_rgb *= mix(1.0, 0.72 + q_paper * 0.55, paperTexture * 0.01);
    }
    if (scanlineAmount > 0.01) {
        float q_scan = 0.5 + 0.5 * sin(q_px.y * 6.2831853 / max(scanlineSize, 1.0));
        q_rgb *= 1.0 - q_scan * scanlineAmount * 0.004;
    }
    if (bloomAmount > 0.01) {
        vec4 q_blur = fx_blur_src(q_uv, 18.0, 24);
        q_rgb += max(q_blur.rgb - 0.55, vec3(0.0)) * bloomAmount * 0.012;
    }
    if (sharpenAmount > 0.01) {
        vec4 q_blur2 = fx_blur_src(q_uv, 2.0, 12);
        q_rgb += (q_rgb - fx_straight(q_blur2).rgb) * sharpenAmount * 0.008;
    }
    if (novelGrain > 0.01) {
        vec2 q_cell = floor(q_px / max(novelGrainSize, 0.5));
        float q_frame = floor(aurea.time.x * max(aurea.time.z, 1.0));
        vec3 q_g = vec3(fx_hash(q_cell + q_frame * 0.37 + float(seed)),
                        fx_hash(q_cell + q_frame * 0.37 + 19.1 + float(seed)),
                        fx_hash(q_cell + q_frame * 0.37 + 43.7 + float(seed)));
        q_g = mix(vec3(q_g.r), q_g, grainColor * 0.01);
        q_rgb += (q_g - 0.5) * novelGrain * 0.0045;
    }
    vec2 q_cuv = aurea_layer_uv(uv) - 0.5;
    q_rgb *= 1.0 - smoothstep(0.35, 0.95, length(q_cuv) * 1.35)
                 * vignetteLook * 0.01;
    if (borderAmount > 0.01) {
        vec2 q_bl = aurea_layer_uv(uv);
        float q_bd = min(min(q_bl.x, 1.0 - q_bl.x), min(q_bl.y, 1.0 - q_bl.y));
        q_rgb = mix(borderColor.rgb, q_rgb,
                    smoothstep(borderAmount * 0.01, borderAmount * 0.01 + 0.004, q_bd));
    }
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), q_c.a);
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
