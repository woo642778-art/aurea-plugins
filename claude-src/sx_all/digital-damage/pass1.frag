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

// ---- Sapphire rebuild common helpers (own maths) ----
float sx_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 sx_sat(vec3 q_c, float q_amt) {
    float q_l = sx_lum(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int sx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 sx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
// Anisotropic golden-disc blur of a sampler; radius in layer px, aspect xy.
vec4 sx_blur_aniso(sampler2D q_s, vec2 q_uv, vec2 q_radius_px, int q_taps) {
    if (max(q_radius_px.x, q_radius_px.y) < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_radius_px;
        float q_w = exp(-2.4 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Directional (line) blur of a sampler along unit dir, half-length px.
vec4 sx_blur_dir(sampler2D q_s, vec2 q_uv, vec2 q_dir, float q_len_px, int q_taps) {
    if (q_len_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1)) * 2.0 - 1.0;
        float q_w = exp(-2.0 * q_t * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_dir * q_t * q_len_px), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Sapphire-style threshold extraction: keep amount above threshold (per channel,
// threshold add colour shifts the threshold per channel), soft knee.
vec3 sx_thresh(vec3 q_c, float q_thr, vec3 q_add, float q_soft) {
    vec3 q_t = vec3(q_thr) + q_add;
    vec3 q_k = smoothstep(q_t, q_t + max(q_soft, 0.001), q_c);
    return max(q_c - q_t, vec3(0.0)) * q_k;
}
// Sobel edge magnitude + direction on source luma; q_step in px.
vec3 sx_edge(vec2 q_uv, float q_step_px) {
    vec2 q_e = fx_uv(vec2(q_step_px));
    float q_tl = sx_lum(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = sx_lum(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = sx_lum(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = sx_lum(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = sx_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = sx_lum(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = sx_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = sx_lum(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    vec2 q_g = vec2(q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl,
                    q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr);
    return vec3(length(q_g), q_g);
}
float sx_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_amp * fx_noise(q_p);
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec2(17.3, 9.1);
        q_amp *= 0.5;
    }
    return q_v / max(q_norm, 1e-5);
}
vec4 sx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    q_c *= finBrightness;
    q_c = max((q_c - 0.18) * finContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, finSaturation);
    if (abs(finHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_c);
        q_hsv.x = fract(q_hsv.x + finHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = pow(q_c, vec3(1.0 / max(finGamma, 0.05)));
    q_c *= vec3(1.0 + finTemp * 0.25, 1.0 - finTint * 0.18, 1.0 - finTemp * 0.25);
    q_c = mix(q_c, vec3(sx_lum(q_c) * 0.85 + 0.08), finFade / 100.0);
    if (finGrain > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(finGrainSize, 0.1));
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_g * (finGrain / 100.0) * 0.35;
    }
    if (finVignette > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(1.0, 1.0 - max(finVigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, finVignette / 100.0);
    }
    vec3 q_blended = fx_blend(max(q_orig.rgb, vec3(0.0)), max(q_c, vec3(0.0)), finBlend);
    float q_a = mix(q_orig.a, q_res.a, finOpacity / 100.0);
    vec3 q_rgb = mix(max(q_orig.rgb, vec3(0.0)), q_blended, finOpacity / 100.0);
    return fx_out(vec4(q_rgb, q_a));
}

// finishing via sx_finish: finBrightness finContrast finSaturation finHue finGamma finTemp finTint finFade finGrain finGrainSize finVignette finVigSoft finBlend finOpacity

float gate(float always, float salt, float frame) {
    // Blink gate: damage family active on a hash-chosen subset of frames.
    float slot = floor(frame * max(blinkFreq, 0.1) / 12.0);
    float h = fx_hash(vec2(slot * 0.37 + salt * 13.7, seed * 3.1));
    return step(h, clamp(always * timeIntensity, 0.0, 1.0));
}
float areaMask(vec2 uv, float scale, float threshold, float salt, float frame) {
    vec2 p = uv * vec2(scale / max(damageSizeRelX, 0.05), scale)
           / max(damageSize, 0.02) + salt * 17.0 + seed;
    float n = sx_fbm(p + floor(frame * 0.5) * 0.13, 3);
    return smoothstep(threshold, threshold + 0.18, n);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float frame = aurea.time.y;
    vec2 px = fx_px(uv);
    vec2 suv = uv;
    float flowMask = 0.0;
    // Slice tears: whole rows jump sideways on some frames.
    float rowId = floor(px.y / max(6.0 * damageSize, 1.0));
    float tearH = fx_hash(vec2(rowId, floor(frame * 0.7) + seed * 9.0));
    float tear = step(1.0 - sliceTear / 100.0 * 0.22 * intensity, tearH);
    suv.x += tear * (fx_hash(vec2(rowId, 4.7)) - 0.5) * 0.14 * intensity;
    // Block shift displacement.
    if (shiftOn > 0.5) {
        float m = areaMask(uv, 7.0, shiftThreshold, 2.0, frame)
                * gate(shiftAlways, 2.0, frame);
        vec2 blockId = floor(uv * vec2(14.0 / max(damageSizeRelX, 0.05), 14.0)
                             / max(damageSize, 0.02));
        vec2 off = (fx_hash2(blockId + floor(frame) * 0.61 + seed) - 0.5)
                 * shiftAmount * 0.6 * intensity;
        suv += off * m;
    }
    // Flow: blocks drift as if motion vectors were lost.
    if (flowOn > 0.5) {
        float m = areaMask(uv, flowBlockFreq * 2.0, flowThreshold, 7.0, frame)
                * gate(0.55, 7.0, frame);
        vec2 blockId = floor(uv * flowBlockFreq * 3.0 / max(damageSize, 0.02));
        vec2 dir = fx_hash2(blockId + seed * 5.0) - 0.5;
        suv += dir * fract(frame * 0.03 * flowSpeed) * 0.08 * m * intensity;
        flowMask = m;
    }
    vec4 res = fx_straight(fx_src(sx_edge_uv(suv, 3.0)));
    vec3 col = sx_sat(res.rgb, 1.0 + flowMask * flowDamageAmt * 0.8);
    float alpha = res.a;
    // Pixelate areas with overdriven colour.
    if (pixelateOn > 0.5) {
        float m = areaMask(uv, 5.0, pixelateThreshold + 0.35, 4.0, frame)
                * gate(0.6, 4.0, frame);
        float cell = max(aurea.region.y / max(pixelateFreq, 1.0), 1.0);
        vec2 puv = fx_uv((floor(px / cell) + 0.5) * cell);
        vec3 pix = fx_straight(fx_src(puv)).rgb;
        pix = sx_sat(pix, pixelateOverdrive);
        if (pixelateOverdrive > 1.9) pix = mix(pix, 1.0 - pix, 0.35);
        col = mix(col, pix, m * clamp(intensity, 0.0, 1.0));
    }
    // Freeze areas: quantized, over-saturated, JPEG-error speckled.
    if (freezeOn > 0.5) {
        float m = areaMask(uv, 4.0, freezeThreshold + 0.45, 1.0, frame)
                * gate(freezeAlways + 0.35, 1.0, frame);
        float levels = mix(4.0, 32.0, clamp(freezeQuality, 0.0, 1.0));
        vec3 frozen = floor(col * levels) / levels;
        frozen = sx_sat(frozen, freezeSaturation);
        vec2 dct = floor(px / 8.0);
        frozen += (fx_hash(dct + floor(frame / max(float(freezeFrames), 1.0))) - 0.5)
                * freezeErrs * 2.4;
        col = mix(col, max(frozen, vec3(0.0)), m);
    }
    // Block noise bands with chroma overdrive.
    if (blockNoiseOn > 0.5) {
        float m = areaMask(uv, 9.0, blocksThreshold, 5.0, frame)
                * gate(0.65, 5.0, frame);
        vec2 blockId = floor(vec2(px.x / (26.0 * damageSize * damageSizeRelX),
                                  px.y / (9.0 * damageSize)));
        vec3 noiseCol = fx_hash2(blockId + floor(frame) * 0.83 + seed).xyx;
        noiseCol = sx_sat(noiseCol, 1.0 + blocksChroma * 2.2);
        float soft = clamp(1.0 - blocksSoftness * 0.35, 0.25, 1.0);
        col = mix(col, noiseCol, m * soft * clamp(blocksIntensity * intensity * 0.55, 0.0, 0.92));
        alpha = mix(alpha, 1.0, m * blocksAffectAlpha);
    }
    // Brights noise in horizontal bands.
    if (brightsOn > 0.5) {
        float band = sx_fbm(vec2(uv.y * brightsBandFreq * 3.0, floor(frame) * 0.29 + seed), 2);
        float m = smoothstep(brightsBandThreshold, brightsBandThreshold + 0.2, band)
                * smoothstep(brightsThreshold, brightsThreshold + 0.25, sx_lum(col))
                * gate(0.6, 3.0, frame);
        float n = fx_hash(floor(px / 2.0) + floor(frame) * 1.7);
        col += (n - 0.5) * m * 0.9 * intensity;
    }
    // Inverted recoloured bands.
    if (invertOn > 0.5) {
        float m = areaMask(uv, invertPatternFreq * 2.5, invertThreshold + 0.3, 6.0, frame)
                * gate(0.55, 6.0, frame);
        vec3 inv = (1.0 - col) * (1.0 - invertDarken * 0.45);
        inv = sx_sat(inv, 1.7);
        col = mix(col, max(inv, vec3(0.0)), m * 0.85);
    }
    // RGB split + chroma shift, stronger inside damaged areas.
    float dmg = areaMask(uv, 6.0, 0.45, 8.0, frame);
    vec2 splitOff = fx_uv(vec2(rgbSplit * (0.35 + dmg), 0.0));
    col.r = mix(col.r, fx_straight(fx_src(suv + splitOff)).r, 0.75);
    col.b = mix(col.b, fx_straight(fx_src(suv - splitOff)).b, 0.75);
    vec3 chromaSrc = fx_straight(fx_src(suv + fx_uv(vec2(0.0, chromaShift)))).rgb;
    col = mix(col, vec3(sx_lum(col)) + (chromaSrc - vec3(sx_lum(chromaSrc))),
              clamp(chromaShift / 16.0, 0.0, 0.7) * (0.4 + dmg));
    // Scanlines.
    float scan = 0.5 + 0.5 * sin(px.y * 3.14159);
    col *= 1.0 - (scanlines / 100.0) * 0.45 * scan;
    col = mix(col, orig.rgb, mixWithSource);
    // quality: extra smoothing tap count is honoured via a light denoise mix
    if (quality > 2.5) col = mix(col, fx_straight(fx_blur_src(uv, 1.2, 16)).rgb, 0.12);
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
