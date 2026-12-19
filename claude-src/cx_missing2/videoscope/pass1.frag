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


// ---- cx_missing2 b2 grading helpers (own maths, display space) ----
float g2_lum(vec3 c) { return dot(clamp(c, 0.0, 4.0), vec3(0.2126, 0.7152, 0.0722)); }
vec3 g2_sat(vec3 c, float a) { float l = g2_lum(c); return max(mix(vec3(l), c, a), vec3(0.0)); }
vec3 g2_vib(vec3 c, float a) {
    float mx = max(c.r, max(c.g, c.b)); float mn = min(c.r, min(c.g, c.b));
    return g2_sat(c, 1.0 + a * (1.0 - clamp(mx - mn, 0.0, 1.0)));
}
vec3 g2_con(vec3 c, float amt, float pivot) {
    float k = amt >= 0.0 ? 1.0 + amt : 1.0 / (1.0 - amt * 0.9);
    return max((c - pivot) * k + pivot, vec3(0.0));
}
vec3 g2_temp(vec3 c, float t, float tint) {
    c.r *= 1.0 + t * 0.35; c.b *= 1.0 - t * 0.35;
    c.g *= 1.0 + tint * 0.22; c.r *= 1.0 - tint * 0.11; c.b *= 1.0 - tint * 0.11;
    return max(c, vec3(0.0));
}
vec3 g2_lgg(vec3 c, vec3 lift, vec3 gamma, vec3 gain) {
    c = pow(max(c, vec3(0.0)), 1.0 / max(gamma, vec3(0.05)));
    return max(c * gain + lift * (1.0 - clamp(c, 0.0, 1.0)), vec3(0.0));
}
float g2_scurve(float x, float amt, float pivot) {
    if (amt >= 0.0) {
        float s = x < pivot ? pivot * pow(clamp(x / max(pivot, 0.001), 0.0, 2.0), 1.0 + amt)
                            : 1.0 - (1.0 - pivot) * pow(clamp((1.0 - x) / max(1.0 - pivot, 0.001), 0.0, 1.0), 1.0 + amt);
        return mix(x, s, clamp(amt, 0.0, 1.0));
    }
    return pivot + (x - pivot) * (1.0 + amt * 0.7);
}
vec3 g2_curve(vec3 c, float shadows, float mids, float highs, float pivot) {
    vec3 o = c;
    float l = g2_lum(c);
    float ws = pow(1.0 - clamp(l, 0.0, 1.0), 2.0);
    float wh = pow(clamp(l, 0.0, 1.0), 2.0);
    float wm = clamp(1.0 - ws - wh, 0.0, 1.0);
    float shift = (shadows * ws + mids * wm + highs * wh) * 0.25;
    o = c * (1.0 + shift / max(l, 0.05) * 0.5) + shift * 0.5;
    o.r = g2_scurve(clamp(o.r, 0.0, 1.5), 0.0, pivot);
    return max(o, vec3(0.0));
}
vec3 g2_split(vec3 c, vec3 shCol, vec3 hiCol, float balance, float amt) {
    float l = clamp(g2_lum(c), 0.0, 1.0);
    float ws = pow(1.0 - l, 1.6) * clamp(1.0 - balance, 0.0, 2.0);
    float wh = pow(l, 1.6) * clamp(1.0 + balance, 0.0, 2.0);
    vec3 tint = shCol * ws + hiCol * wh;
    return max(mix(c, c * (0.35 + tint * 1.3), clamp(amt, 0.0, 1.0)), vec3(0.0));
}
vec3 g2_kelvin(float k) {
    float t = clamp(k, 1000.0, 12000.0) / 100.0;
    float r = t <= 66.0 ? 1.0 : clamp(1.2929 * pow(t - 60.0, -0.1332), 0.0, 1.0);
    float g = t <= 66.0 ? clamp(0.3901 * log(max(t, 1.0)) - 0.6318, 0.0, 1.0)
                        : clamp(1.1299 * pow(t - 60.0, -0.0755), 0.0, 1.0);
    float b = t >= 66.0 ? 1.0 : (t <= 19.0 ? 0.0 : clamp(0.5432 * log(max(t - 10.0, 1.0)) - 1.1963, 0.0, 1.0));
    return vec3(r, g, b);
}
vec3 g2_hue(vec3 c, float deg) {
    vec3 h = fx_rgb2hsv(max(c, vec3(0.0)));
    h.x = fract(h.x + deg / 360.0);
    return fx_hsv2rgb(h);
}
float g2_hue_w(float hueDeg, float center, float width) {
    float d = abs(mod(hueDeg - center + 180.0, 360.0) - 180.0);
    float w = clamp(1.0 - d / max(width, 1.0), 0.0, 1.0);
    return w * w * (3.0 - 2.0 * w);
}
vec3 g2_film(vec3 c, float toe, float shoulder, float gamma) {
    c = pow(max(c, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    vec3 t = c / (c + toe + 0.18) * (1.0 + toe + 0.18);
    vec3 s = 1.0 - exp(-c * (1.0 + shoulder));
    return max(mix(t, s, 0.5), vec3(0.0));
}
vec3 g2_softclip(vec3 c, float knee) {
    vec3 x = max(c, vec3(0.0));
    return mix(x, x / (1.0 + max(x - knee, vec3(0.0))), step(vec3(knee), x));
}
float g2_range_w(float l, float lo, float hi, float soft) {
    float s = max(soft, 0.001);
    return smoothstep(lo - s, lo + s, l) * (1.0 - smoothstep(hi - s, hi + s, l));
}
vec4 g2_finish(vec3 disp, vec4 orig, float mixOrig) {
    vec3 lin = fx_lin(clamp(disp, 0.0, 4.0));
    float mo = clamp(mixOrig, 0.0, 1.0);
    return vec4(mix(lin, orig.rgb, mo), orig.a);
}
float g2_chan(vec3 c, int ch) {
    if (ch == 1) return c.r; if (ch == 2) return c.g; if (ch == 3) return c.b;
    return g2_lum(c);
}
vec3 g2_wave(vec2 p, int ch, vec3 tint) {
    float level = 1.0 - p.y;
    float acc = 0.0;
    for (int i = 0; i < 40; ++i) {
        float fy = (float(i) + 0.5) / 40.0;
        vec3 s = fx_srgb(fx_straight(textureLod(aurea_source, vec2(p.x, fy), 0.0)).rgb) * (inputGain / 100.0);
        float v = g2_chan(s, ch);
        float d = abs(v - level);
        acc += exp(-d * d * 900.0 / max(traceThickness / 50.0, 0.2));
    }
    return tint * clamp(acc * 0.55, 0.0, 1.5);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    vec3 c = fx_srgb(orig.rgb);
    vec3 base = showOriginal > 0.5 ? c * (1.0 - originalDim / 100.0) : vec3(0.0);
    float size = scopeSize / 100.0;
    vec2 halfExt = vec2(size * 0.5, size * 0.32);
    int mode = int(floor(scopeMode + 0.5));
    vec3 outc = base;
    for (int panel = 0; panel < 2; ++panel) {
        if (panel == 1 && mode != 4) break;
        vec2 center = scopePosition;
        if (mode == 4) center.x += panel == 0 ? -size * 0.27 : size * 0.27;
        vec2 p = (uv - (center - halfExt)) / (halfExt * 2.0);
        if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0) continue;
        vec3 scope = fx_srgb(backgroundColor.rgb);
        float border = step(min(min(p.x, 1.0 - p.x), min(p.y, 1.0 - p.y)), 0.006);
        int effMode = mode == 4 ? (panel == 0 ? 0 : 2) : mode;
        if (showGrid > 0.5) {
            vec2 g = abs(fract(p * vec2(8.0, 5.0)) - 0.5);
            float line = smoothstep(0.48, 0.5, max(g.x, g.y));
            scope += vec3(0.35) * line * gridOpacity / 100.0;
            if (showGraticule > 0.5) {
                float safe = step(abs(p.y - 0.1), 0.004) + step(abs(p.y - 0.9), 0.004);
                scope += vec3(0.5, 0.2, 0.2) * safe * gridOpacity / 100.0;
            }
        }
        vec3 tint = fx_srgb(traceColor.rgb);
        if (effMode == 0) {
            int ch = int(floor(waveformChannel + 0.5));
            if (ch == 4) {
                scope += g2_wave(p, 1, vec3(1.0, 0.25, 0.25));
                scope += g2_wave(p, 2, vec3(0.25, 1.0, 0.35));
                scope += g2_wave(p, 3, vec3(0.3, 0.45, 1.0));
            } else scope += g2_wave(p, ch, colorTrace > 0.5 ? tint : vec3(0.9));
        } else if (effMode == 1) {
            int third = int(clamp(p.x * 3.0, 0.0, 2.99));
            vec2 pp = vec2(fract(p.x * 3.0), p.y);
            vec3 tc = third == 0 ? vec3(1.0, 0.3, 0.3) : third == 1 ? vec3(0.3, 1.0, 0.4) : vec3(0.35, 0.5, 1.0);
            scope += g2_wave(pp, third + 1, colorTrace > 0.5 ? tc : tint);
            scope += vec3(0.4) * step(abs(fract(p.x * 3.0)), 0.01);
        } else if (effMode == 2) {
            vec2 q = (p - 0.5) * 2.0;
            q.x *= halfExt.x / max(halfExt.y, 0.001);
            float r = length(q);
            scope += vec3(0.3) * smoothstep(0.02, 0.0, abs(r - 0.75)) * gridOpacity / 100.0;
            scope += vec3(0.3) * smoothstep(0.02, 0.0, abs(r - 0.38)) * gridOpacity / 100.0;
            if (skinToneLine > 0.5) {
                float dLine = abs(q.x * 0.81 + q.y * 0.59);
                scope += vec3(0.9, 0.6, 0.3) * smoothstep(0.012, 0.0, dLine) * step(0.0, -q.y) * 0.7;
            }
            float acc = 0.0; vec3 accCol = vec3(0.0);
            for (int i = 0; i < 12; ++i) for (int j = 0; j < 12; ++j) {
                vec3 s = fx_srgb(fx_straight(textureLod(aurea_source,
                    vec2((float(i)+0.5)/12.0, (float(j)+0.5)/12.0), 0.0)).rgb) * (inputGain / 100.0);
                float cb = (s.b - g2_lum(s)) * 1.4 * vectorZoom / 100.0;
                float cr = (s.r - g2_lum(s)) * 1.4 * vectorZoom / 100.0;
                vec2 sp = vec2(cb, -cr);
                float d = length(q - sp);
                float wgt = exp(-d * d * 260.0 / max(traceThickness / 50.0, 0.2));
                acc += wgt; accCol += s * wgt;
            }
            vec3 trace = colorTrace > 0.5 && acc > 0.01 ? accCol / acc * 1.6 : tint;
            scope += trace * clamp(acc * 0.8, 0.0, 1.5);
        } else {
            float bin = p.x;
            float count = 0.0;
            for (int i = 0; i < 12; ++i) for (int j = 0; j < 12; ++j) {
                vec3 s = fx_srgb(fx_straight(textureLod(aurea_source,
                    vec2((float(i)+0.5)/12.0, (float(j)+0.5)/12.0), 0.0)).rgb) * (inputGain / 100.0);
                float dd = (g2_lum(s) - bin) * 14.0;
                count += exp(-dd * dd);
            }
            float h = clamp(count / 22.0, 0.0, 1.0);
            float bar = step(1.0 - p.y, h);
            scope += (colorTrace > 0.5 ? mix(vec3(0.2,0.3,0.9), vec3(0.95,0.85,0.4), bin) : tint) * bar * 0.85;
        }
        scope += vec3(0.55) * border;
        scope *= scopeBrightness / 100.0;
        float a = clamp(scopeOpacity / 100.0, 0.0, 1.0) * clamp(backgroundOpacity / 100.0 + 0.35, 0.0, 1.0);
        outc = mix(outc, scope, a);
    }
    return g2_finish(max(outc, vec3(0.0)), orig, mixOriginal / 100.0);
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
