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
float tr_digitRow(int digit, int row) {
    if (digit == 0 && row == 0) return 7.0;
    if (digit == 0 && row == 1) return 5.0;
    if (digit == 0 && row == 2) return 5.0;
    if (digit == 0 && row == 3) return 5.0;
    if (digit == 0 && row == 4) return 7.0;
    if (digit == 1 && row == 0) return 2.0;
    if (digit == 1 && row == 1) return 6.0;
    if (digit == 1 && row == 2) return 2.0;
    if (digit == 1 && row == 3) return 2.0;
    if (digit == 1 && row == 4) return 7.0;
    if (digit == 2 && row == 0) return 6.0;
    if (digit == 2 && row == 1) return 1.0;
    if (digit == 2 && row == 2) return 2.0;
    if (digit == 2 && row == 3) return 4.0;
    if (digit == 2 && row == 4) return 7.0;
    if (digit == 3 && row == 0) return 6.0;
    if (digit == 3 && row == 1) return 1.0;
    if (digit == 3 && row == 2) return 2.0;
    if (digit == 3 && row == 3) return 1.0;
    if (digit == 3 && row == 4) return 6.0;
    if (digit == 4 && row == 0) return 5.0;
    if (digit == 4 && row == 1) return 5.0;
    if (digit == 4 && row == 2) return 7.0;
    if (digit == 4 && row == 3) return 1.0;
    if (digit == 4 && row == 4) return 1.0;
    if (digit == 5 && row == 0) return 7.0;
    if (digit == 5 && row == 1) return 4.0;
    if (digit == 5 && row == 2) return 6.0;
    if (digit == 5 && row == 3) return 1.0;
    if (digit == 5 && row == 4) return 6.0;
    if (digit == 6 && row == 0) return 2.0;
    if (digit == 6 && row == 1) return 4.0;
    if (digit == 6 && row == 2) return 6.0;
    if (digit == 6 && row == 3) return 5.0;
    if (digit == 6 && row == 4) return 2.0;
    if (digit == 7 && row == 0) return 7.0;
    if (digit == 7 && row == 1) return 1.0;
    if (digit == 7 && row == 2) return 2.0;
    if (digit == 7 && row == 3) return 2.0;
    if (digit == 7 && row == 4) return 2.0;
    if (digit == 8 && row == 0) return 2.0;
    if (digit == 8 && row == 1) return 5.0;
    if (digit == 8 && row == 2) return 2.0;
    if (digit == 8 && row == 3) return 5.0;
    if (digit == 8 && row == 4) return 2.0;
    if (digit == 9 && row == 0) return 2.0;
    if (digit == 9 && row == 1) return 5.0;
    if (digit == 9 && row == 2) return 3.0;
    if (digit == 9 && row == 3) return 1.0;
    if (digit == 9 && row == 4) return 2.0;
    return 0.0;
}

float tr_digit(int digit, vec2 local) {
    if (local.x < 0.0 || local.x > 1.0 || local.y < 0.0 || local.y > 1.0)
        return 0.0;
    int col = int(clamp(floor(local.x * 3.0), 0.0, 2.0));
    int row = int(clamp(floor(local.y * 5.0), 0.0, 4.0));
    float bits = tr_digitRow(digit, row);
    return mod(floor(bits / exp2(float(2 - col))), 2.0);
}
float tr_number(float value, vec2 p, vec2 origin, float digitH) {
    float digitW = digitH * 0.62;
    float mask = 0.0;
    float v = clamp(floor(value + 0.5), 0.0, 9999.0);
    for (int i = 0; i < 4; ++i) {
        float place = pow(10.0, float(3 - i));
        int digit = int(mod(floor(v / place), 10.0));
        vec2 local = (p - origin - vec2(float(i) * digitW * 1.25, 0.0)) /
                     vec2(digitW, digitH);
        mask = max(mask, tr_digit(digit, local));
    }
    return mask;
}

float tr_maskAt(vec2 px) {
    return textureLod(fxb, fx_uv(px), 0.0).r;
}
// Estimate one tracking cell's blob: coverage, blobCenter, bounding box.
vec4 tr_cellBlob(vec2 cellOrigin, float cellSize, out vec2 bboxMin,
                 out vec2 bboxMax) {
    vec2 weighted = vec2(0.0); float total = 0.0;
    bboxMin = cellOrigin + cellSize; bboxMax = cellOrigin;
    for (int j = 0; j < 5; ++j) {
        for (int i = 0; i < 5; ++i) {
            vec2 samplePx = cellOrigin +
                (vec2(float(i), float(j)) + 0.5) / 5.0 * cellSize;
            float m = tr_maskAt(samplePx);
            weighted += samplePx * m; total += m;
            if (m > 0.35) {
                bboxMin = min(bboxMin, samplePx - cellSize * 0.1);
                bboxMax = max(bboxMax, samplePx + cellSize * 0.1);
            }
        }
    }
    float coverage = total / 25.0;
    vec2 blobCenter = total > 0.001 ? weighted / total
                                  : cellOrigin + cellSize * 0.5;
    return vec4(blobCenter, coverage, total);
}
float tr_boxBorder(vec2 p, vec2 bMin, vec2 bMax, float width) {
    vec2 center = (bMin + bMax) * 0.5;
    vec2 halfSize = (bMax - bMin) * 0.5;
    vec2 d = abs(p - center) - halfSize;
    float outside = length(max(d, vec2(0.0)));
    float inside = min(max(d.x, d.y), 0.0);
    float sdf = outside + inside;
    return 1.0 - smoothstep(width * 0.5 - 1.0, width * 0.5 + 1.0, abs(sdf));
}
vec4 yy_core_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    if (maskPreview > 0.5) {
        float m = tr_maskAt(p);
        vec3 preview = mix(src.rgb * 0.25, trackColor.rgb, m);
        return fx_out(vec4(yy_finish(preview, uv), 1.0));
    }
    float qualityScale = qualityPreset < 0.5 ? 1.5
                       : qualityPreset < 1.5 ? 1.0
                       : qualityPreset < 2.5 ? 0.72 : 0.5;
    float cellSize = max(trackingGrid * qualityScale, 32.0);
    float estCells = (aurea.region.z * aurea.region.w) / (cellSize * cellSize);
    if (estCells > float(maxObjects))
        cellSize *= sqrt(estCells / max(float(maxObjects), 1.0));
    vec2 cellId = floor(p / cellSize);
    float overlay = overlayOpacity * 0.01;
    vec3 rgb = src.rgb * (1.0 - sourceDim * 0.01);
    float alpha = src.a;
    int connMode = int(floor(connectionMode + 0.5));
    // Evaluate the 3x3 neighbourhood of tracking cells so boxes, markers,
    // labels and connection lines are not clipped at cell borders (the
    // old single-cell version cut every overlay at the grid lines).
    vec4 blobs[9];
    vec2 bMins[9];
    vec2 bMaxs[9];
    float blobOn[9];
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            int idx = (j + 1) * 3 + (i + 1);
            vec2 origin = (cellId + vec2(float(i), float(j))) * cellSize;
            vec2 mn; vec2 mx;
            blobs[idx] = tr_cellBlob(origin, cellSize, mn, mx);
            bMins[idx] = mn; bMaxs[idx] = mx;
            blobOn[idx] = (blobs[idx].z * 100.0 >= minBlobCoverage
                           && blobs[idx].z > 0.004) ? 1.0 : 0.0;
        }
    }
    // Connection lines first (under boxes): sequential = right+down,
    // full mesh adds diagonals, star links to frame centre, nearest =
    // right only.
    if (connMode != 4 && lineWidth > 0.01) {
        for (int idx = 0; idx < 9; ++idx) {
            if (blobOn[idx] < 0.5) continue;
            vec2 from = blobs[idx].xy;
            if (connMode == 1) {
                float d = yy_seg(p, from, aurea.region.zw * 0.5);
                float lm = 1.0 - smoothstep(lineWidth * 0.5 - 1.0,
                                            lineWidth * 0.5 + 1.0, d);
                rgb = mix(rgb, lineColor.rgb, lm * lineOpacity * 0.01 * overlay);
                alpha = max(alpha, lm * overlay);
                continue;
            }
            int col = idx - (idx / 3) * 3;
            int row = idx / 3;
            for (int k = 0; k < 4; ++k) {
                int dc = k == 0 ? 1 : k == 1 ? 0 : k == 2 ? 1 : -1;
                int dr = k == 0 ? 0 : 1;
                if (connMode == 3 && k > 0) break;
                if (connMode == 0 && k > 1) break;
                int nc = col + dc; int nr = row + dr;
                if (nc < 0 || nc > 2 || nr > 2) continue;
                int nidx = nr * 3 + nc;
                if (blobOn[nidx] < 0.5) continue;
                vec2 target = blobs[nidx].xy;
                float d = yy_seg(p, from, target);
                float lm = 1.0 - smoothstep(lineWidth * 0.5 - 1.0,
                                            lineWidth * 0.5 + 1.0, d);
                rgb = mix(rgb, lineColor.rgb, lm * lineOpacity * 0.01 * overlay);
                alpha = max(alpha, lm * overlay);
                if (showArrows > 0.5) {
                    vec2 dir = normalize(target - from + vec2(1e-4));
                    vec2 tip = mix(from, target, arrowPosition * 0.01);
                    float halfAng = radians(arrowAngle);
                    vec2 wing1 = tip - fx_rot(dir, halfAng) * arrowSize;
                    vec2 wing2 = tip - fx_rot(dir, -halfAng) * arrowSize;
                    float ad = min(yy_seg(p, tip, wing1), yy_seg(p, tip, wing2));
                    if (arrowFilled > 0.5) ad = min(ad, yy_seg(p, wing1, wing2));
                    float am = 1.0 - smoothstep(lineWidth * 0.5,
                                                lineWidth * 0.5 + 1.5, ad);
                    rgb = mix(rgb, lineColor.rgb, am * overlay);
                    alpha = max(alpha, am * overlay);
                }
            }
        }
    }
    // Boxes, markers, labels for every active blob in the neighbourhood.
    for (int idx = 0; idx < 9; ++idx) {
        if (blobOn[idx] < 0.5) continue;
        vec2 bboxMin = bMins[idx];
        vec2 bboxMax = bMaxs[idx];
        vec2 blobCenter = blobs[idx].xy;
        vec2 inBox = step(bboxMin, p) * step(p, bboxMax);
        float fillMask = inBox.x * inBox.y;
        rgb = mix(rgb, bboxColor.rgb, fillMask * bboxFillOpacity * 0.01 * overlay);
        float border = tr_boxBorder(p, bboxMin, bboxMax, bboxBorderWidth);
        if (cornerSegmentsOnly > 0.5) {
            vec2 boxSize = bboxMax - bboxMin;
            float cl = cornerLength * 0.01;
            vec2 rel = (p - bboxMin) / max(boxSize, vec2(1.0));
            float nearX = clamp(step(rel.x, cl) + step(1.0 - cl, rel.x), 0.0, 1.0);
            float nearY = clamp(step(rel.y, cl) + step(1.0 - cl, rel.y), 0.0, 1.0);
            border *= clamp(nearX + nearY - 1.0, 0.0, 1.0);
        }
        rgb = mix(rgb, bboxColor.rgb, border * bboxBorderOpacity * 0.01 * overlay);
        alpha = max(alpha, border * overlay);
        int marker = int(floor(centerMarker + 0.5));
        vec2 mp = p - blobCenter;
        float markerMask = 0.0;
        if (marker == 0)
            markerMask = 1.0 - smoothstep(markerSize * 0.5 - 1.0,
                                          markerSize * 0.5 + 1.0, length(mp));
        else if (marker == 1)
            markerMask = max(1.0 - smoothstep(1.5, 2.5, abs(mp.x)),
                             1.0 - smoothstep(1.5, 2.5, abs(mp.y)))
                       * step(length(mp), markerSize)
                       + (1.0 - smoothstep(markerSize * 0.55, markerSize * 0.55 + 1.5,
                                           abs(length(mp) - markerSize * 0.55)));
        else if (marker == 2) {
            float d1 = abs(mp.x - mp.y) * 0.7071;
            float d2 = abs(mp.x + mp.y) * 0.7071;
            markerMask = (1.0 - smoothstep(1.5, 2.5, min(d1, d2)))
                       * step(length(mp), markerSize);
        } else if (marker == 3)
            markerMask = 1.0 - smoothstep(1.5, 2.5,
                                          abs(length(mp) - markerSize * 0.7));
        markerMask = clamp(markerMask, 0.0, 1.0);
        rgb = mix(rgb, markerColor.rgb, markerMask * overlay);
        alpha = max(alpha, markerMask * overlay);
        if (showCoordinates > 0.5) {
            vec2 textOrigin = vec2(bboxMin.x, bboxMin.y - textSize - 6.0);
            float textMask = tr_number(blobCenter.x, p, textOrigin, textSize);
            textMask = max(textMask, tr_number(blobCenter.y, p,
                textOrigin + vec2(textSize * 3.4, 0.0), textSize));
            rgb = mix(rgb, textColor.rgb, textMask * overlay);
            alpha = max(alpha, textMask * overlay);
        }
        if (showIds > 0.5) {
            vec2 cid = cellId + vec2(float(idx - (idx / 3) * 3 - 1),
                                     float(idx / 3 - 1));
            float idValue = mod(cid.x * 7.0 + cid.y * 13.0, 100.0);
            vec2 idOrigin = vec2(bboxMax.x - textSize * 1.7,
                                 bboxMin.y - textSize - 6.0);
            float idMask = tr_number(idValue, p, idOrigin, textSize);
            rgb = mix(rgb, textColor.rgb, idMask * overlay);
            alpha = max(alpha, idMask * overlay);
        }
    }
    if (glowAmount > 0.01) {
        float m = fx_blur_tex(fxb, uv, glowRadius, 24).r;
        vec3 glowRgb = mix(bboxColor.rgb, glowColor.rgb, glowTint * 0.01);
        rgb += glowRgb * m * glowAmount * 0.0016 *
               smoothstep(glowThreshold * 0.01,
                          glowThreshold * 0.01 + glowSoftness * 0.01, m);
    }
    rgb = yy_finish(rgb, uv);
    vec4 result = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    vec4 comp = fx_composite(result, src, blendMode);
    if (blendMode < 0.5) comp = result;
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}


vec4 yy_pro(vec4 res, vec4 src, vec2 uv) {
    if (proShowHud < 0.5) return res;
    vec3 c = res.rgb; float a = res.a;
    vec2 p = fx_px(uv);
    vec2 luv = aurea_layer_uv(uv);
    c = mix(c, c * 0.35, proBackdrop * 0.01 * (1.0 - a));
    vec2 grid = abs(fract(p / max(proGridScale, 4.0)) - 0.5);
    float gridLine = smoothstep(0.485, 0.5, max(grid.x, grid.y));
    c = mix(c, proGridColor.rgb, gridLine * proGridAmount * 0.01);
    a = max(a, gridLine * proGridAmount * 0.006);
    float sweepPos = fract(aurea.time.x * proSweepSpeed);
    float sweep = exp(-pow((luv.x - sweepPos) * 9.0, 2.0));
    c += proGridColor.rgb * sweep * proSweepAmount * 0.005;
    float pulse = 0.5 + 0.5 * sin(aurea.time.x * proPulseSpeed * 6.28318);
    c *= 1.0 + (pulse - 0.5) * proPulseAmount * 0.008 * a;
    vec2 cornerD = min(luv, 1.0 - luv);
    float frame = (1.0 - smoothstep(0.012, 0.02, min(cornerD.x, cornerD.y))) *
                  step(max(cornerD.x, cornerD.y), 0.16);
    c = mix(c, proGridColor.rgb, frame * proCornerFrame * 0.01);
    a = max(a, frame * proCornerFrame * 0.008);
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
