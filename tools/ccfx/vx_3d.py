"""VX 3D objects and materials (independent counterparts of Video Copilot Element 3D and the Pro Shaders material
packs; own geometry, renderer, material recipes and presets, no vendor models, shaders or textures).

VX 3D Objects (shader3d)
  A sphere-traced renderer that lives in the AUREA scene: rays come from the scene camera (aurea_ray), so the
  objects move with the comp camera like real 3D layers. Geometry: an extrusion of any layer's alpha (text, logos)
  with six bevel profiles, built from a two-sided jump-flooding distance field with sub-texel continuity, or one of
  13 analytic solids. Deformers (twist, bend, taper, noise). A replicator places up to 256 instances (line, plane
  grid, box grid, ring, sphere, spiral, random box, cylinder) with random position / rotation / scale / hue,
  orientation modes, orbit, wave, drift, explode and an animate-in engine (four styles, four orders). Each ray only
  marches the instances whose bounding spheres it crosses (sorted candidate list), so large counts stay usable.
  Materials: the 30-entry VX material library with separate face and bevel/edge materials, layer colour on the face,
  texture-layer projection (planar, triplanar, spherical, cylindrical) as colour, emission, bump or roughness.
  Lighting: key light (angles or a linked 3D light), fill light, image-based light from procedural studios or a
  panorama layer, soft ray-marched shadows, ambient occlusion, inter-object and floor reflections, refraction.
  Floor: shadow catcher, shadow + reflection catcher, or solid floor. Scene depth occlusion against AUREA's own 3D
  layers, distance fog, glow and eight output modes (beauty, objects only, environment background, add, matte,
  depth, normals, ambient occlusion).
  Limit: AUREA plugins cannot load model files (OBJ/C4D), so models are layer extrusions and analytic solids.

VX Material Surface
  The same material library and lighting applied to a 2D layer as a bevelled relief: the layer's alpha becomes a
  height field (inner / outer bevel, emboss, pillow emboss; six profiles; face bulge), normals come from the
  continuous distance field, and the surface is shaded with key / fill / environment light, plus drop shadow and
  contact occlusion. Gold, chrome, glass, carbon and the rest of the library on text without a 3D pass.
"""
from lib import F, I, A, C, B, E, LI, LY, vis, visall
from gx_common import GL, fx
from vx_common import VX
from vx_mat import MAT, SHADE, PANO, MAT_NAMES, KEYDIR, env_passes, env_params, light_params
from qlib import gauss_hv


def jfa2(g, p, mask_expr, active_expr="true", scale=1.0, prelude=""):
    """Two-sided jump flooding: every texel learns its nearest inside-edge texel (xy, +0.25 on x marks an inside
    texel) and its nearest outside-edge texel (zw). The consumer gets float vx_{p}_sd(vec2 ru): signed distance in
    layer px (negative inside), continuous across texels (min over the 2x2 neighbourhood's seeds, measured from the
    exact sample point), as the difference of the distances to the two edge sets."""
    g.add(prelude + f"""
float {p}_m(vec2 uv) {{ return {mask_expr}; }}
vec4 aurea_main(vec2 uv) {{
    if (!({active_expr})) return vec4(-1.0);
    vec2 q_tx = 1.0 / aurea.resolution.xy;
    bool q_in = {p}_m(uv) >= 0.5;
    bool q_e = (({p}_m(uv + vec2(q_tx.x, 0.0)) >= 0.5) != q_in) || (({p}_m(uv - vec2(q_tx.x, 0.0)) >= 0.5) != q_in)
            || (({p}_m(uv + vec2(0.0, q_tx.y)) >= 0.5) != q_in) || (({p}_m(uv - vec2(0.0, q_tx.y)) >= 0.5) != q_in);
    vec2 q_c = floor(gl_FragCoord.xy);
    vec2 q_si = (q_in && q_e) ? q_c : vec2(-1.0);
    vec2 q_so = (!q_in && q_e) ? q_c : vec2(-1.0);
    return vec4(q_si + vec2(q_in ? 0.25 : 0.0, 0.0), q_so);
}}
""", f"{p}0", scale)
    prev = f"{p}0"
    for k, st in enumerate([1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1, 1]):
        g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active_expr})) return vec4(-1.0);
    ivec2 q_c = ivec2(gl_FragCoord.xy); ivec2 q_sz = textureSize({prev}, 0);
    vec4 q_me = texelFetch({prev}, q_c, 0);
    float q_fl = fract(q_me.x) > 0.1 ? 0.25 : 0.0;
    vec2 q_cp = vec2(q_c);
    vec2 q_bi = floor(q_me.xy); vec2 q_bo = q_me.zw;
    float q_di = q_bi.x < -0.5 ? 1e12 : dot(q_cp - q_bi, q_cp - q_bi);
    float q_do = q_bo.x < -0.5 ? 1e12 : dot(q_cp - q_bo, q_cp - q_bo);
    for (int q_j = -1; q_j <= 1; ++q_j) {{
        for (int q_i = -1; q_i <= 1; ++q_i) {{
            if (q_i == 0 && q_j == 0) continue;
            ivec2 q_q = q_c + ivec2(q_i, q_j) * {st};
            if (any(lessThan(q_q, ivec2(0))) || any(greaterThanEqual(q_q, q_sz))) continue;
            vec4 q_n = texelFetch({prev}, q_q, 0);
            vec2 q_ni = floor(q_n.xy);
            if (q_ni.x > -0.5) {{ float q_d = dot(q_cp - q_ni, q_cp - q_ni); if (q_d < q_di) {{ q_di = q_d; q_bi = q_ni; }} }}
            if (q_n.z > -0.5) {{ float q_d = dot(q_cp - q_n.zw, q_cp - q_n.zw); if (q_d < q_do) {{ q_do = q_d; q_bo = q_n.zw; }} }}
        }}
    }}
    return vec4(q_bi + vec2(q_fl, 0.0), q_bo);
}}
""", f"{p}{k + 1}", scale, [prev])
        prev = f"{p}{k + 1}"
    glsl = f"""
float {p}_m(vec2 uv) {{ return {mask_expr}; }}
// exact-ish signed distance in layer px (negative inside): nearest edge texel of the other class, with the edge
// placed at sub-pixel precision from that texel's anti-aliased coverage
float vx_{p}_raw(vec2 q_ru) {{
    ivec2 q_sz = textureSize({prev}, 0);
    vec2 q_f = q_ru * vec2(q_sz) - 0.5;
    vec2 q_cl = clamp(q_f, vec2(0.0), vec2(q_sz - 1));
    float q_out = length(q_f - q_cl);
    ivec2 q_b = ivec2(floor(q_cl));
    float q_di = 1e12; float q_do = 1e12; vec2 q_sI = vec2(0.0); vec2 q_sO = vec2(0.0);
    for (int q_j = 0; q_j < 2; ++q_j) for (int q_i = 0; q_i < 2; ++q_i) {{
        vec4 q_t = texelFetch({prev}, min(q_b + ivec2(q_i, q_j), q_sz - 1), 0);
        vec2 q_si = floor(q_t.xy);
        if (q_si.x > -0.5) {{ float q_d = length(q_cl - q_si); if (q_d < q_di) {{ q_di = q_d; q_sI = q_si; }} }}
        if (q_t.z > -0.5) {{ float q_d = length(q_cl - q_t.zw); if (q_d < q_do) {{ q_do = q_d; q_sO = q_t.zw; }} }}
    }}
    float q_k = 1.0 / ({scale} * max(aurea.layer.z, 1e-4));
    if (q_di > 1e11) return 3e4;
    bool q_in = q_out < 0.5 && {p}_m((q_cl + 0.5) / vec2(q_sz)) >= 0.5;
    if (q_in) {{
        if (q_do > 1e11) {{ vec2 q_m = min(q_cl, vec2(q_sz - 1) - q_cl); return -(min(q_m.x, q_m.y) + 0.5) * q_k; }}
        float q_a = {p}_m((q_sO + 0.5) / vec2(q_sz));
        return -(q_do - (0.5 - q_a) / max(1.0 - q_a, 0.5)) * q_k;
    }}
    float q_a = {p}_m((q_sI + 0.5) / vec2(q_sz));
    return (q_di - (q_a - 0.5) / max(q_a, 0.5) + q_out) * q_k;
}}
"""
    # smoothed copy: 3x3 binomial of the exact field, sampled bilinearly by the consumer (C1-like, cheap)
    g.add(prelude + glsl + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active_expr})) return vec4(3e4);
    vec2 q_tx = 1.0 / vec2(textureSize({prev}, 0));
    float q_a = 0.0;
    for (int q_j = -1; q_j <= 1; ++q_j) for (int q_i = -1; q_i <= 1; ++q_i) {{
        float q_w = (q_i == 0 ? 2.0 : 1.0) * (q_j == 0 ? 2.0 : 1.0);
        q_a += vx_{p}_raw(uv + vec2(float(q_i), float(q_j)) * q_tx * 0.75) * q_w;
    }}
    return vec4(q_a / 16.0);
}}
""", f"{p}s", scale, [prev])
    glsl2 = f"""
// signed distance to the mask edge in layer px (negative inside), smooth; ~1e5 when the mask is empty
float vx_{p}_sd(vec2 q_ru) {{
    vec2 q_c = clamp(q_ru, vec2(0.0), vec2(1.0));
    float q_out = length((q_ru - q_c) * aurea.region.zw);
    return texture({p}s, q_c).r + q_out;
}}
"""
    return glsl2, [f"{p}s"]


SHAPES = ["Extruded Layer", "Sphere", "Rounded Box", "Torus", "Cylinder", "Cone", "Capsule", "Octahedron",
          "Pyramid", "Tube", "Gear", "Star Prism", "Coin / Plate", "Icosahedron"]
PROFILES = ["Flat", "Chamfer", "Round", "Cove", "Step", "Inset Face"]
REP = ["Single", "Line", "Plane Grid", "Box Grid", "Ring", "Sphere", "Spiral", "Random Box", "Cylinder"]
ORIENT = ["Keep", "Face Outward", "Face Centre", "Face Camera"]
BUILD_ORDER = ["Index", "Random", "From Centre", "Left to Right", "Top to Bottom"]
BUILD_STYLE = ["Scale Up", "Drop In", "Spin In", "Fly From Camera", "Rise Up"]
MAT2 = ["Bevel and Sides", "Off", "Alternate Instances", "Random Instances", "Gradient Across Instances"]
TEXMAP = ["Off", "Front Planar", "Box (Triplanar)", "Spherical", "Cylindrical"]
TEXROLE = ["Diffuse Colour", "Emission", "Bump", "Roughness"]
FLOOR = ["Off", "Shadow Catcher", "Shadow + Reflection Catcher", "Solid Floor"]
OUT3 = ["Over Layer", "Objects Only", "Environment Background", "Add Over Layer", "Alpha Matte", "Depth Pass",
        "Normals Pass", "Ambient Occlusion Pass"]
QUAL = ["Draft", "Normal", "High"]

# ---------------------------------------------------------------------------------------------------------------------
# scene description shared by the march, shadow and reflection rays
V3 = r"""
#define V3_MAXC 6
vec3 v3_cp[V3_MAXC]; mat3 v3_ct[V3_MAXC]; mat3 v3_cr[V3_MAXC]; float v3_cs[V3_MAXC]; vec4 v3_ci[V3_MAXC];
int v3_nc = 0;
int v3_N = 1; int v3_type = 1; int v3_rep = 0;
float v3_tm = 0.0; float v3_h = 100.0; float v3_R0 = 100.0; float v3_pad = 0.0; float v3_stepK = 0.9;
vec3 v3_gc = vec3(0.0); mat3 v3_gr = mat3(1.0); vec3 v3_st = vec3(1.0); float v3_stmin = 1.0;
vec3 v3_L = vec3(0.0, -1.0, 0.0); bool v3_ptl = false; vec3 v3_lp = vec3(0.0);
vec3 vm_sundir() { return v3_L; }
vec3 vm_bg(vec2 q_o, float q_r);
vec2 v3_suv = vec2(0.5);
float v3_px = 0.001;
float v3_bgA = 1.0;

mat3 v3_rot(vec3 q_a) {
    float q_cx = cos(q_a.x); float q_sx = sin(q_a.x); float q_cy = cos(q_a.y); float q_sy = sin(q_a.y);
    float q_cz = cos(q_a.z); float q_sz = sin(q_a.z);
    mat3 q_x = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_y = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_z = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_z * q_y * q_x;
}
// basis whose local -z (the front) looks along q_f, local +y as close to world down as possible
mat3 v3_face(vec3 q_f) {
    vec3 q_z = -normalize(q_f);
    vec3 q_y0 = abs(q_z.y) > 0.98 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
    vec3 q_x = normalize(cross(q_y0, q_z));
    return mat3(q_x, cross(q_z, q_x), q_z);
}
vec3 v3_hrot(vec3 q_c, float q_cyc) {
    float q_a = q_cyc * 6.2831853; vec3 q_k = vec3(0.57735); float q_co = cos(q_a); float q_si = sin(q_a);
    return max(q_c * q_co + cross(q_k, q_c) * q_si + q_k * dot(q_k, q_c) * (1.0 - q_co), 0.0);
}
int v3_count() {
    int q_c = max(int(gridCols + 0.5), 1); int q_r = max(int(gridRows + 0.5), 1); int q_l = max(int(gridLayers + 0.5), 1);
    if (v3_rep == 0) return 1;
    if (v3_rep == 2 || v3_rep == 8) return clamp(q_c * q_r, 1, 256);
    if (v3_rep == 3) return clamp(q_c * q_r * q_l, 1, 256);
    return clamp(int(repCount + 0.5), 1, 256);
}
float v3_u(int q_i, int q_n) { return q_n > 1 ? float(q_i) / float(q_n - 1) : 0.5; }
vec3 v3_lpos(int q_i, vec3 q_h) {
    int q_c = max(int(gridCols + 0.5), 1); int q_r = max(int(gridRows + 0.5), 1); int q_l = max(int(gridLayers + 0.5), 1);
    float q_u = v3_u(q_i, v3_N);
    if (v3_rep == 1) return vec3((q_u - 0.5) * repSize, 0.0, 0.0);
    if (v3_rep == 2) return vec3((v3_u(q_i % q_c, q_c) - 0.5) * repSize, (v3_u(q_i / q_c, q_r) - 0.5) * repSize2, 0.0);
    if (v3_rep == 3) return vec3((v3_u(q_i % q_c, q_c) - 0.5) * repSize, (v3_u((q_i / q_c) % q_r, q_r) - 0.5) * repSize2,
                                 (v3_u(q_i / (q_c * q_r), q_l) - 0.5) * repSize);
    if (v3_rep == 4) { float q_a = 6.2831853 * float(q_i) / float(v3_N); return vec3(cos(q_a), 0.0, sin(q_a)) * repSize * 0.5; }
    if (v3_rep == 5) {
        float q_y = 1.0 - 2.0 * (float(q_i) + 0.5) / float(v3_N); float q_rr = sqrt(max(1.0 - q_y * q_y, 0.0));
        float q_a = float(q_i) * 2.39996323;
        return vec3(cos(q_a) * q_rr, q_y, sin(q_a) * q_rr) * repSize * 0.5;
    }
    if (v3_rep == 6) { float q_a = 6.2831853 * repTurns * q_u; return vec3(cos(q_a) * repSize * 0.5, (0.5 - q_u) * repSize2, sin(q_a) * repSize * 0.5); }
    if (v3_rep == 7) return (q_h - 0.5) * vec3(repSize, repSize2, repSize);
    if (v3_rep == 8) {
        float q_a = 6.2831853 * float(q_i % q_c) / float(q_c);
        return vec3(cos(q_a) * repSize * 0.5, (v3_u(q_i / q_c, q_r) - 0.5) * repSize2, sin(q_a) * repSize * 0.5);
    }
    return vec3(0.0);
}
// instance i: position in the group frame, uniform scale, animate-in progress; false when not visible
bool v3_base(int q_i, out vec3 q_p, out vec3 q_l0, out float q_s, out vec4 q_inf) {
    vec3 q_h1 = q_hash3(vec3(float(q_i) * 1.37 + 0.5, randSeed + 0.5, 7.5));
    vec3 q_h2 = q_hash3(vec3(float(q_i) * 1.37 + 0.5, randSeed + 0.5, 19.5));
    q_p = v3_lpos(q_i, q_h1);
    q_l0 = q_p;
    q_p += (q_h2 - 0.5) * 2.0 * randPos;
    // build order and progress
    int q_o = int(buildOrder + 0.5);
    float q_ord = v3_u(q_i, v3_N);
    float q_ext = max(max(repSize, repSize2), 1.0);
    if (q_o == 1) q_ord = q_h2.z;
    else if (q_o == 2) q_ord = clamp(length(q_l0) / (q_ext * 0.87), 0.0, 1.0);
    else if (q_o == 3) q_ord = clamp(q_l0.x / q_ext + 0.5, 0.0, 1.0);
    else if (q_o == 4) q_ord = clamp(q_l0.y / q_ext + 0.5, 0.0, 1.0);
    float q_w = max(1.0 - buildSpread * 0.01, 0.02);
    float q_b = clamp((buildIn * 0.01 - q_ord * (1.0 - q_w)) / q_w, 0.0, 1.0);
    float q_e = q_b * q_b * (3.0 - 2.0 * q_b);
    if (q_e <= 0.0005) return false;
    // motion: wave, drift, explode
    float q_t = v3_tm;
    q_p.y += waveAmp * sin(waveFreq * 0.01 * (q_l0.x + q_l0.z) - q_t * waveSpeed);
    q_p += driftAmp * vec3(sin(q_t * driftSpeed * (0.7 + q_h1.x) + q_h1.y * 6.28), sin(q_t * driftSpeed * (0.6 + q_h1.z) + q_h2.x * 6.28),
                           sin(q_t * driftSpeed * (0.8 + q_h2.y) + q_h1.z * 6.28));
    vec3 q_dir = length(q_l0) > 1e-3 ? normalize(q_l0) : normalize(q_h1 - 0.5 + 1e-4);
    q_p += q_dir * explode * (0.6 + 0.8 * q_h2.x);
    int q_st = int(buildStyle + 0.5);
    q_s = max(instScale * 0.01 * (1.0 + (q_h1.z - 0.5) * 2.0 * randScale * 0.01), 0.0);
    if (q_st == 0 || q_st == 2) q_s *= q_e;
    if (q_st == 1) q_p.y -= (1.0 - q_e) * 900.0;
    if (q_st == 3) { q_p.z -= (1.0 - q_e) * 2400.0; }
    if (q_st == 4) { q_p.y += (1.0 - q_e) * 600.0; q_s *= mix(0.3, 1.0, q_e); }
    q_inf = vec4(float(q_i), q_h2.y, q_e, q_h2.z);
    return q_s > 0.002;
}
void v3_full(int q_i, vec3 q_p, vec3 q_l0, float q_s, vec4 q_inf, int q_c) {
    vec3 q_h3 = q_hash3(vec3(float(q_i) * 1.37 + 0.5, randSeed + 0.5, 31.5));
    vec3 q_w = v3_gc + v3_gr * q_p;
    vec3 q_a = vec3(rotX, rotY, rotZ) + radians(vec3(spinX, spinY, spinZ)) * v3_tm + (q_h3 - 0.5) * 2.0 * randRot;
    q_a += (q_h3.zxy - 0.5) * 2.0 * explodeSpin * clamp(explode / 300.0, 0.0, 1.0);
    if (int(buildStyle + 0.5) == 2) q_a.y += (1.0 - q_inf.z) * 6.2831853;
    mat3 q_r = v3_rot(q_a);
    int q_or = int(repOrient + 0.5);
    vec3 q_f = vec3(0.0, 0.0, -1.0); bool q_abs = false;
    if (q_or == 1 && length(q_l0) > 1e-3) q_f = q_l0;
    else if (q_or == 2 && length(q_l0) > 1e-3) q_f = -q_l0;
    else if (q_or == 3) { q_f = aurea_camera_position() - q_w; q_abs = true; }
    q_r = (q_abs ? mat3(1.0) : v3_gr) * v3_face(q_f) * q_r;
    v3_cp[q_c] = q_w; v3_cr[q_c] = q_r; v3_ct[q_c] = transpose(q_r); v3_cs[q_c] = q_s; v3_ci[q_c] = q_inf;
}
vec3 v3_bbox() {
    vec3 q_k = v3_st * (1.0 + abs(taper) * 0.005) + noiseAmp * 1.2 / max(v3_h, 1.0);
    if (v3_type == 0) return vec3(aurea.layer.xy * 0.5 + max(outlineExpand, 0.0), extrudeDepth * 0.5) * v3_st + noiseAmp * 1.2
                           + vec3(0.0, 0.0, 0.0) + vec3(abs(twist) + abs(bend) > 1e-5 ? 1e4 : 0.0);
    float q_hz = v3_type == 12 ? v3_h * thickness * 0.005 : v3_h * thickness * 0.01;
    return vec3(v3_h, v3_h, q_hz) * q_k + vec3(abs(twist) + abs(bend) > 1e-5 ? 1e4 : 0.0);
}
// candidates: the instances whose bounding spheres the ray crosses, nearest entry first
void v3_collect(vec3 q_ro, vec3 q_rd, float q_tl, out float q_t0, out float q_t1) {
    float q_tn[V3_MAXC]; float q_tf[V3_MAXC]; int q_id[V3_MAXC];
    vec3 q_P[V3_MAXC]; vec3 q_L[V3_MAXC]; float q_S[V3_MAXC]; vec4 q_I[V3_MAXC];
    for (int q_k = 0; q_k < V3_MAXC; ++q_k) { q_tn[q_k] = 1e20; q_tf[q_k] = 0.0; q_id[q_k] = 0; q_P[q_k] = vec3(0.0); q_L[q_k] = vec3(0.0); q_S[q_k] = 0.0; q_I[q_k] = vec4(0.0); }
    int q_n = 0;
    for (int q_i = 0; q_i < 256; ++q_i) {
        if (q_i >= v3_N) break;
        vec3 q_p; vec3 q_l0; float q_s; vec4 q_inf;
        if (!v3_base(q_i, q_p, q_l0, q_s, q_inf)) continue;
        vec3 q_w = v3_gc + v3_gr * q_p;
        float q_R = v3_R0 * q_s + v3_pad;
        vec3 q_oc = q_ro - q_w; float q_b = dot(q_oc, q_rd); float q_cc = dot(q_oc, q_oc) - q_R * q_R;
        float q_hh = q_b * q_b - q_cc;
        if (q_hh <= 0.0) continue;
        q_hh = sqrt(q_hh);
        float q_a0 = max(-q_b - q_hh, 0.0); float q_a1 = -q_b + q_hh;
        if (q_a1 <= 0.0 || q_a0 > q_tl) continue;
        if (q_n == V3_MAXC && q_a0 >= q_tn[V3_MAXC - 1]) continue;
        int q_k = q_n < V3_MAXC ? q_n : V3_MAXC - 1;
        if (q_n < V3_MAXC) q_n++;
        for (int q_j = 0; q_j < V3_MAXC; ++q_j) {
            if (q_k == 0 || q_tn[q_k - 1] <= q_a0) break;
            q_tn[q_k] = q_tn[q_k - 1]; q_tf[q_k] = q_tf[q_k - 1]; q_id[q_k] = q_id[q_k - 1];
            q_P[q_k] = q_P[q_k - 1]; q_L[q_k] = q_L[q_k - 1]; q_S[q_k] = q_S[q_k - 1]; q_I[q_k] = q_I[q_k - 1];
            q_k--;
        }
        q_tn[q_k] = q_a0; q_tf[q_k] = q_a1; q_id[q_k] = q_i; q_P[q_k] = q_p; q_L[q_k] = q_l0; q_S[q_k] = q_s; q_I[q_k] = q_inf;
    }
    v3_nc = q_n;
    q_t0 = 1e20; q_t1 = 0.0;
    bool q_slab = v3_type == 0 || (v3_type >= 10 && v3_type <= 12);
    vec3 q_he = v3_bbox();
    int q_m = 0;
    for (int q_k = 0; q_k < V3_MAXC; ++q_k) {
        if (q_k >= q_n) break;
        v3_full(q_id[q_k], q_P[q_k], q_L[q_k], q_S[q_k], q_I[q_k], q_k);
        float q_a0 = q_tn[q_k]; float q_a1 = q_tf[q_k];
        if (q_slab) {   // tighter range from the object's local box (slab method)
            vec3 q_lo = v3_ct[q_k] * (q_ro - v3_cp[q_k]); vec3 q_ld = v3_ct[q_k] * q_rd;
            vec3 q_b = q_he * v3_cs[q_k] + v3_pad + 1.0;
            vec3 q_iv = 1.0 / (abs(q_ld) + 1e-9) * sign(q_ld + 1e-12);
            vec3 q_ta = (-q_b - q_lo) * q_iv; vec3 q_tb = (q_b - q_lo) * q_iv;
            vec3 q_mn = min(q_ta, q_tb); vec3 q_mx = max(q_ta, q_tb);
            float q_e0 = max(max(q_mn.x, q_mn.y), q_mn.z); float q_e1 = min(min(q_mx.x, q_mx.y), q_mx.z);
            if (q_e1 < max(q_e0, 0.0)) continue;
            q_a0 = max(q_a0, q_e0); q_a1 = min(q_a1, q_e1);
        }
        if (q_m != q_k) {
            v3_cp[q_m] = v3_cp[q_k]; v3_cr[q_m] = v3_cr[q_k]; v3_ct[q_m] = v3_ct[q_k]; v3_cs[q_m] = v3_cs[q_k]; v3_ci[q_m] = v3_ci[q_k];
        }
        q_m++;
        q_t0 = min(q_t0, max(q_a0, 0.0)); q_t1 = max(q_t1, q_a1);
    }
    v3_nc = q_m;
}
"""

# ---------------------------------------------------------------------------------------------------------------------
GEOM = r"""
float v3_sd2(vec2 q_xy) {   // layer extrusion: object-local px (origin at the layer centre) -> signed px
    vec2 q_lu = q_xy / aurea.layer.xy + 0.5;
    return vx_xj_sd(aurea_uv_from_layer(q_lu)) - outlineExpand;
}
float v3_ext(float q_d2, float q_z, float q_hz) {
    float q_b = clamp(bevelSize, 0.0, q_hz * 0.98);
    int q_pr = int(bevelProfile + 0.5);
    float q_az = abs(q_z);
    float q_db = max(q_d2, q_az - q_hz);
    vec2 q_w0 = vec2(q_d2, q_az - q_hz);
    float q_box = min(max(q_w0.x, q_w0.y), 0.0) + length(max(q_w0, 0.0));
    bool q_bev = bevelBack > 0.5 || q_z < 0.0;
    if (q_b < 0.01 || q_pr == 0 || !q_bev) return q_box;
    vec2 q_w = vec2(q_d2 + q_b, q_az - q_hz + q_b);
    float q_rd = min(max(q_w.x, q_w.y), 0.0) + length(max(q_w, 0.0)) - q_b;
    if (q_pr == 1) return max(q_box, (q_d2 + q_az - q_hz + q_b) * 0.70710678);
    if (q_pr == 2) return q_rd;
    if (q_pr == 3) return max(q_box, q_b - length(q_w0));
    if (q_pr == 4) return min(max(q_d2 + q_b, q_az - q_hz), max(q_d2, q_az - q_hz + q_b * 0.5));
    float q_pk = max(q_d2 + q_b * 2.5, (q_hz - q_b * 0.6) - q_az);
    return max(q_rd, -q_pk);
}
float v3_star(vec2 q_p, float q_r, float q_n, float q_ri) {
    float q_an = 3.14159265 / q_n;
    float q_a = mod(atan(q_p.y, q_p.x) + q_an, 2.0 * q_an) - q_an;
    vec2 q_q = length(q_p) * vec2(cos(q_a), abs(sin(q_a)));
    vec2 q_A = vec2(q_r, 0.0); vec2 q_e = q_ri * vec2(cos(q_an), sin(q_an)) - q_A; vec2 q_w = q_q - q_A;
    float q_t = clamp(dot(q_w, q_e) / dot(q_e, q_e), 0.0, 1.0);
    float q_d = length(q_w - q_e * q_t);
    return (q_e.x * q_w.y - q_e.y * q_w.x) > 0.0 ? -q_d : q_d;
}
float v3_gear(vec2 q_p, float q_r, float q_n) {
    float q_l = length(q_p);
    float q_t = clamp(cos(atan(q_p.y, q_p.x) * q_n) * 1.8 + 0.2, -1.0, 1.0) * 0.5 + 0.5;
    float q_d = (q_l - mix(q_r * 0.8, q_r, q_t)) * 0.6;
    return max(q_d, q_r * 0.28 - q_l);
}
float v3_rbox(vec3 q_p, vec3 q_b, float q_r) {
    vec3 q_q = abs(q_p) - q_b + q_r;
    return length(max(q_q, 0.0)) + min(max(q_q.x, max(q_q.y, q_q.z)), 0.0) - q_r;
}
float v3_shape(vec3 q_p) {
    float q_h = v3_h;
    float q_rr = roundness * 0.01 * q_h;
    float q_th = thickness * 0.01;
    if (v3_type == 0 || (v3_type >= 10 && v3_type <= 12)) {
        float q_d2; float q_hz = q_h * q_th;
        if (v3_type == 0) { q_d2 = v3_sd2(q_p.xy); q_hz = extrudeDepth * 0.5; }
        else if (v3_type == 10) q_d2 = v3_gear(q_p.xy, q_h, floor(segments + 0.5));
        else if (v3_type == 11) q_d2 = v3_star(q_p.xy, q_h, max(floor(segments + 0.5), 3.0), q_h * starInner * 0.01);
        else { q_d2 = length(q_p.xy) - q_h; q_hz *= 0.5; }
        return v3_ext(q_d2, q_p.z, q_hz);
    }
    if (v3_type == 1) return length(q_p) - q_h;
    if (v3_type == 2) return v3_rbox(q_p, vec3(q_h), min(q_rr, q_h));
    if (v3_type == 3) { float q_mi = q_h * clamp(q_th, 0.02, 0.9) * 0.5; return length(vec2(length(q_p.xy) - (q_h - q_mi), q_p.z)) - q_mi; }
    if (v3_type == 4) { vec2 q_w = vec2(length(q_p.xz) - q_h * 0.6 + q_rr * 0.5, abs(q_p.y) - q_h + q_rr * 0.5);
        return min(max(q_w.x, q_w.y), 0.0) + length(max(q_w, 0.0)) - q_rr * 0.5; }
    if (v3_type == 5) { float q_r = length(q_p.xz); return max((2.0 * q_r - q_p.y - q_h) * 0.4472136, q_p.y - q_h); }
    if (v3_type == 6) { float q_c = q_h * clamp(q_th, 0.05, 0.95); vec3 q_q = q_p; q_q.y -= clamp(q_q.y, -(q_h - q_c), q_h - q_c); return length(q_q) - q_c; }
    if (v3_type == 7) return (abs(q_p.x) + abs(q_p.y) + abs(q_p.z) - q_h * 1.2) * 0.57735027;
    if (v3_type == 8) return max(max((2.0 * abs(q_p.x) - q_p.y - q_h) * 0.4472136, (2.0 * abs(q_p.z) - q_p.y - q_h) * 0.4472136), q_p.y - q_h);
    if (v3_type == 9) { float q_t = q_h * clamp(q_th, 0.04, 0.9) * 0.5; vec2 q_w = vec2(abs(length(q_p.xz) - (q_h * 0.7 - q_t)) - q_t + q_rr * 0.3, abs(q_p.y) - q_h + q_rr * 0.3);
        return min(max(q_w.x, q_w.y), 0.0) + length(max(q_w, 0.0)) - q_rr * 0.3; }
    vec3 q_a = abs(q_p);
    const float q_g = 1.618034; const float q_ig = 0.618034;
    float q_d = dot(q_a, vec3(1.0)) * 0.57735027;
    q_d = max(q_d, dot(q_a, vec3(0.0, q_ig, q_g)) * 0.57735027);
    q_d = max(q_d, dot(q_a, vec3(q_ig, q_g, 0.0)) * 0.57735027);
    q_d = max(q_d, dot(q_a, vec3(q_g, 0.0, q_ig)) * 0.57735027);
    return q_d - q_h * 0.85;
}
// object-local SDF with deformers; q_inf = (index, random, build, random2)
float v3_obj(vec3 q_p, vec4 q_inf) {
    q_p /= v3_st;
    if (abs(twist) > 1e-5) { float q_a = twist * q_p.y / 1000.0; float q_c = cos(q_a); float q_s = sin(q_a); q_p.xz = mat2(q_c, q_s, -q_s, q_c) * q_p.xz; }
    if (abs(bend) > 1e-5) { float q_a = bend * q_p.x / 1000.0; float q_c = cos(q_a); float q_s = sin(q_a); q_p.xy = mat2(q_c, q_s, -q_s, q_c) * q_p.xy; }
    if (abs(taper) > 1e-3) { float q_k = max(1.0 + taper * 0.01 * clamp(q_p.y / max(v3_h, 1.0), -1.0, 1.0) * 0.5, 0.05); q_p.xz /= q_k; }
    float q_d = v3_shape(q_p);
    if (noiseAmp > 0.0) q_d += noiseAmp * q_noise(q_p * noiseFreq * 0.001 + vec3(0.0, 0.0, v3_tm * noiseSpeed + q_inf.y * 17.0));
    return q_d * v3_stmin;
}
float v3_map(vec3 q_w, out int q_ci) {
    float q_d = 1e20; q_ci = -1;
    for (int q_c = 0; q_c < V3_MAXC; ++q_c) {
        if (q_c >= v3_nc) break;
        vec3 q_l = v3_ct[q_c] * (q_w - v3_cp[q_c]) / v3_cs[q_c];
        float q_e = v3_obj(q_l, v3_ci[q_c]) * v3_cs[q_c];
        if (q_e < q_d) { q_d = q_e; q_ci = q_c; }
    }
    return q_d;
}
float v3_map1(vec3 q_w) { int q_c; return v3_map(q_w, q_c); }
vec3 v3_norm(vec3 q_p, float q_e) {
    vec3 q_n = vec3(0.0);
    for (int q_k = 0; q_k < 4; ++q_k) {
        vec3 q_s = 2.0 * vec3(float(((q_k + 3) >> 1) & 1), float((q_k >> 1) & 1), float(q_k & 1)) - 1.0;
        q_n += q_s * v3_map1(q_p + q_s * q_e);
    }
    return normalize(q_n);
}
float v3_floorY() { return v3_gc.y + floorY; }
float v3_ao(vec3 q_p, vec3 q_n) {
    if (aoAmt <= 0.0) return 1.0;
    float q_o = 0.0; float q_s = 1.0;
    bool q_fl = int(floorMode + 0.5) > 0;
    for (int q_i = 0; q_i < 5; ++q_i) {
        float q_h = aoRadius * (0.08 + 0.92 * float(q_i) / 4.0);
        vec3 q_q = q_p + q_n * q_h;
        float q_d = v3_map1(q_q);
        if (q_fl) q_d = min(q_d, v3_floorY() - q_q.y);
        q_o += max(q_h - q_d, 0.0) * q_s; q_s *= 0.7;
    }
    return clamp(1.0 - aoAmt * 0.01 * q_o / max(aoRadius, 1.0) * 1.2, 0.0, 1.0);
}
"""

# ---------------------------------------------------------------------------------------------------------------------
SURF = r"""
vec3 v3_texc(vec3 q_l, vec3 q_n, out bool q_ok) {   // texture-layer projection -> layer uv (z = triplanar weight use)
    q_ok = texLayer_connected && int(texMap + 0.5) > 0;
    int q_m = int(texMap + 0.5);
    float q_sz = max(v3_type == 0 ? max(aurea.layer.x, aurea.layer.y) * 0.5 : v3_h, 1.0) * 2.0 * texScale * 0.01;
    if (q_m == 1) return vec3(q_l.xy / q_sz + 0.5, 0.0);
    if (q_m == 3) { vec3 q_d = normalize(q_l + 1e-5); return vec3(atan(q_d.x, -q_d.z) / 6.2831853 + 0.5, acos(clamp(q_d.y, -1.0, 1.0)) / 3.14159265, 0.0); }
    if (q_m == 4) return vec3(atan(q_l.x, -q_l.z) / 6.2831853 + 0.5, q_l.y / q_sz + 0.5, 0.0);
    vec3 q_a = abs(q_n);
    if (q_a.z >= q_a.x && q_a.z >= q_a.y) return vec3(q_l.xy / q_sz + 0.5, 0.0);
    if (q_a.x >= q_a.y) return vec3(q_l.zy / q_sz + 0.5, 0.0);
    return vec3(q_l.xz / q_sz + 0.5, 0.0);
}
vec4 v3_tex(vec2 q_u) { vec4 q_t = texture(texLayer, fract(q_u)); return vec4(q_t.rgb / max(q_t.a, 1e-4), q_t.a); }
// material at a hit on candidate q_c; q_N world normal in/out (bump), returns the material
VMat v3_matAt(int q_c, vec3 q_w, inout vec3 q_N, out int q_part) {
    vec3 q_l = v3_ct[q_c] * (q_w - v3_cp[q_c]) / v3_cs[q_c] / v3_st;
    vec3 q_nl = normalize(v3_ct[q_c] * q_N);
    vec4 q_inf = v3_ci[q_c];
    q_part = 0;
    bool q_prism = v3_type == 0 || (v3_type >= 10 && v3_type <= 12);
    if (q_prism) q_part = abs(q_nl.z) > 0.96 ? (q_l.z < 0.0 ? 0 : 2) : 1;
    else if (v3_type == 2 || v3_type == 4 || v3_type == 9) { vec3 q_a = abs(q_nl); q_part = max(q_a.x, max(q_a.y, q_a.z)) > 0.985 ? 0 : 1; }
    int q_mm = int(mat2Mode + 0.5);
    int q_id = int(matFace + 0.5); vec3 q_c1 = faceColor.rgb; vec3 q_c2 = faceColor2.rgb;
    bool q_two = (q_mm == 0 && q_part == 1) || (q_mm == 2 && int(q_inf.x + 0.5) % 2 == 1) || (q_mm == 3 && q_inf.w > 0.5);
    if (q_two) { q_id = int(matEdge + 0.5); q_c1 = edgeColor.rgb; q_c2 = edgeColor2.rgb; }
    if (q_mm == 4) { float q_u = v3_u(int(q_inf.x + 0.5), v3_N); q_c1 = mix(faceColor.rgb, edgeColor.rgb, q_u); q_c2 = mix(faceColor2.rgb, edgeColor2.rgb, q_u); }
    float q_hs = (q_inf.y - 0.5) * randHue / 360.0;
    q_c1 = v3_hrot(q_c1, q_hs); q_c2 = v3_hrot(q_c2, q_hs);
    vec3 q_pp = q_l / max(patScale, 1.0) + q_inf.y * vec3(13.1, 7.7, 3.3);
    VMat m = vm_get(q_id, q_pp, q_c1, q_c2, v3_tm);
    m.em *= emissionBoost * 0.01;
    // layer colour on the faces of an extrusion
    if (v3_type == 0 && q_part != 1 && faceFromLayer > 0.5) {
        vec4 q_s = texture(aurea_source, aurea_uv_from_layer(q_l.xy / aurea.layer.xy + 0.5));
        vec3 q_sc = aurea_unpremultiply(q_s).rgb;
        m.alb *= q_sc; m.em *= q_sc;
    }
    // procedural bump of the material
    vec3 q_bn = q_nl;
    float q_bk = bumpAmt * 0.01;
    if (q_bk > 0.0 && (q_id == 5 || q_id == 6 || q_id == 8 || q_id == 12 || q_id == 15 || q_id == 18 || q_id == 22 || q_id == 25 || q_id == 29)) {
        float q_e = 0.01;
        vec4 q_hh = vec4(0.0);
        for (int q_k = 0; q_k < 4; ++q_k) q_hh[q_k] = vm_height(q_id, q_pp + (q_k == 0 ? vec3(0.0) : vec3(q_k == 1 ? q_e : 0.0, q_k == 2 ? q_e : 0.0, q_k == 3 ? q_e : 0.0)));
        vec3 q_g = (q_hh.yzw - q_hh.x) / q_e;
        float q_s = (q_id == 5 || q_id == 6) ? 0.004 : (q_id == 25 ? 0.05 : 0.02);
        q_bn = normalize(q_bn - q_bk * q_s * (q_g - dot(q_g, q_bn) * q_bn));
    }
    // texture layer
    bool q_ok; vec3 q_tc = v3_texc(q_l, q_nl, q_ok);
    if (q_ok) {
        vec4 q_t = v3_tex(q_tc.xy);
        float q_ta = texAmount * 0.01 * q_t.a;
        int q_ro = int(texRole + 0.5);
        if (q_ro == 0) m.alb = mix(m.alb, q_t.rgb * (m.met > 0.5 ? m.alb : vec3(1.0)), q_ta);
        else if (q_ro == 1) m.em += q_t.rgb * q_ta * 2.0;
        else if (q_ro == 3) m.rgh = mix(m.rgh, clamp(vx_l(q_t.rgb), 0.02, 1.0), q_ta);
        else {
            vec3 q_tt = vec3(0.0);
            for (int q_k = 0; q_k < 3; ++q_k) q_tt[q_k] = vx_l(v3_tex(q_tc.xy + vec2(q_k == 1 ? 0.002 : 0.0, q_k == 2 ? 0.002 : 0.0)).rgb);
            vec2 q_g = (q_tt.yz - q_tt.x) / 0.002;
            vec3 q_t3 = vec3(q_g * 0.004 * q_ta, 0.0);
            if (int(texMap + 0.5) == 2) { vec3 q_a = abs(q_nl); if (q_a.x > q_a.z && q_a.x >= q_a.y) q_t3 = q_t3.zyx; else if (q_a.y > q_a.z) q_t3 = q_t3.xzy; }
            q_bn = normalize(q_bn - (q_t3 - dot(q_t3, q_bn) * q_bn) * 8.0);
        }
    }
    q_N = normalize(v3_cr[q_c] * (q_bn / v3_st));
    return m;
}
vec3 vm_bg(vec2 q_o, float q_r) {
    vec2 q_u = v3_suv + q_o / max(aurea.region.zw, vec2(1.0)) * aurea.layer.z;
    v3_bgA = texture(aurea_source, q_u).a;
    if (q_r < 0.08) return texture(aurea_source, q_u).rgb;
    vec3 q_a = vec3(0.0);
    float q_rad = q_r * 40.0 / max(aurea.region.z, 1.0);
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_a1 = float(q_i) * 2.39996; float q_rr = sqrt((float(q_i) + 0.5) / 8.0) * q_rad;
        q_a += texture(aurea_source, q_u + vec2(cos(q_a1), sin(q_a1)) * q_rr * vec2(1.0, aurea.region.z / max(aurea.region.w, 1.0))).rgb;
    }
    return q_a / 8.0;
}
"""


def _main3d():
    return r"""
void v3_setup() {
    v3_tm = aurea.time.x;
    v3_type = int(objType + 0.5); v3_rep = int(repShape + 0.5);
    v3_N = v3_count();
    v3_h = max(primSize * 0.5, 1.0);
    v3_st = max(vec3(stretchX, stretchY, stretchZ) * 0.01, vec3(0.05)) * objScale * 0.01;
    v3_stmin = min(v3_st.x, min(v3_st.y, v3_st.z));
    float q_r0 = v3_type == 0 ? length(vec3(aurea.layer.xy * 0.5 + max(outlineExpand, 0.0), extrudeDepth * 0.5))
               : v3_h * (v3_type == 7 || v3_type == 8 || v3_type == 2 ? 1.75 : 1.45);
    v3_R0 = q_r0 * max(v3_st.x, max(v3_st.y, v3_st.z)) * (1.0 + abs(taper) * 0.005) + noiseAmp * 1.2 + 2.0;
    v3_pad = 0.0;
    v3_stepK = 0.92 / (1.0 + abs(twist) * 0.0012 * q_r0 + abs(bend) * 0.0012 * q_r0 + abs(taper) * 0.004 + noiseAmp * noiseFreq * 0.00002);
    if (v3_type == 0) v3_stepK *= 0.75;
    v3_gc = vec3(aurea.comp.xy * 0.5, 0.0) + vec3(posX, posY, posZ);
    mat3 q_g = v3_rot(vec3(repRotX, repRotY, repRotZ) + vec3(0.0, radians(repOrbit) * v3_tm, 0.0));
    if (aurea_layer_valid(groupNull)) {
        mat3 q_n = mat3(aurea_layer_axis(groupNull, 0), aurea_layer_axis(groupNull, 1), aurea_layer_axis(groupNull, 2));
        v3_gc = aurea_layer_position(groupNull) + q_n * vec3(posX, posY, posZ);
        q_g = q_n * q_g;
    }
    v3_gr = q_g;
    v3_ptl = aurea_layer_valid(lightLayer);
    v3_lp = v3_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
    v3_L = vm_keydir();
}
vec3 v3_ldir(vec3 q_p) { return v3_ptl ? normalize(v3_lp - q_p) : vm_keydir(); }
int v3_steps() { int q_q = int(quality + 0.5); return q_q == 0 ? 64 : (q_q == 1 ? 120 : 220); }
vec3 v3_floorShade(vec3 q_p, float q_sh) {
    vec3 q_l = v3_ldir(q_p);
    return floorColor.rgb * (vm_irr(vec3(0.0, -1.0, 0.0)) * 0.8 + keyColor.rgb * keyInt * 0.022 * max(-q_l.y, 0.0) * q_sh);
}
// Every ray (camera, shadows, reflections, floor probes) goes through ONE collect + march loop below, and every
// object hit through ONE material evaluation and ONE shading call, so the scene code exists once in the program.
VMat h_m[3]; vec3 h_N[3]; vec3 h_V[3]; vec3 h_P[3]; float h_ao[3]; float h_sh[3]; bool h_on[3];
vec4 aurea_main(vec2 uv) {
    v3_setup();
    v3_suv = uv;
    vec3 c_ro; vec3 c_rd;
    aurea_ray(uv, c_ro, c_rd);
    v3_px = 1.0 / max(aurea.lens.w * max(aurea.layer.z, 1e-3), 1e-3);
    int q_om = int(outMode + 0.5);
    int q_fm = int(floorMode + 0.5);
    float q_tl = 1e20;
    if (sceneOcclusion > 0.5 && AUREA_DEPTH_VALID) { float q_sd = aurea_depth(uv); if (q_sd < AUREA_DEPTH_SKY) q_tl = q_sd; }
    float q_tf = 1e20;
    if (q_fm > 0 && c_rd.y > 1e-5) { float q_q = (v3_floorY() - c_ro.y) / c_rd.y; if (q_q > 0.0 && q_q < q_tl) q_tf = q_q; }
    for (int q_h = 0; q_h < 3; ++q_h) { h_on[q_h] = false; h_ao[q_h] = 1.0; h_sh[q_h] = 1.0; }
    bool o_on = false; float o_cov = 0.0; float o_t = 1e20; vec3 o_P = vec3(0.0); vec3 o_N = vec3(0.0, 0.0, -1.0);
    bool o_gl = false;
    bool f_on = false; vec3 f_P = vec3(0.0); float f_fd = 0.0; float f_sh = 1.0; float f_ao = 1.0;
    vec4 r_fl = vec4(0.0);
    for (int q_seg = 0; q_seg < 6; ++q_seg) {
        vec3 q_ro = c_ro; vec3 q_rd = c_rd; float q_tmax = 1e20; int q_kind = 0; bool q_go = false;
        if (q_seg == 0) { q_tmax = min(q_tl, q_tf); q_go = true; }
        else if (q_seg == 1) { q_rd = v3_ldir(o_P); q_go = o_on && shadowsOn > 0.5 && dot(o_N, q_rd) > 0.0 && q_om < 5;
            q_ro = o_P + o_N * max(o_t * v3_px * 2.0, 0.6); q_tmax = v3_ptl ? length(v3_lp - o_P) : 1e20; q_kind = 1; }
        else if (q_seg == 2) { q_go = o_on && o_gl && reflectScene > 0.5 && q_om < 5; q_ro = o_P + o_N * max(o_t * v3_px * 2.0, 0.6);
            q_rd = reflect(c_rd, o_N); }
        else if (q_seg == 3) { q_rd = v3_ldir(f_P); q_go = f_on && shadowsOn > 0.5 && q_rd.y < 0.0; q_ro = f_P - vec3(0.0, 0.6, 0.0);
            q_tmax = v3_ptl ? length(v3_lp - f_P) : 1e20; q_kind = 1; }
        else if (q_seg == 4) { q_go = f_on && aoAmt > 0.0; q_ro = f_P - vec3(0.0, 0.6, 0.0); q_rd = vec3(0.0, -1.0, 0.0);
            q_tmax = aoRadius * 4.0; q_kind = 2; }
        else { q_go = f_on && (q_fm == 2 || q_fm == 3) && floorRefl > 0.0 && q_om < 5; q_ro = f_P - vec3(0.0, 0.6, 0.0);
            q_rd = reflect(c_rd, vec3(0.0, -1.0, 0.0)); }
        if (!q_go) continue;
        float q_t0; float q_t1;
        v3_collect(q_ro, q_rd, q_tmax, q_t0, q_t1);
        float q_t = max(q_t0, q_kind > 0 ? 1.0 : 0.0); float q_end = min(q_t1, q_tmax);
        float q_bt = q_t; float q_br = 1e9; float q_res = 1.0; bool q_hit = false; int q_ci = -1; int q_bci = -1;
        int q_steps = q_seg == 0 ? v3_steps() : v3_steps() / 2;
        float q_kk = q_kind == 1 ? mix(48.0, 3.0, shadowSoft * 0.01) : 1.2;
        if (v3_nc > 0) {
            for (int q_i = 0; q_i < 256; ++q_i) {
                if (q_i >= q_steps || q_t > q_end) break;
                int q_c;
                float q_d = v3_map(q_ro + q_rd * q_t, q_c);
                if (q_kind == 0) {
                    float q_eps = max(q_t * v3_px, 0.02);
                    float q_r = q_d / q_eps;
                    if (q_r < q_br) { q_br = q_r; q_bt = q_t; q_bci = q_c; }
                    if (q_d < q_eps * 0.3) { q_hit = true; q_ci = q_c; break; }
                    q_t += max(q_d * v3_stepK, q_eps * 0.25);
                } else {
                    q_res = min(q_res, q_kk * q_d / q_t);
                    if (q_res < 0.002) break;
                    q_t += clamp(q_d * v3_stepK, 0.5, 400.0);
                }
            }
        }
        if (q_kind > 0) {
            float q_r = clamp(q_res, 0.0, 1.0); q_r = q_r * q_r * (3.0 - 2.0 * q_r);
            if (q_seg == 1) h_sh[0] = q_r;
            else if (q_seg == 3) f_sh = q_r;
            else f_ao = mix(1.0, q_r, aoAmt * 0.01);
            continue;
        }
        float q_cov = q_hit ? 1.0 : (q_seg == 0 ? 1.0 - smoothstep(0.0, 1.0, q_br) : 0.0);
        if (!q_hit && q_seg == 0 && q_bt > min(q_tl, q_tf)) q_cov = 0.0;
        int q_c = q_hit ? q_ci : q_bci;
        int q_slot = q_seg == 0 ? 0 : (q_seg == 2 ? 1 : 2);
        if (q_cov > 0.001 && q_c >= 0) {
            float q_ts = q_hit ? q_t : q_bt;
            vec3 q_p = q_ro + q_rd * q_ts;
            float q_e = max(q_ts * v3_px * 0.75, v3_type == 0 ? 2.2 : 0.05);
            vec3 q_ng = v3_norm(q_p, q_e);
            vec3 q_N = q_ng;
            int q_part;
            h_m[q_slot] = v3_matAt(q_c, q_p, q_N, q_part);
            h_N[q_slot] = q_N; h_V[q_slot] = -q_rd; h_P[q_slot] = q_p; h_on[q_slot] = true;
            h_ao[q_slot] = q_seg == 0 ? v3_ao(q_p, q_ng) : 1.0;
            if (q_seg == 0) {
                o_on = true; o_cov = q_cov; o_t = q_ts; o_P = q_p; o_N = q_ng;
                VMat q_m = h_m[0];
                o_gl = (q_m.met > 0.5 || q_m.cc > 0.0 || q_m.tr > 0.0 || q_m.rgh < 0.2) && q_m.rgh * roughAdj * 0.01 < 0.6;
            }
        } else if (q_seg == 2 && q_fm == 3 && q_rd.y > 1e-4) {   // the reflection of an object sees the solid floor
            float q_q = (v3_floorY() - q_ro.y) / q_rd.y;
            if (q_q > 0.0) { vec3 q_p = q_ro + q_rd * q_q; r_fl = vec4(v3_floorShade(q_p, 1.0), 1.0 - smoothstep(floorFade * 0.5, floorFade, length((q_p - v3_gc).xz))); }
        }
        if (q_seg == 0 && q_fm > 0 && q_tf < 1e19 && q_cov < 0.999) {
            f_P = c_ro + c_rd * q_tf;
            f_fd = 1.0 - smoothstep(floorFade * 0.5, floorFade, length((f_P - v3_gc).xz));
            f_on = f_fd > 0.001;
        }
    }
    // shade the stored hits; reflections first so the primary hit can use them
    vec3 q_cs[3];
    v3_bgA = 1.0;
    for (int q_h = 2; q_h >= 0; --q_h) {
        q_cs[q_h] = vec3(0.0);
        if (!h_on[q_h]) continue;
        vec4 q_rr = vec4(0.0);
        if (q_h == 0) q_rr = h_on[1] ? vec4(q_cs[1], 1.0) : r_fl;
        v3_L = v3_ldir(h_P[q_h]);
        q_cs[q_h] = vm_shade(h_m[q_h], h_N[q_h], h_V[q_h], h_sh[q_h], h_ao[q_h], q_rr);
    }
    vec4 q_obj = vec4(0.0);
    if (o_on) {
        vec3 q_col = q_cs[0];
        if (q_om == 6) q_col = o_N * 0.5 + 0.5;
        if (q_om == 7) q_col = vec3(h_ao[0] * h_sh[0]);
        float q_tr = h_m[0].tr;
        bool q_self = objType < 0.5 && !extrudeLayer_connected;
        float q_a = q_tr > 0.0 && q_om < 5 && !q_self ? 1.0 - q_tr * (1.0 - v3_bgA) * 0.9 : 1.0;
        q_obj = vec4(q_col, q_a) * o_cov;
    }
    vec4 q_fl = vec4(0.0);
    if (f_on) {
        vec4 q_rf = h_on[2] ? vec4(q_cs[2], 1.0) : vec4(0.0);
        float q_fr = floorRefl * 0.01 * mix(0.25, 1.0, pow(1.0 - abs(c_rd.y), 5.0));
        if (q_fm == 3) {
            if (!h_on[2]) q_rf = vec4(vm_env(reflect(c_rd, vec3(0.0, -1.0, 0.0)), 0.25), 1.0);
            vec3 q_c = v3_floorShade(f_P, f_sh) * mix(1.0, f_ao, 0.7);
            q_c = mix(q_c, q_rf.rgb, q_fr * q_rf.a);
            q_fl = vec4(q_c, 1.0) * f_fd;
            if (q_om == 6) q_fl = vec4(0.5, 0.0, 0.5, 1.0) * f_fd;
            if (q_om == 7) q_fl = vec4(vec3(f_sh * f_ao), 1.0) * f_fd;
        } else if (q_om < 5) {
            float q_dark = clamp((1.0 - f_sh * f_ao) * shadowOpacity * 0.01, 0.0, 1.0);
            vec4 q_s = vec4(0.0, 0.0, 0.0, q_dark * f_fd);
            vec4 q_r = q_fm == 2 ? vec4(q_rf.rgb * q_fr, clamp(q_fr * q_rf.a * vx_l(min(q_rf.rgb, vec3(1.0))), 0.0, 1.0)) * f_fd : vec4(0.0);
            q_fl = q_r + q_s * (1.0 - q_r.a);
        }
    }
    vec4 q_res = q_obj + q_fl * (1.0 - q_obj.a);
    float q_depth = o_on ? o_t : (q_fm == 3 && f_on ? q_tf : 1e20);
    if (q_om == 5) {
        float q_v = q_depth > 1e19 ? 0.0 : 1.0 - clamp((q_depth - depthNear) / max(depthFar - depthNear, 1.0), 0.0, 1.0);
        return vec4(vec3(q_v), 1.0) * max(q_obj.a, q_fm == 3 ? q_fl.a : 0.0);
    }
    if (q_om >= 6) return q_res;
    if (fogAmt > 0.0 && q_depth < 1e19) {
        float q_f = (1.0 - exp(-max(q_depth - fogStart, 0.0) / max(fogRange, 1.0))) * fogAmt * 0.01;
        q_res.rgb = mix(q_res.rgb, fogColor.rgb * q_res.a, q_f);
    }
    q_res.rgb *= exp2(exposure);
    return q_res;
}
"""


def _final3d():
    return r"""
vec2 v3_suv = vec2(0.5);
vec3 v3_L = vec3(0.0, -1.0, 0.0);
vec3 vm_sundir() { return v3_L; }
vec3 vm_bg(vec2 q_o, float q_r) { return vec3(0.0); }
""" + SHADE + r"""
vec4 aurea_main(vec2 uv) {
    v3_L = vm_keydir();
    vec4 q_o = texture(v3r, uv);
    vec4 q_s = texture(aurea_source, uv);
    int q_m = int(outMode + 0.5);
    vec4 q_r;
    bool q_self = objType < 0.5 && !extrudeLayer_connected;
    if (q_self && (q_m == 0 || q_m == 3)) q_s = vec4(0.0);
    if (q_m == 0) q_r = q_o + q_s * (1.0 - q_o.a);
    else if (q_m == 2) { vec3 q_ro; vec3 q_rd; aurea_ray(uv, q_ro, q_rd); q_r = q_o + vec4(vm_env(q_rd, envBlur * 0.01) * exp2(exposure), 1.0) * (1.0 - q_o.a); }
    else if (q_m == 3) q_r = vec4(q_s.rgb + q_o.rgb, max(q_s.a, q_o.a));
    else if (q_m == 4) q_r = vec4(q_o.a);
    else q_r = q_o;
    if (glowAmt > 0.0 && q_m <= 3) {
        vec3 q_g = texture(v3gv, uv).rgb * glowColor.rgb * glowAmt * 0.01;
        q_r.rgb += q_g;
        q_r.a = clamp(max(q_r.a, vx_l(q_g)), 0.0, 1.0);
    }
    return q_r;
}
"""


def objects3d():
    S = SHAPES
    p = [
        # object
        E("objType", "Object", S, 0),
        LI("extrudeLayer", "Extrusion Source Layer"),
        vis(F("extrudeDepth", "Extrusion Depth", 80, 0, 3000), "objType", 0),
        vis(F("outlineExpand", "Outline Expand", 0, -40, 40), "objType", 0),
        E("bevelProfile", "Bevel Profile", PROFILES, 2),
        F("bevelSize", "Bevel Size", 6, 0, 200),
        B("bevelBack", "Bevel Back Side", True),
        F("primSize", "Primitive Size", 300, 1, 5000),
        F("roundness", "Edge Roundness", 12, 0, 100),
        F("thickness", "Thickness", 40, 1, 200),
        I("segments", "Teeth / Points", 12, 3, 48),
        vis(F("starInner", "Star Inner Radius", 45, 5, 95), "objType", 11),
        F("objScale", "Object Scale", 100, 0, 1000),
        F("stretchX", "Stretch X", 100, 1, 1000), F("stretchY", "Stretch Y", 100, 1, 1000),
        F("stretchZ", "Stretch Z", 100, 1, 1000),
        # transform
        F("posX", "Position X Offset", 0, -20000, 20000), F("posY", "Position Y Offset", 0, -20000, 20000),
        F("posZ", "Position Z Offset", 0, -20000, 20000),
        LY("groupNull", "Group Null (follow)", ("null",)),
        A("rotX", "Rotation X", -14, -3600, 3600), A("rotY", "Rotation Y", 26, -3600, 3600),
        A("rotZ", "Rotation Z", 0, -3600, 3600),
        F("spinX", "Spin X (deg/s)", 0, -3600, 3600), F("spinY", "Spin Y (deg/s)", 0, -3600, 3600),
        F("spinZ", "Spin Z (deg/s)", 0, -3600, 3600),
        # deform
        A("twist", "Twist (per 1000 px)", 0, -3600, 3600), A("bend", "Bend (per 1000 px)", 0, -720, 720),
        F("taper", "Taper", 0, -100, 100),
        F("noiseAmp", "Noise Displace", 0, 0, 200), F("noiseFreq", "Noise Frequency", 10, 0.1, 200),
        F("noiseSpeed", "Noise Evolution Speed", 0.3, 0, 20),
        # replicator
        E("repShape", "Replicator", REP, 0),
        I("repCount", "Instances", 12, 1, 256),
        I("gridCols", "Columns", 4, 1, 64), I("gridRows", "Rows", 3, 1, 64), I("gridLayers", "Layers", 3, 1, 32),
        F("repSize", "Replicator Size", 900, 0, 20000), F("repSize2", "Replicator Height", 500, 0, 20000),
        F("repTurns", "Spiral Turns", 2, 0.1, 20),
        E("repOrient", "Instance Orientation", ORIENT, 0),
        A("repRotX", "Replicator Rotation X", 0, -3600, 3600), A("repRotY", "Replicator Rotation Y", 0, -3600, 3600),
        A("repRotZ", "Replicator Rotation Z", 0, -3600, 3600),
        F("repOrbit", "Replicator Orbit (deg/s)", 0, -3600, 3600),
        F("instScale", "Instance Scale", 100, 0, 1000),
        F("randPos", "Random Position", 0, 0, 5000), A("randRot", "Random Rotation", 0, 0, 360),
        F("randScale", "Random Scale", 0, 0, 100), F("randHue", "Random Hue", 0, 0, 360),
        I("randSeed", "Random Seed", 1, 0, 9999),
        F("waveAmp", "Wave Amplitude", 0, 0, 2000), F("waveFreq", "Wave Frequency", 0.6, 0, 20),
        F("waveSpeed", "Wave Speed", 3, -50, 50),
        F("driftAmp", "Drift Amount", 0, 0, 2000), F("driftSpeed", "Drift Speed", 1, 0, 20),
        F("explode", "Explode", 0, 0, 10000), A("explodeSpin", "Explode Tumble", 180, 0, 3600),
        F("buildIn", "Animate In", 100, 0, 100), F("buildSpread", "Animate Stagger", 60, 0, 100),
        E("buildOrder", "Animate Order", BUILD_ORDER, 0), E("buildStyle", "Animate Style", BUILD_STYLE, 0),
        # materials
        E("matFace", "Face Material", MAT_NAMES, 4),
        C("faceColor", "Face Colour", "#D33A2C"), C("faceColor2", "Face Colour 2", "#1C1C1C"),
        E("mat2Mode", "Second Material On", MAT2, 0),
        E("matEdge", "Bevel / Second Material", MAT_NAMES, 4),
        C("edgeColor", "Second Colour", "#2A6BE0"), C("edgeColor2", "Second Colour 2", "#101010"),
        vis(B("faceFromLayer", "Face Colour From Layer", False), "objType", 0),
        F("roughAdj", "Roughness Scale", 100, 0, 400), F("bumpAmt", "Surface Detail", 100, 0, 400),
        F("patScale", "Pattern Scale", 100, 1, 2000), F("emissionBoost", "Emission Intensity", 100, 0, 2000),
        F("refrStrength", "Refraction Amount", 140, 0, 2000),
        LI("texLayer", "Texture Layer"), E("texMap", "Texture Mapping", TEXMAP, 0),
        E("texRole", "Texture Use", TEXROLE, 0), F("texAmount", "Texture Amount", 100, 0, 100),
        F("texScale", "Texture Scale", 100, 1, 2000),
        # lighting
        *light_params(-40, 40, 100, 25),
        LY("lightLayer", "Key Light Layer (follow)", ("light",)),
        *env_params(),
        F("envBlur", "Background Blur", 0, 0, 100),
        B("shadowsOn", "Shadows", True), F("shadowSoft", "Shadow Softness", 35, 0, 100),
        F("aoAmt", "Ambient Occlusion", 60, 0, 200), F("aoRadius", "Occlusion Radius", 40, 1, 1000),
        B("reflectScene", "Reflect Other Objects and Floor", True),
        # floor
        E("floorMode", "Floor", FLOOR, 0),
        F("floorY", "Floor Height (from group centre)", 260, -20000, 20000),
        C("floorColor", "Floor Colour", "#8C8C8C"), F("floorRefl", "Floor Reflection", 40, 0, 100),
        F("shadowOpacity", "Shadow Opacity", 80, 0, 100), F("floorFade", "Floor Fade Distance", 2500, 10, 50000),
        # render
        E("quality", "Render Quality", QUAL, 1),
        B("sceneOcclusion", "Occlude By Scene Depth", True),
        F("fogAmt", "Fog", 0, 0, 100), C("fogColor", "Fog Colour", "#9AA6B8"),
        F("fogStart", "Fog Start Distance", 800, 0, 100000), F("fogRange", "Fog Density Distance", 3000, 1, 100000),
        F("glowAmt", "Glow", 0, 0, 1000), F("glowThresh", "Glow Threshold", 1.0, 0, 20),
        F("glowRadius", "Glow Radius", 30, 0, 500), C("glowColor", "Glow Tint", "#FFFFFF"),
        F("exposure", "Exposure (stops)", 0, -8, 8),
        E("outMode", "Output", OUT3, 0),
        F("depthNear", "Depth Pass Near", 200, 0, 100000), F("depthFar", "Depth Pass Far", 4000, 1, 100000),
    ]
    g = GL()
    pre = VX
    jglsl, jin = jfa2(g, "xj", "(extrudeLayer_connected ? texture(extrudeLayer, aurea_layer_uv(uv)).a : texture(aurea_source, uv).a)",
                      "objType < 0.5", 1.0, pre)
    env_ins = env_passes(g, VX)
    g.add(VX + MAT + KEYDIR + PANO + V3 + jglsl + GEOM + SHADE + SURF + _main3d(), "v3r", 1.0, jin + env_ins)
    g.add(r"""
vec4 aurea_main(vec2 uv) {
    if (glowAmt <= 0.0) return vec4(0.0);
    vec2 q_t = 0.5 / vec2(textureSize(v3r, 0));
    vec4 q_c = 0.25 * (texture(v3r, uv + q_t * vec2(-1.0, -1.0)) + texture(v3r, uv + q_t * vec2(1.0, -1.0))
                     + texture(v3r, uv + q_t * vec2(-1.0, 1.0)) + texture(v3r, uv + q_t * vec2(1.0, 1.0)));
    float q_b = max(q_c.r, max(q_c.g, q_c.b));
    float q_k = max(q_b - glowThresh, 0.0) / max(q_b, 1e-4);
    return vec4(q_c.rgb * q_k, 1.0);
}""", "v3b", 0.5, ["v3r"])
    gv = gauss_hv(g, "v3g", "v3b", "glowRadius * vx_k()", 0.25, active="glowAmt > 0.0", src_scale=0.5)
    passes = g.final(VX + MAT + KEYDIR + PANO + _final3d(), ["v3r", gv] + env_ins)
    # GLSL needing VX in the gaussian passes
    for ps in passes:
        if "vx_k()" in ps["body"] and "vx_k() {" not in ps["body"]:
            ps["body"] = VX + ps["body"]
    presets = [
        {"id": "gold-logo", "name": "Gold Logo", "set": {"objType": 0, "matFace": 4, "matEdge": 4, "bevelProfile": 2, "bevelSize": 6,
                                                           "extrudeDepth": 80, "envType": 0, "floorMode": 0}},
        {"id": "chrome-text", "name": "Chrome Text", "set": {"objType": 0, "matFace": 3, "matEdge": 3, "bevelProfile": 1, "bevelSize": 8,
                                                              "envType": 2, "extrudeDepth": 70}},
        {"id": "red-paint", "name": "Car Paint With Chrome Bevel", "set": {"objType": 0, "matFace": 10, "matEdge": 3, "faceColor": "#B0121B",
                                                                       "bevelProfile": 2, "bevelSize": 7, "extrudeDepth": 90}},
        {"id": "glass-shapes", "name": "Glass Shapes", "set": {"objType": 2, "primSize": 260, "roundness": 25, "matFace": 13, "matEdge": 14,
                                                                "edgeColor": "#5FC3FF", "mat2Mode": 2, "repShape": 1, "repCount": 4,
                                                                "repSize": 1100, "rotY": 30, "rotX": -20, "envType": 0}},
        {"id": "sphere-ring", "name": "Chrome Sphere Ring", "set": {"objType": 1, "primSize": 120, "matFace": 3, "repShape": 4, "repCount": 18,
                                                                     "repSize": 1100, "repRotX": -22, "repOrbit": 20, "floorMode": 2,
                                                                     "floorY": 160, "envType": 2}},
        {"id": "cube-wall", "name": "Cube Wall Wave", "set": {"objType": 2, "primSize": 120, "roundness": 10, "repShape": 2, "gridCols": 9,
                                                               "gridRows": 5, "repSize": 1300, "repSize2": 650, "waveAmp": 0, "matFace": 0,
                                                               "faceColor": "#E8E8E8", "mat2Mode": 4, "edgeColor": "#FF6A1E",
                                                               "matEdge": 0, "randHue": 0, "rotX": 0, "rotY": 0, "spinX": 0,
                                                               "repRotX": -15, "repRotY": 25, "driftAmp": 0, "explode": 0,
                                                               "randRot": 0}},
        {"id": "gears", "name": "Brushed Gears", "set": {"objType": 10, "primSize": 380, "thickness": 18, "segments": 14, "matFace": 7,
                                                          "matEdge": 5, "bevelProfile": 1, "bevelSize": 6, "spinZ": 30,
                                                          "rotX": -10, "rotY": 20, "envType": 2}},
        {"id": "neon-torus", "name": "Neon Torus Spiral", "set": {"objType": 3, "primSize": 160, "thickness": 30, "matFace": 20,
                                                                   "faceColor": "#FF2FA0", "repShape": 6, "repCount": 24, "repSize": 900,
                                                                   "repSize2": 900, "repTurns": 2, "randHue": 120, "envType": 3,
                                                                   "glowAmt": 120, "glowThresh": 0.8, "repOrient": 1, "spinZ": 60}},
        {"id": "hologram", "name": "Hologram Icosahedron", "set": {"objType": 13, "primSize": 420, "matFace": 21, "faceColor": "#38E6FF",
                                                                   "spinY": 25, "envType": 3, "glowAmt": 80, "glowThresh": 0.5}},
        {"id": "marble-studio", "name": "Marble On Floor", "set": {"objType": 2, "primSize": 380, "roundness": 6, "matFace": 17,
                                                                   "faceColor": "#F2EFEA", "faceColor2": "#3A3A40", "floorMode": 3,
                                                                   "floorY": 200, "floorColor": "#6E6A66", "floorRefl": 30,
                                                                   "rotY": 35, "rotX": 0}},
        {"id": "build-in", "name": "Sphere Build In", "set": {"objType": 2, "primSize": 70, "roundness": 30, "repShape": 5, "repCount": 160,
                                                               "repSize": 900, "repOrient": 1, "buildIn": 55, "buildOrder": 3,
                                                               "buildStyle": 2, "matFace": 24, "faceColor": "#7A3DFF", "rotX": 0, "rotY": 0}},
        {"id": "explode", "name": "Exploding Grid", "set": {"objType": 2, "primSize": 90, "roundness": 8, "repShape": 3, "gridCols": 5,
                                                             "gridRows": 5, "gridLayers": 5, "repSize": 600, "repSize2": 600,
                                                             "explode": 450, "explodeSpin": 360, "matFace": 0, "faceColor": "#FFD23A",
                                                             "repRotX": -20, "repRotY": 30, "rotX": 0, "rotY": 0}},
        {"id": "catcher", "name": "Gold Text With Shadow", "set": {"objType": 0, "matFace": 4, "matEdge": 6, "floorMode": 1, "floorY": 120,
                                                                   "rotX": -6, "rotY": 18}},
        {"id": "lava", "name": "Lava Rock", "set": {"objType": 1, "primSize": 460, "noiseAmp": 30, "noiseFreq": 6, "matFace": 28,
                                                     "envType": 3, "glowAmt": 70, "glowThresh": 1.5, "spinY": 10}},
    ]
    return fx("objects-3d", "VX 3D Objects", "Element 3D", "3D",
              "Sphere-traced 3D objects in the comp camera: layer / text extrusion with six bevel profiles or 13 solids, "
              "deformers, a 256-instance replicator with animate-in, the 30-material VX library, image-based and key "
              "lighting with soft shadows, occlusion, reflections, refraction, floor catcher and render passes.",
              p, passes, kind="shader3d", presets=presets, depth="half")


# ---------------------------------------------------------------------------------------------------------------------
MS_MAIN = r"""
vec3 v3_L = vec3(0.0, -1.0, 0.0);
vec3 vm_sundir() { return v3_L; }
vec3 vm_bg(vec2 q_o, float q_r) { return vec3(0.0); }
""" + SHADE + r"""
float ms_prof(float q_t, int q_p) {   // bevel profile: 0 at the outer edge, 1 at the top of the bevel
    q_t = clamp(q_t, 0.0, 1.0);
    if (q_p == 0) return q_t;
    if (q_p == 1) return sqrt(max(1.0 - (1.0 - q_t) * (1.0 - q_t), 0.0));
    if (q_p == 2) return 1.0 - sqrt(max(1.0 - q_t * q_t, 0.0));
    if (q_p == 3) return 1.0 - abs(1.0 - 2.0 * q_t) * 0.6 - (q_t > 0.5 ? 0.0 : 0.4 * (1.0 - 2.0 * q_t));
    if (q_p == 4) return (floor(q_t * 2.0 + 0.0001) + smoothstep(0.0, 1.0, fract(q_t * 2.0 + 0.0001)) ) * 0.5;
    return q_t * q_t * (3.0 - 2.0 * q_t);
}
float ms_sd(vec2 q_lp) { return vx_ms_sd(aurea_uv_from_layer(q_lp / aurea.layer.xy)); }
// height in px at a layer px position
float ms_height(vec2 q_lp, out float q_cov) {
    float q_d = ms_sd(q_lp);
    float q_w = max(bevelWidth, 0.01);
    int q_st = int(bevelStyle + 0.5);
    int q_pr = int(bevelProfile + 0.5);
    float q_h = 0.0;
    q_cov = clamp(0.5 - q_d, 0.0, 1.0);
    if (q_st == 0) q_h = ms_prof(-q_d / q_w, q_pr) * q_w;
    else if (q_st == 1) { q_h = ms_prof(1.0 - q_d / q_w, q_pr) * q_w; q_cov = clamp(q_w + 0.5 - q_d, 0.0, 1.0); }
    else if (q_st == 2) { q_h = ms_prof(0.5 - q_d / (2.0 * q_w), q_pr) * q_w; q_cov = clamp(q_w + 0.5 - q_d, 0.0, 1.0); }
    else { q_h = ms_prof(0.5 - q_d / (2.0 * q_w), q_pr) * q_w; q_h = q_d < 0.0 ? q_h : q_w * 0.5 - (q_h - q_w * 0.5); q_cov = clamp(q_w + 0.5 - q_d, 0.0, 1.0); }
    if (faceBulge > 0.0) q_h += faceBulge * 0.01 * q_w * 3.0 * sqrt(clamp(-q_d / (q_w * 6.0), 0.0, 1.0));
    return q_h * bevelHeight * 0.01;
}
vec4 aurea_main(vec2 uv) {
    v3_L = vm_keydir();
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_lp = aurea_layer_uv(uv) * aurea.layer.xy;
    float q_cov;
    float q_h = ms_height(q_lp, q_cov);
    float q_e = max(edgeSmooth, 0.5);
    float q_c2;
    float q_hx = ms_height(q_lp + vec2(q_e, 0.0), q_c2) - ms_height(q_lp - vec2(q_e, 0.0), q_c2);
    float q_hy = ms_height(q_lp + vec2(0.0, q_e), q_c2) - ms_height(q_lp - vec2(0.0, q_e), q_c2);
    vec3 q_N = normalize(vec3(-q_hx / (2.0 * q_e), -q_hy / (2.0 * q_e), -1.0));
    // texture layer as bump / colour / roughness
    vec3 q_pp = vec3(q_lp, q_h) / max(patScale, 1.0);
    int q_id = int(matId + 0.5);
    VMat m = vm_get(q_id, q_pp, color1.rgb, color2.rgb, aurea.time.x);
    m.em *= 0.5 * (0.15 + 0.85 * pow(max(-q_N.z, 0.0), 3.0));
    vec4 q_sc = aurea_unpremultiply(q_src);
    int q_fs = int(faceSrc + 0.5);
    if (q_fs == 1) { m.alb *= q_sc.rgb; m.em *= q_sc.rgb; }
    if (q_fs == 2) { m.alb = q_sc.rgb; m.met = 0.0; }
    float q_bk = bumpAmt * 0.01;
    if (q_bk > 0.0) {
        float q_ep = 0.01;
        float q_h0 = vm_height(q_id, q_pp);
        vec3 q_g = (vec3(vm_height(q_id, q_pp + vec3(q_ep, 0.0, 0.0)), vm_height(q_id, q_pp + vec3(0.0, q_ep, 0.0)), q_h0) - q_h0) / q_ep;
        float q_s = (q_id == 5 || q_id == 6) ? 0.004 : (q_id == 25 ? 0.05 : 0.02);
        q_N = normalize(q_N - q_bk * q_s * vec3(q_g.xy, 0.0));
    }
    if (texLayer_connected) {
        vec2 q_tu = fract((aurea_layer_uv(uv) - 0.5) * 100.0 / max(texScale, 1.0) + 0.5);
        vec4 q_t = texture(texLayer, q_tu); vec3 q_tc = aurea_unpremultiply(q_t).rgb;
        float q_ta = texAmount * 0.01 * q_t.a;
        int q_ro = int(texRole + 0.5);
        if (q_ro == 1) m.alb = mix(m.alb, q_tc * (m.met > 0.5 ? m.alb : vec3(1.0)), q_ta);
        else if (q_ro == 2) m.rgh = mix(m.rgh, clamp(vx_l(q_tc), 0.02, 1.0), q_ta);
        else {
            vec2 q_d = 1.5 / aurea.layer.xy;
            float q_tx = vx_l(texture(texLayer, fract(q_tu + vec2(q_d.x, 0.0))).rgb) - vx_l(texture(texLayer, fract(q_tu - vec2(q_d.x, 0.0))).rgb);
            float q_ty = vx_l(texture(texLayer, fract(q_tu + vec2(0.0, q_d.y))).rgb) - vx_l(texture(texLayer, fract(q_tu - vec2(0.0, q_d.y))).rgb);
            q_N = normalize(q_N - vec3(q_tx, q_ty, 0.0) * q_ta * 1.5);
        }
    }
    // occlusion in the bevel valley and soft self-shadow from the height field toward the key light
    float q_ao = 1.0;
    float q_sd = ms_sd(q_lp);
    if (aoAmt > 0.0) {
        float q_avg = 0.0;
        for (int q_i = 0; q_i < 8; ++q_i) { float q_a = float(q_i) * 0.785398; float q_cx; q_avg += ms_height(q_lp + vec2(cos(q_a), sin(q_a)) * aoRadius, q_cx); }
        q_ao = clamp(1.0 - max(q_avg / 8.0 - q_h, 0.0) / max(aoRadius, 1.0) * aoAmt * 0.02, 0.0, 1.0);
    }
    float q_sh = 1.0;
    if (selfShadow > 0.0) {
        vec2 q_ld = normalize(v3_L.xy + 1e-5); float q_slope = -v3_L.z / max(length(v3_L.xy), 0.05);
        float q_occ = 0.0;
        for (int q_i = 1; q_i <= 8; ++q_i) {
            float q_s = float(q_i) * max(bevelWidth, 2.0) * 0.35; float q_cx;
            float q_hh = ms_height(q_lp + q_ld * q_s, q_cx);
            q_occ = max(q_occ, (q_hh - q_h - q_s * q_slope) / max(bevelWidth * 0.3, 1.0));
        }
        q_sh = 1.0 - clamp(q_occ, 0.0, 1.0) * selfShadow * 0.01;
    }
    vec3 q_col = vm_shade(m, q_N, vec3(0.0, 0.0, -1.0), q_sh, q_ao, vec4(0.0));
    q_col *= exp2(exposure);
    float q_a = q_cov * (int(bevelStyle + 0.5) == 0 ? q_src.a / max(clamp(0.5 - q_sd, 0.0, 1.0), 1e-3) : 1.0);
    q_a = clamp(q_a, 0.0, 1.0) * (1.0 - m.tr * 0.85);
    vec4 q_surf = vec4(q_col * q_cov, q_a);
    // drop shadow and contact occlusion outside the shape
    vec4 q_under = vec4(0.0);
    if (shadowOpacity > 0.0) {
        vec2 q_off = -normalize(v3_L.xy + 1e-5) * shadowDist;
        float q_d = ms_sd(q_lp - q_off);
        float q_s = (1.0 - smoothstep(-shadowSoft, shadowSoft + 0.5, q_d)) * shadowOpacity * 0.01;
        q_under = vec4(shadowColor.rgb * q_s, q_s);
    }
    int q_om = int(outMode + 0.5);
    vec4 q_res;
    if (q_om == 1) q_res = q_surf + q_under * (1.0 - q_surf.a);
    else if (q_om == 2) { vec3 q_lit = q_col / max(m.alb + 0.04, vec3(0.04)); q_res = vec4(q_src.rgb * clamp(q_lit, 0.0, 4.0), q_src.a); }
    else q_res = q_surf + q_under * (1.0 - q_surf.a);
    return mix(q_src, q_res, mixAmt * 0.01);
}
"""


def material_surface():
    p = [
        E("matId", "Material", MAT_NAMES, 4),
        C("color1", "Base Colour", "#D33A2C"), C("color2", "Secondary Colour", "#1C1C1C"),
        E("faceSrc", "Surface Colour", ["Material", "Layer Colour x Material", "Layer Colour (lit)"], 0),
        F("roughAdj", "Roughness Scale", 100, 0, 400), F("bumpAmt", "Surface Detail", 100, 0, 400),
        F("patScale", "Pattern Scale", 100, 1, 2000),
        E("bevelStyle", "Bevel Style", ["Inner Bevel", "Outer Bevel", "Emboss", "Pillow Emboss"], 0),
        E("bevelProfile", "Bevel Profile", ["Chamfer", "Round", "Cove", "Ridge", "Double Step", "Soft"], 1),
        F("bevelWidth", "Bevel Width", 10, 0, 300), F("bevelHeight", "Bevel Height", 100, 0, 800),
        F("faceBulge", "Face Bulge", 20, 0, 100), F("edgeSmooth", "Normal Smoothing", 5, 0.5, 20),
        LI("texLayer", "Texture Layer"), E("texRole", "Texture Use", ["Bump", "Colour", "Roughness"], 0),
        F("texAmount", "Texture Amount", 100, 0, 100), F("texScale", "Texture Scale", 100, 1, 2000),
        *light_params(-40, 45, 100, 25),
        *env_params(2),
        F("refrStrength", "Refraction Amount", 0, 0, 10),
        F("aoAmt", "Valley Occlusion", 40, 0, 200), F("aoRadius", "Occlusion Radius", 8, 1, 200),
        F("selfShadow", "Bevel Self Shadow", 50, 0, 100),
        F("shadowOpacity", "Drop Shadow", 0, 0, 100), F("shadowDist", "Shadow Distance", 10, 0, 500),
        F("shadowSoft", "Shadow Softness", 6, 0, 200), C("shadowColor", "Shadow Colour", "#000000"),
        F("exposure", "Exposure (stops)", 0, -8, 8),
        E("outMode", "Output", ["Composite", "Surface Only", "Lighting On Layer (multiply)"], 0),
        F("mixAmt", "Mix With Original", 100, 0, 100),
    ]
    g = GL()
    jglsl, jin = jfa2(g, "ms", "texture(aurea_source, uv).a", "true", 1.0, VX)
    env_ins = env_passes(g, VX)
    passes = g.final(VX + MAT + KEYDIR + PANO + jglsl + MS_MAIN, jin + env_ins)
    presets = [
        {"id": "gold", "name": "Polished Gold", "set": {"matId": 4}},
        {"id": "chrome", "name": "Chrome Horizon", "set": {"matId": 3, "envType": 2, "bevelProfile": 0, "faceBulge": 30}},
        {"id": "brushed", "name": "Brushed Steel Plate", "set": {"matId": 5, "bevelProfile": 0, "bevelWidth": 6}},
        {"id": "carbon", "name": "Carbon Fiber Badge", "set": {"matId": 12, "patScale": 10, "bevelWidth": 8, "envType": 0}},
        {"id": "glass", "name": "Glass Emboss", "set": {"matId": 13, "bevelStyle": 0, "bevelWidth": 22, "bevelProfile": 1, "faceBulge": 60, "envType": 0, "shadowOpacity": 35}},
        {"id": "paint", "name": "Red Car Paint", "set": {"matId": 10, "color1": "#B0121B", "faceBulge": 40}},
        {"id": "neon", "name": "Neon Tube", "set": {"matId": 20, "color1": "#FF2FA0", "bevelStyle": 0, "bevelWidth": 40,
                                                       "bevelProfile": 1, "envType": 3, "faceBulge": 0}},
        {"id": "marble", "name": "Carved Marble", "set": {"matId": 17, "color1": "#F2EFEA", "color2": "#3A3A40", "bevelProfile": 2,
                                                            "patScale": 40, "shadowOpacity": 50, "envType": 0}},
        {"id": "wood", "name": "Carved Wood", "set": {"matId": 19, "bevelProfile": 0, "bevelWidth": 6, "patScale": 60, "envType": 4}},
        {"id": "foil", "name": "Gold Foil Stamp", "set": {"matId": 22, "bevelWidth": 3, "patScale": 8}},
        {"id": "plate", "name": "Diamond Plate", "set": {"matId": 25, "patScale": 30, "bevelWidth": 8, "bevelProfile": 0}},
        {"id": "toon", "name": "Toon", "set": {"matId": 26, "color1": "#FFB020", "bevelWidth": 14, "envType": 0, "shadowOpacity": 60}},
    ]
    return fx("material-surface", "VX Material Surface", "Pro Shaders (material library, 2.5D)", "3D",
              "The VX material library on a layer as a bevelled relief: inner / outer bevel, emboss and pillow with six "
              "profiles, key / fill / image-based light, valley occlusion, self shadow and drop shadow.",
              p, passes, presets=presets)


EFFECTS = [objects3d(), material_surface()]
