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

float gx_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
int gx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 12;
    if (q_i == 1) return 24;
    if (q_i == 2) return 40;
    return 56;
}
vec2 gx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
vec3 gx_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 gx_hue(vec3 q_c, float q_deg) {
    if (abs(q_deg) < 0.01) return q_c;
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_deg / 360.0);
    return fx_hsv2rgb(q_hsv);
}
vec3 gx_contrast(vec3 q_c, float q_amt) {
    // q_amt -1..1, filmic-ish S around 0.18 linear pivot
    float q_k = 1.0 + q_amt * 1.6;
    vec3 q_x = max(q_c, vec3(0.0)) / 0.18;
    vec3 q_y = pow(q_x, vec3(q_k));
    return q_y * 0.18 / (1.0 + abs(q_amt) * 0.35 * max(q_y - 1.0, vec3(0.0)));
}
float gx_softknee(float q_x, float q_thresh, float q_soft) {
    return smoothstep(q_thresh, q_thresh + max(q_soft, 0.001), q_x);
}
vec4 gx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    q_c *= exp2(finishExposure);
    q_c = gx_contrast(q_c, finishContrast * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(finishGamma, 0.05)));
    q_c *= vec3(1.0 + finishTemp * 0.0018, 1.0, 1.0 - finishTemp * 0.0018);
    q_c = gx_sat(q_c, finishSaturation * 0.01);
    q_c = gx_hue(q_c, finishHue);
    if (finishGlow > 0.1) {
        vec4 q_blur = fx_straight(fx_blur_src(q_uv, 26.0, 20));
        vec3 q_bright = q_blur.rgb * gx_softknee(fx_luma(q_blur.rgb), 0.25, 0.6);
        q_c += q_bright * finishGlow * 0.01;
        q_a = max(q_a, clamp(q_blur.a * finishGlow * 0.004, 0.0, 1.0));
    }
    if (finishGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(q_uv)) + finishSeed * 17.31
                            + floor(aurea.time.y) * 0.37) - 0.5;
        float q_l = fx_luma(q_c);
        q_c = max(q_c + q_g * finishGrain * 0.004 * (1.2 - clamp(q_l, 0.0, 1.0)), vec3(0.0));
    }
    if (finishVignette > 0.1) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_v = smoothstep(0.95, 0.35, length(q_d) * 1.35);
        q_c *= mix(1.0, q_v, finishVignette * 0.01);
    }
    if (finishFade > 0.1) {
        float q_f = finishFade * 0.01;
        q_c = q_c * (1.0 - q_f * 0.55) + vec3(0.09) * q_f;
    }
    vec4 q_out = vec4(q_c, q_a);
    float q_m = clamp(mixAmount * 0.01, 0.0, 1.0);
    return mix(q_orig, q_out, q_m);
}

float ga_h(float q_n) { return fx_hash1(q_n * 0.731 + 3.17); }
vec3 ga_r3(float q_n) {
    return vec3(ga_h(q_n), ga_h(q_n + 19.19), ga_h(q_n + 47.73));
}
float ga_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 ga_c(vec2 q_uv) { return (q_uv - 0.5) * vec2(ga_aspect(), 1.0); }
vec3 ga_grad(vec3 q_a, vec3 q_b, vec3 q_c, float q_t) {
    return q_t < 0.5 ? mix(q_a, q_b, q_t * 2.0) : mix(q_b, q_c, q_t * 2.0 - 1.0);
}
float ga_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_ab = q_b - q_a;
    q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
    return length(q_p - (q_a + q_ab * q_t));
}
vec3 ga_rot(vec3 q_p, float q_rx, float q_ry, float q_rz) {
    float q_c = cos(q_rz); float q_s = sin(q_rz);
    q_p.xy = mat2(q_c, -q_s, q_s, q_c) * q_p.xy;
    q_c = cos(q_ry); q_s = sin(q_ry);
    q_p.xz = mat2(q_c, -q_s, q_s, q_c) * q_p.xz;
    q_c = cos(q_rx); q_s = sin(q_rx);
    q_p.yz = mat2(q_c, -q_s, q_s, q_c) * q_p.yz;
    return q_p;
}
float ga_overlife(float q_mode, float q_t) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return smoothstep(0.0, 0.25, q_t) * (1.0 - smoothstep(0.7, 1.0, q_t));
    if (q_m == 2) return 1.0 - q_t;
    if (q_m == 3) return q_t;
    if (q_m == 4) return sin(q_t * 3.14159265);
    if (q_m == 5) return smoothstep(0.0, 0.08, q_t) * (1.0 - smoothstep(0.92, 1.0, q_t));
    return 1.0;
}
vec3 ga_turb(vec3 q_p, float q_t, float q_seed) {
    return vec3(
        sin(q_p.y * 0.011 + q_t * 1.7 + q_seed) + 0.5 * sin(q_p.z * 0.023 - q_t * 2.3),
        sin(q_p.z * 0.013 - q_t * 1.3 + q_seed * 1.7) + 0.5 * sin(q_p.x * 0.019 + q_t * 1.9),
        sin(q_p.x * 0.012 + q_t * 1.1 + q_seed * 2.3) + 0.5 * sin(q_p.y * 0.021 - q_t * 1.5));
}

vec4 aurea_main(vec2 q_uv) {
    vec4 q_acc = fx_straight(textureLod(fxb, q_uv, 0.0));
    q_acc.rgb *= q_acc.a;
    float q_s = aurea.region.w / 1080.0;
    vec2 q_px = fx_px(q_uv);
    float q_tnow = aurea.time.x;
    int q_shape = int(floor(baseForm + 0.5));
    int q_type = int(floor(particleType + 0.5));
    int q_mapMode = int(floor(mapMode + 0.5));
    float q_nx = max(float(particlesX), 2.0);
    float q_ny = max(float(particlesY), 2.0);
    float q_nz = max(float(particlesZ), 1.0);
    float q_total = q_nx * q_ny * q_nz;
    for (int q_i = 0; q_i < 56; ++q_i) {
        float q_slot = float(q_i + 112);
        float q_idx = floor(q_slot * max(q_total, 168.0) / 168.0);
        if (q_total < 168.0 && q_slot >= q_total) continue;
        float q_id = q_idx + seed * 97.3;
        vec3 q_r = ga_r3(q_id);
        float q_gx = mod(q_idx, q_nx);
        float q_gy = mod(floor(q_idx / q_nx), q_ny);
        float q_gz = floor(q_idx / (q_nx * q_ny));
        vec2 q_gridUV = vec2(q_gx / max(q_nx - 1.0, 1.0), q_gy / max(q_ny - 1.0, 1.0));
        vec3 q_pos;
        if (q_shape == 1) {           // strings: dense rows
            float q_row = mod(q_idx, q_ny);
            float q_col = fract(q_idx * 0.6180339 + q_r.x * 0.02);
            q_gridUV = vec2(q_col, q_row / max(q_ny - 1.0, 1.0));
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_gz / max(q_nz, 1.0) - 0.5) * formSizeZ);
        } else if (q_shape == 2) {    // layered sphere, fibonacci
            float q_f = (q_idx + 0.5) / max(q_total, 1.0);
            float q_phi = acos(clamp(1.0 - 2.0 * q_f, -1.0, 1.0));
            float q_theta = q_idx * 2.39996323;
            float q_layer = 0.55 + 0.45 * fract(q_idx * 0.37);
            q_pos = vec3(sin(q_phi) * cos(q_theta) * formSizeX * 0.5,
                         cos(q_phi) * formSizeY * 0.5,
                         sin(q_phi) * sin(q_theta) * formSizeZ) * q_layer;
            q_gridUV = vec2(fract(q_theta / 6.2831853), q_f);
        } else if (q_shape == 3) {    // cylinder
            float q_a = q_gridUV.x * 6.2831853;
            q_pos = vec3(cos(q_a) * formSizeX * 0.5,
                         (q_gridUV.y - 0.5) * formSizeY,
                         sin(q_a) * formSizeZ * 0.5);
        } else if (q_shape == 4) {    // torus
            float q_a = q_gridUV.x * 6.2831853;
            float q_b = q_gridUV.y * 6.2831853;
            float q_ring = formSizeX * 0.36;
            float q_tube = formSizeY * 0.20;
            q_pos = vec3((q_ring + q_tube * cos(q_b)) * cos(q_a),
                         q_tube * sin(q_b),
                         (q_ring + q_tube * cos(q_b)) * sin(q_a) * formSizeZ / max(formSizeX, 1.0));
        } else {                      // box grid / layer
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_nz > 1.0 ? q_gz / (q_nz - 1.0) - 0.5 : 0.0) * formSizeZ);
        }
        // layer map (colour / displacement / size / audio-style pulse)
        vec3 q_col = mix(particleColor.rgb, colorAlt.rgb, q_gridUV.y);
        float q_mapV = 0.0;
        if (q_mapMode > 0 && mapLayer_connected) {
            vec4 q_mc = fx_straight(textureLod(mapLayer, q_gridUV, 0.0));
            q_mapV = fx_luma(q_mc.rgb) * q_mc.a;
            if (q_shape == 5 && q_mc.a < mapThreshold * 0.01) continue;
            if (q_mapMode == 2) q_col = mix(q_col, q_mc.rgb, clamp(mapStrength * 0.01, 0.0, 1.0));
        } else if (q_mapMode == 3) {
            // no layer: synthetic spectrum bars, audio-reactive feel
            float q_bar = floor(q_gridUV.x * 24.0);
            float q_lvl = 0.5 + 0.5 * sin(q_tnow * (2.0 + ga_h(q_bar) * 5.0) + q_bar * 1.7);
            q_mapV = q_lvl * smoothstep(1.0, 0.15, q_gridUV.y + (1.0 - q_lvl) * 0.55);
        }
        if (q_shape == 5 && !mapLayer_connected) {
            // fallback text-ish mask: ring + bar glyphs from source alpha
            vec4 q_sc = fx_src(q_gridUV);
            if (q_sc.a < mapThreshold * 0.01) continue;
        }
        // fractal field displacement
        vec2 q_fp = q_pos.xy * 0.0016 * fractalScale * 0.01
                  + vec2(q_tnow * flowEvolution * 0.22, q_tnow * flowEvolution * 0.13);
        float q_f = fx_fbm(q_fp, int(fractalComplexity + 0.5));
        q_f = pow(clamp(q_f, 0.0, 1.5), fractalGamma);
        float q_disp = (q_f - 0.5) * 2.0 * fractalDisplace;
        if (q_mapMode == 1 || q_mapMode == 3)
            q_disp += (q_mapV - mapThreshold * 0.01) * mapStrength * 2.2;
        q_pos.z += q_disp;
        q_pos.xy += ga_turb(q_pos, q_tnow * flowEvolution, q_id).xy * abs(fractalDisplace) * 0.10;
        // disperse + twist
        q_pos += normalize(q_r * 2.0 - 1.0 + vec3(0.001)) * disperse
               * (0.3 + ga_h(q_id + disperseSeed));
        float q_tw = radians(twist) * (q_pos.y / max(formSizeY, 1.0));
        float q_cs = cos(q_tw); float q_sn = sin(q_tw);
        q_pos.xz = mat2(q_cs, -q_sn, q_sn, q_cs) * q_pos.xz;
        // spherical field
        vec3 q_sph = vec3((sphPos - formPos) * aurea.region.zw / max(q_s, 0.01), 0.0);
        vec3 q_to = q_pos - q_sph;
        float q_sd = length(q_to);
        q_pos += normalize(q_to + vec3(0.001)) * sphStrength
               * exp(-q_sd * q_sd / max(sphRadius * sphRadius, 1.0));
        // kaleidospace fold
        if (kaleido > 0.5) {
            float q_k = kaleido * 0.01;
            q_pos.x = mix(q_pos.x, abs(q_pos.x) - formSizeX * 0.18, q_k);
            q_pos.z = mix(q_pos.z, abs(q_pos.z) - formSizeZ * 0.18, q_k);
        }
        q_pos = ga_rot(q_pos, radians(formRotX), radians(formRotY + worldRotY), radians(formRotZ));
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_pos.z, 140.0);
        vec2 q_center = formPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        float q_size = particleSize * (1.0 - sizeRandom * 0.01 * q_r.y);
        q_size *= 1.0 + fractalAffectSize * 0.01 * (q_f - 0.5);
        if (q_mapMode == 2 || q_mapMode == 3) q_size *= 0.55 + q_mapV * mapStrength * 0.014;
        if (q_shape == 1) q_size *= 0.45 + stringWidth * 0.011;
        float q_dof = dofEnable > 0.5
            ? clamp(abs(q_pos.z - focusDistance) / 900.0, 0.0, 2.0) * aperture * 0.01 : 0.0;
        q_size = max(q_size * (1.0 + q_dof * 1.7) * q_s * q_persp, 0.6);
        float q_op = particleOpacity * 0.01;
        q_op *= 1.0 - fractalAffectOpacity * 0.01 * clamp(0.5 - q_f, 0.0, 1.0);
        q_op *= exp(-q_dof * 0.9) * smoothstep(nearFarFade, nearFarFade * 0.3, abs(q_pos.z));
        q_col = gx_hue(q_col, (q_r.z - 0.5) * colorRandom * 1.8);
        vec2 q_d = q_px - q_center;
        float q_dist = length(q_d);
        float q_shapeA = 0.0;
        if (q_type == 2) {
            vec2 q_ad = abs(q_d);
            q_shapeA = clamp(exp(-q_dist * q_dist / max(q_size * q_size * 0.5, 0.4))
                + 0.8 * (exp(-q_ad.y * q_ad.y / max(q_size * 0.35, 0.4)) * exp(-q_ad.x / max(q_size * 3.0, 1.0))
                       + exp(-q_ad.x * q_ad.x / max(q_size * 0.35, 0.4)) * exp(-q_ad.y / max(q_size * 3.0, 1.0))), 0.0, 1.4);
        } else if (q_type == 3) {
            float q_tt;
            vec2 q_dir2 = normalize(vec2(q_pos.x, q_pos.y * 0.4) + vec2(0.001));
            float q_sd2 = ga_seg(q_px, q_center - q_dir2 * q_size * 2.4,
                                 q_center + q_dir2 * q_size * 2.4, q_tt);
            q_shapeA = exp(-q_sd2 * q_sd2 / max(q_size * q_size * 0.3, 0.4));
        } else if (q_type == 4 && spriteLayer_connected) {
            vec2 q_suv = q_d / max(q_size * 2.0, 1.0) + 0.5;
            if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) continue;
            vec4 q_sc = fx_straight(textureLod(spriteLayer, q_suv, 0.0));
            q_col = q_sc.rgb; q_shapeA = q_sc.a;
        } else if (q_type == 0) {
            float q_rr = q_dist / max(q_size, 0.6);
            if (q_rr > 1.0) continue;
            q_col *= 0.35 + 0.85 * sqrt(max(1.0 - q_rr * q_rr, 0.0));
            q_shapeA = smoothstep(1.0, 0.9, q_rr);
        } else {
            q_shapeA = exp(-q_dist * q_dist / max(q_size * q_size, 0.4));
            q_col *= 1.0 + glowAmount * 0.012 * exp(-q_dist / max(q_size * 2.6, 1.0));
        }
        float q_a = clamp(q_shapeA * q_op * effectOpacity * 0.01, 0.0, 1.0);
        if (q_a < 0.0015) continue;
        vec3 q_under = q_acc.rgb / max(q_acc.a, 1e-4);
        q_acc.rgb += fx_blend(q_under, q_col, gx_blend_mode(transferMode)) * q_a;
        q_acc.a = clamp(q_acc.a + q_a, 0.0, 1.0);
    }
    return q_acc;
}
