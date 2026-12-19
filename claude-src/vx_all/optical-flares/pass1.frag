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

float of_poly_dist(vec2 p, float r, float sides, float rot) {
    vec2 q = fx_rot(p, -rot);
    float seg = 6.2831853 / sides;
    float a = mod(atan(q.y, q.x), seg) - seg * 0.5;
    return length(q) * cos(a) - r * cos(seg * 0.5);
}
vec2 of_flare_px() {
    if (positionMode > 0.5 && aurea_layer_valid(lightLayer)) {
        vec3 lp = aurea_layer_position(lightLayer);
        vec3 cp = aurea_camera_position();
        vec3 fwd = normalize(aurea_camera_forward());
        vec3 up0 = vec3(0.0, -1.0, 0.0);
        vec3 right = normalize(cross(up0, fwd) + vec3(1e-5));
        vec3 up = cross(fwd, right);
        vec3 rel = lp - cp;
        float z = max(dot(rel, fwd), 1.0);
        float focal = aurea.region.w * 1.25;
        vec2 off = vec2(dot(rel, right), dot(rel, up)) / z * focal;
        return aurea.region.zw * 0.5 + off;
    }
    return fx_px(flarePos);
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    vec2 fp = of_flare_px();
    vec2 cp = fx_px(centerPos);
    float sc = flareScale / 100.0;
    float flick = 1.0 - (flickerAmt / 100.0) * 0.6 *
        (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831 +
         fx_noise(vec2(aurea.time.x * flickerSpeed * 1.7,
                       float(seed))) * 16.0));
    float bright = (flareBrightness / 100.0) * flick;
    // Fade as the source leaves the frame; obscuration samples the
    // foreground matte around the source point.
    vec2 outside = max(-fp, fp - aurea.region.zw);
    float edge = 1.0 - smoothstep(0.0, max(edgeFade, 1.0),
                                  max(outside.x, outside.y));
    float obscure = 1.0;
    if (obscureLayer_connected) {
        vec2 fuv = aurea_layer_uv(fx_uv(fp));
        float a = 0.0;
        for (int i = 0; i < 9; ++i) {
            vec2 off = vec2(float(i % 3) - 1.0, float(i / 3) - 1.0) * 0.012;
            a += textureLod(obscureLayer, fuv + off, 0.0).a;
        }
        obscure = 1.0 - clamp(a / 9.0, 0.0, 1.0) * (obscureAmt / 100.0);
    }
    bright *= edge * obscure;
    vec2 d = p - fp;
    float dist = length(d);
    vec3 tint = fx_straight(flareColor).rgb;
    vec3 light = vec3(0.0);
    // Glow: two-lobe falloff (tight + veiling) so it reads as light in
    // glass, not a radial gradient disc.
    if (glowBright > 0.5) {
        float gs = max(glowSize * sc, 1.0);
        float g = exp(-pow(dist / (gs * 0.34), 1.7)) * 0.85 +
                  exp(-dist / (gs * 1.15)) * 0.4;
        light += fx_straight(glowColor).rgb * g *
                 (glowBright / 100.0) * 0.62;
    }
    // Hot core.
    {
        float cs = max(coreSize * sc, 0.5);
        float core = exp(-pow(dist / cs, 2.0)) +
                     0.35 * exp(-dist / (cs * 2.6));
        light += fx_straight(coreColor).rgb * core *
                 (coreBright / 100.0) * 0.8;
    }
    // Anamorphic streak: thin anisotropic gaussian, tapered ends, slight
    // breakup along its length.
    if (streakOn > 0.5) {
        vec2 sd = fx_rot(d, -(streakAngle + rotationOffset));
        float len = max(streakLength * sc, 1.0);
        float th = max(streakThick * sc, 0.3);
        float along = exp(-pow(sd.x / (len * 0.5), 2.4));
        float across = exp(-pow(sd.y / th, 2.0)) +
                       0.3 * exp(-pow(sd.y / (th * 3.2), 2.0));
        float breakup = 0.82 + 0.18 *
            fx_noise(vec2(sd.x / 140.0 + float(seed),
                          aurea.time.x * animSpeed * 0.7));
        light += fx_straight(streakColor).rgb * along * across *
                 breakup * (streakBright / 100.0) * 0.85;
    }
    // Starburst rays with per-ray random lengths.
    if (raysBright > 0.5) {
        float ang = atan(d.y, d.x) + rotationOffset;
        float n = float(int(clamp(raysCount, 2.0, 40.0)));
        float rayId = floor((ang / 6.2831853 + 0.5) * n);
        float rnd = 0.55 + 0.75 * fx_hash(vec2(rayId, float(seed)));
        float blade = pow(abs(cos(ang * n * 0.5)), raysSharp * 6.0);
        float rl = max(raysLength * sc * rnd, 1.0);
        float fall = exp(-dist / (rl * 0.42)) *
                     smoothstep(rl, rl * 0.25, dist);
        light += fx_straight(raysColor).rgb * blade * fall *
                 (raysBright / 100.0) * 0.75;
    }
    // Halo ring with chromatic fringe.
    if (haloBright > 0.5) {
        float hr = haloRadius * sc;
        float hw = max(haloWidth * sc, 0.5);
        float ring = exp(-pow((dist - hr) / hw, 2.0));
        vec3 hc = fx_straight(haloColor).rgb;
        float fringe = clamp((dist - hr) / hw, -1.0, 1.0);
        hc *= vec3(1.0 + fringe * 0.35, 1.0, 1.0 - fringe * 0.35);
        light += hc * ring * (haloBright / 100.0) * 0.7;
    }
    // Iris ghosts along the optical axis: centre + k*(centre - source),
    // polygonal aperture shape, bright rim, soft fill, chromatic rim,
    // per-ghost size/hue variation, weaker near the centre.
    if (ghostOn > 0.5) {
        vec2 axis = cp - fp;
        int n = int(clamp(ghostCount, 1.0, 16.0));
        float sides = float(int(clamp(ghostSides, 3.0, 12.0)));
        float soft = mix(2.0, 42.0, ghostSoft / 100.0);
        for (int i = 0; i < 16; ++i) {
            if (i >= n) break;
            float fi = float(i);
            float k = (fi + 0.5) / float(n) * ghostSpread * 1.35 - 0.18;
            vec2 gp = cp + axis * k;
            float hrnd = fx_hash(vec2(fi * 3.1, float(seed)));
            float gr = max(ghostSize * sc *
                           (0.45 + 1.15 * hrnd) *
                           (0.7 + 0.5 * abs(k)), 1.0);
            vec2 gd = p - gp;
            if (length(gd) > gr * 2.4) continue;
            float pd = of_poly_dist(gd, gr, sides,
                                    rotationOffset + hrnd * 0.8);
            float fill = smoothstep(soft, -soft, pd);
            float rim = exp(-pow(pd / max(soft * 0.55, 1.0), 2.0));
            vec3 gc = fx_straight(ghostColor).rgb;
            vec3 ghsv = fx_rgb2hsv(max(gc, vec3(0.0)));
            ghsv.x = fract(ghsv.x + (hrnd - 0.5) * 0.22);
            gc = fx_hsv2rgb(ghsv);
            float chroma = ghostChroma / 100.0;
            vec3 rimCol = gc * vec3(1.0 + chroma * 0.5, 1.0,
                                    1.0 + chroma * 0.9);
            float strength = (ghostBright / 100.0) *
                (0.35 + 0.65 * smoothstep(0.0, 0.55, abs(k))) /
                (1.0 + fi * 0.14);
            light += (gc * fill * 0.34 + rimCol * rim * 0.85) * strength;
        }
    }
    // Large soft orb on the axis.
    {
        vec2 op = cp + (cp - fp) * orbPosition;
        float od = length(p - op);
        float os = max(orbSize * sc, 1.0);
        float orb = exp(-pow(od / os, 2.0)) * 0.8 +
                    exp(-pow(abs(od - os * 0.82) / (os * 0.16), 2.0)) * 0.5;
        light += fx_straight(orbColor).rgb * orb *
                 (orbBright / 100.0) * 0.55;
    }
    // Lens dirt: cellular specks lit by the glow falloff.
    if (dirtAmt > 0.5) {
        vec2 dp = p / max(dirtScale, 1.0) + vec2(float(seed) * 5.3);
        vec2 id; float edgeD;
        float cd = fx_voronoi(dp, id, edgeD);
        float speck = smoothstep(0.42, 0.05, cd) *
                      step(0.45, fx_hash(id + float(seed)));
        float lit = exp(-dist / max(glowSize * sc * 0.9, 1.0));
        light += tint * speck * lit * (dirtAmt / 100.0) * 0.5;
    }
    light *= tint * bright;
    float alpha = clamp(fx_luma(light) * 1.15, 0.0, 1.0);
    return vec4(light, alpha);
}
