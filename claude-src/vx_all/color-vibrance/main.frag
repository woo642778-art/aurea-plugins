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

vec4 vc_finish(vec4 col, vec2 uv, vec4 orig, sampler2D glowTex) {
    vec4 st = fx_straight(col);
    vec3 rgb = st.rgb;
    if (glowAmt > 0.01) {
        vec4 bl = fx_blur_tex(glowTex, uv, glowRadius, 12);
        rgb += fx_bright(bl, 0.3, 0.6).rgb * (glowAmt / 100.0) /
               max(st.a, 0.25);
    }
    rgb = rgb * pow(2.0, brightness * 2.0);
    rgb = (rgb - 0.18) * (1.0 + contrast) + 0.18;
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_hsv2rgb(hsv);
    }
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        rgb += (g - 0.5) * (grainAmt / 100.0) * 0.3;
    }
    if (vignetteAmt > 0.01) {
        vec2 d = (uv - 0.5) * vec2(aurea.region.z /
                                    max(aurea.region.w, 1.0), 1.0);
        rgb *= 1.0 - (vignetteAmt / 100.0) *
               smoothstep(0.35, 1.15, length(d) * 1.35);
    }
    vec4 graded = aurea_premultiply(vec4(max(rgb, vec3(0.0)),
                                         clamp(st.a, 0.0, 1.0) *
                                         (opacity / 100.0)));
    vec4 comp = fx_composite(graded, orig, blendMode);
    return mix(orig, comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
float vc_softclip(float x) { return x / (1.0 + max(x - 1.0, 0.0)); }
vec3 vc_softclip3(vec3 c) {
    return vec3(vc_softclip(c.r), vc_softclip(c.g), vc_softclip(c.b));
}

float cv_hue_dist(float a, float b) {
    float d = abs(fract(a - b + 0.5) - 0.5);
    return d;  // 0..0.5 turns
}
float cv_band(float hue, float center) {
    return clamp(1.0 - cv_hue_dist(hue, center) * 7.0, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 st = fx_straight(src);
    vec3 rgb = st.rgb;
    float alpha = st.a;
    if (premultFix > 0.5 && alpha > 0.001 && alpha < 0.999) {
        // Feathered masks fade colour toward the matte colour; restore the
        // straight colour the premultiplication diluted.
        rgb = mix(rgb, rgb / max(alpha, 0.2), 0.65);
    }
    float luma = fx_luma(rgb);
    float chan = luma;
    int cs = int(floor(channelSrc + 0.5));
    if (cs == 1) chan = rgb.r;
    else if (cs == 2) chan = rgb.g;
    else if (cs == 3) chan = rgb.b;
    else if (cs == 4) chan = alpha;
    else if (cs == 5) chan = max(rgb.r, max(rgb.g, rgb.b));
    float mask = smoothstep(chanThresh / 100.0,
                            chanThresh / 100.0 + max(chanSoft, 0.1) / 100.0,
                            chan);
    vec3 tint = fx_straight(tintColor).rgb;
    if (abs(tintHue) > 0.0001) {
        vec3 th = fx_rgb2hsv(max(tint, vec3(0.0)));
        th.x = fract(th.x + tintHue / 6.2831853);
        tint = fx_hsv2rgb(th);
    }
    vec3 hiCol = fx_straight(highlightColor).rgb;
    vec3 shCol = fx_straight(shadowColor).rgb;
    float amt = vibranceAmt / 100.0;
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    float skin = cv_band(hsv.x, 0.075) *
                 smoothstep(0.08, 0.3, hsv.y) *
                 (1.0 - smoothstep(0.55, 0.85, hsv.y));
    float protect = (1.0 - (protectSat / 100.0) * hsv.y) *
                    (1.0 - (skinProtect / 100.0) * skin) *
                    (1.0 - (highlightProtect / 100.0) *
                           smoothstep(0.7, 1.0, luma)) *
                    (1.0 - (shadowProtect / 100.0) *
                           (1.0 - smoothstep(0.0, 0.25, luma)));
    int mode = int(floor(colorMode + 0.5));
    vec3 outc = rgb;
    float v = pow(clamp(chan, 0.0, 4.0), curveGamma);
    if (mode == 0) {
        // Colorize: shadow -> Color -> highlight ramp driven by channel,
        // scaled so midtones hit the chosen colour at full vibrance.
        vec3 ramp = mix(shCol * (shadowAmt / 100.0), tint,
                        smoothstep(0.0, 0.55, v));
        ramp = mix(ramp, hiCol * (highlightAmt / 100.0),
                   smoothstep(0.55, 1.0, v));
        vec3 hot = ramp * (0.35 + 1.3 * v) * amt;
        outc = mix(rgb, hot, mask * clamp(protect + 0.35, 0.0, 1.0));
    } else if (mode == 1) {
        // Vibrance boost: muted colours gain most, saturated/skin least.
        float gain = 1.0 + amt * 1.6 * (1.0 - hsv.y) * protect * mask;
        hsv.y = clamp(hsv.y * gain, 0.0, 1.0);
        vec3 boosted = fx_hsv2rgb(hsv);
        outc = mix(rgb, boosted, clamp(amt, 0.0, 1.0));
        outc = mix(outc, outc * (0.6 + 0.8 * tint),
                   clamp(amt - 1.0, 0.0, 1.0) * 0.5 * mask);
    } else if (mode == 2) {
        float shW = (1.0 - smoothstep(0.0, 0.6, v)) * (shadowAmt / 100.0);
        float hiW = smoothstep(0.45, 1.0, v) * (highlightAmt / 100.0);
        outc = rgb * mix(vec3(1.0), tint * 2.2, clamp(shW * amt, 0.0, 1.0)
                         * mask);
        outc = mix(outc, hiCol * max(luma, 0.05) * 1.6,
                   clamp(hiW * amt, 0.0, 1.0) * 0.55 * mask);
    } else if (mode == 3) {
        vec3 duo = mix(shCol * (shadowAmt / 100.0),
                       hiCol * (highlightAmt / 100.0),
                       smoothstep(0.05, 0.95, v));
        duo = mix(duo, tint * (0.4 + v), 0.45 *
                  (1.0 - abs(v - 0.5) * 2.0));
        outc = mix(rgb, duo * amt, mask);
    } else {
        float hd = cv_hue_dist(hsv.x, fract(targetHue / 6.2831853)) * 360.0;
        float sel = 1.0 - smoothstep(hueRange * (1.0 - hueRangeSoft / 200.0),
                                     hueRange, hd);
        hsv.y = clamp(hsv.y * (1.0 + amt * 1.8 * sel * protect), 0.0, 1.0);
        hsv.z *= 1.0 + 0.35 * amt * sel;
        outc = mix(rgb, fx_hsv2rgb(hsv), mask * clamp(sel + 0.15, 0.0, 1.0));
        outc = mix(outc, tint * max(luma, 0.08) * 1.8,
                   sel * clamp(amt - 1.2, 0.0, 1.0) * 0.6);
    }
    // Seven hue bands (sat + hue), weighted by hue proximity.
    vec3 bh = fx_rgb2hsv(max(outc, vec3(0.0)));
    float wR = cv_band(bh.x, 0.0);   float wO = cv_band(bh.x, 0.083);
    float wY = cv_band(bh.x, 0.167); float wG = cv_band(bh.x, 0.333);
    float wC = cv_band(bh.x, 0.5);   float wB = cv_band(bh.x, 0.667);
    float wM = cv_band(bh.x, 0.833);
    float satMul = 1.0 + (wR * redSat + wO * orangeSat + wY * yellowSat +
                           wG * greenSat + wC * cyanSat + wB * blueSat +
                           wM * magentaSat) / 100.0;
    float hueAdd = (wR * redHue + wO * orangeHue + wY * yellowHue +
                    wG * greenHue + wC * cyanHue + wB * blueHue +
                    wM * magentaHue) / 360.0;
    bh.y = clamp(bh.y * satMul, 0.0, 1.0);
    bh.x = fract(bh.x + hueAdd);
    outc = fx_hsv2rgb(bh);
    // Temperature / tint balance, levels, fade, punch.
    outc *= vec3(1.0 + temperature / 220.0, 1.0 - abs(tintBalance) / 400.0,
                 1.0 - temperature / 220.0);
    outc.g *= 1.0 - tintBalance / 250.0;
    outc = (outc - blackPoint / 200.0) /
           max(1.0 - (blackPoint + whitePoint) / 200.0, 0.05);
    outc = mix(outc, outc * 0.75 + vec3(0.16), fadeAmt / 100.0);
    float ol = fx_luma(outc);
    outc = (outc - 0.18) * (0.55 + 0.45 * punchAmt / 100.0) + 0.18;
    outc = mix(vec3(fx_luma(outc)), outc, 0.6 + 0.4 * punchAmt / 100.0);
    if (preserveLuma > 0.5 && mode == 1) {
        float nl = max(fx_luma(outc), 1e-4);
        outc *= mix(1.0, luma / nl, 0.55);
    }
    if (gamutSafe > 0.5) outc = vc_softclip3(max(outc, vec3(0.0)));
    outc = max(outc, vec3(0.0));
    if (createAlpha > 0.5) {
        int um = int(floor(unmultMode + 0.5));
        float a = 0.0;
        if (um == 0) a = max(rgb.r, max(rgb.g, rgb.b));
        else if (um == 1) a = 1.0 - min(rgb.r, min(rgb.g, rgb.b));
        else {
            vec3 tc = max(tint, vec3(0.02));
            a = max(rgb.r / tc.r, max(rgb.g / tc.g, rgb.b / tc.b));
        }
        a = pow(clamp(a, 0.0, 1.0), alphaGamma);
        a = smoothstep(alphaThresh / 100.0,
                       alphaThresh / 100.0 + 0.08, a);
        alpha = a;
        if (a > 0.001) outc = outc / max(a, 0.15);
    }
    vec4 col = aurea_premultiply(vec4(outc, clamp(alpha, 0.0, 1.0)));
    return vc_finish(col, uv, src, aurea_source);
}
