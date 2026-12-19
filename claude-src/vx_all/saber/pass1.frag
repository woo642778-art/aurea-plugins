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

vec3 sb_softclip3(vec3 c) {
    return c / (1.0 + max(c - 1.0, vec3(0.0)));
}
// Distance to segment a-b; tOut = position along the whole core 0..1.
float sb_seg(vec2 p, vec2 a, vec2 b, float t0, float t1, out float tOut) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    tOut = mix(t0, t1, h);
    return length(pa - ba * h);
}
float sb_poly(vec2 p, vec2 c, float r, float sides, float rot) {
    vec2 q = fx_rot(p - c, -rot);
    float ang = atan(q.y, q.x);
    float seg = 6.2831853 / sides;
    float a = mod(ang, seg) - seg * 0.5;
    return length(q) * cos(a) - r * cos(seg * 0.5);
}
float sb_core_dist(vec2 p, out float tAlong) {
    int ct = int(floor(coreType + 0.5));
    tAlong = 0.5;
    if (ct == 0) {
        float tt;
        float d = sb_seg(p, fx_px(startPoint), fx_px(endPoint),
                         0.0, 1.0, tt);
        tAlong = tt;
        return d;
    }
    if (ct == 1) {
        vec2 pts[6];
        pts[0] = fx_px(startPoint); pts[1] = fx_px(endPoint);
        pts[2] = fx_px(pathP3);     pts[3] = fx_px(pathP4);
        pts[4] = fx_px(pathP5);     pts[5] = fx_px(pathP6);
        int n = int(clamp(pointCount, 2.0, 6.0));
        int segs = (closedPath > 0.5) ? n : n - 1;
        float best = 1e6; float bt = 0.0;
        for (int i = 0; i < 6; ++i) {
            if (i >= segs) break;
            int j = (i + 1) % n;
            float tt;
            float d = sb_seg(p, pts[i], pts[j], float(i) / float(segs),
                             float(i + 1) / float(segs), tt);
            if (d < best) { best = d; bt = tt; }
        }
        tAlong = bt;
        return best;
    }
    if (ct == 2) {
        vec2 c = fx_px(shapeCenter);
        vec2 q = fx_rot(p - c, -shapeRot);
        vec2 half_ = vec2(shapeWidth, shapeHeight) * 0.5;
        tAlong = fract(atan(q.y, q.x) / 6.2831853 + 0.5);
        int st = int(floor(shapeType + 0.5));
        if (st == 0) {  // ellipse (approx SDF)
            vec2 k = q / max(half_, vec2(1.0));
            float d = (length(k) - 1.0) * min(half_.x, half_.y);
            return abs(d);
        }
        if (st == 1) {  // rounded rectangle outline
            vec2 d = abs(q) - half_ + cornerRadius;
            float sd = length(max(d, vec2(0.0))) +
                       min(max(d.x, d.y), 0.0) - cornerRadius;
            return abs(sd);
        }
        if (st == 2) {
            return abs(sb_poly(p, c, half_.x, float(int(clamp(polySides,
                        3.0, 12.0))), shapeRot));
        }
        if (st == 3) {  // star: two polygons, take the nearer outline
            float sides = float(int(clamp(polySides, 3.0, 12.0)));
            float d1 = sb_poly(p, c, half_.x, sides, shapeRot);
            float d2 = sb_poly(p, c, half_.x * starInner / 100.0, sides,
                               shapeRot + 3.14159265 / sides);
            return abs(min(d1, d2));
        }
        // arc: ring segment
        float ring = abs(length(q) - half_.x);
        float a = atan(q.y, q.x);
        float span = 4.2;
        float da = abs(mod(a + 3.14159265, 6.2831853) - 3.14159265);
        float endCap = length(q - vec2(cos(span * 0.5), sin(span * 0.5)) *
                              half_.x);
        float endCap2 = length(q - vec2(cos(span * 0.5), -sin(span * 0.5)) *
                               half_.x);
        return (da < span * 0.5) ? ring : min(endCap, endCap2);
    }
    // Layer masks / text: distance estimated from the alpha gradient of a
    // blurred matte (edge distance ~ (threshold - a) / |grad a|).
    vec2 uv = fx_uv(p);
    float a0 = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv), 0.0).a :
        textureLod(aurea_source, uv, 0.0).a;
    float e = 3.0;
    vec2 ex = fx_uv(vec2(e, 0.0)); vec2 ey = fx_uv(vec2(0.0, e));
    float ax = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv + ex), 0.0).a :
        textureLod(aurea_source, uv + ex, 0.0).a;
    float ay = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv + ey), 0.0).a :
        textureLod(aurea_source, uv + ey, 0.0).a;
    float grad = length(vec2(ax - a0, ay - a0)) / e;
    float thr = layerThreshold / 100.0;
    tAlong = clamp(aurea_layer_uv(uv).x, 0.0, 1.0);
    float dist = abs(a0 - thr) / max(grad, 0.0008);
    // Inside the matte the outline distance grows toward the medial axis;
    // cap it so filled text glows from its edges like the original.
    if (a0 > thr) dist = min(dist, glowSpread * 1.5);
    return clamp(dist, 0.0, 1200.0);
}
vec2 sb_warp(vec2 p, float styleMul) {
    int dt = int(floor(distType + 0.5));
    if (dt == 0 || distAmount < 0.01) return p;
    float t = aurea.time.x * distSpeed;
    vec2 q = p / max(distScale, 1.0) + vec2(float(seed) * 9.17);
    int oct = int(clamp(distDetail, 1.0, 5.0));
    vec2 w = vec2(0.0);
    if (dt == 1) {  // turbulent
        w = vec2(fx_fbm(q + vec2(0.0, t * 0.35), oct),
                 fx_fbm(q + vec2(47.3, -t * 0.3), oct)) - 0.5;
    } else if (dt == 2) {  // electric: ridged, fast, mostly lateral
        float r1 = 1.0 - abs(fx_fbm(q * 1.8 + vec2(t * 1.4, 0.0), oct)
                             * 2.0 - 1.0);
        float r2 = 1.0 - abs(fx_fbm(q * 1.8 + vec2(0.0, t * 1.7), oct)
                             * 2.0 - 1.0);
        w = vec2(r1 - 0.62, r2 - 0.62) * 1.7;
    } else if (dt == 3) {  // smoke: slow billow rising
        vec2 sq = q + vec2(0.0, -t * 0.22);
        float b = abs(fx_fbm(sq, oct) * 2.0 - 1.0);
        w = vec2(b - 0.5, fx_fbm(sq + 23.1, oct) - 0.5) * 1.3;
    } else {  // waves
        w = vec2(sin(q.y * 6.2831 + t * 3.0),
                 cos(q.x * 6.2831 - t * 2.6)) * 0.4;
    }
    return p + w * distAmount * styleMul * 2.0;
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    int style = int(floor(presetStyle + 0.5));
    float styleDist = 1.0; float styleFlick = 1.0; float styleGlow = 1.0;
    if (style == 1) { styleDist = 0.25; styleGlow = 0.8; }
    else if (style == 2) { styleDist = 2.4; styleFlick = 2.5; }
    else if (style == 3) { styleDist = 1.6; styleFlick = 1.6; }
    else if (style == 4) { styleDist = 0.05; styleGlow = 0.55; }
    else if (style == 5) { styleDist = 1.1; styleGlow = 1.35; }
    else if (style == 6) { styleDist = 0.6; styleGlow = 0.6; }
    else if (style == 7) { styleDist = 0.8; styleGlow = 1.1; }
    float flick = 1.0 - (flickerAmt / 100.0) * styleFlick *
        (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831 +
         fx_noise(vec2(aurea.time.x * flickerSpeed * 2.0,
                       float(seed))) * 18.0));
    vec3 glowCol = fx_straight(glowColor).rgb;
    vec3 coreCol = mix(fx_straight(coreColor).rgb, glowCol,
                       coreTint / 100.0);
    int nStrand = int(clamp(strands, 1.0, 4.0));
    vec3 light = vec3(0.0);
    float alpha = 0.0;
    for (int s = 0; s < 4; ++s) {
        if (s >= nStrand) break;
        float sOff = (float(s) - float(nStrand - 1) * 0.5) * strandSpread;
        vec2 sp = p + vec2(sOff * 0.6, sOff);
        if (s > 0) sp += vec2(fx_hash(vec2(float(s), float(seed))) - 0.5,
                              fx_hash(vec2(float(seed), float(s))) - 0.5) *
                         strandSpread;
        vec2 wp = sb_warp(sp, styleDist * (s == 0 ? 1.0 : 1.5));
        float tAlong;
        float d = sb_core_dist(wp, tAlong);
        // Start/End Offset trim with soft ends, plus taper sizes.
        float tt = fract(tAlong + offsetShift / 100.0);
        float trim = smoothstep(startOffset / 100.0 - 0.012,
                                startOffset / 100.0 + 0.012, tt) *
                     (1.0 - smoothstep(endOffset / 100.0 - 0.012,
                                       endOffset / 100.0 + 0.012, tt));
        if (endOffset >= 99.9 && startOffset <= 0.1) trim = 1.0;
        float taper = mix(startSize, endSize,
                          smoothstep(0.0, 1.0, tt)) / 100.0;
        taper = mix(1.0, taper, 0.35 + 0.65 * taperSoft / 100.0);
        float cs = max(coreSize * taper, 0.05);
        float soft = mix(0.35, 1.6, coreSoftness / 100.0);
        // Multi-lobe falloff: hot core, tight glow, wide halo, ambient.
        float core = exp(-pow(d / (cs * soft), 2.0));
        float bias = glowBias / 100.0;
        float spread = max(glowSpread * (0.6 + 0.4 * taper), 1.0);
        float tight = exp(-pow(d / (spread * 0.32), falloffPow));
        float wide = exp(-pow(d / (spread * 1.15), falloffPow * 0.8));
        float amb = exp(-d / (spread * 4.5));
        float glowI = (glowIntensity / 100.0) * styleGlow;
        vec3 col = coreCol * core * (coreBrightness / 100.0);
        vec3 gcol = glowCol;
        if (style == 7) {  // rainbow along the core
            gcol = fx_hsv2rgb(vec3(fract(tt * 1.5 +
                aurea.time.x * 0.08), 0.85, 1.0));
            col = mix(col, gcol * core * (coreBrightness / 100.0), 0.55);
        } else if (style == 3) {  // fire: white-yellow core to deep red
            gcol = mix(vec3(1.0, 0.75, 0.25), vec3(0.85, 0.12, 0.0),
                       clamp(d / (spread * 1.4), 0.0, 1.0));
        } else if (style == 6) {  // ghost: desaturated, translucent
            gcol = mix(gcol, vec3(fx_luma(gcol)), 0.55);
        }
        col += gcol * glowI * (tight * (1.25 - bias) * 0.85 +
                               wide * (0.25 + bias) * 0.5);
        col += gcol * (ambientGlow / 100.0) * amb * 0.35;
        float a = clamp(core + tight * 0.75 + wide * 0.3, 0.0, 1.0);
        float wgt = (s == 0) ? 1.0 : 0.55;
        light += col * trim * flick * wgt;
        alpha = max(alpha, a * trim * wgt);
    }
    if (softClip > 0.5) light = sb_softclip3(light * 1.6) / 1.6 * 2.2;
    alpha = clamp(max(alpha, fx_luma(light) * 0.85), 0.0, 1.0);
    return vec4(light, alpha);
}
