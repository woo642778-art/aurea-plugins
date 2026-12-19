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

vec4 sx_glowCore(vec2 q_uv, float q_extra) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_bg = bgLayer_connected ? textureLod(bgLayer, q_uv, 0.0) : q_src;
    float q_matte = matteLayer_connected ? sx_lum(fx_straight(textureLod(matteLayer, q_uv, 0.0)).rgb) : 1.0;
    float q_w = glowWidth * 420.0 * q_extra;
    vec3 q_glow = vec3(0.0);
    for (int q_c = 0; q_c < 3; ++q_c) {
        float q_cw = q_c == 0 ? widthRed : (q_c == 1 ? widthGreen : widthBlue);
        vec4 q_sum = vec4(0.0); float q_ws = 0.0;
        for (int q_i = 0; q_i < 20; ++q_i) {
            float q_t = (float(q_i) + 0.5) / 20.0;
            float q_a = float(q_i) * 2.39996323;
            vec2 q_off = vec2(cos(q_a) * widthX, sin(q_a) * widthY) * q_w * q_cw * sqrt(q_t);
            vec4 q_s = fx_src(q_uv + fx_uv(q_off));
            float q_k = sx_thresh(sx_lum(q_s.rgb + threshAdd.rgb * q_s.a), threshold, softness);
            float q_wt = exp(-2.4 * q_t);
            q_sum += q_s * q_k * q_wt; q_ws += q_wt;
        }
        q_glow[q_c] = (q_sum / max(q_ws, 1e-5))[q_c];
    }
    q_glow *= brightness * glowColor.rgb * q_matte;
    vec4 q_base = fx_straight(q_bg);
    q_base.rgb *= bgBrightness;
    vec3 q_res;
    if (combine < 0.5) q_res = q_base.rgb + q_glow - q_base.rgb * clamp(q_glow, 0.0, 1.0);
    else if (combine < 1.5) q_res = q_base.rgb + q_glow;
    else if (combine < 2.5) q_res = q_glow;
    else if (combine < 3.5) q_res = q_base.rgb * (0.35 + q_glow);
    else q_res = max(q_base.rgb, q_glow);
    if (glowUnder > 0.5) {
        vec4 q_s = fx_straight(q_src);
        q_res = mix(q_res, q_s.rgb, q_s.a);
    }
    if (showMode > 1.5) q_res = vec3(sx_thresh(sx_lum(q_src.rgb), threshold, softness));
    else if (showMode > 0.5) q_res = q_glow;
    float q_a = clamp(q_base.a + sx_lum(q_glow) * affectAlpha, 0.0, 1.0);
    return fx_out(vec4(q_res, q_a));
}

vec4 sx_core(vec2 uv) {
    vec4 q_g = sx_glowCore(uv, 0.45);
    vec4 q_c = fx_straight(q_g);
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_asp = vec2(q_aspect, 1.0);
    // Generated sparkles drift with Sparkle Speed around Shift Start;
    // three grid scales give big hero stars plus dense fine glitter.
    vec2 q_suv = (uv - shiftStart + 0.5)
               + vec2(sparkleSpeedX, sparkleSpeedY) * aurea.time.x * 0.02;
    vec3 q_sp = vec3(0.0);
    for (int q_layer = 0; q_layer < 3; ++q_layer) {
        float q_scale = q_layer == 0 ? 1.0 : (q_layer == 1 ? 1.9 : 3.7);
        float q_layer_k = q_layer == 0 ? 1.0 : (q_layer == 1 ? 0.75 : 0.5);
        vec2 q_grid = vec2(frequency * q_scale * q_aspect,
                           frequency * q_scale);
        vec2 q_cell = floor(q_suv * q_grid);
        for (int q_y = -1; q_y <= 1; ++q_y) {
            for (int q_x = -1; q_x <= 1; ++q_x) {
                vec2 q_id = q_cell + vec2(float(q_x), float(q_y));
                vec2 q_h2 = fx_hash2(q_id * 1.71
                                     + vec2(seed * 83.0, float(q_layer) * 31.7));
                float q_h = fx_hash(q_id * 2.39 + seed * 57.0
                                    + float(q_layer) * 13.1);
                float q_keep = step(1.0 - density, q_h);
                if (q_keep < 0.5) continue;
                vec2 q_pos = (q_id + 0.12 + 0.76 * q_h2) / q_grid;
                vec2 q_d = (q_suv - q_pos) * q_asp;
                float q_len = sparkSize * sparkleSize
                            * mix(0.65, 1.45, q_h) / q_scale;
                if (length(q_d) > q_len * 2.6) continue;
                // Highlight boost: sparkles on bright source areas flare,
                // generated ones still show at a base level.
                vec4 q_s = fx_src(clamp(q_pos, vec2(0.001), vec2(0.999)));
                float q_hl = sx_thresh(sx_lum(q_s.rgb + threshAdd.rgb * q_s.a),
                                       threshold, softness);
                float q_strength = mix(0.38, 1.7, q_hl) * q_layer_k;
                // Twinkle: sharp attack, most stars dim most of the time
                // so a few flare at once.
                float q_tw_ph = aurea.time.x * twinkleSpeed * 6.2831853
                              * mix(0.6, 1.5, q_h2.x) + q_h * 61.0;
                float q_tw = mix(1.0,
                    0.12 + 1.7 * pow(0.5 + 0.5 * sin(q_tw_ph),
                                     1.0 + twinkleAmt * 3.5),
                    twinkleAmt);
                // 4-point diffraction spikes (plus faint diagonals when
                // Points > 4), rotated per sparkle.
                float q_rot = sparkAngle + (q_h2.y - 0.5) * 0.5;
                vec2 q_r = fx_rot(q_d, -q_rot);
                q_r *= vec2(1.0 / max(sizeX, 0.05), 1.0 / max(sizeY, 0.05));
                float q_w = q_len * 0.05 + 0.0016;
                float q_spike = exp(-abs(q_r.y) / q_w)
                              * exp(-abs(q_r.x) / max(q_len, 0.001))
                              * brightnessX
                              + exp(-abs(q_r.x) / q_w)
                              * exp(-abs(q_r.y) / max(q_len, 0.001))
                              * brightnessY;
                if (points > 4) {
                    vec2 q_rd = fx_rot(q_r, 0.7853982);
                    float q_diag = clamp((float(points) - 4.0) / 6.0,
                                         0.0, 1.0) * 0.55;
                    q_spike += (exp(-abs(q_rd.y) / q_w)
                                * exp(-abs(q_rd.x)
                                      / max(q_len * 0.7, 0.001))
                                + exp(-abs(q_rd.x) / q_w)
                                * exp(-abs(q_rd.y)
                                      / max(q_len * 0.7, 0.001)))
                             * q_diag;
                }
                float q_dist = length(q_d);
                float q_core = exp(-pow(q_dist
                                        / max(q_len * 0.16, 0.001), 2.0))
                             * 1.8;
                float q_halo = haloAmt
                    * exp(-pow(q_dist / max(q_len * 0.55, 0.001),
                               max(falloff, 0.2)));
                // Colour: sparkle colour varied warm/cool per star, or
                // tinted by the source highlight it sits on.
                vec3 q_var = mix(vec3(1.0, 0.82, 0.62),
                                 vec3(0.68, 0.84, 1.0), q_h2.x);
                vec3 q_col = sparkColor.rgb
                           * mix(vec3(1.0), q_var, colorVar);
                if (colored > 0.5)
                    q_col = mix(q_col, q_col * (0.35 + q_s.rgb * 1.8),
                                colorVar * q_hl);
                q_col *= vec3(sizeRed, sizeGreen, sizeBlue) * 1.25;
                q_sp += q_col * (q_spike + q_core + q_halo)
                      * q_strength * q_tw;
            }
        }
    }
    q_c.rgb += q_sp * brightness * 0.85;
    q_c.a = clamp(q_c.a + sx_lum(q_sp) * 0.6 * affectAlpha, 0.0, 1.0);
    return fx_out(q_c);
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
