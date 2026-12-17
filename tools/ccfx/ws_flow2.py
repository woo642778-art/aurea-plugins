"""Workflow tools: Add Time, AE Global Renamer, Align Pro, Dupli-Kit, MoveAnchorPoint 4, Quick Delete & Reset,
SwissKnife and Ukramedia Smart Bundle (AureaScript panels), plus Smart Patterns (a shader of the Ukramedia bundle).
"""
from lib import F, I, A, PT, C, B, E
from px_common import fx, G, PX
from ws_common import WF_JS, controls, MEASURE_OPTS, SCOPE_OPTS, PROP_LABELS

EFFECTS = []


def panel_fx(slug, name, orig, desc, script, panels, actions, permissions=None):
    return fx(slug, name, orig, "Workflow", desc, [], [], kind="panel", script=script,
              ui={"panels": panels, "actions": actions}, permissions=permissions or {})


def std_actions(prefix, title, panel, icon, extra=()):
    a = [{"id": prefix + "Open", "title": title, "placement": "editor.menu", "panel": panel},
         {"id": prefix + "BarA", "title": title, "placement": "layer.toolbar", "icon": icon, "panel": panel}]
    return a + list(extra)


# ================================================================================================= Add Time
AT_JS = r"""
// ---- Add Time ----
function atDelta() { var a = Math.abs(Number(ui.get("atAmount"))); return Number(ui.get("atUnit")) === 0 ? a * wfFrame() : a; }
function atLayers() { var s = Number(ui.get("atScope")); var ls = s === 1 ? wfSel(1) : wfLayers(); return ui.get("atSkipLocked") ? ls.filter(function (l) { return !l.locked; }) : ls; }
function atDeleteKeysIn(p, a, b) {
    var l = wfKeyList(p), keep = l.filter(function (k) { return !(k.t > a + WF_EPS && k.t < b - WF_EPS); });
    if (keep.length !== l.length) wfWriteKeys(p, keep);
    return l.length - keep.length;
}
function atMarkers(t0, dt, removeRange) {
    var c = wfComp();
    if (!c.markers || !c.addMarker) return 0;
    var ms = c.markers.slice().sort(function (a, b) { return b.time - a.time; }), n = 0;
    ms.forEach(function (m) {
        if (m.time < t0 - WF_EPS) return;
        c.removeMarker(m.time);
        if (removeRange && m.time < t0 + dt - WF_EPS) { n++; return; }
        c.addMarker(m.time + (removeRange ? -dt : dt), m.name, m.color);
        n++;
    });
    return n;
}
function atInsert() {
    var c = wfComp(), t0 = c.time, dt = atDelta();
    if (dt < WF_EPS) throw new Error("Set an amount above zero.");
    var ls = atLayers(), moved = 0, extended = 0, footage = 0;
    if (ui.get("atExtendComp")) c.duration = c.duration + dt;
    ls.forEach(function (l) {
        if (l.inPoint >= t0 - WF_EPS) { wfShiftLayer(l, dt); moved++; if (l.type === "video") footage++; }
        else if (l.outPoint > t0 + WF_EPS) {
            wfAllProps(l, true).forEach(function (p) { wfShiftKeys(p, t0, dt); });
            if (ui.get("atExtendLayers")) { l.outPoint = l.outPoint + dt; extended++; }
        }
    });
    var mk = ui.get("atMarkers") ? atMarkers(t0, dt, false) : 0;
    wfMsg("Inserted " + dt.toFixed(3) + " s: " + moved + " layers moved, " + extended + " extended, " + mk + " markers moved" + (footage ? ". " + footage + " video layers: their trims moved, the media timing did not" : ""));
}
function atRemove() {
    var c = wfComp(), t0 = c.time, dt = atDelta(), t1 = t0 + dt;
    if (dt < WF_EPS) throw new Error("Set an amount above zero.");
    var ls = atLayers(), moved = 0, cut = 0, inside = [];
    ls.forEach(function (l) {
        var ps = wfAllProps(l, true);
        if (l.inPoint >= t1 - WF_EPS) { wfShiftLayer(l, -dt); moved++; return; }
        if (l.inPoint >= t0 - WF_EPS && l.outPoint <= t1 + WF_EPS) { inside.push(l); return; }
        if (l.outPoint > t0 + WF_EPS) {
            ps.forEach(function (p) { atDeleteKeysIn(p, t0, t1); wfShiftKeys(p, t1, -dt); });
            l.outPoint = Math.max(t0 + wfFrame(), l.outPoint - Math.min(dt, l.outPoint - t0));
            if (l.inPoint > t0) l.inPoint = t0;
            cut++;
        }
    });
    if (ui.get("atDeleteInside")) inside.forEach(function (l) { l.remove(); });
    if (ui.get("atExtendComp")) c.duration = Math.max(wfFrame(), c.duration - dt);
    var mk = ui.get("atMarkers") ? atMarkers(t0, dt, true) : 0;
    wfMsg("Removed " + dt.toFixed(3) + " s: " + moved + " layers moved, " + cut + " shortened, " + inside.length + (ui.get("atDeleteInside") ? " deleted" : " left inside the gap") + ", " + mk + " markers");
}
function atGo() { if (Number(ui.get("atMode")) === 1) atRemove(); else atInsert(); }
"""


def add_time():
    c = controls()
    BT, CH, ROW, SEC, TG, RU, LB = (c[k] for k in ("BT", "CH", "ROW", "SEC", "TG", "RU", "LB"))
    ctl = [LB("atHelp", "Put the playhead where time should be inserted or removed."),
           CH("atMode", "Mode", ["Insert Time At Playhead", "Remove Time After Playhead"], 0),
           ROW("atR1", RU("atAmount", "Amount", 24, "", 1, min=0), CH("atUnit", "Unit", ["Frames", "Seconds"], 0)),
           CH("atScope", "Layers", ["All Layers", "Selected Layers"], 0),
           TG("atExtendComp", "Change The Comp Duration", True),
           TG("atExtendLayers", "Extend Layers That Cross The Playhead", True),
           TG("atMarkers", "Move Comp Markers", True),
           TG("atSkipLocked", "Leave Locked Layers Alone", True),
           TG("atDeleteInside", "Remove Mode: Delete Layers Inside The Gap", False),
           BT("atGoB", "Apply", "atGo", "primary"),
           ROW("atR2", BT("atIns", "Insert", "atInsert"), BT("atRem", "Remove", "atRemove", "danger"))]
    panels = [{"id": "atMain", "title": "Add Time", "icon": "clock", "placement": ["editor.panel"], "controls": ctl}]
    return panel_fx("add-time", "Add Time", "Add Time",
                    "Insert time at the playhead (keyframes after it move, layers after it slide, layers crossing it"
                    " stretch, comp markers move, the comp grows) or remove a span after the playhead (keys inside are"
                    " deleted, later ones pulled back, layers inside the gap kept or deleted).",
                    WF_JS + AT_JS, panels, std_actions("at", "Add Time", "atMain", "clock"))


EFFECTS.append(add_time())


# ================================================================================================= AE Global Renamer
RN_JS = r"""
// ---- AE Global Renamer ----
var RN_TYPES = [null, ["text"], ["shape"], ["video", "image"], ["null"], ["camera", "light"], ["audio"], ["adjustment", "group", "particles", "model3d"]];
function rnReplace(s, find, rep, cs) {
    if (!find) return s;
    if (cs) return s.split(find).join(rep);
    var out = "", low = s.toLowerCase(), f = find.toLowerCase(), i = 0;
    while (true) {
        var j = low.indexOf(f, i);
        if (j < 0) { out += s.slice(i); break; }
        out += s.slice(i, j) + rep; i = j + f.length;
    }
    return out;
}
function rnCase(s, m) {
    if (m === 1) return s.toUpperCase();
    if (m === 2) return s.toLowerCase();
    if (m === 3) return s.split(" ").map(function (w) { return w ? w.charAt(0).toUpperCase() + w.slice(1).toLowerCase() : w; }).join(" ");
    if (m === 4) return s ? s.charAt(0).toUpperCase() + s.slice(1).toLowerCase() : s;
    if (m === 5) return s.split(" ").join("_");
    return s;
}
function rnPad(n, w) { var s = String(Math.abs(n)); while (s.length < w) s = "0" + s; return (n < 0 ? "-" : "") + s; }
function rnTargets() {
    var c = wfComp();
    if (Number(ui.get("rnTarget")) === 1) {
        if (!c.markers) throw new Error("This version does not list comp markers.");
        return c.markers.slice().sort(function (a, b) { return a.time - b.time; }).map(function (m) { return {marker: m, name: m.name || ""}; });
    }
    var ls = Number(ui.get("rnScope")) === 1 ? wfLayers() : wfSortByIndex(wfSel(1));
    var tf = RN_TYPES[Number(ui.get("rnType"))];
    if (tf) ls = ls.filter(function (l) { return tf.indexOf(l.type) >= 0; });
    return ls.map(function (l) { return {layer: l, name: String(l.name)}; });
}
function rnCompute() {
    var ts = rnTargets();
    var tpl = String(ui.get("rnTemplate") || "{name}");
    var start = Number(ui.get("rnStart")), step = Number(ui.get("rnStep")) || 1, pad = Math.round(Number(ui.get("rnPad")));
    var find = String(ui.get("rnFind") || ""), rep = String(ui.get("rnReplace") || ""), cs = !!ui.get("rnCase");
    var cut0 = Math.round(Number(ui.get("rnCutStart"))), cut1 = Math.round(Number(ui.get("rnCutEnd")));
    var pre = String(ui.get("rnPrefix") || ""), suf = String(ui.get("rnSuffix") || ""), cm = Number(ui.get("rnCaseMode"));
    if (ui.get("rnReverse")) ts.reverse();
    return ts.map(function (t, i) {
        var base = t.name;
        if (cut0 > 0) base = base.slice(cut0);
        if (cut1 > 0) base = base.slice(0, Math.max(0, base.length - cut1));
        base = rnReplace(base, find, rep, cs);
        if (ui.get("rnTrim")) base = base.trim().split("  ").join(" ");
        var txt = "";
        if (t.layer && t.layer.type === "text") { try { txt = String(wfDoc(t.layer, wfComp().time).text || "").split("\n")[0].slice(0, 40); } catch (err) { txt = ""; } }
        var n = start + i * step;
        var s = tpl.split("{name}").join(base).split("{n}").join(rnPad(n, pad)).split("{index}").join(t.layer ? String(t.layer.index) : String(i + 1))
                   .split("{type}").join(t.layer ? t.layer.type : "marker").split("{text}").join(txt)
                   .split("{time}").join(t.marker ? t.marker.time.toFixed(2) : (t.layer ? t.layer.inPoint.toFixed(2) : ""));
        s = rnCase(pre + s + suf, cm);
        return {t: t, old: t.name, now: s};
    });
}
function rnPreview() {
    var r = rnCompute();
    ui.setItems("rnList", r.slice(0, 200).map(function (x, i) { return {id: String(i), label: x.now, detail: x.old === x.now ? "unchanged" : "was " + x.old}; }));
    ui.setText("rnInfo", r.filter(function (x) { return x.old !== x.now; }).length + " of " + r.length + " names change.");
}
function rnApply() {
    var r = rnCompute(), c = wfComp(), n = 0;
    r.forEach(function (x) {
        if (x.old === x.now) return;
        if (x.t.layer) { x.t.layer.name = x.now; n++; }
        else { c.removeMarker(x.t.marker.time); c.addMarker(x.t.marker.time, x.now, x.t.marker.color); n++; }
    });
    rnPreview();
    wfMsg("Renamed " + n);
}
function rnAny() { rnPreview(); }
"""


def renamer():
    c = controls()
    BT, T, CH, L, LB, ROW, SEC, TG, SL, RU = (c[k] for k in ("BT", "T", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU"))
    ctl = [CH("rnTarget", "Rename", ["Layers", "Comp Markers"], 0, onChange="rnAny"),
           CH("rnScope", "Layers", ["Selected Layers", "All Layers In Comp"], 0, onChange="rnAny"),
           CH("rnType", "Only Type", ["Any", "Text", "Shape", "Video And Image", "Null", "Camera And Light", "Audio", "Other"], 0, onChange="rnAny"),
           T("rnTemplate", "Name Pattern", "{name}", "{name} {n} {index} {type} {text} {time}", onChange="rnAny"),
           SEC("rnSecFind", "Find And Replace",
               ROW("rnR1", T("rnFind", "Find", "", "", onChange="rnAny"), T("rnReplace", "Replace With", "", "", onChange="rnAny")),
               TG("rnCase", "Match Case", False)),
           SEC("rnSecNum", "Numbering",
               ROW("rnR2", RU("rnStart", "Start", 1, "", 1), RU("rnStep", "Step", 1, "", 1)),
               SL("rnPad", "Digits", 1, 6, 2, 1), TG("rnReverse", "Number From The Bottom", False)),
           SEC("rnSecEdit", "Edit",
               ROW("rnR3", T("rnPrefix", "Prefix", "", "", onChange="rnAny"), T("rnSuffix", "Suffix", "", "", onChange="rnAny")),
               ROW("rnR4", SL("rnCutStart", "Remove First Characters", 0, 40, 0, 1), SL("rnCutEnd", "Remove Last Characters", 0, 40, 0, 1)),
               CH("rnCaseMode", "Case", ["Keep", "UPPER CASE", "lower case", "Title Case", "Sentence case", "Spaces To Underscores"], 0, onChange="rnAny"),
               TG("rnTrim", "Trim Spaces", True), collapsed=True),
           LB("rnInfo", ""),
           ROW("rnR5", BT("rnPrev", "Preview", "rnPreview"), BT("rnGo", "Rename", "rnApply", "primary")),
           L("rnList", "Preview", "rnAny")]
    panels = [{"id": "rnMain", "title": "AE Global Renamer", "icon": "text", "placement": ["editor.panel"], "onOpen": "rnPreview", "controls": ctl}]
    return panel_fx("ae-global-renamer", "AE Global Renamer", "AE Global Renamer",
                    "Batch renaming of layers (selected or all, filtered by type) or comp markers: a name pattern with"
                    " {name} {n} {index} {type} {text} {time}, find and replace with or without case, numbering with"
                    " start, step and digits, prefix, suffix, cut characters, case conversion; live preview.",
                    WF_JS + RN_JS, panels, std_actions("rn", "AE Global Renamer", "rnMain", "text"))


EFFECTS.append(renamer())


# ================================================================================================= Align Pro
AP_JS = r"""
// ---- Align Pro ----
function apT() { return Number(ui.get("apTarget")); }
function apM() { return Number(ui.get("apMeasure")); }
function apA(edge) { try { var n = wfAlign(edge, apT(), apM()); wfMsg("Aligned " + n); } catch (err) { bxFail(err); } }
function apL() { apA("left"); } function apHC() { apA("hcenter"); } function apR() { apA("right"); }
function apTop() { apA("top"); } function apVC() { apA("vcenter"); } function apB() { apA("bottom"); }
function apGap() { return ui.get("apUseGap") ? Number(ui.get("apGapPx")) : null; }
function apD(axis, how) { try { var n = wfDistribute(axis, how, apM(), apGap(), apT() === 1 ? 1 : 0); wfMsg("Distributed " + n); } catch (err) { bxFail(err); } }
function apDHC() { apD(0, 0); } function apDHG() { apD(0, 1); } function apDHL() { apD(0, 2); }
function apDVC() { apD(1, 0); } function apDVG() { apD(1, 1); } function apDVT() { apD(1, 2); }
function apCenterBoth() { try { wfAlign("hcenter", apT(), apM()); wfAlign("vcenter", apT(), apM()); wfMsg("Centred"); } catch (err) { bxFail(err); } }
function apInfo() {
    var ls = wfSel(1), bs = ls.map(function (l) { return wfBounds(l, apM()); }), u = wfUnion(bs);
    ui.setText("apInfoL", ls.length + " layer(s): x " + u.x0.toFixed(1) + " to " + u.x1.toFixed(1) + ", y " + u.y0.toFixed(1) + " to " + u.y1.toFixed(1) + " (" + (u.x1 - u.x0).toFixed(1) + " x " + (u.y1 - u.y0).toFixed(1) + ")");
}
"""


def align_pro():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU"))
    ctl = [CH("apTarget", "Align To", ["Selection", "Composition", "Title Safe", "Action Safe", "First Selected (key object)", "Last Selected (key object)"], 0),
           SEC("apSecAlign", "Align",
               ROW("apR1", BT("apLB", "Left", "apL"), BT("apHCB", "Centre", "apHC"), BT("apRB", "Right", "apR")),
               ROW("apR2", BT("apTB", "Top", "apTop"), BT("apVCB", "Middle", "apVC"), BT("apBB", "Bottom", "apB")),
               BT("apCB", "Centre Both", "apCenterBoth", "primary")),
           SEC("apSecDist", "Distribute",
               ROW("apR3", BT("apDHCB", "H Centres", "apDHC"), BT("apDHGB", "H Spacing", "apDHG"), BT("apDHLB", "Left Edges", "apDHL")),
               ROW("apR4", BT("apDVCB", "V Centres", "apDVC"), BT("apDVGB", "V Spacing", "apDVG"), BT("apDVTB", "Top Edges", "apDVT")),
               TG("apUseGap", "Fixed Gap", False), RU("apGapPx", "Gap", 20, "px", 1, min=0)),
           SEC("apSecOpt", "Bounds",
               CH("apMeasure", "Layer Bounds", MEASURE_OPTS, 0),
               LB("apHelp", "Rendered pixels measure what the layer really draws (text, shapes, effects) at the playhead."),
               BT("apInfoB", "Measure Selection", "apInfo"), LB("apInfoL", ""), collapsed=True)]
    panels = [{"id": "apMain", "title": "Align Pro", "icon": "grid", "placement": ["editor.panel"], "controls": ctl}]
    return panel_fx("align-pro", "Align Pro", "Align Pro",
                    "Illustrator-style align and distribute on exact layer bounds (layer size, or the pixels the layer"
                    " really draws at the playhead, effects included): to the selection, the comp, title or action safe,"
                    " or a key object; distribute centres, spacing or edges, with a fixed gap; works with parented and"
                    " animated layers (keys at the playhead).", WF_JS + AP_JS, panels, std_actions("ap", "Align Pro", "apMain", "grid"))


EFFECTS.append(align_pro())


# ================================================================================================= Dupli-Kit
DK_JS = r"""
// ---- Dupli-Kit ----
function dkGo() {
    var src = wfSortByIndex(wfSel(1)), c = wfComp(), t = c.time;
    var n = Math.max(1, Math.round(Number(ui.get("dkCount"))));
    var pat = Number(ui.get("dkPattern"));
    var r = wfRand(Number(ui.get("dkSeed")) * 7919 + 13);
    var dx = Number(ui.get("dkDX")), dy = Number(ui.get("dkDY")), cols = Math.max(1, Math.round(Number(ui.get("dkCols"))));
    var rad = Number(ui.get("dkRadius")), arc = Number(ui.get("dkArc")), orient = !!ui.get("dkOrient");
    var areaW = Number(ui.get("dkAreaW")), areaH = Number(ui.get("dkAreaH"));
    var stepRot = Number(ui.get("dkStepRot")), stepScale = Number(ui.get("dkStepScale")), stepOp = Number(ui.get("dkStepOp"));
    var jPos = Number(ui.get("dkJitPos")), jRot = Number(ui.get("dkJitRot")), sMin = Number(ui.get("dkScaleMin")), sMax = Number(ui.get("dkScaleMax"));
    var oMin = Number(ui.get("dkOpMin")), oMax = Number(ui.get("dkOpMax")), jCol = Number(ui.get("dkJitCol"));
    var tStep = Number(ui.get("dkTimeStep")) * wfFrame(), tRand = Number(ui.get("dkTimeRand")) * wfFrame();
    var parentN = !!ui.get("dkParent"), keepOrig = !!ui.get("dkKeepOriginal");
    var made = [];
    src.forEach(function (o) {
        var base = wfGet(o.position), baseS = wfGet(o.scale), baseR = Number(wfGet(o.rotation)) || 0, baseO = Number(wfGet(o.opacity));
        var ctrl = null;
        if (parentN) {
            ctrl = c.layers.addNull(false); ctrl.name = o.name + " Array";
            var ac = wfAnchorComp(o, t); wfSet(ctrl.position, [ac[0], ac[1]]);
            ctrl.moveTo(o.index);
        }
        for (var i = 1; i <= n; i++) {
            var d = o.duplicate();
            d.name = o.name + " " + (i + 1);
            var off = [0, 0], rot = 0;
            if (pat === 0) off = [dx * i, dy * i];
            else if (pat === 1) { var k = i; off = [dx * (k % cols), dy * Math.floor(k / cols)]; }
            else if (pat === 2) {
                var a = (arc >= 360 ? 360 * i / (n + 1) : arc * i / Math.max(1, n)) * Math.PI / 180;
                off = [rad * Math.sin(a), -rad * Math.cos(a) + rad];
                if (orient) rot = a * 180 / Math.PI;
            } else off = [(r() - 0.5) * areaW, (r() - 0.5) * areaH];
            off[0] += (r() - 0.5) * 2 * jPos; off[1] += (r() - 0.5) * 2 * jPos;
            var p = base.slice(); p[0] = Number(p[0]) + off[0]; p[1] = Number(p[1]) + off[1];
            var sMul = (1 + stepScale * 0.01 * i) * ((sMin === 100 && sMax === 100) ? 1 : (sMin + (sMax - sMin) * r()) / 100);
            var ro = baseR + rot + stepRot * i + (r() - 0.5) * 2 * jRot;
            var op = wfClamp(baseO + stepOp * i, 0, 100) * ((oMin === 100 && oMax === 100) ? 1 : (oMin + (oMax - oMin) * r()) / 100);
            var dpos = [p[0] - Number(base[0]), p[1] - Number(base[1])];
            wfOffsetProp(d.position, dpos);
            var sv = baseS.map(function (v) { return Number(v) * sMul; });
            if (wfKeys(d.scale)) wfOffsetProp(d.scale, sv.map(function (v, j) { return v - Number(baseS[j]); })); else d.scale.setValue(sv);
            if (wfKeys(d.rotation)) wfOffsetProp(d.rotation, ro - baseR); else d.rotation.setValue(ro);
            if (wfKeys(d.opacity) === 0) d.opacity.setValue(op);
            if (jCol > 0 && d.fillColor) {
                try { var fc = d.fillColor; d.fillColor = [0, 1, 2].map(function (q) { return wfClamp(Number(fc[q]) + (r() - 0.5) * jCol * 0.02, 0, 1); }); } catch (err) { }
            }
            var sh = tStep * i + r() * tRand;
            if (sh) wfShiftLayer(d, sh);
            if (ctrl) {
                var keep = wfAnchorComp(d, t);
                d.parent = ctrl;
                var np = wfCompToParent(d, keep, t), cur = wfGet(d.position);
                wfOffsetProp(d.position, [np[0] - Number(cur[0]), np[1] - Number(cur[1])]);
            }
            made.push(d);
        }
        if (!keepOrig) o.enabled = false;
        if (ctrl && keepOrig) {
            var keep2 = wfAnchorComp(o, t);
            o.parent = ctrl;
            var np2 = wfCompToParent(o, keep2, t), cur2 = wfGet(o.position);
            wfOffsetProp(o.position, [np2[0] - Number(cur2[0]), np2[1] - Number(cur2[1])]);
        }
    });
    wfMsg("Made " + made.length + " copies");
}
function dkArrange() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers")), c = wfComp();
    var a = Number(ui.get("dkArrFrom")), b = Number(ui.get("dkArrTo"));
    if (!(b > a)) { a = 0; b = c.duration; }
    var mode = Number(ui.get("dkArrMode")), n = ls.length;
    if (Number(ui.get("dkArrOrder")) === 1) ls.reverse();
    var slot = (b - a) / n;
    ls.forEach(function (l, i) {
        var len = l.outPoint - l.inPoint;
        if (mode === 0) { wfShiftLayer(l, a + slot * i - l.inPoint); l.outPoint = Math.min(c.duration, l.inPoint + slot); }
        else if (mode === 1) { wfShiftLayer(l, a + slot * i - l.inPoint); l.outPoint = Math.min(c.duration, b); }
        else wfShiftLayer(l, a + (b - a - len) * (n > 1 ? i / (n - 1) : 0) - l.inPoint);
    });
    wfMsg("Arranged " + n + " layers");
}
function dkPat() {
    var p = Number(ui.get("dkPattern"));
    ui.setVisible("dkRowLin", p === 0 || p === 1);
    ui.setVisible("dkCols", p === 1);
    ui.setVisible("dkSecCircle", p === 2);
    ui.setVisible("dkRowArea", p === 3);
}
"""


def dupli_kit():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, SL = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "SL"))
    dup = SEC("dkTabDup", "Duplicate",
              SL("dkCount", "Copies", 1, 200, 5, 1),
              CH("dkPattern", "Pattern", ["Line", "Grid", "Circle / Arc", "Random Area"], 0, onChange="dkPat"),
              ROW("dkRowLin", RU("dkDX", "Step X", 120, "px"), RU("dkDY", "Step Y", 0, "px")),
              SL("dkCols", "Columns", 1, 50, 5, 1),
              SEC("dkSecCircle", "Circle",
                  RU("dkRadius", "Radius", 300, "px"), SL("dkArc", "Arc (360 = full circle)", 10, 360, 360, 1),
                  TG("dkOrient", "Rotate Copies Along The Circle", True)),
              ROW("dkRowArea", RU("dkAreaW", "Area Width", 1200, "px", min=0), RU("dkAreaH", "Area Height", 600, "px", min=0)),
              SEC("dkSecStep", "Per Copy",
                  ROW("dkR1", RU("dkStepRot", "Rotation", 0, "deg"), RU("dkStepScale", "Scale", 0, "%"), RU("dkStepOp", "Opacity", 0, "%")),
                  ROW("dkR2", RU("dkTimeStep", "Time Offset", 0, "fr"), RU("dkTimeRand", "Random Time", 0, "fr", min=0))),
              SEC("dkSecRand", "Randomise",
                  RU("dkJitPos", "Position Jitter", 0, "px", min=0), RU("dkJitRot", "Rotation Jitter", 0, "deg", min=0),
                  ROW("dkR3", RU("dkScaleMin", "Scale Min", 100, "%", min=0), RU("dkScaleMax", "Scale Max", 100, "%", min=0)),
                  ROW("dkR4", RU("dkOpMin", "Opacity Min", 100, "%", min=0, max=100), RU("dkOpMax", "Opacity Max", 100, "%", min=0, max=100)),
                  SL("dkJitCol", "Colour Jitter (text, shapes)", 0, 100, 0, 0),
                  RU("dkSeed", "Seed", 1, "", 1), collapsed=True),
              TG("dkParent", "Parent Everything To A Control Null", True),
              TG("dkKeepOriginal", "Keep The Original Visible", True),
              BT("dkGoB", "Duplicate", "dkGo", "primary"))
    arr = SEC("dkTabArr", "Arrange In Time",
              LB("dkArrHelp", "Sequence the selected layers across a span (whole comp when From is not below To)."),
              ROW("dkR5", RU("dkArrFrom", "From", 0, "s", min=0), RU("dkArrTo", "To", 0, "s", min=0)),
              CH("dkArrMode", "Mode", ["Back To Back (trim to slot)", "Staggered Starts (hold to end)", "Spread Starts (keep lengths)"], 0),
              CH("dkArrOrder", "Order", ["Top To Bottom", "Bottom To Top"], 0),
              BT("dkArrB", "Arrange", "dkArrange", "primary"))
    panels = [{"id": "dkMain", "title": "Dupli-Kit", "icon": "layers", "placement": ["editor.panel"], "onOpen": "dkPat",
               "controls": [c["TABS"]("dkTabs", dup, arr)]}]
    return panel_fx("dupli-kit", "Dupli-Kit", "Dupli-Kit",
                    "Duplicate layers in a pattern (line, grid, circle or arc with orientation, random area) with"
                    " per-copy rotation, scale, opacity and time offsets, random position, rotation, scale, opacity,"
                    " colour and time, a control null over the array; arrange layers in time (back to back, staggered,"
                    " spread).", WF_JS + DK_JS, panels, std_actions("dk", "Dupli-Kit", "dkMain", "layers"))


EFFECTS.append(dupli_kit())


# ================================================================================================= MoveAnchorPoint 4
MA_JS = r"""
// ---- MoveAnchorPoint 4 ----
function maMove(fx, fy) {
    try {
        var ls = wfSel(1), mode = Number(ui.get("maMeasure")), keep = !!ui.get("maKeep"), c = wfComp(), t = c.time;
        if (Number(ui.get("maBox")) === 1 && ls.length > 1) {
            var u = wfUnion(ls.map(function (l) { return wfBounds(l, mode); }));
            var P = [u.x0 + (u.x1 - u.x0) * fx, u.y0 + (u.y1 - u.y0) * fy];
            ls.forEach(function (l) { wfSetAnchor(l, wfFromComp(l, P, t), keep); });
        } else ls.forEach(function (l) { wfSetAnchorFrac(l, fx, fy, mode, keep); });
        wfMsg("Anchor moved on " + ls.length + " layer(s)");
    } catch (err) { bxFail(err); }
}
function maTL() { maMove(0, 0); } function maTC() { maMove(0.5, 0); } function maTR() { maMove(1, 0); }
function maML() { maMove(0, 0.5); } function maMC() { maMove(0.5, 0.5); } function maMR() { maMove(1, 0.5); }
function maBL() { maMove(0, 1); } function maBC() { maMove(0.5, 1); } function maBR() { maMove(1, 1); }
function maCustom() { maMove(Number(ui.get("maX")) / 100, Number(ui.get("maY")) / 100); }
function maToCompCenter() {
    var ls = wfSel(1), c = wfComp(), t = c.time, keep = !!ui.get("maKeep");
    ls.forEach(function (l) { wfSetAnchor(l, wfFromComp(l, [c.width / 2, c.height / 2], t), keep); });
    wfMsg("Anchor at the comp centre");
}
function maToParent() {
    var ls = wfSel(1), t = wfComp().time, keep = !!ui.get("maKeep"), n = 0;
    ls.forEach(function (l) { var p = wfParent(l); if (!p) return; wfSetAnchor(l, wfFromComp(l, wfAnchorComp(p, t), t), keep); n++; });
    wfMsg(n ? "Anchor on the parent's anchor (" + n + ")" : "No selected layer has a parent.");
}
function maNudge(dx, dy) {
    var ls = wfSel(1), s = Number(ui.get("maNudge")), keep = !!ui.get("maKeep");
    ls.forEach(function (l) { var a = wfGet(l.anchorPoint); wfSetAnchor(l, [Number(a[0]) + dx * s, Number(a[1]) + dy * s], keep); });
}
function maNL() { maNudge(-1, 0); } function maNR() { maNudge(1, 0); } function maNU() { maNudge(0, -1); } function maND() { maNudge(0, 1); }
"""


def move_anchor():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, SL = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "SL"))
    ctl = [SEC("maSecGrid", "Anchor Point",
               ROW("maR1", BT("maTLB", "Top Left", "maTL"), BT("maTCB", "Top", "maTC"), BT("maTRB", "Top Right", "maTR")),
               ROW("maR2", BT("maMLB", "Left", "maML"), BT("maMCB", "Centre", "maMC", "primary"), BT("maMRB", "Right", "maMR")),
               ROW("maR3", BT("maBLB", "Bottom Left", "maBL"), BT("maBCB", "Bottom", "maBC"), BT("maBRB", "Bottom Right", "maBR"))),
           CH("maBox", "Box", ["Each Layer's Own Box", "Box Around The Selection (shared pivot)"], 0),
           TG("maKeep", "Keep Layers In Place", True),
           SEC("maSecCustom", "Custom",
               ROW("maR4", SL("maX", "X (%)", -100, 200, 50, 0), SL("maY", "Y (%)", -100, 200, 50, 0)),
               BT("maCustB", "Move To Custom Point", "maCustom"),
               ROW("maR5", BT("maCompB", "Comp Centre", "maToCompCenter"), BT("maParB", "Parent's Anchor", "maToParent")),
               RU("maNudge", "Nudge Step", 1, "px", 0, min=0),
               ROW("maR6", BT("maNLB", "Left", "maNL"), BT("maNUB", "Up", "maNU"), BT("maNDB", "Down", "maND"), BT("maNRB", "Right", "maNR")),
               collapsed=True),
           CH("maMeasure", "Layer Bounds", MEASURE_OPTS, 0)]
    panels = [{"id": "maMain", "title": "MoveAnchorPoint 4", "icon": "flag", "placement": ["editor.panel"], "controls": ctl}]
    extra = [{"id": "maQuick", "title": "Anchor To Centre", "placement": "layer.menu", "call": "maMC"}]
    return panel_fx("move-anchor-point", "MoveAnchorPoint 4", "MoveAnchorPoint 4",
                    "Move the anchor point to any of nine points of the layer's box (or of a box around the selection"
                    " for a shared pivot), to a custom percentage, the comp centre or the parent's anchor, or nudge it;"
                    " the layer stays in place, animated anchors and positions included; boxes from the layer size or"
                    " the rendered pixels.", WF_JS + MA_JS, panels, std_actions("ma", "MoveAnchorPoint 4", "maMain", "flag", extra))


EFFECTS.append(move_anchor())


# ================================================================================================= Quick Delete & Reset
QD_JS = r"""
// ---- Quick Delete & Reset ----
function qdLs() { return wfScope(Number(ui.get("qdScope"))); }
function qdOnly() { return !!ui.get("qdOnlyDisabled"); }
function qdKeys() {
    var ls = qdLs(), t = wfComp().time, n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var k = wfKeys(p); if (!k) return;
            var v = p.valueAtTime(t);
            while (wfKeys(p) > 0) p.removeKey(wfKeys(p));
            try { p.setValue(v); } catch (err) { }
            n += k;
        });
    });
    wfMsg("Deleted " + n + " keyframes (values kept from the playhead)");
}
function qdEffects() { var n = wfRemoveEffects(Number(ui.get("qdScope")), qdOnly()); wfMsg("Deleted " + n + " effects"); }
function qdMasks() { var n = 0; qdLs().forEach(function (l) { bxMasks(l).slice().reverse().forEach(function (m) { m.remove(); n++; }); }); wfMsg("Deleted " + n + " masks"); }
function qdExpr() { var n = wfClearExpr(Number(ui.get("qdScope")), qdOnly()); wfMsg("Deleted " + n + " expressions"); }
function qdFxOff() { wfMsg("Disabled " + wfEnableEffects(Number(ui.get("qdScope")), false) + " effects"); }
function qdFxOn() { wfMsg("Enabled " + wfEnableEffects(Number(ui.get("qdScope")), true) + " effects"); }
function qdExOff() { wfMsg("Disabled " + wfEnableExpr(Number(ui.get("qdScope")), false) + " expressions"); }
function qdExOn() { wfMsg("Enabled " + wfEnableExpr(Number(ui.get("qdScope")), true) + " expressions"); }
function qdMarkers() {
    var c = wfComp();
    if (!c.markers) throw new Error("This version does not list comp markers.");
    var ms = c.markers.slice(), n = 0;
    ms.forEach(function (m) { c.removeMarker(m.time); n++; });
    wfMsg("Deleted " + n + " comp markers");
}
function qdResetLayer(l) {
    var c = wfComp();
    var sz = wfOwnSize(l);
    var vals = {position: [c.width / 2, c.height / 2], scale: [100, 100, 100], rotation: 0, opacity: 100, rotationX: 0, rotationY: 0};
    if (ui.get("qdResetAnchor")) vals.anchorPoint = sz ? [sz[0] / 2, sz[1] / 2] : [0, 0];
    Object.keys(vals).forEach(function (n) {
        var p = wfTProp(l, n); if (!p) return;
        if (n === "rotationX" || n === "rotationY") { if (!l.threeD) return; }
        while (wfKeys(p) > 0) p.removeKey(wfKeys(p));
        try { p.expression = ""; } catch (err) { }
        var v = vals[n];
        try { p.setValue(Array.isArray(p.value) ? p.value.map(function (x, i) { return v[i] !== undefined ? v[i] : x; }) : v); } catch (err) { }
    });
    if (ui.get("qdResetAnchor") && !sz) {
        try { wfSetAnchorFrac(l, 0.5, 0.5, 0, false); var b = wfBounds(l, 0); var pos = wfTProp(l, "position"); if (pos) wfMoveBy(l, [c.width / 2 - (b.x0 + b.x1) / 2, c.height / 2 - (b.y0 + b.y1) / 2]); } catch (err) { }
    }
}
function qdTransform() { var ls = qdLs(); ls.forEach(qdResetLayer); wfMsg("Reset the transform of " + ls.length + " layer(s)"); }
function qdAll() {
    var ls = qdLs(), sc = Number(ui.get("qdScope"));
    ls.forEach(function (l) {
        bxEffects(l).slice().reverse().forEach(function (f) { f.remove(); });
        bxMasks(l).slice().reverse().forEach(function (m) { m.remove(); });
        wfAllProps(l, true).forEach(function (p) { try { p.expression = ""; } catch (err) { } while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); });
        qdResetLayer(l);
    });
    wfMsg("Reset everything on " + ls.length + " layer(s)");
}
"""


def quick_delete():
    c = controls()
    BT, CH, LB, ROW, SEC, TG = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG"))
    ctl = [CH("qdScope", "Act On", SCOPE_OPTS, 0),
           TG("qdOnlyDisabled", "Delete Only Disabled Effects / Expressions", False),
           SEC("qdSecDel", "Delete",
               ROW("qdR1", BT("qdKeysB", "Keyframes", "qdKeys", "danger"), BT("qdFxB", "Effects", "qdEffects", "danger"), BT("qdMaskB", "Masks", "qdMasks", "danger")),
               ROW("qdR2", BT("qdExprB", "Expressions", "qdExpr", "danger"), BT("qdMarkB", "Comp Markers", "qdMarkers", "danger")),
               LB("qdKeyHelp", "Deleting keyframes keeps each property at its value at the playhead.")),
           SEC("qdSecToggle", "Disable / Enable",
               ROW("qdR3", BT("qdFxOffB", "Effects Off", "qdFxOff"), BT("qdFxOnB", "Effects On", "qdFxOn")),
               ROW("qdR4", BT("qdExOffB", "Expressions Off", "qdExOff"), BT("qdExOnB", "Expressions On", "qdExOn"))),
           SEC("qdSecReset", "Reset",
               TG("qdResetAnchor", "Reset Anchor To The Layer Centre", True),
               ROW("qdR5", BT("qdTrB", "Reset Transform", "qdTransform"), BT("qdAllB", "Reset Everything", "qdAll", "danger")))]
    panels = [{"id": "qdMain", "title": "Quick Delete & Reset", "icon": "wrench", "placement": ["editor.panel"], "controls": ctl}]
    extra = [{"id": "qdQuickT", "title": "Quick Reset Transform", "placement": "layer.menu", "call": "qdTransform"}]
    return panel_fx("quick-delete-reset", "Quick Delete & Reset", "Quick Delete & Reset",
                    "One click to delete keyframes (values kept from the playhead), effects, masks, expressions or comp"
                    " markers, to disable or enable effects and expressions, or to reset the transform or everything,"
                    " on the selected layers or the whole comp; optionally only disabled effects and expressions.",
                    WF_JS + QD_JS, panels, std_actions("qd", "Quick Delete & Reset", "qdMain", "wrench", extra))


EFFECTS.append(quick_delete())


# ================================================================================================= SwissKnife
SK_JS = r"""
// ---- SwissKnife ----
function skReverse() { wfMsg("Reversed " + wfReverseOrder()); }
function skShuffle() { wfMsg("Shuffled " + wfShuffle(Number(ui.get("skSeed")) * 977 + 1)); }
function skSortX() { wfSortLayers("x"); } function skSortY() { wfSortLayers("y"); } function skSortName() { wfSortLayers("name"); } function skSortIn() { wfSortLayers("in"); }
function skOrder(ls, mode, seed) {
    var t = wfComp().time;
    if (mode === 1) return ls.slice().reverse();
    if (mode === 2) return ls.slice().sort(function (a, b) { return wfAnchorComp(a, t)[0] - wfAnchorComp(b, t)[0]; });
    if (mode === 3) { var r = wfRand(seed), s = ls.slice(); for (var i = s.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var q = s[i]; s[i] = s[j]; s[j] = q; } return s; }
    if (mode === 4) {
        var c = wfComp();
        return ls.slice().sort(function (a, b) { var p = wfAnchorComp(a, t), q = wfAnchorComp(b, t); return Math.hypot(p[0] - c.width / 2, p[1] - c.height / 2) - Math.hypot(q[0] - c.width / 2, q[1] - c.height / 2); });
    }
    return ls;
}
function skOffset() {
    var ls = skOrder(wfSortByIndex(wfSel(2, "at least 2 layers")), Number(ui.get("skOffOrder")), Number(ui.get("skSeed")) * 31 + 7);
    var f = wfFrame(), total = Number(ui.get("skOffFrames")) * f * (ls.length - 1), curve = Number(ui.get("skOffCurve"));
    var r = wfRand(Number(ui.get("skSeed")) * 17 + 3);
    var base = Math.min.apply(null, ls.map(function (l) { return l.inPoint; }));
    ls.forEach(function (l, i) {
        var u = ls.length > 1 ? i / (ls.length - 1) : 0;
        var e = curve === 1 ? u * u : curve === 2 ? 1 - (1 - u) * (1 - u) : curve === 3 ? u * u * (3 - 2 * u) : curve === 4 ? r() : u;
        wfShiftLayer(l, wfRound(base + total * e) - l.inPoint);
    });
    wfMsg("Offset " + ls.length + " layers over " + total.toFixed(2) + " s");
}
function skParallax3D() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers")), c = wfComp();
    var sp = Number(ui.get("skDepth")), comp = !!ui.get("skScaleComp"), zoom = Number(ui.get("skZoom"));
    var mid = (ls.length - 1) / 2;
    ls.forEach(function (l, i) {
        l.threeD = true;
        var z = (i - mid) * sp;
        var p = wfGet(l.position), np = [Number(p[0]), Number(p[1]), z];
        if (wfKeys(l.position)) wfOffsetProp(l.position, [0, 0, z - Number(p[2] || 0)]); else l.position.setValue(np);
        if (comp) {
            var k = (zoom + z) / zoom, s = wfGet(l.scale);
            if (wfKeys(l.scale) === 0) l.scale.setValue(s.map(function (v) { return Number(v) * k; }));
        }
    });
    if (ui.get("skAddCam")) {
        var cam = c.layers.addCamera();
        var move = Number(ui.get("skCamMove"));
        try {
            var p0 = wfGet(cam.position);
            var a = p0.slice(), b = p0.slice();
            var dir = Number(ui.get("skCamDir"));
            if (dir === 0) { a[0] -= move / 2; b[0] += move / 2; } else if (dir === 1) { a[1] -= move / 2; b[1] += move / 2; } else { a[2] = Number(a[2] || -zoom); b[2] = a[2] + move; }
            cam.position.setValueAtTime(0, a); cam.position.setValueAtTime(c.duration, b);
            for (var k2 = 1; k2 <= 2; k2++) cam.position.setTemporalEaseAtKey(k2, [new KeyframeEase(0, 40)], [new KeyframeEase(0, 40)]);
        } catch (err) { wfMsg("Camera added; animate it by hand (" + ((err && err.message) || err) + ")"); return; }
    }
    wfMsg("Spread " + ls.length + " layers in depth");
}
function skParallax2D() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers")), c = wfComp();
    var nm = String(ui.get("skCtlName") || "Parallax");
    var ctl = c.layers.byName ? c.layers.byName(nm) : null;
    if (!ctl) { ctl = c.layers.addNull(false); ctl.name = nm; wfSet(ctl.position, [c.width / 2, c.height / 2]); }
    var near = Number(ui.get("skNear")) / 100, far = Number(ui.get("skFar")) / 100, err = "";
    ls.forEach(function (l, i) {
        if (l === ctl) return;
        var k = ls.length > 1 ? near + (far - near) * i / (ls.length - 1) : near;
        l.position.expression = "c = thisComp.layer(\"" + nm.split("\"").join("\\\"") + "\").transform.position;\nvalue + (c - [" + (c.width / 2) + ", " + (c.height / 2) + "]) * " + k.toFixed(3);
        if (!err) { try { err = l.position.expressionError || ""; } catch (e) { err = ""; } }
    });
    wfMsg(err ? "Expression error: " + err : "Move the null " + nm + " to drive the parallax (top layer moves most)");
}
function skExtrude() {
    var ls = wfSel(1), n = Math.max(1, Math.round(Number(ui.get("skExtN")))), c = wfComp();
    var dx = Number(ui.get("skExtDX")), dy = Number(ui.get("skExtDY")), dark = Number(ui.get("skExtDark")) / 100, z3 = !!ui.get("skExt3D");
    var made = 0;
    ls.forEach(function (o) {
        var anc = wfGet(o.anchorPoint), nm = String(o.name).split("\"").join("\\\"");
        var fc = null; try { fc = o.fillColor ? o.fillColor.slice() : null; } catch (err) { fc = null; }
        for (var i = n; i >= 1; i--) {
            var d = o.duplicate();
            d.name = o.name + " Depth " + i;
            ["position", "scale", "rotation", "opacity", "anchorPoint"].forEach(function (pn) { var p = wfTProp(d, pn); if (!p) return; while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); try { p.expression = ""; } catch (err) { } });
            d.anchorPoint.setValue(anc.slice());
            d.parent = o;
            var pv = z3 ? [Number(anc[0]), Number(anc[1]), i * Math.hypot(dx, dy || 1)] : [Number(anc[0]) + dx * i, Number(anc[1]) + dy * i];
            if (Array.isArray(d.position.value) && d.position.value.length === 3 && pv.length === 2) pv.push(0);
            d.position.setValue(pv);
            d.scale.setValue(d.scale.value.map(function () { return 100; }));
            d.rotation.setValue(0);
            d.opacity.expression = "thisComp.layer(\"" + nm + "\").transform.opacity";
            if (fc) { var k = 1 - dark * i / n; try { d.fillColor = [fc[0] * k, fc[1] * k, fc[2] * k]; } catch (err) { } }
            d.moveTo(o.index + 1);
            made++;
        }
    });
    wfMsg("Extruded with " + made + " layers");
}
function skSlides() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers")), c = wfComp(), f = wfFrame();
    var dur = Number(ui.get("skSlideDur")), tr = Math.min(dur / 2, Number(ui.get("skSlideTr")) * f), type = Number(ui.get("skSlideType"));
    var t = c.time;
    ls.forEach(function (l, i) {
        wfShiftLayer(l, t - l.inPoint);
        l.outPoint = t + dur + (i < ls.length - 1 ? tr : 0);
        var a = t, b = t + tr, e1 = t + dur, e2 = t + dur + tr;
        var ease = function (p) { for (var k = 1; k <= wfKeys(p); k++) { try { p.setTemporalEaseAtKey(k, [new KeyframeEase(0, 50)], [new KeyframeEase(0, 50)]); } catch (err) { } } };
        if (type === 1 || type === 2) {
            l.opacity.setValueAtTime(a, i === 0 && type === 1 ? 100 : 0); l.opacity.setValueAtTime(b, 100);
            if (i < ls.length - 1) { l.opacity.setValueAtTime(e1, 100); l.opacity.setValueAtTime(e2, type === 2 ? 0 : 100); }
        }
        if (type === 2) {
            var s0 = wfGet(l.scale);
            l.scale.setValueAtTime(a, s0); l.scale.setValueAtTime(e2, s0.map(function (v) { return Number(v) * 1.12; }));
        }
        if (type === 3 || type === 4) {
            var p0 = wfGet(l.position), w = type === 3 ? [c.width, 0] : [0, c.height];
            if (i > 0) { l.position.setValueAtTime(a, wfAddVec(p0, w)); l.position.setValueAtTime(b, p0); }
            if (i < ls.length - 1) { l.position.setValueAtTime(e1, p0); l.position.setValueAtTime(e2, wfAddVec(p0, [-w[0], -w[1]])); }
            ease(l.position);
        }
        ease(l.opacity);
        t += dur;
    });
    wfMsg("Slideshow of " + ls.length + " slides, " + (t - c.time).toFixed(2) + " s");
}
function skLink() {
    var ls = wfSortByIndex(wfSel(2, "a leader (topmost) and followers")), lead = ls[0];
    var prop = ["position", "scale", "rotation", "opacity"][Number(ui.get("skLinkProp"))];
    var d = Number(ui.get("skLinkDelay")) * wfFrame(), chain = Number(ui.get("skLinkMode")) === 1, amt = Number(ui.get("skLinkAmt")) / 100;
    var err = "";
    for (var i = 1; i < ls.length; i++) {
        var src = chain ? ls[i - 1] : lead, nm = String(src.name).split("\"").join("\\\"");
        var delay = chain ? d : d * i;
        var p = wfTProp(ls[i], prop); if (!p) continue;
        var s = "thisComp.layer(\"" + nm + "\").transform." + prop;
        var base = s + ".valueAtTime(time - " + delay.toFixed(4) + ")";
        var restA = s + ".valueAtTime(0)";
        p.expression = amt === 1 && !ui.get("skLinkOffset") ? base : "value + (" + base + " - " + restA + ") * " + amt.toFixed(3);
        if (!err) { try { err = p.expressionError || ""; } catch (e) { err = ""; } }
    }
    wfMsg(err ? "Expression error: " + err : "Linked " + (ls.length - 1) + " layer(s) to " + (chain ? "the layer above each" : lead.name));
}
"""


def swiss_knife():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, SL, T = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "SL", "T"))
    order = SEC("skTabOrder", "Reorder",
                ROW("skR1", BT("skRevB", "Reverse", "skReverse"), BT("skShufB", "Shuffle", "skShuffle")),
                ROW("skR2", BT("skSXB", "By X", "skSortX"), BT("skSYB", "By Y", "skSortY"), BT("skSNB", "By Name", "skSortName"), BT("skSIB", "By In Point", "skSortIn")),
                RU("skSeed", "Random Seed", 1, "", 1))
    offset = SEC("skTabOffset", "Offset",
                 SL("skOffFrames", "Frames Between Layers", 0, 60, 3, 1),
                 CH("skOffOrder", "Order", ["Top To Bottom", "Bottom To Top", "Left To Right", "Random", "From The Centre Out"], 0),
                 CH("skOffCurve", "Spacing", ["Even", "Accelerate", "Decelerate", "Ease In And Out", "Random"], 0),
                 BT("skOffB", "Offset Animations", "skOffset", "primary"))
    para = SEC("skTabPara", "Parallax",
               SEC("skSec3D", "3D Depth",
                   RU("skDepth", "Depth Between Layers", 300, "px"),
                   TG("skScaleComp", "Keep On-Screen Size", True), RU("skZoom", "Camera Zoom (for size)", 2666, "px", min=1),
                   TG("skAddCam", "Add A Moving Camera", True),
                   CH("skCamDir", "Camera Move", ["Truck Left To Right", "Pedestal Up To Down", "Dolly In"], 0),
                   RU("skCamMove", "Camera Travel", 600, "px"),
                   BT("skP3B", "Spread In 3D", "skParallax3D", "primary")),
               SEC("skSec2D", "2D With A Control Null",
                   T("skCtlName", "Null Name", "Parallax", ""),
                   ROW("skR3", SL("skNear", "Top Layer (%)", 0, 300, 100, 0), SL("skFar", "Bottom Layer (%)", 0, 300, 15, 0)),
                   BT("skP2B", "Link 2D Parallax", "skParallax2D", "primary")))
    ext = SEC("skTabExt", "Extrude",
              SL("skExtN", "Depth Layers", 1, 60, 12, 1),
              ROW("skR4", RU("skExtDX", "Step X", 1.5, "px"), RU("skExtDY", "Step Y", 1.5, "px")),
              SL("skExtDark", "Darken To (%)", 0, 100, 55, 0),
              TG("skExt3D", "Stack In Z (3D layers) Instead", False),
              BT("skExtB", "Extrude", "skExtrude", "primary"))
    slides = SEC("skTabSlides", "Slideshow",
                 RU("skSlideDur", "Seconds Per Slide", 3, "s", 0, min=0.1),
                 SL("skSlideTr", "Transition (frames)", 0, 60, 12, 1),
                 CH("skSlideType", "Transition", ["Cut", "Crossfade", "Fade And Slow Zoom", "Slide Left", "Push Up"], 1),
                 LB("skSlideHelp", "Slides follow the layer order (top first) from the playhead."),
                 BT("skSlideB", "Build Slideshow", "skSlides", "primary"))
    link = SEC("skTabLink", "Link",
               LB("skLinkHelp", "Followers repeat the leader's (topmost layer's) motion with a delay."),
               CH("skLinkProp", "Property", ["Position", "Scale", "Rotation", "Opacity"], 0),
               CH("skLinkMode", "Each Follows", ["The Leader", "The Layer Above (chain)"], 0),
               SL("skLinkDelay", "Delay (frames)", 0, 60, 3, 1),
               SL("skLinkAmt", "Amount (%)", 0, 200, 100, 0),
               TG("skLinkOffset", "Keep Each Follower's Own Value", True),
               BT("skLinkB", "Link", "skLink", "primary"))
    panels = [{"id": "skMain", "title": "SwissKnife", "icon": "wrench", "placement": ["editor.panel"],
               "controls": [c["TABS"]("skTabs", order, offset, para, ext, slides, link)]}]
    return panel_fx("swiss-knife", "SwissKnife", "SwissKnife",
                    "Grouped tools: reorder layers (reverse, shuffle, by position, name or in point), offset animations"
                    " (order and spacing curves), parallax (3D depth with size compensation and a moving camera, or 2D"
                    " through a control null), extrude (stacked darkening copies, 2D or in Z), slideshows (crossfade,"
                    " zoom, slide, push) and delayed links between layers (leader or chain).",
                    WF_JS + SK_JS, panels, std_actions("sk", "SwissKnife", "skMain", "wrench"))


EFFECTS.append(swiss_knife())


# ================================================================================================= Ukramedia Smart Bundle
UK_JS = r"""
// ---- Ukramedia Smart Bundle ----
function ukEase(p) { for (var k = 1; k <= wfKeys(p); k++) { try { p.setTemporalEaseAtKey(k, wfEaseList(p, 40), wfEaseList(p, 40)); } catch (err) { } } }
function wfEaseList(p, inf) { var d = Array.isArray(p.value) && p.name !== "Position" && p.name !== "Anchor Point" ? p.value.length : 1; var a = []; for (var i = 0; i < d; i++) a.push(new KeyframeEase(0, inf)); return a; }
// Smart Bounce: after every key that ends a move, add decaying overshoot (elastic) or bounce keys
function ukBounce() {
    var ls = wfSel(1), f = wfFrame();
    var n = Math.round(Number(ui.get("ukBnN"))), el = Number(ui.get("ukBnAmp")) / 100, dec = Number(ui.get("ukBnDecay")) / 100;
    var per = Math.max(1, Number(ui.get("ukBnPeriod"))) * f, mode = Number(ui.get("ukBnMode")), made = 0;
    ls.forEach(function (l) {
        wfAllProps(l, false).forEach(function (p) {
            var keys = wfKeyList(p);
            if (keys.length < 2) return;
            var out = keys.slice();
            for (var k = 1; k < keys.length; k++) {
                var a = keys[k - 1], b = keys[k];
                var next = k + 1 < keys.length ? keys[k + 1].t : 1e9;
                var dv = Array.isArray(b.v) ? b.v.map(function (x, i) { return Number(x) - Number(a.v[i]); }) : Number(b.v) - Number(a.v);
                var mag = Array.isArray(dv) ? Math.hypot.apply(null, dv) : Math.abs(dv);
                if (mag < 1e-4) continue;
                var room = next - b.t;
                var pp = Math.min(per, room / (n + 1));
                if (pp < f * 0.99) continue;
                var amp = el;
                for (var j = 1; j <= n; j++) {
                    var s = (mode === 0 ? (j % 2 ? 1 : -1) : -1) * amp;
                    if (mode === 1 && j % 2 === 0) s = 0;
                    var v = Array.isArray(dv) ? b.v.map(function (x, i) { return Number(x) + dv[i] * s; }) : Number(b.v) + dv * s;
                    out.push({t: b.t + pp * j, v: v, ein: null, eout: null});
                    if (mode === 1 && j % 2 === 0) amp *= dec; else if (mode === 0) amp *= dec;
                }
                out.push({t: b.t + pp * (n + 1), v: b.v, ein: null, eout: null});
                made++;
            }
            wfWriteKeys(p, out);
            ukEase(p);
        });
    });
    wfMsg(made ? "Bounce added to " + made + " move(s)" : "No room after the keys, or no moves found.");
}
// BOUNCr: drop from above and bounce on the current position as the floor
function ukDrop() {
    var ls = wfSel(1), f = wfFrame(), c = wfComp();
    var H = Number(ui.get("ukDrH")), T = Math.max(2, Number(ui.get("ukDrT"))) * f, e = Number(ui.get("ukDrEl")) / 100, n = Math.round(Number(ui.get("ukDrN")));
    var squash = Number(ui.get("ukDrSquash")) / 100;
    ls.forEach(function (l) {
        var pos = l.position, t0 = c.time, p0 = wfGet(pos), floor = Number(p0[1]);
        while (wfKeys(pos) > 0) pos.removeKey(wfKeys(pos));
        var at = function (t, y, inf) { var v = p0.slice(); v[1] = y; pos.setValueAtTime(t, v); return t; };
        var t = t0, keysTop = [], keysHit = [];
        keysTop.push(at(t, floor - H)); t += T; keysHit.push(at(t, floor));
        var h = H, dt = T;
        for (var j = 1; j <= n; j++) {
            h *= e * e; dt *= e;
            if (h < 0.5 || dt < f) break;
            t += dt; keysTop.push(at(t, floor - h)); t += dt; keysHit.push(at(t, floor));
        }
        for (var k = 1; k <= wfKeys(pos); k++) {
            var kt = pos.keyTime(k), top = keysTop.some(function (x) { return Math.abs(x - kt) < 1e-6; });
            try { pos.setTemporalEaseAtKey(k, [new KeyframeEase(0, top ? 60 : 0.1)], [new KeyframeEase(0, top ? 60 : 0.1)]); } catch (err) { }
        }
        if (squash > 0) {
            var sc = l.scale, s0 = wfGet(sc);
            while (wfKeys(sc) > 0) sc.removeKey(wfKeys(sc));
            sc.setValueAtTime(t0, s0);
            keysHit.forEach(function (th, i) {
                var q = squash * Math.pow(e, i);
                var sq = s0.slice(); sq[0] = Number(s0[0]) * (1 + q); sq[1] = Number(s0[1]) * (1 - q);
                sc.setValueAtTime(Math.max(t0, th - f), s0); sc.setValueAtTime(th, sq); sc.setValueAtTime(th + 2 * f, s0);
            });
            try { wfSetAnchorFrac(l, 0.5, 1, 0, true); } catch (err) { }
        }
    });
    wfMsg("Drop and bounce on " + ls.length + " layer(s)");
}
// Smart Highlighter: a shape behind each text layer that wipes on
function ukHighlight() {
    var ls = wfTextLayers(), c = wfComp(), f = wfFrame(), t0 = c.time;
    var style = Number(ui.get("ukHlStyle")), pad = Number(ui.get("ukHlPad")), dur = Math.max(1, Number(ui.get("ukHlDur"))) * f;
    var col = wfHexToRgb(ui.get("ukHlColor")), dir = Number(ui.get("ukHlDir")), op = Number(ui.get("ukHlOpacity"));
    ls.forEach(function (tl) {
        var b = wfBounds(tl, 1);
        var hb = {x0: b.x0 - pad, x1: b.x1 + pad, y0: b.y0 - pad * 0.5, y1: b.y1 + pad * 0.5};
        if (style === 1) hb.y0 = b.y1 - (b.y1 - b.y0) * 0.28;
        if (style === 2) { var m = (b.y0 + b.y1) / 2, hh = (b.y1 - b.y0) * 0.08; hb.y0 = m - hh; hb.y1 = m + hh; hb.x0 = b.x0 - pad * 0.3; hb.x1 = b.x1 + pad * 0.3; }
        var sh = c.layers.addShape("square");
        sh.name = tl.name + " Highlight";
        try { sh.fillColor = col; } catch (err) { }
        sh.opacity.setValue(op);
        sh.moveTo(style === 2 ? tl.index : tl.index + 1);
        var sb = wfBounds(sh, 1);
        var w0 = Math.max(1, sb.x1 - sb.x0), h0 = Math.max(1, sb.y1 - sb.y0);
        var s = wfGet(sh.scale), sx = Number(s[0]) * (hb.x1 - hb.x0) / w0, sy = Number(s[1]) * (hb.y1 - hb.y0) / h0;
        sh.scale.setValue(s.map(function (v, i) { return i === 0 ? sx : i === 1 ? sy : v; }));
        wfSetAnchorFrac(sh, dir === 0 ? 0 : dir === 1 ? 1 : 0.5, 0.5, 1, true);
        var nb = wfBounds(sh, 1);
        var ax = dir === 0 ? hb.x0 : dir === 1 ? hb.x1 : (hb.x0 + hb.x1) / 2;
        var ac = wfAnchorComp(sh, t0);
        wfMoveBy(sh, [ax - ac[0], (hb.y0 + hb.y1) / 2 - ac[1]]);
        var full = wfGet(sh.scale), zero = full.slice(); zero[0] = 0;
        sh.scale.setValueAtTime(t0, zero); sh.scale.setValueAtTime(t0 + dur, full);
        try { sh.scale.setTemporalEaseAtKey(1, wfEaseList(sh.scale, 20), wfEaseList(sh.scale, 70)); sh.scale.setTemporalEaseAtKey(2, wfEaseList(sh.scale, 80), wfEaseList(sh.scale, 20)); } catch (err) { }
        sh.inPoint = tl.inPoint; sh.outPoint = tl.outPoint;
        if (ui.get("ukHlParent")) { var keep = wfAnchorComp(sh, t0); sh.parent = tl; var np = wfCompToParent(sh, keep, t0), cur = wfGet(sh.position); wfOffsetProp(sh.position, [np[0] - Number(cur[0]), np[1] - Number(cur[1])]); }
    });
    wfMsg("Highlight added to " + ls.length + " text layer(s)");
}
// ARROWd: an arrow that travels from the first selected layer to the second (or by a vector) and points where it goes
function ukArrow() {
    var c = wfComp(), f = wfFrame(), t0 = c.time, ls = wfSortByIndex(c.selectedLayers || []);
    var a, b;
    if (ls.length >= 2) { a = wfAnchorComp(ls[0], t0); b = wfAnchorComp(ls[1], t0); }
    else { a = [c.width * 0.3, c.height * 0.5]; b = [c.width * 0.7, c.height * 0.5]; }
    var dur = Math.max(2, Number(ui.get("ukArDur"))) * f, bend = Number(ui.get("ukArBend")) / 100, off = Number(ui.get("ukArAngle"));
    var ar = c.layers.addShape("arrow");
    ar.name = "Arrow";
    try { ar.fillColor = wfHexToRgb(ui.get("ukArColor")); } catch (err) { }
    var sz = Number(ui.get("ukArSize"));
    ar.scale.setValue(wfGet(ar.scale).map(function (v, i) { return i < 2 ? sz : v; }));
    var steps = bend !== 0 ? 6 : 1, dx = b[0] - a[0], dy = b[1] - a[1];
    var nx = -dy, ny = dx;
    var pt = function (u) { var h = 4 * u * (1 - u) * bend; return [a[0] + dx * u + nx * h, a[1] + dy * u + ny * h]; };
    var base = wfGet(ar.position);
    for (var i = 0; i <= steps; i++) {
        var u = i / steps, q = pt(u), v = base.slice(); v[0] = q[0]; v[1] = q[1];
        ar.position.setValueAtTime(t0 + dur * u, v);
        var q2 = pt(Math.min(1, u + 0.01)), q1 = pt(Math.max(0, u - 0.01));
        ar.rotation.setValueAtTime(t0 + dur * u, Math.atan2(q2[1] - q1[1], q2[0] - q1[0]) * 180 / Math.PI + off);
    }
    var s1 = wfGet(ar.scale), s0 = s1.map(function (v, i) { return i < 2 ? 0 : v; });
    var keysS = ar.scale; while (wfKeys(keysS) > 0) keysS.removeKey(1);
    keysS.setValueAtTime(t0, s0); keysS.setValueAtTime(t0 + Math.min(dur * 0.3, 8 * f), s1);
    if (ui.get("ukArOut")) { keysS.setValueAtTime(t0 + dur + 10 * f, s1); keysS.setValueAtTime(t0 + dur + 18 * f, s0); }
    ukEase(ar.position); ukEase(keysS);
    wfMsg("Arrow added");
}
"""


def ukramedia():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, SL, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "SL", "CO"))
    bounce = SEC("ukTabBounce", "Smart Bounce",
                 LB("ukBnHelp", "Adds overshoot after every move of the selected layers' keyframes."),
                 CH("ukBnMode", "Style", ["Elastic Overshoot", "Bounce Back"], 0),
                 SL("ukBnN", "Bounces", 1, 10, 3, 1), SL("ukBnAmp", "Strength (%)", 1, 80, 25, 0),
                 SL("ukBnDecay", "Keep Per Bounce (%)", 5, 95, 45, 0), SL("ukBnPeriod", "Frames Per Bounce", 1, 20, 4, 1),
                 BT("ukBnB", "Add Bounce", "ukBounce", "primary"))
    drop = SEC("ukTabDrop", "BOUNCr",
               LB("ukDrHelp", "Drops the selected layers from above onto where they are now, from the playhead."),
               RU("ukDrH", "Drop Height", 500, "px", min=1), SL("ukDrT", "Fall (frames)", 4, 60, 14, 1),
               SL("ukDrEl", "Elasticity (%)", 10, 90, 55, 0), SL("ukDrN", "Bounces", 0, 10, 4, 1),
               SL("ukDrSquash", "Squash On Impact (%)", 0, 50, 15, 0),
               BT("ukDrB", "Drop", "ukDrop", "primary"))
    hl = SEC("ukTabHl", "Smart Highlighter",
             CH("ukHlStyle", "Style", ["Marker", "Underline", "Strike Through"], 0),
             CO("ukHlColor", "Colour", "#FFE14D"), SL("ukHlOpacity", "Opacity (%)", 10, 100, 85, 0),
             RU("ukHlPad", "Padding", 14, "px", min=0), SL("ukHlDur", "Wipe (frames)", 2, 60, 12, 1),
             CH("ukHlDir", "Wipe From", ["Left", "Right", "Centre"], 0),
             TG("ukHlParent", "Parent To The Text", True),
             BT("ukHlB", "Highlight Selected Text", "ukHighlight", "primary"))
    arrow = SEC("ukTabArrow", "ARROWd",
                LB("ukArHelp", "Select two layers to go from the first to the second, or none for a left-to-right arrow."),
                CO("ukArColor", "Colour", "#FFFFFF"), SL("ukArSize", "Size (%)", 10, 300, 60, 0),
                SL("ukArDur", "Travel (frames)", 4, 120, 24, 1), SL("ukArBend", "Bend (%)", -60, 60, 20, 0),
                SL("ukArAngle", "Arrow Points (deg)", -180, 180, 0, 1),
                TG("ukArOut", "Shrink Away At The End", True),
                BT("ukArB", "Add Arrow", "ukArrow", "primary"))
    panels = [{"id": "ukMain", "title": "Ukramedia Smart Bundle", "icon": "sparkles", "placement": ["editor.panel"],
               "controls": [c["TABS"]("ukTabs", bounce, drop, hl, arrow)]}]
    return panel_fx("ukramedia-smart-bundle", "Ukramedia Smart Bundle", "Ukramedia Smart Bundle",
                    "Smart Bounce (elastic or bounce-back overshoot baked after every move), BOUNCr (drop and bounce"
                    " with elasticity and squash), Smart Highlighter (marker, underline or strike that wipes on behind"
                    " text) and ARROWd (an arrow that travels and turns between two layers). Smart Patterns is a"
                    " separate effect.", WF_JS + UK_JS, panels, std_actions("uk", "Ukramedia Smart Bundle", "ukMain", "sparkles"))


EFFECTS.append(ukramedia())


# ================================================================================================= Smart Patterns (shader)
SP = PX + r"""
float sp_box(vec2 q_p, vec2 q_b) { vec2 q_d = abs(q_p) - q_b; return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0); }
float sp_hex(vec2 q_p) { q_p = abs(q_p); return max(dot(q_p, normalize(vec2(1.0, 1.7320508))), q_p.x); }
vec2 sp_rot(vec2 q_v, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
// signed distance (in cells) to the pattern's ink: negative inside
float sp_field(vec2 q_g, int q_m, float q_t) {
    vec2 q_c = floor(q_g), q_f = fract(q_g) - 0.5;
    float q_r = thickness * 0.01;
    if (q_m == 0) return abs(fract(q_g.y) - 0.5) - q_r * 0.5;                                   // stripes
    if (q_m == 1) return length(q_f) - q_r * 0.5;                                                // dots
    if (q_m == 2) { vec2 q_k = step(0.5, fract(q_g * 0.5)); return (q_k.x == q_k.y ? -1.0 : 1.0) * (0.5 - max(abs(q_f.x), abs(q_f.y))); }   // checker
    if (q_m == 3) return min(abs(q_f.x), abs(q_f.y)) - q_r * 0.25;                               // grid
    if (q_m == 4) { float q_z = abs(fract(q_g.x) - 0.5) * 2.0 * zigzagHeight * 0.01; return abs(fract(q_g.y + q_z) - 0.5) - q_r * 0.5; }   // zigzag
    if (q_m == 5) { float q_w = sin(q_g.x * 6.2831853) * waveHeight * 0.01; return abs(fract(q_g.y + q_w) - 0.5) - q_r * 0.5; }           // waves
    if (q_m == 6) { vec2 q_p = vec2(q_f.x, 0.12 - q_f.y); float q_d = max(abs(q_p.x) * 0.866 + q_p.y * 0.5, -q_p.y); return q_d - q_r * 0.25; } // triangles
    if (q_m == 7) {                                                                              // hexagons
        vec2 q_s = vec2(1.0, 1.7320508), q_h = q_s * 0.5;
        vec2 q_a = mod(q_g, q_s) - q_h, q_b = mod(q_g - q_h, q_s) - q_h;
        vec2 q_gv = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        return sp_hex(q_gv) - q_r * 0.5;
    }
    if (q_m == 8) return (abs(q_f.x) + abs(q_f.y)) - q_r * 0.5;                                  // diamonds
    if (q_m == 9) { float q_a2 = sp_box(q_f, vec2(q_r * 0.5, 0.08)); float q_b2 = sp_box(q_f, vec2(0.08, q_r * 0.5)); return min(q_a2, q_b2); }   // plus
    if (q_m == 10) return abs(length(q_f) - q_r * 0.35) - 0.06;                                  // rings
    return abs(sp_box(q_f, vec2(q_r * 0.4))) - 0.05;                                             // squares outline
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv) - px_pt(origin);
    float q_t = aurea.time.x;
    float q_sz = max(cellSize * px_k(), 1.0);
    vec2 q_q = sp_rot(q_p, angle + rotationSpeed * 0.0174533 * q_t);
    vec2 q_dir = vec2(cos(scrollAngle), sin(scrollAngle));
    vec2 q_g = q_q / q_sz - q_dir * scrollSpeed * q_t;
    if (rowOffset != 0.0) q_g.x += floor(q_g.y) * rowOffset * 0.01;
    int q_m = int(pattern + 0.5);
    // per-cell scale pulse
    float q_pulse = 1.0;
    if (pulse > 0.0) { vec2 q_c = floor(q_g); q_pulse = 1.0 + pulse * 0.01 * sin(q_t * pulseSpeed * 6.2831853 + (q_c.x + q_c.y) * pulseSpread * 0.1); }
    vec2 q_gs = (fract(q_g) - 0.5) / q_pulse + 0.5 + floor(q_g);
    float q_d = sp_field(q_gs, q_m, q_t) * q_pulse;
    float q_aa = max(fwidth(q_d), 1e-4) * (0.75 + softness * 0.05);
    float q_ink = 1.0 - smoothstep(-q_aa, q_aa, q_d);
    if (invertPattern > 0.5) q_ink = 1.0 - q_ink;
    vec3 q_c1 = px_tolin(inkColor.rgb), q_c2 = px_tolin(paperColor.rgb);
    if (gradientInk > 0.5) q_c1 = mix(q_c1, px_tolin(inkColor2.rgb), clamp(dot(px_uv(px_px(uv)) - 0.5, vec2(cos(angle), sin(angle))) + 0.5, 0.0, 1.0));
    float q_pa = paperOpacity * 0.01;
    vec4 q_pat = vec4(q_c2 * q_pa, q_pa);
    q_pat = mix(q_pat, vec4(q_c1, 1.0), q_ink);
    int q_bm = int(composite + 0.5);
    vec4 q_out;
    if (q_bm == 0) q_out = q_pat * q_src.a;                                                       // inside the layer
    else if (q_bm == 1) q_out = q_pat + q_src * (1.0 - q_pat.a);                                 // over the layer
    else if (q_bm == 2) q_out = vec4(q_src.rgb * mix(vec3(1.0), q_c1, q_ink), q_src.a);          // multiply ink
    else if (q_bm == 3) q_out = q_src * q_ink;                                                    // pattern as matte
    else q_out = q_pat;                                                                           // pattern only
    return mix(q_src, q_out, opacity * 0.01);
}
"""


def smart_patterns():
    g = G()
    g.final(SP, [])
    params = [
        E("pattern", "Pattern", ["Stripes", "Dots", "Checker", "Grid", "Zigzag", "Waves", "Triangles", "Hexagons",
                                 "Diamonds", "Plus", "Rings", "Squares"], 0),
        F("cellSize", "Cell Size (px)", 60, 2, 2000),
        F("thickness", "Thickness (%)", 40, 1, 100),
        A("angle", "Angle", 45), PT("origin", "Origin", (0.5, 0.5)),
        F("zigzagHeight", "Zigzag Height (%)", 50, 0, 200), F("waveHeight", "Wave Height (%)", 25, 0, 200),
        F("rowOffset", "Row Offset (%)", 0, -100, 100),
        A("scrollAngle", "Scroll Direction", 0), F("scrollSpeed", "Scroll Speed (cells/s)", 0, -50, 50),
        F("rotationSpeed", "Rotation Speed (deg/s)", 0, -360, 360),
        F("pulse", "Pulse (%)", 0, 0, 100), F("pulseSpeed", "Pulse Speed (Hz)", 1, 0, 20), F("pulseSpread", "Pulse Spread", 3, 0, 50),
        C("inkColor", "Ink Colour", "#FFFFFF"), B("gradientInk", "Gradient Ink"), C("inkColor2", "Ink Colour 2", "#3DD6FF"),
        C("paperColor", "Background Colour", "#1D1F2B"), F("paperOpacity", "Background Opacity (%)", 0, 0, 100),
        B("invertPattern", "Invert"), F("softness", "Edge Softness", 1, 0, 40),
        E("composite", "Composite", ["Inside The Layer", "Over The Layer", "Multiply Ink", "Pattern As Matte", "Pattern Only"], 0),
        F("opacity", "Opacity (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Diagonal Stripes", "set": {}},
        {"name": "Polka Dots", "set": {"pattern": 1, "angle": 0, "rowOffset": 50, "thickness": 45, "paperOpacity": 100}},
        {"name": "Scrolling Checker", "set": {"pattern": 2, "angle": 0, "scrollSpeed": 0.5, "paperOpacity": 100}},
        {"name": "Blueprint Grid", "set": {"pattern": 3, "angle": 0, "thickness": 8, "inkColor": "#9CC8FF", "paperColor": "#123B7A", "paperOpacity": 100, "composite": 4}},
        {"name": "Zigzag Band", "set": {"pattern": 4, "angle": 0, "thickness": 30, "scrollSpeed": 0.4}},
        {"name": "Waves", "set": {"pattern": 5, "angle": 0, "thickness": 25, "scrollAngle": 90, "scrollSpeed": 0.3}},
        {"name": "Honeycomb", "set": {"pattern": 7, "angle": 0, "thickness": 85, "paperOpacity": 100, "inkColor": "#FFC23D", "paperColor": "#2B1D00"}},
        {"name": "Pulsing Diamonds", "set": {"pattern": 8, "angle": 0, "pulse": 30, "pulseSpeed": 1.2}},
        {"name": "Plus Signs", "set": {"pattern": 9, "angle": 0, "thickness": 50, "rowOffset": 50}},
        {"name": "Ring Field", "set": {"pattern": 10, "angle": 0, "gradientInk": True, "composite": 4, "paperOpacity": 100}},
    ]
    return fx("smart-patterns", "Smart Patterns", "Smart Patterns", "Generate",
              "Animated geometric patterns from the Ukramedia bundle tools: stripes, dots, checker, grid, zigzag,"
              " waves, triangles, hexagons, diamonds, plus signs, rings and squares with size, thickness, angle, row"
              " offset, scroll, rotation and per-cell pulse; ink gradient, background, and five ways to combine with"
              " the layer (inside, over, multiply, as matte, alone). Anti-aliased with screen-space derivatives.",
              params, g.passes, presets=presets)


EFFECTS.append(smart_patterns())
