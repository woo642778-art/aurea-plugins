"""CX Blurs and Distortion (v3): Continuum blur and distortion filters with the original control sets.

Control names, order and menus follow the Continuum documentation where it was available (interface facts only;
descriptions and maths are written independently; where a page was missing the set is an assumption listed in
the README). Rendering:
  Gaussian / Directional / Radial   exact-sigma stacks and log-step chains, plus a shared finishing stage:
                  blur threshold, maximum deviation (edge-preserving), channels, opaque source, apply modes.
  Lens Blur       scatter-as-gather bokeh on a golden-angle disc (variable circle of confusion from a depth
                  layer or luma), round or 3-16 sided iris, aspect, rotation, noisy iris, highlight modes.
  Tilt-Shift      7 gaussian levels blended per pixel by distance from a band, circle or ellipse.
  Unsharp Mask    exact gaussian, threshold, halo limit from the local min / max, highlight / shadow amounts.
  Distortions     analytic warps resampled with q_warp (sharp where magnified, multi-tap where minified),
                  edge modes, pinning, grid views, lighting from the warp normal and chromatic separation.
"""
from lib import F, I, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, dir_chain, radial_chain, blur_pyramid
from cx_common import LIBS, AM, CX_APPLY, mixo_param

EDGE4 = ["Transparent", "Repeat", "Reflect", "Wrap"]


def G():
    return Graph(libs=LIBS)


def fx(slug, name, orig, cat, desc, params, passes, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    d.update(kw)
    return d


def single(body):
    return G().final(CXD + body)


# Shared GLSL (prefix cxd_): edge handling, sampling, grid view, pins, finishing stage for blurs.
CXD = r"""
const vec3 CXD_Y = vec3(0.2126, 0.7152, 0.0722);
vec2 cxd_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
vec2 cxd_edge(vec2 q_l, int q_m) {
    if (q_m == 1) return clamp(q_l, vec2(0.0), vec2(1.0));
    if (q_m == 2) return 1.0 - abs(1.0 - mod(q_l, 2.0));
    if (q_m == 3) return fract(q_l);
    return q_l;
}
// Source sample at layer-px position q_p with an edge mode (0 transparent, 1 repeat, 2 reflect, 3 wrap).
vec4 cxd_at(vec2 q_p, int q_m) {
    vec2 q_l = cxd_edge(q_p / aurea.layer.xy, q_m);
    vec2 q_uv = aurea_uv_from_layer(q_l);
    vec4 q_c = q_warp(aurea_source, q_uv);
    if (q_m == 0) q_c *= q_inl(q_uv);
    return q_c;
}
// Anti-aliased grid drawn in warped layer px (q_p) every q_s px.
float cxd_grid(vec2 q_p, float q_s, float q_w) {
    vec2 q_g = abs(fract(q_p / max(q_s, 2.0) + 0.5) - 0.5) * max(q_s, 2.0);
    vec2 q_fw = fwidth(q_p) + 1e-4;
    vec2 q_k = 1.0 - smoothstep(q_w * 0.5 - q_fw * 0.5, q_w * 0.5 + q_fw * 0.5, q_g);
    return max(q_k.x, q_k.y);
}
vec4 cxd_view(vec4 q_c, vec2 q_sp, int q_v, float q_gs, float q_gw, vec3 q_gc) {
    if (q_v == 0) return q_c;
    float q_g = cxd_grid(q_sp, q_gs, q_gw);
    vec4 q_gl = vec4(q_gc * q_g, q_g);
    if (q_v == 1) return q_gl;
    return q_gl + q_c * (1.0 - q_g);
}
// Pin weight: 0 at a pin (no distortion), 1 outside its radius.
float cxd_pin(vec2 q_p, vec2 q_pin, float q_r) {
    return smoothstep(0.0, 1.0, length(q_p - aurea_layer_uv(q_pin) * aurea.layer.xy) / max(q_r, 1.0));
}
float cxd_pinedge(vec2 q_p, float q_w) {
    vec2 q_e = min(q_p, aurea.layer.xy - q_p);
    return smoothstep(0.0, max(q_w, 1.0), min(q_e.x, q_e.y));
}
// Lambert + Blinn-Phong shading from a height field gradient (layer px units).
vec3 cxd_light(vec2 q_grad, float q_ang, float q_elev, float q_int, vec3 q_col, float q_amb, float q_spec) {
    vec3 q_n = normalize(vec3(-q_grad, 1.0));
    vec3 q_l = normalize(vec3(cos(q_ang) * cos(q_elev), sin(q_ang) * cos(q_elev), sin(q_elev)));
    float q_d = max(dot(q_n, q_l), 0.0);
    float q_f = max(dot(vec3(0.0, 0.0, 1.0), q_l), 1e-3);
    float q_s = pow(max(dot(q_n, normalize(q_l + vec3(0.0, 0.0, 1.0))), 0.0), mix(8.0, 120.0, q_spec));
    return vec3(mix(1.0, q_d / q_f, q_int) * (1.0 - q_amb) + q_amb) + q_col * q_s * q_int;
}
"""

BLUR_POST = r"""
vec4 cxb_post(vec4 q_o, vec4 q_b, vec2 uv) {
    vec4 q_su = aurea_unpremultiply(q_o); vec4 q_bu = aurea_unpremultiply(q_b);
    vec3 q_se = q_tosrgb(min(q_su.rgb, vec3(1.0))); vec3 q_be = q_tosrgb(min(q_bu.rgb, vec3(1.0)));
    float q_w = 1.0;
    if (blurThr > 0.0) q_w *= smoothstep(blurThr * 0.01 - 0.04, blurThr * 0.01 + 0.04, dot(q_se, CXD_Y));
    if (maxDev < 100.0) {
        float q_d = length(q_be - q_se) + abs(q_b.a - q_o.a);
        q_w *= 1.0 - smoothstep(maxDev * 0.008, maxDev * 0.012 + 0.01, q_d);
    }
    vec4 q_r = mix(q_o, q_b, q_w);
    int q_ch = int(channels + 0.5);
    if (q_ch == 1) q_r = vec4(aurea_unpremultiply(q_r).rgb * q_o.a, q_o.a);
    else if (q_ch == 2) q_r = vec4(q_su.rgb * q_r.a, q_r.a);
    else if (q_ch >= 3) { vec3 q_x = q_su.rgb; vec3 q_y = aurea_unpremultiply(q_r).rgb; q_x[q_ch - 3] = q_y[q_ch - 3]; q_r = vec4(q_x * q_o.a, q_o.a); }
    if (opaqueSrc > 0.5) q_r.a = 1.0;
    if (int(applyMode + 0.5) != 0) q_r = cx_applym(q_o, q_r, applyMode, applyMix * 0.01);
    return cx_mixo(q_r, q_o, mixOrig);
}
"""


def blur_tail(thr=True):
    ps = []
    if thr:
        ps += [F("blurThr", "Blur Threshold", 0, 0, 100), F("maxDev", "Maximum Deviation", 100, 0, 100)]
    ps += [E("applyMode", "Apply Mode", CX_APPLY, AM["Normal"]), F("applyMix", "Apply Mix", 100, 0, 100),
           E("channels", "Channels", ["RGBA", "RGB", "Alpha", "Red", "Green", "Blue"], 0), mixo_param()]
    return ps


# ================================================================ Gaussian Blur
def gaussian_blur():
    g = G()
    cons, ins = gauss_stack(g, "gs", "max(hBlur, vBlur) * 0.5 * sqrt(max(iterations, 1.0))",
                            clamp_expr="avoidClip < 0.5",
                            aspect="lockBlur > 0.5 ? 0.0 : 0.5 * log(max(hBlur, 0.01) / max(vBlur, 0.01))")
    final = CXD + BLUR_POST + cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_src = opaqueSrc > 0.5 ? vec4(q_o.rgb, 1.0) : q_o;
    vec4 q_b = gs_blur(uv);
    // iterations: repeated gaussian = wider gaussian with the same shape; spread pushes toward a box look
    if (spread > 0.0) { vec4 q_w = gs_blur(uv + aurea_px_to_uv(vec2(q_jit() - 0.5) * spread * 0.2)); q_b = mix(q_b, q_w, 0.5); }
    if (avoidClip < 0.5) q_b *= q_inl(uv);
    if (opaqueSrc > 0.5) q_b.a = 1.0;
    vec4 q_r = cxb_post(q_src, q_b, uv);
    int q_cm = int(compareMode + 0.5);
    if (q_cm == 1 && aurea_layer_uv(uv).x < 0.5) q_r = q_o;
    if (q_cm == 2 && aurea_layer_uv(uv).y < 0.5) q_r = q_o;
    return q_r;
}
"""
    params = [E("compareMode", "Compare Mode", ["Off", "Split Vertical", "Split Horizontal"], 0),
              B("opaqueSrc", "Opaque Source", False), F("hBlur", "Horizontal Blur", 20, 0, 2000),
              F("vBlur", "Vertical Blur", 20, 0, 2000), B("lockBlur", "Lock Blur", True),
              F("spread", "Spread", 0, 0, 100)] + blur_tail()[:2] + \
             [B("avoidClip", "Avoid Clipping", True), E("blurQual", "Quality", ["Normal", "High"], 1),
              I("iterations", "Iterations", 1, 1, 4)] + blur_tail()[2:]
    presets = [{"id": "soft", "name": "Soft Focus", "set": {"hBlur": 8, "vBlur": 8, "mixOrig": 40}},
               {"id": "smart", "name": "Smart Blur", "set": {"hBlur": 12, "vBlur": 12, "maxDev": 12}},
               {"id": "horizontal", "name": "Horizontal Smear", "set": {"lockBlur": False, "hBlur": 120, "vBlur": 2}},
               {"id": "glow-screen", "name": "Screen Bloom", "set": {"hBlur": 40, "vBlur": 40, "applyMode": AM["Screen"],
                                                                     "applyMix": 60}}]
    return fx("gaussian-blur", "CX Gaussian Blur", "BCC Gaussian Blur", "Blurs",
              "Exact gaussian blur at any size with independent horizontal / vertical amounts (lockable), "
              "iterations, spread, blur threshold and maximum deviation (edge-preserving), avoid clipping, opaque "
              "source, channel selection, 32 apply modes, split compare views and mix with original.",
              params, g.final(final, ins), margin=256, presets=presets)


# ================================================================ Directional Blur
def directional_blur():
    g = G()
    out = dir_chain(g, "dc", "aurea_source", "vec2(sin(blurAngle), -cos(blurAngle))", "blurAmount * (1.0 + spread * 0.01)",
                    gauss_expr="thin > 0.5", scale=1.0, centered=True)
    one = dir_chain(g, "dd", "aurea_source", "vec2(sin(blurAngle), -cos(blurAngle))", "displace > 0.5 ? blurAmount : 0.0",
                    gauss_expr="thin > 0.5", scale=1.0, centered=False)
    final = CXD + BLUR_POST + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = displace > 0.5 ? texture({one}, uv) : texture({out}, uv);
    if (avoidClip < 0.5) q_b *= q_inl(uv);
    if (opaqueSrc > 0.5) {{ q_b.a = 1.0; q_o.a = 1.0; }}
    return cxb_post(q_o, q_b, uv);
}}
"""
    params = [B("opaqueSrc", "Opaque Source", False), F("blurAmount", "Blur Amount", 60, 0, 3000),
              A("blurAngle", "Angle", 90), B("thin", "Thin", False), F("spread", "Spread", 0, 0, 100)] + \
        blur_tail()[:2] + [B("avoidClip", "Avoid Clipping", True), B("displace", "Displace Pixels", False)] + blur_tail()[2:]
    presets = [{"id": "motion", "name": "Motion Streak", "set": {"blurAmount": 120}},
               {"id": "trail", "name": "Trailing Smear", "set": {"displace": True, "blurAmount": 200}},
               {"id": "rain", "name": "Rain Angle", "set": {"blurAmount": 80, "blurAngle": 170, "thin": True}}]
    return fx("directional-blur", "CX Directional Blur", "BCC Directional Blur", "Blurs",
              "Blur along an angle in 4 log-step passes of 8 jittered taps (4096 effective samples): continuous "
              "streaks at any length, box or thin (gaussian) profile, spread, displace pixels (one-sided trailing "
              "smear), threshold, maximum deviation, avoid clipping, channels and apply modes.",
              params, g.final(final, [out, one]), margin=256, presets=presets)


# ================================================================ Lens Blur
LB_PREP = r"""
float lb_coc(vec2 uv) {
    int q_zm = int(zMode + 0.5);
    float q_r = blurRadius;
    if (q_zm == 0) return q_r;
    float q_z;
    if (q_zm == 1 && zLayer_connected) {
        vec4 q_m = texture(zLayer, aurea_layer_uv(uv));
        int q_ch = int(zChannel + 0.5);
        q_z = q_ch == 0 ? dot(q_m.rgb, CXD_Y) : (q_ch == 4 ? q_m.a : q_m[q_ch - 1]);
    } else q_z = dot(q_tosrgb(min(aurea_unpremultiply(texture(aurea_source, uv)).rgb, vec3(1.0))), CXD_Y);
    if (invertZ > 0.5) q_z = 1.0 - q_z;
    float q_d = q_z - focusDist * 0.01;
    float q_dof = depthOfField * 0.005;
    float q_k = q_d < 0.0 ? nearScale * 0.01 : farScale * 0.01;
    return q_r * q_k * clamp((abs(q_d) - q_dof) / max(1.0 - q_dof, 0.05) * 2.0, 0.0, 1.0);
}
vec4 lb_boost(vec4 q_c) {
    vec4 q_u = aurea_unpremultiply(q_c);
    int q_hm = int(hiMode + 0.5);
    float q_t = hiThr * 0.01;
    vec3 q_e = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    float q_m = q_hm == 3 ? max(q_e.r, max(q_e.g, q_e.b)) : dot(q_e, CXD_Y);
    float q_k = smoothstep(q_t, min(q_t + 0.2, 1.0), q_m) * hiGain * 0.01;
    vec3 q_b;
    if (q_hm == 1) q_b = mix(q_u.rgb, vec3(max(q_u.r, max(q_u.g, q_u.b))), 0.6);
    else if (q_hm == 2) q_b = q_u.rgb * q_u.rgb * 2.0;
    else q_b = q_u.rgb;
    return vec4((q_u.rgb + q_b * q_k * 6.0) * q_c.a, q_c.a);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_down(aurea_source, uv);
    return vec4(lb_boost(q_c).rgb, q_c.a);
}
"""
LB_COC = LB_PREP.split("vec4 lb_boost")[0] + r"""
vec4 aurea_main(vec2 uv) { return vec4(lb_coc(uv) / 512.0, 0.0, 0.0, 1.0); }
"""
LB_GATHER = r"""
float lb_poly(float q_a) {
    int q_ir = int(irisShape + 0.5);
    if (q_ir == 0) return 1.0;
    float q_n = clamp(irisSides, 3.0, 16.0);
    float q_s = 6.2831853 / q_n;
    float q_x = mod(q_a - irisRot, q_s) - 0.5 * q_s;
    return cos(0.5 * q_s) / cos(q_x) * mix(1.0, 0.9 + 0.1 * cos(q_x * q_n), irisCurve * 0.01);
}
vec4 aurea_main(vec2 uv) {
    float q_c0 = texture(lc, uv).r * 512.0;
    float q_R = max(blurRadius * max(max(nearScale, farScale), 100.0) * 0.01, 0.5);
    float q_rot = q_ign(gl_FragCoord.xy) * 6.2831853;
    vec4 q_acc = texture(lp, uv) * 0.5; float q_ws = 0.5;
    float q_noi = noisyIris * 0.01;
    vec2 q_asp = vec2(exp(irisAspect * 0.01), exp(-irisAspect * 0.01));
    const int N = 160;
    for (int q_i = 1; q_i < N; ++q_i) {
        float q_fi = float(q_i);
        float q_r = sqrt(q_fi / float(N));
        float q_a = q_fi * 2.39996323 + q_rot;
        float q_sh = lb_poly(q_a);
        q_r *= 1.0 + (q_hash1(vec3(q_fi, 3.0, 1.0)) - 0.5) * q_noi;
        vec2 q_o = vec2(cos(q_a), sin(q_a)) * q_r * q_sh * q_R * q_asp;
        vec2 q_su = uv + aurea_px_to_uv(q_o);
        float q_cs = texture(lc, q_su).r * 512.0;
        float q_dist = q_r * q_sh * q_R;
        // the sample reaches us if its own blur covers the distance; sharp pixels behind are not smeared
        float q_cov = clamp(q_cs - q_dist + 1.0, 0.0, 1.0) * clamp(min(q_cs, q_c0 + 2.0) - q_dist + 1.0, 0.0, 1.0);
        q_cov = mix(q_cov, clamp(q_cs - q_dist + 1.0, 0.0, 1.0), step(q_c0, q_cs));
        q_acc += texture(lp, q_su) * q_cov; q_ws += q_cov;
    }
    return q_acc / q_ws;
}
"""
LB_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    float q_c = texture(lc, uv).r * 512.0;
    vec4 q_b = texture(lg, uv);
    // undo the highlight boost where it was not spread (energy is kept in the bokeh)
    vec4 q_bu = aurea_unpremultiply(q_b);
    q_bu.rgb = q_bu.rgb / (1.0 + max(q_bu.rgb - 1.0, 0.0) * 0.15);
    q_b = vec4(q_bu.rgb * q_b.a, q_b.a);
    if (noiseAmt > 0.0) {
        float q_n = (q_hash1(vec3(gl_FragCoord.xy, aurea.time.y)) - 0.5) * noiseAmt * 0.004;
        q_b.rgb += q_n * q_b.a * smoothstep(0.5, 3.0, q_c);
    }
    float q_t = clamp((q_c - 0.6) / 2.0, 0.0, 1.0);
    vec4 q_r = mix(q_o, q_b, q_t);
    if (maskDefocus > 0.5) q_r *= 1.0 - q_t;
    int q_v = int(lbOutput + 0.5);
    if (q_v == 1) return vec4(vec3(clamp(q_c / max(blurRadius, 1.0), 0.0, 1.0)), 1.0);
    if (q_v == 2) {
        vec2 q_p = (aurea_layer_uv(uv) - 0.5) * aurea.layer.xy / max(aurea.layer.y * 0.4, 1.0);
        float q_a = atan(q_p.y, q_p.x);
        float q_rr = length(q_p / vec2(exp(irisAspect * 0.01), exp(-irisAspect * 0.01)));
        float q_n = clamp(irisSides, 3.0, 16.0); float q_s = 6.2831853 / q_n;
        float q_poly = int(irisShape + 0.5) == 0 ? 1.0 : cos(0.5 * q_s) / cos(mod(q_a - irisRot, q_s) - 0.5 * q_s);
        float q_in = 1.0 - smoothstep(q_poly - 0.01, q_poly + 0.01, q_rr);
        return vec4(vec3(q_in), 1.0);
    }
    return cx_mixo(q_r, q_o, mixOrig);
}
"""


def lens_blur():
    g = G()
    g.add(CXD + LB_PREP, "lp", 0.5)
    g.add(CXD + LB_COC, "lc", 0.5)
    g.add(CXD + LB_GATHER, "lg", 0.5, ["lp", "lc"])
    params = [E("lbOutput", "Output", ["Normal", "Blur Map", "Iris"], 0), F("blurRadius", "Blur Radius", 18, 0, 200),
              E("irisShape", "Iris", ["Circle", "Polygon"], 0),
              vis(F("irisSides", "Iris Sides", 6, 3, 16), "irisShape", 1),
              vis(A("irisRot", "Iris Rotation", 0), "irisShape", 1),
              vis(F("irisCurve", "Iris Curvature", 0, 0, 100), "irisShape", 1),
              F("irisAspect", "Iris Aspect", 0, -100, 100), F("noisyIris", "Noisy Iris", 0, 0, 100),
              E("zMode", "Blur Map", ["None", "Z Layer", "Source Luma"], 0),
              vis(LI("zLayer", "Map Layer"), "zMode", 1),
              vis(E("zChannel", "Z Channel", ["Luminance", "Red", "Green", "Blue", "Alpha"], 0), "zMode", 1),
              B("invertZ", "Invert Map", False), F("focusDist", "Focus Distance", 50, 0, 100),
              F("depthOfField", "Depth of Field", 10, 0, 100), F("nearScale", "Near Blur Scale", 100, 0, 200),
              F("farScale", "Far Blur Scale", 100, 0, 200),
              E("hiMode", "Highlights", ["Luma", "Luma Boost to White", "RGB Glow", "RGB Max"], 0),
              F("hiThr", "Highlight Threshold", 75, 0, 100), F("hiGain", "Highlight Gain", 40, 0, 100),
              F("noiseAmt", "Noise", 0, 0, 100), B("maskDefocus", "Mask Defocused Pixels", False), mixo_param()]
    presets = [{"id": "hex", "name": "Hexagon Bokeh", "set": {"irisShape": 1, "irisSides": 6, "blurRadius": 24,
                                                              "hiGain": 60}},
               {"id": "anamorphic", "name": "Anamorphic Oval", "set": {"irisAspect": -45, "blurRadius": 22}},
               {"id": "depth", "name": "Depth From Luma", "set": {"zMode": 2, "focusDist": 70}},
               {"id": "dreamy", "name": "Dreamy Highlights", "set": {"hiMode": 1, "hiGain": 80, "hiThr": 60}}]
    return fx("lens-blur", "CX Lens Blur", "BCC Lens Blur", "Blurs",
              "Camera defocus by scatter-as-gather on a 160-sample golden-angle disc: each sample contributes only "
              "if its own circle of confusion reaches the pixel, so sharp foreground edges stay clean over a "
              "blurred background. Round or 3-16 sided iris with rotation and curvature, iris aspect, noisy iris, "
              "blur from a depth layer or source luma with focus distance, depth of field and near / far scales, "
              "four highlight modes that open bright points into bokeh, noise, blur map and iris views.",
              params, g.final(CXD + LB_FINAL, ["lc", "lg"]), margin=96, presets=presets)


def vis(p, c, e):
    p = dict(p)
    p["visible_if"] = {"param": c, "equals": e}
    return p


# ================================================================ Radial Blur
def radial_blur():
    g = G()
    z = radial_chain(g, "rz", "aurea_source", "center", "int(blurType + 0.5) != 1 ? blurAmount * 0.0095 : 0.0", "zoom",
                     1.0, active="int(blurType + 0.5) != 1", centered=True)
    s = radial_chain(g, "rs", z, "center", "int(blurType + 0.5) != 0 ? blurAmount * 0.0314159 : 0.0", "spin", 1.0,
                     active="int(blurType + 0.5) != 0")
    final = "#define opaqueSrc 0.0\n" + CXD + BLUR_POST + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = texture({s}, uv);
    float q_r = length((aurea_layer_uv(uv) - aurea_layer_uv(center)) * aurea.layer.xy) / max(length(aurea.layer.xy) * 0.5, 1.0);
    float q_k = smearFalloff > 0.0 ? smoothstep(0.0, smearFalloff * 0.01, q_r) : 1.0;
    return cxb_post(q_o, mix(q_o, q_b, q_k), uv);
}}
"""
    params = [E("blurType", "Blur Type", ["Zoom", "Spin", "Zoom and Spin"], 0), PT("center", "Center", (0.5, 0.5)),
              F("blurAmount", "Blur Amount", 12, 0, 100), F("smearFalloff", "Smear Falloff", 0, 0, 100)] + blur_tail()
    presets = [{"id": "warp", "name": "Warp Speed", "set": {"blurAmount": 40}},
               {"id": "spin", "name": "Spin", "set": {"blurType": 1, "blurAmount": 15}},
               {"id": "vortex", "name": "Vortex", "set": {"blurType": 2, "blurAmount": 25, "smearFalloff": 40}}]
    return fx("radial-blur", "CX Radial Blur", "BCC Radial Blur", "Blurs",
              "Zoom, spin or both around a centre: 3 passes x 16 jittered taps each (4096 effective samples) at "
              "full resolution, geometric zoom steps, smear falloff that keeps the centre sharp, threshold, maximum "
              "deviation, channels and apply modes.",
              params, g.final(final, [s]), margin=64, presets=presets)


# ================================================================ Tilt-Shift
TILT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    vec2 q_c = aurea_layer_uv(focusCenter) * aurea.layer.xy;
    vec2 q_v = fl_rot2(q_p - q_c, -focusAngle);
    int q_sh = int(focusShape + 0.5);
    float q_d = q_sh == 0 ? abs(q_v.y) : (q_sh == 1 ? length(q_v) : length(q_v * vec2(1.0, max(ellAspect * 0.01, 0.05))));
    float q_t = q_ease5((q_d - focusWidth * 0.5) / max(falloff, 1.0));
    vec4 q_b = tp_var(uv, maxBlur * 0.5 * q_t);
    vec4 q_s = aurea_unpremultiply(q_b);
    // bokeh-like highlight lift in the blurred zone
    q_s.rgb += max(q_s.rgb - hiThr * 0.01, 0.0) * hiBoost * 0.03 * q_t;
    vec3 q_e = q_tosrgb(min(q_s.rgb, vec3(1.0)));
    float q_l = dot(q_e, CXD_Y);
    q_e = max(mix(vec3(q_l), q_e, 1.0 + saturation * 0.01), 0.0);
    q_e = (q_e - 0.5) * (1.0 + contrast * 0.01) + 0.5 + brightness * 0.005;
    vec2 q_lu = aurea_layer_uv(uv) - 0.5;
    q_e *= 1.0 - vignette * 0.01 * smoothstep(0.3, 0.8, length(q_lu * vec2(aurea.layer.x / aurea.layer.y, 1.0)));
    vec4 q_r = vec4((q_tolin(clamp(q_e, 0.0, 1.0)) + max(q_s.rgb - 1.0, 0.0)) * q_s.a, q_s.a);
    if (showFocus > 0.5) q_r.rgb = mix(q_r.rgb, vec3(1.0, 0.2, 0.2) * q_r.a, 0.35 * (1.0 - q_t));
    return cx_mixo(q_r, texture(aurea_source, uv), mixOrig);
}
"""
ROT2 = "vec2 fl_rot2(vec2 q_p, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }\n"


def tilt_shift():
    g = G()
    cons, ins = blur_pyramid(g, "tp", "aurea_source", levels=7)
    params = [PT("focusCenter", "Focus Center", (0.5, 0.6)), A("focusAngle", "Focus Angle", 0),
              E("focusShape", "Focus Shape", ["Band", "Circle", "Ellipse"], 0),
              vis(F("ellAspect", "Ellipse Aspect", 200, 10, 1000), "focusShape", 2),
              F("focusWidth", "Focus Width", 160, 0, 4000), F("falloff", "Falloff", 320, 1, 4000),
              F("maxBlur", "Max Blur", 40, 0, 256), F("hiThr", "Highlight Threshold", 80, 0, 100),
              F("hiBoost", "Highlight Boost", 20, 0, 100), F("saturation", "Saturation", 25, -100, 200),
              F("contrast", "Contrast", 10, -100, 100), F("brightness", "Brightness", 0, -100, 100),
              F("vignette", "Vignette", 0, 0, 100), B("showFocus", "Show Focus Area", False), mixo_param()]
    presets = [{"id": "miniature", "name": "Miniature", "set": {"saturation": 45, "contrast": 20}},
               {"id": "spot", "name": "Spot Focus", "set": {"focusShape": 1, "focusWidth": 300, "vignette": 30}},
               {"id": "diagonal", "name": "Diagonal Band", "set": {"focusAngle": 30}}]
    return fx("tilt-shift", "CX Tilt-Shift", "BCC Tilt-Shift", "Blurs",
              "Miniature look with a continuously varying blur: 7 exact gaussian levels (2 to 128 px) blended per "
              "pixel by quintic distance from a focus band, circle or ellipse, highlight boost in the blurred zone, "
              "saturation, contrast, brightness, vignette and a focus overlay.",
              params, g.final(CXD + ROT2 + cons + TILT, ins), margin=128, presets=presets)


# ================================================================ Unsharp Mask
USM = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = us_blur(uv);
    vec4 q_so = aurea_unpremultiply(q_o); vec4 q_sb = aurea_unpremultiply(q_b);
    vec3 q_lin = q_so.rgb;
    vec3 q_e = q_tosrgb(min(q_so.rgb, vec3(1.0))); vec3 q_eb = q_tosrgb(min(q_sb.rgb, vec3(1.0)));
    vec3 q_d = int(usmChannel + 0.5) == 0 ? vec3(dot(q_e, CXD_Y) - dot(q_eb, CXD_Y)) : q_e - q_eb;
    float q_m = max(abs(q_d.r), max(abs(q_d.g), abs(q_d.b)));
    float q_k = smoothstep(usmThr * 0.002, usmThr * 0.003 + 1e-4, q_m);
    float q_l = dot(q_e, CXD_Y);
    float q_tone = mix(shadowAmt, highlightAmt, smoothstep(0.2, 0.8, q_l)) * 0.01;
    vec3 q_r = q_e + q_d * usmAmount * 0.01 * q_k * q_tone;
    // halo limit: keep the result inside the local min / max widened by the limit
    if (haloLimit < 100.0) {
        vec2 q_t = aurea_px_to_uv(vec2(max(usmRadius, 1.0)));
        vec3 q_mn = q_e; vec3 q_mx = q_e;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853982;
            vec3 q_n = q_tosrgb(min(aurea_unpremultiply(texture(aurea_source, uv + vec2(cos(q_a), sin(q_a)) * q_t)).rgb, vec3(1.0)));
            q_mn = min(q_mn, q_n); q_mx = max(q_mx, q_n);
        }
        float q_w = haloLimit * 0.003;
        q_r = clamp(q_r, q_mn - q_w, q_mx + q_w);
    }
    vec3 q_out = q_tolin(clamp(q_r, 0.0, 1.0)) + max(q_lin - 1.0, 0.0);
    vec4 q_res = vec4(q_out * q_o.a, q_o.a);
    if (int(applyMode + 0.5) != 0) q_res = cx_applym(q_o, q_res, applyMode, applyMix * 0.01);
    return cx_mixo(q_res, q_o, mixOrig);
}
"""


def unsharp_mask():
    g = G()
    cons, ins = gauss_stack(g, "us", "usmRadius", clamp_expr="true")
    params = [F("usmAmount", "Amount", 80, 0, 1000), F("usmRadius", "Radius", 1.5, 0.1, 200),
              F("usmThr", "Threshold", 0, 0, 100), E("usmChannel", "Sharpen Channel", ["Luminance", "RGB"], 0),
              F("haloLimit", "Halo Limit", 100, 0, 100), F("highlightAmt", "Highlight Amount", 100, 0, 200),
              F("shadowAmt", "Shadow Amount", 100, 0, 200),
              E("applyMode", "Apply Mode", CX_APPLY, AM["Normal"]), F("applyMix", "Apply Mix", 100, 0, 100), mixo_param()]
    presets = [{"id": "crisp", "name": "Crisp", "set": {"usmAmount": 120, "usmRadius": 1.0}},
               {"id": "local-contrast", "name": "Local Contrast", "set": {"usmAmount": 30, "usmRadius": 40}},
               {"id": "no-halo", "name": "No Halo", "set": {"usmAmount": 200, "haloLimit": 15}}]
    return fx("unsharp-mask", "CX Unsharp Mask", "BCC Unsharp Mask", "Blurs",
              "Unsharp mask on straight colour with an exact gaussian of any radius, threshold, luminance or RGB "
              "sharpening, halo limit (result kept within the local min / max), separate highlight and shadow "
              "amounts, apply modes and mix with original.",
              params, g.final(CXD + cons + USM, ins), presets=presets)


# ================================================================ Distortions
WARP_VIEW = [E("dView", "Output", ["Normal", "Grid", "Grid over Source"], 0),
             F("gridSize", "Grid Size", 40, 4, 400), F("gridWidth", "Grid Width", 1.5, 0.5, 10),
             C("gridColor", "Grid Color", "#FFFFFF")]


def pin_params():
    ps = [B("pinEdges", "Pin Edges", False), vis(F("pinEdgeW", "Edge Pin Width", 60, 1, 1000), "pinEdges", True)]
    for k in (1, 2):
        ps += [B(f"pin{k}On", f"Point Pin {k}", False)]
        ps += [vis(PT(f"pin{k}", f"Pin {k} Position", (0.25 * k, 0.5)), f"pin{k}On", True),
               vis(F(f"pin{k}R", f"Pin {k} Radius", 150, 1, 4000), f"pin{k}On", True)]
    return ps


PIN_EXPR = ("(pinEdges > 0.5 ? cxd_pinedge(q_p, pinEdgeW) : 1.0) * (pin1On > 0.5 ? cxd_pin(q_p, pin1, pin1R) : 1.0)"
            " * (pin2On > 0.5 ? cxd_pin(q_p, pin2, pin2R) : 1.0)")


def light_params(pfx="lt", on=False):
    ps = [B(f"{pfx}On", "Light On", on)]
    ps += visall([A(f"{pfx}Angle", "Light Angle", -45), A(f"{pfx}Elev", "Light Elevation", 45, 0, 90),
                  F(f"{pfx}Int", "Light Intensity", 50, 0, 200), C(f"{pfx}Color", "Light Color", "#FFFFFF"),
                  F(f"{pfx}Amb", "Ambient Light", 20, 0, 100), F(f"{pfx}Spec", "Light Focus", 50, 0, 100)],
                 f"{pfx}On", True)
    return ps


def visall(ps, c, e):
    return [vis(p, c, e) for p in ps]


def chroma_params():
    return [B("chromaOn", "Chromatic Separation", False),
            vis(F("chromaAmt", "Separation Amount", 10, 0, 100), "chromaOn", True)]


# Warp driver: each distortion defines  vec2 dw_disp(vec2 q_p, out float q_h)  (displacement in layer px of the
# sample position and a height for lighting). The shared main handles pins, chroma, light, edges and views.
WARP_MAIN = r"""
vec4 dw_sample(vec2 q_p, vec2 q_d, float q_k) { return cxd_at(q_p + q_d * q_k, int(edgeMode + 0.5)); }
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    float q_h;
    float q_pin = PINEXPR;
    vec2 q_d = dw_disp(q_p, q_h) * q_pin;
    vec4 q_c;
    if (chromaOn > 0.5) {
        float q_k = chromaAmt * 0.003;
        vec4 q_r = dw_sample(q_p, q_d, 1.0 + q_k); vec4 q_g = dw_sample(q_p, q_d, 1.0); vec4 q_b = dw_sample(q_p, q_d, 1.0 - q_k);
        q_c = vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
    } else q_c = dw_sample(q_p, q_d, 1.0);
    if (ltOn > 0.5) {
        float q_h1; float q_h2;
        dw_disp(q_p + vec2(1.0, 0.0), q_h1); dw_disp(q_p + vec2(0.0, 1.0), q_h2);
        vec2 q_gr = vec2(q_h1 - q_h, q_h2 - q_h) * q_pin;
        vec3 q_l = cxd_light(q_gr, ltAngle, ltElev, ltInt * 0.01, ltColor.rgb, ltAmb * 0.01, ltSpec * 0.01);
        q_c.rgb *= max(q_l, 0.0);
    }
    vec4 q_v = cxd_view(q_c, q_p + q_d, int(dView + 0.5), gridSize, gridWidth, gridColor.rgb);
    return cx_mixo(q_v, texture(aurea_source, uv), mixOrig);
}
""".replace("PINEXPR", PIN_EXPR)


def warp_effect(slug, name, orig, desc, params, body, presets, margin=60, extra_tex=None):
    ps = WARP_VIEW + params + light_params() + chroma_params() + \
        [E("edgeMode", "Edge Mode", EDGE4, 0)] + pin_params() + [mixo_param()]
    kw = dict(margin=margin, presets=presets)
    return fx(slug, name, orig, "Distortion", desc, ps, single(body + WARP_MAIN), **kw)


TURB = r"""
float tb_shape(vec2 q_p) {
    int q_m = int(modShape + 0.5);
    vec2 q_c = aurea_layer_uv(modCenter) * aurea.layer.xy;
    vec2 q_v = q_p - q_c;
    float q_s = max(modSize, 1.0);
    float q_t = aurea.time.x * modSpeed;
    float q_r;
    if (q_m == 1) return modLayer_connected ? dot(texture(modLayer, q_p / aurea.layer.xy).rgb, CXD_Y) : 1.0;
    if (q_m == 2) return q_fbm01(vec3(q_p / q_s, q_t * 0.3 + 5.0), 4);
    if (q_m == 3) return 0.5 + 0.5 * sin(length(q_v) / q_s * 6.2831853 - q_t * 6.2831853);
    if (q_m == 4) return 0.5 + 0.5 * sin(dot(q_v, vec2(cos(modAngle), sin(modAngle))) / q_s * 6.2831853 - q_t * 6.2831853);
    if (q_m == 5) { float q_a = fract((atan(q_v.y, q_v.x) - modAngle) / 6.2831853); return smoothstep(modPhase * 0.01 - 0.05, modPhase * 0.01 + 0.05, q_a); }
    if (q_m == 6) { q_r = length(q_v); return exp(-pow((q_r - modPhase * 0.01 * length(aurea.layer.xy) * 0.5) / q_s, 2.0)); }
    if (q_m == 7) return clamp(dot(q_v, vec2(cos(modAngle), sin(modAngle))) / q_s * 0.5 + 0.5, 0.0, 1.0);
    if (q_m == 8) return 1.0 - clamp(abs(dot(q_v, vec2(-sin(modAngle), cos(modAngle)))) / q_s, 0.0, 1.0);
    return 1.0;
}
vec2 tb_field(vec2 q_q, float q_t) {
    int q_oct = int(clamp(octaves, 1.0, 8.0) + 0.5);
    float q_g = clamp(roughness * 0.01, 0.2, 0.85);
    vec2 q_w = vec2(0.0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (float(q_i) >= feedback) break;
        q_w = vec2(q_fbm(vec3(q_q + q_w * 1.7, q_t), q_oct, q_g, lacunarity), q_fbm(vec3(q_q + q_w * 1.7 + 5.2, q_t + 3.1), q_oct, q_g, lacunarity));
    }
    return vec2(q_fbm(vec3(q_q + q_w * 2.0, q_t), q_oct, q_g, lacunarity), q_fbm(vec3(q_q + q_w * 2.0 + 31.7, q_t), q_oct, q_g, lacunarity)) * 1.4;
}
vec2 dw_disp(vec2 q_p, out float q_h) {
    float q_t = evolution + aurea.time.x * evolveSpeed * 0.25 + randomSeed * 17.0;
    vec2 q_c = aurea.layer.xy * 0.5;
    vec2 q_q = fl_rot2(q_p - q_c - texOffset * aurea.layer.xy, -texRotation) / max(turbScale, 1.0);
    q_q.x *= exp(-texAspect * 0.01);
    vec2 q_n = tb_field(q_q, q_t);
    float q_m = modShape > 0.5 ? mix(1.0, tb_shape(q_p), modAmount * 0.01) : 1.0;
    q_h = (q_n.x + q_n.y) * 0.5 * turbAmount * 0.01 * q_m * zDisp * 0.5;
    vec2 q_d = q_n * displacement * turbAmount * 0.01;
    // zoom and rotation turbulence: scale / rotate the lookup around the layer centre by the noise
    vec2 q_v = q_p - q_c;
    q_d += q_v * (exp(q_n.x * zoomTurb * 0.01 * turbAmount * 0.01) - 1.0);
    q_d += (fl_rot2(q_v, q_n.y * rotTurb * 0.0174533 * turbAmount * 0.01) - q_v);
    return -q_d * q_m;
}
"""


def turbulence():
    params = [F("displacement", "Displacement", 12, 0, 1000), F("zDisp", "Z Displacement", 0, 0, 200),
              F("turbScale", "Turbulence Scale", 220, 2, 4000), F("zoomTurb", "Zoom", 0, -100, 100),
              F("rotTurb", "Rotation", 0, -180, 180),
              PT("texOffset", "Texture Offset", (0.0, 0.0)), A("texRotation", "Texture Rotation", 0),
              F("texAspect", "Texture Aspect", 0, -200, 200),
              F("turbAmount", "Turbulence Amount", 100, 0, 200), F("feedback", "Feedback", 1, 0, 4),
              F("octaves", "Octaves", 5, 1, 8), F("roughness", "Roughness", 50, 20, 85),
              F("lacunarity", "Lacunarity", 2.0, 1.5, 3.5),
              E("modShape", "Modulation Shape", ["Off", "Layer", "Layered Noise", "Ripple", "Wave", "Radial Wipe",
                                                 "Ring", "Linear Gradient", "Distance to Line"], 0)]
    params += [vis(LI("modLayer", "Modulation Layer"), "modShape", 1)]
    params += [F("modAmount", "Modulation Amount", 100, 0, 100), PT("modCenter", "Modulation Center", (0.5, 0.5)),
               F("modSize", "Modulation Size", 200, 1, 4000), A("modAngle", "Modulation Angle", 0),
               F("modPhase", "Modulation Phase", 50, 0, 100), F("modSpeed", "Modulation Speed", 0, -10, 10),
               F("evolution", "Evolution", 0, -1000, 1000), F("evolveSpeed", "Evolution Speed", 1, 0, 20),
               I("randomSeed", "Random Seed", 0, 0, 9999)]
    presets = [{"id": "heat", "name": "Heat Haze", "set": {"displacement": 6, "turbScale": 60, "evolveSpeed": 6}},
               {"id": "liquid", "name": "Liquid", "set": {"displacement": 60, "feedback": 2, "ltOn": True}},
               {"id": "swirl", "name": "Swirl Noise", "set": {"rotTurb": 40, "displacement": 10}},
               {"id": "ring-mod", "name": "Ring Pulse", "set": {"modShape": 6, "modSpeed": 0.2}}]
    return warp_effect("turbulence", "CX Turbulence", "BCC Turbulence",
                       "Domain-warped fractal turbulence: displacement, Z displacement (lit relief), zoom and rotation "
                       "turbulence, texture offset / rotation / aspect, feedback iterations, octaves, roughness, "
                       "lacunarity, nine modulation shapes (layer, layered noise, ripple, wave, radial wipe, ring, "
                       "linear gradient, distance to line), evolution, seed, lighting, chromatic separation, edge "
                       "modes, pinning and grid views.",
                       params, ROT2 + TURB, presets, margin=100)


RIPPLE = r"""
float rp_wf(float q_x) {
    int q_w = int(waveForm + 0.5);
    float q_f = fract(q_x / 6.2831853);
    if (q_w == 1) return 1.0 - 4.0 * abs(q_f - 0.5);
    if (q_w == 2) return clamp(sin(q_x) * 4.0, -1.0, 1.0);
    if (q_w == 3) return 1.0 - 2.0 * q_f;
    return sin(q_x);
}
vec2 dw_disp(vec2 q_p, out float q_h) {
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_p - q_c;
    vec2 q_sd = vec2(cos(stretchAngle), sin(stretchAngle));
    q_v += q_sd * dot(q_v, q_sd) * (exp(-stretch * 0.01) - 1.0);
    float q_r = length(q_v); vec2 q_n = q_v / max(q_r, 1e-3);
    float q_t = aurea.time.x * speed * 6.2831853 + phase;
    float q_ch = chaos * 0.01 * q_noise(vec3(q_v / max(waveWidth * 2.0, 2.0), aurea.time.x * chaosWave * 0.2));
    float q_x = q_r / max(waveWidth, 1.0) * 6.2831853 - q_t + q_ch * 6.2831853 * chaosBlend * 0.01;
    float q_env = 1.0 - smoothstep(radius * (1.0 - falloff * 0.01), radius + 1.0, q_r);
    q_env *= smoothstep(insideRadius, insideRadius + waveWidth * 0.5 + 1.0, q_r);
    float q_w = rp_wf(q_x) * q_env;
    q_h = q_w * height * 0.05;
    float q_tw = twirl * 0.0174533 * q_env * (1.0 - q_r / max(radius, 1.0));
    vec2 q_tv = fl_rot2(q_v, q_tw) - q_v;
    vec2 q_perp = vec2(-q_n.y, q_n.x);
    return -(q_n * q_w * height + q_perp * rp_wf(q_x + 1.5708) * q_env * perpHeight) * waveDist * 0.01 - q_tv;
}
"""


def ripple():
    params = [B("alphaOnly", "Process Alpha Channel Only", False), F("radius", "Radius", 600, 1, 8000),
              PT("center", "Center Point", (0.5, 0.5)), F("height", "Height", 10, -300, 300),
              F("perpHeight", "Perpendicular Height", 0, -300, 300), F("waveWidth", "Wave Width", 40, 2, 2000),
              F("speed", "Speed", 1, -10, 10), A("phase", "Phase", 0), F("insideRadius", "Inside Radius", 0, 0, 4000),
              F("falloff", "Falloff", 60, 0, 100), F("chaos", "Chaos", 0, 0, 100), F("twirl", "Twirl", 0, -720, 720),
              E("waveForm", "WaveForm", ["Sine", "Triangle", "Square", "Sawtooth"], 0),
              F("chaosWave", "Chaos Wave", 1, 0, 10), F("chaosBlend", "Chaos Blend", 50, 0, 100),
              F("waveDist", "Wave Distortion", 100, 0, 400), F("stretch", "Stretch", 0, -200, 200),
              A("stretchAngle", "Stretch Angle", 0)]
    presets = [{"id": "pond", "name": "Pond Drop", "set": {"ltOn": True}},
               {"id": "shock", "name": "Shockwave", "set": {"insideRadius": 200, "radius": 320, "falloff": 20,
                                                            "height": 30, "chromaOn": True}},
               {"id": "chaos", "name": "Chaotic Water", "set": {"chaos": 60, "ltOn": True}}]
    body = ROT2 + RIPPLE
    eff = warp_effect("ripple", "CX Ripple", "BCC Ripple",
                      "Circular water ripples: radius with falloff and inside radius, height and perpendicular height, "
                      "wave width, speed, phase, sine / triangle / square / sawtooth waveform, chaos with its own wave "
                      "and blend, twirl, stretch at an angle, lighting (angle, elevation, colour, focus, ambient) from "
                      "the wave normal, chromatic separation, edge modes, pinning and grid views.",
                      params, body, presets, margin=60)
    # alpha-only option: distort just the matte
    eff["passes"] = single(body + WARP_MAIN.replace(
        "    vec4 q_v = cxd_view(", "    if (alphaOnly > 0.5) { vec4 q_s0 = texture(aurea_source, uv); q_c = vec4(aurea_unpremultiply(q_s0).rgb * q_c.a, q_c.a); }\n    vec4 q_v = cxd_view("))
    return eff


WAVE = r"""
float wv_f(float q_x, float q_ty) {
    int q_t = int(q_ty + 0.5);
    float q_f = fract(q_x / 6.2831853);
    if (q_t == 1) return 1.0 - 4.0 * abs(q_f - 0.5);
    if (q_t == 2) return clamp(sin(q_x) * 4.0, -1.0, 1.0);
    if (q_t == 3) return 1.0 - 2.0 * q_f;
    if (q_t == 4) return q_noise(vec3(q_x * 0.5, 1.0, 3.0)) * 1.5;
    return sin(q_x);
}
vec2 wv_one(vec2 q_p, float q_on, float q_ty, float q_amp, float q_len, float q_dir, float q_sp, float q_ph, float q_perp, inout float q_h) {
    if (q_on < 0.5) return vec2(0.0);
    vec2 q_d = vec2(cos(q_dir), sin(q_dir));
    vec2 q_n = vec2(-q_d.y, q_d.x);
    float q_x = dot(q_p - aurea_layer_uv(wvOrigin) * aurea.layer.xy, q_d) / max(q_len, 1.0) * 6.2831853 - aurea.time.x * q_sp * 6.2831853 + q_ph;
    float q_w = wv_f(q_x, q_ty);
    q_h += q_w * q_amp * 0.05;
    return mix(q_n, q_d, q_perp) * q_w * q_amp;
}
vec2 dw_disp(vec2 q_p, out float q_h) {
    q_h = 0.0;
    vec2 q_s = vec2(0.0);
    q_s += wv_one(q_p, w1On, w1Type, w1Amp, w1Len, w1Dir, w1Speed, w1Phase, w1Perp, q_h);
    q_s += wv_one(q_p, w2On, w2Type, w2Amp, w2Len, w2Dir, w2Speed, w2Phase, w2Perp, q_h);
    q_s += wv_one(q_p, w3On, w3Type, w3Amp, w3Len, w3Dir, w3Speed, w3Phase, w3Perp, q_h);
    return -q_s * globalAmp * 0.01;
}
"""


def wave():
    params = [F("globalAmp", "Global Amplitude", 100, 0, 400), PT("wvOrigin", "Origin", (0.5, 0.5))]
    defs = {1: (True, 12, 120, 0), 2: (False, 6, 60, 90), 3: (False, 3, 30, 45)}
    for k, (on, amp, ln, d) in defs.items():
        params += [B(f"w{k}On", f"Wave {k} On", on)]
        params += visall([E(f"w{k}Type", f"Wave {k} Waveform", ["Sine", "Triangle", "Square", "Sawtooth", "Noise"], 0),
                          F(f"w{k}Amp", f"Wave {k} Amplitude", amp, 0, 1000), F(f"w{k}Len", f"Wave {k} Wavelength", ln, 2, 8000),
                          A(f"w{k}Dir", f"Wave {k} Direction", d), F(f"w{k}Speed", f"Wave {k} Speed", 0.5, -10, 10),
                          A(f"w{k}Phase", f"Wave {k} Phase", 0), F(f"w{k}Perp", f"Wave {k} Longitudinal", 0, 0, 1)],
                         f"w{k}On", True)
    presets = [{"id": "flag", "name": "Flag", "set": {"w2On": True, "ltOn": True}},
               {"id": "cross", "name": "Cross Waves", "set": {"w2On": True, "w2Amp": 12, "w2Len": 120}},
               {"id": "jelly", "name": "Jelly", "set": {"w1Type": 4, "w1Amp": 20}}]
    return warp_effect("wave", "CX Wave", "BCC Wave",
                       "Three independent travelling waves (sine, triangle, square, sawtooth, noise) with amplitude, "
                       "wavelength, direction, speed, phase and transverse / longitudinal mix, a global amplitude and "
                       "origin, lighting from the wave relief, chromatic separation, edge modes, pinning and grid "
                       "views.", params, WAVE, presets, margin=80)


BULGE = r"""
vec2 dw_disp(vec2 q_p, out float q_h) {
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = fl_rot2(q_p - q_c, -bulgeRot);
    vec2 q_r = vec2(max(radiusX, 1.0), max(radiusY, 1.0));
    vec2 q_q = q_v / q_r;
    float q_d = length(q_q);
    vec2 q_s = q_q;
    q_h = 0.0;
    if (q_d < 1.0) {
        if (int(bulgeMode + 0.5) == 1) {
            // spherize: refract through a sphere cap of the given strength
            float q_z = sqrt(max(1.0 - q_d * q_d, 0.0));
            float q_k = mix(1.0, asin(clamp(q_d, 0.0, 1.0)) / max(q_d, 1e-4) * 0.6366198, clamp(amount * 0.01, -1.0, 1.0));
            q_s = q_q * (amount >= 0.0 ? q_k : 1.0 / max(2.0 - q_k, 0.2));
            q_h = q_z * amount * 0.4;
        } else {
            float q_f = 1.0 - q_d * q_d; q_f = q_f * q_f;
            float q_a = amount * 0.01;
            float q_k = q_a >= 0.0 ? 1.0 / (1.0 + q_a * q_f) : 1.0 - q_a * q_f * 0.9;
            q_s = q_q * q_k;
            q_h = q_f * q_a * 40.0;
        }
    }
    vec2 q_src = q_c + fl_rot2(q_s * q_r, bulgeRot);
    return q_src - q_p;
}
"""


def bulge():
    params = [E("bulgeMode", "Bulge Mode", ["Bulge", "Spherize"], 0), PT("center", "Center", (0.5, 0.5)),
              F("radiusX", "Radius X", 260, 1, 8000), F("radiusY", "Radius Y", 260, 1, 8000),
              A("bulgeRot", "Rotation", 0), F("amount", "Amount", 80, -100, 400)]
    presets = [{"id": "lens", "name": "Magnifier", "set": {"amount": 150, "ltOn": True}},
               {"id": "pinch", "name": "Pinch", "set": {"amount": -80}},
               {"id": "sphere", "name": "Glass Sphere", "set": {"bulgeMode": 1, "amount": 90, "ltOn": True,
                                                                "chromaOn": True}}]
    return warp_effect("bulge", "CX Bulge", "BCC Bulge",
                       "Elliptical bulge or pinch with a C1 falloff, or spherize (refraction through a sphere cap), "
                       "with rotation, lighting from the surface (highlight and ambient), chromatic separation, edge "
                       "modes, pinning and grid views; sharp bicubic resampling where it magnifies.",
                       params, ROT2 + BULGE, presets, margin=0)


FISH = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_R = length(aurea.layer.xy) * 0.5;
    vec2 q_q = (q_p - q_c) / q_R / max(zoom * 0.01, 0.05);
    q_q.x *= exp(fishAspect * 0.01);
    float q_r2 = dot(q_q, q_q);
    float q_a = amount * 0.01;
    vec3 q_k = vec3(1.0 + chroma * 0.004, 1.0, 1.0 - chroma * 0.004);
    vec4 q_out = vec4(0.0);
    int q_em = int(edgeMode + 0.5);
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_f;
        if (int(lensType + 0.5) == 1) { float q_r = sqrt(q_r2); q_f = q_r > 1e-4 ? tan(clamp(q_r * q_a * 1.4, 0.0, 1.5)) / max(q_r * q_a * 1.4, 1e-4) : 1.0; if (q_a < 0.0) q_f = 1.0 / max(q_f, 0.1); }
        else q_f = 1.0 + q_a * q_r2 + q_a * q_a * 0.25 * q_r2 * q_r2;
        q_f *= q_k[q_i];
        vec2 q_sp = q_c + q_q * q_f * q_R / vec2(exp(fishAspect * 0.01), 1.0);
        vec4 q_s = q_em == 4 ? cxd_at(q_sp, 0) : cxd_at(q_sp, q_em);
        if (q_i == 0) q_out.r = q_s.r; else if (q_i == 1) { q_out.g = q_s.g; q_out.a = q_s.a; } else q_out.b = q_s.b;
    }
    q_out *= 1.0 - fishVig * 0.01 * smoothstep(0.2, 1.2, q_r2);
    if (q_em == 4) q_out = q_out + vec4(fillColor.rgb, 1.0) * (1.0 - q_out.a);
    return cx_mixo(q_out, texture(aurea_source, uv), mixOrig);
}
"""


def fish_eye():
    params = [PT("center", "Center", (0.5, 0.5)), E("lensType", "Lens Type", ["Polynomial", "Fisheye (tan)"], 0),
              F("amount", "Amount", 35, -90, 300), F("zoom", "Zoom", 100, 10, 400), F("fishAspect", "Aspect", 0, -100, 100),
              F("chroma", "Chromatic Aberration", 0, 0, 100), F("fishVig", "Vignette", 0, 0, 100),
              E("edgeMode", "Edge Mode", EDGE4 + ["Fill Color"], 0),
              vis(C("fillColor", "Fill Color", "#000000"), "edgeMode", 4), mixo_param()]
    presets = [{"id": "gopro", "name": "Action Cam", "set": {"amount": 60, "zoom": 85, "fishVig": 30}},
               {"id": "pincushion", "name": "Pincushion", "set": {"amount": -35}},
               {"id": "peephole", "name": "Peephole", "set": {"lensType": 1, "amount": 120, "fishVig": 80, "chroma": 30}}]
    return fx("fish-eye", "CX Fish Eye", "BCC Fish Eye", "Distortion",
              "Lens distortion: polynomial barrel / pincushion with a 4th-order term or a true tangent fisheye, zoom "
              "compensation, aspect, lateral chromatic aberration, vignette and edge modes including a fill colour.",
              params, single(FISH), presets=presets)


PRISM = r"""
vec3 pr_col(float q_t) {
    vec3 q_a = shortColor.rgb; vec3 q_b = midColor.rgb; vec3 q_c = longColor.rgb;
    return q_t < 0.5 ? mix(q_a, q_b, q_t * 2.0) : mix(q_b, q_c, q_t * 2.0 - 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    vec2 q_c = aurea_layer_uv(rotCenter) * aurea.layer.xy;
    float q_n = clamp(sampleCount, 3.0, 64.0);
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_a = 0.0;
    float q_j = q_jit0();
    int q_em = int(outsidePattern + 0.5);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (float(q_i) >= q_n) break;
        float q_t = (float(q_i) + q_j) / q_n;
        float q_s = exp(mix(log(max(startDepth * 0.01, 0.05)), log(max(endDepth * 0.01, 0.05)), q_t));
        float q_an = mix(startAngle, endAngle, q_t);
        vec2 q_sp = q_c + fl_rot2(q_p - q_c, -q_an) / q_s;
        vec4 q_sm = cxd_at(q_sp, q_em);
        vec3 q_w = pr_col(q_t);
        q_acc += aurea_unpremultiply(q_sm).rgb * q_sm.a * q_w; q_ws += q_w; q_a += q_sm.a;
    }
    vec3 q_rgb = q_acc / max(q_ws, vec3(1e-4));
    float q_al = q_a / q_n;
    vec4 q_r = vec4(q_rgb, clamp(max(q_al, max(q_rgb.r, max(q_rgb.g, q_rgb.b))), 0.0, 1.0));
    return cx_mixo(q_r, texture(aurea_source, uv), mixOrig);
}
"""


def prism():
    params = [F("sampleCount", "Sample Count", 24, 3, 64), F("startDepth", "Starting Depth", 100, 5, 400),
              F("endDepth", "Ending Depth", 106, 5, 400), PT("rotCenter", "Rotation Center", (0.5, 0.5)),
              A("startAngle", "Starting Angle", 0), A("endAngle", "Ending Angle", 0),
              C("shortColor", "Short Color", "#2040FF"), C("midColor", "Mid Color", "#20FF40"),
              C("longColor", "Long Color", "#FF2020"), E("outsidePattern", "Outside Pattern", EDGE4, 0), mixo_param()]
    presets = [{"id": "lens-fringe", "name": "Lens Fringe", "set": {"endDepth": 103}},
               {"id": "spectral-zoom", "name": "Spectral Zoom", "set": {"endDepth": 125, "sampleCount": 48}},
               {"id": "twist", "name": "Spectral Twist", "set": {"endDepth": 100, "endAngle": 6}}]
    return fx("prism", "CX Prism", "BCC Prism", "Distortion",
              "Spectral dispersion: up to 64 jittered samples spread between a starting and ending depth (zoom) and "
              "angle around a rotation centre, weighted by a three-colour short / mid / long spectrum that sums to "
              "white, so edges split into continuous rainbows; outside pattern modes.",
              params, single(ROT2 + PRISM), margin=60, presets=presets)


DISP_COMMON = r"""
float dm_ch(vec4 q_s, int q_i) {
    vec4 q_u = aurea_unpremultiply(q_s);
    if (q_i == 0) return q_u.r; if (q_i == 1) return q_u.g; if (q_i == 2) return q_u.b;
    if (q_i == 3) return q_s.a; if (q_i == 4) return dot(q_u.rgb, CXD_Y);
    if (q_i == 5) { float q_mx = max(q_u.r, max(q_u.g, q_u.b)); float q_mn = min(q_u.r, min(q_u.g, q_u.b)); return q_mx - q_mn; }
    return 0.5;
}
vec4 dm_map(vec2 q_l) {
    int q_ed = int(mapEdge + 0.5);
    vec2 q_ml = (q_l - 0.5) / max(mapScale * 0.01, 0.01) + 0.5 - mapOffset;
    if (mapBehavior > 0.5) q_ml = q_ml * max(mapTile, 1.0);
    q_ml = q_ed == 0 ? fract(q_ml) : (q_ed == 1 ? 1.0 - abs(1.0 - mod(q_ml, 2.0)) : clamp(q_ml, 0.0, 1.0));
    vec4 q_m = mapLayer_connected ? texture(mapLayer, q_ml) : texture(aurea_source, aurea_uv_from_layer(q_ml));
    if (mapBlur > 0.0) {
        vec2 q_t = vec2(mapBlur) / aurea.layer.xy;
        vec4 q_s = q_m * 2.0;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853982;
            vec2 q_o = q_ml + vec2(cos(q_a), sin(q_a)) * q_t;
            q_s += mapLayer_connected ? texture(mapLayer, q_o) : texture(aurea_source, aurea_uv_from_layer(q_o));
        }
        q_m = q_s / 10.0;
    }
    return q_m;
}
float dm_proc(float q_v) {
    q_v = (q_v - 0.5) * (1.0 + mapContrast * 0.01) + 0.5 + mapBright * 0.005;
    if (mapInvert > 0.5) q_v = 1.0 - q_v;
    int q_z = int(zeroPoint + 0.5);
    return q_z == 0 ? q_v - 0.5 : (q_z == 1 ? q_v : q_v - 1.0);
}
// blocky glitch offsets (block damage and shifts), in layer px
vec2 dm_glitch(vec2 q_p) {
    if (glitchOn < 0.5) return vec2(0.0);
    float q_fr = floor(aurea.time.x * max(glitchRate, 0.0));
    vec2 q_bs = vec2(max(blockW, 2.0), max(blockH, 2.0));
    vec2 q_cell = floor(q_p / q_bs);
    vec3 q_h = q_hash3(vec3(q_cell, q_fr + glitchSeed));
    float q_on = step(1.0 - glitchAmt * 0.01, q_h.x);
    float q_row = q_hash3(vec3(0.0, floor(q_p.y / q_bs.y), q_fr + glitchSeed + 7.0)).x;
    vec2 q_o = vec2((q_h.y - 0.5) * 2.0 * glitchShiftX, (q_h.z - 0.5) * 2.0 * glitchShiftY) * q_on;
    q_o.x += step(1.0 - glitchAmt * 0.005, q_row) * (q_row - 0.5) * glitchShiftX * 3.0;
    return q_o;
}
"""
DISP_PARAMS_MAP = [LI("mapLayer", "Map Layer"), F("mapScale", "Map Scale", 100, 1, 1000),
                   PT("mapOffset", "Map Offset", (0.0, 0.0)), E("mapBehavior", "Map Behavior", ["Stretch", "Tile"], 0),
                   F("mapTile", "Tiles", 2, 1, 50), E("mapEdge", "Map Edges", ["Tile", "Reflect", "Clamp"], 2),
                   F("mapBlur", "Map Blur", 2, 0, 50), F("mapContrast", "Map Contrast", 0, -100, 300),
                   F("mapBright", "Map Brightness", 0, -100, 100), B("mapInvert", "Invert Map", False),
                   E("zeroPoint", "Zero Point", ["Middle Gray", "Black", "White"], 0)]
DISP_PARAMS_GLITCH = [B("glitchOn", "Block Damage", False)] + [
    vis(p, "glitchOn", True) for p in
    [F("glitchAmt", "Block Damage Amount", 20, 0, 100), F("blockW", "Block Width", 48, 2, 1000),
     F("blockH", "Block Height", 16, 2, 1000), F("glitchShiftX", "Shift X", 30, 0, 1000),
     F("glitchShiftY", "Shift Y", 0, 0, 1000), F("glitchRate", "Glitch Rate", 12, 0, 60),
     I("glitchSeed", "Glitch Seed", 0, 0, 9999)]]
CHANNELS = ["Red", "Green", "Blue", "Alpha", "Luminance", "Saturation", "Off"]
INTERP = ["Triangle", "Quadratic", "Cubic", "Catmull-Rom", "Gaussian", "Mitchell", "Sinc"]

DISPMAP = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_m = dm_map(q_l);
    vec2 q_d = vec2(dm_proc(dm_ch(q_m, int(hChannel + 0.5))), dm_proc(dm_ch(q_m, int(vChannel + 0.5))));
    if (int(hChannel + 0.5) == 6) q_d.x = 0.0;
    if (int(vChannel + 0.5) == 6) q_d.y = 0.0;
    q_d *= 2.0 * vec2(maxH, maxV) * dispScale * 0.01;
    q_d += dm_glitch(q_p);
    float q_pin = PINEXPR;
    vec2 q_sp = q_p - q_d * q_pin;
    int q_em = int(edgeMode + 0.5);
    vec4 q_c;
    if (int(interp + 0.5) == 0 || int(interp + 0.5) == 4) {
        vec2 q_lu = cxd_edge(q_sp / aurea.layer.xy, q_em);
        q_c = texture(aurea_source, aurea_uv_from_layer(q_lu));
        if (q_em == 0) q_c *= q_inl(aurea_uv_from_layer(q_lu));
    } else q_c = cxd_at(q_sp, q_em);
    vec4 q_v = cxd_view(q_c, q_sp, int(dView + 0.5), gridSize, gridWidth, gridColor.rgb);
    return cx_mixo(q_v, texture(aurea_source, uv), mixOrig);
}
""".replace("PINEXPR", PIN_EXPR)

POLAR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cxd_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec4 q_m = dm_map(aurea_layer_uv(uv));
    float q_rd = dm_proc(dm_ch(q_m, int(rChannel + 0.5))) * 2.0;
    float q_ad = dm_proc(dm_ch(q_m, int(aChannel + 0.5))) * 2.0;
    if (int(rChannel + 0.5) == 6) q_rd = 0.0;
    if (int(aChannel + 0.5) == 6) q_ad = 0.0;
    vec2 q_v = q_p - q_c; float q_r = length(q_v); float q_a = atan(q_v.y, q_v.x);
    float q_pin = PINEXPR;
    q_r = max(q_r - q_rd * radialAmt * dispScale * 0.01 * q_pin, 0.0);
    q_a -= q_ad * angularAmt * 0.0174533 * dispScale * 0.01 * q_pin;
    q_a += twist * 0.0174533 * (q_r / max(length(aurea.layer.xy) * 0.5, 1.0)) * q_pin;
    vec2 q_sp = q_c + vec2(cos(q_a), sin(q_a)) * q_r + dm_glitch(q_p);
    vec4 q_cc = cxd_at(q_sp, int(edgeMode + 0.5));
    vec4 q_vv = cxd_view(q_cc, q_sp, int(dView + 0.5), gridSize, gridWidth, gridColor.rgb);
    return cx_mixo(q_vv, texture(aurea_source, uv), mixOrig);
}
""".replace("PINEXPR", PIN_EXPR)


def displacement_map():
    params = WARP_VIEW + [E("interp", "Interpolation", INTERP, 3)] + DISP_PARAMS_MAP + \
        [E("hChannel", "Horizontal From", CHANNELS, 4), F("maxH", "Max Horizontal", 12, -2000, 2000),
         E("vChannel", "Vertical From", CHANNELS, 4), F("maxV", "Max Vertical", 12, -2000, 2000),
         F("dispScale", "Displacement Scale", 100, 0, 400)] + DISP_PARAMS_GLITCH + \
        [E("edgeMode", "Edge Mode", EDGE4, 0)] + pin_params() + [mixo_param()]
    presets = [{"id": "glass", "name": "Frosted Glass", "set": {"maxH": 6, "maxV": 6, "mapBlur": 0}},
               {"id": "glitch", "name": "Datamosh Blocks", "set": {"glitchOn": True, "maxH": 0, "maxV": 0}},
               {"id": "emboss-shift", "name": "Channel Shift", "set": {"hChannel": 0, "vChannel": 2, "maxH": 20}}]
    return fx("displacement-map", "CX Displacement Map", "BCC Displacement Map", "Distortion",
              "Displacement driven by a map layer (or the layer itself): any of seven channels per axis, max "
              "horizontal / vertical and a global scale, map scale, offset, stretch or tile, map edges, blur, "
              "contrast, brightness, invert and zero point, block damage glitches with shifts, interpolation choice, "
              "edge modes, pinning and grid views.",
              params, single(DISP_COMMON + DISPMAP), presets=presets)


def polar_displacement():
    params = WARP_VIEW + [PT("center", "Center", (0.5, 0.5))] + DISP_PARAMS_MAP + \
        [E("rChannel", "Radial From", CHANNELS, 4), F("radialAmt", "Radial Amount", 10, -2000, 2000),
         E("aChannel", "Angular From", CHANNELS, 4), F("angularAmt", "Angular Amount", 2, -360, 360),
         F("twist", "Twist", 0, -720, 720), F("dispScale", "Displacement Scale", 100, 0, 400)] + DISP_PARAMS_GLITCH + \
        [E("edgeMode", "Edge Mode", EDGE4, 0)] + pin_params() + [mixo_param()]
    presets = [{"id": "vortex", "name": "Vortex", "set": {"twist": 180, "radialAmt": 0, "angularAmt": 0}},
               {"id": "radial-ripple", "name": "Radial Relief", "set": {"radialAmt": 40, "angularAmt": 0}},
               {"id": "shatter", "name": "Radial Shatter", "set": {"glitchOn": True, "angularAmt": 10}}]
    return fx("polar-displacement", "CX Polar Displacement", "BCC Polar Displacement", "Distortion",
              "Displacement in polar coordinates around a centre: radial and angular amounts from any map channel, "
              "twist growing with the radius, the same map processing as Displacement Map (scale, offset, tile, "
              "edges, blur, contrast, invert, zero point), block damage glitches, edge modes, pinning and grid views.",
              params, single(DISP_COMMON + POLAR), presets=presets)


EFFECTS = [gaussian_blur(), directional_blur(), lens_blur(), radial_blur(), tilt_shift(), unsharp_mask(),
           turbulence(), ripple(), wave(), bulge(), fish_eye(), prism(), polar_displacement(), displacement_map()]
