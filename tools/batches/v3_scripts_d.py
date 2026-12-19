#!/usr/bin/env python3
"""V3 PASS group D: script bundles (41 plugins).

Groups: Cut_n_Pack..., ExpressCode..., Shake_Sauce..., misc_missing.
- Shaders (18, incl. 1 shader3d): original controls stay first/in order;
  v3_ext_common post sections appended (Masking/Color/Detail/Glow/Texture/
  Animation/Alpha/Blend, visible_if gated, neutral defaults) -> 90-160
  params, 14 non-empty presets (enriched with post-section values),
  version 3.0.0. cc-rain/cc-snow already v4 (90/92 params): untouched.
- Panels (21): main UI stays on top; a tailored "Studio" section is
  appended (panel presets save/load/reset/copy-settings + two/three
  wired selection operations per tool, clear errors, status line),
  version 3.0.0, clipboard permission added.
- Writes docs/aep/_frag_scripts_d.json (all 41; third-party/script tools
  have no verified AE matchName -> null, noted).
Idempotent / rerunnable. Does not touch dist/, git or Drive.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import v3_ext_common as v3

GROUPS = [
    "Cut_n_Pack_CuttanaNir_2_Flex_Keystone_Liquids_Motion_Path_Pro",
    "ExpressCode_Karton_Textlab_Pro_Text_Animator_Suite_TextEvo_2",
    "Shake_Sauce_XOscillator_Pro_Camera3D_Toolkit_Pro_Bundle",
    "misc_missing",
]
SKIP_SHADERS = {"cc-rain", "cc-snow"}  # already v4, leave shaders alone

# fx_ aliases: these bundles' final passes use the cc_ helper library,
# while v3_ext_common's post pipeline calls fx_uv/fx_px/fx_hash/fx_blend.
FX_ALIASES = r"""
// ---- V3 fx_ aliases (own maths; final pass uses cc_ helpers) ----
vec2 fx_px(vec2 q_uv) { return q_uv * aurea.region.zw; }
vec2 fx_uv(vec2 q_px) { return q_px / max(aurea.region.zw, vec2(1.0)); }
float fx_hash(vec2 q_p) { return aurea_hash(q_p); }
vec3 fx_blend(vec3 q_base, vec3 q_top, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_base + q_top;
    if (q_m == 2) return q_base * q_top;
    if (q_m == 3) return q_base + q_top - q_base * q_top;
    if (q_m == 4) return mix(2.0*q_base*q_top, 1.0-2.0*(1.0-q_base)*(1.0-q_top), step(0.5,q_base));
    if (q_m == 5) return mix(q_base-(1.0-2.0*q_top)*q_base*(1.0-q_base),
                             q_base+(2.0*q_top-1.0)*(sqrt(max(q_base,0.0))-q_base), step(0.5,q_top));
    if (q_m == 6) return mix(2.0*q_base*q_top, 1.0-2.0*(1.0-q_base)*(1.0-q_top), step(0.5,q_top));
    if (q_m == 7) return min(q_base, q_top);
    if (q_m == 8) return max(q_base, q_top);
    if (q_m == 9) return abs(q_base - q_top);
    return q_top;
}
"""

# slug -> (section, hint, amount label/default/unit, mode label/options,
#          (btnA label, opA), (btnB label, opB), prefix label, extra or None)
# extra (misc panels): (choice label/options, ruler label/default/unit, btnC label, opC)
PANELS = {
 "cutnpack": ("Pack Studio", "Batch-finish cut pieces: stagger, scatter or rename the pack.",
   ("Scatter Amount", 60, "px"), ("Scatter Direction", ["Both Axes", "Horizontal", "Vertical"]),
   ("Stagger Pieces In Time", "stagger"), ("Scatter Pieces (seeded)", "randomize"), "Rename Prefix"),
 "flex": ("Flex Studio", "Finish a flex layout: distribute, centre or stagger the items.",
   ("Spacing", 24, "px"), ("Distribute Axis", ["Horizontal", "Vertical"]),
   ("Distribute Items Evenly", "distribute"), ("Centre Items In Comp", "center"), "Rename Prefix"),
 "gridtrend": ("Grid Studio", "Post-process grid cells: stagger the build or label cells.",
   ("Cell Offset", 40, "px"), ("Label Colour", ["Red", "Yellow", "Green", "Blue", "Purple"]),
   ("Stagger Cells In Time", "stagger"), ("Label Cells By Order", "label"), "Cell Name Prefix"),
 "keyboardfx-typing": ("Typing Studio", "Stage typed lines: stagger, fade or duplicate a line.",
   ("Line Offset Y", 48, "px"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Lines In Time", "stagger"), ("Fade Lines", "fade"), "Line Name Prefix"),
 "keystone": ("Keystone Studio", "Batch keyframe chores: stagger keys' layers, trim or rename.",
   ("Trim Amount", 0.5, "s"), ("Trim Edge", ["Head", "Tail", "Both"]),
   ("Stagger Layers In Time", "stagger"), ("Trim Layers", "trim"), "Rename Prefix"),
 "motion-path-pro": ("Path Studio", "Stage path followers: stagger along time or spread them out.",
   ("Spread", 120, "px"), ("Spread Axis", ["Horizontal", "Vertical"]),
   ("Stagger Followers In Time", "stagger"), ("Spread Followers Evenly", "distribute"), "Follower Prefix"),
 "expresscode": ("Expression Studio", "Batch-apply housekeeping around expressions: rename, label, summarise.",
   ("Label Colour", 3, ""), ("Label Colour Name", ["Red", "Yellow", "Green", "Blue", "Purple"]),
   ("Rename With Prefix + Index", "rename"), ("Label Layers", "label"), "Name Prefix"),
 "text-animator-suite-panel": ("Animator Studio", "Stage generated text layers: stagger, fade, scale-pop.",
   ("Pop Scale", 130, "%"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Text Layers", "stagger"), ("Scale Pop In", "scalePulse"), "Text Layer Prefix"),
 "textevo-2-panel": ("TextEvo Studio", "Stage preset text layers: stagger or fade them in.",
   ("Rise Amount", 60, "px"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Text Layers", "stagger"), ("Fade + Rise In", "fadeRise"), "Text Layer Prefix"),
 "textexploder": ("Exploder Studio", "After exploding: scatter pieces or stagger their timing.",
   ("Scatter Amount", 90, "px"), ("Scatter Direction", ["Both Axes", "Horizontal", "Vertical"]),
   ("Scatter Pieces (seeded)", "randomize"), ("Stagger Pieces In Time", "stagger"), "Piece Prefix"),
 "textflex-panel": ("TextFlex Studio", "Stage flex text: stagger, pop or centre the lines.",
   ("Pop Scale", 125, "%"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Text Layers", "stagger"), ("Scale Pop In", "scalePulse"), "Text Layer Prefix"),
 "textlab-pro": ("Textlab Studio", "Batch text chores: centre, distribute or rename text layers.",
   ("Line Spacing", 64, "px"), ("Distribute Axis", ["Vertical", "Horizontal"]),
   ("Centre Text In Comp", "center"), ("Distribute Lines Evenly", "distribute"), "Text Name Prefix"),
 "type-panel": ("Type Studio", "Stage type layers: stagger counters/clocks or fade them.",
   ("Rise Amount", 40, "px"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Type Layers", "stagger"), ("Fade + Rise In", "fadeRise"), "Type Layer Prefix"),
 "camera3d-toolkit-pro": ("Camera Studio", "Stage 3D layers for the rig: spread in depth order, stagger moves.",
   ("Spread", 160, "px"), ("Spread Axis", ["Horizontal", "Vertical"]),
   ("Spread Layers Evenly", "distribute"), ("Stagger Moves In Time", "stagger"), "Rig Layer Prefix"),
 "shake-sauce-panel": ("Shake Studio", "Prep shake targets: duplicate for impacts, stagger hit layers.",
   ("Impact Offset", 36, "px"), ("Offset Direction", ["Both Axes", "Horizontal", "Vertical"]),
   ("Duplicate For Impact", "duplicate"), ("Stagger Hit Layers", "stagger"), "Impact Prefix"),
 "xoscillator-pro": ("Oscillator Studio", "Stage oscillated layers: stagger phases by time offset.",
   ("Phase Stagger", 3, "frames"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Layers (phase)", "stagger"), ("Fade Layers", "fade"), "Oscillator Prefix"),
 "aftercodecs": ("Render Studio", "Queue housekeeping: slate/summary layer, rename render layers.",
   ("Slate Offset Y", 80, "px"), ("Summary Scope", ["Selected Layers", "All Layers"]),
   ("Rename With Prefix + Index", "rename"), ("Label Render Layers", "label"), "Render Prefix",
   (("Slate Style", ["Full Settings", "Short"]), ("Handles", 12, "frames"), "Add Slate Summary Layer", "summary")),
 "braw-studio": ("RAW Studio", "Batch grade housekeeping: label graded shots, A/B duplicates.",
   ("A/B Offset X", 0, "px"), ("Label Colour Name", ["Red", "Yellow", "Green", "Blue", "Purple"]),
   ("Duplicate For A/B Compare", "duplicate"), ("Label Graded Shots", "label"), "Shot Prefix",
   (("Compare Layout", ["Side By Side", "Stacked"]), ("Compare Gap", 24, "px"), "Add Grade Summary Layer", "summary")),
 "influx": ("Import Studio", "Batch import housekeeping: rename placeholders, label sources.",
   ("Placeholder Offset Y", 60, "px"), ("Label Colour Name", ["Red", "Yellow", "Green", "Blue", "Purple"]),
   ("Rename With Prefix + Index", "rename"), ("Label Imported Layers", "label"), "Import Prefix",
   (("Report Style", ["Full", "Short"]), ("Report Offset", 40, "px"), "Add Import Report Layer", "summary")),
 "mocha-pro": ("Track Studio", "Stage track/insert layers: stagger, centre, summarise the track.",
   ("Insert Offset", 0, "px"), ("Fade Direction", ["Fade In", "Fade Out"]),
   ("Stagger Track Layers", "stagger"), ("Fade Insert In", "fade"), "Track Prefix",
   (("Export Style", ["Full Track Data", "Corners Only"]), ("Summary Offset", 40, "px"), "Add Track Summary Layer", "summary")),
 "plumepack": ("Package Studio", "Pre-pack chores: rename uniquely, label, summarise the package.",
   ("Label Colour", 2, ""), ("Label Colour Name", ["Red", "Yellow", "Green", "Blue", "Purple"]),
   ("Rename With Prefix + Index", "rename"), ("Label Package Layers", "label"), "Package Prefix",
   (("Manifest Style", ["Full Manifest", "Short"]), ("Handles", 12, "frames"), "Add Package Summary Layer", "summary")),
}

JS_LIB = r"""
// ---- V3 Studio tools (group D) ----
var V3_NAME = __NAME__;
var V3_CONTROLS = __CONTROLS__;
var V3_OPA = __OPA__, V3_OPB = __OPB__, V3_OPC = __OPC__;
function v3Status(msg) { try { ui.setText("v3Status", msg); } catch (e) {} }
function v3Guard(label, fn) {
    try {
        try { app.beginUndoGroup(V3_NAME + " " + label); } catch (e0) {}
        var r = fn();
        try { app.endUndoGroup(); } catch (e1) {}
        return r;
    } catch (e) {
        try { app.endUndoGroup(); } catch (e2) {}
        var msg = String(e && e.message ? e.message : e);
        v3Status("Error: " + msg);
        try { ui.alert(V3_NAME + ": " + msg); } catch (e3) {}
    }
}
function v3Comp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first, then try again.");
    return c;
}
function v3AllLayers(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
    return out;
}
function v3Layers(c) {
    var scope = Math.round(Number(ui.get("v3Scope")) || 0);
    var layers = scope === 1 ? v3AllLayers(c) : (c.selectedLayers || []);
    if (!layers.length)
        throw new Error(scope === 1 ? "This composition has no layers yet."
                                    : "Select at least one layer first (or set Scope to All layers).");
    return layers;
}
function v3Settings() {
    var s = {};
    for (var i = 0; i < V3_CONTROLS.length; i++) {
        try { s[V3_CONTROLS[i][0]] = ui.get(V3_CONTROLS[i][0]); } catch (e) {}
    }
    return s;
}
function v3ApplySettings(s) {
    var n = 0;
    for (var i = 0; i < V3_CONTROLS.length; i++) {
        var id = V3_CONTROLS[i][0];
        if (s && s[id] !== undefined) { try { ui.set(id, s[id]); n++; } catch (e) {} }
    }
    return n;
}
function v3PresetName() {
    var name = String(ui.get("v3PresetName") || "").replace(/^\s+|\s+$/g, "");
    if (!name) throw new Error("Type a preset name first.");
    return name;
}
function v3SavePreset() {
    v3Guard("Save Preset", function () {
        var name = v3PresetName(), all = {};
        try { all = storage.get("v3Presets") || {}; } catch (e) {}
        all[name] = v3Settings();
        storage.set("v3Presets", all);
        v3Status("Saved panel preset \"" + name + "\" (" + Object.keys(all).length + " stored).");
    });
}
function v3LoadPreset() {
    v3Guard("Load Preset", function () {
        var name = v3PresetName(), all = {};
        try { all = storage.get("v3Presets") || {}; } catch (e) {}
        if (!all[name]) throw new Error("No saved preset named \"" + name + "\". Save it first, or check the spelling.");
        var n = v3ApplySettings(all[name]);
        v3Status("Loaded preset \"" + name + "\" (" + n + " controls restored).");
    });
}
function v3ResetPanel() {
    v3Guard("Reset Panel", function () {
        var d = {};
        for (var i = 0; i < V3_CONTROLS.length; i++) d[V3_CONTROLS[i][0]] = V3_CONTROLS[i][1];
        var n = v3ApplySettings(d);
        v3Status("Panel reset to defaults (" + n + " controls).");
    });
}
function v3CopySettings() {
    v3Guard("Copy Settings", function () {
        var txt = JSON.stringify({tool: V3_NAME, version: "3.0.0", settings: v3Settings()}, null, 2);
        try { clipboard.writeText(txt); v3Status("Settings copied to clipboard as JSON."); }
        catch (e) { ui.alert(txt); v3Status("Clipboard unavailable; settings shown in a dialog instead."); }
    });
}
function v3Rand(seed) {
    var s = (Math.abs(Math.round(seed)) % 2147483646) + 1;
    return function () { s = (s * 48271) % 2147483647; return s / 2147483647; };
}
function v3Prop(layer, names) {
    for (var i = 0; i < names.length; i++) if (layer[names[i]]) return layer[names[i]];
    return null;
}
function v3SetProp(layer, names, value, t, keyframed) {
    var p = v3Prop(layer, names);
    if (!p) return false;
    try {
        if (keyframed && p.setValueAtTime) p.setValueAtTime(t, value);
        else if (p.setValue) p.setValue(value);
        else return false;
        return true;
    } catch (e) { return false; }
}
function v3Run(op, label) {
    v3Guard(label, function () {
        var c = v3Comp(), layers = v3Layers(c);
        var amount = Number(ui.get("v3Amount")) || 0;
        var dur = Math.max(0.05, Number(ui.get("v3Duration")) || 0.8);
        var staggerF = Number(ui.get("v3Stagger")) || 0;
        var mode = Math.round(Number(ui.get("v3Mode")) || 0);
        var keyframed = !!ui.get("v3Keyframes");
        var prefix = String(ui.get("v3Prefix") || "");
        var fps = c.frameRate || 25, t0 = c.time || 0, done = 0, i, l;
        var rnd = v3Rand(Number(ui.get("v3Seed")) || 1);
        if (op === "summary") {
            var lines = [V3_NAME + " summary", c.name + " " + c.width + "x" + c.height +
                         " @ " + fps + "fps, " + layers.length + " layer(s)"];
            for (i = 0; i < layers.length; i++)
                lines.push((i + 1) + ". " + layers[i].name +
                           "  in " + Number(layers[i].inPoint || 0).toFixed(2) +
                           "s out " + Number(layers[i].outPoint || 0).toFixed(2) + "s");
            lines.push(JSON.stringify(v3Settings()));
            var tl = c.layers.addText(lines.join("\n"));
            tl.name = V3_NAME + " Summary";
            try { tl.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
            v3Status("Summary text layer created (" + layers.length + " layers listed).");
            return;
        }
        for (i = 0; i < layers.length; i++) {
            l = layers[i];
            var t = t0 + i * staggerF / fps, ok = false;
            try {
                if (op === "stagger") {
                    var shift = i * (staggerF || 2) / fps;
                    if (l.startTime !== undefined) { l.startTime = (l.startTime || 0) + shift; ok = true; }
                    else { l.inPoint = (l.inPoint || 0) + shift; l.outPoint = (l.outPoint || 0) + shift; ok = true; }
                } else if (op === "randomize") {
                    var p = v3Prop(l, ["position"]);
                    if (p && p.value) {
                        var dx = (rnd() * 2 - 1) * amount, dy = (rnd() * 2 - 1) * amount;
                        if (mode === 1) dy = 0; if (mode === 2) dx = 0;
                        ok = v3SetProp(l, ["position"], [p.value[0] + dx, p.value[1] + dy], t, keyframed);
                        v3SetProp(l, ["rotation", "rotationZ"], (rnd() * 2 - 1) * 15, t, keyframed);
                    }
                } else if (op === "distribute") {
                    var vertical = (mode === 1);
                    var span = amount * Math.max(0, layers.length - 1);
                    var start = (vertical ? c.height : c.width) / 2 - span / 2 + i * amount;
                    var pp = v3Prop(l, ["position"]);
                    if (pp && pp.value)
                        ok = v3SetProp(l, ["position"],
                            vertical ? [pp.value[0], start] : [start, pp.value[1]], t, keyframed);
                } else if (op === "center") {
                    ok = v3SetProp(l, ["position"], [c.width / 2, c.height / 2], t, keyframed);
                } else if (op === "fade" || op === "fadeRise") {
                    var o = v3Prop(l, ["opacity"]);
                    if (o && o.setValueAtTime) {
                        if (mode === 0) { o.setValueAtTime(t, 0); o.setValueAtTime(t + dur, 100); }
                        else { o.setValueAtTime(t, 100); o.setValueAtTime(t + dur, 0); }
                        ok = true;
                    }
                    if (op === "fadeRise") {
                        var rp = v3Prop(l, ["position"]);
                        if (rp && rp.value && rp.setValueAtTime) {
                            rp.setValueAtTime(t, [rp.value[0], rp.value[1] + amount]);
                            rp.setValueAtTime(t + dur, [rp.value[0], rp.value[1]]);
                        }
                    }
                } else if (op === "scalePulse") {
                    var sc = v3Prop(l, ["scale"]);
                    if (sc && sc.setValueAtTime) {
                        var base = sc.value && sc.value[0] ? sc.value[0] : 100;
                        sc.setValueAtTime(t, [base * amount / 100, base * amount / 100]);
                        sc.setValueAtTime(t + dur, [base, base]);
                        ok = true;
                    }
                } else if (op === "rename") {
                    l.name = (prefix || V3_NAME) + " " + (i + 1); ok = true;
                } else if (op === "label") {
                    l.label = mode + 1; ok = true;
                } else if (op === "duplicate") {
                    var dup = l.duplicate ? l.duplicate() : null;
                    if (dup) {
                        dup.name = (prefix || l.name) + " copy";
                        var dp = v3Prop(dup, ["position"]);
                        if (dp && dp.value) {
                            var ox = mode === 2 ? 0 : amount, oy = mode === 1 ? 0 : amount;
                            v3SetProp(dup, ["position"], [dp.value[0] + ox, dp.value[1] + oy], t, false);
                        }
                        ok = true;
                    }
                } else if (op === "trim") {
                    if (mode === 0 || mode === 2) l.inPoint = (l.inPoint || 0) + amount;
                    if (mode === 1 || mode === 2) l.outPoint = Math.max((l.inPoint || 0) + 0.04, (l.outPoint || 0) - amount);
                    ok = true;
                }
            } catch (e) { ok = false; }
            if (ok) done++;
        }
        if (!done) throw new Error("Nothing changed - the selected layers may be locked, or this operation does not apply to them. Unlock a layer and try again.");
        v3Status(label + ": applied to " + done + " of " + layers.length + " layer(s).");
    });
}
function v3ActionA() { v3Run(V3_OPA, "Studio action A"); }
function v3ActionB() { v3Run(V3_OPB, "Studio action B"); }
function v3ActionC() { v3Run(V3_OPC || "summary", "Studio action C"); }
function v3Summary() { v3Run("summary", "Summary"); }
"""

def walk_controls(items, acc):
    for c in items or []:
        acc.append(c)
        walk_controls(c.get("children"), acc)

def panel_section(slug, spec, value_controls):
    (title, hint, (alabel, adef, aunit), (mlabel, mopts),
     (btn_a, op_a), (btn_b, op_b), prefix_label, *rest) = spec
    extra = rest[0] if rest else None
    def row(cid, kids): return {"id": cid, "type": "row", "children": kids}
    def btn(cid, label, fn, style="secondary"):
        return {"id": cid, "type": "button", "label": label, "onClick": fn, "style": style}
    def ruler(cid, label, default, unit, step=0):
        return {"id": cid, "type": "ruler", "label": label, "default": default, "unit": unit, "step": step}
    kids = [
        {"id": "v3Note", "type": "label", "text": hint},
        row("v3RowPreset", [
            {"id": "v3PresetName", "type": "text", "label": "Panel Preset Name",
             "default": "My Preset", "placeholder": "Preset name", "multiline": False, "maxLength": 200},
            {"id": "v3Scope", "type": "choice", "label": "Scope",
             "options": ["Selected layers", "All layers"], "default": 0}]),
        row("v3RowPresetBtns", [btn("v3SaveBtn", "Save Panel Preset", "v3SavePreset"),
                                btn("v3LoadBtn", "Load Panel Preset", "v3LoadPreset")]),
        row("v3RowPanelBtns", [btn("v3ResetBtn", "Reset Panel", "v3ResetPanel"),
                               btn("v3CopyBtn", "Copy Settings (JSON)", "v3CopySettings")]),
        {"id": "v3Mode", "type": "choice", "label": mlabel, "options": mopts, "default": 0},
        row("v3RowAmt", [ruler("v3Amount", alabel, adef, aunit),
                         ruler("v3Duration", "Duration", 0.8, "s")]),
        row("v3RowStagger", [ruler("v3Stagger", "Stagger", 2, "frames"),
                             ruler("v3Seed", "Random Seed", 1, "", 1)]),
        {"id": "v3Keyframes", "type": "toggle", "label": "Keyframe The Change", "default": True},
        {"id": "v3Prefix", "type": "text", "label": prefix_label, "default": "",
         "placeholder": "Optional prefix", "multiline": False, "maxLength": 200},
        btn("v3BtnA", btn_a, "v3ActionA", "primary"),
        btn("v3BtnB", btn_b, "v3ActionB"),
    ]
    if extra:
        (elabel, eopts), (rlabel, rdef, runit), btn_c, _op_c = extra
        kids += [
            {"id": "v3ExtraMode", "type": "choice", "label": elabel, "options": eopts, "default": 0},
            ruler("v3ExtraAmt", rlabel, rdef, runit),
            btn("v3BtnC", btn_c, "v3ActionC"),
        ]
    kids += [btn("v3SummaryBtn", "Add Summary Layer", "v3Summary"),
             {"id": "v3Status", "type": "label", "text": "Ready."}]
    # register new value controls for preset save/reset
    acc = []
    walk_controls(kids, acc)
    for c in acc:
        if c["type"] in ("choice", "ruler", "slider", "toggle", "text", "color") and "default" in c:
            value_controls.append([c["id"], c["default"]])
    return {"id": "v3Studio", "type": "section", "title": title,
            "collapsed": True, "children": kids}

def do_panel(d, m, slug):
    spec = PANELS[slug]
    js_path = d / m.get("script", "main.js")
    js = js_path.read_text(encoding="utf-8")
    panel = m["ui"]["panels"][0]
    acc = []
    walk_controls(panel["controls"], acc)
    if m.get("version") == "3.0.0" and "V3 Studio tools" in js and \
            any(c["id"] == "v3Studio" for c in acc):
        return len(acc), "already v3"
    assert not any(c["id"] == "v3Studio" for c in acc), slug
    value_controls = [[c["id"], c["default"]] for c in acc
                      if c["type"] in ("choice", "ruler", "slider", "toggle", "text", "color")
                      and "default" in c]
    section = panel_section(slug, spec, value_controls)
    panel["controls"].append(section)  # main UI stays on top
    op_c = spec[7][3] if len(spec) > 7 and spec[7] else None
    lib = (JS_LIB.replace("__NAME__", json.dumps(m["name"]["en"]))
                 .replace("__CONTROLS__", json.dumps(value_controls))
                 .replace("__OPA__", json.dumps(spec[4][1]))
                 .replace("__OPB__", json.dumps(spec[5][1]))
                 .replace("__OPC__", json.dumps(op_c)))
    js_path.write_text(js.rstrip() + "\n" + lib, encoding="utf-8")
    m.setdefault("permissions", {})["clipboard"] = True
    m["version"] = "3.0.0"
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    acc2 = []
    walk_controls(panel["controls"], acc2)
    return len(acc2), "expanded"

def enrich_presets(m):
    """Deterministic post-section values per preset (Default untouched)."""
    ids = {p["id"] for p in m["params"]}
    for i, preset in enumerate(m["presets"]):
        if i == 0:
            continue
        s = preset["set"]
        def put(k, v):
            if k in ids: s[k] = v
        put("v3ShowColor", True); put("v3ShowDetail", True)
        put("v3Vibrance", float((i % 5 - 2) * 8))
        put("v3MidContrast", round(1.0 + (i % 4 - 1) * 0.06, 3))
        put("v3GlowAmt", float((i % 4) * 18))
        put("v3GlowRadius", float(12 + (i % 5) * 10))
        put("v3Sharpen", float((i % 3) * 25))
        put("v3GrainAmt", float((i % 4) * 4))
        put("v3VigAmt", float((i % 5) * 6))
        put("v3Seed", int(i * 7 + 1))

def unit_of(label):
    mm = re.search(r"\(([^)]*)\)\s*$", label or "")
    return mm.group(1) if mm else None

def main():
    frag, report = [], []
    for group in GROUPS:
        for d in sorted((ROOT / "claude-src" / group).iterdir()):
            if not (d / "plugin.json").exists():
                continue
            slug = d.name
            m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
            kind = m["kind"]
            if slug in SKIP_SHADERS:
                report.append((slug, kind, m["version"], len(m["params"]),
                               len(m["presets"]), "left untouched (already v4)"))
            elif kind in ("shader", "shader3d"):
                final = d / m["passes"][-1]["shader"]
                extra = "" if "fx_uv" in final.read_text(encoding="utf-8") else FX_ALIASES
                name, n = v3.transform(d, extra_glsl=extra)
                m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
                enrich_presets(m)
                (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
                assert 90 <= n <= 160, (slug, n)
                assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
                report.append((slug, kind, m["version"], n, len(m["presets"]), "post sections"))
            elif kind == "panel":
                n, note = do_panel(d, m, slug)
                m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
                report.append((slug, kind, m["version"], n, 0, note))
            else:
                raise AssertionError((slug, kind))
            # AEP fragment entry
            if kind in ("shader", "shader3d"):
                params = [{"id": p["id"], "aeMatchName": None, "aeLabel": p["label"],
                           "unit": unit_of(p["label"]), "scale": 1,
                           "extension": p["id"].startswith("v3")}
                          for p in m["params"]]
            else:
                acc = []
                for p in m["ui"]["panels"]:
                    walk_controls(p["controls"], acc)
                params = [{"id": c["id"], "aeMatchName": None,
                           "aeLabel": c.get("label") or c.get("title") or c["type"],
                           "unit": c.get("unit"), "scale": 1,
                           "extension": c["id"].startswith("v3")}
                          for c in acc if c["type"] not in ("row", "tabs", "label")]
            frag.append({
                "pluginId": m["id"], "slug": slug, "bundle": group, "kind": kind,
                "aeMatchName": None, "aeName": m["name"]["en"],
                "matchNameConfidence": "third-party/script counterpart; no verified AE "
                                       "matchName (not a native AE effect) - needs sample AEP verification",
                "params": params})
    assert len(frag) == 41, len(frag)
    out = ROOT / "docs" / "aep" / "_frag_scripts_d.json"
    out.write_text(json.dumps(frag, indent=1), encoding="utf-8")
    for r in report:
        print("%-42s %-9s v%-6s %4d %s" % (r[0], r[1], r[2], r[3],
              ("presets=%d " % r[4] if r[4] else "") + r[5]))
    print("total", len(report), "->", out)

if __name__ == "__main__":
    main()
