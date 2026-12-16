"""VX material library and image-based lighting shared by VX 3D Objects and VX Material Surface.

Thirty original procedural materials (own recipes, not vendor shader files): plastics, rubber, polished and
brushed metals, hammered bronze, car paint with metallic flakes and clear coat, pearl and anodised thin-film
colour, carbon-fibre weave, clear / tinted / frosted glass, ceramic, marble, concrete, wood, emissive neon,
hologram, crinkled gold foil, obsidian, diamond plate, toon, emissive grid, lava and ice.

Shading: GGX microfacet specular with Schlick Fresnel and Smith visibility, Lambert diffuse with energy
compensation for metals, clear-coat lobe, thin-film iridescence, transmission through a refracted background
lookup, emission. Environment: procedural studio (softboxes on a graded cyclorama), procedural sky with a sun, or a
layer mapped as a latitude / longitude panorama with a pre-blurred copy for rough reflections and irradiance.
"""

MAT_NAMES = ["Plastic Gloss", "Plastic Matte", "Rubber", "Chrome", "Polished Gold", "Brushed Steel",
             "Brushed Gold", "Copper", "Hammered Bronze", "Satin Silver", "Car Paint", "Pearl", "Carbon Fiber",
             "Glass Clear", "Glass Tinted", "Frosted Glass", "Ceramic Gloss", "Marble", "Concrete", "Wood",
             "Neon Emissive", "Hologram", "Gold Foil", "Obsidian", "Anodized Metal", "Diamond Plate", "Toon",
             "Emissive Grid", "Lava", "Ice"]

MAT = r"""
// ---- VX materials ----
struct VMat { vec3 alb; float met; float rgh; float cc; vec3 em; float tr; float ior; float ir; float rim; float toon; };
float vm_h(vec3 q_p) { return q_noise(q_p) * 0.5 + 0.5; }
float vm_fbm(vec3 q_p, int q_o) { return q_fbm(q_p, q_o, 0.5, 2.03) * 0.5 + 0.5; }
// height pattern of a material (for bump): returns height 0..1
float vm_height(int q_id, vec3 q_p) {
    if (q_id == 5 || q_id == 6) return vm_h(vec3(q_p.x * 0.4, q_p.y * 40.0, q_p.z * 40.0)) * 0.6 + vm_h(q_p * vec3(0.2, 9.0, 9.0)) * 0.4;
    if (q_id == 8) { vec4 q_c = q_cell(vec3(q_p.xy * 1.6, floor(q_p.z * 1.6)), 1.0); return smoothstep(0.0, 0.7, q_c.x); }
    if (q_id == 12) {
        vec2 q_g = fract(q_p.xy * 2.0); vec2 q_c = floor(q_p.xy * 2.0);
        float q_w = mod(q_c.x + q_c.y, 2.0) < 1.0 ? q_g.x : q_g.y;
        return sin(q_w * 3.14159265);
    }
    if (q_id == 15) return vm_fbm(q_p * 6.0, 3);
    if (q_id == 18) return vm_fbm(q_p * 3.0, 5);
    if (q_id == 22) { vec4 q_c = q_cell(vec3(q_p.xy * 3.0 + q_p.z, 1.0), 1.0); return q_c.y - q_c.x; }
    if (q_id == 25) {
        vec2 q_g = fract(q_p.xy * 1.2) - 0.5; vec2 q_c = floor(q_p.xy * 1.2);
        float q_a = mod(q_c.x + q_c.y, 2.0) < 1.0 ? 0.785398 : -0.785398;
        vec2 q_r = mat2(cos(q_a), sin(q_a), -sin(q_a), cos(q_a)) * q_g;
        return 1.0 - smoothstep(0.06, 0.12, length(vec2(q_r.x * 0.35, q_r.y)) - 0.1);
    }
    if (q_id == 29) return vm_fbm(q_p * 2.0, 4);
    return 0.0;
}
VMat vm_get(int q_id, vec3 q_p, vec3 q_c1, vec3 q_c2, float q_t) {
    VMat m; m.alb = q_c1; m.met = 0.0; m.rgh = 0.4; m.cc = 0.0; m.em = vec3(0.0); m.tr = 0.0; m.ior = 1.5; m.ir = 0.0;
    m.rim = 0.0; m.toon = 0.0;
    if (q_id == 0) { m.rgh = 0.12; }
    else if (q_id == 1) { m.rgh = 0.6; }
    else if (q_id == 2) { m.rgh = 0.85; m.alb = q_c1 * 0.35; }
    else if (q_id == 3) { m.alb = vec3(0.96); m.met = 1.0; m.rgh = 0.03; }
    else if (q_id == 4) { m.alb = vec3(1.0, 0.78, 0.34); m.met = 1.0; m.rgh = 0.08; }
    else if (q_id == 5) { m.alb = vec3(0.78, 0.79, 0.8); m.met = 1.0; m.rgh = 0.28; }
    else if (q_id == 6) { m.alb = vec3(1.0, 0.76, 0.36); m.met = 1.0; m.rgh = 0.3; }
    else if (q_id == 7) { m.alb = vec3(0.96, 0.58, 0.42); m.met = 1.0; m.rgh = 0.18; }
    else if (q_id == 8) { m.alb = vec3(0.72, 0.48, 0.26); m.met = 1.0; m.rgh = 0.32; }
    else if (q_id == 9) { m.alb = vec3(0.92); m.met = 1.0; m.rgh = 0.42; }
    else if (q_id == 10) {   // car paint: coloured base, metallic flakes, clear coat
        float q_f = q_hash3(floor(q_p * 18.0)).x;
        m.alb = q_c1 * (0.7 + 0.5 * q_f); m.met = 0.55; m.rgh = 0.35; m.cc = 1.0;
    }
    else if (q_id == 11) { m.alb = vec3(0.92, 0.9, 0.88); m.rgh = 0.22; m.cc = 0.6; m.ir = 0.8; }
    else if (q_id == 12) {
        vec2 q_c = floor(q_p.xy * 2.0); float q_sh = mod(q_c.x + q_c.y, 2.0);
        m.alb = mix(vec3(0.02), vec3(0.06), q_sh); m.rgh = 0.3; m.cc = 1.0;
    }
    else if (q_id == 13) { m.alb = vec3(1.0); m.tr = 1.0; m.rgh = 0.02; m.ior = 1.5; }
    else if (q_id == 14) { m.alb = q_c1; m.tr = 1.0; m.rgh = 0.04; m.ior = 1.52; }
    else if (q_id == 15) { m.alb = vec3(0.95); m.tr = 0.85; m.rgh = 0.45; m.ior = 1.5; }
    else if (q_id == 16) { m.alb = vec3(0.92, 0.91, 0.88); m.rgh = 0.1; m.cc = 0.8; }
    else if (q_id == 17) {   // marble: turbulent veins
        float q_v = sin(q_p.x * 1.3 + vm_fbm(q_p * 1.2, 5) * 7.0);
        float q_vein = pow(1.0 - abs(q_v), 6.0);
        m.alb = mix(q_c1 * 0.95 + 0.05, q_c2 * 0.6, q_vein); m.rgh = 0.12; m.cc = 0.5;
    }
    else if (q_id == 18) { float q_n = vm_fbm(q_p * 3.0, 5); m.alb = vec3(0.45, 0.44, 0.42) * (0.75 + 0.5 * q_n); m.rgh = 0.9; }
    else if (q_id == 19) {   // wood rings around the object's y axis with grain noise
        float q_r = length(q_p.xz) * 2.2 + vm_fbm(q_p * vec3(1.5, 0.2, 1.5), 4) * 2.0;
        float q_ring = smoothstep(0.0, 0.5, abs(fract(q_r) - 0.5));
        m.alb = mix(vec3(0.33, 0.17, 0.07), vec3(0.62, 0.38, 0.18), q_ring) * (0.85 + 0.3 * vm_h(q_p * vec3(0.5, 30.0, 0.5)));
        m.rgh = 0.5; m.cc = 0.3;
    }
    else if (q_id == 20) { m.alb = q_c1 * 0.2; m.em = q_c1 * 4.0; m.rgh = 0.3; }
    else if (q_id == 21) {   // hologram: fresnel-driven emission with scanlines (fresnel applied in shading)
        float q_s = 0.6 + 0.4 * sin(q_p.y * 40.0 - q_t * 6.0);
        m.alb = q_c1 * 0.15; m.em = q_c1 * q_s * 1.2; m.rgh = 0.2; m.tr = 0.75; m.ior = 1.02; m.rim = 1.0;
    }
    else if (q_id == 22) { m.alb = vec3(1.0, 0.8, 0.38); m.met = 1.0; m.rgh = 0.15; }
    else if (q_id == 23) { m.alb = vec3(0.01); m.rgh = 0.06; m.cc = 1.0; }
    else if (q_id == 24) { m.alb = q_c1; m.met = 1.0; m.rgh = 0.25; m.ir = 0.6; }
    else if (q_id == 25) { m.alb = vec3(0.7, 0.71, 0.72); m.met = 1.0; m.rgh = 0.25; }
    else if (q_id == 26) { m.toon = 1.0; m.rgh = 0.5; }
    else if (q_id == 27) {
        vec3 q_g = abs(fract(q_p * 1.5) - 0.5);
        float q_l = 1.0 - smoothstep(0.02, 0.05, min(q_g.x, min(q_g.y, q_g.z)) );
        m.alb = vec3(0.02); m.em = q_c1 * q_l * 3.0; m.rgh = 0.4;
    }
    else if (q_id == 28) {
        float q_n = vm_fbm(q_p * 2.0 + vec3(0.0, q_t * 0.2, 0.0), 5);
        float q_hot = smoothstep(0.45, 0.75, q_n);
        m.alb = vec3(0.02, 0.018, 0.016); m.em = mix(vec3(0.0), mix(vec3(2.5, 0.35, 0.0), vec3(5.0, 3.0, 0.8), q_hot), q_hot); m.rgh = 0.92;
    }
    else if (q_id == 29) { m.alb = vec3(0.75, 0.88, 1.0); m.tr = 0.7; m.rgh = 0.12; m.ior = 1.31; }
    return m;
}
// ---- environment (world: x right, y down, z away from the camera) ----
float vm_box(vec3 q_d, vec3 q_c, vec2 q_sz, float q_soft) {   // soft rectangular light seen in direction space
    vec3 q_cn = normalize(q_c);
    vec3 q_u = normalize(cross(abs(q_cn.y) < 0.95 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0), q_cn));
    vec3 q_v = cross(q_cn, q_u);
    float q_f = dot(q_d, q_cn);
    if (q_f <= 0.05) return 0.0;
    vec2 q_p = vec2(dot(q_d, q_u), dot(q_d, q_v)) / q_f;
    vec2 q_e = abs(q_p) - q_sz;
    float q_o = length(max(q_e, 0.0)) + min(max(q_e.x, q_e.y), 0.0);
    return (1.0 - smoothstep(-q_soft, q_soft, q_o)) * smoothstep(0.05, 0.25, q_f);
}
// procedural environments; q_r = roughness 0..1 widens every light (prefiltered look), q_sun = direction to the key
vec3 vm_envproc(vec3 q_d, float q_r, int q_type, vec3 q_sun) {
    float q_up = -q_d.y;
    float q_s = 0.02 + q_r * 0.7;
    float q_k = mix(1.0, 0.3, q_r);
    if (q_type == 1) {          // outdoor sky with sun
        vec3 q_sky = mix(vec3(0.62, 0.7, 0.8), vec3(0.14, 0.32, 0.78), smoothstep(0.0, 0.6, q_up));
        vec3 q_gr = mix(vec3(0.1, 0.09, 0.08), vec3(0.32, 0.29, 0.25), smoothstep(-0.6, 0.0, q_up));
        vec3 q_c = mix(q_gr, q_sky, smoothstep(-0.02 - q_r * 0.3, 0.02 + q_r * 0.3, q_up));
        float q_sd = max(dot(q_d, q_sun), 0.0);
        q_c += vec3(1.0, 0.9, 0.75) * (pow(q_sd, mix(3000.0, 8.0, q_r)) * mix(80.0, 1.5, q_r) + pow(q_sd, 5.0) * 0.35);
        return q_c;
    }
    if (q_type == 2) {          // chrome horizon: graded sky, dark ground, hot horizon band
        vec3 q_sky = mix(vec3(0.95, 1.0, 1.08), vec3(0.12, 0.22, 0.5), pow(smoothstep(0.0, 0.9, q_up), 0.6));
        vec3 q_gr = mix(vec3(0.16, 0.13, 0.1), vec3(0.015, 0.012, 0.01), smoothstep(0.0, 0.5, -q_up));
        float q_w = 0.015 + q_r * 0.4;
        vec3 q_c = mix(q_gr, q_sky, smoothstep(-q_w, q_w, q_up));
        q_c += vec3(1.6, 1.5, 1.35) * exp(-abs(q_up + 0.01) / q_w) * q_k;
        q_c += vec3(4.0) * q_k * vm_box(q_d, vec3(0.0, -1.0, -0.3), vec2(0.5, 0.5), q_s);
        return q_c;
    }
    if (q_type == 3) {          // neon strips in a dark room
        vec3 q_c = vec3(0.006, 0.006, 0.01) + vec3(0.02, 0.01, 0.04) * smoothstep(-0.5, 0.5, q_up);
        q_c += vec3(4.0, 0.25, 2.4) * q_k * vm_box(q_d, vec3(-1.0, 0.0, -0.35), vec2(0.035, 1.2), q_s);
        q_c += vec3(0.2, 2.2, 4.0) * q_k * vm_box(q_d, vec3(1.0, 0.0, -0.35), vec2(0.035, 1.2), q_s);
        q_c += vec3(2.5) * q_k * vm_box(q_d, vec3(0.0, -1.0, -0.6), vec2(1.2, 0.025), q_s);
        q_c += vec3(1.6, 0.5, 3.0) * q_k * vm_box(q_d, vec3(0.0, -0.2, 1.0), vec2(1.0, 0.02), q_s);
        return q_c;
    }
    if (q_type == 4) {          // warm interior: amber walls, cool window, ceiling lamps
        vec3 q_c = mix(vec3(0.05, 0.03, 0.02), vec3(0.32, 0.2, 0.11), smoothstep(-0.6, 0.6, q_up));
        q_c += vec3(1.6, 2.0, 2.6) * q_k * vm_box(q_d, vec3(-1.0, -0.15, 0.3), vec2(0.45, 0.6), q_s);
        q_c += vec3(4.0, 2.6, 1.3) * q_k * vm_box(q_d, vec3(0.35, -1.0, -0.2), vec2(0.08, 0.08), q_s);
        q_c += vec3(4.0, 2.6, 1.3) * q_k * vm_box(q_d, vec3(-0.35, -1.0, 0.25), vec2(0.08, 0.08), q_s);
        q_c += vec3(1.4, 1.0, 0.7) * q_k * vm_box(q_d, vec3(0.6, -0.1, -1.0), vec2(0.5, 0.35), q_s);
        return q_c;
    }
    // studio: graded cyclorama, a large key softbox behind the camera on the left (flat faces turned toward the
    // camera pick it up with soft falloff), a dim card on the right, overhead softbox, two rim strips and a thin
    // horizontal strip that draws the classic chrome line
    vec3 q_c = mix(vec3(0.025, 0.025, 0.028), vec3(0.12, 0.12, 0.13), smoothstep(-0.3, 0.7, q_up));
    q_c += vec3(1.0, 0.98, 0.95) * 1.5 * q_k * vm_box(q_d, vec3(-0.6, -0.45, -0.65), vec2(0.16, 0.12), q_s + 0.22);
    q_c += vec3(1.0, 0.98, 0.95) * 0.35 * q_k * vm_box(q_d, vec3(-0.6, -0.45, -0.65), vec2(0.6, 0.45), q_s + 0.3);
    q_c += vec3(0.9, 0.95, 1.0) * 0.5 * q_k * vm_box(q_d, vec3(0.65, -0.1, -0.75), vec2(0.35, 0.5), q_s + 0.2);
    q_c += vec3(1.0, 0.97, 0.92) * 5.0 * q_k * vm_box(q_d, vec3(0.0, -1.0, -0.2), vec2(0.9, 0.55), q_s);
    q_c += vec3(0.85, 0.9, 1.0) * 4.0 * q_k * vm_box(q_d, vec3(-1.0, -0.15, 0.1), vec2(0.1, 0.9), q_s);
    q_c += vec3(1.0, 0.92, 0.85) * 3.0 * q_k * vm_box(q_d, vec3(1.0, -0.25, -0.3), vec2(0.1, 0.9), q_s);
    q_c += vec3(1.0) * 2.5 * q_k * vm_box(q_d, vec3(0.0, -0.08, -1.0), vec2(1.4, 0.02), q_s);
    return q_c;
}
vec2 vm_latlong(vec3 q_d) {
    float q_u = atan(q_d.x, q_d.z) / 6.2831853 + 0.5;
    float q_v = acos(clamp(q_d.y, -1.0, 1.0)) / 3.14159265;
    return vec2(fract(q_u), 1.0 - q_v);
}
// GGX helpers
float vm_D(float q_nh, float q_a) { float q_a2 = q_a * q_a; float q_d = q_nh * q_nh * (q_a2 - 1.0) + 1.0; return q_a2 / (3.14159265 * q_d * q_d + 1e-7); }
float vm_V(float q_nv, float q_nl, float q_a) {
    float q_k = q_a * 0.5;
    return 0.25 / ((q_nv * (1.0 - q_k) + q_k) * (q_nl * (1.0 - q_k) + q_k) + 1e-5);
}
vec3 vm_F(float q_c, vec3 q_f0) { return q_f0 + (1.0 - q_f0) * pow(1.0 - clamp(q_c, 0.0, 1.0), 5.0); }
// analytic environment BRDF fit (scale, bias) for a roughness and view angle (Karis 2014)
vec2 vm_envbrdf(float q_r, float q_nv) {
    vec4 q_t = q_r * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    float q_a = min(q_t.x * q_t.x, exp2(-9.28 * q_nv)) * q_t.x + q_t.y;
    return vec2(-1.04, 1.04) * q_a + q_t.zw;
}
// thin-film colour shift (approximate interference of a thin coating)
vec3 vm_film(float q_c, float q_k) {
    float q_ph = (1.0 - q_c) * 6.0 + 1.0;
    vec3 q_s = 0.5 + 0.5 * cos(6.2831853 * (q_ph * vec3(1.0, 0.85, 0.7) + vec3(0.0, 0.33, 0.67)));
    return mix(vec3(1.0), q_s * 1.4, q_k);
}
"""

# environment lookup and shading; the host defines vec3 vm_sundir() (direction to the key light) and
# vec3 vm_bg(vec2 offset_px, float roughness) before it, and has the params envType, envBright, envRot, envTilt,
# envLayer, keyColor, keyInt, fillInt, fillColor, roughAdj, refrStrength and the passes vme / vmi
SHADE = r"""
vec3 vm_edir(vec3 q_d) {   // environment orientation: tilt about x, then turn about y
    float q_c = cos(envTilt); float q_s = sin(envTilt);
    q_d = vec3(q_d.x, q_c * q_d.y - q_s * q_d.z, q_s * q_d.y + q_c * q_d.z);
    q_c = cos(envRot); q_s = sin(envRot);
    return vec3(q_c * q_d.x - q_s * q_d.z, q_d.y, q_s * q_d.x + q_c * q_d.z);
}
vec3 vm_env(vec3 q_d, float q_r) {
    vec3 q_e = vm_edir(q_d);
    vec3 q_c;
    if (vm_img()) {
        vec2 q_u = vm_latlong(q_e);
        vec3 q_sh = vm_pano(q_u);
        vec3 q_bl = texture(vme, aurea_uv_from_layer(q_u)).rgb;
        vec3 q_ir = texture(vmi, aurea_uv_from_layer(q_u)).rgb;
        q_c = q_r < 0.35 ? mix(q_sh, q_bl, smoothstep(0.0, 0.35, q_r)) : mix(q_bl, q_ir, smoothstep(0.35, 1.0, q_r));
        q_c *= 1.5;
    } else q_c = vm_envproc(q_e, q_r, int(envType + 0.5), vm_edir(vm_sundir()));
    return q_c * envBright * 0.01;
}
vec3 vm_irr(vec3 q_n) {
    if (vm_img()) return texture(vmi, aurea_uv_from_layer(vm_latlong(vm_edir(q_n)))).rgb * 1.5 * envBright * 0.01;
    return vm_env(q_n, 1.0);
}
// m material, q_N shading normal, q_V direction to the eye, q_sh key-light visibility, q_ao ambient occlusion,
// q_rr reflected scene colour (rgb) and its coverage (a), from a reflection ray traced by the host
vec3 vm_shade(VMat m, vec3 q_N, vec3 q_V, float q_sh, float q_ao, vec4 q_rr) {
    float q_rg = clamp(m.rgh * roughAdj * 0.01, 0.02, 1.0);
    float q_a = q_rg * q_rg;
    float q_nv = max(dot(q_N, q_V), 1e-4);
    vec3 q_f0 = mix(vec3(0.04), m.alb, m.met);
    vec3 q_F = vm_F(q_nv, q_f0);
    vec3 q_film = m.ir > 0.0 ? vm_film(q_nv, m.ir) : vec3(1.0);
    vec3 q_kd = (1.0 - q_F) * (1.0 - m.met) * (1.0 - m.tr);
    vec3 q_col = vec3(0.0);
    vec3 q_Ls[2]; q_Ls[0] = vm_sundir();
    q_Ls[1] = normalize(vec3(-q_Ls[0].x, -0.25, -q_Ls[0].z) + vec3(0.0, 0.0, -0.3));
    vec3 q_Lc[2]; q_Lc[0] = keyColor.rgb * keyInt * 0.01 * q_sh * 2.2; q_Lc[1] = fillColor.rgb * fillInt * 0.01 * 2.2;
    for (int q_i = 0; q_i < 2; ++q_i) {
        vec3 q_L = q_Ls[q_i];
        float q_nl0 = dot(q_N, q_L);
        float q_nl = m.toon > 0.5 ? smoothstep(0.0, 0.04, q_nl0) * 0.8 + 0.2 * step(-0.3, q_nl0) : max(q_nl0, 0.0);
        if (q_nl <= 0.0) continue;
        vec3 q_H = normalize(q_L + q_V);
        float q_nh = max(dot(q_N, q_H), 0.0);
        float q_hv = max(dot(q_H, q_V), 0.0);
        vec3 q_spec = vm_D(q_nh, q_a) * vm_V(q_nv, max(q_nl0, 1e-3), q_a) * vm_F(q_hv, q_f0) * q_film;
        if (m.toon > 0.5) q_spec = vec3(smoothstep(0.93, 0.95, q_nh)) * 0.8;
        vec3 q_dif = q_kd * m.alb;
        q_col += (q_dif + q_spec * 3.14159265 * 0.25) * q_Lc[q_i] * q_nl;
        if (m.cc > 0.0) {
            float q_cf = 0.04 + 0.96 * pow(1.0 - q_hv, 5.0);
            q_col += vec3(vm_D(q_nh, 0.003) * vm_V(q_nv, max(q_nl0, 1e-3), 0.05) * q_cf) * q_Lc[q_i] * q_nl * m.cc * 0.8;
        }
    }
    // image-based light: irradiance and prefiltered reflection with the analytic environment BRDF
    vec3 q_R = reflect(-q_V, q_N);
    vec3 q_irr = vm_irr(q_N);
    vec3 q_rad = vm_env(q_R, q_rg);
    q_rad = mix(q_rad, q_rr.rgb, q_rr.a * (1.0 - smoothstep(0.15, 0.6, q_rg)));
    vec2 q_ab = vm_envbrdf(q_rg, q_nv);
    vec3 q_spe = q_rad * (q_f0 * q_ab.x + q_ab.y) * q_film;
    if (m.met > 0.5) q_spe *= 1.0 + q_f0 * (1.0 / max(q_ab.x + q_ab.y, 0.05) - 1.0) * 0.5;   // multiple-scattering energy
    if (m.toon > 0.5) { q_spe *= 0.2; q_irr = floor(q_irr * 3.0 + 0.5) / 3.0; }
    q_col += (q_kd * m.alb * q_irr + q_spe) * q_ao;
    if (m.cc > 0.0) {
        float q_cf = 0.04 + 0.96 * pow(1.0 - q_nv, 5.0);
        vec3 q_cr = mix(vm_env(q_R, 0.03), q_rr.rgb, q_rr.a);
        q_col = q_col * (1.0 - q_cf * m.cc) + q_cr * q_cf * m.cc * q_ao;
    }
    if (m.tr > 0.0) {   // transmission: the background seen through the surface, tinted and Fresnel-weighted
        vec3 q_T = refract(-q_V, q_N, 1.0 / max(m.ior, 1.0001));
        vec2 q_o = (q_T.xy - (-q_V).xy) * refrStrength;
        vec3 q_tc = vm_bg(q_o, q_rg) * m.alb * (1.0 - q_F);
        q_col = q_col * (1.0 - m.tr) + (q_tc + q_spe * q_ao) * m.tr;
    }
    float q_rim = mix(1.0, 0.25 + 1.5 * pow(1.0 - q_nv, 2.0), m.rim);
    q_col += m.em * q_rim;
    return q_col;
}
"""

PANO = r"""
bool vm_img() { return envType > 4.5; }
vec3 vm_pano(vec2 q_u) {
    return (envType > 5.5 && envLayer_connected ? texture(envLayer, q_u) : texture(aurea_source, aurea_uv_from_layer(q_u))).rgb;
}
vec3 vm_fromll(vec2 q_u) {
    float q_th = (1.0 - q_u.y) * 3.14159265; float q_ph = (q_u.x - 0.5) * 6.2831853;
    return vec3(sin(q_th) * sin(q_ph), cos(q_th), sin(q_th) * cos(q_ph));
}
"""

ENV_TYPES = ["Studio Softboxes", "Outdoor Sky", "Chrome Horizon", "Neon Strips", "Warm Interior",
             "Source Layer (panorama)", "Environment Layer (panorama)"]


def env_passes(g, libs_prelude=""):
    """Prefiltered copies of an image environment: vme (blurred, glossy) and vmi (cosine-weighted irradiance)."""
    g.add(libs_prelude + PANO + r"""
vec4 aurea_main(vec2 uv) {
    if (!vm_img()) return vec4(0.0);
    vec2 q_u = aurea_layer_uv(uv);
    vec3 q_a = vec3(0.0); float q_w = 0.0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        vec2 q_o = vec2(float(q_i) * 0.014, float(q_j) * 0.026);
        float q_k = exp(-float(q_i * q_i + q_j * q_j) / 8.0);
        q_a += vm_pano(vec2(fract(q_u.x + q_o.x), clamp(q_u.y + q_o.y, 0.0, 1.0))) * q_k; q_w += q_k;
    }
    return vec4(q_a / q_w, 1.0);
}""", "vme", 0.125)
    g.add(libs_prelude + PANO + r"""
vec4 aurea_main(vec2 uv) {
    if (!vm_img()) return vec4(0.0);
    vec3 q_n = vm_fromll(aurea_layer_uv(uv));
    vec3 q_a = vec3(0.0); float q_w = 0.0;
    for (int q_j = 0; q_j < 8; ++q_j) for (int q_i = 0; q_i < 16; ++q_i) {
        vec2 q_s = vec2((float(q_i) + 0.5) / 16.0, (float(q_j) + 0.5) / 8.0);
        float q_c = max(dot(q_n, vm_fromll(q_s)), 0.0) * sin((1.0 - q_s.y) * 3.14159265);
        q_a += texture(vme, aurea_uv_from_layer(q_s)).rgb * q_c; q_w += q_c;
    }
    return vec4(q_a / max(q_w, 1e-4), 1.0);
}""", "vmi", 0.125, ["vme"])
    return ["vme", "vmi"]


def env_params(default=0):
    from lib import F, A, E, LI
    return [E("envType", "Environment", ENV_TYPES, default), F("envBright", "Environment Intensity", 100, 0, 1000),
            A("envRot", "Environment Rotation", 0, -360, 360), A("envTilt", "Environment Tilt", 0, -90, 90),
            LI("envLayer", "Environment Layer")]


def light_params(az=-40, el=45, key=100, fill=25):
    from lib import F, A, C
    return [A("keyAz", "Key Light Direction", az, -360, 360), A("keyEl", "Key Light Height", el, -90, 90),
            C("keyColor", "Key Light Colour", "#FFF4E6"), F("keyInt", "Key Light Intensity", key, 0, 1000),
            C("fillColor", "Fill Light Colour", "#C8D8FF"), F("fillInt", "Fill Light Intensity", fill, 0, 1000)]


# direction to the key light from its two angles (0 = from the camera side, positive = to the right)
KEYDIR = r"""
vec3 vm_keydir() { return normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl))); }
"""
