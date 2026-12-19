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


// ---- cx_missing2 b4 core helpers ----
int b4_taps() { int q = int(floor(xQuality + 0.5)); int t = q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 28 : 40));
    if (gpuRendering > 2.5) t = 12; else if (gpuRendering > 1.5) t += 8; return t; }
vec4 b4_src(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec4 b4_blur(vec2 q_uv, float q_r) { return fx_straight(fx_blur_src(q_uv, q_r, b4_taps())); }
vec4 b4_layer(sampler2D q_s, bool q_conn, vec2 q_uv, vec3 q_fallback) {
    if (q_conn) return fx_straight(textureLod(q_s, q_uv, 0.0));
    return vec4(q_fallback, 1.0);
}
vec4 b4_layerBlur(sampler2D q_s, bool q_conn, vec2 q_uv, float q_r, vec3 q_fallback) {
    if (!q_conn) return vec4(q_fallback, 1.0);
    return fx_straight(fx_blur_tex(q_s, q_uv, q_r, b4_taps()));
}
float b4_alphaBlur(vec2 q_uv, float q_r) { return fx_blur_src(q_uv, q_r, b4_taps()).a; }
float b4_ringAlpha(vec2 q_uv, float q_r, bool q_minMode) {
    float q_a = fx_src(q_uv).a;
    if (q_r < 0.5) return q_a;
    float q_best = q_a;
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_ang = float(q_i) * 0.5235988;
        float q_v = fx_src(q_uv + fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r)).a;
        q_best = q_minMode ? min(q_best, q_v) : max(q_best, q_v);
    }
    return q_best;
}
// +px contracts the matte, -px expands it (morphological, ring approx).
float b4_chokeA(vec2 q_uv, float q_px) {
    float q_a = fx_src(q_uv).a;
    if (abs(q_px) < 0.25) return q_a;
    float q_r = abs(q_px);
    float q_morph = b4_ringAlpha(q_uv, q_r, q_px > 0.0);
    float q_soft = b4_alphaBlur(q_uv, max(q_r * 0.6, 0.5));
    float q_k = clamp(q_r / (q_r + 2.0), 0.0, 0.92);
    return clamp(mix(q_a, mix(q_morph, q_soft, 0.35), q_k), 0.0, 1.0);
}
float b4_edgeBand(vec2 q_uv, float q_width) {
    float q_in = b4_alphaBlur(q_uv, max(q_width * 0.35, 0.5));
    float q_out = b4_alphaBlur(q_uv, max(q_width, 1.0));
    return clamp(abs(q_in - q_out) * 3.0 + (1.0 - abs(q_in * 2.0 - 1.0)) * 0.35, 0.0, 1.0);
}
float b4_levels(float q_v, float q_black, float q_white, float q_gamma) {
    float q_t = clamp((q_v - q_black) / max(q_white - q_black, 0.001), 0.0, 1.0);
    return pow(q_t, 1.0 / max(q_gamma, 0.05));
}
vec3 b4_grade(vec3 q_c, float q_hueRad, float q_sat, float q_bright,
              float q_contrast, float q_gamma, float q_temp) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hueRad / 6.2831853);
    q_h.y = clamp(q_h.y * (1.0 + q_sat), 0.0, 1.0);
    q_c = fx_hsv2rgb(q_h) * (1.0 + q_bright);
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + q_contrast) + 0.18;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(q_gamma, 0.05)));
    q_c.r *= 1.0 + q_temp * 0.5; q_c.b *= 1.0 - q_temp * 0.5;
    return max(q_c, vec3(0.0));
}
// Despill: pull the key-dominant channel down toward the other two.
vec3 b4_despill(vec3 q_c, vec3 q_key, float q_amt, float q_protect) {
    int q_dom = 1;
    if (q_key.r >= q_key.g && q_key.r >= q_key.b) q_dom = 0;
    else if (q_key.b >= q_key.g && q_key.b >= q_key.r) q_dom = 2;
    float q_other = q_dom == 0 ? max(q_c.g, q_c.b) : (q_dom == 1 ? max(q_c.r, q_c.b) : max(q_c.r, q_c.g));
    float q_domV = q_dom == 0 ? q_c.r : (q_dom == 1 ? q_c.g : q_c.b);
    float q_excess = max(q_domV - q_other * (1.0 + q_protect), 0.0);
    float q_cut = q_excess * clamp(q_amt, 0.0, 1.0);
    if (q_dom == 0) q_c.r -= q_cut; else if (q_dom == 1) q_c.g -= q_cut; else q_c.b -= q_cut;
    // luminance compensation so despilled areas do not go dark
    q_c += vec3(q_cut * 0.35);
    return max(q_c, vec3(0.0));
}
// Key distance in RGB / HSL / Chroma / Hue / LCH-ish space. 0 = key colour.
float b4_keyDist(vec3 q_c, vec3 q_key, vec3 q_w, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec3 q_h1 = fx_rgb2hsv(max(q_c, vec3(0.0)));
    vec3 q_h2 = fx_rgb2hsv(max(q_key, vec3(0.0)));
    float q_dh = abs(fract(q_h1.x - q_h2.x + 0.5) - 0.5) * 2.0;
    if (q_m == 1) return length(vec3(q_dh * 1.4 * q_w.r, (q_h1.y - q_h2.y) * q_w.g, (q_h1.z - q_h2.z) * 0.7 * q_w.b));
    if (q_m == 2) {
        vec2 q_c1 = q_c.rg - vec2(q_c.b); vec2 q_c2 = q_key.rg - vec2(q_key.b);
        return length((q_c1 - q_c2) * q_w.rg);
    }
    if (q_m == 3) return q_dh * clamp(q_h1.y * 3.0, 0.0, 1.0) * q_w.r;
    if (q_m == 4) return length(vec3((fx_luma(q_c) - fx_luma(q_key)) * 0.6 * q_w.r,
                                     q_dh * q_h1.y * 1.6 * q_w.g, (q_h1.y - q_h2.y) * q_w.b));
    return length((q_c - q_key) * q_w);
}
vec4 b4_over(vec4 q_fg, vec4 q_bg, float q_blendMode, float q_opacity) {
    float q_a = clamp(q_fg.a * q_opacity, 0.0, 1.0);
    vec3 q_mixed = mix(q_fg.rgb, fx_blend(q_bg.rgb, q_fg.rgb, q_blendMode), clamp(q_bg.a, 0.0, 1.0));
    vec3 q_rgb = q_mixed * q_a + q_bg.rgb * q_bg.a * (1.0 - q_a);
    float q_outA = q_a + q_bg.a * (1.0 - q_a);
    return vec4(q_outA > 0.001 ? q_rgb / q_outA : q_rgb, q_outA);
}
float b4_shapeMask(vec2 q_uv, vec2 q_center, float q_radius, float q_feather,
                   float q_aspect, float q_shape, float q_angle) {
    vec2 q_d = q_uv - q_center;
    q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    q_d = fx_rot(q_d, -q_angle);
    q_d.y /= max(q_aspect, 0.05);
    int q_s = int(floor(q_shape + 0.5));
    float q_dist;
    if (q_s == 1) q_dist = max(abs(q_d.x), abs(q_d.y)) * 1.4142;
    else if (q_s == 2) q_dist = length(q_d) + max(abs(q_d.x), abs(q_d.y)) * 0.35;
    else q_dist = length(q_d);
    float q_r = max(q_radius, 0.001);
    float q_fe = max(q_feather, 0.001);
    return 1.0 - smoothstep(q_r - q_fe, q_r + q_fe, q_dist);
}
float b4_segDist(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
float b4_roi(vec2 q_uv, vec2 q_tl, vec2 q_br, float q_blend, bool q_invert) {
    vec2 q_lo = min(q_tl, q_br); vec2 q_hi = max(q_tl, q_br);
    float q_fe = max(q_blend, 0.001);
    float q_k = smoothstep(q_lo.x - q_fe, q_lo.x + q_fe, q_uv.x)
              * (1.0 - smoothstep(q_hi.x - q_fe, q_hi.x + q_fe, q_uv.x))
              * smoothstep(q_lo.y - q_fe, q_lo.y + q_fe, q_uv.y)
              * (1.0 - smoothstep(q_hi.y - q_fe, q_hi.y + q_fe, q_uv.y));
    return q_invert ? 1.0 - q_k : q_k;
}
// Skin-tone likelihood (classical YCbCr-style rule in sRGB space).
float b4_skin(vec3 q_lin) {
    vec3 q_c = fx_srgb(q_lin);
    float q_y = 0.299 * q_c.r + 0.587 * q_c.g + 0.114 * q_c.b;
    float q_cb = 0.564 * (q_c.b - q_y) + 0.5;
    float q_cr = 0.713 * (q_c.r - q_y) + 0.5;
    float q_d = length(vec2((q_cb - 0.42) * 1.6, (q_cr - 0.60) * 1.9));
    float q_rule = step(q_c.g, q_c.r) * step(q_c.b, q_c.g + 0.06)
                 * smoothstep(0.08, 0.22, q_c.r) * (1.0 - smoothstep(0.92, 1.0, q_c.r));
    return clamp((1.0 - smoothstep(0.10, 0.30, q_d)) * (0.35 + 0.65 * q_rule), 0.0, 1.0);
}
// Classical depth estimate: focus (local detail), vertical position,
// centre prior, luma/saturation cues. 1 = near. NOT an ML model.
float b4_depthEst(vec2 q_uv, float q_focusW, float q_vertW, float q_lumaW,
                  float q_satW, float q_blurR, float q_centerW) {
    vec4 q_s = b4_src(q_uv);
    vec4 q_b = b4_blur(q_uv, max(q_blurR, 2.0));
    float q_focus = clamp(length(q_s.rgb - q_b.rgb) * 4.0, 0.0, 1.0);
    float q_vert = clamp(q_uv.y, 0.0, 1.0);
    vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_center = clamp(1.0 - length(q_d) * 1.5, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    float q_luma = clamp(fx_luma(q_s.rgb) * 1.6, 0.0, 1.0);
    float q_wsum = max(q_focusW + q_vertW + q_lumaW + q_satW + q_centerW, 0.001);
    float q_depth = (q_focus * q_focusW + q_vert * q_vertW + q_luma * q_lumaW
                   + q_hsv.y * q_satW + q_center * q_centerW) / q_wsum;
    return clamp(q_depth * q_s.a + q_depth * (1.0 - q_s.a) * 0.4, 0.0, 1.0);
}
float b4_matteTools(vec2 q_uv, float q_a, bool q_enable, float q_feather,
                    float q_bias, float q_choke, float q_dilation,
                    float q_postBlur, bool q_invert) {
    if (!q_enable) return q_invert ? 1.0 - q_a : q_a;
    float q_v = q_a;
    if (abs(q_choke) > 0.25) {
        float q_morph = b4_ringAlpha(q_uv, abs(q_choke), q_choke > 0.0);
        q_v = mix(q_v, q_morph, clamp(abs(q_choke) / (abs(q_choke) + 2.0), 0.0, 0.92) * step(0.001, q_a + q_morph));
        q_v = q_choke > 0.0 ? min(q_v, q_a + 0.001) : max(q_v, q_a - 0.001);
        if (q_choke < 0.0) q_v = max(q_v, q_morph * clamp(abs(q_choke) / 8.0, 0.0, 1.0));
    }
    if (abs(q_dilation) > 0.25) {
        float q_morph = b4_ringAlpha(q_uv, abs(q_dilation), q_dilation > 0.0);
        q_v = q_dilation > 0.0 ? min(q_v, mix(q_v, q_morph, 0.8)) : max(q_v, mix(q_v, q_morph, 0.8));
    }
    if (q_feather > 0.25) {
        float q_bl = b4_alphaBlur(q_uv, q_feather);
        float q_biasK = clamp(0.5 + q_bias * 0.5, 0.0, 1.0);
        q_v = mix(q_v, q_bl, q_biasK);
    }
    if (q_postBlur > 0.25) q_v = mix(q_v, b4_alphaBlur(q_uv, q_postBlur), 0.65);
    q_v = clamp(q_v, 0.0, 1.0);
    return q_invert ? 1.0 - q_v : q_v;
}
vec4 b4_outputMode(vec4 q_src, float q_matte, float q_mode, vec3 q_overlay) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return vec4(vec3(q_matte), 1.0);
    if (q_m == 1) return vec4(mix(q_src.rgb, q_overlay, q_matte * 0.65), max(q_src.a, q_matte));
    if (q_m == 2) return vec4(q_src.rgb, q_matte);
    if (q_m == 3) return vec4(q_src.rgb, q_src.a * q_matte);
    if (q_m == 4) return vec4(q_src.rgb, 1.0 - (1.0 - q_src.a) * (1.0 - q_matte));
    return vec4(q_src.rgb, q_src.a * (1.0 - q_matte));
}
vec3 b4_grain(vec3 q_c, vec2 q_uv, float q_amt, float q_size, float q_seed) {
    if (q_amt < 0.001) return q_c;
    vec2 q_gp = floor(fx_px(q_uv) / max(q_size, 0.5));
    float q_n = fx_hash(q_gp + q_seed * 17.31 + floor(aurea.time.y) * 3.7) - 0.5;
    return max(q_c + vec3(q_n * q_amt * 0.3), vec3(0.0));
}


// ---- Auto key (one-click defaults) ----
// Border dominant-chroma screen estimate: 16 perimeter samples weighted by
// green/blue excess over the other channels. Confidence scales with how
// much of the border is a green/blue screen; with no such screen (white,
// black or busy background) the manual colour is kept, so manual pickers
// remain an optional refinement rather than a required first step.
vec3 ak_border_screen(vec3 q_manual, out float q_conf) {
    vec3 q_sum = vec3(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = 0.08 + 0.28 * float(q_i - (q_i / 4) * 4);
        vec2 q_p = q_i < 4 ? vec2(q_t, 0.035)
                 : q_i < 8 ? vec2(q_t, 0.965)
                 : q_i < 12 ? vec2(0.035, q_t) : vec2(0.965, q_t);
        vec4 q_s = fx_straight(fx_src(aurea_uv_from_layer(q_p)));
        float q_ex = max(q_s.g - max(q_s.r, q_s.b),
                         q_s.b - max(q_s.r, q_s.g));
        float q_w = smoothstep(0.015, 0.16, q_ex)
                  * clamp(q_s.a, 0.0, 1.0);
        q_sum += q_s.rgb * q_w; q_wsum += q_w;
    }
    q_conf = clamp(q_wsum / 7.0, 0.0, 1.0);
    if (q_wsum < 0.35) return q_manual;
    return mix(q_manual, q_sum / q_wsum, q_conf);
}

// Auto clip black/white: matte histogram approx from a 4x4 grid of
// screen-distance matte values. Clip points come from the low/high
// cluster means, blended 30% toward the manual clip settings so those
// controls still refine the result when Auto Clip is on.
void ak_auto_levels(vec3 q_screen, float q_manLo, float q_manHi,
                    out float q_lo, out float q_hi) {
    float q_lowSum = 0.0; float q_lowN = 0.0;
    float q_highSum = 0.0; float q_highN = 0.0;
    for (int q_y = 0; q_y < 4; ++q_y)
    for (int q_x = 0; q_x < 4; ++q_x) {
        vec2 q_p = (vec2(float(q_x), float(q_y)) + 0.5) * 0.25;
        vec3 q_c = fx_straight(fx_src(aurea_uv_from_layer(q_p))).rgb;
        float q_m = smoothstep(0.07, 0.52, length(q_c - q_screen));
        if (q_m < 0.4) { q_lowSum += q_m; q_lowN += 1.0; }
        else if (q_m > 0.6) { q_highSum += q_m; q_highN += 1.0; }
    }
    float q_aLo = q_lowN > 1.5
        ? clamp(q_lowSum / q_lowN + 0.05, 0.02, 0.24) : q_manLo;
    float q_aHi = q_highN > 1.5
        ? clamp(q_highSum / q_highN - 0.05, 0.76, 0.98) : q_manHi;
    q_lo = clamp(mix(q_aLo, q_manLo, 0.3), 0.0, 0.45);
    q_hi = clamp(mix(q_aHi, q_manHi, 0.3), q_lo + 0.25, 1.0);
}

vec4 b4_core(vec2 uv) {
    vec4 orig = b4_src(uv);
    vec4 bg = b4_layer(background, background_connected, uv, bgColor.rgb);
    vec2 fuv = fgPosition + (uv - fgPosition) / max(fgScale / 100.0, 0.05);
    vec4 src = b4_src(fuv);
    if (denoiseAmt > 0.01) {
        vec4 sm = b4_blur(fuv, denoiseRadius);
        float edge = clamp(length(src.rgb - sm.rgb) * 3.0, 0.0, 1.0);
        src.rgb = mix(src.rgb, sm.rgb, denoiseAmt / 100.0 * (1.0 - edge * 0.8));
    }
    vec3 key = keyColor.rgb;
    if (autoAnalyze > 0.5) {
        float akConf = 0.0;
        key = ak_border_screen(keyColor.rgb, akConf);
    }
    float dist = b4_keyDist(src.rgb, key, vec3(1.0, 1.15, 1.0), 4.0);
    float sim = (1.0 - keySensitivity / 100.0) * 0.55 + 0.08;
    float soft = max(keySoftness / 100.0 * 0.5, 0.004);
    float matte = smoothstep(sim - soft, sim + soft, dist);
    matte = mix(matte, smoothstep(0.35, 0.65, matte), bgCleanup / 100.0 * step(matte, 0.5));
    matte = mix(matte, smoothstep(0.35, 0.65, matte), fgCleanup / 100.0 * step(0.5, matte));
    if (hybridKey > 0.5) {
        float lumaKey = smoothstep(0.12, 0.5, fx_luma(src.rgb));
        matte = mix(matte, max(matte, lumaKey * matte), hybridAmt / 100.0);
    }
    float akLo = matteBlack / 100.0; float akHi = matteWhite / 100.0;
    if (autoClip > 0.5) ak_auto_levels(key, akLo, akHi, akLo, akHi);
    matte = b4_levels(matte, akLo, akHi, matteGamma);
    if (abs(matteChoke) > 0.25)
        matte = mix(matte, b4_ringAlpha(fuv, abs(matteChoke), matteChoke > 0.0) * 0.5 + matte * 0.5,
                    clamp(abs(matteChoke) / 16.0, 0.0, 0.6));
    if (matteBlur > 0.25) matte = mix(matte, b4_alphaBlur(fuv, matteBlur) * 0.5 + matte * 0.5, 0.5);
    matte = clamp(matte * src.a, 0.0, 1.0);
    float edge = b4_edgeBand(fuv, edgeWidth);
    float spillM = clamp(1.0 - dist * 2.4, 0.0, 1.0) * matte;
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) return vec4(vec3(matte), 1.0);
    if (vm == 3) return vec4(vec3(spillM), 1.0);
    if (vm == 4) return vec4(vec3(edge), 1.0);
    if (vm == 5) return orig;
    vec3 c = src.rgb;
    c = b4_despill(c, key, spillPrimary / 100.0, spillProtect / 100.0);
    c = mix(c, b4_despill(c, key, spillSecondary / 100.0, spillProtect / 200.0), spillM);
    vec3 interior = b4_blur(fuv, edgeWidth * 1.8).rgb;
    c = mix(c, interior, edge * edgeClean / 100.0 * 0.65);
    c = b4_grade(c, fgHue * 0.0174533, fgSaturation / 100.0, fgBrightness / 100.0,
                 fgContrast / 100.0, 1.0, 0.0);
    vec3 bgAvg = b4_layerBlur(background, background_connected, uv, 80.0, bgColor.rgb).rgb;
    c = mix(c, c * (bgAvg + 0.25) / (vec3(fx_luma(bgAvg)) + 0.25), colorLink / 100.0 * 0.5);
    vec3 edgeCol = b4_grade(c, edgeHue * 0.0174533, edgeSaturation / 100.0,
                            edgeBrightness / 100.0, 0.0, 1.0, 0.0);
    c = mix(c, edgeCol, edge);
    if (vm == 2) return vec4(max(c, vec3(0.0)), matte);
    if (wrapEnable > 0.5) {
        float inner = clamp(matte - b4_alphaBlur(fuv, max(wrapWidth, 1.0)), 0.0, 1.0);
        vec3 wrap = b4_layerBlur(background, background_connected, uv,
                                 max(wrapSoftness, 1.0), bgColor.rgb).rgb;
        c = mix(c, wrap * (1.0 + wrapLightness / 100.0), clamp(inner * 2.0, 0.0, 1.0) * 0.75);
    }
    if (wrapSpillEnable > 0.5) {
        vec3 wrap = b4_layerBlur(background, background_connected, uv, 24.0, bgColor.rgb).rgb;
        c = mix(c, wrap, spillM * wrapSpillAmt / 100.0 * 0.6);
    }
    vec4 comp = b4_over(vec4(max(c, vec3(0.0)), matte * fgOpacity / 100.0), bg, 0.0, 1.0);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(comp.rgb, orig.rgb, mo), mix(comp.a, orig.a, mo));
}

// ---- extension pipeline wrapping b4_core (neutral defaults) ----
float b4x_matte(vec2 q_uv, vec4 q_orig) {
    int q_m = int(floor(xMatteMode + 0.5));
    float q_k = 1.0;
    if (q_m == 1) {
        vec2 q_d = q_uv - xMatteCenter;
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_r = length(q_d) * 2.0;
        float q_rad = xMatteRadius / 100.0;
        float q_fe = max(xMatteFeather / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_rad - q_fe, q_rad + q_fe, q_r);
    } else if (q_m == 2) {
        float q_l = fx_luma(q_orig.rgb);
        float q_lo = xMatteLumaLo / 100.0; float q_hi = xMatteLumaHi / 100.0;
        float q_fe = max(xMatteFeather / 200.0, 0.001);
        q_k = smoothstep(q_lo - q_fe, q_lo + q_fe, q_l) * (1.0 - smoothstep(q_hi - q_fe, q_hi + q_fe, q_l));
    } else if (q_m == 3) {
        float q_d = distance(q_orig.rgb, xMatteChroma.rgb);
        float q_tol = xMatteChromaTol / 100.0;
        float q_soft = max(xMatteChromaSoft / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_tol, q_tol + q_soft, q_d);
    } else if (q_m == 4) {
        if (xMatteLayer_connected) {
            vec4 q_ml = textureLod(xMatteLayer, q_uv, 0.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    }
    if (xMatteInvert > 0.5 && q_m != 0) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec3 b4x_hueRanges(vec3 q_c) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_h = q_hsv.x * 360.0;
    float q_shifts[6];
    q_shifts[0] = xHueReds; q_shifts[1] = xHueYellows; q_shifts[2] = xHueGreens;
    q_shifts[3] = xHueCyans; q_shifts[4] = xHueBlues; q_shifts[5] = xHueMagentas;
    float q_sats[6];
    q_sats[0] = xSatReds; q_sats[1] = xSatYellows; q_sats[2] = xSatGreens;
    q_sats[3] = xSatCyans; q_sats[4] = xSatBlues; q_sats[5] = xSatMagentas;
    float q_shift = 0.0; float q_sat = 0.0; float q_wsum = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_center = float(q_i) * 60.0;
        float q_d = abs(mod(q_h - q_center + 180.0, 360.0) - 180.0);
        float q_w = clamp(1.0 - q_d / max(xHueWidth, 1.0), 0.0, 1.0);
        q_w = q_w * q_w * (3.0 - 2.0 * q_w) * clamp(q_hsv.y * 3.0, 0.0, 1.0);
        q_shift += q_shifts[q_i] * q_w; q_sat += q_sats[q_i] * q_w; q_wsum += q_w;
    }
    if (q_wsum > 0.001) { q_shift /= max(q_wsum, 1.0); q_sat /= max(q_wsum, 1.0); }
    q_hsv.x = fract(q_hsv.x + q_shift / 360.0);
    q_hsv.y = clamp(q_hsv.y * (1.0 + q_sat / 100.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    vec2 q_d = fx_px(uv - xAnchor);
    if (xXformShow > 0.5 && xFlipX > 0.5) q_d.x = -q_d.x;
    if (xXformShow > 0.5 && xFlipY > 0.5) q_d.y = -q_d.y;
    q_d = xXformShow > 0.5 ? fx_rot(q_d, -xRotate) / max(xScale / 100.0, 0.01) : q_d;
    q_tuv = xAnchor + fx_uv(q_d) - (xXformShow > 0.5 ? fx_uv(vec2(xOffsetX, xOffsetY)) : vec2(0.0));
    int q_em = int(floor(xEdgeMode + 0.5));
    if (xOutShow > 0.5) {
        if (q_em == 1) q_tuv = clamp(q_tuv, vec2(0.001), vec2(0.999));
        else if (q_em == 2) q_tuv = fract(q_tuv);
        else if (q_em == 3) { vec2 q_w = mod(q_tuv, vec2(2.0)); q_tuv = mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    }
    vec4 q_col = b4_core(q_tuv);
    vec4 q_orig = b4_src(uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    float q_matte = xMatteShow > 0.5 ? b4x_matte(uv, q_orig) : 1.0;
    if (xOutShow > 0.5 && xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
    vec3 q_preGrade = q_c;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGammaR, 0.05), 1.0 / max(xGammaG, 0.05), 1.0 / max(xGammaB, 0.05)));
    q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLiftR, xLiftG, xLiftB);
    q_c.r *= 1.0 + xTemp / 200.0; q_c.b *= 1.0 - xTemp / 200.0;
    q_c.g *= 1.0 + xTint / 200.0; q_c.r *= 1.0 - xTint / 400.0; q_c.b *= 1.0 - xTint / 400.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
    float q_l0 = fx_luma(max(q_c, vec3(0.0)));
    q_c = max(mix(vec3(q_l0), q_c, 1.0 + xSaturation / 100.0), vec3(0.0));
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(fx_luma(q_c)), q_c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    if (xGradeShow < 0.5) q_c = q_preGrade;
    if (xHueShow > 0.5) q_c = b4x_hueRanges(max(q_c, vec3(0.0)));
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01)) {
        vec3 q_blur = b4_blur(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 50.0)).rgb;
        vec3 q_hp = q_orig.rgb - q_blur;
        float q_gate = smoothstep(xDetailThresh / 100.0, xDetailThresh / 100.0 + 0.05, length(q_hp));
        q_c += q_hp * (xDetailAmt / 100.0) * q_gate * (1.0 - xEdgeProtect / 200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2;
    }
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_blur = b4_blur(uv, xGlowRadius).rgb;
        float q_k = smoothstep(xGlowThresh / 100.0, xGlowThresh / 100.0 + max(xGlowSoft / 100.0, 0.01), fx_luma(q_blur));
        vec3 q_glow = mix(q_blur * q_k, q_blur * q_k * xGlowColor.rgb * 2.0, xGlowTintAmt / 100.0);
        q_c += q_glow * (xGlowAmt / 100.0);
        q_a = clamp(q_a + q_k * (xGlowAmt / 200.0), 0.0, 1.0);
    }
    float q_time = aurea.time.x * xAnimSpeed + xAnimPhase;
    float q_pulse = 1.0 + (xAnimShow > 0.5 ? xPulseAmt / 100.0 : 0.0) * 0.5
                  * sin(q_time * xPulseSpeed * 6.2831853 + float(xSeed));
    float q_mixk = clamp(q_matte * q_pulse, 0.0, 1.0);
    q_c = mix(q_orig.rgb, max(q_c, vec3(0.0)), q_mixk);
    q_a = mix(q_orig.a, q_a, q_mixk);
    vec3 q_blended = fx_blend(q_orig.rgb, max(q_c, vec3(0.0)), xBlendMode);
    q_c = mix(q_c, q_blended, xOutShow > 0.5 ? xBlendAmt / 100.0 * step(0.5, xBlendMode) : 0.0);
    float q_mo = xOutShow > 0.5 ? clamp(xMixOriginal / 100.0, 0.0, 1.0) : 0.0;
    q_c = mix(max(q_c, vec3(0.0)), q_orig.rgb, q_mo);
    q_a = mix(q_a, q_orig.a, q_mo);
    if (xOutShow > 0.5) q_a = clamp(q_a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    int q_cm = int(floor(xCompareMode + 0.5));
    if (q_cm == 1) { float q_s = step(xComparePos / 100.0, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(xComparePos / 100.0 - 0.002, xComparePos / 100.0 + 0.002, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    return fx_out(vec4(max(q_c, vec3(0.0)), q_a));
}
