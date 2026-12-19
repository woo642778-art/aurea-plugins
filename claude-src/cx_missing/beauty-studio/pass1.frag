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


float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}









float b3_skin(vec3 lin, float sens) {
    // YCbCr skin locus: rotated ellipse along the Cb/Cr line skin tones
    // follow across depth (own fit, sRGB space). No face detection.
    vec3 s = fx_srgb(clamp(lin, 0.0, 1.0));
    float y = dot(s, vec3(0.299, 0.587, 0.114));
    vec2 cbcr = vec2((s.b - y) * 0.564, (s.r - y) * 0.713);
    vec2 d = cbcr - vec2(-0.075, 0.095);
    vec2 q = vec2(dot(d, vec2(-0.6, 0.8)), dot(d, vec2(-0.8, -0.6)))
             / (vec2(0.082, 0.034) * sens);
    float m = exp(-dot(q, q) * 1.25);
    float sat = max(s.r, max(s.g, s.b)) - min(s.r, min(s.g, s.b));
    m *= smoothstep(0.025, 0.09, sat) * (1.0 - smoothstep(0.58, 0.82, sat));
    m *= smoothstep(0.035, 0.15, y) * (1.0 - smoothstep(0.93, 1.02, y));
    // Lip / eye guard: saturated red-pink and neutral dark/bright are
    // not skin even when their chroma lands near the ellipse.
    float lip = smoothstep(0.14, 0.22, cbcr.y) * smoothstep(0.30, 0.55, sat);
    float neutral = (1.0 - smoothstep(0.05, 0.13, sat))
                  * (smoothstep(0.75, 0.95, y) + (1.0 - smoothstep(0.05, 0.18, y)));
    m *= 1.0 - clamp(lip * 0.9 + neutral * 0.8, 0.0, 1.0);
    return clamp(m, 0.0, 1.0);
}

// V3 core: YCbCr skin matte + 5-band frequency separation (own maths).
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    // Skin isolation matte: YCbCr ellipse with lip/eye guard.
    float skin = b3_skin(src.rgb, 1.0);
    float e = sx_edge(uv, 2.0);
    skin *= 1.0 - smoothstep(threshold, threshold + softness, e * 3.0) * s2;
    // Gentle face prior around Center: skin far from the portrait
    // centre is retouched less (no face detection claimed).
    skin *= 0.68 + 0.32 * exp(-dot(pc, pc) * 1.1);
    float master = clamp(masterAmount / 100.0, 0.0, 2.0) * clamp(s3, 0.0, 1.0);
    float ds = max(detailScale / 100.0, 0.05) * s1;
    float levels = detailsLevel + 1.0;
    float wts[5];
    wts[0] = smoothSmallest; wts[1] = smoothSmall; wts[2] = smoothMedium;
    wts[3] = smoothLarge; wts[4] = smoothLargest;
    // Frequency separation: 5 blur bands, each attenuated by its own
    // Smooth control inside the skin matte. The finest band (pores)
    // is kept most; mid bands (blemishes, blotch) go first. Outside
    // skin every band is kept, so hair/eyes/background stay sharp.
    vec3 bl[5];
    for (int i = 0; i < 5; ++i) {
        float r = radius * 0.08 * ds * pow(2.0, float(i)) + 1.0;
        // Edge-aware (bilateral) bands at the fine scales so the
        // low band does not bleed hair/background into skin at the
        // hairline; plain disc blur is fine at the widest scales.
        vec3 acc = vec3(0.0); float wsum = 0.0;
        for (int j = 0; j < 12; ++j) {
            float tt = (float(j) + 0.5) / 12.0;
            float ang = float(j) * 2.39996323;
            vec3 sc = fx_straight(fx_src(uv + fx_uv(
                vec2(cos(ang), sin(ang)) * r * sqrt(tt)))).rgb;
            float w = exp(-2.0 * tt);
            if (i < 3) {
                vec3 dd = sc - src.rgb;
                w *= exp(-dot(dd, dd) / 0.018);
            }
            acc += sc * w; wsum += w;
        }
        bl[i] = acc / max(wsum, 1e-5);
    }
    vec3 c = bl[4];
    vec3 prev = src.rgb;
    for (int i = 0; i < 5; ++i) {
        vec3 band = (i == 4) ? (bl[3] - bl[4]) : (prev - bl[i]);
        if (i < 4) prev = bl[i];
        float amt = (float(i) < levels) ? clamp(wts[i] / 100.0, 0.0, 1.0)
                                        : 0.0;
        float bandK = (i == 0) ? 0.38 : 0.88;
        float keep = 1.0 - amt * master * skin * bandK;
        // Pore guardrail on the finest band: large deviations are
        // blemish edges, not pores — attenuate those more.
        if (i == 0)
            keep *= 1.0 - 0.4 * smoothstep(0.08, 0.25, length(band))
                          * skin;
        c += band * clamp(keep, 0.06, 1.0);
    }
    // Chroma evening inside skin (luma texture untouched).
    float cL = sx_lum(c);
    c = vec3(cL) + mix(c - vec3(cL), bl[4] - vec3(sx_lum(bl[4])),
                       skin * master * 0.45);
    // Preserve contrast: restore local LUMA contrast only, so it
    // does not re-inject the colour blemishes just removed.
    vec3 wide = bl[4];
    float pcAmt = preserveContrast / 100.0;
    c += vec3(sx_lum(src.rgb - wide)) * pcAmt * skin * 0.38;
    c += vec3(sx_lum(src.rgb - wide)) * s4 * 0.3;
    // Colour correction group (optionally confined to skin mask).
    if (colorCorrectionOn > 0.5) {
        vec3 cc = c * (1.0 + ccBrightness / 100.0);
        cc = (cc - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
        cc = sx_hsvAdj(max(cc, vec3(0.0)), 0.0, 1.0 + ccSaturation / 100.0);
        c = mix(c, cc, useMask > 0.5 ? skin : 1.0);
    }
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s7), s8) * s5 + s6 * 0.03;
    c = mix(c, colorA.rgb * sx_lum(c), clamp(s9, 0.0, 1.0)
            * smoothstep(0.7, 1.0, lum) * 0.6);
    c += colorB.rgb * glowAmt * s10 * 0.03;
    vec4 q = vec4(max(c, vec3(0.0)), src.a);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));

    q.rgb += mix(colorB.rgb, colorA.rgb, lum) * glowAmt * softness * 0.04;
    q.rgb += (fx_noise(fx_px(uv) * 0.08 * scaleAmt + seed + t * 0.7) - 0.5)
           * noiseAmt * 0.05;
    if (invertAmt > 0.5) q.rgb = mix(q.rgb, vec3(1.0) - clamp(q.rgb, 0.0, 1.0), 0.85);
    if (modeSel > 2.5) q.rgb = mix(q.rgb, vec3(sx_lum(q.rgb)), 0.7);
    else if (modeSel > 1.5) q.rgb = mix(q.rgb, q.rgb.bgr, 0.55);
    else if (modeSel > 0.5) q.rgb = sx_hsvAdj(q.rgb, angleCtrl * 0.35,
                                               1.0 + edgeAmt * 0.25);
    float radFall = 1.0 - smoothstep(0.55, 1.15, length(pc)) * 0.25;
    q.rgb = mix(src.rgb, q.rgb * radFall, clamp(amount, 0.0, 1.0));
    q.a = clamp(mix(src.a, q.a, clamp(amount, 0.0, 1.0)) * alphaAmt, 0.0, 1.0);
    return fx_out(q);
}

vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}

vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls; return sx_detail(sx_core(uv), uv); }
