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


// Nebulosity core (hard-effects pass): true 3D fbm density with domain
// warp, ray/sphere bounds, Henyey-Greenstein phase, light-march
// self-shadowing toward both lights, proper transmittance + alpha.
float neb_hash3(vec3 p) {
    p = fract(p * vec3(0.3183099, 0.3678794, 0.1414214));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float neb_noise3d(vec3 p) {
    vec3 i = floor(p); vec3 f = fract(p);
    vec3 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(neb_hash3(i), neb_hash3(i + vec3(1, 0, 0)), u.x),
                   mix(neb_hash3(i + vec3(0, 1, 0)), neb_hash3(i + vec3(1, 1, 0)), u.x), u.y),
               mix(mix(neb_hash3(i + vec3(0, 0, 1)), neb_hash3(i + vec3(1, 0, 1)), u.x),
                   mix(neb_hash3(i + vec3(0, 1, 1)), neb_hash3(i + vec3(1, 1, 1)), u.x), u.y), u.z);
}
float neb_fbm3(vec3 p, int oct) {
    float v = 0.0; float a = 0.5; float norm = 0.0;
    for (int i = 0; i < 6; ++i) {
        if (i >= oct) break;
        v += a * neb_noise3d(p);
        norm += a;
        p = p * 2.03 + vec3(11.3, 7.9, 5.1);
        a *= 0.52;
    }
    return v / max(norm, 0.001);
}
float neb_noise3(vec3 q_p, float q_type, float q_evo) {
    int q_t = int(floor(q_type + 0.5));
    if (q_t == 2) {
        vec2 q_id; vec2 q_w = ir_worley(q_p.xy * 1.6 + q_p.z * 0.7 + q_evo * 0.2, q_id);
        return clamp(1.0 - q_w.x, 0.0, 1.0);
    }
    float q_n = neb_fbm3(q_p + q_evo * vec3(0.31, 0.17, 0.23), 5);
    if (q_t == 1) {
        float q_r = length(q_p.xz);
        q_n += 0.28 * sin(q_r * 5.0 - atan(q_p.z, q_p.x) * 2.0 + q_evo * 2.0);
    }
    if (q_t == 3) q_n = 1.0 - abs(q_n * 2.0 - 1.0);   // ridged
    return clamp(q_n, 0.0, 1.0);
}
float neb_density(vec3 q_p, float q_evo) {
    float q_ang = spiralAmount * 0.012 * q_p.y;
    float q_ca = cos(q_ang); float q_sa = sin(q_ang);
    q_p.xz = mat2(q_ca, q_sa, -q_sa, q_ca) * q_p.xz;
    vec3 q_q = q_p / vec3(max(formWidth, 5.0) * 0.01,
                          max(formScaleY, 5.0) * 0.01
                          * max(formHeight, 5.0) * 0.01,
                          max(formDepth, 5.0) * 0.01);
    float q_r = baseForm < 0.5 ? length(q_q)
                               : max(max(abs(q_q.x), abs(q_q.y)), abs(q_q.z));
    float q_rad = diameter * 0.015;
    float q_shape = smoothstep(q_rad, q_rad * (1.0 - densityFeather * 0.007), q_r);
    if (q_shape <= 0.001) return 0.0;
    vec3 q_np = q_p * noiseScale + seed * 0.37;
    // domain warp: billowing structure instead of blobby fbm
    vec3 q_warp = vec3(neb_fbm3(q_np * 0.9 + 3.1, 3),
                       neb_fbm3(q_np * 0.9 + 7.7, 3),
                       neb_fbm3(q_np * 0.9 + 13.3, 3)) - 0.5;
    q_np += q_warp * 1.35;
    float q_n = neb_noise3(q_np, noise1Type, q_evo) * noise1Amount * 0.01
              * noise1Enabled;
    if (noise2Amount > 0.5)
        q_n += neb_noise3(q_np * 2.13 + 7.7, noise2Type, q_evo * 1.3)
             * noise2Amount * 0.01 * noise2Enabled;
    if (noise3Amount > 0.5)
        q_n += neb_noise3(q_np * 4.31 + 19.1, noise3Type, q_evo * 0.7)
             * noise3Amount * 0.01 * noise3Enabled;
    float q_d = (q_n - 0.72 + densityOffset * 0.01) * densityContrast * 0.01;
    return clamp(q_d, 0.0, 1.6) * q_shape;
}
float neb_light_trans(vec3 p, vec3 lightPos, float evo) {
    vec3 toL = lightPos - p;
    float dist = length(toL);
    vec3 dir = toL / max(dist, 0.001);
    float od = 0.0;
    float stepLen = dist / 5.0;
    for (int i = 1; i <= 5; ++i) {
        od += neb_density(p + dir * (float(i) - 0.5) * stepLen, evo) * stepLen;
    }
    return exp(-od * scatteringDensity * 0.055);
}
vec4 ir_core_main(vec2 uv) {
    vec2 q_uv = uv;
    if (mosaicAmount > 0.5) {
        vec2 q_cell = mosaicAmount / aurea.resolution.xy;
        q_uv = (floor(uv / q_cell) + 0.5) * q_cell;
    }
    vec2 q_luv = aurea_layer_uv(q_uv);
    q_luv = vec2(0.5) + fx_rot(q_luv - transformPosition,
                               transformRotation)
          / max(transformScale * 0.01, 0.05);
    float q_aspect = aurea.layer.xy.x / max(aurea.layer.xy.y, 1.0);
    vec3 q_ro = vec3(0.0, 0.0, -3.2);
    vec3 q_rd = normalize(vec3((q_luv.x - 0.5) * 2.0 * q_aspect,
                               (0.5 - q_luv.y) * 2.0, 1.9));
    float q_evo = evolution * 0.05 + aurea.time.x * 0.03;
    float q_mask = 1.0;
    if (layerMaskMode > 0.5 && maskLayer_connected) {
        float q_ma = textureLod(maskLayer, q_uv, 0.0).a;
        float q_mb = layerMaskMode < 1.5 ? 1.0 - q_ma : q_ma;
        q_mask = maskingMode < 0.5 ? clamp(q_mb * 1.25 - 0.12, 0.0, 1.0)
                                   : q_mb;
    }
    vec3 q_l1 = vec3((light1Position.x - 0.5) * 2.4, (0.5 - light1Position.y) * 1.8, 0.4);
    vec3 q_l2 = vec3((light2Position.x - 0.5) * 2.4, (0.5 - light2Position.y) * 1.8, 0.4);
    vec3 q_absorb = fx_lin(absorptionColor.rgb);
    vec3 q_em1 = fx_lin(emissionColor1.rgb);
    vec3 q_em2 = fx_lin(emissionColor2.rgb);
    // ray bounds from the form sphere (no wasted steps in empty space)
    float q_bound = diameter * 0.015
                  * max(max(formWidth, formHeight * formScaleY * 0.01), formDepth) * 0.01
                  * 1.25;
    float q_bq = dot(q_ro, q_rd);
    float q_cq = dot(q_ro, q_ro) - q_bound * q_bound;
    float q_disc = q_bq * q_bq - q_cq;
    vec3 q_col = vec3(0.0);
    float q_trans = 1.0;
    if (q_disc > 0.0 && q_mask > 0.001) {
        float q_t0 = max(-q_bq - sqrt(q_disc), 0.05);
        float q_t1 = -q_bq + sqrt(q_disc);
        int q_steps = int(clamp(maxSteps, 12.0, 64.0) + 0.5);
        float q_dt = (q_t1 - q_t0) / float(q_steps);
        float q_jitter = fract(fx_hash(floor(fx_px(q_uv)) + seed)
                               + jitterAmount * 0.01 * 0.5);
        for (int q_i = 0; q_i < 64; ++q_i) {
            if (q_i >= q_steps || q_trans < 0.008) break;
            float q_t = q_t0 + (float(q_i) + q_jitter) * q_dt;
            vec3 q_p = q_ro + q_rd * q_t;
            float q_dens = neb_density(q_p, q_evo) * q_mask;
            if (q_dens <= 0.001) continue;
            float q_sigma = q_dens * scatteringDensity * 0.085;
            float q_alpha = 1.0 - exp(-q_sigma * q_dt * 3.2);
            float q_emT = clamp(q_dens * 1.15, 0.0, 1.0);
            int q_eb = int(floor(emissionGradientBase + 0.5));
            if (q_eb == 1) q_emT = clamp(1.0 - length(q_p) * 0.55, 0.0, 1.0);
            else if (q_eb == 2)
                q_emT = neb_noise3(q_p * 1.7 + seed, 0.0, q_evo);
            vec3 q_em = mix(q_em1, q_em2, q_emT) * emissionAmount * 0.01;
            if (emissionMode > 0.5 && emissionMode < 1.5 && emissionLayer_connected) {
                vec2 q_euv = vec2(clamp(q_p.x * 0.32 + 0.5, 0.0, 1.0),
                                  clamp(0.5 - q_p.y * 0.32, 0.0, 1.0));
                q_em = fx_straight(textureLod(emissionLayer, q_euv, 0.0)).rgb;
            } else if (emissionMode > 1.5) {
                q_em = q_em2;
            }
            // self-shadowed scattering from both lights + HG phase
            float q_lt1 = neb_light_trans(q_p, q_l1, q_evo);
            float q_lt2 = neb_light_trans(q_p, q_l2, q_evo);
            vec3 q_ld1 = normalize(q_l1 - q_p);
            vec3 q_ld2 = normalize(q_l2 - q_p);
            float q_g = 0.45;
            float q_ph1 = (1.0 - q_g * q_g)
                / pow(1.0 + q_g * q_g - 2.0 * q_g * dot(q_rd, q_ld1), 1.5);
            float q_ph2 = (1.0 - q_g * q_g)
                / pow(1.0 + q_g * q_g - 2.0 * q_g * dot(q_rd, q_ld2), 1.5);
            vec3 q_light = fx_lin(light1Color.rgb) * light1Intensity * 0.01
                         * exp(-length(q_p - q_l1) * 1.15 * lightFalloff * 0.01)
                         * q_lt1 * q_ph1 * 0.55
                         + fx_lin(light2Color.rgb) * light2Intensity * 0.01
                         * exp(-length(q_p - q_l2) * 1.15 * lightFalloff * 0.01)
                         * q_lt2 * q_ph2 * 0.55;
            vec3 q_scat = q_em * (0.30 + q_dens * 0.85)
                        + q_light * q_dens * 1.9;
            // coloured absorption: transmittance tinted by absorption colour
            vec3 q_abs = mix(vec3(1.0), 0.35 + q_absorb * 1.6, 0.55);
            q_col += q_trans * q_alpha * q_scat;
            q_trans *= exp(-q_sigma * q_dt * 3.2
                           * (0.35 + fx_luma(q_absorb) * 1.6));
            q_col *= mix(vec3(1.0), q_abs, q_alpha * 0.22);
        }
    }
    vec3 q_stars = vec3(0.0);
    float q_starA = 0.0;
    if (starsAmount > 0.01) {
        vec2 q_sp = q_luv * vec2(q_aspect, 1.0) * 90.0 / max(starsSize, 0.3);
        vec2 q_cell = floor(q_sp);
        vec2 q_pos = fx_hash2(q_cell + seed * 2.9);
        float q_dist = length(fract(q_sp) - q_pos);
        float q_bright = pow(fx_hash(q_cell + seed + 31.0), 14.0);
        float q_twinkle = 0.75 + 0.25 * sin(aurea.time.x * 2.0
                                            + fx_hash(q_cell) * 40.0);
        float q_star = q_bright * q_twinkle
                     * smoothstep(0.28, 0.0, q_dist) * starsAmount * 0.035
                     * starsCount * 0.01;
        q_stars = vec3(0.85, 0.9, 1.0) * q_star;
        q_starA = clamp(q_star, 0.0, 1.0);
        if (fastStarsAmount > 0.01) {
            vec2 q_fp = q_luv * vec2(q_aspect, 1.0) * 260.0;
            float q_fh = fx_hash(floor(q_fp) + seed * 4.7);
            q_stars += vec3(0.9) * step(0.997, q_fh)
                     * fastStarsAmount * 0.012;
        }
    }
    vec3 q_rgb = q_col + q_stars * q_trans;
    float q_alpha = clamp((1.0 - q_trans) + q_starA * q_trans, 0.0, 1.0);
    if (zDepthNear > 0.01 || zDepthFar < 99.9) {
        float q_zf = clamp(((1.0 - q_trans) * 100.0 - zDepthNear)
                           / max(zDepthFar - zDepthNear, 1.0), 0.0, 1.0);
        q_rgb *= q_zf;
        q_alpha *= q_zf;
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), q_alpha));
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
