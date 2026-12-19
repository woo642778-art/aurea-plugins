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

vec4 sx4_core(vec2 uv) {
    vec4 q_core = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_core);
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 32));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
    return fx_out(q_c);
}

// ---- Sapphire V3 group4 wrapper helpers (own maths) ----
float sx4_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
// Sapphire screen coords (origin centre, y up, height = 1) -> pass uv.
vec2 sx4_sap(vec2 q_p) {
    return vec2(0.5 + q_p.x / sx4_aspect(), 0.5 - q_p.y);
}
vec2 sx4_sap_off(vec2 q_p) { return vec2(q_p.x / sx4_aspect(), -q_p.y); }
vec3 sx4_sat(vec3 q_c, float q_s) {
    float q_l = fx_luma(q_c);
    return max(q_l + (q_c - q_l) * q_s, vec3(0.0));
}
vec3 sx4_hue(vec3 q_c, float q_rev) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rev);
    return fx_hsv2rgb(q_h);
}
// Sapphire Opacity popup approximation on premultiplied colour.
vec4 sx4_opacity(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) q_c.a = 1.0;
    else if (q_m == 2)
        q_c.rgb = min(q_c.rgb * (0.5 + 0.5 / max(q_c.a, 0.05)), vec3(4.0));
    return q_c;
}
float sx4_hash(float q_n) { return fx_hash(vec2(q_n, q_n * 1.37 + 11.1)); }
// Sapphire-common Crop Input: outside the crop rect show the source.
vec4 sx4_crop(vec4 q_c, vec2 q_uv) {
    float q_in = step(cropLeft, q_uv.x) * step(q_uv.x, 1.0 - cropRight)
               * step(cropTop, q_uv.y) * step(q_uv.y, 1.0 - cropBottom);
    return q_in > 0.5 ? q_c : fx_src(q_uv);
}

// Map the documented stamp styles onto shape families (own maths):
// 0 speckle, 1 spray/cloud, 2 scratch/crack, 3 splotch, 4 geometric, 5 texture.
float sx4_stamp_family(float q_style) {
    int q_s = int(floor(q_style + 0.5));
    if (q_s == 3 || q_s == 18 || q_s == 20 || q_s == 25) return 0.0;
    if (q_s == 4 || q_s == 13 || q_s == 14 || q_s == 26 || q_s == 27
        || q_s == 28 || q_s == 29) return 1.0;
    if (q_s >= 6 && q_s <= 12) return 2.0;
    if (q_s == 5 || q_s == 15 || q_s == 16 || q_s == 17 || q_s == 19
        || q_s == 30 || q_s == 31) return 3.0;
    if (q_s == 21 || q_s == 22 || q_s == 23 || q_s == 24) return 4.0;
    return 5.0;
}
vec4 sx4_stamp_layer(vec2 q_uv, float q_style, float q_rel_dens,
                     vec3 q_c1, vec3 q_c2, float q_rel_bright,
                     float q_rel_opacity, float q_rel_size,
                     float q_vary_opacity, float q_vary_size,
                     float q_layer_seed) {
    if (q_style < 0.5) return vec4(0.0);
    float q_family = sx4_stamp_family(q_style);
    float q_freq = sqrt(max(stampDensity * q_rel_dens, 0.0)) * 0.42
                 / max(stampSize * q_rel_size, 0.05);
    vec2 q_p = q_uv * vec2(sx4_aspect(), 1.0) * q_freq
             + q_layer_seed * 37.0 + seed * 91.0;
    vec2 q_cell = floor(q_p);
    vec2 q_f = fract(q_p) - 0.5;
    float q_h = fx_hash(q_cell + q_layer_seed);
    vec2 q_off = (fx_hash2(q_cell + q_layer_seed * 3.1) - 0.5) * 0.55;
    // Elongated, randomly rotated local frame: stamps read as torn flecks
    // and scratches, never as round dots.
    float q_ang = sx4_hash(q_h * 47.0) * 6.2831853;
    vec2 q_lp = fx_rot(q_f - q_off, q_ang);
    q_lp.y *= 1.9;
    float q_sz = 0.30 * (1.0 + (sx4_hash(q_h * 91.0) - 0.5)
                               * 2.0 * q_vary_size);
    float q_warp = fx_fbm(q_p * 2.3 + q_layer_seed * 5.0, 3) - 0.5;
    float q_d = length(q_lp) / max(q_sz * (1.0 + q_warp * 1.1), 0.01);
    float q_gate = smoothstep(0.30, 0.52, q_h);
    float q_rag = 0.55 + 0.45 * fx_noise(q_p * 9.0 + q_layer_seed);
    float q_pat;
    if (q_family < 0.5) {          // speckle / dust / flecks: torn flecks
        q_pat = (1.0 - smoothstep(0.15, 0.60, q_d)) * q_gate * q_rag;
        q_pat += smoothstep(0.86, 0.98, fx_noise(q_p * 14.0
                        + q_layer_seed * 3.0)) * 0.5;
    } else if (q_family < 1.5) {   // spray / clouds / smoke
        q_pat = fx_fbm(q_p * 2.7 + q_layer_seed, 4);
        q_pat = smoothstep(0.54, 0.90, q_pat) * 0.85;
    } else if (q_family < 2.5) {   // cracks / scratches / hairs: segments
        float q_bend = (fx_noise(q_p * 3.0 + q_layer_seed) - 0.5) * 0.16;
        float q_line = 1.0 - smoothstep(0.012, 0.075,
                                        abs(q_lp.y + q_bend));
        float q_line2 = 1.0 - smoothstep(0.010, 0.05,
                                         abs(q_lp.y + q_bend - 0.14));
        float q_taper = smoothstep(0.52, 0.14, abs(q_lp.x));
        q_pat = (q_line + q_line2 * 0.45) * q_taper * q_gate;
    } else if (q_family < 3.5) {   // splotches / stains / corrosion
        q_pat = fx_fbm(q_p * 1.6 + q_layer_seed * 5.0, 4);
        q_pat = smoothstep(0.58, 0.86, q_pat) * q_rag;
    } else if (q_family < 4.5) {   // circles / geometric: broken rings
        float q_a = atan(q_lp.y, q_lp.x);
        float q_gap = smoothstep(0.32, 0.62,
                        fx_noise(vec2(q_a * 2.2, q_h * 23.0)));
        q_pat = (1.0 - smoothstep(0.05, 0.17, abs(q_d - 0.55)))
              * q_gap * q_gate;
    } else {                       // plaster / floor / sponge texture
        q_pat = fx_fbm(q_p * 3.9 + q_layer_seed * 7.0, 4);
        q_pat = smoothstep(0.48, 0.92, q_pat) * 0.75;
    }
    float q_op = q_pat * stampOpacity * q_rel_opacity
               * (1.0 - q_vary_opacity * sx4_hash(q_h * 57.0)) * 0.62;
    vec3 q_col = mix(q_c1, q_c2, clamp(q_pat, 0.0, 1.0))
               * stampBrightness * q_rel_bright;
    return vec4(q_col, clamp(q_op, 0.0, 0.85));
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_s1 = sx4_stamp_layer(q_uv, stamp1Style, stamp1RelDensity,
        stamp1Color1.rgb, stamp1Color2.rgb, stamp1RelBright,
        stamp1RelOpacity, stamp1RelSize, varyStamp1Opacity,
        varyStamp1Size, 1.0);
    vec4 q_s2 = sx4_stamp_layer(q_uv, stamp2Style, stamp2RelDensity,
        stamp2Color1.rgb, stamp2Color2.rgb, stamp2RelBright,
        stamp2RelOpacity, stamp2RelSize, varyStamp2Opacity,
        varyStamp2Size, 2.0);
    vec4 q_s3 = sx4_stamp_layer(q_uv, stamp3Style, stamp3RelDensity,
        stamp3Color1.rgb, stamp3Color2.rgb, stamp3RelBright,
        stamp3RelOpacity, stamp3RelSize, 0.75, 0.5, 3.0);
    vec3 q_grunge = q_s1.rgb;
    float q_ga = q_s1.a;
    q_grunge = mix(q_grunge, q_s2.rgb, q_s2.a);
    q_ga = q_ga + q_s2.a * (1.0 - q_ga);
    q_grunge = mix(q_grunge, q_s3.rgb, q_s3.a);
    q_ga = q_ga + q_s3.a * (1.0 - q_ga);
    // Frame falloff + blink.
    vec2 q_fd = (q_uv - 0.5) * vec2(sx4_aspect(), 1.0);
    q_fd.y /= max(frameRelHeight, 0.1);
    float q_frame = smoothstep(frameRadius * 0.55,
                               frameRadius * 0.55
                               + max(frameSoftness, 0.01),
                               length(q_fd));
    if (invertFrame > 0.5) q_frame = 1.0 - q_frame;
    q_ga *= mix(1.0, q_frame, frameAmount);
    q_ga *= 1.0 - blinkAmount * 0.7
          * (0.5 + 0.5 * sin(aurea.time.x * 6.0 * 6.2831853));
    // Emboss lighting from grunge alpha gradient approximation.
    float q_emb = embossScale
        * sin(atan(q_fd.y, q_fd.x) - radians(embossAngle))
        * q_ga;
    q_grunge *= 1.0 + q_emb;
    vec3 q_core = fx_straight(q_c).rgb;
    vec3 q_src = fx_straight(fx_src(q_uv)).rgb;
    vec3 q_base = mix(q_core, q_src, 0.3);
    int q_cm = int(floor(combine + 0.5));
    vec3 q_rgb;
    if (q_cm == 0) q_rgb = q_grunge;
    else if (q_cm == 1) {
        // Preserve the base colour: stamps darken/tint it, with only a
        // whisper of the raw stamp colour in the densest cores.
        float q_dark = clamp(q_ga, 0.0, 1.0);
        vec3 q_tinted = q_base * mix(vec3(1.0),
            clamp(q_grunge * 2.4 + 0.22, 0.0, 1.15), 0.55);
        q_rgb = mix(q_base, q_tinted, q_dark * 0.85);
        q_rgb = mix(q_rgb, q_grunge, q_dark * q_dark * 0.18);
    }
    else {
        float q_mode = q_cm == 2 ? 2.0 : q_cm == 3 ? 1.0
                     : q_cm == 4 ? 3.0 : q_cm == 5 ? 9.0
                     : q_cm == 6 ? 11.0 : q_cm == 7 ? 4.0
                     : q_cm == 8 ? 6.0 : q_cm == 9 ? 5.0
                     : q_cm == 13 ? 7.0 : q_cm == 14 ? 8.0
                     : q_cm == 15 ? 10.0 : 0.0;
        vec3 q_blended = q_mode < 0.5
            ? mix(q_base, q_grunge, clamp(q_ga, 0.0, 1.0))
            : fx_blend(q_base, q_grunge, q_mode);
        q_rgb = mix(q_base, q_blended, clamp(q_ga * 0.85, 0.0, 1.0));
    }
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}

vec4 sx_v3_core(vec2 uv) {
    return sx4_crop(sx4_wrap(sx4_core(uv), uv), uv);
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

vec4 aurea_main(vec2 uv){ return sx_v3_post(sx_v3_core(uv), uv); }
