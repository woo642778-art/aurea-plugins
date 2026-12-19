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


vec3 pc_homography(vec2 s1, vec2 s2, vec2 s3, vec2 s4,
                   vec2 d1, vec2 d2, vec2 d3, vec2 d4, vec2 p) {
    // solve via basis method: map p from dst quad back to src quad
    vec2 e1 = d2 - d1; vec2 e2 = d4 - d1; vec2 e3 = d1 - d2 + d3 - d4;
    float den = e1.x * e2.y - e1.y * e2.x;
    vec2 g = vec2((e3.x * e2.y - e3.y * e2.x) / den,
                  (e1.x * e3.y - e1.y * e3.x) / den);
    vec2 a = e1 + g.x * d2; vec2 b = e2 + g.y * d4; vec2 cc = d1;
    float w = g.x * p.x + g.y * p.y + 1.0;
    vec2 q = vec2(a.x * p.x + b.x * p.y + cc.x,
                  a.y * p.x + b.y * p.y + cc.y) / w;
    // q is in dst-normalised space only if src is unit square; remap:
    vec2 f1 = s2 - s1; vec2 f2 = s4 - s1; vec2 f3 = s1 - s2 + s3 - s4;
    float den2 = f1.x * f2.y - f1.y * f2.x;
    vec2 g2 = vec2((f3.x * f2.y - f3.y * f2.x) / den2,
                   (f1.x * f3.y - f1.y * f3.x) / den2);
    float w2 = g2.x * q.x + g2.y * q.y + 1.0;
    vec2 r = vec2((f1.x + g2.x * s2.x) * q.x + (f2.x + g2.y * s4.x) * q.y + s1.x,
                  (f1.y + g2.x * s2.y) * q.x + (f2.y + g2.y * s4.y) * q.y + s1.y) / w2;
    return vec3(r, w);
}
vec4 pc_sample(vec2 uv) {
    vec4 c = fx_src(uv);
    if (edgeMode > 0.5 && edgeMode < 1.5) {          // clamp edges
        c = fx_src(clamp(uv, vec2(0.001), vec2(0.999)));
    } else if (edgeMode > 1.5 && edgeMode < 2.5) {   // mirror
        vec2 m = abs(fract(uv * 0.5) * 2.0 - 1.0);
        c = fx_src(1.0 - m);
    } else if (edgeMode > 2.5) {                      // repeat
        c = fx_src(fract(uv));
    }
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = uv;
    // camera model first (tilt/pan/roll/fov)
    vec2 q = p - 0.5;
    q.x *= aspectFix / 100.0;
    q.x *= 1.0 + keystoneH / 100.0 * q.y;
    q.y *= 1.0 + keystoneV / 100.0 * q.x;
    q.y -= horizon / 400.0 + camHeight / 400.0;
    q = fx_rot(q, -roll * AUREA_PI / 180.0);
    float f = 1.0 / tan(fov * AUREA_PI / 360.0);
    float denom = f * (camDist / 1000.0) + q.y * sin(tilt * AUREA_PI / 180.0) * 2.0
                    + q.x * sin(pan * AUREA_PI / 180.0) * 2.0;
    vec2 cam = vec2(q.x * f / max(denom, 0.05),
                    q.y * f / max(denom, 0.05));
    cam.y -= tan(tilt * AUREA_PI / 180.0) * 0.5;
    cam.x -= tan(pan * AUREA_PI / 180.0) * 0.5;
    vec2 camUv = cam / max(zoom / 100.0, 0.05) + 0.5 +
                 vec2(shiftX, shiftY) / 1000.0;
    vec2 srcUv = camUv;
    float wgt = 1.0;
    if (pinOn > 0.5) {
        float dirSel = invertPin > 0.5 ? 1.0 - direction : direction;
        vec3 h = dirSel < 0.5
            ? pc_homography(sel1, sel2, sel3, sel4, dst1, dst2, dst3, dst4, camUv)
            : pc_homography(dst1, dst2, dst3, dst4, sel1, sel2, sel3, sel4, camUv);
        srcUv = mix(camUv, h.xy, pinAmount / 100.0); wgt = h.z;
    }
    srcUv = (srcUv - 0.5) * (1.0 + lensCurve / 100.0 *
             dot(srcUv - 0.5, srcUv - 0.5) * 4.0) + 0.5;
    vec4 col = vec4(0.0);
    int taps = int(clamp(quality, 1.0, 4.0));
    vec2 pxStep = fx_uv(vec2(1.0)) * aaAmt / 100.0 *
        (interpMode < 0.5 ? 1.0 : interpMode < 1.5 ? 0.4 : 1.8);
    for (int i = 0; i < 4; i++) {
        if (i >= taps) break;
        vec2 off = (vec2(float(i % 2), float(i / 2)) - 0.5) * pxStep *
                   (taps > 1 ? 1.0 : 0.0);
        col += pc_sample(srcUv + off) / float(taps);
    }
    if (crop > 0.5) {
        float inside = step(0.0, srcUv.x) * step(srcUv.x, 1.0) *
                       step(0.0, srcUv.y) * step(srcUv.y, 1.0);
        float softIn = smoothstep(-pinFeather / 500.0, pinFeather / 500.0 + 0.001,
            min(min(srcUv.x, 1.0 - srcUv.x), min(srcUv.y, 1.0 - srcUv.y)));
        col *= mix(inside, softIn, step(0.5, pinFeather));
    }
    col.rgb *= 1.0 - vignetteFix / 200.0 * clamp(abs(wgt - 1.0), 0.0, 1.0);
    col.rgb *= 1.0 - depthFade / 200.0 * clamp(1.0 - wgt, 0.0, 1.0);
    if (gridAmt > 0.5) {
        vec2 gv = abs(fract(srcUv * gridDiv) - 0.5);
        float gl = 1.0 - smoothstep(0.44, 0.5, max(gv.x, gv.y));
        col = mix(col, vec4(gridColor.rgb, 1.0), gl * gridAmt / 100.0);
    }
    if (showPoints > 0.5) {
        vec2 pp = fx_px(uv);
        float dots = 0.0;
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst1))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst2))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst3))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst4))));
        col = mix(col, vec4(pointColor.rgb, 1.0), dots);
    }
    return bao_finish(col, uv, orig);
}
