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

float sb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int sb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
vec2 sb_mirror_uv(vec2 q_uv) {
    vec2 q_w = mod(q_uv, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
// RGB <-> YIQ (NTSC). Chroma lives in I/Q so it can be smeared/delayed
// while luma stays sharp: the core of composite/VHS looks.
vec3 sb_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 sb_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
// 7-segment digit, q_p in cell space 0..1, returns coverage.
float sb_seg_digit(vec2 q_p, float q_digit) {
    int q_d = int(floor(q_digit + 0.5));
    float q_a = 1.0; float q_b = 1.0; float q_c = 1.0; float q_dd = 1.0;
    float q_e = 1.0; float q_f = 1.0; float q_g = 1.0;
    if (q_d == 0) { q_g = 0.0; }
    else if (q_d == 1) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 2) { q_c = 0.0; q_f = 0.0; }
    else if (q_d == 3) { q_e = 0.0; q_f = 0.0; }
    else if (q_d == 4) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; }
    else if (q_d == 5) { q_b = 0.0; q_e = 0.0; }
    else if (q_d == 6) { q_b = 0.0; }
    else if (q_d == 7) { q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 9) { q_e = 0.0; }
    float q_t = 0.16;
    float q_hseg = step(abs(q_p.x - 0.5), 0.42);
    float q_vseg = step(abs(q_p.y - 0.25), 0.25) + step(abs(q_p.y - 0.75), 0.25);
    float q_cov = 0.0;
    q_cov = max(q_cov, q_a * q_hseg * step(abs(q_p.y - 0.06), q_t * 0.5));
    q_cov = max(q_cov, q_g * q_hseg * step(abs(q_p.y - 0.5), q_t * 0.5));
    q_cov = max(q_cov, q_dd * q_hseg * step(abs(q_p.y - 0.94), q_t * 0.5));
    q_cov = max(q_cov, q_f * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_b * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_e * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    q_cov = max(q_cov, q_c * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    return q_cov * step(0.0, q_vseg);
}

vec2 dm_field(vec2 uv, vec2 blockId, float t) {
    // 56 named algorithms (documented families): Default 0-3, Zoom 4-6,
    // Random Blocks 7-10, Spatial 11-22, Average 23-34, Mirror 35-39,
    // Sweep 40-43, Sin/Cos 44-54, Experimental Swap 55. Each variant
    // changes axis mask, sign, scale or waveform of its family field.
    int algo = int(floor(algorithm + 0.5));
    vec2 center = vec2(zoomCenterX, zoomCenterY) * 0.01;
    float rnd = fx_hash(blockId + seed * 0.37);
    float rnd2 = fx_hash(blockId * 1.71 + seed * 0.53);
    float accel = 1.0 + acceleration * 0.01 * fract(t * 0.5);
    vec2 dir = vec2(cos(motionAngle), sin(motionAngle));
    vec2 d = uv - center;
    vec2 v = dir * 0.5;
    if (algo < 4) {             // Default
        if (algo == 0) v = dir * (0.4 + rnd * 0.6)
                         + vec2(rnd2 - 0.5, rnd - 0.5) * 0.35;
        else if (algo == 1) v = vec2(rnd - 0.5, rnd2 - 0.5) * 1.4 + dir * 0.4;
        else if (algo == 2) v = vec2(0.0, (rnd - 0.25) * 1.8);
        else v = vec2((rnd2 - 0.25) * 1.8, 0.0);
    } else if (algo < 7) {      // Zoom / Shear
        if (algo == 4) v = d * 2.2;
        else if (algo == 5) v = d * (1.4 + sin(t * 2.4) * 1.2);
        else v = vec2(d.y * 2.4, d.x * 0.7);
    } else if (algo < 11) {     // Random Blocks 1-4 (seed/scale variants)
        float q_s = 1.2 + float(algo - 7) * 0.55;
        float q_r = fx_hash(blockId * (1.0 + float(algo - 7) * 0.37)
                            + seed * 0.53);
        v = vec2(q_r - 0.5, rnd2 - 0.5) * q_s;
        if (algo >= 9) v = floor(v * 4.0) / 4.0;
    } else if (algo < 23) {     // Spatial multiply-by-position variants
        vec2 q_m = vec2(uv.x, uv.y);
        if (algo == 11) v = vec2(q_m.x * 1.6 - 0.4, 0.25);
        else if (algo == 12) v = vec2(q_m.x * 1.8 - 0.5, 0.0);
        else if (algo == 13) v = vec2(0.25, q_m.y * 1.6 - 0.4);
        else if (algo == 14) v = vec2(0.0, q_m.y * 1.8 - 0.5);
        else if (algo == 15) v = vec2((1.0 - q_m.x) * 1.6 - 0.4, 0.25);
        else if (algo == 16) v = vec2((1.0 - q_m.x) * 1.8 - 0.5, 0.0);
        else if (algo == 17) v = vec2(0.25, (1.0 - q_m.y) * 1.6 - 0.4);
        else if (algo == 18) v = vec2(0.0, (1.0 - q_m.y) * 1.8 - 0.5);
        else if (algo == 19) v = (q_m - 0.25) * 1.7;
        else if (algo == 20) v = (0.75 - q_m) * 1.7;
        else if (algo == 21) v = vec2(q_m.x - 0.25, 0.75 - q_m.y) * 1.7;
        else v = vec2(0.75 - q_m.x, q_m.y - 0.25) * 1.7;
        float q_a = fx_noise(uv * 3.0 + seed * 0.11) * 6.2831853;
        v += vec2(cos(q_a), sin(q_a)) * 0.22;
    } else if (algo < 35) {     // Average / Add previous & neighbours
        float q_n = algo < 28 ? float(algo - 22) * 2.0
                  : algo < 32 ? float(algo - 27) : float(algo - 29) * 3.0;
        float q_pull = algo >= 32 ? -0.55 : 0.7;
        v = -d * q_pull * (0.55 + q_n * 0.09) + dir * 0.2
          + vec2(rnd - 0.5, rnd2 - 0.5) * (0.3 / max(q_n, 1.0));
        if (algo >= 28 && algo < 32)
            v += vec2(sin(uv.y * 14.0), cos(uv.x * 14.0)) * 0.12 * q_n;
    } else if (algo < 40) {     // Mirror variants
        if (algo == 35) v = vec2(sign(d.x), sign(d.y)) * 0.55;
        else if (algo == 36) v = vec2(-abs(d.x) * 2.0, 0.1);
        else if (algo == 37) v = vec2(abs(d.x) * 2.0, 0.1);
        else if (algo == 38) v = vec2(0.1, -abs(d.y) * 2.0);
        else v = vec2(0.1, abs(d.y) * 2.0);
    } else if (algo < 44) {     // Sweep variants
        if (algo == 40) v = vec2(1.2, (rnd - 0.5) * 0.2);
        else if (algo == 41) v = vec2(-1.2, (rnd - 0.5) * 0.2);
        else if (algo == 42) v = vec2((rnd2 - 0.5) * 0.2, 1.2);
        else v = vec2((rnd2 - 0.5) * 0.2, -1.2);
    } else if (algo < 55) {     // Sin / cos variants
        float q_taper = smoothstep(0.0, 1.0, uv.x);
        if (algo == 44) v = vec2(sin((uv.y - 0.5) * 18.0 + t * 2.0), 0.3) * 0.8;
        else if (algo == 45) v = vec2(sin((uv.y - 0.5) * 18.0 + t * 2.0), 0.0) * 0.9;
        else if (algo == 46) v = vec2(0.3, sin((uv.x - 0.5) * 18.0 - t * 1.7)) * 0.8;
        else if (algo == 47) v = vec2(0.0, sin((uv.x - 0.5) * 18.0 - t * 1.7)) * 0.9;
        else if (algo == 48) v = vec2(sin(t * 3.0 + uv.y * 9.0), 0.0) * 0.9;
        else if (algo == 49) v = vec2(0.0, sin(t * 2.6 + uv.x * 9.0)) * 0.9;
        else if (algo == 50) v = vec2(sin(uv.y * 22.0 + t * 2.0) * q_taper, 0.0);
        else if (algo == 51) v = vec2(sin(uv.y * 34.0 - t * 3.0) * q_taper * q_taper, 0.15);
        else if (algo == 52) v = vec2(sin(uv.y * 12.0 + t * 1.4) * pow(q_taper, 3.0), -0.15);
        else if (algo == 53) v = vec2(cos(uv.x * 18.0 - t * 1.7),
                                      sin(uv.y * 22.0 + t * 2.0)) * 0.8;
        else v = vec2(sin(uv.y * 22.0 + t * 2.0),
                      cos(uv.x * 18.0 - t * 1.7)) * 0.8;
    } else {                    // Swap (Experimental)
        vec2 swapId = vec2(floor(rnd * 8.0), floor(rnd2 * 8.0)) / 8.0;
        v = (swapId - uv) * (swapAmount * 0.01) * 1.6;
    }
    if (hijackMotion > 0.5) v = vec2(v.y, -v.x) * 1.15;
    return v * accel * (motionScale * 0.01);
}

vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float qt = t;
    if (freezeAmount > 0.5) qt = floor(t * mix(24.0, 2.0, freezeAmount * 0.01))
                               / mix(24.0, 2.0, freezeAmount * 0.01);
    if (timeStutter > 0.5 && fx_hash(vec2(floor(t * 8.0), seed)) < timeStutter * 0.01)
        qt = floor(t * 2.0) / 2.0;
    vec2 res = aurea.region.zw;
    vec2 blockPx = vec2(max(blockSize, 2.0),
                        max(blockSize, 2.0) * 100.0 / max(blockAspect, 10.0));
    vec2 blockId = floor(uv * res / blockPx);
    vec2 blockUv = (blockId + 0.5) * blockPx / res;
    float mapK = 1.0;
    if (moshMap_connected) {
        vec4 m = textureLod(moshMap, blockUv, 0.0);
        int ch = int(floor(moshMapChannel + 0.5));
        float mv = fx_luma(fx_straight(m).rgb);
        if (ch == 1) mv = fx_straight(m).r;
        else if (ch == 2) mv = fx_straight(m).g;
        else if (ch == 3) mv = fx_straight(m).b;
        else if (ch == 4) mv = m.a;
        if (invertMoshMap > 0.5) mv = 1.0 - mv;
        mapK = clamp(mv * (moshMapAmount * 0.01), 0.0, 1.5);
        if (mapFeather > 0.5)
            mapK = mix(mapK, clamp(mapK, 0.0, 1.0), mapFeather * 0.01);
    }
    vec4 cur = fx_src(uv);
    // Block-constant motion: estimated (pass 1) blended with the
    // named algorithm field; Engine 1 = field only (legacy look).
    vec4 flow = textureLod(fxa, blockUv, 0.0);
    vec2 estVel = (flow.rg - 0.5) * 128.0;
    float conf = flow.b; float change = flow.a;
    vec2 fieldVel = dm_field(blockUv, blockId, qt) * blockSize * 1.35;
    int algo = int(floor(algorithm + 0.5));
    float fieldW = algo < 4 ? 0.30 : algo < 7 ? 0.82 : 0.55;
    if (moshEngine < 0.5) fieldW = 1.0;
    vec2 vel = mix(estVel * (0.45 + 0.55 * conf), fieldVel, fieldW);
    vel *= (intensity * 0.01) * (motionScale * 0.01)
         * (1.0 + acceleration * 0.006);
    vec2 jitter = (vec2(fx_hash(blockId + floor(qt * 6.0)),
                        fx_hash(blockId * 2.3 + floor(qt * 6.0))) - 0.5)
                * blockSize * 0.36 * (blockJitter * 0.01);
    vel += jitter;
    float gate = smoothstep(threshold * 0.01, threshold * 0.01 + 0.25, change);
    gate = mix(0.55, 1.0, gate);
    // Macroblock copy: every pixel in the block reads history shifted
    // by the same vector, so block texture survives the smear.
    vec2 advUv = uv - fx_uv(vel * mapK * gate);
    vec4 hist = textureLod(aurea_history, advUv, 0.0);
    if (trailBlur > 0.5) {
        vec4 h2 = textureLod(aurea_history,
                             advUv + fx_uv(vel * 0.5), 0.0);
        hist = mix(hist, h2, trailBlur * 0.004);
    }
    // Chroma dragged further than luma (4:2:0-style error).
    vec2 chromaUv = advUv - fx_uv(vel * (chromaSmear * 0.01) * 0.22
                                  + vec2(blockPx.x * 0.25, 0.0)
                                  * (chromaSmear * 0.01));
    vec4 histChroma = textureLod(aurea_history, chromaUv, 0.0);
    vec4 moshed = hist;
    float ck = clamp(chromaSmear * 0.01, 0.0, 1.0);
    moshed.r = mix(hist.r, histChroma.r, ck);
    moshed.b = mix(hist.b, histChroma.b, ck);
    moshed = mix(cur, moshed, clamp(lumaSmear * 0.01, 0.0, 1.0));
    // I-frame refresh: a rotating subset of macroblocks snaps back to
    // the true frame; refreshFlash adds a global punch on the beat.
    float refresh = 0.0;
    if (refreshRate > 0.01) {
        float period = floor(t * refreshRate);
        float rh = fx_hash(blockId * 1.93 + period * 17.7 + seed);
        refresh = step(rh, refreshAmount * 0.01 * 0.55);
        float phase = fract(t * refreshRate);
        refresh = max(refresh, smoothstep(0.10, 0.0, phase)
                               * refreshFlash * 0.01);
    }
    float blendK = clamp(blend * 0.01, 0.0, 1.0)
                 * clamp(0.30 + feedbackDecay * 0.007, 0.0, 1.0)
                 * clamp(mapK, 0.0, 1.0);
    if (hist.a < 0.004 && fx_luma(hist.rgb) < 0.004) blendK = 0.0;
    vec4 col = mix(cur, moshed, blendK * (1.0 - refresh));
    // Hold / inject marker modes.
    if (holdAmount > 0.5) col = mix(col, hist, holdAmount * 0.008);
    if (injectAmount > 0.5) col = mix(col, cur, injectAmount * 0.01);
    // Error blocks: stale garbage macroblocks, tinted only on request.
    float errRnd = fx_hash(blockId * 3.7 + floor(qt * 3.0) + seed);
    if (errRnd < errorBlocks * 0.01 * 0.35) {
        vec4 garbage = textureLod(aurea_history,
                                  blockUv + vec2(errRnd - 0.5) * 0.35, 0.0);
        vec3 g = garbage.a > 0.01 ? fx_straight(garbage).rgb
                                  : fx_straight(col).rgb;
        if (errRnd < errorBlocks * 0.0015) g = g.brg;
        g = mix(g, errorColor.rgb * (0.35 + fx_luma(g)),
                errorColorAmount * 0.01);
        col = mix(col, fx_out(vec4(max(g, vec3(0.0)),
                                   max(col.a, garbage.a))), 0.85);
    }
    // Per-macroblock DC error, scaled by Error Blocks (was always on).
    float dc = fx_hash(blockId * 1.37 + seed + floor(qt * 3.0) * 7.31);
    vec3 colS = fx_straight(col).rgb;
    colS *= 1.0 + (dc - 0.5) * 0.30 * (errorBlocks * 0.01)
          * clamp(intensity * 0.01, 0.0, 1.5);
    col = fx_out(vec4(max(colS, vec3(0.0)), col.a));
    return col;
}
