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


float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}

const int c4_glyph_rows[518] = int[518](14,17,17,31,17,17,17,30,17,17,30,17,17,30,14,17,16,16,16,17,14,28,18,17,17,17,18,28,31,16,16,30,16,16,31,31,16,16,30,16,16,16,14,17,16,23,17,17,15,17,17,17,31,17,17,17,14,4,4,4,4,4,14,7,2,2,2,2,18,12,17,18,20,24,20,18,17,16,16,16,16,16,16,31,17,27,21,21,17,17,17,17,25,21,19,17,17,17,14,17,17,17,17,17,14,30,17,17,30,16,16,16,14,17,17,17,21,18,13,30,17,17,30,20,18,17,15,16,16,14,1,1,30,31,4,4,4,4,4,4,17,17,17,17,17,17,14,17,17,17,17,17,10,4,17,17,17,21,21,27,17,17,10,4,4,4,10,17,17,10,4,4,4,4,4,31,1,2,4,8,16,31,14,17,19,21,25,17,14,4,12,4,4,4,4,14,14,17,1,6,8,16,31,31,2,4,2,1,17,14,2,6,10,18,31,2,2,31,16,30,1,1,17,14,6,8,16,30,17,17,14,31,1,2,4,8,8,8,14,17,17,14,17,17,14,14,17,17,15,1,2,12,10,10,31,10,31,10,10,14,17,23,21,22,16,14,4,15,20,14,5,30,4,25,26,2,4,8,11,19,12,18,20,8,21,18,13,0,21,14,31,14,21,0,0,4,4,14,4,4,0,0,0,31,0,31,0,0,2,4,8,16,8,4,2,8,4,2,1,2,4,8,1,2,2,4,8,8,16,14,17,1,6,4,0,4,4,4,4,4,4,0,4,14,8,8,8,8,8,14,14,2,2,2,2,2,14,6,8,8,28,8,8,6,12,2,2,7,2,2,12,0,12,12,0,12,12,0,0,12,12,0,12,4,8,0,0,0,14,0,0,0,0,0,0,0,0,0,31,0,0,9,22,0,0,0,4,10,17,0,0,0,0,16,8,8,4,2,2,1,4,4,4,4,4,4,4,0,0,0,0,0,12,12,0,0,0,0,12,4,8,2,4,8,8,8,4,2,8,4,2,2,2,4,8,31,4,4,14,4,10,17,17,17,31,4,4,4,14,14,1,6,8,16,16,14,30,1,14,1,1,17,14,4,31,4,14,21,17,0,16,16,30,17,17,17,30,14,17,2,4,8,16,31,21,21,31,4,14,21,17,31,31,31,31,31,31,31);
// glyph order: A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9 # @ $ % & * + = < > / ? ! [ ] { } : ; - _ ~ ^ \ | . , ( ) KANA1 KANA2 KANA3 KANA4 KANA5 KANA6 KANA7 KANA8 BLOCK

float c4_bit(int q_g, int q_x, int q_y) {
    if (q_x < 0 || q_x > 4 || q_y < 0 || q_y > 6) return 0.0;
    int q_row = c4_glyph_rows[q_g * 7 + q_y];
    return float((q_row >> (4 - q_x)) & 1);
}
float c4_glyph(int q_g, vec2 q_local, float q_weight) {
    // q_local 0..1 in cell; bilinear bitmap + threshold = anti-aliased glyph.
    vec2 q_p = q_local * vec2(5.0, 7.0) - vec2(0.5);
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    int q_x = int(q_i.x); int q_y = int(q_i.y);
    float q_a = mix(c4_bit(q_g, q_x, q_y), c4_bit(q_g, q_x + 1, q_y), q_f.x);
    float q_b = mix(c4_bit(q_g, q_x, q_y + 1), c4_bit(q_g, q_x + 1, q_y + 1), q_f.x);
    float q_v = mix(q_a, q_b, q_f.y);
    float q_th = clamp(0.52 - (q_weight - 1.0) * 0.5, 0.12, 0.85);
    return smoothstep(q_th - 0.18, q_th + 0.18, q_v);
}

vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec4 src = sx_srcS(uv);
    // Tile the layer itself: Columns (xGrid, legacy large values remapped)
    // across, rows from Row Height / Column Width. Each tile shows the
    // whole layer, brick-offset and scrolling, alternate tiles mirrored.
    float colsF = xGrid <= 12.0 ? max(xGrid, 1.0)
                                : clamp(round(sqrt(xGrid) * 0.58), 2.0, 12.0);
    colsF = clamp(round(colsF / max(scaleAmt, 0.1)), 1.0, 16.0);
    vec2 luv = aurea_layer_uv(uv);
    float aspect = aurea.layer.x / max(aurea.layer.y, 1.0);
    float rowsF = clamp(round(colsF / max(aspect, 0.2)
                              * clamp(s3 / max(s2, 0.05), 0.4, 2.5)),
                        1.0, 16.0);
    vec2 grid = vec2(colsF, rowsF);
    // Scroll: rows drift horizontally at alternating speeds (Scroll Amount
    // / Speed / Frequency), with a gentle sine wobble per row.
    float scroll = t * 0.045 * s6 * clamp(s4, 0.0, 2.0);
    vec2 tilePos = luv * grid;
    float rowId = floor(tilePos.y);
    float rowDir = mod(rowId, 2.0) < 0.5 ? 1.0 : -1.0;
    tilePos.x += scroll * rowDir * grid.x
        + sin(t * (0.4 + s7 * 0.5) + rowId * 1.7) * 0.03 * clamp(s4, 0.0, 2.0)
        + mod(rowId, 2.0) * 0.5;
    vec2 tileId = floor(tilePos);
    vec2 local = fract(tilePos);
    // Mirror alternate tiles so edges meet seamlessly.
    vec2 mLocal = local;
    if (mod(tileId.x, 2.0) > 0.5) mLocal.x = 1.0 - mLocal.x;
    if (mod(tileId.y, 2.0) > 0.5) mLocal.y = 1.0 - mLocal.y;
    // Sample the whole layer inside the tile (Tile Scale zooms the crop),
    // rotated slightly per tile when Angle is set.
    vec2 inTile = (mLocal - 0.5) / max(s1, 0.05);
    if (abs(angleCtrl) > 0.001) inTile = fx_rot(inTile, angleCtrl * 0.25);
    vec2 sampleLayer = vec2(0.5) + inTile
        + (centerPt - vec2(0.5)) * 0.5;
    vec4 tile = sx_srcS(aurea_uv_from_layer(sampleLayer));
    // Per-tile tint cycling between the two text colours; refresh jumps.
    float refreshTick = floor(t * max(s5, 0.0) * 2.0);
    float tileHash = fx_hash(tileId * 1.91 + seed
                             + (s5 > 0.01 ? refreshTick * step(0.85,
                                fx_hash(tileId + refreshTick)) : 0.0));
    vec3 tint = mix(colorA.rgb, colorB.rgb, tileHash);
    float tintLum = max(sx_lum(tint), 0.001);
    vec3 tileCol = tile.rgb * mix(vec3(1.0), tint / tintLum, 0.42)
        * s9 * (0.82 + 0.36 * tileHash);
    // Dark backdrop inside tile where the layer is transparent, so the
    // tiling reads over any background; Source Dim controls it.
    vec3 backdrop = mix(colorB.rgb, colorA.rgb, tileHash * 0.5)
        * 0.14 * clamp(s8, 0.0, 2.0);
    vec3 c = mix(backdrop, tileCol, tile.a);
    // Tile seams / bars.
    vec2 seamD = min(local, 1.0 - local) * (aurea.region.zw / grid);
    float seam = 1.0 - smoothstep(0.0, max(radius * 0.06, 1.0),
                                  min(seamD.x, seamD.y));
    c *= 1.0 - seam * clamp(s10, 0.0, 1.5) * 0.85;
    c += tint * seam * glowAmt * 0.25;
    // Small index glyph in each tile corner.
    vec2 corner = (local - vec2(0.045, 0.06)) / vec2(0.075, 0.11);
    if (corner.x > 0.0 && corner.x < 1.0 && corner.y > 0.0 && corner.y < 1.0) {
        int idx = int(mod(tileId.x + tileId.y * colsF, 36.0));
        float gm = c4_glyph(idx, corner, 1.1);
        c = mix(c, tint * 1.4, gm * 0.8);
    }
    // Highlight band sweeping across the tile wall.
    float band = exp(-abs(fract(luv.x * 0.7 - t * 0.07 * max(s6, 0.01)) - 0.5) * 9.0);
    c += tint * band * s10 * 0.18;
    c = sx_hsvAdj(max(c, vec3(0.0)), angleCtrl * 0.15, 1.0 + edgeAmt * 0.15);
    c += (fx_noise(fx_px(uv) * 0.09 + seed) - 0.5) * noiseAmt * 0.04;
    float alpha = clamp(max(tile.a, 0.92) * (1.0 - seam * 0.25), 0.0, 1.0);
    vec4 q = vec4(max(c, vec3(0.0)), alpha);
    if (invertAmt > 0.5) q.rgb = mix(q.rgb, vec3(1.0) - clamp(q.rgb,0.0,1.0), 0.85);
    if (modeSel > 2.5) q.rgb = mix(q.rgb, vec3(sx_lum(q.rgb)), 0.7);
    else if (modeSel > 1.5) q.rgb = mix(q.rgb, q.rgb.bgr, 0.55);
    else if (modeSel > 0.5) q.rgb = sx_hsvAdj(q.rgb, angleCtrl * 0.35, 1.0 + edgeAmt * 0.25);
    q.rgb = mix(src.rgb, q.rgb, clamp(amount, 0.0, 1.0));
    q.a = clamp(mix(src.a, q.a, clamp(amount,0.0,1.0)) * alphaAmt, 0.0, 1.0);
    return fx_out(q);
}

vec4 sx_extra(vec4 q_in, vec2 q_uv) {
    vec4 q = fx_straight(q_in);
    vec4 q_src = sx_srcS(q_uv);
    
    q.rgb *= exp2(xExposure);
    q.rgb = (q.rgb - 0.18) * (xContrast * 0.01) + 0.18;
    q.rgb = sx_hsvAdj(max(q.rgb, vec3(0.0)), xHue * 0.0174533, xSat * 0.01);
    if (xSoft > 0.1 || xGlow > 0.1) {
        vec4 q_bl = fx_straight(fx_blur_src(q_uv, 18.0, 16));
        q.rgb = mix(q.rgb, q_bl.rgb, clamp(xSoft * 0.01, 0.0, 1.0) * 0.7);
        q.a = clamp(mix(q.a, q_bl.a, clamp(xSoft * 0.01, 0.0, 1.0) * 0.5),
                    0.0, 1.0);
        float q_k = smoothstep(0.35, 1.0, sx_lum(q_bl.rgb));
        q.rgb += q_bl.rgb * q_k * xGlow * 0.01;
        q.a = clamp(max(q.a, q_bl.a * q_k * clamp(xGlow * 0.01, 0.0, 1.0)),
                    0.0, 1.0);
    }
    if (abs(xChroma) > 0.05) {
        vec2 q_off = fx_uv(vec2(xChroma, 0.0));
        q.r = mix(q.r, sx_srcS(q_uv + q_off).r,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
        q.b = mix(q.b, sx_srcS(q_uv - q_off).b,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
    }
    vec3 q_tint = max(xTint.rgb, vec3(0.0));
    q.rgb *= mix(vec3(1.0), q_tint / max(sx_lum(q_tint), 0.001), 0.3);
    if (xVig > 0.1) {
        float q_d = length((q_uv - xPos)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        q.rgb *= mix(1.0, smoothstep(1.0, 0.3, q_d * 1.3), xVig * 0.01);
    }
    if (xScan > 0.1) {
        float q_s = 0.5 + 0.5 * sin(q_uv.y * aurea.region.w * 3.14159265);
        q.rgb *= 1.0 - xScan * 0.01 * q_s * 0.38;
    }
    if (xGrain > 0.1) {
        float q_n = fx_hash(floor(fx_px(q_uv)) + seed * 13.7
                            + floor(aurea.time.y) * 0.71) - 0.5;
        q.rgb = max(q.rgb + q_n * xGrain * 0.005, vec3(0.0));
    }
    q.rgb = mix(q_src.rgb, max(q.rgb, vec3(0.0)),
                clamp(xMix * 0.01, 0.0, 1.0));
    q.a = clamp(mix(q_src.a, q.a, clamp(xMix * 0.01, 0.0, 1.0)), 0.0, 1.0);
    return fx_out(q);
}

vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}

vec4 aurea_main(vec2 uv) { return sx_detail(sx_extra(sx_core(uv), uv), uv); }
