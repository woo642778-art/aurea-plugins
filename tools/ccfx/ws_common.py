"""Shared script library for the AE script and tool counterparts (panels written in AureaScript).

WF_JS holds what several tools need: layer scope, key reading and rewriting with ease kept, time shifting, the
parent-chain transform (layer px <-> comp px), layer bounds (from the layer size, or measured on a rendered frame
with only that layer visible), value writing that respects keyframes, and a registry of about sixty one-click
commands (keyframe interpolation, timing, layers, alignment, expressions, effects, text) used by kbar, MoBar,
Reach Pro, Motion Tools Pro and PrimeTools.
"""
from bx_common import BX_JS

WF_JS = BX_JS + r"""
// ---- WF shared library ----
var WF_EPS = 1e-6;
var WF_T2 = ["anchorPoint", "position", "scale", "rotation", "opacity"];
var WF_T3 = ["rotationX", "rotationY"];
var WF_TLABEL = {anchorPoint: "Anchor Point", position: "Position", scale: "Scale", rotation: "Rotation",
                 opacity: "Opacity", rotationX: "X Rotation", rotationY: "Y Rotation"};

function wfComp() { return bxComp(); }
function wfLayers(c) {
    c = c || wfComp();
    if (c.allLayers) return c.allLayers.slice();
    var out = [];
    for (var i = 1; i <= c.numLayers; i++) out.push(c.layer(i));
    return out;
}
function wfSel(min, what) {
    var s = (wfComp().selectedLayers || []).slice();
    if (s.length < (min || 1)) throw new Error("Select " + (what || ((min || 1) > 1 ? "at least " + min + " layers" : "a layer")) + " first.");
    return s;
}
// scope 0 = selected layers, 1 = every layer of the composition
function wfScope(scope) {
    if (Number(scope) === 1) return wfLayers();
    return wfSel(1);
}
function wfSortByIndex(a) { return a.slice().sort(function (x, y) { return x.index - y.index; }); }
function wfNum(v, f) { var n = Number(v); return isFinite(n) ? n : f; }
function wfClamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
function wfFrame() { var c = wfComp(); return c.frameDuration || (1 / (c.frameRate || 30)); }
function wfRound(t) { var f = wfFrame(); return Math.round(t / f) * f; }
function wfMsg(s) { bxReport(s); }
function wfRand(seed) {
    var s = (Math.floor(Math.abs(seed)) % 2147483646) + 1;
    return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
}
function wfHexToRgb(h) {
    h = String(h || "#ffffff");
    if (h.charAt(0) === "#") h = h.slice(1);
    return [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
}

// ---------------------------------------------------------------- properties
function wfTNames(layer) { return layer.threeD ? WF_T2.concat(WF_T3) : WF_T2; }
function wfTProp(layer, name) { try { return layer[name] || null; } catch (err) { return null; } }
function wfEffectProps(layer) {
    var out = [];
    var fxs = bxEffects(layer);
    for (var i = 0; i < fxs.length; i++) {
        var n = 0;
        try { n = fxs[i].numProperties || 0; } catch (err) { n = 0; }
        for (var j = 1; j <= n; j++) {
            var p = null;
            try { p = fxs[i].property(j); } catch (err) { p = null; }
            if (p) out.push(p);
        }
    }
    return out;
}
// every animatable property the API exposes: transform, effect parameters, source text
function wfAllProps(layer, withEffects) {
    var out = [];
    var tn = wfTNames(layer);
    for (var i = 0; i < tn.length; i++) { var p = wfTProp(layer, tn[i]); if (p) out.push(p); }
    if (withEffects !== false) out = out.concat(wfEffectProps(layer));
    try { if (layer.sourceText && layer.sourceText.numKeys !== undefined) out.push(layer.sourceText); } catch (err) { }
    return out;
}
function wfKeys(p) { var n = 0; try { n = p.numKeys || 0; } catch (err) { n = 0; } return n; }
function wfKeyList(p) {
    var out = [];
    var n = wfKeys(p);
    for (var k = 1; k <= n; k++) {
        var ein = null, eout = null;
        try { ein = p.keyInTemporalEase(k); eout = p.keyOutTemporalEase(k); } catch (err) { ein = null; eout = null; }
        out.push({t: p.keyTime(k), v: p.keyValue(k), ein: ein, eout: eout});
    }
    return out;
}
function wfEaseArr(a) {
    if (!a || !a.length) return null;
    var out = [];
    for (var i = 0; i < a.length; i++) out.push(new KeyframeEase(wfNum(a[i].speed, 0), wfClamp(wfNum(a[i].influence, 16.67), 0.1, 100)));
    return out;
}
// replace all keys of p with list (sorted by time; same-time keys merge, the last wins)
function wfWriteKeys(p, list) {
    while (wfKeys(p) > 0) p.removeKey(wfKeys(p));
    var l = list.slice().sort(function (a, b) { return a.t - b.t; });
    if (l.length === 0) return;
    for (var i = 0; i < l.length; i++) p.setValueAtTime(l[i].t, l[i].v);
    for (var j = 0; j < l.length; j++) {
        var a = wfEaseArr(l[j].ein), b = wfEaseArr(l[j].eout);
        if (a && b) {
            var k = p.nearestKeyIndex(l[j].t);
            try { p.setTemporalEaseAtKey(k, a, b); } catch (err) { }
        }
    }
}
// move the keys at or after `from` (and before `until`, when given) by dt
function wfShiftKeys(p, from, dt, until) {
    var l = wfKeyList(p);
    if (l.length === 0 || Math.abs(dt) < WF_EPS) return 0;
    var moved = 0;
    for (var i = 0; i < l.length; i++) {
        if (l[i].t >= from - WF_EPS && (until === undefined || l[i].t < until - WF_EPS)) { l[i].t += dt; moved++; }
    }
    if (moved) wfWriteKeys(p, l);
    return moved;
}
// write a value now: a key at the playhead when the property is animated, else the static value
function wfSet(p, v) {
    if (!p) return;
    if (wfKeys(p) > 0) p.setValueAtTime(wfComp().time, v);
    else p.setValue(v);
}
function wfGet(p) { return p.valueAtTime ? p.valueAtTime(wfComp().time) : p.value; }
function wfAddVec(v, d) {
    var o = v.slice();
    for (var i = 0; i < d.length && i < o.length; i++) o[i] = Number(o[i]) + d[i];
    return o;
}
// add d to a property everywhere: every key when animated, else the static value
function wfOffsetProp(p, d) {
    var l = wfKeyList(p);
    if (l.length === 0) { p.setValue(Array.isArray(p.value) ? wfAddVec(p.value, d) : Number(p.value) + d); return; }
    for (var i = 0; i < l.length; i++) l[i].v = Array.isArray(l[i].v) ? wfAddVec(l[i].v, d) : Number(l[i].v) + d;
    wfWriteKeys(p, l);
}

// ---------------------------------------------------------------- time
function wfShiftLayer(layer, dt) {
    if (Math.abs(dt) < WF_EPS) return;
    var ps = wfAllProps(layer, true);
    for (var i = 0; i < ps.length; i++) wfShiftKeys(ps[i], -1e9, dt);
    if (dt > 0) { layer.outPoint = layer.outPoint + dt; layer.inPoint = layer.inPoint + dt; }
    else { layer.inPoint = layer.inPoint + dt; layer.outPoint = layer.outPoint + dt; }
}
function wfLayerStart(layer) { return layer.inPoint; }

// ---------------------------------------------------------------- geometry
function wfParent(layer) { var p = null; try { p = layer.parent; } catch (err) { p = null; } return p || null; }
function wfToComp(layer, q, t) {
    var r = bxLayerToComp(bxXform(layer, t), q);
    var p = wfParent(layer);
    return p ? wfToComp(p, r, t) : r;
}
function wfFromComp(layer, q, t) {
    var p = wfParent(layer);
    var r = p ? wfFromComp(p, q, t) : q;
    return bxCompToLayer(bxXform(layer, t), r);
}
// comp point -> the layer's parent space (the space its position lives in)
function wfCompToParent(layer, q, t) { var p = wfParent(layer); return p ? wfFromComp(p, q, t) : q; }
function wfAnchorComp(layer, t) { var a = bxPropAt(layer, "anchorPoint", t, [0, 0]); return wfToComp(layer, [Number(a[0]) || 0, Number(a[1]) || 0], t); }
function wfIsPointLayer(layer) { return layer.type === "null" || layer.type === "camera" || layer.type === "light" || layer.type === "audio"; }
function wfOwnSize(layer) {
    var w = 0, h = 0;
    try { w = Number(layer.width) || 0; h = Number(layer.height) || 0; } catch (err) { w = 0; }
    if (!(w > 0 && h > 0)) { try { w = Number(layer.source.width) || 0; h = Number(layer.source.height) || 0; } catch (err) { w = 0; } }
    return (w > 0 && h > 0) ? [w, h] : null;
}
function wfBoxOf(pts) {
    var b = {x0: 1e18, y0: 1e18, x1: -1e18, y1: -1e18};
    for (var i = 0; i < pts.length; i++) {
        b.x0 = Math.min(b.x0, pts[i][0]); b.y0 = Math.min(b.y0, pts[i][1]);
        b.x1 = Math.max(b.x1, pts[i][0]); b.y1 = Math.max(b.y1, pts[i][1]);
    }
    return b;
}
function wfPix(fr, x, y) {
    var p = fr.pixel(x, y);
    if (Array.isArray(p)) return p;
    if (p && typeof p === "object") return [wfNum(p.r, 0), wfNum(p.g, 0), wfNum(p.b, 0), wfNum(p.a, 1)];
    return [0, 0, 0, 0];
}
// bounding box (comp px) of what `layer` draws at the playhead, measured on two rendered frames: one with only the
// layer visible and one with nothing visible. Returns null when the frame cannot be rendered or nothing differs.
function wfRenderBox(layer, maxSize) {
    maxSize = maxSize || 1024;
    var c = wfComp();
    if (!c.renderFrame) return null;
    var all = wfLayers(c);
    var st = [];
    for (var i = 0; i < all.length; i++) st.push(all[i].enabled);
    var fr = null, bg = null;
    try {
        for (var j = 0; j < all.length; j++) all[j].enabled = (all[j] === layer);
        fr = c.renderFrame({maxSize: maxSize});
        for (var k = 0; k < all.length; k++) all[k].enabled = false;
        bg = c.renderFrame({maxSize: maxSize});
    } catch (err) {
        fr = null;
    } finally {
        for (var m = 0; m < all.length; m++) { try { all[m].enabled = st[m]; } catch (err) { } }
    }
    if (!fr || !bg || !fr.width) return null;
    var W = fr.width, H = fr.height;
    var diff = function (x, y) {
        var a = wfPix(fr, x, y), b = wfPix(bg, x, y);
        return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]) + Math.abs((a[3] === undefined ? 1 : a[3]) - (b[3] === undefined ? 1 : b[3])) > 0.02;
    };
    // coarse pass on a 4 px lattice, then a full pass if it found nothing (thin lines), then edge refinement
    var x0 = W, y0 = H, x1 = -1, y1 = -1, s = 4;
    var scan = function (st) {
        for (var y = 0; y < H; y += st) for (var x = 0; x < W; x += st) {
            if (diff(x, y)) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
        }
    };
    scan(s);
    if (x1 < 0) { s = 1; scan(1); }
    if (x1 < 0) return null;
    if (s > 1) {
        var ya = Math.max(0, y0 - s), yb = Math.min(H - 1, y1 + s);
        var colHas = function (x) { for (var y = ya; y <= yb; y++) if (diff(x, y)) return true; return false; };
        for (var xa = Math.max(0, x0 - s + 1); xa < x0; xa++) if (colHas(xa)) { x0 = xa; break; }
        for (var xb = Math.min(W - 1, x1 + s - 1); xb > x1; xb--) if (colHas(xb)) { x1 = xb; break; }
        var rowHas = function (y) { for (var x = x0; x <= x1; x++) if (diff(x, y)) return true; return false; };
        for (var yc = Math.max(0, y0 - s + 1); yc < y0; yc++) if (rowHas(yc)) { y0 = yc; break; }
        for (var yd = Math.min(H - 1, y1 + s - 1); yd > y1; yd--) if (rowHas(yd)) { y1 = yd; break; }
    }
    var sx = c.width / W, sy = c.height / H;
    return {x0: x0 * sx, y0: y0 * sy, x1: (x1 + 1) * sx, y1: (y1 + 1) * sy, measured: true};
}
// comp-space bounds. mode 0 = automatic (layer size when known, else rendered pixels), 1 = rendered pixels,
// 2 = layer size only
function wfBounds(layer, mode, t) {
    var c = wfComp();
    if (t === undefined) t = c.time;
    if (wfIsPointLayer(layer)) { var a = wfAnchorComp(layer, t); return {x0: a[0], y0: a[1], x1: a[0], y1: a[1]}; }
    var sz = wfOwnSize(layer);
    if (Number(mode) !== 1 && sz) return wfBoxOf([wfToComp(layer, [0, 0], t), wfToComp(layer, [sz[0], 0], t), wfToComp(layer, [sz[0], sz[1]], t), wfToComp(layer, [0, sz[1]], t)]);
    if (Number(mode) !== 2) { var r = wfRenderBox(layer); if (r) return r; }
    if (sz) return wfBoxOf([wfToComp(layer, [0, 0], t), wfToComp(layer, [sz[0], sz[1]], t)]);
    var p = wfAnchorComp(layer, t);
    return {x0: p[0], y0: p[1], x1: p[0], y1: p[1]};
}
// bounds in the layer's own space (for anchor placement). Rotation and scale are taken out by measuring with them
// reset when they are static, so the box is the layer's own box, not the comp-aligned one.
function wfLocalBounds(layer, mode) {
    var sz = wfOwnSize(layer);
    if (Number(mode) !== 1 && sz) return {x0: 0, y0: 0, x1: sz[0], y1: sz[1]};
    var c = wfComp(), t = c.time;
    var rot = wfTProp(layer, "rotation"), sc = wfTProp(layer, "scale");
    var rv = null, sv = null;
    if (rot && wfKeys(rot) === 0 && !rot.expression) { rv = rot.value; rot.setValue(0); }
    if (sc && wfKeys(sc) === 0 && !sc.expression) { sv = sc.value; sc.setValue(Array.isArray(sv) ? sv.map(function () { return 100; }) : 100); }
    var pts = null;
    try {
        // measure and map back to layer px while rotation and scale are still neutral
        var b = wfBounds(layer, Number(mode) === 2 ? 2 : 1, t);
        pts = [[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]].map(function (q) { return wfFromComp(layer, q, t); });
    }
    finally { if (rv !== null) rot.setValue(rv); if (sv !== null) sc.setValue(sv); }
    return wfBoxOf(pts);
}
function wfUnion(boxes) {
    var u = {x0: 1e18, y0: 1e18, x1: -1e18, y1: -1e18};
    for (var i = 0; i < boxes.length; i++) {
        u.x0 = Math.min(u.x0, boxes[i].x0); u.y0 = Math.min(u.y0, boxes[i].y0);
        u.x1 = Math.max(u.x1, boxes[i].x1); u.y1 = Math.max(u.y1, boxes[i].y1);
    }
    return u;
}
// move a layer by d (comp px) at the playhead, whatever its parent
function wfMoveBy(layer, d) {
    var t = wfComp().time;
    var pos = wfTProp(layer, "position");
    if (!pos || (Math.abs(d[0]) < WF_EPS && Math.abs(d[1]) < WF_EPS)) return;
    var a = wfAnchorComp(layer, t);
    var tgt = wfCompToParent(layer, [a[0] + d[0], a[1] + d[1]], t);
    var cur = wfGet(pos);
    var nv = cur.slice(); nv[0] = tgt[0]; nv[1] = tgt[1];
    wfSet(pos, nv);
}

// ---------------------------------------------------------------- keyframe interpolation
// key scope: 0 = every key of the selected layers' animated properties, 1 = keys at the playhead (half a frame)
function wfKeyTargets(scope, withEffects) {
    var out = [];
    var ls = wfSel(1);
    var t = wfComp().time, hf = wfFrame() * 0.5 + WF_EPS;
    for (var i = 0; i < ls.length; i++) {
        var ps = wfAllProps(ls[i], withEffects !== false);
        for (var j = 0; j < ps.length; j++) {
            var n = wfKeys(ps[j]);
            for (var k = 1; k <= n; k++) {
                if (Number(scope) === 1 && Math.abs(ps[j].keyTime(k) - t) > hf) continue;
                out.push({p: ps[j], k: k});
            }
        }
    }
    return out;
}
function wfDims(p) { var v = p.value; return Array.isArray(v) ? (p.name === "Position" || p.name === "Anchor Point" ? 1 : v.length) : 1; }
function wfEaseKeys(scope, inInf, outInf, inSpeed, outSpeed) {
    var tg = wfKeyTargets(scope);
    for (var i = 0; i < tg.length; i++) {
        var p = tg[i].p, k = tg[i].k, d = Math.max(1, wfDims(p));
        var a = [], b = [];
        for (var j = 0; j < d; j++) {
            a.push(new KeyframeEase(inSpeed || 0, wfClamp(inInf, 0.1, 100)));
            b.push(new KeyframeEase(outSpeed || 0, wfClamp(outInf, 0.1, 100)));
        }
        try { p.setInterpolationTypeAtKey(k, "bezier"); } catch (err) { }
        p.setTemporalEaseAtKey(k, a, b);
    }
    return tg.length;
}
function wfInterp(scope, type) {
    var tg = wfKeyTargets(scope);
    for (var i = 0; i < tg.length; i++) tg[i].p.setInterpolationTypeAtKey(tg[i].k, type);
    return tg.length;
}
function wfReverseKeys() {
    var ls = wfSel(1), n = 0;
    for (var i = 0; i < ls.length; i++) {
        var ps = wfAllProps(ls[i], true);
        for (var j = 0; j < ps.length; j++) {
            var l = wfKeyList(ps[j]);
            if (l.length < 2) continue;
            var t0 = l[0].t, t1 = l[l.length - 1].t;
            var r = l.map(function (q) { return {t: t0 + t1 - q.t, v: q.v, ein: q.eout, eout: q.ein}; });
            wfWriteKeys(ps[j], r);
            n++;
        }
    }
    return n;
}
function wfKeyAll(withEffects) {
    var ls = wfSel(1), t = wfComp().time, n = 0;
    for (var i = 0; i < ls.length; i++) {
        var ps = wfAllProps(ls[i], withEffects === true);
        for (var j = 0; j < ps.length; j++) {
            if (ps[j] === ls[i].sourceText) continue;
            ps[j].setValueAtTime(t, ps[j].valueAtTime(t)); n++;
        }
    }
    return n;
}
function wfDeleteKeysAt() {
    var tg = wfKeyTargets(1).reverse();
    for (var i = 0; i < tg.length; i++) tg[i].p.removeKey(tg[i].k);
    return tg.length;
}

// ---------------------------------------------------------------- timing
function wfStagger(frames, order) {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    if (order === 1) ls.reverse();
    var f = wfFrame();
    var base = ls[0].inPoint;
    for (var i = 0; i < ls.length; i++) wfShiftLayer(ls[i], base + i * frames * f - ls[i].inPoint);
    return ls.length;
}
function wfSequence(overlapFrames) {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    var f = wfFrame();
    var t = ls[0].inPoint;
    for (var i = 0; i < ls.length; i++) {
        var len = ls[i].outPoint - ls[i].inPoint;
        wfShiftLayer(ls[i], t - ls[i].inPoint);
        t += len - overlapFrames * f;
    }
    return ls.length;
}
function wfTrimIn() { var ls = wfSel(1), t = wfComp().time; ls.forEach(function (l) { if (t < l.outPoint) l.inPoint = t; }); return ls.length; }
function wfTrimOut() { var ls = wfSel(1), t = wfComp().time; ls.forEach(function (l) { if (t > l.inPoint) l.outPoint = t; }); return ls.length; }
function wfMoveInToPlayhead() { var ls = wfSel(1), t = wfComp().time; ls.forEach(function (l) { wfShiftLayer(l, t - l.inPoint); }); return ls.length; }
function wfFitCompToLayers() {
    var c = wfComp(), ls = wfLayers(c), e = 0;
    ls.forEach(function (l) { e = Math.max(e, l.outPoint); });
    if (e > 0) c.duration = e;
    return e;
}
function wfNextKey(dir) {
    var c = wfComp(), t = c.time, best = null;
    var ls = (c.selectedLayers && c.selectedLayers.length) ? c.selectedLayers : wfLayers(c);
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var n = wfKeys(p);
            for (var k = 1; k <= n; k++) {
                var kt = p.keyTime(k);
                if (dir > 0 && kt > t + WF_EPS && (best === null || kt < best)) best = kt;
                if (dir < 0 && kt < t - WF_EPS && (best === null || kt > best)) best = kt;
            }
        });
    });
    if (best !== null) c.time = best;
    return best;
}

// ---------------------------------------------------------------- layers
function wfCenter(mode) {
    var c = wfComp(), ls = wfSel(1);
    ls.forEach(function (l) {
        var b = wfBounds(l, mode);
        wfMoveBy(l, [c.width / 2 - (b.x0 + b.x1) / 2, c.height / 2 - (b.y0 + b.y1) / 2]);
    });
    return ls.length;
}
// put the anchor at fraction (fx, fy) of the layer's own box and keep the layer where it is on screen
function wfSetAnchorFrac(layer, fx, fy, mode, keepPosition) {
    var b = wfLocalBounds(layer, mode);
    var na = [b.x0 + (b.x1 - b.x0) * fx, b.y0 + (b.y1 - b.y0) * fy];
    wfSetAnchor(layer, na, keepPosition);
    return na;
}
function wfSetAnchor(layer, na, keepPosition) {
    var c = wfComp(), t = c.time;
    var ap = wfTProp(layer, "anchorPoint"), pos = wfTProp(layer, "position");
    var cur = wfGet(ap);
    var da = [na[0] - Number(cur[0]), na[1] - Number(cur[1])];
    if (Math.abs(da[0]) < WF_EPS && Math.abs(da[1]) < WF_EPS) return;
    var xf = bxXform(layer, t);
    var np = bxLayerToComp(xf, na);              // in the parent's space
    var dp = [np[0] - xf.p[0], np[1] - xf.p[1]];
    wfOffsetProp(ap, da);
    if (keepPosition !== false && pos) wfOffsetProp(pos, dp);
}
function wfNullParent() {
    var c = wfComp(), ls = wfSel(1), t = c.time;
    var bs = ls.map(function (l) { return wfBounds(l, 0); });
    var u = wfUnion(bs);
    var n = c.layers.addNull(false);
    n.name = "Control";
    wfSet(n.position, [(u.x0 + u.x1) / 2, (u.y0 + u.y1) / 2]);
    var top = Math.min.apply(null, ls.map(function (l) { return l.index; }));
    n.moveTo(top);
    ls.forEach(function (l) {
        if (wfParent(l)) return;
        var keepP = wfToComp(l, bxPropAt(l, "anchorPoint", t, [0, 0]), t);
        l.parent = n;
        var np = wfCompToParent(l, keepP, t);
        var pos = wfTProp(l, "position"), cur = wfGet(pos), v = cur.slice(); v[0] = np[0]; v[1] = np[1];
        if (wfKeys(pos) === 0) pos.setValue(v); else wfOffsetProp(pos, [np[0] - Number(cur[0]), np[1] - Number(cur[1])]);
    });
    return n;
}
function wfReverseOrder() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    var idx = ls.map(function (l) { return l.index; });
    for (var i = 0; i < ls.length; i++) ls[ls.length - 1 - i].moveTo(idx[i]);
    return ls.length;
}
function wfSortLayers(key) {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    var idx = ls.map(function (l) { return l.index; });
    var t = wfComp().time;
    var val = function (l) {
        if (key === "in") return l.inPoint;
        if (key === "name") return String(l.name).toLowerCase();
        var a = wfAnchorComp(l, t);
        return key === "y" ? a[1] : a[0];
    };
    var s = ls.slice().sort(function (a, b) { var x = val(a), y = val(b); return x < y ? -1 : x > y ? 1 : 0; });
    for (var i = 0; i < s.length; i++) s[i].moveTo(idx[i]);
    return s.length;
}
function wfShuffle(seed) {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    var idx = ls.map(function (l) { return l.index; });
    var r = wfRand(seed || Date.now());
    var s = ls.slice();
    for (var i = s.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var q = s[i]; s[i] = s[j]; s[j] = q; }
    for (var k = 0; k < s.length; k++) s[k].moveTo(idx[k]);
    return s.length;
}
function wfFit(mode, fill) {
    var c = wfComp(), ls = wfSel(1);
    ls.forEach(function (l) {
        var b = wfBounds(l, mode);
        var w = b.x1 - b.x0, h = b.y1 - b.y0;
        if (w < 1 || h < 1) return;
        var k = fill ? Math.max(c.width / w, c.height / h) : Math.min(c.width / w, c.height / h);
        var sc = wfTProp(l, "scale"), v = wfGet(sc).slice();
        for (var i = 0; i < v.length; i++) v[i] = Number(v[i]) * k;
        wfSet(sc, v);
        var b2 = wfBounds(l, mode);
        wfMoveBy(l, [c.width / 2 - (b2.x0 + b2.x1) / 2, c.height / 2 - (b2.y0 + b2.y1) / 2]);
    });
    return ls.length;
}
function wfDuplicate(n) {
    var ls = wfSel(1), out = [];
    ls.forEach(function (l) { for (var i = 0; i < (n || 1); i++) out.push(l.duplicate()); });
    return out;
}
function wfToggle(prop) { var ls = wfSel(1); ls.forEach(function (l) { l[prop] = !l[prop]; }); return ls.length; }

// ---------------------------------------------------------------- align and distribute
// edge: "left" | "hcenter" | "right" | "top" | "vcenter" | "bottom"; target: 0 selection, 1 comp, 2 title safe,
// 3 action safe, 4 first selected, 5 last selected
function wfTargetBox(target, ls, bs) {
    var c = wfComp();
    var T = Number(target);
    if (T === 1) return {x0: 0, y0: 0, x1: c.width, y1: c.height};
    if (T === 2) return {x0: c.width * 0.1, y0: c.height * 0.1, x1: c.width * 0.9, y1: c.height * 0.9};
    if (T === 3) return {x0: c.width * 0.05, y0: c.height * 0.05, x1: c.width * 0.95, y1: c.height * 0.95};
    if (T === 4) return bs[0];
    if (T === 5) return bs[bs.length - 1];
    return wfUnion(bs);
}
function wfAlign(edge, target, mode) {
    var ls = wfSel(1);
    if (ls.length < 2 && (Number(target) === 0 || Number(target) >= 4)) target = 1;
    var bs = ls.map(function (l) { return wfBounds(l, mode); });
    var T = wfTargetBox(target, ls, bs);
    for (var i = 0; i < ls.length; i++) {
        if ((Number(target) === 4 && i === 0) || (Number(target) === 5 && i === ls.length - 1)) continue;
        var b = bs[i], d = [0, 0];
        if (edge === "left") d[0] = T.x0 - b.x0;
        else if (edge === "right") d[0] = T.x1 - b.x1;
        else if (edge === "hcenter") d[0] = (T.x0 + T.x1) / 2 - (b.x0 + b.x1) / 2;
        else if (edge === "top") d[1] = T.y0 - b.y0;
        else if (edge === "bottom") d[1] = T.y1 - b.y1;
        else if (edge === "vcenter") d[1] = (T.y0 + T.y1) / 2 - (b.y0 + b.y1) / 2;
        wfMoveBy(ls[i], d);
    }
    return ls.length;
}
// axis 0 = x, 1 = y; how 0 = centres evenly, 1 = equal gaps, 2 = left/top edges evenly; gap >= 0 forces a gap (px)
function wfDistribute(axis, how, mode, gap, target) {
    var fixed = gap !== undefined && gap !== null && gap >= 0;
    var ls = wfSel(fixed ? 2 : 3, fixed ? "at least 2 layers" : "at least 3 layers (2 with a fixed gap)");
    var bs = ls.map(function (l) { return wfBounds(l, mode); });
    var A = axis === 1 ? "y" : "x";
    var lo = function (b) { return b[A + "0"]; }, hi = function (b) { return b[A + "1"]; };
    var ord = ls.map(function (l, i) { return i; }).sort(function (a, b) { return (lo(bs[a]) + hi(bs[a])) - (lo(bs[b]) + hi(bs[b])); });
    var first = bs[ord[0]], last = bs[ord[ord.length - 1]];
    var c = wfComp();
    var span0 = lo(first), span1 = hi(last);
    if (Number(target) === 1) { span0 = 0; span1 = axis === 1 ? c.height : c.width; }
    var n = ord.length;
    var cur = span0;
    var total = 0;
    ord.forEach(function (i) { total += hi(bs[i]) - lo(bs[i]); });
    var g = (gap !== undefined && gap !== null && gap >= 0) ? gap : (span1 - span0 - total) / (n - 1);
    for (var k = 0; k < n; k++) {
        var i = ord[k], b = bs[i], w = hi(b) - lo(b), want;
        if (how === 1 || (gap !== undefined && gap !== null && gap >= 0)) { want = cur; cur += w + g; }
        else if (how === 2) {
            var e0 = Number(target) === 1 ? span0 : lo(first), e1 = Number(target) === 1 ? span1 - (hi(last) - lo(last)) : lo(last);
            want = e0 + (e1 - e0) * k / (n - 1);
        }
        else {
            var c0 = (lo(first) + hi(first)) / 2, c1 = (lo(last) + hi(last)) / 2;
            if (Number(target) === 1) { c0 = span0 + (hi(first) - lo(first)) / 2; c1 = span1 - (hi(last) - lo(last)) / 2; }
            want = c0 + (c1 - c0) * k / (n - 1) - w / 2;
        }
        var d = want - lo(b);
        wfMoveBy(ls[i], axis === 1 ? [0, d] : [d, 0]);
    }
    return n;
}

// ---------------------------------------------------------------- expressions
var WF_EXPR = [
    {id: "wiggle", label: "Wiggle", prop: "position", code: "wiggle(2, 30)"},
    {id: "wiggleRot", label: "Wiggle Rotation", prop: "rotation", code: "wiggle(1.5, 8)"},
    {id: "loopCycle", label: "Loop Out (cycle)", prop: "", code: "loopOut(\"cycle\")"},
    {id: "loopPing", label: "Loop Out (ping-pong)", prop: "", code: "loopOut(\"pingpong\")"},
    {id: "loopIn", label: "Loop In (cycle)", prop: "", code: "loopIn(\"cycle\")"},
    {id: "spin", label: "Continuous Spin", prop: "rotation", code: "value + time * 90"},
    {id: "pulse", label: "Pulse Scale", prop: "scale", code: "s = 100 + 6 * Math.sin(time * 6.2832); [s, s]"},
    {id: "flicker", label: "Flicker Opacity", prop: "opacity", code: "random(40, 100)"},
    {id: "inertia", label: "Inertial Bounce", prop: "",
     code: "amp = 0.06; freq = 2.5; decay = 6;\nn = 0;\nif (numKeys > 0) { n = nearestKey(time).index; if (key(n).time > time) n--; }\nif (n > 0 && time - key(n).time < 3) {\n  t = time - key(n).time;\n  v = velocityAtTime(key(n).time - thisComp.frameDuration / 10);\n  value + v * amp * Math.sin(freq * t * 2 * Math.PI) / Math.exp(decay * t);\n} else { value; }"},
    {id: "timeOffset", label: "Follow Layer Above (delay)", prop: "", code: "d = 0.1;\nthisComp.layer(index - 1).transform(thisProperty.name).valueAtTime(time - d)"},
    {id: "random", label: "Random Seeded Value", prop: "", code: "seedRandom(index, true); random(value * 0.5, value * 1.5)"},
    {id: "smooth", label: "Smooth", prop: "", code: "smooth(0.2, 5)"},
];
function wfExprByID(id) { for (var i = 0; i < WF_EXPR.length; i++) if (WF_EXPR[i].id === id) return WF_EXPR[i]; return null; }
// apply code to property `prop` (transform name) of the selected layers; returns the first error text, or ""
function wfApplyExpr(prop, code) {
    var ls = wfSel(1), err = "";
    for (var i = 0; i < ls.length; i++) {
        var p = wfTProp(ls[i], prop);
        if (!p) continue;
        p.expression = code;
        try { p.expressionEnabled = true; } catch (e) { }
        var x = "";
        try { x = p.expressionError || ""; } catch (e) { x = ""; }
        if (x && !err) err = WF_TLABEL[prop] + ": " + x;
    }
    return err;
}
function wfClearExpr(scope, onlyDisabled) {
    var ls = wfScope(scope), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "";
            try { e = p.expression || ""; } catch (err) { e = ""; }
            if (!e) return;
            if (onlyDisabled && p.expressionEnabled !== false) return;
            p.expression = ""; n++;
        });
    });
    return n;
}
function wfEnableExpr(scope, yes) {
    var ls = wfScope(scope), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "";
            try { e = p.expression || ""; } catch (err) { e = ""; }
            if (e) { p.expressionEnabled = !!yes; n++; }
        });
    });
    return n;
}

// ---------------------------------------------------------------- effects
var WF_FX = [
    {key: "aurea.blur.gaussian", label: "Gaussian Blur"},
    {key: "aurea.light.glow", label: "Glow"},
    {key: "aurea.color.saturation", label: "Saturation"},
    {key: "aurea.color.exposure", label: "Exposure"},
];
function wfAddEffect(key) {
    var ls = wfSel(1), n = 0, err = "";
    ls.forEach(function (l) { try { l.addEffect(key); n++; } catch (e) { err = (e && e.message) || String(e); } });
    if (!n && err) throw new Error("Could not add " + key + ": " + err);
    return n;
}
function wfRemoveEffects(scope, onlyDisabled) {
    var ls = wfScope(scope), n = 0;
    ls.forEach(function (l) {
        bxEffects(l).slice().reverse().forEach(function (f) { if (!onlyDisabled || f.enabled === false) { f.remove(); n++; } });
    });
    return n;
}
function wfEnableEffects(scope, yes) {
    var ls = wfScope(scope), n = 0;
    ls.forEach(function (l) { bxEffects(l).forEach(function (f) { f.enabled = !!yes; n++; }); });
    return n;
}

// ---------------------------------------------------------------- text tools
function wfTextLayers() {
    var ls = wfSel(1).filter(function (l) { return l.type === "text"; });
    if (!ls.length) throw new Error("Select a text layer first.");
    return ls;
}
function wfDoc(l, t) {
    var st = l.sourceText;
    var d = (st && st.valueAtTime) ? st.valueAtTime(t) : (st ? st.value : null);
    return d ? JSON.parse(JSON.stringify(d)) : {text: String(l.text || "")};
}
function wfClearTextKeys(l) { var st = l.sourceText; if (st) while (wfKeys(st) > 0) st.removeKey(wfKeys(st)); }
function wfGroup(n, dec, sep, dp) {
    var neg = n < 0; n = Math.abs(n);
    var s = n.toFixed(dec);
    var parts = s.split(".");
    var ip = parts[0], out = "";
    for (var i = 0; i < ip.length; i++) { if (i > 0 && (ip.length - i) % 3 === 0 && sep) out += sep; out += ip.charAt(i); }
    if (parts.length > 1) out += (dp || ".") + parts[1];
    return (neg ? "-" : "") + out;
}
// number counter baked as source-text keys (one per frame) from `start` to `end` over [t0, t0 + dur]
function wfCounter(o) {
    var ls = wfTextLayers(), f = wfFrame();
    var steps = Math.max(1, Math.round(o.dur / f));
    ls.forEach(function (l) {
        wfClearTextKeys(l);
        var base = wfDoc(l, o.t0);
        for (var i = 0; i <= steps; i++) {
            var u = i / steps;
            var e = o.ease === 1 ? u * u * (3 - 2 * u) : o.ease === 2 ? 1 - Math.pow(1 - u, 3) : o.ease === 3 ? u * u * u : u;
            var v = o.start + (o.end - o.start) * e;
            var d = JSON.parse(JSON.stringify(base));
            d.text = (o.prefix || "") + wfGroup(v, o.decimals || 0, o.sep, o.dp) + (o.suffix || "");
            l.sourceText.setValueAtTime(o.t0 + i * f, d);
        }
        for (var k = 1; k <= wfKeys(l.sourceText); k++) { try { l.sourceText.setInterpolationTypeAtKey(k, "hold"); } catch (err) { } }
    });
    return ls.length;
}
// typewriter: reveal characters (or words) one key at a time, optional blinking cursor
function wfTypewriter(o) {
    var ls = wfTextLayers(), f = wfFrame();
    ls.forEach(function (l) {
        var base = wfDoc(l, o.t0);
        var full = String(base.text || "");
        wfClearTextKeys(l);
        var units = o.byWord ? full.split(" ") : full.split("");
        var t = o.t0, shown = "";
        var cur = o.cursor || "";
        var put = function (time, s) { var d = JSON.parse(JSON.stringify(base)); d.text = s; l.sourceText.setValueAtTime(time, d); };
        put(t, cur);
        for (var i = 0; i < units.length; i++) {
            shown += (o.byWord && i > 0 ? " " : "") + units[i];
            t += Math.max(f, o.rate > 0 ? 1 / o.rate : f);
            put(t, shown + cur);
        }
        if (cur && o.blink > 0) {
            var half = Math.max(f, 0.5 / o.blink), on = false;
            for (var b = 1; b <= o.blinks * 2; b++) { t += half; put(t, shown + (on ? cur : "")); on = !on; }
        }
        for (var k = 1; k <= wfKeys(l.sourceText); k++) { try { l.sourceText.setInterpolationTypeAtKey(k, "hold"); } catch (err) { } }
    });
    return ls.length;
}

// ---------------------------------------------------------------- command registry
var WF_CMDS = [];
function wfCmd(id, group, label, fn, help) { WF_CMDS.push({id: id, group: group, label: label, fn: fn, help: help || ""}); }
function wfCmdByID(id) { for (var i = 0; i < WF_CMDS.length; i++) if (WF_CMDS[i].id === id) return WF_CMDS[i]; return null; }
var wfOpt = {keyScope: 0, measure: 0, staggerFrames: 2, amount: 10};
function wfLoadOpt() { var o = storage.get("wf.opt", null); if (o && typeof o === "object") for (var k in o) wfOpt[k] = o[k]; }
function wfSaveOpt() { storage.set("wf.opt", wfOpt); }
function wfRun(id) {
    var c = wfCmdByID(id);
    if (!c) throw new Error("Unknown tool " + id + ".");
    var r = c.fn();
    if (typeof r === "string" && r) wfMsg(r);
    else wfMsg(c.label + ": done" + (typeof r === "number" ? " (" + r + ")" : ""));
    var rec = storage.get("wf.recent", []);
    if (!Array.isArray(rec)) rec = [];
    rec = [id].concat(rec.filter(function (x) { return x !== id; })).slice(0, 12);
    storage.set("wf.recent", rec);
    return r;
}
// keyframes
wfCmd("easyEase", "Keyframes", "Easy Ease", function () { return wfEaseKeys(wfOpt.keyScope, 33.33, 33.33); }, "Ease in and out (33%)");
wfCmd("easeIn", "Keyframes", "Easy Ease In", function () { return wfEaseKeys(wfOpt.keyScope, 33.33, 16.67); });
wfCmd("easeOut", "Keyframes", "Easy Ease Out", function () { return wfEaseKeys(wfOpt.keyScope, 16.67, 33.33); });
wfCmd("strongEase", "Keyframes", "Strong Ease (75%)", function () { return wfEaseKeys(wfOpt.keyScope, 75, 75); });
wfCmd("expoEase", "Keyframes", "Expo Ease (90%)", function () { return wfEaseKeys(wfOpt.keyScope, 90, 90); });
wfCmd("linear", "Keyframes", "Linear", function () { return wfInterp(wfOpt.keyScope, "linear"); });
wfCmd("hold", "Keyframes", "Hold", function () { return wfInterp(wfOpt.keyScope, "hold"); });
wfCmd("reverseKeys", "Keyframes", "Reverse Keyframes", function () { return wfReverseKeys(); });
wfCmd("keyAll", "Keyframes", "Key All Transforms At Playhead", function () { return wfKeyAll(false); });
wfCmd("deleteKeysAt", "Keyframes", "Delete Keys At Playhead", function () { return wfDeleteKeysAt(); });
wfCmd("nextKey", "Keyframes", "Go To Next Keyframe", function () { var t = wfNextKey(1); return t === null ? "No later keyframe." : "At " + t.toFixed(2) + " s"; });
wfCmd("prevKey", "Keyframes", "Go To Previous Keyframe", function () { var t = wfNextKey(-1); return t === null ? "No earlier keyframe." : "At " + t.toFixed(2) + " s"; });
// timing
wfCmd("stagger", "Timing", "Stagger Layers", function () { return wfStagger(wfOpt.staggerFrames, 0); }, "Offsets by the stagger frames setting");
wfCmd("staggerRev", "Timing", "Stagger Layers (reverse)", function () { return wfStagger(wfOpt.staggerFrames, 1); });
wfCmd("sequence", "Timing", "Sequence Layers", function () { return wfSequence(0); });
wfCmd("trimIn", "Timing", "Trim In To Playhead", function () { return wfTrimIn(); });
wfCmd("trimOut", "Timing", "Trim Out To Playhead", function () { return wfTrimOut(); });
wfCmd("moveIn", "Timing", "Move Layer Start To Playhead", function () { return wfMoveInToPlayhead(); });
wfCmd("fitComp", "Timing", "Comp Length To Last Layer", function () { return "Duration " + wfFitCompToLayers().toFixed(2) + " s"; });
// layers
wfCmd("center", "Layers", "Centre In Comp", function () { return wfCenter(wfOpt.measure); });
wfCmd("anchorCenter", "Layers", "Anchor To Centre", function () { var ls = wfSel(1); ls.forEach(function (l) { wfSetAnchorFrac(l, 0.5, 0.5, wfOpt.measure, true); }); return ls.length; });
wfCmd("anchorBottom", "Layers", "Anchor To Bottom Centre", function () { var ls = wfSel(1); ls.forEach(function (l) { wfSetAnchorFrac(l, 0.5, 1, wfOpt.measure, true); }); return ls.length; });
wfCmd("fitComp2", "Layers", "Fit To Comp", function () { return wfFit(wfOpt.measure, false); });
wfCmd("fillComp", "Layers", "Fill Comp", function () { return wfFit(wfOpt.measure, true); });
wfCmd("nullParent", "Layers", "Null Parent For Selection", function () { wfNullParent(); return "Null added"; });
wfCmd("duplicate", "Layers", "Duplicate", function () { return wfDuplicate(1).length; });
wfCmd("toggle3D", "Layers", "Toggle 3D", function () { return wfToggle("threeD"); });
wfCmd("toggleLock", "Layers", "Toggle Lock", function () { return wfToggle("locked"); });
wfCmd("toggleVis", "Layers", "Toggle Visibility", function () { return wfToggle("enabled"); });
wfCmd("reverseOrder", "Layers", "Reverse Layer Order", function () { return wfReverseOrder(); });
wfCmd("sortX", "Layers", "Sort Layers Left To Right", function () { return wfSortLayers("x"); });
wfCmd("sortIn", "Layers", "Sort Layers By In Point", function () { return wfSortLayers("in"); });
wfCmd("addText", "Create", "New Text", function () { var l = wfComp().layers.addText("Text"); return "Added " + l.name; });
wfCmd("addSolid", "Create", "New Solid", function () { var c = wfComp(); c.layers.addSolid([0.2, 0.2, 0.22], "Solid", c.width, c.height); return "Solid added"; });
wfCmd("addShape", "Create", "New Shape", function () { wfComp().layers.addShape("roundedSquare"); return "Shape added"; });
wfCmd("addNull", "Create", "New Null", function () { wfComp().layers.addNull(false); return "Null added"; });
wfCmd("addCamera", "Create", "New Camera", function () { wfComp().layers.addCamera(); return "Camera added"; });
wfCmd("addLight", "Create", "New Light", function () { wfComp().layers.addLight("point"); return "Light added"; });
wfCmd("addAdjust", "Create", "New Adjustment Solid", function () { var c = wfComp(); var l = c.layers.addSolid([1, 1, 1], "Adjustment", c.width, c.height); try { l.opacity.setValue(100); } catch (e) { } return "Solid added (set its blend to adjustment in the layer panel)"; });
// align
wfCmd("alignL", "Align", "Align Left", function () { return wfAlign("left", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("alignH", "Align", "Align Horizontal Centres", function () { return wfAlign("hcenter", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("alignR", "Align", "Align Right", function () { return wfAlign("right", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("alignT", "Align", "Align Top", function () { return wfAlign("top", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("alignV", "Align", "Align Vertical Centres", function () { return wfAlign("vcenter", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("alignB", "Align", "Align Bottom", function () { return wfAlign("bottom", wfOpt.alignTarget || 0, wfOpt.measure); });
wfCmd("distH", "Align", "Distribute Horizontally", function () { return wfDistribute(0, 0, wfOpt.measure); });
wfCmd("distV", "Align", "Distribute Vertically", function () { return wfDistribute(1, 0, wfOpt.measure); });
// expressions
WF_EXPR.forEach(function (e) {
    wfCmd("x_" + e.id, "Expressions", e.label, function () {
        var prop = e.prop || wfOpt.exprProp || "position";
        var err = wfApplyExpr(prop, e.code);
        return err ? "Expression error, " + err : e.label + " on " + WF_TLABEL[prop];
    });
});
wfCmd("clearExpr", "Expressions", "Remove Expressions", function () { return wfClearExpr(0, false); });
// effects
WF_FX.forEach(function (f) { wfCmd("fx_" + f.key.split(".").pop(), "Effects", f.label, function () { return wfAddEffect(f.key); }); });
wfCmd("fxOff", "Effects", "Disable Effects", function () { return wfEnableEffects(0, false); });
wfCmd("fxOn", "Effects", "Enable Effects", function () { return wfEnableEffects(0, true); });
wfCmd("fxClear", "Effects", "Remove Effects", function () { return wfRemoveEffects(0, false); });
// text
wfCmd("textUpper", "Text", "Text To Upper Case", function () { var ls = wfTextLayers(); ls.forEach(function (l) { var d = wfDoc(l, wfComp().time); d.text = String(d.text).toUpperCase(); wfSet(l.sourceText, d); }); return ls.length; });
wfCmd("textLower", "Text", "Text To Lower Case", function () { var ls = wfTextLayers(); ls.forEach(function (l) { var d = wfDoc(l, wfComp().time); d.text = String(d.text).toLowerCase(); wfSet(l.sourceText, d); }); return ls.length; });
wfCmd("splitLines", "Text", "Split Text Into Lines", function () {
    var ls = wfTextLayers(), n = 0, t = wfComp().time;
    ls.forEach(function (l) {
        var d = wfDoc(l, t), lines = String(d.text).split("\n");
        if (lines.length < 2) return;
        var lh = (Number(d.fontSize) || Number(l.fontSize) || 72) * 1.2;
        for (var i = lines.length - 1; i >= 0; i--) {
            var c = l.duplicate();
            var dd = JSON.parse(JSON.stringify(d)); dd.text = lines[i];
            wfClearTextKeys(c); c.sourceText.setValue(dd);
            c.name = lines[i].slice(0, 30) || ("Line " + (i + 1));
            wfMoveBy(c, [0, (i - (lines.length - 1) / 2) * lh]);
            n++;
        }
        l.enabled = false;
    });
    return n;
});
function wfSearch(q, extra) {
    q = String(q || "").toLowerCase().trim();
    var words = q.split(" ").filter(function (w) { return w.length; });
    var pool = WF_CMDS.map(function (c) { return {id: "cmd:" + c.id, label: c.label, detail: c.group + (c.help ? " - " + c.help : "")}; });
    if (extra) pool = pool.concat(extra);
    if (!words.length) return pool.slice(0, 200);
    var out = [];
    pool.forEach(function (it) {
        var hay = (it.label + " " + it.detail).toLowerCase(), score = 0, ok = true;
        words.forEach(function (w) {
            var i = hay.indexOf(w);
            if (i < 0) ok = false;
            else score += (i === 0 ? 3 : (hay.charAt(i - 1) === " " ? 2 : 1));
        });
        if (ok) out.push({it: it, s: score});
    });
    out.sort(function (a, b) { return b.s - a.s; });
    return out.slice(0, 200).map(function (x) { return x.it; });
}
// ---------------------------------------------------------------- animation capture and apply
// capture the transform animation of a layer: keys relative to its first key time, plus static values
function wfCaptureAnim(layer, withStatic) {
    var a = {props: {}, start: null, length: 0, name: layer.name};
    var names = wfTNames(layer);
    var t0 = null, t1 = null;
    names.forEach(function (n) {
        var p = wfTProp(layer, n); if (!p) return;
        var l = wfKeyList(p);
        if (l.length) { t0 = t0 === null ? l[0].t : Math.min(t0, l[0].t); t1 = t1 === null ? l[l.length - 1].t : Math.max(t1, l[l.length - 1].t); }
    });
    names.forEach(function (n) {
        var p = wfTProp(layer, n); if (!p) return;
        var l = wfKeyList(p);
        var e = ""; try { e = p.expression || ""; } catch (err) { e = ""; }
        if (l.length) a.props[n] = {keys: l.map(function (k) { return {t: k.t - t0, v: k.v, ein: k.ein, eout: k.eout}; }), expr: e};
        else if (withStatic || e) a.props[n] = {value: p.value, expr: e};
    });
    a.length = t1 === null ? 0 : t1 - t0;
    return a;
}
// apply at time t0. relative: position keys are offset so the first key lands on the layer's current position
// (and rotation and anchor likewise), scale and opacity stay absolute. speed scales the timing.
function wfApplyAnim(anim, layers, t0, relative, speed) {
    var sp = speed > 0 ? speed : 1, n = 0;
    layers.forEach(function (l) {
        Object.keys(anim.props).forEach(function (name) {
            var p = wfTProp(l, name), src = anim.props[name];
            if (!p) return;
            if (src.keys) {
                var cur = p.valueAtTime(t0);
                var off = null;
                if (relative && (name === "position" || name === "anchorPoint" || name === "rotation")) {
                    var f = src.keys[0].v;
                    off = Array.isArray(f) ? f.map(function (x, i) { return Number(cur[i] !== undefined ? cur[i] : 0) - Number(x); }) : Number(cur) - Number(f);
                }
                var keys = src.keys.map(function (k) {
                    var v = k.v;
                    if (off !== null) v = Array.isArray(v) ? v.map(function (x, i) { return Number(x) + (off[i] || 0); }) : Number(v) + off;
                    if (Array.isArray(v) && Array.isArray(cur) && v.length !== cur.length) v = cur.map(function (c, i) { return v[i] !== undefined ? v[i] : c; });
                    return {t: t0 + k.t / sp, v: v, ein: k.ein, eout: k.eout};
                });
                wfWriteKeys(p, keys);
            } else if (src.value !== undefined && wfKeys(p) === 0 && !relative) {
                try { p.setValue(src.value); } catch (err) { }
            }
            if (src.expr) { p.expression = src.expr; }
            n++;
        });
    });
    return n;
}
function wfParseValue(text, like) {
    var parts = String(text).split(",").map(function (x) { return Number(x.trim()); });
    if (parts.some(function (x) { return !isFinite(x); })) throw new Error("Type numbers separated by commas, for example 960, 540.");
    if (Array.isArray(like)) return like.map(function (c, i) { return parts[i] !== undefined ? parts[i] : (parts.length === 1 ? parts[0] : c); });
    return parts[0];
}
wfLoadOpt();
"""


def controls():
    """Control constructors shared by the workflow panels."""
    T = lambda i, label, d="", ph="", **k: dict(id=i, type="text", label=label, default=d, placeholder=ph, **k)
    BT = lambda i, label, fn, st="secondary": dict(id=i, type="button", label=label, onClick=fn, style=st)
    RU = lambda i, label, d=0, unit="", step=0, **k: dict(id=i, type="ruler", label=label, default=d, unit=unit, step=step, **k)
    SL = lambda i, label, mn, mx, d, step=0, unit="", **k: dict(id=i, type="slider", label=label, min=mn, max=mx, default=d, step=step, unit=unit, **k)
    TG = lambda i, label, d=False, **k: dict(id=i, type="toggle", label=label, default=d, **k)
    CH = lambda i, label, opts, d=0, **k: dict(id=i, type="choice", label=label, options=list(opts), default=d, **k)
    CO = lambda i, label, d="#FFFFFF", **k: dict(id=i, type="color", label=label, default=d, **k)
    L = lambda i, label, fn, **k: dict(id=i, type="list", label=label, items=[], onSelect=fn, **k)
    LB = lambda i, text: dict(id=i, type="label", text=text)
    ROW = lambda i, *ch: dict(id=i, type="row", children=list(ch))
    COL = lambda i, *ch: dict(id=i, type="column", children=list(ch))
    SEC = lambda i, title, *ch, collapsed=False: dict(id=i, type="section", title=title, collapsed=collapsed, children=list(ch))
    TABS = lambda i, *ch: dict(id=i, type="tabs", children=list(ch))
    return dict(T=T, BT=BT, RU=RU, SL=SL, TG=TG, CH=CH, CO=CO, L=L, LB=LB, ROW=ROW, COL=COL, SEC=SEC, TABS=TABS)


MEASURE_OPTS = ["Automatic (layer size, else rendered pixels)", "Rendered Pixels", "Layer Size Only"]
SCOPE_OPTS = ["Selected Layers", "All Layers In Comp"]
PROP_IDS = ["position", "scale", "rotation", "opacity", "anchorPoint"]
PROP_LABELS = ["Position", "Scale", "Rotation", "Opacity", "Anchor Point"]


def command_list():
    """(id, group, label) for every registry command, read from WF_JS so panels and scripts stay in step."""
    import re
    out = []
    for m in re.finditer(r'wfCmd\("(\w+)", "(\w+)", "([^"]+)"', WF_JS):
        out.append(m.groups())
    for m in re.finditer(r'\{id: "(\w+)", label: "([^"]+)", prop', WF_JS):
        out.append(("x_" + m.group(1), "Expressions", m.group(2)))
    for m in re.finditer(r'\{key: "aurea\.\w+\.(\w+)", label: "([^"]+)"\}', WF_JS):
        out.append(("fx_" + m.group(1), "Effects", m.group(2)))
    return out
