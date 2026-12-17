"""Workflow launchers: kbar, MoBar, Reach Pro, Motion Tools Pro, PrimeTools (AureaScript panels).

All five share the WF command registry (ws_common). kbar is a set of user-built toolbars (built-in tools, effects,
expressions, new layers, property values, saved animations); MoBar is a fixed toolbar of workspaces with a tool
search, a number counter and a typewriter; Reach Pro is a search palette over tools, expressions, the user's
snippets and saved animations with favourites and recents; Motion Tools Pro is a grid command centre with
workspaces, a sync mode, property collections and control nulls; PrimeTools is a one-click panel for creating
layers, placing them and adding the common effects.
"""
from px_common import fx
from ws_common import WF_JS, controls, command_list, MEASURE_OPTS, SCOPE_OPTS, PROP_IDS, PROP_LABELS

EFFECTS = []
CMDS = command_list()
CMD_IDS = [c[0] for c in CMDS]
PERM = {"clipboard": True}


def panel_fx(slug, name, orig, desc, script, panels, actions, permissions=None):
    return fx(slug, name, orig, "Workflow", desc, [], [], kind="panel", script=script,
              ui={"panels": panels, "actions": actions}, permissions=permissions or {})


# ================================================================================================= kbar
KB_N = 24
KB_JS = r"""
// ---- kbar ----
var KB_TYPES = ["Built-in Tool", "Apply Effect", "Expression", "New Layer", "Set Property Value", "Saved Animation"];
var KB_LAYERS = ["Text", "Solid", "Shape", "Null", "Camera", "Light"];
var KB_PROPS = ["position", "scale", "rotation", "opacity", "anchorPoint"];
var kbSel = {item: null, cmd: null, bar: null};
function kbDefault() {
    var mk = function (cmd) { var c = wfCmdByID(cmd); return {label: c ? c.label : cmd, type: 0, cmd: cmd}; };
    return {cur: 0, bars: [
        {name: "Animate", items: ["easyEase", "easeIn", "easeOut", "linear", "hold", "stagger", "sequence", "reverseKeys", "keyAll", "x_wiggle", "x_loopCycle", "x_inertia"].map(mk)},
        {name: "Layout", items: ["center", "anchorCenter", "alignL", "alignH", "alignR", "alignT", "alignV", "alignB", "distH", "distV", "nullParent", "fitComp2"].map(mk)},
        {name: "Create", items: [mk("addText"), mk("addShape"), mk("addSolid"), mk("addNull"), mk("addCamera"), mk("addLight"),
                                {label: "Blur", type: 1, key: "aurea.blur.gaussian"}, {label: "Glow", type: 1, key: "aurea.light.glow"}]}]};
}
function kbData() {
    var d = storage.get("kb.data", null);
    if (!d || !Array.isArray(d.bars) || !d.bars.length) { d = kbDefault(); storage.set("kb.data", d); }
    if (!(d.cur >= 0 && d.cur < d.bars.length)) d.cur = 0;
    return d;
}
function kbSave(d) { storage.set("kb.data", d); }
function kbBar(d) { d = d || kbData(); return d.bars[d.cur]; }
function kbRefresh() {
    var d = kbData(), bar = kbBar(d);
    ui.setText("kbTitle", bar.name + "  (" + (d.cur + 1) + " / " + d.bars.length + ")");
    for (var i = 0; i < KB_SLOTS; i++) {
        var it = bar.items[i];
        ui.setVisible("kbB" + i, !!it);
        if (it) ui.setLabel("kbB" + i, it.label || ("Button " + (i + 1)));
    }
    ui.setItems("kbItems", bar.items.map(function (it, i) { return {id: String(i), label: (i + 1) + ". " + it.label, detail: KB_TYPES[it.type] + kbDetail(it)}; }));
    ui.setItems("kbBars", d.bars.map(function (b, i) { return {id: String(i), label: b.name, detail: b.items.length + " buttons" + (i === d.cur ? " (shown)" : "")}; }));
}
function kbDetail(it) {
    if (it.type === 0) { var c = wfCmdByID(it.cmd); return ": " + (c ? c.group + " / " + c.label : it.cmd); }
    if (it.type === 1) return ": " + it.key;
    if (it.type === 2) return ": " + (it.prop || "position") + " = " + String(it.code || "").slice(0, 40);
    if (it.type === 3) return ": " + KB_LAYERS[it.layer || 0];
    if (it.type === 4) return ": " + (it.prop || "position") + " = " + it.value;
    if (it.type === 5) return ": " + (it.anim ? it.anim.name + ", " + Object.keys(it.anim.props).length + " properties" : "empty");
    return "";
}
function kbOpened() { kbFillCmds(""); kbRefresh(); }
function kbFillCmds(q) { ui.setItems("kbCmdList", wfSearch(q).map(function (x) { return {id: x.id.slice(4), label: x.label, detail: x.detail}; })); }
function kbCmdSearch(v) { kbFillCmds(v); }
function kbOnCmd(id) { kbSel.cmd = id; var c = wfCmdByID(id); if (c && !ui.get("kbLabel")) ui.set("kbLabel", c.label); }
function kbPress(i) {
    var it = kbBar().items[i];
    if (!it) return;
    try { kbExec(it); } catch (err) { bxFail(err); }
}
function kbExec(it) {
    var c = wfComp();
    if (it.type === 0) return wfRun(it.cmd);
    if (it.type === 1) { var n = wfAddEffect(it.key); return wfMsg(it.label + " on " + n + " layer(s)"); }
    if (it.type === 2) { var e = wfApplyExpr(it.prop || "position", it.code || ""); return wfMsg(e ? "Expression error, " + e : it.label + ": applied"); }
    if (it.type === 3) {
        var L = it.layer || 0, l;
        if (L === 0) l = c.layers.addText(it.value || "Text");
        else if (L === 1) l = c.layers.addSolid(wfHexToRgb(it.color || "#333338"), it.label || "Solid", c.width, c.height);
        else if (L === 2) l = c.layers.addShape(it.value || "roundedSquare");
        else if (L === 3) l = c.layers.addNull(false);
        else if (L === 4) l = c.layers.addCamera();
        else l = c.layers.addLight(it.value || "point");
        return wfMsg("Added " + (l && l.name ? l.name : KB_LAYERS[L]));
    }
    if (it.type === 4) {
        var ls = wfSel(1);
        ls.forEach(function (lay) { var p = wfTProp(lay, it.prop || "position"); if (p) wfSet(p, wfParseValue(it.value, wfGet(p))); });
        return wfMsg(it.label + ": " + ls.length + " layer(s)");
    }
    if (it.type === 5) {
        if (!it.anim) throw new Error("This button has no animation yet. Capture one in the editor.");
        var n2 = wfApplyAnim(it.anim, wfSel(1), c.time, it.relative !== false, 1);
        return wfMsg(it.label + ": " + n2 + " properties");
    }
}
// ---- editor
function kbOnItem(id) {
    kbSel.item = id === null ? null : Number(id);
    var it = kbSel.item === null ? null : kbBar().items[kbSel.item];
    if (!it) return;
    ui.set("kbLabel", it.label || "");
    ui.set("kbType", it.type || 0);
    ui.set("kbKey", it.key || "");
    ui.set("kbProp", Math.max(0, KB_PROPS.indexOf(it.prop || "position")));
    ui.set("kbCode", it.code || "");
    ui.set("kbLayerType", it.layer || 0);
    ui.set("kbValue", it.value || "");
    ui.set("kbRelative", it.relative !== false);
    kbSel.cmd = it.cmd || null;
    kbShowFields();
}
function kbShowFields() {
    var t = Number(ui.get("kbType"));
    ui.setVisible("kbSecCmd", t === 0);
    ui.setVisible("kbKey", t === 1);
    ui.setVisible("kbProp", t === 2 || t === 4);
    ui.setVisible("kbCode", t === 2);
    ui.setVisible("kbLayerType", t === 3);
    ui.setVisible("kbValue", t === 3 || t === 4);
    ui.setVisible("kbRowAnim", t === 5);
    ui.setVisible("kbRelative", t === 5);
}
function kbTypeChanged() { kbShowFields(); }
function kbFromFields(old) {
    var t = Number(ui.get("kbType"));
    var it = {type: t, label: String(ui.get("kbLabel") || "").trim()};
    if (t === 0) {
        var id = kbSel.cmd || (old && old.cmd);
        if (!id) throw new Error("Choose a tool in the list.");
        it.cmd = id;
        if (!it.label) it.label = wfCmdByID(id).label;
    } else if (t === 1) {
        it.key = String(ui.get("kbKey") || "").trim();
        if (!it.key) throw new Error("Type the effect key, for example aurea.blur.gaussian.");
    } else if (t === 2) {
        it.prop = KB_PROPS[Number(ui.get("kbProp"))]; it.code = String(ui.get("kbCode") || "");
        if (!it.code.trim()) throw new Error("Type the expression.");
    } else if (t === 3) {
        it.layer = Number(ui.get("kbLayerType")); it.value = String(ui.get("kbValue") || "");
    } else if (t === 4) {
        it.prop = KB_PROPS[Number(ui.get("kbProp"))]; it.value = String(ui.get("kbValue") || "");
        wfParseValue(it.value, it.prop === "rotation" || it.prop === "opacity" ? 0 : [0, 0]);
    } else if (t === 5) {
        it.anim = old && old.anim ? old.anim : null; it.relative = !!ui.get("kbRelative");
    }
    if (!it.label) it.label = KB_TYPES[t];
    return it;
}
function kbAdd() {
    var d = kbData(), bar = kbBar(d);
    if (bar.items.length >= KB_SLOTS) throw new Error("A toolbar holds " + KB_SLOTS + " buttons. Make another toolbar.");
    bar.items.push(kbFromFields(null));
    kbSave(d); kbSel.item = bar.items.length - 1; kbRefresh();
}
function kbUpdate() {
    var d = kbData(), bar = kbBar(d);
    if (kbSel.item === null || !bar.items[kbSel.item]) throw new Error("Choose a button in the list.");
    bar.items[kbSel.item] = kbFromFields(bar.items[kbSel.item]);
    kbSave(d); kbRefresh();
}
function kbDelete() {
    var d = kbData(), bar = kbBar(d);
    if (kbSel.item === null || !bar.items[kbSel.item]) throw new Error("Choose a button in the list.");
    bar.items.splice(kbSel.item, 1); kbSel.item = null; kbSave(d); kbRefresh();
}
function kbMove(dir) {
    var d = kbData(), bar = kbBar(d), i = kbSel.item;
    if (i === null || !bar.items[i]) throw new Error("Choose a button in the list.");
    var j = i + dir;
    if (j < 0 || j >= bar.items.length) return;
    var q = bar.items[i]; bar.items[i] = bar.items[j]; bar.items[j] = q;
    kbSel.item = j; kbSave(d); kbRefresh();
}
function kbUp() { kbMove(-1); }
function kbDown() { kbMove(1); }
function kbCapture() {
    var d = kbData(), bar = kbBar(d);
    var l = wfSel(1)[0];
    var a = wfCaptureAnim(l, false);
    if (!Object.keys(a.props).length) throw new Error("The selected layer has no transform keyframes or expressions.");
    var it = kbSel.item !== null && bar.items[kbSel.item] && bar.items[kbSel.item].type === 5 ? bar.items[kbSel.item] : null;
    if (!it) {
        if (bar.items.length >= KB_SLOTS) throw new Error("The toolbar is full.");
        it = {type: 5, label: String(ui.get("kbLabel") || "").trim() || ("Anim " + l.name).slice(0, 24), relative: !!ui.get("kbRelative")};
        bar.items.push(it); kbSel.item = bar.items.length - 1;
    }
    it.anim = a;
    kbSave(d); kbRefresh();
    wfMsg("Captured " + Object.keys(a.props).length + " properties, " + a.length.toFixed(2) + " s");
}
// ---- toolbars
function kbOnBar(id) { kbSel.bar = id === null ? null : Number(id); if (kbSel.bar !== null) ui.set("kbBarName", kbData().bars[kbSel.bar].name); }
function kbShowBar() { var d = kbData(); if (kbSel.bar === null) throw new Error("Choose a toolbar."); d.cur = kbSel.bar; kbSave(d); kbSel.item = null; kbRefresh(); }
function kbNextBar() { var d = kbData(); d.cur = (d.cur + 1) % d.bars.length; kbSave(d); kbSel.item = null; kbRefresh(); }
function kbPrevBar() { var d = kbData(); d.cur = (d.cur + d.bars.length - 1) % d.bars.length; kbSave(d); kbSel.item = null; kbRefresh(); }
function kbNewBar() {
    var d = kbData();
    if (d.bars.length >= 16) throw new Error("Up to 16 toolbars.");
    d.bars.push({name: String(ui.get("kbBarName") || "").trim() || ("Toolbar " + (d.bars.length + 1)), items: []});
    d.cur = d.bars.length - 1; kbSave(d); kbRefresh();
}
function kbRenameBar() {
    var d = kbData(), i = kbSel.bar === null ? d.cur : kbSel.bar, n = String(ui.get("kbBarName") || "").trim();
    if (!n) throw new Error("Type a name.");
    d.bars[i].name = n; kbSave(d); kbRefresh();
}
function kbDeleteBar() {
    var d = kbData(), i = kbSel.bar === null ? d.cur : kbSel.bar;
    if (d.bars.length < 2) throw new Error("Keep at least one toolbar.");
    d.bars.splice(i, 1); d.cur = 0; kbSel.bar = null; kbSave(d); kbRefresh();
}
function kbExport() {
    var d = kbData();
    var all = !!ui.get("kbExportAll");
    var out = {format: "kbar-aurea", version: 1, bars: all ? d.bars : [kbBar(d)]};
    clipboard.writeText(JSON.stringify(out, null, 1));
    wfMsg("Copied " + out.bars.length + " toolbar(s) to the clipboard.");
}
function kbImport() {
    var t = clipboard.readText(), o = null;
    try { o = JSON.parse(t); } catch (err) { throw new Error("The clipboard does not hold toolbar JSON."); }
    if (!o || o.format !== "kbar-aurea" || !Array.isArray(o.bars)) throw new Error("The clipboard does not hold toolbar JSON.");
    var d = kbData(), n = 0;
    o.bars.forEach(function (b) {
        if (d.bars.length >= 16 || !b || !Array.isArray(b.items)) return;
        d.bars.push({name: String(b.name || "Imported").slice(0, 40), items: b.items.slice(0, KB_SLOTS).filter(function (it) { return it && typeof it.type === "number" && it.type >= 0 && it.type < KB_TYPES.length; })});
        n++;
    });
    kbSave(d); kbRefresh();
    wfMsg("Imported " + n + " toolbar(s).");
}
function kbReset() { storage.set("kb.data", kbDefault()); kbSel.item = null; kbRefresh(); }
function kbScope(v) { wfOpt.keyScope = Number(v); wfSaveOpt(); }
function kbMeasure(v) { wfOpt.measure = Number(v); wfSaveOpt(); }
"""


def kbar():
    c = controls()
    BT, T, CH, L, LB, ROW, SEC, TG, TABS = c["BT"], c["T"], c["CH"], c["L"], c["LB"], c["ROW"], c["SEC"], c["TG"], c["TABS"]
    press = "\n".join(f"function kbP{i}() {{ kbPress({i}); }}" for i in range(KB_N))
    script = WF_JS + f"\nvar KB_SLOTS = {KB_N};\n" + KB_JS + press
    rows = [ROW(f"kbR{r}", *[BT(f"kbB{r * 4 + k}", f"Button {r * 4 + k + 1}", f"kbP{r * 4 + k}") for k in range(4)])
            for r in range(KB_N // 4)]
    bar = SEC("kbTabBar", "Toolbar",
              ROW("kbNav", BT("kbPrev", "Previous", "kbPrevBar"), LB("kbTitle", ""), BT("kbNext", "Next", "kbNextBar")),
              *rows,
              SEC("kbSecOpt", "Options",
                  CH("kbKeyScope", "Keyframe Tools Act On", ["Every Key Of The Selected Layers", "Keys At The Playhead"], 0, onChange="kbScope"),
                  CH("kbMeasureC", "Layer Bounds", MEASURE_OPTS, 0, onChange="kbMeasure"), collapsed=True))
    edit = SEC("kbTabEdit", "Edit Buttons",
               L("kbItems", "Buttons Of This Toolbar", "kbOnItem"),
               ROW("kbRowE1", BT("kbUpB", "Move Up", "kbUp"), BT("kbDownB", "Move Down", "kbDown"), BT("kbDel", "Delete", "kbDelete", "danger")),
               T("kbLabel", "Button Label", "", "Shown on the button"),
               CH("kbType", "Button Does", ["Built-in Tool", "Apply Effect", "Expression", "New Layer", "Set Property Value", "Saved Animation"], 0, onChange="kbTypeChanged"),
               SEC("kbSecCmd", "Tool",
                   T("kbCmdQ", "Search Tools", "", "ease, align, wiggle...", onChange="kbCmdSearch"),
                   L("kbCmdList", "Tools", "kbOnCmd")),
               T("kbKey", "Effect Key", "aurea.blur.gaussian", "aurea.blur.gaussian or a plugin id"),
               CH("kbProp", "Property", PROP_LABELS, 0),
               T("kbCode", "Expression", "", "wiggle(2, 30)", multiline=True, maxLength=10000),
               CH("kbLayerType", "Layer", ["Text", "Solid", "Shape", "Null", "Camera", "Light"], 0),
               T("kbValue", "Value Or Text", "", "960, 540 / 100 / shape name / text"),
               ROW("kbRowAnim", BT("kbCap", "Capture From Selected Layer", "kbCapture", "primary")),
               TG("kbRelative", "Apply Relative To The Layer's Position", True),
               ROW("kbRowE2", BT("kbAddB", "Add As New Button", "kbAdd", "primary"), BT("kbUpd", "Save Changes", "kbUpdate")))
    bars = SEC("kbTabBars", "Toolbars",
               L("kbBars", "Toolbars", "kbOnBar"),
               T("kbBarName", "Toolbar Name", "", "Name"),
               ROW("kbRowB1", BT("kbShow", "Show", "kbShowBar", "primary"), BT("kbNew", "New", "kbNewBar"), BT("kbRen", "Rename", "kbRenameBar")),
               BT("kbDelBar", "Delete Toolbar", "kbDeleteBar", "danger"),
               SEC("kbSecShare", "Share",
                   TG("kbExportAll", "Copy Every Toolbar", False),
                   ROW("kbRowB2", BT("kbExp", "Copy JSON", "kbExport"), BT("kbImp", "Paste JSON", "kbImport")),
                   BT("kbRst", "Reset To The Starter Toolbars", "kbReset", "danger"), collapsed=True))
    panels = [{"id": "kbMain", "title": "kbar", "icon": "bolt", "placement": ["editor.panel"], "onOpen": "kbOpened",
               "controls": [TABS("kbTabs", bar, edit, bars)]}]
    actions = [{"id": "kbOpen", "title": "kbar", "placement": "editor.menu", "panel": "kbMain"},
               {"id": "kbBarA", "title": "kbar", "placement": "layer.toolbar", "icon": "bolt", "panel": "kbMain"}]
    return panel_fx("kbar", "kbar", "kbar",
                    "User-built toolbars: up to 16 toolbars of 24 buttons. A button runs a built-in tool (70: ease,"
                    " timing, alignment, layers, expressions, effects, text), applies an effect by key, writes an"
                    " expression, creates a layer, sets a property value or applies a captured animation. Edit, order,"
                    " copy and paste toolbars as JSON.", script, panels, actions, PERM)


EFFECTS.append(kbar())


# ================================================================================================= MoBar
MB_JS = r"""
// ---- MoBar ----
function mbOpened() {
    ui.set("mbKeyScope", wfOpt.keyScope || 0); ui.set("mbMeasure", wfOpt.measure || 0);
    ui.set("mbStagger", wfOpt.staggerFrames || 2); ui.set("mbAlignTo", wfOpt.alignTarget || 0);
    ui.set("mbExprProp", Math.max(0, ["position", "scale", "rotation", "opacity", "anchorPoint"].indexOf(wfOpt.exprProp || "position")));
    mbSearch(String(ui.get("mbQuery") || "")); mbRecent();
}
function mbOpt(k, v) { wfOpt[k] = v; wfSaveOpt(); }
function mbScope(v) { mbOpt("keyScope", Number(v)); }
function mbMeasureC(v) { mbOpt("measure", Number(v)); }
function mbStaggerC(v) { mbOpt("staggerFrames", Number(v)); }
function mbAlignC(v) { mbOpt("alignTarget", Number(v)); }
function mbExprC(v) { mbOpt("exprProp", ["position", "scale", "rotation", "opacity", "anchorPoint"][Number(v)]); }
function mbGo(id) { try { wfRun(id); mbRecent(); } catch (err) { bxFail(err); } }
function mbSearch(q) { ui.setItems("mbResults", wfSearch(q)); }
function mbPick(id) { if (id && ui.get("mbRunOnPick")) mbGo(id.slice(4)); else mbSelected = id; }
var mbSelected = null;
function mbRunPicked() { if (!mbSelected) throw new Error("Choose a tool in the list."); mbGo(mbSelected.slice(4)); }
function mbRecent() {
    var r = storage.get("wf.recent", []);
    ui.setItems("mbRecentList", (Array.isArray(r) ? r : []).map(function (id) { var c = wfCmdByID(id); return c ? {id: "cmd:" + id, label: c.label, detail: c.group} : null; }).filter(function (x) { return x; }));
}
function mbCounter() {
    var c = wfComp();
    var n = wfCounter({t0: c.time, dur: Math.max(wfFrame(), Number(ui.get("mbCntDur"))), start: Number(ui.get("mbCntFrom")), end: Number(ui.get("mbCntTo")),
        decimals: Math.round(Number(ui.get("mbCntDec"))), sep: ["", ",", ".", " "][Number(ui.get("mbCntSep"))], dp: Number(ui.get("mbCntSep")) === 2 ? "," : ".",
        prefix: String(ui.get("mbCntPre") || ""), suffix: String(ui.get("mbCntSuf") || ""), ease: Number(ui.get("mbCntEase"))});
    wfMsg("Counter on " + n + " text layer(s)");
}
function mbType() {
    var c = wfComp();
    var n = wfTypewriter({t0: c.time, rate: Number(ui.get("mbTypeRate")), byWord: Number(ui.get("mbTypeUnit")) === 1,
        cursor: String(ui.get("mbTypeCursor") || ""), blink: Number(ui.get("mbTypeBlink")), blinks: Math.round(Number(ui.get("mbTypeBlinks")))});
    wfMsg("Typewriter on " + n + " text layer(s)");
}
"""

MB_TABS = [("Animate", ["Keyframes", "Timing"]), ("Layers", ["Layers", "Create"]), ("Align", ["Align"]),
           ("Expressions", ["Expressions", "Effects"]), ("Text", ["Text"])]


def mobar():
    c = controls()
    BT, T, CH, L, LB, ROW, SEC, TG, TABS, SL, RU = (c[k] for k in ("BT", "T", "CH", "L", "LB", "ROW", "SEC", "TG", "TABS", "SL", "RU"))
    fns = "\n".join(f"function mbC_{cid}() {{ mbGo(\"{cid}\"); }}" for cid in CMD_IDS)
    script = WF_JS + MB_JS + fns
    tabs = []
    for ti, (title, groups) in enumerate(MB_TABS):
        kids = []
        for g in groups:
            ids = [cc for cc in CMDS if cc[1] == g]
            rows = [ROW(f"mbR{ti}_{g}_{r}", *[BT(f"mbB_{cid}", lab, f"mbC_{cid}") for cid, _, lab in ids[r:r + 3]])
                    for r in range(0, len(ids), 3)]
            kids.append(SEC(f"mbS{ti}_{g}", g, *rows))
        if title == "Animate":
            kids.append(SEC("mbSecAnimOpt", "Settings",
                            CH("mbKeyScope", "Keyframe Tools Act On", ["Every Key Of The Selected Layers", "Keys At The Playhead"], 0, onChange="mbScope"),
                            SL("mbStagger", "Stagger (frames)", 0, 60, 2, 1, onChange="mbStaggerC"), collapsed=True))
        if title == "Layers" or title == "Align":
            pass
        if title == "Align":
            kids.append(SEC("mbSecAlignOpt", "Settings",
                            CH("mbAlignTo", "Align To", ["Selection", "Composition", "Title Safe", "Action Safe", "First Selected Layer", "Last Selected Layer"], 0, onChange="mbAlignC"),
                            CH("mbMeasure", "Layer Bounds", MEASURE_OPTS, 0, onChange="mbMeasureC")))
        if title == "Expressions":
            kids.append(SEC("mbSecExprOpt", "Settings",
                            CH("mbExprProp", "Property For General Expressions", PROP_LABELS, 0, onChange="mbExprC")))
        if title == "Text":
            kids.append(SEC("mbSecCounter", "Number Counter",
                            ROW("mbCntR1", RU("mbCntFrom", "From", 0), RU("mbCntTo", "To", 1000)),
                            ROW("mbCntR2", RU("mbCntDur", "Duration", 2, "s", 0, min=0.04), SL("mbCntDec", "Decimals", 0, 4, 0, 1)),
                            ROW("mbCntR3", T("mbCntPre", "Prefix", "", "$"), T("mbCntSuf", "Suffix", "", "%")),
                            CH("mbCntSep", "Thousands", ["None", "1,000.0", "1.000,0", "1 000.0"], 1),
                            CH("mbCntEase", "Easing", ["Linear", "Ease In And Out", "Ease Out", "Ease In"], 2),
                            BT("mbCntGo", "Make Counter From The Playhead", "mbCounter", "primary")))
            kids.append(SEC("mbSecType", "Typewriter",
                            CH("mbTypeUnit", "Reveal", ["Characters", "Words"], 0),
                            SL("mbTypeRate", "Units Per Second", 1, 60, 15, 0),
                            T("mbTypeCursor", "Cursor", "|", "| or _ or empty"),
                            ROW("mbTypeR", SL("mbTypeBlink", "Blinks Per Second", 0, 6, 2, 0), SL("mbTypeBlinks", "Blinks After", 0, 20, 3, 1)),
                            BT("mbTypeGo", "Type From The Playhead", "mbType", "primary")))
        tabs.append(SEC(f"mbTab{ti}", title, *kids))
    tabs.append(SEC("mbTabSearch", "Search",
                    T("mbQuery", "Search Tools", "", "type: ease, centre, wiggle...", onChange="mbSearch"),
                    TG("mbRunOnPick", "Run When Picked", True),
                    L("mbResults", "Tools", "mbPick"),
                    BT("mbRunB", "Run Chosen Tool", "mbRunPicked", "primary"),
                    L("mbRecentList", "Recent", "mbPick")))
    panels = [{"id": "mbMain", "title": "MoBar", "icon": "sliders", "placement": ["editor.panel"], "onOpen": "mbOpened",
               "controls": [TABS("mbTabs", *tabs)]}]
    actions = [{"id": "mbOpen", "title": "MoBar", "placement": "editor.menu", "panel": "mbMain"},
               {"id": "mbBarA", "title": "MoBar", "placement": "layer.toolbar", "icon": "sliders", "panel": "mbMain"},
               {"id": "mbEase", "title": "MoBar: Easy Ease", "placement": "layer.menu", "call": "mbC_easyEase"},
               {"id": "mbCenter", "title": "MoBar: Centre In Comp", "placement": "layer.menu", "call": "mbC_center"}]
    return panel_fx("mobar", "MoBar", "MoBar",
                    "A toolbar of workspaces (Animate, Layers, Align, Expressions, Text) with 70 one-click tools, a tool"
                    " search with recents, a number counter (range, decimals, separators, prefix, suffix, easing) and a"
                    " typewriter (characters or words, cursor with blinking).", script, panels, actions)


EFFECTS.append(mobar())


# ================================================================================================= Reach Pro
RP_JS = r"""
// ---- Reach Pro ----
var rpChosen = null;
function rpSnips() { var s = storage.get("rp.snips", []); return Array.isArray(s) ? s : []; }
function rpAnims() { var s = storage.get("rp.anims", []); return Array.isArray(s) ? s : []; }
function rpFavs() { var s = storage.get("rp.favs", []); return Array.isArray(s) ? s : []; }
function rpPool(cat) {
    var c = Number(cat), out = [];
    if (c === 0 || c === 1) out = out.concat(WF_CMDS.map(function (x) { return {id: "cmd:" + x.id, label: x.label, detail: "Tool, " + x.group}; }));
    if (c === 0 || c === 2) out = out.concat(WF_EXPR.map(function (x) { return {id: "exp:" + x.id, label: x.label, detail: "Expression" + (x.prop ? ", " + WF_TLABEL[x.prop] : "")}; }));
    if (c === 0 || c === 3) out = out.concat(rpSnips().map(function (x, i) { return {id: "snp:" + i, label: x.name, detail: "Snippet, " + WF_TLABEL[x.prop]}; }));
    if (c === 0 || c === 4) out = out.concat(rpAnims().map(function (x, i) { return {id: "ani:" + i, label: x.name, detail: "Animation, " + x.anim.length.toFixed(2) + " s"}; }));
    return out;
}
function rpFind(q, cat) {
    q = String(q || "").toLowerCase().trim();
    var pool = rpPool(cat);
    if (!q) return pool.slice(0, 200);
    var words = q.split(" ").filter(function (w) { return w; });
    var favs = rpFavs();
    var sc = [];
    pool.forEach(function (it) {
        var hay = (it.label + " " + it.detail).toLowerCase(), s = 0, ok = true;
        // initials: "ee" finds Easy Ease
        var ini = it.label.split(" ").map(function (w) { return w.charAt(0).toLowerCase(); }).join("");
        words.forEach(function (w) {
            var i = hay.indexOf(w);
            if (i < 0) { if (ini.indexOf(w) === 0) s += 4; else ok = false; }
            else s += (i === 0 ? 5 : (hay.charAt(i - 1) === " " ? 3 : 1));
        });
        if (favs.indexOf(it.id) >= 0) s += 2;
        if (ok) sc.push({it: it, s: s});
    });
    sc.sort(function (a, b) { return b.s - a.s; });
    return sc.slice(0, 200).map(function (x) { return x.it; });
}
function rpOpened() { rpQuery(String(ui.get("rpQ") || "")); rpLists(); }
function rpQuery(q) { ui.setItems("rpResults", rpFind(q, ui.get("rpCat"))); }
function rpCatC() { rpQuery(String(ui.get("rpQ") || "")); }
function rpLabelOf(id) {
    var p = rpPool(0);
    for (var i = 0; i < p.length; i++) if (p[i].id === id) return p[i];
    return null;
}
function rpLists() {
    ui.setItems("rpFavList", rpFavs().map(rpLabelOf).filter(function (x) { return x; }));
    var r = storage.get("rp.recent", []);
    ui.setItems("rpRecentList", (Array.isArray(r) ? r : []).map(rpLabelOf).filter(function (x) { return x; }));
    ui.setItems("rpSnipList", rpSnips().map(function (x, i) { return {id: String(i), label: x.name, detail: WF_TLABEL[x.prop] + ": " + x.code.slice(0, 40)}; }));
    ui.setItems("rpAnimList", rpAnims().map(function (x, i) { return {id: String(i), label: x.name, detail: Object.keys(x.anim.props).join(", ")}; }));
}
function rpPick(id) { rpChosen = id; if (id && ui.get("rpRunOnPick")) rpExec(id); }
function rpRun() { if (!rpChosen) throw new Error("Choose an entry in the list."); rpExec(rpChosen); }
function rpExec(id) {
    try {
        var kind = id.slice(0, 3), key = id.slice(4), prop = ["position", "scale", "rotation", "opacity", "anchorPoint"][Number(ui.get("rpProp"))];
        if (kind === "cmd") wfRun(key);
        else if (kind === "exp") { var e = wfExprByID(key); var err = wfApplyExpr(e.prop || prop, e.code); wfMsg(err ? "Expression error, " + err : e.label + " applied"); }
        else if (kind === "snp") { var s = rpSnips()[Number(key)]; var er = wfApplyExpr(s.prop, s.code); wfMsg(er ? "Expression error, " + er : s.name + " applied"); }
        else if (kind === "ani") { var a = rpAnims()[Number(key)]; var n = wfApplyAnim(a.anim, wfSel(1), wfComp().time, !!ui.get("rpRelative"), Number(ui.get("rpSpeed")) / 100); wfMsg(a.name + ": " + n + " properties"); }
        var r = storage.get("rp.recent", []);
        if (!Array.isArray(r)) r = [];
        storage.set("rp.recent", [id].concat(r.filter(function (x) { return x !== id; })).slice(0, 15));
        rpLists();
    } catch (err) { bxFail(err); }
}
function rpFav() {
    if (!rpChosen) throw new Error("Choose an entry in the list.");
    var f = rpFavs();
    if (f.indexOf(rpChosen) >= 0) f = f.filter(function (x) { return x !== rpChosen; }); else f.unshift(rpChosen);
    storage.set("rp.favs", f.slice(0, 40)); rpLists();
}
var rpSnipSel = null, rpAnimSel = null;
function rpOnSnip(id) {
    rpSnipSel = id === null ? null : Number(id);
    var s = rpSnipSel === null ? null : rpSnips()[rpSnipSel];
    if (s) { ui.set("rpSnipName", s.name); ui.set("rpSnipCode", s.code); ui.set("rpSnipProp", Math.max(0, ["position", "scale", "rotation", "opacity", "anchorPoint"].indexOf(s.prop))); }
}
function rpSnipSave() {
    var name = String(ui.get("rpSnipName") || "").trim(), code = String(ui.get("rpSnipCode") || "");
    if (!name || !code.trim()) throw new Error("Type a name and the expression.");
    var s = rpSnips(), it = {name: name, code: code, prop: ["position", "scale", "rotation", "opacity", "anchorPoint"][Number(ui.get("rpSnipProp"))]};
    if (rpSnipSel !== null && s[rpSnipSel] && s[rpSnipSel].name === name) s[rpSnipSel] = it; else s.push(it);
    storage.set("rp.snips", s); rpLists();
}
function rpSnipFromLayer() {
    var l = wfSel(1)[0], prop = ["position", "scale", "rotation", "opacity", "anchorPoint"][Number(ui.get("rpSnipProp"))];
    var p = wfTProp(l, prop), e = p ? (p.expression || "") : "";
    if (!e) throw new Error("The selected layer has no expression on " + WF_TLABEL[prop] + ".");
    ui.set("rpSnipCode", e);
}
function rpSnipDelete() { var s = rpSnips(); if (rpSnipSel === null || !s[rpSnipSel]) throw new Error("Choose a snippet."); s.splice(rpSnipSel, 1); rpSnipSel = null; storage.set("rp.snips", s); rpLists(); }
function rpOnAnim(id) { rpAnimSel = id === null ? null : Number(id); var a = rpAnimSel === null ? null : rpAnims()[rpAnimSel]; if (a) ui.set("rpAnimName", a.name); }
function rpAnimSave() {
    var l = wfSel(1)[0], a = wfCaptureAnim(l, false);
    if (!Object.keys(a.props).length) throw new Error("The selected layer has no transform keyframes or expressions.");
    var list = rpAnims();
    list.push({name: String(ui.get("rpAnimName") || "").trim() || ("Animation of " + l.name), anim: a});
    storage.set("rp.anims", list); rpLists();
    wfMsg("Saved " + Object.keys(a.props).length + " properties");
}
function rpAnimDelete() { var s = rpAnims(); if (rpAnimSel === null || !s[rpAnimSel]) throw new Error("Choose an animation."); s.splice(rpAnimSel, 1); rpAnimSel = null; storage.set("rp.anims", s); rpLists(); }
function rpExport() {
    clipboard.writeText(JSON.stringify({format: "reach-aurea", version: 1, snippets: rpSnips(), animations: rpAnims(), favourites: rpFavs()}, null, 1));
    wfMsg("Library copied to the clipboard.");
}
function rpImport() {
    var o = null;
    try { o = JSON.parse(clipboard.readText()); } catch (err) { o = null; }
    if (!o || o.format !== "reach-aurea") throw new Error("The clipboard does not hold a Reach library.");
    var s = rpSnips().concat(Array.isArray(o.snippets) ? o.snippets.filter(function (x) { return x && x.name && x.code; }) : []);
    var a = rpAnims().concat(Array.isArray(o.animations) ? o.animations.filter(function (x) { return x && x.anim && x.anim.props; }) : []);
    storage.set("rp.snips", s); storage.set("rp.anims", a); rpLists();
    wfMsg("Library now has " + s.length + " snippets and " + a.length + " animations.");
}
"""


def reach_pro():
    c = controls()
    BT, T, CH, L, ROW, SEC, TG, TABS, SL = (c[k] for k in ("BT", "T", "CH", "L", "ROW", "SEC", "TG", "TABS", "SL"))
    script = WF_JS + RP_JS
    find = SEC("rpTabFind", "Search",
               T("rpQ", "Search", "", "type a few letters: ee, centre, loop...", onChange="rpQuery"),
               CH("rpCat", "Look In", ["Everything", "Tools", "Expressions", "My Snippets", "My Animations"], 0, onChange="rpCatC"),
               L("rpResults", "Results", "rpPick"),
               ROW("rpRow1", BT("rpRunB", "Run", "rpRun", "primary"), BT("rpFavB", "Favourite On / Off", "rpFav")),
               TG("rpRunOnPick", "Run When Picked", False),
               SEC("rpSecOpt", "Options",
                   CH("rpProp", "Property For General Expressions", PROP_LABELS, 0),
                   TG("rpRelative", "Animations: Relative To The Layer", True),
                   SL("rpSpeed", "Animations: Speed (%)", 25, 400, 100, 0), collapsed=True),
               L("rpFavList", "Favourites", "rpPick"),
               L("rpRecentList", "Recent", "rpPick"))
    snips = SEC("rpTabSnip", "Snippets",
                L("rpSnipList", "My Expression Snippets", "rpOnSnip"),
                T("rpSnipName", "Name", "", "Name"),
                CH("rpSnipProp", "Property", PROP_LABELS, 0),
                T("rpSnipCode", "Expression", "", "", multiline=True, maxLength=10000),
                ROW("rpRowS", BT("rpSnipSaveB", "Save Snippet", "rpSnipSave", "primary"), BT("rpSnipGet", "Read From Selected Layer", "rpSnipFromLayer"),
                    BT("rpSnipDel", "Delete", "rpSnipDelete", "danger")))
    anims = SEC("rpTabAnim", "Animations",
                L("rpAnimList", "My Animations", "rpOnAnim"),
                T("rpAnimName", "Name", "", "Name"),
                ROW("rpRowA", BT("rpAnimSaveB", "Save From Selected Layer", "rpAnimSave", "primary"), BT("rpAnimDel", "Delete", "rpAnimDelete", "danger")),
                ROW("rpRowL", BT("rpExp", "Copy Library", "rpExport"), BT("rpImp", "Paste Library", "rpImport")))
    panels = [{"id": "rpMain", "title": "Reach Pro", "icon": "eye", "placement": ["editor.panel", "editor.fullscreen"], "onOpen": "rpOpened",
               "controls": [TABS("rpTabs", find, snips, anims)]}]
    actions = [{"id": "rpOpen", "title": "Reach Pro", "placement": "editor.menu", "panel": "rpMain"},
               {"id": "rpBar", "title": "Reach Pro", "placement": "layer.toolbar", "icon": "eye", "panel": "rpMain"}]
    return panel_fx("reach-pro", "Reach Pro", "Reach Pro",
                    "Search palette: type a few letters (initials work) to find and run any of 70 tools, 12 expressions,"
                    " your own expression snippets and your saved animations (relative or absolute, with speed)."
                    " Favourites, recents, and a library you copy and paste between devices.", script, panels, actions, PERM)


EFFECTS.append(reach_pro())


# ================================================================================================= Motion Tools Pro
MT_N = 16
MT_JS = r"""
// ---- Motion Tools Pro ----
var MT_WS = {
    "Animation": ["easyEase", "easeIn", "easeOut", "expoEase", "linear", "hold", "reverseKeys", "keyAll", "stagger", "sequence", "x_wiggle", "x_loopCycle", "x_loopPing", "x_inertia", "nextKey", "prevKey"],
    "Organisation": ["sortX", "sortIn", "reverseOrder", "nullParent", "duplicate", "toggle3D", "toggleLock", "toggleVis", "trimIn", "trimOut", "moveIn", "fitComp", "fxOff", "fxOn", "clearExpr", "fxClear"],
    "Design": ["center", "anchorCenter", "anchorBottom", "fitComp2", "fillComp", "alignL", "alignH", "alignR", "alignT", "alignV", "alignB", "distH", "distV", "addText", "addShape", "addNull"]
};
var MT_WS_NAMES = ["Animation", "Organisation", "Design", "Custom"];
function mtCustom() { var c = storage.get("mt.custom", null); return Array.isArray(c) ? c : ["easyEase", "center", "x_wiggle", "nullParent"]; }
function mtIds() { var w = Number(storage.get("mt.ws", 0)) || 0; return w === 3 ? mtCustom() : MT_WS[MT_WS_NAMES[w]]; }
function mtOpened() { ui.set("mtWs", Number(storage.get("mt.ws", 0)) || 0); mtGrid(); mtCols(); mtFillCmds(""); }
function mtGrid() {
    var ids = mtIds();
    for (var i = 0; i < MT_SLOTS; i++) {
        var c = ids[i] ? wfCmdByID(ids[i]) : null;
        ui.setVisible("mtG" + i, !!c);
        if (c) ui.setLabel("mtG" + i, c.label);
    }
    ui.setItems("mtCustomList", mtCustom().map(function (id, i) { var c = wfCmdByID(id); return {id: String(i), label: c ? c.label : id, detail: c ? c.group : ""}; }));
}
function mtWsC(v) { storage.set("mt.ws", Number(v)); mtGrid(); }
function mtTap(i) { var id = mtIds()[i]; if (!id) return; try { wfRun(id); } catch (err) { bxFail(err); } }
function mtFillCmds(q) { ui.setItems("mtCmdList", wfSearch(q)); }
function mtCmdQ(v) { mtFillCmds(v); }
var mtCmdSel = null, mtCustSel = null;
function mtOnCmd(id) { mtCmdSel = id ? id.slice(4) : null; }
function mtOnCust(id) { mtCustSel = id === null ? null : Number(id); }
function mtCustAdd() { if (!mtCmdSel) throw new Error("Choose a tool."); var c = mtCustom(); if (c.length >= MT_SLOTS) throw new Error("The custom grid holds " + MT_SLOTS + " tools."); c.push(mtCmdSel); storage.set("mt.custom", c); mtGrid(); }
function mtCustDel() { var c = mtCustom(); if (mtCustSel === null || !c[mtCustSel]) throw new Error("Choose a tool of the custom grid."); c.splice(mtCustSel, 1); storage.set("mt.custom", c); mtCustSel = null; mtGrid(); }
function mtCustMove(d) { var c = mtCustom(), i = mtCustSel; if (i === null || !c[i + d]) return; var q = c[i]; c[i] = c[i + d]; c[i + d] = q; mtCustSel = i + d; storage.set("mt.custom", c); mtGrid(); }
function mtCustUp() { mtCustMove(-1); }
function mtCustDown() { mtCustMove(1); }
// ---- sync mode: the first selected layer leads
var MT_SYNC = [["mtSyncPos", "position"], ["mtSyncScale", "scale"], ["mtSyncRot", "rotation"], ["mtSyncOp", "opacity"], ["mtSyncAnc", "anchorPoint"]];
function mtSyncProps() { return MT_SYNC.filter(function (s) { return ui.get(s[0]); }).map(function (s) { return s[1]; }); }
function mtSync() {
    var ls = wfSortByIndex(wfSel(2, "a leader and at least one follower"));
    var lead = ls[0], props = mtSyncProps(), how = Number(ui.get("mtSyncHow"));
    if (!props.length) throw new Error("Tick at least one property.");
    var f = wfFrame(), delay = Number(ui.get("mtSyncDelay"));
    for (var i = 1; i < ls.length; i++) {
        props.forEach(function (pn) {
            var src = wfTProp(lead, pn), dst = wfTProp(ls[i], pn);
            if (!src || !dst) return;
            if (how === 0) wfSet(dst, wfGet(src));
            else if (how === 1) { bxCopyProp(src, dst); if (delay) wfShiftKeys(dst, -1e9, delay * f * i); }
            else {
                var off = "";
                if (ui.get("mtSyncKeepOffset")) {
                    var a = wfGet(src), b = wfGet(dst);
                    off = Array.isArray(a) ? " + [" + b.map(function (v, k) { return (Number(v) - Number(a[k] || 0)).toFixed(3); }).join(", ") + "]" : " + " + (Number(b) - Number(a)).toFixed(3);
                }
                var nm = String(lead.name).split("\"").join("\\\"");
                var tm = delay ? "valueAtTime(time - " + (delay * f * i).toFixed(4) + ")" : "value";
                dst.expression = "thisComp.layer(\"" + nm + "\").transform." + pn + "." + tm + off;
            }
        });
    }
    wfMsg("Synced " + (ls.length - 1) + " layer(s) to " + lead.name);
}
// ---- property collections
function mtCols() { var c = storage.get("mt.cols", []); c = Array.isArray(c) ? c : []; ui.setItems("mtColList", c.map(function (x, i) { return {id: String(i), label: x.name, detail: x.items.length + " properties"}; })); return c; }
var mtColSel = null;
function mtOnCol(id) { mtColSel = id === null ? null : Number(id); var c = mtCols()[mtColSel]; if (c) ui.set("mtColName", c.name); }
function mtColSave() {
    var ls = wfSel(1), props = mtSyncProps();
    if (!props.length) throw new Error("Tick the properties to collect (Sync tab).");
    var items = [];
    ls.forEach(function (l) { props.forEach(function (p) { items.push({layer: l.id, name: l.name, prop: p}); }); });
    var c = mtCols();
    c.push({name: String(ui.get("mtColName") || "").trim() || ("Collection " + (c.length + 1)), items: items});
    storage.set("mt.cols", c); mtCols();
}
function mtColResolve() {
    var c = mtCols()[mtColSel];
    if (!c) throw new Error("Choose a collection.");
    var all = wfLayers(), out = [];
    c.items.forEach(function (it) {
        var l = null;
        for (var i = 0; i < all.length; i++) if (String(all[i].id) === String(it.layer)) { l = all[i]; break; }
        if (!l) for (var j = 0; j < all.length; j++) if (all[j].name === it.name) { l = all[j]; break; }
        if (l) out.push({layer: l, p: wfTProp(l, it.prop), prop: it.prop});
    });
    return out;
}
function mtColSelect() { var r = mtColResolve(), seen = []; wfLayers().forEach(function (l) { l.selected = false; }); r.forEach(function (x) { x.layer.selected = true; }); wfMsg(r.length + " properties"); }
function mtColKey() { var r = mtColResolve(), t = wfComp().time; r.forEach(function (x) { if (x.p) x.p.setValueAtTime(t, x.p.valueAtTime(t)); }); wfMsg("Keyed " + r.length + " properties"); }
function mtColSet() {
    var r = mtColResolve(), txt = String(ui.get("mtColValue") || "");
    r.forEach(function (x) { if (x.p) wfSet(x.p, wfParseValue(txt, wfGet(x.p))); });
    wfMsg("Set " + r.length + " properties");
}
function mtColOffset() {
    var r = mtColResolve(), txt = String(ui.get("mtColValue") || "");
    r.forEach(function (x) { if (!x.p) return; var cur = wfGet(x.p), d = wfParseValue(txt, cur); wfSet(x.p, Array.isArray(cur) ? cur.map(function (v, i) { return Number(v) + Number(d[i] || 0); }) : Number(cur) + Number(d)); });
    wfMsg("Offset " + r.length + " properties");
}
function mtColDelete() { var c = mtCols(); if (!c[mtColSel]) throw new Error("Choose a collection."); c.splice(mtColSel, 1); mtColSel = null; storage.set("mt.cols", c); mtCols(); }
// ---- control nulls: a null drives a property of the selected layers through an expression
function mtControl() {
    var ls = wfSel(1), c = wfComp();
    var prop = ["position", "scale", "rotation", "opacity"][Number(ui.get("mtCtlProp"))];
    var nm = String(ui.get("mtCtlName") || "").trim() || "Control";
    var n = c.layers.byName ? c.layers.byName(nm) : null;
    if (!n) { n = c.layers.addNull(false); n.name = nm; }
    var mode = Number(ui.get("mtCtlMode"));
    var err = "";
    ls.forEach(function (l) {
        if (l === n) return;
        var p = wfTProp(l, prop); if (!p) return;
        var ref = "thisComp.layer(\"" + nm.split("\"").join("\\\"") + "\").transform." + prop;
        var code;
        if (prop === "position") code = mode === 0 ? "value + (" + ref + " - [" + (c.width / 2) + ", " + (c.height / 2) + "])" : ref;
        else if (prop === "scale") code = mode === 0 ? "[value[0] * " + ref + "[0] / 100, value[1] * " + ref + "[1] / 100]" : ref;
        else if (prop === "opacity") code = mode === 0 ? "value * " + ref + " / 100" : ref;
        else code = mode === 0 ? "value + " + ref : ref;
        p.expression = code;
        if (!err) { try { err = p.expressionError || ""; } catch (e) { err = ""; } }
    });
    if (prop === "position") wfSet(n.position, [c.width / 2, c.height / 2]);
    wfMsg(err ? "Expression error: " + err : nm + " now drives " + WF_TLABEL[prop] + " of " + ls.length + " layer(s)");
}
"""


def motion_tools_pro():
    c = controls()
    BT, T, CH, L, LB, ROW, SEC, TG, TABS, SL, RU = (c[k] for k in ("BT", "T", "CH", "L", "LB", "ROW", "SEC", "TG", "TABS", "SL", "RU"))
    taps = "\n".join(f"function mtT{i}() {{ mtTap({i}); }}" for i in range(MT_N))
    script = WF_JS + f"\nvar MT_SLOTS = {MT_N};\n" + MT_JS + taps
    grid = [ROW(f"mtGR{r}", *[BT(f"mtG{r * 4 + k}", f"Tool {r * 4 + k + 1}", f"mtT{r * 4 + k}") for k in range(4)]) for r in range(MT_N // 4)]
    tools = SEC("mtTabTools", "Tools",
                CH("mtWs", "Workspace", ["Animation", "Organisation", "Design", "Custom"], 0, onChange="mtWsC"),
                *grid,
                SEC("mtSecCustom", "Custom Grid",
                    T("mtCmdQ", "Search Tools", "", "", onChange="mtCmdQ"), L("mtCmdList", "Tools", "mtOnCmd"),
                    BT("mtCustAddB", "Add To Custom Grid", "mtCustAdd", "primary"),
                    L("mtCustomList", "Custom Grid", "mtOnCust"),
                    ROW("mtRowC", BT("mtCU", "Move Up", "mtCustUp"), BT("mtCD", "Move Down", "mtCustDown"), BT("mtCX", "Remove", "mtCustDel", "danger")),
                    collapsed=True))
    sync = SEC("mtTabSync", "Sync",
               LB("mtSyncHelp", "The topmost selected layer leads; the other selected layers follow."),
               ROW("mtSyncR1", TG("mtSyncPos", "Position", True), TG("mtSyncScale", "Scale", False), TG("mtSyncRot", "Rotation", False)),
               ROW("mtSyncR2", TG("mtSyncOp", "Opacity", False), TG("mtSyncAnc", "Anchor", False)),
               CH("mtSyncHow", "Sync By", ["Copy Current Value", "Copy Animation", "Link With Expressions"], 0),
               SL("mtSyncDelay", "Delay Per Follower (frames)", 0, 60, 0, 1),
               TG("mtSyncKeepOffset", "Links Keep Each Follower's Offset", True),
               BT("mtSyncGo", "Sync Now", "mtSync", "primary"))
    cols = SEC("mtTabCols", "Collections",
               LB("mtColHelp", "A collection remembers properties of layers (ticked in Sync) to key or set them together."),
               L("mtColList", "Collections", "mtOnCol"),
               T("mtColName", "Name", "", "Name"),
               ROW("mtColR1", BT("mtColNew", "Save From Selection", "mtColSave", "primary"), BT("mtColDel", "Delete", "mtColDelete", "danger")),
               ROW("mtColR2", BT("mtColSelB", "Select Layers", "mtColSelect"), BT("mtColKeyB", "Key At Playhead", "mtColKey")),
               T("mtColValue", "Value", "", "960, 540 or 100"),
               ROW("mtColR3", BT("mtColSetB", "Set Value", "mtColSet"), BT("mtColOffB", "Add Offset", "mtColOffset")))
    ctl = SEC("mtTabCtl", "Controls",
              LB("mtCtlHelp", "A control null drives a property of the selected layers through expressions."),
              T("mtCtlName", "Control Null Name", "Control", ""),
              CH("mtCtlProp", "Property", ["Position", "Scale", "Rotation", "Opacity"], 2),
              CH("mtCtlMode", "Mode", ["Add To Each Layer's Value", "Replace Each Layer's Value"], 0),
              BT("mtCtlGo", "Link To Control Null", "mtControl", "primary"))
    panels = [{"id": "mtMain", "title": "Motion Tools Pro", "icon": "grid", "placement": ["editor.panel"], "onOpen": "mtOpened",
               "controls": [TABS("mtTabs", tools, sync, cols, ctl)]}]
    actions = [{"id": "mtOpen", "title": "Motion Tools Pro", "placement": "editor.menu", "panel": "mtMain"},
               {"id": "mtBarA", "title": "Motion Tools Pro", "placement": "layer.toolbar", "icon": "grid", "panel": "mtMain"}]
    return panel_fx("motion-tools-pro", "Motion Tools Pro", "Motion Tools Pro",
                    "Grid command centre: three ready workspaces and a custom grid of 16 tools; sync mode (copy values or"
                    " animation from a leader, or link with expressions, with per-follower delay and kept offsets);"
                    " property collections to select, key, set or offset many properties at once; control nulls that"
                    " drive position, scale, rotation or opacity of many layers.", script, panels, actions)


EFFECTS.append(motion_tools_pro())


# ================================================================================================= PrimeTools
PT_JS = r"""
// ---- PrimeTools ----
var PT_SHAPES = ["square", "roundedSquare", "circle", "triangle", "hexagon", "star", "ring", "capsule", "diamond", "heart", "arrow", "cross", "line"];
function ptAt(l) {
    var c = wfComp();
    if (ui.get("ptAtPlayhead")) { var len = l.outPoint - l.inPoint; l.inPoint = c.time; l.outPoint = Math.min(c.duration, c.time + Math.max(Number(ui.get("ptLen")), wfFrame())); }
    var s = c.selectedLayers || [];
    if (ui.get("ptAbove") && s.length) { try { l.moveTo(s[0].index); } catch (err) { } }
    return l;
}
function ptSolid() { var c = wfComp(); var l = c.layers.addSolid(wfHexToRgb(ui.get("ptColor")), String(ui.get("ptName") || "") || "Solid", c.width, c.height); ptAt(l); wfMsg("Solid added"); }
function ptShape() { var c = wfComp(); var l = c.layers.addShape(PT_SHAPES[Number(ui.get("ptShapeType"))]); try { l.fillColor = wfHexToRgb(ui.get("ptColor")); } catch (err) { } if (ui.get("ptName")) l.name = String(ui.get("ptName")); ptAt(l); wfMsg("Shape added"); }
function ptText() { var c = wfComp(); var l = c.layers.addText(String(ui.get("ptName") || "") || "Text"); try { l.fillColor = wfHexToRgb(ui.get("ptColor")); } catch (err) { } ptAt(l); wfMsg("Text added"); }
function ptNull() { var c = wfComp(); var l = c.layers.addNull(false); if (ui.get("ptName")) l.name = String(ui.get("ptName")); ptAt(l); wfMsg("Null added"); }
function ptCamera() { var l = wfComp().layers.addCamera(); ptAt(l); wfMsg("Camera added"); }
function ptLight() { var l = wfComp().layers.addLight(["point", "spot", "parallel", "ambient"][Number(ui.get("ptLightType"))]); ptAt(l); wfMsg("Light added"); }
function ptParam(f, ids, v) {
    for (var i = 0; i < ids.length; i++) { var p = null; try { p = f.property(ids[i]); } catch (err) { p = null; } if (p) { try { wfSet(p, v); return true; } catch (err) { } } }
    return false;
}
function ptFx(key, ids, v, label) {
    var ls = wfSel(1), ok = 0;
    ls.forEach(function (l) { var f = l.addEffect(key); if (ptParam(f, ids, v)) ok++; });
    wfMsg(label + " on " + ls.length + " layer(s)" + (ok < ls.length ? " (set the amount in the effect panel)" : ""));
}
function ptBlur() { ptFx("aurea.blur.gaussian", ["blurriness", "Blurriness", 1], Number(ui.get("ptBlurAmt")), "Gaussian Blur"); }
function ptGlow() { ptFx("aurea.light.glow", ["radius", "Radius", 1], Number(ui.get("ptGlowAmt")), "Glow"); }
function ptSat() { ptFx("aurea.color.saturation", ["saturation", "Saturation", 1], Number(ui.get("ptSatAmt")), "Saturation"); }
function ptExpo() { ptFx("aurea.color.exposure", ["exposure", "Exposure", 1], Number(ui.get("ptExpoAmt")), "Exposure"); }
function ptCenter() { wfCenter(Number(ui.get("ptMeasure"))); wfMsg("Centred"); }
function ptCenterH() { var c = wfComp(); wfSel(1).forEach(function (l) { var b = wfBounds(l, Number(ui.get("ptMeasure"))); wfMoveBy(l, [c.width / 2 - (b.x0 + b.x1) / 2, 0]); }); }
function ptCenterV() { var c = wfComp(); wfSel(1).forEach(function (l) { var b = wfBounds(l, Number(ui.get("ptMeasure"))); wfMoveBy(l, [0, c.height / 2 - (b.y0 + b.y1) / 2]); }); }
function ptFit() { wfFit(Number(ui.get("ptMeasure")), false); }
function ptFill() { wfFit(Number(ui.get("ptMeasure")), true); }
function ptAnchor() { wfSel(1).forEach(function (l) { wfSetAnchorFrac(l, 0.5, 0.5, Number(ui.get("ptMeasure")), true); }); }
function ptParent() { wfNullParent(); wfMsg("Null parent added"); }
function ptReset() {
    var c = wfComp(), ls = wfSel(1);
    ls.forEach(function (l) {
        var set = function (n, v) { var p = wfTProp(l, n); if (!p) return; while (wfKeys(p) > 0) p.removeKey(wfKeys(p)); p.expression = ""; try { p.setValue(Array.isArray(p.value) && Array.isArray(v) ? p.value.map(function (x, i) { return v[i] !== undefined ? v[i] : x; }) : v); } catch (err) { } };
        set("position", [c.width / 2, c.height / 2]); set("scale", [100, 100, 100]); set("rotation", 0); set("opacity", 100);
        if (l.threeD) { set("rotationX", 0); set("rotationY", 0); }
    });
    wfMsg("Reset " + ls.length + " layer(s)");
}
"""


def prime_tools():
    c = controls()
    BT, T, CH, ROW, SEC, TG, SL, CO, RU = (c[k] for k in ("BT", "T", "CH", "ROW", "SEC", "TG", "SL", "CO", "RU"))
    script = WF_JS + PT_JS
    create = SEC("ptSecCreate", "Create",
                 ROW("ptR1", BT("ptSolidB", "Solid", "ptSolid", "primary"), BT("ptShapeB", "Shape", "ptShape"), BT("ptTextB", "Text", "ptText")),
                 ROW("ptR2", BT("ptNullB", "Null", "ptNull"), BT("ptCamB", "Camera", "ptCamera"), BT("ptLightB", "Light", "ptLight")),
                 CO("ptColor", "Colour", "#2B2D35"),
                 T("ptName", "Name Or Text", "", "Optional"),
                 CH("ptShapeType", "Shape", ["Square", "Rounded Square", "Circle", "Triangle", "Hexagon", "Star", "Ring", "Capsule", "Diamond", "Heart", "Arrow", "Cross", "Line"], 1),
                 CH("ptLightType", "Light", ["Point", "Spot", "Parallel", "Ambient"], 0),
                 TG("ptAbove", "Place Above The Selected Layer", True),
                 TG("ptAtPlayhead", "Start At The Playhead", False),
                 RU("ptLen", "Length When Starting At Playhead", 5, "s", 0, min=0.04))
    place = SEC("ptSecPlace", "Place",
                ROW("ptR3", BT("ptCenterB", "Centre", "ptCenter", "primary"), BT("ptCH", "Centre X", "ptCenterH"), BT("ptCV", "Centre Y", "ptCenterV")),
                ROW("ptR4", BT("ptFitB", "Fit Comp", "ptFit"), BT("ptFillB", "Fill Comp", "ptFill"), BT("ptAnc", "Anchor To Centre", "ptAnchor")),
                ROW("ptR5", BT("ptParB", "Null Parent", "ptParent"), BT("ptResetB", "Reset Transform", "ptReset", "danger")),
                CH("ptMeasure", "Layer Bounds", MEASURE_OPTS, 0))
    effects = SEC("ptSecFx", "Effects",
                  ROW("ptR6", SL("ptBlurAmt", "Blur", 0, 200, 20, 0), BT("ptBlurB", "Add Blur", "ptBlur")),
                  ROW("ptR7", SL("ptGlowAmt", "Glow Radius", 0, 300, 40, 0), BT("ptGlowB", "Add Glow", "ptGlow")),
                  ROW("ptR8", SL("ptSatAmt", "Saturation", -100, 100, -100, 0), BT("ptSatB", "Add Saturation", "ptSat")),
                  ROW("ptR9", SL("ptExpoAmt", "Exposure", -4, 4, 1, 0), BT("ptExpoB", "Add Exposure", "ptExpo")))
    panels = [{"id": "ptMain", "title": "PrimeTools", "icon": "wrench", "placement": ["editor.panel"],
               "controls": [create, place, effects]}]
    actions = [{"id": "ptOpen", "title": "PrimeTools", "placement": "editor.menu", "panel": "ptMain"},
               {"id": "ptBarA", "title": "PrimeTools", "placement": "layer.toolbar", "icon": "wrench", "panel": "ptMain"}]
    return panel_fx("prime-tools", "PrimeTools", "PrimeTools",
                    "One-click panel: create solids, 13 shapes, text, nulls, cameras and lights (colour, name, above the"
                    " selection, at the playhead); centre, fit, fill, anchor to centre, null parent, reset; add blur,"
                    " glow, saturation and exposure with their amount.", script, panels, actions)


EFFECTS.append(prime_tools())
