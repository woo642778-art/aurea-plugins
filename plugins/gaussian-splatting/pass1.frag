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

vec2 ir_grad(vec2 q_i) {
    float q_a = fx_hash(q_i) * 6.2831853;
    return vec2(cos(q_a), sin(q_a));
}
float ir_gnoise(vec2 q_p) {
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    vec2 q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = dot(ir_grad(q_i), q_f);
    float q_b = dot(ir_grad(q_i + vec2(1.0, 0.0)), q_f - vec2(1.0, 0.0));
    float q_c = dot(ir_grad(q_i + vec2(0.0, 1.0)), q_f - vec2(0.0, 1.0));
    float q_d = dot(ir_grad(q_i + vec2(1.0, 1.0)), q_f - vec2(1.0, 1.0));
    return 1.4142 * mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y);
}
float ir_fbm(vec2 q_p, int q_oct) {
    float q_s = 0.0; float q_a = 0.5; float q_n = 0.0;
    mat2 q_rot = mat2(0.8, 0.6, -0.6, 0.8);
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_a * ir_gnoise(q_p);
        q_p = q_rot * q_p * 2.02 + vec2(11.3, 7.9);
        q_n += q_a; q_a *= 0.5;
    }
    return q_s / max(q_n, 1e-5);
}
vec2 ir_curl(vec2 q_p, float q_evo) {
    float q_e = 0.35;
    float q_x1 = ir_fbm(q_p + vec2(q_e, 0.0) + q_evo, 2);
    float q_x0 = ir_fbm(q_p - vec2(q_e, 0.0) + q_evo, 2);
    float q_y1 = ir_fbm(q_p + vec2(0.0, q_e) + q_evo * 1.7, 2);
    float q_y0 = ir_fbm(q_p - vec2(0.0, q_e) + q_evo * 1.7, 2);
    return vec2(q_y1 - q_y0, -(q_x1 - q_x0)) / (2.0 * q_e);
}
vec2 ir_worley(vec2 q_p, out vec2 q_id) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    float q_f1 = 8.0; float q_f2 = 8.0; q_id = q_i;
    for (int q_y = -1; q_y <= 1; ++q_y)
    for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        vec2 q_o = fx_hash2(q_i + q_g);
        vec2 q_r = q_g + q_o - q_f;
        float q_d = dot(q_r, q_r);
        if (q_d < q_f1) { q_f2 = q_f1; q_f1 = q_d; q_id = q_i + q_g; }
        else if (q_d < q_f2) { q_f2 = q_d; }
    }
    return vec2(sqrt(q_f1), sqrt(q_f2));
}
// Noise flavours used across the batch. Returns roughly -1..1.
// 0 Fractal, 1 Fluid (domain-warped), 2 Cubic (blocky value), 3 Spiral, 4 Gabor-ish
float ir_noise_type(vec2 q_p, float q_type, float q_evo) {
    int q_t = int(floor(q_type + 0.5));
    if (q_t == 1) {
        vec2 q_w = vec2(ir_fbm(q_p + q_evo, 3), ir_fbm(q_p + vec2(5.2, 1.3) - q_evo, 3));
        return ir_fbm(q_p + q_w * 1.6 + q_evo * 0.6, 4);
    }
    if (q_t == 2) {
        vec2 q_i = floor(q_p);
        return fx_hash(q_i + floor(q_evo)) * 2.0 - 1.0;
    }
    if (q_t == 3) {
        float q_r = length(q_p);
        float q_a = atan(q_p.y, q_p.x);
        return sin(q_r * 3.0 - q_a * 3.0 + q_evo * 2.0
                   + ir_fbm(q_p, 3) * 2.5) * exp(-q_r * 0.08);
    }
    if (q_t == 4) {
        vec2 q_id; vec2 q_w = ir_worley(q_p * 1.4 + q_evo * 0.3, q_id);
        float q_dir = fx_hash(q_id) * 6.2831853;
        return cos(dot(q_p, vec2(cos(q_dir), sin(q_dir))) * 6.0)
               * exp(-q_w.x * q_w.x * 3.0);
    }
    return ir_fbm(q_p + q_evo, 5);
}
vec3 ir_lin2oklab(vec3 q_c) {
    float q_l = 0.4122214708 * q_c.r + 0.5363325363 * q_c.g + 0.0514459929 * q_c.b;
    float q_m = 0.2119034982 * q_c.r + 0.6806995451 * q_c.g + 0.1073969566 * q_c.b;
    float q_s = 0.0883024619 * q_c.r + 0.2817188376 * q_c.g + 0.6299787005 * q_c.b;
    vec3 q_v = pow(max(vec3(q_l, q_m, q_s), vec3(0.0)), vec3(0.3333333));
    return vec3(0.2104542553 * q_v.x + 0.7936177850 * q_v.y - 0.0040720468 * q_v.z,
                1.9779984951 * q_v.x - 2.4285922050 * q_v.y + 0.4505937099 * q_v.z,
                0.0259040371 * q_v.x + 0.7827717662 * q_v.y - 0.8086757660 * q_v.z);
}
vec3 ir_oklab2lin(vec3 q_c) {
    float q_l = q_c.x + 0.3963377774 * q_c.y + 0.2158037573 * q_c.z;
    float q_m = q_c.x - 0.1055613458 * q_c.y - 0.0638541728 * q_c.z;
    float q_s = q_c.x - 0.0894841775 * q_c.y - 1.2914855480 * q_c.z;
    vec3 q_v = vec3(q_l, q_m, q_s);
    q_v = q_v * q_v * q_v;
    return vec3( 4.0767416621 * q_v.x - 3.3077115913 * q_v.y + 0.2309699292 * q_v.z,
                -1.2684380046 * q_v.x + 2.6097574011 * q_v.y - 0.3413193965 * q_v.z,
                -0.0041960863 * q_v.x - 0.7034186147 * q_v.y + 1.7076147010 * q_v.z);
}
// Interpolate two linear colors: 0 RGB, 1 OKLab, 2 HCL (hue path by q_hueDir)
vec3 ir_mix_col(vec3 q_a, vec3 q_b, float q_t, float q_space, float q_hueDir) {
    int q_s = int(floor(q_space + 0.5));
    if (q_s == 1) return ir_oklab2lin(mix(ir_lin2oklab(q_a), ir_lin2oklab(q_b), q_t));
    if (q_s == 2) {
        vec3 q_la = ir_lin2oklab(q_a); vec3 q_lb = ir_lin2oklab(q_b);
        float q_ca = length(q_la.yz); float q_cb = length(q_lb.yz);
        float q_ha = atan(q_la.z, q_la.y); float q_hb = atan(q_lb.z, q_lb.y);
        float q_d = q_hb - q_ha;
        int q_hd = int(floor(q_hueDir + 0.5));
        if (q_hd == 0) q_d = mod(q_d + 3.14159265, 6.2831853) - 3.14159265;
        else if (q_hd == 1) { q_d = mod(q_d + 3.14159265, 6.2831853) - 3.14159265;
                              q_d = q_d > 0.0 ? q_d - 6.2831853 : q_d + 6.2831853; }
        else if (q_hd == 2) q_d = mod(q_d, 6.2831853);
        else q_d = mod(q_d, 6.2831853) - 6.2831853;
        float q_h = q_ha + q_d * q_t;
        float q_c = mix(q_ca, q_cb, q_t);
        return ir_oklab2lin(vec3(mix(q_la.x, q_lb.x, q_t),
                                 q_c * cos(q_h), q_c * sin(q_h)));
    }
    return mix(q_a, q_b, q_t);
}
vec3 ir_grad5(float q_t, vec3 q_c1, vec3 q_c2, vec3 q_c3, vec3 q_c4, vec3 q_c5,
              float q_space, float q_hueDir) {
    q_t = clamp(q_t, 0.0, 1.0) * 4.0;
    if (q_t < 1.0) return ir_mix_col(q_c1, q_c2, q_t, q_space, q_hueDir);
    if (q_t < 2.0) return ir_mix_col(q_c2, q_c3, q_t - 1.0, q_space, q_hueDir);
    if (q_t < 3.0) return ir_mix_col(q_c3, q_c4, q_t - 2.0, q_space, q_hueDir);
    return ir_mix_col(q_c4, q_c5, q_t - 3.0, q_space, q_hueDir);
}
vec2 ir_bez(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_u * q_a + 3.0 * q_u * q_u * q_t * q_b
         + 3.0 * q_u * q_t * q_t * q_c + q_t * q_t * q_t * q_d;
}
vec2 ir_bez_tan(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {
    float q_u = 1.0 - q_t;
    vec2 q_v = 3.0 * q_u * q_u * (q_b - q_a) + 6.0 * q_u * q_t * (q_c - q_b)
             + 3.0 * q_t * q_t * (q_d - q_c);
    return q_v / max(length(q_v), 1e-5);
}
// Closest point on a cubic bezier (all in layer px). Returns vec4(u, signedDist,
// closest.x, closest.y); sign from tangent cross product.
vec4 ir_closest_bez(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, int q_steps) {
    float q_bestD = 1e9; float q_bestU = 0.0; vec2 q_bestP = q_a;
    vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 40; ++q_i) {
        if (q_i > q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        vec2 q_cur = ir_bez(q_a, q_b, q_c, q_d, q_t);
        vec2 q_pa = q_p - q_prev; vec2 q_ba = q_cur - q_prev;
        float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
        vec2 q_cp = q_prev + q_ba * q_h;
        float q_dist = length(q_p - q_cp);
        if (q_dist < q_bestD) {
            q_bestD = q_dist; q_bestP = q_cp;
            q_bestU = (float(q_i - 1) + q_h) / float(q_steps);
        }
        q_prev = q_cur;
    }
    vec2 q_tan = ir_bez_tan(q_a, q_b, q_c, q_d, q_bestU);
    float q_sign = sign(q_tan.x * (q_p.y - q_bestP.y) - q_tan.y * (q_p.x - q_bestP.x));
    return vec4(q_bestU, q_bestD * (q_sign == 0.0 ? 1.0 : q_sign), q_bestP);
}
float ir_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}


float gs_depth(vec2 q_uv, vec4 q_col) {
    int q_s = int(floor(depthSource + 0.5));
    float q_d;
    if (q_s == 1 && depthLayer_connected)
        q_d = clamp(fx_luma(fx_straight(textureLod(depthLayer, q_uv, 0.0)).rgb), 0.0, 1.0);
    else if (q_s == 2)
        q_d = 0.5 + 0.5 * ir_fbm(aurea_layer_uv(q_uv) * 3.0 + seed * 0.41, 4);
    else
        q_d = clamp(fx_luma(q_col.rgb), 0.0, 1.0);
    return clamp(0.5 + (q_d - 0.5) * depthScale * 0.01, 0.0, 1.0);
}
// Gaussian Splatting core (hard-effects pass): 7x7 splat gather,
// front-to-back depth-sorted alpha compositing (true 3DGS order),
// covariance from the structure tensor (eigen-decomposition), parallax-
// aware gather, splat radius clamped to the gather window.
vec4 ir_core_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    {
        vec2 q_ctr = fx_px(vec2(0.5));
        float q_za = radians(alignRotationZ);
        q_px = q_ctr + fx_rot(q_px - fx_px(modelPosition), q_za)
             / max(modelScale * 0.01, 0.05);
    }
    float q_cell = max(splatDensity, 1.0);
    vec2 q_orbit = vec2(tan(radians(cameraOrbitX + alignRotationY)),
                        tan(radians(cameraOrbitY + alignRotationX)));
    float q_focal = focalLength / 35.0;
    float q_par = aurea.layer.xy.x / max(cameraDistance * 0.01, 0.2) * 0.22;
    // gather window centred where splats land after parallax
    vec2 q_grid = floor((q_px - q_orbit * 0.0) / q_cell);
    vec4 q_cols[49];
    vec2 q_centers[49];
    float q_depths[49];
    float q_lumas[49];
    int q_order[49];
    for (int q_j = -3; q_j <= 3; ++q_j)
    for (int q_i = -3; q_i <= 3; ++q_i) {
        int q_idx = (q_j + 3) * 7 + (q_i + 3);
        q_order[q_idx] = q_idx;
        vec2 q_cid = q_grid + vec2(float(q_i), float(q_j));
        vec2 q_jit = (fx_hash2(q_cid + seed * 1.93) - 0.5)
                   * positionJitter * 0.01 * q_cell;
        vec2 q_center = (q_cid + 0.5) * q_cell + q_jit;
        vec2 q_cuv = aurea_px_to_uv(q_center);
        // 2x2 average inside the cell: splat colour = local mean, not a point
        vec2 q_e = aurea_px_to_uv(vec2(q_cell * 0.25));
        vec4 q_col = (fx_straight(fx_src(q_cuv + q_e))
                    + fx_straight(fx_src(q_cuv - q_e))
                    + fx_straight(fx_src(q_cuv + vec2(q_e.x, -q_e.y)))
                    + fx_straight(fx_src(q_cuv + vec2(-q_e.x, q_e.y)))) * 0.25;
        {
            vec2 q_cl = aurea_layer_uv(q_cuv);
            int q_cs = int(floor(cropShape + 0.5));
            float q_cr = cropRadius * 0.01;
            if (q_cs == 1 && length(q_cl - cropCenter) > q_cr) q_col.a = 0.0;
            if (q_cs == 2 && (abs(q_cl.x - cropCenter.x) > q_cr
                              || abs(q_cl.y - cropCenter.y) > q_cr))
                q_col.a = 0.0;
            if (q_cl.y > cropYPlane * 0.01) q_col.a = 0.0;
        }
        q_cols[q_idx] = q_col;
        q_centers[q_idx] = q_center;
        q_depths[q_idx] = gs_depth(q_cuv, q_col);
        q_lumas[q_idx] = fx_luma(q_col.rgb);
    }
    // depth sort, front (depth 1) to back: insertion sort over 49
    for (int a = 1; a < 49; ++a) {
        int key = q_order[a];
        float kd = q_depths[key];
        int b = a - 1;
        for (int k = 0; k < 49; ++k) {
            if (b < 0 || q_depths[q_order[b]] >= kd) break;
            q_order[b + 1] = q_order[b];
            b -= 1;
        }
        q_order[b + 1] = key;
    }
    vec4 q_acc = vec4(0.0);
    float q_trans = 1.0;
    for (int n = 0; n < 49; ++n) {
        if (q_trans < 0.008) break;
        int q_idx = q_order[n];
        vec4 q_col = q_cols[q_idx];
        if (q_col.a < 0.01) continue;
        float q_depth = q_depths[q_idx];
        vec2 q_center = q_centers[q_idx]
                      + q_orbit * (q_depth - 0.5) * 0.9 * q_par;
        int q_i = (q_idx % 7) - 3;
        int q_j = (q_idx / 7) - 3;
        // structure tensor from neighbour luma gradients (3x3)
        float txx = 0.0; float txy = 0.0; float tyy = 0.0;
        for (int dj = -1; dj <= 1; ++dj)
        for (int di = -1; di <= 1; ++di) {
            int ci = clamp(q_i + di, -3, 3) + 3;
            int cj = clamp(q_j + dj, -3, 3) + 3;
            float gx = q_lumas[cj * 7 + min(ci + 1, 6)]
                     - q_lumas[cj * 7 + max(ci - 1, 0)];
            float gy = q_lumas[min(cj + 1, 6) * 7 + ci]
                     - q_lumas[max(cj - 1, 0) * 7 + ci];
            txx += gx * gx; txy += gx * gy; tyy += gy * gy;
        }
        float trace = txx + tyy;
        float disc = sqrt(max((txx - tyy) * (txx - tyy) * 0.25 + txy * txy, 0.0));
        float l1 = trace * 0.5 + disc;   // across structure
        float l2 = max(trace * 0.5 - disc, 0.0);  // along structure
        float coherence = trace > 1e-6 ? (l1 - l2) / trace : 0.0;
        vec2 q_gradDir = abs(txy) > 1e-6 || txx > tyy
            ? normalize(vec2(l1 - tyy, txy) + vec2(1e-6))
            : vec2(0.0, 1.0);
        vec2 q_tangent = vec2(-q_gradDir.y, q_gradDir.x);
        vec2 q_cid = q_grid + vec2(float(q_i), float(q_j));
        float q_randAng = fx_hash(q_cid + seed * 0.77) * 6.2831853;
        vec2 q_randDir = vec2(cos(q_randAng), sin(q_randAng));
        float q_orient = orientationAmount * 0.01 * clamp(coherence * 1.6, 0.0, 1.0);
        vec2 q_axis = normalize(mix(q_randDir, q_tangent, q_orient) + vec2(1e-5));
        vec2 q_perp = vec2(-q_axis.y, q_axis.x);
        float q_dof = abs(q_depth - focusDepth * 0.01) * depthOfField * 0.01;
        float q_size = q_cell * splatSize * 0.01 * q_focal
                     * (0.55 + 0.9 * q_depth) * (1.0 + q_dof * 2.2)
                     / max(cameraDistance * 0.01, 0.2)
                     * (1.0 + (fx_hash(q_cid + seed * 2.71) - 0.5)
                        * splatScaleNoise * 0.02);
        // covariance eigenvalues -> axis lengths (area preserving)
        float q_aniso = anisotropy * 0.01 * clamp(coherence * 1.6, 0.0, 1.0);
        float q_ratio = sqrt((l2 + 0.15 * trace + 1e-6) / (l1 + 0.15 * trace + 1e-6));
        float q_sa = q_size * mix(1.0, 1.0 / max(q_ratio, 0.28), q_aniso);
        float q_sb = q_size * mix(1.0, max(q_ratio, 0.28), q_aniso);
        q_sa = min(q_sa, q_cell * 3.4);
        q_sb = max(min(q_sb, q_cell * 3.4), 0.6);
        vec2 q_d = q_px - q_center;
        float q_u = dot(q_d, q_axis) / max(q_sa, 0.4);
        float q_v = dot(q_d, q_perp) / max(q_sb, 0.4);
        float q_r2 = q_u * q_u + q_v * q_v;
        if (q_r2 > 9.0) continue;
        int q_shape = int(floor(splatShape + 0.5));
        float q_w;
        if (q_shape == 1) q_w = smoothstep(1.0, 1.0 - splatSoftness * 0.008, sqrt(q_r2));
        else if (q_shape == 2) q_w = exp(-pow(sqrt(q_r2) - 0.75, 2.0)
                                          / max(0.02 + splatSoftness * 0.002, 0.01));
        else q_w = exp(-0.5 * q_r2 / max(0.25 + splatSoftness * 0.01, 0.05));
        float q_alpha = q_w * splatOpacity * 0.01 * q_col.a
                      * (0.45 + 0.75 * q_depth) / (1.0 + q_dof * 1.4);
        q_alpha = clamp(q_alpha, 0.0, 0.97);
        vec3 q_rgb = mix(vec3(fx_luma(q_col.rgb)), q_col.rgb,
                         splatSaturation * 0.01);
        if (viewDependentColor > 0.01) {
            vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + viewDependentColor * 0.01
                            * (cameraOrbitX * 0.004 + (q_depth - 0.5) * 0.35));
            q_rgb = fx_hsv2rgb(q_hsv);
        }
        if (rampColorAmount > 0.01)
            q_rgb = mix(q_rgb,
                        mix(fx_lin(rampColorLow.rgb), fx_lin(rampColorHigh.rgb),
                            clamp(q_depth, 0.0, 1.0))
                        * (0.3 + fx_luma(q_rgb)),
                        rampColorAmount * 0.01);
        if (hdrAmount > 0.01)
            q_rgb *= 1.0 + hdrAmount * 0.01
                   * max(fx_luma(q_rgb) - 0.5, 0.0) * 2.0;
        q_acc.rgb += q_rgb * q_alpha * q_trans;
        q_acc.a += q_alpha * q_trans;
        q_trans *= 1.0 - q_alpha;
    }
    int q_bg = int(floor(backgroundMode + 0.5));
    vec4 q_back = vec4(0.0);
    if (q_bg == 0) q_back = fx_src(uv);
    else if (q_bg == 1) q_back = vec4(0.0, 0.0, 0.0, 1.0);
    else if (q_bg == 3) q_back = fx_blur_src(uv, 26.0, 24);
    vec4 q_res = q_acc + q_back * (1.0 - q_acc.a);
    q_res.a = clamp(q_acc.a + q_back.a * (1.0 - q_acc.a), 0.0, 1.0);
    if (depthPassAmount > 0.01) {
        float q_dv = gs_depth(uv, fx_straight(fx_src(uv)));
        vec4 q_dpass = fx_out(vec4(vec3(q_dv * q_dv), 1.0));
        q_res = mix(q_res, q_dpass, depthPassAmount * 0.01);
    }
    return q_res;
}

vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    if (v3ShowTransform > 0.5) {
        vec2 q_l = aurea_layer_uv(uv) - 0.5;
        float q_aspect = aurea.layer.xy.x / max(aurea.layer.xy.y, 1.0);
        q_l.x *= q_aspect;
        if (v3KaleidoAmt > 0.01) {
            float q_r = length(q_l);
            float q_a = atan(q_l.y, q_l.x);
            float q_sector = 6.2831853 / max(float(v3KaleidoSegments), 1.0);
            float q_ka = abs(mod(q_a, q_sector) - q_sector * 0.5);
            vec2 q_kp = vec2(cos(q_ka), sin(q_ka)) * q_r;
            q_l = mix(q_l, q_kp, v3KaleidoAmt * 0.01);
        }
        if (abs(v3SwirlAmt) > 0.01) {
            float q_r = length(q_l);
            float q_fall = exp(-q_r * q_r
                               / max(v3SwirlRadius * 0.01, 0.02));
            q_l = fx_rot(q_l, radians(v3SwirlAmt) * q_fall);
        }
        q_l = fx_rot(q_l, -v3Rotation) / max(v3Scale * 0.01, 0.05);
        q_l.x /= q_aspect;
        if (v3FlipH > 0.5) q_l.x = -q_l.x;
        if (v3FlipV > 0.5) q_l.y = -q_l.y;
        q_l += vec2(v3OffsetX, v3OffsetY) * 0.01;
        q_tuv = aurea_uv_from_layer(q_l + 0.5);
    }
    return ir_core_main(q_tuv);
}
