"""Animation panels (part 1): ChronoKeys (retime keys, keys locked to layer in / out), Flow (cubic curve library and
editor applied to keyframe ease, with exact overshoot by curve splitting), Keyfast (one-click eased animations,
stagger, overshoot, reverse, wipes) and Loopy (seamless loops, live or baked, and loop generators).

The shared AN_JS engine converts between a normalised cubic bezier (x1, y1, x2, y2) and AE style temporal ease
(influence %, speed in units per second, per dimension, or along the path for position), splits a bezier at its
value extrema with de Casteljau so that curves leaving 0..1 are reproduced exactly with an extra key, evaluates
curves and non-cubic eases (elastic, bounce, spring) for baking, and samples properties over time.
"""
import io
from px_common import fx
from ws_common import WF_JS, controls

EFFECTS = []


def panel_fx(slug, name, orig, desc, script, panels, actions, permissions=None, files=None):
    return fx(slug, name, orig, "Tools", desc, [], [], kind="panel", script=script,
              ui={"panels": panels, "actions": actions}, permissions=permissions or {}, files=files or {})


def std_actions(prefix, title, panel, icon, extra=()):
    a = [{"id": prefix + "Open", "title": title, "placement": "editor.menu", "panel": panel},
         {"id": prefix + "BarA", "title": title, "placement": "layer.toolbar", "icon": icon, "panel": panel}]
    return a + list(extra)


PROP_OPTS = ["All Animated Properties", "Position", "Scale", "Rotation", "Opacity", "Anchor Point", "Effect Properties"]

# ================================================================================================= shared engine
AN_JS = r"""
// ---- animation shared ----
var AN_PIDS = ["position", "scale", "rotation", "opacity", "anchorPoint"];
function anProps(layer, which, animatedOnly) {
    var out = [];
    var add = function (p) { if (p && (!animatedOnly || wfKeys(p) > 0)) out.push(p); };
    which = Number(which) || 0;
    if (which === 0) wfAllProps(layer, true).forEach(add);
    else if (which === 6) wfEffectProps(layer).forEach(add);
    else add(wfTProp(layer, AN_PIDS[which - 1]));
    return out;
}
function anIsSpatial(p) { return p.name === "Position" || p.name === "Anchor Point"; }
function anDims(p, v) { return !Array.isArray(v) ? 1 : (anIsSpatial(p) ? 1 : v.length); }
// value change of a segment, per ease dimension (spatial: along the straight path)
function anDelta(p, a, b) {
    if (!Array.isArray(a)) return [Number(b) - Number(a)];
    if (anIsSpatial(p)) { var s = 0; for (var i = 0; i < a.length; i++) s += Math.pow(Number(b[i]) - Number(a[i]), 2); return [Math.sqrt(s)]; }
    return a.map(function (x, i) { return Number(b[i]) - Number(x); });
}
function anMix(a, b, u) {
    if (!Array.isArray(a)) return Number(a) + (Number(b) - Number(a)) * u;
    return a.map(function (x, i) { return Number(x) + (Number(b[i]) - Number(x)) * u; });
}
function anEaseOf(arr, n, fallback) {
    var out = [];
    for (var i = 0; i < n; i++) {
        var e = arr && arr[Math.min(i, arr.length - 1)];
        out.push(e ? new KeyframeEase(wfNum(e.speed, 0), wfClamp(wfNum(e.influence, 16.67), 0.1, 100)) : new KeyframeEase(0, fallback || 16.67));
    }
    return out;
}
// ---- cubic bezier (0,0) (x1,y1) (x2,y2) (1,1)
function anBx(c, s) { var u = 1 - s; return 3 * u * u * s * c[0] + 3 * u * s * s * c[2] + s * s * s; }
function anBy(c, s) { var u = 1 - s; return 3 * u * u * s * c[1] + 3 * u * s * s * c[3] + s * s * s; }
function anSolveS(c, x) {
    var lo = 0, hi = 1, s = x;
    for (var i = 0; i < 40; i++) { var v = anBx(c, s); if (Math.abs(v - x) < 1e-7) break; if (v < x) lo = s; else hi = s; s = (lo + hi) / 2; }
    return s;
}
function anCurveY(c, x) { return anBy(c, anSolveS(c, wfClamp(x, 0, 1))); }
// s in (0,1) where dy/ds = 0
function anExtrema(c) {
    var a = 3 * (3 * c[1] - 3 * c[3] + 1), b = 6 * (c[3] - 2 * c[1]), cc = 3 * c[1], out = [];
    if (Math.abs(a) < 1e-9) { if (Math.abs(b) > 1e-9) out.push(-cc / b); }
    else { var d = b * b - 4 * a * cc; if (d >= 0) { var r = Math.sqrt(d); out.push((-b - r) / (2 * a)); out.push((-b + r) / (2 * a)); } }
    return out.filter(function (s) { return s > 0.02 && s < 0.98; }).sort(function (x, y) { return x - y; });
}
// split the curve at s: returns [left, right] as {c: normalised curve, x0, x1, y0, y1} spans in the parent box
function anSplit(c, s) {
    var P = [[0, 0], [c[0], c[1]], [c[2], c[3]], [1, 1]];
    var L = function (a, b) { return [a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s]; };
    var p01 = L(P[0], P[1]), p12 = L(P[1], P[2]), p23 = L(P[2], P[3]);
    var p012 = L(p01, p12), p123 = L(p12, p23), m = L(p012, p123);
    var norm = function (A, B, C, D) {
        var dx = D[0] - A[0], dy = D[1] - A[1];
        if (Math.abs(dy) < 1e-9) dy = 1e-9;
        return {c: [(B[0] - A[0]) / dx, (B[1] - A[1]) / dy, (C[0] - A[0]) / dx, (C[1] - A[1]) / dy], x0: A[0], x1: D[0], y0: A[1], y1: D[1]};
    };
    return [norm(P[0], p01, p012, m), norm(m, p123, p23, P[3])];
}
function anRemoveKeyAt(p, t) {
    for (var k = wfKeys(p); k >= 1; k--) if (Math.abs(p.keyTime(k) - t) < WF_EPS) p.removeKey(k);
}
// write the ease of segment k..k+1 from a curve (no overshoot handling here)
function anWriteSeg(p, k, c) {
    var t0 = p.keyTime(k), t1 = p.keyTime(k + 1), T = Math.max(t1 - t0, 1e-6);
    var v0 = p.keyValue(k), v1 = p.keyValue(k + 1);
    var D = anDelta(p, v0, v1), n = D.length;
    var x1 = wfClamp(c[0], 0.001, 1), x2 = wfClamp(c[2], 0, 0.999);
    var outE = [], inE = [];
    for (var i = 0; i < n; i++) {
        var avg = D[i] / T, y1 = c[1], y2 = c[3];
        if (anIsSpatial(p)) { y1 = Math.max(y1, 0); y2 = Math.min(y2, 1); }
        outE.push(new KeyframeEase(y1 / x1 * avg, x1 * 100));
        inE.push(new KeyframeEase((1 - y2) / (1 - x2) * avg, (1 - x2) * 100));
    }
    try { p.setInterpolationTypeAtKey(k, "bezier"); p.setInterpolationTypeAtKey(k + 1, "bezier"); } catch (err) { }
    var keepIn = anEaseOf(p.keyInTemporalEase(k), n), keepOut = anEaseOf(p.keyOutTemporalEase(k + 1), n);
    p.setTemporalEaseAtKey(k, keepIn, outE);
    p.setTemporalEaseAtKey(k + 1, inE, keepOut);
}
// apply a curve to segment k..k+1; mode 0 clamp to 0..1, 1 speed (1D only, else extra keys), 2 extra keys (exact)
function anApplySeg(p, k, c, mode) {
    var over = c[1] < 0 || c[1] > 1 || c[3] < 0 || c[3] > 1;
    if (!over || mode === 0) {
        if (over) c = [c[0], wfClamp(c[1], 0, 1), c[2], wfClamp(c[3], 0, 1)];
        anWriteSeg(p, k, c); return 0;
    }
    var v0 = p.keyValue(k), v1 = p.keyValue(k + 1);
    if (mode === 1 && !Array.isArray(v0)) { anWriteSeg(p, k, c); return 0; }
    var ex = anExtrema(c);
    if (!ex.length) { anWriteSeg(p, k, c); return 0; }
    var t0 = p.keyTime(k), T = p.keyTime(k + 1) - t0;
    // split at every extremum: pieces in parent space
    var pieces = [{c: c, x0: 0, x1: 1, y0: 0, y1: 1}];
    var cuts = ex.slice();
    var done = [];
    var cur = pieces[0], consumed = 0;
    for (var i = 0; i < cuts.length; i++) {
        var sLocal = (cuts[i] - consumed) / (1 - consumed);
        var sp = anSplit(cur.c, sLocal);
        var map = function (q) {
            return {c: q.c, x0: cur.x0 + q.x0 * (cur.x1 - cur.x0), x1: cur.x0 + q.x1 * (cur.x1 - cur.x0),
                    y0: cur.y0 + q.y0 * (cur.y1 - cur.y0), y1: cur.y0 + q.y1 * (cur.y1 - cur.y0)};
        };
        done.push(map(sp[0]));
        cur = map(sp[1]);
        consumed = cuts[i];
    }
    done.push(cur);
    // insert the inner keys
    for (var j = 0; j < done.length - 1; j++) p.setValueAtTime(t0 + T * done[j].x1, anMix(v0, v1, done[j].y1));
    // ease each piece (indices shift as keys were added)
    for (var q = 0; q < done.length; q++) {
        var kk = p.nearestKeyIndex(t0 + T * done[q].x0);
        anWriteSeg(p, kk, done[q].c);
    }
    return done.length - 1;
}
// read the curve of segment k..k+1 (first dimension)
function anReadSeg(p, k) {
    var t0 = p.keyTime(k), t1 = p.keyTime(k + 1), T = Math.max(t1 - t0, 1e-6);
    var D = anDelta(p, p.keyValue(k), p.keyValue(k + 1))[0];
    var eo = p.keyOutTemporalEase(k), ei = p.keyInTemporalEase(k + 1);
    var o = eo && eo[0] ? eo[0] : {speed: 0, influence: 33.33}, n = ei && ei[0] ? ei[0] : {speed: 0, influence: 33.33};
    var x1 = wfClamp(o.influence / 100, 0, 1), x2 = 1 - wfClamp(n.influence / 100, 0, 1);
    var avg = Math.abs(D) > 1e-9 ? D / T : 0;
    var y1 = avg ? o.speed * x1 / avg : 0, y2 = avg ? 1 - n.speed * (1 - x2) / avg : 1;
    return [x1, y1, x2, y2];
}
// segments to act on: 0 around the playhead, 1 every segment, 2 the one ending at or before the playhead,
// 3 the one starting at or after it
function anSegments(p, which) {
    var n = wfKeys(p), t = wfComp().time, out = [];
    if (n < 2) return out;
    for (var k = 1; k < n; k++) {
        var a = p.keyTime(k), b = p.keyTime(k + 1);
        if (which === 1) out.push(k);
        else if (which === 0 && t >= a - WF_EPS && t <= b + WF_EPS) { out.push(k); break; }
    }
    if (which === 2) { for (var k2 = n - 1; k2 >= 1; k2--) if (p.keyTime(k2 + 1) <= t + WF_EPS) { out.push(k2); break; } }
    if (which === 3) { for (var k3 = 1; k3 < n; k3++) if (p.keyTime(k3) >= t - WF_EPS) { out.push(k3); break; } }
    if (which === 0 && !out.length) { if (t < p.keyTime(1)) out.push(1); else out.push(n - 1); }
    return out;
}
// ---- non-cubic eases for baking (u in 0..1 -> progress)
function anEaseFn(name, u, a, b) {
    var PI = Math.PI;
    if (name === "elasticOut") { if (u <= 0 || u >= 1) return u; var per = 0.3 / Math.max(a, 0.2); return Math.pow(2, -10 * u) * Math.sin((u - per / 4) * (2 * PI) / per) + 1; }
    if (name === "elasticIn") return 1 - anEaseFn("elasticOut", 1 - u, a, b);
    if (name === "bounceOut") {
        var n1 = 7.5625, d1 = 2.75;
        if (u < 1 / d1) return n1 * u * u;
        if (u < 2 / d1) { u -= 1.5 / d1; return n1 * u * u + 0.75; }
        if (u < 2.5 / d1) { u -= 2.25 / d1; return n1 * u * u + 0.9375; }
        u -= 2.625 / d1; return n1 * u * u + 0.984375;
    }
    if (name === "bounceIn") return 1 - anEaseFn("bounceOut", 1 - u, a, b);
    if (name === "spring") { var w = 2 * PI * Math.max(a, 0.3), z = wfClamp(b, 0.02, 0.99); return 1 - Math.exp(-z * w * u * 4) * Math.cos(w * Math.sqrt(1 - z * z) * u * 4); }
    if (name === "steps") { var st = Math.max(1, Math.round(a)); return Math.min(1, Math.floor(u * st + 1e-9) / st); }
    return u;
}
// replace segment k..k+1 by keys every `step` frames following f(u)
function anBakeSeg(p, k, f, step) {
    var t0 = p.keyTime(k), t1 = p.keyTime(k + 1), v0 = p.keyValue(k), v1 = p.keyValue(k + 1);
    var fr = wfFrame() * Math.max(1, step || 1), ts = [], vs = [];
    for (var t = t0 + fr; t < t1 - fr * 0.25; t += fr) { ts.push(t); vs.push(anMix(v0, v1, f((t - t0) / (t1 - t0)))); }
    for (var i = 0; i < ts.length; i++) p.setValueAtTime(ts[i], vs[i]);
    var a = p.nearestKeyIndex(t0), b = p.nearestKeyIndex(t1);
    for (var j = a; j <= b; j++) { try { p.setInterpolationTypeAtKey(j, "linear"); } catch (err) { } }
    return ts.length;
}
// sample property values every frame between t0 and t1
function anSample(p, t0, t1, step) {
    var fr = wfFrame() * Math.max(1, step || 1), out = [];
    for (var t = t0; t <= t1 + 1e-6; t += fr) out.push({t: t, v: p.valueAtTime(t)});
    return out;
}
// write a dense list as keys (replacing all keys of p between the first and last time)
function anWriteDense(p, list, linear) {
    if (!list.length) return;
    var a = list[0].t, b = list[list.length - 1].t;
    for (var k = wfKeys(p); k >= 1; k--) { var t = p.keyTime(k); if (t >= a - WF_EPS && t <= b + WF_EPS) p.removeKey(k); }
    p.setValuesAtTimes(list.map(function (x) { return x.t; }), list.map(function (x) { return x.v; }));
    if (linear) for (var j = 1; j <= wfKeys(p); j++) { var tt = p.keyTime(j); if (tt >= a - WF_EPS && tt <= b + WF_EPS) { try { p.setInterpolationTypeAtKey(j, "linear"); } catch (err) { } } }
}
// try an expression; returns "" when accepted, else the error text (and the expression is removed)
function anTryExpr(p, code) {
    try { p.expression = code; } catch (err) { return String(err && err.message || err); }
    var e = "";
    try { e = String(p.expressionError || ""); } catch (err) { e = ""; }
    if (e) { try { p.expression = ""; } catch (err) { } }
    return e;
}
function anOrderLayers(ls, order) {
    ls = wfSortByIndex(ls);
    if (order === 1) ls.reverse();
    if (order === 2) ls.sort(function (a, b) { return wfGet(a.position)[0] - wfGet(b.position)[0]; });
    if (order === 3) ls.sort(function (a, b) { return wfGet(a.position)[1] - wfGet(b.position)[1]; });
    if (order === 4) { var r = wfRand(7); ls.sort(function () { return r() - 0.5; }); }
    return ls;
}
// numbers in a text, without regular expressions (AureaScript has none)
function anNumbers(s) {
    var out = [], cur = "";
    var flush = function () { if (cur && cur !== "-" && cur !== "." && isFinite(Number(cur))) out.push(Number(cur)); cur = ""; };
    for (var i = 0; i < s.length; i++) {
        var ch = s.charAt(i);
        if ((ch >= "0" && ch <= "9") || ch === ".") cur += ch;
        else if (ch === "-" ) { flush(); cur = "-"; }
        else if ((ch === "e" || ch === "E") && cur && cur !== "-" && cur.indexOf("e") < 0) cur += "e";
        else flush();
    }
    flush();
    return out;
}
function anFirstKey(layer) { var m = 1e9; wfAllProps(layer, true).forEach(function (p) { if (wfKeys(p)) m = Math.min(m, p.keyTime(1)); }); return m < 1e8 ? m : null; }
function anLastKey(layer) { var m = -1e9; wfAllProps(layer, true).forEach(function (p) { var n = wfKeys(p); if (n) m = Math.max(m, p.keyTime(n)); }); return m > -1e8 ? m : null; }
"""


# ================================================================================================= ChronoKeys
CK_JS = r"""
// ---- ChronoKeys ----
function ckTargets() {
    var mode = Number(ui.get("ckMode")), which = Number(ui.get("ckProp"));
    var ls = mode === 0 ? wfLayers() : wfSel(1);
    var out = [];
    ls.forEach(function (l) { if (l.locked) return; anProps(l, mode === 2 ? which : 0, true).forEach(function (p) { out.push({l: l, p: p}); }); });
    return out;
}
function ckPivot(group) {
    var piv = Number(ui.get("ckPivot")), c = wfComp();
    if (piv === 1) return c.time;
    var first = 1e9, last = -1e9, lin = 1e9, lout = -1e9;
    group.forEach(function (g) {
        var n = wfKeys(g.p); first = Math.min(first, g.p.keyTime(1)); last = Math.max(last, g.p.keyTime(n));
        lin = Math.min(lin, g.l.inPoint); lout = Math.max(lout, g.l.outPoint);
    });
    return piv === 0 ? first : piv === 2 ? lin : piv === 3 ? lout : last;
}
// time map t -> pivot + (t - pivot) * k, applied per group (global: one group; layer modes: per layer)
function ckScaleGroup(group, k) {
    if (!group.length || !isFinite(k) || k <= 0) return 0;
    var piv = ckPivot(group), n = 0;
    group.forEach(function (g) {
        var l = wfKeyList(g.p);
        l.forEach(function (key) { key.t = wfRound(piv + (key.t - piv) * k); });
        // keep the speeds right: a key's speed is per second, so scale it by 1/k
        l.forEach(function (key) {
            if (key.ein) key.ein = key.ein.map(function (e) { return {speed: e.speed / k, influence: e.influence}; });
            if (key.eout) key.eout = key.eout.map(function (e) { return {speed: e.speed / k, influence: e.influence}; });
        });
        // keys collapsing on the same frame merge: keep them apart by one frame
        for (var i = 1; i < l.length; i++) if (l[i].t <= l[i - 1].t + WF_EPS) l[i].t = l[i - 1].t + wfFrame();
        wfWriteKeys(g.p, l); n += l.length;
    });
    return n;
}
function ckGroups() {
    var tg = ckTargets(), mode = Number(ui.get("ckMode"));
    if (mode === 0) return [tg];
    var by = {}, order = [];
    tg.forEach(function (g) { if (!by[g.l.id]) { by[g.l.id] = []; order.push(g.l.id); } by[g.l.id].push(g); });
    return order.map(function (id) { return by[id]; });
}
function ckSpan(group) {
    var a = 1e9, b = -1e9;
    group.forEach(function (g) { a = Math.min(a, g.p.keyTime(1)); b = Math.max(b, g.p.keyTime(wfKeys(g.p))); });
    return b - a;
}
function ckApplyFrames(df) {
    var gs = ckGroups(), n = 0, skipped = 0;
    gs.forEach(function (g) {
        var span = ckSpan(g);
        if (span < wfFrame() * 0.5) { skipped++; return; }
        n += ckScaleGroup(g, Math.max(span + df * wfFrame(), wfFrame()) / span);
    });
    wfMsg(n ? "Retimed " + n + " key(s) by " + (df > 0 ? "+" : "") + df + " frame(s)" + (skipped ? " (" + skipped + " group(s) with one key skipped)" : "") : "No animated properties in the target");
}
function ckPlus1() { ckApplyFrames(1); }
function ckMinus1() { ckApplyFrames(-1); }
function ckPlus5() { ckApplyFrames(5); }
function ckMinus5() { ckApplyFrames(-5); }
function ckFrames() { ckApplyFrames(Math.round(Number(ui.get("ckFrames")) || 0)); }
function ckPercent() {
    var k = Number(ui.get("ckPct")) / 100, n = 0;
    ckGroups().forEach(function (g) { n += ckScaleGroup(g, k); });
    wfMsg(n ? "Retimed " + n + " key(s) to " + ui.get("ckPct") + "%" : "No animated properties in the target");
}
function ckFitTo() {
    var target = Math.max(1, Number(ui.get("ckFitFrames"))) * wfFrame(), n = 0;
    ckGroups().forEach(function (g) { var s = ckSpan(g); if (s > WF_EPS) n += ckScaleGroup(g, target / s); });
    wfMsg(n ? "Animation fitted to " + ui.get("ckFitFrames") + " frame(s)" : "No animated properties in the target");
}
// ---- link keys to the layer's in / out
function ckSnap(l) {
    var props = {};
    wfAllProps(l, true).forEach(function (p, i) { if (wfKeys(p)) props[i + ":" + p.name] = wfKeyList(p).map(function (k) { return k.t; }); });
    return {inP: l.inPoint, outP: l.outPoint, props: props};
}
function ckLink() {
    var ls = wfSel(1), db = storage.get("ck.links", {});
    ls.forEach(function (l) { db[l.id] = {mode: Number(ui.get("ckSync")), snap: ckSnap(l)}; });
    storage.set("ck.links", db);
    ckRefresh();
    wfMsg("Linked " + ls.length + " layer(s): " + ["Lock In", "Lock Out", "Stretch", "Protect"][Number(ui.get("ckSync"))]);
}
function ckUnlink() {
    var ls = wfSel(1), db = storage.get("ck.links", {});
    ls.forEach(function (l) { delete db[l.id]; });
    storage.set("ck.links", db); ckRefresh();
    wfMsg("Unlinked " + ls.length + " layer(s)");
}
// map old key time to new for a link mode
function ckMap(t, s, inN, outN, mode) {
    var di = inN - s.inP, dout = outN - s.outP;
    if (mode === 0) return t + di;
    if (mode === 1) return t + dout;
    var L0 = Math.max(s.outP - s.inP, 1e-6), L1 = Math.max(outN - inN, 1e-6);
    if (mode === 2) return inN + (t - s.inP) * L1 / L0;
    // protect: the first half follows the in point, the second half the out point, each keeping its timing
    var mid = (s.inP + s.outP) / 2;
    return t <= mid ? t + di : t + dout;
}
function ckSyncLayer(l, rec) {
    var s = rec.snap, mode = rec.mode, n = 0;
    if (Math.abs(s.inP - l.inPoint) < WF_EPS && Math.abs(s.outP - l.outPoint) < WF_EPS) return 0;
    wfAllProps(l, true).forEach(function (p, i) {
        var times = s.props[i + ":" + p.name];
        if (!times || wfKeys(p) !== times.length) return;
        var list = wfKeyList(p);
        var k = 1;
        if (mode === 2) {
            var L0 = Math.max(s.outP - s.inP, 1e-6), L1 = Math.max(l.outPoint - l.inPoint, 1e-6);
            k = L1 / L0;
        }
        list.forEach(function (key, j) {
            key.t = wfRound(ckMap(times[j], s, l.inPoint, l.outPoint, mode));
            if (k !== 1) {
                if (key.ein) key.ein = key.ein.map(function (e) { return {speed: e.speed / k, influence: e.influence}; });
                if (key.eout) key.eout = key.eout.map(function (e) { return {speed: e.speed / k, influence: e.influence}; });
            }
        });
        for (var q = 1; q < list.length; q++) if (list[q].t <= list[q - 1].t + WF_EPS) list[q].t = list[q - 1].t + wfFrame();
        wfWriteKeys(p, list); n += list.length;
    });
    return n;
}
function ckSync() {
    var db = storage.get("ck.links", {}), n = 0, ls = 0;
    wfLayers().forEach(function (l) {
        var rec = db[l.id];
        if (!rec) return;
        var m = ckSyncLayer(l, rec);
        if (m) { n += m; ls++; }
        rec.snap = ckSnap(l);
    });
    storage.set("ck.links", db);
    wfMsg(ls ? "Synced " + n + " key(s) on " + ls + " layer(s)" : "Linked layers already match their in / out points");
}
function ckTrimSync(which) {
    var t = wfComp().time, ls = wfSel(1), db = storage.get("ck.links", {});
    ls.forEach(function (l) {
        if (!db[l.id]) db[l.id] = {mode: Number(ui.get("ckSync")), snap: ckSnap(l)};
        if (which === 0 && t < l.outPoint) l.inPoint = t;
        if (which === 1 && t > l.inPoint) l.outPoint = t;
    });
    storage.set("ck.links", db);
    ckSync();
}
function ckInHere() { ckTrimSync(0); }
function ckOutHere() { ckTrimSync(1); }
function ckRefresh() {
    var db = storage.get("ck.links", {}), items = [];
    wfLayers().forEach(function (l) {
        var r = db[l.id];
        if (r) items.push({id: String(l.id), label: l.name, detail: ["Lock In", "Lock Out", "Stretch", "Protect"][r.mode] + " | " + (l.outPoint - l.inPoint).toFixed(2) + " s"});
    });
    ui.setItems("ckLinks", items.length ? items : [{id: "none", label: "No linked layers", detail: "Select layers and tap Link"}]);
}
function ckPickLink(id) {
    var l = null;
    wfLayers().forEach(function (x) { if (String(x.id) === String(id)) l = x; });
    if (l) { wfLayers().forEach(function (x) { x.selected = x === l; }); }
}
"""


def chronokeys():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU"))
    retime = SEC("ckTabRe", "Retime",
                 CH("ckMode", "Mode", ["Global (all layers)", "Layer (selected layers)", "Property (selected layers)"], 1),
                 CH("ckProp", "Property (Property mode)", PROP_OPTS, 0),
                 CH("ckPivot", "Pivot", ["First Key", "Playhead", "Layer In", "Layer Out", "Last Key"], 0),
                 ROW("ckR1", BT("ckM5", "-5 f", "ckMinus5"), BT("ckM1", "-1 f", "ckMinus1"),
                     BT("ckP1", "+1 f", "ckPlus1"), BT("ckP5", "+5 f", "ckPlus5")),
                 ROW("ckR2", RU("ckFrames", "Frames", 10, "f", 1), BT("ckFrB", "Add Frames", "ckFrames", "primary")),
                 ROW("ckR3", RU("ckPct", "Percent", 120, "%", 1, min=1), BT("ckPcB", "Scale", "ckPercent", "primary")),
                 ROW("ckR4", RU("ckFitFrames", "Total length", 30, "f", 1, min=1), BT("ckFitB", "Fit", "ckFitTo")),
                 LB("ckHelp1", "Easing is kept: speeds are rescaled so curves keep their shape."))
    sync = SEC("ckTabSync", "Sync",
               CH("ckSync", "Link Mode", ["Lock In (keys follow the in point)", "Lock Out (keys follow the out point)",
                                          "Stretch (keys scale with the duration)",
                                          "Protect (intro follows in, outro follows out)"], 2),
               ROW("ckR5", BT("ckLinkB", "Link Selected", "ckLink", "primary"), BT("ckUnB", "Unlink", "ckUnlink")),
               ROW("ckR6", BT("ckInB", "In To Playhead", "ckInHere"), BT("ckOutB", "Out To Playhead", "ckOutHere")),
               BT("ckSyncB", "Sync After Trimming", "ckSync", "primary"),
               L("ckLinks", "Linked Layers", "ckPickLink"),
               LB("ckHelp2", "Trim linked layers anywhere, then tap Sync; the trim buttons here sync at once."))
    panels = [{"id": "ckMain", "title": "ChronoKeys", "icon": "clock", "placement": ["editor.panel"], "onOpen": "ckRefresh",
               "controls": [c["TABS"]("ckTabs", retime, sync)]}]
    return panel_fx("chronokeys", "ChronoKeys", "ChronoKeys",
                    "Keyframe retiming: add or remove frames, scale by percent or fit to a length, globally, per layer"
                    " or per property, around the first key, playhead, layer in / out or last key, with easing kept."
                    " Link keys to a layer's duration (Lock In, Lock Out, Stretch, Protect) and sync after trimming.",
                    WF_JS + AN_JS + CK_JS, panels, std_actions("ck", "ChronoKeys", "ckMain", "clock"))


EFFECTS.append(chronokeys())


# ================================================================================================= Flow
FLOW_CURVES = [
    # (library, name, x1, y1, x2, y2)
    ("Flow Basics", "Linear", 0, 0, 1, 1),
    ("Flow Basics", "Ease", 0.25, 0.1, 0.25, 1),
    ("Flow Basics", "Ease In", 0.42, 0, 1, 1),
    ("Flow Basics", "Ease Out", 0, 0, 0.58, 1),
    ("Flow Basics", "Ease In Out", 0.42, 0, 0.58, 1),
    ("Flow Basics", "Smooth", 0.33, 0, 0.67, 1),
    ("Flow Basics", "Smooth Slide", 0.7, 0, 0.2, 1),
    ("Flow Basics", "Snappy", 0.2, 0.9, 0.1, 1),
    ("Flow Basics", "Whip", 0.9, 0, 0.1, 1),
    ("Flow Basics", "Long Tail", 0.05, 0.7, 0.1, 1),
    ("Flow Basics", "Slow Start", 0.8, 0, 0.9, 0.6),
    ("Flow Basics", "Standard", 0.4, 0, 0.2, 1),
    ("Flow Basics", "Decelerate", 0, 0, 0.2, 1),
    ("Flow Basics", "Accelerate", 0.4, 0, 1, 1),
    ("Flow Basics", "Anticipate", 0.6, -0.3, 0.7, 1),
    ("Flow Basics", "Overshoot", 0.3, 1.45, 0.55, 1),
    ("Flow Basics", "Anticipate Overshoot", 0.65, -0.4, 0.35, 1.4),
    ("Flow Basics", "Gentle Overshoot", 0.25, 1.15, 0.5, 1),
    ("Classic", "Sine In", 0.12, 0, 0.39, 0),
    ("Classic", "Sine Out", 0.61, 1, 0.88, 1),
    ("Classic", "Sine In Out", 0.37, 0, 0.63, 1),
    ("Classic", "Quad In", 0.11, 0, 0.5, 0),
    ("Classic", "Quad Out", 0.5, 1, 0.89, 1),
    ("Classic", "Quad In Out", 0.45, 0, 0.55, 1),
    ("Classic", "Cubic In", 0.32, 0, 0.67, 0),
    ("Classic", "Cubic Out", 0.33, 1, 0.68, 1),
    ("Classic", "Cubic In Out", 0.65, 0, 0.35, 1),
    ("Classic", "Quart In", 0.5, 0, 0.75, 0),
    ("Classic", "Quart Out", 0.25, 1, 0.5, 1),
    ("Classic", "Quart In Out", 0.76, 0, 0.24, 1),
    ("Classic", "Quint In", 0.64, 0, 0.78, 0),
    ("Classic", "Quint Out", 0.22, 1, 0.36, 1),
    ("Classic", "Quint In Out", 0.83, 0, 0.17, 1),
    ("Classic", "Expo In", 0.7, 0, 0.84, 0),
    ("Classic", "Expo Out", 0.16, 1, 0.3, 1),
    ("Classic", "Expo In Out", 0.87, 0, 0.13, 1),
    ("Classic", "Circ In", 0.55, 0, 1, 0.45),
    ("Classic", "Circ Out", 0, 0.55, 0.45, 1),
    ("Classic", "Circ In Out", 0.85, 0, 0.15, 1),
    ("Classic", "Back In", 0.36, 0, 0.66, -0.56),
    ("Classic", "Back Out", 0.34, 1.56, 0.64, 1),
    ("Classic", "Back In Out", 0.68, -0.6, 0.32, 1.6),
]
FLOW_BAKES = [("Elastic Out", "elasticOut"), ("Elastic In", "elasticIn"), ("Bounce Out", "bounceOut"),
              ("Bounce In", "bounceIn"), ("Spring", "spring"), ("Steps", "steps")]


def curve_png(c, w=360, h=240):
    """Picture of a cubic curve for the Flow panel (dark card, grid, 0..1 box, handles, the curve)."""
    from PIL import Image, ImageDraw
    S = 2
    W, H = w * S, h * S
    im = Image.new("RGB", (W, H), (28, 29, 34))
    d = ImageDraw.Draw(im)
    ymin, ymax = min(0.0, c[1], c[3]) - 0.08, max(1.0, c[1], c[3]) + 0.08
    pad = 18 * S
    X = lambda x: pad + x * (W - 2 * pad)
    Y = lambda y: H - pad - (y - ymin) / (ymax - ymin) * (H - 2 * pad)
    for i in range(5):
        gx = X(i / 4)
        d.line([(gx, Y(ymin + 0.08)), (gx, Y(ymax - 0.08))], fill=(44, 46, 54), width=S)
    for v in (0.0, 0.5, 1.0):
        d.line([(X(0), Y(v)), (X(1), Y(v))], fill=(56, 58, 68) if v != 0.5 else (44, 46, 54), width=S)
    d.line([(X(0), Y(0)), (X(c[0]), Y(c[1]))], fill=(120, 124, 140), width=S)
    d.line([(X(1), Y(1)), (X(c[2]), Y(c[3]))], fill=(120, 124, 140), width=S)
    pts = []
    for i in range(201):
        s = i / 200
        u = 1 - s
        x = 3 * u * u * s * c[0] + 3 * u * s * s * c[2] + s ** 3
        y = 3 * u * u * s * c[1] + 3 * u * s * s * c[3] + s ** 3
        pts.append((X(x), Y(y)))
    d.line(pts, fill=(255, 196, 64), width=4 * S, joint="curve")
    for (hx, hy) in ((c[0], c[1]), (c[2], c[3])):
        r = 6 * S
        d.ellipse([X(hx) - r, Y(hy) - r, X(hx) + r, Y(hy) + r], fill=(90, 200, 255))
    for (hx, hy) in ((0, 0), (1, 1)):
        r = 5 * S
        d.ellipse([X(hx) - r, Y(hy) - r, X(hx) + r, Y(hy) + r], fill=(240, 240, 240))
    im = im.resize((w, h), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def _flow_js():
    import json
    lib = [{"lib": l, "name": n, "c": [x1, y1, x2, y2], "img": "curves/%02d.png" % i} for i, (l, n, x1, y1, x2, y2) in enumerate(FLOW_CURVES)]
    return "var FL_BUILTIN = " + json.dumps(lib) + ";\nvar FL_BAKES = " + json.dumps([{"name": n, "fn": f} for n, f in FLOW_BAKES]) + ";\n" + r"""
// ---- Flow ----
function flLibs() { var l = ["Flow Basics", "Classic"]; return l.concat(storage.get("fl.libnames", ["My Curves"])); }
function flUser() { return storage.get("fl.user", []); }
function flCurve() { return [Number(ui.get("flX1")), Number(ui.get("flY1")), Number(ui.get("flX2")), Number(ui.get("flY2"))]; }
function flSetCurve(c, img) {
    ui.set("flX1", Math.round(c[0] * 1000) / 1000); ui.set("flY1", Math.round(c[1] * 1000) / 1000);
    ui.set("flX2", Math.round(c[2] * 1000) / 1000); ui.set("flY2", Math.round(c[3] * 1000) / 1000);
    flInfo(img);
}
function flCss(c) { return "cubic-bezier(" + c.map(function (v) { return Math.round(v * 1000) / 1000; }).join(", ") + ")"; }
function flNearest(c) {
    var best = 0, bd = 1e9;
    FL_BUILTIN.forEach(function (b, i) { var d = 0; for (var j = 0; j < 4; j++) d += Math.pow(b.c[j] - c[j], 2); if (d < bd) { bd = d; best = i; } });
    return {img: FL_BUILTIN[best].img, name: FL_BUILTIN[best].name, exact: bd < 1e-6};
}
function flInfo(img) {
    var c = flCurve(), near = flNearest(c);
    // pictures are made at build time for the built-in curves; other curves show the closest one plus a text plot
    try { ui.setImage("flImg", img || near.img); } catch (err) { }
    if (!img && near.exact) img = near.img;
    var over = c[1] < 0 || c[1] > 1 || c[3] < 0 || c[3] > 1;
    ui.setText("flInfo", flCss(c) + "  |  out " + Math.round(c[0] * 100) + "%  in " + Math.round((1 - c[2]) * 100) + "%" + (over ? "  |  overshoot" : ""));
    // a 21-point text sparkline of the value curve, for curves without a picture
    var row = "";
    var bars = ["_", ".", ":", "-", "=", "+", "*", "#"];
    for (var i = 0; i <= 20; i++) { var y = anCurveY(c, i / 20); row += bars[Math.max(0, Math.min(7, Math.round((y + 0.1) / 1.2 * 7)))]; }
    ui.setText("flSpark", img ? "" : row + "   (picture: nearest built-in, " + near.name + ")");
}
function flChanged() { flInfo(null); }
function flRefresh() {
    var lib = Number(ui.get("flLib")), name = flLibs()[lib] || "", items = [];
    if (lib < 2) FL_BUILTIN.forEach(function (b, i) { if (b.lib === name) items.push({id: "b" + i, label: b.name, detail: flCss(b.c)}); });
    else flUser().forEach(function (u, i) { if ((u.lib || "My Curves") === name) items.push({id: "u" + i, label: u.name, detail: flCss(u.c)}); });
    FL_BAKES.forEach(function (b, i) { if (lib === 0) items.push({id: "k" + i, label: b.name + " (baked)", detail: "exact, keys every frame"}); });
    ui.setItems("flList", items.length ? items : [{id: "none", label: "Empty library", detail: "Save a curve here"}]);
}
function flLibChanged() { flRefresh(); }
function flTargets() {
    var ls = wfSel(1), which = Number(ui.get("flProp")), segs = Number(ui.get("flSeg")), out = [];
    ls.forEach(function (l) { anProps(l, which, true).forEach(function (p) { if (wfKeys(p) >= 2) out.push({p: p, segs: anSegments(p, segs)}); }); });
    return out;
}
function flApplyCurve(c) {
    var tg = flTargets(), n = 0, extra = 0, mode = Number(ui.get("flOver"));
    tg.forEach(function (g) {
        // from the last segment backwards, so inserted keys do not shift the ones still to do
        g.segs.slice().sort(function (a, b) { return b - a; }).forEach(function (k) { extra += anApplySeg(g.p, k, c.slice(), mode); n++; });
    });
    wfMsg(n ? "Curve applied to " + n + " segment(s)" + (extra ? ", " + extra + " overshoot key(s) added" : "") : "Select layers with at least two keys on the chosen property");
}
function flApply() { flApplyCurve(flCurve()); }
function flBake(fnName) {
    var tg = flTargets(), n = 0, a = Number(ui.get("flBakeA")), b = Number(ui.get("flBakeB"));
    tg.forEach(function (g) {
        g.segs.slice().sort(function (x, y) { return y - x; }).forEach(function (k) {
            anBakeSeg(g.p, k, function (u) { return anEaseFn(fnName, u, a, b); }, Number(ui.get("flBakeStep")));
            n++;
        });
    });
    wfMsg(n ? "Baked " + n + " segment(s)" : "Select layers with at least two keys on the chosen property");
}
function flPick(id) {
    if (!id || id === "none") return;
    if (id.charAt(0) === "k") { var bk = FL_BAKES[Number(id.slice(1))]; if (ui.get("flAuto")) flBake(bk.fn); else ui.setText("flInfo", bk.name + ": tap Apply Baked Curve"); storage.set("fl.lastBake", bk.fn); return; }
    var c, img = null;
    if (id.charAt(0) === "b") { var b = FL_BUILTIN[Number(id.slice(1))]; c = b.c; img = b.img; }
    else { var u = flUser()[Number(id.slice(1))]; if (!u) return; c = u.c; }
    flSetCurve(c, img);
    storage.set("fl.lastBake", "");
    if (ui.get("flAuto")) flApply();
}
function flApplyBaked() { var f = storage.get("fl.lastBake", ""); if (!f) { wfMsg("Pick a baked curve in the Basics library first"); return; } flBake(f); }
function flRead() {
    var ls = wfSel(1), t = wfComp().time;
    for (var i = 0; i < ls.length; i++) {
        var ps = anProps(ls[i], Number(ui.get("flProp")), true);
        for (var j = 0; j < ps.length; j++) {
            if (wfKeys(ps[j]) < 2) continue;
            var segs = anSegments(ps[j], 0);
            if (segs.length) { flSetCurve(anReadSeg(ps[j], segs[0]), null); wfMsg("Read the curve of " + ps[j].name + " on " + ls[i].name); return; }
        }
    }
    wfMsg("No keyed segment found at the playhead");
}
function flSave() {
    var name = String(ui.get("flName") || "").trim() || ("Curve " + (flUser().length + 1));
    var lib = Number(ui.get("flLib")), libs = flLibs(), libName = lib >= 2 ? libs[lib] : "My Curves";
    var u = flUser(); u.push({name: name, lib: libName, c: flCurve()});
    storage.set("fl.user", u);
    if (lib < 2) ui.set("flLib", libs.indexOf("My Curves") >= 0 ? libs.indexOf("My Curves") : 2);
    flRefresh(); wfMsg("Saved \"" + name + "\" to " + libName);
}
function flDelete() {
    var id = ui.get("flList");
    if (!id || String(id).charAt(0) !== "u") { wfMsg("Pick one of your own curves to delete"); return; }
    var u = flUser(); var r = u.splice(Number(String(id).slice(1)), 1);
    storage.set("fl.user", u); flRefresh(); wfMsg("Deleted " + (r[0] ? r[0].name : "curve"));
}
function flNewLib() {
    var name = String(ui.get("flName") || "").trim();
    if (!name) { wfMsg("Type the new library name in the Name field"); return; }
    var names = storage.get("fl.libnames", ["My Curves"]);
    if (names.indexOf(name) < 0) names.push(name);
    storage.set("fl.libnames", names);
    ui.setItems("flLib", flLibs());
    ui.set("flLib", flLibs().indexOf(name)); flRefresh();
    wfMsg("Library \"" + name + "\" created");
}
function flCopy() { clipboard.writeText(flCss(flCurve())); wfMsg("Copied " + flCss(flCurve())); }
function flPaste() {
    var s = String(clipboard.readText() || ""), at = s.indexOf("cubic-bezier");
    var m = anNumbers(at >= 0 ? s.slice(at + 12) : s);
    if (!m || m.length < 4) { wfMsg("The clipboard has no cubic-bezier(x1, y1, x2, y2)"); return; }
    flSetCurve([wfClamp(Number(m[0]), 0, 1), Number(m[1]), wfClamp(Number(m[2]), 0, 1), Number(m[3])], null);
    if (ui.get("flAuto")) flApply();
}
function flMirror() { var c = flCurve(); flSetCurve([1 - c[2], 1 - c[3], 1 - c[0], 1 - c[1]], null); }   // ease in <-> ease out
function flExport() {
    clipboard.writeText(JSON.stringify({format: "flow-aurea", libraries: storage.get("fl.libnames", ["My Curves"]), curves: flUser()}));
    wfMsg("Exported " + flUser().length + " curve(s) to the clipboard");
}
function flImport() {
    var d = null;
    try { d = JSON.parse(String(clipboard.readText() || "")); } catch (err) { d = null; }
    if (!d || d.format !== "flow-aurea" || !Array.isArray(d.curves)) { wfMsg("The clipboard has no Flow library"); return; }
    var u = flUser(), names = storage.get("fl.libnames", ["My Curves"]);
    d.curves.forEach(function (c) { if (c && Array.isArray(c.c) && c.c.length === 4) { u.push({name: String(c.name || "Curve"), lib: String(c.lib || "My Curves"), c: c.c.map(Number)}); if (names.indexOf(String(c.lib || "My Curves")) < 0) names.push(String(c.lib || "My Curves")); } });
    storage.set("fl.user", u); storage.set("fl.libnames", names);
    ui.setItems("flLib", flLibs()); flRefresh();
    wfMsg("Imported " + d.curves.length + " curve(s)");
}
function flInit() { ui.setItems("flLib", flLibs()); flRefresh(); flInfo(null); }
"""


def flow():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, T, RU = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "T", "RU"))
    files = {"curves/%02d.png" % i: curve_png((x1, y1, x2, y2)) for i, (_, _, x1, y1, x2, y2) in enumerate(FLOW_CURVES)}
    editor = SEC("flTabCurve", "Curve",
                 {"id": "flImg", "type": "image", "src": "curves/05.png", "aspect": 1.5},
                 LB("flSpark", ""), LB("flInfo", ""),
                 ROW("flR1", SL("flX1", "Out X", 0, 1, 0.33, 0.01, onChange="flChanged"),
                     SL("flY1", "Out Y", -1, 2, 0, 0.01, onChange="flChanged")),
                 ROW("flR2", SL("flX2", "In X", 0, 1, 0.67, 0.01, onChange="flChanged"),
                     SL("flY2", "In Y", -1, 2, 1, 0.01, onChange="flChanged")),
                 ROW("flR3", BT("flApplyB", "Apply", "flApply", "primary"), BT("flReadB", "Read From Keys", "flRead")),
                 ROW("flR4", BT("flCopyB", "Copy CSS", "flCopy"), BT("flPasteB", "Paste CSS", "flPaste"),
                     BT("flMirB", "Mirror", "flMirror")))
    library = SEC("flTabLib", "Library",
                  CH("flLib", "Library", ["Flow Basics", "Classic", "My Curves"], 0, onChange="flLibChanged"),
                  TG("flAuto", "Apply On Tap", True),
                  L("flList", "Curves", "flPick"),
                  ROW("flR5", T("flName", "Name", "", "curve or library name"), BT("flSaveB", "Save", "flSave", "primary")),
                  ROW("flR6", BT("flDelB", "Delete", "flDelete", "danger"), BT("flNewB", "New Library", "flNewLib")),
                  ROW("flR7", BT("flExpB", "Export", "flExport"), BT("flImpB", "Import", "flImport")))
    target = SEC("flTabTarget", "Target",
                 CH("flSeg", "Segments", ["Around The Playhead", "All Segments", "Ending Before The Playhead",
                                          "Starting After The Playhead"], 0),
                 CH("flProp", "Properties", PROP_OPTS, 0),
                 CH("flOver", "Overshoot (curve outside 0..1)", ["Clamp", "Speed (1D) / Extra Keys (others)",
                                                                  "Extra Keys (exact, every property)"], 1),
                 SEC("flBakeSec", "Baked Curves",
                     LB("flBakeHelp", "Elastic, bounce, spring and steps cannot be one cubic segment: they are baked into keys."),
                     RU("flBakeA", "Frequency / Steps", 1, "", 0.1, min=0.1),
                     RU("flBakeB", "Damping (spring)", 0.25, "", 0.01, min=0.01, max=0.99),
                     RU("flBakeStep", "Key Every (frames)", 1, "f", 1, min=1),
                     BT("flBakeB2", "Apply Baked Curve", "flApplyBaked"), collapsed=True))
    panels = [{"id": "flMain", "title": "Flow", "icon": "wand", "placement": ["editor.panel"], "onOpen": "flInit",
               "controls": [c["TABS"]("flTabs", editor, library, target)]}]
    return panel_fx("flow", "Flow", "Flow",
                    "Curve editor for keyframe easing without the graph editor: cubic curve with live picture, 42"
                    " built-in curves in two libraries, your own libraries (save, delete, export, import), read the"
                    " curve of existing keys, CSS cubic-bezier copy and paste, mirror, apply to the segment at the"
                    " playhead or every segment, exact overshoot and anticipation by splitting the curve with extra"
                    " keys, and baked elastic, bounce, spring and steps.",
                    WF_JS + AN_JS + _flow_js(), panels, std_actions("fl", "Flow", "flMain", "wand"),
                    permissions={"clipboard": True}, files=files)


EFFECTS.append(flow())


# ================================================================================================= Keyfast
KF_JS = r"""
// ---- Keyfast ----
function kfDur() { return Math.max(1, Number(ui.get("kfDur"))) * wfFrame(); }
function kfInf() { return wfClamp(Number(ui.get("kfEase")), 0.1, 100); }
function kfEaseKey(p, t) {
    var k = p.nearestKeyIndex(t), n = anDims(p, p.keyValue(k)), inf = kfInf();
    try { p.setInterpolationTypeAtKey(k, "bezier"); } catch (err) { }
    var a = [], b = [];
    for (var i = 0; i < n; i++) { a.push(new KeyframeEase(0, inf)); b.push(new KeyframeEase(0, inf)); }
    p.setTemporalEaseAtKey(k, a, b);
}
// key a property from `from` to `to` over [t0, t1] with auto ease
function kfKey(p, t0, v0, t1, v1) {
    p.setValueAtTime(t0, v0); p.setValueAtTime(t1, v1);
    kfEaseKey(p, t0); kfEaseKey(p, t1);
}
function kfTimes(l) {
    var c = wfComp(), at = Number(ui.get("kfAt")), out = Number(ui.get("kfDir")) === 1, d = kfDur();
    var t;
    if (at === 0) t = c.time;
    else t = out ? l.outPoint - d : l.inPoint;
    return {t0: wfRound(t), t1: wfRound(t + d), out: out};
}
function kfAnimate(kind) {
    var ls = wfSel(1), dist = Number(ui.get("kfDist")), ang = Number(ui.get("kfAngle")), n = 0;
    ls.forEach(function (l, i) {
        var tm = kfTimes(l), st = Number(ui.get("kfStag")) * wfFrame() * i;
        var t0 = tm.t0 + st, t1 = tm.t1 + st, out = tm.out;
        var go = function (p, rest, other) { if (!p) return; if (out) kfKey(p, t0, rest, t1, other); else kfKey(p, t0, other, t1, rest); n++; };
        var pos = wfGet(l.position), sc = wfGet(l.scale), rot = Number(wfGet(l.rotation)), op = Number(wfGet(l.opacity));
        if (kind === "left") go(l.position, pos, wfAddVec(pos, [-dist, 0]));
        if (kind === "right") go(l.position, pos, wfAddVec(pos, [dist, 0]));
        if (kind === "top") go(l.position, pos, wfAddVec(pos, [0, -dist]));
        if (kind === "bottom") go(l.position, pos, wfAddVec(pos, [0, dist]));
        if (kind === "scaleUp") go(l.scale, sc, sc.map(function (v, j) { return j < 2 ? 0 : v; }));
        if (kind === "scaleDown") go(l.scale, sc, sc.map(function (v, j) { return j < 2 ? Number(v) * 2 : v; }));
        if (kind === "rotate") go(l.rotation, rot, rot - ang);
        if (kind === "fade" || ui.get("kfFadeToo")) go(l.opacity, op, 0);
    });
    wfMsg(n ? (Number(ui.get("kfDir")) ? "Animated out " : "Animated in ") + ls.length + " layer(s)" : "Nothing animated");
}
function kfLeft() { kfAnimate("left"); }
function kfRight() { kfAnimate("right"); }
function kfTop() { kfAnimate("top"); }
function kfBottom() { kfAnimate("bottom"); }
function kfScaleUp() { kfAnimate("scaleUp"); }
function kfScaleDown() { kfAnimate("scaleDown"); }
function kfRotateIn() { kfAnimate("rotate"); }
function kfFade() { kfAnimate("fade"); }
// rotate by a step with eased keys from the playhead
function kfRotBy(deg) {
    var ls = wfSel(1), t0 = wfRound(wfComp().time), t1 = t0 + kfDur();
    ls.forEach(function (l) { var r = Number(l.rotation.valueAtTime(t0)); kfKey(l.rotation, t0, r, t1, r + deg); });
    wfMsg("Rotated " + ls.length + " layer(s) by " + deg + " degrees");
}
function kfRotP() { kfRotBy(Number(ui.get("kfRotStep"))); }
function kfRotM() { kfRotBy(-Number(ui.get("kfRotStep"))); }
function kfStagger() {
    var ls = anOrderLayers(wfSel(2, "at least 2 layers"), Number(ui.get("kfStOrder")));
    var fr = Number(ui.get("kfStFrames")), moveLayers = Number(ui.get("kfStWhat")) === 0, n = 0;
    ls.forEach(function (l, i) {
        var dt = fr * i * wfFrame();
        if (Math.abs(dt) < WF_EPS) return;
        if (moveLayers) wfShiftLayer(l, dt);
        else wfAllProps(l, true).forEach(function (p) { wfShiftKeys(p, -1e9, dt); });
        n++;
    });
    wfMsg("Staggered " + (n + 1) + " layer(s) by " + fr + " frame(s)");
}
function kfEaseAll(kind) {
    var ls = wfSel(1), inf = kfInf(), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var nk = wfKeys(p);
            for (var k = 1; k <= nk; k++) {
                var d = anDims(p, p.keyValue(k));
                try { p.setInterpolationTypeAtKey(k, kind === 3 ? "linear" : kind === 4 ? "hold" : "bezier"); } catch (err) { }
                if (kind >= 3) { n++; continue; }
                var ei = anEaseOf(p.keyInTemporalEase(k), d), eo = anEaseOf(p.keyOutTemporalEase(k), d);
                var a = [], b = [];
                for (var j = 0; j < d; j++) {
                    a.push(kind === 1 ? ei[j] : new KeyframeEase(0, inf));
                    b.push(kind === 0 ? eo[j] : new KeyframeEase(0, inf));
                }
                p.setTemporalEaseAtKey(k, a, b); n++;
            }
        });
    });
    wfMsg(n ? n + " key(s) set" : "No keys on the selected layers");
}
function kfEaseIn() { kfEaseAll(0); }
function kfEaseOut() { kfEaseAll(1); }
function kfEaseBoth() { kfEaseAll(2); }
function kfLinear() { kfEaseAll(3); }
function kfHold() { kfEaseAll(4); }
// overshoot after the last key of each animated property: decaying oscillation keys
function kfOvershoot() {
    var ls = wfSel(1), amp = Number(ui.get("kfOvAmp")) / 100, cnt = Math.max(1, Math.round(Number(ui.get("kfOvCount"))));
    var per = Math.max(2, Number(ui.get("kfOvPeriod"))) * wfFrame(), dec = wfClamp(Number(ui.get("kfOvDecay")) / 100, 0.05, 0.95), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var nk = wfKeys(p);
            if (nk < 2) return;
            var t1 = p.keyTime(nk), v1 = p.keyValue(nk), v0 = p.keyValue(nk - 1);
            var dv = Array.isArray(v1) ? v1.map(function (x, i) { return Number(x) - Number(v0[i]); }) : Number(v1) - Number(v0);
            var a = amp;
            for (var i = 1; i <= cnt; i++) {
                var sign = i % 2 ? 1 : -1;
                var v = Array.isArray(v1) ? v1.map(function (x, j) { return Number(x) + dv[j] * a * sign; }) : Number(v1) + dv * a * sign;
                p.setValueAtTime(wfRound(t1 + per * 0.5 * i), v);
                a *= dec;
            }
            p.setValueAtTime(wfRound(t1 + per * 0.5 * (cnt + 1)), v1);
            // the original last key becomes the first overshoot peak's start: ease all the new keys
            for (var k = nk; k <= wfKeys(p); k++) kfEaseKey(p, p.keyTime(k));
            n++;
        });
    });
    wfMsg(n ? "Overshoot added to " + n + " propert(ies)" : "Needs properties with at least two keys");
}
function kfReverse() { var n = wfReverseKeys(); wfMsg("Reversed keys on " + n + " layer(s)"); }
// wipe on / off with an animated rectangle mask
function kfWipe() {
    var ls = wfSel(1), dir = Number(ui.get("kfWipeDir")), off = Number(ui.get("kfDir")) === 1, c = wfComp(), keep = c.time, n = 0, animated = true;
    ls.forEach(function (l) {
        var b = wfLocalBounds(l, 0);
        if (!b) return;
        var x0 = b.x0, y0 = b.y0, x1 = b.x1, y1 = b.y1;
        var rect = function (u) {
            var a = [x0, y0], z = [x1, y1];
            if (dir === 0) z = [x0 + (x1 - x0) * u, y1];
            if (dir === 1) a = [x1 - (x1 - x0) * u, y0];
            if (dir === 2) z = [x1, y0 + (y1 - y0) * u];
            if (dir === 3) a = [x0, y1 - (y1 - y0) * u];
            var v = [[a[0], a[1]], [z[0], a[1]], [z[0], z[1]], [a[0], z[1]]];
            return {vertices: v, inTangents: v.map(function () { return [0, 0]; }), outTangents: v.map(function () { return [0, 0]; }), closed: true};
        };
        var tm = kfTimes(l), steps = 8;
        var m = l.addMask(rect(off ? 1 : 0));
        m.feather = Number(ui.get("kfWipeFeather"));
        var mp = null;
        try { mp = m.maskPath && m.maskPath.setValueAtTime ? m.maskPath : null; } catch (err) { mp = null; }
        for (var i = 0; i <= steps; i++) {
            var u = i / steps, e = u * u * (3 - 2 * u), t = tm.t0 + (tm.t1 - tm.t0) * u, shape = rect(off ? 1 - e : e);
            if (mp) mp.setValueAtTime(t, shape);
            else { c.time = t; m.path = shape; }
        }
        if (!mp) animated = false;
        n++;
    });
    c.time = keep;
    wfMsg(n ? "Wipe added to " + n + " layer(s)" + (animated ? "" : " (this AUREA version keeps mask shapes static: the wipe shows its end shape)") : "Could not measure the selected layers");
}
"""


def keyfast():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, SL, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "SL", "RU"))
    anim = SEC("kfTabAnim", "Animate",
               ROW("kfR0", CH("kfDir", "Direction", ["In", "Out"], 0), CH("kfAt", "Start", ["Playhead", "Layer In / Out"], 0)),
               ROW("kfR1", RU("kfDur", "Duration", 15, "f", 1, min=1), RU("kfEase", "Ease", 75, "%", 1, min=0.1, max=100)),
               ROW("kfR2", RU("kfDist", "Distance", 300, "px", 1), RU("kfAngle", "Rotate In", 90, "deg", 1)),
               ROW("kfR2b", RU("kfStag", "Stagger", 0, "f", 1), TG("kfFadeToo", "Also Fade", False)),
               ROW("kfR3", BT("kfLB", "From Left", "kfLeft"), BT("kfRB", "From Right", "kfRight")),
               ROW("kfR4", BT("kfTB", "From Top", "kfTop"), BT("kfBB", "From Bottom", "kfBottom")),
               ROW("kfR5", BT("kfSUB", "Scale Up", "kfScaleUp"), BT("kfSDB", "Scale Down", "kfScaleDown")),
               ROW("kfR6", BT("kfRIB", "Rotate", "kfRotateIn"), BT("kfFB", "Fade", "kfFade")),
               SEC("kfWipeSec", "Wipe",
                   CH("kfWipeDir", "Wipe Direction", ["Left To Right", "Right To Left", "Top To Bottom", "Bottom To Top"], 0),
                   RU("kfWipeFeather", "Feather", 0, "px", 1, min=0),
                   BT("kfWipeB", "Wipe On / Off", "kfWipe"), collapsed=True))
    keys = SEC("kfTabKeys", "Keys",
               ROW("kfR7", BT("kfEIB", "Ease In", "kfEaseIn"), BT("kfEOB", "Ease Out", "kfEaseOut"),
                   BT("kfEBB", "Easy Ease", "kfEaseBoth", "primary")),
               ROW("kfR8", BT("kfLinB", "Linear", "kfLinear"), BT("kfHoldB", "Hold", "kfHold"),
                   BT("kfRevB", "Reverse", "kfReverse")),
               ROW("kfR9", RU("kfRotStep", "Rotate Step", 90, "deg", 1), BT("kfRPB", "+", "kfRotP"), BT("kfRMB", "-", "kfRotM")),
               SEC("kfStSec", "Stagger",
                   CH("kfStOrder", "Order", ["Top To Bottom", "Bottom To Top", "Left To Right", "Top Of Screen First", "Random"], 0),
                   CH("kfStWhat", "Move", ["Layers (with their keys)", "Keys Only"], 1),
                   RU("kfStFrames", "Offset", 3, "f", 1),
                   BT("kfStB", "Stagger", "kfStagger", "primary")),
               SEC("kfOvSec", "Overshoot",
                   ROW("kfR10", RU("kfOvAmp", "Amount", 18, "%", 1, min=0), RU("kfOvCount", "Bounces", 3, "", 1, min=1, max=12)),
                   ROW("kfR11", RU("kfOvPeriod", "Period", 8, "f", 1, min=2), RU("kfOvDecay", "Decay", 45, "%", 1, min=5, max=95)),
                   BT("kfOvB", "Add Overshoot", "kfOvershoot", "primary")))
    panels = [{"id": "kfMain", "title": "Keyfast", "icon": "bolt", "placement": ["editor.panel"],
               "controls": [c["TABS"]("kfTabs", anim, keys)]}]
    return panel_fx("keyfast", "Keyfast", "Keyfast",
                    "Keyframe copilot: one-tap eased animations in or out (slide from four sides, scale, rotate,"
                    " fade, mask wipe) at the playhead or layer ends with stagger, ease in / out / easy ease, linear,"
                    " hold, reverse, rotate by steps, stagger layers or keys by order, and decaying overshoot.",
                    WF_JS + AN_JS + KF_JS, panels,
                    std_actions("kf", "Keyfast", "kfMain", "bolt",
                                [{"id": "kfQuickEase", "title": "Keyfast: Easy Ease", "placement": "layer.menu", "call": "kfEaseBoth"}]))


EFFECTS.append(keyfast())


# ================================================================================================= Loopy
LP_JS = r"""
// ---- Loopy ----
var LP_TYPES = ["cycle", "pingpong", "offset", "continue"];
function lpTargets() {
    var out = [];
    wfSel(1).forEach(function (l) { anProps(l, Number(ui.get("lpProp")), true).forEach(function (p) { if (wfKeys(p) >= 2) out.push({l: l, p: p}); }); });
    return out;
}
// value of a looped property at time t (cycle / ping-pong / offset / continue) for baking
function lpValue(p, t, type, side, keys) {
    var a = keys[0].t, b = keys[keys.length - 1].t, D = b - a;
    var v0 = keys[0].v, v1 = keys[keys.length - 1].v;
    if (D <= WF_EPS) return p.valueAtTime(t);
    if (t >= a && t <= b) return p.valueAtTime(t);
    var after = t > b;
    if ((after && side === 1) || (!after && side === 0)) return p.valueAtTime(t);
    if (type === 3) {                                         // continue with the end velocity
        var e = after ? b : a, h = wfFrame();
        var ve = p.valueAtTime(e), vn = p.valueAtTime(after ? e - h : e + h);
        var dt = (t - e) / h;
        return Array.isArray(ve) ? ve.map(function (x, i) { return Number(x) + (Number(x) - Number(vn[i])) * dt; }) : Number(ve) + (Number(ve) - Number(vn)) * dt;
    }
    var rel = t - a, n = Math.floor(rel / D), u = rel - n * D;
    if (type === 1 && Math.abs(n) % 2 === 1) u = D - u;
    var v = p.valueAtTime(a + u);
    if (type === 2) {
        var d = Array.isArray(v1) ? v1.map(function (x, i) { return Number(x) - Number(v0[i]); }) : Number(v1) - Number(v0);
        return Array.isArray(v) ? v.map(function (x, i) { return Number(x) + d[i] * n; }) : Number(v) + d * n;
    }
    return v;
}
function lpExprCode(type, side) {
    var t = "\"" + LP_TYPES[type] + "\"";
    if (side === 0) return "loopOut(" + t + ")";
    if (side === 1) return "loopIn(" + t + ")";
    return "time < key(1).time ? loopIn(" + t + ") : loopOut(" + t + ")";
}
function lpBake(g, type, side, cycles) {
    var p = g.p, keys = wfKeyList(p), a = keys[0].t, b = keys[keys.length - 1].t, D = b - a;
    var lim = Number(ui.get("lpUntil")), list = [];
    var t1 = lim === 0 ? g.l.outPoint : b + D * cycles, t0 = lim === 0 ? g.l.inPoint : a - D * cycles;
    // cycle, ping-pong and offset copy the keys themselves (eases kept); continue is sampled
    if (type === 3) {
        if (side !== 1) list = list.concat(anSample(p, b + wfFrame(), t1).map(function (x) { return {t: x.t, v: lpValue(p, x.t, 3, side, keys)}; }));
        if (side !== 0) list = anSample(p, t0, a - wfFrame()).map(function (x) { return {t: x.t, v: lpValue(p, x.t, 3, side, keys)}; }).concat(list);
        list.forEach(function (x) { p.setValueAtTime(x.t, x.v); });
        return list.length;
    }
    var out = keys.slice(), n = 0;
    var dv = Array.isArray(keys[0].v) ? keys[keys.length - 1].v.map(function (x, i) { return Number(x) - Number(keys[0].v[i]); }) : Number(keys[keys.length - 1].v) - Number(keys[0].v);
    var shiftV = function (v, k) { return type !== 2 ? v : (Array.isArray(v) ? v.map(function (x, i) { return Number(x) + dv[i] * k; }) : Number(v) + dv * k); };
    // a cycle whose ends differ jumps at each join, as loopOut("cycle") does: the copy's join key sits a hair
    // after (or before) the frame, so every frame shows the same value as the live loop
    var jump = type === 0 && JSON.stringify(keys[0].v) !== JSON.stringify(keys[keys.length - 1].v);
    var eps = Math.min(0.001, wfFrame() / 10);
    var copy = function (k) {
        var rev = type === 1 && Math.abs(k) % 2 === 1;
        keys.forEach(function (key, j) {
            var src = rev ? keys[keys.length - 1 - j] : key;
            var tt = a + k * D + (rev ? (b - src.t) : (src.t - a));
            if (jump && k === 1 && j === 0) tt += eps;                    // the original last key keeps its frame
            if (jump && k > 0 && j === keys.length - 1) tt -= eps;        // later joins show the new cycle's start
            if (jump && k < 0 && j === keys.length - 1) tt -= eps;
            if (tt < t0 - WF_EPS || tt > t1 + WF_EPS) return;
            var ein = rev ? src.eout : src.ein, eout = rev ? src.ein : src.eout;
            out.push({t: tt, v: shiftV(src.v, k), ein: ein, eout: eout}); n++;
        });
    };
    if (side !== 1) for (var k = 1; a + k * D <= t1 + WF_EPS && k < 500; k++) copy(k);
    if (side !== 0) for (var k2 = -1; b + k2 * D >= t0 - WF_EPS && k2 > -500; k2--) copy(k2);
    // de-duplicate the shared end / start keys
    out.sort(function (x, y) { return x.t - y.t; });
    var ded = [];
    out.forEach(function (x) { if (!ded.length || Math.abs(ded[ded.length - 1].t - x.t) > WF_EPS) ded.push(x); else ded[ded.length - 1].ein = x.ein; });
    wfWriteKeys(p, ded);
    return n;
}
function lpApply() {
    var tg = lpTargets(), type = Number(ui.get("lpType")), side = Number(ui.get("lpSide")), how = Number(ui.get("lpHow"));
    var cyc = Math.max(1, Math.round(Number(ui.get("lpCycles")))), live = 0, baked = 0, errs = [];
    tg.forEach(function (g) {
        if (how === 0) {
            var e = anTryExpr(g.p, lpExprCode(type, side));
            if (!e) { live++; return; }
            errs.push(e);
        }
        lpBake(g, type, side, cyc); baked++;
    });
    wfMsg(tg.length ? (live ? live + " live loop(s)" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked loop(s)" : "") + (errs.length && how === 0 ? " (expressions refused: " + errs[0] + ")" : "")
          : "Select layers with at least two keys on the chosen property");
}
function lpRemove() {
    var n = 0;
    wfSel(1).forEach(function (l) { wfAllProps(l, true).forEach(function (p) { var e = ""; try { e = String(p.expression || ""); } catch (err) { e = ""; } if (e.indexOf("loopIn(") >= 0 || e.indexOf("loopOut(") >= 0) { p.expression = ""; n++; } }); });
    wfMsg(n ? "Removed " + n + " loop expression(s)" : "No loop expressions on the selected layers");
}
// ---- seamless loop generators: keys over one loop length L, first = last, then the loop is applied
function lpGen(kind) {
    var ls = wfSel(1), L = Math.max(2, Number(ui.get("lpLen"))) * wfFrame(), amt = Number(ui.get("lpAmt"));
    var cyc = Math.max(1, Math.round(Number(ui.get("lpGenCycles")))), seed = Number(ui.get("lpSeed")), t0 = wfRound(wfComp().time);
    var n = 0;
    ls.forEach(function (l, li) {
        var r = wfRand(seed + li * 31);
        var set = function (p, vals, smooth) {
            if (p !== l.rotation || kind !== "spin") vals[vals.length - 1] = vals[0];   // exactly seamless
            var list = vals.map(function (v, i) { return {t: t0 + L * i / (vals.length - 1), v: v}; });
            anWriteDense(p, list, false);
            for (var k = 1; k <= wfKeys(p); k++) { var tt = p.keyTime(k); if (tt >= t0 - WF_EPS && tt <= t0 + L + WF_EPS) { try { p.setInterpolationTypeAtKey(k, smooth ? "bezier" : "linear"); } catch (err) { } } }
            if (smooth) list.forEach(function (x, i) {
                // continuous tangent: speed from the neighbours (the ends share a tangent so the loop is seamless)
                var m = vals.length - 1, ip = i === 0 ? m - 1 : i - 1, inx = i === m ? 1 : i + 1;
                var k = p.nearestKeyIndex(x.t), dt = 2 * L / m;
                var va = vals[ip], vb = vals[inx];
                var sp = Array.isArray(va) ? (anIsSpatial(p) ? [Math.sqrt(va.reduce(function (s, q, j) { return s + Math.pow(Number(vb[j]) - Number(q), 2); }, 0)) / dt] : va.map(function (q, j) { return (Number(vb[j]) - Number(q)) / dt; })) : [(Number(vb) - Number(va)) / dt];
                var e = sp.map(function (s) { return new KeyframeEase(s, 33.33); });
                try { p.setTemporalEaseAtKey(k, e, e.map(function (q) { return new KeyframeEase(q.speed, 33.33); })); } catch (err) { }
            });
            var er = anTryExpr(p, "loopOut(\"cycle\")");
            if (er) lpBake({l: l, p: p}, 0, 0, 1);
            n++;
        };
        var pos = wfGet(l.position), rot = Number(wfGet(l.rotation)), sc = wfGet(l.scale), op = Number(wfGet(l.opacity));
        var N = 4 * cyc, i, v = [];
        if (kind === "wiggle") {
            var pts = [], M = Math.max(3, Math.round(Number(ui.get("lpWigFreq")) * L));
            for (i = 0; i < M; i++) pts.push([(r() * 2 - 1) * amt, (r() * 2 - 1) * amt]);
            for (i = 0; i <= M; i++) v.push(wfAddVec(pos, pts[i % M]));
            set(l.position, v, true);
        }
        if (kind === "float") { for (i = 0; i <= N; i++) v.push(wfAddVec(pos, [0, -amt * Math.sin(2 * Math.PI * cyc * i / N)])); set(l.position, v, true); }
        if (kind === "orbit") { for (i = 0; i <= N * 2; i++) { var a = 2 * Math.PI * cyc * i / (N * 2); v.push(wfAddVec(pos, [amt * Math.cos(a) - amt, amt * Math.sin(a)])); } set(l.position, v, true); }
        if (kind === "spin") { set(l.rotation, [rot, rot + 360 * cyc * (amt >= 0 ? 1 : -1)], false); }
        if (kind === "pendulum") { for (i = 0; i <= N; i++) v.push(rot + amt * Math.sin(2 * Math.PI * cyc * i / N)); set(l.rotation, v, true); }
        if (kind === "pulse") { for (i = 0; i <= N; i++) { var k = 1 + amt / 100 * 0.5 * (1 - Math.cos(2 * Math.PI * cyc * i / N)); v.push(sc.map(function (q, j) { return j < 2 ? Number(q) * k : q; })); } set(l.scale, v, true); }
        if (kind === "blink") { for (i = 0; i <= N; i++) v.push(i % 2 ? Math.max(0, op - Math.abs(amt)) : op); set(l.opacity, v, false); }
        if (kind === "bounce") {
            // a ball bounce: parabolic hops (one per cycle), sampled
            var S = 8 * cyc;
            for (i = 0; i <= S; i++) { var u = (i / S * cyc) % 1; v.push(wfAddVec(pos, [0, -amt * 4 * u * (1 - u)])); }
            set(l.position, v, false);
        }
    });
    wfMsg(n ? "Seamless " + kind + " loop on " + n + " layer(s), " + (L / wfFrame()).toFixed(0) + " frames" : "Select layers");
}
function lpWiggle() { lpGen("wiggle"); }
function lpFloat() { lpGen("float"); }
function lpOrbit() { lpGen("orbit"); }
function lpSpin() { lpGen("spin"); }
function lpPendulum() { lpGen("pendulum"); }
function lpPulse() { lpGen("pulse"); }
function lpBlink() { lpGen("blink"); }
function lpBounce() { lpGen("bounce"); }
"""


def loopy():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, SL, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "SL", "RU"))
    loop = SEC("lpTabLoop", "Loop Keys",
               CH("lpType", "Loop Type", ["Cycle", "Ping-Pong", "Offset (accumulate)", "Continue (keep velocity)"], 0),
               CH("lpSide", "Where", ["After The Last Key", "Before The First Key", "Both"], 0),
               CH("lpProp", "Properties", PROP_OPTS, 0),
               CH("lpHow", "Method", ["Live Expression (falls back to keys)", "Bake Keys"], 0),
               ROW("lpR1", CH("lpUntil", "Bake Until", ["Layer In / Out", "Number Of Cycles"], 0),
                   RU("lpCycles", "Cycles", 4, "", 1, min=1, max=500)),
               ROW("lpR2", BT("lpApB", "Loop", "lpApply", "primary"), BT("lpRmB", "Remove Loop Expressions", "lpRemove")))
    gen = SEC("lpTabGen", "Generate",
              LB("lpGenHelp", "Seamless loops from the playhead: the last key equals the first and the tangents match."),
              ROW("lpR3", RU("lpLen", "Loop Length", 48, "f", 1, min=2), RU("lpGenCycles", "Cycles In Loop", 1, "", 1, min=1, max=32)),
              ROW("lpR4", RU("lpAmt", "Amount", 40, "", 1), RU("lpSeed", "Seed", 1, "", 1)),
              RU("lpWigFreq", "Wiggle Points Per Second", 3, "", 0.5, min=0.5),
              ROW("lpR5", BT("lpWB", "Wiggle", "lpWiggle"), BT("lpFB", "Float", "lpFloat"), BT("lpOB", "Orbit", "lpOrbit")),
              ROW("lpR6", BT("lpSB", "Spin", "lpSpin"), BT("lpPB", "Pendulum", "lpPendulum"), BT("lpPuB", "Pulse", "lpPulse")),
              ROW("lpR7", BT("lpBlB", "Blink", "lpBlink"), BT("lpBoB", "Bounce", "lpBounce")))
    panels = [{"id": "lpMain", "title": "Loopy", "icon": "speed", "placement": ["editor.panel"],
               "controls": [c["TABS"]("lpTabs", loop, gen)]}]
    return panel_fx("loopy", "Loopy", "Loopy",
                    "Looping made simple: cycle, ping-pong, offset or continue after, before or around the keys, as a"
                    " live loop expression or baked keys (to the layer end or N cycles, eases kept), and seamless loop"
                    " generators: wiggle, float, orbit, spin, pendulum, pulse, blink and bounce.",
                    WF_JS + AN_JS + LP_JS, panels, std_actions("lp", "Loopy", "lpMain", "speed"))


EFFECTS.append(loopy())
