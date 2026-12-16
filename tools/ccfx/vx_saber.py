"""VX Saber: energy beams, neon tubes, electricity and fire around a path or a layer (independent counterpart of
the Video Copilot Saber plug-in; own maths and presets).

Core
  built-in paths   line, path through up to 8 points (straight or Catmull-Rom smooth, open or closed), circle / arc,
                   rounded rectangle, polygon / star. Every path is a list of segments with arc length, so start /
                   end trimming, a looping offset and a taper along the path are exact.
  layer cores      the effect layer or another layer (alpha or luminance) turned into a signed distance field by
                   jump flooding (vx_common.jfa): its edges (outline, like neon on text) or its filled body.
Glow
  the light is a function of the distance to the core, so it is exact at any size with no blur passes:
  a hot core (size, softness, brightness, core colour), an inner glow (exponential), a wide halo (Lorentzian tail)
  mixed by a bias, a white-hot transition, and an ambient haze. Glow colour can be solid, a gradient along the path
  or a hue cycle.
Distortion
  smooth flow, electric (ridged noise, several strands with their own seeds), fire (upward advection that grows with
  distance from the core), all animated; flicker of brightness and of core size.
Render
  add / screen over the layer, light only on black, light with alpha (for compositing), soft highlight roll-off.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis, visall
from gx_common import GL, fx
from vx_common import VX, jfa

NP = 8   # path points

SB_PATH = r"""
// ---- path: a list of points (layer px); a closed path repeats its first point ----
int sb_type() { return int(coreType + 0.5); }
vec2 sb_cp(int q_i) {
    vec2 q_p = q_i == 0 ? p0 : (q_i == 1 ? p1 : (q_i == 2 ? p2 : (q_i == 3 ? p3 : (q_i == 4 ? p4 : (q_i == 5 ? p5
             : (q_i == 6 ? p6 : p7))))));
    return aurea_layer_uv(q_p) * aurea.layer.xy;
}
int sb_ncp() { return clamp(int(pointCount + 0.5), 2, 8); }
// number of path vertices for the current core type
int sb_nv() {
    int q_t = sb_type();
    if (q_t == 0) return 2;
    if (q_t == 1) { int q_n = sb_ncp(); int q_s = smoothPath > 0.5 ? 8 : 1;
                    return (closedPath > 0.5 ? q_n : q_n - 1) * q_s + 1; }
    if (q_t == 2) return 65;
    if (q_t == 3) return 4 * 9 + 1;
    return clamp(int(polySides + 0.5), 3, 16) * (starInner < 99.5 ? 2 : 1) + 1;
}
vec2 sb_cr(vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_t) {   // Catmull-Rom (centripetal-ish tension 0.5)
    float q_t2 = q_t * q_t; float q_t3 = q_t2 * q_t;
    return 0.5 * (2.0 * q_b + (q_c - q_a) * q_t + (2.0 * q_a - 5.0 * q_b + 4.0 * q_c - q_d) * q_t2
                  + (3.0 * q_b - q_a - 3.0 * q_c + q_d) * q_t3);
}
vec2 sb_v(int q_i) {
    int q_t = sb_type();
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_ctr = aurea_layer_uv(shapeCenter) * aurea.layer.xy;
    if (q_t == 0) return sb_cp(q_i == 0 ? 0 : 1);
    if (q_t == 1) {
        int q_n = sb_ncp(); bool q_cl = closedPath > 0.5;
        if (smoothPath < 0.5) return sb_cp(q_cl && q_i >= q_n ? 0 : q_i);
        int q_sg = q_i / 8; int q_f = q_i - q_sg * 8;
        int q_ns = q_cl ? q_n : q_n - 1;
        if (q_sg >= q_ns) { q_sg = q_ns - 1; q_f = 8; }
        int q_a = q_sg - 1; int q_b = q_sg; int q_c = q_sg + 1; int q_d = q_sg + 2;
        if (q_cl) { q_a = (q_a + q_n) % q_n; q_c = q_c % q_n; q_d = q_d % q_n; }
        else { q_a = max(q_a, 0); q_c = min(q_c, q_n - 1); q_d = min(q_d, q_n - 1); }
        return sb_cr(sb_cp(q_a), sb_cp(q_b), sb_cp(q_c), sb_cp(q_d), float(q_f) / 8.0);
    }
    float q_rot = shapeRot;
    mat2 q_m = mat2(cos(q_rot), sin(q_rot), -sin(q_rot), cos(q_rot));
    vec2 q_r = vec2(shapeW, shapeH) * 0.5 * q_k;
    if (q_t == 2) {
        float q_a0 = arcStart; float q_a1 = arcEnd;
        float q_a = mix(q_a0, q_a1, float(q_i) / 64.0) - 1.5707963;
        return q_ctr + q_m * (vec2(cos(q_a), sin(q_a)) * q_r);
    }
    if (q_t == 3) {
        int q_c = q_i / 9; int q_f = q_i - q_c * 9;
        if (q_c >= 4) { q_c = 0; q_f = 0; }
        float q_rr = min(cornerRadius * q_k, min(q_r.x, q_r.y));
        vec2 q_sg = q_c == 0 ? vec2(1.0, -1.0) : (q_c == 1 ? vec2(1.0, 1.0) : (q_c == 2 ? vec2(-1.0, 1.0) : vec2(-1.0, -1.0)));
        vec2 q_cc = q_sg * (q_r - q_rr);
        float q_a = (float(q_c) - 1.0) * 1.5707963 + float(q_f) / 8.0 * 1.5707963;
        return q_ctr + q_m * (q_cc + vec2(cos(q_a), sin(q_a)) * q_rr);
    }
    int q_ns = clamp(int(polySides + 0.5), 3, 16);
    bool q_st = starInner < 99.5;
    int q_nv = q_ns * (q_st ? 2 : 1);
    int q_j = q_i - (q_i / q_nv) * q_nv;
    float q_a = float(q_j) / float(q_nv) * 6.2831853 - 1.5707963;
    float q_rad = q_st && (q_j - (q_j / 2) * 2) == 1 ? starInner * 0.01 : 1.0;
    return q_ctr + q_m * (vec2(cos(q_a), sin(q_a)) * q_r * q_rad);
}
float sb_len() {
    int q_n = sb_nv(); float q_l = 0.0; vec2 q_a = sb_v(0);
    for (int q_i = 1; q_i < 66; ++q_i) { if (q_i >= q_n) break; vec2 q_b = sb_v(q_i); q_l += length(q_b - q_a); q_a = q_b; }
    return q_l;
}
"""

SB_CORE = r"""
vec3 sb_hue(float q_u) {   // glow colour along the path (modes 1 and 2), linear
    int q_cm = int(colorMode + 0.5);
    if (q_cm == 1) return glowGrad(q_u).rgb;
    vec3 q_c = cc_hsv2rgb(vec3(fract(q_u * hueCycles + aurea.time.x * hueSpeed * 0.1 + hueOffset / 6.2831853), 0.85, 1.0));
    return q_tolin(q_c);
}
// colour of the glow blended over every nearby part of the path (no hard sectors between segments)
vec3 sb_cacc = vec3(0.0); float sb_wacc = 0.0;
// distance (layer px) from q_p to the trimmed path; q_u returns the arc position 0..1 of the closest point
float sb_dist(vec2 q_p, float q_L, out float q_u) {
    q_u = 0.0;
    int q_n = sb_nv();
    float q_s0 = startTrim * 0.01; float q_s1 = endTrim * 0.01;
    float q_off = trimOffset * 0.01;
    float q_best = 1e9; float q_c = 0.0; vec2 q_a = sb_v(0);
    for (int q_i = 1; q_i < 66; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_b = sb_v(q_i);
        vec2 q_e = q_b - q_a; float q_l = length(q_e);
        if (q_l > 1e-4) {
            float q_h = clamp(dot(q_p - q_a, q_e) / (q_l * q_l), 0.0, 1.0);
            // trimming in normalised arc length, with a looping offset
            float q_g0 = q_c / max(q_L, 1e-4); float q_g1 = (q_c + q_l) / max(q_L, 1e-4);
            float q_lo = fract(q_s0 + q_off); float q_hi = q_lo + max(q_s1 - q_s0, 0.0);
            // test the segment against the window and its wrapped copy
            for (int q_w = 0; q_w < 2; ++q_w) {
                float q_wl = q_lo - float(q_w); float q_wh = q_hi - float(q_w);
                float q_ha = clamp((q_wl - q_g0) / max(q_g1 - q_g0, 1e-6), 0.0, 1.0);
                float q_hb = clamp((q_wh - q_g0) / max(q_g1 - q_g0, 1e-6), 0.0, 1.0);
                if (q_hb <= q_ha) continue;
                float q_hh = clamp(q_h, q_ha, q_hb);
                float q_d = length(q_p - q_a - q_e * q_hh);
                float q_uu = clamp((q_c + q_l * q_hh) / max(q_L, 1e-4), 0.0, 1.0);
                if (q_d < q_best) { q_best = q_d; q_u = q_uu; }
                if (colorMode > 0.5) {
                    float q_x = q_d / max(glowSpread * aurea.layer.x / 1920.0 * 0.5, 0.5);
                    float q_w = 1.0 / (1.0 + q_x * q_x * q_x * q_x) * q_l;
                    sb_cacc += sb_hue(q_uu) * q_w; sb_wacc += q_w;
                }
            }
        }
        q_c += q_l; q_a = q_b;
    }
    return q_best;
}
"""

SB_FINAL = r"""
vec2 sb_flow(vec2 q_p, float q_t, float q_sd) {   // smooth vector noise in px units, -1..1
    float q_sc = max(distScale * aurea.layer.x / 1920.0, 1.0);
    vec3 q_q = vec3(q_p / q_sc, q_t * distSpeed * 0.2 + q_sd * 13.7);
    int q_o = clamp(int(distDetail + 0.5), 1, 6);
    return vec2(q_fbm(q_q, q_o, 0.55, 2.1), q_fbm(q_q + vec3(23.1, -7.7, 4.4), q_o, 0.55, 2.1));
}
vec2 sb_elec(vec2 q_p, float q_t, float q_sd) {   // ridged, jumpy noise for electric arcs
    float q_sc = max(distScale * 0.6 * aurea.layer.x / 1920.0, 1.0);
    float q_tt = floor(q_t * max(distSpeed, 0.0) * 0.5 * 12.0) / 12.0;   // stepped like discharges
    vec3 q_q = vec3(q_p / q_sc, q_tt + q_sd * 11.3);
    vec2 q_v = vec2(0.0); float q_a = 1.0;
    for (int q_k = 0; q_k < 5; ++q_k) {
        q_v += q_a * vec2(q_noise(q_q), q_noise(q_q + vec3(41.0, 3.0, 9.0)));
        q_q = vec3(q_q.xy * 2.07 + 1.3, q_q.z * 1.6); q_a *= 0.58;
    }
    return q_v * 0.7;
}
float sb_lumin(float q_x) { return q_x / (1.0 + q_x); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = vx_px(uv);
    float q_k = aurea.layer.x / 1920.0;
    float q_t = aurea.time.x;
    int q_ty = sb_type();
    bool q_lay = q_ty >= 5;
    float q_L = q_lay ? 1.0 : sb_len();
    float q_cr = coreSize * q_k * 0.5;
    float q_gs = max(glowSpread * q_k, 0.5);
    // flicker of brightness and core size
    float q_fl = 1.0;
    if (flicker > 0.0) {
        float q_n = q_noise(vec3(q_t * flickerSpeed, seed * 3.1, 7.0)) * 0.5 + q_noise(vec3(q_t * flickerSpeed * 2.7, seed, 3.0)) * 0.5;
        q_fl = max(1.0 - flicker * 0.01 * (0.5 + 0.5 * q_n), 0.0);
    }
    float q_csz = 1.0 + coreFlicker * 0.01 * q_noise(vec3(q_t * flickerSpeed * 1.3, seed * 5.0, 1.0));
    int q_dm = int(distType + 0.5);
    int q_ns = q_dm == 2 ? clamp(int(strands + 0.5), 1, 5) : 1;
    float q_dmin = 1e9; float q_u = 0.0; float q_core = 0.0;
    float q_amp = distAmount * q_k;
    for (int q_s = 0; q_s < 5; ++q_s) {
        if (q_s >= q_ns) break;
        float q_sd = seed + float(q_s) * 17.0;
        vec2 q_pp = q_p;
        float q_d0 = 0.0; float q_u0 = 0.0;
        if (q_dm == 3) {   // fire: advect upward, stronger away from the core
            q_d0 = q_lay ? max(vx_sbj_sd(uv), 0.0) : sb_dist(q_p, q_L, q_u0);
            float q_gr = 0.25 + clamp(q_d0 / (q_gs * 2.0), 0.0, 2.0);
            vec2 q_f = sb_flow(q_p + vec2(0.0, q_t * distSpeed * 30.0 * q_k), q_t, q_sd);
            q_pp = q_p + q_f * q_amp * q_gr + vec2(0.0, q_amp * 0.6 * q_gr);
        } else if (q_dm == 1) q_pp = q_p + sb_flow(q_p, q_t, q_sd) * q_amp;
        else if (q_dm == 2) q_pp = q_p + sb_elec(q_p, q_t, q_sd) * q_amp;
        float q_d; float q_uu = 0.0;
        if (q_lay) {
            vec2 q_su = aurea_uv_from_layer(q_pp / aurea.layer.xy);
            float q_sdv = vx_sbj_sd(q_su);
            q_d = q_ty == 5 ? abs(q_sdv) : max(q_sdv, 0.0);
            q_uu = clamp(dot(q_pp / aurea.layer.xy - 0.5, vec2(cos(gradAngle), sin(gradAngle))) + 0.5, 0.0, 1.0);
        } else q_d = sb_dist(q_pp, q_L, q_uu);
        // taper along the path
        float q_tp = mix(taperStart, taperEnd, q_uu) * 0.01;
        float q_r = max(q_cr * q_tp * q_csz, 1e-3);
        float q_de = max(q_d - q_r, 0.0) / max(q_tp, 0.05);   // distance from the core surface
        float q_c = 1.0 - smoothstep(q_r * (1.0 - coreSoft * 0.01) - 0.5 / max(aurea.layer.z, 1e-3), q_r + 0.5 / max(aurea.layer.z, 1e-3), q_d);
        q_core = max(q_core, q_c * (q_s == 0 ? 1.0 : 0.75));
        if (q_de < q_dmin) { q_dmin = q_de; q_u = q_uu; }
    }
    // glow profile: inner exponential + wide Lorentzian halo, mixed by bias
    float q_b = clamp(glowBias * 0.01, 0.0, 1.0);
    float q_in = exp(-q_dmin / (q_gs * 0.22));
    float q_x = q_dmin / (q_gs * 0.6);
    float q_halo = 1.0 / (1.0 + q_x * q_x);
    q_halo *= q_halo > 0.0 ? 1.0 - smoothstep(q_gs * 6.0, q_gs * 12.0, q_dmin) : 0.0;
    float q_g = mix(q_in, q_halo, q_b) * glowIntensity * 0.01;
    float q_amb = ambient * 0.01 * exp(-q_dmin / (q_gs * 4.0));
    // colour of the glow
    int q_cm = int(colorMode + 0.5);
    vec3 q_gc = glowColor.rgb;
    if (q_cm > 0) q_gc = !q_lay && sb_wacc > 1e-6 ? sb_cacc / sb_wacc : sb_hue(q_u);
    // white-hot transition near the core
    float q_hot = exp(-q_dmin / (q_gs * 0.06 + 1e-3)) * hotness * 0.01;
    vec3 q_glow = mix(q_gc, vec3(1.0), clamp(q_hot, 0.0, 1.0)) * (q_g + q_amb);
    vec3 q_cc = mix(q_gc, coreColor.rgb, coreTint * 0.01);
    vec3 q_light = (q_glow + q_cc * q_core * coreBright * 0.01) * q_fl * brightness * 0.01;
    // occlusion by the layer itself (core sits behind the layer)
    if (occlude > 0.5) q_light *= 1.0 - q_src.a;
    if (softClip > 0.5) q_light = vec3(sb_lumin(q_light.r), sb_lumin(q_light.g), sb_lumin(q_light.b)) * 1.6;
    int q_rm = int(render + 0.5);
    float q_la = clamp(max(q_light.r, max(q_light.g, q_light.b)), 0.0, 1.0);
    if (q_rm == 1) return vec4(q_src.rgb + q_light - q_src.rgb * clamp(q_light, 0.0, 1.0), q_src.a + q_la * (1.0 - q_src.a));
    if (q_rm == 2) return vec4(q_light, 1.0);
    if (q_rm == 3) return vec4(q_light, q_la);
    if (q_rm == 4) return vec4(q_light, q_la) + q_src * (1.0 - q_la) * hideLayer;
    return vec4(q_src.rgb * (1.0 - hideLayer) + q_light, max(q_src.a * (1.0 - hideLayer), q_la));
}
"""


def saber():
    g = GL()
    mask = ("(coreSource < 0.5 ? texture(aurea_source, uv) : texture(coreLayer, aurea_layer_uv(uv)))")
    mexpr = (f"(layerChannel < 0.5 ? {mask}.a : dot(aurea_unpremultiply({mask}).rgb, vec3(0.2126, 0.7152, 0.0722))"
             f" * {mask}.a)")
    jg, jin = jfa(g, "sbj", mexpr, "int(coreType + 0.5) >= 5", 1.0, thresh="layerThreshold * 0.01")
    passes = g.final(VX + SB_PATH + SB_CORE + jg + SB_FINAL, jin)
    pts = [(0.2, 0.5), (0.8, 0.5), (0.65, 0.3), (0.8, 0.7), (0.5, 0.8), (0.3, 0.7), (0.2, 0.3), (0.5, 0.2)]
    p = [E("coreType", "Core Type", ["Line", "Path Points", "Circle / Arc", "Rounded Rectangle", "Polygon / Star",
                                     "Layer Edges", "Layer Fill"], 0)]
    p += [PT(f"p{i}", f"Point {i + 1}", pts[i]) for i in range(NP)]
    p += [vis(I("pointCount", "Points Used", 4, 2, 8), "coreType", 1),
          vis(B("smoothPath", "Smooth Path", True), "coreType", 1),
          vis(B("closedPath", "Closed Path", False), "coreType", 1),
          PT("shapeCenter", "Shape Center", (0.5, 0.5)),
          F("shapeW", "Shape Width", 700, 1, 20000), F("shapeH", "Shape Height", 700, 1, 20000),
          A("shapeRot", "Shape Rotation", 0, -3600, 3600),
          vis(A("arcStart", "Arc Start", 0, -720, 720), "coreType", 2),
          vis(A("arcEnd", "Arc End", 360, -720, 720), "coreType", 2),
          vis(F("cornerRadius", "Corner Radius", 60, 0, 5000), "coreType", 3),
          vis(I("polySides", "Sides / Points", 5, 3, 16), "coreType", 4),
          vis(F("starInner", "Star Inner Radius (100 = polygon)", 45, 1, 100), "coreType", 4),
          E("coreSource", "Layer Core Source", ["This Layer", "Core Layer"], 0),
          LI("coreLayer", "Core Layer"),
          E("layerChannel", "Layer Channel", ["Alpha", "Luminance"], 0),
          F("layerThreshold", "Layer Threshold", 50, 1, 99),
          A("gradAngle", "Layer Gradient Angle", 0),
          # trim
          F("startTrim", "Start Offset", 0, 0, 100), F("endTrim", "End Offset", 100, 0, 100),
          F("trimOffset", "Offset (loops)", 0, -10000, 10000),
          F("taperStart", "Core Size at Start", 100, 0, 300), F("taperEnd", "Core Size at End", 100, 0, 300),
          # core
          F("coreSize", "Core Size", 10, 0, 500), F("coreSoft", "Core Softness", 35, 0, 100),
          F("coreBright", "Core Brightness", 220, 0, 1000),
          C("coreColor", "Core Color", "#FFFFFF"), F("coreTint", "Core Color Amount", 85, 0, 100),
          # glow
          C("glowColor", "Glow Color", "#1E7BFF"),
          E("colorMode", "Glow Color Mode", ["Solid", "Gradient Along Core", "Hue Cycle"], 0),
          vis(GR("glowGrad", "Glow Gradient"), "colorMode", 1),
          vis(F("hueCycles", "Hue Cycles", 1, 0, 20), "colorMode", 2),
          vis(F("hueSpeed", "Hue Speed", 2, -100, 100), "colorMode", 2),
          vis(A("hueOffset", "Hue Offset", 0), "colorMode", 2),
          F("glowIntensity", "Glow Intensity", 100, 0, 1000),
          F("glowSpread", "Glow Spread", 40, 1, 2000), F("glowBias", "Glow Bias (halo)", 45, 0, 100),
          F("hotness", "White Hot", 60, 0, 300), F("ambient", "Ambient Haze", 10, 0, 300),
          # distortion
          E("distType", "Distortion", ["None", "Flow", "Electric", "Fire"], 0),
          F("distAmount", "Distortion Amount", 12, 0, 1000), F("distScale", "Distortion Scale", 120, 1, 5000),
          F("distSpeed", "Distortion Speed", 4, 0, 100), I("distDetail", "Distortion Detail", 3, 1, 6),
          vis(I("strands", "Strands", 3, 1, 5), "distType", 2),
          F("flicker", "Flicker", 0, 0, 100), F("coreFlicker", "Core Size Flicker", 0, 0, 100),
          F("flickerSpeed", "Flicker Speed", 12, 0, 100),
          I("seed", "Random Seed", 1, 0, 9999),
          # render
          F("brightness", "Brightness", 100, 0, 1000),
          B("softClip", "Soft Highlight Roll-off", True), B("occlude", "Behind Layer", False),
          F("hideLayer", "Hide Layer", 0, 0, 1),
          E("render", "Render", ["Add over Layer", "Screen over Layer", "Light on Black", "Light with Alpha",
                                 "Light with Alpha over Layer"], 0)]
    presets = [
        {"id": "blade", "name": "Energy Blade (blue)", "set": {"coreType": 0, "coreSize": 12, "glowColor": "#1E7BFF"}},
        {"id": "red", "name": "Energy Blade (red, unstable)", "set": {"glowColor": "#FF1E1E", "distType": 1,
                                                                    "distAmount": 4, "flicker": 25,
                                                                    "coreFlicker": 15}},
        {"id": "neon", "name": "Neon Sign Outline", "set": {"coreType": 5, "coreSize": 5, "glowColor": "#FF2FA8",
                                                           "glowSpread": 28, "glowBias": 60, "hideLayer": 1,
                                                           "flicker": 6}},
        {"id": "electric", "name": "Electric Arc", "set": {"coreType": 1, "distType": 2, "distAmount": 26,
                                                          "coreSize": 3, "strands": 3, "glowColor": "#7FC8FF",
                                                          "distSpeed": 10, "flicker": 35, "glowSpread": 30}},
        {"id": "fire", "name": "Fire Line", "set": {"coreType": 6, "distType": 3, "distAmount": 30,
                                                   "glowColor": "#FF6A10", "hotness": 140, "glowSpread": 50,
                                                   "coreSize": 4, "distSpeed": 6}},
        {"id": "portal", "name": "Portal Ring", "set": {"coreType": 2, "shapeW": 600, "shapeH": 600, "distType": 1,
                                                       "distAmount": 10, "glowColor": "#FF9A1E", "colorMode": 2,
                                                       "hueCycles": 0, "glowSpread": 60, "coreSize": 6}},
        {"id": "rainbow", "name": "Rainbow Star", "set": {"coreType": 4, "colorMode": 2, "hueCycles": 2,
                                                         "hueSpeed": 3, "shapeW": 600, "shapeH": 600}},
        {"id": "write", "name": "Write-on Light Trail", "set": {"coreType": 1, "pointCount": 6, "endTrim": 35,
                                                               "taperStart": 0, "taperEnd": 140,
                                                               "glowColor": "#21FFC1"}},
        {"id": "frame", "name": "Glowing Frame", "set": {"coreType": 3, "shapeW": 1500, "shapeH": 820,
                                                        "cornerRadius": 40, "glowColor": "#B04BFF",
                                                        "endTrim": 30, "trimOffset": 0}},
    ]
    return fx("energy-beam", "VX Energy Beam", "Video Copilot Saber", "Light",
              "Energy beams and neon around a core: line, smooth or straight path through up to 8 points (open or "
              "closed), circle / arc, rounded rectangle, polygon / star, or the edges or body of this or another "
              "layer (jump-flooded distance field). Exact distance-based light with core size, softness, brightness "
              "and colour, inner glow and wide halo mixed by a bias, white-hot transition, ambient haze, solid / "
              "gradient / hue-cycle colour, start / end trim with a looping offset, taper, flow / electric (multi-"
              "strand) / fire distortion, flicker, soft roll-off, behind-layer occlusion and five render modes.",
              p, passes, presets=presets)


EFFECTS = [saber()]
