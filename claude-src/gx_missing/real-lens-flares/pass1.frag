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

// ---- Real Lens Flares core (own maths) ----
// Lens-simulation style elements derived from one light source: a
// light ball with glowball falloff, aperture starburst with diffraction
// ripple, multi-ring rainbow halo, coating-coloured reflection ghosts
// (discs and polygonal iris shapes) along the light-centre axis with
// small secondary reflections, a faint anamorphic streak, veiling
// glare and schmutz (lens dirt) lit by the glow. s1..s10 map to
// density / ghost falloff / amount / diffusion / drift / source blur /
// highlight glow / hue / saturation. Brightness follows the source
// luminance at the light position and fades off-screen.
float rl_poly(vec2 p, float r, float sides, float rot) {
    vec2 q = fx_rot(p, -rot);
    float seg = 6.2831853 / sides;
    float a = mod(atan(q.y, q.x), seg) - seg * 0.5;
    return length(q) * cos(a) - r * cos(seg * 0.5);
}
vec3 rl_coat(vec3 base, float hueShift, float satBoost) {
    vec3 hsv = fx_rgb2hsv(max(base, vec3(0.0)));
    hsv.x = fract(hsv.x + hueShift);
    hsv.y = clamp(hsv.y * satBoost, 0.0, 1.0);
    hsv.z = max(hsv.z, 0.6);
    return fx_hsv2rgb(hsv);
}
float rl_streak_prof(float y, float th) {
    return exp(-pow(y / th, 2.0))
         + 0.4 * exp(-pow(y / (th * 3.6), 2.0))
         + 0.09 * exp(-abs(y) / (th * 10.0));
}
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 p = fx_px(uv);
    float res = clamp(aurea.region.w / 1080.0, 0.45, 2.0);
    float sc = max(scaleAmt, 0.05) * res;
    vec2 fp = fx_px(centerPt);
    vec2 cp = fx_px(xPos);
    // Slow source drift (zero at t = 0).
    fp += vec2(sin(t * 0.23) * s5, (cos(t * 0.17) - 1.0) * s6)
        * 12.0 * res;
    vec4 src = sx_srcS(uv);
    // Diffusion: a whisper of blurred source under the flare.
    vec3 base = src.rgb;
    if (s7 > 0.01) {
        vec4 bl = fx_straight(fx_blur_src(uv, max(radius * s4 * 0.7, 1.0), 16));
        base = mix(base, bl.rgb, clamp(s7, 0.0, 1.0) * 0.65);
    }
    // Occlusion / off-screen behaviour from the plate itself.
    float lumAt = 0.0;
    for (int i = 0; i < 5; ++i) {
        vec2 off = i == 0 ? vec2(0.0)
                 : vec2(i == 1 || i == 2 ? (i == 1 ? 16.0 : -16.0) : 0.0,
                        i >= 3 ? (i == 3 ? 16.0 : -16.0) : 0.0);
        vec4 c = fx_straight(fx_src(fx_uv(fp + off * res)));
        lumAt += fx_luma(c.rgb) * c.a;
    }
    lumAt *= 0.2;
    float occ = mix(0.55, 1.3,
                    smoothstep(threshold * 0.12, threshold + 0.28, lumAt));
    vec2 outside = max(-fp, fp - aurea.region.zw);
    float edge = 1.0 - smoothstep(0.0, aurea.region.w * 0.45,
                                  max(outside.x, outside.y));
    // Gate flare: elements swell as the light nears the frame edge.
    vec2 edgeDist = min(fp, aurea.region.zw - fp);
    float gate = 1.0 + 0.55 * (1.0 - smoothstep(0.0, aurea.region.w * 0.30,
                                                min(edgeDist.x, edgeDist.y)));
    float master = s3 * 1.9 * occ * edge;
    vec2 d = p - fp;
    float dist = length(d);
    float ang = atan(d.y, d.x);
    vec3 coreCol = fx_straight(colorA).rgb;
    vec3 ghostCol = fx_straight(colorB).rgb;
    vec3 flare = vec3(0.0);

    // Glowball + veiling glare, sized by diffusion.
    float gs = max(radius * 9.0 * s4 * sc, 1.0);
    float glow = 0.85 * exp(-pow(dist / (gs * 0.30), 1.6))
               + 0.36 * exp(-dist / (gs * 0.85))
               + 0.10 * exp(-dist / (gs * 2.3));
    vec3 glowCol = mix(coreCol, ghostCol * 1.6, clamp(dist / gs, 0.0, 1.0));
    flare += glowCol * glow * glowAmt * s8 * 0.38;
    // Light ball: soft-edged disc with HDR centre and power skirt.
    {
        float cs = max(radius * sc, 0.5);
        float soft = mix(0.25, 1.6, clamp(softness, 0.0, 1.0));
        float ball = 1.0 - smoothstep(cs * (0.55 - soft * 0.18),
                                      cs * (0.55 + soft * 0.55), dist);
        float core = 2.3 * exp(-pow(dist / (cs * 0.40), 2.0))
                   + 0.8 * exp(-dist / (cs * 0.95))
                   + 0.30 / (1.0 + pow(dist / (cs * 1.7), 2.2));
        flare += coreCol * (core + ball * 0.55) * 0.62;
    }
    // Starburst: aperture-blade spikes with per-spike length variation
    // and a faint diffraction ripple along each spike.
    {
        float blades = 6.0 + mod(floor(seed), 5.0);
        float spikeId = floor((ang / 6.2831853 + 0.5) * blades);
        float rnd = 0.6 + 0.7 * fx_hash(vec2(spikeId, seed));
        float spike = pow(abs(cos(ang * blades * 0.5)), 42.0)
                    + 0.4 * pow(abs(cos(ang * blades * 0.5 + 1.5708)), 90.0);
        float sl = max(radius * 13.0 * sc * rnd, 1.0);
        float fall = exp(-dist / (sl * 0.85)) /
                     (1.0 + pow(dist / (sl * 0.30), 2.0));
        float ripple = 0.85 + 0.15 * sin(dist * 0.30 / res - t * 1.5);
        flare += mix(coreCol, vec3(1.0), 0.35) * spike * fall * ripple
               * s8 * 0.55;
    }
    // Anamorphic streak, blue-leaning, chromatic split, gate-boosted.
    {
        vec2 sd = fx_rot(d, -angleCtrl);
        float len = aurea.region.z * 0.62 * sc;
        float th = max(3.2 * res * (0.6 + s4 * 0.4), 0.3);
        float along = 1.0 / (1.0 + pow(abs(sd.x) / (len * 0.34), 2.6));
        vec3 prof = vec3(rl_streak_prof(sd.y + th * 0.85, th),
                         rl_streak_prof(sd.y, th),
                         rl_streak_prof(sd.y - th * 0.85, th));
        vec3 scol = mix(ghostCol * 1.7, vec3(0.75, 0.85, 1.0), 0.45);
        flare += scol * prof * along * s8 * 0.26 * gate;
    }
    // Halo: three rainbow rings around the light, diffusion-widened,
    // coating variation around the circumference.
    {
        float hr = 350.0 * sc;
        float hw = max(16.0 * s4 * sc, 0.5);
        vec3 rings = vec3(0.0);
        for (int i = 0; i < 3; ++i) {
            float fi = float(i);
            float rr = hr * (0.82 + fi * 0.17);
            rings += vec3(
                exp(-pow((dist - rr + hw * 0.4) / (hw * 0.62), 2.0)),
                exp(-pow((dist - rr) / (hw * 0.62), 2.0)),
                exp(-pow((dist - rr - hw * 0.4) / (hw * 0.62), 2.0)))
                * (0.55 - fi * 0.14);
        }
        float coat = 0.7 + 0.3 * cos(ang * 2.0 + seed)
                   + 0.2 * fx_noise(vec2(cos(ang), sin(ang)) * 2.2 + seed);
        flare += rl_coat(ghostCol, clamp((dist - hr) / (hw * 4.0),
                                         -1.0, 1.0) * 0.09, 1.35)
               * rings * coat * (0.16 + edgeAmt * 0.22) * gate;
    }
    // Reflection ghosts along the axis: count from density, alpha
    // decay from ghost falloff, mixed disc / iris shapes, coating hues,
    // plus small secondary reflections offset off-axis.
    {
        vec2 axis = cp - fp;
        vec2 axisN = axis / max(length(axis), 1.0);
        vec2 perp = vec2(-axisN.y, axisN.x);
        int n = int(clamp(4.0 + s1 * 3.5, 2.0, 14.0));
        float sides = 6.0 + mod(floor(seed * 1.7), 3.0) * 2.0;
        for (int i = 0; i < 14; ++i) {
            if (i >= n) break;
            float fi = float(i);
            float tt = n > 1 ? fi / float(n - 1) : 0.5;
            float h1 = fx_hash(vec2(fi * 3.7, seed));
            float h2 = fx_hash(vec2(fi * 8.3 + 2.0, seed));
            float h3 = fx_hash(vec2(fi * 14.9 + 6.0, seed));
            float k = mix(-0.08, 1.75, pow(tt, 1.1)) + (h1 - 0.5) * 0.06;
            vec2 gp = cp + axis * k;
            vec2 gout = max(-gp, gp - aurea.region.zw);
            float gfade = 1.0 - smoothstep(0.0, 420.0 * res,
                                           max(gout.x, gout.y));
            if (gfade < 0.01) continue;
            float gr = max(radius * 2.1 * sc * (0.35 + 1.5 * h2) *
                           (0.7 + 0.55 * abs(k)), 1.0);
            vec2 gd = p - gp;
            if (length(gd) > gr * 2.6) continue;
            float soft = gr * mix(0.08, 0.6, clamp(softness, 0.0, 1.0))
                       * (0.45 + s4 * 0.45) * (0.5 + h3);
            float pd = mix(length(gd) - gr,
                           rl_poly(gd, gr, sides, h1 * 1.2 + angleCtrl),
                           step(0.4, h3));
            float fill = 1.0 - smoothstep(-soft, soft, pd);
            float rim = exp(-pow(pd / max(soft * 0.45, 1.2), 2.0));
            float inner = 0.4 + 0.6 * smoothstep(-gr, -gr * 0.1, pd);
            vec3 gc = rl_coat(ghostCol, (h1 - 0.5) * 0.38 + fi * 0.05, 1.4);
            float decay = pow(1.0 / (1.0 + fi * 0.22), 0.4 + s2 * 1.6);
            float strength = (0.5 + 0.95 * h3) * decay * gfade;
            flare += (gc * fill * inner * 0.30
                    + rl_coat(gc, 0.10, 1.5) * rim * 0.85
                      * (0.5 + edgeAmt * 0.7)) * strength * 0.42;
            vec2 sp = gp + axis * 0.05 + perp * (h2 - 0.5) * 70.0 * sc;
            float sr = gr * (0.15 + 0.22 * h1);
            vec2 sdd = p - sp;
            if (length(sdd) < sr * 3.0) {
                float spd = rl_poly(sdd, sr, sides, -h2);
                float sfill = 1.0 - smoothstep(-sr * 0.35, sr * 0.35, spd);
                float srim = exp(-pow(spd / max(sr * 0.16, 1.0), 2.0));
                flare += rl_coat(ghostCol, (h2 - 0.5) * 0.55, 1.5) *
                         (sfill * 0.22 + srim * 0.7) * strength * 0.28;
            }
        }
    }
    // Schmutz: specks and smudges sparkling inside the glow.
    if (noiseAmt > 0.01) {
        vec2 dp = p / max(46.0 * res, 1.0) + vec2(seed * 5.3);
        vec2 id; float edgeD;
        float cd = fx_voronoi(dp, id, edgeD);
        float speck = (1.0 - smoothstep(0.04, 0.40, cd)) *
                      step(0.4, fx_hash(id + seed));
        float smudge = smoothstep(0.52, 0.95,
            fx_fbm(p / (120.0 * res) + seed, 4));
        float lit = exp(-dist / max(gs * 0.8, 1.0));
        flare += mix(coreCol, vec3(1.0), 0.4) *
                 (speck * 0.8 + smudge * speck * 0.9 + smudge * 0.10) *
                 lit * noiseAmt * 1.1;
    }
    flare = sx_hsvAdj(max(flare, vec3(0.0)), s9, s10);
    flare *= master;
    flare = flare / (1.0 + max(flare - vec3(1.7), vec3(0.0)) * 0.30);
    vec3 c = base + flare;
    if (invertAmt > 0.5) c = mix(c, vec3(1.0) - clamp(c, 0.0, 1.0), 0.85);
    if (modeSel > 2.5) c = mix(c, vec3(sx_lum(c)), 0.7);
    else if (modeSel > 1.5) c = mix(c, c.bgr, 0.55);
    else if (modeSel > 0.5) c = sx_hsvAdj(c, angleCtrl * 0.35,
                                           1.0 + edgeAmt * 0.25);
    c = mix(src.rgb, c, clamp(amount, 0.0, 1.0));
    float a = clamp(src.a + clamp(fx_luma(flare), 0.0, 1.0) * (1.0 - src.a),
                    0.0, 1.0) * alphaAmt;
    return fx_out(vec4(max(c, vec3(0.0)), clamp(a, 0.0, 1.0)));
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
        q.rgb *= 1.0 - xScan * 0.01 * q_s * 0.6;
    }
    if (xGrid > 0.5) {
        vec2 q_g = abs(fract(q_uv * xGrid) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        q.rgb *= 1.0 - q_line * 0.35;
        q.a = clamp(max(q.a, q_line * 0.35), 0.0, 1.0);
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
