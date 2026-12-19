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
vec4 ll_gen(vec2 uv, float enable, float shape, float viewShape, float sw, float sh,
            float fade, vec2 pos, float rot, float sm, float sx, float sy,
            float thr, vec3 c0, vec3 c1, vec3 c2, float midPos, float blur,
            float op, float tamp, float toff, float tfreq, float tasp, float tdet,
            float seedOff, float t) {
    if (enable < 0.5) return vec4(0.0);
    vec2 d = uv - pos;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -rot - geoRotation);
    vec2 sd = d / max(vec2(sw, sh) / 100.0 * 0.5, vec2(0.02));
    float shapeM = 1.0;
    int shp = int(floor(shape + 0.5));
    if (shp == 1) shapeM = 1.0 - smoothstep(0.2, 1.0, sd.y + sd.x * sd.x * 0.8);
    else if (shp == 2) shapeM = 1.0 - smoothstep(1.0 - fade / 100.0, 1.0, length(sd));
    shapeM = mix(shapeM, 1.0, fade / 200.0);
    if (viewShape > 0.5) return vec4(vec3(shapeM), shapeM);
    vec2 tp = d * tfreq * vec2(tasp, 1.0) * 100.0 / max(sm, 10.0)
            * vec2(100.0 / max(sx, 10.0), 100.0 / max(sy, 10.0));
    tp += vec2(t * 0.13, t * 0.07) + seedOff * 17.0;
    int oct = int(clamp(floor(tdet + 0.5), 1.0, 6.0));
    float n = fx_fbm(tp, oct);
    n = clamp((n - 0.5) * (0.6 + tamp / 60.0) + 0.5 + toff / 200.0, 0.0, 1.0);
    float soft = 0.08 + blur / 100.0 * 0.35;
    float m = smoothstep(thr / 100.0 - soft, thr / 100.0 + soft, n) * shapeM;
    float mp = clamp(midPos / 100.0, 0.05, 0.95);
    vec3 col = n < mp ? mix(c0, c1, n / mp) : mix(c1, c2, (n - mp) / (1.0 - mp));
    return vec4(col, m * op / 100.0);
}
vec4 cx_v3_core(vec2 uv) {
    vec2 guv = uv - geoPosition;
    guv.x *= aurea.region.z / max(aurea.region.w, 1.0);
    guv = fx_rot(guv, -geoRotation);
    guv /= vec2(geoScaleMaster * geoScaleX, geoScaleMaster * geoScaleY) / 10000.0;
    guv.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 luv = geoPosition + guv;
    float t = aurea.time.x * textureMutationRate / 30.0;
    vec4 leak = vec4(0.0);
    vec4 g1 = ll_gen(luv, gen1Enable, gen1Shape, gen1ViewShape, gen1ShapeWidth, gen1ShapeHeight,
        gen1Fade, gen1Position, gen1Rotation, gen1ScaleMaster, gen1ScaleX, gen1ScaleY,
        gen1Threshold, gen1StartColor.rgb, gen1MidColor.rgb, gen1EndColor.rgb, gen1MidColorPos,
        gen1Blur, gen1Opacity, gen1TexAmplitude, gen1TexOffset, gen1TexFrequency,
        gen1TexAspect, gen1TexDetail, randomSeed, t);
    vec4 g2 = ll_gen(luv, gen2Enable, gen2Shape, gen2ViewShape, gen2ShapeWidth, gen2ShapeHeight,
        gen2Fade, gen2Position, gen2Rotation, gen2ScaleMaster, gen2ScaleX, gen2ScaleY,
        gen2Threshold, gen2StartColor.rgb, gen2MidColor.rgb, gen2EndColor.rgb, gen2MidColorPos,
        gen2Blur, gen2Opacity, gen2TexAmplitude, gen2TexOffset, gen2TexFrequency,
        gen2TexAspect, gen2TexDetail, randomSeed + 3.0, t * 0.8);
    vec4 g3 = ll_gen(luv, gen3Enable, gen3Shape, gen3ViewShape, gen3ShapeWidth, gen3ShapeHeight,
        gen3Fade, gen3Position, gen3Rotation, gen3ScaleMaster, gen3ScaleX, gen3ScaleY,
        gen3Threshold, gen3StartColor.rgb, gen3MidColor.rgb, gen3EndColor.rgb, gen3MidColorPos,
        gen3Blur, gen3Opacity, gen3TexAmplitude, gen3TexOffset, gen3TexFrequency,
        gen3TexAspect, gen3TexDetail, randomSeed + 6.0, t * 0.6);
    vec4 g4 = ll_gen(luv, gen4Enable, gen4Shape, gen4ViewShape, gen4ShapeWidth, gen4ShapeHeight,
        gen4Fade, gen4Position, gen4Rotation, gen4ScaleMaster, gen4ScaleX, gen4ScaleY,
        gen4Threshold, gen4StartColor.rgb, gen4MidColor.rgb, gen4EndColor.rgb, gen4MidColorPos,
        gen4Blur, gen4Opacity, gen4TexAmplitude, gen4TexOffset, gen4TexFrequency,
        gen4TexAspect, gen4TexDetail, randomSeed + 9.0, t * 1.1);
    leak.rgb = g1.rgb * g1.a + g2.rgb * g2.a + g3.rgb * g3.a + g4.rgb * g4.a;
    leak.a = clamp(g1.a + g2.a + g3.a + g4.a, 0.0, 1.0);
    // Streaks + orbs (legacy extensions)
    if (streakAmt > 0.01) {
        vec2 sp = fx_rot(fx_px(uv), -streakAngle);
        float streak = fx_noise(vec2(sp.x / 300.0, sp.y / 18.0 + aurea.time.x * 0.2));
        leak.rgb += vec3(1.0, 0.75, 0.5) * pow(streak, 3.0) * streakAmt / 100.0 * 0.35;
        leak.a = clamp(leak.a + pow(streak, 3.0) * streakAmt / 200.0, 0.0, 1.0);
    }
    // Stylize: blur approx via source-independent softening of leak alpha,
    // hue/saturation, exposure, flicker, glow, halation/diffusion.
    float blurK = (blurMaster + blurX + blurY) / 300.0;
    leak.a *= 0.75 + blurK * 0.5;
    vec3 hsv = fx_rgb2hsv(max(leak.rgb, vec3(0.0)));
    hsv.x = fract(hsv.x + leakHue / 6.2831853);
    hsv.y = clamp(hsv.y * (1.0 + leakSaturation / 100.0), 0.0, 1.0);
    leak.rgb = fx_hsv2rgb(hsv);
    float flickWave = sin(aurea.time.x * flickerSpeed * 6.2831853);
    float flickRand = fx_hash(vec2(floor(aurea.time.x * flickerSpeed * 4.0), randomSeed)) * 2.0 - 1.0;
    float flick = 1.0 + mix(flickWave, flickRand, flickerRandomness / 100.0)
                * flickerAmount / 100.0 * 0.5;
    leak.rgb *= flick * exp2(exposure / 100.0);
    vec4 src = fx_straight(fx_src(uv));
    vec3 col = src.rgb;
    if (halationAmt > 0.01) {
        vec3 hb = fx_straight(fx_blur_src(uv, 30.0, 16)).rgb;
        col += hb * (halationAmt / 100.0) * vec3(0.35, 0.12, 0.05);
        col = mix(col, hb, halationAmt / 100.0 * 0.25);
    }
    if (glowIntensity > 0.01) {
        vec3 gb = fx_straight(fx_blur_src(uv, max(glowRadius, 1.0), 20)).rgb;
        col += fx_bright(vec4(gb, 1.0), glowThreshold / 100.0, 0.25).rgb
             * (glowIntensity / 100.0) * 0.5;
    }
    vec3 blended = fx_blend(col, max(leak.rgb, vec3(0.0)), applyMode);
    float la = clamp(leak.a * stylizeOpacity / 100.0, 0.0, 1.0);
    col = mix(col, mix(leak.rgb, blended, applyMix / 100.0), la);
    float alpha = useSourceAlpha > 0.5 ? src.a : max(src.a, la);
    if (leakOnly > 0.5) { col = leak.rgb; alpha = clamp(leak.a * 1.4, 0.0, 1.0); }
    col = mix(col, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    alpha = mix(alpha, src.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}

// ---- V3WRAP (cx_v3_g4) ----
#define V3_EXTRA 0
#define V3_COMPACT 1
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
