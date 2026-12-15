"""CC Perspective (v3, full CycoreFX HD control set): Cylinder, Sphere, Environment, Spotlight.

Cylinder and Sphere are ray traced analytically through a perspective camera matching the default composition
camera (zoom = 1.389 x width). Each pixel traces 8 rotated-grid sub-rays for the silhouette, layer-edge and seam
coverage of the front (outer) and back (inner) surfaces, and samples the texture once per surface with the exact
footprint from the analytic mapping at neighbouring pixels (wrap-corrected at the seam, anisotropic at grazing
angles and at the poles). Lighting is the shared energy-normalised GGX model with the AE light controls.
Cylinder follows the composition camera (shader3d): the scene camera's rays are brought into the layer's
pixel space, so a moving AE-style camera orbits the cylinder; without a camera AUREA's default camera gives the
classic view. Sphere adds Reflective / Reflection Map, Internal Shadows and Transparency Falloff.
Environment maps Spherical, Probe or Vertical Cross images on the scene camera's rays (shader3d). Spotlight is a
physical cone light above the layer: inverse-square, cosine incidence, soft cone edge, optional gel projection.
"""
from lib import F, A, PT, C, B, E, LI, vis
from cc_common import G, fx, light_params, light_eval

LIGHT = light_eval(using=False, typed=False)

TRACE_COMMON = LIGHT + r"""
const int PS_N = 8;
vec2 ps_sub(int q_i) {
    // 8-rooks pattern, offsets in output px
    float q_x = (float(q_i) + 0.5) / 8.0 - 0.5;
    float q_y = (float((q_i * 3 + 5) % 8) + 0.5) / 8.0 - 0.5;
    return vec2(q_x, q_y);
}
void ps_ray(vec2 q_p, out vec3 q_ro, out vec3 q_rd) {
#if defined(AUREA_SCENE3D) && defined(PS_SCENE_CAMERA)
    // the scene camera's ray through this layer pixel, taken into layer space (x right, y down, z toward the
    // viewer, layer plane at z = 0): comp px -> layer px through aurea_comp_px, AE world z (away) -> -z
    vec3 q_wo, q_wd;
    aurea_ray(aurea_uv_from_layer(q_p / aurea.layer.xy), q_wo, q_wd);
    vec2 q_c0 = aurea_comp_px(vec2(0.0));
    mat2 q_J = mat2(aurea_comp_px(vec2(1.0, 0.0)) - q_c0, aurea_comp_px(vec2(0.0, 1.0)) - q_c0);
    mat2 q_Ji = mat2(aurea.region.z, 0.0, 0.0, aurea.region.w) * inverse(q_J);
    float q_sz = sqrt(abs(determinant(q_Ji)));
    vec2 q_l0 = cc_lp(vec2(0.0));
    q_ro = vec3(q_Ji * (q_wo.xy - q_c0) + q_l0, -q_wo.z * q_sz);
    q_rd = normalize(vec3(q_Ji * q_wd.xy, -q_wd.z * q_sz));
#else
    // camera on the layer centre at the default composition-camera distance; z toward the viewer, y down
    float q_D = 1.3889 * aurea.layer.x;
    q_ro = vec3(aurea.layer.xy * 0.5, q_D);
    q_rd = normalize(vec3(q_p, 0.0) - q_ro);
#endif
}
mat3 ps_rot() { return cc_rz(rotationZ) * cc_ry(rotationY) * cc_rx(rotationX); }
"""

# Object-space hit: returns t for surface k (0 near, 1 far) or -1. Writes layer uv and outward normal.
CYL = TRACE_COMMON + r"""
float ps_R() { return max(radius * 0.005 * aurea.layer.x, 1.0); }
vec3 ps_center() { return vec3(aurea.layer.xy * 0.5 + vec2(positionX, positionY), -positionZ); }
float ps_hit(vec3 q_ro, vec3 q_rd, int q_k, out vec2 q_uv, out vec3 q_no) {
    mat3 q_Ri = transpose(ps_rot());
    vec3 q_o = q_Ri * (q_ro - ps_center()); vec3 q_d = q_Ri * q_rd;
    float q_R = ps_R();
    float q_a = q_d.x * q_d.x + q_d.z * q_d.z;
    float q_b = q_o.x * q_d.x + q_o.z * q_d.z;
    float q_c = q_o.x * q_o.x + q_o.z * q_o.z - q_R * q_R;
    float q_disc = q_b * q_b - q_a * q_c;
    q_uv = vec2(-1.0); q_no = vec3(0.0, 0.0, 1.0);
    if (q_disc < 0.0 || q_a < 1e-9) return -1.0;
    float q_t = (-q_b + (q_k == 0 ? -1.0 : 1.0) * sqrt(q_disc)) / q_a;
    if (q_t <= 0.0) return -1.0;
    vec3 q_P = q_o + q_d * q_t;
    float q_ph = atan(q_P.x, q_P.z);
    q_uv = vec2(0.5 + q_R * q_ph / aurea.layer.x, (q_P.y + aurea.layer.y * 0.5) / aurea.layer.y);
    q_no = ps_rot() * vec3(q_P.x / q_R, 0.0, q_P.z / q_R);
    return q_t;
}
"""

SPH = TRACE_COMMON + r"""
float ps_R() { return max(radius, 1.0); }
vec3 ps_center() { return vec3(cc_lp(offset), 0.0); }
float ps_hit(vec3 q_ro, vec3 q_rd, int q_k, out vec2 q_uv, out vec3 q_no) {
    mat3 q_Ri = transpose(ps_rot());
    vec3 q_o = q_Ri * (q_ro - ps_center()); vec3 q_d = q_Ri * q_rd;
    float q_R = ps_R();
    float q_b = dot(q_o, q_d);
    float q_c = dot(q_o, q_o) - q_R * q_R;
    float q_disc = q_b * q_b - q_c;
    q_uv = vec2(-1.0); q_no = vec3(0.0, 0.0, 1.0);
    if (q_disc < 0.0) return -1.0;
    float q_t = -q_b + (q_k == 0 ? -1.0 : 1.0) * sqrt(q_disc);
    if (q_t <= 0.0) return -1.0;
    vec3 q_P = (q_o + q_d * q_t) / q_R;
    // equirectangular: longitude 0 faces the camera, latitude from the y axis (down)
    float q_lon = atan(q_P.x, q_P.z);
    float q_lat = asin(clamp(q_P.y, -1.0, 1.0));
    q_uv = vec2(0.5 + q_lon / 6.2831853, 0.5 + q_lat / 3.14159265);
    q_no = ps_rot() * q_P;
    return q_t;
}
#define PS_SPHERE 1
"""

SHADE = r"""
vec2 ps_wrapd(vec2 q_d) { return vec2(q_d.x - floor(q_d.x + 0.5), q_d.y); }
bool ps_in(vec2 q_uv) { return q_uv.x >= 0.0 && q_uv.x <= 1.0 && q_uv.y >= 0.0 && q_uv.y <= 1.0; }
vec4 ps_surface(vec2 q_p, int q_k, int q_mode) {
    float q_o = 1.0 / aurea.layer.z;
    vec3 q_ro, q_rd;
    // coverage from the sub-rays (silhouette, layer edges, seam), remember one valid hit for the fallback
    float q_cov = 0.0; vec2 q_fb = vec2(-1.0); vec2 q_fbp = q_p;
    for (int q_i = 0; q_i < PS_N; ++q_i) {
        vec2 q_sp = q_p + ps_sub(q_i) * q_o;
        ps_ray(q_sp, q_ro, q_rd);
        vec2 q_uv; vec3 q_no;
        float q_t = ps_hit(q_ro, q_rd, q_k, q_uv, q_no);
        if (q_t > 0.0 && ps_in(q_uv)) { q_cov += 1.0; q_fb = q_uv; q_fbp = q_sp; }
    }
    if (q_cov <= 0.0) return vec4(0.0);
    q_cov /= float(PS_N);
    // centre sample (or the fallback sub-ray) with the exact footprint from the neighbouring pixels
    ps_ray(q_p, q_ro, q_rd);
    vec2 q_uv; vec3 q_no;
    float q_t = ps_hit(q_ro, q_rd, q_k, q_uv, q_no);
    vec2 q_c = q_p;
    if (!(q_t > 0.0 && ps_in(q_uv))) { q_c = q_fbp; ps_ray(q_c, q_ro, q_rd); q_t = ps_hit(q_ro, q_rd, q_k, q_uv, q_no); }
    vec2 q_ux, q_uy; vec3 q_tn;
    ps_ray(q_c + vec2(q_o, 0.0), q_ro, q_rd); ps_hit(q_ro, q_rd, q_k, q_ux, q_tn);
    ps_ray(q_c + vec2(0.0, q_o), q_ro, q_rd); ps_hit(q_ro, q_rd, q_k, q_uy, q_tn);
    vec2 q_dx = ps_wrapd(q_ux - q_uv); vec2 q_dy = ps_wrapd(q_uy - q_uv);
    if (q_ux.x < -0.5) q_dx = vec2(0.0);
    if (q_uy.x < -0.5) q_dy = vec2(0.0);
    vec2 q_ru = aurea_uv_from_layer(q_uv);
    vec2 q_rdx = aurea_uv_from_layer(q_uv + q_dx) - q_ru; vec2 q_rdy = aurea_uv_from_layer(q_uv + q_dy) - q_ru;
    vec4 q_col = cc_warpj(aurea_source, q_ru, q_rdx, q_rdy);
    // light: the visible side's normal (inner surfaces face the other way)
    ps_ray(q_c, q_ro, q_rd);
    vec3 q_n = q_k == 0 ? q_no : -q_no;
    if (dot(q_n, q_rd) > 0.0) q_n = -q_n;
    vec4 q_s = aurea_unpremultiply(q_col);
    vec3 q_lit = cc_light(q_s.rgb, q_n, q_c);
    float q_al = q_s.a;
#ifdef PS_SPHERE
    vec3 q_v = -q_rd;
    // Reflective: the Reflection Map (or the layer) seen in the mirror direction, equirectangular
    if (reflective > 0.0) {
        vec3 q_r = reflect(q_rd, q_n);
        vec2 q_m = vec2(0.5 + atan(q_r.x, -q_r.z) / 6.2831853, 0.5 + asin(clamp(q_r.y, -1.0, 1.0)) / 3.14159265);
        vec4 q_e = reflectionMap_connected ? texture(reflectionMap, aurea_uv_from_layer(q_m)) : texture(aurea_source, aurea_uv_from_layer(q_m));
        vec3 q_ec = aurea_unpremultiply(q_e).rgb;
        float q_fr = 0.04 + 0.96 * pow(1.0 - max(dot(q_n, q_v), 0.0), 5.0);
        q_lit = mix(q_lit, q_ec, clamp(reflective * 0.01 * mix(0.6, 1.0, q_fr), 0.0, 1.0));
    }
    // Internal Shadows: the inner surface is shadowed by the opaque texels the light passes on its way in
    if (internalShadows > 0.5 && q_k == 1) {
        vec3 q_lc; float q_li; vec3 q_L = cc_lightvec(q_c, q_lc, q_li);
        mat3 q_Ri = transpose(ps_rot());
        vec3 q_P = q_Ri * (q_ro + q_rd * q_t - ps_center());
        vec3 q_Ld = q_Ri * normalize(q_L);
        float q_R = ps_R();
        float q_b = dot(q_P, q_Ld); float q_cc = dot(q_P, q_P) - q_R * q_R;
        float q_te = -q_b + sqrt(max(q_b * q_b - q_cc, 0.0));
        vec3 q_E = (q_P + q_Ld * q_te) / q_R;
        vec2 q_eu = vec2(0.5 + atan(q_E.x, q_E.z) / 6.2831853, 0.5 + asin(clamp(q_E.y, -1.0, 1.0)) / 3.14159265);
        float q_sh = texture(aurea_source, aurea_uv_from_layer(q_eu)).a;
        q_lit *= 1.0 - 0.85 * q_sh;
    }
    // Transparency Falloff: the shell is thicker along grazing rays, so partly transparent texels become
    // more opaque towards the rim (T^(1 / cos))
    if (transparencyFalloff > 0.5) q_al = 1.0 - pow(max(1.0 - q_al, 0.0), 1.0 / max(abs(dot(q_n, q_v)), 0.05));
#endif
    return vec4(max(q_lit, 0.0) * q_al, q_al) * q_cov;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    int q_mode = cc_i(renderMode);
    vec4 q_front = q_mode == 2 ? vec4(0.0) : ps_surface(q_p, 0, q_mode);
    vec4 q_back = q_mode == 1 ? vec4(0.0) : ps_surface(q_p, 1, q_mode);
    return q_front + q_back * (1.0 - q_front.a);
}
"""

ENV = r"""
// AE world directions (x right, y down, z forward); Horizontal Pan turns the map around the vertical axis
vec3 en_pan(vec3 q_d) { float q_cs = cos(horizontalPan); float q_sn = sin(horizontalPan);
    return vec3(q_cs * q_d.x + q_sn * q_d.z, q_d.y, -q_sn * q_d.x + q_cs * q_d.z); }
// returns the map uv; q_face is the cube face for the vertical cross (-1 otherwise)
vec2 en_map(vec3 q_d0, out float q_face) {
    vec3 q_d = en_pan(q_d0);
    int q_m = cc_i(mapping);
    q_face = -1.0;
    if (q_m == 0) {
        float q_lon = atan(q_d.x, q_d.z);
        float q_lat = asin(clamp(q_d.y, -1.0, 1.0));
        return vec2(fract(0.5 + q_lon / 6.2831853), 0.5 + q_lat / 3.14159265);
    }
    if (q_m == 1) {
        // angular light probe: the centre looks forward, the rim backwards
        float q_l = length(q_d.xy);
        float q_rr = q_l > 1e-6 ? acos(clamp(q_d.z, -1.0, 1.0)) / 3.14159265 / q_l : 0.0;
        return 0.5 + 0.5 * q_d.xy * q_rr;
    }
    // vertical cross (3 x 4): +Y top, -X +Z +X middle row, -Y, then -Z (upside down) at the bottom
    vec3 q_s = vec3(q_d.x, -q_d.y, q_d.z);
    vec3 q_a = abs(q_s);
    vec2 q_f; vec2 q_cell;
    if (q_a.z >= q_a.x && q_a.z >= q_a.y) {
        if (q_s.z > 0.0) { q_f = vec2(q_s.x, -q_s.y) / q_a.z; q_cell = vec2(1.0, 1.0); q_face = 0.0; }
        else { q_f = vec2(q_s.x, q_s.y) / q_a.z; q_cell = vec2(1.0, 3.0); q_face = 1.0; }
    } else if (q_a.x >= q_a.y) {
        if (q_s.x > 0.0) { q_f = vec2(-q_s.z, -q_s.y) / q_a.x; q_cell = vec2(2.0, 1.0); q_face = 2.0; }
        else { q_f = vec2(q_s.z, -q_s.y) / q_a.x; q_cell = vec2(0.0, 1.0); q_face = 3.0; }
    } else {
        if (q_s.y > 0.0) { q_f = vec2(q_s.x, q_s.z) / q_a.y; q_cell = vec2(1.0, 0.0); q_face = 4.0; }
        else { q_f = vec2(q_s.x, -q_s.z) / q_a.y; q_cell = vec2(1.0, 2.0); q_face = 5.0; }
    }
    vec2 q_in = clamp(q_f * 0.5 + 0.5, vec2(0.5 / 512.0), vec2(1.0 - 0.5 / 512.0));
    return (q_cell + q_in) / vec2(3.0, 4.0);
}
vec4 en_tex(vec2 q_ru, vec2 q_dx, vec2 q_dy) {
    bool q_filt = cc_i(mapping) != 0 || filterEnvironment > 0.5;
    if (environment_connected) return q_filt ? cc_warpj(environment, q_ru, q_dx, q_dy) : texture(environment, q_ru);
    return q_filt ? cc_warpj(aurea_source, q_ru, q_dx, q_dy) : texture(aurea_source, q_ru);
}
vec4 aurea_main(vec2 uv) {
    vec3 q_ro, q_rd;
    aurea_ray(uv, q_ro, q_rd);
    float q_f0, q_fx, q_fy;
    vec2 q_m = en_map(q_rd, q_f0);
    vec2 q_px = vec2(1.0) / vec2(textureSize(aurea_source, 0));
    vec3 q_ro2, q_rdx, q_rdy;
    aurea_ray(uv + vec2(q_px.x, 0.0), q_ro2, q_rdx);
    aurea_ray(uv + vec2(0.0, q_px.y), q_ro2, q_rdy);
    vec2 q_dx = en_map(q_rdx, q_fx) - q_m; vec2 q_dy = en_map(q_rdy, q_fy) - q_m;
    if (cc_i(mapping) == 0) { q_dx.x -= floor(q_dx.x + 0.5); q_dy.x -= floor(q_dy.x + 0.5); }
    // across a cube-face edge the neighbour lands elsewhere in the cross: fall back to a point footprint
    if (q_fx != q_f0) q_dx = vec2(0.0);
    if (q_fy != q_f0) q_dy = vec2(0.0);
    vec2 q_ru = aurea_uv_from_layer(q_m);
    vec2 q_rdx2 = aurea_uv_from_layer(q_m + q_dx) - q_ru; vec2 q_rdy2 = aurea_uv_from_layer(q_m + q_dy) - q_ru;
    vec4 q_s = aurea_unpremultiply(en_tex(q_ru, q_rdx2, q_rdy2));
    return vec4(q_s.rgb, 1.0);
}
"""

SPOT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_h = max(height * 0.01 * max(aurea.layer.x, aurea.layer.y), 1.0);
    vec3 q_L = vec3(cc_lp(fromPoint), q_h);
    vec3 q_T = vec3(cc_lp(toPoint), 0.0);
    vec3 q_ax = normalize(q_T - q_L);
    vec3 q_v = vec3(q_p, 0.0) - q_L;
    float q_d2 = dot(q_v, q_v);
    vec3 q_dir = q_v * inversesqrt(q_d2);
    float q_cosInc = max(-q_dir.z, 0.0);
    vec3 q_vt = q_T - q_L;
    float q_E0 = max(-normalize(q_vt).z, 1e-3) / dot(q_vt, q_vt);
    float q_E = q_cosInc / q_d2 / q_E0;
    // cone: soft edge over Edge Softness of the half angle, gentle hot spot inside
    float q_th = acos(clamp(dot(q_dir, q_ax), -1.0, 1.0));
    float q_ca = max(coneAngle, 1e-3);
    float q_sf = max(edgeSoftness * 0.01 * q_ca, 1e-4);
    float q_cone = 1.0 - smoothstep(q_ca - q_sf, q_ca + q_sf * 0.25, q_th);
    float q_hot = mix(1.0, 0.85, clamp(q_th / q_ca, 0.0, 1.0));
    float q_I = intensity * 0.01 * q_E * q_cone * q_hot;
    vec3 q_lc = color.rgb * q_I;
    int q_m = cc_i(renderMode);
    if (q_m >= 4) {
        // gel: the Gel Layer fills the cone's cross-section like a slide in a projector
        vec3 q_up = abs(q_ax.y) < 0.99 ? vec3(0.0, -1.0, 0.0) : vec3(1.0, 0.0, 0.0);
        vec3 q_rx = normalize(cross(q_up, q_ax)); vec3 q_ry = cross(q_ax, q_rx);
        float q_tc = tan(min(q_ca, 1.5));
        vec2 q_g = vec2(dot(q_dir, q_rx), dot(q_dir, q_ry)) / max(dot(q_dir, q_ax), 1e-3) / q_tc;
        vec2 q_gu = 0.5 + 0.5 * vec2(q_g.x, -q_g.y) * vec2(1.0, aurea.layer.x / aurea.layer.y);
        vec4 q_gel = gelLayer_connected ? texture(gelLayer, aurea_uv_from_layer(q_gu)) : texture(aurea_source, aurea_uv_from_layer(q_gu));
        float q_gin = step(0.0, q_gu.x) * step(q_gu.x, 1.0) * step(0.0, q_gu.y) * step(q_gu.y, 1.0);
        q_lc *= q_gel.rgb * q_gin;
        q_m -= 4;
    }
    float q_la = clamp(max(q_lc.r, max(q_lc.g, q_lc.b)), 0.0, 1.0);
    if (q_m == 0) return vec4(q_lc, q_la);
    if (q_m == 1) return vec4(q_s.rgb + q_lc * q_s.a, q_s.a);
    if (q_m == 2) return vec4(q_s.rgb + q_lc, max(q_s.a, q_la));
    return vec4(q_s.rgb * q_lc, q_s.a);
}
"""


def traced(slug, name, desc, params, body, **kw):
    return fx(slug, name, "Perspective", desc, params, G().final(body + SHADE), margin=600, **kw)


LIGHT_SHADE = light_params(using=False, typed=False)
SPHERE_SHADE = LIGHT_SHADE + [F("reflective", "Reflective", 0, 0, 100), LI("reflectionMap", "Reflection Map"),
                              B("internalShadows", "Internal Shadows", False),
                              B("transparencyFalloff", "Transparency Falloff", False)]


EFFECTS = [
    traced("cylinder", "CC Cylinder",
           "Wraps the layer around a 3D cylinder (Radius in % of the layer width; about 32 wraps it once) placed by "
           "Position X / Y (pixels from the layer centre) and Z, and rotated in X, Y, Z. It is seen through the "
           "composition camera, so animating an AE-style camera orbits it (without one, the default camera). Ray "
           "traced with 8 sub-rays per pixel for clean silhouettes, layer edges and seam, texture filtered with the "
           "exact anisotropic footprint; Full shows the inside through the transparent parts, Outside / Inside one "
           "side only. An ambient light is always present; Light Height and Direction aim the effect light.",
           [F("radius", "Radius (%)", 30, 1, 400), F("positionX", "Position X", 0, -10000, 10000),
            F("positionY", "Position Y", 0, -10000, 10000), F("positionZ", "Position Z", 0, -10000, 10000),
            A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0),
            A("rotationZ", "Rotation Z", 0), E("renderMode", "Render", ["Full", "Outside", "Inside"])] + LIGHT_SHADE,
           "#define PS_SCENE_CAMERA 1\n" + CYL, kind="shader3d",
           presets=[{"id": "label-spin", "name": "Rotating Label", "set": {"radius": 32, "rotationY": 30,
                                                                         "renderMode": 1}},
                    {"id": "tunnel", "name": "Tunnel View", "set": {"radius": 60, "rotationX": 90,
                                                                   "renderMode": 2}}]),
    traced("sphere", "CC Sphere",
           "Maps the layer onto a 3D sphere (equirectangular; Radius in pixels) at the Offset position. Ray traced "
           "with 8 sub-rays per pixel and the exact texture footprint (anisotropic towards the rim and the poles, "
           "wrap-corrected at the seam); Full shows the inside through transparent parts. Reflective mirrors the "
           "Reflection Map (or the layer) with Fresnel weighting, Internal Shadows lets opaque texels shade the "
           "inside, Transparency Falloff makes the rim of a translucent layer more opaque.",
           [A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0), A("rotationZ", "Rotation Z", 0),
            F("radius", "Radius", 400, 1, 10000), PT("offset", "Offset", (0.5, 0.5)),
            E("renderMode", "Render", ["Full", "Outside", "Inside"])] + SPHERE_SHADE,
           SPH,
           presets=[{"id": "planet", "name": "Planet", "set": {"rotationX": -15, "rotationY": 40, "ambient": 15,
                                                               "diffuse": 90, "specular": 20, "roughness": 40}},
                    {"id": "glass-ball", "name": "Glass Ball", "set": {"reflective": 45, "transparencyFalloff": True,
                                                                     "internalShadows": True, "specular": 90,
                                                                     "roughness": 5}}]),
    fx("environment", "CC Environment", "Perspective",
       "Shows an environment map as seen through the scene camera: Spherical (latitude-longitude), Probe (angular "
       "map) or Vertical Cross (cube faces), turned by Horizontal Pan. Filter Environment samples the spherical map "
       "with the exact footprint of each pixel's ray (wrap-corrected at the seam, anisotropic at the poles); the "
       "probe and the cross are always filtered, with point sampling across cube-face edges. HDR values pass "
       "through unclipped.",
       [LI("environment", "Environment"), E("mapping", "Mapping", ["Spherical", "Probe", "Vertical Cross"]),
        A("horizontalPan", "Horizontal Pan", 0),
        vis(B("filterEnvironment", "Filter Environment", True), "mapping", 0)],
       G().final(ENV), kind="shader3d",
       notes="Apply to a composition-size solid. Without an environment layer the effect uses its own layer as the map."),
    fx("spotlight", "CC Spotlight", "Perspective",
       "A physical spot light: the source hangs Height (% of the layer) above the From point and aims at To. "
       "Illumination falls off with the inverse square of the distance and the cosine of the incidence (1.0 at "
       "the target), inside a cone with a soft edge. Light Only / Add / Add+ / Shadow, and the Gel variants that "
       "project the Gel Layer (or the layer itself) through the cone like a slide projector. Add+ also lights "
       "transparent areas.",
       [PT("fromPoint", "From", (0.25, 0.2)), PT("toPoint", "To", (0.55, 0.6)),
        F("height", "Height", 30, 1, 200), A("coneAngle", "Cone Angle", 25), F("edgeSoftness", "Edge Softness", 50, 0, 100),
        C("color", "Color", "#FFFFFF"), F("intensity", "Intensity", 100, 0, 400),
        E("renderMode", "Render", ["Light Only", "Light Add", "Light Add+", "Light Shadow", "Gel Only", "Gel Add",
                                   "Gel Add+", "Gel Shadow"], 3),
        LI("gelLayer", "Gel Layer")],
       G().final(SPOT),
       presets=[{"id": "stage", "name": "Stage Spot", "set": {"coneAngle": 18, "edgeSoftness": 30, "intensity": 140}},
                {"id": "projector", "name": "Slide Projector", "set": {"renderMode": 5, "coneAngle": 30,
                                                                      "edgeSoftness": 10}}]),
]
