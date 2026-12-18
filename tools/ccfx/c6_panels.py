"""Panels of the shape and generator tools: Cut'n'Pack (cut a layer into pieces by its masks or by grid, strips,
bricks, shatter or radial slices; pack them under a null; randomize and fly them in or out), Flex (row, column,
grid and wrap layouts with six scaling methods and animated relayout), Keystone (keyframe stagger, key value
maths, layer sorting, property links), Motion Path Pro (layers along a mask path: animate, train spacing,
auto orient, loop, distribute), GridTrend (media grids with gaps, centre slot, crop masks, strokes, background,
shuffle and staggered entrance) and keyboardFX Typing (text to key presses baked on the keyboardFX effect, with a
synced typewriter text layer).

Not available in AUREA's script API and replaced: precompose (Cut'n'Pack packs pieces under a parent null instead).
"""
import json
from ws_common import WF_JS, controls
from an_panels import AN_JS, panel_fx, std_actions
from c6_fx2 import kb_char_map, KB_KEYS

EFFECTS = []

C6_JS = r"""
// ---- shared geometry for the shape tools ----
function c6Poly(l) { return l.map(function (p) { return [p[0], p[1]]; }); }
// keep the part of polygon P where dot(p - m, n) <= 0
function c6Clip(P, m, n) {
    var out = [];
    for (var i = 0; i < P.length; i++) {
        var a = P[i], b = P[(i + 1) % P.length];
        var da = (a[0] - m[0]) * n[0] + (a[1] - m[1]) * n[1], db = (b[0] - m[0]) * n[0] + (b[1] - m[1]) * n[1];
        if (da <= 0) out.push(a);
        if ((da < 0) !== (db < 0) && Math.abs(da - db) > 1e-9) {
            var u = da / (da - db);
            out.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]);
        }
    }
    return out;
}
function c6Rect(x0, y0, x1, y1) { return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]; }
function c6Centroid(P) {
    var a = 0, cx = 0, cy = 0;
    for (var i = 0; i < P.length; i++) {
        var p = P[i], q = P[(i + 1) % P.length], cr = p[0] * q[1] - q[0] * p[1];
        a += cr; cx += (p[0] + q[0]) * cr; cy += (p[1] + q[1]) * cr;
    }
    if (Math.abs(a) < 1e-9) { var s = [0, 0]; P.forEach(function (p) { s[0] += p[0]; s[1] += p[1]; }); return [s[0] / P.length, s[1] / P.length]; }
    return [cx / (3 * a), cy / (3 * a)];
}
function c6Area(P) { var a = 0; for (var i = 0; i < P.length; i++) { var p = P[i], q = P[(i + 1) % P.length]; a += p[0] * q[1] - q[0] * p[1]; } return Math.abs(a) / 2; }
function c6MaskOf(P) { var z = P.map(function () { return [0, 0]; }); return {vertices: c6Poly(P), inTangents: z, outTangents: z.slice(), closed: true}; }
function c6Ease(i) { return ["linear", "ease", "easeIn", "easeOut"][i] || "ease"; }
// two key animation with an interpolation type on both keys
function c6Key2(p, t0, v0, t1, v1, ease) {
    p.setValueAtTime(t0, v0); p.setValueAtTime(t1, v1);
    var k0 = p.nearestKeyIndex(t0), k1 = p.nearestKeyIndex(t1);
    try { p.setInterpolationTypeAtKey(k0, ease); p.setInterpolationTypeAtKey(k1, ease); } catch (err) { }
}
function c6Hyp(x, y) { return Math.sqrt(x * x + y * y); }
function c6Find(id) { var all = wfLayers(); for (var i = 0; i < all.length; i++) if (all[i].id === id) return all[i]; return null; }
"""

# ======================================================================================================= Cut'n'Pack
CP_JS = r"""
// ---- Cut'n'Pack ----
function cpPieces(w, h) {
    var mode = Number(ui.get("cpMode")), gap = Math.max(0, Number(ui.get("cpGap")) || 0), r = wfRand(Number(ui.get("cpSeed")) || 1);
    var cols = Math.max(1, Math.round(Number(ui.get("cpCols")))), rows = Math.max(1, Math.round(Number(ui.get("cpRows"))));
    var out = [], g2 = gap / 2, i, j;
    if (mode === 0 || mode === 3) {                       // grid, bricks
        var cw = w / cols, ch = h / rows;
        for (j = 0; j < rows; j++) {
            var off = mode === 3 && j % 2 === 1 ? cw / 2 : 0;
            for (i = -1; i < cols + 1; i++) {
                var x0 = Math.max(0, i * cw + off), x1 = Math.min(w, (i + 1) * cw + off);
                if (x1 - x0 < 1) continue;
                if (mode === 0 && (i < 0 || i >= cols)) continue;
                out.push(c6Rect(x0 + g2, j * ch + g2, x1 - g2, (j + 1) * ch - g2));
            }
        }
    } else if (mode === 1 || mode === 2) {                // strips
        var n = mode === 1 ? rows : cols;
        for (i = 0; i < n; i++) {
            out.push(mode === 1 ? c6Rect(0, i * h / n + g2, w, (i + 1) * h / n - g2) : c6Rect(i * w / n + g2, 0, (i + 1) * w / n - g2, h));
        }
    } else if (mode === 4) {                              // shatter (voronoi cells)
        var cnt = Math.max(2, Math.min(200, Math.round(Number(ui.get("cpCount"))))), seeds = [];
        for (i = 0; i < cnt; i++) seeds.push([r() * w, r() * h]);
        for (i = 0; i < cnt; i++) {
            var P = c6Rect(0, 0, w, h);
            for (j = 0; j < cnt && P.length; j++) {
                if (i === j) continue;
                var d = [seeds[j][0] - seeds[i][0], seeds[j][1] - seeds[i][1]], L = Math.sqrt(d[0] * d[0] + d[1] * d[1]) || 1;
                var nn = [d[0] / L, d[1] / L];
                var m = [(seeds[i][0] + seeds[j][0]) / 2 - nn[0] * g2, (seeds[i][1] + seeds[j][1]) / 2 - nn[1] * g2];
                P = c6Clip(P, m, nn);
            }
            if (P.length >= 3) out.push(P);
        }
    } else {                                              // radial slices
        var sl = Math.max(3, Math.min(120, Math.round(Number(ui.get("cpCount"))))), cx = w * Number(ui.get("cpCX")) / 100, cy = h * Number(ui.get("cpCY")) / 100;
        var a0 = Number(ui.get("cpAngle")) * Math.PI / 180, jit = Number(ui.get("cpJitter")) / 100;
        var ang = [];
        for (i = 0; i < sl; i++) ang.push(a0 + (i + (i > 0 ? (r() - 0.5) * jit : 0)) * 2 * Math.PI / sl);
        for (i = 0; i < sl; i++) {
            var A0 = ang[i], A1 = i + 1 < sl ? ang[i + 1] : ang[0] + 2 * Math.PI;
            var Q = c6Rect(0, 0, w, h);
            // left of ray A0 (shifted by half the gap) and right of ray A1
            var n0 = [Math.sin(A0), -Math.cos(A0)], n1 = [-Math.sin(A1), Math.cos(A1)];
            Q = c6Clip(Q, [cx - n0[0] * g2, cy - n0[1] * g2], n0);
            Q = c6Clip(Q, [cx - n1[0] * g2, cy - n1[1] * g2], n1);
            if (Q.length >= 3) out.push(Q);
        }
    }
    return out.filter(function (P) { return P.length >= 3 && c6Area(P) > 4; });
}
function cpMakePiece(src, P, name, keepMasks) {
    var d = src.duplicate();
    d.name = name;
    if (!keepMasks) bxMasks(d).forEach(function (m) { m.remove(); });
    var m = d.addMask(c6MaskOf(P));
    if (keepMasks && bxMasks(d).length > 1) { try { m.mode = "intersect"; } catch (err) { } }
    if (ui.get("cpCenterAnchor")) wfSetAnchor(d, c6Centroid(P), true);
    d.selected = false;
    return d;
}
function cpAfter(src, pieces, label) {
    var c = wfComp();
    if (ui.get("cpNull")) {
        var t = c.time, n = c.layers.addNull(false);
        n.name = src.name + " Pieces";
        var a = wfAnchorComp(src, t);
        wfSet(n.position, [a[0], a[1]]);
        pieces.forEach(function (p) {
            var keep = wfAnchorComp(p, t);
            p.parent = n;
            var np = wfCompToParent(p, keep, t), pos = wfTProp(p, "position"), cur = wfGet(pos), v = cur.slice();
            v[0] = np[0]; v[1] = np[1];
            if (wfKeys(pos) === 0) pos.setValue(v); else wfOffsetProp(pos, [np[0] - Number(cur[0]), np[1] - Number(cur[1])]);
        });
        n.moveTo(Math.min.apply(null, pieces.map(function (p) { return p.index; })));
        pieces.push(n);
    }
    if (ui.get("cpHide")) src.enabled = false;
    var hist = storage.get("cp.hist", []);
    hist.push({src: src.id, ids: pieces.map(function (p) { return p.id; }), hid: !!ui.get("cpHide")});
    storage.set("cp.hist", hist.slice(-20));
    pieces.forEach(function (p) { p.selected = true; });
    src.selected = false;
    wfMsg(label + ": " + pieces.length + " layers.");
    return pieces;
}
function cpCutMasks() {
    var src = wfSel(1)[0], ms = bxMasks(src);
    if (ms.length === 0) throw new Error("The layer has no masks. Draw a mask for every piece first.");
    var t = wfComp().time, out = [];
    ms.forEach(function (m, i) {
        var d = src.duplicate();
        d.name = src.name + " - " + (m.name || ("Piece " + (i + 1)));
        var dm = bxMasks(d);
        for (var k = dm.length - 1; k >= 0; k--) if (k !== i) dm[k].remove();
        var one = bxMasks(d)[0];
        if (one) { try { one.mode = "add"; one.inverted = false; } catch (err) { } }
        if (ui.get("cpCenterAnchor")) {
            var pts = bxFlatten(bxMaskPathAt(m, t), 8);
            if (pts.length >= 3) wfSetAnchor(d, c6Centroid(pts), true);
        }
        d.selected = false;
        out.push(d);
    });
    return cpAfter(src, out, "Cut by masks");
}
function cpCut() {
    var src = wfSel(1)[0], sz = bxLayerSize(src);
    var P = cpPieces(sz[0], sz[1]);
    if (P.length === 0) throw new Error("No pieces: lower the gap or raise the counts.");
    if (P.length > 300) throw new Error(P.length + " pieces is too many; stay at 300 or fewer.");
    var keep = !!ui.get("cpKeepMasks"), out = [];
    ui.progress(0, "Cutting");
    P.forEach(function (poly, i) { out.push(cpMakePiece(src, poly, src.name + " " + (i + 1), keep)); if (i % 10 === 0) ui.progress(i / P.length, "Cutting"); });
    ui.progress(null);
    return cpAfter(src, out, "Cut");
}
function cpTargets() {
    return wfSel(1).filter(function (l) { return l.type !== "null"; });
}
function cpRandomize() {
    var ls = cpTargets(), r = wfRand(Number(ui.get("cpSeed")) * 7 + 3);
    var o0 = Number(ui.get("cpOpMin")), o1 = Number(ui.get("cpOpMax")), s0 = Number(ui.get("cpScMin")), s1 = Number(ui.get("cpScMax"));
    var rot = Number(ui.get("cpRot")), off = Number(ui.get("cpOff")), col = !!ui.get("cpColor");
    var ca = wfHexToRgb(ui.get("cpCol1")), cb = wfHexToRgb(ui.get("cpCol2"));
    ls.forEach(function (l) {
        if (o1 > o0 || o0 !== 100) wfSet(l.opacity, o0 + (o1 - o0) * r());
        if (s1 !== 100 || s0 !== 100) { var k = s0 + (s1 - s0) * r(), sc = wfGet(l.scale).slice(); sc[0] = k; sc[1] = k; wfSet(l.scale, sc); }
        if (rot) wfSet(l.rotation, Number(wfGet(l.rotation)) + (r() * 2 - 1) * rot);
        if (off) wfMoveBy(l, [(r() * 2 - 1) * off, (r() * 2 - 1) * off]);
        if (col) { var u = r(); try { l.fillColor = [ca[0] + (cb[0] - ca[0]) * u, ca[1] + (cb[1] - ca[1]) * u, ca[2] + (cb[2] - ca[2]) * u]; } catch (err) { } }
    });
    wfMsg("Randomized " + ls.length + " layers.");
    return ls.length;
}
function cpAnimate() {
    var c = wfComp(), ls = cpTargets(), t0 = c.time, dur = Math.max(wfFrame(), Number(ui.get("cpDur"))), stg = Number(ui.get("cpStagger")) * wfFrame();
    var inMode = Number(ui.get("cpDir")) === 0, dist = Number(ui.get("cpDist")), spin = Number(ui.get("cpSpin")), fade = !!ui.get("cpFade");
    var ease = c6Ease(Number(ui.get("cpEase"))), order = Number(ui.get("cpOrder")), r = wfRand(Number(ui.get("cpSeed")) * 13 + 1);
    var cs = ls.map(function (l) { return wfAnchorComp(l, t0); });
    var ctr = [0, 0]; cs.forEach(function (p) { ctr[0] += p[0] / cs.length; ctr[1] += p[1] / cs.length; });
    var key = ls.map(function (l, i) {
        var d = Math.sqrt(Math.pow(cs[i][0] - ctr[0], 2) + Math.pow(cs[i][1] - ctr[1], 2));
        return order === 0 ? d : (order === 1 ? -d : (order === 2 ? r() : cs[i][0]));
    });
    var idx = ls.map(function (l, i) { return i; }).sort(function (a, b) { return key[a] - key[b]; });
    idx.forEach(function (i, rank) {
        var l = ls[i], ta = t0 + rank * stg, tb = ta + dur;
        var dv = [cs[i][0] - ctr[0], cs[i][1] - ctr[1]], L = Math.sqrt(dv[0] * dv[0] + dv[1] * dv[1]);
        if (L < 1) { var a = r() * 2 * Math.PI; dv = [Math.cos(a), Math.sin(a)]; L = 1; }
        var jit = 0.6 + 0.8 * r();
        var dd = [dv[0] / L * dist * jit, dv[1] / L * dist * jit];
        var pos = wfTProp(l, "position"), p0 = wfGet(pos).slice(), far = p0.slice();
        var pp = wfParent(l) ? wfCompToParent(l, [cs[i][0] + dd[0], cs[i][1] + dd[1]], t0) : [p0[0] + dd[0], p0[1] + dd[1]];
        far[0] = pp[0]; far[1] = pp[1];
        var rz = Number(wfGet(l.rotation)), rs = (r() * 2 - 1) * spin;
        if (inMode) { c6Key2(pos, ta, far, tb, p0, ease); if (spin) c6Key2(l.rotation, ta, rz + rs, tb, rz, ease); if (fade) c6Key2(l.opacity, ta, 0, tb, Number(wfGet(l.opacity)), ease); }
        else { c6Key2(pos, ta, p0, tb, far, ease); if (spin) c6Key2(l.rotation, ta, rz, tb, rz + rs, ease); if (fade) c6Key2(l.opacity, ta, Number(wfGet(l.opacity)), tb, 0, ease); }
    });
    wfMsg((inMode ? "Fly in" : "Fly out") + " on " + ls.length + " pieces.");
    return ls.length;
}
function cpUndo() {
    var hist = storage.get("cp.hist", []);
    if (!hist.length) throw new Error("Nothing to undo.");
    var h = hist.pop(), n = 0;
    h.ids.forEach(function (id) { var l = c6Find(id); if (l) { l.remove(); n++; } });
    var s = c6Find(h.src);
    if (s && h.hid) s.enabled = true;
    storage.set("cp.hist", hist);
    wfMsg("Removed " + n + " layers of the last cut.");
    return n;
}
"""


def cutnpack():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, T, SL, RU, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "T", "SL", "RU", "CO"))
    cut = [CH("cpMode", "Cut Into", ["Grid", "Horizontal Strips", "Vertical Strips", "Bricks", "Shatter (random cells)", "Radial Slices"], 0),
           ROW("cpR1", RU("cpCols", "Columns", 4, "", 1), RU("cpRows", "Rows", 3, "", 1)),
           ROW("cpR2", RU("cpCount", "Cells / Slices", 12, "", 1), RU("cpSeed", "Seed", 1, "", 1)),
           ROW("cpR3", RU("cpCX", "Slice Center X", 50, "%"), RU("cpCY", "Slice Center Y", 50, "%")),
           ROW("cpR4", RU("cpAngle", "Slice Angle", 0, "°"), RU("cpJitter", "Slice Jitter", 30, "%")),
           RU("cpGap", "Gap Between Pieces", 0, "px"),
           TG("cpCenterAnchor", "Anchor At Each Piece's Center", True), TG("cpKeepMasks", "Keep The Layer's Own Masks", False),
           TG("cpNull", "Pack Under A Null", True), TG("cpHide", "Hide The Original", True),
           ROW("cpR5", BT("cpCutB", "Cut", "cpCut", "primary"), BT("cpMaskB", "Cut By Masks", "cpCutMasks")),
           BT("cpUndoB", "Undo Last Cut", "cpUndo"),
           LB("cpL1", "Cut By Masks makes one layer per mask of the selected layer. AUREA scripts cannot precompose, so the pieces are packed under a parent null.")]
    rnd = [ROW("cpR6", RU("cpOpMin", "Opacity Min", 100, "%"), RU("cpOpMax", "Opacity Max", 100, "%")),
           ROW("cpR7", RU("cpScMin", "Scale Min", 100, "%"), RU("cpScMax", "Scale Max", 100, "%")),
           ROW("cpR8", RU("cpRot", "Rotation ±", 0, "°"), RU("cpOff", "Offset ±", 0, "px")),
           TG("cpColor", "Random Fill Color (shapes, text)", False), ROW("cpR9", CO("cpCol1", "From", "#FF3366"), CO("cpCol2", "To", "#33CCFF")),
           BT("cpRndB", "Randomize Selected", "cpRandomize")]
    anim = [CH("cpDir", "Animation", ["Fly In (assemble)", "Fly Out (explode)"], 0),
            CH("cpOrder", "Order", ["Center Out", "Edges In", "Random", "Left To Right"], 0),
            ROW("cpR10", RU("cpDur", "Duration", 0.8, "s"), RU("cpStagger", "Stagger", 1, "frames")),
            ROW("cpR11", RU("cpDist", "Distance", 600, "px"), RU("cpSpin", "Spin ±", 90, "°")),
            ROW("cpR12", TG("cpFade", "Fade", True), CH("cpEase", "Easing", ["Linear", "Ease", "Ease In", "Ease Out"], 3)),
            BT("cpAnimB", "Animate Selected Pieces", "cpAnimate", "primary")]
    panels = [{"id": "cpMain", "title": "Cut'n'Pack", "icon": "grid", "placement": ["editor.panel"],
               "controls": [SEC("cpS1", "Cut", *cut), SEC("cpS2", "Randomize", *rnd, collapsed=True), SEC("cpS3", "Animate", *anim, collapsed=True)]}]
    return panel_fx("cutnpack", "Cut'n'Pack", "Cut'n'Pack",
                    "Cuts the selected layer into pieces: one per mask, or a grid, strips, bricks, shatter cells or"
                    " radial slices with a gap, each piece a copy of the layer with its own mask and centred anchor;"
                    " packs them under a parent null (AUREA scripts cannot precompose) and hides the original;"
                    " randomizes opacity, scale, rotation, offset and fill colour; flies pieces in or out from the"
                    " centre, edges, randomly or left to right with stagger, spin and fade; undo.",
                    WF_JS + AN_JS + C6_JS + CP_JS, panels, std_actions("cp", "Cut'n'Pack", "cpMain", "grid"),
                    permissions={})


EFFECTS.append(cutnpack())

# ============================================================================================================= Flex
FX_JS = r"""
// ---- Flex ----
function flOrder(ls) {
    var o = Number(ui.get("flOrder")), t = wfComp().time;
    ls = wfSortByIndex(ls);
    if (o === 1) ls.reverse();
    if (o === 2) ls.sort(function (a, b) { return wfAnchorComp(a, t)[0] - wfAnchorComp(b, t)[0]; });
    if (o === 3) ls.sort(function (a, b) { return wfAnchorComp(a, t)[1] - wfAnchorComp(b, t)[1]; });
    if (o === 4) ls.sort(function (a, b) { return String(a.name).localeCompare(String(b.name)); });
    return ls;
}
// target box (comp px) of every layer; returns [{l, x0, y0, x1, y1}]
function flPlan(ls, boxes) {
    var c = wfComp(), mode = Number(ui.get("flLayout")), gap = Number(ui.get("flGap")) || 0, gapY = ui.get("flSameGap") ? gap : Number(ui.get("flGapY")) || 0;
    var scaling = Number(ui.get("flScale")), cellW = Number(ui.get("flCellW")), cellH = Number(ui.get("flCellH"));
    var cols = Math.max(1, Math.round(Number(ui.get("flCols")))), wrapW = Number(ui.get("flWrap")) || c.width;
    var sizes = boxes.map(function (b) { return [b.x1 - b.x0, b.y1 - b.y0]; });
    var refH = Math.max.apply(null, sizes.map(function (s) { return s[1]; })), refW = Math.max.apply(null, sizes.map(function (s) { return s[0]; }));
    if (Number(ui.get("flRefSize")) === 1) { refH = sizes[0][1]; refW = sizes[0][0]; }
    var cw = cellW > 0 ? cellW : refW, ch = cellH > 0 ? cellH : refH;
    // scaled sizes: 0 none, 1 same height, 2 same width, 3 contain in cell, 4 cover cell (cropped), 5 stretch to cell
    var sc = sizes.map(function (s) {
        var w = Math.max(s[0], 1e-3), h = Math.max(s[1], 1e-3);
        if (scaling === 1) return [refH / h, refH / h];
        if (scaling === 2) return [refW / w, refW / w];
        if (scaling === 3) { var k = Math.min(cw / w, ch / h); return [k, k]; }
        if (scaling === 4) { var k2 = Math.max(cw / w, ch / h); return [k2, k2]; }
        if (scaling === 5) return [cw / w, ch / h];
        return [1, 1];
    });
    var dims = sizes.map(function (s, i) { return scaling >= 3 ? [cw, ch] : [s[0] * sc[i][0], s[1] * sc[i][1]]; });
    var slots = [];
    var align = Number(ui.get("flAlign"));
    var place = function (i, x, y, lw, lh) { slots[i] = {x: x, y: y, w: lw, h: lh}; };
    if (mode === 0 || mode === 1) {
        var along = mode === 0 ? 0 : 1, cross = 1 - along, pos = 0;
        var crossMax = Math.max.apply(null, dims.map(function (d) { return d[cross]; }));
        dims.forEach(function (d, i) {
            var cpos = align === 0 ? 0 : (align === 1 ? (crossMax - d[cross]) / 2 : crossMax - d[cross]);
            if (along === 0) place(i, pos, cpos, d[0], d[1]); else place(i, cpos, pos, d[0], d[1]);
            pos += d[along] + (along === 0 ? gap : gapY);
        });
    } else if (mode === 2) {
        var colW = [], rowH = [];
        dims.forEach(function (d, i) { var cI = i % cols, rI = Math.floor(i / cols); colW[cI] = Math.max(colW[cI] || 0, d[0]); rowH[rI] = Math.max(rowH[rI] || 0, d[1]); });
        if (ui.get("flUniform")) { var mw = Math.max.apply(null, colW), mh = Math.max.apply(null, rowH); colW = colW.map(function () { return mw; }); rowH = rowH.map(function () { return mh; }); }
        dims.forEach(function (d, i) {
            var cI = i % cols, rI = Math.floor(i / cols), x = 0, y = 0;
            for (var a = 0; a < cI; a++) x += colW[a] + gap;
            for (var b = 0; b < rI; b++) y += rowH[b] + gapY;
            var ox = align === 0 ? 0 : (align === 1 ? (colW[cI] - d[0]) / 2 : colW[cI] - d[0]), oy = align === 0 ? 0 : (align === 1 ? (rowH[rI] - d[1]) / 2 : rowH[rI] - d[1]);
            place(i, x + ox, y + oy, d[0], d[1]);
        });
    } else {
        var x = 0, y = 0, lineH = 0, line = [];
        var flush = function () {
            var used = line.length ? slots[line[line.length - 1]].x + slots[line[line.length - 1]].w : 0;
            var shift = align === 0 ? 0 : (align === 1 ? (wrapW - used) / 2 : wrapW - used);
            line.forEach(function (k) { slots[k].x += shift; slots[k].y += (lineH - slots[k].h) / 2; });
            line = [];
        };
        dims.forEach(function (d, i) {
            if (x > 0 && x + d[0] > wrapW + 1e-6) { flush(); x = 0; y += lineH + gapY; lineH = 0; }
            place(i, x, y, d[0], d[1]); line.push(i); x += d[0] + gap; lineH = Math.max(lineH, d[1]);
        });
        flush();
    }
    // block origin
    var u = {x0: 1e18, y0: 1e18, x1: -1e18, y1: -1e18};
    slots.forEach(function (s) { u.x0 = Math.min(u.x0, s.x); u.y0 = Math.min(u.y0, s.y); u.x1 = Math.max(u.x1, s.x + s.w); u.y1 = Math.max(u.y1, s.y + s.h); });
    var anchorMode = Number(ui.get("flAnchor")), cx, cy;
    if (anchorMode === 0) { var cur = wfUnion(boxes); cx = (cur.x0 + cur.x1) / 2; cy = (cur.y0 + cur.y1) / 2; }
    else if (anchorMode === 1) { cx = c.width / 2; cy = c.height / 2; }
    else { cx = (boxes[0].x0 + boxes[0].x1) / 2 + (u.x1 - u.x0) / 2 - (slots[0].x - u.x0) - slots[0].w / 2; cy = (boxes[0].y0 + boxes[0].y1) / 2 + (u.y1 - u.y0) / 2 - (slots[0].y - u.y0) - slots[0].h / 2; }
    var ox0 = cx - (u.x1 - u.x0) / 2 - u.x0, oy0 = cy - (u.y1 - u.y0) / 2 - u.y0;
    return slots.map(function (s, i) { return {x0: s.x + ox0, y0: s.y + oy0, x1: s.x + ox0 + s.w, y1: s.y + oy0 + s.h, k: sc[i], cover: scaling === 4}; });
}
function flApply(animated) {
    var c = wfComp(), t = c.time, ls = flOrder(wfSel(2, "at least 2 layers")), mm = Number(ui.get("flMeasure"));
    var boxes = ls.map(function (l) { return wfBounds(l, mm); });
    var plan = flPlan(ls, boxes);
    var dur = Math.max(wfFrame(), Number(ui.get("flDur"))), ease = c6Ease(Number(ui.get("flEase")));
    ls.forEach(function (l, i) {
        var p = plan[i], sc = wfTProp(l, "scale"), pos = wfTProp(l, "position");
        var s0 = wfGet(sc).slice(), p0 = wfGet(pos).slice();
        var s1 = s0.slice(); s1[0] = Number(s0[0]) * p.k[0]; s1[1] = Number(s0[1]) * p.k[1];
        // centre after scaling about the anchor: move so the scaled box centre lands on the slot centre
        var b = boxes[i], a = wfAnchorComp(l, t);
        var bc = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
        var nc = [a[0] + (bc[0] - a[0]) * p.k[0], a[1] + (bc[1] - a[1]) * p.k[1]];
        var tc = [(p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2];
        var na = [a[0] + tc[0] - nc[0], a[1] + tc[1] - nc[1]];
        var pp = wfCompToParent(l, na, t), p1 = p0.slice(); p1[0] = pp[0]; p1[1] = pp[1];
        if (animated) {
            c6Key2(pos, t, p0, t + dur + i * Number(ui.get("flStagger")) * wfFrame(), p1, ease);
            if (p.k[0] !== 1 || p.k[1] !== 1) c6Key2(sc, t, s0, t + dur + i * Number(ui.get("flStagger")) * wfFrame(), s1, ease);
        } else { wfSet(pos, p1); if (p.k[0] !== 1 || p.k[1] !== 1) wfSet(sc, s1); }
        if (p.cover) {
            // crop to the cell with a mask in the layer's own space (unrotated layers)
            bxMasks(l).forEach(function (m) { if (m.name === "Flex Crop") m.remove(); });
            var q = [[p.x0, p.y0], [p.x1, p.y0], [p.x1, p.y1], [p.x0, p.y1]].map(function (v) {
                var dv = [v[0] - na[0], v[1] - na[1]], ap = wfGet(wfTProp(l, "anchorPoint"));
                return [Number(ap[0]) + dv[0] / (Number(s1[0]) / 100), Number(ap[1]) + dv[1] / (Number(s1[1]) / 100)];
            });
            var mk = l.addMask(c6MaskOf(q)); try { mk.name = "Flex Crop"; } catch (err) { }
        }
    });
    storage.set("fl.last", ls.map(function (l) { return l.id; }));
    wfMsg("Laid out " + ls.length + " layers.");
    return ls.length;
}
function flLayout() { return flApply(false); }
function flAnimate() { return flApply(true); }
function flRelayout() {
    var ids = storage.get("fl.last", []), all = ids.map(c6Find).filter(function (l) { return !!l; });
    if (all.length < 2) throw new Error("No previous layout found: select layers and press Lay Out.");
    wfLayers().forEach(function (l) { l.selected = all.indexOf(l) >= 0; });
    return flApply(!!ui.get("flRelayAnim"));
}
"""


def flex():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU"))
    lay = [CH("flLayout", "Layout", ["Row", "Column", "Grid", "Wrap (flow)"], 0),
           CH("flOrder", "Order", ["Layer Order", "Reverse Layer Order", "Left To Right", "Top To Bottom", "By Name"], 0),
           ROW("flR1", RU("flGap", "Gap", 40, "px"), RU("flGapY", "Row Gap", 40, "px")), TG("flSameGap", "Same Gap Both Ways", True),
           ROW("flR2", RU("flCols", "Grid Columns", 3, "", 1), RU("flWrap", "Wrap Width", 1600, "px")),
           TG("flUniform", "Uniform Grid Cells", True),
           CH("flAlign", "Align", ["Start", "Center", "End"], 1),
           CH("flAnchor", "Place Around", ["Current Center", "Composition Center", "First Layer"], 0),
           CH("flMeasure", "Measure", ["Automatic (layer size, else rendered pixels)", "Rendered Pixels", "Layer Size Only"], 0)]
    scl = [CH("flScale", "Scaling", ["None", "Same Height", "Same Width", "Contain In Cell", "Cover Cell (cropped)", "Stretch To Cell"], 0),
           CH("flRefSize", "Reference Size", ["Largest Layer", "First Layer"], 0),
           ROW("flR3", RU("flCellW", "Cell Width (0 = auto)", 0, "px"), RU("flCellH", "Cell Height (0 = auto)", 0, "px"))]
    act = [ROW("flR4", BT("flLayB", "Lay Out", "flLayout", "primary"), BT("flAniB", "Animate To Layout", "flAnimate")),
           ROW("flR5", RU("flDur", "Duration", 0.6, "s"), RU("flStagger", "Stagger", 0, "frames")),
           CH("flEase", "Easing", ["Linear", "Ease", "Ease In", "Ease Out"], 1),
           BT("flReB", "Relayout Last Group", "flRelayout"), TG("flRelayAnim", "Animate The Relayout", True),
           LB("flL1", "Change a layer (text, size, add or remove) and press Relayout: the group realigns, animated if you want.")]
    panels = [{"id": "flMain", "title": "Flex", "icon": "layers", "placement": ["editor.panel"],
               "controls": [SEC("flS1", "Layout", *lay), SEC("flS2", "Scaling", *scl), SEC("flS3", "Apply", *act)]}]
    return panel_fx("flex", "Flex", "Flex",
                    "Layouts for selected layers: row, column, grid (uniform cells or per row and column) and wrapping"
                    " flow, gaps, alignment, order, placement around the current centre, the composition or the first"
                    " layer; six scaling methods (none, same height, same width, contain, cover with a crop mask,"
                    " stretch); measured by layer size or rendered pixels; apply instantly or animate to the layout"
                    " with stagger and easing; relayout the last group after changes.",
                    WF_JS + AN_JS + C6_JS + FX_JS, panels, std_actions("fl", "Flex", "flMain", "layers"))


EFFECTS.append(flex())

# ========================================================================================================= Keystone
KS_JS = r"""
// ---- Keystone ----
function ksProps(l) {
    var which = Number(ui.get("ksProp"));
    return anProps(l, which, true);
}
function ksOrder(ls) {
    var o = Number(ui.get("ksOrder")), t = wfComp().time, r = wfRand(Number(ui.get("ksSeed")) || 1);
    var s = o === 0 ? ls.slice() : wfSortByIndex(ls);
    if (o === 2) s.reverse();
    if (o === 3) s.sort(function (a, b) { return wfAnchorComp(a, t)[0] - wfAnchorComp(b, t)[0]; });
    if (o === 4) s.sort(function (a, b) { return wfAnchorComp(a, t)[1] - wfAnchorComp(b, t)[1]; });
    if (o === 5) { var f = wfAnchorComp(s[0], t); s.sort(function (a, b) { var p = wfAnchorComp(a, t), q = wfAnchorComp(b, t); return c6Hyp(p[0] - f[0], p[1] - f[1]) - c6Hyp(q[0] - f[0], q[1] - f[1]); }); }
    if (o === 6) { for (var i = s.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var x = s[i]; s[i] = s[j]; s[j] = x; } }
    return s;
}
function ksStagger() {
    var ls = ksOrder(wfSel(2, "at least 2 layers")), fr = wfFrame(), step = Number(ui.get("ksStep")) * fr, curve = Number(ui.get("ksCurve"));
    var moveLayer = !!ui.get("ksMoveLayer"), n = ls.length, moved = 0;
    ls.forEach(function (l, i) {
        var u = n > 1 ? i / (n - 1) : 0;
        var w = curve === 0 ? u : (curve === 1 ? u * u : (curve === 2 ? 1 - (1 - u) * (1 - u) : (u < 0.5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u))));
        var dt = wfRound(w * (n - 1) * step);
        if (Math.abs(dt) < WF_EPS) return;
        if (moveLayer) { wfShiftLayer(l, dt); moved++; return; }
        ksProps(l).forEach(function (p) { if (wfShiftKeys(p, -1e9, dt)) moved++; });
    });
    wfMsg("Staggered " + n + " layers (" + moved + " shifts).");
    return moved;
}
function ksValues() {
    var ls = wfSel(1), op = Number(ui.get("ksOp")), a = Number(ui.get("ksVal")), dec = Math.max(0, Math.round(Number(ui.get("ksDec")))), onlyNow = Number(ui.get("ksKeyScope")) === 1;
    var dim = Number(ui.get("ksDim")), t = wfComp().time, r = wfRand(Number(ui.get("ksSeed")) * 5 + 2), n = 0;
    var f = function (v, i) {
        if (dim > 0 && i !== dim - 1) return v;
        if (op === 0) return v + a;
        if (op === 1) return v * a;
        if (op === 2) return a;
        if (op === 3) { var m = Math.pow(10, dec); return Math.round(v * m) / m; }
        return v + (r() * 2 - 1) * a;
    };
    ls.forEach(function (l) {
        ksProps(l).forEach(function (p) {
            var list = wfKeyList(p), ch = false;
            list.forEach(function (k) {
                if (onlyNow && Math.abs(k.t - t) > wfFrame() / 2) return;
                k.v = Array.isArray(k.v) ? k.v.map(function (x, i) { return f(Number(x), i); }) : f(Number(k.v), 0);
                ch = true; n++;
            });
            if (ch) wfWriteKeys(p, list);
        });
    });
    wfMsg("Changed " + n + " keys.");
    return n;
}
function ksSort() {
    var key = Number(ui.get("ksSortBy"));
    if (key === 5) return wfReverseOrder();
    if (key === 4) return wfShuffle(Number(ui.get("ksSeed")) || 1);
    return wfSortLayers(["name", "x", "y", "in"][key]);
}
var KS_PN = ["position", "scale", "rotation", "opacity", "anchorPoint"];
var KS_PL = ["Position", "Scale", "Rotation", "Opacity", "Anchor Point"];
function ksLink() {
    var ls = wfSel(2, "the leader first, then the followers"), lead = ls[0], pi = Number(ui.get("ksLinkProp")), pn = KS_PN[pi];
    var delay = Number(ui.get("ksDelay")) * wfFrame(), keepOffset = !!ui.get("ksOffset"), t = wfComp().time, bad = 0;
    ls.slice(1).forEach(function (l, i) {
        var p = wfTProp(l, pn), lp = wfTProp(lead, pn);
        if (!p || !lp) return;
        var ref = "thisComp.layer(" + JSON.stringify(lead.name) + ").transform." + pn;
        var off = "";
        if (keepOffset) {
            var v = wfGet(p), lv = wfGet(lp);
            off = Array.isArray(v) ? " + [" + v.map(function (x, k) { return Number(x) - Number(lv[k]); }).join(", ") + "]" : " + " + (Number(v) - Number(lv));
        }
        var d = delay * (i + 1);
        var code = "/*keystone*/" + (d > 0 ? ref + ".valueAtTime(time - " + d.toFixed(4) + ")" : ref) + off;
        if (anTryExpr(p, code)) bad++;
    });
    wfMsg(bad ? "Linked with " + bad + " refusals (the expression did not evaluate)." : "Linked " + (ls.length - 1) + " layers to " + lead.name + ".");
    return ls.length - 1 - bad;
}
function ksUnlink() {
    var ls = wfSel(1), bake = !!ui.get("ksBake"), c = wfComp(), n = 0;
    ls.forEach(function (l) {
        KS_PN.forEach(function (pn) {
            var p = wfTProp(l, pn);
            if (!p || !p.expression || String(p.expression).indexOf("/*keystone*/") !== 0) return;
            if (bake) {
                var t0 = Math.max(0, l.inPoint), t1 = Math.min(c.duration, l.outPoint), fr = wfFrame(), vs = [], ts = [];
                for (var t = t0; t <= t1 + 1e-6; t += fr) { ts.push(t); vs.push(p.valueAtTime(t)); }
                p.expression = "";
                while (wfKeys(p) > 0) p.removeKey(wfKeys(p));
                if (p.setValuesAtTimes) p.setValuesAtTimes(ts, vs); else ts.forEach(function (tt, k) { p.setValueAtTime(tt, vs[k]); });
            } else p.expression = "";
            n++;
        });
    });
    wfMsg((bake ? "Baked " : "Unlinked ") + n + " properties.");
    return n;
}
"""


def keystone():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU"))
    props = ["All Animated Properties", "Position", "Scale", "Rotation", "Opacity", "Anchor Point", "Effect Properties"]
    stg = [CH("ksProp", "Keys Of", props, 0),
           CH("ksOrder", "Order", ["Selection Order", "Layer Order", "Reverse Layer Order", "Left To Right", "Top To Bottom",
                                   "Distance From First", "Random"], 0),
           ROW("ksR1", RU("ksStep", "Offset Per Layer", 2, "frames"), RU("ksSeed", "Seed", 1, "", 1)),
           CH("ksCurve", "Offset Curve", ["Linear", "Ease In", "Ease Out", "Ease In Out"], 0),
           TG("ksMoveLayer", "Move Whole Layers Instead Of Keys", False),
           BT("ksStgB", "Stagger", "ksStagger", "primary")]
    val = [CH("ksOp", "Operation", ["Add", "Multiply", "Set", "Round", "Randomize ±"], 0),
           ROW("ksR2", RU("ksVal", "Value", 10), RU("ksDec", "Decimals (round)", 0, "", 1)),
           CH("ksDim", "Dimension", ["All", "X / first", "Y / second", "Z / third"], 0),
           CH("ksKeyScope", "Keys", ["All Keys", "Keys At The Playhead"], 0),
           BT("ksValB", "Apply To Key Values", "ksValues")]
    srt = [CH("ksSortBy", "Sort Selected Layers By", ["Name", "X Position", "Y Position", "In Point", "Random", "Reverse"], 0),
           BT("ksSortB", "Sort", "ksSort")]
    lnk = [CH("ksLinkProp", "Property", ["Position", "Scale", "Rotation", "Opacity", "Anchor Point"], 0),
           ROW("ksR3", RU("ksDelay", "Delay Per Follower", 0, "frames"), TG("ksOffset", "Keep Current Offset", True)),
           ROW("ksR4", BT("ksLinkB", "Link To First Selected", "ksLink", "primary"), BT("ksUnB", "Unlink", "ksUnlink")),
           TG("ksBake", "Bake To Keys When Unlinking", True),
           LB("ksL1", "Select the leader first. Followers get an expression that reads the leader, delayed and offset.")]
    panels = [{"id": "ksMain", "title": "Keystone", "icon": "clock", "placement": ["editor.panel"],
               "controls": [SEC("ksS1", "Stagger", *stg), SEC("ksS2", "Key Values", *val, collapsed=True),
                            SEC("ksS3", "Layer Order", *srt, collapsed=True), SEC("ksS4", "Link", *lnk, collapsed=True)]}]
    return panel_fx("keystone", "Keystone", "Keystone",
                    "Keyframe toolkit: stagger keys (or whole layers) of chosen properties by frames per layer in"
                    " selection, layer, reverse, left to right, top to bottom, distance or random order with a"
                    " linear or eased offset curve; add, multiply, set, round or randomize key values per dimension"
                    " on all keys or those at the playhead; sort layers by name, position, in point, random or"
                    " reverse; link properties to a leader with delay and offset, unlink with baking.",
                    WF_JS + AN_JS + C6_JS + KS_JS, panels, std_actions("ks", "Keystone", "ksMain", "clock"))


EFFECTS.append(keystone())

# ================================================================================================== Motion Path Pro
MP_JS = r"""
// ---- Motion Path Pro ----
function mpPath() {
    var ls = wfSel(2, "the path layer (with a mask) first, then the layers to move"), pl = ls[0];
    var m = bxMask(pl, Number(ui.get("mpMask")));
    return {pl: pl, mask: m, movers: ls.slice(1)};
}
// arc length table of the mask path in comp px at time t
function mpTable(pl, m, t) {
    var p = bxMaskPathAt(m, t);
    var poly = bxFlatten(p, 32).map(function (q) { return wfToComp(pl, q, t); });
    if (p.closed && poly.length) poly.push(poly[0].slice());
    var acc = [0];
    for (var i = 1; i < poly.length; i++) acc.push(acc[i - 1] + c6Hyp(poly[i][0] - poly[i - 1][0], poly[i][1] - poly[i - 1][1]));
    return {poly: poly, acc: acc, L: acc[acc.length - 1], closed: !!p.closed};
}
function mpAt(tb, u) {
    if (tb.poly.length < 2) return {p: tb.poly[0] || [0, 0], a: 0};
    u = tb.closed ? u - Math.floor(u) : Math.max(0, Math.min(1, u));
    var s = u * tb.L, j = 1;
    while (j < tb.acc.length - 1 && tb.acc[j] < s) j++;
    var a = tb.acc[j - 1], b = tb.acc[j], h = b > a ? (s - a) / (b - a) : 0;
    var p0 = tb.poly[j - 1], p1 = tb.poly[j];
    return {p: [p0[0] + (p1[0] - p0[0]) * h, p0[1] + (p1[1] - p0[1]) * h], a: Math.atan2(p1[1] - p0[1], p1[0] - p0[0]) * 180 / Math.PI};
}
function mpEase(u, e) {
    if (e === 1) return u * u * (3 - 2 * u);
    if (e === 2) return u * u * u;
    if (e === 3) return 1 - Math.pow(1 - u, 3);
    return u;
}
function mpPlace(l, pt, ang, t, orient, rotOff) {
    var pos = wfTProp(l, "position"), cur = pos.valueAtTime(t), v = cur.slice();
    var pp = wfParent(l) ? wfCompToParent(l, pt, t) : pt;
    v[0] = pp[0]; v[1] = pp[1];
    return {pos: v, rot: orient ? ang + rotOff : null};
}
function mpAnimate() {
    var o = mpPath(), c = wfComp(), fr = wfFrame();
    var t0 = Number(ui.get("mpStartAt")) === 0 ? c.time : 0, dur = Math.max(fr, Number(ui.get("mpDur")));
    var u0 = Number(ui.get("mpFrom")) / 100, u1 = Number(ui.get("mpTo")) / 100, e = Number(ui.get("mpEase"));
    var sp = Number(ui.get("mpSpacing")) / 100, delay = Number(ui.get("mpDelay")) * fr, loop = Number(ui.get("mpLoop"));
    var orient = !!ui.get("mpOrient"), rotOff = Number(ui.get("mpRotOff")), step = Math.max(1, Math.round(Number(ui.get("mpStep")))) * fr;
    var anim = bxAnimated(o.mask, [t0, t0 + dur / 2, t0 + dur]);
    var tbStatic = anim ? null : mpTable(o.pl, o.mask, t0);
    var repeats = loop === 0 ? 1 : Math.max(1, Math.round(Number(ui.get("mpRepeats"))));
    o.movers.forEach(function (l, i) {
        var pos = wfTProp(l, "position"), rot = wfTProp(l, "rotation");
        while (wfKeys(pos) > 0) pos.removeKey(wfKeys(pos));
        if (orient) while (wfKeys(rot) > 0) rot.removeKey(wfKeys(rot));
        var ts = [], ps = [], rs = [], start = t0 + i * delay, total = dur * repeats;
        for (var t = start; t <= start + total + 1e-6; t += step) {
            var lt = (t - start) / dur, cyc = Math.floor(lt), f = lt - cyc;
            if (lt >= repeats) { f = 1; cyc = repeats - 1; }
            if (loop === 2 && cyc % 2 === 1) f = 1 - f;
            var u = u0 + (u1 - u0) * mpEase(f, e) - i * sp;
            var tb = tbStatic || mpTable(o.pl, o.mask, t);
            var q = mpAt(tb, u), r = mpPlace(l, q.p, q.a, t, orient, rotOff);
            ts.push(wfRound(t)); ps.push(r.pos); rs.push(r.rot);
        }
        if (pos.setValuesAtTimes) pos.setValuesAtTimes(ts, ps); else ts.forEach(function (tt, k) { pos.setValueAtTime(tt, ps[k]); });
        if (orient) { if (rot.setValuesAtTimes) rot.setValuesAtTimes(ts, rs); else ts.forEach(function (tt, k) { rot.setValueAtTime(tt, rs[k]); }); }
    });
    wfMsg("Animated " + o.movers.length + " layers along the path.");
    return o.movers.length;
}
function mpDistribute() {
    var o = mpPath(), t = wfComp().time, tb = mpTable(o.pl, o.mask, t), n = o.movers.length;
    var u0 = Number(ui.get("mpFrom")) / 100, u1 = Number(ui.get("mpTo")) / 100, orient = !!ui.get("mpOrient"), rotOff = Number(ui.get("mpRotOff"));
    o.movers.forEach(function (l, i) {
        var u = tb.closed && u1 - u0 >= 0.999 ? u0 + (u1 - u0) * i / n : u0 + (u1 - u0) * (n > 1 ? i / (n - 1) : 0.5);
        var q = mpAt(tb, u), r = mpPlace(l, q.p, q.a, t, orient, rotOff);
        wfSet(wfTProp(l, "position"), r.pos);
        if (orient) wfSet(wfTProp(l, "rotation"), r.rot);
    });
    wfMsg("Placed " + n + " layers along the path.");
    return n;
}
function mpClear() {
    var ls = wfSel(1), n = 0;
    ls.forEach(function (l) {
        ["position", "rotation"].forEach(function (pn) {
            var p = wfTProp(l, pn);
            if (!p || wfKeys(p) === 0) return;
            var v = p.valueAtTime(wfComp().time);
            while (wfKeys(p) > 0) p.removeKey(wfKeys(p));
            p.setValue(v); n++;
        });
    });
    wfMsg("Cleared " + n + " properties.");
    return n;
}
"""


def motion_path_pro():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU"))
    ctr = [LB("mpL0", "Select the layer whose mask is the path first, then the layers to move."),
           RU("mpMask", "Mask Number", 1, "", 1),
           CH("mpStartAt", "Start", ["At The Playhead", "At 0 s"], 0),
           ROW("mpR1", RU("mpDur", "Duration", 3, "s"), CH("mpEase", "Easing", ["Linear", "Ease In Out", "Ease In", "Ease Out"], 1)),
           ROW("mpR2", RU("mpFrom", "From", 0, "%"), RU("mpTo", "To", 100, "%")),
           ROW("mpR3", RU("mpSpacing", "Train Spacing", 0, "% of path"), RU("mpDelay", "Delay Per Layer", 0, "frames")),
           ROW("mpR4", CH("mpLoop", "Repeat", ["Once", "Loop", "Ping Pong"], 0), RU("mpRepeats", "Times", 3, "", 1)),
           ROW("mpR5", TG("mpOrient", "Auto Orient", True), RU("mpRotOff", "Rotation Offset", 0, "°")),
           RU("mpStep", "Key Every", 1, "frames"),
           ROW("mpR6", BT("mpAnB", "Animate Along Path", "mpAnimate", "primary"), BT("mpDiB", "Distribute On Path", "mpDistribute")),
           BT("mpClB", "Clear Path Animation (selected)", "mpClear"),
           LB("mpL1", "Animated masks are followed frame by frame. Closed paths wrap around; parented layers are handled.")]
    panels = [{"id": "mpMain", "title": "Motion Path Pro", "icon": "link", "placement": ["editor.panel"],
               "controls": [SEC("mpS1", "Motion Path Pro", *ctr)]}]
    return panel_fx("motion-path-pro", "Motion Path Pro", "Motion Path Pro",
                    "Moves layers along a mask path drawn on another layer: by arc length (constant speed) between"
                    " from and to percentages, eased, once, looped or ping pong, with train spacing along the path"
                    " and delay per layer, auto orient with offset, keys every N frames, animated paths followed and"
                    " parenting handled; distributes layers evenly on the path; clears path animation.",
                    WF_JS + AN_JS + C6_JS + MP_JS, panels, std_actions("mp", "Motion Path Pro", "mpMain", "link"))


EFFECTS.append(motion_path_pro())

# ======================================================================================================== GridTrend
GT_JS = r"""
// ---- GridTrend ----
function gtCells() {
    var c = wfComp(), cols = Math.max(1, Math.round(Number(ui.get("gtCols")))), rows = Math.max(1, Math.round(Number(ui.get("gtRows"))));
    var gap = Number(ui.get("gtGap")) || 0, mar = Number(ui.get("gtMargin")) || 0;
    var W = c.width - 2 * mar, H = c.height - 2 * mar;
    var cw = (W - gap * (cols - 1)) / cols, ch = (H - gap * (rows - 1)) / rows;
    if (ui.get("gtSquare")) { var s = Math.min(cw, ch); cw = s; ch = s; }
    var tw = cw * cols + gap * (cols - 1), th = ch * rows + gap * (rows - 1), ox = (c.width - tw) / 2, oy = (c.height - th) / 2;
    var out = [];
    for (var r = 0; r < rows; r++) for (var k = 0; k < cols; k++) out.push({r: r, c: k, x0: ox + k * (cw + gap), y0: oy + r * (ch + gap), x1: ox + k * (cw + gap) + cw, y1: oy + r * (ch + gap) + ch});
    return {cells: out, cols: cols, rows: rows, cw: cw, ch: ch, ox: ox, oy: oy, tw: tw, th: th};
}
// scale a layer to cover (or fit) the cell, centre it there, crop it with a mask
function gtFill(l, cell, cover) {
    var c = wfComp(), t = c.time, sz = bxLayerSize(l);
    var w = cell.x1 - cell.x0, h = cell.y1 - cell.y0;
    var k = cover ? Math.max(w / sz[0], h / sz[1]) : Math.min(w / sz[0], h / sz[1]);
    wfSet(wfTProp(l, "rotation"), 0);
    var sc = wfGet(l.scale).slice(); sc[0] = k * 100; sc[1] = k * 100; wfSet(l.scale, sc);
    var ap = [sz[0] / 2, sz[1] / 2];
    var apP = wfTProp(l, "anchorPoint"), av = wfGet(apP).slice(); av[0] = ap[0]; av[1] = ap[1]; wfSet(apP, av);
    var ctr = [(cell.x0 + cell.x1) / 2, (cell.y0 + cell.y1) / 2];
    var pp = wfParent(l) ? wfCompToParent(l, ctr, t) : ctr;
    var pv = wfGet(l.position).slice(); pv[0] = pp[0]; pv[1] = pp[1]; wfSet(l.position, pv);
    bxMasks(l).forEach(function (m) { if (m.name === "Grid Crop") m.remove(); });
    if (cover) {
        var hw = w / 2 / k, hh = h / 2 / k, rad = Math.min(Number(ui.get("gtRound")) || 0, Math.min(w, h) / 2) / k;
        var P;
        if (rad > 0.5) {
            P = [];
            var cs = [[ap[0] + hw - rad, ap[1] - hh + rad, -90], [ap[0] + hw - rad, ap[1] + hh - rad, 0], [ap[0] - hw + rad, ap[1] + hh - rad, 90], [ap[0] - hw + rad, ap[1] - hh + rad, 180]];
            cs.forEach(function (q) { for (var s = 0; s <= 6; s++) { var a = (q[2] + s * 15) * Math.PI / 180; P.push([q[0] + Math.cos(a) * rad, q[1] + Math.sin(a) * rad]); } });
        } else P = c6Rect(ap[0] - hw, ap[1] - hh, ap[0] + hw, ap[1] + hh);
        var m = l.addMask(c6MaskOf(P)); try { m.name = "Grid Crop"; } catch (err) { }
    }
}
function gtBuild() {
    var c = wfComp(), ls = wfSortByIndex(wfSel(1)), g = gtCells(), cover = Number(ui.get("gtFit")) === 0;
    var cells = g.cells.slice(), centre = null;
    if (ui.get("gtCenter") && g.cols % 2 === 1 && g.rows % 2 === 1) {
        var ci = Math.floor(g.rows / 2) * g.cols + Math.floor(g.cols / 2);
        centre = cells.splice(ci, 1)[0];
    }
    var placed = [], n = 0;
    if (centre && ls.length) { gtFill(ls[0], centre, cover); placed.push({id: ls[0].id, r: centre.r, c: centre.c}); n = 1; }
    var rest = ls.slice(n);
    var repeat = !!ui.get("gtRepeat");
    cells.forEach(function (cell, i) {
        var l = null;
        if (i < rest.length) l = rest[i];
        else if (repeat && rest.length) { l = rest[i % rest.length].duplicate(); l.selected = false; }
        if (!l) return;
        gtFill(l, cell, cover);
        placed.push({id: l.id, r: cell.r, c: cell.c});
    });
    storage.set("gt.last", {placed: placed, cols: g.cols, rows: g.rows});
    wfMsg("Grid " + g.cols + " x " + g.rows + ": " + placed.length + " cells filled" + (ls.length - n > cells.length ? " (" + (ls.length - n - cells.length) + " layers left over)" : "") + ".");
    return placed.length;
}
function gtEmpty() {
    var c = wfComp(), g = gtCells(), col = wfHexToRgb(ui.get("gtFill")), out = [];
    g.cells.forEach(function (cell, i) {
        var s = c.layers.addSolid(col, "Grid Cell " + (i + 1), Math.max(2, Math.round(cell.x1 - cell.x0)), Math.max(2, Math.round(cell.y1 - cell.y0)));
        gtFill(s, cell, true);
        out.push({id: s.id, r: cell.r, c: cell.c});
    });
    storage.set("gt.last", {placed: out, cols: g.cols, rows: g.rows});
    wfMsg("Empty grid: " + out.length + " placeholder cells.");
    return out.length;
}
function gtStrokes() {
    var c = wfComp(), g = gtCells(), col = wfHexToRgb(ui.get("gtStrokeCol")), w = Math.max(1, Number(ui.get("gtStroke"))), gap = Number(ui.get("gtGap")) || 0, out = [];
    var mk = function (name, x, y, ww, hh) {
        var s = c.layers.addSolid(col, name, Math.max(1, Math.round(ww)), Math.max(1, Math.round(hh)));
        var ap = wfGet(s.anchorPoint).slice(); ap[0] = ww / 2; ap[1] = hh / 2; s.anchorPoint.setValue(ap);
        var p = wfGet(s.position).slice(); p[0] = x; p[1] = y; s.position.setValue(p);
        out.push(s);
    };
    for (var k = 0; k <= g.cols; k++) { var x = k === 0 ? g.ox : (k === g.cols ? g.ox + g.tw : g.ox + k * (g.cw + gap) - gap / 2); mk("Grid Line V" + k, x, g.oy + g.th / 2, w, g.th + w); }
    for (var r = 0; r <= g.rows; r++) { var y = r === 0 ? g.oy : (r === g.rows ? g.oy + g.th : g.oy + r * (g.ch + gap) - gap / 2); mk("Grid Line H" + r, g.ox + g.tw / 2, y, g.tw + w, w); }
    out.forEach(function (s) { s.moveToBeginning(); });
    wfMsg("Added " + out.length + " grid lines.");
    return out.length;
}
function gtBackground() {
    var c = wfComp(), s = c.layers.addSolid(wfHexToRgb(ui.get("gtBg")), "Grid Background", c.width, c.height);
    s.moveToEnd();
    wfMsg("Background added.");
    return s;
}
function gtGroup() {
    var last = storage.get("gt.last", null);
    if (!last) throw new Error("Build a grid first.");
    return last;
}
function gtShuffle() {
    var last = gtGroup(), g = gtCells(), r = wfRand(Number(ui.get("gtSeed")) || Date.now()), cover = Number(ui.get("gtFit")) === 0;
    var items = last.placed.map(function (p) { return {l: c6Find(p.id), r: p.r, c: p.c}; }).filter(function (x) { return x.l; });
    var spots = items.map(function (x) { return {r: x.r, c: x.c}; });
    for (var i = spots.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var q = spots[i]; spots[i] = spots[j]; spots[j] = q; }
    items.forEach(function (x, k) {
        var cell = g.cells.filter(function (cc) { return cc.r === spots[k].r && cc.c === spots[k].c; })[0];
        if (cell) { gtFill(x.l, cell, cover); x.r = cell.r; x.c = cell.c; }
    });
    storage.set("gt.last", {placed: items.map(function (x) { return {id: x.l.id, r: x.r, c: x.c}; }), cols: last.cols, rows: last.rows});
    wfMsg("Shuffled " + items.length + " cells.");
    return items.length;
}
function gtAnimateIn() {
    var last = gtGroup(), c = wfComp(), t0 = c.time, fr = wfFrame(), dur = Math.max(fr, Number(ui.get("gtDur"))), stg = Number(ui.get("gtStagger")) * fr;
    var order = Number(ui.get("gtOrder")), style = Number(ui.get("gtStyle")), ease = c6Ease(Number(ui.get("gtEase"))), r = wfRand(5);
    var items = last.placed.map(function (p) { return {l: c6Find(p.id), r: p.r, c: p.c}; }).filter(function (x) { return x.l; });
    var cr = (last.rows - 1) / 2, cc = (last.cols - 1) / 2;
    var key = function (x) {
        if (order === 0) return x.r * last.cols + x.c;
        if (order === 1) return x.r + x.c;
        if (order === 2) return c6Hyp(x.r - cr, x.c - cc);
        if (order === 3) return x.c * last.rows + x.r;
        return r();
    };
    items.forEach(function (x) { x.k = key(x); });
    items.sort(function (a, b) { return a.k - b.k; });
    items.forEach(function (x, rank) {
        var l = x.l, ta = t0 + rank * stg, tb = ta + dur;
        if (style === 0 || style === 3) { var s1 = wfGet(l.scale).slice(), s0 = s1.map(function () { return 0; }); c6Key2(l.scale, ta, s0, tb, s1, ease); }
        if (style === 1 || style === 3) c6Key2(l.opacity, ta, 0, tb, Number(wfGet(l.opacity)), ease);
        if (style === 2) { var p1 = wfGet(l.position).slice(), p0 = p1.slice(); p0[1] = Number(p0[1]) + Number(ui.get("gtRise")); c6Key2(l.position, ta, p0, tb, p1, ease); c6Key2(l.opacity, ta, 0, tb, Number(wfGet(l.opacity)), ease); }
    });
    wfMsg("Entrance on " + items.length + " cells.");
    return items.length;
}
function gtSave() {
    var ids = ["gtCols", "gtRows", "gtGap", "gtMargin", "gtSquare", "gtRound", "gtFit", "gtCenter", "gtRepeat", "gtStroke", "gtStrokeCol", "gtBg", "gtFill"];
    var o = {}; ids.forEach(function (k) { o[k] = ui.get(k); });
    storage.set("gt.saved", o); wfMsg("Grid settings saved."); return o;
}
function gtLoad() {
    var o = storage.get("gt.saved", null);
    if (!o) throw new Error("No saved settings.");
    Object.keys(o).forEach(function (k) { try { ui.set(k, o[k]); } catch (err) { } });
    wfMsg("Grid settings loaded."); return o;
}
"""


def gridtrend():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "CO"))
    grid = [ROW("gtR1", RU("gtCols", "Columns", 3, "", 1), RU("gtRows", "Rows", 3, "", 1)),
            ROW("gtR2", RU("gtGap", "Gap", 16, "px"), RU("gtMargin", "Margin", 40, "px")),
            ROW("gtR3", TG("gtSquare", "Square Cells", False), RU("gtRound", "Corner Radius", 0, "px")),
            CH("gtFit", "Media In Cell", ["Cover (cropped)", "Fit Inside"], 0),
            TG("gtCenter", "Center Slot For The First Layer (odd grids)", False),
            TG("gtRepeat", "Repeat Media To Fill Every Cell", False),
            ROW("gtR4", BT("gtBuildB", "Build Grid From Selected", "gtBuild", "primary"), BT("gtEmptyB", "Empty Grid", "gtEmpty")),
            CO("gtFill", "Empty Cell Color", "#2A2F3A")]
    deco = [ROW("gtR5", RU("gtStroke", "Line Width", 4, "px"), CO("gtStrokeCol", "Line Color", "#FFFFFF")),
            BT("gtStrB", "Add Grid Lines", "gtStrokes"),
            CO("gtBg", "Background", "#111111"), BT("gtBgB", "Add Background", "gtBackground")]
    anim = [ROW("gtR6", RU("gtSeed", "Seed", 1, "", 1), BT("gtShB", "Shuffle Cells", "gtShuffle")),
            CH("gtStyle", "Entrance", ["Scale Up", "Fade", "Rise And Fade", "Scale And Fade"], 0),
            CH("gtOrder", "Order", ["Rows", "Diagonal", "Center Out", "Columns", "Random"], 1),
            ROW("gtR7", RU("gtDur", "Duration", 0.5, "s"), RU("gtStagger", "Stagger", 2, "frames")),
            ROW("gtR8", RU("gtRise", "Rise Distance", 80, "px"), CH("gtEase", "Easing", ["Linear", "Ease", "Ease In", "Ease Out"], 3)),
            BT("gtAnB", "Animate Grid In", "gtAnimateIn", "primary")]
    sv = [ROW("gtR9", BT("gtSaveB", "Save Settings", "gtSave"), BT("gtLoadB", "Load Settings", "gtLoad"))]
    panels = [{"id": "gtMain", "title": "GridTrend", "icon": "grid", "placement": ["editor.panel"],
               "controls": [SEC("gtS1", "Grid", *grid), SEC("gtS2", "Lines And Background", *deco, collapsed=True),
                            SEC("gtS3", "Shuffle And Animate", *anim, collapsed=True), SEC("gtS4", "Settings", *sv, collapsed=True)]}]
    return panel_fx("gridtrend", "GridTrend", "GridTrend",
                    "Builds media grids from the selected layers: columns, rows, gap, margin, square cells, rounded"
                    " crop masks, cover or fit, a centre slot for a profile or logo in odd grids, repeat to fill;"
                    " empty placeholder grids; grid lines and background; shuffle cells; staggered entrances (scale,"
                    " fade, rise) in rows, diagonal, centre out, columns or random order; saved settings.",
                    WF_JS + AN_JS + C6_JS + GT_JS, panels, std_actions("gt", "GridTrend", "gtMain", "grid"))


EFFECTS.append(gridtrend())

# =================================================================================================== keyboardFX Typing
KT_JS = r"""
// ---- keyboardFX Typing ----
var KT_KEY = "community.c6fx.keyboardfx", KT_NAME = "keyboardFX";
var KT_MAPS = __MAPS__;
function ktFx(l) { return bxEffect(l, KT_NAME, KT_KEY, !!ui.get("ktAdd")); }
function ktTimes(text) {
    var c = wfComp(), t0 = Number(ui.get("ktStartAt")) === 0 ? c.time : 0, cps = Math.max(0.2, Number(ui.get("ktCps"))), jit = Number(ui.get("ktJitter")) / 100;
    var r = wfRand(Number(ui.get("ktSeed")) || 1), out = [], t = t0, pauseW = Number(ui.get("ktWordPause"));
    for (var i = 0; i < text.length; i++) {
        out.push(wfRound(t));
        var dt = 1 / cps * (1 + (r() * 2 - 1) * jit);
        if (text.charAt(i) === " ") dt += pauseW;
        t += Math.max(wfFrame(), dt);
    }
    return out;
}
function ktHold(p, t, v) {
    p.setValueAtTime(t, v);
    try { p.setInterpolationTypeAtKey(p.nearestKeyIndex(t), "hold"); } catch (err) { }
}
function ktType() {
    var l = wfSel(1)[0], fx = ktFx(l), text = String(ui.get("ktText") || "");
    if (!text.length) throw new Error("Type the text to play first.");
    var lay = Number(ui.get("ktLayout")), map = KT_MAPS[lay], ts = ktTimes(text), miss = 0;
    var ka = bxProp(fx, "keyA"), pa = bxProp(fx, "pressA"), kb = bxProp(fx, "keyB"), pb = bxProp(fx, "pressB");
    if (!ui.get("ktAppend")) [ka, pa, kb, pb].forEach(bxClearKeys);
    try { bxSet(fx, "typingMode", 0, null); bxSet(fx, "kbLayout", lay, null); } catch (err) { }
    var ch = 0;
    for (var i = 0; i < text.length; i++) {
        var c = text.charAt(i), k = map[c];
        if (k === undefined) k = map[c.toLowerCase()];
        if (k === undefined) { miss++; continue; }
        var a = ch % 2 === 0;
        ktHold(a ? ka : kb, ts[i], k);
        ktHold(a ? pa : pb, ts[i], ts[i]);
        ch++;
    }
    if (ui.get("ktTextLayer")) ktTypewriter(text, ts);
    wfMsg("Baked " + ch + " key presses" + (miss ? " (" + miss + " characters have no key on this layout)" : "") + ".");
    return ch;
}
function ktTypewriter(text, ts) {
    var c = wfComp(), tl = null, name = "keyboardFX Text";
    wfLayers().forEach(function (l) { if (l.name === name && l.type === "text") tl = l; });
    if (!tl) { tl = c.layers.addText(""); tl.name = name; }
    var st = tl.sourceText;
    wfClearTextKeys(tl);
    try { st.expression = ""; } catch (err) { }
    var doc = wfDoc(tl, c.time), cur = ui.get("ktCursor") ? "|" : "";
    doc.text = cur; st.setValueAtTime(Math.max(0, ts[0] - wfFrame()), JSON.parse(JSON.stringify(doc)));
    for (var i = 0; i < text.length; i++) {
        var d = JSON.parse(JSON.stringify(doc));
        d.text = text.substring(0, i + 1) + cur;
        st.setValueAtTime(ts[i], d);
        try { st.setInterpolationTypeAtKey(st.nearestKeyIndex(ts[i]), "hold"); } catch (err) { }
    }
    return tl;
}
function ktClear() {
    var l = wfSel(1)[0], fx = bxEffect(l, KT_NAME, KT_KEY, false);
    ["keyA", "pressA", "keyB", "pressB"].forEach(function (id) { bxClearKeys(bxProp(fx, id)); });
    bxSet(fx, "keyA", -1, null); bxSet(fx, "keyB", -1, null);
    wfMsg("Key presses cleared.");
    return 1;
}
function ktAuto() {
    var l = wfSel(1)[0], fx = ktFx(l);
    bxSet(fx, "typingMode", 1, null);
    bxSet(fx, "typingRate", Math.max(0.2, Number(ui.get("ktCps"))), null);
    wfMsg("Automatic random typing on.");
    return 1;
}
"""


def keyboard_typing():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, T = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "T"))
    maps = [kb_char_map(i) for i in range(3)]
    js = KT_JS.replace("__MAPS__", json.dumps(maps))
    ctr = [T("ktText", "Text To Type", "Hello world", "what the keyboard types"),
           CH("ktLayout", "Layout", ["QWERTY", "AZERTY", "DVORAK"], 0),
           CH("ktStartAt", "Start", ["At The Playhead", "At 0 s"], 0),
           ROW("ktR1", RU("ktCps", "Keys Per Second", 8), RU("ktJitter", "Rhythm Variation", 35, "%")),
           ROW("ktR2", RU("ktWordPause", "Extra Pause After Space", 0.06, "s"), RU("ktSeed", "Seed", 1, "", 1)),
           TG("ktAppend", "Add To Existing Presses", False), TG("ktAdd", "Add keyboardFX When Missing", True),
           TG("ktTextLayer", "Also Type It On A Text Layer", True), TG("ktCursor", "Show A Cursor", True),
           ROW("ktR3", BT("ktTypeB", "Type", "ktType", "primary"), BT("ktClearB", "Clear Presses", "ktClear")),
           BT("ktAutoB", "Switch To Automatic Typing", "ktAuto"),
           LB("ktL1", "Presses are hold keys on the effect's Key A and Key B (alternating, so fast typing overlaps cleanly).")]
    panels = [{"id": "ktMain", "title": "keyboardFX Typing", "icon": "text", "placement": ["editor.panel"],
               "controls": [SEC("ktS1", "keyboardFX Typing", *ctr)]}]
    return panel_fx("keyboardfx-typing", "keyboardFX Typing", "keyboardFX",
                    f"Turns text into key presses on the keyboardFX effect ({len(KB_KEYS)} keys, QWERTY, AZERTY or"
                    " DVORAK): rate with rhythm variation and pauses after spaces, baked as hold keys on two"
                    " alternating channels so fast typing overlaps; optional synced typewriter text layer with a"
                    " cursor; clear; switch to automatic random typing.",
                    WF_JS + AN_JS + C6_JS + js, panels, std_actions("kt", "keyboardFX Typing", "ktMain", "text"))


EFFECTS.append(keyboard_typing())
