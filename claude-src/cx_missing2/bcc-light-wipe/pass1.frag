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


// ---- cx batch8 shared transition/warp framework (own maths) ----
float cxVarF() { return 10.0; }
float cxTime() { return aurea.time.x * cSpeed * (xAnimShow > 0.5 ? xAnimSpeed : 1.0)
                        + cPhase / 360.0 + float(cSeed) * 0.137; }
int cxTaps() { int q = xOutShow > 0.5 ? int(floor(xQuality + 0.5)) : 1;
               return q == 0 ? 10 : (q == 1 ? 16 : (q == 2 ? 24 : 32)); }
vec2 cxEdgeUV(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0));
                    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec2 cxWarpUV(vec2 q_uv) {
    vec2 q_d = q_uv - cCenter;
    q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float q_r = length(q_d);
    q_d *= 1.0 + cDistort * 0.01 * (q_r * q_r - 0.25);
    q_d.x /= max(cAspect * 0.01, 0.05);
    q_d /= vec2(max(cScale * cScaleX * 0.0001, 0.01),
                max(cScale * cScaleY * 0.0001, 0.01));
    q_d.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_uv2 = cCenter + q_d;
    if (cNoiseAmt > 0.01) {
        float q_t = cxTime();
        vec2 q_n = vec2(fx_fbm(q_uv * cNoiseScale + vec2(q_t, float(cSeed)), 3),
                        fx_fbm(q_uv * cNoiseScale + vec2(31.7 - q_t, float(cSeed) + 9.0), 3)) - 0.5;
        q_uv2 += q_n * cNoiseAmt * 0.004;
    }
    return q_uv2;
}
vec4 cxA(vec2 q_uv) { return fx_straight(fx_src(cxEdgeUV(cxWarpUV(q_uv)))); }
vec4 cxB(vec2 q_uv) {
    vec2 q_w = cxEdgeUV(cxWarpUV(q_uv));
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, q_w, 0.0));
    // No reveal layer yet: a clearly different stand-in (mirrored, hue-turned,
    // tinted source) so Percent Done still previews the transition.
    vec4 q_c = fx_straight(fx_src(cxEdgeUV(vec2(1.0 - q_w.x, q_w.y))));
    vec3 q_h = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
    q_h.x = fract(q_h.x + 0.38); q_h.y = clamp(q_h.y * 1.25 + 0.08, 0.0, 1.0);
    q_c.rgb = mix(fx_hsv2rgb(q_h), cColor2.rgb * (0.35 + fx_luma(q_c.rgb)), 0.22);
    return q_c;
}
vec4 cxMap(vec2 q_uv) { return cxA(q_uv); }

float cxT() {
    float q_t;
    if (animationMode < 0.5) {
        float q_p = aurea.time.x / max(autoDuration, 0.05);
        q_t = loopTrans > 0.5 ? (1.0 - abs(1.0 - 2.0 * fract(q_p * 0.5))) : clamp(q_p, 0.0, 1.0);
    } else q_t = percentDone * 0.01;
    float q_hold = holdAmt * 0.01;
    q_t = clamp((q_t - q_hold * 0.5) / max(1.0 - q_hold, 0.05), 0.0, 1.0);
    if (reverseTrans > 0.5) q_t = 1.0 - q_t;
    if (cInvert > 0.5) q_t = 1.0 - q_t;
    int q_e = int(floor(easeCurve + 0.5));
    float q_s = q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_e == 1) q_t = mix(q_t, q_s, 0.65);
    else if (q_e == 2) q_t = mix(q_t, q_t * q_t, 0.8);
    else if (q_e == 3) q_t = mix(q_t, 1.0 - (1.0 - q_t) * (1.0 - q_t), 0.8);
    else if (q_e == 4) q_t = q_s;
    else if (q_e == 5) { float q_b = abs(sin(q_t * 9.42)) * (1.0 - q_t) * 0.18;
                         q_t = clamp(q_s + q_b * step(0.5, q_t), 0.0, 1.0); }
    q_t = mix(q_t, q_t * q_t, easeIn * 0.004);
    q_t = mix(q_t, 1.0 - (1.0 - q_t) * (1.0 - q_t), easeOut * 0.004);
    q_t = mix(q_t, q_t * q_t * (3.0 - 2.0 * q_t), cSoft * 0.0025);
    return clamp(q_t, 0.0, 1.0);
}
float cxEnv(float q_t) { return sin(clamp(q_t, 0.0, 1.0) * 3.14159265); }
vec3 cxSat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cxHue(vec3 q_c, float q_deg) { vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0); return fx_hsv2rgb(q_h); }
vec2 cxAspect(vec2 q_d) { q_d.x *= aurea.region.z / max(aurea.region.w, 1.0); return q_d; }
float cxNoise(vec2 q_p) { return fx_fbm(q_p + float(cSeed) * 0.61, 4); }
vec2 cxGrad(vec2 q_uv) {
    vec2 q_e = fx_uv(vec2(2.0));
    float q_x = fx_luma(cxA(q_uv + vec2(q_e.x, 0.0)).rgb)
              - fx_luma(cxA(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_y = fx_luma(cxA(q_uv + vec2(0.0, q_e.y)).rgb)
              - fx_luma(cxA(q_uv - vec2(0.0, q_e.y)).rgb);
    return vec2(q_x, q_y);
}
// kernel: 0 disc 1 directional 2 spin-arc 3 zoom-radial 4 channel 5 vector-flow 6 box
vec4 cxBlur(int q_which, vec2 q_uv, float q_radius, float q_kernel) {
    if (q_radius < 0.5) return q_which == 0 ? cxA(q_uv) : cxB(q_uv);
    int q_taps = cxTaps(); vec4 q_sum = vec4(0.0); vec3 q_ch = vec3(0.0); float q_w = 0.0;
    vec2 q_dir = fx_dir(cAngle);
    vec2 q_grad = cxGrad(q_uv);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_taps) break;
        float q_f = (float(q_i) + 0.5) / float(q_taps);
        vec2 q_off = vec2(0.0);
        int q_k = int(floor(q_kernel + 0.5));
        if (q_k == 1) q_off = q_dir * q_radius * (q_f * 2.0 - 1.0);
        else if (q_k == 2) { vec2 q_d = cxAspect(q_uv - cCenter);
            float q_a = (q_f * 2.0 - 1.0) * q_radius * 0.01;
            vec2 q_r = fx_rot(q_d, q_a); q_r.x /= aurea.region.z / max(aurea.region.w, 1.0);
            q_off = fx_px(cCenter + q_r - q_uv); }
        else if (q_k == 3) q_off = fx_px((cCenter - q_uv) * q_f * q_radius * 0.01);
        else if (q_k == 5) { vec2 q_flow = vec2(-q_grad.y, q_grad.x);
            q_flow = length(q_flow) > 0.001 ? normalize(q_flow) : q_dir;
            q_off = q_flow * q_radius * (q_f * 2.0 - 1.0); }
        else if (q_k == 6) { vec2 q_h = fx_hash2(vec2(float(q_i), float(cSeed))) - 0.5;
            q_off = q_h * q_radius * 2.0; }
        else { float q_a = float(q_i) * 2.39996323;
               q_off = vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_f); }
        vec4 q_s = q_which == 0 ? cxA(q_uv + fx_uv(q_off)) : cxB(q_uv + fx_uv(q_off));
        float q_wt = exp(-2.0 * q_f);
        if (q_k == 4) { // per-channel radii via radial rescale of the tap
            vec4 q_sr = q_which == 0 ? cxA(q_uv + fx_uv(q_off * 1.6)) : cxB(q_uv + fx_uv(q_off * 1.6));
            vec4 q_sb = q_which == 0 ? cxA(q_uv + fx_uv(q_off * 0.45)) : cxB(q_uv + fx_uv(q_off * 0.45));
            q_ch += vec3(q_sr.r, q_s.g, q_sb.b) * q_wt;
        }
        q_sum += q_s * q_wt; q_w += q_wt;
    }
    q_sum /= max(q_w, 1e-5);
    if (int(floor(q_kernel + 0.5)) == 4) q_sum.rgb = q_ch / max(q_w, 1e-5);
    return q_sum;
}
float cxFieldMask(float q_field, float q_t) {
    float q_soft = 0.02 + cSoft * 0.004 + cEdgeWidth * 0.001;
    float q_thr = mix(-q_soft, 1.0 + q_soft, q_t);
    return 1.0 - smoothstep(q_thr - q_soft, q_thr + q_soft, clamp(q_field, 0.0, 1.0));
}
vec4 cxMixAB(vec2 q_uv, vec4 q_a, vec4 q_b, float q_mask, float q_t) {
    float q_m = clamp(q_mask, 0.0, 1.0);
    q_m = mix(q_t, q_m, clamp(crossfade * 0.01, 0.0, 1.0));
    vec4 q_c = mix(q_a, q_b, q_m);
    float q_band = pow(clamp(q_m * (1.0 - q_m) * 4.0, 0.0, 1.0), 1.5);
    float q_env = cxEnv(q_t);
    q_c.rgb += cColor.rgb * q_band * cEdgeAmt * 0.006 * q_env;
    q_c.rgb += cColor2.rgb * q_band * q_band * cGlowAmt * 0.003 * q_env;
    q_c.a = clamp(q_c.a + q_band * cEdgeAmt * 0.001 * q_env, 0.0, 1.0);
    return q_c;
}
vec4 cxMaskMix(vec2 q_uv, float q_mask, float q_t) {
    return cxMixAB(q_uv, cxA(q_uv), cxB(q_uv), q_mask, q_t);
}
float cxFlare(vec2 q_uv, float q_t, float q_spikes) {
    vec2 q_d = cxAspect(q_uv - cCenter);
    float q_r = length(q_d);
    float q_core = exp(-q_r * q_r * 90.0 / max(cRadius * 0.02, 0.2));
    float q_halo = exp(-abs(q_r - cRadius * 0.0022) * 26.0) * 0.35;
    float q_ang = atan(q_d.y, q_d.x);
    float q_sp = pow(abs(cos(q_ang * q_spikes * 0.5 + cPhase * 0.01745)), 24.0)
               * exp(-q_r * 3.2) * cAmt2 * 0.02;
    float q_streak = exp(-abs(q_d.y) * 90.0) * exp(-abs(q_d.x) * 2.4) * 0.8;
    float q_ghost = 0.0;
    for (int q_i = 1; q_i <= 4; ++q_i) {
        vec2 q_g = cCenter + (vec2(0.5) - cCenter) * float(q_i) * 0.55;
        float q_gr = length(cxAspect(q_uv - q_g));
        q_ghost += exp(-abs(q_gr - 0.035 * float(q_i)) * 40.0) * 0.16 / float(q_i);
    }
    return (q_core + q_halo + q_sp + q_streak * step(0.5, cMode2) + q_ghost)
           * cxEnv(q_t) * cGain * 0.01;
}


vec4 cxCore(vec2 uv, float t) {
    float env = cxEnv(t); float v = cxVarF();
    float spikes = v > 3.5 && v < 4.5 ? float(cCount) : (v > 7.5 ? 12.0 : 6.0);
    vec2 center = cCenter + fx_dir(cAngle) * (t - 0.5) * cAmt2 * 0.004;
    vec4 a = cxA(uv); vec4 b = cxB(uv);
    float m = smoothstep(0.15, 0.85, t);
    if (v > 5.5 && v < 6.5) { // light leaks: warm blobs from edges
        float leak = cxNoise(uv * cFreq * 0.25 + vec2(cxTime() * 0.07, 0.0));
        float edgeD = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y));
        float lk = pow(clamp(1.0 - edgeD * 2.4, 0.0, 1.0), 2.0) * (0.4 + leak);
        vec4 c = cxMixAB(uv, a, b, m, t);
        c.rgb += mix(cColor.rgb, cColor2.rgb, leak) * lk * cAmt * 0.014 * env;
        c.rgb = cxSat(c.rgb, 1.0 + 0.25 * env);
        return c;
    }
    if (v > 6.5 && v < 7.5) { // rays: radial streaks from bright areas
        vec3 rays = vec3(0.0);
        for (int i = 0; i < 16; ++i) {
            float f = float(i) / 16.0;
            vec2 suv = mix(uv, center, f * cAmt * 0.008);
            vec4 s = mix(cxA(suv), cxB(suv), t);
            rays += s.rgb * smoothstep(cThresh * 0.01, 1.0, fx_luma(s.rgb)) * (1.0 - f);
        }
        vec4 c = cxMixAB(uv, a, b, m, t);
        c.rgb += rays * cColor.rgb * cGain * 0.006 * env;
        return c;
    }
    if (v > 7.5 && v < 8.5) { // orbs: soft bokeh circles drifting
        float orbs = 0.0;
        for (int i = 0; i < 24; ++i) {
            if (i >= cCount) break;
            vec2 h = fx_hash2(vec2(float(i), float(cSeed)));
            vec2 p = fract(h + vec2(cxTime() * 0.01 * (h.x - 0.5), -cxTime() * 0.008));
            float r = 0.02 + h.y * cRadius * 0.0006;
            orbs += smoothstep(r, r * 0.25, length(cxAspect(uv - p))) * (0.4 + h.x);
        }
        vec4 c = cxMixAB(uv, a, b, m, t);
        c.rgb += mix(cColor.rgb, cColor2.rgb, cxNoise(uv * 3.0)) * orbs * cAmt * 0.006 * env;
        return c;
    }
    if (v > 9.5) { // light wipe: bright band sweeps across
        float along = dot(uv - cCenter, fx_dir(cAngle)) + 0.5;
        float band = exp(-pow((along - t) * (6.0 - cSoft * 0.04), 2.0));
        float mm = cxFieldMask(clamp(along, 0.0, 1.0), t);
        vec4 c = cxMixAB(uv, a, b, mm, t);
        c.rgb += cColor.rgb * band * cAmt * 0.016 * env;
        return c;
    }
    // lens flare family (dissolve / round / spiked / flash / multi-star)
    float fl = cxFlare(uv, t, spikes);
    if (v > 8.0) fl *= 1.0;
    if (cxVarF() > 4.5 && cxVarF() < 5.5) fl *= 2.6 * pow(env, 3.0); // flash
    vec4 c = cxMixAB(uv, a, b, m, t);
    c.rgb += mix(cColor.rgb, cColor2.rgb, clamp(length(cxAspect(uv - center)) * 1.6, 0.0, 1.0))
             * fl * cAmt * 0.02;
    c.rgb += vec3(1.0) * pow(env, 4.0) * cBright * 0.01;
    if (cMode > 1.5) c.rgb = cxSat(c.rgb, 1.0 + 0.3 * env);
    if (cMode2 > 2.5) c.rgb += cColor2.rgb * fl * cGlowAmt * 0.004;
    return c;
}

vec4 cxPost(vec2 q_uv, vec4 q_res, float q_t) {
    float q_env = cxEnv(q_t);
    vec4 q_a = cxA(q_uv);
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_al = clamp(q_res.a, 0.0, 1.0);
    // coupled core controls (functional for every archetype)
    if (cBlurAmt > 0.5 && q_env > 0.01) {
        vec4 q_bl = mix(cxBlur(0, q_uv, cBlurAmt * q_env, 0.0),
                        cxBlur(1, q_uv, cBlurAmt * q_env, 0.0), q_t);
        q_c = mix(q_c, q_bl.rgb, clamp(cBlurAmt * 0.004, 0.0, 0.75) * q_env);
    }
    if (cChroma > 0.05 && q_env > 0.01) {
        vec2 q_off = fx_dir(cAngle) * fx_uv(vec2(cChroma * q_env));
        vec3 q_ab = mix(cxA(q_uv), cxB(q_uv), q_t).rgb;
        q_c.r = mix(q_c.r, mix(cxA(q_uv + q_off), cxB(q_uv + q_off), q_t).r, 0.7);
        q_c.b = mix(q_c.b, mix(cxA(q_uv - q_off), cxB(q_uv - q_off), q_t).b, 0.7);
        q_c.g = mix(q_c.g, q_ab.g, 0.25);
    }
    if (cGlowAmt > 0.5 && q_env > 0.01) {
        vec4 q_g = cxBlur(0, q_uv, mix(cGlowRadius, cRadius, 0.25) * (0.4 + 0.6 * q_env), 0.0);
        float q_k = smoothstep(cThresh * 0.01, cThresh * 0.01 + 0.45, fx_luma(q_g.rgb));
        q_c += q_g.rgb * q_k * cColor.rgb * cGlowAmt * 0.0022 * q_env;
        q_al = clamp(q_al + q_k * cGlowAmt * 0.0006 * q_env, 0.0, 1.0);
    }
    float q_pat = sin((q_uv.x * fx_dir(cAngle).x + q_uv.y * fx_dir(cAngle).y)
                      * cFreq * 6.2831853 + cxTime() * 2.0)
                * sin(float(cCount) * 0.37 + q_uv.y * cFreq * 3.1);
    q_c *= 1.0 + q_pat * cEdgeAmt * 0.00012 * q_env;
    q_c *= (1.0 + cBright * 0.01 * q_env) * mix(1.0, cGain * 0.01, 0.35 * q_env);
    q_c = cxSat(q_c, 1.0 + cSat * 0.01 * q_env);
    q_c = (q_c - 0.18) * (1.0 + cContrast * 0.01 * q_env) + 0.18;
    if (abs(cDetail) > 0.01 || abs(cSharp) > 0.01) {
        vec3 q_hp = q_a.rgb - cxBlur(0, q_uv, 2.5, 0.0).rgb;
        q_c += q_hp * (cDetail + cSharp) * 0.006;
    }
    q_c = mix(q_c, q_c * cColor.rgb * 1.6, clamp(cEdgeAmt * 0.0012, 0.0, 0.3) * q_env);
    q_c = mix(q_c, q_c * cColor2.rgb * 1.6, clamp(cAmt2 * 0.0006, 0.0, 0.2) * (1.0 - q_env));
    if (cFalloff > 0.01) {
        float q_r = length(cxAspect(q_uv - cCenter)) * 2.0;
        float q_f = smoothstep(cRadius * 0.004, cRadius * 0.004 + 0.6, q_r);
        q_c = mix(q_c, q_a.rgb, q_f * cFalloff * 0.01);
        q_al = mix(q_al, q_a.a, q_f * cFalloff * 0.01);
    }
    
    { float q_e = eInvert > 0.5 ? 1.0 - q_env : q_env;
      float q_ring = exp(-abs(length(cxAspect(q_uv - cCenter)) * 2.0
                               - eRadius * 0.004) * (30.0 - eSoft * 0.2));
      float q_dots = pow(0.5 + 0.5 * sin(atan(q_uv.y - cCenter.y, q_uv.x - cCenter.x)
                         * float(eCount) + cxTime() * eSpeed * 2.0), 8.0);
      vec3 q_add = eColor.rgb * (q_ring * 0.6 + q_dots * q_ring) * eAmt * 0.004 * q_e;
      int q_em = int(floor(eMode + 0.5));
      if (q_em == 0) q_c = mix(q_c, eColor.rgb, clamp(length(q_add), 0.0, 0.6));
      else if (q_em == 2) q_c = q_c + q_add - q_c * q_add;
      else if (q_em == 3) q_c = mix(q_c, fx_blend(q_c, eColor.rgb, 4.0), clamp(length(q_add), 0.0, 0.6));
      else q_c += q_add;
    }

    // ---- finishing sections ----
    if (xGradeShow > 0.5) {
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGamma, 0.05)));
        q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLift);
        q_c *= vec3(1.0 + xTemp * 0.0016 + xTint * 0.0008, 1.0 - xTint * 0.0012,
                    1.0 - xTemp * 0.0016 + xTint * 0.0008);
        q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast * 0.01) + 0.18;
        q_c = cxSat(max(q_c, vec3(0.0)), 1.0 + xSaturation * 0.01);
        float q_s0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(fx_luma(q_c)), q_c, 1.0 + xVibrance * 0.01 * (1.0 - clamp(q_s0, 0.0, 1.0)));
        if (abs(xHueShift) > 0.01) q_c = cxHue(max(q_c, vec3(0.0)), xHueShift);
    }
    if (xGlowShow > 0.5) {
        if (xGlowAmt > 0.01) {
            vec4 q_g = cxBlur(0, q_uv, xGlowRadius, 0.0);
            float q_k = smoothstep(xGlowThresh * 0.01, xGlowThresh * 0.01 + 0.4, fx_luma(q_g.rgb));
            q_c += q_g.rgb * q_k * xGlowColor.rgb * xGlowAmt * 0.006;
        }
        if (abs(xDetailAmt) > 0.01)
            q_c += (q_a.rgb - cxBlur(0, q_uv, max(xDetailRadius, 0.25), 0.0).rgb) * xDetailAmt * 0.006;
    }
    float q_matte = 1.0;
    if (xMatteShow > 0.5) {
        int q_mm = int(floor(xMatteMode + 0.5));
        if (q_mm == 1) { float q_r = length(cxAspect(q_uv - xMatteCenter)) * 2.0;
            q_matte = 1.0 - smoothstep(xMatteRadius * 0.01 - xMatteFeather * 0.01,
                                       xMatteRadius * 0.01 + xMatteFeather * 0.01, q_r); }
        else if (q_mm == 2) { float q_l = fx_luma(q_a.rgb);
            float q_fe = max(xMatteFeather * 0.005, 0.001);
            q_matte = smoothstep(xMatteLumaLo * 0.01 - q_fe, xMatteLumaLo * 0.01 + q_fe, q_l)
                    * (1.0 - smoothstep(xMatteLumaHi * 0.01 - q_fe, xMatteLumaHi * 0.01 + q_fe, q_l)); }
        else if (q_mm == 3 && xMatteLayer_connected) {
            vec4 q_ml = fx_straight(textureLod(xMatteLayer, q_uv, 0.0));
            q_matte = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(q_ml.rgb)), 0.0, 1.0); }
        if (xMatteInvert > 0.5 && q_mm != 0) q_matte = 1.0 - q_matte;
        q_c = mix(q_a.rgb, q_c, q_matte); q_al = mix(q_a.a, q_al, q_matte);
    }
    if (xAnimShow > 0.5)
        q_c *= 1.0 + xPulseAmt * 0.005 * sin(aurea.time.x * xPulseSpeed * 6.2831853 + float(xSeed));
    if (xOutShow > 0.5) {
        if (xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
        q_c = mix(q_c, fx_blend(q_a.rgb, max(q_c, vec3(0.0)), xBlendMode), xBlendAmt * 0.01);
        q_c = mix(max(q_c, vec3(0.0)), q_a.rgb, xMixOriginal * 0.01);
        q_al = clamp(q_al * xAlphaScale * 0.01 * xOpacity * 0.01, 0.0, 1.0);
        int q_cm = int(floor(xCompareMode + 0.5));
        if (q_cm == 1) { float q_s = step(xComparePos * 0.01, q_uv.x);
                         q_c = mix(q_a.rgb, q_c, q_s); q_al = mix(q_a.a, q_al, q_s); }
        else if (q_cm == 2) { float q_s = smoothstep(xComparePos * 0.01 - 0.002,
                                                     xComparePos * 0.01 + 0.002, q_uv.x);
                              q_c = mix(q_a.rgb, q_c, q_s); q_al = mix(q_a.a, q_al, q_s); }
    }
    return fx_out(vec4(max(q_c, vec3(0.0)), clamp(q_al, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) {
    float q_t = cxT();
    vec4 q_res = cxCore(uv, q_t);
    return cxPost(uv, q_res, q_t);
}
