#!/usr/bin/env python3
"""V3 PASS group C: script bundles (34 = 26 panels + 8 shaders).

Bundles: Animation_Rigging_Tools_Bundle, Workflow_Utilities_Bundle,
Media_Production_Tools_Bundle under claude-src/.

Shaders: original controls stay first (promo defaults untouched); the
shared V3 post sections from v3_ext_common (Masking/Color/Detail/Glow/
Texture/Animation/Alpha&Blend, visible_if gated, neutral defaults) plus
a per-effect finish section (duotone/posterize/edge ink/letterbox) are
appended and wired around the existing core. Total 126-137 params.
Presets stay 14, non-empty; a few presets now exercise the new sections.

Panels: main action button moved to the top (above tabs) with a Status
button, plus a new tailored section/tab per tool (research: ChronoKeys
ripple/CTI nudge + stagger, KeyFast align/overshoot, Reach Pro
bookmarks/bake, Rapid Reel marker transfer/shift/fades, Swiss Knife
interaction/placeholder/support groups, Dupli-Kit colour/sequence,
Cyclops QC, Overlord push options, etc.; own code, no copying).
Every new button handler is defined in main.js; errors are explicit
(no comp / no selection / nothing to do).

Idempotent: version 3.0.0 + v3 marker ids / JS marker; rerunning is a
no-op. Run after claude_scripts1.py if that is ever regenerated.
Also writes docs/aep/_frag_scripts_c.json.
Run: python3 tools/batches/v3_scripts_c.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from v3_ext_common import v3_params, V3_GLSL  # noqa: E402

BUNDLES = ["Animation_Rigging_Tools_Bundle", "Workflow_Utilities_Bundle",
           "Media_Production_Tools_Bundle"]
VERSION = "3.0.0"
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

# ---------------------------------------------------------------- shaders
def F(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p

def I(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p

def B(i, l, d=False):
    return {"id": i, "type": "bool", "label": l, "default": d}

def C(i, l, d, vis=None):
    p = {"id": i, "type": "color", "label": l, "default": d}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p

SHADER_SECTION = {
    "autosway": "Depth & Wind",
    "jerryflow-2-transform": "Cut Polish",
    "limber": "Ink & Shade",
    "soft-body-2": "Squash Finish",
    "smart-patterns": "Print Finish",
    "motion-bro-transitions": "Transition Polish",
    "theanimescripter": "Cel Finish",
    "uwu2x": "Cel Finish",
}

def extra_params(section):
    s = section + ": "
    return [
        B("xShow", s + "Show Section", False),
        F("xDuotone", s + "Duotone (%)", 0, 0, 100, "xShow"),
        C("xDuoShadow", s + "Duotone Shadow", "#1A2340", "xShow"),
        C("xDuoHigh", s + "Duotone Highlight", "#FFE8C8", "xShow"),
        F("xPoster", s + "Posterize (%)", 0, 0, 100, "xShow"),
        I("xPosterLevels", s + "Posterize Levels", 6, 2, 32, "xShow"),
        F("xEdgeInk", s + "Edge Ink (%)", 0, 0, 100, "xShow"),
        F("xEdgeWidth", s + "Edge Ink Width (px)", 1.5, 0.25, 8, "xShow"),
        C("xEdgeColor", s + "Edge Ink Colour", "#101018", "xShow"),
        F("xLetterbox", s + "Letterbox (%)", 0, 0, 60, "xShow"),
        C("xLetterColor", s + "Letterbox Colour", "#000000", "xShow"),
    ]

EXTRA_GLSL = r"""
// ---- per-effect V3 finish section (own maths, neutral defaults) ----
vec4 v3x_post(vec4 q_premul, vec2 q_uv){
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    if (xDuotone > 0.01) {
        float q_l = clamp(v3_lum(q_c), 0.0, 1.0);
        vec3 q_duo = mix(xDuoShadow.rgb, xDuoHigh.rgb, pow(q_l, 0.85));
        q_c = mix(q_c, q_duo * (0.25 + q_l), xDuotone / 100.0);
    }
    if (xPoster > 0.01) {
        float q_lv = max(float(xPosterLevels), 2.0);
        vec3 q_p = floor(clamp(q_c, 0.0, 1.0) * (q_lv - 1.0) + 0.5) / (q_lv - 1.0);
        q_c = mix(q_c, q_p, xPoster / 100.0);
    }
    if (xEdgeInk > 0.01) {
        vec2 q_e = fx_uv(vec2(max(xEdgeWidth, 0.25)));
        float q_c0 = v3_lum(textureLod(aurea_source, q_uv, 0.0).rgb);
        float q_gx = v3_lum(textureLod(aurea_source, q_uv + vec2(q_e.x, 0.0), 0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb);
        float q_gy = v3_lum(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb);
        float q_edge = clamp(sqrt(q_gx * q_gx + q_gy * q_gy) * 3.0 + abs(q_c0 - q_c0), 0.0, 1.0);
        q_c = mix(q_c, xEdgeColor.rgb, q_edge * xEdgeInk / 100.0 * clamp(q_a + 0.25, 0.0, 1.0));
    }
    if (xLetterbox > 0.01) {
        float q_bar = xLetterbox / 200.0;
        float q_in = step(q_bar, q_uv.y) * step(q_uv.y, 1.0 - q_bar);
        q_c = mix(xLetterColor.rgb, q_c, q_in);
        q_a = max(q_a, 1.0 - q_in);
    }
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
"""

# mild preset enrichment: preset index -> new-section overrides
PRESET_TOUCH = {
    2: {"v3ShowColor": True, "v3Vibrance": 25},
    3: {"v3ShowDetail": True, "v3Sharpen": 35, "v3GlowAmt": 18},
    4: {"xShow": True, "xDuotone": 35},
    5: {"v3ShowAnim": True, "v3GrainAmt": 10, "v3VigAmt": 18},
    6: {"xShow": True, "xPoster": 35, "xPosterLevels": 7},
    8: {"v3ShowColor": True, "v3MidContrast": 1.15, "v3SoftClip": 0.35},
    10: {"xShow": True, "xEdgeInk": 45},
    12: {"v3ShowAlpha": True, "v3BlendMode": 3, "v3Mix": 92},
}

def transform_shader(d):
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m["name"]["en"], len(m["params"]), "skip"
    existing = {p["id"] for p in m["params"]}
    add = [p for p in extra_params(SHADER_SECTION[d.name]) if p["id"] not in existing]
    existing |= {p["id"] for p in add}
    add += v3_params(existing)
    m["params"] = m["params"] + add
    assert 90 <= len(m["params"]) <= 160, (d, len(m["params"]))
    defaults = {p["id"]: p["default"] for p in add
                if p["type"] not in ("layerImage", "curve", "gradient")}
    assert len(m["presets"]) == 14
    for idx, preset in enumerate(m["presets"]):
        for k, v in defaults.items():
            preset["set"].setdefault(k, v)
        if idx in PRESET_TOUCH:
            preset["set"].update(PRESET_TOUCH[idx])
        assert preset["set"], (d, preset["id"])
    m["version"] = VERSION
    assert len(m.get("category", "")) <= 32
    for lang, txt in m["description"].items():
        assert len(txt) <= 512, (d, lang, len(txt))
    final = m["passes"][-1]["shader"]
    glsl = (d / final).read_text(encoding="utf-8")
    glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 v3_core(vec2 \1)", glsl, count=1)
    assert n == 1, d
    # soft-body-2 core uses cc_* helpers only; fx_* helpers must exist for post
    pre = "" if "vec2 fx_uv" in glsl else "\n" + SHARED + "\n"
    glsl += pre + V3_GLSL + EXTRA_GLSL + \
        "\nvec4 aurea_main(vec2 uv){ return v3x_post(v3_post(v3_core(uv), uv), uv); }\n"
    (d / final).write_text(glsl, encoding="utf-8")
    (d / "plugin.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    return m["name"]["en"], len(m["params"]), "done"

# ---------------------------------------------------------------- panels
COMMON_JS = r"""
// ---- V3 group C additions (own code) ----
function v3Num(id, d) { var v = Number(ui.get(id)); return isFinite(v) ? v : d; }
function v3Int(id, d) { return Math.round(v3Num(id, d)); }
function v3Sel(min, what) { return wfSel(min || 1, what); }
function v3Status() {
    var c = wfComp();
    var s = c.selectedLayers || [];
    var names = [];
    for (var i = 0; i < s.length && i < 6; i++) names.push(s[i].name);
    wfMsg((c.name || "Comp") + ": " + c.width + "x" + c.height + ", " +
        (Math.round(c.duration * 100) / 100) + " s, playhead " +
        (Math.round(c.time * 100) / 100) + " s, " + s.length + " selected" +
        (names.length ? " (" + names.join(", ") + (s.length > 6 ? ", ..." : "") + ")" : ". Select layers to work on."));
}
function v3KeyTotal(ls) {
    var n = 0;
    ls.forEach(function (l) { wfAllProps(l, true).forEach(function (p) { n += wfKeys(p); }); });
    return n;
}
function v3ShiftKeys(ls, dt, afterPlayhead) {
    var from = afterPlayhead ? wfComp().time : -1e9, n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) { n += wfShiftKeys(p, from, dt); });
    });
    return n;
}
function v3DeleteKeys(ls, mode) {
    // mode: 0 before playhead, 1 after playhead, 2 all
    var t = wfComp().time, n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var list = wfKeyList(p);
            var keep = list.filter(function (k) {
                if (mode === 2) return false;
                return mode === 0 ? k.t >= t - WF_EPS : k.t <= t + WF_EPS;
            });
            if (keep.length !== list.length) { wfWriteKeys(p, keep); n += list.length - keep.length; }
        });
    });
    return n;
}
function v3Fade(ls, frames, mode) {
    // mode: 0 in, 1 out, 2 both; opacity keys, existing opacity keys kept outside
    var f = wfFrame(), dur = Math.max(1, Math.round(frames)) * f, n = 0;
    ls.forEach(function (l) {
        var p = wfTProp(l, "opacity");
        if (!p) return;
        var cur = Number(wfGet(p));
        if (!isFinite(cur) || cur <= 0) cur = 100;
        if (mode === 0 || mode === 2) {
            p.setValueAtTime(l.inPoint, 0);
            p.setValueAtTime(Math.min(l.outPoint, l.inPoint + dur), cur);
        }
        if (mode === 1 || mode === 2) {
            p.setValueAtTime(Math.max(l.inPoint, l.outPoint - dur), cur);
            p.setValueAtTime(l.outPoint, 0);
        }
        n++;
    });
    return n;
}
function v3SelectWhere(pred, label) {
    var c = wfComp(), n = 0;
    wfLayers(c).forEach(function (l) {
        var yes = false;
        try { yes = !!pred(l); } catch (err) { yes = false; }
        l.selected = yes;
        if (yes) n++;
    });
    if (!n) throw new Error("No " + label + " in this comp.");
    wfMsg("Selected " + n + " " + label + ".");
    return n;
}
function v3Markers() {
    var c = wfComp();
    if (!c.markers) throw new Error("This version does not list comp markers.");
    return c.markers.slice().sort(function (a, b) { return a.time - b.time; });
}
function v3NeedKeys(ls, what) {
    if (v3KeyTotal(ls) === 0)
        throw new Error("No keyframes on the selected layers. Add keys first, then " + what + ".");
}
"""

def choice(i, label, options, default=0):
    return {"id": i, "type": "choice", "label": label, "options": options, "default": default}

def ruler(i, label, default, unit="f", step=1):
    return {"id": i, "type": "ruler", "label": label, "default": default, "unit": unit, "step": step}

def slider(i, label, default, lo, hi, step=1, unit=""):
    return {"id": i, "type": "slider", "label": label, "min": lo, "max": hi,
            "default": default, "step": step, "unit": unit}

def toggle(i, label, default=False):
    return {"id": i, "type": "toggle", "label": label, "default": default}

def text(i, label, default=""):
    return {"id": i, "type": "text", "label": label, "default": default, "placeholder": label}

def btn(i, label, handler, style="secondary"):
    return {"id": i, "type": "button", "label": label, "onClick": handler, "style": style}

PANELS = {}

# ---- Animation / rigging ----
PANELS["chronokeys"] = dict(
    main=("Add Frames", "ckFrames"), title="Ripple & Stagger",
    help="Ripple/CTI nudge and stagger: neighbours move with the change, easing is kept.",
    controls=[ruler("v3CkFrames", "Nudge (frames)", 5),
              choice("v3CkScope", "Stagger Acts On", ["Selected Layers", "All Layers"])],
    buttons=[("Ripple Nudge Right", "v3CkRippleR"), ("Ripple Nudge Left", "v3CkRippleL"),
             ("Extend At Playhead (CTI)", "v3CkCti"), ("Stagger Keys", "v3CkStagger"),
             ("First Keys To Playhead", "v3CkAlign")],
    js=r"""
function v3CkDt() { var n = v3Int("v3CkFrames", 5); if (!n) throw new Error("Set a nudge above zero frames."); return Math.abs(n) * wfFrame(); }
function v3CkRipple(dir) {
    var c = wfComp(), t = c.time, dt = v3CkDt() * dir, moved = 0;
    wfLayers(c).forEach(function (l) {
        if (l.inPoint >= t - WF_EPS) { wfShiftLayer(l, dt); moved++; }
        else if (l.outPoint > t + WF_EPS) { v3ShiftKeys([l], dt, true); l.outPoint = Math.max(l.inPoint + wfFrame(), l.outPoint + dt); moved++; }
    });
    if (dt > 0) c.duration = c.duration + dt;
    if (!moved) throw new Error("Nothing at or after the playhead to ripple. Move the playhead earlier.");
    wfMsg("Ripple " + (dir > 0 ? "+" : "-") + Math.abs(v3Int("v3CkFrames", 5)) + " f: " + moved + " layers moved.");
}
function v3CkRippleR() { v3CkRipple(1); }
function v3CkRippleL() { v3CkRipple(-1); }
function v3CkCti() {
    var c = wfComp(), t = c.time, dt = v3CkDt(), ext = 0, moved = 0;
    wfLayers(c).forEach(function (l) {
        if (l.inPoint >= t - WF_EPS) { wfShiftLayer(l, dt); moved++; }
        else if (l.outPoint > t + WF_EPS) { l.outPoint = l.outPoint + dt; v3ShiftKeys([l], dt, true); ext++; }
    });
    c.duration = c.duration + dt;
    wfMsg("CTI extend: " + ext + " layers extended, " + moved + " nudged right.");
}
function v3CkStagger() {
    var ls = Number(ui.get("v3CkScope")) === 1 ? wfLayers() : v3Sel(2, "at least 2 layers to stagger");
    ls = wfSortByIndex(ls);
    v3NeedKeys(ls, "stagger");
    var step = v3Int("v3CkFrames", 5) * wfFrame();
    ls.forEach(function (l, i) { if (i) v3ShiftKeys([l], step * i, false); });
    wfMsg("Staggered keys on " + ls.length + " layers by " + v3Int("v3CkFrames", 5) + " f each.");
}
function v3CkAlign() {
    var ls = v3Sel(1), t = wfComp().time, n = 0;
    ls.forEach(function (l) {
        var first = null;
        wfAllProps(l, true).forEach(function (p) {
            var list = wfKeyList(p);
            if (list.length) first = first === null ? list[0].t : Math.min(first, list[0].t);
        });
        if (first !== null && Math.abs(first - t) > WF_EPS) { v3ShiftKeys([l], t - first, false); n++; }
    });
    if (!n) throw new Error("No keyframes to align (or first keys are already at the playhead).");
    wfMsg("Aligned first keys of " + n + " layers to the playhead.");
}
""")

PANELS["deekay-tool"] = dict(
    main=("Rig Limb", "dkRig"), title="Character Tools",
    help="Whole-character helpers: control null, mirror, key and clean the rig.",
    controls=[text("v3DkName", "Control Null Name", "Character Control"),
              ruler("v3DkFrames", "Clean Keys After (frames from playhead)", 0)],
    buttons=[("Add Control Null (parent selection)", "v3DkNull"),
             ("Mirror Selection In Comp", "v3DkMirror"),
             ("Key All Transforms", "v3DkKeyAll"),
             ("Delete Keys After Playhead", "v3DkClean")],
    js=r"""
function v3DkNull() {
    var ls = v3Sel(1, "the rig layers to parent");
    var n = wfNullParent();
    n.name = String(ui.get("v3DkName") || "Character Control");
    wfMsg("Control null \"" + n.name + "\" parents " + ls.length + " layers (unparented ones).");
}
function v3DkMirror() {
    var c = wfComp(), ls = v3Sel(1);
    ls.forEach(function (l) {
        var b = wfBounds(l, 0);
        wfMoveBy(l, [c.width - (b.x0 + b.x1), 0]);
        var sc = wfTProp(l, "scale");
        if (sc) { var v = wfGet(sc).slice(); v[0] = -Number(v[0]); wfSet(sc, v); }
    });
    wfMsg("Mirrored " + ls.length + " layers across the comp centre (scale X flipped).");
}
function v3DkKeyAll() { var n = wfKeyAll(true); wfMsg("Keyed " + n + " properties at the playhead."); }
function v3DkClean() {
    var ls = v3Sel(1);
    v3NeedKeys(ls, "clean");
    var keep = wfComp().time;
    wfComp().time = keep + Math.max(0, v3Int("v3DkFrames", 0)) * wfFrame();
    var n = v3DeleteKeys(ls, 1);
    wfComp().time = keep;
    wfMsg("Deleted " + n + " keys after the cut point.");
}
""")

PANELS["flow"] = dict(
    main=("Apply Curve", "flApply"), title="Curve Tools",
    help="Apply the current curve wider, or flatten easing back to linear/hold.",
    controls=[slider("v3FlEase", "Ease Influence (%)", 75, 1, 100),
              choice("v3FlScope", "Keys", ["Every Key Of Selected Layers", "Keys At The Playhead"])],
    buttons=[("Ease Selected Keys", "v3FlEaseKeys"), ("Linear Selected Keys", "v3FlLinear"),
             ("Hold Selected Keys", "v3FlHold"), ("Reverse Key Times", "v3FlReverse")],
    js=r"""
function v3FlScope() { return Number(ui.get("v3FlScope")) === 1 ? 1 : 0; }
function v3FlEaseKeys() {
    var ls = v3Sel(1); v3NeedKeys(ls, "ease");
    var inf = wfClamp(v3Num("v3FlEase", 75), 1, 100);
    var n = wfEaseKeys(v3FlScope(), inf, inf);
    if (!n) throw new Error("No keys in scope. Move the playhead onto a key or widen the scope.");
    wfMsg("Eased " + n + " keys at " + inf + "% influence.");
}
function v3FlLinear() { var ls = v3Sel(1); v3NeedKeys(ls, "set linear"); wfMsg("Linear: " + wfInterp(v3FlScope(), "linear") + " keys."); }
function v3FlHold() { var ls = v3Sel(1); v3NeedKeys(ls, "set hold"); wfMsg("Hold: " + wfInterp(v3FlScope(), "hold") + " keys."); }
function v3FlReverse() { var ls = v3Sel(1); v3NeedKeys(ls, "reverse"); wfMsg("Reversed key times on " + wfReverseKeys() + " properties."); }
""")

PANELS["jerryflow-2"] = dict(
    main=("Apply Transition", "jfApply"), title="Cut Helpers",
    help="Prepare the cut: markers, trims and fades around the transition point.",
    controls=[ruler("v3JfFade", "Fade (frames)", 6),
              text("v3JfMark", "Marker Name", "Cut")],
    buttons=[("Mark Cut At Playhead", "v3JfMark"), ("Fade Selected In + Out", "v3JfFade"),
             ("Trim Selected To Playhead", "v3JfTrim"), ("Go To Next Keyframe", "v3JfNext")],
    js=r"""
function v3JfMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), String(ui.get("v3JfMark") || "Cut"), "#FF5A3C");
    wfMsg("Cut marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
function v3JfFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3JfFade", 6), 2) + " layers in and out."); }
function v3JfTrim() {
    var ls = v3Sel(2, "the outgoing and incoming clips"), t = wfComp().time, n = 0;
    ls.forEach(function (l, i) {
        if (i === 0 && t > l.inPoint) { l.outPoint = t; n++; }
        if (i > 0 && t < l.outPoint) { l.inPoint = t; n++; }
    });
    if (!n) throw new Error("Playhead is outside the clips; nothing trimmed.");
    wfMsg("Trimmed " + n + " clips to the playhead cut.");
}
function v3JfNext() { var t = wfNextKey(1); wfMsg(t === null ? "No later keyframe." : "At " + (Math.round(t * 100) / 100) + " s."); }
""")

PANELS["joysticks-n-sliders"] = dict(
    main=("Create Joystick", "jsJoy"), title="Pose Helpers",
    help="Key the whole pose, return controllers home, clean baked keys.",
    controls=[ruler("v3JsFrames", "Return Home (frames)", 12)],
    buttons=[("Key All Transforms", "v3JsKeyAll"), ("Key Position Home", "v3JsHome"),
             ("Delete Keys After Playhead", "v3JsClean"), ("Select Nulls / Controllers", "v3JsSelNulls")],
    js=r"""
function v3JsKeyAll() { wfMsg("Keyed " + wfKeyAll(true) + " properties at the playhead."); }
function v3JsHome() {
    var c = wfComp(), ls = v3Sel(1, "the controller layer(s)");
    var t0 = c.time, t1 = t0 + Math.max(1, v3Int("v3JsFrames", 12)) * wfFrame(), n = 0;
    ls.forEach(function (l) {
        var p = wfTProp(l, "position");
        if (!p) return;
        var home = [c.width / 2, c.height / 2];
        var cur = wfGet(p).slice();
        p.setValueAtTime(t0, cur);
        var v = cur.slice(); v[0] = home[0]; v[1] = home[1];
        p.setValueAtTime(t1, v);
        n++;
    });
    if (!n) throw new Error("Selected layers have no position to key.");
    wfMsg("Keyed " + n + " controllers back to comp centre over " + v3Int("v3JsFrames", 12) + " f.");
}
function v3JsClean() { var ls = v3Sel(1); v3NeedKeys(ls, "clean"); wfMsg("Deleted " + v3DeleteKeys(ls, 1) + " keys after the playhead."); }
function v3JsSelNulls() { v3SelectWhere(function (l) { return l.type === "null"; }, "null layers"); }
""")

PANELS["keyfast"] = dict(
    main=("Easy Ease", "kfEaseBoth"), title="Align & Clean",
    help="Align keys across layers, copy timing, remove stray keys (original KeyFast staples).",
    controls=[ruler("v3KfFrames", "Nudge Keys (frames)", 1),
              choice("v3KfScope", "Keys", ["Every Key Of Selected Layers", "Keys At The Playhead"])],
    buttons=[("Align First Keys To Playhead", "v3KfAlign"), ("Nudge Keys Right", "v3KfNudgeR"),
             ("Nudge Keys Left", "v3KfNudgeL"), ("Delete Keys At Playhead", "v3KfDelAt"),
             ("Centre Anchors", "v3KfAnchor")],
    js=r"""
function v3KfAlign() {
    var ls = v3Sel(1), t = wfComp().time, n = 0;
    ls.forEach(function (l) {
        var first = null;
        wfAllProps(l, true).forEach(function (p) {
            var list = wfKeyList(p);
            if (list.length) first = first === null ? list[0].t : Math.min(first, list[0].t);
        });
        if (first !== null && Math.abs(first - t) > WF_EPS) { v3ShiftKeys([l], t - first, false); n++; }
    });
    if (!n) throw new Error("No keyframes to align (or already aligned).");
    wfMsg("Aligned first keys of " + n + " layers to the playhead.");
}
function v3KfNudge(dir) {
    var ls = v3Sel(1); v3NeedKeys(ls, "nudge");
    var n = v3ShiftKeys(ls, dir * Math.max(1, Math.abs(v3Int("v3KfFrames", 1))) * wfFrame(),
        Number(ui.get("v3KfScope")) === 1);
    wfMsg("Nudged " + n + " keys " + (dir > 0 ? "right" : "left") + ".");
}
function v3KfNudgeR() { v3KfNudge(1); }
function v3KfNudgeL() { v3KfNudge(-1); }
function v3KfDelAt() { var ls = v3Sel(1); v3NeedKeys(ls, "delete"); wfMsg("Deleted " + wfDeleteKeysAt() + " keys at the playhead."); }
function v3KfAnchor() {
    var ls = v3Sel(1);
    ls.forEach(function (l) { wfSetAnchorFrac(l, 0.5, 0.5, 0, true); });
    wfMsg("Anchors centred on " + ls.length + " layers (layers kept in place).");
}
""")

PANELS["loopy"] = dict(
    main=("Loop Keys", "lpApply"), title="Loop Helpers",
    help="Make loops seamless: match first/last keys, mark the loop, trim to it.",
    controls=[text("v3LpMark", "Loop Marker Name", "Loop")],
    buttons=[("Match Last Key To First", "v3LpMatch"), ("Mark Loop At Playhead", "v3LpMark"),
             ("Trim Selected To Keys", "v3LpTrim"), ("Remove Keys After Playhead", "v3LpClean")],
    js=r"""
function v3LpMatch() {
    var ls = v3Sel(1), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var list = wfKeyList(p);
            if (list.length < 2) return;
            list[list.length - 1].v = JSON.parse(JSON.stringify(list[0].v));
            wfWriteKeys(p, list);
            n++;
        });
    });
    if (!n) throw new Error("Need at least two keys on a property to match the loop ends.");
    wfMsg("Matched last key to first on " + n + " properties (seamless cycle).");
}
function v3LpMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), String(ui.get("v3LpMark") || "Loop"), "#3E6AE1");
    wfMsg("Loop marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
function v3LpTrim() {
    var ls = v3Sel(1), n = 0;
    ls.forEach(function (l) {
        var t0 = null, t1 = null;
        wfAllProps(l, true).forEach(function (p) {
            var list = wfKeyList(p);
            if (list.length) {
                t0 = t0 === null ? list[0].t : Math.min(t0, list[0].t);
                t1 = t1 === null ? list[list.length - 1].t : Math.max(t1, list[list.length - 1].t);
            }
        });
        if (t0 !== null && t1 > t0) { l.inPoint = t0; l.outPoint = t1; n++; }
    });
    if (!n) throw new Error("No keyframed span to trim to.");
    wfMsg("Trimmed " + n + " layers to their keyframed span.");
}
function v3LpClean() { var ls = v3Sel(1); v3NeedKeys(ls, "clean"); wfMsg("Deleted " + v3DeleteKeys(ls, 1) + " keys after the playhead."); }
""")

PANELS["react"] = dict(
    main=("Create Repeater", "rcCreate"), title="Array Helpers",
    help="Finish an array: fade copies in sequence, stagger, select or clear copies.",
    controls=[ruler("v3RcFrames", "Stagger / Fade (frames)", 2),
              text("v3RcPrefix", "Copy Name Contains", "Copy")],
    buttons=[("Stagger Selected Layers", "v3RcStagger"), ("Fade Selected In", "v3RcFade"),
             ("Select Copies By Name", "v3RcSelCopies"), ("Delete Selected Copies", "v3RcDelete")],
    js=r"""
function v3RcStagger() { wfMsg("Staggered " + wfStagger(Math.max(0, v3Int("v3RcFrames", 2)), 0) + " layers."); }
function v3RcFade() { var ls = v3Sel(1); wfMsg("Fade-in keyed on " + v3Fade(ls, v3Int("v3RcFrames", 2) * 6, 0) + " layers."); }
function v3RcSelCopies() {
    var q = String(ui.get("v3RcPrefix") || "").toLowerCase();
    if (!q) throw new Error("Type part of the copy name first.");
    v3SelectWhere(function (l) { return String(l.name).toLowerCase().indexOf(q) >= 0; }, "layers matching \"" + q + "\"");
}
function v3RcDelete() {
    var ls = v3Sel(1, "the copies to delete");
    ls.slice().reverse().forEach(function (l) { l.remove(); });
    wfMsg("Deleted " + ls.length + " layers.");
}
""")

PANELS["vybe"] = dict(
    main=("Apply Wave", "vyApply"), title="Wave Helpers",
    help="Key a resting pose, fade the wave in/out, or strip wave keys cleanly.",
    controls=[ruler("v3VyFade", "Fade (frames)", 12)],
    buttons=[("Key All Transforms", "v3VyKeyAll"), ("Fade Selected In + Out", "v3VyFade"),
             ("Delete Keys After Playhead", "v3VyClean"), ("Ease Selected Keys (75%)", "v3VyEase")],
    js=r"""
function v3VyKeyAll() { wfMsg("Keyed " + wfKeyAll(true) + " properties at the playhead."); }
function v3VyFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3VyFade", 12), 2) + " layers in and out."); }
function v3VyClean() { var ls = v3Sel(1); v3NeedKeys(ls, "clean"); wfMsg("Deleted " + v3DeleteKeys(ls, 1) + " keys after the playhead."); }
function v3VyEase() { var ls = v3Sel(1); v3NeedKeys(ls, "ease"); wfMsg("Eased " + wfEaseKeys(0, 75, 75) + " keys."); }
""")

# ---- Workflow utilities ----
PANELS["add-time"] = dict(
    main=("Apply", "atGo"), title="Time Helpers",
    help="Markers and work area around the inserted/removed span.",
    controls=[text("v3AtMark", "Marker Name", "Edit"),
              ruler("v3AtFrames", "Work Area (frames from playhead)", 48)],
    buttons=[("Mark Playhead", "v3AtMark"), ("Work Area From Playhead", "v3AtWork"),
             ("Fit Comp Length To Layers", "v3AtFit"), ("Go To Next Marker", "v3AtNextMark")],
    js=r"""
function v3AtMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), String(ui.get("v3AtMark") || "Edit"), "#FFB020");
    wfMsg("Marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
function v3AtWork() {
    var c = wfComp();
    var dur = Math.max(1, v3Int("v3AtFrames", 48)) * wfFrame();
    try { c.workAreaStart = c.time; c.workAreaDuration = Math.min(dur, Math.max(wfFrame(), c.duration - c.time)); }
    catch (err) { throw new Error("This version does not expose the work area."); }
    wfMsg("Work area set from the playhead (" + v3Int("v3AtFrames", 48) + " f).");
}
function v3AtFit() { wfMsg("Comp duration now " + (Math.round(wfFitCompToLayers() * 100) / 100) + " s."); }
function v3AtNextMark() {
    var c = wfComp(), ms = v3Markers();
    for (var i = 0; i < ms.length; i++) {
        if (ms[i].time > c.time + WF_EPS) { c.time = ms[i].time; wfMsg("Marker \"" + (ms[i].name || "") + "\" at " + (Math.round(ms[i].time * 100) / 100) + " s."); return; }
    }
    throw new Error("No marker after the playhead.");
}
""")

PANELS["ae-global-renamer"] = dict(
    main=("Rename", "rnApply"), title="Select & Tidy Names",
    help="Select layers by name/type before renaming; strip duplicate suffixes.",
    controls=[text("v3RnFind", "Name Contains", ""),
              choice("v3RnType", "Select Type", ["Text", "Null", "Shape / Solid", "Video / Image", "Camera / Light"])],
    buttons=[("Select By Name", "v3RnSelName"), ("Select By Type", "v3RnSelType"),
             ("Strip Copy Suffixes", "v3RnStrip"), ("Number Selected (01, 02...)", "v3RnNumber")],
    js=r"""
function v3RnSelName() {
    var q = String(ui.get("v3RnFind") || "").toLowerCase();
    if (!q) throw new Error("Type part of a layer name first.");
    v3SelectWhere(function (l) { return String(l.name).toLowerCase().indexOf(q) >= 0; }, "layers matching \"" + q + "\"");
}
function v3RnSelType() {
    var t = Number(ui.get("v3RnType"));
    var kinds = [["text"], ["null"], ["shape", "solid"], ["video", "image"], ["camera", "light"]];
    v3SelectWhere(function (l) { return kinds[t].indexOf(l.type) >= 0; }, "layers of that type");
}
function v3RnStrip() {
    var ls = v3Sel(1), n = 0;
    ls.forEach(function (l) {
        var name = String(l.name);
        var cut = name.length;
        // strip trailing " copy", " copy 2", " 2" style suffixes (no regex in AureaScript)
        var low = name.toLowerCase();
        var idx = low.lastIndexOf(" copy");
        if (idx > 0) cut = idx;
        else {
            var i = name.length;
            while (i > 0 && name.charAt(i - 1) >= "0" && name.charAt(i - 1) <= "9") i--;
            if (i < name.length && i > 1 && name.charAt(i - 1) === " ") cut = i - 1;
        }
        if (cut < name.length) { l.name = name.slice(0, cut); n++; }
    });
    wfMsg(n ? "Cleaned " + n + " names." : "No copy/number suffixes found on the selection.");
}
function v3RnNumber() {
    var ls = wfSortByIndex(v3Sel(1));
    ls.forEach(function (l, i) {
        var num = String(i + 1);
        if (num.length < 2) num = "0" + num;
        l.name = String(l.name) + " " + num;
    });
    wfMsg("Numbered " + ls.length + " layers.");
}
""")

PANELS["align-pro"] = dict(
    main=("Centre Both", "apCenterBoth"), title="Grid & Nudge",
    help="Snap the selection into a tidy grid, or nudge by exact pixels.",
    controls=[slider("v3ApCols", "Grid Columns", 3, 1, 12),
              ruler("v3ApGap", "Grid Gap (px)", 24, "px"),
              ruler("v3ApNudge", "Nudge (px)", 10, "px")],
    buttons=[("Arrange In Grid", "v3ApGrid"), ("Nudge Right", "v3ApNudgeR"),
             ("Nudge Down", "v3ApNudgeD"), ("Match Width To First", "v3ApMatchW")],
    js=r"""
function v3ApGrid() {
    var ls = wfSortByIndex(v3Sel(2, "at least 2 layers for a grid"));
    var cols = Math.max(1, v3Int("v3ApCols", 3)), gap = Math.max(0, v3Num("v3ApGap", 24));
    var bs = ls.map(function (l) { return wfBounds(l, 0); });
    var cellW = 0, cellH = 0;
    bs.forEach(function (b) { cellW = Math.max(cellW, b.x1 - b.x0); cellH = Math.max(cellH, b.y1 - b.y0); });
    var x0 = Math.min.apply(null, bs.map(function (b) { return b.x0; }));
    var y0 = Math.min.apply(null, bs.map(function (b) { return b.y0; }));
    ls.forEach(function (l, i) {
        var col = i % cols, row = Math.floor(i / cols);
        var b = bs[i];
        wfMoveBy(l, [x0 + col * (cellW + gap) - b.x0, y0 + row * (cellH + gap) - b.y0]);
    });
    wfMsg("Arranged " + ls.length + " layers in " + cols + " columns.");
}
function v3ApNudgeR() { var ls = v3Sel(1); ls.forEach(function (l) { wfMoveBy(l, [v3Num("v3ApNudge", 10), 0]); }); wfMsg("Nudged " + ls.length + " layers right."); }
function v3ApNudgeD() { var ls = v3Sel(1); ls.forEach(function (l) { wfMoveBy(l, [0, v3Num("v3ApNudge", 10)]); }); wfMsg("Nudged " + ls.length + " layers down."); }
function v3ApMatchW() {
    var ls = v3Sel(2, "a reference layer plus layers to match");
    var ref = wfBounds(ls[0], 0), refW = ref.x1 - ref.x0;
    if (refW < 1) throw new Error("Reference layer has no measurable width.");
    ls.slice(1).forEach(function (l) {
        var b = wfBounds(l, 0), w = b.x1 - b.x0;
        if (w < 1) return;
        var sc = wfTProp(l, "scale"), v = wfGet(sc).slice(), k = refW / w;
        for (var i = 0; i < v.length; i++) v[i] = Number(v[i]) * k;
        wfSet(sc, v);
    });
    wfMsg("Matched width of " + (ls.length - 1) + " layers to \"" + ls[0].name + "\".");
}
""")

PANELS["dupli-kit"] = dict(
    main=("Duplicate", "dkGo"), title="Colour & Sequence",
    help="Original Dupli-Kit extras: colourise copies, sequence and shuffle them.",
    controls=[slider("v3DkHue", "Hue Step Per Copy (deg)", 30, -180, 180),
              ruler("v3DkOverlap", "Sequence Overlap (frames)", 0)],
    buttons=[("Rainbow Text/Shape Colours", "v3DkRainbow"), ("Sequence Selected", "v3DkSequence"),
             ("Shuffle Layer Order", "v3DkShuffle"), ("Reverse Layer Order", "v3DkReverse")],
    js=r"""
function v3DkRainbow() {
    var ls = wfSortByIndex(v3Sel(1)), step = v3Num("v3DkHue", 30), n = 0;
    ls.forEach(function (l, i) {
        var hue = ((i * step) % 360 + 360) % 360;
        var rgb = wfHexToRgb("#FF5A3C");
        // simple HSV->RGB at full saturation/value, own maths
        var h = hue / 60, x = 1 - Math.abs(h % 2 - 1), seg = Math.floor(h) % 6;
        var table = [[1, x, 0], [x, 1, 0], [0, 1, x], [0, x, 1], [x, 0, 1], [1, 0, x]];
        rgb = table[seg];
        if (l.type === "text" && l.sourceText) {
            var d = wfDoc(l, wfComp().time);
            d.fillColor = rgb;
            wfSet(l.sourceText, d);
            n++;
        } else if (l.fillColor) {
            try { l.fillColor = rgb; n++; } catch (err) { }
        }
    });
    if (!n) throw new Error("Select text or shape copies to colourise.");
    wfMsg("Colourised " + n + " text layers, hue step " + step + " deg.");
}
function v3DkSequence() { wfMsg("Sequenced " + wfSequence(Math.max(0, v3Int("v3DkOverlap", 0))) + " layers."); }
function v3DkShuffle() { wfMsg("Shuffled " + wfShuffle(Date.now()) + " layers."); }
function v3DkReverse() { wfMsg("Reversed order of " + wfReverseOrder() + " layers."); }
""")

PANELS["kbar"] = dict(
    main=("Add As New Button", "kbAdd"), title="Toolbar Helpers",
    help="Run common tools without a button, and tidy the selection.",
    controls=[choice("v3KbTool", "Quick Tool", ["Easy Ease", "Centre In Comp", "Anchor To Centre", "Null Parent", "Duplicate", "Trim In To Playhead", "Trim Out To Playhead"])],
    buttons=[("Run Quick Tool", "v3KbRun"), ("Select All Layers", "v3KbSelAll"),
             ("Select Text Layers", "v3KbSelText"), ("Key All Transforms", "v3KbKeyAll")],
    js=r"""
function v3KbRun() {
    var t = Number(ui.get("v3KbTool"));
    if (t === 0) { var ls = v3Sel(1); v3NeedKeys(ls, "ease"); wfMsg("Eased " + wfEaseKeys(0, 33.33, 33.33) + " keys."); }
    else if (t === 1) wfMsg("Centred " + wfCenter(0) + " layers.");
    else if (t === 2) { var a = v3Sel(1); a.forEach(function (l) { wfSetAnchorFrac(l, 0.5, 0.5, 0, true); }); wfMsg("Anchors centred on " + a.length + " layers."); }
    else if (t === 3) { wfNullParent(); wfMsg("Null parent added."); }
    else if (t === 4) wfMsg("Duplicated " + wfDuplicate(1).length + " layers.");
    else if (t === 5) wfMsg("Trimmed in: " + wfTrimIn() + " layers.");
    else wfMsg("Trimmed out: " + wfTrimOut() + " layers.");
}
function v3KbSelAll() { v3SelectWhere(function () { return true; }, "layers"); }
function v3KbSelText() { v3SelectWhere(function (l) { return l.type === "text"; }, "text layers"); }
function v3KbKeyAll() { wfMsg("Keyed " + wfKeyAll(true) + " properties at the playhead."); }
""")

PANELS["mobar"] = dict(
    main=("Run Chosen Tool", "mbRunPicked"), title="More One-Click Tools",
    help="Extra toolbar staples: select by type, fade, fit comp, mark.",
    controls=[ruler("v3MbFade", "Fade (frames)", 12),
              choice("v3MbType", "Select Type", ["Text", "Null", "Shape / Solid", "Video / Image", "Audio"])],
    buttons=[("Fade Selected In + Out", "v3MbFade"), ("Select By Type", "v3MbSelType"),
             ("Fit Comp Length To Layers", "v3MbFit"), ("Mark Playhead", "v3MbMark")],
    js=r"""
function v3MbFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3MbFade", 12), 2) + " layers."); }
function v3MbSelType() {
    var kinds = [["text"], ["null"], ["shape", "solid"], ["video", "image"], ["audio"]];
    var t = Number(ui.get("v3MbType"));
    v3SelectWhere(function (l) { return kinds[t].indexOf(l.type) >= 0; }, "layers of that type");
}
function v3MbFit() { wfMsg("Comp duration now " + (Math.round(wfFitCompToLayers() * 100) / 100) + " s."); }
function v3MbMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), "", "#3E6AE1");
    wfMsg("Marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
""")

PANELS["motion-tools-pro"] = dict(
    main=("Sync Now", "mtSync"), title="Widgets",
    help="Motion Tools style widgets: clone timing, palette names, quick ease.",
    controls=[ruler("v3MtFrames", "Clone Timing Offset (frames)", 0),
              slider("v3MtEase", "Ease Influence (%)", 75, 1, 100)],
    buttons=[("Clone Timing From First Selected", "v3MtClone"), ("Ease Selected Keys", "v3MtEase"),
             ("Select Animated Layers", "v3MtSelAnim"), ("Fade Selected In + Out", "v3MtFade")],
    js=r"""
function v3MtClone() {
    var ls = v3Sel(2, "a leader layer plus followers");
    var leader = ls[0], off = v3Int("v3MtFrames", 0) * wfFrame();
    ls.slice(1).forEach(function (l) {
        wfShiftLayer(l, leader.inPoint + off - l.inPoint);
        l.outPoint = l.inPoint + (leader.outPoint - leader.inPoint);
    });
    wfMsg("Cloned timing of \"" + leader.name + "\" to " + (ls.length - 1) + " layers.");
}
function v3MtEase() {
    var ls = v3Sel(1); v3NeedKeys(ls, "ease");
    var inf = wfClamp(v3Num("v3MtEase", 75), 1, 100);
    wfMsg("Eased " + wfEaseKeys(0, inf, inf) + " keys at " + inf + "%.");
}
function v3MtSelAnim() {
    v3SelectWhere(function (l) { return v3KeyTotal([l]) > 0; }, "animated layers");
}
function v3MtFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, 12, 2) + " layers."); }
""")

PANELS["move-anchor-point"] = dict(
    main=("Centre Anchor", "maMC"), title="Anchor Helpers",
    help="Report anchors, snap to thirds, or reset scale/rotation around the anchor.",
    controls=[choice("v3MaThird", "Thirds Point", ["Top Left Third", "Top Right Third", "Bottom Left Third", "Bottom Right Third", "Centre"])],
    buttons=[("Anchor To Thirds Point", "v3MaThirds"), ("Report Anchor Positions", "v3MaReport"),
             ("Reset Scale + Rotation", "v3MaReset")],
    js=r"""
function v3MaThirds() {
    var pts = [[1 / 3, 1 / 3], [2 / 3, 1 / 3], [1 / 3, 2 / 3], [2 / 3, 2 / 3], [0.5, 0.5]];
    var p = pts[Number(ui.get("v3MaThird"))] || pts[4];
    var ls = v3Sel(1);
    ls.forEach(function (l) { wfSetAnchorFrac(l, p[0], p[1], 0, true); });
    wfMsg("Anchors moved on " + ls.length + " layers (layers kept in place).");
}
function v3MaReport() {
    var ls = v3Sel(1), parts = [];
    ls.slice(0, 6).forEach(function (l) {
        var a = wfAnchorComp(l, wfComp().time);
        parts.push(l.name + " @ " + Math.round(a[0]) + "," + Math.round(a[1]));
    });
    wfMsg("Anchors (comp px): " + parts.join("; ") + (ls.length > 6 ? "; ..." : ""));
}
function v3MaReset() {
    var ls = v3Sel(1);
    ls.forEach(function (l) {
        var sc = wfTProp(l, "scale"), ro = wfTProp(l, "rotation");
        if (sc) { var v = wfGet(sc).slice(); for (var i = 0; i < v.length; i++) v[i] = 100; wfSet(sc, v); }
        if (ro) wfSet(ro, 0);
    });
    wfMsg("Scale/rotation reset on " + ls.length + " layers (position and anchor kept).");
}
""")

PANELS["prime-tools"] = dict(
    main=("New Solid", "ptSolid"), title="Create & Place More",
    help="Adjustment solid, guides-style markers, duplicate and sequence.",
    controls=[ruler("v3PtOverlap", "Sequence Overlap (frames)", 0)],
    buttons=[("New Adjustment Solid", "v3PtAdjust"), ("Duplicate Selected", "v3PtDup"),
             ("Sequence Selected", "v3PtSeq"), ("Select Nulls", "v3PtSelNulls")],
    js=r"""
function v3PtAdjust() {
    var c = wfComp();
    var l = c.layers.addSolid([1, 1, 1], "Adjustment", c.width, c.height);
    try { l.opacity.setValue(100); } catch (err) { }
    wfMsg("Adjustment solid added (set its blend to adjustment in the layer panel).");
}
function v3PtDup() { wfMsg("Duplicated " + wfDuplicate(1).length + " layers."); }
function v3PtSeq() { wfMsg("Sequenced " + wfSequence(Math.max(0, v3Int("v3PtOverlap", 0))) + " layers."); }
function v3PtSelNulls() { v3SelectWhere(function (l) { return l.type === "null"; }, "null layers"); }
""")

PANELS["quick-delete-reset"] = dict(
    main=("Effects Off", "qdFxOff"), title="Clean Helpers",
    help="Surgical cleanup: stray keys, empty layers report, expression errors.",
    controls=[choice("v3QdScope", "Act On", ["Selected Layers", "All Layers In Comp"])],
    buttons=[("Delete Keys Before Playhead", "v3QdDelBefore"), ("Delete Keys After Playhead", "v3QdDelAfter"),
             ("Report Cleanup Candidates", "v3QdReport"), ("Disable Broken Expressions", "v3QdFixExpr")],
    js=r"""
function v3QdLayers() { return Number(ui.get("v3QdScope")) === 1 ? wfLayers() : v3Sel(1); }
function v3QdDelBefore() { var ls = v3QdLayers(); wfMsg("Deleted " + v3DeleteKeys(ls, 0) + " keys before the playhead."); }
function v3QdDelAfter() { var ls = v3QdLayers(); wfMsg("Deleted " + v3DeleteKeys(ls, 1) + " keys after the playhead."); }
function v3QdReport() {
    var ls = v3QdLayers(), keys = v3KeyTotal(ls), fx = 0, expr = 0, disabled = 0;
    ls.forEach(function (l) {
        bxEffects(l).forEach(function (f) { fx++; if (f.enabled === false) disabled++; });
        wfAllProps(l, true).forEach(function (p) {
            var e = "";
            try { e = p.expression || ""; } catch (err) { e = ""; }
            if (e) expr++;
        });
    });
    wfMsg(ls.length + " layers: " + keys + " keys, " + fx + " effects (" + disabled + " disabled), " + expr + " expressions.");
}
function v3QdFixExpr() {
    var ls = v3QdLayers(), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "", err = "";
            try { e = p.expression || ""; err = p.expressionError || ""; } catch (x) { }
            if (e && err) { try { p.expressionEnabled = false; n++; } catch (x2) { } }
        });
    });
    wfMsg(n ? "Disabled " + n + " broken expressions." : "No broken expressions found.");
}
""")

PANELS["reach-pro"] = dict(
    main=("Run", "rpRun"), title="Reach Utilities",
    help="Reach staples: bake expressions, guides/markers, select and clean.",
    controls=[text("v3RpMark", "Marker Name", "Reach"),
              choice("v3RpType", "Select Type", ["Text", "Null", "Shape / Solid", "Video / Image", "Camera / Light"])],
    buttons=[("Bake Expressions To Keys", "v3RpBake"), ("Disable Broken Expressions", "v3RpFixExpr"),
             ("Select By Type", "v3RpSelType"), ("Mark Playhead", "v3RpMark")],
    js=r"""
function v3RpBake() {
    var ls = v3Sel(1), c = wfComp(), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "";
            try { e = p.expression || ""; } catch (err) { e = ""; }
            if (!e) return;
            var t0 = Math.max(0, l.inPoint), t1 = Math.min(c.duration, l.outPoint);
            var step = wfFrame() * 2, vals = [];
            for (var t = t0; t <= t1 + WF_EPS; t += step) vals.push({t: t, v: p.valueAtTime(t)});
            p.expression = "";
            vals.forEach(function (k) { p.setValueAtTime(k.t, k.v); });
            n++;
        });
    });
    if (!n) throw new Error("No expressions on the selected layers to bake.");
    wfMsg("Baked " + n + " expressions to keys (every 2 frames).");
}
function v3RpFixExpr() {
    var ls = v3Sel(1), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "", err = "";
            try { e = p.expression || ""; err = p.expressionError || ""; } catch (x) { }
            if (e && err) { try { p.expressionEnabled = false; n++; } catch (x2) { } }
        });
    });
    wfMsg(n ? "Disabled " + n + " broken expressions." : "No broken expressions found.");
}
function v3RpSelType() {
    var kinds = [["text"], ["null"], ["shape", "solid"], ["video", "image"], ["camera", "light"]];
    v3SelectWhere(function (l) { return kinds[Number(ui.get("v3RpType"))].indexOf(l.type) >= 0; }, "layers of that type");
}
function v3RpMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), String(ui.get("v3RpMark") || "Reach"), "#3E6AE1");
    wfMsg("Marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
""")

PANELS["swiss-knife"] = dict(
    main=("Offset Animations", "skOffset"), title="Interaction & Support",
    help="Swiss Knife groups: distance interaction, placeholders, bake and uniform size.",
    controls=[slider("v3SkAmt", "Interaction Amount (%)", 50, 0, 200),
              slider("v3SkSize", "Uniform Width (px)", 400, 10, 4000)],
    buttons=[("Spread From First Selected", "v3SkSpread"), ("Uniform Width", "v3SkUniform"),
             ("Bake Expressions To Keys", "v3SkBake"), ("Placeholder Nulls For Selection", "v3SkPlace")],
    js=r"""
function v3SkSpread() {
    var ls = v3Sel(2, "a centre layer plus layers to spread");
    var c = wfAnchorComp(ls[0], wfComp().time), k = v3Num("v3SkAmt", 50) / 100;
    ls.slice(1).forEach(function (l) {
        var a = wfAnchorComp(l, wfComp().time);
        wfMoveBy(l, [(a[0] - c[0]) * k, (a[1] - c[1]) * k]);
    });
    wfMsg("Spread " + (ls.length - 1) + " layers away from \"" + ls[0].name + "\" by " + v3Num("v3SkAmt", 50) + "%.");
}
function v3SkUniform() {
    var ls = v3Sel(1), want = Math.max(10, v3Num("v3SkSize", 400)), n = 0;
    ls.forEach(function (l) {
        var b = wfBounds(l, 0), w = b.x1 - b.x0;
        if (w < 1) return;
        var sc = wfTProp(l, "scale"), v = wfGet(sc).slice(), k = want / w;
        for (var i = 0; i < v.length; i++) v[i] = Number(v[i]) * k;
        wfSet(sc, v);
        n++;
    });
    if (!n) throw new Error("No measurable layers selected.");
    wfMsg("Set " + n + " layers to " + want + " px wide.");
}
function v3SkBake() {
    var ls = v3Sel(1), c = wfComp(), n = 0;
    ls.forEach(function (l) {
        wfAllProps(l, true).forEach(function (p) {
            var e = "";
            try { e = p.expression || ""; } catch (err) { e = ""; }
            if (!e) return;
            var vals = [], t0 = Math.max(0, l.inPoint), t1 = Math.min(c.duration, l.outPoint);
            for (var t = t0; t <= t1 + WF_EPS; t += wfFrame() * 2) vals.push({t: t, v: p.valueAtTime(t)});
            p.expression = "";
            vals.forEach(function (k) { p.setValueAtTime(k.t, k.v); });
            n++;
        });
    });
    if (!n) throw new Error("No expressions on the selected layers to bake.");
    wfMsg("Baked " + n + " expressions to keys.");
}
function v3SkPlace() {
    var c = wfComp(), ls = v3Sel(1);
    ls.forEach(function (l) {
        var a = wfAnchorComp(l, c.time);
        var n = c.layers.addNull(false);
        n.name = l.name + " Placeholder";
        wfSet(n.position, a);
        n.inPoint = l.inPoint;
        n.outPoint = l.outPoint;
    });
    wfMsg("Added " + ls.length + " placeholder nulls at the selected anchors.");
}
""")

PANELS["ukramedia-smart-bundle"] = dict(
    main=("Add Bounce", "ukBounce"), title="Smart Helpers",
    help="Finish smart moves: ease, fade, marker beats and key cleanup.",
    controls=[ruler("v3UkFade", "Fade (frames)", 8),
              slider("v3UkEase", "Ease Influence (%)", 85, 1, 100)],
    buttons=[("Ease Selected Keys", "v3UkEase"), ("Fade Selected In + Out", "v3UkFade"),
             ("Mark Beat At Playhead", "v3UkMark"), ("Delete Keys After Playhead", "v3UkClean")],
    js=r"""
function v3UkEase() {
    var ls = v3Sel(1); v3NeedKeys(ls, "ease");
    var inf = wfClamp(v3Num("v3UkEase", 85), 1, 100);
    wfMsg("Eased " + wfEaseKeys(0, inf, inf) + " keys at " + inf + "%.");
}
function v3UkFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3UkFade", 8), 2) + " layers."); }
function v3UkMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), "Beat", "#FF5A3C");
    wfMsg("Beat marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
function v3UkClean() { var ls = v3Sel(1); v3NeedKeys(ls, "clean"); wfMsg("Deleted " + v3DeleteKeys(ls, 1) + " keys after the playhead."); }
""")

# ---- Media / production ----
PANELS["cyclops"] = dict(
    main=("Draw Overlays", "cyBuild"), title="QC Checks",
    help="Composition QC: safe areas report, stray layers, timing summary.",
    controls=[choice("v3CySafe", "Safe Area", ["Title Safe (10%)", "Action Safe (5%)"])],
    buttons=[("Report Layers Outside Safe Area", "v3CySafeReport"),
             ("Select Layers Outside Safe Area", "v3CySafeSel"),
             ("Timing Summary", "v3CyTiming"), ("Select Animated Layers", "v3CySelAnim")],
    js=r"""
function v3CyOutside() {
    var c = wfComp(), m = Number(ui.get("v3CySafe")) === 1 ? 0.05 : 0.1;
    var box = {x0: c.width * m, y0: c.height * m, x1: c.width * (1 - m), y1: c.height * (1 - m)};
    return wfLayers(c).filter(function (l) {
        if (wfIsPointLayer(l)) return false;
        var b = wfBounds(l, 0);
        return b.x0 < box.x0 - 1 || b.y0 < box.y0 - 1 || b.x1 > box.x1 + 1 || b.y1 > box.y1 + 1;
    });
}
function v3CySafeReport() {
    var out = v3CyOutside();
    wfMsg(out.length ? out.length + " layers cross the safe area: " +
        out.slice(0, 6).map(function (l) { return l.name; }).join(", ") + (out.length > 6 ? ", ..." : "")
        : "All layers are inside the safe area.");
}
function v3CySafeSel() {
    var out = v3CyOutside();
    if (!out.length) throw new Error("All layers are inside the safe area; nothing to select.");
    wfLayers().forEach(function (l) { l.selected = out.indexOf(l) >= 0; });
    wfMsg("Selected " + out.length + " layers crossing the safe area.");
}
function v3CyTiming() {
    var c = wfComp(), ls = wfLayers(c);
    var first = null, last = null, keys = 0;
    ls.forEach(function (l) {
        first = first === null ? l.inPoint : Math.min(first, l.inPoint);
        last = last === null ? l.outPoint : Math.max(last, l.outPoint);
        keys += v3KeyTotal([l]);
    });
    wfMsg(ls.length + " layers, " + keys + " keys, span " +
        (Math.round((first || 0) * 100) / 100) + "-" + (Math.round((last || 0) * 100) / 100) +
        " s of " + (Math.round(c.duration * 100) / 100) + " s comp.");
}
function v3CySelAnim() { v3SelectWhere(function (l) { return v3KeyTotal([l]) > 0; }, "animated layers"); }
""")

PANELS["motion-bro"] = dict(
    main=("Apply Transition", "mbTransition"), title="Preset Helpers",
    help="Stagger, fade and mark around applied transitions/animations.",
    controls=[ruler("v3MbStagger", "Stagger (frames)", 3),
              ruler("v3MbFade", "Fade (frames)", 8)],
    buttons=[("Stagger Selected Layers", "v3MbStagger"), ("Fade Selected In + Out", "v3MbFade"),
             ("Mark Transition At Playhead", "v3MbMark"), ("Ease Selected Keys (75%)", "v3MbEase")],
    js=r"""
function v3MbStagger() { wfMsg("Staggered " + wfStagger(Math.max(0, v3Int("v3MbStagger", 3)), 0) + " layers."); }
function v3MbFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3MbFade", 8), 2) + " layers."); }
function v3MbMark() {
    var c = wfComp();
    if (!c.addMarker) throw new Error("This version cannot add comp markers.");
    c.addMarker(wfRound(c.time), "Transition", "#E14B4B");
    wfMsg("Transition marker at " + (Math.round(c.time * 100) / 100) + " s.");
}
function v3MbEase() { var ls = v3Sel(1); v3NeedKeys(ls, "ease"); wfMsg("Eased " + wfEaseKeys(0, 75, 75) + " keys."); }
""")

PANELS["overlord"] = dict(
    main=("Pull From Clipboard", "ovPaste"), title="Artwork Helpers",
    help="After pulling artwork: centre, fit, group under a null, report masks.",
    controls=[text("v3OvName", "Group Null Name", "Artwork")],
    buttons=[("Centre Selected", "v3OvCenter"), ("Fit Selected To Comp", "v3OvFit"),
             ("Group Under Null", "v3OvGroup"), ("Report Masks", "v3OvReport")],
    js=r"""
function v3OvCenter() { wfMsg("Centred " + wfCenter(0) + " layers."); }
function v3OvFit() { wfMsg("Fitted " + wfFit(0, false) + " layers to the comp."); }
function v3OvGroup() {
    var ls = v3Sel(1, "the artwork layers to group");
    var n = wfNullParent();
    n.name = String(ui.get("v3OvName") || "Artwork");
    wfMsg("Grouped " + ls.length + " layers under \"" + n.name + "\".");
}
function v3OvReport() {
    var ls = v3Sel(1), total = 0, parts = [];
    ls.forEach(function (l) {
        var m = bxMasks(l).length;
        total += m;
        if (parts.length < 6) parts.push(l.name + ": " + m);
    });
    wfMsg(total + " masks on " + ls.length + " layers (" + parts.join("; ") + ").");
}
""")

PANELS["rapid-reel-composer"] = dict(
    main=("Cut Selected Layers At Markers", "rrSplit"), title="Marker Transfer & Fades",
    help="Original extras: shift markers, copy markers to layers, fades and audio-safe trims.",
    controls=[ruler("v3RrShift", "Shift Markers (frames)", 10),
              ruler("v3RrFade", "Fade (frames)", 6)],
    buttons=[("Shift Markers Right", "v3RrShiftR"), ("Shift Markers Left", "v3RrShiftL"),
             ("Fade Selected In + Out", "v3RrFade"), ("Sequence Selected", "v3RrSeq"),
             ("Clear Marker Comments Report", "v3RrReport")],
    js=r"""
function v3RrShift(dir) {
    var c = wfComp(), ms = v3Markers();
    if (!ms.length) throw new Error("No comp markers to shift. Add markers first.");
    if (!c.removeMarker || !c.addMarker) throw new Error("This version cannot move comp markers.");
    var dt = dir * Math.max(1, Math.abs(v3Int("v3RrShift", 10))) * wfFrame(), n = 0;
    ms.slice().sort(function (a, b) { return dir > 0 ? b.time - a.time : a.time - b.time; }).forEach(function (m) {
        var t = wfRound(m.time + dt);
        if (t < 0 || t > c.duration) return;
        c.removeMarker(m.time);
        c.addMarker(t, m.name || "", m.color || "#FFB020");
        n++;
    });
    wfMsg("Shifted " + n + " markers " + (dir > 0 ? "right" : "left") + ".");
    if (typeof rrMarkerList === "function") rrMarkerList();
}
function v3RrShiftR() { v3RrShift(1); }
function v3RrShiftL() { v3RrShift(-1); }
function v3RrFade() { var ls = v3Sel(1); wfMsg("Faded " + v3Fade(ls, v3Int("v3RrFade", 6), 2) + " layers (opacity; audio layers keep their level)."); }
function v3RrSeq() { wfMsg("Sequenced " + wfSequence(0) + " layers back to back."); }
function v3RrReport() {
    var ms = v3Markers();
    if (!ms.length) throw new Error("No comp markers yet. Add markers at the cut points.");
    var named = ms.filter(function (m) { return m.name; }).length;
    wfMsg(ms.length + " markers (" + named + " named), first " +
        (Math.round(ms[0].time * 100) / 100) + " s, last " +
        (Math.round(ms[ms.length - 1].time * 100) / 100) + " s.");
}
""")

# ---------------------------------------------------------------- transform
def all_controls(m):
    out = []
    def walk(c):
        if isinstance(c, dict):
            if "type" in c and "id" in c:
                out.append(c)
            for v in c.values():
                walk(v)
        elif isinstance(c, list):
            for v in c:
                walk(v)
    walk(m.get("ui", {}))
    return out

def transform_panel(d):
    slug = d.name
    spec = PANELS[slug]
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    js_path = d / "main.js"
    js = js_path.read_text(encoding="utf-8")
    ids = {c["id"] for c in all_controls(m)}
    changed = False
    panel = m["ui"]["panels"][0]
    # main action at the very top (above tabs), plus Status
    if "v3TopRow" not in ids:
        main_label, main_handler = spec["main"]
        panel["controls"].insert(0, {
            "id": "v3TopRow", "type": "row", "children": [
                btn("v3MainB", main_label, main_handler, "primary"),
                btn("v3StatusB", "Status", "v3Status", "secondary"),
            ]})
        changed = True
    # tailored section: new tab when the panel uses tabs, else appended section
    sec_id = "v3Sec"
    if sec_id not in ids:
        children = [{"id": "v3Help", "type": "label", "text": spec["help"]}]
        children += spec["controls"]
        for i, (label, handler) in enumerate(spec["buttons"]):
            children.append(btn("v3Btn%d" % i, label, handler,
                                "primary" if i == 0 else "secondary"))
        section = {"id": sec_id, "type": "section", "title": spec["title"],
                   "collapsed": False, "children": children}
        controls = panel["controls"]
        tabs = next((c for c in controls if c.get("type") == "tabs"), None)
        if tabs is not None:
            tabs["children"].append(section)
        else:
            controls.append(section)
        changed = True
    if "// ---- V3 group C additions" not in js:
        js = js.rstrip() + "\n" + COMMON_JS + spec["js"] + "\n"
        js_path.write_text(js, encoding="utf-8")
        changed = True
    m["version"] = VERSION
    assert len(m.get("category", "")) <= 32, slug
    for lang, txt in m["description"].items():
        assert len(txt) <= 512, (slug, lang, len(txt))
    if changed or True:
        (d / "plugin.json").write_text(json.dumps(m, indent=1, ensure_ascii=False),
                                       encoding="utf-8")
    return m["name"]["en"], len(all_controls(m)), "done" if changed else "skip"

# ---------------------------------------------------------------- AEP frag
def unit_of(label):
    mm = re.search(r"\(([^)]*)\)\s*$", label or "")
    return mm.group(1) if mm else None

def aep_entry(bundle, d):
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    entry = {
        "pluginId": m["id"], "slug": d.name, "bundle": bundle, "kind": m["kind"],
        "aeMatchName": None, "aeName": m["name"]["en"],
        "matchNameConfidence": "third-party/script counterpart; no verified AE "
            "matchName (not a native AE effect) - needs sample AEP verification",
        "params": [],
    }
    if m["kind"] == "shader":
        for p in m["params"]:
            e = {"id": p["id"], "aeMatchName": None, "aeLabel": p["label"],
                 "unit": unit_of(p["label"]), "scale": 1,
                 "extension": p["id"].startswith(("v3", "x")) or
                              p["label"].startswith(("Finish", "Grade"))}
            if p["type"] == "enum":
                e["options"] = p["options"]
            entry["params"].append(e)
    else:
        entry["note"] = "script/panel tool: no AE effect matchName; params list " \
                        "the panel controls for reference"
        for c in all_controls(m):
            if c["type"] in ("row", "tabs"):
                continue
            label = c.get("label") or c.get("title") or c.get("text") or c["id"]
            e = {"id": c["id"], "aeMatchName": None, "aeLabel": label,
                 "unit": c.get("unit") or unit_of(label), "scale": 1,
                 "extension": c["id"].startswith("v3")}
            if c["type"] == "choice":
                e["options"] = c["options"]
            entry["params"].append(e)
    return entry

def main():
    entries = []
    for bundle in BUNDLES:
        bd = ROOT / "claude-src" / bundle
        for d in sorted(bd.iterdir()):
            if not (d / "plugin.json").exists():
                continue
            m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
            if m["kind"] == "shader":
                name, n, how = transform_shader(d)
                print("shader %-28s %-28s %3d params %s" % (d.name, name, n, how))
            else:
                assert d.name in PANELS, d.name
                name, n, how = transform_panel(d)
                print("panel  %-28s %-28s %3d controls %s" % (d.name, name, n, how))
            entries.append(aep_entry(bundle, d))
    out = ROOT / "docs" / "aep" / "_frag_scripts_c.json"
    out.write_text(json.dumps(entries, indent=1, ensure_ascii=False), encoding="utf-8")
    print("aep fragment:", out, len(entries), "entries")

if __name__ == "__main__":
    main()
