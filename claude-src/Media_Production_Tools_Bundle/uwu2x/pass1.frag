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

vec4 cs_restore(vec2 uv, float denAmt, float debAmt, float dbaAmt, float shrAmt, float upsAmt) {
    vec4 src = fx_src(uv);
    vec4 s = fx_straight(src);
    float lum = fx_luma(s.rgb);
    // edge-aware smoothing: bilateral-ish 12 taps
    vec4 acc = vec4(0.0); float wsum = 0.0;
    float rad = 1.0 + denAmt * 3.0 + dbaAmt * debandRadius * 0.15 + detailRadius * 0.3;
    for (int i = 0; i < 16; i++) {
        float a = float(i) * 2.39996;
        float r = rad * sqrt((float(i)+0.5)/16.0);
        vec2 q = uv + fx_uv(vec2(cos(a), sin(a)) * r);
        vec4 t = fx_straight(fx_src(q));
        float dl = fx_luma(t.rgb) - lum;
        float w = exp(-dl*dl / (0.004 + edgeProtect/100.0*0.05 + edgeAdapt/100.0*0.03)) * exp(-r*r/(rad*rad+0.01));
        acc += t * w; wsum += w;
    }
    vec4 smoothC = acc / max(wsum, 0.001);
    float flatAmt = 1.0 - clamp(abs(lum - fx_luma(smoothC.rgb)) * 6.0, 0.0, 1.0);
    vec3 rgb = mix(s.rgb, smoothC.rgb, clamp(denAmt * (0.35 + flatSmooth/100.0*flatAmt), 0.0, 1.0));
    // deblock: blend toward block-grid smoothed version near block borders
    vec2 bp = fract(fx_px(uv) / max(blockSize,1.0));
    float border = smoothstep(0.0,0.18,min(min(bp.x,1.0-bp.x),min(bp.y,1.0-bp.y)));
    rgb = mix(mix(rgb, smoothC.rgb, debAmt*0.8), rgb, border);
    // deband: dither gradients
    float dith = (fx_hash(floor(fx_px(uv)) + seed) - 0.5) / 255.0 * dbaAmt * bandProtect/100.0 * 8.0;
    rgb += dith;
    // detail / sharpen via unsharp against smooth
    vec3 detail = s.rgb - smoothC.rgb;
    rgb += detail * (shrAmt + detailAmt/100.0) * (1.0 - ringReduce/100.0*0.5);
    // line darken: darken where local min is much darker (ink lines)
    float lineMask = clamp(((lum - fx_luma(smoothC.rgb)) * -4.0 + (0.35 - lum)) * (0.6 + lineWidth*0.25), 0.0, 1.0);
    rgb *= 1.0 - lineDarken/100.0 * lineMask * 0.55;
    rgb = mix(rgb, s.rgb, lineThin/100.0 * lineMask * 0.35);
    // halo reduce: pull overshoot toward smooth
    rgb = mix(rgb, clamp(rgb, min(s.rgb,smoothC.rgb)-0.03, max(s.rgb,smoothC.rgb)+0.03), haloReduce/100.0);
    // chroma cleanup + color protect
    float g = fx_luma(rgb);
    rgb = mix(vec3(g) + (rgb-vec3(g))*(1.0-chromaClean/100.0*0.4), rgb, colorProtect/100.0);
    vec3 hsv = fx_rgb2hsv(max(rgb,vec3(0.0)));
    hsv.y = clamp(hsv.y*(1.0+satBoost/100.0),0.0,1.0); rgb = fx_hsv2rgb(hsv);
    rgb = (rgb-0.18)*(1.0+contrastFix/100.0)+0.18;
    rgb = pow(max(rgb,vec3(0.0)), vec3(1.0/max(gammaFix,0.05)));
    if (grainKeep > 0.01) rgb += (s.rgb - smoothC.rgb) * grainKeep/100.0 * 0.6;
    rgb = mix(rgb, smoothC.rgb, temporal/100.0*0.35);
    vec4 outc = fx_out(vec4(rgb, s.a));
    outc = mix(src, outc, clamp(mixAmt/100.0,0.0,1.0));
    if (view > 0.5 && view < 1.5 && uv.x > viewSplit/100.0) return src;
    if (view > 1.5 && view < 2.5) return fx_out(vec4(abs(fx_straight(outc).rgb - s.rgb)*4.0, 1.0));
    if (view > 2.5) return fx_out(vec4(vec3(lineMask), 1.0));
    return outc;
}

vec4 aurea_main(vec2 uv) {
    float den = denoiseAmt/100.0 * (noiseLevel/4.0) * 1.6;
    float up = scaleMode * 0.3;
    float styleMul = style < 0.5 ? 1.0 : style < 1.5 ? 0.65 : style < 2.5 ? 0.8 : 1.25;
    vec4 c = cs_restore(uv, clamp(den*styleMul,0.0,1.0), deblock/100.0, deband/100.0, (sharpen+deblur*0.5+lineBoost*0.3)/100.0*(0.5+up)*(0.8+tta*0.15), up);
    vec3 cs = fx_straight(c).rgb;
    float gg = fx_luma(cs);
    cs = mix(cs, vec3(gg)+(cs-vec3(gg))*1.12, flatBoost/100.0*0.35);
    cs = mix(cs, cs*vec3(1.03,0.99,0.97), skinProtect/100.0*0.3);
    c = fx_out(vec4(cs, fx_straight(c).a));
    c = mix(c, fx_src(uv), textProtect/100.0*step(0.85,uv.y)*0.7 + alphaClean/100.0*0.05 + tileBlend/100.0*0.03);
    c.rgb = mix(c.rgb, c.rgb*vec3(1.01,1.0,0.99), colorFix/100.0*0.4);
    return cs_finish(c, uv);
}
