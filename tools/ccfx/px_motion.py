"""PX Cartoon Moblur (independent counterpart of a Plugin Everything tool).

Cartoon-style motion blur needs the layer's past positions, which an effect cannot read. So the effect owns the
motion: keyframe Position / Scale / Rotation on the effect (it moves the layer itself) and every frame is recorded
into a GPU ring buffer (format 3.2 compute). The drawing pass replays the recent path exactly, curves and easing
included, and builds the cartoon looks from it:

  Smear        the silhouette swept continuously along the path (union of up to 64 past poses), tapering toward the
               tail, with layer / solid / head-to-tail gradient colour and an optional wobbly edge
  Echoes       discrete copies at past poses with opacity / scale falloff and a tint
  Speed lines  streaks behind the silhouette, in lanes across the motion direction, random length and gaps
  Squash and stretch along the current velocity, and "on twos" frame holding for a hand-drawn cadence
"""
from lib import F, I, A, PT, C, B, E, vis
from px_common import G, PX, fx

CM_N = 1024
CM_REC = [("cmHA", "vec4(positionX, positionY, scale, rotation)"),
          ("cmHB", "vec4(scaleX, scaleY, opacity, 0.0)")]

CM_COMP = f"""
// ring buffer of the effect's own transform, one slot per simulation step; element 0 = current step
const uint CM_N = {CM_N}u;
void aurea_compute(uint index) {{
    uint q_step = uint(AUREA_SIM_STEP);
    uint q_slot = 1u + q_step % (CM_N - 1u);
""" + "\n".join(f"""    {{
        vec4 q_v = {expr};
        if (index == 0u) aurea_store_{b}(index, vec4(float(q_step), 0.0, 0.0, 0.0));
        else if (AUREA_SIM_RESET || index == q_slot) aurea_store_{b}(index, q_v);
        else aurea_store_{b}(index, aurea_load_{b}(index));
    }}""" for b, expr in CM_REC) + "\n}\n"

CM_FINAL = PX + f"""
const float CM_N = {float(CM_N)};
""" + r"""
float cm_S = 0.0;          // current (held) step
// pose q_df frames before the current one: a = (pos x, pos y, scale, rotation), b = (scale x, scale y, opacity, -)
void cm_pose(float q_df, out vec4 q_a, out vec4 q_b) {
    q_a = vec4(positionX, positionY, scale, rotation);
    q_b = vec4(scaleX, scaleY, opacity, 0.0);
#if AUREA_COMPUTE_VALID
    float q_t = max(cm_S - clamp(q_df, 0.0, CM_N - 3.0), 0.0);
    float q_hold = max(floor(holdFrames + 0.5), 1.0);
    if (q_hold > 1.0) q_t = floor(q_t / q_hold) * q_hold;
    float q_i = floor(q_t), q_f = q_hold > 1.0 ? 0.0 : q_t - q_i;
    float q_j = min(q_i + 1.0, cm_S);
    uint q_s0 = 1u + uint(mod(q_i, CM_N - 1.0)), q_s1 = 1u + uint(mod(q_j, CM_N - 1.0));
    q_a = mix(aurea_load_cmHA(q_s0), aurea_load_cmHA(q_s1), q_f);
    q_b = mix(aurea_load_cmHB(q_s0), aurea_load_cmHB(q_s1), q_f);
#endif
}
vec2 cm_anchor() { return px_pt(anchorPoint); }
// forward pose: layer px -> output layer px
mat2 cm_mat(vec4 q_a, vec4 q_b, float q_extra) {
    float q_r = q_a.w;                               // recorded angle param: radians
    mat2 q_rot = mat2(cos(q_r), sin(q_r), -sin(q_r), cos(q_r));
    float q_s = q_a.z * 0.01 * q_extra;
    return q_rot * mat2(q_s * q_b.x * 0.01, 0.0, 0.0, q_s * q_b.y * 0.01);
}
mat2 cm_inv(mat2 q_m) {
    float q_d = q_m[0][0] * q_m[1][1] - q_m[0][1] * q_m[1][0];
    return abs(q_d) > 1e-8 ? mat2(q_m[1][1], -q_m[0][1], -q_m[1][0], q_m[0][0]) / q_d : mat2(0.0);
}
vec4 cm_src(vec2 q_p) {          // the untransformed layer at layer px
    vec2 q_uv = px_uv(q_p);
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return vec4(0.0);
    return texture(aurea_source, q_uv);
}
// the layer seen in a pose (inverse mapping), with squash and stretch matrix q_ss applied about the anchor
vec4 cm_look(vec2 q_p, vec4 q_a, vec4 q_b, mat2 q_ssi, float q_extra) {
    vec2 q_an = cm_anchor();
    vec2 q_o = q_p - q_an - q_a.xy;
    vec2 q_l = q_an + cm_inv(cm_mat(q_a, q_b, q_extra)) * (q_ssi * q_o);
    return cm_src(q_l) * clamp(q_b.z * 0.01, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
#if AUREA_COMPUTE_VALID
    cm_S = aurea_load_cmHA(0u).x;
#endif
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec4 q_a0, q_b0, q_a1, q_b1;
    cm_pose(0.0, q_a0, q_b0);
    float q_hold = max(floor(holdFrames + 0.5), 1.0);
    cm_pose(q_hold, q_a1, q_b1);
    // current velocity of the anchor (px per frame) and squash / stretch along it
    vec2 q_v = (q_a0.xy - q_a1.xy) / q_hold;
    float q_sp = length(q_v);
    vec2 q_vd = q_sp > 1e-4 ? q_v / q_sp : vec2(1.0, 0.0);
    float q_st = 1.0 + clamp(stretch * 0.01 * q_sp / max(40.0 * q_k, 1e-3), 0.0, maxStretch * 0.01);
    mat2 q_P = mat2(q_vd.x * q_vd.x, q_vd.x * q_vd.y, q_vd.x * q_vd.y, q_vd.y * q_vd.y);
    mat2 q_ss = q_P * q_st + (mat2(1.0) - q_P) * (preserveArea > 0.5 ? inversesqrt(q_st) : 1.0);
    mat2 q_ssi = cm_inv(q_ss);
    vec4 q_cur = cm_look(q_p, q_a0, q_b0, q_ssi, 1.0);
    float q_act = smoothstep(minSpeed * q_k, minSpeed * q_k + 2.0 * q_k + 0.5, q_sp);
    int q_style = int(style + 0.5);
    // ---- smear: continuous sweep of past poses
    vec4 q_sm = vec4(0.0);
    if ((q_style == 0 || q_style == 3) && smearLength > 0.0) {
        int q_n = int(clamp(samples, 4.0, 64.0) + 0.5);
        float q_bestw = 0.0;
        for (int q_i = 1; q_i <= 64; ++q_i) {
            if (q_i > q_n) break;
            float q_u = float(q_i) / float(q_n);
            float q_df = q_u * smearLength;
            vec4 q_a, q_b;
            cm_pose(q_df, q_a, q_b);
            float q_tp = max(1.0 - taper * 0.01 * q_u, 0.02);
            vec2 q_pp = q_p;
            if (wobble > 0.0) q_pp += (q_hash3(vec3(floor(q_p / max(6.0 * q_k, 1.0)), floor(cm_S / q_hold) + float(q_i))).xy - 0.5) * wobble * q_k * q_u;
            vec4 q_c = cm_look(q_pp, q_a, q_b, mat2(1.0), q_tp);
            float q_w = q_c.a * (1.0 - smearFade * 0.01 * q_u);
            if (q_w > q_sm.a) {
                vec3 q_col = q_c.a > 0.0 ? q_c.rgb / q_c.a : vec3(0.0);
                int q_cm = int(smearColorMode + 0.5);
                if (q_cm == 1) q_col = smearColor.rgb;
                else if (q_cm == 2) q_col = mix(smearColor.rgb, smearColor2.rgb, q_u);
                q_sm = vec4(q_col, q_w);
            }
            q_bestw = max(q_bestw, q_w);
        }
        q_sm.a *= smearOpacity * 0.01 * q_act;
        q_sm.rgb *= q_sm.a;
    }
    // ---- echoes: discrete past poses
    vec4 q_ec = vec4(0.0);
    if (q_style == 1 || q_style == 4) {
        int q_ne = int(clamp(echoCount, 1.0, 12.0) + 0.5);
        for (int q_i = 12; q_i >= 1; --q_i) {         // farthest first so nearer echoes overlap them
            if (q_i > q_ne) continue;
            float q_fi = float(q_i);
            vec4 q_a, q_b;
            cm_pose(q_fi * echoSpacing, q_a, q_b);
            float q_sc = pow(max(echoScale * 0.01, 0.01), q_fi);
            vec4 q_c = cm_look(q_p, q_a, q_b, mat2(1.0), q_sc);
            float q_op = pow(echoOpacity * 0.01, q_fi) * q_act;
            vec3 q_col = q_c.a > 0.0 ? q_c.rgb / q_c.a : vec3(0.0);
            q_col = mix(q_col, echoTint.rgb, clamp(echoTintAmount * 0.01 * q_fi / float(q_ne), 0.0, 1.0));
            float q_al = q_c.a * q_op;
            q_ec = vec4(q_col * q_al, q_al) + q_ec * (1.0 - q_al);
        }
    }
    // ---- speed lines behind the silhouette
    vec4 q_ln = vec4(0.0);
    if ((q_style == 2 || q_style == 3 || q_style == 4) && q_sp > 1e-3) {
        vec2 q_pd = vec2(-q_vd.y, q_vd.x);
        float q_spc = max(lineSpacing * q_k, 1.0);
        float q_u = dot(q_p, q_pd) / q_spc;
        float q_lane = floor(q_u);
        vec3 q_r = q_hash3(vec3(q_lane, lineSeed, floor(cm_S / max(lineHold, 1.0)) * (lineFlicker > 0.5 ? 1.0 : 0.0)));
        if (q_r.x < lineDensity * 0.01) {
            float q_L = q_sp * lineLength * 0.1 * mix(1.0, q_r.y, lineRandom * 0.01) + 1.0;
            // distance to the silhouette ahead along the motion
            float q_hit = -1.0;
            for (int q_s = 1; q_s <= 24; ++q_s) {
                float q_d = float(q_s) / 24.0 * q_L;
                if (cm_look(q_p + q_vd * q_d, q_a0, q_b0, q_ssi, 1.0).a > 0.5) { q_hit = q_d; break; }
            }
            if (q_hit > 0.0) {
                float q_f = q_hit / q_L;
                float q_th = lineWidth * q_k * mix(1.0, 1.0 - q_f, lineTaper * 0.01) * 0.5;
                float q_dl = abs(fract(q_u) - 0.5 - (q_r.z - 0.5) * 0.4) * q_spc;
                float q_aa = 0.75 / aurea.layer.z;
                float q_al = (1.0 - smoothstep(q_th - q_aa, q_th + q_aa, q_dl)) * (1.0 - smoothstep(0.6, 1.0, q_f))
                             * lineOpacity * 0.01 * q_act;
                q_ln = vec4(lineColor.rgb * q_al, q_al);
            }
        }
    }
    // composite: lines, smear and echoes behind the current pose
    vec4 q_bg = q_sm;
    q_bg = q_ec + q_bg * (1.0 - q_ec.a);
    q_bg = q_ln + q_bg * (1.0 - q_ln.a);
    if (smearOnly > 0.5) return q_bg * (1.0 - q_cur.a);
    return q_cur + q_bg * (1.0 - q_cur.a);
}
"""


def cartoon_moblur():
    g = G()
    g.final(CM_FINAL)
    params = [
        E("style", "Style", ["Smear", "Echoes", "Speed Lines", "Smear + Speed Lines", "Echoes + Speed Lines"], 0),
        F("positionX", "Position X", 0, -10000, 10000),
        F("positionY", "Position Y", 0, -10000, 10000),
        F("scale", "Scale", 100, 0, 1000),
        F("scaleX", "Scale Width", 100, -1000, 1000),
        F("scaleY", "Scale Height", 100, -1000, 1000),
        A("rotation", "Rotation", 0, -3600, 3600),
        F("opacity", "Opacity", 100, 0, 100),
        PT("anchorPoint", "Anchor Point", (0.5, 0.5)),
        F("holdFrames", "Animate On (frames)", 1, 1, 4),
        F("smearLength", "Smear Length (frames)", 4, 0, 30),
        I("samples", "Smear Samples", 32, 4, 64),
        F("taper", "Smear Taper", 45, 0, 100),
        F("smearFade", "Smear Fade", 20, 0, 100),
        F("smearOpacity", "Smear Opacity", 100, 0, 100),
        E("smearColorMode", "Smear Colour", ["Layer", "Solid", "Gradient Head to Tail"], 0),
        C("smearColor", "Smear Colour A", "#FFFFFF"),
        C("smearColor2", "Smear Colour B", "#47B8FF"),
        F("wobble", "Wobbly Edge", 0, 0, 100),
        I("echoCount", "Echoes", 4, 1, 12),
        F("echoSpacing", "Echo Spacing (frames)", 2, 0.25, 15),
        F("echoOpacity", "Echo Opacity Falloff", 65, 0, 100),
        F("echoScale", "Echo Scale Falloff", 100, 50, 150),
        C("echoTint", "Echo Tint", "#5FB8FF"),
        F("echoTintAmount", "Echo Tint Amount", 0, 0, 100),
        F("lineSpacing", "Line Spacing", 18, 2, 400),
        F("lineDensity", "Line Density", 45, 0, 100),
        F("lineWidth", "Line Width", 4, 0.5, 100),
        F("lineLength", "Line Length", 40, 0, 400),
        F("lineRandom", "Length Randomness", 60, 0, 100),
        F("lineTaper", "Line Taper", 80, 0, 100),
        C("lineColor", "Line Colour", "#FFFFFF"),
        F("lineOpacity", "Line Opacity", 90, 0, 100),
        F("lineSeed", "Line Seed", 1, 0, 1000),
        B("lineFlicker", "Lines Change Each Hold", True),
        F("lineHold", "Line Change Every (frames)", 2, 1, 12),
        F("stretch", "Squash and Stretch", 20, 0, 300),
        F("maxStretch", "Max Stretch", 50, 0, 400),
        B("preserveArea", "Preserve Area", True),
        F("minSpeed", "Speed Threshold (px/frame)", 1, 0, 200),
        B("smearOnly", "Motion Elements Only", False),
    ]
    gates = {"smearColor": ("smearColorMode", 1), "smearColor2": ("smearColorMode", 2),
             "lineHold": ("lineFlicker", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    presets = [
        {"name": "Classic Smear", "set": {"style": 0, "smearLength": 5, "taper": 50, "stretch": 30}},
        {"name": "Rubber Hose", "set": {"style": 0, "smearLength": 8, "taper": 80, "stretch": 80, "maxStretch": 120,
                                        "wobble": 20, "holdFrames": 2}},
        {"name": "Ghost Echoes", "set": {"style": 1, "echoCount": 5, "echoSpacing": 2, "echoOpacity": 60,
                                         "echoTintAmount": 70}},
        {"name": "Anime Speed Lines", "set": {"style": 3, "smearLength": 3, "lineDensity": 55, "lineLength": 80,
                                              "lineWidth": 3, "holdFrames": 2}},
        {"name": "Comet Gradient", "set": {"style": 0, "smearLength": 12, "taper": 95, "smearColorMode": 2,
                                           "smearColor": "#FFE36B", "smearColor2": "#FF3D7F", "smearFade": 60}},
        {"name": "Shrinking Echo Trail", "set": {"style": 4, "echoCount": 8, "echoSpacing": 1.5, "echoScale": 88,
                                                 "echoOpacity": 80, "lineDensity": 30}},
    ]
    return fx("cartoon-moblur", "PX Cartoon Moblur", "Cartoon Moblur", "Stylize",
              "Cartoon motion blur from the effect's own recorded motion: keyframe position, scale, rotation and"
              " opacity on the effect, every frame is kept in a GPU ring buffer (format 3.2 compute) and the recent"
              " path is replayed exactly: tapered continuous smear (layer, solid or gradient colour, wobbly edge),"
              " echoes with opacity / scale falloff and tint, speed lines in random lanes behind the silhouette,"
              " squash and stretch along the velocity with area preservation, animate-on-twos holding.",
              params, g.passes, presets=presets, margin=500, format=3.2,
              buffers=[{"name": b, "type": "vec4", "count": CM_N} for b, _ in CM_REC],
              compute={"passes": [{"body": CM_COMP, "workgroupSize": 64, "elements": CM_N,
                                   "reads": [b for b, _ in CM_REC], "writes": [b for b, _ in CM_REC]}],
                       "stepsPerFrame": 1, "checkpointInterval": 30, "resetOnParameterChange": False})


EFFECTS = [cartoon_moblur()]
