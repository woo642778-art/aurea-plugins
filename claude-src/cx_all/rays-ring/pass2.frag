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

float cx_time() { return (autoAnimate > 0.5 ? aurea.time.x * animSpeed : 0.0) + animPhase; }
int cx_taps() { int q = int(floor(quality + 0.5)); return q == 0 ? 16 : (q == 1 ? 32 : (q == 2 ? 48 : 64)); }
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
    int q_taps = min(cx_taps(), int(clamp(q_radius * 2.5, 8.0, 40.0))); vec4 q_sum = vec4(0.0); float q_w = 0.0;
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
    q_c *= 1.0 + finBrightness / 100.0;
    q_c = (q_c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    q_c = cx_sat(max(q_c, vec3(0.0)), 1.0 + finSaturation / 100.0);
    if (abs(finHue) > 0.001) q_c = cx_hue(q_c, finHue);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlowAmt > 0.01) {
        vec4 q_b = fx_straight(cx_blur(q_uv, finGlowRadius));
        q_c += fx_bright(vec4(q_b.rgb, 1.0), finGlowThresh / 100.0, 0.25).rgb * (finGlowAmt / 100.0);
    }
    if (finGrainAmt > 0.01) {
        float q_g = cx_grain(q_uv, finGrainSize, floor(cx_time() * 24.0));
        q_c += q_g * (finGrainAmt / 100.0) * 0.25;
    }
    if (abs(finVignette) > 0.01) {
        vec2 q_d = q_uv - 0.5; q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.95, length(q_d) * 1.4);
        q_c *= 1.0 - q_v * (finVignette / 100.0);
    }
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}


// ---- Ring rays core (own maths): volumetric radial march with
// transmittance occlusion + angular breakup, ring glow at the Ring
// controls' radius driven by source luminance, chromatic channel decay
// along the march. Single march (soften/chroma no longer re-run it).
vec3 rr_emit(vec2 q_uv, out float q_density) {
    vec4 q_p = cx_src(q_uv);
    vec4 q_s = fx_straight(q_p);
    int q_m = int(floor(lightFrom + 0.5));
    float q_v;
    if (q_m == 1) q_v = q_s.r * q_p.a;
    else if (q_m == 2) q_v = q_s.g * q_p.a;
    else if (q_m == 3) q_v = q_s.b * q_p.a;
    else if (q_m == 4) q_v = (1.0 - fx_luma(q_s.rgb)) * q_p.a;
    else if (q_m == 5) q_v = fx_luma(q_s.rgb);
    else if (q_m == 6) q_v = q_p.a;
    else if (q_m >= 7 && q_m <= 10) {
        float q_e = cx_edge(q_uv, 1.5 + smoothDetails * 0.08);
        q_v = clamp(q_e * thicknessIntensity / 40.0, 0.0, 1.5);
        if (q_m == 7 || q_m == 8)
            q_v = smoothstep(cartoonThreshold / 200.0,
                             cartoonThreshold / 100.0 + 0.05, q_v);
        else q_v = max(q_v - edgeFloor / 200.0, 0.0);
        if (edgeBloom > 0.5) q_v = max(q_v, cx_edge(q_uv, edgeBloom * 0.4) * 0.5);
        float q_thE = sourceThreshold / 100.0;
        q_density = q_p.a * 0.4;
        return q_s.rgb * smoothstep(q_thE - 0.1, q_thE + 0.2, q_v) * (0.35 + q_v);
    }
    else q_v = fx_luma(q_s.rgb) * q_p.a;
    float q_pv = pow(max(q_v, 0.0), 0.4545);
    float q_th = sourceThreshold / 100.0;
    float q_k = smoothstep(q_th - 0.12, q_th + 0.18, q_pv);
    q_density = q_p.a * pow(clamp(1.0 - q_pv, 0.0, 1.0), 3.0);
    vec3 q_col = colorMode < 0.5
        ? mix(q_s.rgb, rayColor.rgb * (0.35 + q_pv), colorizeAmt / 100.0)
        : q_s.rgb;
    if (colorSourceLayer_connected)
        q_col = fx_straight(textureLod(colorSourceLayer, q_uv, 0.0)).rgb;
    return q_col * q_k * (0.3 + q_pv * q_pv * 1.5);
}
vec3 cx_rays(vec2 uv, float variant) {
    float t = cx_time();
    vec2 relPx = fx_px(uv - lightSource);
    float distPx = length(relPx);
    vec2 dirVec = distPx > 0.5 ? relPx / distPx : vec2(1.0, 0.0);
    float h = max(aurea.region.w, 1.0);
    float lookBoost = look < 0.5 ? 1.0 : (look < 1.5 ? 0.85 : (look < 2.5 ? 1.3
                    : (look < 3.5 ? 1.5 : (look < 4.5 ? 1.15 : (look < 5.5 ? 1.2
                    : (look < 6.5 ? 0.6 : (look < 7.5 ? 0.85 : 0.75)))))));
    float lenPx = rayLength * lookBoost
                * (0.7 + extendRays / 100.0) / (1.0 + contractRays / 170.0);
    int steps = quality < 0.5 ? 20 : (quality < 1.5 ? 30 : (quality < 2.5 ? 40 : 48));
    if (rayStyle > 0.5) steps = min(steps, 26);
    float reach = clamp(lenPx / max(distPx, 1.0), 0.0, 1.0);
    float stepPx = reach * distPx / float(steps);
    vec2 perp = vec2(-dirVec.y, dirVec.x);
    float spread = ((rayStyle > 0.5 ? 8.0 : 2.5) + softenAmt * 0.09)
                * (softenType < 0.5 ? 0.8 : (softenType < 1.5 ? 1.0 : 1.25));
    float ch = clamp(chromaAmt * 0.012, 0.0, 0.4);
    vec3 accum = vec3(0.0);
    float trans = 1.0;
    float jitter = fx_hash(fx_px(uv) + seed) / float(steps);
    float rot = radians(rotationSpeed) * t;
    for (int i = 0; i < 48; ++i) {
        if (i >= steps) break;
        float ft = (float(i) + 0.5) / float(steps) + jitter;
        vec2 delta = uv - lightSource;
        if (rotationSpeed != 0.0) delta = fx_rot(delta, rot * (1.0 - ft));
        vec2 suv = lightSource + delta * (1.0 - ft * reach);
        float dens1; float dens2;
        vec3 e1 = rr_emit(suv + fx_uv(perp * spread * ft), dens1);
        vec3 e2 = rr_emit(suv - fx_uv(perp * spread * ft), dens2);
        vec3 emit = (e1 + e2) * 0.5;
        float distFromSrc = distPx * (1.0 - ft * reach);
        float w = exp(-distFromSrc / max(lenPx, 1.0)
                      * mix(2.6, 0.7, clamp(extendRays / 100.0, 0.0, 1.0)))
                * smoothstep(holdoutRadius * 0.35, holdoutRadius + 50.0, distPx);
        accum += trans * emit * w
               * vec3(1.0 + ft * ch, 1.0, 1.0 - ft * ch * 0.7);
        trans *= exp(-(dens1 + dens2) * 0.5 * stepPx / 80.0);
        trans = mix(trans, 1.0, 0.015);
    }
    vec3 rays = accum * (2.7 / float(steps));
    // Angular breakup (strings/shimmer detail lives in the wrapper too).
    float breakup = fx_fbm(dirVec * (9.0 + stringiness * 0.22)
                    + vec2(seed, t * stringMorphRate * 0.4), 3);
    breakup = smoothstep(0.3, 0.85, breakup);
    rays *= mix(1.0, 0.45 + breakup * 1.35,
                clamp(textureIntensity / 100.0, 0.0, 1.0) * 0.75);
    // Ring glow at the Ring radius, driven by source luminance.
    float srcGlow = fx_luma(rr_emit(lightSource, trans));
    float ringR = ringRadius / 100.0 * 0.5 * h * ringScale / 100.0;
    vec2 ringD = relPx;
    ringD.x /= 1.0 + ringAspect / 100.0;
    float ringDist = length(ringD);
    float ringW = max(ringThickness / 100.0 * h * 0.16, 4.0);
    float ring = exp(-pow((ringDist - ringR) / ringW, 2.0)
                     * mix(2.6, 0.8, ringSoftness / 100.0));
    float spikes = 0.6 + 0.8 * pow(smoothstep(0.35, 0.9,
        fx_fbm(dirVec * 18.0 + seed * 1.3, 3)), 2.0);
    rays += rayColor.rgb * ring * spikes * srcGlow * 0.85;
    rays += rayColor.rgb * exp(-distPx / max(lenPx * 0.4, 1.0)) * srcGlow * 0.55;
    rays = max(rays - lightThreshold / 100.0 * 0.4, vec3(0.0));
    return rays / (1.0 + max(rays - 0.9, vec3(0.0)) * 0.35);
}
vec4 cx_rays_core(vec2 uv, float variant) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 8.0)).rgb, diffusion / 100.0 * 0.55);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    vec3 rays = textureLod(fxa, uv, 0.0).rgb;  // half-res light pass
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5)
                * (flickerAmt / 100.0) * 1.1;
    rays *= (intensity / 100.0) * (lightOpacity / 100.0) * flick * 1.35;
    if (glowAmt > 0.01) {
        float dens;
        vec3 hi = rr_emit(uv, dens) * 0.7;
        for (int i = 0; i < 8; ++i) {
            float a = float(i) * 0.78539816;
            hi += rr_emit(uv + fx_uv(vec2(cos(a), sin(a)) * glowRadius), dens) * 0.16;
        }
        rays += hi * rayColor.rgb * (glowAmt / 100.0) * 0.8;
    }
    int cm = int(floor(colorMode + 0.5));
    vec3 col;
    if (cm == 2) col = vec3(clamp(fx_luma(rays) * 1.7, 0.0, 1.0));
    else if (cm == 3) col = mix(base, rays, clamp(fx_luma(rays) * 1.8, 0.0, 1.0));
    else col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + rays, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.34, 0.95, length(vd)) * (vignetteAmt / 100.0);
    col = col / (1.0 + max(col - 0.95, vec3(0.0)) * 0.3);
    float alpha = max(src.a, clamp(fx_luma(rays) * 1.5, 0.0, 1.0));
    if (cm == 3) alpha = clamp(fx_luma(rays) * 1.8, 0.0, 1.0);
    if (raysOnly > 0.5) { col = rays; alpha = clamp(fx_luma(rays) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}

vec4 cx_core(vec2 uv) { return cx_rays_core(uv, 2.0); }
vec4 cx_v3_core(vec2 uv) { return cx_finish(uv, cx_core(uv)); }

// ---- V3WRAP (cx_v3_g4) ----
#define V3_EXTRA 0
#define V3_COMPACT 0
float v3_hueDist(float a, float b) { float d = abs(a - b); return min(d, 1.0 - d); }
float v3_animVal() {
    if (xAnimOn < 0.5 || xAnimAmount < 0.01) return 0.0;
    float ph = 0.0; float wv = 0.0; float sd = 7.0;
#if V3_EXTRA
    ph = xAnimPhase; wv = xAnimWave; sd = xAnimSeed;
#endif
    float spd = 1.0;
#if !V3_COMPACT
    spd = xAnimSpeed;
#endif
    float tt = aurea.time.x * spd + ph;
    float s = sin(tt * 6.2831853);
    int wi = int(floor(wv + 0.5));
    if (wi == 1) s = 2.0 * abs(2.0 * fract(tt) - 1.0) - 1.0;
    else if (wi == 2) s = fract(tt) < 0.5 ? 1.0 : -1.0;
    else if (wi == 3) s = fx_hash(vec2(floor(tt * 8.0), sd)) * 2.0 - 1.0;
    return s * xAnimAmount / 100.0;
}
float v3_matte(vec2 uv, vec4 srcP, float anim) {
    if (xMatteOn < 0.5) return 1.0;
    vec4 s = fx_straight(srcP);
    float asp = 1.0; float ang = 0.0; float soft = 0.25; float tol = 0.35;
    vec3 key = vec3(0.0, 1.0, 0.0);
#if V3_EXTRA
    asp = xMatteAspect; ang = xMatteAngle; soft = xMatteSoftness / 100.0;
    tol = xMatteTolerance / 100.0; key = xMatteColor.rgb;
#endif
    int modeK = int(floor(xMatteMode + 0.5));
    float m = 1.0;
    float thr = 0.5;
#if !V3_COMPACT
    thr = xMatteThreshold / 100.0;
#endif
    if (modeK == 0 || modeK == 5) {
        vec2 d = uv - xMatteCenter;
        d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        d = fx_rot(d, -ang);
        d.x /= max(asp, 0.05);
        float size = max(xMatteSize / 100.0 * 0.5 * (1.0 + (xAnimTarget > 1.5 && xAnimTarget < 2.5 ? anim * 0.5 : 0.0)), 0.01);
        float dist = modeK == 0 ? length(d) : abs(d.y);
        m = 1.0 - smoothstep(size * (1.0 - xMatteFeather / 100.0), size, dist);
    } else if (modeK == 1) {
        m = smoothstep(thr - soft * 0.5, thr + soft * 0.5, fx_luma(s.rgb));
    } else if (modeK == 2) {
        m = smoothstep(thr - soft * 0.5, thr + soft * 0.5, s.a);
    } else if (modeK == 3) {
        m = 1.0 - smoothstep(tol * 0.5, tol * 0.5 + soft, length(s.rgb - key));
    } else {
        vec3 hsv = fx_rgb2hsv(max(s.rgb, vec3(0.0)));
        vec3 kh = fx_rgb2hsv(key);
        m = (1.0 - smoothstep(tol * 0.25, tol * 0.25 + soft * 0.5, v3_hueDist(hsv.x, kh.x))) * smoothstep(0.05, 0.3, hsv.y);
    }
    if (xMatteInvert > 0.5) m = 1.0 - m;
    return mix(1.0, clamp(m, 0.0, 1.0), xMatteAmount / 100.0);
}
vec2 v3_transform(vec2 uv) {
    if (xTransformOn < 0.5) return uv;
    vec2 anchor = vec2(0.5);
    vec2 scl = vec2(xScale / 100.0);
    vec2 flip = vec2(1.0);
#if V3_EXTRA
    anchor = xAnchor;
    scl *= vec2(xScaleX, xScaleY) / 100.0;
    flip = vec2(xFlipX > 0.5 ? -1.0 : 1.0, xFlipY > 0.5 ? -1.0 : 1.0);
#endif
    vec2 d = (uv - anchor) * flip;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -xRotation);
    d.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 off = vec2(0.0);
#if !V3_COMPACT
    off = vec2(xOffsetX, xOffsetY);
#endif
    return anchor + d / max(scl, vec2(0.02)) - fx_uv(off);
}
vec3 v3_grade(vec3 c, float anim) {
    if (xGradeOn < 0.5) return c;
    float expo = xExposure + (xAnimTarget > 0.5 && xAnimTarget < 1.5 ? anim : 0.0);
    c *= exp2(expo);
    c *= vec3(xGainR, xGainG, xGainB) / 100.0;
#if !V3_COMPACT
    c *= vec3(1.0 + xTemp / 200.0, 1.0 + xTint / 300.0, 1.0 - xTemp / 200.0);
#endif
#if V3_EXTRA
    c = (c - xBlackPoint / 100.0) / max(xWhitePoint / 100.0 - xBlackPoint / 100.0, 0.05);
    c += vec3(xOffsetR, xOffsetG, xOffsetB) / 100.0;
    c = pow(max(c, vec3(0.0)), 1.0 / max(vec3(xGammaR, xGammaG, xGammaB), vec3(0.05)));
#endif
    float l = fx_luma(c);
    float vib = 1.0;
#if !V3_COMPACT
    vib = 1.0 + (xVibrance / 100.0) * (1.0 - clamp(abs(l - 0.18) * 2.0, 0.0, 1.0));
#endif
    return max(mix(vec3(l), c, vib), vec3(0.0));
}
vec3 v3_hueRanges(vec3 c, float anim) {
    if (xHueOn < 0.5) return c;
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float w = 0.096;
#if !V3_COMPACT
    w = xHueRangeWidth / 100.0 * 0.16;
#endif
    float shift = 0.0;
    shift += xHueReds * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.0)));
    shift += xHueYellows * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.1667)));
    shift += xHueGreens * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.3333)));
    shift += xHueCyans * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.5)));
    shift += xHueBlues * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.6667)));
    shift += xHueMagentas * (1.0 - smoothstep(0.0, w, v3_hueDist(hsv.x, 0.8333)));
    if (xAnimTarget > 2.5 && xAnimTarget < 3.5) shift += anim * 1.5708;
    hsv.x = fract(hsv.x + shift / 6.2831853);
#if !V3_COMPACT
    hsv.y = clamp(hsv.y * (1.0 + xHueSat / 100.0), 0.0, 1.0);
#endif
    return fx_hsv2rgb(hsv);
}
vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls;
    float anim = v3_animVal();
    vec2 quv = v3_transform(uv);
    vec4 coreP = cx_v3_core(quv);
    vec4 srcP = fx_src(uv);
    vec4 colP = coreP;
    {
        vec4 s0 = fx_straight(colP); vec3 c0 = s0.rgb;
        vec3 srcC = fx_straight(srcP).rgb;
        if (look > 0.5 && look < 1.5) c0 = srcC + (c0 - srcC) / 0.72;
        vec2 d = uv - lightSource;
        d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        d.x /= 1.0 + ringAspect / 100.0;
        float dist = length(d) * 2.0 / max(ringScale / 100.0, 0.05);
        float ringR = ringRadius / 100.0;
        float ringW = max(ringThickness / 100.0 * 0.5, 0.01);
        float ringM = 1.0 - smoothstep(ringW * (1.0 - ringSoftness / 100.0), ringW, abs(dist - ringR));
        int rm = int(floor(ringMode + 0.5));
        float lightM = clamp(fx_luma(max(c0 - srcC, vec3(0.0))) * 3.0, 0.0, 1.0);
        if (rm == 0) c0 = srcC + (c0 - srcC) * mix(1.0, ringM + 0.35, 0.65);
        else if (rm == 1) c0 = srcC + (c0 - srcC) * mix(1.0, 1.0 - ringM, 0.65);
        else if (rm == 2) c0 = srcC + (c0 - srcC) * (1.0 - smoothstep(ringR, ringR + ringW, dist));
        else if (rm == 3) c0 = srcC + (c0 - srcC) * smoothstep(ringR - ringW, ringR, dist);
        else if (rm == 4) c0 = vec3(1.0 - ringM);
        // Colorize gradient / presets on the light component
        vec3 light = max(c0 - srcC, vec3(0.0));
        float lt = clamp(fx_luma(light) * 2.0, 0.0, 1.0);
        vec3 grad = lt < 0.33 ? mix(gradColor1.rgb, gradColor2.rgb, lt * 3.0)
            : lt < 0.66 ? mix(gradColor2.rgb, gradColor3.rgb, (lt - 0.33) * 3.0)
            : mix(gradColor3.rgb, gradColor4.rgb, (lt - 0.66) * 3.0);
        int cp = int(floor(colorPreset + 0.5));
        if (cp == 1) grad *= vec3(1.1, 0.85, 0.6);
        else if (cp == 2) grad *= vec3(0.6, 0.85, 1.15);
        else if (cp == 3) grad *= vec3(1.15, 0.6, 0.75);
        else if (cp == 4) grad = vec3(fx_luma(grad));
        else if (cp == 5) grad = fx_hsv2rgb(vec3(lt, 0.8, max(fx_luma(grad), 0.05)));
        int cm3 = int(floor(colorMode + 0.5));
        if (cm3 == 0) c0 = srcC + mix(light, grad * clamp(fx_luma(light) * 2.5, 0.0, 1.5), 0.45);
        else if (cm3 == 1 && colorSourceLayer_connected) {
            vec3 cs = fx_straight(textureLod(colorSourceLayer, quv, 0.0)).rgb;
            c0 = srcC + light * (0.4 + cs);
        } else if (cm3 == 2) c0 = vec3(clamp(fx_luma(light) * 2.0, 0.0, 1.0));
        else if (cm3 == 3) c0 = vec3(1.0 - clamp(fx_luma(light) * 2.0, 0.0, 1.0));
        else if (cm3 == 4) c0 = srcC * clamp(fx_luma(light) * 3.0, 0.0, 1.0);
        else if (cm3 == 5) {
            float ch = lightFrom < 0.5 ? fx_luma(srcC) : lightFrom < 1.5 ? srcC.r
                : lightFrom < 2.5 ? srcC.g : lightFrom < 3.5 ? srcC.b
                : lightFrom < 4.5 ? 1.0 - fx_luma(srcC) : lightFrom < 6.5 ? srcP.a : fx_luma(srcC);
            c0 = vec3(ch);
        }
        // Edges group: edge-derived light boost
        int lf = int(floor(lightFrom + 0.5));
        if (lf >= 7 && lf <= 10) {
            vec3 sm = fx_straight(fx_blur_src(quv, max(smoothDetails, 0.5), 12)).rgb;
            float e = abs(fx_luma(srcC) - fx_luma(sm));
            if (lf >= 9) e = max(e - edgeFloor / 500.0, 0.0);
            else e = smoothstep(cartoonThreshold / 200.0, cartoonThreshold / 100.0, e);
            vec3 eb = fx_straight(fx_blur_src(quv, max(edgeBloom, 0.5), 12)).rgb;
            c0 += (0.3 + eb) * e * (thicknessIntensity / 50.0);
        }
        // Texture: strings / shimmer modulation of light
        int tm = int(floor(textureMode + 0.5));
        if (tm != 5) {
            float ang = atan(d.y, d.x);
            float strings = fx_noise(vec2(ang * (10.0 + stringiness), stringSeed
                + aurea.time.x * stringMorphRate));
            strings = mix(1.0, 0.4 + strings * 1.2, stringSoftness / 100.0);
            float shimmer = 0.6 + 0.8 * fx_noise(vec2(ang * (4.0 + shimmerDetail * 0.4)
                + shimmerRotate, shimmerSeed + aurea.time.x * shimmerMorphRate));
            float tex = 1.0;
            if (tm == 0 || tm == 1) tex = strings;
            else if (tm == 2) tex = mix(1.0, shimmer, shimmerIntensity / 100.0);
            else tex = strings * mix(1.0, shimmer, shimmerIntensity / 100.0);
            if (tm == 1 || tm == 4) tex = pow(tex, 1.8);
            c0 = srcC + (c0 - srcC) * mix(1.0, tex, clamp(textureIntensity / 100.0, 0.0, 1.0));
        }
        if (reduceFlicker > 0.5) {
            vec3 v1 = fx_straight(fx_src(uv + fx_uv(vec2(0.0, 1.0)))).rgb;
            vec3 v2 = fx_straight(fx_src(uv - fx_uv(vec2(0.0, 1.0)))).rgb;
            float w = reduceFlicker < 1.5 ? 0.25 : reduceFlicker < 2.5 ? 0.35 : 0.45;
            c0 = mix(c0, (v1 + v2) * 0.5, w * lightM);
        }
        if (expandSource > 0.01) {
            float edge = smoothstep(0.5, 0.0, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
            c0 += light * edge * expandSource / 100.0;
        }
        int pct = int(floor(pixelChooserTarget + 0.5));
        if (pct != 5) {
            float pc = v3_matte(uv, srcP, 0.0);
            if (pct == 0) c0 = srcC + (c0 - srcC) * pc;
            else if (pct == 1) c0 = mix(srcC, c0, pc);
            else if (pct == 2) c0 *= mix(0.4, 1.0, pc);
            else if (pct == 3) c0 = srcC + (c0 - srcC) * (0.3 + 0.7 * pc);
            else if (pct == 4) c0 = srcC + (c0 - srcC) * (1.3 - 0.6 * pc);
        }
        vec3 applied = fx_blend(srcC, max(c0, vec3(0.0)), applyMode);
        c0 = mix(c0, applied, 0.35);
        colP = fx_out(vec4(max(c0, vec3(0.0)), s0.a));
    }
    float matte = v3_matte(uv, srcP, anim);
    colP = mix(srcP, colP, matte);
    vec4 s = fx_straight(colP);
    vec3 c = s.rgb;
    float clarityAmt = 0.0; float detailRad = 6.0;
#if !V3_COMPACT
    clarityAmt = xClarity; detailRad = xDetailRadius;
#endif
    if (xDetailOn > 0.5 && (abs(xSharpen) > 0.01 || abs(clarityAmt) > 0.01)) {
        float sr = detailRad;
#if V3_EXTRA
        sr = xSharpenRadius;
#endif
        vec3 blurS = fx_straight(fx_blur_src(uv, sr, 16)).rgb;
        vec3 blurC = fx_straight(fx_blur_src(uv, detailRad * 4.0, 16)).rgb;
        vec3 det = (fx_straight(srcP).rgb - blurS) * (xSharpen / 100.0)
                 + (fx_straight(srcP).rgb - blurC) * (clarityAmt / 100.0) * 0.6;
#if V3_EXTRA
        float dthr = xDetailThreshold / 100.0 * 0.2;
        det *= smoothstep(dthr, dthr + 0.05, length(det));
        det += (fx_noise(fx_px(uv) / 2.0) - 0.5) * (xTexture / 100.0) * 0.2;
#endif
        c = max(c + det, vec3(0.0));
    }
    float glowAmtK = xGlowAmount * (xAnimTarget < 0.5 ? 1.0 + anim : 1.0);
    if (xGlowOn > 0.5 && glowAmtK > 0.01) {
        int taps = 24;
        float colorize = 0.0; float gblend = 0.0;
#if V3_EXTRA
        taps = xGlowQuality < 0.5 ? 12 : (xGlowQuality < 1.5 ? 24 : 40);
        colorize = xGlowColorize / 100.0; gblend = xGlowBlend;
#endif
        vec3 gb = fx_straight(fx_blur_src(uv, xGlowRadius, taps)).rgb;
        float gthr = 0.6; vec3 gcolr = vec3(1.0);
#if !V3_COMPACT
        gthr = xGlowThreshold / 100.0; gcolr = xGlowColor.rgb;
#endif
        vec3 bright = fx_bright(vec4(gb, 1.0), gthr, 0.25).rgb;
        bright = mix(bright, bright * gcolr * 2.0, colorize);
        vec3 gcol = bright * (glowAmtK / 100.0);
        int gm = int(floor(gblend + 0.5));
        if (gm == 1) c = c + gcol - c * gcol;
        else if (gm == 2) c = mix(c, gcol, clamp(glowAmtK / 200.0, 0.0, 1.0));
        else c += gcol;
    }
    c = v3_hueRanges(v3_grade(c, anim), anim);
    float alpha = s.a;
    float opacity = 1.0; float blendAmtK = 1.0;
    if (xOutputOn > 0.5) {
        opacity = xOpacity / 100.0 * (xAnimTarget > 3.5 ? 1.0 + anim * 0.5 : 1.0);
        vec3 blended = fx_blend(fx_straight(srcP).rgb, max(c, vec3(0.0)), xBlendMode);
#if V3_EXTRA
        blendAmtK = xBlendAmount / 100.0;
        int am = int(floor(xAlphaMode + 0.5));
        if (am == 1) alpha = srcP.a;
        else if (am == 2) alpha = 1.0;
        else if (am == 3) alpha = matte;
        int cm2 = int(floor(xClampMode + 0.5));
        if (cm2 == 1) c = c / (1.0 + max(c - 1.0, vec3(0.0)));
        else if (cm2 == 2) c = clamp(c, 0.0, 1.0);
#endif
        c = mix(c, blended, blendAmtK);
        if (xDither > 0.01) {
            float dscale = 1.0;
#if V3_EXTRA
            dscale = xDitherScale;
#endif
            c += (fx_hash(floor(fx_px(uv) / max(dscale, 0.25))) - 0.5) * (xDither / 100.0) / 64.0;
        }
        int vm = int(floor(xView + 0.5));
        if (vm == 1) { c = vec3(matte); alpha = 1.0; }
        else if (vm == 2) { c = fx_straight(srcP).rgb; alpha = srcP.a; }
        else if (vm == 3) { c = abs(c - fx_straight(srcP).rgb) * 4.0; alpha = 1.0; }
    }
    return fx_out(vec4(max(c, vec3(0.0)), clamp(alpha * opacity, 0.0, 1.0)));
}
