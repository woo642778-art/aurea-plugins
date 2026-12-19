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

// Returns albedo; rough/metal/emissive via out params. p = object-space
// position in px, patScale in %. col1/col2 are the user colours.
vec3 vc_material(float matId, vec3 p, vec3 col1, vec3 col2, float patScale,
                 out float rough, out float metal, out vec3 emissive) {
    int m = int(floor(matId + 0.5));
    vec3 q = p * (patScale / 100.0) / 140.0;
    rough = 0.35; metal = 0.0; emissive = vec3(0.0);
    vec3 albedo = col1;
    if (m == 0) {          // polished gold
        albedo = mix(vec3(0.83, 0.55, 0.16), col1, 0.35);
        rough = 0.16; metal = 1.0;
    } else if (m == 1) {   // chrome
        albedo = mix(vec3(0.92), col1, 0.18);
        rough = 0.05; metal = 1.0;
    } else if (m == 2) {   // brushed steel: anisotropic streaks
        float streak = fx_noise(vec2(q.x * 2.0, q.y * 90.0));
        albedo = mix(vec3(0.55), col1, 0.3) * (0.82 + 0.36 * streak);
        rough = 0.32 + 0.25 * streak; metal = 1.0;
    } else if (m == 3) {   // copper
        albedo = mix(vec3(0.72, 0.35, 0.2), col1, 0.3);
        rough = 0.24; metal = 1.0;
    } else if (m == 4) {   // car paint: flake sparkle under clearcoat
        float flake = step(0.93, fx_hash(floor(q.xy * 160.0) +
                                          floor(q.z * 160.0)));
        albedo = col1 * (0.9 + 0.5 * flake);
        rough = 0.12; metal = 0.25;
    } else if (m == 5) {   // matte plastic
        albedo = col1; rough = 0.62; metal = 0.0;
    } else if (m == 6) {   // rubber
        albedo = mix(col1, vec3(0.03), 0.72);
        rough = 0.92; metal = 0.0;
    } else if (m == 7) {   // glass (fresnel handled by caller via metal<0)
        albedo = mix(vec3(0.9), col1, 0.4);
        rough = 0.06; metal = -1.0;
    } else if (m == 8) {   // marble: warped veins
        float vein = abs(sin((q.x * 2.2 + q.y * 0.7 +
                              fx_fbm(q.xy * 1.6, 4) * 7.0) * 3.1416));
        float v = pow(1.0 - vein, 6.0);
        albedo = mix(mix(vec3(0.92), col1, 0.25), col2, v * 0.85);
        rough = 0.22; metal = 0.05;
    } else if (m == 9) {   // wood: growth rings warped by noise
        float rings = sin((length(q.xy * vec2(1.0, 0.35)) * 9.0 +
                           fx_fbm(q.xy * 2.0, 3) * 4.0) * 3.1416);
        float g = rings * 0.5 + 0.5;
        albedo = mix(col2, col1, 0.35 + 0.65 * g);
        rough = 0.55; metal = 0.0;
    } else if (m == 10) {  // carbon fiber weave
        vec2 cell = floor(q.xy * 26.0);
        float weave = mod(cell.x + cell.y, 2.0);
        vec2 f = fract(q.xy * 26.0);
        float shade = weave < 0.5 ? sin(f.x * 3.1416) : sin(f.y * 3.1416);
        albedo = mix(vec3(0.02), mix(col1, vec3(0.16), 0.6),
                     0.25 + 0.75 * shade);
        rough = 0.28 + 0.3 * (1.0 - shade); metal = 0.35;
    } else if (m == 11) {  // diamond plate
        vec2 cell = floor(q.xy * 7.0);
        vec2 f = fract(q.xy * 7.0) - 0.5;
        float bar = smoothstep(0.34, 0.1, abs(f.x + f.y)) *
                    smoothstep(0.5, 0.18, length(f));
        albedo = mix(vec3(0.42), col1, 0.3) * (0.75 + 0.55 * bar);
        rough = 0.4 - 0.22 * bar; metal = 0.9;
    } else if (m == 12) {  // neon emissive
        albedo = col1 * 0.25; rough = 0.4;
        emissive = col1 * 2.6;
    } else if (m == 13) {  // hologram scanlines
        float scan = 0.55 + 0.45 * sin(q.y * 220.0 - aurea.time.x * 6.0);
        albedo = col1 * 0.3; rough = 0.3; metal = 0.1;
        emissive = col1 * scan * 1.5;
    } else if (m == 14) {  // lava rock: dark crust, glowing cracks
        float crust = fx_fbm(q.xy * 2.6 + q.z, 4);
        float crack = pow(1.0 - abs(crust * 2.0 - 1.0), 7.0);
        albedo = mix(vec3(0.05), col2, crust * 0.5);
        rough = 0.9;
        emissive = mix(vec3(0.9, 0.22, 0.0), col1, 0.35) * crack * 2.4;
    } else {               // toon: flat colour, caller quantises light
        albedo = col1; rough = 0.85; metal = -2.0;
    }
    return albedo;
}
vec3 vc_env(vec3 dir, float eType, float eRot, sampler2D envTex,
            bool envConnected) {
    if (envConnected) {
        vec3 d = fx_rot(dir.xy, -eRot).xyy;
        d = vec3(d.x, dir.y, d.y);
        vec2 euv = vec2(atan(d.z, d.x) / 6.2831853 + 0.5,
                        acos(clamp(d.y, -1.0, 1.0)) / 3.14159265);
        return textureLod(envTex, euv, 0.0).rgb;
    }
    int et = int(floor(eType + 0.5));
    float h = clamp(dir.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 sky; vec3 ground; vec3 sunCol; vec3 sunDir;
    if (et == 0) {         // studio softboxes
        sky = vec3(0.75, 0.8, 0.88); ground = vec3(0.08, 0.08, 0.1);
        sunCol = vec3(2.6); sunDir = normalize(vec3(-0.5, 0.75, -0.45));
    } else if (et == 1) {  // sunset
        sky = vec3(0.32, 0.42, 0.72); ground = vec3(0.16, 0.07, 0.05);
        sunCol = vec3(3.2, 1.5, 0.65);
        sunDir = normalize(vec3(0.75, 0.16, -0.4));
    } else if (et == 2) {  // night city
        sky = vec3(0.03, 0.05, 0.11); ground = vec3(0.02);
        sunCol = vec3(0.7, 0.85, 1.3);
        sunDir = normalize(vec3(-0.3, 0.8, -0.5));
    } else {               // softbox strip
        sky = vec3(0.5); ground = vec3(0.05);
        sunCol = vec3(3.4); sunDir = normalize(vec3(0.0, 0.9, -0.44));
    }
    vec3 d = dir;
    d.xz = fx_rot(d.xz, -eRot);
    vec3 col = mix(ground, sky, pow(h, 1.4));
    float sun = pow(max(dot(d, sunDir), 0.0), 90.0);
    col += sunCol * sun;
    if (et == 2) {  // city light specks near horizon
        float speck = step(0.985, fx_hash(floor(vec2(
            atan(d.z, d.x) * 90.0, d.y * 160.0))));
        col += vec3(1.0, 0.75, 0.45) * speck *
               smoothstep(0.35, 0.02, abs(d.y));
    }
    if (et == 0 || et == 3) {  // softbox rectangles
        float box1 = smoothstep(0.55, 0.75, d.y) *
                     smoothstep(0.75, 0.35, abs(d.x + 0.35));
        col += vec3(1.5) * box1;
    }
    return col;
}
// GGX-ish specular + fresnel environment reflection for one surface point.
vec3 vc_shade(vec3 albedo, float rough, float metal, vec3 emissive,
              vec3 n, vec3 viewDir, vec3 keyDir, vec3 kCol, float kInt,
              float fInt, vec3 envRefl, float ao) {
    float ndv = clamp(dot(n, viewDir), 0.0, 1.0);
    vec3 f0 = mix(vec3(0.04), albedo, clamp(metal, 0.0, 1.0));
    vec3 fres = f0 + (1.0 - f0) * pow(1.0 - ndv, 5.0);
    vec3 hv = normalize(keyDir + viewDir);
    float ndh = clamp(dot(n, hv), 0.0, 1.0);
    float alpha = max(rough * rough, 0.004);
    float denom = ndh * ndh * (alpha * alpha - 1.0) + 1.0;
    float ggx = alpha * alpha / max(3.14159265 * denom * denom, 1e-6);
    float ndl = clamp(dot(n, keyDir), 0.0, 1.0);
    vec3 spec = ggx * fres * ndl * kCol * kInt * 0.28;
    vec3 diffuse = albedo * (1.0 - clamp(metal, 0.0, 1.0)) *
        (kCol * ndl * kInt + vec3(0.55, 0.65, 0.85) * fInt +
         vec3(0.16)) * ao;
    if (metal < -1.5) {  // toon: quantised diffuse bands
        float band = floor(ndl * 3.0 + 0.5) / 3.0;
        diffuse = albedo * (0.32 + 0.85 * band) * kCol *
                  (0.4 + kInt * 0.6) * ao;
        spec *= 0.15;
    }
    vec3 refl = envRefl * fres * (1.0 - rough * 0.72);
    if (metal < -0.5 && metal > -1.5) {  // glass: mostly reflection
        diffuse *= 0.12;
        refl *= 1.6;
    }
    return diffuse + spec + refl + emissive;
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

float ps_height(float a) {
    int bs = int(floor(bevelStyle + 0.5));
    float t = clamp(a, 0.0, 1.0);
    if (bs == 0) return sqrt(max(1.0 - pow(1.0 - t, 2.0), 0.0));
    if (bs == 1) return t;
    if (bs == 2) return floor(t * 4.0 + 0.5) / 4.0;
    if (bs == 3) return 1.0 - sqrt(max(1.0 - t * t, 0.0));
    return sin(t * 1.5708);
}
vec4 v3_core(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 blur = textureLod(psb, uv, 0.0);
    vec2 px = fx_px(uv);
    float e = max(edgeSmooth, 1.0);
    vec2 ex = fx_uv(vec2(e, 0.0)); vec2 ey = fx_uv(vec2(0.0, e));
    float aR = textureLod(psb, uv + ex, 0.0).a;
    float aL = textureLod(psb, uv - ex, 0.0).a;
    float aD = textureLod(psb, uv + ey, 0.0).a;
    float aU = textureLod(psb, uv - ey, 0.0).a;
    float hC = ps_height(clamp(blur.a * (46.0 / max(bevelWidth, 2.0)) *
                               2.2, 0.0, 1.0));
    vec2 grad = vec2(ps_height(clamp(aR * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)) -
                     ps_height(clamp(aL * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)),
                     ps_height(clamp(aD * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)) -
                     ps_height(clamp(aU * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)))
                / (2.0 * e);
    // Face bulge: gentle dome across the flat face.
    vec2 centred = (uv - 0.5) * aurea.region.zw;
    grad += centred / max(aurea.region.zw, vec2(1.0)) *
            (faceBulge / 100.0) * 0.012 * blur.a;
    vec3 n = normalize(vec3(-grad * bevelHeight * 9.0, 1.0));
    if (bumpAmt > 0.5) {
        vec2 bp = fx_rot(px, -patternRot) / 40.0 * (patternScale / 100.0);
        float bn = fx_fbm(bp, 3);
        n = normalize(n + vec3(bn - 0.5, fx_fbm(bp + 31.0, 3) - 0.5, 0.0) *
                      (bumpAmt / 100.0) * 0.35);
    }
    vec3 viewDir = vec3(0.0, 0.0, 1.0);
    vec3 keyDir = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl),
                                 cos(keyAz) * cos(keyEl)));
    vec3 patP = vec3(fx_rot(px, -patternRot), hC * 60.0);
    float rough, metal; vec3 emissive;
    vec3 c1 = faceFromLayer > 0.5 ? fx_straight(src).rgb
                                  : fx_straight(color1).rgb;
    vec3 albedo = vc_material(material, patP, c1,
                              fx_straight(color2).rgb, patternScale,
                              rough, metal, emissive);
    float roughE, metalE; vec3 emissiveE;
    vec3 albE = vc_material(edgeMaterial, patP,
                            fx_straight(edgeColor).rgb,
                            fx_straight(color2).rgb, patternScale,
                            roughE, metalE, emissiveE);
    float edgeW = smoothstep(0.97, 0.72, blur.a) *
                  smoothstep(0.02, 0.2, src.a + blur.a * 0.5);
    albedo = mix(albedo, albE, edgeW);
    rough = mix(rough, roughE, edgeW) * (roughAdj / 100.0);
    metal = mix(metal, metalE, edgeW);
    if (metal >= 0.0) metal *= metalAdj / 100.0;
    emissive = mix(emissive, emissiveE, edgeW) * (emissionBoost / 100.0);
    if (texLayer_connected) {
        vec4 tx = textureLod(texLayer, aurea_layer_uv(uv), 0.0);
        albedo = mix(albedo, fx_straight(tx).rgb,
                     (texAmount / 100.0) * tx.a);
    }
    float ao = 1.0 - (aoAmt / 100.0) *
               clamp((1.0 - blur.a) * smoothstep(0.0, 0.35, src.a) * 1.6,
                     0.0, 0.85);
    if (scratchAmt > 0.5) {
        float scr = step(0.97, fx_hash(vec2(floor(px.x * 0.7 + px.y * 2.3),
                                            floor(px.y / 26.0))));
        albedo = mix(albedo, vec3(0.75), scr * (scratchAmt / 100.0) * 0.7);
        rough = mix(rough, 0.75, scr * (scratchAmt / 100.0));
    }
    if (patinaAmt > 0.5) {
        float pat = smoothstep(0.45, 0.8,
                               fx_fbm(px / 130.0 * (patternScale / 100.0), 4));
        albedo = mix(albedo, fx_straight(color2).rgb,
                     pat * (patinaAmt / 100.0) * 0.8);
        rough = mix(rough, 0.9, pat * (patinaAmt / 100.0));
    }
    vec3 env = vc_env(reflect(-viewDir, n), envType, envRot, envLayer,
                      envLayer_connected) * (envBright / 100.0) *
               (fresnelAmt / 100.0) * (0.65 + clearcoatAmt / 100.0 * 0.6);
    vec3 col = vc_shade(albedo, clamp(rough, 0.02, 1.0), metal, emissive,
                        n, viewDir, keyDir, fx_straight(keyColor).rgb,
                        keyInt / 100.0, fillInt / 100.0, env, ao);
    float alpha = clamp(src.a + blur.a * 0.35, 0.0, 1.0);
    if (metal < -0.5 && metal > -1.5) {  // glass: refract the backdrop
        vec2 ruv = uv + n.xy * (refractAmt / 100.0) * 0.045;
        vec3 behind = fx_straight(fx_src(ruv)).rgb;
        col = mix(behind * 0.85, col, 0.55);
        alpha = clamp(alpha * 0.92, 0.0, 1.0);
    }
    // Drop shadow from the blurred matte, offset along the shadow angle.
    vec2 shOff = fx_dir(shadowAngle) * shadowDist;
    float shA = textureLod(psb, uv - fx_uv(shOff), 0.0).a;
    float shBlur = textureLod(psb, uv - fx_uv(shOff) +
                     fx_uv(vec2(shadowSoft * 0.4, 0.0)), 0.0).a;
    float shadow = clamp(mix(shA, shBlur, 0.5), 0.0, 1.0) *
                   (shadowOpacity / 100.0) * (1.0 - alpha);
    vec3 shCol = fx_straight(shadowColor).rgb;
    int rm = int(floor(renderMode + 0.5));
    vec4 outc;
    if (rm == 2) {
        outc = aurea_premultiply(vec4(n * 0.5 + 0.5, alpha));
    } else if (rm == 1) {
        outc = vec4(col * alpha + shCol * shadow,
                    clamp(alpha + shadow, 0.0, 1.0));
    } else {
        vec3 base = fx_straight(src).rgb * (1.0 - alpha) +
                    shCol * shadow;
        outc = vec4(base + col * alpha,
                    clamp(max(src.a, alpha + shadow), 0.0, 1.0));
    }
    return vc_finish(outc, uv, src, psb);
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
