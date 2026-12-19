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

float sb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int sb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
vec2 sb_mirror_uv(vec2 q_uv) {
    vec2 q_w = mod(q_uv, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
// RGB <-> YIQ (NTSC). Chroma lives in I/Q so it can be smeared/delayed
// while luma stays sharp: the core of composite/VHS looks.
vec3 sb_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 sb_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
// 7-segment digit, q_p in cell space 0..1, returns coverage.
float sb_seg_digit(vec2 q_p, float q_digit) {
    int q_d = int(floor(q_digit + 0.5));
    float q_a = 1.0; float q_b = 1.0; float q_c = 1.0; float q_dd = 1.0;
    float q_e = 1.0; float q_f = 1.0; float q_g = 1.0;
    if (q_d == 0) { q_g = 0.0; }
    else if (q_d == 1) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 2) { q_c = 0.0; q_f = 0.0; }
    else if (q_d == 3) { q_e = 0.0; q_f = 0.0; }
    else if (q_d == 4) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; }
    else if (q_d == 5) { q_b = 0.0; q_e = 0.0; }
    else if (q_d == 6) { q_b = 0.0; }
    else if (q_d == 7) { q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 9) { q_e = 0.0; }
    float q_t = 0.16;
    float q_hseg = step(abs(q_p.x - 0.5), 0.42);
    float q_vseg = step(abs(q_p.y - 0.25), 0.25) + step(abs(q_p.y - 0.75), 0.25);
    float q_cov = 0.0;
    q_cov = max(q_cov, q_a * q_hseg * step(abs(q_p.y - 0.06), q_t * 0.5));
    q_cov = max(q_cov, q_g * q_hseg * step(abs(q_p.y - 0.5), q_t * 0.5));
    q_cov = max(q_cov, q_dd * q_hseg * step(abs(q_p.y - 0.94), q_t * 0.5));
    q_cov = max(q_cov, q_f * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_b * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_e * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    q_cov = max(q_cov, q_c * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    return q_cov * step(0.0, q_vseg);
}

float fy_depth(vec2 uv) {
    vec4 blur = fx_blur_src(uv, 26.0, 16);
    vec4 sharp = fx_src(uv);
    int mode = int(floor(depthSource + 0.5));
    float lum = fx_luma(fx_straight(blur).rgb);
    float detail = clamp(abs(fx_luma(fx_straight(sharp).rgb) - lum) * 3.0, 0.0, 1.0);
    float radial = 1.0 - clamp(length(uv - cameraCenter) * 1.5, 0.0, 1.0);
    float d = lum;
    if (mode == 1) d = detail;
    else if (mode == 2) d = radial;
    else if (mode == 3) d = blur.a;
    else if (mode == 4) d = clamp(lum * 0.55 + radial * 0.3 + detail * 0.35, 0.0, 1.0);
    d = pow(clamp(d, 0.0, 1.0), depthGamma);
    d = clamp((d - 0.5) * (depthContrast * 0.01) + 0.5, 0.0, 1.0);
    if (invertDepth > 0.5) d = 1.0 - d;
    return d;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float yaw = orbitYaw;
    float pitch = orbitPitch;
    if (autoOrbit > 0.5) {
        yaw += sin(t * orbitSpeed * 6.2831853) * orbitRange;
        pitch += cos(t * orbitSpeed * 6.2831853 * 0.83) * orbitRange * 0.45;
    }
    // Realistic handheld shake: layered smooth noise, not white jitter.
    float shT = t * shakeSpeed;
    float shAmt = shakeAmount * 0.01;
    float shSm = mix(0.35, 1.0, shakeSmoothness * 0.01);
    vec2 shake = vec2(
        fx_noise(vec2(shT * shSm, seed * 0.37)) - 0.5
            + (fx_noise(vec2(shT * 2.7, seed * 0.91)) - 0.5) * 0.35,
        fx_noise(vec2(seed * 0.53, shT * shSm * 0.9)) - 0.5
            + (fx_noise(vec2(seed * 1.13, shT * 3.1)) - 0.5) * 0.35);
    shake *= shAmt * 0.045;
    float zoom = (cameraZoom * 0.01) * (1.0 + dollyAmount * 0.004);
    vec2 cam = (uv - cameraCenter) / max(zoom, 0.05) + cameraCenter + shake;
    cam.x += yaw * 0.0016;
    cam.y += pitch * 0.0016;
    // Room geometry: back wall is an inset rect; outside it the image is
    // stretched along the wall direction (floor/ceiling/sides).
    float inset = roomSize * 0.01 * 0.34 * (0.4 + roomDepth * 0.01);
    vec2 lo = vec2(inset * (wallAmount * 0.01), inset * (ceilingAmount * 0.01));
    vec2 hi = vec2(1.0 - inset * (wallAmount * 0.01),
                   1.0 - inset * (floorAmount * 0.01));
    vec2 backUv = (cam - lo) / max(hi - lo, vec2(0.05));
    float inBack = step(lo.x, cam.x) * step(cam.x, hi.x)
                 * step(lo.y, cam.y) * step(cam.y, hi.y);
    vec2 wallUv = backUv;
    float wallShade = 1.0;
    float stretch = wallStretch * 0.01;
    if (cam.y > hi.y) {           // floor: stretch downward, optional mirror
        float k = (cam.y - hi.y) / max(1.0 - hi.y, 0.01);
        wallUv = vec2(backUv.x, 1.0 - k * 0.22 * stretch);
        if (floorReflection > 0.5) {
            vec2 refl = vec2(backUv.x, 1.0 + k * 0.55);
            wallUv = mix(wallUv, refl, floorReflection * 0.01);
        }
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.8;
    } else if (cam.y < lo.y) {    // ceiling
        float k = (lo.y - cam.y) / max(lo.y, 0.01);
        wallUv = vec2(backUv.x, k * 0.22 * stretch);
        wallShade = 1.0 - k * (wallDarken * 0.01);
    } else if (cam.x < lo.x) {    // left wall
        float k = (lo.x - cam.x) / max(lo.x, 0.01);
        wallUv = vec2(k * 0.22 * stretch, backUv.y);
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.9;
    } else if (cam.x > hi.x) {    // right wall
        float k = (cam.x - hi.x) / max(1.0 - hi.x, 0.01);
        wallUv = vec2(1.0 - k * 0.22 * stretch, backUv.y);
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.9;
    }
    vec2 sceneUv = mix(wallUv, backUv, inBack);
    // Pseudo-depth parallax inside the room.
    float depth = fy_depth(clamp(sceneUv, 0.0, 1.0));
    vec2 par = vec2(yaw, -pitch) * 0.01 * (parallaxAmount / 46.0) * 0.012;
    sceneUv += par * (depth - 0.5) * 2.0;
    sceneUv += shake * (depth - 0.3) * 0.6;
    int emode = int(floor(edgeMode + 0.5));
    vec2 sampleUv = sceneUv;
    if (emode == 0) sampleUv = clamp(sceneUv, vec2(0.001), vec2(0.999));
    else if (emode == 1) sampleUv = sb_mirror_uv(sceneUv);
    vec4 col = fx_src(sampleUv);
    if (emode == 2) col.rgb *= mix(0.25, 1.0, sb_inside(sceneUv));
    if (emode == 3) col *= sb_inside(sceneUv);
    vec4 straight = fx_straight(col);
    straight.rgb *= mix(1.0, wallShade, 1.0 - inBack);
    // Edge stretch softens the wall/back seam.
    float seam = smoothstep(0.0, 0.02 + edgeStretch * 0.0006,
        min(min(abs(cam.x - lo.x), abs(cam.x - hi.x)),
            min(abs(cam.y - lo.y), abs(cam.y - hi.y))));
    straight.rgb *= mix(0.82, 1.0, seam);
    // Room light falloff + depth fog; pack depth in alpha for the DOF pass
    // is not possible (alpha is the layer's), so fog is applied here and
    // DOF in pass 2 re-derives depth from luminance.
    float lightD = length(uv - lightPosition);
    straight.rgb += lightColor.rgb * (lightAmount * 0.01) * 0.22
                  * exp(-lightD * lightD * 3.5) * straight.a;
    float fogK = smoothstep(fogNear * 0.01, max(fogFar * 0.01, fogNear * 0.01 + 0.01),
                            1.0 - depth) * (fogAmount * 0.01);
    straight.rgb = mix(straight.rgb, fogColor.rgb, clamp(fogK, 0.0, 1.0));
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
