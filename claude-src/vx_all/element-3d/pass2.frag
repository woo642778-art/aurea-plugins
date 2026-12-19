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

mat3 el_rot() {
    float ax = rotX;
    float ay = rotY + spinY * aurea.time.x * 0.0174533;
    float az = rotZ;
    mat3 rx = mat3(1.0, 0.0, 0.0,
                   0.0, cos(ax), sin(ax),
                   0.0, -sin(ax), cos(ax));
    mat3 ry = mat3(cos(ay), 0.0, -sin(ay),
                   0.0, 1.0, 0.0,
                   sin(ay), 0.0, cos(ay));
    mat3 rz = mat3(cos(az), sin(az), 0.0,
                   -sin(az), cos(az), 0.0,
                   0.0, 0.0, 1.0);
    return rz * ry * rx;
}
vec3 el_center() {
    vec2 c = aurea_comp_px(vec2(0.5));
    return vec3(c.x + posX, c.y + posY, posZ);
}
float el_prim(vec3 p) {
    int ot = int(floor(objType + 0.5));
    float s = primSize * 0.5;
    if (ot == 1) return length(p) - s;
    if (ot == 2) {
        vec3 b = vec3(s, s * 0.72, s * 0.72) - roundness;
        vec3 d = abs(p) - b;
        return length(max(d, vec3(0.0))) + min(max(d.x, max(d.y, d.z)),
               0.0) - roundness;
    }
    if (ot == 3) {
        vec2 q = vec2(length(p.xz) - s, p.y);
        return length(q) - thickness * 0.5;
    }
    if (ot == 4) {
        vec2 d = vec2(length(p.xz) - s * 0.62, abs(p.y) - s);
        return length(max(d, vec2(0.0))) + min(max(d.x, d.y), 0.0);
    }
    if (ot == 5) {
        float h = s * 1.5;
        vec2 q = vec2(length(p.xz), p.y + h * 0.5);
        vec2 tip = vec2(0.0, h);
        vec2 e = tip - vec2(s * 0.75, 0.0);
        float t = clamp(dot(q - vec2(s * 0.75, 0.0), e) / dot(e, e),
                        0.0, 1.0);
        vec2 proj = vec2(s * 0.75, 0.0) + e * t;
        float d = length(q - proj);
        if (q.y < 0.0) d = max(d, -q.y);
        return (q.x < s * 0.75 * (1.0 - q.y / h) && q.y > 0.0 &&
                q.y < h) ? -d : d;
    }
    if (ot == 6) {
        vec3 q = p;
        q.y -= clamp(q.y, -s * 0.7, s * 0.7);
        return length(q) - s * 0.55;
    }
    if (ot == 7) {
        vec3 q = abs(p);
        return (q.x + q.y + q.z - s * 1.35) * 0.5773;
    }
    if (ot == 8) {  // star prism
        float sides = float(int(clamp(polySides, 3.0, 12.0)));
        float ang = atan(p.y, p.x);
        float seg = 6.2831853 / sides;
        float a = mod(ang, seg) - seg * 0.5;
        float rEdge = mix(s, s * starInner / 100.0,
                          abs(a) / (seg * 0.5));
        float d2 = length(p.xy) - rEdge;
        float dz = abs(p.z) - thickness * 0.5;
        vec2 w = vec2(d2, dz);
        return length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0);
    }
    // ring: flat annulus
    float d2 = abs(length(p.xy) - s) - thickness * 0.32;
    float dz = abs(p.z) - thickness * 0.5;
    vec2 w = vec2(d2, dz);
    return length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0);
}
float el_extrude(vec3 p, vec2 uvHint) {
    // True signed distance to the silhouette from the JFA texture:
    // rg = nearest boundary uv, b = own alpha (sign).
    vec2 luv = vec2(0.5) + p.xy / max(aurea.region.zw, vec2(1.0)) *
               (100.0 / max(objScale, 1.0));
    vec2 ruv = aurea_uv_from_layer(luv);
    vec4 sdfTex = textureLod(e3a, ruv, 0.0);
    float dist = length((sdfTex.rg - ruv) * aurea.region.zw);
    float d2 = sdfTex.b > 0.5 ? -dist : dist;   // negative inside, px
    float hd = extrudeDepth * 0.5;
    float bev = clamp(bevelSize, 0.0, hd);
    int bp = int(floor(bevelProfile + 0.5));
    float u = -d2;                              // depth inside silhouette
    if (bp == 0 && bev > 0.5) {
        // rounded bevel: exact rounded-rect cross-section in (u, z)
        vec2 q = vec2(bev - u, abs(p.z) - (hd - bev));
        return length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - bev;
    }
    float edgeT = clamp(u / max(bev, 1.0), 0.0, 1.0);
    float prof;
    if (bp == 1) prof = edgeT;
    else if (bp == 2) prof = floor(edgeT * 3.0 + 0.5) / 3.0;
    else if (bp == 3) prof = 1.0 - sqrt(max(1.0 - edgeT * edgeT, 0.0));
    else prof = sqrt(max(1.0 - pow(1.0 - edgeT, 2.0), 0.0));
    float halfD = hd - bev * (1.0 - prof);
    vec2 w = vec2(d2, abs(p.z) - halfD);
    return (length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0)) * 0.85;
}

float el_single(vec3 p) {
    if (objType < 0.5) return el_extrude(p, vec2(0.0));
    return el_prim(p);
}
vec3 el_instance_offset(float i, float n, out float iScale) {
    int rs = int(floor(repShape + 0.5));
    iScale = 1.0;
    if (rs == 0 || n < 1.5) {
        float b = clamp(buildIn / 100.0, 0.0, 1.0);
        iScale = mix(0.001, 1.0, smoothstep(0.0, 0.35, b));
        return vec3(0.0);
    }
    vec3 off = vec3(0.0);
    float h1 = fx_hash(vec2(i * 3.17, float(randSeed)));
    float h2 = fx_hash(vec2(float(randSeed), i * 5.71));
    float h3 = fx_hash(vec2(i * 7.93, float(randSeed) * 2.0));
    if (rs == 1) {  // grid
        float cols = ceil(sqrt(n));
        float rows = ceil(n / cols);
        float cx = mod(i, cols);
        float cy = floor(i / cols);
        float cell = repSize / max(cols, 1.0);
        off = vec3((cx - (cols - 1.0) * 0.5) * cell,
                   (cy - (rows - 1.0) * 0.5) * cell, 0.0);
    } else if (rs == 2) {  // ring
        float ang = i / n * 6.2831853;
        off = vec3(cos(ang), sin(ang) * 0.62, sin(ang)) * repSize * 0.5;
    } else if (rs == 3) {  // sphere (fibonacci)
        float y = 1.0 - (i / max(n - 1.0, 1.0)) * 2.0;
        float r = sqrt(max(1.0 - y * y, 0.0));
        float th = i * 2.39996323;
        off = vec3(cos(th) * r, y, sin(th) * r) * repSize * 0.5;
    } else {  // line
        off = vec3((i / max(n - 1.0, 1.0) - 0.5) * repSize, 0.0, 0.0);
    }
    off += (vec3(h1, h2, h3) - 0.5) * repSize * 0.35 *
           (repRandom / 100.0);
    off.y += sin(aurea.time.x * 2.4 + i * 0.85) * waveAmp;
    vec3 dir = length(off) > 1.0 ? normalize(off)
                                 : vec3(h1 - 0.5, h2 - 0.5, h3 - 0.5);
    off += dir * (explodeAmt / 100.0) * repSize * 0.45;
    // Animate-in: instances scale up in seeded order.
    float order = mix(i / n, h1, buildSpread / 100.0);
    float b = clamp((buildIn / 100.0 - order * 0.72) / 0.28, 0.0, 1.0);
    iScale = mix(0.001, 1.0, b * b * (3.0 - 2.0 * b));
    iScale *= 1.0 + (h2 - 0.5) * (randScale / 100.0) * 1.4;
    return off;
}
float el_sdf(vec3 wp) {
    vec3 c = el_center();
    mat3 rot = el_rot();
    vec3 p = transpose(rot) * (wp - c) / max(objScale / 100.0, 0.01);
    int rs = int(floor(repShape + 0.5));
    if (rs == 0) return el_single(p) * (objScale / 100.0);
    float n = clamp(repCount, 1.0, 64.0);
    int count = int(n);
    float best = 1e7;
    for (int i = 0; i < 64; ++i) {
        if (i >= count) break;
        float iScale;
        vec3 off = el_instance_offset(float(i), n, iScale);
        vec3 lp = p - off;
        float bound = primSize * 1.35 * iScale + extrudeDepth;
        if (length(lp) - bound > best) continue;
        if (randRot > 0.5) {
            float ra = (fx_hash(vec2(float(i), float(randSeed))) - 0.5) *
                       (randRot / 100.0) * 6.2831 +
                       aurea.time.x * spinY * 0.0174533;
            lp.xz = fx_rot(lp.xz, ra);
            lp.xy = fx_rot(lp.xy, ra * 0.6);
        }
        float d = el_single(lp / max(iScale, 0.001)) * iScale;
        best = min(best, d);
    }
    return best * (objScale / 100.0);
}
vec3 el_normal(vec3 p) {
    float e = 1.6;
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * el_sdf(p + k.xyy * e) +
                     k.yyx * el_sdf(p + k.yyx * e) +
                     k.yxy * el_sdf(p + k.yxy * e) +
                     k.xxx * el_sdf(p + k.xxx * e));
}
vec4 aurea_main(vec2 uv) {
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    vec3 centre = el_center();
    float boundR = (repShape > 0.5 ? repSize * 0.85 : 0.0) +
                   primSize * 1.5 + extrudeDepth +
                   max(aurea.region.z, aurea.region.w) * 0.75;
    boundR *= max(objScale / 100.0, 0.05);
    vec3 oc = ro - centre;
    float bq = dot(oc, rd);
    float cq = dot(oc, oc) - boundR * boundR;
    float disc = bq * bq - cq;
    float t = 0.0;
    float tMax = 9000.0;
    bool mayHit = disc > 0.0;
    if (mayHit) {
        t = max(-bq - sqrt(disc), 0.0);
        tMax = -bq + sqrt(disc);
    }
    int q = int(floor(quality + 0.5));
    int steps = q == 0 ? 44 : (q == 1 ? 72 : 96);
    float hitT = -1.0;
    float minRatio = 1e7;
    if (mayHit) {
        for (int i = 0; i < 96; ++i) {
            if (i >= steps || t > tMax) break;
            vec3 p = ro + rd * t;
            float d = el_sdf(p);
            minRatio = min(minRatio, d / max(t * 0.0011, 0.35));
            if (d < max(0.35, t * 0.00035)) { hitT = t; break; }
            t += max(d * 0.82, 0.7);
        }
    }
    vec3 keyDir = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl),
                                 -cos(keyAz) * cos(keyEl)));
    vec3 keyCol = fx_straight(keyColor).rgb;
    vec4 outc = vec4(0.0);
    float depth = 1.0;
    if (hitT > 0.0) {
        vec3 p = ro + rd * hitT;
        vec3 n = el_normal(p);
        depth = clamp(hitT / 6000.0, 0.0, 1.0);
        mat3 rot = el_rot();
        vec3 lp = transpose(rot) * (p - centre) /
                  max(objScale / 100.0, 0.01);
        vec3 ln = transpose(rot) * n;
        // Face vs bevel/edge material by local normal.
        float edgeW = objType < 0.5 ?
            smoothstep(0.92, 0.55, abs(ln.z)) :
            smoothstep(0.75, 0.35, abs(ln.z)) * 0.6;
        float rough, metal; vec3 emissive;
        vec3 albF = vc_material(faceMaterial, lp,
                                fx_straight(faceColor).rgb,
                                fx_straight(edgeColor).rgb,
                                patternScale, rough, metal, emissive);
        float roughE, metalE; vec3 emissiveE;
        vec3 albE = vc_material(edgeMaterial, lp,
                                fx_straight(edgeColor).rgb,
                                fx_straight(edgeColor).rgb,
                                patternScale, roughE, metalE, emissiveE);
        vec3 albedo = mix(albF, albE, edgeW);
        rough = mix(rough, roughE, edgeW) * (roughAdj / 100.0);
        metal = mix(metal, metalE, edgeW);
        emissive = mix(emissive, emissiveE, edgeW) *
                   (emissionBoost / 100.0);
        // Procedural bump perturbs the normal.
        if (bumpAmt > 0.5) {
            float bn = fx_fbm(lp.xy / 46.0 * (patternScale / 100.0), 3);
            n = normalize(n + (bn - 0.5) * (bumpAmt / 100.0) * 0.22 *
                          vec3(1.0, 1.0, 0.4));
        }
        float ao = 1.0;
        if (aoAmt > 0.5) {
            float occ = 0.0;
            for (int i = 1; i <= 4; ++i) {
                float h = float(i) * 14.0;
                occ += clamp(h - el_sdf(p + n * h), 0.0, h) / h;
            }
            ao = 1.0 - clamp(occ * 0.32, 0.0, 1.0) * (aoAmt / 100.0);
        }
        float shadow = 1.0;
        if (shadowsOn > 0.5) {
            float res = 1.0;
            float st = 8.0;
            for (int i = 0; i < 12; ++i) {
                float d = el_sdf(p + keyDir * st);
                res = min(res, 27.0 * d / st);
                st += clamp(d, 6.0, 90.0);
                if (st > 1400.0) break;
            }
            shadow = clamp(res, 0.12, 1.0);
        }
        vec3 reflDir = reflect(rd, n);
        vec3 env = vc_env(reflDir, envType, envRot, envLayer,
                          envLayer_connected) * (envBright / 100.0);
        env = mix(env, vec3(0.32, 0.38, 0.48) * (envBright / 100.0),
                  clamp(rough, 0.0, 1.0) * 0.55);
        vec3 col = vc_shade(albedo, clamp(rough, 0.02, 1.0), metal,
                            emissive, n, -rd, keyDir,
                            keyCol * shadow, keyInt / 100.0,
                            0.32, env, ao);
        if (fogAmt > 0.5) {
            float f = 1.0 - exp(-hitT / 3200.0 * (fogAmt / 100.0) * 2.2);
            col = mix(col, vec3(0.6, 0.65, 0.72), clamp(f, 0.0, 1.0));
        }
        outc = vec4(col, clamp(1.25 - minRatio * 0.55, 0.0, 1.0));
    }
    // Floor catcher with soft shadow from the object bounds.
    int fm = int(floor(floorMode + 0.5));
    if (fm > 0 && abs(rd.y) > 1e-5) {
        float fy = centre.y + floorY;
        float tf = (fy - ro.y) / rd.y;
        if (tf > 0.0 && (hitT < 0.0 || tf < hitT)) {
            vec3 fp = ro + rd * tf;
            vec3 fn = vec3(0.0, rd.y > 0.0 ? -1.0 : 1.0, 0.0);
            vec3 env = vc_env(reflect(rd, fn), envType, envRot, envLayer,
                              envLayer_connected) * (envBright / 100.0);
            vec3 fcol = fx_straight(floorColor).rgb * 0.35 +
                        env * (fm == 1 ? 0.26 : 0.10);
            if (fm == 1) {
                // march the reflected ray against the object SDF
                vec3 rro = fp + fn * 2.0;
                vec3 rrd = reflect(rd, fn);
                float rt = 4.0; float rHit = -1.0;
                for (int i = 0; i < 40; ++i) {
                    float dd = el_sdf(rro + rrd * rt);
                    if (dd < max(0.6, rt * 0.001)) { rHit = rt; break; }
                    rt += max(dd * 0.85, 1.2);
                    if (rt > 3200.0) break;
                }
                if (rHit > 0.0) {
                    vec3 rp = rro + rrd * rHit;
                    vec3 rn = el_normal(rp);
                    mat3 rrot = el_rot();
                    vec3 rlp = transpose(rrot) * (rp - centre) /
                               max(objScale / 100.0, 0.01);
                    float rr2, rm2; vec3 rem2;
                    vec3 ralb = vc_material(faceMaterial, rlp,
                        fx_straight(faceColor).rgb,
                        fx_straight(edgeColor).rgb,
                        patternScale, rr2, rm2, rem2);
                    vec3 renv = vc_env(reflect(rrd, rn), envType, envRot,
                                       envLayer, envLayer_connected)
                              * (envBright / 100.0);
                    vec3 rcol = vc_shade(ralb, clamp(rr2, 0.02, 1.0), rm2,
                        rem2, rn, -rrd, keyDir, keyCol, keyInt / 100.0,
                        0.32, renv, 1.0);
                    float fresF = pow(1.0 - abs(dot(rd, fn)), 3.0);
                    fcol = mix(fcol, rcol, 0.35 + 0.55 * fresF);
                }
            }
            if (shadowsOn > 0.5) {
                float res = 1.0;
                float st = 10.0;
                for (int i = 0; i < 10; ++i) {
                    float d = el_sdf(fp + keyDir * st + vec3(0.0, -2.0, 0.0));
                    res = min(res, 33.0 * d / st);
                    st += clamp(d, 8.0, 120.0);
                    if (st > 1600.0) break;
                }
                fcol *= mix(0.35, 1.0, clamp(res, 0.0, 1.0));
            }
            float fade = smoothstep(4200.0, 900.0, length(fp.xz - centre.xz));
            outc = vec4(fcol, fade * 0.96);
            depth = clamp(tf / 6000.0, 0.0, 1.0);
        }
    }
    int rm = int(floor(renderMode + 0.5));
    if (rm == 2 && hitT > 0.0) {
        vec3 n = el_normal(ro + rd * hitT);
        outc = vec4(n * 0.5 + 0.5, 1.0);
    } else if (rm == 3) {
        outc = vec4(vec3(1.0 - depth) * step(0.001, outc.a), outc.a);
    }
    return outc;
}
