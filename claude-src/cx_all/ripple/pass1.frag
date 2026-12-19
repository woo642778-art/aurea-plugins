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

float cx_time() { return aurea.time.x; }
int cx_taps() { return 48; }
vec2 cx_edge_uv(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    if (q_m == 5) { float q_mx = max(q_c.r, max(q_c.g, q_c.b)); float q_mn = min(q_c.r, min(q_c.g, q_c.b)); return q_mx - q_mn; }
    return fx_luma(q_c.rgb);
}
vec4 cx_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Edge-preserving smoothing (bilateral over golden disc).
vec4 cx_smooth(vec2 q_uv, float q_radius, float q_range) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_c0 = cx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec4 q_s = cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)));
        float q_d = length(q_s.rgb - q_c0.rgb) + abs(q_s.a - q_c0.a);
        float q_wt = exp(-2.2 * q_t) * exp(-q_d * q_d / max(q_range * q_range, 1e-5));
        q_sum += q_s * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Sobel edge magnitude (luma) at px offset scale.
float cx_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(cx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(cx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(cx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(cx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(cx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(cx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    float q_gx = (q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl);
    float q_gy = (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr);
    return length(vec2(q_gx, q_gy));
}
vec2 cx_grad(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_x = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb) - fx_luma(cx_src(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_y = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb) - fx_luma(cx_src(q_uv - vec2(0.0, q_e.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 cx_posterize(vec3 q_c, float q_levels) {
    float q_n = max(q_levels, 2.0);
    return floor(clamp(q_c, 0.0, 1.0) * (q_n - 1.0) + 0.5) / (q_n - 1.0);
}
float cx_grain(vec2 q_uv, float q_size, float q_frame) {
    vec2 q_p = floor(fx_px(q_uv) / max(q_size, 0.5));
    return fx_hash(q_p + vec2(seed * 17.31 + q_frame * 91.7, seed * 3.97 - q_frame * 57.3)) * 2.0 - 1.0;
}
vec4 cx_finish(vec2 q_uv, vec4 q_col) {
    vec4 q_orig = cx_straight(q_uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}


float cx_wave(float q_phase) {
    int ws = int(floor(waveShape + 0.5));
    if (ws == 1) return pow(0.5 + 0.5 * sin(q_phase), 2.6) * 2.0 - 1.0;
    if (ws == 2) return tanh(sin(q_phase) * 2.4);
    if (ws == 3) return fract(q_phase / 6.2831853) * 2.0 - 1.0;
    if (ws == 4) return sign(sin(q_phase)) * sqrt(abs(sin(q_phase)));
    if (ws == 5) return max(sin(q_phase), 0.0) * 2.0 - 0.6;
    if (ws == 6) return -sign(sin(q_phase)) * sqrt(abs(sin(q_phase)));
    if (ws == 7) return abs(sin(q_phase * 0.5)) * 2.0 - 1.0;
    if (ws >= 8) return sin(q_phase + sin(q_phase * 0.37 + float(ws)) * 1.3);
    return sin(q_phase);
}
vec2 cx_ripple_off(vec2 uv, vec2 ctr, float phaseOff, float t, out float height) {
    vec2 d = uv - ctr;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d.x /= max(aspect, 0.05);
    float distPx = length(d) * aurea.region.w;
    float rNorm = length(d) * 2.0 / max(radius / 100.0, 0.05);
    float fall = exp(-rNorm * mix(0.15, 2.4, decay / 100.0)) * smoothstep(1.45, 1.45 - edgeSoftness / 100.0 * 0.7, rNorm);
    float q_ph = distPx / max(wavelength, 2.0) * 6.2831853 - t * waveSpeed * 4.4 + phaseOff + radians(phase);
    height = cx_wave(q_ph) * fall;
    vec2 dir = length(d) > 0.0001 ? normalize(d) : vec2(0.0);
    dir.x *= max(aspect, 0.05);
    dir.x /= aurea.region.z / max(aurea.region.w, 1.0);
    return dir * height * amplitude;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.35 * sin(t * pulseSpeed * 6.2831853);
    float h1; vec2 off = cx_ripple_off(uv, ctr, 0.0, t, h1) * pulse;
    float height = h1;
    if (secondSourceAmt > 0.01) {
        float h2; vec2 off2 = cx_ripple_off(uv, secondCenter, radians(secondPhase), t, h2);
        off += off2 * (secondSourceAmt / 100.0);
        height += h2 * (secondSourceAmt / 100.0);
    }
    if (noiseWarp > 0.01) {
        vec2 nOff = vec2(fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(t * 0.16, seed), 3),
                         fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(37.0 - t * 0.12, seed), 3)) - 0.5;
        off += nOff * noiseWarp;
    }
    vec2 suv = uv + fx_uv(off * (0.35 + refraction / 100.0));
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(off + vec2(0.001)) * chromaAmt * abs(height));
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    col.rgb = mix(col.rgb, cx_straight(uv).rgb, detailKeep / 100.0 * 0.4);
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    float crest = smoothstep(0.35, 0.95, height);
    float trough = smoothstep(-0.35, -0.95, height);
    col.rgb += highlightColor.rgb * crest * (highlightAmt / 100.0) * 0.42;
    col.rgb *= 1.0 - trough * (shadowAmt / 100.0) * 0.55;
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    vec2 d = uv - ctr;
    float rNorm = length(d * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 2.0 / max(radius / 100.0, 0.05);
    float disc = smoothstep(1.5, 1.5 - edgeSoftness / 100.0 * 0.7, rNorm);
    col.rgb *= 1.0 - smoothstep(0.5, 1.45, rNorm) * (vignetteAmt / 100.0);
    col.rgb = mix(outsideColor.rgb, col.rgb, disc);
    float alpha = mix(outsideOpacity / 100.0, col.a, disc);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}
vec4 v3_core_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }

// ---- v3: original BCC controls + functional extensions ----
#define x3HslMagentaSat (0.0)
// ---- v3 extension sections (neutral defaults; toggles gate the work) ----
vec3 v3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 v3_hue(vec3 q_c, float q_deg) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0);
    return fx_hsv2rgb(q_h);
}
float v3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_luma(q_c.rgb);
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 7) return fx_rgb2hsv(max(q_c.rgb, vec3(0.0))).x;
    return 1.0;
}
vec2 v3_ext_uv(vec2 q_uv) {
    vec2 q_p = q_uv;
    if (x3ShowAnim > 0.5) q_p -= fx_uv(vec2(x3DriftX, x3DriftY) * aurea.time.x);
    if (x3ShowXform > 0.5) {
        vec2 q_d = q_p - x3XfAnchor;
        float q_ca = cos(-x3XfRotate); float q_sa = sin(-x3XfRotate);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x -= q_d.y * x3XfSkewX * 0.01; q_d.y -= q_d.x * x3XfSkewY * 0.01;
        q_d /= max(vec2(x3XfScaleX, x3XfScaleY) * 0.01, vec2(0.01)) * sign(vec2(x3XfScaleX, x3XfScaleY) + vec2(0.0001));
        q_p = x3XfAnchor + q_d - (x3XfOffset - vec2(0.5));
    }
    return q_p;
}
vec3 v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float v3_matte(vec2 q_uv, vec4 q_src) {
    float q_m = 1.0;
    if (x3MatteMode > 0.5) {
        float q_v = v3_chan(q_src, x3MatteMode);
        if (abs(x3MatteChoke) > 0.01 || x3MatteBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(abs(x3MatteChoke), x3MatteBlur), 16));
            q_v = mix(q_v, v3_chan(q_b, x3MatteMode), 0.75);
            q_v += x3MatteChoke * 0.004;
        }
        float q_s = max(x3MatteSoft * 0.01, 0.001);
        q_m = smoothstep(x3MatteThresh * 0.01 - q_s, x3MatteThresh * 0.01 + q_s, q_v);
        if (x3MatteInvert > 0.5) q_m = 1.0 - q_m;
        q_m = clamp(q_m * x3MatteGain * 0.01, 0.0, 1.0);
    }
    vec2 q_d = (q_uv - x3ShapeCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_r = vec2(x3ShapeWidth, x3ShapeHeight) * 0.005;
    float q_e = length(q_d / max(q_r, vec2(0.001)));
    float q_sh = 1.0 - smoothstep(1.0 - x3ShapeFeather * 0.01, 1.0, q_e);
    return clamp(q_m * q_sh, 0.0, 1.0);
}
vec4 v3_ext_apply(vec4 q_res, vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (x3ShowGrade > 0.5) {
        float q_l = fx_luma(q_c);
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0) / max(vec3(x3GammaR, x3GammaG, x3GammaB), vec3(0.05)));
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB)
            + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = v3_sat(q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Temp * 0.0016 + x3Tint * 0.0008, 1.0 - x3Tint * 0.0012,
                    1.0 - x3Temp * 0.0016 + x3Tint * 0.0008);
        q_c = mix(q_c, vec3(fx_luma(q_c)), x3MonoAmt * 0.01);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat);
        q_c = v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat);
        q_c = v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat);
        q_c = v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat);
        q_c = v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat);
        q_c = v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            float q_rad = x3SoftBlur > 0.01 ? x3SoftRadius : x3SharpenRadius;
            vec3 q_b = fx_straight(fx_blur_src(q_uv, q_rad, 20)).rgb;
            vec3 q_diff = q_src.rgb - q_b;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b, x3SoftBlur * 0.01);
        }
        if (x3CaAmt > 0.01) {
            vec2 q_off = fx_dir(x3CaAngle) * fx_uv(vec2(x3CaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt * 0.003, 0.0, 1.0));
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowAnim > 0.5) {
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853 + radians(x3PulsePhase));
        if (abs(x3HueCycle) > 0.01) q_c = v3_hue(q_c, x3HueCycle * aurea.time.x);
        if (x3StrobeAmt > 0.01) {
            float q_st = step(0.5, fract(aurea.time.x * x3StrobeSpeed));
            q_c *= 1.0 - x3StrobeAmt * 0.01 * q_st;
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMatte > 0.5) {
        float q_m = v3_matte(q_uv, q_src);
        q_c = mix(q_src.rgb, q_c, q_m);
        q_a = mix(q_src.a, q_a, q_m);
    }
    if (x3ShowXform > 0.5) {
        q_c = mix(q_src.rgb, q_c, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
        q_a = mix(q_src.a, q_a, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
    }
    if (x3ShowOutput > 0.5) {
        q_c = clamp((q_c - x3BlackPt) / max(x3WhitePt - x3BlackPt, 0.001), 0.0, 4.0);
        if (x3QuantMix > 0.01) {
            vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * x3QuantLevels) / max(x3QuantLevels - 1.0, 1.0);
            q_c = mix(q_c, q_q, x3QuantMix * 0.01);
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        int q_vm = int(floor(x3ViewMode + 0.5));
        if (q_vm == 1) { float q_m = v3_matte(q_uv, q_src); q_c = vec3(q_m); q_a = 1.0; }
        else if (q_vm == 2) { q_c = vec3(q_a); q_a = 1.0; }
        else if (q_vm == 3) { q_c = vec3(fx_luma(q_c)); q_a = 1.0; }
        else if (q_vm == 4) {
            vec2 q_cell = floor(fx_px(q_uv) / 12.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0) * 0.35 + 0.45;
            q_c = mix(vec3(q_chk), q_c, q_a); q_a = 1.0;
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}

vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec2 q_d = q_uv - center;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_da = q_d * vec2(q_asp, 1.0);
    float q_dist = length(q_da) * 200.0;
    float q_wave_ph = q_dist * 0.01 * aurea.region.w / max(wavelength, 2.0) * 6.2831853
                    - aurea.time.x * waveSpeed * 4.4 + radians(phase);
    float q_wave = sin(q_wave_ph);
    int q_wf = int(floor(waveShape + 0.5));
    if (q_wf == 1) q_wave = abs(fract(q_wave_ph / 6.2831853) * 2.0 - 1.0) * 2.0 - 1.0;
    else if (q_wf == 2) q_wave = sign(q_wave) * 0.85;
    else if (q_wf == 3) q_wave = fract(q_wave_ph / 6.2831853) * 2.0 - 1.0;
    else if (q_wf == 4) q_wave = sign(q_wave) * sqrt(abs(q_wave));
    else if (q_wf == 5) q_wave = max(q_wave, 0.0) * 2.0 - 0.6;
    else if (q_wf == 6) q_wave = -sign(q_wave) * sqrt(abs(q_wave));
    else if (q_wf == 7) q_wave = abs(sin(q_wave_ph * 0.5)) * 2.0 - 1.0;
    else if (q_wf >= 8) q_wave = sin(q_wave_ph + sin(q_wave_ph * 0.37 + float(q_wf)) * 1.3);
    float q_chaos = sin(q_wave_ph * (0.6 + chaosWave * 0.01)
                        + fx_fbm(q_uv * 6.0 + chaosWave, 3) * 4.0);
    q_wave = mix(q_wave, q_chaos, chaosBlend * 0.01);
    q_wave = sign(q_wave) * pow(abs(q_wave), clamp(1.0 - waveDistortion * 0.008, 0.2, 3.0));
    float q_fall = exp(-q_dist / max(radius, 5.0) * mix(0.15, 2.4, decay * 0.01));
    q_fall *= smoothstep(insideRadius * 0.8, insideRadius * 0.8 + 12.0, q_dist);
    float q_inten = intensityMode < 0.5 ? 0.1 : (intensityMode > 1.5 ? 10.0 : 1.0);
    bool q_rewarp = abs(perpHeight) > 0.01 || twirl > 0.5 || abs(phase) > 0.01
        || insideRadius > 0.01 || chaosBlend > 0.01 || abs(waveDistortion) > 0.01
        || abs(stretch) > 0.01 || correctNonSquare > 0.5 || q_wf > 0;
    vec3 q_c = q_res.rgb;
    if (q_rewarp) {
        vec2 q_dir = length(q_da) > 0.0001 ? normalize(q_da) : vec2(0.0);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_tw = twirl < 0.5 ? 1.0 : (twirl < 1.5 ? q_dist * 0.02
                     : (twirl < 2.5 ? q_dist * 0.05 : q_dist * 0.11));
        vec2 q_off = (q_dir * q_wave * amplitude * 0.35
                    + q_perp * cos(q_wave_ph) * perpHeight * q_tw) * q_fall * q_inten;
        vec2 q_suv = q_quv + fx_uv(q_off * vec2(1.0 / q_asp, 1.0));
        if (abs(stretch) > 0.01) {
            vec2 q_rd = fx_rot(q_suv - center, -stretchAngle);
            q_rd.x /= 1.0 + stretch * 0.01;
            q_suv = center + fx_rot(q_rd, stretchAngle);
        }
        if (correctNonSquare > 0.5) q_suv.x = center.x + (q_suv.x - center.x) * q_asp;
        vec3 q_warped = fx_straight(v3_core_main(q_suv)).rgb;
        float q_mixw = clamp(0.25 + abs(perpHeight) * 0.01 + chaosBlend * 0.005
                             + abs(stretch) * 0.005, 0.0, 0.9);
        q_c = mix(q_c, q_warped, q_mixw);
    }
    float q_crest = smoothstep(1.0 - lightWidth * 0.01, 1.0, q_wave * q_fall + 0.35);
    q_crest = pow(q_crest, clamp(1.0 - lightFocus * 0.008, 0.2, 3.0));
    vec2 q_ldir = fx_dir(lightAngle);
    float q_lface = 0.6 + 0.4 * dot(normalize(q_da + vec2(0.001)), q_ldir);
    q_c += highlightColor.rgb * q_crest * highlightAmt * 0.0012
         * q_lface * (0.4 + lightElevation * 0.012);
    q_c *= ambientLight * 0.01;
    if (processAlphaOnly > 0.5) q_c = q_src.rgb;
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}

vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls;
    vec2 quv = v3_ext_uv(uv);
    vec4 res = fx_straight(v3_core_main(quv));
    res = v3_orig(res, uv, quv);
    res = v3_ext_apply(res, uv);
    return fx_out(res);
}
