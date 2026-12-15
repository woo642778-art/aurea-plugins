"""PRO: shared look-development helpers (v4 quality pass).

Independent implementations of techniques that high-end real-time shaders commonly use (no third-party code):

  pr_env / pr_envr      procedural studio HDR environment (sky dome, ground, two softboxes, rim strip) with a
                        roughness-widened version for glossy reflections
  pr_studio             key + sky fill + rim + environment specular with Schlick Fresnel, for spheres, blobs, glass
  pr_thinfilm           soap-film interference colour (two-beam, n = 1.33, thickness in nm)
  pr_glow               glow falloff that is bright in the core and long in the tail (inverse square + exponential)
  pr_snoise / pr_dwarp  3D simplex noise and domain-warped fractal noise (organic fire, smoke, burn edges)
  pr_curl               divergence-free 2D flow from the noise (smoke and liquid drift)
  pr_bb                 blackbody colour for 1000..10000 K (embers, sparks, hot cores)
  pr_shoulder           hue-preserving highlight shoulder for light that is added onto an image

Layer frame used by the shading helpers: x right, y down, z towards the viewer.
"""
import lib

GLSL_PRO = r"""
// ---- PRO: look-development helpers ----
float pr_sat(float q_x) { return clamp(q_x, 0.0, 1.0); }
// softbox: a rounded rectangle of light seen in direction q_d, centred on q_c (unit), half size q_hs (radians),
// edge softness q_sf (radians)
float pr_box(vec3 q_d, vec3 q_c, vec3 q_upv, vec2 q_hs, float q_sf) {
    float q_ct = dot(q_d, q_c);
    if (q_ct <= 0.0) return 0.0;
    vec3 q_x = normalize(cross(q_upv, q_c)); vec3 q_y = cross(q_c, q_x);
    vec2 q_a = vec2(atan(dot(q_d, q_x), q_ct), atan(dot(q_d, q_y), q_ct));
    vec2 q_q = abs(q_a) - q_hs + q_sf;
    float q_sd = length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) - q_sf;
    return 1.0 - smoothstep(-q_sf, q_sf, q_sd);
}
// Studio environment in the layer frame; q_rough widens the light sources (0 sharp .. 1 very soft).
vec3 pr_envr(vec3 q_d, float q_rough) {
    q_d = normalize(q_d);
    float q_up = -q_d.y;
    float q_sf = 0.02 + q_rough * 0.45;
    vec3 q_sky = mix(vec3(0.78, 0.83, 0.9), vec3(0.18, 0.26, 0.42), pr_sat(q_up * 1.4));
    vec3 q_gnd = mix(vec3(0.13, 0.115, 0.1), vec3(0.02, 0.02, 0.022), pr_sat(-q_up * 3.0));
    float q_hz = smoothstep(-0.015 - q_rough * 0.3, 0.015 + q_rough * 0.3, q_up);
    vec3 q_c = mix(q_gnd, q_sky, q_hz);
    float q_amp = 1.0 / (1.0 + q_rough * 5.0);
    q_c += vec3(1.0, 0.97, 0.92) * 7.0 * q_amp * pr_box(q_d, normalize(vec3(-0.55, -0.62, 0.56)), vec3(0.0, -1.0, 0.0), vec2(0.30, 0.20), q_sf);
    q_c += vec3(0.85, 0.92, 1.0) * 2.6 * q_amp * pr_box(q_d, normalize(vec3(0.78, -0.18, 0.6)), vec3(0.0, -1.0, 0.0), vec2(0.09, 0.42), q_sf);
    q_c += vec3(1.0) * 3.5 * q_amp * pr_box(q_d, normalize(vec3(0.1, -0.85, -0.52)), vec3(0.0, 0.0, 1.0), vec2(0.6, 0.05), q_sf);
    return q_c;
}
vec3 pr_env(vec3 q_d) { return pr_envr(q_d, 0.0); }
float pr_fres(float q_c, float q_f0) { return q_f0 + (1.0 - q_f0) * pow(1.0 - pr_sat(q_c), 5.0); }
vec3 pr_fres3(float q_c, vec3 q_f0) { return q_f0 + (1.0 - q_f0) * pow(1.0 - pr_sat(q_c), 5.0); }
// Surface lighting in the studio: base colour (linear), normal, roughness 0..1, metal 0..1, specular scale.
vec3 pr_studio(vec3 q_base, vec3 q_n, float q_rough, float q_metal, float q_spec) {
    vec3 q_v = vec3(0.0, 0.0, 1.0);
    float q_nv = max(dot(q_n, q_v), 1e-3);
    vec3 q_r = reflect(-q_v, q_n);
    vec3 q_key = normalize(vec3(-0.55, -0.62, 0.56));
    float q_nl = max(dot(q_n, q_key), 0.0);
    float q_wrap = pr_sat((dot(q_n, q_key) + 0.3) / 1.3);
    float q_sky = 0.5 + 0.5 * -q_n.y;
    float q_rim = pow(1.0 - q_nv, 3.0) * pr_sat(0.4 - q_n.y);
    vec3 q_dif = q_base * (q_wrap * 0.9 + q_sky * 0.22 + q_rim * 0.25);
    vec3 q_f0 = mix(vec3(0.04), q_base, q_metal);
    vec3 q_F = pr_fres3(q_nv, q_f0);
    vec3 q_env = pr_envr(q_r, q_rough);
    float q_hor = pr_sat(1.0 + dot(q_r, q_n));
    return q_dif * (1.0 - q_metal) + q_env * q_F * q_spec * q_hor * q_hor;
}
// Soap film: reflectance colour for incidence cosine q_c and film thickness q_nm (nanometres).
vec3 pr_thinfilm(float q_c, float q_nm) {
    float q_ct = sqrt(max(1.0 - (1.0 - q_c * q_c) / 1.7689, 0.0));
    float q_opd = 2.0 * 1.33 * q_nm * q_ct;
    vec3 q_ph = 6.2831853 * q_opd / vec3(650.0, 540.0, 450.0);
    return 0.5 - 0.5 * cos(q_ph);
}
float pr_glow(float q_d, float q_r) {
    float q_x = q_d / max(q_r, 1e-4);
    return 1.0 / (1.0 + q_x * q_x * 4.0) * 0.7 + exp(-q_x * 1.2) * 0.3;
}
// 3D simplex noise, range about -1..1 (independent implementation of the skewed-simplex lattice).
vec4 pr_perm(vec4 q_x) { return mod(((q_x * 34.0) + 10.0) * q_x, 289.0); }
float pr_snoise(vec3 q_v) {
    const vec2 q_C = vec2(1.0 / 6.0, 1.0 / 3.0);
    vec3 q_i = floor(q_v + dot(q_v, q_C.yyy));
    vec3 q_x0 = q_v - q_i + dot(q_i, q_C.xxx);
    vec3 q_g = step(q_x0.yzx, q_x0.xyz); vec3 q_l = 1.0 - q_g;
    vec3 q_i1 = min(q_g.xyz, q_l.zxy); vec3 q_i2 = max(q_g.xyz, q_l.zxy);
    vec3 q_x1 = q_x0 - q_i1 + q_C.xxx; vec3 q_x2 = q_x0 - q_i2 + q_C.yyy; vec3 q_x3 = q_x0 - 0.5;
    q_i = mod(q_i, 289.0);
    vec4 q_p = pr_perm(pr_perm(pr_perm(q_i.z + vec4(0.0, q_i1.z, q_i2.z, 1.0)) + q_i.y + vec4(0.0, q_i1.y, q_i2.y, 1.0))
                       + q_i.x + vec4(0.0, q_i1.x, q_i2.x, 1.0));
    vec4 q_j = q_p - 49.0 * floor(q_p / 49.0);
    vec4 q_xx = floor(q_j / 7.0) / 7.0 * 2.0 - 1.0 + 1.0 / 7.0;
    vec4 q_yy = mod(q_j, 7.0) / 7.0 * 2.0 - 1.0 + 1.0 / 7.0;
    vec4 q_h = 1.0 - abs(q_xx) - abs(q_yy);
    vec4 q_b0 = vec4(q_xx.xy, q_yy.xy); vec4 q_b1 = vec4(q_xx.zw, q_yy.zw);
    vec4 q_s0 = floor(q_b0) * 2.0 + 1.0; vec4 q_s1 = floor(q_b1) * 2.0 + 1.0;
    vec4 q_sh = -step(q_h, vec4(0.0));
    vec4 q_a0 = q_b0.xzyw + q_s0.xzyw * q_sh.xxyy; vec4 q_a1 = q_b1.xzyw + q_s1.xzyw * q_sh.zzww;
    vec3 q_p0 = vec3(q_a0.xy, q_h.x); vec3 q_p1 = vec3(q_a0.zw, q_h.y);
    vec3 q_p2 = vec3(q_a1.xy, q_h.z); vec3 q_p3 = vec3(q_a1.zw, q_h.w);
    vec4 q_nr = inversesqrt(vec4(dot(q_p0, q_p0), dot(q_p1, q_p1), dot(q_p2, q_p2), dot(q_p3, q_p3)));
    q_p0 *= q_nr.x; q_p1 *= q_nr.y; q_p2 *= q_nr.z; q_p3 *= q_nr.w;
    vec4 q_m = max(0.6 - vec4(dot(q_x0, q_x0), dot(q_x1, q_x1), dot(q_x2, q_x2), dot(q_x3, q_x3)), 0.0);
    q_m = q_m * q_m;
    return 42.0 * dot(q_m * q_m, vec4(dot(q_p0, q_x0), dot(q_p1, q_x1), dot(q_p2, q_x2), dot(q_p3, q_x3)));
}
float pr_sfbm(vec3 q_p, int q_oct) {
    float q_s = 0.0; float q_a = 0.5; float q_n = 0.0;
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_a * pr_snoise(q_p); q_n += q_a;
        q_p = vec3(mat2(0.8, -0.6, 0.6, 0.8) * q_p.xy, q_p.z * 1.1) * 2.02 + vec3(11.3, 7.1, 3.7);
        q_a *= 0.5;
    }
    return q_s / max(q_n, 1e-4);
}
// Domain-warped fractal noise: f(p + k * fbm2(p + fbm2(p))), the classic organic look.
float pr_dwarp(vec3 q_p, float q_k, int q_oct) {
    vec2 q_q = vec2(pr_sfbm(q_p, 4), pr_sfbm(q_p + vec3(5.2, 1.3, 0.0), 4));
    vec2 q_r = vec2(pr_sfbm(q_p + vec3(q_q * 4.0 * q_k, 0.0) + vec3(1.7, 9.2, 0.0), 4),
                    pr_sfbm(q_p + vec3(q_q * 4.0 * q_k, 0.0) + vec3(8.3, 2.8, 0.0), 4));
    return pr_sfbm(q_p + vec3(q_r * 4.0 * q_k, 0.0), q_oct);
}
vec2 pr_curl(vec3 q_p) {
    const float q_e = 0.01;
    float q_a = pr_snoise(q_p + vec3(0.0, q_e, 0.0)); float q_b = pr_snoise(q_p - vec3(0.0, q_e, 0.0));
    float q_c = pr_snoise(q_p + vec3(q_e, 0.0, 0.0)); float q_d = pr_snoise(q_p - vec3(q_e, 0.0, 0.0));
    return vec2(q_a - q_b, -(q_c - q_d)) / (2.0 * q_e);
}
// Blackbody colour (linear, luminance about 1) for a temperature in kelvin (fit of the Planck locus).
vec3 pr_bb(float q_k) {
    float q_t = clamp(q_k, 1000.0, 12000.0) / 100.0;
    vec3 q_c;
    q_c.r = q_t <= 66.0 ? 1.0 : clamp(1.2929 * pow(q_t - 60.0, -0.1332), 0.0, 1.0);
    q_c.g = q_t <= 66.0 ? clamp(0.3901 * log(q_t) - 0.6318, 0.0, 1.0) : clamp(1.1299 * pow(q_t - 60.0, -0.0755), 0.0, 1.0);
    q_c.b = q_t >= 66.0 ? 1.0 : (q_t <= 19.0 ? 0.0 : clamp(0.5432 * log(q_t - 10.0) - 1.1963, 0.0, 1.0));
    q_c = aurea_srgb_to_linear(q_c);
    return q_c / max(dot(q_c, vec3(0.2126, 0.7152, 0.0722)), 1e-3);
}
// Hue-preserving shoulder: values below q_k pass, the excess approaches q_k + q_room.
vec3 pr_shoulder(vec3 q_c, float q_k, float q_room) {
    float q_m = max(q_c.r, max(q_c.g, q_c.b));
    if (q_m <= q_k) return q_c;
    float q_n = q_k + q_room * (1.0 - exp(-(q_m - q_k) / max(q_room, 1e-4)));
    vec3 q_o = q_c * (q_n / q_m);
    // desaturate towards white as the light saturates (how film and sensors render hot cores)
    float q_w = pr_sat((q_m - q_k) / (q_room * 4.0));
    return mix(q_o, vec3(q_n), q_w * 0.6);
}
"""
lib.LIBS["pro"] = GLSL_PRO
