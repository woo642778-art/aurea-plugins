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


float bn_seg_dist(vec2 p, vec2 a, vec2 b, out float tt) {
    vec2 ab = b - a;
    float l2 = max(dot(ab, ab), 1.0);
    tt = clamp(dot(p - a, ab) / l2, 0.0, 1.0);
    return length(p - (a + ab * tt));
}
vec2 bn_map(vec2 p, vec2 pa, vec2 pb, vec2 ra, vec2 rb, float scl) {
    vec2 pab = pb - pa; vec2 rab = rb - ra;
    float lp = max(length(pab), 1.0); float lr = max(length(rab), 1.0);
    vec2 up = pab / lp; vec2 ur = rab / lr;
    vec2 rel = p - pa;
    float along = dot(rel, up) * (lr / lp) / max(scl, 0.05);
    float side = dot(rel, vec2(-up.y, up.x)) / max(scl, 0.05);
    if (autoScale > 0.5) side *= lr / lp;
    return ra + ur * along + vec2(-ur.y, ur.x) * side;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    vec2 s1 = fx_px(select1); vec2 s2 = fx_px(select2); vec2 s3 = fx_px(select3);
    vec2 s4 = fx_px(select4);
    vec2 d1 = fx_px(distort1); vec2 d2 = fx_px(distort2); vec2 d3 = fx_px(distort3);
    vec2 d4 = fx_px(distort4);
    float l1 = max(length(s2 - s1), 1.0);
    float l2 = max(length(s3 - s2), 1.0);
    if (ikMode < 0.5) {  // Automatic IK: solve d2/d3 from target
        vec2 tgt = d1 + fx_rot(fx_px(ikTarget) - d1, startAngle * AUREA_PI / 180.0);
        vec2 toT = tgt - d1;
        float dist = length(toT);
        float maxReach = (l1 + l2) * (clampMax > 0.5 ? ikScale / 100.0 : 4.0);
        float reach = min(dist, maxReach);
        if (ikStretch > 0.5 && dist > l1 + l2) {
            float k = dist / (l1 + l2);
            l1 *= mix(1.0, k, ikStretchAmt / 100.0);
            l2 *= mix(1.0, k, ikStretchAmt / 100.0);
            reach = dist;
        }
        float cosA = clamp((l1*l1 + reach*reach - l2*l2) / (2.0 * l1 * max(reach, 1.0)), -1.0, 1.0);
        float ang = acos(cosA);
        float base = atan(toT.y, toT.x);
        float bendSign = flipBend > 0.5 ? -1.0 : 1.0;
        if (keepBend > 0.5) {
            float cross0 = (s2.x - s1.x) * (s3.y - s2.y) - (s2.y - s1.y) * (s3.x - s2.x);
            bendSign = cross0 >= 0.0 ? 1.0 : -1.0;
        }
        float prop = mix(ikPropLR, ikPropUD, 0.5) / 100.0;
        float a1 = base + bendSign * ang * clamp(prop * 2.0, 0.0, 2.0) * 0.5
                 + bendSign * ang * 0.5;
        float bendAng = acos(clamp((l1*l1 + l2*l2 - reach*reach) / (2.0 * l1 * l2), -1.0, 1.0));
        bendAng = clamp(bendAng, bendMin * AUREA_PI / 180.0, bendMax * AUREA_PI / 180.0);
        d2 = d1 + vec2(cos(a1), sin(a1)) * l1 * (ikScale / 100.0);
        vec2 dirT = dist > 1.0 ? toT / dist : vec2(1.0, 0.0);
        d3 = d1 + dirT * reach;
        if (unbendStart > 0.5) d2 = mix(d2, d1 + dirT * l1, 0.35);
        vec2 childDir = normalize(mix(normalize(s4 - s3 + vec2(0.001)),
            normalize(d3 - d2 + vec2(0.001)), childInfluence / 100.0));
        d4 = d3 + childDir * length(s4 - s3);
    }
    float t1; float t2; float t3;
    float dist1 = bn_seg_dist(p, d1, d2, t1);
    float dist2 = bn_seg_dist(p, d2, d3, t2);
    float dist3 = bn_seg_dist(p, d3, d4, t3);
    float rad = max(radius, 1.0);
    float fall = meshDef / 100.0;
    float w1 = exp(-pow(dist1 / rad, 1.0 + fall * 2.0));
    float w2 = exp(-pow(dist2 / rad, 1.0 + fall * 2.0));
    float w3 = childOn > 0.5 ? exp(-pow(dist3 / rad, 1.0 + fall * 2.0)) : 0.0;
    float wRoot = rootPin / 100.0 * exp(-pow(length(p - d1) / rad, 2.0));
    vec2 q1 = bn_map(p, d1, d2, s1, s2, scalePt1 / 100.0);
    vec2 q2 = bn_map(p, d2, d3, s2, s3, scalePt2 / 100.0);
    vec2 q3 = bn_map(p, d3, d4, s3, s4, scalePt3 / 100.0);
    float wSum = w1 + w2 + w3 + wRoot + 1e-5;
    vec2 q = (q1 * w1 + q2 * w2 + q3 * w3 + p * wRoot) / wSum;
    float cover = clamp((w1 + w2 + w3) * skinAmt / 50.0, 0.0, 1.0);
    vec2 srcUv = fx_uv(q);
    vec4 warped = fx_src(srcUv);
    // overlaps: darken by z-order blend near joint
    float zMix = mix(zStart, zEnd, t2) / 100.0;
    warped.rgb *= 1.0 - overlapShade / 100.0 * zMix * w2 / wSum;
    vec4 col = mix(orig, warped, cover);
    col.a = mix(orig.a, warped.a, cover * (alphaBlend / 100.0) +
                cover * (1.0 - alphaBlend / 100.0));
    if (showMesh > 0.5) {
        float dl = min(dist1, min(dist2, childOn > 0.5 ? dist3 : 1e6));
        float line = 1.0 - smoothstep(1.0, 3.0, dl);
        float ring = abs(min(dist1, dist2) - rad);
        float ringL = (1.0 - smoothstep(1.0, 3.0, ring)) * 0.5;
        col = mix(col, vec4(meshColor.rgb, 1.0), max(line, ringL) * 0.85);
        float dots = 0.0;
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d1)));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d2)));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d3)));
        col = mix(col, vec4(1.0, 0.85, 0.2, 1.0), dots);
    }
    return bao_finish(col, uv, orig);
}
