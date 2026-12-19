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


float dust_field(vec2 q_uv) {
    int q_t = int(floor(transitionType + 0.5));
    vec2 q_luv = aurea_layer_uv(q_uv);
    float q_f;
    if (q_t == 0) {
        vec2 q_dir = vec2(cos(linearAngle), sin(linearAngle));
        float q_proj = dot(q_luv - 0.5, q_dir) + 0.5;
        float q_feather = max(linearFeather * 0.01, 0.001);
        q_f = clamp(0.5 + (q_proj - 0.5) / (0.35 + q_feather), 0.0, 1.0);
    } else if (q_t == 2 && imageLayer_connected) {
        vec4 q_img = fx_straight(textureLod(imageLayer, q_uv, 0.0));
        float q_l = clamp(fx_luma(q_img.rgb) * q_img.a, 0.0, 1.0);
        q_f = imageInvert > 0.5 ? q_l : 1.0 - q_l;  // brighter dissolves first
    } else {
        vec2 q_p = (q_luv - 0.5) * noiseScale + seed * 0.37;
        float q_n = ir_noise_type(q_p, noiseAlgorithm, 0.0);
        q_f = clamp(0.5 + q_n * 0.5 * (0.35 + noiseContrast * 0.01), 0.0, 1.0);
    }
    // edge roughness: per-particle jitter of the threshold
    vec2 q_cell = floor(fx_px(q_uv) / max(dustSize, 0.5));
    q_f += (fx_hash(q_cell + seed * 3.1) - 0.5) * roughness * 0.0016;
    return q_f;
}
vec2 dust_disp(vec2 q_uv, float q_age, float q_layerSeed) {
    float q_t = aurea.time.x * distortionSpeed * 0.02
              + distortionEvolution * 0.05;
    vec2 q_luv = aurea_layer_uv(q_uv);
    vec2 q_p = (q_luv - 0.5) * distortionScale + q_layerSeed;
    vec2 q_curl = ir_curl(q_p, q_t);
    vec2 q_noise = ir_noise_type(q_p, distortionNoiseType, q_t) * vec2(0.7, 1.0)
                 + q_curl * 0.55;
    if (turbulenceAmount > 0.01)
        q_noise += ir_curl(q_p * turbulenceScale, q_t * 1.3)
                 * turbulenceAmount * 0.008;
    vec2 q_px = q_noise * distortionAmplitude * q_age
              + vec2(wind, gravity * q_age) * q_age;
    return q_px / aurea.resolution.xy;
}
vec4 ir_core_main(vec2 uv) {
    float q_comp = transitionCompletion * 0.01;
    if (reverseTransition > 0.5) q_comp = 1.0 - q_comp;
    float q_field = dust_field(uv);
    float q_age = q_comp - q_field;
    vec4 q_src = fx_src(uv);
    vec4 q_solid = q_age <= 0.0 ? q_src : vec4(0.0);
    // soft erosion right at the front
    float q_ew = 0.002 + edgeAA * 0.0004;
    float q_edge = smoothstep(q_ew, -q_ew, q_age);
    q_solid = q_src * q_edge;
    vec4 q_dust = vec4(0.0);
    int q_layers = int(particleLayers + 0.5);
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_layers) break;
        float q_lseed = seed + float(q_k) * 13.7;
        float q_speed = 0.75 + 0.35 * float(q_k);
        // inverse-warp: find where this dust pixel came from (2 fixed-point steps)
        vec2 q_guess = uv;
        float q_a = clamp(q_age, 0.0, 1.0);
        for (int q_it = 0; q_it < 2; ++q_it) {
            q_guess = uv - dust_disp(q_guess, q_a * q_speed, q_lseed);
            q_a = clamp(q_comp - dust_field(q_guess), 0.0, 1.0);
        }
        if (q_a <= 0.001) continue;
        vec2 q_cell = floor(fx_px(q_guess) / max(dustSize, 0.5));
        float q_vis = fx_hash(q_cell + q_lseed * 1.7);
        float q_life = clamp(particleLife * 0.01, 0.05, 1.0);
        float q_fade = (1.0 - smoothstep(q_life * 0.45, q_life, q_a))
                     * smoothstep(0.0, 0.02, q_a);
        float q_prob = visibilityProbability * 0.01 * (1.0 - q_a / q_life * 0.75);
        if (q_vis > q_prob) continue;
        vec2 q_cellUv = aurea_px_to_uv((q_cell + 0.5) * max(dustSize, 0.5));
        vec4 q_col = fx_straight(fx_src(q_cellUv));
        if (q_col.a < 0.01) continue;
        float q_ageT = clamp(q_a / q_life, 0.0, 1.0);
        vec3 q_ramp = q_ageT < 0.5
            ? mix(fx_lin(dustColorStart.rgb), fx_lin(dustColorMid.rgb), q_ageT * 2.0)
            : mix(fx_lin(dustColorMid.rgb), fx_lin(dustColorEnd.rgb), q_ageT * 2.0 - 1.0);
        float q_gn = ir_fbm(aurea_layer_uv(q_cellUv) * gradientNoiseScale
                            + q_lseed, 3);
        float q_gamt = clamp(gradientRampAmount * 0.01
                             * (1.0 + q_gn * gradientNoiseAmount * 0.02),
                             0.0, 1.0);
        vec3 q_rampCol = q_ramp * (0.35 + fx_luma(q_col.rgb));
        int q_gb = int(floor(gradientBlendMode + 0.5));
        if (q_gb == 1) q_rampCol = q_col.rgb + q_rampCol;
        else if (q_gb == 2) q_rampCol = q_col.rgb * q_rampCol * 2.2;
        else if (q_gb == 3)
            q_rampCol = q_col.rgb + q_rampCol - q_col.rgb * q_rampCol;
        q_col.rgb = mix(q_col.rgb, q_rampCol, q_gamt);
        float q_shine = step(1.0 - shineDensity * 0.01,
                             fx_hash(q_cell + q_lseed * 5.3 + 91.0));
        q_col.rgb += q_shine * shineAmount * 0.01 * q_fade
                   * mix(fx_lin(shineColor.rgb), q_ramp, 0.5);
        float q_z = 1.0 + windZ * 0.01 * q_a;
        float q_alpha = q_col.a * particleOpacity * 0.01 * q_fade * q_z;
        q_dust.rgb += q_col.rgb * q_alpha * (1.0 - q_dust.a);
        q_dust.a += q_alpha * (1.0 - q_dust.a);
    }
    int q_dm = int(floor(drawMode + 0.5));
    if (q_dm == 1) return q_dust;
    if (q_dm == 2) return q_solid;
    return q_solid + q_dust * (1.0 - q_solid.a);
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
