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

// ---- cx v3 common helpers (own maths) ----
vec2 cxv3_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cxv3_src(vec2 q_uv) { return fx_src(q_uv); }
vec4 cxv3_straight(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec3 cxv3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cxv3_hue(vec3 q_c, float q_rad) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rad / 6.2831853);
    return fx_hsv2rgb(q_h);
}
int cxv3_taps() { int q = int(floor(xQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec4 cxv3_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 cxv3_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return textureLod(q_s, q_uv, 0.0);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)), 0.0) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float cxv3_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    return length(vec2((q_tr + 2.0*q_mr + q_br) - (q_tl + 2.0*q_ml + q_bl),
                       (q_bl + 2.0*q_bc + q_br) - (q_tl + 2.0*q_tc + q_tr)));
}
float cxv3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cxv3_apply(vec3 q_base, vec3 q_top, float q_mode, float q_mix) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m >= 12) return mix(q_base, q_top, 1.0 - clamp(q_mix, 0.0, 1.0));
    return mix(q_top, fx_blend(q_base, q_top, q_mode), clamp(q_mix, 0.0, 1.0));
}
float cxv3_time() { return aurea.time.x * xAnimSpeed + xAnimPhase; }

float cxv3_glitch_env(float phase, float peak, float minI, float rand, float seed) {
    float p = clamp(phase, 0.0, 1.0);
    float pk = clamp(peak / 100.0, 0.02, 0.98);
    float env = p < pk ? p / pk : 1.0 - (p - pk) / (1.0 - pk);
    env = pow(clamp(env, 0.0, 1.0), 0.7);
    float flick = fx_hash(vec2(floor(aurea.time.y) + seed * 7.31, seed));
    env *= 1.0 - (rand / 100.0) * 0.7 * flick;
    return clamp(mix(env, 1.0, minI / 100.0 * 0.6) + minI / 100.0 * 0.25, 0.0, 1.5);
}
vec4 cxv3_core(vec2 uv) {
    float prog = animation > 0.5 ? percentDone / 100.0 : fract(aurea.time.x / 3.0 + 0.5);
    float pctMode = animation > 0.5 ? 1.0 : 0.0;
    float ease = prog;
    ease = mix(ease, ease * ease * (3.0 - 2.0 * ease), (easeIn + easeOut) / 200.0);
    ease = pow(clamp(ease, 0.0, 1.0), mix(0.6, 1.6, easeMid / 100.0));
    float frame = aurea.time.y;
    float interval = max(glitchInterval * (1.0 + (intervalRandomness / 100.0) * (fx_hash(vec2(float(intervalSeed), floor(frame / max(glitchInterval,1.0)))) - 0.5)), 1.0);
    float cycle = startAt0 > 0.5 ? frame / interval : (frame + interval * 0.5) / interval;
    float durFrac = clamp(glitchDuration / 100.0 * (durationMode > 0.5 ? 1.0 : 0.8), 0.02, 2.0);
    durFrac *= 1.0 + (durationRandomness / 100.0) * (fx_hash(vec2(floor(cycle), float(intervalSeed) + 3.0)) - 0.5);
    float phase = pctMode > 0.5 ? clamp(ease, 0.0, 1.0)
                                : fract(cycle) / max(durFrac, 0.02);
    float actK = pctMode > 0.5 ? 1.0 : (phase <= 1.0 ? 1.0 : 0.0);
    float trig = 1.0;
    if (triggerMode > 0.5) trig = smoothstep(intensityTriggerThreshold, intensityTriggerThreshold + 20.0, glitchIntensity);
    float globalI = (glitchIntensity / 100.0) * trig * actK;
    globalI *= 1.0 - (intensityRandomness / 100.0) * 0.6 * fx_hash(vec2(floor(cycle), float(intensitySeed)));
    float progEnv = sin(clamp(ease, 0.0, 1.0) * 3.14159265);
    globalI *= pctMode > 0.5 ? pow(max(progEnv, 0.0), 0.75)
                             : progEnv * 0.85 + 0.15;
    float seedFrame = freezeSource > 0.5 ? floor(frame / max(interval, 1.0)) * interval : frame;
    vec2 suv = uv;
    // Shake group
    float shakeK = shakeEnable > 0.5 ? globalI * (shakeIntensity / 100.0) * cxv3_glitch_env(phase, shakePeak, shakeMin, shakeRand, float(shakeIntensitySeed) + float(shakeIntervalSeed)) : 0.0;
    vec2 shakeOff = vec2(fx_hash(vec2(frame, float(shakeIntensitySeed))) - 0.5,
                         fx_hash(vec2(frame + 9.0, float(shakeIntervalSeed))) - 0.5);
    suv += fx_uv(shakeOff * shakeAmount * shakeK * vec2(shakeX, shakeY) / 50.0);
    suv.x += (suv.y - 0.5) * shakeSkew / 100.0 * 0.15 * shakeK;
    vec2 rd = fx_px(suv - 0.5);
    suv = 0.5 + fx_uv(fx_rot(rd, radians(shakeRotate) * shakeK * (fx_hash(vec2(frame, 4.0)) - 0.5) * 2.0));
    // Shift group: horizontal bands
    float shiftK = shiftEnable > 0.5 ? globalI * (shiftIntensity / 100.0) * cxv3_glitch_env(phase, shiftPeak, shiftMin, shiftRand, float(shiftIntensitySeed) + float(shiftIntervalSeed)) : 0.0;
    float bandH = mix(2.0, 40.0, shiftRunLength / 100.0);
    float band = floor(fx_px(suv).y / bandH);
    float bandHash = fx_hash(vec2(band, seedFrame * 0.37 + float(shiftIntensitySeed)));
    float bandOn = step(1.0 - shiftDensity / 100.0, bandHash);
    suv.x += fx_uv(vec2((bandHash - 0.5) * 2.0 * shiftAmount * shiftK * bandOn, 0.0)).x;
    suv.x += (suv.y - 0.5) * shiftSkew / 100.0 * 0.2 * shiftK * bandOn;
    float line = floor(fx_px(suv).y);
    suv.x += fx_uv(vec2((fx_hash(vec2(line, seedFrame)) - 0.5) * jitter * shiftK, 0.0)).x;
    if (lineDuplication > 0.5) {
        float dup = step(1.0 - lineDuplication / 100.0, fx_hash(vec2(band, 8.0)));
        suv.y = mix(suv.y, floor(suv.y * aurea.region.w / 4.0) * 4.0 / aurea.region.w, dup * shiftK);
    }
    int eh = int(floor(edgeHandling + 0.5));
    vec2 euv = eh == 0 ? fract(suv) : (eh == 1 ? cxv3_edge_uv(suv, 3.0) : suv);
    vec4 col = cxv3_straight(euv);
    float splitK = max(shakeK, shiftK);
    if (rgbSplit > 0.01 && splitK > 0.001) {
        vec2 off = fx_uv(shakeOff * rgbSplit * shakeK
                         + vec2(rgbSplit * splitK * 0.5
                                + bandOn * (bandHash - 0.5) * rgbSplit
                                  * shiftK * 2.0, 0.0));
        col.r = cxv3_straight(euv + off).r;
        col.b = cxv3_straight(euv - off).b;
        col.a = max(col.a, max(cxv3_straight(euv + off).a,
                               cxv3_straight(euv - off).a) * bandOn);
    }
    if (shiftK > 0.001 && bandOn > 0.5) {
        float bh2 = fx_hash(vec2(band * 3.17, float(shiftIntensitySeed) + 4.0));
        float sk = clamp(shiftK, 0.0, 1.0);
        col.rgb = cxv3_hue(col.rgb, (bh2 - 0.5) * 1.5 * sk);
        col.rgb *= 1.0 + (bh2 - 0.5) * 0.85 * sk;
        col.rgb = cxv3_sat(col.rgb, 1.0 + 0.55 * sk);
        float bandFrac = fract(fx_px(suv).y / bandH);
        float sliceEdge = 1.0 - smoothstep(0.0, 0.10, min(bandFrac, 1.0 - bandFrac));
        if (col.a > 0.01) col.rgb *= 1.0 - sliceEdge * 0.35 * sk;
    }
    // line drop
    float dropOn = step(1.0 - abs(lineDropDensity) / 100.0, fx_hash(vec2(line, 3.0)));
    if (lineDropDensity < 0.0) dropOn = 1.0 - dropOn;
    float drop = mod(line, 2.0) * (lineDrop / 100.0) * shiftK * dropOn;
    col.rgb *= 1.0 - drop * 0.8;
    if (useBackgroundColor > 0.5) col.rgb = mix(col.rgb, backgroundColor.rgb, drop * 0.7 + (1.0 - col.a) * 0.5);
    // Block damage
    float blockK = blockEnable > 0.5 ? globalI * (blockIntensity / 100.0) * cxv3_glitch_env(phase, blockPeak, blockMin, blockRand, float(blockSeed) + float(blockIntervalSeed)) : 0.0;
    if (blockK > 0.001) {
        float bs = exp2(blockSize + 3.0);
        vec2 cell = floor(fx_px(uv) / bs);
        float run = floor(cell.x / max(mix(1.0, 12.0, blockRunLength / 100.0), 1.0));
        float bh = fx_hash(vec2(run * 13.7 + cell.y * 7.1, seedFrame * 0.53 + float(blockSeed)));
        float on = step(1.0 - clamp(blockK, 0.0, 1.0) * 0.75, bh);
        vec2 blockShift = (fx_hash2(vec2(run, cell.y) + seedFrame * 0.31 + float(blockSeed)) - 0.5) * 2.0;
        vec2 blockUv = euv + fx_uv(blockShift * vec2(150.0, 44.0) * blockK);
        vec4 blockCol = cxv3_straight(blockUv);
        // A minority of blocks collapse to a flat codec colour.
        if (bh > 0.90) blockCol = cxv3_straight((cell * bs + bs * 0.5) / aurea.region.zw);
        blockCol.rgb = cxv3_sat(blockCol.rgb, blockSaturation / 100.0);
        float pat = step(1.0 - patternAmount / 100.0, fx_hash(cell + float(blockSeed)));
        float patTex = fx_hash(floor(fx_px(uv) / max(9.0 - patternComplexity / 14.0, 1.0)) + cell);
        float patOp = patternOpacity / 100.0 * (1.0 - varyPatternOpacity / 100.0 * fx_hash(cell + 5.0));
        vec3 patCol = mix(vec3(patTex * 0.35), cxv3_hue(vec3(0.9, 0.2, 0.6), bh * 6.28), varyPatternColor / 100.0 * step(0.5, bh));
        blockCol.rgb = mix(blockCol.rgb, patCol, pat * patOp * 0.45);
        blockCol.r = cxv3_straight(blockUv + fx_uv(vec2(rgbSplit * blockK, 0.0))).r;
        blockCol.b = cxv3_straight(blockUv - fx_uv(vec2(rgbSplit * blockK, 0.0))).b;
        vec3 blended = fx_blend(col.rgb, blockCol.rgb, blockBlendMode);
        col.rgb = mix(col.rgb, blended, on * clamp(blockK, 0.0, 1.0));
        col.a = max(col.a, on * blockCol.a);
    }
    // Flicker group
    float flickK = flickerEnable > 0.5 ? globalI * (flickerIntensity / 100.0) * cxv3_glitch_env(phase, flickerPeak, flickerMin, flickerRand, float(flickerIntensitySeed) + float(flickerIntervalSeed)) : 0.0;
    if (flickK > 0.001) {
        float br = (fx_hash(vec2(frame, float(flickerIntensitySeed))) - 0.5) * 2.0;
        br = mix(br, abs(br) * sign(brightnessOffset + 0.001), abs(brightnessOffset) / 100.0);
        col.rgb *= 1.0 + br * (flickerBrightness / 100.0) * flickK * (0.4 + brightnessRandomness / 100.0);
        float sa = (fx_hash(vec2(frame + 4.0, float(flickerIntervalSeed))) - 0.5) * 2.0;
        sa = mix(sa, abs(sa) * sign(saturationOffset + 0.001), abs(saturationOffset) / 100.0);
        col.rgb = cxv3_sat(col.rgb, 1.0 + sa * (flickerSaturation / 100.0) * flickK * (0.4 + saturationRandomness / 100.0));
    }
    // transition mix to reveal layer
    vec4 reveal = col;
    if (layerToReveal_connected) reveal = fx_straight(textureLod(layerToReveal, uv, 0.0));
    float mixK = clamp(ease, 0.0, 1.0);
    vec4 outCol = vec4(mix(col.rgb, reveal.rgb, mixK * (layerToReveal_connected ? 1.0 : 0.0)),
                       mix(col.a, reveal.a, mixK * (layerToReveal_connected ? 1.0 : 0.0)));
    if (!layerToReveal_connected) outCol = col;
    return outCol;
}

// ---- cx v3 extension pipeline wrapping the core (neutral defaults) ----
float cxv3_matte(vec2 q_uv, vec4 q_orig) {
    int q_m = int(floor(xMatteMode + 0.5));
    float q_k = 1.0;
    if (q_m == 1) {
        vec2 q_d = q_uv - xMatteCenter;
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_r = length(q_d) * 2.0;
        float q_rad = xMatteRadius / 100.0;
        float q_fe = max(xMatteFeather / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_rad - q_fe, q_rad + q_fe, q_r);
    } else if (q_m == 2) {
        float q_l = fx_luma(q_orig.rgb);
        float q_lo = xMatteLumaLo / 100.0; float q_hi = xMatteLumaHi / 100.0;
        float q_fe = max(xMatteFeather / 200.0, 0.001);
        q_k = smoothstep(q_lo - q_fe, q_lo + q_fe, q_l) * (1.0 - smoothstep(q_hi - q_fe, q_hi + q_fe, q_l));
    } else if (q_m == 3) {
        float q_d = distance(q_orig.rgb, xMatteChroma.rgb);
        float q_tol = xMatteChromaTol / 100.0;
        float q_soft = max(xMatteChromaSoft / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_tol, q_tol + q_soft, q_d);
    } else if (q_m == 4) {
        if (xMatteLayer_connected) {
            vec4 q_ml = textureLod(xMatteLayer, q_uv, 0.0);
            q_k = clamp(fx_luma(fx_straight(q_ml).rgb) * q_ml.a + q_ml.a * 0.0, 0.0, 1.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    }
    if (xMatteInvert > 0.5 && q_m != 0) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec3 cxv3_hue_ranges(vec3 q_c) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_h = q_hsv.x * 360.0;
    float q_shifts[6];
    q_shifts[0] = xHueReds; q_shifts[1] = xHueYellows; q_shifts[2] = xHueGreens;
    q_shifts[3] = xHueCyans; q_shifts[4] = xHueBlues; q_shifts[5] = xHueMagentas;
    float q_sats[6];
    q_sats[0] = xSatReds; q_sats[1] = xSatYellows; q_sats[2] = xSatGreens;
    q_sats[3] = xSatCyans; q_sats[4] = xSatBlues; q_sats[5] = xSatMagentas;
    float q_shift = 0.0; float q_sat = 0.0; float q_wsum = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_center = float(q_i) * 60.0;
        float q_d = abs(mod(q_h - q_center + 180.0, 360.0) - 180.0);
        float q_w = clamp(1.0 - q_d / max(xHueWidth, 1.0), 0.0, 1.0);
        q_w = q_w * q_w * (3.0 - 2.0 * q_w) * clamp(q_hsv.y * 3.0, 0.0, 1.0);
        q_shift += q_shifts[q_i] * q_w; q_sat += q_sats[q_i] * q_w; q_wsum += q_w;
    }
    if (q_wsum > 0.001) { q_shift /= max(q_wsum, 1.0); q_sat /= max(q_wsum, 1.0); }
    q_hsv.x = fract(q_hsv.x + q_shift / 360.0);
    q_hsv.y = clamp(q_hsv.y * (1.0 + q_sat / 100.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    vec2 q_d = fx_px(uv - xAnchor);
    if (xXformShow < 0.5) { q_d = fx_px(uv - xAnchor); }
    if (xXformShow > 0.5 && xFlipX > 0.5) q_d.x = -q_d.x;
    if (xXformShow > 0.5 && xFlipY > 0.5) q_d.y = -q_d.y;
    q_d = xXformShow > 0.5 ? fx_rot(q_d, -xRotate) / max(xScale / 100.0, 0.01) : q_d;
    q_tuv = xAnchor + fx_uv(q_d) - (xXformShow > 0.5 ? fx_uv(vec2(xOffsetX, xOffsetY)) : vec2(0.0));
    q_tuv = cxv3_edge_uv(q_tuv, xEdgeMode);
    vec4 q_col = cxv3_core(q_tuv);
    vec4 q_orig = cxv3_straight(uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    float q_matte = xMatteShow > 0.5 ? cxv3_matte(uv, q_orig) : 1.0;
    if (xOutShow > 0.5 && xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
    // grade: lift / gamma / gain per channel + temp/tint/contrast/sat/vibrance
    vec3 q_preGrade = q_c;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGammaR, 0.05), 1.0 / max(xGammaG, 0.05), 1.0 / max(xGammaB, 0.05)));
    q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLiftR, xLiftG, xLiftB);
    q_c.r *= 1.0 + xTemp / 200.0; q_c.b *= 1.0 - xTemp / 200.0;
    q_c.g *= 1.0 + xTint / 200.0; q_c.r *= 1.0 - xTint / 400.0; q_c.b *= 1.0 - xTint / 400.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
    q_c = cxv3_sat(max(q_c, vec3(0.0)), 1.0 + xSaturation / 100.0);
    float q_l0 = fx_luma(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    if (xGradeShow < 0.5) q_c = q_preGrade;
    if (xHueShow > 0.5) q_c = cxv3_hue_ranges(max(q_c, vec3(0.0)));
    // detail / clarity from source high-pass
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01)) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 50.0))).rgb;
        vec3 q_hp = q_orig.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(xDetailThresh / 100.0, xDetailThresh / 100.0 + 0.05, q_mag);
        float q_edge = clamp(cxv3_edge(uv, max(xDetailRadius, 0.5)) * 2.0, 0.0, 1.0);
        float q_protect = 1.0 - q_edge * (xEdgeProtect / 100.0) * 0.9;
        q_c += q_hp * (xDetailAmt / 100.0) * q_gate * q_protect;
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2 * q_protect;
    }
    // glow from thresholded blurred source
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, xGlowRadius)).rgb;
        float q_k = smoothstep(xGlowThresh / 100.0, xGlowThresh / 100.0 + max(xGlowSoft / 100.0, 0.01), fx_luma(q_blur));
        vec3 q_glow = q_blur * q_k;
        q_glow = mix(q_glow, q_glow * xGlowColor.rgb * 2.0, xGlowTintAmt / 100.0);
        q_c += q_glow * (xGlowAmt / 100.0);
        q_a = clamp(q_a + q_k * (xGlowAmt / 200.0), 0.0, 1.0);
    }
    // matte + animation pulse mix against original
    float q_pulse = 1.0 + (xAnimShow > 0.5 ? xPulseAmt / 100.0 : 0.0) * 0.5 * sin(cxv3_time() * xPulseSpeed * 6.2831853 + float(xSeed));
    float q_mixk = clamp(q_matte * q_pulse, 0.0, 1.0);
    q_c = mix(q_orig.rgb, max(q_c, vec3(0.0)), q_mixk);
    q_a = mix(q_orig.a, q_a, q_mixk);
    // output blend / mix / opacity / alpha / compare
    vec3 q_blended = fx_blend(q_orig.rgb, max(q_c, vec3(0.0)), xBlendMode);
    q_c = mix(q_c, q_blended, xOutShow > 0.5 ? xBlendAmt / 100.0 : 0.0);
    float q_mo = xOutShow > 0.5 ? clamp(xMixOriginal / 100.0, 0.0, 1.0) : 0.0;
    q_c = mix(max(q_c, vec3(0.0)), q_orig.rgb, q_mo);
    q_a = mix(q_a, q_orig.a, q_mo);
    if (xOutShow > 0.5) q_a = clamp(q_a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    int q_cm = xOutShow > 0.5 ? int(floor(xCompareMode + 0.5)) : 0;
    if (q_cm == 1) { float q_s = step(xComparePos / 100.0, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(xComparePos / 100.0 - 0.002, xComparePos / 100.0 + 0.002, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    return fx_out(vec4(max(q_c, vec3(0.0)), q_a));
}
