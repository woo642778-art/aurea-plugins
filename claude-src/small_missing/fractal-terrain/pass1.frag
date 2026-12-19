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


float sm_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0; if (q_i == 2) return 3.0; if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0; if (q_i == 5) return 8.0; if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sm_sat(vec3 q_c, float q_a) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_a), vec3(0.0));
}
vec4 sm_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_pulse = 1.0 + pulseAmount * 0.01 * 0.25 *
        sin(aurea.time.x * 6.2831853 * 0.5);
    q_c *= gradeBrightness * 0.01 * q_pulse;
    q_c = max((q_c - 0.18) * (gradeContrast * 0.01) + 0.18, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = sm_sat(q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_h = fx_rgb2hsv(q_c);
        q_h.x = fract(q_h.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_h);
    }
    q_c.r *= 1.0 + gradeTemperature * 0.002;
    q_c.b *= 1.0 - gradeTemperature * 0.002;
    q_c.g *= 1.0 - gradeTint * 0.0015;
    q_c.r *= 1.0 + gradeTint * 0.0008;
    q_c.b *= 1.0 + gradeTint * 0.0008;
    float q_gl = smoothstep(glowThreshold * 0.01, 1.0, fx_luma(q_c));
    q_c += q_c * q_gl * highlightGlow * 0.01;
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + floor(aurea.time.x * 24.0) * 17.31) - 0.5;
        q_c += vec3(q_g) * grainAmount * 0.004;
    }
    float q_vd = length((q_uv - vec2(0.5)) * vec2(1.15, 1.0));
    float q_v = 1.0 - vignetteAmount * 0.01 *
        smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.01 + 0.45, q_vd);
    q_c *= q_v;
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_res.a, 0.0, 1.0));
    float q_mix = masterMix * 0.01;
    vec3 q_bl = fx_blend(max(q_orig.rgb, vec3(0.0)), q_out.rgb,
                         sm_blend_mode(masterBlendMode));
    q_out.rgb = mix(q_orig.rgb, mix(q_out.rgb, q_bl, step(0.5, masterBlendMode)
                        * q_orig.a), q_mix);
    q_out.a = mix(q_orig.a, q_out.a, q_mix);
    return fx_out(q_out);
}
float sm_chan(vec4 q_c, float q_mode) {
    int q_i = int(floor(q_mode + 0.5));
    if (q_i == 1) return q_c.r; if (q_i == 2) return q_c.g;
    if (q_i == 3) return q_c.b; if (q_i == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}

float ft_noise(vec2 q_p) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    vec2 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(mix(fx_hash(q_i), fx_hash(q_i + vec2(1.0, 0.0)), q_u.x),
               mix(fx_hash(q_i + vec2(0.0, 1.0)),
                   fx_hash(q_i + vec2(1.0, 1.0)), q_u.x), q_u.y);
}
float ft_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_a = 0.5; float q_norm = 0.0;
    mat2 q_rot = mat2(0.80, 0.60, -0.60, 0.80);
    for (int q_i = 0; q_i < 9; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_a * ft_noise(q_p);
        q_norm += q_a;
        q_p = q_rot * q_p * 2.03 + vec2(11.3, 7.1);
        q_a *= mix(0.32, 0.68, roughness * 0.01);
    }
    return q_v / max(q_norm, 1e-4);
}
float ft_height(vec2 q_p) {
    float q_t = aurea.time.x * evolutionSpeed;
    vec2 q_off = (terrainOffset - vec2(0.5)) * 14.0 + seed * 0.731;
    vec2 q_q = q_p * (terrainScale * 0.01) * 0.55 + q_off;
    vec2 q_warp = vec2(ft_fbm(q_q + vec2(3.1, 8.7), 4),
                       ft_fbm(q_q + vec2(9.2, 1.4), 4)) - 0.5;
    q_q += q_warp * warpAmount * 0.012;
    int q_type = int(floor(terrainType + 0.5));
    float q_h;
    if (q_type == 3) {
        float q_wave = sin(q_q.x * 2.4 + q_t * 2.0 +
                           ft_fbm(q_q * 0.7, 3) * 5.0) * 0.5 + 0.5;
        float q_wave2 = sin(q_q.y * 3.1 - q_t * 1.6 +
                            ft_fbm(q_q * 0.9 + 4.0, 3) * 4.0) * 0.5 + 0.5;
        q_h = q_wave * 0.62 + q_wave2 * 0.38;
        q_h = q_h * 0.55 + ft_fbm(q_q, int(detail + 0.5)) * 0.2;
    } else if (q_type == 4) {
        float q_dune = sin(q_q.x * 1.35 + ft_fbm(q_q * 0.45, 4) * 7.0);
        q_h = pow(q_dune * 0.5 + 0.5, 1.7) * 0.8 + ft_fbm(q_q * 2.0, int(detail + 0.5)) * 0.22;
    } else if (q_type == 2) {
        vec2 q_id; float q_edge;
        float q_cell = fx_voronoi(q_q * 1.15, q_id, q_edge);
        float q_crater = smoothstep(0.12, 0.42, q_cell) *
                         (1.0 - smoothstep(0.42, 0.85, q_cell));
        q_h = ft_fbm(q_q, int(detail + 0.5)) * 0.55 - q_crater * 0.38 +
              smoothstep(0.75, 0.95, q_cell) * 0.10;
    } else {
        float q_base = ft_fbm(q_q, int(detail + 0.5));
        float q_ridge = 1.0 - abs(ft_fbm(q_q * 1.35 + 5.0, int(detail + 0.5)) * 2.0 - 1.0);
        q_ridge = q_ridge * q_ridge;
        q_h = mix(q_base, q_ridge, ridgeAmount * 0.01);
        if (q_type == 1) q_h = pow(q_h, 1.35) * 0.9 +
                               ft_fbm(q_q * 3.4, 4) * 0.16;
        if (q_type == 5) {
            q_h = 0.78 - pow(1.0 - q_h, 2.4) * 0.85;
        }
        q_h = pow(clamp(q_h, 0.0, 1.2), mix(1.0, 1.9, valleyDepth * 0.01));
    }
    q_h += q_t * 0.012 * step(0.5, abs(evolutionSpeed)) *
           float(1 - int(step(2.5, terrainType) * step(terrainType, 3.5)));
    if (flattenBand > 0.5) {
        float q_fh = flattenHeight * 0.01;
        float q_band = flattenBand * 0.01 * 0.30;
        q_h = mix(q_h, q_fh, smoothstep(q_band, 0.0, abs(q_h - q_fh)));
    }
    if (terraceSteps > 0) {
        float q_steps = float(terraceSteps);
        float q_q = floor(clamp(q_h, 0.0, 1.0) * q_steps) / q_steps;
        q_h = mix(q_h, q_q + 0.5 / q_steps, 0.82);
    }
    return q_h * terrainHeight * 0.01 * 1.55;
}
vec3 ft_normal(vec2 q_p, float q_h) {
    float q_e = 0.045;
    float q_hx = ft_height(q_p + vec2(q_e, 0.0));
    float q_hz = ft_height(q_p + vec2(0.0, q_e));
    return normalize(vec3(q_h - q_hx, q_e, q_h - q_hz));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_ndc = vec2((uv.x - 0.5) * 2.0 * q_aspect, (0.5 - uv.y) * 2.0);
    float q_fov = cameraFov * 0.01;
    vec3 q_cam = vec3(0.0, cameraHeight * 0.01 * 1.9,
                      -cameraForward * 0.01 * 3.0);
    vec3 q_dir = normalize(vec3(q_ndc.x * q_fov, q_ndc.y * q_fov - 0.42, 1.35));
    float q_pitch = cameraPitch;
    q_dir = vec3(q_dir.x,
                 cos(q_pitch) * q_dir.y - sin(q_pitch) * q_dir.z,
                 sin(q_pitch) * q_dir.y + cos(q_pitch) * q_dir.z);
    q_dir = vec3(cos(cameraYaw) * q_dir.x + sin(cameraYaw) * q_dir.z,
                 q_dir.y,
                 -sin(cameraYaw) * q_dir.x + cos(cameraYaw) * q_dir.z);
    q_dir = normalize(q_dir);
    vec3 q_sun = normalize(vec3(sin(sunAngle),
                                sunElevation * 0.01 * 1.3 + 0.08,
                                -cos(sunAngle) * 0.55));
    float q_t = 0.35;
    float q_dt = 0.16;
    float q_prev_d = 1.0;
    float q_prev_t = q_t;
    bool q_hit = false;
    float q_sea = seaLevel * 0.01 * terrainHeight * 0.01 * 1.55;
    for (int q_i = 0; q_i < 56; ++q_i) {
        vec3 q_pos = q_cam + q_dir * q_t;
        float q_ground = max(ft_height(q_pos.xz), q_sea);
        float q_d = q_pos.y - q_ground;
        if (q_d < 0.0) {
            float q_lo = q_prev_t; float q_hi = q_t;
            for (int q_j = 0; q_j < 6; ++q_j) {
                float q_mid = (q_lo + q_hi) * 0.5;
                vec3 q_mp = q_cam + q_dir * q_mid;
                if (q_mp.y - max(ft_height(q_mp.xz), q_sea) < 0.0) q_hi = q_mid;
                else q_lo = q_mid;
            }
            q_t = (q_lo + q_hi) * 0.5;
            q_hit = true;
            break;
        }
        q_prev_d = q_d; q_prev_t = q_t;
        q_t += max(q_d * 0.55, q_dt);
        q_dt *= 1.055;
        if (q_t > 42.0) break;
    }
    vec3 q_col;
    float q_depth = clamp(q_t / 30.0, 0.0, 1.0);
    if (!q_hit || q_dir.y > 0.30) {
        float q_sky_t = clamp(uv.y * 1.25 - 0.08, 0.0, 1.0);
        q_col = mix(horizonColor.rgb, skyColor.rgb, pow(q_sky_t, 0.72));
        float q_sun_amt = pow(clamp(dot(q_dir, q_sun), 0.0, 1.0), 260.0);
        float q_halo = pow(clamp(dot(q_dir, q_sun), 0.0, 1.0), 7.0);
        q_col += sunColor.rgb * (q_sun_amt * 2.4 + q_halo * 0.34) *
                 sunIntensity * 0.01;
        q_col = mix(q_col, fogColor.rgb, atmosphereAmount * 0.01 *
                    (1.0 - q_sky_t) * 0.75);
        if (!q_hit) {
            vec4 q_res = vec4(q_col, max(q_orig.a, 0.001));
            int q_vm0 = int(floor(viewMode + 0.5));
            if (q_vm0 == 1) q_res.rgb = vec3(0.0);
            else if (q_vm0 == 2) q_res.rgb = vec3(1.0);
            else if (q_vm0 == 3) q_res.rgb = vec3(0.5, 0.5, 1.0);
            return sm_finish(q_res, q_orig, uv);
        }
    }
    vec3 q_pos = q_cam + q_dir * q_t;
    float q_h = ft_height(q_pos.xz);
    bool q_is_sea = q_h < q_sea && waterAmount > 0.5;
    vec3 q_n = q_is_sea ? vec3(0.0, 1.0, 0.0) : ft_normal(q_pos.xz, q_h);
    if (q_is_sea) {
        float q_rip = ft_noise(q_pos.xz * 6.0 +
                               aurea.time.x * evolutionSpeed * 1.7);
        q_n = normalize(vec3((q_rip - 0.5) * 0.16, 1.0,
                             (ft_noise(q_pos.xz * 6.0 + 9.0) - 0.5) * 0.16));
    }
    float q_hn = clamp(q_h / max(terrainHeight * 0.01 * 1.55, 0.01), 0.0, 1.0);
    float q_slope = 1.0 - clamp(q_n.y, 0.0, 1.0);
    vec3 q_albedo = mix(lowColor.rgb, rockColor.rgb,
                        smoothstep(0.22, 0.62, q_hn));
    q_albedo = mix(q_albedo, rockColor.rgb * 0.82,
                   q_slope * slopeColorAmount * 0.01 * 1.7);
    float q_snow = smoothstep(snowLine * 0.01, snowLine * 0.01 + 0.13, q_hn) *
                   (1.0 - smoothstep(0.34, 0.62, q_slope));
    q_albedo = mix(q_albedo, peakColor.rgb, clamp(q_snow, 0.0, 1.0));
    int q_type = int(floor(terrainType + 0.5));
    if (q_type == 1) {
        float q_glow = smoothstep(0.30, 0.02, q_hn);
        q_albedo = mix(q_albedo, vec3(0.16, 0.10, 0.09), 0.72);
        q_albedo += vec3(1.15, 0.34, 0.05) * q_glow * 1.5;
    }
    if (textureLayer_connected && textureAmount > 0.5) {
        vec2 q_tuv = fract(q_pos.xz * 0.16);
        vec3 q_tex = fx_straight(textureLod(textureLayer, q_tuv, 0.0)).rgb;
        q_albedo = mix(q_albedo, q_tex, textureAmount * 0.01);
    }
    float q_shadow = 1.0;
    if (shadowAmount > 0.5 && !q_is_sea) {
        float q_block = 0.0;
        for (int q_i = 1; q_i <= 8; ++q_i) {
            float q_s = float(q_i) * 0.30;
            vec3 q_sp = q_pos + q_sun * q_s;
            float q_sh = ft_height(q_sp.xz);
            q_block = max(q_block,
                smoothstep(0.0, 0.30, q_sh - q_sp.y) * (1.0 - float(q_i) / 11.0));
        }
        q_shadow = 1.0 - q_block * shadowAmount * 0.01;
    }
    float q_diff = clamp(dot(q_n, q_sun), 0.0, 1.0);
    vec3 q_light = skyColor.rgb * ambientAmount * 0.01 *
                       (0.45 + 0.55 * clamp(q_n.y, 0.0, 1.0)) +
                   sunColor.rgb * sunIntensity * 0.01 * q_diff * q_shadow;
    q_col = q_albedo * q_light;
    vec3 q_half = normalize(q_sun - q_dir);
    float q_spec = pow(clamp(dot(q_n, q_half), 0.0, 1.0),
                       q_is_sea ? 140.0 : 34.0) * specularAmount * 0.01;
    q_col += sunColor.rgb * q_spec * q_shadow;
    if (q_is_sea) {
        float q_fres = pow(1.0 - clamp(dot(-q_dir, q_n), 0.0, 1.0), 3.0);
        vec3 q_sea_col = waterColor.rgb * (0.30 + q_light) +
            mix(waterColor.rgb, skyColor.rgb, q_fres * 0.8);
        if (q_type == 1) q_sea_col = vec3(1.25, 0.38, 0.06) *
            (0.8 + 0.5 * ft_noise(q_pos.xz * 3.0));
        q_col = mix(q_col, q_sea_col, waterAmount * 0.01);
    }
    float q_fog = fogAmount * 0.01 *
        smoothstep(fogStart * 0.01, 1.0, q_depth);
    q_fog += atmosphereAmount * 0.01 * q_depth * 0.35;
    q_col = mix(q_col, fogColor.rgb * (0.65 + 0.35 * q_diff),
                clamp(q_fog, 0.0, 0.96));
    if (dofAmount > 0.5) {
        float q_coc = abs(q_depth - focusDistance * 0.01) * dofAmount * 0.01;
        vec4 q_blur = fx_blur_src(uv, q_coc * 26.0, 24);
        q_col = mix(q_col, fx_straight(q_blur).rgb, clamp(q_coc, 0.0, 0.65));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_col = vec3(q_hn);
    else if (q_vm == 2) q_col = vec3(1.0 - q_depth);
    else if (q_vm == 3) q_col = q_n * 0.5 + 0.5;
    return sm_finish(vec4(q_col, max(q_orig.a, 0.001)), q_orig, uv);
}
