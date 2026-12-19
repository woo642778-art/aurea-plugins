#!/usr/bin/env python3
"""Rebuild Mettle subset B (claude-src/mx_all) in place.

Plugins: flux, freeform-pro, shapeshifter (shader3d, plain Mettle names)
and Mantra mobius-transform, mobius-twirl, primitivz, repeater, spherify,
stretcher, turbulence. Research: docs/research/claude_mx_b.md.
Original controls first, promo defaults, generic finishing last.
Own maths and presets throughout.
"""
import json
import re
from pathlib import Path

from other_b_common import F, I, B, E, C, P, A, COMMON_PARAMS, SHARED, preset as pr

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "mx_all"
VERSION = "2.0.0"

FRAME_OPTS = ["360 Mono", "360 Stereo Over / Under", "360 Stereo Side by Side",
              "Rectilinear (Flat)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY_OPTS = ["Fast (1x AA)", "Medium (2x AA)", "High (4x AA)", "Ultra (4x AA)"]
DIST_OPTS = ["Fibonacci", "Circle", "Tetrahedron", "Cube", "Octahedron",
             "Dodecahedron", "Icosahedron", "Grid"]
BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten",
              "Multiply"]


def L(i, label, accept):
    return {"id": i, "type": "layer", "label": label, "accept": accept}


def LI(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def head():
    return [
        E("frameLayout", "Frame Layout", FRAME_OPTS, 0),
        F("flatFov", "Flat Field of View (deg)", 90, 10, 170),
        E("edgeMode", "Flat Edges", EDGE_OPTS, 0),
        F("interpolate", "Interpolate (%)", 100, 0, 100),
        P("poiPoint", "Point of Interest", [0.5, 0.5]),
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
# Mantra spherical core (own maths). Directions: unit vectors, +z = centre
# of frame, +y = up. Equirect u = longitude, v = latitude.
CORE = r"""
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
vec3 mn_src_rot(vec3 q_d) {
    return mn_roty(mn_rotx(mn_rotz(q_d, rollZ), tiltX), panY);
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
vec2 mn_cmul(vec2 q_a, vec2 q_b) {
    return vec2(q_a.x * q_b.x - q_a.y * q_b.y, q_a.x * q_b.y + q_a.y * q_b.x);
}
vec2 mn_cdiv(vec2 q_a, vec2 q_b) {
    float q_d = max(dot(q_b, q_b), 1e-20);
    return vec2(q_a.x * q_b.x + q_a.y * q_b.y,
                q_a.y * q_b.x - q_a.x * q_b.y) / q_d;
}
vec2 mn_stereo(vec3 q_l) { return q_l.xy / max(1.0 + q_l.z, 0.0001); }
vec3 mn_unstereo(vec2 q_w) {
    float q_r2 = dot(q_w, q_w);
    return vec3(2.0 * q_w, 1.0 - q_r2) / (1.0 + q_r2);
}
vec4 mn_fetch(vec2 q_uv, float q_blur) {
    vec4 q_sharp = textureLod(aurea_source, q_uv, 0.0);
    vec4 q_soft = textureLod(fxa, q_uv, 0.0);
    float q_b = clamp(q_blur + sampleBlur * 0.01, 0.0, 1.0);
    vec4 q_c = mix(q_sharp, q_soft, q_b);
    q_c.rgb += (q_sharp.rgb - q_soft.rgb) * (sharpen * 0.004) * (1.0 - q_b);
    return q_c;
}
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
"""

CORE_DIST = r"""
int mn_dist_count() {
    int q_t = int(floor(distType + 0.5));
    if (q_t == 2) return 4;
    if (q_t == 3) return 8;
    if (q_t == 4) return 6;
    if (q_t == 5) return 20;
    if (q_t == 6) return 12;
    return int(clamp(floor(instances + 0.5), 1.0, 24.0));
}
vec3 mn_poly_vertex(int q_i, int q_t) {
    float q_phi = 1.618034;
    float q_fi = float(q_i);
    if (q_t == 2) {
        float q_sx = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sy = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        return normalize(vec3(q_sx, q_sy, q_sx * q_sy));
    }
    if (q_t == 3) {
        float q_sx = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sy = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        float q_sz = mod(floor(q_fi * 0.25), 2.0) < 1.0 ? 1.0 : -1.0;
        return normalize(vec3(q_sx, q_sy, q_sz));
    }
    if (q_t == 4) {
        vec3 q_v = vec3(0.0);
        int q_axis = q_i / 2;
        float q_sign = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        if (q_axis == 0) q_v.x = q_sign;
        else if (q_axis == 1) q_v.y = q_sign;
        else q_v.z = q_sign;
        return q_v;
    }
    if (q_t == 6) {
        int q_g = q_i / 4;
        float q_s1 = mod(q_fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float q_s2 = mod(floor(q_fi * 0.5), 2.0) < 1.0 ? 1.0 : -1.0;
        vec3 q_v = vec3(0.0, q_s1, q_s2 * q_phi);
        if (q_g == 1) q_v = vec3(q_s1, q_s2 * q_phi, 0.0);
        else if (q_g == 2) q_v = vec3(q_s2 * q_phi, 0.0, q_s1);
        return normalize(q_v);
    }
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
vec3 mn_instance(int q_i, vec3 q_poi, out float q_scale) {
    int q_t = int(floor(distType + 0.5));
    int q_n = mn_dist_count();
    vec3 q_ld;
    if (q_t == 0) {
        float q_y = 1.0 - 2.0 * (float(q_i) + 0.5) / float(max(q_n, 1));
        float q_r = sqrt(max(1.0 - q_y * q_y, 0.0));
        float q_phi = float(q_i) * 2.399963 + distRotation;
        q_ld = vec3(q_r * cos(q_phi), q_r * sin(q_phi), q_y);
    } else if (q_t == 1) {
        float q_theta = radians((100.0 - distLatitude) * 0.9);
        float q_phi = float(q_i) / float(max(q_n, 1)) * MN_TAU + distRotation;
        q_ld = vec3(sin(q_theta) * cos(q_phi), sin(q_theta) * sin(q_phi),
                    cos(q_theta));
    } else if (q_t == 7) {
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

# Generic finishing (neutral defaults, last). q_blur_tex = blurred pass.
FINISH = r"""
vec3 mb_sat(vec3 q_c, float q_amt) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_amt), vec3(0.0));
}
vec3 mb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.28318531);
    return fx_hsv2rgb(q_hsv);
}
vec4 mb_finish(vec4 q_eff, vec2 q_uv, vec4 q_blurred) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5) {
        vec4 q_b = fx_bright(q_blurred, bloomThreshold * 0.01, 0.25);
        q_c.rgb += q_b.rgb * (bloomAmount * 0.01) * 1.6;
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22,
                    1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = mb_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = mb_hue(q_c.rgb, gradeHue);
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.28318531
                        + fx_hash1(seed) * 6.28318531);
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
    float q_bm = masterBlendMode;
    int q_bi = int(floor(q_bm + 0.5));
    float q_mode = q_bi == 1 ? 1.0 : (q_bi == 2 ? 3.0 : (q_bi == 3 ? 4.0
                 : (q_bi == 4 ? 5.0 : (q_bi == 5 ? 8.0
                 : (q_bi == 6 ? 2.0 : 0.0)))));
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)), q_mode);
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""

PASS_BLUR_SRC = r"""
vec4 aurea_main(vec2 uv) {
    int q_q = int(floor(quality + 0.5));
    int q_taps = q_q == 0 ? 16 : (q_q == 1 ? 32 : (q_q == 2 ? 48 : 64));
    float q_radius = max(max(sampleBlur, bloomRadius * 0.6), 10.0);
    return fx_blur_src(uv, q_radius, q_taps);
}
"""


def plug(slug, name, vendor_slug, category, summary, params, presets,
         body, margin=96, kind="shader", uses_dist=False, passes="mantra"):
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage", "layer")
                and "default" in q}
    for preset in presets:
        if not preset["set"]:
            preset["set"] = dict(defaults)
    return dict(slug=slug, name=name, vendor_slug=vendor_slug,
                category=category, summary=summary, params=all_params,
                presets=presets, body=body, margin=margin, kind=kind,
                uses_dist=uses_dist, passes=passes)


def descriptions(p):
    vendor = "Mettle Mantra" if p["vendor_slug"] == "mettle-mantra" else "Mettle"
    en = (f"{p['summary']} Independent counterpart of the {vendor} tool "
          f"\"{p['name']}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Mettle.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da {vendor} para o AUREA, escrito do zero. "
          f"Sem vinculo com a Mettle.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def bodies_of(p):
    if p["passes"] == "mantra":
        return PASS_BLUR_SRC + CORE + (CORE_DIST if p["uses_dist"] else "") \
            + p["body"] + FINISH
    return "".join(p["body"]) + FINISH


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32 and len(p["name"]) <= 64
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    bodies = bodies_of(p)
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    seen = set()
    for preset in p["presets"]:
        assert preset["set"], (p["slug"], preset["name"], "empty preset set")
        key = json.dumps(preset["set"], sort_keys=True)
        assert key not in seen, (p["slug"], "duplicate preset", preset["name"])
        seen.add(key)
        for k, val in preset["set"].items():
            assert k in by_id, (p["slug"], preset["name"], k)
            q = by_id[k]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], k, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], k, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], k)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (p["slug"], k)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], k, val)


def write_plugins(plugins):
    for p in plugins:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
            old.unlink()
        header = (f"// {p['name']} - {{}}\n"
                  f"// Generated by tools/batches/claude_mx_b.py; "
                  f"edit that generator, not this file.\n")
        if p["passes"] == "mantra":
            pass1 = header.format("pass1.frag") + SHARED.rstrip() + "\n" \
                + PASS_BLUR_SRC.strip() + "\n"
            body = CORE.rstrip() + "\n"
            if p["uses_dist"]:
                body += CORE_DIST.rstrip() + "\n"
            body += p["body"].strip() + "\n" + FINISH.strip() + "\n"
            body += ("vec4 aurea_main(vec2 uv) {\n"
                     "    int q_q = int(floor(quality + 0.5));\n"
                     "    int q_samples = q_q == 0 ? 1 : (q_q == 1 ? 2 : 4);\n"
                     "    float q_ang = fx_hash1(seed * 1.7 + 0.3) * MN_TAU;\n"
                     "    vec4 q_sum = vec4(0.0);\n"
                     "    for (int q_i = 0; q_i < 4; ++q_i) {\n"
                     "        if (q_i >= q_samples) break;\n"
                     "        vec2 q_off = vec2(0.0);\n"
                     "        if (q_samples == 2)\n"
                     "            q_off = (q_i == 0 ? vec2(-0.3, -0.3) : vec2(0.3, 0.3));\n"
                     "        else if (q_samples == 4)\n"
                     "            q_off = vec2(mod(float(q_i), 2.0) - 0.5,\n"
                     "                         floor(float(q_i) * 0.5) - 0.5) * 0.7;\n"
                     "        q_sum += mn_effect_main(uv + fx_uv(fx_rot(q_off, q_ang)));\n"
                     "    }\n"
                     "    return mb_finish(q_sum / float(q_samples), uv,\n"
                     "                     textureLod(fxa, uv, 0.0));\n"
                     "}\n")
            pass2 = header.format("pass2.frag") + SHARED.rstrip() + "\n" + body
            (folder / "pass1.frag").write_text(pass1, encoding="utf-8")
            (folder / "pass2.frag").write_text(pass2, encoding="utf-8")
            passes = [{"shader": "pass1.frag", "target": "fxa", "scale": 0.25},
                      {"shader": "pass2.frag", "inputs": {"fxa": "fxa"}}]
        else:  # render -> blur -> finish
            render, blur, finish = p["body"]
            texts = [render, blur, FINISH + finish]
            for i, text in enumerate(texts):
                name = f"pass{i + 1}.frag"
                (folder / name).write_text(
                    header.format(name) + SHARED.rstrip() + "\n"
                    + text.strip() + "\n", encoding="utf-8")
            passes = [{"shader": "pass1.frag", "target": "fxa"},
                      {"shader": "pass2.frag", "target": "fxb", "scale": 0.25,
                       "inputs": {"fxa": "fxa"}},
                      {"shader": "pass3.frag",
                       "inputs": {"fxa": "fxa", "fxb": "fxb"}}]
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": p["kind"],
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {len(passes)} passes, "
              f"kind {p['kind']}, margin {p['margin']}")


PLUGINS = []

# 1. Mantra Mobius Transform ---------------------------------------------
PLUGINS.append(plug(
    "mobius-transform", "Mantra Mobius Transform", "mettle-mantra",
    "Mettle Mantra",
    "Conformal Mobius transform of the sphere: virtual dolly and jib moves, "
    "wormholes and little planets from 360 or flat footage.",
    head() + [
        E("transformMode", "Transform Mode",
          ["Virtual Dolly", "Virtual Jib", "Wormhole", "Little Planet",
           "Mobius Zoom"], 0),
        F("dollyAmount", "Dolly Amount (%)", 45, -100, 100),
        A("dollyDirection", "Dolly Direction"),
        F("jibHeight", "Jib Height (%)", 0, -100, 100),
        F("zoomFactor", "Zoom Factor (%)", 100, 10, 400),
        A("spinAngle", "Spin"),
        F("driftX", "Drift X (%)", 0, -100, 100),
        F("driftY", "Drift Y (%)", 0, -100, 100),
        F("animAmount", "Animation Amount (%)", 0, 0, 100),
        F("animSpeed", "Animation Speed (Hz)", 0.2, 0, 5),
        F("conformalStretch", "Conformal Stretch (%)", 0, -100, 100),
        F("polePinch", "Pole Pinch (%)", 0, -100, 100),
        A("wormholeTwist", "Wormhole Twist"),
        F("planetRadius", "Planet Radius (%)", 100, 10, 300),
        A("axisTilt", "Axis Tilt"),
        A("axisPan", "Axis Pan"),
        A("horizonRoll", "Horizon Roll"),
        B("invertTransform", "Invert Transform", False),
        F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 24),
        F("edgeFade", "Edge Fade (%)", 0, 0, 100),
    ] + tail(),
    [pr("Default"),
     pr("Virtual Dolly In", dollyAmount=72, zoomFactor=118),
     pr("Virtual Dolly Out", dollyAmount=-68, zoomFactor=82),
     pr("Jib Up Reveal", transformMode=1, jibHeight=76, dollyAmount=18),
     pr("Jib Down Drop", transformMode=1, jibHeight=-82, spinAngle=24),
     pr("Wormhole Dive", transformMode=2, dollyAmount=88, wormholeTwist=140,
        zoomFactor=160, animAmount=35, animSpeed=0.4),
     pr("Wormhole Spiral", transformMode=2, dollyAmount=55, wormholeTwist=-260,
        conformalStretch=30),
     pr("Little Planet", transformMode=3, planetRadius=88, dollyAmount=10,
        spinAngle=18),
     pr("Rabbit Hole", transformMode=3, planetRadius=170, invertTransform=True,
        polePinch=35),
     pr("Mobius Zoom Punch", transformMode=4, zoomFactor=285, dollyAmount=30,
        chromaAmount=7),
     pr("Sideways Slide", dollyAmount=64, dollyDirection=90, driftX=42,
        animAmount=25),
     pr("Conformal Stretch", conformalStretch=72, dollyAmount=26,
        polePinch=-30),
     pr("Slow Orbit Drift", dollyAmount=38, animAmount=80, animSpeed=0.08,
        spinAngle=45),
     pr("Flat Rectilinear Warp", frameLayout=3, dollyAmount=58, zoomFactor=126,
        edgeMode=3)],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_axis = mn_roty(mn_rotx(mn_poi(), axisTilt), axisPan);
    vec3 q_local = mn_to_local(q_d, q_axis);
    vec2 q_w = mn_stereo(q_local);
    float q_t = aurea.time.x * animSpeed * MN_TAU;
    float q_anim = animAmount * 0.01;
    float q_dolly = dollyAmount * 0.0085
        + sin(q_t) * q_anim * 0.35;
    vec2 q_dir = vec2(sin(dollyDirection), cos(dollyDirection));
    vec2 q_a = q_dir * q_dolly;
    int q_mode = int(floor(transformMode + 0.5));
    if (q_mode == 1) q_a = vec2(q_a.x * 0.25,
                                jibHeight * 0.0085 + cos(q_t) * q_anim * 0.2);
    q_a += vec2(driftX, -driftY) * 0.0035;
    if (invertTransform > 0.5) q_a = -q_a;
    float q_zoom = max(zoomFactor, 1.0) * 0.01;
    if (q_mode == 4) q_zoom *= 1.0 + abs(q_dolly);
    q_w /= q_zoom;
    float q_spin = spinAngle + q_t * q_anim * 0.6 + horizonRoll;
    q_w = fx_rot(q_w, q_spin);
    float q_stretch = conformalStretch * 0.01;
    q_w *= vec2(exp(q_stretch * 0.7), exp(-q_stretch * 0.7));
    if (q_mode == 2) {
        float q_r = max(length(q_w), 1e-5);
        float q_tw = wormholeTwist * log(q_r + 0.35);
        q_w = fx_rot(q_w, q_tw) * exp(-abs(q_dolly) * 1.4);
    } else if (q_mode == 3) {
        float q_pr = max(planetRadius, 1.0) * 0.01;
        q_w = q_w / max(dot(q_w, q_w), 1e-6) * q_pr * q_pr * 0.55;
        q_w.y = -q_w.y;
    }
    float q_pinch = polePinch * 0.01;
    if (abs(q_pinch) > 0.001) {
        float q_r = max(length(q_w), 1e-5);
        q_w *= pow(q_r, q_pinch * 0.8) / q_r * q_r / max(q_r, 1e-5);
        q_w = normalize(q_w + vec2(1e-6)) * pow(q_r, 1.0 + q_pinch * 0.8);
    }
    // Inverse Mobius map: source = (w - a) / (1 + conj(a) w).
    vec2 q_num = q_w - q_a;
    vec2 q_den = vec2(1.0, 0.0) + mn_cmul(vec2(q_a.x, -q_a.y), q_w);
    vec2 q_ws = mn_cdiv(q_num, q_den);
    vec3 q_src_local = mn_unstereo(q_ws);
    vec3 q_src = mn_from_local(q_src_local, q_axis);
    vec4 q_col = mn_sample(q_src, q_eye, 0.0);
    if (chromaAmount > 0.05) {
        float q_ca = chromaAmount * 0.0016;
        vec3 q_sr = mn_from_local(mn_unstereo(q_ws * (1.0 + q_ca)), q_axis);
        vec3 q_sb = mn_from_local(mn_unstereo(q_ws * (1.0 - q_ca)), q_axis);
        q_col.r = mn_sample(q_sr, q_eye, 0.0).r;
        q_col.b = mn_sample(q_sb, q_eye, 0.0).b;
    }
    if (edgeFade > 0.5) {
        float q_f = smoothstep(1.6, 0.4, length(q_w))
            * (edgeFade * 0.01) + (1.0 - edgeFade * 0.01);
        q_col *= q_f;
    }
    return mn_interp(q_col, uv);
}
""", margin=128))

# 2. Mantra Mobius Twirl --------------------------------------------------
PLUGINS.append(plug(
    "mobius-twirl", "Mantra Mobius Twirl", "mettle-mantra",
    "Mettle Mantra",
    "Loxodromic twirl about a Mobius axis through the sphere, spiralling "
    "360 or flat footage around two fixed points.",
    head() + [
        A("twirlAmount", "Twirl Amount", 120),
        F("twirlWidth", "Twirl Width (deg)", 70, 2, 180),
        E("twirlProfile", "Twirl Profile",
          ["Smooth", "Linear", "Gaussian", "Plateau", "Inverse"], 0),
        F("twirlFalloff", "Twirl Falloff (%)", 55, 0, 200),
        F("pinchAmount", "Pinch / Loxodromic (%)", 18, -100, 100),
        F("secondPointLon", "Second Point Longitude (deg)", 180, -180, 180),
        F("secondPointLat", "Second Point Latitude (deg)", 0, -90, 90),
        B("useAntipode", "Second Point = Antipode", True),
        F("twirlSpeed", "Twirl Speed (deg/s)", 0, -360, 360),
        F("zoomComp", "Zoom Compensation (%)", 100, 10, 300),
        A("axisRoll", "Axis Roll"),
        F("counterTwirl", "Counter Twirl (%)", 0, -100, 100),
        F("bandCount", "Twirl Bands", 1, 1, 12),
        F("bandSoftness", "Band Softness (%)", 60, 0, 100),
        B("mirrorTwirl", "Mirror Twirl", False),
        F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 24),
        F("centerGlow", "Centre Glow (%)", 0, 0, 200),
        C("glowColor", "Glow Colour", "#BFE3FF"),
        F("edgeFade", "Edge Fade (%)", 0, 0, 100),
        F("detailBoost", "Detail Boost (%)", 0, 0, 100),
    ] + tail(),
    [pr("Default"),
     pr("Gentle Vortex", twirlAmount=55, twirlWidth=95, pinchAmount=6),
     pr("Hard Spiral", twirlAmount=320, twirlWidth=58, pinchAmount=42),
     pr("Reverse Whirlpool", twirlAmount=-240, pinchAmount=-28, twirlProfile=2),
     pr("Narrow Jet Twirl", twirlAmount=210, twirlWidth=18, twirlFalloff=130),
     pr("Whole Sphere Twist", twirlAmount=150, twirlWidth=175, twirlProfile=1),
     pr("Banded Twirl", twirlAmount=180, bandCount=5, bandSoftness=25),
     pr("Counter Rotating", twirlAmount=160, counterTwirl=72, twirlWidth=110),
     pr("Offset Axis Spiral", useAntipode=False, secondPointLon=70,
        secondPointLat=38, twirlAmount=200),
     pr("Animated Vortex", twirlAmount=140, twirlSpeed=55, pinchAmount=24),
     pr("Mirror Kaleido Twirl", mirrorTwirl=True, twirlAmount=190, bandCount=3),
     pr("Portal Glow", twirlAmount=260, centerGlow=85, glowColor="#7FD4FF",
        chromaAmount=6),
     pr("Plateau Swirl", twirlProfile=3, twirlAmount=130, twirlFalloff=20),
     pr("Flat Vortex", frameLayout=3, twirlAmount=200, twirlWidth=80,
        edgeMode=3)],
    r"""
float mt_profile(float q_x) {
    int q_p = int(floor(twirlProfile + 0.5));
    float q_f = twirlFalloff * 0.01;
    if (q_p == 1) return clamp(1.0 - q_x, 0.0, 1.0);
    if (q_p == 2) return exp(-q_x * q_x * (1.0 + q_f * 3.0));
    if (q_p == 3) return 1.0 - smoothstep(0.55, 1.0, q_x);
    if (q_p == 4) return smoothstep(0.0, 1.0, q_x);
    return pow(clamp(1.0 - q_x * q_x, 0.0, 1.0), 0.6 + q_f);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_a = mn_poi();
    vec3 q_b = useAntipode > 0.5 ? -q_a
        : mn_lonlat(radians(secondPointLon), radians(secondPointLat));
    vec3 q_axis = normalize(q_a - q_b + vec3(1e-6));
    q_axis = mn_rot_axis(q_axis, q_a, axisRoll);
    float q_cosang = clamp(dot(q_d, q_axis), -1.0, 1.0);
    float q_ang = acos(q_cosang);
    float q_width = max(radians(twirlWidth), 0.02);
    float q_x = q_ang / q_width;
    float q_prof = mt_profile(min(q_x, 2.0));
    float q_bands = max(bandCount, 1.0);
    if (q_bands > 1.01) {
        float q_band = 0.5 + 0.5 * cos(q_ang / q_width * q_bands * MN_TAU);
        q_band = mix(1.0, q_band, 1.0 - bandSoftness * 0.01);
        q_prof *= q_band;
    }
    float q_time_ang = radians(twirlSpeed) * aurea.time.x;
    float q_rot = (twirlAmount + q_time_ang) * q_prof;
    float q_counter = counterTwirl * 0.01;
    if (abs(q_counter) > 0.001)
        q_rot -= twirlAmount * q_counter
            * mt_profile(min(abs(q_ang - MN_PI) / q_width, 2.0));
    if (mirrorTwirl > 0.5 && q_cosang < 0.0) q_rot = -q_rot;
    vec3 q_src = mn_rot_axis(q_d, q_axis, -q_rot);
    // Loxodromic pinch: slide along the axis toward/away from fixed point.
    float q_pinch = pinchAmount * 0.01 * q_prof;
    if (abs(q_pinch) > 0.001) {
        vec3 q_tan = normalize(q_axis - q_src * dot(q_src, q_axis)
                               + vec3(1e-6));
        q_src = normalize(q_src + q_tan * q_pinch * 0.55);
    }
    float q_zoom = max(zoomComp, 1.0) * 0.01;
    if (abs(q_zoom - 1.0) > 0.001) {
        vec3 q_local = mn_to_local(q_src, q_axis);
        q_src = mn_from_local(mn_unstereo(mn_stereo(q_local) / q_zoom),
                              q_axis);
    }
    vec4 q_col = mn_sample(q_src, q_eye, detailBoost * -0.002);
    if (chromaAmount > 0.05) {
        float q_ca = chromaAmount * 0.0016 * q_prof;
        vec3 q_sr = mn_rot_axis(q_src, q_axis, q_ca);
        vec3 q_sb = mn_rot_axis(q_src, q_axis, -q_ca);
        q_col.r = mn_sample(q_sr, q_eye, 0.0).r;
        q_col.b = mn_sample(q_sb, q_eye, 0.0).b;
    }
    if (centerGlow > 0.5) {
        float q_g = exp(-q_ang * q_ang * 6.0) * centerGlow * 0.01;
        q_col.rgb += glowColor.rgb * q_g * max(q_col.a, 0.35);
        q_col.a = max(q_col.a, clamp(q_g, 0.0, 1.0));
    }
    if (edgeFade > 0.5)
        q_col *= 1.0 - smoothstep(0.6, 1.0, q_x) * edgeFade * 0.01;
    return mn_interp(q_col, uv);
}
""", margin=128))

# 3. Mantra Primitivz -----------------------------------------------------
PLUGINS.append(plug(
    "primitivz", "Mantra Primitivz", "mettle-mantra", "Mettle Mantra",
    "Distributed 3D primitives floating in the panorama, reflecting and "
    "refracting the surrounding 360 or flat footage.",
    head() + [
        E("primShape", "Primitive Shape",
          ["Sphere", "Box", "Torus", "Cone", "Capsule", "Cylinder",
           "Octahedron"], 0),
        F("primSize", "Primitive Size (deg)", 16, 1, 80),
        F("primDepth", "Primitive Depth (%)", 45, 0, 100),
        F("primRound", "Roundness (%)", 35, 0, 100),
        E("primMaterial", "Material",
          ["Chrome", "Glass", "Matte", "Mirror Tint", "Frosted"], 0),
        C("primTint", "Material Tint", "#DCE9F5"),
        F("primFresnel", "Fresnel (%)", 65, 0, 200),
        F("primIor", "Refraction IOR", 1.45, 1.0, 2.5),
        F("primRough", "Roughness (%)", 8, 0, 100),
        F("primOpacity", "Primitive Opacity (%)", 100, 0, 100),
        A("primSpin", "Primitive Spin"),
        F("spinSpeed", "Spin Speed (deg/s)", 12, -180, 180),
        F("orbitAmount", "Orbit Amount (deg)", 0, 0, 60),
        F("orbitSpeed", "Orbit Speed (Hz)", 0.1, 0, 2),
        F("bobAmount", "Bob Amount (deg)", 0, 0, 30),
        F("envIntensity", "Environment Intensity (%)", 115, 0, 300),
        F("rimLight", "Rim Light (%)", 35, 0, 200),
        C("rimColor", "Rim Colour", "#FFFFFF"),
        F("shadowAmount", "Contact Shadow (%)", 25, 0, 100),
        B("drawBackground", "Draw Background", True),
    ] + dist(dist_type=1, instances=5, latitude=55) + tail(),
    [pr("Default"),
     pr("Single Chrome Orb", instances=1, distLatitude=100, primSize=26,
        primMaterial=0),
     pr("Glass Bubbles", primMaterial=1, primSize=13, instances=9,
        primRough=2, primFresnel=120),
     pr("Matte Cubes", primShape=1, primMaterial=2, primTint="#E8B04B",
        instances=6, primRound=12),
     pr("Torus Ring", primShape=2, instances=7, primSize=15, spinSpeed=30),
     pr("Crystal Octahedrons", primShape=6, primMaterial=3,
        primTint="#9FD8FF", instances=8, primFresnel=150),
     pr("Capsule Pills", primShape=4, primMaterial=2, primTint="#F2F2F2",
        instances=6, primRound=80),
     pr("Frosted Spheres", primMaterial=4, primRough=72, primSize=18,
        instances=5),
     pr("Fibonacci Field", distType=0, instances=16, primSize=9,
        distRandom=35),
     pr("Orbiting Primitives", orbitAmount=22, orbitSpeed=0.25,
        bobAmount=8, instances=6),
     pr("Giant Portal Sphere", instances=1, distLatitude=100, primSize=42,
        primMaterial=1, primDepth=70),
     pr("Cones And Shadow", primShape=3, shadowAmount=65, primSize=17,
        instances=5),
     pr("Cylinder Columns", primShape=5, distType=7, instances=9,
        primMaterial=3, primTint="#C8FFD8"),
     pr("Flat Floating Shapes", frameLayout=3, instances=5, primSize=14,
        edgeMode=3)],
    r"""
float pz_sdf(vec2 q_p, float q_spin) {
    int q_s = int(floor(primShape + 0.5));
    vec2 q_q = fx_rot(q_p, q_spin);
    float q_r = length(q_q);
    float q_round = primRound * 0.01;
    if (q_s == 1) {
        vec2 q_b = abs(q_q) - vec2(0.72 - q_round * 0.25);
        return length(max(q_b, vec2(0.0))) + min(max(q_b.x, q_b.y), 0.0)
            - q_round * 0.25;
    }
    if (q_s == 2) return abs(q_r - 0.62) - (0.24 + q_round * 0.14);
    if (q_s == 3) {
        float q_cone = max(q_r * 1.15 + q_q.y * 0.55 - 0.62,
                           -q_q.y - 0.78);
        return q_cone - q_round * 0.12;
    }
    if (q_s == 4) {
        vec2 q_c = vec2(q_q.x, q_q.y - clamp(q_q.y, -0.45, 0.45));
        return length(q_c) - (0.42 + q_round * 0.2);
    }
    if (q_s == 5) {
        vec2 q_b = vec2(abs(q_q.x) - 0.52, abs(q_q.y) - 0.85);
        return length(max(q_b, vec2(0.0))) + min(max(q_b.x, q_b.y), 0.0)
            - q_round * 0.18;
    }
    if (q_s == 6) return (abs(q_q.x) + abs(q_q.y)) * 0.72 - 0.78
        - q_round * 0.1;
    return q_r - 1.0;
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    vec4 q_col = drawBackground > 0.5 ? mn_sample(q_d, q_eye, 0.0)
                                      : vec4(0.0);
    int q_n = mn_dist_count();
    float q_best = 1e9;
    vec4 q_prim = vec4(0.0);
    float q_shadow = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_scale;
        vec3 q_c = mn_instance(q_i, q_poi, q_scale);
        float q_orbit = radians(orbitAmount)
            * sin(aurea.time.x * orbitSpeed * MN_TAU + float(q_i) * 1.7);
        vec3 q_tan = normalize(cross(vec3(0.0, 1.0, 0.0), q_c)
                               + vec3(1e-6));
        q_c = normalize(mn_rot_axis(q_c, q_tan, q_orbit));
        q_c = normalize(mn_rot_axis(q_c, q_tan,
            radians(bobAmount) * sin(aurea.time.x * orbitSpeed * MN_TAU
                                     * 1.37 + float(q_i) * 2.3)));
        float q_ang = mn_angle(q_d, q_c);
        float q_radius = max(radians(primSize) * q_scale, 0.005);
        if (q_ang > q_radius * 1.9) {
            q_shadow = max(q_shadow,
                exp(-pow(q_ang / max(q_radius * 1.5, 0.01), 2.0))
                * shadowAmount * 0.01 * 0.45);
            continue;
        }
        vec3 q_local = mn_to_local(q_d, q_c);
        vec2 q_p = mn_stereo(q_local) / max(tan(q_radius * 0.5), 0.01);
        float q_spin = primSpin + radians(spinSpeed) * aurea.time.x
            + float(q_i) * 0.61;
        float q_sdf = pz_sdf(q_p, q_spin);
        float q_aa = fwidth(q_sdf) + 0.012;
        float q_cov = 1.0 - smoothstep(-q_aa, q_aa, q_sdf);
        if (q_cov <= 0.001) continue;
        float q_depth = primDepth * 0.01;
        float q_h = sqrt(clamp(1.0 - dot(q_p, q_p) * 0.72, 0.0, 1.0));
        vec2 q_grad = vec2(pz_sdf(q_p + vec2(0.02, 0.0), q_spin) - q_sdf,
                           pz_sdf(q_p + vec2(0.0, 0.02), q_spin) - q_sdf)
            / 0.02;
        vec3 q_nrm_local = normalize(vec3(-q_grad * (0.35 + q_depth),
                                          max(q_h, 0.08)));
        vec3 q_nrm = mn_from_local(q_nrm_local, q_c);
        vec3 q_view = -q_d;
        float q_fres = pow(1.0 - clamp(dot(q_nrm, q_view), 0.0, 1.0), 3.0)
            * primFresnel * 0.01;
        int q_mat = int(floor(primMaterial + 0.5));
        float q_rough = primRough * 0.01
            + (q_mat == 4 ? 0.55 : 0.0);
        vec3 q_refl = reflect(-q_view, q_nrm);
        vec4 q_env = mn_sample(q_refl, q_eye, clamp(q_rough, 0.0, 1.0));
        vec3 q_refr = refract(-q_view, q_nrm, 1.0 / max(primIor, 1.01));
        vec4 q_through = mn_sample(normalize(q_refr + q_d * 0.35), q_eye,
                                   clamp(q_rough * 0.7, 0.0, 1.0));
        vec3 q_tint = primTint.rgb;
        vec3 q_shade = q_env.rgb * envIntensity * 0.01;
        if (q_mat == 0) q_shade *= q_tint;
        else if (q_mat == 1 || q_mat == 4)
            q_shade = mix(q_through.rgb * q_tint, q_shade,
                          clamp(0.18 + q_fres, 0.0, 1.0));
        else if (q_mat == 2) {
            float q_diff = 0.35 + 0.65 * clamp(dot(q_nrm,
                normalize(vec3(0.45, 0.75, 0.5))), 0.0, 1.0);
            q_shade = q_tint * q_diff
                + q_env.rgb * q_fres * 0.5;
        } else q_shade = mix(q_shade, q_shade * q_tint * 1.6, 0.65);
        q_shade += rimColor.rgb * q_fres * rimLight * 0.01;
        float q_alpha = q_cov * primOpacity * 0.01
            * (q_mat == 1 ? clamp(0.35 + q_fres, 0.0, 1.0) : 1.0);
        float q_z = q_ang - q_h * q_depth * 0.2;
        if (q_z < q_best) {
            q_best = q_z;
            q_prim = vec4(q_shade * q_alpha, q_alpha);
        }
    }
    q_col.rgb *= 1.0 - q_shadow * (1.0 - q_prim.a);
    q_col = q_prim + q_col * (1.0 - q_prim.a);
    return mn_interp(q_col, uv);
}
""", margin=160, uses_dist=True))

# 4. Mantra Repeater ------------------------------------------------------
PLUGINS.append(plug(
    "repeater", "Mantra Repeater", "mettle-mantra", "Mettle Mantra",
    "Conformal repetition of the panorama about an axis: angular copies "
    "and log-scale radial repeats for tunnels and patterns.",
    head() + [
        I("copies", "Copies", 6, 1, 36),
        I("radialRepeats", "Radial Repeats", 3, 1, 12),
        B("mirrorCopies", "Mirror Copies", True),
        F("copyScale", "Copy Scale (%)", 62, 5, 200),
        A("copyRotation", "Copy Rotation Step"),
        F("repeatZoom", "Repeat Zoom (%)", 100, 10, 400),
        A("repeatSpin", "Repeat Spin"),
        F("spinSpeed", "Spin Speed (deg/s)", 0, -180, 180),
        F("flowAmount", "Flow Amount (%)", 0, 0, 100),
        F("flowSpeed", "Flow Speed (Hz)", 0.15, 0, 3),
        F("seamFeather", "Seam Feather (%)", 35, 0, 100),
        F("centerHole", "Centre Hole (deg)", 0, 0, 90),
        F("outerFade", "Outer Fade (deg)", 0, 0, 180),
        A("axisTilt", "Axis Tilt"),
        A("axisPan", "Axis Pan"),
        F("conformalWarp", "Conformal Warp (%)", 0, -100, 100),
        F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 24),
        E("repeatBlend", "Blend Mode", BLEND_OPTS, 0),
        F("blendAmount", "Blend With Original (%)", 0, 0, 100),
        F("detailBoost", "Detail Boost (%)", 0, 0, 100),
    ] + tail(),
    [pr("Default"),
     pr("Sixfold Kaleidoscope", copies=6, radialRepeats=1, mirrorCopies=True),
     pr("Tunnel Of Copies", copies=8, radialRepeats=6, copyScale=55,
        flowAmount=40),
     pr("Spiral Staircase", copies=5, radialRepeats=5, copyRotation=28,
        copyScale=70),
     pr("Dense Mandala", copies=18, radialRepeats=3, copyScale=78,
        seamFeather=12),
     pr("Two Way Mirror", copies=2, radialRepeats=2, mirrorCopies=True,
        repeatZoom=130),
     pr("Zooming Repeat Flow", copies=7, radialRepeats=7, flowAmount=85,
        flowSpeed=0.35),
     pr("Slow Rotating Pattern", copies=9, radialRepeats=2, spinSpeed=14),
     pr("Centre Hole Portal", copies=6, radialRepeats=4, centerHole=24,
        outerFade=40),
     pr("Conformal Warp Repeat", copies=6, conformalWarp=65, repeatZoom=82),
     pr("Chromatic Tunnel", copies=8, radialRepeats=5, chromaAmount=9,
        copyScale=58),
     pr("Blended Ghost Copies", copies=10, radialRepeats=2, blendAmount=45,
        repeatBlend=2),
     pr("Offset Axis Repeat", copies=6, axisTilt=32, axisPan=-24,
        radialRepeats=3),
     pr("Flat Pattern Tile", frameLayout=3, copies=8, radialRepeats=3,
        edgeMode=3)],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_axis = mn_roty(mn_rotx(mn_poi(), axisTilt), axisPan);
    vec3 q_local = mn_to_local(q_d, q_axis);
    vec2 q_w = mn_stereo(q_local);
    float q_r = max(length(q_w), 1e-6);
    float q_theta = atan(q_w.y, q_w.x);
    float q_flow = flowAmount * 0.01
        * fract(aurea.time.x * flowSpeed);
    float q_logr = log(q_r) - log(max(repeatZoom, 1.0) * 0.01)
        + q_flow * log(max(copyScale, 5.0) * 0.01);
    q_theta += repeatSpin + radians(spinSpeed) * aurea.time.x
        + conformalWarp * 0.01 * q_logr * 1.6;
    float q_copies = max(float(copies), 1.0);
    float q_sector = MN_TAU / q_copies;
    float q_folded = mod(q_theta, q_sector);
    if (mirrorCopies > 0.5)
        q_folded = q_sector * 0.5 - abs(q_folded - q_sector * 0.5);
    float q_step = log(max(copyScale, 5.0) * 0.01);
    float q_radial = max(float(radialRepeats), 1.0);
    float q_level = q_step < -0.001
        ? floor(q_logr / q_step) : 0.0;
    float q_logr_fold = q_logr;
    if (q_radial > 1.01 && abs(q_step) > 0.001) {
        float q_span = abs(q_step) * q_radial;
        q_logr_fold = mod(q_logr, q_span);
        if (q_step < 0.0) q_logr_fold -= q_span;
    }
    q_folded += copyRotation * clamp(q_level, -6.0, 6.0) * 0.35;
    float q_r2 = exp(clamp(q_logr_fold, -7.0, 7.0));
    vec2 q_ws = vec2(cos(q_folded), sin(q_folded)) * q_r2;
    vec3 q_src = mn_from_local(mn_unstereo(q_ws), q_axis);
    vec4 q_col = mn_sample(q_src, q_eye, detailBoost * -0.002);
    if (chromaAmount > 0.05) {
        float q_ca = chromaAmount * 0.0016;
        vec3 q_sr = mn_from_local(mn_unstereo(q_ws * (1.0 + q_ca)), q_axis);
        vec3 q_sb = mn_from_local(mn_unstereo(q_ws * (1.0 - q_ca)), q_axis);
        q_col.r = mn_sample(q_sr, q_eye, 0.0).r;
        q_col.b = mn_sample(q_sb, q_eye, 0.0).b;
    }
    float q_ang = mn_angle(q_d, q_axis);
    float q_seam = seamFeather * 0.01;
    if (q_seam > 0.001) {
        float q_edge = min(q_folded, q_sector - q_folded) / q_sector;
        float q_soft = smoothstep(0.0, q_seam * 0.5, q_edge);
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        q_col = mix(q_orig, q_col, 0.35 + 0.65 * q_soft);
    }
    if (centerHole > 0.1) {
        float q_hole = smoothstep(radians(centerHole) * 0.7,
                                  radians(centerHole), q_ang);
        q_col *= q_hole;
    }
    if (outerFade > 0.1)
        q_col *= 1.0 - smoothstep(MN_PI - radians(outerFade), MN_PI, q_ang)
            * 0.85;
    if (blendAmount > 0.5) {
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        vec3 q_blended = fx_blend(fx_straight(q_orig).rgb,
                                  fx_straight(q_col).rgb,
                                  mn_blend_map(repeatBlend));
        q_col.rgb = mix(q_col.rgb, q_blended * q_col.a,
                        blendAmount * 0.01);
    }
    return mn_interp(q_col, uv);
}
""", margin=128))

# 5. Mantra Spherify ------------------------------------------------------
PLUGINS.append(plug(
    "spherify", "Mantra Spherify", "mettle-mantra", "Mettle Mantra",
    "Turns 360 or flat footage into 3D spheres (portals) with a separate "
    "backside image, shading, rim light and reflections.",
    head() + [
        F("sphereSize", "Sphere Size (deg)", 34, 2, 90),
        LI("backImage", "Backside Image Layer"),
        F("frontBackMix", "Front / Back Mix (%)", 0, 0, 100),
        A("sphereSpin", "Sphere Spin"),
        F("spinSpeed", "Spin Speed (deg/s)", 8, -180, 180),
        F("shadingAmount", "Shading (%)", 55, 0, 200),
        F("rimAmount", "Rim Light (%)", 40, 0, 200),
        C("rimColor", "Rim Colour", "#FFFFFF"),
        F("envReflect", "Environment Reflection (%)", 25, 0, 200),
        E("bgMode", "Background",
          ["Original Panorama", "Solid Colour", "Transparent",
           "Blurred Panorama"], 0),
        C("bgColor", "Background Colour", "#101418"),
        F("bgBlur", "Background Blur (%)", 0, 0, 100),
        F("flattenAmount", "Flatten (%)", 0, 0, 100),
        F("sphereOpacity", "Sphere Opacity (%)", 100, 0, 100),
    ] + dist(dist_type=1, instances=1, latitude=100) + tail(),
    [pr("Default"),
     pr("Single Portal Sphere", instances=1, sphereSize=44, shadingAmount=35),
     pr("Row Of Planets", instances=5, distLatitude=62, sphereSize=17,
        spinSpeed=18),
     pr("Fibonacci Orbs", distType=0, instances=12, sphereSize=11,
        distRandom=25),
     pr("Glass Portal", envReflect=95, rimAmount=90, shadingAmount=18,
        sphereOpacity=88),
     pr("Backside Reveal", frontBackMix=72, sphereSpin=40),
     pr("Solid Backdrop Sphere", bgMode=1, bgColor="#1B2A3A", sphereSize=38),
     pr("Transparent Cutout", bgMode=2, sphereSize=36),
     pr("Blurred Backdrop", bgMode=3, bgBlur=80, sphereSize=30),
     pr("Flattened Disc", flattenAmount=68, sphereSize=40),
     pr("Fast Spinning Globe", spinSpeed=85, sphereSize=36),
     pr("Cube Distribution Spheres", distType=3, sphereSize=15,
        envReflect=55),
     pr("Warm Rim Planet", rimColor="#FFC98A", rimAmount=110,
        shadingAmount=80),
     pr("Flat Layer Sphere", frameLayout=3, sphereSize=38, edgeMode=1)],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    int q_bg = int(floor(bgMode + 0.5));
    vec4 q_col = vec4(0.0);
    if (q_bg == 0) q_col = mn_sample(q_d, q_eye, bgBlur * 0.01);
    else if (q_bg == 1) q_col = vec4(bgColor.rgb, 1.0);
    else if (q_bg == 3) q_col = mn_sample(q_d, q_eye,
                                           clamp(0.35 + bgBlur * 0.01,
                                                 0.0, 1.0));
    int q_n = mn_dist_count();
    float q_best = 1e9;
    vec4 q_sphere = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_scale;
        vec3 q_c = mn_instance(q_i, q_poi, q_scale);
        float q_ang = mn_angle(q_d, q_c);
        float q_radius = max(radians(sphereSize) * q_scale, 0.005);
        if (q_ang > q_radius * 1.25) continue;
        vec3 q_local = mn_to_local(q_d, q_c);
        vec2 q_p = mn_stereo(q_local) / max(tan(q_radius * 0.5), 0.01);
        q_p.y *= 1.0 + flattenAmount * 0.01 * 1.6;
        float q_r2 = dot(q_p, q_p);
        if (q_r2 > 1.08) continue;
        float q_z = sqrt(clamp(1.0 - q_r2, 0.0, 1.0));
        float q_cov = 1.0 - smoothstep(0.96, 1.02, sqrt(q_r2));
        vec3 q_nrm_local = normalize(vec3(q_p, max(q_z, 0.02)));
        vec3 q_nrm = mn_from_local(q_nrm_local, q_c);
        float q_spin = sphereSpin + radians(spinSpeed) * aurea.time.x
            + float(q_i) * 0.83;
        vec3 q_wrap = mn_roty(q_nrm_local, q_spin);
        vec3 q_front_dir = mn_from_local(q_wrap, q_c);
        vec4 q_front = mn_sample(q_front_dir, q_eye, 0.0);
        vec4 q_back;
        if (backImage_connected) {
            vec2 q_buv = vec2(atan(q_wrap.x, q_wrap.z) / MN_TAU + 0.5,
                              0.5 - asin(clamp(q_wrap.y, -1.0, 1.0)) / MN_PI);
            q_back = textureLod(backImage, q_buv, 0.0);
        } else {
            q_back = mn_sample(mn_from_local(
                vec3(-q_wrap.x, q_wrap.y, -q_wrap.z), q_c), q_eye, 0.0);
        }
        vec4 q_surf = mix(q_front, q_back, frontBackMix * 0.01);
        float q_diff = 0.45 + 0.55 * clamp(dot(q_nrm,
            normalize(vec3(0.45, 0.75, 0.5))), 0.0, 1.0);
        q_surf.rgb *= mix(1.0, q_diff, shadingAmount * 0.01);
        float q_fres = pow(1.0 - clamp(dot(q_nrm, -q_d), 0.0, 1.0), 3.0);
        vec3 q_refl = reflect(q_d, q_nrm);
        vec4 q_env = mn_sample(q_refl, q_eye, 0.25);
        q_surf.rgb += q_env.rgb * q_fres * envReflect * 0.01;
        q_surf.rgb += rimColor.rgb * q_fres * rimAmount * 0.01;
        float q_alpha = q_cov * sphereOpacity * 0.01
            * max(q_surf.a, 0.85);
        float q_depth = q_ang - q_z * 0.15;
        if (q_depth < q_best) {
            q_best = q_depth;
            q_sphere = vec4(q_surf.rgb * q_alpha, q_alpha);
        }
    }
    q_col = q_sphere + q_col * (1.0 - q_sphere.a);
    return mn_interp(q_col, uv);
}
""", margin=160, uses_dist=True))

# 6. Mantra Stretcher -----------------------------------------------------
PLUGINS.append(plug(
    "stretcher", "Mantra Stretcher", "mettle-mantra", "Mettle Mantra",
    "Stretches the sphere along an axis with squeeze, shift and "
    "independent north and south pole blurring.",
    head() + [
        F("stretchPower", "Stretch Power (%)", 65, -100, 300),
        F("squeezeAmount", "Squeeze (%)", 0, -100, 100),
        A("squeezeAngle", "Squeeze Angle"),
        F("shiftAmount", "Shift (%)", 0, -100, 100),
        F("poleBlurNorth", "North Pole Blur (%)", 20, 0, 100),
        F("poleBlurSouth", "South Pole Blur (%)", 20, 0, 100),
        F("equatorPinch", "Equator Pinch (%)", 0, -100, 100),
        A("stretchTwist", "Stretch Twist"),
        A("axisTilt", "Axis Tilt"),
        A("axisPan", "Axis Pan"),
        F("animAmount", "Animation Amount (%)", 0, 0, 100),
        F("animSpeed", "Animation Speed (Hz)", 0.25, 0, 5),
        F("bandStretch", "Band Stretch (%)", 0, 0, 100),
        F("bandCount", "Stretch Bands", 4, 1, 24),
        B("mirrorStretch", "Mirror Stretch", False),
        F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 24),
        F("centerZoom", "Centre Zoom (%)", 100, 10, 300),
        E("stretchBlend", "Blend Mode", BLEND_OPTS, 0),
        F("blendAmount", "Blend With Original (%)", 0, 0, 100),
        F("detailBoost", "Detail Boost (%)", 0, 0, 100),
    ] + tail(),
    [pr("Default"),
     pr("Pole To Pole Smear", stretchPower=170, poleBlurNorth=55,
        poleBlurSouth=55),
     pr("Equator Squeeze", squeezeAmount=68, stretchPower=25),
     pr("Vertical Stretch", stretchPower=120, squeezeAngle=90,
        squeezeAmount=35),
     pr("North Pole Melt", stretchPower=90, poleBlurNorth=92,
        poleBlurSouth=4, shiftAmount=28),
     pr("South Pole Melt", stretchPower=90, poleBlurSouth=92,
        poleBlurNorth=4, shiftAmount=-28),
     pr("Twisted Stretcher", stretchPower=95, stretchTwist=150),
     pr("Banded Stretch", bandStretch=72, bandCount=7, stretchPower=45),
     pr("Mirror Stretch", mirrorStretch=True, stretchPower=110),
     pr("Pulsing Stretch", stretchPower=80, animAmount=65, animSpeed=0.5),
     pr("Pinched Equator", equatorPinch=78, stretchPower=55),
     pr("Chromatic Smear", stretchPower=140, chromaAmount=10),
     pr("Ghost Blend Stretch", stretchPower=100, blendAmount=42,
        stretchBlend=2),
     pr("Flat Stretch Warp", frameLayout=3, stretchPower=95, edgeMode=3)],
    r"""
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_axis = mn_roty(mn_rotx(mn_poi(), axisTilt), axisPan);
    vec3 q_local = mn_to_local(q_d, q_axis);
    float q_lat = asin(clamp(q_local.z, -1.0, 1.0)) / (MN_PI * 0.5);
    float q_lon = atan(q_local.y, q_local.x);
    float q_anim = animAmount * 0.01
        * sin(aurea.time.x * animSpeed * MN_TAU);
    float q_power = 1.0 + (stretchPower * 0.01 + q_anim) * 0.85;
    float q_sign = q_lat < 0.0 ? -1.0 : 1.0;
    float q_lat2 = q_sign * pow(abs(q_lat), max(q_power, 0.08));
    q_lat2 = clamp(q_lat2 + shiftAmount * 0.004, -1.0, 1.0);
    float q_pinch = equatorPinch * 0.01;
    q_lat2 += q_pinch * sin(q_lat2 * MN_PI) * 0.22;
    if (bandStretch > 0.5) {
        float q_band = sin(q_lat2 * bandCount * MN_PI);
        q_lat2 += q_band * bandStretch * 0.01 * 0.06;
    }
    if (mirrorStretch > 0.5)
        q_lat2 = 1.0 - abs(mod(q_lat2 + 1.0, 2.0) - 1.0) * 1.0 - 0.0;
    float q_squeeze = squeezeAmount * 0.01;
    float q_lon2 = q_lon + stretchTwist * q_lat
        + sin(q_lon - squeezeAngle * 2.0) * q_squeeze * 0.55;
    float q_zoom = max(centerZoom, 1.0) * 0.01;
    q_lat2 = clamp(q_lat2 / q_zoom, -1.0, 1.0);
    float q_clat = cos(q_lat2 * MN_PI * 0.5);
    vec3 q_src_local = vec3(q_clat * cos(q_lon2), q_clat * sin(q_lon2),
                            sin(q_lat2 * MN_PI * 0.5));
    vec3 q_src = mn_from_local(normalize(q_src_local), q_axis);
    float q_pole = smoothstep(0.55, 1.0, abs(q_lat));
    float q_blur = q_pole * (q_lat > 0.0 ? poleBlurNorth : poleBlurSouth)
        * 0.01;
    vec4 q_col = mn_sample(q_src, q_eye,
                           clamp(q_blur + detailBoost * -0.002, 0.0, 1.0));
    if (chromaAmount > 0.05) {
        float q_ca = chromaAmount * 0.0016 * (0.3 + abs(q_lat));
        vec3 q_tan = normalize(cross(q_axis, q_src) + vec3(1e-6));
        q_col.r = mn_sample(mn_rot_axis(q_src, q_tan, q_ca), q_eye, q_blur).r;
        q_col.b = mn_sample(mn_rot_axis(q_src, q_tan, -q_ca), q_eye, q_blur).b;
    }
    if (blendAmount > 0.5) {
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        vec3 q_blended = fx_blend(fx_straight(q_orig).rgb,
                                  fx_straight(q_col).rgb,
                                  mn_blend_map(stretchBlend));
        q_col.rgb = mix(q_col.rgb, q_blended * q_col.a, blendAmount * 0.01);
    }
    return mn_interp(q_col, uv);
}
""", margin=128))

# 7. Mantra Turbulence ----------------------------------------------------
PLUGINS.append(plug(
    "turbulence", "Mantra Turbulence", "mettle-mantra", "Mettle Mantra",
    "Seamless turbulent displacement of the panorama with curl flow, "
    "vortex, evolution and blending modes.",
    head() + [
        E("turbType", "Turbulence Type",
          ["Turbulent", "Smooth", "Curl Flow", "Billow", "Ridged",
           "Vortex Mix"], 0),
        F("turbAmount", "Amount (deg)", 14, 0, 90),
        F("turbSize", "Size (%)", 100, 5, 400),
        I("turbComplex", "Complexity (octaves)", 4, 1, 8),
        F("turbEvo", "Evolution (deg)", 0, -720, 720),
        F("turbEvoSpeed", "Evolution Speed (deg/s)", 18, -360, 360),
        A("flowDirection", "Flow Direction"),
        F("flowAmount", "Flow Amount (%)", 35, 0, 200),
        F("anisoAmount", "Anisotropy (%)", 0, -100, 100),
        A("anisoAngle", "Anisotropy Angle"),
        F("vortexAmount", "Vortex Amount (%)", 0, -100, 100),
        F("vortexRadius", "Vortex Radius (deg)", 55, 5, 180),
        F("warpIterations", "Domain Warp Iterations", 1, 0, 4),
        F("warpStrength", "Domain Warp Strength (%)", 45, 0, 200),
        B("seamlessLoop", "Seamless Evolution Loop", False),
        F("loopDuration", "Loop Duration (s)", 4, 0.5, 30),
        E("turbBlend", "Blend Mode", BLEND_OPTS, 0),
        F("blendAmount", "Blend With Original (%)", 0, 0, 100),
        F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 24),
        F("detailBoost", "Detail Boost (%)", 0, 0, 100),
    ] + tail(),
    [pr("Default"),
     pr("Gentle Liquid", turbType=1, turbAmount=7, turbSize=150,
        turbEvoSpeed=8),
     pr("Hard Turbulence", turbAmount=30, turbSize=70, turbComplex=6),
     pr("Curl Smoke Flow", turbType=2, turbAmount=22, flowAmount=90),
     pr("Billow Clouds", turbType=3, turbAmount=18, turbSize=180),
     pr("Ridged Fracture", turbType=4, turbAmount=16, turbComplex=5,
        detailBoost=35),
     pr("Vortex Storm", turbType=5, vortexAmount=82, vortexRadius=70,
        turbAmount=12),
     pr("Streaky Aniso Flow", anisoAmount=78, anisoAngle=35, turbAmount=18,
        flowAmount=70),
     pr("Domain Warped Melt", warpIterations=3, warpStrength=130,
        turbAmount=20),
     pr("Seamless Loop Turbulence", seamlessLoop=True, loopDuration=5,
        turbAmount=15),
     pr("Frozen Evolution", turbEvoSpeed=0, turbEvo=140, turbAmount=24),
     pr("Chromatic Turbulence", turbAmount=20, chromaAmount=9),
     pr("Ghost Blend Turbulence", turbAmount=26, blendAmount=45,
        turbBlend=2),
     pr("Flat Liquid Warp", frameLayout=3, turbAmount=16, edgeMode=3)],
    r"""
float tb_noise3(vec3 q_p) {
    float q_a = fx_noise(q_p.xy + q_p.z * 1.7);
    float q_b = fx_noise(q_p.yz - q_p.x * 1.3 + 19.1);
    float q_c = fx_noise(q_p.zx + q_p.y * 1.1 + 7.7);
    return (q_a + q_b + q_c) / 3.0;
}
float tb_fbm3(vec3 q_p, int q_oct) {
    float q_sum = 0.0;
    float q_amp = 0.5;
    float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        float q_n = tb_noise3(q_p);
        int q_t = int(floor(turbType + 0.5));
        if (q_t == 3) q_n = abs(q_n * 2.0 - 1.0);
        else if (q_t == 4) q_n = 1.0 - abs(q_n * 2.0 - 1.0);
        q_sum += q_n * q_amp;
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec3(11.3, 7.9, 5.1);
        q_amp *= 0.52;
    }
    return q_sum / max(q_norm, 0.001);
}
vec4 mn_effect_main(vec2 uv) {
    int q_eye;
    vec3 q_d = mn_dir_uv(uv, q_eye);
    vec3 q_poi = mn_poi();
    float q_evo = radians(turbEvo)
        + radians(turbEvoSpeed) * aurea.time.x;
    if (seamlessLoop > 0.5) {
        float q_ph = fract(aurea.time.x / max(loopDuration, 0.1))
            * MN_TAU;
        q_evo = radians(turbEvo) + sin(q_ph) * 1.4;
    }
    float q_scale = 3.2 / max(turbSize * 0.01, 0.05);
    vec3 q_seed_off = vec3(seed * 0.173, seed * 0.311, seed * 0.097);
    vec3 q_p = q_d * q_scale + q_seed_off;
    float q_aniso = anisoAmount * 0.01;
    if (abs(q_aniso) > 0.001) {
        vec3 q_axis = mn_lonlat(anisoAngle, 0.0);
        q_p += q_axis * dot(q_p, q_axis) * q_aniso * 1.4;
    }
    vec3 q_flow = mn_lonlat(flowDirection, 0.0)
        * (flowAmount * 0.01) * (q_evo * 0.22);
    q_p += q_flow;
    int q_oct = int(clamp(float(turbComplex), 1.0, 8.0));
    int q_warp = int(clamp(floor(warpIterations + 0.5), 0.0, 4.0));
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_warp) break;
        vec3 q_w = vec3(tb_fbm3(q_p + vec3(q_evo, 0.0, 0.0), q_oct),
                        tb_fbm3(q_p + vec3(0.0, q_evo, 5.2), q_oct),
                        tb_fbm3(q_p + vec3(9.1, 0.0, q_evo), q_oct))
            - vec3(0.5);
        q_p += q_w * warpStrength * 0.01 * 1.6;
    }
    float q_eps = 0.14;
    float q_n0 = tb_fbm3(q_p + vec3(q_evo * 0.6), q_oct);
    vec3 q_grad = vec3(
        tb_fbm3(q_p + vec3(q_eps, 0.0, 0.0) + vec3(q_evo * 0.6), q_oct) - q_n0,
        tb_fbm3(q_p + vec3(0.0, q_eps, 0.0) + vec3(q_evo * 0.6), q_oct) - q_n0,
        tb_fbm3(q_p + vec3(0.0, 0.0, q_eps) + vec3(q_evo * 0.6), q_oct) - q_n0)
        / q_eps;
    int q_t = int(floor(turbType + 0.5));
    vec3 q_disp;
    if (q_t == 2 || q_t == 5) {
        q_disp = cross(q_grad, q_d);
    } else if (q_t == 1) {
        q_disp = q_grad - q_d * dot(q_grad, q_d);
        q_disp *= 0.55;
    } else {
        q_disp = q_grad - q_d * dot(q_grad, q_d);
    }
    float q_amt = radians(turbAmount);
    vec3 q_src = normalize(q_d + q_disp * q_amt * 0.42);
    if (abs(vortexAmount) > 0.5) {
        float q_ang = mn_angle(q_d, q_poi);
        float q_fall = exp(-pow(q_ang / max(radians(vortexRadius), 0.05),
                                2.0));
        q_src = mn_rot_axis(q_src, q_poi,
                            vortexAmount * 0.01 * q_fall * 1.8
                            + q_evo * 0.12 * q_fall);
    }
    vec4 q_col = mn_sample(q_src, q_eye, detailBoost * -0.002);
    if (chromaAmount > 0.05) {
        float q_ca = chromaAmount * 0.0016;
        vec3 q_tan = normalize(q_disp + vec3(1e-6));
        q_col.r = mn_sample(normalize(q_src + q_tan * q_ca), q_eye, 0.0).r;
        q_col.b = mn_sample(normalize(q_src - q_tan * q_ca), q_eye, 0.0).b;
    }
    if (blendAmount > 0.5) {
        vec4 q_orig = mn_sample(q_d, q_eye, 0.0);
        vec3 q_blended = fx_blend(fx_straight(q_orig).rgb,
                                  fx_straight(q_col).rgb,
                                  mn_blend_map(turbBlend));
        q_col.rgb = mix(q_col.rgb, q_blended * q_col.a, blendAmount * 0.01);
    }
    return mn_interp(q_col, uv);
}
""", margin=128))

# ---------------------------------------------------------------- 3D tools
HELPER3D = r"""
const float MB_PI = 3.14159265;
const float MB_TAU = 6.28318531;
vec3 mb_rotx(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_v.x, q_c * q_v.y - q_s * q_v.z, q_s * q_v.y + q_c * q_v.z);
}
vec3 mb_roty(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_v.x + q_s * q_v.z, q_v.y, -q_s * q_v.x + q_c * q_v.z);
}
vec3 mb_rotz(vec3 q_v, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y, q_v.z);
}
vec3 mb_null_offset() {
    if (aurea_layer_valid(centerNull)) {
        vec3 q_p = aurea_layer_position(centerNull);
        return vec3((q_p.x - 960.0) / 960.0, (540.0 - q_p.y) / 540.0,
                    q_p.z / 1000.0);
    }
    return vec3(0.0);
}
vec3 mb_light_dir() {
    if (aurea_layer_valid(lightLayer)) {
        vec3 q_p = aurea_layer_position(lightLayer);
        vec3 q_d = vec3((q_p.x - 960.0) / 960.0, (540.0 - q_p.y) / 540.0,
                        1.2 - q_p.z / 1000.0);
        return normalize(q_d + vec3(0.001));
    }
    return normalize(vec3(0.45, 0.75, 0.65));
}
float mb_noise3(vec3 q_p) {
    float q_a = fx_noise(q_p.xy + q_p.z * 1.7);
    float q_b = fx_noise(q_p.yz - q_p.x * 1.3 + 19.1);
    float q_c = fx_noise(q_p.zx + q_p.y * 1.1 + 7.7);
    return (q_a + q_b + q_c) / 3.0;
}
float mb_fbm3(vec3 q_p, int q_oct) {
    float q_sum = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_oct) break;
        q_sum += mb_noise3(q_p) * q_amp;
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec3(11.3, 7.9, 5.1);
        q_amp *= 0.52;
    }
    return q_sum / max(q_norm, 0.001);
}
vec2 mb_layer_uv(vec2 q_uv) { return aurea_layer_uv(q_uv); }
float mb_aspect() {
    vec2 q_s = max(aurea.layer.xy, vec2(1.0));
    return q_s.x / q_s.y;
}
"""
BLUR_PASS = r"""
vec4 aurea_main(vec2 uv) {
    int q_q = int(floor(quality + 0.5));
    int q_taps = q_q == 0 ? 16 : (q_q == 1 ? 32 : (q_q == 2 ? 48 : 64));
    float q_radius = max(max(sampleBlur, bloomRadius * 0.6), 10.0);
    return fx_blur_tex(fxa, uv, q_radius, q_taps);
}
"""
FINISH_PASS = r"""
vec4 aurea_main(vec2 uv) {
    return mb_finish(textureLod(fxa, uv, 0.0), uv,
                     textureLod(fxb, uv, 0.0));
}
"""
MUT_OPTS = ["None", "Hourglass", "Butterfly", "Jet", "Bow Tie", "Rune",
            "Sphere Fold", "Box Fold"]

# 8. Flux -----------------------------------------------------------------
PLUGINS.append(plug(
    "flux", "Flux", "mettle", "Mettle",
    "3D volumetric fractal flames with mutations, force fields, evolution "
    "and recursive zoom for flat and 360 formats.",
    [
        E("renderMode", "Render Mode",
          ["Normal", "Depth", "Anaglyph", "Equiluma", "Cross Section"], 0),
        E("frameFormat", "Frame Format",
          ["Flat", "360 Mono", "360 Stereo Over / Under",
           "360 Stereo Side by Side"], 0),
        E("mutationA", "Mutation 1", MUT_OPTS, 6),
        F("mutAmtA", "Mutation 1 Amount (%)", 70, 0, 100),
        E("mutationB", "Mutation 2", MUT_OPTS, 2),
        F("mutAmtB", "Mutation 2 Amount (%)", 35, 0, 100),
        E("finalMutation", "Final Mutation", MUT_OPTS, 0),
        I("iterations", "Iterations", 12, 4, 24),
        F("evolution", "Evolution (deg)", 0, -720, 720),
        F("evoSpeed", "Evolution Speed (deg/s)", 14, -360, 360),
        I("symmetryCount", "Symmetry", 1, 1, 12),
        E("ffShape", "Force Field Shape",
          ["None", "Sphere", "Box", "Torus", "Cone", "Layer Image"], 1),
        LI("ffLayer", "Force Field Layer"),
        F("ffStrength", "Force Field Strength (%)", 35, -100, 100),
        F("ffSize", "Force Field Size (%)", 70, 5, 200),
        F("ffSoft", "Force Field Softness (%)", 55, 0, 100),
        A("ffRotX", "Force Field Rotation X"),
        A("ffRotY", "Force Field Rotation Y"),
        A("ffRotZ", "Force Field Rotation Z"),
        F("densityAmt", "Density (%)", 85, 0, 300),
        F("absorptionAmt", "Absorption (%)", 55, 0, 200),
        F("emissionAmt", "Emission (%)", 120, 0, 300),
        E("paletteMode", "Colour Palette",
          ["Nebula", "Solar", "Ocean", "Custom Two Colour", "Mono"], 0),
        C("colorA", "Custom Colour A", "#FF7A2F"),
        C("colorB", "Custom Colour B", "#2F6BFF"),
        F("colorCycles", "Colour Cycles", 1.6, 0, 8),
        F("camFov", "Camera Field of View (deg)", 55, 15, 140),
        A("camRotX", "Camera Rotation X"),
        A("camRotY", "Camera Rotation Y", -18),
        F("camZoom", "Camera Zoom (%)", 100, 20, 300),
        F("recursiveZoom", "Recursive Zoom (%)", 0, 0, 100),
        F("clipNear", "Clipping Near (m)", 0, 0, 200),
        F("crossDist", "Cross Section Distance", 50, 0, 100),
        F("equilumaValue", "Equiluma Luma Value", 40, 0, 100),
        L("centerNull", "Volume Centre (3D null)", ["null"]),
        L("lightLayer", "Key Light Layer (follow)", ["light", "null"]),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("sampleBlur", "Sample Blur (px)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 9999),
    ],
    [pr("Default"),
     pr("Blooming Nebula", mutationA=2, mutAmtA=85, mutationB=6,
        paletteMode=0, densityAmt=105),
     pr("Solar Wind", paletteMode=1, mutationA=3, mutAmtA=75, evoSpeed=30,
        emissionAmt=165),
     pr("Deep Ocean Flame", paletteMode=2, mutationA=6, symmetryCount=3,
        densityAmt=95),
     pr("Hourglass Vortex", mutationA=1, mutAmtA=90, symmetryCount=2,
        ffShape=2),
     pr("Butterfly Symmetry", mutationA=2, mutAmtA=88, symmetryCount=2,
        finalMutation=2),
     pr("Jet Stream", mutationA=3, mutAmtA=92, ffShape=4, ffStrength=70),
     pr("Bow Tie Nebula", mutationA=4, mutAmtA=85, paletteMode=3,
        colorA="#FF4FD8", colorB="#2FE0FF"),
     pr("Rune Sigil", mutationA=5, mutAmtA=90, symmetryCount=6,
        densityAmt=75),
     pr("Recursive Zoom Loop", recursiveZoom=80, evoSpeed=22,
        mutationA=6, densityAmt=100),
     pr("360 Nebula Sky", frameFormat=1, densityAmt=70, emissionAmt=140),
     pr("Depth Pass", renderMode=1, densityAmt=110),
     pr("Equiluma Poster", renderMode=3, equilumaValue=55, paletteMode=1),
     pr("Cross Section Slice", renderMode=4, crossDist=38, mutationA=7)],
    (HELPER3D + r"""
vec3 fl_mutate(vec3 q_p, float q_mode, float q_amt) {
    int q_m = int(floor(q_mode + 0.5));
    float q_a = clamp(q_amt * 0.01, 0.0, 1.0);
    if (q_m == 0 || q_a <= 0.001) return q_p;
    vec3 q_q = q_p;
    if (q_m == 1) q_q = vec3(q_p.x * (0.6 + abs(q_p.y)),
                             q_p.y, q_p.z * (0.6 + abs(q_p.y)));
    else if (q_m == 2) q_q = vec3(q_p.x, q_p.y + sin(q_p.x * 3.1) * 0.35,
                                  q_p.z + cos(q_p.x * 2.7) * 0.3);
    else if (q_m == 3) q_q = vec3(q_p.x * 0.55, q_p.y * 1.7, q_p.z * 0.55);
    else if (q_m == 4) q_q = vec3(q_p.x, q_p.y * (0.4 + abs(q_p.x) * 1.3),
                                  q_p.z);
    else if (q_m == 5) {
        float q_ang = atan(q_p.z, q_p.x);
        float q_sector = MB_TAU / 6.0;
        q_ang = mod(q_ang, q_sector) - q_sector * 0.5;
        float q_r = length(q_p.xz);
        q_q = vec3(cos(q_ang) * q_r, q_p.y, sin(q_ang) * q_r);
    } else if (q_m == 6) {
        float q_r2 = max(dot(q_p, q_p), 0.05);
        q_q = q_p / q_r2 * 0.85;
    } else {
        q_q = clamp(q_p, vec3(-0.85), vec3(0.85)) * 2.0 - q_p;
    }
    return mix(q_p, q_q, q_a);
}
float fl_ff(vec3 q_p) {
    int q_s = int(floor(ffShape + 0.5));
    if (q_s == 0) return 0.0;
    vec3 q_q = mb_rotz(mb_roty(mb_rotx(q_p, ffRotX), ffRotY), ffRotZ)
        / max(ffSize * 0.01, 0.05);
    float q_d;
    if (q_s == 1) q_d = length(q_q) - 0.85;
    else if (q_s == 2) {
        vec3 q_b = abs(q_q) - vec3(0.7);
        q_d = length(max(q_b, vec3(0.0))) + min(max(q_b.x,
            max(q_b.y, q_b.z)), 0.0);
    } else if (q_s == 3) {
        vec2 q_t = vec2(length(q_q.xz) - 0.65, q_q.y);
        q_d = length(q_t) - 0.32;
    } else if (q_s == 4) q_d = max(length(q_q.xz) * 1.1 + q_q.y * 0.6 - 0.8,
                                   -q_q.y - 0.9);
    else {
        if (!ffLayer_connected) return 0.0;
        vec2 q_uv = q_q.xy * 0.5 + 0.5;
        float q_lum = fx_luma(textureLod(ffLayer, q_uv, 0.0).rgb);
        q_d = (0.5 - q_lum) + abs(q_q.z) * 0.6;
    }
    float q_soft = max(ffSoft * 0.01, 0.02);
    return (1.0 - smoothstep(-q_soft, q_soft, q_d)) * ffStrength * 0.01;
}
float fl_density(vec3 q_p, out float q_trap) {
    float q_evo = radians(evolution) + radians(evoSpeed) * aurea.time.x;
    vec3 q_q = mb_roty(mb_rotx(q_p, q_evo * 0.23), q_evo * 0.37);
    int q_sym = int(clamp(float(symmetryCount), 1.0, 12.0));
    if (q_sym > 1) {
        float q_ang = atan(q_q.z, q_q.x);
        float q_sector = MB_TAU / float(q_sym);
        q_ang = abs(mod(q_ang, q_sector) - q_sector * 0.5);
        float q_r = length(q_q.xz);
        q_q.xz = vec2(cos(q_ang), sin(q_ang)) * q_r;
    }
    q_q = fl_mutate(q_q, mutationA, mutAmtA);
    q_q = fl_mutate(q_q, mutationB, mutAmtB);
    vec3 q_c = vec3(0.72, 0.61, 0.53)
        + vec3(fx_hash1(seed), fx_hash1(seed + 3.0),
               fx_hash1(seed + 7.0)) * 0.22;
    q_trap = 10.0;
    int q_iter = int(clamp(float(iterations), 4.0, 24.0));
    vec3 q_z = q_q;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_iter) break;
        q_z = abs(q_z) / clamp(dot(q_z, q_z), 0.18, 2.4) - q_c;
        q_z = mb_roty(q_z, 0.42 + q_evo * 0.05);
        q_trap = min(q_trap, length(q_z));
    }
    q_z = fl_mutate(q_z * 0.35, finalMutation, 80.0);
    float q_d = exp(-q_trap * 2.6) + exp(-length(q_z) * 1.8) * 0.5;
    float q_fall = smoothstep(1.55, 0.55, length(q_p));
    q_d *= q_fall;
    q_d *= 1.0 + fl_ff(q_p) * 1.8;
    return max(q_d, 0.0);
}
vec3 fl_palette(float q_t) {
    int q_m = int(floor(paletteMode + 0.5));
    float q_x = fract(q_t * max(colorCycles, 0.01));
    vec3 q_a; vec3 q_b; vec3 q_c;
    if (q_m == 1) { q_a = vec3(0.05, 0.0, 0.0); q_b = vec3(1.0, 0.32, 0.04);
                    q_c = vec3(1.0, 0.85, 0.45); }
    else if (q_m == 2) { q_a = vec3(0.0, 0.02, 0.08);
                         q_b = vec3(0.02, 0.35, 0.75);
                         q_c = vec3(0.55, 0.95, 1.0); }
    else if (q_m == 3) { q_a = colorA.rgb * 0.12; q_b = colorA.rgb;
                         q_c = colorB.rgb; }
    else if (q_m == 4) { q_a = vec3(0.02); q_b = vec3(0.55);
                         q_c = vec3(1.0); }
    else { q_a = vec3(0.03, 0.0, 0.09); q_b = vec3(0.62, 0.16, 0.85);
           q_c = vec3(1.0, 0.62, 0.25); }
    return q_x < 0.5 ? mix(q_a, q_b, q_x * 2.0)
                     : mix(q_b, q_c, q_x * 2.0 - 1.0);
}
vec4 fl_march(vec3 q_ro, vec3 q_rd, int q_steps, out float q_depth) {
    float q_b = dot(q_ro, q_rd);
    float q_c = dot(q_ro, q_ro) - 2.1;
    float q_disc = q_b * q_b - q_c;
    q_depth = 10.0;
    if (q_disc < 0.0) return vec4(0.0);
    float q_t0 = max(-q_b - sqrt(q_disc), clipNear * 0.01);
    float q_t1 = -q_b + sqrt(q_disc);
    if (q_t1 <= q_t0) return vec4(0.0);
    float q_dt = (q_t1 - q_t0) / float(q_steps);
    vec3 q_col = vec3(0.0);
    float q_alpha = 0.0;
    float q_jitter = fx_hash(gl_FragCoord.xy + vec2(seed));
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps || q_alpha > 0.985) break;
        float q_t = q_t0 + (float(q_i) + q_jitter) * q_dt;
        vec3 q_p = q_ro + q_rd * q_t;
        float q_trap;
        float q_d = fl_density(q_p, q_trap) * densityAmt * 0.01;
        if (q_d > 0.003) {
            float q_a = 1.0 - exp(-q_d * q_dt
                * (1.2 + absorptionAmt * 0.02));
            vec3 q_emit = fl_palette(q_trap * 0.55 + q_p.y * 0.22)
                * emissionAmt * 0.01 * (0.35 + q_d)
                * (0.82 + 0.36 * clamp(dot(normalize(q_p + vec3(0.001)),
                                           mb_light_dir()), 0.0, 1.0));
            q_col += (1.0 - q_alpha) * q_a * q_emit;
            if (q_depth > 9.0 && q_d > 0.32) q_depth = q_t;
            q_alpha += (1.0 - q_alpha) * q_a;
        }
    }
    return vec4(q_col, q_alpha);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = mb_layer_uv(uv);
    int q_fmt = int(floor(frameFormat + 0.5));
    vec2 q_e = q_l;
    if (q_fmt == 2) q_e = vec2(q_l.x, fract(q_l.y * 2.0));
    else if (q_fmt == 3) q_e = vec2(fract(q_l.x * 2.0), q_l.y);
    vec3 q_ro; vec3 q_rd;
    float q_zoom = max(camZoom, 1.0) * 0.01;
    if (q_fmt == 0) {
        float q_f = 1.0 / tan(radians(clamp(camFov, 15.0, 140.0)) * 0.5);
        vec2 q_p = vec2((q_e.x - 0.5) * 2.0 * mb_aspect(),
                        (0.5 - q_e.y) * 2.0);
        q_ro = vec3(0.0, 0.0, -3.1 / q_zoom) + mb_null_offset();
        q_rd = normalize(vec3(q_p, q_f));
    } else {
        float q_lon = (q_e.x - 0.5) * MB_TAU;
        float q_lat = (0.5 - q_e.y) * MB_PI;
        q_rd = vec3(cos(q_lat) * sin(q_lon), sin(q_lat),
                    cos(q_lat) * cos(q_lon));
        q_ro = -q_rd * (0.4 / q_zoom) + mb_null_offset() * 0.4;
    }
    q_rd = mb_roty(mb_rotx(q_rd, camRotX), camRotY);
    q_ro = mb_roty(mb_rotx(q_ro, camRotX), camRotY);
    if (recursiveZoom > 0.5) {
        float q_ph = fract(recursiveZoom * 0.01
            + aurea.time.x * abs(evoSpeed) * 0.004);
        q_ro *= exp(-q_ph * 1.1 * recursiveZoom * 0.01);
    }
    int q_q = int(floor(quality + 0.5));
    int q_steps = q_q == 0 ? 24 : (q_q == 1 ? 32 : (q_q == 2 ? 40 : 48));
    int q_mode = int(floor(renderMode + 0.5));
    float q_depth;
    vec4 q_col;
    if (q_mode == 2) {
        float q_d2;
        vec4 q_lc = fl_march(q_ro + vec3(-0.09, 0.0, 0.0), q_rd,
                             q_steps / 2, q_depth);
        vec4 q_rc = fl_march(q_ro + vec3(0.09, 0.0, 0.0), q_rd,
                             q_steps / 2, q_d2);
        q_col = vec4(q_lc.r, q_rc.g, q_rc.b,
                     max(q_lc.a, q_rc.a));
    } else if (q_mode == 4) {
        vec2 q_p = vec2((q_e.x - 0.5) * 2.0 * mb_aspect(),
                        (0.5 - q_e.y) * 2.0) * 1.15;
        vec3 q_slice = vec3(q_p, (crossDist * 0.01 - 0.5) * 2.2);
        q_slice = mb_roty(mb_rotx(q_slice, camRotX), camRotY);
        float q_trap;
        float q_d = fl_density(q_slice, q_trap) * densityAmt * 0.01;
        vec3 q_c = fl_palette(q_trap * 0.55) * q_d * emissionAmt * 0.01;
        q_col = vec4(q_c, clamp(q_d, 0.0, 1.0));
        q_depth = length(q_slice);
    } else {
        q_col = fl_march(q_ro, q_rd, q_steps, q_depth);
    }
    vec4 q_src = fx_src(uv);
    if (q_mode == 1) {
        float q_g = q_depth > 9.0 ? 0.0
            : clamp(1.0 - (q_depth - 1.6) / 2.6, 0.0, 1.0);
        return fx_out(vec4(vec3(q_g), max(q_col.a, q_g)));
    }
    if (q_mode == 3) {
        float q_lum = fx_luma(q_col.rgb);
        float q_bands = 3.0 + equilumaValue * 0.09;
        float q_q2 = floor(q_lum * q_bands) / q_bands;
        q_col.rgb *= q_lum > 0.001 ? q_q2 / q_lum : 0.0;
    }
    vec4 q_out = q_col + q_src * (1.0 - q_col.a) * 0.25;
    q_out.a = max(q_col.a, q_src.a * 0.25);
    return fx_out(vec4(max(q_out.rgb, vec3(0.0)),
                       clamp(q_out.a, 0.0, 1.0)));
}
""", BLUR_PASS, FINISH_PASS),
    margin=256, kind="shader3d", passes="render"))

# 9. FreeForm Pro ---------------------------------------------------------
PLUGINS.append(plug(
    "freeform-pro", "FreeForm Pro", "mettle", "Mettle",
    "3D mesh warp of the layer with displacement mapping, procedural "
    "terrain and water, generator replication and dynamic lighting.",
    [
        E("renderMode", "Render Mode",
          ["Full", "Shade", "Wireframe", "Depth"], 0),
        LI("dispMap", "Displacement Map Layer"),
        F("dispAmount", "Displacement Amount (%)", 55, -200, 200),
        F("dispMid", "Displacement Midpoint (%)", 50, 0, 100),
        F("dispSmooth", "Displacement Smooth (%)", 35, 0, 100),
        B("dispInvert", "Invert Displacement", False),
        E("procType", "Procedural Displacement",
          ["None", "Noise Terrain", "Water", "Ramp", "Sphere",
           "Curtain"], 1),
        F("procAmount", "Procedural Amount (%)", 45, 0, 200),
        F("procScale", "Procedural Scale (%)", 100, 5, 400),
        F("procSpeed", "Procedural Speed (Hz)", 0.12, 0, 3),
        F("posX", "Mesh Position X (%)", 0, -100, 100),
        F("posY", "Mesh Position Y (%)", 0, -100, 100),
        F("posZ", "Mesh Position Z (%)", 0, -100, 100),
        A("rotX", "Mesh Rotation X", 18),
        A("rotY", "Mesh Rotation Y", -14),
        A("rotZ", "Mesh Rotation Z"),
        F("meshScale", "Mesh Scale (%)", 92, 10, 300),
        F("bendAmount", "Bend (%)", 0, -100, 100),
        F("twistAmount", "Twist (%)", 0, -100, 100),
        F("bulgeAmount", "Bulge (%)", 0, -100, 100),
        F("waveAmount", "Wave Amount (%)", 0, 0, 100),
        F("waveSpeed", "Wave Speed (Hz)", 0.4, 0, 5),
        I("genCountX", "Generator Count X", 1, 1, 8),
        I("genCountY", "Generator Count Y", 1, 1, 8),
        F("genSpacing", "Generator Spacing (%)", 100, 20, 300),
        B("genMirror", "Generator Mirror", False),
        F("diffuseAmt", "Diffuse (%)", 85, 0, 200),
        F("specularAmt", "Specular (%)", 45, 0, 200),
        F("roughnessAmt", "Roughness (%)", 35, 0, 100),
        F("fresnelAmt", "Fresnel (%)", 40, 0, 200),
        F("envReflect", "Reflection (%)", 20, 0, 200),
        C("backColor", "Backside Colour", "#2A3440"),
        F("fogAmount", "Fog / Mist (%)", 0, 0, 100),
        C("fogColor", "Fog Colour", "#B8C8D8"),
        I("subdivisions", "Mesh Subdivisions", 48, 2, 128),
        L("centerNull", "Object Null (follow)", ["null"]),
        L("lightLayer", "Key Light Layer (follow)", ["light", "null"]),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("sampleBlur", "Sample Blur (px)", 0, 0, 100),
        I("seed", "Random Seed", 3, 0, 9999),
    ],
    [pr("Default"),
     pr("Mountain Terrain", procType=1, procAmount=95, dispAmount=70,
        rotX=38, rotY=-20, fogAmount=22),
     pr("Rippling Water", procType=2, procAmount=55, procSpeed=0.5,
        roughnessAmt=12, specularAmt=110, fresnelAmt=90),
     pr("Curved Ramp", procType=3, procAmount=80, bendAmount=35, rotX=24),
     pr("Sphere Wrap", procType=4, procAmount=90, rotY=28, envReflect=55),
     pr("Blowing Curtain", procType=5, procAmount=70, waveAmount=45,
        waveSpeed=0.7),
     pr("Displacement Portrait", dispAmount=110, procType=0, dispSmooth=55,
        rotX=10, rotY=-24),
     pr("Bent Billboard", bendAmount=72, rotY=-32, procAmount=18),
     pr("Twisted Ribbon", twistAmount=78, rotX=12, waveAmount=25),
     pr("Bulging Dome", bulgeAmount=85, procType=4, procAmount=40),
     pr("Generator Grid", genCountX=3, genCountY=3, genSpacing=88,
        meshScale=62, procAmount=35),
     pr("Mirrored Tiles", genCountX=2, genCountY=2, genMirror=True,
        meshScale=78),
     pr("Wireframe Mesh", renderMode=2, subdivisions=36, procAmount=60),
     pr("Shade Preview", renderMode=1, procType=1, procAmount=80, rotX=34)],
    (HELPER3D + r"""
float ff_height(vec2 q_uv) {
    float q_h = 0.0;
    if (dispMap_connected) {
        vec4 q_m = textureLod(dispMap, q_uv, 0.0);
        vec4 q_soft = fx_blur_tex(dispMap, q_uv, 24.0, 16);
        q_m = mix(q_m, q_soft, dispSmooth * 0.01);
        float q_lum = fx_luma(q_m.rgb) * q_m.a
            + (1.0 - q_m.a) * dispMid * 0.01;
        if (dispInvert > 0.5) q_lum = 1.0 - q_lum;
        q_h += (q_lum - dispMid * 0.01) * dispAmount * 0.01;
    }
    int q_t = int(floor(procType + 0.5));
    float q_amt = procAmount * 0.01;
    float q_sc = max(procScale * 0.01, 0.05);
    float q_time = aurea.time.x * procSpeed * MB_TAU;
    if (q_t == 1) {
        q_h += (mb_fbm3(vec3(q_uv * 5.0 * q_sc, seed * 0.13), 5) - 0.5)
            * q_amt * 1.5;
    } else if (q_t == 2) {
        vec2 q_p = q_uv * 9.0 * q_sc;
        q_h += (sin(q_p.x + q_time) + sin(q_p.y * 1.3 - q_time * 1.2)
            + sin((q_p.x + q_p.y) * 0.7 + q_time * 0.6)) / 3.0
            * q_amt * 0.45;
    } else if (q_t == 3) {
        q_h += (q_uv.x - 0.5) * q_amt * 1.1;
    } else if (q_t == 4) {
        vec2 q_c = (q_uv - 0.5) * vec2(mb_aspect(), 1.0) * 2.0;
        q_h += sqrt(clamp(1.0 - dot(q_c, q_c) * 0.55, 0.0, 1.0))
            * q_amt * 0.9;
    } else if (q_t == 5) {
        q_h += sin(q_uv.x * 22.0 * q_sc + q_time
                   + sin(q_uv.y * 6.0) * 1.4) * q_amt * 0.4
            * (0.4 + q_uv.y);
    }
    vec2 q_c2 = q_uv - 0.5;
    q_h += bulgeAmount * 0.01
        * exp(-dot(q_c2, q_c2) * 7.0) * 0.8;
    q_h += bendAmount * 0.01 * (q_c2.x * q_c2.x - 0.08) * 1.6;
    return q_h;
}
vec2 ff_deform(vec2 q_uv) {
    vec2 q_c = q_uv - 0.5;
    float q_tw = twistAmount * 0.01 * (q_c.y * 2.4);
    q_c = fx_rot(q_c, q_tw);
    float q_wave = waveAmount * 0.01;
    if (q_wave > 0.001) {
        float q_t = aurea.time.x * waveSpeed * MB_TAU;
        q_c.x += sin(q_c.y * 14.0 + q_t) * q_wave * 0.035;
        q_c.y += cos(q_c.x * 11.0 - q_t * 0.8) * q_wave * 0.028;
    }
    return q_c + 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = mb_layer_uv(uv);
    vec3 q_null = mb_null_offset();
    vec2 q_p = (q_l - 0.5) * vec2(mb_aspect(), 1.0);
    q_p -= vec2(posX, -posY) * 0.004 + q_null.xy * 0.35;
    float q_scale = max(meshScale, 1.0) * 0.01
        * (1.0 + posZ * 0.004 + q_null.z * 0.3);
    q_p /= max(q_scale, 0.05);
    // Inverse plane rotation (perspective-ish foreshortening).
    float q_cy = cos(rotY); float q_sy = sin(rotY);
    float q_cx = cos(rotX); float q_sx = sin(rotX);
    vec2 q_q = fx_rot(q_p, -rotZ);
    float q_persp = 1.0 + q_q.x * q_sy * 0.55 + q_q.y * q_sx * 0.55;
    q_q = vec2(q_q.x / max(abs(q_cy), 0.18),
               q_q.y / max(abs(q_cx), 0.18)) * q_persp;
    vec2 q_muv = q_q / vec2(mb_aspect(), 1.0) + 0.5;
    // Generator replication.
    float q_gx = max(float(genCountX), 1.0);
    float q_gy = max(float(genCountY), 1.0);
    if (q_gx > 1.01 || q_gy > 1.01) {
        vec2 q_g = (q_muv - 0.5) * vec2(q_gx, q_gy)
            / max(genSpacing * 0.01, 0.05) + 0.5;
        vec2 q_cell = floor(q_g);
        vec2 q_frac = fract(q_g);
        if (genMirror > 0.5) {
            if (mod(q_cell.x, 2.0) > 0.5) q_frac.x = 1.0 - q_frac.x;
            if (mod(q_cell.y, 2.0) > 0.5) q_frac.y = 1.0 - q_frac.y;
        }
        q_muv = q_frac;
    }
    q_muv = ff_deform(q_muv);
    float q_sub = max(float(subdivisions), 2.0);
    vec2 q_quant = (floor(q_muv * q_sub) + 0.5) / q_sub;
    vec2 q_huv = mix(q_muv, q_quant,
                     clamp(24.0 / q_sub, 0.0, 0.85));
    // Parallax displacement march (inverse mapping).
    vec2 q_view = vec2(q_sy, -q_sx) * 0.55;
    vec2 q_suv = q_huv;
    float q_h = ff_height(q_suv);
    for (int q_i = 0; q_i < 10; ++q_i) {
        q_suv = q_huv - q_view * q_h * 0.16;
        q_h = ff_height(q_suv);
    }
    float q_eps = 1.5 / max(aurea.layer.x, 64.0);
    float q_hx = ff_height(q_suv + vec2(q_eps, 0.0));
    float q_hy = ff_height(q_suv + vec2(0.0, q_eps));
    vec3 q_nrm = normalize(vec3(-(q_hx - q_h) / q_eps * 0.012,
                                (q_hy - q_h) / q_eps * 0.012, 1.0));
    q_nrm = mb_roty(mb_rotx(q_nrm, rotX * 0.55), rotY * 0.55);
    vec2 q_src_uv = aurea_uv_from_layer(clamp(q_suv, -0.25, 1.25));
    vec4 q_tex = fx_src(q_src_uv);
    float q_inside = step(0.0, q_suv.x) * step(q_suv.x, 1.0)
        * step(0.0, q_suv.y) * step(q_suv.y, 1.0);
    float q_back = (q_cy < 0.0 || q_cx < 0.0) ? 1.0 : 0.0;
    vec3 q_albedo = mix(fx_straight(q_tex).rgb, backColor.rgb, q_back);
    vec3 q_light = mb_light_dir();
    float q_diff = clamp(dot(q_nrm, q_light), 0.0, 1.0);
    vec3 q_view3 = vec3(0.0, 0.0, 1.0);
    vec3 q_half = normalize(q_light + q_view3);
    float q_shin = mix(90.0, 6.0, roughnessAmt * 0.01);
    float q_spec = pow(clamp(dot(q_nrm, q_half), 0.0, 1.0), q_shin)
        * specularAmt * 0.01;
    float q_fres = pow(1.0 - clamp(q_nrm.z, 0.0, 1.0), 3.0)
        * fresnelAmt * 0.01;
    vec2 q_refl_uv = clamp(q_suv + q_nrm.xy * 0.22, 0.0, 1.0);
    vec3 q_env = fx_straight(fx_src(aurea_uv_from_layer(q_refl_uv))).rgb;
    vec3 q_col = q_albedo * (0.28 + diffuseAmt * 0.01 * q_diff)
        + vec3(q_spec) + q_env * q_fres * envReflect * 0.01 * 2.2;
    int q_mode = int(floor(renderMode + 0.5));
    if (q_mode == 1) q_col = vec3(0.18 + 0.82 * q_diff)
        * (0.55 + 0.45 * clamp(q_h + 0.5, 0.0, 1.0));
    else if (q_mode == 3) q_col = vec3(clamp(q_h * 0.8 + 0.5, 0.0, 1.0));
    if (q_mode == 2) {
        vec2 q_grid = abs(fract(q_muv * q_sub) - 0.5);
        float q_line = 1.0 - smoothstep(0.40, 0.5, max(q_grid.x, q_grid.y));
        q_col = mix(q_col * 0.35, vec3(0.75, 0.92, 1.0), q_line);
    }
    float q_fog = fogAmount * 0.01
        * clamp(0.45 - q_h * 0.5 + length(q_p) * 0.35, 0.0, 1.0);
    q_col = mix(q_col, fogColor.rgb, q_fog);
    float q_alpha = q_inside * max(q_tex.a, q_back);
    if (q_mode == 2 || q_mode == 1 || q_mode == 3)
        q_alpha = q_inside;
    vec4 q_src = fx_src(uv);
    vec4 q_out = vec4(q_col * q_alpha, q_alpha)
        + q_src * (1.0 - q_alpha) * 0.0;
    return fx_out(vec4(max(q_out.rgb, vec3(0.0)),
                       clamp(q_out.a, 0.0, 1.0)));
}
""", BLUR_PASS, FINISH_PASS),
    margin=192, kind="shader3d", passes="render"))

# 10. ShapeShifter AE -----------------------------------------------------
PLUGINS.append(plug(
    "shapeshifter", "ShapeShifter AE", "mettle", "Mettle",
    "Organic 3D text and logos: extrudes the layer alpha with bevels, "
    "bend, bulge and twist deformations, materials and reflections.",
    [
        E("renderMode", "Render Mode",
          ["Full", "Xray", "Normals", "UV", "Depth", "Points"], 0),
        LI("shapeB", "Morph Target Layer"),
        F("morphAmount", "Morph Amount (%)", 0, 0, 100),
        F("extrudeDepth", "Extrude Depth (%)", 55, 0, 200),
        F("bevelWidth", "Bevel Width (px)", 18, 0, 120),
        F("bevelDepth", "Bevel Depth (%)", 45, 0, 200),
        E("bevelProfile", "Bevel Profile",
          ["Round", "Linear", "Concave", "Convex", "Step"], 0),
        F("inflateAmt", "Inflate (%)", 25, -100, 200),
        F("bendAmount", "Bend (%)", 0, -100, 100),
        F("bulgeAmount", "Bulge (%)", 0, -100, 100),
        F("twistAmount", "Twist (%)", 0, -100, 100),
        F("dispNoiseAmt", "Displacement Noise (%)", 0, 0, 100),
        F("dispNoiseScale", "Displacement Noise Scale (%)", 100, 5, 400),
        C("faceColor", "Face Colour", "#E8EDF2"),
        F("faceFromLayer", "Face From Layer (%)", 85, 0, 100),
        C("bevelColor", "Bevel Colour", "#FFC46B"),
        C("sideColor", "Side Colour", "#3A4656"),
        F("roughnessAmt", "Roughness (%)", 30, 0, 100),
        F("specularAmt", "Specular (%)", 55, 0, 200),
        F("fresnelAmt", "Fresnel (%)", 45, 0, 200),
        F("envReflect", "Reflection (%)", 30, 0, 200),
        I("genCountX", "Generator Count X", 1, 1, 8),
        I("genCountY", "Generator Count Y", 1, 1, 8),
        F("genSpacing", "Generator Spacing (%)", 100, 20, 300),
        B("genMirror", "Generator Mirror", False),
        A("rotX", "Rotation X", 12),
        A("rotY", "Rotation Y", -18),
        F("objScale", "Object Scale (%)", 94, 10, 300),
        F("fogAmount", "Fog / Mist (%)", 0, 0, 100),
        C("fogColor", "Fog Colour", "#B8C8D8"),
        F("pointsSize", "Points Size (px)", 6, 1, 40),
        L("centerNull", "Object Null (follow)", ["null"]),
        L("lightLayer", "Key Light Layer (follow)", ["light", "null"]),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("sampleBlur", "Sample Blur (px)", 0, 0, 100),
        I("seed", "Random Seed", 5, 0, 9999),
    ],
    [pr("Default"),
     pr("Chrome Logo", faceColor="#DDE6EE", bevelColor="#FFFFFF",
        sideColor="#5A6B7D", envReflect=85, roughnessAmt=10,
        specularAmt=120),
     pr("Gold Bevel Title", bevelColor="#FFB62E", bevelWidth=30,
        bevelDepth=85, faceColor="#FFF3D6"),
     pr("Deep Extrude", extrudeDepth=150, rotY=-34, sideColor="#24303E"),
     pr("Inflated Balloon Text", inflateAmt=120, bevelProfile=0,
        bevelWidth=42, faceColor="#FF8FA3"),
     pr("Bent Logo Arc", bendAmount=68, rotX=18),
     pr("Bulged Badge", bulgeAmount=85, inflateAmt=55),
     pr("Twisted Ribbon Logo", twistAmount=72, extrudeDepth=80),
     pr("Organic Noise Surface", dispNoiseAmt=65, dispNoiseScale=140,
        roughnessAmt=62),
     pr("Generator Logo Wall", genCountX=3, genCountY=2, genSpacing=90,
        objScale=66),
     pr("Mirrored Generator", genCountX=2, genCountY=2, genMirror=True,
        objScale=80),
     pr("Xray Render", renderMode=1, fresnelAmt=130),
     pr("Points Render", renderMode=5, pointsSize=9),
     pr("Normals Render", renderMode=2, extrudeDepth=90)],
    (HELPER3D + r"""
float ss_alpha(vec2 q_luv) {
    vec4 q_a = fx_src(aurea_uv_from_layer(q_luv));
    float q_alpha = q_a.a;
    if (shapeB_connected && morphAmount > 0.5) {
        float q_b = textureLod(shapeB, q_luv, 0.0).a;
        q_alpha = mix(q_alpha, q_b, morphAmount * 0.01);
    }
    return q_alpha;
}
float ss_blur_alpha(vec2 q_luv, float q_radius_px) {
    if (q_radius_px < 0.5) return ss_alpha(q_luv);
    float q_sum = 0.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius_px * sqrt((float(q_i) + 0.5) / 12.0);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_r
            / max(aurea.layer.xy, vec2(1.0));
        q_sum += ss_alpha(q_luv + q_off);
    }
    return q_sum / 12.0;
}
float ss_height(vec2 q_luv) {
    float q_bw = max(bevelWidth, 0.5);
    float q_soft = ss_blur_alpha(q_luv, q_bw);
    float q_hard = ss_alpha(q_luv);
    float q_d = clamp((q_soft - 0.5) * 2.0, -1.0, 1.0);
    int q_p = int(floor(bevelProfile + 0.5));
    float q_prof;
    float q_x = clamp(q_d * 0.5 + 0.5, 0.0, 1.0);
    if (q_p == 1) q_prof = q_x;
    else if (q_p == 2) q_prof = q_x * q_x;
    else if (q_p == 3) q_prof = sqrt(q_x);
    else if (q_p == 4) q_prof = floor(q_x * 4.0) / 4.0;
    else q_prof = sin(q_x * MB_PI * 0.5);
    float q_h = q_hard * extrudeDepth * 0.01
        + q_prof * bevelDepth * 0.01 * 0.6
        + q_soft * inflateAmt * 0.01 * 0.55;
    if (dispNoiseAmt > 0.5) {
        float q_n = mb_fbm3(vec3(q_luv * 6.0
            * max(dispNoiseScale * 0.01, 0.05), seed * 0.17), 4);
        q_h += (q_n - 0.5) * dispNoiseAmt * 0.01 * q_hard;
    }
    return q_h;
}
vec2 ss_deform(vec2 q_luv) {
    vec2 q_c = q_luv - 0.5;
    q_c.y += bendAmount * 0.01 * (q_c.x * q_c.x - 0.08) * 0.9;
    float q_bulge = bulgeAmount * 0.01;
    q_c *= 1.0 - q_bulge * exp(-dot(q_c, q_c) * 6.0) * 0.35;
    q_c = fx_rot(q_c, twistAmount * 0.01 * q_c.y * 2.2);
    return q_c + 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = mb_layer_uv(uv);
    vec3 q_null = mb_null_offset();
    vec2 q_p = (q_l - 0.5) * vec2(mb_aspect(), 1.0);
    q_p -= q_null.xy * 0.35;
    q_p /= max(objScale * 0.01, 0.05);
    float q_cy = cos(rotY); float q_sy = sin(rotY);
    float q_cx = cos(rotX); float q_sx = sin(rotX);
    float q_persp = 1.0 + q_p.x * q_sy * 0.5 + q_p.y * q_sx * 0.5;
    vec2 q_q = vec2(q_p.x / max(abs(q_cy), 0.2),
                    q_p.y / max(abs(q_cx), 0.2)) * q_persp;
    vec2 q_muv = q_q / vec2(mb_aspect(), 1.0) + 0.5;
    float q_gx = max(float(genCountX), 1.0);
    float q_gy = max(float(genCountY), 1.0);
    if (q_gx > 1.01 || q_gy > 1.01) {
        vec2 q_g = (q_muv - 0.5) * vec2(q_gx, q_gy)
            / max(genSpacing * 0.01, 0.05) + 0.5;
        vec2 q_cell = floor(q_g);
        vec2 q_frac = fract(q_g);
        if (genMirror > 0.5) {
            if (mod(q_cell.x, 2.0) > 0.5) q_frac.x = 1.0 - q_frac.x;
            if (mod(q_cell.y, 2.0) > 0.5) q_frac.y = 1.0 - q_frac.y;
        }
        q_muv = q_frac;
    }
    q_muv = ss_deform(q_muv);
    // Extruded silhouette: march back along view offset through depth.
    vec2 q_view = vec2(q_sy, -q_sx) * 0.14;
    float q_best_h = -10.0;
    vec2 q_best_uv = q_muv;
    float q_depth_span = extrudeDepth * 0.01 + bevelDepth * 0.006 + 0.4;
    for (int q_i = 0; q_i < 14; ++q_i) {
        float q_t = float(q_i) / 13.0;
        vec2 q_cand = q_muv + q_view * q_t * q_depth_span;
        float q_h = ss_height(q_cand) - q_t * q_depth_span;
        if (q_h > q_best_h) { q_best_h = q_h; q_best_uv = q_cand; }
    }
    float q_eps = 1.5 / max(aurea.layer.x, 64.0);
    float q_h0 = ss_height(q_best_uv);
    float q_hx = ss_height(q_best_uv + vec2(q_eps, 0.0));
    float q_hy = ss_height(q_best_uv + vec2(0.0, q_eps));
    vec3 q_nrm = normalize(vec3(-(q_hx - q_h0) / q_eps * 0.010,
                                (q_hy - q_h0) / q_eps * 0.010, 1.0));
    q_nrm = mb_roty(mb_rotx(q_nrm, rotX * 0.5), rotY * 0.5);
    float q_alpha_hard = ss_alpha(q_best_uv);
    float q_soft = ss_blur_alpha(q_best_uv, max(bevelWidth, 0.5));
    float q_cov = clamp(max(q_alpha_hard, q_soft * 1.15), 0.0, 1.0);
    q_cov *= step(-0.15, q_muv.x) * step(q_muv.x, 1.15)
        * step(-0.15, q_muv.y) * step(q_muv.y, 1.15);
    vec4 q_tex = fx_src(aurea_uv_from_layer(clamp(q_best_uv, 0.0, 1.0)));
    vec3 q_face = mix(faceColor.rgb, fx_straight(q_tex).rgb,
                      faceFromLayer * 0.01);
    float q_slope = 1.0 - clamp(q_nrm.z, 0.0, 1.0);
    float q_bevel_mix = smoothstep(0.08, 0.45, q_slope)
        * (1.0 - smoothstep(0.55, 0.9, q_slope));
    float q_side_mix = smoothstep(0.5, 0.9, q_slope);
    vec3 q_albedo = mix(q_face, bevelColor.rgb, q_bevel_mix);
    q_albedo = mix(q_albedo, sideColor.rgb, q_side_mix);
    vec3 q_light = mb_light_dir();
    float q_diff = clamp(dot(q_nrm, q_light), 0.0, 1.0);
    vec3 q_half = normalize(q_light + vec3(0.0, 0.0, 1.0));
    float q_shin = mix(100.0, 7.0, roughnessAmt * 0.01);
    float q_spec = pow(clamp(dot(q_nrm, q_half), 0.0, 1.0), q_shin)
        * specularAmt * 0.01;
    float q_fres = pow(1.0 - clamp(q_nrm.z, 0.0, 1.0), 3.0)
        * fresnelAmt * 0.01;
    vec2 q_refl_uv = clamp(q_best_uv + q_nrm.xy * 0.2, 0.0, 1.0);
    vec3 q_env = fx_straight(fx_src(aurea_uv_from_layer(q_refl_uv))).rgb;
    vec3 q_col = q_albedo * (0.3 + 0.85 * q_diff) + vec3(q_spec)
        + q_env * q_fres * envReflect * 0.01 * 2.0;
    int q_mode = int(floor(renderMode + 0.5));
    if (q_mode == 1) {
        q_col = vec3(0.35, 0.75, 1.0) * (0.25 + q_fres * 1.8
            + q_slope * 0.7);
    } else if (q_mode == 2) {
        q_col = q_nrm * 0.5 + 0.5;
    } else if (q_mode == 3) {
        q_col = vec3(q_best_uv, 0.35);
    } else if (q_mode == 4) {
        q_col = vec3(clamp(q_h0 * 0.55 + 0.25, 0.0, 1.0));
    } else if (q_mode == 5) {
        vec2 q_cell = fract(q_muv * aurea.layer.xy
            / max(pointsSize * 2.2, 2.0)) - 0.5;
        float q_dot = 1.0 - smoothstep(0.28, 0.42, length(q_cell));
        q_cov *= q_dot;
    }
    float q_fog = fogAmount * 0.01
        * clamp(0.5 - q_h0 * 0.4 + length(q_p) * 0.3, 0.0, 1.0);
    q_col = mix(q_col, fogColor.rgb, q_fog);
    vec4 q_out = vec4(q_col * q_cov, q_cov);
    return fx_out(vec4(max(q_out.rgb, vec3(0.0)),
                       clamp(q_out.a, 0.0, 1.0)));
}
""", BLUR_PASS, FINISH_PASS),
    margin=192, kind="shader3d", passes="render"))

if __name__ == "__main__":
    write_plugins(PLUGINS)
