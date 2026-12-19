#!/usr/bin/env python3
"""Rebuild Mettle Mantra subset A (claude-src/mx_all) in place.

Plugins: chrome-spheres, circular-waves, escher-droste, globe-preview,
graphix, hyperbolix, magnifying-glass, meridian-waves, mirrors, mobius-raw.
Research: docs/research/claude_mx_mantra_a.md. Original Mantra controls first
(Frame Layout / Interpolate / Point of Interest / effect controls /
Distribution at the bottom), extensions next, generic finishing last.
Own maths and presets throughout.
"""
import json
import re
from pathlib import Path

from other_b_common import F, I, B, E, C, P, A, COMMON_PARAMS, SHARED, preset as pr

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "mx_all"
VERSION = "2.0.0"
CATEGORY = "Mettle Mantra"

FRAME_OPTS = ["360 Mono", "360 Stereo Over / Under", "360 Stereo Side by Side",
              "Rectilinear (Flat)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY_OPTS = ["Fast (1x AA)", "Medium (2x AA)", "High (4x AA)", "Ultra (4x AA)"]
DIST_OPTS = ["Fibonacci", "Circle", "Tetrahedron", "Cube", "Octahedron",
             "Dodecahedron", "Icosahedron", "Grid"]
BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten",
              "Multiply"]


def head(poi_default=(0.5, 0.5)):
    return [
        E("frameLayout", "Frame Layout", FRAME_OPTS, 0),
        F("flatFov", "Flat Field of View (deg)", 90, 10, 170),
        E("edgeMode", "Flat Edges", EDGE_OPTS, 0),
        F("interpolate", "Interpolate (%)", 100, 0, 100),
        P("poiPoint", "Point of Interest", list(poi_default)),
    ]


def dist(dist_type=0, instances=1, latitude=0, max_instances=24):
    return [
        E("distType", "Distribution Type", DIST_OPTS, dist_type),
        I("instances", "Number of Instances", instances, 1, max_instances),
        F("distLatitude", "Distribution Latitude", latitude, -100, 100),
        A("distRotation", "Distribution Rotation"),
        F("distScale", "Instance Scale (%)", 100, 10, 400),
        F("incScale", "Incremental Scale (%)", 0, -90, 200),
        F("distRandom", "Distribution Random (%)", 0, 0, 100),
    ]


def tail():
    return [
        A("tiltX", "Tilt (X)"),
        A("panY", "Pan (Y)"),
        A("rollZ", "Roll (Z)"),
        F("sampleBlur", "Sample Blur (px)", 0, 0, 100),
        F("sharpen", "Sharpen (%)", 15, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 1),
        I("seed", "Random Seed", 1, 0, 9999),
    ]


# ---------------------------------------------------------------- GLSL core
CORE = r"""
// ---- Mantra spherical core (own maths) ----
// Directions: unit vectors, +z = centre of frame, +y = up. Equirectangular
// u = longitude, v = latitude. Stereo layouts split the layer into eyes.
const float MN_PI = 3.14159265;
const float MN_TAU = 6.28318531;
int mn_fmt() { return int(frameLayout + 0.5); }
vec2 mn_eye_local(vec2 q_uv, out int q_eye) {
    vec2 q_l = aurea_layer_uv(q_uv);
    int q_f = mn_fmt();
    q_eye = 0;
    if (q_f == 1) {
        q_eye = q_l.y >= 0.5 ? 1 : 0;
        return vec2(q_l.x, fract(q_l.y * 2.0));
    }
    if (q_f == 2) {
        q_eye = q_l.x >= 0.5 ? 1 : 0;
        return vec2(fract(q_l.x * 2.0), q_l.y);
    }
    return q_l;
}
vec2 mn_uneye(vec2 q_e, int q_eye) {
    int q_f = mn_fmt();
    vec2 q_l = q_e;
    if (q_f == 1) q_l = vec2(q_e.x, (q_e.y + float(q_eye)) * 0.5);
    else if (q_f == 2) q_l = vec2((q_e.x + float(q_eye)) * 0.5, q_e.y);
    return aurea_uv_from_layer(q_l);
}
float mn_aspect() {
    vec2 q_s = max(aurea.layer.xy, vec2(1.0));
    int q_f = mn_fmt();
    if (q_f == 1) return q_s.x / max(q_s.y * 0.5, 1.0);
    if (q_f == 2) return (q_s.x * 0.5) / q_s.y;
    return q_s.x / q_s.y;
}
vec3 mn_lonlat(float q_lon, float q_lat) {
    return vec3(cos(q_lat) * sin(q_lon), sin(q_lat), cos(q_lat) * cos(q_lon));
}
vec3 mn_dir_uv(vec2 q_uv, out int q_eye) {
    vec2 q_e = mn_eye_local(q_uv, q_eye);
    if (mn_fmt() == 3) {
        float q_t = tan(radians(clamp(flatFov, 10.0, 170.0)) * 0.5);
        vec2 q_p = vec2((q_e.x - 0.5) * 2.0 * q_t,
                        (0.5 - q_e.y) * 2.0 * q_t / mn_aspect());
        return normalize(vec3(q_p, 1.0));
    }
    return mn_lonlat((q_e.x - 0.5) * MN_TAU, (0.5 - q_e.y) * MN_PI);
}
vec2 mn_uv_dir(vec3 q_d, int q_eye, out bool q_ok) {
    q_ok = true;
    vec2 q_e;
    if (mn_fmt() == 3) {
        if (q_d.z <= 0.0001) { q_ok = false; return vec2(0.5); }
        float q_t = tan(radians(clamp(flatFov, 10.0, 170.0)) * 0.5);
        q_e = vec2(q_d.x / q_d.z / (2.0 * q_t) + 0.5,
                   0.5 - q_d.y / q_d.z / (2.0 * q_t) * mn_aspect());
    } else {
        float q_lon = atan(q_d.x, q_d.z);
        float q_lat = asin(clamp(q_d.y, -1.0, 1.0));
        q_e = vec2(q_lon / MN_TAU + 0.5, 0.5 - q_lat / MN_PI);
    }
    return mn_uneye(q_e, q_eye);
}
vec3 mn_rotx(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_v.x, q_c * q_v.y - q_s * q_v.z, q_s * q_v.y + q_c * q_v.z);
}
vec3 mn_roty(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_v.x + q_s * q_v.z, q_v.y, -q_s * q_v.x + q_c * q_v.z);
}
vec3 mn_rotz(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y, q_v.z);
}
vec3 mn_rot_axis(vec3 q_v, vec3 q_axis, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return q_v * q_c + cross(q_axis, q_v) * q_s
         + q_axis * dot(q_axis, q_v) * (1.0 - q_c);
}
// Tilt (X) / Pan (Y) / Roll (Z): rotates the footage, not the effect shapes.
vec3 mn_src_rot(vec3 q_d) {
    return mn_roty(mn_rotx(mn_rotz(q_d, rollZ), tiltX), panY);
}
vec3 mn_view_rot(vec3 q_d, float q_yaw, float q_pitch, float q_roll) {
    return mn_roty(mn_rotx(mn_rotz(q_d, q_roll), q_pitch), q_yaw);
}
vec3 mn_poi() {
    int q_eye;
    return mn_dir_uv(poiPoint, q_eye);
}
mat3 mn_basis(vec3 q_c) {
    vec3 q_up = abs(q_c.y) > 0.92 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
    vec3 q_x = normalize(cross(q_up, q_c));
    vec3 q_y = cross(q_c, q_x);
    return mat3(q_x, q_y, q_c);
}
vec3 mn_to_local(vec3 q_d, vec3 q_c) { return transpose(mn_basis(q_c)) * q_d; }
vec3 mn_from_local(vec3 q_v, vec3 q_c) { return mn_basis(q_c) * q_v; }
float mn_angle(vec3 q_a, vec3 q_b) {
    return acos(clamp(dot(q_a, q_b), -1.0, 1.0));
}
vec3 mn_slerp(vec3 q_a, vec3 q_b, float q_t) {
    float q_th = mn_angle(q_a, q_b);
    if (q_th < 0.0001) return q_a;
    float q_s = sin(q_th);
    return (q_a * sin((1.0 - q_t) * q_th) + q_b * sin(q_t * q_th)) / q_s;
}
// Tangent at q_d pointing toward q_c.
vec3 mn_tangent(vec3 q_d, vec3 q_c) {
    vec3 q_t = q_c - q_d * dot(q_d, q_c);
    float q_l = length(q_t);
    if (q_l < 0.0001) {
        vec3 q_up = abs(q_d.y) > 0.92 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
        return normalize(cross(q_up, q_d));
    }
    return q_t / q_l;
}
vec2 mn_cmul(vec2 q_a, vec2 q_b) {
    return vec2(q_a.x * q_b.x - q_a.y * q_b.y, q_a.x * q_b.y + q_a.y * q_b.x);
}
vec2 mn_cdiv(vec2 q_a, vec2 q_b) {
    float q_d = max(dot(q_b, q_b), 1e-20);
    return vec2(q_a.x * q_b.x + q_a.y * q_b.y,
                q_a.y * q_b.x - q_a.x * q_b.y) / q_d;
}
vec2 mn_csqrt(vec2 q_a) {
    float q_r = length(q_a);
    float q_u = sqrt(max((q_r + q_a.x) * 0.5, 0.0));
    float q_v = sqrt(max((q_r - q_a.x) * 0.5, 0.0));
    if (q_a.y < 0.0) q_v = -q_v;
    return vec2(q_u, q_v);
}
// Stereographic: local direction (centre +z) <-> plane (centre 0, rim r=1
// at 90 degrees, antipode at infinity).
vec2 mn_stereo(vec3 q_l) { return q_l.xy / max(1.0 + q_l.z, 0.0001); }
vec3 mn_unstereo(vec2 q_w) {
    float q_r2 = dot(q_w, q_w);
    return vec3(2.0 * q_w, 1.0 - q_r2) / (1.0 + q_r2);
}
float mn_wave(float q_x, float q_shape) {
    int q_s = int(floor(q_shape + 0.5));
    float q_sn = sin(q_x);
    if (q_s == 1) return asin(clamp(q_sn, -1.0, 1.0)) * 0.63662;
    if (q_s == 2) return tanh(2.2 * q_sn);
    if (q_s == 3) return fract(q_x / MN_TAU) * 2.0 - 1.0;
    return q_sn;
}
float mn_wave_deriv(float q_x, float q_shape) {
    int q_s = int(floor(q_shape + 0.5));
    float q_cs = cos(q_x);
    if (q_s == 1) return sign(q_cs) * 0.63662;
    if (q_s == 2) { float q_t = tanh(2.2 * sin(q_x)); return 2.2 * q_cs * (1.0 - q_t * q_t); }
    if (q_s == 3) return 0.31831;
    return q_cs;
}
vec4 mn_fetch(vec2 q_uv, float q_blur) {
    vec4 q_sharp = textureLod(aurea_source, q_uv, 0.0);
    vec4 q_soft = textureLod(fxa, q_uv, 0.0);
    vec4 q_c = mix(q_sharp, q_soft, clamp(q_blur, 0.0, 1.0));
    q_c.rgb += (q_sharp.rgb - q_soft.rgb) * (sharpen * 0.004)
             * (1.0 - clamp(q_blur, 0.0, 1.0));
    return q_c;
}
// Sample the panorama in direction q_d (footage rotation applied).
// q_blur 0 = sharp source, 1 = blurred intermediate pass.
vec4 mn_sample(vec3 q_d, int q_eye, float q_blur) {
    vec3 q_s = mn_src_rot(normalize(q_d));
    if (mn_fmt() == 3 && q_s.z <= 0.0001) {
        int q_em = int(floor(edgeMode + 0.5));
        if (q_em == 0) return vec4(0.0);
        q_s.z = abs(q_s.z) + 0.02;
        q_s = normalize(q_s);
    }
    bool q_ok;
    vec2 q_uv = mn_uv_dir(q_s, q_eye, q_ok);
    if (!q_ok) return vec4(0.0);
    int q_eye2;
    vec2 q_e = mn_eye_local(q_uv, q_eye2);
    if (mn_fmt() == 3) {
        int q_em = int(floor(edgeMode + 0.5));
        if (q_em == 0) {
            vec2 q_ins = min(q_e, 1.0 - q_e);
            float q_cov = clamp(min(q_ins.x, q_ins.y) * 256.0 + 0.5, 0.0, 1.0);
            if (q_cov <= 0.0) return vec4(0.0);
            return mn_fetch(mn_uneye(clamp(q_e, 0.001, 0.999), q_eye), q_blur) * q_cov;
        }
        if (q_em == 1) q_e = clamp(q_e, 0.001, 0.999);
        else if (q_em == 2) q_e = fract(q_e);
        else q_e = 1.0 - abs(mod(q_e, 2.0) - 1.0);
        return mn_fetch(mn_uneye(q_e, q_eye), q_blur);
    }
    q_e = vec2(fract(q_e.x), clamp(q_e.y, 0.001, 0.999));
    return mn_fetch(mn_uneye(q_e, q_eye), q_blur);
}
vec4 mn_interp(vec4 q_eff, vec2 q_uv) {
    float q_t = clamp(interpolate * 0.01, 0.0, 1.0);
    if (q_t >= 0.999) return q_eff;
    return mix(fx_src(q_uv), q_eff, q_t);
}
float mn_blend_map(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
float mn_grid_line(float q_ang, float q_spacing_deg, float q_width) {
    float q_s = max(radians(q_spacing_deg), 0.01);
    float q_d = abs(fract(q_ang / q_s + 0.5) - 0.5) * q_s;
    return 1.0 - smoothstep(q_width * 0.5, q_width, q_d);
}
"""

CORE_DIST = r"""
// ---- Distribution (documented Mantra system) ----
int mn_dist_count() {
    int q_t = int(floor(distType + 0.5));
    if (q_t == 2) return 4;
    if (q_t == 3) return 8;
    if (q_t == 4) return 6;
    if (q_t == 5) return 20;
    if (q_t == 6) return 12;
    return int(clamp(floor(instances + 0.5), 1.0, 32.0));
}
vec3 mn_poly_vertex(int q_i, int q_t) {
    float q_phi = 1.618034;
    float q_fi = float(q_i);
    if (q_t == 2) {  // tetrahedron
        float q_sx = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sy = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        return normalize(vec3(q_sx, q_sy, q_sx * q_sy));
    }
    if (q_t == 3) {  // cube
        float q_sx = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sy = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sz = mod(floor(q_fi * 0.25), 2.0) < 1.0 ? 1.0 : -1.0;
        return normalize(vec3(q_sx, q_sy, q_sz));
    }
    if (q_t == 4) {  // octahedron
        vec3 q_v = vec3(0.0);
        int q_axis = q_i / 2;
        float q_sign = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        if (q_axis == 0) q_v.x = q_sign;
        else if (q_axis == 1) q_v.y = q_sign;
        else q_v.z = q_sign;
        return q_v;
    }
    if (q_t == 6) {  // icosahedron: cyclic (0, +-1, +-phi)
        int q_g = q_i / 4;
        float q_s1 = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_s2 = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        vec3 q_v = vec3(0.0, q_s1, q_s2 * q_phi);
        if (q_g == 1) q_v = vec3(q_s1, q_s2 * q_phi, 0.0);
        else if (q_g == 2) q_v = vec3(q_s2 * q_phi, 0.0, q_s1);
        return normalize(q_v);
    }
    // dodecahedron: cube + cyclic (0, +-1/phi, +-phi)
    if (q_i < 8) {
        float q_sx = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sy = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sz = mod(floor(q_fi * 0.25), 2.0) < 1.0 ? 1.0 : -1.0;
        return normalize(vec3(q_sx, q_sy, q_sz));
    }
    int q_j = q_i - 8;
    float q_fj = float(q_j);
    int q_g = q_j / 4;
    float q_s1 = mod(q_fj, 2.0) < 1.0 ? 1.0 : -1.0;
    float q_s2 = mod(floor(q_fj * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
    vec3 q_v = vec3(0.0, q_s1 / q_phi, q_s2 * q_phi);
    if (q_g == 1) q_v = vec3(q_s1 / q_phi, q_s2 * q_phi, 0.0);
    else if (q_g == 2) q_v = vec3(q_s2 * q_phi, 0.0, q_s1 / q_phi);
    return normalize(q_v);
}
// Instance i direction about the Point of Interest; q_scale = size factor.
vec3 mn_instance(int q_i, vec3 q_poi, out float q_scale) {
    int q_t = int(floor(distType + 0.5));
    int q_n = mn_dist_count();
    vec3 q_ld;
    if (q_t == 0) {  // Fibonacci sphere, pole toward Point of Interest
        float q_y = 1.0 - 2.0 * (float(q_i) + 0.5) / float(max(q_n, 1));
        float q_r = sqrt(max(1.0 - q_y * q_y, 0.0));
        float q_phi = float(q_i) * 2.399963 + distRotation;
        q_ld = vec3(q_r * cos(q_phi), q_r * sin(q_phi), q_y);
    } else if (q_t == 1) {  // Circle: Latitude 100 = at POI, -100 = antipode
        float q_theta = radians((100.0 - distLatitude) * 0.9);
        float q_phi = float(q_i) / float(max(q_n, 1)) * MN_TAU + distRotation;
        q_ld = vec3(sin(q_theta) * cos(q_phi), sin(q_theta) * sin(q_phi),
                    cos(q_theta));
    } else if (q_t == 7) {  // Grid over the sphere
        float q_side = ceil(sqrt(float(max(q_n, 1))));
        float q_row = floor(float(q_i) / q_side);
        float q_col = mod(float(q_i), q_side);
        float q_theta = (q_row + 0.5) / q_side * MN_PI;
        float q_phi = q_col / q_side * MN_TAU + distRotation;
        q_ld = vec3(sin(q_theta) * cos(q_phi), sin(q_theta) * sin(q_phi),
                    cos(q_theta));
    } else {
        q_ld = mn_poly_vertex(q_i, q_t);
        q_ld = mn_rotz(q_ld, distRotation);
    }
    if (q_t != 1) {
        float q_lat = clamp(distLatitude, -100.0, 100.0) * 0.01;
        vec3 q_target = q_lat >= 0.0 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 0.0, -1.0);
        q_ld = mn_slerp(q_ld, q_target, abs(q_lat));
    }
    float q_rand = clamp(distRandom, 0.0, 100.0) * 0.01;
    vec2 q_h = fx_hash2(vec2(float(q_i) * 17.31 + seed, seed * 0.37 + 3.1));
    if (q_rand > 0.001) {
        q_ld = mn_rotx(q_ld, (q_h.x - 0.5) * q_rand * 1.2);
        q_ld = mn_roty(q_ld, (q_h.y - 0.5) * q_rand * 1.2);
        q_ld = normalize(q_ld);
    }
    float q_frac = q_n > 1 ? float(q_i) / float(q_n - 1) - 0.5 : 0.0;
    q_scale = (distScale * 0.01) * (1.0 + incScale * 0.01 * q_frac)
            * (1.0 + (q_h.x - 0.5) * q_rand);
    return normalize(mn_from_local(q_ld, q_poi));
}
"""

FINISH = r"""
// ---- generic finishing (neutral defaults, last) ----
vec3 mn_sat(vec3 q_c, float q_amt) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_amt), vec3(0.0));
}
vec3 mn_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / MN_TAU);
    return fx_hsv2rgb(q_hsv);
}
vec4 mn_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5) {
        vec4 q_b = fx_bright(textureLod(fxa, q_uv, 0.0),
                             bloomThreshold * 0.01, 0.25);
        q_c.rgb += q_b.rgb * (bloomAmount * 0.01) * 1.6;
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22,
                    1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = mn_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = mn_hue(q_c.rgb, gradeHue);
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * MN_TAU
                        + fx_hash1(seed) * MN_TAU);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        float q_d = length(q_uv - vec2(0.5)) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(q_r, q_r + q_soft, q_d)
                 * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, seed));
        vec3 q_grain = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_grain * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    q_c.rgb += (fx_hash(fx_px(q_uv) + vec2(seed)) - 0.5) * 0.003;
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              mn_blend_map(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) {
    int q_q = int(floor(quality + 0.5));
    int q_samples = q_q == 0 ? 1 : (q_q == 1 ? 2 : 4);
    float q_ang = fx_hash1(seed * 1.7 + 0.3) * MN_TAU;
    vec4 q_sum = vec4(0.0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_samples) break;
        vec2 q_off = vec2(0.0);
        if (q_samples == 2)
            q_off = (q_i == 0 ? vec2(-0.3, -0.3) : vec2(0.3, 0.3));
        else if (q_samples == 4)
            q_off = vec2(mod(float(q_i), 2.0) - 0.5,
                         floor(float(q_i) * 0.5) - 0.5) * 0.7;
        q_sum += mn_effect_main(uv + fx_uv(fx_rot(q_off, q_ang)));
    }
    return mn_finish(q_sum / float(q_samples), uv);
}
"""

# Pass 1: blurred source at quarter scale (roughness / environment / bloom).
PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    int q_q = int(floor(quality + 0.5));
    int q_taps = q_q == 0 ? 16 : (q_q == 1 ? 32 : (q_q == 2 ? 48 : 64));
    float q_radius = max(max(sampleBlur, bloomRadius * 0.6), 10.0);
    return fx_blur_src(uv, q_radius, q_taps);
}
"""


def plug(slug, name, summary, params, presets, body, margin=96, uses_dist=False):
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for preset in presets:
        if not preset["set"]:
            preset["set"] = dict(defaults)
    return dict(slug=slug, name=name, summary=summary, params=all_params,
                presets=presets, body=body, margin=margin, uses_dist=uses_dist)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the Mettle Mantra tool "
          f"\"{p['name']}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Mettle.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da Mettle Mantra para o AUREA, escrito do zero. "
          f"Sem vinculo com a Mettle.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(CATEGORY) <= 32 and len(p["name"]) <= 64
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    bodies = PASS1 + CORE + (CORE_DIST if p["uses_dist"] else "") + p["body"] + FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for preset in p["presets"]:
        assert preset["set"], (p["slug"], preset["name"], "empty preset set")
        for key, val in preset["set"].items():
            assert key in by_id, (p["slug"], preset["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], key)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (p["slug"], key)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def write_plugins(plugins):
    for p in plugins:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
            old.unlink()
        header = (f"// {p['name']} - {{}}\n"
                  f"// Generated by tools/batches/claude_mx_a.py; "
                  f"edit that generator, not this file.\n")
        pass1 = header.format("pass1.frag") + SHARED.rstrip() + "\n" + PASS1.strip() + "\n"
        body = CORE.rstrip() + "\n"
        if p["uses_dist"]:
            body += CORE_DIST.rstrip() + "\n"
        body += p["body"].strip() + "\n" + FINISH.strip() + "\n"
        pass2 = header.format("pass2.frag") + SHARED.rstrip() + "\n" + body
        (folder / "pass1.frag").write_text(pass1, encoding="utf-8")
        (folder / "pass2.frag").write_text(pass2, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.mettle-mantra.{p['slug']}",
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": CATEGORY,
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": [
                {"shader": "pass1.frag", "target": "fxa", "scale": 0.25},
                {"shader": "pass2.frag", "inputs": {"fxa": "fxa"}},
            ],
            "margin": p["margin"],
        }
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, 2 passes, margin {p['margin']}")


# ---------------------------------------------------------------- plugins
PLUGINS = []

# 1. Chrome Spheres -------------------------------------------------------
PLUGINS.append(plug(
    "chrome-spheres", "Mantra Chrome Spheres",
    "Curved chrome mirror spheres floating in the 360 panorama, distributed "
    "by Fibonacci, circle or polyhedron patterns and reflecting the scene.",
    head() + [
        F("sphereSize", "Sphere Size (deg)", 16, 2, 80),
        F("sphereDistance", "Sphere Distance (x)", 3, 1.2, 10),
        E("material", "Material", ["Chrome", "Glass", "Bubble", "Matte Metal"], 0),
        F("reflectivity", "Reflectivity (%)", 100, 0, 200),
        C("tintColor", "Tint Color", "#FFFFFF"),
        F("roughness", "Roughness (%)", 8, 0, 100),
        F("fresnelAmt", "Fresnel (%)", 35, 0, 100),
        F("envLight", "Environment Light (%)", 60, 0, 200),
        F("specularAmt", "Specular (%)", 70, 0, 200),
        F("specularSize", "Specular Size (%)", 18, 1, 100),
        A("lightYaw", "Light Yaw", -35),
        A("lightPitch", "Light Pitch", 35),
        F("shadowAmt", "Shadow (%)", 35, 0, 100),
        F("shadowSoft", "Shadow Softness (%)", 50, 0, 100),
        F("shadowOffset", "Shadow Offset (%)", 12, -50, 50),
        F("rimAmt", "Rim Light (%)", 40, 0, 200),
        C("rimColor", "Rim Color", "#BFD9FF"),
        F("ior", "Glass IOR", 1.45, 1, 2.5),
        F("dispersion", "Dispersion (%)", 20, 0, 100),
        F("filmThickness", "Bubble Film (%)", 50, 0, 100),
        I("bounces", "Inter-Reflections", 1, 0, 2),
        F("sphereOpacity", "Sphere Opacity (%)", 100, 0, 100),
    ] + dist(0, 9, 0, 24) + tail(),
    [
        pr("Default"),
        pr("Single Hero Sphere", distType=1, instances=1, distLatitude=100,
           sphereSize=26, roughness=3),
        pr("Chrome Ring", distType=1, instances=8, distLatitude=45,
           sphereSize=13),
        pr("Fibonacci Swarm", instances=18, sphereSize=10, incScale=60),
        pr("Icosahedron Cluster", distType=6, sphereSize=15, distLatitude=20),
        pr("Glass Orbs", material=1, roughness=2, dispersion=55, sphereSize=18),
        pr("Soap Bubbles", material=2, sphereSize=15, filmThickness=80,
           instances=14, shadowAmt=10),
        pr("Brushed Steel", material=3, roughness=55, reflectivity=70),
        pr("Gold Spheres", tintColor="#FFC766", roughness=14, envLight=90),
        pr("Mirror Hall", distType=3, sphereSize=24, bounces=2, roughness=0),
        pr("Tiny Planets", instances=24, sphereSize=7, sphereDistance=5),
        pr("Neon Rim", rimAmt=160, rimColor="#66E0FF", specularAmt=120,
           gradeSaturation=130),
        pr("Dark Chrome", tintColor="#8A93A3", reflectivity=80, envLight=25,
           gradeContrast=120),
        pr("Close Encounter", distType=1, instances=3, distLatitude=70,
           sphereSize=30, sphereDistance=1.8, bounces=2),
    ],
    r"""
vec3 cs_light_dir() {
    return mn_lonlat(lightYaw, lightPitch);
}
// Nearest sphere hit along ray q_o + t*q_d. Returns t or -1.
float cs_hit(vec3 q_o, vec3 q_d, vec3 q_poi, int q_skip,
             out vec3 q_n, out vec3 q_c, out float q_r) {
    float q_best = -1.0;
    q_n = vec3(0.0, 0.0, 1.0); q_c = vec3(0.0); q_r = 0.0;
    int q_count = mn_dist_count();
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_count || q_i == q_skip) continue;
        float q_scale;
        vec3 q_dir = mn_instance(q_i, q_poi, q_scale);
        float q_dist = sphereDistance;
        float q_rad = min(q_dist * sin(radians(clamp(sphereSize * q_scale, 0.5, 85.0))),
                          q_dist * 0.96);
        vec3 q_ctr = q_dir * q_dist;
        vec3 q_oc = q_o - q_ctr;
        float q_b = dot(q_oc, q_d);
        float q_cc = dot(q_oc, q_oc) - q_rad * q_rad;
        float q_disc = q_b * q_b - q_cc;
        if (q_disc < 0.0) continue;
        float q_t = -q_b - sqrt(q_disc);
        if (q_t <= 0.001) continue;
        if (q_best < 0.0 || q_t < q_best) {
            q_best = q_t;
            q_c = q_ctr;
            q_r = q_rad;
            q_n = normalize(q_o + q_d * q_t - q_ctr);
        }
    }
    return q_best;
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec4 q_bg = mn_sample(q_d, q_eye, 0.0);
    // Soft contact shadow: darkening near each sphere silhouette.
    float q_shadow = 0.0;
    if (shadowAmt > 0.5) {
        int q_count = mn_dist_count();
        vec3 q_ld = cs_light_dir();
        for (int q_i = 0; q_i < 32; ++q_i) {
            if (q_i >= q_count) continue;
            float q_scale;
            vec3 q_dir = mn_instance(q_i, q_poi, q_scale);
            vec3 q_off = mn_slerp(q_dir,
                normalize(q_dir - q_ld * dot(q_dir, q_ld) + vec3(0.0001)),
                clamp(shadowOffset * 0.01, -0.5, 0.5) * 0.6);
            float q_th = mn_angle(q_d, q_off);
            float q_app = radians(clamp(sphereSize * q_scale, 0.5, 85.0));
            float q_soft = q_app * (0.4 + shadowSoft * 0.02);
            q_shadow = max(q_shadow,
                1.0 - smoothstep(q_app, q_app + q_soft, q_th));
        }
        q_bg.rgb *= 1.0 - q_shadow * shadowAmt * 0.01 * 0.7;
    }
    vec3 q_n; vec3 q_ctr; float q_rad;
    float q_t = cs_hit(vec3(0.0), q_d, q_poi, -1, q_n, q_ctr, q_rad);
    if (q_t < 0.0) return mn_interp(q_bg, uv);
    vec3 q_hit = q_d * q_t;
    int q_mat = int(floor(material + 0.5));
    float q_blur = roughness * 0.0085;
    float q_fres = pow(1.0 - clamp(dot(-q_d, q_n), 0.0, 1.0), 3.0);
    vec3 q_refl = reflect(q_d, q_n);
    vec4 q_env = mn_sample(q_refl, q_eye, q_blur);
    vec3 q_col = q_env.rgb * tintColor.rgb * (reflectivity * 0.01);
    // Inter-reflections between spheres.
    vec3 q_ray_o = q_hit + q_n * 0.001;
    vec3 q_ray_d = q_refl;
    float q_bounce_mix = 0.0;
    for (int q_bi = 0; q_bi < 2; ++q_bi) {
        if (q_bi >= int(floor(bounces + 0.5))) break;
        vec3 q_n2; vec3 q_c2; float q_r2;
        float q_t2 = cs_hit(q_ray_o, q_ray_d, q_poi, -1, q_n2, q_c2, q_r2);
        if (q_t2 < 0.0) break;
        vec3 q_refl2 = reflect(q_ray_d, q_n2);
        vec4 q_env2 = mn_sample(q_refl2, q_eye, q_blur);
        q_col = mix(q_col, q_env2.rgb * tintColor.rgb, 0.45);
        q_bounce_mix += 0.45;
        q_ray_o = q_ray_o + q_ray_d * q_t2 + q_n2 * 0.001;
        q_ray_d = q_refl2;
    }
    float q_alpha = 1.0;
    if (q_mat == 1) {  // glass: refract through, fresnel reflection on top
        vec3 q_refr = refract(q_d, q_n, 1.0 / max(ior, 1.01));
        if (dot(q_refr, q_refr) < 0.001) q_refr = q_refl;
        vec4 q_through = mn_sample(normalize(q_refr), q_eye, q_blur * 0.5);
        if (dispersion > 0.5) {
            float q_di = dispersion * 0.0006;
            vec3 q_rr = refract(q_d, q_n, 1.0 / max(ior - q_di * 10.0, 1.01));
            vec3 q_rb = refract(q_d, q_n, 1.0 / max(ior + q_di * 10.0, 1.01));
            q_through.r = mn_sample(normalize(q_rr), q_eye, 0.0).r;
            q_through.b = mn_sample(normalize(q_rb), q_eye, 0.0).b;
        }
        float q_fr = 0.04 + 0.96 * q_fres;
        q_col = mix(q_through.rgb * tintColor.rgb, q_col,
                    clamp(q_fr + fresnelAmt * 0.004, 0.0, 1.0));
    } else if (q_mat == 2) {  // bubble: thin-film tint, mostly transparent
        float q_phase = q_fres * (2.0 + filmThickness * 0.08)
                      + dot(q_n, cs_light_dir()) * 1.5;
        vec3 q_film = 0.5 + 0.5 * cos(MN_TAU * (q_phase
                    + vec3(0.0, 0.33, 0.67)));
        q_col = q_col * 0.7 + q_film * (0.25 + q_fres * 0.9);
        q_alpha = clamp(0.18 + q_fres * 0.85, 0.0, 1.0);
    } else if (q_mat == 3) {  // matte metal: blurred env + diffuse wrap
        vec4 q_diff = mn_sample(q_n, q_eye, 0.9);
        float q_wrap = clamp(dot(q_n, cs_light_dir()) * 0.5 + 0.5, 0.0, 1.0);
        q_col = mix(q_diff.rgb * tintColor.rgb * q_wrap, q_col,
                    clamp(reflectivity * 0.005, 0.0, 1.0));
    }
    q_col += mn_sample(q_n, q_eye, 1.0).rgb * (envLight * 0.003)
           * (0.3 + 0.7 * q_fres);
    vec3 q_h = normalize(cs_light_dir() - q_d);
    float q_exp = mix(240.0, 10.0, specularSize * 0.01);
    q_col += vec3(pow(max(dot(q_n, q_h), 0.0), q_exp))
           * (specularAmt * 0.01) * 1.4;
    q_col += rimColor.rgb * q_fres * (rimAmt * 0.01)
           * (0.4 + fresnelAmt * 0.01);
    float q_op = clamp(sphereOpacity * 0.01, 0.0, 1.0) * q_alpha;
    vec4 q_out = vec4(mix(q_bg.rgb, q_col, q_op),
                      mix(q_bg.a, max(q_bg.a, 1.0), q_op));
    return mn_interp(q_out, uv);
}
""", uses_dist=True))

# 2. Circular Waves -------------------------------------------------------
PLUGINS.append(plug(
    "circular-waves", "Mantra Circular Waves",
    "Capillary circular waves rippling across the 360 sphere from one or "
    "more distributed sources, with displacement and glass-like shading.",
    head() + [
        F("wavelength", "Wavelength (deg)", 28, 4, 180),
        F("amplitude", "Amplitude (%)", 55, 0, 200),
        F("frequency", "Frequency (Hz)", 1.2, 0, 10),
        F("decay", "Decay (%)", 35, 0, 100),
        F("displacement", "Displacement (%)", 60, 0, 200),
        A("phaseOffset", "Phase"),
        E("waveDirection", "Wave Direction",
          ["Outward", "Inward", "Standing"], 0),
        E("waveShape", "Wave Shape",
          ["Sine", "Triangle", "Sharp", "Sawtooth"], 0),
        F("harmonicAmt", "Harmonic (%)", 25, 0, 100),
        F("harmonicRatio", "Harmonic Ratio (x)", 2, 1, 6),
        F("waveRadius", "Wave Radius (deg)", 150, 10, 180),
        F("waveStart", "Wave Start (deg)", 0, 0, 90),
        E("interference", "Interference", ["Add", "Maximum", "Average"], 0),
        F("shadingAmt", "Shading (%)", 45, 0, 200),
        F("highlightAmt", "Highlight (%)", 35, 0, 200),
        C("highlightColor", "Highlight Color", "#DFF4FF"),
        F("causticAmt", "Caustics (%)", 25, 0, 200),
        F("chromaAmt", "Chromatic Aberration (%)", 12, 0, 100),
        F("refraction", "Refraction (%)", 40, 0, 200),
        F("decayPower", "Decay Power", 1, 0.2, 4),
    ] + dist(1, 1, 100, 16) + tail(),
    [
        pr("Default"),
        pr("Gentle Pond", amplitude=30, wavelength=45, frequency=0.6,
           displacement=35),
        pr("Glass Ripples", instances=6, distLatitude=55, amplitude=70,
           shadingAmt=90, highlightAmt=80),
        pr("Rain Drops", distType=0, instances=12, wavelength=16,
           amplitude=45, frequency=2.4, decay=65),
        pr("Tsunami Ring", wavelength=70, amplitude=110, displacement=120,
           frequency=0.4),
        pr("Standing Wave", waveDirection=2, frequency=1.8, amplitude=80),
        pr("Inward Vortex", waveDirection=1, amplitude=85, causticAmt=70),
        pr("Sharp Crests", waveShape=2, harmonicAmt=55, highlightAmt=90),
        pr("Sawtooth Surf", waveShape=3, amplitude=65, chromaAmt=35),
        pr("Circle of Sources", instances=8, distLatitude=40, wavelength=22,
           interference=1),
        pr("Slow Dream", frequency=0.25, amplitude=90, displacement=95,
           gradeSaturation=125),
        pr("Micro Ripples", wavelength=8, amplitude=35, frequency=3.5,
           decay=20),
        pr("Caustic Pool", causticAmt=130, highlightColor="#FFF2CC",
           shadingAmt=70),
        pr("Antipode Echo", distLatitude=-60, instances=4, amplitude=75,
           waveRadius=180),
    ],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    float q_k = MN_TAU / max(radians(wavelength), 0.02);
    float q_omega = frequency * MN_TAU;
    int q_dir_mode = int(floor(waveDirection + 0.5));
    int q_inter = int(floor(interference + 0.5));
    float q_h = 0.0;
    float q_slope = 0.0;
    vec3 q_tan_sum = vec3(0.0);
    int q_count = mn_dist_count();
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_count) break;
        float q_scale;
        vec3 q_src = mn_instance(q_i, q_poi, q_scale);
        float q_theta = mn_angle(q_d, q_src);
        float q_env = exp(-pow(q_theta * decay * 0.045, decayPower));
        q_env *= smoothstep(radians(waveStart), radians(waveStart) + 0.15,
                            q_theta);
        q_env *= 1.0 - smoothstep(radians(waveRadius) * 0.75,
                                  radians(waveRadius), q_theta);
        float q_phase = q_k * q_theta + phaseOffset;
        if (q_dir_mode == 0) q_phase -= aurea.time.x * q_omega;
        else if (q_dir_mode == 1) q_phase += aurea.time.x * q_omega;
        else q_phase -= sin(aurea.time.x * q_omega) * 1.5;
        float q_amp = amplitude * 0.01 * q_scale;
        float q_w = mn_wave(q_phase, waveShape)
                  + harmonicAmt * 0.01
                  * mn_wave(q_phase * harmonicRatio + 1.3, waveShape);
        float q_dw = mn_wave_deriv(q_phase, waveShape)
                   + harmonicAmt * 0.01 * harmonicRatio
                   * mn_wave_deriv(q_phase * harmonicRatio + 1.3, waveShape);
        float q_here = q_amp * q_w * q_env;
        float q_slope_here = q_amp * q_dw * q_k * q_env * 0.12;
        vec3 q_tan = mn_tangent(q_d, q_src);
        if (q_inter == 1) {
            if (abs(q_here) > abs(q_h)) {
                q_h = q_here; q_slope = q_slope_here;
                q_tan_sum = q_tan * q_slope_here;
            }
        } else {
            q_h += q_here;
            q_slope += q_slope_here;
            q_tan_sum += q_tan * q_slope_here;
        }
    }
    if (q_inter == 2 && q_count > 1) {
        q_h /= float(q_count);
        q_slope /= float(q_count);
        q_tan_sum /= float(q_count);
    }
    vec3 q_shift = q_tan_sum * (displacement * 0.01) * 0.35;
    vec3 q_tan_dir = length(q_tan_sum) > 0.0001
        ? normalize(q_tan_sum) : mn_tangent(q_d, q_poi);
    q_shift -= q_tan_dir * q_h * (refraction * 0.01) * 0.08;
    vec3 q_sample_dir = normalize(q_d + q_shift);
    vec4 q_col;
    if (chromaAmt > 0.5) {
        float q_ca = chromaAmt * 0.00045 * (0.4 + abs(q_slope));
        q_col = mn_sample(q_sample_dir, q_eye, 0.0);
        q_col.r = mn_sample(normalize(q_sample_dir + q_tan_dir * q_ca),
                            q_eye, 0.0).r;
        q_col.b = mn_sample(normalize(q_sample_dir - q_tan_dir * q_ca),
                            q_eye, 0.0).b;
    } else {
        q_col = mn_sample(q_sample_dir, q_eye, 0.0);
    }
    q_col.rgb *= 1.0 + clamp(q_slope, -1.5, 1.5) * shadingAmt * 0.006;
    float q_crest = pow(clamp(q_h * 1.6, 0.0, 1.0), 2.0);
    q_col.rgb += highlightColor.rgb * q_crest * highlightAmt * 0.008;
    float q_caustic = pow(clamp(0.5 + q_slope * 0.9, 0.0, 1.0), 6.0);
    q_col.rgb += highlightColor.rgb * q_caustic * causticAmt * 0.006;
    return mn_interp(q_col, uv);
}
""", uses_dist=True))

# 3. Escher Droste --------------------------------------------------------
PLUGINS.append(plug(
    "escher-droste", "Mantra Escher Droste",
    "Infinite Droste recursion of the 360 frame, optionally twisted into an "
    "Escher spiral, with zoom factor, twirl and feathered seams.",
    head() + [
        E("drosteMode", "Mode", ["Droste", "Escher", "Combined"], 2),
        F("zoomFactor", "Zoom Factor (x)", 2.2, 1.05, 8),
        B("twirl", "Twirl", True),
        F("twirlAmt", "Twirl Amount (%)", 55, -200, 200),
        F("combinedBlend", "Combined Blend (%)", 50, 0, 100),
        I("strands", "Spiral Strands", 1, 1, 6),
        E("featherMode", "Feather Mode", ["Cross Dissolve", "Interpolation"], 0),
        F("featherAmt", "Feather (%)", 35, 0, 100),
        A("spiralRotation", "Rotation"),
        F("rotationSpeed", "Rotation Speed (deg/s)", 0, -180, 180),
        F("zoomSpeed", "Zoom Speed (levels/s)", 0, -2, 2),
        F("innerRadius", "Inner Radius (deg)", 4, 0, 60),
        F("outerRadius", "Outer Radius (deg)", 165, 20, 180),
        E("outsideMode", "Outside Recursion",
          ["Continue Recursion", "Original", "Transparent"], 0),
        B("mirrorAlternate", "Mirror Alternate Levels", False),
        F("centerScale", "Centre Scale (%)", 100, 10, 400),
        I("recursionLevels", "Recursion Levels", 12, 1, 24),
        F("levelTintAmt", "Level Tint (%)", 0, 0, 100),
        C("levelTintColor", "Level Tint Color", "#FFE9C9"),
        F("alternateShade", "Alternate Shade (%)", 0, 0, 100),
        F("huePerLevel", "Hue Per Level (deg)", 0, -180, 180),
        F("seamGlow", "Seam Glow (%)", 0, 0, 200),
        C("seamColor", "Seam Color", "#FFFFFF"),
        F("poleSoft", "Pole Softness (%)", 30, 0, 100),
    ] + tail(),
    [
        pr("Default"),
        pr("Pure Droste", drosteMode=0, twirl=False, zoomFactor=2.6),
        pr("Escher Spiral", drosteMode=1, twirlAmt=85, zoomFactor=3.2),
        pr("Endless Zoom", zoomSpeed=0.35, rotationSpeed=12),
        pr("Reverse Crawl", zoomSpeed=-0.3, twirlAmt=-70),
        pr("Tight Recursion", zoomFactor=1.45, featherAmt=55),
        pr("Grand Spiral", zoomFactor=5, twirlAmt=40, centerScale=70),
        pr("Double Strands", strands=2, twirlAmt=65),
        pr("Triple Helix", strands=3, zoomFactor=2.8, seamGlow=45),
        pr("Mirror Levels", mirrorAlternate=True, alternateShade=35),
        pr("Golden Levels", levelTintAmt=55, huePerLevel=18,
           alternateShade=22),
        pr("Soft Feather", featherMode=1, featherAmt=80, zoomFactor=2),
        pr("Planet Droste", poiPoint=[0.5, 0.92], zoomFactor=2.4,
           twirlAmt=75),
        pr("Seamless Rings", twirl=False, drosteMode=0, featherAmt=70,
           zoomSpeed=0.2),
    ],
    r"""
vec4 ed_sample_level(vec3 q_local, int q_eye, vec3 q_poi, float q_u_off,
                     out float q_level, out float q_frac) {
    vec2 q_z = mn_stereo(q_local) * (centerScale * 0.01);
    float q_r = max(length(q_z), 1e-6);
    float q_phi = atan(q_z.y, q_z.x) * float(max(strands, 1));
    float q_L = log(max(zoomFactor, 1.02));
    float q_u = log(q_r) + q_u_off;
    float q_level_f = floor(q_u / q_L);
    q_level = clamp(q_level_f, -float(recursionLevels),
                    float(recursionLevels));
    q_frac = fract(q_u / q_L);
    float q_alpha = 0.0;
    if (twirl > 0.5) {
        q_alpha = radians(twirlAmt * 1.8);
        int q_mode = int(floor(drosteMode + 0.5));
        if (q_mode == 0) q_alpha = 0.0;
        else if (q_mode == 2) q_alpha *= combinedBlend * 0.01;
    }
    float q_phi2 = q_phi - q_alpha * (q_u / q_L)
                 + spiralRotation + radians(rotationSpeed) * aurea.time.x;
    if (mirrorAlternate > 0.5 && mod(q_level, 2.0) > 0.5) q_phi2 = -q_phi2;
    float q_r2 = exp(q_frac * q_L) / max(centerScale * 0.01, 0.01);
    vec2 q_w = vec2(cos(q_phi2), sin(q_phi2)) * q_r2;
    vec3 q_dir = mn_from_local(mn_unstereo(q_w), q_poi);
    vec4 q_col = mn_sample(q_dir, q_eye, 0.0);
    if (alternateShade > 0.5 && mod(q_level, 2.0) > 0.5)
        q_col.rgb *= 1.0 - alternateShade * 0.01;
    if (levelTintAmt > 0.5) {
        float q_t = fract(q_level * 0.5 + 0.5);
        q_col.rgb = mix(q_col.rgb, q_col.rgb * levelTintColor.rgb * 1.6,
                        levelTintAmt * 0.01 * q_t);
    }
    if (abs(huePerLevel) > 0.5) {
        vec3 q_hsv = fx_rgb2hsv(max(q_col.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + q_level * huePerLevel / 360.0);
        q_col.rgb = fx_hsv2rgb(q_hsv);
    }
    return q_col;
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec3 q_local = mn_to_local(q_d, q_poi);
    float q_L = log(max(zoomFactor, 1.02));
    float q_u_off = zoomSpeed * aurea.time.x * q_L;
    float q_level; float q_frac;
    vec4 q_col;
    float q_fw = clamp(featherAmt * 0.01, 0.0, 0.95) * 0.5;
    if (int(floor(featherMode + 0.5)) == 1 && q_fw > 0.001) {
        // Interpolation feather: warp the log radius near the seam.
        vec2 q_z = mn_stereo(q_local) * (centerScale * 0.01);
        float q_u = log(max(length(q_z), 1e-6)) + q_u_off;
        float q_f = fract(q_u / q_L);
        float q_warp = smoothstep(1.0 - q_fw, 1.0, q_f) * q_fw * q_L;
        vec3 q_local2 = q_local;
        float q_theta = acos(clamp(q_local.z, -1.0, 1.0));
        float q_scale = exp(-q_warp);
        vec2 q_z2 = q_z * q_scale;
        q_local2 = mn_unstereo(q_z2 / max(centerScale * 0.01, 0.01));
        q_col = ed_sample_level(q_local2, q_eye, q_poi, q_u_off,
                                q_level, q_frac);
        q_frac = q_f;
    } else {
        q_col = ed_sample_level(q_local, q_eye, q_poi, q_u_off,
                                q_level, q_frac);
        if (q_fw > 0.001 && q_frac > 1.0 - q_fw) {
            float q_l2; float q_f2;
            vec4 q_next = ed_sample_level(q_local, q_eye, q_poi,
                                          q_u_off + q_L, q_l2, q_f2);
            float q_t = smoothstep(1.0 - q_fw, 1.0, q_frac);
            q_col = mix(q_col, q_next, q_t * 0.5);
        }
    }
    if (seamGlow > 0.5) {
        float q_seam = 1.0 - smoothstep(0.0, 0.06,
                         min(q_frac, 1.0 - q_frac));
        q_col.rgb += seamColor.rgb * q_seam * seamGlow * 0.01;
    }
    float q_theta = degrees(mn_angle(q_d, q_poi));
    int q_out = int(floor(outsideMode + 0.5));
    if (q_out != 0) {
        float q_soft = max(poleSoft * 0.2, 0.5);
        float q_inside = smoothstep(innerRadius - q_soft, innerRadius + q_soft,
                                    q_theta)
                       * (1.0 - smoothstep(outerRadius - q_soft,
                                           outerRadius + q_soft, q_theta));
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        if (q_out == 1) q_col = mix(q_orig, q_col, q_inside);
        else q_col = q_col * q_inside;
    }
    return mn_interp(q_col, uv);
}
"""))


# 4. Globe Preview --------------------------------------------------------
PLUGINS.append(plug(
    "globe-preview", "Mantra Globe Preview",
    "Preview the 360 frame wrapped on a globe: outside sphere, interior HMD "
    "view and first-person view with wireframe, horizon and seam markers.",
    head() + [
        E("viewMode", "View Mode",
          ["Outside Globe", "Inside (HMD POV)", "First Person",
           "Rectilinear", "Fisheye", "Little Planet", "Mirror Ball",
           "Equirectangular"], 0),
        F("globeSize", "Globe Size (%)", 78, 10, 150),
        P("globeCenter", "Globe Centre", [0.5, 0.5]),
        A("viewYaw", "View Yaw"),
        A("viewPitch", "View Pitch"),
        A("viewRoll", "View Roll"),
        F("viewFov", "View Field of View (deg)", 75, 20, 160),
        F("autoRotate", "Auto Rotate (deg/s)", 8, -180, 180),
        B("wireframe", "Wireframe Overlay", True),
        F("wireOpacity", "Wireframe Opacity (%)", 35, 0, 100),
        C("wireColor", "Wireframe Color", "#FFFFFF"),
        F("wireSpacing", "Wireframe Spacing (deg)", 15, 5, 90),
        B("horizonLine", "Horizon Line", True),
        B("seamMarker", "Seam Marker", True),
        B("poleMarkers", "Pole Markers", False),
        F("globeLighting", "Globe Lighting (%)", 45, 0, 100),
        A("globeLightYaw", "Light Yaw", -35),
        A("globeLightPitch", "Light Pitch", 40),
        F("globeRimAmt", "Rim Light (%)", 35, 0, 200),
        C("globeRimColor", "Rim Color", "#9FD0FF"),
        E("backgroundMode", "Background",
          ["Gradient", "Solid", "Transparent", "Blurred Source"], 0),
        C("bgColor", "Background Color", "#101820"),
        C("bgColor2", "Background Color 2", "#2A3A4A"),
        F("floorReflection", "Floor Reflection (%)", 0, 0, 100),
        F("globeShadow", "Globe Shadow (%)", 35, 0, 100),
        B("cubemapOverlay", "Cubemap Overlay", False),
    ] + tail(),
    [
        pr("Default"),
        pr("HMD Interior", viewMode=1, viewFov=90, wireOpacity=20),
        pr("First Person Zoom", viewMode=2, viewFov=55, autoRotate=0),
        pr("Studio Globe", globeSize=62, backgroundMode=1, bgColor="#05070A",
           globeLighting=70),
        pr("Wireframe Globe", wireOpacity=85, wireSpacing=10,
           gradeSaturation=60),
        pr("Cubemap Check", cubemapOverlay=True, wireSpacing=90,
           seamMarker=True),
        pr("Little Planet", viewMode=5, viewPitch=-80, autoRotate=14),
        pr("Mirror Ball", viewMode=6, globeSize=85, globeRimAmt=80),
        pr("Fisheye Preview", viewMode=4, viewFov=180 - 20),
        pr("Rectilinear Frame", viewMode=3, viewFov=70, wireframe=False),
        pr("Equirect Check", viewMode=7, seamMarker=True, horizonLine=True,
           autoRotate=0),
        pr("Floating Globe", floorReflection=55, globeShadow=60,
           globeCenter=[0.5, 0.42]),
        pr("Transparent Globe", backgroundMode=2, globeSize=90),
        pr("Blurred Backdrop", backgroundMode=3, globeSize=70,
           globeLighting=30),
    ],
    r"""
vec4 gp_overlay(vec4 q_col, vec3 q_dir) {
    float q_lon = atan(q_dir.x, q_dir.z);
    float q_lat = asin(clamp(q_dir.y, -1.0, 1.0));
    float q_line = 0.0;
    if (wireframe > 0.5) {
        float q_w = 0.012;
        q_line = max(q_line, mn_grid_line(q_lon, wireSpacing, q_w)
                           * step(abs(q_lat), 1.45));
        q_line = max(q_line, mn_grid_line(q_lat, wireSpacing, q_w));
    }
    if (cubemapOverlay > 0.5) {
        q_line = max(q_line, mn_grid_line(q_lon, 90.0, 0.02));
        q_line = max(q_line, mn_grid_line(q_lat - MN_PI * 0.25, 90.0, 0.02));
    }
    if (horizonLine > 0.5)
        q_line = max(q_line, 1.0 - smoothstep(0.004, 0.014, abs(q_lat)));
    if (seamMarker > 0.5)
        q_line = max(q_line, 1.0 - smoothstep(0.004, 0.014,
                                              abs(abs(q_lon) - MN_PI)));
    if (poleMarkers > 0.5)
        q_line = max(q_line, smoothstep(0.94, 0.995, abs(q_dir.y)));
    float q_a = q_line * wireOpacity * 0.01;
    q_col.rgb = mix(q_col.rgb, wireColor.rgb, q_a);
    return q_col;
}
vec4 gp_background(vec2 q_uv, vec2 q_p) {
    int q_mode = int(floor(backgroundMode + 0.5));
    if (q_mode == 2) return vec4(0.0);
    if (q_mode == 3) {
        vec4 q_b = textureLod(fxa, q_uv, 0.0);
        return vec4(q_b.rgb * 0.75, 1.0);
    }
    if (q_mode == 1) return vec4(bgColor.rgb, 1.0);
    float q_t = clamp(q_p.y * 0.5 + 0.5, 0.0, 1.0);
    float q_vig = 1.0 - clamp(length(q_p) * 0.35, 0.0, 0.5);
    return vec4(mix(bgColor2.rgb, bgColor.rgb, q_t) * q_vig, 1.0);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_out_dir = mn_dir_uv(uv, q_eye);
    int q_eye2;
    vec2 q_e = mn_eye_local(uv, q_eye2);
    float q_aspect = mn_aspect();
    vec2 q_screen = vec2((q_e.x - 0.5) * q_aspect, q_e.y - 0.5);
    vec2 q_ctr = vec2((globeCenter.x - 0.5) * q_aspect, globeCenter.y - 0.5);
    vec2 q_p = q_screen - q_ctr;
    float q_yaw = viewYaw + radians(autoRotate) * aurea.time.x;
    int q_mode = int(floor(viewMode + 0.5));
    vec4 q_col;
    if (q_mode == 0 || q_mode == 6) {
        float q_radius = globeSize * 0.005;
        vec2 q_g = q_p / max(q_radius, 0.01);
        float q_r2 = dot(q_g, q_g);
        q_col = gp_background(uv, q_p);
        // Floor shadow + reflection under the globe.
        float q_floor_y = q_radius * 1.02;
        float q_shadow = exp(-pow((q_p.y - q_floor_y) * 6.0, 2.0))
                       * exp(-pow(q_p.x / max(q_radius, 0.01), 2.0));
        q_col.rgb *= 1.0 - q_shadow * globeShadow * 0.01 * 0.8;
        vec2 q_g_src = q_g;
        float q_refl = 0.0;
        if (q_r2 > 1.0 && floorReflection > 0.5 && q_p.y > q_floor_y) {
            vec2 q_mirror_p = vec2(q_p.x, 2.0 * q_floor_y - q_p.y);
            q_g_src = q_mirror_p / max(q_radius, 0.01);
            if (dot(q_g_src, q_g_src) <= 1.0) {
                q_r2 = dot(q_g_src, q_g_src);
                q_refl = floorReflection * 0.01
                       * exp(-(q_p.y - q_floor_y) * 3.0);
            }
        }
        if (q_r2 <= 1.0) {
            float q_z = sqrt(1.0 - q_r2);
            vec3 q_n = vec3(q_g_src.x, -q_g_src.y, q_z);
            vec3 q_sample_n = q_mode == 6
                ? normalize(reflect(vec3(0.0, 0.0, -1.0), q_n))
                : vec3(-q_n.x, q_n.y, q_n.z);
            vec3 q_dir = mn_view_rot(q_sample_n, q_yaw, viewPitch, viewRoll);
            vec4 q_globe = mn_sample(q_dir, q_eye, 0.0);
            q_globe = gp_overlay(q_globe, q_dir);
            vec3 q_light = mn_lonlat(globeLightYaw, globeLightPitch);
            float q_diff = clamp(dot(q_n, q_light) * 0.5 + 0.5, 0.0, 1.0);
            q_globe.rgb *= mix(1.0, 0.35 + 0.85 * q_diff,
                               globeLighting * 0.01);
            float q_fres = pow(1.0 - q_z, 3.0);
            q_globe.rgb += globeRimColor.rgb * q_fres
                         * globeRimAmt * 0.01 * 0.7;
            float q_edge = smoothstep(1.0, 0.985, sqrt(q_r2));
            if (q_refl > 0.001) {
                q_col.rgb = mix(q_col.rgb, q_globe.rgb * 0.8, q_refl);
                q_col.a = max(q_col.a, q_refl);
            } else {
                q_col = vec4(mix(q_col.rgb, q_globe.rgb, q_edge),
                             mix(q_col.a, 1.0, q_edge));
            }
        }
        return mn_interp(q_col, uv);
    }
    // Interior / projection views.
    vec3 q_dir;
    float q_fov = radians(clamp(viewFov, 20.0, 160.0));
    vec2 q_sp = vec2(q_screen.x, -q_screen.y) * 2.0;
    if (q_mode == 7) {
        q_dir = q_out_dir;
    } else if (q_mode == 5) {  // little planet: stereographic
        vec2 q_w = q_sp * 0.9;
        q_dir = mn_unstereo(q_w);
        q_dir = mn_view_rot(q_dir, q_yaw, viewPitch, viewRoll);
    } else if (q_mode == 4) {  // equidistant fisheye
        float q_r = length(q_sp);
        float q_theta = q_r * q_fov * 0.5;
        vec2 q_az = q_r > 0.0001 ? q_sp / q_r : vec2(0.0, 1.0);
        q_dir = vec3(q_az * sin(q_theta), cos(q_theta));
        q_dir = mn_view_rot(q_dir, q_yaw, viewPitch, viewRoll);
    } else {  // HMD / first person / rectilinear
        float q_t = tan(q_fov * 0.5);
        q_dir = normalize(vec3(q_sp.x * q_t, q_sp.y * q_t, 1.0));
        q_dir = mn_view_rot(q_dir, q_yaw, viewPitch, viewRoll);
    }
    q_col = mn_sample(q_dir, q_eye, 0.0);
    q_col = gp_overlay(q_col, q_dir);
    if (q_mode == 2) {  // first person: circular mask + centre reticle
        float q_r = length(q_screen * vec2(1.0, 1.0));
        float q_mask = smoothstep(0.52, 0.48, q_r);
        vec4 q_bg = gp_background(uv, q_p);
        q_col = vec4(mix(q_bg.rgb, q_col.rgb, q_mask),
                     mix(q_bg.a, 1.0, q_mask));
        float q_ret = (1.0 - smoothstep(0.0015, 0.004, abs(q_screen.x)))
                    * step(abs(q_screen.y), 0.035)
                    + (1.0 - smoothstep(0.0015, 0.004, abs(q_screen.y)))
                    * step(abs(q_screen.x), 0.035);
        q_col.rgb = mix(q_col.rgb, wireColor.rgb,
                        clamp(q_ret, 0.0, 1.0) * wireOpacity * 0.01);
    }
    return mn_interp(q_col, uv);
}
"""))

# 5. Graphix --------------------------------------------------------------
PLUGINS.append(plug(
    "graphix", "Mantra Graphix",
    "Place and distribute a projected graphic or text layer across the 360 "
    "sphere, with environment light, material, blending and extrusion.",
    head() + [
        {"id": "projectedLayer", "type": "layerImage",
         "label": "Projected Layer"},
        F("graphicWidth", "Graphic Width (deg)", 60, 5, 200),
        F("graphicHeight", "Graphic Height (deg)", 32, 3, 160),
        F("graphicDistance", "Graphic Distance (x)", 3, 1.2, 10),
        A("graphicRotX", "Rotation X"),
        A("graphicRotY", "Rotation Y"),
        A("graphicRotZ", "Rotation Z"),
        F("graphicOpacity", "Graphic Opacity (%)", 100, 0, 100),
        E("graphicBlend", "Blending Mode",
          BLEND_OPTS + ["Stencil", "Cutout"], 0),
        B("envLightOn", "Environment Light", True),
        F("envLightAmt", "Environment Light (%)", 55, 0, 200),
        F("reflectivity", "Reflectivity (%)", 35, 0, 100),
        E("graphicMaterial", "Material",
          ["Matte", "Glossy", "Metal", "Glass", "Emissive"], 1),
        F("graphicRoughness", "Roughness (%)", 35, 0, 100),
        F("metalness", "Metalness (%)", 20, 0, 100),
        C("graphicTint", "Tint Color", "#FFFFFF"),
        F("extrusionDepth", "Extrusion Depth (%)", 18, 0, 100),
        F("bevelAmt", "Bevel (%)", 35, 0, 100),
        C("sideColor", "Extrusion Side Color", "#222831"),
        F("graphicShadow", "Shadow (%)", 30, 0, 100),
        F("graphicShadowOff", "Shadow Offset (%)", 10, -50, 50),
        F("graphicGlow", "Glow (%)", 0, 0, 200),
        C("graphicGlowColor", "Glow Color", "#FFD9A0"),
        E("fallbackMode", "No Layer Fallback",
          ["Source Centre", "Procedural Card", "Transparent"], 1),
        F("cropZoom", "Layer Crop Zoom (%)", 100, 25, 400),
    ] + dist(1, 4, 55, 12) + tail(),
    [
        pr("Default"),
        pr("Subtitles x4", distLatitude=35, graphicWidth=70,
           graphicHeight=18, fallbackMode=1),
        pr("Single Logo", instances=1, distLatitude=100, graphicWidth=45,
           graphicHeight=45),
        pr("Fibonacci Logos", distType=0, instances=10, graphicWidth=34,
           graphicHeight=34),
        pr("Extruded Title", extrusionDepth=70, bevelAmt=60,
           graphicMaterial=2, metalness=75, reflectivity=65),
        pr("Glass Panel", graphicMaterial=3, reflectivity=70,
           graphicOpacity=75, envLightAmt=90),
        pr("Emissive Sign", graphicMaterial=4, graphicGlow=90,
           gradeSaturation=130),
        pr("Matte Card", graphicMaterial=0, envLightAmt=35, graphicRoughness=80,
           extrusionDepth=0),
        pr("Icosahedron Ads", distType=6, graphicWidth=30,
           graphicHeight=30),
        pr("Tilted Billboard", graphicRotX=-18, graphicRotY=24,
           graphicRotZ=8, instances=3, distLatitude=65),
        pr("Stencil Mask", graphicBlend=7, graphicWidth=90,
           graphicHeight=60),
        pr("Cutout Window", graphicBlend=8, graphicWidth=80,
           graphicHeight=55),
        pr("Additive Hologram", graphicBlend=1, graphicOpacity=70,
           graphicGlow=60, graphicTint="#BFE8FF"),
        pr("Grid Wall", distType=7, instances=9, graphicWidth=36,
           graphicHeight=24, distLatitude=25),
    ],
    r"""
vec4 gx_graphic(vec2 q_guv) {
    if (q_guv.x < 0.0 || q_guv.x > 1.0 || q_guv.y < 0.0 || q_guv.y > 1.0)
        return vec4(0.0);
    if (projectedLayer_connected) {
        vec2 q_cuv = (q_guv - 0.5) / max(cropZoom * 0.01, 0.05) + 0.5;
        if (q_cuv.x < 0.0 || q_cuv.x > 1.0 || q_cuv.y < 0.0 || q_cuv.y > 1.0)
            return vec4(0.0);
        return textureLod(projectedLayer, q_cuv, 0.0);
    }
    int q_fb = int(floor(fallbackMode + 0.5));
    if (q_fb == 2) return vec4(0.0);
    if (q_fb == 0) {
        vec2 q_cuv = vec2(0.5) + (q_guv - 0.5) * 0.45
                   / max(cropZoom * 0.01, 0.05);
        vec4 q_c = textureLod(aurea_source, clamp(q_cuv, 0.001, 0.999), 0.0);
        vec2 q_edge = min(q_guv, 1.0 - q_guv);
        q_c.a *= smoothstep(0.0, 0.03, min(q_edge.x, q_edge.y));
        return q_c;
    }
    // Procedural subtitle-style card (placeholder until a layer is chosen).
    vec2 q_c = abs(q_guv - 0.5) * 2.0;
    float q_card = 1.0 - smoothstep(0.92, 0.98, max(q_c.x, q_c.y));
    vec3 q_rgb = vec3(0.04, 0.05, 0.07);
    float q_bar1 = step(abs(q_guv.y - 0.42), 0.055)
                 * step(abs(q_guv.x - 0.5), 0.34);
    float q_bar2 = step(abs(q_guv.y - 0.62), 0.045)
                 * step(abs(q_guv.x - 0.5), 0.26);
    float q_dot = smoothstep(0.09, 0.07, length(q_guv - vec2(0.5, 0.24)));
    q_rgb = mix(q_rgb, vec3(0.9), max(max(q_bar1, q_bar2), q_dot));
    return vec4(q_rgb * q_card, q_card * 0.92);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec4 q_bg = mn_sample(q_d, q_eye, 0.0);
    vec4 q_out = q_bg;
    int q_blend = int(floor(graphicBlend + 0.5));
    int q_mat = int(floor(graphicMaterial + 0.5));
    int q_count = mn_dist_count();
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_count) break;
        float q_scale;
        vec3 q_cdir = mn_instance(q_i, q_poi, q_scale);
        vec3 q_ctr = q_cdir * graphicDistance;
        mat3 q_basis = mn_basis(q_cdir);
        vec3 q_ex = q_basis[0]; vec3 q_ey = q_basis[1]; vec3 q_ez = q_basis[2];
        q_ey = mn_rot_axis(q_ey, q_ex, graphicRotX);
        q_ez = mn_rot_axis(q_ez, q_ex, graphicRotX);
        q_ex = mn_rot_axis(q_ex, q_ey, graphicRotY);
        q_ez = mn_rot_axis(q_ez, q_ey, graphicRotY);
        q_ex = mn_rot_axis(q_ex, q_ez, graphicRotZ);
        q_ey = mn_rot_axis(q_ey, q_ez, graphicRotZ);
        float q_denom = dot(q_d, q_ez);
        if (abs(q_denom) < 0.0001) continue;
        float q_t = dot(q_ctr, q_ez) / q_denom;
        if (q_t <= 0.001) continue;
        vec3 q_p = q_d * q_t - q_ctr;
        float q_w = 2.0 * graphicDistance
                  * tan(radians(clamp(graphicWidth * q_scale, 2.0, 170.0)) * 0.5);
        float q_h = 2.0 * graphicDistance
                  * tan(radians(clamp(graphicHeight * q_scale, 2.0, 170.0)) * 0.5);
        vec2 q_guv = vec2(dot(q_p, q_ex) / q_w + 0.5,
                          0.5 - dot(q_p, q_ey) / q_h);
        vec2 q_expand = vec2(0.22);
        if (q_guv.x < -q_expand.x || q_guv.x > 1.0 + q_expand.x ||
            q_guv.y < -q_expand.y || q_guv.y > 1.0 + q_expand.y) continue;
        // Shadow from the graphic silhouette, offset on the background.
        if (graphicShadow > 0.5) {
            vec2 q_suv = q_guv - vec2(graphicShadowOff * 0.002,
                                      -graphicShadowOff * 0.0012);
            float q_sa = gx_graphic(q_suv).a;
            q_out.rgb *= 1.0 - q_sa * graphicShadow * 0.01 * 0.65;
        }
        vec4 q_g = gx_graphic(q_guv);
        vec4 q_g_straight = fx_straight(q_g);
        // Extruded side: silhouette visible behind the front face.
        float q_side = 0.0;
        if (extrusionDepth > 0.5) {
            vec2 q_step = vec2(0.012, -0.008) * (extrusionDepth * 0.04);
            for (int q_k = 1; q_k <= 3; ++q_k) {
                float q_a = gx_graphic(q_guv + q_step * float(q_k)).a;
                q_side = max(q_side, q_a * (1.0 - float(q_k) * 0.18));
            }
            q_side *= 1.0 - q_g.a;
        }
        if (q_g.a < 0.004 && q_side < 0.004 && graphicGlow < 0.5) continue;
        vec3 q_col = q_g_straight.rgb * graphicTint.rgb;
        if (envLightOn > 0.5) {
            vec4 q_env = mn_sample(q_ez, q_eye, 0.9);
            float q_diff = clamp(dot(q_ez, -q_d) * 0.5 + 0.5, 0.0, 1.0);
            q_col *= mix(vec3(1.0),
                         vec3(0.45) + q_env.rgb * 1.4 * q_diff,
                         envLightAmt * 0.01 * 0.7);
        }
        vec3 q_refl_dir = reflect(q_d, q_ez);
        vec4 q_refl = mn_sample(q_refl_dir, q_eye,
                                graphicRoughness * 0.008);
        float q_refl_amt = reflectivity * 0.01;
        if (q_mat == 0) q_refl_amt *= 0.25;
        else if (q_mat == 2) q_refl_amt = max(q_refl_amt, metalness * 0.01);
        else if (q_mat == 3) q_refl_amt = max(q_refl_amt, 0.65);
        q_col = mix(q_col, q_refl.rgb * graphicTint.rgb,
                    clamp(q_refl_amt * (0.35 + 0.65 * metalness * 0.01
                                        + (q_mat == 3 ? 0.5 : 0.0)),
                          0.0, 0.92));
        if (q_mat == 4) q_col *= 1.7;
        if (bevelAmt > 0.5 && q_g.a > 0.004) {
            float q_bev = gx_graphic(q_guv + vec2(0.008, 0.0)).a
                        + gx_graphic(q_guv - vec2(0.008, 0.0)).a
                        + gx_graphic(q_guv + vec2(0.0, 0.008)).a
                        + gx_graphic(q_guv - vec2(0.0, 0.008)).a;
            float q_edge = clamp(1.0 - q_bev * 0.25, 0.0, 1.0)
                         * step(0.05, q_g.a);
            q_col += vec3(q_edge) * bevelAmt * 0.01 * 0.55;
        }
        float q_alpha = clamp(q_g.a * graphicOpacity * 0.01, 0.0, 1.0);
        if (q_side > 0.004) {
            vec3 q_side_col = sideColor.rgb
                * (0.6 + 0.4 * clamp(dot(q_ez, -q_d), 0.0, 1.0));
            float q_sa = clamp(q_side * graphicOpacity * 0.01, 0.0, 1.0);
            q_out = vec4(mix(q_out.rgb, q_side_col, q_sa),
                         max(q_out.a, q_sa));
        }
        if (graphicGlow > 0.5) {
            float q_glow_a = gx_graphic(q_guv).a;
            q_out.rgb += graphicGlowColor.rgb * q_glow_a
                       * graphicGlow * 0.01 * 0.35;
        }
        if (q_blend == 7) {  // stencil: background only inside graphic
            q_out = vec4(q_bg.rgb, q_bg.a * q_alpha);
        } else if (q_blend == 8) {  // cutout: hole where graphic is
            q_out = vec4(q_out.rgb, q_out.a * (1.0 - q_alpha));
        } else {
            vec3 q_blended = fx_blend(fx_straight(q_out).rgb, q_col,
                                      mn_blend_map(float(q_blend)));
            q_out = vec4(mix(q_out.rgb, q_blended, q_alpha),
                         max(q_out.a, q_alpha));
        }
    }
    return mn_interp(q_out, uv);
}
""", uses_dist=True))

# 6. Hyperbolix -----------------------------------------------------------
PLUGINS.append(plug(
    "hyperbolix", "Mantra Hyperbolix",
    "Hyperbolic tiling kaleidoscope of the 360 frame: Poincare disk tiles, "
    "warp rotation, footage tilt/pan/roll and blending modes.",
    head() + [
        E("tileMode", "Hyperbolic Tile",
          ["Kaleidoscope", "Warp", "Polygon", "Triangle Mirror"], 0),
        I("kaleidoscope", "Kaleidoscope (x)", 7, 3, 12),
        I("vertexOrder", "Vertex Order (q)", 3, 3, 8),
        F("warpAmt", "Warp (%)", 100, 0, 300),
        A("tileRotation", "Tile Rotation"),
        F("evolutionSpeed", "Evolution Speed (deg/s)", 6, -180, 180),
        F("diskSize", "Disk Size (%)", 92, 20, 200),
        F("sourceZoom", "Source Zoom (%)", 100, 20, 400),
        A("sourceRotation", "Source Rotation"),
        F("translateX", "Translate X (%)", 0, -95, 95),
        F("translateY", "Translate Y (%)", 0, -95, 95),
        F("translateSpeed", "Translate Speed (deg/s)", 0, -180, 180),
        E("outsideMode", "Outside Disk",
          ["Continue Disk", "Original", "Transparent", "Mirror Disk"], 0),
        E("tileBlend", "Blending Mode", BLEND_OPTS, 0),
        F("blendAmt", "Blend Amount (%)", 100, 0, 100),
        F("edgeLines", "Edge Lines (%)", 35, 0, 100),
        C("edgeColor", "Edge Color", "#FFFFFF"),
        F("edgeWidth", "Edge Width (%)", 2, 0, 20),
        F("alternateShade", "Alternate Shade (%)", 18, 0, 100),
        C("shadeColor", "Shade Color", "#1A2433"),
        F("rimFade", "Rim Fade (%)", 40, 0, 100),
        I("foldLimit", "Fold Limit", 24, 4, 48),
        F("aaAmt", "Edge Antialias (%)", 50, 0, 100),
        F("huePerTile", "Hue Per Tile (deg)", 0, -180, 180),
        F("tileGlow", "Tile Glow (%)", 0, 0, 200),
    ] + tail(),
    [
        pr("Default"),
        pr("Kaleidoscope x5", kaleidoscope=5),
        pr("Kaleidoscope x7", kaleidoscope=7, vertexOrder=3),
        pr("Warp x3", tileMode=1, kaleidoscope=3, warpAmt=160),
        pr("Heptagon Dream", kaleidoscope=7, vertexOrder=4,
           evolutionSpeed=14),
        pr("Square Infinity", kaleidoscope=4, vertexOrder=5, diskSize=110),
        pr("Triangle Mirror", tileMode=3, kaleidoscope=6, vertexOrder=4),
        pr("Polygon Tiles", tileMode=2, kaleidoscope=5, vertexOrder=4,
           edgeLines=60),
        pr("Dr Strange City", kaleidoscope=6, vertexOrder=4, sourceZoom=70,
           alternateShade=35),
        pr("Slow Evolution", evolutionSpeed=4, translateSpeed=10,
           translateX=35),
        pr("Neon Edges", edgeLines=95, edgeColor="#66E0FF", edgeWidth=5,
           tileGlow=40),
        pr("Soft Blend", tileBlend=2, blendAmt=65, alternateShade=10),
        pr("Disk Planet", outsideMode=2, diskSize=80, rimFade=70),
        pr("Hue Tiles", huePerTile=24, alternateShade=28,
           gradeSaturation=135),
    ],
    r"""
vec2 hx_rot2(vec2 q_z, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec2(q_c * q_z.x - q_s * q_z.y, q_s * q_z.x + q_c * q_z.y);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec3 q_local = mn_to_local(q_d, q_poi);
    vec2 q_z = mn_stereo(q_local) * (diskSize * 0.01);
    float q_r = length(q_z);
    int q_out_mode = int(floor(outsideMode + 0.5));
    float q_outside = smoothstep(0.98, 1.02, q_r);
    if (q_out_mode == 3 && q_r > 1.0) q_z = q_z / max(q_r * q_r, 0.001);
    else if (q_r > 0.999) q_z = q_z / q_r * 0.999;
    q_z = hx_rot2(q_z, tileRotation
                  + radians(evolutionSpeed) * aurea.time.x);
    int q_mode = int(floor(tileMode + 0.5));
    if (q_mode == 1) {  // Warp: twist grows toward the rim
        float q_twist = (warpAmt * 0.01)
                      * log(1.0 / max(1.0 - dot(q_z, q_z), 0.02)) * 0.55;
        q_z = hx_rot2(q_z, q_twist);
    }
    // Hyperbolic translation (disk Mobius map).
    vec2 q_a = vec2(translateX, translateY) * 0.01 * 0.95;
    q_a = hx_rot2(q_a, radians(translateSpeed) * aurea.time.x);
    if (length(q_a) > 0.001) {
        vec2 q_num = q_z + q_a;
        vec2 q_den = vec2(1.0, 0.0) + mn_cmul(vec2(q_a.x, -q_a.y), q_z);
        q_z = mn_cdiv(q_num, q_den);
    }
    float q_p = float(max(kaleidoscope, 3));
    float q_q = float(max(vertexOrder, 3));
    float q_cx = cos(MN_PI / q_q) / max(sin(MN_PI / q_p), 0.05);
    q_cx = max(q_cx, 1.02);
    float q_rad = sqrt(max(q_cx * q_cx - 1.0, 0.001));
    float q_parity = 0.0;
    float q_edge_dist = 1.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= foldLimit) break;
        // Fold angle into the fundamental wedge.
        float q_phi = atan(q_z.y, q_z.x);
        float q_wedge = MN_TAU / q_p;
        float q_folded = mod(q_phi + q_wedge * 0.5, q_wedge) - q_wedge * 0.5;
        // Wedge rotation is a symmetry of the p-gon; tile parity is
        // counted from edge-circle inversions only.
        q_z = hx_rot2(q_z, q_folded - q_phi);
        if (q_mode == 3 && q_z.y < 0.0) {
            q_z.y = -q_z.y;
            q_parity += 1.0;
        }
        vec2 q_dc = q_z - vec2(q_cx, 0.0);
        float q_dc_len = length(q_dc);
        q_edge_dist = abs(q_dc_len - q_rad);
        if (q_dc_len >= q_rad) break;
        // Reflect across the edge circle (inversion).
        q_z = vec2(q_cx, 0.0) + q_dc * (q_rad * q_rad)
            / max(dot(q_dc, q_dc), 1e-8);
        q_parity += 1.0;
        if (length(q_z) > 0.999) q_z = normalize(q_z) * 0.999;
    }
    vec2 q_src_z = hx_rot2(q_z, sourceRotation)
                 * (1.55 / max(sourceZoom * 0.01, 0.05));
    vec3 q_src_dir = mn_from_local(mn_unstereo(q_src_z), q_poi);
    vec4 q_col = mn_sample(q_src_dir, q_eye, 0.0);
    if (alternateShade > 0.5 && mod(q_parity, 2.0) > 0.5) {
        q_col.rgb = mix(q_col.rgb,
                        q_col.rgb * shadeColor.rgb * 2.2,
                        alternateShade * 0.01);
    }
    if (abs(huePerTile) > 0.5) {
        vec3 q_hsv = fx_rgb2hsv(max(q_col.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + q_parity * huePerTile / 360.0);
        q_col.rgb = fx_hsv2rgb(q_hsv);
    }
    float q_metric = clamp(1.0 - q_r * q_r, 0.02, 1.0);
    if (edgeLines > 0.5) {
        float q_w = max(edgeWidth * 0.01, 0.001)
                  * mix(1.0, q_metric, aaAmt * 0.01);
        float q_line = 1.0 - smoothstep(q_w * 0.5, q_w * 1.6, q_edge_dist);
        q_col.rgb = mix(q_col.rgb, edgeColor.rgb,
                        q_line * edgeLines * 0.01);
        q_col.rgb += edgeColor.rgb * q_line * tileGlow * 0.01 * 0.6;
    }
    if (rimFade > 0.5) {
        float q_fade = smoothstep(1.0, 0.72, q_r);
        q_col.rgb *= mix(1.0, 0.35 + 0.65 * q_fade, rimFade * 0.01);
    }
    vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
    if (q_out_mode == 1) q_col = mix(q_col, q_orig, q_outside);
    else if (q_out_mode == 2) q_col = q_col * (1.0 - q_outside);
    vec3 q_blended = fx_blend(fx_straight(q_orig).rgb,
                              fx_straight(q_col).rgb,
                              mn_blend_map(tileBlend));
    float q_ba = clamp(blendAmt * 0.01, 0.0, 1.0);
    q_col = vec4(mix(q_orig.rgb, q_blended, q_ba),
                 mix(q_orig.a, q_col.a, q_ba));
    return mn_interp(q_col, uv);
}
"""))


# 7. Magnifying Glass -----------------------------------------------------
PLUGINS.append(plug(
    "magnifying-glass", "Mantra Magnifying Glass",
    "One or more magnifying glasses of arbitrary size and distribution on "
    "the 360 sphere, with magnifying power, recursion and searchlight mode.",
    head() + [
        F("magnifyPower", "Magnifying Power (x)", 2.2, 0.2, 8),
        F("lensSize", "Lens Size / FOV (deg)", 34, 4, 90),
        E("lensProfile", "Lens Profile",
          ["Flat", "Spherical", "Fisheye", "Soft Edge"], 1),
        I("recursion", "Recursion", 1, 1, 6),
        B("drawBackground", "Draw Background", True),
        F("backgroundBlur", "Background Blur (%)", 0, 0, 100),
        F("backgroundDim", "Background Dim (%)", 0, 0, 100),
        F("backgroundSat", "Background Saturation (%)", 100, 0, 200),
        F("lensFeather", "Lens Feather (%)", 18, 0, 100),
        F("rimWidth", "Rim Width (%)", 6, 0, 40),
        C("rimColor", "Rim Color", "#2A2F36"),
        F("rimOpacity", "Rim Opacity (%)", 70, 0, 100),
        F("shineAmt", "Shine (%)", 45, 0, 200),
        F("shineSize", "Shine Size (%)", 30, 1, 100),
        A("lensLightYaw", "Light Yaw", -35),
        A("lensLightPitch", "Light Pitch", 40),
        F("lensChroma", "Chromatic Aberration (%)", 18, 0, 100),
        F("lensShadow", "Shadow (%)", 30, 0, 100),
        F("lensShadowOff", "Shadow Offset (%)", 10, -50, 50),
        C("lensTint", "Lens Tint", "#FFFFFF"),
        F("lensTintAmt", "Lens Tint (%)", 0, 0, 100),
        F("ringAmt", "Focus Rings (%)", 0, 0, 100),
        C("ringColor", "Focus Ring Color", "#FFFFFF"),
    ] + dist(1, 1, 100, 12) + tail(),
    [
        pr("Default"),
        pr("Searchlight", drawBackground=False, magnifyPower=1.6,
           lensSize=26),
        pr("Focus Pull", backgroundBlur=75, backgroundDim=35,
           backgroundSat=55, magnifyPower=2.8),
        pr("Recursion Zoom", recursion=3, magnifyPower=1.7, ringAmt=45),
        pr("Pixel Hunt", recursion=5, magnifyPower=2.4, lensSize=22),
        pr("Lens Array", distType=0, instances=8, lensSize=20,
           magnifyPower=2),
        pr("Circle of Lenses", instances=6, distLatitude=50, lensSize=24),
        pr("Fisheye Ball", lensProfile=2, magnifyPower=0.55, lensSize=42),
        pr("Minifying Glass", magnifyPower=0.45, lensProfile=0),
        pr("Vintage Loupe", rimWidth=14, rimColor="#6B4A2A", lensTint="#FFE9C4",
           lensTintAmt=35, shineAmt=70),
        pr("Neon Rim Lens", rimColor="#66E0FF", rimOpacity=100, rimWidth=4,
           ringAmt=60, ringColor="#66E0FF"),
        pr("Soft Spotlight", lensProfile=3, lensFeather=65, drawBackground=True,
           backgroundDim=55),
        pr("Chroma Lens", lensChroma=75, magnifyPower=3),
        pr("Antipode Lens", distLatitude=-80, instances=3, lensSize=30),
    ],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec4 q_bg = mn_sample(q_d, q_eye, backgroundBlur * 0.01);
    if (drawBackground > 0.5) {
        vec3 q_bgs = fx_straight(q_bg).rgb;
        float q_l = fx_luma(q_bgs);
        q_bgs = max(mix(vec3(q_l), q_bgs, backgroundSat * 0.01), vec3(0.0));
        q_bg = vec4(q_bgs * (1.0 - backgroundDim * 0.01) * q_bg.a, q_bg.a);
    } else {
        q_bg = vec4(0.0);
    }
    vec4 q_out = q_bg;
    vec3 q_light = mn_lonlat(lensLightYaw, lensLightPitch);
    int q_profile = int(floor(lensProfile + 0.5));
    int q_count = mn_dist_count();
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_count) break;
        float q_scale;
        vec3 q_c = mn_instance(q_i, q_poi, q_scale);
        float q_size = radians(clamp(lensSize * q_scale, 2.0, 95.0));
        float q_theta = mn_angle(q_d, q_c);
        if (lensShadow > 0.5 && drawBackground > 0.5) {
            vec3 q_off = mn_slerp(q_c,
                normalize(q_c - q_light * dot(q_c, q_light) + vec3(0.0001)),
                clamp(lensShadowOff * 0.01, -0.5, 0.5) * 0.5);
            float q_sth = mn_angle(q_d, q_off);
            float q_sh = 1.0 - smoothstep(q_size, q_size * 1.35, q_sth);
            q_out.rgb *= 1.0 - q_sh * lensShadow * 0.01 * 0.6;
        }
        if (q_theta > q_size * 1.25) continue;
        float q_r = clamp(q_theta / q_size, 0.0, 1.25);
        float q_power = pow(max(magnifyPower, 0.05),
                            float(max(recursion, 1)));
        float q_r_src;
        if (q_profile == 0) q_r_src = q_r / q_power;
        else if (q_profile == 1)
            q_r_src = sin(q_r * MN_PI * 0.5) / q_power
                    + q_r * (1.0 - 1.0 / q_power) * 0.25;
        else if (q_profile == 2)
            q_r_src = atan(q_r * 2.2) / atan(2.2) / max(q_power, 0.2);
        else q_r_src = mix(q_r, q_r / q_power,
                           smoothstep(1.0, 0.55, q_r));
        float q_theta_src = q_r_src * q_size;
        vec3 q_src_dir = q_theta > 0.0001
            ? mn_slerp(q_c, q_d, q_theta_src / q_theta) : q_c;
        vec4 q_lens = mn_sample(q_src_dir, q_eye, 0.0);
        if (lensChroma > 0.5) {
            vec3 q_tan = mn_tangent(q_src_dir, q_c);
            float q_ca = lensChroma * 0.00035 * q_r;
            q_lens.r = mn_sample(normalize(q_src_dir + q_tan * q_ca),
                                 q_eye, 0.0).r;
            q_lens.b = mn_sample(normalize(q_src_dir - q_tan * q_ca),
                                 q_eye, 0.0).b;
        }
        if (lensTintAmt > 0.5)
            q_lens.rgb = mix(q_lens.rgb, q_lens.rgb * lensTint.rgb * 1.5,
                             lensTintAmt * 0.01);
        // Spherical cap normal for shine and rim.
        vec3 q_local = mn_to_local(q_d, q_c);
        vec3 q_n = normalize(vec3(q_local.xy * 0.9,
                                  sqrt(max(1.0 - q_r * q_r, 0.02))));
        q_n = mn_from_local(q_n, q_c);
        float q_spec = pow(max(dot(q_n, normalize(q_light - q_d)), 0.0),
                           mix(160.0, 8.0, shineSize * 0.01));
        q_lens.rgb += vec3(q_spec) * shineAmt * 0.01 * 0.8;
        if (ringAmt > 0.5) {
            float q_ring = 1.0 - smoothstep(0.0, 0.035,
                abs(fract(q_r * float(max(recursion, 1)) * 2.0) - 0.5));
            q_lens.rgb = mix(q_lens.rgb, ringColor.rgb,
                             q_ring * ringAmt * 0.01 * 0.7);
        }
        float q_feather = max(lensFeather * 0.01, 0.001);
        float q_mask = 1.0 - smoothstep(1.0 - q_feather, 1.0, q_r);
        float q_rim = smoothstep(1.0 - rimWidth * 0.01, 1.0, q_r)
                    * (1.0 - smoothstep(1.0, 1.04, q_r));
        q_lens.rgb = mix(q_lens.rgb, rimColor.rgb,
                         q_rim * rimOpacity * 0.01);
        float q_alpha = clamp(max(q_mask, q_rim * rimOpacity * 0.01),
                              0.0, 1.0);
        q_out = vec4(mix(q_out.rgb, q_lens.rgb, q_alpha),
                     max(q_out.a, q_alpha * max(q_lens.a, 1.0)));
    }
    return mn_interp(q_out, uv);
}
""", uses_dist=True))

# 8. Meridian Waves -------------------------------------------------------
PLUGINS.append(plug(
    "meridian-waves", "Mantra Meridian Waves",
    "Sinusoidal waves across the lines of longitude on the 360 sphere, "
    "with wavelength, amplitude, frequency, decay and liquid shading.",
    head() + [
        F("wavelength", "Wavelength (deg)", 45, 5, 360),
        F("amplitude", "Amplitude (%)", 55, 0, 200),
        F("frequency", "Frequency (Hz)", 1, 0, 10),
        F("decay", "Decay (%)", 30, 0, 100),
        F("displacement", "Displacement (%)", 70, 0, 200),
        A("phaseOffset", "Phase"),
        F("lonWaveAmt", "Meridian Wave (%)", 100, 0, 200),
        F("latWaveAmt", "Parallel Wave (%)", 45, 0, 200),
        F("harmonicAmt", "Harmonic (%)", 25, 0, 100),
        F("harmonicRatio", "Harmonic Ratio (x)", 2, 1, 6),
        E("waveShape", "Wave Shape",
          ["Sine", "Triangle", "Sharp", "Sawtooth"], 0),
        E("waveDirection", "Wave Direction",
          ["Across Meridians", "Along Meridians", "Both"], 2),
        F("twistAmt", "Twist (%)", 0, -200, 200),
        F("pinchAmt", "Pole Pinch (%)", 0, -100, 100),
        F("equatorFalloff", "Equator Falloff (%)", 0, 0, 100),
        F("poleFalloff", "Pole Falloff (%)", 35, 0, 100),
        F("shadingAmt", "Shading (%)", 40, 0, 200),
        F("highlightAmt", "Highlight (%)", 30, 0, 200),
        C("highlightColor", "Highlight Color", "#DFF4FF"),
        F("chromaAmt", "Chromatic Aberration (%)", 10, 0, 100),
        F("causticAmt", "Caustics (%)", 20, 0, 200),
        F("axisRotationSpeed", "Axis Rotation (deg/s)", 0, -180, 180),
        F("noiseAmt", "Noise (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale (x)", 3, 0.5, 12),
        F("refraction", "Refraction (%)", 35, 0, 200),
    ] + tail(),
    [
        pr("Default"),
        pr("Liquid Chrome", amplitude=95, displacement=120, shadingAmt=110,
           highlightAmt=90, wavelength=60),
        pr("Gentle Swell", amplitude=28, wavelength=90, frequency=0.5),
        pr("Meridian Ribs", wavelength=24, lonWaveAmt=130, latWaveAmt=0,
           waveDirection=0),
        pr("Parallel Bands", latWaveAmt=130, lonWaveAmt=0, waveDirection=1,
           wavelength=36),
        pr("Twisted Globe", twistAmt=120, amplitude=65),
        pr("Pinched Poles", pinchAmt=70, poleFalloff=10, amplitude=80),
        pr("Sharp Waves", waveShape=2, harmonicAmt=60, highlightAmt=85),
        pr("Sawtooth Sea", waveShape=3, amplitude=70, chromaAmt=30),
        pr("Storm Noise", noiseAmt=65, noiseScale=5, amplitude=75,
           frequency=1.8),
        pr("Slow Dream", frequency=0.3, amplitude=90, displacement=110,
           gradeSaturation=125),
        pr("Caustic Meridians", causticAmt=120, shadingAmt=80,
           highlightColor="#FFF2CC"),
        pr("Tilted Axis", poiPoint=[0.72, 0.3], amplitude=80,
           axisRotationSpeed=10),
        pr("Micro Waves", wavelength=12, amplitude=40, frequency=3,
           decay=15),
    ],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec3 q_local = mn_to_local(q_d, q_poi);
    // Spherical coords about the meridian axis (through the Point of
    // Interest): theta from the axis pole, phi around it.
    float q_theta = acos(clamp(q_local.z, -1.0, 1.0));
    float q_phi = atan(q_local.y, q_local.x)
                + radians(axisRotationSpeed) * aurea.time.x;
    float q_k = max(floor(360.0 / max(wavelength, 5.0) + 0.5), 1.0);
    float q_omega = frequency * MN_TAU;
    int q_dir_mode = int(floor(waveDirection + 0.5));
    float q_env = exp(-decay * 0.012 * abs(q_theta - MN_PI * 0.5) * 2.0);
    q_env *= mix(1.0, pow(max(sin(q_theta), 0.0), 1.5), poleFalloff * 0.01);
    q_env *= mix(1.0, exp(-pow((q_theta - MN_PI * 0.5) * 2.2, 2.0)),
                 equatorFalloff * 0.01);
    float q_amp = amplitude * 0.01;
    float q_phase_lon = q_k * q_phi - aurea.time.x * q_omega + phaseOffset;
    float q_phase_lat = q_k * q_theta - aurea.time.x * q_omega * 0.8
                      + phaseOffset;
    float q_h_lon = mn_wave(q_phase_lon, waveShape)
                  + harmonicAmt * 0.01
                  * mn_wave(q_phase_lon * harmonicRatio + 1.1, waveShape);
    float q_h_lat = mn_wave(q_phase_lat, waveShape)
                  + harmonicAmt * 0.01
                  * mn_wave(q_phase_lat * harmonicRatio + 0.7, waveShape);
    float q_d_lon = mn_wave_deriv(q_phase_lon, waveShape);
    float q_d_lat = mn_wave_deriv(q_phase_lat, waveShape);
    float q_lon_amt = (q_dir_mode == 1) ? 0.0 : lonWaveAmt * 0.01;
    float q_lat_amt = (q_dir_mode == 0) ? 0.0 : latWaveAmt * 0.01;
    float q_h = (q_h_lon * q_lon_amt + q_h_lat * q_lat_amt) * q_amp * q_env;
    // Tangent basis in local space: e_theta (along meridian), e_phi (across).
    vec3 q_e_theta = vec3(cos(q_theta) * cos(q_phi - radians(axisRotationSpeed)
                                * aurea.time.x),
                          cos(q_theta) * sin(q_phi - radians(axisRotationSpeed)
                                * aurea.time.x),
                          -sin(q_theta));
    vec3 q_e_phi = vec3(-sin(q_phi - radians(axisRotationSpeed)
                              * aurea.time.x),
                        cos(q_phi - radians(axisRotationSpeed)
                              * aurea.time.x), 0.0);
    vec3 q_shift_local = q_e_theta * (q_h_lon * q_lon_amt)
                       + q_e_phi * (q_h_lat * q_lat_amt);
    q_shift_local *= q_amp * q_env * displacement * 0.01 * 0.22;
    q_shift_local -= q_e_theta * q_h * refraction * 0.01 * 0.05;
    if (noiseAmt > 0.5) {
        float q_n = fx_fbm(q_local.xy * noiseScale
                           + vec2(aurea.time.x * frequency * 0.4), 4);
        q_shift_local += (q_e_theta + q_e_phi) * (q_n - 0.5)
                       * noiseAmt * 0.01 * 0.35;
    }
    vec3 q_local2 = normalize(q_local + q_shift_local);
    // Twist about the axis and pole pinch.
    float q_twist = twistAmt * 0.01 * cos(q_theta) * 0.9;
    q_local2 = mn_rotz(q_local2, q_twist);
    if (abs(pinchAmt) > 0.5) {
        float q_th2 = acos(clamp(q_local2.z, -1.0, 1.0));
        float q_ph2 = atan(q_local2.y, q_local2.x);
        q_th2 = clamp(q_th2 * (1.0 - pinchAmt * 0.004), 0.01, MN_PI - 0.01);
        q_local2 = vec3(sin(q_th2) * cos(q_ph2), sin(q_th2) * sin(q_ph2),
                        cos(q_th2));
    }
    vec3 q_sample_dir = mn_from_local(q_local2, q_poi);
    vec4 q_col;
    if (chromaAmt > 0.5) {
        vec3 q_tan = mn_from_local(q_e_phi, q_poi);
        float q_ca = chromaAmt * 0.0004 * (0.4 + abs(q_h));
        q_col = mn_sample(q_sample_dir, q_eye, 0.0);
        q_col.r = mn_sample(normalize(q_sample_dir + q_tan * q_ca),
                            q_eye, 0.0).r;
        q_col.b = mn_sample(normalize(q_sample_dir - q_tan * q_ca),
                            q_eye, 0.0).b;
    } else {
        q_col = mn_sample(q_sample_dir, q_eye, 0.0);
    }
    float q_slope = (q_d_lon * q_lon_amt + q_d_lat * q_lat_amt)
                  * q_amp * q_env;
    q_col.rgb *= 1.0 + clamp(q_slope, -1.5, 1.5) * shadingAmt * 0.006;
    float q_crest = pow(clamp(q_h * 1.8, 0.0, 1.0), 2.0);
    q_col.rgb += highlightColor.rgb * q_crest * highlightAmt * 0.008;
    float q_caustic = pow(clamp(0.5 + q_slope * 0.9, 0.0, 1.0), 6.0);
    q_col.rgb += highlightColor.rgb * q_caustic * causticAmt * 0.006;
    return mn_interp(q_col, uv);
}
"""))

# 9. Mirrors --------------------------------------------------------------
PLUGINS.append(plug(
    "mirrors", "Mantra Mirrors",
    "Flat mirrors of arbitrary size and distribution inside the 360 sphere, "
    "reflecting the opposite side, with auto-orient and X/Y/Z placement.",
    head() + [
        F("mirrorSize", "Mirror Size (deg)", 30, 4, 90),
        E("mirrorShape", "Mirror Shape",
          ["Circle", "Rectangle", "Hexagon", "Rounded Rectangle"], 0),
        F("mirrorDistance", "Mirror Distance (x)", 3, 1.2, 10),
        B("autoOrient", "Auto-Orient", True),
        F("offsetX", "Move X (%)", 0, -200, 200),
        F("offsetY", "Move Y (%)", 0, -200, 200),
        F("offsetZ", "Move Z (%)", 0, -200, 200),
        A("mirrorTiltX", "Mirror Tilt X"),
        A("mirrorPanY", "Mirror Pan Y"),
        A("mirrorRollZ", "Mirror Roll Z"),
        F("mirrorAspect", "Mirror Aspect (x)", 1, 0.25, 4),
        F("reflectivity", "Reflectivity (%)", 100, 0, 200),
        C("mirrorTint", "Mirror Tint", "#FFFFFF"),
        F("mirrorTintAmt", "Tint (%)", 0, 0, 100),
        F("mirrorOpacity", "Mirror Opacity (%)", 100, 0, 100),
        B("drawBackground", "Draw Background", True),
        F("frameWidth", "Frame Width (%)", 5, 0, 40),
        C("frameColor", "Frame Color", "#2A2F36"),
        F("frameOpacity", "Frame Opacity (%)", 85, 0, 100),
        F("bevelAmt", "Bevel (%)", 35, 0, 100),
        F("mirrorRoughness", "Roughness (%)", 5, 0, 100),
        F("mirrorFresnel", "Fresnel (%)", 25, 0, 100),
        F("mirrorShadow", "Shadow (%)", 30, 0, 100),
        F("mirrorShadowOff", "Shadow Offset (%)", 10, -50, 50),
        F("edgeFeather", "Edge Feather (%)", 8, 0, 100),
    ] + dist(1, 5, 45, 16) + tail(),
    [
        pr("Default"),
        pr("180 Mirror", instances=1, distLatitude=100, mirrorSize=88,
           mirrorDistance=1.4, frameWidth=0),
        pr("Single Mirror", instances=1, distLatitude=100, mirrorSize=36),
        pr("Mirror Ring", instances=8, distLatitude=40, mirrorSize=24),
        pr("Fibonacci Mirrors", distType=0, instances=12, mirrorSize=20),
        pr("Hexagon Tiles", mirrorShape=2, instances=7, distLatitude=55,
           frameWidth=8),
        pr("Vanity Rectangles", mirrorShape=1, mirrorAspect=0.65,
           instances=4, distLatitude=60, frameColor="#8A6B3A"),
        pr("Manual Angle", autoOrient=False, mirrorTiltX=28, mirrorPanY=-20,
           instances=3, distLatitude=70),
        pr("Frosted Mirrors", mirrorRoughness=65, reflectivity=85),
        pr("Gold Mirrors", mirrorTint="#FFC766", mirrorTintAmt=65,
           frameColor="#6B4A2A"),
        pr("Searchlight Mirrors", drawBackground=False, instances=4),
        pr("Icosahedron Mirrors", distType=6, mirrorSize=26),
        pr("Offset Wall", offsetX=45, offsetY=-25, instances=6,
           distLatitude=65),
        pr("Bevelled Panels", mirrorShape=3, bevelAmt=85, frameWidth=10,
           mirrorAspect=1.5),
    ],
    r"""
float mr_shape_sdf(vec2 q_p, float q_shape) {
    int q_s = int(floor(q_shape + 0.5));
    if (q_s == 0) return length(q_p) - 1.0;
    if (q_s == 2) {
        vec2 q_a = abs(q_p);
        return max(dot(q_a, vec2(0.866025, 0.5)), q_a.y) - 0.866025;
    }
    vec2 q_b = q_s == 3 ? vec2(0.82, 0.82) : vec2(1.0, 1.0);
    vec2 q_d = abs(q_p) - q_b;
    float q_r = q_s == 3 ? 0.18 : 0.0;
    return length(max(q_d, vec2(0.0))) + min(max(q_d.x, q_d.y), 0.0) - q_r;
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec4 q_bg = drawBackground > 0.5 ? mn_sample(q_d, q_eye, 0.0) : vec4(0.0);
    vec4 q_out = q_bg;
    int q_count = mn_dist_count();
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_count) break;
        float q_scale;
        vec3 q_cdir = mn_instance(q_i, q_poi, q_scale);
        mat3 q_basis = mn_basis(q_cdir);
        vec3 q_ctr = q_cdir * mirrorDistance
                   + (q_basis[0] * offsetX + q_basis[1] * offsetY
                      + q_basis[2] * offsetZ) * 0.01 * mirrorDistance;
        vec3 q_n = autoOrient > 0.5 ? -normalize(q_ctr) : -q_cdir;
        if (autoOrient < 0.5) {
            q_n = mn_view_rot(q_n, mirrorPanY, mirrorTiltX, mirrorRollZ);
        } else if (abs(mirrorTiltX) + abs(mirrorPanY) + abs(mirrorRollZ)
                   > 0.001) {
            q_n = mn_view_rot(q_n, mirrorPanY, mirrorTiltX, mirrorRollZ);
        }
        q_n = normalize(q_n);
        vec3 q_up = abs(q_n.y) > 0.92 ? vec3(1.0, 0.0, 0.0)
                                      : vec3(0.0, 1.0, 0.0);
        vec3 q_ex = normalize(cross(q_up, -q_n));
        vec3 q_ey = cross(-q_n, q_ex);
        float q_denom = dot(q_d, q_n);
        if (abs(q_denom) < 0.0001) continue;
        float q_t = dot(q_ctr, q_n) / q_denom;
        if (q_t <= 0.001) continue;
        vec3 q_p = q_d * q_t - q_ctr;
        float q_half = mirrorDistance
                     * tan(radians(clamp(mirrorSize * q_scale, 2.0, 88.0)));
        vec2 q_local = vec2(dot(q_p, q_ex) / max(q_half * mirrorAspect, 0.001),
                            dot(q_p, q_ey) / max(q_half, 0.001));
        if (mirrorShadow > 0.5 && drawBackground > 0.5) {
            vec2 q_sp = q_local - vec2(mirrorShadowOff * 0.004,
                                       -mirrorShadowOff * 0.0024);
            float q_ssdf = mr_shape_sdf(q_sp, mirrorShape);
            float q_sh = 1.0 - smoothstep(0.0, 0.35, q_ssdf);
            q_out.rgb *= 1.0 - q_sh * mirrorShadow * 0.01 * 0.55;
        }
        float q_sdf = mr_shape_sdf(q_local, mirrorShape);
        float q_feather = max(edgeFeather * 0.01, 0.002);
        float q_mask = 1.0 - smoothstep(-q_feather, q_feather, q_sdf);
        if (q_mask < 0.004) continue;
        vec3 q_n_use = q_n;
        if (bevelAmt > 0.5) {
            float q_bev = smoothstep(-0.22, 0.0, q_sdf);
            vec2 q_grad = normalize(q_local + vec2(0.0001));
            q_n_use = normalize(q_n + (q_ex * q_grad.x + q_ey * q_grad.y)
                                * q_bev * bevelAmt * 0.01 * 0.45);
        }
        vec3 q_refl = reflect(q_d, q_n_use);
        vec4 q_mirror = mn_sample(q_refl, q_eye, mirrorRoughness * 0.0085);
        q_mirror.rgb *= reflectivity * 0.01;
        if (mirrorTintAmt > 0.5)
            q_mirror.rgb = mix(q_mirror.rgb,
                               q_mirror.rgb * mirrorTint.rgb * 1.5,
                               mirrorTintAmt * 0.01);
        float q_fres = pow(1.0 - clamp(dot(-q_d, q_n), 0.0, 1.0), 3.0);
        q_mirror.rgb *= 1.0 + q_fres * mirrorFresnel * 0.01 * 0.6;
        float q_frame = smoothstep(-frameWidth * 0.01, 0.0, q_sdf)
                      * step(0.001, frameWidth);
        q_mirror.rgb = mix(q_mirror.rgb, frameColor.rgb,
                           q_frame * frameOpacity * 0.01);
        float q_alpha = clamp(q_mask * mirrorOpacity * 0.01, 0.0, 1.0);
        q_out = vec4(mix(q_out.rgb, q_mirror.rgb, q_alpha),
                     max(q_out.a, q_alpha));
    }
    return mn_interp(q_out, uv);
}
""", uses_dist=True))

# 10. Mobius Raw ----------------------------------------------------------
PLUGINS.append(plug(
    "mobius-raw", "Mantra Mobius Raw",
    "Free Mobius transform of the 360 sphere from a complex 2x2 matrix "
    "A, B, C, D (real and imaginary parts), for custom spherical warps.",
    head() + [
        F("aRe", "A (re)", 1.15, -3, 3),
        F("aIm", "A (im)", 0.25, -3, 3),
        F("bRe", "B (re)", 0.35, -3, 3),
        F("bIm", "B (im)", -0.2, -3, 3),
        F("cRe", "C (re)", -0.28, -3, 3),
        F("cIm", "C (im)", 0.18, -3, 3),
        F("dRe", "D (re)", 1, -3, 3),
        F("dIm", "D (im)", 0, -3, 3),
        B("normalizeDet", "Normalize Determinant", True),
        B("inverseTransform", "Inverse Transform", False),
        B("conjugateInput", "Conjugate Input", False),
        F("preScale", "Pre Scale (%)", 100, 10, 400),
        A("preRotation", "Pre Rotation"),
        F("postScale", "Post Scale (%)", 100, 10, 400),
        A("postRotation", "Post Rotation"),
        F("phaseSpeed", "Phase Speed (deg/s)", 0, -180, 180),
        F("zoomSpeed", "Zoom Speed (%/s)", 0, -100, 100),
        F("orbitAmt", "Orbit Amount (%)", 0, 0, 100),
        F("orbitSpeed", "Orbit Speed (Hz)", 0.5, 0, 5),
        F("poleGuard", "Pole Guard (%)", 50, 0, 100),
        F("scaleShade", "Shade By Scale (%)", 25, 0, 100),
        F("gridOverlay", "Grid Overlay (%)", 0, 0, 100),
        C("gridColor", "Grid Color", "#FFFFFF"),
        F("gridSpacing", "Grid Spacing (deg)", 30, 5, 90),
        F("colorShift", "Colour Shift (%)", 0, 0, 100),
        F("blendOriginal", "Blend Original (%)", 0, 0, 100),
    ] + tail(),
    [
        pr("Default"),
        pr("Identity", aRe=1, aIm=0, bRe=0, bIm=0, cRe=0, cIm=0, dRe=1,
           dIm=0),
        pr("Little Planet", aRe=0.35, aIm=0, bRe=0, bIm=0, cRe=0, cIm=0,
           dRe=1, dIm=0, poiPoint=[0.5, 0.9]),
        pr("Tiny Planet", aRe=0.12, aIm=0.05, bRe=0.1, bIm=0, cRe=0,
           cIm=0, dRe=1, dIm=0, poiPoint=[0.5, 0.92]),
        pr("Wormhole", aRe=2.6, aIm=0, bRe=0, bIm=0, cRe=0.4, cIm=0,
           dRe=1, dIm=0),
        pr("Virtual Dolly", aRe=1.7, aIm=0, bRe=0.25, bIm=0.1, cRe=0,
           cIm=0, dRe=1, dIm=0, zoomSpeed=6),
        pr("Spiral Matrix", aRe=0.8, aIm=0.7, bRe=0.2, bIm=-0.3,
           cRe=-0.15, cIm=0.25, dRe=0.9, dIm=-0.2, phaseSpeed=20),
        pr("Inversion", aRe=0, aIm=0, bRe=1, bIm=0, cRe=1, cIm=0, dRe=0,
           dIm=0),
        pr("Parabolic Drift", aRe=1, aIm=0, bRe=0.8, bIm=0.35, cRe=0,
           cIm=0, dRe=1, dIm=0, orbitAmt=40),
        pr("Elliptic Spin", aRe=0.7, aIm=0.7, bRe=0, bIm=0, cRe=0, cIm=0,
           dRe=0.7, dIm=-0.7, phaseSpeed=35),
        pr("Hyperbolic Stretch", aRe=1.9, aIm=0, bRe=0, bIm=0, cRe=0,
           cIm=0, dRe=0.55, dIm=0),
        pr("Grid Check", gridOverlay=70, gridSpacing=15, scaleShade=45),
        pr("Conjugate Mirror", conjugateInput=True, aRe=1.2, aIm=0.4,
           cRe=0.3, cIm=-0.2),
        pr("Inverse World", inverseTransform=True, aRe=1.4, aIm=-0.3,
           bRe=-0.4, bIm=0.2, cRe=0.2, cIm=0.15),
    ],
    r"""
vec2 mb_rot2(vec2 q_z, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec2(q_c * q_z.x - q_s * q_z.y, q_s * q_z.x + q_c * q_z.y);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec3 q_local = mn_to_local(q_d, q_poi);
    vec2 q_z = mn_stereo(q_local);
    if (conjugateInput > 0.5) q_z.y = -q_z.y;
    q_z = mb_rot2(q_z, preRotation) * (preScale * 0.01);
    vec2 q_a = vec2(aRe, aIm);
    vec2 q_b = vec2(bRe, bIm);
    vec2 q_c = vec2(cRe, cIm);
    vec2 q_dd = vec2(dRe, dIm);
    float q_phase = radians(phaseSpeed) * aurea.time.x;
    if (abs(q_phase) > 0.0001) {
        q_b = mb_rot2(q_b, q_phase);
        q_c = mb_rot2(q_c, -q_phase);
    }
    if (orbitAmt > 0.5) {
        float q_oa = aurea.time.x * orbitSpeed * MN_TAU
                   + fx_hash1(seed) * MN_TAU;
        q_b += vec2(cos(q_oa), sin(q_oa)) * orbitAmt * 0.01 * 0.6;
    }
    if (abs(zoomSpeed) > 0.01) {
        float q_zf = exp(zoomSpeed * 0.01 * aurea.time.x * 0.35);
        q_a *= q_zf;
        q_dd /= q_zf;
    }
    if (inverseTransform > 0.5) {
        vec2 q_tmp = q_a; q_a = q_dd; q_dd = q_tmp;
        q_b = -q_b; q_c = -q_c;
    }
    if (normalizeDet > 0.5) {
        vec2 q_det = mn_cmul(q_a, q_dd) - mn_cmul(q_b, q_c);
        vec2 q_sqrt = mn_csqrt(q_det);
        if (length(q_sqrt) > 0.0001) {
            q_a = mn_cdiv(q_a, q_sqrt);
            q_b = mn_cdiv(q_b, q_sqrt);
            q_c = mn_cdiv(q_c, q_sqrt);
            q_dd = mn_cdiv(q_dd, q_sqrt);
        }
    }
    vec2 q_den = mn_cmul(q_c, q_z) + q_dd;
    float q_den_len = length(q_den);
    float q_guard = poleGuard * 0.01 * 0.35;
    if (q_den_len < q_guard && q_den_len > 0.00001)
        q_den *= q_guard / q_den_len;
    vec2 q_w = mn_cdiv(mn_cmul(q_a, q_z) + q_b, q_den);
    // Local scale |dw/dz| for shading.
    vec2 q_det2 = mn_cmul(q_a, q_dd) - mn_cmul(q_b, q_c);
    float q_scale = length(q_det2) / max(dot(q_den, q_den), 1e-8);
    q_w = mb_rot2(q_w, postRotation) * (postScale * 0.01);
    vec3 q_src_local = mn_unstereo(q_w);
    vec3 q_src_dir = mn_from_local(q_src_local, q_poi);
    vec4 q_col = mn_sample(q_src_dir, q_eye, 0.0);
    if (scaleShade > 0.5) {
        float q_shade = clamp(1.0 / (0.55 + 0.45 * sqrt(max(q_scale, 0.001))),
                              0.35, 1.9);
        q_col.rgb *= mix(1.0, q_shade, scaleShade * 0.01);
    }
    if (colorShift > 0.5) {
        vec3 q_hsv = fx_rgb2hsv(max(q_col.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + log(max(q_scale, 0.001)) * 0.08
                        * colorShift * 0.01);
        q_col.rgb = fx_hsv2rgb(q_hsv);
    }
    if (gridOverlay > 0.5) {
        float q_lon = atan(q_src_dir.x, q_src_dir.z);
        float q_lat = asin(clamp(q_src_dir.y, -1.0, 1.0));
        float q_line = max(mn_grid_line(q_lon, gridSpacing, 0.016),
                           mn_grid_line(q_lat, gridSpacing, 0.016));
        q_col.rgb = mix(q_col.rgb, gridColor.rgb,
                        q_line * gridOverlay * 0.01);
    }
    if (blendOriginal > 0.5) {
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        q_col = mix(q_col, q_orig, blendOriginal * 0.01);
    }
    return mn_interp(q_col, uv);
}
"""))

if __name__ == "__main__":
    write_plugins(PLUGINS)
