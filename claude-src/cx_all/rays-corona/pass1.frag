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

// ---- cx v3 common helpers (own maths) ----
vec2 cxv3_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cxv3_src(vec2 q_uv) { return fx_src(q_uv); }
vec4 cxv3_straight(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec3 cxv3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cxv3_hue(vec3 q_c, float q_rad) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rad / 6.2831853);
    return fx_hsv2rgb(q_h);
}
int cxv3_taps() { int q = int(floor(xQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec4 cxv3_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 cxv3_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return textureLod(q_s, q_uv, 0.0);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)), 0.0) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float cxv3_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    return length(vec2((q_tr + 2.0*q_mr + q_br) - (q_tl + 2.0*q_ml + q_bl),
                       (q_bl + 2.0*q_bc + q_br) - (q_tl + 2.0*q_tc + q_tr)));
}
float cxv3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cxv3_apply(vec3 q_base, vec3 q_top, float q_mode, float q_mix) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m >= 12) return mix(q_base, q_top, 1.0 - clamp(q_mix, 0.0, 1.0));
    return mix(q_top, fx_blend(q_base, q_top, q_mode), clamp(q_mix, 0.0, 1.0));
}
float cxv3_time() { return aurea.time.x * xAnimSpeed + xAnimPhase; }


// ---- Corona core (own maths): soft-knee perceptual emission, volumetric
// radial march toward the light source with transmittance occlusion
// (dark opaque matter between pixel and source eats the rays), angular
// string/shimmer breakup, corona ring + halo driven by the actual
// luminance around the source point, HDR rolloff.
float rc_perc(float q_x) { return pow(max(q_x, 0.0), 0.4545); }
float cxv3_light_chan(vec2 uv) {
    int m = int(floor(lightFrom + 0.5));
    vec4 c = cxv3_straight(uv);
    float v;
    if (m == 1) v = c.r * c.a; else if (m == 2) v = c.g * c.a;
    else if (m == 3) v = c.b * c.a;
    else if (m == 4) v = (1.0 - fx_luma(c.rgb)) * c.a;
    else if (m == 5) v = fx_luma(c.rgb);
    else if (m == 6) v = c.a;
    else if (m >= 7 && m <= 10) {
        float e = cxv3_edge(uv, 1.5 + smoothDetails * 0.3);
        if (m == 8 || m == 10)
            e = abs(cxv3_straight(uv + fx_uv(vec2(1.5, 0.0))).a
                  - cxv3_straight(uv - fx_uv(vec2(1.5, 0.0))).a)
              + abs(cxv3_straight(uv + fx_uv(vec2(0.0, 1.5))).a
                  - cxv3_straight(uv - fx_uv(vec2(0.0, 1.5))).a);
        e *= thicknessIntensity / 50.0;
        if (edgeBloom > 0.5) e = max(e, cxv3_edge(uv, edgeBloom) * 0.6);
        if (m == 7 || m == 8)
            v = smoothstep(cartoonThreshold / 100.0 * 0.4,
                           cartoonThreshold / 100.0 * 0.4 + 0.1, e);
        else v = clamp((e - edgeFloor / 200.0) * 2.0, 0.0, 1.5);
        float thE = sourceThreshold / 100.0;
        return smoothstep(thE - 0.1, thE + 0.2, v) * (0.35 + v);
    }
    else v = fx_luma(c.rgb) * c.a;
    float pv = rc_perc(v);
    float th = sourceThreshold / 100.0;
    return smoothstep(th - 0.12, th + 0.18, pv) * (0.3 + pv * pv * 1.5);
}
vec3 rc_emit(vec2 q_uv, out float q_density) {
    vec4 q_p = fx_src(q_uv);
    vec3 q_c = colorSourceLayer_connected
        ? fx_straight(textureLod(colorSourceLayer, q_uv, 0.0)).rgb
        : fx_straight(q_p).rgb;
    float q_pv = rc_perc(fx_luma(fx_straight(q_p).rgb));
    q_density = q_p.a * pow(clamp(1.0 - q_pv, 0.0, 1.0), 3.0);
    return q_c * cxv3_light_chan(q_uv);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    if (colorMode > 4.5) return vec4(vec3(cxv3_light_chan(uv)), 1.0);
    float ext = extendRays; float con = contractRays; float lenK = 1.0;
    int lk = int(floor(look + 0.5));
    if (lk == 2) { ext = 70.0; } else if (lk == 3) { ext = 95.0; lenK = 1.3; }
    else if (lk == 4) { ext = 80.0; con = 10.0; }
    else if (lk == 5) { ext = 75.0; con = 60.0; }
    else if (lk == 6) { con = 75.0; lenK = 0.65; }
    else if (lk == 7) { con = 60.0; ext = 80.0; }
    else if (lk == 8) { con = 70.0; ext = 65.0; }
    vec2 toSrc = lightSource - uv;
    float distPx = length(fx_px(toSrc));
    vec2 dirVec = distPx > 0.5 ? fx_px(toSrc) / distPx : vec2(1.0, 0.0);
    float h = max(aurea.region.w, 1.0);
    float lenPx = rayLength / 100.0 * h * 0.62 * lenK
                * (0.7 + ext / 100.0) / (1.0 + con / 160.0);
    // Angular texture: strings + shimmer, continuous via direction vector.
    int tm = int(floor(textureMode + 0.5));
    float tex = 1.0;
    float tSec = aurea.time.x;
    if (tm != 5) {
        if (tm == 0 || tm == 1 || tm == 3 || tm == 4) {
            float freq = tm == 1 || tm == 4 ? 26.0 : 15.0;
            float str = fx_fbm(dirVec * freq + vec2(float(stringSeed),
                               tSec * stringMorphRate / 20.0), 3);
            str = smoothstep(0.28, 0.82, str);
            str = mix(str, 0.55, stringSoftness / 200.0);
            tex *= mix(1.0, 0.35 + str * 1.5,
                       clamp(stringiness / 100.0 * textureIntensity / 100.0, 0.0, 1.0));
        }
        if (tm >= 2 && tm <= 4) {
            vec2 sp = fx_rot(dirVec * (6.0 + shimmerDetail * 0.12)
                             + vec2(distPx / h * 2.0, 0.0), shimmerRotate);
            float shim = fx_fbm(sp + vec2(float(shimmerSeed),
                                tSec * shimmerMorphRate / 15.0), 3);
            tex *= mix(1.0, 0.5 + shim * 1.3,
                       clamp(shimmerIntensity / 100.0 * textureIntensity / 100.0, 0.0, 1.0));
        }
    }
    int steps = rayStyle > 0.5 ? 24 : 40;
    float reach = clamp(lenPx / max(distPx, 1.0), 0.0, 1.0);
    float stepPx = reach * distPx / float(steps);
    vec2 perp = vec2(-dirVec.y, dirVec.x);
    float spread = (rayStyle > 0.5 ? 7.0 : 2.5) + smoothDetails * 0.5;
    vec3 accum = vec3(0.0);
    float trans = 1.0;
    float hold = holdoutRadius / 100.0 * h * 0.5;
    float jitter = fx_hash(fx_px(uv)) / float(steps);
    for (int i = 0; i < 40; ++i) {
        if (i >= steps) break;
        float t = (float(i) + 0.5) / float(steps) + jitter;
        vec2 suv = mix(uv, lightSource, t * reach);
        if (expandSource > 0.5)
            suv = clamp(suv, vec2(-expandSource / 200.0),
                        vec2(1.0 + expandSource / 200.0));
        float dens1; float dens2;
        vec3 e1 = rc_emit(suv + fx_uv(perp * spread * t), dens1);
        vec3 e2 = rc_emit(suv - fx_uv(perp * spread * t), dens2);
        vec3 emit = (e1 + e2) * 0.5;
        float distFromSrc = distPx * (1.0 - t * reach);
        float w = exp(-distFromSrc / max(lenPx, 1.0)
                      * mix(2.4, 0.65, clamp(ext / 100.0, 0.0, 1.0)))
                * smoothstep(hold - 20.0, hold + 60.0, distPx);
        accum += trans * emit * w;
        float dens = (dens1 + dens2) * 0.5;
        trans *= exp(-dens * stepPx / 75.0);
        trans = mix(trans, 1.0, 0.015);
    }
    vec3 rays = accum * (2.7 / float(steps)) * (intensity / 100.0) * tex;
    // Corona ring + halo, driven by luminance actually at the source.
    float srcGlow = cxv3_light_chan(lightSource);
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        srcGlow += cxv3_light_chan(lightSource
                   + fx_uv(vec2(cos(a), sin(a)) * h * 0.035));
    }
    srcGlow /= 9.0;
    float ringR = h * (0.05 + rayLength / 100.0 * 0.09);
    float ring = exp(-pow((distPx - ringR) / max(ringR * 0.6, 1.0), 2.0));
    float halo = exp(-distPx / max(lenPx * 0.42, 1.0));
    vec3 ringCol = mix(colorizeColor.rgb, vec3(0.62, 0.78, 1.1),
                       clamp((distPx - ringR) / max(ringR, 1.0), 0.0, 1.0) * 0.55);
    rays += ringCol * (ring * 0.55 + halo * 0.7) * srcGlow
          * (intensity / 100.0) * tex;
    rays = max(rays - lightThreshold / 100.0 * 0.5, vec3(0.0));
    rays = rays / (1.0 + max(rays - 0.9, vec3(0.0)) * 0.35);
    if (reduceFlicker > 0.5) {
        float k = reduceFlicker < 1.5 ? 0.25 : (reduceFlicker < 2.5 ? 0.375 : 0.333);
        vec3 vert = (cxv3_straight(uv - fx_uv(vec2(0.0, 1.0))).rgb
                   + cxv3_straight(uv + fx_uv(vec2(0.0, 1.0))).rgb) * 0.5;
        rays = mix(rays, vert * fx_luma(rays) + rays * 0.5, k * 0.35);
    }
    int cm = int(floor(colorMode + 0.5));
    vec3 lightCol = rays;
    if (cm == 0) lightCol = colorizeColor.rgb * fx_luma(rays) * 1.7;
    if (cm == 2) return vec4(vec3(clamp(fx_luma(rays) * 1.6, 0.0, 1.0)), 1.0);
    if (cm == 3) return vec4(vec3(1.0 - clamp(fx_luma(rays) * 1.6, 0.0, 1.0)), 1.0);
    vec3 base = orig.rgb * sourceOpacity / 100.0;
    vec3 c = cxv3_apply(base, base + lightCol * lightOpacity / 100.0, applyMode, 1.0);
    if (applyMode < 0.5) c = base + lightCol * lightOpacity / 100.0;
    c = c / (1.0 + max(c - 0.95, vec3(0.0)) * 0.3);
    float a = orig.a;
    if (cm == 4) a = clamp(orig.a + fx_luma(rays), 0.0, 1.0);
    a = max(a, clamp(fx_luma(lightCol) * 0.8, 0.0, 1.0) * step(0.01, lightOpacity));
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), mix(a, orig.a, mo));
}

// ---- cx v3 extension pipeline wrapping the core (neutral defaults) ----
float cxv3_matte(vec2 q_uv, vec4 q_orig) {
    int q_m = int(floor(xMatteMode + 0.5));
    float q_k = 1.0;
    if (q_m == 1) {
        vec2 q_d = q_uv - xMatteCenter;
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_r = length(q_d) * 2.0;
        float q_rad = xMatteRadius / 100.0;
        float q_fe = max(xMatteFeather / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_rad - q_fe, q_rad + q_fe, q_r);
    } else if (q_m == 2) {
        float q_l = fx_luma(q_orig.rgb);
        float q_lo = xMatteLumaLo / 100.0; float q_hi = xMatteLumaHi / 100.0;
        float q_fe = max(xMatteFeather / 200.0, 0.001);
        q_k = smoothstep(q_lo - q_fe, q_lo + q_fe, q_l) * (1.0 - smoothstep(q_hi - q_fe, q_hi + q_fe, q_l));
    } else if (q_m == 3) {
        float q_d = distance(q_orig.rgb, xMatteChroma.rgb);
        float q_tol = xMatteChromaTol / 100.0;
        float q_soft = max(xMatteChromaSoft / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_tol, q_tol + q_soft, q_d);
    } else if (q_m == 4) {
        if (xMatteLayer_connected) {
            vec4 q_ml = textureLod(xMatteLayer, q_uv, 0.0);
            q_k = clamp(fx_luma(fx_straight(q_ml).rgb) * q_ml.a + q_ml.a * 0.0, 0.0, 1.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    }
    if (xMatteInvert > 0.5 && q_m != 0) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec3 cxv3_hue_ranges(vec3 q_c) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_h = q_hsv.x * 360.0;
    float q_shifts[6];
    q_shifts[0] = xHueReds; q_shifts[1] = xHueYellows; q_shifts[2] = xHueGreens;
    q_shifts[3] = xHueCyans; q_shifts[4] = xHueBlues; q_shifts[5] = xHueMagentas;
    float q_sats[6];
    q_sats[0] = xSatReds; q_sats[1] = xSatYellows; q_sats[2] = xSatGreens;
    q_sats[3] = xSatCyans; q_sats[4] = xSatBlues; q_sats[5] = xSatMagentas;
    float q_shift = 0.0; float q_sat = 0.0; float q_wsum = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_center = float(q_i) * 60.0;
        float q_d = abs(mod(q_h - q_center + 180.0, 360.0) - 180.0);
        float q_w = clamp(1.0 - q_d / max(xHueWidth, 1.0), 0.0, 1.0);
        q_w = q_w * q_w * (3.0 - 2.0 * q_w) * clamp(q_hsv.y * 3.0, 0.0, 1.0);
        q_shift += q_shifts[q_i] * q_w; q_sat += q_sats[q_i] * q_w; q_wsum += q_w;
    }
    if (q_wsum > 0.001) { q_shift /= max(q_wsum, 1.0); q_sat /= max(q_wsum, 1.0); }
    q_hsv.x = fract(q_hsv.x + q_shift / 360.0);
    q_hsv.y = clamp(q_hsv.y * (1.0 + q_sat / 100.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    vec2 q_d = fx_px(uv - xAnchor);
    if (xXformShow < 0.5) { q_d = fx_px(uv - xAnchor); }
    if (xXformShow > 0.5 && xFlipX > 0.5) q_d.x = -q_d.x;
    if (xXformShow > 0.5 && xFlipY > 0.5) q_d.y = -q_d.y;
    q_d = xXformShow > 0.5 ? fx_rot(q_d, -xRotate) / max(xScale / 100.0, 0.01) : q_d;
    q_tuv = xAnchor + fx_uv(q_d) - (xXformShow > 0.5 ? fx_uv(vec2(xOffsetX, xOffsetY)) : vec2(0.0));
    q_tuv = cxv3_edge_uv(q_tuv, xEdgeMode);
    vec4 q_col = cxv3_core(q_tuv);
    vec4 q_orig = cxv3_straight(uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    float q_matte = xMatteShow > 0.5 ? cxv3_matte(uv, q_orig) : 1.0;
    if (xOutShow > 0.5 && xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
    // grade: lift / gamma / gain per channel + temp/tint/contrast/sat/vibrance
    vec3 q_preGrade = q_c;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGammaR, 0.05), 1.0 / max(xGammaG, 0.05), 1.0 / max(xGammaB, 0.05)));
    q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLiftR, xLiftG, xLiftB);
    q_c.r *= 1.0 + xTemp / 200.0; q_c.b *= 1.0 - xTemp / 200.0;
    q_c.g *= 1.0 + xTint / 200.0; q_c.r *= 1.0 - xTint / 400.0; q_c.b *= 1.0 - xTint / 400.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
    q_c = cxv3_sat(max(q_c, vec3(0.0)), 1.0 + xSaturation / 100.0);
    float q_l0 = fx_luma(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    if (xGradeShow < 0.5) q_c = q_preGrade;
    if (xHueShow > 0.5) q_c = cxv3_hue_ranges(max(q_c, vec3(0.0)));
    // detail / clarity from source high-pass
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01)) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 50.0))).rgb;
        vec3 q_hp = q_orig.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(xDetailThresh / 100.0, xDetailThresh / 100.0 + 0.05, q_mag);
        float q_edge = clamp(cxv3_edge(uv, max(xDetailRadius, 0.5)) * 2.0, 0.0, 1.0);
        float q_protect = 1.0 - q_edge * (xEdgeProtect / 100.0) * 0.9;
        q_c += q_hp * (xDetailAmt / 100.0) * q_gate * q_protect;
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2 * q_protect;
    }
    // glow from thresholded blurred source
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, xGlowRadius)).rgb;
        float q_k = smoothstep(xGlowThresh / 100.0, xGlowThresh / 100.0 + max(xGlowSoft / 100.0, 0.01), fx_luma(q_blur));
        vec3 q_glow = q_blur * q_k;
        q_glow = mix(q_glow, q_glow * xGlowColor.rgb * 2.0, xGlowTintAmt / 100.0);
        q_c += q_glow * (xGlowAmt / 100.0);
        q_a = clamp(q_a + q_k * (xGlowAmt / 200.0), 0.0, 1.0);
    }
    // matte + animation pulse mix against original
    float q_pulse = 1.0 + (xAnimShow > 0.5 ? xPulseAmt / 100.0 : 0.0) * 0.5 * sin(cxv3_time() * xPulseSpeed * 6.2831853 + float(xSeed));
    float q_mixk = clamp(q_matte * q_pulse, 0.0, 1.0);
    q_c = mix(q_orig.rgb, max(q_c, vec3(0.0)), q_mixk);
    q_a = mix(q_orig.a, q_a, q_mixk);
    // output blend / mix / opacity / alpha / compare
    vec3 q_blended = fx_blend(q_orig.rgb, max(q_c, vec3(0.0)), xBlendMode);
    q_c = mix(q_c, q_blended, xOutShow > 0.5 ? xBlendAmt / 100.0 : 0.0);
    float q_mo = xOutShow > 0.5 ? clamp(xMixOriginal / 100.0, 0.0, 1.0) : 0.0;
    q_c = mix(max(q_c, vec3(0.0)), q_orig.rgb, q_mo);
    q_a = mix(q_a, q_orig.a, q_mo);
    if (xOutShow > 0.5) q_a = clamp(q_a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    int q_cm = xOutShow > 0.5 ? int(floor(xCompareMode + 0.5)) : 0;
    if (q_cm == 1) { float q_s = step(xComparePos / 100.0, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(xComparePos / 100.0 - 0.002, xComparePos / 100.0 + 0.002, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    return fx_out(vec4(max(q_c, vec3(0.0)), q_a));
}
