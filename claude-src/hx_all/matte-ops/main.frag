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


// ---- Silhouette-node common helpers (own maths) ----
vec4 hx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (finGlow > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, finGlowRad, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (finGlow / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (finGlow / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, finBright * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + finContrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, finSat / 100.0);
    if (abs(finHue) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + finHue / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGrain > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (finGrain / 100.0) * 0.35 * q_col.a;
    }
    if (finVig > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (finVig / 100.0) * smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (finOpacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, finBlend);
    return mix(q_orig, q_comp, clamp(finMix / 100.0, 0.0, 1.0));
}
float hx_clip(float q_a, float q_blk, float q_wht) {
    return clamp((q_a - q_blk) / max(q_wht - q_blk, 0.001), 0.0, 1.0);
}
float hx_alpha_at(vec2 q_uv, vec2 offPx) { return fx_src(q_uv + fx_uv(offPx)).a; }
// Matte edge q_band: 0 in solid interior/exterior, 1 on the alpha edge.
float hx_band(vec2 q_uv, float q_width) {
    float q_a0 = fx_src(q_uv).a;
    float q_mn = q_a0; float q_mx = q_a0;
    for (int i = 0; i < 8; i++) {
        float q_ang = float(i) * 0.78539816;
        float q_a = hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * max(q_width, 0.5));
        q_mn = min(q_mn, q_a); q_mx = max(q_mx, q_a);
    }
    return clamp(q_mx - q_mn, 0.0, 1.0);
}
// Blurred alpha (16-tap disc), radius in px.
float hx_alpha_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv).a;
    float q_s = 0.0; float q_w = 0.0;
    for (int i = 0; i < 16; i++) {
        float q_t = (float(i) + 0.5) / 16.0;
        float q_ang = float(i) * 2.39996323;
        float q_ww = exp(-2.0 * q_t);
        q_s += hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * q_radius * sqrt(q_t)) * q_ww;
        q_w += q_ww;
    }
    return q_s / max(q_w, 1e-5);
}
// Signed q_matte resize: q_amt2>0 dilate (max filter), q_amt2<0 erode (min filter).
// q_shape: 0 round 1 square 2 diamond; q_aspect/rotation q_shape the footprint.
float hx_resize_alpha(vec2 q_uv, float q_amt, float q_shape, float q_aspect,
                      float q_rot, float q_soften) {
    float q_a0 = fx_src(q_uv).a;
    float q_r = abs(q_amt);
    if (q_r < 0.25) return q_a0;
    float q_best = q_amt > 0.0 ? 0.0 : 1.0;
    for (int i = 0; i < 36; i++) {
        float q_ring = float(i / 12 + 1) / 3.0;
        float q_ang = float(i % 12) * 0.52359878 + q_ring * 0.26;
        vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_r * q_ring;
        q_off.x *= q_aspect;
        q_off = fx_rot(q_off, q_rot);
        float q_metric = q_shape < 0.5 ? length(q_off) / max(q_r, 0.001)
                     : q_shape < 1.5 ? max(abs(q_off.x), abs(q_off.y)) / max(q_r, 0.001)
                     : (abs(q_off.x) + abs(q_off.y)) / max(q_r, 0.001);
        float q_wgt = 1.0 - smoothstep(1.0 - max(q_soften, 0.01), 1.0, q_metric);
        float q_a = hx_alpha_at(q_uv, q_off);
        float q_cand = q_amt > 0.0 ? q_a * q_wgt : mix(1.0, q_a, q_wgt);
        q_best = q_amt > 0.0 ? max(q_best, q_cand) : min(q_best, q_cand);
    }
    return q_amt > 0.0 ? max(q_a0, q_best) : min(q_a0, q_best);
}
// Limit despill. q_screen: 0 green 1 blue 2 red. Returns corrected straight q_rgb;
// q_spill q_amount written to q_spillOut.
vec3 hx_despill(vec3 q_rgb, float q_screen, float q_amount, float q_balance,
                float q_limit, out float q_spillOut) {
    vec3 q_c = q_rgb;
    float q_dom = q_screen < 0.5 ? q_c.g : q_screen < 1.5 ? q_c.b : q_c.r;
    float q_o1 = q_screen < 0.5 ? q_c.r : q_screen < 1.5 ? q_c.r : q_c.g;
    float q_o2 = q_screen < 0.5 ? q_c.b : q_screen < 1.5 ? q_c.g : q_c.b;
    float q_lim = q_limit < 0.5 ? min(q_o1, q_o2)
              : q_limit < 1.5 ? (q_o1 + q_o2) * 0.5
              : mix(q_o1, q_o2, clamp(q_balance, 0.0, 1.0));
    float q_spill = max(q_dom - q_lim, 0.0);
    q_spillOut = q_spill;
    float q_nd = q_dom - q_spill * clamp(q_amount, 0.0, 1.0);
    if (q_screen < 0.5) q_c.g = q_nd; else if (q_screen < 1.5) q_c.b = q_nd; else q_c.r = q_nd;
    return max(q_c, vec3(0.0));
}
vec3 hx_sat(vec3 q_rgb, float q_amt2) {
    return mix(vec3(fx_luma(q_rgb)), q_rgb, q_amt2);
}
float hx_hue_dist(float q_h1, float q_h2) {
    float q_d = abs(fract(q_h1) - fract(q_h2));
    return min(q_d, 1.0 - q_d) * 360.0;
}
vec4 hx_view(vec4 q_result, float q_matte, float q_band, vec4 q_orig, float q_view) {
    if (q_view < 0.5) return q_result;
    if (q_view < 1.5) return vec4(vec3(q_matte), 1.0);
    if (q_view < 2.5) return vec4(q_band, q_band * 0.4, 0.0, 1.0) +
                           q_result * (1.0 - q_band * 0.7);
    return vec4(abs(q_result.rgb - q_orig.rgb) * 2.0, 1.0);
}

float hx_chan_of(vec4 premult, float chan) {
    vec4 st = fx_straight(premult);
    return chan < 0.5 ? premult.a
         : chan < 1.5 ? fx_luma(st.rgb)
         : chan < 2.5 ? st.r : chan < 3.5 ? st.g : st.b;
}
vec2 hx_uv_b(vec2 uv) {
    vec2 p = (uv - 0.5) / max(scaleB / 100.0, 0.05);
    p = fx_rot(p, -rotationB);
    return p + offsetB;
}
float hx_matte_b(vec2 uv) {
    vec2 buv = hx_uv_b(uv);
    if (matteLayer_connected)
        return hx_chan_of(textureLod(matteLayer, buv, 0.0), channelB);
    vec4 s = fx_src(buv);
    if (fallbackB < 0.5) return s.a;
    if (fallbackB < 1.5) return fx_luma(fx_straight(s).rgb);
    if (fallbackB < 2.5) return 1.0 - s.a;
    return clamp(buv.y, 0.0, 1.0);
}
float hx_blur_b(vec2 uv, float radiusPx) {
    if (radiusPx < 0.5) return hx_matte_b(uv);
    float sum = 0.0; float w = 0.0;
    for (int i = 0; i < 16; i++) {
        float t = (float(i) + 0.5) / 16.0;
        float ang = float(i) * 0.78539816 * 2.0 + t * 2.4;
        float ww = exp(-2.0 * t);
        sum += hx_matte_b(uv + fx_uv(vec2(cos(ang), sin(ang)) *
                                     radiusPx * sqrt(t))) * ww;
        w += ww;
    }
    return sum / max(w, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float a = orig.a;
    if (blurA > 0.5) a = mix(a, hx_alpha_blur(uv, blurA), 0.8);
    if (abs(shrinkA) > 0.1)
        a = hx_resize_alpha(uv, -shrinkA, 0.0, 1.0, 0.0, 0.35);
    a = hx_clip(a, clipBlackA / 100.0, clipWhiteA / 100.0);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(gammaA, 0.05)) * opacityA / 100.0;
    if (invertA > 0.5) a = 1.0 - a;
    float b = hx_blur_b(uv, blurB);
    if (abs(shrinkB) > 0.1) {
        float mn = b; float mx = b;
        for (int i = 0; i < 12; i++) {
            float ang = float(i) * 0.52359878;
            float nb = hx_matte_b(uv + fx_uv(vec2(cos(ang), sin(ang)) *
                                             abs(shrinkB)));
            mn = min(mn, nb); mx = max(mx, nb);
        }
        b = shrinkB > 0.0 ? mn : mx;
    }
    b = hx_clip(b, clipBlackB / 100.0, clipWhiteB / 100.0);
    b = pow(clamp(b, 0.0, 1.0), 1.0 / max(gammaB, 0.05)) * opacityB / 100.0;
    if (invertB > 0.5) b = 1.0 - b;
    float soft = softness / 100.0;
    float r;
    if (op < 0.5) r = a + b;
    else if (op < 1.5) r = a - b;
    else if (op < 2.5) r = a * b;
    else if (op < 3.5) r = a + b - a * b;
    else if (op < 4.5) r = mix(min(a, b), a * b, soft);
    else if (op < 5.5) r = mix(max(a, b), a + b - a * b, soft);
    else if (op < 6.5) r = abs(a - b);
    else if (op < 7.5) r = b + a * (1.0 - b);
    else if (op < 8.5) r = a + b * (1.0 - a);
    else if (op < 9.5) r = a + b - 2.0 * a * b;
    else r = (a + b) * 0.5;
    r += bias / 100.0 * 0.25;
    if (feather > 0.5) {
        float fb = hx_alpha_blur(uv, feather);
        r = mix(r, fb, 0.45);
    }
    if (edgeBlur > 0.5) r = mix(r, hx_alpha_blur(uv, edgeBlur), 0.6);
    if (noiseClean > 0.1) {
        float avg = hx_alpha_blur(uv, 3.0);
        r = mix(r, clamp(avg * 1.7 - 0.35, 0.0, 1.0), noiseClean / 100.0 * 0.6);
    }
    if (holeFill > 0.1) r = mix(r, max(r, hx_alpha_blur(uv, 6.0)),
                                holeFill / 100.0);
    if (threshold > 0.1)
        r = smoothstep(threshold / 100.0, threshold / 100.0 + 0.08, r);
    r = pow(clamp(r, 0.0, 1.0), 1.0 / max(resultGamma, 0.05)) *
        resultGain / 100.0;
    float band = r * (1.0 - r) * 4.0;
    r = clamp(r + (band - 0.5) * (edgeGain / 100.0 - 1.0) * 0.3, 0.0, 1.0);
    r = clamp(r, alphaFloor / 100.0, alphaCeil / 100.0);
    vec3 rgb = st.rgb;
    if (colorMode > 0.5 && colorMode < 1.5) rgb = vec3(r);
    else if (colorMode > 2.5) {
        vec2 cell = floor(fx_px(uv) / max(checkerSize, 1.0));
        float chk = mod(cell.x + cell.y, 2.0);
        rgb = mix(vec3(0.25 + chk * 0.5), st.rgb, r);
    }
    rgb = mix(rgb, rgb * tintColor.rgb * 2.0, tintAmt / 100.0);
    vec4 outc = premultOut > 0.5 ? vec4(max(rgb, vec3(0.0)) * r, r)
                                 : vec4(max(rgb, vec3(0.0)), r);
    vec4 result = mix(orig, outc, mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(r), 1.0)
                : view < 2.5 ? vec4(vec3(a), 1.0)
                : vec4(vec3(b), 1.0);
    return hx_finish(viewed, uv, orig);
}
