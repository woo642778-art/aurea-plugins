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

float map_chan(vec4 c, float ch) {
    vec4 s = fx_straight(c);
    if (ch < 0.5) return s.r;
    if (ch < 1.5) return s.g;
    if (ch < 2.5) return s.b;
    return c.a;
}
vec2 map_uv_at(vec2 uv) {
    vec2 m;
    if (mapLayer_connected) {
        vec2 mapUv = rx_edge_uv(uv, edgeMode);
        vec4 mc = mapBlur > 0.5 ? fx_blur_tex(mapLayer, mapUv, mapBlur, 12) :
                  textureLod(mapLayer, mapUv, 0.0);
        m = vec2(map_chan(mc, uChannel), map_chan(mc, vChannel));
    } else {
        vec2 p = (uv - centerPoint) * procScale;
        float amt = procAmt / 100.0;
        if (procMap < 0.5) m = uv;
        else if (procMap < 1.5) {
            float r = length(p);
            m = centerPoint + (uv - centerPoint) *
                (1.0 + amt * 0.4 * sin(r * 6.2831));
        } else if (procMap < 2.5) {
            m = uv + vec2(fx_noise(p * 2.0 + 3.7) - 0.5,
                          fx_noise(p * 2.0 + 9.1) - 0.5) * 0.25 * amt;
        } else if (procMap < 3.5) {
            m = uv + vec2(sin(p.y * 6.2831), cos(p.x * 6.2831)) *
                0.03 * amt;
        } else {
            vec2 cell = floor(uv * procScale * 4.0);
            m = uv + (fx_hash2(cell) - 0.5) * 0.08 * amt;
        }
    }
    if (flipU > 0.5) m.x = 1.0 - m.x;
    if (flipV > 0.5) m.y = 1.0 - m.y;
    m = centerPoint + fx_rot(m - centerPoint, rotation);
    m = (m - centerPoint) * (uvScale / 100.0) + centerPoint + uvBias;
    m = m * vec2(tileU, tileV) + vec2(offsetU, offsetV);
    float persp = 1.0 + perspAmt / 100.0 * (uv.y - 0.5);
    m.x = centerPoint.x + (m.x - centerPoint.x) * persp;
    return m;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 mUv = map_uv_at(uv);
    vec2 srcUv = uv;
    if (mapMode < 0.5) srcUv = mUv;
    else if (mapMode > 1.5 && mapMode < 2.5)
        srcUv = uv + (uv - mUv);                    // inverse UV
    else if (mapMode > 2.5) srcUv = mUv;
    if (mapMode > 0.5 && mapMode < 1.5 || mapMode > 2.5) {
        float d = 0.0;
        if (mapLayer_connected) {
            vec4 mc = textureLod(mapLayer, uv, 0.0);
            d = rx_chan_of(mc, dispChannel);
        } else {
            d = fx_noise((uv - centerPoint) * procScale * 2.0);
        }
        vec2 grad = vec2(d - dispCenter);
        vec2 e = fx_uv(vec2(2.0, 0.0));
        float dx = fx_noise((uv + e - centerPoint) * procScale * 2.0);
        float dy = fx_noise((uv + e.yx - centerPoint) * procScale * 2.0);
        grad = vec2(dx - d, dy - d) * 4.0 + (d - dispCenter);
        srcUv += fx_uv(grad * dispAmt);
    }
    int taps = int(clamp(qualityTaps, 1.0, 16.0));
    vec4 col = vec4(0.0);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jit = fx_uv(vec2(cos(a), sin(a)) *
                         max(bilinearSoft, taps > 1 ? 0.7 : 0.0));
        vec2 sUv = rx_edge_uv(srcUv + jit, wrapMode);
        col += sourceLayer_connected ?
            textureLod(sourceLayer, sUv, 0.0) :
            textureLod(aurea_source, sUv, 0.0);
    }
    col /= float(taps);
    if (shadingAmt > 0.5) {
        float sh;
        if (shadingLayer_connected) {
            sh = rx_chan_of(textureLod(shadingLayer, uv, 0.0),
                            shadingChannel);
        } else if (mapLayer_connected) {
            sh = rx_chan_of(textureLod(mapLayer, uv, 0.0),
                            shadingChannel);
        } else {
            sh = fx_luma(fx_straight(col).rgb);
        }
        col.rgb *= mix(1.0, sh * 2.0, shadingAmt / 100.0 * 0.6);
    }
    if (normalAmt > 0.5) {
        vec2 e = fx_uv(vec2(3.0, 0.0));
        float hx = map_uv_at(uv + e).x - map_uv_at(uv - e).x;
        float hy = map_uv_at(uv + e.yx).y - map_uv_at(uv - e.yx).y;
        vec3 n = normalize(vec3(-hx * 8.0, -hy * 8.0, 1.0));
        vec2 ld = fx_dir(lightAngle);
        vec3 l = normalize(vec3(ld.x, ld.y,
                                tan(radians(clamp(lightElev, 1.0, 89.0)))));
        float diff = clamp(dot(n, l), 0.0, 1.5);
        col.rgb *= mix(1.0, diff, normalAmt / 100.0 * 0.7);
    }
    float alpha = col.a;
    if (alphaMode > 0.5 && alphaMode < 1.5 && mapLayer_connected)
        alpha = textureLod(mapLayer, uv, 0.0).a;
    else if (alphaMode > 1.5 && alphaMode < 2.5 && mapLayer_connected)
        alpha = col.a * textureLod(mapLayer, uv, 0.0).a;
    else if (alphaMode > 2.5) alpha = 1.0;
    col = vec4(col.rgb * (alpha / max(col.a, 1e-4)), alpha);
    vec4 diff = vec4(abs(srcUv - uv) * 4.0, 0.0, 1.0);
    return rx_tail(col, uv, orig, diff);
}
