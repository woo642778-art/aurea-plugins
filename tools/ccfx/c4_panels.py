"""Shake / oscillator / camera panels: Shake Sauce (preset browser and manager for the Shake Sauce effect, hits,
timing, and the same shake as live expressions or baked keys on any transform, camera or shake null), XOscillator Pro
(37 oscillator algorithms with AM, FM, a second oscillator, shaping, ADSR, stagger, a wave visualiser and live or
baked output) and Camera3D Toolkit Pro (camera rig, depth spacing, eased camera moves, go to layer and tours, camera
shake and depth of field focus).

The shake signal is defined once (SS_CORE): the panel bakes and the expressions run the same JS, and that JS is a
bit exact mirror of the Shake Sauce shader (integer hash, the same noise and style shaping), so a baked camera shake
and the effect agree. XO_CORE is likewise one source used by the panel (visualiser and bake) and embedded in the
expressions.
"""
import json
from px_common import fx
from ws_common import WF_JS, controls
from an_panels import AN_JS, panel_fx, std_actions
from c4_shaders import SS_DEFAULTS, SS_PRESETS, SS_STYLES

EFFECTS = []
MO = "community.mofx."

# ================================================================================================= shared shake core
SS_CORE = r"""
function ssMix(h) { h ^= h >>> 16; h = Math.imul(h, 0x7feb352d); h ^= h >>> 15; h = Math.imul(h, 0x846ca68b | 0); h ^= h >>> 16; return h >>> 0; }
function ssHu(P, i, k) { var h = (Math.imul(i | 0, 0x9E3779B1 | 0) + Math.imul(k | 0, 0x85EBCA77 | 0) + Math.imul(Math.floor(P.seed) | 0, 0xC2B2AE3D | 0)) | 0; return (ssMix(h) >>> 8) / 16777216; }
function ssGn(P, x, k) { var fl = Math.floor(x), f = x - fl, g0 = ssHu(P, fl, k) * 2 - 1, g1 = ssHu(P, fl + 1, k) * 2 - 1, u = f * f * (3 - 2 * f); return (g0 * f + (g1 * (f - 1) - g0 * f) * u) * 2; }
function ssFbm(P, x, c) { var s = 0, a = 1, n = 0, r = Math.min(Math.max(P.roughness * 0.01, 0), 0.95); for (var o = 0; o < 4; o++) { s += a * ssGn(P, x * Math.pow(2, o) + o * 5.17 + c * 1.731, c * 16 + o); n += a; a *= r; } return s / n * 1.6; }
function ssImpact(P, t, c, boom) {
    var tt = t - P.impactTime;
    if (tt < 0) return 0;
    if (P.repeatEvery > 0) tt = tt - P.repeatEvery * Math.floor(tt / P.repeatEvery);
    var e = Math.exp(-P.decay * tt), on = 1 - Math.exp(-tt * 40), h = ssHu(P, c, 300), dir = (h < 0.5 ? -1 : 1) * (0.55 + 0.9 * Math.abs(h - 0.5));
    if (boom) return on * (e * ssFbm(P, tt * P.frequency * 3, c) * 1.3 + 0.25 * Math.exp(-P.decay * 0.3 * tt) * ssFbm(P, tt * P.frequency * 6, c + 6));
    return e * (0.85 * dir * Math.sin(6.2831853 * P.frequency * tt) + 0.35 * on * ssFbm(P, tt * P.frequency * 2, c));
}
function ssSmooth(a, b, x) { var u = Math.min(Math.max((x - a) / (b - a), 0), 1); return u * u * (3 - 2 * u); }
function ssSig(P, t, c) {
    var st = Math.round(P.style), f = P.frequency, t2 = t + P.timeOffset;
    if (st === 0) return ssFbm(P, t2 * f, c);
    if (st === 1) return 0.8 * ssFbm(P, t2 * f * 0.5, c) + 0.25 * ssFbm(P, t2 * f * 4, c + 6);
    if (st === 2) { var b = ssSmooth(0.55, 0.75, ssGn(P, t2 * P.burstRate, 400) * 0.5 + 0.5); return ssFbm(P, t2 * f * 2.5, c) * b * 1.4 + 0.12 * ssFbm(P, t2 * f * 0.5, c + 6); }
    if (st === 3) { var x = t2 * f, k = Math.floor(x), u = x - k, a1 = ssHu(P, k, 200 + c) * 2 - 1, p1 = ssHu(P, k - 1, 200 + c) * 2 - 1; return p1 + (a1 - p1) * ssSmooth(0, Math.max(P.snap * 0.01, 0.001), u); }
    if (st === 4) return ssImpact(P, t, c, false);
    if (st === 5) return 0.9 * ssFbm(P, t2 * f * 0.3, c) + 0.45 * ssFbm(P, t2 * f * 3, c + 6);
    if (st === 6) return 0.7 * Math.sin(6.2831853 * f * 4 * t2 + ssHu(P, c, 300) * 6.2831853) + 0.3 * ssFbm(P, t2 * f * 6, c);
    if (st === 7) return 0.8 * Math.sin(6.2831853 * f * 0.25 * t2 + ssHu(P, c, 300) * 6.2831853) + 0.3 * ssFbm(P, t2 * f * 0.4, c);
    if (st === 8) return ssImpact(P, t, c, true);
    var p2 = t2 * f - Math.floor(t2 * f), beat = Math.exp(-Math.pow((p2 - 0.05) / 0.03, 2)) + 0.6 * Math.exp(-Math.pow((p2 - 0.25) / 0.04, 2));
    return c === 3 ? beat : beat * 0.3 * (ssHu(P, c, 301) * 2 - 1);
}
function ssEnv(P, t) {
    var e = P.intensity * 0.01, u = t - P.startTime;
    if (P.rampIn > 0) e *= Math.min(Math.max(u / P.rampIn, 0), 1);
    if (u < 0) e = 0;
    if (P.endTime > P.startTime && P.rampOut > 0) e *= Math.min(Math.max((P.endTime - t) / P.rampOut, 0), 1);
    if (P.endTime > P.startTime && t > P.endTime) e = 0;
    return e;
}
// transform at layer time t: x, y in px at 1920 wide, r in degrees, z scale factor, tilts in degrees
function ssXform(P, t) {
    var e = ssEnv(P, t);
    return {x: P.amplitudeX * ssSig(P, t, 0) * e, y: P.amplitudeY * ssSig(P, t, 1) * e, r: P.rotationAmount * ssSig(P, t, 2) * e,
            z: 1 + P.zoomAmount * 0.01 * ssSig(P, t, 3) * e, tx: P.tiltX * ssSig(P, t, 4) * e, ty: P.tiltY * ssSig(P, t, 5) * e};
}
"""

SS_PANEL_JS = r"""
// ---- shake application shared by Shake Sauce and Camera3D Toolkit Pro ----
var SS_SRC = __SS_SRC__;
var SS_DEF = __SS_DEF__;
var SS_PRESETS = __SS_PRESETS__;
function ssMerge(set) { var P = {}; Object.keys(SS_DEF).forEach(function (k) { P[k] = SS_DEF[k]; }); Object.keys(set || {}).forEach(function (k) { P[k] = set[k]; }); return P; }
function ssNum(P) { var o = {}; Object.keys(P).forEach(function (k) { var v = P[k]; o[k] = v === true ? 1 : v === false ? 0 : Number(v) || 0; }); return o; }
function ssRotProp(l) { if ((l.type === "camera" || l.threeD) && l.rotationZ) return l.rotationZ; return l.rotation; }
function ssDimsExpr(v, fn) { var n = Array.isArray(v) ? v.length : 1, parts = []; for (var i = 0; i < n; i++) parts.push(fn(i)); return "[" + parts.join(",") + "]"; }
// put the shake on a layer's transform: live expressions (fall back to keys) or baked keys
function ssToTransform(l, P, opt) {
    var c = wfComp(), k = c.width / 1920, st = Number(l.startTime) || 0, N = ssNum(P), res = {live: 0, baked: 0, err: ""};
    var jobs = [];
    if (opt.pos) jobs.push({p: l.position, kind: "pos"});
    if (opt.rot) { var rp = ssRotProp(l); if (rp) jobs.push({p: rp, kind: "rot"}); }
    if (opt.scale && l.type !== "camera" && l.scale) jobs.push({p: l.scale, kind: "scale"});
    jobs.forEach(function (j) {
        var v = j.p.value;
        if (!opt.bake && wfKeys(j.p) === 0) {
            var body = j.kind === "pos" ? ssDimsExpr(v, function (i) { return i === 0 ? "value[0]+s.x*" + k : i === 1 ? "value[1]+s.y*" + k : "value[" + i + "]"; })
                     : j.kind === "rot" ? "value+s.r"
                     : ssDimsExpr(v, function (i) { return i < 2 ? "value[" + i + "]*s.z" : "value[" + i + "]"; });
            var code = "/*shakesauce*/" + SS_SRC + "var P=" + JSON.stringify(N) + ";var s=ssXform(P,time-(" + st + "));" + body;
            var e = anTryExpr(j.p, code);
            if (!e) { res.live++; return; }
            res.err = e;
        }
        var t0 = Math.max(l.inPoint, opt.t0 !== undefined ? opt.t0 : l.inPoint), t1 = Math.min(l.outPoint, opt.t1 !== undefined ? opt.t1 : l.outPoint);
        var step = wfFrame() * Math.max(1, opt.step || 1), list = [];
        for (var t = t0; t <= t1 + 1e-6; t += step) {
            var b = j.p.valueAtTime(t), s = ssXform(N, t - st), out;
            if (j.kind === "pos") { out = b.slice(); out[0] = Number(b[0]) + s.x * k; out[1] = Number(b[1]) + s.y * k; }
            else if (j.kind === "rot") out = Number(b) + s.r;
            else { out = b.slice(); out[0] = Number(b[0]) * s.z; out[1] = Number(b[1]) * s.z; }
            list.push({t: t, v: out});
        }
        try { j.p.expression = ""; } catch (err) { }
        anWriteDense(j.p, list, true);
        res.baked++;
    });
    return res;
}
function ssRemoveLive(l) {
    var n = 0;
    [l.position, ssRotProp(l), l.scale].forEach(function (p) {
        if (!p) return;
        var e = ""; try { e = String(p.expression || ""); } catch (err) { e = ""; }
        if (e.indexOf("/*shakesauce*/") === 0) { p.expression = ""; n++; }
    });
    return n;
}
"""


def ss_panel_js():
    return (SS_PANEL_JS.replace("__SS_SRC__", json.dumps(SS_CORE))
            .replace("__SS_DEF__", json.dumps(SS_DEFAULTS))
            .replace("__SS_PRESETS__", json.dumps([{"name": n, "set": v} for n, v in SS_PRESETS])))


# ================================================================================================= Shake Sauce panel
SS_JS = r"""
// ---- Shake Sauce ----
var SS_KEY = "__KEY__";
var SS_STYLES = __STYLES__;
function ssFx(l, add) {
    var fs = bxEffects(l);
    for (var i = 0; i < fs.length; i++) { var m = ""; try { m = String(fs[i].matchName || ""); } catch (err) { m = ""; } if (m === SS_KEY) return fs[i]; }
    return add ? l.addEffect(SS_KEY) : null;
}
function ssAll() { return SS_PRESETS.map(function (p) { return {name: p.name, set: p.set, user: false}; }).concat(storage.get("ss.user", []).map(function (p) { return {name: p.name, set: p.set, user: true}; })); }
function ssInit() {
    var items = ssAll().map(function (p, i) {
        var P = ssMerge(p.set);
        return {id: String(i), label: p.name + (p.user ? "  (custom)" : ""), detail: SS_STYLES[P.style] + ", " + P.frequency + " Hz, X " + P.amplitudeX + " / Y " + P.amplitudeY + (P.rotationAmount ? ", rot " + P.rotationAmount : "") + (P.zoomAmount ? ", zoom " + P.zoomAmount + "%" : "")};
    });
    ui.setItems("ssPresets", items);
    var u = storage.get("ss.user", []);
    ui.setItems("ssUserList", u.length ? u.map(function (p, i) { return {id: String(i), label: p.name, detail: SS_STYLES[ssMerge(p.set).style]}; }) : [{id: "none", label: "No custom presets", detail: "Adjust a Shake Sauce effect and tap Save From Effect"}]);
    ui.setText("ssCur", "Preset: " + (ssAll()[storage.get("ss.cur", 0)] || {name: "-"}).name);
}
function ssPick(id) {
    if (!id || id === "none") return;
    storage.set("ss.cur", Number(id));
    ui.setText("ssCur", "Preset: " + ssAll()[Number(id)].name);
    if (ui.get("ssAuto")) ssApply();
}
function ssSetParam(f, id, v, comp) {
    var p = null; try { p = f.property(id); } catch (err) { p = null; }
    if (!p) return false;
    try { if (wfKeys(p) > 0) p.setValueAtTime(comp.time, v); else p.setValue(v); return true; } catch (err) { return false; }
}
function ssTiming(l) {
    var c = wfComp(), st = Number(l.startTime) || 0, mode = Number(ui.get("ssStart"));
    var t0 = mode === 0 ? c.time : l.inPoint, len = Number(ui.get("ssLen"));
    return {startTime: t0 - st, rampIn: Number(ui.get("ssRampIn")), endTime: len > 0 ? t0 - st + len : 0, rampOut: Number(ui.get("ssRampOut"))};
}
function ssApply() {
    var ls = wfSortByIndex(wfSel(1)), cur = ssAll()[storage.get("ss.cur", 0)], c = wfComp();
    if (!cur) throw new Error("Pick a preset first.");
    var scale = Number(ui.get("ssScale")) / 100, uniq = ui.get("ssUnique"), timing = ui.get("ssUseTiming"), n = 0;
    ls.forEach(function (l, i) {
        var f = ssFx(l, true), P = ssMerge(cur.set);
        P.intensity = P.intensity * scale;
        if (uniq) P.seed = Number(P.seed) + i * 7;
        if (timing) { var tm = ssTiming(l); Object.keys(tm).forEach(function (k) { P[k] = tm[k]; }); }
        if ((P.style === 4 || P.style === 8) && ui.get("ssImpactHere")) P.impactTime = c.time - (Number(l.startTime) || 0);
        Object.keys(P).forEach(function (k) { ssSetParam(f, k, P[k], c); });
        n++;
    });
    wfMsg(cur.name + " applied to " + n + " layer(s)");
}
function ssImpactNow() {
    var c = wfComp(), n = 0;
    wfSel(1).forEach(function (l) { var f = ssFx(l, false); if (f && ssSetParam(f, "impactTime", c.time - (Number(l.startTime) || 0), c)) n++; });
    wfMsg(n ? "Impact time set on " + n + " layer(s)" : "No Shake Sauce effect on the selection");
}
// intensity hits: a fast rise and an exponential fall, at the playhead or at every composition marker
function ssHitAt(p, t, base, peak, len) {
    var f = wfFrame(), pts = [[-f, base]], us = [0, 0.08, 0.2, 0.4, 0.7, 1];
    us.forEach(function (u) { pts.push([u * len, base + (peak - base) * Math.exp(-4 * u) * (1 - u)]); });
    pts.forEach(function (q) { p.setValueAtTime(wfRound(t + q[0]), q[1]); });
    pts.forEach(function (q) { var k = p.nearestKeyIndex(wfRound(t + q[0])); try { p.setInterpolationTypeAtKey(k, "linear"); } catch (err) { } });
}
function ssHits(where) {
    var c = wfComp(), times = where === 0 ? [c.time] : (c.markers || []).map(function (m) { return Number(m.time); });
    if (!times.length) throw new Error("The composition has no markers.");
    var base = Number(ui.get("ssHitBase")), peak = Number(ui.get("ssHitPeak")), len = Math.max(Number(ui.get("ssHitLen")), wfFrame() * 3), n = 0;
    wfSel(1).forEach(function (l) {
        var f = ssFx(l, true), p = f.property("intensity");
        if (!p) return;
        if (wfKeys(p) === 0) p.setValueAtTime(l.inPoint, base);
        times.forEach(function (t) { ssHitAt(p, t, base, peak, len); });
        n++;
    });
    wfMsg(times.length + " hit(s) keyed on " + n + " layer(s)");
}
function ssHitHere() { ssHits(0); }
function ssHitMarkers() { ssHits(1); }
function ssClearHits() {
    var n = 0;
    wfSel(1).forEach(function (l) { var f = ssFx(l, false), p = f && f.property("intensity"); if (!p) return; var v = p.valueAtTime(wfComp().time); while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); p.setValue(Number(ui.get("ssHitPeak")) || v); n++; });
    wfMsg("Intensity keys cleared on " + n + " layer(s)");
}
// custom presets
function ssReadFx(f) { var o = {}; Object.keys(SS_DEF).forEach(function (k) { var p = null; try { p = f.property(k); } catch (err) { p = null; } if (p) { var v = p.value; o[k] = typeof SS_DEF[k] === "boolean" ? !!v : Number(v); } }); return o; }
function ssSave() {
    var f = null;
    wfSel(1).forEach(function (l) { if (!f) f = ssFx(l, false); });
    if (!f) throw new Error("Select a layer with a Shake Sauce effect.");
    var name = String(ui.get("ssName") || "").trim() || ("My Shake " + (storage.get("ss.user", []).length + 1));
    var set = ssReadFx(f);
    ["startTime", "rampIn", "endTime", "rampOut", "impactTime"].forEach(function (k) { delete set[k]; });
    var u = storage.get("ss.user", []).filter(function (p) { return p.name !== name; });
    u.push({name: name, set: set});
    storage.set("ss.user", u); ssInit();
    wfMsg("Saved " + name);
}
function ssPickUser(id) { if (id && id !== "none") storage.set("ss.ucur", Number(id)); }
function ssDelete() {
    var u = storage.get("ss.user", []), i = storage.get("ss.ucur", -1);
    if (i < 0 || i >= u.length) throw new Error("Pick a custom preset in the list.");
    var nm = u[i].name; u.splice(i, 1); storage.set("ss.user", u); storage.set("ss.ucur", -1); storage.set("ss.cur", 0); ssInit();
    wfMsg("Deleted " + nm);
}
function ssExport() { clipboard.writeText(JSON.stringify({shakeSauce: 2, presets: storage.get("ss.user", [])})); wfMsg("Custom presets copied to the clipboard"); }
function ssImport() {
    var d = null;
    try { d = JSON.parse(clipboard.readText()); } catch (err) { throw new Error("The clipboard does not hold Shake Sauce presets."); }
    var list = d && Array.isArray(d.presets) ? d.presets : Array.isArray(d) ? d : null;
    if (!list) throw new Error("The clipboard does not hold Shake Sauce presets.");
    var u = storage.get("ss.user", []), n = 0;
    list.forEach(function (p) {
        if (!p || !p.name || typeof p.set !== "object") return;
        var clean = {}; Object.keys(p.set).forEach(function (k) { if (SS_DEF.hasOwnProperty(k)) clean[k] = p.set[k]; });
        u = u.filter(function (q) { return q.name !== p.name; }); u.push({name: String(p.name), set: clean}); n++;
    });
    storage.set("ss.user", u); ssInit();
    wfMsg(n + " preset(s) imported");
}
// the same shake on transforms (cameras, nulls, any layer), or through a shake null
function ssPresetForBake(l) {
    var f = ssFx(l, false);
    if (f && ui.get("ssFromFx")) return ssReadFx(f);
    var cur = ssAll()[storage.get("ss.cur", 0)], P = ssMerge(cur ? cur.set : {});
    P.intensity *= Number(ui.get("ssScale")) / 100;
    if (ui.get("ssUseTiming")) { var tm = ssTiming(l); Object.keys(tm).forEach(function (k) { P[k] = tm[k]; }); }
    return P;
}
function ssOpt() { return {pos: ui.get("ssBPos"), rot: ui.get("ssBRot"), scale: ui.get("ssBScale"), bake: Number(ui.get("ssHow")) === 1, step: Number(ui.get("ssStep"))}; }
function ssBake() {
    var live = 0, baked = 0, err = "";
    wfSortByIndex(wfSel(1)).forEach(function (l, i) {
        var P = ssPresetForBake(l);
        if (ui.get("ssUnique")) P.seed = Number(P.seed) + i * 7;
        var r = ssToTransform(l, P, ssOpt());
        live += r.live; baked += r.baked; if (r.err) err = r.err;
    });
    wfMsg((live ? live + " live expression(s)" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked propert(ies)" : "") + (err ? " (expression refused, baked instead)" : ""));
}
function ssNull() {
    var c = wfComp(), ls = wfSel(1), t = c.time, any3d = false;
    ls.forEach(function (l) { if (l.threeD) any3d = true; });
    var n = c.layers.addNull(any3d);
    n.name = "Shake Sauce Null";
    var pos = n.position.value.slice(); pos[0] = c.width / 2; pos[1] = c.height / 2; n.position.setValue(pos);
    ls.forEach(function (l) {
        if (l === n) return;
        var keep = wfAnchorComp(l, t);
        l.parent = n;
        var np = wfCompToParent(l, keep, t), p = l.position, cur = p.valueAtTime(t);
        var d = [np[0] - Number(cur[0]), np[1] - Number(cur[1])];
        if (Math.abs(d[0]) + Math.abs(d[1]) > 1e-6) wfOffsetProp(p, d);
    });
    n.inPoint = Math.min.apply(null, ls.map(function (l) { return l.inPoint; }));
    n.outPoint = Math.max.apply(null, ls.map(function (l) { return l.outPoint; }));
    var r = ssToTransform(n, ssPresetForBake(n), ssOpt());
    wfMsg("Shake Sauce Null drives " + ls.length + " layer(s) (" + (r.live ? "live" : "baked") + ")");
}
function ssRemove() {
    var n = 0, m = 0;
    wfSel(1).forEach(function (l) { n += ssRemoveLive(l); var f = ssFx(l, false); if (f && ui.get("ssRemFx")) { f.remove(); m++; } });
    wfMsg(n + " live shake expression(s) removed" + (m ? ", " + m + " effect(s) removed" : ""));
}
"""


def shake_sauce_panel():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "RU", "T"))
    pre = SEC("ssTabP", "Presets",
              LB("ssCur", "Preset: -"),
              ROW("ssR1", RU("ssScale", "Intensity Scale", 100, "%", 1, min=0, max=1000), TG("ssUnique", "Unique Seed Per Layer", True)),
              ROW("ssR2", TG("ssAuto", "Apply On Tap", True), TG("ssImpactHere", "Impact At Playhead", True)),
              L("ssPresets", "Presets", "ssPick"),
              ROW("ssR3", BT("ssApB", "Apply To Selected", "ssApply", "primary"), BT("ssImB", "Impact Here", "ssImpactNow")))
    tim = SEC("ssTabT", "Timing",
              TG("ssUseTiming", "Use These Timings", False),
              ROW("ssR4", CH("ssStart", "Start", ["Playhead", "Layer In"], 0), RU("ssLen", "Duration (0 = to the end)", 0, "s", 0.1, min=0)),
              ROW("ssR5", RU("ssRampIn", "Ramp In", 0.3, "s", 0.05, min=0), RU("ssRampOut", "Ramp Out", 0.3, "s", 0.05, min=0)),
              LB("ssHitLb", "Hits: an intensity spike that falls back exponentially."),
              ROW("ssR6", RU("ssHitBase", "Base Intensity", 0, "%", 1, min=0), RU("ssHitPeak", "Peak Intensity", 100, "%", 1, min=0)),
              RU("ssHitLen", "Hit Length", 0.6, "s", 0.05, min=0),
              ROW("ssR7", BT("ssHhB", "Hit At Playhead", "ssHitHere", "primary"), BT("ssHmB", "Hits On Markers", "ssHitMarkers")),
              BT("ssHcB", "Clear Hits", "ssClearHits"))
    cus = SEC("ssTabC", "Custom",
              T("ssName", "Preset Name", "", "My Shake"),
              ROW("ssR8", BT("ssSvB", "Save From Effect", "ssSave", "primary"), BT("ssDlB", "Delete", "ssDelete")),
              L("ssUserList", "Custom Presets", "ssPickUser"),
              ROW("ssR9", BT("ssExB", "Export (copy)", "ssExport"), BT("ssIpB", "Import (paste)", "ssImport")))
    bak = SEC("ssTabB", "Transform",
              LB("ssBkLb", "The same shake on cameras, nulls or any layer's transform."),
              ROW("ssR10", TG("ssBPos", "Position", True), TG("ssBRot", "Rotation", True), TG("ssBScale", "Scale (zoom)", False)),
              TG("ssFromFx", "Use The Layer's Effect Settings (if any)", False),
              ROW("ssR11", CH("ssHow", "Method", ["Live Expression (falls back to keys)", "Bake Keys"], 0), RU("ssStep", "Key Every", 1, "f", 1, min=1)),
              ROW("ssR12", BT("ssBkB", "Shake Transform", "ssBake", "primary"), BT("ssNuB", "Shake Null (parent)", "ssNull")),
              ROW("ssR13", TG("ssRemFx", "Also Remove Effects", False), BT("ssRmB", "Remove Shake", "ssRemove")))
    panels = [{"id": "ssMain", "title": "Shake Sauce", "icon": "bolt", "placement": ["editor.panel"], "onOpen": "ssInit",
               "controls": [c["TABS"]("ssTabs", pre, tim, cus, bak)]}]
    js = (SS_JS.replace("__KEY__", MO + "shake-sauce").replace("__STYLES__", json.dumps(SS_STYLES)))
    return panel_fx("shake-sauce-panel", "Shake Sauce 2 Presets", "Shake Sauce 2",
                    "Panel for the Shake Sauce effect: 21 presets plus custom presets (save from the effect, delete,"
                    " export and import through the clipboard), intensity scale and unique seeds per layer, timing"
                    " with ramps, impact at the playhead, intensity hits at the playhead or on every composition"
                    " marker, and the identical shake as live expressions or baked keys on cameras, nulls or any"
                    " transform, or through a parent shake null.",
                    WF_JS + AN_JS + SS_CORE + ss_panel_js() + js, panels, std_actions("ss", "Shake Sauce", "ssMain", "bolt"),
                    permissions={"clipboard": True})


EFFECTS.append(shake_sauce_panel())

# ================================================================================================= XOscillator Pro
XO_ALGOS = ["Sine", "Cosine", "Triangle", "Square", "Pulse", "Sawtooth", "Reverse Saw", "Half-Wave Sine", "Full-Wave Sine",
            "Bounce", "Elastic", "Damped Sine", "Spring", "Exponential Rise", "Exponential Fall", "Smooth Step", "Stairs",
            "Random Steps", "Smooth Random", "Fractal Noise", "Random Walk", "Chaos (Logistic)", "Heartbeat", "Breath",
            "Wobble", "Flicker", "Glitch Spikes", "Blink", "Sine Squared", "Sinc Pulse", "Gaussian Pulse", "Trapezoid",
            "Circle 2D", "Lissajous 2D", "Figure Eight 2D", "Spiral 2D", "Rose 2D"]

XO_CORE = r"""
function xoH(n, s) { var v = Math.sin(n * 127.1 + s * 311.7 + 0.37) * 43758.5453; return v - Math.floor(v); }
function xoVN(x, s) { var i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return (xoH(i, s) * (1 - u) + xoH(i + 1, s) * u) * 2 - 1; }
function xoFbm(x, s, oct, g) { var t = 0, a = 1, n = 0; for (var o = 0; o < oct; o++) { t += a * xoVN(x * Math.pow(2, o) + o * 7.3, s + o * 13); n += a; a *= g; } return t / n; }
function xoSS(a, b, x) { var u = Math.min(Math.max((x - a) / (b - a), 0), 1); return u * u * (3 - 2 * u); }
// one oscillator: algorithm a at phase x (cycles); returns [v, v2] (v2 is the second axis of the 2D algorithms)
function xoWave(a, x, P) {
    var f = x - Math.floor(x), TAU = 6.283185307, s = P.seed, w = P.shape;
    switch (a) {
    case 0: return [Math.sin(TAU * x), Math.cos(TAU * x)];
    case 1: return [Math.cos(TAU * x), Math.sin(TAU * x)];
    case 2: return [1 - 4 * Math.abs(f - 0.5), 0];
    case 3: return [Math.max(-1, Math.min(1, Math.sin(TAU * x) / Math.max(w * 0.5, 0.001))), 0];
    case 4: { var d = Math.min(Math.max(P.duty, 0.01), 0.99), e = Math.max(w * 0.1, 0.001); return [Math.min(Math.min(f / e, 1), Math.max((d - f) / e, 0)) * 2 - 1, 0]; }
    case 5: return [2 * f - 1, 0];
    case 6: return [1 - 2 * f, 0];
    case 7: return [Math.max(Math.sin(TAU * x), 0) * 2 - 1, 0];
    case 8: return [Math.abs(Math.sin(Math.PI * x)) * 2 - 1, 0];
    case 9: { var hb = 4 * f * (1 - f); return [hb * 2 - 1, 0]; }
    case 10: return [Math.exp(-5 * f) * Math.cos(3 * TAU * f), 0];
    case 11: return [Math.exp(-P.damping * Math.max(x, 0)) * Math.sin(TAU * x), 0];
    case 12: return [x <= 0 ? -1 : 1 - 2 * Math.exp(-P.damping * x) * Math.cos(TAU * x), 0];
    case 13: return [(1 - Math.exp(-5 * f)) / (1 - Math.exp(-5)) * 2 - 1, 0];
    case 14: return [Math.exp(-5 * f) * 2 - 1, 0];
    case 15: { var q = f < 0.5 ? 2 * f : 2 - 2 * f; return [q * q * (3 - 2 * q) * 2 - 1, 0]; }
    case 16: { var n = Math.max(2, Math.round(P.steps)); return [Math.floor(f * n) / (n - 1) * 2 - 1, 0]; }
    case 17: return [xoH(Math.floor(x), s) * 2 - 1, xoH(Math.floor(x), s + 5) * 2 - 1];
    case 18: return [xoVN(x, s), xoVN(x, s + 5)];
    case 19: return [xoFbm(x, s, 5, 0.5) * 1.4, xoFbm(x, s + 9, 5, 0.5) * 1.4];
    case 20: return [xoFbm(x * 0.5, s, 6, 0.3) * 1.6, xoFbm(x * 0.5, s + 9, 6, 0.3) * 1.6];
    case 21: { var k = Math.floor(x), v = 0.1 + 0.8 * xoH(s, 3), v0 = v, r = 3.57 + 0.43 * Math.min(Math.max(P.chaos, 0), 1), m = ((k % 64) + 64) % 64; for (var j = 0; j <= m; j++) { v0 = v; v = r * v * (1 - v); } var u = xoSS(0, 1, f); return [(v0 + (v - v0) * u) * 2 - 1, 0]; }
    case 22: return [(Math.exp(-Math.pow((f - 0.1) / 0.03, 2)) + 0.6 * Math.exp(-Math.pow((f - 0.28) / 0.04, 2))) * 2 - 1, 0];
    case 23: { var b = (1 - Math.cos(TAU * (f < 0.4 ? f / 0.8 : 0.5 + (f - 0.4) / 1.2))) / 2; return [Math.pow(b, 1.3) * 2 - 1, 0]; }
    case 24: return [(Math.sin(TAU * x) + 0.5 * Math.sin(TAU * 2.7 * x + 1.3) + 0.25 * Math.sin(TAU * 5.3 * x + 2.1)) / 1.75, (Math.cos(TAU * x) + 0.5 * Math.cos(TAU * 3.1 * x + 0.7)) / 1.5];
    case 25: { var fl = xoH(Math.floor(x * 8), s); return [fl < P.density ? -1 + 2 * xoH(Math.floor(x * 8), s + 3) * 0.3 : 1, 0]; }
    case 26: { var g = xoH(Math.floor(x * 4), s); return [g > 1 - P.density * 0.3 ? (xoH(Math.floor(x * 4), s + 1) * 2 - 1) : 0, g > 1 - P.density * 0.3 ? (xoH(Math.floor(x * 4), s + 2) * 2 - 1) : 0]; }
    case 27: return [f < Math.max(P.duty * 0.2, 0.01) ? -1 : 1, 0];
    case 28: return [Math.pow(Math.sin(TAU * x), 2) * 2 - 1, 0];
    case 29: { var z = 8 * Math.PI * (f - 0.5); return [Math.abs(z) < 1e-6 ? 1 : Math.sin(z) / z, 0]; }
    case 30: return [Math.exp(-Math.pow((f - 0.5) / Math.max(w * 0.25, 0.02), 2)) * 2 - 1, 0];
    case 31: return [Math.min(Math.max(3 * (1 - 4 * Math.abs(f - 0.5)), -1), 1), 0];
    case 32: return [Math.cos(TAU * x), Math.sin(TAU * x)];
    case 33: return [Math.sin(TAU * P.ratioA * x + P.delta * Math.PI / 180), Math.sin(TAU * P.ratioB * x)];
    case 34: return [Math.sin(TAU * x), Math.sin(2 * TAU * x) * 0.5];
    case 35: return [f * Math.cos(TAU * P.turns * f), f * Math.sin(TAU * P.turns * f)];
    case 36: { var th = TAU * x, rr = Math.cos(P.petals * th); return [rr * Math.cos(th), rr * Math.sin(th)]; }
    }
    return [0, 0];
}
function xoIs2D(a) { return a >= 32 || a === 0 || a === 1 || a === 17 || a === 18 || a === 19 || a === 20 || a === 24 || a === 26; }
// full oscillator at time t (seconds from the range start): AM, FM, second oscillator, shaping, smoothing, envelope
function xoRaw(P, t) {
    var TAU = 6.283185307, ph = t * P.freq + P.phase;
    if (P.fmDepth) ph -= P.fmDepth * P.freq * Math.cos(TAU * P.fmRate * t) / (TAU * Math.max(P.fmRate, 1e-3));
    var v = xoWave(P.algo, ph, P);
    if (P.mix2) {
        var w = xoWave(P.algo2, t * P.freq * P.ratio2 + P.phase2, P), m = P.mix2;
        for (var i = 0; i < 2; i++) {
            var a = v[i], b = w[i];
            v[i] = P.mixMode === 0 ? a + b * m : P.mixMode === 1 ? a * (1 - m + m * b) : P.mixMode === 2 ? a + (Math.min(a, b) - a) * m : P.mixMode === 3 ? a + (Math.max(a, b) - a) * m : a + (b - a) * m;
        }
    }
    if (P.amDepth) { var am = 1 - P.amDepth * (0.5 - 0.5 * Math.sin(TAU * P.amRate * t)); v[0] *= am; v[1] *= am; }
    return v;
}
function xoShape(P, v) {
    for (var i = 0; i < 2; i++) {
        var x = v[i];
        if (P.mirror) x = Math.abs(x) * 2 - 1;
        if (P.invert) x = -x;
        if (P.quant > 1) x = Math.round((x * 0.5 + 0.5) * (P.quant - 1)) / (P.quant - 1) * 2 - 1;
        x += P.bias;
        if (P.clampOn) x = Math.min(Math.max(x, P.clampLo), P.clampHi);
        v[i] = x;
    }
    return v;
}
function xoEnv(P, t) {
    var e = 1, L = P.t1 - P.t0;
    if (P.attack > 0) e *= Math.min(Math.max(t / P.attack, 0), 1);
    if (P.decayT > 0 && t > P.attack) e *= 1 - (1 - P.sustain) * Math.min((t - P.attack) / P.decayT, 1);
    if (P.release > 0 && L > 0) e *= Math.min(Math.max((L - t) / P.release, 0), 1);
    if (P.decayK) e *= Math.exp(-P.decayK * Math.max(t, 0));
    if (t < 0 || (L > 0 && t > L)) e = 0;
    return e;
}
// value offset at time t (seconds since range start, delay applied): returns [dx, dy] in property units
function xoEval(P, t) {
    var tt = t - P.delay, v;
    if (P.smooth > 0) {
        v = [0, 0];
        for (var i = -2; i <= 2; i++) { var r = xoRaw(P, tt + i * P.smooth / 4); v[0] += r[0] / 5; v[1] += r[1] / 5; }
    } else v = xoRaw(P, tt);
    v = xoShape(P, v);
    var e = xoEnv(P, tt);
    return [v[0] * P.amp * e, v[1] * P.amp2 * e];
}
"""

XO_JS = r"""
// ---- XOscillator Pro ----
var XO_SRC = __XO_SRC__;
var XO_ALGOS = __ALGOS__;
var XO_TARGETS = ["Position X", "Position Y", "Position X + Y (2D)", "Position Z", "Scale (uniform)", "Scale X", "Scale Y", "Rotation", "Opacity", "Anchor X", "Anchor Y", "Effect Property (by name)"];
var XO_PRESETS = __PRESETS__;
function xoInit() {
    ui.setItems("xoPresets", XO_PRESETS.map(function (p, i) { return {id: String(i), label: p.name, detail: XO_ALGOS[p.set.xoAlgo || 0] + " on " + XO_TARGETS[p.set.xoTarget || 0]}; }));
    xoViz();
}
function xoG(id) { return Number(ui.get(id)); }
function xoCfg() {
    return {algo: xoG("xoAlgo"), amp: xoG("xoAmp"), amp2: xoG("xoAmp2") || xoG("xoAmp"), freq: xoG("xoFreq"), phase: xoG("xoPhase") / 360, seed: xoG("xoSeed"),
            shape: xoG("xoShape") / 100, duty: xoG("xoDuty") / 100, damping: xoG("xoDamp"), steps: xoG("xoSteps"), chaos: xoG("xoChaos") / 100,
            density: xoG("xoDensity") / 100, ratioA: xoG("xoRatioA"), ratioB: xoG("xoRatioB"), delta: xoG("xoDelta"), turns: xoG("xoTurns"), petals: xoG("xoPetals"),
            amDepth: xoG("xoAmD") / 100, amRate: xoG("xoAmR"), fmDepth: xoG("xoFmD") / 100, fmRate: xoG("xoFmR"),
            algo2: xoG("xoAlgo2"), mix2: xoG("xoMix2") / 100, mixMode: xoG("xoMixMode"), ratio2: xoG("xoRatio2"), phase2: xoG("xoPhase2") / 360,
            invert: ui.get("xoInvert") ? 1 : 0, mirror: ui.get("xoMirror") ? 1 : 0, quant: xoG("xoQuant"), bias: xoG("xoBias"), clampOn: ui.get("xoClamp") ? 1 : 0,
            clampLo: xoG("xoClampLo"), clampHi: xoG("xoClampHi"), smooth: xoG("xoSmooth"),
            attack: xoG("xoAtt"), decayT: xoG("xoDec"), sustain: xoG("xoSus") / 100, release: xoG("xoRel"), decayK: xoG("xoDecayK"),
            delay: 0, t0: 0, t1: 0};
}
// sparkline of the wave over the preview window (unicode blocks), both axes for 2D algorithms
function xoSpark(P, axis, secs) {
    var blocks = ["\u2581", "\u2582", "\u2583", "\u2584", "\u2585", "\u2586", "\u2587", "\u2588"], n = 40, vals = [], lo = 1e9, hi = -1e9;
    for (var i = 0; i < n; i++) { var v = xoEval(P, i / (n - 1) * secs)[axis]; vals.push(v); lo = Math.min(lo, v); hi = Math.max(hi, v); }
    var s = "";
    vals.forEach(function (v) { s += blocks[hi - lo < 1e-9 ? 3 : Math.min(7, Math.floor((v - lo) / (hi - lo) * 7.999))]; });
    return {s: s, lo: lo, hi: hi};
}
function xoViz() {
    var P = xoCfg(), secs = Math.max(xoG("xoVizLen"), 0.1);
    P.t1 = secs;
    var a = xoSpark(P, 0, secs), txt = a.s + "   " + a.lo.toFixed(1) + " .. " + a.hi.toFixed(1);
    if (xoIs2D(P.algo) && (xoG("xoTarget") === 2)) { var b = xoSpark(P, 1, secs); txt += "\n" + b.s + "   " + b.lo.toFixed(1) + " .. " + b.hi.toFixed(1) + " (Y)"; }
    ui.setText("xoViz", XO_ALGOS[P.algo] + ", " + secs + " s\n" + txt);
}
function xoPick(id) {
    var p = XO_PRESETS[Number(id)];
    if (!p) return;
    Object.keys(p.set).forEach(function (k) { try { ui.set(k, p.set[k]); } catch (err) { } });
    xoViz();
    if (ui.get("xoAuto")) xoApply();
}
function xoTarget(l, tg) {
    if (tg <= 3) return {p: l.position, dims: tg === 0 ? [0] : tg === 1 ? [1] : tg === 2 ? [0, 1] : [2]};
    if (tg <= 6) return {p: l.scale, dims: tg === 4 ? [0, 1] : tg === 5 ? [0] : [1]};
    if (tg === 7) return {p: (l.threeD && l.rotationZ) ? l.rotationZ : l.rotation, dims: null};
    if (tg === 8) return {p: l.opacity, dims: null, clamp: [0, 100]};
    if (tg <= 10) return {p: l.anchorPoint, dims: [tg - 9]};
    var name = String(ui.get("xoFxName") || "").toLowerCase(), found = null;
    wfEffectProps(l).forEach(function (p) { if (!found && String(p.name).toLowerCase() === name) found = p; });
    return found ? {p: found, dims: Array.isArray(found.value) ? [0] : null} : null;
}
function xoOrder(ls) {
    var o = xoG("xoOrder");
    ls = wfSortByIndex(ls);
    if (o === 1) ls.reverse();
    if (o === 2) { var r = wfRand(xoG("xoSeed") * 31 + 5); ls = ls.map(function (l) { return {l: l, k: r()}; }).sort(function (a, b) { return a.k - b.k; }).map(function (x) { return x.l; }); }
    return ls;
}
function xoLayerCfg(base, i, n) {
    var P = JSON.parse(JSON.stringify(base)), r = wfRand(base.seed * 977 + i * 131 + 7), mode = xoG("xoStagMode"), amt = xoG("xoStag");
    if (mode === 0) P.phase += i * amt / 360;
    else if (mode === 1) P.delay = i * amt * wfFrame();
    else if (mode === 2) P.phase += r() * amt / 360;
    else if (mode === 3) P.delay = (n > 1 ? i / (n - 1) : 0) * amt;
    var jit = xoG("xoJitter") / 100;
    if (jit) { P.amp *= 1 + (r() * 2 - 1) * jit; P.amp2 *= 1 + (r() * 2 - 1) * jit; P.freq *= 1 + (r() * 2 - 1) * jit * 0.5; }
    P.seed = base.seed + i * 3;
    return P;
}
function xoRange(l) {
    var c = wfComp(), t0 = xoG("xoStart") === 0 ? c.time : l.inPoint, len = xoG("xoLen");
    return [wfRound(t0), wfRound(len > 0 ? t0 + len : l.outPoint)];
}
function xoApplyVal(base, tg, d) {
    if (!tg.dims) { var v = Number(base) + d[0]; return tg.clamp ? Math.min(Math.max(v, tg.clamp[0]), tg.clamp[1]) : v; }
    var o = base.slice(), two = tg.dims.length === 2 && xoIs2D(xoG("xoAlgo"));
    tg.dims.forEach(function (k, j) { if (k < o.length) o[k] = Number(o[k]) + (two && j === 1 ? d[1] : d[0]); });
    return o;
}
function xoExpr(tg, P, two) {
    var n = Array.isArray(tg.p.value) ? tg.p.value.length : 1, body;
    if (!tg.dims) body = tg.clamp ? "Math.min(Math.max(value+d[0]," + tg.clamp[0] + ")," + tg.clamp[1] + ")" : "value+d[0]";
    else {
        var parts = [];
        for (var i = 0; i < n; i++) { var j = tg.dims.indexOf(i); parts.push(j < 0 ? "value[" + i + "]" : "value[" + i + "]+d[" + (two && j === 1 ? 1 : 0) + "]"); }
        body = "[" + parts.join(",") + "]";
    }
    return "/*xosc*/" + XO_SRC + "var P=" + JSON.stringify(P) + ";var d=xoEval(P,time-" + P.t0 + ");" + body;
}
function xoApply() {
    var base = xoCfg(), ls = xoOrder(wfSel(1)), how = xoG("xoHow"), tgi = xoG("xoTarget"), live = 0, baked = 0, miss = 0, err = "";
    ls.forEach(function (l, i) {
        var tg = xoTarget(l, tgi);
        if (!tg || (tg.dims && tg.dims[0] >= (Array.isArray(tg.p.value) ? tg.p.value.length : 1))) { miss++; return; }
        var P = xoLayerCfg(base, i, ls.length), r = xoRange(l);
        P.t0 = r[0]; P.t1 = r[1];
        var two = tg.dims && tg.dims.length === 2 && xoIs2D(P.algo);
        if (how === 0 && wfKeys(tg.p) === 0) { var e = anTryExpr(tg.p, xoExpr(tg, P, two)); if (!e) { live++; return; } err = e; }
        var step = wfFrame() * Math.max(1, xoG("xoStep")), list = [];
        for (var t = r[0]; t <= r[1] + 1e-6; t += step) list.push({t: t, v: xoApplyVal(tg.p.valueAtTime(t), tg, xoEval(P, t - r[0]))});
        try { tg.p.expression = ""; } catch (er) { }
        anWriteDense(tg.p, list, xoG("xoInterp") === 0);
        baked++;
    });
    wfMsg((live ? live + " live" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked" : "") + (miss ? " (" + miss + " layer(s) without that property)" : "") + (err ? " (expression refused, baked instead)" : ""));
}
function xoRemove() {
    var n = 0;
    wfSel(1).forEach(function (l) { wfAllProps(l, false).forEach(function (p) { var e = ""; try { e = String(p.expression || ""); } catch (er) { e = ""; } if (e.indexOf("/*xosc*/") === 0) { p.expression = ""; n++; } }); });
    wfMsg(n + " oscillator expression(s) removed");
}
function xoBakeLive() {
    var n = 0, c = wfComp();
    wfSel(1).forEach(function (l) {
        wfAllProps(l, false).forEach(function (p) {
            var e = ""; try { e = String(p.expression || ""); } catch (er) { e = ""; }
            if (e.indexOf("/*xosc*/") !== 0) return;
            var list = anSample(p, l.inPoint, l.outPoint, Math.max(1, xoG("xoStep")));
            p.expression = ""; anWriteDense(p, list, true); n++;
        });
    });
    wfMsg(n + " oscillator expression(s) baked to keys");
}
"""

XO_PRESETS = [
    ("Float", dict(xoAlgo=0, xoTarget=1, xoAmp=18, xoFreq=0.5)),
    ("Pendulum", dict(xoAlgo=0, xoTarget=7, xoAmp=25, xoFreq=0.8)),
    ("Heartbeat Pulse", dict(xoAlgo=22, xoTarget=4, xoAmp=8, xoFreq=1.2)),
    ("Breathing", dict(xoAlgo=23, xoTarget=4, xoAmp=5, xoFreq=0.25)),
    ("Orbit", dict(xoAlgo=32, xoTarget=2, xoAmp=60, xoAmp2=60, xoFreq=0.4)),
    ("Lissajous Drift", dict(xoAlgo=33, xoTarget=2, xoAmp=80, xoAmp2=50, xoFreq=0.2, xoRatioA=3, xoRatioB=2)),
    ("Figure Eight", dict(xoAlgo=34, xoTarget=2, xoAmp=70, xoAmp2=70, xoFreq=0.3)),
    ("Neon Flicker", dict(xoAlgo=25, xoTarget=8, xoAmp=40, xoFreq=2, xoDensity=25, xoBias=-1)),
    ("Glitch Jitter", dict(xoAlgo=26, xoTarget=0, xoAmp=40, xoFreq=3, xoDensity=60)),
    ("Wobble", dict(xoAlgo=24, xoTarget=7, xoAmp=6, xoFreq=1.5)),
    ("Spring Pop", dict(xoAlgo=12, xoTarget=4, xoAmp=50, xoFreq=2.5, xoDamp=5, xoBias=0)),
    ("Bouncing Ball", dict(xoAlgo=9, xoTarget=1, xoAmp=-120, xoFreq=1.5)),
    ("Random Walk Drift", dict(xoAlgo=20, xoTarget=2, xoAmp=60, xoAmp2=40, xoFreq=0.3)),
    ("Blink", dict(xoAlgo=27, xoTarget=8, xoAmp=50, xoFreq=0.4, xoBias=-1)),
    ("Stepped Rotation", dict(xoAlgo=16, xoTarget=7, xoAmp=45, xoFreq=0.5, xoSteps=8)),
    ("Chaotic Scale", dict(xoAlgo=21, xoTarget=4, xoAmp=15, xoFreq=4, xoChaos=100)),
]


def xoscillator():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "RU", "T"))
    osc = SEC("xoTabO", "Oscillator",
              CH("xoAlgo", "Algorithm", XO_ALGOS, 0),
              CH("xoTarget", "Property", ["Position X", "Position Y", "Position X + Y (2D)", "Position Z", "Scale (uniform)", "Scale X",
                                          "Scale Y", "Rotation", "Opacity", "Anchor X", "Anchor Y", "Effect Property (by name)"], 1),
              T("xoFxName", "Effect Property Name", "", "for Effect Property"),
              ROW("xoR1", RU("xoAmp", "Amplitude", 30, "", 1), RU("xoAmp2", "Amplitude Y (2D, 0 = same)", 0, "", 1)),
              ROW("xoR2", RU("xoFreq", "Frequency", 1, "Hz", 0.05), RU("xoPhase", "Phase", 0, "deg", 1)),
              ROW("xoR3", RU("xoBias", "Bias", 0, "", 0.05), RU("xoSeed", "Seed", 1, "", 1)),
              SEC("xoShapeSec", "Algorithm Settings",
                  ROW("xoR4", RU("xoShape", "Softness / Width", 30, "%", 1, min=0, max=100), RU("xoDuty", "Duty", 50, "%", 1, min=1, max=99)),
                  ROW("xoR5", RU("xoDamp", "Damping", 3, "", 0.1, min=0), RU("xoSteps", "Steps", 5, "", 1, min=2)),
                  ROW("xoR6", RU("xoChaos", "Chaos", 80, "%", 1, min=0, max=100), RU("xoDensity", "Density", 30, "%", 1, min=0, max=100)),
                  ROW("xoR7", RU("xoRatioA", "Lissajous A", 3, "", 1, min=1), RU("xoRatioB", "Lissajous B", 2, "", 1, min=1)),
                  ROW("xoR8", RU("xoDelta", "Lissajous Phase", 90, "deg", 1), RU("xoTurns", "Spiral Turns", 3, "", 0.5)),
                  RU("xoPetals", "Rose Petals (k)", 3, "", 1), collapsed=True))
    mod = SEC("xoTabM", "Modulate",
              ROW("xoR9", RU("xoAmD", "AM Depth", 0, "%", 1, min=0, max=100), RU("xoAmR", "AM Rate", 0.5, "Hz", 0.05, min=0)),
              ROW("xoR10", RU("xoFmD", "FM Depth", 0, "%", 1, min=0), RU("xoFmR", "FM Rate", 0.5, "Hz", 0.05, min=0)),
              CH("xoAlgo2", "Second Oscillator", XO_ALGOS, 0),
              ROW("xoR11", RU("xoMix2", "Mix", 0, "%", 1, min=0, max=100), CH("xoMixMode", "Combine", ["Add", "Multiply (ring)", "Min", "Max", "Crossfade"], 0)),
              ROW("xoR12", RU("xoRatio2", "Frequency Ratio", 2, "x", 0.25), RU("xoPhase2", "Phase", 0, "deg", 1)),
              ROW("xoR13", TG("xoInvert", "Invert"), TG("xoMirror", "Mirror (absolute)")),
              ROW("xoR14", RU("xoQuant", "Quantize Levels (0 = off)", 0, "", 1, min=0), RU("xoSmooth", "Smoothing", 0, "s", 0.01, min=0)),
              ROW("xoR15", TG("xoClamp", "Clamp"), RU("xoClampLo", "Min", -1, "", 0.05), RU("xoClampHi", "Max", 1, "", 0.05)))
    env = SEC("xoTabE", "Envelope",
              ROW("xoR16", CH("xoStart", "Start", ["Playhead", "Layer In"], 0), RU("xoLen", "Duration (0 = to layer out)", 0, "s", 0.1, min=0)),
              ROW("xoR17", RU("xoAtt", "Attack", 0, "s", 0.05, min=0), RU("xoDec", "Decay", 0, "s", 0.05, min=0)),
              ROW("xoR18", RU("xoSus", "Sustain", 100, "%", 1, min=0, max=100), RU("xoRel", "Release", 0, "s", 0.05, min=0)),
              RU("xoDecayK", "Exponential Decay (per s)", 0, "", 0.1, min=0),
              LB("xoStLb", "Stagger across the selected layers"),
              ROW("xoR19", CH("xoStagMode", "Stagger", ["Phase Offset (deg)", "Time Delay (frames)", "Random Phase (deg)", "Spread Delay Over (s)"], 0), RU("xoStag", "Amount", 0, "", 1)),
              ROW("xoR20", CH("xoOrder", "Order", ["Layer Order", "Reverse", "Random"], 0), RU("xoJitter", "Randomness", 0, "%", 1, min=0, max=100)))
    out = SEC("xoTabA", "Apply",
              LB("xoViz", "Wave"),
              ROW("xoR21", RU("xoVizLen", "Preview Length", 4, "s", 0.5, min=0.1), BT("xoVzB", "Update Preview", "xoViz")),
              ROW("xoR22", CH("xoHow", "Method", ["Live Expression (falls back to keys)", "Bake Keys"], 0), CH("xoInterp", "Baked Keys", ["Linear", "Auto Bezier"], 0)),
              RU("xoStep", "Key Every", 1, "f", 1, min=1),
              ROW("xoR23", BT("xoApB", "Apply", "xoApply", "primary"), BT("xoBkB", "Bake Live", "xoBakeLive"), BT("xoRmB", "Remove", "xoRemove")),
              TG("xoAuto", "Apply Preset On Tap", False),
              L("xoPresets", "Presets", "xoPick"))
    panels = [{"id": "xoMain", "title": "XOscillator Pro", "icon": "waveform", "placement": ["editor.panel"], "onOpen": "xoInit",
               "controls": [c["TABS"]("xoTabs", osc, mod, env, out)]}]
    presets = [{"name": n, "set": v} for n, v in XO_PRESETS]
    js = XO_JS.replace("__XO_SRC__", json.dumps(XO_CORE)).replace("__ALGOS__", json.dumps(XO_ALGOS)).replace("__PRESETS__", json.dumps(presets))
    return panel_fx("xoscillator-pro", "XOscillator Pro", "XOscillator Pro",
                    "Oscillator for any property: 37 algorithms (periodic, pulses, damped and spring, steps, noise,"
                    " random walk, logistic chaos, heartbeat, breath, flicker, glitch, and 2D circle, Lissajous,"
                    " figure eight, spiral and rose paths), AM and FM, a second oscillator with five combine modes,"
                    " invert, mirror, quantize, clamp, smoothing, ADSR and decay envelope, stagger across layers by"
                    " phase, delay or random, a wave preview, and live expressions or baked keys. 16 presets.",
                    WF_JS + AN_JS + XO_CORE + js, panels, std_actions("xo", "XOscillator Pro", "xoMain", "waveform"))


EFFECTS.append(xoscillator())

# ================================================================================================= Camera3D Toolkit Pro
C3_JS = r"""
// ---- Camera3D Toolkit Pro ----
var C3_DOF = "__DOF__";
function c3G(id) { return Number(ui.get(id)); }
function c3V3(v) { var a = Array.isArray(v) ? v.slice() : [Number(v) || 0, 0, 0]; while (a.length < 3) a.push(0); return a.map(Number); }
function c3Dist() { var d = c3G("c3CamDist"); return d > 0 ? d : wfComp().width * 1.38889; }
function c3ById(id) { var r = null; wfLayers().forEach(function (l) { if (String(l.id) === String(id)) r = l; }); return r; }
function c3Rig(need) {
    var s = storage.get("c3.rig", {}), cam = c3ById(s.cam), ctrl = c3ById(s.ctrl);
    if (!cam) wfLayers().forEach(function (l) { if (!cam && l.type === "camera") cam = l; });
    if (!ctrl && cam && cam.parent) ctrl = cam.parent;
    if (need && !cam) throw new Error("Tap Set Up Camera first.");
    if (need === 2 && !ctrl) throw new Error("This camera has no control null: tap Set Up Camera.");
    return {cam: cam, ctrl: ctrl};
}
// rotation matrices (degrees), applied Z then Y then X
function c3Rot(v, rx, ry, rz) {
    var d = Math.PI / 180, x = v[0], y = v[1], z = v[2], c, s, t;
    c = Math.cos(rz * d); s = Math.sin(rz * d); t = c * x - s * y; y = s * x + c * y; x = t;
    c = Math.cos(ry * d); s = Math.sin(ry * d); t = c * x + s * z; z = -s * x + c * z; x = t;
    c = Math.cos(rx * d); s = Math.sin(rx * d); t = c * y - s * z; z = s * y + c * z; y = t;
    return [x, y, z];
}
function c3Angles(l, t) { var g = function (p) { return p ? Number(p.valueAtTime(t)) || 0 : 0; }; return [g(l.rotationX), g(l.rotationY), g(l.rotationZ || l.rotation)]; }
// world position of a layer's anchor and its forward axis (scale 100% assumed in parents)
function c3World(l, t) {
    var p = c3V3(l.position.valueAtTime(t)), par = l.parent;
    if (!par) return p;
    var a = c3V3(par.anchorPoint ? par.anchorPoint.valueAtTime(t) : [0, 0, 0]), r = c3Angles(par, t);
    var q = c3Rot([p[0] - a[0], p[1] - a[1], p[2] - a[2]], r[0], r[1], r[2]), w = c3World(par, t);
    return [w[0] + q[0], w[1] + q[1], w[2] + q[2]];
}
function c3Fwd(l, t) {
    var r = c3Angles(l, t), f = c3Rot([0, 0, 1], r[0], r[1], r[2]), par = l.parent;
    while (par) { var q = c3Angles(par, t); f = c3Rot(f, q[0], q[1], q[2]); par = par.parent; }
    return f;
}
function c3ChildPos(parent, world, t) {
    var a = c3V3(parent.anchorPoint ? parent.anchorPoint.valueAtTime(t) : [0, 0, 0]), w = c3World(parent, t);
    return [a[0] + world[0] - w[0], a[1] + world[1] - w[1], a[2] + world[2] - w[2]];
}
function c3SetVec(p, v, t) { var cur = p.valueAtTime(t), o = Array.isArray(cur) ? cur.slice() : []; for (var i = 0; i < o.length; i++) o[i] = v[i]; if (wfKeys(p) > 0) p.setValueAtTime(t, o); else p.setValue(o); }
function c3Setup() {
    var c = wfComp(), t = c.time, D = c3Dist(), rig = c3Rig(0), cam = rig.cam, made = [];
    if (!cam) { cam = c.layers.addCamera(); cam.name = "Camera3D Camera"; made.push("camera"); }
    var ctrl = rig.ctrl;
    if (!ctrl) {
        ctrl = c.layers.addNull(true); ctrl.name = "Camera Control"; made.push("control null");
        try { ctrl.threeD = true; } catch (err) { }
        c3SetVec(ctrl.position, [c.width / 2, c.height / 2, 0], t);
        if (ui.get("c3Reset")) [cam.rotationX, cam.rotationY, cam.rotationZ].forEach(function (p) { if (p && wfKeys(p) === 0) p.setValue(0); });
        cam.parent = ctrl;
        c3SetVec(cam.position, c3ChildPos(ctrl, [c.width / 2, c.height / 2, -D], t), t);
    }
    ctrl.inPoint = Math.min(ctrl.inPoint, 0); cam.inPoint = Math.min(cam.inPoint, 0);
    ctrl.outPoint = Math.max(ctrl.outPoint, c.duration); cam.outPoint = Math.max(cam.outPoint, c.duration);
    storage.set("c3.rig", {cam: cam.id, ctrl: ctrl.id});
    var n3 = 0;
    if (ui.get("c3Make3D")) (c.selectedLayers || []).forEach(function (l) { if (l !== cam && l !== ctrl && l.type !== "camera" && l.type !== "light" && l.type !== "audio" && !l.threeD) { l.threeD = true; n3++; } });
    wfMsg((made.length ? "Created " + made.join(" and ") : "Rig found") + (n3 ? ", " + n3 + " layer(s) made 3D" : ""));
}
// depth spacing
function c3Space() {
    var c = wfComp(), t = c.time, D = c3Dist(), mode = c3G("c3SpMode"), sp = c3G("c3Spacing"), z0 = c3G("c3ZStart"), r = wfRand(c3G("c3Seed") * 101 + 3), keep = ui.get("c3Keep");
    var ls = wfSortByIndex(wfSel(1)).filter(function (l) { return l.type !== "camera" && l.type !== "light" && l.type !== "audio"; }), skipped = 0;
    if (c3G("c3SpOrder") === 1) ls.reverse();
    ls.forEach(function (l, i) {
        if (!l.threeD) l.threeD = true;
        var p = c3V3(l.position.valueAtTime(t)), np = p.slice();
        if (mode === 0) np[2] = z0 + i * sp;
        else if (mode === 1) np[2] = z0 + r() * sp * Math.max(ls.length - 1, 1);
        else if (mode === 2) { np[0] = p[0] + (r() * 2 - 1) * c3G("c3RX"); np[1] = p[1] + (r() * 2 - 1) * c3G("c3RY"); np[2] = z0 + (r() * 2 - 1) * c3G("c3RZ"); }
        else { np[0] = c.width / 2; np[1] = c.height / 2; np[2] = z0 + i * sp; }
        var d = [np[0] - p[0], np[1] - p[1], np[2] - p[2]];
        if (l.parent) { d[0] = 0; d[1] = 0; }
        wfOffsetProp(l.position, d);
        if (keep && l.scale) {
            var k = (D + np[2]) / Math.max(D + p[2], 1);
            if (wfKeys(l.scale) === 0) { var s = l.scale.value.slice(); for (var j = 0; j < s.length; j++) s[j] = Number(s[j]) * k; l.scale.setValue(s); }
            else skipped++;
        }
    });
    wfMsg(ls.length + " layer(s) spaced in depth" + (skipped ? " (" + skipped + " keyed scale(s) left as they are)" : ""));
}
function c3Flatten() {
    var t = wfComp().time, n = 0;
    wfSel(1).forEach(function (l) { if (!l.threeD || l.type === "camera") return; var p = c3V3(l.position.valueAtTime(t)); if (p[2]) { wfOffsetProp(l.position, [0, 0, -p[2]]); n++; } });
    wfMsg(n + " layer(s) moved back to z = 0");
}
// eased moves keyed from the playhead
function c3Key(p, t0, t1, delta) {
    if (!p) return false;
    var v0 = p.valueAtTime(t0), v1 = Array.isArray(v0) ? v0.map(function (x, i) { return Number(x) + (delta[i] || 0); }) : Number(v0) + delta[0];
    var ein = c3G("c3EaseIn"), eout = c3G("c3EaseOut");
    p.setValueAtTime(t0, v0); p.setValueAtTime(t1, v1);
    var k0 = p.nearestKeyIndex(t0), k1 = p.nearestKeyIndex(t1), n = anDims(p, v0);
    [k0, k1].forEach(function (k) { try { p.setInterpolationTypeAtKey(k, "bezier"); } catch (err) { } });
    var arr = function (inf) { var a = []; for (var i = 0; i < n; i++) a.push(new KeyframeEase(0, Math.max(inf, 0.1))); return a; };
    try { p.setTemporalEaseAtKey(k0, arr(33.33), arr(eout)); p.setTemporalEaseAtKey(k1, arr(ein), arr(33.33)); } catch (err) { }
    return true;
}
function c3Zoom(cam) { var z = null; ["Zoom", "zoom", "Field of View"].forEach(function (n) { if (!z) { try { z = cam.property(n) || cam[n] || null; } catch (err) { z = null; } } }); return z; }
var C3_MOVES = ["Push In", "Pull Out", "Truck Left", "Truck Right", "Pedestal Up", "Pedestal Down", "Orbit Left", "Orbit Right", "Tilt Up", "Tilt Down", "Roll Left", "Roll Right", "Crane Up", "Crane Down", "Fly Through", "Dolly Zoom (Vertigo)", "Reveal (pull back and rise)", "Spiral In"];
function c3Move() {
    var rig = c3Rig(2), cam = rig.cam, ctrl = rig.ctrl, c = wfComp(), t0 = wfRound(c.time), t1 = wfRound(t0 + Math.max(c3G("c3Dur"), wfFrame())), m = c3G("c3Move"), a = c3G("c3Amt"), deg = c3G("c3Deg");
    var ok = true;
    switch (m) {
    case 0: ok = c3Key(cam.position, t0, t1, [0, 0, a]); break;
    case 1: ok = c3Key(cam.position, t0, t1, [0, 0, -a]); break;
    case 2: ok = c3Key(ctrl.position, t0, t1, [-a, 0, 0]); break;
    case 3: ok = c3Key(ctrl.position, t0, t1, [a, 0, 0]); break;
    case 4: ok = c3Key(ctrl.position, t0, t1, [0, -a, 0]); break;
    case 5: ok = c3Key(ctrl.position, t0, t1, [0, a, 0]); break;
    case 6: ok = c3Key(ctrl.rotationY, t0, t1, [deg]); break;
    case 7: ok = c3Key(ctrl.rotationY, t0, t1, [-deg]); break;
    case 8: ok = c3Key(ctrl.rotationX, t0, t1, [-deg]); break;
    case 9: ok = c3Key(ctrl.rotationX, t0, t1, [deg]); break;
    case 10: ok = c3Key(cam.rotationZ || cam.rotation, t0, t1, [-deg]); break;
    case 11: ok = c3Key(cam.rotationZ || cam.rotation, t0, t1, [deg]); break;
    case 12: ok = c3Key(ctrl.position, t0, t1, [0, -a, 0]) && c3Key(ctrl.rotationX, t0, t1, [-deg * 0.5]); break;
    case 13: ok = c3Key(ctrl.position, t0, t1, [0, a, 0]) && c3Key(ctrl.rotationX, t0, t1, [deg * 0.5]); break;
    case 14: ok = c3Key(cam.position, t0, t1, [0, 0, a * 3]) && c3Key(ctrl.rotationY, t0, t1, [deg * 0.25]); break;
    case 15: {
        var z = c3Zoom(cam);
        if (!z) throw new Error("The camera does not expose Zoom to scripts, so a dolly zoom cannot be keyed. Use Push In with a Scale move instead.");
        var d0 = Math.abs(c3V3(cam.position.valueAtTime(t0))[2] - c3V3(ctrl.anchorPoint ? ctrl.anchorPoint.valueAtTime(t0) : [0, 0, 0])[2]) || c3Dist();
        var z0 = Number(z.valueAtTime(t0)), z1 = z0 * Math.max(d0 - a, 1) / d0;
        ok = c3Key(cam.position, t0, t1, [0, 0, a]) && c3Key(z, t0, t1, [z1 - z0]);
        break;
    }
    case 16: ok = c3Key(cam.position, t0, t1, [0, 0, -a]) && c3Key(ctrl.position, t0, t1, [0, -a * 0.4, 0]) && c3Key(ctrl.rotationX, t0, t1, [-deg * 0.4]); break;
    case 17: ok = c3Key(cam.position, t0, t1, [0, 0, a]) && c3Key(ctrl.rotationY, t0, t1, [deg]) && c3Key(cam.rotationZ || cam.rotation, t0, t1, [deg * 0.25]); break;
    }
    if (!ok) throw new Error("The rig is missing a rotation property for this move.");
    if (ui.get("c3MoveNext")) c.time = t1;
    wfMsg(C3_MOVES[m] + " keyed " + t0.toFixed(2) + " to " + t1.toFixed(2) + " s");
}
// frame a layer: the control null travels to it (and optionally matches its rotation)
function c3GoTo(l, rig, t0, t1) {
    var w = c3World(l, t0), cur = c3V3(rig.ctrl.position.valueAtTime(t0)), par = rig.ctrl.parent;
    var target = par ? c3ChildPos(par, w, t0) : w;
    var off = c3G("c3GoOffZ");
    c3Key(rig.ctrl.position, t0, t1, [target[0] - cur[0], target[1] - cur[1], target[2] + off - cur[2]]);
    if (ui.get("c3GoRot")) {
        var r = c3Angles(l, t0), q = c3Angles(rig.ctrl, t0);
        if (rig.ctrl.rotationX) c3Key(rig.ctrl.rotationX, t0, t1, [r[0] - q[0]]);
        if (rig.ctrl.rotationY) c3Key(rig.ctrl.rotationY, t0, t1, [r[1] - q[1]]);
        if (rig.ctrl.rotationZ) c3Key(rig.ctrl.rotationZ, t0, t1, [r[2] - q[2]]);
    }
}
function c3GoToSel() {
    var rig = c3Rig(2), c = wfComp(), ls = wfSel(1).filter(function (l) { return l !== rig.cam && l !== rig.ctrl; });
    if (!ls.length) throw new Error("Select the layer to frame.");
    var t0 = wfRound(c.time), t1 = wfRound(t0 + Math.max(c3G("c3Dur"), wfFrame()));
    c3GoTo(ls[0], rig, t0, t1);
    if (ui.get("c3MoveNext")) c.time = t1;
    wfMsg("Camera travels to " + ls[0].name);
}
function c3Tour() {
    var rig = c3Rig(2), c = wfComp(), ls = wfSel(1).filter(function (l) { return l !== rig.cam && l !== rig.ctrl; });
    if (ls.length < 2) throw new Error("Select at least 2 layers for a tour.");
    if (c3G("c3TourOrder") === 0) ls = wfSortByIndex(ls); else if (c3G("c3TourOrder") === 1) ls = wfSortByIndex(ls).reverse();
    else ls = ls.slice().sort(function (a, b) { return c3V3(a.position.value)[2] - c3V3(b.position.value)[2]; });
    var t = wfRound(c.time), dur = Math.max(c3G("c3Dur"), wfFrame()), hold = Math.max(c3G("c3Hold"), 0);
    ls.forEach(function (l) { c3GoTo(l, rig, t, wfRound(t + dur)); t = wfRound(t + dur + hold); });
    wfMsg("Tour of " + ls.length + " layers keyed, ends at " + t.toFixed(2) + " s");
}
// camera shake: the Shake Sauce signal on the camera (live or baked)
function c3Shake() {
    var rig = c3Rig(1), cur = SS_PRESETS[c3G("c3ShPreset")], P = ssMerge(cur.set), c = wfComp();
    P.intensity *= c3G("c3ShAmt") / 100;
    if ((P.style === 4 || P.style === 8)) P.impactTime = c.time - (Number(rig.cam.startTime) || 0);
    var len = c3G("c3ShLen");
    if (len > 0) { P.startTime = c.time - (Number(rig.cam.startTime) || 0); P.endTime = P.startTime + len; P.rampIn = Math.min(0.25, len / 4); P.rampOut = Math.min(0.5, len / 3); }
    var r = ssToTransform(rig.cam, P, {pos: true, rot: true, scale: false, bake: c3G("c3ShHow") === 1, step: 1});
    wfMsg(cur.name + " on the camera (" + (r.live ? "live" : "baked") + ")");
}
function c3Unshake() { var rig = c3Rig(1); wfMsg(ssRemoveLive(rig.cam) + " camera shake expression(s) removed"); }
// depth of field
function c3DofFx(add) {
    var found = null, sel = wfComp().selectedLayers || [];
    wfLayers().forEach(function (l) { bxEffects(l).forEach(function (f) { var m = ""; try { m = String(f.matchName || ""); } catch (err) { m = ""; } if (!found && m === C3_DOF) found = f; }); });
    if (found || !add) return found;
    var adj = sel.filter(function (l) { return l.type === "adjustment"; });
    if (!adj.length) throw new Error("Select an adjustment layer above the 3D scene, then tap Add Depth Of Field.");
    return adj[0].addEffect(C3_DOF);
}
function c3DofAdd() { var f = c3DofFx(true); wfMsg("Depth of field ready" + (f ? "" : "")); }
function c3DistTo(l, t) {
    var rig = c3Rig(1), cw = c3World(rig.cam, t), f = c3Fwd(rig.cam, t), w = c3World(l, t);
    return Math.max((w[0] - cw[0]) * f[0] + (w[1] - cw[1]) * f[1] + (w[2] - cw[2]) * f[2], 1);
}
function c3Focus() {
    var f = c3DofFx(false), c = wfComp(), rig = c3Rig(1);
    if (!f) throw new Error("Add the depth of field effect first.");
    var ls = wfSel(1).filter(function (l) { return l.type !== "adjustment" && l !== rig.cam && l !== rig.ctrl; });
    if (!ls.length) throw new Error("Select the layer to focus on.");
    var p = f.property("focusDistance"), d = c3DistTo(ls[0], c.time);
    try { f.property("focusMode").setValue(0); } catch (err) { }
    if (wfKeys(p) > 0 || ui.get("c3FocusKey")) p.setValueAtTime(c.time, d); else p.setValue(d);
    wfMsg("Focus on " + ls[0].name + " at " + d.toFixed(0) + " px");
}
function c3FocusPull() {
    var f = c3DofFx(false), c = wfComp(), rig = c3Rig(1);
    if (!f) throw new Error("Add the depth of field effect first.");
    var ls = wfSel(2).filter(function (l) { return l.type !== "adjustment" && l !== rig.cam && l !== rig.ctrl; });
    if (ls.length < 2) throw new Error("Select the two layers to pull focus between (first = start).");
    ls = wfSortByIndex(ls);
    if (c3G("c3PullOrder") === 1) ls.reverse();
    var t0 = wfRound(c.time), t1 = wfRound(t0 + Math.max(c3G("c3Dur"), wfFrame())), p = f.property("focusDistance");
    try { f.property("focusMode").setValue(0); } catch (err) { }
    var d0 = c3DistTo(ls[0], t0), d1 = c3DistTo(ls[1], t1);
    p.setValueAtTime(t0, d0);
    c3Key(p, t0, t1, [d1 - d0]);
    wfMsg("Focus pull " + ls[0].name + " to " + ls[1].name + " (" + d0.toFixed(0) + " to " + d1.toFixed(0) + " px)");
}
function c3FocusAuto() {
    var f = c3DofFx(false), c = wfComp(), rig = c3Rig(1);
    if (!f) throw new Error("Add the depth of field effect first.");
    var ls = wfSel(1).filter(function (l) { return l.type !== "adjustment" && l !== rig.cam && l !== rig.ctrl; });
    if (!ls.length) throw new Error("Select the layer the focus should follow.");
    var l = ls[0], p = f.property("focusDistance"), list = [], step = wfFrame() * Math.max(1, c3G("c3FollowStep"));
    var t0 = Math.max(l.inPoint, 0), t1 = Math.min(l.outPoint, c.duration);
    for (var t = t0; t <= t1 + 1e-6; t += step) list.push({t: t, v: c3DistTo(l, t)});
    try { f.property("focusMode").setValue(0); } catch (err) { }
    anWriteDense(p, list, false);
    wfMsg("Focus follows " + l.name + " (" + list.length + " keys)");
}
function c3Init() {
    var rig = c3Rig(0);
    ui.setText("c3Status", rig.cam ? "Camera: " + rig.cam.name + (rig.ctrl ? ", control: " + rig.ctrl.name : ", no control null") : "No camera yet");
}
"""


def camera3d_toolkit():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "RU", "T"))
    setup = SEC("c3TabS", "Setup",
                LB("c3Status", "No camera yet"),
                ROW("c3R1", RU("c3CamDist", "Camera Distance (0 = 50 mm look)", 0, "px", 10, min=0), TG("c3Reset", "Reset Camera Rotation", True)),
                TG("c3Make3D", "Make Selected Layers 3D", True),
                BT("c3SuB", "Set Up Camera", "c3Setup", "primary"),
                LB("c3SpLb", "Depth spacing for the selected layers"),
                ROW("c3R2", CH("c3SpMode", "Spacing", ["Even Depth", "Random Depth", "Random X / Y / Z", "Tunnel (centred)"], 0), CH("c3SpOrder", "First Layer", ["Nearest", "Farthest"], 0)),
                ROW("c3R3", RU("c3Spacing", "Spacing", 300, "px", 10), RU("c3ZStart", "Start Z", 0, "px", 10)),
                ROW("c3R4", RU("c3RX", "Random X", 400, "px", 10, min=0), RU("c3RY", "Random Y", 250, "px", 10, min=0), RU("c3RZ", "Random Z", 800, "px", 10, min=0)),
                ROW("c3R5", RU("c3Seed", "Seed", 1, "", 1), TG("c3Keep", "Keep Apparent Size", True)),
                ROW("c3R6", BT("c3SpB", "Space Layers", "c3Space", "primary"), BT("c3FlB", "Flatten (z = 0)", "c3Flatten")))
    moves = SEC("c3TabM", "Moves",
                CH("c3Move", "Move", ["Push In", "Pull Out", "Truck Left", "Truck Right", "Pedestal Up", "Pedestal Down", "Orbit Left",
                                      "Orbit Right", "Tilt Up", "Tilt Down", "Roll Left", "Roll Right", "Crane Up", "Crane Down",
                                      "Fly Through", "Dolly Zoom (Vertigo)", "Reveal (pull back and rise)", "Spiral In"], 0),
                ROW("c3R7", RU("c3Amt", "Distance", 600, "px", 10), RU("c3Deg", "Angle", 30, "deg", 1)),
                ROW("c3R8", RU("c3Dur", "Duration", 2, "s", 0.1, min=0.04), TG("c3MoveNext", "Playhead To End", True)),
                ROW("c3R9", RU("c3EaseOut", "Ease Out (start)", 75, "%", 1, min=0.1, max=100), RU("c3EaseIn", "Ease In (end)", 75, "%", 1, min=0.1, max=100)),
                BT("c3MvB", "Key Move", "c3Move", "primary"),
                LB("c3GoLb", "Travel to layers"),
                ROW("c3R10", RU("c3GoOffZ", "Extra Depth", 0, "px", 10), TG("c3GoRot", "Match Layer Rotation", False)),
                ROW("c3R11", CH("c3TourOrder", "Tour Order", ["Layer Order", "Reverse", "Near To Far"], 0), RU("c3Hold", "Hold", 1, "s", 0.1, min=0)),
                ROW("c3R12", BT("c3GoB", "Go To Layer", "c3GoToSel", "primary"), BT("c3ToB", "Tour Selected", "c3Tour")))
    shake = SEC("c3TabH", "Shake",
                CH("c3ShPreset", "Shake", [n for n, _ in SS_PRESETS], 0),
                ROW("c3R13", RU("c3ShAmt", "Intensity", 100, "%", 1, min=0), RU("c3ShLen", "Duration (0 = whole)", 0, "s", 0.1, min=0)),
                CH("c3ShHow", "Method", ["Live Expression (falls back to keys)", "Bake Keys"], 0),
                ROW("c3R14", BT("c3ShB", "Shake Camera", "c3Shake", "primary"), BT("c3UsB", "Remove Shake", "c3Unshake")))
    dof = SEC("c3TabD", "Focus",
              LB("c3DofLb", "Select an adjustment layer above the scene for the depth of field effect."),
              BT("c3DaB", "Add Depth Of Field", "c3DofAdd", "primary"),
              ROW("c3R15", TG("c3FocusKey", "Key Focus", False), BT("c3FoB", "Focus On Selected", "c3Focus")),
              ROW("c3R16", CH("c3PullOrder", "Pull", ["Top Layer To Lower", "Lower To Top Layer"], 0), BT("c3FpB", "Focus Pull", "c3FocusPull")),
              ROW("c3R17", RU("c3FollowStep", "Key Every", 2, "f", 1, min=1), BT("c3FfB", "Focus Follows Layer", "c3FocusAuto")))
    panels = [{"id": "c3Main", "title": "Camera3D Toolkit Pro", "icon": "camera", "placement": ["editor.panel"], "onOpen": "c3Init",
               "controls": [c["TABS"]("c3Tabs", setup, moves, shake, dof)]}]
    js = C3_JS.replace("__DOF__", MO + "camera3d-toolkit-pro-depth-of-field")
    return panel_fx("camera3d-toolkit-pro", "Camera3D Toolkit Pro", "Camera3D Toolkit Pro",
                    "3D camera toolkit: one tap camera rig (camera parented to a 3D control null at the 50 mm"
                    " distance), selected layers made 3D, depth spacing (even, random, random X / Y / Z, tunnel)"
                    " with apparent size kept, 18 eased camera moves from the playhead (push, pull, truck,"
                    " pedestal, orbit, tilt, roll, crane, fly through, dolly zoom, reveal, spiral), go to layer and"
                    " tours, camera shake from the Shake Sauce presets, and depth of field focus on a layer, focus"
                    " pulls and focus that follows a layer, driving the Camera3D Toolkit Pro Depth of Field effect.",
                    WF_JS + AN_JS + SS_CORE + ss_panel_js() + js, panels, std_actions("c3", "Camera3D Toolkit Pro", "c3Main", "camera"))


EFFECTS.append(camera3d_toolkit())
