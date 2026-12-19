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

vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    vec4 prem = fx_src(uv);
    // Multi-scale edge fields on premultiplied colour, so the alpha
    // silhouette counts as an edge too: a tight field for the tube core,
    // a wide field for its halo. A flat solid still gets a full neon
    // outline; interior detail edges light up the same way.
    float tubePx = 1.5 + s2 * 3.0;                    // Tube Depth -> width
    vec4 blurTube = fx_blur_src(uv, tubePx, 16);
    vec4 blurHalo = fx_blur_src(uv, max(radius, 4.0), 20);
    float tubeField = length(prem.rgb - blurTube.rgb)
                    + abs(prem.a - blurTube.a) * 0.8;
    float haloField = length(prem.rgb - blurHalo.rgb)
                    + abs(prem.a - blurHalo.a) * 0.8;
    float core = smoothstep(threshold, threshold + softness * 0.5,
                            tubeField * s1 * 0.9);
    core = pow(core, 0.5 + clamp(s8, 1.0, 128.0) / 64.0);  // Tube Sharpness
    float halo = smoothstep(threshold * 0.5, threshold * 0.5 + softness,
                            haloField * s1 * 0.38);
    halo = pow(halo, 1.6);
    // Gradient direction for light shading across the tube wall.
    vec2 go = fx_uv(vec2(max(tubePx, 1.0)));
    vec2 grad = vec2(
        sx_lum(fx_src(uv + vec2(go.x, 0.0)).rgb)
            - sx_lum(fx_src(uv - vec2(go.x, 0.0)).rgb),
        sx_lum(fx_src(uv + vec2(0.0, go.y)).rgb)
            - sx_lum(fx_src(uv - vec2(0.0, go.y)).rgb));
    vec3 nrm = normalize(vec3(-grad.x * s1, -grad.y * s1, s2 + 0.35));
    vec3 ldir = normalize(vec3(fx_dir(angleCtrl + s7), s3));
    float dif = clamp(dot(nrm, ldir) * 0.5 + 0.5, 0.0, 1.0);
    // Flicker: mains hum peaking on whole seconds plus seeded dropouts
    // that never take the tube below ~60% brightness.
    float seg = floor(t * 9.0 + seed);
    float drop = 0.72 + 0.28 * fx_hash(vec2(seg, seed * 3.7));
    float flick = (0.86 + 0.14 * cos(t * 12.566371)) * drop;
    // Neon colour sweeps Color B -> Color A across the frame; Neon
    // Colorize blends it against the source's own colour.
    float gpos = 0.5 + 0.5 * sin((pc.x * 1.6 + pc.y * 0.9) * 3.14159265
                                  * scaleAmt + s10 * 2.0 + t * 0.15);
    vec3 neonCol = mix(colorB.rgb, colorA.rgb, gpos);
    neonCol = mix(src.rgb * 1.3 + vec3(0.02), neonCol, clamp(s6, 0.0, 1.0));
    // Dark ambient interior so the tubes read as the light source.
    vec3 c = src.rgb * (s4 + s5 * 0.16 * dif);
    c += colorB.rgb * 0.035 * src.a * (0.5 + 0.5 * dif);
    c += neonCol * halo * glowAmt * 0.85 * flick * (0.55 + 0.45 * dif);
    vec3 coreCol = mix(neonCol * 1.7, vec3(1.25),
                       clamp(s9 * 0.32, 0.0, 0.8));   // Tube Highlight
    c += coreCol * core * (0.55 + edgeAmt * 0.75) * flick
         * (0.7 + 0.5 * dif);
    c = sx_hsvAdj(max(c, vec3(0.0)), s10, 1.15);
    c += (fx_noise(fx_px(uv) * 0.35 + seed + floor(t * 12.0) * 7.3) - 0.5)
         * noiseAmt * 0.10;
    // Halo and core spill outside the layer silhouette into the margin.
    float a = clamp(max(src.a,
                        max(core, halo * 0.75) * clamp(amount, 0.0, 1.0)),
                    0.0, 1.0);
    vec4 q = vec4(max(c, vec3(0.0)), a);
    if (invertAmt > 0.5) q.rgb = mix(q.rgb, vec3(1.0) - clamp(q.rgb, 0.0, 1.0), 0.85);
    if (modeSel > 2.5) q.rgb = mix(q.rgb, vec3(sx_lum(q.rgb)), 0.7);
    else if (modeSel > 1.5) q.rgb = mix(q.rgb, q.rgb.bgr, 0.55);
    else if (modeSel > 0.5) q.rgb = sx_hsvAdj(q.rgb, angleCtrl * 0.35, 1.0 + edgeAmt * 0.25);
    q.rgb = mix(src.rgb, q.rgb, clamp(amount, 0.0, 1.0));
    q.a = clamp(mix(src.a, q.a, clamp(amount, 0.0, 1.0)) * alphaAmt, 0.0, 1.0);
    return fx_out(q);
}

vec4 sx_extra(vec4 q_in, vec2 q_uv) {
    vec4 q = fx_straight(q_in);
    vec4 q_src = sx_srcS(q_uv);
    
    q.rgb *= exp2(xExposure);
    q.rgb = (q.rgb - 0.18) * (xContrast * 0.01) + 0.18;
    q.rgb = sx_hsvAdj(max(q.rgb, vec3(0.0)), xHue * 0.0174533, xSat * 0.01);
    if (xSoft > 0.1 || xGlow > 0.1) {
        vec4 q_bl = fx_straight(fx_blur_src(q_uv, 18.0, 16));
        q.rgb = mix(q.rgb, q_bl.rgb, clamp(xSoft * 0.01, 0.0, 1.0) * 0.7);
        q.a = clamp(mix(q.a, q_bl.a, clamp(xSoft * 0.01, 0.0, 1.0) * 0.5),
                    0.0, 1.0);
        float q_k = smoothstep(0.35, 1.0, sx_lum(q_bl.rgb));
        q.rgb += q_bl.rgb * q_k * xGlow * 0.01;
        q.a = clamp(max(q.a, q_bl.a * q_k * clamp(xGlow * 0.01, 0.0, 1.0)),
                    0.0, 1.0);
    }
    if (abs(xChroma) > 0.05) {
        vec2 q_off = fx_uv(vec2(xChroma, 0.0));
        q.r = mix(q.r, sx_srcS(q_uv + q_off).r,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
        q.b = mix(q.b, sx_srcS(q_uv - q_off).b,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
    }
    vec3 q_tint = max(xTint.rgb, vec3(0.0));
    q.rgb *= mix(vec3(1.0), q_tint / max(sx_lum(q_tint), 0.001), 0.3);
    if (xVig > 0.1) {
        float q_d = length((q_uv - xPos)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        q.rgb *= mix(1.0, smoothstep(1.0, 0.3, q_d * 1.3), xVig * 0.01);
    }
    if (xScan > 0.1) {
        float q_s = 0.5 + 0.5 * sin(q_uv.y * aurea.region.w * 3.14159265);
        q.rgb *= 1.0 - xScan * 0.01 * q_s * 0.6;
    }
    if (xGrid > 0.5) {
        vec2 q_g = abs(fract(q_uv * xGrid) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        q.rgb *= 1.0 - q_line * 0.35;
        q.a = clamp(max(q.a, q_line * 0.35), 0.0, 1.0);
    }
    if (xGrain > 0.1) {
        float q_n = fx_hash(floor(fx_px(q_uv)) + seed * 13.7
                            + floor(aurea.time.y) * 0.71) - 0.5;
        q.rgb = max(q.rgb + q_n * xGrain * 0.005, vec3(0.0));
    }
    q.rgb = mix(q_src.rgb, max(q.rgb, vec3(0.0)),
                clamp(xMix * 0.01, 0.0, 1.0));
    q.a = clamp(mix(q_src.a, q.a, clamp(xMix * 0.01, 0.0, 1.0)), 0.0, 1.0);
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

vec4 aurea_main(vec2 uv) { return sx_detail(sx_extra(sx_core(uv), uv), uv); }
