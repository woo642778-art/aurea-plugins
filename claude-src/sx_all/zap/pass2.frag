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

// ---- Sapphire rebuild common helpers (own maths) ----
float sx_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 sx_sat(vec3 q_c, float q_amt) {
    float q_l = sx_lum(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int sx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 sx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
// Anisotropic golden-disc blur of a sampler; radius in layer px, aspect xy.
vec4 sx_blur_aniso(sampler2D q_s, vec2 q_uv, vec2 q_radius_px, int q_taps) {
    if (max(q_radius_px.x, q_radius_px.y) < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_radius_px;
        float q_w = exp(-2.4 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Directional (line) blur of a sampler along unit dir, half-length px.
vec4 sx_blur_dir(sampler2D q_s, vec2 q_uv, vec2 q_dir, float q_len_px, int q_taps) {
    if (q_len_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1)) * 2.0 - 1.0;
        float q_w = exp(-2.0 * q_t * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_dir * q_t * q_len_px), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Sapphire-style threshold extraction: keep amount above threshold (per channel,
// threshold add colour shifts the threshold per channel), soft knee.
vec3 sx_thresh(vec3 q_c, float q_thr, vec3 q_add, float q_soft) {
    vec3 q_t = vec3(q_thr) + q_add;
    vec3 q_k = smoothstep(q_t, q_t + max(q_soft, 0.001), q_c);
    return max(q_c - q_t, vec3(0.0)) * q_k;
}
// Sobel edge magnitude + direction on source luma; q_step in px.
vec3 sx_edge(vec2 q_uv, float q_step_px) {
    vec2 q_e = fx_uv(vec2(q_step_px));
    float q_tl = sx_lum(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = sx_lum(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = sx_lum(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = sx_lum(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = sx_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = sx_lum(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = sx_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = sx_lum(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    vec2 q_g = vec2(q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl,
                    q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr);
    return vec3(length(q_g), q_g);
}
float sx_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_amp * fx_noise(q_p);
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec2(17.3, 9.1);
        q_amp *= 0.5;
    }
    return q_v / max(q_norm, 1e-5);
}
vec4 sx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    q_c *= finBrightness;
    q_c = max((q_c - 0.18) * finContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, finSaturation);
    if (abs(finHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_c);
        q_hsv.x = fract(q_hsv.x + finHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = pow(q_c, vec3(1.0 / max(finGamma, 0.05)));
    q_c *= vec3(1.0 + finTemp * 0.25, 1.0 - finTint * 0.18, 1.0 - finTemp * 0.25);
    q_c = mix(q_c, vec3(sx_lum(q_c) * 0.85 + 0.08), finFade / 100.0);
    if (finGrain > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(finGrainSize, 0.1));
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_g * (finGrain / 100.0) * 0.35;
    }
    if (finVignette > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(1.0, 1.0 - max(finVigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, finVignette / 100.0);
    }
    vec3 q_blended = fx_blend(max(q_orig.rgb, vec3(0.0)), max(q_c, vec3(0.0)), finBlend);
    float q_a = mix(q_orig.a, q_res.a, finOpacity / 100.0);
    vec3 q_rgb = mix(max(q_orig.rgb, vec3(0.0)), q_blended, finOpacity / 100.0);
    return fx_out(vec4(q_rgb, q_a));
}

float q_asp() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 q_p(vec2 q_uv) { return vec2((q_uv.x - 0.5) * q_asp(), q_uv.y - 0.5); }
vec2 q_pt(vec2 q_v) { return vec2((q_v.x - 0.5) * q_asp(), q_v.y - 0.5); }
vec3 q_huesat(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_hue);
    q_hsv.y = clamp(q_hsv.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
float q_soft01(float q_x) { q_x = clamp(q_x, 0.0, 1.0); return q_x * q_x * (3.0 - 2.0 * q_x); }

float q_matte_fac(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_o = fx_uv(vec2(blurMatte * 60.0));
    vec4 q_m = textureLod(matteLayer, aurea_layer_uv(q_uv), 0.0) * 0.4
        + textureLod(matteLayer, aurea_layer_uv(q_uv + vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv - vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv + vec2(0.0, q_o.y)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv - vec2(0.0, q_o.y)), 0.0) * 0.15;
    vec4 q_s = fx_straight(q_m);
    float q_v = (matteUse > 0.5) ? q_s.a : sx_lum(q_s.rgb) * q_s.a;
    return (invertMatte > 0.5) ? 1.0 - clamp(q_v, 0.0, 1.0) : clamp(q_v, 0.0, 1.0);
}

float q_noise1(float q_x, float q_seed) {
    float q_i = floor(q_x); float q_f = fract(q_x);
    float q_a = fx_hash(vec2(q_i, q_seed));
    float q_b = fx_hash(vec2(q_i + 1.0, q_seed));
    return mix(q_a, q_b, q_f * q_f * (3.0 - 2.0 * q_f)) * 2.0 - 1.0;
}
vec2 q_xform(vec2 q_v) {
    vec2 q_c = q_pt(q_v);
    if (mode > 0.5) {
        q_c.x *= cos(radians(swivelZap)) * 0.7 + 0.3;
        q_c.y *= cos(radians(tiltZap)) * 0.7 + 0.3;
        q_c *= 1.0 + cameraZoom * 0.35;
    }
    return q_c;
}
vec2 q_ctrl(float q_i, float q_bolt) {
    vec2 q_start = startPoint;
    vec2 q_end = endPoint;
    float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
    if (wiggleStart > 0.001) {
        q_start += (vec2(fx_hash(vec2(q_step, 1.3 + q_bolt)), fx_hash(vec2(q_step, 8.1 + q_bolt))) - 0.5)
                   * wiggleStart * 0.25;
    }
    if (varyEndpoint > 0.001 && q_bolt > 0.5) {
        q_end += (vec2(fx_hash(vec2(q_bolt * 7.0, randSeed * 50.0)),
                       fx_hash(vec2(q_bolt * 13.0, randSeed * 31.0))) - 0.5) * varyEndpoint * 0.4;
    }
    if (q_i < 0.5) return q_xform(q_start);
    if (q_i > 4.5) return q_xform(q_end);
    if (q_i < 1.5) return q_xform((cp1Enable > 0.5) ? cp1 : mix(q_start, q_end, 0.2));
    if (q_i < 2.5) return q_xform((cp2Enable > 0.5) ? cp2 : mix(q_start, q_end, 0.4));
    if (q_i < 3.5) return q_xform((cp3Enable > 0.5) ? cp3 : mix(q_start, q_end, 0.6));
    return q_xform((cp4Enable > 0.5) ? cp4 : mix(q_start, q_end, 0.8));
}
vec2 q_path(float q_t, float q_bolt) {
    float q_seg = clamp(q_t, 0.0, 0.9999) * 5.0;
    float q_i = floor(q_seg);
    float q_f = q_seg - q_i;
    vec2 q_p0 = q_ctrl(max(q_i - 1.0, 0.0), q_bolt);
    vec2 q_p1 = q_ctrl(q_i, q_bolt);
    vec2 q_p2 = q_ctrl(min(q_i + 1.0, 5.0), q_bolt);
    vec2 q_p3 = q_ctrl(min(q_i + 2.0, 5.0), q_bolt);
    vec2 q_cr = 0.5 * ((2.0 * q_p1) + (-q_p0 + q_p2) * q_f
        + (2.0 * q_p0 - 5.0 * q_p1 + 4.0 * q_p2 - q_p3) * q_f * q_f
        + (-q_p0 + 3.0 * q_p1 - 3.0 * q_p2 + q_p3) * q_f * q_f * q_f);
    vec2 q_straight = mix(q_ctrl(0.0, q_bolt), q_ctrl(5.0, q_bolt), q_t);
    return mix(q_straight, q_cr, clamp(curveAmp * 2.0, 0.0, 1.0));
}
vec2 q_bolt_point(float q_t, float q_bolt) {
    vec2 q_base = q_path(q_t, q_bolt);
    vec2 q_tan = normalize(q_path(min(q_t + 0.02, 1.0), q_bolt) - q_path(max(q_t - 0.02, 0.0), q_bolt) + vec2(1e-5));
    vec2 q_perp = vec2(-q_tan.y, q_tan.x);
    float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
    float q_seed = randSeed * 91.0 + q_bolt * 17.31 + q_step * 0.731;
    float q_env = sin(clamp(q_t, 0.0, 1.0) * 3.14159);
    float q_disp = q_noise1(q_t * 3.0, q_seed) * 0.055
                 + q_noise1(q_t * 7.0, q_seed + 4.7) * 0.028
                 + q_noise1(q_t * 15.0, q_seed + 9.2) * 0.013
                 + q_noise1(q_t * 31.0, q_seed + 15.9) * 0.006;
    return q_base + q_perp * q_disp * wrinkleAmp * (0.25 + 0.75 * q_env);
}
float q_seg_dist(vec2 q_pos, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_pa = q_pos - q_a; vec2 q_ba = q_b - q_a;
    q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-8), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec2 q_bolt_field(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv);
    float q_best = 1e5; float q_best_t = 0.0; float q_branch_best = 1e5;
    int q_nbolts = int(floor(float(bolts) + 0.5));
    for (int q_b = 0; q_b < 8; ++q_b) {
        if (q_b >= q_nbolts) break;
        float q_bolt = float(q_b);
        vec2 q_prev = q_bolt_point(0.0, q_bolt);
        for (int q_i = 1; q_i <= 20; ++q_i) {
            float q_t = float(q_i) / 20.0;
            vec2 q_cur = q_bolt_point(q_t, q_bolt);
            float q_h;
            float q_d = q_seg_dist(q_pos, q_prev, q_cur, q_h);
            if (q_d < q_best) { q_best = q_d; q_best_t = mix(float(q_i - 1) / 20.0, q_t, q_h); }
            q_prev = q_cur;
        }
        int q_nbranch = int(clamp(floor(branchiness * 3.0 + 0.5), 0.0, 10.0));
        float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
        for (int q_br = 0; q_br < 10; ++q_br) {
            if (q_br >= q_nbranch) break;
            float q_fb = float(q_br);
            float q_bt = 0.08 + 0.84 * fx_hash(vec2(q_fb * 3.7 + q_bolt * 11.0, randSeed * 43.0 + q_step * 0.37));
            vec2 q_origin = q_bolt_point(q_bt, q_bolt);
            vec2 q_tan = normalize(q_bolt_point(min(q_bt + 0.03, 1.0), q_bolt) - q_origin + vec2(1e-5));
            float q_side = (fx_hash(vec2(q_fb * 9.1, randSeed * 67.0 + q_step)) > 0.5) ? 1.0 : -1.0;
            float q_ang = radians(branchAngle) * q_side
                        * (0.45 + 0.55 * fx_hash(vec2(q_fb * 5.3, randSeed * 29.0)));
            vec2 q_dir = fx_rot(q_tan, q_ang);
            float q_blen = branchLength * 0.34 * (0.5 + fx_hash(vec2(q_fb * 7.9, randSeed * 53.0)));
            vec2 q_bp = q_origin;
            for (int q_s = 1; q_s <= 3; ++q_s) {
                float q_sf = float(q_s) / 3.0;
                vec2 q_bcur = q_origin + q_dir * q_blen * q_sf
                    + vec2(-q_dir.y, q_dir.x) * q_noise1(q_sf * 4.0 + q_fb * 3.0,
                          randSeed * 71.0 + q_step * 0.53 + q_bolt) * 0.02 * wrinkleAmp * q_sf;
                float q_h2;
                float q_d2 = q_seg_dist(q_pos, q_bp, q_bcur, q_h2);
                q_branch_best = min(q_branch_best, q_d2 + q_sf * 0.004);
                q_bp = q_bcur;
            }
        }
    }
    return vec2(min(q_best, q_branch_best * 1.15), q_best_t);
}
float q_bolt_intensity(vec2 q_uv, out float q_t_out) {
    vec2 q_f = q_bolt_field(q_uv);
    q_t_out = q_f.y;
    float q_crop = smoothstep(startOffset - 0.02, startOffset + 0.03 + glowFade * 0.05, q_f.y)
                 * (1.0 - smoothstep(startOffset + boltLength - 0.03 - glowFade * 0.05,
                                     startOffset + boltLength + 0.02, q_f.y));
    float q_taper = 1.0 - endPointiness * smoothstep(0.45, 1.0, q_f.y) * 0.85;
    float q_wvar = 1.0 + varyWidth * q_noise1(q_f.y * 9.0, randSeed * 37.0) * 0.8;
    float q_w = max(boltWidth * 0.055 * q_taper * q_wvar, 0.0006);
    float q_core = exp(-q_f.x * q_f.x / (q_w * q_w));
    float q_halo = exp(-q_f.x / (q_w * 7.0)) * 0.32;
    float q_atmo = 0.0;
    if (atmoAmp > 0.001) {
        q_atmo = atmoAmp * exp(-q_f.x * 7.0)
               * sx_fbm(q_p(q_uv) * atmoFreq * 2.5 + vec2(aurea.time.x * atmoSpeed * 0.2, 0.0), 4);
    }
    return (q_core + q_halo + q_atmo * 0.5) * q_crop * zapBright;
}

vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    float q_t;
    float q_core_i = q_bolt_intensity(q_uv, q_t) * q_matte_fac(q_uv);
    float q_base_rad = glowWidth * min(aurea.region.z, aurea.region.w) * 0.30;
    vec3 q_glow;
    vec3 q_blur_r = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthRed, 1.0)), 16).rgb;
    vec3 q_blur_g = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthGrn, 1.0)), 16).rgb;
    vec3 q_blur_b = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthBlue, 1.0)), 16).rgb;
    q_glow = vec3(q_blur_r.r, q_blur_g.g, q_blur_b.b);
    vec3 q_bolt = zapColor.rgb * q_core_i * 1.5
                + glowColor.rgb * q_glow * glowBright * 0.55;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    if (q_comb == 1) q_res = q_bg_rgb + q_bolt;
    else if (q_comb == 2) q_res = q_bolt;
    else q_res = q_bg_rgb + q_bolt - q_bg_rgb * clamp(q_bolt, vec3(0.0), vec3(1.0));
    if (showMode > 0.5) q_res = vec3(q_t) * (0.25 + q_core_i);
    float q_alpha = clamp(q_bg.a + clamp(q_core_i, 0.0, 1.0) * affectAlpha * 0.7, 0.0, 1.0);
    if (opacityMode < 0.5) q_alpha = 1.0;
    if (q_comb == 2 && opacityMode > 0.5) q_alpha = clamp(q_core_i * affectAlpha, 0.0, 1.0);
    return sx_finish(vec4(max(q_res, vec3(0.0)), q_alpha), q_bg, q_uv);
}

// Finishing via sx_finish: finBrightness finContrast finSaturation finHue finGamma finTemp finTint finFade finGrain finGrainSize finVignette finVigSoft finBlend finOpacity
