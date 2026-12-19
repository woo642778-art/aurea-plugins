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


// ---- rx common helpers (own maths) ----
vec2 rx_edge_uv(vec2 q_uv, float q_mode) {
    if (q_mode > 0.5 && q_mode < 1.5) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_mode > 1.5 && q_mode < 2.5) {
        vec2 q_m = mod(q_uv, 2.0);
        return mix(q_m, 2.0 - q_m, step(1.0, q_m));
    }
    if (q_mode > 2.5) return fract(q_uv);
    return q_uv;
}
vec4 rx_src_e(vec2 q_uv, float q_mode) {
    return textureLod(aurea_source, rx_edge_uv(q_uv, q_mode), 0.0);
}
float rx_chan_of(vec4 q_c, float q_ch) {
    vec4 q_s = fx_straight(q_c);
    if (q_ch < 0.5) return q_c.a;
    if (q_ch < 1.5) return q_s.r;
    if (q_ch < 2.5) return q_s.g;
    if (q_ch < 3.5) return q_s.b;
    return fx_luma(q_s.rgb);
}
vec3 rx_yuv(vec3 q_c) {
    float q_y = fx_luma(q_c);
    return vec3(q_y, (q_c.b - q_y) * 0.5389, (q_c.r - q_y) * 0.6350);
}
vec3 rx_unyuv(vec3 q_c) {
    float q_r = q_c.x + q_c.z / 0.6350;
    float q_b = q_c.x + q_c.y / 0.5389;
    float q_g = (q_c.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152;
    return vec3(q_r, q_g, q_b);
}
float rx_region_mask(vec2 q_uv) {
    if (regionEnable < 0.5) return 1.0;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_half = vec2(regionSize / 200.0 * q_asp, regionSize / 200.0);
    vec2 q_d = abs(q_uv - regionCenter) - q_half;
    float q_soft = max(regionSoft, 0.5) / max(aurea.region.w, 1.0);
    float q_m = 1.0 - smoothstep(-q_soft, q_soft, max(q_d.x, q_d.y));
    return regionInvert > 0.5 ? 1.0 - q_m : q_m;
}
vec4 rx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (glowAmt > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, glowRadius, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, brightness * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + contrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                            vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (grainAmt / 100.0) * 0.35 * q_col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) *
            vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (vignetteAmt / 100.0) *
            smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (opacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, blendMode);
    return mix(q_orig, q_comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
vec4 rx_tail(vec4 q_col, vec2 q_uv, vec4 q_orig, vec4 q_diff) {
    vec4 q_c = q_col;
    q_c.rgb *= vec3(chanR, chanG, chanB) / 100.0;
    float q_af = chanA / 100.0;
    q_c = vec4(q_c.rgb * q_af, clamp(q_c.a * q_af, 0.0, 1.0));
    q_c = mix(q_orig, q_c, rx_region_mask(q_uv));
    if (viewMode > 0.5 && viewMode < 1.5) return q_orig;
    if (viewMode > 1.5 && viewMode < 2.5)
        return vec4(abs(q_diff.rgb) * viewGain, 1.0);
    if (viewMode > 2.5 && viewMode < 3.5)
        return vec4(vec3(q_c.a), 1.0);
    if (viewMode > 3.5) return vec4(vec3(fx_luma(q_c.rgb)), 1.0);
    return rx_finish(q_c, q_uv, q_orig);
}

vec3 lens_ray_from_out(vec2 p, float proj, float fovDeg) {
    float fov = radians(clamp(fovDeg, 5.0, 360.0));
    float r = length(p);
    if (proj < 0.5) {                       // rectilinear
        float f = 1.0 / tan(fov * 0.5);
        return normalize(vec3(p.x, -p.y, f));
    }
    if (proj < 1.5 || proj > 4.5 && proj < 5.5) {  // equidistant/super
        float theta = r * fov * 0.5;
        vec2 dir = r > 1e-5 ? p / r : vec2(0.0);
        return vec3(dir.x * sin(theta), -dir.y * sin(theta), cos(theta));
    }
    if (proj < 2.5) {                       // equisolid
        float s = clamp(r * sin(fov * 0.25), 0.0, 1.0);
        float theta = 2.0 * asin(s);
        vec2 dir = r > 1e-5 ? p / r : vec2(0.0);
        return vec3(dir.x * sin(theta), -dir.y * sin(theta), cos(theta));
    }
    if (proj < 4.5) {                       // latlong
        float span = proj < 3.5 ? 6.2831853 : 3.14159265;
        float lon = p.x * span * 0.5;
        float lat = -p.y * 3.14159265 * 0.5;
        return vec3(sin(lon) * cos(lat), sin(lat), cos(lon) * cos(lat));
    }
    if (proj < 6.5) {                       // little planet (stereo)
        vec2 q = p * (planetScale / 100.0);
        float r2 = dot(q, q);
        return normalize(vec3(2.0 * q.x, r2 - 1.0, -2.0 * q.y));
    }
    // mirror ball
    vec2 q = p / max(mirrorRadius / 100.0, 0.05);
    float r2 = clamp(dot(q, q), 0.0, 1.0);
    vec3 n = vec3(q.x, -q.y, sqrt(max(1.0 - r2, 0.0)));
    return normalize(reflect(vec3(0.0, 0.0, -1.0), n));
}
vec2 lens_project_in(vec3 ray, float proj, float fovDeg) {
    float fov = radians(clamp(fovDeg, 5.0, 360.0));
    float theta = acos(clamp(ray.z, -1.0, 1.0));
    vec2 dir = length(ray.xy) > 1e-5 ? normalize(ray.xy) : vec2(0.0);
    dir.y = -dir.y;
    if (proj < 0.5) {
        float f = 1.0 / tan(fov * 0.5);
        return vec2(ray.x, -ray.y) / max(ray.z, 0.02) / f;
    }
    if (proj < 1.5 || proj > 4.5 && proj < 5.5)
        return dir * (theta / (fov * 0.5));
    if (proj < 2.5)
        return dir * (sin(theta * 0.5) / max(sin(fov * 0.25), 0.01));
    if (proj < 4.5) {
        float span = proj < 3.5 ? 6.2831853 : 3.14159265;
        float lon = atan(ray.x, ray.z);
        float lat = asin(clamp(ray.y, -1.0, 1.0));
        return vec2(lon / (span * 0.5), -lat / (3.14159265 * 0.5));
    }
    if (proj < 6.5) {
        float d = max(1.0 - ray.y, 0.02);
        return vec2(ray.x, -ray.z) / d * (100.0 / max(planetScale, 1.0));
    }
    vec3 n = normalize(ray + vec3(0.0, 0.0, 1.0));
    return vec2(n.x, -n.y) * (mirrorRadius / 100.0);
}
vec3 lens_rotate(vec3 v, float yaw, float pitch, float rollA) {
    float cy = cos(yaw); float sy = sin(yaw);
    v = vec3(cy * v.x + sy * v.z, v.y, -sy * v.x + cy * v.z);
    float cp = cos(pitch); float sp = sin(pitch);
    v = vec3(v.x, cp * v.y - sp * v.z, sp * v.y + cp * v.z);
    float cr = cos(rollA); float sr = sin(rollA);
    v = vec3(cr * v.x - sr * v.y, sr * v.x + cr * v.y, v.z);
    return v;
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_src(uv);
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - outShift) * 2.0;
    p.x *= asp * aspectCorrect;
    p /= max(outScale / 100.0, 0.01);
    p = pow(abs(p), vec2(fovCurve)) * sign(p) *
        pow(1.0, 1.0 - fovCurve);
    vec3 ray = lens_ray_from_out(p, outProj, outFov);
    float stab = stabilizeAmt / 100.0;
    float wob = sin(aurea.time.x * 2.1) * 0.01 * stab;
    ray = lens_rotate(ray, pan + wob, tilt + wob * 0.7,
                      roll + radians(horizonLevel));
    vec2 q = lens_project_in(ray, inProj, inFov);
    // undistortion polynomial + barrel/pincushion + flatten
    float r2 = dot(q, q);
    float poly = 1.0 + undistort1 * r2 + undistort2 * r2 * r2 +
                 barrel * r2 - pincushion * r2 * r2;
    q *= poly;
    q.x *= 1.0 + flattenX / 100.0 * r2 * 0.5;
    q.y *= 1.0 + flattenY / 100.0 * r2 * 0.5;
    q += vec2(perspX, perspY) * r2 * 0.4;
    float corner = smoothstep(0.6, 1.6, length(q));
    q *= 1.0 - corner * cornerStretch / 100.0 * 0.18;
    q.x /= max(asp * aspectCorrect, 0.01);
    q *= max(inScale / 100.0, 0.01);
    vec2 srcUv = centerPoint + (inShift - 0.5) + q * 0.5;
    int taps = int(clamp(qualityTaps, 1.0, 16.0));
    vec4 col = vec4(0.0);
    vec2 caOff = fx_uv(normalize(uv - centerPoint + vec2(1e-4)) *
                       chromaAberr);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jit = taps > 1 ? fx_uv(vec2(cos(a), sin(a)) * 0.8) : vec2(0.0);
        vec4 s = rx_src_e(srcUv + jit, edgeMode);
        if (abs(chromaAberr) > 0.05) {
            s.r = rx_src_e(srcUv + jit + caOff, edgeMode).r;
            s.b = rx_src_e(srcUv + jit - caOff, edgeMode).b;
        }
        col += s;
    }
    col /= float(taps);
    if (softenAmt > 0.05) {
        vec4 bl = fx_blur_src(srcUv, softenAmt, 12);
        col = mix(col, bl, 0.5);
    }
    if (sharpenAmt > 0.5) {
        vec4 bl = fx_blur_src(srcUv, 2.5, 12);
        col.rgb += (col.rgb - bl.rgb) * (sharpenAmt / 100.0) * 0.5;
    }
    float vig = 1.0 + vignetteCorrect / 100.0 *
                smoothstep(0.2, 1.2, length(q));
    col.rgb *= vig;
    return rx_tail(col, uv, orig, col - orig);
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
