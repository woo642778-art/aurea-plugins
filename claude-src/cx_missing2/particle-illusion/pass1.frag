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

// ---- cx v3 common helpers (own maths) ----
vec2 cxv3_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cxv3_src(vec2 q_uv) { return fx_src(q_uv); }
vec4 cxv3_straight(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec3 cxv3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cxv3_hue(vec3 q_c, float q_rad) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rad / 6.2831853);
    return fx_hsv2rgb(q_h);
}
int cxv3_taps() { int q = int(floor(xQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec4 cxv3_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 cxv3_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return textureLod(q_s, q_uv, 0.0);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)), 0.0) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float cxv3_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    return length(vec2((q_tr + 2.0*q_mr + q_br) - (q_tl + 2.0*q_ml + q_bl),
                       (q_bl + 2.0*q_bc + q_br) - (q_tl + 2.0*q_tc + q_tr)));
}
float cxv3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cxv3_apply(vec3 q_base, vec3 q_top, float q_mode, float q_mix) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m >= 12) return mix(q_base, q_top, 1.0 - clamp(q_mix, 0.0, 1.0));
    return mix(q_top, fx_blend(q_base, q_top, q_mode), clamp(q_mix, 0.0, 1.0));
}
float cxv3_time() { return aurea.time.x * xAnimSpeed + xAnimPhase; }


// ---- cx_missing2 batch6 shared helpers (own maths) ----
float b6_time(float q_speed, float q_phase) { return aurea.time.x * q_speed + q_phase; }
vec4 b6_blur(vec2 q_uv, float q_rx, float q_ry) {
    if (max(q_rx, q_ry) < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        vec2 q_off = vec2(cos(q_a) * q_rx, sin(q_a) * q_ry) * sqrt(q_t);
        q_sum += fx_src(q_uv + fx_uv(q_off)) * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 b6_blur_rot(vec2 q_uv, float q_r, float q_ang, float q_aniso) {
    if (q_r < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        vec2 q_off = fx_rot(vec2(cos(q_a) * q_r, sin(q_a) * q_r * clamp(q_aniso, 0.02, 1.0)), q_ang) * sqrt(q_t);
        q_sum += fx_src(q_uv + fx_uv(q_off)) * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float b6_matte(vec2 q_uv, float q_pos, float q_range, float q_blur) {
    float q_src = fx_luma(fx_straight(cxv3_blur(q_uv, q_blur)).rgb);
    float q_k = clamp(1.0 - abs(q_src - q_pos / 100.0) / max(q_range / 100.0, 0.01), 0.0, 1.0);
    return q_k * q_k * (3.0 - 2.0 * q_k);
}
vec3 b6_glowcomp(vec3 q_orig, vec3 q_blurC, vec3 q_tint, float q_bright, float q_blend, float q_matte) {
    vec3 q_glow = mix(q_blurC, q_tint * max(fx_luma(q_blurC), 0.04) * 1.7, 0.45);
    q_glow *= q_bright / 100.0 * q_matte;
    if (q_blend < 0.5) return q_orig + q_glow;
    return 1.0 - (1.0 - clamp(q_orig, 0.0, 1.0)) * (1.0 - clamp(q_glow, 0.0, 1.0));
}
float b6_depth(vec2 q_uv, float q_mode, vec2 q_focusPt) {
    vec4 q_c = cxv3_straight(q_uv);
    float q_lum = fx_luma(q_c.rgb);
    vec2 q_d = q_uv - q_focusPt; q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float q_radial = clamp(length(q_d) * 1.6, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_radial;
    if (q_m == 2) return clamp(q_uv.y * 0.85 + q_radial * 0.3, 0.0, 1.0);
    if (q_m == 3) return clamp(1.0 - q_c.a, 0.0, 1.0);
    if (q_m == 4) return clamp(q_lum * 0.6 + q_radial * 0.55, 0.0, 1.0);
    return clamp(1.0 - q_lum, 0.0, 1.0);
}
vec3 b6_bokeh(vec2 q_uv, float q_radius, float q_shape, float q_ang) {
    if (q_radius < 0.5) return cxv3_straight(q_uv).rgb;
    int q_taps = cxv3_taps(); vec3 q_sum = vec3(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + q_ang;
        float q_rr = q_radius * sqrt(q_t);
        if (q_shape > 0.5 && q_shape < 1.5) q_rr *= 0.82 + 0.18 * cos(q_a * 6.0);
        else if (q_shape > 1.5 && q_shape < 2.5) q_rr *= 0.86 + 0.14 * cos(q_a * 5.0);
        else if (q_shape > 2.5) q_rr *= 0.9 + 0.1 * cos(q_a * 8.0);
        vec4 q_s = fx_straight(fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rr)));
        float q_wt = 0.55 + 0.45 * pow(fx_luma(q_s.rgb), 1.5);
        q_sum += q_s.rgb * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec3 b6_lightdir(float q_az, float q_el) {
    return normalize(vec3(sin(q_az) * cos(q_el), -sin(q_el), cos(q_az) * cos(q_el)) + vec3(0.0, 0.0, 0.35));
}
float b6_shade(vec3 q_n, vec3 q_ld, float q_amb) {
    return q_amb / 100.0 + (1.0 - q_amb / 100.0) * max(dot(normalize(q_n), q_ld), 0.0);
}
float b6_spec(vec3 q_n, vec3 q_ld, float q_size) {
    vec3 q_h = normalize(q_ld + vec3(0.0, 0.0, 1.0));
    return pow(max(dot(normalize(q_n), q_h), 0.0), mix(90.0, 6.0, clamp(q_size / 100.0, 0.0, 1.0)));
}
vec2 b6_aspect(vec2 q_uv, vec2 q_center) {
    vec2 q_d = q_uv - q_center;
    q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    return q_d;
}
vec4 b6_bg(vec2 q_uv, float q_mode, vec3 q_bgCol, vec4 q_fg) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) {
        vec4 q_o = cxv3_straight(q_uv);
        return vec4(mix(q_o.rgb, q_fg.rgb, clamp(q_fg.a, 0.0, 1.0)), max(q_o.a, q_fg.a));
    }
    if (q_m == 2) return vec4(mix(q_bgCol, q_fg.rgb, clamp(q_fg.a, 0.0, 1.0)), 1.0);
    return q_fg;
}
mat3 b6_rotmat(float q_rx, float q_ry, float q_rz) {
    float q_cx = cos(q_rx); float q_sx = sin(q_rx);
    float q_cy = cos(q_ry); float q_sy = sin(q_ry);
    float q_cz = cos(q_rz); float q_sz = sin(q_rz);
    mat3 q_mx = mat3(1.0,0.0,0.0, 0.0,q_cx,q_sx, 0.0,-q_sx,q_cx);
    mat3 q_my = mat3(q_cy,0.0,-q_sy, 0.0,1.0,0.0, q_sy,0.0,q_cy);
    mat3 q_mz = mat3(q_cz,q_sz,0.0, -q_sz,q_cz,0.0, 0.0,0.0,1.0);
    return q_mz * q_my * q_mx;
}
vec3 b6_ray(vec2 q_uv, vec2 q_center, float q_fovDeg) {
    vec2 q_p = b6_aspect(q_uv, q_center) * 2.0;
    float q_f = 1.0 / tan(radians(clamp(q_fovDeg, 5.0, 160.0)) * 0.5);
    return normalize(vec3(q_p.x, -q_p.y, -q_f));
}
float b6_softdisc(float q_d, float q_r, float q_soft) {
    return 1.0 - smoothstep(q_r - q_soft, q_r + q_soft, q_d);
}
vec3 b6_ramp3(vec3 q_a, vec3 q_b, vec3 q_c, float q_t) {
    q_t = clamp(q_t, 0.0, 1.0);
    return q_t < 0.5 ? mix(q_a, q_b, q_t * 2.0) : mix(q_b, q_c, q_t * 2.0 - 1.0);
}

vec4 b6_particle_field(vec2 q_uv, float q_mode, float q_density, float q_sizePx,
                       float q_t, float q_seed) {
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_p = vec2(q_uv.x * q_aspect, q_uv.y);
    float q_cells = mix(14.0, 64.0, clamp(q_density, 0.0, 1.0));
    vec2 q_grid = q_p * q_cells;
    vec2 q_cell = floor(q_grid);
    vec3 q_col = vec3(0.0); float q_alpha = 0.0;
    float q_pxPerCell = aurea.region.w / q_cells;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_id = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_id + q_seed * 17.31);
            float q_h3 = fx_hash(q_id * 1.71 + q_seed);
            float q_h4 = fx_hash(q_id * 2.33 - q_seed);
            float q_lifeT = fract(q_t / max(partLife, 0.05) + q_h3);
            float q_age = q_lifeT * partLife;
            // emitter area mask (ellipse around emitCenter)
            vec2 q_home = (q_id + 0.5) / q_cells;
            q_home.x /= q_aspect;
            vec2 q_ed = (q_home - emitCenter) / max(vec2(emitRadiusX, emitRadiusY) / 100.0, vec2(0.02));
            float q_emitK = 1.0 - smoothstep(0.75, 1.15, length(q_ed));
            if (q_emitK < 0.01) continue;
            float q_rateK = step(q_h4, clamp(emitRate / 100.0, 0.0, 1.0))
                          + step(1.0, emitRate / 100.0) * step(q_h4, emitRate / 100.0 - 1.0);
            if (q_rateK < 0.5) continue;
            // birth position jitter + velocity cone
            vec2 q_birth = (q_id + 0.15 + 0.7 * q_h) / q_cells;
            float q_ang = partDirection + radians((q_h.x - 0.5) * partSpread);
            vec2 q_vel = fx_dir(q_ang) * (partSpeed / 100.0) * (0.35 + 0.65 * q_h.y) * 0.16;
            q_vel.y = -q_vel.y;
            float q_dragK = 1.0 - exp(-q_age * (0.4 + dragAmt / 100.0 * 1.6));
            vec2 q_pos = q_birth + q_vel * q_dragK / max(0.4 + dragAmt / 100.0 * 1.6, 0.05);
            q_pos += vec2(windX, -windY) / 100.0 * 0.05 * q_age;
            q_pos.y += gravityAmt / 100.0 * 0.045 * q_age * q_age;
            float q_turb = fx_noise(q_birth * turbulenceScale * 6.0 + q_t * 0.35 + q_seed);
            float q_turb2 = fx_noise(q_birth * turbulenceScale * 6.0 + 40.0 - q_t * 0.28);
            q_pos += (vec2(q_turb, q_turb2) - 0.5) * (turbulenceAmt / 100.0) * 0.09 * q_lifeT;
            if (q_mode > 0.5 && q_mode < 1.5) q_pos.y -= q_lifeT * 0.13;      // fire rises
            if (q_mode > 2.5) q_pos.y -= q_lifeT * 0.07;                        // smoke rises
            vec2 q_d = q_p - q_pos;
            float q_sizeVar = mix(1.0, 0.35 + 1.3 * q_h4, partSizeVar / 100.0);
            float q_grow = q_mode > 2.5 ? mix(0.5, 2.6, q_lifeT)
                        : (q_mode > 0.5 && q_mode < 1.5 ? mix(1.15, 0.25, q_lifeT) : 1.0);
            float q_r = max(q_sizePx * q_sizeVar * q_grow, 0.6) / max(aurea.region.w, 1.0);
            float q_dist = length(q_d);
            float q_fade = smoothstep(0.0, max(fadeIn / 100.0, 0.01), q_lifeT)
                         * (1.0 - smoothstep(1.0 - fadeOut / 100.0, 1.0, q_lifeT));
            float q_shape;
            if (q_mode > 1.5 && q_mode < 2.5) {
                float q_core = exp(-q_dist * q_dist / max(q_r * q_r * 0.12, 1e-8));
                vec2 q_ad = abs(q_d);
                float q_spike = exp(-q_ad.y / max(q_r * 0.10, 1e-5)) * exp(-q_ad.x / max(q_r * 1.6, 1e-5))
                              + exp(-q_ad.x / max(q_r * 0.10, 1e-5)) * exp(-q_ad.y / max(q_r * 1.6, 1e-5));
                float q_twinkle = 0.55 + 0.45 * sin(q_t * (3.0 + q_h3 * 6.0) + q_h4 * 40.0);
                q_shape = (q_core * 1.4 + q_spike * 0.8) * q_twinkle;
            } else if (q_mode > 2.5) {
                float q_n = fx_fbm(q_p * 26.0 + q_id * 3.1 - vec2(0.0, q_t * 0.22), 3);
                q_shape = exp(-q_dist * q_dist / max(q_r * q_r, 1e-8)) * (0.35 + 0.85 * q_n) * 0.55;
            } else if (q_mode > 0.5 && q_mode < 1.5) {
                float q_n = fx_fbm(q_p * 34.0 + q_id * 5.7 - vec2(0.0, q_t * 0.9), 3);
                q_shape = exp(-q_dist * q_dist / max(q_r * q_r * 0.55, 1e-8)) * (0.55 + 0.9 * q_n);
            } else {
                q_shape = exp(-q_dist * q_dist / max(q_r * q_r * 0.4, 1e-8));
            }
            float q_k = q_shape * q_fade * q_emitK * (partOpacity / 100.0);
            vec3 q_pc = b6_ramp3(colorBirth.rgb, colorMid.rgb, colorDeath.rgb, q_lifeT);
            q_col += q_pc * q_k;
            q_alpha += q_k;
        }
    }
    return vec4(q_col, clamp(q_alpha, 0.0, 1.0));
}
vec4 b6_part_composite(vec2 q_uv, vec4 q_parts) {
    vec4 q_orig = cxv3_straight(q_uv);
    vec3 q_base;
    float q_baseA;
    int q_bg = int(floor(bgMode + 0.5));
    if (q_bg == 1) { q_base = vec3(0.0); q_baseA = 0.0; }
    else if (q_bg == 2) { q_base = bgColor.rgb; q_baseA = 1.0; }
    else { q_base = q_orig.rgb; q_baseA = q_orig.a; }
    vec3 q_glow = fx_straight(cxv3_blur(q_uv, glowRadius)).rgb;
    vec3 q_p = q_parts.rgb + q_glow * fx_luma(q_parts.rgb) * (glowAmt / 100.0) * 0.35;
    int q_bm = int(floor(partBlend + 0.5));
    vec3 q_c;
    if (q_bm == 0) q_c = q_base + q_p;
    else if (q_bm == 1) q_c = 1.0 - (1.0 - clamp(q_base, 0.0, 1.0)) * (1.0 - clamp(q_p, 0.0, 1.0));
    else q_c = mix(q_base, q_p / max(q_parts.a, 0.001), clamp(q_parts.a, 0.0, 1.0));
    float q_a = clamp(q_baseA + q_parts.a * (1.0 - q_baseA), 0.0, 1.0);
    return vec4(max(q_c, vec3(0.0)), q_a);
}

vec4 cxv3_core(vec2 uv) {
    float t = b6_time(animSpeed, animPhase);
    if (loopAnim > 0.5) t = mod(t, max(partLife * loopCycles, 0.1));
    float beat = 1.0 + (beatPulse / 100.0) * 0.5 * pow(0.5 + 0.5 * sin(t * beatRate / 60.0 * 6.28318), 6.0);
    vec2 wuv = (uv - 0.5) / max(worldScale / 100.0, 0.05) + 0.5
             - fx_uv(vec2(worldOffsetX, worldOffsetY));
    int modeI = int(floor(emitterMode + 0.5));
    float mode = modeI == 0 ? 1.0 : (modeI == 1 ? 2.0 : (modeI == 2 ? 3.0
               : (modeI == 3 ? 2.0 : (modeI == 4 ? 1.0 : 2.0))));
    float size = partSize * (masterSize / 100.0) * beat;
    if (modeI == 2) size *= 1.0 + smokeDensity / 100.0 * 1.4;
    if (modeI == 4) size *= 0.55;
    float dens = clamp(densityAmt / 100.0 * (forceStrength / 100.0) * 0.75 + densityAmt / 400.0, 0.02, 1.0);
    vec4 parts = b6_particle_field(wuv, mode, dens, size, t, float(seedVal));
    // super-emitter: particles spawning particles (second finer field)
    if (superEmitter > 0.5) {
        vec4 sup = b6_particle_field(wuv, mode, dens * 0.8, size * 0.45,
            t * 1.37 + 3.1, float(seedVal) + 97.0);
        parts.rgb += sup.rgb * (superEmitter / 100.0) * 0.9;
        parts.a = clamp(parts.a + sup.a * superEmitter / 100.0, 0.0, 1.0);
    }
    // trails: time-offset echoes
    if (trailAmt > 0.5) {
        for (int i = 1; i <= 3; ++i) {
            vec4 echo = b6_particle_field(wuv, mode, dens, size * (1.0 - float(i) * 0.16),
                t - trailLength * float(i) * 0.33, float(seedVal));
            parts.rgb += echo.rgb * (trailAmt / 100.0) * (0.4 / float(i));
        }
    }
    // second emitter position (offset field)
    if (secondEmitter > 0.5) {
        vec2 off = secondCenter - emitCenter;
        vec4 sec = b6_particle_field(wuv - off, mode, dens * 0.85, size * 0.8,
            t * 0.91 + 1.7, float(seedVal) + 53.0);
        parts.rgb += sec.rgb * (secondEmitter / 100.0);
        parts.a = clamp(parts.a + sec.a * secondEmitter / 100.0, 0.0, 1.0);
    }
    float flameK = 1.0 + (flameTurbulence / 100.0) * 0.25
                 * fx_noise(wuv * 18.0 - vec2(0.0, t * 1.4));
    float twinkleK = 0.75 + (sparkleTwinkle / 100.0) * 0.45
                   * (0.5 + 0.5 * sin(t * 7.0 + fx_hash(floor(wuv * 90.0)) * 40.0));
    parts.rgb *= (modeI == 0 || modeI == 4) ? flameK : twinkleK;
    parts.rgb *= 0.85 + inheritVelocity / 100.0 * 0.3;
    if (modeI == 2) parts.rgb = mix(parts.rgb, vec3(fx_luma(parts.rgb)) * 1.15, 0.55);
    if (modeI == 5) parts.rgb = mix(parts.rgb, vec3(0.9, 0.95, 1.05) * fx_luma(parts.rgb) * 1.6, 0.6);
    vec4 c = b6_part_composite(uv, parts);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    vec4 orig = cxv3_straight(uv);
    return vec4(mix(c.rgb, orig.rgb, mo), mix(c.a, orig.a, mo));
}

// ---- cx v3 extension pipeline wrapping the core (neutral defaults) ----
float cxv3_matte(vec2 q_uv, vec4 q_orig) {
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
            q_k = clamp(fx_luma(fx_straight(q_ml).rgb) * q_ml.a + q_ml.a * 0.0, 0.0, 1.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    }
    if (xMatteInvert > 0.5 && q_m != 0) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec3 cxv3_hue_ranges(vec3 q_c) {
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
    if (xXformShow < 0.5) { q_d = fx_px(uv - xAnchor); }
    if (xXformShow > 0.5 && xFlipX > 0.5) q_d.x = -q_d.x;
    if (xXformShow > 0.5 && xFlipY > 0.5) q_d.y = -q_d.y;
    q_d = xXformShow > 0.5 ? fx_rot(q_d, -xRotate) / max(xScale / 100.0, 0.01) : q_d;
    q_tuv = xAnchor + fx_uv(q_d) - (xXformShow > 0.5 ? fx_uv(vec2(xOffsetX, xOffsetY)) : vec2(0.0));
    q_tuv = cxv3_edge_uv(q_tuv, xEdgeMode);
    vec4 q_col = cxv3_core(q_tuv);
    vec4 q_orig = cxv3_straight(uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    float q_matte = xMatteShow > 0.5 ? cxv3_matte(uv, q_orig) : 1.0;
    if (xOutShow > 0.5 && xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
    // grade: lift / gamma / gain per channel + temp/tint/contrast/sat/vibrance
    vec3 q_preGrade = q_c;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGammaR, 0.05), 1.0 / max(xGammaG, 0.05), 1.0 / max(xGammaB, 0.05)));
    q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLiftR, xLiftG, xLiftB);
    q_c.r *= 1.0 + xTemp / 200.0; q_c.b *= 1.0 - xTemp / 200.0;
    q_c.g *= 1.0 + xTint / 200.0; q_c.r *= 1.0 - xTint / 400.0; q_c.b *= 1.0 - xTint / 400.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
    q_c = cxv3_sat(max(q_c, vec3(0.0)), 1.0 + xSaturation / 100.0);
    float q_l0 = fx_luma(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    if (xGradeShow < 0.5) q_c = q_preGrade;
    if (xHueShow > 0.5) q_c = cxv3_hue_ranges(max(q_c, vec3(0.0)));
    // detail / clarity from source high-pass
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01)) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 50.0))).rgb;
        vec3 q_hp = q_orig.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(xDetailThresh / 100.0, xDetailThresh / 100.0 + 0.05, q_mag);
        float q_edge = clamp(cxv3_edge(uv, max(xDetailRadius, 0.5)) * 2.0, 0.0, 1.0);
        float q_protect = 1.0 - q_edge * (xEdgeProtect / 100.0) * 0.9;
        q_c += q_hp * (xDetailAmt / 100.0) * q_gate * q_protect;
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2 * q_protect;
    }
    // glow from thresholded blurred source
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, xGlowRadius)).rgb;
        float q_k = smoothstep(xGlowThresh / 100.0, xGlowThresh / 100.0 + max(xGlowSoft / 100.0, 0.01), fx_luma(q_blur));
        vec3 q_glow = q_blur * q_k;
        q_glow = mix(q_glow, q_glow * xGlowColor.rgb * 2.0, xGlowTintAmt / 100.0);
        q_c += q_glow * (xGlowAmt / 100.0);
        q_a = clamp(q_a + q_k * (xGlowAmt / 200.0), 0.0, 1.0);
    }
    // matte + animation pulse mix against original
    float q_pulse = 1.0 + (xAnimShow > 0.5 ? xPulseAmt / 100.0 : 0.0) * 0.5 * sin(cxv3_time() * xPulseSpeed * 6.2831853 + float(xSeed));
    float q_mixk = clamp(q_matte * q_pulse, 0.0, 1.0);
    q_c = mix(q_orig.rgb, max(q_c, vec3(0.0)), q_mixk);
    q_a = mix(q_orig.a, q_a, q_mixk);
    // output blend / mix / opacity / alpha / compare
    vec3 q_blended = fx_blend(q_orig.rgb, max(q_c, vec3(0.0)), xBlendMode);
    q_c = mix(q_c, q_blended, xOutShow > 0.5 ? xBlendAmt / 100.0 : 0.0);
    float q_mo = xOutShow > 0.5 ? clamp(xMixOriginal / 100.0, 0.0, 1.0) : 0.0;
    q_c = mix(max(q_c, vec3(0.0)), q_orig.rgb, q_mo);
    q_a = mix(q_a, q_orig.a, q_mo);
    if (xOutShow > 0.5) q_a = clamp(q_a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    int q_cm = xOutShow > 0.5 ? int(floor(xCompareMode + 0.5)) : 0;
    if (q_cm == 1) { float q_s = step(xComparePos / 100.0, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(xComparePos / 100.0 - 0.002, xComparePos / 100.0 + 0.002, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    return fx_out(vec4(max(q_c, vec3(0.0)), q_a));
}
