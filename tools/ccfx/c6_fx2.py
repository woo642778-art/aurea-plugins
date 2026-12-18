"""Flowers Bloom (growing plants with stems, leaves, side buds and seven flower types that open, with wind),
keyboardFX (a generated keyboard in QWERTY, AZERTY or DVORAK with key styles, backlight and typing driven by baked
key presses or automatic random typing) and CuttanaNir 2 (write on of text and shapes along their own strokes:
every glyph or part is traced from its start point outward by geodesic distance, with per part stagger, pen tip,
outline mode and erase).

Maths, defaults, presets and look are written independently.
"""
from lib import F, I, A, PT, C, B, E, vis
from px_common import G, PX, fx
from px_text import EASE, EASES
from c6_gen import C6, COMP_OPTS
import c6_font

EFFECTS = []

# ===================================================================================================== Flowers Bloom
FB_FINAL = C6 + r"""
vec2 fb_bez(vec2 q_a, vec2 q_b, vec2 q_c, float q_u) { float q_v = 1.0 - q_u; return q_v * q_v * q_a + 2.0 * q_u * q_v * q_b + q_u * q_u * q_c; }
vec2 fb_tan(vec2 q_a, vec2 q_b, vec2 q_c, float q_u) { vec2 q_d = 2.0 * (1.0 - q_u) * (q_b - q_a) + 2.0 * q_u * (q_c - q_b); return length(q_d) > 1e-5 ? normalize(q_d) : vec2(0.0, -1.0); }
float fb_segd(vec2 q_p, vec2 q_a, vec2 q_b, out float q_h) { vec2 q_pa = q_p - q_a, q_ba = q_b - q_a; q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0); return length(q_pa - q_ba * q_h); }
// paint q_c (straight colour) with signed coverage distance q_sd (px, > 0 inside) over q_acc, with outline
void fb_paint(inout vec4 q_acc, vec3 q_c, float q_sd, float q_aa) {
    float q_ow = outlineWidth * px_k();
    float q_cov = clamp(q_sd / q_aa + 0.5, 0.0, 1.0);
    if (q_cov <= 0.0) return;
    vec3 q_col = q_ow > 0.0 ? mix(outlineColor.rgb, q_c, clamp((q_sd - q_ow) / q_aa + 0.5, 0.0, 1.0)) : q_c;
    q_acc = vec4(q_col, 1.0) * q_cov + q_acc * (1.0 - q_cov);
}
float fl_shrink() { return 0.17; }
// petal half width at normalised position q_x (0 base .. 1 tip)
float fb_petal(float q_x, float q_round, float q_point) {
    if (q_x <= 0.0 || q_x >= 1.0) return -1.0;
    float q_e = 2.0 * q_x - 1.0;
    float q_o = sqrt(max(1.0 - q_e * q_e, 0.0));
    float q_p = (1.0 - q_x) * sqrt(max(q_x * 2.2, 0.0));                        // pointed tip, round base
    return mix(q_o, q_p, q_point);
}
// front facing flower head: q_l local px (x right, y up), q_R radius, q_o opening 0..1
void fb_front(inout vec4 q_acc, vec2 q_l, float q_R, float q_o, int q_ty, vec3 q_h, float q_aa) {
    float q_r = length(q_l);
    if (q_r > q_R * 1.25 + 4.0) return;
    float q_th = atan(q_l.y, q_l.x);
    float q_oe = px_ease(q_o, 2);
    int q_layers = q_ty == 2 ? 4 : (q_ty == 1 || q_ty == 4 ? 2 : 1);
    if (q_ty == 0 || q_ty == 1 || q_ty == 2 || q_ty == 4) q_layers = max(q_layers, int(petalLayers + 0.5));
    float q_n = q_ty == 4 ? 3.0 : (q_ty == 2 ? 5.0 : petals);
    float q_cr = q_R * centerSize * 0.01 * (q_ty == 1 ? 1.6 : (q_ty == 2 ? 0.0 : 1.0));
    if (q_ty == 6) {                                                              // puff: seed rays with tufts
        float q_k = 48.0;
        float q_a = (floor(q_th / 6.2831853 * q_k + 0.5)) / q_k * 6.2831853;
        vec2 q_dir = vec2(cos(q_a), sin(q_a));
        float q_len = q_R * mix(0.3, 1.0, q_oe);
        float q_hh; float q_d = fb_segd(q_l, q_dir * q_cr * 0.6, q_dir * q_len, q_hh);
        fb_paint(q_acc, mix(petalInner.rgb, petalOuter.rgb, q_hh), 0.9 * px_k() - q_d, q_aa);
        float q_tf = length(q_l - q_dir * q_len) - q_R * 0.07 * q_oe;
        fb_paint(q_acc, petalOuter.rgb, -q_tf, q_aa);
        fb_paint(q_acc, centerColor.rgb, q_cr * 0.6 - q_r, q_aa);
        return;
    }
    for (int q_L = 0; q_L < 4; ++q_L) {
        if (q_L >= q_layers) break;
        float q_fl = float(q_L);
        float q_lr = q_R * (1.0 - fl_shrink() * q_fl) * mix(0.28, 1.0, q_oe);
        float q_off = q_fl * (q_ty == 2 ? 2.3999632 : 3.14159265 / q_n) + q_h.x * 6.2831853 + petalRotation;
        float q_pw = (q_ty == 2 ? 0.95 : petalWidth * 0.01) * mix(0.55, 1.0, q_oe);
        float q_pt = q_ty == 4 ? 0.9 : (q_ty == 2 ? 0.0 : pointiness * 0.01);
        float q_seg = 6.2831853 / q_n;
        float q_ai = floor((q_th - q_off) / q_seg + 0.5);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            float q_a = (q_ai + float(q_j)) * q_seg + q_off;
            vec2 q_dir = vec2(cos(q_a), sin(q_a)), q_nr = vec2(-q_dir.y, q_dir.x);
            float q_x = dot(q_l, q_dir), q_y = dot(q_l, q_nr);
            float q_r0 = q_cr * 0.5;
            float q_xn = (q_x - q_r0) / max(q_lr - q_r0, 1.0);
            float q_bw = (q_lr - q_r0) * q_pw * (q_ty == 0 ? 0.22 : 0.5) * (q_ty == 2 ? 1.6 : 1.0);
            float q_hw = fb_petal(q_xn, 1.0, q_pt) * q_bw;
            float q_sd = q_hw < 0.0 ? -1e3 : min(q_hw - abs(q_y), min(q_xn, 1.0 - q_xn) * (q_lr - q_r0));
            if (q_sd < -q_aa) continue;
            vec3 q_c = mix(petalInner.rgb, petalOuter.rgb, smoothstep(0.0, 1.0, q_xn));
            q_c = mix(q_c, q_c * (0.6 + 0.4 * fract(q_h.y * 7.0 + q_fl * 0.37)), hueRandom * 0.01);
            if (q_ty == 2) q_c *= 0.72 + 0.28 * (1.0 - q_fl / 4.0);
            q_c *= 1.0 - 0.22 * shading * 0.01 * exp(-pow(q_y / max(q_bw * 0.18, 0.5), 2.0)) * smoothstep(0.1, 0.5, q_xn);
            q_c *= 1.0 - 0.35 * shading * 0.01 * (1.0 - smoothstep(0.0, 0.35, q_xn));
            if (q_ty == 4) {                                                          // lily stripe and spots
                q_c = mix(q_c, petalInner.rgb * 0.8, exp(-pow(q_y / max(q_bw * 0.15, 0.5), 2.0)) * (1.0 - q_xn));
                vec2 q_sp = vec2(q_xn * 9.0, q_y / max(q_bw, 1.0) * 4.0);
                float q_dd = length(fract(q_sp + vec2(0.0, q_h.z * 3.0)) - 0.5);
                q_c = mix(q_c, petalInner.rgb * 0.45, smoothstep(0.22, 0.12, q_dd) * step(q_xn, 0.5) * step(0.12, q_xn));
            }
            fb_paint(q_acc, q_c, q_sd, q_aa);
        }
    }
    if (q_ty == 2) {                                                              // rose: spiral heart
        float q_sp = fract((q_th / 6.2831853) + log(max(q_r, 1.0) / max(q_R * 0.05, 1.0)) * 0.9);
        float q_cc = q_R * 0.42 * mix(0.6, 1.0, q_oe);
        if (q_r < q_cc) {
            vec3 q_c = mix(petalInner.rgb * 0.6, petalInner.rgb, smoothstep(0.0, 1.0, q_sp));
            fb_paint(q_acc, q_c, q_cc - q_r, q_aa);
        }
        return;
    }
    if (q_cr > 0.0) {
        float q_cd = q_cr * mix(0.7, 1.0, q_oe);
        vec3 q_c = centerColor.rgb;
        if (q_ty == 1) {                                                          // sunflower seed lattice
            float q_lr = log(max(q_r, 1.0));
            float q_s1 = sin(q_th * 21.0 + q_lr * 34.0), q_s2 = sin(q_th * 34.0 - q_lr * 55.0);
            q_c *= 0.65 + 0.35 * smoothstep(-0.2, 0.6, q_s1 * q_s2);
            q_c = mix(q_c * 0.6, q_c, smoothstep(q_cd * 0.2, q_cd, q_r));
        } else {
            float q_dots = q_noise01(vec3(q_l / max(q_cd * 0.22, 1.0), q_h.z * 9.0));
            q_c *= 0.8 + 0.35 * q_dots;
            q_c *= 1.0 - 0.3 * (q_r / q_cd) * (q_r / q_cd);
        }
        if (q_ty == 4) {                                                          // lily stamens
            for (int q_s = 0; q_s < 6; ++q_s) {
                float q_a = float(q_s) * 1.0471976 + q_h.x * 6.2831853 + 0.5;
                vec2 q_e = vec2(cos(q_a), sin(q_a)) * q_R * 0.55 * q_oe;
                float q_hh; float q_d = fb_segd(q_l, vec2(0.0), q_e, q_hh);
                fb_paint(q_acc, centerColor.rgb * 0.9, 0.9 * px_k() - q_d, q_aa);
                fb_paint(q_acc, vec3(0.45, 0.2, 0.05), q_R * 0.05 - length(q_l - q_e), q_aa);
            }
            return;
        }
        fb_paint(q_acc, q_c, q_cd - q_r, q_aa);
    }
}
// side facing cup (tulip) and hanging bell; q_l local px (x right, y up from the stem tip)
void fb_side(inout vec4 q_acc, vec2 q_l, float q_R, float q_o, int q_ty, vec3 q_h, float q_aa) {
    float q_oe = px_ease(q_o, 2);
    if (q_ty == 3) {
        float q_H = q_R * 1.5 * mix(0.55, 1.0, q_oe), q_W = q_R * 0.62;
        for (int q_k = 0; q_k < 3; ++q_k) {
            float q_s = q_k == 0 ? -1.0 : (q_k == 1 ? 1.0 : 0.0);
            float q_ang = q_s * (0.12 + 0.45 * q_oe) * openAngle * 0.01;
            vec2 q_q = q_l; float q_c0 = cos(-q_ang), q_s0 = sin(-q_ang);
            q_q = vec2(q_c0 * q_q.x - q_s0 * q_q.y, q_s0 * q_q.x + q_c0 * q_q.y);
            q_q.x -= q_s * q_W * 0.18;
            float q_yn = q_q.y / q_H;
            float q_hw = q_W * (q_k == 2 ? 0.85 : 0.7) * fb_petal(q_yn, 1.0, pointiness * 0.01 * 0.6);
            float q_sd = q_hw < 0.0 ? -1e3 : min(q_hw - abs(q_q.x), min(q_yn, 1.0 - q_yn) * q_H);
            vec3 q_c = mix(petalInner.rgb, petalOuter.rgb, smoothstep(0.0, 1.0, q_yn));
            q_c *= (q_k == 2 ? 1.0 : 0.82) * (1.0 - 0.3 * shading * 0.01 * pow(abs(q_q.x) / max(q_hw, 1.0), 3.0));
            fb_paint(q_acc, q_c, q_sd, q_aa);
        }
        return;
    }
    // bell: hangs below the tip, flared scalloped mouth
    vec2 q_q = vec2(q_l.x, -q_l.y);
    float q_H = q_R * 1.35 * mix(0.6, 1.0, q_oe);
    float q_yn = q_q.y / q_H;
    float q_W = q_R * 0.55;
    float q_hw = q_W * (0.3 + 0.7 * pow(clamp(q_yn, 0.0, 1.0), 1.2) + 0.35 * q_oe * pow(clamp(q_yn, 0.0, 1.0), 6.0));
    float q_lip = q_H * (1.0 + 0.07 * cos(q_q.x / max(q_hw, 1.0) * 3.14159 * 2.5));
    float q_sd = min(q_hw - abs(q_q.x), min(q_q.y, q_lip - q_q.y));
    vec3 q_c = mix(petalInner.rgb, petalOuter.rgb, q_yn);
    q_c *= 1.0 - 0.35 * shading * 0.01 * pow(abs(q_q.x) / max(q_hw, 1.0), 2.0);
    fb_paint(q_acc, q_c, q_sd, q_aa);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    vec2 q_p = px_px(uv);
    float q_t = aurea.time.x;
    float q_aa = 0.9 / max(aurea.layer.z, 1e-3);
    vec4 q_acc = vec4(0.0);
    int q_n = int(stems + 0.5);
    int q_ty = int(flowerType + 0.5);
    float q_G = growth * 0.01, q_st = stagger * 0.01;
    for (int q_s = 0; q_s < 24; ++q_s) {
        if (q_s >= q_n) break;
        float q_fs = float(q_s);
        vec3 q_h = q_hash3(vec3(q_fs, seed, 11.0)), q_h2 = q_hash3(vec3(q_fs, seed, 12.0));
        float q_f01 = q_n > 1 ? q_fs / float(q_n - 1) : 0.5;
        // plant timeline
        float q_ord = int(growOrder + 0.5) == 0 ? q_h.x : (int(growOrder + 0.5) == 1 ? q_f01 : abs(q_f01 - 0.5) * 2.0);
        float q_g = clamp(q_G * (1.0 + q_st) - q_ord * q_st, 0.0, 1.0);
        q_g = px_ease(q_g, int(easing + 0.5));
        if (q_g <= 0.0) continue;
        float q_bs = bloomStart * 0.01;
        float q_sg = clamp(q_g / max(q_bs + 0.15, 0.05), 0.0, 1.0);
        float q_bo = clamp((q_g - q_bs) / max(1.0 - q_bs, 0.02), 0.0, 1.0);
        // stem curve
        vec2 q_b = int(baseMode + 0.5) == 0 ? px_pt(base1) + (q_h2.x - 0.5) * baseJitter * q_k * vec2(1.0, 0.0)
                                            : mix(px_pt(base1), px_pt(base2), clamp((q_fs + 0.5 + (q_h2.x - 0.5) * baseJitter * 0.01) / float(q_n), 0.0, 1.0));
        float q_ang = (q_n > 1 ? (q_f01 - 0.5) * spreadAngle : 0.0) + (q_h.y - 0.5) * 2.0 * angleRandom + leanAngle;
        float q_wph = q_h.z * 6.2831853;
        float q_w = windAmount * (sin(q_t * windSpeed * 6.2831853 + q_wph * 0.3 + q_b.x * 0.002 / q_k) + 0.35 * sin(q_t * windSpeed * 14.6 + q_wph));
        float q_H = height * q_k * (1.0 + (q_h2.y - 0.5) * 2.0 * heightRandom * 0.01);
        vec2 q_dir = vec2(sin(q_ang + q_w * 0.5), -cos(q_ang + q_w * 0.5)), q_pr = vec2(-q_dir.y, q_dir.x);
        float q_cv = curvature * 0.01 * (q_h2.z > 0.5 ? 1.0 : -1.0) * (0.5 + q_h.x);
        vec2 q_P0 = q_b, q_P2 = q_b + q_dir * q_H + q_pr * q_H * sin(q_w) * 0.35;
        if (q_ty == 5) q_P2 += q_pr * q_H * 0.22 * (q_cv >= 0.0 ? 1.0 : -1.0);
        vec2 q_P1 = q_b + q_dir * q_H * 0.55 + q_pr * q_cv * q_H * 0.5;
        float q_R = flowerSize * q_k * (1.0 + (q_h.z - 0.5) * sizeRandom * 0.02);
        // cull
        vec2 q_mid = 0.5 * (q_P0 + q_P2);
        if (length(q_p - q_mid) > q_H * 0.75 + q_R * 1.6 + leafSize * q_k + 8.0) continue;
        // stem
        float q_sw = stemWidth * q_k;
        float q_best = 1e5, q_bu = 0.0;
        vec2 q_a = q_P0;
        for (int q_i = 1; q_i <= 12; ++q_i) {
            float q_u = q_sg * float(q_i) / 12.0;
            vec2 q_c = fb_bez(q_P0, q_P1, q_P2, q_u);
            float q_hh; float q_d = fb_segd(q_p, q_a, q_c, q_hh);
            if (q_d < q_best) { q_best = q_d; q_bu = q_sg * (float(q_i - 1) + q_hh) / 12.0; }
            q_a = q_c;
        }
        float q_wu = q_sw * 0.5 * mix(1.0, taper * 0.01, q_bu);
        vec3 q_stc = stemColor.rgb * (1.0 - 0.25 * shading * 0.01 * q_bu);
        fb_paint(q_acc, q_stc, q_wu - q_best, q_aa);
        // leaves
        int q_nl = int(leaves + 0.5);
        for (int q_j = 0; q_j < 24; ++q_j) {
            if (q_j >= q_nl) break;
            float q_fj = float(q_j);
            vec3 q_lh = q_hash3(vec3(q_fs * 31.0 + q_fj, seed, 13.0));
            float q_uj = mix(leafStart * 0.01, 0.92, (q_fj + 0.5) / float(q_nl)) + (q_lh.x - 0.5) * 0.05;
            float q_ls = smoothstep(q_uj, q_uj + 0.22, q_sg);
            if (q_ls <= 0.0) continue;
            vec2 q_lp = fb_bez(q_P0, q_P1, q_P2, q_uj);
            vec2 q_lt = fb_tan(q_P0, q_P1, q_P2, q_uj);
            float q_side = int(leafArrangement + 0.5) == 0 ? (mod(q_fj, 2.0) < 0.5 ? 1.0 : -1.0) : (q_lh.y > 0.5 ? 1.0 : -1.0);
            float q_la = q_side * (leafAngle + (q_lh.z - 0.5) * leafAngleRandom) + sin(q_t * windSpeed * 9.0 + q_fj * 1.7 + q_wph) * windAmount * 0.3;
            vec2 q_ld = vec2(cos(q_la) * q_lt.x - sin(q_la) * q_lt.y, sin(q_la) * q_lt.x + cos(q_la) * q_lt.y);
            vec2 q_ln = vec2(-q_ld.y, q_ld.x);
            float q_len = leafSize * q_k * q_ls * (0.75 + 0.5 * q_lh.x) * mix(1.0, 0.55, q_uj * leafTaper * 0.01);
            vec2 q_q = q_p - q_lp;
            float q_x = dot(q_q, q_ld), q_y = dot(q_q, q_ln);
            float q_xn = q_x / max(q_len, 1.0);
            int q_lsh = int(leafShape + 0.5);
            float q_hw = q_lsh == 0 ? fb_petal(q_xn, 1.0, 0.85) : (q_lsh == 1 ? fb_petal(q_xn, 1.0, 0.0) : (q_lsh == 2 ? fb_petal(q_xn, 1.0, 0.4) * 1.3 : fb_petal(q_xn, 1.0, 1.0) * 0.45));
            q_hw *= q_len * leafWidth * 0.01 * 0.5;
            float q_sd = q_hw < 0.0 ? -1e3 : min(q_hw - abs(q_y), min(q_xn, 1.0 - q_xn) * q_len);
            if (q_sd < -q_aa) continue;
            vec3 q_lc = mix(leafColor.rgb, leafColor2.rgb, q_lh.y);
            q_lc *= 1.0 - 0.25 * shading * 0.01 * step(0.0, q_y * q_side);
            q_lc = mix(q_lc, q_lc * 0.65, exp(-pow(q_y / max(0.9 * q_k, 0.5), 2.0)) * step(0.04, q_xn) * step(q_xn, 0.9) * shading * 0.01);
            fb_paint(q_acc, q_lc, q_sd, q_aa);
            // side buds
            if (q_j >= q_nl - int(sideBuds + 0.5) && q_bo > 0.0) {
                vec2 q_bp = q_lp + q_ld * q_len * 0.15 + q_lt * q_R * 0.25;
                vec2 q_bl = vec2(dot(q_p - q_bp, vec2(-q_lt.y, q_lt.x)), dot(q_p - q_bp, q_lt));
                if (q_ty == 3 || q_ty == 5) fb_side(q_acc, q_bl, q_R * 0.45, q_bo, q_ty, q_lh, q_aa);
                else fb_front(q_acc, q_bl, q_R * 0.45, q_bo, q_ty, q_lh, q_aa);
            }
        }
        // flower head
        if (q_bo > 0.0) {
            vec2 q_tip = fb_bez(q_P0, q_P1, q_P2, q_sg);
            vec2 q_tt = fb_tan(q_P0, q_P1, q_P2, q_sg);
            vec2 q_tx = vec2(-q_tt.y, q_tt.x);
            vec2 q_l = vec2(dot(q_p - q_tip, q_tx), dot(q_p - q_tip, q_tt));
            if (q_ty == 3 || q_ty == 5) fb_side(q_acc, q_l, q_R, q_bo, q_ty, q_h, q_aa);
            else {
                q_l.y -= q_R * 0.12;
                q_l.y /= max(cos(faceTilt), 0.2);
                fb_front(q_acc, q_l, q_R, q_bo, q_ty, q_h, q_aa);
            }
        }
    }
    return c6_comp(q_acc, q_src, int(composite + 0.5));
}
"""


def flowers_bloom():
    g = G()
    g.final(FB_FINAL)
    TYPES = ["Daisy", "Sunflower", "Rose", "Tulip", "Star Lily", "Bell", "Puff (dandelion)"]
    params = [
        E("flowerType", "Flower", TYPES, 0),
        F("growth", "Growth (%)", 100, 0, 100), F("stagger", "Stagger (%)", 60, 0, 300),
        E("growOrder", "Order", ["Random", "Left To Right", "Center Out"], 0), E("easing", "Easing", EASES, 3),
        F("bloomStart", "Bloom Starts At (%)", 60, 5, 95),
        I("stems", "Plants", 7, 1, 24), F("seed", "Random Seed", 3, 0, 10000),
        E("baseMode", "Base", ["Point", "Line"], 1), PT("base1", "Base Start", (0.12, 0.96)), PT("base2", "Base End", (0.88, 0.96)),
        F("baseJitter", "Base Jitter", 30, 0, 400),
        F("height", "Height", 520, 10, 8000), F("heightRandom", "Height Random (%)", 30, 0, 100),
        A("spreadAngle", "Fan Spread", 30, 0, 180), A("angleRandom", "Angle Random", 12, 0, 90), A("leanAngle", "Lean", 0, -90, 90),
        F("curvature", "Curvature (%)", 35, 0, 200),
        F("stemWidth", "Stem Width", 9, 0.5, 200), F("taper", "Stem Tip Width (%)", 45, 0, 100),
        I("leaves", "Leaves Per Stem", 4, 0, 24), E("leafShape", "Leaf Shape", ["Pointed", "Oval", "Round", "Grass Blade"], 0),
        E("leafArrangement", "Leaf Arrangement", ["Alternate", "Random"], 0),
        F("leafSize", "Leaf Size", 120, 2, 2000), F("leafWidth", "Leaf Width (%)", 45, 5, 200), F("leafTaper", "Smaller Toward Top (%)", 40, 0, 100),
        A("leafAngle", "Leaf Angle", 50, 0, 180), A("leafAngleRandom", "Leaf Angle Random", 20, 0, 180), F("leafStart", "Leaves Start (% of stem)", 12, 0, 90),
        I("sideBuds", "Side Buds", 0, 0, 6),
        F("flowerSize", "Flower Size", 90, 2, 2000), F("sizeRandom", "Flower Size Random (%)", 25, 0, 100),
        F("petals", "Petals", 14, 3, 48), F("petalLayers", "Petal Layers", 1, 1, 4), F("petalWidth", "Petal Width (%)", 100, 10, 400),
        F("pointiness", "Pointiness (%)", 20, 0, 100), A("petalRotation", "Petal Rotation", 0), F("centerSize", "Center Size (%)", 24, 0, 90),
        A("faceTilt", "Face Tilt", 15, 0, 75), F("openAngle", "Cup Opening (%)", 100, 0, 200),
        C("stemColor", "Stem Color", "#3E8E41"), C("leafColor", "Leaf Color", "#4CAF50"), C("leafColor2", "Leaf Color 2", "#2E7D32"),
        C("petalInner", "Petal Inner Color", "#FFFFFF"), C("petalOuter", "Petal Outer Color", "#F3F3F3"), C("centerColor", "Center Color", "#FFC107"),
        F("hueRandom", "Petal Shade Random (%)", 15, 0, 100), F("shading", "Shading (%)", 60, 0, 100),
        F("outlineWidth", "Outline Width", 0, 0, 40), C("outlineColor", "Outline Color", "#1B1B1B"),
        F("windAmount", "Wind (radians)", 0.06, 0, 1.5), F("windSpeed", "Wind Speed", 0.35, 0, 10),
        E("composite", "Composite", COMP_OPTS, 1),
    ]
    presets = [
        {"name": "Daisy Field", "set": {"flowerType": 0, "stems": 9, "petals": 18}},
        {"name": "Sunflowers", "set": {"flowerType": 1, "petals": 22, "petalLayers": 2, "pointiness": 70, "petalInner": "#FFB300", "petalOuter": "#FFD54F",
                                       "centerColor": "#5D3A1A", "flowerSize": 120, "height": 640, "stemWidth": 14, "leafShape": 2, "leafSize": 150, "stems": 5}},
        {"name": "Roses", "set": {"flowerType": 2, "petalInner": "#B0002A", "petalOuter": "#E53950", "flowerSize": 70, "leaves": 6, "leafShape": 1,
                                  "leafSize": 70, "stemColor": "#2E5E2F", "stems": 6}},
        {"name": "Tulips", "set": {"flowerType": 3, "petalInner": "#D81B60", "petalOuter": "#F06292", "leafShape": 3, "leafSize": 300, "leaves": 2,
                                   "leafAngle": 18, "leafStart": 0, "flowerSize": 70, "stems": 8}},
        {"name": "Star Lilies", "set": {"flowerType": 4, "petalInner": "#E91E63", "petalOuter": "#FFF0F5", "centerColor": "#C5E1A5",
                                        "flowerSize": 110, "petalLayers": 2, "stems": 5}},
        {"name": "Bluebells", "set": {"flowerType": 5, "petalInner": "#3F51B5", "petalOuter": "#7986CB", "flowerSize": 40, "sideBuds": 5,
                                      "leaves": 6, "leafShape": 3, "curvature": 80, "stems": 6}},
        {"name": "Dandelions", "set": {"flowerType": 6, "petalInner": "#F5F5F5", "petalOuter": "#FFFFFF", "centerColor": "#C8B88A",
                                       "flowerSize": 80, "leaves": 3, "leafShape": 3, "stems": 6, "windAmount": 0.12}},
        {"name": "Bush", "set": {"flowerType": 0, "stems": 18, "leaves": 14, "leafShape": 1, "leafSize": 60, "leafAngleRandom": 90,
                                 "leafArrangement": 1, "height": 300, "spreadAngle": 120, "baseMode": 0, "base1": [0.5, 0.95],
                                 "flowerSize": 34, "petalInner": "#FF80AB", "petalOuter": "#FFC1D9", "sideBuds": 2}},
        {"name": "Cartoon", "set": {"outlineWidth": 3, "shading": 20, "flowerType": 0, "petalInner": "#FFFFFF", "centerColor": "#FFCA28"}},
        {"name": "Single Bloom", "set": {"stems": 1, "baseMode": 0, "base1": [0.5, 0.98], "height": 700, "flowerSize": 200, "flowerType": 2,
                                         "petalInner": "#C2185B", "petalOuter": "#F48FB1", "leaves": 4, "leafSize": 140}},
    ]
    return fx("flowers-bloom", "Flowers Bloom", "Flowers Bloom", "Generate",
              "Growing flowers and bushes: up to 24 plants from a point or a line, grown in random, left to right or"
              " centre out order with stagger and easing; curved stems with taper; leaves (pointed, oval, round or"
              " grass) that unfurl as the stem passes, with angle and arrangement; side buds; seven flower types"
              " (daisy, sunflower with seed spiral, layered rose, tulip cup, star lily with stripes and stamens,"
              " hanging bell, dandelion puff) that open in the last part of each plant's growth; petal count,"
              " layers, width, pointiness, centre, face tilt; colours with shade variation, shading, cartoon"
              " outline and wind. 10 presets.", params, g.passes, presets=presets)


EFFECTS.append(flowers_bloom())

# ======================================================================================================= keyboardFX
# physical rows: (width in key units, QWERTY label, AZERTY label, DVORAK label)
_ROWS = [
    [(1, "`", "`", "`")] + [(1, d, d, d) for d in "1234567890"] + [(1, "-", ")", "["), (1, "=", "=", "]"), (2, "\x10", "\x10", "\x10")],
    [(1.5, "\x13", "\x13", "\x13")] + [(1, a, b, c) for a, b, c in zip("QWERTYUIOP[]", "AZERTYUIOP^$", "',.PYFGCRL/=")] + [(1.5, "\\", "*", "\\")],
    [(1.75, "CAPS", "CAPS", "CAPS")] + [(1, a, b, c) for a, b, c in zip("ASDFGHJKL;'", "QSDFGHJKLM%", "AOEUIDHTNS-")] + [(2.25, "\x11", "\x11", "\x11")],
    [(2.25, "\x12", "\x12", "\x12")] + [(1, a, b, c) for a, b, c in zip("ZXCVBNM,./", "WXCVBN,;:!", ";QJKXBMWVZ")] + [(2.75, "\x12", "\x12", "\x12")],
    [(1.25, "CTRL", "CTRL", "CTRL"), (1.25, "OS", "OS", "OS"), (1.25, "ALT", "ALT", "ALT"), (6.25, " ", " ", " "),
     (1.25, "ALT", "ALT", "ALT"), (1.25, "FN", "FN", "FN"), (1.25, "MENU", "MENU", "MENU"), (1.25, "CTRL", "CTRL", "CTRL")],
]
KB_KEYS = []
for _r, _row in enumerate(_ROWS):
    _x = 0.0
    for _w, _q, _a, _d in _row:
        KB_KEYS.append(dict(row=_r, x=_x, w=_w, labels=(_q, _a, _d)))
        _x += _w
KB_SPACE = next(i for i, k in enumerate(KB_KEYS) if k["labels"][0] == " ")
KB_ENTER = next(i for i, k in enumerate(KB_KEYS) if k["labels"][0] == "\x11")
KB_BACK = next(i for i, k in enumerate(KB_KEYS) if k["labels"][0] == "\x10")


def kb_char_map(layout):
    """Character -> key index for a layout (used by the typing panel)."""
    m = {}
    for i, k in enumerate(KB_KEYS):
        lab = k["labels"][layout]
        if len(lab) == 1 and lab not in "\x10\x11\x12\x13":
            m[lab.lower()] = i
            m[lab] = i
    m[" "] = KB_SPACE
    m["\n"] = KB_ENTER
    m["\b"] = KB_BACK
    return m


def _kb_glsl():
    n = len(KB_KEYS)
    xs = ", ".join(f"{k['x']:.2f}" for k in KB_KEYS)
    ws = ", ".join(f"{k['w']:.2f}" for k in KB_KEYS)
    rs, cur = [], -1
    for i, k in enumerate(KB_KEYS):
        if k["row"] != cur:
            rs.append(i)
            cur = k["row"]
    rs.append(n)
    labs = []
    for lay in range(3):
        labs += [str(c6_font.pack(k["labels"][lay])) for k in KB_KEYS]
    letters = [i for i, k in enumerate(KB_KEYS) if k["row"] in (1, 2, 3) and k["w"] == 1]
    return f"""
const int KB_N = {n};
const float KBX[{n}] = float[]({xs});
const float KBW[{n}] = float[]({ws});
const int KBRS[6] = int[]({", ".join(map(str, rs))});
const int KBL[{3 * n}] = int[]({", ".join(labs)});
const int KB_LET[{len(letters)}] = int[]({", ".join(map(str, letters))});
const int KB_NLET = {len(letters)};
const int KB_SPACE = {KB_SPACE};
"""


KB_FINAL = C6 + c6_font.glsl() + "@@KB@@" + r"""
float kb_rbox(vec2 q_p, vec2 q_h, float q_r) { vec2 q_q = abs(q_p) - q_h + q_r; return length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) - q_r; }
vec3 kb_hue(float q_h) { return clamp(abs(fract(q_h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec2 kb_center(int q_i) {
    int q_r = 0;
    for (int q_j = 1; q_j < 6; ++q_j) if (q_i >= KBRS[q_j]) q_r = q_j;
    return vec2(KBX[q_i] + KBW[q_i] * 0.5, float(q_r) + 0.5);
}
// press envelope of a key pressed at q_t0: 1 while held, then fades
float kb_env(float q_dt) {
    if (q_dt < 0.0) return 0.0;
    float q_hold = holdTime;
    if (q_dt < q_hold) return smoothstep(0.0, 0.025, q_dt);
    return exp(-(q_dt - q_hold) / max(releaseTime, 0.01));
}
int kb_auto(float q_slot) {
    vec3 q_h = q_hash3(vec3(q_slot, seed, 21.0));
    if (q_h.x < spaceChance * 0.01) return KB_SPACE;
    return KB_LET[int(floor(q_h.y * float(KB_NLET))) % KB_NLET];
}
// press amount of key q_i, and ripple light from presses
vec2 kb_press(int q_i, float q_t) {
    float q_pr = 0.0, q_rp = 0.0;
    vec2 q_ci = kb_center(q_i);
    int q_ka = -1, q_kb = -1; float q_ta = 0.0, q_tb = 0.0;
    if (int(typingMode + 0.5) == 0) { q_ka = int(keyA + 0.5); q_ta = pressA; q_kb = int(keyB + 0.5); q_tb = pressB; }
    else {
        float q_sl = floor(q_t * typingRate);
        q_ka = kb_auto(q_sl); q_ta = q_sl / max(typingRate, 1e-3);
        q_kb = kb_auto(q_sl - 1.0); q_tb = (q_sl - 1.0) / max(typingRate, 1e-3);
    }
    for (int q_c = 0; q_c < 2; ++q_c) {
        int q_k = q_c == 0 ? q_ka : q_kb;
        float q_t0 = q_c == 0 ? q_ta : q_tb;
        if (q_k < 0 || q_k >= KB_N) continue;
        float q_e = kb_env(q_t - q_t0);
        if (q_k == q_i) q_pr = max(q_pr, q_e);
        if (ripple > 0.0) {
            float q_d = length(kb_center(q_k) - q_ci), q_dt = q_t - q_t0;
            float q_front = q_dt * rippleSpeed;
            q_rp = max(q_rp, exp(-pow((q_d - q_front) / 0.6, 2.0)) * exp(-q_dt * 2.5) * step(0.0, q_dt) * ripple * 0.01);
        }
    }
    return vec2(q_pr, q_rp);
}
vec3 kb_back(vec2 q_c, float q_t) {
    int q_m = int(backlight + 0.5);
    if (q_m == 2) return kb_hue(q_c.x / 15.0 * rainbowSpread * 0.01 - q_t * backlightSpeed * 0.2);
    if (q_m == 3) return backlightColor.rgb * (0.35 + 0.65 * (0.5 + 0.5 * sin(q_t * backlightSpeed * 3.14159)));
    return backlightColor.rgb;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    float q_t = aurea.time.x;
    vec2 q_s = px_px(uv) - px_pt(center);
    q_s = c6_rot(-rotation) * q_s;
    // perspective tilt about the horizontal axis
    float q_f = 2.2 * aurea.layer.x;
    float q_ct = cos(tilt), q_stl = sin(tilt);
    float q_den = q_f * q_ct - q_s.y * q_stl;
    if (q_den <= 1.0) return c6_comp(vec4(0.0), q_src, int(composite + 0.5));
    float q_Y = q_s.y * q_f / q_den;
    float q_X = q_s.x * (q_f + q_Y * q_stl) / q_f;
    float q_U = keyboardWidth * q_k / 15.0;                                   // px per key unit
    vec2 q_u = vec2(q_X, q_Y) / q_U + vec2(7.5, 2.5);                         // key units, origin top left
    float q_aa = (1.0 / max(aurea.layer.z, 1e-3)) / q_U * 1.2;
    vec4 q_acc = vec4(0.0);
    int q_st = int(keyStyle + 0.5);
    // case
    if (showCase > 0.5) {
        float q_pad = casePadding * 0.01;
        float q_sd = kb_rbox(q_u - vec2(7.5, 2.5), vec2(7.5 + q_pad, 2.5 + q_pad), caseRadius * 0.01 + q_pad * 0.5);
        float q_sh = kb_rbox(q_u - vec2(7.5, 2.5) - vec2(0.0, 0.25), vec2(7.5 + q_pad, 2.5 + q_pad), caseRadius * 0.01 + q_pad * 0.5);
        float q_sa = (1.0 - smoothstep(-0.05, 0.6, q_sh)) * shadow * 0.01;
        q_acc = vec4(0.0, 0.0, 0.0, 1.0) * q_sa;
        float q_ca = clamp(-q_sd / q_aa + 0.5, 0.0, 1.0);
        vec3 q_cc = caseColor.rgb * (1.0 + 0.12 * clamp(-(q_u.y - 2.5) / 3.0, -1.0, 1.0));
        q_acc = vec4(q_cc, 1.0) * q_ca + q_acc * (1.0 - q_ca);
    }
    int q_row = int(floor(q_u.y));
    if (q_row >= 0 && q_row < 5) {
        for (int q_i = 0; q_i < 16; ++q_i) {
            int q_id = KBRS[q_row] + q_i;
            if (q_id >= KBRS[q_row + 1]) break;
            float q_x0 = KBX[q_id], q_w = KBW[q_id];
            if (q_u.x < q_x0 - 0.1 || q_u.x > q_x0 + q_w + 0.1) continue;
            vec2 q_pr = kb_press(q_id, q_t);
            float q_press = q_pr.x;
            vec2 q_kc = vec2(q_x0 + q_w * 0.5, float(q_row) + 0.5);
            vec2 q_hs = vec2(q_w, 1.0) * 0.5 - keyGap * 0.005;
            float q_rad = min(keyRadius * 0.01, min(q_hs.x, q_hs.y));
            vec3 q_bl = kb_back(q_kc, q_t);
            float q_lit = (int(backlight + 0.5) == 0 ? 0.0 : backlightAmount * 0.01) + q_press * glow * 0.01 + q_pr.y;
            vec3 q_glowc = int(backlight + 0.5) == 0 ? glowColor.rgb : mix(glowColor.rgb, q_bl, 0.5);
            float q_dep = pressDepth * 0.01 * q_press;
            vec2 q_lp = q_u - q_kc;
            float q_sd = kb_rbox(q_lp, q_hs, q_rad);
            vec4 q_kcol = vec4(0.0);
            if (q_st == 1) {
                // keycap: side skirt and a smaller, raised top face that sinks when pressed
                float q_skirt = clamp(-q_sd / q_aa + 0.5, 0.0, 1.0);
                vec3 q_side = keyColor.rgb * 0.62;
                q_kcol = vec4(q_side, 1.0) * q_skirt;
                vec2 q_to = vec2(0.0, -0.09 + q_dep * 0.09);
                float q_ts = kb_rbox(q_lp - q_to, q_hs - 0.08, max(q_rad - 0.04, 0.02));
                float q_ta = clamp(-q_ts / q_aa + 0.5, 0.0, 1.0);
                vec2 q_dn = (q_lp - q_to) / max(q_hs - 0.08, vec2(0.05));
                float q_dish = 1.0 - 0.1 * dot(q_dn, q_dn) - 0.08 * q_dn.y;
                vec3 q_top = topColor.rgb * q_dish * (1.0 - 0.15 * q_press);
                q_kcol = vec4(q_top, 1.0) * q_ta + q_kcol * (1.0 - q_ta);
                q_kcol.rgb += q_glowc * q_lit * 0.35 * q_kcol.a;
                q_lp -= q_to;
            } else if (q_st == 2 || q_st == 3) {
                float q_lw = (q_st == 3 ? 0.035 : 0.025) * lineWeight * 0.01 * 4.0;
                float q_ring = clamp((q_lw - abs(q_sd)) / q_aa + 0.5, 0.0, 1.0);
                vec3 q_lc = q_st == 3 ? mix(q_bl, glowColor.rgb, q_press) : keyColor.rgb;
                float q_fill = clamp(-q_sd / q_aa + 0.5, 0.0, 1.0) * (q_st == 3 ? 0.85 : q_press * 0.5);
                q_kcol = vec4(q_st == 3 ? topColor.rgb * 0.3 + q_lc * q_press * 0.4 : q_glowc, 1.0) * q_fill;
                q_kcol = vec4(q_lc * (1.0 + q_lit), 1.0) * q_ring + q_kcol * (1.0 - q_ring);
                if (q_st == 3) { float q_hal = exp(-max(q_sd, 0.0) / 0.12) * (0.35 + q_lit) * step(0.0, q_sd); q_kcol.rgb += q_lc * q_hal; q_kcol.a = max(q_kcol.a, q_hal * 0.8); }
            } else if (q_st == 0) {
                float q_ka = clamp(-q_sd / q_aa + 0.5, 0.0, 1.0);
                q_kcol = vec4(mix(topColor.rgb, pressedColor.rgb, q_press) + q_glowc * q_lit * 0.3, 1.0) * q_ka;
            }
            if (q_st == 4) {
                float q_dot = exp(-dot(q_lp, q_lp) / 0.08) * (q_press + q_pr.y);
                q_kcol = vec4(q_glowc * q_dot, q_dot);
            }
            // underglow halo around lit keys
            if (q_lit > 0.0 && q_st != 4) {
                float q_hal = exp(-max(q_sd, 0.0) / 0.1) * step(0.0, q_sd) * q_lit * 0.6;
                q_acc.rgb += q_glowc * q_hal * (1.0 - q_kcol.a);
            }
            q_acc = q_kcol + q_acc * (1.0 - q_kcol.a);
            // label
            if (showLabels > 0.5) {
                int q_pk = KBL[int(kbLayout + 0.5) * KB_N + q_id];
                float q_gs = labelSize * 0.01 / 6.0;                           // key units per glyph unit
                float q_d = c6f_label(q_pk, q_lp / q_gs) * q_gs;
                float q_lw2 = labelWeight * 0.01 * 0.022;
                float q_la = clamp((q_lw2 - q_d) / q_aa + 0.5, 0.0, 1.0);
                vec3 q_lc = int(backlight + 0.5) != 0 || q_st == 3 ? mix(labelColor.rgb, q_bl, backlightAmount * 0.01) : labelColor.rgb;
                q_lc = mix(q_lc, glowColor.rgb, q_press * 0.6);
                q_acc = vec4(q_lc * (1.0 + q_lit * 0.6), 1.0) * q_la + q_acc * (1.0 - q_la);
            }
        }
    }
    q_acc *= opacity * 0.01;
    return c6_comp(q_acc, q_src, int(composite + 0.5));
}
"""


def keyboardfx():
    g = G()
    g.final(KB_FINAL.replace("@@KB@@", _kb_glsl()))
    n = len(KB_KEYS)
    params = [
        E("kbLayout", "Layout", ["QWERTY", "AZERTY", "DVORAK"], 0),
        PT("center", "Position"), F("keyboardWidth", "Keyboard Width", 1400, 50, 10000),
        A("rotation", "Rotation"), A("tilt", "Perspective Tilt", 0, -80, 80),
        E("keyStyle", "Key Style", ["Flat", "Keycap 3D", "Outline", "Neon", "Minimal (lights only)"], 1),
        F("keyGap", "Key Gap (%)", 10, 0, 60), F("keyRadius", "Key Roundness (%)", 12, 0, 50), F("lineWeight", "Line Weight (%)", 100, 10, 500),
        B("showCase", "Show Case", True), C("caseColor", "Case Color", "#2B2D33"), F("casePadding", "Case Padding (%)", 30, 0, 200),
        F("caseRadius", "Case Roundness (%)", 25, 0, 200), F("shadow", "Shadow (%)", 45, 0, 100),
        C("keyColor", "Key Color", "#3A3D45"), C("topColor", "Key Top Color", "#ECEDEF"), C("pressedColor", "Pressed Color", "#FFD54F"),
        B("showLabels", "Labels", True), C("labelColor", "Label Color", "#26282E"),
        F("labelSize", "Label Size (% of key)", 30, 5, 90), F("labelWeight", "Label Weight (%)", 100, 20, 400),
        E("typingMode", "Typing", ["Key Presses (baked by panel)", "Automatic Random Typing"], 1),
        vis(I("keyA", "Key A", -1, -1, n - 1), "typingMode", 0), vis(F("pressA", "Key A Time (s)", 0, -10, 10000), "typingMode", 0),
        vis(I("keyB", "Key B", -1, -1, n - 1), "typingMode", 0), vis(F("pressB", "Key B Time (s)", 0, -10, 10000), "typingMode", 0),
        vis(F("typingRate", "Keys Per Second", 7, 0.2, 40), "typingMode", 1), vis(F("spaceChance", "Space Chance (%)", 15, 0, 100), "typingMode", 1),
        F("seed", "Random Seed", 1, 0, 10000),
        F("holdTime", "Hold Time (s)", 0.08, 0, 5), F("releaseTime", "Release Fade (s)", 0.18, 0.01, 5),
        F("pressDepth", "Press Depth (%)", 100, 0, 200),
        C("glowColor", "Press Glow Color", "#FFB300"), F("glow", "Press Glow (%)", 80, 0, 300),
        F("ripple", "Ripple (%)", 0, 0, 200), F("rippleSpeed", "Ripple Speed (keys/s)", 14, 0.5, 100),
        E("backlight", "Backlight", ["Off", "Solid", "Rainbow Wave", "Breathing"], 0),
        C("backlightColor", "Backlight Color", "#00E5FF"), F("backlightAmount", "Backlight Amount (%)", 50, 0, 200),
        F("backlightSpeed", "Backlight Speed", 1, 0, 20), F("rainbowSpread", "Rainbow Spread (%)", 100, 0, 1000),
        F("opacity", "Opacity (%)", 100, 0, 100),
        E("composite", "Composite", COMP_OPTS, 1),
    ]
    presets = [
        {"name": "Classic Keycaps", "set": {}},
        {"name": "Flat Light", "set": {"keyStyle": 0, "caseColor": "#D7DAE0", "topColor": "#FFFFFF", "labelColor": "#333333"}},
        {"name": "Gaming RGB", "set": {"keyStyle": 1, "backlight": 2, "topColor": "#1E1F24", "keyColor": "#101114", "caseColor": "#0B0B0D",
                                       "labelColor": "#FFFFFF", "backlightAmount": 100, "ripple": 120}},
        {"name": "Neon", "set": {"keyStyle": 3, "backlight": 1, "backlightColor": "#FF2BD6", "glowColor": "#00F0FF", "showCase": False, "backlightAmount": 80}},
        {"name": "Outline", "set": {"keyStyle": 2, "showCase": False, "keyColor": "#FFFFFF", "labelColor": "#FFFFFF"}},
        {"name": "Tilted Desk", "set": {"tilt": 50, "keyboardWidth": 1700}},
        {"name": "Retro Beige", "set": {"topColor": "#E8DFC8", "keyColor": "#B8AE95", "caseColor": "#CFC4A8", "labelColor": "#5A4E3A", "pressedColor": "#FFE9A8"}},
        {"name": "Minimal Lights", "set": {"keyStyle": 4, "showCase": False, "showLabels": False, "ripple": 150, "glowColor": "#7CFFCB"}},
    ]
    return fx("keyboardfx", "keyboardFX", "keyboardFX", "Generate",
              f"Generated keyboard ({n} keys) in QWERTY, AZERTY or DVORAK with real proportions: flat, 3D keycap,"
              " outline, neon or lights only, key gap and roundness, case with shadow, colours, crisp stroke font"
              " labels; typing from key presses baked by the keyboardFX Typing panel (text to keys) or automatic"
              " random typing at a rate; hold and release, press depth, press glow and ripple; backlight solid,"
              " rainbow wave or breathing; position, width, rotation and perspective tilt. 8 presets.",
              params, g.passes, presets=presets)


EFFECTS.append(keyboardfx())

# ===================================================================================================== CuttanaNir 2
CN_COMMON = PX + EASE + r"""
const float CN_INF = 6.0e4;
vec2 cn_dir() { return vec2(cos(writeAngle), sin(writeAngle)); }
bool cn_in(vec4 q_s) { return q_s.w > 0.5; }
"""

CN_INIT = CN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float q_a = texture(aurea_source, uv).a;
    if (q_a < alphaThreshold * 0.01) return vec4(0.0);
    float q_key = dot(px_px(uv), cn_dir());
    return vec4(q_key, q_key, 0.0, 1.0);
}
"""


def cn_prop(prev, mode):
    """mode 'min': spread the component's minimum start key (y); 'geo': geodesic distance (x) from the start
    pixels; 'max': spread the component's maximum distance (z)."""
    upd = {
        "min": "q_best.y = min(q_best.y, q_st.y);",
        "geo": "float q_dq = q_st.x + q_acc; if (q_dq < q_best.x) q_best.x = q_dq;",
        "max": "q_best.z = max(q_best.z, q_st.z);",
    }[mode]
    return CN_COMMON + f"""
vec4 aurea_main(vec2 uv) {{
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize({prev}, 0);
    vec4 q_me = texelFetch({prev}, q_c, 0);
    if (!cn_in(q_me)) return q_me;
    vec4 q_best = q_me;
    float q_tp = 1.0 / aurea.layer.z;
    for (int q_j = 0; q_j < 16; ++q_j) {{
        float q_a = float(q_j) * 0.392699 + fract(float(q_c.x * 7 + q_c.y * 13) * 0.618) * 0.1;
        vec2 q_d = vec2(cos(q_a), sin(q_a));
        float q_acc = 0.0;
        for (int q_s = 1; q_s <= 16; ++q_s) {{
            ivec2 q_q = ivec2(floor(vec2(q_c) + 0.5 + q_d * float(q_s) * 1.4));
            if (q_q.x < 0 || q_q.y < 0 || q_q.x >= q_sz.x || q_q.y >= q_sz.y) break;
            vec4 q_st = texelFetch({prev}, q_q, 0);
            if (!cn_in(q_st)) break;
            q_acc = float(q_s) * 1.4 * q_tp;
            {upd}
        }}
    }}
    return q_best;
}}"""


CN_GEO0 = CN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texelFetch(cnL, ivec2(gl_FragCoord.xy), 0);
    if (!cn_in(q_s)) return vec4(0.0);
    float q_tp = 1.0 / aurea.layer.z;
    float q_d = q_s.x <= q_s.y + q_tp * 1.6 ? 0.0 : CN_INF;
    return vec4(q_d, q_s.y, 0.0, 1.0);
}
"""

CN_MAX0 = CN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texelFetch(cnG, ivec2(gl_FragCoord.xy), 0);
    if (!cn_in(q_s)) return vec4(0.0);
    return vec4(q_s.x, q_s.y, q_s.x < CN_INF * 0.5 ? q_s.x : 0.0, 1.0);
}
"""

CN_FINAL = CN_COMMON + r"""
// geodesic distance at full resolution from the coarse state: min over nearby valid texels of d + offset
vec4 cn_state(vec2 uv) {
    vec2 q_ts = vec2(textureSize(cnM, 0));
    vec2 q_t = aurea_layer_uv(uv) * q_ts - 0.5;
    ivec2 q_i = ivec2(floor(q_t));
    vec2 q_p = px_px(uv);
    float q_best = CN_INF; vec4 q_bs = vec4(0.0);
    for (int q_y = -2; q_y <= 2; ++q_y) for (int q_x = -2; q_x <= 2; ++q_x) {
        ivec2 q_q = clamp(q_i + ivec2(q_x, q_y), ivec2(0), ivec2(q_ts) - 1);
        vec4 q_s = texelFetch(cnM, q_q, 0);
        if (!cn_in(q_s) || q_s.x >= CN_INF * 0.5) continue;
        vec2 q_c = (vec2(q_q) + 0.5) / q_ts * aurea.layer.xy;
        float q_d = q_s.x + length(q_p - q_c);
        if (q_d < q_best) { q_best = q_d; q_bs = q_s; }
    }
    return vec4(q_best, q_bs.y, q_bs.z, q_best < CN_INF * 0.5 ? 1.0 : 0.0);
}
float cn_inner(vec2 uv, float q_w) {           // 1 inside the glyph deeper than q_w px from its edge
    if (q_w <= 0.0) return 1.0;
    float q_m = 1.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_a = float(q_i) * 0.5235988;
        q_m = min(q_m, texture(aurea_source, px_uv(px_px(uv) + vec2(cos(q_a), sin(q_a)) * q_w)).a);
    }
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    if (q_src.a <= 0.0) return vec4(0.0);
    vec4 q_s = cn_state(uv);
    if (q_s.w < 0.5) return int(writeMode + 0.5) == 3 ? vec4(0.0) : q_src * (int(direction + 0.5) == 1 ? 1.0 : 0.0);
    // part order from its start key across the layer
    vec2 q_d = cn_dir();
    vec2 q_L = aurea.layer.xy;
    float q_k0 = min(min(dot(vec2(0.0), q_d), dot(vec2(q_L.x, 0.0), q_d)), min(dot(vec2(0.0, q_L.y), q_d), dot(q_L, q_d)));
    float q_k1 = max(max(dot(vec2(0.0), q_d), dot(vec2(q_L.x, 0.0), q_d)), max(dot(vec2(0.0, q_L.y), q_d), dot(q_L, q_d)));
    float q_ord = clamp((q_s.y - q_k0) / max(q_k1 - q_k0, 1.0), 0.0, 1.0);
    int q_om = int(order + 0.5);
    if (q_om == 1) q_ord = 1.0 - q_ord;
    else if (q_om == 2) q_ord = q_hash3(vec3(floor(q_s.y / 4.0), seed, 5.0)).x;
    else if (q_om == 3) q_ord = 0.0;
    float q_st = stagger * 0.01, q_du = max(partDuration * 0.01, 0.01);
    float q_prog = progress * 0.01;
    if (autoTime > 0.5) q_prog = clamp((aurea.time.x - startTime) / max(totalTime, 0.01), 0.0, 1.0);
    float q_u = clamp((q_prog * (q_st + q_du) - q_ord * q_st) / q_du, 0.0, 1.0);
    q_u = px_ease(q_u, int(easing + 0.5));
    float q_len = max(q_s.z, 1.0);
    float q_soft = softness * px_k();
    float q_front = q_u * (q_len + q_soft * 2.0) - q_soft;
    float q_rev = clamp((q_front - q_s.x) / max(q_soft, 0.5) + 0.5, 0.0, 1.0);
    if (int(direction + 0.5) == 1) q_rev = 1.0 - clamp((q_front - (q_len - q_s.x)) / max(q_soft, 0.5) + 0.5, 0.0, 1.0);
    int q_wm = int(writeMode + 0.5);
    vec4 q_out;
    float q_edge = 1.0 - cn_inner(uv, strokeWidth * px_k());
    if (q_wm == 0) q_out = q_src * q_rev;                                             // fill write on
    else if (q_wm == 1) {                                                             // outline first, then fill
        float q_fill = px_ease(clamp((q_u - fillDelay * 0.01) / max(1.0 - fillDelay * 0.01, 0.01), 0.0, 1.0), 2);
        vec4 q_line = vec4(strokeColor.rgb, 1.0) * q_src.a * q_edge * q_rev;
        q_out = q_src * q_fill + q_line * (1.0 - q_fill);
    } else if (q_wm == 2) {                                                           // tracing band only
        float q_band = clamp(1.0 - abs(q_s.x - q_front) / max(bandLength * px_k(), 1.0), 0.0, 1.0) * step(0.001, q_u) * step(q_u, 0.999);
        q_out = q_src * q_band;
    } else q_out = q_src * q_rev;
    // pen tip
    if (penTip > 0.0 && q_u > 0.0 && q_u < 1.0) {
        float q_pt = exp(-pow((q_s.x - q_front) / max(penSize * px_k(), 0.5), 2.0)) * penTip * 0.01 * q_src.a;
        q_out.rgb = q_out.rgb + penColor.rgb * q_pt;
        q_out.a = max(q_out.a, q_pt);
    }
    return q_out;
}
"""


def cuttananir():
    g = G()
    g.add(CN_INIT, "cnD", 0.25)
    prev = "cnD"
    for k in range(6):
        name = "cnL" if k == 5 else f"cnL{k + 1}"
        g.add(cn_prop(prev, "min"), name, 0.25, [prev])
        prev = name
    g.add(CN_GEO0, "cnG0", 0.25, ["cnL"])
    prev = "cnG0"
    for k in range(12):
        name = "cnG" if k == 11 else f"cnG{k + 1}"
        g.add(cn_prop(prev, "geo"), name, 0.25, [prev])
        prev = name
    g.add(CN_MAX0, "cnM0", 0.25, ["cnG"])
    prev = "cnM0"
    for k in range(6):
        name = "cnM" if k == 5 else f"cnM{k + 1}"
        g.add(cn_prop(prev, "max"), name, 0.25, [prev])
        prev = name
    g.final(CN_FINAL, ["cnM"])
    params = [
        F("progress", "Write On (%)", 60, 0, 100),
        B("autoTime", "Time By Layer"), vis(F("startTime", "Start (s)", 0, -10, 600), "autoTime", True),
        vis(F("totalTime", "Duration (s)", 2, 0.01, 600), "autoTime", True),
        E("writeMode", "Mode", ["Fill Write On", "Outline Then Fill", "Tracing Band", "Write On (alpha only)"], 0),
        A("writeAngle", "Start Side (direction)", 0), E("direction", "Direction", ["Write On", "Erase"], 0),
        E("order", "Part Order", ["Along Direction", "Reverse", "Random", "All Together"], 0),
        F("stagger", "Stagger (%)", 120, 0, 1000), F("partDuration", "Part Duration (%)", 100, 1, 1000),
        E("easing", "Easing", EASES, 2),
        F("softness", "Pen Softness", 6, 0, 200),
        vis(F("strokeWidth", "Outline Width", 5, 0.5, 100), "writeMode", 1), vis(C("strokeColor", "Outline Color", "#FFFFFF"), "writeMode", 1),
        vis(F("fillDelay", "Fill Starts At (%)", 70, 0, 99), "writeMode", 1),
        vis(F("bandLength", "Band Length", 120, 2, 4000), "writeMode", 2),
        F("penTip", "Pen Tip Glow (%)", 0, 0, 300), F("penSize", "Pen Tip Size", 10, 1, 400), C("penColor", "Pen Tip Color", "#FFFFFF"),
        F("alphaThreshold", "Alpha Threshold (%)", 50, 1, 99),
        F("seed", "Random Seed", 1, 0, 10000),
    ]
    presets = [
        {"name": "Handwriting", "set": {"writeMode": 0, "stagger": 140, "partDuration": 100, "softness": 4}},
        {"name": "Outline Then Fill", "set": {"writeMode": 1, "strokeWidth": 4, "fillDelay": 75}},
        {"name": "Tracing Light", "set": {"writeMode": 2, "bandLength": 160, "penTip": 150, "penColor": "#80E8FF"}},
        {"name": "Sparkler", "set": {"penTip": 220, "penSize": 14, "penColor": "#FFD27A", "softness": 2}},
        {"name": "All At Once", "set": {"order": 3, "partDuration": 100}},
        {"name": "Random Parts", "set": {"order": 2, "stagger": 200}},
        {"name": "Erase", "set": {"direction": 1}},
        {"name": "Top Down", "set": {"writeAngle": 90}},
    ]
    return fx("cuttananir-2", "CuttanaNir 2", "CuttanaNir 2", "Text",
              "Write on of text, logos and shapes along their own strokes: each separate part (glyph, letter part,"
              " shape) is traced from its start point outward by geodesic distance inside the shape, so curves and"
              " branches draw like a pen; start side by angle, part order along the direction, reversed, random"
              " or together, stagger and duration, easing, pen softness; modes fill, outline then fill, tracing"
              " band; erase; pen tip glow; time by layer. 8 presets.", params, g.passes, presets=presets)


EFFECTS.append(cuttananir())
