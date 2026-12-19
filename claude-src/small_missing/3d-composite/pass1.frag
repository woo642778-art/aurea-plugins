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

// ---- Depth core (classical monocular estimate, no AI model) ----
// Convention everywhere below: depth 1.0 = NEAR (white in depth view),
// 0.0 = FAR. Field packing: r=depth, g=confidence, b=saliency, a=alpha.
float dc_px_scale() {
    return clamp(min(aurea.region.z, aurea.region.w) / 900.0, 0.28, 1.4);
}
vec3 dc_srgb_of(vec4 q_premul) {
    return clamp(fx_srgb(fx_straight(q_premul).rgb), vec3(0.0), vec3(1.5));
}
float dc_sat_of(vec3 q_c) {
    float q_mx = max(q_c.r, max(q_c.g, q_c.b));
    float q_mn = min(q_c.r, min(q_c.g, q_c.b));
    return clamp((q_mx - q_mn) / max(q_mx, 1e-4), 0.0, 1.0)
         * clamp(q_mx * 3.0, 0.0, 1.0);
}
float dc_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }

// Multi-cue raw depth. q_horizon: horizon height 0..1 from top.
// q_centre: subject prior centre. q_w: cue weights
// (x=vertical, y=subject/saliency, z=centre, w=texture) and
// q_w2: (x=aerial, y=defocus/sharpness, z=luma, w=unused).
// Cues are deliberately NOT raw edge magnitude or raw brightness:
// texture is smoothed ring energy, brightness only counts as washed-out
// aerial veil when desaturated, sharpness only counts with saliency.
vec4 dc_cue_field(vec2 q_uv, float q_horizon, vec2 q_centre,
                  vec4 q_w, vec4 q_w2) {
    vec4 q_src = fx_src(q_uv);
    vec3 q_c0 = dc_srgb_of(q_src);
    float q_l0 = fx_luma(q_c0);
    float q_s0 = dc_sat_of(q_c0);
    float q_ps = dc_px_scale();
    vec3 q_mean1 = vec3(0.0); vec3 q_mean2 = vec3(0.0);
    vec3 q_mean3 = vec3(0.0);
    float q_dev1 = 0.0; float q_dev2 = 0.0; float q_dev3 = 0.0;
    float q_sat2 = 0.0; float q_alpha2 = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_r = q_i < 8 ? 5.0 : (q_i < 16 ? 15.0 : 40.0);
        float q_a = float(q_i % 8) * 0.7853982
                  + (q_i < 8 ? 0.0 : (q_i < 16 ? 0.39 : 0.20));
        vec2 q_suv = q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * q_ps);
        vec4 q_s = fx_src(q_suv);
        vec3 q_c = dc_srgb_of(q_s);
        float q_dev = abs(fx_luma(q_c) - q_l0)
                    + length(q_c - q_c0) * 0.45;
        if (q_i < 8) { q_mean1 += q_c; q_dev1 += q_dev; }
        else if (q_i < 16) {
            q_mean2 += q_c; q_dev2 += q_dev;
            q_sat2 += dc_sat_of(q_c); q_alpha2 += q_s.a;
        } else { q_mean3 += q_c; q_dev3 += q_dev; }
    }
    q_mean1 /= 8.0; q_mean2 /= 8.0; q_mean3 /= 8.0;
    q_dev1 /= 8.0; q_dev2 /= 8.0; q_dev3 /= 8.0;
    q_sat2 /= 8.0; q_alpha2 /= 8.0;
    float q_lum2 = fx_luma(q_mean2);
    float q_lum3 = fx_luma(q_mean3);
    float q_sat3 = dc_sat_of(q_mean3);
    // Vertical / ground-plane prior: smooth across the horizon so heads
    // and buildings above it are not forced to sky depth; other cues can
    // still pull them near. Below horizon, perspective curve to near.
    float q_h = clamp(q_horizon, 0.02, 0.92);
    float q_ground = clamp((q_uv.y - q_h) / max(1.0 - q_h, 0.08), 0.0, 1.0);
    float q_sky = clamp((q_h - q_uv.y) / max(q_h, 0.08), 0.0, 1.0);
    float q_vert_below = 0.42 + 0.56 * pow(q_ground, 0.62);
    float q_vert_above = 0.34 - 0.30 * pow(q_sky, 0.8);
    float q_vert = mix(q_vert_above, q_vert_below,
                       smoothstep(q_h - 0.07, q_h + 0.10, q_uv.y));
    // Centre subject prior (taller than wide).
    vec2 q_rp = vec2((q_uv.x - q_centre.x) * dc_aspect(),
                     q_uv.y - q_centre.y);
    float q_centre_prior = exp(-(pow(q_rp.x / 0.48, 2.0)
                               + pow(q_rp.y / 0.60, 2.0)) * 1.05);
    // Texture gradient: smoothed local energy at two scales. A flat
    // subject interior reads low here; refinement propagates seed depth
    // into it instead of the cue itself painting speckle.
    float q_tex_e = clamp(q_dev1 * 3.4 + q_dev2 * 2.0, 0.0, 1.0);
    float q_tex = clamp(0.24 + q_tex_e * 0.72
                        + clamp(q_dev1 / max(q_dev1 + q_dev2, 1e-4)
                                - 0.5, -0.5, 0.5) * 0.22, 0.0, 1.0);
    // Sharpness (defocus cue): high-frequency energy relative to mid
    // scale. Assumed subject is in focus; blur in the upper frame reads
    // as background, blur at the very bottom may be foreground bokeh.
    float q_sharp = clamp((q_dev1 * 1.7)
                          / (q_dev1 + q_dev2 * 0.95 + 0.018), 0.0, 1.0)
                  * clamp(q_tex_e * 2.2, 0.0, 1.0);
    float q_bottom = smoothstep(0.60, 0.97, q_uv.y);
    float q_defocus = clamp(0.20 + q_sharp * 0.64
                            + (1.0 - q_sharp) * q_bottom * 0.34
                            - (1.0 - q_sharp) * (1.0 - q_bottom) * 0.10,
                            0.0, 1.0);
    // Atmospheric perspective: desaturated + washed bright + blue veil
    // + low texture at wide scale = far. Saturated colour = near.
    float q_veil = clamp((q_mean3.b - q_mean3.r) * 1.7 + 0.5, 0.0, 1.0);
    float q_washed = clamp(q_lum3 * 1.25 - 0.22, 0.0, 1.0)
                   * (1.0 - q_sat3);
    float q_aerial = clamp(0.20 + q_sat3 * 0.92 + q_sat2 * 0.18
                           - (q_veil - 0.5) * 0.50 - q_washed * 0.42
                           + (q_tex_e - 0.30) * 0.22, 0.0, 1.0);
    // Saliency / figure-ground: colour distance from the wide surround.
    float q_sal = clamp(length(q_c0 - q_mean3) * 1.55
                        + abs(q_l0 - q_lum3) * 1.15
                        + abs(q_s0 - q_sat3) * 0.55
                        + clamp(q_dev3 * 1.6, 0.0, 0.5), 0.0, 1.0);
    float q_subject = clamp(0.16 + q_sal * (0.34 + 0.62 * q_centre_prior)
                            + q_centre_prior * q_sharp * 0.30
                            + q_sal * q_sharp * 0.22, 0.0, 1.0);
    float q_centre_cue = clamp(0.14 + q_centre_prior * 0.80, 0.0, 1.0);
    // Luma only as a weak dark-and-saturated = nearer hint, never
    // bright = near (that put sky in the foreground).
    float q_luma_cue = clamp(0.58 - q_lum2 * 0.34 + q_sat2 * 0.28,
                             0.0, 1.0);
    float q_wsum = q_w.x + q_w.y + q_w.z + q_w.w
                 + q_w2.x + q_w2.y + q_w2.z + 1e-4;
    float q_depth = (q_vert * q_w.x + q_subject * q_w.y
                   + q_centre_cue * q_w.z + q_tex * q_w.w
                   + q_aerial * q_w2.x + q_defocus * q_w2.y
                   + q_luma_cue * q_w2.z) / q_wsum;
    // Gentle S-curve: separates foreground/background planes without
    // posterising the mid-ground.
    q_depth = clamp(q_depth, 0.0, 1.0);
    q_depth = clamp(0.5 + (q_depth - 0.5) * 1.28, 0.0, 1.0);
    q_depth = q_depth * q_depth * (3.0 - 2.0 * q_depth) * 0.35
            + q_depth * 0.65;
    float q_alpha = clamp(q_src.a, 0.0, 1.0);
    float q_conf = clamp(0.16 + q_sal * 0.52 + q_tex_e * 0.34
                         + q_centre_prior * 0.16
                         + abs(q_alpha - q_alpha2) * 0.8, 0.0, 1.0);
    // Transparent = far, with high confidence (alpha is real occlusion).
    q_depth = mix(0.02, q_depth, smoothstep(0.0, 0.85, q_alpha));
    q_conf = mix(0.92, q_conf, smoothstep(0.0, 0.85, q_alpha));
    float q_saliency = clamp(q_sal * (0.35 + 0.65 * q_centre_prior)
                             + q_centre_prior * q_sharp * 0.4, 0.0, 1.0);
    return vec4(clamp(q_depth, 0.0, 1.0), q_conf, q_saliency, q_alpha);
}

// Signed defocus in [-1,1]: positive = nearer than focal plane
// (foreground), negative = background. Dead zone = focus range.
float dc_signed(float q_d, float q_focal, float q_dead, float q_scale) {
    float q_diff = q_d - q_focal;
    float q_t = clamp((abs(q_diff) * max(q_scale, 0.01) - q_dead)
                      / max(1.0 - q_dead, 0.05), 0.0, 1.0);
    return sign(q_diff) * q_t;
}
float dc_coc_px(float q_u, float q_near_r, float q_far_r, float q_pow) {
    float q_r = q_u >= 0.0 ? q_near_r : q_far_r;
    return q_r * pow(clamp(abs(q_u), 0.0, 1.0), max(q_pow, 0.05));
}
float dc_aperture_factor(float q_ang, float q_sides) {
    if (q_sides < 2.5) return 1.0;
    float q_sector = 6.2831853 / q_sides;
    float q_m = mod(q_ang, q_sector) - q_sector * 0.5;
    return clamp(cos(q_sector * 0.5) / max(cos(q_m), 0.25), 0.55, 1.35);
}

// Two-layer scatter-as-gather bokeh. Foreground/occluder taps
// (depth >= focal plane) form their own layer with estimated disc
// coverage composited OVER the background gather, so background blur
// never bleeds over a sharp subject and blurred foreground spreads
// over the background. Background taps are gathered with their own
// CoC coverage plus a centre-CoC fill kernel so holes do not appear
// behind the subject. Colours are premultiplied in and out.
// q_hi_boost/q_hi_thresh: highlight energy boost (0 = prep already did
// it). q_bleed: 0..1 foreground coverage spread. q_cat: cat-eye amount.
vec4 dc_gather(sampler2D q_color_tex, sampler2D q_depth_tex, vec2 q_uv,
               float q_focal, float q_dead, float q_scale,
               float q_near_r, float q_far_r, float q_coc_pow,
               int q_taps, float q_sides, float q_rot, float q_aspect,
               float q_rim, float q_bleed, float q_cat,
               float q_hi_boost, float q_hi_thresh, float q_chroma,
               float q_seed) {
    vec4 q_centre = textureLod(q_color_tex, q_uv, 0.0);
    float q_d0 = textureLod(q_depth_tex, q_uv, 0.0).r;
    float q_u0 = dc_signed(q_d0, q_focal, q_dead, q_scale);
    float q_coc0 = dc_coc_px(q_u0, q_near_r, q_far_r, q_coc_pow);
    float q_rmax = max(max(q_near_r, q_far_r), 0.001);
    if (q_rmax < 0.6) return q_centre;
    vec2 q_luv = aurea_layer_uv(q_uv);
    vec2 q_radial = (q_luv - vec2(0.5)) * vec2(dc_aspect(), 1.0);
    float q_edge = smoothstep(0.20, 0.85, length(q_radial) * 1.3);
    vec2 q_rdir = length(q_radial) > 0.001
        ? normalize(q_radial) : vec2(1.0, 0.0);
    float q_rot_j = (fx_hash(floor(fx_px(q_uv) * 0.5) + q_seed) - 0.5)
                  * 0.7;
    float q_kernel_r = clamp(q_coc0, 2.0, q_rmax)
                     * mix(0.55, 1.5, clamp(q_bleed, 0.0, 1.0));
    vec4 q_fg_acc = vec4(0.0); float q_fg_w = 0.0;
    vec4 q_bg_acc = vec4(0.0); float q_bg_w = 0.0;
    float q_cov_disc = 0.0;
    float q_cov_kernel_num = 0.0; float q_cov_kernel_den = 0.0;
    float q_fg_line = q_focal - q_dead * 0.6;
    for (int q_i = 0; q_i < 192; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_rot + q_rot_j;
        float q_rr = sqrt(q_t);
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        float q_dist = q_rr * q_rmax;
        vec2 q_off = vec2(q_dir.x * max(q_aspect, 0.05), q_dir.y)
                   * q_dist;
        if (q_cat > 0.001) {
            float q_along = dot(q_off, q_rdir);
            q_off += q_rdir * (q_along * (-0.38 * q_edge * q_cat)
                               - q_edge * q_rmax * 0.13 * q_cat);
        }
        vec2 q_tuv = q_uv + fx_uv(q_off);
        float q_dt = textureLod(q_depth_tex, q_tuv, 0.0).r;
        float q_ut = dc_signed(q_dt, q_focal, q_dead, q_scale);
        float q_ct = dc_coc_px(q_ut, q_near_r, q_far_r, q_coc_pow);
        float q_accept = q_ct * dc_aperture_factor(q_ang + q_rot, q_sides);
        float q_soft = max(1.4, q_accept * 0.20);
        float q_cover = clamp((q_accept - q_dist) / q_soft + 0.5,
                              0.0, 1.0);
        float q_kernel = exp(-q_dist * q_dist
                             / max(q_kernel_r * q_kernel_r, 1.0));
        vec4 q_tc = textureLod(q_color_tex, q_tuv, 0.0);
        if (q_hi_boost > 0.001) {
            float q_l = fx_luma(q_tc.rgb) / max(q_tc.a, 0.05);
            float q_hi = smoothstep(q_hi_thresh, q_hi_thresh + 0.35,
                                    clamp(q_l, 0.0, 1.5));
            q_tc.rgb *= 1.0 + q_hi_boost * q_hi * q_hi
                      * clamp(abs(q_ut) * 1.6, 0.15, 1.0);
        }
        if (abs(q_chroma) > 0.001) {
            float q_q = clamp(q_dist / max(q_accept, 1.0), 0.0, 1.0);
            float q_ch = q_chroma * (q_q - 0.45);
            q_tc.rgb *= vec3(1.0 + q_ch, 1.0, 1.0 - q_ch);
        }
        float q_rim_w = 1.0 + q_rim
            * pow(smoothstep(0.5, 1.0,
                             clamp(q_dist / max(q_accept, 1.0),
                                   0.0, 1.0)), 2.0);
        float q_is_fg = smoothstep(q_fg_line - 0.03, q_fg_line + 0.03,
                                   q_dt);
        // Foreground layer: disc coverage + proximity kernel colour.
        float q_fg_wt = q_is_fg * (q_cover * q_rim_w
                                   + q_kernel * 0.85);
        q_fg_acc += q_tc * q_fg_wt;
        q_fg_w += q_fg_wt;
        float q_frac = clamp((q_accept / q_rmax)
                             * (q_accept / q_rmax),
                             pow(2.5 / q_rmax, 2.0), 1.0);
        q_cov_disc += q_is_fg * q_cover
                    / (float(q_taps) * q_frac);
        q_cov_kernel_num += q_is_fg * q_kernel;
        q_cov_kernel_den += q_kernel;
        // Background layer: own-CoC coverage, plus centre-CoC fill so
        // the area behind the subject is filled with background colour
        // instead of a dark halo. Sharp background taps near a blurred
        // centre still contribute through the fill kernel.
        float q_bg_wt = (1.0 - q_is_fg)
                      * (q_cover * q_rim_w + q_kernel * 0.9);
        q_bg_acc += q_tc * q_bg_wt;
        q_bg_w += q_bg_wt;
    }
    vec4 q_fg = q_fg_w > 1e-4 ? q_fg_acc / q_fg_w : q_centre;
    vec4 q_bg = q_bg_w > 1e-4 ? q_bg_acc / q_bg_w : q_centre;
    float q_cov_kernel = q_cov_kernel_den > 1e-4
        ? q_cov_kernel_num / q_cov_kernel_den : 0.0;
    float q_cov = clamp(max(q_cov_disc
                            * mix(0.45, 1.15, clamp(q_bleed, 0.0, 1.0)),
                            q_cov_kernel), 0.0, 1.0);
    // In-focus centre keeps its own sharp colour (no 2px kernel soften
    // on the subject, no background wash over an in-focus background).
    float q_focus_keep = 1.0 - smoothstep(0.8, 4.5, q_coc0);
    if (q_u0 >= -0.02) {
        q_fg = mix(q_fg, q_centre, q_focus_keep * 0.88);
    } else {
        q_bg = mix(q_bg, q_centre, q_focus_keep * 0.88);
    }
    vec4 q_out = mix(q_bg, q_fg, q_cov);
    q_out.a = clamp(q_out.a, 0.0, 1.0);
    return q_out;
}

// Uniform-radius defocus gather with depth occlusion: taps nearer than
// the centre form a foreground layer whose disc coverage composites
// over the rest, so a blurred foreground spreads over the background
// while background colour does not bleed into the foreground. Used by
// constant-radius defocus effects (no focal plane). Premultiplied.
vec4 dc_uniform_gather(sampler2D q_color_tex, sampler2D q_depth_tex,
                       vec2 q_uv, float q_radius, int q_taps,
                       float q_sides, float q_rot, float q_aspect,
                       float q_rim, float q_bleed, float q_cat,
                       float q_hi_boost, float q_hi_thresh,
                       float q_chroma, float q_seed) {
    vec4 q_centre = textureLod(q_color_tex, q_uv, 0.0);
    if (q_radius < 0.6) return q_centre;
    float q_d0 = textureLod(q_depth_tex, q_uv, 0.0).r;
    vec2 q_luv = aurea_layer_uv(q_uv);
    vec2 q_radial = (q_luv - vec2(0.5)) * vec2(dc_aspect(), 1.0);
    float q_edge = smoothstep(0.20, 0.85, length(q_radial) * 1.3);
    vec2 q_rdir = length(q_radial) > 0.001
        ? normalize(q_radial) : vec2(1.0, 0.0);
    float q_rot_j = (fx_hash(floor(fx_px(q_uv) * 0.5) + q_seed) - 0.5)
                  * 0.7;
    vec4 q_fg_acc = vec4(0.0); float q_fg_w = 0.0;
    vec4 q_bg_acc = vec4(0.0); float q_bg_w = 0.0;
    float q_cov = 0.0;
    for (int q_i = 0; q_i < 192; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_rot + q_rot_j;
        float q_rr = sqrt(q_t);
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        float q_shape = dc_aperture_factor(q_ang + q_rot, q_sides);
        vec2 q_off = vec2(q_dir.x * max(q_aspect, 0.05), q_dir.y)
                   * (q_rr * q_shape * q_radius);
        if (q_cat > 0.001) {
            float q_along = dot(q_off, q_rdir);
            q_off += q_rdir * (q_along * (-0.38 * q_edge * q_cat)
                               - q_edge * q_radius * 0.13 * q_cat);
        }
        vec2 q_tuv = q_uv + fx_uv(q_off);
        float q_dt = textureLod(q_depth_tex, q_tuv, 0.0).r;
        vec4 q_tc = textureLod(q_color_tex, q_tuv, 0.0);
        if (q_hi_boost > 0.001) {
            float q_l = fx_luma(q_tc.rgb) / max(q_tc.a, 0.05);
            float q_hi = smoothstep(q_hi_thresh, q_hi_thresh + 0.35,
                                    clamp(q_l, 0.0, 1.5));
            q_tc.rgb *= 1.0 + q_hi_boost * q_hi * q_hi;
        }
        if (abs(q_chroma) > 0.001) {
            float q_ch = q_chroma * (q_rr - 0.45);
            q_tc.rgb *= vec3(1.0 + q_ch, 1.0, 1.0 - q_ch);
        }
        float q_w = 1.0 + q_rim * pow(smoothstep(0.5, 1.0, q_rr), 2.0);
        float q_is_fg = smoothstep(q_d0 + 0.02, q_d0 + 0.16, q_dt);
        q_fg_acc += q_tc * (q_w * q_is_fg);
        q_fg_w += q_w * q_is_fg;
        q_bg_acc += q_tc * (q_w * (1.0 - q_is_fg));
        q_bg_w += q_w * (1.0 - q_is_fg);
        q_cov += q_is_fg / float(q_taps);
    }
    vec4 q_fg = q_fg_w > 1e-4 ? q_fg_acc / q_fg_w : q_centre;
    vec4 q_bg = q_bg_w > 1e-4 ? q_bg_acc / q_bg_w : q_centre;
    q_cov = clamp(q_cov * mix(0.4, 1.25, clamp(q_bleed, 0.0, 1.0)),
                  0.0, 1.0);
    vec4 q_out = mix(q_bg, q_fg, q_cov);
    q_out.a = clamp(q_out.a, 0.0, 1.0);
    return q_out;
}


float dc_depth_raw(vec2 q_uv) {
    return textureLod(dcDepth, q_uv, 0.0).r;
}


float dc_depth(vec2 q_uv) {
    return textureLod(dcDepth, q_uv, 0.0).r;
}


vec4 sm3_core(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_cam = (cameraShift - vec2(0.5)) * 2.0;
    vec2 q_view_uv = vec2(0.5) + fx_rot(uv - vec2(0.5), cameraRoll)
                   / max(cameraZoom * 0.01, 0.05);
    float q_depth0 = dc_depth(q_view_uv);  // 1 = near
    vec2 q_para = q_cam * parallaxAmount * 0.01 * 0.09
                * (q_depth0 - 0.45);
    vec2 q_src_uv = q_view_uv + q_para;
    float q_depth = dc_depth(q_src_uv);
    // Depth of field: two-layer gather (foreground spreads, background
    // does not bleed over the subject).
    float q_near_r = dofAmount * 0.42 * nearBlurScale * 0.01
                   * clamp(aurea.region.w / 1080.0, 0.4, 1.6);
    float q_far_r = dofAmount * 0.42 * farBlurScale * 0.01
                  * clamp(aurea.region.w / 1080.0, 0.4, 1.6);
    vec4 q_g = dc_gather(aurea_source, dcDepth, q_src_uv,
                         focusDepth * 0.01, focusRange * 0.004, 1.9,
                         q_near_r, q_far_r, 0.9, 48, 6.0, 0.0, 1.0,
                         0.3, 0.65, 0.3, 0.35, 0.6, 0.0, 7.0);
    vec4 q_src = fx_straight(q_g);
    float q_plane = compositeDepth * 0.01;
    float q_occ_soft = max(occlusionSoftness * 0.01 * 0.35, 0.004);
    // Behind the foreground plane = farther = lower near-ness.
    float q_behind = smoothstep(q_plane + q_occ_soft,
                                q_plane - q_occ_soft, q_depth);
    vec2 q_bg_uv = q_view_uv + q_cam * bgParallax * 0.01 * 0.05;
    vec3 q_bg; float q_bg_a = 1.0;
    if (bgLayer_connected) {
        vec4 q_b = fx_straight(textureLod(bgLayer, q_bg_uv, 0.0));
        q_bg = q_b.rgb; q_bg_a = q_b.a;
    } else {
        q_bg = mix(bgColorTop.rgb, bgColorBottom.rgb,
                   pow(clamp(uv.y, 0.0, 1.0), 1.25));
    }
    if (shadowAmount > 0.5) {
        vec2 q_sh_uv = q_src_uv - (shadowOffset - vec2(0.5)) * 0.22;
        float q_sh_a = fx_blur_src(q_sh_uv, max(shadowSoftness, 0.5),
                                   24).a;
        float q_sh_d = dc_depth(q_sh_uv);
        float q_sh = q_sh_a * shadowAmount * 0.01
                   * smoothstep(0.02, 0.4, q_sh_d - q_depth + 0.10);
        q_bg *= 1.0 - clamp(q_sh, 0.0, 0.85);
    }
    vec3 q_fg_col = q_src.rgb;
    float q_fg_a = q_src.a;
    if (fgLayer_connected) {
        vec2 q_fg_uv = q_view_uv
                     - q_cam * parallaxAmount * 0.01 * 0.045;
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
        float q_e = 3.0 * dc_px_scale();
        float q_gx = dc_depth(q_src_uv + fx_uv(vec2(q_e, 0.0)))
                   - dc_depth(q_src_uv - fx_uv(vec2(q_e, 0.0)));
        float q_gy = dc_depth(q_src_uv + fx_uv(vec2(0.0, q_e)))
                   - dc_depth(q_src_uv - fx_uv(vec2(0.0, q_e)));
        float q_shade = clamp(1.0 - (q_gx * q_ld.x + q_gy * q_ld.y)
                              * lightAmount * 0.01 * 2.6, 0.25, 1.9);
        q_fg_col *= q_shade;
    }
    float q_fog = fogAmount * 0.01
                * smoothstep(fogStart * 0.01,
                             max(fogEnd * 0.01, fogStart * 0.01 + 0.01),
                             1.0 - q_depth);
    q_fg_col = mix(q_fg_col, fogColor.rgb, clamp(q_fog, 0.0, 0.94));
    vec3 q_comp = q_fg_col * q_fg_a + q_bg * q_bg_a * (1.0 - q_fg_a);
    float q_out_a = q_fg_a + q_bg_a * (1.0 - q_fg_a);
    vec4 q_res = vec4(q_comp / max(q_out_a, 1e-4), q_out_a);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_res = vec4(vec3(q_depth), 1.0);  // near = white
    else if (q_vm == 2) q_res = vec4(vec3(q_behind), 1.0);
    else if (q_vm == 3) q_res = vec4(q_fg_col, q_fg_a);
    return sm_finish(q_res, q_orig, uv);
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float sm3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
float sm3_matte_val(vec4 q_m) {
    int q_mu = int(floor(sm3MatteUse + 0.5));
    return q_mu == 0 ? sm3_lum(q_m.rgb) : q_mu == 1 ? q_m.a
         : q_mu == 2 ? q_m.r : q_mu == 3 ? q_m.g : q_m.b;
}

void sm3_family(inout vec3 q_c, inout float q_a, vec2 q_uv, vec3 q_src) {
    float q_d = pow(clamp(sm3_lum(q_src), 0.0, 1.0), 1.0 / max(sm3FamDepthGamma, 0.05));
    float q_far = 1.0 - q_d;
    q_c *= 1.0 - q_far * sm3FamCue / 200.0;
    q_c = mix(q_c, sm3FamHazeColor.rgb, q_far * sm3FamHaze / 100.0);
    q_c += vec3(0.10, 0.03, -0.06) * q_d * sm3FamNearWarm / 100.0;
    q_c += vec3(-0.05, 0.0, 0.10) * q_far * sm3FamFarCool / 100.0;
    if (abs(sm3FamEdgeDepth) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_hp = sm3_lum(q_src) - 0.25 * (sm3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
            + sm3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        q_c += q_hp * sm3FamEdgeDepth / 100.0;
    }
    float q_hf = smoothstep(sm3FamFogPos / 100.0, 1.0, q_uv.y) * sm3FamHeightFog / 100.0;
    q_c = mix(q_c, sm3FamHazeColor.rgb, clamp(q_hf, 0.0, 1.0));
}

vec4 sm3_post(vec4 q_premul, vec2 q_uv) {
    // Section toggles only gate UI visibility (visible_if); the controls
    // themselves stay live so presets/expressions keep working.
    float q_ui = sm3ShowMask + sm3ShowColor + sm3ShowDetail + sm3ShowAnim
               + sm3ShowAlpha + sm3ShowFamily;
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    q_c *= 1.0 + q_ui * 0.0;
    if (sm3Background_connected) {
        vec4 q_bg_p = textureLod(sm3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * sm3BgBrightness;
        float q_bk = clamp(q_bg_p.a, 0.0, 1.0) * sm3BgOpacity / 100.0;
        int q_bm = int(floor(sm3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a, 0.0, 1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0)) * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    q_c = (q_c - sm3BlackPoint) / max(sm3WhitePoint - sm3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(sm3GammaR, 0.05), 1.0 / max(sm3GammaG, 0.05), 1.0 / max(sm3GammaB, 0.05)));
    q_c = q_c * vec3(sm3GainR, sm3GainG, sm3GainB) + vec3(sm3LiftR, sm3LiftG, sm3LiftB);
    float q_l0 = sm3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (sm3Vibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, sm3ShadowTint.rgb * max(q_l0, 0.05), q_sh * sm3ShadowTintAmt / 100.0);
    q_c = mix(q_c, sm3HighTint.rgb * max(q_l0, 0.05), q_hi * sm3HighTintAmt / 100.0);
    q_c = max((q_c - 0.18) * sm3MidContrast + 0.18, vec3(0.0));
    if (sm3SoftClip > 0.001) {
        float q_k = 1.0 - sm3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    if (abs(sm3Sharpen) > 0.01 || abs(sm3Clarity) > 0.01 || abs(sm3Texture) > 0.01
        || sm3EdgeDarken > 0.01 || sm3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(sm3SharpenRadius, 0.25)));
        float q_c0 = sm3_lum(q_src);
        float q_bl = 0.25 * (sm3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
                           + sm3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (sm3Sharpen / 100.0 + sm3Texture / 200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (sm3Clarity / 200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * sm3EdgeDarken / 100.0 * 0.6;
        q_c += q_edge * sm3EdgeLighten / 100.0 * 0.35;
    }
    if (sm3GlowAmt > 0.01 || sm3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * sm3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - sm3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * sm3GlowTint.rgb * (sm3GlowAmt / 100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (sm3Halation / 100.0);
    }
    if (sm3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(sm3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(sm3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r / q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b / q_b.a : q_b.b, q_k);
    }
    sm3_family(q_c, q_a, q_uv, q_src);
    if (sm3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(sm3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(sm3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t * 0.37), fx_hash(q_gp + 47.3 + q_t * 0.37),
                         fx_hash(q_gp + 23.9 + q_t * 0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, sm3GrainColor / 100.0) * (sm3GrainAmt / 100.0) * 0.35;
    }
    if (sm3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * sm3FlickerSpeed), float(sm3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * sm3Flicker / 100.0;
    }
    if (sm3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * sm3PulseSpeed * 6.2831853 + sm3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * sm3Pulse / 200.0;
    }
    if (sm3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(sm3VigRadius, sm3VigRadius - max(sm3VigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, sm3VigAmt / 100.0);
    }
    q_a = pow(clamp(q_a * sm3AlphaGain, 0.0, 1.0), 1.0 / max(sm3AlphaGamma, 0.05));
    if (abs(sm3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(sm3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).a
                           + textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).a
                           + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).a);
        float q_target = sm3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na);
        q_a = clamp(mix(q_a, q_target, clamp(abs(sm3AlphaChoke) / 32.0, 0.0, 1.0)), 0.0, 1.0);
    }
    if (sm3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a, 0.001), sm3PremultFix / 100.0);
    float q_mixk = sm3Mix / 100.0;
    if (sm3Matte_connected) {
        float q_mv = sm3_matte_val(textureLod(sm3Matte, q_uv, 0.0));
        if (sm3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (sm3MatteFeather > 0.01 || abs(sm3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(sm3MatteFeather, abs(sm3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(q_e.x, 0.0), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv + vec2(0.0, q_e.y), 0.0))
                                + sm3_matte_val(textureLod(sm3Matte, q_uv - vec2(0.0, q_e.y), 0.0)));
            q_mv = mix(q_mv, q_avg, clamp(sm3MatteFeather / 100.0, 0.0, 1.0));
            q_mv = clamp(q_mv + sm3MatteChoke / 100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(sm3CombineMasks + 0.5));
        float q_gate = q_cm == 0 ? clamp(q_mv * 1.5, 0.0, 1.0)
                     : q_cm == 1 ? q_mv * q_mv
                     : q_cm == 2 ? q_mv : abs(q_mv - 0.5) * 2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(sm3MatteOpacity, 0.0, 1.0);
    }
    vec3 q_blended = fx_blend(max(q_src, vec3(0.0)), max(q_c, vec3(0.0)), sm3BlendMode);
    vec3 q_rgb = mix(max(q_src, vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * sm3Opacity / 100.0;
    return vec4(max(q_rgb, vec3(0.0)) * q_out_a, q_out_a);
}

vec4 aurea_main(vec2 uv) { return sm3_post(sm3_core(uv), uv); }
