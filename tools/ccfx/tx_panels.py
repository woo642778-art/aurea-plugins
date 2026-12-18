"""Text tool panels: ExpressCode (expression library and editor for any property on many layers, user library,
bake and clean up), Textlab Pro (safe zones for six aspect ratios, case conversion, quick fixes,
fit to comp, in / out animations, per character colour), TextExploder (splits a text layer into characters,
words, lines or custom pieces at their exact rendered positions), Type (counters, typewriter, decode, clocks and
decorations), and the panels of the text animators TextEvo 2, TextFlex and Text Animator Suite (presets, layer
based timing, inverted or mirrored out, custom presets, random generator).

The scripts can read and write a text layer's source text, font size and colour, but not its font, tracking or
text animators, so per character animation lives in the GPU effects of tx_text and these panels drive them.
"""
import json
from ws_common import WF_JS, controls
from an_panels import AN_JS, panel_fx, std_actions
from tx_text import TE_PRESETS, TF_PRESETS, TS_PRESETS, TA_DEFAULTS, EFFECTS as TX_FX

EFFECTS = []
TX = "community.txfx."


def _defaults(slug):
    for e in TX_FX:
        if e["slug"] == slug:
            return {p["id"]: p.get("default", 0) for p in e["params"] if p.get("type") != "layerImage"}
    raise KeyError(slug)


# ================================================================================================= shared text JS
TX_JS = r"""
// ---- text tools shared ----
function txFx(l, key, add) {
    var fs = bxEffects(l);
    for (var i = 0; i < fs.length; i++) { var m = ""; try { m = String(fs[i].matchName || ""); } catch (err) { m = ""; } if (m === key) return fs[i]; }
    return add ? l.addEffect(key) : null;
}
function txP(f, id) { var p = null; try { p = f.property(id); } catch (err) { p = null; } return p; }
function txSet(f, id, v) {
    var p = txP(f, id);
    if (!p) return false;
    try { if (wfKeys(p) > 0) p.setValueAtTime(wfComp().time, v); else p.setValue(v); return true; } catch (err) { return false; }
}
function txClearSet(f, id, v) {
    var p = txP(f, id);
    if (!p) return false;
    try { while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); p.setValue(v); return true; } catch (err) { return false; }
}
function txGet(f, id, d) { var p = txP(f, id); if (!p) return d; try { return p.value; } catch (err) { return d; } }
function txLT(l, t) { return t - (Number(l.startTime) || 0); }
function txIsText(l) { return l.type === "text"; }
function txTextScope(all) {
    var ls = all ? wfLayers() : (wfComp().selectedLayers || []).slice();
    ls = ls.filter(txIsText);
    if (!ls.length) throw new Error(all ? "This composition has no text layers." : "Select a text layer first.");
    return ls;
}
function txText(l, t) { return String(wfDoc(l, t === undefined ? wfComp().time : t).text || ""); }
function txSetText(l, s) { var d = wfDoc(l, wfComp().time); d.text = s; wfSet(l.sourceText, d); }
// number of animation units in a text: 0 characters (no spaces), 1 words, 2 lines
function txUnits(s, by) {
    if (by === 2) return s.split("\n").filter(function (x) { return x.trim().length; }).length;
    if (by === 1) return s.split("\n").join(" ").split(" ").filter(function (x) { return x.length; }).length;
    var n = 0; for (var i = 0; i < s.length; i++) { var ch = s.charAt(i); if (ch !== " " && ch !== "\n" && ch !== "\t") n++; }
    return n;
}
function txEase(p, k, inf, speedIn, speedOut) {
    var v = p.keyValue(k), n = Array.isArray(v) ? (anIsSpatial(p) ? 1 : v.length) : 1, a = [], b = [];
    for (var i = 0; i < n; i++) { a.push(new KeyframeEase(speedIn || 0, inf)); b.push(new KeyframeEase(speedOut || 0, inf)); }
    try { p.setTemporalEaseAtKey(k, a, b); } catch (err) { }
}
function txKeyIdx(p, t) { for (var k = 1; k <= wfKeys(p); k++) if (Math.abs(p.keyTime(k) - t) < WF_EPS) return k; return 0; }
function txCsv(list) { return JSON.stringify(list); }
"""

# ================================================================================================= animator panels
TA_JS = r"""
// ---- __NAME__ panel ----
var __P___KEY = "__KEY__";
var __P___DEF = __DEF__;
var __P___PRE = __PRESETS__;
var __P___PER_UNIT = __PERUNIT__;
function __P__All() { return __P___PRE.map(function (p) { return {name: p.name, set: p.set, user: false}; }).concat(storage.get("__P__.user", []).map(function (p) { return {name: p.name, set: p.set, user: true}; })); }
function __P__Desc(s) {
    var k = Object.keys(s).filter(function (x) { return x !== "outOn" && x !== "outMirror"; }).slice(0, 4);
    return k.map(function (x) { var v = s[x]; return x + " " + (typeof v === "boolean" ? (v ? "on" : "off") : v); }).join(", ");
}
function __P__Init() {
    ui.setItems("__P__List", __P__All().map(function (p, i) { return {id: String(i), label: p.name + (p.user ? "  (custom)" : ""), detail: __P__Desc(p.set)}; }));
    var u = storage.get("__P__.user", []);
    ui.setItems("__P__UserList", u.length ? u.map(function (p, i) { return {id: String(i), label: p.name, detail: __P__Desc(p.set)}; }) : [{id: "none", label: "No custom presets", detail: "Adjust the effect and tap Save From Effect"}]);
    ui.setText("__P__Cur", "Preset: " + ((__P__All()[storage.get("__P__.cur", 0)] || {name: "-"}).name));
}
function __P__Pick(id) {
    if (!id || id === "none") return;
    storage.set("__P__.cur", Number(id));
    ui.setText("__P__Cur", "Preset: " + __P__All()[Number(id)].name);
    if (ui.get("__P__Auto")) __P__Apply();
}
function __P__UserPick(id) { if (id && id !== "none") storage.set("__P__.userSel", Number(id)); }
// writes the preset over the defaults (a preset is a complete look), then the timing
function __P__ApplySet(set, ls) {
    var c = wfComp(), n = 0, stag = Number(ui.get("__P__Stagger")) || 0;
    ls.forEach(function (l, i) {
        var f = txFx(l, __P___KEY, true);
        Object.keys(__P___DEF).forEach(function (k) { txClearSet(f, k, set[k] === undefined ? __P___DEF[k] : set[k]); });
        if (ui.get("__P__UseTiming")) __P__Time(l, f, i * stag);
        n++;
    });
    return n;
}
function __P__Apply() {
    var ls = wfSortByIndex(wfSel(1)), cur = __P__All()[storage.get("__P__.cur", 0)];
    if (!cur) throw new Error("Pick a preset first.");
    var n = __P__ApplySet(cur.set, ls), nt = ls.filter(txIsText).length;
    wfMsg(cur.name + " applied to " + n + " layer(s)" + (nt < n ? " (" + (n - nt) + " not text: units are found from their pixels)" : ""));
}
// timing from the layer (in point / out point) or the playhead; automatic (no keys) or progress keyframes
function __P__Time(l, f, off) {
    var c = wfComp(), st = Number(l.startTime) || 0, src = Number(ui.get("__P__From"));
    var tIn = (src === 1 ? c.time : l.inPoint) + off, tEnd = l.outPoint;
    var dIn = Math.max(Number(ui.get("__P__InDur")), wfFrame()), dOut = Math.max(Number(ui.get("__P__OutDur")), wfFrame());
    var out = !!ui.get("__P__Out"), keyed = Number(ui.get("__P__Method")) === 1;
    if (__P___PER_UNIT) {
        // per unit duration and delay: the whole run lasts unit duration + delay x (units - 1)
        var by = Math.round(Number(txGet(f, "animateBy", 0))), N = Math.max(txUnits(txText(l), by), 1), fps = 1 / wfFrame();
        var ul = Number(txGet(f, "unitLength", 0.5)), ud = Number(txGet(f, "unitDelay", 2));
        var total = ul + ud * (N - 1) / fps;
        if (ui.get("__P__FitDur") && total > 0) { ud = Math.max(0, (dIn - ul) * fps / Math.max(N - 1, 1)); txSet(f, "unitDelay", ud); total = ul + ud * (N - 1) / fps; }
        dIn = total; dOut = total;
    } else txSet(f, "inDuration", dIn);
    if (!__P___PER_UNIT) txSet(f, "outDuration", dOut);
    txSet(f, "outOn", out);
    txSet(f, "outMirror", Number(ui.get("__P__OutStyle")) === 1);
    if (!keyed) {
        txClearSet(f, "timing", 0);
        txClearSet(f, "inStart", tIn - st);
        txClearSet(f, "outStart", tEnd - dOut - st);
        return;
    }
    txClearSet(f, "timing", 1);
    var pin = txP(f, "inProgress"), pout = txP(f, "outProgress");
    [pin, pout].forEach(function (p) { if (p) while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); });
    if (pin) { pin.setValueAtTime(tIn, 0); pin.setValueAtTime(tIn + dIn, 100); }
    if (pout) { pout.setValue(0); if (out) { pout.setValueAtTime(tEnd - dOut, 0); pout.setValueAtTime(tEnd, 100); } }
}
function __P__SetTiming() {
    var ls = wfSortByIndex(wfSel(1)), stag = Number(ui.get("__P__Stagger")) || 0, n = 0;
    ls.forEach(function (l, i) { var f = txFx(l, __P___KEY, false); if (f) { __P__Time(l, f, i * stag); n++; } });
    wfMsg(n ? "Timing set on " + n + " layer(s)" : "No __NAME__ effect on the selection");
}
function __P__Invert() {
    var n = 0;
    wfSel(1).forEach(function (l) { var f = txFx(l, __P___KEY, false); if (!f) return; txSet(f, "outOn", true); txSet(f, "outMirror", Number(ui.get("__P__OutStyle")) === 1); n++; });
    ui.set("__P__Out", true);
    wfMsg(n ? "Out animation on " + n + " layer(s)" : "No __NAME__ effect on the selection");
}
function __P__FromEffect() {
    var l = wfSel(1)[0], f = txFx(l, __P___KEY, false);
    if (!f) throw new Error("The selected layer has no __NAME__ effect.");
    var s = {};
    Object.keys(__P___DEF).forEach(function (k) {
        if (k === "inStart" || k === "outStart" || k === "timing" || k === "inProgress" || k === "outProgress") return;
        var v = txGet(f, k, __P___DEF[k]);
        if (JSON.stringify(v) !== JSON.stringify(__P___DEF[k])) s[k] = v;
    });
    return s;
}
function __P__Save() {
    var name = String(ui.get("__P__Name") || "").trim() || ("Custom " + (storage.get("__P__.user", []).length + 1));
    var u = storage.get("__P__.user", []);
    u.push({name: name, set: __P__FromEffect()});
    storage.set("__P__.user", u);
    __P__Init();
    wfMsg("Saved " + name);
}
function __P__Delete() {
    var u = storage.get("__P__.user", []), i = storage.get("__P__.userSel", -1);
    if (i < 0 || i >= u.length) throw new Error("Pick a custom preset in the list first.");
    var nm = u[i].name; u.splice(i, 1); storage.set("__P__.user", u); storage.set("__P__.userSel", -1); storage.set("__P__.cur", 0);
    __P__Init(); wfMsg("Deleted " + nm);
}
function __P__Export() { clipboard.writeText(JSON.stringify({tool: "__NAME__", presets: storage.get("__P__.user", [])})); wfMsg("Custom presets copied to the clipboard"); }
function __P__Import() {
    var o = null;
    try { o = JSON.parse(String(clipboard.readText() || "")); } catch (err) { throw new Error("The clipboard does not hold exported presets."); }
    var list = o && Array.isArray(o.presets) ? o.presets : null;
    if (!list) throw new Error("The clipboard does not hold exported presets.");
    var u = storage.get("__P__.user", []), n = 0;
    list.forEach(function (p) { if (p && p.name && p.set && typeof p.set === "object") { u.push({name: String(p.name), set: p.set}); n++; } });
    storage.set("__P__.user", u); __P__Init(); wfMsg(n + " preset(s) imported");
}
function __P__Remove() {
    var n = 0;
    wfSel(1).forEach(function (l) { var f = txFx(l, __P___KEY, false); if (f) { try { f.remove(); n++; } catch (err) { } } });
    wfMsg(n + " __NAME__ effect(s) removed");
}
"""

# random animation generator (Text Animator Suite)
TA_GEN_JS = r"""
function tsGenerate(apply) {
    var seed = Number(ui.get("tsSeed")) || 1, r = wfRand(seed * 7919 + 13), k = Number(ui.get("tsAmount")) / 100;
    var pick = function (a) { return a[Math.floor(r() * a.length) % a.length]; };
    var rr = function (a, b) { return a + (b - a) * r(); };
    var s = {animateBy: pick([0, 0, 0, 1, 1, 2]), order: pick([0, 0, 1, 2, 3, 4]), orderSeed: Math.floor(rr(1, 999)), easeIn: pick([1, 2, 3, 4, 5, 7]),
             easeOut: pick([1, 2]), unitDuration: Math.round(rr(15, 70)), opacity: r() < 0.8 ? 0 : 100};
    if (s.easeIn === 7) { s.overshoot = Math.round(rr(30, 90)); s.bounces = Math.round(rr(2, 6)) / 2; }
    var g = 0;
    if (ui.get("tsGenPos")) { if (r() < 0.6) { s.positionY = Math.round(rr(-1, 1) * 220 * k); g++; } if (r() < 0.4) { s.positionX = Math.round(rr(-1, 1) * 260 * k); g++; } }
    if (ui.get("tsGenScale") && r() < 0.5) { s.scale = Math.round(r() < 0.5 ? rr(0, 60) : rr(140, 100 + 400 * k)); g++; }
    if (ui.get("tsGenRot") && r() < 0.45) { s.rotation = Math.round(rr(-1, 1) * 180 * k); g++; }
    if (ui.get("tsGenBlur") && r() < 0.35) { s.blur = Math.round(rr(5, 40) * k); g++; }
    if (ui.get("tsGenRand") && r() < 0.4) { s.randPositionX = Math.round(rr(0, 300) * k); s.randPositionY = Math.round(rr(0, 200) * k); s.randRotation = Math.round(rr(0, 120) * k); g++; }
    if (ui.get("tsGenColor") && r() < 0.3) { s.colorAmount = 100; s.tintColor = pick(["#FF3B6B", "#3BD1FF", "#FFD23B", "#7CFF5B", "#B36BFF"]); }
    if (ui.get("tsGenLoop") && r() < 0.35) { s.waveAmount = 100; s.waveY = Math.round(rr(8, 40) * k); s.waveFrequency = Math.round(rr(5, 20)) / 10; s.opacity = 100; }
    if (!g && s.opacity === 100) s.positionY = Math.round(120 * k);
    storage.set("ts.gen", s);
    ui.setText("tsGenOut", "Generated: " + __P_Desc_ts(s));
    if (apply) { var n = tsApplySet(s, wfSortByIndex(wfSel(1))); wfMsg("Random animation " + seed + " applied to " + n + " layer(s)"); }
    ui.set("tsSeed", seed + 1);
    return s;
}
function __P_Desc_ts(s) { return Object.keys(s).map(function (x) { return x + " " + s[x]; }).join(", "); }
function tsSaveGen() {
    var s = storage.get("ts.gen", null);
    if (!s) throw new Error("Generate an animation first.");
    var u = storage.get("ts.user", []); u.push({name: "Random " + (u.length + 1), set: s}); storage.set("ts.user", u); tsInit();
    wfMsg("Saved as Random " + u.length);
}
"""


def ta_panel(prefix, slug, name, orig, effslug, presets, per_unit, icon, gen=False):
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, RU, T, TABS = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "RU", "T", "TABS"))
    P = prefix
    pre = SEC(P + "TabP", "Presets",
              LB(P + "Cur", "Preset: -"),
              ROW(P + "R1", BT(P + "ApB", "Apply To Selected", P + "Apply", "primary"), TG(P + "Auto", "Apply On Tap", True)),
              L(P + "List", "Presets", P + "Pick"))
    tim = [CH(P + "From", "Start At", ["Layer In Point", "Playhead"], 0),
           ROW(P + "R2", RU(P + "InDur", "In Duration" if not per_unit else "Fit In Into", 1.5, "s", 0.1, min=0.05),
               RU(P + "OutDur", "Out Duration", 1.0, "s", 0.1, min=0.05))]
    if per_unit:
        tim.append(TG(P + "FitDur", "Fit Delay Per Unit Into The In Duration", False))
    tim += [ROW(P + "R3", TG(P + "Out", "Animate Out", False), CH(P + "OutStyle", "Out", ["Inverted (same as in)", "Mirrored"], 0)),
            CH(P + "Method", "Method", ["Automatic (layer time, no keys)", "Progress Keyframes (retime by keys)"], 0),
            ROW(P + "R4", TG(P + "UseTiming", "Set Timing When Applying", True), RU(P + "Stagger", "Stagger Layers", 0, "s", 0.05, min=0)),
            ROW(P + "R5", BT(P + "TmB", "Set Timing", P + "SetTiming"), BT(P + "InvB", "Add Out (Alt click)", P + "Invert"))]
    tim = SEC(P + "TabT", "Timing", *tim)
    cus = SEC(P + "TabC", "Custom",
              T(P + "Name", "Preset Name", "", "name"),
              ROW(P + "R6", BT(P + "SvB", "Save From Effect", P + "Save", "primary"), BT(P + "DlB", "Delete", P + "Delete")),
              L(P + "UserList", "Custom Presets", P + "UserPick"),
              ROW(P + "R7", BT(P + "ExB", "Export", P + "Export"), BT(P + "ImB", "Import", P + "Import"), BT(P + "RmB", "Remove Effect", P + "Remove")))
    tabs = [pre, tim, cus]
    if gen:
        tabs.insert(1, SEC("tsTabG", "Generate",
                           ROW("tsR8", RU("tsSeed", "Seed", 1, "", 1, min=1), RU("tsAmount", "Intensity", 100, "%", 5, min=10, max=300)),
                           ROW("tsR9", TG("tsGenPos", "Position", True), TG("tsGenScale", "Scale", True), TG("tsGenRot", "Rotation", True)),
                           ROW("tsR10", TG("tsGenBlur", "Blur", True), TG("tsGenRand", "Random Per Unit", True), TG("tsGenColor", "Color", False)),
                           TG("tsGenLoop", "Continuous Wave", False),
                           LB("tsGenOut", "Generated: -"),
                           ROW("tsR11", BT("tsGnB", "Generate And Apply", "tsGenApply", "primary"), BT("tsGsB", "Save Last", "tsSaveGen"))))
    panels = [{"id": P + "Main", "title": name, "icon": icon, "placement": ["editor.panel"], "onOpen": P + "Init",
               "controls": [TABS(P + "Tabs", *tabs)]}]
    defs = _defaults(effslug)
    js = (TA_JS.replace("__P__", P).replace("__NAME__", orig).replace("__KEY__", TX + effslug)
          .replace("__DEF__", json.dumps(defs)).replace("__PRESETS__", json.dumps([{"name": n, "set": v} for n, v in presets]))
          .replace("__PERUNIT__", "true" if per_unit else "false"))
    if gen:
        js += TA_GEN_JS + "function tsGenApply() { return tsGenerate(true); }\n"
    return panels, js


def textevo2_panel():
    panels, js = ta_panel("te", "textevo-2-panel", "TextEvo 2", "TextEvo 2", "textevo-2", TE_PRESETS, False, "text")
    return panel_fx("textevo-2-panel", "TextEvo 2 Presets", "TextEvo 2",
                    "TextEvo 2 panel: applies the TextEvo 2 effect with one of 20 presets to the selected layers, sets"
                    " its timing from the layer in / out point or the playhead (automatic by layer time, or as In /"
                    " Out progress keyframes), staggers several layers, adds the out animation inverted (as TextEvo's"
                    " Alt click) or mirrored, and keeps custom presets (save from effect, delete, export, import).",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("te", "TextEvo 2", "teMain", "text"),
                    permissions={"clipboard": True})


def textflex_panel():
    panels, js = ta_panel("tf", "textflex-panel", "TextFlex", "TextFlex", "textflex", TF_PRESETS, True, "text")
    return panel_fx("textflex-panel", "TextFlex Presets", "TextFlex",
                    "TextFlex panel: applies the TextFlex effect (Overshoot or Ease style, per unit duration and"
                    " delay) with 12 presets, timing from the layer or playhead with the delay per unit optionally"
                    " fitted into a total duration, out inverted or mirrored, stagger across layers, custom presets.",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("tf", "TextFlex", "tfMain", "text"),
                    permissions={"clipboard": True})


def tas_panel():
    panels, js = ta_panel("ts", "text-animator-suite-panel", "Text Animator Suite", "Text Animator Suite",
                          "text-animator-suite", TS_PRESETS, False, "sparkles", gen=True)
    return panel_fx("text-animator-suite-panel", "Text Animator Suite Generator", "Text Animator Suite",
                    "Text Animator Suite panel: 12 presets, a random animation generator (seeded, with intensity and"
                    " position, scale, rotation, blur, per unit random, colour and wave switches; every result can be"
                    " saved as a preset), timing from the layer or playhead, out inverted or mirrored, stagger,"
                    " custom presets with export and import.",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("ts", "Text Animator Suite", "tsMain", "sparkles"),
                    permissions={"clipboard": True})


EFFECTS += [textevo2_panel(), textflex_panel(), tas_panel()]

# ================================================================================================= ExpressCode
# name, category, suggested target (index into EC_TARGETS), code, meaning of A B C, defaults
EC_TARGETS = ["Position", "Scale", "Rotation", "Opacity", "Anchor Point", "Source Text", "Effect Property (by name)"]
EC_LIB = [
    ("Wiggle", "Motion", 0, "wiggle({A}, {B})", "A frequency (per s), B amount", (2, 30, 0)),
    ("Wiggle X Only", "Motion", 0, "w = wiggle({A}, {B}); [w[0], value[1]]", "A frequency, B amount", (2, 40, 0)),
    ("Wiggle Y Only", "Motion", 0, "w = wiggle({A}, {B}); [value[0], w[1]]", "A frequency, B amount", (2, 40, 0)),
    ("Smooth Wiggle", "Motion", 0, "wiggle({A}, {B}, 3, 0.5)", "A frequency, B amount (3 octaves)", (1, 50, 0)),
    ("Stepped Wiggle", "Motion", 0, "posterizeTime({C}); wiggle({A}, {B})", "A frequency, B amount, C updates per s", (3, 30, 8)),
    ("Spin", "Motion", 2, "value + time * {A}", "A degrees per second", (90, 0, 0)),
    ("Orbit Around Comp Centre", "Motion", 0, "a = time * {A} * Math.PI / 180; [thisComp.width / 2 + Math.cos(a) * {B}, thisComp.height / 2 + Math.sin(a) * {B}]", "A degrees per second, B radius", (60, 300, 0)),
    ("Pendulum", "Motion", 2, "value + {B} * Math.sin((time - inPoint) * {A} * 2 * Math.PI) * Math.exp(-{C} * (time - inPoint))", "A swings per s, B degrees, C decay", (1, 30, 0.5)),
    ("Pulse", "Motion", 1, "s = 1 + {B} / 100 * Math.sin(time * {A} * 2 * Math.PI); [value[0] * s, value[1] * s]", "A pulses per s, B percent", (1, 10, 0)),
    ("Drift", "Motion", 0, "[value[0] + (time - inPoint) * {A}, value[1] + (time - inPoint) * {B}]", "A px per s in x, B in y", (40, 0, 0)),
    ("Random Jump", "Motion", 0, "seedRandom(Math.floor(time / {A}), true); [value[0] + random(-{B}, {B}), value[1] + random(-{B}, {B})]", "A seconds per jump, B range", (0.5, 60, 0)),
    ("Loop Cycle", "Loop", 0, "loopOut(\"cycle\")", "", (0, 0, 0)),
    ("Loop Ping Pong", "Loop", 0, "loopOut(\"pingpong\")", "", (0, 0, 0)),
    ("Loop Offset", "Loop", 0, "loopOut(\"offset\")", "", (0, 0, 0)),
    ("Loop Continue", "Loop", 0, "loopOut(\"continue\")", "", (0, 0, 0)),
    ("Loop In Cycle", "Loop", 0, "loopIn(\"cycle\")", "", (0, 0, 0)),
    ("Inertial Bounce", "Physics", 0, "n = 0; if (numKeys > 0) { n = nearestKey(time).index; if (key(n).time > time) n--; } if (n == 0) { value } else { t = time - key(n).time; v = velocityAtTime(key(n).time - thisComp.frameDuration / 10); value + v * ({A} / 100) * Math.sin({B} * t * 2 * Math.PI) / Math.exp({C} * t); }", "A amplitude %, B frequency, C decay (after the last key)", (5, 2, 6)),
    ("Bounce Drop", "Physics", 0, "t = time - inPoint; [value[0], value[1] - {B} * Math.abs(Math.cos(t * {A} * Math.PI)) * Math.exp(-{C} * t)]", "A bounces per s, B height, C decay", (1.5, 300, 1.5)),
    ("Squash And Stretch", "Physics", 1, "s = {B} * Math.sin((time - inPoint) * {A} * 2 * Math.PI) * Math.exp(-{C} * (time - inPoint)); [value[0] * (100 + s) / 100, value[1] * (100 - s) / 100]", "A frequency, B percent, C decay", (3, 20, 2)),
    ("Auto Orient To Motion", "Physics", 2, "v = transform.position.velocity; Math.atan2(v[1], v[0]) * 180 / Math.PI + {A}", "A angle offset", (0, 0, 0)),
    ("Fade In And Out", "Time", 3, "Math.min(linear(time, inPoint, inPoint + {A}, 0, 100), linear(time, outPoint - {B}, outPoint, 100, 0))", "A fade in s, B fade out s", (0.5, 0.5, 0)),
    ("Ease Between Values", "Time", 3, "ease(time, inPoint, inPoint + {A}, {B}, {C})", "A seconds, B from, C to", (1, 0, 100)),
    ("Stop Motion", "Time", 0, "posterizeTime({A}); value", "A frames per second", (8, 0, 0)),
    ("Stagger By Layer Index", "Time", 0, "valueAtTime(time - (index - 1) * {A})", "A seconds per layer", (0.1, 0, 0)),
    ("Follow Layer Above (delayed)", "Link", 0, "thisComp.layer(index - 1).transform.position.valueAtTime(time - {A})", "A delay in s", (0.2, 0, 0)),
    ("Look At Layer Above", "Link", 2, "p = thisComp.layer(index - 1).transform.position; q = transform.position; Math.atan2(p[1] - q[1], p[0] - q[0]) * 180 / Math.PI + {A}", "A angle offset", (0, 0, 0)),
    ("Opacity By Distance From Centre", "Link", 3, "d = Math.sqrt(Math.pow(transform.position[0] - thisComp.width / 2, 2) + Math.pow(transform.position[1] - thisComp.height / 2, 2)); linear(d, 0, {A}, 100, {B})", "A distance, B far opacity", (800, 0, 0)),
    ("Counter", "Text", 5, "v = linear(time, inPoint, inPoint + {A}, {B}, {C}); ip = String(Math.round(Math.abs(v))); o = \"\"; for (i = 0; i < ip.length; i++) { if (i > 0 && (ip.length - i) % 3 == 0) o += \",\"; o += ip.charAt(i); } (v < 0 ? \"-\" : \"\") + o", "A seconds, B from, C to (thousands separated)", (2, 0, 1000)),
    ("Countdown mm:ss", "Text", 5, "t = Math.max(0, {A} - (time - inPoint)); m = Math.floor(t / 60); s = Math.floor(t % 60); (m < 10 ? \"0\" : \"\") + m + \":\" + (s < 10 ? \"0\" : \"\") + s", "A start seconds", (90, 0, 0)),
    ("Clock Up hh:mm:ss", "Text", 5, "t = Math.max(0, time - inPoint + {A}); h = Math.floor(t / 3600); m = Math.floor(t / 60) % 60; s = Math.floor(t % 60); (h < 10 ? \"0\" : \"\") + h + \":\" + (m < 10 ? \"0\" : \"\") + m + \":\" + (s < 10 ? \"0\" : \"\") + s", "A start seconds", (0, 0, 0)),
    ("Typewriter", "Text", 5, "n = Math.max(0, Math.floor((time - inPoint) * {A})); txt = String(value); txt.substr(0, n) + ((n < txt.length || Math.floor(time * {B}) % 2 == 0) ? \"|\" : \"\")", "A characters per s, B cursor blinks per s", (15, 2, 0)),
    ("Decode", "Text", 5, "txt = String(value); k = Math.floor(linear(time, inPoint, inPoint + {A}, 0, txt.length)); seedRandom(Math.floor(time * {B}), true); out = txt.substr(0, k); for (i = k; i < txt.length; i++) out += txt.charAt(i) == \" \" ? \" \" : String.fromCharCode(65 + Math.floor(random(26))); out", "A seconds, B scrambles per s", (1.5, 20, 0)),
    ("Layer Name", "Text", 5, "thisLayer.name", "", (0, 0, 0)),
    ("Clamp", "Utility", 3, "clamp(value, {A}, {B})", "A minimum, B maximum", (0, 100, 0)),
    ("Snap To Grid", "Utility", 0, "[Math.round(value[0] / {A}) * {A}, Math.round(value[1] / {A}) * {A}]", "A grid size", (50, 0, 0)),
    ("Random Per Layer", "Utility", 2, "seedRandom(index, true); value + random(-{A}, {A})", "A range", (15, 0, 0)),
    ("Keep Scale Constant (parented)", "Utility", 1, "s = []; ps = parent.transform.scale.value; for (i = 0; i < ps.length; i++) s.push(value[i] * 100 / ps[i]); s", "", (0, 0, 0)),
]
EC_CATS = ["All", "Motion", "Loop", "Physics", "Time", "Link", "Text", "Utility"]

EC_JS = r"""
// ---- ExpressCode ----
var EC_LIB = __LIB__;
var EC_CATS = __CATS__;
var EC_TARGETS = __TARGETS__;
function ecInit() { ecList(); ecUserList(); }
function ecList() {
    var cat = EC_CATS[Number(ui.get("ecCat")) || 0], q = String(ui.get("ecSearch") || "").toLowerCase();
    var items = [];
    EC_LIB.forEach(function (e, i) {
        if (cat !== "All" && e[1] !== cat) return;
        if (q && (e[0] + " " + e[3]).toLowerCase().indexOf(q) < 0) return;
        items.push({id: String(i), label: e[0], detail: e[1] + " - " + EC_TARGETS[e[2]] + (e[4] ? " - " + e[4] : "")});
    });
    ui.setItems("ecLib", items.length ? items : [{id: "none", label: "Nothing found", detail: ""}]);
}
function ecPickLib(id) {
    if (!id || id === "none") return;
    var e = EC_LIB[Number(id)];
    ui.set("ecCode", e[3]); ui.set("ecTarget", e[2]);
    ui.set("ecA", e[5][0]); ui.set("ecB", e[5][1]); ui.set("ecC", e[5][2]);
    ui.setText("ecVars", e[4] ? "Values: " + e[4] : "No values");
    if (ui.get("ecAuto")) ecApply();
}
// {A} {B} {C} take the three value fields
function ecCode() {
    var s = String(ui.get("ecCode") || "");
    ["A", "B", "C"].forEach(function (k) { s = s.split("{" + k + "}").join(String(Number(ui.get("ec" + k)) || 0)); });
    return s.trim();
}
function ecProp(l, tg, name) {
    if (tg === 0) return wfTProp(l, "position");
    if (tg === 1) return wfTProp(l, "scale");
    if (tg === 2) return wfTProp(l, "rotation");
    if (tg === 3) return wfTProp(l, "opacity");
    if (tg === 4) return wfTProp(l, "anchorPoint");
    if (tg === 5) return l.type === "text" ? l.sourceText : null;
    var nm = String(name || "").toLowerCase().trim(), ps = wfEffectProps(l);
    if (!nm) throw new Error("Type the effect property name.");
    for (var i = 0; i < ps.length; i++) { var pn = ""; try { pn = String(ps[i].name || "").toLowerCase(); } catch (err) { pn = ""; } if (pn === nm) return ps[i]; }
    for (var j = 0; j < ps.length; j++) { var pm = ""; try { pm = String(ps[j].name || "").toLowerCase(); } catch (err) { pm = ""; } if (pm.indexOf(nm) >= 0) return ps[j]; }
    return null;
}
function ecApply() {
    var code = ecCode(), tg = Number(ui.get("ecTarget")), ok = 0, miss = 0, errs = [];
    if (!code) throw new Error("Write or pick an expression first.");
    wfSel(1).forEach(function (l) {
        var p = ecProp(l, tg, ui.get("ecFxName"));
        if (!p) { miss++; return; }
        var e = anTryExpr(p, code);
        if (e) errs.push(l.name + ": " + e); else ok++;
    });
    var msg = ok + " layer(s) running the expression" + (miss ? ", " + miss + " without that property" : "") + (errs.length ? ", " + errs.length + " refused" : "");
    ui.setText("ecStatus", errs.length ? "Error: " + errs[0] : msg);
    storage.set("ec.last", code);
    wfMsg(msg);
}
function ecRead() {
    var l = wfSel(1)[0], p = ecProp(l, Number(ui.get("ecTarget")), ui.get("ecFxName"));
    if (!p) throw new Error("The layer has no such property.");
    var e = ""; try { e = String(p.expression || ""); } catch (err) { e = ""; }
    if (!e) { ui.setText("ecStatus", "No expression on " + l.name); return; }
    ui.set("ecCode", e); ui.setText("ecStatus", "Read from " + l.name);
}
function ecRemove() {
    var tg = Number(ui.get("ecTarget")), n = 0;
    wfSel(1).forEach(function (l) { var p = ecProp(l, tg, ui.get("ecFxName")); if (p) { try { if (String(p.expression || "")) { p.expression = ""; n++; } } catch (err) { } } });
    ui.setText("ecStatus", n + " expression(s) removed"); wfMsg(n + " expression(s) removed");
}
function ecExprProps(l) {
    var out = [];
    wfAllProps(l, true).concat(l.type === "text" && l.sourceText ? [l.sourceText] : []).forEach(function (p) {
        var e = ""; try { e = String(p.expression || ""); } catch (err) { e = ""; }
        if (e && out.indexOf(p) < 0) out.push(p);
    });
    return out;
}
function ecFind() {
    var items = [];
    wfLayers().forEach(function (l) { ecExprProps(l).forEach(function (p) { var nm = ""; try { nm = String(p.name || ""); } catch (err) { } items.push({id: String(l.id) + "|" + nm, label: l.name + " > " + nm, detail: String(p.expression).slice(0, 80)}); }); });
    ui.setItems("ecFound", items.length ? items : [{id: "none", label: "No expressions in this composition", detail: ""}]);
    ui.setText("ecStatus", items.length + " expression(s) found");
}
function ecPickFound(id) {
    if (!id || id === "none") return;
    var parts = String(id).split("|"), l = null;
    wfLayers().forEach(function (x) { if (String(x.id) === parts[0]) l = x; });
    if (!l) return;
    wfLayers().forEach(function (x) { try { x.selected = (x === l); } catch (err) { } });
    ecExprProps(l).forEach(function (p) { var nm = ""; try { nm = String(p.name || ""); } catch (err) { } if (nm === parts[1]) ui.set("ecCode", String(p.expression)); });
}
// sample every frame of the layer into keys and drop the expression
function ecBake() {
    var n = 0;
    wfSel(1).forEach(function (l) {
        ecExprProps(l).forEach(function (p) {
            if (p === l.sourceText) return;
            var t0 = Math.max(l.inPoint, 0), t1 = Math.min(l.outPoint, wfComp().duration), list = anSample(p, t0, t1, Number(ui.get("ecStep")) || 1);
            try { p.expression = ""; } catch (err) { return; }
            anWriteDense(p, list, true); n++;
        });
    });
    ui.setText("ecStatus", n + " expression(s) baked to keys"); wfMsg(n + " expression(s) baked to keys");
}
function ecRemoveAll() {
    var n = 0;
    wfSel(1).forEach(function (l) { ecExprProps(l).forEach(function (p) { try { p.expression = ""; n++; } catch (err) { } }); });
    ui.setText("ecStatus", n + " expression(s) removed"); wfMsg(n + " expression(s) removed");
}
function ecUserList() {
    var u = storage.get("ec.user", []);
    ui.setItems("ecUser", u.length ? u.map(function (e, i) { return {id: String(i), label: e.name, detail: EC_TARGETS[e.target] + " - " + e.code.slice(0, 60)}; }) : [{id: "none", label: "My library is empty", detail: "Write an expression and tap Save To My Library"}]);
}
function ecPickUser(id) {
    if (!id || id === "none") return;
    var e = storage.get("ec.user", [])[Number(id)];
    if (!e) return;
    storage.set("ec.userSel", Number(id));
    ui.set("ecCode", e.code); ui.set("ecTarget", e.target); ui.set("ecFxName", e.fx || "");
    ui.setText("ecVars", "My library: " + e.name);
}
function ecSave() {
    var code = String(ui.get("ecCode") || "").trim();
    if (!code) throw new Error("Nothing to save.");
    var u = storage.get("ec.user", []), name = String(ui.get("ecName") || "").trim() || ("Expression " + (u.length + 1));
    u.push({name: name, code: code, target: Number(ui.get("ecTarget")), fx: String(ui.get("ecFxName") || "")});
    storage.set("ec.user", u); ecUserList(); wfMsg("Saved " + name);
}
function ecDelete() {
    var u = storage.get("ec.user", []), i = storage.get("ec.userSel", -1);
    if (i < 0 || i >= u.length) throw new Error("Pick an expression of My Library first.");
    var nm = u[i].name; u.splice(i, 1); storage.set("ec.user", u); storage.set("ec.userSel", -1); ecUserList(); wfMsg("Deleted " + nm);
}
function ecExport() { clipboard.writeText(JSON.stringify({expressCode: 1, library: storage.get("ec.user", [])})); wfMsg("My Library copied to the clipboard"); }
function ecImport() {
    var o = null;
    try { o = JSON.parse(String(clipboard.readText() || "")); } catch (err) { o = null; }
    var u = storage.get("ec.user", []), n = 0;
    if (o && Array.isArray(o.library)) o.library.forEach(function (e) { if (e && e.code) { u.push({name: String(e.name || "Imported"), code: String(e.code), target: Number(e.target) || 0, fx: String(e.fx || "")}); n++; } });
    else {
        var s = String(clipboard.readText() || "").trim();
        if (!s) throw new Error("The clipboard is empty.");
        ui.set("ecCode", s); ui.setText("ecStatus", "Clipboard pasted into the editor"); return;
    }
    storage.set("ec.user", u); ecUserList(); wfMsg(n + " expression(s) imported");
}
function ecCopy() { clipboard.writeText(ecCode()); wfMsg("Expression copied"); }
"""


def expresscode():
    c = controls()
    BT, CH, L, LB, ROW, SEC, TG, RU, T, TABS = (c[k] for k in ("BT", "CH", "L", "LB", "ROW", "SEC", "TG", "RU", "T", "TABS"))
    lib = SEC("ecTabL", "Library",
              ROW("ecR1", CH("ecCat", "Category", EC_CATS, 0, onChange="ecList"), T("ecSearch", "Search", "", "wiggle, loop, text...", onChange="ecList")),
              TG("ecAuto", "Apply On Tap", False),
              L("ecLib", "Expressions", "ecPickLib"))
    ed = SEC("ecTabE", "Editor",
             T("ecCode", "Expression", "", "wiggle(2, 30)"),
             LB("ecVars", "Values: -"),
             ROW("ecR2", RU("ecA", "A", 2, "", 0.1), RU("ecB", "B", 30, "", 1), RU("ecC", "C", 0, "", 0.1)),
             ROW("ecR3", CH("ecTarget", "Property", EC_TARGETS, 0), T("ecFxName", "Effect Property", "", "for Effect Property")),
             ROW("ecR4", BT("ecApB", "Apply To Selected", "ecApply", "primary"), BT("ecRdB", "Read", "ecRead"), BT("ecRmB", "Remove", "ecRemove")),
             ROW("ecR5", BT("ecCpB", "Copy", "ecCopy"), BT("ecImB2", "Paste / Import", "ecImport")),
             LB("ecStatus", "Ready"))
    man = SEC("ecTabM", "Manage",
              ROW("ecR6", T("ecName", "Name", "", "name"), BT("ecSvB", "Save To My Library", "ecSave", "primary")),
              L("ecUser", "My Library", "ecPickUser"),
              ROW("ecR7", BT("ecDlB", "Delete", "ecDelete"), BT("ecExB", "Export", "ecExport")),
              ROW("ecR8", BT("ecFdB", "Find In Comp", "ecFind"), BT("ecBkB", "Bake Selected", "ecBake"), BT("ecRaB", "Remove All", "ecRemoveAll")),
              RU("ecStep", "Bake Key Every", 1, "f", 1, min=1),
              L("ecFound", "Expressions In Comp", "ecPickFound"))
    panels = [{"id": "ecMain", "title": "ExpressCode", "icon": "wand", "placement": ["editor.panel"], "onOpen": "ecInit",
               "controls": [TABS("ecTabs", lib, ed, man)]}]
    js = (EC_JS.replace("__LIB__", json.dumps([list(e) for e in EC_LIB])).replace("__CATS__", json.dumps(EC_CATS))
          .replace("__TARGETS__", json.dumps(EC_TARGETS)))
    return panel_fx("expresscode", "ExpressCode", "ExpressCode",
                    "Expression workspace: a library of 37 expressions (wiggles, spins, orbits, loops, inertial and"
                    " drop bounces, squash and stretch, auto orient, fades, stagger and follow, look at, counters,"
                    " clocks, typewriter, decode, clamp, snap and more) with three value fields, an editor that"
                    " applies to position, scale, rotation, opacity, anchor, source text or any effect property on"
                    " every selected layer and reports each refused expression, read back and remove, a personal"
                    " library with export and import, find every expression in the comp and bake to keys.",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("ec", "ExpressCode", "ecMain", "wand"),
                    permissions={"clipboard": True})


EFFECTS.append(expresscode())

# ================================================================================================= Textlab Pro
TL_RATIOS = [("9:16 (Reels, TikTok, Shorts)", 9 / 16), ("16:9", 16 / 9), ("1:1", 1.0), ("4:5", 4 / 5), ("2:3", 2 / 3),
             ("3:4", 3 / 4)]
# platform margins in % of the frame: top, bottom, left, right (interface overlays of the apps, rounded)
TL_PLATFORMS = [("Custom", None), ("TikTok", (13, 22, 6, 15)), ("Instagram Reels", (12, 20, 6, 12)),
                ("YouTube Shorts", (12, 22, 6, 14)), ("Title Safe (90 %)", (5, 5, 5, 5)), ("Action Safe (93 %)", (3.5, 3.5, 3.5, 3.5))]
TL_ANIMS = ["None", "Fade", "Slide Up", "Slide Down", "Slide Left", "Slide Right", "Scale Up", "Scale Down", "Pop",
            "Rotate In", "Drop And Settle"]

TL_JS = r"""
// ---- Textlab Pro ----
var TL_RATIOS = __RATIOS__;
var TL_PLATFORMS = __PLATFORMS__;
var TL_COLOR_KEY = "__CKEY__";
function tlInit() { ui.setText("tlStatus", "Safe area: " + tlRectText()); }
function tlPlatform() {
    var p = TL_PLATFORMS[Number(ui.get("tlPlat"))];
    if (!p || !p[1]) return;
    ui.set("tlTop", p[1][0]); ui.set("tlBottom", p[1][1]); ui.set("tlLeft", p[1][2]); ui.set("tlRight", p[1][3]);
    ui.setText("tlStatus", "Safe area: " + tlRectText());
}
// safe rectangle in comp px: the ratio's frame centred in the comp, less the margins
function tlRect() {
    var c = wfComp(), r = TL_RATIOS[Number(ui.get("tlRatio"))][1], W = c.width, H = c.height, fw, fh;
    if (W / H > r) { fh = H; fw = H * r; } else { fw = W; fh = W / r; }
    var x0 = (W - fw) / 2, y0 = (H - fh) / 2;
    return {x0: x0 + fw * Number(ui.get("tlLeft")) / 100, x1: x0 + fw * (1 - Number(ui.get("tlRight")) / 100),
            y0: y0 + fh * Number(ui.get("tlTop")) / 100, y1: y0 + fh * (1 - Number(ui.get("tlBottom")) / 100), fx0: x0, fy0: y0, fw: fw, fh: fh};
}
function tlRectText() { try { var r = tlRect(); return Math.round(r.x0) + ", " + Math.round(r.y0) + " to " + Math.round(r.x1) + ", " + Math.round(r.y1); } catch (err) { return "-"; } }
function tlScope() { return txTextScope(Number(ui.get("tlScope")) === 1); }
function tlCheck() {
    var r = tlRect(), bad = [], ok = 0;
    tlScope().forEach(function (l) {
        var b = wfBounds(l, 1);
        var o = {l: Math.max(0, r.x0 - b.x0), r: Math.max(0, b.x1 - r.x1), t: Math.max(0, r.y0 - b.y0), b: Math.max(0, b.y1 - r.y1)};
        if (o.l + o.r + o.t + o.b > 0.5) bad.push(l.name + " (" + ["l", "r", "t", "b"].filter(function (k) { return o[k] > 0.5; }).map(function (k) { return {l: "left", r: "right", t: "top", b: "bottom"}[k] + " " + Math.round(o[k]) + " px"; }).join(", ") + ")");
        else ok++;
    });
    var msg = bad.length ? bad.length + " outside the safe area: " + bad.join("; ") : "All " + ok + " text layer(s) inside the safe area";
    ui.setText("tlStatus", msg); wfMsg(msg);
    return bad.length;
}
function tlFit() {
    var r = tlRect(), n = 0;
    tlScope().forEach(function (l) {
        var b = wfBounds(l, 1), dx = 0, dy = 0;
        if (b.x1 - b.x0 > r.x1 - r.x0 || b.y1 - b.y0 > r.y1 - r.y0) {
            var k = Math.min((r.x1 - r.x0) / Math.max(b.x1 - b.x0, 1), (r.y1 - r.y0) / Math.max(b.y1 - b.y0, 1));
            var d = wfDoc(l, wfComp().time); d.fontSize = Math.max(1, Math.floor((Number(d.fontSize) || Number(l.fontSize) || 72) * k)); wfSet(l.sourceText, d);
            b = wfBounds(l, 1);
        }
        if (b.x0 < r.x0) dx = r.x0 - b.x0; else if (b.x1 > r.x1) dx = r.x1 - b.x1;
        if (b.y0 < r.y0) dy = r.y0 - b.y0; else if (b.y1 > r.y1) dy = r.y1 - b.y1;
        if (dx || dy) { wfMoveBy(l, [dx, dy]); n++; }
    });
    wfMsg(n + " layer(s) moved inside the safe area");
}
function tlGuide() {
    var c = wfComp(), r = tlRect(), name = "Safe Area " + TL_RATIOS[Number(ui.get("tlRatio"))][0].split(" ")[0];
    var g = c.layers.addSolid([0.2, 0.9, 0.5], name + " (guide)", Math.max(2, Math.round(r.x1 - r.x0)), Math.max(2, Math.round(r.y1 - r.y0)));
    try { g.position.setValue([(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2]); } catch (err) { }
    try { g.opacity.setValue(18); } catch (err) { }
    try { g.locked = true; } catch (err) { }
    try { g.moveToBeginning(); } catch (err) { }
    if (r.fw < c.width - 1 || r.fh < c.height - 1) {
        var fr = c.layers.addSolid([0.95, 0.3, 0.3], name + " frame (guide)", Math.round(r.fw), Math.round(r.fh));
        try { fr.position.setValue([r.fx0 + r.fw / 2, r.fy0 + r.fh / 2]); fr.opacity.setValue(10); fr.locked = true; fr.moveToBeginning(); } catch (err) { }
    }
    wfMsg("Guide added: delete or hide it before export");
}
function tlRemoveGuides() {
    var n = 0;
    wfLayers().forEach(function (l) { if (String(l.name).indexOf("(guide)") >= 0) { try { l.locked = false; l.remove(); n++; } catch (err) { } } });
    wfMsg(n + " guide(s) removed");
}
function tlCaseOf(s, m) {
    if (m === 0) return s.toUpperCase();
    if (m === 1) return s.toLowerCase();
    if (m === 2) { var o = "", up = true; for (var i = 0; i < s.length; i++) { var ch = s.charAt(i); o += up ? ch.toUpperCase() : ch.toLowerCase(); up = ch === " " || ch === "\n" || ch === "-" || ch === "\t"; } return o; }
    if (m === 3) { var q = "", st = true; for (var j = 0; j < s.length; j++) { var c2 = s.charAt(j); if (st && c2.toLowerCase() !== c2.toUpperCase()) { q += c2.toUpperCase(); st = false; } else q += c2.toLowerCase(); if (c2 === "." || c2 === "!" || c2 === "?" || c2 === "\n") st = true; } return q; }
    if (m === 4) { var t = ""; for (var k = 0; k < s.length; k++) { var c3 = s.charAt(k); t += c3 === c3.toUpperCase() ? c3.toLowerCase() : c3.toUpperCase(); } return t; }
    if (m === 5) return s.split("\r").join(" ").split("\n").join(" ");
    var w = s.split("\n").map(function (ln) { return ln.split(" ").filter(function (x) { return x.length; }).join(" "); });
    return w.join("\n");
}
function tlCase() {
    var m = Number(ui.get("tlCase")), n = 0;
    tlScope().forEach(function (l) { txSetText(l, tlCaseOf(txText(l), m)); n++; });
    wfMsg(n + " text layer(s) converted");
}
function tlSz(l) { var d = wfDoc(l, wfComp().time); return Number(d.fontSize) || Number(l.fontSize) || 72; }
function tlSetSz(l, v) { var d = wfDoc(l, wfComp().time); d.fontSize = Math.max(1, Math.round(v * 10) / 10); wfSet(l.sourceText, d); }
// scale baked into the font size (the text looks the same, scale goes back to 100 %)
function tlResetScale() {
    var n = 0, skipped = 0;
    tlScope().forEach(function (l) {
        var sc = wfTProp(l, "scale");
        if (!sc || wfKeys(sc) > 0 || String(sc.expression || "")) { skipped++; return; }
        var v = sc.value, k = Math.abs(Number(v[0])) / 100;
        if (Math.abs(Math.abs(Number(v[1])) - Math.abs(Number(v[0]))) > 0.01) { skipped++; return; }
        tlSetSz(l, tlSz(l) * k);
        sc.setValue(v.map(function (x) { return x < 0 ? -100 : 100; }));
        n++;
    });
    wfMsg(n + " layer(s) reset to 100 %" + (skipped ? " (" + skipped + " keyed, driven or non uniform scale left)" : ""));
}
function tlMatchSize() {
    var ls = wfSortByIndex(tlScope());
    if (ls.length < 2) throw new Error("Select two or more text layers (the first sets the size).");
    var s0 = tlSz(ls[0]) * Math.abs(Number(wfTProp(ls[0], "scale").value[0])) / 100;
    ls.slice(1).forEach(function (l) { tlSetSz(l, s0 * 100 / Math.max(Math.abs(Number(wfTProp(l, "scale").value[0])), 0.01)); });
    wfMsg((ls.length - 1) + " layer(s) matched to " + Math.round(s0) + " px");
}
function tlSetSize() { var v = Number(ui.get("tlSize")), n = 0; tlScope().forEach(function (l) { tlSetSz(l, v); n++; }); wfMsg(n + " layer(s) set to " + v + " px"); }
function tlNudgeSize(f) { tlScope().forEach(function (l) { tlSetSz(l, tlSz(l) * f); }); }
function tlBigger() { tlNudgeSize(1.1); }
function tlSmaller() { tlNudgeSize(1 / 1.1); }
// font size so the rendered text spans the comp (or safe area) width; two passes for the non linear glyph metrics
function tlFitWidth() {
    var c = wfComp(), useSafe = !!ui.get("tlFitSafe"), r = useSafe ? tlRect() : {x0: 0, x1: c.width, y0: 0, y1: c.height};
    var m = Number(ui.get("tlFitMargin")) / 100, target = (r.x1 - r.x0) * (1 - 2 * m), n = 0;
    tlScope().forEach(function (l) {
        for (var pass = 0; pass < 2; pass++) {
            var b = wfBounds(l, 1), w = b.x1 - b.x0;
            if (w < 1) break;
            tlSetSz(l, tlSz(l) * target / w);
        }
        var b2 = wfBounds(l, 1);
        wfMoveBy(l, [(r.x0 + r.x1) / 2 - (b2.x0 + b2.x1) / 2, ui.get("tlFitCenterY") ? (r.y0 + r.y1) / 2 - (b2.y0 + b2.y1) / 2 : 0]);
        n++;
    });
    wfMsg(n + " layer(s) fitted to " + Math.round(target) + " px");
}
function tlCenterAnchor() { var n = 0; tlScope().forEach(function (l) { wfSetAnchorFrac(l, 0.5, 0.5, 1, true); n++; }); wfMsg(n + " anchor(s) centred"); }
function tlCenterComp() {
    var c = wfComp(), n = 0;
    tlScope().forEach(function (l) { var b = wfBounds(l, 1); wfMoveBy(l, [c.width / 2 - (b.x0 + b.x1) / 2, c.height / 2 - (b.y0 + b.y1) / 2]); n++; });
    wfMsg(n + " layer(s) centred");
}
// in / out animation as transform keys, remembered per layer so Remove takes exactly these keys away
function tlEaseKeys(p, ts, kind) {
    var inf = kind === 2 ? 0.1 : (kind === 1 ? 75 : 60);
    ts.forEach(function (t, i) {
        var k = txKeyIdx(p, t);
        if (!k) return;
        if (kind === 2) { try { p.setInterpolationTypeAtKey(k, "linear"); } catch (err) { } return; }
        var first = i === 0;
        txEase(p, k, first && kind === 0 ? 15 : inf);
    });
}
function tlAnimOne(l, a, tA, tB, isIn, dist, kind, rec) {
    if (!a) return;
    var c = wfComp(), add = function (p, vals, times) {
        if (!p) return;
        times.forEach(function (t, i) { p.setValueAtTime(t, vals[i]); });
        tlEaseKeys(p, times, kind);
        rec.push({p: p === l.position ? "position" : p === l.scale ? "scale" : p === l.rotation ? "rotation" : "opacity", t: times});
    };
    var pos = wfTProp(l, "position"), sc = wfTProp(l, "scale"), rot = wfTProp(l, "rotation"), op = wfTProp(l, "opacity");
    var P = pos.valueAtTime(isIn ? tB : tA), S = sc.valueAtTime(isIn ? tB : tA), R = Number(rot.valueAtTime(isIn ? tB : tA)), O = Number(op.valueAtTime(isIn ? tB : tA));
    var off = function (dx, dy) { var q = P.slice(); q[0] = Number(q[0]) + dx; q[1] = Number(q[1]) + dy; return q; };
    var sk = function (f) { return S.map(function (x) { return Number(x) * f; }); };
    var pair = function (from, rest) { return isIn ? [from, rest] : [rest, from]; };
    var T2 = [tA, tB];
    if (a === 1) add(op, pair(0, O), T2);
    else if (a >= 2 && a <= 5) { var d = [[0, dist], [0, -dist], [dist, 0], [-dist, 0]][a - 2]; add(pos, pair(off(d[0], d[1]), P), T2); add(op, pair(0, O), T2); }
    else if (a === 6) { add(sc, pair(sk(0), S), T2); }
    else if (a === 7) { add(sc, pair(sk(1.6), S), T2); add(op, pair(0, O), T2); }
    else if (a === 8) {
        var tm = tA + (tB - tA) * 0.65;
        add(sc, isIn ? [sk(0), sk(1.12), S] : [S, sk(1.12), sk(0)], [tA, tm, tB]);
    }
    else if (a === 9) { add(rot, pair(R + (isIn ? -90 : 90), R), T2); add(op, pair(0, O), T2); }
    else if (a === 10) {
        var t1 = tA + (tB - tA) * 0.6, t2 = tA + (tB - tA) * 0.8;
        if (isIn) add(pos, [off(0, -dist), off(0, dist * 0.08), P], [tA, t1, tB]);
        else add(pos, [P, off(0, -dist * 0.08), off(0, dist)], [tA, t2, tB]);
        add(op, pair(0, O), T2);
    }
}
function tlAnimate() {
    var ls = wfSortByIndex(wfSel(1)), dur = Math.max(Number(ui.get("tlDur")), wfFrame()), dist = Number(ui.get("tlDist")), kind = Number(ui.get("tlEase"));
    var stag = Number(ui.get("tlStag")) || 0, aIn = Number(ui.get("tlIn")), aOut = Number(ui.get("tlOutA")), n = 0, store = storage.get("tl.keys", {});
    if (!aIn && !aOut) throw new Error("Pick an In or Out animation.");
    ls.forEach(function (l, i) {
        tlRemoveOne(l, store);
        var rec = [], t0 = wfRound(l.inPoint + i * stag), t1 = wfRound(l.outPoint - (ls.length - 1 - i) * stag);
        tlAnimOne(l, aIn, t0, t0 + dur, true, dist, kind === 3 ? 1 : kind, rec);
        tlAnimOne(l, aOut, t1 - dur, t1 - wfFrame(), false, dist, kind === 3 ? 1 : kind, rec);
        store[String(l.id)] = rec; n++;
    });
    storage.set("tl.keys", store);
    wfMsg("Animated " + n + " layer(s)");
}
function tlRemoveOne(l, store) {
    var rec = store[String(l.id)];
    if (!rec) return 0;
    var n = 0;
    rec.forEach(function (r) {
        var p = wfTProp(l, r.p); if (!p) return;
        var v = null;
        r.t.forEach(function (t) { var k = txKeyIdx(p, t); if (k) { if (v === null) v = p.keyValue(k); p.removeKey(k); n++; } });
    });
    delete store[String(l.id)];
    return n;
}
function tlRemoveAnim() {
    var store = storage.get("tl.keys", {}), n = 0;
    wfSel(1).forEach(function (l) { n += tlRemoveOne(l, store); });
    storage.set("tl.keys", store);
    wfMsg(n + " animation key(s) removed");
}
function tlColor() {
    var n = 0;
    tlScope().forEach(function (l) {
        var f = txFx(l, TL_COLOR_KEY, true);
        txSet(f, "mode", Number(ui.get("tlCMode"))); txSet(f, "unitBy", Number(ui.get("tlCBy")));
        txSet(f, "color1", ui.get("tlC1")); txSet(f, "color2", ui.get("tlC2")); txSet(f, "color3", ui.get("tlC3"));
        txSet(f, "paletteSize", 3); txSet(f, "seed", Number(ui.get("tlCSeed")) || 1);
        n++;
    });
    wfMsg("Textlab Pro Color on " + n + " layer(s)");
}
function tlColorBake() {
    // whole layer colour from the first palette colour (no effect)
    var n = 0, col = ui.get("tlC1");
    tlScope().forEach(function (l) { var d = wfDoc(l, wfComp().time); d.fillColor = col; wfSet(l.sourceText, d); n++; });
    wfMsg(n + " layer(s) filled");
}
"""


def textlab():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, TABS, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "TABS", "CO"))
    scope = CH("tlScope", "Apply To", ["Selected Text Layers", "All Text Layers"], 0)
    safe = SEC("tlTabS", "Safe Zone",
               ROW("tlR1", CH("tlRatio", "Format", [r[0] for r in TL_RATIOS], 0, onChange="tlInit"), CH("tlPlat", "Platform", [p[0] for p in TL_PLATFORMS], 1, onChange="tlPlatform")),
               ROW("tlR2", RU("tlTop", "Top", 13, "%", 0.5, min=0, max=45), RU("tlBottom", "Bottom", 22, "%", 0.5, min=0, max=45)),
               ROW("tlR3", RU("tlLeft", "Left", 6, "%", 0.5, min=0, max=45), RU("tlRight", "Right", 15, "%", 0.5, min=0, max=45)),
               scope,
               ROW("tlR4", BT("tlCkB", "Check", "tlCheck", "primary"), BT("tlFtB", "Move Inside", "tlFit"), BT("tlGdB", "Add Guide", "tlGuide"), BT("tlRgB", "Remove Guides", "tlRemoveGuides")),
               LB("tlStatus", "Safe area: -"))
    txt = SEC("tlTabT", "Text",
              ROW("tlR5", CH("tlCase", "Case", ["UPPER CASE", "lower case", "Title Case", "Sentence case", "tOGGLE cASE", "Remove Line Breaks", "Trim Extra Spaces"], 0),
                  BT("tlCsB", "Convert", "tlCase", "primary")),
              LB("tlQfLb", "Quick fixes work on the Apply To choice of the Safe Zone tab."),
              ROW("tlR6", BT("tlRsB", "Reset Scale (keep look)", "tlResetScale"), BT("tlMsB", "Match Size To First", "tlMatchSize")),
              ROW("tlR7", RU("tlSize", "Font Size", 72, "px", 1, min=1), BT("tlSsB", "Set", "tlSetSize"), BT("tlBgB", "+10 %", "tlBigger"), BT("tlSmB", "-10 %", "tlSmaller")),
              ROW("tlR8", BT("tlFwB", "Fit To Width", "tlFitWidth", "primary"), RU("tlFitMargin", "Margin", 8, "%", 1, min=0, max=40)),
              ROW("tlR9", TG("tlFitSafe", "Fit Into Safe Area", False), TG("tlFitCenterY", "Centre Vertically", False)),
              ROW("tlR10", BT("tlCaB", "Centre Anchor", "tlCenterAnchor"), BT("tlCcB", "Centre In Comp", "tlCenterComp")))
    anim = SEC("tlTabA", "Animate",
               ROW("tlR11", CH("tlIn", "In", TL_ANIMS, 2), CH("tlOutA", "Out", TL_ANIMS, 1)),
               ROW("tlR12", RU("tlDur", "Duration", 0.6, "s", 0.05, min=0.04), RU("tlDist", "Distance", 120, "px", 5)),
               ROW("tlR13", CH("tlEase", "Easing", ["Ease Out", "Ease In Out", "Linear", "Smooth"], 0), RU("tlStag", "Stagger Layers", 0, "s", 0.05, min=0)),
               ROW("tlR14", BT("tlAnB", "Animate", "tlAnimate", "primary"), BT("tlRaB", "Remove Animation", "tlRemoveAnim")))
    col = SEC("tlTabC", "Color",
              ROW("tlR15", CH("tlCMode", "Mode", ["Colorful (palette)", "Gradient", "Alternating", "Random From Palette", "Rainbow"], 0), CH("tlCBy", "Per", ["Character", "Word", "Line"], 0)),
              ROW("tlR16", CO("tlC1", "Color 1", "#FF5F6D"), CO("tlC2", "Color 2", "#FFC371"), CO("tlC3", "Color 3", "#47E5BC")),
              RU("tlCSeed", "Seed", 1, "", 1, min=1),
              ROW("tlR17", BT("tlCoB", "Apply Color Effect", "tlColor", "primary"), BT("tlCfB", "Fill With Color 1", "tlColorBake")))
    panels = [{"id": "tlMain", "title": "Textlab Pro", "icon": "text", "placement": ["editor.panel"], "onOpen": "tlInit",
               "controls": [TABS("tlTabs", safe, txt, anim, col)]}]
    js = (TL_JS.replace("__RATIOS__", json.dumps(TL_RATIOS)).replace("__PLATFORMS__", json.dumps(TL_PLATFORMS))
          .replace("__CKEY__", TX + "textlab-pro-color"))
    return panel_fx("textlab-pro", "Textlab Pro", "Textlab Pro",
                    "Text toolkit: safe zones for 9:16, 16:9, 1:1, 4:5, 2:3 and 3:4 with TikTok, Reels, Shorts, title"
                    " and action safe margins (check every text layer by its rendered pixels, move or shrink it"
                    " inside, add guides), case conversion, reset scale into the font size, match sizes, fit to"
                    " the comp or safe width, centre anchor and position, in / out animations with stagger and exact"
                    " removal, and per character colour through the Textlab Pro Color effect.",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("tl", "Textlab Pro", "tlMain", "text"))


EFFECTS.append(textlab())

# ================================================================================================= TextExploder
TE_JS = r"""
// ---- TextExploder ----
// pieces of one text: [{text, line, start}] (start = index of the first character in its line)
function teSplit(s, mode, delim) {
    var lines = s.split("\r").join("").split("\n"), out = [];
    lines.forEach(function (ln, li) {
        if (mode === 2) { if (ln.trim().length) out.push({text: ln, line: li, start: 0}); return; }
        if (mode === 0) { for (var i = 0; i < ln.length; i++) { var ch = ln.charAt(i); if (ch !== " " && ch !== "\t") out.push({text: ch, line: li, start: i}); } return; }
        var sep = mode === 1 ? " " : (delim || " "), pos = 0;
        ln.split(sep).forEach(function (w) { if (w.trim().length) out.push({text: w, line: li, start: pos}); pos += w.length + sep.length; });
    });
    return out;
}
function teNl(n) { var s = ""; for (var i = 0; i < n; i++) s += "\n"; return s; }
// rendered box of layer l showing text s (comp px), with rotation 0 and scale 100 while measuring
function teBox(l, s) { txSetText(l, s); return wfRenderBox(l, 1024); }
function teExplode() {
    var c = wfComp(), mode = Number(ui.get("teMode")), delim = String(ui.get("teDelim") || ""), est = Number(ui.get("teMeasure")) === 1 || !c.renderFrame;
    var made = [], skipped = 0, src = txTextScope(false), rec = storage.get("te.made", {});
    src.forEach(function (L) {
        var t = c.time, full = txText(L, t), pieces = teSplit(full, mode, delim), lines = full.split("\r").join("").split("\n");
        if (pieces.length < 2) { skipped++; return; }
        var sc = wfTProp(L, "scale"), rot = wfTProp(L, "rotation");
        var S0 = sc.valueAtTime(t), R0 = Number(rot.valueAtTime(t)) || 0;
        var M = L.duplicate();                          // measuring copy: no keys, rotation 0, scale 100
        wfClearTextKeys(M);
        [M.scale, M.rotation].forEach(function (p) { try { while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); p.expression = ""; } catch (err) { } });
        try { M.scale.setValue(S0.map(function () { return 100; })); M.rotation.setValue(0); } catch (err) { }
        var fs = Number(wfDoc(L, t).fontSize) || Number(L.fontSize) || 72, lead = fs * 1.2, cw = fs * 0.56;
        var lineBox = {}, ids = [], base = est ? null : teBox(M, full);
        if (!est && !base) est = true;
        pieces.forEach(function (pc) {
            var dx = 0, dy = 0;
            if (est) {
                dx = pc.start * cw; dy = pc.line * lead;
            } else {
                var ln = lines[pc.line];
                if (!lineBox[pc.line]) lineBox[pc.line] = teBox(M, teNl(pc.line) + ln);
                var lb = lineBox[pc.line], pre = ln.substr(0, pc.start + pc.text.length), prefBox = teBox(M, pre), alone = teBox(M, pc.text);
                if (lb && prefBox && alone) {
                    // the piece ends where the line up to it ends; its own glyph box gives the start
                    var right = lb.x0 + (prefBox.x1 - prefBox.x0);
                    var tx0 = right - (alone.x1 - alone.x0);
                    var line0 = teBox(M, teNl(pc.line) + pc.text);
                    dx = tx0 - alone.x0;
                    dy = line0 ? line0.y0 - alone.y0 : pc.line * lead;
                } else { dx = pc.start * cw; dy = pc.line * lead; }
            }
            var P = L.duplicate();
            wfClearTextKeys(P);
            txSetText(P, pc.text);
            P.name = (ui.get("teNameByText") ? pc.text.slice(0, 24) : L.name + " " + (ids.length + 1));
            // the offset was measured unrotated and unscaled: turn it by the layer's own rotation and scale
            var k = Math.PI / 180, sx = Number(S0[0]) / 100, sy = Number(S0[1]) / 100;
            var lx = dx * sx, ly = dy * sy, ox = lx * Math.cos(R0 * k) - ly * Math.sin(R0 * k), oy = lx * Math.sin(R0 * k) + ly * Math.cos(R0 * k);
            if (L.parent) { var a0 = wfAnchorComp(L, t), q0 = wfCompToParent(L, a0, t), q1 = wfCompToParent(L, [a0[0] + ox, a0[1] + oy], t); ox = q1[0] - q0[0]; oy = q1[1] - q0[1]; }
            wfOffsetProp(P.position, [ox, oy]);
            ids.push(P.id); made.push(P);
        });
        try { M.remove(); } catch (err) { }
        if (ui.get("teNull")) {
            var nl = c.layers.addNull(!!L.threeD);
            nl.name = L.name + " Pieces";
            try { nl.position.setValue(L.position.valueAtTime(t)); } catch (err) { }
            made.forEach(function (p) { if (ids.indexOf(p.id) >= 0) { try { var pp = p.position.valueAtTime(t), np = nl.position.valueAtTime(t); p.parent = nl; p.position.setValue([Number(pp[0]) - Number(np[0]), Number(pp[1]) - Number(np[1])].concat(pp.length > 2 ? [Number(pp[2]) - (Number(np[2]) || 0)] : [])); } catch (err) { } } });
            if (L.parent) { try { nl.parent = L.parent; } catch (err) { } }
            ids.push(nl.id);
        }
        if (!ui.get("teKeep")) { try { L.remove(); } catch (err) { L.enabled = false; } } else L.enabled = false;
        rec[String(L.id)] = ids;
    });
    storage.set("te.made", rec);
    var msg = made.length + " piece layer(s) made" + (est ? " (estimated placement: renderFrame not available)" : "") + (skipped ? ", " + skipped + " layer(s) with a single piece left" : "");
    ui.setText("teStatus", msg); wfMsg(msg);
    return made.length;
}
function teUndo() {
    var rec = storage.get("te.made", {}), n = 0, back = 0;
    Object.keys(rec).forEach(function (sid) {
        rec[sid].forEach(function (id) { wfLayers().forEach(function (l) { if (String(l.id) === String(id)) { try { l.remove(); n++; } catch (err) { } } }); });
        wfLayers().forEach(function (l) { if (String(l.id) === sid) { l.enabled = true; back++; } });
    });
    storage.set("te.made", {});
    var msg = n + " piece layer(s) removed" + (back ? ", " + back + " original(s) shown again" : "");
    ui.setText("teStatus", msg); wfMsg(msg);
}
"""


def textexploder():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, T = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "T"))
    ctr = [CH("teMode", "Split Into", ["Characters", "Words", "Lines", "Custom Delimiter"], 0),
           T("teDelim", "Delimiter", "", "for Custom: e.g. , or |"),
           CH("teMeasure", "Placement", ["Rendered Pixels (exact)", "Estimate (fast)"], 0),
           ROW("teR1", TG("teKeep", "Keep Original (hidden)", True), TG("teNull", "Parent To A Null", False)),
           TG("teNameByText", "Name Layers By Their Text", True),
           ROW("teR2", BT("teExB", "Explode", "teExplode", "primary"), BT("teUnB", "Undo Explode", "teUndo")),
           LB("teStatus", "Point text: each piece keeps the layer's font, size, colour, effects and transform.")]
    panels = [{"id": "teMain", "title": "TextExploder", "icon": "layers", "placement": ["editor.panel"],
               "controls": [SEC("teSec", "TextExploder", *ctr)]}]
    return panel_fx("textexploder", "TextExploder", "TextExploder",
                    "Splits text layers into one layer per character, word, line or custom piece, each placed where"
                    " it was rendered (measured from isolated renders of the line, the line up to the piece and the"
                    " piece alone, so it holds for any justification; rotation, scale and parenting are carried"
                    " over), keeping the font, size, colour, effects and transform; optional parent null, hidden"
                    " original and undo.",
                    WF_JS + AN_JS + TX_JS + TE_JS, panels, std_actions("tx", "TextExploder", "teMain", "layers"))


EFFECTS.append(textexploder())

# ================================================================================================= Type
TY_JS = r"""
// ---- Type ----
var TY_DECO_KEY = "__DKEY__";
function tyEaseName(i) { return ["linear(", "ease(", "easeOut(", "easeIn("][i] || "linear("; }
function tyCounter() {
    var c = wfComp(), from = Number(ui.get("tyFrom")), to = Number(ui.get("tyTo")), dec = Math.max(0, Math.round(Number(ui.get("tyDec")))), dur = Math.max(Number(ui.get("tyDur")), wfFrame());
    var sep = [",", ".", " ", ""][Number(ui.get("tySep"))], dp = [".", ","][Number(ui.get("tyDp"))], pre = String(ui.get("tyPre") || ""), suf = String(ui.get("tySuf") || ""), ease = Number(ui.get("tyEase"));
    var t0 = Number(ui.get("tyAt")) === 0 ? c.time : null, live = Number(ui.get("tyMethod")) === 0, n = 0, baked = 0;
    txTextScope(false).forEach(function (l) {
        var s0 = t0 === null ? l.inPoint : t0;
        if (live) {
            var code = "v = " + tyEaseName(ease) + "time, " + s0 + ", " + (s0 + dur) + ", " + from + ", " + to + "); neg = v < 0; v = Math.abs(v); s = v.toFixed(" + dec + "); p = s.split(\".\"); ip = p[0]; o = \"\"; " +
                       "for (i = 0; i < ip.length; i++) { if (i > 0 && (ip.length - i) % 3 == 0) o += " + JSON.stringify(sep) + "; o += ip.charAt(i); } " +
                       "if (p.length > 1) o += " + JSON.stringify(dp) + " + p[1]; " + JSON.stringify(pre) + " + (neg ? \"-\" : \"\") + o + " + JSON.stringify(suf);
            wfClearTextKeys(l);
            if (!anTryExpr(l.sourceText, "/*typecount*/" + code)) { n++; return; }
        }
        try { l.sourceText.expression = ""; } catch (err) { }
        var sel = (wfComp().selectedLayers || []).slice();
        wfLayers().forEach(function (x) { try { x.selected = (x === l); } catch (err) { } });
        wfCounter({t0: s0, dur: dur, start: from, end: to, decimals: dec, sep: sep, dp: dp, prefix: pre, suffix: suf, ease: [0, 1, 2, 3][ease]});
        wfLayers().forEach(function (x) { try { x.selected = sel.indexOf(x) >= 0; } catch (err) { } });
        baked++;
    });
    wfMsg((n ? n + " live counter(s)" : "") + (n && baked ? ", " : "") + (baked ? baked + " baked counter(s)" : "") + (live && baked ? " (expression refused, baked instead)" : ""));
}
function tyType() {
    var c = wfComp(), t0 = Number(ui.get("tyTAt")) === 0 ? c.time : null, live = Number(ui.get("tyTMethod")) === 0, rate = Math.max(Number(ui.get("tyRate")), 0.1);
    var cur = String(ui.get("tyCursor") || ""), blink = Number(ui.get("tyBlink")), byWord = !!ui.get("tyByWord"), n = 0, baked = 0;
    txTextScope(false).forEach(function (l) {
        var s0 = t0 === null ? l.inPoint : t0;
        if (live) {
            var full = txText(l, s0);
            var code = "/*typewriter*/txt = " + JSON.stringify(full) + "; u = " + (byWord ? "txt.split(\" \")" : "txt.split(\"\")") + "; k = Math.max(0, Math.min(u.length, Math.floor((time - " + s0 + ") * " + rate + "))); " +
                       "out = u.slice(0, k).join(" + (byWord ? "\" \"" : "\"\"") + "); done = k >= u.length; out + ((!done || " + blink + " <= 0 || Math.floor(time * " + Math.max(blink, 0) * 2 + ") % 2 == 0) ? " + JSON.stringify(cur) + " : \"\")";
            wfClearTextKeys(l);
            if (!anTryExpr(l.sourceText, code)) { n++; return; }
        }
        try { l.sourceText.expression = ""; } catch (err) { }
        var sel = (wfComp().selectedLayers || []).slice();
        wfLayers().forEach(function (x) { try { x.selected = (x === l); } catch (err) { } });
        wfTypewriter({t0: s0, rate: rate, byWord: byWord, cursor: cur, blink: blink, blinks: Math.max(0, Math.round(Number(ui.get("tyBlinks"))))});
        wfLayers().forEach(function (x) { try { x.selected = sel.indexOf(x) >= 0; } catch (err) { } });
        baked++;
    });
    wfMsg((n ? n + " live typewriter(s)" : "") + (n && baked ? ", " : "") + (baked ? baked + " baked typewriter(s)" : ""));
}
var TY_SETS = ["ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", "01", "#$%&*+=?@<>/[]{}"];
// decode: characters resolve from left to right through random glyphs, baked as hold keys per frame
function tyDecode() {
    var c = wfComp(), f = wfFrame(), dur = Math.max(Number(ui.get("tyDDur")), f), per = Math.max(1, Math.round(Number(ui.get("tyDScr")))), set = TY_SETS[Number(ui.get("tyDSet"))];
    var n = 0;
    txTextScope(false).forEach(function (l) {
        try { l.sourceText.expression = ""; } catch (err) { }
        var s0 = Number(ui.get("tyDAt")) === 0 ? c.time : l.inPoint, base = wfDoc(l, s0), full = String(base.text || ""), r = wfRand(Number(ui.get("tyDSeed")) || 1);
        wfClearTextKeys(l);
        var steps = Math.max(1, Math.round(dur / f)), lastScr = [];
        for (var i = 0; i <= steps; i += per) {
            var k = Math.floor(full.length * i / steps), s = full.substr(0, k);
            for (var j = k; j < full.length; j++) { var ch = full.charAt(j); s += (ch === " " || ch === "\n") ? ch : set.charAt(Math.floor(r() * set.length)); }
            var d = JSON.parse(JSON.stringify(base)); d.text = s; l.sourceText.setValueAtTime(s0 + i * f, d);
        }
        var dEnd = JSON.parse(JSON.stringify(base)); dEnd.text = full; l.sourceText.setValueAtTime(s0 + (steps + 1) * f, dEnd);
        for (var q = 1; q <= wfKeys(l.sourceText); q++) { try { l.sourceText.setInterpolationTypeAtKey(q, "hold"); } catch (err) { } }
        n++;
    });
    wfMsg("Decode baked on " + n + " layer(s)");
}
function tyClockCode(mode, start, fmt, origin) {
    var core = "t = " + (mode === 0 ? "time - " + origin + " + " + start : start + " - (time - " + origin + ")") + "; t = Math.max(0, t); fps = 1 / thisComp.frameDuration; " +
               "z = function (x, n) { s = String(Math.floor(x)); while (s.length < n) s = \"0\" + s; return s; }; ";
    var outs = ["z(t / 60, 2) + \":\" + z(t % 60, 2)", "z(t / 3600, 2) + \":\" + z((t / 60) % 60, 2) + \":\" + z(t % 60, 2)",
                "z(t / 60, 2) + \":\" + z(t % 60, 2) + \":\" + z((t % 1) * fps, 2)", "z(t, 1) + \".\" + z((t % 1) * 100, 2)"];
    return "/*typeclock*/" + core + outs[fmt];
}
function tyClockStr(t, fmt, fps) {
    var z = function (x, n) { var s = String(Math.floor(x)); while (s.length < n) s = "0" + s; return s; };
    t = Math.max(0, t);
    if (fmt === 0) return z(t / 60, 2) + ":" + z(t % 60, 2);
    if (fmt === 1) return z(t / 3600, 2) + ":" + z((t / 60) % 60, 2) + ":" + z(t % 60, 2);
    if (fmt === 2) return z(t / 60, 2) + ":" + z(t % 60, 2) + ":" + z((t % 1) * fps, 2);
    return z(t, 1) + "." + z((t % 1) * 100, 2);
}
function tyClock() {
    var mode = Number(ui.get("tyCMode")), start = Number(ui.get("tyCStart")), fmt = Number(ui.get("tyCFmt")), live = 0, baked = 0, f = wfFrame();
    txTextScope(false).forEach(function (l) {
        var o = l.inPoint;
        wfClearTextKeys(l);
        if (!anTryExpr(l.sourceText, tyClockCode(mode, start, fmt, o))) { live++; return; }
        // bake: a key whenever the shown text changes, at most 3600 frames
        var base = wfDoc(l, o), last = null, t1 = Math.min(l.outPoint, o + 3600 * f);
        for (var t = o; t <= t1 + 1e-6; t += f) {
            var s = tyClockStr(mode === 0 ? t - o + start : start - (t - o), fmt, 1 / f);
            if (s !== last) { var d = JSON.parse(JSON.stringify(base)); d.text = s; l.sourceText.setValueAtTime(t, d); last = s; }
        }
        for (var q = 1; q <= wfKeys(l.sourceText); q++) { try { l.sourceText.setInterpolationTypeAtKey(q, "hold"); } catch (err) { } }
        baked++;
    });
    wfMsg((live ? live + " live clock(s)" : "") + (live && baked ? ", " : "") + (baked ? baked + " baked clock(s)" : ""));
}
function tyRemove() {
    var n = 0;
    txTextScope(false).forEach(function (l) {
        var e = ""; try { e = String(l.sourceText.expression || ""); } catch (err) { e = ""; }
        if (e) { l.sourceText.expression = ""; n++; }
        if (wfKeys(l.sourceText) > 0) { var d = wfDoc(l, l.outPoint - wfFrame()); wfClearTextKeys(l); l.sourceText.setValue(d); n++; }
    });
    wfMsg(n + " text animation(s) removed (final text kept)");
}
function tyDecorate() {
    var n = 0, c = wfComp();
    wfSel(1).forEach(function (l) {
        var f = txFx(l, TY_DECO_KEY, true);
        txSet(f, "style", Number(ui.get("tyStyle"))); txSet(f, "unitBy", Number(ui.get("tyPer")));
        txSet(f, "decoColor", ui.get("tyDColor"));
        var u = Math.round(Number(ui.get("tyUnit")));
        txSet(f, "fromUnit", u < 0 ? 0 : u); txSet(f, "toUnit", u < 0 ? -1 : u);
        txSet(f, "marker", ui.get("tyMarker") ? 55 : 0);
        txSet(f, "timing", 0); txSet(f, "start", (Number(ui.get("tyDecoAt")) === 0 ? c.time : l.inPoint) - (Number(l.startTime) || 0));
        txSet(f, "duration", Math.max(Number(ui.get("tyDecoDur")), wfFrame()));
        txSet(f, "cursorOn", !!ui.get("tyDecoCursor"));
        n++;
    });
    wfMsg("Type Decorations on " + n + " layer(s)");
}
"""


def type_panel():
    c = controls()
    BT, CH, LB, ROW, SEC, TG, RU, T, TABS, CO = (c[k] for k in ("BT", "CH", "LB", "ROW", "SEC", "TG", "RU", "T", "TABS", "CO"))
    at = ["Playhead", "Layer In Point"]
    cnt = SEC("tyTabN", "Counter",
              ROW("tyR1", RU("tyFrom", "From", 0, "", 1), RU("tyTo", "To", 1000, "", 1), RU("tyDec", "Decimals", 0, "", 1, min=0, max=6)),
              ROW("tyR2", T("tyPre", "Prefix", "", "$"), T("tySuf", "Suffix", "", "%")),
              ROW("tyR3", CH("tySep", "Thousands", [", (1,000)", ". (1.000)", "space (1 000)", "none"], 0), CH("tyDp", "Decimal Point", [".", ","], 0)),
              ROW("tyR4", RU("tyDur", "Duration", 2, "s", 0.1, min=0.04), CH("tyEase", "Easing", ["Linear", "Ease In Out", "Ease Out", "Ease In"], 2)),
              ROW("tyR5", CH("tyAt", "Start", at, 0), CH("tyMethod", "Method", ["Live Expression (bakes if refused)", "Bake Keys"], 0)),
              BT("tyCnB", "Make Counter", "tyCounter", "primary"))
    tw = SEC("tyTabW", "Typewriter",
             ROW("tyR6", RU("tyRate", "Speed", 15, "/s", 1, min=0.1), TG("tyByWord", "By Word", False)),
             ROW("tyR7", T("tyCursor", "Cursor", "|", "| or _"), RU("tyBlink", "Blinks Per Second", 1.5, "", 0.1, min=0), RU("tyBlinks", "Blinks At End (baked)", 4, "", 1, min=0)),
             ROW("tyR8", CH("tyTAt", "Start", at, 0), CH("tyTMethod", "Method", ["Live Expression (bakes if refused)", "Bake Keys"], 0)),
             BT("tyTwB", "Make Typewriter", "tyType", "primary"))
    dec = SEC("tyTabD", "Decode",
              ROW("tyR9", RU("tyDDur", "Duration", 1.5, "s", 0.1, min=0.04), RU("tyDScr", "Change Every", 2, "f", 1, min=1)),
              ROW("tyR10", CH("tyDSet", "Glyphs", ["Letters", "Letters And Digits", "Binary", "Symbols"], 1), RU("tyDSeed", "Seed", 1, "", 1, min=1)),
              CH("tyDAt", "Start", at, 0),
              BT("tyDcB", "Bake Decode", "tyDecode", "primary"))
    clk = SEC("tyTabC", "Clock",
              ROW("tyR11", CH("tyCMode", "Mode", ["Count Up", "Count Down"], 1), RU("tyCStart", "Start At", 60, "s", 1, min=0)),
              CH("tyCFmt", "Format", ["mm:ss", "hh:mm:ss", "mm:ss:ff", "s.cc"], 0),
              ROW("tyR12", BT("tyClB", "Make Clock (from layer in)", "tyClock", "primary"), BT("tyRmB", "Remove Text Animation", "tyRemove")))
    deco = SEC("tyTabH", "Decorate",
               ROW("tyR13", CH("tyStyle", "Decoration", ["Highlight", "Underline", "Strikethrough", "Outline Box"], 0), CH("tyPer", "Per", ["Word", "Line"], 0)),
               ROW("tyR14", CO("tyDColor", "Color", "#FFE14D"), RU("tyUnit", "Only Unit (-1 = all)", -1, "", 1, min=-1), TG("tyMarker", "Marker Look", True)),
               ROW("tyR15", CH("tyDecoAt", "Start", at, 0), RU("tyDecoDur", "Duration", 1.2, "s", 0.1, min=0.04), TG("tyDecoCursor", "Cursor", False)),
               BT("tyDeB", "Add Type Decorations", "tyDecorate", "primary"),
               LB("tyMono", "Monospaced digits need a monospaced font: tracking and per glyph widths are not exposed to scripts."))
    panels = [{"id": "tyMain", "title": "Type", "icon": "text", "placement": ["editor.panel"],
               "controls": [TABS("tyTabs", cnt, tw, dec, clk, deco)]}]
    js = TY_JS.replace("__DKEY__", TX + "type-decorations")
    return panel_fx("type-panel", "Type", "Type",
                    "Type panel: number counters (from, to, decimals, prefix, suffix, thousands and decimal"
                    " separators, easing) as live source text expressions or baked keys, typewriter with cursor and"
                    " blinking, decode through random glyphs, count up or down clocks in four formats, removal that"
                    " keeps the final text, and the Type Decorations effect (highlight, underline, strikethrough,"
                    " box per word or line, one word only, marker look).",
                    WF_JS + AN_JS + TX_JS + js, panels, std_actions("ty", "Type", "tyMain", "text"))


EFFECTS.append(type_panel())
