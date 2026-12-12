"""SX Blur+Sharpen / Distort (v2): counterparts of the Sapphire blur, sharpen and warp effects.

Blur uses the exact multi-level gaussian of the CX suite, or (for one axis) a 3-pass line kernel with 2048
sample positions. Rack Defocus builds an exact uniform hexagon / 12-sided bokeh from line convolutions, or a
bladed iris by area-weighted gathering. Z Blur is a depth-of-field gather: per-pixel circle of confusion,
tile-max dilation, scatter-as-gather weights with separate foreground and background layers (foreground
bokeh spills over sharp areas, background never bleeds onto them). Every warp resamples with q_warp
(Catmull-Rom where the warp magnifies, anisotropic taps where it minifies) and derives its lighting from the
analytic or finite-difference gradient of the same height field that drives the displacement.
"""
from lib import F, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, gauss_hv, hex_bokeh

DXP = r"""
vec2 dx_px(vec2 q_uv) { return aurea_layer_uv(q_uv) * aurea.layer.xy; }
vec2 dx_uv(vec2 q_p) { return aurea_uv_from_layer(q_p / aurea.layer.xy); }
vec2 dx_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
vec2 dx_mirror(vec2 q_l) { return 1.0 - abs(1.0 - mod(q_l, 2.0)); }
// Lighting of a height field from its slope (dh/dx, dh/dy in px/px): soft diffuse plus a tight specular.
vec4 dx_shade(vec4 q_c, vec2 q_sl, float q_k) {
    if (q_k <= 0.0) return q_c;
    vec3 q_n = normalize(vec3(-q_sl, 1.0));
    vec3 q_l = normalize(vec3(-0.45, -0.65, 0.62));
    float q_d = dot(q_n, q_l) - q_l.z;
    float q_s = pow(max(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 28.0);
    q_c.rgb = max(q_c.rgb * (1.0 + q_d * q_k * 0.8), 0.0) + vec3(q_s * q_k * 0.9) * q_c.a;
    return q_c;
}
"""


def fx(slug, name, orig, cat, desc, params, passes, margin=0):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    if margin:
        d["margin"] = margin
    return d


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


ALPHA_KEEP = r"""
vec4 dx_keepalpha(vec4 q_b, vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    return q_o.a > 0.0 ? vec4(q_b.rgb / max(q_b.a, 1e-4) * q_o.a, q_o.a) : vec4(0.0);
}
"""


# ---------------------------------------------------------------- Blur
def blur():
    g = Graph()
    one = "(widthX < 0.01 || widthY < 0.01)"
    cons, ins = gauss_stack(g, "gs", f"({one} ? 0.0 : blurriness * 0.5 * sqrt(widthX * widthY))",
                            clamp_expr="repeatEdges > 0.5",
                            aspect="0.5 * log(max(widthX, 0.01) / max(widthY, 0.01))")
    lk = line_kernel(g, "gl", "aurea_source", "(widthY < 0.01 ? vec2(1.0, 0.0) : vec2(0.0, 1.0))",
                     "blurriness * 0.5 * max(widthX, widthY) * 6.0", "exp(-18.0 * q_t * q_t)",
                     active=one, clamp_expr="repeatEdges > 0.5")
    final = cons + ALPHA_KEEP + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_b = {one} ? texture({lk}, uv) : gs_blur(uv);
    if (repeatEdges > 0.5) q_b *= q_inl(uv);
    if (blurAlpha < 0.5) q_b = dx_keepalpha(q_b, uv);
    return q_b;
}}
"""
    return fx("blur", "SX Blur", "S_Blur", "Blur+Sharpen",
              "Exact gaussian blur of any width: a 4-level resolution stack with the accumulated variance "
              "subtracted (no steps or ringing at any size), separate X and Y width scales, and a 3-pass line "
              "kernel with 2048 sample positions when one axis is zero. Repeat edges and blur-alpha option.",
              [F("blurriness", "Width", 20, 0, 1000), F("widthX", "Width X", 1, 0, 4), F("widthY", "Width Y", 1, 0, 4),
               B("repeatEdges", "Repeat Edges", False), B("blurAlpha", "Blur Alpha", True)],
              g.final(DXP + final, ins + [lk]), margin=600)


# ---------------------------------------------------------------- Blur Directional
def blur_directional():
    g = Graph()
    w = "(weighting < 0.5 ? 1.0 : (weighting < 1.5 ? exp(-18.0 * q_t * q_t) : (0.5 - q_t)))"
    sh = "(weighting > 1.5 ? 0.5 : 0.0) + shift * 0.5"
    lk = line_kernel(g, "dl", "aurea_source", "vec2(sin(direction), -cos(direction))", "blurLength", w, sh,
                     clamp_expr="repeatEdges > 0.5")
    final = ALPHA_KEEP + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_b = texture({lk}, uv);
    if (repeatEdges > 0.5) q_b *= q_inl(uv);
    if (blurAlpha < 0.5) q_b = dx_keepalpha(q_b, uv);
    return q_b;
}}
"""
    return fx("blur-directional", "SX Blur Directional", "S_BlurDirectional", "Blur+Sharpen",
              "Blur along one angle with a box, gaussian or trailing-fade kernel: 32 weighted taps smeared by two "
              "jittered box passes (2048 positions), so long blurs are continuous streaks. Shift moves the kernel "
              "ahead of or behind the pixel.",
              [A("direction", "Angle", 90), F("blurLength", "Length", 40, 0, 3000),
               E("weighting", "Weighting", ["Box", "Gaussian", "Fade (Trailing)"], 1), F("shift", "Shift", 0, -1, 1),
               B("repeatEdges", "Repeat Edges", False), B("blurAlpha", "Blur Alpha", True)],
              g.final(DXP + final, [lk]), margin=600)


# ---------------------------------------------------------------- Rack Defocus (bokeh)
RD_PREP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_down(aurea_source, uv);
    float q_t = aurea_srgb_to_linear(highlightThreshold * 0.01) * max(q_c.a, 1e-4);
    return vec4(q_c.rgb + highlightGain * 0.04 * max(q_c.rgb - q_t, 0.0), q_c.a);
}
"""
RD_POLY = r"""
float rd_b(float q_th) {
    float q_n = max(floor(blades + 0.5), 3.0);
    float q_seg = 6.2831853 / q_n;
    float q_x = mod(q_th - irisRotation, q_seg) - 0.5 * q_seg;
    return mix(cos(0.5 * q_seg) / cos(q_x), 1.0, curvature);
}
vec4 aurea_main(vec2 uv) {
    if (irisShape < 1.5 || blurRadius < 0.5) return vec4(0.0);
    float q_j = q_jit0();
    float q_ja = q_ign(gl_FragCoord.xy + vec2(17.0, 31.0)) * 6.2831853;
    vec2 q_an = vec2(exp(anamorphic), 1.0);
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < 192; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 192.0);
        float q_th = float(q_i) * 2.3999632 + q_ja;
        float q_b = rd_b(q_th);
        vec2 q_o = vec2(cos(q_th), sin(q_th)) * q_r * q_b * blurRadius * q_an;
        float q_w = q_b * q_b * (1.0 + ringEmphasis * 0.06 * smoothstep(0.72, 1.0, q_r));
        q_acc += texture(rbv, uv + aurea_px_to_uv(q_o)) * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}
"""


def rack_defocus():
    g = Graph()
    g.add(RD_PREP, "rdp", 0.5)
    cons, hins = hex_bokeh(g, "hb", "rdp", "(irisShape > 1.5 ? 0.0 : blurRadius)", "irisRotation",
                           active_b="irisShape < 0.5", aniso="exp(anamorphic)", scale=0.5)
    rb = gauss_hv(g, "rb", "rdp", "blurRadius * 0.055", 0.5, active="irisShape > 1.5")
    g.add(RD_POLY, "rdg", 0.5, [rb])
    final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = irisShape > 1.5 ? q_up(rdg, uv) : hb_hex(uv, irisShape < 0.5);
    float q_th = aurea_srgb_to_linear(highlightThreshold * 0.01) * max(q_b.a, 1e-4);
    float q_k = highlightGain * 0.04;
    q_b.rgb = mix(q_b.rgb, q_th + (q_b.rgb - q_th) / (1.0 + q_k), step(q_th, q_b.rgb));
    q_b.rgb *= exp2(brightness);
    float q_t = clamp((blurRadius * aurea.layer.z - 0.75) / 3.0, 0.0, 1.0);
    return mix(q_o, q_b, q_t);
}
"""
    return fx("rack-defocus", "SX Rack Defocus", "S_RackDefocus", "Blur+Sharpen",
              "Lens defocus with real bokeh: an exact uniform 12-sided (round) or hexagonal kernel built from "
              "skewed line convolutions, or a bladed iris (3 to 12 blades, curvature, ring emphasis) gathered with "
              "192 area-weighted samples. Highlights above the threshold are expanded before the blur and "
              "compressed after it, so bright points open into crisp bokeh discs. Anamorphic squeeze, iris rotation.",
              [F("blurRadius", "Defocus (px)", 14, 0, 300),
               E("irisShape", "Bokeh Shape", ["Round", "Hexagon", "Bladed Iris"], 0),
               F("blades", "Iris Blades", 6, 3, 12), F("curvature", "Blade Curvature", 0.15, 0, 1),
               A("irisRotation", "Bokeh Rotate", 0), F("ringEmphasis", "Ring Emphasis", 25, 0, 100),
               F("highlightThreshold", "Bloom Threshold", 75, 0, 150), F("highlightGain", "Bloom", 60, 0, 300),
               F("anamorphic", "Anamorphic", 0, -1, 1), F("brightness", "Brightness (stops)", 0, -3, 3)],
              g.final(cons + final, hins + ["rdg"]), margin=300)


# ---------------------------------------------------------------- Z Blur (depth of field)
ZB = r"""
float zb_depth(vec2 uv) {
    int q_m = int(depthFrom + 0.5);
    float q_d;
    if (q_m == 0 && depthMap_connected) {
        vec4 q_s = texture(depthMap, aurea_layer_uv(uv));
        q_d = dot(q_tosrgb(min(aurea_unpremultiply(q_s).rgb, vec3(1.0))), vec3(0.2126, 0.7152, 0.0722));
    } else if (q_m == 1) {
        vec4 q_s = texture(aurea_source, uv);
        q_d = dot(q_tosrgb(min(aurea_unpremultiply(q_s).rgb, vec3(1.0))), vec3(0.2126, 0.7152, 0.0722));
    } else q_d = aurea_layer_uv(uv).y;
    return invertDepth > 0.5 ? 1.0 - q_d : q_d;
}
// Circle of confusion radius in layer px.
float zb_coc(float q_d) {
    float q_x = abs(q_d - focusDepth) - focusRange * 0.5;
    return maxBlur * clamp(q_x / max(transition, 1e-3), 0.0, 1.0);
}
"""
ZB_COL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_down(aurea_source, uv);
    float q_t = aurea_srgb_to_linear(0.8) * max(q_c.a, 1e-4);
    return vec4(q_c.rgb + bokehBloom * 4.0 * max(q_c.rgb - q_t, 0.0), q_c.a);
}
"""
ZB_COC = ZB + r"""
vec4 aurea_main(vec2 uv) { float q_d = zb_depth(uv); return vec4(zb_coc(q_d), q_d, 0.0, 1.0); }
"""
ZB_TILE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(zc);
    float q_m = 0.0;
    for (int q_y = 0; q_y < 4; ++q_y) for (int q_x = 0; q_x < 4; ++q_x)
        q_m = max(q_m, texture(zc, uv + (vec2(float(q_x), float(q_y)) - 1.5) * q_t).r);
    return vec4(q_m, 0.0, 0.0, 1.0);
}
"""


def _zb_dilate(src, axis):
    return f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel({src}) * {axis};
    int q_n = int(min(ceil(maxBlur * aurea.layer.z * 0.125) + 1.0, 48.0));
    float q_m = texture({src}, uv).r;
    for (int q_i = 1; q_i <= 48; ++q_i) {{
        if (q_i > q_n) break;
        q_m = max(q_m, max(texture({src}, uv + q_t * float(q_i)).r, texture({src}, uv - q_t * float(q_i)).r));
    }}
    return vec4(q_m, 0.0, 0.0, 1.0);
}}"""


ZB_GATHER = r"""
vec4 aurea_main(vec2 uv) {
    float q_R = texture(zdv, uv).r;
    vec4 q_cc = texture(zc, uv); float q_c0 = q_cc.r; float q_d0 = q_cc.g;
    vec4 q_col = texture(zs, uv);
    float q_tp = 2.0 / max(aurea.layer.z, 1e-3);
    if (q_R < q_tp * 0.5) return q_col;
    float q_sa = 3.14159265 * q_R * q_R / 128.0;
    float q_wb = q_tp * q_tp / (3.14159265 * max(q_c0 * q_c0, q_tp * q_tp));
    vec4 q_bg = q_col * q_wb;
    vec4 q_fg = vec4(0.0); float q_wf = 0.0;
    float q_j = q_jit0(); float q_ja = q_ign(gl_FragCoord.xy + vec2(19.0, 7.0)) * 6.2831853;
    for (int q_i = 0; q_i < 128; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 128.0) * q_R;
        float q_th = float(q_i) * 2.3999632 + q_ja;
        vec2 q_su = uv + aurea_px_to_uv(vec2(cos(q_th), sin(q_th)) * q_r);
        vec4 q_sc = texture(zc, q_su);
        bool q_near = q_sc.g > q_d0 + 0.002 && q_sc.r > q_c0;
        float q_ce = q_near ? q_sc.r : min(q_sc.r, q_c0);
        float q_cov = clamp((q_ce - q_r) / q_tp + 0.5, 0.0, 1.0);
        float q_w = q_cov * q_sa / (3.14159265 * max(q_ce * q_ce, q_tp * q_tp));
        vec4 q_s = texture(zs, q_su);
        if (q_near) { q_fg += q_s * q_w; q_wf += q_w; } else { q_bg += q_s * q_w; q_wb += q_w; }
    }
    vec4 q_b = q_bg / max(q_wb, 1e-6);
    if (q_wf > 1e-5) q_b = mix(q_b, q_fg / q_wf, clamp(q_wf, 0.0, 1.0));
    return q_b;
}
"""
ZB_FG = r"""
vec4 aurea_main(vec2 uv) {
    float q_R = texture(zdv, uv).r;
    vec4 q_cc = texture(zc, uv);
    float q_tp = 2.0 / max(aurea.layer.z, 1e-3);
    if (q_R < q_tp * 0.5) return vec4(0.0, 0.0, 0.0, 1.0);
    float q_sa = 3.14159265 * q_R * q_R / 48.0;
    float q_wf = 0.0;
    float q_j = q_jit0(); float q_ja = q_ign(gl_FragCoord.xy + vec2(3.0, 41.0)) * 6.2831853;
    for (int q_i = 0; q_i < 48; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 48.0) * q_R;
        float q_th = float(q_i) * 2.3999632 + q_ja;
        vec4 q_sc = texture(zc, uv + aurea_px_to_uv(vec2(cos(q_th), sin(q_th)) * q_r));
        if (q_sc.g > q_cc.g + 0.002 && q_sc.r > q_cc.r) {
            float q_cov = clamp((q_sc.r - q_r) / q_tp + 0.5, 0.0, 1.0);
            q_wf += q_cov * q_sa / (3.14159265 * max(q_sc.r * q_sc.r, q_tp * q_tp));
        }
    }
    return vec4(clamp(q_wf, 0.0, 1.0), 0.0, 0.0, 1.0);
}
"""
ZB_FINAL = ZB + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    float q_coc = zb_coc(zb_depth(uv));
    if (showDepth > 0.5) return vec4(vec3(q_coc / max(maxBlur, 1e-3)), 1.0);
    vec4 q_b = q_up(zg, uv);
    float q_th = aurea_srgb_to_linear(0.8) * max(q_b.a, 1e-4);
    float q_k = bokehBloom * 4.0;
    q_b.rgb = mix(q_b.rgb, q_th + (q_b.rgb - q_th) / (1.0 + q_k), step(q_th, q_b.rgb));
    float q_t = max(smoothstep(0.6, 2.2, q_coc * aurea.layer.z), q_up(zf, uv).r);
    return mix(q_o, max(q_b, vec4(0.0)), q_t);
}
"""


def z_blur():
    g = Graph()
    g.add(ZB_COL, "zs", 0.5)
    g.add(ZB_COC, "zc", 0.5)
    g.add(ZB_TILE, "zt", 0.125, ["zc"])
    g.add(_zb_dilate("zt", "vec2(1.0, 0.0)"), "zdh", 0.125, ["zt"])
    g.add(_zb_dilate("zdh", "vec2(0.0, 1.0)"), "zdv", 0.125, ["zdh"])
    g.add(ZB_GATHER, "zg", 0.5, ["zdv", "zc", "zs"])
    g.add(ZB_FG, "zf", 0.5, ["zdv", "zc"])
    return fx("z-blur", "SX Z Blur", "S_ZBlur", "Blur+Sharpen",
              "Depth of field from a depth layer (white = near), the source luminance or a vertical gradient: a "
              "per-pixel circle of confusion around the focus depth and range, tile-max dilation, and a 128-sample "
              "scatter-as-gather lens blur with separate foreground and background layers, so out-of-focus "
              "foreground spills softly over sharp areas while the background never bleeds onto them. Bokeh bloom "
              "for highlights, blur-amount view.",
              [LI("depthMap", "Depth Layer"), E("depthFrom", "Depth From", ["Depth Layer", "Source Luminance", "Vertical Gradient"], 0),
               F("focusDepth", "Focus Depth", 0.5, 0, 1), F("focusRange", "Focus Range", 0.1, 0, 1),
               F("transition", "Transition", 0.35, 0.001, 1), F("maxBlur", "Max Blur (px)", 24, 0, 300),
               F("bokehBloom", "Bokeh Bloom", 0.4, 0, 4), B("invertDepth", "Invert Depth", False),
               B("showDepth", "Show Blur Amount", False)],
              g.final(ZB_FINAL, ["zg", "zf"]), margin=300)


# ---------------------------------------------------------------- Sharpen
def sharpen():
    g = Graph()
    cons, ins = gauss_stack(g, "us", "radius", clamp_expr="true")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_bl = us_blur(uv);
    vec4 q_so = aurea_unpremultiply(q_o); vec4 q_sb = aurea_unpremultiply(q_bl);
    vec3 q_lin = q_so.rgb;
    vec3 q_s = q_tosrgb(min(q_so.rgb, vec3(1.0))); vec3 q_b = q_tosrgb(min(q_sb.rgb, vec3(1.0)));
    vec3 q_d = sharpenChannel < 0.5 ? vec3(dot(q_s - q_b, vec3(0.2126, 0.7152, 0.0722))) : q_s - q_b;
    float q_m = max(abs(q_d.r), max(abs(q_d.g), abs(q_d.b))) * 255.0;
    float q_k = smoothstep(threshold, threshold * 1.5 + 0.5, q_m);
    vec3 q_r = q_s + q_d * amount * 0.01 * q_k;
    // halo limit: keep the overshoot within a fraction of the local range
    vec2 q_e = aurea_px_to_uv(vec2(max(radius, 1.0)));
    vec3 q_lo = q_s; vec3 q_hi = q_s;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_a = float(q_i) * 0.7853982;
        vec4 q_n = texture(aurea_source, q_clampl(uv + vec2(cos(q_a), sin(q_a)) * q_e));
        vec3 q_ns = q_tosrgb(min(aurea_unpremultiply(q_n).rgb, vec3(1.0)));
        q_lo = min(q_lo, q_ns); q_hi = max(q_hi, q_ns);
    }
    vec3 q_mg = (q_hi - q_lo) * haloLimit + 1.0 / 255.0;
    q_r = clamp(q_r, q_lo - q_mg, q_hi + q_mg);
    vec3 q_out = q_tolin(clamp(q_r, 0.0, 1.0)) + max(q_lin - 1.0, 0.0);
    return vec4(q_out * q_o.a, q_o.a);
}
"""
    return fx("sharpen", "SX Sharpen", "S_Sharpen", "Blur+Sharpen",
              "Unsharp-mask sharpening with an exact gaussian of the chosen width, in display space on straight "
              "colour, luminance-only or RGB, a threshold in 8-bit levels that leaves flat areas and grain alone, "
              "and a halo limit that clamps the overshoot to the local range so edges get crisp without bright "
              "or dark outlines.",
              [F("amount", "Amount", 80, 0, 500), F("radius", "Width (px)", 2, 0.1, 50),
               F("threshold", "Threshold", 0, 0, 255), F("haloLimit", "Halo Limit", 0.3, 0, 1),
               E("sharpenChannel", "Channel", ["Luminance", "RGB"])],
              g.final(DXP + final, ins), margin=64)


# ---------------------------------------------------------------- Shake
SHAKE = r"""
float sk_n(float q_t, float q_k) {
    float q_s = 0.0; float q_a = 1.0; float q_f = 1.0; float q_n = 0.0;
    int q_oct = int(clamp(octaves, 1.0, 6.0));
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_oct) break;
        q_s += q_a * q_noise(vec3(q_t * q_f, q_k * 7.31 + float(q_i) * 3.7, floor(randomSeed) * 1.37 + 0.5));
        q_n += q_a; q_a *= roughness; q_f *= 2.03;
    }
    return q_s / q_n;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea.layer.xy * 0.5;
    float q_fps = aurea.time.x > 0.05 ? clamp(aurea.time.y / aurea.time.x, 12.0, 120.0) : 30.0;
    int q_n = shutter > 0.01 ? 16 : 1;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_n) break;
        float q_dt = q_n > 1 ? ((float(q_i) + q_j) / float(q_n) - 0.5) * shutter / q_fps : 0.0;
        float q_t = (aurea.time.x + q_dt) * frequency;
        vec2 q_off = vec2(sk_n(q_t, 1.0) * amplitudeX, sk_n(q_t, 2.0) * amplitudeY) * amplitude;
        float q_rot = sk_n(q_t, 3.0) * rotateAmount;
        float q_z = exp(sk_n(q_t, 4.0) * zoomAmount) * zoomCompensate;
        vec2 q_v = dx_rot(q_p - q_c - q_off, -q_rot) / q_z;
        vec2 q_l = (q_c + q_v) / aurea.layer.xy;
        if (repeatEdges > 0.5) q_l = clamp(dx_mirror(q_l), 0.5 / aurea.layer.xy, 1.0 - 0.5 / aurea.layer.xy);
        q_acc += q_bicubic(aurea_source, aurea_uv_from_layer(q_l));
    }
    return q_acc / float(q_n);
}
"""


def shake():
    return fx("shake", "SX Shake", "S_Shake", "Distort",
              "Camera shake from smooth fractal noise: position (separate X/Y amounts), rotation and zoom, with "
              "octaves and roughness for hand-held to violent motion, zoom compensation, mirrored edge fill, and "
              "true motion blur that integrates 16 sub-frame transforms across the shutter.",
              [F("amplitude", "Amplitude (px)", 15, 0, 1000), F("amplitudeX", "Amplitude X", 1, 0, 4),
               F("amplitudeY", "Amplitude Y", 1, 0, 4), F("frequency", "Frequency", 4, 0.1, 60),
               F("octaves", "Octaves", 3, 1, 6), F("roughness", "Roughness", 0.45, 0, 1),
               A("rotateAmount", "Rotate Amount", 1), F("zoomAmount", "Zoom Amount", 0.02, 0, 1),
               F("zoomCompensate", "Zoom Compensate", 1.05, 0.5, 2), F("shutter", "Motion Blur (frames)", 0.5, 0, 4),
               B("repeatEdges", "Repeat Edges", True), F("randomSeed", "Seed", 0, 0, 1000)],
              Graph().final(DXP + SHAKE), margin=100)


# ---------------------------------------------------------------- Distort / Distort RGB
DIST_PREP = r"""
vec4 aurea_main(vec2 uv) {
    float q_h;
    if (distortSource_connected) {
        vec4 q_s = texture(distortSource, aurea_layer_uv(uv));
        q_h = dot(q_tosrgb(min(aurea_unpremultiply(q_s).rgb, vec3(1.0))), vec3(0.2126, 0.7152, 0.0722)) * q_s.a;
    } else if (mapFallback > 0.5) {
        vec4 q_s = q_down(aurea_source, uv);
        q_h = dot(q_tosrgb(min(aurea_unpremultiply(q_s).rgb, vec3(1.0))), vec3(0.2126, 0.7152, 0.0722)) * q_s.a;
    } else {
        vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy / max(noiseScale, 1.0);
        q_h = q_fbm01(vec3(q_p, aurea.time.x * noiseSpeed + 3.1), 5);
    }
    return vec4(vec3(q_h), 1.0);
}
"""
DIST_GRAD = r"""
vec2 ds_slope(vec2 uv) {
    float q_e = max(smoothness * 0.5, 1.0);
    vec2 q_ex = aurea_px_to_uv(vec2(q_e, 0.0)); vec2 q_ey = aurea_px_to_uv(vec2(0.0, q_e));
    vec2 q_g = vec2(texture(dbv, uv + q_ex).r - texture(dbv, uv - q_ex).r,
                    texture(dbv, uv + q_ey).r - texture(dbv, uv - q_ey).r) / (2.0 * q_e);
    float q_fs = (distortSource_connected || mapFallback > 0.5) ? 2.5 * max(smoothness, 0.5)
                                                                 : max(noiseScale * 0.3, 2.5 * max(smoothness, 0.5));
    return q_g * q_fs;
}
"""
DIST_FINAL = DIST_GRAD + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_sl = ds_slope(uv);
    vec2 q_d = dx_rot(q_sl, shiftAngle) * amount;
    vec4 q_c = q_warp(aurea_source, uv - aurea_px_to_uv(q_d));
    return dx_shade(q_c, q_sl * 0.6, highlights);
}
"""
DIST_RGB_FINAL = DIST_GRAD + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_sl = ds_slope(uv);
    vec2 q_d = dx_rot(q_sl, shiftAngle) * amount;
    vec4 q_r = q_warp(aurea_source, uv - aurea_px_to_uv(q_d * ampRed));
    vec4 q_g = q_warp(aurea_source, uv - aurea_px_to_uv(q_d * ampGreen));
    vec4 q_b = q_warp(aurea_source, uv - aurea_px_to_uv(q_d * ampBlue));
    vec4 q_c = vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
    return dx_shade(q_c, q_sl * 0.6, highlights);
}
"""


def _distort(rgb):
    g = Graph()
    g.add(DIST_PREP, "dp", 0.5)
    db = gauss_hv(g, "db", "dp", "max(smoothness, 0.5)", 0.5)
    common = [LI("distortSource", "Distort Source"),
              E("mapFallback", "Without Distort Source", ["Noise", "Source Luminance"], 0),
              F("amount", "Amount (px)", 12, -300, 300), F("smoothness", "Smoothness (px)", 6, 0.5, 100),
              A("shiftAngle", "Shift Angle", 0)]
    noise = [F("noiseScale", "Noise Scale (px)", 160, 1, 2000), F("noiseSpeed", "Noise Speed", 0.2, 0, 10)]
    if rgb:
        return fx("distort-rgb", "SX Distort RGB", "S_DistortRGB", "Distort",
                  "Refraction through the luminance of a distort layer (or animated noise / the source itself), "
                  "smoothed by an exact gaussian, displacing red, green and blue by separate amounts for colour "
                  "separation along the gradient, with optional surface lighting.",
                  common + [F("ampRed", "Red Scale", 1.3, -4, 4), F("ampGreen", "Green Scale", 1, -4, 4),
                            F("ampBlue", "Blue Scale", 0.7, -4, 4), F("highlights", "Highlights", 0.0, 0, 2)] + noise,
                  g.final(DXP + DIST_RGB_FINAL, [db]), margin=200)
    return fx("distort", "SX Distort", "S_Distort", "Distort",
              "Refraction through the luminance of a distort layer (or animated noise / the source itself): the "
              "height field is smoothed by an exact gaussian, its gradient displaces the image (with a shift "
              "angle) and lights it as a glassy surface. Resampled with sharp/anisotropic filtering.",
              common + [F("highlights", "Highlights", 0.3, 0, 2)] + noise,
              g.final(DXP + DIST_FINAL, [db]), margin=200)


# ---------------------------------------------------------------- Warp Bubble
BUBBLE = r"""
// Height (z) and slope (xy, per unit of bubble size) of drifting, breathing metaball domes: each cell holds a
// compact (1 - d^2/r^2)^3 dome, domes add up, so the surface and its slope are smooth everywhere.
vec3 wb_field(vec2 q_p) {
    float q_bs = max(bubbleSize, 2.0);
    vec2 q_q = q_p / q_bs;
    vec2 q_i = floor(q_q); vec2 q_f = q_q - q_i;
    float q_t = aurea.time.x * speed;
    float q_sd = floor(randomSeed);
    vec2 q_sl = vec2(0.0); float q_h = 0.0;
    for (int q_y = -2; q_y <= 2; ++q_y) {
        for (int q_x = -2; q_x <= 2; ++q_x) {
            vec2 q_g = vec2(float(q_x), float(q_y));
            vec3 q_a = q_hash3(vec3(q_i + q_g, q_sd));
            vec3 q_b = q_hash3(vec3(q_i + q_g + 57.0, q_sd + 11.0));
            vec2 q_c = q_g + 0.5 + 0.4 * vec2(sin(q_t * (0.45 + q_b.x) + 6.2831853 * q_a.x),
                                              cos(q_t * (0.35 + q_b.y) + 6.2831853 * q_a.y));
            float q_r = (0.55 + 0.6 * q_a.z) * (0.9 + 0.1 * sin(q_t * (0.8 + q_b.z) + q_a.x * 9.0));
            vec2 q_d = q_f - q_c;
            float q_dd = dot(q_d, q_d) / (q_r * q_r);
            if (q_dd < 1.0) {
                float q_u = 1.0 - q_dd;
                q_h += q_r * q_u * q_u * q_u;
                q_sl += -6.0 * q_d / q_r * q_u * q_u;
            }
        }
    }
    return vec3(q_sl, q_h);
}
vec4 aurea_main(vec2 uv) {
    vec3 q_fd = wb_field(dx_px(uv));
    vec2 q_d = q_fd.xy * amount * bubbleSize * 0.25;
    vec4 q_c = q_warp(aurea_source, uv - aurea_px_to_uv(q_d));
    return dx_shade(q_c, q_fd.xy * 0.22, highlights);
}
"""


def warp_bubble():
    return fx("warp-bubble", "SX Warp Bubble", "S_WarpBubble", "Distort",
              "Liquid bubbles: drifting, breathing metaball domes (smooth compact profiles that add up where they "
              "meet) refract the image through their exact analytic slope and catch a soft light with a specular "
              "glint; surface and displacement are smooth everywhere, so nothing tears or aliases.",
              [F("bubbleSize", "Bubble Size (px)", 140, 4, 1000), F("amount", "Amount", 0.3, -2, 2),
               F("speed", "Speed", 1, 0, 10), F("highlights", "Highlights", 0.2, 0, 2),
               F("randomSeed", "Seed", 0, 0, 1000)],
              Graph().final(DXP + BUBBLE), margin=120)


# ---------------------------------------------------------------- Warp Fish Eye
FISHEYE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_R = 0.5 * length(aurea.layer.xy);
    vec2 q_q = (q_p - q_c) / q_R / max(zoom * 0.01, 0.05);
    float q_r = length(q_q);
    float q_k = amount * 0.01;
    float q_rs = q_r;
    float q_ok = 1.0;
    if (q_k > 0.0) {
        float q_tm = 1.55 * (1.0 - exp(-q_k));
        float q_th = q_r * q_tm;
        q_ok = step(q_th, 1.5607);
        q_rs = tan(min(q_th, 1.5607)) / tan(q_tm);
    } else if (q_k < 0.0) {
        float q_ph = -q_k * 1.45;
        q_rs = atan(q_r * tan(q_ph)) / q_ph;
    }
    vec2 q_s = q_c + q_q * (q_rs / max(q_r, 1e-6)) * q_R;
    vec2 q_l = q_s / aurea.layer.xy;
    int q_e = int(edgeMode + 0.5);
    if (q_e == 2) q_l = dx_mirror(q_l);
    vec4 q_col = q_warp(aurea_source, aurea_uv_from_layer(q_l));
    float q_in = q_ok;
    if (q_e != 2) q_in *= step(0.0, q_l.x) * step(0.0, q_l.y) * step(q_l.x, 1.0) * step(q_l.y, 1.0);
    q_col *= q_ok;
    if (q_e == 1) q_col = q_col + vec4(fillColor.rgb * fillColor.a, fillColor.a) * (1.0 - q_in);
    return q_col;
}
"""


def warp_fish_eye():
    return fx("warp-fish-eye", "SX Warp Fish Eye", "S_WarpFishEye", "Distort",
              "Lens projection warp: positive amounts map the image through an equidistant fisheye (centre "
              "magnified, edges compressed, true field-of-view limit), negative amounts through the inverse "
              "pincushion. Zoom, centre, transparent / colour / mirrored outside; resampled anisotropically so "
              "compressed edges do not alias.",
              [PT("center", "Center", (0.5, 0.5)), F("amount", "Amount", 60, -90, 300), F("zoom", "Zoom", 100, 10, 400),
               E("edgeMode", "Outside", ["Transparent", "Fill Color", "Mirror"], 0), C("fillColor", "Fill Color", "#000000")],
              Graph().final(DXP + FISHEYE))


# ---------------------------------------------------------------- Warp Polar
POLAR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = dx_px(uv);
    vec2 q_l0 = q_p / aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_R = max(radius * 0.01 * 0.5 * length(aurea.layer.xy), 1.0);
    vec2 q_l;
    if (conversion < 0.5) {
        vec2 q_v = q_p - q_c;
        float q_a = atan(q_v.x, -q_v.y) - rotation;
        q_l = vec2(fract(q_a / 6.2831853), length(q_v) / q_R);
    } else {
        float q_a = q_l0.x * 6.2831853 + rotation;
        float q_r = q_l0.y * q_R;
        q_l = (q_c + vec2(sin(q_a), -cos(q_a)) * q_r) / aurea.layer.xy;
    }
    q_l = mix(q_l0, q_l, interpolation * 0.01);
    vec2 q_lc = vec2(clamp(q_l.x, 1.5 / aurea.layer.x, 1.0 - 1.5 / aurea.layer.x), q_l.y);
    vec4 q_col = q_warp(aurea_source, aurea_uv_from_layer(q_lc));
    return q_col * step(-1e-4, q_l.y) * step(q_l.y, 1.0001);
}
"""


def warp_polar():
    return fx("warp-polar", "SX Warp Polar", "S_WarpPolar", "Distort",
              "Rectangular-to-polar and polar-to-rectangular conversion around a centre, with radius, rotation "
              "and a blend toward the unwarped image; anisotropic resampling keeps the compressed centre clean "
              "and the angular seam is sampled without filtering artefacts.",
              [E("conversion", "Mode", ["Rect to Polar", "Polar to Rect"]), F("interpolation", "Blend", 100, 0, 100),
               PT("center", "Center", (0.5, 0.5)), F("radius", "Radius", 100, 1, 400), A("rotation", "Rotate", 0)],
              Graph().final(DXP + POLAR))


# ---------------------------------------------------------------- Warp Puddle
PUDDLE = r"""
// Displacement (px) and surface slope of damped ring waves from drops that land at random places and times.
vec4 wp_field(vec2 q_p) {
    vec2 q_disp = vec2(0.0); vec2 q_sl = vec2(0.0);
    float q_t = aurea.time.x * speed;
    float q_k = 6.2831853 / max(wavelength, 1.0);
    int q_n = int(clamp(dropCount, 1.0, 24.0));
    float q_sd = floor(randomSeed);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        vec3 q_h0 = q_hash3(vec3(float(q_i), q_sd, 3.0));
        float q_per = 1.6 + 2.4 * q_h0.x;
        float q_tt = q_t + q_h0.y * q_per;
        float q_cyc = floor(q_tt / q_per);
        float q_tau = q_tt - q_cyc * q_per;
        vec3 q_h = q_hash3(vec3(float(q_i), q_cyc, q_sd + 7.0));
        vec2 q_v = q_p - q_h.xy * aurea.layer.xy;
        float q_r = length(q_v);
        vec2 q_dir = q_v / max(q_r, 1e-3);
        float q_x = q_r - waveSpeed * q_tau;
        float q_env = exp(-damping * q_tau) * (1.0 - smoothstep(-wavelength * 0.35, wavelength * 0.35, q_x))
                    * exp(min(q_x, 0.0) / (wavelength * 5.0)) / sqrt(1.0 + q_r / max(4.0 * wavelength, 1.0));
        float q_c = cos(q_k * q_x) * q_env;
        q_disp += q_dir * amplitude * q_c;
        q_sl += q_dir * amplitude * q_k * q_c;
    }
    return vec4(q_disp, q_sl);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_f = wp_field(dx_px(uv));
    vec4 q_c = q_warp(aurea_source, uv - aurea_px_to_uv(q_f.xy));
    return dx_shade(q_c, q_f.zw * 0.5, highlights);
}
"""


def warp_puddle():
    return fx("warp-puddle", "SX Warp Puddle", "S_WarpPuddle", "Distort",
              "Rain on a puddle: drops land at random places and times and send out damped ring wave packets "
              "(wavelength, propagation speed, damping, geometric spreading) that refract the image and light "
              "its surface; rings interfere where they cross.",
              [F("dropCount", "Drops", 14, 1, 24), F("amplitude", "Amplitude (px)", 5, 0, 100),
               F("wavelength", "Wavelength (px)", 28, 2, 400), F("waveSpeed", "Wave Speed (px/s)", 170, 1, 2000),
               F("damping", "Damping", 0.6, 0, 10), F("speed", "Speed", 1, 0, 10),
               F("highlights", "Highlights", 1.0, 0, 4), F("randomSeed", "Seed", 0, 0, 1000)],
              Graph().final(DXP + PUDDLE), margin=100)


# ---------------------------------------------------------------- Warp Twist
TWIST = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_p - q_c;
    float q_x = clamp(1.0 - length(q_v) / max(radius, 1.0), 0.0, 1.0);
    float q_f = twistMode < 0.5 ? pow(q_x, falloff) : q_x * q_x * q_x * (q_x * (q_x * 6.0 - 15.0) + 10.0);
    vec2 q_s = q_c + dx_rot(q_v, -twistAmount * q_f);
    return q_warp(aurea_source, dx_uv(q_s));
}
"""


def warp_twist():
    return fx("warp-twist", "SX Warp Twist", "S_WarpTwist", "Distort",
              "Twirl around a centre: rotation that falls off to zero at the radius (power or smooth falloff), "
              "any number of turns, resampled with sharp/anisotropic filtering so the tight centre stays clean.",
              [PT("center", "Center", (0.5, 0.5)), A("twistAmount", "Twist", 180, -3600, 3600),
               F("radius", "Radius (px)", 300, 1, 5000), F("falloff", "Falloff", 2, 0.1, 10),
               E("twistMode", "Falloff Shape", ["Power", "Smooth"])],
              Graph().final(DXP + TWIST))


# ---------------------------------------------------------------- Warp Waves
WAVES = r"""
vec2 ww_wave(vec2 q_p, float q_an, float q_amp, float q_wl, float q_sp, float q_ph) {
    vec2 q_k = vec2(cos(q_an), sin(q_an));
    float q_x = dot(q_p, q_k) / max(q_wl, 1.0) * 6.2831853 - aurea.time.x * q_sp * 6.2831853 + q_ph;
    return vec2(-q_k.y, q_k.x) * sin(q_x) * q_amp;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = dx_px(uv);
    vec2 q_d = ww_wave(q_p, angle1, amplitude1, wavelength1, speed1, 0.0)
             + ww_wave(q_p, angle2, amplitude2, wavelength2, speed2, 1.7)
             + ww_wave(q_p, angle3, amplitude3, wavelength3, speed3, 4.1);
    return q_warp(aurea_source, uv - aurea_px_to_uv(q_d));
}
"""


def warp_waves():
    return fx("warp-waves", "SX Warp Waves", "S_WarpWaves", "Distort",
              "Three superposed travelling sine waves, each with its own angle, amplitude, wavelength and speed, "
              "displacing the image across the direction of travel; sharp/anisotropic resampling.",
              [A("angle1", "Wave 1 Angle", 90), F("amplitude1", "Wave 1 Amplitude", 8, 0, 500),
               F("wavelength1", "Wave 1 Wavelength", 120, 2, 4000), F("speed1", "Wave 1 Speed", 0.5, -10, 10),
               A("angle2", "Wave 2 Angle", 20), F("amplitude2", "Wave 2 Amplitude", 4, 0, 500),
               F("wavelength2", "Wave 2 Wavelength", 260, 2, 4000), F("speed2", "Wave 2 Speed", -0.3, -10, 10),
               A("angle3", "Wave 3 Angle", 150), F("amplitude3", "Wave 3 Amplitude", 0, 0, 500),
               F("wavelength3", "Wave 3 Wavelength", 60, 2, 4000), F("speed3", "Wave 3 Speed", 1.0, -10, 10)],
              Graph().final(DXP + WAVES), margin=100)


EFFECTS = [blur(), blur_directional(), rack_defocus(), z_blur(), sharpen(), shake(), _distort(False), _distort(True),
           warp_bubble(), warp_fish_eye(), warp_polar(), warp_puddle(), warp_twist(), warp_waves()]
