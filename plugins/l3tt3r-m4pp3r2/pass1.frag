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
float lm_glyphRow(int glyph, int row) {
    if (glyph == 1 && row == 5) return 4.0;
    if (glyph == 2 && row == 1) return 4.0;
    if (glyph == 2 && row == 5) return 4.0;
    if (glyph == 3 && row == 3) return 14.0;
    if (glyph == 4 && row == 2) return 14.0;
    if (glyph == 4 && row == 4) return 14.0;
    if (glyph == 5 && row == 1) return 4.0;
    if (glyph == 5 && row == 2) return 10.0;
    if (glyph == 5 && row == 3) return 31.0;
    if (glyph == 5 && row == 4) return 10.0;
    if (glyph == 5 && row == 5) return 4.0;
    if (glyph == 6 && row == 1) return 10.0;
    if (glyph == 6 && row == 2) return 31.0;
    if (glyph == 6 && row == 3) return 10.0;
    if (glyph == 6 && row == 4) return 31.0;
    if (glyph == 6 && row == 5) return 10.0;
    if (glyph == 7 && row == 0) return 12.0;
    if (glyph == 7 && row == 1) return 26.0;
    if (glyph == 7 && row == 2) return 2.0;
    if (glyph == 7 && row == 3) return 4.0;
    if (glyph == 7 && row == 4) return 8.0;
    if (glyph == 7 && row == 5) return 22.0;
    if (glyph == 7 && row == 6) return 6.0;
    if (glyph == 8 && row == 0) return 14.0;
    if (glyph == 8 && row == 1) return 17.0;
    if (glyph == 8 && row == 2) return 23.0;
    if (glyph == 8 && row == 3) return 21.0;
    if (glyph == 8 && row == 4) return 23.0;
    if (glyph == 8 && row == 5) return 16.0;
    if (glyph == 8 && row == 6) return 14.0;
    if (glyph == 9 && row == 6) return 31.0;
    if (glyph == 10 && row == 0) return 8.0;
    if (glyph == 10 && row == 1) return 8.0;
    if (glyph == 10 && row == 2) return 8.0;
    if (glyph == 10 && row == 3) return 8.0;
    if (glyph == 10 && row == 4) return 8.0;
    if (glyph == 10 && row == 5) return 8.0;
    if (glyph == 10 && row == 6) return 14.0;
    if (glyph == 11 && row == 0) return 30.0;
    if (glyph == 11 && row == 1) return 17.0;
    if (glyph == 11 && row == 2) return 17.0;
    if (glyph == 11 && row == 3) return 30.0;
    if (glyph == 11 && row == 4) return 20.0;
    if (glyph == 11 && row == 5) return 18.0;
    if (glyph == 11 && row == 6) return 17.0;
    if (glyph == 12 && row == 0) return 31.0;
    if (glyph == 12 && row == 1) return 4.0;
    if (glyph == 12 && row == 2) return 4.0;
    if (glyph == 12 && row == 3) return 4.0;
    if (glyph == 12 && row == 4) return 4.0;
    if (glyph == 12 && row == 5) return 4.0;
    if (glyph == 12 && row == 6) return 4.0;
    if (glyph == 13 && row == 0) return 17.0;
    if (glyph == 13 && row == 1) return 17.0;
    if (glyph == 13 && row == 2) return 17.0;
    if (glyph == 13 && row == 3) return 31.0;
    if (glyph == 13 && row == 4) return 17.0;
    if (glyph == 13 && row == 5) return 17.0;
    if (glyph == 13 && row == 6) return 17.0;
    if (glyph == 14 && row == 0) return 31.0;
    if (glyph == 14 && row == 1) return 16.0;
    if (glyph == 14 && row == 2) return 16.0;
    if (glyph == 14 && row == 3) return 30.0;
    if (glyph == 14 && row == 4) return 16.0;
    if (glyph == 14 && row == 5) return 16.0;
    if (glyph == 14 && row == 6) return 31.0;
    if (glyph == 15 && row == 0) return 31.0;
    if (glyph == 15 && row == 1) return 31.0;
    if (glyph == 15 && row == 2) return 31.0;
    if (glyph == 15 && row == 3) return 31.0;
    if (glyph == 15 && row == 4) return 31.0;
    if (glyph == 15 && row == 5) return 31.0;
    if (glyph == 15 && row == 6) return 31.0;
    return 0.0;
}

float lm_bit(int glyph, int col, int row) {
    if (col < 0 || col > 4 || row < 0 || row > 6) return 0.0;
    float bits = lm_glyphRow(glyph, row);
    return mod(floor(bits / exp2(float(4 - col))), 2.0);
}
float lm_glyphMask(int glyph, vec2 local) {
    vec2 gp = local * vec2(5.0, 7.0) - vec2(0.5);
    vec2 gi = floor(gp); vec2 gf = gp - gi;
    float v00 = lm_bit(glyph, int(gi.x), int(gi.y));
    float v10 = lm_bit(glyph, int(gi.x) + 1, int(gi.y));
    float v01 = lm_bit(glyph, int(gi.x), int(gi.y) + 1);
    float v11 = lm_bit(glyph, int(gi.x) + 1, int(gi.y) + 1);
    float v = mix(mix(v00, v10, gf.x), mix(v01, v11, gf.x), gf.y);
    return smoothstep(0.34, 0.62, v);
}

vec4 lm_cellSample(vec2 cellCenterUv, vec2 cellSizePx) {
    // Always average premultiplied taps over the cell: alpha coverage is
    // the density signal on text layers. Supersampling widens the kernel.
    int ss = int(floor(supersampling + 0.5));
    float spread = ss == 0 ? 0.72 : (ss == 1 ? 0.86 : 1.0);
    vec4 sum = vec4(0.0);
    for (int j = -1; j <= 1; ++j)
        for (int i = -1; i <= 1; ++i) {
            vec2 off = vec2(float(i), float(j)) * 0.5 * cellSizePx * spread;
            sum += fx_src(cellCenterUv + fx_uv(off));
        }
    return sum / 9.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    if (waveAmount > 0.01)
        p.x += sin(p.y * 0.045 + aurea.time.x * 2.0) * waveAmount;
    float cellH = max(glyphScale, 6.0);
    float cellW = cellH * cellAspect * 0.01;
    vec2 cellSize = vec2(cellW, cellH);
    vec2 cellId = floor(p / cellSize);
    vec2 local = fract(p / cellSize);
    if (rotationJitter > 0.01) {
        float jr = (fx_hash(cellId + float(seed)) - 0.5) *
                   radians(rotationJitter);
        local = fx_rot(local - 0.5, jr) + 0.5;
    }
    vec2 cellCenterPx = (cellId + 0.5) * cellSize;
    vec4 cellP = lm_cellSample(fx_uv(cellCenterPx), cellSize);
    vec4 cell = fx_straight(cellP);
    float compLum = fx_luma(cellP.rgb)
        + fx_luma(backgroundColor.rgb) * (1.0 - clamp(cellP.a, 0.0, 1.0));
    float density = compLum * (brightness * 0.01);
    density = pow(clamp(density, 0.0, 1.0), densityCurve);
    density = clamp((density - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    density = pow(clamp(density, 0.0, 1.0), gamma);
    if (invertDensity > 0.5) density = 1.0 - density;
    int filterSel = int(floor(filterMode + 0.5));
    if (filterSel == 1) density = clamp(density * 1.25 - 0.08, 0.0, 1.0);
    else if (filterSel == 2) density = mix(density, 0.5, 0.22);
    else if (filterSel == 3) {
        float edge = abs(fx_luma(src.rgb) - fx_luma(cell.rgb));
        density = clamp(density + edge * 1.6, 0.0, 1.0);
    }
    // Reveal masks.
    float reveal = 1.0;
    int rMode = int(floor(revealMode + 0.5));
    vec2 luv = aurea_layer_uv(uv);
    if (rMode == 1) reveal = step(luv.x, revealProgress * 0.01);
    else if (rMode == 2) reveal = step(luv.y, revealProgress * 0.01);
    else if (rMode == 3)
        reveal = step(length(luv - 0.5) * 1.42, revealProgress * 0.01);
    else if (rMode == 4)
        reveal = step(fx_hash(cellId + float(seed) * 0.31), revealProgress * 0.01);
    density *= reveal;
    float levels = clamp(floor(densityLevels + 0.5), 2.0, 16.0);
    float glyphFloat = clamp(density, 0.0, 1.0) * (levels - 1.0);
    int glyphIndex = int(clamp(floor(glyphFloat + 0.5), 0.0, 15.0));
    int presetSet = int(floor(textmodePreset + 0.5));
    int glyph = glyphIndex;
    if (presetSet == 1) {           // CGA blocks: density -> block glyphs
        glyph = glyphIndex < 2 ? 0 : (glyphIndex < 5 ? 8 :
                (glyphIndex < 8 ? 6 : (glyphIndex < 12 ? 7 : 15)));
    } else if (presetSet == 2) {    // Katakana-like strokes
        glyph = 9 + int(mod(float(glyphIndex), 6.0));
        if (glyphIndex < 1) glyph = 0;
    } else if (presetSet == 3) {    // Angular runes
        glyph = glyphIndex < 1 ? 0 : 3 + int(mod(float(glyphIndex * 2), 9.0));
    } else if (presetSet == 4) {    // Braille-ish dots
        glyph = glyphIndex < 2 ? 0 : (glyphIndex < 6 ? 1 :
                (glyphIndex < 10 ? 2 : 4));
    } else if (presetSet == 5) {    // Letters only
        glyph = glyphIndex < 1 ? 0 : 9 + int(mod(float(glyphIndex), 6.0));
    }
    // Glyph weight: dilate/erode the bitmap by sampling neighbours.
    vec2 glyphLocal = clamp(local, 0.0, 1.0);
    float mask = lm_glyphMask(glyph, glyphLocal);
    float w = glyphWeight * 0.01;
    if (w > 1.02) {
        float e = (w - 1.0) * 0.16;
        mask = max(mask, lm_glyphMask(glyph, glyphLocal + vec2(e, 0.0)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal - vec2(e, 0.0)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal + vec2(0.0, e * 0.7)));
        mask = max(mask, lm_glyphMask(glyph, glyphLocal - vec2(0.0, e * 0.7)));
    } else if (w < 0.98) {
        vec2 shrunk = (glyphLocal - 0.5) / max(w, 0.2) + 0.5;
        mask = (shrunk.x < 0.0 || shrunk.x > 1.0 || shrunk.y < 0.0 ||
                shrunk.y > 1.0) ? 0.0 : lm_glyphMask(glyph, shrunk);
    }
    if (useCustomSymbols > 0.5 && customSymbols_connected) {
        float cols = clamp(floor(symbolColumns + 0.5), 1.0, 32.0);
        float rows = clamp(floor(symbolRows + 0.5), 1.0, 32.0);
        float tile = mod(float(glyphIndex), cols * rows);
        vec2 tileId = vec2(mod(tile, cols), floor(tile / cols));
        vec2 atlasUv = (tileId + clamp(local, 0.0, 1.0)) / vec2(cols, rows);
        vec4 sym = fx_straight(textureLod(customSymbols, atlasUv, 0.0));
        mask = clamp(fx_luma(sym.rgb) * sym.a * 1.6, 0.0, 1.0);
    }
    // Cl34rTyp3: interpolate toward the next-density glyph.
    if (clearType > 0.01 && presetSet == 0) {
        int nextGlyph = int(clamp(float(glyphIndex) + 1.0, 0.0, 15.0));
        float nextMask = lm_glyphMask(nextGlyph, glyphLocal);
        float fracPart = fract(glyphFloat);
        mask = mix(mask, max(mask, nextMask),
                   fracPart * clearType * 0.01);
    }
    int interp = int(floor(textureInterpolation + 0.5));
    if (interp > 0) {
        vec2 texel = vec2(1.0 / 5.0, 1.0 / 7.0);
        float soft = lm_glyphMask(glyph, glyphLocal + texel * 0.5) * 0.25 +
                     lm_glyphMask(glyph, glyphLocal - texel * 0.5) * 0.25 +
                     mask * 0.5;
        mask = mix(mask, soft, interp == 1 ? 0.45 : 0.8);
    }
    if (flickerAmount > 0.01) {
        float fl = fx_hash(cellId + floor(aurea.time.x * 18.0));
        mask *= 1.0 - step(1.0 - flickerAmount * 0.004, fl) * 0.8;
    }
    vec3 fg;
    int cmode = int(floor(colorMode + 0.5));
    if (cmode == 0) fg = cell.rgb * (0.35 + density * 0.95);
    else if (cmode == 1) fg = foregroundColor.rgb;
    else if (cmode == 2) fg = foregroundColor.rgb * (0.25 + density * 1.05);
    else if (cmode == 3) fg = mix(backgroundColor.rgb, foregroundColor.rgb,
                                  clamp(density * 1.15, 0.0, 1.0));
    else if (cmode == 4) fg = fx_lin(vec3(0.15, 1.0, 0.35)) * (0.3 + density);
    else fg = fx_lin(vec3(1.0, 0.62, 0.08)) * (0.3 + density);
    vec3 rgb = backgroundColor.rgb;
    float alpha = backgroundOpacity * 0.01;
    if (shadowAmount > 0.01) {
        vec2 shadowLocal = local - vec2(shadowOffset) / cellSize;
        float shadowMask = (shadowLocal.x < 0.0 || shadowLocal.x > 1.0 ||
                            shadowLocal.y < 0.0 || shadowLocal.y > 1.0)
            ? 0.0 : lm_glyphMask(glyph, shadowLocal);
        rgb = mix(rgb, vec3(0.0), shadowMask * shadowAmount * 0.01);
        alpha = max(alpha, shadowMask * shadowAmount * 0.01);
    }
    if (outlineAmount > 0.01) {
        float e = 0.09;
        float outline = max(max(lm_glyphMask(glyph, glyphLocal + vec2(e, 0.0)),
                                lm_glyphMask(glyph, glyphLocal - vec2(e, 0.0))),
                            max(lm_glyphMask(glyph, glyphLocal + vec2(0.0, e)),
                                lm_glyphMask(glyph, glyphLocal - vec2(0.0, e))));
        rgb = mix(rgb, outlineColor.rgb,
                  clamp(outline - mask, 0.0, 1.0) * outlineAmount * 0.01);
        alpha = max(alpha, outline * outlineAmount * 0.01);
    }
    if (chromaticFringe > 0.01) {
        vec2 fr = vec2(chromaticFringe) / cellSize;
        float mR = lm_glyphMask(glyph, glyphLocal + fr);
        float mB = lm_glyphMask(glyph, glyphLocal - fr);
        rgb = mix(rgb, vec3(fg.r, 0.0, 0.0), mR * 0.55);
        rgb = mix(rgb, vec3(0.0, 0.0, fg.b), mB * 0.55);
        alpha = max(alpha, max(mR, mB) * 0.8);
    }
    fg *= 0.88 + 0.24 * fx_hash(cellId * 2.39 + float(seed));
    rgb = mix(rgb, fg, clamp(mask, 0.0, 1.0));
    alpha = max(alpha, mask);
    if (scanlineAmount > 0.01) {
        float scan = 0.5 + 0.5 * sin(p.y / max(scanlinePeriod, 1.0) * 6.28318);
        rgb *= 1.0 - scan * scanlineAmount * 0.004;
    }
    alpha *= textureOpacity * 0.01;
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
