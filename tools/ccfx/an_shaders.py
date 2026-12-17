"""Animation tool effects: Limber (IK limbs drawn as a generator), AutoSway (secondary sway bend of any layer) and
Soft Body 2 (pressure soft body with colliders, simulated on the GPU, warping the layer).

Limber: a two-bone limb solved every frame from a root point and a controller point (law of cosines IK with soft
IK against the straight-leg pop, optional auto stretch, foreshortening of either half, IK/FK blend by angle), drawn
as a tapered path whose corner is rounded from a jointed elbow to a rubber-hose curve, with cel shading, outline,
sleeve band, hand / mitten / foot and guides. It renders on whatever layer carries it (usually a solid), so there
is no rig to build and everything can be keyframed or driven by expressions.

AutoSway: the layer is treated as a stem rooted on one side; the bend angle grows along the stem (curve exponent,
stiff base), travels from root to tip with a lag (drag), and is driven by a sine with an overtone, wind gusts
(noise) and a decay. The centreline is integrated (length preserving) and the output is inverted per pixel by
Newton style iteration, so large bends stay clean.

Soft Body 2: a ring of 32 masses with edge springs, gas pressure (area preservation) and shape matching (optimal
2D rotation), gravity, air drag, follow / pinned drive, auto wobble, and collisions with floor, walls, ceiling and
three keyframable circle or box colliders (restitution and friction), integrated on the GPU (format 3.2 compute,
4 sub-steps a frame). The draw pass maps the layer from the rest shape to the deformed ring (Catmull-Rom smoothed,
star-shaped mapping), so text, shapes or footage bend with it. The Quick engine needs no simulation: analytic
squash, stretch and wobble modes after an impact time.
"""
from lib import F, I, A, PT, C, B, E
from px_common import fx, G, PX
from lib import vis


# =================================================================================== Limber
LB = PX + r"""
const float LB_PI = 3.14159265;
float lb_wrap(float q_a) { return q_a - 6.2831853 * floor((q_a + LB_PI) / 6.2831853); }
float lb_ang(vec2 q_v) { return atan(-q_v.x, q_v.y); }            // 0 = straight down, positive = clockwise on screen
vec2 lb_dir(float q_a) { return vec2(-sin(q_a), cos(q_a)); }
float lb_side() { return bendDir < 0.5 ? 1.0 : -1.0; }
// solved chain (layer px)
vec2 lb_R, lb_E, lb_W, lb_T;
float lb_L1, lb_L2;
void lb_solve() {
    lb_R = px_pt(rootPt);
    lb_T = px_pt(ctrlPt);
    float q_l1 = max(upperLen, 1.0) * foreUpper * 0.01;
    float q_l2 = max(lowerLen, 1.0) * foreLower * 0.01;
    vec2 q_v = lb_T - lb_R;
    float q_d = length(q_v);
    vec2 q_dir = q_d > 1e-4 ? q_v / q_d : vec2(0.0, 1.0);
    float q_L = q_l1 + q_l2;
    if (autoStretch > 0.5 && q_d > q_L) {
        float q_s = min(q_d / q_L, max(maxStretch, 100.0) * 0.01);
        q_l1 *= q_s; q_l2 *= q_s; q_L *= q_s;
    }
    // soft IK: the effector eases into full extension instead of snapping straight (no pop)
    float q_soft = softIK * 0.01 * q_L * 0.25;
    float q_da = q_L - q_soft;
    float q_dd = q_d;
    if (q_soft > 1e-3 && q_d > q_da) q_dd = q_da + q_soft * (1.0 - exp(-(q_d - q_da) / q_soft));
    q_dd = clamp(q_dd, abs(q_l1 - q_l2) + 1e-3, q_L - 1e-4);
    float q_c = clamp((q_l1 * q_l1 + q_dd * q_dd - q_l2 * q_l2) / (2.0 * q_l1 * q_dd), -1.0, 1.0);
    float q_a = acos(q_c) * lb_side();
    float q_base = lb_ang(q_dir);
    float q_ik1 = q_base + q_a;
    vec2 q_e = lb_R + lb_dir(q_ik1) * q_l1;
    vec2 q_w = lb_R + q_dir * q_dd;
    float q_ik2 = lb_wrap(lb_ang(q_w - q_e) - q_ik1);
    // blend with FK by angle
    float q_b = fkBlend * 0.01;
    float q_a1 = q_ik1 + lb_wrap(fkUpper - q_ik1) * q_b;
    float q_a2 = q_ik2 + lb_wrap(fkLower - q_ik2) * q_b;
    lb_E = lb_R + lb_dir(q_a1) * q_l1;
    lb_W = lb_E + lb_dir(q_a1 + q_a2) * q_l2;
    lb_L1 = q_l1; lb_L2 = q_l2;
}
// distance to the limb path: returns (signed distance, arc position 0..1, lateral sign, part 0 upper / 1 lower)
float lb_rad(float q_s, float q_sE) {
    float q_r0 = upperWidth * 0.5, q_rJ = mix(upperWidth, lowerWidth, 0.5) * 0.5, q_r1 = lowerWidth * 0.5;
    float q_rEnd = q_r1 * (1.0 - taper * 0.01);
    if (q_s < q_sE) return mix(q_r0, q_rJ, smoothstep(0.0, 1.0, q_s / max(q_sE, 1e-4)));
    return mix(q_r1, q_rEnd, (q_s - q_sE) / max(1.0 - q_sE, 1e-4)) * mix(1.0, q_rJ / max(q_r1, 1e-3), exp(-12.0 * (q_s - q_sE)));
}
vec4 lb_limb(vec2 q_p) {
    vec2 q_u1 = normalize(lb_E - lb_R + vec2(1e-5, 0.0));
    vec2 q_u2 = normalize(lb_W - lb_E + vec2(1e-5, 0.0));
    float q_f = curvature * 0.01 * min(lb_L1, lb_L2) * 0.98;
    vec2 q_pa = lb_E - q_u1 * q_f, q_pc = lb_E + q_u2 * q_f;
    // total length (straight parts + corner curve, measured by the same polyline)
    vec2 q_pts[15];
    q_pts[0] = lb_R;
    for (int q_i = 0; q_i <= 12; ++q_i) {
        float q_t = float(q_i) / 12.0;
        q_pts[q_i + 1] = mix(mix(q_pa, lb_E, q_t), mix(lb_E, q_pc, q_t), q_t);
    }
    q_pts[14] = lb_W;
    float q_len[15];
    q_len[0] = 0.0;
    for (int q_i = 1; q_i < 15; ++q_i) q_len[q_i] = q_len[q_i - 1] + length(q_pts[q_i] - q_pts[q_i - 1]);
    float q_tot = max(q_len[14], 1e-3);
    float q_sE = q_len[7] / q_tot;                                   // the elbow is the middle of the corner
    float q_best = 1e9, q_bs = 0.0, q_lat = 0.0;
    for (int q_i = 0; q_i < 14; ++q_i) {
        vec2 q_a = q_pts[q_i], q_ba = q_pts[q_i + 1] - q_a;
        float q_h = clamp(dot(q_p - q_a, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
        vec2 q_q = q_p - (q_a + q_ba * q_h);
        float q_s = (q_len[q_i] + q_h * length(q_ba)) / q_tot;
        float q_r = lb_rad(q_s, q_sE);
        float q_d = length(q_q) - q_r;
        if (q_d < q_best) {
            q_best = q_d; q_bs = q_s;
            float q_cr = q_ba.x * q_q.y - q_ba.y * q_q.x;
            q_lat = clamp(sign(q_cr) * length(q_q) / max(q_r, 1e-3), -1.0, 1.0);
        }
    }
    return vec4(q_best, q_bs, q_lat, q_bs < q_sE ? 0.0 : 1.0);
}
float lb_capsule(vec2 q_p, vec2 q_a, vec2 q_b, float q_r) {
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_p - q_a, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_p - q_a - q_ba * q_h) - q_r;
}
// hand / mitten / foot at the wrist
float lb_extremity(vec2 q_p) {
    int q_t = int(extremity + 0.5);
    if (q_t == 0) return 1e9;
    if (q_t == 1) q_t = limbType < 0.5 ? 3 : 4;                                            // auto: hand or foot
    q_t -= 1;
    float q_s = extSize * 0.5;
    vec2 q_u2 = normalize(lb_W - lb_E + vec2(1e-5, 0.0));
    if (q_t == 1) return length(q_p - lb_W - q_u2 * q_s * 0.6) - q_s;                    // round hand
    if (q_t == 2) {                                                                        // mitten with thumb
        vec2 q_d = px_rot(q_u2, extAngle);
        vec2 q_c = lb_W + q_d * q_s * 0.8;
        float q_m = lb_capsule(q_p, lb_W + q_d * q_s * 0.3, q_c + q_d * q_s * 0.35, q_s * 0.75);
        vec2 q_th = q_c + px_rot(q_d, -1.25 * lb_side()) * q_s * 0.75;
        return min(q_m, lb_capsule(q_p, q_c, q_th, q_s * 0.32));
    }
    // foot: heel under the ankle, toe toward the bend side, then the foot angle
    vec2 q_fw = px_rot(vec2(lb_side(), 0.0), extAngle);
    vec2 q_heel = lb_W + vec2(0.0, q_s * 0.25);
    vec2 q_toe = q_heel + q_fw * q_s * 2.2;
    float q_d = lb_capsule(q_p, q_heel, q_toe, q_s * 0.55);
    return max(q_d, dot(q_p - q_heel, vec2(-q_fw.y, q_fw.x) * lb_side()) - q_s * 0.62);   // flat sole
}
float lb_cov(float q_d) { return clamp(0.5 - q_d * aurea.layer.z, 0.0, 1.0); }
vec4 lb_over(vec4 q_t, vec4 q_b) { return q_t + q_b * (1.0 - q_t.a); }
vec4 lb_pm(vec4 q_c, float q_a) { return vec4(px_tolin(q_c.rgb) * q_a, q_a); }
float lb_seg(vec2 q_p, vec2 q_a, vec2 q_b) { return lb_capsule(q_p, q_a, q_b, 0.0); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    lb_solve();
    vec4 q_l = lb_limb(q_p);
    float q_ow = outlineWidth;
    float q_dl = q_l.x, q_de = lb_extremity(q_p);
    // fill colour of the limb
    vec4 q_fc = q_l.w < 0.5 ? upperColor : (twoTone > 0.5 ? lowerColor : upperColor);
    if (q_l.y < sleeveLen * 0.01) q_fc = sleeveColor;
    float q_sh = shadeAmount * 0.01 * smoothstep(1.0 - 2.0 * shadeWidth * 0.01 - 0.04, 1.0 - 2.0 * shadeWidth * 0.01 + 0.04,
                                                  q_l.z * lb_side() * (shadeSide < 0.5 ? 1.0 : -1.0));
    vec3 q_fill = mix(px_tolin(q_fc.rgb), px_tolin(shadeColor.rgb), q_sh);
    vec3 q_efill = mix(px_tolin(extColor.rgb), px_tolin(shadeColor.rgb),
                       shadeAmount * 0.005 * smoothstep(-0.3, 0.6, dot(normalize(q_p - lb_W + vec2(1e-4)), vec2(lb_side(), 0.4))));
    vec4 q_out = vec4(0.0);
    // extremity behind or in front of the limb
    float q_eo = lb_cov(q_de - q_ow * 0.5), q_ei = lb_cov(q_de + q_ow * 0.5);
    float q_lo = lb_cov(q_dl - q_ow * 0.5), q_li = lb_cov(q_dl + q_ow * 0.5);
    vec4 q_ext = lb_over(vec4(q_efill, 1.0) * q_ei, lb_pm(outlineColor, q_eo) * (1.0 - q_ei));
    vec4 q_limb = lb_over(vec4(q_fill, 1.0) * q_li, lb_pm(outlineColor, q_lo) * (1.0 - q_li));
    if (q_ow <= 0.0) { q_ext = vec4(q_efill, 1.0) * q_ei; q_limb = vec4(q_fill, 1.0) * q_li; }
    q_out = extFront > 0.5 ? lb_over(q_ext, q_limb) : lb_over(q_limb, q_ext);
    q_out *= limbOpacity * 0.01;
    if (showGuides > 0.5) {
        float q_g = 1.2 / aurea.layer.z;
        float q_b = min(lb_seg(q_p, lb_R, lb_E), lb_seg(q_p, lb_E, lb_W)) - q_g * 0.5;
        float q_j = min(min(abs(length(q_p - lb_R) - 6.0 / aurea.layer.z), abs(length(q_p - lb_E) - 6.0 / aurea.layer.z)),
                        abs(length(q_p - lb_W) - 6.0 / aurea.layer.z)) - q_g * 0.5;
        vec2 q_tc = abs(q_p - lb_T);
        float q_x = max(min(q_tc.x, q_tc.y) - q_g * 0.5, max(q_tc.x, q_tc.y) - 12.0 / aurea.layer.z);
        float q_gc = max(max(lb_cov(q_b), lb_cov(q_j)), lb_cov(q_x));
        q_out = lb_over(vec4(px_tolin(vec3(0.1, 0.95, 1.0)), 1.0) * q_gc, q_out);
    }
    int q_m = int(composite + 0.5);
    if (q_m == 0) return lb_over(q_out, q_src);
    if (q_m == 1) return lb_over(q_src, q_out);
    return q_out;
}
"""


def limber():
    g = G()
    g.final(LB, [])
    params = [
        E("limbType", "Limb Type", ["Arm", "Leg"], 0),
        PT("rootPt", "Shoulder / Hip", (0.45, 0.3)),
        PT("ctrlPt", "Controller (Wrist / Ankle)", (0.55, 0.72)),
        F("upperLen", "Upper Length (px)", 230, 1, 4000), F("lowerLen", "Lower Length (px)", 230, 1, 4000),
        E("bendDir", "Bend Direction", ["Clockwise", "Counter-Clockwise"], 0),
        F("softIK", "Pop Prevention (%)", 30, 0, 100),
        B("autoStretch", "Auto Stretch"), F("maxStretch", "Max Stretch (%)", 130, 100, 300),
        F("foreUpper", "Foreshorten Upper (%)", 100, 10, 200), F("foreLower", "Foreshorten Lower (%)", 100, 10, 200),
        F("fkBlend", "IK / FK Blend (%) (0 = IK)", 0, 0, 100),
        A("fkUpper", "FK Upper Angle", 0), A("fkLower", "FK Lower Angle", 0),
        F("curvature", "Curvature (%) (0 = jointed, 100 = hose)", 35, 0, 100),
        F("upperWidth", "Upper Width (px)", 60, 1, 1000), F("lowerWidth", "Lower Width (px)", 50, 1, 1000),
        F("taper", "Taper (%)", 15, -100, 90),
        C("upperColor", "Upper Color", "#F2C29B"), B("twoTone", "Separate Lower Color"),
        C("lowerColor", "Lower Color", "#E8AE84"),
        F("sleeveLen", "Sleeve / Shorts Length (%)", 35, 0, 100), C("sleeveColor", "Sleeve Color", "#3D6FE0"),
        F("outlineWidth", "Outline Width (px)", 6, 0, 200), C("outlineColor", "Outline Color", "#1B1B26"),
        F("shadeAmount", "Shading (%)", 35, 0, 100), F("shadeWidth", "Shading Width (%)", 30, 0, 100),
        E("shadeSide", "Shading Side", ["Inside of Bend", "Outside of Bend"], 0),
        C("shadeColor", "Shading Color", "#7A4A6A"),
        E("extremity", "Hand / Foot", ["None", "Auto (Arm: Mitten, Leg: Foot)", "Round Hand", "Mitten", "Foot"], 1),
        F("extSize", "Hand / Foot Size (px)", 70, 1, 1000), A("extAngle", "Hand / Foot Angle", 0),
        C("extColor", "Hand / Foot Color", "#F2C29B"), B("extFront", "Hand / Foot In Front", True),
        F("limbOpacity", "Opacity (%)", 100, 0, 100),
        B("showGuides", "Show Bones and Controller"),
        E("composite", "Composite", ["Over Layer", "Behind Layer", "Limb Only"], 0),
    ]
    presets = [
        {"name": "Arm (Jointed)", "set": {"limbType": 0, "curvature": 10, "extremity": 3}},
        {"name": "Arm (Rubber Hose)", "set": {"curvature": 100, "upperWidth": 46, "lowerWidth": 46, "taper": 0,
                                              "sleeveLen": 0, "extremity": 2, "extSize": 84, "extColor": "#FFFFFF",
                                              "upperColor": "#111111", "outlineWidth": 0, "shadeAmount": 0}},
        {"name": "Leg with Shoe", "set": {"limbType": 1, "rootPt": [0.5, 0.25], "ctrlPt": [0.48, 0.82],
                                          "upperLen": 260, "lowerLen": 250, "bendDir": 1, "upperWidth": 80,
                                          "lowerWidth": 62, "sleeveLen": 42, "sleeveColor": "#2A2A44",
                                          "extremity": 4, "extSize": 80, "extColor": "#D9452B"}},
        {"name": "Leg (Bendy Cartoon)", "set": {"limbType": 1, "rootPt": [0.5, 0.25], "ctrlPt": [0.56, 0.8],
                                                "bendDir": 1, "curvature": 90, "upperWidth": 58, "lowerWidth": 40,
                                                "taper": 30, "extremity": 4, "extColor": "#222222",
                                                "sleeveLen": 0}},
        {"name": "Stretchy Reach", "set": {"autoStretch": True, "maxStretch": 180, "ctrlPt": [0.9, 0.5],
                                           "curvature": 60}},
        {"name": "Flat Minimal", "set": {"outlineWidth": 0, "shadeAmount": 0, "sleeveLen": 0, "taper": 0,
                                         "upperColor": "#FF6A3D", "extColor": "#FF6A3D", "extremity": 2}},
        {"name": "Foreshortened Upper", "set": {"foreUpper": 55, "curvature": 25}},
        {"name": "FK Pose", "set": {"fkBlend": 100, "fkUpper": 40, "fkLower": -70}},
        {"name": "Setup Guides", "set": {"showGuides": True, "limbOpacity": 60}},
    ]
    return fx("limber", "Limber", "Limber", "Generate",
              "Two-bone IK limbs without a rig: set the shoulder / hip and animate the controller; the limb is solved"
              " every frame (soft IK pop prevention, auto stretch, foreshortening, IK / FK blend) and drawn as a"
              " tapered limb from jointed to rubber hose, with sleeve, cel shading, outline, hand, mitten or foot.",
              params, g.passes, presets=presets)


# =================================================================================== AutoSway
SW = PX + r"""
vec2 sw_O, sw_t0, sw_n0;
float sw_Ls;
void sw_frame() {
    vec2 q_L = aurea.layer.xy;
    int q_b = int(baseSide + 0.5);
    float q_a = axisPos * 0.01, q_s = basePos * 0.01, q_e = tipPos * 0.01;
    if (q_b == 0) { sw_t0 = vec2(0.0, -1.0); sw_O = vec2(q_a * q_L.x, q_L.y * (1.0 - q_s)); sw_Ls = (q_e - q_s) * q_L.y; }
    else if (q_b == 1) { sw_t0 = vec2(0.0, 1.0); sw_O = vec2(q_a * q_L.x, q_L.y * q_s); sw_Ls = (q_e - q_s) * q_L.y; }
    else if (q_b == 2) { sw_t0 = vec2(1.0, 0.0); sw_O = vec2(q_L.x * q_s, q_a * q_L.y); sw_Ls = (q_e - q_s) * q_L.x; }
    else { sw_t0 = vec2(-1.0, 0.0); sw_O = vec2(q_L.x * (1.0 - q_s), q_a * q_L.y); sw_Ls = (q_e - q_s) * q_L.x; }
    sw_Ls = max(sw_Ls, 1.0);
    sw_n0 = vec2(-sw_t0.y, sw_t0.x);
}
float sw_w(float q_s) {
    float q_st = stiffBase * 0.01;
    float q_x = clamp((q_s - q_st) / max(1.0 - q_st, 1e-3), 0.0, 1.0);
    return pow(q_x, max(curve, 0.2));
}
// bend angle (radians) at stem position s (0 root .. 1 tip) and time t
float sw_theta(float q_s, float q_t) {
    float q_w = sw_w(clamp(q_s, 0.0, 1.0));
    if (int(mode + 0.5) == 1) return (bend + lean) * q_w;
    float q_rel = q_t - startTime;
    float q_ramp = smoothstep(0.0, max(rampIn, 0.001), q_rel);
    float q_env = q_ramp * (decay > 0.0 ? exp(-decay * max(q_rel, 0.0)) : 1.0);
    float q_ph = 6.2831853 * freq * q_rel - lag * q_s + phase;
    float q_osc = sin(q_ph) + harmonic * 0.01 * sin(2.0 * q_ph + 1.3);
    float q_g = gust * 0.01 * q_noise(vec3((q_t - gustLag * q_s) * gustSpeed, seed * 7.31, 0.5));
    return (lean + amplitude * (q_env * q_osc + q_g * q_ramp)) * q_w;
}
vec2 sw_rot(vec2 q_v, float q_a) { return px_rot(q_v, q_a); }
// centreline point and tangent angle at s (integrated from the root, length preserving)
vec2 sw_C(float q_s, float q_t, out float q_th) {
    float q_se = clamp(q_s, 0.0, 1.0);
    vec2 q_c = vec2(0.0);
    const int Q_N = 16;
    for (int q_i = 0; q_i < Q_N; ++q_i) {
        float q_m = (float(q_i) + 0.5) / float(Q_N) * q_se;
        q_c += sw_rot(sw_t0, sw_theta(q_m, q_t)) * (q_se / float(Q_N));
    }
    q_th = sw_theta(q_se, q_t);
    q_c = sw_O + q_c * sw_Ls;
    if (q_s > 1.0) q_c += sw_rot(sw_t0, q_th) * (q_s - 1.0) * sw_Ls;
    return q_c;
}
vec4 sw_sample(vec2 q_p) {
    vec2 q_L = aurea.layer.xy;
    if (q_p.x < -0.5 || q_p.y < -0.5 || q_p.x > q_L.x + 0.5 || q_p.y > q_L.y + 0.5) return vec4(0.0);
    return texture(aurea_source, px_uv(q_p));
}
vec2 sw_inverse(vec2 q_p, float q_t) {
    float q_s = dot(q_p - sw_O, sw_t0) / sw_Ls;
    if (q_s <= 0.0) return q_p;
    float q_b = dot(q_p - sw_O, sw_n0);
    for (int q_k = 0; q_k < 6; ++q_k) {
        float q_th;
        vec2 q_c = sw_C(q_s, q_t, q_th);
        vec2 q_T = sw_rot(sw_t0, q_th), q_N = sw_rot(sw_n0, q_th);
        vec2 q_r = q_p - q_c;
        q_s = max(q_s + dot(q_r, q_T) / sw_Ls * 0.9, 0.0);
        q_b = dot(q_r, q_N);
    }
    if (q_s <= 0.0) return q_p;
    return sw_O + sw_t0 * q_s * sw_Ls + sw_n0 * q_b;
}
vec4 aurea_main(vec2 uv) {
    sw_frame();
    vec2 q_p = px_px(uv);
    float q_t = aurea.time.x;
    int q_mb = motionBlur > 0.5 && int(mode + 0.5) == 0 ? 6 : 1;
    vec4 q_acc = vec4(0.0);
    float q_j = q_jit();
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_mb) break;
        float q_dt = q_mb > 1 ? ((float(q_i) + q_j) / float(q_mb) - 0.5) * shutter / 360.0 / max(aurea.time.z, 1.0) : 0.0;
        q_acc += sw_sample(sw_inverse(q_p, q_t + q_dt));
    }
    vec4 q_c = q_acc / float(q_mb);
    if (showAxis > 0.5) {
        float q_th; float q_best = 1e9;
        vec2 q_prev = sw_O;
        for (int q_i = 1; q_i <= 16; ++q_i) {
            vec2 q_c2 = sw_C(float(q_i) / 16.0, q_t, q_th);
            vec2 q_ba = q_c2 - q_prev;
            float q_h = clamp(dot(q_p - q_prev, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
            q_best = min(q_best, length(q_p - q_prev - q_ba * q_h));
            q_prev = q_c2;
        }
        float q_a = clamp(1.5 - q_best * aurea.layer.z, 0.0, 1.0);
        q_c = vec4(px_tolin(vec3(1.0, 0.25, 0.6)), 1.0) * q_a + q_c * (1.0 - q_a);
    }
    return q_c;
}
"""


def autosway():
    g = G()
    g.final(SW, [])
    params = [
        E("mode", "Mode", ["Auto Sway", "Manual Bend (keyframe Bend)"], 0),
        E("baseSide", "Root Side", ["Bottom", "Top", "Left", "Right"], 0),
        F("axisPos", "Stem Axis Position (%)", 50, 0, 100),
        F("basePos", "Root Position (%)", 0, 0, 99), F("tipPos", "Tip Position (%)", 100, 1, 200),
        A("amplitude", "Sway Angle", 12, -180, 180),
        F("freq", "Frequency (Hz)", 0.6, 0, 20), A("phase", "Phase", 0),
        A("lag", "Lag Along Stem (drag)", 70, -720, 720),
        F("curve", "Bend Curve (exponent)", 1.6, 0.2, 5),
        F("stiffBase", "Stiff Base (%)", 10, 0, 95),
        F("harmonic", "Overtone (%)", 15, 0, 100),
        F("gust", "Wind Gusts (%)", 25, 0, 300), F("gustSpeed", "Gust Speed", 0.5, 0, 10),
        F("gustLag", "Gust Travel Time (s)", 0.25, 0, 3),
        A("lean", "Lean", 0), vis(A("bend", "Bend", 0, -720, 720), "mode", 1),
        F("startTime", "Start Time (s)", 0, -3600, 3600), F("rampIn", "Ramp In (s)", 0.3, 0, 30),
        F("decay", "Decay (per s)", 0, 0, 20),
        F("seed", "Random Seed", 1, 0, 1000),
        B("motionBlur", "Motion Blur"), A("shutter", "Shutter Angle", 180, 0, 720),
        B("showAxis", "Show Stem"),
    ]
    presets = [
        {"name": "Grass in Wind", "set": {"amplitude": 10, "freq": 0.8, "lag": 90, "curve": 2.0, "gust": 60}},
        {"name": "Tree Sway", "set": {"amplitude": 4, "freq": 0.25, "lag": 40, "curve": 1.4, "stiffBase": 25,
                                      "gust": 80, "gustSpeed": 0.25}},
        {"name": "Seaweed", "set": {"amplitude": 11, "freq": 0.4, "lag": 200, "curve": 1.1, "harmonic": 30,
                                    "gust": 10}},
        {"name": "Hanging Sign", "set": {"baseSide": 1, "amplitude": 9, "freq": 0.7, "lag": 0, "curve": 0.2,
                                         "stiffBase": 0, "decay": 0.6, "gust": 0}},
        {"name": "Flag Pole Banner", "set": {"baseSide": 2, "amplitude": 14, "freq": 1.2, "lag": 300, "curve": 1.2,
                                             "harmonic": 40, "gust": 40}},
        {"name": "Antenna Boing", "set": {"amplitude": 25, "freq": 3.0, "lag": 20, "curve": 1.8, "decay": 1.8,
                                          "gust": 0, "motionBlur": True}},
        {"name": "Character Hair", "set": {"baseSide": 1, "amplitude": 8, "freq": 0.9, "lag": 120, "curve": 2.4,
                                           "gust": 20}},
        {"name": "Gentle Idle", "set": {"amplitude": 3, "freq": 0.35, "lag": 30, "gust": 15}},
        {"name": "Manual Bend", "set": {"mode": 1, "bend": 30, "curve": 1.5}},
    ]
    return fx("autosway", "AutoSway", "AutoSway", "Distort",
              "Secondary sway for any layer without puppet pins: the layer bends as a stem from the chosen root side,"
              " the bend grows along it, travels from root to tip with lag (drag), with overtone, wind gusts,"
              " decay, lean and motion blur. Manual mode bends by a keyframable angle.",
              params, g.passes, presets=presets, margin=300)


# =================================================================================== Soft Body 2
SB_N = 32
SB_COMMON = r"""
float sb_asp() { return max(layerAspect, 0.05); }
vec2 sb_s(vec2 q_uv) { return q_uv * vec2(sb_asp(), 1.0); }                 // layer uv -> simulation units
vec2 sb_unS(vec2 q_s) { return q_s / vec2(sb_asp(), 1.0); }
float sb_exp() { return int(bodyShape + 0.5) == 0 ? 2.0 : mix(16.0, 3.0, roundness * 0.01); }
vec2 sb_rest(float q_phi) {                                                    // rest outline (superellipse)
    float q_c = cos(q_phi), q_s = sin(q_phi), q_e = 2.0 / sb_exp();
    return vec2(sign(q_c) * pow(abs(q_c), q_e), sign(q_s) * pow(abs(q_s), q_e)) * vec2(bodyW, bodyH) * 0.005;
}
vec2 sb_restI(uint q_i) { return sb_rest(6.2831853 * float(q_i) / 32.0); }
vec2 sb_rot(vec2 q_p, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }
vec2 sb_down(float q_a) { return vec2(-sin(q_a), cos(q_a)); }                // 0 = down, clockwise positive
"""


def _sb_stats():
    loads = "\n".join(f"        vec2 q_p{i} = aurea_load_sbP({i}u).xy;" for i in range(SB_N))
    vel = "\n".join(f"        q_vm += aurea_load_sbP({i}u).zw;" for i in range(SB_N))
    csum = " + ".join(f"q_p{i}" for i in range(SB_N))
    rot = "\n".join(f"        {{ vec2 q_r = sb_restI({i}u), q_d = q_p{i} - q_c; q_num += q_r.x * q_d.y - q_r.y * q_d.x; q_den += dot(q_r, q_d); }}"
                    for i in range(SB_N))
    area = " + ".join(f"(q_p{i}.x * q_p{(i + 1) % SB_N}.y - q_p{(i + 1) % SB_N}.x * q_p{i}.y)" for i in range(SB_N))
    rarea = "\n".join(f"        {{ vec2 q_a = sb_restI({i}u), q_b = sb_restI({(i + 1) % SB_N}u); q_A0 += q_a.x * q_b.y - q_b.x * q_a.y; }}"
                      for i in range(SB_N))
    return SB_COMMON + f"""
void aurea_compute(uint index) {{
    if (AUREA_SIM_RESET) {{
        vec2 q_c0 = sb_s(startPos);
        float q_a0 = startRot;
        vec2 q_v0 = sb_down(startDir) * startSpeed * 0.01;
        float q_w0 = startSpin;
        if (index < 32u) {{
            vec2 q_o = sb_rot(sb_restI(index), q_a0);
            aurea_store_sbP(index, vec4(q_c0 + q_o, q_v0 + q_w0 * vec2(-q_o.y, q_o.x)));
        }} else if (index == 32u) aurea_store_sbP(index, vec4(q_c0, q_a0, 1.0));
        else aurea_store_sbP(index, vec4(q_v0, 0.0, 1.0));
        return;
    }}
    if (index == 32u) {{
{loads}
        vec2 q_c = ({csum}) / 32.0;
        float q_num = 0.0, q_den = 0.0;
{rot}
        float q_A = 0.5 * abs({area});
        aurea_store_sbP(index, vec4(q_c, atan(q_num, q_den), q_A));
    }} else if (index == 33u) {{
        vec2 q_vm = vec2(0.0);
{vel}
        float q_A0 = 0.0;
{rarea}
        aurea_store_sbP(index, vec4(q_vm / 32.0, 0.0, 0.5 * abs(q_A0)));
    }} else aurea_store_sbP(index, aurea_load_sbP(index));
}}
"""


SB_INT = SB_COMMON + r"""
void sb_resp(inout vec2 q_v, vec2 q_n) {                 // restitution and Coulomb friction against normal q_n
    float q_vn = dot(q_v, q_n);
    if (q_vn >= 0.0) return;
    float q_e = bounce * 0.01;
    vec2 q_vt = q_v - q_n * q_vn;
    float q_l = length(q_vt);
    float q_jt = min(q_l, friction * 0.01 * (1.0 + q_e) * (-q_vn) * 1.5);
    if (q_l > 1e-7) q_vt *= 1.0 - q_jt / q_l;
    q_v = q_vt - q_n * q_vn * q_e;
}
void sb_plane(inout vec2 q_p, inout vec2 q_v, vec2 q_n, float q_d) {
    float q_pen = q_d - dot(q_p, q_n);
    if (q_pen > 0.0) { q_p += q_n * q_pen; sb_resp(q_v, q_n); }
}
void sb_collider(inout vec2 q_p, inout vec2 q_v, float q_type, vec2 q_pos, float q_w, float q_h, float q_r) {
    int q_t = int(q_type + 0.5);
    if (q_t == 0) return;
    vec2 q_c = sb_s(q_pos);
    if (q_t == 1) {
        float q_rad = q_w * 0.005;
        vec2 q_d = q_p - q_c;
        float q_l = length(q_d);
        if (q_l < q_rad) { vec2 q_n = q_l > 1e-6 ? q_d / q_l : vec2(0.0, -1.0); q_p = q_c + q_n * q_rad; sb_resp(q_v, q_n); }
        return;
    }
    vec2 q_q = sb_rot(q_p - q_c, -q_r);
    vec2 q_hs = vec2(q_w, q_h) * 0.005;
    vec2 q_in = q_hs - abs(q_q);
    if (q_in.x > 0.0 && q_in.y > 0.0) {
        vec2 q_nl = q_in.x < q_in.y ? vec2(sign(q_q.x), 0.0) : vec2(0.0, sign(q_q.y));
        float q_pen = min(q_in.x, q_in.y);
        vec2 q_n = sb_rot(q_nl, q_r);
        q_p += q_n * q_pen;
        sb_resp(q_v, q_n);
    }
}
vec2 sb_spring(vec2 q_p, vec2 q_v, vec4 q_o, float q_l0, float q_k, float q_kd) {
    vec2 q_d = q_o.xy - q_p;
    float q_l = max(length(q_d), 1e-6);
    vec2 q_u = q_d / q_l;
    return q_u * (q_k * (q_l - q_l0) + q_kd * dot(q_o.zw - q_v, q_u));
}
void aurea_compute(uint index) {
    if (index >= 32u) { aurea_store_sbP(index, aurea_load_sbP(index)); return; }
    uint q_ip = (index + 31u) % 32u, q_in = (index + 1u) % 32u;
    vec4 q_P = aurea_load_sbP(index), q_Pp = aurea_load_sbP(q_ip), q_Pn = aurea_load_sbP(q_in);
    vec4 q_S = aurea_load_sbP(32u), q_V = aurea_load_sbP(33u);
    vec2 q_p = q_P.xy, q_v = q_P.zw, q_c = q_S.xy, q_vm = q_V.xy;
    float q_A = max(q_S.w, 1e-6), q_A0 = max(q_V.w, 1e-6);
    float q_h = AUREA_SIM_DT * 0.5;
    vec2 q_r = sb_restI(index), q_rp = sb_restI(q_ip), q_rn = sb_restI(q_in);
    vec2 q_F = sb_down(gravityDir) * gravity * 0.01;
    // edges
    float q_ke = edgeStiff * edgeStiff * 0.3, q_kd = 2.0 * sqrt(q_ke) * 0.25;
    q_F += sb_spring(q_p, q_v, q_Pp, length(q_r - q_rp), q_ke, q_kd);
    q_F += sb_spring(q_p, q_v, q_Pn, length(q_rn - q_r), q_ke, q_kd);
    // shape matching (best rigid fit of the rest shape)
    float q_ks = shapeStiff * shapeStiff * 0.15;
    vec2 q_goal = q_c + sb_rot(q_r, q_S.z);
    q_F += q_ks * (q_goal - q_p) + 2.0 * sqrt(q_ks) * 0.2 * (q_vm - q_v);
    // gas pressure
    vec2 q_t = q_Pn.xy - q_Pp.xy;
    vec2 q_n = normalize(vec2(q_t.y, -q_t.x) + vec2(1e-7, 0.0));
    if (dot(q_n, q_p - q_c) < 0.0) q_n = -q_n;
    q_F += q_n * pressure * 30.0 * (q_A0 / q_A - 1.0) * length(q_t) * 0.5 / max(sqrt(q_A0), 1e-3);
    // auto wobble
    float q_phi = 6.2831853 * float(index) / 32.0;
    q_F += q_n * wobble * 0.08 * sin(6.2831853 * wobbleFreq * AUREA_SIM_TIME) * cos(floor(wobbleModes + 0.5) * q_phi);   // standing wave: no net spin
    // drive
    int q_dm = int(drive + 0.5);
    if (q_dm > 0) {
        float q_kf = followStrength * followStrength * (q_dm == 1 ? 0.04 : 0.4);
        vec2 q_hd = sb_down(holdSide);
        float q_w = mix(1.0, 3.0 * pow(max(dot(normalize(q_r + vec2(1e-6, 0.0)), q_hd), 0.0), 3.0), holdFocus * 0.01);
        vec2 q_T = sb_s(followPt);
        q_F += q_w * (q_kf * (q_T - q_c) - 2.0 * sqrt(q_kf) * q_vm * (q_dm == 1 ? 0.6 : 1.0));
    }
    q_F -= airDrag * 0.05 * q_v;
    q_v += q_F * q_h;
    q_v /= 1.0 + damping * 0.08 * q_h;
    float q_sp = length(q_v);
    if (q_sp > 30.0) q_v *= 30.0 / q_sp;
    q_p += q_v * q_h;
    // collisions
    float q_as = sb_asp();
    if (floorOn > 0.5) sb_plane(q_p, q_v, vec2(0.0, -1.0), -floorY * 0.01);
    if (ceilOn > 0.5) sb_plane(q_p, q_v, vec2(0.0, 1.0), ceilY * 0.01);
    if (wallsOn > 0.5) { sb_plane(q_p, q_v, vec2(1.0, 0.0), wallL * 0.01 * q_as); sb_plane(q_p, q_v, vec2(-1.0, 0.0), -wallR * 0.01 * q_as); }
    sb_collider(q_p, q_v, c1Type, c1Pos, c1W, c1H, c1Rot);
    sb_collider(q_p, q_v, c2Type, c2Pos, c2W, c2H, c2Rot);
    sb_collider(q_p, q_v, c3Type, c3Pos, c3W, c3H, c3Rot);
    aurea_store_sbP(index, vec4(q_p, q_v));
}
"""

SB_DRAW = PX + SB_COMMON + r"""
vec2 sb_Q[32];
vec2 sb_C;
float sb_ang = 0.0;
void sb_quick(float q_t) {
    vec2 q_c = sb_s(bodyCenter);
    float q_rel = q_t - impactTime;
    float q_a = q_rel >= 0.0 ? impact * 0.01 * exp(-impactDecay * q_rel) * cos(6.2831853 * quickFreq * q_rel) : 0.0;
    float q_sq = exp(-q_a * 0.6);                                      // squash along the axis, area preserving
    vec2 q_ax = sb_down(squashAxis);
    vec2 q_anchor = int(squashAnchor + 0.5) == 1 ? q_ax * dot(abs(q_ax), vec2(bodyW, bodyH)) * 0.005 : vec2(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        float q_phi = 6.2831853 * float(q_i) / 32.0;
        vec2 q_r = sb_rest(q_phi);
        float q_wob = (idleWobble * 0.0015 + abs(q_a) * 0.05 * modeMix * 0.01) *
                      sin(3.0 * q_phi + 6.2831853 * quickFreq * 1.37 * q_t) + idleWobble * 0.001 * sin(5.0 * q_phi - 6.2831853 * quickFreq * 0.7 * q_t);
        q_r *= 1.0 + q_wob;
        vec2 q_l = vec2(dot(q_r, vec2(q_ax.y, -q_ax.x)), dot(q_r, q_ax));
        vec2 q_al = vec2(dot(q_anchor, vec2(q_ax.y, -q_ax.x)), dot(q_anchor, q_ax));
        q_l = q_al + (q_l - q_al) * vec2(1.0 / q_sq, q_sq);
        sb_Q[q_i] = q_c + vec2(q_ax.y, -q_ax.x) * q_l.x + q_ax * q_l.y;
    }
    sb_C = q_c + q_anchor - q_ax * dot(q_anchor, q_ax) * q_sq;
}
bool sb_advance() {
#if AUREA_COMPUTE_VALID
    if (int(engine + 0.5) == 1) {
        for (int q_i = 0; q_i < 32; ++q_i) sb_Q[q_i] = aurea_load_sbP(uint(q_i)).xy;
        vec4 q_st = aurea_load_sbP(32u);
        sb_C = q_st.xy; sb_ang = q_st.z;
        return true;
    }
#endif
    return false;
}
vec2 sb_cr(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {
    float q_t2 = q_t * q_t, q_t3 = q_t2 * q_t;
    return 0.5 * ((2.0 * q_b) + (-q_a + q_c) * q_t + (2.0 * q_a - 5.0 * q_b + 4.0 * q_c - q_d) * q_t2 + (-q_a + 3.0 * q_b - 3.0 * q_c + q_d) * q_t3);
}
vec4 sb_src(vec2 q_uv) {
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return vec4(0.0);
    return texture(aurea_source, px_uv(q_uv * aurea.layer.xy));
}
float sb_lineD(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_p - q_a, q_ba) / max(dot(q_ba, q_ba), 1e-9), 0.0, 1.0);
    return length(q_p - q_a - q_ba * q_h);
}
float sb_colD(vec2 q_p, float q_type, vec2 q_pos, float q_w, float q_h, float q_r) {
    int q_t = int(q_type + 0.5);
    if (q_t == 0) return 1e9;
    vec2 q_c = sb_s(q_pos);
    if (q_t == 1) return abs(length(q_p - q_c) - q_w * 0.005);
    vec2 q_q = abs(sb_rot(q_p - q_c, -q_r)) - vec2(q_w, q_h) * 0.005;
    return abs(length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_lu = px_px(uv) / aurea.layer.xy;
    vec2 q_S = sb_s(q_lu);
    if (!sb_advance()) sb_quick(aurea.time.x);
    vec2 q_d = q_S - sb_C;
    float q_dist = length(q_d);
    vec2 q_dir = q_dist > 1e-7 ? q_d / q_dist : vec2(0.0, 1.0);
    float q_best = 1e9, q_hm = 0.0;
    int q_hi = 0, q_hk = 1;
    for (int q_i = 0; q_i < 32; ++q_i) {
        vec2 q_a = sb_Q[(q_i + 31) % 32], q_b = sb_Q[q_i], q_c = sb_Q[(q_i + 1) % 32], q_e = sb_Q[(q_i + 2) % 32];
        vec2 q_prev = q_b;
        for (int q_k = 1; q_k <= 4; ++q_k) {
            vec2 q_nx = sb_cr(q_a, q_b, q_c, q_e, float(q_k) / 4.0);
            vec2 q_s = q_nx - q_prev;
            float q_den = q_dir.x * q_s.y - q_dir.y * q_s.x;
            if (abs(q_den) > 1e-10) {
                vec2 q_w = q_prev - sb_C;
                float q_lam = (q_w.x * q_s.y - q_w.y * q_s.x) / q_den;
                float q_mu = (q_w.x * q_dir.y - q_w.y * q_dir.x) / q_den;
                if (q_mu >= -1e-4 && q_mu <= 1.0001 && q_lam > 0.0 && q_lam < q_best) {
                    q_best = q_lam; q_hi = q_i; q_hk = q_k; q_hm = clamp(q_mu, 0.0, 1.0);
                }
            }
            q_prev = q_nx;
        }
    }
    vec4 q_col = vec4(0.0);
    if (q_best < 1e8) {
        float q_ratio = q_dist / q_best;
        // the same spline piece on the rest outline, so the mapping is the identity at rest
        uint q_ui = uint(q_hi);
        vec2 q_ra = sb_restI((q_ui + 31u) % 32u), q_rb = sb_restI(q_ui), q_rc = sb_restI((q_ui + 1u) % 32u), q_rd = sb_restI((q_ui + 2u) % 32u);
        vec2 q_rp = mix(sb_cr(q_ra, q_rb, q_rc, q_rd, float(q_hk - 1) / 4.0), sb_cr(q_ra, q_rb, q_rc, q_rd, float(q_hk) / 4.0), q_hm);
        vec2 q_src = sb_s(bodyCenter) + q_rp * q_ratio;
        if (q_ratio > 1.0) {                       // outside: carried rigidly from the boundary point (no radial blow-up)
            vec2 q_bp = sb_C + q_dir * q_best;
            q_src = sb_s(bodyCenter) + q_rp + sb_rot(q_S - q_bp, -sb_ang);
        }
        if (q_ratio <= 1.0 || outsideMode > 0.5) q_col = sb_src(sb_unS(q_src));
        if (q_ratio > 1.0 && outsideMode < 0.5) {
            float q_edge = (q_ratio - 1.0) * q_best * aurea.layer.y * aurea.layer.z;
            q_col = sb_src(sb_unS(sb_s(bodyCenter) + q_rp)) * clamp(1.0 - q_edge, 0.0, 1.0);
        }
    }
    if (showSim > 0.5) {
        float q_px = 1.0 / (aurea.layer.y * aurea.layer.z);
        float q_ring = 1e9, q_dot = 1e9;
        for (int q_i = 0; q_i < 32; ++q_i) {
            q_ring = min(q_ring, sb_lineD(q_S, sb_Q[q_i], sb_Q[(q_i + 1) % 32]));
            q_dot = min(q_dot, length(q_S - sb_Q[q_i]));
        }
        float q_cd = min(min(sb_colD(q_S, c1Type, c1Pos, c1W, c1H, c1Rot), sb_colD(q_S, c2Type, c2Pos, c2W, c2H, c2Rot)),
                         sb_colD(q_S, c3Type, c3Pos, c3W, c3H, c3Rot));
        if (floorOn > 0.5) q_cd = min(q_cd, abs(q_S.y - floorY * 0.01));
        if (ceilOn > 0.5) q_cd = min(q_cd, abs(q_S.y - ceilY * 0.01));
        if (wallsOn > 0.5) q_cd = min(q_cd, min(abs(q_S.x - wallL * 0.01 * sb_asp()), abs(q_S.x - wallR * 0.01 * sb_asp())));
        float q_a1 = clamp(1.5 - q_ring / q_px, 0.0, 1.0), q_a2 = clamp(4.0 - q_dot / q_px, 0.0, 1.0);
        float q_a3 = clamp(1.5 - q_cd / q_px, 0.0, 1.0);
        q_col = mix(q_col, vec4(px_tolin(vec3(1.0, 0.55, 0.1)), 1.0), q_a3);
        q_col = mix(q_col, vec4(px_tolin(vec3(0.1, 0.95, 1.0)), 1.0), max(q_a1, q_a2));
    }
    return q_col;
}
"""


def soft_body():
    g = G()
    g.final(SB_DRAW, [])
    col = []
    for k, (t, pos, w, h) in enumerate([(0, (0.3, 0.75), 20, 20), (0, (0.7, 0.7), 30, 6), (0, (0.5, 0.6), 12, 12)], 1):
        col += [E(f"c{k}Type", f"Collider {k}", ["None", "Circle", "Box"], t),
                PT(f"c{k}Pos", f"Collider {k} Position", pos),
                F(f"c{k}W", f"Collider {k} Width / Diameter (% of height)", w, 0.5, 400),
                F(f"c{k}H", f"Collider {k} Height (% of height)", h, 0.5, 400),
                A(f"c{k}Rot", f"Collider {k} Rotation", 0)]
    params = [
        E("engine", "Engine", ["Quick (no simulation)", "Advance (physics)"], 1),
        PT("bodyCenter", "Body Center (artwork at rest)", (0.5, 0.45)),
        F("bodyW", "Body Width (% of height)", 34, 1, 400), F("bodyH", "Body Height (% of height)", 34, 1, 400),
        E("bodyShape", "Body Shape", ["Ellipse", "Rounded Box"], 0), F("roundness", "Corner Roundness (%)", 40, 0, 100),
        B("outsideMode", "Bend Pixels Outside the Body", True),
        # advance
        vis(PT("startPos", "Start Position", (0.5, 0.3)), "engine", 1),
        vis(A("startRot", "Start Rotation", 0), "engine", 1),
        vis(F("startSpeed", "Start Speed (% of height / s)", 0, 0, 2000), "engine", 1),
        vis(A("startDir", "Start Direction (0 = down)", 0), "engine", 1),
        vis(A("startSpin", "Start Spin (per s)", 0, -3600, 3600), "engine", 1),
        vis(F("gravity", "Gravity (% of height / s2)", 300, -3000, 3000), "engine", 1),
        vis(A("gravityDir", "Gravity Direction (0 = down)", 0), "engine", 1),
        vis(F("pressure", "Pressure (volume)", 70, 0, 100), "engine", 1),
        vis(F("edgeStiff", "Skin Stiffness", 55, 0, 100), "engine", 1),
        vis(F("shapeStiff", "Shape Memory", 45, 0, 100), "engine", 1),
        vis(F("damping", "Damping", 25, 0, 100), "engine", 1),
        vis(F("airDrag", "Air Drag", 5, 0, 100), "engine", 1),
        vis(F("bounce", "Bounce (%)", 35, 0, 100), "engine", 1),
        vis(F("friction", "Friction (%)", 40, 0, 100), "engine", 1),
        vis(E("drive", "Drive", ["Free", "Follow Point (spring)", "Hold at Point (jiggle)"], 0), "engine", 1),
        vis(PT("followPt", "Follow / Hold Point", (0.5, 0.45)), "engine", 1),
        vis(F("followStrength", "Follow Strength", 40, 0, 100), "engine", 1),
        vis(A("holdSide", "Held Side (0 = bottom)", 0), "engine", 1),
        vis(F("holdFocus", "Hold Focus (%)", 60, 0, 100), "engine", 1),
        vis(F("wobble", "Auto Wobble", 0, 0, 100), "engine", 1),
        vis(F("wobbleFreq", "Wobble Frequency (Hz)", 1.5, 0, 20), "engine", 1),
        vis(F("wobbleModes", "Wobble Lobes", 3, 1, 8), "engine", 1),
        vis(B("floorOn", "Floor", True), "engine", 1), vis(F("floorY", "Floor Height (% from top)", 92, -100, 300), "engine", 1),
        vis(B("ceilOn", "Ceiling"), "engine", 1), vis(F("ceilY", "Ceiling Height (% from top)", 2, -100, 300), "engine", 1),
        vis(B("wallsOn", "Walls"), "engine", 1),
        vis(F("wallL", "Left Wall (%)", 2, -100, 300), "engine", 1), vis(F("wallR", "Right Wall (%)", 98, -100, 300), "engine", 1),
    ] + [vis(p, "engine", 1) for p in col] + [
        # quick
        vis(F("impactTime", "Impact Time (s)", 0.3, -3600, 3600), "engine", 0),
        vis(F("impact", "Impact Strength (%)", 60, -200, 200), "engine", 0),
        vis(F("impactDecay", "Settle Speed", 3.5, 0, 30), "engine", 0),
        vis(F("quickFreq", "Wobble Frequency (Hz)", 3, 0, 30), "engine", 0),
        vis(A("squashAxis", "Squash Axis (0 = vertical)", 0), "engine", 0),
        vis(E("squashAnchor", "Squash Anchor", ["Center", "Bottom of Axis"], 1), "engine", 0),
        vis(F("modeMix", "Lobe Wobble (%)", 50, 0, 200), "engine", 0),
        vis(F("idleWobble", "Idle Jiggle (%)", 0, 0, 100), "engine", 0),
        B("showSim", "Show Body and Colliders"),
        F("layerAspect", "Layer Aspect (width / height)", 1.7778, 0.05, 20),
    ]
    presets = [
        {"name": "Drop and Bounce", "set": {}},
        {"name": "Jelly Drop", "set": {"pressure": 50, "edgeStiff": 38, "shapeStiff": 26, "bounce": 15, "damping": 12}},
        {"name": "Rubber Ball", "set": {"pressure": 90, "edgeStiff": 75, "shapeStiff": 50, "bounce": 75,
                                        "startSpeed": 80, "startDir": -60, "wallsOn": True}},
        {"name": "Water Balloon", "set": {"pressure": 40, "edgeStiff": 30, "shapeStiff": 16, "bounce": 5,
                                          "damping": 8, "friction": 70}},
        {"name": "Hit a Peg", "set": {"c1Type": 1, "c1Pos": [0.47, 0.72], "c1W": 12, "startPos": [0.5, 0.2],
                                      "showSim": False}},
        {"name": "Slide Down a Ramp", "set": {"c1Type": 2, "c1Pos": [0.5, 0.78], "c1W": 120, "c1H": 6, "c1Rot": 15,
                                              "startPos": [0.3, 0.25], "friction": 10, "floorOn": False}},
        {"name": "Jiggle on Hold", "set": {"drive": 2, "gravity": 0, "floorOn": False, "followStrength": 60,
                                           "holdFocus": 80, "shapeStiff": 25, "startPos": [0.5, 0.45]}},
        {"name": "Follow Point", "set": {"drive": 1, "gravity": 0, "floorOn": False, "startPos": [0.5, 0.45]}},
        {"name": "Auto Wobble Blob", "set": {"gravity": 0, "floorOn": False, "wobble": 40, "startPos": [0.5, 0.45],
                                             "pressure": 40, "shapeStiff": 20}},
        {"name": "Quick Squash", "set": {"engine": 0, "impact": 70}},
        {"name": "Quick Idle Jiggle", "set": {"engine": 0, "impact": 0, "idleWobble": 60, "quickFreq": 1.2}},
        {"name": "Setup View", "set": {"showSim": True, "c1Type": 1}},
    ]
    return fx("soft-body-2", "Soft Body 2", "Soft Body 2", "Simulation",
              "Soft bodies that collide: the layer becomes a pressure soft body (32-mass ring, skin springs, gas"
              " pressure, shape memory) simulated on the GPU with gravity, drag, follow or hold drives, auto wobble"
              " and collisions with floor, walls, ceiling and three keyframable circle or box colliders (bounce,"
              " friction). The artwork bends with the ring. The Quick engine squashes and wobbles without a"
              " simulation.",
              params, g.passes, presets=presets, format=3.2,
              buffers=[{"name": "sbP", "type": "vec4", "count": SB_N + 2}],
              compute={"passes": [
                  {"body": _sb_stats(), "workgroupSize": 64, "elements": SB_N + 2, "reads": ["sbP"], "writes": ["sbP"]},
                  {"body": SB_INT, "workgroupSize": 64, "elements": SB_N + 2, "reads": ["sbP"], "writes": ["sbP"]},
                  {"body": _sb_stats(), "workgroupSize": 64, "elements": SB_N + 2, "reads": ["sbP"], "writes": ["sbP"]},
                  {"body": SB_INT, "workgroupSize": 64, "elements": SB_N + 2, "reads": ["sbP"], "writes": ["sbP"]}],
                  "stepsPerFrame": 4, "checkpointInterval": 15, "resetOnParameterChange": False})


EFFECTS = [limber(), autosway(), soft_body()]
