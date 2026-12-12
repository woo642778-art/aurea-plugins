"""CC Time (v2): motion-compensated time effects on top of AUREA's frame history.

AUREA gives a plugin one previous frame (`uses: ["history"]`, the previous result). Force Motion Blur and Wide
Time estimate real motion from it: a coarse-to-fine Lucas-Kanade optical flow (pyramid 1/2, 1/4, 1/8, iterative
warping, gaussian windows, Tikhonov regularisation), a smoothed flow field, an 8 px tile-max velocity and a
reach-aware dilation, then a two-layer reconstruction (pixels moving with the dominant local velocity smear
over the background, the rest follow their own motion). Force Motion Blur integrates over the shutter angle
(32 jittered samples); Wide Time adds discrete echoes of the frames before and after, as the original does.
Time Blend and Time Blend FX are feedback accumulators with transfer modes and a clear point.
"""
from lib import F, I, E
from cc_common import G, fx

HIST_NOTE = ("Uses AUREA frame history (uses: history), which holds the previous result. Motion is estimated "
             "between that frame and the current one, with the effect's own temporal kernel applied to the "
             "current frame so the comparison is like for like; frames after the current one are extrapolated "
             "along that motion.")

FLOW_LK = r"""
// One Lucas-Kanade refinement at this level. T: r = current luma, g = previous luma (same scale as this pass).
// q_v: flow in layer px with prev(x + v) ~ K(cur)(x), where tf_cur applies to the current frame the same temporal
// kernel the effect applied to the previous result (matched filtering keeps the feedback loop unbiased).
// Returns (v, confidence).
vec3 tf_lk(sampler2D q_T, vec2 uv, vec2 q_v, int q_rad) {
    vec2 q_ts = q_texel(q_T);
    float q_k = aurea.layer.z;
    float q_a = 0.0; float q_b = 0.0; float q_c = 0.0; float q_d = 0.0; float q_e = 0.0; float q_ws = 0.0;
    vec2 q_vo = aurea_px_to_uv(q_v);
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        if (abs(q_i) > q_rad || abs(q_j) > q_rad) continue;
        vec2 q_o = vec2(float(q_i), float(q_j)) * q_ts;
        float q_w = exp(-0.5 * float(q_i * q_i + q_j * q_j) / (0.36 * float(q_rad * q_rad) + 0.5));
        vec2 q_p = uv + q_o; vec2 q_pw = q_p + q_vo;
        float q_cu = tf_cur(q_T, q_p, q_v); float q_pr = texture(q_T, q_pw).g;
        vec2 q_g = 0.5 * q_k * vec2(texture(q_T, q_pw + vec2(q_ts.x, 0.0)).g - texture(q_T, q_pw - vec2(q_ts.x, 0.0)).g,
                                    texture(q_T, q_pw + vec2(0.0, q_ts.y)).g - texture(q_T, q_pw - vec2(0.0, q_ts.y)).g);
        float q_it = q_pr - q_cu;
        q_a += q_w * q_g.x * q_g.x; q_b += q_w * q_g.x * q_g.y; q_c += q_w * q_g.y * q_g.y;
        q_d += q_w * q_g.x * q_it; q_e += q_w * q_g.y * q_it; q_ws += q_w;
    }
    float q_tr = q_a + q_c; float q_dt0 = q_a * q_c - q_b * q_b;
    float q_lmin = 0.5 * (q_tr - sqrt(max(q_tr * q_tr - 4.0 * q_dt0, 0.0))) / max(q_ws, 1e-6);
    float q_conf = q_lmin / (q_lmin + 2e-6 * q_k * q_k);
    float q_res = (q_d * q_d + q_e * q_e) / max(q_tr * q_ws, 1e-12);
    q_conf *= 1.0 / (1.0 + q_res * q_k * q_k * 4.0);
    q_a += 2e-7 * q_ws; q_c += 2e-7 * q_ws;
    float q_det = q_a * q_c - q_b * q_b;
    if (q_det <= 1e-14) return vec3(q_v, 0.0);
    vec2 q_dv = -vec2(q_c * q_d - q_b * q_e, q_a * q_e - q_b * q_d) / q_det;
    float q_mx = 2.0 / q_k;
    if (length(q_dv) > q_mx) q_dv *= q_mx / length(q_dv);
    return vec3(q_v + q_dv, q_conf);
}
"""


def flow_graph(reach, cur_fn):
    """Returns (graph, smoothed flow target at 0.5, dilated neighbour-max target at 0.125).
    Flow is stored in layer px: prev(x + v) ~ cur(x), so the content moves by -v px per frame.
    reach: GLSL factor, how many frames of motion a tile spreads over (for the dilation).
    cur_fn: GLSL defining float tf_cur(sampler2D q_T, vec2 q_p, vec2 q_v), the matched kernel."""
    lk = cur_fn + FLOW_LK
    g = G()
    g.add("""
float tf_l(vec4 q_c) { vec4 q_s = aurea_unpremultiply(q_c); return cc_lum(cc_enc(clamp(q_s.rgb, 0.0, 4.0))) * q_s.a; }
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea_px_to_uv(vec2(0.5));
    float q_c = 0.0; float q_p = 0.0;
    for (int q_j = 0; q_j < 2; ++q_j) for (int q_i = 0; q_i < 2; ++q_i) {
        vec2 q_o = (vec2(float(q_i), float(q_j)) - 0.5) * q_t * 2.0;
        q_c += tf_l(texture(aurea_source, uv + q_o)); q_p += tf_l(texture(aurea_history, uv + q_o));
    }
    return vec4(q_c * 0.25, q_p * 0.25, 0.0, 1.0);
}""", "tl2", 0.5)
    g.add("vec4 aurea_main(vec2 uv) { return q_down(tl2, uv); }", "tl4", 0.25, ["tl2"])
    g.add("vec4 aurea_main(vec2 uv) { return q_down(tl4, uv); }", "tl8", 0.125, ["tl4"])
    g.add("""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(tl8); vec4 q_acc = vec4(0.0);
    for (int q_j = -1; q_j <= 1; ++q_j) for (int q_i = -1; q_i <= 1; ++q_i)
        q_acc += texture(tl8, uv + vec2(q_i, q_j) * q_t) * (float(2 - abs(q_i)) * float(2 - abs(q_j)));
    return q_acc / 16.0;
}""", "tl8b", 0.125, ["tl8"])
    # a wider copy for the global search: hides the shutter blur already present in the fed-back frame
    g.add("""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(tl8b); vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        float q_w = exp(-0.5 * float(q_i * q_i + q_j * q_j) / 2.25);
        q_acc += texture(tl8b, uv + vec2(q_i, q_j) * q_t) * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}""", "tl8c", 0.125, ["tl8b"])
    # coarse level: exhaustive block matching (+-6 texels = +-48 layer px) with sub-texel parabola refinement
    g.add(cur_fn + """
float tf_ssd(vec2 uv, vec2 q_d, vec2 q_v) {
    vec2 q_t = q_texel(tl8c); float q_s = 0.0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        vec2 q_p = uv + vec2(q_i, q_j) * q_t * 2.0;
        float q_e = texture(tl8c, q_p + q_d * q_t).g - texture(tl8c, q_p).r;
        q_s += q_e * q_e * exp(-0.06 * float(q_i * q_i + q_j * q_j));
    }
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    float q_best = 1e9; vec2 q_bd = vec2(0.0); float q_mean = 0.0;
    float q_zero = tf_ssd(uv, vec2(0.0), vec2(0.0));
    for (int q_j = -6; q_j <= 6; ++q_j) for (int q_i = -6; q_i <= 6; ++q_i) {
        vec2 q_d = vec2(float(q_i), float(q_j));
        float q_e = tf_ssd(uv, q_d, vec2(0.0)) * (1.0 + 0.002 * dot(q_d, q_d));
        q_mean += q_e;
        if (q_e < q_best) { q_best = q_e; q_bd = q_d; }
    }
    q_mean /= 169.0;
    float q_ex = tf_ssd(uv, q_bd + vec2(1.0, 0.0), vec2(0.0)); float q_wx = tf_ssd(uv, q_bd - vec2(1.0, 0.0), vec2(0.0));
    float q_ey = tf_ssd(uv, q_bd + vec2(0.0, 1.0), vec2(0.0)); float q_wy = tf_ssd(uv, q_bd - vec2(0.0, 1.0), vec2(0.0));
    vec2 q_sub = vec2((q_wx - q_ex) / max(2.0 * (q_ex + q_wx - 2.0 * q_best), 1e-9),
                      (q_wy - q_ey) / max(2.0 * (q_ey + q_wy - 2.0 * q_best), 1e-9));
    q_sub = clamp(q_sub, -0.5, 0.5);
    float q_curv = min(q_ex + q_wx, q_ey + q_wy) - 2.0 * q_best;
    float q_conf = clamp((q_mean - q_best) / (q_mean + 1e-6), 0.0, 1.0) * clamp(q_curv / (q_curv + 4e-5), 0.0, 1.0);
    float q_ra = q_best / max(q_zero + q_mean, 1e-6);
    q_conf *= clamp(1.0 - 6.0 * q_ra, 0.0, 1.0);
    if (q_zero <= q_best * 1.02 + 1e-7) { q_bd = vec2(0.0); q_sub = vec2(0.0); }
    return vec4((q_bd + q_sub) / aurea.layer.z, q_conf, 1.0);
}""", "tf8m", 0.125, ["tl8c"])
    # confidence-weighted fill (push-pull style): low-confidence areas take the motion of confident neighbours
    for tag, axis, inp in (("tf8h", "vec2(1.0, 0.0)", "tf8m"), ("tf8v", "vec2(0.0, 1.0)", "tf8h")):
        rd = "vec3(q_s.xy * q_s.z, q_s.z)" if inp == "tf8m" else "q_s.xyz"
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel({inp}) * {axis}; vec3 q_acc = vec3(0.0); float q_ws = 0.0;
    for (int q_i = -12; q_i <= 12; ++q_i) {{
        vec4 q_s = texture({inp}, uv + q_t * float(q_i));
        float q_w = exp(-float(q_i * q_i) / 32.0);
        q_acc += {rd} * q_w; q_ws += q_w;
    }}
    return vec4(q_acc / q_ws, 1.0);
}}""", tag, 0.125, [inp])
    g.add(cur_fn + """
float tf_ssd2(vec2 uv, vec2 q_d) {
    vec2 q_t = q_texel(tl8b); float q_s = 0.0;
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {
        vec2 q_p = uv + vec2(q_i, q_j) * q_t;
        float q_e = texture(tl8b, q_p + q_d * q_t).g - tf_cur(tl8b, q_p, q_d / aurea.layer.z);
        q_s += q_e * q_e * exp(-0.18 * float(q_i * q_i + q_j * q_j));
    }
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    vec3 q_f = texture(tf8v, uv).xyz;
    vec2 q_c = q_f.xy / max(q_f.z, 1e-5) * aurea.layer.z;
    vec2 q_c0 = floor(q_c + 0.5);
    float q_best = 1e9; vec2 q_bd = q_c0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        vec2 q_d = q_c0 + vec2(float(q_i), float(q_j));
        float q_e = tf_ssd2(uv, q_d) * (1.0 + 0.02 * dot(q_d - q_c, q_d - q_c));
        if (q_e < q_best) { q_best = q_e; q_bd = q_d; }
    }
    float q_ex = tf_ssd2(uv, q_bd + vec2(1.0, 0.0)); float q_wx = tf_ssd2(uv, q_bd - vec2(1.0, 0.0));
    float q_ey = tf_ssd2(uv, q_bd + vec2(0.0, 1.0)); float q_wy = tf_ssd2(uv, q_bd - vec2(0.0, 1.0));
    vec2 q_sub = clamp(vec2((q_wx - q_ex) / max(2.0 * (q_ex + q_wx - 2.0 * q_best), 1e-9),
                            (q_wy - q_ey) / max(2.0 * (q_ey + q_wy - 2.0 * q_best), 1e-9)), -0.5, 0.5);
    float q_curv = min(q_ex + q_wx, q_ey + q_wy) - 2.0 * q_best;
    float q_m0 = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) q_m0 += tf_ssd2(uv, q_bd + vec2(q_k == 0 ? 2.0 : (q_k == 1 ? -2.0 : 0.0), q_k == 2 ? 2.0 : (q_k == 3 ? -2.0 : 0.0)));
    float q_conf = clamp(q_curv / (q_curv + 4e-5), 0.0, 1.0) * clamp(1.0 - 5.0 * q_best / max(q_m0 * 0.25, 1e-6), 0.0, 1.0);
    vec2 q_v = mix(q_c, q_bd + q_sub, q_conf);
    return vec4(q_v / aurea.layer.z, max(q_conf, texture(tf8m, uv).z * 0.5), 1.0);
}""", "tf8", 0.125, ["tf8m", "tf8v", "tl8b"])
    g.add(lk + """
vec4 aurea_main(vec2 uv) {
    vec3 q_c = q_up(tf8, uv).xyz;
    vec3 q_v = q_c;
    for (int q_it = 0; q_it < 3; ++q_it) q_v = tf_lk(tl4, uv, q_v.xy, 2);
    if (length(q_v.xy - q_c.xy) > 6.0) q_v = q_c;
    return vec4(mix(q_c.xy, q_v.xy, clamp(q_v.z * 1.5, 0.0, 1.0)), max(q_v.z, q_c.z * 0.5), 1.0);
}""", "tf4", 0.25, ["tf8", "tl4"])
    g.add(lk + """
vec4 aurea_main(vec2 uv) {
    vec3 q_c = q_up(tf4, uv).xyz;
    vec3 q_v = q_c;
    for (int q_it = 0; q_it < 2; ++q_it) q_v = tf_lk(tl2, uv, q_v.xy, 2);
    if (length(q_v.xy - q_c.xy) > 3.0) q_v = q_c;
    // keep the coarse estimate where the fine level has no texture to lock onto
    return vec4(mix(q_c.xy, q_v.xy, clamp(q_v.z * 1.5, 0.0, 1.0)), max(q_v.z, q_c.z * 0.5), 1.0);
}""", "tf2", 0.5, ["tf4", "tl2"])
    for tag, inp in (("tfa", "tf2"), ("tfs", "tfa")):
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel({inp}) * 1.5; vec3 q_acc = vec3(0.0); float q_ws = 0.0;
    vec3 q_c = texture({inp}, uv).xyz;
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {{
        vec3 q_v = texture({inp}, uv + vec2(q_i, q_j) * q_t).xyz;
        float q_w = exp(-0.3 * float(q_i * q_i + q_j * q_j)) * (q_v.z + 0.02) / (1.0 + 0.3 * length(q_v.xy - q_c.xy));
        q_acc += q_v * q_w; q_ws += q_w;
    }}
    return vec4(q_acc / q_ws, 1.0);
}}""", tag, 0.5, [inp])
    g.add("""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(tfs); vec2 q_best = vec2(0.0);
    for (int q_j = 0; q_j < 4; ++q_j) for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_v = texture(tfs, uv + (vec2(q_i, q_j) - 1.5) * q_t).xy;
        if (dot(q_v, q_v) > dot(q_best, q_best)) q_best = q_v;
    }
    return vec4(q_best, 0.0, 1.0);
}""", "ttm", 0.125, ["tfs"])
    for tag, axis, inp in (("tdh", "vec2(1.0, 0.0)", "ttm"), ("tdv", "vec2(0.0, 1.0)", "tdh")):
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel({inp}) * {axis}; vec2 q_best = texture({inp}, uv).xy;
    float q_tile = 1.0 / aurea.layer.z;
    for (int q_i = 1; q_i <= 12; ++q_i) {{
        for (int q_s = -1; q_s <= 1; q_s += 2) {{
            vec2 q_v = texture({inp}, uv + q_t * float(q_i * q_s)).xy;
            if (length(q_v) * ({reach}) >= (float(q_i) - 1.0) * q_tile && dot(q_v, q_v) > dot(q_best, q_best)) q_best = q_v;
        }}
    }}
    return vec4(q_best, 0.0, 1.0);
}}""", tag, 0.125, [inp])
    return g, "tfs", "tdv"


FMB_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = texture(aurea_source, uv);
    float q_s = clamp(shutterAngle / 360.0, 0.0, 2.0);
    vec2 q_vn = -q_up(tdv, uv).xy * q_s;
    vec2 q_vx = -texture(tfs, uv).xy * q_s;
    if (length(q_vn) < 0.5 || q_s <= 0.0) return q_cur;
    float q_tol = 0.35 * length(q_vn) + 0.75;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        float q_t = (float(q_i) + q_j) / 32.0 - 0.5;
        vec2 q_y = uv + aurea_px_to_uv(q_vn * q_t);
        vec2 q_vy = -texture(tfs, q_y).xy * q_s;
        q_acc += length(q_vy - q_vn) < q_tol ? texture(aurea_source, q_y) : texture(aurea_source, uv + aurea_px_to_uv(q_vx * q_t));
    }
    return q_acc / 32.0;
}
"""

WIDE_FINAL = r"""
// Backward echoes come from the fed-back previous result (exact past frames, weights w^k, mean lag B / 2);
// forward echoes are the current frame moved along the measured motion (two-layer, like Force Motion Blur).
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = texture(aurea_source, uv);
    float q_bs = clamp(backwardSteps, 0.0, 32.0);
    int q_f = int(clamp(forwardSteps, 0.0, 32.0) + 0.5);
    float q_w = q_bs / (q_bs + 2.0);
    vec4 q_e = q_cur; float q_n = 1.0;
    vec2 q_vn = -q_up(tdv, uv).xy;
    vec3 q_fx = texture(tfs, uv).xyz;
    // forward echoes only where the measured motion is reliable; elsewhere the frame holds still
    float q_rel = smoothstep(0.15, 0.5, q_fx.z) * (1.0 - smoothstep(0.5, 2.0, length(-q_fx.xy - q_vn) / (length(q_vn) * 0.25 + 1.0)));
    if (q_f > 0 && length(q_vn) >= 0.25 && q_rel > 0.0) {
        vec2 q_vx = -q_fx.xy;
        float q_tol = 0.35 * length(q_vn) + 0.75;
        for (int q_k = 1; q_k <= 32; ++q_k) {
            if (q_k > q_f) break;
            vec2 q_y = uv - aurea_px_to_uv(q_vn * float(q_k));
            vec2 q_vy = -texture(tfs, q_y).xy;
            vec4 q_s = length(q_vy - q_vn) < q_tol ? texture(aurea_source, q_y) : texture(aurea_source, uv - aurea_px_to_uv(q_vx * float(q_k)));
            q_e += mix(q_cur, q_s, q_rel);
            q_n += 1.0;
        }
    }
    q_e /= q_n;
    return mix(q_e, texture(aurea_history, uv), q_w);
}
"""

FMB_CUR = r"""
float tf_cur(sampler2D q_T, vec2 q_p, vec2 q_v) {
    vec2 q_m = -q_v * clamp(shutterAngle / 360.0, 0.0, 2.0);
    float q_a = 0.0;
    for (int q_k = 0; q_k < 5; ++q_k) q_a += texture(q_T, q_p + aurea_px_to_uv(q_m * (float(q_k) / 4.0 - 0.5))).r;
    return q_a * 0.2;
}
"""

WT_CUR = r"""
float tf_cur(sampler2D q_T, vec2 q_p, vec2 q_v) {
    float q_bs = clamp(backwardSteps, 0.0, 32.0); float q_w = q_bs / (q_bs + 2.0);
    vec2 q_m = -q_v; vec2 q_fo = -q_m * clamp(forwardSteps, 0.0, 32.0) * 0.5;
    float q_a = 0.0; float q_ws = 0.0; float q_wk = 1.0;
    for (int q_k = 0; q_k < 5; ++q_k) {
        q_a += texture(q_T, q_p + aurea_px_to_uv(q_m * float(q_k) + q_fo)).r * q_wk; q_ws += q_wk; q_wk *= q_w;
    }
    return q_a / q_ws;
}
"""

TIME_BLEND = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = texture(aurea_source, uv);
    float q_dt = 1.0 / max(aurea.time.z, 1.0);
    if (aurea.time.x <= CLEARCOND + 0.5 * q_dt) return q_cur;
    float q_acc = clamp(accumulation * 0.01, 0.0, 1.0);
    vec4 q_h = texture(aurea_history, uv);
    vec4 q_hd = q_h * q_acc;
    int q_m = cc_i(transferMode);
    vec4 q_r;
    if (q_m == 0) q_r = mix(q_cur, q_h, q_acc);
    else if (q_m == 1) q_r = vec4(q_cur.rgb + q_hd.rgb, clamp(q_cur.a + q_hd.a, 0.0, 1.0));
    else if (q_m == 2) q_r = cc_compS(q_hd, q_cur, 3);
    else if (q_m == 3) q_r = cc_compS(q_hd, q_cur, 8);
    else if (q_m == 4) q_r = q_hd.a > 0.0 ? cc_compS(q_hd, q_cur, 7) : q_cur;
    else if (q_m == 5) q_r = cc_compS(q_hd, q_cur, 9);
    else q_r = q_cur + q_hd * (1.0 - q_cur.a);
    return q_r;
}
"""


def force_mb():
    g, fs, nm = flow_graph("clamp(shutterAngle / 360.0, 0.0, 2.0) * 0.5", FMB_CUR)
    return fx("force-motion-blur", "CC Force Motion Blur", "Time",
              "Real motion blur from the movement between the previous and the current frame: coarse-to-fine "
              "Lucas-Kanade optical flow (3 levels, iterative warping), smoothed flow, tile-max velocity with a "
              "reach-aware dilation, and a two-layer reconstruction over the shutter angle with 32 jittered "
              "samples, so moving objects smear over a still background and the background stays sharp.",
              [F("shutterAngle", "Shutter Angle", 180, 0, 720)], g.final(FMB_FINAL, [fs, nm]),
              uses=["history"], notes=HIST_NOTE)


def wide_time():
    g, fs, nm = flow_graph("max(forwardSteps, 0.0)", WT_CUR)
    return fx("wide-time", "CC Wide Time", "Time",
              "Blends echoes of the frames before and after the current one. Past frames come from the fed-back "
              "previous result (exact frames, discrete ghost copies on fast motion, weights fading with age); "
              "following frames are the current frame moved along the optical flow (3-level Lucas-Kanade, matched "
              "to the echo kernel so the feedback loop stays stable).",
              [I("forwardSteps", "Forward Steps", 3, 0, 32), I("backwardSteps", "Backward Steps", 3, 0, 32)],
              g.final(WIDE_FINAL, [fs, nm]), uses=["history"], notes=HIST_NOTE)


def time_blend(fxv):
    g = G()
    body = TIME_BLEND.replace("CLEARCOND", "clearAt" if fxv else "-1.0")
    params = [E("transferMode", "Transfer Mode", ["Blend", "Add", "Screen", "Lighten", "Darken", "Difference",
                                                  "Composite"], 0),
              F("accumulation", "Accumulation", 90, 0, 100)]
    if fxv:
        params.append(F("clearAt", "Clear At (sec)", 0, 0, 3600))
    desc = ("Time Blend with a clear point: accumulation restarts at the chosen time." if fxv else
            "Accumulates frames over time with a transfer mode (trails, light painting). The previous result is fed "
            "back each frame, so trails build up and decay exponentially by Accumulation.")
    return fx("time-blend-fx" if fxv else "time-blend", "CC Time Blend FX" if fxv else "CC Time Blend", "Time",
              desc + " Blend modes act on sRGB values like AE.", params, g.final(body), uses=["history"],
              notes="Uses AUREA frame history (uses: history): the previous result is fed back every frame.")


EFFECTS = [force_mb(), wide_time(), time_blend(False), time_blend(True)]
