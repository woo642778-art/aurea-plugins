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

vec3 yy_finish(vec3 rgb, vec2 uv) {
    if (abs(ccHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + ccHue / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb *= vec3(1.0 + ccTemperature * 0.003, 1.0 - ccTint * 0.002,
                1.0 - ccTemperature * 0.003);
    rgb.r *= 1.0 + ccTint * 0.001;
    rgb.b *= 1.0 + ccTint * 0.001;
    rgb = rgb * (ccGain * 0.01) + (ccLift * 0.01) * (1.0 - clamp(rgb, 0.0, 1.0));
    rgb = pow(max(rgb, vec3(0.0)), vec3(ccGamma));
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, ccSaturation * 0.01);
    rgb = ((rgb - 0.5) * (ccContrast * 0.01) + 0.5) * (ccBrightness * 0.01);
    if (vignetteAmount > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        float d = length((luv - 0.5) * vec2(1.0, aurea.region.w / max(aurea.region.z, 1.0)));
        float vig = smoothstep(vignetteRadius * 0.01,
                               vignetteRadius * 0.01 + vignetteSoftness * 0.01, d);
        rgb = mix(rgb, vignetteColor.rgb, vig * vignetteAmount * 0.01);
    }
    if (grainAmount > 0.01) {
        vec2 gp = floor(fx_px(uv) / max(grainSize, 0.5));
        float gt = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        float gn = fx_hash(gp + vec2(float(seed) * 0.37, gt * 13.73)) - 0.5;
        float gn2 = fx_hash(gp * 1.71 + vec2(gt * 7.31, float(seed) * 0.53)) - 0.5;
        rgb += vec3(gn, gn2, gn * 0.6 + gn2 * 0.4) * grainAmount * 0.0035;
    }
    return max(rgb, vec3(0.0));
}
vec3 yy_blend20(vec3 base, vec3 top, float mode) {
    int m = int(floor(mode + 0.5));
    if (m < 12) return fx_blend(base, top, mode);
    vec3 b = clamp(base, 0.0, 1.0); vec3 t = clamp(top, 0.0, 1.0);
    if (m == 12) return b / max(1.0 - t, vec3(0.001));
    if (m == 13) return 1.0 - (1.0 - b) / max(t, vec3(0.001));
    if (m == 14) return b + 2.0 * t - 1.0;
    if (m == 15) return mix(1.0 - (1.0 - b) / max(2.0 * t, vec3(0.001)),
                            b / max(2.0 * (1.0 - t), vec3(0.001)), step(0.5, t));
    if (m == 16) return mix(min(b, 2.0 * t), max(b, 2.0 * t - 1.0), step(0.5, t));
    if (m == 17) return step(1.0, b + t);
    if (m == 18) return b + t;
    return b / max(t, vec3(0.001));
}
vec4 yy_composite20(vec4 top, vec4 bot, float mode) {
    vec4 t = fx_straight(top); vec4 b = fx_straight(bot);
    vec3 mixed = mix(t.rgb, yy_blend20(b.rgb, t.rgb, mode), b.a);
    float al = t.a + b.a * (1.0 - t.a);
    return vec4(mixed * t.a + b.rgb * b.a * (1.0 - t.a), al);
}
// Recursive Bayer threshold, order 1..4 (2x2..16x16), returns 0..1.
float yy_bayer(vec2 cell, int order) {
    vec2 p = mod(cell, exp2(float(order)));
    float v = 0.0; float scale = 1.0;
    for (int i = 0; i < 4; ++i) {
        if (i >= order) break;
        vec2 bit = mod(floor(p / exp2(float(i))), 2.0);
        float q = bit.x + bit.y * 2.0;
        float r = q < 0.5 ? 0.0 : (q < 1.5 ? 2.0 : (q < 2.5 ? 3.0 : 1.0));
        v += r * scale; scale *= 4.0;
    }
    return (v + 0.5) / exp2(float(order * 2));
}
float yy_seg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * h);
}

float bv_height(vec2 uv) {
    return textureLod(fxb, uv, 0.0).r;
}
vec3 bv_matcap(vec2 muv, int family, int style) {
    // Procedural lit-sphere matcaps per family (own analytic shading).
    float r2 = dot(muv, muv);
    float nz = sqrt(clamp(1.0 - r2, 0.0, 1.0));
    vec3 n = normalize(vec3(muv, nz));
    int familyCount = family == 0 ? 10 : family == 1 ? 31
                    : family == 2 ? 11 : family == 3 ? 12 : 18;
    style = int(mod(float(style), float(familyCount)));
    float styleHue = float(style) * 0.6180339;
    vec3 baseA; vec3 baseB; vec3 baseC;
    if (family == 0) {          // Crystals
        baseA = fx_lin(vec3(0.05, 0.10, 0.28));
        baseB = fx_lin(vec3(0.35, 0.75, 0.95));
        baseC = vec3(1.0);
    } else if (family == 1) {   // Matte
        baseA = fx_lin(vec3(0.16, 0.15, 0.18));
        baseB = fx_lin(vec3(0.55, 0.53, 0.58));
        baseC = fx_lin(vec3(0.92, 0.90, 0.88));
    } else if (family == 2) {   // Metallic
        baseA = fx_lin(vec3(0.04, 0.05, 0.09));
        baseB = fx_lin(vec3(0.45, 0.52, 0.62));
        baseC = vec3(1.0);
    } else if (family == 3) {   // Plastic
        baseA = fx_lin(vec3(0.10, 0.04, 0.16));
        baseB = fx_lin(vec3(0.75, 0.25, 0.45));
        baseC = fx_lin(vec3(1.0, 0.85, 0.92));
    } else {                    // Stylized
        baseA = fx_lin(vec3(0.08, 0.06, 0.22));
        baseB = fx_lin(vec3(0.20, 0.65, 0.85));
        baseC = fx_lin(vec3(1.0, 0.95, 0.65));
    }
    // Per-style hue variation.
    vec3 hsvB = fx_rgb2hsv(fx_srgb(baseB));
    hsvB.x = fract(hsvB.x + (fract(styleHue) - 0.5) * 0.35);
    baseB = fx_lin(fx_hsv2rgb(hsvB));
    if (customMatcapMix > 0.01) {
        float cm = customMatcapMix * 0.01;
        baseA = mix(baseA, matcapColorA.rgb, cm);
        baseB = mix(baseB, matcapColorB.rgb, cm);
        baseC = mix(baseC, matcapColorC.rgb, cm);
    }
    float grad = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 rgb = grad < 0.55 ? mix(baseA, baseB, grad / 0.55)
                           : mix(baseB, baseC, (grad - 0.55) / 0.45);
    // Environment bands (metallic/crystal reflections).
    float bands = sin((n.y * 2.2 + n.x * 0.7) * 6.28318) * 0.5 + 0.5;
    float bandAmt = family == 2 ? 0.30 : (family == 0 ? 0.22 : 0.08);
    rgb *= 1.0 + (bands - 0.5) * bandAmt;
    if (family == 0) {
        // Crystal facets: quantised normal angle sparkle.
        float facet = fx_hash(floor(vec2(atan(n.y, n.x) * 4.0, nz * 5.0)) +
                              float(style) * 3.7);
        rgb *= 0.82 + facet * 0.45;
    }
    if (family == 4) {
        float steps = 4.0;
        rgb = floor(rgb * steps + 0.5) / steps;
    }
    vec3 lightDir = normalize(vec3(-0.45, 0.65, 0.75));
    float spec = pow(max(dot(n, lightDir), 0.0),
                     mix(90.0, 6.0, specularSize * 0.01));
    rgb += baseC * spec * specularAmount * 0.012;
    float rim = pow(1.0 - nz, 2.4);
    rgb += rimColor.rgb * rim * rimAmount * 0.008;
    rgb *= envIntensity * 0.01;
    if (useCustomMatcap > 0.5 && customMatcap_connected) {
        vec4 cm = fx_straight(textureLod(customMatcap, muv * 0.5 + 0.5, 0.0));
        rgb = mix(rgb, cm.rgb * (envIntensity * 0.01), clamp(cm.a, 0.0, 1.0));
    }
    return rgb;
}
vec4 yy_core_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 heightTex = textureLod(fxa, uv, 0.0);
    float h = bv_height(uv);
    float stepPx = max(bevelSize * 0.14, 1.5);
    vec2 ex = fx_uv(vec2(stepPx, 0.0));
    vec2 ey = fx_uv(vec2(0.0, stepPx));
    float hx = bv_height(uv + ex) - bv_height(uv - ex);
    float hy = bv_height(uv + ey) - bv_height(uv - ey);
    float strength = bevelHeight * 0.016;
    vec3 normal = normalize(vec3(-hx * strength * 8.0, hy * strength * 8.0, 1.0));
    int family = int(floor(matcapFamily + 0.5));
    int style = int(floor(matcapStyle + 0.5));
    if (randomizeAmount > 0.01) {
        float jitter = fx_hash(vec2(float(seed), float(style))) - 0.5;
        float famStep = randomizeMode > 0.5 ? 0.05 : 0.008;
        float styleStep = randomizeMode > 0.5 ? 0.32 : 0.06;
        family = int(mod(float(family) +
                         floor(jitter * randomizeAmount * famStep) + 5.0, 5.0));
        style = int(mod(float(style) +
                        floor(jitter * randomizeAmount * styleStep) + 32.0, 32.0));
    }
    vec2 muv;
    if (mappingMode > 0.5) {
        muv = (aurea_layer_uv(uv) - 0.5) * 1.7;
        muv = fx_rot(muv, -envRotation);
        muv = clamp(muv + normal.xy * 0.35, -1.0, 1.0);
    } else {
        muv = fx_rot(normal.xy, -envRotation);
    }
    vec3 rgb = bv_matcap(muv, family, style);
    float slope = clamp(length(vec2(hx, hy)) * 6.0, 0.0, 1.0);
    rgb += vec3(slope) * edgeHighlight * 0.004;
    rgb *= 1.0 - (1.0 - h) * innerShadow * 0.004 * step(0.01, bevelHeight);
    if (keepOriginalColor > 0.5) {
        float lum = fx_luma(rgb);
        rgb = mix(rgb, src.rgb * (0.35 + lum * 1.3), originalColorMix * 0.01);
    }
    float alpha = clamp(textureLod(fxb, uv, 0.0).g * 1.15, 0.0, 1.0);
    alpha = max(alpha, src.a * backgroundOpacity * 0.01);
    vec4 result = vec4(rgb, alpha);
    if (shadowAmount > 0.01) {
        vec2 shadowUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
        float shadowA = fx_blur_tex(fxa, shadowUv, shadowBlur, 24).r;
        vec3 shadowed = result.rgb * (1.0 - shadowA * shadowAmount * 0.006);
        result.rgb = mix(shadowed, result.rgb, alpha);
        result.a = clamp(max(alpha, shadowA * shadowAmount * 0.008), 0.0, 1.0);
    }
    if (glowAmount > 0.01) {
        vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, 24);
        vec3 glowRgb = mix(blurred.rgb, glowColor.rgb * fx_luma(blurred.rgb),
                           glowTint * 0.01);
        result.rgb += glowRgb * glowAmount * 0.003 *
                      smoothstep(glowThreshold * 0.01,
                                 glowThreshold * 0.01 + glowSoftness * 0.01,
                                 fx_luma(rgb));
    }
    result.rgb = yy_finish(result.rgb, uv);
    vec4 comp = fx_composite(result, src, blendMode);
    if (blendMode < 0.5) comp = result;
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}

vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowBevel < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    float lum = fx_luma(c);
    c = ((c - 0.18) * (proEnvContrast * 0.01) + 0.18);
    float rimBand = exp(-pow((lum - 0.38) / 0.2, 2.0)) * a;
    c += proFresnelColor.rgb * rimBand * proFresnel * 0.006;
    c *= 1.0 - pow(clamp(1.0 - lum, 0.0, 1.0), 2.0) * proAoAmount * 0.006 * a;
    float streakCoord = dot(fx_rot(p, -proReflectionAngle), vec2(1.0, 0.0));
    float streak = exp(-pow(fract(streakCoord / 420.0) - 0.5, 2.0) * 18.0);
    c += vec3(streak) * proReflection * 0.004 * a;
    float spark = step(0.988, fx_hash(floor(p / max(proSparkleScale, 2.0)) +
                                      floor(aurea.time.x * 2.0)));
    c += vec3(spark) * proSparkle * 0.01 * a;
    c = mix(c, c * (0.72 + 0.62 * clamp(lum, 0.0, 1.0)),
            proEdgePolish * 0.01);
    return vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0));
}

vec4 yy_v3_post(vec4 premul, vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 res = fx_straight(premul);
    vec3 c = max(res.rgb, vec3(0.0));
    float a = clamp(res.a, 0.0, 1.0);
    vec4 pro = yy_pro(vec4(c, a), src, uv);
    c = max(pro.rgb, vec3(0.0)); a = clamp(pro.a, 0.0, 1.0);
    if (v3ShowMask > 0.5 && v3Background_connected) {
        vec4 bg = fx_straight(textureLod(v3Background, uv, 0.0));
        vec3 bgRgb = bg.rgb * (v3BgBrightness * 0.01);
        float bk = clamp(bg.a, 0.0, 1.0) * v3BgOpacity * 0.01;
        int bm = int(floor(v3BgBlend + 0.5));
        if (bm == 0) { c = mix(bgRgb, c, a); a = max(a, bk); }
        else if (bm == 1) { c = mix(c, bgRgb, bk); a = max(a, bk); }
        else if (bm == 2) c = 1.0 - (1.0 - clamp(c, 0.0, 1.0)) *
                               (1.0 - clamp(bgRgb, 0.0, 1.0) * bk);
        else c += bgRgb * bk;
    }
    if (v3ShowColor > 0.5) {
        c = (c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
        c = max(c, vec3(0.0)) * vec3(v3GainR, v3GainG, v3GainB) +
            vec3(v3LiftR, v3LiftG, v3LiftB);
        float lum0 = fx_luma(c);
        float sat0 = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
        c = mix(vec3(lum0), c, 1.0 + v3Vibrance * 0.01 *
                (1.0 - clamp(sat0, 0.0, 1.0)));
        float shW = pow(clamp(1.0 - lum0, 0.0, 1.0), 2.0);
        float hiW = pow(clamp(lum0, 0.0, 1.0), 2.0);
        c = mix(c, v3ShadowTint.rgb * max(lum0, 0.05),
                shW * v3ShadowTintAmt * 0.01);
        c = mix(c, v3HighTint.rgb * max(lum0, 0.05),
                hiW * v3HighTintAmt * 0.01);
        if (v3SoftClip > 0.01) {
            float knee = 1.0 - v3SoftClip * 0.005;
            c = mix(c, knee + (c - knee) / (1.0 + max(c - knee, vec3(0.0))),
                    step(vec3(knee), c));
        }
        c = max(c, vec3(0.0));
    }
    if (v3ShowDetail > 0.5) {
        float lum1 = fx_luma(c);
        c = mix(c, c * (0.72 + 0.62 * clamp(lum1, 0.0, 1.0)),
                v3Clarity * 0.01);
        if (abs(v3Sharpen) > 0.01 || abs(v3Texture) > 0.01 ||
            v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
            vec3 blurred = fx_straight(fx_blur_src(uv, v3SharpenRadius, 16)).rgb;
            vec3 hp = src.rgb - blurred;
            c += hp * (v3Sharpen * 0.01 + v3Texture * 0.004);
            float edge = clamp(length(hp) * 3.0, 0.0, 1.0);
            c *= 1.0 - edge * v3EdgeDarken * 0.005;
            c += vec3(edge) * v3EdgeLighten * 0.003;
        }
        if (v3Halation > 0.01) {
            vec3 halo = fx_straight(fx_blur_src(uv, v3HalationRadius, 20)).rgb;
            c += max(halo - vec3(0.42), vec3(0.0)) * vec3(1.0, 0.32, 0.12) *
                 v3Halation * 0.012;
        }
        if (v3ChromaFringe > 0.01) {
            vec2 off = fx_uv(fx_dir(v3ChromaAngle) * v3ChromaFringe);
            float k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            c.r = mix(c.r, fx_straight(fx_src(uv + off)).r, k * 0.7);
            c.b = mix(c.b, fx_straight(fx_src(uv - off)).b, k * 0.7);
        }
        if (v3Posterize > 0.01) {
            vec3 post = floor(clamp(c, 0.0, 1.0) * 7.0 + 0.5) / 7.0;
            c = mix(c, post, v3Posterize * 0.01);
        }
        c += vec3(fx_hash(floor(fx_px(uv))) - 0.5) * v3Dither * 0.0006;
        c = max(c, vec3(0.0));
    }
    if (v3ShowAnim > 0.5) {
        if (v3GrainAmt > 0.01) {
            vec2 gp = floor(fx_px(uv) / max(v3GrainSize, 0.5));
            float gt = floor(aurea.time.y);
            float g1 = fx_hash(gp + vec2(float(v3Seed) * 0.37, gt * 13.7)) - 0.5;
            vec3 gcol = vec3(fx_hash(gp + 31.7 + gt), fx_hash(gp + 57.3 + gt),
                             fx_hash(gp + 91.1 + gt)) - 0.5;
            c += mix(vec3(g1), gcol, v3GrainColor * 0.01) * v3GrainAmt * 0.003;
        }
        if (v3Flicker > 0.01) {
            float fl = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed),
                                    float(v3Seed)));
            c *= 1.0 + (fl - 0.5) * 2.0 * v3Flicker * 0.01;
        }
        c *= 1.0 + sin(aurea.time.x * v3PulseSpeed * 6.28318 +
                       radians(v3PulsePhase)) * v3Pulse * 0.005;
        if (v3VigAmt > 0.01) {
            float vd = length(aurea_layer_uv(uv) - 0.5) * 1.42;
            c = mix(c, v3VigColor.rgb,
                    smoothstep(0.55, 1.05, vd) * v3VigAmt * 0.01);
        }
        c = max(c, vec3(0.0));
    }
    if (v3ShowAlpha > 0.5) {
        a = pow(clamp(a * v3AlphaGain * 0.01, 0.0, 1.0),
                1.0 / max(v3AlphaGamma, 0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            float na = fx_blur_src(uv, abs(v3AlphaChoke), 12).a;
            a = clamp(v3AlphaChoke > 0.0 ? min(a, na + 0.25) : max(a, na * a),
                      0.0, 1.0);
        }
        c = mix(c, c * max(a, 0.001), v3PremultFix * 0.01);
        if (v3BlendAmt > 0.01)
            c = mix(c, fx_blend(src.rgb, c, v3BlendMode), v3BlendAmt * 0.01);
        a *= v3Opacity * 0.01;
    }
    if (v3ShowMask > 0.5 && v3Matte_connected) {
        vec4 m = fx_straight(textureLod(v3Matte, uv, 0.0));
        int mu = int(floor(v3MatteUse + 0.5));
        float mv = mu == 0 ? fx_luma(m.rgb) : mu == 1 ? m.a
                 : mu == 2 ? m.r : mu == 3 ? m.g : m.b;
        if (v3MatteInvert > 0.5) mv = 1.0 - mv;
        if (v3MatteFeather > 0.01) {
            vec2 e = fx_uv(vec2(v3MatteFeather));
            float avg = 0.25 * (textureLod(v3Matte, uv + vec2(e.x, 0.0), 0.0).a +
                                textureLod(v3Matte, uv - vec2(e.x, 0.0), 0.0).a +
                                textureLod(v3Matte, uv + vec2(0.0, e.y), 0.0).a +
                                textureLod(v3Matte, uv - vec2(0.0, e.y), 0.0).a);
            mv = mix(mv, avg, clamp(v3MatteFeather / 100.0, 0.0, 1.0));
        }
        mv = clamp(mv + v3MatteChoke * 0.01, 0.0, 1.0) *
             v3MatteOpacity * 0.01;
        c = mix(src.rgb, c, mv);
        a = mix(src.a, a, mv);
    }
    return fx_out(vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) { return yy_v3_post(yy_core_main(uv), uv); }
