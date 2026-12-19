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

vec4 vc_finish(vec4 col, vec2 uv, vec4 orig, sampler2D glowTex) {
    vec4 st = fx_straight(col);
    vec3 rgb = st.rgb;
    if (glowAmt > 0.01) {
        vec4 bl = fx_blur_tex(glowTex, uv, glowRadius, 12);
        rgb += fx_bright(bl, 0.3, 0.6).rgb * (glowAmt / 100.0) /
               max(st.a, 0.25);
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
        rgb += (g - 0.5) * (grainAmt / 100.0) * 0.3;
    }
    if (vignetteAmt > 0.01) {
        vec2 d = (uv - 0.5) * vec2(aurea.region.z /
                                    max(aurea.region.w, 1.0), 1.0);
        rgb *= 1.0 - (vignetteAmt / 100.0) *
               smoothstep(0.35, 1.15, length(d) * 1.35);
    }
    vec4 graded = aurea_premultiply(vec4(max(rgb, vec3(0.0)),
                                         clamp(st.a, 0.0, 1.0) *
                                         (opacity / 100.0)));
    vec4 comp = fx_composite(graded, orig, blendMode);
    return mix(orig, comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
float vc_softclip(float x) { return x / (1.0 + max(x - 1.0, 0.0)); }
vec3 vc_softclip3(vec3 c) {
    return vec3(vc_softclip(c.r), vc_softclip(c.g), vc_softclip(c.b));
}

// One operator's twitch value at time t: events arrive on a seeded grid at
// rate events/sec, each event fires with probability = chance, carries a
// random signed magnitude, and is shaped by the Behaviour envelope over
// its duration. Returns signed value in about -1..1 (0 = no twitch).
float tw_event(float t, float rate, float opSeed, out float fired) {
    float dur = clamp(2.2 / max(rate, 0.2), 0.03, 0.45);
    float k = floor(t * rate + opSeed * 17.31);
    float phase = fract(t * rate + opSeed * 17.31) / max(rate * dur, 0.02);
    fired = 0.0;
    if (phase > 1.0) return 0.0;
    float hFire = fx_hash(vec2(k * 1.37 + opSeed * 91.7,
                               float(seed) * 3.1 + opSeed));
    float prob = clamp(chanceAmt / 100.0, 0.0, 1.0);
    if (hFire > prob) return 0.0;
    fired = 1.0;
    float hMag = fx_hash(vec2(k * 2.91 + opSeed * 47.3,
                              float(seed) + opSeed * 13.7));
    float hSign = fx_hash(vec2(k * 4.13 + opSeed * 29.9,
                               float(seed) * 7.7));
    float mag = mix(1.0, 0.25 + 0.75 * hMag, randomness / 100.0);
    float signv = hSign < 0.5 ? -1.0 : 1.0;
    int beh = int(floor(behavior + 0.5));
    float env;
    if (beh == 0) env = pow(1.0 - phase, 1.6);                    // sharp
    else if (beh == 1) env = sin(phase * 3.14159265);             // ease
    else if (beh == 2) env = smoothstep(0.0, 0.12, phase) *
                             (1.0 - smoothstep(0.8, 1.0, phase)); // hold
    else env = exp(-phase * 4.5) * (1.0 - phase * 0.4);          // decay
    env = pow(max(env, 0.0), 1.15);
    if (freezeTwitch > 0.5) env = 1.0;
    return signv * mag * env;
}
vec2 tw_border(vec2 uv, out float valid) {
    int bm = int(floor(borderMode + 0.5));
    valid = 1.0;
    if (bm == 0) return fract(uv);
    if (bm == 1) {
        vec2 m = mod(uv, 2.0);
        return mix(m, 2.0 - m, step(1.0, m));
    }
    valid = step(0.0, uv.x) * step(uv.x, 1.0) *
            step(0.0, uv.y) * step(uv.y, 1.0);
    return clamp(uv, vec2(0.0), vec2(1.0));
}
vec4 tw_sample(vec2 uv) {
    float valid;
    vec2 buv = tw_border(uv, valid);
    vec4 c = fx_src(buv);
    int bm = int(floor(borderMode + 0.5));
    if (bm == 2) c *= valid;
    if (bm == 3) c = mix(vec4(0.0, 0.0, 0.0, 1.0), c, valid);
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float master = (enableAmt / 100.0) * (amountAmt / 100.0);
    if (master < 0.001) return vc_finish(src, uv, src, aurea_source);
    float t = aurea.time.x;
    float baseRate = 2.6 * (speedAmt / 100.0);
    float fBlur, fColor, fLight, fScale, fSlide, fTime;
    float vBlur = blurOn > 0.5 ? tw_event(t, baseRate * blurSpeed / 100.0,
                    blurSeed, fBlur) : 0.0;
    float vColor = colorOn > 0.5 ? tw_event(t, baseRate * colorSpeed / 100.0,
                    colorSeed, fColor) : 0.0;
    float vLight = lightOn > 0.5 ? tw_event(t, baseRate * lightSpeed / 100.0,
                    lightSeed, fLight) : 0.0;
    float vScale = scaleOn > 0.5 ? tw_event(t, baseRate * scaleSpeed / 100.0,
                    scaleSeed, fScale) : 0.0;
    float vSlide = slideOn > 0.5 ? tw_event(t, baseRate * slideSpeed / 100.0,
                    slideSeed, fSlide) : 0.0;
    float vTime = timeOn > 0.5 ? tw_event(t, baseRate * timeSpeed / 100.0,
                    timeSeed, fTime) : 0.0;
    float anyFire = max(max(fBlur, fColor),
                        max(max(fLight, fScale), max(fSlide, fTime)));
    // --- geometric operators first: scale + slide transform the sample uv
    vec2 px = fx_px(uv);
    vec2 centre = fx_px(twCenter);
    vec2 spx = px;
    float scaleJump = 0.0;
    if (abs(vScale) > 0.001) {
        int sa = int(floor(scaleAnchor + 0.5));
        vec2 anchor = centre;
        if (sa == 1) {
            float hk = floor(t * baseRate * scaleSpeed / 100.0);
            anchor = fx_px(vec2(fx_hash(vec2(hk, float(scaleSeed))),
                                fx_hash(vec2(float(scaleSeed), hk))));
        } else if (sa == 2) {
            anchor = vec2(px.x < centre.x ? 0.0 : aurea.region.z,
                          px.y < centre.y ? 0.0 : aurea.region.w);
        }
        scaleJump = vScale * (scaleAmt / 100.0) * master;
        spx = anchor + (px - anchor) / max(1.0 + scaleJump, 0.2);
    }
    vec2 slideVec = vec2(0.0);
    if (abs(vSlide) > 0.001) {
        float hk = floor(t * baseRate * slideSpeed / 100.0 +
                         slideSeed * 17.31);
        float ang = fx_hash(vec2(hk * 3.7, float(slideSeed))) * 6.2831;
        int tend = int(floor(slideTendency + 0.5));
        if (tend == 1) ang = fx_hash(vec2(hk, 1.0)) < 0.5 ? 0.0 : 3.1416;
        else if (tend == 2) ang = fx_hash(vec2(hk, 2.0)) < 0.5 ?
                                  1.5708 : 4.7124;
        else if (tend == 3) ang = floor(ang / 1.5708) * 1.5708 + 0.7854;
        slideVec = vec2(cos(ang), sin(ang)) * vSlide * slideAmt * master;
        spx -= slideVec;
    }
    vec2 suv = fx_uv(spx);
    // --- sampling with motion blur / blur operator / RGB split
    float blurMag = abs(vBlur) * (blurAmt / 100.0) * master;
    vec4 col;
    float motion = length(slideVec) * (slideBlur / 100.0) +
                   abs(scaleJump) * length(px - centre) *
                   (scaleBlur / 100.0);
    if (blurMag > 0.01 || motion > 1.5) {
        int bt = int(floor(blurType + 0.5));
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 16; ++i) {
            float tt = (float(i) + 0.5) / 16.0 - 0.5;
            vec2 off = vec2(0.0);
            if (motion > 1.5) {
                off += slideVec * tt * (slideBlur / 100.0) * 1.6;
                off += (px - centre) * scaleJump * tt *
                       (scaleBlur / 100.0) * 1.6;
            }
            if (blurMag > 0.01) {
                float r = blurMag * 34.0;
                if (bt == 0) {  // zoom blur toward centre
                    off += (centre - px) * tt * blurMag * 0.22;
                } else if (bt == 1) {  // directional
                    off += vec2(r * blurAspect, r / max(blurAspect, 0.1)) *
                           tt * 1.4;
                } else {  // box/disc
                    float a = float(i) * 2.39996323;
                    off += vec2(cos(a) * blurAspect, sin(a)) * r *
                           sqrt(abs(tt) * 2.0);
                }
            }
            float w = 1.0 - abs(tt) * 0.7;
            sum += tw_sample(suv + fx_uv(off)) * w;
            wsum += w;
        }
        col = sum / max(wsum, 1e-5);
        if (blurThresh > 0.5) {
            float l = fx_luma(col.rgb);
            float keep = smoothstep(blurThresh / 100.0,
                                    blurThresh / 100.0 + 0.25, l);
            col = mix(tw_sample(suv), col, keep);
        }
    } else {
        col = tw_sample(suv);
    }
    float split = rgbSplit * abs(vSlide) * master +
                  rgbSplit * 0.35 * abs(vColor) * master;
    if (split > 0.5) {
        vec2 sdir = length(slideVec) > 0.1 ? normalize(slideVec)
                                           : vec2(1.0, 0.0);
        vec4 cr = tw_sample(suv + fx_uv(sdir * split));
        vec4 cb = tw_sample(suv - fx_uv(sdir * split));
        col = vec4(cr.r, col.g, cb.b, col.a);
    }
    // --- time operator from the previous frame
    if (abs(vTime) > 0.001) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        int tm = int(floor(timeMode + 0.5));
        float k = clamp(abs(vTime) * (timeAmt / 100.0) * master, 0.0, 1.0);
        if (tm == 0) col = mix(col, hist, k);
        else if (tm == 1) col = mix(col, max(col, hist * 0.92), k * 0.8);
        else col = mix(col, hist, step(0.45, k) * 0.9);
    }
    // --- color + light operators
    if (abs(vColor) > 0.001) {
        float k = clamp(abs(vColor) * (colorAmt / 100.0) * master,
                        0.0, 1.0);
        vec4 st = fx_straight(col);
        int cm = int(floor(colorMode + 0.5));
        vec3 cc = st.rgb;
        if (cm == 0) {
            cc = fx_straight(twitchColor).rgb *
                 max(fx_luma(st.rgb), 0.04) * 1.7;
        } else if (cm == 1) {
            vec3 hsv = fx_rgb2hsv(max(st.rgb, vec3(0.0)));
            hsv.x = fract(hsv.x + vColor * 0.38);
            hsv.y = clamp(hsv.y * 1.5, 0.0, 1.0);
            cc = fx_hsv2rgb(hsv);
        } else if (cm == 2) {
            cc = vec3(1.0) - st.rgb;
        } else if (cm == 3) {
            cc = vColor > 0.0 ? st.rgb.gbr : st.rgb.brg;
        } else {
            float hk = floor(t * baseRate * colorSpeed / 100.0);
            vec3 rnd = fx_hsv2rgb(vec3(fx_hash(vec2(hk, float(colorSeed))),
                                       0.85, 1.0));
            cc = rnd * max(fx_luma(st.rgb), 0.05) * 1.8;
        }
        col = aurea_premultiply(vec4(mix(st.rgb, cc, k), st.a));
    }
    if (abs(vLight) > 0.001) {
        int lm = int(floor(lightMode + 0.5));
        float lv = vLight;
        if (lm == 0) lv = abs(vLight);
        else if (lm == 1) lv = -abs(vLight);
        float k = lv * (lightAmt / 100.0) * master;
        vec3 lc = fx_straight(lightColor).rgb;
        if (k > 0.0) col.rgb += lc * k * 0.85 * max(col.a, 0.35);
        else col.rgb *= max(1.0 + k * 0.9, 0.0);
    }
    if (twitchOnly > 0.5 && anyFire < 0.5) {
        col = vec4(0.0);
    }
    return vc_finish(col, uv, src, aurea_source);
}
