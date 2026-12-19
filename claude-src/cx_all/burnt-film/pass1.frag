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

float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}

float ease_amt(float q_x) {
    float q_i = easeIn / 100.0; float q_o = easeOut / 100.0;
    float q_y = q_x;
    q_y = mix(q_y, q_y * q_y, q_i * 0.7);
    q_y = mix(q_y, 1.0 - (1.0 - q_y) * (1.0 - q_y), q_o * 0.7);
    return clamp(q_y, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec2 q_uv = uv;
    if (extFilmOn > 0.5 && extGateWeave > 0.01) {
        q_uv += fx_uv(vec2(fx_hash1(floor(t * 12.0)) - 0.5,
                           fx_hash1(floor(t * 12.0) + 31.0) - 0.5) * extGateWeave);
    }
    if (extBurnOn > 0.5 && extHeatWarp > 0.01) {
        float q_w = fx_noise(fx_px(uv) * 0.02 + vec2(0.0, -t * 2.0));
        q_uv += fx_uv(vec2(q_w - 0.5, 0.0) * extHeatWarp);
    }
    vec4 src = cx_straight(q_uv);
    float q_prog = burnAmount;
    int q_anim = int(floor(animation + 0.5));
    if (q_anim == 1) q_prog = clamp(t / 4.0, 0.0, 1.0);
    if (q_anim == 2) q_prog = percentDone / 100.0;
    q_prog = ease_amt(clamp(q_prog, 0.0, 1.0));
    float q_sy = lockToScaleX > 0.5 ? scaleX : scaleY;
    vec2 q_np = (uv - position) * vec2(600.0 / max(scaleX, 1.0), 600.0 / max(q_sy, 1.0));
    float q_detail = extBurnOn > 0.5 ? extBurnDetail / 100.0 : 0.5;
    float q_evol = extBurnOn > 0.5 ? t * extBurnSpeed / 100.0 : 0.0;
    float q_n = fx_fbm(q_np + randomSeed * 0.37 + q_evol, 5);
    q_n = mix(q_n, fx_fbm(q_np * 3.1 + randomSeed, 4), q_detail * 0.45);
    int q_shape = int(floor(shape + 0.5));
    vec2 q_c = uv - position;
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    if (q_shape == 1) q_n = mix(q_n, 1.0 - length(q_c * vec2(q_aspect, 1.0)) * 1.4, 0.65);
    if (q_shape == 2) q_n = mix(q_n, 1.0 - abs(q_c.y) * 2.0, 0.65);
    if (q_shape == 3) q_n = mix(q_n, 1.0 - uv.x, 0.65);
    if (ripple > 0.01) {
        q_n += sin(length(q_c * vec2(q_aspect, 1.0)) * 40.0 - t * 3.0) * ripple / 100.0 * 0.08;
    }
    int q_lf = int(floor(layerFunction + 0.5));
    if (q_lf > 0 && mapLayer_connected) {
        vec4 q_map = fx_straight(textureLod(mapLayer, uv, 0.0));
        float q_mv = q_lf == 1 ? q_map.a : fx_luma(q_map.rgb);
        q_mv = clamp((q_mv - 0.5) * (1.0 + choke / 50.0) + 0.5, 0.0, 1.0);
        q_n = mix(q_n, q_mv, mapLayerLevel);
        q_n += (fx_noise(fx_px(uv) * 0.05) - 0.5) * blend / 100.0 * 0.15;
    }
    float q_thresh = 1.05 - q_prog * 1.15;
    float q_rough = extBurnOn > 0.5 ? extBurnRoughness / 100.0 : 0.5;
    float q_soft = mix(0.01, 0.09, q_rough);
    float q_hole = smoothstep(q_thresh, q_thresh + q_soft, q_n);
    float q_flare_w = flareAmount / 100.0 * 0.16;
    float q_char_w = charAmount / 100.0 * 0.16;
    float q_flare = smoothstep(q_thresh - q_flare_w, q_thresh, q_n) * (1.0 - q_hole);
    float q_char = smoothstep(q_thresh - q_flare_w - q_char_w, q_thresh - q_flare_w, q_n)
                   * (1.0 - q_hole) * (1.0 - q_flare);
    vec4 reveal = vec4(0.0);
    if (layerToReveal_connected) reveal = fx_straight(textureLod(layerToReveal, uv, 0.0));
    if (extBurnOn > 0.5) reveal.rgb *= 1.0 + extRevealBrighten / 100.0;
    vec3 q_burn_rgb = burnColor.rgb;
    if (burnLayer_connected) q_burn_rgb = fx_straight(textureLod(burnLayer, uv, 0.0)).rgb;
    vec3 q_flare_rgb = flareColor.rgb;
    if (flareLayer_connected) q_flare_rgb = fx_straight(textureLod(flareLayer, uv, 0.0)).rgb;
    vec3 q_char_rgb = charColor.rgb;
    if (charLayer_connected) q_char_rgb = fx_straight(textureLod(charLayer, uv, 0.0)).rgb;
    vec4 col = src;
    float q_char_tex = extBurnOn > 0.5
        ? mix(1.0, 0.55 + 0.7 * fx_fbm(fx_px(uv) * 0.11 + randomSeed, 4), extCharTexture / 100.0)
        : 1.0;
    col.rgb = mix(col.rgb, q_char_rgb * q_char_tex, q_char * src.a);
    float q_flick = 1.0;
    if (extBurnOn > 0.5) {
        q_flick = 1.0 + (fx_noise(vec2(t * 9.0, q_n * 20.0)) - 0.5) * extFlareFlicker / 100.0;
        col.rgb += q_flare_rgb * q_flare * extFlareGlow / 100.0 * q_flick;
    }
    col.rgb = mix(col.rgb, q_flare_rgb * 1.8 * q_flick, q_flare * 0.85 * src.a);
    col.rgb = mix(col.rgb, q_burn_rgb, q_hole * 0.25);
    col = mix(col, reveal, q_hole);
    if (extBurnOn > 0.5 && extEdgeDarken > 0.01) {
        col.rgb *= 1.0 - (q_char + q_flare) * extEdgeDarken / 100.0 * 0.4;
    }
    if (extBurnOn > 0.5 && extSmokeAmount > 0.01) {
        float q_smoke = fx_fbm(fx_px(uv) * 0.008 + vec2(0.0, -t * 0.35) + randomSeed, 4);
        float q_sa = smoothstep(0.45, 0.85, q_smoke) * extSmokeAmount / 100.0
                     * (q_hole + q_flare) * 0.8;
        col.rgb = mix(col.rgb, extSmokeColor.rgb, q_sa);
        col.a = clamp(col.a + q_sa * 0.6, 0.0, 1.0);
    }
    if (extBurnOn > 0.5 && extEmberAmount > 0.01) {
        vec2 q_ep = fx_px(uv) / max(extEmberSize, 0.5) + vec2(0.0, t * 6.0);
        float q_e = step(1.0 - extEmberAmount / 100.0 * 0.08, fx_hash(floor(q_ep)));
        col.rgb += vec3(1.0, 0.45, 0.1) * q_e * (q_hole + q_flare);
        col.a = clamp(col.a + q_e * 0.5, 0.0, 1.0);
    }
    if (extFilmOn > 0.5) {
        if (extScratches > 0.01) {
            float q_sx = floor(uv.x * aurea.region.z / 3.0);
            float q_sc = step(1.0 - extScratches / 100.0 * 0.05,
                              fx_hash(vec2(q_sx, floor(t * 8.0))));
            col.rgb += vec3(q_sc * 0.25);
        }
        if (extDust > 0.01) {
            float q_du = step(1.0 - extDust / 100.0 * 0.03,
                              fx_hash(floor(fx_px(uv) / 2.0) + floor(t * 10.0)));
            col.rgb *= 1.0 - q_du * 0.6;
        }
        col.rgb = cx_sat(col.rgb, 1.0 - extColorFade / 100.0 * 0.7);
        col.rgb *= 1.0 + extColorFade / 100.0 * 0.12;
        float q_edge = smoothstep(0.32, 0.72, length((uv - 0.5) * vec2(q_aspect, 1.0)));
        col.rgb *= 1.0 - q_edge * extSprocketDarken / 100.0 * 0.8;
    }
    if (viewEaseCurve > 0.5) {
        float q_curve = ease_amt(uv.x);
        float q_line = 1.0 - smoothstep(0.0, 0.006, abs(uv.y - (1.0 - q_curve)));
        col.rgb = mix(col.rgb, vec3(0.0, 1.0, 0.3), q_line);
        col.a = max(col.a, q_line);
    }
    return fx_out(col);
}
