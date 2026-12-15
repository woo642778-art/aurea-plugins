"""RX image tools (independent counterparts of RE:Vision Effects PV Feather, RE:Fill, RE:Flex, RE:Lens, RE:Map,
RE:Match, Shade/Shape, SmoothKit and Video Gogh)."""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv, blur_pyramid
from gx_common import G, fx

K = "aurea.layer.x / 1920.0"


# ======================================================================== PV Feather
PVF = r"""
float pv_shape(float q_t) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(falloff + 0.5);
    if (q_m == 1) return q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_m == 2) return q_t * q_t;
    if (q_m == 3) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    if (q_m == 4) return clamp(featherCurve(q_t), 0.0, 1.0);
    return q_t;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    float q_w = max(width * q_k, 0.01);
    vec4 q_b = pf_var(uv, q_w * 0.5);
    int q_t = int(featherType + 0.5);
    float q_f = q_b.a + choke * 0.01;
    float q_a;
    if (q_t == 1) q_a = pv_shape(q_f * 2.0 - 1.0) * (keepInside > 0.5 ? 1.0 : q_s.a);
    else if (q_t == 2) q_a = max(pv_shape(q_f * 2.0), q_s.a);
    else q_a = pv_shape(q_f);
    q_a = clamp(q_a, 0.0, 1.0);
    vec3 q_c;
    if (int(edgeColor + 0.5) == 1) q_c = mix(color.rgb, q_s.a > 0.01 ? q_s.rgb / q_s.a : color.rgb, q_s.a);
    else {
        vec4 q_e = pf_var(uv, q_w * 1.5);
        vec3 q_ext = q_e.a > 1e-4 ? q_e.rgb / q_e.a : vec3(0.0);
        q_c = q_s.a > 0.98 ? q_s.rgb / q_s.a : mix(q_ext, q_s.a > 1e-4 ? q_s.rgb / q_s.a : q_ext, q_s.a);
    }
    if (int(view + 0.5) == 1) return vec4(vec3(q_a), 1.0);
    return vec4(q_c * q_a, q_a);
}
"""


def pv_feather():
    g = G()
    pf, pf_in = blur_pyramid(g, "pf", "aurea_source", 1.0, levels=8)
    passes = g.final(pf + PVF, pf_in)
    p = [E("featherType", "Feather", ["Centered on Edge", "Inward", "Outward"], 0),
         F("width", "Feather Width", 20, 0, 512), F("choke", "Choke / Spread", 0, -50, 50),
         E("falloff", "Falloff Profile", ["Linear", "Smooth", "Ease In", "Ease Out", "Custom Curve"], 1),
         vis(CV("featherCurve", "Feather Curve"), "falloff", 4),
         B("keepInside", "Keep Inside Solid", False),
         E("edgeColor", "Edge Color", ["Extend Source Colors", "Solid Color"], 0), C("color", "Solid Color", "#000000"),
         E("view", "View", ["Result", "Alpha"], 0)]
    presets = [{"id": "soft", "name": "Soft Edge", "set": {"width": 30}},
               {"id": "in", "name": "Inner Vignette", "set": {"featherType": 1, "width": 80}},
               {"id": "glow", "name": "Outer Halo", "set": {"featherType": 2, "width": 60, "falloff": 3}}]
    return fx("pv-feather", "RX PV Feather", "RE:Vision PV Feather", "Matte",
              "Feathers the layer alpha centred, inward or outward with a width up to 512 px from an 8-level gaussian "
              "pyramid, choke / spread, falloff profiles or a custom curve, and edge colours extended from the source.",
              p, passes, presets=presets)


# ======================================================================== RE:Fill
RFP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_h = rf_hole(uv);
    return q_s * (1.0 - q_h);
}
"""
RF_HOLE = r"""
float rf_hole(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_h = int(holeSource + 0.5) == 0 ? 1.0 - smoothstep(threshold * 0.01 - 0.02, threshold * 0.01 + 0.02, q_s.a) : 0.0;
    if (maskLayer_connected) {
        vec4 q_m = texture(maskLayer, aurea_layer_uv(uv));
        float q_v = int(maskChannel + 0.5) == 0 ? q_m.a : dot(q_m.rgb, vec3(0.2126, 0.7152, 0.0722));
        q_h = max(q_h, invertMask > 0.5 ? 1.0 - q_v : q_v);
    }
    return clamp(q_h, 0.0, 1.0);
}
"""
RFF = RF_HOLE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_h = rf_hole(uv);
    if (q_h <= 0.0) return q_s;
    // pull-push: the finest pyramid level that has enough valid coverage gives the fill colour
    vec3 q_c = vec3(0.0); float q_wsum = 0.0;
    for (int q_k = 1; q_k <= 9; ++q_k) {
        vec4 q_l = rp_lev(q_k, uv);
        float q_w = smoothstep(0.02, 0.25, q_l.a) * (1.0 - q_wsum);
        q_w *= exp2(-float(q_k) * smoothness * 0.01);
        if (q_l.a > 1e-4) { q_c += q_l.rgb / q_l.a * q_w; q_wsum += q_w; }
        if (q_wsum > 0.98) break;
    }
    q_c /= max(q_wsum, 1e-4);
    if (grain > 0.0) q_c += (q_hash3(vec3(gx_px(uv), floor(aurea.time.x * 30.0))).x - 0.5) * grain * 0.002;
    vec4 q_fill = vec4(q_c, 1.0);
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(q_h), 1.0);
    float q_a = q_h * opacity * 0.01;
    vec4 q_base = int(holeSource + 0.5) == 0 ? q_s : q_s * (1.0 - q_a);
    return q_base + q_fill * q_a * (1.0 - (int(holeSource + 0.5) == 0 ? q_s.a : 0.0));
}
"""


def re_fill():
    g = G()
    g.add(RF_HOLE + RFP, "rfp", 1.0)
    rp, rp_in = blur_pyramid(g, "rp", "rfp", 1.0, levels=9)
    passes = g.final(rp + RFF, rp_in)
    p = [E("holeSource", "Fill", ["Transparent Areas", "Mask Layer Areas"], 0),
         F("threshold", "Alpha Threshold", 50, 1, 99), LI("maskLayer", "Mask Layer"),
         E("maskChannel", "Mask Channel", ["Alpha", "Luminance"], 0), B("invertMask", "Invert Mask", False),
         F("smoothness", "Smoothness", 0, 0, 100), F("grain", "Add Grain", 0, 0, 100),
         F("opacity", "Opacity", 100, 0, 100), E("view", "View", ["Result", "Fill Area"], 0)]
    return fx("re-fill", "RX RE:Fill", "RE:Vision RE:Fill", "Utility",
              "Fills transparent or masked areas from their surroundings by pull-push interpolation over a 9-level "
              "gaussian pyramid (gaps up to about 1000 px), with smoothness, grain and a fill-area view.", p, passes)


# ======================================================================== RE:Flex
FLEX = r"""
vec2 fl_disp(vec2 q_px) {
    vec2 q_s[4] = vec2[4](aurea_layer_uv(s1), aurea_layer_uv(s2), aurea_layer_uv(s3), aurea_layer_uv(s4));
    vec2 q_d[4] = vec2[4](aurea_layer_uv(d1), aurea_layer_uv(d2), aurea_layer_uv(d3), aurea_layer_uv(d4));
    int q_n = clamp(int(pointCount + 0.5), 1, 4);
    float q_R = max(radius * aurea.layer.x / 1920.0, 1.0);
    vec2 q_acc = vec2(0.0); float q_ws = anchor * 0.01;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_dp = q_d[q_i] * aurea.layer.xy; vec2 q_sp = q_s[q_i] * aurea.layer.xy;
        float q_r = length(q_px - q_dp) / q_R;
        float q_w = int(kernel + 0.5) == 0 ? exp(-q_r * q_r) : 1.0 / (pow(q_r, 2.0 * smoothK) + 1e-4);
        q_acc += (q_sp - q_dp) * q_w; q_ws += q_w;
    }
    return q_acc / max(q_ws, 1e-6);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = gx_px(uv);
    float q_m = clamp(morph * 0.01, 0.0, 1.0);
    vec2 q_d = fl_disp(q_px);
    vec4 q_a = texture(aurea_source, aurea_uv_from_layer((q_px + q_d * q_m) / aurea.layer.xy));
    if (int(mode + 0.5) == 0 || !destLayer_connected) {
        if (showPoints > 0.5) {
            float q_k = aurea.layer.x / 1920.0;
            for (int q_i = 0; q_i < 8; ++q_i) {
                vec2 q_p = q_i == 0 ? s1 : q_i == 1 ? s2 : q_i == 2 ? s3 : q_i == 3 ? s4 : q_i == 4 ? d1 : q_i == 5 ? d2 : q_i == 6 ? d3 : d4;
                float q_dd = length(q_px - aurea_layer_uv(q_p) * aurea.layer.xy);
                q_a = mix(q_a, vec4(q_i < 4 ? vec3(0.2, 0.9, 1.0) : vec3(1.0, 0.4, 0.2), 1.0), 1.0 - smoothstep(4.0 * q_k, 5.5 * q_k, q_dd));
            }
        }
        return q_a;
    }
    vec4 q_b = texture(destLayer, (q_px - q_d * (1.0 - q_m)) / aurea.layer.xy);
    float q_x = clamp((q_m - 0.5) * dissolveSharp + 0.5, 0.0, 1.0);
    return mix(q_a, q_b, q_x);
}
"""


def re_flex():
    pts = [(0.35, 0.35), (0.65, 0.35), (0.35, 0.65), (0.65, 0.65)]
    dst = [(0.38, 0.32), (0.62, 0.38), (0.33, 0.68), (0.68, 0.62)]
    p = [F("morph", "Morph Amount", 0, 0, 100), E("mode", "Mode", ["Warp Only", "Morph to Destination Layer"], 0),
         LI("destLayer", "Destination Layer"), I("pointCount", "Point Pairs", 4, 1, 4)]
    p += [PT(f"s{i + 1}", f"Source Point {i + 1}", d) for i, d in enumerate(pts)]
    p += [PT(f"d{i + 1}", f"Destination Point {i + 1}", d) for i, d in enumerate(dst)]
    p += [E("kernel", "Influence", ["Gaussian (local)", "Inverse Distance (global)"], 0),
          F("radius", "Influence Radius", 250, 5, 5000), F("smoothK", "Inverse Distance Power", 1.5, 0.5, 4),
          F("anchor", "Edge Anchoring", 5, 0, 100), F("dissolveSharp", "Dissolve Sharpness", 1, 1, 20),
          B("showPoints", "Show Points", False)]
    return fx("re-flex", "RX RE:Flex", "RE:Vision RE:Flex", "Distort",
              "Point-driven warp and morph: up to four source / destination point pairs build a smooth displacement "
              "field (gaussian or inverse-distance influence with anchoring); morph warps this layer toward the "
              "destination layer and that layer back, with a cross-dissolve of adjustable sharpness.", p, G().final(FLEX))


# ======================================================================== RE:Lens
LENS = r"""
float ln_f(int q_p, float q_fov) {   // focal length in width units for a horizontal field of view
    float q_h = radians(clamp(q_fov, 1.0, 359.0)) * 0.5;
    if (q_p == 0) return 0.5 / tan(min(q_h, 1.55));
    if (q_p == 1) return 0.5 / q_h;
    if (q_p == 2) return 0.5 / (2.0 * sin(q_h * 0.5));
    if (q_p == 3) return 0.5 / (2.0 * tan(min(q_h * 0.5, 1.55)));
    if (q_p == 4) return 0.5 / sin(min(q_h, 1.5707));
    return 0.5 / q_h;   // equirectangular: radians per width unit
}
vec3 ln_dir(int q_p, vec2 q_x, float q_f, out bool q_ok) {   // image coords (width units, y down) -> ray
    q_ok = true;
    if (q_p == 0) return normalize(vec3(q_x, q_f));
    if (q_p == 5) {
        float q_lon = q_x.x / q_f; float q_lat = q_x.y / q_f;
        if (abs(q_lat) > 1.5708) q_ok = false;
        return vec3(sin(q_lon) * cos(q_lat), sin(q_lat), cos(q_lon) * cos(q_lat));
    }
    float q_r = length(q_x); float q_t;
    if (q_p == 1) q_t = q_r / q_f;
    else if (q_p == 2) { float q_s = q_r / (2.0 * q_f); if (q_s > 1.0) q_ok = false; q_t = 2.0 * asin(min(q_s, 1.0)); }
    else if (q_p == 3) q_t = 2.0 * atan(q_r / (2.0 * q_f));
    else { float q_s = q_r / q_f; if (q_s > 1.0) q_ok = false; q_t = asin(min(q_s, 1.0)); }
    if (q_t > 3.14159) q_ok = false;
    vec2 q_u = q_r > 1e-6 ? q_x / q_r : vec2(0.0);
    return vec3(q_u * sin(q_t), cos(q_t));
}
vec2 ln_proj(int q_p, vec3 q_d, float q_f, out bool q_ok) {   // ray -> image coords
    q_ok = true;
    if (q_p == 0) { if (q_d.z <= 1e-4) q_ok = false; return q_d.xy / max(q_d.z, 1e-4) * q_f; }
    if (q_p == 5) return vec2(atan(q_d.x, q_d.z), asin(clamp(q_d.y, -1.0, 1.0))) * q_f;
    float q_t = acos(clamp(q_d.z, -1.0, 1.0)); float q_l = length(q_d.xy);
    vec2 q_u = q_l > 1e-6 ? q_d.xy / q_l : vec2(0.0);
    float q_r;
    if (q_p == 1) q_r = q_f * q_t;
    else if (q_p == 2) q_r = 2.0 * q_f * sin(q_t * 0.5);
    else if (q_p == 3) { if (q_t > 3.1) q_ok = false; q_r = 2.0 * q_f * tan(min(q_t * 0.5, 1.55)); }
    else { if (q_t > 1.5708) q_ok = false; q_r = q_f * sin(q_t); }
    return q_u * q_r;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    float q_as = aurea.layer.y / aurea.layer.x;
    int q_pi = int(inProj + 0.5); int q_po = int(outProj + 0.5);
    float q_fi = ln_f(q_pi, inFov); float q_fo = ln_f(q_po, outFov);
    vec2 q_x = vec2(q_l.x - 0.5, (q_l.y - 0.5) * q_as) - vec2(outShiftX, outShiftY) * 0.01;
    bool q_ok1; bool q_ok2;
    vec3 q_d = ln_dir(q_po, q_x, q_fo, q_ok1);
    float q_cp = cos(pan), q_sp = sin(pan), q_ct = cos(tilt), q_st = sin(tilt), q_cr = cos(roll), q_sr = sin(roll);
    q_d.xy = vec2(q_cr * q_d.x - q_sr * q_d.y, q_sr * q_d.x + q_cr * q_d.y);
    q_d.yz = vec2(q_ct * q_d.y - q_st * q_d.z, q_st * q_d.y + q_ct * q_d.z);
    q_d.xz = vec2(q_cp * q_d.x + q_sp * q_d.z, -q_sp * q_d.x + q_cp * q_d.z);
    vec2 q_s = ln_proj(q_pi, q_d, q_fi, q_ok2) + vec2(inShiftX, inShiftY) * 0.01;
    vec2 q_su = vec2(q_s.x + 0.5, q_s.y / q_as + 0.5);
    if (!q_ok1 || !q_ok2) return vec4(0.0);
    int q_e = int(edgeMode + 0.5);
    if (q_e == 1) q_su = clamp(q_su, 0.0, 1.0);
    else if (q_e == 2) q_su = vec2(fract(q_su.x), clamp(q_su.y, 0.0, 1.0));
    else if (any(lessThan(q_su, vec2(0.0))) || any(greaterThan(q_su, vec2(1.0)))) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(q_su));
}
"""


def re_lens():
    projs = ["Rectilinear", "Fisheye Equidistant", "Fisheye Equisolid", "Fisheye Stereographic", "Fisheye Orthographic",
             "Equirectangular"]
    p = [E("inProj", "Input Projection", projs, 1), F("inFov", "Input Horizontal FOV", 180, 1, 359),
         E("outProj", "Output Projection", projs, 0), F("outFov", "Output Horizontal FOV", 100, 1, 359),
         A("pan", "Pan", 0), A("tilt", "Tilt", 0), A("roll", "Roll", 0),
         F("inShiftX", "Input Center Shift X", 0, -50, 50), F("inShiftY", "Input Center Shift Y", 0, -50, 50),
         F("outShiftX", "Output Center Shift X", 0, -50, 50), F("outShiftY", "Output Center Shift Y", 0, -50, 50),
         E("edgeMode", "Edges", ["Transparent", "Clamp", "Wrap Horizontally"], 0)]
    presets = [{"id": "defish", "name": "Defish Action Cam", "set": {"inProj": 1, "inFov": 150, "outProj": 0, "outFov": 110}},
               {"id": "fish", "name": "Make Fisheye", "set": {"inProj": 0, "inFov": 90, "outProj": 2, "outFov": 180}},
               {"id": "vr", "name": "360 Look Around", "set": {"inProj": 5, "inFov": 360, "outProj": 0, "outFov": 90}},
               {"id": "little", "name": "Little Planet", "set": {"inProj": 5, "inFov": 360, "outProj": 3, "outFov": 300,
                                                                 "tilt": 90}}]
    return fx("re-lens", "RX RE:Lens", "RE:Vision RE:Lens", "Distort",
              "Converts between lens projections (rectilinear, four fisheye models, equirectangular) with input and "
              "output fields of view, pan / tilt / roll of the virtual camera and centre shifts: defish, add fisheye, "
              "look around 360 footage or make little planets.", p, G().final(LENS), presets=presets)


# ======================================================================== RE:Map
RMAP = r"""
float rm_ch(vec4 q_c, int q_i) { return q_i == 0 ? q_c.r : (q_i == 1 ? q_c.g : q_c.b); }
vec4 rm_tex(vec2 q_t) {
    vec2 q_c = q_t - 0.5;
    float q_r = rotation; q_c = vec2(cos(q_r) * q_c.x - sin(q_r) * q_c.y, sin(q_r) * q_c.x + cos(q_r) * q_c.y);
    q_t = q_c * vec2(tileU, tileV) + 0.5 + vec2(offsetU, offsetV) * 0.01;
    q_t = int(wrap + 0.5) == 0 ? fract(q_t) : (int(wrap + 0.5) == 1 ? 1.0 - abs(1.0 - mod(q_t, 2.0)) : clamp(q_t, 0.0, 1.0));
    return textureLayer_connected ? texture(textureLayer, q_t) : vec4(vec3(mod(floor(q_t.x * 8.0) + floor(q_t.y * 8.0), 2.0)), 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec2 q_t = vec2(rm_ch(q_u, int(uChannel + 0.5)), rm_ch(q_u, int(vChannel + 0.5)));
    if (flipV > 0.5) q_t.y = 1.0 - q_t.y;
    vec2 q_dx = dFdx(q_t) * 0.25; vec2 q_dy = dFdy(q_t) * 0.25;
    vec4 q_c = (rm_tex(q_t + q_dx + q_dy) + rm_tex(q_t - q_dx + q_dy) + rm_tex(q_t + q_dx - q_dy) + rm_tex(q_t - q_dx - q_dy)) * 0.25;
    if (shadingLayer_connected) {
        vec4 q_sh = texture(shadingLayer, aurea_layer_uv(uv));
        q_c.rgb *= mix(vec3(1.0), q_sh.rgb * 2.0, shading * 0.01);
    }
    int q_am = int(alphaMode + 0.5);
    float q_a = q_am == 0 ? q_s.a : (q_am == 1 ? q_c.a : q_s.a * q_c.a);
    vec3 q_rgb = q_c.a > 1e-4 ? q_c.rgb / q_c.a : q_c.rgb;
    return vec4(q_rgb * q_a, q_a);
}
"""


def re_map():
    ch = ["Red", "Green", "Blue"]
    p = [LI("textureLayer", "Texture Layer"), E("uChannel", "U From", ch, 0), E("vChannel", "V From", ch, 1),
         B("flipV", "Flip V", True), F("tileU", "Tile U", 1, 0.01, 100), F("tileV", "Tile V", 1, 0.01, 100),
         F("offsetU", "Offset U", 0, -1000, 1000), F("offsetV", "Offset V", 0, -1000, 1000), A("rotation", "Rotation", 0),
         E("wrap", "Wrap", ["Repeat", "Mirror", "Clamp"], 0),
         LI("shadingLayer", "Shading Layer (multiply, 50% grey = neutral)"), F("shading", "Shading Amount", 100, 0, 100),
         E("alphaMode", "Alpha", ["UV Map Alpha", "Texture Alpha", "Both"], 0)]
    return fx("re-map", "RX RE:Map", "RE:Vision RE:Map", "Utility",
              "Re-textures a rendered UV pass: this layer's channels are read as texture coordinates for a texture "
              "layer, with channel choice, flip, tiling, offset, rotation, wrap modes, derivative-based supersampling, "
              "a shading layer and alpha options.", p, G().final(RMAP))


# ======================================================================== RE:Match
RM_STATS = r"""
vec3 mt_ycc(vec3 q_c) { vec3 q_e = q_tosrgb(clamp(q_c, 0.0, 1.0)); float q_y = dot(q_e, vec3(0.2126, 0.7152, 0.0722)); return vec3(q_y, q_e.b - q_y, q_e.r - q_y); }
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    if (q_t.y > 0 || q_t.x > 3) return vec4(0.0);
    bool q_ref = q_t.x >= 2;
    if (q_ref && !refLayer_connected) return vec4(0.0);
    vec3 q_s1 = vec3(0.0); vec3 q_s2 = vec3(0.0); float q_n = 0.0;
    for (int q_j = 0; q_j < 24; ++q_j) for (int q_i = 0; q_i < 24; ++q_i) {
        vec2 q_l = (vec2(float(q_i), float(q_j)) + 0.5) / 24.0;
        q_l = mix(vec2(0.5), q_l, area * 0.01);
        vec4 q_c = q_ref ? texture(refLayer, q_l) : texture(aurea_source, aurea_uv_from_layer(q_l));
        if (q_c.a < 0.5) continue;
        vec3 q_y = mt_ycc(q_c.rgb / q_c.a);
        q_s1 += q_y; q_s2 += q_y * q_y; q_n += 1.0;
    }
    vec3 q_m = q_s1 / max(q_n, 1.0);
    vec3 q_sd = sqrt(max(q_s2 / max(q_n, 1.0) - q_m * q_m, vec3(1e-6)));
    return (q_t.x == 0 || q_t.x == 2) ? vec4(q_m, 1.0) : vec4(q_sd, 1.0);
}
"""
RM_FINAL = r"""
vec3 mt_ycc(vec3 q_c) { vec3 q_e = q_tosrgb(clamp(q_c, 0.0, 1.0)); float q_y = dot(q_e, vec3(0.2126, 0.7152, 0.0722)); return vec3(q_y, q_e.b - q_y, q_e.r - q_y); }
vec3 mt_rgb(vec3 q_y) { float q_r = q_y.z + q_y.x; float q_b = q_y.y + q_y.x; return q_tolin(vec3(q_r, (q_y.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152, q_b)); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    if (!refLayer_connected || q_s.a <= 0.0) return q_s;
    vec3 q_ms = texelFetch(mst, ivec2(0, 0), 0).rgb; vec3 q_ss = texelFetch(mst, ivec2(1, 0), 0).rgb;
    vec3 q_mr = texelFetch(mst, ivec2(2, 0), 0).rgb; vec3 q_sr = texelFetch(mst, ivec2(3, 0), 0).rgb;
    vec3 q_y = mt_ycc(q_s.rgb / q_s.a);
    int q_m = int(matchMode + 0.5);
    vec3 q_g = q_m == 0 ? vec3(1.0) : clamp(q_sr / max(q_ss, vec3(1e-3)), vec3(0.2), vec3(5.0));
    vec3 q_o = (q_y - q_ms) * q_g + q_mr;
    vec3 q_w = vec3(lumaAmt, chromaAmt, chromaAmt) * 0.01;
    q_o = mix(q_y, q_o, q_w);
    if (localOn > 0.5) {
        vec3 q_ls = mt_ycc(q_up(LS, uv).rgb / max(q_up(LS, uv).a, 1e-4));
        vec3 q_lr = mt_ycc(q_up(LR, uv).rgb / max(q_up(LR, uv).a, 1e-4));
        q_o += (q_lr - q_ls) * localAmt * 0.01 * vec3(0.5, 1.0, 1.0);
    }
    vec3 q_c = mt_rgb(q_o);
    return vec4(mix(q_s.rgb / q_s.a, q_c, amount * 0.01) * q_s.a, q_s.a);
}
"""


def re_match():
    g = G()
    g.add(RM_STATS, "mst", 0.125)
    g.add("vec4 aurea_main(vec2 uv) { return refLayer_connected ? texture(refLayer, aurea_layer_uv(uv)) : vec4(0.0); }",
          "mrf", 0.25)
    ls = gauss_hv(g, "mls", "aurea_source", f"localSize * {K}", 0.125, active="localOn > 0.5", src_scale=1.0)
    lr = gauss_hv(g, "mlr", "mrf", f"localSize * {K}", 0.125, active="localOn > 0.5", src_scale=0.25)
    passes = g.final(RM_FINAL.replace("LS", ls).replace("LR", lr), ["mst", ls, lr])
    p = [LI("refLayer", "Reference Layer"), F("amount", "Amount", 100, 0, 100),
         E("matchMode", "Match", ["Average Color", "Average and Contrast"], 1),
         F("lumaAmt", "Luminance Match", 100, 0, 100), F("chromaAmt", "Color Match", 100, 0, 100),
         F("area", "Analysis Area", 100, 10, 100),
         B("localOn", "Local Match", False), vis(F("localSize", "Local Region Size", 200, 10, 2000), "localOn", True),
         vis(F("localAmt", "Local Amount", 50, 0, 100), "localOn", True)]
    return fx("re-match", "RX RE:Match", "RE:Vision RE:Match", "Color",
              "Matches this layer's colour to a reference layer: per-channel mean and standard deviation in Y'CbCr over "
              "a selectable analysis area, separate luminance and colour amounts, and an optional local match of "
              "regional averages.", p, passes)


# ======================================================================== Shade/Shape
SS = r"""
float ss_h(vec2 uv) {
    float q_a = ss_var(uv, bevel * aurea.layer.x / 1920.0 * 0.5).a;
    int q_p = int(profile + 0.5);
    if (q_p == 1) q_a = clamp(q_a * 2.0 - 0.5, 0.0, 1.0);
    else if (q_p == 2) q_a = smoothstep(0.0, 0.6, q_a);
    else if (q_p == 3) q_a = 1.0 - abs(q_a * 2.0 - 1.0);
    else q_a = sqrt(max(1.0 - (1.0 - q_a) * (1.0 - q_a), 0.0));
    return q_a * height;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    if (q_s.a <= 0.0) return q_s;
    vec2 q_e = aurea_px_to_uv(vec2(1.5 * aurea.layer.x / 1920.0 + 0.5));
    float q_k = 1.5 * aurea.layer.x / 1920.0 + 0.5;
    float q_hx = ss_h(uv + vec2(q_e.x, 0.0)) - ss_h(uv - vec2(q_e.x, 0.0));
    float q_hy = ss_h(uv + vec2(0.0, q_e.y)) - ss_h(uv - vec2(0.0, q_e.y));
    vec3 q_n = normalize(vec3(-q_hx, -q_hy, 2.0 * q_k / max(aurea.layer.x / 1920.0, 1e-3) * 0.02));
    vec3 q_L = normalize(vec3(cos(lightAngle) * cos(radians(elevation)), sin(lightAngle) * cos(radians(elevation)), sin(radians(elevation))));
    vec3 q_V = vec3(0.0, 0.0, 1.0); vec3 q_H = normalize(q_L + q_V);
    float q_d = max(dot(q_n, q_L), 0.0);
    float q_sp = pow(max(dot(q_n, q_H), 0.0), shininess) * specular * 0.01;
    vec3 q_base = int(surface + 0.5) == 0 ? q_s.rgb / q_s.a : surfColor.rgb;
    vec3 q_c = q_base * (ambient * 0.01 + q_d * diffuse * 0.01) + lightColor.rgb * q_sp;
    if (envLayer_connected && reflection > 0.0) {
        vec3 q_r = reflect(-q_V, q_n);
        vec2 q_eu = q_r.xy * 0.5 / sqrt(max(2.0 * (q_r.z + 1.0), 1e-4)) * 2.0 * 0.5 + 0.5;
        q_c = mix(q_c, texture(envLayer, q_eu).rgb, reflection * 0.01);
    }
    return vec4(q_c * q_s.a, q_s.a);
}
"""


def shade_shape():
    g = G()
    ss, ss_in = blur_pyramid(g, "ss", "aurea_source", 1.0, levels=7)
    passes = g.final(ss + SS, ss_in)
    p = [F("bevel", "Bevel Width", 24, 1, 256), F("height", "Height", 100, 0, 1000),
         E("profile", "Profile", ["Round", "Linear Bevel", "Plateau", "Ridge"], 0),
         A("lightAngle", "Light Direction", -135), F("elevation", "Light Elevation", 40, 1, 90),
         C("lightColor", "Light Color", "#FFFFFF"),
         F("ambient", "Ambient", 30, 0, 200), F("diffuse", "Diffuse", 90, 0, 300),
         F("specular", "Specular", 60, 0, 500), F("shininess", "Shininess", 24, 1, 256),
         E("surface", "Surface Color", ["From Layer", "Solid Color"], 0), C("surfColor", "Solid Color", "#C8A050"),
         LI("envLayer", "Reflection Map"), F("reflection", "Reflection", 0, 0, 100)]
    presets = [{"id": "gold", "name": "Gold Emboss", "set": {"surface": 1, "surfColor": "#D4A848", "specular": 140, "shininess": 60}},
               {"id": "pillow", "name": "Pillow", "set": {"bevel": 60, "profile": 0, "specular": 20}},
               {"id": "chisel", "name": "Chisel", "set": {"profile": 1, "bevel": 12, "specular": 90}},
               {"id": "ridge", "name": "Ridge", "set": {"profile": 3, "bevel": 30}}]
    return fx("shade-shape", "RX Shade/Shape", "RE:Vision Shade/Shape", "Stylize",
              "Inflates the layer's alpha into a lit 3D surface: height from a gaussian-pyramid distance profile "
              "(round, bevel, plateau, ridge), Blinn-Phong lighting with direction, elevation, ambient, diffuse and "
              "specular, surface colour and a sphere-mapped reflection layer.", p, passes, presets=presets)


# ======================================================================== SmoothKit
SK = r"""
float sk_amt(vec2 uv) {
    if (!mapLayer_connected) return 1.0;
    vec4 q_m = texture(mapLayer, aurea_layer_uv(uv));
    float q_v = int(mapChannel + 0.5) == 0 ? dot(q_m.rgb, vec3(0.2126, 0.7152, 0.0722)) : q_m.a;
    q_v = mapInvert > 0.5 ? 1.0 - q_v : q_v;
    return mix(mapMin * 0.01, 1.0, q_v);
}
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_a = sk_amt(uv) * amount * q_k;
    int q_m = int(mode + 0.5);
    if (q_a < 0.05) return texture(aurea_source, uv);
    if (q_m == 0) return sk_var(uv, q_a * 0.5);
    int q_n = clamp(int(samples + 0.5), 4, 64);
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    vec2 q_px = gx_px(uv); vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = float(q_i) / float(q_n - 1) - 0.5;
        float q_w = exp(-q_t * q_t * 8.0 * gaussian * 0.01);
        vec2 q_p;
        if (q_m == 1) q_p = q_px + vec2(cos(angle), sin(angle)) * q_t * q_a * 2.0;
        else if (q_m == 2) q_p = q_c + (q_px - q_c) * (1.0 + q_t * q_a * 0.002);
        else {
            float q_r = q_t * q_a * 0.002; vec2 q_v = q_px - q_c;
            q_p = q_c + vec2(cos(q_r) * q_v.x - sin(q_r) * q_v.y, sin(q_r) * q_v.x + cos(q_r) * q_v.y);
        }
        q_acc += texture(aurea_source, aurea_uv_from_layer(q_p / aurea.layer.xy)) * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}
"""


def smoothkit():
    g = G()
    sk, sk_in = blur_pyramid(g, "sk", "aurea_source", 1.0, levels=8)
    passes = g.final(sk + SK, sk_in)
    p = [E("mode", "Blur Type", ["Gaussian", "Directional", "Radial (Zoom)", "Spin"], 0),
         F("amount", "Blur Amount", 20, 0, 1000), A("angle", "Direction", 0), PT("center", "Center"),
         I("samples", "Samples", 32, 4, 64), F("gaussian", "Gaussian Weighting", 50, 0, 100),
         LI("mapLayer", "Blur Map Layer"), E("mapChannel", "Map Channel", ["Luminance", "Alpha"], 0),
         B("mapInvert", "Invert Map", False), F("mapMin", "Minimum Blur (map black)", 0, 0, 100)]
    return fx("smoothkit", "RX SmoothKit", "RE:Vision SmoothKit", "Blur",
              "Gaussian (8-level pyramid, any size), directional, radial and spin blurs whose amount can vary per "
              "pixel from a blur map layer, with sample count and gaussian weighting.", p, passes)


# ======================================================================== Video Gogh
VG_TENSOR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea_px_to_uv(vec2(1.0 / max(aurea.layer.z, 1e-3)));
    float q_l[9];
    for (int q_i = 0; q_i < 9; ++q_i) {
        vec2 q_o = vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * q_t;
        q_l[q_i] = dot(q_tosrgb(clamp(texture(aurea_source, uv + q_o).rgb, 0.0, 1.0)), vec3(0.2126, 0.7152, 0.0722));
    }
    float q_gx = q_l[2] + 2.0 * q_l[5] + q_l[8] - q_l[0] - 2.0 * q_l[3] - q_l[6];
    float q_gy = q_l[6] + 2.0 * q_l[7] + q_l[8] - q_l[0] - 2.0 * q_l[1] - q_l[2];
    return vec4(q_gx * q_gx, q_gy * q_gy, q_gx * q_gy, 1.0);
}
"""
VG = r"""
vec2 vg_tan(vec2 uv) {
    vec3 q_j = texture(TENS, uv).rgb;
    float q_a = q_j.x - q_j.y; float q_l = sqrt(q_a * q_a + 4.0 * q_j.z * q_j.z);
    vec2 q_e = vec2(q_j.z * 2.0, q_j.y - q_j.x + q_l);   // eigenvector of the larger eigenvalue (gradient)
    if (dot(q_e, q_e) < 1e-10) return vec2(cos(defaultAngle), sin(defaultAngle));
    q_e = normalize(q_e);
    return vec2(-q_e.y, q_e.x);   // tangent: along edges
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    float q_len = strokeLength * q_k; float q_st = q_len / 12.0;
    float q_bs = max(brushSize * q_k, 1.0);
    vec2 q_px = gx_px(uv);
    float q_sd = floor(aurea.time.x * max(boil, 0.0)) * 7.31 + seed;
    // line integral along the flow of both the image and a brush-sized noise: streaky strokes
    vec4 q_acc = q_s; float q_ws = 1.0;
    float q_n0 = q_noise(vec3(q_px / q_bs, q_sd)); float q_nacc = q_n0;
    vec3 q_cv = q_hash3(vec3(floor(q_px / q_bs), q_sd)) - 0.5; vec3 q_cacc = q_cv;
    for (int q_d = 0; q_d < 2; ++q_d) {
        vec2 q_p = q_px; vec2 q_prev = vg_tan(uv) * (q_d == 0 ? 1.0 : -1.0);
        for (int q_i = 1; q_i <= 12; ++q_i) {
            vec2 q_t = vg_tan(aurea_uv_from_layer(q_p / aurea.layer.xy));
            if (dot(q_t, q_prev) < 0.0) q_t = -q_t;
            q_p += q_t * q_st; q_prev = q_t;
            float q_w = 1.0 - float(q_i) / 13.0;
            vec2 q_u = aurea_uv_from_layer(q_p / aurea.layer.xy);
            q_acc += texture(aurea_source, q_u) * q_w;
            q_nacc += q_noise(vec3(q_p / q_bs, q_sd)) * q_w;
            q_cacc += (q_hash3(vec3(floor(q_p / q_bs), q_sd)) - 0.5) * q_w;
            q_ws += q_w;
        }
    }
    vec4 q_c = q_acc / q_ws;
    float q_tex = q_nacc / q_ws * 2.5;
    vec3 q_var = q_cacc / q_ws * 2.0;
    vec2 q_tn = vg_tan(uv);
    float q_br = q_noise(vec3(dot(q_px, vec2(-q_tn.y, q_tn.x)) / max(q_bs * 0.12, 0.6), dot(q_px, q_tn) / max(q_len, 1.0), q_sd + 3.0));
    vec3 q_e = q_tosrgb(clamp(q_c.rgb / max(q_c.a, 1e-4), 0.0, 1.0));
    q_e *= 1.0 + q_var.x * colorVar * 0.004 + q_tex * colorVar * 0.0015;
    q_e += (q_var - q_var.x) * colorVar * 0.0015;
    q_e = mix(vec3(dot(q_e, vec3(0.2126, 0.7152, 0.0722))), q_e, saturation * 0.01);
    q_e *= 1.0 + q_br * bristle * 0.0015;
    float q_cnv = q_fbm(vec3(q_px / max(q_k, 1e-3) * 0.02, 3.0), 4, 0.5, 2.0);
    q_e *= 1.0 + q_cnv * canvas * 0.003;
    vec2 q_lg = vec2(cos(lightAngle), sin(lightAngle));
    float q_emb = dot(vec2(dFdx(q_tex), dFdy(q_tex)) / max(aurea.layer.z, 1e-3), q_lg) * q_bs * 0.5;
    q_e += clamp(q_emb, -1.0, 1.0) * emboss * 0.003;
    vec3 q_o = mix(q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0)), q_e, mixAmt * 0.01);
    return vec4(q_tolin(max(q_o, 0.0)) * q_s.a, q_s.a);
}
"""


def video_gogh():
    g = G()
    g.add(VG_TENSOR, "vgt", 0.5)
    vs = gauss_hv(g, "vgs", "vgt", f"detail * {K} + 1.0", 0.5)
    passes = g.final(VG.replace("TENS", vs), [vs])
    p = [F("brushSize", "Brush Size", 14, 2, 200), F("strokeLength", "Stroke Length", 40, 2, 400),
         F("detail", "Detail Smoothing", 6, 0, 60), F("colorVar", "Color Variation", 25, 0, 100),
         F("saturation", "Saturation", 115, 0, 300), F("bristle", "Bristle Texture", 40, 0, 100),
         F("emboss", "Paint Relief", 35, 0, 100), A("lightAngle", "Relief Light", -45),
         F("canvas", "Canvas Texture", 25, 0, 100), A("defaultAngle", "Flat Area Direction", 45),
         F("boil", "Boil (re-paint per second)", 0, 0, 30), F("seed", "Random Seed", 1, 0, 1000),
         F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "impasto", "name": "Impasto", "set": {"brushSize": 20, "emboss": 80, "bristle": 70}},
               {"id": "fine", "name": "Fine Brush", "set": {"brushSize": 6, "strokeLength": 20, "detail": 2}},
               {"id": "swirl", "name": "Swirling Strokes", "set": {"strokeLength": 120, "detail": 16}},
               {"id": "boil", "name": "Animated Paint", "set": {"boil": 8}}]
    return fx("video-gogh", "RX Video Gogh", "RE:Vision Video Gogh", "Stylize",
              "Painterly rendering: brush strokes integrated along the smoothed structure-tensor flow (24-step line "
              "integral), per-stroke colour variation, bristle texture, paint relief lighting, canvas grain and "
              "optional boiling.", p, passes, presets=presets)


EFFECTS = [pv_feather(), re_fill(), re_flex(), re_lens(), re_map(), re_match(), shade_shape(), smoothkit(), video_gogh()]
