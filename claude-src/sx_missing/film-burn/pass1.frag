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

float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}

float sx_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(maskLayer, q_uv, 0.0));
    float q_v = maskUse < 0.5 ? sx_lum(q_m.rgb) : maskUse < 1.5 ? q_m.a :
                maskUse < 2.5 ? q_m.r : maskUse < 3.5 ? q_m.g : q_m.b;
    q_v = mix(q_v, 1.0 - q_v, (invertMask > 0.5) ? 1.0 : 0.0);
    return clamp(q_v * (1.0 + blurMask), 0.0, 1.0);
}
vec4 sx_maskMix(vec4 q_res, vec2 q_uv) {
    vec4 q_r = fx_straight(q_res);
    vec4 q_s = sx_srcS(q_uv);
    float q_k = sx_mask(q_uv) * (1.0 - mixAmt);
    return fx_out(vec4(mix(q_s.rgb, q_r.rgb, q_k), mix(q_s.a, q_r.a, q_k)));
}


// ---- C2 quality pass: crystalline multi-scale dye-cloud grain (own maths) ----
float c2_vn(vec2 p) {
    vec2 i = floor(p); vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(aurea_hash(i), aurea_hash(i + vec2(1.0, 0.0)), u.x),
               mix(aurea_hash(i + vec2(0.0, 1.0)),
                   aurea_hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float c2_g1(vec2 p) {
    float n = c2_vn(p) * 0.62 + c2_vn(p * 2.63 + 19.7) * 0.38;
    float d = n - 0.5;
    return sign(d) * pow(abs(d) * 2.0, 0.72) * 0.5;
}
vec3 c2_grain(vec2 px, float size, float frame, float seedv, float colorAmt) {
    vec2 foff = vec2(mod(frame * 0.7548776662, 1.0),
                     mod(frame * 0.5698402909, 1.0)) * 113.0;
    vec2 base = px / max(size, 0.35) + vec2(seedv * 13.73, seedv * 7.91) + foff;
    float mono = c2_g1(base);
    float clump = c2_vn(base * 0.31 + 7.3) - 0.5;
    vec3 ch = vec3(c2_g1(base + vec2(31.7, 11.3)),
                   c2_g1(base + vec2(57.1, 43.9)),
                   c2_g1(base + vec2(83.3, 67.7)));
    vec3 g = mix(vec3(mono), ch, clamp(colorAmt, 0.0, 1.0) * 0.85);
    return g + vec3(clump) * 0.35;
}
vec3 c2_grain_apply(vec3 col, vec3 g, float amt, float respFloor) {
    float lum = clamp(aurea_luma(max(col, vec3(0.0))), 0.0, 1.0);
    float disp = sqrt(lum);
    float bell = pow(clamp(4.0 * disp * (1.0 - disp), 0.0, 1.0), 0.75);
    float resp = respFloor + (1.0 - respFloor) * bell;
    vec3 s = sqrt(max(col, vec3(0.0)));
    s = max(s + g * amt * resp, vec3(0.0));
    return s * s;
}

vec3 sx_flash(vec2 q_uv, float q_id, float q_on) {
    if (q_on < 0.5) return vec3(0.0);
    float q_t = aurea.time.x * flashSpeed + q_id * 3.71 + seed * 19.0;
    float q_env = pow(clamp(fx_noise(vec2(q_t * 1.9, q_id * 7.0))
                            * 0.75 + fx_noise(vec2(q_t * 6.3, q_id)) * 0.45,
                            0.0, 1.0), 2.2);
    vec2 q_pos = vec2(fx_hash(vec2(q_id, seed * 71.0)), fx_hash(vec2(q_id * 2.9, seed * 31.0)));
    q_pos = mix(vec2(0.5), q_pos, 0.85);
    vec2 q_d = (q_uv - q_pos) * vec2(1.0, stretch1);
    float q_dist = shape1 < 0.5 ? length(q_d)
                 : shape1 < 1.5 ? max(abs(q_d.x) * 0.87 + abs(q_d.y) * 0.5, abs(q_d.y))
                 : max(abs(q_d.x), abs(q_d.y));
    float q_k = exp(-pow(q_dist / max(size1 * 0.34, 0.01), 2.2)) * q_env;
    // Filmic leak ramp: deep red edge -> orange -> yellow-white core.
    vec3 q_col = mix(outerColor1.rgb, innerColor1.rgb,
                     smoothstep(0.05, 0.55, q_k));
    q_col = mix(q_col, vec3(1.25, 1.02, 0.82), smoothstep(0.55, 0.95, q_k));
    return q_col * q_k * brightness1;
}
vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    vec3 q_res = q_src.rgb;
    vec3 q_leak = (sx_flash(uv, 1.0, (flash1 > 0.5) ? 1.0 : 0.0)
            + sx_flash(uv, 2.0, (flash2 > 0.5) ? 1.0 : 0.0) * 0.8
            + sx_flash(uv, 3.0, (flash3 > 0.5) ? 1.0 : 0.0) * 0.65)
            * burnAmount * 0.6;
    // Overexposure washout: leak light flattens image contrast where strong.
    q_res = q_res * (1.0 - clamp(fx_luma(q_leak) * 0.5, 0.0, 0.75)) + q_leak;
    // Gate weave + exposure flicker of the base image.
    float q_weave = (fx_noise(vec2(aurea.time.x * 1.7, seed * 3.0)) - 0.5);
    q_res *= 1.0 + q_weave * 0.05 * burnAmount;
    q_res *= vec3(1.0 + warmth * 0.12, 1.0, 1.0 - warmth * 0.14);
    if (leader > 0.5) {
        float q_band = smoothstep(0.16, 0.13, abs(uv.y - 0.5));
        q_res = mix(q_res, vec3(0.92, 0.88, 0.78), q_band * 0.85);
        float q_num = step(0.72, fx_hash(floor(vec2(uv.x * 14.0, uv.y * 3.0)) + seed));
        q_res *= 1.0 - q_band * q_num * 0.5;
    }
    if (writing > 0.5) {
        float q_line = smoothstep(0.012, 0.004, abs(fract(uv.y * 9.0 + fx_fbm(uv * 6.0 + seed, 3) * 0.4) - 0.5) / 9.0);
        float q_words = step(0.45, fx_fbm(vec2(uv.x * 22.0, floor(uv.y * 9.0) * 3.1) + seed * 13.0, 2));
        q_res = mix(q_res, vec3(0.1, 0.08, 0.2), q_line * q_words * 0.55);
    }
    if (edges > 0.5 && edgesStyle < 2.5) {
        float q_axis = edgesStyle < 0.5 ? uv.y : uv.x;
        float q_side = edgesStyle < 0.5 ? min(uv.x, 1.0 - uv.x) : min(uv.y, 1.0 - uv.y);
        float q_hole = smoothstep(0.028, 0.02, abs(fract(q_axis * 9.0) - 0.5) / 9.0)
                     * smoothstep(0.055, 0.04, q_side);
        q_res = mix(q_res, vec3(0.03), smoothstep(0.045, 0.035, q_side) * 0.9);
        q_res += vec3(0.85) * q_hole;
    } else if (edges > 0.5) {
        float q_frame = smoothstep(0.02, 0.012, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
        q_res = mix(q_res, vec3(0.04), q_frame * 0.85);
    }
    if (scratches > 0.5) {
        float q_wob = (fx_noise(vec2(uv.y * 5.0,
                                     floor(aurea.time.y / 6.0))) - 0.5) * 2.0;
        float q_colId = floor(uv.x * scratchFreq + q_wob);
        float q_on = step(1.0 - scratchAmt * 0.06, fx_hash(vec2(q_colId, seed * 41.0)));
        float q_gap = step(gaps, fx_fbm(vec2(q_colId * 0.13, uv.y * 7.0 - aurea.time.x * 1.7), 2));
        float q_line = smoothstep(0.35, 0.05, abs(fract(uv.x * scratchFreq) - 0.5));
        q_res += vec3(0.75, 0.72, 0.65) * q_on * q_gap * q_line * 0.5;
        q_res -= vec3(0.3) * step(0.985, fx_hash(vec2(q_colId, 7.7))) * q_line * q_gap;
    }
    if (hairsStains > 0.5) {
        float q_frame = floor(aurea.time.y / max(hairsPersist, 0.1));
        float q_h = fx_fbm(vec2(uv.x * 90.0, uv.y * 5.0) + q_frame * 17.0 + seed * 23.0, 3);
        float q_hair = smoothstep(0.78, 0.86, q_h) * hairsAmt * 0.4;
        float q_stain = smoothstep(0.72, 0.95, fx_fbm(uv * 4.0 + q_frame + seed, 3)) * 0.3;
        q_res *= 1.0 - clamp(q_hair + q_stain, 0.0, 0.8);
    }
    if (dust > 0.5) {
        vec2 q_dpP = uv * vec2(150.0, 150.0 * aurea.region.w
                               / max(aurea.region.z, 1.0));
        vec2 q_dp = floor(q_dpP);
        float q_dShape = smoothstep(0.20, 0.07,
                             length(fract(q_dpP)
                                    - fx_hash2(q_dp + floor(aurea.time.y) * 7.0)));
        float q_d = q_dShape * step(1.0 - dustAmt * 0.03,
                                    fx_hash(q_dp + floor(aurea.time.y) * 7.0
                                            + seed * 59.0));
        q_res = mix(q_res, vec3(0.06), q_d * 0.8);
        q_res += vec3(0.8) * q_dShape
               * step(1.0 - dustAmt * 0.012,
                      fx_hash(q_dp * 1.37 + floor(aurea.time.y) * 7.0 + seed))
               * 0.7;
    }
    if (grainOn > 0.5) {
        q_res = c2_grain_apply(q_res,
                    c2_grain(fx_px(uv), max(grainSize * 1.6, 0.5),
                             floor(aurea.time.y), seed * 10.0, 0.35),
                    grainAmt * 0.055, 0.25);
    }
    return sx_maskMix(fx_out(vec4(max(q_res, vec3(0.0)), q_src.a)), uv);
}

vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}

vec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }
