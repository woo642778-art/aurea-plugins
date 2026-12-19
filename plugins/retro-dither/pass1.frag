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

vec3 yy_finish(vec3 rgb, vec2 uv) {
    if (abs(ccHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + ccHue / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb *= vec3(1.0 + ccTemperature * 0.003, 1.0 - ccTint * 0.002,
                1.0 - ccTemperature * 0.003);
    rgb.r *= 1.0 + ccTint * 0.001;
    rgb.b *= 1.0 + ccTint * 0.001;
    rgb = rgb * (ccGain * 0.01) + (ccLift * 0.01) * (1.0 - clamp(rgb, 0.0, 1.0));
    rgb = pow(max(rgb, vec3(0.0)), vec3(ccGamma));
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, ccSaturation * 0.01);
    rgb = ((rgb - 0.5) * (ccContrast * 0.01) + 0.5) * (ccBrightness * 0.01);
    if (vignetteAmount > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        float d = length((luv - 0.5) * vec2(1.0, aurea.region.w / max(aurea.region.z, 1.0)));
        float vig = smoothstep(vignetteRadius * 0.01,
                               vignetteRadius * 0.01 + vignetteSoftness * 0.01, d);
        rgb = mix(rgb, vignetteColor.rgb, vig * vignetteAmount * 0.01);
    }
    if (grainAmount > 0.01) {
        vec2 gp = floor(fx_px(uv) / max(grainSize, 0.5));
        float gt = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        float gn = fx_hash(gp + vec2(float(seed) * 0.37, gt * 13.73)) - 0.5;
        float gn2 = fx_hash(gp * 1.71 + vec2(gt * 7.31, float(seed) * 0.53)) - 0.5;
        rgb += vec3(gn, gn2, gn * 0.6 + gn2 * 0.4) * grainAmount * 0.0035;
    }
    return max(rgb, vec3(0.0));
}
vec3 yy_blend20(vec3 base, vec3 top, float mode) {
    int m = int(floor(mode + 0.5));
    if (m < 12) return fx_blend(base, top, mode);
    vec3 b = clamp(base, 0.0, 1.0); vec3 t = clamp(top, 0.0, 1.0);
    if (m == 12) return b / max(1.0 - t, vec3(0.001));
    if (m == 13) return 1.0 - (1.0 - b) / max(t, vec3(0.001));
    if (m == 14) return b + 2.0 * t - 1.0;
    if (m == 15) return mix(1.0 - (1.0 - b) / max(2.0 * t, vec3(0.001)),
                            b / max(2.0 * (1.0 - t), vec3(0.001)), step(0.5, t));
    if (m == 16) return mix(min(b, 2.0 * t), max(b, 2.0 * t - 1.0), step(0.5, t));
    if (m == 17) return step(1.0, b + t);
    if (m == 18) return b + t;
    return b / max(t, vec3(0.001));
}
vec4 yy_composite20(vec4 top, vec4 bot, float mode) {
    vec4 t = fx_straight(top); vec4 b = fx_straight(bot);
    vec3 mixed = mix(t.rgb, yy_blend20(b.rgb, t.rgb, mode), b.a);
    float al = t.a + b.a * (1.0 - t.a);
    return vec4(mixed * t.a + b.rgb * b.a * (1.0 - t.a), al);
}
// Recursive Bayer threshold, order 1..4 (2x2..16x16), returns 0..1.
float yy_bayer(vec2 cell, int order) {
    vec2 p = mod(cell, exp2(float(order)));
    float v = 0.0; float scale = 1.0;
    for (int i = 0; i < 4; ++i) {
        if (i >= order) break;
        vec2 bit = mod(floor(p / exp2(float(i))), 2.0);
        float q = bit.x + bit.y * 2.0;
        float r = q < 0.5 ? 0.0 : (q < 1.5 ? 2.0 : (q < 2.5 ? 3.0 : 1.0));
        v += r * scale; scale *= 4.0;
    }
    return (v + 0.5) / exp2(float(order * 2));
}
float yy_seg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * h);
}
int rd_paletteSize(int pal) {
    if (pal == 0) return 16;
    if (pal == 1) return 4;
    if (pal == 2) return 8;
    if (pal == 3) return 16;
    if (pal == 4) return 6;
    if (pal == 5) return 4;
    if (pal == 6) return 16;
    if (pal == 7) return 16;
    if (pal == 8) return 16;
    if (pal == 9) return 16;
    if (pal == 10) return 16;
    if (pal == 11) return 16;
    if (pal == 12) return 8;
    if (pal == 13) return 2;
    if (pal == 14) return 8;
    if (pal == 15) return 8;
    if (pal == 16) return 8;
    if (pal == 17) return 8;
    if (pal == 18) return 8;
    if (pal == 19) return 8;
    return 0;
}
vec3 rd_paletteColor(int pal, int idx) {
    if (pal == 0 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 0 && idx == 1) return vec3(0.0000, 0.0000, 0.6667);
    if (pal == 0 && idx == 2) return vec3(0.0000, 0.6667, 0.0000);
    if (pal == 0 && idx == 3) return vec3(0.0000, 0.6667, 0.6667);
    if (pal == 0 && idx == 4) return vec3(0.6667, 0.0000, 0.0000);
    if (pal == 0 && idx == 5) return vec3(0.6667, 0.0000, 0.6667);
    if (pal == 0 && idx == 6) return vec3(0.6667, 0.3333, 0.0000);
    if (pal == 0 && idx == 7) return vec3(0.6667, 0.6667, 0.6667);
    if (pal == 0 && idx == 8) return vec3(0.3333, 0.3333, 0.3333);
    if (pal == 0 && idx == 9) return vec3(0.3333, 0.3333, 1.0000);
    if (pal == 0 && idx == 10) return vec3(0.3333, 1.0000, 0.3333);
    if (pal == 0 && idx == 11) return vec3(0.3333, 1.0000, 1.0000);
    if (pal == 0 && idx == 12) return vec3(1.0000, 0.3333, 0.3333);
    if (pal == 0 && idx == 13) return vec3(1.0000, 0.3333, 1.0000);
    if (pal == 0 && idx == 14) return vec3(1.0000, 1.0000, 0.3333);
    if (pal == 0 && idx == 15) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 1 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 1 && idx == 1) return vec3(0.3333, 1.0000, 1.0000);
    if (pal == 1 && idx == 2) return vec3(1.0000, 0.3333, 1.0000);
    if (pal == 1 && idx == 3) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 2 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 2 && idx == 1) return vec3(0.0000, 0.0000, 0.8431);
    if (pal == 2 && idx == 2) return vec3(0.8431, 0.0000, 0.0000);
    if (pal == 2 && idx == 3) return vec3(0.8431, 0.0000, 0.8431);
    if (pal == 2 && idx == 4) return vec3(0.0000, 0.8431, 0.0000);
    if (pal == 2 && idx == 5) return vec3(0.0000, 0.8431, 0.8431);
    if (pal == 2 && idx == 6) return vec3(0.8431, 0.8431, 0.0000);
    if (pal == 2 && idx == 7) return vec3(0.8431, 0.8431, 0.8431);
    if (pal == 3 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 3 && idx == 1) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 3 && idx == 2) return vec3(0.5059, 0.2000, 0.2196);
    if (pal == 3 && idx == 3) return vec3(0.4588, 0.8078, 0.7843);
    if (pal == 3 && idx == 4) return vec3(0.5569, 0.2353, 0.5922);
    if (pal == 3 && idx == 5) return vec3(0.3373, 0.6745, 0.3020);
    if (pal == 3 && idx == 6) return vec3(0.1804, 0.1725, 0.6078);
    if (pal == 3 && idx == 7) return vec3(0.9294, 0.9451, 0.4431);
    if (pal == 3 && idx == 8) return vec3(0.5569, 0.3137, 0.1608);
    if (pal == 3 && idx == 9) return vec3(0.3333, 0.2196, 0.0000);
    if (pal == 3 && idx == 10) return vec3(0.7686, 0.4235, 0.4431);
    if (pal == 3 && idx == 11) return vec3(0.2902, 0.2902, 0.2902);
    if (pal == 3 && idx == 12) return vec3(0.4824, 0.4824, 0.4824);
    if (pal == 3 && idx == 13) return vec3(0.6627, 1.0000, 0.6235);
    if (pal == 3 && idx == 14) return vec3(0.4392, 0.4275, 0.9216);
    if (pal == 3 && idx == 15) return vec3(0.6980, 0.6980, 0.6980);
    if (pal == 4 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 4 && idx == 1) return vec3(0.0784, 0.9608, 0.2353);
    if (pal == 4 && idx == 2) return vec3(1.0000, 0.2667, 0.9922);
    if (pal == 4 && idx == 3) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 4 && idx == 4) return vec3(1.0000, 0.4157, 0.2353);
    if (pal == 4 && idx == 5) return vec3(0.0784, 0.8039, 0.9922);
    if (pal == 5 && idx == 0) return vec3(0.0588, 0.2196, 0.0588);
    if (pal == 5 && idx == 1) return vec3(0.1882, 0.3843, 0.1882);
    if (pal == 5 && idx == 2) return vec3(0.5451, 0.6745, 0.0588);
    if (pal == 5 && idx == 3) return vec3(0.6078, 0.7373, 0.0588);
    if (pal == 6 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 6 && idx == 1) return vec3(0.1137, 0.1686, 0.3255);
    if (pal == 6 && idx == 2) return vec3(0.4941, 0.1451, 0.3255);
    if (pal == 6 && idx == 3) return vec3(0.0000, 0.5294, 0.3176);
    if (pal == 6 && idx == 4) return vec3(0.6706, 0.3216, 0.2118);
    if (pal == 6 && idx == 5) return vec3(0.3725, 0.3412, 0.3098);
    if (pal == 6 && idx == 6) return vec3(0.7608, 0.7647, 0.7804);
    if (pal == 6 && idx == 7) return vec3(1.0000, 0.9451, 0.9098);
    if (pal == 6 && idx == 8) return vec3(1.0000, 0.0000, 0.3020);
    if (pal == 6 && idx == 9) return vec3(1.0000, 0.6392, 0.0000);
    if (pal == 6 && idx == 10) return vec3(1.0000, 0.9255, 0.1529);
    if (pal == 6 && idx == 11) return vec3(0.0000, 0.8941, 0.2118);
    if (pal == 6 && idx == 12) return vec3(0.1608, 0.6784, 1.0000);
    if (pal == 6 && idx == 13) return vec3(0.5137, 0.4627, 0.6118);
    if (pal == 6 && idx == 14) return vec3(1.0000, 0.4667, 0.6588);
    if (pal == 6 && idx == 15) return vec3(1.0000, 0.8000, 0.6667);
    if (pal == 7 && idx == 0) return vec3(0.1020, 0.1098, 0.1725);
    if (pal == 7 && idx == 1) return vec3(0.3647, 0.1529, 0.3647);
    if (pal == 7 && idx == 2) return vec3(0.6941, 0.2431, 0.3255);
    if (pal == 7 && idx == 3) return vec3(0.9373, 0.4902, 0.3412);
    if (pal == 7 && idx == 4) return vec3(1.0000, 0.8039, 0.4588);
    if (pal == 7 && idx == 5) return vec3(0.6549, 0.9412, 0.4392);
    if (pal == 7 && idx == 6) return vec3(0.2196, 0.7176, 0.3922);
    if (pal == 7 && idx == 7) return vec3(0.1451, 0.4431, 0.4745);
    if (pal == 7 && idx == 8) return vec3(0.1608, 0.2118, 0.4353);
    if (pal == 7 && idx == 9) return vec3(0.2314, 0.3647, 0.7882);
    if (pal == 7 && idx == 10) return vec3(0.2549, 0.6510, 0.9647);
    if (pal == 7 && idx == 11) return vec3(0.4510, 0.9373, 0.9686);
    if (pal == 7 && idx == 12) return vec3(0.9569, 0.9569, 0.9569);
    if (pal == 7 && idx == 13) return vec3(0.5804, 0.6902, 0.7608);
    if (pal == 7 && idx == 14) return vec3(0.3373, 0.4235, 0.5255);
    if (pal == 7 && idx == 15) return vec3(0.2000, 0.2353, 0.3412);
    if (pal == 8 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 8 && idx == 1) return vec3(0.9882, 0.9882, 0.9882);
    if (pal == 8 && idx == 2) return vec3(0.9725, 0.9725, 0.9725);
    if (pal == 8 && idx == 3) return vec3(0.7373, 0.7373, 0.7373);
    if (pal == 8 && idx == 4) return vec3(0.4863, 0.4863, 0.4863);
    if (pal == 8 && idx == 5) return vec3(0.6431, 0.8941, 0.9882);
    if (pal == 8 && idx == 6) return vec3(0.2353, 0.7373, 0.9882);
    if (pal == 8 && idx == 7) return vec3(0.0000, 0.4706, 0.9725);
    if (pal == 8 && idx == 8) return vec3(0.0000, 0.0000, 0.9882);
    if (pal == 8 && idx == 9) return vec3(0.7216, 0.7216, 0.9725);
    if (pal == 8 && idx == 10) return vec3(0.4078, 0.5333, 0.9882);
    if (pal == 8 && idx == 11) return vec3(0.0000, 0.3451, 0.9725);
    if (pal == 8 && idx == 12) return vec3(0.9725, 0.4706, 0.9725);
    if (pal == 8 && idx == 13) return vec3(0.8471, 0.1569, 0.0000);
    if (pal == 8 && idx == 14) return vec3(0.9882, 0.6275, 0.2667);
    if (pal == 8 && idx == 15) return vec3(0.9882, 0.8784, 0.6588);
    if (pal == 9 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 9 && idx == 1) return vec3(0.0000, 0.0000, 0.6667);
    if (pal == 9 && idx == 2) return vec3(0.0000, 0.6667, 0.0000);
    if (pal == 9 && idx == 3) return vec3(0.0000, 0.6667, 0.6667);
    if (pal == 9 && idx == 4) return vec3(0.6667, 0.0000, 0.0000);
    if (pal == 9 && idx == 5) return vec3(0.6667, 0.0000, 0.6667);
    if (pal == 9 && idx == 6) return vec3(0.6667, 0.6667, 0.0000);
    if (pal == 9 && idx == 7) return vec3(0.6667, 0.6667, 0.6667);
    if (pal == 9 && idx == 8) return vec3(0.3333, 0.3333, 0.3333);
    if (pal == 9 && idx == 9) return vec3(0.3333, 0.3333, 1.0000);
    if (pal == 9 && idx == 10) return vec3(0.3333, 1.0000, 0.3333);
    if (pal == 9 && idx == 11) return vec3(0.3333, 1.0000, 1.0000);
    if (pal == 9 && idx == 12) return vec3(1.0000, 0.3333, 0.3333);
    if (pal == 9 && idx == 13) return vec3(1.0000, 0.3333, 1.0000);
    if (pal == 9 && idx == 14) return vec3(1.0000, 1.0000, 0.3333);
    if (pal == 9 && idx == 15) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 10 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 10 && idx == 1) return vec3(0.4235, 0.4235, 0.4235);
    if (pal == 10 && idx == 2) return vec3(0.5569, 0.5569, 0.5569);
    if (pal == 10 && idx == 3) return vec3(0.6902, 0.6902, 0.6902);
    if (pal == 10 && idx == 4) return vec3(0.8235, 0.8235, 0.8235);
    if (pal == 10 && idx == 5) return vec3(0.9569, 0.9569, 0.9569);
    if (pal == 10 && idx == 6) return vec3(0.4863, 0.2902, 0.0000);
    if (pal == 10 && idx == 7) return vec3(0.6588, 0.3608, 0.0000);
    if (pal == 10 && idx == 8) return vec3(0.8314, 0.5333, 0.0000);
    if (pal == 10 && idx == 9) return vec3(1.0000, 0.7059, 0.0000);
    if (pal == 10 && idx == 10) return vec3(0.0000, 0.2980, 0.4863);
    if (pal == 10 && idx == 11) return vec3(0.0000, 0.4392, 0.6902);
    if (pal == 10 && idx == 12) return vec3(0.0000, 0.5804, 0.8941);
    if (pal == 10 && idx == 13) return vec3(0.0000, 0.7216, 1.0000);
    if (pal == 10 && idx == 14) return vec3(0.3608, 0.0000, 0.4863);
    if (pal == 10 && idx == 15) return vec3(0.6118, 0.0000, 0.8314);
    if (pal == 11 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 11 && idx == 1) return vec3(0.2431, 0.7216, 0.2863);
    if (pal == 11 && idx == 2) return vec3(0.4549, 0.8157, 0.4902);
    if (pal == 11 && idx == 3) return vec3(0.3490, 0.3333, 0.8784);
    if (pal == 11 && idx == 4) return vec3(0.5020, 0.4627, 0.9451);
    if (pal == 11 && idx == 5) return vec3(0.7255, 0.3686, 0.3176);
    if (pal == 11 && idx == 6) return vec3(0.3961, 0.8588, 0.9373);
    if (pal == 11 && idx == 7) return vec3(0.8588, 0.3961, 0.3490);
    if (pal == 11 && idx == 8) return vec3(1.0000, 0.5373, 0.4902);
    if (pal == 11 && idx == 9) return vec3(0.8000, 0.7647, 0.3686);
    if (pal == 11 && idx == 10) return vec3(0.8706, 0.8157, 0.5294);
    if (pal == 11 && idx == 11) return vec3(0.2275, 0.6353, 0.2549);
    if (pal == 11 && idx == 12) return vec3(0.7176, 0.4000, 0.7098);
    if (pal == 11 && idx == 13) return vec3(0.8000, 0.8000, 0.8000);
    if (pal == 11 && idx == 14) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 11 && idx == 15) return vec3(0.1294, 0.1294, 0.1294);
    if (pal == 12 && idx == 0) return vec3(0.0000, 0.3333, 0.6667);
    if (pal == 12 && idx == 1) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 12 && idx == 2) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 12 && idx == 3) return vec3(1.0000, 0.5333, 0.0000);
    if (pal == 12 && idx == 4) return vec3(0.4000, 0.5333, 0.7333);
    if (pal == 12 && idx == 5) return vec3(0.6000, 0.6667, 0.8000);
    if (pal == 12 && idx == 6) return vec3(0.7333, 0.8000, 0.8667);
    if (pal == 12 && idx == 7) return vec3(0.9333, 0.9569, 1.0000);
    if (pal == 13 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 13 && idx == 1) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 14 && idx == 0) return vec3(0.0000, 0.0000, 0.0000);
    if (pal == 14 && idx == 1) return vec3(0.1412, 0.1412, 0.1412);
    if (pal == 14 && idx == 2) return vec3(0.2863, 0.2863, 0.2863);
    if (pal == 14 && idx == 3) return vec3(0.4275, 0.4275, 0.4275);
    if (pal == 14 && idx == 4) return vec3(0.5725, 0.5725, 0.5725);
    if (pal == 14 && idx == 5) return vec3(0.7137, 0.7137, 0.7137);
    if (pal == 14 && idx == 6) return vec3(0.8588, 0.8588, 0.8588);
    if (pal == 14 && idx == 7) return vec3(1.0000, 1.0000, 1.0000);
    if (pal == 15 && idx == 0) return vec3(0.1020, 0.0588, 0.0314);
    if (pal == 15 && idx == 1) return vec3(0.2314, 0.1412, 0.0784);
    if (pal == 15 && idx == 2) return vec3(0.3608, 0.2275, 0.1294);
    if (pal == 15 && idx == 3) return vec3(0.4902, 0.3216, 0.2000);
    if (pal == 15 && idx == 4) return vec3(0.6196, 0.4196, 0.2706);
    if (pal == 15 && idx == 5) return vec3(0.7490, 0.5608, 0.3882);
    if (pal == 15 && idx == 6) return vec3(0.8745, 0.7255, 0.5608);
    if (pal == 15 && idx == 7) return vec3(0.9608, 0.9020, 0.8000);
    if (pal == 16 && idx == 0) return vec3(0.1059, 0.0627, 0.2078);
    if (pal == 16 && idx == 1) return vec3(0.2902, 0.1176, 0.3608);
    if (pal == 16 && idx == 2) return vec3(0.5490, 0.1765, 0.3529);
    if (pal == 16 && idx == 3) return vec3(0.7882, 0.2941, 0.2941);
    if (pal == 16 && idx == 4) return vec3(0.9412, 0.4706, 0.2510);
    if (pal == 16 && idx == 5) return vec3(1.0000, 0.7020, 0.2784);
    if (pal == 16 && idx == 6) return vec3(1.0000, 0.8510, 0.4784);
    if (pal == 16 && idx == 7) return vec3(1.0000, 0.9529, 0.7686);
    if (pal == 17 && idx == 0) return vec3(0.0078, 0.0941, 0.1686);
    if (pal == 17 && idx == 1) return vec3(0.0235, 0.2314, 0.3608);
    if (pal == 17 && idx == 2) return vec3(0.0392, 0.3686, 0.4784);
    if (pal == 17 && idx == 3) return vec3(0.0549, 0.5490, 0.6588);
    if (pal == 17 && idx == 4) return vec3(0.2078, 0.7137, 0.7882);
    if (pal == 17 && idx == 5) return vec3(0.4784, 0.8627, 0.8784);
    if (pal == 17 && idx == 6) return vec3(0.7686, 0.9490, 0.9412);
    if (pal == 17 && idx == 7) return vec3(0.9490, 1.0000, 0.9961);
    if (pal == 18 && idx == 0) return vec3(0.0196, 0.0196, 0.0588);
    if (pal == 18 && idx == 1) return vec3(0.1059, 0.0588, 0.2941);
    if (pal == 18 && idx == 2) return vec3(0.2941, 0.0588, 0.5490);
    if (pal == 18 && idx == 3) return vec3(1.0000, 0.1804, 0.5333);
    if (pal == 18 && idx == 4) return vec3(1.0000, 0.4784, 0.0941);
    if (pal == 18 && idx == 5) return vec3(1.0000, 0.9137, 0.2353);
    if (pal == 18 && idx == 6) return vec3(0.1804, 1.0000, 0.5490);
    if (pal == 18 && idx == 7) return vec3(0.1804, 0.8510, 1.0000);
    if (pal == 19 && idx == 0) return vec3(0.2275, 0.2275, 0.3608);
    if (pal == 19 && idx == 1) return vec3(0.4784, 0.4784, 0.7216);
    if (pal == 19 && idx == 2) return vec3(0.7216, 0.7216, 0.9098);
    if (pal == 19 && idx == 3) return vec3(0.9490, 0.7686, 0.8078);
    if (pal == 19 && idx == 4) return vec3(0.9765, 0.8863, 0.6824);
    if (pal == 19 && idx == 5) return vec3(0.7451, 0.8902, 0.8588);
    if (pal == 19 && idx == 6) return vec3(0.5373, 0.6902, 0.6824);
    if (pal == 19 && idx == 7) return vec3(0.3333, 0.3569, 0.4314);
    return vec3(0.0);
}
vec3 rd_nearest(vec3 srgb, int pal) {
    if ((useExternalPalette > 0.5 || pal >= 21) && externalPalette_connected) {
        vec3 best = vec3(0.0); float bestDist = 1e9;
        int count = int(clamp(floor(externalPaletteColors + 0.5), 2.0, 32.0));
        for (int i = 0; i < 32; ++i) {
            if (i >= count) break;
            vec2 puv = vec2((float(i) + 0.5) / float(count), 0.5);
            vec3 cand = fx_srgb(fx_straight(textureLod(externalPalette, puv, 0.0)).rgb);
            vec3 d = (srgb - cand) * vec3(0.30, 0.59, 0.11);
            float dist = dot(d, d);
            if (dist < bestDist) { bestDist = dist; best = cand; }
        }
        return best;
    }
    if (pal >= 20) {  // Adaptive Levels (and Custom without a layer)
        float levels = clamp(floor(adaptiveLevels + 0.5), 2.0, 6.0);
        return clamp(floor(clamp(srgb, 0.0, 1.0) * (levels - 1.0) + 0.5) /
                     (levels - 1.0), 0.0, 1.0);
    }
    vec3 best = vec3(0.0); float bestDist = 1e9;
    int count = rd_paletteSize(pal);
    for (int i = 0; i < 16; ++i) {
        if (i >= count) break;
        vec3 cand = rd_paletteColor(pal, i);
        // Perceptual weighting (redmean approximation).
        float rMean = (srgb.r + cand.r) * 0.5;
        vec3 d = srgb - cand;
        float dist = d.r * d.r * (2.0 + rMean) + d.g * d.g * 4.0 +
                     d.b * d.b * (3.0 - rMean);
        if (dist < bestDist) { bestDist = dist; best = cand; }
    }
    return best;
}
vec3 rd_prepare(vec3 rgb) {
    vec3 srgb = fx_srgb(rgb);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(srgb);
        hsv.x = fract(hsv.x + hueShift / 360.0);
        srgb = fx_hsv2rgb(hsv);
    }
    float lum = dot(srgb, vec3(0.299, 0.587, 0.114));
    srgb = mix(vec3(lum), srgb, saturation * 0.01);
    srgb = ((srgb - 0.5) * (contrast * 0.01) + 0.5) * (brightness * 0.01);
    srgb = pow(clamp(srgb, 0.0, 1.0), vec3(gamma));
    if (grayscalePre > 0.5)
        srgb = vec3(dot(srgb, vec3(0.299, 0.587, 0.114)));
    if (posterizePre > 0.01) {
        float steps = mix(64.0, 4.0, posterizePre * 0.01);
        srgb = floor(srgb * steps) / steps;
    }
    if (invertColors > 0.5) srgb = 1.0 - srgb;
    return clamp(srgb, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 luv = aurea_layer_uv(uv);
    vec2 workUv = uv;
    if (crtCurvature > 0.01) {
        vec2 c = luv - 0.5;
        float r2 = dot(c, c);
        vec2 curved = 0.5 + c * (1.0 + r2 * crtCurvature * 0.004);
        workUv = fx_uv(curved * aurea.region.zw);
    }
    vec4 src = fx_straight(fx_src(workUv));
    vec2 p = fx_px(workUv);
    float block = 1.0 + floor(downscale + 0.5);
    vec2 cellSize = vec2(block * pixelAspect * 0.01, block);
    vec2 cellId = floor(p / cellSize);
    vec2 cellCenterPx = (cellId + 0.5) * cellSize;
    vec4 cell = fx_straight(fx_src(fx_uv(cellCenterPx)));
    if (edgeSharpen > 0.01) {
        vec4 blurred = fx_blur_src(fx_uv(cellCenterPx), block * 2.0, 16);
        cell.rgb += (cell.rgb - fx_straight(blurred).rgb) * edgeSharpen * 0.01;
    }
    vec3 srgb = rd_prepare(cell.rgb);
    int pal = int(floor(palette + 0.5));
    int method = int(floor(ditherMethod + 0.5));
    float thresh = (threshold - 50.0) * 0.004;
    vec2 patCell = cellId * orderedScale;
    if (abs(patternAngle) > 0.01)
        patCell = fx_rot(cellId, -patternAngle) * orderedScale;
    float offset = 0.0;
    float strength = ditherStrength * 0.01;
    if (method >= 7 && method <= 10) {
        int order = method - 6;
        offset = (yy_bayer(floor(patCell), order) - 0.5) * 0.42 * strength;
    } else if (method == 11) {
        vec2 m = mod(floor(patCell), 4.0);
        float d = length(m - 1.5);
        offset = (clamp(1.0 - d * 0.45, 0.0, 1.0) - 0.5) * 0.5 * strength;
    } else if (method == 12) {
        float ign = fract(52.9829189 * fract(dot(cellId,
                        vec2(0.06711056, 0.00583715))));
        offset = (ign - 0.5) * 0.34 * strength;
    } else if (method == 13) {
        offset = (fx_hash(cellId + float(seed)) - 0.5) * 0.4 * strength;
    } else if (method == 14) {
        vec2 m = fract(p / (cellSize * 2.2)) - 0.5;
        float lum = dot(srgb, vec3(0.299, 0.587, 0.114));
        offset = (length(m) * 1.4 - (1.0 - lum)) * 0.35 * strength;
    } else {
        // Error-diffusion approximation: neighbour quantisation error
        // feedback (true diffusion is sequential; see research doc).
        float dirSign = 1.0;
        if (serpentine > 0.5 && mod(cellId.y, 2.0) > 0.5) dirSign = -1.0;
        vec2 leftPx = cellCenterPx - vec2(cellSize.x * dirSign, 0.0);
        vec2 topPx = cellCenterPx - vec2(0.0, cellSize.y);
        vec3 leftCol = rd_prepare(fx_straight(fx_src(fx_uv(leftPx))).rgb);
        vec3 topCol = rd_prepare(fx_straight(fx_src(fx_uv(topPx))).rgb);
        vec3 leftErr = leftCol - rd_nearest(leftCol, pal);
        vec3 topErr = topCol - rd_nearest(topCol, pal);
        float wLeft = 0.44; float wTop = 0.31;
        if (method == 3) { wLeft = 0.28; wTop = 0.28; }        // Atkinson
        else if (method == 1 || method == 2) { wLeft = 0.30; wTop = 0.22; }
        else if (method == 6) { wLeft = 0.36; wTop = 0.36; }   // Stevenson-Arce
        vec3 err = (leftErr * wLeft + topErr * wTop) *
                   (diffusionStrength * 0.01) * strength;
        srgb = clamp(srgb + err, 0.0, 1.0);
    }
    vec3 quantized = rd_nearest(clamp(srgb + offset + thresh, 0.0, 1.0), pal);
    vec3 rgb = fx_lin(mix(srgb, quantized, paletteMix * 0.01));
    if (chromaticFringe > 0.01) {
        vec2 fr = fx_uv(vec2(chromaticFringe, 0.0));
        float rC = fx_straight(fx_src(workUv + fr)).r;
        float bC = fx_straight(fx_src(workUv - fr)).b;
        rgb.r = mix(rgb.r, rC, 0.35);
        rgb.b = mix(rgb.b, bC, 0.35);
    }
    if (scanlineAmount > 0.01) {
        float scan = 0.5 + 0.5 * sin(p.y / max(scanlinePeriod, 1.0) * 6.28318);
        rgb *= 1.0 - scan * scanlineAmount * 0.005;
    }
    if (crtVignette > 0.01) {
        float d = length(luv - 0.5) * 1.42;
        rgb *= 1.0 - smoothstep(0.55, 1.05, d) * crtVignette * 0.01;
    }
    float alpha = cell.a;
    if (alphaDither > 0.5)
        alpha = step(yy_bayer(cellId, 2), alpha);
    alpha *= textureOpacity * 0.01;
    vec4 result = vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0));
    if (textureOpacity < 99.5)
        result.rgb = mix(src.rgb, result.rgb, textureOpacity * 0.01);
    return fx_out(result);
}
