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

vec4 bao_finish(vec4 col, vec2 uv, vec4 orig) {
    vec3 rgb = col.rgb;
    if (glowAmt > 0.01) {
        vec4 bl = fx_blur_src(uv, glowRadius, 12);
        rgb += fx_bright(bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        rgb += fx_bright(col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    rgb = rgb * pow(2.0, brightness * 2.0);
    rgb = (rgb - 0.18) * (1.0 + contrast) + 0.18;
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_hsv2rgb(hsv);
    }
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        rgb += (g - 0.5) * (grainAmt / 100.0) * 0.35 * col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 d = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        rgb *= 1.0 - (vignetteAmt / 100.0) * smoothstep(0.35, 1.1, length(d) * 1.4);
    }
    vec4 graded = vec4(max(rgb, vec3(0.0)), col.a * (opacity / 100.0));
    vec4 comp = fx_composite(graded, orig, blendMode);
    return mix(orig, comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}


vec2 mb_path(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    return u*u*u*a + 3.0*u*u*t*b + 3.0*u*t*t*c + t*t*t*d;
}
vec2 mb_tangent(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    vec2 v = 3.0*u*u*(b-a) + 6.0*u*t*(c-b) + 3.0*t*t*(d-c);
    float l = length(v);
    return l > 0.001 ? v / l : vec2(1.0, 0.0);
}
float mb_stamp(vec2 q, float size) {
    float r = length(q) / max(size, 1.0);
    float d;
    if (tipShape < 0.5) d = r;                                   // round
    else if (tipShape < 1.5) d = max(abs(q.x), abs(q.y)) / max(size, 1.0);
    else if (tipShape < 2.5) {                                   // diamond
        d = (abs(q.x) + abs(q.y)) / max(size, 1.0);
    } else if (tipShape < 3.5) {                                 // star
        float ang = atan(q.y, q.x);
        float rr = 0.72 + 0.28 * cos(ang * 5.0);
        d = r / rr;
    } else if (tipShape < 4.5) {                                 // leaf
        vec2 e = q / max(vec2(size, size * 0.45), vec2(1.0));
        d = length(e);
    } else {                                                     // ring
        d = abs(r - 0.72) / 0.28;
    }
    float hard = clamp(hardness / 100.0, 0.0, 0.98);
    return 1.0 - smoothstep(hard, 1.0, d);
}
vec3 mb_color(float t, float idx, vec2 atUv) {
    vec3 col;
    if (colorMode < 0.5) col = mix(color1.rgb, color2.rgb, t);
    else if (colorMode < 1.5) col = color1.rgb;
    else if (colorMode < 2.5) {
        col = fx_straight(fx_src(atUv)).rgb;
    } else {
        float h = fx_hash1(idx * 7.31 + seedOff);
        col = fx_hsv2rgb(vec3(h, 0.75, 1.0));
    }
    float hj = (fx_hash1(idx * 3.17 + seedOff) - 0.5) * hueJitter / 180.0;
    vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
    hsv.x = fract(hsv.x + hj);
    hsv.z *= 1.0 + (fx_hash1(idx * 5.71 + seedOff) - 0.5) * brightJitter / 50.0;
    return fx_hsv2rgb(hsv);
}

float mf_inside(vec2 p) {
    // closed shape: ellipse from path points bounding box, or polygon
    vec2 c = (fx_px(pathP1) + fx_px(pathP4)) * 0.5;
    vec2 size = abs(fx_px(pathP4) - fx_px(pathP1)) * 0.5;
    vec2 q = fx_rot(p - c, -fillRot * AUREA_PI / 180.0);
    float d;
    if (fillShape < 0.5) {
        vec2 e = q / max(size, vec2(1.0));
        d = (length(e) - 1.0) * min(size.x, size.y);
    } else if (fillShape < 1.5) {
        vec2 dd = abs(q) - size;
        d = length(max(dd, vec2(0.0))) + min(max(dd.x, dd.y), 0.0);
    } else {
        d = (abs(q.x) / max(size.x, 1.0) + abs(q.y) / max(size.y, 1.0) - 1.0)
            * min(size.x, size.y);
    }
    return 1.0 - smoothstep(-fillFeather, fillFeather, d - fillExpand);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    float inside = mf_inside(p);
    vec2 pat = fx_rot(p, -patternRot * AUREA_PI / 180.0) +
               vec2(patternOffX, patternOffY);
    float cell = max(patternSpacing, 4.0);
    pat = sign(pat) * pow(abs(pat) / 400.0, vec2(spacingEase)) * 400.0;
    vec2 cellId = floor(pat / cell);
    vec4 acc = vec4(0.0);
    for (int cy = -1; cy <= 1; cy++) {
        for (int cx = -1; cx <= 1; cx++) {
            vec2 id = cellId + vec2(float(cx), float(cy));
            float h1 = fx_hash(id + seedOff);
            float h2 = fx_hash(id + seedOff + 19.19);
            if (h1 > density / 100.0 * clamp(brushCount / 100.0, 0.05, 2.0)) continue;
            vec2 centrePat = (id + 0.5) * cell +
                (vec2(h1, h2) - 0.5) * (scatterAmt * cell / 50.0 + posJitter);
            if (patternMode > 0.5 && patternMode < 1.5) {
                centrePat.x += mod(id.y, 2.0) * cell * 0.5;   // brick offset
            }
            vec2 centre = fx_rot(centrePat - vec2(patternOffX, patternOffY),
                                 patternRot * AUREA_PI / 180.0);
            float idx = id.x * 57.0 + id.y * 131.0;
            float t = clamp(centre.x / max(aurea.region.z, 1.0), 0.0, 1.0);
            if (revealMode > 0.5) {
                float rr = length(centre - aurea.region.zw * 0.5) /
                           max(aurea.region.z, 1.0);
                t = clamp(rr * 1.6, 0.0, 1.0);
            }
            if (t < revealStart / 100.0 || t > revealEnd / 100.0) continue;
            float size = brushSize * (1.0 + (h2 - 0.5) * sizeJitter / 50.0);
            size *= mix(sizeStart, sizeEnd, t) / 100.0;
            float rFade = smoothstep(revealStart / 100.0,
                revealStart / 100.0 + revealSoft / 100.0, t) *
                (1.0 - smoothstep(revealEnd / 100.0 - revealSoft / 100.0,
                                  revealEnd / 100.0, t));
            size *= mix(1.0, rFade, growIn / 100.0);
            float rot = brushRot * AUREA_PI / 180.0 +
                        (h1 - 0.5) * rotJitter * AUREA_PI / 90.0 +
                        patternRot * AUREA_PI / 180.0 +
                        (alignPath > 0.5 ? fillRot * AUREA_PI / 180.0 : 0.0);
            float squash = 1.0 + squashAmt / 100.0 *
                sin(idx * squashFreq + (aurea.time.x + timeOffset) * squashSpeed);
            vec2 q = fx_rot(p - centre, -rot);
            q.x /= max(squash, 0.1) * max(stretchTip / 100.0, 0.05);
            q.y *= sqrt(max(squash, 0.1));
            q.y /= max(cos(tilt3d * AUREA_PI / 180.0), 0.15);
            float stampA = mb_stamp(q, size);
            if (motionBlur > 0.5) {
                vec2 mq = q + vec2(blurSpan * 0.4, 0.0);
                stampA = (stampA + mb_stamp(mq, size)) * 0.5;
            }
            float a = stampA * (brushOpacity / 100.0) *
                      (1.0 + (h1 - 0.5) * opacityJitter / 50.0);
            a = clamp(a, 0.0, 1.0) * inside;
            vec3 col = mb_color(t, idx, fx_uv(centre));
            acc = fx_composite(vec4(col * a * rFade, a * rFade), acc, blendStamps);
        }
    }
    vec4 base = orig * (sourceBehind / 100.0);
    if (fillBase > 0.5) {
        vec3 bc = mix(color2.rgb, color1.rgb, uv.y);
        base = fx_composite(vec4(bc * inside, inside), base, 0.0);
    }
    vec4 col = fx_composite(acc, base, 0.0);
    if (showPath > 0.5) {
        float edge = inside * (1.0 - inside) * 4.0;
        col = mix(col, vec4(1.0, 0.2, 0.3, 1.0), edge * 0.8);
    }
    return bao_finish(col, uv, orig);
}
