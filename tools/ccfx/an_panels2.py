"""Animation panels (part 2): JerryFlow 2 (seamless transitions keyed on its own transform effect with mirror edges,
zoom / spin / directional motion blur, spectral split and flash), React (repeaters and effectors built from real
layers), Vybe (waveform animator), Deekay Tool (limb rigging with baked two-bone IK, secondary motion and a pose
library) and Joysticks 'n Sliders (pose blending driven by a joystick or slider controller).
"""
from lib import F, A, PT, C, B, E
from px_common import fx, G, PX
from ws_common import WF_JS, controls
from an_panels import AN_JS, PROP_OPTS, panel_fx, std_actions

EFFECTS = []

# ================================================================================================= JerryFlow 2 Transform
JF = PX + r"""
mat2 jf_rot(float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return mat2(q_c, q_s, -q_s, q_c); }
vec2 jf_edge(vec2 q_u, int q_m) {
    if (q_m == 0) { vec2 q_f = mod(q_u, 2.0); return mix(q_f, 2.0 - q_f, step(1.0, q_f)); }    // mirror
    if (q_m == 1) return fract(q_u);                                                           // repeat
    if (q_m == 3) return clamp(q_u, 0.0, 1.0);                                                 // edge pixels
    return q_u;
}
vec4 jf_tap(vec2 q_p, float q_z, float q_r, vec2 q_off) {
    vec2 q_L = aurea.layer.xy;
    vec2 q_c = px_pt(center);
    vec2 q_d = q_p - q_c - vec2(offsetX, offsetY) - q_off;
    q_d = jf_rot(-q_r) * q_d;
    q_d /= vec2(q_z * stretchX, q_z * stretchY) * 0.01;
    vec2 q_u = (q_c + q_d) / q_L;
    int q_m = int(edges + 0.5);
    if (q_m == 2 && (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0)) return vec4(0.0);
    q_u = jf_edge(q_u, q_m);
    return texture(aurea_source, px_uv(q_u * q_L));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_z = max(zoom, 0.01) * 0.01;
    int q_n = int(quality + 0.5) == 0 ? 8 : int(quality + 0.5) == 1 ? 16 : 32;
    bool q_blur = abs(blurZoom) + abs(blurSpin) * 100.0 + abs(blurDirX) + abs(blurDirY) > 0.01;
    if (!q_blur) q_n = 1;
    float q_j = q_jit();
    vec4 q_acc = vec4(0.0);
    vec4 q_w = vec4(0.0);
    float q_ch = chroma * 0.01;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_s = q_n > 1 ? (float(q_i) + q_j) / float(q_n) - 0.5 : 0.0;
        float q_zs = q_z * exp(blurZoom * 0.01 * q_s * 0.69);          // 100 % spreads the zoom by a factor of 2
        vec4 q_t = jf_tap(q_p, q_zs, rotation + blurSpin * q_s, vec2(blurDirX, blurDirY) * q_s);
        // spectral weights: red leads, blue trails along the blur, so motion splits colour without extra taps
        vec3 q_cw = mix(vec3(1.0), vec3(1.0 + 2.0 * q_s, 1.0 - abs(q_s), 1.0 - 2.0 * q_s) * 1.0, q_ch);
        q_cw = max(q_cw, 0.0);
        vec4 q_ww = vec4(q_cw, (q_cw.r + q_cw.g + q_cw.b) / 3.0);
        q_acc += q_t * q_ww;
        q_w += q_ww;
    }
    vec4 q_c = q_acc / max(q_w, vec4(1e-4));
    q_c.rgb = min(q_c.rgb, vec3(q_c.a * 64.0));
    float q_f = clamp(flash * 0.01, 0.0, 1.0);
    vec3 q_fc = px_tolin(flashColor.rgb);
    q_c.rgb = mix(q_c.rgb, q_fc * q_c.a, q_f);
    return q_c;
}
"""


def jerryflow_transform():
    g = G()
    g.final(JF, [])
    params = [
        PT("center", "Center"),
        F("zoom", "Zoom (%)", 100, 1, 2000), A("rotation", "Rotation", 0, -3600, 3600),
        F("offsetX", "Offset X (px)", 0, -20000, 20000), F("offsetY", "Offset Y (px)", 0, -20000, 20000),
        F("stretchX", "Stretch X (%)", 100, 1, 1000), F("stretchY", "Stretch Y (%)", 100, 1, 1000),
        E("edges", "Edges", ["Mirror", "Repeat", "Transparent", "Edge Pixels"], 0),
        F("blurZoom", "Zoom Blur (%)", 0, -400, 400), A("blurSpin", "Spin Blur", 0, -720, 720),
        F("blurDirX", "Directional Blur X (px)", 0, -5000, 5000), F("blurDirY", "Directional Blur Y (px)", 0, -5000, 5000),
        E("quality", "Blur Quality", ["Draft (8)", "Normal (16)", "High (32)"], 1),
        F("chroma", "Spectral Split (%)", 0, 0, 100),
        F("flash", "Flash (%)", 0, 0, 100), C("flashColor", "Flash Color", "#FFFFFF"),
    ]
    presets = [
        {"name": "Mirror Zoom Hold", "set": {"zoom": 70}},
        {"name": "Punch Blur", "set": {"zoom": 140, "blurZoom": 80, "quality": 2}},
        {"name": "Whip Right Frame", "set": {"edges": 1, "offsetX": 400, "blurDirX": 900, "chroma": 30}},
        {"name": "Spin Blur Frame", "set": {"rotation": 45, "blurSpin": 60, "zoom": 120}},
        {"name": "White Flash", "set": {"flash": 80}},
    ]
    return fx("jerryflow-2-transform", "JerryFlow 2 Transform", "JerryFlow 2", "Transition",
              "Transform for seamless transitions: zoom, rotation, offset and stretch around a center with mirror,"
              " repeat, edge-pixel or transparent edges (no black borders), zoom / spin / directional motion blur"
              " with spectral colour split, and flash. The JerryFlow 2 panel keys it on both clips.",
              params, g.passes, presets=presets)


EFFECTS.append(jerryflow_transform())

# ================================================================================================= JerryFlow 2 panel
JF_TRANS = [("zoomIn", "Zoom In"), ("zoomOut", "Zoom Out"), ("spinL", "Spin Left"), ("spinR", "Spin Right"),
            ("whipL", "Whip Left"), ("whipR", "Whip Right"), ("whipU", "Whip Up"), ("whipD", "Whip Down"),
            ("rollL", "Roll Left"), ("rollR", "Roll Right"), ("stretchH", "Stretch Horizontal"),
            ("stretchV", "Stretch Vertical"), ("shake", "Shake"), ("flash", "Flash"), ("pop", "Pop"),
            ("glitch", "Glitch Jump"), ("zoomSpin", "Zoom Spin"), ("pushIn", "Push In (no blur)")]

JFP_JS = r"""
// ---- JerryFlow 2 ----
var JF_KEY = "community.anfx.jerryflow-2-transform";
var JF_LIST = __LIST__;
function jfInit() {
    ui.setItems("jfList", JF_LIST.map(function (t, i) { return {id: String(i), label: t[1], detail: jfDetail(t[0])}; }));
    var fav = storage.get("jf.fav", []);
    ui.setItems("jfFavs", fav.length ? fav.map(function (i) { return {id: String(i), label: JF_LIST[i][1], detail: "favorite"}; }) : [{id: "none", label: "No favorites", detail: "Pick a transition and tap Add Favorite"}]);
}
function jfDetail(k) {
    if (k.indexOf("zoom") === 0 || k === "pushIn") return "scale through the cut, mirror edges";
    if (k.indexOf("spin") === 0 || k.indexOf("roll") === 0) return "rotation through the cut";
    if (k.indexOf("whip") === 0) return "fast pan, repeat edges, directional blur";
    if (k.indexOf("stretch") === 0) return "squash and stretch through the cut";
    return "accent";
}
function jfPick(id) {
    if (!id || id === "none") return;
    storage.set("jf.cur", Number(id));
    ui.setText("jfCur", "Transition: " + JF_LIST[Number(id)][1]);
    if (ui.get("jfAuto")) jfApply();
}
function jfAddFav() {
    var cur = storage.get("jf.cur", 0), fav = storage.get("jf.fav", []);
    if (fav.indexOf(cur) < 0) fav.push(cur);
    storage.set("jf.fav", fav); jfInit();
    wfMsg(JF_LIST[cur][1] + " added to favorites");
}
function jfClearFav() { storage.set("jf.fav", []); jfInit(); }
function jfFx(l) {
    var fs = bxEffects(l);
    for (var i = 0; i < fs.length; i++) { var m = ""; try { m = String(fs[i].matchName || ""); } catch (err) { m = ""; } if (m === JF_KEY) return fs[i]; }
    return l.addEffect(JF_KEY);
}
// key one effect parameter: list of [time, value] with eases [outInfluence, inInfluence] per key and speeds
function jfKeys(p, pts) {
    pts.forEach(function (q) { p.setValueAtTime(q.t, q.v); });
    pts.forEach(function (q) {
        var k = p.nearestKeyIndex(q.t);
        try { p.setInterpolationTypeAtKey(k, q.hold ? "hold" : "bezier"); } catch (err) { }
        if (q.hold) return;
        try { p.setTemporalEaseAtKey(k, [new KeyframeEase(q.si || 0, q.ii || 33.33)], [new KeyframeEase(q.so || 0, q.io || 33.33)]); } catch (err) { }
    });
}
// accelerate into the cut (A) then decelerate out of it (B); the speed at the cut is twice the average speed
function jfOut(p, t0, t1, v0, v1, ease) { var sp = 2 * (v1 - v0) / (t1 - t0); jfKeys(p, [{t: t0, v: v0, io: ease}, {t: t1, v: v1, si: sp, ii: 100 - ease < 10 ? 10 : 100 - ease}]); }
function jfIn(p, t0, t1, v0, v1, ease) { var sp = 2 * (v1 - v0) / (t1 - t0); jfKeys(p, [{t: t0, v: v0, so: sp, io: 100 - ease < 10 ? 10 : 100 - ease}, {t: t1, v: v1, ii: ease}]); }
// blur peak at the cut
function jfPeak(p, t0, tc, t1, peak, ease, side) {
    if (side !== 1) jfKeys(p, [{t: t0, v: 0, io: ease}, {t: tc, v: peak, ii: 20}]);
    if (side !== 0) jfKeys(p, [{t: tc, v: peak, io: 20}, {t: t1, v: 0, ii: ease}]);
}
function jfPair() {
    var ls = wfSel(1), side = Number(ui.get("jfSide"));
    if (ls.length === 1) {
        var only = ls[0], t = wfComp().time;
        var s = side === 1 ? 0 : side === 2 ? 1 : (t - only.inPoint < only.outPoint - t ? 1 : 0);
        return {a: s === 0 ? only : null, b: s === 1 ? only : null, tc: s === 0 ? only.outPoint : only.inPoint};
    }
    ls = ls.slice(0, 2).sort(function (x, y) { return x.inPoint - y.inPoint || x.index - y.index; });
    var a = ls[0], b = ls[1], tc;
    if (Number(ui.get("jfCut")) === 1) {
        tc = wfRound(wfComp().time);
        if (tc > a.inPoint && tc < a.outPoint + 1e3) a.outPoint = tc;
        if (tc < b.outPoint) b.inPoint = tc;
    } else tc = b.inPoint;
    if (side === 1) b = null;
    if (side === 2) a = null;
    return {a: a, b: b, tc: tc};
}
function jfP(f, id) { return f.property(id); }
var JF_DEF = {zoom: 100, rotation: 0, offsetX: 0, offsetY: 0, stretchX: 100, stretchY: 100, blurZoom: 0, blurSpin: 0, blurDirX: 0, blurDirY: 0, chroma: 0, flash: 0};
// a re-applied transition replaces the keys near the cut and puts untouched parameters back to rest
function jfReset(f, a, b) {
    Object.keys(JF_DEF).forEach(function (id) {
        var p = jfP(f, id); if (!p) return;
        for (var k = wfKeys(p); k >= 1; k--) { var t = p.keyTime(k); if (t >= a - WF_EPS && t <= b + WF_EPS) p.removeKey(k); }
        if (wfKeys(p) === 0) p.setValue(JF_DEF[id]);
    });
}
function jfApply() {
    var pr = jfPair(), kind = JF_LIST[storage.get("jf.cur", 0)][0];
    var h = Math.max(2, Number(ui.get("jfDur"))) * wfFrame() / 2, S = Number(ui.get("jfInt")) / 100, Bm = Number(ui.get("jfBlur")) / 100;
    var ease = wfClamp(Number(ui.get("jfEase")), 10, 95), tc = pr.tc, t0 = tc - h, t1 = tc + h;
    var fa = pr.a ? jfFx(pr.a) : null, fb = pr.b ? jfFx(pr.b) : null;
    var W = 1920, H = 1080;
    if (pr.a || pr.b) { var lb = wfLocalBounds(pr.a || pr.b, 0); if (lb) { W = lb.x1 - lb.x0; H = lb.y1 - lb.y0; } }
    [fa, fb].forEach(function (f) { if (f) jfReset(f, t0 - wfFrame(), t1 + wfFrame()); });
    [fa, fb].forEach(function (f) { if (!f) return; jfP(f, "quality").setValue(Number(ui.get("jfQuality"))); jfP(f, "chroma").setValue(Number(ui.get("jfChroma"))); });
    var edges = function (m) { [fa, fb].forEach(function (f) { if (f) jfP(f, "edges").setValue(m); }); };
    var k = 1 + 2 * S, kk = 2 - 1 / k;
    var dirOf = {whipL: [-1, 0], whipR: [1, 0], whipU: [0, -1], whipD: [0, 1]};
    if (kind === "zoomIn" || kind === "pushIn" || kind === "zoomSpin") {
        edges(0);
        if (fa) jfOut(jfP(fa, "zoom"), t0, tc, 100, 100 * k, ease);
        if (fb) jfIn(jfP(fb, "zoom"), tc, t1, 100 / kk, 100, ease);
        if (kind !== "pushIn") { if (fa) jfPeak(jfP(fa, "blurZoom"), t0, tc, t1, 120 * Bm, ease, 0); if (fb) jfPeak(jfP(fb, "blurZoom"), t0, tc, t1, 120 * Bm, ease, 1); }
        if (kind === "zoomSpin") {
            if (fa) { jfOut(jfP(fa, "rotation"), t0, tc, 0, 90 * S, ease); jfPeak(jfP(fa, "blurSpin"), t0, tc, t1, 40 * Bm, ease, 0); }
            if (fb) { jfIn(jfP(fb, "rotation"), tc, t1, -90 * S, 0, ease); jfPeak(jfP(fb, "blurSpin"), t0, tc, t1, 40 * Bm, ease, 1); }
        }
    } else if (kind === "zoomOut") {
        edges(0);
        if (fa) { jfOut(jfP(fa, "zoom"), t0, tc, 100, 100 / kk, ease); jfPeak(jfP(fa, "blurZoom"), t0, tc, t1, -120 * Bm, ease, 0); }
        if (fb) { jfIn(jfP(fb, "zoom"), tc, t1, 100 * k, 100, ease); jfPeak(jfP(fb, "blurZoom"), t0, tc, t1, -120 * Bm, ease, 1); }
    } else if (kind === "spinL" || kind === "spinR" || kind === "rollL" || kind === "rollR") {
        edges(0);
        var sg = kind === "spinL" || kind === "rollL" ? -1 : 1, ang = (kind.indexOf("roll") === 0 ? 180 : 90) * S * sg;
        if (fa) { jfOut(jfP(fa, "rotation"), t0, tc, 0, ang, ease); jfPeak(jfP(fa, "blurSpin"), t0, tc, t1, 45 * Bm * sg, ease, 0); jfOut(jfP(fa, "zoom"), t0, tc, 100, kind.indexOf("roll") === 0 ? 80 : 125, ease); }
        if (fb) { jfIn(jfP(fb, "rotation"), tc, t1, -ang, 0, ease); jfPeak(jfP(fb, "blurSpin"), t0, tc, t1, 45 * Bm * sg, ease, 1); jfIn(jfP(fb, "zoom"), tc, t1, kind.indexOf("roll") === 0 ? 80 : 80, 100, ease); }
    } else if (dirOf[kind]) {
        edges(1);
        var d = dirOf[kind], dist = (d[0] ? W : H) * Math.max(S, 0.2);
        if (fa) { jfOut(jfP(fa, "offsetX"), t0, tc, 0, d[0] * dist, ease); jfOut(jfP(fa, "offsetY"), t0, tc, 0, d[1] * dist, ease);
                  jfPeak(jfP(fa, "blurDirX"), t0, tc, t1, d[0] * dist * 0.8 * Bm, ease, 0); jfPeak(jfP(fa, "blurDirY"), t0, tc, t1, d[1] * dist * 0.8 * Bm, ease, 0); }
        if (fb) { jfIn(jfP(fb, "offsetX"), tc, t1, -d[0] * dist, 0, ease); jfIn(jfP(fb, "offsetY"), tc, t1, -d[1] * dist, 0, ease);
                  jfPeak(jfP(fb, "blurDirX"), t0, tc, t1, d[0] * dist * 0.8 * Bm, ease, 1); jfPeak(jfP(fb, "blurDirY"), t0, tc, t1, d[1] * dist * 0.8 * Bm, ease, 1); }
    } else if (kind === "stretchH" || kind === "stretchV") {
        edges(0);
        var id = kind === "stretchH" ? "stretchX" : "stretchY", bid = kind === "stretchH" ? "blurDirX" : "blurDirY";
        if (fa) { jfOut(jfP(fa, id), t0, tc, 100, 100 + 300 * S, ease); jfPeak(jfP(fa, bid), t0, tc, t1, 300 * Bm, ease, 0); }
        if (fb) { jfIn(jfP(fb, id), tc, t1, 100 + 300 * S, 100, ease); jfPeak(jfP(fb, bid), t0, tc, t1, 300 * Bm, ease, 1); }
    } else if (kind === "shake" || kind === "glitch") {
        edges(kind === "glitch" ? 1 : 0);
        var r = wfRand(Number(ui.get("jfSeed"))), fr = wfFrame() * (kind === "glitch" ? 2 : 1), amp = (kind === "glitch" ? 0.12 : 0.04) * W * S;
        [fa, fb].forEach(function (f, which) {
            if (!f) return;
            var a0 = which === 0 ? t0 : tc, a1 = which === 0 ? tc : t1, px = [], py = [], rz = [];
            for (var t = a0; t <= a1 + 1e-6; t += fr) {
                var e = 1 - Math.abs(t - tc) / h;                         // strongest at the cut
                var hold = kind === "glitch";
                var end = Math.abs(t - (which === 0 ? a0 : a1)) < 1e-6;
                px.push({t: t, v: end ? 0 : (r() * 2 - 1) * amp * e, hold: hold});
                py.push({t: t, v: end ? 0 : (r() * 2 - 1) * amp * e * 0.6, hold: hold});
                rz.push({t: t, v: end || hold ? 0 : (r() * 2 - 1) * 4 * S * e});
            }
            jfKeys(jfP(f, "offsetX"), px); jfKeys(jfP(f, "offsetY"), py);
            if (kind === "shake") { jfKeys(jfP(f, "rotation"), rz); jfPeak(jfP(f, "blurDirX"), t0, tc, t1, amp * 0.8 * Bm, ease, which); }
            else jfPeak(jfP(f, "chroma"), t0, tc, t1, 100 * Bm, ease, which);
            jfOut(jfP(f, "zoom"), which === 0 ? t0 : tc, which === 0 ? tc : t1, which === 0 ? 100 : 108, which === 0 ? 108 : 100, ease);
        });
    } else if (kind === "flash") {
        edges(0);
        if (fa) { jfOut(jfP(fa, "flash"), t0, tc, 0, 100 * Math.min(S, 1), ease); jfOut(jfP(fa, "zoom"), t0, tc, 100, 100 + 15 * S, ease); }
        if (fb) { jfIn(jfP(fb, "flash"), tc, t1, 100 * Math.min(S, 1), 0, ease); jfIn(jfP(fb, "zoom"), tc, t1, 100 + 15 * S, 100, ease); }
    } else if (kind === "pop") {
        edges(0);
        if (fa) { jfOut(jfP(fa, "zoom"), t0, tc, 100, 100 + 40 * S, ease); jfPeak(jfP(fa, "blurZoom"), t0, tc, t1, 60 * Bm, ease, 0); }
        if (fb) {
            var z = jfP(fb, "zoom"), tm = tc + h * 0.55;
            jfKeys(z, [{t: tc, v: 100 - 35 * S, so: 0, io: 15}, {t: tm, v: 100 + 8 * S, ii: 60, io: 60}, {t: t1, v: 100, ii: 70}]);
            jfPeak(jfP(fb, "blurZoom"), t0, tc, t1, 60 * Bm, ease, 1);
        }
    }
    var lbl = JF_LIST[storage.get("jf.cur", 0)][1];
    wfMsg((pr.a || pr.b) ? lbl + " at " + tc.toFixed(2) + " s (" + Math.round(2 * h / wfFrame()) + " frames)" : "Select two clips (or one clip for an in or out transition)");
}
function jfRemove() {
    var n = 0;
    wfSel(1).forEach(function (l) { bxEffects(l).forEach(function (f) { var m = ""; try { m = String(f.matchName || ""); } catch (err) { m = ""; } if (m === JF_KEY) { f.remove(); n++; } }); });
    wfMsg(n ? "Removed " + n + " JerryFlow transform(s)" : "No JerryFlow transforms on the selected layers");
}
"""


def jerryflow():
    import json
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU"))
    trans = SEC("jfTabT", "Transitions",
                LB("jfCur", "Transition: Zoom In"),
                TG("jfAuto", "Apply On Tap", True),
                L("jfList", "Transitions", "jfPick"),
                ROW("jfR0", BT("jfApB", "Apply", "jfApply", "primary"), BT("jfFavB", "Add Favorite", "jfAddFav"),
                    BT("jfRmB", "Remove", "jfRemove", "danger")))
    favs = SEC("jfTabF", "Favorites", L("jfFavs", "Favorites", "jfPick"), BT("jfClrF", "Clear Favorites", "jfClearFav"))
    sett = SEC("jfTabS", "Settings",
               ROW("jfR1", RU("jfDur", "Duration", 16, "f", 1, min=2), RU("jfInt", "Intensity", 100, "%", 1, min=5, max=300)),
               ROW("jfR2", RU("jfBlur", "Motion Blur", 100, "%", 1, min=0, max=300), RU("jfEase", "Ease", 75, "%", 1, min=10, max=95)),
               ROW("jfR3", RU("jfChroma", "Spectral Split", 25, "%", 1, min=0, max=100), RU("jfSeed", "Seed", 1, "", 1)),
               CH("jfQuality", "Blur Quality", ["Draft (8)", "Normal (16)", "High (32)"], 1),
               CH("jfCut", "Cut At", ["Incoming Clip In Point", "Playhead (trims both clips)"], 0),
               CH("jfSide", "Clips", ["Both (two selected)", "Outgoing Only", "Incoming Only"], 0),
               LB("jfHelp", "Select two clips (outgoing and incoming) or one clip; the panel keys the JerryFlow 2"
                            " Transform effect on each, centred on the cut."))
    panels = [{"id": "jfMain", "title": "JerryFlow 2", "icon": "film", "placement": ["editor.panel"], "onOpen": "jfInit",
               "controls": [c["TABS"]("jfTabs", trans, favs, sett)]}]
    js = WF_JS + AN_JS + JFP_JS.replace("__LIST__", json.dumps(JF_TRANS))
    return panel_fx("jerryflow-2", "JerryFlow 2", "JerryFlow V2",
                    "Seamless transitions in one tap: zoom in / out, spin, roll, whips in four directions, stretch,"
                    " shake, flash, pop, glitch jump and zoom spin, keyed on the JerryFlow 2 Transform effect of both"
                    " clips with velocity matched through the cut, mirror edges and motion blur; duration, intensity,"
                    " blur, ease, spectral split, cut at the playhead, favorites.",
                    js, panels, std_actions("jf", "JerryFlow 2", "jfMain", "film"))


EFFECTS.append(jerryflow())

# ================================================================================================= React
RC_JS = r"""
// ---- React ----
function rcGroups() { return storage.get("rc.groups", {}); }
function rcSave(g) { storage.set("rc.groups", g); }
function rcLayerById(id) { var r = null; wfLayers().forEach(function (l) { if (String(l.id) === String(id)) r = l; }); return r; }
function rcCur() { var g = rcGroups(), id = storage.get("rc.cur", ""); return g[id] ? {id: id, g: g[id], all: g} : null; }
function rcRefresh() {
    var g = rcGroups(), items = [];
    Object.keys(g).forEach(function (id) { var s = rcLayerById(g[id].src); items.push({id: id, label: (s ? s.name : "missing source") + " x" + g[id].clones.length, detail: g[id].layout.type + " | " + g[id].effectors.length + " effector(s)"}); });
    ui.setItems("rcGroupList", items.length ? items : [{id: "none", label: "No repeaters yet", detail: "Select a layer and tap Create"}]);
    rcEffList();
}
function rcPickGroup(id) { if (id && id !== "none") { storage.set("rc.cur", id); rcEffList(); var c = rcCur(); if (c) wfLayers().forEach(function (l) { l.selected = c.g.clones.indexOf(l.id) >= 0; }); } }
function rcLayoutParams() {
    return {type: ["Linear", "Grid", "Radial", "Spiral", "Sphere", "Path"][Number(ui.get("rcType"))], count: Math.max(1, Math.round(Number(ui.get("rcCount")))),
            stepX: Number(ui.get("rcStepX")), stepY: Number(ui.get("rcStepY")), stepRot: Number(ui.get("rcStepRot")), stepScale: Number(ui.get("rcStepScale")),
            cols: Math.max(1, Math.round(Number(ui.get("rcCols")))), gapX: Number(ui.get("rcGapX")), gapY: Number(ui.get("rcGapY")),
            radius: Number(ui.get("rcRadius")), start: Number(ui.get("rcStart")), arc: Number(ui.get("rcArc")), orient: !!ui.get("rcOrient"),
            growth: Number(ui.get("rcGrowth")), center: !!ui.get("rcCenter")};
}
// path sampling: mask 1 of the path layer, converted to comp space, uniform by arc length
function rcPathPoints(pl, n) {
    var ms = []; try { ms = pl.masks || []; } catch (err) { ms = []; }
    if (!ms.length) return null;
    var P = ms[0].path, v = P.vertices, it = P.inTangents || [], ot = P.outTangents || [], segs = [];
    var cnt = P.closed ? v.length : v.length - 1;
    for (var i = 0; i < cnt; i++) {
        var a = v[i], b = v[(i + 1) % v.length], o = ot[i] || [0, 0], q = it[(i + 1) % v.length] || [0, 0];
        segs.push([a, [a[0] + o[0], a[1] + o[1]], [b[0] + q[0], b[1] + q[1]], b]);
    }
    var bz = function (s, u) { var w = 1 - u; return [0, 1].map(function (j) { return w * w * w * s[0][j] + 3 * w * w * u * s[1][j] + 3 * w * u * u * s[2][j] + u * u * u * s[3][j]; }); };
    var dense = [];
    segs.forEach(function (s) { for (var k = 0; k < 24; k++) dense.push(bz(s, k / 24)); });
    dense.push(bz(segs[segs.length - 1], 1));
    var L = [0];
    for (var d = 1; d < dense.length; d++) L.push(L[d - 1] + Math.hypot(dense[d][0] - dense[d - 1][0], dense[d][1] - dense[d - 1][1]));
    var tot = L[L.length - 1], out = [], t = wfComp().time;
    for (var m = 0; m < n; m++) {
        var target = P.closed ? tot * m / n : tot * (n > 1 ? m / (n - 1) : 0), j = 1;
        while (j < L.length - 1 && L[j] < target) j++;
        var u = (target - L[j - 1]) / Math.max(L[j] - L[j - 1], 1e-9);
        var p = [dense[j - 1][0] + (dense[j][0] - dense[j - 1][0]) * u, dense[j - 1][1] + (dense[j][1] - dense[j - 1][1]) * u];
        var ang = Math.atan2(dense[j][1] - dense[j - 1][1], dense[j][0] - dense[j - 1][0]) * 180 / Math.PI;
        out.push({p: wfToComp(pl, p, t), r: ang});
    }
    return out;
}
// base layout: list of {p: [x, y, z], r, s} relative to the group's centre (comp px)
function rcLayout(L, n, pathLayer) {
    var out = [], i;
    if (L.type === "Linear") for (i = 0; i < n; i++) out.push({p: [L.stepX * i, L.stepY * i, 0], r: L.stepRot * i, s: 100 + L.stepScale * i});
    if (L.type === "Grid") {
        var cols = Math.min(L.cols, n), rows = Math.ceil(n / cols);
        for (i = 0; i < n; i++) { var cx = i % cols, cy = Math.floor(i / cols); out.push({p: [cx * L.gapX, cy * L.gapY, 0], r: 0, s: 100}); }
        if (L.center) out.forEach(function (o) { o.p[0] -= (cols - 1) * L.gapX / 2; o.p[1] -= (rows - 1) * L.gapY / 2; });
    }
    if (L.type === "Radial" || L.type === "Spiral") {
        var full = Math.abs(Math.abs(L.arc) - 360) < 1e-6;
        for (i = 0; i < n; i++) {
            var u = n > 1 ? i / (full ? n : n - 1) : 0, a = (L.start + L.arc * u - 90) * Math.PI / 180;
            var R = L.radius + (L.type === "Spiral" ? L.growth * i : 0);
            out.push({p: [Math.cos(a) * R, Math.sin(a) * R, 0], r: L.orient ? L.start + L.arc * u : 0, s: 100 + L.stepScale * i});
        }
    }
    if (L.type === "Sphere") {
        var ga = Math.PI * (3 - Math.sqrt(5));
        for (i = 0; i < n; i++) {
            var y = n > 1 ? 1 - 2 * i / (n - 1) : 0, rr = Math.sqrt(Math.max(0, 1 - y * y)), th = ga * i;
            out.push({p: [Math.cos(th) * rr * L.radius, y * L.radius, Math.sin(th) * rr * L.radius], r: 0, s: 100});
        }
    }
    if (L.type === "Path") {
        var pts = pathLayer ? rcPathPoints(pathLayer, n) : null;
        if (!pts) return null;
        var c0 = pts[0].p;
        pts.forEach(function (q) { out.push({p: [q.p[0] - c0[0], q.p[1] - c0[1], 0], r: L.orient ? q.r : 0, s: 100, abs: q.p}); });
    }
    if (L.center && L.type === "Linear" && n > 1) out.forEach(function (o) { o.p[0] -= L.stepX * (n - 1) / 2; o.p[1] -= L.stepY * (n - 1) / 2; });
    return out;
}
function rcCreate() {
    var src = wfSel(1)[0], L = rcLayoutParams(), n = L.count, c = wfComp();
    var pathLayer = null;
    if (L.type === "Path") {
        var sel = wfSel(1), hasMask = function (l) { var m = []; try { m = l.masks || []; } catch (err) { m = []; } return m.length > 0; };
        sel.forEach(function (l) { if (!pathLayer && hasMask(l) && sel.length > 1) pathLayer = l; });
        if (!pathLayer) { wfMsg("Path repeater: select the source layer and a layer with a mask path"); return; }
        sel.forEach(function (l) { if (l !== pathLayer && src === pathLayer) src = l; });
    }
    var lay = rcLayout(L, n, pathLayer);
    if (!lay) { wfMsg("The path layer has no mask"); return; }
    var p0 = wfGet(src.position), clones = [src.id];
    for (var i = 1; i < n; i++) { var d = src.duplicate(); d.name = src.name + " React " + (i + 1); clones.push(d.id); }
    var g = rcGroups(), id = "g" + Date.now() + "_" + src.id;
    g[id] = {src: src.id, clones: clones, layout: L, path: pathLayer ? pathLayer.id : null, center: [Number(p0[0]), Number(p0[1]), Number(p0[2] || 0)],
             base: {p: p0, r: Number(wfGet(src.rotation)), s: wfGet(src.scale), o: Number(wfGet(src.opacity))}, effectors: [], delays: clones.map(function () { return 0; })};
    rcSave(g); storage.set("rc.cur", id);
    rcUpdate();
    rcRefresh();
    wfMsg(L.type + " repeater: " + n + " copies of " + src.name);
}
function rcFieldWeight(e, pos, i, n, t) {
    var w = 0;
    if (e.type === "Radial Falloff" || e.type === "Linear Falloff") {
        var f = rcLayerById(e.field);
        if (!f) return 0;
        var fp = f.position.valueAtTime(t), R = Math.max(1, e.radius), soft = wfClamp(e.soft / 100, 0.001, 1);
        var d;
        if (e.type === "Radial Falloff") d = Math.hypot(pos[0] - fp[0], pos[1] - fp[1]);
        else { var a = (Number(f.rotation.valueAtTime(t)) || 0) * Math.PI / 180; d = (pos[0] - fp[0]) * Math.cos(a) + (pos[1] - fp[1]) * Math.sin(a) + R; }
        var x = wfClamp((R - d) / (R * soft), 0, 1);
        w = x * x * (3 - 2 * x);
    }
    if (e.type === "Random") { var r = wfRand(e.seed * 1000 + i * 7919 + 13); r(); w = r(); if (e.bipolar) w = w * 2 - 1; }
    if (e.type === "Step") { var u = n > 1 ? i / (n - 1) : 0; if (e.reverse) u = 1 - u; w = Math.pow(u, Math.max(0.05, e.power)); }
    if (e.type === "Wave") { var ph = (i / Math.max(n, 1)) * 2 * Math.PI * e.cycles - 2 * Math.PI * e.speed * t; w = 0.5 + 0.5 * Math.sin(ph); }
    if (e.invert) w = 1 - w;
    return w * e.strength / 100;
}
function rcHex(h) { var c = wfHexToRgb(h); return [c[0], c[1], c[2], 1]; }
// write the layout plus effectors at time t (bake: keys at t, else static values)
function rcApplyAt(cur, t, bake) {
    var g = cur.g, L = g.layout, n = g.clones.length, pathLayer = g.path ? rcLayerById(g.path) : null;
    var lay = rcLayout(L, n, pathLayer);
    if (!lay) return 0;
    var cen = g.center, base = g.base, m = 0, e3d = g.effectors.some(function (e) { return e.on && e.dz; });
    g.clones.forEach(function (cid, i) {
        var l = rcLayerById(cid);
        if (!l) return;
        var o = lay[i], pos = L.type === "Path" ? [o.abs[0], o.abs[1], 0] : [cen[0] + o.p[0], cen[1] + o.p[1], cen[2] + o.p[2]];
        var rot = base.r + o.r, sc = base.s.map(function (v, j) { return j < 2 ? Number(v) * o.s / 100 : v; }), op = base.o, col = null;
        g.effectors.forEach(function (e) {
            if (!e.on) return;
            var w = rcFieldWeight(e, pos, i, n, t);
            pos = [pos[0] + e.dx * w, pos[1] + e.dy * w, pos[2] + (e.dz || 0) * w];
            rot += e.drot * w;
            sc = sc.map(function (v, j) { return j < 2 ? Number(v) * (1 + e.dscale / 100 * w) : v; });
            op = wfClamp(op + e.dop * w, 0, 100);
            if (e.colorAmt > 0) col = {c: rcHex(e.color), w: wfClamp(w * e.colorAmt / 100, 0, 1)};
        });
        if (L.type === "Sphere") { try { l.threeD = true; } catch (err) { } }
        var pv = wfGet(l.position), P = pv.map(function (q, j) { return j < 2 ? pos[j] : (L.type === "Sphere" || (e3d && j === 2) ? pos[2] : q); });
        var put = function (p, v) { if (bake || wfKeys(p) > 0) p.setValueAtTime(t, v); else p.setValue(v); };
        put(l.position, P);
        put(l.rotation, rot); put(l.scale, sc); put(l.opacity, op);
        if (col) { try { var fc = l.fillColor; if (fc) l.fillColor = [0, 1, 2].map(function (j) { return Number(fc[j]) + (col.c[j] - Number(fc[j])) * col.w; }).concat([1]); } catch (err) { } }
        m++;
    });
    return m;
}
function rcUpdate() {
    var cur = rcCur();
    if (!cur) { wfMsg("Create or pick a repeater first"); return; }
    var L = rcLayoutParams(), g = cur.g;
    // keep the layout type and path; take the edited numbers
    L.type = ui.get("rcKeepType") ? g.layout.type : L.type;
    var src = rcLayerById(g.src);
    if (!src) { wfMsg("The repeater's source layer is gone"); return; }
    // grow or shrink the clone set
    while (g.clones.length < L.count) { var d = src.duplicate(); d.name = src.name + " React " + (g.clones.length + 1); g.clones.push(d.id); g.delays.push(0); }
    while (g.clones.length > L.count && g.clones.length > 1) { var id = g.clones.pop(); g.delays.pop(); var l = rcLayerById(id); if (l && l !== src) l.remove(); }
    g.layout = L; g.layout.type = L.type;
    cur.all[cur.id] = g; rcSave(cur.all);
    var n = rcApplyAt({g: g}, wfComp().time, false);
    rcApplyDelay();
    rcRefresh();
    wfMsg("Updated " + n + " copies");
}
function rcEffList() {
    var cur = rcCur(), items = [];
    if (cur) cur.g.effectors.forEach(function (e, i) { items.push({id: String(i), label: (e.on ? "" : "(off) ") + e.type, detail: "strength " + e.strength + "% | move " + e.dx + "," + e.dy + " | rot " + e.drot + " | scale " + e.dscale + "%"}); });
    ui.setItems("rcEffs", items.length ? items : [{id: "none", label: "No effectors", detail: "Add one below"}]);
}
function rcEffFromUI() {
    return {type: ["Radial Falloff", "Linear Falloff", "Random", "Step", "Wave"][Number(ui.get("rcEType"))], on: true,
            strength: Number(ui.get("rcEStr")), radius: Number(ui.get("rcERad")), soft: Number(ui.get("rcESoft")), invert: !!ui.get("rcEInv"),
            seed: Number(ui.get("rcESeed")), bipolar: !!ui.get("rcEBip"), power: Number(ui.get("rcEPow")), reverse: !!ui.get("rcERev"),
            cycles: Number(ui.get("rcECyc")), speed: Number(ui.get("rcESpd")),
            dx: Number(ui.get("rcMX")), dy: Number(ui.get("rcMY")), dz: Number(ui.get("rcMZ")), drot: Number(ui.get("rcMR")), dscale: Number(ui.get("rcMS")),
            dop: Number(ui.get("rcMO")), delay: Number(ui.get("rcMD")), color: String(ui.get("rcMC")), colorAmt: Number(ui.get("rcMCA"))};
}
function rcAddEff() {
    var cur = rcCur();
    if (!cur) { wfMsg("Create or pick a repeater first"); return; }
    var e = rcEffFromUI();
    if (e.type.indexOf("Falloff") >= 0) {
        var c = wfComp(), f = c.layers.addNull(false), cen = cur.g.center;
        f.name = "React Field " + (cur.g.effectors.length + 1);
        wfSet(f.position, [cen[0], cen[1]]);
        e.field = f.id;
    }
    cur.g.effectors.push(e); cur.all[cur.id] = cur.g; rcSave(cur.all);
    rcApplyAt(cur, wfComp().time, false); rcApplyDelay(); rcEffList();
    wfMsg(e.type + " effector added" + (e.field ? ": move the React Field null, then tap Update" : ""));
}
function rcEditEff() {
    var cur = rcCur(), id = ui.get("rcEffs");
    if (!cur || id === null || id === undefined || id === "none" || !cur.g.effectors[Number(id)]) { wfMsg("Pick an effector in the list"); return; }
    var old = cur.g.effectors[Number(id)], e = rcEffFromUI();
    e.field = old.field; e.on = old.on; e.type = old.type;
    cur.g.effectors[Number(id)] = e; cur.all[cur.id] = cur.g; rcSave(cur.all);
    rcApplyAt(cur, wfComp().time, false); rcApplyDelay(); rcEffList(); wfMsg("Effector updated");
}
function rcToggleEff() {
    var cur = rcCur(), id = ui.get("rcEffs");
    if (!cur || !cur.g.effectors[Number(id)]) { wfMsg("Pick an effector in the list"); return; }
    cur.g.effectors[Number(id)].on = !cur.g.effectors[Number(id)].on; cur.all[cur.id] = cur.g; rcSave(cur.all);
    rcApplyAt(cur, wfComp().time, false); rcApplyDelay(); rcEffList();
}
function rcDelEff() {
    var cur = rcCur(), id = ui.get("rcEffs");
    if (!cur || !cur.g.effectors[Number(id)]) { wfMsg("Pick an effector in the list"); return; }
    var e = cur.g.effectors.splice(Number(id), 1)[0];
    if (e.field) { var f = rcLayerById(e.field); if (f) f.remove(); }
    cur.all[cur.id] = cur.g; rcSave(cur.all);
    rcApplyAt(cur, wfComp().time, false); rcApplyDelay(); rcEffList(); wfMsg("Effector removed");
}
function rcPickEff(id) {
    var cur = rcCur(); if (!cur || id === "none") return;
    var e = cur.g.effectors[Number(id)]; if (!e) return;
    var map = {rcEStr: e.strength, rcERad: e.radius, rcESoft: e.soft, rcEInv: e.invert, rcESeed: e.seed, rcEBip: e.bipolar, rcEPow: e.power, rcERev: e.reverse,
               rcECyc: e.cycles, rcESpd: e.speed, rcMX: e.dx, rcMY: e.dy, rcMZ: e.dz, rcMR: e.drot, rcMS: e.dscale, rcMO: e.dop, rcMD: e.delay, rcMC: e.color, rcMCA: e.colorAmt};
    Object.keys(map).forEach(function (k) { if (map[k] !== undefined) ui.set(k, map[k]); });
}
// delay modifier: shift each copy's keys by sum(weight * delay frames), tracking what was applied before
function rcApplyDelay() {
    var cur = rcCur(); if (!cur) return;
    var g = cur.g, n = g.clones.length, t = wfComp().time, L = g.layout, lay = rcLayout(L, n, g.path ? rcLayerById(g.path) : null) || [];
    g.clones.forEach(function (cid, i) {
        var l = rcLayerById(cid); if (!l) return;
        var o = lay[i] || {p: [0, 0, 0]}, pos = [g.center[0] + o.p[0], g.center[1] + o.p[1]], dl = 0;
        g.effectors.forEach(function (e) { if (e.on && e.delay) dl += rcFieldWeight(e, pos, i, n, t) * e.delay; });
        var want = Math.round(dl) * wfFrame(), dt = want - (g.delays[i] || 0);
        if (Math.abs(dt) > WF_EPS) {
            wfAllProps(l, true).forEach(function (p) { if (wfKeys(p)) wfShiftKeys(p, -1e9, dt); });
            g.delays[i] = want;
        }
    });
    cur.all[cur.id] = g; rcSave(cur.all);
}
function rcBake() {
    var cur = rcCur();
    if (!cur) { wfMsg("Create or pick a repeater first"); return; }
    var c = wfComp(), a = 1e9, b = -1e9;
    cur.g.effectors.forEach(function (e) { if (e.field) { var f = rcLayerById(e.field); if (f) { var ps = [f.position, f.rotation]; ps.forEach(function (p) { var n = wfKeys(p); if (n) { a = Math.min(a, p.keyTime(1)); b = Math.max(b, p.keyTime(n)); } }); } } if (e.type === "Wave" && e.speed) { a = Math.min(a, c.time); b = Math.max(b, c.time + Math.max(1, Number(ui.get("rcBakeLen"))) * wfFrame()); } });
    if (a > b) { a = c.time; b = c.time + Math.max(1, Number(ui.get("rcBakeLen"))) * wfFrame(); }
    var step = Math.max(1, Number(ui.get("rcBakeStep"))) * wfFrame(), n = 0;
    for (var t = a; t <= b + 1e-6; t += step) { rcApplyAt(cur, t, true); n++; }
    wfMsg("Baked " + n + " frame(s) of effector animation from " + a.toFixed(2) + " to " + b.toFixed(2) + " s");
}
function rcCapture(which) {
    var cur = rcCur(); if (!cur) { wfMsg("Create or pick a repeater first"); return; }
    var t = wfComp().time;
    cur.g["morph" + which] = cur.g.clones.map(function (id) { var l = rcLayerById(id); return l ? {p: l.position.valueAtTime(t), r: l.rotation.valueAtTime(t), s: l.scale.valueAtTime(t), o: l.opacity.valueAtTime(t)} : null; });
    cur.all[cur.id] = cur.g; rcSave(cur.all);
    wfMsg("Layout " + which + " captured (" + cur.g.clones.length + " copies)");
}
function rcCapA() { rcCapture("A"); }
function rcCapB() { rcCapture("B"); }
function rcMorph() {
    var cur = rcCur(); if (!cur || !cur.g.morphA || !cur.g.morphB) { wfMsg("Capture layout A and layout B first"); return; }
    var t0 = wfRound(wfComp().time), d = Math.max(1, Number(ui.get("rcMorphDur"))) * wfFrame(), st = Number(ui.get("rcMorphStag")) * wfFrame();
    var inf = Number(ui.get("rcMorphEase")), n = 0, N = cur.g.clones.length, order = Number(ui.get("rcMorphOrder"));
    var r = wfRand(5);
    var rank = cur.g.clones.map(function (x, i) { return order === 1 ? N - 1 - i : order === 2 ? Math.abs(i - (N - 1) / 2) : order === 3 ? r() * N : i; });
    cur.g.clones.forEach(function (id, i) {
        var l = rcLayerById(id), A = cur.g.morphA[i], B = cur.g.morphB[i];
        if (!l || !A || !B) return;
        var ta = t0 + rank[i] * st, tb = ta + d;
        [["position", "p"], ["rotation", "r"], ["scale", "s"], ["opacity", "o"]].forEach(function (q) {
            var p = l[q[0]]; p.setValueAtTime(ta, A[q[1]]); p.setValueAtTime(tb, B[q[1]]);
            [ta, tb].forEach(function (tt) { var k = p.nearestKeyIndex(tt), dd = anDims(p, p.keyValue(k)), e = []; for (var j = 0; j < dd; j++) e.push(new KeyframeEase(0, inf)); try { p.setTemporalEaseAtKey(k, e, e); } catch (err) { } });
        });
        n++;
    });
    wfMsg("Morph keyed on " + n + " copies");
}
function rcDelete() {
    var cur = rcCur(); if (!cur) { wfMsg("Pick a repeater"); return; }
    var keepSrc = 0;
    cur.g.clones.forEach(function (id) { var l = rcLayerById(id); if (l && String(id) !== String(cur.g.src)) l.remove(); else keepSrc++; });
    cur.g.effectors.forEach(function (e) { if (e.field) { var f = rcLayerById(e.field); if (f) f.remove(); } });
    delete cur.all[cur.id]; rcSave(cur.all); storage.set("rc.cur", "");
    rcRefresh(); wfMsg("Repeater removed (source kept)");
}
"""


def react():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU, CO = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU", "CO"))
    rep = SEC("rcTabRep", "Repeater",
              CH("rcType", "Type", ["Linear", "Grid", "Radial", "Spiral", "Sphere (3D)", "Path (mask of 2nd layer)"], 2),
              ROW("rcR1", RU("rcCount", "Count", 8, "", 1, min=1, max=500), TG("rcCenter", "Centered", True)),
              SEC("rcLinSec", "Linear",
                  ROW("rcR2", RU("rcStepX", "Step X", 120, "px", 1), RU("rcStepY", "Step Y", 0, "px", 1)),
                  ROW("rcR3", RU("rcStepRot", "Step Rotation", 0, "deg", 1), RU("rcStepScale", "Step Scale", 0, "%", 1)), collapsed=True),
              SEC("rcGridSec", "Grid",
                  RU("rcCols", "Columns", 4, "", 1, min=1),
                  ROW("rcR4", RU("rcGapX", "Gap X", 150, "px", 1), RU("rcGapY", "Gap Y", 150, "px", 1)), collapsed=True),
              SEC("rcRadSec", "Radial / Spiral / Sphere",
                  ROW("rcR5", RU("rcRadius", "Radius", 300, "px", 1), RU("rcGrowth", "Spiral Growth", 20, "px", 1)),
                  ROW("rcR6", RU("rcStart", "Start Angle", 0, "deg", 1), RU("rcArc", "Arc", 360, "deg", 1)),
                  TG("rcOrient", "Orient To Layout", True)),
              ROW("rcR7", BT("rcCreateB", "Create", "rcCreate", "primary"), BT("rcUpdB", "Update", "rcUpdate")),
              TG("rcKeepType", "Update Keeps The Type", False),
              L("rcGroupList", "Repeaters", "rcPickGroup"),
              BT("rcDelB", "Delete Repeater", "rcDelete", "danger"))
    eff = SEC("rcTabEff", "Effectors",
              L("rcEffs", "Effectors", "rcPickEff"),
              ROW("rcR8", BT("rcAddB", "Add", "rcAddEff", "primary"), BT("rcEdB", "Set", "rcEditEff"),
                  BT("rcTgB", "On / Off", "rcToggleEff"), BT("rcDlB", "Delete", "rcDelEff", "danger")),
              CH("rcEType", "Effector", ["Radial Falloff (field null)", "Linear Falloff (field null)", "Random", "Step", "Wave"], 0),
              ROW("rcR9", RU("rcEStr", "Strength", 100, "%", 1), TG("rcEInv", "Invert", False)),
              SEC("rcFallSec", "Falloff", ROW("rcR10", RU("rcERad", "Radius", 400, "px", 1, min=1), RU("rcESoft", "Softness", 60, "%", 1, min=1, max=100)), collapsed=True),
              SEC("rcRndSec", "Random / Step / Wave",
                  ROW("rcR11", RU("rcESeed", "Seed", 1, "", 1), TG("rcEBip", "Both Directions", True)),
                  ROW("rcR12", RU("rcEPow", "Step Curve", 1, "", 0.1, min=0.05), TG("rcERev", "Reverse Step", False)),
                  ROW("rcR13", RU("rcECyc", "Wave Cycles", 1, "", 0.1), RU("rcESpd", "Wave Speed (Hz)", 0.5, "", 0.1)), collapsed=True),
              SEC("rcModSec", "Modifiers (at full weight)",
                  ROW("rcR14", RU("rcMX", "Move X", 0, "px", 1), RU("rcMY", "Move Y", -150, "px", 1), RU("rcMZ", "Move Z", 0, "px", 1)),
                  ROW("rcR15", RU("rcMR", "Rotate", 0, "deg", 1), RU("rcMS", "Scale", 50, "%", 1), RU("rcMO", "Opacity", 0, "", 1)),
                  ROW("rcR16", RU("rcMD", "Delay", 0, "f", 1), CO("rcMC", "Color", "#FF5A3C"), RU("rcMCA", "Color Amount", 0, "%", 1, min=0, max=100))))
    anim = SEC("rcTabAnim", "Animate",
               LB("rcBakeHelp", "Animate the React Field nulls (or use a Wave effector), then bake the effect into keys."),
               ROW("rcR17", RU("rcBakeStep", "Key Every", 1, "f", 1, min=1), RU("rcBakeLen", "Length (no field keys)", 60, "f", 1, min=1)),
               BT("rcBakeB", "Bake Effectors", "rcBake", "primary"),
               SEC("rcMorphSec", "Morph Between Layouts",
                   ROW("rcR18", BT("rcCapAB", "Capture A", "rcCapA"), BT("rcCapBB", "Capture B", "rcCapB")),
                   ROW("rcR19", RU("rcMorphDur", "Duration", 24, "f", 1, min=1), RU("rcMorphStag", "Stagger", 2, "f", 1)),
                   ROW("rcR20", RU("rcMorphEase", "Ease", 70, "%", 1, min=0.1, max=100),
                       CH("rcMorphOrder", "Order", ["First To Last", "Last To First", "From Center", "Random"], 0)),
                   BT("rcMorphB", "Key Morph", "rcMorph", "primary")))
    panels = [{"id": "rcMain", "title": "React", "icon": "grid", "placement": ["editor.panel"], "onOpen": "rcRefresh",
               "controls": [c["TABS"]("rcTabs", rep, eff, anim)]}]
    return panel_fx("react", "React", "React",
                    "Repeaters and effectors with real layers: linear, grid, radial, spiral, 3D sphere and mask-path"
                    " repeaters of any layer (its animation is copied), resized or relaid out at any time; stackable"
                    " radial / linear falloff (field nulls), random, step and wave effectors that move, rotate, scale,"
                    " fade, recolour and delay each copy; bake animated fields into keys; morph between two layouts"
                    " with stagger.",
                    WF_JS + AN_JS + RC_JS, panels, std_actions("rc", "React", "rcMain", "grid"))


EFFECTS.append(react())

# ================================================================================================= Vybe
VY_JS = r"""
// ---- Vybe ----
var VY_WAVES = ["Sine", "Triangle", "Square", "Sawtooth", "Ramp", "Bounce", "Pulse", "Smooth Noise", "Random Steps", "Elastic", "Heartbeat"];
// wave value for phase x (cycles); returns -1..1 (bounce and pulse 0..1 shifted to -1..1 where useful)
function vyHash(n) { var s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }
function vyWave(w, x, soft, duty, seed) {
    var f = x - Math.floor(x);
    if (w === 0) return Math.sin(2 * Math.PI * x);
    if (w === 1) return 1 - 4 * Math.abs(f - 0.5);
    if (w === 2) { var s = Math.max(soft, 0.001); return Math.max(-1, Math.min(1, Math.sin(2 * Math.PI * x) / s)); }
    if (w === 3) return 2 * f - 1;
    if (w === 4) return 1 - 2 * f;
    if (w === 5) return Math.abs(Math.sin(Math.PI * x)) * 2 - 1;
    if (w === 6) { var d = wfClamp(duty, 0.01, 0.99), e = Math.max(soft * 0.25, 0.001); var up = wfClamp(f / e, 0, 1), dn = wfClamp((d - f) / e, 0, 1); return Math.min(up, dn) * 2 - 1; }
    if (w === 7) { var i = Math.floor(x), u = f * f * (3 - 2 * f); return (vyHash(i + seed * 17) * (1 - u) + vyHash(i + 1 + seed * 17) * u) * 2 - 1; }
    if (w === 8) return vyHash(Math.floor(x) + seed * 31) * 2 - 1;
    if (w === 9) return Math.exp(-5 * f) * Math.cos(2 * Math.PI * 3 * f);
    if (w === 10) { var b1 = Math.exp(-Math.pow((f - 0.1) / 0.03, 2)), b2 = Math.exp(-Math.pow((f - 0.28) / 0.04, 2)) * 0.6; return (b1 + b2) * 2 - 1; }
    return 0;
}
function vyCfg() {
    return {w: Number(ui.get("vyWave")), amp: Number(ui.get("vyAmp")), freq: Number(ui.get("vyFreq")), phase: Number(ui.get("vyPhase")) / 360,
            offset: Number(ui.get("vyOffset")) / 360, rnd: Number(ui.get("vyRand")) / 100, soft: Number(ui.get("vySoft")) / 100, duty: Number(ui.get("vyDuty")) / 100,
            fadeIn: Number(ui.get("vyFadeIn")), fadeOut: Number(ui.get("vyFadeOut")), decay: Number(ui.get("vyDecay")), seed: Number(ui.get("vySeed")),
            bias: Number(ui.get("vyBias")), target: Number(ui.get("vyTarget")), start: Number(ui.get("vyStart")), len: Number(ui.get("vyLen"))};
}
function vyRange(l, cfg) {
    var c = wfComp(), t0 = cfg.start === 0 ? c.time : l.inPoint;
    var t1 = cfg.len > 0 ? t0 + cfg.len : l.outPoint;
    return [wfRound(t0), wfRound(t1)];
}
function vyEnv(cfg, t, t0, t1) {
    var e = 1, u = t - t0, v = t1 - t;
    if (cfg.fadeIn > 0) e *= wfClamp(u / cfg.fadeIn, 0, 1);
    if (cfg.fadeOut > 0) e *= wfClamp(v / cfg.fadeOut, 0, 1);
    if (cfg.decay !== 0) e *= Math.exp(-cfg.decay * Math.max(u, 0));
    return e;
}
// per layer: jittered amplitude / frequency and phase offset
function vyLayerCfg(cfg, i) {
    var r = wfRand(cfg.seed * 977 + i * 131 + 7);
    var ja = 1 + (r() * 2 - 1) * cfg.rnd, jf = 1 + (r() * 2 - 1) * cfg.rnd * 0.5;
    return {amp: cfg.amp * ja, freq: cfg.freq * jf, phase: cfg.phase + cfg.offset * i + (cfg.rnd > 0 ? r() * cfg.rnd : 0)};
}
// target property and how the wave lands on its dimensions
var VY_TARGETS = ["Position X", "Position Y", "Position Orbit (X + Y)", "Scale", "Scale X", "Scale Y", "Rotation", "Opacity", "Anchor X", "Anchor Y", "Effect Property (by name)"];
function vyTarget(l, cfg) {
    var t = cfg.target;
    if (t <= 2) return {p: l.position, dims: t === 0 ? [0] : t === 1 ? [1] : [0, 1]};
    if (t <= 5) return {p: l.scale, dims: t === 3 ? [0, 1] : t === 4 ? [0] : [1]};
    if (t === 6) return {p: l.rotation, dims: null};
    if (t === 7) return {p: l.opacity, dims: null};
    if (t <= 9) return {p: l.anchorPoint, dims: [t - 8]};
    var name = String(ui.get("vyFxName") || "").toLowerCase(), found = null;
    wfEffectProps(l).forEach(function (p) { if (!found && String(p.name).toLowerCase() === name) found = p; });
    return found ? {p: found, dims: Array.isArray(found.value) ? [0] : null} : null;
}
function vyValue(base, tg, w, wq, cfg) {
    if (!tg.dims) return Number(base) + w;
    var v = base.slice();
    if (cfg.target === 2) { v[0] = Number(v[0]) + w; v[1] = Number(v[1]) + wq; return v; }
    tg.dims.forEach(function (d) { v[d] = Number(v[d]) + w; });
    return v;
}
function vyExpr(tg, lc, cfg, t0, t1) {
    var W = [
        "Math.sin(2*Math.PI*x)", "1-4*Math.abs(f-0.5)", "Math.max(-1,Math.min(1,Math.sin(2*Math.PI*x)/" + Math.max(cfg.soft, 0.001) + "))",
        "2*f-1", "1-2*f", "Math.abs(Math.sin(Math.PI*x))*2-1",
        "Math.min(Math.max(f/" + Math.max(cfg.soft * 0.25, 0.001) + ",0),1,Math.max((" + wfClamp(cfg.duty, 0.01, 0.99) + "-f)/" + Math.max(cfg.soft * 0.25, 0.001) + ",0))*2-1",
        null, null, "Math.exp(-5*f)*Math.cos(6*Math.PI*f)",
        "(Math.exp(-Math.pow((f-0.1)/0.03,2))+0.6*Math.exp(-Math.pow((f-0.28)/0.04,2)))*2-1"][cfg.w];
    if (!W) return null;                                   // noise waves are baked
    var env = "var e=1;" + (cfg.fadeIn > 0 ? "e*=Math.min(Math.max((time-" + t0 + ")/" + cfg.fadeIn + ",0),1);" : "") +
              (cfg.fadeOut > 0 ? "e*=Math.min(Math.max((" + t1 + "-time)/" + cfg.fadeOut + ",0),1);" : "") +
              (cfg.decay ? "e*=Math.exp(-" + cfg.decay + "*Math.max(time-" + t0 + ",0));" : "") +
              "if(time<" + t0 + "||time>" + t1 + ")e=0;";
    var fn = "function vy(q){var x=q,f=x-Math.floor(x);return " + W + ";}";
    var x = "(time-" + t0 + ")*" + lc.freq + "+" + lc.phase;
    var a = lc.amp + "*e", b = cfg.bias;
    var w = "(" + a + "*(vy(" + x + ")+" + b + "))", wq = "(" + a + "*(vy(" + x + "+0.25)+" + b + "))";
    var body;
    if (!tg.dims) body = "value+" + w;
    else {
        var n = Array.isArray(tg.p.value) ? tg.p.value.length : 1, parts = [];
        for (var i = 0; i < n; i++) {
            var add = cfg.target === 2 ? (i === 0 ? w : i === 1 ? wq : "0") : (tg.dims.indexOf(i) >= 0 ? w : "0");
            parts.push("value[" + i + "]+" + add);
        }
        body = "[" + parts.join(",") + "]";
    }
    return "/*vybe*/" + fn + env + body;
}
function vyApply() {
    var cfg = vyCfg(), ls = wfSortByIndex(wfSel(1)), how = Number(ui.get("vyHow")), live = 0, baked = 0, miss = 0, err = "";
    ls.forEach(function (l, i) {
        var tg = vyTarget(l, cfg);
        if (!tg) { miss++; return; }
        var lc = vyLayerCfg(cfg, i), r = vyRange(l, cfg);
        if (how === 0 && wfKeys(tg.p) === 0) {
            var code = vyExpr(tg, lc, cfg, r[0], r[1]);
            if (code) { var e = anTryExpr(tg.p, code); if (!e) { live++; return; } err = e; }
        }
        // bake around the current value (or the property's own animation)
        var step = Math.max(1, Number(ui.get("vyStep"))) * wfFrame(), list = [];
        for (var t = r[0]; t <= r[1] + 1e-6; t += step) {
            var x = (t - r[0]) * lc.freq + lc.phase, e2 = vyEnv(cfg, t, r[0], r[1]);
            var w = lc.amp * e2 * (vyWave(cfg.w, x, cfg.soft, cfg.duty, cfg.seed + i) + cfg.bias);
            var wq = lc.amp * e2 * (vyWave(cfg.w, x + 0.25, cfg.soft, cfg.duty, cfg.seed + i) + cfg.bias);
            list.push({t: t, v: vyValue(tg.p.valueAtTime(t), tg, w, wq, cfg)});
        }
        anWriteDense(tg.p, list, cfg.w === 8 ? false : true);
        if (cfg.w === 8) for (var k = 1; k <= wfKeys(tg.p); k++) { try { tg.p.setInterpolationTypeAtKey(k, "hold"); } catch (er) { } }
        baked++;
    });
    wfMsg((live ? live + " live" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked" : "") + (live || baked ? " " + VY_WAVES[cfg.w] + " wave(s)" : "Nothing applied") +
          (miss ? " (" + miss + " layer(s) without the target)" : "") + (err ? " (expressions refused: " + err + ")" : ""));
}
function vyRemove() {
    var n = 0;
    wfSel(1).forEach(function (l) { wfAllProps(l, true).forEach(function (p) { var e = ""; try { e = String(p.expression || ""); } catch (er) { e = ""; } if (e.indexOf("/*vybe*/") === 0) { p.expression = ""; n++; } }); });
    wfMsg(n ? "Removed " + n + " Vybe expression(s)" : "No Vybe expressions on the selected layers (baked waves are normal keys)");
}
// quick presets (wave, amplitude, frequency, target, fades)
var VY_PRESETS = [
    ["Float", 0, 20, 0.5, 1, 0.3, 0.3, 0], ["Breathe", 0, 4, 0.4, 3, 0.5, 0.5, 0], ["Heartbeat", 10, 12, 1.2, 3, 0, 0, 0],
    ["Wobble Rotation", 0, 8, 2, 6, 0, 0, 0], ["Flicker", 8, 60, 12, 7, 0, 0, 0], ["Orbit", 0, 40, 0.5, 2, 0, 0, 0],
    ["Shake", 7, 15, 8, 2, 0, 0, 0], ["Pulse Opacity", 6, 50, 1, 7, 0, 0, 0], ["Bounce Up", 5, 40, 1.5, 1, 0, 0, 0],
    ["Impact Settle", 9, 25, 2, 6, 0, 0, 0.8], ["Swing", 1, 15, 0.8, 6, 0.4, 0.4, 0], ["Glitch Steps", 8, 30, 10, 0, 0, 0, 0]];
function vyInit() { ui.setItems("vyPresets", VY_PRESETS.map(function (p, i) { return {id: String(i), label: p[0], detail: VY_WAVES[p[1]] + " | " + VY_TARGETS[p[4]]}; })); }
function vyPick(id) {
    var p = VY_PRESETS[Number(id)]; if (!p) return;
    ui.set("vyWave", p[1]); ui.set("vyAmp", p[2]); ui.set("vyFreq", p[3]); ui.set("vyTarget", p[4]); ui.set("vyFadeIn", p[5]); ui.set("vyFadeOut", p[6]); ui.set("vyDecay", p[7]);
    ui.set("vyBias", p[1] === 5 ? 1 : 0);
    if (ui.get("vyAuto")) vyApply();
}
"""


def vybe():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU", "T"))
    wave = SEC("vyTabW", "Wave",
               CH("vyWave", "Waveform", ["Sine", "Triangle", "Square", "Sawtooth", "Ramp", "Bounce", "Pulse", "Smooth Noise",
                                         "Random Steps", "Elastic", "Heartbeat"], 0),
               CH("vyTarget", "Property", ["Position X", "Position Y", "Position Orbit (X + Y)", "Scale", "Scale X", "Scale Y",
                                           "Rotation", "Opacity", "Anchor X", "Anchor Y", "Effect Property (by name)"], 1),
               T("vyFxName", "Effect Property Name", "", "for Effect Property"),
               ROW("vyR1", RU("vyAmp", "Amplitude", 30, "", 1), RU("vyFreq", "Frequency", 1, "Hz", 0.1)),
               ROW("vyR2", RU("vyPhase", "Phase", 0, "deg", 1), RU("vyOffset", "Layer Offset", 45, "deg", 1)),
               ROW("vyR3", RU("vyRand", "Randomness", 0, "%", 1, min=0, max=100), RU("vySeed", "Seed", 1, "", 1)),
               ROW("vyR4", RU("vySoft", "Edge Softness", 30, "%", 1, min=0, max=100), RU("vyDuty", "Pulse Width", 30, "%", 1, min=1, max=99)),
               RU("vyBias", "Bias (shift the wave)", 0, "", 0.1),
               ROW("vyR5", BT("vyApB", "Apply", "vyApply", "primary"), BT("vyRmB", "Remove Live Waves", "vyRemove")))
    life = SEC("vyTabL", "Life",
               ROW("vyR6", CH("vyStart", "Start", ["Playhead", "Layer In"], 0), RU("vyLen", "Duration (0 = to layer out)", 0, "s", 0.1, min=0)),
               ROW("vyR7", RU("vyFadeIn", "Grow In", 0, "s", 0.1, min=0), RU("vyFadeOut", "Fade Out", 0, "s", 0.1, min=0)),
               RU("vyDecay", "Decay (per s)", 0, "", 0.1),
               CH("vyHow", "Method", ["Live Expression (falls back to keys)", "Bake Keys"], 0),
               RU("vyStep", "Bake Key Every", 1, "f", 1, min=1))
    pre = SEC("vyTabP", "Presets", TG("vyAuto", "Apply On Tap", True), L("vyPresets", "Presets", "vyPick"))
    panels = [{"id": "vyMain", "title": "Vybe", "icon": "waveform", "placement": ["editor.panel"], "onOpen": "vyInit",
               "controls": [c["TABS"]("vyTabs", wave, life, pre)]}]
    return panel_fx("vybe", "Vybe", "Vybe",
                    "Procedural waveform animator: sine, triangle, square, saw, ramp, bounce, pulse, smooth noise,"
                    " random steps, elastic and heartbeat on position, orbit, scale, rotation, opacity, anchor or any"
                    " effect property, with amplitude, frequency, phase, per-layer offset, randomness, grow in, fade"
                    " out and decay, as live expressions or baked keys, plus presets.",
                    WF_JS + AN_JS + VY_JS, panels, std_actions("vy", "Vybe", "vyMain", "waveform"))


EFFECTS.append(vybe())

# ================================================================================================= Deekay Tool
DK_JS = r"""
// ---- Deekay Tool ----
function dkRigs() { return storage.get("dk.rigs", {}); }
function dkById(id) { var r = null; wfLayers().forEach(function (l) { if (String(l.id) === String(id)) r = l; }); return r; }
function dkAnchorComp(l, t) { var a = l.anchorPoint.valueAtTime(t); return wfToComp(l, [Number(a[0]), Number(a[1])], t); }
function dkAxis(l, t) { var a = l.anchorPoint.valueAtTime(t), p0 = wfToComp(l, [Number(a[0]), Number(a[1])], t), p1 = wfToComp(l, [Number(a[0]) + 100, Number(a[1])], t); return Math.atan2(p1[1] - p0[1], p1[0] - p0[0]); }
function dkDeg(r) { return r * 180 / Math.PI; }
function dkWrap(a) { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; }
function dkParentKeep(child, parent, t) {
    if (wfParent(child) === parent) return;
    var keep = dkAnchorComp(child, t), ax = dkAxis(child, t), rot = Number(child.rotation.valueAtTime(t));
    child.parent = parent;
    var np = wfCompToParent(child, keep, t), pos = child.position, cur = pos.valueAtTime(t), v = cur.slice(); v[0] = np[0]; v[1] = np[1];
    if (wfKeys(pos) === 0) pos.setValue(v); else wfOffsetProp(pos, [np[0] - Number(cur[0]), np[1] - Number(cur[1])]);
    var ax2 = dkAxis(child, t), d = dkDeg(dkWrap(ax - ax2));
    if (Math.abs(d) > 1e-6) { if (wfKeys(child.rotation) === 0) child.rotation.setValue(rot + d); else wfOffsetProp(child.rotation, d); }
}
function dkRefresh() {
    var r = dkRigs(), items = [];
    Object.keys(r).forEach(function (id) { var g = r[id], u = dkById(g.upper), c = dkById(g.ctrl); items.push({id: id, label: g.name, detail: (u ? u.name : "?") + " -> " + (c ? c.name : "no controller")}); });
    ui.setItems("dkRigList", items.length ? items : [{id: "none", label: "No limbs rigged", detail: "Select 2 or 3 layers and tap Rig Limb"}]);
    var poses = storage.get("dk.poses", []);
    ui.setItems("dkPoseList", poses.length ? poses.map(function (p, i) { return {id: String(i), label: p.name, detail: p.layers.length + " layer(s)"}; }) : [{id: "none", label: "No poses", detail: "Pose layers and tap Save Pose"}]);
}
function dkPickRig(id) { if (id && id !== "none") storage.set("dk.cur", id); }
function dkRig() {
    var ls = wfSortByIndex(wfSel(2, "2 or 3 layers: upper, lower and an optional hand or foot"));
    if (ui.get("dkRev")) ls.reverse();
    if (ls.length > 3) ls = ls.slice(0, 3);
    var c = wfComp(), t = c.time, U = ls[0], Lw = ls[1], H = ls[2] || null;
    dkParentKeep(Lw, U, t);
    if (H) dkParentKeep(H, Lw, t);
    var J0 = dkAnchorComp(U, t), J1 = dkAnchorComp(Lw, t), E;
    if (H) E = dkAnchorComp(H, t);
    else {
        var b = wfLocalBounds(Lw, 0), a = Lw.anchorPoint.valueAtTime(t);
        var mid = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2], tip = [2 * mid[0] - Number(a[0]), 2 * mid[1] - Number(a[1])];
        E = wfToComp(Lw, tip, t);
    }
    var L1 = Math.hypot(J1[0] - J0[0], J1[1] - J0[1]), L2 = Math.hypot(E[0] - J1[0], E[1] - J1[1]);
    if (L1 < 1 || L2 < 1) { wfMsg("Set each layer's anchor point on its joint (shoulder, elbow, wrist) first"); return; }
    var aU = Math.atan2(J1[1] - J0[1], J1[0] - J0[0]), aL = Math.atan2(E[1] - J1[1], E[0] - J1[0]);
    var cross = (J1[0] - J0[0]) * (E[1] - J1[1]) - (J1[1] - J0[1]) * (E[0] - J1[0]);
    // the lower bone's local axis (the one auto stretch scales)
    var la = Lw.anchorPoint.valueAtTime(t), lt = wfFromComp(Lw, E, t), boneAxis = Math.abs(lt[1] - Number(la[1])) > Math.abs(lt[0] - Number(la[0])) ? 1 : 0;
    var ctrl = c.layers.addNull(false);
    ctrl.name = String(ui.get("dkName") || "Limb") + " IK";
    wfSet(ctrl.position, [E[0], E[1]]);
    var r = dkRigs(), id = "r" + U.id + "_" + Date.now();
    r[id] = {name: String(ui.get("dkName") || "Limb"), upper: U.id, lower: Lw.id, end: H ? H.id : null, ctrl: ctrl.id, L1: L1, L2: L2,
             offU: dkWrap(aU - dkAxis(U, t)), offL: dkWrap(aL - dkAxis(Lw, t)), bend: cross >= 0 ? 1 : -1,
             endWorld: H ? dkAxis(H, t) : 0, boneAxis: boneAxis, scale0: Number(Lw.scale.valueAtTime(t)[boneAxis])};
    storage.set("dk.rigs", r); storage.set("dk.cur", id);
    dkRefresh();
    wfMsg("Rigged " + r[id].name + ": animate the \"" + ctrl.name + "\" null, then Bake IK");
}
// solve one frame: returns {u: upper rotation, l: lower rotation} in degrees for the layers' own rotation values
function dkSolveAt(g, U, Lw, ctrl, t, stretch, flip) {
    var J0 = dkAnchorComp(U, t), T = ctrl.position.valueAtTime(t);
    T = [Number(T[0]), Number(T[1])];
    var dx = T[0] - J0[0], dy = T[1] - J0[1], d = Math.hypot(dx, dy), L1 = g.L1, L2 = g.L2;
    var reach = L1 + L2, k = 1;
    if (stretch && d > reach) { k = (d - L1) / L2; L2 = d - L1; }     // only the lower bone stretches (it is the one scaled)
    var dd = wfClamp(d, Math.abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3);
    var base = Math.atan2(dy, dx), cosA = wfClamp((L1 * L1 + dd * dd - L2 * L2) / (2 * L1 * dd), -1, 1);
    var bend = g.bend * (flip ? -1 : 1);
    var th = base - bend * Math.acos(cosA);
    var J1 = [J0[0] + Math.cos(th) * L1, J0[1] + Math.sin(th) * L1];
    var ph = Math.atan2(T[1] - J1[1], T[0] - J1[0]);
    return {th: th, ph: ph, k: k};
}
function dkBake() {
    var r = dkRigs(), g = r[storage.get("dk.cur", "")];
    if (!g) { wfMsg("Pick a rigged limb"); return; }
    var U = dkById(g.upper), Lw = dkById(g.lower), H = g.end ? dkById(g.end) : null, ctrl = dkById(g.ctrl);
    if (!U || !Lw || !ctrl) { wfMsg("A layer of this rig is gone"); return; }
    var c = wfComp(), a, b;
    var pk = [ctrl.position], n0 = wfKeys(ctrl.position);
    if (Number(ui.get("dkRange")) === 0 && n0 >= 1) { a = ctrl.position.keyTime(1); b = ctrl.position.keyTime(n0); }
    else if (Number(ui.get("dkRange")) === 1) { a = U.inPoint; b = U.outPoint; }
    else { a = c.time; b = c.time; }
    var step = Math.max(1, Number(ui.get("dkStep"))) * wfFrame(), stretch = !!ui.get("dkStretch"), flip = !!ui.get("dkFlip"), keepHand = !!ui.get("dkHand");
    // clear old keys in the range so each frame is solved from a clean state
    [U.rotation, Lw.rotation].concat(H && keepHand ? [H.rotation] : []).forEach(function (p) { for (var k = wfKeys(p); k >= 1; k--) { var tt = p.keyTime(k); if (tt >= a - WF_EPS && tt <= b + WF_EPS) p.removeKey(k); } });
    var n = 0, prevU = null, prevL = null, prevH = null;
    for (var t = a; t <= b + 1e-6; t += step) {
        var s = dkSolveAt(g, U, Lw, ctrl, t, stretch, flip);
        // upper: world axis = rotation + base; we want axis + offU = th
        var baseU = dkAxis(U, t) - Number(U.rotation.valueAtTime(t)) * Math.PI / 180;
        var ru = dkDeg(s.th - g.offU - baseU);
        if (prevU !== null) ru = prevU + dkDeg(dkWrap((ru - prevU) * Math.PI / 180));
        U.rotation.setValueAtTime(t, ru); prevU = ru;
        var baseL = dkAxis(Lw, t) - Number(Lw.rotation.valueAtTime(t)) * Math.PI / 180;
        var rl = dkDeg(s.ph - g.offL - baseL);
        if (prevL !== null) rl = prevL + dkDeg(dkWrap((rl - prevL) * Math.PI / 180));
        Lw.rotation.setValueAtTime(t, rl); prevL = rl;
        if (H && keepHand) {
            var baseH = dkAxis(H, t) - Number(H.rotation.valueAtTime(t)) * Math.PI / 180;
            var ctrlRot = Number(ctrl.rotation.valueAtTime(t)) * Math.PI / 180;
            var rh = dkDeg(g.endWorld + ctrlRot - baseH);
            if (prevH !== null) rh = prevH + dkDeg(dkWrap((rh - prevH) * Math.PI / 180));
            H.rotation.setValueAtTime(t, rh); prevH = rh;
        }
        if (stretch) { var ax2 = g.boneAxis || 0; Lw.scale.setValueAtTime(t, Lw.scale.valueAtTime(t).map(function (v, j) { return j === ax2 ? (g.scale0 || 100) * s.k : v; })); }
        n++;
    }
    [U.rotation, Lw.rotation].forEach(function (p) { for (var k = 1; k <= wfKeys(p); k++) { try { p.setInterpolationTypeAtKey(k, "linear"); } catch (err) { } } });
    wfMsg("IK baked: " + n + " frame(s) from " + a.toFixed(2) + " to " + b.toFixed(2) + " s");
}
function dkSnapCtrl() {
    var r = dkRigs(), g = r[storage.get("dk.cur", "")];
    if (!g) { wfMsg("Pick a rigged limb"); return; }
    var Lw = dkById(g.lower), H = g.end ? dkById(g.end) : null, ctrl = dkById(g.ctrl), t = wfComp().time;
    if (!Lw || !ctrl) return;
    var E = H ? dkAnchorComp(H, t) : null;
    if (!E) { var ax = dkAxis(Lw, t) + g.offL, J1 = dkAnchorComp(Lw, t); E = [J1[0] + Math.cos(ax) * g.L2, J1[1] + Math.sin(ax) * g.L2]; }
    if (wfKeys(ctrl.position)) ctrl.position.setValueAtTime(t, [E[0], E[1]]); else wfSet(ctrl.position, [E[0], E[1]]);
    wfMsg("Controller keyed at the hand (FK to IK match)");
}
function dkDelRig() {
    var r = dkRigs(), id = storage.get("dk.cur", "");
    if (!r[id]) { wfMsg("Pick a rigged limb"); return; }
    var c = dkById(r[id].ctrl); if (c && ui.get("dkDelCtrl")) c.remove();
    delete r[id]; storage.set("dk.rigs", r); dkRefresh(); wfMsg("Rig removed (layers and their keys kept)");
}
// ---- secondary motion (baked over the range)
function dkRange2(l) {
    var m = Number(ui.get("dkSecRange")), c = wfComp();
    if (m === 0) return [l.inPoint, l.outPoint];
    var p = wfParent(l) || l, a = 1e9, b = -1e9;
    wfAllProps(p, false).forEach(function (q) { var n = wfKeys(q); if (n) { a = Math.min(a, q.keyTime(1)); b = Math.max(b, q.keyTime(n)); } });
    if (a > b) return [c.time, c.time + 2];
    return [a, b + Number(ui.get("dkTail"))];
}
function dkSecondary() {
    var ls = wfSel(1), mode = Number(ui.get("dkSecMode")), k = Number(ui.get("dkStiff")), z = Number(ui.get("dkDamp")) / 100, amt = Number(ui.get("dkAmt")) / 100;
    var delay = Number(ui.get("dkDelay")) * wfFrame(), n = 0, fr = wfFrame();
    ls.forEach(function (l, li) {
        var r = dkRange2(l), a = r[0], b = r[1], list = [];
        var w = 2 * Math.PI * Math.max(k, 0.05), sub = 4, h = fr / sub;
        if (mode === 0) {
            // overlap: follow the parent's rotation late (delay grows down the chain)
            var p = wfParent(l);
            if (!p) return;
            for (var t = a; t <= b + 1e-6; t += fr) {
                var own = Number(l.rotation.valueAtTime(t)), pr = Number(p.rotation.valueAtTime(t)), pd = Number(p.rotation.valueAtTime(t - delay * (li + 1)));
                list.push({t: t, v: own + (pd - pr) * amt});
            }
            anWriteDense(l.rotation, list, true);
        } else if (mode === 1) {
            // drag: angle spring driven by the joint's sideways acceleration (hair, tails, antennas)
            var th = 0, om = 0, prev = null, pv = [0, 0];
            for (var t2 = a - fr * 2; t2 <= b + 1e-6; t2 += fr) {
                var J = dkAnchorComp(l, t2);
                if (prev) {
                    var vel = [(J[0] - prev[0]) / fr, (J[1] - prev[1]) / fr], acc = [(vel[0] - pv[0]) / fr, (vel[1] - pv[1]) / fr];
                    var ax = dkAxis(l, t2) - th, side = -Math.sin(ax) * acc[0] + Math.cos(ax) * acc[1];
                    for (var s = 0; s < sub; s++) { var al = -w * w * th - 2 * z * w * om - side * amt * 0.0005; om += al * h; th += om * h; }
                    pv = vel;
                }
                prev = J;
                if (t2 >= a - 1e-6) list.push({t: t2, v: Number(l.rotation.valueAtTime(t2)) + dkDeg(th)});
            }
            anWriteDense(l.rotation, list, true);
        } else if (mode === 2) {
            // jiggle: the layer's position chases its own animation through a damped spring (overshoot, wobble)
            var P0 = l.position.valueAtTime(a), x = [Number(P0[0]), Number(P0[1])], v = [0, 0];
            for (var t3 = a; t3 <= b + 1e-6; t3 += fr) {
                var T = l.position.valueAtTime(t3);
                for (var s2 = 0; s2 < sub; s2++) for (var j = 0; j < 2; j++) { var f = w * w * (Number(T[j]) - x[j]) - 2 * z * w * v[j]; v[j] += f * h; x[j] += v[j] * h; }
                var out = T.slice(); out[0] = Number(T[0]) + (x[0] - Number(T[0])) * amt; out[1] = Number(T[1]) + (x[1] - Number(T[1])) * amt;
                list.push({t: t3, v: out});
            }
            anWriteDense(l.position, list, true);
        } else {
            // swing cycle: a travelling wave down the chain (tails, tentacles, idle arms)
            var A = Number(ui.get("dkSwingAmp")), F = Number(ui.get("dkSwingFreq")), lag = Number(ui.get("dkSwingLag")) * Math.PI / 180;
            for (var t4 = a; t4 <= b + 1e-6; t4 += fr) list.push({t: t4, v: Number(l.rotation.valueAtTime(t4)) + A * Math.sin(2 * Math.PI * F * (t4 - a) - lag * li) * (1 + 0.25 * li)});
            anWriteDense(l.rotation, list, true);
        }
        n++;
    });
    wfMsg(n ? ["Overlap", "Drag", "Jiggle", "Swing"][mode] + " baked on " + n + " layer(s)" : (mode === 0 ? "Overlap needs parented layers (rig the limb first)" : "Select layers"));
}
// ---- poses (by layer name, so they work on any copy of the character)
var DK_PP = ["position", "rotation", "scale", "anchorPoint", "opacity"];
function dkSavePose() {
    var ls = wfSel(1), t = wfComp().time, name = String(ui.get("dkPoseName") || "").trim() || ("Pose " + (storage.get("dk.poses", []).length + 1));
    var pose = {name: name, layers: ls.map(function (l) { var o = {name: l.name, v: {}}; DK_PP.forEach(function (k) { o.v[k] = l[k].valueAtTime(t); }); return o; })};
    var ps = storage.get("dk.poses", []); ps.push(pose); storage.set("dk.poses", ps);
    dkRefresh(); wfMsg("Saved pose \"" + name + "\" (" + ls.length + " layer(s))");
}
function dkApplyPose() {
    var ps = storage.get("dk.poses", []), id = ui.get("dkPoseList"), p = ps[Number(id)];
    if (!p) { wfMsg("Pick a pose"); return; }
    var t = wfRound(wfComp().time), which = Number(ui.get("dkPoseProps")), sel = wfSel(0), n = 0, inf = Number(ui.get("dkPoseEase"));
    var pool = sel.length ? sel : wfLayers();
    p.layers.forEach(function (o) {
        var l = null; pool.forEach(function (x) { if (!l && x.name === o.name) l = x; });
        if (!l) return;
        DK_PP.forEach(function (k, ki) {
            if (which === 1 && k !== "rotation") return;
            if (which === 2 && (k === "anchorPoint" || k === "opacity")) return;
            var pr = l[k];
            if (ui.get("dkPoseKey")) {
                pr.setValueAtTime(t, o.v[k]);
                var kk = pr.nearestKeyIndex(t), d = anDims(pr, o.v[k]), e = [];
                for (var j = 0; j < d; j++) e.push(new KeyframeEase(0, inf));
                try { pr.setTemporalEaseAtKey(kk, e, e); } catch (err) { }
            } else if (wfKeys(pr) === 0) pr.setValue(o.v[k]);
            else pr.setValueAtTime(t, o.v[k]);
        });
        n++;
    });
    wfMsg(n ? "Pose \"" + p.name + "\" applied to " + n + " layer(s)" : "No layers with the pose's names");
}
function dkMirrorPose() {
    var ps = storage.get("dk.poses", []), p = ps[Number(ui.get("dkPoseList"))];
    if (!p) { wfMsg("Pick a pose"); return; }
    var m = {name: p.name + " Mirrored", layers: p.layers.map(function (o) { var v = JSON.parse(JSON.stringify(o.v)); v.rotation = -Number(v.rotation); return {name: o.name, v: v}; })};
    ps.push(m); storage.set("dk.poses", ps); dkRefresh(); wfMsg("Mirrored pose saved");
}
function dkDelPose() {
    var ps = storage.get("dk.poses", []), i = Number(ui.get("dkPoseList"));
    if (!ps[i]) { wfMsg("Pick a pose"); return; }
    ps.splice(i, 1); storage.set("dk.poses", ps); dkRefresh();
}
function dkExport() { clipboard.writeText(JSON.stringify({format: "deekay-aurea", poses: storage.get("dk.poses", [])})); wfMsg("Character poses copied to the clipboard"); }
function dkImport() {
    var d = null; try { d = JSON.parse(String(clipboard.readText() || "")); } catch (err) { d = null; }
    if (!d || d.format !== "deekay-aurea" || !Array.isArray(d.poses)) { wfMsg("The clipboard has no Deekay character"); return; }
    storage.set("dk.poses", storage.get("dk.poses", []).concat(d.poses)); dkRefresh(); wfMsg("Imported " + d.poses.length + " pose(s)");
}
"""


def deekay():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU", "T"))
    rig = SEC("dkTabRig", "Rig",
              LB("dkHelp", "Put each layer's anchor point on its joint (shoulder, elbow, wrist), select upper, lower and"
                           " optional hand top to bottom, then Rig Limb."),
              ROW("dkR1", T("dkName", "Limb Name", "Arm L", "name"), TG("dkRev", "Reverse Order", False)),
              BT("dkRigB", "Rig Limb", "dkRig", "primary"),
              L("dkRigList", "Limbs", "dkPickRig"),
              ROW("dkR2", TG("dkDelCtrl", "Delete Controller Too", True), BT("dkDelB", "Remove Rig", "dkDelRig", "danger")))
    ik = SEC("dkTabIK", "IK",
             CH("dkRange", "Bake Range", ["Controller Keys", "Layer In To Out", "Playhead Only"], 0),
             ROW("dkR3", RU("dkStep", "Key Every", 1, "f", 1, min=1), TG("dkFlip", "Flip Bend", False)),
             ROW("dkR4", TG("dkStretch", "Auto Stretch", False), TG("dkHand", "Hand Follows Controller Rotation", True)),
             ROW("dkR5", BT("dkBakeB", "Bake IK", "dkBake", "primary"), BT("dkSnapB", "Controller To Hand", "dkSnapCtrl")))
    sec = SEC("dkTabSec", "Secondary",
              CH("dkSecMode", "Motion", ["Overlap (follow parent late)", "Drag (hair, tails)", "Jiggle (position spring)", "Swing Cycle"], 0),
              ROW("dkR6", RU("dkAmt", "Amount", 100, "%", 1), RU("dkDelay", "Delay", 3, "f", 1, min=0)),
              ROW("dkR7", RU("dkStiff", "Frequency", 2.5, "Hz", 0.1, min=0.05), RU("dkDamp", "Damping", 25, "%", 1, min=1, max=100)),
              ROW("dkR8", RU("dkSwingAmp", "Swing Angle", 15, "deg", 1), RU("dkSwingFreq", "Swing Speed", 0.8, "Hz", 0.1)),
              RU("dkSwingLag", "Swing Lag Per Layer", 40, "deg", 1),
              ROW("dkR9", CH("dkSecRange", "Range", ["Layer In To Out", "Parent Keys + Tail"], 0), RU("dkTail", "Tail", 1, "s", 0.1, min=0)),
              BT("dkSecB", "Bake Secondary", "dkSecondary", "primary"))
    pose = SEC("dkTabPose", "Poses",
               ROW("dkR10", T("dkPoseName", "Pose Name", "", "name"), BT("dkSavePB", "Save Pose", "dkSavePose", "primary")),
               L("dkPoseList", "Poses", "dkApplyPose"),
               ROW("dkR11", CH("dkPoseProps", "Apply", ["All Transform", "Rotation Only", "Position, Rotation, Scale"], 0),
                   TG("dkPoseKey", "Set Keys", True)),
               RU("dkPoseEase", "Key Ease", 60, "%", 1, min=0.1, max=100),
               ROW("dkR12", BT("dkApPB", "Apply", "dkApplyPose"), BT("dkMirB", "Mirror", "dkMirrorPose"), BT("dkDelPB", "Delete", "dkDelPose", "danger")),
               ROW("dkR13", BT("dkExpB", "Export Character", "dkExport"), BT("dkImpB", "Import Character", "dkImport")))
    panels = [{"id": "dkMain", "title": "Deekay Tool", "icon": "layers", "placement": ["editor.panel"], "onOpen": "dkRefresh",
               "controls": [c["TABS"]("dkTabs", rig, ik, sec, pose)]}]
    return panel_fx("deekay-tool", "Deekay Tool", "Deekay Tool",
                    "Character rigging: rig two or three layer limbs (parenting kept in place, IK controller null),"
                    " bake two-bone IK from the controller (bend flip, auto stretch, hand rotation), FK to IK match,"
                    " secondary motion (overlap, drag spring, position jiggle, swing cycle down a chain) and a pose"
                    " library by layer name with mirror, export and import.",
                    WF_JS + AN_JS + DK_JS, panels, std_actions("dk", "Deekay Tool", "dkMain", "layers"),
                    permissions={"clipboard": True})


EFFECTS.append(deekay())

# ================================================================================================= Joysticks 'n Sliders
JS_JS = r"""
// ---- Joysticks 'n Sliders ----
var JS_POSES = ["Center", "Left", "Right", "Up", "Down"];
function jsRigs() { return storage.get("js.rigs", {}); }
function jsById(id) { var r = null; wfLayers().forEach(function (l) { if (String(l.id) === String(id)) r = l; }); return r; }
function jsCur() { var r = jsRigs(), id = storage.get("js.cur", ""); return r[id] ? {id: id, g: r[id], all: r} : null; }
function jsRefresh() {
    var r = jsRigs(), items = [];
    Object.keys(r).forEach(function (id) { var g = r[id]; items.push({id: id, label: g.name, detail: (g.slider ? "slider" : "joystick") + " | " + g.props.length + " propert(ies) | poses: " + Object.keys(g.done || {}).join(", ")}); });
    ui.setItems("jsRigList", items.length ? items : [{id: "none", label: "No controllers", detail: "Tap Create Joystick or Create Slider"}]);
}
function jsPick(id) { if (id && id !== "none") { storage.set("js.cur", id); var c = jsCur(); ui.setText("jsInfo", c ? c.g.name + ": " + (c.g.slider ? "Left, Center, Right" : "Center, Left, Right, Up, Down") : ""); } }
function jsCreate(slider) {
    var c = wfComp(), R = Math.max(10, Number(ui.get("jsRadius")));
    var name = String(ui.get("jsName") || "").trim() || (slider ? "Slider" : "Joystick");
    var frame = c.layers.addShape(slider ? "capsule" : "ring");
    frame.name = name + " Frame";
    var knob = c.layers.addShape("circle");
    knob.name = name;
    var at = [c.width - R * 2 - 40, c.height - R * 2 - 40];
    wfSet(frame.position, at);
    var fb = wfLocalBounds(frame, 0), fw = Math.max(fb.x1 - fb.x0, 1), fh = Math.max(fb.y1 - fb.y0, 1);
    wfSet(frame.scale, slider ? [R * 2 / fw * 100 * 1.1, 30 / fh * 100] : [R * 2 / fw * 100 * 1.1, R * 2 / fh * 100 * 1.1]);
    var kb = wfLocalBounds(knob, 0), kw = Math.max(kb.x1 - kb.x0, 1);
    wfSet(knob.scale, [R * 0.35 / kw * 100, R * 0.35 / kw * 100]);
    wfSet(knob.position, at);
    var rest = wfGet(knob.position);
    var r = jsRigs(), id = "j" + knob.id;
    r[id] = {name: name, knob: knob.id, frame: frame.id, slider: !!slider, R: R, rest: [Number(rest[0]), Number(rest[1])], props: [], done: {}};
    storage.set("js.rigs", r); storage.set("js.cur", id);
    jsRefresh(); jsPick(id);
    wfMsg((slider ? "Slider" : "Joystick") + " created: pose your layers for each direction and capture");
}
function jsJoy() { jsCreate(false); }
function jsSlider() { jsCreate(true); }
function jsUseSelected() {
    var l = wfSel(1)[0], R = Math.max(10, Number(ui.get("jsRadius"))), rest = wfGet(l.position);
    var r = jsRigs(), id = "j" + l.id;
    r[id] = {name: l.name, knob: l.id, frame: null, slider: !!ui.get("jsAsSlider"), R: R, rest: [Number(rest[0]), Number(rest[1])], props: [], done: {}};
    storage.set("js.rigs", r); storage.set("js.cur", id); jsRefresh(); jsPick(id);
    wfMsg(l.name + " is now a controller (rest at its current position, radius " + R + " px)");
}
function jsPropKey(l, p, i) { return l.id + ":" + i + ":" + p.name; }
// capture the selected layers' properties for one pose
function jsCapture(pose) {
    var cur = jsCur();
    if (!cur) { wfMsg("Create or pick a controller first"); return; }
    var g = cur.g, t = wfComp().time, which = Number(ui.get("jsProps")), ls = wfSel(1).filter(function (l) { return l.id !== g.knob && l.id !== g.frame; });
    if (!ls.length) { wfMsg("Select the layers to drive (not the controller)"); return; }
    ls.forEach(function (l) {
        var ps = which === 0 ? wfAllProps(l, true) : which === 1 ? wfAllProps(l, false) : wfEffectProps(l);
        wfAllProps(l, true).forEach(function (p, i) {
            if (ps.indexOf(p) < 0) return;
            var v = p.valueAtTime(t);
            if (typeof v === "string") return;
            var key = jsPropKey(l, p, i), rec = null;
            g.props.forEach(function (q) { if (q.key === key) rec = q; });
            if (!rec) { rec = {key: key, layer: l.id, idx: i, name: p.name, poses: {}}; g.props.push(rec); }
            rec.poses[pose] = v;
        });
    });
    g.done[pose] = true;
    cur.all[cur.id] = g; storage.set("js.rigs", cur.all); jsRefresh();
    wfMsg(pose + " pose captured from " + ls.length + " layer(s)");
}
function jsCapC() { jsCapture("Center"); }
function jsCapL() { jsCapture("Left"); }
function jsCapR() { jsCapture("Right"); }
function jsCapU() { jsCapture("Up"); }
function jsCapD() { jsCapture("Down"); }
function jsProp(rec) { var l = jsById(rec.layer); if (!l) return null; var ps = wfAllProps(l, true), p = ps[rec.idx]; return p && p.name === rec.name ? p : null; }
// blend: C + max(x,0)(R-C) + max(-x,0)(L-C) + max(y,0)(D-C) + max(-y,0)(U-C), per component; a pose not captured counts as C
function jsBlend(rec, x, y, slider) {
    var P = rec.poses, C = P.Center;
    if (C === undefined) return null;
    var get = function (k) { return P[k] !== undefined ? P[k] : C; };
    var terms = [[Math.max(x, 0), get("Right")], [Math.max(-x, 0), get("Left")]];
    if (!slider) terms.push([Math.max(y, 0), get("Down")], [Math.max(-y, 0), get("Up")]);
    if (!Array.isArray(C)) { var v = Number(C); terms.forEach(function (q) { v += q[0] * (Number(q[1]) - Number(C)); }); return v; }
    return C.map(function (c0, j) { var v = Number(c0); terms.forEach(function (q) { v += q[0] * (Number(q[1][j]) - Number(c0)); }); return v; });
}
function jsXY(g, t) {
    var k = jsById(g.knob), p = k.position.valueAtTime(t);
    var x = wfClamp((Number(p[0]) - g.rest[0]) / g.R, -1, 1), y = g.slider ? 0 : wfClamp((Number(p[1]) - g.rest[1]) / g.R, -1, 1);
    if (!g.slider && ui.get("jsCircle")) { var m = Math.hypot(x, y); if (m > 1) { x /= m; y /= m; } }
    return [x, y];
}
function jsExpr(g, rec, p) {
    var C = rec.poses.Center, get = function (k) { return rec.poses[k] !== undefined ? rec.poses[k] : C; };
    var head = "/*jns*/var k=thisComp.layer(\"" + jsById(g.knob).name.split("\"").join("") + "\").transform.position;" +
               "var x=Math.max(-1,Math.min(1,(k[0]-" + g.rest[0] + ")/" + g.R + "));" +
               (g.slider ? "var y=0;" : "var y=Math.max(-1,Math.min(1,(k[1]-" + g.rest[1] + ")/" + g.R + "));") +
               "var xp=Math.max(x,0),xn=Math.max(-x,0),yp=Math.max(y,0),yn=Math.max(-y,0);";
    var comp = function (j) {
        var c = Array.isArray(C) ? Number(C[j]) : Number(C), v = function (k) { var q = get(k); return Array.isArray(q) ? Number(q[j]) : Number(q); };
        var s = String(c) + "+xp*(" + (v("Right") - c) + ")+xn*(" + (v("Left") - c) + ")";
        if (!g.slider) s += "+yp*(" + (v("Down") - c) + ")+yn*(" + (v("Up") - c) + ")";
        return s;
    };
    if (!Array.isArray(C)) return head + comp(0);
    return head + "[" + C.map(function (_, j) { return comp(j); }).join(",") + "]";
}
function jsConnect() {
    var cur = jsCur();
    if (!cur) { wfMsg("Create or pick a controller first"); return; }
    var g = cur.g;
    if (!g.done.Center) { wfMsg("Capture the Center pose first"); return; }
    if (!jsById(g.knob)) { wfMsg("The controller layer is gone"); return; }
    var how = Number(ui.get("jsHow")), live = 0, baked = 0, err = "";
    var c = wfComp(), knob = jsById(g.knob), a, b, kn = wfKeys(knob.position);
    if (kn >= 1) { a = knob.position.keyTime(1); b = knob.position.keyTime(kn); } else { a = c.time; b = c.time; }
    var step = Math.max(1, Number(ui.get("jsStep"))) * wfFrame();
    g.props.forEach(function (rec) {
        var p = jsProp(rec);
        if (!p) return;
        if (how === 0) {
            var e = anTryExpr(p, jsExpr(g, rec, p));
            if (!e) { live++; return; }
            err = e;
        }
        if (kn < 1) { var xy = jsXY(g, c.time), v = jsBlend(rec, xy[0], xy[1], g.slider); if (v !== null) { if (wfKeys(p) === 0) p.setValue(v); else p.setValueAtTime(c.time, v); } baked++; return; }
        var list = [];
        for (var t = a; t <= b + 1e-6; t += step) { var q = jsXY(g, t), vv = jsBlend(rec, q[0], q[1], g.slider); if (vv !== null) list.push({t: t, v: vv}); }
        anWriteDense(p, list, true);
        baked++;
    });
    wfMsg((live ? live + " live" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked" : "") + " propert(ies) driven by " + g.name + (err ? " (expressions refused: " + err + ")" : "") +
          (baked && kn < 1 ? " (controller has no keys: set at the playhead)" : ""));
}
function jsPreview() {
    var cur = jsCur(); if (!cur) return;
    var xy = [Number(ui.get("jsTestX")) / 100, Number(ui.get("jsTestY")) / 100], n = 0;
    var k = jsById(cur.g.knob), t = wfComp().time;
    if (k) { var pos = [cur.g.rest[0] + xy[0] * cur.g.R, cur.g.rest[1] + (cur.g.slider ? 0 : xy[1]) * cur.g.R]; if (wfKeys(k.position)) k.position.setValueAtTime(t, pos); else wfSet(k.position, pos); }
    cur.g.props.forEach(function (rec) {
        var p = jsProp(rec); if (!p) return;
        var e = ""; try { e = String(p.expression || ""); } catch (er) { e = ""; }
        if (e.indexOf("/*jns*/") === 0) return;
        var v = jsBlend(rec, xy[0], xy[1], cur.g.slider); if (v === null) return;
        if (wfKeys(p) === 0) p.setValue(v); else p.setValueAtTime(t, v);
        n++;
    });
    wfMsg("Controller at " + Math.round(xy[0] * 100) + ", " + Math.round(xy[1] * 100) + (n ? " (" + n + " propert(ies) set)" : ""));
}
function jsReset() { var cur = jsCur(); if (!cur) return; ui.set("jsTestX", 0); ui.set("jsTestY", 0); jsPreview(); }
function jsDisconnect() {
    var cur = jsCur(), n = 0; if (!cur) return;
    cur.g.props.forEach(function (rec) { var p = jsProp(rec); if (!p) return; var e = ""; try { e = String(p.expression || ""); } catch (er) { e = ""; } if (e.indexOf("/*jns*/") === 0) { p.expression = ""; n++; } });
    wfMsg(n ? "Removed " + n + " live connection(s)" : "No live connections (baked keys stay)");
}
function jsDelete() {
    var cur = jsCur(); if (!cur) { wfMsg("Pick a controller"); return; }
    jsDisconnect();
    if (ui.get("jsDelLayers")) { var k = jsById(cur.g.knob), f = cur.g.frame ? jsById(cur.g.frame) : null; if (k && cur.g.frame) k.remove(); if (f) f.remove(); }
    delete cur.all[cur.id]; storage.set("js.rigs", cur.all); jsRefresh(); wfMsg("Controller removed");
}
"""


def joysticks():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, SL, RU, T = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "SL", "RU", "T"))
    ctl = SEC("jsTabC", "Controller",
              ROW("jsR1", T("jsName", "Name", "Head Turn", "name"), RU("jsRadius", "Range", 120, "px", 1, min=10)),
              ROW("jsR2", BT("jsJoyB", "Create Joystick", "jsJoy", "primary"), BT("jsSlB", "Create Slider", "jsSlider")),
              ROW("jsR3", BT("jsUseB", "Use Selected Layer", "jsUseSelected"), TG("jsAsSlider", "As Slider", False)),
              L("jsRigList", "Controllers", "jsPick"), LB("jsInfo", ""),
              ROW("jsR4", TG("jsDelLayers", "Delete Its Layers", True), BT("jsDelB", "Delete Controller", "jsDelete", "danger")))
    poses = SEC("jsTabP", "Poses",
                LB("jsPHelp", "Select the layers to drive, pose them, and capture each extreme. Center first."),
                CH("jsProps", "Capture", ["Transform + Effects", "Transform Only", "Effects Only"], 0),
                ROW("jsR5", BT("jsCB", "Center", "jsCapC", "primary")),
                ROW("jsR6", BT("jsLB", "Left", "jsCapL"), BT("jsRB", "Right", "jsCapR")),
                ROW("jsR7", BT("jsUB", "Up", "jsCapU"), BT("jsDB", "Down", "jsCapD")))
    drive = SEC("jsTabD", "Drive",
                CH("jsHow", "Method", ["Live Expressions (fall back to keys)", "Bake From Controller Keys"], 0),
                ROW("jsR8", RU("jsStep", "Bake Key Every", 1, "f", 1, min=1), TG("jsCircle", "Circular Range", True)),
                ROW("jsR9", BT("jsConB", "Connect", "jsConnect", "primary"), BT("jsDisB", "Disconnect", "jsDisconnect")),
                SEC("jsTest", "Test",
                    ROW("jsR10", SL("jsTestX", "X", -100, 100, 0, 1, "%", onChange="jsPreview"),
                        SL("jsTestY", "Y", -100, 100, 0, 1, "%", onChange="jsPreview")),
                    BT("jsResB", "Center", "jsReset")))
    panels = [{"id": "jsMain", "title": "Joysticks 'n Sliders", "icon": "sliders", "placement": ["editor.panel"], "onOpen": "jsRefresh",
               "controls": [c["TABS"]("jsTabs", ctl, poses, drive)]}]
    return panel_fx("joysticks-n-sliders", "Joysticks 'n Sliders", "Joysticks 'n Sliders",
                    "Pose-to-pose rigging: a joystick or slider controller (or any layer) drives any number of"
                    " properties on any layers by blending five captured extremes (center, left, right, up, down),"
                    " live through expressions or baked from the controller's keys, with a test pad.",
                    WF_JS + AN_JS + JS_JS, panels, std_actions("js", "Joysticks 'n Sliders", "jsMain", "sliders"))


EFFECTS.append(joysticks())
