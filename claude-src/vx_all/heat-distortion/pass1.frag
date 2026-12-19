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

float hd_noise(vec2 p, float t) {
    int nt = int(floor(noiseType + 0.5));
    int oct = int(clamp(complexity, 1.0, 6.0));
    if (nt == 1) {  // billow: folded fbm, puffy cells
        return abs(fx_fbm(p, oct) * 2.0 - 1.0);
    }
    if (nt == 2) {  // ridged: sharp crests like rising thermals
        return 1.0 - abs(fx_fbm(p, oct) * 2.0 - 1.0);
    }
    if (nt == 3) {  // cellular pockets
        vec2 id; float edge;
        float d = fx_voronoi(p * 1.6 + vec2(0.0, t * 0.35), id, edge);
        return clamp(1.0 - d * 1.4, 0.0, 1.0) * 0.7 +
               fx_fbm(p, 2) * 0.3;
    }
    if (nt == 4) {  // waves: directional sine warped by noise
        float w = sin((p.y * 6.2831 + fx_fbm(p, 3) * 5.0) - t * 4.0);
        return w * 0.5 + 0.5;
    }
    return fx_fbm(p, oct);
}
float hd_mask(vec2 uv, vec2 px) {
    int mm = int(floor(maskMode + 0.5));
    float m = 1.0;
    vec2 org = fx_px(heatOrigin);
    if (mm == 1 || mm == 2) {
        vec2 d = px - org;
        // Heat rises: stretch the source along the rise direction.
        vec2 rd = fx_dir(riseDir);
        float along = dot(d, rd);
        float across = dot(d, vec2(-rd.y, rd.x));
        float hgt = heatHeight * (1.0 + riseStretch / 100.0 *
                    step(0.0, along));
        vec2 q = vec2(across / max(heatWidth * 0.5, 1.0),
                      along / max(hgt * 0.5, 1.0));
        float dist = (mm == 1) ? length(q)
                               : max(abs(q.x), abs(q.y));
        float feather = max(heatFeather / 100.0, 0.02);
        m = 1.0 - smoothstep(1.0 - feather, 1.0, dist);
    } else if (mm == 3) {
        float l = fx_luma(fx_src(uv).rgb);
        m = smoothstep(lumaLow / 100.0, max(lumaHigh, lumaLow + 1.0) / 100.0,
                       l);
    } else if (mm == 4) {
        m = maskLayer_connected ?
            textureLod(maskLayer, aurea_layer_uv(uv), 0.0).a : 1.0;
    }
    if (maskInvert > 0.5) m = 1.0 - m;
    if (edgeFade > 0.5) {
        vec2 e = min(px, aurea.region.zw - px);
        m *= smoothstep(0.0, edgeFade, min(e.x, e.y));
    }
    return pow(clamp(m, 0.0, 1.0), falloffPow);
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    float t = aurea.time.x;
    float evol = t * evolution + phaseOffset;
    if (loopEvolution > 0.5) {
        float ph = fract(t / max(loopDuration, 0.1));
        evol = mix(evol, ph * 6.2831, 0.0) + ph * evolution * 2.0;
    }
    vec2 wind = fx_dir(windDir) * windSpeed * t;
    vec2 rise = fx_dir(riseDir) * riseSpeed * t;
    vec2 base = px - wind - rise;
    vec2 p = base / max(noiseScale, 1.0);
    p.y *= noiseStretch;
    p += vec2(float(seed) * 13.73, float(seed) * 7.91);
    float e = 0.035;
    float n0 = hd_noise(p, evol);
    float nx = hd_noise(p + vec2(e, 0.0), evol);
    float ny = hd_noise(p + vec2(0.0, e), evol);
    // Second, finer octave layer advected faster for boiling detail.
    vec2 p2 = p * 2.7 + vec2(31.7, 11.3) -
              fx_dir(riseDir) * t * evolution * 0.6;
    float d0 = hd_noise(p2, evol * 1.7);
    float dx = hd_noise(p2 + vec2(e, 0.0), evol * 1.7);
    float dy = hd_noise(p2 + vec2(0.0, e), evol * 1.7);
    vec2 grad = vec2(nx - n0, ny - n0) / e;
    vec2 grad2 = vec2(dx - d0, dy - d0) / e;
    grad += grad2 * (detailAmt / 100.0) * 0.45;
    grad = sign(grad) * pow(abs(grad), vec2(contrastField)) *
           pow(0.35, contrastField - 1.0);
    // Refraction bends along the density gradient; swirl adds the curl
    // component so plumes roll instead of just wobbling.
    vec2 curl = vec2(-grad.y, grad.x);
    vec2 disp = grad * 0.55 + curl * (swirlAmt / 100.0) * 0.45;
    disp.x *= 1.0 + horizontalBias / 100.0;
    disp.y *= 1.0 + verticalBias / 100.0;
    float mask = hd_mask(uv, px);
    float amt = (heatAmount / 100.0) * distortionAmt * mask;
    disp *= amt * 0.14;
    float heat = clamp(length(grad) * 0.16, 0.0, 1.0) * mask *
                 (heatBlur / 100.0);
    return vec4(disp, heat, mask);
}
