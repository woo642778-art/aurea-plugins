"""CC Blur & Sharpen (v3: full CycoreFX HD control set).

Cross Blur is the sum of two exact box blurs (3-pass line kernels, 2048 sample positions each), so long radii stay
continuous. Radial Blur and Radial Fast Blur accumulate along geometric zoom or rotation steps in three passes of
up to 16 taps (Radial Blur's Quality sets the count; 4096 positions at most, exact composition); Brightest and Darkest are exact max / min accumulations with an
exponential falloff, which composes across passes. Vector Blur is a line integral convolution: the property map
is blurred by Map Softness, its gradient becomes a vector field and the image is integrated along curved
streamlines (RK2, 48 steps) followed by a short gap-filling pass along the same field.
"""
from lib import F, A, PT, B, E, LI, PROPERTY_OPTIONS
from qlib import gauss_hv
from cc_common import G, fx


# ---------------------------------------------------------------- Cross Blur

def line_kernel(g, p, src, dir_expr, len_expr, weight_expr, shift_expr="0.0", active="true", clamp_expr="false"):
    """1D kernel of length L px along a unit px direction: pass 0 has 32 weighted taps over [-L/2, L/2) + shift*L
    (weight_expr uses q_t in -0.5..0.5), passes 1-2 smear each tap uniformly over its spacing (2048 positions).
    Inactive passes forward their input. Returns the last target."""
    rd0 = f"texture({src}, ({clamp_expr}) ? q_clampl(q_su) : q_su)" if src == "aurea_source" else f"texture({src}, q_su)"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    float q_l = max({len_expr}, 0.0);
    if (!({active}) || q_l * aurea.layer.z < 0.05) return texture({src}, uv);
    vec2 q_d = {dir_expr};
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 32; ++q_i) {{
        float q_t = (float(q_i) + 0.5) / 32.0 - 0.5;
        float q_w = {weight_expr};
        vec2 q_su = uv - aurea_px_to_uv(q_d * ((q_t + ({shift_expr})) * q_l));
        q_acc += {rd0} * q_w; q_ws += q_w;
    }}
    return q_acc / max(q_ws, 1e-6);
}}""", f"{p}0", 1.0, None if src == "aurea_source" else [src])
    for n, frac, jit in ((1, 1.0 / 32.0, "q_jit0()"), (2, 1.0 / 256.0, "0.5")):
        inp = f"{p}{n - 1}"
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    float q_l = max({len_expr}, 0.0) * {frac:.8f};
    if (!({active}) || q_l * aurea.layer.z < 0.05) return texture({inp}, uv);
    vec2 q_d = {dir_expr};
    float q_j = {jit};
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 8; ++q_i) q_acc += texture({inp}, uv - aurea_px_to_uv(q_d * (((float(q_i) + q_j) / 8.0 - 0.5) * q_l)));
    return q_acc * 0.125;
}}""", f"{p}{n}", 1.0, [inp])
    return f"{p}2"

def cross_blur():
    g = G()
    cl = "repeatEdgePixels > 0.5"
    bx = line_kernel(g, "cx", "aurea_source", "vec2(1.0, 0.0)", "radiusX * 2.0", "1.0", clamp_expr=cl)
    by = line_kernel(g, "cy", "aurea_source", "vec2(0.0, 1.0)", "radiusY * 2.0", "1.0", clamp_expr=cl)
    body = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_base = texture(aurea_source, uv);
    vec4 q_b = 0.5 * (texture({bx}, uv) + texture({by}, uv));
    if (repeatEdgePixels > 0.5) q_b *= q_inl(uv);
    int q_m = cc_i(transferMode);
    if (q_m == 0) return q_b;
    int q_bm = q_m == 1 ? 1 : (q_m == 2 ? 3 : (q_m == 3 ? 2 : (q_m == 4 ? 8 : 7)));
    return cc_compS(q_b, q_base, q_bm);
}}"""
    return fx("cross-blur", "CC Cross Blur", "Blur & Sharpen",
              "Horizontal and vertical box blurs with independent radii, combined into a cross-shaped kernel. Each "
              "axis is an exact box made of 32 taps smeared by two jittered passes (2048 positions), so large radii "
              "never break into copies. Transfer modes blend the blur back onto the layer in sRGB like AE.",
              [F("radiusX", "Radius X", 10, 0, 500), F("radiusY", "Radius Y", 10, 0, 500),
               E("transferMode", "Transfer Mode", ["Blend", "Add", "Screen", "Multiply", "Lighten", "Darken"]),
               B("repeatEdgePixels", "Repeat Edge Pixels", True)],
              g.final(body, [bx, by]), margin=520)


# ---------------------------------------------------------------- radial accumulation chain
def radial_chain2(g, p, active, amt_expr, shift_expr, decay_expr, spin_expr, op="avg", scale=1.0, prelude="",
                  src="aurea_source", center="center", taps_expr=None, gates=None):
    """3 passes x N taps (N = 16, or taps_expr clamped to 2..16). Zoom: samples at c + (p - c) * exp(-a t); spin:
    rotation by a t (aspect corrected). Pass n covers 1 / N^n of the range, so the passes compose exactly into N^3
    positions. op avg = weighted mean with exp(-decay t) (pass 0); max / min = exact max / min of src * exp(-+k t)."""
    outs = []
    taps = taps_expr or "16.0"
    for n in range(3):
        inp = src if n == 0 else f"{p}{n - 1}"
        frac = f"pow(q_N, {-float(n):.1f})"
        first = n == 0
        if op == "avg":
            acc_init = "vec4 q_acc = vec4(0.0); float q_ws = 0.0;"
            acc = "q_acc += q_c * q_w; q_ws += q_w;"
            res = "q_acc / max(q_ws, 1e-6)"
            wexp = "exp(-q_dc * q_t)" if first else "1.0"
        elif op == "max":
            acc_init = "vec4 q_acc = vec4(0.0);"
            acc = "q_acc = max(q_acc, q_c * q_w);"
            res = "q_acc"
            wexp = "exp(-q_dc * q_t)"
        else:
            acc_init = "vec4 q_acc = vec4(1e9);"
            acc = "q_acc = min(q_acc, q_c * q_w);"
            res = "q_acc"
            wexp = "exp(q_dc * q_t)"
        g.add(prelude + f"""
vec2 rc_rot(vec2 q_v, float q_an) {{ float q_cs = cos(q_an); float q_sn = sin(q_an);
    vec2 q_asp = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    vec2 q_w = q_v * q_asp; return vec2(q_cs * q_w.x - q_sn * q_w.y, q_sn * q_w.x + q_cs * q_w.y) / q_asp; }}
vec4 aurea_main(vec2 uv) {{
    if (!({active}) || !({gates[n] if gates else "true"})) return texture({inp}, uv);
    vec2 q_c0 = aurea_layer_uv({center}); vec2 q_lp = aurea_layer_uv(uv);
    float q_N = clamp(floor({taps}), 2.0, 16.0);
    float q_a = ({amt_expr}) * {frac};
    bool q_spin = {spin_expr};
    float q_j = {"q_jit0()" if first else "0.5"};
    float q_sh = {"(" + shift_expr + ")" if first else "0.0"};
    float q_dc = ({decay_expr}) * {frac};
    {acc_init}
    for (int q_i = 0; q_i < 16; ++q_i) {{
        if (float(q_i) >= q_N) break;
        float q_t = (float(q_i) + q_j) / q_N - q_sh;
        vec2 q_d = q_spin ? rc_rot(q_lp - q_c0, q_a * q_t) : (q_lp - q_c0) * exp(-q_a * q_t);
        vec4 q_c = texture({inp}, aurea_uv_from_layer(q_c0 + q_d));
        float q_w = {wexp};
        {acc}
    }}
    return {res};
}}""", f"{p}{n}", scale, None if inp == "aurea_source" else [inp])
        outs.append(f"{p}{n}")
    return outs[-1]


def radial_blur():
    g = G()
    t = "cc_i(blurType)"
    spin = f"({t} >= 3)"
    amt = f"{spin} ? amount * 0.012 : -log(max(1.0 - amount * 0.006, 0.02))"
    out = radial_chain2(g, "rb", "abs(amount) > 0.0", amt, f"({t} == 2 || {t} == 4) ? 0.5 : 0.0",
                        f"({t} == 1 || {t} == 5) ? 3.0 : 0.0", spin, taps_expr="4.0 + quality * 0.12",
                        gates=("true", "quality >= 15.0", "quality >= 45.0"))
    return fx("radial-blur", "CC Radial Blur", "Blur & Sharpen",
              "Zoom and rotation blurs around a centre: Straight, Fading and Centered Zoom, Rotate (positive amount "
              "clockwise), Scratch (back and forth, both directions evenly) and Rotate Fading. Up to three passes on "
              "geometric zoom or rotation steps compose exactly; Quality sets the taps per pass (4 to 16) and the "
              "pass count (1 below 15, 2 below 45), from 4 to 4096 positions, so low values show steps and 100 "
              "gives continuous streaks. Fading types weight the "
              "samples exponentially.",
              [E("blurType", "Type", ["Straight Zoom", "Fading Zoom", "Centered Zoom", "Rotate", "Scratch",
                                      "Rotate Fading"], 1),
               F("amount", "Amount", 30, -100, 100), F("quality", "Quality", 50, 0, 100), PT("center", "Center")],
              g.final(f"vec4 aurea_main(vec2 uv) {{ return texture({out}, uv); }}", [out]), margin=200,
              presets=[{"id": "camera-zoom", "name": "Camera Zoom", "set": {"blurType": 2, "amount": 40, "quality": 80}},
                       {"id": "wheel-spin", "name": "Wheel Spin", "set": {"blurType": 4, "amount": 25, "quality": 90}}])


def radial_fast_blur():
    g = G()
    amt = "-log(max(1.0 - amount * 0.008, 0.02))"
    a = radial_chain2(g, "fa", "cc_i(zoom) == 0 && amount > 0.0", amt, "0.0", "0.0", "false", "avg")
    b = radial_chain2(g, "fb", "cc_i(zoom) == 1 && amount > 0.0", amt, "0.0", "2.5", "false", "max")
    c = radial_chain2(g, "fc", "cc_i(zoom) == 2 && amount > 0.0", amt, "0.0", "2.5", "false", "min")
    body = f"""
vec4 aurea_main(vec2 uv) {{
    int q_z = cc_i(zoom);
    if (amount <= 0.0) return texture(aurea_source, uv);
    if (q_z == 1) return texture({b}, uv);
    if (q_z == 2) return texture({c}, uv);
    return texture({a}, uv);
}}"""
    return fx("radial-fast-blur", "CC Radial Fast Blur", "Blur & Sharpen",
              "Zoom blur from a centre. Standard averages along the zoom; Brightest and Darkest keep the exact maximum "
              "or minimum along the ray with an exponential falloff (which composes exactly across the three 16-tap "
              "passes), giving light streaks out of highlights or dark smears out of shadows.",
              [PT("center", "Center"), F("amount", "Amount", 50, 0, 100),
               E("zoom", "Zoom", ["Standard", "Brightest", "Darkest"])],
              g.final(body, [a, b, c]), margin=200)


# ---------------------------------------------------------------- Vector Blur (line integral convolution)
VB_FIELD = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(vbsv);
    float q_v = texture(vbsv, uv).r;
    vec2 q_g = vec2(texture(vbsv, uv + vec2(q_t.x, 0.0)).r - texture(vbsv, uv - vec2(q_t.x, 0.0)).r,
                    texture(vbsv, uv + vec2(0.0, q_t.y)).r - texture(vbsv, uv - vec2(0.0, q_t.y)).r) * 0.5 * aurea.layer.z;
    float q_sig = mapSoftness * 0.5 + 0.6;
    float q_m = length(q_g) * (2.0 * q_sig + 2.0);
    float q_s = q_m / (q_m + 0.08 + ridgeSmoothness * 0.06);
    vec2 q_n = q_g / max(length(q_g), 1e-7);
    int q_ty = cc_i(blurType);
    vec2 q_d;
    if (q_ty == 0) q_d = vec2(-q_n.y, q_n.x) * q_s;
    else if (q_ty == 1) q_d = vec2(-q_n.y, q_n.x) * smoothstep(0.0, 0.02, q_m);
    else if (q_ty == 2) q_d = q_n * q_s;
    else { float q_an = q_v * 6.2831853 * ridgeSmoothness; q_d = vec2(cos(q_an), sin(q_an)); }
    return vec4(cc_rot(q_d, angleOffset), q_v, 1.0);
}
"""

VB_LIC = r"""
vec2 vb_f(vec2 q_uv) { return texture(vbf, q_uv).xy; }
vec4 aurea_main(vec2 uv) {
    float q_h = amount / 24.0;
    if (q_h * aurea.layer.z < 0.05) return texture(aurea_source, uv);
    bool q_one = cc_i(blurType) == 4;
    float q_j = q_jit0();
    vec4 q_acc = texture(aurea_source, uv); float q_ws = 1.0;
    for (int q_side = 0; q_side < 2; ++q_side) {
        if (q_one && q_side == 1) break;
        float q_sg = q_side == 0 ? -1.0 : 1.0;
        vec2 q_p = uv;
        vec2 q_prev = vb_f(uv) * q_sg;
        for (int q_i = 0; q_i < 24; ++q_i) {
            vec2 q_v = vb_f(q_p);
            if (dot(q_v, q_prev) < 0.0) q_v = -q_v;
            vec2 q_mid = q_p + aurea_px_to_uv(q_v * q_h * 0.5 * (q_i == 0 ? q_j + 0.5 : 1.0));
            vec2 q_vm = vb_f(q_mid);
            if (dot(q_vm, q_v) < 0.0) q_vm = -q_vm;
            q_p += aurea_px_to_uv(q_vm * q_h * (q_i == 0 ? q_j + 0.5 : 1.0));
            q_prev = q_vm;
            float q_w = q_one ? 1.0 - (float(q_i) + 0.5) / 24.0 : 1.0;
            q_acc += texture(aurea_source, q_p) * q_w; q_ws += q_w;
        }
    }
    return q_acc / q_ws;
}
"""

VB_FILL = r"""
vec4 aurea_main(vec2 uv) {
    float q_h = amount / 24.0;
    if (q_h * aurea.layer.z < 0.05) return texture(vbl, uv);
    vec2 q_v = texture(vbf, uv).xy;
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 8; ++q_i) q_acc += texture(vbl, uv + aurea_px_to_uv(q_v * q_h * ((float(q_i) + 0.5) / 8.0 - 0.5)));
    return q_acc * 0.125;
}
"""


def vector_blur():
    g = G()
    g.add("""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = aurea_unpremultiply(vectorMap_connected ? texture(vectorMap, uv) : texture(aurea_source, uv));
    return vec4(cc_prop(q_c, property), 0.0, 0.0, 1.0);
}""", "vbm", 1.0)
    sv = gauss_hv(g, "vbs", "vbm", "mapSoftness * 0.5 + 0.6", 1.0)
    g.add(VB_FIELD, "vbf", 1.0, [sv])
    g.add(VB_LIC, "vbl", 1.0, ["vbf"])
    passes = g.final(VB_FILL, ["vbl", "vbf"])
    return fx("vector-blur", "CC Vector Blur", "Blur & Sharpen",
              "Blurs along the contours or the gradient of a property map (the layer itself or another layer). The map "
              "is blurred by Map Softness, turned into a vector field, and the image is integrated along curved "
              "streamlines (line integral convolution, RK2, 48 steps plus a gap-filling pass), so strokes follow the "
              "shapes smoothly. Natural scales the length by the local gradient; Direction types read the property as "
              "an angle, and Ridge Smoothness/Revolutions then sets how many turns the field makes.",
              [E("blurType", "Type", ["Natural", "Constant Length", "Perpendicular", "Direction Center",
                                      "Direction Fading"]),
               F("amount", "Amount", 10, 0, 300), A("angleOffset", "Angle Offset", 0),
               F("ridgeSmoothness", "Ridge Smoothness/Revolutions", 1, 0, 100),
               LI("vectorMap", "Vector Map"), E("property", "Property", PROPERTY_OPTIONS, 4),
               F("mapSoftness", "Map Softness", 4, 0, 100)],
              passes, margin=320)


EFFECTS = [cross_blur(), radial_blur(), radial_fast_blur(), vector_blur()]
