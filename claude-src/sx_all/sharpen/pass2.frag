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

// ---- Sapphire rebuild common helpers (own maths) ----
float sx_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 sx_sat(vec3 q_c, float q_amt) {
    float q_l = sx_lum(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int sx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 sx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
// Anisotropic golden-disc blur of a sampler; radius in layer px, aspect xy.
vec4 sx_blur_aniso(sampler2D q_s, vec2 q_uv, vec2 q_radius_px, int q_taps) {
    if (max(q_radius_px.x, q_radius_px.y) < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_radius_px;
        float q_w = exp(-2.4 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Directional (line) blur of a sampler along unit dir, half-length px.
vec4 sx_blur_dir(sampler2D q_s, vec2 q_uv, vec2 q_dir, float q_len_px, int q_taps) {
    if (q_len_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1)) * 2.0 - 1.0;
        float q_w = exp(-2.0 * q_t * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_dir * q_t * q_len_px), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Sapphire-style threshold extraction: keep amount above threshold (per channel,
// threshold add colour shifts the threshold per channel), soft knee.
vec3 sx_thresh(vec3 q_c, float q_thr, vec3 q_add, float q_soft) {
    vec3 q_t = vec3(q_thr) + q_add;
    vec3 q_k = smoothstep(q_t, q_t + max(q_soft, 0.001), q_c);
    return max(q_c - q_t, vec3(0.0)) * q_k;
}
// Sobel edge magnitude + direction on source luma; q_step in px.
vec3 sx_edge(vec2 q_uv, float q_step_px) {
    vec2 q_e = fx_uv(vec2(q_step_px));
    float q_tl = sx_lum(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = sx_lum(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = sx_lum(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = sx_lum(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = sx_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = sx_lum(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = sx_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = sx_lum(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    vec2 q_g = vec2(q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl,
                    q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr);
    return vec3(length(q_g), q_g);
}
float sx_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_amp * fx_noise(q_p);
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec2(17.3, 9.1);
        q_amp *= 0.5;
    }
    return q_v / max(q_norm, 1e-5);
}
vec4 sx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    q_c *= finBrightness;
    q_c = max((q_c - 0.18) * finContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, finSaturation);
    if (abs(finHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_c);
        q_hsv.x = fract(q_hsv.x + finHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = pow(q_c, vec3(1.0 / max(finGamma, 0.05)));
    q_c *= vec3(1.0 + finTemp * 0.25, 1.0 - finTint * 0.18, 1.0 - finTemp * 0.25);
    q_c = mix(q_c, vec3(sx_lum(q_c) * 0.85 + 0.08), finFade / 100.0);
    if (finGrain > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(finGrainSize, 0.1));
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_g * (finGrain / 100.0) * 0.35;
    }
    if (finVignette > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(1.0, 1.0 - max(finVigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, finVignette / 100.0);
    }
    vec3 q_blended = fx_blend(max(q_orig.rgb, vec3(0.0)), max(q_c, vec3(0.0)), finBlend);
    float q_a = mix(q_orig.a, q_res.a, finOpacity / 100.0);
    vec3 q_rgb = mix(max(q_orig.rgb, vec3(0.0)), q_blended, finOpacity / 100.0);
    return fx_out(vec4(q_rgb, q_a));
}

float p3_mask_chan(vec4 q_c) {
    int q_m = int(floor(maskUse + 0.5));
    if (q_m == 1) return q_c.a;
    if (q_m == 2) return q_c.r;
    if (q_m == 3) return q_c.g;
    if (q_m == 4) return q_c.b;
    return sx_lum(fx_straight(q_c).rgb);
}
float p3_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    float q_v = p3_mask_chan(textureLod(maskLayer, q_uv, 0.0));
    if (maskBlur > 0.5) {
        vec2 q_o = fx_uv(vec2(maskBlur));
        q_v = (q_v
            + p3_mask_chan(textureLod(maskLayer, q_uv + vec2(q_o.x, 0.0), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv - vec2(q_o.x, 0.0), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv + vec2(0.0, q_o.y), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv - vec2(0.0, q_o.y), 0.0))) / 5.0;
    }
    if (maskInvert > 0.5) q_v = 1.0 - q_v;
    return clamp(q_v, 0.0, 1.0) * maskOpacity;
}
vec4 p3_opacity(vec4 q_res, vec4 q_orig) {
    int q_m = int(floor(opacityMode + 0.5));
    if (q_m == 1) q_res.rgb = q_orig.rgb;
    if (q_m == 2) q_res.a = q_orig.a;
    return q_res;
}
float p3_border(vec2 q_uv, float q_soft_px) {
    vec2 q_p = fx_px(q_uv);
    vec2 q_d = min(q_p, aurea.region.zw - q_p);
    return smoothstep(0.0, max(q_soft_px, 1.0), min(q_d.x, q_d.y));
}

vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec3 q_src = pow(max(q_orig.rgb, vec3(0.0)), vec3(gammaSharp));
    float q_small_r = clamp(smallSize * aurea.region.z * 0.55, 1.0, 24.0);
    float q_fast_r = clamp(sharpWidth * 36.0, 0.6, 40.0);
    int q_fast = int(floor(qualityMode + 0.5));
    float q_r1 = (q_fast == 1) ? q_fast_r : max(q_small_r * 0.5, 0.8);
    float q_r2 = (q_fast == 1) ? q_fast_r * 2.4 : max(q_small_r * 1.6, 1.6);
    int q_taps = sx_taps(quality);
    vec3 q_b1 = vec3(0.0); vec3 q_b2 = vec3(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_u = vec2(cos(q_a), sin(q_a)) * sqrt(q_t)
                 * vec2(radiusRelX, radiusRelY);
        float q_w = exp(-2.4 * q_t);
        vec3 q_c1 = fx_straight(textureLod(aurea_source,
            sx_edge_uv(uv + fx_uv(q_u * q_r1), edgeMode), 0.0)).rgb;
        vec3 q_c2 = fx_straight(textureLod(aurea_source,
            sx_edge_uv(uv + fx_uv(q_u * q_r2), edgeMode), 0.0)).rgb;
        q_b1 += pow(max(q_c1, vec3(0.0)), vec3(gammaSharp)) * q_w;
        q_b2 += pow(max(q_c2, vec3(0.0)), vec3(gammaSharp)) * q_w;
        q_wsum += q_w;
    }
    q_b1 /= max(q_wsum, 1e-5);
    q_b2 /= max(q_wsum, 1e-5);
    vec3 q_big = pow(max(fx_straight(textureLod(fxa, uv, 0.0)).rgb, vec3(0.0)),
                     vec3(gammaSharp));
    vec3 q_tiny = q_src - q_b1;
    vec3 q_small = q_b1 - q_b2;
    vec3 q_medium = q_b2 - q_big;
    vec3 q_large = q_src - q_big;
    vec3 q_detail;
    if (q_fast == 1) {
        q_detail = q_tiny * 1.4 + q_small * 0.5;
    } else {
        q_detail = q_tiny * scaleTiny + q_small * scaleSmall
                 + q_medium * scaleMedium + q_large * (scaleLarge * 0.35 + clarity)
                 + q_medium * microContrast + q_tiny * textureAmt;
    }
    float q_edge = sx_edge(uv, max(q_r1, 1.0)).x;
    float q_protect = 1.0 - edgeProtect * smoothstep(edgeThr, edgeThr * 2.2 + 0.02, q_edge);
    float q_noise_gate = smoothstep(noiseThr * 0.4, noiseThr + 0.01,
                                    sx_lum(abs(q_tiny)) + q_edge * 0.25);
    float q_gain = sharpAmp * clamp(q_protect, 0.0, 1.0) * q_noise_gate;
    if (skinProtect > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_orig.rgb, vec3(0.0)));
        float q_skin = smoothstep(0.16, 0.05, abs(q_hsv.x - 0.07))
                     * smoothstep(0.08, 0.25, q_hsv.y) * smoothstep(0.95, 0.55, q_hsv.y);
        q_gain *= 1.0 - skinProtect * q_skin * 0.85;
    }
    float q_dl = sx_lum(q_detail);
    vec3 q_dchroma = q_detail - vec3(q_dl);
    vec3 q_add = (vec3(q_dl) * sharpLuma + q_dchroma * sharpChroma)
               * vec3(sharpRed, sharpGreen, sharpBlue) * q_gain;
    if (lumaOnly > 0.5) q_add = vec3(q_dl) * sharpLuma * q_gain;
    float q_lim = mix(10.0, 0.16, haloLimit);
    q_add = clamp(q_add, vec3(-q_lim), vec3(q_lim));
    vec3 q_res_rgb = pow(max(q_src + q_add, vec3(0.0)),
                         vec3(1.0 / max(gammaSharp, 0.05)));
    if (chromaSmooth > 0.01) {
        vec3 q_blur_rgb = pow(max(q_b2, vec3(0.0)), vec3(1.0 / max(gammaSharp, 0.05)));
        float q_l = sx_lum(q_res_rgb);
        q_res_rgb = mix(q_res_rgb, vec3(q_l) + (q_blur_rgb - vec3(sx_lum(q_blur_rgb))),
                        chromaSmooth);
    }
    if (satGuard > 0.01) q_res_rgb = sx_sat(q_res_rgb, 1.0 - satGuard * 0.35);
    q_res_rgb = q_res_rgb * brightness + offsetDarks;
    if (ditherAmt > 0.01) {
        q_res_rgb += (fx_hash(fx_px(uv) + seed * 3.1) - 0.5) * ditherAmt / 100.0 * 0.06;
    }
    vec4 q_res = vec4(q_res_rgb, q_orig.a);
    if (softBorders > 0.5) q_res = mix(q_orig, q_res, p3_border(uv, 6.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(0.18) + q_detail * 2.0, 1.0);
    if (q_v == 2) q_res = vec4(vec3(clamp(q_edge * 2.0, 0.0, 1.0)), 1.0);
    if (q_v == 3) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}

// finishing section applied by sx_finish: finBrightness finContrast finSaturation finHue finGamma finTemp finTint finFade finGrain finGrainSize finVignette finVigSoft finBlend finOpacity
