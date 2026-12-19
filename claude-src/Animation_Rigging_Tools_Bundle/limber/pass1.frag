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

float cs_seg(vec2 p, vec2 a, vec2 b, out float tt) {
    vec2 pa = p - a; vec2 ba = b - a;
    tt = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * tt);
}
vec4 aurea_main(vec2 uv) {
    vec2 asp = vec2(aurea.region.x / max(aurea.region.y, 1.0), 1.0);
    vec2 p = uv * asp;
    vec2 root = rootPt * asp; vec2 ctrl = ctrlPt * asp;
    float L1 = upperLen / 100.0; float L2 = lowerLen / 100.0;
    float dist = length(ctrl - root);
    float reach = L1 + L2;
    float stretchF = 1.0;
    if (dist > reach) stretchF = min(dist / reach, maxStretch / 100.0);
    float eff = mix(1.0, stretchF, autoStretch / 100.0);
    L1 *= eff; L2 *= eff;
    float d = clamp(dist, abs(L1 - L2) + 0.001, (L1 + L2) * 0.999);
    float cosA = clamp((L1*L1 + d*d - L2*L2) / (2.0 * L1 * d), -1.0, 1.0);
    float ang = acos(cosA);
    vec2 dirv = dist > 0.001 ? (ctrl - root) / dist : vec2(1.0, 0.0);
    float bendSign = bendDir < 0.5 ? 1.0 : -1.0;
    float typeCurve = limbType < 1.5 ? 1.0 : (limbType < 2.5 ? 1.8 : 1.35);
    vec2 elbowIK = root + fx_rot(dirv, bendSign * ang) * L1;
    elbowIK = mix(elbowIK, root + dirv * L1, softIK / 100.0 * smoothstep(0.85, 1.0, dist / max(reach, 0.01)));
    vec2 elbowFK = root + vec2(cos(fkUpper * 0.0174533), sin(fkUpper * 0.0174533)) * L1;
    vec2 endFK = elbowFK + vec2(cos((fkUpper + fkLower) * 0.0174533), sin((fkUpper + fkLower) * 0.0174533)) * L2;
    vec2 elbow = mix(elbowIK, elbowFK, fkBlend / 100.0);
    vec2 endp = mix(ctrl, endFK, fkBlend / 100.0);
    // curved segments via quadratic bezier sampling (16 steps, distance to polyline)
    float best = 1e5; float bestT = 0.0; float bestSeg = 0.0;
    for (int s = 0; s < 2; s++) {
        vec2 a = s == 0 ? root : elbow;
        vec2 b = s == 0 ? elbow : endp;
        vec2 mid = (a + b) * 0.5;
        vec2 perp = normalize(vec2(-(b - a).y, (b - a).x) + 1e-5);
        vec2 cpt = mid + perp * curvature / 100.0 * typeCurve * length(b - a) * 0.35 * bendSign;
        vec2 prev = a;
        for (int i = 1; i <= 10; i++) {
            float t = float(i) / 10.0;
            vec2 q = mix(mix(a, cpt, t), mix(cpt, b, t), t);
            float tt; float dd = cs_seg(p, prev, q, tt);
            if (dd < best) { best = dd; bestT = (float(s) + (t - 0.1 + tt * 0.1)) * 0.5; bestSeg = float(s); }
            prev = q;
        }
    }
    float wPx = mix(upperWidth, lowerWidth, bestSeg);
    wPx *= 1.0 - taper / 100.0 * bestT * 0.6;
    wPx *= 1.0 + elbowBulge / 100.0 * exp(-pow((bestT - 0.5) * 6.0, 2.0)) * 0.5;
    float halfW = wPx * 0.5 / max(aurea.region.y, 1.0);
    float aa = 1.5 / max(aurea.region.y, 1.0);
    float body = smoothstep(halfW + aa, halfW - aa, best);
    float outline = smoothstep(halfW + outlineWidth / max(aurea.region.y,1.0) + aa, halfW + outlineWidth / max(aurea.region.y,1.0) - aa, best);
    vec3 col = bestSeg < 0.5 ? upperColor.rgb : (twoTone > 0.5 ? lowerColor.rgb : upperColor.rgb);
    if (bestT < sleeveLen / 100.0 * 0.5) col = sleeveColor.rgb;
    vec2 shadeDirv = shadeSide < 0.5 ? vec2(0.0,1.0) : shadeSide < 1.5 ? vec2(0.0,-1.0) : shadeSide < 2.5 ? vec2(-1.0,0.0) : vec2(1.0,0.0);
    float shadeMask = smoothstep(halfW * (1.0 - shadeWidth / 100.0), halfW, best) * (0.55 + 0.45 * dot(normalize(p - elbow + 1e-4), shadeDirv));
    float jointD = length(p - elbow);
    float jointBall = smoothstep(halfW * (0.6 + jointRound/100.0*0.7), halfW * 0.4, jointD);
    col = mix(col, shadeColor.rgb, shadeMask * shadeAmount / 100.0);
    col += highlight / 100.0 * 0.25 * smoothstep(halfW * 0.7, 0.0, best);
    col *= 1.0 - textureAmt / 100.0 * 0.3 * (fx_noise(p * 90.0 + seed) - 0.5);
    vec4 limb = vec4(col, body);
    limb.rgb = mix(outlineColor.rgb, limb.rgb, body);
    limb.a = max(max(body, outline * step(0.01, outlineWidth)), jointBall * body);
    // extremity
    if (extremity < 2.5) {
        vec2 ep = endp + fx_rot(vec2(extSize * 0.4 / max(aurea.region.y,1.0), 0.0), extAngle * 0.0174533);
        float ed = length(p - ep);
        float er = extSize * 0.5 / max(aurea.region.y, 1.0);
        float shape = extremity < 0.5 ? smoothstep(er + aa, er - aa, ed) * (0.75 + 0.25 * sin(atan(p.y - ep.y, p.x - ep.x) * 5.0))
                    : extremity < 1.5 ? smoothstep(er + aa, er - aa, length((p - ep) * vec2(0.55, 1.25)))
                    : smoothstep(er + aa, er - aa, ed);
        vec4 ext = vec4(extColor.rgb, clamp(shape, 0.0, 1.0));
        limb = extFront > 0.5 ? fx_composite(fx_out(ext), fx_out(limb), 0.0) : fx_composite(fx_out(limb), fx_out(ext), 0.0);
        limb = fx_straight(limb);
    }
    limb.a *= limbOpacity / 100.0;
    vec4 src = fx_src(uv);
    vec4 outc;
    if (composite < 0.5) outc = fx_composite(fx_out(limb), src, 0.0);
    else if (composite < 1.5) outc = fx_out(limb);
    else outc = fx_composite(src, fx_out(limb), 0.0);
    if (shadowAmt > 0.01) {
        float sd = best;
        float sh = smoothstep(halfW + 0.03, halfW, sd) * shadowAmt / 100.0 * 0.5;
        outc.rgb *= 1.0 - sh * step(0.0, shadowOff);
    }
    if (showGuides > 0.5) {
        float g = min(min(length(p - root), length(p - elbow)), length(p - endp));
        outc = mix(outc, vec4(1.0, 0.2, 0.3, 1.0), smoothstep(0.012, 0.006, g));
    }
    return cs_finish(outc, uv);
}
