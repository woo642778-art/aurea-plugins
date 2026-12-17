"""BX rig tools (independent counterparts of BAO Bones and Joint).

Bones   up to eight bones on one layer, each with a parent, a rest head and tail, FK rotation, stretch and width,
        an offset and a depth. IK targets per bone solve the chain above it (1 to 4 bones) with FABRIK, a bend
        direction, optional stretch and an IK / FK blend. Skinning: every rest pixel gets normalised weights from its
        distance to each rest bone (smooth radius or inverse distance kernel, rigidity) refined by an optional baked
        mask region per bone; unassigned pixels follow the nearest bone, stay or hide. The forward map is linear
        blend skinning; it is inverted per output pixel by quasi-Newton iterations started from every bone's rigid
        inverse (at half resolution), and the candidate with the greatest depth wins where parts overlap; the full
        resolution pass refines the half resolution solution and falls back to the full search where it fails.
Joint   one layer with two parents: the part on the A side follows parent A, the part on the B side follows
        parent B, and the band between them bends along a smooth curve (bezier tension, midpoint, bend location and
        width) with squash and stretch that keeps the area, so elbows and knees bend without tearing or folding.
        The parents are layers (3D layer links of a shader3d plugin, read as 2D transforms in this layer's space)
        or manual points; the rest pose is stored by a script.
"""
from lib import F, I, A, B, E, C, PT, LY, vis
from bx_common import (PX, BXP, BX_JS, fx, G, poly_params, show_data_param, glsl_poly_arrays)

EFFECTS = []
NB = 8           # bones
RN = 16          # region polygon points


def _js_header(name, slug):
    return BX_JS + f'\nvar BX_NAME = "{name}";\nvar BX_KEY = "community.bxfx.{slug}";\n'


def _arr(fmt, n=NB, t="float"):
    return f"{t}[{n}](" + ", ".join(fmt.format(i=i + 1) for i in range(n)) + ")"


# ======================================================================== Bones
BN_HEAD = PX + BXP + "".join(glsl_poly_arrays(f"r{k}", RN) for k in range(NB)) + r"""
float bn_psd(vec2 q_q, vec2 q_p[16], int q_np) {        // even-odd signed distance to a 16-point polygon
    float q_d = 1e20; bool q_in = false;
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_np) break;
        int q_j = q_i + 1 >= q_np ? 0 : q_i + 1;
        vec2 q_a = q_p[q_i], q_b = q_p[q_j];
        q_d = min(q_d, bx_sd_seg(q_q, q_a, q_b));
        if ((q_a.y > q_q.y) != (q_b.y > q_q.y) && q_q.x < (q_b.x - q_a.x) * (q_q.y - q_a.y) / (q_b.y - q_a.y) + q_a.x)
            q_in = !q_in;
    }
    return q_in ? -q_d : q_d;
}
mat3 bn_tr(vec2 q_t) { return mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, q_t.x, q_t.y, 1.0); }
mat3 bn_rot(float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return mat3(q_c, q_s, 0.0, -q_s, q_c, 0.0, 0.0, 0.0, 1.0); }
mat3 bn_scl(vec2 q_s) { return mat3(q_s.x, 0.0, 0.0, 0.0, q_s.y, 0.0, 0.0, 0.0, 1.0); }
float bn_wrap(float q_a) { return q_a - 6.2831853 * floor((q_a + 3.14159265) / 6.2831853); }

// rest data
vec2 bn_h[8], bn_t[8];
float bn_on[8], bn_rotp[8], bn_strp[8], bn_wid[8], bn_dep[8], bn_rad[8], bn_inf[8], bn_reg[8], bn_regf[8];
vec2 bn_off[8];
int bn_par[8];
// pose
float bn_extra[8], bn_ikstr[8], bn_dang[8], bn_ang[8];
vec2 bn_ph[8], bn_pt[8];
mat3 bn_T[8], bn_Ti[8];

void bn_load() {
    float q_on[8] = """ + _arr("b{i}On") + r""";
    float q_par[8] = """ + _arr("b{i}Parent") + r""";
    vec2 q_hd[8] = """ + _arr("b{i}Head", t="vec2") + r""";
    vec2 q_tl[8] = """ + _arr("b{i}Tail", t="vec2") + r""";
    float q_rot[8] = """ + _arr("b{i}Rot") + r""";
    float q_str[8] = """ + _arr("b{i}Stretch") + r""";
    float q_wid[8] = """ + _arr("b{i}Width") + r""";
    float q_ox[8] = """ + _arr("b{i}OffX") + r""";
    float q_oy[8] = """ + _arr("b{i}OffY") + r""";
    float q_dep[8] = """ + _arr("b{i}Depth") + r""";
    float q_rad[8] = """ + _arr("b{i}Radius") + r""";
    float q_inf[8] = """ + _arr("b{i}Influence") + r""";
    float q_reg[8] = """ + _arr("b{i}Region") + r""";
    float q_rgf[8] = """ + _arr("b{i}RegionFeather") + r""";
    for (int q_i = 0; q_i < 8; ++q_i) {
        bn_on[q_i] = q_on[q_i];
        int q_p = int(q_par[q_i] + 0.5) - 1;
        bn_par[q_i] = (q_p >= 0 && q_p < q_i && q_on[q_p] > 0.5) ? q_p : -1;
        bn_h[q_i] = px_pt(q_hd[q_i]); bn_t[q_i] = px_pt(q_tl[q_i]);
        if (length(bn_t[q_i] - bn_h[q_i]) < 1e-3) bn_t[q_i] = bn_h[q_i] + vec2(1.0, 0.0);
        bn_rotp[q_i] = q_rot[q_i]; bn_strp[q_i] = q_str[q_i] * 0.01; bn_wid[q_i] = q_wid[q_i] * 0.01;
        bn_off[q_i] = vec2(q_ox[q_i], q_oy[q_i]) * px_k();
        bn_dep[q_i] = q_dep[q_i]; bn_rad[q_i] = max(q_rad[q_i] * px_k(), 1.0); bn_inf[q_i] = q_inf[q_i] * 0.01;
        bn_reg[q_i] = q_reg[q_i]; bn_regf[q_i] = q_rgf[q_i] * px_k();
        bn_extra[q_i] = 0.0; bn_ikstr[q_i] = 1.0;
    }
    vec2 q_k = dataUnits > 0.5 ? vec2(1.0) : aurea.layer.xy;
    bx_r0load(q_k); bx_r1load(q_k); bx_r2load(q_k); bx_r3load(q_k);
    bx_r4load(q_k); bx_r5load(q_k); bx_r6load(q_k); bx_r7load(q_k);
}
// forward kinematics of every bone (parents have lower indices)
void bn_fk() {
    for (int q_i = 0; q_i < 8; ++q_i) {
        vec2 q_d = bn_t[q_i] - bn_h[q_i];
        float q_a = atan(q_d.y, q_d.x), q_L = length(q_d);
        int q_p = bn_par[q_i];
        vec2 q_head = bn_h[q_i] + bn_off[q_i];
        float q_pd = 0.0;
        if (q_p >= 0) { q_head = (bn_T[q_p] * vec3(bn_h[q_i], 1.0)).xy + bn_off[q_i]; q_pd = bn_dang[q_p]; }
        float q_dg = q_pd + bn_rotp[q_i] + bn_extra[q_i];
        float q_s = bn_strp[q_i] * bn_ikstr[q_i];
        float q_w = bn_wid[q_i] * (volumeKeep > 0.5 ? inversesqrt(max(q_s, 0.05)) : 1.0);
        if (bn_on[q_i] < 0.5) { q_dg = q_pd; q_s = 1.0; q_w = 1.0; q_head = q_p >= 0 ? (bn_T[q_p] * vec3(bn_h[q_i], 1.0)).xy : bn_h[q_i]; }
        bn_dang[q_i] = q_dg; bn_ang[q_i] = q_a + q_dg;
        bn_T[q_i] = bn_tr(q_head) * bn_rot(q_a + q_dg) * bn_scl(vec2(q_s, q_w)) * bn_rot(-q_a) * bn_tr(-bn_h[q_i]);
        bn_ph[q_i] = q_head; bn_pt[q_i] = q_head + vec2(cos(q_a + q_dg), sin(q_a + q_dg)) * q_L * q_s;
    }
}
// FABRIK IK on the chain that ends with bone q_k (up to 4 bones)
void bn_ik(int q_k, vec2 q_tgt, int q_len, float q_bend, bool q_stretch, float q_blend) {
    int q_c[4]; int q_m = 0;
    int q_b = q_k;
    for (int q_i = 0; q_i < 4; ++q_i) { if (q_i >= q_len || q_b < 0) break; q_c[q_i] = q_b; q_m++; q_b = bn_par[q_b]; }
    if (q_m == 0) return;
    vec2 q_J[5]; float q_l[4];
    for (int q_j = 0; q_j < 4; ++q_j) {               // joint j = head of chain bone (top first)
        if (q_j >= q_m) break;
        int q_bi = q_c[q_m - 1 - q_j];
        q_J[q_j] = bn_ph[q_bi]; q_J[q_j + 1] = bn_pt[q_bi];
        q_l[q_j] = max(length(bn_pt[q_bi] - bn_ph[q_bi]), 1e-3);
    }
    float q_tot = 0.0;
    for (int q_j = 0; q_j < 4; ++q_j) { if (q_j >= q_m) break; q_tot += q_l[q_j]; }
    vec2 q_root = q_J[0];
    float q_dist = length(q_tgt - q_root);
    float q_sf = 1.0;
    if (q_stretch && q_dist > q_tot) q_sf = q_dist / q_tot;
    // seed the bend side: push the inner joints sideways
    vec2 q_ax = q_dist > 1e-3 ? (q_tgt - q_root) / q_dist : vec2(1.0, 0.0);
    vec2 q_nr = vec2(-q_ax.y, q_ax.x) * q_bend;
    for (int q_j = 1; q_j < 4; ++q_j) { if (q_j >= q_m) break; q_J[q_j] += q_nr * q_tot * 0.08; }
    for (int q_it = 0; q_it < 12; ++q_it) {
        q_J[q_m] = q_tgt;
        for (int q_j = 3; q_j >= 0; --q_j) { if (q_j >= q_m) continue; q_J[q_j] = q_J[q_j + 1] + normalize(q_J[q_j] - q_J[q_j + 1] + 1e-6) * q_l[q_j] * q_sf; }
        q_J[0] = q_root;
        for (int q_j = 0; q_j < 4; ++q_j) { if (q_j >= q_m) break; q_J[q_j + 1] = q_J[q_j] + normalize(q_J[q_j + 1] - q_J[q_j] + 1e-6) * q_l[q_j] * q_sf; }
    }
    // apply top down: rotation offsets so each bone points at its next joint
    for (int q_j = 0; q_j < 4; ++q_j) {
        if (q_j >= q_m) break;
        bn_fk();
        int q_bi = q_c[q_m - 1 - q_j];
        vec2 q_d = q_J[q_j + 1] - q_J[q_j];
        float q_want = atan(q_d.y, q_d.x);
        bn_extra[q_bi] += bn_wrap(q_want - bn_ang[q_bi]) * q_blend;
        bn_ikstr[q_bi] *= mix(1.0, q_sf, q_blend);
    }
    bn_fk();
}
void bn_pose() {
    bn_load();
    bn_fk();
    float q_ik[8] = """ + _arr("b{i}IK") + r""";
    vec2 q_tg[8] = """ + _arr("b{i}Target", t="vec2") + r""";
    float q_ch[8] = """ + _arr("b{i}Chain") + r""";
    float q_bd[8] = """ + _arr("b{i}Bend") + r""";
    float q_st[8] = """ + _arr("b{i}IKStretch") + r""";
    float q_bl[8] = """ + _arr("b{i}IKBlend") + r""";
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_ik[q_i] < 0.5 || bn_on[q_i] < 0.5) continue;
        bn_ik(q_i, px_pt(q_tg[q_i]), int(q_ch[q_i] + 0.5), q_bd[q_i] > 0.5 ? -1.0 : 1.0, q_st[q_i] > 0.5, q_bl[q_i] * 0.01);
    }
    for (int q_i = 0; q_i < 8; ++q_i) bn_Ti[q_i] = inverse(bn_T[q_i]);
}
float bn_region(int q_i, vec2 q_x) {
    float q_sd = 1e20;
    if (q_i == 0) q_sd = bn_psd(q_x, bx_r0P, bx_r0Np);
    else if (q_i == 1) q_sd = bn_psd(q_x, bx_r1P, bx_r1Np);
    else if (q_i == 2) q_sd = bn_psd(q_x, bx_r2P, bx_r2Np);
    else if (q_i == 3) q_sd = bn_psd(q_x, bx_r3P, bx_r3Np);
    else if (q_i == 4) q_sd = bn_psd(q_x, bx_r4P, bx_r4Np);
    else if (q_i == 5) q_sd = bn_psd(q_x, bx_r5P, bx_r5Np);
    else if (q_i == 6) q_sd = bn_psd(q_x, bx_r6P, bx_r6Np);
    else q_sd = bn_psd(q_x, bx_r7P, bx_r7Np);
    float q_f = max(bn_regf[q_i], 1.0);
    return 1.0 - smoothstep(-0.5 * q_f, 0.5 * q_f, q_sd);
}
// normalised skinning weights of a rest point. Every weight is smooth in space: a tiny inverse-distance term
// (or a tiny identity weight for 'Stay') takes over where no bone's radius reaches, so the map never jumps.
// Returns the coverage of real bone influence (used by 'Hide').
float bn_weights(vec2 q_x, out float q_w[8], out float q_stay) {
    float q_sum = 0.0, q_raw = 0.0;
    float q_far[8];
    float q_fsum = 0.0;
    q_stay = 0.0;
    int q_u = int(unassigned + 0.5);
    for (int q_i = 0; q_i < 8; ++q_i) {
        q_w[q_i] = 0.0; q_far[q_i] = 0.0;
        if (bn_on[q_i] < 0.5) continue;
        float q_d = bx_sd_seg(q_x, bn_h[q_i], bn_t[q_i]);
        float q_reg = bn_reg[q_i] > 0.5 ? bn_region(q_i, q_x) : 1.0;
        float q_v;
        if (skinMode > 0.5) q_v = 1.0 / pow(q_d / bn_rad[q_i] + 0.05, max(falloffPower, 0.5));
        else { float q_t = q_d / bn_rad[q_i]; q_v = q_t < 1.0 ? pow(1.0 - q_t * q_t, 3.0) : 0.0; }
        q_v *= bn_inf[q_i] * q_reg;
        if (rigidity > 0.0) q_v = pow(q_v, 1.0 + rigidity * 0.08);
        q_w[q_i] = q_v; q_sum += q_v;
        q_far[q_i] = bn_inf[q_i] * (0.02 + 0.98 * q_reg) / pow(q_d / bn_rad[q_i] + 1.0, 2.0);
        q_fsum += q_far[q_i];
    }
    q_raw = q_sum;
    float q_eps = 1e-4;
    if (q_u == 1) {
        q_stay = q_eps;
    } else {
        for (int q_i = 0; q_i < 8; ++q_i) q_w[q_i] += q_eps * q_far[q_i] / max(q_fsum, 1e-20);
    }
    q_sum += q_eps;
    for (int q_i = 0; q_i < 8; ++q_i) q_w[q_i] /= q_sum;
    q_stay /= q_sum;
    return q_u == 2 ? clamp(q_raw / q_eps * 0.1, 0.0, 1.0) : 1.0;
}
// linear blend skinning: rest -> posed, with depth and the influence coverage
vec2 bn_map(vec2 q_x, out float q_depth, out float q_cov) {
    float q_w[8]; float q_stay;
    q_cov = bn_weights(q_x, q_w, q_stay);
    vec2 q_y = q_x * q_stay; q_depth = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_w[q_i] <= 0.0) continue;
        q_y += q_w[q_i] * (bn_T[q_i] * vec3(q_x, 1.0)).xy;
        q_depth += q_w[q_i] * bn_dep[q_i];
    }
    return q_y;
}
vec2 bn_map0(vec2 q_x) { float q_d, q_c; return bn_map(q_x, q_d, q_c); }
// rest point seen at output point q_y starting from q_x: damped Newton with a finite-difference Jacobian
// (the weight gradients matter in the blend zones), backtracking when the residual grows
float bn_solve(vec2 q_y, inout vec2 q_x, int q_iters, out float q_depth, out bool q_ok) {
    float q_h = 0.5;
    float q_d, q_c;
    vec2 q_f = bn_map(q_x, q_d, q_c) - q_y;
    float q_r = length(q_f);
    for (int q_it = 0; q_it < 16; ++q_it) {
        if (q_it >= q_iters || q_r < 0.02) break;
        vec2 q_fx = bn_map0(q_x + vec2(q_h, 0.0)) - q_y;
        vec2 q_fy = bn_map0(q_x + vec2(0.0, q_h)) - q_y;
        mat2 q_J = mat2((q_fx - q_f) / q_h, (q_fy - q_f) / q_h);
        if (abs(determinant(q_J)) < 1e-8) break;
        vec2 q_step = inverse(q_J) * q_f;
        float q_lim = 0.25 * max(aurea.layer.x, aurea.layer.y);
        if (length(q_step) > q_lim) q_step *= q_lim / length(q_step);
        float q_k = 1.0;
        for (int q_b = 0; q_b < 4; ++q_b) {
            vec2 q_xn = q_x - q_step * q_k;
            float q_dn, q_cn;
            vec2 q_fn = bn_map(q_xn, q_dn, q_cn) - q_y;
            if (length(q_fn) < q_r || q_b == 3) { q_x = q_xn; q_f = q_fn; q_r = length(q_fn); q_d = q_dn; q_c = q_cn; break; }
            q_k *= 0.5;
        }
    }
    q_depth = q_d; q_ok = q_c > 0.01;
    return q_r;
}
float bn_alpha(vec2 q_x) {
    vec2 q_r = q_x / aurea.layer.xy;
    if (edges < 0.5 && (any(lessThan(q_r, vec2(0.0))) || any(greaterThan(q_r, vec2(1.0))))) return 0.0;
    return texture(aurea_source, aurea_uv_from_layer(clamp(q_r, 0.0, 1.0))).a;
}
// full search: every bone's rigid inverse as a start, the front-most converged visible solution wins
bool bn_search(vec2 q_y, out vec2 q_xo, out float q_do) {
    float q_tol = 0.6 + 0.4 / max(aurea.layer.z, 1e-3);
    bool q_found = false; q_do = -1e20; q_xo = q_y;
    bool q_any = false; vec2 q_xa = q_y; float q_ra = 1e20;
    int q_near = -1; float q_nd = 1e20;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (bn_on[q_i] < 0.5) continue;
        float q_dd = bx_sd_seg(q_y, bn_ph[q_i], bn_pt[q_i]);
        if (q_dd < q_nd) { q_nd = q_dd; q_near = q_i; }
    }
    for (int q_c = 0; q_c < 9; ++q_c) {
        vec2 q_x;
        if (q_c == 8) q_x = q_y;
        else {
            if (bn_on[q_c] < 0.5) continue;
            // skip bones whose posed reach cannot cover this point
            if (q_c != q_near && skinMode < 0.5 && bx_sd_seg(q_y, bn_ph[q_c], bn_pt[q_c]) > bn_rad[q_c] * max(bn_strp[q_c] * bn_ikstr[q_c], 1.0) * 2.0 + 2.0) continue;
            q_x = (bn_Ti[q_c] * vec3(q_y, 1.0)).xy;
        }
        float q_d; bool q_ok;
        float q_r = bn_solve(q_y, q_x, int(iterations + 0.5), q_d, q_ok);
        if (!q_ok) continue;
        if (q_r < q_ra) { q_ra = q_r; q_xa = q_x; }
        if (q_r > q_tol) continue;
        q_any = true;
        float q_a = bn_alpha(q_x);
        float q_score = q_d + (q_a > 0.004 ? 1e6 : 0.0);
        if (!q_found || q_score > q_do) { q_found = true; q_do = q_score; q_xo = q_x; }
    }
    if (!q_any) { q_xo = q_xa; return q_ra < q_tol * 3.0; }
    return q_found;
}
vec3 bn_wcol(vec2 q_x) {
    float q_w[8]; float q_stay;
    float q_cv = bn_weights(q_x, q_w, q_stay);
    vec3 q_c = vec3(0.3) * q_stay;
    for (int q_i = 0; q_i < 8; ++q_i) q_c += q_w[q_i] * px_hue(float(q_i) * 0.137 + 0.02);
    return q_c * q_cv;
}
"""

BN_MAP = BN_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    bn_pose();
    vec2 q_y = px_px(uv);
    vec2 q_x; float q_d;
    bool q_ok = bn_search(q_y, q_x, q_d);
    return vec4(q_x - q_y, q_ok ? 1.0 : 0.0, 1.0);      // displacement keeps half floats precise
}
"""

BN_FINAL = BN_HEAD + r"""
float bn_bone_shape(vec2 q_p, vec2 q_a, vec2 q_b, float q_w) {
    vec2 q_d = q_b - q_a; float q_L = length(q_d);
    if (q_L < 1e-3) return 0.0;
    vec2 q_u = q_d / q_L, q_n = vec2(-q_u.y, q_u.x);
    float q_wd = q_L * 0.11;
    vec2 q_m = q_a + q_u * q_L * 0.18;
    vec2 q_P[4] = vec2[4](q_a, q_m + q_n * q_wd, q_b, q_m - q_n * q_wd);
    float q_dd = 1e20;
    for (int q_i = 0; q_i < 4; ++q_i) q_dd = min(q_dd, bx_sd_seg(q_p, q_P[q_i], q_P[(q_i + 1) % 4]));
    // inside test (convex quad)
    bool q_in = true;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_e = q_P[(q_i + 1) % 4] - q_P[q_i], q_v = q_p - q_P[q_i];
        if (q_e.x * q_v.y - q_e.y * q_v.x < 0.0) q_in = false;
    }
    bool q_in2 = true;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_e = q_P[(q_i + 1) % 4] - q_P[q_i], q_v = q_p - q_P[q_i];
        if (q_e.x * q_v.y - q_e.y * q_v.x > 0.0) q_in2 = false;
    }
    float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
    return max(bx_line(q_dd, q_w, q_aa), (q_in || q_in2) ? 0.35 : 0.0);
}
vec4 bn_render(vec2 q_y, vec2 q_guess, bool q_gok) {
    vec2 q_x = q_y + q_guess;
    float q_d; bool q_ok;
    float q_tol = 0.6 + 0.4 / max(aurea.layer.z, 1e-3);
    float q_r = q_gok ? bn_solve(q_y, q_x, 3, q_d, q_ok) : 1e20;
    if (!q_gok || q_r > q_tol || !q_ok) {
        if (!bn_search(q_y, q_x, q_d)) return vec4(0.0);
    }
    if (dsView > 0.5 && dsView < 1.5) return vec4(bn_wcol(q_x), 1.0) * max(bn_alpha(q_x), 0.25);
    float q_dd, q_cov = 1.0;
    if (unassigned > 1.5) bn_map(q_x, q_dd, q_cov);
    return (sampling > 0.5 ? bx_sample_cubic(q_x) : bx_sample(q_x, edges)) * q_cov;
}
vec4 aurea_main(vec2 uv) {
    bn_pose();
    vec2 q_y = px_px(uv);
    vec4 q_out;
    if (dsView > 1.5) {
        q_out = texture(aurea_source, uv);
        if (dsView > 2.5) q_out = vec4(mix(q_out.rgb, bn_wcol(q_y), 0.6), max(q_out.a, 0.6));
    } else {
        vec4 q_m = texture(bnmap, uv);
        vec2 q_dx = dFdx(q_y), q_dy = dFdy(q_y);
        int q_ss = quality > 0.5 ? 2 : 1;
        vec4 q_acc = vec4(0.0);
        for (int q_j = 0; q_j < 2; ++q_j) for (int q_i = 0; q_i < 2; ++q_i) {
            if (q_i >= q_ss || q_j >= q_ss) continue;
            vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_ss) - 0.5;
            q_acc += bn_render(q_y + q_dx * q_o.x + q_dy * q_o.y, q_m.xy, q_m.z > 0.5);
        }
        q_out = q_acc / float(q_ss * q_ss);
    }
    if (showBones > 0.5) {
        float q_w = 1.5 * px_k() + 1.0 / max(aurea.layer.z, 1e-3);
        float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
        bool q_rest = dsView > 1.5;
        float q_ik[8] = """ + _arr("b{i}IK") + r""";
        vec2 q_tg[8] = """ + _arr("b{i}Target", t="vec2") + r""";
        for (int q_i = 0; q_i < 8; ++q_i) {
            if (bn_on[q_i] < 0.5) continue;
            vec3 q_col = mix(boneColor.rgb, px_hue(float(q_i) * 0.137 + 0.02), colorByBone);
            vec2 q_a = q_rest ? bn_h[q_i] : bn_ph[q_i], q_b = q_rest ? bn_t[q_i] : bn_pt[q_i];
            q_out = bx_over(q_out, q_col, bn_bone_shape(q_y, q_a, q_b, q_w) * 0.9);
            q_out = bx_over(q_out, vec3(1.0), bx_ring(q_y, q_a, 6.0 * px_k() + 2.0 * q_aa, q_w, q_aa));
            if (q_ik[q_i] > 0.5) {
                vec2 q_t = px_pt(q_tg[q_i]);
                float q_r = 12.0 * px_k() + 3.0 * q_aa;
                q_out = bx_over(q_out, vec3(1.0, 0.3, 0.3), bx_ring(q_y, q_t, q_r, q_w, q_aa));
                q_out = bx_over(q_out, vec3(1.0, 0.3, 0.3), bx_line(min(abs(q_y.x - q_t.x) + max(abs(q_y.y - q_t.y) - q_r * 1.6, 0.0) * 9.0,
                                                                 abs(q_y.y - q_t.y) + max(abs(q_y.x - q_t.x) - q_r * 1.6, 0.0) * 9.0), q_w, q_aa));
            }
            if (showRadius > 0.5 && q_rest) {
                float q_dd = abs(bx_sd_seg(q_y, bn_h[q_i], bn_t[q_i]) - bn_rad[q_i]);
                q_out = bx_over(q_out, q_col, bx_line(q_dd, q_w * 0.7, q_aa) * 0.6);
            }
        }
    }
    return q_out;
}
"""

BN_JS = r"""
function bnIds(k) { return "b" + k; }
// an open mask with n vertices becomes a chain of n - 1 bones starting at the chosen bone
function bnChainFromMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var m = bxMask(layer, bxGet(fx, "maskIndex"));
        var p = bxMaskPathAt(m, bxComp().time);
        var v = p.vertices;
        if (v.length < 2) throw new Error("The mask needs at least two vertices (draw an open path along the limb).");
        var size = bxLayerSize(layer);
        var start = Math.max(1, Math.min(8, Math.round(bxGet(fx, "maskBone"))));
        var made = 0;
        for (var i = 0; i + 1 < v.length && start + i <= 8; i++) {
            var b = "b" + (start + i);
            bxSet(fx, b + "On", 1, null);
            bxSet(fx, b + "Head", [v[i][0] / size[0], v[i][1] / size[1]], null);
            bxSet(fx, b + "Tail", [v[i + 1][0] / size[0], v[i + 1][1] / size[1]], null);
            bxSet(fx, b + "Parent", i === 0 ? 0 : start + i - 1, null);
            bxSet(fx, b + "Rot", 0, null);
            bxSet(fx, b + "Target", [v[i + 1][0] / size[0], v[i + 1][1] / size[1]], null);
            made++;
        }
        try { m.mode = "none"; } catch (err) { }
        bxReport(made + " bone(s) created from the mask, starting at bone " + start + ".");
        return true;
    } catch (err) { return bxFail(err); }
}
// a closed mask limits the influence of one bone (baked when animated)
function bnRegionFromMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var bone = Math.max(1, Math.min(8, Math.round(bxGet(fx, "regionBone"))));
        var m = bxMask(layer, bxGet(fx, "regionMask"));
        var pre = "r" + (bone - 1);
        bxSet(fx, "dataUnits", 1, null);
        var times = bxTimes(layer, bxGet(fx, "bakeStep"), 600);
        if (!bxAnimated(m, times)) bxWritePoly(fx, pre, 16, bxResample(bxMaskPathAt(m, bxComp().time), 16), null);
        else {
            for (var s = 0; s < times.length; s++) bxWritePoly(fx, pre, 16, bxResample(bxMaskPathAt(m, times[s]), 16), times[s]);
        }
        bxSet(fx, "b" + bone + "Region", 1, null);
        try { m.mode = "none"; } catch (err) { }
        bxReport("Mask " + Math.round(bxGet(fx, "regionMask")) + " limits bone " + bone + ".");
        return true;
    } catch (err) { return bxFail(err); }
}
// a null per IK target, placed on the target in the composition
function bnCreateNulls() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var c = bxComp(), size = bxLayerSize(layer), xf = bxXform(layer, c.time);
        var made = 0;
        for (var k = 1; k <= 8; k++) {
            if (bxGet(fx, "b" + k + "On") < 0.5 || bxGet(fx, "b" + k + "IK") < 0.5) continue;
            var t = bxGet(fx, "b" + k + "Target");
            var q = bxLayerToComp(xf, [t[0] * size[0], t[1] * size[1]]);
            var n = c.layers.addNull();
            n.name = layer.name + " IK " + k;
            n.position.setValue([q[0], q[1]]);
            made++;
        }
        if (made === 0) throw new Error("Turn on IK for at least one bone first.");
        bxReport(made + " null(s) created. Animate them, then run 'Bones: Bake IK Targets From Nulls'.");
        return true;
    } catch (err) { return bxFail(err); }
}
// IK targets follow the nulls named '<layer> IK <bone>' (one key per frame step)
function bnBakeNulls() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var c = bxComp(), size = bxLayerSize(layer);
        var times = bxTimes(layer, bxGet(fx, "bakeStep"), 1200);
        var done = 0;
        for (var k = 1; k <= 8; k++) {
            var nm = layer.name + " IK " + k, n = null;
            for (var i = 1; i <= c.layers.length; i++) {
                var L = null;
                try { L = c.layers[i] || c.layer(i); } catch (err) { L = null; }
                if (L && L.name === nm) { n = L; break; }
            }
            if (!n) continue;
            var p = bxProp(fx, "b" + k + "Target");
            bxClearKeys(p);
            var ts = [], vs = [];
            for (var s = 0; s < times.length; s++) {
                var q = bxCompToLayer(bxXform(layer, times[s]), bxPropAt(n, "position", times[s], [0, 0]));
                ts.push(times[s]); vs.push([q[0] / size[0], q[1] / size[1]]);
            }
            if (p.setValuesAtTimes) p.setValuesAtTimes(ts, vs); else for (var j = 0; j < ts.length; j++) p.setValueAtTime(ts[j], vs[j]);
            done++;
        }
        if (done === 0) throw new Error("No null named '" + layer.name + " IK <bone>' found.");
        bxReport(done + " IK target(s) baked over " + times.length + " frames.");
        return true;
    } catch (err) { return bxFail(err); }
}
// rotations 0, stretch and width 100, offsets 0 (keys removed)
function bnResetPose() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        for (var k = 1; k <= 8; k++) {
            bxSet(fx, "b" + k + "Rot", 0, null); bxSet(fx, "b" + k + "Stretch", 100, null);
            bxSet(fx, "b" + k + "Width", 100, null); bxSet(fx, "b" + k + "OffX", 0, null); bxSet(fx, "b" + k + "OffY", 0, null);
        }
        bxReport("Pose reset.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def bones():
    g = G()
    g.add(BN_MAP, "bnmap", 0.5)
    g.final(BN_FINAL, inputs=["bnmap"])
    # defaults: a horizontal chain of three across the middle, the rest spread as an optional second chain
    heads = [(0.18, 0.55), (0.40, 0.55), (0.62, 0.55), (0.5, 0.25), (0.5, 0.12), (0.3, 0.8), (0.7, 0.8), (0.82, 0.55)]
    tails = [(0.40, 0.55), (0.62, 0.55), (0.84, 0.55), (0.5, 0.12), (0.5, 0.02), (0.3, 0.95), (0.7, 0.95), (0.95, 0.55)]
    parents = [0, 1, 2, 0, 4, 0, 0, 3]
    params = []
    for i in range(NB):
        k = i + 1
        on = f"b{k}On"
        sec = [
            vis(E(f"b{k}Parent", f"Bone {k}: Parent", ["None"] + [f"Bone {j}" for j in range(1, NB + 1)], parents[i]), on, True),
            vis(PT(f"b{k}Head", f"Bone {k}: Rest Head", heads[i]), on, True),
            vis(PT(f"b{k}Tail", f"Bone {k}: Rest Tail", tails[i]), on, True),
            vis(A(f"b{k}Rot", f"Bone {k}: Rotation", 0, -720, 720), on, True),
            vis(F(f"b{k}Stretch", f"Bone {k}: Stretch %", 100, 1, 1000), on, True),
            vis(F(f"b{k}Width", f"Bone {k}: Width %", 100, 1, 1000), on, True),
            vis(F(f"b{k}OffX", f"Bone {k}: Offset X", 0, -10000, 10000), on, True),
            vis(F(f"b{k}OffY", f"Bone {k}: Offset Y", 0, -10000, 10000), on, True),
            vis(F(f"b{k}Depth", f"Bone {k}: Depth (front > back)", float(k), -100, 100), on, True),
            vis(F(f"b{k}Radius", f"Bone {k}: Influence Radius", 380, 1, 10000), on, True),
            vis(F(f"b{k}Influence", f"Bone {k}: Influence %", 100, 0, 400), on, True),
            vis(B(f"b{k}Region", f"Bone {k}: Limit To Region", False), on, True),
            vis(F(f"b{k}RegionFeather", f"Bone {k}: Region Feather", 30, 0, 2000), on, True),
            vis(B(f"b{k}IK", f"Bone {k}: IK", False), on, True),
            vis(PT(f"b{k}Target", f"Bone {k}: IK Target", tails[i]), on, True),
            vis(I(f"b{k}Chain", f"Bone {k}: IK Chain Length", min(k, 2), 1, 4), on, True),
            vis(E(f"b{k}Bend", f"Bone {k}: Bend Direction", ["Positive", "Negative"], 0), on, True),
            vis(B(f"b{k}IKStretch", f"Bone {k}: IK Stretch", False), on, True),
            vis(F(f"b{k}IKBlend", f"Bone {k}: IK / FK Blend %", 100, 0, 100), on, True),
        ]
        params += [B(on, f"Bone {k}", k <= 3)] + sec
    params += [
        E("skinMode", "Skinning", ["Smooth Radius", "Inverse Distance"], 0),
        F("falloffPower", "Inverse Distance Power", 3, 0.5, 12),
        F("rigidity", "Rigidity", 0, 0, 100),
        B("volumeKeep", "Keep Volume When Stretching", True),
        E("unassigned", "Unassigned Pixels", ["Follow Nearest Bone", "Stay", "Hide"], 0),
        I("iterations", "Solver Iterations", 8, 2, 16),
        E("quality", "Quality", ["Normal", "High (4x)"], 0),
        E("sampling", "Sampling", ["Bilinear", "Bicubic"], 1),
        E("edges", "Edges", ["Transparent", "Clamp"], 0),
        E("dsView", "View", ["Result", "Weights", "Rest Pose", "Rest + Weights"], 0),
        B("showBones", "Show Bones", True),
        B("showRadius", "Show Influence (rest views)", True),
        C("boneColor", "Bone Color", "#FFC23D"),
        F("colorByBone", "Color By Bone", 0.6, 0, 1),
        I("maskIndex", "Chain Mask Number (script)", 1, 1, 32),
        I("maskBone", "Chain Starts At Bone (script)", 1, 1, 8),
        I("regionBone", "Region Bone (script)", 1, 1, 8),
        I("regionMask", "Region Mask Number (script)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        show_data_param(),
        vis(E("dataUnits", "Data Units", ["Relative to Layer", "Layer Pixels"], 0), "showData", True),
    ]
    for k in range(NB):
        params += poly_params(f"r{k}", RN, f"Bone {k + 1} Region")
    presets = [
        {"name": "Arm Bend", "set": {"b2Rot": 40, "b3Rot": 35, "showBones": True}},
        {"name": "IK Reach", "set": {"b3IK": True, "b3Target": [0.66, 0.2], "b3Chain": 3, "showBones": True}},
        {"name": "IK Stretch", "set": {"b3IK": True, "b3Target": [0.98, 0.35], "b3Chain": 2, "b3IKStretch": True}},
        {"name": "Wave", "set": {"b1Rot": -12, "b2Rot": 28, "b3Rot": 32, "showBones": False}},
        {"name": "Squash", "set": {"b1Stretch": 70, "b2Rot": -25, "b3Stretch": 130, "showBones": False}},
        {"name": "Weights", "set": {"dsView": 3}},
    ]
    script = _js_header("BX Bones", "bones") + BN_JS
    ui = {"actions": [
        {"id": "bnChain", "title": "Bones: Chain From Open Mask", "placement": "layer.menu", "call": "bnChainFromMask"},
        {"id": "bnChainBar", "title": "Bones: Chain From Open Mask", "placement": "layer.toolbar", "icon": "link",
         "call": "bnChainFromMask"},
        {"id": "bnRegion", "title": "Bones: Region From Mask", "placement": "layer.menu", "call": "bnRegionFromMask"},
        {"id": "bnNulls", "title": "Bones: Create IK Nulls", "placement": "layer.menu", "call": "bnCreateNulls"},
        {"id": "bnBake", "title": "Bones: Bake IK Targets From Nulls", "placement": "layer.menu", "call": "bnBakeNulls"},
        {"id": "bnReset", "title": "Bones: Reset Pose", "placement": "layer.menu", "call": "bnResetPose"},
    ]}
    return fx("bones", "BX Bones", "Bones", "Distort",
              "IK rigging on a single layer: up to eight bones with parents, rest head / tail, rotation, stretch,"
              " width, offset and depth; FABRIK IK targets per bone over 1 to 4 bones with bend direction, stretch and"
              " IK / FK blend. Skinning by distance to each rest bone (smooth radius or inverse distance, rigidity)"
              " refined by a mask region per bone; linear blend skinning inverted per pixel with depth-ordered"
              " overlaps. Weights and rest views. Scripts build a chain from an open mask, limit a bone to a mask,"
              " create IK nulls and bake the targets from them.",
              params, g.passes, presets=presets, margin=800, script=script, ui=ui, texture_params=True)


EFFECTS.append(bones())


# ======================================================================== Joint
JN_HEAD = PX + BXP + r"""
mat3 jn_tr(vec2 q_t) { return mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, q_t.x, q_t.y, 1.0); }
mat3 jn_rs(float q_a, float q_s) { float q_c = cos(q_a) * q_s, q_n = sin(q_a) * q_s; return mat3(q_c, q_n, 0.0, -q_n, q_c, 0.0, 0.0, 0.0, 1.0); }
// this layer's px -> composition px as a 2D affine map
mat3 jn_L() {
    float q_h = 0.25 * aurea.layer.x;
    vec2 q_0 = aurea_comp_px(px_uv(vec2(0.0)));
    vec2 q_x = (aurea_comp_px(px_uv(vec2(q_h, 0.0))) - q_0) / q_h;
    vec2 q_y = (aurea_comp_px(px_uv(vec2(0.0, q_h))) - q_0) / q_h;
    return mat3(vec3(q_x, 0.0), vec3(q_y, 0.0), vec3(q_0, 1.0));
}
// a parent's motion since its rest pose, in this layer's px
mat3 jn_parent(int q_i, float q_rx, float q_ry, float q_rr, float q_rs, vec2 q_pv, float q_rot, vec2 q_off) {
    if (parentMode < 0.5 && aurea_layer_valid(q_i) && restCaptured > 0.5) {
        vec3 q_p = aurea_layer_position(q_i);
        vec3 q_ax = aurea_layer_matrix(q_i)[0].xyz;
        vec2 q_c0 = aurea_world_to_comp(q_p).xy;
        vec2 q_c1 = aurea_world_to_comp(q_p + q_ax * 100.0).xy;
        float q_ang = atan(q_c1.y - q_c0.y, q_c1.x - q_c0.x);
        float q_sc = length(q_c1 - q_c0) / 100.0;
        float q_s = followScale > 0.5 ? q_sc / max(q_rs, 1e-4) : 1.0;
        mat3 q_dc = jn_tr(q_c0) * jn_rs(q_ang - q_rr, q_s) * jn_tr(-vec2(q_rx, q_ry));
        mat3 q_L = jn_L();
        return inverse(q_L) * q_dc * q_L;
    }
    return jn_tr(q_pv + q_off) * jn_rs(q_rot, 1.0) * jn_tr(-q_pv);
}
// rest frame of the limb: joint point J, axis u (A -> B), normal v
vec2 jn_J, jn_u, jn_v; float jn_w;
mat3 jn_DA, jn_DB, jn_DAi, jn_DBi;
vec2 jn_P0, jn_P1, jn_P2, jn_P3;   // bend curve (posed)
float jn_arc[17];
float jn_sq;                       // across scale at the middle (area kept)
void jn_setup() {
    vec2 q_a = px_pt(aPivot), q_b = px_pt(bPivot);
    vec2 q_ab = q_b - q_a;
    float q_dir = limbAxis > 0.5 ? limbAngle : atan(q_ab.y, q_ab.x);
    jn_u = vec2(cos(q_dir), sin(q_dir)); jn_v = vec2(-jn_u.y, jn_u.x);
    jn_w = max(bendWidth * px_k(), 1.0);
    jn_J = px_pt(jointPoint) + jn_u * bendLocation * 0.01 * jn_w;
    jn_DA = jn_parent(0, restAX, restAY, restARot, restAScale, q_a, aRot, vec2(aOffX, aOffY) * px_k());
    jn_DB = jn_parent(1, restBX, restBY, restBRot, restBScale, q_b, bRot, vec2(bOffX, bOffY) * px_k());
    jn_DAi = inverse(jn_DA); jn_DBi = inverse(jn_DB);
    // band ends follow their parents; tangents follow the parents' axes
    vec2 q_e0 = jn_J - jn_u * jn_w * 0.5, q_e1 = jn_J + jn_u * jn_w * 0.5;
    jn_P0 = (jn_DA * vec3(q_e0, 1.0)).xy;
    jn_P3 = (jn_DB * vec3(q_e1, 1.0)).xy;
    vec2 q_ta = normalize((mat2(jn_DA) * jn_u) + 1e-6), q_tb = normalize((mat2(jn_DB) * jn_u) + 1e-6);
    float q_gap = length(jn_P3 - jn_P0);
    float q_k = tension * 0.01 * max(q_gap, jn_w * 0.25) * 0.5;
    float q_m = midpoint * 0.01;
    jn_P1 = jn_P0 + q_ta * q_k * (1.0 + q_m);
    jn_P2 = jn_P3 - q_tb * q_k * (1.0 - q_m);
    jn_arc[0] = 0.0;
    vec2 q_prev = jn_P0;
    for (int q_i = 1; q_i <= 16; ++q_i) {
        float q_t = float(q_i) / 16.0; float q_s = 1.0 - q_t;
        vec2 q_p = q_s * q_s * q_s * jn_P0 + 3.0 * q_s * q_s * q_t * jn_P1 + 3.0 * q_s * q_t * q_t * jn_P2 + q_t * q_t * q_t * jn_P3;
        jn_arc[q_i] = jn_arc[q_i - 1] + length(q_p - q_prev); q_prev = q_p;
    }
    float q_str = jn_arc[16] / jn_w;                           // stretch along the band
    jn_sq = mix(1.0, inversesqrt(max(q_str, 0.05)), squashStretch * 0.01);
}
vec2 jn_bez(float q_t) { float q_s = 1.0 - q_t; return q_s * q_s * q_s * jn_P0 + 3.0 * q_s * q_s * q_t * jn_P1 + 3.0 * q_s * q_t * q_t * jn_P2 + q_t * q_t * q_t * jn_P3; }
vec2 jn_bezd(float q_t) { float q_s = 1.0 - q_t; return 3.0 * q_s * q_s * (jn_P1 - jn_P0) + 6.0 * q_s * q_t * (jn_P2 - jn_P1) + 3.0 * q_t * q_t * (jn_P3 - jn_P2); }
vec2 jn_bezdd(float q_t) { float q_s = 1.0 - q_t; return 6.0 * q_s * (jn_P2 - 2.0 * jn_P1 + jn_P0) + 6.0 * q_t * (jn_P3 - 2.0 * jn_P2 + jn_P1); }
// arc fraction <-> bezier parameter
float jn_t_of(float q_f) {
    float q_L = q_f * jn_arc[16];
    for (int q_i = 1; q_i <= 16; ++q_i) {
        if (jn_arc[q_i] >= q_L || q_i == 16) {
            float q_a = jn_arc[q_i - 1], q_b = jn_arc[q_i];
            return (float(q_i - 1) + clamp((q_L - q_a) / max(q_b - q_a, 1e-6), 0.0, 1.0)) / 16.0;
        }
    }
    return 1.0;
}
float jn_f_of(float q_t) {
    float q_x = clamp(q_t, 0.0, 1.0) * 16.0; int q_i = int(min(floor(q_x), 15.0));
    return mix(jn_arc[q_i], jn_arc[q_i + 1], q_x - float(q_i)) / max(jn_arc[16], 1e-6);
}
float jn_across(float q_f) { return mix(1.0, jn_sq, sin(3.14159265 * clamp(q_f, 0.0, 1.0))); }
// inner-side compression that never crosses the centre of curvature: t' = t / (1 + max(0, k t))
float jn_comp(float q_t, float q_k) { return noFold > 0.5 ? q_t / (1.0 + max(0.0, q_k * q_t)) : q_t; }
float jn_uncomp(float q_tp, float q_k) {
    if (noFold < 0.5) return q_tp;
    if (q_k * q_tp <= 0.0) return q_tp;
    float q_d = 1.0 - q_k * q_tp;
    return q_d > 1e-4 ? q_tp / q_d : 1e20;
}
// forward map of a rest point (layer px) -> output px; also the part it belongs to (0 A, 1 band, 2 B)
vec2 jn_fwd(vec2 q_x, out int q_part) {
    float q_s = dot(q_x - jn_J, jn_u), q_t = dot(q_x - jn_J, jn_v);
    if (q_s <= -0.5 * jn_w) { q_part = 0; return (jn_DA * vec3(q_x, 1.0)).xy; }
    if (q_s >= 0.5 * jn_w) { q_part = 2; return (jn_DB * vec3(q_x, 1.0)).xy; }
    q_part = 1;
    float q_f = q_s / jn_w + 0.5;
    float q_bt = jn_t_of(q_f);
    vec2 q_d = jn_bezd(q_bt), q_dd = jn_bezdd(q_bt);
    float q_l = max(length(q_d), 1e-6);
    vec2 q_n = vec2(-q_d.y, q_d.x) / q_l;
    float q_k = (q_d.x * q_dd.y - q_d.y * q_dd.x) / (q_l * q_l * q_l);   // signed curvature
    float q_ta = q_t * jn_across(q_f);
    return jn_bez(q_bt) + q_n * jn_comp(q_ta, -q_k);
}
// inverse in the band: foot point on the curve, then the across distance
bool jn_inv_band(vec2 q_y, out vec2 q_x) {
    float q_bt = 0.0, q_bd = 1e20;
    for (int q_i = 0; q_i <= 24; ++q_i) {
        float q_t = float(q_i) / 24.0;
        float q_d = length(jn_bez(q_t) - q_y);
        if (q_d < q_bd) { q_bd = q_d; q_bt = q_t; }
    }
    for (int q_it = 0; q_it < 5; ++q_it) {
        vec2 q_r = jn_bez(q_bt) - q_y, q_d = jn_bezd(q_bt), q_dd = jn_bezdd(q_bt);
        float q_g = dot(q_r, q_d), q_h = dot(q_d, q_d) + dot(q_r, q_dd);
        q_bt = clamp(q_bt - q_g / (abs(q_h) > 1e-9 ? q_h : 1e-9), 0.0, 1.0);
    }
    vec2 q_d = jn_bezd(q_bt), q_dd = jn_bezdd(q_bt);
    float q_l = max(length(q_d), 1e-6);
    vec2 q_n = vec2(-q_d.y, q_d.x) / q_l;
    vec2 q_r = q_y - jn_bez(q_bt);
    if (abs(dot(q_r, q_d / q_l)) > 0.75 + 0.5 / max(aurea.layer.z, 1e-3) && (q_bt <= 0.0 || q_bt >= 1.0)) return false;
    float q_k = (q_d.x * q_dd.y - q_d.y * q_dd.x) / (q_l * q_l * q_l);
    float q_f = jn_f_of(q_bt);
    float q_ta = jn_uncomp(dot(q_r, q_n), -q_k);
    if (abs(q_ta) > 1e19) return false;
    float q_t = q_ta / max(jn_across(q_f), 1e-4);
    q_x = jn_J + jn_u * (q_f - 0.5) * jn_w + jn_v * q_t;
    return true;
}
vec4 jn_tex(vec2 q_x) { return sampling > 0.5 ? bx_sample_cubic(q_x) : bx_sample(q_x, 0.0); }
// every candidate preimage; the front part wins where they overlap
vec4 jn_render(vec2 q_y) {
    vec4 q_c[3]; float q_ok[3];
    vec2 q_xa = (jn_DAi * vec3(q_y, 1.0)).xy, q_xb = (jn_DBi * vec3(q_y, 1.0)).xy, q_xm;
    q_ok[0] = dot(q_xa - jn_J, jn_u) <= -0.5 * jn_w ? 1.0 : 0.0;
    q_ok[2] = dot(q_xb - jn_J, jn_u) >= 0.5 * jn_w ? 1.0 : 0.0;
    q_ok[1] = jn_inv_band(q_y, q_xm) ? 1.0 : 0.0;
    if (q_ok[1] > 0.5) {
        // keep the band solution only if it maps back onto this pixel (rejects points behind the curve ends and
        // beyond the centre of curvature)
        int q_pt;
        vec2 q_back = jn_fwd(q_xm, q_pt);
        if (q_pt != 1 || length(q_back - q_y) > 0.75 + 0.5 / max(aurea.layer.z, 1e-3)) q_ok[1] = 0.0;
    }
    q_c[0] = q_ok[0] > 0.5 ? jn_tex(q_xa) : vec4(0.0);
    q_c[1] = q_ok[1] > 0.5 ? jn_tex(q_xm) : vec4(0.0);
    q_c[2] = q_ok[2] > 0.5 ? jn_tex(q_xb) : vec4(0.0);
    int q_f = int(front + 0.5);
    int q_o0 = q_f == 0 ? 0 : (q_f == 1 ? 2 : 1);
    int q_o1 = q_f == 0 ? 1 : (q_f == 1 ? 1 : 0);
    int q_o2 = q_f == 0 ? 2 : (q_f == 1 ? 0 : 2);
    // composite back to front
    vec4 q_out = q_c[q_o2];
    q_out = q_c[q_o1] + q_out * (1.0 - q_c[q_o1].a);
    q_out = q_c[q_o0] + q_out * (1.0 - q_c[q_o0].a);
    return q_out;
}
"""

JN_FINAL = JN_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    jn_setup();
    vec2 q_y = px_px(uv);
    vec2 q_dx = dFdx(q_y), q_dy = dFdy(q_y);
    int q_ss = quality > 0.5 ? 2 : 1;
    vec4 q_out = vec4(0.0);
    for (int q_j = 0; q_j < 2; ++q_j) for (int q_i = 0; q_i < 2; ++q_i) {
        if (q_i >= q_ss || q_j >= q_ss) continue;
        vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_ss) - 0.5;
        q_out += jn_render(q_y + q_dx * q_o.x + q_dy * q_o.y);
    }
    q_out /= float(q_ss * q_ss);
    if (showGuides > 0.5) {
        float q_w = 1.5 * px_k() + 1.0 / max(aurea.layer.z, 1e-3), q_aa = 1.0 / max(aurea.layer.z, 1e-3);
        float q_d = 1e20;
        vec2 q_prev = jn_P0;
        for (int q_i = 1; q_i <= 24; ++q_i) { vec2 q_p = jn_bez(float(q_i) / 24.0); q_d = min(q_d, bx_sd_seg(q_y, q_prev, q_p)); q_prev = q_p; }
        q_out = bx_over(q_out, vec3(1.0, 0.8, 0.2), bx_line(q_d, q_w, q_aa));
        // band edges in the rest pose and the pivots
        vec2 q_e0 = jn_J - jn_u * jn_w * 0.5, q_e1 = jn_J + jn_u * jn_w * 0.5;
        float q_h = 0.6 * max(aurea.layer.x, aurea.layer.y);
        q_out = bx_over(q_out, vec3(0.3, 0.9, 1.0), bx_line(bx_sd_seg(q_y, (jn_DA * vec3(q_e0 - jn_v * q_h, 1.0)).xy, (jn_DA * vec3(q_e0 + jn_v * q_h, 1.0)).xy), q_w * 0.6, q_aa) * 0.6);
        q_out = bx_over(q_out, vec3(1.0, 0.4, 0.8), bx_line(bx_sd_seg(q_y, (jn_DB * vec3(q_e1 - jn_v * q_h, 1.0)).xy, (jn_DB * vec3(q_e1 + jn_v * q_h, 1.0)).xy), q_w * 0.6, q_aa) * 0.6);
        q_out = bx_over(q_out, vec3(0.3, 0.9, 1.0), bx_ring(q_y, (jn_DA * vec3(px_pt(aPivot), 1.0)).xy, 9.0 * px_k() + 2.0 * q_aa, q_w, q_aa));
        q_out = bx_over(q_out, vec3(1.0, 0.4, 0.8), bx_ring(q_y, (jn_DB * vec3(px_pt(bPivot), 1.0)).xy, 9.0 * px_k() + 2.0 * q_aa, q_w, q_aa));
        q_out = bx_over(q_out, vec3(1.0, 0.8, 0.2), bx_dot(q_y, jn_bez(0.5), 5.0 * px_k() + q_aa, q_aa));
    }
    return q_out;
}
"""

JN_JS = r"""
// the layer a layer parameter points at (the value may be a layer, an index or a name)
function jnParentLayer(fx, id) {
    var v = null;
    try { v = bxProp(fx, id).value; } catch (err) { v = null; }
    var c = bxComp();
    if (v && typeof v === "object" && v.name !== undefined) return v;
    if (typeof v === "number" && v > 0) { try { return c.layers[v] || c.layer(v); } catch (err) { return null; } }
    if (typeof v === "string" && v.length) {
        for (var i = 1; i <= c.layers.length; i++) {
            var L = null;
            try { L = c.layers[i] || c.layer(i); } catch (err) { L = null; }
            if (L && L.name === v) return L;
        }
    }
    return null;
}
// rest pose = the parents' transforms at the playhead (composition px, radians, scale)
function jnStoreRest() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var t = bxComp().time;
        if (bxGet(fx, "parentMode") > 0.5)
            throw new Error("Manual parents use the A / B Rotation and Offset values directly; a rest pose is only stored for Parent Mode: Layers.");
        var pa = jnParentLayer(fx, "parentA"), pb = jnParentLayer(fx, "parentB");
        if (!pa || !pb) throw new Error("Pick Parent A and Parent B layers first (or use Manual parents).");
        var a = bxXform(pa, t), b = bxXform(pb, t);
        bxSet(fx, "restAX", a.p[0], null); bxSet(fx, "restAY", a.p[1], null);
        bxSet(fx, "restARot", a.r, null); bxSet(fx, "restAScale", a.s[0], null);
        bxSet(fx, "restBX", b.p[0], null); bxSet(fx, "restBY", b.p[1], null);
        bxSet(fx, "restBRot", b.r, null); bxSet(fx, "restBScale", b.s[0], null);
        bxSet(fx, "restCaptured", 1, null);
        // pivots on the parents' anchors, joint half way, in this layer's space
        var xf = bxXform(layer, t), size = bxLayerSize(layer);
        var qa = bxCompToLayer(xf, a.p), qb = bxCompToLayer(xf, b.p);
        bxSet(fx, "aPivot", [qa[0] / size[0], qa[1] / size[1]], null);
        bxSet(fx, "bPivot", [qb[0] / size[0], qb[1] / size[1]], null);
        if (bxGet(fx, "autoJoint") > 0.5) bxSet(fx, "jointPoint", [(qa[0] + qb[0]) / 2 / size[0], (qa[1] + qb[1]) / 2 / size[1]], null);
        bxReport("Rest pose stored at " + t.toFixed(2) + " s.");
        return true;
    } catch (err) { return bxFail(err); }
}
// two nulls as parents at the pivots, linked and stored as the rest pose
function jnCreateParents() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var c = bxComp(), xf = bxXform(layer, c.time), size = bxLayerSize(layer);
        var ids = ["aPivot", "bPivot"], names = [" Parent A", " Parent B"], made = [];
        for (var i = 0; i < 2; i++) {
            var p = bxGet(fx, ids[i]);
            var q = bxLayerToComp(xf, [p[0] * size[0], p[1] * size[1]]);
            var n = c.layers.addNull();
            n.name = layer.name + names[i];
            n.position.setValue([q[0], q[1]]);
            made.push(n);
        }
        // the API for linking a layer parameter from a script is not documented: try the layer, its index, its id
        var ids2 = ["parentA", "parentB"];
        for (var j = 0; j < 2; j++) {
            var cands = [made[j], made[j].index, made[j].id];
            for (var q = 0; q < cands.length; q++) {
                try { bxProp(fx, ids2[j]).setValue(cands[q]); } catch (err) { continue; }
                var got = jnParentLayer(fx, ids2[j]);
                if (got && String(got.id) === String(made[j].id)) break;
            }
        }
        bxSet(fx, "parentMode", 0, null);
        var la = jnParentLayer(fx, "parentA"), lb = jnParentLayer(fx, "parentB");
        if (!la || !lb || String(la.id) !== String(made[0].id) || String(lb.id) !== String(made[1].id)) {
            bxReport("Nulls created. Pick \"" + made[0].name + "\" and \"" + made[1].name + "\" in Parent A / Parent B, then run Store Rest Pose.");
            return true;
        }
        jnStoreRest();
        bxReport("Parents created: rotate or move them to bend the layer.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def joint():
    g = G()
    g.final(JN_FINAL)
    params = [
        E("parentMode", "Parents", ["Layers", "Manual"], 1),
        vis(LY("parentA", "Parent A Layer"), "parentMode", 0),
        vis(LY("parentB", "Parent B Layer"), "parentMode", 0),
        vis(B("followScale", "Follow Parent Scale", False), "parentMode", 0),
        PT("aPivot", "Parent A Pivot", (0.3, 0.5)),
        vis(A("aRot", "Parent A Rotation", 0, -720, 720), "parentMode", 1),
        vis(F("aOffX", "Parent A Offset X", 0, -10000, 10000), "parentMode", 1),
        vis(F("aOffY", "Parent A Offset Y", 0, -10000, 10000), "parentMode", 1),
        PT("bPivot", "Parent B Pivot", (0.5, 0.5)),
        vis(A("bRot", "Parent B Rotation", 0, -720, 720), "parentMode", 1),
        vis(F("bOffX", "Parent B Offset X", 0, -10000, 10000), "parentMode", 1),
        vis(F("bOffY", "Parent B Offset Y", 0, -10000, 10000), "parentMode", 1),
        PT("jointPoint", "Joint Location", (0.5, 0.5)),
        B("autoJoint", "Joint Between Pivots (script)", True),
        E("limbAxis", "Limb Axis", ["From Pivots", "Angle"], 0),
        vis(A("limbAngle", "Limb Angle", 0), "limbAxis", 1),
        F("bendLocation", "Bend Location %", 0, -300, 300),
        F("bendWidth", "Bend Width", 240, 2, 5000),
        F("tension", "Bezier Tension %", 100, 0, 300),
        F("midpoint", "Midpoint %", 0, -90, 90),
        F("squashStretch", "Squash and Stretch Strength %", 70, 0, 200),
        B("noFold", "Avoid Self-Intersection", True),
        E("front", "In Front", ["Parent A Side", "Parent B Side", "Bend"], 1),
        E("quality", "Quality", ["Normal", "High (4x)"], 1),
        E("sampling", "Sampling", ["Bilinear", "Bicubic"], 1),
        B("showGuides", "Show Guides", True),
        show_data_param(),
    ]
    for p in ("A", "B"):
        params += [vis(F(f"rest{p}X", f"Rest {p} X", 0, -100000, 100000), "showData", True),
                   vis(F(f"rest{p}Y", f"Rest {p} Y", 0, -100000, 100000), "showData", True),
                   vis(F(f"rest{p}Rot", f"Rest {p} Rotation (rad)", 0, -100, 100), "showData", True),
                   vis(F(f"rest{p}Scale", f"Rest {p} Scale", 1, 0.0001, 1000), "showData", True)]
    params += [vis(B("restCaptured", "Rest Pose Stored", False), "showData", True)]
    presets = [
        {"name": "Elbow 60", "set": {"bRot": 60, "bPivot": [0.5, 0.5], "aPivot": [0.25, 0.5], "showGuides": True}},
        {"name": "Knee -90", "set": {"bRot": -90, "bPivot": [0.5, 0.5], "aPivot": [0.25, 0.5], "bendWidth": 320, "showGuides": False}},
        {"name": "Soft Bend", "set": {"bRot": 45, "aRot": -15, "bendWidth": 600, "tension": 140, "showGuides": False}},
        {"name": "Stretch", "set": {"bOffX": 260, "bRot": 20, "squashStretch": 100, "showGuides": False}},
        {"name": "Squash", "set": {"bOffX": -90, "bRot": -30, "squashStretch": 120, "showGuides": False}},
        {"name": "Tight Fold", "set": {"bRot": 150, "bendWidth": 200, "front": 2, "showGuides": True}},
    ]
    script = _js_header("BX Joint", "joint") + JN_JS
    ui = {"actions": [
        {"id": "jnRest", "title": "Joint: Store Rest Pose", "placement": "layer.menu", "call": "jnStoreRest"},
        {"id": "jnRestBar", "title": "Joint: Store Rest Pose", "placement": "layer.toolbar", "icon": "link",
         "call": "jnStoreRest"},
        {"id": "jnNulls", "title": "Joint: Create Parent Nulls", "placement": "layer.menu", "call": "jnCreateParents"},
    ]}
    return fx("joint", "BX Joint", "Joint", "Distort",
              "One layer, two parents: the A side follows parent A, the B side parent B, and the band between them"
              " bends along a cubic bezier (tension, midpoint, bend location and width) with area-keeping squash"
              " and stretch and an inner-side compression that never folds. Parents are layers (moved, rotated and"
              " optionally scaled since the stored rest pose) or manual pivots with rotation and offset. Exact"
              " inverse mapping with layer order of the parts, supersampling, guides. Scripts store the rest pose"
              " and create parent nulls.",
              params, g.passes, presets=presets, margin=800, script=script, ui=ui, kind="shader3d")


EFFECTS.append(joint())
