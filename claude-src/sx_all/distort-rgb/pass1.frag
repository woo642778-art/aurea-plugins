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

// Finishing params consumed by sx_finish(): finBrightness finContrast
// finSaturation finHue finGamma finTemp finTint finFade finGrain
// finGrainSize finVignette finVigSoft finBlend finOpacity
float d5_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 d5_edge(vec2 q_uv) {
    return vec2(sx_edge_uv(vec2(q_uv.x, 0.0), wrapX).x,
                sx_edge_uv(vec2(0.0, q_uv.y), wrapY).y);
}
vec4 d5_fetch(vec2 q_uv) { return textureLod(aurea_source, d5_edge(q_uv), 0.0); }
vec2 d5_p(vec2 q_uv, vec2 q_cen) {
    vec2 q_d = q_uv - q_cen; q_d.x *= d5_aspect(); return q_d;
}
vec2 d5_unp(vec2 q_p, vec2 q_cen) {
    q_p.x /= d5_aspect(); return q_cen + q_p;
}
int d5_taps() {
    if (filterOn < 0.5) return 1;
    int q_q = int(floor(quality + 0.5));
    if (q_q == 0) return 4;
    if (q_q == 1) return 8;
    if (q_q == 2) return 16;
    return 24;
}
float d5_matte_val(vec4 q_m) {
    int q_u = int(floor(matteUse + 0.5));
    vec3 q_s = fx_straight(q_m).rgb;
    float q_v = sx_lum(q_s);
    if (q_u == 1) q_v = q_s.r;
    if (q_u == 2) q_v = q_s.g;
    if (q_u == 3) q_v = q_s.b;
    if (q_u == 4) q_v = q_m.a;
    if (q_u == 5) q_v = max(q_s.r, max(q_s.g, q_s.b));
    if (q_u == 6) q_v = min(q_s.r, min(q_s.g, q_s.b));
    return clamp(q_v, 0.0, 1.0);
}
float d5_matte(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec4 q_m = textureLod(matteLayer, q_uv, 0.0);
    if (blurMatte > 0.001) {
        vec2 q_e = fx_uv(vec2(blurMatte * 14.0));
        q_m = (q_m + textureLod(matteLayer, q_uv + vec2(q_e.x, 0.0), 0.0)
             + textureLod(matteLayer, q_uv - vec2(q_e.x, 0.0), 0.0)
             + textureLod(matteLayer, q_uv + vec2(0.0, q_e.y), 0.0)
             + textureLod(matteLayer, q_uv - vec2(0.0, q_e.y), 0.0)) * 0.2;
    }
    float q_v = d5_matte_val(q_m);
    if (invertMatte > 0.5) q_v = 1.0 - q_v;
    return mix(1.0, q_v, matteOpacity / 100.0);
}
vec4 d5_done(vec4 q_warped, vec2 q_uv, float q_field) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_res = fx_straight(q_warped);
    q_res = mix(q_orig, q_res, clamp(mixAmt / 100.0, 0.0, 1.0));
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_f = clamp(q_field, 0.0, 1.0);
        q_res = vec4(mix(vec3(0.02, 0.05, 0.25), vec3(1.0, 0.45, 0.08), q_f), 1.0);
    } else if (q_view == 2) {
        float q_m = d5_matte(q_uv);
        q_res = vec4(vec3(q_m), 1.0);
    } else if (q_view == 3) {
        q_res = vec4(clamp(abs(q_res.rgb - q_orig.rgb) * 3.0, 0.0, 1.0), 1.0);
    }
    return sx_finish(q_res, q_orig, q_uv);
}

vec4 d5_sample(vec2 q_uv) {
    int q_taps = d5_taps();
    float q_rad = (filterOn > 0.5) ? aaRadius + blurAmt * 16.0 : blurAmt * 16.0;
    vec2 q_coff = fx_rot(vec2(1.0, 0.0), chromaDir) * chromaAmt * 0.006;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0; vec4 q_ctr = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_taps) break;
        vec2 q_off = vec2(0.0);
        if (q_taps > 1 && q_rad > 0.01) {
            float q_t = (float(q_i) + 0.5) / float(q_taps);
            float q_a = float(q_i) * 2.39996323;
            q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_rad);
        }
        vec2 q_u = q_uv + q_off;
        vec4 q_c;
        if (chromaAmt > 0.001) {
            vec4 q_cr = d5_fetch(q_u + q_coff);
            vec4 q_cg = d5_fetch(q_u);
            vec4 q_cb = d5_fetch(q_u - q_coff);
            q_c = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
        } else {
            q_c = d5_fetch(q_u);
        }
        if (q_i == 0) q_ctr = q_c;
        float q_w = (q_taps > 1) ? exp(-1.6 * (float(q_i) + 0.5) / float(q_taps)) : 1.0;
        q_sum += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_sum / max(q_wsum, 1e-5);
    if (sharpenAmt > 0.001) {
        vec2 q_e = fx_uv(vec2(1.5));
        vec4 q_ring = (d5_fetch(q_uv + vec2(q_e.x, 0.0)) + d5_fetch(q_uv - vec2(q_e.x, 0.0))
                     + d5_fetch(q_uv + vec2(0.0, q_e.y)) + d5_fetch(q_uv - vec2(0.0, q_e.y))) * 0.25;
        q_res.rgb += (q_ctr.rgb - q_ring.rgb) * sharpenAmt;
        q_res.rgb = max(q_res.rgb, vec3(0.0));
    }
    return q_res;
}

float d5_lens_raw(vec2 q_uv) {
    vec2 q_lu = vec2(0.5) + fx_rot(q_uv - vec2(0.5), lensRotate);
    q_lu = vec2(0.5) + (q_lu - vec2(0.5)) / max(lensScale, 0.01)
         + vec2(lensShiftX, lensShiftY);
    vec4 q_c = lensLayer_connected ? textureLod(lensLayer, q_lu, 0.0) : d5_fetch(q_lu);
    vec3 q_s = fx_straight(q_c).rgb;
    int q_u = int(floor(lensUse + 0.5));
    float q_h = sx_lum(q_s);
    if (q_u == 1) q_h = q_s.r;
    if (q_u == 2) q_h = q_s.g;
    if (q_u == 3) q_h = q_s.b;
    if (q_u == 4) q_h = q_c.a;
    if (q_u == 5) q_h = max(q_s.r, max(q_s.g, q_s.b));
    if (maskLens > 0.5) q_h *= d5_matte(q_uv);
    if (noiseAmt > 0.001) {
        float q_n = sx_fbm(q_lu * vec2(d5_aspect(), 1.0) * noiseFreq
                    + vec2(seed * 13.7, seed * 7.1) + aurea.time.x * noiseSpeed, 3);
        q_h = mix(q_h, q_n, clamp(noiseAmt, 0.0, 1.0));
    }
    q_h = pow(clamp(q_h, 0.0, 1.0), max(lensGamma, 0.01));
    q_h = clamp((q_h - 0.5) * lensContrast + 0.5, 0.0, 1.0);
    if (lensThreshold > 0.001)
        q_h = smoothstep(lensThreshold, lensThreshold + max(lensSoft, 0.001), q_h);
    if (lensInvert > 0.5) q_h = 1.0 - q_h;
    return q_h;
}
float d5_lens_h(vec2 q_uv) {
    if (blurLens < 0.001) return d5_lens_raw(q_uv);
    vec2 q_e = fx_uv(vec2(blurLens * 12.0));
    return (d5_lens_raw(q_uv)
          + d5_lens_raw(q_uv + vec2(q_e.x, 0.0)) + d5_lens_raw(q_uv - vec2(q_e.x, 0.0))
          + d5_lens_raw(q_uv + vec2(0.0, q_e.y)) + d5_lens_raw(q_uv - vec2(0.0, q_e.y))) * 0.2;
}
vec2 d5_lens_grad(vec2 q_uv) {
    vec2 q_e = fx_uv(vec2(max(gradStep, 0.25)));
    return vec2(d5_lens_h(q_uv + vec2(q_e.x, 0.0)) - d5_lens_h(q_uv - vec2(q_e.x, 0.0)),
                d5_lens_h(q_uv + vec2(0.0, q_e.y)) - d5_lens_h(q_uv - vec2(0.0, q_e.y)));
}
vec2 d5_lens_disp(vec2 q_uv, float q_amt) {
    int q_mode = int(floor(gradMode + 0.5));
    vec2 q_disp = vec2(0.0);
    if (q_mode != 1) q_disp += fx_rot(d5_lens_grad(q_uv), rotWarp) * 0.14;
    if (q_mode != 0) {
        float q_h = d5_lens_h(q_uv);
        q_disp += fx_rot(vec2(1.0, 0.0), rotWarp) * (q_h - 0.5) * heightAmt * 0.08;
    }
    q_disp *= q_amt;
    if (maxDisp > 0.001) {
        float q_l = length(q_disp);
        if (q_l > maxDisp) q_disp *= maxDisp / q_l;
    }
    return q_disp;
}

vec4 sx_v3_core(vec2 uv) {
    vec2 q_base = d5_lens_disp(uv, amount) * amountRel * sepBoost;
    float q_m = (maskLens > 0.5) ? 1.0 : d5_matte(uv);
    q_base *= q_m;
    vec2 q_coff = fx_rot(vec2(1.0, 0.0), chromaDir) * chromaAmt * 0.006;
    vec2 q_uvr = uv - fx_rot(q_base, rotRed) * warpRed + q_coff;
    vec2 q_uvg = uv - fx_rot(q_base, rotGreen) * warpGreen;
    vec2 q_uvb = uv - fx_rot(q_base, rotBlue) * warpBlue - q_coff;
    vec2 q_uva = uv - q_base * warpAlpha;
    int q_taps = d5_taps();
    float q_rad = (filterOn > 0.5) ? aaRadius + blurAmt * 16.0 : blurAmt * 16.0;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0; vec4 q_ctr = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_taps) break;
        vec2 q_off = vec2(0.0);
        if (q_taps > 1 && q_rad > 0.01) {
            float q_t = (float(q_i) + 0.5) / float(q_taps);
            float q_a = float(q_i) * 2.39996323;
            q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_rad);
        }
        vec4 q_c = vec4(d5_fetch(q_uvr + q_off).r, d5_fetch(q_uvg + q_off).g,
                        d5_fetch(q_uvb + q_off).b, d5_fetch(q_uva + q_off).a);
        if (q_i == 0) q_ctr = q_c;
        float q_w = (q_taps > 1) ? exp(-1.6 * (float(q_i) + 0.5) / float(q_taps)) : 1.0;
        q_sum += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_sum / max(q_wsum, 1e-5);
    if (sharpenAmt > 0.001) {
        vec2 q_e = fx_uv(vec2(1.5));
        vec4 q_ring = (d5_fetch(q_uvg + vec2(q_e.x, 0.0)) + d5_fetch(q_uvg - vec2(q_e.x, 0.0))
                     + d5_fetch(q_uvg + vec2(0.0, q_e.y)) + d5_fetch(q_uvg - vec2(0.0, q_e.y))) * 0.25;
        q_res.rgb = max(q_res.rgb + (q_ctr.rgb - q_ring.rgb) * sharpenAmt, vec3(0.0));
    }
    int q_af = int(floor(alphaFrom + 0.5));
    if (q_af == 1) q_res.a = d5_fetch(q_uvg).a;
    if (q_af == 2) q_res.a = max(q_res.r, max(q_res.g, q_res.b));
    if (q_af == 3) q_res.a = fx_src(uv).a;
    vec4 q_out = d5_done(q_res, uv, length(q_base) * 5.0);
    if (opacityMode < 0.5) q_out.a = max(q_out.a, 0.001);
    return q_out;
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 sx_v3_post(vec4 q_premul, vec2 q_uv){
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

vec4 aurea_main(vec2 uv){ return sx_v3_post(sx_v3_core(uv), uv); }
