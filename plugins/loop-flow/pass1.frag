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

vec2 lf_wrap(vec2 q_uv) {
    int q_m = int(floor(edges + 0.5));
    if (q_m == 2) {
        vec2 q_l = aurea_layer_uv(q_uv);
        return aurea_uv_from_layer(fract(q_l));
    }
    if (q_m == 1) {
        vec2 q_l = clamp(aurea_layer_uv(q_uv), vec2(0.001), vec2(0.999));
        return aurea_uv_from_layer(q_l);
    }
    return q_uv;
}
vec2 lf_field(vec2 q_px, float q_phase) {
    float q_ang = q_phase * 6.2831853;
    vec2 q_orbit = vec2(cos(q_ang), sin(q_ang)) * (0.35 + flowSpeed * 0.006);
    vec2 q_dom = q_px / max(turbulenceScale, 1.0) + q_orbit + seed * 0.43;
    float q_e = 0.35;
    float q_nx = fx_fbm(q_dom + vec2(q_e, 0.0), int(octaves + 0.5))
               - fx_fbm(q_dom - vec2(q_e, 0.0), int(octaves + 0.5));
    float q_ny = fx_fbm(q_dom + vec2(0.0, q_e), int(octaves + 0.5))
               - fx_fbm(q_dom - vec2(0.0, q_e), int(octaves + 0.5));
    vec2 q_grad = vec2(q_nx, q_ny);
    vec2 q_curlv = vec2(-q_grad.y, q_grad.x);
    vec2 q_dir = fx_dir(flowDirection);
    float q_pulse = sin(q_ang);
    vec2 q_dom2 = q_px / max(detailScale, 1.0) - q_orbit * 1.7 + seed * 0.91;
    float q_dx = fx_noise(q_dom2 + vec2(q_e, 0.0)) - fx_noise(q_dom2 - vec2(q_e, 0.0));
    float q_dy = fx_noise(q_dom2 + vec2(0.0, q_e)) - fx_noise(q_dom2 - vec2(0.0, q_e));
    return (q_curlv * curl * 0.02 + q_grad * turbulence * 0.02
            + vec2(-q_dy, q_dx) * detailAmount * 0.012
            + q_dir * q_pulse * 0.55) * flowAmount;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_t = (aurea.time.x + timeOffset) / max(loopDuration, 0.05)
              + phaseOffset * 0.01;
    float q_phase = fract(q_t);
    if (pingPong > 0.5) q_phase = 1.0 - abs(1.0 - 2.0 * q_phase);
    vec2 q_off = lf_field(q_px, q_phase);
    vec2 q_vc = fx_px(vortexCenter);
    float q_vd = length(q_px - q_vc);
    float q_vang = vortexAmount * 0.01 * sin(q_phase * 6.2831853)
                 * exp(-q_vd / max(aurea.layer.x * 0.45, 1.0));
    vec2 q_sample_px = q_vc + fx_rot(q_px - q_vc, q_vang)
                     * (1.0 + zoomPulse * 0.0012 * sin(q_phase * 6.2831853));
    vec2 q_dir = fx_dir(flowDirection);
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    int q_taps = int(smearTaps + 0.5);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_taps) break;
        float q_s = q_taps > 1 ? float(q_i) / float(q_taps - 1) - 0.5 : 0.0;
        vec2 q_suv = lf_wrap(fx_uv(q_sample_px + q_off + q_dir * q_s * smear));
        vec4 q_c = fx_src(q_suv);
        float q_w = 1.0 - abs(q_s) * edgeSoftness * 0.008;
        q_acc += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_acc / max(q_wsum, 1e-5);
    if (chromatic > 0.05) {
        vec2 q_co = fx_uv(q_dir * chromatic);
        q_res.r = fx_src(lf_wrap(uv + fx_uv(q_off) + q_co)).r;
        q_res.b = fx_src(lf_wrap(uv + fx_uv(q_off) - q_co)).b;
    }
    vec4 q_src = fx_src(uv);
    int q_mm = int(floor(maskMode + 0.5));
    if (q_mm > 0) {
        float q_mv = q_mm == 1 ? fx_luma(fx_straight(q_src).rgb)
                   : q_mm == 2 ? q_src.a
                   : 1.0 - clamp(length(aurea_layer_uv(uv) - 0.5) * 1.8, 0.0, 1.0);
        float q_mask = smoothstep(maskThreshold * 0.01 - maskSoftness * 0.005,
                                  maskThreshold * 0.01 + maskSoftness * 0.005, q_mv);
        q_res = mix(q_src, q_res, q_mask);
    }
    return q_res;
}
