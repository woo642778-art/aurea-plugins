"""SX Render / Transitions (v3): counterparts of the Sapphire render generators, dissolves and wipes.

Control names, defaults, ranges and menus follow the public Sapphire AE documentation (interface facts only);
the maths is written independently. Units (assumption, see README): frequencies count cycles across the layer
width, widths and softness are in units of 0.1 x layer width, positions use the Sapphire centred frame (sp()).

Generators share one colour pipeline: Pre Scale Lights / Pre Offset Darks shape the raw pattern value, a colour
ramp runs from Color0 through up to three enabled Mid Colors to Color1 x Brightness1 (Offset0 moves where the
ramp starts), then Scale Lights, Offset Darks, Hue Shift and Saturation; the result combines with the source
(X Only, Mult, Add, Screen, Difference, Overlay) with Input / Output Opacity menus and a Mask input.
Transitions go from this layer (front) to the Back input. Wipes compute a pattern field and its gradient
analytically, so the edge is a signed distance in layer px: Edge Softness is a true feather, the border is an
exact band and the border glow is an analytic per-channel falloff of that distance (no blur passes).
"""
from lib import F, A, PT, C, B, E, LI, vis
from qlib import Graph, gauss_stack, gauss_hv, bloom_stack
from cx_film import T_BN
from sx_common import LIBS, sp, rgb, mask_params, MASK_FN, opacity_param, fx as sx_fx

OPAC_IN = ["All Opaque", "Normal", "As Premult"]
OPAC_OUT = ["All Opaque", "Copy From Input"]
TDIR_D = ["Dissolve Off to Bg", "Dissolve On from Bg", "Auto Trans"]
TDIR_W = ["Wipe Off to Bg", "Wipe On from Bg", "Auto Trans"]
FILTERS = ["Box", "Triangle", "Gauss"]
WRAP = ["No", "Tile", "Reflect"]


def G():
    return Graph(libs=LIBS)


def XY(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": list(default)}


# ================================================================ Generator colour pipeline
def ramp_params(c1="Color1", c1_id="color1", c1_def=(1, 1, 1), c0="Color0", c0_id="color0", c0_def=(0, 0, 0),
                bright=("brightness1", "Brightness1"), offset0=True, pre=True):
    ps = []
    if pre:
        ps += [F("preScale", "Pre Scale Lights", 1, 0, 10), F("preOffset", "Pre Offset Darks", 0, -4, 4)]
    if bright:
        ps.append(F(bright[0], bright[1], 1, 0, 10))
    ps += [C(c1_id, c1, rgb(*c1_def)),
           B("midEn1", "Mid Color1 Enable", False), vis(C("midColor1", "Mid Color1", rgb(0.7, 0.7, 0.7)), "midEn1", True),
           B("midEn2", "Mid Color2 Enable", False), vis(C("midColor2", "Mid Color2", rgb(0.5, 0.5, 0.5)), "midEn2", True),
           B("midEn3", "Mid Color3 Enable", False), vis(C("midColor3", "Mid Color3", rgb(0.2, 0.2, 0.2)), "midEn3", True),
           C(c0_id, c0, rgb(*c0_def))]
    if offset0:
        ps.append(F("offset0", "Offset0", 0, -4, 1))
    return ps


def post_params():
    return [F("scaleLights", "Scale Lights", 1, 0, 10), F("offsetDarks", "Offset Darks", 0, -8, 2),
            F("hueShift", "Hue Shift", 0, -10, 10), F("saturation", "Saturation", 1, -2, 8)]


def comb_params(word, default=0):
    return [F("bgBright", "Bg Brightness", 1, 0, 4),
            E("combine", "Combine", [f"{word} Only", "Mult", "Add", "Screen", "Difference", "Overlay"], default),
            E("inOpacity", "Input Opacity", OPAC_IN, 1), E("outOpacity", "Output Opacity", OPAC_OUT, 1)] + mask_params("Mask")


def ramp_glsl(c1_id="color1", c0_id="color0", bright="brightness1", offset0=True):
    off = "q_v = clamp((q_v - offset0) / max(1.0 - offset0, 0.01), 0.0, 1.0);" if offset0 else ""
    br = f"mix(1.0, {bright}, q_v)" if bright else "1.0"
    return f"""
// Colour ramp Color0 -> enabled Mid Colors (3, 2, 1) -> Color1, interpolated in display space.
vec3 gn_ramp(float q_v) {{
    q_v = clamp(q_v, 0.0, 1.0);
    {off}
    vec3 q_s[5]; int q_n = 0;
    q_s[0] = q_tosrgb({c0_id}.rgb); q_n = 1;
    if (midEn3 > 0.5) {{ q_s[q_n] = q_tosrgb(midColor3.rgb); q_n += 1; }}
    if (midEn2 > 0.5) {{ q_s[q_n] = q_tosrgb(midColor2.rgb); q_n += 1; }}
    if (midEn1 > 0.5) {{ q_s[q_n] = q_tosrgb(midColor1.rgb); q_n += 1; }}
    q_s[q_n] = q_tosrgb({c1_id}.rgb); q_n += 1;
    float q_x = q_v * float(q_n - 1);
    int q_i = min(int(floor(q_x)), q_n - 2);
    vec3 q_c = mix(q_s[q_i], q_s[q_i + 1], q_x - float(q_i));
    return q_tolin(clamp(q_c + gn_dither(), 0.0, 1.0)) * {br};
}}
"""


POST = r"""
vec3 gn_post(vec3 q_c) {
    q_c = q_c * scaleLights + offsetDarks * 0.1;
    q_c = sx_hue(max(q_c, 0.0), hueShift);
    return sx_sat(q_c, saturation);
}
"""

GEN = MASK_FN + r"""
float gn_dither() {
    vec2 q_bo = floor(q_hash3(vec3(aurea.time.y, 5.0, 9.0)).xy * 128.0);
    return (textureLod(bnTex, (gl_FragCoord.xy + q_bo) / 128.0, 0.0).r - 0.5) / 255.0;
}
vec2 gn_cf(vec2 uv) { vec2 q_l = aurea_layer_uv(uv); return vec2(q_l.x - 0.5, (0.5 - q_l.y) * aurea.layer.y / max(aurea.layer.x, 1.0)); }
// q_g: linear generator colour (straight); composite with the source per Combine / opacity menus and Mask.
vec4 gn_out(vec3 q_g, vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_in = q_src;
    int q_io = int(inOpacity + 0.5);
    if (q_io == 0) q_in = vec4(aurea_unpremultiply(q_src).rgb, 1.0);
    float q_a = int(outOpacity + 0.5) == 0 ? 1.0 : q_in.a;
    int q_cm = int[6](5, 0, 1, 2, 3, 4)[clamp(int(combine + 0.5), 0, 5)];
    vec3 q_b = q_in.rgb * bgBright;
    vec3 q_rgb = q_cm == 5 ? q_g * q_a : sx_comb(q_b, q_g * q_a, q_cm);
    vec4 q_r = vec4(max(q_rgb, 0.0), q_a);
    if (q_io == 2) q_r.a = max(q_r.a, clamp(sx_mx(q_r.rgb), 0.0, 1.0));
    return mix(q_src, q_r, sx_mask(uv));
}
"""


def gen(slug, name, orig, desc, params, body, presets=None, margin=0):
    kw = dict(textures=dict(T_BN))
    if presets:
        kw["presets"] = presets
    if margin:
        kw["margin"] = margin
    return sx_fx(slug, name, orig, "Render", desc, params, passes=G().final(GEN + body), **kw)


# ---------------------------------------------------------------- Clouds
CLOUDS = POST + ramp_glsl() + r"""
// Fractal sum where each octave boils at its own rate: Boil Details moves boiling toward the fine octaves.
float cl_fbm(vec2 q_p, float q_t, float q_sd) {
    float q_s = 0.0; float q_a = 1.0; float q_n = 0.0;
    bool q_boil = boilMode > 0.5;
    for (int q_k = 0; q_k < 9; ++q_k) {
        float q_o = float(q_k) / 8.0;
        float q_bt = q_boil ? q_t * boilSpeed * mix(1.0, 0.15 + 1.7 * q_o, clamp(boilDetails, 0.0, 1.0)) : 0.0;
        q_s += q_a * q_noise(vec3(q_p, q_bt + q_sd + float(q_k) * 3.1));
        q_n += q_a;
        q_p = mat2(0.8, -0.6, 0.6, 0.8) * q_p * 2.03 + vec2(17.13, 9.71);
        q_a *= 0.52;
    }
    return q_s / q_n;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_f = gn_cf(uv);
    float q_sd = seed * 37.0;
    vec2 q_q = q_f * frequency * vec2(max(freqRelX, 0.01), 1.0) - (shiftStart + shiftSpeed * aurea.time.x);
    // light domain warp keeps the billows from looking like plain noise
    vec2 q_w = vec2(q_noise(vec3(q_q * 0.6, q_sd + 11.0)), q_noise(vec3(q_q * 0.6 + 5.2, q_sd + 23.0)));
    float q_n = cl_fbm(q_q + 0.35 * q_w, aurea.time.x, q_sd);
    float q_v = clamp(0.5 + q_n * 0.95, 0.0, 1.0);
    q_v = q_v * preScale + preOffset * 0.1;
    return gn_out(gn_post(gn_ramp(q_v)), uv);
}
"""


def clouds():
    params = ([F("frequency", "Frequency", 2, 0.01, 100), F("freqRelX", "Frequency Rel X", 0.4, 0.01, 10),
               F("seed", "Seed", 0.234, 0, 100), B("boilMode", "Boiling Mode", False),
               vis(F("boilDetails", "Boil Details", 0.55, 0, 1), "boilMode", True),
               vis(F("boilSpeed", "Boil Speed", 1, -20, 20), "boilMode", True),
               XY("shiftStart", "Shift Start", (0, 0)), XY("shiftSpeed", "Shift Speed", (0.5, 0))]
              + ramp_params() + post_params() + comb_params("Clouds"))
    presets = [{"id": "sky", "name": "Blue Sky", "set": {"color0": "#2D5FA8", "color1": "#FFFFFF", "preScale": 1.2}},
               {"id": "storm", "name": "Storm", "set": {"color0": "#15181E", "color1": "#9AA3AE", "boilMode": True, "frequency": 3}},
               {"id": "smoke", "name": "Smoke Layer", "set": {"combine": 3, "color1": "#C8C8C8", "freqRelX": 0.7}},
               {"id": "sunset", "name": "Sunset Bands", "set": {"midEn2": True, "midColor2": "#F08A3C", "color0": "#2B1640", "color1": "#FFE2B0"}}]
    return gen("clouds", "SX Clouds", "S_Clouds",
               "Fractal clouds: a lightly domain-warped 9-octave noise with rotated octaves, horizontal stretch "
               "(Frequency Rel X), drift (shift start / speed) and an optional boiling mode where fine or coarse "
               "detail evolves at its own rate; colours from the shared ramp (Color0, up to three mid colours, "
               "Color1), post tone controls and combine with the source.",
               params, CLOUDS, presets)


# ---------------------------------------------------------------- Gradient
GRADIENT = POST + ramp_glsl("startColor", "endColor", None, offset0=False) + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_a = aurea_layer_uv(startPt) * aurea.layer.xy; vec2 q_b = aurea_layer_uv(endPt) * aurea.layer.xy;
    vec2 q_d = q_b - q_a;
    float q_t = clamp(dot(q_p - q_a, q_d) / max(dot(q_d, q_d), 1e-3), 0.0, 1.0);
    q_t = mix(q_t, q_t * q_t * (3.0 - 2.0 * q_t), clamp(smoothCurve, 0.0, 1.0));
    float q_v = 1.0 - q_t;                                     // 1 at Start (Start Color), 0 at End
    if (swapColors > 0.5) q_v = 1.0 - q_v;
    q_v = q_v * preScale + preOffset * 0.1;
    if (addNoise > 0.0) q_v += (q_hash3(vec3(gl_FragCoord.xy, aurea.time.y)).x - 0.5) * addNoise * 0.1;
    vec3 q_c = gn_ramp(q_v) * brightness;
    return gn_out(gn_post(q_c), uv);
}
"""


def gradient():
    params = ([PT("startPt", "Start", sp(0, 0.596 * 0.5625)), PT("endPt", "End", sp(0, -0.596 * 0.5625))]
              + ramp_params("Start Color", "startColor", (1, 1, 1), "End Color", "endColor", (0, 0, 0), None, False)
              + post_params()
              + [B("swapColors", "Swap Colors", False), F("brightness", "Brightness", 1, 0, 10),
                 F("addNoise", "Add Noise", 0, 0, 4), F("smoothCurve", "Smooth Curve", 0, 0, 1)]
              + comb_params("Grad"))
    presets = [{"id": "sky", "name": "Sky Ramp", "set": {"startColor": "#3B6FC2", "endColor": "#F7D9A8"}},
               {"id": "vignette-top", "name": "Darken Top", "set": {"combine": 1, "startColor": "#202020", "endColor": "#FFFFFF"}},
               {"id": "duotone", "name": "Sunset Tri-tone", "set": {"midEn2": True, "midColor2": "#E0603A", "startColor": "#24124A", "endColor": "#FFD27A", "smoothCurve": 1}}]
    return gen("gradient", "SX Gradient", "S_Gradient",
               "Linear gradient between Start and End points through the shared colour ramp (Start Color, up to "
               "three mid colours, End Color) in display space, smooth-curve easing, swap, brightness, dithered "
               "or added noise against banding, tone controls and combine with the source.",
               params, GRADIENT, presets)


# ---------------------------------------------------------------- Grid (3D plane, exact box-filtered lines)
GRID = MASK_FN + r"""
// box-filtered line pulse train: coverage of lines of half-width q_h (cell units) at integer positions
float gr_lines(float q_x, float q_h, float q_fw) {
    float q_w = max(q_fw, 1e-5);
    float q_a = q_x - q_w * 0.5; float q_b = q_x + q_w * 0.5;
    // integral of the pulse train over [a, b] divided by the width
    float q_ia = floor(q_a) * 2.0 * q_h + clamp(fract(q_a) - (1.0 - q_h), 0.0, 2.0 * q_h) + min(fract(q_a), q_h);
    float q_ib = floor(q_b) * 2.0 * q_h + clamp(fract(q_b) - (1.0 - q_h), 0.0, 2.0 * q_h) + min(fract(q_b), q_h);
    return clamp((q_ib - q_ia) / q_w, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_f = vec2(aurea_layer_uv(uv).x - 0.5, (0.5 - aurea_layer_uv(uv).y) * aurea.layer.y / aurea.layer.x);
    // camera at distance Z Dist looking at the plane; Tele Lens Width narrows the field of view
    float q_fl = 1.2 * clamp(teleLens, 0.2, 3.0);
    vec3 q_ro = vec3(0.0, 0.0, -max(zDist, 0.01) * q_fl);
    vec3 q_rd = normalize(vec3(q_f, q_fl));
    float q_la = radians(clamp(latitude, -89.0, 89.0)); float q_sw = radians(swing); float q_rl = radians(roll);
    mat3 q_rx = mat3(1.0, 0.0, 0.0, 0.0, cos(q_la), sin(q_la), 0.0, -sin(q_la), cos(q_la));
    mat3 q_ry = mat3(cos(q_sw), 0.0, -sin(q_sw), 0.0, 1.0, 0.0, sin(q_sw), 0.0, cos(q_sw));
    mat3 q_rz = mat3(cos(q_rl), sin(q_rl), 0.0, -sin(q_rl), cos(q_rl), 0.0, 0.0, 0.0, 1.0);
    mat3 q_m = q_rz * q_ry * q_rx;
    vec3 q_n = q_m * vec3(0.0, 0.0, -1.0);
    vec3 q_ux = q_m * vec3(1.0, 0.0, 0.0); vec3 q_uy = q_m * vec3(0.0, 1.0, 0.0);
    float q_dn = dot(q_rd, q_n);
    float q_t = abs(q_dn) > 1e-5 ? -dot(q_ro, q_n) / q_dn : -1.0;
    vec3 q_hit = q_ro + q_rd * max(q_t, 0.0);
    vec2 q_pl = vec2(dot(q_hit, q_ux), dot(q_hit, q_uy));     // plane coords, frame-width units at Z Dist 1
    vec2 q_bx = max(floor(boxes + 0.5), vec2(1.0));
    vec2 q_sz = max(gridSize * vec2(sizeX, sizeY), vec2(1e-4));
    vec2 q_c = (q_pl - vec2(shift.x, shift.y)) / q_sz * q_bx + q_bx * 0.5;     // cell units, 0..boxes
    vec2 q_fw = fwidth(q_c);
    // Line Width is in px of a 1920-wide frame; converted to cell units on the plane
    vec2 q_h = clamp(0.5 * lineWidth * vec2(vLineW, hLineW) * q_bx / (1920.0 * q_sz), vec2(0.0), vec2(0.5));
    vec2 q_hm = clamp(q_h * max(majorW, 1.0), vec2(0.0), vec2(0.5));
    float q_lx = gr_lines(q_c.x, q_h.x, q_fw.x); float q_ly = gr_lines(q_c.y, q_h.y, q_fw.y);
    // major lines: the outer border and the centre lines
    float q_mx = gr_lines(q_c.x / q_bx.x * 2.0, q_hm.x / q_bx.x * 2.0, q_fw.x / q_bx.x * 2.0);
    float q_my = gr_lines(q_c.y / q_bx.y * 2.0, q_hm.y / q_bx.y * 2.0, q_fw.y / q_bx.y * 2.0);
    vec2 q_e = q_hm + q_fw;
    float q_inx = step(-q_e.x, q_c.x) * step(q_c.x, q_bx.x + q_e.x);
    float q_iny = step(-q_e.y, q_c.y) * step(q_c.y, q_bx.y + q_e.y);
    float q_cov = max(max(q_lx, q_mx) * q_iny, max(q_ly, q_my) * q_inx) * q_inx * q_iny;
    q_cov *= step(0.0, q_t) * clamp(gridOpacity, 0.0, 1.0);
    // fade lines that alias toward the horizon
    q_cov *= 1.0 - smoothstep(0.35, 0.5, max(q_fw.x, q_fw.y));
    vec3 q_gc = color.rgb * brightness;
    int q_cm = int(combine + 0.5);
    vec4 q_b = vec4(q_src.rgb * bgBright, q_src.a);
    vec4 q_r;
    if (q_cm == 0) q_r = vec4(q_gc * q_cov + q_b.rgb * (1.0 - q_cov), q_b.a + q_cov * (1.0 - q_b.a));
    else if (q_cm == 1) { vec3 q_x = q_b.rgb + q_gc * q_cov - 2.0 * q_b.rgb * q_gc * q_cov; q_r = vec4(max(q_x, 0.0), q_b.a); }
    else q_r = vec4(q_gc * q_cov, q_cov);
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0; else if (q_o == 2) q_r.a = max(q_r.a, clamp(sx_mx(q_r.rgb), 0.0, 1.0));
    return mix(q_src, q_r, sx_mask(uv));
}
"""


def grid():
    params = ([XY("boxes", "Boxes", (24, 16)), F("gridSize", "Grid Size", 1, 0, 10), F("sizeX", "Grid Size X", 1, 0, 10),
               F("sizeY", "Grid Size Y", 0.75, 0, 10), XY("shift", "Shift", (0, 0)), F("lineWidth", "Line Width", 1.16, 0, 40),
               F("hLineW", "H Line Rel Width", 1, 0, 10), F("vLineW", "V Line Rel Width", 1, 0, 10),
               F("majorW", "Major Line Width", 2.5, 1, 20), F("brightness", "Brightness", 1, 0, 10),
               C("color", "Color", "#FFFFFF"), F("gridOpacity", "Grid Opacity", 1, 0, 1),
               F("latitude", "Latitude", 0, -89, 89), F("swing", "Swing", 0, -3600, 3600), F("roll", "Roll", 0, -3600, 3600),
               F("zDist", "Z Dist", 1, 0.01, 20), F("teleLens", "Tele Lens Width", 1, 0.2, 3), F("bgBright", "Bg Brightness", 1, 0, 4),
               E("combine", "Combine", ["Over", "Exclusion", "Grid Only"], 0), opacity_param()] + mask_params("Mask"))
    presets = [{"id": "floor", "name": "Retro Floor", "set": {"latitude": 70, "color": "#FF3FD0", "brightness": 2, "combine": 2}},
               {"id": "blueprint", "name": "Blueprint", "set": {"boxes": [48, 27], "color": "#9CC8FF", "gridOpacity": 0.5}},
               {"id": "tilt", "name": "Tilted Plane", "set": {"latitude": 35, "swing": 25, "roll": 8}}]
    return sx_fx("grid", "SX Grid", "S_Grid", "Render",
                 "Grid of boxes on a plane in 3D: latitude, swing and roll, camera distance and lens width, with "
                 "lines drawn as exactly box-filtered pulse trains (clean at any size and toward the horizon), "
                 "separate H / V widths, thicker major border and centre lines, colour, brightness, grid opacity "
                 "and Over / Exclusion / Grid Only combine.",
                 params, passes=G().final(GRID), presets=presets)


# ---------------------------------------------------------------- Caustics (refraction Jacobian)
CAUSTICS = r"""
float ca_h(vec2 q_q, float q_t) {
    if (bumpLayer_connected) {
        vec2 q_l = aurea_layer_uv(aurea_uv_from_layer(vec2(0.5) + vec2(q_q.x, -q_q.y * aurea.layer.x / aurea.layer.y) / max(frequency, 0.1)));
        float q_r = blurBump * 0.05;
        float q_s = 0.0;
        for (int q_k = 0; q_k < 5; ++q_k) {
            vec2 q_o = q_k == 0 ? vec2(0.0) : vec2(cos(float(q_k) * 1.5708), sin(float(q_k) * 1.5708)) * q_r;
            vec4 q_c = texture(bumpLayer, q_l + q_o);
            q_s += sx_l(aurea_unpremultiply(q_c).rgb) * q_c.a;
        }
        return q_s / 5.0;
    }
    float q_s = 0.0; float q_a = 0.5; vec2 q_p = q_q;
    int q_o = 1 + int(clamp(complexity, 0.0, 5.0));
    float q_fr = fract(complexity);
    for (int q_k = 0; q_k < 6; ++q_k) {
        if (q_k >= q_o) break;
        float q_w = q_k == q_o - 1 && complexity < 5.0 ? max(q_fr, 0.0) : 1.0;
        q_s += q_a * q_w * q_noise(vec3(q_p, q_t * (0.6 + 0.25 * float(q_k)) + seed * 13.0 + float(q_k) * 2.7));
        q_p = mat2(0.8, -0.6, 0.6, 0.8) * q_p * 1.9 + vec2(3.1, 7.7);
        q_a *= 0.55;
    }
    return q_s;
}
vec2 ca_grad(vec2 q_q, float q_t, float q_e) {
    return vec2(ca_h(q_q + vec2(q_e, 0.0), q_t) - ca_h(q_q - vec2(q_e, 0.0), q_t),
                ca_h(q_q + vec2(0.0, q_e), q_t) - ca_h(q_q - vec2(0.0, q_e), q_t)) / (2.0 * q_e);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_f = gn_cf(uv);
    float q_t = aurea.time.x * speed * 0.5;
    vec2 q_q = (q_f - shift) * frequency;
    // light through the surface lands at q + focus * grad h; its density is 1 / |det J| of that map
    float q_k = rayFocus * 0.012;
    float q_e = 0.02;
    vec2 q_g0 = ca_grad(q_q, q_t, q_e);
    vec2 q_gx = ca_grad(q_q + vec2(q_e, 0.0), q_t, q_e); vec2 q_gy = ca_grad(q_q + vec2(0.0, q_e), q_t, q_e);
    mat2 q_hs = mat2((q_gx - q_g0) / q_e, (q_gy - q_g0) / q_e);
    mat2 q_j = mat2(1.0) + q_k * q_hs;
    float q_det = abs(determinant(q_j));
    float q_bl = rayBlur * 4.0 + 0.004;
    float q_i = 1.0 / (q_det + q_bl);
    float q_v = q_i * 0.18 / (1.0 + q_bl * 2.0);
    vec3 q_c0 = q_tosrgb(color0.rgb); vec3 q_c1 = q_tosrgb(color1.rgb);
    float q_m = clamp(q_v - offset0, 0.0, 1.0);
    vec3 q_c = q_tolin(clamp(mix(q_c0, q_c1, q_m) + gn_dither(), 0.0, 1.0));
    q_c += color1.rgb * max(q_v - 1.0, 0.0) * 0.6;
    q_c *= mix(1.0, brightness1 * 2.0, q_m);
    return gn_out(q_c, uv);
}
"""


def caustics():
    params = ([LI("bumpLayer", "Bump"), F("rayFocus", "Ray Focus", 15, 0, 50), F("rayBlur", "Ray Blur", 0.02, 0, 0.2),
               F("frequency", "Frequency", 3, 0.1, 20), F("complexity", "Complexity", 2.5, 0, 5), XY("shift", "Shift", (0, 0)),
               F("speed", "Speed", 1, 0, 10), F("seed", "Seed", 0.123, 0, 100), F("blurBump", "Blur Bump Image", 0, 0, 1),
               F("brightness1", "Brightness1", 0.5, 0, 10), C("color1", "Color1", "#FFFFFF"),
               C("color0", "Color0", rgb(0, 0.05, 1)), F("offset0", "Offset0", 0, -4, 1), F("bgBright", "Bg Brightness", 1, 0, 4),
               E("combine", "Bg Combine", ["Caustic Only", "Mult", "Add", "Screen", "Difference", "Overlay"], 3),
               E("inOpacity", "Input Opacity", OPAC_IN, 1), E("outOpacity", "Output Opacity", OPAC_OUT, 1)] + mask_params("Mask"))
    presets = [{"id": "pool", "name": "Pool Floor", "set": {"combine": 0, "color0": "#0A5C7A", "color1": "#E8FFFF", "brightness1": 0.8}},
               {"id": "sharp", "name": "Sharp Lines", "set": {"rayFocus": 30, "rayBlur": 0.005}},
               {"id": "gold", "name": "Gold Light", "set": {"color1": "#FFD27A", "color0": "#2A1500", "combine": 2}}]
    return gen("caustics", "SX Caustics", "S_Caustics",
               "Water caustics from first principles: light refracted by a moving surface (multi-octave noise with "
               "fractional complexity, or a Bump input) is concentrated where the refraction map folds, so the "
               "brightness is 1 / |det| of its Jacobian; ray focus, ray blur, frequency, shift, speed, seed, "
               "Color0 to Color1 with brightness and offset, combine with the source.",
               params, CAUSTICS, presets)


# ---------------------------------------------------------------- Texture Plasma (glowing contour lines)
PLASMA = r"""
float pl_f(vec2 q_q, float q_ph) {
    float q_s = 0.0; float q_a = 1.0; float q_n = 0.0; vec2 q_p = q_q;
    int q_o = int(clamp(ceil(layers), 1.0, 9.0));
    for (int q_k = 0; q_k < 9; ++q_k) {
        if (q_k >= q_o) break;
        float q_w = float(q_k) < floor(layers) ? 1.0 : fract(layers);
        if (layers >= 9.0) q_w = 1.0;
        q_s += q_a * q_w * q_noise(vec3(q_p, q_ph * (0.5 + 0.2 * float(q_k)) + noiseSeed * 19.0 + float(q_k) * 1.7));
        q_n += q_a * q_w;
        q_p = mat2(0.8, -0.6, 0.6, 0.8) * q_p * 2.0 + vec2(5.3, 1.9);
        q_a *= 0.5;
    }
    return q_s / max(q_n, 1e-3);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_f = gn_cf(uv);
    float q_ph = phaseStart / 360.0 + phaseSpeed * aurea.time.x * 0.25;
    vec2 q_q = (q_f - shift) * noiseFreq * 2.0 * vec2(max(noiseRelX, 0.01), 1.0);
    float q_v = pl_f(q_q, q_ph) + dot(q_f, addGrad) * 4.0;
    // distance (layer px) to the contour at Threshold, from the field's screen-space gradient
    float q_d = q_v - (threshold - 0.5) * 0.8;
    float q_gw = max(length(vec2(dFdx(q_v), dFdy(q_v))), 1e-6) * aurea.layer.z;
    float q_px = abs(q_d) / q_gw;
    float q_core = exp(-q_px * q_px / (2.0 * 1.5 * 1.5));
    vec3 q_w = max(vec3(glowWR, glowWG, glowWB), vec3(0.01)) * glowWidth * aurea.layer.x * 0.012;
    vec3 q_gl = glowColor.rgb * glowBright * 0.25 * exp(-q_px / q_w);
    vec3 q_c = color.rgb * brightness * q_core + q_gl;
    return gn_out(q_c, uv);
}
"""


def texture_plasma():
    params = ([F("noiseFreq", "Noise Frequency", 1.2, 0.01, 50), F("noiseRelX", "Noise Freq Rel X", 1, 0.01, 10),
               F("noiseSeed", "Noise Seed", 0.12, 0, 100), XY("addGrad", "Add Grad", (0.1, 0)),
               F("layers", "Layers", 4.5, 0, 9), F("threshold", "Threshold", 0.5, 0, 2), XY("shift", "Shift", (0, 0)),
               F("phaseStart", "Phase Start", 0, -3600, 3600), F("phaseSpeed", "Phase Speed", 1, -20, 20),
               F("brightness", "Brightness", 1, 0, 10), C("color", "Color", "#FFFFFF"),
               F("glowBright", "Glow Brightness", 3, 0, 20), C("glowColor", "Glow Color", rgb(0.6, 0.8, 1)),
               F("glowWidth", "Glow Width", 1, 0, 10), F("glowWR", "Glow Width Red", 0.6, 0, 10),
               F("glowWG", "Glow Width Grn", 1.2, 0, 10), F("glowWB", "Glow Width Blue", 1.8, 0, 10)]
              + comb_params("Texture"))
    presets = [{"id": "electric", "name": "Electric", "set": {"glowColor": "#7FA0FF", "glowBright": 5, "layers": 6}},
               {"id": "fire", "name": "Fire Veins", "set": {"glowColor": "#FF7A2A", "color": "#FFF0C0", "glowWR": 1.8, "glowWB": 0.6}},
               {"id": "soft", "name": "Soft Contours", "set": {"layers": 2, "glowWidth": 2.5, "glowBright": 2}}]
    return gen("texture-plasma", "SX Texture Plasma", "S_TexturePlasma",
               "Plasma filaments: a fractal field (fractional Layers of octaves, X ratio, seed, added gradient, "
               "evolving phase) is cut at the threshold level and the contour is drawn as a thin core plus a glow "
               "that falls off with the true pixel distance to the contour, with separate red, green and blue "
               "glow widths; combine with the source.",
               params, PLASMA, presets)


# ---------------------------------------------------------------- Texture Spots
SPOTS = POST + ramp_glsl() + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_f = gn_cf(uv);
    float q_sd = seed * 41.0;
    vec2 q_w0 = warpStart + warpSpeed * aurea.time.x;
    vec2 q_q = (q_f - shift) * frequency;
    // random warp of the lattice
    vec2 q_wn = vec2(q_noise(vec3(q_q * randWarpFreq * 0.25 + q_w0, q_sd + 3.0)),
                     q_noise(vec3(q_q * randWarpFreq * 0.25 + q_w0 + 7.7, q_sd + 9.0)));
    q_q += q_wn * randWarpAmp * 2.0;
    vec2 q_i = floor(q_q); vec2 q_fr = q_q - q_i;
    float q_v = 0.0;
    float q_aa = max(fwidth(q_q.x), 1e-4);
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        vec3 q_h = q_hash3(vec3(q_i + q_g, q_sd));
        vec2 q_c = q_g + 0.25 + 0.5 * q_h.xy;
        float q_r = clamp(radius, 0.0, 2.0) * (0.3 + 0.2 * q_h.z);
        float q_d = length(q_fr - q_c);
        // soft dome: 1 at the centre, 0 at the spot radius
        float q_s = 1.0 - smoothstep(q_r * 0.35, q_r + q_aa, q_d);
        q_v = max(q_v, q_s);
    }
    if (invert > 0.5) q_v = 1.0 - q_v;
    q_v = q_v * preScale + preOffset * 0.1;
    return gn_out(gn_post(gn_ramp(q_v)), uv);
}
"""


def texture_spots():
    params = ([F("frequency", "Frequency", 8, 0.01, 200), F("radius", "Radius", 1, 0, 2), F("seed", "Seed", 0.23, 0, 100),
               F("randWarpAmp", "Rand Warp Amp", 0.2, 0, 4), F("randWarpFreq", "Rand Warp Freq", 1, 0.01, 20),
               XY("shift", "Shift", (0, 0)), XY("warpStart", "Warp Start", (0, 0)), XY("warpSpeed", "Warp Speed", (0.5, 0))]
              + ramp_params() + post_params() + [B("invert", "Invert", False)] + comb_params("Texture"))
    presets = [{"id": "leopard", "name": "Spots Warm", "set": {"color1": "#3A2410", "color0": "#E0B060", "radius": 1.3}},
               {"id": "bubbles", "name": "Bubbles", "set": {"frequency": 14, "randWarpAmp": 0.05, "combine": 3}},
               {"id": "holes", "name": "Holes", "set": {"invert": True, "frequency": 5}}]
    return gen("texture-spots", "SX Texture Spots", "S_TextureSpots",
               "Spot texture: one randomly placed and sized soft spot per cell of a jittered lattice (neighbour "
               "search, anti-aliased), the lattice bent by an animated random warp; radius, frequency, seed, "
               "invert and the shared colour ramp and tone controls; combine with the source.",
               params, SPOTS, presets)


# ================================================================ Transitions
TRH = r"""
float tr_raw() {
    if (int(transDir + 0.5) == 2) return clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0);
    return clamp(percent, 0.0, 1.0);
}
// progress from front (0) to Back (1)
float tr_p() { float q_p = tr_raw(); return int(transDir + 0.5) == 1 ? 1.0 - q_p : q_p; }
vec4 tr_a(vec2 q_uv) { return texture(aurea_source, q_uv); }
vec4 tr_b(vec2 q_uv) { return bgLayer_connected ? texture(bgLayer, aurea_layer_uv(q_uv)) : vec4(0.0); }
vec2 tr_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float tr_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
float tr_u(float q_v) { return q_v * 0.1 * aurea.layer.x; }
vec4 tr_fin(vec4 q_r) {
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0; else if (q_o == 2) q_r.a = max(q_r.a, clamp(sx_mx(q_r.rgb), 0.0, 1.0));
    return q_r;
}
"""


def tr_head(dir_opts, word):
    return [LI("bgLayer", "Back"), E("transDir", "Transition Dir", dir_opts, 0),
            F("percent", f"{word} Percent", 0, 0, 1),
            vis(F("autoStart", "Auto Start (s)", 0, 0, 3600), "transDir", 2),
            vis(F("autoDur", "Auto Duration (s)", 1, 0.01, 600), "transDir", 2)]


def tfx(slug, name, orig, desc, params, passes, presets=None, margin=0, textures=None):
    kw = {}
    if presets:
        kw["presets"] = presets
    if margin:
        kw["margin"] = margin
    if textures:
        kw["textures"] = textures
    return sx_fx(slug, name, orig, "Transitions", desc, params, passes=passes, **kw)


# ---------------------------------------------------------------- Dissolve Glow
def dissolve_glow():
    g = G()
    extract = TRH + r"""
float dg_x() { float q_p = tr_p(); float q_h = 0.5 / max(dissolveSpeed, 1.0); return smoothstep(0.5 - q_h, 0.5 + q_h, q_p); }
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_env = sin(3.14159265 * q_p);
    float q_x = dg_x();
    vec4 q_a = tr_a(uv); vec4 q_b = tr_b(uv);
    vec3 q_ea = sx_thr(aurea_unpremultiply(q_a).rgb, glowThr + fromOffThr, vec3(0.0)) * q_a.a;
    vec3 q_eb = sx_thr(aurea_unpremultiply(q_b).rgb, glowThr + toOffThr, vec3(0.0)) * q_b.a;
    vec3 q_e = q_ea * relFromBright * relFromColor.rgb * (1.0 - q_x) + q_eb * relToBright * relToColor.rgb * q_x;
    return vec4(q_e * q_env, 1.0);
}
"""
    glsl, ins = bloom_stack(g, "dg", extract, aspect="0.5 * log(max(widthX, 0.01) / max(widthY, 0.01))")
    final = TRH + glsl + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_h = 0.5 / max(dissolveSpeed, 1.0);
    float q_x = smoothstep(0.5 - q_h, 0.5 + q_h, q_p);
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_x);
    float q_R = tr_u(glowWidth) * mix(relFromWidth, relToWidth, q_x) * sqrt(max(widthX, 0.01) * max(widthY, 0.01));
    vec3 q_wc = max(vec3(widthR, widthG, widthB), vec3(0.01));
    vec3 q_g = vec3(dg_bloom(uv, q_R * q_wc.r, 0.6).r, dg_bloom(uv, q_R * q_wc.g, 0.6).g, dg_bloom(uv, q_R * q_wc.b, 0.6).b);
    q_g *= glowColor.rgb * glowBright * 0.5;
    q_c.rgb += q_g;
    q_c.a = clamp(max(q_c.a, sx_mx(q_g)), 0.0, 1.0);
    return tr_fin(q_c);
}
"""
    params = (tr_head(TDIR_D, "Dissolve")
              + [F("dissolveSpeed", "Dissolve Speed", 3, 1, 20), F("glowBright", "Glow Brightness", 6, 0, 40),
                 F("glowThr", "Glow Threshold", 0.2, 0, 2), C("glowColor", "Glow Color", "#FFFFFF"),
                 F("glowWidth", "Glow Width", 0.4, 0, 4), F("widthX", "Width X", 1, 0, 10), F("widthY", "Width Y", 1, 0, 10),
                 F("widthR", "Width Red", 1, 0, 10), F("widthG", "Width Green", 1.2, 0, 10), F("widthB", "Width Blue", 1.4, 0, 10),
                 F("relFromBright", "Rel From Brightness", 1, 0, 10), F("relFromWidth", "Rel From Width", 1, 0, 10),
                 F("fromOffThr", "From Offset Threshold", 0, -2, 2), C("relFromColor", "Rel From Color", "#FFFFFF"),
                 F("relToBright", "Rel To Brightness", 1, 0, 10), F("relToWidth", "Rel To Width", 1, 0, 10),
                 F("toOffThr", "To Offset Threshold", 0, -2, 2), C("relToColor", "Rel To Color", "#FFFFFF"), opacity_param()])
    presets = [{"id": "warm", "name": "Warm Flash", "set": {"glowColor": "#FFC890", "glowBright": 10}},
               {"id": "streak", "name": "Horizontal Flare", "set": {"widthY": 0.15, "widthX": 3}},
               {"id": "slow", "name": "Slow Bloom", "set": {"dissolveSpeed": 1.2, "glowWidth": 0.8}}]
    return tfx("dissolve-glow", "SX Dissolve Glow", "S_DissolveGlow",
               "Dissolve through light: the bright parts of the outgoing and incoming clips (each with its own "
               "brightness, width, threshold offset and tint) bloom through a 9-level glow with per-channel "
               "widths and X / Y extent, peaking mid-way while the crossfade runs at Dissolve Speed.",
               params, g.final(final, ins), presets=presets, margin=200)


# ---------------------------------------------------------------- Dissolve Blur
def dissolve_blur():
    g = G()
    pexpr = "(int(transDir + 0.5) == 2 ? clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0) : clamp(percent, 0.0, 1.0))"
    P = f"(int(transDir + 0.5) == 1 ? 1.0 - {pexpr} : {pexpr})"
    fk = "clamp(int(blurFilter + 0.5), 0, 2)"
    fsig = f"({fk} == 0 ? 0.5774 : ({fk} == 1 ? 0.4082 : 0.4))"
    rel = "sqrt(max(blurRel.x, 0.01) * max(blurRel.y, 0.01))"
    asp = "0.5 * log(max(blurRel.x, 0.01) / max(blurRel.y, 0.01))"
    sa = f"(blurAmt * 0.1 * aurea.layer.x * {fsig} * blurRelFrom * {rel} * sin(1.5707963 * clamp({P} * 2.0, 0.0, 1.0)))"
    sb = f"(blurAmt * 0.1 * aurea.layer.x * {fsig} * blurRelTo * {rel} * sin(1.5707963 * clamp(2.0 - {P} * 2.0, 0.0, 1.0)))"
    ga, ia = gauss_stack(g, "ba", sa, "aurea_source", clamp_expr="true", aspect=asp)
    g.add(TRH + """
vec4 aurea_main(vec2 uv) { return tr_b(q_clampl(uv)); }""", "bdst", 1.0)
    gb, ib = gauss_stack(g, "bb", sb, "bdst", aspect=asp)
    final = TRH + ga + gb + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_x = smoothstep(0.3, 0.7, q_p);
    vec4 q_c = mix(ba_blur(uv) * q_inl(uv), bb_blur(uv) * q_inl(uv), q_x);
    return tr_fin(q_c);
}
"""
    params = (tr_head(TDIR_D, "Dissolve")
              + [F("blurAmt", "Blur Amount", 2, 0, 20), XY("blurRel", "Blur Rel", (1, 0)),
                 F("blurRelFrom", "Blur Rel From", 1, 0, 10), F("blurRelTo", "Blur Rel To", 1, 0, 10),
                 E("blurFilter", "Blur Filter", FILTERS, 2), opacity_param()])
    presets = [{"id": "defocus", "name": "Defocus Swap", "set": {"blurRel": [1, 1], "blurAmt": 0.6}},
               {"id": "vertical", "name": "Vertical Smear", "set": {"blurRel": [0, 1]}},
               {"id": "in-focus", "name": "Sharp Arrival", "set": {"blurRelTo": 0.2}}]
    return tfx("dissolve-blur", "SX Dissolve Blur", "S_DissolveBlur",
               "The outgoing clip blurs away and the incoming one resolves out of blur through the exact-sigma "
               "gaussian stack: blur amount, X / Y extent (horizontal smear by default), separate from / to "
               "scales and box, triangle or gauss filter by equal variance.",
               params, g.final(final, ia + ib), presets=presets, margin=128)


# ---------------------------------------------------------------- Dissolve Distort
DD_PREP = TRH + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_l = clamp(aurea_layer_uv(uv), vec2(0.0), vec2(1.0));
    vec4 q_a = q_down(aurea_source, aurea_uv_from_layer(q_l));
    vec4 q_b = bgLayer_connected ? texture(bgLayer, q_l) : vec4(0.0);
    return vec4(sx_l(aurea_unpremultiply(q_a).rgb) * q_a.a, sx_l(aurea_unpremultiply(q_b).rgb) * q_b.a, 0.0, 1.0);
}
"""
DD_FINAL = TRH + r"""
vec4 dd_samp(sampler2D q_s, vec2 q_l, bool q_lay) {
    int q_wx = int(wrapX + 0.5); int q_wy = int(wrapY + 0.5);
    vec2 q_w = q_l;
    if (q_wx == 1) q_w.x = fract(q_w.x); else if (q_wx == 2) q_w.x = 1.0 - abs(1.0 - mod(q_w.x, 2.0));
    if (q_wy == 1) q_w.y = fract(q_w.y); else if (q_wy == 2) q_w.y = 1.0 - abs(1.0 - mod(q_w.y, 2.0));
    vec2 q_su = q_lay ? q_w : aurea_uv_from_layer(q_w);
    vec4 q_a = q_warp(q_s, q_su);
    vec4 q_n = texture(q_s, q_su);
    vec4 q_c = filterOn > 0.5 ? q_a : q_n;
    float q_in = 1.0;
    if (q_wx == 0) q_in *= step(0.0, q_l.x) * step(q_l.x, 1.0);
    if (q_wy == 0) q_in *= step(0.0, q_l.y) * step(q_l.y, 1.0);
    return q_c * q_in;
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    // slow in / slow out shape the displacement envelope
    float q_e = q_p < 0.5 ? pow(clamp(q_p * 2.0, 0.0, 1.0), 1.0 + slowIn * 3.0) : pow(clamp(2.0 - q_p * 2.0, 0.0, 1.0), 1.0 + slowOut * 3.0);
    float q_s = max(smoothness * 0.1 * aurea.layer.x * 0.25, 1.0);
    vec2 q_ex = aurea_px_to_uv(vec2(q_s * 0.5, 0.0)); vec2 q_ey = aurea_px_to_uv(vec2(0.0, q_s * 0.5));
    vec4 q_gx = texture(DB, uv + q_ex) - texture(DB, uv - q_ex);
    vec4 q_gy = texture(DB, uv + q_ey) - texture(DB, uv - q_ey);
    vec2 q_ga = vec2(q_gx.r, q_gy.r); vec2 q_gb = vec2(q_gx.g, q_gy.g);
    float q_k = amplitude * aurea.layer.x * 0.05 * q_e;
    vec2 q_da = dx_rot2(q_ga, rotWarp) * q_k * relFrom; vec2 q_db = dx_rot2(q_gb, rotWarp) * q_k * relTo;
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_a = dd_samp(aurea_source, q_l - q_da / aurea.layer.xy, false);
    vec4 q_b = bgLayer_connected ? dd_samp(bgLayer, q_l - q_db / aurea.layer.xy, true) : vec4(0.0);
    float q_x = smoothstep(0.25, 0.75, q_p);
    return tr_fin(mix(q_a, q_b, q_x));
}
"""


def dissolve_distort():
    g = G()
    g.add(DD_PREP, "ddp", 0.5)
    db = gauss_hv(g, "ddb", "ddp", "smoothness * 0.1 * aurea.layer.x * 0.25 + 0.5", 0.5)
    rot = "vec2 dx_rot2(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }\n"
    final = rot + DD_FINAL.replace("DB", db)
    params = (tr_head(TDIR_D, "Dissolve")
              + [F("amplitude", "Amplitude", 1, -10, 10), F("relFrom", "Rel Amp From", 1, -10, 10),
                 F("relTo", "Rel Amp To", -1, -10, 10), F("smoothness", "Smoothness", 0.25, 0, 4),
                 A("rotWarp", "Rotate Warp Dir", 0, -3600, 3600), F("slowIn", "Slow In", 0.2, 0, 1), F("slowOut", "Slow Out", 0.2, 0, 1),
                 E("wrapX", "Wrap X", WRAP, 2), E("wrapY", "Wrap Y", WRAP, 2), B("filterOn", "Filter", True), opacity_param()])
    presets = [{"id": "melt", "name": "Melt", "set": {"amplitude": 2, "smoothness": 0.6}},
               {"id": "shatter", "name": "Crisp Refraction", "set": {"smoothness": 0.05, "amplitude": 1.5}},
               {"id": "swirl", "name": "Sideways Flow", "set": {"rotWarp": 90}}]
    return tfx("dissolve-distort", "SX Dissolve Distort", "S_DissolveDistort",
               "Each clip refracts through its own smoothed luminance (Smoothness) while they crossfade: the "
               "outgoing and incoming displacements have their own relative amplitudes (opposite by default), a "
               "rotatable warp direction, slow-in / slow-out envelope, wrap modes and filter switch.",
               params, g.final(final, [db]), presets=presets, margin=120)


# ---------------------------------------------------------------- Dissolve Speckle
SPECKLE = TRH + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_q = q_px / aurea.layer.x * frequency * vec2(1.0, max(freqRelY, 0.01));
    float q_sd = seed * 53.0;
    // speckles: per-cell random order, smoothed inside the cell so edges are round at any softness
    vec2 q_i = floor(q_q); vec2 q_f = q_q - q_i;
    vec2 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_a = q_hash3(vec3(q_i, q_sd)).x, q_b = q_hash3(vec3(q_i + vec2(1.0, 0.0), q_sd)).x;
    float q_c = q_hash3(vec3(q_i + vec2(0.0, 1.0), q_sd)).x, q_d = q_hash3(vec3(q_i + vec2(1.0), q_sd)).x;
    float q_n = mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y);
    q_n = clamp((q_n - 0.5) * 1.8 + 0.5, 0.0, 1.0);
    float q_soft = edgeSoft * 0.5;
    float q_thr = q_p * (1.0 + q_soft + 0.02) - q_soft * 0.5 - 0.01;
    float q_fw = max(fwidth(q_n), 1e-5);
    float q_m = smoothstep(-0.5 * (q_fw + q_soft), 0.5 * (q_fw + q_soft), q_thr - q_n);
    return tr_fin(mix(tr_a(uv), tr_b(uv), q_m));
}
"""


def dissolve_speckle():
    params = (tr_head(TDIR_D, "Dissolve")
              + [F("frequency", "Frequency", 40, 0.01, 1000), F("freqRelY", "Frequency Rel Y", 1, 0.01, 10),
                 F("seed", "Seed", 0.23, 0, 100), opacity_param(), F("edgeSoft", "Edge Softness", 0, 0, 2)])
    presets = [{"id": "coarse", "name": "Coarse Speckle", "set": {"frequency": 12}},
               {"id": "soft", "name": "Soft Speckle", "set": {"edgeSoft": 0.4}},
               {"id": "streak", "name": "Streaky", "set": {"freqRelY": 0.1}}]
    return tfx("dissolve-speckle", "SX Dissolve Speckle", "S_DissolveSpeckle",
               "Speckled dissolve: every speckle cell switches at its own random moment, with smooth rounded "
               "speckle shapes, frequency, Y ratio, seed and an edge softness that is never narrower than one "
               "pixel.", params, G().final(SPECKLE))


# ---------------------------------------------------------------- Wipes (shared edge / border / glow)
WIPE = TRH + r"""
vec2 tw_rot(vec2 q_p, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }
// centred frame px (+Y up)
vec2 tw_cf(vec2 uv) { vec2 q_l = aurea_layer_uv(uv); return vec2(q_l.x - 0.5, 0.5 - q_l.y) * aurea.layer.xy; }
// projection of a centred px position onto a unit direction, normalised to 0..1 across the frame
float tw_proj(vec2 q_c, vec2 q_d) {
    float q_e = 0.5 * (abs(q_d.x) * aurea.layer.x + abs(q_d.y) * aurea.layer.y);
    return dot(q_c, q_d) / (2.0 * max(q_e, 1.0)) + 0.5;
}
// Composite for a pattern field q_fd = (value, |grad| per layer px). Values below the moving threshold show Back.
vec4 tw_comp(vec2 uv, vec2 q_fd, float q_gadd, float q_gang) {
    float q_p = tr_p();
    vec2 q_c = tw_cf(uv);
    float q_W = aurea.layer.x;
    vec2 q_gd = vec2(cos(q_gang), sin(q_gang));
    float q_gp = tw_proj(q_c, q_gd);
    float q_ge = 0.5 * (abs(q_gd.x) * aurea.layer.x + abs(q_gd.y) * aurea.layer.y) * 2.0;
    float q_v = q_fd.x + q_gadd * (q_gadd >= 0.0 ? q_gp : q_gp - 1.0);
    float q_gr = length(vec2(q_fd.y, abs(q_gadd) / max(q_ge, 1.0)));
    float q_lo = min(0.0, q_gadd); float q_hi = 1.0 + max(0.0, q_gadd);
    // feather and border must be fully off at 0 % and 100 %: widen the threshold range by them (in value units)
    float q_soft = max(edgeSoft * 0.1 * q_W, tr_fp());
    float q_mar = (q_soft + max(borderW, 0.0) * 0.1 * q_W + abs(borderShift) * 0.1 * q_W) * q_gr + 1e-3;
    float q_thr = mix(q_lo - q_mar, q_hi + q_mar, q_p);
    float q_d = (q_v - q_thr) / max(q_gr, 1e-7);              // signed distance in layer px, < 0 = switched
    float q_m = 1.0 - smoothstep(-0.5 * q_soft, 0.5 * q_soft, q_d);
    vec4 q_r = mix(tr_a(uv), tr_b(uv), q_m);
    // noise modulates border and glow
    float q_nm = 1.0;
    if (noiseAmp > 0.0) {
        vec2 q_np = q_c / q_W * noiseFreq * 2.0;
        q_nm = max(1.0 + noiseAmp * q_fbm(vec3(q_np, aurea.time.x * noiseSpeed * 0.5), 3, 0.5, 2.0) * 0.9, 0.0);
    }
    float q_ds = q_d - borderShift * 0.1 * q_W;
    float q_bw = max(borderW, 0.0) * 0.1 * q_W;
    if (q_bw > 0.0) {
        float q_bs = max(borderSoft * 0.1 * q_W, tr_fp());
        float q_band = (1.0 - smoothstep(0.5 * q_bw - 0.5 * q_bs, 0.5 * q_bw + 0.5 * q_bs, abs(q_ds)));
        float q_k = q_band * clamp(borderOpacity, 0.0, 1.0) * min(q_nm, 1.5);
        q_r = mix(q_r, vec4(borderColor.rgb, 1.0), clamp(q_k, 0.0, 1.0));
    }
    if (borderGlow > 0.0) {
        float q_on = smoothstep(0.0, 0.03, q_p) * (1.0 - smoothstep(0.97, 1.0, q_p));
        vec3 q_w = max(vec3(widthR, widthG, widthB), vec3(0.01)) * max(glowWidth, 1e-3) * 0.1 * q_W * 0.35;
        float q_x = max(abs(q_ds) - 0.5 * q_bw, 0.0);
        vec3 q_g = glowColor.rgb * borderGlow * exp(-q_x / q_w) * q_nm * q_on;
        q_r.rgb += q_g;
        q_r.a = clamp(max(q_r.a, sx_mx(q_g)), 0.0, 1.0);
    }
    return tr_fin(q_r);
}
"""


def wipe_tail():
    return [F("borderW", "Border Width", 0, 0, 4), C("borderColor", "Border Color", rgb(0.75, 0, 0)),
            F("borderOpacity", "Border Opacity", 1, 0, 1), F("borderSoft", "Border Softness", 0, 0, 4),
            F("borderShift", "Border Shift", 0, -4, 4), F("borderGlow", "Border Glow", 0, 0, 20),
            F("glowWidth", "Glow Width", 0.1, 0, 4), F("widthR", "Width Red", 1, 0, 10), F("widthG", "Width Green", 1.2, 0, 10),
            F("widthB", "Width Blue", 1.4, 0, 10), C("glowColor", "Glow Color", "#FFFFFF"),
            F("noiseAmp", "Noise Amp", 1, 0, 10), F("noiseFreq", "Noise Freq", 16, 0.1, 20), F("noiseSpeed", "Noise Speed", 2, -20, 20),
            opacity_param()]


def grad_params():
    return [F("gradAdd", "Grad Add", 0, -10, 10), A("gradAngle", "Grad Angle", 0, -3600, 3600)]


WIPE_PRESETS = [{"id": "hot-edge", "name": "Hot Edge", "set": {"borderGlow": 3, "glowColor": "#FFB050", "borderW": 0.02, "borderColor": "#FFE0A0"}},
                {"id": "soft", "name": "Soft Edge", "set": {"edgeSoft": 0.3}},
                {"id": "neon", "name": "Neon Line", "set": {"borderW": 0.01, "borderColor": "#80F0FF", "borderGlow": 4, "glowColor": "#40A0FF"}}]


def wipe(slug, name, orig, desc, extra, body, presets=None):
    params = tr_head(TDIR_W, "Wipe") + [F("edgeSoft", "Edge Softness", 0, 0, 4)] + extra + wipe_tail()
    return tfx(slug, name, orig, desc, params, G().final(WIPE + body), presets=(presets or []) + WIPE_PRESETS)


BLOBS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_c = tw_cf(uv) / aurea.layer.x;
    vec2 q_q = (q_c - shift) * frequency * vec2(1.0 / max(relWidth, 0.01), 1.0);
    float q_sd = seed * 31.0;
    float q_e = 0.01;
    float q_n = q_fbm(vec3(q_q, q_sd), 4, 0.5, 2.0);
    float q_nx = q_fbm(vec3(q_q + vec2(q_e, 0.0), q_sd), 4, 0.5, 2.0);
    float q_ny = q_fbm(vec3(q_q + vec2(0.0, q_e), q_sd), 4, 0.5, 2.0);
    float q_v = clamp(0.5 + q_n * 1.25, 0.0, 1.0);
    vec2 q_g = vec2(q_nx - q_n, q_ny - q_n) / q_e * 1.25 * frequency / aurea.layer.x * vec2(1.0 / max(relWidth, 0.01), 1.0);
    return tw_comp(uv, vec2(q_v, max(length(q_g), 1e-6)), gradAdd, gradAngle);
}
"""


def wipe_blobs():
    return wipe("wipe-blobs", "SX Wipe Blobs", "S_WipeBlobs",
                "Organic blob wipe: the back clip grows through the low regions of a fractal noise field (frequency, "
                "width ratio, seed, shift), optionally swept across the frame by an added gradient; edge softness, "
                "border band with softness and shift, analytic per-channel border glow and noise flicker.",
                [F("frequency", "Frequency", 6, 0.1, 200), F("relWidth", "Rel Width", 1, 0.01, 10), F("seed", "Seed", 0.432, 0, 100),
                 XY("shift", "Shift", (0, 0))] + grad_params(), BLOBS,
                [{"id": "big", "name": "Big Blobs", "set": {"frequency": 2.5}}, {"id": "sweep", "name": "Sweeping Blobs", "set": {"gradAdd": 1.5}}])


LINE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_d = vec2(cos(angle), sin(angle));
    float q_e = 0.5 * (abs(q_d.x) * aurea.layer.x + abs(q_d.y) * aurea.layer.y) * 2.0;
    float q_v = tw_proj(tw_cf(uv), q_d);
    return tw_comp(uv, vec2(q_v, 1.0 / max(q_e, 1.0)), 0.0, 0.0);
}
"""


def wipe_bands():
    return wipe("wipe-bands", "SX Wipe Line", "S_WipeLine",
                "Straight wipe at any angle with an exact signed-distance edge: edge softness, a border band with "
                "colour, opacity, softness and shift, and an analytic per-channel glow around the border with "
                "noise flicker.", [A("angle", "Angle", 45, -3600, 3600)], LINE,
                [{"id": "down", "name": "Top Down", "set": {"angle": -90}}])


CHECKER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_c = tw_cf(uv) / aurea.layer.x - shift;
    q_c.x /= max(relWidPre, 0.1);
    q_c = tw_rot(q_c, -angle);
    vec2 q_cs = vec2(max(relWidth, 0.1), 1.0) / frequency;
    vec2 q_q = q_c / q_cs;
    vec2 q_i = floor(q_q); vec2 q_f = q_q - q_i - 0.5;
    float q_par = mod(q_i.x + q_i.y, 2.0);
    vec2 q_af = abs(q_f) * q_cs / q_cs.y;
    float q_li = max(q_af.x, q_af.y) / max(q_cs.x / q_cs.y, 1.0);
    float q_lm = max(q_cs.x, q_cs.y) / q_cs.y * 0.5 / max(q_cs.x / q_cs.y, 1.0);
    float q_l = q_li / max(q_lm, 1e-4) * 0.5;                  // 0 at the centre .. 0.5 at the cell edge
    bool q_grow = int(checkers + 0.5) == 1;
    float q_v = 0.5 * q_par + (q_grow ? q_l : 0.5 - q_l);
    float q_g = 0.5 / max(q_lm * q_cs.y * aurea.layer.x, 1.0);
    return tw_comp(uv, vec2(q_v, q_g), gradAdd, gradAngle);
}
"""


def wipe_checker():
    return wipe("wipe-checker", "SX Wipe Checker", "S_WipeChecker",
                "Checkerboard wipe: alternate cells switch in two waves, each cell as a square that grows from its "
                "centre or shrinks away, on a rotatable, stretchable lattice (width before and after rotation), "
                "optionally swept by an added gradient; soft edge, border band and analytic glow.",
                [E("checkers", "Checkers", ["Shrink", "Grow"], 1), A("angle", "Angle", 45, -3600, 3600),
                 F("frequency", "Frequency", 6, 0.1, 200), F("relWidth", "Rel Width", 1, 0.1, 10),
                 F("relWidPre", "Rel Wid Pre Rot", 1, 0.1, 10), XY("shift", "Shift", (0, 0))] + grad_params(), CHECKER,
                [{"id": "sweep", "name": "Checker Sweep", "set": {"gradAdd": 2}}])


STRIPES = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_d = vec2(cos(angle), sin(angle));
    float q_x = dot(tw_cf(uv), q_d) / aurea.layer.x * frequency + shiftStripes;
    float q_v = fract(q_x);
    return tw_comp(uv, vec2(q_v, frequency / aurea.layer.x), gradAdd, gradAngle);
}
"""


def wipe_stripes():
    return wipe("wipe-stripes", "SX Wipe Stripes", "S_WipeStripes",
                "Venetian-blind wipe: every stripe wipes across its own width at once, at any angle and frequency "
                "with a stripe shift; an added gradient staggers the stripes into a sweep; soft edge, border band "
                "and analytic glow.",
                [A("angle", "Angle", 45, -3600, 3600), F("frequency", "Frequency", 6, 0.1, 200),
                 F("shiftStripes", "Shift Stripes", 0, -100, 100)] + grad_params(), STRIPES,
                [{"id": "stagger", "name": "Staggered", "set": {"gradAdd": 1.5, "gradAngle": 45}}])


CIRCLE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_cc = (aurea_layer_uv(center) - 0.5) * vec2(1.0, -1.0) * aurea.layer.xy;
    vec2 q_v = tw_rot(tw_cf(uv) - q_cc, -rotate);
    q_v.x /= max(relWidth, 0.1);
    float q_r = length(q_v);
    // farthest frame corner from the centre, in the same stretched space
    float q_rm = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        vec2 q_k2 = vec2(q_k == 0 || q_k == 3 ? -0.5 : 0.5, q_k < 2 ? -0.5 : 0.5) * aurea.layer.xy - q_cc;
        vec2 q_kr = tw_rot(q_k2, -rotate); q_kr.x /= max(relWidth, 0.1);
        q_rm = max(q_rm, length(q_kr));
    }
    bool q_in = int(wipeDir + 0.5) == 0;
    float q_vv = q_in ? 1.0 - q_r / q_rm : q_r / q_rm;
    float q_g = 1.0 / max(q_rm * min(max(relWidth, 0.1), 1.0), 1.0);
    return tw_comp(uv, vec2(q_vv, q_g), 0.0, 0.0);
}
"""


def wipe_circle():
    return wipe("wipe-circle", "SX Wipe Circle", "S_WipeCircle",
                "Circular wipe that closes in toward or opens out from a centre, as an ellipse (Rel Width) at any "
                "rotation, timed so the last frame corner is reached exactly at 100 %; soft edge, border band and "
                "analytic glow with noise flicker.",
                [E("wipeDir", "Wipe Direction", ["Circle In", "Circle Out"], 0), F("relWidth", "Rel Width", 1, 0.1, 10),
                 A("rotate", "Rotate", 0, -3600, 3600), PT("center", "Center", sp(0, 0))], CIRCLE,
                [{"id": "iris", "name": "Iris Out", "set": {"wipeDir": 1, "borderW": 0.01, "borderColor": "#000000"}}])


PIXELATE = TRH + r"""
vec4 px_avg(vec2 q_c, vec2 q_bs, bool q_b) {
    vec4 q_acc = vec4(0.0);
    for (int q_y = 0; q_y < 4; ++q_y) for (int q_x = 0; q_x < 4; ++q_x) {
        vec2 q_o = (vec2(float(q_x), float(q_y)) + 0.5) / 4.0 - 0.5;
        vec2 q_l = clamp((q_c + q_o * q_bs) / aurea.layer.xy, vec2(0.0), vec2(1.0));
        vec2 q_su = aurea_uv_from_layer(q_l);
        q_acc += q_b ? tr_b(q_su) : tr_a(q_su);
    }
    return q_acc / 16.0;
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_d = vec2(cos(angle), -sin(angle));
    float q_L = abs(q_d.x) * aurea.layer.x + abs(q_d.y) * aurea.layer.y;
    float q_bw = max(edgeWidth, 0.0138) * 0.15;                      // band half-width, fraction of the travel
    vec2 q_bs = aurea.layer.x / max(pixFreq, 0.1) * vec2(max(pixRelW, 0.01), 1.0);
    vec2 q_ci = floor(q_px / q_bs); vec2 q_cc = (q_ci + 0.5) * q_bs;
    float q_w = mix(-q_bw, 1.0 + q_bw, q_p);
    float q_s = dot(q_cc - 0.5 * aurea.layer.xy, q_d) / q_L + 0.5;
    float q_rn = (q_hash3(vec3(q_ci, seed * 71.0)).x - 0.5) * chunky * q_bw * 2.0;
    bool q_on = q_s + q_rn < q_w;
    float q_k = 1.0 - smoothstep(0.0, q_bw, abs(q_s - q_w));
    vec4 q_sharp = q_on ? tr_b(uv) : tr_a(uv);
    vec4 q_blk = px_avg(q_cc, q_bs, q_on);
    return tr_fin(mix(q_sharp, q_blk, q_k));
}
"""


def wipe_pixelate():
    params = (tr_head(TDIR_W, "Wipe")
              + [F("edgeWidth", "Edge Width", 1, 0.0138, 10), A("angle", "Angle", 0, -3600, 3600),
                 F("pixFreq", "Pixel Frequency", 20, 0.1, 400), F("pixRelW", "Pixel Rel Width", 1, 0.01, 10),
                 F("chunky", "Chunky", 0, 0, 4), F("seed", "Seed", 0.23, 0, 100), opacity_param()])
    presets = [{"id": "chunky", "name": "Chunky", "set": {"chunky": 1.5, "pixFreq": 12}},
               {"id": "fine", "name": "Fine Mosaic", "set": {"pixFreq": 60, "edgeWidth": 0.5}},
               {"id": "down", "name": "Top Down", "set": {"angle": -90}}]
    return tfx("wipe-pixelate", "SX Wipe Pixelate", "S_WipePixelate",
               "Pixelating wipe: a band around the moving edge turns into blocks (each the true average of its "
               "area, from whichever clip the block belongs to) that switch block by block, optionally out of "
               "order (Chunky); edge band width, angle, block frequency and aspect, seed.",
               params, G().final(PIXELATE), presets=presets)


EFFECTS = [clouds(), gradient(), grid(), caustics(), texture_plasma(), texture_spots(),
           dissolve_glow(), dissolve_blur(), dissolve_distort(), dissolve_speckle(),
           wipe_blobs(), wipe_bands(), wipe_checker(), wipe_pixelate(), wipe_stripes(), wipe_circle()]
