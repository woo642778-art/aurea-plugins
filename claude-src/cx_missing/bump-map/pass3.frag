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

vec4 v3_core_main(vec2 uv) {
    vec4 q_core = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_core);
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 32));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
    return fx_out(q_c);
}

// ---- v3: original BCC controls + functional extensions ----
#define x3HslMagentaSat (0.0)
// ---- v3 extension sections (neutral defaults; toggles gate the work) ----
vec3 v3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 v3_hue(vec3 q_c, float q_deg) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0);
    return fx_hsv2rgb(q_h);
}
float v3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_luma(q_c.rgb);
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 7) return fx_rgb2hsv(max(q_c.rgb, vec3(0.0))).x;
    return 1.0;
}
vec2 v3_ext_uv(vec2 q_uv) {
    vec2 q_p = q_uv;
    if (x3ShowAnim > 0.5) q_p -= fx_uv(vec2(x3DriftX, x3DriftY) * aurea.time.x);
    if (x3ShowXform > 0.5) {
        vec2 q_d = q_p - x3XfAnchor;
        float q_ca = cos(-x3XfRotate); float q_sa = sin(-x3XfRotate);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x -= q_d.y * x3XfSkewX * 0.01; q_d.y -= q_d.x * x3XfSkewY * 0.01;
        q_d /= max(vec2(x3XfScaleX, x3XfScaleY) * 0.01, vec2(0.01)) * sign(vec2(x3XfScaleX, x3XfScaleY) + vec2(0.0001));
        q_p = x3XfAnchor + q_d - (x3XfOffset - vec2(0.5));
    }
    return q_p;
}
vec3 v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float v3_matte(vec2 q_uv, vec4 q_src) {
    float q_m = 1.0;
    if (x3MatteMode > 0.5) {
        float q_v = v3_chan(q_src, x3MatteMode);
        if (abs(x3MatteChoke) > 0.01 || x3MatteBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(abs(x3MatteChoke), x3MatteBlur), 16));
            q_v = mix(q_v, v3_chan(q_b, x3MatteMode), 0.75);
            q_v += x3MatteChoke * 0.004;
        }
        float q_s = max(x3MatteSoft * 0.01, 0.001);
        q_m = smoothstep(x3MatteThresh * 0.01 - q_s, x3MatteThresh * 0.01 + q_s, q_v);
        if (x3MatteInvert > 0.5) q_m = 1.0 - q_m;
        q_m = clamp(q_m * x3MatteGain * 0.01, 0.0, 1.0);
    }
    vec2 q_d = (q_uv - x3ShapeCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_r = vec2(x3ShapeWidth, x3ShapeHeight) * 0.005;
    float q_e = length(q_d / max(q_r, vec2(0.001)));
    float q_sh = 1.0 - smoothstep(1.0 - x3ShapeFeather * 0.01, 1.0, q_e);
    return clamp(q_m * q_sh, 0.0, 1.0);
}
vec4 v3_ext_apply(vec4 q_res, vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (x3ShowGrade > 0.5) {
        float q_l = fx_luma(q_c);
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0) / max(vec3(x3GammaR, x3GammaG, x3GammaB), vec3(0.05)));
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB)
            + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = v3_sat(q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Temp * 0.0016 + x3Tint * 0.0008, 1.0 - x3Tint * 0.0012,
                    1.0 - x3Temp * 0.0016 + x3Tint * 0.0008);
        q_c = mix(q_c, vec3(fx_luma(q_c)), x3MonoAmt * 0.01);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat);
        q_c = v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat);
        q_c = v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat);
        q_c = v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat);
        q_c = v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat);
        q_c = v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            float q_rad = x3SoftBlur > 0.01 ? x3SoftRadius : x3SharpenRadius;
            vec3 q_b = fx_straight(fx_blur_src(q_uv, q_rad, 20)).rgb;
            vec3 q_diff = q_src.rgb - q_b;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b, x3SoftBlur * 0.01);
        }
        if (x3CaAmt > 0.01) {
            vec2 q_off = fx_dir(x3CaAngle) * fx_uv(vec2(x3CaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt * 0.003, 0.0, 1.0));
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowAnim > 0.5) {
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853 + radians(x3PulsePhase));
        if (abs(x3HueCycle) > 0.01) q_c = v3_hue(q_c, x3HueCycle * aurea.time.x);
        if (x3StrobeAmt > 0.01) {
            float q_st = step(0.5, fract(aurea.time.x * x3StrobeSpeed));
            q_c *= 1.0 - x3StrobeAmt * 0.01 * q_st;
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMatte > 0.5) {
        float q_m = v3_matte(q_uv, q_src);
        q_c = mix(q_src.rgb, q_c, q_m);
        q_a = mix(q_src.a, q_a, q_m);
    }
    if (x3ShowXform > 0.5) {
        q_c = mix(q_src.rgb, q_c, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
        q_a = mix(q_src.a, q_a, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
    }
    if (x3ShowOutput > 0.5) {
        q_c = clamp((q_c - x3BlackPt) / max(x3WhitePt - x3BlackPt, 0.001), 0.0, 4.0);
        if (x3QuantMix > 0.01) {
            vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * x3QuantLevels) / max(x3QuantLevels - 1.0, 1.0);
            q_c = mix(q_c, q_q, x3QuantMix * 0.01);
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        int q_vm = int(floor(x3ViewMode + 0.5));
        if (q_vm == 1) { float q_m = v3_matte(q_uv, q_src); q_c = vec3(q_m); q_a = 1.0; }
        else if (q_vm == 2) { q_c = vec3(q_a); q_a = 1.0; }
        else if (q_vm == 3) { q_c = vec3(fx_luma(q_c)); q_a = 1.0; }
        else if (q_vm == 4) {
            vec2 q_cell = floor(fx_px(q_uv) / 12.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0) * 0.35 + 0.45;
            q_c = mix(vec3(q_chk), q_c, q_a); q_a = 1.0;
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}

float v3o_height(vec2 q_uv) {
    vec2 q_huv = q_uv - (offsetXY - vec2(0.5));
    q_huv = vec2(0.5) + fx_rot(q_huv - vec2(0.5), -bumpRotation);
    float q_sy = lockScaleX > 0.5 ? bumpScaleX : bumpScaleY;
    q_huv = vec2(0.5) + (q_huv - vec2(0.5)) * vec2(100.0 / bumpScaleX, 100.0 / q_sy);
    if (tilingStyle > 2.5) q_huv = fract(q_huv);
    else if (tilingStyle > 1.5) q_huv = 1.0 - abs(fract(q_huv * 0.5) * 2.0 - 1.0);
    else if (tilingStyle > 0.5) q_huv = fract(q_huv);
    vec4 q_s = fx_straight(fx_src(clamp(q_huv, 0.0, 1.0)));
    if (imageLayer_connected) {
        vec4 q_i = fx_straight(textureLod(imageLayer, clamp(q_huv, 0.0, 1.0), 0.0));
        q_s = mix(q_s, q_i, imageOpacity * 0.01);
    }
    return useAlpha > 0.5 ? q_s.a : fx_luma(q_s.rgb);
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    float q_step = mix(1.0, 9.0, bumpSmoothness * 0.01);
    vec2 q_o = fx_uv(vec2(q_step));
    vec2 q_g = vec2(v3o_height(q_uv + vec2(q_o.x, 0.0)) - v3o_height(q_uv - vec2(q_o.x, 0.0)),
                    v3o_height(q_uv + vec2(0.0, q_o.y)) - v3o_height(q_uv - vec2(0.0, q_o.y)));
    vec3 q_n = normalize(vec3(-q_g * bumpHeight * 14.0, 1.0));
    vec3 q_l;
    if (lightType > 1.5) {
        vec2 q_sd = (spotXY - lightXY) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_l = normalize(vec3(-q_sd, lightZ * 0.01));
    } else if (lightType > 0.5) {
        q_l = normalize(vec3(fx_dir(angleCtrl), lightZ * 0.01));
    } else {
        vec2 q_ld = (lightXY - q_uv) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_l = normalize(vec3(q_ld, lightZ * 0.01));
    }
    float q_diff = clamp(dot(q_n, q_l), 0.0, 1.0);
    vec3 q_hv = normalize(q_l + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(clamp(dot(q_n, q_hv), 0.0, 1.0), max(shininess, 1.0));
    float q_cone = 1.0;
    if (lightType > 1.5) {
        float q_d = length((q_uv - spotXY) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        float q_rad = tan(radians(spotlightAngle * 0.5)) * lightZ * 0.01;
        q_cone = smoothstep(q_rad, q_rad * (1.0 - spotlightFeather * 0.009), q_d);
    }
    vec3 q_base = useTextureColor > 0.5 ? q_src.rgb : vec3(0.45);
    if (imageLayer_connected) {
        float q_isy = imageLockScaleX > 0.5 ? imageScaleX : imageScaleY;
        vec2 q_iuv = imagePosXY + fx_rot(q_uv - imagePosXY, -imageRotation)
                   * vec2(100.0 / imageScaleX, 100.0 / q_isy);
        vec4 q_img = fx_straight(textureLod(imageLayer, clamp(q_iuv, 0.0, 1.0), 0.0));
        q_base = mix(q_base, q_img.rgb, imageOpacity * 0.01 * q_img.a);
    }
    vec3 q_spec_col = whiteInSpecular > 0.5 ? vec3(1.0) : colorA.rgb;
    vec3 q_lit = q_base * (ambientIntensity
                 + diffuseIntensity * q_diff * colorA.rgb * lightIntensity * 0.01 * q_cone)
               + q_spec_col * q_spec * specularIntensity * lightIntensity * 0.01 * q_cone;
    vec3 q_c = mix(q_res.rgb, q_lit, clamp(0.42 * applyMix * 0.01, 0.0, 1.0));
    float q_a = q_res.a;
    if (sourceAlpha < 0.5) q_a = q_src.a;
    else if (sourceAlpha > 1.5) q_a = 1.0;
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    vec2 quv = v3_ext_uv(uv);
    vec4 res = fx_straight(v3_core_main(quv));
    res = v3_orig(res, uv, quv);
    res = v3_ext_apply(res, uv);
    return fx_out(res);
}
