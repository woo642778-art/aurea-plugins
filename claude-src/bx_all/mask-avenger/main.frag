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


vec2 av_vert(int i) {
    float t = aurea.time.x * wiggleSpeed;
    vec2 base = i == 0 ? vert1 : i == 1 ? vert2 : i == 2 ? vert3 :
                i == 3 ? vert4 : i == 4 ? vert5 : i == 5 ? vert6 :
                i == 6 ? vert7 : vert8;
    vec2 px = fx_px(base);
    if (shapePreset > 0.5) {
        float ang0 = float(i) / 8.0 * 6.2831853 - 1.5707963;
        float rr = shapePreset < 1.5 ? 0.34 + 0.05 * sin(ang0 * 3.0)
            : shapePreset < 2.5 ? (mod(float(i), 2.0) < 0.5 ? 0.38 : 0.18)
            : shapePreset < 3.5 ? 0.30 + 0.10 * sin(ang0 + 1.57)
            : 0.36;
        px = fx_px(vec2(0.5) + vec2(cos(ang0), sin(ang0)) * rr);
    }
    if (vertexSnap > 0.5) px = floor(px / vertexSnap + 0.5) * vertexSnap;
    if (wiggleAmt > 0.01) {
        float fi = float(i);
        px += vec2(sin(t * 1.7 + fi * 2.39 + seedOff),
                   cos(t * 1.3 + fi * 3.71 + seedOff)) * wiggleAmt;
    }
    // 3D tilt of the mask plane
    vec2 c = aurea.region.zw * 0.5;
    vec2 rel = px - c;
    rel.x *= cos(tiltY * AUREA_PI / 180.0);
    rel.y *= cos(tiltX * AUREA_PI / 180.0);
    rel = fx_rot(rel, maskRot * AUREA_PI / 180.0);
    return c + rel * (maskScale / 100.0) + vec2(maskOffX, maskOffY);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    int n = int(clamp(vertexCount, 3.0, 8.0));
    float minDist = 1e6;
    float winding = 0.0;
    float tanDist = 1e6;
    for (int i = 0; i < 8; i++) {
        if (i >= n) break;
        int j = (i + 1) % 8;
        if (closedPath < 0.5 && i == n - 1) break;
        if (j >= n) j = 0;
        vec2 a = av_vert(i);
        vec2 b = av_vert(j);
        // tangent handles from tension
        vec2 mid = (a + b) * 0.5;
        vec2 nrm = normalize(vec2(-(b.y - a.y), b.x - a.x) + vec2(0.001));
        vec2 ctrl = mid + nrm * length(b - a) * tangentAmt / 200.0 *
                    (0.4 + pathSmooth / 100.0);
        vec2 prev = a;
        for (int s = 1; s <= 6; s++) {
            float t = float(s) / 6.0;
            vec2 q = mix(mix(a, ctrl, t), mix(ctrl, b, t), t);
            vec2 ab = q - prev;
            float tt = clamp(dot(p - prev, ab) / max(dot(ab, ab), 1.0), 0.0, 1.0);
            minDist = min(minDist, length(p - (prev + ab * tt)));
            prev = q;
        }
        tanDist = min(tanDist, length(p - ctrl));
        // winding sign (crossing)
        if ((a.y > p.y) != (b.y > p.y)) {
            float xint = a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x);
            if (p.x < xint) winding = 1.0 - winding;
        }
    }
    float signedD = (winding > 0.5 ? -minDist : minDist) - expansion;
    if (closedPath < 0.5) signedD = minDist - expansion;
    float feather = max(maskFeather, 0.5);
    float inside = 1.0 - smoothstep(-feather, feather, signedD);
    if (invertMask > 0.5) inside = 1.0 - inside;
    float stroke = (1.0 - smoothstep(strokeWidth * 0.5,
                    strokeWidth * 0.5 + feather, minDist)) * step(0.5, strokeWidth);
    vec4 col = orig;
    float mAmt = maskOpacity / 100.0;
    if (maskMode < 0.5) {            // Add (reveal inside)
        col.a *= mix(1.0, inside, mAmt);
        col.rgb *= mix(1.0, inside, mAmt);
    } else if (maskMode < 1.5) {     // Subtract
        float keep = mix(1.0, 1.0 - inside, mAmt);
        col.a *= keep; col.rgb *= keep;
    } else if (maskMode < 2.5) {     // Intersect with soft edge glow
        col.a *= mix(1.0, inside, mAmt);
        col.rgb = col.rgb * mix(1.0, inside, mAmt) +
                  edgeColor.rgb * (inside * (1.0 - inside) * 4.0) * edgeGlow / 100.0;
    } else {                          // Fill shape with colour/gradient
        vec3 fill = mix(fillColor1.rgb, fillColor2.rgb,
                        clamp(uv.y + fillAngle / 360.0, 0.0, 1.0));
        float srcMix = fillSourceMix / 100.0;
        fill = mix(fill, fx_straight(orig).rgb, srcMix);
        col = mix(col, vec4(fill * inside, inside), mAmt);
    }
    if (strokeWidth > 0.5) {
        col = mix(col, vec4(strokeColor.rgb * stroke, stroke),
                  stroke * (strokeOpacity / 100.0));
    }
    if (previewMode > 0.5) {
        float ri = readerPos / 100.0 * float(n);
        int r0 = int(floor(ri)) % 8; int r1 = (r0 + 1) % 8;
        vec2 rp = mix(av_vert(r0), av_vert(r1), fract(ri));
        col = mix(col, vec4(0.2, 1.0, 0.4, 1.0),
                  1.0 - smoothstep(5.0, 8.0, length(p - rp)));
        float vDots = 0.0;
        for (int i = 0; i < 8; i++) {
            if (i >= n) break;
            vDots = max(vDots, 1.0 - smoothstep(4.0, 7.0, length(p - av_vert(i))));
        }
        float line = 1.0 - smoothstep(1.0, 2.5, minDist);
        float tDots = (1.0 - smoothstep(3.0, 6.0, tanDist)) * step(0.5, showTangents);
        col = mix(col, vec4(1.0, 0.2, 0.3, 1.0), line * 0.9);
        col = mix(col, vec4(1.0, 0.85, 0.2, 1.0), vDots);
        col = mix(col, vec4(0.2, 0.8, 1.0, 1.0), tDots * 0.9);
    }
    return bao_finish(col, uv, orig);
}
