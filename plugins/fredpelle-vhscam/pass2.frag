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

// Camcorder OSD drawn procedurally: REC dot, battery, corner brackets,
// 7-segment date + running timecode. No font assets.
float osd_digit(vec2 p, vec2 origin, vec2 size, float digit) {
    vec2 q = (p - origin) / size;
    if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return 0.0;
    return sb_seg_digit(q, digit);
}
float osd_number(vec2 p, vec2 origin, vec2 size, float value, float digits) {
    float cov = 0.0;
    float v = value;
    for (int i = 0; i < 4; i++) {
        if (float(i) >= digits) break;
        float place = pow(10.0, digits - 1.0 - float(i));
        float digit = floor(mod(v / place, 10.0));
        cov = max(cov, osd_digit(p, origin + vec2(size.x * 1.35 * float(i), 0.0),
                                 size, digit));
    }
    return cov;
}
vec4 sb_effect_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    float t = aurea.time.x;
    float osdK = overlays * 0.01;
    if (osdK < 0.01) return mix(fx_src(uv), col, clamp(amount * 0.01, 0.0, 1.0));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = vec2(uv.x * aspect, uv.y);
    float s = osdSize * 0.01;
    vec2 digitSize = vec2(0.016, 0.03) * s;
    float cov = 0.0;
    float recCov = 0.0;
    // REC indicator (blinking dot) top-left.
    if (showRec > 0.5) {
        float blink = step(0.45, fract(t * 0.9));
        vec2 dotC = vec2(0.055 * aspect, 0.075);
        recCov = smoothstep(0.016 * s, 0.012 * s, length(p - dotC)) * blink;
        // Blocky "REC" suggestion: three glyph blocks beside the dot.
        for (int i = 0; i < 3; i++) {
            vec2 o = vec2((0.085 + float(i) * 0.026) * aspect, 0.058);
            cov = max(cov, osd_digit(p, o, digitSize * 1.15,
                                     float(8 - i * 3)));
        }
    }
    // Battery outline + level bars top-right.
    if (showBattery > 0.5) {
        vec2 b0 = vec2(aspect - 0.135 * aspect, 0.052);
        vec2 b1 = vec2(aspect - 0.045 * aspect, 0.098);
        vec2 q = (p - b0) / (b1 - b0);
        float outline = step(0.0, q.x) * step(q.x, 1.0)
                      * step(0.0, q.y) * step(q.y, 1.0)
                      * (1.0 - step(0.08, q.x) * step(q.x, 0.92)
                             * step(0.16, q.y) * step(q.y, 0.84));
        float bars = step(0.12, q.x) * step(q.x, 0.12 + batteryLevel * 0.0076)
                   * step(0.24, q.y) * step(q.y, 0.76);
        float nub = step(1.0, q.x) * step(q.x, 1.12)
                  * step(0.3, q.y) * step(q.y, 0.7);
        cov = max(cov, max(outline, max(bars, nub)));
    }
    // Corner brackets.
    if (showCorners > 0.5) {
        vec2 m = vec2(0.035 * aspect, 0.045);
        vec2 q = abs(p - vec2(aspect * 0.5, 0.5));
        vec2 lim = vec2(aspect * 0.5, 0.5) - m;
        float arm = 0.055 * s;
        float thick = 0.006 * s;
        float nearX = step(lim.x - arm, q.x) * step(q.x, lim.x);
        float nearY = step(lim.y - arm, q.y) * step(q.y, lim.y);
        float edgeX = step(abs(q.x - lim.x), thick);
        float edgeY = step(abs(q.y - lim.y), thick);
        cov = max(cov, max(edgeX * nearY, edgeY * nearX));
    }
    // Date stamp bottom-left: YYYY MM DD.
    if (showDate > 0.5) {
        vec2 o = vec2(0.045 * aspect, 0.905);
        cov = max(cov, osd_number(p, o, digitSize, osdYear, 4.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 6.2, 0.0),
                                  digitSize, osdMonth, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 9.6, 0.0),
                                  digitSize, osdDay, 2.0));
    }
    // Running timecode bottom-right: HH:MM:SS from the start time.
    if (showTimecode > 0.5) {
        float total = osdHour * 3600.0 + osdMinute * 60.0 + t;
        float hh = mod(floor(total / 3600.0), 24.0);
        float mm = mod(floor(total / 60.0), 60.0);
        float ss = mod(floor(total), 60.0);
        vec2 o = vec2(aspect - digitSize.x * 12.5, 0.905);
        cov = max(cov, osd_number(p, o, digitSize, hh, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 3.4, 0.0),
                                  digitSize, mm, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 6.8, 0.0),
                                  digitSize, ss, 2.0));
        // Colon dots.
        vec2 c1 = o + vec2(digitSize.x * 3.05, digitSize.y * 0.32);
        vec2 c2 = o + vec2(digitSize.x * 6.45, digitSize.y * 0.32);
        cov = max(cov, smoothstep(0.005, 0.003, length(p - c1)));
        cov = max(cov, smoothstep(0.005, 0.003, length(p - c2)));
    }
    vec4 straight = fx_straight(col);
    // OSD glow: soft halo approximated by a blurred coverage estimate.
    float glow = cov * (osdGlow * 0.01) * 0.35;
    straight.rgb += osdColor.rgb * glow;
    straight.rgb = mix(straight.rgb, osdColor.rgb, clamp(cov, 0.0, 1.0) * osdK);
    straight.rgb = mix(straight.rgb, vec3(1.0, 0.08, 0.05),
                       clamp(recCov, 0.0, 1.0) * osdK);
    straight.a = max(straight.a, max(cov, recCov) * osdK);
    vec4 outCol = fx_out(straight);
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
vec4 aurea_main(vec2 uv) { return sb_finish(sb_effect_main(uv), uv); }
