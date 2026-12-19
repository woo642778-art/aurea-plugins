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
    vec4 src = fx_src(uv);
    vec4 core = textureLod(fxa, uv, 0.0);
    if (extTextureOn > 0.5 && extChromaShift > 0.01) {
        vec2 q_off = fx_uv(vec2(extChromaShift, 0.0));
        core.r = textureLod(fxa, uv + q_off, 0.0).r;
        core.b = textureLod(fxa, uv - q_off, 0.0).b;
    }
    vec4 orig = fx_straight(src);
    // Composite the half-res light (rgb + luma in alpha) over the
    // full-res source; this logic lived in the march pass before.
    vec3 q_light_col = max(core.rgb, vec3(0.0));
    float q_luma_light = core.a;
    vec4 col;
    int q_cm = int(floor(colorMode + 0.5));
    if (q_cm == 2) {
        float q_m = clamp(q_luma_light * lightOpacity / 100.0 * 1.6, 0.0, 1.0);
        col = vec4(vec3(q_m), max(orig.a, 0.001));
    } else if (q_cm == 3) {
        float q_m = 1.0 - clamp(q_luma_light * lightOpacity / 100.0 * 1.6, 0.0, 1.0);
        col = vec4(vec3(q_m), max(orig.a, 0.001));
    } else if (q_cm == 5) {
        vec4 q_emit = textureLod(fxe, uv, 0.0);
        col = vec4(q_emit.rgb, max(orig.a, 0.001));
    } else {
        vec3 q_base = orig.rgb * sourceOpacity / 100.0;
        vec3 q_applied = fx_blend(q_base, q_base + q_light_col, applyMode);
        col = vec4(mix(q_base, q_applied, lightOpacity / 100.0), orig.a);
        if (q_cm == 4) col.a = clamp(orig.a + q_luma_light * lightOpacity / 100.0, 0.0, 1.0);
        else col.a = clamp(orig.a + q_luma_light * 0.4 * (1.0 - orig.a), 0.0, 1.0);
    }
    if (extRaysOn > 0.5 && extSourceGlow > 0.01) {
        float q_srcGlow = fx_luma(textureLod(fxe, lightSource, 0.0).rgb);
        float q_glow = exp(-length(fx_px(uv - lightSource))
                           / max(extSourceGlowSize * 1.6, 1.0));
        col.rgb += vec3(1.0, 0.95, 0.88) * q_glow * q_srcGlow
                 * extSourceGlow / 100.0;
        col.a = clamp(col.a + q_glow * q_srcGlow * 0.3, 0.0, 1.0);
    }
    int q_rf = int(floor(reduceFlicker + 0.5));
    if (q_rf > 0) {
        vec2 q_off = fx_uv(vec2(0.0, 1.0));
        vec3 q_up = cx_straight(uv - q_off).rgb;
        vec3 q_dn = cx_straight(uv + q_off).rgb;
        float q_amt = q_rf == 1 ? 0.25 : (q_rf == 2 ? 0.375 : 0.333);
        col.rgb = mix(col.rgb, (q_up + q_dn) * 0.5 + q_light_col * 0.5, q_amt * 0.6);
    }
    col.rgb = col.rgb / (1.0 + max(col.rgb - 0.95, vec3(0.0)) * 0.3);
    col = mix(col, orig, mixWithOriginal / 100.0);
    float t = cx_time();
    if (extMaskOn > 0.5) {
        float q_m = 1.0;
        int q_mode = int(floor(extMaskMode + 0.5));
        float q_range = max(extMaskRange, 1.0) / 100.0;
        float q_feather = max(extMaskFeather, 0.5) / 100.0;
        if (q_mode == 0) {
            float q_d = abs(fx_luma(orig.rgb) - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        } else if (q_mode == 1) {
            float q_d = abs(orig.a - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        } else if (q_mode == 2) {
            float q_d = length(orig.rgb - extMaskColor.rgb);
            q_m = 1.0 - smoothstep(q_range, q_range + q_feather, q_d);
        } else if (q_mode == 3) {
            vec2 q_p = (uv - extMaskCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float q_d = length(q_p) * 2.0;
            q_m = 1.0 - smoothstep(extMaskSize / 100.0, extMaskSize / 100.0 + q_feather, q_d);
        } else {
            float q_d = abs(uv.x - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        }
        if (extMaskInvert > 0.5) q_m = 1.0 - q_m;
        col = mix(orig, col, clamp(q_m, 0.0, 1.0));
    }
    if (extOutputOn > 0.5) {
        if (extBlendMode > 0.5) {
            vec3 q_blended = fx_blend(orig.rgb, col.rgb, extBlendMode);
            col.rgb = mix(col.rgb, q_blended, extBlendAmount / 100.0 * orig.a);
        }
        col = mix(col, orig, extMixOriginal / 100.0);
        col.a *= extOpacity / 100.0;
    }
    if (extFinishOn > 0.5) {
        float q_hue = extHue + (extAnimOn > 0.5 ? radians(extHueCycle) * t : 0.0);
        col.rgb = cx_hue(col.rgb, q_hue);
        col.rgb = cx_sat(col.rgb, 1.0 + extSaturation / 100.0);
        col.rgb = col.rgb * (1.0 + extBrightness / 100.0) * (extGain / 100.0);
        col.rgb = (col.rgb - 0.18) * (1.0 + extContrast / 100.0) + 0.18;
        col.rgb = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / max(extGamma, 0.05)));
        col.rgb = cx_temp(col.rgb, extTemperature / 100.0);
        col.rgb = mix(col.rgb, col.rgb * extTintColor.rgb * 1.6, extTintAmount / 100.0);
        col.rgb = max(col.rgb + extLift / 100.0 * 0.25, vec3(0.0));
    } else if (extAnimOn > 0.5 && extHueCycle > 0.01) {
        col.rgb = cx_hue(col.rgb, radians(extHueCycle) * t);
    }
    if (extAnimOn > 0.5 && extFlicker > 0.01) {
        float q_fl = fx_hash1(floor(t * 24.0) + extSeed);
        col.rgb *= 1.0 + (q_fl - 0.5) * extFlicker / 100.0;
    }
    if (extGlowOn > 0.5 && extGlowAmount > 0.01) {
        float q_amt = extGlowAmount / 100.0;
        if (extAnimOn > 0.5) q_amt *= 1.0 + extGlowPulse / 100.0 * sin(t * 6.2831853);
        vec4 q_blur = fx_blur_tex(fxa, uv, extGlowRadius, cx_taps());
        vec4 q_bright = fx_bright(q_blur, extGlowThreshold / 100.0,
                                   mix(0.02, 0.6, extGlowSoftness / 100.0));
        vec3 q_glow = q_bright.rgb;
        q_glow = mix(q_glow, vec3(fx_luma(q_glow)) * extGlowColor.rgb * 1.6,
                     extGlowColorize / 100.0);
        col.rgb += q_glow * q_amt;
        col.a = clamp(col.a + fx_luma(q_glow) * q_amt * 0.5, 0.0, 1.0);
    }
    if (extTextureOn > 0.5) {
        if (extGrainAmount > 0.01) {
            float q_seed = extSeed + ((extAnimOn > 0.5 && extGrainAnimate > 0.5)
                                      ? floor(t * 24.0) * 13.73 : 0.0);
            vec2 q_gp = fx_px(uv) / max(extGrainSize, 0.25) + q_seed;
            float q_g = fx_hash(floor(q_gp)) - 0.5;
            vec3 q_gc = vec3(fx_hash(floor(q_gp) + 7.1), fx_hash(floor(q_gp) + 13.7),
                             fx_hash(floor(q_gp) + 29.3)) - 0.5;
            col.rgb += mix(vec3(q_g), q_gc, extGrainChroma / 100.0)
                       * extGrainAmount / 100.0 * 0.35;
        }
        if (abs(extVignette) > 0.01) {
            vec2 q_p = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float q_d = length(q_p) * 2.0;
            float q_v = smoothstep(extVignetteSize / 100.0,
                                   extVignetteSize / 100.0 + mix(0.05, 1.2, extVignetteSoftness / 100.0),
                                   q_d);
            col.rgb *= 1.0 - q_v * extVignette / 100.0 * 0.85;
        }
    }
    vec4 outc = fx_out(col);
    if (extOutputOn > 0.5 && extCompareMode > 0.5) {
        int q_cm = int(floor(extCompareMode + 0.5));
        float q_pos = extComparePos / 100.0;
        if (q_cm == 1) {
            vec2 q_uv2 = vec2(fract(uv.x * 2.0), uv.y);
            outc = uv.x < 0.5 ? fx_src(q_uv2) : textureLod(fxa, q_uv2, 0.0);
            if (abs(uv.x - 0.5) < 0.002) outc = vec4(vec3(1.0), 1.0);
        } else {
            outc = uv.x < q_pos ? src : outc;
            if (abs(uv.x - q_pos) < 0.002) outc = vec4(vec3(1.0), 1.0);
        }
    }
    return outc;
}
