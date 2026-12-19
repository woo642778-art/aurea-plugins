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


// ---- Silhouette-node common helpers (own maths) ----
vec4 hx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    // q_col arrives premultiplied when premultOut is on; grade in straight.
    vec3 q_rgb = premultOut > 0.5 ? fx_straight(q_col).rgb : q_col.rgb;
    if (finGlow > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, finGlowRad, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (finGlow / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (finGlow / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, finBright * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + finContrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, finSat / 100.0);
    if (abs(finHue) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + finHue / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGrain > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (finGrain / 100.0) * 0.35 * q_col.a;
    }
    if (finVig > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (finVig / 100.0) * smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (finOpacity / 100.0));
    if (finBlend < 0.5) {
        // Normal: preserve the keyed alpha (compositing over the original
        // would resurrect keyed-out pixels). premultOut off = raw straight.
        vec4 q_out = premultOut > 0.5 ? fx_out(q_graded) : q_graded;
        return mix(q_orig, q_out, clamp(finMix / 100.0, 0.0, 1.0));
    }
    vec4 q_comp = fx_composite(q_graded, q_orig, finBlend);
    return mix(q_orig, q_comp, clamp(finMix / 100.0, 0.0, 1.0));
}
float hx_clip(float q_a, float q_blk, float q_wht) {
    return clamp((q_a - q_blk) / max(q_wht - q_blk, 0.001), 0.0, 1.0);
}
float hx_alpha_at(vec2 q_uv, vec2 offPx) { return fx_src(q_uv + fx_uv(offPx)).a; }
// Matte edge q_band: 0 in solid interior/exterior, 1 on the alpha edge.
float hx_band(vec2 q_uv, float q_width) {
    float q_a0 = fx_src(q_uv).a;
    float q_mn = q_a0; float q_mx = q_a0;
    for (int i = 0; i < 8; i++) {
        float q_ang = float(i) * 0.78539816;
        float q_a = hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * max(q_width, 0.5));
        q_mn = min(q_mn, q_a); q_mx = max(q_mx, q_a);
    }
    return clamp(q_mx - q_mn, 0.0, 1.0);
}
// Blurred alpha (16-tap disc), radius in px.
float hx_alpha_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv).a;
    float q_s = 0.0; float q_w = 0.0;
    for (int i = 0; i < 16; i++) {
        float q_t = (float(i) + 0.5) / 16.0;
        float q_ang = float(i) * 2.39996323;
        float q_ww = exp(-2.0 * q_t);
        q_s += hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * q_radius * sqrt(q_t)) * q_ww;
        q_w += q_ww;
    }
    return q_s / max(q_w, 1e-5);
}
// Signed q_matte resize: q_amt2>0 dilate (max filter), q_amt2<0 erode (min filter).
// q_shape: 0 round 1 square 2 diamond; q_aspect/rotation q_shape the footprint.
float hx_resize_alpha(vec2 q_uv, float q_amt, float q_shape, float q_aspect,
                      float q_rot, float q_soften) {
    float q_a0 = fx_src(q_uv).a;
    float q_r = abs(q_amt);
    if (q_r < 0.25) return q_a0;
    float q_best = q_amt > 0.0 ? 0.0 : 1.0;
    for (int i = 0; i < 36; i++) {
        float q_ring = float(i / 12 + 1) / 3.0;
        float q_ang = float(i % 12) * 0.52359878 + q_ring * 0.26;
        vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_r * q_ring;
        q_off.x *= q_aspect;
        q_off = fx_rot(q_off, q_rot);
        float q_metric = q_shape < 0.5 ? length(q_off) / max(q_r, 0.001)
                     : q_shape < 1.5 ? max(abs(q_off.x), abs(q_off.y)) / max(q_r, 0.001)
                     : (abs(q_off.x) + abs(q_off.y)) / max(q_r, 0.001);
        float q_wgt = 1.0 - smoothstep(1.0 - max(q_soften, 0.01), 1.0, q_metric);
        float q_a = hx_alpha_at(q_uv, q_off);
        float q_cand = q_amt > 0.0 ? q_a * q_wgt : mix(1.0, q_a, q_wgt);
        q_best = q_amt > 0.0 ? max(q_best, q_cand) : min(q_best, q_cand);
    }
    return q_amt > 0.0 ? max(q_a0, q_best) : min(q_a0, q_best);
}
// Limit despill. q_screen: 0 green 1 blue 2 red. Returns corrected straight q_rgb;
// q_spill q_amount written to q_spillOut.
vec3 hx_despill(vec3 q_rgb, float q_screen, float q_amount, float q_balance,
                float q_limit, out float q_spillOut) {
    vec3 q_c = q_rgb;
    float q_dom = q_screen < 0.5 ? q_c.g : q_screen < 1.5 ? q_c.b : q_c.r;
    float q_o1 = q_screen < 0.5 ? q_c.r : q_screen < 1.5 ? q_c.r : q_c.g;
    float q_o2 = q_screen < 0.5 ? q_c.b : q_screen < 1.5 ? q_c.g : q_c.b;
    float q_lim = q_limit < 0.5 ? min(q_o1, q_o2)
              : q_limit < 1.5 ? (q_o1 + q_o2) * 0.5
              : mix(q_o1, q_o2, clamp(q_balance, 0.0, 1.0));
    float q_spill = max(q_dom - q_lim, 0.0);
    q_spillOut = q_spill;
    float q_nd = q_dom - q_spill * clamp(q_amount, 0.0, 1.0);
    if (q_screen < 0.5) q_c.g = q_nd; else if (q_screen < 1.5) q_c.b = q_nd; else q_c.r = q_nd;
    return max(q_c, vec3(0.0));
}
vec3 hx_sat(vec3 q_rgb, float q_amt2) {
    return mix(vec3(fx_luma(q_rgb)), q_rgb, q_amt2);
}
float hx_hue_dist(float q_deg1, float q_deg2) {
    float q_d = abs(mod(q_deg1 - q_deg2 + 180.0, 360.0) - 180.0);
    return q_d;
}
vec2 hx_cbcr(vec3 c){ vec3 s=fx_srgb(max(c,vec3(0.0)));
  float y=dot(s,vec3(0.299,0.587,0.114));
  return vec2((s.b-y)*0.564,(s.r-y)*0.713); }
vec4 hx_view(vec4 q_result, float q_matte, float q_band, vec4 q_orig, float q_view) {
    if (q_view < 0.5) return q_result;
    if (q_view < 1.5) return vec4(vec3(q_matte), 1.0);
    if (q_view < 2.5) return vec4(q_band, q_band * 0.4, 0.0, 1.0) +
                           q_result * (1.0 - q_band * 0.7);
    return vec4(abs(q_result.rgb - q_orig.rgb) * 2.0, 1.0);
}

float hx_key_alpha(vec3 rgb) {
    vec3 key = keyColor.rgb;
    float tol = tolerance / 100.0;
    float soft = max(softness / 100.0, 0.001);
    float a = 1.0;
    if (keyType < 0.5) {
        float chromaD = length(hx_cbcr(rgb) - hx_cbcr(key)) * screenGain
                      * chromaWeight / 100.0 * 1.6;
        float lumaD = abs(pow(clamp(fx_luma(rgb),0.0,1.0),0.4545)
                        - pow(clamp(fx_luma(key),0.0,1.0),0.4545))
                    * screenGain * lumaWeight / 100.0;
        float dist = sqrt(chromaD * chromaD + lumaD * lumaD);
        a = smoothstep(tol, tol + soft, dist);
        float greyKey = 1.0 - smoothstep(0.02, 0.10, length(hx_cbcr(key)));
        float aLuma = smoothstep(tol * 0.5, tol * 0.5 + soft + 0.08,
                                 abs(fx_luma(rgb) - fx_luma(key)));
        a = mix(a, aLuma, greyKey * lumaKeyAmt / 100.0);
    } else if (keyType < 1.5) {
        float l = fx_luma(rgb);
        float lo = lumaLow / 100.0; float hi = lumaHigh / 100.0;
        a = smoothstep(lo - soft, lo + soft, l) *
            (1.0 - smoothstep(hi - soft, hi + soft, l));
        if (lumaLow > lumaHigh) a = 1.0 - a;
    } else if (keyType < 2.5) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        float hd = hx_hue_dist(hsv.x * 360.0, hueCenter);
        float hueM = 1.0 - smoothstep(hueRange * (1.0 - soft),
                                      hueRange * (1.0 + soft), hd);
        float satM = smoothstep(satMin / 100.0 - soft, satMin / 100.0 + soft, hsv.y) *
                     (1.0 - smoothstep(satMax / 100.0 - soft, satMax / 100.0 + soft, hsv.y));
        a = 1.0 - hueM * satM;
    } else if (keyType < 3.5) {
        vec3 d = abs(rgb - key) / max(vec3(tolR, tolG, tolB) / 100.0, vec3(0.01));
        float dist = max(d.r, max(d.g, d.b));
        a = smoothstep(1.0 - soft, 1.0 + soft, dist);
    } else {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        float hd = hx_hue_dist(hsv.x * 360.0, hueCenter);
        float hueM = 1.0 - smoothstep(hueRange * (1.0 - soft),
                                      hueRange * (1.0 + soft), hd);
        float satM = smoothstep(satMin / 100.0 - soft, satMin / 100.0 + soft, hsv.y) *
                     (1.0 - smoothstep(satMax / 100.0 - soft, satMax / 100.0 + soft, hsv.y));
        float valM = smoothstep(valMin / 100.0 - soft, valMin / 100.0 + soft, hsv.z) *
                     (1.0 - smoothstep(valMax / 100.0 - soft, valMax / 100.0 + soft, hsv.z));
        a = 1.0 - hueM * satM * valM;
    }
    return clamp(a, 0.0, 1.0);
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    float a = hx_key_alpha(rgb) * st.a;
    if (abs(edgeShrink) > 0.1 || edgeBlur > 0.1 || noiseClean > 0.1 ||
        holeFill > 0.1 || coreThresh > 0.1) {
        float mn = a; float mx = a; float sum = 0.0;
        float rad = max(max(abs(edgeShrink), edgeBlur), 2.0);
        for (int i = 0; i < 16; i++) {
            float ang = float(i) * 0.39269908;
            vec2 off = vec2(cos(ang), sin(ang)) * rad;
            vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
            float na = hx_key_alpha(s.rgb) * s.a;
            mn = min(mn, na); mx = max(mx, na); sum += na;
        }
        float avg = sum / 16.0;
        if (edgeShrink > 0.1) a = mix(a, mn, clamp(edgeShrink / 20.0, 0.0, 1.0));
        if (edgeShrink < -0.1) a = mix(a, mx, clamp(-edgeShrink / 20.0, 0.0, 1.0));
        a = mix(a, avg, clamp(edgeBlur / 30.0, 0.0, 0.85));
        if (edgeBlur > 0.5) {  // second, wider ring = real feather falloff
            float sum2 = 0.0;
            for (int i = 0; i < 8; i++) {
                float ang2 = float(i) * 0.78539816 + 0.39;
                vec2 suv2 = uv + fx_uv(vec2(cos(ang2), sin(ang2)) * rad * 2.2);
                vec4 s2 = fx_straight(fx_src(suv2));
                sum2 += hx_key_alpha(s2.rgb) * s2.a;
            }
            a = mix(a, sum2 / 8.0, clamp(edgeBlur / 60.0, 0.0, 0.5));
        }
        float medianish = clamp(avg * 1.6 - 0.3, 0.0, 1.0);
        a = mix(a, medianish, noiseClean / 100.0 * 0.7);
        a = mix(a, max(a, avg), holeFill / 100.0);
        if (coreThresh > 0.1) {
            float core = smoothstep(coreThresh / 100.0, 1.0, mn) *
                         clamp(coreShrink / 10.0, 0.0, 1.0);
            a = max(a, core);
        }
    }
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    a = pow(a, 1.0 / max(matteGamma, 0.05));
    if (garbageThresh > 0.1)
        a *= smoothstep(0.0, garbageThresh / 100.0, a);
    if (garbageAmt > 0.1) {  // garbage-matte vignette (elliptical, feathered)
        vec2 gd = (uv - garbageCenter)
            * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float gm = 1.0 - smoothstep(garbageSize * 0.005,
            garbageSize * 0.005 + max(garbageFeather * 0.005, 0.02), length(gd));
        a *= mix(1.0, gm, garbageAmt / 100.0);
    }
    if (temporalMatte > 0.5) {
        vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
        if (hist.a > 0.01) {
            float prevA = hx_key_alpha(hist.rgb) * hist.a;
            float similar = exp(-length(hist.rgb - rgb) * 6.0);
            a = mix(a, prevA, temporalMatte / 100.0 * 0.6 * similar);
        }
    }
    if (invert > 0.5) a = 1.0 - a;
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    float spill;
    float scr = keyColor.g >= keyColor.b && keyColor.g >= keyColor.r ? 0.0
              : keyColor.b >= keyColor.r ? 1.0 : 2.0;
    vec3 bias = despillBias.rgb;
    vec3 work = rgb / mix(vec3(1.0), bias / max(fx_luma(bias), 0.01),
                          despillBiasAmt / 100.0);
    vec3 fg = hx_despill(work, scr, despillAmt / 100.0, 0.5, 1.0, spill);
    fg *= mix(vec3(1.0), bias / max(fx_luma(bias), 0.01),
              despillBiasAmt / 100.0);
    fg = hx_sat(fg, fgSatRestore / 100.0) * fgGain;
    float band = a * (1.0 - a) * 4.0;
    fg = mix(fg, spillReplaceColor.rgb * (0.25 + fx_luma(fg) * 1.4),
             spillReplaceAmt / 100.0 * band * clamp(spill * 3.0, 0.0, 1.0) * 0.8);
    fg = mix(fg, edgeColor.rgb, edgeColorAmt / 100.0 * band);
    vec4 keyed = premultOut > 0.5 ? vec4(fg * a, a) : vec4(fg, a);
    vec4 result = mix(orig, keyed, mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(a), 1.0)
                : view < 2.5 ? vec4(band, band * 0.4, 0.0, 1.0) + result * (1.0 - band * 0.7)
                : vec4(abs(rgb - keyColor.rgb), 1.0);
    return hx_finish(viewed, uv, orig);
}


// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 sx_v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
    float q_l0 = v3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
    q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
    q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
    if (v3SoftClip > 0.001) {
        float q_k = 1.0 - v3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    // detail from source high-pass
    if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
        float q_c0 = v3_lum(q_src);
        float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
        q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
    }
    // glow / halation (screen-space, thresholded result, radial falloff approx
    // via 8-tap ring at radius)
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - v3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
    }
    // grain / flicker / pulse / vignette
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
    }
    if (v3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
    }
    if (v3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * v3Pulse/200.0;
    }
    if (v3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
        q_c *= mix(1.0, q_v, v3VigAmt/100.0);
    }
    // alpha tools
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
        q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na + (1.0-q_na)*0.0 + q_a*0.0 + min(q_a,q_na)) : max(q_a, q_na);
        q_a = clamp(q_a, 0.0, 1.0);
    }
    if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
    // matte gating (mix result toward source outside matte)
    float q_mixk = v3Mix / 100.0;
    if (v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MochaOpacity, 0.0, 1.0);
    }
    // blend with source + opacity
    vec3 q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * v3Opacity/100.0;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}

vec2 v3_xform_uv(vec2 q_uv){
    vec2 q_p = q_uv - vec2(v3AnchorX, v3AnchorY);
    float q_ar = aurea.region.z / max(aurea.region.w, 1.0);
    q_p.x *= q_ar;
    float q_ca = cos(-v3Rot * 0.0174533), q_sa = sin(-v3Rot * 0.0174533);
    q_p = mat2(q_ca, -q_sa, q_sa, q_ca) * q_p;
    q_p /= vec2(max(v3ScaleX,1.0)/100.0, max(v3ScaleY,1.0)/100.0);
    int q_fl = int(floor(v3Flip + 0.5));
    if (q_fl == 1 || q_fl == 3) q_p.x = -q_p.x;
    if (q_fl == 2 || q_fl == 3) q_p.y = -q_p.y;
    q_p.x /= q_ar;
    q_p += vec2(v3AnchorX, v3AnchorY);
    q_p -= fx_uv(vec2(v3OffX, v3OffY));
    int q_em = int(floor(v3EdgeMode + 0.5));
    if (q_em == 1) q_p = clamp(q_p, 0.0, 1.0);
    else if (q_em == 2) q_p = fract(q_p);
    else if (q_em == 3) q_p = 1.0 - abs(1.0 - mod(q_p, 2.0));
    return q_p;
}
vec4 v3_light_view(vec4 q_out, vec2 q_uv){
    vec3 q_c = q_out.a > 0.001 ? q_out.rgb / q_out.a : q_out.rgb;
    float q_a = q_out.a;
    if (v3LightAmt > 0.01 || abs(v3Ambient - 100.0) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_lx = v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb);
        float q_ly = v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb);
        vec3 q_n = normalize(vec3(-q_lx * v3BumpScale * 8.0, q_ly * v3BumpScale * 8.0, 1.0));
        float q_ang = v3LightAngle * 0.0174533;
        vec3 q_ld = normalize(vec3(cos(q_ang), -sin(q_ang), max(v3LightHeight,0.05)));
        float q_diff = max(dot(q_n, q_ld), 0.0);
        vec3 q_h = normalize(q_ld + vec3(0.0,0.0,1.0));
        float q_spec = pow(max(dot(q_n, q_h), 0.0), v3SpecPower);
        float q_k = v3LightAmt / 100.0;
        q_c *= (v3Ambient/100.0) * mix(1.0, 0.35 + 0.85*q_diff, clamp(q_k,0.0,1.0));
        q_c += v3LightColor.rgb * q_spec * (v3Specular/100.0) * q_k;
        q_c = mix(q_c, q_c * v3LightColor.rgb * 1.6, clamp(q_k,0.0,1.0)*0.35);
    }
    if (v3Dither > 0.01) {
        float q_d = (fx_hash(floor(fx_px(q_uv)) + float(v3Seed)) - 0.5) / 255.0;
        q_c += q_d * (v3Dither/100.0) * (1.0 + v3Quality);
    }
    if (v3ClampHi > 0.001) q_c = min(q_c, vec3(1.0 - v3ClampHi*0.5 + v3ClampHi*0.5));
    if (v3ClampLo > 0.001) q_c = max(q_c, vec3(v3ClampLo * 0.25));
    int q_vm = int(floor(v3ViewMode + 0.5));
    vec4 q_src = textureLod(aurea_source, q_uv, 0.0);
    if (q_vm == 1) return q_src;
    if (q_vm == 2) return vec4(vec3(q_a), 1.0);
    if (q_vm == 3) { float q_l = v3_lum(q_c); return vec4(vec3(q_l), 1.0); }
    if (q_vm == 4 && q_uv.x > v3SplitPos) return q_src;
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}

vec4 aurea_main(vec2 uv){ return v3_light_view(sx_v3_post(v3_core(v3_xform_uv(uv)), uv), uv); }
