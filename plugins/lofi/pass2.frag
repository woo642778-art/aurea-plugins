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

vec4 sb_effect_main(vec2 uv) {
    float t = aurea.time.x;
    float eraK = eraAmount * 0.01;
    int eraI = int(floor(era + 0.5));
    // Era character multipliers (Custom = neutral).
    float resMul = 1.0; float chromaMul = 1.0; float grainMul = 1.0;
    float fadeMul = 1.0; float jitterMul = 1.0;
    if (eraI == 1) { resMul = 0.7; grainMul = 1.5; fadeMul = 1.4; }
    else if (eraI == 2) { chromaMul = 1.7; jitterMul = 1.6; grainMul = 1.2; }
    else if (eraI == 4) { resMul = 1.6; chromaMul = 0.5; grainMul = 0.6; }
    else if (eraI == 5) { fadeMul = 1.3; grainMul = 0.8; }
    else if (eraI == 6) { grainMul = 1.8; chromaMul = 0.2; }
    else if (eraI == 7) { jitterMul = 2.2; grainMul = 1.6; fadeMul = 1.2; }
    vec2 work = uv;
    // Frame jitter + wow/flutter (slow vertical wander).
    float jTick = floor(t * max(jitterSpeed, 0.1));
    vec2 jitter = (vec2(fx_hash(vec2(jTick, seed)),
                        fx_hash(vec2(seed, jTick))) - 0.5)
                * frameJitter * jitterMul * eraK;
    work += fx_uv(jitter);
    work.y += sin(t * 0.9 + seed) * (wowFlutter * 0.01) * eraK * 0.006;
    work.x += sin(uv.y * 90.0 + t * 22.0) * (wowFlutter * 0.01) * 0.0012;
    // Rolling shutter skew.
    work.x += (uv.y - 0.5) * (rollingShutter * 0.01) * eraK * 0.05
            * sin(t * 2.3);
    // Resolution drop: quantise to chunky pixels, blended by amount.
    float cell = max(pixelSize * resMul * (0.4 + resolutionDrop * 0.01), 1.0);
    vec2 grid = aurea.region.zw / cell;
    vec2 pixUv = (floor(work * grid) + 0.5) / grid;
    vec2 sampleUv = mix(work, pixUv, clamp(resolutionDrop * 0.01 * eraK, 0.0, 1.0));
    vec4 sharp = fx_src(sampleUv);
    vec4 soft = textureLod(fxa, sampleUv, 0.0);
    vec4 base = mix(sharp, soft, clamp(softFocus / 30.0, 0.0, 0.85) * eraK);
    // Chroma bleed + delay in YIQ: luma from base, chroma smeared/delayed.
    vec3 yiq = sb_rgb2yiq(fx_straight(base).rgb);
    vec3 chromaSum = vec3(0.0);
    float wsum = 0.0;
    float bleed = chromaBleed * chromaMul * eraK;
    for (int i = -3; i <= 3; i++) {
        float w = exp(-float(i * i) * 0.35);
        vec2 cuv = sampleUv + fx_uv(vec2(float(i) * max(bleed, 0.5) * 0.35
                                         + chromaDelay * eraK, 0.0));
        chromaSum += sb_rgb2yiq(fx_straight(fx_src(cuv)).rgb) * w;
        wsum += w;
    }
    chromaSum /= max(wsum, 0.001);
    vec3 col = sb_yiq2rgb(vec3(yiq.x, chromaSum.yz));
    // Faded blacks + highlight roll-off + contrast/saturation loss.
    float fade = fadedBlacks * 0.01 * fadeMul * eraK;
    col = col * (1.0 - fade * 0.55) + vec3(fade * 0.16);
    float roll = highlightRollOff * 0.01 * eraK;
    col = mix(col, col / (1.0 + max(col - 0.55, vec3(0.0)) * 1.6), roll);
    col = (col - 0.18) * (1.0 - contrastLoss * 0.01 * eraK * 0.7) + 0.18;
    col = sb_sat(col, 1.0 - saturationLoss * 0.01 * eraK);
    // Colour cast toward the cast colour in the shadows/mids.
    float lum = fx_luma(col);
    col = mix(col, castColor.rgb * (0.25 + lum),
              clamp(colorCastAmount * 0.01 * eraK, 0.0, 1.0) * 0.55);
    // Halation glow.
    vec3 glow = fx_straight(fx_bright(soft, 0.22, 0.4)).rgb;
    col += glow * vec3(1.0, 0.72, 0.5) * (halationAmount * 0.01) * eraK * 0.6;
    // Light leak from a corner.
    float leakD = length((uv - leakPosition) * vec2(1.0, 1.4));
    col += leakColor.rgb * exp(-leakD * leakD * 4.5)
         * (lightLeak * 0.01) * eraK * 0.8;
    // Tape grain, partly coloured.
    float gTick = floor(t * 24.0);
    vec2 gPos = floor(uv * aurea.region.zw / 2.0);
    float gMono = fx_hash(gPos + gTick * 1.71 + seed) - 0.5;
    vec3 gCol = vec3(fx_hash(gPos + gTick + seed),
                     fx_hash(gPos * 1.3 + gTick + seed),
                     fx_hash(gPos * 1.7 + gTick + seed)) - 0.5;
    vec3 grain = mix(vec3(gMono), gCol, grainChroma * 0.01);
    col += grain * (tapeGrain * 0.01) * grainMul * eraK * 0.4;
    // Dust specks + vertical scratches.
    float dust = step(0.997 - dustAmount * 0.00012,
                      fx_hash(floor(uv * aurea.region.zw / 3.0)
                              + floor(t * 8.0) + seed));
    col += vec3(dust) * 0.5 * eraK;
    float scratchX = fx_hash(vec2(floor(uv.x * aurea.region.z), seed));
    float scratch = step(0.9985 - dustAmount * 0.00008, scratchX)
                  * step(0.4, fx_noise(vec2(uv.y * 6.0, seed)));
    col += vec3(scratch) * 0.35 * eraK;
    // Interlace: alternate lines dimmed/shifted.
    float line = mod(floor(uv.y * aurea.region.w / 2.0), 2.0);
    col *= 1.0 - line * (interlaceAmount * 0.01) * eraK * 0.35;
    // Dropouts: brief white/black streaks.
    float dropRow = floor(uv.y * 90.0);
    float dropRnd = fx_hash(vec2(dropRow, floor(t * 6.0) + seed * 0.43));
    if (dropRnd < dropoutAmount * 0.01 * eraK * 0.12) {
        float streak = smoothstep(0.0, 0.25, uv.x)
                     * smoothstep(1.0, 0.6, uv.x);
        col = mix(col, vec3(0.92), streak * 0.8);
    }
    // Era vignette.
    float vd = length((uv - 0.5) * vec2(1.0, 1.25)) * 1.5;
    col *= 1.0 - smoothstep(0.55, 1.25, vd) * (vignetteEra * 0.01) * eraK;
    // Mono mix, black level, vertical colour bleed smear.
    col = mix(col, vec3(fx_luma(col)), monoAmount * 0.01 * eraK);
    col += vec3(blackLevel * 0.01) * 0.12;
    vec3 above = fx_straight(fx_src(sampleUv - fx_uv(vec2(0.0, 18.0)))).rgb;
    col = mix(col, above, (verticalBleed * 0.01) * eraK * 0.22);
    float alpha = fx_straight(base).a;
    // Aspect crop bars.
    if (aspectCrop > 0.5) {
        int ratio = int(floor(cropRatio + 0.5));
        float barY = aspectCrop * 0.01 * 0.28;
        float barX = aspectCrop * 0.01 * 0.28;
        if (ratio == 0) barX *= 0.6;
        else if (ratio == 1) barY *= 0.55;
        else if (ratio == 2) barX = 0.0;
        else barY *= 0.4;
        if (uv.y < barY || uv.y > 1.0 - barY
            || uv.x < barX || uv.x > 1.0 - barX) {
            col = vec3(0.008);
            alpha = 1.0;
        }
    }
    vec4 outCol = fx_out(vec4(col, alpha));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}

vec4 sb_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5 && bloomRadius > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec4 q_b = fx_bright(q_eff, q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 5.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22, 1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = sb_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = sb_hue(q_c.rgb, gradeHue);
    if (grainAmount > 0.5) {
        float q_gt = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + vec2(q_gt * 17.31, q_gt * 9.17)) - 0.5;
        q_c.rgb += vec3(q_g) * (grainAmount * 0.01) * 0.35 * max(q_c.a, 0.15);
    }
    if (vignetteAmount > 0.5) {
        float q_d = length((q_uv - vec2(0.5)) * vec2(1.0, aurea.region.z / max(aurea.region.w, 1.0))) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_s = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(q_r - q_s, q_r + q_s, q_d) * (vignetteAmount * 0.01);
    }
    vec4 q_out = fx_out(q_c);
    vec4 q_comp = fx_composite(q_out, q_src, sb_blend_mode(masterBlendMode));
    return mix(q_src, q_comp, clamp(masterMix * 0.01, 0.0, 1.0));
}
// ---- V3 original-control completion (own maths) ----
vec2 sb_x_uv(vec2 q_uv) {
    { int q_i = int(floor(tapeSpeed + 0.5)); float q_px = 0.0; if (q_i == 0) q_px = 0.0;if (q_i == 1) q_px = 3.0;if (q_i == 2) q_px = 6.0; if (q_px > 0.5) { vec2 q_g = fx_uv(vec2(q_px)); q_uv = (floor(q_uv / q_g) + 0.5) * q_g; } }
    q_uv = vec2(0.5) + (q_uv - vec2(0.5)) * (100.0 / max(overscanCrop, 1.0));
    q_uv.x += (q_uv.y - 0.5) * tapeStretch * 0.01;
    return q_uv;
}
vec4 sb_x_post(vec4 q_premul, vec2 q_uv) {
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    if (dateStamp > 0.01) { vec2 q_p = q_uv - vec2(0.06, 0.88); float q_in = step(abs(q_p.x - 0.09), 0.09) * step(abs(q_p.y), 0.035); float q_seg = step(0.5, fract(q_uv.x * 90.0)) * step(0.4, fract(q_uv.y * 160.0)); float q_blink = 0.65 + 0.35 * step(0.0, sin(aurea.time.x * 6.2831853)); q_c = mix(q_c, vec3(1.0, 0.85, 0.55), q_in * q_seg * q_blink * dateStamp * 0.009); q_a = max(q_a, q_in * dateStamp * 0.01); }
    if (autoExposure > 0.01) q_c *= 1.0 + sin(aurea.time.x * 0.9) * autoExposure * 0.004;
    if (wbDrift > 0.01) { float q_w = sin(aurea.time.x * 0.6) * wbDrift * 0.01; q_c *= vec3(1.0 + q_w * 0.3, 1.0, 1.0 - q_w * 0.3); }
    if (zoomNoise > 0.01) { float q_n = fx_hash(floor(fx_px(q_uv)) + floor(aurea.time.y) * 0.37) - 0.5; q_c += vec3(q_n) * zoomNoise * 0.004; }
    if (headClog > 0.01) { float q_b = exp(-pow((q_uv.y - fract(aurea.time.x * 0.13)) * 7.0, 2.0)); float q_n = fx_hash(floor(fx_px(q_uv) / 3.0) + floor(aurea.time.y) * 0.43); q_c = mix(q_c, vec3(q_n), q_b * headClog * 0.008); }
    if (colorUnder > 0.01) q_c = mix(q_c, vec3(fx_luma(q_c)), clamp(colorUnder * 0.01, 0.0, 1.0));
    if (frameLine > 0.01) { float q_b = frameLine * 0.005; float q_in = step(q_b, q_uv.y) * step(q_uv.y, 1.0 - q_b); q_c *= q_in; q_a = max(q_a, 1.0 - q_in); }
    if (abs(chromaPhase) > 0.01) q_c = sb_hue(q_c, chromaPhase * 0.0174533);
    if (lumaNoise > 0.01) { float q_n = fx_hash(floor(fx_px(q_uv)) + floor(aurea.time.y) * 0.37) - 0.5; q_c += vec3(q_n) * lumaNoise * 0.004; }
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}

// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
    float q_l0 = v3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
    q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
    q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
    if (v3SoftClip > 0.001) {
        float q_k = 1.0 - v3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    // detail from source high-pass
    if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
        float q_c0 = v3_lum(q_src);
        float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
        q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
    }
    // glow / halation (screen-space, thresholded result, radial falloff approx
    // via 8-tap ring at radius)
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - v3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
    }
    // grain / flicker / pulse / vignette
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
    }
    if (v3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
    }
    if (v3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * v3Pulse/200.0;
    }
    if (v3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
        q_c *= mix(1.0, q_v, v3VigAmt/100.0);
    }
    // alpha tools
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
        q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na + (1.0-q_na)*0.0 + q_a*0.0 + min(q_a,q_na)) : max(q_a, q_na);
        q_a = clamp(q_a, 0.0, 1.0);
    }
    if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
    // matte gating (mix result toward source outside matte)
    float q_mixk = v3Mix / 100.0;
    if (v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MochaOpacity, 0.0, 1.0);
    }
    // blend with source + opacity
    vec3 q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * v3Opacity/100.0;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}
vec4 aurea_main(vec2 uv) { vec2 q_uv = sb_x_uv(uv); return v3_post(sb_x_post(sb_finish(sb_effect_main(q_uv), q_uv), uv), uv); }
