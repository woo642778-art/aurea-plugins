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

float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}

// ---- BCC Lens Flare core (own maths) ----
// Element-based flare in pixel space: HDR hot spot, translucent disc,
// rainbow halo ring, chroma ring/bands, disc + polygonal iris ghosts
// along the position-pivot axis with secondary reflections, a family
// of diffraction elements (spikes, star, caustics, fan/radial/spiral
// rays), anamorphic stripe with chromatic split, gate edge streak and
// lens dirt. Ext controls (ghost count/size/spread/saturation, halo
// width, streak, iris blades, chroma, dirt, seed, warmth) are always
// honoured; Ext: Flare Detail adds the secondary-reflection layer.
// Brightness follows the occlusion channel sampled at the light with
// a floor when no occlusion layer is connected, and fades off-screen.
float poly_shape(vec2 q_p, float q_sides, float q_rot) {
    vec2 q = fx_rot(q_p, -q_rot);
    float q_seg = 6.2831853 / q_sides;
    float q_a = mod(atan(q.y, q.x), q_seg) - q_seg * 0.5;
    return length(q) * cos(q_a) - cos(q_seg * 0.5);
}
vec3 cx_coat(vec3 base, float hueShift, float satBoost) {
    vec3 hsv = fx_rgb2hsv(max(base, vec3(0.0)));
    hsv.x = fract(hsv.x + hueShift);
    hsv.y = clamp(hsv.y * satBoost, 0.0, 1.0);
    hsv.z = max(hsv.z, 0.6);
    return fx_hsv2rgb(hsv);
}
float cx_streak_prof(float y, float th) {
    return exp(-pow(y / th, 2.0))
         + 0.42 * exp(-pow(y / (th * 3.5), 2.0))
         + 0.10 * exp(-abs(y) / (th * 9.0));
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    if (inputIsLinear < 0.5) src.rgb = fx_lin(fx_srgb(src.rgb));
    vec2 p = fx_px(uv);
    vec2 fp = fx_px(position);
    vec2 cp = fx_px(pivot);
    float res = clamp(aurea.region.w / 1080.0, 0.45, 2.0);
    float sc = (scale / 100.0) * res;
    float softK = mix(0.55, 1.9, clamp(softness / 100.0, 0.0, 1.0));
    vec2 d = p - fp;
    vec2 dAsp = vec2(d.x * 100.0 / max(aspect, 1.0), d.y);
    float dist = length(dAsp);
    float ang = atan(dAsp.y, dAsp.x) + angle;
    vec3 tint = cx_temp(flareColor.rgb, extWarmth / 100.0);
    float seedF = extSeedFlare;
    float blades = clamp(float(extIrisBlades), 3.0, 16.0);
    float chromaK = extChromaAmount / 100.0;
    vec3 flare = vec3(0.0);

    // Veiling glow under everything, cooling outward.
    {
        float gs = max(430.0 * sc * softK, 1.0);
        float g = 0.8 * exp(-pow(dist / (gs * 0.32), 1.6))
                + 0.34 * exp(-dist / (gs * 0.9))
                + 0.09 * exp(-dist / (gs * 2.3));
        vec3 gc = mix(tint * vec3(1.06, 0.98, 0.9),
                      tint * vec3(0.7, 0.84, 1.2),
                      clamp(dist / gs, 0.0, 1.0));
        flare += gc * g * 0.30;
    }
    if (elHotSpot > 0.5) {
        float cs = max(46.0 * sc * softK, 0.5);
        float core = 2.3 * exp(-pow(dist / (cs * 0.42), 2.0))
                   + 0.8 * exp(-dist / (cs * 0.92))
                   + 0.30 / (1.0 + pow(dist / (cs * 1.65), 2.2));
        flare += tint * core * 0.62;
    }
    if (elDisc > 0.5) {
        float dr = max(295.0 * sc, 1.0);
        float pd = dist - dr;
        float soft = dr * 0.30 * softK;
        float fill = 1.0 - smoothstep(-soft, soft, pd);
        float rim = exp(-pow(pd / max(dr * 0.07 * softK, 1.0), 2.0));
        float inner = 0.35 + 0.65 * smoothstep(-dr, -dr * 0.15, pd);
        vec3 dc = mix(tint, vec3(0.45, 0.65, 1.0), 0.5);
        flare += dc * (fill * inner * 0.13 + rim * 0.20);
    }
    if (elRing > 0.5) {
        float hr = 435.0 * sc;
        float hw = max(extHaloWidth * sc * softK, 0.5);
        float sep = hw * 0.4 * chromaK;
        vec3 rings = vec3(
            exp(-pow((dist - hr + sep) / (hw * 0.62), 2.0)),
            exp(-pow((dist - hr) / (hw * 0.62), 2.0)),
            exp(-pow((dist - hr - sep) / (hw * 0.62), 2.0)));
        float soft = exp(-pow((dist - hr) / (hw * 2.0), 2.0));
        float coat = 0.72 + 0.28 * cos(ang * 2.0)
                   + 0.18 * fx_noise(vec2(cos(ang), sin(ang)) * 2.4 + seedF);
        flare += cx_coat(mix(tint, vec3(1.0, 0.62, 0.36), 0.35),
                         clamp((dist - hr) / (hw * 3.0), -1.0, 1.0) * 0.08,
                         1.3) * (rings + vec3(soft * 0.32)) * coat * 0.30;
    }
    if (elChromaRing > 0.5) {
        float hr = 545.0 * sc;
        float hw = max(13.0 * sc * softK, 0.5);
        float sep = hw * (0.6 + chromaK * 0.9);
        vec3 rings = vec3(
            exp(-pow((dist - hr + sep) / hw, 2.0)),
            exp(-pow((dist - hr) / hw, 2.0)),
            exp(-pow((dist - hr - sep) / hw, 2.0)));
        flare += rings * chromaK * 0.16;
    }
    if (elChromaBands > 0.5) {
        float bands = 0.5 + 0.5 * sin(dist / max(14.0 * sc, 1.0));
        flare += fx_hsv2rgb(vec3(fract(dist / max(620.0 * sc, 1.0) + 0.55),
                                 0.8, 1.0))
               * bands * exp(-dist / max(560.0 * sc, 1.0))
               * chromaK * 0.10;
    }
    if (elCircle > 0.5) {
        vec2 cc = mix(fp, cp, 0.55);
        float cd = length(p - cc) - 150.0 * sc;
        float ring = exp(-pow(cd / max(9.0 * sc * softK, 0.5), 2.0));
        float fill = 1.0 - smoothstep(-40.0 * sc, 10.0 * sc, cd);
        flare += vec3(0.5, 0.75, 1.0) * (ring * 0.22 + fill * 0.05);
    }
    // Ghosts: soft discs and/or polygonal iris shapes on the axis.
    if (elCircles > 0.5 || elPolygons > 0.5) {
        vec2 axis = cp - fp;
        vec2 axisN = axis / max(length(axis), 1.0);
        vec2 perp = vec2(-axisN.y, axisN.x);
        int n = int(clamp(extGhostCount, 0.0, 16.0));
        for (int i = 0; i < 16; ++i) {
            if (i >= n) break;
            float fi = float(i);
            float tt = n > 1 ? fi / float(n - 1) : 0.5;
            float h1 = fx_hash(vec2(fi * 3.1, seedF));
            float h2 = fx_hash(vec2(fi * 7.7 + 4.0, seedF));
            float h3 = fx_hash(vec2(fi * 13.3 + 9.0, seedF));
            float k = mix(-0.05, 1.7 * extGhostSpread / 100.0,
                          pow(tt, 1.1)) + (h1 - 0.5) * 0.06;
            vec2 gp = cp + axis * k;
            vec2 gout = max(-gp, gp - aurea.region.zw);
            float gfade = 1.0 - smoothstep(0.0, 420.0 * res,
                                           max(gout.x, gout.y));
            if (gfade < 0.01) continue;
            float gr = max(extGhostSize * sc * (0.38 + 1.35 * h2) *
                           (0.7 + 0.5 * abs(k)), 1.0);
            vec3 gc = cx_coat(tint, 0.52 + (h1 - 0.5) * 0.36 + fi * 0.045,
                              extGhostSaturation / 55.0);
            float strength = (0.45 + 0.95 * h3) / (1.0 + fi * 0.10) * gfade;
            float soft = gr * 0.34 * softK * (0.5 + h3);
            if (elCircles > 0.5) {
                vec2 gd = p - gp;
                if (length(gd) < gr * 2.6) {
                    float pd = length(gd) - gr;
                    float fill = 1.0 - smoothstep(-soft, soft, pd);
                    float rim = exp(-pow(pd / max(soft * 0.45, 1.2), 2.0));
                    float inner = 0.4 + 0.6 * smoothstep(-gr, -gr * 0.1, pd);
                    flare += (gc * fill * inner * 0.26
                            + cx_coat(gc, 0.1 * chromaK, 1.5) * rim * 0.8)
                           * strength * 0.42;
                }
            }
            if (elPolygons > 0.5) {
                vec2 gp2 = cp + axis * (k + 0.045)
                         + perp * (h2 - 0.5) * 30.0 * sc;
                vec2 gd = p - gp2;
                float pr = gr * 0.72;
                if (length(gd) < pr * 2.6) {
                    float pd = poly_shape(gd / pr, blades,
                                          radians(extIrisRotation)
                                          + h1 * 0.9) * pr;
                    float fill = 1.0 - smoothstep(-soft * 0.7,
                                                  soft * 0.7, pd);
                    float rim = exp(-pow(pd / max(soft * 0.32, 1.0), 2.0));
                    flare += (cx_coat(gc, 0.16, 1.4) * fill * 0.22
                            + cx_coat(gc, -0.12, 1.55) * rim * 0.85)
                           * strength * 0.40;
                }
            }
            if (extFlareOn > 0.5) {
                vec2 sp = gp + axis * 0.055
                        + perp * (h2 - 0.5) * 64.0 * sc;
                float sr = gr * (0.15 + 0.22 * h1);
                vec2 sdd = p - sp;
                if (length(sdd) < sr * 3.0) {
                    float spd = poly_shape(sdd / sr, blades, -h2) * sr;
                    float sfill = 1.0 - smoothstep(-sr * 0.35, sr * 0.35,
                                                   spd);
                    float srim = exp(-pow(spd / max(sr * 0.16, 1.0), 2.0));
                    flare += cx_coat(tint, (h2 - 0.5) * 0.55 + 0.5, 1.5) *
                             (sfill * 0.2 + srim * 0.7) * strength * 0.26;
                }
            }
        }
    }
    if (elPolygon > 0.5) {
        vec2 pc = cp + (cp - fp) * 0.35;
        vec2 gd = p - pc;
        float pr = max(195.0 * sc, 1.0);
        float pd = poly_shape(gd / pr, blades,
                              radians(extIrisRotation)) * pr;
        float soft = pr * 0.22 * softK;
        float fill = 1.0 - smoothstep(-soft, soft, pd);
        float rim = exp(-pow(pd / max(soft * 0.4, 1.2), 2.0));
        float inner = 0.4 + 0.6 * smoothstep(-pr, -pr * 0.1, pd);
        flare += cx_coat(mix(tint, vec3(0.4, 0.9, 0.6), 0.5), 0.0, 1.3)
               * (fill * inner * 0.20 + rim * 0.42);
    }
    if (elEllipse > 0.5) {
        float ed = length(vec2(dAsp.x * 0.55, dAsp.y * 1.6)) - 320.0 * sc;
        flare += tint * exp(-pow(ed / max(16.0 * sc * softK, 0.5), 2.0))
               * 0.20;
    }
    // Diffraction family.
    float rl = max(620.0 * sc, 1.0);
    float rfall = exp(-dist / (rl * 0.95)) /
                  (1.0 + pow(dist / (rl * 0.32), 2.0));
    if (elSpikes > 0.5 || elStar > 0.5 || elRandomSpikes > 0.5) {
        float nn = elStar > 0.5 ? blades : 4.0;
        float spikeId = floor((ang / 6.2831853 + 0.5) * nn);
        float rnd = elRandomSpikes > 0.5
            ? 0.45 + 0.95 * fx_hash(vec2(spikeId, seedF)) : 0.85;
        float spike = pow(abs(cos(ang * nn * 0.5)), 46.0)
                    + 0.45 * pow(abs(cos(ang * nn * 0.5 + 1.5708)), 110.0);
        flare += tint * spike * rfall * rnd * 0.85;
    }
    if (elStarCaustic > 0.5) {
        float sc2 = pow(abs(cos(ang * blades * 0.5)), 22.0);
        flare += cx_coat(tint, 0.12, 1.3) * sc2
               * exp(-dist / max(480.0 * sc, 1.0)) * 0.5;
    }
    if (elCaustic > 0.5) {
        float ca = pow(abs(sin(ang * 3.0 + dist / max(46.0 * sc, 1.0))),
                       6.0);
        flare += tint * ca * exp(-dist / max(520.0 * sc, 1.0)) * 0.35;
    }
    if (elFanRays > 0.5) {
        float fan = pow(0.5 + 0.5 * sin(ang * 18.0 + seedF), 3.0);
        flare += tint * fan * exp(-dist / max(560.0 * sc, 1.0)) * 0.22;
    }
    if (elRadialStreaks > 0.5) {
        float rs = pow(0.5 + 0.5 * sin(ang * 42.0 + seedF), 8.0);
        flare += tint * rs * exp(-dist / max(480.0 * sc, 1.0)) * 0.28;
    }
    if (elSpiralRays > 0.5) {
        float sp = pow(0.5 + 0.5 * sin(ang * 5.0
                                       + dist / max(38.0 * sc, 1.0)), 4.0);
        flare += tint * sp * exp(-dist / max(540.0 * sc, 1.0)) * 0.24;
    }
    // Anamorphic stripe + gate edge streak.
    if (elStripe > 0.5 || elEdgeStreak > 0.5) {
        vec2 sd = fx_rot(d, -angle);
        float len = max(extStreakLength * 9.0 * sc, 1.0);
        float th = max(4.2 * sc * softK, 0.3);
        float along = 1.0 / (1.0 + pow(abs(sd.x) / (len * 0.34), 2.6));
        vec3 prof = vec3(cx_streak_prof(sd.y + th * 0.85, th),
                         cx_streak_prof(sd.y, th),
                         cx_streak_prof(sd.y - th * 0.85, th));
        vec3 scol = mix(tint, vec3(0.55, 0.75, 1.0), 0.5);
        if (elStripe > 0.5)
            flare += scol * prof * along
                   * (extStreakAmount / 100.0) * 0.75;
        if (elEdgeStreak > 0.5) {
            vec2 edgeDist = min(fp, aurea.region.zw - fp);
            float gate = 1.0 - smoothstep(0.0, aurea.region.w * 0.35,
                                          min(edgeDist.x, edgeDist.y));
            flare += vec3(0.6, 0.8, 1.0) * prof * along
                   * (0.25 + gate * 0.85) * 0.6;
        }
    }
    // Lens dirt lit by the glow.
    if (extDirtAmount > 0.5) {
        vec2 dp = p / max(extDirtSize * res, 1.0) + vec2(seedF * 5.3);
        vec2 id; float edgeD;
        float cd = fx_voronoi(dp, id, edgeD);
        float speck = (1.0 - smoothstep(0.04, 0.40, cd)) *
                      step(0.42, fx_hash(id + seedF));
        float smudge = smoothstep(0.55, 0.95,
            fx_fbm(p / max(extDirtSize * res * 2.6, 1.0) + seedF, 4));
        float lit = exp(-dist / max(430.0 * sc, 1.0));
        flare += tint * (speck * 0.8 + smudge * speck * 0.85
                         + smudge * 0.09) * lit
               * (extDirtAmount / 100.0) * 0.55;
    }
    // Occlusion from the chosen channel at the light position.
    vec4 occSrc = occlusionSource_connected
        ? fx_straight(textureLod(occlusionSource, position, 0.0))
        : cx_straight(position);
    float occV = cx_chan(occSrc, occlusionChannel);
    if (occlusionInvert > 0.5) occV = 1.0 - occV;
    float occK = smoothstep(occlusionThreshold / 100.0
                            - occlusionSoftness / 200.0,
                            occlusionThreshold / 100.0
                            + occlusionSoftness / 200.0 + 0.001, occV);
    float occ = occlusionSource_connected
        ? mix(0.05, 1.15, occK)
        : mix(0.58, 1.28, occK);
    vec2 outside = max(-fp, fp - aurea.region.zw);
    float edge = 1.0 - smoothstep(0.0, aurea.region.w * 0.45,
                                  max(outside.x, outside.y));
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed / 10.0, seedF))
                         - 0.5) * flickerAmount / 100.0;
    flare *= (brightness / 100.0) * 1.15 * occ * edge * flick;
    flare = flare / (1.0 + max(flare - vec3(1.7), vec3(0.0)) * 0.30);
    vec3 col = blend < 0.5 ? src.rgb + flare
                           : fx_blend(src.rgb, flare, 3.0);
    float q_a = clamp(src.a + fx_luma(flare) * extPreserveAlpha / 100.0
                      * (1.0 - src.a), 0.0, 1.0);
    col = mix(col, src.rgb, extMixOriginalFlare / 100.0);
    return fx_out(vec4(col, q_a));
}
