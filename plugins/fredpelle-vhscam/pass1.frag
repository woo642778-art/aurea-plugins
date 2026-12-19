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

float sb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int sb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
vec2 sb_mirror_uv(vec2 q_uv) {
    vec2 q_w = mod(q_uv, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
// RGB <-> YIQ (NTSC). Chroma lives in I/Q so it can be smeared/delayed
// while luma stays sharp: the core of composite/VHS looks.
vec3 sb_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 sb_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
// 7-segment digit, q_p in cell space 0..1, returns coverage.
float sb_seg_digit(vec2 q_p, float q_digit) {
    int q_d = int(floor(q_digit + 0.5));
    float q_a = 1.0; float q_b = 1.0; float q_c = 1.0; float q_dd = 1.0;
    float q_e = 1.0; float q_f = 1.0; float q_g = 1.0;
    if (q_d == 0) { q_g = 0.0; }
    else if (q_d == 1) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 2) { q_c = 0.0; q_f = 0.0; }
    else if (q_d == 3) { q_e = 0.0; q_f = 0.0; }
    else if (q_d == 4) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; }
    else if (q_d == 5) { q_b = 0.0; q_e = 0.0; }
    else if (q_d == 6) { q_b = 0.0; }
    else if (q_d == 7) { q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 9) { q_e = 0.0; }
    float q_t = 0.16;
    float q_hseg = step(abs(q_p.x - 0.5), 0.42);
    float q_vseg = step(abs(q_p.y - 0.25), 0.25) + step(abs(q_p.y - 0.75), 0.25);
    float q_cov = 0.0;
    q_cov = max(q_cov, q_a * q_hseg * step(abs(q_p.y - 0.06), q_t * 0.5));
    q_cov = max(q_cov, q_g * q_hseg * step(abs(q_p.y - 0.5), q_t * 0.5));
    q_cov = max(q_cov, q_dd * q_hseg * step(abs(q_p.y - 0.94), q_t * 0.5));
    q_cov = max(q_cov, q_f * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_b * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_e * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    q_cov = max(q_cov, q_c * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    return q_cov * step(0.0, q_vseg);
}

vec4 vhs_tape(vec2 uv, float t) {
    vec2 res = aurea.region.zw;
    vec2 work = uv;
    // Vertical shake (whole frame) + per-line wobble (tape path).
    float vShake = (fx_noise(vec2(t * 3.1, seed * 0.37)) - 0.5)
                 * (vShakeAmount * 0.01) * 0.02;
    work.y += vShake;
    float lineId = floor(uv.y * res.y / 2.0);
    float wobble = (fx_noise(vec2(lineId * 0.14, t * 2.2 + seed)) - 0.5)
                 * (lineWobble * 0.01) * 0.012;
    work.x += wobble;
    // Tracking band: a noisy horizontal band that rolls through.
    float trackPos = fract(t * trackingSpeed * 0.12 + seed * 0.07);
    float trackDist = abs(uv.y - trackPos);
    float trackBand = smoothstep(trackingWidth * 0.01, 0.0, trackDist)
                    * (trackingAmount * 0.01);
    float trackSkew = (uv.y - trackPos) / max(trackingWidth * 0.01, 0.01);
    work.x += trackBand * (fx_hash(vec2(lineId, floor(t * 24.0))) - 0.5) * 0.09
            + trackBand * trackSkew * 0.035;
    float syncTear = exp(-pow(trackSkew - 1.0, 2.0) * 6.0)
                   * (trackingAmount * 0.01);
    work.x += syncTear * 0.05 * (0.5 + fx_noise(vec2(t * 9.0, seed)));
    // Head-switching tear near the bottom edge.
    float headZone = smoothstep(1.0 - headSwitchHeight * 0.01, 1.0, uv.y);
    float headTear = headZone * (headSwitchAmount * 0.01);
    work.x += headTear * (0.05 + 0.09 * fx_noise(vec2(t * 5.0, seed))
                          + 0.04 * sin(uv.y * 220.0 + t * 40.0));
    work.y -= headTear * 0.02;
    // Glitch bursts: random slice shoves.
    float gTick = floor(t * 3.0);
    float gFire = step(1.0 - glitchProbability * 0.01,
                       fx_hash(vec2(gTick, seed * 0.83)));
    float sliceId = floor(uv.y * 28.0);
    float sliceRnd = fx_hash(vec2(sliceId, gTick + seed));
    if (gFire > 0.5 && sliceRnd < glitches * 0.01 * 0.6) {
        work.x += (sliceRnd - 0.5) * (glitches * 0.01) * 0.22;
    }
    // Aspect ratio squeeze (4:3 pillarbox feel).
    float squeeze = aspectRatio * 0.01;
    work.x = 0.5 + (work.x - 0.5) / max(1.0 - squeeze * 0.22, 0.4);
    // Sample: luma sharp, chroma low-passed and delayed (YIQ).
    vec4 sharp = fx_src(work);
    vec3 sharpYiq = sb_rgb2yiq(fx_straight(sharp).rgb);
    vec3 chromaSum = vec3(0.0);
    float wsum = 0.0;
    for (int i = -4; i <= 6; i++) {
        float fi = float(i);
        // Asymmetric kernel: chroma lags and smears to the right.
        float w = fi < 0.0 ? exp(-fi * fi * 0.55) : exp(-fi * 0.42);
        vec2 cuv = work + fx_uv(vec2(fi * max(chromaBleed, 0.5) * 0.34
                                     + chromaDelay, 0.0));
        vec3 yiqC = sb_rgb2yiq(fx_straight(fx_src(cuv)).rgb);
        // Vertical chroma averaging across adjacent lines (colour-under).
        vec2 lineOff = fx_uv(vec2(0.0, 1.6));
        yiqC.yz = yiqC.yz * 0.55
                + sb_rgb2yiq(fx_straight(fx_src(cuv + lineOff)).rgb).yz * 0.225
                + sb_rgb2yiq(fx_straight(fx_src(cuv - lineOff)).rgb).yz * 0.225;
        chromaSum += yiqC * w;
        wsum += w;
    }
    chromaSum /= max(wsum, 0.001);
    // Sharpness: luma unsharp against a small blur.
    vec4 blur = fx_blur_src(work, 3.0, 16);
    float blurLuma = fx_luma(fx_straight(blur).rgb);
    vec2 hOff = fx_uv(vec2(2.2, 0.0));
    float hLuma = (sb_rgb2yiq(fx_straight(fx_src(work + hOff)).rgb).x
                 + sb_rgb2yiq(fx_straight(fx_src(work - hOff)).rgb).x) * 0.5;
    float lumaBW = mix(sharpYiq.x, hLuma, 0.38);
    float ring = (sharpYiq.x - blurLuma) * (sharpness * 0.01 - 0.5);
    ring = ring / (1.0 + abs(ring) * 3.0);
    float luma = lumaBW + ring;
    vec3 col = sb_yiq2rgb(vec3(luma, chromaSum.yz * (chromaAmount * 0.01)));
    // Camera grade: exposure, gamma, shadows, brightness.
    col *= exposure * 0.01;
    col = pow(max(col, vec3(0.0)), vec3(1.0 / max(gammaCurve, 0.1)));
    col += vec3(shadows * 0.01) * (1.0 - clamp(fx_luma(col), 0.0, 1.0)) * 0.25;
    col *= brightness * 0.01;
    // Tracking band noise + static + flicker.
    float nStreak = fx_noise(vec2(uv.x * res.x * 0.03, uv.y * res.y * 0.5)
                             + floor(t * 30.0) * 7.31 + seed);
    float nFine = fx_hash(floor(uv * res / 2.0) + floor(t * 30.0) + seed);
    float n = nStreak * 0.7 + nFine * 0.3;
    vec3 trackCol = vec3(n) * vec3(1.05, 0.95, 1.1);
    col = mix(col, trackCol, clamp(trackBand * 0.85 + syncTear * 0.5, 0.0, 1.0));
    col += (n - 0.5) * (staticAmount * 0.01) * 0.5;
    // Chroma phase rotation inside the tracking band (rainbow shift).
    if (trackBand > 0.01) {
        vec3 yiqT = sb_rgb2yiq(col);
        float ph = trackBand * 2.2;
        float cs = cos(ph); float sn = sin(ph);
        yiqT.yz = mat2(cs, -sn, sn, cs) * yiqT.yz;
        col = sb_yiq2rgb(yiqT);
    }
    float flick = 1.0 - (flickerAmount * 0.01) * 0.3
                * fx_hash(vec2(floor(t * 18.0), seed * 0.29));
    col *= flick;
    // Mosaic blocks (digital zoom / censorship blocks).
    if (mosaicAmount > 0.5) {
        vec2 grid = res / max(mosaicSize, 2.0);
        vec2 pixUv = (floor(uv * grid) + 0.5) / grid;
        vec3 pixCol = fx_straight(fx_src(pixUv)).rgb;
        col = mix(col, pixCol, clamp(mosaicAmount * 0.01, 0.0, 1.0));
    }
    // Interlace combing.
    float line = mod(floor(uv.y * res.y / 2.0), 2.0);
    col *= 1.0 - line * (interlaceAmount * 0.01) * 0.32;
    // Dropout streaks.
    float dropRow = floor(uv.y * 110.0);
    float dropRnd = fx_hash(vec2(dropRow, floor(t * 7.0) + seed * 0.51));
    if (dropRnd < dropoutAmount * 0.01 * 0.14) {
        float dashX = fx_hash(vec2(dropRow * 1.37, floor(t * 7.0) + seed));
        float dashLen = 0.06 + 0.30 * fx_hash(vec2(dropRow * 2.9, seed));
        float streak = smoothstep(0.0, 0.03, uv.x - dashX)
                     * smoothstep(dashLen, dashLen * 0.4, uv.x - dashX);
        float dashCol = fx_hash(vec2(dropRow * 4.1, seed)) > 0.35 ? 0.92 : 0.04;
        col = mix(col, vec3(dashCol), streak * 0.85);
    }
    float headBar = smoothstep(0.985, 1.0, uv.y) * (headSwitchAmount * 0.01);
    col = mix(col, vec3(nFine * 0.7), headBar * 0.8);
    float alpha = fx_straight(sharp).a;
    if (squeeze > 0.5 && (work.x < 0.0 || work.x > 1.0)) {
        col = vec3(0.01);
        alpha = 1.0;
    }
    return fx_out(vec4(col, alpha));
}

vec4 aurea_main(vec2 uv) {
    vec4 col = vhs_tape(uv, aurea.time.x);
    // Camera preset character on top of the tape core.
    int preset = int(floor(cameraPreset + 0.5));
    float k = presetAmount * 0.01;
    vec4 straight = fx_straight(col);
    vec3 c = straight.rgb;
    if (preset == 1 || preset == 7) {          // Broadcast / Pro: clean
        c = sb_sat(c, 1.0 + 0.12 * k);
        c *= 1.0 + 0.05 * k;
    } else if (preset == 2) {                  // Broadcast 2: warm studio
        c *= vec3(1.0 + 0.07 * k, 1.0, 1.0 - 0.07 * k);
    } else if (preset >= 3 && preset <= 5) {   // Camcorders: consumer look
        c = sb_sat(c, 1.0 + 0.18 * k);
        c = mix(c, c * vec3(1.04, 0.99, 0.94), k);
    } else if (preset == 6) {                  // Point & Shoot: punchy
        c = sb_sat(c, 1.0 + 0.3 * k);
        c = (c - 0.18) * (1.0 + 0.15 * k) + 0.18;
    } else if (preset == 8) {                  // Surveillance: green-grey
        float lum = fx_luma(c);
        c = mix(c, vec3(lum) * vec3(0.85, 1.08, 0.9), 0.75 * k);
    }
    // Thermal palette (preset or manual amount).
    float thermalK = clamp(thermalAmount * 0.01
                           + (preset == 9 ? k : 0.0), 0.0, 1.0);
    if (thermalK > 0.01) {
        float lum = clamp(fx_luma(c), 0.0, 1.0);
        vec3 thermal = fx_hsv2rgb(vec3(mix(0.72, 0.0, lum), 0.95,
                                       0.25 + lum * 0.95));
        c = mix(c, thermal, thermalK);
    }
    return fx_out(vec4(c, straight.a));
}
