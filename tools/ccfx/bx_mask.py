"""BX mask tools (independent counterparts of BAO Mask Avenger, Mask Brush (and Fill), Mask 3D Warper).

Mask Avenger     a mask drawn by the effect itself with every vertex a point parameter (canvas handle, keyframes,
                 expressions) and tangents automatic (Catmull-Rom with tension), manual or corner; optional per
                 vertex Z with a 3D rotation and perspective about a pivot. It masks the layer (add / subtract /
                 intersect / difference, feather by a true distance with falloff curves, expansion, opacity,
                 invert) or draws the shape (fill, stroke with trim start / end / offset). Scripts import a mask,
                 write the path back to a mask, create a null per vertex and bake the vertices from the nulls.
Mask Brush       brush stamps distributed along a path (a mask baked into the effect): spacing, size with taper and
                 jitter, rotation (aligned or not) with jitter, scatter, opacity jitter, colour (fixed, gradient
                 along the path, hue / brightness jitter or picked from the layer), procedural tips (soft, hard,
                 square, star, splatter, bristle) or a layer as the tip, reveal start / end / offset with loop. Each
                 pixel only visits the stamps of the path segments near it, in path order.
Mask Brush Fill  the same stamps scattered inside a closed path on a jittered grid (density, jitter, seed), size and
                 opacity falling off toward the edge, reveal by random order, from the centre or along a direction.
Mask 3D Warper   the path extruded into a 3D solid (depth, bevel, inflate), shaped by distorters (bend, twist,
                 taper, wave, noise) and ray marched with the layer on its faces (front texture, side colour or
                 stretched edge), key light, ambient, specular, rim, soft shadows and ambient occlusion, seen by an
                 orbit camera.
"""
import math
from lib import F, I, A, B, E, C, PT, LI, vis
from bx_common import (PX, BXP, BX_JS, fx, G, mask_params, show_data_param, glsl_path_arrays, glsl_path_api)

EFFECTS = []
MV = 16


def _js_header(name, slug):
    return BX_JS + f'\nvar BX_NAME = "{name}";\nvar BX_KEY = "community.bxfx.{slug}";\n'


def _flatten_glsl(p, n, sub=8):
    """Polyline of the bezier path arrays bx_{p}V/I/O (sub points per segment) with winding-number inside test and
    distance; defines bx_{p}flat() and float bx_{p}sd(vec2) (negative inside a closed path)."""
    m = n * sub + 1
    return f"""
vec2 bx_{p}F[{m}];
int bx_{p}Fn;
void bx_{p}flat() {{
    int q_ns = bx_{p}segs();
    bx_{p}Fn = 0;
    for (int q_s = 0; q_s < {n}; ++q_s) {{
        if (q_s >= q_ns) break;
        vec2 q_a, q_b, q_c, q_d; bx_{p}seg(q_s, q_a, q_b, q_c, q_d);
        for (int q_k = 0; q_k < {sub}; ++q_k) bx_{p}F[q_s * {sub} + q_k] = bx_bez(q_a, q_b, q_c, q_d, float(q_k) / {float(sub)});
        bx_{p}Fn = (q_s + 1) * {sub};
        if (q_s == q_ns - 1) {{ bx_{p}F[bx_{p}Fn] = q_d; }}
    }}
    if (!bx_{p}C && q_ns > 0) bx_{p}Fn += 1;
}}
// distance to the polyline; negative inside when the path is closed (non-zero winding)
float bx_{p}sd(vec2 q_q) {{
    float q_d = 1e20; int q_wn = 0;
    int q_n = bx_{p}Fn;
    for (int q_i = 0; q_i < {m}; ++q_i) {{
        if (q_i >= q_n) break;
        int q_j = q_i + 1;
        if (q_j >= q_n) {{ if (!bx_{p}C) break; q_j = 0; }}
        vec2 q_a = bx_{p}F[q_i], q_b = bx_{p}F[q_j];
        q_d = min(q_d, bx_sd_seg(q_q, q_a, q_b));
        float q_c = (q_b.x - q_a.x) * (q_q.y - q_a.y) - (q_q.x - q_a.x) * (q_b.y - q_a.y);
        if (q_a.y <= q_q.y) {{ if (q_b.y > q_q.y && q_c > 0.0) q_wn++; }}
        else if (q_b.y <= q_q.y && q_c < 0.0) q_wn--;
    }}
    return (bx_{p}C && q_wn != 0) ? -q_d : q_d;
}}
"""


# ======================================================================== Mask Avenger
def _ma_arrays():
    vs = ", ".join(f"v{i + 1}" for i in range(MV))
    zs = ", ".join(f"z{i + 1}" for i in range(MV))
    ins = ", ".join(f"vec2(i{i + 1}x, i{i + 1}y)" for i in range(MV))
    outs = ", ".join(f"vec2(o{i + 1}x, o{i + 1}y)" for i in range(MV))
    return f"""
vec2 bx_pV[{MV}], bx_pI[{MV}], bx_pO[{MV}];
float bx_pS[{MV}];
int bx_pN; bool bx_pC;
// vertices from point parameters, tangents automatic / manual / corner, optional 3D projection
void bx_pload() {{
    vec2 q_v[{MV}] = vec2[{MV}]({vs});
    float q_z[{MV}] = float[{MV}]({zs});
    vec2 q_i[{MV}] = vec2[{MV}]({ins});
    vec2 q_o[{MV}] = vec2[{MV}]({outs});
    bx_pN = int(clamp(vertexCount, 2.0, {float(MV)}) + 0.5);
    bx_pC = closedPath > 0.5 && bx_pN > 2;
    vec3 q_P[{MV}];
    vec2 q_pv = px_pt(pivot);
    float q_cx = cos(rotX), q_sx = sin(rotX), q_cy = cos(rotY), q_sy = sin(rotY), q_cz = cos(rotZ), q_sz = sin(rotZ);
    float q_f = max(focal * px_k(), 1.0);
    for (int q_j = 0; q_j < {MV}; ++q_j) {{
        vec3 q_p = vec3(px_pt(q_v[q_j]), mode3d > 0.5 ? q_z[q_j] * px_k() : 0.0);
        q_P[q_j] = q_p;
        bx_pS[q_j] = 1.0;
    }}
    for (int q_j = 0; q_j < {MV}; ++q_j) {{
        int q_a = q_j == 0 ? (bx_pC ? bx_pN - 1 : 0) : q_j - 1;
        int q_b = q_j + 1 >= bx_pN ? (bx_pC ? 0 : bx_pN - 1) : q_j + 1;
        vec2 q_t = (q_P[q_b].xy - q_P[q_a].xy) * tension * 0.01 / 6.0;
        int q_m = int(tangentMode + 0.5);
        vec2 q_in = q_m == 0 ? -q_t : (q_m == 1 ? q_i[q_j] * px_k() : vec2(0.0));
        vec2 q_out = q_m == 0 ? q_t : (q_m == 1 ? q_o[q_j] * px_k() : vec2(0.0));
        bx_pV[q_j] = q_P[q_j].xy; bx_pI[q_j] = q_in; bx_pO[q_j] = q_out;
    }}
    if (mode3d > 0.5) {{
        // rotate the vertices and their handle ends about the pivot, then project with a pinhole
        for (int q_j = 0; q_j < {MV}; ++q_j) {{
            vec3 q_pts[3];
            q_pts[0] = vec3(bx_pV[q_j], q_P[q_j].z);
            q_pts[1] = vec3(bx_pV[q_j] + bx_pI[q_j], q_P[q_j].z);
            q_pts[2] = vec3(bx_pV[q_j] + bx_pO[q_j], q_P[q_j].z);
            vec2 q_res[3];
            for (int q_k = 0; q_k < 3; ++q_k) {{
                vec3 q_p = q_pts[q_k] - vec3(q_pv, 0.0);
                q_p = vec3(q_p.x, q_cx * q_p.y - q_sx * q_p.z, q_sx * q_p.y + q_cx * q_p.z);
                q_p = vec3(q_cy * q_p.x + q_sy * q_p.z, q_p.y, -q_sy * q_p.x + q_cy * q_p.z);
                q_p = vec3(q_cz * q_p.x - q_sz * q_p.y, q_sz * q_p.x + q_cz * q_p.y, q_p.z);
                q_res[q_k] = q_pv + q_p.xy * q_f / max(q_f + q_p.z, 1.0);
            }}
            bx_pV[q_j] = q_res[0]; bx_pI[q_j] = q_res[1] - q_res[0]; bx_pO[q_j] = q_res[2] - q_res[0];
        }}
    }}
}}
"""


MA_FINAL = PX + BXP + _ma_arrays() + glsl_path_api("p", MV) + _flatten_glsl("p", MV) + r"""
float ma_feather(float q_sd) {
    // q_sd: signed distance (negative inside) after expansion; returns coverage
    float q_aa = 0.7 / max(aurea.layer.z, 1e-3);
    float q_f = max(feather * px_k(), 0.0);
    if (q_f < q_aa) return clamp(0.5 - q_sd / (2.0 * q_aa), 0.0, 1.0);
    float q_u = clamp(0.5 - q_sd / q_f, 0.0, 1.0);          // centred feather, like a mask feather
    int q_c = int(featherCurve + 0.5);
    if (q_c == 1) return q_u;
    if (q_c == 2) { float q_g = q_sd / (q_f * 0.42); return q_sd < 0.0 ? 1.0 - 0.5 * exp(-0.5 * q_g * q_g) : 0.5 * exp(-0.5 * q_g * q_g); }
    if (q_c == 3) return q_u * q_u;
    return q_u * q_u * (3.0 - 2.0 * q_u);
}
vec4 aurea_main(vec2 uv) {
    bx_pload();
    bx_pflat();
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    float q_sd = bx_psd(q_p) - expansion * px_k();
    float q_m = bx_pC ? ma_feather(q_sd) : 0.0;
    q_m *= opacity * 0.01;
    if (invertMask > 0.5) q_m = 1.0 - q_m;
    vec4 q_out;
    int q_r = int(renderAs + 0.5);
    if (q_r == 0) {
        // mask the layer
        int q_md = int(maskMode + 0.5);
        // one mask on the layer's own alpha: add / intersect keep the inside, subtract the outside,
        // difference keeps where exactly one of layer alpha and mask is present
        float q_a = q_md == 1 ? 1.0 - q_m : q_m;
        q_out = q_src * q_a;
        if (q_md == 3) { float q_d = abs(q_src.a - q_m); q_out = vec4(q_src.rgb / max(q_src.a, 1e-5), 1.0) * q_d * step(1e-5, q_src.a); }
        if (q_md == 4) q_out = vec4(vec3(q_m), 1.0);                                 // matte view
    } else {
        q_out = renderOver > 0.5 ? q_src : vec4(0.0);
        if (q_r == 1 || q_r == 3) {
            float q_fa = bx_pC ? q_m : 0.0;
            q_out = q_out * (1.0 - q_fa * fillColor.a) + vec4(fillColor.rgb, 1.0) * q_fa * fillColor.a;
        }
        if (q_r >= 2) {
            // stroke with trim along the arc length
            vec4 q_pr = bx_pproject(q_p, false);
            float q_L = max(bx_plen, 1e-3);
            float q_u = q_pr.x / q_L;
            float q_s0 = trimStart * 0.01, q_s1 = trimEnd * 0.01, q_off = trimOffset / 360.0;
            float q_uu = bx_pC ? fract(q_u - q_off) : q_u - q_off;
            float q_in = (q_uu >= min(q_s0, q_s1) && q_uu <= max(q_s0, q_s1)) ? 1.0 : 0.0;
            float q_w = strokeWidth * px_k();
            float q_aa = 0.7 / max(aurea.layer.z, 1e-3);
            float q_sa = clamp((q_w * 0.5 - abs(q_pr.y)) / q_aa + 0.5, 0.0, 1.0) * q_in * strokeColor.a;
            q_out = q_out * (1.0 - q_sa) + vec4(strokeColor.rgb, 1.0) * q_sa;
        }
    }
    if (showPath > 0.5) {
        float q_w = 1.2 * px_k() + 1.0 / max(aurea.layer.z, 1e-3), q_aa = 1.0 / max(aurea.layer.z, 1e-3);
        q_out = bx_over(q_out, pathColor.rgb, bx_line(abs(bx_psd(q_p)), q_w, q_aa));
        for (int q_j = 0; q_j < 16; ++q_j) {
            if (q_j >= bx_pN) break;
            q_out = bx_over(q_out, vec3(1.0), bx_ring(q_y_dummy(q_p), bx_pV[q_j], 5.0 * px_k() + 2.0 * q_aa, q_w, q_aa));
            if (tangentMode > 0.5 && tangentMode < 1.5) {
                q_out = bx_over(q_out, pathColor.rgb, bx_line(bx_sd_seg(q_p, bx_pV[q_j] + bx_pI[q_j], bx_pV[q_j] + bx_pO[q_j]), q_w * 0.6, q_aa) * 0.7);
                q_out = bx_over(q_out, pathColor.rgb, bx_dot(q_p, bx_pV[q_j] + bx_pI[q_j], 3.0 * px_k() + q_aa, q_aa));
                q_out = bx_over(q_out, pathColor.rgb, bx_dot(q_p, bx_pV[q_j] + bx_pO[q_j], 3.0 * px_k() + q_aa, q_aa));
            }
        }
    }
    return q_out;
}
""".replace("q_y_dummy(q_p)", "q_p")

MA_JS = r"""
// a mask of the layer into the vertices (tangents copied, mode Manual), baked one key per frame when animated
function maWrite(fx, path, size, t) {
    var n = Math.min(path.vertices.length, 16);
    var q = path.vertices.length > 16 ? bxFit(path, 16) : path;
    bxSet(fx, "vertexCount", q.vertices.length, t);
    bxSet(fx, "closedPath", q.closed ? 1 : 0, t);
    var k = 1920 / size[0];
    for (var i = 0; i < q.vertices.length; i++) {
        var v = q.vertices[i], a = q.inTangents[i], b = q.outTangents[i];
        bxSet(fx, "v" + (i + 1), [v[0] / size[0], v[1] / size[1]], t);
        bxSet(fx, "i" + (i + 1) + "x", a[0] * k, t); bxSet(fx, "i" + (i + 1) + "y", a[1] * k, t);
        bxSet(fx, "o" + (i + 1) + "x", b[0] * k, t); bxSet(fx, "o" + (i + 1) + "y", b[1] * k, t);
    }
    return q.vertices.length;
}
function maImportMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var m = bxMask(layer, bxGet(fx, "maskIndex"));
        var size = bxLayerSize(layer);
        var times = bxTimes(layer, bxGet(fx, "bakeStep"), 600);
        var n;
        bxSet(fx, "tangentMode", 1, null);
        if (!bxAnimated(m, times)) n = maWrite(fx, bxMaskPathAt(m, bxComp().time), size, null);
        else {
            for (var s = 0; s < times.length; s++) {
                n = maWrite(fx, bxMaskPathAt(m, times[s]), size, times[s]);
                if (typeof ui !== "undefined" && ui.progress) ui.progress((s + 1) / times.length, "Baking " + (s + 1) + " / " + times.length);
            }
        }
        try { m.mode = "none"; } catch (err) { }
        bxReport("Mask imported: " + n + " vertices" + (times.length > 1 && bxAnimated(m, times) ? ", animated." : "."));
        return true;
    } catch (err) { return bxFail(err); }
}
// the effect's path (2D, at the playhead) as a new mask
function maToMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var size = bxLayerSize(layer), k = size[0] / 1920;
        var n = Math.round(bxGet(fx, "vertexCount"));
        var closed = bxGet(fx, "closedPath") > 0.5, mode = Math.round(bxGet(fx, "tangentMode"));
        var tens = bxGet(fx, "tension") / 100;
        var V = [];
        for (var i = 1; i <= n; i++) { var v = bxGet(fx, "v" + i); V.push([v[0] * size[0], v[1] * size[1]]); }
        var p = {vertices: V, inTangents: [], outTangents: [], closed: closed};
        for (var j = 0; j < n; j++) {
            if (mode === 1) {
                p.inTangents.push([bxGet(fx, "i" + (j + 1) + "x") * k, bxGet(fx, "i" + (j + 1) + "y") * k]);
                p.outTangents.push([bxGet(fx, "o" + (j + 1) + "x") * k, bxGet(fx, "o" + (j + 1) + "y") * k]);
            } else if (mode === 0) {
                var a = V[j === 0 ? (closed ? n - 1 : 0) : j - 1], b = V[j + 1 >= n ? (closed ? 0 : n - 1) : j + 1];
                var tx = (b[0] - a[0]) * tens / 6, ty = (b[1] - a[1]) * tens / 6;
                p.inTangents.push([-tx, -ty]); p.outTangents.push([tx, ty]);
            } else { p.inTangents.push([0, 0]); p.outTangents.push([0, 0]); }
        }
        layer.addMask(p);
        bxReport("Mask created from the effect path.");
        return true;
    } catch (err) { return bxFail(err); }
}
// one null per vertex at its place in the composition
function maCreateNulls() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var c = bxComp(), size = bxLayerSize(layer), xf = bxXform(layer, c.time);
        var n = Math.round(bxGet(fx, "vertexCount"));
        for (var i = 1; i <= n; i++) {
            var v = bxGet(fx, "v" + i);
            var q = bxLayerToComp(xf, [v[0] * size[0], v[1] * size[1]]);
            var nl = c.layers.addNull();
            nl.name = layer.name + " V" + i;
            nl.position.setValue([q[0], q[1]]);
        }
        bxReport(n + " vertex nulls created. Animate them, then run 'Mask Avenger: Bake From Nulls'.");
        return true;
    } catch (err) { return bxFail(err); }
}
// vertices follow the nulls named '<layer> V<n>' (one key per frame step)
function maBakeNulls() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, false);
        var c = bxComp(), size = bxLayerSize(layer);
        var times = bxTimes(layer, bxGet(fx, "bakeStep"), 1200);
        var done = 0;
        for (var k = 1; k <= 16; k++) {
            var nm = layer.name + " V" + k, nl = null;
            for (var i = 1; i <= c.layers.length; i++) {
                var L = null;
                try { L = c.layers[i] || c.layer(i); } catch (err) { L = null; }
                if (L && L.name === nm) { nl = L; break; }
            }
            if (!nl) continue;
            var p = bxProp(fx, "v" + k);
            bxClearKeys(p);
            var ts = [], vs = [];
            for (var s = 0; s < times.length; s++) {
                var q = bxCompToLayer(bxXform(layer, times[s]), bxPropAt(nl, "position", times[s], [0, 0]));
                ts.push(times[s]); vs.push([q[0] / size[0], q[1] / size[1]]);
            }
            if (p.setValuesAtTimes) p.setValuesAtTimes(ts, vs); else for (var j = 0; j < ts.length; j++) p.setValueAtTime(ts[j], vs[j]);
            done++;
        }
        if (done === 0) throw new Error("No null named '" + layer.name + " V<n>' found.");
        bxReport(done + " vertices baked from nulls.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def mask_avenger():
    g = G()
    g.final(MA_FINAL)
    params = [
        I("vertexCount", "Vertices", 16, 2, MV),
        B("closedPath", "Closed", True),
        E("tangentMode", "Tangents", ["Auto Smooth", "Manual", "Corner"], 0),
        vis(F("tension", "Smoothness %", 100, 0, 300), "tangentMode", 0),
    ]
    for i in range(MV):
        a = 2 * math.pi * i / MV - math.pi / 2
        params.append(PT(f"v{i + 1}", f"Vertex {i + 1}", (round(0.5 + 0.22 * math.cos(a), 4), round(0.5 + 0.36 * math.sin(a), 4))))
    for i in range(MV):
        params += [vis(F(f"i{i + 1}x", f"Vertex {i + 1} In Tangent X", 0, -20000, 20000), "tangentMode", 1),
                   vis(F(f"i{i + 1}y", f"Vertex {i + 1} In Tangent Y", 0, -20000, 20000), "tangentMode", 1),
                   vis(F(f"o{i + 1}x", f"Vertex {i + 1} Out Tangent X", 0, -20000, 20000), "tangentMode", 1),
                   vis(F(f"o{i + 1}y", f"Vertex {i + 1} Out Tangent Y", 0, -20000, 20000), "tangentMode", 1)]
    params += [B("mode3d", "3D Mask", False)]
    params += [vis(F(f"z{i + 1}", f"Vertex {i + 1} Z", 0, -20000, 20000), "mode3d", True) for i in range(MV)]
    params += [
        vis(A("rotX", "3D Rotation X", 0), "mode3d", True), vis(A("rotY", "3D Rotation Y", 0), "mode3d", True),
        vis(A("rotZ", "3D Rotation Z", 0), "mode3d", True), vis(F("focal", "Focal Length", 1500, 50, 20000), "mode3d", True),
        vis(PT("pivot", "3D Pivot", (0.5, 0.5)), "mode3d", True),
        E("renderAs", "Render", ["Mask", "Fill", "Stroke", "Fill + Stroke"], 0),
        vis(E("maskMode", "Mask Mode", ["Add", "Subtract", "Intersect", "Difference", "Show Matte"], 0), "renderAs", 0),
        F("feather", "Feather", 0, 0, 2000),
        E("featherCurve", "Feather Falloff", ["Smooth", "Linear", "Gaussian", "Soft In"], 0),
        F("expansion", "Expansion", 0, -2000, 2000),
        F("opacity", "Mask Opacity %", 100, 0, 100),
        B("invertMask", "Inverted", False),
        C("fillColor", "Fill Color", "#FFFFFF"),
        C("strokeColor", "Stroke Color", "#FFC23D"),
        F("strokeWidth", "Stroke Width", 8, 0, 1000),
        F("trimStart", "Trim Start %", 0, 0, 100), F("trimEnd", "Trim End %", 100, 0, 100),
        A("trimOffset", "Trim Offset", 0),
        B("renderOver", "Draw Over the Layer", True),
        B("showPath", "Show Path", False),
        C("pathColor", "Path Color", "#33D9FF"),
        I("maskIndex", "Mask Number (script)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
    ]

    def star(n, r0, r1, rot=0.0):
        d = {"vertexCount": n, "tangentMode": 2}
        for i in range(n):
            a = 2 * math.pi * i / n - math.pi / 2 + rot
            r = r0 if i % 2 == 0 else r1
            d[f"v{i + 1}"] = [round(0.5 + r * math.cos(a) * 0.5625, 4), round(0.5 + r * math.sin(a), 4)]
        return d
    presets = [
        {"name": "Ellipse Soft", "set": {"feather": 120, "showPath": True}},
        {"name": "Star Cutout", "set": dict(star(10, 0.42, 0.18), feather=4)},
        {"name": "Blob Stroke", "set": {"renderAs": 3, "fillColor": "#2E7DFF", "strokeWidth": 14, "tension": 160}},
        {"name": "Trim Draw-On", "set": {"renderAs": 2, "trimEnd": 65, "trimOffset": 40, "strokeWidth": 18}},
        {"name": "3D Tilted Mask", "set": {"mode3d": True, "rotX": 55, "rotY": -20, "feather": 30, "showPath": True}},
        {"name": "Hole", "set": {"maskMode": 1, "feather": 60}},
    ]
    script = _js_header("BX Mask Avenger", "mask-avenger") + MA_JS
    ui = {"actions": [
        {"id": "maImport", "title": "Mask Avenger: Import Mask", "placement": "layer.menu", "call": "maImportMask"},
        {"id": "maImportBar", "title": "Mask Avenger: Import Mask", "placement": "layer.toolbar", "icon": "brush",
         "call": "maImportMask"},
        {"id": "maToMask", "title": "Mask Avenger: Path to New Mask", "placement": "layer.menu", "call": "maToMask"},
        {"id": "maNulls", "title": "Mask Avenger: Create Vertex Nulls", "placement": "layer.menu", "call": "maCreateNulls"},
        {"id": "maBake", "title": "Mask Avenger: Bake From Nulls", "placement": "layer.menu", "call": "maBakeNulls"},
    ]}
    return fx("mask-avenger", "BX Mask Avenger", "Mask Avenger", "Mask",
              "A mask with every vertex a point control (canvas handle, keyframes, expressions): automatic"
              " Catmull-Rom, manual or corner tangents, optional per-vertex Z with 3D rotation and perspective. Masks"
              " the layer (add, subtract, intersect, matte view) with a distance feather and falloff curves,"
              " expansion, opacity and invert, or draws it (fill, stroke with trim start / end / offset). Scripts"
              " import a mask (baked when animated), write the path back to a mask, create a null per vertex and"
              " bake the vertices from the nulls.",
              params, g.passes, presets=presets, script=script, ui=ui, texture_params=True)


EFFECTS.append(mask_avenger())


# ======================================================================== Mask Brush / Mask Brush Fill
MB_N = 16

MB_TIP = r"""
float mb_h(vec2 q_p) { vec3 q_q = fract(vec3(q_p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q_q += dot(q_q, q_q.yzx + 33.33); return fract((q_q.x + q_q.y) * q_q.z); }
vec4 mb_h4(float q_k, float q_s) {
    return vec4(mb_h(vec2(q_k, q_s)), mb_h(vec2(q_k + 17.3, q_s * 1.7 + 3.1)), mb_h(vec2(q_k * 1.3 + 5.7, q_s + 11.0)), mb_h(vec2(q_k + 41.0, q_s * 0.7 + 23.0)));
}
float mb_vn(vec2 q_p) {
    vec2 q_i = floor(q_p), q_f = fract(q_p); q_f = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(mix(mb_h(q_i), mb_h(q_i + vec2(1, 0)), q_f.x), mix(mb_h(q_i + vec2(0, 1)), mb_h(q_i + vec2(1, 1)), q_f.x), q_f.y);
}
// brush tip coverage at local coords (unit disc = brush size), antialiased over q_aa (local units)
float mb_tip(vec2 q_q, float q_seed, float q_aa) {
    int q_t = int(tipShape + 0.5);
    float q_hd = clamp(hardness * 0.01, 0.0, 0.999);
    float q_r = length(q_q);
    if (q_t == 0) return 1.0 - smoothstep(q_hd, 1.0, q_r);
    if (q_t == 1) return clamp((1.0 - q_r) / q_aa + 0.5, 0.0, 1.0);
    if (q_t == 2) { float q_d = max(abs(q_q.x), abs(q_q.y)); return 1.0 - smoothstep(max(q_hd, 1.0 - q_aa * 2.0), 1.0, q_d); }
    if (q_t == 3) {
        float q_a = atan(q_q.y, q_q.x);
        float q_k = 0.55 + 0.45 * cos(5.0 * q_a);
        return clamp((mix(0.45, 1.0, q_k) - q_r) / (q_aa + (1.0 - q_hd) * 0.3) + 0.5, 0.0, 1.0);
    }
    if (q_t == 4) {                                  // splatter: noisy edge and droplets
        float q_n = mb_vn(q_q * 3.0 + q_seed * 37.0) * 0.6 + mb_vn(q_q * 7.0 + q_seed * 11.0) * 0.4;
        float q_core = clamp((0.62 + 0.38 * q_n - q_r) / (q_aa + 0.05) + 0.5, 0.0, 1.0);
        vec2 q_c = floor(q_q * 4.0); vec2 q_o = q_c + vec2(mb_h(q_c + q_seed), mb_h(q_c.yx + q_seed * 3.0));
        float q_drop = mb_h(q_c * 1.7 + q_seed) > 0.7 ? clamp((0.12 - length(q_q * 4.0 - q_o)) / 0.05 + 0.5, 0.0, 1.0) : 0.0;
        return max(q_core, q_drop * step(q_r, 1.0));
    }
    if (q_t == 5) {                                  // bristles along the stroke
        float q_b = mb_vn(vec2(q_q.y * 18.0, q_seed * 9.0)) * 0.7 + 0.3;
        float q_e = 1.0 - smoothstep(0.7 + 0.3 * q_hd, 1.0, abs(q_q.y));
        float q_l = 1.0 - smoothstep(0.6, 1.0, abs(q_q.x) + 0.25 * mb_vn(vec2(q_q.y * 6.0, q_seed)));
        return q_b * q_e * q_l;
    }
    // layer as the tip
    vec2 q_u = tipCenter + q_q * vec2(0.5, 0.5) * tipScale * 0.01;
    vec4 q_c = brushLayer_connected ? texture(brushLayer, q_u) : vec4(1.0 - smoothstep(q_hd, 1.0, q_r));
    return tipChannel > 0.5 ? px_l(q_c.rgb) : q_c.a;
}
vec3 mb_tipcol(vec2 q_q) {
    if (int(tipShape + 0.5) != 6 || !brushLayer_connected || tipTint > 0.5) return vec3(-1.0);
    vec4 q_c = texture(brushLayer, tipCenter + q_q * 0.5 * tipScale * 0.01);
    return q_c.rgb / max(q_c.a, 1e-4);
}
vec3 mb_color(float q_u, vec4 q_h, vec2 q_c) {
    int q_m = int(colorMode + 0.5);
    vec3 q_col = color1.rgb;
    if (q_m == 1) q_col = mix(color1.rgb, color2.rgb, clamp(q_u, 0.0, 1.0));
    else if (q_m == 2) q_col = mix(color1.rgb, color2.rgb, q_h.w);
    else if (q_m == 3) { vec4 q_s = texture(aurea_source, px_uv(q_c)); q_col = q_s.rgb / max(q_s.a, 1e-4); }
    // hue and brightness jitter
    if (hueJitter > 0.0) {
        vec3 q_k = px_hue(fract(q_h.x * 7.13 + q_h.y));
        q_col = mix(q_col, q_k * max(max(q_col.r, q_col.g), q_col.b), hueJitter * 0.01);
    }
    q_col *= 1.0 + (q_h.z * 2.0 - 1.0) * brightJitter * 0.01;
    return max(q_col, 0.0);
}
vec4 mb_composite(vec4 q_src, vec4 q_br) {
    int q_m = int(composite + 0.5);
    if (q_m == 1) return q_br;
    if (q_m == 2) return q_src + q_br * (1.0 - q_src.a);
    if (q_m == 3) return q_src * q_br.a;
    return q_br + q_src * (1.0 - q_br.a);
}
"""


def _tip_params(default_shape=0):
    return [
        E("tipShape", "Brush Tip", ["Soft Round", "Hard Round", "Square", "Star", "Splatter", "Bristle", "Layer"], default_shape),
        F("brushSize", "Brush Size", 60, 0.5, 4000),
        F("hardness", "Hardness %", 40, 0, 100),
        F("stretch", "Stretch %", 100, 5, 1000),
        F("sizeJitter", "Size Jitter %", 20, 0, 100),
        A("brushRot", "Rotation", 0),
        F("rotJitter", "Rotation Jitter (deg)", 0, 0, 180),
        F("opacityB", "Brush Opacity %", 100, 0, 100),
        F("opacityJitter", "Opacity Jitter %", 0, 0, 100),
        E("colorMode", "Color", ["Solid", "Gradient", "Random Between Colors", "From Layer"], 0),
        C("color1", "Color 1", "#FFFFFF"),
        C("color2", "Color 2", "#3D8BFF"),
        F("hueJitter", "Hue Jitter %", 0, 0, 100),
        F("brightJitter", "Brightness Jitter %", 0, 0, 100),
        LI("brushLayer", "Tip Layer"),
        vis(PT("tipCenter", "Tip Layer Center", (0.5, 0.5)), "tipShape", 6),
        vis(F("tipScale", "Tip Layer Area %", 30, 0.1, 400), "tipShape", 6),
        vis(E("tipChannel", "Tip Layer Channel", ["Alpha", "Luma"], 0), "tipShape", 6),
        vis(B("tipTint", "Tint Tip Layer With Color", False), "tipShape", 6),
        F("seed", "Random Seed", 1, 0, 10000),
        E("composite", "Composite", ["Over Layer", "Brushes Only", "Behind Layer", "Reveal Layer"], 0),
    ]


MB_FINAL = PX + BXP + glsl_path_arrays("p", MB_N) + glsl_path_api("p", MB_N) + MB_TIP + r"""
float mb_segtab[17];
vec4 aurea_main(vec2 uv) {
    bx_pload();
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    float q_size = brushSize * q_k;
    float q_sp = max(spacingMode > 0.5 ? spacing * q_k : spacing * 0.01 * q_size, 0.5);
    float q_reach = q_size * 0.5 * max(stretch * 0.01, 1.0) * (1.0 + sizeJitter * 0.01) * 1.45 + scatter * q_k + 2.0;
    int q_ns = bx_psegs();
    // total length and per segment start
    float q_seg0[16]; float q_tot = 0.0;
    for (int q_s = 0; q_s < 16; ++q_s) {
        q_seg0[q_s] = q_tot;
        if (q_s >= q_ns) continue;
        vec2 q_a, q_b, q_c, q_d; bx_pseg(q_s, q_a, q_b, q_c, q_d);
        vec2 q_prev = q_a;
        for (int q_i = 1; q_i <= 16; ++q_i) { vec2 q_cur = bx_bez(q_a, q_b, q_c, q_d, float(q_i) / 16.0); q_tot += length(q_cur - q_prev); q_prev = q_cur; }
    }
    float q_L = max(q_tot, 1e-3);
    float q_off = mod(pathOffset * q_k, q_sp);
    float q_r0 = revealStart * 0.01, q_r1 = revealEnd * 0.01, q_ro = revealOffset * 0.01;
    float q_aa = 0.7 / max(aurea.layer.z, 1e-3);
    vec4 q_acc = vec4(0.0);
    int q_cap = int(maxPerSeg + 0.5);
    for (int q_s = 0; q_s < 16; ++q_s) {
        if (q_s >= q_ns) break;
        vec2 q_a, q_b, q_c, q_d; bx_pseg(q_s, q_a, q_b, q_c, q_d);
        // this segment's arc table and the pixel's nearest point on it
        mb_segtab[0] = 0.0;
        vec2 q_prev = q_a; float q_best = 1e20, q_barc = 0.0;
        for (int q_i = 1; q_i <= 16; ++q_i) {
            vec2 q_cur = bx_bez(q_a, q_b, q_c, q_d, float(q_i) / 16.0);
            vec2 q_e = q_cur - q_prev; float q_l = length(q_e);
            float q_h = q_l > 1e-6 ? clamp(dot(q_p - q_prev, q_e) / (q_l * q_l), 0.0, 1.0) : 0.0;
            float q_dd = length(q_p - q_prev - q_e * q_h);
            if (q_dd < q_best) { q_best = q_dd; q_barc = mb_segtab[q_i - 1] + q_h * q_l; }
            mb_segtab[q_i] = mb_segtab[q_i - 1] + q_l; q_prev = q_cur;
        }
        if (q_best > q_reach) continue;
        float q_sl = mb_segtab[16];
        float q_lo = max(0.0, q_barc - q_reach), q_hi = min(q_sl, q_barc + q_reach);
        float q_g0 = q_seg0[q_s];
        // stamps whose centre lies on this segment, in path order
        int q_k0 = int(ceil((q_g0 + q_lo - q_off) / q_sp - 1e-4));
        int q_k1 = int(floor((q_g0 + q_hi - q_off) / q_sp - 1e-4));
        if (q_s == q_ns - 1 && !bx_pC) q_k1 = int(floor((q_g0 + q_hi - q_off) / q_sp + 1e-4));
        for (int q_n = 0; q_n < 96; ++q_n) {
            if (q_n >= q_cap) break;
            int q_kk = q_k0 + q_n;
            if (q_kk > q_k1) break;
            float q_arc = q_off + float(q_kk) * q_sp;
            float q_u = q_arc / q_L;
            // reveal window (wraps on closed paths)
            float q_uv = bx_pC ? fract(q_u - q_ro) : q_u - q_ro;
            if (q_uv < q_r0 - 1e-5 || q_uv > q_r1 + 1e-5) continue;
            // position and tangent from the segment's arc table
            float q_la = q_arc - q_g0;
            float q_t = 1.0;
            for (int q_i = 1; q_i <= 16; ++q_i) {
                if (mb_segtab[q_i] >= q_la) { q_t = (float(q_i - 1) + clamp((q_la - mb_segtab[q_i - 1]) / max(mb_segtab[q_i] - mb_segtab[q_i - 1], 1e-6), 0.0, 1.0)) / 16.0; break; }
            }
            vec2 q_c0 = bx_bez(q_a, q_b, q_c, q_d, q_t);
            vec2 q_tn = bx_bezd(q_a, q_b, q_c, q_d, q_t);
            q_tn = length(q_tn) > 1e-6 ? normalize(q_tn) : vec2(1.0, 0.0);
            vec2 q_nr = vec2(-q_tn.y, q_tn.x);
            vec4 q_h = mb_h4(float(q_kk), seed);
            vec4 q_h2 = mb_h4(float(q_kk) + 101.0, seed + 7.0);
            vec2 q_ctr = q_c0 + q_nr * (q_h.x * 2.0 - 1.0) * scatter * q_k + q_tn * (q_h2.x * 2.0 - 1.0) * scatterAlong * q_k;
            float q_taper = smoothstep(0.0, max(taperStart * 0.01, 1e-4), q_u) * smoothstep(0.0, max(taperEnd * 0.01, 1e-4), 1.0 - q_u);
            if (taperStart <= 0.0) q_taper = smoothstep(0.0, max(taperEnd * 0.01, 1e-4), 1.0 - q_u);
            if (taperEnd <= 0.0) q_taper = taperStart > 0.0 ? smoothstep(0.0, taperStart * 0.01, q_u) : 1.0;
            // the newest stamps grow in at the reveal head
            float q_head = revealGrow > 0.0 ? smoothstep(0.0, revealGrow * 0.01, q_r1 - q_uv) : 1.0;
            float q_sz = q_size * (1.0 + (q_h.y * 2.0 - 1.0) * sizeJitter * 0.01) * mix(1.0, q_taper, taperAmount * 0.01) * q_head;
            if (q_sz < 0.05) continue;
            float q_ang = brushRot + (alignPath > 0.5 ? atan(q_tn.y, q_tn.x) : 0.0) + radians(rotJitter) * (q_h.z * 2.0 - 1.0);
            vec2 q_q = px_rot(q_p - q_ctr, -q_ang) / (0.5 * q_sz);
            q_q.x /= max(stretch * 0.01, 0.05);
            if (dot(q_q, q_q) > 2.2) continue;
            float q_a2 = mb_tip(q_q, q_h.w * 97.0, q_aa / (0.5 * q_sz)) * opacityB * 0.01 * (1.0 - q_h2.y * opacityJitter * 0.01);
            if (q_a2 <= 0.0) continue;
            vec3 q_tc = mb_tipcol(q_q);
            vec3 q_col = q_tc.x >= 0.0 ? q_tc : mb_color(q_u, q_h2, q_ctr);
            q_acc = vec4(q_col * q_a2, q_a2) + q_acc * (1.0 - q_a2 * flow * 0.01);
        }
    }
    vec4 q_out = mb_composite(q_src, q_acc);
    if (showPath > 0.5) {
        float q_w = 1.2 * q_k + 1.0 / max(aurea.layer.z, 1e-3);
        q_out = bx_over(q_out, vec3(0.2, 0.85, 1.0), bx_line(bx_pdist(q_p), q_w, 1.0 / max(aurea.layer.z, 1e-3)));
    }
    return q_out;
}
"""


def _wave_path(n=5):
    pts = []
    for i in range(n):
        x = 0.1 + 0.8 * i / (n - 1)
        y = 0.5 + (0.2 if i % 2 else -0.2) * (0.0 if i in (0, n - 1) else 1.0)
        pts.append((x, y))
    path = []
    for i, (x, y) in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        tx, ty = (b[0] - a[0]) / 6, (b[1] - a[1]) / 6
        path.append(((round(x, 4), round(y, 4)), (round(-tx, 4), round(-ty, 4)), (round(tx, 4), round(ty, 4))))
    return path


def _circle_path(n=8, cx=0.5, cy=0.5, rx=0.25, ry=0.36):
    k = 4.0 / 3.0 * math.tan(math.pi / (2 * n))
    path = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        tx, ty = -rx * math.sin(a) * k, ry * math.cos(a) * k
        path.append(((round(x, 4), round(y, 4)), (round(-tx, 4), round(-ty, 4)), (round(tx, 4), round(ty, 4))))
    return path


MB_JS = r"""
function mbLoadMask() {
    try {
        var layer = bxLayer();
        var fx = bxEffect(layer, BX_NAME, BX_KEY, true);
        var r = bxBakePath(layer, fx, bxGet(fx, "maskIndex"), "p", 16, bxGet(fx, "bakeStep"));
        if (bxGet(fx, "maskToNone") > 0.5) { try { bxMask(layer, bxGet(fx, "maskIndex")).mode = "none"; } catch (err) { } }
        bxReport(r.keys > 0 ? "Path baked: " + r.vertices + " vertices, " + r.keys + " keyframes." : "Path loaded: " + r.vertices + " vertices.");
        return true;
    } catch (err) { return bxFail(err); }
}
"""


def mask_brush():
    g = G()
    g.final(MB_FINAL)
    params = _tip_params(0) + [
        E("spacingMode", "Spacing Units", ["% of Brush Size", "Pixels"], 0),
        F("spacing", "Spacing", 25, 0.5, 5000),
        F("maxPerSeg", "Max Stamps Per Segment Near a Pixel", 48, 4, 96),
        F("flow", "Flow %", 100, 0, 100),
        B("alignPath", "Align To Path", True),
        F("scatter", "Scatter (across)", 0, 0, 2000),
        F("scatterAlong", "Scatter (along)", 0, 0, 2000),
        F("taperStart", "Taper Start %", 10, 0, 100),
        F("taperEnd", "Taper End %", 10, 0, 100),
        F("taperAmount", "Taper Amount %", 100, 0, 100),
        F("revealStart", "Start %", 0, 0, 100),
        F("revealEnd", "End %", 100, 0, 100),
        F("revealOffset", "Offset %", 0, -1000, 1000),
        F("revealGrow", "Grow At End %", 0, 0, 100),
        F("pathOffset", "Stamp Offset (px)", 0, -100000, 100000),
        B("showPath", "Show Path", False),
        I("maskIndex", "Mask Number (script)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        B("maskToNone", "Set Mask Mode to None", True),
        show_data_param(),
    ] + mask_params("p", MB_N, "Path", _wave_path())
    presets = [
        {"name": "Soft Stroke", "set": {"brushSize": 70, "spacing": 12, "hardness": 20, "colorMode": 1}},
        {"name": "Dotted Line", "set": {"tipShape": 1, "brushSize": 28, "spacing": 180, "sizeJitter": 0, "taperStart": 0, "taperEnd": 0}},
        {"name": "Stars Trail", "set": {"tipShape": 3, "brushSize": 70, "spacing": 90, "sizeJitter": 60, "rotJitter": 180,
                                         "scatter": 60, "colorMode": 2, "color1": "#FFE066", "color2": "#FF6B9D", "composite": 0}},
        {"name": "Paint Bristle", "set": {"tipShape": 5, "brushSize": 120, "spacing": 6, "hardness": 60, "colorMode": 3,
                                           "brightJitter": 15, "stretch": 160}},
        {"name": "Splatter Write-On", "set": {"tipShape": 4, "brushSize": 90, "spacing": 30, "sizeJitter": 50, "rotJitter": 180,
                                               "revealEnd": 70, "revealGrow": 8, "color1": "#E8343A"}},
        {"name": "Ring Of Dots", "set": dict({"tipShape": 1, "brushSize": 36, "spacing": 140, "taperStart": 0, "taperEnd": 0,
                                               "colorMode": 1, "color2": "#FF9D00", "pCount": 8, "pClosed": True},
                                              **{f"p{i}{s}": v for i, (pt, it, ot) in enumerate(_circle_path())
                                                 for s, v in (("x", pt[0]), ("y", pt[1]), ("ix", it[0]), ("iy", it[1]), ("ox", ot[0]), ("oy", ot[1]))})},
    ]
    script = _js_header("BX Mask Brush", "mask-brush") + MB_JS
    ui = {"actions": [
        {"id": "mbLoad", "title": "Mask Brush: Load Mask", "placement": "layer.menu", "call": "mbLoadMask"},
        {"id": "mbLoadBar", "title": "Mask Brush: Load Mask", "placement": "layer.toolbar", "icon": "brush", "call": "mbLoadMask"},
    ]}
    return fx("mask-brush", "BX Mask Brush", "Mask Brush", "Generate",
              "Brush stamps along a path (a mask baked into the effect): spacing in % of the size or px, size with"
              " start / end taper and jitter, rotation aligned to the path with jitter, scatter across and along,"
              " opacity and flow, colour fixed, as a gradient along the path, random between two colours or picked"
              " from the layer, hue and brightness jitter; soft, hard, square, star, splatter and bristle tips or a"
              " layer as the tip; start / end / offset reveal with growth at the head; over, behind, alone or as a"
              " reveal matte.",
              params, g.passes, presets=presets, margin=200, script=script, ui=ui, kind="shader", texture_params=True)


EFFECTS.append(mask_brush())


MF_SD = PX + BXP + glsl_path_arrays("p", MB_N) + glsl_path_api("p", MB_N) + _flatten_glsl("p", MB_N) + r"""
vec4 aurea_main(vec2 uv) {
    bx_pload(); bx_pflat();
    return vec4(bx_psd(px_px(uv)), 0.0, 0.0, 1.0);
}
"""

MF_FINAL = PX + BXP + MB_TIP + r"""
float mf_sd(vec2 q_c) {
    vec2 q_u = px_uv(q_c);
    if (any(lessThan(q_u, vec2(0.0))) || any(greaterThan(q_u, vec2(1.0)))) return 1e20;   // outside the render: unknown
    return texture(mfsd, q_u).r;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    float q_cs = max(cellSize * q_k, 2.0);
    float q_size = brushSize * q_k;
    float q_reach = q_size * 0.5 * max(stretch * 0.01, 1.0) * (1.0 + sizeJitter * 0.01) * 1.45 + 1.0;
    int q_R = int(clamp(ceil(q_reach / q_cs + jitter * 0.005), 1.0, 4.0));
    vec2 q_cell = floor(q_p / q_cs);
    float q_aa = 0.7 / max(aurea.layer.z, 1e-3);
    vec2 q_ctrp = px_pt(revealCenter);
    vec2 q_dir = vec2(cos(revealAngle), sin(revealAngle));
    float q_diag = length(aurea.layer.xy);
    vec4 q_acc = vec4(0.0);
    for (int q_j = -4; q_j <= 4; ++q_j) for (int q_i = -4; q_i <= 4; ++q_i) {
        if (abs(q_i) > q_R || abs(q_j) > q_R) continue;
        vec2 q_c = q_cell + vec2(float(q_i), float(q_j));
        float q_id = q_c.x * 7919.0 + q_c.y * 104729.0;
        vec4 q_h = mb_h4(q_id, seed);
        vec4 q_h2 = mb_h4(q_id + 3.7, seed + 13.0);
        if (q_h.x > density * 0.01) continue;
        vec2 q_ctr = (q_c + 0.5 + (q_h.yz - 0.5) * jitter * 0.01) * q_cs;
        float q_sd = mf_sd(q_ctr);
        if (q_sd >= -edgeInset * q_k || q_sd > 1e19) continue;                         // inside the path only
        // reveal order of this stamp
        int q_rm = int(revealMode + 0.5);
        float q_ord = q_rm == 0 ? q_h.w : (q_rm == 1 ? length(q_ctr - q_ctrp) / (0.5 * q_diag)
                     : (q_rm == 2 ? clamp(0.5 + dot(q_ctr - aurea.layer.xy * 0.5, q_dir) / q_diag, 0.0, 1.0) : clamp(-q_sd / (edgeFalloff * q_k + 1.0), 0.0, 1.0)));
        float q_rv = reveal * 0.01 * (1.0 + revealSoft * 0.01);
        float q_g = clamp((q_rv - q_ord) / max(revealSoft * 0.01, 1e-4), 0.0, 1.0);
        if (q_g <= 0.0) continue;
        q_g = q_g * q_g * (3.0 - 2.0 * q_g);
        // edge falloff: smaller and fainter toward the path
        float q_e = edgeFalloff > 0.0 ? smoothstep(0.0, edgeFalloff * q_k, -q_sd) : 1.0;
        float q_sz = q_size * (1.0 + (q_h2.x * 2.0 - 1.0) * sizeJitter * 0.01) * mix(1.0, q_e, edgeSize * 0.01) * q_g;
        if (q_sz < 0.05) continue;
        float q_ang = brushRot + radians(rotJitter) * (q_h2.y * 2.0 - 1.0);
        vec2 q_q = px_rot(q_p - q_ctr, -q_ang) / (0.5 * q_sz);
        q_q.x /= max(stretch * 0.01, 0.05);
        if (dot(q_q, q_q) > 2.2) continue;
        float q_a = mb_tip(q_q, q_h2.z * 97.0, q_aa / (0.5 * q_sz)) * opacityB * 0.01 * (1.0 - q_h2.w * opacityJitter * 0.01)
                  * mix(1.0, q_e, edgeOpacity * 0.01);
        if (q_a <= 0.0) continue;
        vec3 q_tc = mb_tipcol(q_q);
        vec3 q_col = q_tc.x >= 0.0 ? q_tc : mb_color(q_ord, q_h2.wzyx, q_ctr);
        q_acc = vec4(q_col * q_a, q_a) + q_acc * (1.0 - q_a);
    }
    vec4 q_out = mb_composite(q_src, q_acc);
    if (showPath > 0.5) {
        float q_sd = texture(mfsd, uv).r;
        q_out = bx_over(q_out, vec3(0.2, 0.85, 1.0), bx_line(abs(q_sd), 1.2 * q_k + 1.0 / max(aurea.layer.z, 1e-3), 1.0 / max(aurea.layer.z, 1e-3)));
    }
    return q_out;
}
"""


def mask_brush_fill():
    g = G()
    g.add(MF_SD, "mfsd", 0.5)
    g.final(MF_FINAL, inputs=["mfsd"])
    params = _tip_params(1) + [
        F("cellSize", "Spacing (grid cell)", 70, 2, 4000),
        F("density", "Density %", 100, 0, 100),
        F("jitter", "Position Jitter %", 80, 0, 200),
        F("edgeInset", "Edge Inset", 0, -2000, 2000),
        F("edgeFalloff", "Edge Falloff Distance", 120, 0, 4000),
        F("edgeSize", "Edge Falloff: Size %", 60, 0, 100),
        F("edgeOpacity", "Edge Falloff: Opacity %", 0, 0, 100),
        F("reveal", "Reveal %", 100, 0, 100),
        F("revealSoft", "Reveal Softness %", 15, 0, 100),
        E("revealMode", "Reveal Order", ["Random", "From Center", "Along Direction", "From Edge Inward"], 0),
        PT("revealCenter", "Reveal Center", (0.5, 0.5)),
        A("revealAngle", "Reveal Direction", 0),
        B("showPath", "Show Path", False),
        I("maskIndex", "Mask Number (script)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        B("maskToNone", "Set Mask Mode to None", True),
        show_data_param(),
    ] + mask_params("p", MB_N, "Path", _circle_path())
    for p in params:
        if p["id"] == "pClosed":
            p["default"] = True
    presets = [
        {"name": "Dots Fill", "set": {"tipShape": 1, "brushSize": 40, "cellSize": 60, "colorMode": 2, "color2": "#FFB000"}},
        {"name": "Confetti", "set": {"tipShape": 2, "brushSize": 30, "stretch": 260, "rotJitter": 180, "cellSize": 45,
                                      "colorMode": 0, "hueJitter": 100, "color1": "#FF4D6D"}},
        {"name": "Stars Pop-In", "set": {"tipShape": 3, "brushSize": 80, "cellSize": 90, "reveal": 60, "revealMode": 1,
                                          "revealSoft": 25, "color1": "#FFE066"}},
        {"name": "Mosaic From Layer", "set": {"tipShape": 2, "brushSize": 44, "cellSize": 40, "jitter": 0, "hardness": 90,
                                               "colorMode": 3, "composite": 1, "sizeJitter": 0}},
        {"name": "Soft Clouds", "set": {"tipShape": 0, "brushSize": 260, "cellSize": 110, "hardness": 0, "opacityB": 35,
                                         "edgeFalloff": 300, "edgeOpacity": 80}},
        {"name": "Wipe Along", "set": {"tipShape": 4, "brushSize": 120, "cellSize": 70, "reveal": 55, "revealMode": 2,
                                        "color1": "#2EC4FF", "rotJitter": 180}},
    ]
    script = _js_header("BX Mask Brush Fill", "mask-brush-fill") + MB_JS
    ui = {"actions": [
        {"id": "mfLoad", "title": "Mask Brush Fill: Load Mask", "placement": "layer.menu", "call": "mbLoadMask"},
        {"id": "mfLoadBar", "title": "Mask Brush Fill: Load Mask", "placement": "layer.toolbar", "icon": "brush", "call": "mbLoadMask"},
    ]}
    return fx("mask-brush-fill", "BX Mask Brush Fill", "Mask Brush Fill", "Generate",
              "Brush stamps scattered inside a closed path (a mask baked into the effect) on a jittered grid:"
              " spacing, density, jitter, seed, edge inset, size and opacity falling off toward the edge; the tips,"
              " colours and composites of BX Mask Brush; a reveal in random order, from a centre, along a direction"
              " or from the edge inward with soft pop-in.",
              params, g.passes, presets=presets, margin=200, script=script, ui=ui, texture_params=True)


EFFECTS.append(mask_brush_fill())


# ======================================================================== Mask 3D Warper
M3_SD = MF_SD    # 2D signed distance of the path at half resolution

M3_FINAL = PX + BXP + r"""
vec2 m3_c;           // object centre (layer px)
float m3_sd2(vec2 q_xy) {
    vec2 q_p = q_xy + m3_c;
    vec2 q_u = px_uv(q_p);
    vec2 q_cu = clamp(q_u, vec2(0.0), vec2(1.0));
    float q_d = texture(m3sd, q_cu).r;
    // outside the stored area: a lower bound that keeps the march safe
    return q_d + length((q_u - q_cu) * aurea.region.zw);
}
float m3_n3(vec3 q_x) {
    vec3 q_i = floor(q_x), q_f = fract(q_x); q_f = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_n = q_i.x + q_i.y * 57.0 + q_i.z * 113.0;
    vec4 q_a = fract(sin(vec4(q_n, q_n + 1.0, q_n + 57.0, q_n + 58.0)) * 43758.5453);
    vec4 q_b = fract(sin(vec4(q_n + 113.0, q_n + 114.0, q_n + 170.0, q_n + 171.0)) * 43758.5453);
    vec4 q_m = mix(q_a, q_b, q_f.z);
    return mix(mix(q_m.x, q_m.y, q_f.x), mix(q_m.z, q_m.w, q_f.x), q_f.y);
}
// distorters as an inverse domain warp: world point -> object point
vec3 m3_warp(vec3 q_p) {
    float q_k = px_k();
    float q_W = max(aurea.layer.x * 0.5, 1.0);
    if (taper != 100.0) {
        float q_t = clamp(0.5 + q_p.y / (2.0 * max(aurea.layer.y * 0.5, 1.0)), 0.0, 1.0);
        float q_s = mix(1.0, taper * 0.01, q_t);
        q_p.xz /= max(q_s, 0.05);
    }
    if (twist != 0.0) {
        float q_a = -twist * q_p.y / max(aurea.layer.y, 1.0);
        q_p.xz = px_rot(q_p.xz, q_a);
    }
    if (bend != 0.0) {
        // bend about the vertical axis: x along an arc of the bend angle over the width
        float q_ang = bend;
        float q_R = q_W * 2.0 / q_ang;
        vec2 q_q = vec2(q_p.x, q_p.z + q_R);
        float q_th = atan(q_q.x, q_q.y);
        float q_rr = length(q_q) * sign(q_R);
        q_p.x = q_th * q_R;
        q_p.z = q_rr - q_R;
    }
    if (waveAmp != 0.0) q_p.z -= waveAmp * q_k * sin(q_p.x / max(waveLength * q_k, 1.0) * 6.2831853 + wavePhase);
    if (noiseAmp != 0.0) {
        vec3 q_s = q_p / max(noiseScale * q_k, 1.0) + vec3(0.0, 0.0, noiseEvolve);
        q_p += (vec3(m3_n3(q_s), m3_n3(q_s + 19.1), m3_n3(q_s + 37.7)) - 0.5) * 2.0 * noiseAmp * q_k;
    }
    return q_p;
}
// extruded shape with bevel and inflate (front and back), in object space
float m3_obj(vec3 q_o) {
    float q_k = px_k();
    float q_d2 = m3_sd2(q_o.xy);
    float q_hd = max(depth * q_k * 0.5, 0.5);
    if (inflate != 0.0) { float q_u = clamp(-q_d2 / max(inflateWidth * q_k, 1.0), 0.0, 1.0); q_hd += inflate * q_k * q_u * (2.0 - q_u); }
    if (terrain != 0.0) {
        vec4 q_s = texture(aurea_source, px_uv(q_o.xy + m3_c));
        q_hd += terrain * q_k * px_l(q_s.rgb / max(q_s.a, 1e-4)) * step(q_d2, 0.0);
    }
    float q_bv = min(bevel * q_k, q_hd * 0.95);
    vec2 q_w = vec2(q_d2 + q_bv, abs(q_o.z) - q_hd + q_bv);
    return min(max(q_w.x, q_w.y), 0.0) + length(max(q_w, 0.0)) - q_bv;
}
// the warps stretch distances: divide by an estimate of their Lipschitz bound so the march never overshoots
float m3_lip() {
    float q_k = px_k();
    float q_L = 1.0;
    float q_w = waveAmp * 6.2831853 / max(waveLength, 1.0); q_L *= sqrt(1.0 + q_w * q_w);
    float q_t = twist * aurea.layer.x * 0.5 / max(aurea.layer.y, 1.0); q_L *= sqrt(1.0 + q_t * q_t);
    q_L *= 1.0 + 4.0 * noiseAmp / max(noiseScale, 1.0);
    float q_i = 2.0 * inflate / max(inflateWidth, 1.0); q_L *= sqrt(1.0 + q_i * q_i);
    q_L *= 1.0 + abs(terrain) * q_k * 0.02;
    q_L *= max(1.0, 100.0 / max(taper, 5.0));
    return q_L;
}
float m3_L;
float m3_map(vec3 q_p) { return m3_obj(m3_warp(q_p)) / m3_L; }
vec3 m3_normal(vec3 q_p, float q_e) {
    vec2 q_h = vec2(1.0, -1.0) * 0.5773;
    return normalize(q_h.xyy * m3_map(q_p + q_h.xyy * q_e) + q_h.yyx * m3_map(q_p + q_h.yyx * q_e)
                   + q_h.yxy * m3_map(q_p + q_h.yxy * q_e) + q_h.xxx * m3_map(q_p + q_h.xxx * q_e));
}
mat3 m3_rot() {
    float q_cx = cos(orbitX), q_sx = sin(orbitX), q_cy = cos(orbitY), q_sy = sin(orbitY), q_cz = cos(orbitZ), q_sz = sin(orbitZ);
    mat3 q_rx = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_ry = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_rz = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_rz * q_ry * q_rx;
}
float m3_shadow(vec3 q_ro, vec3 q_rd, float q_tmax) {
    float q_res = 1.0, q_t = 2.0 * px_k();
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_h = m3_map(q_ro + q_rd * q_t) * stepScale;
        q_res = min(q_res, max(shadowSoft, 0.5) * q_h / q_t);
        q_t += clamp(q_h, 1.0, q_tmax / 12.0);
        if (q_res < 0.002 || q_t > q_tmax) break;
    }
    return clamp(q_res, 0.0, 1.0);
}
float m3_ao(vec3 q_p, vec3 q_n) {
    float q_o = 0.0, q_s = 1.0, q_k = px_k();
    for (int q_i = 1; q_i <= 5; ++q_i) {
        float q_h = float(q_i) * 12.0 * q_k;
        q_o += (q_h - m3_map(q_p + q_n * q_h)) * q_s; q_s *= 0.6;
    }
    return clamp(1.0 - q_o / (30.0 * q_k), 0.0, 1.0);
}
vec4 m3_trace(vec2 q_q) {
    float q_k = px_k();
    float q_f = 0.5 * aurea.layer.x / tan(clamp(fov, 5.0, 150.0) * 0.00872665);
    float q_dist = q_f * camDist * 0.01;
    mat3 q_R = m3_rot();
    mat3 q_Rt = transpose(q_R);
    vec2 q_s = q_q - m3_c - vec2(offsetX, offsetY) * q_k;
    vec3 q_ro = q_Rt * vec3(0.0, 0.0, -q_dist);
    vec3 q_rd = normalize(q_Rt * vec3(q_s * (q_dist / q_f), q_dist));
    float q_t = 0.0, q_tmax = q_dist * 4.0 + 4.0 * max(aurea.layer.x, aurea.layer.y);
    // jump to the bounding slab region
    float q_eps = 0.4 / max(aurea.layer.z, 1e-3);
    bool q_hit = false;
    for (int q_i = 0; q_i < 160; ++q_i) {
        if (q_i >= int(marchSteps + 0.5)) break;
        float q_h = m3_map(q_ro + q_rd * q_t) * stepScale;
        if (abs(q_h) < q_eps * (1.0 + q_t / q_dist)) { q_hit = true; break; }
        q_t += q_h;
        if (q_t > q_tmax) break;
    }
    if (!q_hit) return vec4(0.0);
    vec3 q_p = q_ro + q_rd * q_t;
    vec3 q_n = m3_normal(q_p, 0.6 * q_k + q_eps);
    vec3 q_o = m3_warp(q_p);
    // material: faces (front / back) take the layer at the object point; sides by mode
    float q_d2 = m3_sd2(q_o.xy);
    vec3 q_no = normalize(m3_normal(q_p, 0.6 * q_k + q_eps));
    float q_face = smoothstep(-2.0 * q_k - bevel * q_k, -0.5 * q_k, -q_d2) ;
    vec4 q_tex = texture(aurea_source, px_uv(q_o.xy + m3_c));
    vec3 q_alb = q_tex.rgb / max(q_tex.a, 1e-4);
    if (q_o.z > 0.0 && backFace > 0.5) q_alb = backColor.rgb;
    vec3 q_side = sideMode < 0.5 ? sideColor.rgb : (sideMode < 1.5 ? q_alb : q_alb * 0.45);
    float q_isside = 1.0 - smoothstep(0.55, 0.85, abs(q_n.z));
    if (inflate != 0.0 || terrain != 0.0) q_isside *= step(-0.5 * q_k, q_d2);
    q_alb = mix(q_alb, q_side, q_isside);
    float q_alpha = mix(max(q_tex.a, fillHoles), 1.0, q_isside);
    if (q_tex.a < 0.02 && q_isside < 0.5 && transparentFaces > 0.5) return vec4(0.0);
    // lighting (light direction in view space, turned into object space)
    vec3 q_l = normalize(q_Rt * normalize(vec3(cos(lightAz) * cos(lightEl), -sin(lightEl), sin(lightAz) * cos(lightEl) * -1.0)));
    vec3 q_v = -q_rd;
    float q_dif = max(dot(q_n, q_l), 0.0);
    float q_sh = shadows > 0.5 && q_dif > 0.0 ? m3_shadow(q_p + q_n * 1.5 * q_k, q_l, q_tmax * 0.5) : 1.0;
    vec3 q_hh = normalize(q_l + q_v);
    float q_spec = pow(max(dot(q_n, q_hh), 0.0), max(shininess, 1.0)) * specular * 0.01;
    float q_rim = pow(1.0 - max(dot(q_n, q_v), 0.0), 3.0) * rim * 0.01;
    float q_ao = aoAmount > 0.0 ? mix(1.0, m3_ao(q_p, q_n), aoAmount * 0.01) : 1.0;
    vec3 q_col = q_alb * (ambient * 0.01 * ambientColor.rgb * q_ao + lightColor.rgb * lightIntensity * 0.01 * q_dif * q_sh)
               + lightColor.rgb * q_spec * q_sh + rimColor.rgb * q_rim;
    return vec4(q_col, 1.0) * q_alpha;
}
vec4 aurea_main(vec2 uv) {
    m3_c = aurea.layer.xy * 0.5;
    m3_L = m3_lip();
    vec2 q_q = px_px(uv);
    vec2 q_dx = dFdx(q_q), q_dy = dFdy(q_q);
    int q_ss = quality > 0.5 ? 2 : 1;
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 2; ++q_j) for (int q_i = 0; q_i < 2; ++q_i) {
        if (q_i >= q_ss || q_j >= q_ss) continue;
        vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_ss) - 0.5;
        q_acc += m3_trace(q_q + q_dx * q_o.x + q_dy * q_o.y);
    }
    vec4 q_out = q_acc / float(q_ss * q_ss);
    if (composite3 > 0.5) {
        vec4 q_src = texture(aurea_source, uv);
        // 1: the layer stays visible outside the path only (the shape is lifted out of it); 2: the whole layer
        float q_keep = composite3 > 1.5 ? 1.0 : step(0.0, texture(m3sd, uv).r);
        q_out = q_out + q_src * q_keep * (1.0 - q_out.a);
    }
    return q_out;
}
"""


def _star_path(n=5, r0=0.46, r1=0.21):
    path = []
    for i in range(2 * n):
        a = math.pi * i / n - math.pi / 2
        r = r0 if i % 2 == 0 else r1
        path.append(((round(0.5 + r * math.cos(a) * 0.5625, 4), round(0.5 + r * math.sin(a), 4)), (0, 0), (0, 0)))
    return path


def mask_3d_warper():
    g = G()
    g.add(M3_SD, "m3sd", 0.5)
    g.final(M3_FINAL, inputs=["m3sd"])
    params = [
        F("depth", "Extrusion Depth", 160, 0, 10000),
        F("bevel", "Bevel", 14, 0, 2000),
        F("inflate", "Inflate", 0, -2000, 2000),
        F("inflateWidth", "Inflate Width", 200, 1, 5000),
        F("terrain", "Terrain From Layer Luma", 0, -2000, 2000),
        A("bend", "Bend", 0, -720, 720),
        A("twist", "Twist", 0, -1440, 1440),
        F("taper", "Taper %", 100, 0, 400),
        F("waveAmp", "Wave Amplitude", 0, -2000, 2000),
        F("waveLength", "Wave Length", 400, 2, 10000),
        A("wavePhase", "Wave Phase", 0),
        F("noiseAmp", "Noise Amount", 0, 0, 1000),
        F("noiseScale", "Noise Scale", 160, 1, 10000),
        F("noiseEvolve", "Noise Evolution", 0, -1000, 1000),
        A("orbitX", "Rotation X", 25, -360, 360),
        A("orbitY", "Rotation Y", -30, -360, 360),
        A("orbitZ", "Rotation Z", 0, -360, 360),
        F("fov", "Field of View", 40, 5, 150),
        F("camDist", "Camera Distance %", 100, 10, 1000),
        F("offsetX", "Offset X", 0, -10000, 10000),
        F("offsetY", "Offset Y", 0, -10000, 10000),
        E("sideMode", "Sides", ["Color", "Layer Edge", "Darkened Layer"], 1),
        C("sideColor", "Side Color", "#8A8F99"),
        B("backFace", "Back Face Color", False),
        C("backColor", "Back Color", "#444444"),
        B("transparentFaces", "Transparent Where the Layer Is", True),
        F("fillHoles", "Fill Holes", 0, 0, 1),
        A("lightAz", "Light Direction", -40),
        A("lightEl", "Light Height", 35, -90, 90),
        C("lightColor", "Light Color", "#FFFFFF"),
        F("lightIntensity", "Light Intensity %", 110, 0, 1000),
        C("ambientColor", "Ambient Color", "#B8C8FF"),
        F("ambient", "Ambient %", 55, 0, 400),
        F("specular", "Specular %", 40, 0, 400),
        F("shininess", "Shininess", 40, 1, 1000),
        F("rim", "Rim Light %", 15, 0, 400),
        C("rimColor", "Rim Color", "#9FD4FF"),
        B("shadows", "Self Shadows", True),
        F("shadowSoft", "Shadow Softness", 12, 0.5, 64),
        F("aoAmount", "Ambient Occlusion %", 50, 0, 100),
        I("marchSteps", "Ray March Steps", 96, 16, 160),
        F("stepScale", "Step Scale", 0.8, 0.2, 1.0),
        E("quality", "Antialiasing", ["Off", "4x"], 0),
        E("composite3", "Composite", ["3D Only", "Over Layer Outside the Path", "Over Layer"], 0),
        I("maskIndex", "Mask Number (script)", 1, 1, 32),
        I("bakeStep", "Bake Every (frames)", 1, 1, 10),
        B("maskToNone", "Set Mask Mode to None", True),
        show_data_param(),
    ] + mask_params("p", MB_N, "Path", _star_path())
    for p in params:
        if p["id"] == "pClosed":
            p["default"] = True
        if p["id"] == "pCount":
            p["default"] = 10
    presets = [
        {"name": "Extruded Star", "set": {}},
        {"name": "Inflated Balloon", "set": {"depth": 20, "bevel": 4, "inflate": 220, "inflateWidth": 220, "orbitX": 15, "orbitY": -35}},
        {"name": "Twisted", "set": {"twist": 90, "depth": 120, "orbitX": 10, "orbitY": -50}},
        {"name": "Bent Card", "set": {"bend": 200, "depth": 20, "bevel": 4, "orbitY": -60, "orbitX": 15}},
        {"name": "Wavy Flag", "set": {"waveAmp": 90, "waveLength": 380, "depth": 16, "bevel": 3, "orbitY": -25}},
        {"name": "Melted Noise", "set": {"noiseAmp": 30, "noiseScale": 120, "inflate": 60, "orbitX": 30, "orbitY": 20, "sideMode": 0}},
    ]
    script = _js_header("BX Mask 3D Warper", "mask-3d-warper") + MB_JS
    ui = {"actions": [
        {"id": "m3Load", "title": "Mask 3D Warper: Load Mask", "placement": "layer.menu", "call": "mbLoadMask"},
        {"id": "m3LoadBar", "title": "Mask 3D Warper: Load Mask", "placement": "layer.toolbar", "icon": "cube", "call": "mbLoadMask"},
    ]}
    return fx("mask-3d-warper", "BX Mask 3D Warper", "Mask 3D Warper", "Perspective",
              "Turns a closed path (a mask baked into the effect) into a 3D solid: extrusion depth, bevel, inflate"
              " and terrain from the layer's luma; distorters bend, twist, taper, wave and noise; ray marched with the"
              " layer on the faces (sides coloured, from the layer edge or darkened), key light with direction,"
              " colour and intensity, ambient, specular, rim, soft self shadows and ambient occlusion, an orbit"
              " camera with field of view and distance, antialiasing, composite over the layer.",
              params, g.passes, presets=presets, margin=600, script=script, ui=ui, texture_params=True)


EFFECTS.append(mask_3d_warper())
