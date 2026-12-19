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
float sx_asp() { return aurea.region.z / max(aurea.region.w, 1.0); }
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y));
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
// Threshold-BEFORE-blur multi-scale glow: each tap is soft-thresholded
// first, then accumulated over 3 rings (0.35x / 1x / 2.6x width) with
// falloff-shaped weights. Returns straight-alpha glow colour (premul-ish
// taps keep alpha edges clean).
vec3 sx_glowMS(vec2 q_uv, float q_widthPx, float q_thr, float q_soft,
               float q_falloff, vec3 q_add, vec2 q_aniso) {
    vec3 q_sum = vec3(0.0); float q_ws = 0.0;
    float q_radii[3]; q_radii[0] = 0.35; q_radii[1] = 1.0; q_radii[2] = 2.6;
    float q_rw[3]; q_rw[0] = 1.0; q_rw[1] = 0.62; q_rw[2] = 0.34;
    for (int q_r = 0; q_r < 3; ++q_r) {
        float q_rad = max(q_widthPx, 0.5) * q_radii[q_r];
        float q_w = pow(q_rw[q_r], max(q_falloff, 0.05));
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_a = (float(q_i) + float(q_r) * 0.37) * 0.5235988;
            vec2 q_off = vec2(cos(q_a) * q_aniso.x, sin(q_a) * q_aniso.y) * q_rad;
            vec4 q_s = fx_src(q_uv + fx_uv(q_off));
            float q_k = sx_thresh(sx_lum(q_s.rgb + q_add * q_s.a), q_thr, q_soft);
            q_sum += q_s.rgb * q_k * q_w; q_ws += q_w;
        }
    }
    vec4 q_c0 = fx_src(q_uv);
    float q_k0 = sx_thresh(sx_lum(q_c0.rgb + q_add * q_c0.a), q_thr, q_soft);
    q_sum += q_c0.rgb * q_k0 * 1.4; q_ws += 1.4;
    return q_sum / max(q_ws, 1e-5);
}
vec3 sx_rainbow(float q_t) {
    return 0.5 + 0.5 * cos(6.2831853 * (q_t + vec3(0.0, 0.33, 0.67)));
}
float sx_segDist(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    q_t = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_t);
}

vec4 sx_core(vec2 uv) {
    vec4 q_src = sx_srcS(uv);
    float q_asp = sx_asp();
    vec2 q_p = (uv - shift) * vec2(q_asp, 1.0);
    q_p = fx_rot(q_p, rotate);
    vec2 q_cell = vec2(max(cellWidth, 0.005) * q_asp, max(cellHeight, 0.005));
    vec2 q_local; vec2 q_id; float q_shapeD;
    if (2 == 1) {
        // pointy-top hex tiling in cell units
        vec2 q_h = q_p / q_cell;
        vec2 q_r = vec2(1.0, 1.7320508);
        vec2 q_hh = q_r * 0.5;
        vec2 q_a = mod(q_h, q_r) - q_hh;
        vec2 q_b = mod(q_h - q_hh, q_r) - q_hh;
        vec2 q_gv = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        q_id = floor(q_h - q_gv);
        q_local = q_gv * 2.0;
        vec2 q_ab = abs(q_local);
        q_shapeD = max(q_ab.x * 0.8660254 + q_ab.y * 0.5, q_ab.y);
    } else {
        vec2 q_g = q_p / q_cell;
        q_g.x += mod(floor(q_g.y), 2.0) * rowOffset;
        q_id = floor(q_g);
        q_local = fract(q_g) * 2.0 - 1.0;
        if (2 == 0) q_shapeD = length(q_local * vec2(cellWidth / max(cellHeight, 0.005), 1.0));
        else q_shapeD = max(abs(q_local.x), abs(q_local.y));
    }
    float q_jit = fx_hash(q_id + float(seed) * 17.0) - 0.5;
    vec2 q_lp = q_local + q_jit * seedJitter * 0.35;
    float q_r2 = dot(q_lp, q_lp);
    // spherical lens bulge inside the facet
    vec2 q_lens = q_lp * (1.0 + lensAmt * (q_r2 - 0.35));
    vec2 q_suv;
    if (sampleMode < 0.5) {
        q_suv = vec2(0.5) + q_lens * 0.5 / max(facetZoom, 0.05);
    } else {
        vec2 q_centerUv = shift + fx_rot((q_id + 0.5) * q_cell, -rotate) / vec2(q_asp, 1.0);
        vec2 q_localUv = q_lens * q_cell * 0.5 / max(facetZoom, 0.05) / vec2(q_asp, 1.0);
        q_suv = q_centerUv + (sampleMode > 1.5 ? abs(q_localUv) : q_localUv);
    }
    vec2 q_chr = q_lp * chroma * 0.006;
    vec3 q_facet;
    q_facet.r = sx_srcS(q_suv + q_chr).r;
    q_facet.g = sx_srcS(q_suv).g;
    q_facet.b = sx_srcS(q_suv - q_chr).b;
    q_facet = sx_hsvAdj(q_facet, 0.0, facetSat) * facetBright;
    q_facet *= 1.0 - vignetteFacet * clamp(q_r2, 0.0, 1.0) * 0.7;
    // rim shading: bevel darkening + directional highlight
    float q_rim = smoothstep(1.0 - edgeWidth * 2.2, 1.0, q_shapeD);
    vec2 q_ld = fx_dir(lightAngle);
    float q_spec = pow(clamp(dot(normalize(q_lp + vec2(1e-4)), q_ld) * 0.5 + 0.5, 0.0, 1.0), 6.0)
                 * smoothstep(0.25, 0.85, q_shapeD) * (1.0 - q_rim);
    q_facet *= 1.0 - edgeDarken * q_rim;
    q_facet += q_spec * highlight * 0.45;
    // gaps between facets: darkened blurred source / gap colour
    vec4 q_bg = fx_straight(fx_blur_src(uv, bgBlur, 24));
    vec3 q_gap = mix(q_bg.rgb * (1.0 - bgDarken), gapColor.rgb, gapAmt);
    float q_inside = 1.0 - smoothstep(1.0 - edgeSoft * 0.25, 1.0, q_shapeD);
    vec3 q_res = mix(q_gap, q_facet, q_inside);
    q_res = mix(q_src.rgb, q_res, amount);
    float q_a = mix(q_src.a, max(q_src.a, q_inside), amount);
    return fx_out(vec4(max(q_res, vec3(0.0)), q_a));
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

vec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }
