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


// ---- rx common helpers (own maths) ----
vec2 rx_edge_uv(vec2 q_uv, float q_mode) {
    if (q_mode > 0.5 && q_mode < 1.5) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_mode > 1.5 && q_mode < 2.5) {
        vec2 q_m = mod(q_uv, 2.0);
        return mix(q_m, 2.0 - q_m, step(1.0, q_m));
    }
    if (q_mode > 2.5) return fract(q_uv);
    return q_uv;
}
vec4 rx_src_e(vec2 q_uv, float q_mode) {
    return textureLod(aurea_source, rx_edge_uv(q_uv, q_mode), 0.0);
}
float rx_chan_of(vec4 q_c, float q_ch) {
    vec4 q_s = fx_straight(q_c);
    if (q_ch < 0.5) return q_c.a;
    if (q_ch < 1.5) return q_s.r;
    if (q_ch < 2.5) return q_s.g;
    if (q_ch < 3.5) return q_s.b;
    return fx_luma(q_s.rgb);
}
vec3 rx_yuv(vec3 q_c) {
    float q_y = fx_luma(q_c);
    return vec3(q_y, (q_c.b - q_y) * 0.5389, (q_c.r - q_y) * 0.6350);
}
vec3 rx_unyuv(vec3 q_c) {
    float q_r = q_c.x + q_c.z / 0.6350;
    float q_b = q_c.x + q_c.y / 0.5389;
    float q_g = (q_c.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152;
    return vec3(q_r, q_g, q_b);
}
float rx_region_mask(vec2 q_uv) {
    if (regionEnable < 0.5) return 1.0;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_half = vec2(regionSize / 200.0 * q_asp, regionSize / 200.0);
    vec2 q_d = abs(q_uv - regionCenter) - q_half;
    float q_soft = max(regionSoft, 0.5) / max(aurea.region.w, 1.0);
    float q_m = 1.0 - smoothstep(-q_soft, q_soft, max(q_d.x, q_d.y));
    return regionInvert > 0.5 ? 1.0 - q_m : q_m;
}
vec4 rx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (glowAmt > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, glowRadius, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, brightness * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + contrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                            vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (grainAmt / 100.0) * 0.35 * q_col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) *
            vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (vignetteAmt / 100.0) *
            smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (opacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, blendMode);
    return mix(q_orig, q_comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
vec4 rx_tail(vec4 q_col, vec2 q_uv, vec4 q_orig, vec4 q_diff) {
    vec4 q_c = q_col;
    q_c.rgb *= vec3(chanR, chanG, chanB) / 100.0;
    float q_af = chanA / 100.0;
    q_c = vec4(q_c.rgb * q_af, clamp(q_c.a * q_af, 0.0, 1.0));
    q_c = mix(q_orig, q_c, rx_region_mask(q_uv));
    if (viewMode > 0.5 && viewMode < 1.5) return q_orig;
    if (viewMode > 1.5 && viewMode < 2.5)
        return vec4(abs(q_diff.rgb) * viewGain, 1.0);
    if (viewMode > 2.5 && viewMode < 3.5)
        return vec4(vec3(q_c.a), 1.0);
    if (viewMode > 3.5) return vec4(vec3(fx_luma(q_c.rgb)), 1.0);
    return rx_finish(q_c, q_uv, q_orig);
}

vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec4 srcStat = textureLod(fxa, uv, 0.0);
    vec4 refStat = textureLod(fxb, uv, 0.0);
    vec4 localSrc = fx_blur_tex(fxa, uv, localSize * 0.25, 16);
    vec4 localRef = fx_blur_tex(fxb, uv, localSize * 0.25, 16);
    vec3 srcMean = mix(srcStat.rgb, localSrc.rgb, localAmt / 200.0);
    vec3 refMean = mix(refStat.rgb, localRef.rgb, localAmt / 200.0);
    float srcStd = sqrt(max(srcStat.a -
        pow(fx_luma(srcStat.rgb), 2.0), 0.0004));
    float refStd = sqrt(max(refStat.a -
        pow(fx_luma(refStat.rgb), 2.0), 0.0004));
    float amt = amount / 100.0;
    vec3 rgb = os;
    if (matchMode < 0.5) {                        // mean shift
        rgb = os + (refMean - srcMean) * amt;
    } else if (matchMode < 2.5) {                 // mean+contrast/transfer
        float stdGain = clamp(refStd / srcStd, 0.4, 2.5);
        vec3 gain = clamp(refMean / max(srcMean, vec3(0.02)),
                          vec3(0.35), vec3(2.8));
        vec3 transferred = (os - srcMean) * stdGain + refMean;
        vec3 gained = os * gain;
        rgb = mix(transferred, gained, matchMode < 1.5 ? 0.35 : 0.75);
        rgb = mix(os, rgb, amt);
    } else if (matchMode < 3.5) {                 // texture match
        rgb = os + (refMean - srcMean) * amt * 0.7;
    } else {                                      // black/white points
        vec3 lo = mix(targetBlack.rgb, refMean * 0.25, refMix / 100.0);
        vec3 hi = mix(targetWhite.rgb,
                      refMean + (vec3(1.0) - refMean) * 0.8,
                      refMix / 100.0);
        vec3 norm = clamp((os - srcMean * 0.35) /
                          max(vec3(1.0) - srcMean * 0.7, vec3(0.1)),
                          0.0, 1.5);
        rgb = mix(os, lo + norm * (hi - lo), amt);
    }
    // per-channel and luma/chroma amounts
    vec3 chanAmt = vec3(redAmt, greenAmt, blueAmt) / 100.0;
    rgb = mix(os, rgb, clamp(chanAmt, vec3(0.0), vec3(1.5)));
    vec3 oy = rx_yuv(os); vec3 ry = rx_yuv(rgb);
    ry.x = mix(oy.x, ry.x, clamp(lumaAmt / 100.0, 0.0, 1.5));
    ry.yz = mix(oy.yz, ry.yz, clamp(chromaAmt / 100.0, 0.0, 1.5));
    rgb = rx_unyuv(ry);
    // black/white/gamma/saturation/hue trims toward reference character
    float refLuma = fx_luma(refMean); float srcLuma = fx_luma(srcMean);
    rgb += (targetBlack.rgb - vec3(0.02)) * blackMatch / 100.0 *
           (1.0 - smoothstep(0.0, 0.35, fx_luma(rgb))) * 0.4;
    rgb += (targetWhite.rgb - vec3(0.95)) * whiteMatch / 100.0 *
           smoothstep(0.6, 1.0, fx_luma(rgb)) * 0.4;
    float gAmt = gammaMatch / 100.0 *
        clamp(refLuma / max(srcLuma, 0.02), 0.6, 1.6);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gAmt, 0.2)));
    rgb = pow(max(rgb, vec3(0.0)), vec3(contrastCurve)) *
          pow(max(refLuma, 0.05), 1.0 - contrastCurve);
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    vec3 refHsv = fx_rgb2hsv(max(refMean, vec3(0.0)));
    vec3 srcHsv = fx_rgb2hsv(max(srcMean, vec3(0.0)));
    hsv.y *= clamp(1.0 + (refHsv.y - srcHsv.y) *
                   saturationMatch / 100.0, 0.0, 2.5);
    float hueDiff = refHsv.x - srcHsv.x;
    hueDiff -= floor(hueDiff + 0.5);
    hsv.x = fract(hsv.x + hueDiff * hueMatch / 100.0 * 0.5);
    rgb = fx_hsv2rgb(hsv);
    // texture / grain transfer from reference high frequencies
    if ((textureAmt > 0.5 || matchMode > 2.5 && matchMode < 3.5) &&
        refLayer_connected) {
        vec4 refBlur = fx_blur_tex(refLayer, uv, textureRadius, 12);
        vec3 refHp = fx_straight(textureLod(refLayer, uv, 0.0)).rgb -
                     fx_straight(refBlur).rgb;
        float tw = max(textureAmt / 100.0,
                       matchMode > 2.5 && matchMode < 3.5 ? 0.7 : 0.0);
        rgb += refHp * tw * 0.8;
    }
    if (grainMatch > 0.5) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 5.0));
        rgb += (g - 0.5) * grainMatch / 100.0 * 0.12;
    }
    // protections
    float lum = fx_luma(os);
    float protect = 1.0;
    protect *= 1.0 - highlightProtect / 100.0 *
               smoothstep(0.75, 1.0, lum) * 0.8;
    protect *= 1.0 - shadowProtect / 100.0 *
               (1.0 - smoothstep(0.0, 0.18, lum)) * 0.8;
    vec3 osHsv = fx_rgb2hsv(max(os, vec3(0.0)));
    float skin = smoothstep(0.12, 0.03, abs(osHsv.x - 0.07)) *
                 smoothstep(0.15, 0.4, osHsv.y);
    protect *= 1.0 - skinProtect / 100.0 * skin * 0.75;
    rgb = mix(os, rgb, clamp(protect, 0.0, 1.0));
    // crop window limits where the match applies
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 cd = abs(uv - cropCenter) -
              vec2(cropSize / 200.0 * asp, cropSize / 200.0);
    float cropMask = 1.0 - smoothstep(-cropSoft / aurea.region.w,
                                      cropSoft / aurea.region.w,
                                      max(cd.x, cd.y));
    rgb = mix(os, rgb, cropSize >= 199.0 ? 1.0 : cropMask);
    if (temporalSmooth > 0.5) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        float md = length(os - fx_straight(hist).rgb);
        float gate = 1.0 - smoothstep(0.08, 0.4, md);
        rgb = mix(rgb, fx_straight(hist).rgb,
                  temporalSmooth / 100.0 * 0.45 * gate);
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), orig.a));
    return rx_tail(col, uv, orig, col - orig);
}
