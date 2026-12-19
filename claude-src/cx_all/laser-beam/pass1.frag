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

float cx_time() { return aurea.time.x; }
int cx_taps() { return 48; }
vec2 cx_edge_uv(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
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
    if (q_m == 5) { float q_mx = max(q_c.r, max(q_c.g, q_c.b)); float q_mn = min(q_c.r, min(q_c.g, q_c.b)); return q_mx - q_mn; }
    return fx_luma(q_c.rgb);
}
vec4 cx_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Edge-preserving smoothing (bilateral over golden disc).
vec4 cx_smooth(vec2 q_uv, float q_radius, float q_range) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_c0 = cx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec4 q_s = cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)));
        float q_d = length(q_s.rgb - q_c0.rgb) + abs(q_s.a - q_c0.a);
        float q_wt = exp(-2.2 * q_t) * exp(-q_d * q_d / max(q_range * q_range, 1e-5));
        q_sum += q_s * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Sobel edge magnitude (luma) at px offset scale.
float cx_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(cx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(cx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(cx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(cx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(cx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(cx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    float q_gx = (q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl);
    float q_gy = (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr);
    return length(vec2(q_gx, q_gy));
}
vec2 cx_grad(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_x = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb) - fx_luma(cx_src(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_y = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb) - fx_luma(cx_src(q_uv - vec2(0.0, q_e.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 cx_posterize(vec3 q_c, float q_levels) {
    float q_n = max(q_levels, 2.0);
    return floor(clamp(q_c, 0.0, 1.0) * (q_n - 1.0) + 0.5) / (q_n - 1.0);
}
float cx_grain(vec2 q_uv, float q_size, float q_frame) {
    vec2 q_p = floor(fx_px(q_uv) / max(q_size, 0.5));
    return fx_hash(q_p + vec2(seed * 17.31 + q_frame * 91.7, seed * 3.97 - q_frame * 57.3)) * 2.0 - 1.0;
}
vec4 cx_finish(vec2 q_uv, vec4 q_col) {
    vec4 q_orig = cx_straight(q_uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}


float cx_seg_dist(vec2 p, vec2 a, vec2 b, out float along) {
    vec2 pa = p - a; vec2 ba = b - a;
    along = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * along);
}
vec3 cx_beam(vec2 uv, vec2 a, vec2 b, vec3 color, float t) {
    vec2 px = fx_px(uv); vec2 apx = fx_px(a); vec2 bpx = fx_px(b);
    float along;
    float dist = cx_seg_dist(px, apx, bpx, along);
    float taper = mix(1.0 - taperStart / 130.0, 1.0 - taperEnd / 130.0, along);
    float noise = 1.0 + (fx_noise(vec2(along * 2600.0 / max(noiseScale, 4.0), t * 7.0 + seed)) - 0.5) * (beamNoise / 100.0) * 1.6;
    float w = max(beamWidth * taper * noise, 0.3);
    float core = exp(-pow(dist / w, 2.0) * 2.4);
    float glow = exp(-pow(dist / max(glowWidth * taper, 1.0), 2.0) * mix(0.8, 3.2, falloff / 100.0));
    float scatter = exp(-dist / max(glowWidth * 3.2, 1.0)) * (atmosphere / 100.0);
    vec3 col = color * (glow * (glowAmt / 100.0) + scatter * 0.55);
    col += mix(color, coreColor.rgb, coreAmt / 100.0) * core * 1.9;
    float impact = exp(-pow(length(px - bpx) / max(impactSize, 1.0), 2.0) * 2.0);
    col += mix(color, coreColor.rgb, 0.65) * impact * (impactAmt / 100.0) * 1.5;
    float source = exp(-pow(length(px - apx) / max(impactSize * 0.7, 1.0), 2.0) * 2.0);
    col += color * source * (sourceAmt / 100.0);
    // Impact star streaks.
    vec2 rel = px - bpx;
    float streak = exp(-abs(rel.y) * 0.16) * exp(-abs(rel.x) / max(impactSize * 2.6, 1.0))
                 + exp(-abs(rel.x) * 0.16) * exp(-abs(rel.y) / max(impactSize * 2.6, 1.0));
    col += color * streak * (impactAmt / 100.0) * 0.55;
    return col * (intensity / 100.0);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 1.3;
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.4 * sin(t * pulseSpeed * 6.2831853);
    vec3 beam = cx_beam(uv, startPoint, endPoint, beamColor.rgb, t) * flick * pulse;
    if (sparkAmt > 0.01) {
        vec2 px = fx_px(uv);
        vec2 ep = fx_px(endPoint);
        vec2 rel = px - ep;
        vec2 cell = floor((rel + vec2(0.0, t * sparkSpeed * 130.0)) / max(sparkSize * 3.0, 1.0));
        float spark = step(1.0 - sparkAmt / 100.0 * 0.09, fx_hash(cell + seed));
        float sparkMask = spark * exp(-length(rel) / max(impactSize * 2.4, 1.0));
        beam += mix(beamColor.rgb, vec3(1.0, 0.75, 0.3), 0.55) * sparkMask * 2.4;
    }
    if (smokeOn > 0.5 && smokeAmt > 0.01) {
        float smoke = fx_fbm(fx_px(uv) / max(smokeScale, 8.0) + vec2(smokeSeed * 0.37, t * (0.22 + smokeSpeed * 0.05)), 4);
        float beamNear = clamp(fx_luma(beam) * 1.4, 0.0, 1.0);
        beam += beamColor.rgb * smoothstep(0.45, 0.85, smoke) * beamNear * (smokeAmt / 100.0) * 0.7;
    }
    vec3 col = fx_blend(src.rgb * (sourceOpacity / 100.0), clamp(src.rgb + beam, 0.0, 3.5), blendMode);
    col = mix(src.rgb, col, blendAmt / 100.0);
    float alpha = max(src.a, clamp(fx_luma(beam) * 1.6, 0.0, 1.0));
    if (beamOnly > 0.5) { col = beam; alpha = clamp(fx_luma(beam) * 1.7, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}
vec4 v3_core_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }

// ---- v3: original BCC controls + functional extensions ----
#define x3MatteGain (100.0)
#define x3ShapeCenter (vec2(0.5))
#define x3ShapeWidth (200.0)
#define x3ShapeHeight (200.0)
#define x3ShapeFeather (20.0)
#define x3Shadows (0.0)
#define x3Highlights (0.0)
#define x3Vibrance (0.0)
#define x3Temp (0.0)
#define x3Tint (0.0)
#define x3MonoAmt (0.0)
#define x3HslRedSat (0.0)
#define x3HslYellowSat (0.0)
#define x3HslGreenSat (0.0)
#define x3HslCyanSat (0.0)
#define x3HslBlueSat (0.0)
#define x3HslMagentaSat (0.0)
#define x3SharpenThresh (0.0)
#define x3SoftBlur (0.0)
#define x3SoftRadius (8.0)
#define x3CaAmt (0.0)
#define x3CaAngle (0.0)
#define x3GlowThresh (0.55)
#define x3XfAnchor (vec2(0.5))
#define x3XfSkewX (0.0)
#define x3XfSkewY (0.0)
#define x3XfOpacity (100.0)
#define x3PulsePhase (0.0)
#define x3HueCycle (0.0)
#define x3StrobeAmt (0.0)
#define x3StrobeSpeed (6.0)
#define x3DriftX (0.0)
#define x3DriftY (0.0)
#define x3QuantLevels (32.0)
#define x3AlphaGamma (1.0)
#define x3BlackPt (0.0)
#define x3WhitePt (1.0)
// ---- v3 extension sections (neutral defaults; toggles gate the work) ----
vec3 v3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 v3_hue(vec3 q_c, float q_deg) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0);
    return fx_hsv2rgb(q_h);
}
float v3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_luma(q_c.rgb);
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 7) return fx_rgb2hsv(max(q_c.rgb, vec3(0.0))).x;
    return 1.0;
}
vec2 v3_ext_uv(vec2 q_uv) {
    vec2 q_p = q_uv;
    if (x3ShowAnim > 0.5) q_p -= fx_uv(vec2(x3DriftX, x3DriftY) * aurea.time.x);
    if (x3ShowXform > 0.5) {
        vec2 q_d = q_p - x3XfAnchor;
        float q_ca = cos(-x3XfRotate); float q_sa = sin(-x3XfRotate);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x -= q_d.y * x3XfSkewX * 0.01; q_d.y -= q_d.x * x3XfSkewY * 0.01;
        q_d /= max(vec2(x3XfScaleX, x3XfScaleY) * 0.01, vec2(0.01)) * sign(vec2(x3XfScaleX, x3XfScaleY) + vec2(0.0001));
        q_p = x3XfAnchor + q_d - (x3XfOffset - vec2(0.5));
    }
    return q_p;
}
vec3 v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float v3_matte(vec2 q_uv, vec4 q_src) {
    float q_m = 1.0;
    if (x3MatteMode > 0.5) {
        float q_v = v3_chan(q_src, x3MatteMode);
        if (abs(x3MatteChoke) > 0.01 || x3MatteBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(abs(x3MatteChoke), x3MatteBlur), 16));
            q_v = mix(q_v, v3_chan(q_b, x3MatteMode), 0.75);
            q_v += x3MatteChoke * 0.004;
        }
        float q_s = max(x3MatteSoft * 0.01, 0.001);
        q_m = smoothstep(x3MatteThresh * 0.01 - q_s, x3MatteThresh * 0.01 + q_s, q_v);
        if (x3MatteInvert > 0.5) q_m = 1.0 - q_m;
        q_m = clamp(q_m * x3MatteGain * 0.01, 0.0, 1.0);
    }
    vec2 q_d = (q_uv - x3ShapeCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_r = vec2(x3ShapeWidth, x3ShapeHeight) * 0.005;
    float q_e = length(q_d / max(q_r, vec2(0.001)));
    float q_sh = 1.0 - smoothstep(1.0 - x3ShapeFeather * 0.01, 1.0, q_e);
    return clamp(q_m * q_sh, 0.0, 1.0);
}
vec4 v3_ext_apply(vec4 q_res, vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (x3ShowGrade > 0.5) {
        float q_l = fx_luma(q_c);
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0) / max(vec3(x3GammaR, x3GammaG, x3GammaB), vec3(0.05)));
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB)
            + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = v3_sat(q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Temp * 0.0016 + x3Tint * 0.0008, 1.0 - x3Tint * 0.0012,
                    1.0 - x3Temp * 0.0016 + x3Tint * 0.0008);
        q_c = mix(q_c, vec3(fx_luma(q_c)), x3MonoAmt * 0.01);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat);
        q_c = v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat);
        q_c = v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat);
        q_c = v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat);
        q_c = v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat);
        q_c = v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            float q_rad = x3SoftBlur > 0.01 ? x3SoftRadius : x3SharpenRadius;
            vec3 q_b = fx_straight(fx_blur_src(q_uv, q_rad, 20)).rgb;
            vec3 q_diff = q_src.rgb - q_b;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b, x3SoftBlur * 0.01);
        }
        if (x3CaAmt > 0.01) {
            vec2 q_off = fx_dir(x3CaAngle) * fx_uv(vec2(x3CaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt * 0.003, 0.0, 1.0));
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowAnim > 0.5) {
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853 + radians(x3PulsePhase));
        if (abs(x3HueCycle) > 0.01) q_c = v3_hue(q_c, x3HueCycle * aurea.time.x);
        if (x3StrobeAmt > 0.01) {
            float q_st = step(0.5, fract(aurea.time.x * x3StrobeSpeed));
            q_c *= 1.0 - x3StrobeAmt * 0.01 * q_st;
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMatte > 0.5) {
        float q_m = v3_matte(q_uv, q_src);
        q_c = mix(q_src.rgb, q_c, q_m);
        q_a = mix(q_src.a, q_a, q_m);
    }
    if (x3ShowXform > 0.5) {
        q_c = mix(q_src.rgb, q_c, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
        q_a = mix(q_src.a, q_a, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
    }
    if (x3ShowOutput > 0.5) {
        q_c = clamp((q_c - x3BlackPt) / max(x3WhitePt - x3BlackPt, 0.001), 0.0, 4.0);
        if (x3QuantMix > 0.01) {
            vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * x3QuantLevels) / max(x3QuantLevels - 1.0, 1.0);
            q_c = mix(q_c, q_q, x3QuantMix * 0.01);
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        int q_vm = int(floor(x3ViewMode + 0.5));
        if (q_vm == 1) { float q_m = v3_matte(q_uv, q_src); q_c = vec3(q_m); q_a = 1.0; }
        else if (q_vm == 2) { q_c = vec3(q_a); q_a = 1.0; }
        else if (q_vm == 3) { q_c = vec3(fx_luma(q_c)); q_a = 1.0; }
        else if (q_vm == 4) {
            vec2 q_cell = floor(fx_px(q_uv) / 12.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0) * 0.35 + 0.45;
            q_c = mix(vec3(q_chk), q_c, q_a); q_a = 1.0;
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}

vec3 v3o_beam(vec2 q_uv, vec2 q_pos, vec2 q_tgt, vec3 q_color, float q_inten,
              float q_w0, float q_w1, float q_glow, float q_len, float q_z) {
    vec2 q_p = fx_px(q_uv);
    vec2 q_a = fx_px(q_pos);
    vec2 q_b = q_a + (fx_px(q_tgt) - q_a) * clamp(q_len * 0.01, 0.0, 2.0);
    vec2 q_ab = q_b - q_a;
    float q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1.0), 0.0, 1.0);
    float q_d = length(q_p - (q_a + q_ab * q_t));
    float q_zs = clamp(1.0 - q_z * 0.0006, 0.3, 2.5);
    float q_w = mix(q_w0, q_w1, q_t) * q_zs;
    float q_core = exp(-q_d * q_d / max(q_w * q_w, 0.05));
    float q_halo = exp(-q_d / max(q_w * 6.0, 1.0)) * q_glow * 0.01;
    return (q_color * (q_core * 1.6 + q_halo) + vec3(q_core * 0.85)) * q_inten * 0.01 * q_zs;
}
float v3o_strobe(float q_on, float q_amt, float q_speed, float q_random, float q_seedv) {
    if (q_on < 0.5) return 1.0;
    float q_sine = 0.5 + 0.5 * sin(aurea.time.x * q_speed * 6.2831853 + q_seedv);
    float q_rand = fx_hash(vec2(floor(aurea.time.x * max(q_speed, 0.1)), q_seedv * 7.7));
    float q_f = mix(q_sine, q_rand, q_random * 0.01);
    return 1.0 - q_amt * 0.01 * q_f;
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    bool q_cam = abs(camZoom - 100.0) > 0.01 || length(camPosXY - vec2(0.5)) > 0.001
        || abs(camPosZ) > 0.01 || abs(camTumble) > 0.001 || abs(camSpin) > 0.001
        || abs(camRotate) > 0.001 || abs(orbitTumble) > 0.001 || abs(orbitSpin) > 0.001
        || abs(orbitRotate) > 0.001 || abs(panDistance) > 0.01 || abs(panAdvance) > 0.01
        || (camOrientation > 0.5 && length(camTargetXY - vec2(0.5)) > 0.001);
    if (q_cam) {
        float q_scale = camZoom * 0.01 * (1.0 + panAdvance * 0.001 + camPosZ * 0.0004 - camTargetZ * 0.0002);
        if (cameraModel > 0.5 && cameraModel < 1.5) q_scale *= 100.0 / max(orbitRadius, 1.0);
        vec2 q_ctr = camOrientation > 0.5 ? camTargetXY : camPosXY;
        vec2 q_d = q_quv - q_ctr;
        float q_rot = camRotate + orbitRotate;
        float q_ca = cos(-q_rot); float q_sa = sin(-q_rot);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x *= 1.0 + sin(camSpin + orbitSpin) * 0.35;
        q_d.y *= 1.0 + sin(camTumble + orbitTumble) * 0.35;
        vec2 q_cuv = q_ctr + q_d / max(q_scale, 0.02)
                   + fx_uv(vec2(panDistance, 0.0)) * (cameraModel > 1.5 ? 1.0 : 0.25);
        q_res = fx_straight(v3_core_main(q_cuv));
    }
    if (motionBlurOn > 0.5) {
        vec2 q_dir = normalize(fx_px(endPoint) - fx_px(startPoint) + vec2(0.001));
        vec3 q_acc = q_res.rgb; float q_n = 1.0;
        float q_spread = shutterAngle / 360.0 * 26.0
                       * (motionBlurControl > 0.5 ? 0.6 : 1.0);
        for (int q_i = 1; q_i < 8; ++q_i) {
            if (float(q_i) >= samplesPerFrame) break;
            float q_f = (float(q_i) / max(samplesPerFrame, 1.0) - 0.5
                         + shutterPhase / 360.0) * q_spread;
            q_acc += fx_straight(v3_core_main(q_quv + fx_uv(q_dir * q_f))).rgb;
            q_n += 1.0;
        }
        q_res.rgb = q_acc / q_n;
    }
    vec3 q_c = q_res.rgb;
    if (light1On < 0.5 || lightSource > 0.5 || cameraPopup > 0.5) {
        q_c = mix(q_c, q_src.rgb, lightSource > 0.5 || cameraPopup > 0.5 ? 0.85 : 0.96);
    }
    if (lightSource > 0.5 || cameraPopup > 0.5) {
        float q_sel = compSelectLights < 0.5 ? 1.0 : (compSelectLights < 1.5 ? 0.35 : 0.8);
        q_sel *= 1.0 - compNameStartsWith * 0.015;
        q_c += v3o_beam(q_uv, startPoint, endPoint, compColor.rgb, intensity * q_sel,
                        compStartWidth, compEndWidth, compOutsideGlow, compLength, light1PosZ)
             * v3o_strobe(compStrobeOn, compStrobeAmount, compStrobeSpeed,
                          compStrobeRandom, compStrobeSeed);
    }
    if (light1On > 0.5 && (abs(light1Length - 100.0) > 0.01 || abs(light1PosZ) > 0.01
        || abs(light1TargetZ) > 0.01)) {
        vec3 q_extra = v3o_beam(q_uv, startPoint, endPoint, beamColor.rgb, intensity * 0.7,
            beamWidth, beamWidth * taperEnd * 0.02, glowAmt, light1Length,
            mix(light1PosZ, light1TargetZ, 0.5));
        q_c = mix(q_c, q_src.rgb + q_extra, 0.55);
    }
    float q_s1 = v3o_strobe(light1StrobeOn, flickerAmt, flickerSpeed,
                            light1StrobeRandom, light1StrobeSeed);
    if (light1StrobeOn > 0.5 && light1StrobeRandom > 0.01)
        q_c = q_src.rgb + (q_c - q_src.rgb) * q_s1;
    if (light2On > 0.5)
        q_c += v3o_beam(q_uv, light2PosXY, light2TargetXY, light2Color.rgb, light2Intensity,
                light2StartWidth, light2EndWidth, light2OutsideGlow, light2Length, mix(light2PosZ, light2TargetZ, 0.5))
             * v3o_strobe(light2StrobeOn, light2StrobeAmount, light2StrobeSpeed,
                          light2StrobeRandom, light2StrobeSeed);
    if (light3On > 0.5)
        q_c += v3o_beam(q_uv, light3PosXY, light3TargetXY, light3Color.rgb, light3Intensity,
                light3StartWidth, light3EndWidth, light3OutsideGlow, light3Length, mix(light3PosZ, light3TargetZ, 0.5))
             * v3o_strobe(light3StrobeOn, light3StrobeAmount, light3StrobeSpeed,
                          light3StrobeRandom, light3StrobeSeed);
    if (useTargetLayer > 0.5 && targetLayerMap_connected) {
        vec4 q_tg = fx_straight(textureLod(targetLayerMap, q_uv, 0.0));
        float q_hit = clamp(q_tg.a * (0.4 + fx_luma(q_tg.rgb)), 0.0, 1.0);
        q_c += beamColor.rgb * q_hit * intensity * 0.006;
        q_res.a = max(q_res.a, q_hit * 0.6);
    }
    if (abs(tipSharpness - 50.0) > 0.01) {
        vec2 q_dir = normalize(endPoint - startPoint + vec2(0.001));
        float q_beyond = dot(q_uv - endPoint, q_dir);
        float q_tip = smoothstep(0.0, 0.25, q_beyond) * (tipSharpness - 50.0) * 0.01;
        q_c = q_src.rgb + (q_c - q_src.rgb) * (1.0 - clamp(q_tip, -0.5, 0.9));
    }
    q_c = q_src.rgb + (q_c - q_src.rgb) * masterIntensity * 0.01;
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}

vec4 aurea_main(vec2 uv) {
    float _showExtControls = showExtControls;
    vec2 quv = v3_ext_uv(uv);
    vec4 res = fx_straight(v3_core_main(quv));
    res = v3_orig(res, uv, quv);
    res = v3_ext_apply(res, uv);
    return fx_out(res);
}
