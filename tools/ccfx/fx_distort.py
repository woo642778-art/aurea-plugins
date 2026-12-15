"""CC Distort (v3: full CycoreFX HD control set).

Every warp is written as an exact inverse mapping in layer pixels and resampled with q_warp (sharp Catmull-Rom
where the mapping magnifies, up to 16 anisotropic taps where it minifies) or, where the mapping is piecewise
(tiles), with cc_warpj and its analytic Jacobian. Layer edges, gaps and tile borders are anti-aliased from their
distance in output pixels (cc_cover / cc_aa), so nothing is jagged at any angle.

Bend It solves the arc exactly (polar inverse around the centre of curvature, rigid continuation past the end
point); Page Turn is a cylinder curl with four layers composited front to back (flipped flat back, back and
front of the cylinder, flat page) with shading and a contact shadow; Power Pin inverts the exact homography
(or the bilinear patch); Smear inverts its displacement by damped fixed-point iteration so the drag never
tears; Tiler minifies through a gaussian pyramid. Blobbylize uses the shared height-field pipeline.
"""
from lib import F, A, PT, C, B, E, LI, PROPERTY_OPTIONS, vis
from qlib import blur_pyramid
from cc_common import G, fx, light_params, light_eval, bump_graph, BUMP_READ


def single(body, margin=0):
    return G().final(body)


# ---------------------------------------------------------------- Bend It
BEND_IT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    vec2 q_S = cc_lp(startPoint); vec2 q_E = cc_lp(endPoint);
    float q_L = max(length(q_E - q_S), 1.0);
    vec2 q_a = (q_E - q_S) / q_L; vec2 q_n = vec2(-q_a.y, q_a.x);
    float q_th = bend / 100.0 * 1.5707963;
    if (cc_i(distortMode) == 0) q_th = clamp(q_th, -3.1415, 3.1415);
    if (q_th < 0.0) { q_n = -q_n; q_th = -q_th; }
    int q_pre = cc_i(renderPrestart);
    float q_us = dot(q_q - q_S, q_a);
    // Mirror: the region before Start shows the bent Start..End part reflected across the Start line
    bool q_mir = q_pre == 3 && q_us < 0.0;
    if (q_mir) { q_q -= 2.0 * q_us * q_a; q_us = -q_us; }
    vec2 q_src = q_q;
    float q_keep = 1.0;
    if (q_th > 1e-4) {
        float q_R = q_L / q_th;
        vec2 q_C = q_S + q_n * q_R;
        vec2 q_w = q_q - q_C;
        float q_rho = length(q_w);
        float q_ph = atan(dot(q_w, q_a), -dot(q_w, q_n));
        vec2 q_PE = q_S + q_R * (q_a * sin(q_th) + q_n * (1.0 - cos(q_th)));
        vec2 q_TE = q_a * cos(q_th) + q_n * sin(q_th);
        vec2 q_NE = -q_a * sin(q_th) + q_n * cos(q_th);
        float q_ue = dot(q_q - q_PE, q_TE);
        if (q_ph >= 0.0 && q_ph <= q_th) {
            q_src = q_S + q_a * (q_ph * q_R) + q_n * (q_R - q_rho);
        } else if (q_ue > 0.0) {
            q_src = q_S + q_a * (q_L + q_ue) + q_n * dot(q_q - q_PE, q_NE);
        } else if (q_us <= 0.0) {
            if (q_pre == 2) q_src = q_S + q_a * (q_ph * q_R) + q_n * (q_R - q_rho);
            else if (q_pre == 0) q_keep = 0.0;
        } else {
            q_keep = 0.0;
        }
    } else if (q_us < 0.0 && q_pre == 0) {
        q_keep = 0.0;
    }
    if (q_mir) q_src -= 2.0 * dot(q_src - q_S, q_a) * q_a;
    vec2 q_luv = q_src / aurea.layer.xy;
    float q_pk = q_pre == 0 ? cc_aa(-q_us * aurea.layer.z) : 1.0;
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv) * q_keep * mix(1.0, q_pk, step(0.5, q_keep));
}
"""

# ---------------------------------------------------------------- Bender
BENDER = r"""
float bd_f(float q_t, int q_s) {
    if (q_s == 0) return q_t <= 0.0 ? 0.0 : (q_t <= 1.0 ? q_t * q_t : 1.0 + 2.0 * (q_t - 1.0));
    if (q_s == 1) { float q_c = clamp(q_t, 0.0, 1.0); return 0.5 - 0.5 * cos(6.2831853 * q_c); }
    if (q_s == 2) return q_t <= 0.0 ? 0.0 : q_t;
    float q_c = clamp(q_t, 0.0, 1.0); return q_c * q_c * (3.0 - 2.0 * q_c);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    vec2 q_B = cc_lp(basePoint); vec2 q_T = cc_lp(topPoint);
    float q_L = max(length(q_T - q_B), 1.0);
    vec2 q_a = (q_T - q_B) / q_L; vec2 q_n = vec2(-q_a.y, q_a.x);
    float q_t = dot(q_q - q_B, q_a) / q_L;
    float q_D = amount / 100.0 * (adjustToDistance > 0.5 ? q_L * 0.5 : 400.0);
    vec2 q_src = q_q + q_n * q_D * bd_f(q_t, cc_i(style));
    vec2 q_luv = q_src / aurea.layer.xy;
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
}
"""


def bender():
    return fx("bender", "CC Bender", "Distort",
              "Bends the layer sideways between a base and a top point. Bend (parabolic, continues straight past "
              "the top), Marilyn (bulges between fixed ends), Sharp (kink at the base) and Boxer (smooth S). Exact "
              "inverse shear with high-quality resampling and anti-aliased edges.",
              [F("amount", "Amount", 25, -100, 100), E("style", "Style", ["Bend", "Marilyn", "Sharp", "Boxer"]),
               B("adjustToDistance", "Adjust To Distance", True), PT("topPoint", "Top", (0.5, 0.05)),
               PT("basePoint", "Base", (0.5, 0.95))],
              single(BENDER), margin=400)


# ---------------------------------------------------------------- Blobbylize
BLOB_FINAL = BUMP_READ + light_eval() + r"""
vec4 aurea_main(vec2 uv) {
    float q_sig = softness * 0.6 + 0.7;
    vec3 q_b = cc_bump(bbv, uv);
    float q_H = q_sig * 2.6;
    vec3 q_n = normalize(vec3(-q_b.yz * q_H, 1.0));
    vec2 q_off = -q_n.xy * q_sig * 1.6;
    vec2 q_su = uv + aurea_px_to_uv(q_off);
    vec4 q_c = q_warp(aurea_source, q_su);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_cut = cutAway * 0.01;
    float q_d = q_b.x - q_cut;
    float q_al = q_cut <= 0.0 ? 1.0 : cc_aa(-q_d / max(fwidth(q_d), 1e-5));
    vec3 q_lit = cc_light(q_s.rgb, q_n, cc_lp(uv));
    float q_a = q_s.a * q_al;
    return vec4(max(q_lit, 0.0) * q_a, q_a);
}
"""


def blobbylize():
    g, h = bump_graph("blobLayer")
    passes = g.final(BLOB_FINAL, [h])
    return fx("blobbylize", "CC Blobbylize", "Distort",
              "Turns the layer (or a blob layer's property) into shiny liquid blobs. The property map is blurred "
              "by an exact gaussian of the Softness, its continuous gradient bends the surface normals, refracts "
              "the layer and lights it with an energy-normalised GGX model; Cut Away trims the thin parts with an "
              "anti-aliased edge. Using AE Lights lights it from a linked scene light (AE Light Layer).",
              [LI("blobLayer", "Blob Layer"), E("property", "Property", PROPERTY_OPTIONS, 3),
               F("softness", "Softness", 20, 0, 100), F("cutAway", "Cut Away", 0, 0, 100)]
              + light_params(), passes, margin=60, kind="shader3d",
              presets=[{"id": "liquid-chrome", "name": "Liquid Chrome", "set": {"softness": 35, "metal": 100,
                                                                              "roughness": 6, "specular": 90}},
                       {"id": "jelly", "name": "Jelly", "set": {"softness": 50, "metal": 0, "roughness": 25,
                                                               "cutAway": 20}}])


# ---------------------------------------------------------------- Flo Motion
FLO = r"""
vec2 fm_knot(vec2 q_p, vec2 q_k, float q_amt, float q_e) {
    vec2 q_d = q_p - q_k; float q_r = length(q_d);
    float q_R0 = 0.35 * min(aurea.layer.x, aurea.layer.y);
    float q_g = pow(1.0 / (1.0 + (q_r / q_R0) * (q_r / q_R0)), q_e);
    float q_s = 1.0 + clamp(q_amt * 0.01, -0.95, 4.0) * q_g;
    return q_k + q_d * q_s;
}
vec4 fm_sample(vec2 q_q) {
    float q_fine = finerControls > 0.5 ? 0.05 : 1.0;
    // Falloff 0 = most concentrated, 10 = nearly no falloff
    float q_e = 1.0 / (0.25 + 0.75 * max(falloff, 0.0));
    vec2 q_p = fm_knot(q_q, cc_lp(knot2), amount2 * q_fine, q_e);
    q_p = fm_knot(q_p, cc_lp(knot1), amount1 * q_fine, q_e);
    vec2 q_luv = q_p / aurea.layer.xy;
    if (tileEdges > 0.5) {
        vec2 q_m = 1.0 - abs(1.0 - mod(q_luv, 2.0));
        q_m = clamp(q_m, 0.5 / aurea.layer.xy, 1.0 - 0.5 / aurea.layer.xy);
        return q_warp(aurea_source, aurea_uv_from_layer(q_m));
    }
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
}
vec4 aurea_main(vec2 uv) {
    // Antialiasing Low / Medium / High = 1 / 2x2 / 3x3 rotated-grid sub-samples of the vortex mapping
    int q_n = cc_i(antialiasing) + 1;
    vec2 q_q = cc_lp(uv);
    if (q_n == 1) return fm_sample(q_q);
    vec4 q_acc = vec4(0.0);
    float q_o = 1.0 / aurea.layer.z;
    for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
        if (q_i >= q_n || q_j >= q_n) continue;
        vec2 q_s = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_n) - 0.5;
        q_s = vec2(q_s.x * 0.894 - q_s.y * 0.447, q_s.x * 0.447 + q_s.y * 0.894);
        q_acc += fm_sample(q_q + q_s * q_o);
    }
    return q_acc / float(q_n * q_n);
}
"""

# ---------------------------------------------------------------- Griddler
GRIDDLER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    float q_ts = max(tileSize * 0.01 * aurea.layer.x, 2.0);
    vec2 q_c = (floor(q_q / q_ts) + 0.5) * q_ts;
    vec2 q_sc = max(vec2(horizontalScale, verticalScale) * 0.01, vec2(0.01));
    float q_cs = cos(rotation); float q_sn = sin(rotation);
    mat2 q_Ri = mat2(q_cs, -q_sn, q_sn, q_cs);
    vec2 q_l = (q_Ri * (q_q - q_c)) / q_sc;
    vec2 q_src = q_c + q_l;
    float q_o = 1.0 / aurea.layer.z;
    vec2 q_jx = (q_Ri * vec2(q_o, 0.0)) / q_sc; vec2 q_jy = (q_Ri * vec2(0.0, q_o)) / q_sc;
    vec2 q_luv = q_src / aurea.layer.xy;
    vec4 q_col = cc_warpj(aurea_source, aurea_uv_from_layer(q_luv), aurea_px_to_uv(q_jx), aurea_px_to_uv(q_jy));
    float q_cov = cc_coverj(q_luv, abs(q_jx) + abs(q_jy));
    float q_in = 1.0;
    if (cutTiles > 0.5) {
        vec2 q_dd = abs(q_l) - vec2(q_ts * 0.5);
        float q_sd = (length(max(q_dd, 0.0)) + min(max(q_dd.x, q_dd.y), 0.0)) * min(q_sc.x, q_sc.y);
        vec2 q_dc = abs(q_q - q_c) - vec2(q_ts * 0.5);
        q_in = cc_aa(q_sd * aurea.layer.z) * cc_aa(max(q_dc.x, q_dc.y) * aurea.layer.z + 0.5);
    }
    return q_col * q_cov * q_in;
}
"""

# ---------------------------------------------------------------- Lens
LENS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    vec2 q_c = cc_lp(center);
    float q_R = max(size * 0.01 * 0.5 * min(aurea.layer.x, aurea.layer.y), 1.0);
    vec2 q_d = q_q - q_c; float q_r = length(q_d);
    float q_x = min(q_r / q_R, 1.0);
    float q_cv = clamp(convergence * 0.01, -1.0, 1.0);
    float q_xs;
    if (q_cv >= 0.0) {
        // ball lens: refraction through a sphere (small x magnified, rim compressed); exact at cv = 1
        float q_k = 1.0 + 2.2 * q_cv;
        q_xs = mix(q_x, (exp(q_k * q_x) - 1.0) / (exp(q_k) - 1.0), q_cv);
    } else {
        q_xs = pow(q_x, 1.0 / (1.0 - 0.75 * q_cv));
    }
    vec2 q_src = q_c + (q_r > 1e-4 ? q_d / q_r : vec2(0.0)) * q_xs * q_R;
    vec2 q_luv = q_src / aurea.layer.xy;
    vec4 q_col = q_warp(aurea_source, aurea_uv_from_layer(q_luv));
    return q_col * cc_cover(q_luv) * cc_aa((q_r - q_R) * aurea.layer.z);
}
"""

# ---------------------------------------------------------------- Page Turn
PAGE = r"""
vec4 pt_tex(vec2 q_p) { return q_warp(aurea_source, aurea_uv_from_layer(q_p / aurea.layer.xy)); }
float pt_cov(vec2 q_p) { return cc_cover(q_p / aurea.layer.xy); }
vec4 pt_back(vec2 q_p, vec2 q_bp, vec4 q_front) {
    vec4 q_b = backPage_connected ? texture(backPage, aurea_uv_from_layer(q_bp / aurea.layer.xy)) : vec4(paperColor.rgb, 1.0);
    vec4 q_bs = q_b.a > 1e-5 ? q_b / q_b.a : vec4(paperColor.rgb, 1.0);
    vec4 q_fs = q_front.a > 1e-5 ? q_front / q_front.a : vec4(0.0);
    vec3 q_c = mix(q_fs.rgb, q_bs.rgb, clamp(backOpacity * 0.01, 0.0, 1.0));
    return vec4(q_c * q_front.a, q_front.a);
}
vec4 aurea_main(vec2 uv) {
    const float q_PI = 3.14159265;
    vec2 q_q = cc_lp(uv);
    vec2 q_F = cc_lp(foldPosition);
    vec2 q_n = vec2(sin(foldDirection), -cos(foldDirection));
    float q_R = max(foldRadius, 1.0);
    int q_ui = cc_i(controls);
    if (q_ui > 0) {
        // corner UI: Fold Position is where the chosen corner lands; the fold is placed so the curl carries it there
        vec2 q_C = vec2(q_ui == 2 || q_ui == 4 ? aurea.layer.x : 0.0, q_ui >= 3 ? aurea.layer.y : 0.0);
        vec2 q_P = q_F; vec2 q_dv = q_C - q_P; float q_dl = length(q_dv);
        q_n = q_dl > 1e-3 ? q_dv / q_dl : vec2(0.7071);
        q_F = q_P + q_n * (q_dl - 3.14159265 * q_R) * 0.5;
    }
    float q_d = dot(q_q - q_F, q_n);
    float q_z = aurea.layer.z;
    vec3 q_L3 = normalize(vec3(sin(lightDirection), -cos(lightDirection), 1.1));
    vec3 q_H = normalize(q_L3 + vec3(0.0, 0.0, 1.0));
    int q_mode = cc_i(renderMode);
    // flat side (d <= 0): flipped back on top (z = 2R) over the flat page
    float q_wFlat = cc_aa(q_d * q_z);
    vec4 q_o = vec4(0.0);
    if (q_wFlat > 0.0) {
        vec2 q_pA = q_q + q_n * (q_PI * q_R - 2.0 * q_d);
        vec4 q_A = pt_back(q_pA, q_q - q_n * q_PI * q_R, pt_tex(q_pA)) * pt_cov(q_pA);
        q_A.rgb *= 0.88 + 0.12 * q_L3.z;
        // flat page with the shadow of the flipped part and a contact darkening at the crease
        vec2 q_l2 = normalize(q_L3.xy + 1e-6) ;
        vec2 q_qs = q_q + q_l2 * (2.0 * q_R) * (length(q_L3.xy) / q_L3.z);
        float q_ds = dot(q_qs - q_F, q_n);
        vec2 q_pS = q_qs + q_n * (q_PI * q_R - 2.0 * q_ds);
        float q_sh = pt_tex(q_pS).a * pt_cov(q_pS) * step(q_ds, 0.0);
        float q_ao = 1.0 - 0.35 * exp(q_d / (0.6 * q_R));
        vec4 q_D = pt_tex(q_q) * pt_cov(q_q);
        q_D.rgb *= (1.0 - 0.45 * q_sh) * q_ao;
        if (q_mode == 1) q_D = vec4(0.0);
        if (q_mode == 2) q_A = vec4(0.0);
        q_o += (q_A + q_D * (1.0 - q_A.a)) * q_wFlat;
    }
    // curl (0 < d < R): back half of the cylinder over the front half
    float q_wCurl = (1.0 - q_wFlat) * cc_aa((q_d - q_R) * q_z);
    if (q_wCurl > 0.0) {
        float q_as = asin(clamp(q_d / q_R, 0.0, 1.0));
        float q_phB = q_PI - q_as; float q_phC = q_as;
        vec2 q_pB = q_q + q_n * (q_R * q_phB - q_d);
        vec2 q_pC = q_q + q_n * (q_R * q_phC - q_d);
        vec3 q_nB = vec3(q_n * sin(q_phB), -cos(q_phB));
        vec3 q_nC = vec3(-q_n * sin(q_phC), cos(q_phC));
        float q_sB = (0.35 + 0.65 * max(dot(q_nB, q_L3), 0.0) / q_L3.z) + 0.35 * pow(max(dot(q_nB, q_H), 0.0), 40.0);
        float q_sC = (0.35 + 0.65 * max(dot(q_nC, q_L3), 0.0) / q_L3.z) + 0.20 * pow(max(dot(q_nC, q_H), 0.0), 40.0);
        vec4 q_fB = pt_tex(q_pB);
        vec4 q_B = pt_back(q_pB, q_pB - 2.0 * q_n * dot(q_pB - q_F, q_n), q_fB) * pt_cov(q_pB);
        vec4 q_C = pt_tex(q_pC) * pt_cov(q_pC);
        q_B.rgb *= q_sB; q_C.rgb *= q_sC;
        if (q_mode == 1) q_C = vec4(0.0);
        if (q_mode == 2) q_B = vec4(0.0);
        q_o += (q_B + q_C * (1.0 - q_B.a)) * q_wCurl;
    }
    return q_o;
}
"""

# ---------------------------------------------------------------- Power Pin
POWER = r"""
// Homography H mapping the unit square to the quad (p0 p1 p2 p3 = TL TR BR BL).
mat3 pp_hmat(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_s = q_p0 - q_p1 + q_p2 - q_p3;
    vec2 q_d1 = q_p1 - q_p2; vec2 q_d2 = q_p3 - q_p2;
    float q_den = q_d1.x * q_d2.y - q_d2.x * q_d1.y;
    float q_g = abs(q_den) > 1e-9 ? (q_s.x * q_d2.y - q_d2.x * q_s.y) / q_den : 0.0;
    float q_h = abs(q_den) > 1e-9 ? (q_d1.x * q_s.y - q_s.x * q_d1.y) / q_den : 0.0;
    return mat3(q_p1.x - q_p0.x + q_g * q_p1.x, q_p1.y - q_p0.y + q_g * q_p1.y, q_g,
                q_p3.x - q_p0.x + q_h * q_p3.x, q_p3.y - q_p0.y + q_h * q_p3.y, q_h,
                q_p0.x, q_p0.y, 1.0);
}
vec2 pp_hinv(vec2 q_q, vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3, out float q_ok) {
    vec3 q_r = inverse(pp_hmat(q_p0, q_p1, q_p2, q_p3)) * vec3(q_q, 1.0);
    q_ok = q_r.z > 0.0 ? 1.0 : 0.0;
    return q_r.xy / q_r.z;
}
// Inverse of the bilinear patch (closed form).
vec2 pp_binv(vec2 q_q, vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_e = q_p1 - q_p0; vec2 q_f = q_p3 - q_p0; vec2 q_g = q_p0 - q_p1 + q_p2 - q_p3; vec2 q_h = q_q - q_p0;
    float q_k2 = q_g.x * q_f.y - q_g.y * q_f.x;
    float q_k1 = q_e.x * q_f.y - q_e.y * q_f.x + q_h.x * q_g.y - q_h.y * q_g.x;
    float q_k0 = q_h.x * q_e.y - q_h.y * q_e.x;
    float q_v;
    if (abs(q_k2) < 1e-6) q_v = -q_k0 / q_k1;
    else {
        float q_w = q_k1 * q_k1 - 4.0 * q_k0 * q_k2;
        q_w = sqrt(max(q_w, 0.0));
        float q_v1 = (-q_k1 - q_w) / (2.0 * q_k2); float q_v2 = (-q_k1 + q_w) / (2.0 * q_k2);
        q_v = abs(q_v1 - 0.5) < abs(q_v2 - 0.5) ? q_v1 : q_v2;
    }
    vec2 q_den = q_e + q_g * q_v;
    float q_u = abs(q_den.x) > abs(q_den.y) ? (q_h.x - q_f.x * q_v) / q_den.x : (q_h.y - q_f.y * q_v) / q_den.y;
    return vec2(q_u, q_v);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    vec2 q_p0 = cc_lp(topLeft); vec2 q_p1 = cc_lp(topRight); vec2 q_p2 = cc_lp(bottomRight); vec2 q_p3 = cc_lp(bottomLeft);
    // Expansion (%): the pins mark an area inside the layer; the layer reaches that far past each pin edge
    vec4 q_ex = vec4(expansionLeft, expansionTop, expansionRight, expansionBottom) * 0.01;
    vec2 q_lo = -q_ex.xy; vec2 q_span = 1.0 + q_ex.xy + q_ex.zw;
    float q_pw = clamp(perspective * 0.01, 0.0, 1.0);
    if (unstretch > 0.5) {
        // reverse: the pinned quad is stretched back to the layer rectangle (forward map of the pin parameters)
        vec2 q_s = aurea_layer_uv(uv) * q_span + q_lo;
        vec3 q_hh = pp_hmat(q_p0, q_p1, q_p2, q_p3) * vec3(q_s, 1.0);
        vec2 q_bl = q_p0 + (q_p1 - q_p0) * q_s.x + (q_p3 - q_p0) * q_s.y + (q_p0 - q_p1 + q_p2 - q_p3) * q_s.x * q_s.y;
        vec2 q_src = mix(q_bl, q_hh.xy / q_hh.z, q_pw);
        vec2 q_luv = q_src / aurea.layer.xy;
        return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv) * step(0.0, q_hh.z);
    }
    float q_ok;
    vec2 q_h = pp_hinv(q_q, q_p0, q_p1, q_p2, q_p3, q_ok);
    vec2 q_b = pp_binv(q_q, q_p0, q_p1, q_p2, q_p3);
    vec2 q_luv = (mix(q_b, q_h, q_pw) - q_lo) / q_span;
    vec4 q_c = q_warp(aurea_source, aurea_uv_from_layer(q_luv));
    return q_c * cc_cover(q_luv) * q_ok;
}
"""

# ---------------------------------------------------------------- Ripple Pulse
RIPPLE = r"""
float rp_h(float q_r, float q_lam, float q_T) {
    float q_ph = 6.2831853 * (q_r / q_lam - aurea.time.x / q_T);
    float q_env = exp(-q_r / (q_lam * 6.0)) * (1.0 - exp(-q_r / (q_lam * 0.35)));
    return sin(q_ph) * q_env;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_d = q_q - q_c; float q_r = length(q_d);
    float q_T = max(timeSpan, 0.05);
    float q_lam = 0.09 * min(aurea.layer.x, aurea.layer.y);
    float q_A = amplitude * 0.3 * clamp(pulseLevel * 0.02, -2.0, 2.0);
    float q_e = 0.25;
    float q_dh = (rp_h(q_r + q_e, q_lam, q_T) - rp_h(max(q_r - q_e, 0.0), q_lam, q_T)) / (q_r + q_e - max(q_r - q_e, 0.0));
    vec2 q_dir = q_r > 1e-4 ? q_d / q_r : vec2(0.0);
    vec2 q_src = q_q - q_dir * q_A * q_dh * q_lam * 0.5;
    vec2 q_luv = q_src / aurea.layer.xy;
    vec4 q_col = q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
    if (renderBumpMap > 0.5) {
        float q_h = 0.5 + 0.5 * rp_h(q_r, q_lam, q_T) * clamp(q_A / 3.0, 0.0, 1.0);
        float q_a = texture(aurea_source, uv).a;
        return vec4(vec3(q_h) * q_a, q_a);
    }
    return q_col;
}
"""

# ---------------------------------------------------------------- Slant
SLANT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    float q_fy = cc_lp(floorPoint).y;
    float q_hs = height * 0.01;
    float q_s = slant * 0.01;
    float q_up = q_fy - q_q.y;
    vec2 q_src;
    float q_ok = 1.0;
    if (stretching > 0.5) {
        // shear: the layer stretches along the slant, height kept
        float q_h = abs(q_hs) < 1e-3 ? 1e-3 * sign(q_hs + 1e-9) : q_hs;
        float q_ys = q_up / q_h;
        q_src = vec2(q_q.x - q_s * q_up, q_fy - q_ys);
    } else {
        // no stretching: the column keeps its length and swings around the floor (+-100 = lying flat, beyond flips)
        float q_th = q_s * 1.5707963;
        float q_k = cos(q_th) * q_hs;
        float q_kk = abs(q_k) < 1e-3 ? 1e-3 * sign(q_k + 1e-9) : q_k;
        float q_ys = q_up / q_kk;
        q_src = vec2(q_q.x - q_ys * q_hs * sin(q_th), q_fy - q_ys);
        q_ok = cc_aa((1e-3 - abs(q_k)) * 1e3 + 0.5);
    }
    vec2 q_luv = q_src / aurea.layer.xy;
    vec4 q_c = q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
    if (setColor > 0.5) q_c = vec4(color.rgb * q_c.a, q_c.a);
    return q_c * q_ok;
}
"""

# ---------------------------------------------------------------- Smear
SMEAR = r"""
vec2 sm_v(vec2 q_x, vec2 q_c, vec2 q_drag, float q_R) {
    vec2 q_d = (q_x - q_c) / q_R;
    return q_drag * exp(-dot(q_d, q_d));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    vec2 q_f = cc_lp(fromPoint); vec2 q_to = cc_lp(toPoint);
    vec2 q_drag = (q_to - q_f) * reach * 0.01;
    float q_R = max(radius, 1.0);
    // the brush moves from From to To over t = 0..1 and carries the pixels under it (a smooth flow, so the
    // mapping is a diffeomorphism and never folds); integrate it backwards from t = 1 with RK2
    vec2 q_x = q_p;
    const int q_N = 40;
    float q_dt = 1.0 / float(q_N);
    for (int q_i = 0; q_i < q_N; ++q_i) {
        float q_t = 1.0 - float(q_i) * q_dt;
        vec2 q_k1 = sm_v(q_x, q_f + q_drag * q_t, q_drag, q_R);
        vec2 q_xm = q_x - 0.5 * q_dt * q_k1;
        vec2 q_k2 = sm_v(q_xm, q_f + q_drag * (q_t - 0.5 * q_dt), q_drag, q_R);
        q_x -= q_dt * q_k2;
    }
    vec2 q_luv = q_x / aurea.layer.xy;
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
}
"""

# ---------------------------------------------------------------- Split / Split 2
SPLIT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv);
    vec2 q_A = cc_lp(pointA); vec2 q_B = cc_lp(pointB);
    float q_L = max(length(q_B - q_A), 1.0);
    vec2 q_a = (q_B - q_A) / q_L; vec2 q_n = vec2(-q_a.y, q_a.x);
    float q_t = dot(q_q - q_A, q_a) / q_L; float q_v = dot(q_q - q_A, q_n);
    float q_e = sqrt(max(1.0 - (2.0 * q_t - 1.0) * (2.0 * q_t - 1.0), 0.0));
    float q_h = 0.5 * (q_v >= 0.0 ? SPLIT_POS : SPLIT_NEG) * q_e;
    float q_W = q_L * 0.5;
    float q_av = abs(q_v);
    float q_vs = sign(q_v) * max(q_av - q_h * exp(-max(q_av - q_h, 0.0) / q_W), 0.0);
    vec2 q_src = q_A + q_a * (q_t * q_L) + q_n * q_vs;
    vec2 q_luv = q_src / aurea.layer.xy;
    vec4 q_c = q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
    return q_c * cc_aa((q_h - q_av) * aurea.layer.z);
}
"""


def tiler():
    g = G()
    glsl, ins = blur_pyramid(g, "tp", "aurea_source", 1.0, 7)
    body = glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_s = max(scale * 0.01, 0.01);
    vec2 q_src = (q_q - q_c) / q_s + q_c;
    vec2 q_l = mod(q_src, aurea.layer.xy);
    q_l = clamp(q_l, vec2(0.5), aurea.layer.xy - 0.5);
    float q_sig = max(0.5 / q_s - 0.45, 0.0);
    vec4 q_t = tp_var(aurea_uv_from_layer(q_l / aurea.layer.xy), q_sig);
    vec4 q_o = texture(aurea_source, uv);
    return mix(q_t, q_o, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""
    return fx("tiler", "CC Tiler", "Distort",
              "Repeats a scaled copy of the layer as tiles around a centre. Minified tiles are read from a gaussian "
              "pyramid matched to the scale (no shimmering or moire at small sizes), and the tile seams sample "
              "exactly at the layer edge.",
              [F("scale", "Scale", 50, 1, 100), PT("center", "Center"), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
              g.final(body, ins))


def split(two):
    body = SPLIT.replace("SPLIT_POS", "split1" if two else "split").replace("SPLIT_NEG", "split2" if two else "split")
    params = [PT("pointA", "Point A", (0.5, 0.2)), PT("pointB", "Point B", (0.5, 0.8))]
    params += ([F("split1", "Split 1", 60, 0, 2000), F("split2", "Split 2", 30, 0, 2000)] if two
               else [F("split", "Split", 60, 0, 2000)])
    return fx("split-2" if two else "split", "CC Split 2" if two else "CC Split", "Distort",
              ("Splits the layer along a line with an independent opening on each side." if two else
               "Splits the layer open along a line between two points.")
              + " The opening is elliptical between the points, the pixels beside it are pushed aside by a monotone "
              "falloff (never folding), and the gap edge is anti-aliased.",
              params, single(body))


EFFECTS = [
    fx("bend-it", "CC Bend It", "Distort",
       "Bends the layer along an exact circular arc from the start to the end point (polar inverse around the centre "
       "of curvature), with rigid continuation past the end point and None / Static / Bend / Mirror handling "
       "before the start (Mirror reflects the bent part across the start line). Legal limits the bend to half a "
       "turn.",
       [F("bend", "Bend", 30, -400, 400), PT("startPoint", "Start", (0.5, 0.95)), PT("endPoint", "End", (0.5, 0.35)),
        E("renderPrestart", "Render Prestart", ["None", "Static", "Bend", "Mirror"], 1),
        E("distortMode", "Distort", ["Legal", "Extended"])],
       single(BEND_IT), margin=600),
    bender(),
    blobbylize(),
    fx("flo-motion", "CC Flo Motion", "Distort",
       "Pulls (positive) or pushes (negative) the image around two knots with a smooth, monotone falloff. Finer "
       "Controls makes both Amounts 20 times finer, Tile Edges mirrors the layer so the warp never shows its border, "
       "Antialiasing supersamples the vortex mapping (Low 1, Medium 4, High 9 samples) on top of the anisotropic "
       "resampling, and Falloff runs from 0 (most concentrated) to 10 (nearly none).",
       [B("finerControls", "Finer Controls", False),
        PT("knot1", "Knot 1", (0.3, 0.5)), F("amount1", "Amount 1", 50, -100, 400),
        PT("knot2", "Knot 2", (0.7, 0.5)), F("amount2", "Amount 2", -30, -100, 400),
        B("tileEdges", "Tile Edges", True), E("antialiasing", "Antialiasing", ["Low", "Medium", "High"]),
        F("falloff", "Falloff", 1, 0, 10)],
       single(FLO)),
    fx("griddler", "CC Griddler", "Distort",
       "Cuts the image into a grid of tiles, each scaled and rotated around its own centre. Each tile is resampled "
       "with its analytic footprint (no seams from screen derivatives), and with Cut Tiles each piece has "
       "anti-aliased edges.",
       [F("horizontalScale", "Horizontal Scale", 100, 1, 400), F("verticalScale", "Vertical Scale", 100, 1, 400),
        F("tileSize", "Tile Size", 10, 1, 100), A("rotation", "Rotation", 0), B("cutTiles", "Cut Tiles", False)],
       single(GRIDDLER)),
    fx("lens", "CC Lens", "Distort",
       "Spherical lens inside a circle: positive convergence is a ball lens (strong magnification at the centre, the "
       "rest of the image compressed towards the rim), negative pinches. Resampled anisotropically at the rim, "
       "anti-aliased circle edge.",
       [PT("center", "Center"), F("size", "Size", 100, 0, 500), F("convergence", "Convergence", 50, -100, 100)],
       single(LENS)),
    fx("page-turn", "CC Page Turn", "Distort",
       "Curls the layer like a turning page around a cylinder of the Fold Radius: the flipped back, the back and "
       "front of the curl and the flat page are resolved exactly and composited front to back with anti-aliased "
       "edges, cylinder shading, a specular sheen and a contact shadow. The back shows a back page layer or the "
       "paper colour, with the front showing through by Back Opacity. Controls picks the Classic UI (Fold "
       "Position on the fold, Fold Direction) or a corner UI where Fold Position is the spot the chosen corner "
       "is pulled to.",
       [E("controls", "Controls", ["Classic UI", "Top Left Corner", "Top Right Corner", "Bottom Left Corner",
                                    "Bottom Right Corner"]),
        PT("foldPosition", "Fold Position", (0.74, 0.66)), vis(A("foldDirection", "Fold Direction", 135), "controls", 0),
        F("foldRadius", "Fold Radius", 60, 1, 500), A("lightDirection", "Light Direction", -45),
        E("renderMode", "Render", ["Front & Back Page", "Back Page", "Front Page"]),
        LI("backPage", "Back Page"), F("backOpacity", "Back Opacity", 90, 0, 100),
        C("paperColor", "Paper Color", "#F2F0EA")],
       single(PAGE), margin=600,
       presets=[{"id": "corner-peel", "name": "Corner Peel", "set": {"controls": 4, "foldPosition": [0.62, 0.55],
                                                                    "foldRadius": 45}}]),
    fx("power-pin", "CC Power Pin", "Distort",
       "Pins the four corners anywhere: exact inverse homography (Perspective 100) or inverse bilinear patch "
       "(Perspective 0), resampled anisotropically so receding areas stay clean, with anti-aliased edges. "
       "Unstretch reverses the pins (the pinned area is stretched back to the layer rectangle) and Expansion (%) "
       "lets the layer extend past each pin edge, for tracked points that sit inside the target area.",
       [PT("topLeft", "Top Left", (0.0, 0.0)), PT("topRight", "Top Right", (1.0, 0.0)),
        PT("bottomLeft", "Bottom Left", (0.0, 1.0)), PT("bottomRight", "Bottom Right", (1.0, 1.0)),
        F("perspective", "Perspective", 100, 0, 100), B("unstretch", "Unstretch", False),
        F("expansionTop", "Expansion (%) Top", 0, -100, 400), F("expansionLeft", "Expansion (%) Left", 0, -100, 400),
        F("expansionRight", "Expansion (%) Right", 0, -100, 400),
        F("expansionBottom", "Expansion (%) Bottom", 0, -100, 400)],
       single(POWER), margin=2048),
    fx("ripple-pulse", "CC Ripple Pulse", "Distort",
       "Ripples travelling out from a centre (period = Time Span). The displacement is the analytic slope of a damped "
       "wave train, so the refraction is smooth at any amplitude. Render Bump Map shows the height field.",
       [PT("center", "Center"), F("pulseLevel", "Pulse Level", 50, -100, 100), F("timeSpan", "Time Span (sec)", 1, 0.05, 10),
        F("amplitude", "Amplitude", 10, 0, 100), B("renderBumpMap", "Render Bump Map (RGBA)", False)],
       single(RIPPLE)),
    fx("slant", "CC Slant", "Distort",
       "Tilts the layer around a floor line (only the Floor point's Y is used) and scales its height; negative "
       "Height mirrors it. With Stretching the layer is sheared and stretches; without it the layer keeps its "
       "length and swings around the floor, lying flat at +-100 and flipping beyond. Set Color replaces the "
       "content with a matte colour (alpha untouched), e.g. for text shadows. Exact affine inverse with "
       "anti-aliased edges.",
       [F("slant", "Slant", 20, -200, 200), B("stretching", "Stretching", False), F("height", "Height", 100, -100, 100),
        PT("floorPoint", "Floor", (0.5, 1.0)), B("setColor", "Set Color", False),
        vis(C("color", "Color", "#000000"), "setColor", True)],
       single(SLANT), margin=800,
       presets=[{"id": "text-shadow", "name": "Cast Shadow", "set": {"slant": 60, "height": 40, "setColor": True}}]),
    fx("smear", "CC Smear", "Distort",
       "Drags the pixels around one point towards another like wet paint. The gaussian displacement is inverted by "
       "a damped fixed-point solve, so the smear stretches smoothly and never tears or folds.",
       [PT("fromPoint", "From", (0.4, 0.5)), PT("toPoint", "To", (0.6, 0.5)), F("reach", "Reach", 100, 0, 200),
        F("radius", "Radius", 80, 1, 1000)],
       single(SMEAR)),
    split(False), split(True),
    tiler(),
]
