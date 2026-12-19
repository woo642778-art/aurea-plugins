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

float sb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int sb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
vec2 sb_mirror_uv(vec2 q_uv) {
    vec2 q_w = mod(q_uv, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
// RGB <-> YIQ (NTSC). Chroma lives in I/Q so it can be smeared/delayed
// while luma stays sharp: the core of composite/VHS looks.
vec3 sb_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 sb_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
// 7-segment digit, q_p in cell space 0..1, returns coverage.
float sb_seg_digit(vec2 q_p, float q_digit) {
    int q_d = int(floor(q_digit + 0.5));
    float q_a = 1.0; float q_b = 1.0; float q_c = 1.0; float q_dd = 1.0;
    float q_e = 1.0; float q_f = 1.0; float q_g = 1.0;
    if (q_d == 0) { q_g = 0.0; }
    else if (q_d == 1) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 2) { q_c = 0.0; q_f = 0.0; }
    else if (q_d == 3) { q_e = 0.0; q_f = 0.0; }
    else if (q_d == 4) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; }
    else if (q_d == 5) { q_b = 0.0; q_e = 0.0; }
    else if (q_d == 6) { q_b = 0.0; }
    else if (q_d == 7) { q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 9) { q_e = 0.0; }
    float q_t = 0.16;
    float q_hseg = step(abs(q_p.x - 0.5), 0.42);
    float q_vseg = step(abs(q_p.y - 0.25), 0.25) + step(abs(q_p.y - 0.75), 0.25);
    float q_cov = 0.0;
    q_cov = max(q_cov, q_a * q_hseg * step(abs(q_p.y - 0.06), q_t * 0.5));
    q_cov = max(q_cov, q_g * q_hseg * step(abs(q_p.y - 0.5), q_t * 0.5));
    q_cov = max(q_cov, q_dd * q_hseg * step(abs(q_p.y - 0.94), q_t * 0.5));
    q_cov = max(q_cov, q_f * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_b * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_e * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    q_cov = max(q_cov, q_c * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    return q_cov * step(0.0, q_vseg);
}

const int mx_glyph_rows[518] = int[518](14,17,17,31,17,17,17,30,17,17,30,17,17,30,14,17,16,16,16,17,14,28,18,17,17,17,18,28,31,16,16,30,16,16,31,31,16,16,30,16,16,16,14,17,16,23,17,17,15,17,17,17,31,17,17,17,14,4,4,4,4,4,14,7,2,2,2,2,18,12,17,18,20,24,20,18,17,16,16,16,16,16,16,31,17,27,21,21,17,17,17,17,25,21,19,17,17,17,14,17,17,17,17,17,14,30,17,17,30,16,16,16,14,17,17,17,21,18,13,30,17,17,30,20,18,17,15,16,16,14,1,1,30,31,4,4,4,4,4,4,17,17,17,17,17,17,14,17,17,17,17,17,10,4,17,17,17,21,21,27,17,17,10,4,4,4,10,17,17,10,4,4,4,4,4,31,1,2,4,8,16,31,14,17,19,21,25,17,14,4,12,4,4,4,4,14,14,17,1,6,8,16,31,31,2,4,2,1,17,14,2,6,10,18,31,2,2,31,16,30,1,1,17,14,6,8,16,30,17,17,14,31,1,2,4,8,8,8,14,17,17,14,17,17,14,14,17,17,15,1,2,12,10,10,31,10,31,10,10,14,17,23,21,22,16,14,4,15,20,14,5,30,4,25,26,2,4,8,11,19,12,18,20,8,21,18,13,0,21,14,31,14,21,0,0,4,4,14,4,4,0,0,0,31,0,31,0,0,2,4,8,16,8,4,2,8,4,2,1,2,4,8,1,2,2,4,8,8,16,14,17,1,6,4,0,4,4,4,4,4,4,0,4,14,8,8,8,8,8,14,14,2,2,2,2,2,14,6,8,8,28,8,8,6,12,2,2,7,2,2,12,0,12,12,0,12,12,0,0,12,12,0,12,4,8,0,0,0,14,0,0,0,0,0,0,0,0,0,31,0,0,9,22,0,0,0,4,10,17,0,0,0,0,16,8,8,4,2,2,1,4,4,4,4,4,4,4,0,0,0,0,0,12,12,0,0,0,0,12,4,8,2,4,8,8,8,4,2,8,4,2,2,2,4,8,31,4,4,14,4,10,17,17,17,31,4,4,4,14,14,1,6,8,16,16,14,30,1,14,1,1,17,14,4,31,4,14,21,17,0,16,16,30,17,17,17,30,14,17,2,4,8,16,31,21,21,31,4,14,21,17,31,31,31,31,31,31,31);
// glyph order: A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9 # @ $ % & * + = < > / ? ! [ ] { } : ; - _ ~ ^ \ | . , ( ) KANA1 KANA2 KANA3 KANA4 KANA5 KANA6 KANA7 KANA8 BLOCK

float mx_bit(int q_g, int q_x, int q_y) {
    if (q_x < 0 || q_x > 4 || q_y < 0 || q_y > 6) return 0.0;
    int q_row = mx_glyph_rows[q_g * 7 + q_y];
    return float((q_row >> (4 - q_x)) & 1);
}
float mx_glyph(int q_g, vec2 q_local, float q_weight) {
    // q_local 0..1 in cell; bilinear bitmap + threshold = anti-aliased glyph.
    vec2 q_p = q_local * vec2(5.0, 7.0) - vec2(0.5);
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    int q_x = int(q_i.x); int q_y = int(q_i.y);
    float q_a = mix(mx_bit(q_g, q_x, q_y), mx_bit(q_g, q_x + 1, q_y), q_f.x);
    float q_b = mix(mx_bit(q_g, q_x, q_y + 1), mx_bit(q_g, q_x + 1, q_y + 1), q_f.x);
    float q_v = mix(q_a, q_b, q_f.y);
    float q_th = clamp(0.52 - (q_weight - 1.0) * 0.5, 0.12, 0.85);
    return smoothstep(q_th - 0.18, q_th + 0.18, q_v);
}

// Glyph by set: 0 katakana-ish strokes, 1 binary, 2 hex, 3 blocks, 4 ASCII.
float mx_glyph_set(vec2 q_local, float q_id, float q_set) {
    int q_s = int(floor(q_set + 0.5));
    int q_g;
    if (q_s == 1) q_g = 26 + int(mod(q_id, 2.0));            // 0/1
    else if (q_s == 2) q_g = int(mod(q_id, 16.0)) < 10       // 0-9 A-F
        ? 26 + int(mod(q_id, 16.0)) : int(mod(q_id, 16.0)) - 10;
    else if (q_s == 3) q_g = mod(q_id, 3.0) < 1.0 ? 73
        : (mod(q_id, 3.0) < 2.0 ? 36 : 14);                  // block # O
    else if (q_s == 4) q_g = int(mod(q_id, 62.0));           // A-Z0-9 sym
    else q_g = 65 + int(mod(q_id, 8.0));                     // kana strokes
    return mx_glyph(q_g, q_local, 1.08);
}
// One rain layer. Returns rgb contribution; q_depth scales size/speed/alpha.
vec3 mx_rain(vec2 q_work, vec2 q_res, float q_t, float q_depth,
             float q_imgSig, vec3 q_srcCol) {
    float q_cellPx = max(glyphSize, 5.0) * q_depth;
    vec2 q_grid = vec2(q_res.x / q_cellPx, q_res.y / (q_cellPx * 1.38));
    vec2 q_cellId = floor(q_work * q_grid);
    vec2 q_local = fract(q_work * q_grid);
    float q_colRnd = fx_hash(vec2(q_cellId.x + q_depth * 31.0, seed * 0.61));
    float q_colOn = step(1.0 - rainDensity * 0.01, q_colRnd);
    if (q_colOn < 0.5) return vec3(0.0);
    float q_speed = rainSpeed * mix(1.0, 0.35 + q_colRnd * 1.6,
                                    columnVariance * 0.01)
                  * (0.55 + q_depth * 0.55);
    float q_trail = mix(4.0, q_grid.y * 0.95, trailLength * 0.01);
    float q_cycle = q_grid.y + q_trail + 6.0;
    float q_head = fract(q_colRnd * 7.31 + q_t * q_speed * 0.11) * q_cycle - 3.0;
    if (mirrorRain > 0.5) q_head = q_grid.y + 3.0 - q_head;
    float q_behind = mirrorRain > 0.5 ? q_cellId.y - q_head
                                      : q_head - q_cellId.y;
    if (q_behind < -1.0 || q_behind > q_trail) return vec3(0.0);
    float q_fade = clamp(1.0 - q_behind / max(q_trail, 1.0), 0.0, 1.0);
    q_fade = pow(q_fade, 1.35);
    float q_headK = smoothstep(1.4, 0.0, abs(q_behind));
    float q_tick = floor(q_t * glyphChangeRate
                         + fx_hash(q_cellId + seed) * 5.0);
    float q_gid = floor(fx_hash(q_cellId * 1.37 + q_tick * 0.71
                                + seed * 0.23 + q_depth * 9.0) * 64.0);
    vec2 q_gLocal = vec2((q_local.x - 0.5) / 0.86 + 0.5,
                         (q_local.y - 0.5) / 0.94 + 0.5);
    float q_glyph = (q_gLocal.x < 0.0 || q_gLocal.x > 1.0 ||
                     q_gLocal.y < 0.0 || q_gLocal.y > 1.0) ? 0.0
        : mx_glyph_set(q_gLocal, q_gid, glyphSet);
    q_glyph = pow(q_glyph, mix(0.6, 1.6, glyphSharpness * 0.01));
    // Image influence: rain is faint everywhere, bright inside the
    // layer's alpha/luminance so the text/image emerges from the rain.
    float q_imgK = mix(1.0, 0.16 + q_imgSig * 1.85, imageInfluence * 0.01);
    float q_k = q_glyph * q_fade * q_imgK * (0.35 + q_depth * 0.75);
    vec3 q_col = mix(rainColor.rgb, q_srcCol, colorizeAmount * 0.01);
    vec3 q_out = q_col * q_k * (brightness * 0.01)
               * (1.0 + trailGlow * 0.01 * q_fade);
    q_out += headColor.rgb * q_glyph * q_headK * q_imgK
           * (headGlow * 0.01) * (0.4 + q_depth * 0.7);
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    vec2 res = aurea.region.zw;
    vec2 cuv = uv - 0.5;
    float curve = screenCurvature * 0.01;
    cuv *= 1.0 + dot(cuv, cuv) * curve * 0.55;
    cuv *= 1.0 + distortion * 0.01 * 0.12;
    vec2 work = cuv + 0.5;
    vec4 src = fx_src(work);
    vec4 srcS = fx_straight(src);
    // Signal from alpha coverage + luminance (text layers segment by alpha).
    float imgSig = clamp(src.a * (0.35 + 0.65 * clamp(fx_luma(srcS.rgb), 0.0, 1.0)), 0.0, 1.0);
    if (invertImage > 0.5) imgSig = 1.0 - imgSig;
    imgSig = clamp((imgSig - 0.5) * (imageContrast * 0.01) + 0.5, 0.0, 1.0);
    imgSig = smoothstep(imageThreshold * 0.01, 0.85, imgSig);
    int modeI = int(floor(mode + 0.5));
    vec3 col = backgroundColor.rgb
             + srcS.rgb * src.a * (backgroundImage * 0.01) * 0.8;
    if (modeI == 0 || modeI == 2 || modeI == 3) {
        // Two depth layers: small dim far rain + large bright near rain.
        col += mx_rain(work, res, t, 0.62, imgSig, srcS.rgb) * 0.55;
        col += mx_rain(work, res, t, 1.0, imgSig, srcS.rgb);
        col *= 1.0 - (depthFade * 0.01) * work.y * 0.35;
        if (modeI == 3) {
            // Terminal: static glyph field brightened by the image signal.
            float cellPx = max(glyphSize, 5.0);
            vec2 grid = vec2(res.x / cellPx, res.y / (cellPx * 1.38));
            vec2 cellId = floor(work * grid);
            vec2 local = fract(work * grid);
            vec2 gLocal = vec2((local.x - 0.5) / 0.86 + 0.5,
                               (local.y - 0.5) / 0.94 + 0.5);
            float g = (gLocal.x < 0.0 || gLocal.x > 1.0 ||
                       gLocal.y < 0.0 || gLocal.y > 1.0) ? 0.0
                : mx_glyph_set(gLocal,
                      floor(fx_hash(cellId * 2.11 + seed) * 64.0), glyphSet);
            col += rainColor.rgb * g * imgSig * 0.9 * (brightness * 0.01);
        }
    }
    if (modeI == 1 || modeI == 2) {
        float cellPx = max(pixelResolution, 3.0);
        vec2 grid = res / cellPx;
        vec2 cellId = floor(work * grid);
        vec2 cellUv = fract(work * grid) - 0.5;
        vec2 sampleUv = (cellId + 0.5) / grid;
        vec4 cellSrc = fx_straight(fx_src(sampleUv));
        int style = int(floor(pixelStyle + 0.5));
        float gap = pixelGap * 0.01 * 0.5;
        float shape = 1.0;
        if (style == 0) {
            shape = step(abs(cellUv.x), 0.5 - gap) * step(abs(cellUv.y), 0.5 - gap);
        } else if (style == 1) {
            shape = smoothstep(0.5 - gap, 0.38 - gap, length(cellUv));
        } else if (style == 2) {
            float stripe = floor((cellUv.x + 0.5) * 3.0);
            vec3 mask = vec3(stripe < 0.5 ? 1.6 : 0.25,
                             (stripe > 0.5 && stripe < 1.5) ? 1.6 : 0.25,
                             stripe > 1.5 ? 1.6 : 0.25);
            cellSrc.rgb *= mask;
            shape = step(abs(cellUv.y), 0.5 - gap * 0.6);
        } else if (style == 3) {
            shape = smoothstep(0.52 - gap, 0.4 - gap,
                               abs(cellUv.x) + abs(cellUv.y));
        } else {
            shape = max(step(abs(cellUv.x), 0.16) * step(abs(cellUv.y), 0.5 - gap),
                        step(abs(cellUv.y), 0.16) * step(abs(cellUv.x), 0.5 - gap));
        }
        vec3 pixelCol = cellSrc.rgb * cellSrc.a * (brightness * 0.01);
        if (modeI == 1) col = mix(backgroundColor.rgb, pixelCol, shape);
        else col += pixelCol * shape * 0.55;
    }
    float scan = 1.0 - (scanlines * 0.01) * 0.45
               * (0.5 + 0.5 * sin(work.y * scanlineCount * 6.2831853));
    col *= scan;
    col *= 1.0 - (flickerAmount * 0.01) * 0.30
         * fx_hash(vec2(floor(t * 24.0), seed));
    if (rgbSplit > 0.5) {
        float lumC = fx_luma(col);
        col = mix(col, col * vec3(1.0 + rgbSplit * 0.03, 1.0,
                                  1.0 + rgbSplit * 0.05),
                  clamp(lumC * 2.0, 0.0, 1.0));
    }
    // Opaque output: the rain + background replace the layer (previously
    // alpha was copied from the source, clipping rain to the glyphs).
    vec4 outCol = fx_out(vec4(col, 1.0));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
