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

vec4 cs_finish(vec4 c, vec2 uv) {
    vec4 s = fx_straight(c);
    vec3 rgb = s.rgb * (1.0 + finBright / 100.0);
    rgb = (rgb - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    hsv.y = clamp(hsv.y * finSat / 100.0, 0.0, 1.0);
    hsv.x = fract(hsv.x + finHue / 360.0);
    rgb = fx_hsv2rgb(hsv);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlow > 0.01) {
        vec4 g = fx_blur_src(uv, finGlowRad, 24);
        rgb += fx_bright(g, 0.35, 0.5).rgb * finGlow / 100.0;
    }
    if (finGrain > 0.01) {
        float n = fx_hash(floor(fx_px(uv) / max(finGrainSize, 0.5)) + fract(aurea.time.x) * 91.7) - 0.5;
        rgb += n * finGrain / 100.0 * 0.35 * s.a;
    }
    vec2 d = uv - 0.5;
    rgb *= 1.0 - finVig / 100.0 * smoothstep(0.25, 0.85, length(d * vec2(1.4, 1.0))) * 0.85;
    vec4 outc = fx_out(vec4(rgb, s.a));
    vec4 orig = fx_src(uv);
    vec4 blended = fx_composite(outc, orig, finBlend);
    return mix(orig, blended, clamp(finMix / 100.0, 0.0, 1.0));
}

float cs_ease(float x) {
    x = clamp(x, 0.0, 1.0);
    if (ease < 0.5) return x;
    if (ease < 1.5) return 1.0 - pow(1.0 - x, 3.0);
    if (ease < 2.5) return x * x * x;
    if (ease < 3.5) return x < 0.5 ? 4.0*x*x*x : 1.0 - pow(-2.0*x + 2.0, 3.0) / 2.0;
    if (ease < 4.5) { float c = 1.70158; float u = x - 1.0; return 1.0 + (c + 1.0) * u*u*u + c * u*u; }
    if (ease < 5.5) return 1.0 - abs(sin(x * 9.42)) * (1.0 - x) * 0.6 - (1.0 - x) * 0.4;
    return 1.0 + pow(2.0, -10.0 * x) * sin((x * 10.0 - 0.75) * 2.094) * step(0.001, x);
}
vec2 cs_map(vec2 uv, float pr) {
    float amt = 1.0 - pr;
    float sc = 1.0 + zoomAmt / 100.0 * pow(amt, scaleCurve);
    vec2 ctr = center + fx_uv(fx_dir(driftAngle * 0.0174533) * centerDrift * amt);
    vec2 rel = (uv - ctr) * vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
    rel = fx_rot(rel, -rotAmt * 0.0174533 * pow(amt, rotCurve));
    rel /= sc;
    rel *= vec2(1.0 / (1.0 + stretchX / 100.0 * amt), 1.0 / (1.0 + stretchY / 100.0 * amt));
    rel.x -= tan(skewX * 0.0174533) * rel.y * amt;
    rel.y -= tan(skewY * 0.0174533) * rel.x * amt;
    rel /= 1.0 + persp / 100.0 * rel.y * amt;
    vec2 q = ctr + rel / vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
    q -= fx_uv(vec2(offsetX, offsetY) * amt);
    float sh = shake * amt * amt;
    q += fx_uv(vec2(sin(aurea.time.x * shakeFreq * 6.28318 + seed), cos(aurea.time.x * shakeFreq * 5.1 + seed * 2.0)) * sh);
    return q;
}
vec4 aurea_main(vec2 uv) {
    float pr = progress / 100.0;
    if (animMode > 0.5) {
        float ph = clamp(aurea.time.x / max(autoDur, 0.01), 0.0, 1.0);
        pr = animMode < 1.5 ? ph : (animMode < 2.5 ? 1.0 - ph : (ph < 0.5 ? ph * 2.0 : 2.0 - ph * 2.0));
    }
    float holdF = hold / 100.0;
    pr = clamp((pr - holdF) / max(1.0 - 2.0 * holdF, 0.01), 0.0, 1.0);
    if (reverse > 0.5) pr = 1.0 - pr;
    float e = cs_ease(pr);
    float amt = 1.0 - e;
    vec4 c = vec4(0.0); float wsum = 0.0;
    int taps = int(quality);
    for (int i = 0; i < 32; i++) {
        if (i >= taps) break;
        float f = taps > 1 ? float(i) / float(taps - 1) - 0.5 : 0.0;
        float pr2 = clamp(e + f * amt * (blurZoom / 220.0 + blurSpin / 160.0), 0.0, 1.0);
        vec2 q = cs_map(uv, pr2);
        q += fx_uv(fx_dir(blurAngle * 0.0174533) * blurDir * amt * f);
        if (edges > 0.5 && edges < 1.5) q = clamp(q, 0.0, 1.0);
        if (edges > 1.5 && edges < 2.5) q = abs(mod(q, 2.0) - 1.0);
        if (edges > 2.5) q = fract(q);
        vec2 split = fx_uv(fx_dir(splitAngle * 0.0174533) * (rgbSplit + chroma) * amt);
        vec4 s;
        s.r = fx_src(q + split).r; s.g = fx_src(q).g; s.b = fx_src(q - split).b; s.a = fx_src(q).a;
        float w = 1.0 - abs(f) * 0.7;
        c += s * w; wsum += w;
    }
    c /= max(wsum, 0.001);
    float flashAmt = flash / 100.0 * exp(-pow((pr * 100.0 - flashAt) / 14.0, 2.0));
    c.rgb = mix(c.rgb, flashColor.rgb * c.a, clamp(flashAmt, 0.0, 1.0));
    c.a *= 1.0 - fade / 100.0 * amt;
    vec2 d = uv - center;
    c.rgb *= 1.0 - vignettePulse / 100.0 * amt * smoothstep(0.2, 0.8, length(d)) * 0.8;
    if (grainBurst > 0.01) c.rgb += (fx_hash(fx_px(uv) + fract(aurea.time.x) * 77.0) - 0.5) * grainBurst / 100.0 * amt * c.a;
    c.rgb += (c.rgb - fx_blur_src(uv, 2.0, 12).rgb) * sharpen / 100.0 * amt;
    if (glowBurst > 0.01) c.rgb += fx_bright(fx_blur_src(uv, 30.0, 16), 0.4, 0.5).rgb * glowBurst / 100.0 * amt;
    return cs_finish(c, uv);
}
