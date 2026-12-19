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

vec4 mm_finish(vec4 fxCol, vec4 srcCol, vec2 uv) {
    vec3 c = fxCol.rgb / max(fxCol.a, 1e-4);
    c += finBrightness / 100.0;
    c = (c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    float l = fx_luma(c);
    c = mix(vec3(l), c, 1.0 + finSaturation / 100.0);
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    hsv.x = fract(hsv.x + finHue / 360.0);
    c = fx_hsv2rgb(hsv);
    c = pow(max(c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    c += fx_bright(vec4(c, 1.0), 0.6, 0.4).rgb * finGlow / 100.0;
    float gr = fx_hash(floor(uv * aurea.region.zw) + floor(aurea.time.x * 24.0)) - 0.5;
    c += gr * finGrain / 100.0 * 0.25;
    vec2 d = uv - 0.5;
    c *= 1.0 - finVignette / 100.0 * smoothstep(0.25, 0.85, length(d) * 1.4);
    vec4 outCol = vec4(c * fxCol.a, fxCol.a);
    vec4 blended = fx_composite(outCol, srcCol, finBlend);
    return mix(srcCol, blended, finMix / 100.0);
}

float mm_flake(vec2 rel, float radius, float rot, float shape) {
    float d = length(rel) / max(radius, 0.5);
    float soft = exp(-d * d * mix(1.2, 4.0, 1.0 - softness / 100.0));
    if (shape < 0.5) return soft;
    vec2 q = fx_rot(rel, rot) / max(radius, 0.5);
    float ang = atan(q.y, q.x);
    float arms = pow(abs(cos(ang * 3.0)), mix(2.0, 14.0, crystalDetail / 100.0));
    float crystal = arms * smoothstep(1.0, 0.15, d) + soft * 0.35;
    if (shape < 1.5) return crystal;
    float hex = smoothstep(1.0, 0.8, max(abs(q.x) * 0.866 + abs(q.y) * 0.5, abs(q.y)));
    if (shape < 2.5) return hex * (0.55 + 0.45 * soft);
    float star = pow(abs(cos(ang * 2.5)), 6.0) * smoothstep(1.0, 0.1, d);
    return star + soft * 0.3;
}
float mm_snow_layer(vec2 px, float layer, float t, vec2 res) {
    float density = clamp(amount / 50000.0, 0.0, 1.0);
    float cell = mix(110.0, 18.0, pow(density, 0.6)) * (1.0 + layer * 0.6);
    vec2 id = floor(px / cell);
    float acc = 0.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 cellId = id + vec2(float(i), float(j));
            vec2 rnd = fx_hash2(cellId * 2.3 + layer * 47.0 + seed);
            if (rnd.x > 0.2 + density * 0.8) continue;
            float spd = speed * (1.0 - layer * 0.25) *
                        (1.0 + (rnd.y - 0.5) * speedVariation / 50.0);
            float fall = fract(rnd.y + t * max(spd, 1.0) / max(res.y, 1.0) +
                               phase * 0.01);
            float wob = sin(t * frequency * 6.2831 + rnd.x * 6.2831) *
                        amplitude * (1.0 - layer * 0.3);
            vec2 center = (cellId + vec2(rnd.x, fall * 1.5 - 0.25)) * cell;
            center.x += wob + wind * t * 0.12 +
                        sin(t * gustSpeed * 6.2831 + layer) * gustAmount * 0.8;
            float radius = flakeSize * 0.5 * (1.0 - layer * 0.28) *
                           (1.0 + (rnd.x - 0.5) * sizeVariation / 50.0) +
                           depthBlur * layer * 0.35;
            float rot = radians(rotation) * t + rnd.y * 6.2831;
            float tw = 1.0 - twinkle / 100.0 * 0.6 *
                       (0.5 + 0.5 * sin(t * 7.0 + rnd.x * 40.0));
            acc += mm_flake(px - center, max(radius, 0.6), rot, flakeShape) *
                   tw * (1.0 - layer * depthFade / 140.0);
        }
    }
    return acc;
}
vec4 cc_v3_base_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 res = aurea.region.zw;
    vec2 px = uv * res;
    float t = aurea.time.x * timeScale / 100.0;
    if (loopable > 0.5) t = mod(t, max(loopDuration, 0.1));
    vec2 ec = emitterCenter * res;
    vec2 half_ = res * vec2(emitterWidth, emitterHeight) / 200.0;
    float emitMask = smoothstep(1.0, 0.85, abs(px.x - ec.x) / max(half_.x, 1.0)) *
                     smoothstep(1.0, 0.85, abs(px.y - ec.y) / max(half_.y, 1.0));
    float snow = 0.0;
    int layers = int(clamp(depthLayers, 1.0, 5.0));
    int maxLayers = quality > 66.0 ? layers : (quality > 33.0 ? min(layers, 3) : 2);
    for (int l = 0; l < 5; l++) {
        if (l >= maxLayers) break;
        snow += mm_snow_layer(px, float(l), t, res);
    }
    snow *= emitMask * opacity / 100.0;
    snow *= smoothstep(groundLevel / 100.0 + 0.02, groundLevel / 100.0 - 0.05, uv.y);
    snow *= mix(1.0, smoothstep(0.0, 0.35, uv.y), fadeTop / 100.0);
    snow *= mix(1.0, smoothstep(1.0, 0.65, uv.y), fadeBottom / 100.0);
    float ground = accumulation / 100.0 *
        smoothstep(groundLevel / 100.0 - 0.08, groundLevel / 100.0, uv.y) *
        (0.7 + 0.3 * fx_noise(vec2(px.x * 0.02, seed)));
    vec4 bg = fx_blur_src(uv, bgBlur, 16);
    vec3 bgRgb = bg.rgb / max(bg.a, 1e-4);
    bgRgb *= 1.0 - bgDarken / 100.0;
    bgRgb = mix(bgRgb, bgRgb * vec3(0.82, 0.9, 1.12), bgBlue / 100.0);
    bg = vec4(bgRgb * bg.a, bg.a);
    float depthGate = clamp(0.5 + sourceDepth / 100.0, 0.0, 1.0);
    float vis = mix(1.0, 1.0 - src.a * 0.85, 1.0 - depthGate);
    float a = clamp(snow * vis + ground, 0.0, 1.0);
    vec3 flakeRgb = flakeColor.rgb * (0.8 + highlight / 100.0);
    vec4 snowCol = vec4(flakeRgb * a, a);
    vec4 shadowCol = vec4(vec3(0.0), a * shadowAmount / 100.0);
    vec4 comp = fx_composite(shadowCol, bg, 0.0);
    if (compositeOriginal > 0.5) {
        float mode = transferMode < 0.5 ? 0.0 : (transferMode < 1.5 ? 8.0 :
                     (transferMode < 2.5 ? 3.0 : 1.0));
        comp = fx_composite(snowCol, comp, mode);
    } else {
        comp = snowCol;
    }
    if (viewMode > 1.5) comp = vec4(vec3(a), 1.0);
    else if (viewMode > 0.5) comp = snowCol;
    return mm_finish(comp, src, uv);
}

// ---- v3 extension layer (Detail / Colour Ext / Matte / Output) ----
vec4 cc_v3_apply(vec2 q_uv) {
    vec2 q_p = q_uv - vec2(0.5);
    float q_sc = max(outScale * 0.01, 0.01);
    q_p = fx_rot(q_p, -outRotation) / q_sc;
    if (flipMode > 0.5 && flipMode < 1.5) q_p.x = -q_p.x;
    else if (flipMode > 1.5 && flipMode < 2.5) q_p.y = -q_p.y;
    else if (flipMode > 2.5) q_p = -q_p;
    vec2 q_suv = q_p + outOffset;
    vec4 q_eff = cc_v3_base_main(q_suv);
    vec4 q_c = fx_straight(q_eff);
    vec4 q_src = fx_src(q_suv);
    vec4 q_ss = fx_straight(q_src);
    // Detail: source high-frequency detail, clarity and edge glow.
    if (detailSharpen > 0.5 || clarityAmount != 0.0 || edgeGlowAmount > 0.5) {
        float q_r = max(detailRadius, 0.5);
        vec3 q_blur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_r, 0.0)))).rgb
                     + fx_straight(fx_src(q_suv - fx_uv(vec2(q_r, 0.0)))).rgb
                     + fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_r)))).rgb
                     + fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_r)))).rgb) * 0.25;
        vec3 q_hp = q_ss.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(detailThreshold * 0.002,
                                  detailThreshold * 0.002 + 0.05, q_mag);
        q_c.rgb += q_hp * (detailSharpen * 0.01) * q_gate * q_c.a;
        float q_cr = max(clarityRadius, 1.0);
        vec3 q_cblur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_cr, 0.0)))).rgb
                      + fx_straight(fx_src(q_suv - fx_uv(vec2(q_cr, 0.0)))).rgb
                      + fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_cr)))).rgb
                      + fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_cr)))).rgb) * 0.25;
        float q_mid = 1.0 - abs(clamp(fx_luma(q_c.rgb), 0.0, 1.0) * 2.0 - 1.0);
        q_c.rgb += (q_ss.rgb - q_cblur) * (clarityAmount * 0.01) * q_mid;
        q_c.rgb += detailEdgeColor.rgb * q_mag * (edgeGlowAmount * 0.01)
                 * smoothstep(edgeGlowThreshold * 0.002,
                              edgeGlowThreshold * 0.002 + 0.08, q_mag);
    }
    // Colour Ext: vibrance, levels, split tone, channel mix.
    float q_l = fx_luma(q_c.rgb);
    float q_sat = max(max(q_c.r, q_c.g), q_c.b) - min(min(q_c.r, q_c.g), q_c.b);
    q_c.rgb = mix(vec3(q_l), q_c.rgb,
                  1.0 + (vibrance * 0.01) * (1.0 - clamp(q_sat, 0.0, 1.0)));
    float q_bp = extBlackPoint * 0.01;
    float q_wp = max(extWhitePoint * 0.01, q_bp + 0.05);
    q_c.rgb = clamp((q_c.rgb - vec3(q_bp)) / (q_wp - q_bp), vec3(0.0), vec3(8.0));
    float q_bal = splitBalance * 0.005;
    float q_sh = clamp(1.0 - q_l * 2.0 + q_bal, 0.0, 1.0);
    float q_hi = clamp(q_l * 2.0 - 1.0 + q_bal, 0.0, 1.0);
    q_c.rgb = mix(q_c.rgb, extShadowTint.rgb * (0.25 + q_l),
                  q_sh * extShadowTintAmt * 0.01);
    q_c.rgb = mix(q_c.rgb, highlightTintColor.rgb * (0.5 + q_l * 0.5),
                  q_hi * highlightTintAmount * 0.01);
    int q_cm = int(floor(channelMix + 0.5));
    if (q_cm == 1) q_c.rgb = q_c.bgr;
    else if (q_cm == 2) q_c.rgb = q_c.grb;
    else if (q_cm == 3) q_c.rgb = q_c.rbg;
    else if (q_cm == 4) q_c.rgb = vec3(q_c.r);
    else if (q_cm == 5) q_c.rgb = vec3(q_c.g);
    else if (q_cm == 6) q_c.rgb = vec3(q_c.b);
    // Output: chromatic aberration from source, posterize, dither.
    if (caAmount > 0.01) {
        vec2 q_off = fx_dir(caAngle) * caAmount;
        vec3 q_ca = vec3(fx_straight(fx_src(q_suv + fx_uv(q_off))).r,
                         q_c.g,
                         fx_straight(fx_src(q_suv - fx_uv(q_off))).b);
        q_c.rgb = mix(q_c.rgb, q_ca, clamp(q_c.a, 0.0, 1.0));
    }
    if (posterizeMix > 0.5) {
        float q_lv = max(outPosterizeLevels - 1.0, 1.0);
        vec3 q_post = floor(clamp(q_c.rgb, 0.0, 1.0) * q_lv + 0.5) / q_lv;
        q_c.rgb = mix(q_c.rgb, q_post, posterizeMix * 0.01);
    }
    if (outDitherAmount > 0.5) {
        float q_d = fx_hash(floor(fx_px(q_uv))) - 0.5;
        q_c.rgb += vec3(q_d) * (outDitherAmount * 0.01) * 0.08;
    }
    // Matte: alpha shaping, mask, background.
    float q_a = q_c.a;
    if (alphaChoke != 0.0 || alphaFeather > 0.01) {
        float q_cr2 = max(abs(alphaChoke), alphaFeather);
        float q_na = (fx_src(q_suv + fx_uv(vec2(q_cr2, 0.0))).a
                    + fx_src(q_suv - fx_uv(vec2(q_cr2, 0.0))).a
                    + fx_src(q_suv + fx_uv(vec2(0.0, q_cr2))).a
                    + fx_src(q_suv - fx_uv(vec2(0.0, q_cr2))).a) * 0.25;
        float q_mixv = clamp(alphaFeather / max(q_cr2, 0.01), 0.0, 1.0);
        q_a = mix(q_a, q_na, q_mixv * 0.75);
        q_a = clamp(q_a + alphaChoke * 0.02 * (q_na - 0.5), 0.0, 1.0);
    }
    q_a = pow(clamp(q_a, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    q_a = clamp(q_a * alphaGain * 0.01, 0.0, 1.0);
    int q_ms = int(floor(maskSource + 0.5));
    if (q_ms > 0) {
        float q_m = q_src.a;
        if (q_ms == 2) q_m = clamp(fx_luma(q_ss.rgb), 0.0, 1.0);
        else if (q_ms == 3) q_m = 1.0 - clamp(fx_luma(q_ss.rgb), 0.0, 1.0);
        else if (q_ms == 4) q_m = q_c.a;
        float q_soft = max(maskSoftness * 0.01, 0.001);
        q_m = smoothstep(0.5 - q_soft, 0.5 + q_soft, q_m);
        if (maskInvert > 0.5) q_m = 1.0 - q_m;
        q_a *= mix(1.0, q_m, maskAmount * 0.01);
    }
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    if (bgAmount > 0.5) {
        q_rgb = mix(q_rgb, bgColor.rgb, (1.0 - q_a) * bgAmount * 0.01);
        q_a = mix(q_a, 1.0, bgAmount * 0.01);
    }
    return fx_out(vec4(q_rgb, clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return cc_v3_apply(uv); }
