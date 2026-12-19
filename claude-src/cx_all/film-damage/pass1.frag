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


vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 suv = uv;
    if (shakeOn > 0.5) {
        float fr = floor(t * 18.0);
        vec2 sh = (fx_hash2(vec2(fr, seed)) - 0.5) * vec2(shakeX, shakeY) * 2.0;
        sh += vec2(sin(t * 7.3), cos(t * 5.9)) * vec2(shakeX, shakeY) * 0.22;
        suv += fx_uv(sh);
    }
    vec4 src;
    int et = int(floor(edgeType + 0.5));
    if (et == 0) { vec2 w = mod(suv, vec2(2.0)); suv = mix(w, vec2(2.0) - w, step(vec2(1.0), w)); src = cx_straight(suv); }
    else if (et == 3) src = cx_straight(clamp(suv, vec2(0.001), vec2(0.999)));
    else { src = cx_straight(suv); if (suv.x < 0.0 || suv.x > 1.0 || suv.y < 0.0 || suv.y > 1.0) { src.rgb = vec3(0.0); if (et == 2) src.a = 0.0; } }
    vec3 col = src.rgb;
    if (colorOn > 0.5) {
        col = cx_sat(col, 1.0 + saturation / 100.0);
        col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.22;
        float luma = fx_luma(col);
        col = mix(col, tintColor.rgb * (0.25 + luma * 1.15), tintAmount / 100.0 * 0.75);
    }
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0);
    if (flickerOn > 0.5) {
        float fl = fx_noise(vec2(t * flickerSpeed, seed * 7.0)) - 0.5;
        if (brightnessClamp > 0.5) fl = clamp(fl, -0.22, 0.22);
        col *= 1.0 + fl * (flickerAmount / 100.0) * 1.5;
    }
    vec2 px = fx_px(uv);
    if (scratchesOn > 0.5) {
        float fr = floor(t * 12.0 * max(scratchSpeed, 0.05));
        for (int i = 0; i < 7; ++i) {
            float fi = float(i);
            float gate = step(1.0 - scratchDensity / 100.0 * 0.85, fx_hash(vec2(fi * 3.7 + seed, floor(fr / 6.0))));
            float sx = fx_hash(vec2(fi * 9.1 + seed, floor(fr / 6.0))) * aurea.region.z;
            float wob = sin(uv.y * 26.0 + fi * 7.0 + t * 3.0) * 2.2;
            float line = smoothstep(scratchWidth * 1.6, scratchWidth * 0.35, abs(px.x - sx - wob));
            float dash = step(0.25, fx_noise(vec2(uv.y * 34.0 + fi * 19.0, fr * 0.13)));
            col = mix(col, scratchWhiteColor.rgb * (scratchBrightness / 100.0), line * gate * dash * 0.85);
        }
    }
    if (hairOn > 0.5) {
        float fr = floor(t * 8.0);
        for (int i = 0; i < 5; ++i) {
            float fi = float(i);
            float gate = step(1.0 - hairDensity / 100.0 * 0.8, fx_hash(vec2(fi * 5.3 + seed, fr)));
            vec2 hp = fx_hash2(vec2(fi * 11.0 + seed, fr)) * aurea.region.zw;
            vec2 rel = px - hp;
            float curve = sin(rel.x * 0.02 + fi * 9.0) * 26.0 + rel.x * rel.x * 0.0016 * (fi - 2.0);
            float hair = smoothstep(hairThickness * 1.7, hairThickness * 0.4, abs(rel.y - curve));
            hair *= smoothstep(260.0, 90.0, abs(rel.x));
            col = mix(col, hairColor.rgb, hair * gate * 0.9);
        }
    }
    if (dirtOn > 0.5) {
        float fr = floor(t * 10.0);
        vec2 cell = floor(px / max(dirtSize, 1.0));
        float h = fx_hash(cell + vec2(seed + fr * 0.37, fr * 0.71));
        float spot = step(1.0 - dirtDensity / 100.0 * 0.055, h);
        float shape = smoothstep(0.5, 0.18, length(fract(px / max(dirtSize, 1.0)) - 0.5));
        col = mix(col, dirtBlackColor.rgb, spot * shape * 0.88);
        vec2 cell2 = floor(px / max(dirtSize * 0.45, 1.0));
        float dust = step(1.0 - dustAmount / 100.0 * 0.03, fx_hash(cell2 + vec2(fr, seed)));
        col = mix(col, vec3(0.85, 0.8, 0.7), dust * 0.55);
        float stain = fx_fbm(px / 190.0 + seed * 3.0, 3);
        float water = smoothstep(0.62, 0.78, stain) * (waterSpotAmt / 100.0);
        col = mix(col, col * 1.25 + vec3(0.04, 0.035, 0.02), water * 0.7);
    }
    float g = cx_grain(uv, grainSize, floor(t * 24.0));
    col += g * (grainAmount / 100.0) * 0.2;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.3, 0.95, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}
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
        float fr = floor(aurea.time.x * 24.0);
        if (grainOn > 0.5) {
            vec3 gamt = vec3(grainRedAmount, grainGreenAmount, grainBlueAmount) / 100.0;
            if (length(gamt) > 0.001) {
                vec3 gn = vec3(
                    fx_hash(floor(fx_px(uv) / max(grainRedSize, 0.5)) + fr + seed),
                    fx_hash(floor(fx_px(uv) / max(grainGreenSize, 0.5)) + fr * 1.7 + seed),
                    fx_hash(floor(fx_px(uv) / max(grainBlueSize, 0.5)) + fr * 2.3 + seed)) - 0.5;
                if (monochromatic > 0.5) gn = vec3(gn.x);
                c0 += gn * gamt * 0.35;
            }
        }
        if (dirtOn > 0.5) {
            vec2 cell = floor(fx_px(uv) / max(maxDirtRadius * 2.0, 4.0));
            float h1 = fx_hash(cell + dirtSeed);
            vec2 ctr = (cell + fx_hash2(cell + dirtSeed * 1.3)) * max(maxDirtRadius * 2.0, 4.0);
            float rad = mix(minDirtRadius, maxDirtRadius, fx_hash(cell + 3.1));
            float dd = length(fx_px(uv) - ctr) / max(rad, 0.5);
            dd += (fx_noise(fx_px(uv) / 6.0 + dirtSeed) - 0.5) * dirtComplexity / 100.0;
            float spot = (1.0 - smoothstep(0.7, 1.0, dd)) * step(1.0 - dirtDensity / 200.0, h1);
            float op = mix(minDirtOpacity, maxDirtOpacity, fx_hash(cell + 5.7)) / 100.0;
            float grad = clamp(dirtGradient / 20.0 + dd * 0.5, 0.0, 1.0);
            vec3 dcol = mix(dirtBlackColor.rgb, dirtWhiteColor.rgb, step(0.85, fx_hash(cell + 9.2)));
            c0 = mix(c0, dcol, clamp(spot * op * grad, 0.0, 0.85));
        }
        if (hairOn > 0.5) {
            vec2 hp = fx_px(uv);
            float colId = floor(hp.x / max(hairWidth, 4.0));
            float hh = fx_hash(vec2(colId, floor(fr / 6.0) + hairSeed));
            float hx = (colId + hh) * max(hairWidth, 4.0) + sin(hp.y / max(hairLength, 4.0) * 6.28 + hh * 9.0) * hairWidth * 0.2;
            float hairLine = (1.0 - smoothstep(hairThickness * 0.5, hairThickness, abs(hp.x - hx)))
                * step(1.0 - hairDensity / 250.0, fx_hash(vec2(colId, 4.4 + hairSeed)));
            float hop = mix(minHairOpacity, maxHairOpacity, hh) / 100.0;
            c0 = mix(c0, vec3(0.02), clamp(hairLine * hop, 0.0, 0.8));
        }
        if (scratchesOn > 0.5) {
            float life = mix(minLifetime, maxLifetime, fx_hash(vec2(floor(aurea.time.x), scratchSeed)));
            float epoch = floor(aurea.time.x / max(life, 0.05));
            float sx = fx_hash(vec2(epoch, scratchSeed)) * aurea.region.z
                     + aurea.time.x * scratchSpeed * 8.0;
            float sline = 1.0 - smoothstep(scratchWidth * 0.5, scratchWidth,
                                           abs(fx_px(uv).x - mod(sx, max(aurea.region.z, 1.0))));
            float sop = mix(minScratchOpacity, maxScratchOpacity, fx_hash(vec2(epoch, 2.2))) / 100.0;
            vec3 scol = mix(scratchBlackColor.rgb, scratchWhiteColor.rgb,
                            step(0.4, fx_hash(vec2(epoch, 7.7))));
            c0 = mix(c0, scol, clamp(sline * sop * scratchDensity / 100.0, 0.0, 0.85));
        }
        if (shakeOn > 0.5 && positionClamp > 0.5) {
            vec2 edge = smoothstep(vec2(0.0), vec2(0.03), uv) * smoothstep(vec2(1.0), vec2(0.97), uv);
            c0 = mix(fx_straight(srcP).rgb, c0, min(edge.x, edge.y) * 0.5 + 0.5);
        }
        if (shakeOn > 0.5 && abs(shakeSpeed - 1.0) > 0.01) {
            vec2 jit = (fx_hash2(vec2(floor(aurea.time.x * 24.0 * shakeSpeed), seed)) - 0.5)
                     * vec2(shakeX, shakeY) * 0.3;
            c0 = mix(c0, fx_straight(fx_src(uv + fx_uv(jit))).rgb, 0.35);
        }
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
