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

float sc_alpha_at(vec2 q_uv) { return fx_src(q_uv).a; }
vec2 sc_alpha_grad(vec2 q_uv, float q_eps_px) {
    vec2 q_e = fx_uv(vec2(q_eps_px));
    float q_x = sc_alpha_at(q_uv + vec2(q_e.x, 0.0)) - sc_alpha_at(q_uv - vec2(q_e.x, 0.0));
    float q_y = sc_alpha_at(q_uv + vec2(0.0, q_e.y)) - sc_alpha_at(q_uv - vec2(0.0, q_e.y));
    return vec2(q_x, q_y);
}

float dr_contour(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return sqrt(q_t);
    if (q_m == 3) return sin(q_t * 3.14159265);
    if (q_m == 4) return 1.0 - abs(q_t * 2.0 - 1.0);
    if (q_m == 5) return q_t * q_t * (3.0 - 2.0 * q_t);
    return q_t;
}
vec3 dr_mix(vec3 q_base, vec3 q_col, float q_amt, float q_mode) {
    return mix(q_base, fx_blend(q_base, q_col, q_mode),
               clamp(q_amt, 0.0, 1.0));
}
vec4 sc_core_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_f = textureLod(fxa, uv, 0.0);
    float q_a = q_orig.a;
    vec4 q_canvas = vec4(0.0);
    // Drop shadow (offset large-blur alpha, spread tightens the falloff).
    if (dropShadowOn > 0.5) {
        float q_ang = useGlobalLight > 0.5 ? globalLightAngle
                                           : dropShadowAngle;
        vec2 q_off = fx_uv(fx_dir(q_ang) * dropShadowDistance);
        float q_sh = textureLod(fxa, uv - q_off, 0.0).b;
        q_sh = pow(clamp(q_sh, 0.0, 1.0), mix(1.0, 0.35, dropShadowSpread * 0.01));
        q_sh = dr_contour(q_sh, dropShadowContour);
        if (dropShadowNoise > 0.01) {
            q_sh *= mix(1.0, fx_hash(floor(fx_px(uv) / 2.0)
                                     + float(seed) * 0.71) * 1.7,
                        dropShadowNoise * 0.01);
        }
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(dropShadowColor.rgb,
                        clamp(q_sh, 0.0, 1.0) * dropShadowOpacity * 0.01
                        * (1.0 - q_a * 0.85))),
            fx_out(q_canvas), dropShadowBlend));
    }
    // Outer glow.
    if (outerGlowOn > 0.5) {
        float q_glow = clamp(q_f.b * 1.25 - q_a, 0.0, 1.0);
        float q_precise = outerGlowTechnique > 0.5 ? 0.55 : 1.0;
        q_glow = pow(q_glow, mix(1.4, 0.45, outerGlowSpread * 0.01)
                             * q_precise);
        q_glow = pow(q_glow, clamp(50.0 / max(outerGlowRange, 1.0),
                                   0.3, 3.0));
        if (outerGlowJitter > 0.01) {
            q_glow *= mix(1.0, fx_noise(fx_px(uv) * 0.06
                                        + float(seed) * 0.37) * 1.8,
                          outerGlowJitter * 0.01);
        }
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(outerGlowColor.rgb,
                        clamp(q_glow, 0.0, 1.0) * outerGlowOpacity * 0.01)),
            fx_out(q_canvas), outerGlowBlend));
    }
    vec3 q_stroke_col = strokeColor.rgb;
    if (strokeFillType > 0.5 && strokeFillType < 1.5) {
        vec2 q_luv2 = aurea_layer_uv(uv) - 0.5;
        q_stroke_col = strokeGradient(clamp(
            dot(q_luv2, fx_dir(gradientOverlayAngle)) + 0.5, 0.0, 1.0)).rgb;
    } else if (strokeFillType > 1.5) {
        vec2 q_pp = fx_px(uv) / max(patternScale, 1.0);
        float q_pat2 = step(0.5, fract(q_pp.x + q_pp.y));
        q_stroke_col = mix(patternColor.rgb, strokeColor.rgb, q_pat2);
    }
    // Stroke outside / center (inside handled on the fill below).
    float q_stroke_out = 0.0;
    if (strokeOn > 0.5 && strokePosition < 0.5) {
        q_stroke_out = clamp(smoothstep(0.08, 0.5, q_f.g) - q_a, 0.0, 1.0);
    } else if (strokeOn > 0.5 && strokePosition > 1.5) {
        q_stroke_out = clamp(smoothstep(0.25, 0.55, q_f.g) - q_a, 0.0, 1.0);
    }
    if (q_stroke_out > 0.001) {
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(q_stroke_col, q_stroke_out * strokeOpacity * 0.01)),
            fx_out(q_canvas), 0.0));
    }
    // ---- fill with overlays ----
    vec3 q_fill = q_orig.rgb;
    if (colorOverlayOn > 0.5) {
        q_fill = dr_mix(q_fill, colorOverlayColor.rgb,
                        colorOverlayOpacity * 0.01, colorOverlayBlend);
    }
    if (gradientOverlayOn > 0.5) {
        vec2 q_luv = aurea_layer_uv(uv) - 0.5;
        float q_sc = max(gradientOverlayScale * 0.01, 0.05);
        int q_gs2 = int(floor(gradientStyle + 0.5));
        float q_t;
        if (q_gs2 == 1) q_t = length(q_luv) * 2.0 / q_sc;
        else if (q_gs2 == 2)
            q_t = fract(atan(q_luv.y, q_luv.x) / 6.2831853
                        + gradientOverlayAngle / 6.2831853);
        else if (q_gs2 == 3)
            q_t = abs(dot(q_luv, fx_dir(gradientOverlayAngle))) * 2.0 / q_sc;
        else if (q_gs2 == 4)
            q_t = (abs(q_luv.x) + abs(q_luv.y)) / q_sc;
        else q_t = dot(q_luv, fx_dir(gradientOverlayAngle)) / q_sc + 0.5;
        if (gradientReverse > 0.5) q_t = 1.0 - q_t;
        if (gradientDither > 0.01)
            q_t += (fx_hash(fx_px(uv) + float(seed)) - 0.5)
                 * gradientDither * 0.0012;
        q_fill = dr_mix(q_fill,
                        gradientOverlayColors(clamp(q_t, 0.0, 1.0)).rgb,
                        gradientOverlayOpacity * 0.01, gradientBlend);
    }
    if (patternOverlayOn > 0.5) {
        vec2 q_p = fx_rot(fx_px(uv), -patternAngle) / max(patternScale, 1.0);
        int q_pt = int(floor(patternType + 0.5));
        float q_pat;
        if (q_pt == 0) q_pat = smoothstep(0.32, 0.26, length(fract(q_p) - 0.5));
        else if (q_pt == 1) q_pat = step(0.5, fract(q_p.x));
        else if (q_pt == 2) q_pat = step(0.5, fract(q_p.x + q_p.y));
        else if (q_pt == 3) q_pat = mod(floor(q_p.x) + floor(q_p.y), 2.0);
        else if (q_pt == 4) {
            vec2 q_g = min(fract(q_p), 1.0 - fract(q_p));
            q_pat = 1.0 - smoothstep(0.03, 0.09, min(q_g.x, q_g.y));
        } else q_pat = fx_noise(q_p * 2.0 + float(seed) * 0.23);
        q_fill = dr_mix(q_fill, patternColor.rgb,
                        clamp(q_pat, 0.0, 1.0) * patternOpacity * 0.01,
                        patternBlend);
    }
    // Satin: two offset blurred-alpha fields multiplied (classic recipe).
    if (satinOn > 0.5) {
        vec2 q_off = fx_uv(fx_dir(satinAngle) * satinDistance);
        float q_s1 = textureLod(fxa, uv - q_off, 0.0).r;
        float q_s2 = textureLod(fxa, uv + q_off, 0.0).r;
        float q_sat = clamp((1.0 - q_s1) * (1.0 - q_s2) * 2.6, 0.0, 1.0);
        if (satinInvert > 0.5) q_sat = 1.0 - q_sat;
        q_sat *= smoothstep(0.0, max(satinSize, 1.0) * 0.02, q_f.r);
        q_sat = dr_contour(q_sat, satinContour);
        q_fill = dr_mix(q_fill, satinColor.rgb,
                        q_sat * satinOpacity * 0.01, satinBlend);
    }
    // Inner shadow / inner glow: inverted blurred alpha inside the shape.
    if (innerShadowOn > 0.5) {
        float q_ang2 = useGlobalLight > 0.5 ? globalLightAngle
                                            : innerShadowAngle;
        vec2 q_off = fx_uv(fx_dir(q_ang2) * innerShadowDistance);
        float q_in = clamp(1.0 - textureLod(fxa, uv - q_off, 0.0).r * 1.15,
                           0.0, 1.0);
        q_in = pow(q_in, clamp(14.0 / max(innerShadowSize, 1.0), 0.35, 3.0)
                         * mix(1.0, 0.35, innerShadowChoke * 0.01));
        q_fill = dr_mix(q_fill, innerShadowColor.rgb,
                        q_in * innerShadowOpacity * 0.01, innerShadowBlend);
    }
    if (innerGlowOn > 0.5) {
        float q_in = innerGlowSource > 0.5
            ? clamp(q_f.r * 1.2 - 0.15, 0.0, 1.0)
            : clamp(1.0 - q_f.r * 1.2, 0.0, 1.0);
        q_in = pow(q_in, clamp(16.0 / max(innerGlowSize, 1.0), 0.35, 3.0)
                         * mix(1.0, 0.35, innerGlowChoke * 0.01));
        q_fill = dr_mix(q_fill, innerGlowColor.rgb,
                        q_in * innerGlowOpacity * 0.01, innerGlowBlend);
    }
    // Bevel & emboss: normal from height (blurred alpha) gradient.
    if (bevelOn > 0.5) {
        vec2 q_e = fx_uv(vec2(max(bevelSoften, 1.0)));
        float q_hx = textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).r
                   - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).r;
        float q_hy = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).r
                   - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).r;
        float q_depth = bevelDepth * 0.01;
        int q_bt = int(floor(bevelTechnique + 0.5));
        if (q_bt == 1) q_depth *= 1.9;
        else if (q_bt == 2) q_depth *= 0.65;
        vec3 q_n = normalize(vec3(-q_hx * q_depth * 6.0,
                                  q_hy * q_depth * 6.0, 1.0));
        float q_alt = radians(clamp(bevelAltitude, 1.0, 89.0));
        float q_bang = useGlobalLight > 0.5 ? globalLightAngle : bevelAngle;
        vec3 q_light = normalize(vec3(fx_dir(q_bang) * cos(q_alt),
                                      sin(q_alt)));
        float q_diff = dot(q_n, q_light);
        float q_hi = clamp(q_diff - sin(q_alt), 0.0, 1.0) * 2.2;
        float q_lo = clamp(sin(q_alt) - q_diff, 0.0, 1.0) * 2.2;
        int q_bs = int(floor(bevelStyle + 0.5));
        if (q_bs == 3 || bevelDirection > 0.5) {
            float q_tmp = q_hi; q_hi = q_lo; q_lo = q_tmp;
        }
        q_hi = dr_contour(clamp(q_hi, 0.0, 1.0), bevelGlossContour);
        q_lo = dr_contour(clamp(q_lo, 0.0, 1.0), bevelGlossContour);
        q_fill = dr_mix(q_fill, bevelHighlight.rgb,
                        q_hi * bevelHighlightOpacity * 0.01,
                        bevelHighlightBlend);
        q_fill = dr_mix(q_fill, bevelShadow.rgb,
                        q_lo * bevelShadowOpacity * 0.01, bevelShadowBlend);
        if (q_bs == 1 || q_bs == 2) {
            // Outer bevel/emboss also shades just outside the silhouette.
            float q_out_band = clamp(q_f.r * 1.6 - q_a, 0.0, 1.0);
            q_canvas = fx_straight(fx_composite(
                fx_out(vec4(bevelHighlight.rgb,
                            q_out_band * q_hi * bevelHighlightOpacity * 0.006)),
                fx_out(q_canvas), 0.0));
        }
    }
    // Stroke inside.
    if (strokeOn > 0.5 && ((strokePosition > 0.5 && strokePosition < 1.5)
                           || strokeOverprint > 0.5)) {
        float q_in = clamp(1.0 - smoothstep(0.35, 0.75, q_f.g), 0.0, 1.0) * q_a;
        if (strokeOverprint > 0.5) q_in = max(q_in, q_a * 0.35);
        q_fill = mix(q_fill, q_stroke_col, q_in * strokeOpacity * 0.01);
    }
    vec4 q_layer = vec4(max(q_fill, vec3(0.0)), q_a * fillOpacity * 0.01);
    vec4 q_result = fx_straight(fx_composite(fx_out(q_layer), fx_out(q_canvas), 0.0));
    q_result.rgb = dr_mix(q_orig.rgb, q_result.rgb,
                          clamp(q_result.a, 0.0, 1.0), layerBlendMode);
    q_result.a *= layerOpacity * 0.01;
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return fx_out(q_result);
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

vec4 aurea_main(vec2 uv) { return v3_post(sc_core_main(uv), uv); }
