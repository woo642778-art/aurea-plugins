"""BX warp tools (independent counterparts of BAO Boa, Layer Sculptor, Perspective Changer, Distortion Selector).

Boa                 the layer is bent along a bezier path (a mask of the layer, baked into parameters by the script).
                    Inverse mapping: every output pixel is projected onto the path (exact bezier foot point with
                    arc length and signed normal distance), which gives the layer coordinate along the axis
                    (start / end / stretch / slide modes, loop on closed paths) and across it (thickness scale with
                    start / end taper and per-vertex scale, linear or cosine). Undistort lengths keep the first or
                    last part of the layer rigid along the end tangents. Bicubic sampling, 1 / 4 / 9 x supersampling.
Layer Sculptor      cage warp: up to four mask pairs (reference shape at the selection time or a reference mask,
                    current animated shape) resampled to polygons. Mean value coordinates of each output pixel in the
                    current polygon give its position in the reference polygon; outside, the displacement fades over
                    a falloff distance. Distortion amount, mask order, in-betweens through the resampling.
Perspective Changer two-way corner pin: a homography from four source points to four destination points (or a
                    virtual camera: tilt, pan, roll, field of view, shift), computed before sampling; anisotropic
                    filtering along the Jacobian's major axis with bicubic taps, edge modes, inverse.
Distortion Selector limits the distortion effects placed before it to selected areas: the undistorted image comes
                    from a reference layer; selection by up to four mask shapes, built-in shapes and a luma/alpha
                    matte, feathered by a true distance; either crossfades or scales the distortion itself, measured
                    as a displacement field by coarse-to-fine block matching between the reference and the input.
"""
from lib import F, I, A, B, E, C, PT, LI, vis
from qlib import gauss_hv
from bx_common import (PX, BXP, BX_JS, fx, G, mask_params, poly_params, show_data_param, glsl_path_arrays,
                       glsl_path_api, glsl_poly_arrays, glsl_mvc)

EFFECTS = []


def _js_header(name, slug):
    return BX_JS + f'\nvar BX_NAME = "{name}";\nvar BX_KEY = "community.bxfx.{slug}";\n'


# ======================================================================== Boa
BOA_N = 16
BOA_DEFAULT = [((0.08, 0.62), (0.0, 0.0), (0.14, -0.22)),
               ((0.5, 0.5), (-0.16, 0.0), (0.16, 0.0)),
               ((0.92, 0.38), (-0.14, 0.22), (0.0, 0.0))]

BOA_FINAL = PX + BXP + glsl_path_arrays("p", BOA_N, with_scale=True) + glsl_path_api("p", BOA_N) + r"""
// layer extent along / across the axis
float boa_W() { return axis > 0.5 ? aurea.layer.y : aurea.layer.x; }
float boa_H() { return axis > 0.5 ? aurea.layer.x : aurea.layer.y; }
vec2 boa_layer(float q_X, float q_Y) { return axis > 0.5 ? vec2(q_Y, q_X) : vec2(q_X, q_Y); }
// arc length -> axis coordinate (and back); q_L = path length
float boa_base(float q_L) { return startMode > 0.5 ? startPos * 0.01 * max(q_L - boa_W() * scaleAll * 0.01, 0.0) : startPos * 0.01 * q_L; }
float boa_dXds(float q_L) {
    if (stretch > 0.5) return boa_W() / max((endPos - startPos) * 0.01 * q_L, 1e-3);
    return 1.0 / max(scaleAll * 0.01, 1e-3);
}
float boa_X(float q_s, float q_L) {
    if (stretch > 0.5) return (q_s - startPos * 0.01 * q_L) * boa_dXds(q_L);
    float q_x = q_s - boa_base(q_L);
    if (bx_pC && loopClosed > 0.5) q_x = mod(q_x, q_L);
    return q_x * boa_dXds(q_L);
}
float boa_s(float q_X, float q_L) {
    if (stretch > 0.5) return startPos * 0.01 * q_L + q_X / boa_dXds(q_L);
    return boa_base(q_L) + q_X / boa_dXds(q_L);
}
// thickness factor at an axis position and a path location
float boa_k(float q_X, int q_seg, float q_t) {
    float q_u = clamp(q_X / max(boa_W(), 1.0), 0.0, 1.0);
    float q_tp = mix(taperStart, taperEnd, interp > 0.5 ? 0.5 - 0.5 * cos(3.14159265 * q_u) : q_u) * 0.01;
    float q_v = perVertex > 0.5 ? bx_pscale(q_seg, q_t, interp) : 1.0;
    return max(scaleAll * 0.01 * q_tp * q_v, 1e-3);
}
// output layer px -> source layer px (x) and a validity flag (y < 0 = nothing)
vec3 boa_map(vec2 q_q) {
    vec4 q_h = bx_pproject(q_q, true);
    float q_L = max(bx_plen, 1e-3);
    float q_sgn = flipSide > 0.5 ? -1.0 : 1.0;
    float q_X = boa_X(q_h.x, q_L);
    int q_seg = bx_phitSeg; float q_t = bx_phitT;
    float q_d = q_h.y;
    // undistorted (rigid) ends
    if (undEnd > 0.0) {
        float q_xr = boa_W() - undEnd;
        vec4 q_f = bx_pat(boa_s(q_xr, q_L));
        vec2 q_n = vec2(-q_f.w, q_f.z);
        float q_u = dot(q_q - q_f.xy, q_f.zw), q_v = dot(q_q - q_f.xy, q_n);
        if (q_u > 0.0 && (q_X > q_xr || abs(q_v) <= abs(q_d))) {
            q_X = q_xr + q_u * boa_dXds(q_L); q_d = q_v; q_seg = bx_patSeg; q_t = bx_patT;
        }
    }
    if (undStart > 0.0) {
        float q_xr = undStart;
        vec4 q_f = bx_pat(boa_s(q_xr, q_L));
        vec2 q_n = vec2(-q_f.w, q_f.z);
        float q_u = dot(q_q - q_f.xy, q_f.zw), q_v = dot(q_q - q_f.xy, q_n);
        if (q_u < 0.0 && (q_X < q_xr || abs(q_v) <= abs(q_d))) {
            q_X = q_xr + q_u * boa_dXds(q_L); q_d = q_v; q_seg = bx_patSeg; q_t = bx_patT;
        }
    }
    float q_k = boa_k(q_X, q_seg, q_t);
    float q_Y = axisPos * 0.01 * boa_H() + q_sgn * (q_d - normalOffset) / q_k;
    bool q_ok = q_X >= -0.5 && q_X <= boa_W() + 0.5;
    if (extendEnds > 0.5) q_ok = true;
    return vec3(boa_layer(q_X, q_Y), q_ok ? 1.0 : -1.0);
}
vec4 boa_read(vec3 q_m) {
    if (q_m.z < 0.0) return vec4(0.0);
    return sampling > 0.5 ? bx_sample_cubic(q_m.xy) : bx_sample(q_m.xy, 0.0);
}
vec4 aurea_main(vec2 uv) {
    bx_pload();
    vec2 q_p = px_px(uv);
    vec4 q_out;
    if (bx_psegs() == 0) {
        q_out = texture(aurea_source, uv);
    } else if (view > 0.5) {
        vec4 q_h = bx_pproject(q_p, true);
        float q_L = max(bx_plen, 1e-3);
        float q_X = boa_X(q_h.x, q_L) / max(boa_W(), 1.0);
        float q_d = q_h.y / max(boa_H(), 1.0);
        vec3 q_c = vec3(fract(q_X * 4.0), 0.5 + 0.5 * sin(q_d * 40.0), q_X >= 0.0 && q_X <= 1.0 ? 1.0 : 0.25);
        q_out = vec4(q_c * 0.85, 1.0);
    } else {
        vec2 q_dx = dFdx(q_p), q_dy = dFdy(q_p);
        int q_ss = quality > 1.5 ? 3 : (quality > 0.5 ? 2 : 1);
        vec4 q_acc = vec4(0.0);
        for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
            if (q_i >= q_ss || q_j >= q_ss) continue;
            vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_ss) - 0.5;
            q_acc += boa_read(boa_map(q_p + q_dx * q_o.x + q_dy * q_o.y));
        }
        q_out = q_acc / float(q_ss * q_ss);
        if (keepOriginal > 0.5) q_out = q_out + texture(aurea_source, uv) * (1.0 - q_out.a);
    }
    if (showPath > 0.5 && bx_psegs() > 0) {
        float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
        float q_w = 2.0 * px_k() + q_aa;
        q_out = bx_over(q_out, pathColor.rgb, bx_line(bx_pdist(q_p), q_w, q_aa) * 0.9);
        for (int q_j = 0; q_j < BX_PMAX; ++q_j) {
            if (q_j >= bx_pN) break;
            vec2 q_v = bx_pV[q_j];
            q_out = bx_over(q_out, vec3(1.0), bx_dot(q_p, q_v, 6.0 * px_k(), q_aa));
            q_out = bx_over(q_out, pathColor.rgb, bx_dot(q_p, q_v, 4.0 * px_k(), q_aa));
            if (length(bx_pO[q_j]) > 0.5) q_out = bx_over(q_out, vec3(1.0), bx_dot(q_p, q_v + bx_pO[q_j], 3.0 * px_k(), q_aa));
            if (length(bx_pI[q_j]) > 0.5) q_out = bx_over(q_out, vec3(1.0), bx_dot(q_p, q_v + bx_pI[q_j], 3.0 * px_k(), q_aa));
        }
    }
    return q_out;
}
"""

BOA_JS = r"""
function boaLoadMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var r = bxBakePath(layer, fx, bxGet(fx, "maskIndex"), "p", 16, bxGet(fx, "bakeStep"));
        if (bxGet(fx, "maskToNone") > 0.5) {
            var m = bxMask(layer, bxGet(fx, "maskIndex"));
            try { m.mode = "none"; } catch (err) { }
        }
        bxReport(r.keys > 0 ? "Path baked: " + r.vertices + " vertices, " + r.keys + " keyframes."
                            : "Path loaded: " + r.vertices + " vertices.");
        return true;
    } catch (err) { return bxFail(err); }
}
// the current path parameters back into a new mask (mode None), to edit it with the mask tools
function boaPathToMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var n = Math.round(bxGet(fx, "pCount"));
        if (n < 2) throw new Error("The effect has no path yet.");
        var units = bxGet(fx, "pUnits") > 0.5;
        var k = [1, 1];
        if (!units) {
            var w = bxGet(fx, "layerWidth"), h = bxGet(fx, "layerHeight");
            if (!(w > 0 && h > 0)) { var sz = bxLayerSize(layer); w = sz[0]; h = sz[1]; }
            if (!(w > 0 && h > 0)) throw new Error("Set Layer Width / Height (advanced) to convert the default path.");
            k = [w, h];
        }
        var p = {vertices: [], inTangents: [], outTangents: [], closed: bxGet(fx, "pClosed") > 0.5};
        for (var i = 0; i < n; i++) {
            p.vertices.push([bxGet(fx, "p" + i + "x") * k[0], bxGet(fx, "p" + i + "y") * k[1]]);
            p.inTangents.push([bxGet(fx, "p" + i + "ix") * k[0], bxGet(fx, "p" + i + "iy") * k[1]]);
            p.outTangents.push([bxGet(fx, "p" + i + "ox") * k[0], bxGet(fx, "p" + i + "oy") * k[1]]);
        }
        var m = layer.addMask(p);
        try { m.mode = "none"; } catch (err) { }
        bxReport("Mask created from the path (" + n + " vertices).");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def boa():
    g = G()
    params = [
        B("showPath", "Show Path & Vertices", True),
        C("pathColor", "Path Colour", "#29C5FF"),
        I("maskIndex", "Mask (number)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        B("maskToNone", "Set Mask Mode to None", True),
        F("startPos", "Start %", 0, -100, 200),
        F("endPos", "End %", 100, -100, 200),
        B("stretch", "Stretch Along Path", True),
        E("startMode", "Start Point", ["Full Path Length", "Path Length minus Layer Width"], 0),
        B("loopClosed", "Loop on Closed Path", True),
        E("axis", "Layer Axis", ["Horizontal", "Vertical"], 0),
        F("axisPos", "Axis Position %", 50, -100, 200),
        F("normalOffset", "Offset From Path", 0, -2000, 2000),
        B("flipSide", "Flip Side", False),
        F("scaleAll", "Scale %", 100, 1, 1000),
        F("taperStart", "Scale at Start %", 100, 0, 1000),
        F("taperEnd", "Scale at End %", 100, 0, 1000),
        B("perVertex", "Per-Vertex Scale", False),
        E("interp", "Scale Interpolation", ["Linear", "Cosine"], 1),
        F("undStart", "Undistort Start (px)", 0, 0, 5000),
        F("undEnd", "Undistort End (px)", 0, 0, 5000),
        B("extendEnds", "Extend Layer Beyond Ends", False),
        B("keepOriginal", "Show Original Under", False),
        E("quality", "Quality", ["Draft", "High (4x)", "Best (9x)"], 1),
        E("sampling", "Sampling", ["Bilinear", "Bicubic"], 1),
        E("view", "View", ["Result", "Path Coordinates"], 0),
        show_data_param(),
        vis(F("layerWidth", "Layer Width (for Path to Mask)", 0, 0, 16384), "showData", True),
        vis(F("layerHeight", "Layer Height (for Path to Mask)", 0, 0, 16384), "showData", True),
    ] + mask_params("p", BOA_N, "Path", BOA_DEFAULT, with_scale=True)
    gates = {"endPos": ("stretch", True), "startMode": ("stretch", False), "loopClosed": ("stretch", False),
             "interp": ("perVertex", True), "pathColor": ("showPath", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    g.final(BOA_FINAL)
    presets = [
        {"name": "Snake Along Path", "set": {"stretch": False, "startPos": 0, "taperEnd": 40}},
        {"name": "Fit Whole Path", "set": {"stretch": True, "startPos": 0, "endPos": 100}},
        {"name": "Write On", "set": {"stretch": True, "startPos": 0, "endPos": 60}},
        {"name": "Tapered Ribbon", "set": {"taperStart": 20, "taperEnd": 20, "perVertex": False}},
        {"name": "Rigid Hand", "set": {"undEnd": 200, "stretch": True}},
        {"name": "Debug Coordinates", "set": {"view": 1}},
    ]
    script = _js_header("BX Boa", "boa") + BOA_JS
    ui = {"actions": [
        {"id": "boaLoad", "title": "Boa: Load Mask Into Path", "placement": "layer.menu", "call": "boaLoadMask"},
        {"id": "boaLoadBar", "title": "Boa: Load Mask", "placement": "layer.toolbar", "icon": "link", "call": "boaLoadMask"},
        {"id": "boaToMask", "title": "Boa: Path to New Mask", "placement": "layer.menu", "call": "boaPathToMask"},
    ]}
    return fx("boa", "BX Boa", "Boa", "Distort",
              "Bends the layer along a bezier path: the layer's mask is baked into the effect by the 'Boa: Load Mask"
              " Into Path' action (keyframed when the mask moves). Start / end / stretch or slide along the path,"
              " loop on closed paths, horizontal or vertical axis, thickness scale with start / end taper and"
              " per-vertex scale (linear or cosine), rigid undistorted ends, bicubic sampling with supersampling,"
              " path overlay and a coordinate view.",
              params, g.passes, presets=presets, margin=1200, script=script, ui=ui)


EFFECTS.append(boa())


# ======================================================================== Layer Sculptor
LS_K = 4          # cages
LS_N = 24         # points per polygon

LS_FINAL = PX + BXP + "".join(glsl_poly_arrays(f"r{k}", LS_N) + glsl_poly_arrays(f"c{k}", LS_N) for k in range(LS_K)) \
    + glsl_mvc(LS_N) + r"""
float ls_on(int q_k) {
    float q_v[4] = float[4](cage1On, cage2On, cage3On, cage4On);
    float q_a[4] = float[4](cage1Amt, cage2Amt, cage3Amt, cage4Amt);
    return q_v[q_k] > 0.5 ? q_a[q_k] * 0.01 : 0.0;
}
// inverse of one cage: output point -> point before this cage (displacement interpolated by mean value
// coordinates in the current polygon, faded outside over the falloff distance)
vec2 ls_inv(vec2 q_p, vec2 q_r[24], vec2 q_c[24], int q_n, float q_amt, out float q_inside) {
    q_inside = 0.0;
    if (q_n < 3 || q_amt == 0.0) return q_p;
    float q_sd = bx_poly_sd(q_p, q_c, q_n);
    float q_fall = max(falloff * px_k() * 4.0, 0.5);
    float q_f = q_sd <= 0.0 ? 1.0 : 1.0 - smoothstep(0.0, q_fall, q_sd);
    if (falloffCurve > 0.5 && q_sd > 0.0) { float q_u = clamp(q_sd / q_fall, 0.0, 1.0); q_f = pow(1.0 - q_u, 2.0) * (1.0 + 2.0 * q_u); }
    q_inside = q_sd <= 0.0 ? 1.0 : 0.0;
    vec2 q_d = vec2(0.0);
    if (q_sd <= 0.0) {
        // inside: mean value interpolation of the vertex displacements (exact for affine moves)
        float q_w[24];
        bool q_ok = bx_mvc(q_p, q_c, q_n, q_w);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            q_d += q_ok ? q_w[q_i] * (q_r[q_i] - q_c[q_i]) : (q_w[q_i] > 0.5 ? q_r[q_i] - q_c[q_i] : vec2(0.0));
        }
    } else {
        // outside: displacement of the nearest boundary point (MVC reduce to linear interpolation on the edges,
        // so this is continuous with the inside) instead of extrapolating, which would grow without bound
        float q_best = 1e20;
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            int q_j = q_i + 1 >= q_n ? 0 : q_i + 1;
            vec2 q_e = q_c[q_j] - q_c[q_i];
            float q_t = clamp(dot(q_p - q_c[q_i], q_e) / max(dot(q_e, q_e), 1e-9), 0.0, 1.0);
            float q_dd = length(q_p - q_c[q_i] - q_e * q_t);
            if (q_dd < q_best) { q_best = q_dd; q_d = mix(q_r[q_i] - q_c[q_i], q_r[q_j] - q_c[q_j], q_t); }
        }
        // no folding: the fade must be wider than the largest displacement it fades (|grad(d f)| < 1);
        // one width per cage so the fade stays a function of the distance alone
        if (noFold > 0.5) {
            float q_mx = 0.0;
            for (int q_i = 0; q_i < 24; ++q_i) { if (q_i >= q_n) break; q_mx = max(q_mx, length(q_r[q_i] - q_c[q_i])); }
            q_fall = max(q_fall, 1.6 * q_mx * abs(q_amt * distortion * 0.01));
        }
        q_f = 1.0 - smoothstep(0.0, q_fall, q_sd);
        if (falloffCurve > 0.5) { float q_u = clamp(q_sd / q_fall, 0.0, 1.0); q_f = pow(1.0 - q_u, 2.0) * (1.0 + 2.0 * q_u); }
        if (q_f <= 0.0) return q_p;
    }
    float q_lim = 4.0 * max(aurea.layer.x, aurea.layer.y);
    if (length(q_d) > q_lim) q_d *= q_lim / length(q_d);
    return q_p + q_d * q_f * q_amt * distortion * 0.01;
}
vec2 ls_map(vec2 q_p) {
    vec2 q_k = dataUnits > 0.5 ? vec2(1.0) : aurea.layer.xy;
    bx_r0load(q_k); bx_c0load(q_k); bx_r1load(q_k); bx_c1load(q_k);
    bx_r2load(q_k); bx_c2load(q_k); bx_r3load(q_k); bx_c3load(q_k);
    float q_in;
    vec2 q_q = q_p;
    // forward order is cage 1 then 2, 3, 4: invert from the last
    q_q = ls_inv(q_q, bx_r3P, bx_c3P, min(bx_r3Np, bx_c3Np), ls_on(3), q_in);
    q_q = ls_inv(q_q, bx_r2P, bx_c2P, min(bx_r2Np, bx_c2Np), ls_on(2), q_in);
    q_q = ls_inv(q_q, bx_r1P, bx_c1P, min(bx_r1Np, bx_c1Np), ls_on(1), q_in);
    q_q = ls_inv(q_q, bx_r0P, bx_c0P, min(bx_r0Np, bx_c0Np), ls_on(0), q_in);
    return q_q;
}
float ls_cage_line(vec2 q_p, vec2 q_c[24], int q_n, float q_w) {
    if (q_n < 2) return 0.0;
    float q_d = 1e20;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        int q_j = q_i + 1 >= q_n ? 0 : q_i + 1;
        q_d = min(q_d, bx_sd_seg(q_p, q_c[q_i], q_c[q_j]));
    }
    float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
    return bx_line(q_d, q_w, q_aa);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec2 q_dx = dFdx(q_p), q_dy = dFdy(q_p);
    int q_ss = quality > 1.5 ? 3 : (quality > 0.5 ? 2 : 1);
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
        if (q_i >= q_ss || q_j >= q_ss) continue;
        vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_ss) - 0.5;
        vec2 q_s = ls_map(q_p + q_dx * q_o.x + q_dy * q_o.y);
        q_acc += sampling > 0.5 ? bx_sample_cubic(q_s) : bx_sample(q_s, edges);
    }
    vec4 q_out = q_acc / float(q_ss * q_ss);
    if (view > 0.5) {
        vec2 q_s = ls_map(q_p);
        vec2 q_g = abs(fract(q_s / (40.0 * px_k())) - 0.5);
        float q_l = 1.0 - smoothstep(0.0, 0.06, min(q_g.x, q_g.y));
        q_out = mix(vec4(q_out.rgb * 0.5, 1.0), vec4(0.2, 0.8, 1.0, 1.0), q_l);
    }
    if (showCages > 0.5) {
        float q_w = 2.0 * px_k() + 1.0 / max(aurea.layer.z, 1e-3);
        ls_map(q_p);   // loads the cages
        for (int q_k = 0; q_k < 4; ++q_k) {
            if (ls_on(q_k) == 0.0) continue;
            vec3 q_col = px_hue(float(q_k) * 0.23 + 0.55);
            float q_a = q_k == 0 ? ls_cage_line(q_p, bx_c0P, bx_c0Np, q_w) : q_k == 1 ? ls_cage_line(q_p, bx_c1P, bx_c1Np, q_w)
                      : q_k == 2 ? ls_cage_line(q_p, bx_c2P, bx_c2Np, q_w) : ls_cage_line(q_p, bx_c3P, bx_c3Np, q_w);
            float q_b = q_k == 0 ? ls_cage_line(q_p, bx_r0P, bx_r0Np, q_w * 0.6) : q_k == 1 ? ls_cage_line(q_p, bx_r1P, bx_r1Np, q_w * 0.6)
                      : q_k == 2 ? ls_cage_line(q_p, bx_r2P, bx_r2Np, q_w * 0.6) : ls_cage_line(q_p, bx_r3P, bx_r3Np, q_w * 0.6);
            q_out = bx_over(q_out, q_col * 0.5, q_b * 0.7);
            q_out = bx_over(q_out, q_col, q_a);
        }
    }
    return q_out;
}
"""

LS_JS = r"""
// sample a path at (segment, t) locations distributed by the segment lengths of `ref`
function lsLocations(ref, n) {
    var ns = bxSegCount(ref);
    var lens = [], tot = 0;
    for (var s = 0; s < ns; s++) {
        var l = 0, prev = bxBez(ref, s, 0);
        for (var k = 1; k <= 16; k++) {
            var cur = bxBez(ref, s, k / 16);
            l += Math.sqrt((cur[0] - prev[0]) * (cur[0] - prev[0]) + (cur[1] - prev[1]) * (cur[1] - prev[1]));
            prev = cur;
        }
        lens.push(l); tot += l;
    }
    var locs = [];
    var cnt = ref.closed ? n : n - 1;
    for (var i = 0; i < n; i++) {
        var target = cnt > 0 ? tot * i / cnt : 0, acc = 0, seg = 0;
        while (seg < ns - 1 && acc + lens[seg] < target) { acc += lens[seg]; seg++; }
        locs.push([seg, lens[seg] > 0 ? Math.min(1, (target - acc) / lens[seg]) : 0]);
    }
    return locs;
}
function lsAt(p, locs) {
    var out = [];
    for (var i = 0; i < locs.length; i++) out.push(bxBez(p, locs[i][0], locs[i][1]));
    return out;
}
function lsPair(ref, cur, n) {
    if (ref.vertices.length === cur.vertices.length && ref.closed === cur.closed) {
        var locs = lsLocations(ref, n);
        return [lsAt(ref, locs), lsAt(cur, locs)];
    }
    // different topology (reference mask): arc-length resampling, aligned at the nearest start point
    var a = bxResample(ref, n), b = bxResample(cur, n);
    var best = 0, bd = 1e30;
    for (var s = 0; s < n; s++) {
        var d = 0;
        for (var i = 0; i < n; i++) {
            var u = a[i], v = b[(i + s) % n];
            d += (u[0] - v[0]) * (u[0] - v[0]) + (u[1] - v[1]) * (u[1] - v[1]);
        }
        if (d < bd) { bd = d; best = s; }
    }
    var bb = [];
    for (var j = 0; j < n; j++) bb.push(b[(j + best) % n]);
    if (bxSignedArea(a) * bxSignedArea(bb) < 0) bb.reverse();
    return [a, bb];
}
function lsLoadMasks() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var all = bxMasks(layer);
        if (all.length === 0) throw new Error("Draw a mask on the layer first.");
        var step = bxGet(fx, "bakeStep");
        var times = bxTimes(layer, step, 600);
        var selT = bxGet(fx, "selTime");
        var used = 0, keys = 0;
        bxSet(fx, "dataUnits", 1, null);
        for (var k = 0; k < 4; k++) {
            var on = bxGet(fx, "cage" + (k + 1) + "On") > 0.5;
            var mi = Math.round(bxGet(fx, "cage" + (k + 1) + "Mask"));
            if (!on || mi < 1 || mi > all.length) { bxSet(fx, "r" + k + "N", 0, null); bxSet(fx, "c" + k + "N", 0, null); continue; }
            var m = all[mi - 1];
            var refMode = bxGet(fx, "cage" + (k + 1) + "Ref");
            var refShape;
            if (refMode > 0.5) {
                var ri = Math.round(bxGet(fx, "cage" + (k + 1) + "RefMask"));
                if (ri < 1 || ri > all.length) throw new Error("Cage " + (k + 1) + ": reference mask " + ri + " does not exist.");
                refShape = bxMaskPathAt(all[ri - 1], selT);
                try { all[ri - 1].mode = "none"; } catch (err) { }
            } else {
                refShape = bxMaskPathAt(m, selT);
            }
            try { m.mode = "none"; } catch (err) { }
            var rc = lsPair(refShape, refShape, 24)[0];
            var rp = "r" + k, cp = "c" + k;
            var ids = [rp + "N", cp + "N"];
            for (var i = 0; i < 24; i++) { ids.push(cp + i + "x"); ids.push(cp + i + "y"); }
            for (var j = 0; j < ids.length; j++) bxClearKeys(bxProp(fx, ids[j]));
            bxWritePoly(fx, rp, 24, lsPair(refShape, refShape, 24)[0], null);
            if (bxAnimated(m, times)) {
                for (var s = 0; s < times.length; s++) {
                    var pr = lsPair(refShape, bxMaskPathAt(m, times[s]), 24);
                    bxWritePoly(fx, cp, 24, pr[1], times[s]);
                    if (typeof ui !== "undefined" && ui.progress) ui.progress((s + 1) / times.length, "Cage " + (k + 1));
                }
                keys += times.length;
            } else {
                bxWritePoly(fx, cp, 24, lsPair(refShape, bxMaskPathAt(m, bxComp().time), 24)[1], null);
            }
            used++;
        }
        bxReport(used + " cage(s) loaded" + (keys ? ", " + keys + " keyframes." : "."));
        return true;
    } catch (err) { return bxFail(err); }
}
// set the selection time to the playhead
function lsSelectTime() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        bxSet(fx, "selTime", bxComp().time, null);
        bxReport("Selection time set to " + bxComp().time.toFixed(2) + " s. Now animate the masks and load them.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def _ls_demo(kind):
    # relative demo cages (square around the centre); the current shape pushes one edge
    sq = [(0.3 + 0.4 * i / 6, 0.3) for i in range(6)] + [(0.7, 0.3 + 0.4 * i / 6) for i in range(6)] + \
         [(0.7 - 0.4 * i / 6, 0.7) for i in range(6)] + [(0.3, 0.7 - 0.4 * i / 6) for i in range(6)]
    import math
    cur = []
    for (x, y) in sq:
        if kind == "bulge":
            dx, dy = x - 0.5, y - 0.5
            r = math.hypot(dx, dy)
            k = 1.18 if True else 1.0
            cur.append((0.5 + dx * k, 0.5 + dy * k * (1.0 if abs(dx) > 0.19 else 1.25)))
        elif kind == "lean":
            cur.append((x + (0.7 - y) * 0.22, y))
        else:  # squash
            cur.append((0.5 + (x - 0.5) * 1.35, 0.7 - (0.7 - y) * 0.6))
    s = {"dataUnits": 0, "cage1On": True, "r0N": 24, "c0N": 24}
    for i, ((x, y), (u, v)) in enumerate(zip(sq, cur)):
        s[f"r0{i}x"], s[f"r0{i}y"] = round(x, 4), round(y, 4)
        s[f"c0{i}x"], s[f"c0{i}y"] = round(u, 4), round(v, 4)
    return s


def layer_sculptor():
    g = G()
    params = [
        F("distortion", "Distortion %", 100, -200, 300),
        F("falloff", "Outside Falloff", 60, 0, 1000),
        E("falloffCurve", "Falloff Curve", ["Smooth", "Hermite"], 0),
        B("noFold", "Prevent Folding", True),
        F("selTime", "Selection Time (s)", 0, 0, 3600),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
    ]
    for k in range(LS_K):
        params += [B(f"cage{k + 1}On", f"Mask {k + 1} Distortion", k == 0),
                   vis(I(f"cage{k + 1}Mask", f"Mask {k + 1}: Mask Number", k + 1, 1, 32), f"cage{k + 1}On", True),
                   vis(E(f"cage{k + 1}Ref", f"Mask {k + 1}: Reference", ["Selection Time", "Reference Mask"], 0),
                       f"cage{k + 1}On", True),
                   vis(I(f"cage{k + 1}RefMask", f"Mask {k + 1}: Reference Mask", k + 2, 1, 32), f"cage{k + 1}On", True),
                   vis(F(f"cage{k + 1}Amt", f"Mask {k + 1}: Amount %", 100, -200, 300), f"cage{k + 1}On", True)]
    params += [
        B("showCages", "Show Masks", True),
        E("quality", "Quality", ["Draft", "High (4x)", "Best (9x)"], 1),
        E("sampling", "Sampling", ["Bilinear", "Bicubic"], 1),
        E("edges", "Edges", ["Transparent", "Clamp", "Repeat", "Mirror"], 0),
        E("view", "View", ["Result", "Distortion Grid"], 0),
        show_data_param(),
        vis(E("dataUnits", "Data Units", ["Relative to Layer", "Layer Pixels"], 0), "showData", True),
    ]
    for k in range(LS_K):
        params += poly_params(f"r{k}", LS_N, f"Mask {k + 1} Reference") + poly_params(f"c{k}", LS_N, f"Mask {k + 1} Current")
    g.final(LS_FINAL)
    presets = [
        {"name": "Demo Bulge", "set": _ls_demo("bulge")},
        {"name": "Demo Lean", "set": _ls_demo("lean")},
        {"name": "Demo Squash", "set": _ls_demo("squash")},
        {"name": "Grid View", "set": dict(_ls_demo("lean"), view=1)},
    ]
    script = _js_header("BX Layer Sculptor", "layer-sculptor") + LS_JS
    ui = {"actions": [
        {"id": "lsLoad", "title": "Layer Sculptor: Load Masks", "placement": "layer.menu", "call": "lsLoadMasks"},
        {"id": "lsLoadBar", "title": "Layer Sculptor: Load Masks", "placement": "layer.toolbar", "icon": "brush",
         "call": "lsLoadMasks"},
        {"id": "lsSel", "title": "Layer Sculptor: Selection Time = Playhead", "placement": "layer.menu",
         "call": "lsSelectTime"},
    ]}
    return fx("layer-sculptor", "BX Layer Sculptor", "Layer Sculptor", "Distort",
              "Warps the layer by moving masks drawn on it: each of up to four masks is compared with its shape at the"
              " selection time (or with a reference mask) and the region inside follows it smoothly (mean value"
              " coordinates of a 24-point cage), fading outside over a falloff. Distortion amount per mask and in"
              " total, ordered masks, supersampled bicubic rendering, a distortion grid view. 'Layer Sculptor: Load"
              " Masks' bakes the masks into the effect.",
              params, g.passes, presets=presets, margin=600, script=script, ui=ui, texture_params=True)


EFFECTS.append(layer_sculptor())


# ======================================================================== Perspective Changer
# Homographies are built from the corner points before any pixel is sampled (one projective map per pixel, no
# intermediate resampling). Filtering: the analytic Jacobian of the inverse map gives the source footprint of
# each output pixel; its singular values pick a level of a 4-level prefiltered pyramid (minor axis) and a number
# of taps along the major axis (anisotropic), so strongly receding planes stay sharp across and smooth along.
PC_HEAD = PX + BXP + r"""
// unit square (0,0) (1,0) (1,1) (0,1) -> quad p0..p3 (Heckbert 1989), column-major, x' = M (u, v, 1)
mat3 pc_sq2q(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_d1 = q_p1 - q_p2, q_d2 = q_p3 - q_p2, q_s = q_p0 - q_p1 + q_p2 - q_p3;
    float q_g = 0.0, q_h = 0.0;
    if (abs(q_s.x) > 1e-9 || abs(q_s.y) > 1e-9) {
        float q_den = q_d1.x * q_d2.y - q_d2.x * q_d1.y;
        if (abs(q_den) < 1e-12) q_den = q_den < 0.0 ? -1e-12 : 1e-12;
        q_g = (q_s.x * q_d2.y - q_d2.x * q_s.y) / q_den;
        q_h = (q_d1.x * q_s.y - q_s.x * q_d1.y) / q_den;
    }
    return mat3(q_p1.x - q_p0.x + q_g * q_p1.x, q_p1.y - q_p0.y + q_g * q_p1.y, q_g,
                q_p3.x - q_p0.x + q_h * q_p3.x, q_p3.y - q_p0.y + q_h * q_p3.y, q_h,
                q_p0.x, q_p0.y, 1.0);
}
mat3 pc_tr(vec2 q_t) { return mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, q_t.x, q_t.y, 1.0); }
float pc_det(mat3 q_m) { return determinant(q_m); }
mat3 pc_inv(mat3 q_m) { float q_d = determinant(q_m); return abs(q_d) < 1e-20 ? mat3(1.0) : inverse(q_m); }
// selection and transformation points in layer px
void pc_points(out vec2 q_s[4], out vec2 q_d[4]) {
    q_s[0] = px_pt(sel1); q_s[1] = px_pt(sel2); q_s[2] = px_pt(sel3); q_s[3] = px_pt(sel4);
    q_d[0] = px_pt(dst1); q_d[1] = px_pt(dst2); q_d[2] = px_pt(dst3); q_d[3] = px_pt(dst4);
    float q_a = pinAmount * 0.01;
    for (int q_i = 0; q_i < 4; ++q_i) q_d[q_i] = q_s[q_i] + (q_d[q_i] - q_s[q_i]) * q_a;
}
// forward corner pin (source -> output)
mat3 pc_pin() {
    if (pinOn < 0.5) return mat3(1.0);
    vec2 q_s[4], q_d[4];
    pc_points(q_s, q_d);
    mat3 q_S = pc_sq2q(q_s[0], q_s[1], q_s[2], q_s[3]);
    mat3 q_D = pc_sq2q(q_d[0], q_d[1], q_d[2], q_d[3]);
    return direction > 0.5 ? q_S * pc_inv(q_D) : q_D * pc_inv(q_S);
}
// forward virtual camera: the layer plane turned about the pivot and seen through a pinhole whose field of
// view spans the layer width at rest (identity when every angle is 0, zoom 100 and shift 0)
mat3 pc_cam() {
    if (camOn < 0.5) return mat3(1.0);
    float q_f = 0.5 * aurea.layer.x / tan(clamp(fov, 1.0, 175.0) * 0.00872665);
    float q_cx = cos(tilt), q_sx = -sin(tilt), q_cy = cos(pan), q_sy = sin(pan), q_cz = cos(roll), q_sz = sin(roll);
    mat3 q_rx = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_ry = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_rz = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    mat3 q_r = q_rz * q_rx * q_ry;
    vec3 q_r1 = q_r[0], q_r2 = q_r[1];
    float q_z = zoom * 0.01;
    float q_dist = q_f * max(camDistance * 0.01, 0.05);
    // homogeneous: (f z (R X).xy, (R X).z + dist), X = (x, y, 0) about the pivot; normalised so rest = identity
    mat3 q_m = mat3(q_f * q_z * q_r1.x, q_f * q_z * q_r1.y, q_r1.z,
                    q_f * q_z * q_r2.x, q_f * q_z * q_r2.y, q_r2.z,
                    0.0, 0.0, q_dist);
    q_m = q_m * (q_dist / q_f);
    vec2 q_pv = px_pt(pivot);
    vec2 q_sh = vec2(shiftX, shiftY) * px_k();
    return pc_tr(q_pv + q_sh) * q_m * pc_tr(-q_pv);
}
mat3 pc_forward() {
    mat3 q_p = pc_pin(), q_c = pc_cam();
    return order > 0.5 ? q_p * q_c : q_c * q_p;
}
"""

PC_LEVELS = [("pc1", 0.5, "aurea_source"), ("pc2", 0.25, "pc1"), ("pc3", 0.125, "pc2"), ("pc4", 0.125, "pc3")]

PC_FINAL = PC_HEAD + r"""
// edge mode applied to a layer px position (transparent keeps it; coverage is computed analytically)
vec2 pc_wrap(vec2 q_p) {
    vec2 q_r = q_p / aurea.layer.xy;
    if (edges > 2.5) q_r = 1.0 - abs(1.0 - mod(q_r, 2.0));
    else if (edges > 1.5) q_r = fract(q_r);
    else q_r = clamp(q_r, vec2(0.0), vec2(1.0));
    return q_r * aurea.layer.xy;
}
vec4 pc_level(int q_k, vec2 q_p) {
    vec2 q_uv = aurea_uv_from_layer(pc_wrap(q_p) / aurea.layer.xy);
    if (q_k <= 0) return sampling > 0.5 ? bx_sample_cubic(pc_wrap(q_p)) : texture(aurea_source, q_uv);
    if (q_k == 1) return texture(pc1, q_uv);
    if (q_k == 2) return texture(pc2, q_uv);
    if (q_k == 3) return texture(pc3, q_uv);
    return texture(pc4, q_uv);
}
vec4 pc_lod(vec2 q_p, float q_lod) {
    if (prefilter < 0.5 || q_lod <= 0.0) return pc_level(0, q_p);
    q_lod = min(q_lod, 4.0);
    int q_k = int(floor(q_lod));
    float q_t = q_lod - float(q_k);
    vec4 q_a = pc_level(q_k, q_p);
    return q_t > 0.001 ? mix(q_a, pc_level(min(q_k + 1, 4), q_p), q_t) : q_a;
}
float pc_line(vec2 q_p, vec2 q_q[4], float q_w) {
    float q_d = 1e20;
    for (int q_i = 0; q_i < 4; ++q_i) q_d = min(q_d, bx_sd_seg(q_p, q_q[q_i], q_q[(q_i + 1) % 4]));
    return bx_line(q_d, q_w, 1.0 / max(aurea.layer.z, 1e-3));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = px_px(uv);
    mat3 q_fw = pc_forward();
    mat3 q_iv = pc_inv(q_fw);
    vec3 q_h = q_iv * vec3(q_q, 1.0);
    vec4 q_out = vec4(0.0);
    float q_vis = q_h.z > 1e-7 ? 1.0 : 0.0;
    vec2 q_s = q_h.xy / max(q_h.z, 1e-7);
    if (q_vis > 0.0) {
        // analytic Jacobian of the inverse map (source px per output px; equal to source texels per output pixel)
        vec2 q_jx = (q_iv[0].xy - q_s * q_iv[0].z) / q_h.z;
        vec2 q_jy = (q_iv[1].xy - q_s * q_iv[1].z) / q_h.z;
        float q_A = q_jx.x * q_jx.x + q_jy.x * q_jy.x;
        float q_B = q_jx.x * q_jx.y + q_jy.x * q_jy.y;
        float q_C = q_jx.y * q_jx.y + q_jy.y * q_jy.y;
        float q_tr = 0.5 * (q_A + q_C), q_dd = sqrt(max(0.25 * (q_A - q_C) * (q_A - q_C) + q_B * q_B, 0.0));
        float q_s1 = sqrt(max(q_tr + q_dd, 0.0)), q_s2 = sqrt(max(q_tr - q_dd, 0.0));
        vec2 q_e1 = vec2(q_B, q_tr + q_dd - q_A), q_e2 = vec2(q_tr + q_dd - q_C, q_B);
        vec2 q_dir = dot(q_e1, q_e1) > dot(q_e2, q_e2) ? q_e1 : q_e2;
        q_dir = dot(q_dir, q_dir) > 1e-12 ? normalize(q_dir) : vec2(1.0, 0.0);
        float q_blur = max(sharpness, 0.25);
        q_s1 *= q_blur; q_s2 *= q_blur;
        int q_max = aniso > 2.5 ? 16 : (aniso > 1.5 ? 8 : (aniso > 0.5 ? 4 : 1));
        int q_n = int(clamp(ceil(q_s1 / max(q_s2, 1.0)), 1.0, float(q_max)));
        float q_lod = log2(max(max(q_s1 / float(q_n), q_s2), 1e-6));
        vec2 q_ax = q_dir * q_s1 / max(aurea.layer.z, 1e-6);   // major axis in layer px
        vec4 q_acc = vec4(0.0); float q_ws = 0.0;
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (q_i >= q_n) break;
            float q_t = q_n == 1 ? 0.0 : (float(q_i) + 0.5) / float(q_n) - 0.5;
            float q_w = exp(-q_t * q_t * 4.5);          // gaussian along the major axis
            q_acc += pc_lod(q_s + q_ax * q_t, q_lod) * q_w; q_ws += q_w;
        }
        q_out = q_acc / max(q_ws, 1e-6);
        // analytic edge coverage (transparent edges): distance to each layer border in output pixels
        if (edges < 0.5) {
            float q_gx = max(length(vec2(q_jx.x, q_jy.x)), 1e-6) / aurea.layer.z;
            float q_gy = max(length(vec2(q_jx.y, q_jy.y)), 1e-6) / aurea.layer.z;
            float q_cov = clamp(0.5 + q_s.x / q_gx, 0.0, 1.0) * clamp(0.5 + (aurea.layer.x - q_s.x) / q_gx, 0.0, 1.0)
                        * clamp(0.5 + q_s.y / q_gy, 0.0, 1.0) * clamp(0.5 + (aurea.layer.y - q_s.y) / q_gy, 0.0, 1.0);
            q_out *= q_cov;
        }
        // crop to the selection quad (in its own square coordinates)
        if (crop > 0.5) {
            vec2 q_ps[4], q_pd[4];
            pc_points(q_ps, q_pd);
            vec3 q_u = pc_inv(pc_sq2q(q_ps[0], q_ps[1], q_ps[2], q_ps[3])) * vec3(q_s, 1.0);
            vec2 q_uv2 = q_u.xy / q_u.z;
            vec2 q_fw2 = max(fwidth(q_uv2), vec2(1e-6));
            vec2 q_c2 = clamp(0.5 + min(q_uv2, 1.0 - q_uv2) / q_fw2, 0.0, 1.0);
            float q_in = q_u.z > 0.0 ? q_c2.x * q_c2.y : 0.0;
            q_out *= crop > 1.5 ? 1.0 - q_in : q_in;
        }
        // fade toward the horizon (strong compression)
        if (horizonFade > 0.0) {
            float q_end = mix(96.0, 3.0, horizonFade * 0.01);
            q_out *= 1.0 - smoothstep(q_end * 0.3, q_end, q_s1 / q_blur);
        }
        if (showGrid > 0.5) {
            vec2 q_g = abs(fract(q_s / (gridSize * px_k())) - 0.5);
            vec2 q_gw = vec2(length(vec2(q_jx.x, q_jy.x)), length(vec2(q_jx.y, q_jy.y))) / aurea.layer.z / (gridSize * px_k());
            vec2 q_l = 1.0 - smoothstep(vec2(0.0), q_gw * 1.5, q_g);
            float q_line = max(q_l.x, q_l.y) * q_out.a;
            q_out = bx_over(q_out, gridColor.rgb, q_line * 0.8);
        }
    }
    if (showPoints > 0.5) {
        vec2 q_ps[4], q_pd[4];
        pc_points(q_ps, q_pd);
        float q_w = 1.5 * px_k() + 1.0 / max(aurea.layer.z, 1e-3);
        float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
        q_out = bx_over(q_out, vec3(1.0, 0.55, 0.1), pc_line(q_q, q_ps, q_w) * 0.8);
        q_out = bx_over(q_out, vec3(0.2, 0.85, 1.0), pc_line(q_q, q_pd, q_w));
        for (int q_i = 0; q_i < 4; ++q_i) {
            float q_r = (7.0 + float(q_i) * 2.0) * px_k() + 1.5 * q_aa;
            q_out = bx_over(q_out, vec3(1.0, 0.55, 0.1), bx_ring(q_q, q_ps[q_i], q_r, q_w, q_aa));
            q_out = bx_over(q_out, vec3(0.2, 0.85, 1.0), bx_dot(q_q, q_pd[q_i], q_r * 0.7, q_aa));
        }
    }
    return q_out;
}
"""

PC_JS = r"""
var PC_SEL = ["sel1", "sel2", "sel3", "sel4"], PC_DST = ["dst1", "dst2", "dst3", "dst4"];
// the four corners of a mask (its first four vertices; a rectangle mask gives them in drawing order),
// reordered to top-left, top-right, bottom-right, bottom-left
function pcCorners(path) {
    var v = path.vertices;
    if (v.length < 4) throw new Error("The mask needs at least four vertices.");
    var q = [v[0], v[1], v[2], v[3]];
    if (v.length > 4) {
        // more vertices: the four extreme ones along the diagonals
        var best = [null, null, null, null], sc = [-1e30, -1e30, -1e30, -1e30];
        var dirs = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
        for (var i = 0; i < v.length; i++) for (var k = 0; k < 4; k++) {
            var s = v[i][0] * dirs[k][0] + v[i][1] * dirs[k][1];
            if (s > sc[k]) { sc[k] = s; best[k] = v[i]; }
        }
        return best;
    }
    // rotate so the first is the top-left-most, keep the winding clockwise on screen
    var cx = (q[0][0] + q[1][0] + q[2][0] + q[3][0]) / 4, cy = (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4;
    var area = 0;
    for (var j = 0; j < 4; j++) { var a = q[j], b = q[(j + 1) % 4]; area += a[0] * b[1] - b[0] * a[1]; }
    if (area < 0) q = [q[0], q[3], q[2], q[1]];
    var start = 0, bs = 1e30;
    for (var m = 0; m < 4; m++) { var t = (q[m][0] - cx) + (q[m][1] - cy); if (t < bs) { bs = t; start = m; } }
    return [q[start], q[(start + 1) % 4], q[(start + 2) % 4], q[(start + 3) % 4]];
}
function pcWriteCorners(fx, ids, corners, size, t) {
    for (var i = 0; i < 4; i++) bxSet(fx, ids[i], [corners[i][0] / size[0], corners[i][1] / size[1]], t);
}
// mask -> selection or transformation points; an animated mask is baked one key per frame step
function pcFromMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var ids = bxGet(fx, "maskTarget") > 0.5 ? PC_DST : PC_SEL;
        var m = bxMask(layer, bxGet(fx, "maskIndex"));
        var size = bxLayerSize(layer);
        var times = bxTimes(layer, bxGet(fx, "bakeStep"), 600);
        if (!bxAnimated(m, times)) {
            pcWriteCorners(fx, ids, pcCorners(bxMaskPathAt(m, bxComp().time)), size, null);
            bxReport("Points set from the mask.");
        } else {
            for (var i = 0; i < 4; i++) bxClearKeys(bxProp(fx, ids[i]));
            for (var s = 0; s < times.length; s++) {
                pcWriteCorners(fx, ids, pcCorners(bxMaskPathAt(m, times[s])), size, times[s]);
                if (typeof ui !== "undefined" && ui.progress) ui.progress((s + 1) / times.length, "Baking " + (s + 1) + " / " + times.length);
            }
            bxReport("Points baked from the mask: " + times.length + " keyframes.");
        }
        try { if (bxGet(fx, "maskToNone") > 0.5) m.mode = "none"; } catch (err) { }
        return true;
    } catch (err) { return bxFail(err); }
}
// selection <-> transformation (animation included): the same as switching the direction, but editable
function pcSwap() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var tmp = [];
        for (var i = 0; i < 4; i++) {
            var a = bxProp(fx, PC_SEL[i]), b = bxProp(fx, PC_DST[i]);
            var keys = [];
            for (var k = 1; k <= (a.numKeys || 0); k++) keys.push([a.keyTime(k), a.keyValue(k)]);
            tmp.push({value: a.value, keys: keys});
            bxCopyProp(b, a);
        }
        for (var j = 0; j < 4; j++) {
            var d = bxProp(fx, PC_DST[j]);
            bxClearKeys(d);
            if (tmp[j].keys.length === 0) d.setValue(tmp[j].value);
            else for (var n = 0; n < tmp[j].keys.length; n++) d.setValueAtTime(tmp[j].keys[n][0], tmp[j].keys[n][1]);
        }
        bxReport("Selection and transformation points swapped.");
        return true;
    } catch (err) { return bxFail(err); }
}
// transformation points = selection points (no change), to start a new move
function pcReset() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        for (var i = 0; i < 4; i++) bxCopyProp(bxProp(fx, PC_SEL[i]), bxProp(fx, PC_DST[i]));
        bxReport("Transformation points reset to the selection.");
        return true;
    } catch (err) { return bxFail(err); }
}
// selection points on the layer corners
function pcSelectLayer() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var c = [[0, 0], [1, 0], [1, 1], [0, 1]];
        for (var i = 0; i < 4; i++) bxSet(fx, PC_SEL[i], c[i], null);
        bxReport("Selection points on the layer corners.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def perspective_changer():
    g = G()
    for name, sc, src in PC_LEVELS:
        if src == "aurea_source":
            body = PC_HEAD + "vec4 aurea_main(vec2 uv) { return q_down(aurea_source, uv); }"
            g.add(body, name, sc)
        else:
            g.add(PC_HEAD + f"vec4 aurea_main(vec2 uv) {{ return q_down({src}, uv); }}", name, sc, [src])
    corners = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    names = ["Top Left", "Top Right", "Bottom Right", "Bottom Left"]
    params = [B("pinOn", "Corner Pin", True)]
    params += [vis(PT(f"sel{i + 1}", f"Selection Point {i + 1} ({names[i]})", corners[i]), "pinOn", True) for i in range(4)]
    params += [vis(PT(f"dst{i + 1}", f"Transformation Point {i + 1} ({names[i]})", corners[i]), "pinOn", True) for i in range(4)]
    params += [
        vis(F("pinAmount", "Transformation Amount %", 100, -100, 300), "pinOn", True),
        vis(E("direction", "Direction", ["Selection to Transformation", "Transformation to Selection"], 0), "pinOn", True),
        vis(E("crop", "Crop", ["None", "Inside Selection", "Outside Selection"], 0), "pinOn", True),
        B("camOn", "Virtual Camera", False),
        vis(A("tilt", "Tilt (X)", 0, -89, 89), "camOn", True),
        vis(A("pan", "Pan (Y)", 0, -89, 89), "camOn", True),
        vis(A("roll", "Roll (Z)", 0, -360, 360), "camOn", True),
        vis(F("fov", "Field of View", 50, 1, 175), "camOn", True),
        vis(F("camDistance", "Camera Distance %", 100, 5, 1000), "camOn", True),
        vis(F("zoom", "Zoom %", 100, 1, 1000), "camOn", True),
        vis(F("shiftX", "Shift X", 0, -5000, 5000), "camOn", True),
        vis(F("shiftY", "Shift Y", 0, -5000, 5000), "camOn", True),
        vis(PT("pivot", "Pivot", (0.5, 0.5)), "camOn", True),
        vis(E("order", "Order", ["Corner Pin, then Camera", "Camera, then Corner Pin"], 0), "camOn", True),
        E("sampling", "Sampling", ["Bilinear", "Bicubic"], 1),
        E("aniso", "Anisotropic Filtering", ["Off", "4x", "8x", "16x"], 3),
        B("prefilter", "Prefilter Minified Areas", True),
        F("sharpness", "Filter Width", 1, 0.25, 4),
        E("edges", "Edges", ["Transparent", "Clamp", "Repeat", "Mirror"], 0),
        F("horizonFade", "Horizon Fade", 0, 0, 100),
        B("showPoints", "Show Points", True),
        B("showGrid", "Show Grid", False),
        vis(F("gridSize", "Grid Size", 80, 4, 2000), "showGrid", True),
        vis(C("gridColor", "Grid Color", "#33D9FF"), "showGrid", True),
        I("maskIndex", "Mask Number (script)", 1, 1, 32),
        E("maskTarget", "Mask Sets (script)", ["Selection Points", "Transformation Points"], 1),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        B("maskToNone", "Set Mask Mode to None", True),
    ]
    g.final(PC_FINAL, inputs=[n for n, _, _ in PC_LEVELS])

    def pin(tl, tr, br, bl, **kw):
        d = {"dst1": list(tl), "dst2": list(tr), "dst3": list(br), "dst4": list(bl), "showPoints": False}
        d.update(kw)
        return d
    presets = [
        {"name": "Floor", "set": pin((0.3, 0.35), (0.7, 0.35), (1.05, 0.95), (-0.05, 0.95))},
        {"name": "Wall Left", "set": pin((0.05, 0.1), (0.6, 0.3), (0.6, 0.7), (0.05, 0.9))},
        {"name": "Screen Replace", "set": pin((0.22, 0.18), (0.81, 0.25), (0.78, 0.84), (0.19, 0.76), showPoints=True)},
        {"name": "Unwarp (Inverse)", "set": pin((0.22, 0.18), (0.81, 0.25), (0.78, 0.84), (0.19, 0.76), direction=1)},
        {"name": "Camera Tilt", "set": {"pinOn": False, "camOn": True, "tilt": 55, "fov": 60, "showPoints": False,
                                         "horizonFade": 30}},
        {"name": "Camera Orbit", "set": {"pinOn": False, "camOn": True, "tilt": 25, "pan": -35, "roll": 6,
                                          "fov": 45, "zoom": 90, "showPoints": False}},
        {"name": "Infinite Floor", "set": {"pinOn": False, "camOn": True, "tilt": 72, "fov": 70, "zoom": 60,
                                            "edges": 2, "horizonFade": 60, "showPoints": False, "shiftY": 200}},
    ]
    script = _js_header("BX Perspective Changer", "perspective-changer") + PC_JS
    ui = {"actions": [
        {"id": "pcMask", "title": "Perspective Changer: Points From Mask", "placement": "layer.menu", "call": "pcFromMask"},
        {"id": "pcMaskBar", "title": "Perspective Changer: Points From Mask", "placement": "layer.toolbar",
         "icon": "grid", "call": "pcFromMask"},
        {"id": "pcSwap", "title": "Perspective Changer: Swap Selection / Transformation", "placement": "layer.menu",
         "call": "pcSwap"},
        {"id": "pcReset", "title": "Perspective Changer: Reset Transformation", "placement": "layer.menu",
         "call": "pcReset"},
        {"id": "pcSel", "title": "Perspective Changer: Select Whole Layer", "placement": "layer.menu",
         "call": "pcSelectLayer"},
    ]}
    return fx("perspective-changer", "BX Perspective Changer", "Perspective Changer", "Distort",
              "Two-way corner pin: four selection points on the layer go to four transformation points through one"
              " homography computed before sampling (no intermediate resampling), either direction, with an amount"
              " and crop to the selection; plus a virtual camera (tilt, pan, roll, field of view, distance, zoom,"
              " shift about a pivot). Anisotropic filtering from the exact Jacobian over a 4-level prefiltered"
              " pyramid, bicubic taps, analytic edge antialiasing, edge modes, horizon fade, grid. Scripts read"
              " the points from a mask (baked when animated), swap and reset them.",
              params, g.passes, presets=presets, margin=1000, script=script, ui=ui)


EFFECTS.append(perspective_changer())


# ======================================================================== Distortion Selector
DS_K = 4      # mask selectors
DS_N = 24     # polygon points per mask
DS_S = 2      # built-in shapes

DS_COMMON = PX + BXP + r"""
// reference layer (the undistorted copy) at a render uv of this layer: through the composition when it is a
// composition-size image of a layer with the same transform (exact), or by layer bounds
vec2 ds_refuv(vec2 q_u) {
    if (refAlign > 0.5) return aurea_layer_uv(q_u);
    return aurea_comp_px(q_u) / max(aurea.comp.xy, vec2(1.0));
}
vec4 ds_ref(vec2 q_u) { return refLayer_connected ? texture(refLayer, ds_refuv(q_u)) : texture(aurea_source, q_u); }
// value noise and fbm for the built-in turbulent displacement
float ds_h(vec3 q_p) { q_p = fract(q_p * 0.3183099 + 0.1); q_p *= 17.0; return fract(q_p.x * q_p.y * q_p.z * (q_p.x + q_p.y + q_p.z)); }
float ds_n(vec3 q_x) {
    vec3 q_i = floor(q_x), q_f = fract(q_x); q_f = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(mix(mix(ds_h(q_i), ds_h(q_i + vec3(1, 0, 0)), q_f.x), mix(ds_h(q_i + vec3(0, 1, 0)), ds_h(q_i + vec3(1, 1, 0)), q_f.x), q_f.y),
               mix(mix(ds_h(q_i + vec3(0, 0, 1)), ds_h(q_i + vec3(1, 0, 1)), q_f.x), mix(ds_h(q_i + vec3(0, 1, 1)), ds_h(q_i + vec3(1, 1, 1)), q_f.x), q_f.y), q_f.z);
}
vec2 ds_fbm2(vec2 q_p, float q_t) {
    vec2 q_s = vec2(0.0); float q_a = 0.5, q_w = 0.0;
    int q_oct = int(clamp(biComplexity, 1.0, 8.0));
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        q_s += q_a * (vec2(ds_n(vec3(q_p, q_t)), ds_n(vec3(q_p + 31.7, q_t + 17.3))) * 2.0 - 1.0);
        q_w += q_a; q_p = mat2(1.6, 1.2, -1.2, 1.6) * q_p; q_a *= 0.5;
    }
    return q_s / max(q_w, 1e-6);
}
// built-in distortion as a backward displacement: output(x) = source(x + D(x))
vec2 ds_builtin(vec2 q_p) {
    float q_k = px_k();
    vec2 q_c = px_pt(biCenter);
    vec2 q_d = q_p - q_c;
    float q_r = length(q_d), q_R = max(biRadius * q_k, 1.0);
    float q_t = clamp(q_r / q_R, 0.0, 1.0);
    float q_fall = (1.0 - q_t * q_t); q_fall *= q_fall;
    int q_m = int(dsSource + 0.5);
    if (q_m == 1) return ds_fbm2(q_p / max(biSize * q_k, 1.0), biEvolution * 0.159155 * 2.0) * biAmount * q_k;
    if (q_m == 2) {                                    // bulge / pinch
        float q_s = 1.0 - clamp(biAmount * 0.01, -1.0, 0.95) * q_fall;
        return q_d * q_s - q_d;
    }
    if (q_m == 3) {                                    // twirl
        vec2 q_rd = px_rot(q_d, -biAngle * q_fall);
        return q_rd - q_d;
    }
    if (q_m == 4) {                                    // ripple
        float q_w = max(biWavelength * q_k, 1.0);
        float q_a = biAmount * 0.1 * q_k * sin(q_r / q_w * 6.2831853 - biPhase) * (1.0 - smoothstep(0.6, 1.0, q_t));
        return q_r > 1e-4 ? q_d / q_r * q_a : vec2(0.0);
    }
    if (q_m == 5) {                                    // wave warp along a direction
        vec2 q_dir = vec2(cos(biAngle), sin(biAngle));
        float q_w = max(biWavelength * q_k, 1.0);
        return vec2(-q_dir.y, q_dir.x) * biAmount * 0.1 * q_k * sin(dot(q_p, q_dir) / q_w * 6.2831853 - biPhase);
    }
    return vec2(0.0);
}
"""

DS_SEL = "".join(glsl_poly_arrays(f"m{k}", DS_N) for k in range(DS_K)) + glsl_mvc(DS_N) + r"""
float ds_combine(float q_s, float q_c, float q_mode) {
    int q_m = int(q_mode + 0.5);
    if (q_m == 1) return q_s * (1.0 - q_c);              // subtract
    if (q_m == 2) return min(q_s, q_c);                    // intersect
    if (q_m == 3) return q_s + q_c - 2.0 * q_s * q_c;     // difference
    if (q_m == 4) return max(q_s, q_c);                    // lighten
    if (q_m == 5) return min(q_s, q_c) * step(0.0, q_c);  // darken
    return q_s + q_c - q_s * q_c;                          // add
}
// coverage of a signed distance (negative inside) with a centred feather and an expansion, in px
float ds_cov(float q_sd, float q_feather, float q_expand) {
    float q_f = max(q_feather + selSmooth, 0.0) * px_k() + 1.0 / max(aurea.layer.z, 1e-3);
    return 1.0 - smoothstep(-0.5 * q_f, 0.5 * q_f, q_sd - q_expand * px_k());
}
float ds_shape_sd(int q_k, vec2 q_p) {
    float q_type = q_k == 0 ? s1Type : s2Type;
    vec2 q_c = px_pt(q_k == 0 ? s1Center : s2Center);
    vec2 q_h = 0.5 * max(vec2(q_k == 0 ? s1W : s2W, q_k == 0 ? s1H : s2H) * px_k(), vec2(1.0));
    vec2 q_q = px_rot(q_p - q_c, -(q_k == 0 ? s1Rot : s2Rot));
    int q_t = int(q_type + 0.5);
    if (q_t == 1) {                                      // ellipse (first-order distance)
        float q_e = length(q_q / q_h);
        vec2 q_g = q_q / (q_h * q_h);
        return (q_e - 1.0) * q_e / max(length(q_g) * 1.0, 1e-6);
    }
    if (q_t == 4) {                                      // diamond
        vec2 q_a = abs(q_q) / q_h;
        return (q_a.x + q_a.y - 1.0) / length(1.0 / q_h);
    }
    float q_rr = q_t == 3 ? min(q_k == 0 ? s1Round : s2Round, 100.0) * 0.01 * min(q_h.x, q_h.y) : 0.0;
    vec2 q_d = abs(q_q) - q_h + q_rr;
    return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_rr;
}
float ds_mask_on(int q_k) { float q_v[4] = float[4](m1On, m2On, m3On, m4On); return q_v[q_k]; }
float ds_mask_mode(int q_k) { float q_v[4] = float[4](m1Mode, m2Mode, m3Mode, m4Mode); return q_v[q_k]; }
float ds_mask_feather(int q_k) { float q_v[4] = float[4](m1Feather, m2Feather, m3Feather, m4Feather); return q_v[q_k]; }
float ds_mask_expand(int q_k) { float q_v[4] = float[4](m1Expand, m2Expand, m3Expand, m4Expand); return q_v[q_k]; }
float ds_mask_inv(int q_k) { float q_v[4] = float[4](m1Inv, m2Inv, m3Inv, m4Inv); return q_v[q_k]; }
float ds_mask_op(int q_k) { float q_v[4] = float[4](m1Opacity, m2Opacity, m3Opacity, m4Opacity); return q_v[q_k] * 0.01; }
void ds_load() {
    vec2 q_k = dataUnits > 0.5 ? vec2(1.0) : aurea.layer.xy;
    bx_m0load(q_k); bx_m1load(q_k); bx_m2load(q_k); bx_m3load(q_k);
}
float ds_poly_sd(int q_k, vec2 q_p) {
    if (q_k == 0) return bx_m0Np >= 3 ? bx_poly_sd(q_p, bx_m0P, bx_m0Np) : 1e20;
    if (q_k == 1) return bx_m1Np >= 3 ? bx_poly_sd(q_p, bx_m1P, bx_m1Np) : 1e20;
    if (q_k == 2) return bx_m2Np >= 3 ? bx_poly_sd(q_p, bx_m2P, bx_m2Np) : 1e20;
    return bx_m3Np >= 3 ? bx_poly_sd(q_p, bx_m3P, bx_m3Np) : 1e20;
}
// the selection at a layer px: masks in order, then the shapes, then the matte
float ds_selection(vec2 q_p, float q_matte) {
    ds_load();
    float q_s = 0.0; bool q_first = true;
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (ds_mask_on(q_k) < 0.5) continue;
        float q_c = ds_cov(ds_poly_sd(q_k, q_p), ds_mask_feather(q_k), ds_mask_expand(q_k));
        if (ds_mask_inv(q_k) > 0.5) q_c = 1.0 - q_c;
        q_c *= ds_mask_op(q_k);
        float q_m = ds_mask_mode(q_k);
        if (q_first && q_m > 0.5 && q_m < 1.5) q_s = 1.0;   // a first subtract starts from everything
        q_s = ds_combine(q_s, q_c, q_m); q_first = false;
    }
    for (int q_k = 0; q_k < 2; ++q_k) {
        float q_type = q_k == 0 ? s1Type : s2Type;
        if (q_type < 0.5) continue;
        float q_c = ds_cov(ds_shape_sd(q_k, q_p), q_k == 0 ? s1Feather : s2Feather, 0.0);
        if ((q_k == 0 ? s1Inv : s2Inv) > 0.5) q_c = 1.0 - q_c;
        float q_m = q_k == 0 ? s1Mode : s2Mode;
        if (q_first && q_m > 0.5 && q_m < 1.5) q_s = 1.0;
        q_s = ds_combine(q_s, q_c, q_m); q_first = false;
    }
    if (matteSource > 0.5) {
        if (q_first) q_s = q_matte;
        else q_s = ds_combine(q_s, q_matte, matteMode);
        q_first = false;
    }
    if (q_first) q_s = 1.0;                                // no selector: everything (the plain distortion)
    q_s = clamp(q_s, 0.0, 1.0) * selAmount * 0.01;
    return selInvert > 0.5 ? 1.0 - q_s : q_s;
}
float ds_outline(vec2 q_p, vec2 q_c[24], int q_n, float q_w) {
    if (q_n < 2) return 0.0;
    float q_d = 1e20;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        q_d = min(q_d, bx_sd_seg(q_p, q_c[q_i], q_c[(q_i + 1) % q_n]));
    }
    return bx_line(q_d, q_w, 1.0 / max(aurea.layer.z, 1e-3));
}
"""

DS_MATTE = DS_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (matteSource < 0.5) return vec4(0.0);
    int q_m = int(matteSource + 0.5);
    float q_v;
    if (q_m <= 2) {
        vec4 q_c = matteLayer_connected ? texture(matteLayer, ds_refuv(uv)) : texture(aurea_source, uv);
        q_v = q_m == 1 ? px_l(q_c.rgb) : q_c.a;
    } else if (q_m == 3) q_v = px_l(ds_ref(uv).rgb);
    else q_v = px_l(texture(aurea_source, uv).rgb);
    float q_lo = matteLow * 0.01, q_hi = max(matteHigh * 0.01, q_lo + 1e-3);
    q_v = smoothstep(q_lo, q_hi, q_v);
    if (matteInvert > 0.5) q_v = 1.0 - q_v;
    return vec4(q_v);
}
"""


def ds_final(flow_t, matte_t):
    return DS_COMMON + DS_SEL + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_p = px_px(uv);
    float q_matte = texture({matte_t}, uv).r;
    float q_s = ds_selection(q_p, q_matte);
    vec4 q_in = texture(aurea_source, uv);
    vec4 q_out;
    vec2 q_D = vec2(0.0);
    int q_src = int(dsSource + 0.5);
    if (q_src == 0) {{
        // distortion of the effects above, measured: input(x) ~ reference(x + v(x))
        q_D = refLayer_connected ? texture({flow_t}, uv).rg : vec2(0.0);
        if (method > 0.5) q_out = mix(ds_ref(uv), q_in, q_s);
        else {{
            vec4 q_r = ds_ref(px_uv(q_p + q_D * q_s));
            q_out = refLayer_connected ? mix(q_r, q_in, smoothstep(0.85, 1.0, q_s)) : q_in;
        }}
    }} else {{
        // built-in distortion, scaled by the selection (exact, no measurement)
        q_D = ds_builtin(q_p);
        if (method > 0.5) q_out = mix(q_in, bx_sample_cubic(q_p + q_D), q_s);
        else q_out = bx_sample_cubic(q_p + q_D * q_s);
    }}
    int q_v = int(dsView + 0.5);
    if (q_v == 1) q_out = vec4(vec3(q_s), 1.0);
    else if (q_v == 2) {{
        float q_mag = length(q_D) / max(maxDisplace * px_k(), 1.0);
        vec3 q_col = px_hue(atan(q_D.y, q_D.x) * 0.159155 + 0.5) * clamp(q_mag * 2.0, 0.0, 1.0);
        q_out = vec4(mix(q_col, vec3(1.0), 0.0), 1.0);
    }} else if (q_v == 3) q_out = q_src == 0 ? ds_ref(uv) : q_in;
    if (showMasks > 0.5) {{
        float q_w = 1.5 * px_k() + 1.0 / max(aurea.layer.z, 1e-3);
        vec3 q_col = vec3(1.0, 0.8, 0.2);
        if (m1On > 0.5) q_out = bx_over(q_out, q_col, ds_outline(q_p, bx_m0P, bx_m0Np, q_w));
        if (m2On > 0.5) q_out = bx_over(q_out, q_col, ds_outline(q_p, bx_m1P, bx_m1Np, q_w));
        if (m3On > 0.5) q_out = bx_over(q_out, q_col, ds_outline(q_p, bx_m2P, bx_m2Np, q_w));
        if (m4On > 0.5) q_out = bx_over(q_out, q_col, ds_outline(q_p, bx_m3P, bx_m3Np, q_w));
        for (int q_k = 0; q_k < 2; ++q_k) {{
            if ((q_k == 0 ? s1Type : s2Type) < 0.5) continue;
            float q_d = abs(ds_shape_sd(q_k, q_p));
            q_out = bx_over(q_out, vec3(0.3, 0.9, 1.0), bx_line(q_d, q_w, 1.0 / max(aurea.layer.z, 1e-3)));
        }}
    }}
    return q_out;
}}
"""


DS_JS = r"""
var DS_MODES = ["add", "subtract", "intersect", "difference", "lighten", "darken"];
function dsModeIndex(m) {
    var s = String(m || "add").toLowerCase();
    for (var i = 0; i < DS_MODES.length; i++) if (s.indexOf(DS_MODES[i]) === 0) return i;
    return 0;
}
function dsNum(v) { return Array.isArray(v) ? (Number(v[0]) + Number(v[1])) * 0.5 : Number(v) || 0; }
// every enabled mask selector: its mask is resampled to a 24-point polygon (baked when animated), its mode,
// feather, expansion, opacity and inversion copied, and the mask set to None so it only selects
function dsLoadMasks() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var step = bxGet(fx, "bakeStep");
        var done = 0, keys = 0;
        bxSet(fx, "dataUnits", 1, null);
        for (var k = 1; k <= 4; k++) {
            if (bxGet(fx, "m" + k + "On") < 0.5) continue;
            var m = bxMask(layer, bxGet(fx, "m" + k + "Mask"));
            var pre = "m" + (k - 1);
            var times = bxTimes(layer, step, 600);
            var ids = [pre + "N"];
            for (var i = 0; i < 24; i++) { ids.push(pre + i + "x"); ids.push(pre + i + "y"); }
            if (!bxAnimated(m, times)) {
                bxWritePoly(fx, pre, 24, bxResample(bxMaskPathAt(m, bxComp().time), 24), null);
            } else {
                for (var j = 0; j < ids.length; j++) bxClearKeys(bxProp(fx, ids[j]));
                for (var s = 0; s < times.length; s++) {
                    bxWritePoly(fx, pre, 24, bxResample(bxMaskPathAt(m, times[s]), 24), times[s]);
                    if (typeof ui !== "undefined" && ui.progress) ui.progress((s + 1) / times.length, "Mask " + k + ": " + (s + 1) + " / " + times.length);
                }
                keys += times.length;
            }
            try { bxSet(fx, "m" + k + "Feather", dsNum(m.feather && m.feather.value !== undefined ? m.feather.value : m.feather), null); } catch (err) { }
            try { bxSet(fx, "m" + k + "Expand", dsNum(m.expansion && m.expansion.value !== undefined ? m.expansion.value : m.expansion), null); } catch (err) { }
            try { bxSet(fx, "m" + k + "Opacity", dsNum(m.opacity && m.opacity.value !== undefined ? m.opacity.value : (m.opacity === undefined ? 100 : m.opacity)), null); } catch (err) { }
            try { bxSet(fx, "m" + k + "Inv", m.inverted ? 1 : 0, null); } catch (err) { }
            try { if (m.mode !== "none") bxSet(fx, "m" + k + "Mode", dsModeIndex(m.mode), null); } catch (err) { }
            try { m.mode = "none"; } catch (err) { }
            done++;
        }
        if (done === 0) throw new Error("Turn on at least one Mask selector first.");
        bxReport(done + " mask selector(s) loaded" + (keys > 0 ? ", " + keys + " keyframes baked." : "."));
        return true;
    } catch (err) { return bxFail(err); }
}
// a copy of the layer without effects under it, to serve as the undistorted reference
function dsMakeReference() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        if (!layer.duplicate) throw new Error("This version cannot duplicate layers: duplicate the layer, remove its distortion effects and pick it as Reference Layer.");
        var ref = layer.duplicate();
        ref.name = layer.name + " (undistorted reference)";
        var all = bxEffects(ref);
        for (var i = all.length - 1; i >= 0; i--) { try { all[i].remove(); } catch (err) { } }
        try { ref.enabled = false; } catch (err) { }
        bxReport("Reference layer created (hidden): pick it as Reference Layer.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def distortion_selector():
    from rx_motion import flow_graph, flow_params
    g = G()
    flow_t = flow_graph(g, "dsf", "ds_ref(q_u)", "texture(aurea_source, q_u)")
    # flow passes need the reference helpers: prepend the common block to each of them
    for p in g.passes:
        p["body"] = DS_COMMON + p["body"]
    g.add(DS_MATTE, "dsm", 0.5)
    matte_t = gauss_hv(g, "dsmb", "dsm", "matteBlur * px_k()", 0.5)
    for p in g.passes[-2:]:
        p["body"] = DS_COMMON + p["body"]
    g.final(ds_final(flow_t, matte_t), inputs=[flow_t, matte_t])
    modes = ["Add", "Subtract", "Intersect", "Difference", "Lighten", "Darken"]
    params = [
        E("dsSource", "Distortion", ["Effects Above (Reference Layer)", "Built-in: Turbulent", "Built-in: Bulge / Pinch",
                                   "Built-in: Twirl", "Built-in: Ripple", "Built-in: Wave Warp"], 0),
        LI("refLayer", "Reference Layer (undistorted copy)"),
        E("refAlign", "Reference Alignment", ["Composition (same transform)", "Layer Bounds"], 0),
        E("method", "Method", ["Displacement (no ghosting)", "Crossfade"], 0),
        F("selAmount", "Distortion Amount %", 100, 0, 100),
        B("selInvert", "Invert Selection", False),
        F("selSmooth", "Boundary Smoothness", 0, 0, 1000),
    ]
    bi = [F("biAmount", "Built-in Amount", 40, -500, 500), F("biSize", "Built-in Size", 120, 2, 4000),
          I("biComplexity", "Built-in Complexity", 3, 1, 8), A("biEvolution", "Built-in Evolution", 0),
          PT("biCenter", "Built-in Center", (0.5, 0.5)), F("biRadius", "Built-in Radius", 500, 1, 10000),
          A("biAngle", "Built-in Angle", 90), F("biWavelength", "Built-in Wavelength", 80, 2, 4000),
          A("biPhase", "Built-in Phase", 0)]
    params += bi
    for k in range(1, DS_K + 1):
        on = f"m{k}On"
        params += [B(on, f"Mask Selector {k}", k == 1),
                   vis(I(f"m{k}Mask", f"Mask {k}: Mask Number", k, 1, 32), on, True),
                   vis(E(f"m{k}Mode", f"Mask {k}: Mode", modes, 0), on, True),
                   vis(F(f"m{k}Feather", f"Mask {k}: Feather", 40, 0, 2000), on, True),
                   vis(F(f"m{k}Expand", f"Mask {k}: Expansion", 0, -2000, 2000), on, True),
                   vis(F(f"m{k}Opacity", f"Mask {k}: Opacity %", 100, 0, 100), on, True),
                   vis(B(f"m{k}Inv", f"Mask {k}: Inverted", False), on, True)]
    for k in (1, 2):
        params += [E(f"s{k}Type", f"Shape {k}", ["Off", "Ellipse", "Rectangle", "Rounded Rectangle", "Diamond"], 0),
                   PT(f"s{k}Center", f"Shape {k}: Center", (0.5, 0.5)),
                   F(f"s{k}W", f"Shape {k}: Width", 700, 1, 20000), F(f"s{k}H", f"Shape {k}: Height", 500, 1, 20000),
                   A(f"s{k}Rot", f"Shape {k}: Rotation", 0), F(f"s{k}Round", f"Shape {k}: Roundness %", 30, 0, 100),
                   F(f"s{k}Feather", f"Shape {k}: Feather", 80, 0, 2000),
                   E(f"s{k}Mode", f"Shape {k}: Mode", modes, 0), B(f"s{k}Inv", f"Shape {k}: Inverted", False)]
    params += [
        E("matteSource", "Matte", ["Off", "Matte Layer Luma", "Matte Layer Alpha", "Reference Luma", "Input Luma"], 0),
        LI("matteLayer", "Matte Layer"),
        E("matteMode", "Matte Mode", modes, 2),
        F("matteLow", "Matte Black Point %", 0, 0, 100), F("matteHigh", "Matte White Point %", 100, 0, 100),
        F("matteBlur", "Matte Smoothness", 4, 0, 400), B("matteInvert", "Invert Matte", False),
    ]
    params += flow_params(64)
    params += [
        E("dsView", "View", ["Result", "Selection", "Displacement", "Reference / Source"], 0),
        B("showMasks", "Show Selectors", True),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        show_data_param(),
        vis(E("dataUnits", "Data Units", ["Relative to Layer", "Layer Pixels"], 0), "showData", True),
    ]
    for k in range(DS_K):
        params += poly_params(f"m{k}", DS_N, f"Mask {k + 1} Shape")
    demo = {f"m0{i}{c}": v for i, (x, y) in enumerate(
        [(0.5 + 0.22 * __import__("math").cos(6.2831853 * i / DS_N), 0.5 + 0.3 * __import__("math").sin(6.2831853 * i / DS_N))
         for i in range(DS_N)]) for c, v in (("x", round(x, 4)), ("y", round(y, 4)))}
    demo.update({"m0N": DS_N, "dataUnits": 0, "showMasks": True})
    presets = [
        {"name": "Turbulence In Mask", "set": dict(demo, dsSource=1, biAmount=60, biSize=90, m1Feather=120)},
        {"name": "Bulge In Ellipse", "set": {"dsSource": 2, "biAmount": 70, "biRadius": 600, "m1On": False, "s1Type": 1,
                                              "s1W": 900, "s1H": 600, "s1Feather": 300, "showMasks": True}},
        {"name": "Twirl Outside Shape", "set": {"dsSource": 3, "biAngle": 110, "biRadius": 1100, "m1On": False,
                                                 "s1Type": 3, "s1W": 800, "s1H": 450, "s1Feather": 200, "s1Inv": True}},
        {"name": "Ripple By Luma", "set": {"dsSource": 4, "biAmount": 320, "biRadius": 2000, "m1On": False,
                                            "matteSource": 4, "matteLow": 35, "matteHigh": 70, "matteBlur": 12,
                                            "showMasks": False}},
        {"name": "Wave Warp Two Shapes", "set": {"dsSource": 5, "biAmount": 150, "biWavelength": 60, "biAngle": 0, "m1On": False,
                                                  "s1Type": 1, "s1Center": [0.3, 0.5], "s1W": 500, "s1H": 500,
                                                  "s2Type": 4, "s2Center": [0.72, 0.5], "s2W": 600, "s2H": 600,
                                                  "s1Feather": 100, "s2Feather": 100}},
        {"name": "Selection View", "set": dict(demo, dsSource=1, dsView=1, s1Type=2, s1Mode=1, s1W=400, s1H=300, s1Feather=60)},
    ]
    script = _js_header("BX Distortion Selector", "distortion-selector") + DS_JS
    ui = {"actions": [
        {"id": "dsLoad", "title": "Distortion Selector: Load Masks", "placement": "layer.menu", "call": "dsLoadMasks"},
        {"id": "dsLoadBar", "title": "Distortion Selector: Load Masks", "placement": "layer.toolbar", "icon": "wand",
         "call": "dsLoadMasks"},
        {"id": "dsRef", "title": "Distortion Selector: Make Reference Layer", "placement": "layer.menu",
         "call": "dsMakeReference"},
    ]}
    return fx("distortion-selector", "BX Distortion Selector", "Distortion Selector", "Distort",
              "Limits distortion to selected areas. The distortion of the effects above it is measured against an"
              " undistorted reference copy of the layer (coarse-to-fine optical flow) and scaled by the selection, so"
              " the warp fades out smoothly with no double image (or crossfades), or a built-in distortion (turbulent,"
              " bulge / pinch, twirl, ripple, wave warp) is applied exactly. Selection from up to four masks (baked"
              " polygons with mode, feather, expansion, opacity, inversion), two parametric shapes and a luma / alpha"
              " matte with black / white points and smoothness, boundary smoothness, amount and invert.",
              params, g.passes, presets=presets, margin=300, script=script, ui=ui, kind="shader3d",
              texture_params=True)


EFFECTS.append(distortion_selector())
