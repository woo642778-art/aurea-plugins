"""CC Perspective (v2): Cylinder, Sphere, Environment, Spotlight.

Cylinder and Sphere are ray traced analytically through a perspective camera matching the default composition
camera (zoom = 1.389 x width). Each pixel traces 8 rotated-grid sub-rays for the silhouette, layer-edge and seam
coverage of the front (outer) and back (inner) surfaces, and samples the texture once per surface with the exact
footprint from the analytic mapping at neighbouring pixels (wrap-corrected at the seam, anisotropic at grazing
angles and at the poles). Lighting is the shared energy-normalised GGX model with the AE light controls.
Environment maps an equirectangular or light-probe image on the scene camera's rays (shader3d). Spotlight is a
physical cone light above the layer: inverse-square, cosine incidence, soft cone edge.
"""
from lib import F, A, PT, C, B, E, LI
from cc_common import G, fx, light_params, LIGHT_EVAL


TRACE_COMMON = LIGHT_EVAL + r"""
const int PS_N = 8;
vec2 ps_sub(int q_i) {
    // 8-rooks pattern, offsets in output px
    float q_x = (float(q_i) + 0.5) / 8.0 - 0.5;
    float q_y = (float((q_i * 3 + 5) % 8) + 0.5) / 8.0 - 0.5;
    return vec2(q_x, q_y);
}
void ps_ray(vec2 q_p, out vec3 q_ro, out vec3 q_rd) {
    // camera on the layer centre at the default composition-camera distance; z toward the viewer, y down
    float q_D = 1.3889 * aurea.layer.x;
    q_ro = vec3(aurea.layer.xy * 0.5, q_D);
    q_rd = normalize(vec3(q_p, 0.0) - q_ro);
}
mat3 ps_rot() { return cc_rz(rotationZ) * cc_ry(rotationY) * cc_rx(rotationX); }
"""

# Object-space hit: returns t for surface k (0 near, 1 far) or -1. Writes layer uv and outward normal.
CYL = TRACE_COMMON + r"""
float ps_R() { return max(radius * 0.005 * aurea.layer.x, 1.0); }
vec3 ps_center() { return vec3(cc_lp(position), -positionZ); }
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
float ps_R() { return max(radius * 0.005 * min(aurea.layer.x, aurea.layer.y), 1.0); }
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
    return vec4(max(q_lit, 0.0) * q_s.a, q_s.a) * q_cov;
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
vec2 en_map(vec3 q_d) {
    float q_ho = horizontalOffset;
    if (cc_i(mapping) == 0) {
        float q_lon = atan(q_d.x, q_d.z) + q_ho;
        float q_lat = asin(clamp(q_d.y, -1.0, 1.0));
        return vec2(fract(0.5 + q_lon / 6.2831853), 0.5 + q_lat / 3.14159265);
    }
    // angular light probe: the centre looks forward (+z), the rim backwards
    float q_cs = cos(q_ho); float q_sn = sin(q_ho);
    vec3 q_r = vec3(q_cs * q_d.x + q_sn * q_d.z, q_d.y, -q_sn * q_d.x + q_cs * q_d.z);
    float q_l = length(q_r.xy);
    float q_rr = q_l > 1e-6 ? acos(clamp(q_r.z, -1.0, 1.0)) / 3.14159265 / q_l : 0.0;
    return 0.5 + 0.5 * q_r.xy * q_rr;
}
vec2 en_wrap(vec2 q_d) { return cc_i(mapping) == 0 ? vec2(q_d.x - floor(q_d.x + 0.5), q_d.y) : q_d; }
vec4 en_tex(vec2 q_ru, vec2 q_dx, vec2 q_dy) {
    if (environment_connected) {
        return cc_warpj(environment, q_ru, q_dx, q_dy);
    }
    return cc_warpj(aurea_source, q_ru, q_dx, q_dy);
}
vec4 aurea_main(vec2 uv) {
    vec3 q_ro, q_rd;
    aurea_ray(uv, q_ro, q_rd);
    vec2 q_m = en_map(q_rd);
    vec2 q_px = vec2(1.0) / vec2(textureSize(aurea_source, 0));
    vec3 q_ro2, q_rdx, q_rdy;
    aurea_ray(uv + vec2(q_px.x, 0.0), q_ro2, q_rdx);
    aurea_ray(uv + vec2(0.0, q_px.y), q_ro2, q_rdy);
    vec2 q_dx = en_wrap(en_map(q_rdx) - q_m); vec2 q_dy = en_wrap(en_map(q_rdy) - q_m);
    vec2 q_ru = aurea_uv_from_layer(q_m);
    vec2 q_rdx2 = aurea_uv_from_layer(q_m + q_dx) - q_ru; vec2 q_rdy2 = aurea_uv_from_layer(q_m + q_dy) - q_ru;
    vec4 q_e = en_tex(q_ru, q_rdx2, q_rdy2);
    if (useLayerAlpha > 0.5) return q_e;
    vec4 q_s = aurea_unpremultiply(q_e);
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
    if (q_m == 0) return vec4(q_lc, 1.0);
    if (q_m == 1) return vec4(q_s.rgb * q_lc, q_s.a);
    if (q_m == 2) return vec4(q_s.rgb + q_lc * q_s.a, q_s.a);
    return q_s * clamp(cc_lum(q_lc), 0.0, 1.0);
}
"""


def traced(slug, name, desc, params, body):
    return fx(slug, name, "Perspective", desc, params + light_params(), G().final(body + SHADE), margin=600)


EFFECTS = [
    traced("cylinder", "CC Cylinder",
           "Wraps the layer around a 3D cylinder (Radius in % of the layer width; about 32 wraps it once). Ray "
           "traced through a perspective camera with 8 sub-rays per pixel for clean silhouettes, layer edges and "
           "seam, texture filtered with the exact anisotropic footprint; Full shows the inside through the "
           "transparent parts, Outside / Inside one side only. GGX lighting with the AE light controls.",
           [F("radius", "Radius (%)", 30, 1, 400), PT("position", "Position", (0.5, 0.5)),
            F("positionZ", "Position Z", 0, -5000, 5000), A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0),
            A("rotationZ", "Rotation Z", 0), E("renderMode", "Render", ["Full", "Outside", "Inside"])],
           CYL),
    traced("sphere", "CC Sphere",
           "Maps the layer onto a 3D sphere (equirectangular, Radius in % of the smaller side) at the Offset "
           "position. Ray traced with 8 sub-rays per pixel and the exact texture footprint (anisotropic towards the "
           "rim and the poles, wrap-corrected at the seam); Full shows the inside through transparent parts. GGX "
           "lighting with the AE light controls.",
           [A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0), A("rotationZ", "Rotation Z", 0),
            F("radius", "Radius (%)", 90, 1, 400), PT("offset", "Offset", (0.5, 0.5)),
            E("renderMode", "Render", ["Full", "Outside", "Inside"])],
           SPH),
    fx("environment", "CC Environment", "Perspective",
       "Shows an environment map as seen through the scene camera: equirectangular (Spherical) or angular light "
       "probe, with a horizontal offset. The map is sampled with the exact footprint of each pixel's ray "
       "(wrap-corrected at the seam, anisotropic at the poles), so it stays sharp and alias-free while the camera "
       "moves.",
       [LI("environment", "Environment"), E("mapping", "Mapping", ["Spherical", "Probe"]),
        A("horizontalOffset", "Horizontal Offset", 0), B("useLayerAlpha", "Use Layer Alpha", False)],
       G().final(ENV), kind="shader3d",
       notes="Apply to a composition-size solid. Without an environment layer the effect uses its own layer as the map."),
    fx("spotlight", "CC Spotlight", "Perspective",
       "A physical spot light: the source hangs Height (% of the layer) above the From point and aims at To. "
       "Illumination falls off with the inverse square of the distance and the cosine of the incidence (1.0 at "
       "the target), inside a cone with a soft edge. Light only, Light x Source, Light + Source or Light in Alpha.",
       [PT("fromPoint", "From", (0.25, 0.2)), PT("toPoint", "To", (0.55, 0.6)),
        F("height", "Height", 30, 1, 200), A("coneAngle", "Cone Angle", 25), F("edgeSoftness", "Edge Softness", 50, 0, 100),
        C("color", "Color", "#FFFFFF"), F("intensity", "Intensity", 100, 0, 400),
        E("renderMode", "Render", ["Light", "Light * Source", "Light + Source", "Light in Alpha"], 1)],
       G().final(SPOT)),
]
