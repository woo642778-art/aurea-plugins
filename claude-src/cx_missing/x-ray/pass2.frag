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

float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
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
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}

vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    int q_f = int(floor(bwFilter + 0.5));
    vec3 q_w = vec3(0.2126, 0.7152, 0.0722);
    if (q_f == 1) q_w = vec3(0.75, 0.2, 0.05);
    if (q_f == 2) q_w = vec3(0.15, 0.75, 0.1);
    if (q_f == 3) q_w = vec3(0.1, 0.25, 0.65);
    if (q_f == 4) q_w = vec3(0.55, 0.5, 0.02);
    if (q_f == 5) q_w = vec3(0.7, 0.32, 0.02);
    float q_v = dot(src.rgb, q_w);
    float q_invert = extXrayOn > 0.5 ? extInvert / 100.0 : 1.0;
    q_v = mix(q_v, 1.0 - q_v, q_invert);
    if (extXrayOn > 0.5) {
        float q_lo = extLevelsBlack / 100.0;
        float q_hi = max(extLevelsWhite / 100.0, q_lo + 0.01);
        q_v = clamp((q_v - q_lo) / (q_hi - q_lo), 0.0, 1.0);
        float q_bone = smoothstep(0.55, 0.95, q_v);
        q_v = clamp(q_v + q_bone * extBoneBoost / 100.0 * 0.3, 0.0, 1.0);
        float q_soft = smoothstep(0.15, 0.6, q_v) * (1.0 - q_bone);
        q_v = clamp(q_v + q_soft * extSoftTissue / 100.0 * 0.12, 0.0, 1.0);
        if (extSolarize > 0.01) {
            float q_sol = q_v > 0.5 ? 1.0 - q_v : q_v;
            q_v = mix(q_v, q_sol * 1.6, extSolarize / 100.0);
        }
        if (extEdgeEnhance > 0.01) {
            vec4 q_blur = fx_blur_src(uv, max(extEdgeRadius, 0.5), 16);
            float q_blur_v = 1.0 - dot(fx_straight(q_blur).rgb, q_w);
            q_v = clamp(q_v + (q_v - q_blur_v) * extEdgeEnhance / 100.0 * 1.4, 0.0, 1.0);
        }
    }
    q_v = clamp(q_v * (1.0 + brightness / 100.0), 0.0, 1.4);
    q_v = (q_v - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    q_v = pow(clamp(q_v, 0.0, 1.4), exp2(-gamma / 100.0));
    if (extXrayOn > 0.5) {
        q_v = pow(clamp(q_v, 0.0, 1.4), mix(1.6, 0.55, extCurve / 100.0));
    }
    vec3 col = mix(vec3(q_v), vec3(q_v) * xrayColor.rgb * 1.9, colorOpacity / 100.0);
    if (extXrayOn > 0.5 && extBoneColorAmt > 0.01) {
        float q_bone_w = smoothstep(0.6, 1.0, q_v);
        col = mix(col, extBoneColor.rgb * q_v * 1.25,
                  q_bone_w * extBoneColorAmt / 100.0);
    }
    if (extXrayOn > 0.5) {
        vec4 q_glow_src = textureLod(fxa, uv, 0.0);
        float q_glow_v = 1.0 - dot(fx_straight(q_glow_src).rgb, q_w);
        col += xrayColor.rgb * smoothstep(0.45, 1.0, q_glow_v)
               * extGlowAmt / 100.0 * 0.35;
        col += (fx_hash(floor(fx_px(uv) / 1.6) + floor(t * 12.0)) - 0.5)
               * extNoiseAmt / 100.0 * 0.16;
        col *= 1.0 - extScanlines / 100.0 * 0.3
               * (0.5 + 0.5 * sin(fx_px(uv).y * 3.14159));
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        float q_d = length((uv - 0.5) * vec2(q_aspect, 1.0)) * 2.0;
        col *= 1.0 - smoothstep(0.5, 1.35, q_d) * extVignetteAmt / 100.0 * 0.8;
    }
    if (extPlateOn > 0.5) {
        float q_b = extPlateBorder / 100.0;
        float q_border = step(uv.x, q_b) + step(1.0 - q_b, uv.x)
                         + step(uv.y, q_b) + step(1.0 - q_b, uv.y);
        col = mix(col, extPlateColor.rgb, clamp(q_border, 0.0, 1.0));
        float q_corner = 0.0;
        vec2 q_c1 = abs(uv - vec2(0.06, 0.06));
        vec2 q_c2 = abs(uv - vec2(0.94, 0.94));
        q_corner = max(step(max(q_c1.x, q_c1.y), 0.035), step(max(q_c2.x, q_c2.y), 0.035));
        float q_ring = 1.0 - smoothstep(0.0, 0.006, abs(max(q_c1.x, q_c1.y) - 0.035));
        col = mix(col, vec3(0.85), q_ring * extCornerMarks / 100.0);
        col *= 1.0 + (fx_hash1(floor(t * 24.0)) - 0.5) * extFlickerAmt / 100.0 * 0.35;
        col *= 1.0 + sin(t * 6.2831853) * extDosePulse / 100.0 * 0.12;
        col = mix(col, src.rgb, extMixOriginalX / 100.0);
    }
    float q_alpha = src.a;
    if (extXrayOn > 0.5 && extAlphaFromDensity > 0.01) {
        q_alpha = mix(src.a, clamp(q_v, 0.0, 1.0), extAlphaFromDensity / 100.0);
    }
    return fx_out(vec4(max(col, vec3(0.0)), q_alpha));
}
