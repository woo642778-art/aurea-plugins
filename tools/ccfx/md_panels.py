"""Media & production panels: Motion Bro (transitions and animation library), Overlord (SVG vector art to masked
layers and back), Cyclops (behind-the-scenes overlays: boxes, anchors, nulls, motion paths) and Rapid Reel
Composer (marker-based cutting and trimming).
"""
from px_common import fx
from ws_common import WF_JS, controls

EFFECTS = []


def panel_fx(slug, name, orig, desc, script, panels, actions, permissions=None):
    return fx(slug, name, orig, "Tools", desc, [], [], kind="panel", script=script,
              ui={"panels": panels, "actions": actions}, permissions=permissions or {})


def std_actions(prefix, title, panel, icon, extra=()):
    a = [{"id": prefix + "Open", "title": title, "placement": "editor.menu", "panel": panel},
         {"id": prefix + "BarA", "title": title, "placement": "layer.toolbar", "icon": icon, "panel": panel}]
    return a + list(extra)


# ================================================================================================= shared bits
MD_JS = r"""
// ---- media shared ----
function mdEaseList(p, inf, speed) {
    var d = 1;
    try { if (Array.isArray(p.value) && p.name !== "Position" && p.name !== "Anchor Point") d = p.value.length; } catch (err) { d = 1; }
    var a = [];
    for (var i = 0; i < d; i++) a.push(new KeyframeEase(speed || 0, wfClamp(inf, 0.1, 100)));
    return a;
}
// ease the keys of p between t0 and t1 (inclusive) in a named style
// 0 Linear, 1 Ease, 2 Strong Ease, 3 Snappy (fast start, long settle), 4 Anticipate (slow start, fast end)
function mdEaseRange(p, t0, t1, style) {
    var n = wfKeys(p);
    for (var k = 1; k <= n; k++) {
        var t = p.keyTime(k);
        if (t < t0 - WF_EPS || t > t1 + WF_EPS) continue;
        try {
            if (style === 0) { p.setInterpolationTypeAtKey(k, "linear"); continue; }
            var iin = style === 2 ? 85 : style === 3 ? 92 : style === 4 ? 20 : 60;
            var iout = style === 2 ? 85 : style === 3 ? 12 : style === 4 ? 90 : 60;
            p.setTemporalEaseAtKey(k, mdEaseList(p, iin), mdEaseList(p, iout));
        } catch (err) { }
    }
}
function mdFx(layer, key) {
    var fs = bxEffects(layer);
    for (var i = 0; i < fs.length; i++) { var m = ""; try { m = String(fs[i].matchName || ""); } catch (err) { m = ""; } if (m === key) return fs[i]; }
    return layer.addEffect(key);
}
function mdFxProp(f, ids) {
    for (var i = 0; i < ids.length; i++) { var p = null; try { p = f.property(ids[i]); } catch (err) { p = null; } if (p) return p; }
    return null;
}
function mdVec(v) { return Array.isArray(v) ? v.slice() : v; }
function mdScaleVal(v, k) { return Array.isArray(v) ? v.map(function (x, i) { return i < 2 ? Number(x) * (Array.isArray(k) ? k[i] : k) : x; }) : Number(v) * k; }
function mdAdd(v, d) { if (!Array.isArray(v)) return Number(v) + Number(d); return v.map(function (x, i) { return i < d.length ? Number(x) + d[i] : x; }); }
function mdLerp(a, b, u) { if (!Array.isArray(a)) return Number(a) + (Number(b) - Number(a)) * u; return a.map(function (x, i) { return Number(x) + (Number(b[i]) - Number(x)) * u; }); }
"""


# ================================================================================================= Motion Bro
MB_TRANS = ["Crossfade", "Dip To Color", "Push", "Slide Over", "Linear Wipe", "Clock Wipe", "Circle Iris",
            "Polygon Iris", "Zoom Through", "Whip Pan", "Spin Zoom", "Blinds", "Checker", "Pixelate",
            "Glitch Slices", "RGB Split", "Light Leak", "Luma Fade", "Ripple", "Swirl", "Card Flip", "Doors",
            "Tiles Scale", "Burn Dissolve", "Star Iris", "Morph Displace", "Stretch", "Kaleido", "Blur Dissolve",
            "Flash Cut"]
MB_ANIMS = [("fade", "Fade"), ("slide", "Slide"), ("scaleUp", "Scale"), ("pop", "Pop"), ("spin", "Spin"),
            ("drop", "Drop Bounce"), ("blur", "Blur"), ("rise", "Rise"), ("zoomLarge", "Zoom From Large"),
            ("swing", "Swing"), ("elastic", "Elastic"), ("flash", "Glow Flash"), ("stretch", "Stretch"),
            ("typewriter", "Typewriter (text)")]
MB_EMPH = [("pulse", "Pulse"), ("shake", "Shake"), ("wiggle", "Wiggle (expression)"), ("heartbeat", "Heartbeat"),
           ("jello", "Jello"), ("spin360", "Spin 360"), ("float", "Float (expression)"), ("blink", "Blink")]

MB_JS = r"""
// ---- Motion Bro ----
var MB_TRANS = __TRANS__;
var MB_ANIMS = __ANIMS__;
var MB_EMPH = __EMPH__;
var MB_FXKEY = "community.mdfx.motion-bro-transitions";
var mbTr = 2, mbAn = 0, mbEm = 0, mbLib = -1;
function mbDur() { return Math.max(1, Math.round(Number(ui.get("mbDur")))) * wfFrame(); }
function mbStyle() { return Number(ui.get("mbEase")); }
function mbDirVec() { var d = Number(ui.get("mbDir")); return [[-1, 0], [1, 0], [0, -1], [0, 1]][d]; }
function mbDirAngle() { var d = Number(ui.get("mbDir")); return [180, 0, 270, 90][d]; }
function mbInit() {
    ui.setItems("mbTrList", MB_TRANS.map(function (n, i) { return {id: String(i), label: n}; }));
    ui.setItems("mbAnList", MB_ANIMS.map(function (a, i) { return {id: String(i), label: a[1]}; }));
    ui.setItems("mbEmList", MB_EMPH.map(function (a, i) { return {id: String(i), label: a[1]}; }));
    mbLibRefresh();
}
function mbTrPick(id) { mbTr = Number(id); ui.setText("mbTrInfo", "Selected: " + MB_TRANS[mbTr]); }
function mbAnPick(id) { mbAn = Number(id); ui.setText("mbAnInfo", "Selected: " + MB_ANIMS[mbAn][1]); }
function mbEmPick(id) { mbEm = Number(id); ui.setText("mbEmInfo", "Selected: " + MB_EMPH[mbEm][1]); }

// ---------------- transitions
function mbFindFx(layer) {
    var fs = bxEffects(layer);
    for (var i = 0; i < fs.length; i++) {
        var m = ""; try { m = String(fs[i].matchName || ""); } catch (err) { m = ""; }
        if (m === MB_FXKEY || m.indexOf("motion-bro-transitions") >= 0) return fs[i];
    }
    return null;
}
function mbSetP(f, ids, v) { var p = mdFxProp(f, ids); if (!p) return false; try { while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); p.setValue(v); return true; } catch (err) { return false; } }
function mbTransition() {
    var c = wfComp(), ls = wfSortByIndex(wfSel(1));
    var A = ls[0], B = ls.length > 1 ? ls[1] : null;
    var D = mbDur();
    var at = Number(ui.get("mbTrAt"));
    var t0;
    if (at === 0) t0 = c.time;
    else if (at === 1) t0 = Math.max(A.inPoint, A.outPoint - D);
    else t0 = c.time - D / 2;
    t0 = Math.max(0, wfRound(t0));
    var f = mbFindFx(A);
    if (!f) { try { f = A.addEffect(MB_FXKEY); } catch (err) { f = null; } }
    if (!f) throw new Error("Apply the Motion Bro Transitions effect to the layer " + A.name + " once (Effects > Plugins > Media Transitions), then press Apply again.");
    mbSetP(f, ["transition", "Transition"], mbTr);
    mbSetP(f, ["animMode", "Timing"], 1);
    mbSetP(f, ["direction", "Direction"], mbDirAngle());
    mbSetP(f, ["tColor", "Color"], wfHexToRgb(ui.get("mbColor")).concat([1]));
    mbSetP(f, ["blurAmount", "Motion Blur (%)"], Number(ui.get("mbBlur")));
    mbSetP(f, ["intensity", "Intensity (%)"], Number(ui.get("mbIntensity")));
    mbSetP(f, ["reverseT", "Reverse"], false);
    var pr = mdFxProp(f, ["progress", "Progress (%)"]);
    if (!pr) throw new Error("The effect has no Progress control.");
    while (wfKeys(pr) > 0) pr.removeKey(wfKeys(pr));
    pr.setValueAtTime(t0, 0); pr.setValueAtTime(t0 + D, 100);
    mdEaseRange(pr, t0, t0 + D, mbStyle());
    var linked = false;
    if (B) {
        // the incoming layer: try to connect it, else it is revealed through A's transparency underneath
        var li = mdFxProp(f, ["incoming", "Incoming Layer"]);
        if (li) { var tries = [B, B.id, B.index]; for (var i = 0; i < tries.length && !linked; i++) { try { li.setValue(tries[i]); linked = true; } catch (err) { linked = false; } } }
        if (B.inPoint > t0) B.inPoint = t0;
        if (ui.get("mbTrim")) A.outPoint = Math.min(A.outPoint, t0 + D);
    }
    wfMsg(MB_TRANS[mbTr] + " on " + A.name + " from " + t0.toFixed(2) + " s (" + D.toFixed(2) + " s)" + (B ? (linked ? ", incoming " + B.name : ", " + B.name + " is revealed underneath (connect it as Incoming Layer for push-type moves)") : ""));
}

// ---------------- animations
// a recipe returns the state a layer animates from (in) or to (out): offsets relative to its rest values
function mbState(kind, l, dist) {
    var d = mbDirVec();
    var s = {pos: null, scale: null, rot: null, op: null, blur: 0, glow: 0, over: null};
    if (kind === "fade") s.op = 0;
    else if (kind === "slide") { s.pos = [d[0] * dist, d[1] * dist]; if (ui.get("mbFadeToo")) s.op = 0; }
    else if (kind === "scaleUp") { s.scale = 0; if (ui.get("mbFadeToo")) s.op = 0; }
    else if (kind === "pop") { s.scale = 0; s.over = {scale: 1 + Number(ui.get("mbOver")) / 100}; }
    else if (kind === "spin") { s.rot = (d[0] + d[1] >= 0 ? 1 : -1) * 180; s.scale = 0.3; s.op = 0; }
    else if (kind === "drop") { s.pos = [0, -dist]; s.bounce = true; }
    else if (kind === "blur") { s.blur = 60; s.op = 0; }
    else if (kind === "rise") { s.pos = [0, dist * 0.35]; s.op = 0; }
    else if (kind === "zoomLarge") { s.scale = 3; s.op = 0; s.blur = 25; }
    else if (kind === "swing") { s.rot = (d[0] >= 0 ? -1 : 1) * 90; s.op = 0; s.over = {rot: (d[0] >= 0 ? 1 : -1) * Number(ui.get("mbOver")) * 0.4}; }
    else if (kind === "elastic") { s.scale = 0; s.elastic = true; }
    else if (kind === "flash") { s.glow = 120; s.op = 0; }
    else if (kind === "stretch") { s.scale = d[1] === 0 ? [3, 0.15] : [0.15, 3]; s.op = 0; }
    return s;
}
function mbKeyProp(p, tRest, tState, rest, state, extra) {
    p.setValueAtTime(tState, state);
    if (extra) extra.forEach(function (e) { p.setValueAtTime(e.t, e.v); });
    p.setValueAtTime(tRest, rest);
}
function mbApplyOne(l, kind, isIn, t0, D) {
    var style = mbStyle(), dist = Number(ui.get("mbDist"));
    if (kind === "typewriter") return false;
    var s = mbState(kind, l, dist);
    var tS = isIn ? t0 : t0 + D, tR = isIn ? t0 + D : t0;
    var tOver = isIn ? t0 + D * 0.7 : t0 + D * 0.3;
    var keyed = [];
    if (s.pos) {
        var p = l.position, r = mdVec(p.valueAtTime(tR)), st = mdAdd(r, s.pos), ex = null;
        if (s.bounce && isIn) {
            var h = Math.abs(s.pos[1]);
            var tHit = t0 + D * 0.55;
            ex = [{t: tHit, v: r}, {t: t0 + D * 0.72, v: mdAdd(r, [0, -h * 0.18])}, {t: t0 + D * 0.86, v: r}, {t: t0 + D * 0.93, v: mdAdd(r, [0, -h * 0.05])}];
        }
        mbKeyProp(p, tR, tS, r, st, ex); keyed.push(p);
    }
    if (s.scale !== null) {
        var sp = l.scale, sr = mdVec(sp.valueAtTime(tR)), ss = mdScaleVal(sr, s.scale), sx = null;
        if (s.over && s.over.scale) sx = [{t: tOver, v: mdScaleVal(sr, s.over.scale)}];
        if (s.elastic) {
            var a = Number(ui.get("mbOver")) / 100;
            sx = isIn ? [{t: t0 + D * 0.45, v: mdScaleVal(sr, 1 + a * 1.4)}, {t: t0 + D * 0.65, v: mdScaleVal(sr, 1 - a * 0.6)}, {t: t0 + D * 0.82, v: mdScaleVal(sr, 1 + a * 0.25)}]
                      : [{t: t0 + D * 0.2, v: mdScaleVal(sr, 1 + a * 0.6)}, {t: t0 + D * 0.4, v: mdScaleVal(sr, 1 - a * 0.3)}];
        }
        mbKeyProp(sp, tR, tS, sr, ss, sx); keyed.push(sp);
    }
    if (s.rot !== null) {
        var rp = l.rotation, rr = Number(rp.valueAtTime(tR)), rx = null;
        if (s.over && s.over.rot) rx = [{t: tOver, v: rr + s.over.rot}];
        mbKeyProp(rp, tR, tS, rr, rr + s.rot, rx); keyed.push(rp);
    }
    if (s.op !== null) {
        var op = l.opacity, orr = Number(op.valueAtTime(tR));
        // opacity settles sooner than the motion so the layer is readable while it lands
        var tOp = isIn ? t0 + D * 0.6 : t0 + D * 0.4;
        op.setValueAtTime(tS, s.op); op.setValueAtTime(isIn ? tOp : tR, orr); if (!isIn) op.setValueAtTime(t0 + D, s.op);
        if (isIn) op.setValueAtTime(tR, orr);
        keyed.push(op);
    }
    if (s.blur) {
        var bf = mdFx(l, "aurea.blur.gaussian"), bp = mdFxProp(bf, ["blurriness", "Blurriness"]);
        if (bp) { bp.setValueAtTime(tS, s.blur); bp.setValueAtTime(tR, 0); keyed.push(bp); }
    }
    if (s.glow) {
        var gf = mdFx(l, "aurea.light.glow"), gp = mdFxProp(gf, ["radius", "Radius"]);
        if (gp) { gp.setValueAtTime(tS, s.glow); gp.setValueAtTime(tR, 0); keyed.push(gp); }
    }
    keyed.forEach(function (p) { mdEaseRange(p, t0, t0 + D, s.bounce || s.elastic ? 1 : style); });
    if (s.bounce) {
        // the hits are sharp: linear into each floor contact
        var pp = l.position;
        for (var k = 1; k <= wfKeys(pp); k++) { var tk = pp.keyTime(k); if (tk > t0 + D * 0.5 && tk < t0 + D * 0.99 && Math.abs(Number(pp.keyValue(k)[1]) - Number(pp.valueAtTime(t0 + D)[1])) < 0.01) { try { pp.setTemporalEaseAtKey(k, mdEaseList(pp, 0.1), mdEaseList(pp, 0.1)); } catch (err) { } } }
    }
    return true;
}
function mbAnimate(which) {
    var c = wfComp(), ls = wfSortByIndex(wfSel(1)), D = mbDur(), kind = MB_ANIMS[mbAn][0];
    var stag = Number(ui.get("mbStagger")) * wfFrame(), n = 0, skipped = 0;
    if (kind === "typewriter") {
        var tl = wfTextLayers();
        if (!tl.length) throw new Error("Typewriter needs selected text layers.");
        var len = Math.max.apply(null, tl.map(function (l) { return String(wfDoc(l, c.time).text || "").length; }));
        var tt = Number(ui.get("mbAnAt")) === 0 ? c.time : Math.min.apply(null, tl.map(function (l) { return l.inPoint; }));
        wfTypewriter({t0: wfRound(tt), rate: Math.max(1, len / Math.max(D, wfFrame())), byWord: false, cursor: "", blink: 0, blinks: 0});
        wfMsg("Typewriter on " + tl.length + " text layer(s)");
        return;
    }
    ls.forEach(function (l, i) {
        var off = stag * i;
        var doIn = which !== 1, doOut = which !== 0;
        if (doIn) { var ti = Number(ui.get("mbAnAt")) === 0 ? c.time + off : l.inPoint + off; if (mbApplyOne(l, kind, true, wfRound(ti), D)) n++; else skipped++; }
        if (doOut) { var to = Number(ui.get("mbAnAt")) === 0 ? c.time + off : l.outPoint - D - off; if (mbApplyOne(l, kind, false, wfRound(Math.max(0, to)), D)) n++; else skipped++; }
    });
    wfMsg(MB_ANIMS[mbAn][1] + ": " + n + " animation(s)" + (skipped ? ", " + skipped + " skipped (needs text layers)" : ""));
}
function mbIn() { mbAnimate(0); } function mbOut() { mbAnimate(1); } function mbInOut() { mbAnimate(2); }
function mbEmphasis() {
    var c = wfComp(), ls = wfSortByIndex(wfSel(1)), D = mbDur(), kind = MB_EMPH[mbEm][0], style = mbStyle();
    var amt = Number(ui.get("mbOver")) / 100, stag = Number(ui.get("mbStagger")) * wfFrame();
    var err = "";
    ls.forEach(function (l, i) {
        var t0 = wfRound(c.time + stag * i), keyed = [];
        if (kind === "pulse" || kind === "heartbeat" || kind === "jello") {
            var sp = l.scale, r = mdVec(sp.valueAtTime(t0));
            var seq = kind === "pulse" ? [[0, 1], [0.45, 1 + amt], [1, 1]]
                    : kind === "heartbeat" ? [[0, 1], [0.15, 1 + amt], [0.3, 1], [0.45, 1 + amt * 0.7], [0.65, 1], [1, 1]]
                    : [[0, [1, 1]], [0.2, [1 + amt, 1 - amt]], [0.4, [1 - amt * 0.6, 1 + amt * 0.6]], [0.6, [1 + amt * 0.3, 1 - amt * 0.3]], [0.8, [1 - amt * 0.1, 1 + amt * 0.1]], [1, [1, 1]]];
            seq.forEach(function (q) { sp.setValueAtTime(t0 + D * q[0], mdScaleVal(r, q[1])); });
            keyed.push(sp);
        } else if (kind === "shake") {
            var pp = l.position, pr = mdVec(pp.valueAtTime(t0)), rnd = wfRand(l.index * 7 + 3), dist = Number(ui.get("mbDist")) * 0.08;
            var steps = Math.max(4, Math.round(D / wfFrame() / 2));
            for (var k = 0; k <= steps; k++) {
                var u = k / steps, a = k === 0 || k === steps ? 0 : (1 - u) * dist;
                pp.setValueAtTime(t0 + D * u, mdAdd(pr, [(rnd() - 0.5) * 2 * a, (rnd() - 0.5) * 2 * a]));
            }
            keyed.push(pp);
        } else if (kind === "spin360") {
            var rp = l.rotation, rr = Number(rp.valueAtTime(t0));
            rp.setValueAtTime(t0, rr); rp.setValueAtTime(t0 + D, rr + (mbDirVec()[0] < 0 ? -360 : 360)); keyed.push(rp);
        } else if (kind === "blink") {
            var op = l.opacity, o0 = Number(op.valueAtTime(t0)), nb = 3;
            for (var b = 0; b <= nb * 2; b++) op.setValueAtTime(t0 + D * b / (nb * 2), b % 2 ? o0 * 0.2 : o0);
            for (var kk = 1; kk <= wfKeys(op); kk++) { try { op.setInterpolationTypeAtKey(kk, "hold"); } catch (e) { } }
        } else if (kind === "wiggle") {
            l.position.expression = "wiggle(" + (2 + amt * 4).toFixed(2) + ", " + Math.max(1, Number(ui.get("mbDist")) * 0.05).toFixed(1) + ")";
            try { err = err || l.position.expressionError || ""; } catch (e) { }
        } else if (kind === "float") {
            l.position.expression = "value + [0, Math.sin(time * " + (1 + amt * 3).toFixed(2) + ") * " + Math.max(1, Number(ui.get("mbDist")) * 0.03).toFixed(1) + "]";
            try { err = err || l.position.expressionError || ""; } catch (e) { }
        }
        keyed.forEach(function (p) { mdEaseRange(p, t0, t0 + D, kind === "shake" ? 0 : style); });
    });
    wfMsg(err ? "Expression error: " + err : MB_EMPH[mbEm][1] + " on " + ls.length + " layer(s)");
}
// ---------------- library (saved animations)
function mbLibData() { return storage.get("mb.lib", []); }
function mbLibRefresh() {
    var L = mbLibData();
    ui.setItems("mbLibList", L.slice(0, 200).map(function (a, i) { return {id: String(i), label: a.name, detail: (a.anim.length || 0).toFixed(2) + " s, " + Object.keys(a.anim.props).length + " properties"}; }));
}
function mbLibPick(id) { mbLib = Number(id); }
function mbLibSave() {
    var l = wfSel(1)[0], a = wfCaptureAnim(l, false);
    if (!Object.keys(a.props).length) throw new Error("The layer has no keyframes or expressions to save.");
    var L = mbLibData(), nm = String(ui.get("mbLibName") || "") || l.name + " animation";
    L.push({name: nm, anim: a}); storage.set("mb.lib", L); mbLibRefresh(); wfMsg("Saved " + nm);
}
function mbLibApply() {
    var L = mbLibData(); if (mbLib < 0 || !L[mbLib]) throw new Error("Pick an animation in the list.");
    var c = wfComp(), ls = wfSortByIndex(wfSel(1));
    var n = wfApplyAnim(L[mbLib].anim, ls, c.time, true, Math.max(0.05, Number(ui.get("mbLibSpeed")) / 100));
    wfMsg("Applied " + L[mbLib].name + " (" + n + ")");
}
function mbLibDelete() { var L = mbLibData(); if (mbLib < 0 || !L[mbLib]) return; var nm = L[mbLib].name; L.splice(mbLib, 1); storage.set("mb.lib", L); mbLib = -1; mbLibRefresh(); wfMsg("Deleted " + nm); }
function mbLibExport() { clipboard.writeText(JSON.stringify({format: "motionbro-aurea", items: mbLibData()})); wfMsg("Library copied to the clipboard"); }
function mbLibImport() {
    var o = null; try { o = JSON.parse(String(clipboard.readText() || "")); } catch (err) { o = null; }
    if (!o || o.format !== "motionbro-aurea" || !Array.isArray(o.items)) throw new Error("The clipboard does not hold a Motion Bro library.");
    var L = mbLibData().concat(o.items.filter(function (x) { return x && x.name && x.anim && x.anim.props; }));
    storage.set("mb.lib", L); mbLibRefresh(); wfMsg("Library now has " + L.length + " animations");
}
"""
MB_JS = (MB_JS.replace("__TRANS__", repr(MB_TRANS).replace("'", '"'))
         .replace("__ANIMS__", "[" + ", ".join(f'["{a}", "{b}"]' for a, b in MB_ANIMS) + "]")
         .replace("__EMPH__", "[" + ", ".join(f'["{a}", "{b}"]' for a, b in MB_EMPH) + "]"))


def motion_bro():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, CO, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "CO", "T"))
    common = SEC("mbSecSet", "Settings",
                 ROW("mbR0", SL("mbDur", "Duration (frames)", 2, 120, 18, 1), CH("mbEase", "Ease", ["Linear", "Ease", "Strong Ease", "Snappy", "Anticipate"], 2)),
                 CH("mbDir", "Direction", ["From / To Left", "From / To Right", "From / To Top", "From / To Bottom"], 0),
                 ROW("mbR1", SL("mbDist", "Distance (px)", 0, 2000, 400, 1), SL("mbOver", "Overshoot / Amount (%)", 0, 80, 15, 0)),
                 ROW("mbR2", SL("mbStagger", "Stagger (frames)", 0, 30, 0, 1), TG("mbFadeToo", "Fade With Moves", True)),
                 CO("mbColor", "Color", "#FFFFFF"), collapsed=True)
    trans = SEC("mbTabTr", "Transitions",
                LB("mbTrHelp", "Select the outgoing layer (top) and the incoming layer (below), or one layer for a transition out."),
                L("mbTrList", "Transition", "mbTrPick"), LB("mbTrInfo", "Selected: Push"),
                CH("mbTrAt", "Place", ["Start At Playhead", "End At Outgoing Layer's Out Point", "Centred On Playhead"], 0),
                ROW("mbR3", SL("mbBlur", "Motion Blur (%)", 0, 300, 100, 0), SL("mbIntensity", "Intensity (%)", 0, 300, 100, 0)),
                TG("mbTrim", "Trim The Outgoing Layer At The End", True),
                BT("mbTrB", "Apply Transition", "mbTransition", "primary"))
    anims = SEC("mbTabAn", "Animations",
                L("mbAnList", "Animation", "mbAnPick"), LB("mbAnInfo", "Selected: Fade"),
                CH("mbAnAt", "Timing", ["At Playhead", "At Layer In / Out Points"], 1),
                ROW("mbR4", BT("mbInB", "In", "mbIn", "primary"), BT("mbOutB", "Out", "mbOut"), BT("mbIOB", "In + Out", "mbInOut")))
    emph = SEC("mbTabEm", "Emphasis",
               L("mbEmList", "Emphasis", "mbEmPick"), LB("mbEmInfo", "Selected: Pulse"),
               BT("mbEmB", "Apply At Playhead", "mbEmphasis", "primary"))
    lib = SEC("mbTabLib", "My Presets",
              T("mbLibName", "Name", "", "Name of the animation to save"),
              BT("mbLibSaveB", "Save Selected Layer's Animation", "mbLibSave"),
              L("mbLibList", "Saved", "mbLibPick"),
              SL("mbLibSpeed", "Speed (%)", 10, 400, 100, 0),
              ROW("mbR5", BT("mbLibApplyB", "Apply", "mbLibApply", "primary"), BT("mbLibDelB", "Delete", "mbLibDelete", "danger")),
              ROW("mbR6", BT("mbLibExpB", "Export", "mbLibExport"), BT("mbLibImpB", "Import", "mbLibImport")))
    panels = [{"id": "mbMain", "title": "Motion Bro", "icon": "film", "placement": ["editor.panel", "editor.fullscreen"], "onOpen": "mbInit",
               "controls": [common, c["TABS"]("mbTabs", trans, anims, emph, lib)]}]
    return panel_fx("motion-bro", "Motion Bro", "Motion Bro",
                    "One-click transitions and animations: 30 transitions between two layers driven by the Motion Bro"
                    " Transitions effect (duration, ease, direction, motion blur, intensity, colour, placement), 14"
                    " in / out animations and 8 emphasis animations built from keyframes on the layer's own values"
                    " (with stagger), and a library of your own saved animations with export and import.",
                    WF_JS + MD_JS + MB_JS, panels, std_actions("mb", "Motion Bro", "mbMain", "film"), {"clipboard": True})


EFFECTS.append(motion_bro())


# ================================================================================================= Overlord
OV_JS = r"""
// ---- Overlord: SVG <-> masked layers ----
function ovIsWS(ch) { return ch === " " || ch === "\n" || ch === "\r" || ch === "\t"; }
function ovIsNumStart(ch) { return (ch >= "0" && ch <= "9") || ch === "-" || ch === "+" || ch === "."; }
// ---------- XML
function ovParseXML(s) {
    var root = {tag: "#root", attrs: {}, children: [], text: ""}, stack = [root], i = 0, n = s.length;
    while (i < n) {
        var lt = s.indexOf("<", i);
        if (lt < 0) { stack[stack.length - 1].text += s.slice(i); break; }
        if (lt > i) stack[stack.length - 1].text += s.slice(i, lt);
        if (s.substr(lt, 4) === "<!--") { var e1 = s.indexOf("-->", lt); i = e1 < 0 ? n : e1 + 3; continue; }
        if (s.substr(lt, 9) === "<![CDATA[") { var e2 = s.indexOf("]]>", lt); stack[stack.length - 1].text += s.slice(lt + 9, e2 < 0 ? n : e2); i = e2 < 0 ? n : e2 + 3; continue; }
        if (s.charAt(lt + 1) === "?" || s.charAt(lt + 1) === "!") { var e3 = s.indexOf(">", lt); i = e3 < 0 ? n : e3 + 1; continue; }
        if (s.charAt(lt + 1) === "/") { var e4 = s.indexOf(">", lt); if (stack.length > 1) stack.pop(); i = e4 < 0 ? n : e4 + 1; continue; }
        var j = lt + 1, name = "";
        while (j < n && !ovIsWS(s.charAt(j)) && s.charAt(j) !== ">" && s.charAt(j) !== "/") { name += s.charAt(j); j++; }
        var node = {tag: name.toLowerCase(), attrs: {}, children: [], text: ""};
        var selfClose = false;
        while (j < n) {
            while (j < n && ovIsWS(s.charAt(j))) j++;
            var ch = s.charAt(j);
            if (ch === ">") { j++; break; }
            if (ch === "/") { selfClose = true; j++; continue; }
            var an = "";
            while (j < n && !ovIsWS(s.charAt(j)) && s.charAt(j) !== "=" && s.charAt(j) !== ">" && s.charAt(j) !== "/") { an += s.charAt(j); j++; }
            while (j < n && ovIsWS(s.charAt(j))) j++;
            var av = "";
            if (s.charAt(j) === "=") {
                j++; while (j < n && ovIsWS(s.charAt(j))) j++;
                var q = s.charAt(j);
                if (q === "\"" || q === "'") { var e5 = s.indexOf(q, j + 1); av = s.slice(j + 1, e5 < 0 ? n : e5); j = e5 < 0 ? n : e5 + 1; }
                else { while (j < n && !ovIsWS(s.charAt(j)) && s.charAt(j) !== ">") { av += s.charAt(j); j++; } }
            }
            if (an) node.attrs[an.toLowerCase()] = av;
        }
        stack[stack.length - 1].children.push(node);
        if (!selfClose) stack.push(node);
        i = j;
    }
    return root;
}
function ovFind(node, tag) { if (node.tag === tag) return node; for (var i = 0; i < node.children.length; i++) { var r = ovFind(node.children[i], tag); if (r) return r; } return null; }
// ---------- numbers and lists
function ovNums(s) {
    var out = [], i = 0, n = s.length;
    while (i < n) {
        var ch = s.charAt(i);
        if (!ovIsNumStart(ch)) { i++; continue; }
        var j = i, seenDot = false, seenE = false;
        if (s.charAt(j) === "-" || s.charAt(j) === "+") j++;
        while (j < n) {
            var c2 = s.charAt(j);
            if (c2 >= "0" && c2 <= "9") { j++; continue; }
            if (c2 === "." && !seenDot && !seenE) { seenDot = true; j++; continue; }
            if ((c2 === "e" || c2 === "E") && !seenE) { seenE = true; j++; if (s.charAt(j) === "-" || s.charAt(j) === "+") j++; continue; }
            break;
        }
        var v = parseFloat(s.slice(i, j));
        if (isFinite(v)) out.push(v);
        i = j > i ? j : i + 1;
    }
    return out;
}
// ---------- colours
var OV_NAMED = {black: "#000000", white: "#ffffff", red: "#ff0000", green: "#008000", lime: "#00ff00", blue: "#0000ff", yellow: "#ffff00",
                cyan: "#00ffff", aqua: "#00ffff", magenta: "#ff00ff", fuchsia: "#ff00ff", gray: "#808080", grey: "#808080", silver: "#c0c0c0",
                orange: "#ffa500", purple: "#800080", navy: "#000080", teal: "#008080", maroon: "#800000", olive: "#808000", pink: "#ffc0cb",
                brown: "#a52a2a", gold: "#ffd700"};
function ovColor(v) {
    if (v === undefined || v === null) return undefined;
    v = String(v).trim().toLowerCase();
    if (!v || v === "none" || v === "transparent") return null;
    if (v.indexOf("url(") === 0) return [0.5, 0.5, 0.5];             // gradients: their first stop is not followed; grey stands in
    if (OV_NAMED[v]) v = OV_NAMED[v];
    if (v.charAt(0) === "#") {
        var h = v.slice(1);
        if (h.length === 3) h = h.charAt(0) + h.charAt(0) + h.charAt(1) + h.charAt(1) + h.charAt(2) + h.charAt(2);
        if (h.length >= 6) return [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
    }
    if (v.indexOf("rgb") === 0) { var ns = ovNums(v); if (ns.length >= 3) { var pct = v.indexOf("%") >= 0; return [ns[0] / (pct ? 100 : 255), ns[1] / (pct ? 100 : 255), ns[2] / (pct ? 100 : 255)]; } }
    return [0, 0, 0];
}
function ovHex(c) { return "#" + c.slice(0, 3).map(function (x) { var s = Math.round(wfClamp(x, 0, 1) * 255).toString(16); return s.length < 2 ? "0" + s : s; }).join(""); }
// ---------- CSS (Illustrator writes fills as classes in a <style> block)
function ovParseCSS(text) {
    var rules = {}, i = 0;
    while (i < text.length) {
        var ob = text.indexOf("{", i); if (ob < 0) break;
        var cb = text.indexOf("}", ob); if (cb < 0) break;
        var sel = text.slice(i, ob), body = text.slice(ob + 1, cb);
        var decl = ovParseStyle(body);
        sel.split(",").forEach(function (s) { s = s.trim(); if (s.charAt(0) === ".") { var k = s.slice(1); rules[k] = Object.assign(rules[k] || {}, decl); } });
        i = cb + 1;
    }
    return rules;
}
function ovParseStyle(s) {
    var o = {};
    String(s || "").split(";").forEach(function (d) { var k = d.indexOf(":"); if (k > 0) o[d.slice(0, k).trim().toLowerCase()] = d.slice(k + 1).trim(); });
    return o;
}
// ---------- 2D affine matrices [a b c d e f]
function ovMul(m, n) { return [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]]; }
function ovApply(m, p) { return [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]]; }
function ovParseTransform(s) {
    var m = [1, 0, 0, 1, 0, 0];
    if (!s) return m;
    var i = 0;
    while (i < s.length) {
        var op = s.indexOf("(", i); if (op < 0) break;
        var cp = s.indexOf(")", op); if (cp < 0) break;
        var name = s.slice(i, op).trim().toLowerCase();
        var k = name.length - 1; while (k >= 0 && ((name.charAt(k) >= "a" && name.charAt(k) <= "z"))) k--;
        name = name.slice(k + 1);
        var a = ovNums(s.slice(op + 1, cp)), t = null;
        if (name === "matrix" && a.length >= 6) t = a.slice(0, 6);
        else if (name === "translate") t = [1, 0, 0, 1, a[0] || 0, a[1] || 0];
        else if (name === "scale") t = [a[0], 0, 0, a.length > 1 ? a[1] : a[0], 0, 0];
        else if (name === "rotate") {
            var r = (a[0] || 0) * Math.PI / 180, cs = Math.cos(r), sn = Math.sin(r);
            t = [cs, sn, -sn, cs, 0, 0];
            if (a.length >= 3) t = ovMul(ovMul([1, 0, 0, 1, a[1], a[2]], t), [1, 0, 0, 1, -a[1], -a[2]]);
        }
        else if (name === "skewx") t = [1, 0, Math.tan((a[0] || 0) * Math.PI / 180), 1, 0, 0];
        else if (name === "skewy") t = [1, Math.tan((a[0] || 0) * Math.PI / 180), 0, 1, 0, 0];
        if (t) m = ovMul(m, t);
        i = cp + 1;
    }
    return m;
}
// ---------- path data -> subpaths of cubic segments: {pts: [{v, i, o}] (absolute in/out handles), closed}
function ovArcToCubics(x1, y1, rx, ry, phi, fa, fs, x2, y2) {
    var out = [];
    if (rx === 0 || ry === 0) return [[x1, y1, x2, y2, x2, y2]];
    rx = Math.abs(rx); ry = Math.abs(ry);
    var cp = Math.cos(phi), sp = Math.sin(phi);
    var dx = (x1 - x2) / 2, dy = (y1 - y2) / 2;
    var x1p = cp * dx + sp * dy, y1p = -sp * dx + cp * dy;
    var lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry);
    if (lam > 1) { var sl = Math.sqrt(lam); rx *= sl; ry *= sl; }
    var num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p, den = rx * rx * y1p * y1p + ry * ry * x1p * x1p;
    var co = Math.sqrt(Math.max(0, num / Math.max(den, 1e-12))) * (fa === fs ? -1 : 1);
    var cxp = co * rx * y1p / ry, cyp = -co * ry * x1p / rx;
    var cx = cp * cxp - sp * cyp + (x1 + x2) / 2, cy = sp * cxp + cp * cyp + (y1 + y2) / 2;
    var ang = function (ux, uy, vx, vy) { var a = Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy); return a; };
    var t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry);
    var dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry);
    if (!fs && dt > 0) dt -= 2 * Math.PI; else if (fs && dt < 0) dt += 2 * Math.PI;
    var segs = Math.max(1, Math.ceil(Math.abs(dt) / (Math.PI / 2))), d = dt / segs, k = 4 / 3 * Math.tan(d / 4);
    var pt = function (t) { var c = Math.cos(t), s = Math.sin(t); return [cx + rx * c * cp - ry * s * sp, cy + rx * c * sp + ry * s * cp]; };
    var dv = function (t) { var c = Math.cos(t), s = Math.sin(t); return [-rx * s * cp - ry * c * sp, -rx * s * sp + ry * c * cp]; };
    for (var i = 0; i < segs; i++) {
        var a0 = t1 + d * i, a1 = a0 + d, p0 = pt(a0), p1 = pt(a1), d0 = dv(a0), d1 = dv(a1);
        out.push([p0[0] + k * d0[0], p0[1] + k * d0[1], p1[0] - k * d1[0], p1[1] - k * d1[1], p1[0], p1[1]]);
    }
    return out;
}
function ovParsePath(d) {
    var subs = [], cur = null, i = 0, n = d.length, cmd = "", x = 0, y = 0, sx = 0, sy = 0, lc = null, lq = null;
    var toks = [];
    // tokenise: commands and numbers
    while (i < n) {
        var ch = d.charAt(i);
        if ((ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z")) { if (ch !== "e" && ch !== "E") { toks.push(ch); i++; continue; } }
        if (ovIsNumStart(ch)) {
            var j = i, dot = false, ex = false;
            if (d.charAt(j) === "-" || d.charAt(j) === "+") j++;
            while (j < n) { var c2 = d.charAt(j); if (c2 >= "0" && c2 <= "9") { j++; continue; } if (c2 === "." && !dot && !ex) { dot = true; j++; continue; } if ((c2 === "e" || c2 === "E") && !ex) { ex = true; j++; if (d.charAt(j) === "-" || d.charAt(j) === "+") j++; continue; } break; }
            toks.push(parseFloat(d.slice(i, j))); i = j > i ? j : i + 1; continue;
        }
        i++;
    }
    var k = 0;
    var num = function () { var v = toks[k]; if (typeof v !== "number") return NaN; k++; return v; };
    var start = function (px, py) { cur = {pts: [{v: [px, py], i: [px, py], o: [px, py]}], closed: false}; subs.push(cur); };
    var cubic = function (c1x, c1y, c2x, c2y, ex2, ey2) {
        if (!cur) start(x, y);
        var last = cur.pts[cur.pts.length - 1]; last.o = [c1x, c1y];
        cur.pts.push({v: [ex2, ey2], i: [c2x, c2y], o: [ex2, ey2]});
        x = ex2; y = ey2;
    };
    var line = function (ex2, ey2) { cubic(x, y, ex2, ey2, ex2, ey2); };
    while (k < toks.length) {
        if (typeof toks[k] === "string") { cmd = toks[k]; k++; }
        else if (!cmd) { k++; continue; }
        var rel = cmd === cmd.toLowerCase(), C = cmd.toUpperCase();
        if (C === "Z") {
            if (cur) {
                cur.closed = true;
                var f = cur.pts[0], l = cur.pts[cur.pts.length - 1];
                if (cur.pts.length > 1 && Math.abs(l.v[0] - f.v[0]) < 1e-6 && Math.abs(l.v[1] - f.v[1]) < 1e-6) { f.i = l.i; cur.pts.pop(); }
            }
            x = sx; y = sy; cur = null; lc = null; lq = null;
            if (typeof toks[k] !== "string") cmd = "";
            continue;
        }
        var a = num(); if (isNaN(a)) { k++; continue; }
        if (C === "M") {
            var b = num(); var mx = rel ? x + a : a, my = rel ? y + b : b;
            start(mx, my); x = sx = mx; y = sy = my; cmd = rel ? "l" : "L"; lc = lq = null;
        } else if (C === "L") { var b2 = num(); line(rel ? x + a : a, rel ? y + b2 : b2); lc = lq = null; }
        else if (C === "H") { line(rel ? x + a : a, y); lc = lq = null; }
        else if (C === "V") { line(x, rel ? y + a : a); lc = lq = null; }
        else if (C === "C") {
            var v = [a, num(), num(), num(), num(), num()];
            if (rel) { v[0] += x; v[1] += y; v[2] += x; v[3] += y; v[4] += x; v[5] += y; }
            cubic(v[0], v[1], v[2], v[3], v[4], v[5]); lc = [v[2], v[3]]; lq = null;
        } else if (C === "S") {
            var w = [a, num(), num(), num()];
            if (rel) { w[0] += x; w[1] += y; w[2] += x; w[3] += y; }
            var r1 = lc ? [2 * x - lc[0], 2 * y - lc[1]] : [x, y];
            cubic(r1[0], r1[1], w[0], w[1], w[2], w[3]); lc = [w[0], w[1]]; lq = null;
        } else if (C === "Q") {
            var q = [a, num(), num(), num()];
            if (rel) { q[0] += x; q[1] += y; q[2] += x; q[3] += y; }
            cubic(x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y), q[2] + 2 / 3 * (q[0] - q[2]), q[3] + 2 / 3 * (q[1] - q[3]), q[2], q[3]);
            lq = [q[0], q[1]]; lc = null;
        } else if (C === "T") {
            var tq = [a, num()]; if (rel) { tq[0] += x; tq[1] += y; }
            var c0 = lq ? [2 * x - lq[0], 2 * y - lq[1]] : [x, y];
            cubic(x + 2 / 3 * (c0[0] - x), y + 2 / 3 * (c0[1] - y), tq[0] + 2 / 3 * (c0[0] - tq[0]), tq[1] + 2 / 3 * (c0[1] - tq[1]), tq[0], tq[1]);
            lq = c0; lc = null;
        } else if (C === "A") {
            var ar = [a, num(), num(), num(), num(), num(), num()];
            var ex3 = rel ? x + ar[5] : ar[5], ey3 = rel ? y + ar[6] : ar[6];
            ovArcToCubics(x, y, ar[0], ar[1], ar[2] * Math.PI / 180, ar[3] ? 1 : 0, ar[4] ? 1 : 0, ex3, ey3).forEach(function (s) { cubic(s[0], s[1], s[2], s[3], s[4], s[5]); });
            lc = lq = null;
        } else k++;
    }
    return subs.filter(function (s) { return s.pts.length >= 2 || (s.pts.length === 1 && s.closed); });
}
var OV_K = 0.5522847498;
function ovEllipse(cx, cy, rx, ry) {
    var k = OV_K;
    return [{pts: [{v: [cx, cy - ry], i: [cx - rx * k, cy - ry], o: [cx + rx * k, cy - ry]},
                   {v: [cx + rx, cy], i: [cx + rx, cy - ry * k], o: [cx + rx, cy + ry * k]},
                   {v: [cx, cy + ry], i: [cx + rx * k, cy + ry], o: [cx - rx * k, cy + ry]},
                   {v: [cx - rx, cy], i: [cx - rx, cy + ry * k], o: [cx - rx, cy - ry * k]}], closed: true}];
}
function ovRect(x, y, w, h, rx, ry) {
    if (!(rx > 0) && !(ry > 0)) {
        var P = function (px, py) { return {v: [px, py], i: [px, py], o: [px, py]}; };
        return [{pts: [P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h)], closed: true}];
    }
    rx = Math.min(rx > 0 ? rx : ry, w / 2); ry = Math.min(ry > 0 ? ry : rx, h / 2);
    var k = OV_K;
    var pts = [
        {v: [x + rx, y], i: [x + rx - rx * k, y], o: [x + rx, y]}, {v: [x + w - rx, y], i: [x + w - rx, y], o: [x + w - rx + rx * k, y]},
        {v: [x + w, y + ry], i: [x + w, y + ry - ry * k], o: [x + w, y + ry]}, {v: [x + w, y + h - ry], i: [x + w, y + h - ry], o: [x + w, y + h - ry + ry * k]},
        {v: [x + w - rx, y + h], i: [x + w - rx + rx * k, y + h], o: [x + w - rx, y + h]}, {v: [x + rx, y + h], i: [x + rx, y + h], o: [x + rx - rx * k, y + h]},
        {v: [x, y + h - ry], i: [x, y + h - ry + ry * k], o: [x, y + h - ry]}, {v: [x, y + ry], i: [x, y + ry], o: [x, y + ry - ry * k]}];
    return [{pts: pts, closed: true}];
}
function ovPoly(a, closed) {
    var ns = ovNums(a || ""), pts = [];
    for (var i = 0; i + 1 < ns.length; i += 2) pts.push({v: [ns[i], ns[i + 1]], i: [ns[i], ns[i + 1]], o: [ns[i], ns[i + 1]]});
    return pts.length >= 2 ? [{pts: pts, closed: closed}] : [];
}
// ---------- walk the SVG tree into flat shapes {name, color, opacity, rule, subs, group}
function ovStyleOf(node, css, inh) {
    // own declarations: classes, then presentation attributes, then the style attribute (CSS precedence)
    var own = {};
    var cls = String(node.attrs["class"] || "").split(" ");
    cls.forEach(function (c) { if (c && css[c]) Object.assign(own, css[c]); });
    ["fill", "opacity", "fill-opacity", "fill-rule", "display", "visibility", "stroke", "stroke-width"].forEach(function (k) { if (node.attrs[k] !== undefined) own[k] = node.attrs[k]; });
    Object.assign(own, ovParseStyle(node.attrs.style));
    var st = Object.assign({}, inh, own);
    // opacity is not inherited as a value: it multiplies down the tree
    var o = own.opacity !== undefined ? Number(own.opacity) : 1;
    st.__op = (inh.__op === undefined ? 1 : inh.__op) * (isFinite(o) ? o : 1);
    delete st.opacity;
    return st;
}
function ovWalk(node, m, css, inh, out, groupPath, counters) {
    var skip = {defs: 1, clippath: 1, mask: 1, style: 1, title: 1, desc: 1, metadata: 1, symbol: 1, lineargradient: 1, radialgradient: 1, pattern: 1, filter: 1, marker: 1, text: 1};
    for (var i = 0; i < node.children.length; i++) {
        var ch = node.children[i];
        if (skip[ch.tag]) { if (ch.tag === "text") counters.text++; continue; }
        var st = ovStyleOf(ch, css, inh);
        if (st.display === "none" || st.visibility === "hidden") continue;
        var mm = ovMul(m, ovParseTransform(ch.attrs.transform));
        if (ch.tag === "g" || ch.tag === "a" || ch.tag === "svg") {
            var gname = ch.attrs.id || ch.attrs["data-name"] || ("Group " + (++counters.group));
            ovWalk(ch, ch.tag === "svg" ? mm : mm, css, st, out, groupPath.concat([gname]), counters);
            continue;
        }
        var subs = null, A = ch.attrs, num = function (k, d) { var v = parseFloat(A[k]); return isFinite(v) ? v : (d || 0); };
        if (ch.tag === "path") subs = ovParsePath(String(A.d || ""));
        else if (ch.tag === "rect") subs = ovRect(num("x"), num("y"), num("width"), num("height"), num("rx", NaN), num("ry", NaN));
        else if (ch.tag === "circle") subs = ovEllipse(num("cx"), num("cy"), num("r"), num("r"));
        else if (ch.tag === "ellipse") subs = ovEllipse(num("cx"), num("cy"), num("rx"), num("ry"));
        else if (ch.tag === "polygon") subs = ovPoly(A.points, true);
        else if (ch.tag === "polyline") subs = ovPoly(A.points, true);
        else if (ch.tag === "line") { counters.stroke++; continue; }
        else continue;
        var fill = st.fill === undefined ? [0, 0, 0] : ovColor(st.fill);
        if (fill === null) { counters.stroke++; continue; }                 // stroke-only artwork has no fill to make
        if (String(st.fill || "").indexOf("url(") === 0) counters.gradient++;
        var fo = st["fill-opacity"] !== undefined ? Number(st["fill-opacity"]) : 1;
        // transform every point and handle
        subs.forEach(function (s) { s.pts.forEach(function (p) { p.v = ovApply(mm, p.v); p.i = ovApply(mm, p.i); p.o = ovApply(mm, p.o); }); });
        var name = A.id || A["data-name"] || (ch.tag.charAt(0).toUpperCase() + ch.tag.slice(1) + " " + (++counters.shape));
        out.push({name: name, color: fill, opacity: wfClamp(st.__op * fo, 0, 1), rule: String(st["fill-rule"] || "nonzero"), subs: subs, group: groupPath});
    }
}
function ovParseSVG(text) {
    var root = ovParseXML(String(text || ""));
    var svg = ovFind(root, "svg");
    if (!svg) throw new Error("No <svg> found. In Illustrator, select the artwork and copy it (Illustrator puts SVG code on the clipboard), or pick an .svg file.");
    var css = {};
    var collectCSS = function (n) { if (n.tag === "style") Object.assign(css, ovParseCSS(n.text)); n.children.forEach(collectCSS); };
    collectCSS(svg);
    var m = [1, 0, 0, 1, 0, 0];
    var vb = ovNums(svg.attrs.viewbox || "");
    var out = [], counters = {group: 0, shape: 0, stroke: 0, gradient: 0, text: 0};
    ovWalk(svg, m, css, {}, out, [], counters);
    return {shapes: out, viewBox: vb.length === 4 ? vb : null, counters: counters};
}
function ovSignedArea(pts) { var a = 0; for (var i = 0; i < pts.length; i++) { var p = pts[i].v, q = pts[(i + 1) % pts.length].v; a += p[0] * q[1] - q[0] * p[1]; } return a / 2; }
function ovBounds(shapes) {
    var b = {x0: 1e18, y0: 1e18, x1: -1e18, y1: -1e18};
    shapes.forEach(function (s) { s.subs.forEach(function (u) { u.pts.forEach(function (p) { [p.v, p.i, p.o].forEach(function (q) { b.x0 = Math.min(b.x0, q[0]); b.y0 = Math.min(b.y0, q[1]); b.x1 = Math.max(b.x1, q[0]); b.y1 = Math.max(b.y1, q[1]); }); }); }); });
    return b;
}
function ovMaskOf(sub, f) {
    return {vertices: sub.pts.map(function (p) { return f(p.v); }),
            inTangents: sub.pts.map(function (p) { var a = f(p.i), v = f(p.v); return [a[0] - v[0], a[1] - v[1]]; }),
            outTangents: sub.pts.map(function (p) { var a = f(p.o), v = f(p.v); return [a[0] - v[0], a[1] - v[1]]; }),
            closed: true};
}
function ovBuild(parsed) {
    var c = wfComp(), shapes = parsed.shapes;
    if (!shapes.length) throw new Error("The SVG has no filled shapes.");
    var b = parsed.viewBox && Number(ui.get("ovPlace")) === 2 ? {x0: parsed.viewBox[0], y0: parsed.viewBox[1], x1: parsed.viewBox[0] + parsed.viewBox[2], y1: parsed.viewBox[1] + parsed.viewBox[3]} : ovBounds(shapes);
    var bw = Math.max(b.x1 - b.x0, 1e-6), bh = Math.max(b.y1 - b.y0, 1e-6);
    var place = Number(ui.get("ovPlace")), k = 1;
    if (place === 0) k = Math.min(c.width * Number(ui.get("ovFit")) / 100 / bw, c.height * Number(ui.get("ovFit")) / 100 / bh);
    else k = Number(ui.get("ovScale")) / 100;
    var ox = c.width / 2 - (b.x0 + bw / 2) * k, oy = c.height / 2 - (b.y0 + bh / 2) * k;
    var f = function (p) { return [p[0] * k + ox, p[1] * k + oy]; };
    var mode = Number(ui.get("ovMode")), made = [], groups = {};
    var mkLayer = function (name, color) { var l = c.layers.addSolid(color, name, c.width, c.height); return l; };
    var addMasks = function (l, s) {
        var first = null;
        s.subs.forEach(function (u, i) {
            var mk = l.addMask(ovMaskOf(u, f));
            var ar = ovSignedArea(u.pts);
            if (i === 0) first = ar;
            else if (s.rule === "evenodd") mk.mode = "difference";
            else if (first !== null && (ar > 0) !== (first > 0)) mk.mode = "subtract";
        });
    };
    if (mode === 2) {
        // everything in one layer: one colour (the most used), every subpath a mask
        var l1 = mkLayer(String(ui.get("ovName") || "") || "Vector Art", shapes[0].color);
        shapes.forEach(function (s) { addMasks(l1, s); });
        made.push(l1);
    } else {
        shapes.forEach(function (s) {
            var key = mode === 1 ? (s.group.join("/") || "Layer") + "|" + ovHex(s.color) : null;
            var l = key && groups[key] ? groups[key] : null;
            if (!l) {
                l = mkLayer(mode === 1 ? (s.group.length ? s.group[s.group.length - 1] : s.name) : s.name, s.color);
                if (s.opacity < 0.999) l.opacity.setValue(s.opacity * 100);
                l._ovGroup = s.group;
                made.push(l);
                if (key) groups[key] = l;
            }
            addMasks(l, s);
        });
    }
    // group hierarchy as null parents
    if (ui.get("ovNulls") && mode !== 2) {
        var nulls = {}, t = c.time;
        made.forEach(function (l) {
            var g = l._ovGroup || [];
            if (!g.length) return;
            var path = "";
            var parent = null;
            for (var gi = 0; gi < g.length; gi++) {
                path += "/" + g[gi];
                if (!nulls[path]) {
                    var nl = c.layers.addNull(false); nl.name = g[gi];
                    wfSet(nl.position, [c.width / 2, c.height / 2]);
                    if (parent) { var keepN = wfAnchorComp(nl, t); nl.parent = parent; var npn = wfCompToParent(nl, keepN, t), cpn = wfGet(nl.position); wfOffsetProp(nl.position, [npn[0] - Number(cpn[0]), npn[1] - Number(cpn[1])]); }
                    nulls[path] = nl;
                }
                parent = nulls[path];
            }
            var keep = wfAnchorComp(l, t); l.parent = parent;
            var np = wfCompToParent(l, keep, t), cp = wfGet(l.position);
            wfOffsetProp(l.position, [np[0] - Number(cp[0]), np[1] - Number(cp[1])]);
        });
    }
    // remember the fill of each layer for the way back
    var col = storage.get("ov.colors", {});
    made.forEach(function (l) { col[String(l.id)] = ovHex(l === made[0] && mode === 2 ? shapes[0].color : (shapes.filter(function (s) { return s.name === l.name; })[0] || shapes[0]).color); });
    storage.set("ov.colors", col);
    var C = parsed.counters, notes = [];
    if (C.stroke) notes.push(C.stroke + " stroke-only element(s) skipped (expand strokes in Illustrator first)");
    if (C.gradient) notes.push(C.gradient + " gradient fill(s) made grey");
    if (C.text) notes.push(C.text + " text element(s) skipped (outline text first)");
    wfMsg("Made " + made.length + " layer(s) from " + shapes.length + " shape(s)" + (notes.length ? ". " + notes.join(", ") : ""));
    return made;
}
function ovPaste() { var s = ""; try { s = String(clipboard.readText() || ""); } catch (err) { throw new Error("Clipboard access is off for this plugin."); } ovBuild(ovParseSVG(s)); }
function ovPick() {
    var f = null;
    try { f = files.pick({types: ["svg", "txt", "xml"]}); } catch (err) { f = files.pick({}); }
    if (!f) return;
    ovBuild(ovParseSVG(f.text()));
}
function ovPreview() {
    var s = ""; try { s = String(clipboard.readText() || ""); } catch (err) { s = ""; }
    try {
        var p = ovParseSVG(s), b = ovBounds(p.shapes), n = 0;
        p.shapes.forEach(function (x) { n += x.subs.length; });
        ui.setText("ovInfo", p.shapes.length + " shapes, " + n + " paths, " + (b.x1 - b.x0).toFixed(0) + " x " + (b.y1 - b.y0).toFixed(0) + " units" + (p.counters.stroke ? ", " + p.counters.stroke + " strokes" : ""));
    } catch (err) { ui.setText("ovInfo", (err && err.message) || String(err)); }
}
// ---------- the way back: masks of the selected layers as SVG on the clipboard
function ovFmt(v) { var s = (Math.round(v * 100) / 100).toString(); return s; }
function ovExport() {
    var c = wfComp(), t = c.time, ls = wfSortByIndex(wfSel(1)).reverse(), col = storage.get("ov.colors", {}), body = [], n = 0;
    ls.forEach(function (l) {
        var ms = bxMasks(l); if (!ms.length) return;
        var d = "";
        ms.forEach(function (m) {
            var p = null; try { p = m.path; } catch (err) { p = null; }
            if (!p || !p.vertices || !p.vertices.length) return;
            var V = p.vertices, I = p.inTangents || [], O = p.outTangents || [];
            var C = function (q) { return wfToComp(l, q, t); };
            var v0 = C(V[0]);
            d += "M" + ovFmt(v0[0]) + " " + ovFmt(v0[1]);
            var cnt = V.length, segs = p.closed === false ? cnt - 1 : cnt;
            for (var i = 0; i < segs; i++) {
                var a = V[i], b2 = V[(i + 1) % cnt], oa = O[i] || [0, 0], ib = I[(i + 1) % cnt] || [0, 0];
                var c1 = C([a[0] + oa[0], a[1] + oa[1]]), c2 = C([b2[0] + ib[0], b2[1] + ib[1]]), e = C(b2);
                d += "C" + ovFmt(c1[0]) + " " + ovFmt(c1[1]) + " " + ovFmt(c2[0]) + " " + ovFmt(c2[1]) + " " + ovFmt(e[0]) + " " + ovFmt(e[1]);
            }
            if (p.closed !== false) d += "Z";
            n++;
        });
        if (!d) return;
        var fill = col[String(l.id)] || (l.fillColor ? ovHex(l.fillColor) : "#808080");
        var op = Number(wfGet(l.opacity)) / 100;
        body.push("  <path id=\"" + String(l.name).split("\"").join("'") + "\" fill=\"" + fill + "\"" + (op < 0.999 ? " fill-opacity=\"" + op.toFixed(3) + "\"" : "") + " fill-rule=\"evenodd\" d=\"" + d + "\"/>");
    });
    if (!n) throw new Error("The selected layers have no masks to send.");
    var svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 " + c.width + " " + c.height + "\" width=\"" + c.width + "\" height=\"" + c.height + "\">\n" + body.join("\n") + "\n</svg>";
    clipboard.writeText(svg);
    wfMsg("Copied " + n + " path(s) as SVG: paste into Illustrator");
}
"""


def overlord():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, SL, T = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "SL", "T"))
    imp = SEC("ovTabIn", "Pull (into AUREA)",
              LB("ovHelp", "In Illustrator select the artwork and copy it; then press Pull. Or pick an .svg file."),
              CH("ovMode", "Layers", ["Each Shape Its Own Layer", "One Layer Per Group And Colour", "Everything In One Layer"], 0),
              TG("ovNulls", "Rebuild Groups As Parent Nulls", True),
              CH("ovPlace", "Placement", ["Fit Into The Comp", "Exact Size, Centred", "Artboard (viewBox) Centred"], 0),
              ROW("ovR1", SL("ovFit", "Fit (%)", 5, 100, 80, 0), SL("ovScale", "Scale (%)", 1, 1000, 100, 0)),
              T("ovName", "Single Layer Name", "", "Vector Art"),
              ROW("ovR2", BT("ovPasteB", "Pull From Clipboard", "ovPaste", "primary"), BT("ovPickB", "Pick SVG File", "ovPick")),
              BT("ovPrevB", "Check Clipboard", "ovPreview"), LB("ovInfo", ""))
    exp = SEC("ovTabOut", "Push (to Illustrator)",
              LB("ovExHelp", "Sends the masks of the selected layers as SVG paths in comp coordinates, with their fill colours."),
              BT("ovExB", "Push To Clipboard", "ovExport", "primary"))
    panels = [{"id": "ovMain", "title": "Overlord", "icon": "link", "placement": ["editor.panel"],
               "controls": [c["TABS"]("ovTabs", imp, exp)]}]
    return panel_fx("overlord", "Overlord", "Overlord",
                    "Vector artwork between Illustrator and AUREA: pull SVG from the clipboard or a file into masked"
                    " solid layers (paths with curves and arcs, rectangles with rounded corners, circles, ellipses,"
                    " polygons; transforms, CSS classes, fill colours and opacity, compound paths with holes; one"
                    " layer per shape, per group and colour, or all in one; groups rebuilt as parent nulls; fit or exact"
                    " size), and push masks back as SVG paths.",
                    WF_JS + MD_JS + OV_JS, panels, std_actions("ov", "Overlord", "ovMain", "link"), {"clipboard": True, "files": True})


EFFECTS.append(overlord())


# ================================================================================================= Cyclops
CY_JS = r"""
// ---- Cyclops: behind-the-scenes overlays ----
var CY_TAG = "Cyclops: ";
var CY_COLORS = {text: "#33D6FF", shape: "#FF9A2E", "null": "#FF4D5E", video: "#5CFF7A", image: "#5CFF7A", other: "#FFE14D"};
function cyIsOverlay(l) { return String(l.name).indexOf(CY_TAG) === 0; }
function cyColor(l) {
    if (Number(ui.get("cyColorMode")) === 1) return wfHexToRgb(ui.get("cyColor"));
    return wfHexToRgb(CY_COLORS[l.type] || CY_COLORS.other);
}
function cyTargets() {
    var ls = Number(ui.get("cyScope")) === 1 ? wfLayers() : wfSel(1);
    return ls.filter(function (l) { return !cyIsOverlay(l) && l.type !== "camera" && l.type !== "light" && l.type !== "audio"; });
}
function cyRectPath(x0, y0, x1, y1) { return {vertices: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], inTangents: [[0, 0], [0, 0], [0, 0], [0, 0]], outTangents: [[0, 0], [0, 0], [0, 0], [0, 0]], closed: true}; }
function cyCircle(cx, cy, r) {
    var k = 0.5522847498 * r;
    return {vertices: [[cx, cy - r], [cx + r, cy], [cx, cy + r], [cx - r, cy]], inTangents: [[-k, 0], [0, -k], [k, 0], [0, k]], outTangents: [[k, 0], [0, k], [-k, 0], [0, -k]], closed: true};
}
// overlay solid that lives in the target's own layer space: parented, anchor shifted so mask coordinates are target px
function cyOverlayFor(target, name, box, margin) {
    var c = wfComp();
    var w = Math.max(4, Math.ceil(box.x1 - box.x0 + 2 * margin)), h = Math.max(4, Math.ceil(box.y1 - box.y0 + 2 * margin));
    var o = c.layers.addSolid(cyColor(target), CY_TAG + target.name + " " + name, w, h);
    o.parent = target;
    o.anchorPoint.setValue([margin - box.x0, margin - box.y0]);
    var pv = o.position.value; o.position.setValue(Array.isArray(pv) && pv.length === 3 ? [0, 0, 0] : [0, 0]);
    o.scale.setValue(o.scale.value.map(function () { return 100; }));
    o.rotation.setValue(0);
    o.inPoint = target.inPoint; o.outPoint = target.outPoint;
    o.moveTo(target.index);   // just above its target
    return o;
}
function cyLocal(v, margin, box) { return [v[0] - box.x0 + margin, v[1] - box.y0 + margin]; }
function cyBoxOverlay(l, th) {
    var c = wfComp(), t = c.time, mode = Number(ui.get("cyMeasure"));
    var box = null;
    if (l.type === "null") { var a0 = wfGet(l.anchorPoint); box = {x0: Number(a0[0]) - 50, y0: Number(a0[1]) - 50, x1: Number(a0[0]) + 50, y1: Number(a0[1]) + 50}; }
    else box = wfLocalBounds(l, mode);
    var s = wfGet(l.scale), sk = Math.max(0.05, (Math.abs(Number(s[0])) + Math.abs(Number(s[1]))) / 200);
    var w = th / sk, m = w * 2 + 30 / sk;
    var o = cyOverlayFor(l, "Box", box, m);
    var P = function (x, y) { return cyLocal([x, y], m, box); };
    var a = P(box.x0 - w / 2, box.y0 - w / 2), b = P(box.x1 + w / 2, box.y1 + w / 2), ai = P(box.x0 + w / 2, box.y0 + w / 2), bi = P(box.x1 - w / 2, box.y1 - w / 2);
    o.addMask(cyRectPath(a[0], a[1], b[0], b[1]));
    var inner = o.addMask(cyRectPath(ai[0], ai[1], bi[0], bi[1])); inner.mode = "subtract";
    if (ui.get("cyCorners")) {
        // handles at the corners and edge midpoints, like the selection box in the editor
        var hs = w * 2.2;
        [[box.x0, box.y0], [box.x1, box.y0], [box.x1, box.y1], [box.x0, box.y1], [(box.x0 + box.x1) / 2, box.y0], [box.x1, (box.y0 + box.y1) / 2], [(box.x0 + box.x1) / 2, box.y1], [box.x0, (box.y0 + box.y1) / 2]].forEach(function (q) {
            var p = P(q[0], q[1]); o.addMask(cyRectPath(p[0] - hs, p[1] - hs, p[0] + hs, p[1] + hs));
        });
    }
    if (ui.get("cyAnchor")) {
        var an = wfGet(l.anchorPoint), ap = P(Number(an[0]), Number(an[1])), r = 9 / sk, lw = w * 0.6;
        o.addMask(cyCircle(ap[0], ap[1], r));
        var hole = o.addMask(cyCircle(ap[0], ap[1], r - lw)); hole.mode = "subtract";
        o.addMask(cyRectPath(ap[0] - r * 1.8, ap[1] - lw / 2, ap[0] + r * 1.8, ap[1] + lw / 2));
        o.addMask(cyRectPath(ap[0] - lw / 2, ap[1] - r * 1.8, ap[0] + lw / 2, ap[1] + r * 1.8));
    }
    return o;
}
// ribbon polygon around a polyline: a filled mask that draws a stroke
function cyRibbon(pts, w) {
    if (pts.length < 2) return null;
    var L = [], R = [];
    for (var i = 0; i < pts.length; i++) {
        var p = pts[i], a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
        var dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
        var nx = -dy / len * w / 2, ny = dx / len * w / 2;
        L.push([p[0] + nx, p[1] + ny]); R.push([p[0] - nx, p[1] - ny]);
    }
    var v = L.concat(R.reverse());
    return {vertices: v, inTangents: v.map(function () { return [0, 0]; }), outTangents: v.map(function () { return [0, 0]; }), closed: true};
}
function cyPathOverlay(l, th) {
    var c = wfComp(), f = wfFrame();
    var t0 = Math.max(0, l.inPoint), t1 = Math.min(c.duration, l.outPoint);
    var steps = Math.min(400, Math.max(2, Math.round((t1 - t0) / f)));
    var pts = [], moved = 0;
    for (var i = 0; i <= steps; i++) {
        var t = t0 + (t1 - t0) * i / steps, p = wfAnchorComp(l, t);
        if (pts.length) moved += Math.hypot(p[0] - pts[pts.length - 1][0], p[1] - pts[pts.length - 1][1]);
        // skip points closer than a pixel to keep the mask light
        if (!pts.length || Math.hypot(p[0] - pts[pts.length - 1][0], p[1] - pts[pts.length - 1][1]) > 1.5 || i === steps) pts.push(p);
    }
    if (moved < 2) return null;
    var o = c.layers.addSolid(cyColor(l), CY_TAG + l.name + " Path", c.width, c.height);
    o.inPoint = l.inPoint; o.outPoint = l.outPoint;
    o.opacity.setValue(Number(ui.get("cyPathOpacity")));
    var rib = cyRibbon(pts, th * 0.75);
    if (rib) o.addMask(rib);
    // keyframe dots
    var pos = l.position, nk = wfKeys(pos);
    for (var k = 1; k <= nk; k++) { var kt = pos.keyTime(k); if (kt < t0 - WF_EPS || kt > t1 + WF_EPS) continue; var q = wfAnchorComp(l, kt); o.addMask(cyCircle(q[0], q[1], th * 2.2)); }
    // frame ticks: small dots every N frames
    var tick = Math.round(Number(ui.get("cyTicks")));
    if (tick > 0) for (var j = 0; j <= steps; j += tick) { var tt = t0 + (t1 - t0) * j / steps, qq = wfAnchorComp(l, tt); o.addMask(cyCircle(qq[0], qq[1], th * 0.9)); }
    o.moveTo(1);
    return o;
}
function cyLabel(l) {
    var c = wfComp(), t = c.time;
    var tx = c.layers.addText(String(l.name) + (ui.get("cyLabelType") ? "  [" + l.type + "]" : ""));
    tx.name = CY_TAG + l.name + " Label";
    try { tx.fontSize = Number(ui.get("cyLabelSize")); } catch (err) { }
    try { tx.fillColor = cyColor(l); } catch (err) { }
    var b = l.type === "null" ? (function () { var a = wfAnchorComp(l, t); return {x0: a[0] - 50, y0: a[1] - 50}; })() : wfBounds(l, Number(ui.get("cyMeasure")));
    wfSet(tx.position, [b.x0, b.y0 - Number(ui.get("cyLabelSize")) * 0.4]);
    tx.inPoint = l.inPoint; tx.outPoint = l.outPoint;
    var keep = wfAnchorComp(tx, t); tx.parent = l;
    var np = wfCompToParent(tx, keep, t), cp = wfGet(tx.position);
    wfOffsetProp(tx.position, [np[0] - Number(cp[0]), np[1] - Number(cp[1])]);
    tx.moveTo(l.index);
    return tx;
}
function cyBuild() {
    var ls = cyTargets(), th = Number(ui.get("cyThickness")), n = 0;
    if (!ls.length) throw new Error("No layers to draw.");
    if (ui.get("cyReplace")) cyRemove(true);
    ls.forEach(function (l) {
        if (ui.get("cyBox")) { cyBoxOverlay(l, th); n++; }
        if (ui.get("cyPath")) { if (cyPathOverlay(l, th)) n++; }
        if (ui.get("cyLabels")) { cyLabel(l); n++; }
    });
    wfMsg("Cyclops: " + n + " overlay layer(s) for " + ls.length + " layer(s)");
}
function cyOverlays() { return wfLayers().filter(cyIsOverlay); }
function cyRemove(quiet) { var os = cyOverlays(); os.forEach(function (o) { o.remove(); }); if (quiet !== true) wfMsg("Removed " + os.length + " overlay layer(s)"); }
function cyToggle() { var os = cyOverlays(); if (!os.length) throw new Error("No overlays yet."); var on = !os[0].enabled; os.forEach(function (o) { o.enabled = on; }); wfMsg(on ? "Overlays shown" : "Overlays hidden"); }
// wireframe: hide or dim the artwork so only the overlays remain, and restore it later
function cyWire() {
    var st = storage.get("cy.wire", null);
    if (st) throw new Error("Wireframe is already on; press Restore Artwork first.");
    var dim = Number(ui.get("cyDim")), saved = {};
    wfLayers().forEach(function (l) {
        if (cyIsOverlay(l) || l.type === "camera" || l.type === "light" || l.type === "null" || l.type === "audio") return;
        var op = l.opacity;
        if (wfKeys(op) > 0 || op.expression) { saved[String(l.id)] = {enabled: l.enabled}; if (dim === 0) l.enabled = false; return; }
        saved[String(l.id)] = {enabled: l.enabled, opacity: Number(op.value)};
        if (dim === 0) l.enabled = false; else op.setValue(Number(op.value) * dim / 100);
    });
    storage.set("cy.wire", saved);
    wfMsg(dim === 0 ? "Artwork hidden: only the overlays render" : "Artwork dimmed to " + dim + "%");
}
function cyRestore() {
    var st = storage.get("cy.wire", null);
    if (!st) throw new Error("Nothing to restore.");
    wfLayers().forEach(function (l) {
        var s = st[String(l.id)]; if (!s) return;
        l.enabled = s.enabled;
        if (s.opacity !== undefined && wfKeys(l.opacity) === 0) l.opacity.setValue(s.opacity);
    });
    storage.remove("cy.wire");
    wfMsg("Artwork restored");
}
"""


def cyclops():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, SL, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "SL", "CO"))
    draw = SEC("cyTabDraw", "Overlays",
               CH("cyScope", "Layers", ["Selected Layers", "All Layers"], 0),
               ROW("cyR1", TG("cyBox", "Bounding Boxes", True), TG("cyCorners", "Box Handles", True)),
               ROW("cyR2", TG("cyAnchor", "Anchor Points", True), TG("cyPath", "Motion Paths", True)),
               ROW("cyR3", TG("cyLabels", "Name Labels", False), TG("cyLabelType", "Type In Label", True)),
               SL("cyThickness", "Line Thickness (px)", 0.5, 20, 3, 0),
               SL("cyPathOpacity", "Path Opacity (%)", 5, 100, 80, 0),
               SL("cyTicks", "Frame Ticks Every (frames, 0 = off)", 0, 30, 0, 1),
               SL("cyLabelSize", "Label Size", 8, 120, 28, 0),
               CH("cyColorMode", "Colours", ["By Layer Type", "One Colour"], 0), CO("cyColor", "Colour", "#33D6FF"),
               CH("cyMeasure", "Box From", ["Layer Size, Else Rendered Pixels", "Rendered Pixels", "Layer Size Only"], 0),
               TG("cyReplace", "Replace Existing Overlays", True),
               BT("cyGo", "Draw Overlays", "cyBuild", "primary"))
    view = SEC("cyTabView", "Breakdown",
               LB("cyViewHelp", "For a breakdown render: show or hide overlays, and hide or dim the artwork under them."),
               ROW("cyR4", BT("cyTogB", "Show / Hide Overlays", "cyToggle"), BT("cyDelB", "Delete Overlays", "cyRemove", "danger")),
               SL("cyDim", "Artwork Opacity For Wireframe (%) (0 = hidden)", 0, 100, 0, 0),
               ROW("cyR5", BT("cyWireB", "Wireframe", "cyWire", "primary"), BT("cyRestB", "Restore Artwork", "cyRestore")))
    panels = [{"id": "cyMain", "title": "Cyclops", "icon": "eye", "placement": ["editor.panel"],
               "controls": [c["TABS"]("cyTabs", draw, view)]}]
    return panel_fx("cyclops", "Cyclops", "Cyclops",
                    "Behind-the-scenes renders of an animation: bounding boxes with handles and anchor points that"
                    " ride on each layer (parented, so they follow every move), null layers drawn as boxes, motion"
                    " paths with keyframe dots and frame ticks, name labels, colours by layer type; then hide or dim"
                    " the artwork for a wireframe breakdown and restore it.",
                    WF_JS + MD_JS + CY_JS, panels, std_actions("cy", "Cyclops", "cyMain", "eye"))


EFFECTS.append(cyclops())


# ================================================================================================= Rapid Reel Composer
RR_JS = r"""
// ---- Rapid Reel Composer ----
function rrMarkers(a, b) {
    var c = wfComp(); if (!c.markers) throw new Error("This version does not list comp markers.");
    return c.markers.map(function (m) { return m.time; }).filter(function (t) { return t > a + WF_EPS && t < b - WF_EPS; }).sort(function (x, y) { return x - y; });
}
function rrMarkerList() {
    var c = wfComp(), ms = c.markers ? c.markers.slice().sort(function (a, b) { return a.time - b.time; }) : [];
    ui.setItems("rrMkList", ms.slice(0, 200).map(function (m, i) { return {id: String(m.time), label: (i + 1) + ". " + m.time.toFixed(2) + " s", detail: m.name || (m.beat ? "beat" : "")}; }));
    ui.setText("rrMkInfo", ms.length + " marker(s)");
}
function rrMkPick(id) { var c = wfComp(); c.time = Number(id); }
function rrAddMarker() { var c = wfComp(); c.addMarker(wfRound(c.time), String(ui.get("rrMkName") || ""), "#FFB020"); rrMarkerList(); }
function rrAutoMarkers() {
    var c = wfComp(), ls = (c.selectedLayers || []);
    var a = ls.length ? Math.min.apply(null, ls.map(function (l) { return l.inPoint; })) : 0;
    var b = ls.length ? Math.max.apply(null, ls.map(function (l) { return l.outPoint; })) : c.duration;
    var every = Number(ui.get("rrEvery")) * (Number(ui.get("rrEveryUnit")) === 0 ? wfFrame() : 1);
    if (!(every > 0)) throw new Error("Set a spacing above zero.");
    var n = 0;
    for (var t = a + every; t < b - WF_EPS; t += every) { c.addMarker(wfRound(t), "", "#FFB020"); n++; if (n > 500) break; }
    rrMarkerList(); wfMsg("Added " + n + " markers");
}
function rrClearMarkers() {
    var c = wfComp(), ms = c.markers ? c.markers.slice() : [], ls = c.selectedLayers || [];
    var a = ls.length ? Math.min.apply(null, ls.map(function (l) { return l.inPoint; })) : -1;
    var b = ls.length ? Math.max.apply(null, ls.map(function (l) { return l.outPoint; })) : 1e9;
    var n = 0;
    ms.forEach(function (m) { if (m.time >= a - WF_EPS && m.time <= b + WF_EPS) { c.removeMarker(m.time); n++; } });
    rrMarkerList(); wfMsg("Removed " + n + " markers" + (ls.length ? " inside the selected layers" : ""));
}
// split a layer into pieces [a, b]; returns the pieces in time order (the original keeps the first)
function rrPieces(l, spans) {
    var out = [];
    spans.forEach(function (s, i) {
        var d = i === 0 ? l : l.duplicate();
        d.inPoint = s[0]; d.outPoint = s[1];
        if (i > 0) d.name = l.name + " " + (i + 1);
        out.push(d);
    });
    if (spans.length > 1 && String(l.name).indexOf(" 1") < 0 && ui.get("rrNumber")) l.name = l.name + " 1";
    return out;
}
function rrSplit() {
    var ls = wfSortByIndex(wfSel(1)), method = Number(ui.get("rrMethod")), total = 0, skipped = 0;
    ls.forEach(function (l) {
        var a = l.inPoint, b = l.outPoint, ms = rrMarkers(a, b), spans = [];
        if (method === 0) {
            // In-Out: markers in pairs; each pair is a clip to keep
            var all = ms;
            for (var i = 0; i + 1 < all.length; i += 2) spans.push([all[i], all[i + 1]]);
            if (!spans.length) { skipped++; return; }
        } else {
            var cuts = [a].concat(ms).concat([b]);
            for (var j = 0; j + 1 < cuts.length; j++) if (cuts[j + 1] - cuts[j] > WF_EPS) spans.push([cuts[j], cuts[j + 1]]);
            if (spans.length < 2) { skipped++; return; }
            var keep = Number(ui.get("rrKeep"));
            if (keep === 1) spans = spans.filter(function (s, k) { return k % 2 === 0; });
            else if (keep === 2) spans = spans.filter(function (s, k) { return k % 2 === 1; });
        }
        var ps = rrPieces(l, spans);
        total += ps.length;
        if (ui.get("rrRipple") && l.type !== "video" && l.type !== "audio") rrClose(ps);
    });
    wfMsg("Made " + total + " clip(s)" + (skipped ? ", " + skipped + " layer(s) had too few markers inside" : ""));
}
// close gaps between pieces by moving them (keys move with them); media layers cannot be retimed by scripts
function rrClose(ps) {
    var t = ps[0].inPoint, moved = 0;
    ps.slice().sort(function (x, y) { return x.inPoint - y.inPoint; }).forEach(function (p) {
        if (p.type === "video" || p.type === "audio") return;
        var d = t - p.inPoint; if (Math.abs(d) > WF_EPS) { wfShiftLayer(p, d); moved++; }
        t = p.outPoint;
    });
    return moved;
}
function rrSplitPlayhead() {
    var c = wfComp(), t = wfRound(c.time), ls = wfSel(1), n = 0;
    ls.forEach(function (l) { if (t <= l.inPoint + WF_EPS || t >= l.outPoint - WF_EPS) return; var d = l.duplicate(); d.inPoint = t; l.outPoint = t; d.name = l.name + " (split)"; n++; });
    wfMsg(n ? "Split " + n + " layer(s) at the playhead" : "The playhead is not inside a selected layer.");
}
function rrTrimIn() { var t = wfRound(wfComp().time); wfSel(1).forEach(function (l) { if (t < l.outPoint) l.inPoint = t; }); }
function rrTrimOut() { var t = wfRound(wfComp().time); wfSel(1).forEach(function (l) { if (t > l.inPoint) l.outPoint = t; }); }
function rrTrimToMarkers() {
    var c = wfComp(), t = c.time, ms = rrMarkers(-1, 1e9), a = 0, b = c.duration;
    ms.forEach(function (m) { if (m <= t + WF_EPS) a = m; if (m > t + WF_EPS && b === c.duration) b = m; });
    var lo = -1e9, hi = 1e9;
    ms.forEach(function (m) { if (m <= t + WF_EPS && m > lo) lo = m; if (m > t + WF_EPS && m < hi) hi = m; });
    var n = 0;
    wfSel(1).forEach(function (l) { var x0 = Math.max(l.inPoint, lo > -1e8 ? lo : l.inPoint), x1 = Math.min(l.outPoint, hi < 1e8 ? hi : l.outPoint); if (x1 > x0) { l.inPoint = x0; l.outPoint = x1; n++; } });
    wfMsg("Trimmed " + n + " layer(s) to the markers around the playhead");
}
function rrTrimNext() { var c = wfComp(), ms = rrMarkers(c.time, 1e9); if (!ms.length) throw new Error("No marker after the playhead."); wfSel(1).forEach(function (l) { if (ms[0] > l.inPoint) l.outPoint = ms[0]; }); }
function rrTrimPrev() { var c = wfComp(), ms = rrMarkers(-1, c.time + WF_EPS); if (!ms.length) throw new Error("No marker before the playhead."); var m = ms[ms.length - 1]; wfSel(1).forEach(function (l) { if (m < l.outPoint) l.inPoint = m; }); }
function rrDeleteUnder() {
    var c = wfComp(), t = c.time, ls = wfSel(1).filter(function (l) { return t >= l.inPoint - WF_EPS && t < l.outPoint; });
    if (!ls.length) throw new Error("No selected clip under the playhead.");
    var gap = 0, end = 0;
    ls.forEach(function (l) { gap = Math.max(gap, l.outPoint - l.inPoint); end = Math.max(end, l.outPoint); l.remove(); });
    var moved = 0;
    if (ui.get("rrRipple")) wfLayers().forEach(function (l) { if (l.inPoint >= end - WF_EPS && l.type !== "video" && l.type !== "audio") { wfShiftLayer(l, -gap); moved++; } });
    wfMsg("Deleted " + ls.length + " clip(s)" + (moved ? ", " + moved + " later layer(s) pulled back" : ""));
}
function rrSequence() {
    var ls = wfSortByIndex(wfSel(2, "at least 2 layers"));
    if (Number(ui.get("rrSeqOrder")) === 1) ls.reverse();
    var c = wfComp(), t = Number(ui.get("rrSeqFrom")) === 0 ? c.time : ls.map(function (l) { return l.inPoint; }).reduce(function (a, b) { return Math.min(a, b); }, 1e9);
    var ov = Number(ui.get("rrOverlap")) * wfFrame(), moved = 0, media = 0;
    ls.forEach(function (l) {
        if (l.type === "video" || l.type === "audio") { media++; return; }
        wfShiftLayer(l, t - l.inPoint); moved++;
        t = l.outPoint - ov;
    });
    wfMsg("Sequenced " + moved + " layer(s)" + (media ? "; " + media + " video/audio layer(s) left in place (scripts cannot move media in time)" : ""));
}
function rrFitComp() { wfFitCompToLayers(); wfMsg("Comp length fitted to the layers"); }
"""


def rapid_reel():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, T, RU = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "T", "RU"))
    marks = SEC("rrTabMk", "Markers",
                ROW("rrR1", T("rrMkName", "Name", "", "optional"), BT("rrAddB", "Add At Playhead", "rrAddMarker", "primary")),
                ROW("rrR2", RU("rrEvery", "Every", 2, "", 0, min=0), CH("rrEveryUnit", "Unit", ["Frames", "Seconds"], 1)),
                ROW("rrR3", BT("rrAutoB", "Lazy Markers", "rrAutoMarkers"), BT("rrClrB", "Clear", "rrClearMarkers", "danger")),
                L("rrMkList", "Markers (tap to jump)", "rrMkPick"), LB("rrMkInfo", ""),
                BT("rrRefB", "Refresh", "rrMarkerList"))
    split = SEC("rrTabSplit", "Cut",
                CH("rrMethod", "Method", ["In-Out (marker pairs are the clips to keep)", "Cut At Every Marker"], 1),
                CH("rrKeep", "Keep (cut at every marker)", ["All Pieces", "Odd Pieces (1st, 3rd...)", "Even Pieces"], 0),
                TG("rrNumber", "Number The Pieces", True),
                TG("rrRipple", "Close Gaps (non-media layers)", True),
                BT("rrSplitB", "Cut Selected Layers At Markers", "rrSplit", "primary"),
                BT("rrSplitPB", "Split At Playhead", "rrSplitPlayhead"))
    trim = SEC("rrTabTrim", "Trim",
               ROW("rrR4", BT("rrTiB", "In To Playhead", "rrTrimIn"), BT("rrToB", "Out To Playhead", "rrTrimOut")),
               ROW("rrR5", BT("rrTpB", "In To Previous Marker", "rrTrimPrev"), BT("rrTnB", "Out To Next Marker", "rrTrimNext")),
               BT("rrTmB", "Trim To Markers Around Playhead", "rrTrimToMarkers"),
               BT("rrDelB", "Delete Clip Under Playhead", "rrDeleteUnder", "danger"))
    seq = SEC("rrTabSeq", "Sequence",
              CH("rrSeqOrder", "Order", ["Top To Bottom", "Bottom To Top"], 0),
              CH("rrSeqFrom", "Start", ["At Playhead", "At The Earliest Layer"], 1),
              SL("rrOverlap", "Overlap (frames)", 0, 60, 0, 1),
              BT("rrSeqB", "Sequence Layers", "rrSequence", "primary"),
              BT("rrFitB", "Fit Comp Length To Layers", "rrFitComp"))
    panels = [{"id": "rrMain", "title": "Rapid Reel Composer", "icon": "film", "placement": ["editor.panel"], "onOpen": "rrMarkerList",
               "controls": [c["TABS"]("rrTabs", marks, split, trim, seq)]}]
    return panel_fx("rapid-reel-composer", "Rapid Reel Composer", "Rapid Reel Composer",
                    "Fast cutting for reels and shorts: comp markers by hand or every N frames or seconds, cut layers"
                    " at markers (marker pairs as clips to keep, or a cut at every marker with all, odd or even"
                    " pieces), split at the playhead, trim to the playhead or to neighbouring markers, delete a clip"
                    " with ripple, and sequence layers back to back with overlap.",
                    WF_JS + MD_JS + RR_JS, panels, std_actions("rr", "Rapid Reel Composer", "rrMain", "film"))


EFFECTS.append(rapid_reel())
