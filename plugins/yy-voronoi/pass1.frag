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

float vv_metric(vec2 r) {
    int metric = int(floor(distanceMetric + 0.5));
    if (metric == 1) return abs(r.x) + abs(r.y);
    if (metric == 2) return max(abs(r.x), abs(r.y));
    return length(r);
}
vec2 vv_site(vec2 cell, float disperseAmt, float evo) {
    vec2 h = fx_hash2(cell + float(randomSeed) * 0.731);
    vec2 off = (h - 0.5) * disperseAmt;
    float dirSign = fx_hash(cell * 1.71 + float(randomSeed)) > 0.5 ? 1.0 : -1.0;
    float ang = evo * 6.2831853 * dirSign + fx_hash(cell + 31.7) * 6.2831853;
    vec2 orb = vec2(cos(ang), sin(ang)) * length(off);
    return 0.5 + mix(off, orb, clamp(abs(evo) * 4.0, 0.0, 1.0));
}
vec4 vv_layer(vec2 g, float disperseAmt, float evo, out vec2 bestCell) {
    vec2 ip = floor(g);
    vec2 fp = fract(g);
    float f1 = 8.0; float f2 = 8.0;
    vec2 mr = vec2(0.0); vec2 mg = vec2(0.0);
    float smoothSum = 0.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = ip + vec2(float(i), float(j));
            vec2 hashCell = cell;
            if (repeatX > 0.5) hashCell.x = mod(cell.x, floor(repeatX + 0.5));
            if (repeatY > 0.5) hashCell.y = mod(cell.y, floor(repeatY + 0.5));
            vec2 site = vv_site(hashCell, disperseAmt, evo);
            vec2 r = vec2(float(i), float(j)) + site - fp;
            float d = vv_metric(r);
            smoothSum += exp(-d * 6.0);
            if (d < f1) { f2 = f1; f1 = d; mr = r; mg = cell; }
            else if (d < f2) { f2 = d; }
        }
    }
    bestCell = mg;
    // Exact distance to the cell border (perpendicular bisectors).
    float edge = 8.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = ip + vec2(float(i), float(j));
            if (cell == mg) continue;
            vec2 hashCell = cell;
            if (repeatX > 0.5) hashCell.x = mod(cell.x, floor(repeatX + 0.5));
            if (repeatY > 0.5) hashCell.y = mod(cell.y, floor(repeatY + 0.5));
            vec2 site = vv_site(hashCell, disperseAmt, evo);
            vec2 r = vec2(float(i), float(j)) + site - fp;
            vec2 delta = r - mr;
            float dl = length(delta);
            if (dl > 1e-5)
                edge = min(edge, dot(0.5 * (mr + r), delta / dl));
        }
    }
    float smoothF = -log(max(smoothSum, 1e-5)) / 6.0;
    return vec4(f1, f2, edge, smoothF);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv) - offsetPoint * aurea.region.zw;
    p = fx_rot(p, -patternRotation);
    p.x *= 100.0 / max(anisotropy, 1.0);
    vec2 g = p / max(gridSize, 4.0);
    float disperseAmt = dispersion * 0.01;
    if (useImageToDisperse > 0.5)
        disperseAmt *= clamp(fx_luma(src.rgb) * 1.6, 0.0, 1.0);
    float evo = evolution + aurea.time.x * evolutionSpeed;
    if (evolutionPeriod > 0.5) evo = fract(evo / evolutionPeriod) * evolutionPeriod;
    vec2 bestCell;
    vec4 v = vv_layer(g, disperseAmt, evo, bestCell);
    float value;
    int calc = int(floor(colorCalculation + 0.5));
    if (calc == 0) value = 1.0 - clamp(v.x * v.x * 1.35, 0.0, 1.0);
    else if (calc == 1) value = 1.0 - clamp(v.x * 1.25, 0.0, 1.0);
    else if (calc == 2) value = clamp(v.z * 3.2, 0.0, 1.0);
    else if (calc == 3) value = fx_hash(bestCell + float(randomSeed) * 1.13);
    else if (calc == 4) value = clamp((v.y - v.x) * 2.4, 0.0, 1.0);
    else value = 1.0 - clamp(mix(v.x, v.w, smoothAmount * 0.01) * 1.2, 0.0, 1.0);
    if (detailLayer > 0.01) {
        vec2 detailCell;
        vec4 vd = vv_layer(g / max(detailScale * 0.01, 0.05), disperseAmt,
                           evo * 1.7, detailCell);
        float detailVal = 1.0 - clamp(vd.x * 1.25, 0.0, 1.0);
        value = mix(value, detailVal, detailLayer * 0.01);
    }
    value = clamp((value - 0.5) * (contrast1 * 0.01) + 0.5, 0.0, 1.0);
    value *= brightness * 0.01;
    if (posterize > 0.5)
        value = floor(clamp(value, 0.0, 1.0) * floor(posterize + 0.5)) /
                max(floor(posterize + 0.5) - 1.0, 1.0);
    if (invertCells > 0.5) value = 1.0 - value;
    float jitter = 1.0 + (fx_hash(bestCell * 2.3 + float(randomSeed)) - 0.5) *
                   cellJitter * 0.01;
    vec3 rgb = mix(vec3(clamp(value, 0.0, 1.0)),
                   mix(colorA.rgb, colorB.rgb, clamp(value, 0.0, 1.0)),
                   colorMix * 0.01) * jitter;
    if (gradientMix > 0.01)
        rgb = mix(rgb, cellGradient(clamp(value, 0.0, 1.0)).rgb, gradientMix * 0.01);
    if (edgeWidth > 0.01) {
        float edgePx = v.z * gridSize;
        float edgeMask = 1.0 - smoothstep(edgeWidth * 0.5 - 1.0,
                                          edgeWidth * 0.5 + 1.0, edgePx);
        rgb = mix(rgb, edgeColor.rgb, edgeMask);
    }
    float alpha = rgbOnly > 0.5 ? src.a : clamp(value, 0.0, 1.0);
    alpha = mix(src.a, alpha, textureOpacity * 0.01);
    if (rgbOnly > 0.5) alpha = src.a;
    vec4 tex = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    vec4 comp = yy_composite20(tex, src, voronoiBlendMode);
    if (voronoiBlendMode < 0.5)
        comp = vec4(mix(src.rgb, tex.rgb, textureOpacity * 0.01), tex.a);
    return fx_out(comp);
}
