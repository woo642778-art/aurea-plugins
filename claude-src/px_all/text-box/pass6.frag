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
float tb_sd_round_box(vec2 q_p, vec2 q_half, vec4 q_radii) {
    float q_r = q_p.x > 0.0 ? (q_p.y > 0.0 ? q_radii.z : q_radii.y)
                            : (q_p.y > 0.0 ? q_radii.w : q_radii.x);
    vec2 q_d = abs(q_p) - q_half + q_r;
    return length(max(q_d, vec2(0.0))) + min(max(q_d.x, q_d.y), 0.0) - q_r;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_bb = textureLod(tbBounds, vec2(0.5), 0.0);
    vec2 q_min = fx_px(q_bb.rb);
    vec2 q_max = fx_px(q_bb.ga);
    if (q_max.x <= q_min.x || q_max.y <= q_min.y) {
        q_min = aurea.region.zw * 0.25;
        q_max = aurea.region.zw * 0.75;
    }
    // Expansion per edge (negative crops inward), lock asc/desc height.
    q_min -= vec2(expandLeft, expandTop);
    q_max += vec2(expandRight, expandBottom);
    if (lockHeight > 0.5) {
        float q_cy = (q_min.y + q_max.y) * 0.5;
        q_min.y = q_cy - fixedHeight * 0.5;
        q_max.y = q_cy + fixedHeight * 0.5;
    }
    q_min.x = min(q_min.x, q_max.x - 40.0);
    vec2 q_center = (q_min + q_max) * 0.5 + vec2(boxOffsetX, boxOffsetY);
    vec2 q_half = max((q_max - q_min) * 0.5, vec2(2.0));
    int q_shape = int(floor(shapeMode + 0.5));
    if (q_shape == 1) q_half = vec2(max(q_half.x, q_half.y));            // square
    if (q_shape == 2) q_half = vec2(length(q_half));                     // circle
    q_half *= boxScale / 100.0;
    vec2 q_p = fx_px(uv) - q_center;
    q_p = fx_rot(q_p, -boxRotation);
    q_p.x -= boxSkew * q_p.y / 100.0;
    float q_max_r = min(q_half.x, q_half.y);
    vec4 q_radii = vec4(roundness, roundness, roundness, roundness) / 100.0 * q_max_r;
    float q_sd;
    if (q_shape == 2) {
        q_sd = length(q_p) - q_half.x;
    } else if (q_shape == 3) {
        // Polygon: fold angle into sectors.
        float q_sides = max(polygonSides, 3.0);
        float q_ang = atan(q_p.y, q_p.x);
        float q_sector = 6.2831853 / q_sides;
        float q_fold = mod(q_ang, q_sector) - q_sector * 0.5;
        float q_rad = length(q_p) * cos(q_fold) / max(cos(q_sector * 0.5), 0.2);
        q_sd = q_rad - max(q_half.x, q_half.y);
    } else if (q_shape == 4) {
        // Underline bar beneath the text bounds.
        vec2 q_bar_c = vec2(q_p.x, q_p.y - q_half.y - 14.0);
        q_sd = tb_sd_round_box(q_bar_c, vec2(q_half.x, max(underlineHeight, 1.0) * 0.5),
                               vec4(underlineHeight * 0.5));
    } else if (q_shape == 5) {
        // Speech bubble: rounded box + tail triangle (approx by a rotated box).
        float q_box = tb_sd_round_box(q_p, q_half, q_radii);
        vec2 q_tail_p = fx_rot(q_p - vec2(-q_half.x * 0.4, q_half.y + tailLength * 0.4), 0.7853981);
        float q_tail = tb_sd_round_box(q_tail_p, vec2(tailLength * 0.45), vec4(2.0));
        q_sd = min(q_box, q_tail);
    } else {
        q_sd = tb_sd_round_box(q_p, q_half, q_radii);
    }
    if (roughness > 0.01) {
        q_sd += (fx_fbm(fx_px(uv) / 36.0 + 4.0, 3) - 0.5) * roughness;
    }
    float q_aa = max(edgeSoftness, 0.75);
    float q_fill_a = smoothstep(q_aa, -q_aa, q_sd);
    // Reveal / trim of the box outline.
    float q_ang_norm = atan(q_p.y, q_p.x) / 6.2831853 + 0.5;
    float q_reveal = 1.0;
    int q_rm = int(floor(revealMode + 0.5));
    if (q_rm == 1) q_reveal = step(q_ang_norm, revealAmount / 100.0);
    if (q_rm == 2) q_reveal = smoothstep(revealAmount / 100.0 * 1.2,
                                         revealAmount / 100.0 * 1.2 - 0.25,
                                         clamp((q_p.x / max(q_half.x, 1.0)) * 0.5 + 0.5, 0.0, 1.0));
    if (q_rm == 3) q_reveal = clamp(revealAmount / 100.0, 0.0, 1.0);
    q_fill_a *= q_reveal;
    // Fill colour / gradient.
    vec3 q_fill = fx_lin(fillColor.rgb);
    if (gradientOn > 0.5) {
        float q_g;
        int q_gm = int(floor(gradientMode + 0.5));
        if (q_gm == 1) {
            q_g = clamp(length(q_p) / max(length(q_half), 1.0), 0.0, 1.0);
        } else {
            vec2 q_gdir = fx_dir(gradientAngle);
            q_g = clamp(dot(q_p, q_gdir) / max(2.0 * length(q_half), 1.0) + 0.5, 0.0, 1.0);
        }
        q_fill = mix(q_fill, fx_lin(fillColor2.rgb), q_g);
    }
    float q_fill_op = (fillOpacity / 100.0) * q_fill_a;
    vec4 q_box = fx_out(vec4(q_fill, clamp(q_fill_op, 0.0, 1.0)));
    // Border with dashes and trim.
    if (borderOn > 0.5 && borderWidth > 0.05) {
        float q_bdist = abs(q_sd);
        float q_border_a = smoothstep(borderWidth * 0.5 + q_aa, borderWidth * 0.5 - q_aa, q_bdist);
        if (borderDashOn > 0.5) {
            float q_per = max(dashLength + dashGap, 1.0);
            float q_dp = fract((q_ang_norm * 6.2831853 * max(length(q_half), 1.0) + dashOffset) / q_per);
            float q_duty = dashLength / q_per;
            float q_cap_soft = 0.10;
            q_border_a *= smoothstep(q_duty + q_cap_soft, q_duty - q_cap_soft, q_dp);
        }
        if (borderTrimOn > 0.5) {
            float q_tp = fract(q_ang_norm + borderTrimOffset / 100.0);
            q_border_a *= step(borderTrimStart / 100.0, q_tp) *
                          step(q_tp, borderTrimEnd / 100.0);
        }
        vec4 q_border = fx_out(vec4(fx_lin(borderColor.rgb),
                                    clamp(q_border_a * (borderOpacity / 100.0) * q_reveal, 0.0, 1.0)));
        q_box = fx_composite(q_border, q_box, 0.0);
    }
    // Box shadow.
    vec4 q_out = q_box;
    if (shadowOn > 0.5 && shadowOpacity > 0.01) {
        vec2 q_sh_off = fx_dir(shadowAngle) * shadowDistance;
        vec2 q_sp = q_p - q_sh_off;
        float q_ssd = tb_sd_round_box(q_sp, q_half, q_radii);
        float q_sh_a = smoothstep(shadowSoftness, -shadowSoftness, q_ssd) *
                       (shadowOpacity / 100.0) * q_reveal;
        vec4 q_shadow = fx_out(vec4(fx_lin(shadowColor.rgb), clamp(q_sh_a, 0.0, 1.0)));
        q_out = fx_composite(q_box, q_shadow, 0.0);
    }
    // Matting / composite with the text.
    vec4 q_text = q_src;
    if (textColorOn > 0.5) {
        q_text = fx_out(vec4(mix(fx_straight(q_src).rgb, fx_lin(textColor.rgb),
                                 1.0), q_src.a));
    }
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 0) q_out = fx_composite(q_text, q_out, 0.0);          // box behind text
    else if (q_comp == 1) q_out = fx_composite(q_out, q_text, 0.0);     // box over text
    else if (q_comp == 2) {                                             // knockout
        q_out = q_box;
        q_out.a *= 1.0 - q_src.a;
        q_out.rgb *= 1.0 - q_src.a;
        q_out = fx_composite(q_text, q_out, 0.0);
    } else if (q_comp == 3) {                                           // box only
        q_out = q_box;
    }
    return px_finish(q_out, uv);
}
