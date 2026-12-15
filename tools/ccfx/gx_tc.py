"""GX light and 3D design tools (independent counterparts of the Trapcode tools).

  GX Shine       volumetric rays: threshold / mask pre-process, 3-pass geometric zoom accumulation toward the
                 source point (4096 effective taps), shimmer (angular fractal modulation with loop), boost,
                 22 colourise palettes + custom 1/3/5 colour gradients on 7 base channels, 18 transfer modes.
  GX Starglow    8 one-sided exponential streaks (each 216 effective taps over 3 passes) with per-direction
                 length, boost and colour map A/B/C, threshold with soft knee, mask, shimmer, transfer modes.
  GX 3D Stroke   procedural paths (12 shapes incl. 8 custom points) as 3D strokes: start / end / offset /
                 loop, taper, bend, 3D transform, repeater with symmetric doubler, perspective camera, z clip
                 and fade, internal opacity and density boosts, analytic anti-aliasing.
  GX Horizon     infinite camera-locked background: equirectangular / cylindrical image map or a 5-stop
                 elevation gradient, own pan / tilt / roll / field of view, dither.
  GX Lux         volumetric point and spot light in fog: analytic in-scattering for the point light, a
                 48-step jittered march for the spot cone with fractal fog.
  GX Mir         fractal displaced surface ray-marched as a height field: shaded, flat, wireframe or points,
                 texture layer, mirror tiling, fog, own camera.
  GX Tao         3D tubes, ribbons and beads along parametric paths, depth-resolved per pixel, lit with a
                 studio environment, twist, taper, repetitions and a gradient along the path.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import streak_chain, radial_chain, gauss_hv
from gx_common import GL, fx, XFER, pal_params, pal_call, T_BN

CAT = "Light"
BASE_ON = ["Lightness", "Luminance", "Alpha", "Alpha Edges", "Red", "Green", "Blue"]

TC_FN = r"""
float tc_base(vec4 q_s, int q_m, vec2 uv, float q_edge) {
    vec4 q_u = aurea_unpremultiply(q_s); vec3 q_e = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0));
    if (q_m == 0) return 0.5 * (max(q_e.r, max(q_e.g, q_e.b)) + min(q_e.r, min(q_e.g, q_e.b))) * q_s.a;
    if (q_m == 1) return dot(q_e, GX_Y) * q_s.a;
    if (q_m == 2) return q_s.a;
    if (q_m == 3) {
        vec2 q_t = aurea_px_to_uv(vec2(max(q_edge, 0.5)));
        float q_a = q_s.a;
        float q_n = min(min(texture(aurea_source, uv + vec2(q_t.x, 0.0)).a, texture(aurea_source, uv - vec2(q_t.x, 0.0)).a),
                        min(texture(aurea_source, uv + vec2(0.0, q_t.y)).a, texture(aurea_source, uv - vec2(0.0, q_t.y)).a));
        return clamp(q_a - q_n, 0.0, 1.0);
    }
    if (q_m == 4) return q_e.r * q_s.a;
    if (q_m == 5) return q_e.g * q_s.a;
    return q_e.b * q_s.a;
}
float tc_thr(float q_v, float q_t, float q_soft) {
    float q_k = max(q_soft, 0.002);
    return smoothstep(q_t - q_k, q_t + q_k, q_v);
}
"""


# ======================================================================== Shine
SH_EXTRACT = TC_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_px = gx_px(uv); vec2 q_c = aurea_layer_uv(sourcePoint) * aurea.layer.xy;
    float q_d = length(q_px - q_c);
    float q_k = 1.0;
    if (threshold > 0.0) {
        float q_v = tc_base(q_s, 0, uv, 1.0);
        q_k *= tc_thr(q_v, threshold / 255.0, 0.04);
    }
    if (useMask > 0.5) q_k *= 1.0 - smoothstep(maskRadius, maskRadius + max(maskFeather, 0.5), q_d);
    // shimmer: angular fractal pattern around the source point
    if (shimmerAmt > 0.0) {
        float q_an = atan(q_px.y - q_c.y, q_px.x - q_c.x);
        float q_ph = useLoop > 0.5 ? phase + 6.2831853 * float(int(revolutions + 0.5)) * fract(aurea.time.x * 0.1) : phase;
        vec2 q_r = vec2(cos(q_an), sin(q_an)) * max(detail, 0.1) * 0.25;
        float q_n = q_fbm(vec3(q_r, q_ph * 0.5), reduceFlicker > 0.5 ? 2 : 5, 0.55, 2.0);
        float q_w = max(1.0 + shimmerAmt * 0.01 * q_n * 1.8, 0.0);
        if (pointAffects > 0.5) q_w = mix(1.0, q_w, smoothstep(shimmerRadius * 0.5, shimmerRadius + 1.0, q_d));
        q_k *= q_w;
    }
    int q_b = int(baseOn + 0.5);
    vec3 q_col = q_s.rgb;
    if (q_b >= 2) q_col = vec3(tc_base(q_s, q_b, uv, edgeThickness));
    return vec4(q_col * q_k, q_s.a * q_k);
}
"""
SH_FINAL = TC_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_r = texture(rz, uv);
    float q_cov = clamp(dot(q_r.rgb, GX_Y), 0.0, 64.0);
    vec3 q_l = q_r.rgb * (1.0 + boostLight) + q_r.rgb * q_cov * boostLight * 2.0;
    int q_cz = int(colorize + 0.5);
    if (q_cz > 0) {
        float q_v = clamp(dot(q_tosrgb(min(q_l, vec3(1.0))), GX_Y), 0.0, 1.0);
        float q_i = max(gx_mx(q_l), 1e-5);
        q_l = """ + pal_call("q_v") + r""" * min(q_i * 3.0, 1.0) * max(q_i, 1.0);
    }
    float q_a = clamp(gx_mx(q_l), 0.0, 1.0);
    vec4 q_fx = vec4(q_l, q_a) * shineOpacity * 0.01;
    vec4 q_base = q_src * sourceOpacity * 0.01;
    return gx_xfer(q_base, q_fx, int(transferMode + 0.5));
}
"""


def shine():
    g = GL()
    g.add(SH_EXTRACT, "sx", 0.5)
    amount = "clamp(1.0 - exp(-rayLength * 0.22), 0.0, 0.985)"
    rz = radial_chain(g, "rz", "sx", "sourcePoint", amount, "zoom", 0.5, "1.2", taps=16)
    passes = g.final(SH_FINAL.replace("texture(rz, uv)", f"q_up({rz}, uv)"), [rz])
    p = [F("threshold", "Threshold", 0, 0, 255), B("useMask", "Use Mask", False),
         vis(F("maskRadius", "Mask Radius", 100, 0, 4000), "useMask", True),
         vis(F("maskFeather", "Mask Feather", 50, 0, 4000), "useMask", True),
         PT("sourcePoint", "Source Point", (0.5, 0.5)), F("rayLength", "Ray Length", 4, 0, 20),
         F("shimmerAmt", "Shimmer Amount", 100, 0, 1000), F("detail", "Shimmer Detail", 10, 0, 100),
         B("pointAffects", "Source Point Affects Shimmer", False), F("shimmerRadius", "Shimmer Radius", 50, 0, 4000),
         B("reduceFlicker", "Reduce Flickering", False), A("phase", "Shimmer Phase", 0, -3600, 3600),
         B("useLoop", "Use Loop", False), vis(I("revolutions", "Revolutions in Loop", 1, 1, 50), "useLoop", True),
         F("boostLight", "Boost Light", 0, 0, 10)]
    p += pal_params()
    p += [E("baseOn", "Base On", BASE_ON, 0), F("edgeThickness", "Edge Thickness", 1, 0.5, 20),
          F("sourceOpacity", "Source Opacity", 100, 0, 100), F("shineOpacity", "Shine Opacity", 100, 0, 100),
          E("transferMode", "Transfer Mode", XFER, 4)]
    presets = [
        {"id": "sun-rays", "name": "Sun Rays", "set": {"threshold": 180, "rayLength": 6, "colorize": 4 + 12}},
        {"id": "fire-text", "name": "Fire Rays", "set": {"colorize": 4, "rayLength": 5, "boostLight": 1.5}},
        {"id": "electric", "name": "Electric Rays", "set": {"colorize": 8, "rayLength": 7, "shimmerAmt": 250}},
        {"id": "deep-sea", "name": "Deep Sea", "set": {"colorize": 7, "rayLength": 5}},
        {"id": "heaven", "name": "Heavenly", "set": {"colorize": 11, "rayLength": 9, "boostLight": 1}},
        {"id": "edge-rays", "name": "Alpha Edge Rays", "set": {"baseOn": 3, "edgeThickness": 3, "colorize": 13}},
        {"id": "subtle", "name": "Subtle Glow Rays", "set": {"rayLength": 2, "shineOpacity": 60, "shimmerAmt": 40}},
        {"id": "radioactive", "name": "Radioactive", "set": {"colorize": 17, "rayLength": 8, "boostLight": 2}},
    ]
    return fx("shine", "GX Shine", "Trapcode Shine", CAT,
              "Volumetric light rays from a source point: threshold and circular mask pre-process, accumulation "
              "along rays with exact geometric steps, angular shimmer with a loopable phase, boost, colourise "
              "palettes on seven base channels and 18 transfer modes.",
              p, passes, presets=presets)


# ======================================================================== Starglow
DIRS = [("Up", (0, -1)), ("Down", (0, 1)), ("Left", (-1, 0)), ("Right", (1, 0)),
        ("Up Left", (-0.7071, -0.7071)), ("Up Right", (0.7071, -0.7071)), ("Down Left", (-0.7071, 0.7071)),
        ("Down Right", (0.7071, 0.7071))]
DKEY = ["up", "dn", "lf", "rt", "ul", "ur", "dl", "dr"]

SG_EXTRACT = TC_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    int q_ch = int(inputChannel + 0.5);
    float q_v = q_ch == 0 ? tc_base(q_s, 0, uv, 1.0) : q_ch == 1 ? tc_base(q_s, 1, uv, 1.0)
              : q_ch == 5 ? q_s.a : tc_base(q_s, q_ch + 1, uv, 1.0);
    float q_k = tc_thr(q_v, threshold / 255.0, thresholdSoft / 255.0 + 0.002);
    vec2 q_px = gx_px(uv);
    if (useMask > 0.5) q_k *= 1.0 - smoothstep(maskRadius, maskRadius + max(maskFeather, 0.5), length(q_px - aurea_layer_uv(maskPos) * aurea.layer.xy));
    if (shimmerAmt > 0.0) {
        float q_ph = useLoop > 0.5 ? phase + 6.2831853 * float(int(revolutions + 0.5)) * fract(aurea.time.x * 0.1) : phase;
        float q_n = q_fbm(vec3(q_px * max(detail, 0.1) * 0.004, q_ph * 0.5), 4, 0.55, 2.0);
        q_k *= max(1.0 + shimmerAmt * 0.01 * q_n * 1.6, 0.0);
    }
    vec3 q_c = q_s.rgb * q_k;
    return vec4(q_c, dot(q_c, GX_Y));
}
"""


def starglow():
    g = GL()
    g.add(SG_EXTRACT, "se", 0.5)
    outs, norms = [], []
    for k, (key, (nm, d)) in enumerate(zip(DKEY, DIRS)):
        ln = f"(streakLength * {key}Len * 7.0 * aurea.layer.x / 1920.0 + 1.0)"
        t, nrm = streak_chain(g, f"s{k}", "se", f"vec2({d[0]}, {d[1]})", ln, 0.25,
                              active=f"{key}Len > 0.0", decay="vec3(3.2)")
        outs.append(t)
        norms.append(nrm)
    body = ""
    cm = ["", "B", "C"]
    for k, key in enumerate(DKEY):
        body += f"""
    if ({key}Len > 0.0) {{
        vec4 q_s{k} = q_up({outs[k]}, uv) * {norms[k]} * 0.035;
        float q_v{k} = q_s{k}.a;
        int q_m{k} = int({key}Col + 0.5);
        vec3 q_c{k} = q_m{k} == 0 ? {pal_call(f'clamp(q_v{k} * 1.5, 0.0, 1.0)', 'A', False)}
                    : q_m{k} == 1 ? {pal_call(f'clamp(q_v{k} * 1.5, 0.0, 1.0)', 'B', False)}
                    : {pal_call(f'clamp(q_v{k} * 1.5, 0.0, 1.0)', 'C', False)};
        int q_z{k} = q_m{k} == 0 ? int(Acolorize + 0.5) : q_m{k} == 1 ? int(Bcolorize + 0.5) : int(Ccolorize + 0.5);
        q_acc += (q_z{k} == 0 ? q_s{k}.rgb : q_c{k} * q_v{k}) * (1.0 + {key}Boost);
    }}"""
    final = TC_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_acc = vec3(0.0);
{body}
    q_acc *= (1.0 + boostLight);
    q_acc = q_acc / (1.0 + 0.12 * gx_mx(q_acc));
    float q_a = clamp(gx_mx(q_acc), 0.0, 1.0);
    vec4 q_fx = vec4(q_acc, q_a) * starglowOpacity * 0.01;
    return gx_xfer(q_src * sourceOpacity * 0.01, q_fx, int(transferMode + 0.5));
}}
"""
    passes = g.final(final, outs)
    p = [E("inputChannel", "Input Channel", ["Lightness", "Luminance", "Red", "Green", "Blue", "Alpha"], 0),
         F("threshold", "Threshold", 160, 0, 255), F("thresholdSoft", "Threshold Soft", 10, 0, 100),
         B("useMask", "Use Mask", False)]
    p += visall([F("maskRadius", "Mask Radius", 100, 0, 4000), F("maskFeather", "Mask Feather", 50, 0, 4000),
                 PT("maskPos", "Mask Position")], "useMask", True)
    p += [F("streakLength", "Streak Length", 20, 0, 300), F("boostLight", "Boost Light", 0, 0, 10)]
    defcol = [0, 0, 1, 1, 2, 2, 2, 2]
    for k, (key, (nm, d)) in enumerate(zip(DKEY, DIRS)):
        p += [F(f"{key}Len", f"{nm} Length", 1, 0, 10), F(f"{key}Boost", f"{nm} Boost", 0, 0, 10),
              E(f"{key}Col", f"{nm} Color", ["Colormap A", "Colormap B", "Colormap C"], defcol[k])]
    p += pal_params("A", "Colormap A ", 1, five=False)
    p += pal_params("B", "Colormap B ", 1, five=False)
    p += pal_params("C", "Colormap C ", 1, five=False)
    p += [F("shimmerAmt", "Shimmer Amount", 0, 0, 1000), F("detail", "Shimmer Detail", 10, 0, 100),
          A("phase", "Shimmer Phase", 0, -3600, 3600), B("useLoop", "Use Loop", False),
          vis(I("revolutions", "Revolutions in Loop", 1, 1, 50), "useLoop", True),
          F("sourceOpacity", "Source Opacity", 100, 0, 100), F("starglowOpacity", "Starglow Opacity", 100, 0, 100),
          E("transferMode", "Transfer Mode", XFER, 4)]
    # defaults for colour maps: A white-yellow, B blue, C warm
    for q in p:
        if q["id"] == "Apc0": q["default"] = "#FFFFFF"
        if q["id"] == "Apc2": q["default"] = "#FFF0B0"
        if q["id"] == "Apc4": q["default"] = "#FFB040"
        if q["id"] == "Bpc0": q["default"] = "#FFFFFF"
        if q["id"] == "Bpc2": q["default"] = "#9ACBFF"
        if q["id"] == "Bpc4": q["default"] = "#2A5AE6"
        if q["id"] == "Cpc0": q["default"] = "#FFFFFF"
        if q["id"] == "Cpc2": q["default"] = "#FFC8E8"
        if q["id"] == "Cpc4": q["default"] = "#C24AA8"
        if q["id"] in ("Acolorize", "Bcolorize", "Ccolorize"):
            q["default"] = 2
    presets = [
        {"id": "warm-star", "name": "Warm Star", "set": {"Acolorize": 4, "Bcolorize": 4, "Ccolorize": 21 + 4}},
        {"id": "cross", "name": "Cross Only", "set": {"ulLen": 0, "urLen": 0, "dlLen": 0, "drLen": 0}},
        {"id": "x-star", "name": "X Star", "set": {"upLen": 0, "dnLen": 0, "lfLen": 0, "rtLen": 0}},
        {"id": "horizontal", "name": "Horizontal Streak", "set": {"upLen": 0, "dnLen": 0, "ulLen": 0, "urLen": 0,
                                                                   "dlLen": 0, "drLen": 0, "lfLen": 3, "rtLen": 3,
                                                                   "Bcolorize": 7}},
        {"id": "electric", "name": "Electric", "set": {"Acolorize": 8, "Bcolorize": 8, "Ccolorize": 9, "boostLight": 1}},
        {"id": "romance", "name": "Romance", "set": {"Acolorize": 12, "Bcolorize": 12, "Ccolorize": 13}},
        {"id": "long-glint", "name": "Long Glint", "set": {"streakLength": 60, "threshold": 200}},
        {"id": "shimmer", "name": "Shimmering", "set": {"shimmerAmt": 300, "detail": 20}},
    ]
    return fx("starglow", "GX Starglow", "Trapcode Starglow", CAT,
              "Star-shaped glints: eight one-sided exponential streaks with their own length, boost and colour map, "
              "a soft-knee threshold on the chosen channel, a circular mask, shimmer and transfer modes.",
              p, passes, presets=presets)


# ======================================================================== 3D Stroke
SHAPES = ["Circle", "Ellipse", "Rectangle", "Rounded Rectangle", "Polygon", "Star", "Spiral", "Sine Wave",
          "Infinity", "Line", "Heart", "Custom Points"]

ST = TC_FN + r"""
const int ST_N = 72;
const float ST_PI = 3.14159265;
bool st_closed(int q_sh) { return !(q_sh == 6 || q_sh == 7 || q_sh == 9 || (q_sh == 11 && customClosed < 0.5)); }
vec2 st_cp(int q_i) {
    vec2 q_p[8] = vec2[8](cp1, cp2, cp3, cp4, cp5, cp6, cp7, cp8);
    int q_n = clamp(int(customCount + 0.5), 2, 8);
    bool q_cl = customClosed > 0.5;
    q_i = q_cl ? (q_i % q_n + q_n) % q_n : clamp(q_i, 0, q_n - 1);
    return (aurea_layer_uv(q_p[q_i]) - aurea_layer_uv(position)) * aurea.layer.xy;
}
// Point on the base path, layer px relative to the shape centre (y down).
vec2 st_path(float q_s, int q_sh) {
    float q_W = shapeW * aurea.layer.x / 1920.0; float q_H = shapeH * aurea.layer.x / 1920.0;
    float q_a = q_s * 2.0 * ST_PI + pathPhase;
    if (q_sh == 0) return vec2(cos(q_a), sin(q_a)) * q_W * 0.5;
    if (q_sh == 1) return vec2(cos(q_a) * q_W, sin(q_a) * q_H) * 0.5;
    if (q_sh == 2 || q_sh == 3) {
        float q_r = q_sh == 3 ? min(cornerRadius * aurea.layer.x / 1920.0, min(q_W, q_H) * 0.5) : 0.0;
        float q_w = q_W - 2.0 * q_r; float q_h = q_H - 2.0 * q_r; float q_arc = 0.5 * ST_PI * q_r;
        float q_L = 2.0 * (q_w + q_h) + 4.0 * q_arc;
        float q_d = fract(q_s) * q_L;
        vec2 q_c[4] = vec2[4](vec2(q_w, -q_h) * 0.5, vec2(q_w, q_h) * 0.5, vec2(-q_w, q_h) * 0.5, vec2(-q_w, -q_h) * 0.5);
        float q_seg[4] = float[4](q_h, q_w, q_h, q_w);
        vec2 q_dir[4] = vec2[4](vec2(0.0, 1.0), vec2(-1.0, 0.0), vec2(0.0, -1.0), vec2(1.0, 0.0));
        vec2 q_st[4] = vec2[4](vec2(q_W * 0.5, -q_h * 0.5), vec2(q_w * 0.5, q_H * 0.5), vec2(-q_W * 0.5, q_h * 0.5), vec2(-q_w * 0.5, -q_H * 0.5));
        for (int q_k = 0; q_k < 4; ++q_k) {
            if (q_d <= q_seg[q_k]) return q_st[q_k] + q_dir[q_k] * q_d;
            q_d -= q_seg[q_k];
            if (q_d <= q_arc) { float q_t = q_d / max(q_r, 1e-4); float q_b0 = float(q_k) * 0.5 * ST_PI;
                return q_c[q_k] + vec2(cos(q_b0 + q_t), sin(q_b0 + q_t)) * q_r; }
            q_d -= q_arc;
        }
        return q_st[0];
    }
    if (q_sh == 4 || q_sh == 5) {
        int q_n = max(int(sides + 0.5), 3) * (q_sh == 5 ? 2 : 1);
        float q_x = fract(q_s) * float(q_n); int q_i = int(floor(q_x)); float q_f = q_x - float(q_i);
        float q_a0 = float(q_i) / float(q_n) * 2.0 * ST_PI - 0.5 * ST_PI + pathPhase;
        float q_a1 = float(q_i + 1) / float(q_n) * 2.0 * ST_PI - 0.5 * ST_PI + pathPhase;
        float q_r0 = (q_sh == 5 && (q_i % 2) == 1) ? innerRatio : 1.0;
        float q_r1 = (q_sh == 5 && ((q_i + 1) % 2) == 1) ? innerRatio : 1.0;
        return mix(vec2(cos(q_a0), sin(q_a0)) * q_r0, vec2(cos(q_a1), sin(q_a1)) * q_r1, q_f) * q_W * 0.5;
    }
    if (q_sh == 6) { float q_r = q_s * q_W * 0.5; float q_t = q_s * turns * 2.0 * ST_PI + pathPhase; return vec2(cos(q_t), sin(q_t)) * q_r; }
    if (q_sh == 7) return vec2((q_s - 0.5) * q_W, sin(q_s * cycles * 2.0 * ST_PI + pathPhase) * q_H * 0.5);
    if (q_sh == 8) { float q_d = 1.0 + sin(q_a) * sin(q_a); return vec2(cos(q_a), sin(q_a) * cos(q_a)) / q_d * q_W * 0.5; }
    if (q_sh == 9) return vec2((q_s - 0.5) * q_W, 0.0);
    if (q_sh == 10) { float q_t = q_a; return vec2(16.0 * pow(sin(q_t), 3.0), -(13.0 * cos(q_t) - 5.0 * cos(2.0 * q_t) - 2.0 * cos(3.0 * q_t) - cos(4.0 * q_t))) / 34.0 * q_W; }
    // custom points: Catmull-Rom through the points
    int q_n = clamp(int(customCount + 0.5), 2, 8);
    bool q_cl = customClosed > 0.5;
    float q_x = fract(q_s) * float(q_cl ? q_n : q_n - 1);
    if (!q_cl && q_s >= 1.0) q_x = float(q_n - 1);
    int q_i = min(int(floor(q_x)), q_cl ? q_n - 1 : q_n - 2); float q_t = q_x - float(q_i);
    vec2 q_p0 = st_cp(q_i - 1); vec2 q_p1 = st_cp(q_i); vec2 q_p2 = st_cp(q_i + 1); vec2 q_p3 = st_cp(q_i + 2);
    if (smoothPath < 0.5) return mix(q_p1, q_p2, q_t);
    float q_t2 = q_t * q_t; float q_t3 = q_t2 * q_t;
    return 0.5 * (2.0 * q_p1 + (q_p2 - q_p0) * q_t + (2.0 * q_p0 - 5.0 * q_p1 + 4.0 * q_p2 - q_p3) * q_t2 + (3.0 * q_p1 - q_p0 - 3.0 * q_p2 + q_p3) * q_t3);
}
mat3 st_rot(vec3 q_r) {
    float q_cx = cos(q_r.x), q_sx = sin(q_r.x), q_cy = cos(q_r.y), q_sy = sin(q_r.y), q_cz = cos(q_r.z), q_sz = sin(q_r.z);
    mat3 q_x = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_y = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_z = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_z * q_y * q_x;
}
// Object point -> camera space (px), with bend, instance and global transforms. The matrices are set once
// per pixel (st_*) so the inner loop is a few multiply-adds.
mat3 st_RI; float st_SI; vec3 st_DI; mat3 st_RG; vec3 st_TG; mat3 st_RC;
void st_setup() {
    st_RG = st_rot(vec3(rotX, rotY, rotZ)); st_RC = st_rot(vec3(camRotX, camRotY, camRotZ));
    st_TG = vec3((aurea_layer_uv(position) - 0.5) * aurea.layer.xy, zPos * aurea.layer.x / 1920.0);
}
void st_inst(int q_inst, float q_sign) {
    float q_i = float(q_inst) * q_sign;
    bool q_on = repeaterOn > 0.5 && q_inst > 0;
    st_SI = q_on ? pow(max(repScale * 0.01, 0.01), float(q_inst)) : 1.0;
    st_RI = q_on ? st_rot(vec3(repRotX, repRotY, repRotZ) * q_i) : mat3(1.0);
    st_DI = q_on ? vec3(repDispX, repDispY, repDispZ) * q_i * aurea.layer.x / 1920.0 : vec3(0.0);
}
vec3 st_xf(vec2 q_p) {
    vec3 q_v = vec3(q_p, 0.0);
    if (abs(bend) > 1e-3) {
        vec2 q_ax = vec2(cos(bendAxis), sin(bendAxis));
        float q_u = dot(q_p, q_ax); float q_w = dot(q_p, vec2(-q_ax.y, q_ax.x));
        float q_W = max(shapeW * aurea.layer.x / 1920.0, 1.0);
        float q_R = q_W / max(abs(bend) * 0.6, 1e-3) * sign(bend);
        float q_off = bendCenter > 0.5 ? 0.0 : q_W * 0.5;
        float q_an = (q_u + q_off) / q_R;
        float q_un = q_R * sin(q_an) - q_off; float q_z = q_R * (1.0 - cos(q_an));
        q_v = vec3(q_ax * q_un + vec2(-q_ax.y, q_ax.x) * q_w, q_z);
    }
    q_v = st_RI * (q_v * st_SI) + st_DI;
    q_v = rotOrder < 0.5 ? st_RG * q_v + st_TG : st_RG * (q_v + st_TG);
    return st_RC * q_v;
}
// camera space -> screen px (layer), perspective scale in w
vec3 st_proj(vec3 q_v) {
    float q_f = camZoom * aurea.layer.x / 1920.0;
    float q_d = q_f + q_v.z;
    float q_s = q_f / max(q_d, 1e-3);
    return vec3(q_v.xy * q_s + aurea.layer.xy * 0.5, q_d < 1.0 ? -1.0 : q_s);
}
float st_taper(float q_u) {
    if (taperOn < 0.5) return 1.0;
    float q_a = clamp(q_u / 0.5, 0.0, 1.0); float q_b = clamp((1.0 - q_u) / 0.5, 0.0, 1.0);
    float q_ts = mix(startThick * 0.01, 1.0, pow(q_a, max(startShape, 0.05)));
    float q_te = mix(endThick * 0.01, 1.0, pow(q_b, max(endShape, 0.05)));
    return q_u < 0.5 ? q_ts : q_te;
}
float st_wrap(float q_s, bool q_cl) { return q_cl || loopOn > 0.5 ? fract(q_s) : clamp(q_s, 0.0, 1.0); }
vec4 st_enc(vec2 q_v) { vec2 q_h = floor(q_v * 128.0) / 128.0; return vec4(q_h, (q_v - q_h) * 128.0); }
vec2 st_dec(vec4 q_e) { return q_e.xy + q_e.zw / 128.0; }
int st_ni() { return repeaterOn > 0.5 ? clamp(int(instances + 0.5), 1, 10) : 1; }
int st_ns() { return repeaterOn > 0.5 && doubler > 0.5 ? 2 : 1; }
bool st_active(int q_side, int q_in) { return q_side < st_ns() && q_in < st_ni() && !(q_side == 1 && q_in == 0); }
// Vertex j of instance (side, in): screen px, radius px, visibility (0 = no segment ends here).
void st_vertex(int q_j, out vec2 q_xy, out float q_r, out float q_vis) {
    int q_sh = int(pathShape + 0.5); bool q_cl = st_closed(q_sh);
    float q_a = min(startP, endP) * 0.01; float q_b = max(startP, endP) * 0.01;
    float q_u = float(q_j) / float(ST_N);
    float q_s = q_a + (q_b - q_a) * q_u + offsetP * 0.01;
    q_vis = 1.0;
    if (loopOn < 0.5 && !q_cl && (q_s < -1e-4 || q_s > 1.0001)) q_vis = 0.0;
    vec3 q_p = st_proj(st_xf(st_path(st_wrap(q_s, q_cl), q_sh)));
    q_xy = q_p.xy;
    if (q_p.z < 0.0) { q_vis = 0.0; q_p.z = 1.0; }
    float q_k = aurea.layer.x / 1920.0;
    q_r = 0.5 * thickness * q_k * st_taper(q_u) * q_p.z * st_SI;
    float q_z = camZoom * q_k * (1.0 / max(q_p.z, 1e-4) - 1.0);
    q_vis *= step(zClipFront * q_k, q_z) * step(q_z, zClipBack * q_k);
    q_vis *= smoothstep(zClipFront * q_k, (zClipFront + startFade) * q_k + 1e-3, q_z);
}
"""

ST_PRE = ST + r"""
// Pre-pass: one texel per vertex (row 2k: position hi/lo, row 2k+1: radius, visibility), column N+1: bbox.
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    int q_j = q_t.x; int q_k = q_t.y / 2; int q_f = q_t.y - q_k * 2;
    if (q_k >= 20 || q_j > ST_N + 1) return vec4(0.0);
    int q_side = q_k / 10; int q_in = q_k - q_side * 10;
    if (!st_active(q_side, q_in)) return vec4(0.0);
    st_setup(); st_inst(q_in, q_side == 0 ? 1.0 : -1.0);
    vec2 q_xy; float q_r; float q_vis;
    if (q_j == ST_N + 1) {
        vec2 q_mn = vec2(1e9); vec2 q_mx = vec2(-1e9);
        for (int q_i = 0; q_i <= ST_N; ++q_i) {
            st_vertex(q_i, q_xy, q_r, q_vis);
            if (q_vis <= 0.0) continue;
            q_mn = min(q_mn, q_xy - q_r); q_mx = max(q_mx, q_xy + q_r);
        }
        return vec4(q_mn, q_mx) / aurea.layer.x;
    }
    st_vertex(q_j, q_xy, q_r, q_vis);
    if (q_f == 0) return st_enc(q_xy / aurea.layer.x);
    return vec4(q_r / aurea.layer.x, q_vis, 0.0, 1.0);
}
"""

ST_MAIN = ST + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_px = gx_px(uv) / aurea.layer.x;   // layer-width units, like the pre-pass
    float q_aa = 0.75 / max(aurea.layer.z, 1e-3) / aurea.layer.x;
    float q_fe = 1.0 - feather * 0.01;
    float q_A = 0.0; float q_dens = 0.0;
    for (int q_k = 0; q_k < 20; ++q_k) {
        int q_side = q_k / 10; int q_in = q_k - q_side * 10;
        if (!st_active(q_side, q_in)) continue;
        vec4 q_bb = texelFetch(sv, ivec2(ST_N + 1, q_k * 2), 0);
        if (any(lessThan(q_px, q_bb.xy - q_aa * 2.0)) || any(greaterThan(q_px, q_bb.zw + q_aa * 2.0))) continue;
        float q_iop = pow(repOpacity * 0.01, float(q_in));
        float q_cov = 0.0; float q_sum = 0.0; float q_arc = 0.0;
        vec2 q_p0 = st_dec(texelFetch(sv, ivec2(0, q_k * 2), 0));
        vec4 q_a0 = texelFetch(sv, ivec2(0, q_k * 2 + 1), 0);
        for (int q_j = 1; q_j <= ST_N; ++q_j) {
            vec2 q_p1 = st_dec(texelFetch(sv, ivec2(q_j, q_k * 2), 0));
            vec4 q_a1 = texelFetch(sv, ivec2(q_j, q_k * 2 + 1), 0);
            vec2 q_e = q_p1 - q_p0; float q_l2 = max(dot(q_e, q_e), 1e-12);
            if (q_a0.y > 0.0 && q_a1.y > 0.0) {
                float q_h = clamp(dot(q_px - q_p0, q_e) / q_l2, 0.0, 1.0);
                float q_d = length(q_px - q_p0 - q_e * q_h);
                float q_r = mix(q_a0.x, q_a1.x, q_h);
                float q_c;
                if (adjustStep > 100.5) {
                    float q_sp = max(q_r * 2.0 * adjustStep * 0.01, 1e-4);
                    float q_pos = q_arc + sqrt(q_l2) * q_h;
                    float q_al = q_pos - floor(q_pos / q_sp + 0.5) * q_sp;
                    q_d = sqrt(q_d * q_d + q_al * q_al);
                }
                q_c = (1.0 - smoothstep(q_r * q_fe - q_aa, q_r + q_aa, q_d)) * mix(q_a0.y, q_a1.y, q_h);
                q_cov = max(q_cov, q_c); q_sum += q_c;
            }
            q_arc += sqrt(q_l2);
            q_p0 = q_p1; q_a0 = q_a1;
        }
        float q_io = internalOpacity * 0.01;
        float q_ic = mix(q_cov, 1.0 - exp(-q_sum * 0.6), 1.0 - q_io) * q_iop;
        q_dens += q_sum * q_iop;
        q_A = q_A + q_ic * (1.0 - q_A);
    }
    vec3 q_col = max(strokeColor.rgb, 0.0);
    q_col *= 1.0 + hiAlphaBoost * 0.01 * max(q_dens - 1.0, 0.0) * 0.3;
    float q_low = 1.0 - q_A;
    q_col = gx_sat(gx_hrot(q_col, lowHueRot / 360.0 * q_low), 1.0 + lowSatBoost * 0.01 * q_low);
    q_A *= opacity * 0.01;
    return gx_xfer(q_src, vec4(max(q_col, 0.0) * q_A, q_A), int(transferMode + 0.5));
}
"""


def _st_passes():
    g = GL()
    g.add(ST_PRE, "sv", 0.5)
    return g.final(ST_MAIN, ["sv"])


def stroke3d():
    p = [E("pathShape", "Path", SHAPES, 0), PT("position", "XY Position"),
         F("shapeW", "Path Width", 600, 1, 8000), F("shapeH", "Path Height", 400, 1, 8000),
         vis(F("cornerRadius", "Corner Radius", 60, 0, 2000), "pathShape", 3),
         F("sides", "Sides / Points", 5, 3, 32), F("innerRatio", "Star Inner Radius", 0.45, 0.01, 1),
         F("turns", "Spiral Turns", 4, 0.1, 40), F("cycles", "Wave Cycles", 3, 0.1, 40),
         A("pathPhase", "Path Phase", 0, -3600, 3600),
         I("customCount", "Custom Point Count", 4, 2, 8), B("customClosed", "Custom Closed", False),
         B("smoothPath", "Smooth Custom Path", True)]
    defs = [(0.3, 0.5), (0.45, 0.3), (0.6, 0.7), (0.75, 0.4), (0.8, 0.6), (0.6, 0.85), (0.4, 0.8), (0.25, 0.65)]
    p += [vis(PT(f"cp{i + 1}", f"Point {i + 1}", d), "pathShape", 11) for i, d in enumerate(defs)]
    p += [C("strokeColor", "Color", "#FFFFFF"), F("thickness", "Thickness", 10, 0, 500), F("feather", "Feather", 0, 0, 100),
          F("startP", "Start", 0, 0, 100), F("endP", "End", 100, 0, 100), F("offsetP", "Offset", 0, -1000, 1000),
          B("loopOn", "Loop", False),
          B("taperOn", "Taper Enable", False)]
    p += visall([F("startThick", "Start Thickness", 0, 0, 100), F("endThick", "End Thickness", 0, 0, 100),
                 F("startShape", "Taper Start Shape", 1, 0.05, 10), F("endShape", "Taper End Shape", 1, 0.05, 10)],
                "taperOn", True)
    p += [F("bend", "Bend", 0, -10, 10), A("bendAxis", "Bend Axis", 0), B("bendCenter", "Bend Around Center", False),
          F("zPos", "Z Position", 0, -10000, 10000), A("rotX", "X Rotation", 0, -3600, 3600),
          A("rotY", "Y Rotation", 0, -3600, 3600), A("rotZ", "Z Rotation", 0, -3600, 3600),
          E("rotOrder", "Order", ["Rotate Translate", "Translate Rotate"], 0),
          B("repeaterOn", "Repeater Enable", False)]
    p += visall([B("doubler", "Symmetric Doubler", False), I("instances", "Instances", 3, 1, 10),
                 F("repOpacity", "Repeater Opacity", 100, 0, 100), F("repScale", "Repeater Scale", 100, 1, 300),
                 F("repDispX", "X Displace", 0, -2000, 2000), F("repDispY", "Y Displace", 0, -2000, 2000),
                 F("repDispZ", "Z Displace", 30, -2000, 2000), A("repRotX", "X Rotate", 0, -3600, 3600),
                 A("repRotY", "Y Rotate", 0, -3600, 3600), A("repRotZ", "Z Rotate", 0, -3600, 3600)],
                "repeaterOn", True)
    p += [F("adjustStep", "Adjust Step", 100, 1, 2000), F("internalOpacity", "Internal Opacity", 100, 0, 100),
          F("lowSatBoost", "Low Alpha Sat Boost", 0, -100, 100), F("lowHueRot", "Low Alpha Hue Rotation", 0, -180, 180),
          F("hiAlphaBoost", "Hi Alpha Bright Boost", 0, 0, 100),
          F("camZoom", "Camera Zoom", 2000, 50, 20000), A("camRotX", "Camera X Rotation", 0, -3600, 3600),
          A("camRotY", "Camera Y Rotation", 0, -3600, 3600), A("camRotZ", "Camera Z Rotation", 0, -3600, 3600),
          F("zClipFront", "Z Clip Front", -1900, -10000, 10000), F("zClipBack", "Z Clip Back", 10000, -10000, 100000),
          F("startFade", "Start Fade", 0, 0, 5000),
          F("opacity", "Opacity", 100, 0, 100), E("transferMode", "Transfer Mode", XFER, 1)]
    for q in p:
        if q["id"] == "zClipFront":
            q["default"] = -1900
    presets = [
        {"id": "ring-repeat", "name": "Ring Tunnel", "set": {"repeaterOn": True, "instances": 8, "repDispZ": 250,
                                                             "repOpacity": 85, "rotX": 30}},
        {"id": "dotted-circle", "name": "Dotted Circle", "set": {"adjustStep": 400, "thickness": 14}},
        {"id": "star-draw", "name": "Star Draw-On", "set": {"pathShape": 5, "endP": 60, "taperOn": True}},
        {"id": "spiral", "name": "Spiral Taper", "set": {"pathShape": 6, "taperOn": True, "startThick": 0,
                                                        "endThick": 100, "thickness": 20}},
        {"id": "wave-ribbon", "name": "Wave Ribbons", "set": {"pathShape": 7, "repeaterOn": True, "instances": 6,
                                                              "repDispY": 30, "repOpacity": 80, "rotY": 35}},
        {"id": "heart", "name": "Heart", "set": {"pathShape": 10, "strokeColor": "#FF4A6A", "thickness": 16}},
        {"id": "infinity-orbit", "name": "Infinity Orbit", "set": {"pathShape": 8, "rotX": 60, "taperOn": True}},
        {"id": "bent-line", "name": "Bent Lines", "set": {"pathShape": 9, "bend": 3, "repeaterOn": True,
                                                          "doubler": True, "instances": 5, "repDispZ": 60}},
    ]
    return fx("stroke-3d", "GX 3D Stroke", "Trapcode 3D Stroke", "Generate",
              "Procedural paths drawn as 3D strokes: 12 path shapes including eight custom points with smoothing, "
              "start / end / offset / loop, taper, bend, 3D rotation and position, a repeater with symmetric doubler, "
              "perspective camera with z clip and fade, adjust step beads, internal opacity and transfer modes.",
              p, _st_passes(), presets=presets)


# ======================================================================== shared camera
CAM = r"""
mat3 tc_rot(vec3 q_r) {
    float q_cx = cos(q_r.x), q_sx = sin(q_r.x), q_cy = cos(q_r.y), q_sy = sin(q_r.y), q_cz = cos(q_r.z), q_sz = sin(q_r.z);
    mat3 q_x = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_y = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_z = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_z * q_y * q_x;
}
// Camera ray in layer px space: x right, y down, z into the screen; the image plane is z = 0, the eye at z = -f.
void tc_ray(vec2 uv, float q_f, out vec3 q_o, out vec3 q_d) {
    vec2 q_p = gx_px(uv) - aurea.layer.xy * 0.5;
    q_o = vec3(0.0, 0.0, -q_f);
    q_d = normalize(vec3(q_p, q_f));
}
"""


# ======================================================================== Horizon
HZ = CAM + r"""
vec3 hz_grad(float q_el) {
    float q_p[5] = float[5](gp0, gp1, gp2, gp3, gp4);
    vec3 q_c[5] = vec3[5](gc0.rgb, gc1.rgb, gc2.rgb, gc3.rgb, gc4.rgb);
    if (q_el <= q_p[0]) return q_c[0];
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_el <= q_p[q_i + 1]) {
            float q_t = clamp((q_el - q_p[q_i]) / max(q_p[q_i + 1] - q_p[q_i], 1e-3), 0.0, 1.0);
            q_t = mix(q_t, q_t * q_t * (3.0 - 2.0 * q_t), gradSmooth);
            return mix(q_c[q_i], q_c[q_i + 1], q_t);
        }
    }
    return q_c[4];
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_f = 0.5 * aurea.layer.x / tan(clamp(fov, 1.0, 175.0) * 0.5 * 0.0174533);
    vec3 q_o; vec3 q_d; tc_ray(uv, q_f, q_o, q_d);
    q_d = tc_rot(vec3(-tilt, pan, roll)) * q_d;
    float q_lon = atan(q_d.x, q_d.z);
    float q_lat = asin(clamp(-q_d.y, -1.0, 1.0)) + horizonOffset * 0.0174533;
    vec3 q_col = vec3(0.0); float q_a = 1.0;
    int q_m = int(mapType + 0.5);
    vec3 q_g = hz_grad(q_lat / 0.0174533);
    vec3 q_img = q_g;
    if (q_m != 1 && imageMap_connected) {
        float q_u = q_lon / 6.2831853 * max(float(int(repeatX + 0.5)), 1.0) + imgOffsetX / 360.0;
        float q_v;
        if (int(projection + 0.5) == 0) q_v = 0.5 - q_lat / 3.14159265 + imgOffsetY / 180.0;
        else q_v = 0.5 - tan(clamp(q_lat, -1.5, 1.5)) * 0.5 / max(cylHeight, 0.05) + imgOffsetY / 180.0;
        if (flipX > 0.5) q_u = -q_u;
        vec4 q_t = textureLod(imageMap, vec2(fract(q_u), clamp(q_v, 0.0, 1.0)), 0.0);
        q_img = aurea_unpremultiply(q_t).rgb;
        if (int(projection + 0.5) == 1 && (q_v < 0.0 || q_v > 1.0)) q_img = q_g;
    }
    if (q_m == 0) q_col = imageMap_connected ? q_img : q_g;
    else if (q_m == 1) q_col = q_g;
    else q_col = mix(q_img, q_img * q_g * 2.0, gradMix);
    q_col *= exp2(exposure);
    if (dither > 0.0) {
        vec3 q_e = q_tosrgb(max(q_col, 0.0)) + (textureLod(bnTex, gl_FragCoord.xy / 128.0, 0.0).r - 0.5) * dither / 255.0;
        q_col = q_tolin(max(q_e, 0.0));
    }
    vec4 q_fx = vec4(q_col, 1.0) * opacity * 0.01;
    return gx_xfer(q_src, q_fx, int(transferMode + 0.5));
}
"""


def horizon():
    p = [E("mapType", "Map Type", ["Image", "Gradient", "Image + Gradient"], 1), LI("imageMap", "Image Map"),
         E("projection", "Projection", ["Spherical", "Cylindrical"], 0),
         vis(F("cylHeight", "Cylinder Height", 1, 0.05, 10), "projection", 1),
         I("repeatX", "Repeat X", 1, 1, 16), F("imgOffsetX", "Image Offset X", 0, -360, 360),
         F("imgOffsetY", "Image Offset Y", 0, -180, 180), B("flipX", "Flip X", False),
         F("gradMix", "Gradient Tint Amount", 0.5, 0, 1)]
    stops = [(-90, "#141414"), (-5, "#4A4036"), (0, "#F2C28A"), (20, "#6A9AD9"), (90, "#0E2A66")]
    for i, (pos, col) in enumerate(stops):
        p += [C(f"gc{i}", f"Color {i + 1}", col), F(f"gp{i}", f"Position {i + 1}", pos, -90, 90)]
    p += [F("gradSmooth", "Gradient Smoothness", 1, 0, 1), F("horizonOffset", "Horizon Offset", 0, -90, 90),
          A("pan", "Pan", 0, -3600, 3600), A("tilt", "Tilt", 0, -90, 90), A("roll", "Roll", 0, -180, 180),
          F("fov", "Field of View", 60, 1, 175), F("exposure", "Exposure", 0, -5, 5), F("dither", "Dither", 1, 0, 8),
          F("opacity", "Opacity", 100, 0, 100), E("transferMode", "Transfer Mode", XFER, 1)]
    presets = [{"id": "dusk", "name": "Dusk", "set": {"gc2": "#FF8A4A", "gc3": "#7A5AA8", "gc4": "#120A2A"}},
               {"id": "noon", "name": "Clear Noon", "set": {"gc2": "#DAEAFF", "gc3": "#7AB2FF", "gc4": "#2A62D9"}},
               {"id": "night", "name": "Night", "set": {"gc1": "#05070A", "gc2": "#1A2A3A", "gc3": "#0A1222",
                                                         "gc4": "#020308", "exposure": -0.5}},
               {"id": "studio", "name": "Studio Sweep", "set": {"gc0": "#1A1A1A", "gc1": "#3A3A3A", "gc2": "#8A8A8A",
                                                                "gc3": "#4A4A4A", "gc4": "#121212"}},
               {"id": "look-up", "name": "Looking Up", "set": {"tilt": 35}}]
    return fx("horizon", "GX Horizon", "Trapcode Horizon", "Generate",
              "Infinite background that turns with the view: an equirectangular or cylindrical image map, a five-stop "
              "elevation gradient or both, with pan, tilt, roll, field of view, horizon offset, repeat, exposure and "
              "blue-noise dither.",
              p, GL().final(HZ), textures=dict(T_BN), presets=presets)


# ======================================================================== Lux
LX = CAM + r"""
float lx_fog(vec3 q_p) {
    if (fogNoise <= 0.0) return 1.0;
    float q_n = q_fbm(q_p / max(noiseScale * aurea.layer.x / 1920.0, 1.0) * 0.01 + vec3(0.0, 0.0, aurea.time.x * noiseSpeed * 0.2), 4, 0.5, 2.0);
    return max(1.0 + fogNoise * 0.01 * q_n * 2.0, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    float q_f = 1500.0 * q_k;
    vec3 q_o; vec3 q_d; tc_ray(uv, q_f, q_o, q_d);
    vec3 q_L = vec3((aurea_layer_uv(lightPos) - 0.5) * aurea.layer.xy, lightZ * q_k);
    float q_t0 = 0.0; float q_t1 = (q_f + depthRange * q_k) / max(q_d.z, 1e-3);
    vec3 q_lc = max(lightColor.rgb, 0.0) * intensity * 0.01;
    float q_sc = scattering * 0.01;
    float q_R = max(falloffRadius * q_k, 1.0);
    vec3 q_acc = vec3(0.0);
    if (int(lightType + 0.5) == 0) {
        // point light: closed-form in-scattering of 1 / (1 + (r/R)^2) along the ray
        float q_tc = dot(q_L - q_o, q_d);
        float q_h2 = max(dot(q_L - q_o, q_L - q_o) - q_tc * q_tc, 1e-4);
        float q_hR = sqrt(q_h2 + q_R * q_R);
        float q_I = (atan((q_t1 - q_tc) / q_hR) - atan((q_t0 - q_tc) / q_hR)) * q_R * q_R / q_hR;
        float q_fn = lx_fog(q_o + q_d * q_tc);
        q_acc = q_lc * q_I / q_R * q_sc * q_fn * 0.8;
    } else {
        vec3 q_axis = tc_rot(vec3(spotTilt, spotPan, 0.0)) * vec3(0.0, 0.0, 1.0);
        float q_ca = cos(clamp(coneAngle, 1.0, 179.0) * 0.5 * 0.0174533);
        float q_cf = cos(clamp(coneAngle * (1.0 + coneFeather * 0.01), 1.0, 179.0) * 0.5 * 0.0174533);
        float q_j = q_jit0();
        float q_dt = (q_t1 - q_t0) / 48.0;
        for (int q_i = 0; q_i < 48; ++q_i) {
            vec3 q_p = q_o + q_d * (q_t0 + (float(q_i) + q_j) * q_dt);
            vec3 q_v = q_p - q_L; float q_r = length(q_v);
            float q_c = dot(q_v / max(q_r, 1e-3), q_axis);
            float q_cone = smoothstep(q_cf, q_ca, q_c);
            if (q_cone <= 0.0) continue;
            float q_att = 1.0 / (1.0 + (q_r * q_r) / (q_R * q_R));
            q_acc += q_lc * q_cone * q_att * lx_fog(q_p) * q_dt / q_R;
        }
        q_acc *= q_sc * 2.2;
    }
    // visible source
    if (showSource > 0.5) {
        vec3 q_s = st_proj3(q_L, q_f);
        float q_dd = length(gx_px(uv) - q_s.xy) / max(sourceSize * q_k * q_s.z, 0.5);
        q_acc += q_lc * exp(-q_dd * q_dd * 2.0) * 1.5 + q_lc * 0.04 / (1.0 + q_dd * q_dd);
    }
    float q_a = clamp(gx_mx(q_acc), 0.0, 1.0);
    vec4 q_fx = vec4(q_acc, q_a) * opacity * 0.01;
    return gx_xfer(q_src, q_fx, int(transferMode + 0.5));
}
"""
LX = LX.replace("vec4 aurea_main", r"""vec3 st_proj3(vec3 q_p, float q_f) { float q_s = q_f / max(q_f + q_p.z, 1e-3); return vec3(q_p.xy * q_s + aurea.layer.xy * 0.5, q_s); }
vec4 aurea_main""", 1)


def lux():
    p = [E("lightType", "Light Type", ["Point", "Spot"], 1), PT("lightPos", "Light Position", (0.5, 0.05)),
         F("lightZ", "Light Z", 300, -5000, 5000), C("lightColor", "Color", "#FFE8C8"),
         F("intensity", "Intensity", 100, 0, 2000),
         vis(A("spotPan", "Spot Pan", 0, -360, 360), "lightType", 1),
         vis(A("spotTilt", "Spot Tilt", -70, -360, 360), "lightType", 1),
         vis(F("coneAngle", "Cone Angle", 40, 1, 179), "lightType", 1),
         vis(F("coneFeather", "Cone Feather", 30, 0, 100), "lightType", 1),
         F("falloffRadius", "Falloff Radius", 1400, 1, 20000), F("scattering", "Scattering", 50, 0, 400),
         F("depthRange", "Depth Range", 3000, 100, 50000),
         F("fogNoise", "Fog Noise", 30, 0, 100), F("noiseScale", "Noise Scale", 100, 1, 2000),
         F("noiseSpeed", "Noise Speed", 0.5, -10, 10),
         B("showSource", "Show Light Source", True), F("sourceSize", "Source Size", 20, 0.5, 500),
         F("opacity", "Opacity", 100, 0, 100), E("transferMode", "Transfer Mode", XFER, 2)]
    presets = [{"id": "stage", "name": "Stage Spot", "set": {"lightType": 1, "coneAngle": 30, "fogNoise": 45}},
               {"id": "lamp", "name": "Street Lamp", "set": {"lightType": 1, "coneAngle": 70, "lightColor": "#FFB060"}},
               {"id": "orb", "name": "Glowing Orb", "set": {"lightType": 0, "lightPos": [0.5, 0.5], "falloffRadius": 250,
                                                             "intensity": 200}},
               {"id": "cold", "name": "Cold Searchlight", "set": {"lightType": 1, "coneAngle": 12,
                                                                  "lightColor": "#BCD8FF", "intensity": 300}}]
    return fx("lux", "GX Lux", "Trapcode Lux", CAT,
              "Visible light in fog: a point light with closed-form in-scattering or a spot cone integrated in 48 "
              "jittered steps with feathered edges, fractal fog density, falloff, depth range and a visible source.",
              p, GL().final(LX), presets=presets)


# ======================================================================== Mir
MR = CAM + r"""
float mr_h(vec2 q_l) {
    vec2 q_p = q_l * frequency * 0.000025 / max(aurea.layer.x / 1920.0, 1e-3);
    if (mirrorX > 0.5) q_p.x = abs(q_p.x);
    if (mirrorY > 0.5) q_p.y = abs(q_p.y);
    q_p += vec2(offsetX, offsetY) * 0.01 + vec2(flowX, flowY) * aurea.time.x * 0.1;
    float q_n = q_fbm(vec3(q_p, evolution * 0.25), clamp(int(complexity + 0.5), 1, 10), octMult, octScale);
    return q_n * amplitude * aurea.layer.x / 1920.0;
}
vec3 mr_nrm(vec2 q_l, float q_e) {
    float q_hx = (mr_h(q_l + vec2(q_e, 0.0)) - mr_h(q_l - vec2(q_e, 0.0))) / (2.0 * q_e);
    float q_hy = (mr_h(q_l + vec2(0.0, q_e)) - mr_h(q_l - vec2(0.0, q_e))) / (2.0 * q_e);
    return -normalize(vec3(q_hx, q_hy, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    float q_f = camZoom * q_k;
    vec3 q_o; vec3 q_d; tc_ray(uv, q_f, q_o, q_d);
    vec3 q_W = vec3((aurea_layer_uv(position) - 0.5) * aurea.layer.xy, zPos * q_k);
    mat3 q_R = tc_rot(vec3(rotX, rotY, rotZ));
    mat3 q_Ri = transpose(q_R);
    vec3 q_lo = q_Ri * (q_o - q_W); vec3 q_ld = q_Ri * q_d;
    vec2 q_hs = vec2(sizeX, sizeY) * 0.5 * q_k;
    float q_amp = abs(amplitude) * q_k * 1.1 + 1.0;
    // ray / slab |z| < amp and the rectangle
    vec3 q_bmin = vec3(-q_hs, -q_amp); vec3 q_bmax = vec3(q_hs, q_amp);
    vec3 q_inv = 1.0 / (abs(q_ld) + 1e-6) * sign(q_ld + 1e-9);
    vec3 q_t0 = (q_bmin - q_lo) * q_inv; vec3 q_t1 = (q_bmax - q_lo) * q_inv;
    vec3 q_tn = min(q_t0, q_t1); vec3 q_tf = max(q_t0, q_t1);
    float q_ta = max(max(q_tn.x, q_tn.y), max(q_tn.z, 0.0)); float q_tb = min(min(q_tf.x, q_tf.y), q_tf.z);
    vec4 q_fx = vec4(0.0);
    if (q_tb > q_ta) {
        float q_dt = (q_tb - q_ta) / 96.0; float q_j = q_jit0();
        float q_t = q_ta + q_dt * q_j; float q_prev = q_t;
        vec3 q_p = q_lo + q_ld * q_t;
        float q_fp = q_p.z + mr_h(q_p.xy);
        bool q_hit = false;
        for (int q_i = 0; q_i < 96; ++q_i) {
            q_t = q_ta + q_dt * (float(q_i) + q_j);
            q_p = q_lo + q_ld * q_t;
            float q_fv = q_p.z + mr_h(q_p.xy);
            if (q_fv > 0.0 && q_fp <= 0.0) { q_hit = true; break; }
            q_fp = q_fv; q_prev = q_t;
        }
        if (q_hit) {
            float q_a = q_prev; float q_b = q_t;
            for (int q_i = 0; q_i < 6; ++q_i) { float q_m = 0.5 * (q_a + q_b); vec3 q_q = q_lo + q_ld * q_m;
                if (q_q.z + mr_h(q_q.xy) > 0.0) q_b = q_m; else q_a = q_m; }
            q_t = 0.5 * (q_a + q_b); q_p = q_lo + q_ld * q_t;
            vec2 q_cell = vec2(2.0 * q_hs.x / max(vertsX, 1.0), 2.0 * q_hs.y / max(vertsY, 1.0));
            int q_sh = int(shading + 0.5);
            vec3 q_n;
            if (q_sh == 1) {
                // flat: normal of the triangle that holds the point
                vec2 q_g = (q_p.xy + q_hs) / q_cell; vec2 q_c0 = floor(q_g); vec2 q_fr = q_g - q_c0;
                vec2 q_a0 = q_c0 * q_cell - q_hs;
                float q_h00 = mr_h(q_a0); float q_h10 = mr_h(q_a0 + vec2(q_cell.x, 0.0));
                float q_h01 = mr_h(q_a0 + vec2(0.0, q_cell.y)); float q_h11 = mr_h(q_a0 + q_cell);
                vec3 q_e1; vec3 q_e2;
                if (q_fr.x > q_fr.y) { q_e1 = vec3(q_cell.x, 0.0, q_h00 - q_h10); q_e2 = vec3(q_cell, q_h00 - q_h11); }
                else { q_e1 = vec3(q_cell, q_h00 - q_h11); q_e2 = vec3(0.0, q_cell.y, q_h00 - q_h01); }
                q_n = normalize(cross(q_e1, q_e2)); if (q_n.z > 0.0) q_n = -q_n;
            } else q_n = mr_nrm(q_p.xy, max(min(q_cell.x, q_cell.y) * 0.25, 0.5));
            vec3 q_nw = q_R * q_n;
            float q_ang = lightDir; float q_el = lightHeight * 0.0174533;
            vec3 q_L = normalize(vec3(sin(q_ang) * cos(q_el), -cos(q_ang) * cos(q_el), -sin(q_el)));
            vec3 q_V = -q_d; vec3 q_H = normalize(q_L + q_V);
            float q_ht = clamp(-q_p.z / max(abs(amplitude) * q_k, 1.0) * 0.5 + 0.5, 0.0, 1.0);
            vec3 q_base = mix(colorLow.rgb, colorHigh.rgb, q_ht);
            if (texLayer_connected) {
                vec4 q_tx = texture(texLayer, clamp((q_p.xy + q_hs) / (2.0 * q_hs), 0.0, 1.0));
                q_base = mix(q_base, aurea_unpremultiply(q_tx).rgb, q_tx.a);
            }
            float q_dif = max(dot(q_nw, q_L), 0.0);
            if (twoSided > 0.5) q_dif = abs(dot(q_nw, q_L));
            float q_sp = pow(max(dot(q_nw, q_H), 0.0), max(shininess, 1.0)) * specular * 0.01;
            vec3 q_col = q_base * (ambient * 0.01 + q_dif * diffuse * 0.01) + vec3(q_sp);
            float q_cov = 1.0;
            if (q_sh >= 2) {
                float q_fp2 = q_t / q_f / max(abs(dot(q_nw, q_d)), 0.15);
                vec2 q_g = (q_p.xy + q_hs) / q_cell; vec2 q_dd = abs(fract(q_g + 0.5) - 0.5) * q_cell;
                if (q_sh == 4) {
                    float q_r = length(q_dd);
                    q_cov = 1.0 - smoothstep(pointSize * q_k * 0.5 - q_fp2, pointSize * q_k * 0.5 + q_fp2, q_r);
                } else {
                    float q_lw = lineWidth * q_k * 0.5;
                    float q_l = min(q_dd.x, q_dd.y);
                    q_cov = 1.0 - smoothstep(q_lw - q_fp2, q_lw + q_fp2, q_l);
                    if (q_sh == 3) { q_col = mix(q_col * 0.55, mix(q_col, wireColor.rgb, 0.7), q_cov); q_cov = 1.0; }
                    else q_col = mix(q_col, wireColor.rgb * (0.4 + 0.6 * q_dif), 0.7);
                }
            }
            float q_fog = smoothstep(fogStart * q_k, max(fogEnd, fogStart + 1.0) * q_k, q_t - q_f);
            q_col = mix(q_col, fogColor.rgb, q_fog * fogAmount * 0.01);
            q_fx = vec4(max(q_col, 0.0) * q_cov, q_cov) * opacity * 0.01;
        }
    }
    return gx_xfer(q_src, q_fx, int(transferMode + 0.5));
}
"""


def mir():
    p = [PT("position", "Position XY", (0.5, 0.8)), F("zPos", "Position Z", 2500, -10000, 10000),
         F("sizeX", "Size X", 9000, 10, 40000), F("sizeY", "Size Y", 9000, 10, 40000),
         F("vertsX", "Vertices X", 90, 2, 600), F("vertsY", "Vertices Y", 90, 2, 600),
         A("rotX", "Rotation X", -80, -3600, 3600), A("rotY", "Rotation Y", 0, -3600, 3600),
         A("rotZ", "Rotation Z", 0, -3600, 3600),
         F("amplitude", "Amplitude", 450, -4000, 4000), F("frequency", "Frequency", 100, 1, 2000),
         F("evolution", "Evolution", 0, -1000, 1000), F("offsetX", "Offset X", 0, -10000, 10000),
         F("offsetY", "Offset Y", 0, -10000, 10000), F("flowX", "Flow X", 0, -50, 50), F("flowY", "Flow Y", 0.5, -50, 50),
         I("complexity", "Complexity", 5, 1, 10), F("octMult", "Octave Multiplier", 0.5, 0, 1),
         F("octScale", "Octave Scale", 2.0, 1.1, 4), B("mirrorX", "Mirror X", False), B("mirrorY", "Mirror Y", False),
         E("shading", "Shader", ["Smooth", "Flat Facets", "Wireframe", "Wireframe Over Fill", "Points"], 1),
         C("colorLow", "Color Low", "#1E3A6A"), C("colorHigh", "Color High", "#9AD2FF"),
         C("wireColor", "Wire Color", "#FFFFFF"), LI("texLayer", "Texture Layer"),
         F("lineWidth", "Line Width", 1.5, 0.1, 20), F("pointSize", "Point Size", 4, 0.5, 40),
         A("lightDir", "Light Direction", 45), F("lightHeight", "Light Height", 35, -90, 90),
         F("ambient", "Ambient", 20, 0, 200), F("diffuse", "Diffuse", 90, 0, 200), F("specular", "Specular", 40, 0, 400),
         F("shininess", "Shininess", 24, 1, 400), B("twoSided", "Two-Sided Lighting", True),
         F("fogStart", "Fog Start", 1500, 0, 50000), F("fogEnd", "Fog End", 9000, 0, 100000),
         F("fogAmount", "Fog Amount", 80, 0, 100), C("fogColor", "Fog Color", "#0A0E18"),
         F("camZoom", "Camera Zoom", 1500, 50, 20000), F("opacity", "Opacity", 100, 0, 100),
         E("transferMode", "Transfer Mode", XFER, 1)]
    presets = [{"id": "wire-terrain", "name": "Wire Terrain", "set": {"shading": 2, "wireColor": "#66E0FF"}},
               {"id": "low-poly", "name": "Low Poly Landscape", "set": {"shading": 1, "vertsX": 24, "vertsY": 24,
                                                                       "colorLow": "#2A4A2A", "colorHigh": "#D9C28A"}},
               {"id": "ocean", "name": "Ocean", "set": {"shading": 0, "amplitude": 80, "frequency": 220,
                                                         "colorLow": "#06243A", "colorHigh": "#3A8AB2", "specular": 160}},
               {"id": "points", "name": "Point Field", "set": {"shading": 4, "wireColor": "#FFFFFF"}},
               {"id": "mirror-canyon", "name": "Mirror Canyon", "set": {"mirrorX": True, "amplitude": 500}},
               {"id": "synthwave", "name": "Retro Grid", "set": {"shading": 3, "amplitude": 140, "wireColor": "#FF3AD2",
                                                                 "colorLow": "#12042A", "colorHigh": "#3A0A5A"}}]
    return fx("mir", "GX Mir", "Trapcode Mir", "Generate",
              "Fractal surface: a displaced plane ray-marched as a height field (96 jittered steps and bisection) and "
              "shaded smooth, as flat facets, wireframe, wire over fill or points, with a texture layer, mirrored "
              "patterns, flow, lighting, fog and an own camera.",
              p, GL().final(MR), presets=presets)


# ======================================================================== Tao
TPATH = ["Helix", "Conical Spiral", "Torus Knot", "Lissajous", "Wave", "Circle", "Noise Curve"]
TA = CAM + r"""
const int TA_N = 96;
vec3 ta_path(float q_s, int q_m) {
    float q_k = aurea.layer.x / 1920.0; float q_R = pathSize * 0.5 * q_k; float q_a = 6.2831853 * q_s;
    if (q_m == 0) return vec3(cos(q_a * turns) * q_R, (q_s - 0.5) * pathLength * q_k, sin(q_a * turns) * q_R);
    if (q_m == 1) return vec3(cos(q_a * turns) * q_R * q_s, (q_s - 0.5) * pathLength * q_k, sin(q_a * turns) * q_R * q_s);
    if (q_m == 2) { float q_p = 2.0; float q_q = 3.0; float q_r = cos(q_q * q_a) + 2.0;
        return vec3(q_r * cos(q_p * q_a), -sin(q_q * q_a), q_r * sin(q_p * q_a)) * q_R / 3.0; }
    if (q_m == 3) return vec3(sin(3.0 * q_a), sin(2.0 * q_a + 0.5), sin(5.0 * q_a)) * q_R;
    if (q_m == 4) return vec3((q_s - 0.5) * pathLength * q_k, sin(q_a * turns) * q_R, cos(q_a * turns) * q_R * 0.5);
    if (q_m == 5) return vec3(cos(q_a), 0.0, sin(q_a)) * q_R;
    return vec3((q_s - 0.5) * pathLength * q_k, q_noise(vec3(q_s * turns, 1.3, seed)) * q_R, q_noise(vec3(q_s * turns, 7.1, seed)) * q_R);
}
bool ta_closed(int q_m) { return q_m == 2 || q_m == 3 || q_m == 5; }
vec4 ta_enc(vec2 q_v) { vec2 q_h = floor(q_v * 128.0) / 128.0; return vec4(q_h, (q_v - q_h) * 128.0); }
vec2 ta_dec(vec4 q_e) { return q_e.xy + q_e.zw / 128.0; }
int ta_reps() { return clamp(int(repetitions + 0.5), 1, 8); }
"""
TA_PRE = TA + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    int q_j = q_t.x; int q_rep = q_t.y / 3; int q_row = q_t.y - q_rep * 3;
    if (q_rep >= ta_reps() || q_j > TA_N) return vec4(0.0);
    int q_m = int(pathType + 0.5);
    float q_k = aurea.layer.x / 1920.0;
    float q_u = float(q_j) / float(TA_N);
    float q_a = min(startP, endP) * 0.01; float q_b = max(startP, endP) * 0.01;
    float q_s = q_a + (q_b - q_a) * q_u + offsetP * 0.01;
    bool q_cl = ta_closed(q_m);
    float q_vis = 1.0;
    if (!q_cl && (q_s < -1e-4 || q_s > 1.0001)) q_vis = 0.0;
    q_s = q_cl ? fract(q_s) : clamp(q_s, 0.0, 1.0);
    float q_e = 1e-3;
    vec3 q_p = ta_path(q_s, q_m); vec3 q_tn = normalize(ta_path(q_s + q_e, q_m) - ta_path(q_s - q_e, q_m) + 1e-6);
    // ribbon frame with twist
    vec3 q_up = abs(q_tn.y) > 0.95 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
    vec3 q_w = normalize(cross(q_tn, q_up)); vec3 q_b2 = cross(q_w, q_tn);
    float q_tw = twist * q_s + twistOffset;
    q_w = q_w * cos(q_tw) + q_b2 * sin(q_tw);
    // repetition around the scene's Y axis, then object rotation, position and spin
    float q_ra = 6.2831853 * float(q_rep) / float(ta_reps()) + spin * aurea.time.x;
    mat3 q_Rr = tc_rot(vec3(0.0, q_ra, 0.0));
    mat3 q_R = tc_rot(vec3(rotX, rotY, rotZ)) * q_Rr;
    vec3 q_T = vec3((aurea_layer_uv(position) - 0.5) * aurea.layer.xy, zPos * q_k);
    vec3 q_wp = q_R * q_p + q_T; vec3 q_ww = q_R * q_w; vec3 q_wt = q_R * q_tn;
    float q_f = camZoom * q_k;
    float q_sc = q_f / max(q_f + q_wp.z, 1e-3);
    if (q_f + q_wp.z < 1.0) q_vis = 0.0;
    vec2 q_sp = q_wp.xy * q_sc + aurea.layer.xy * 0.5;
    float q_tp = taperOn > 0.5 ? mix(taperStart * 0.01, 1.0, smoothstep(0.0, 0.5, q_u)) * mix(taperEnd * 0.01, 1.0, smoothstep(1.0, 0.5, q_u)) : 1.0;
    float q_r = radius * q_k * q_sc * q_tp;
    if (q_row == 0) return ta_enc(q_sp / aurea.layer.x);
    if (q_row == 1) return vec4(q_r / aurea.layer.x, (q_wp.z + q_f) / (q_f * 20.0), q_u, q_vis);
    vec2 q_wd = q_ww.xy; float q_l = length(q_wd);
    vec3 q_nr = normalize(cross(q_wt, q_ww));
    return vec4(q_wd / max(q_l, 1e-4), q_r * ribbonWidth * q_l / aurea.layer.x, q_nr.z);
}
"""
TA_MAIN = TA + r"""
vec3 ta_shade(vec3 q_n, vec3 q_base) {
    vec3 q_L = normalize(vec3(sin(lightDir) * 0.8, -cos(lightDir) * 0.8, 0.6));
    float q_d = max(dot(q_n, q_L), 0.0);
    vec3 q_r = reflect(vec3(0.0, 0.0, -1.0), q_n);
    vec3 q_env = pr_envr(q_r, roughness);
    float q_fr = pr_fres(max(q_n.z, 0.0), 0.04 + metal * 0.9);
    vec3 q_c = q_base * (ambient * 0.01 + q_d * 0.9) * (1.0 - metal * 0.8);
    return q_c + q_env * mix(vec3(q_fr), q_base * q_fr * 2.0, metal) * reflection * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_px = gx_px(uv) / aurea.layer.x;
    float q_aa = 0.75 / max(aurea.layer.z, 1e-3) / aurea.layer.x;
    int q_shp = int(shape + 0.5);
    float q_bestZ = 1e9; vec3 q_col = vec3(0.0); float q_cov = 0.0;
    for (int q_rep = 0; q_rep < 8; ++q_rep) {
        if (q_rep >= ta_reps()) break;
        int q_r0 = q_rep * 3;
        vec2 q_p0 = ta_dec(texelFetch(tv, ivec2(0, q_r0), 0)); vec4 q_a0 = texelFetch(tv, ivec2(0, q_r0 + 1), 0);
        vec4 q_w0 = texelFetch(tv, ivec2(0, q_r0 + 2), 0);
        for (int q_j = 1; q_j <= TA_N; ++q_j) {
            vec2 q_p1 = ta_dec(texelFetch(tv, ivec2(q_j, q_r0), 0)); vec4 q_a1 = texelFetch(tv, ivec2(q_j, q_r0 + 1), 0);
            vec4 q_w1 = texelFetch(tv, ivec2(q_j, q_r0 + 2), 0);
            if (q_a0.w > 0.0 && q_a1.w > 0.0) {
                vec2 q_e = q_p1 - q_p0; float q_l2 = max(dot(q_e, q_e), 1e-12);
                float q_h = clamp(dot(q_px - q_p0, q_e) / q_l2, 0.0, 1.0);
                vec2 q_q = q_px - q_p0 - q_e * q_h; float q_d = length(q_q);
                float q_rr = mix(q_a0.x, q_a1.x, q_h); float q_z = mix(q_a0.y, q_a1.y, q_h); float q_u = mix(q_a0.z, q_a1.z, q_h);
                vec3 q_base = pathGradOn > 0.5 ? max(pathGrad(q_u).rgb, 0.0) : max(tubeColor.rgb, 0.0);
                if (q_shp == 0 || q_shp == 3) {   // tube
                    float q_rt = q_rr * (q_shp == 3 ? 0.45 : 1.0);
                    if (q_d < q_rt + q_aa) {
                        float q_x = clamp(q_d / max(q_rt, 1e-6), 0.0, 1.0);
                        float q_hz = q_z - sqrt(1.0 - q_x * q_x) * q_rt * 0.05;
                        if (q_hz < q_bestZ) {
                            vec2 q_pd = q_d > 1e-7 ? q_q / q_d : vec2(0.0);
                            vec3 q_n = normalize(vec3(q_pd * q_x, sqrt(max(1.0 - q_x * q_x, 0.0))));
                            q_bestZ = q_hz; q_col = ta_shade(q_n, q_base);
                            q_cov = max(q_cov, clamp((q_rt + q_aa - q_d) / (2.0 * q_aa), 0.0, 1.0));
                        }
                    }
                } else if (q_shp == 1) {          // ribbon
                    vec2 q_wd = normalize(mix(q_w0.xy, q_w1.xy, q_h) + 1e-6);
                    float q_hw = mix(q_w0.z, q_w1.z, q_h);
                    vec2 q_ed = q_e / sqrt(q_l2);
                    float q_ext = q_hw * abs(q_wd.x * -q_ed.y + q_wd.y * q_ed.x) + q_aa * 0.5;
                    if (q_d < q_ext && q_z < q_bestZ) {
                        float q_nz = mix(q_w0.w, q_w1.w, q_h);
                        float q_side = q_d / max(q_ext, 1e-6);
                        vec3 q_n = normalize(vec3(q_wd * (q_side - 0.5) * 0.6, abs(q_nz) + 0.15));
                        vec3 q_bc = q_nz < 0.0 ? q_base * backTint.rgb : q_base;
                        q_bestZ = q_z; q_col = ta_shade(q_n, q_bc);
                        q_cov = max(q_cov, clamp((q_ext - q_d) / (2.0 * q_aa), 0.0, 1.0));
                    }
                }
                if ((q_shp == 2 || q_shp == 3) && (q_j % max(int(beadSpacing + 0.5), 1)) == 0) {   // beads
                    float q_br = q_a1.x * beadSize;
                    float q_bd = length(q_px - q_p1);
                    if (q_bd < q_br + q_aa) {
                        float q_x = clamp(q_bd / max(q_br, 1e-6), 0.0, 1.0);
                        float q_hz = q_a1.y - sqrt(1.0 - q_x * q_x) * q_br * 0.05;
                        if (q_hz < q_bestZ) {
                            vec3 q_n = normalize(vec3((q_px - q_p1) / max(q_br, 1e-6), sqrt(max(1.0 - q_x * q_x, 0.0))));
                            vec3 q_bb = pathGradOn > 0.5 ? max(pathGrad(q_a1.z).rgb, 0.0) : max(beadColor.rgb, 0.0);
                            q_bestZ = q_hz; q_col = ta_shade(q_n, q_bb);
                            q_cov = max(q_cov, clamp((q_br + q_aa - q_bd) / (2.0 * q_aa), 0.0, 1.0));
                        }
                    }
                }
            }
            q_p0 = q_p1; q_a0 = q_a1; q_w0 = q_w1;
        }
    }
    float q_fog = depthFog > 0.0 ? clamp((q_bestZ - 0.05) * depthFog * 0.2, 0.0, 1.0) : 0.0;
    q_col = mix(q_col, fogColor.rgb, q_fog);
    float q_A = q_cov * opacity * 0.01;
    return gx_xfer(q_src, vec4(max(q_col, 0.0) * q_A, q_A), int(transferMode + 0.5));
}
"""


def tao():
    g = GL()
    g.add(TA_PRE, "tv", 0.5)
    passes = g.final(TA_MAIN, ["tv"])
    p = [E("pathType", "Path", TPATH, 0), F("pathSize", "Path Size", 500, 1, 10000),
         F("pathLength", "Path Length", 900, 1, 20000), F("turns", "Turns / Frequency", 3, 0.1, 40),
         F("seed", "Random Seed", 1, 0, 1000),
         F("startP", "Start", 0, 0, 100), F("endP", "End", 100, 0, 100), F("offsetP", "Offset", 0, -1000, 1000),
         E("shape", "Shape", ["Tube", "Ribbon", "Beads", "Tube And Beads"], 0),
         F("radius", "Radius", 22, 0.1, 1000), F("ribbonWidth", "Ribbon Width", 3, 0.1, 50),
         A("twist", "Twist", 360, -36000, 36000), A("twistOffset", "Twist Offset", 0, -3600, 3600),
         F("beadSize", "Bead Size", 1.6, 0.1, 10), I("beadSpacing", "Bead Spacing", 6, 1, 96),
         B("taperOn", "Taper", False), vis(F("taperStart", "Taper Start", 0, 0, 100), "taperOn", True),
         vis(F("taperEnd", "Taper End", 0, 0, 100), "taperOn", True),
         I("repetitions", "Repetitions", 1, 1, 8), A("spin", "Spin Speed", 0, -36, 36),
         PT("position", "Position XY"), F("zPos", "Position Z", 0, -10000, 10000),
         A("rotX", "Rotation X", 20, -3600, 3600), A("rotY", "Rotation Y", 0, -3600, 3600),
         A("rotZ", "Rotation Z", 0, -3600, 3600),
         C("tubeColor", "Color", "#D9A040"), C("beadColor", "Bead Color", "#E6E6F2"),
         C("backTint", "Ribbon Back Tint", "#8090B0"), B("pathGradOn", "Gradient Along Path", False),
         vis(GR("pathGrad", "Path Gradient"), "pathGradOn", True),
         A("lightDir", "Light Direction", -35), F("ambient", "Ambient", 25, 0, 200),
         F("metal", "Metal", 0.6, 0, 1), F("roughness", "Roughness", 0.25, 0, 1),
         F("reflection", "Reflection", 100, 0, 300),
         F("depthFog", "Depth Fog", 0, 0, 10), C("fogColor", "Fog Color", "#0A0A12"),
         F("camZoom", "Camera Zoom", 1500, 50, 20000), F("opacity", "Opacity", 100, 0, 100),
         E("transferMode", "Transfer Mode", XFER, 1)]
    presets = [{"id": "gold-helix", "name": "Gold Helix", "set": {"pathType": 0, "metal": 1.0, "tubeColor": "#E6B04A"}},
               {"id": "dna", "name": "Double Helix Beads", "set": {"pathType": 0, "shape": 3, "repetitions": 2,
                                                                    "radius": 10, "beadSpacing": 4}},
               {"id": "ribbon-knot", "name": "Ribbon Knot", "set": {"pathType": 2, "shape": 1, "ribbonWidth": 4,
                                                                     "twist": 1080, "tubeColor": "#3A9AE6"}},
               {"id": "chrome-wave", "name": "Chrome Wave", "set": {"pathType": 4, "metal": 1.0, "tubeColor": "#DADAE6",
                                                                     "roughness": 0.1}},
               {"id": "pearls", "name": "Pearl Ring", "set": {"pathType": 5, "shape": 2, "beadSpacing": 4,
                                                              "metal": 0.2, "roughness": 0.15}},
               {"id": "noise-ribbons", "name": "Noise Ribbons", "set": {"pathType": 6, "shape": 1, "repetitions": 5}}]
    return fx("tao", "GX Tao", "Trapcode Tao", "Generate",
              "3D geometry along parametric paths: tubes, twisted ribbons and beads, depth-resolved per pixel and lit "
              "with a studio environment (metal, roughness, reflection), with taper, repetitions, spin, a gradient "
              "along the path and depth fog.",
              p, passes, presets=presets)


EFFECTS = [shine(), starglow(), stroke3d(), horizon(), lux(), mir(), tao()]
