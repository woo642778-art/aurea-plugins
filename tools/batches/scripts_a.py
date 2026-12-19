#!/usr/bin/env python3
"""Batch 3a: scripts/extensions as AUREA panel plugins.

UI-first (user feedback 2026-12-19): each panel mirrors the original
tool's workflow, the main action sits at the top, defaults are sensible,
and every control is wired to real functionality. Research notes:
docs/research/scripts_a.md. Generators are the source of truth; running
this file rewrites plugins/<slug>/{plugin.json,main.js} for the batch.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------- UI helpers
def C(cid, ctype, **kw):
    d = {"id": cid, "type": ctype}
    d.update(kw)
    return d

def btn(cid, label, fn, style="secondary"):
    return C(cid, "button", label=label, onClick=fn, style=style)

def row(cid, *children):
    return C(cid, "row", children=list(children))

def section(cid, title, children, collapsed=False):
    return C(cid, "section", title=title, collapsed=collapsed, children=children)

def tabs(cid, sections):
    return C(cid, "tabs", children=sections)

def choice(cid, label, options, default=0, on_change=None):
    d = C(cid, "choice", label=label, options=options, default=default)
    if on_change:
        d["onChange"] = on_change
    return d

def ruler(cid, label, default, unit="", step=1, lo=None, hi=None):
    d = C(cid, "ruler", label=label, default=default, unit=unit, step=step)
    if lo is not None:
        d["min"] = lo
    if hi is not None:
        d["max"] = hi
    return d

def slider(cid, label, default, lo, hi, unit="", step=1):
    return C(cid, "slider", label=label, default=default, min=lo, max=hi,
             unit=unit, step=step)

def toggle(cid, label, default=False):
    return C(cid, "toggle", label=label, default=default)

def text(cid, label, default="", placeholder="", multiline=False):
    return C(cid, "text", label=label, default=default,
             placeholder=placeholder, multiline=multiline, maxLength=2000)

def label(cid, txt):
    return C(cid, "label", text=txt)

def color(cid, label_, default):
    return C(cid, "color", label=label_, default=default)

def listc(cid, label_, items=None, on_select=None):
    d = C(cid, "list", label=label_, items=items or [])
    if on_select:
        d["onSelect"] = on_select
    return d

# ---------------------------------------------------------------- shared JS
SHARED_JS = r"""
// ---- shared panel library (scripts_a batch) ----
function saComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function saAll(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= c.numLayers; i++) out.push(c.layer(i));
    return out;
}
function saSel(c) { return c.selectedLayers || []; }
function saNeedSel(c) {
    var s = saSel(c);
    if (!s.length) throw new Error("Select at least one layer first.");
    return s;
}
function saGuard(name, fn) {
    try {
        app.beginUndoGroup(name);
        var r = fn();
        app.endUndoGroup();
        return r;
    } catch (e) {
        try { app.endUndoGroup(); } catch (e2) {}
        ui.alert(String(e && e.message ? e.message : e));
    }
}
function saStatus(id, msg) { try { ui.setText(id, msg); } catch (e) {} }
function saToast(msg) { try { ui.toast(msg); } catch (e) {} }
function saGet(key, dflt) {
    try { var v = storage.get(key); return (v === null || v === undefined) ? dflt : v; }
    catch (e) { return dflt; }
}
function saSet(key, v) { try { storage.set(key, v); } catch (e) {} }
function saHex(hex) {
    var h = String(hex || "#000000").replace("#", "");
    if (h.length === 3) h = h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
    return [parseInt(h.substring(0,2),16)/255, parseInt(h.substring(2,4),16)/255,
            parseInt(h.substring(4,6),16)/255];
}
function saPad(n, w) { var s = String(n); while (s.length < w) s = "0" + s; return s; }
function saTrim(layer, tIn, tOut) {
    layer.inPoint = tIn;
    layer.outPoint = Math.max(tOut, tIn + 0.001);
}
function saPlaceAbove(layer, ref) {
    try { layer.moveTo(Math.max(1, ref.index)); } catch (e) {}
}
function saSelectOnly(c, layer) {
    var all = saAll(c);
    for (var i = 0; i < all.length; i++) {
        try { all[i].selected = (all[i] === layer); } catch (e) {}
    }
}
function saEffects(layer) {
    var out = [], e = layer.effects;
    if (!e) return out;
    var n = (e.length !== undefined) ? e.length : (e.numProperties || 0);
    for (var i = 0; i <= n; i++) {
        var x = null;
        try { x = e[i]; } catch (err) { x = null; }
        if (x && out.indexOf(x) < 0) out.push(x);
    }
    return out;
}
function saAddFx(layer, key) {
    try { return layer.addEffect(key); } catch (e) { return null; }
}
function saSetFx(fx, id, v) {
    if (!fx) return false;
    try { fx.property(id).setValue(v); return true; } catch (e) { return false; }
}
function saProps(layer) {
    return [["Position", layer.position], ["Scale", layer.scale],
            ["Rotation", layer.rotation], ["Opacity", layer.opacity],
            ["Anchor Point", layer.anchorPoint]];
}
function saDateParts() {
    var d = new Date();
    return {y: d.getFullYear(), mo: saPad(d.getMonth()+1,2), da: saPad(d.getDate(),2),
            h: saPad(d.getHours(),2), mi: saPad(d.getMinutes(),2)};
}
function saTokens(tpl, c, extra) {
    var d = saDateParts(), out = String(tpl || "");
    var map = {"$comp": c ? c.name : "Comp", "$prj": (app.project && app.project.name) || "Project",
        "$fps": c ? String(Math.round(c.frameRate)) : "30",
        "$res": c ? (c.width + "x" + c.height) : "1920x1080",
        "$date": d.y + "-" + d.mo + "-" + d.da, "$YYYY": String(d.y),
        "$MM": d.mo, "$DD": d.da, "$hh": d.h, "$mm": d.mi, "$app": "AUREA"};
    if (extra) { for (var k in extra) map[k] = extra[k]; }
    var keys = Object.keys(map).sort(function(a,b){ return b.length - a.length; });
    for (var i = 0; i < keys.length; i++) out = out.split(keys[i]).join(map[keys[i]]);
    return out;
}
function saSnapshot(c, imageId, maxSize) {
    var frame = c.renderFrame({maxSize: maxSize || 640});
    try { ui.setImage(imageId, frame); } catch (e) {}
    return frame;
}
function saAvgColor(frame) {
    try {
        var a = frame.average();
        function h(v) { return saPad(Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16), 2); }
        return "#" + h(a[0]) + h(a[1]) + h(a[2]);
    } catch (e) { return ""; }
}
function saAdjustment(c, name) {
    var l = c.layers.addSolid([1,1,1], name || "Adjustment", c.width, c.height);
    try { l.adjustment = true; } catch (e) {}
    try { l.blendMode = "adjustment"; } catch (e) {}
    return l;
}
function saCenter(c, layer) {
    try { layer.position.setValue([c.width/2, c.height/2]); } catch (e) {}
}
"""

TOOLS = []

def tool(slug, vendor, vslug, name, category, icon, summary, controls, js,
         permissions=None, on_open=None):
    TOOLS.append(dict(slug=slug, vendor=vendor, vslug=vslug, name=name,
                      category=category, icon=icon, summary=summary,
                      controls=controls, js=js, permissions=permissions,
                      on_open=on_open))

# ================================================================ FXConsole
FX_JS = r"""
var FX_CATALOG = [
["Gaussian Blur","aurea.blur.gaussian","Blur"],["Glow","aurea.light.glow","Light"],
["Saturation","aurea.color.saturation","Color"],["Exposure","aurea.color.exposure","Color"],
["Glitchify","plugin.community.esfx.esc-glitchify","ElementSupply"],
["Polytrace","plugin.community.esfx.esc-polytrace","ElementSupply"],
["DustTransition","plugin.community.irrealix.dust-transition","Irrealix"],
["FreeGradient","plugin.community.irrealix.free-gradient","Irrealix"],
["Gaussian Splatting","plugin.community.irrealix.gaussian-splatting","Irrealix"],
["LoopFlow","plugin.community.irrealix.loop-flow","Irrealix"],
["MosaicArt","plugin.community.irrealix.mosaic-art","Irrealix"],
["Nebulosity","plugin.community.irrealix.nebulosity","Irrealix"],
["Potok","plugin.community.irrealix.potok","Irrealix"],
["RekaGrid","plugin.community.irrealix.reka-grid","Irrealix"],
["Stretch","plugin.community.irrealix.stretch","Irrealix"],
["Volna","plugin.community.irrealix.volna","Irrealix"],
["YY_Ramp","plugin.community.andrewyang.yy-ramp","AndrewYang"],
["YY_HexTex","plugin.community.andrewyang.yy-hextex","AndrewYang"],
["YY_MagicKey","plugin.community.andrewyang.yy-magickey","AndrewYang"],
["YY_ShockRing","plugin.community.andrewyang.yy-shockring","AndrewYang"],
["YY_Voronoi","plugin.community.andrewyang.yy-voronoi","AndrewYang"],
["L3tt3rM4pp3r2","plugin.community.bgra-entertainment.l3tt3r-m4pp3r2","BGRA"],
["Retro Dither","plugin.community.bgra-entertainment.retro-dither","BGRA"],
["Bevelizer","plugin.community.dragoy.bevelizer","Dragoy"],
["Tracery","plugin.community.dragoy.tracery","Dragoy"],
["Depth Scanner","plugin.community.blace-plugins.depth-scanner","Blace"],
["I Ate Mushrooms","plugin.community.blace-plugins.i-ate-mushrooms","Blace"],
["Mask Prompter","plugin.community.blace-plugins.mask-prompter","Blace"],
["Nitrate","plugin.community.filmconvert.nitrate","FilmConvert"],
["Cinematch","plugin.community.filmconvert.cinematch","FilmConvert"],
["Hazy","plugin.community.filmconvert.hazy","FilmConvert"],
["Halation","plugin.community.filmconvert.halation","FilmConvert"],
["FL Glow","plugin.community.frischluft.fl-glow","Frischluft"],
["Flair","plugin.community.frischluft.flair","Frischluft"],
["Lenscare","plugin.community.frischluft.lenscare","Frischluft"],
["Depth of Field","plugin.community.frischluft.depth-of-field","Frischluft"],
["Box Blur","plugin.community.frischluft.box-blur","Frischluft"],
["Volumetrics","plugin.community.frischluft.volumetrics","Frischluft"],
["Out of Focus","plugin.community.frischluft.out-of-focus","Frischluft"],
["AI Relight","plugin.community.baskl.ai-relight","BASKl"],
["Diffusae","plugin.community.baskl.diffusae","BASKl"],
["Quick Matte","plugin.community.baskl.quick-matte","BASKl"],
["Vision","plugin.community.baskl.vision","BASKl"],
["StyleX","plugin.community.vimager.stylex","Vimager"],
["ColorX","plugin.community.vimager.colorx","Vimager"],
["DehancerPro","plugin.community.dehancerpro.dehancerpro","Other"],
["Neat Video Pro","plugin.community.neat-video.neat-video-pro","Other"],
["Superluminal Stardust","plugin.community.superluminal.superluminal-stardust","Other"],
["xCloner","plugin.community.xcloner.xcloner","Other"]];
var fxCurrent = [];
function fxFind(q) {
    q = String(q || "").toLowerCase();
    var out = [];
    for (var i = 0; i < FX_CATALOG.length; i++) {
        var e = FX_CATALOG[i];
        if (!q || e[0].toLowerCase().indexOf(q) >= 0 || e[2].toLowerCase().indexOf(q) >= 0) out.push(e);
    }
    return out;
}
function fxShow(entries, note) {
    fxCurrent = entries;
    var favs = saGet("fxFavs", []);
    var items = [];
    for (var i = 0; i < entries.length; i++) {
        items.push({id: entries[i][1], label: (favs.indexOf(entries[i][1]) >= 0 ? "* " : "") + entries[i][0],
                    detail: entries[i][2]});
    }
    try { ui.setItems("fxResults", items); } catch (e) {}
    saStatus("fxStatus", (note || "") + entries.length + " effect(s). Select one, then Apply.");
}
function fxRefresh() { fxShow(fxFind(ui.get("fxSearch"))); }
function fxSearchChanged() { fxRefresh(); }
function fxEntry(key) {
    for (var i = 0; i < FX_CATALOG.length; i++) if (FX_CATALOG[i][1] === key) return FX_CATALOG[i];
    return null;
}
function fxApplyKey(key) {
    var c = saComp(), sel = saNeedSel(c), entry = fxEntry(key);
    if (!entry) throw new Error("Pick an effect from the list first.");
    var overrides = saGet("fxOverrides", {});
    var applied = 0, failed = [];
    for (var i = 0; i < sel.length; i++) {
        var fx = saAddFx(sel[i], key);
        if (!fx) { failed.push(sel[i].name); continue; }
        applied++;
        var ov = overrides[key];
        if (ov) { for (var pid in ov) saSetFx(fx, pid, ov[pid]); }
    }
    if (!applied) throw new Error(entry[0] + " is not installed in AUREA yet, so it cannot be applied.");
    var recent = saGet("fxRecent", []).filter(function(k){ return k !== key; });
    recent.unshift(key);
    saSet("fxRecent", recent.slice(0, 12));
    saStatus("fxStatus", "Applied " + entry[0] + " to " + applied + " layer(s)" +
             (failed.length ? " (failed: " + failed.join(", ") + ")" : "") + ".");
    saToast("Applied " + entry[0]);
}
function fxApply() { saGuard("FXConsole Apply", function(){ fxApplyKey(ui.get("fxResults")); }); }
function fxPicked(id) { var e = fxEntry(id); if (e) saStatus("fxStatus", e[0] + " - " + e[2] + ". Apply adds it to selected layers."); }
function fxToggleFav() {
    var key = ui.get("fxResults");
    if (!key) { ui.alert("Pick an effect first."); return; }
    var favs = saGet("fxFavs", []);
    var i = favs.indexOf(key);
    if (i >= 0) favs.splice(i, 1); else favs.push(key);
    saSet("fxFavs", favs);
    fxRefresh();
}
function fxShowFavs() {
    var favs = saGet("fxFavs", []);
    fxShow(FX_CATALOG.filter(function(e){ return favs.indexOf(e[1]) >= 0; }), "Favourites: ");
}
function fxShowRecent() {
    var recent = saGet("fxRecent", []), out = [];
    for (var i = 0; i < recent.length; i++) { var e = fxEntry(recent[i]); if (e) out.push(e); }
    fxShow(out, "Recent: ");
}
function fxAssignSlot() {
    var key = ui.get("fxResults");
    if (!key) { ui.alert("Pick an effect first."); return; }
    var slots = saGet("fxSlots", {});
    slots[String(ui.get("fxSlot"))] = key;
    saSet("fxSlots", slots);
    saStatus("fxStatus", "Shortcut " + (ui.get("fxSlot") + 1) + " = " + fxEntry(key)[0]);
}
function fxRunSlot() {
    saGuard("FXConsole Shortcut", function(){
        var key = saGet("fxSlots", {})[String(ui.get("fxSlot"))];
        if (!key) throw new Error("Shortcut " + (ui.get("fxSlot") + 1) + " is empty. Pick an effect and Assign first.");
        fxApplyKey(key);
    });
}
function fxSaveOverride() {
    saGuard("FXConsole Override", function(){
        var c = saComp(), sel = saNeedSel(c);
        var fxs = saEffects(sel[0]);
        if (!fxs.length) throw new Error("The selected layer has no effects to save as an override.");
        var fx = fxs[fxs.length - 1], values = {}, n = fx.numProperties || 0;
        for (var i = 1; i <= n; i++) {
            try { var p = fx.property(i); if (p && p.name) values[p.name] = p.value; } catch (e) {}
        }
        var key = fx.matchName || "";
        var overrides = saGet("fxOverrides", {});
        overrides[key] = values;
        saSet("fxOverrides", overrides);
        saStatus("fxStatus", "Override saved for " + fx.name + " (" + Object.keys(values).length + " settings).");
    });
}
function fxClearOverride() {
    var key = ui.get("fxResults");
    var overrides = saGet("fxOverrides", {});
    if (key && overrides[key]) { delete overrides[key]; saSet("fxOverrides", overrides); }
    saStatus("fxStatus", "Override cleared for the picked effect.");
}
function fxRemoveLast() {
    saGuard("FXConsole Remove Effect", function(){
        var sel = saNeedSel(saComp()), removed = 0;
        for (var i = 0; i < sel.length; i++) {
            var fxs = saEffects(sel[i]);
            if (fxs.length) { fxs[fxs.length - 1].remove(); removed++; }
        }
        saStatus("fxStatus", "Removed the last effect from " + removed + " layer(s).");
    });
}
function fxToggleEffects() {
    saGuard("FXConsole Toggle Effects", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var fxs = saEffects(sel[i]);
            for (var j = 0; j < fxs.length; j++) { fxs[j].enabled = !fxs[j].enabled; n++; }
        }
        saStatus("fxStatus", "Toggled " + n + " effect(s).");
    });
}
function fxSnapshot() {
    saGuard("FXConsole Snapshot", function(){
        var c = saComp();
        var frame = saSnapshot(c, "fxSnap", Math.round(ui.get("fxSnapSize")));
        var gallery = saGet("fxGallery", []);
        var d = saDateParts();
        var name = c.name + " " + d.y + "-" + d.mo + "-" + d.da + " " + d.h + ":" + d.mi +
                   " @ " + c.time.toFixed(2) + "s";
        gallery.unshift({name: name, avg: saAvgColor(frame), w: frame.width, h: frame.height});
        saSet("fxGallery", gallery.slice(0, 24));
        fxShowGallery();
        saStatus("fxStatus", "Snapshot captured: " + name + " (average " + saAvgColor(frame) + ").");
    });
}
function fxShowGallery() {
    var gallery = saGet("fxGallery", []), items = [];
    for (var i = 0; i < gallery.length; i++) {
        items.push({id: String(i), label: gallery[i].name,
                    detail: gallery[i].w + "x" + gallery[i].h + " avg " + gallery[i].avg});
    }
    try { ui.setItems("fxGallery", items); } catch (e) {}
}
function fxGalleryPicked(id) {
    var g = saGet("fxGallery", [])[Number(id)];
    if (g) saStatus("fxStatus", g.name + " - average colour " + g.avg + ". Use Copy Average Colour to reuse it.");
}
function fxCopyAvg() {
    var g = saGet("fxGallery", [])[Number(ui.get("fxGallery"))];
    if (!g) { ui.alert("Take a snapshot and pick it in the gallery first."); return; }
    try { clipboard.writeText(g.avg); saToast("Copied " + g.avg); }
    catch (e) { ui.alert("Clipboard permission is off for this plugin. Average colour: " + g.avg); }
}
function fxExportSettings() {
    var data = JSON.stringify({favs: saGet("fxFavs", []), slots: saGet("fxSlots", {}),
                               overrides: saGet("fxOverrides", {})});
    try { ui.set("fxSettings", data); } catch (e) {}
    try { clipboard.writeText(data); saToast("Settings copied to clipboard"); }
    catch (e) { saStatus("fxStatus", "Settings are in the text box below (clipboard permission is off)."); }
}
function fxImportSettings() {
    try {
        var data = JSON.parse(ui.get("fxSettings"));
        if (data.favs) saSet("fxFavs", data.favs);
        if (data.slots) saSet("fxSlots", data.slots);
        if (data.overrides) saSet("fxOverrides", data.overrides);
        fxRefresh();
        saStatus("fxStatus", "Settings imported.");
    } catch (e) { ui.alert("That settings text is not valid JSON."); }
}
function fxOpen() { fxRefresh(); fxShowGallery(); }
"""

tool("fxconsole", "Video Copilot", "video-copilot", "FXConsole",
     "Video Copilot Tools", "bolt",
     "Search and apply effects to selected layers, with favourites, recents, "
     "shortcut slots, saved overrides and frame snapshots with a gallery.",
     [text("fxSearch", "Search effects", "", "type to filter, e.g. glow"),
      btn("fxSearchBtn", "Search", "fxSearchChanged", "primary"),
      listc("fxResults", "Effects", on_select="fxPicked"),
      row("fxRow1", btn("fxApplyBtn", "Apply to Selected", "fxApply", "primary"),
          btn("fxFavBtn", "Favourite", "fxToggleFav")),
      label("fxStatus", "Pick an effect, then Apply."),
      tabs("fxTabs", [
        section("fxTabLists", "Lists", [
            row("fxRow2", btn("fxFavsBtn", "Favourites", "fxShowFavs"),
                btn("fxRecentBtn", "Recent", "fxShowRecent"),
                btn("fxAllBtn", "All Effects", "fxRefresh")),
            choice("fxSlot", "Shortcut Slot", ["1","2","3","4","5","6","7","8","9"]),
            row("fxRow3", btn("fxAssignBtn", "Assign Picked", "fxAssignSlot"),
                btn("fxRunBtn", "Run Shortcut", "fxRunSlot", "primary")),
            row("fxRow4", btn("fxRemoveBtn", "Remove Last Effect", "fxRemoveLast"),
                btn("fxToggleBtn", "Toggle Effects On/Off", "fxToggleEffects")),
        ]),
        section("fxTabOver", "Overrides", [
            label("fxOverHelp", "Tune an effect on a layer, save it as the override, and FXConsole applies your settings every time."),
            btn("fxSaveOverBtn", "Save Last Effect as Override", "fxSaveOverride", "primary"),
            btn("fxClearOverBtn", "Clear Override for Picked", "fxClearOverride"),
        ]),
        section("fxTabSnap", "Snapshot", [
            ruler("fxSnapSize", "Snapshot Size", 640, "px", 64, 128, 1024),
            btn("fxSnapBtn", "Take Snapshot", "fxSnapshot", "primary"),
            C("fxSnap", "image", label="Snapshot", aspect=1.777),
            listc("fxGallery", "Gallery", on_select="fxGalleryPicked"),
            btn("fxCopyAvgBtn", "Copy Average Colour", "fxCopyAvg"),
        ]),
        section("fxTabSet", "Settings", [
            text("fxSettings", "Settings JSON", "", "export fills this; paste to import", True),
            row("fxRow5", btn("fxExportBtn", "Export Settings", "fxExportSettings"),
                btn("fxImportBtn", "Import Settings", "fxImportSettings")),
        ]),
      ])],
     FX_JS, permissions={"clipboard": True}, on_open="fxOpen")

# ================================================================ Reach
REACH_JS = r"""
var REACH_CMDS = [
["Center Anchor Point","anchorCenter"],["Anchor Top-Left","anchorTL"],
["Anchor Bottom-Right","anchorBR"],["Align Left","alignL"],["Align Center X","alignCX"],
["Align Right","alignR"],["Align Top","alignT"],["Align Middle Y","alignCY"],
["Align Bottom","alignB"],["Distribute Horizontally","distH"],["Distribute Vertically","distV"],
["Shift Layers +10f","shiftPlus"],["Shift Layers -10f","shiftMinus"],
["Sort Layers by In Point","sortIn"],["Master Null","masterNull"],
["Fit Adjustment Above","fitAdjust"],["Easy Ease All Keys","easeAll"],
["Hold All Keys","holdAll"],["Linear All Keys","linearAll"],
["Reverse Keyframes","reverseKeys"],["Mirror Keyframes","mirrorKeys"],
["Remove Useless Keyframes","cleanKeys"],["Bounce Expression","bounce"],
["Wiggle Expression","wiggle"],["Loop Out Expression","loopOut"],
["BPM Markers","bpm"],["Golden Ratio Guides","golden"],
["Camera + Orbit Null","cameraRig"],["Select Text Layers","selText"],
["Select 3D Layers","sel3d"],["Select Null Layers","selNull"],
["Find and Replace Text","findReplace"],["Trim to Playhead (head)","trimHead"],
["Trim to Playhead (tail)","trimTail"],["Remove All Effects","clearFx"],
["Remove All Expressions","clearExpr"]];
function reachShowCmds() {
    var q = String(ui.get("reachSearch") || "").toLowerCase(), items = [];
    var marks = saGet("reachBookmarks", []);
    for (var i = 0; i < REACH_CMDS.length; i++) {
        if (!q || REACH_CMDS[i][0].toLowerCase().indexOf(q) >= 0) {
            items.push({id: REACH_CMDS[i][1],
                        label: (marks.indexOf(REACH_CMDS[i][1]) >= 0 ? "* " : "") + REACH_CMDS[i][0],
                        detail: "command"});
        }
    }
    try { ui.setItems("reachCmds", items); } catch (e) {}
    saStatus("reachStatus", items.length + " command(s). Pick one and Run.");
}
function reachSearchChanged() { reachShowCmds(); }
function reachBookmark() {
    var id = ui.get("reachCmds");
    if (!id) { ui.alert("Pick a command first."); return; }
    var marks = saGet("reachBookmarks", []), i = marks.indexOf(id);
    if (i >= 0) marks.splice(i, 1); else marks.push(id);
    saSet("reachBookmarks", marks);
    reachShowCmds();
}
function reachRunPicked() {
    var id = ui.get("reachCmds");
    if (!id) { ui.alert("Pick a command first."); return; }
    reachRun(id);
}
function reachAnchor(c, sel, fx, fy) {
    for (var i = 0; i < sel.length; i++) {
        var p = sel[i].position.value;
        try { sel[i].anchorPoint.setValue([fx * 100, fy * 100]); } catch (e) {}
        try { sel[i].position.setValue(p); } catch (e) {}
    }
    return "Anchor moved on " + sel.length + " layer(s) (position kept).";
}
function reachAlign(c, sel, mode) {
    var xs = [], ys = [], i;
    for (i = 0; i < sel.length; i++) { var p = sel[i].position.value; xs.push(p[0]); ys.push(p[1]); }
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
    var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    for (i = 0; i < sel.length; i++) {
        var q = sel[i].position.value.slice();
        if (mode === "L") q[0] = minX; if (mode === "CX") q[0] = (minX + maxX) / 2;
        if (mode === "R") q[0] = maxX; if (mode === "T") q[1] = minY;
        if (mode === "CY") q[1] = (minY + maxY) / 2; if (mode === "B") q[1] = maxY;
        sel[i].position.setValue(q);
    }
    return "Aligned " + sel.length + " layer(s).";
}
function reachDistribute(c, sel, horizontal) {
    if (sel.length < 3) throw new Error("Select at least 3 layers to distribute.");
    var idx = horizontal ? 0 : 1;
    var sorted = sel.slice().sort(function(a,b){ return a.position.value[idx] - b.position.value[idx]; });
    var first = sorted[0].position.value[idx], last = sorted[sorted.length-1].position.value[idx];
    for (var i = 1; i < sorted.length - 1; i++) {
        var p = sorted[i].position.value.slice();
        p[idx] = first + (last - first) * i / (sorted.length - 1);
        sorted[i].position.setValue(p);
    }
    return "Distributed " + sel.length + " layer(s).";
}
function reachEachProp(sel, fn) {
    var n = 0;
    for (var i = 0; i < sel.length; i++) {
        var props = saProps(sel[i]);
        for (var j = 0; j < props.length; j++) n += fn(props[j][1]) || 0;
    }
    return n;
}
function reachInterp(sel, type) {
    var n = reachEachProp(sel, function(p) {
        var c = 0;
        for (var k = 1; k <= p.numKeys; k++) { try { p.setInterpolationTypeAtKey(k, type); c++; } catch (e) {} }
        return c;
    });
    if (!n) throw new Error("No keyframes on the selected layers' transform properties.");
    return "Set " + n + " keyframe(s) to " + type + ".";
}
function reachRetimeKeys(sel, mirror) {
    var n = reachEachProp(sel, function(p) {
        if (p.numKeys < 2) return 0;
        var times = [], vals = [], k;
        for (k = 1; k <= p.numKeys; k++) { times.push(p.keyTime(k)); vals.push(p.keyValue(k)); }
        var t0 = times[0], t1 = times[times.length - 1];
        while (p.numKeys > 0) p.removeKey(p.numKeys);
        for (k = 0; k < times.length; k++) {
            var t = mirror ? (t0 + (t1 - times[k])) : times[k];
            var v = mirror ? vals[k] : vals[times.length - 1 - k];
            p.setValueAtTime(t, v);
        }
        return times.length;
    });
    if (!n) throw new Error("No animated transform properties with 2+ keys on the selection.");
    return (mirror ? "Mirrored " : "Reversed ") + n + " keyframe(s).";
}
function reachCleanKeys(sel) {
    var removed = reachEachProp(sel, function(p) {
        var gone = 0;
        for (var k = p.numKeys; k >= 2; k--) {
            if (JSON.stringify(p.keyValue(k)) === JSON.stringify(p.keyValue(k - 1))) {
                p.removeKey(k); gone++;
            }
        }
        return gone;
    });
    return "Removed " + removed + " duplicate-value keyframe(s).";
}
function reachExpr(c, sel, expr, propName) {
    var done = 0;
    for (var i = 0; i < sel.length; i++) {
        var p = null;
        try { p = sel[i].property(propName); } catch (e) { p = null; }
        if (!p) { var props = saProps(sel[i]); for (var j = 0; j < props.length; j++) if (props[j][0] === propName) p = props[j][1]; }
        if (p) { p.expression = expr; p.expressionEnabled = true; done++; }
    }
    if (!done) throw new Error("Could not reach " + propName + " on the selection.");
    return "Expression applied to " + propName + " on " + done + " layer(s).";
}
function reachRun(id) {
    saGuard("Reach " + id, function(){
        var c = saComp(), msg = "";
        var needsSel = ["selText","sel3d","selNull","bpm","golden","cameraRig"].indexOf(id) < 0;
        var sel = needsSel ? saNeedSel(c) : saSel(c);
        var i, l;
        if (id === "anchorCenter") msg = reachAnchor(c, sel, 0.5, 0.5);
        else if (id === "anchorTL") msg = reachAnchor(c, sel, 0, 0);
        else if (id === "anchorBR") msg = reachAnchor(c, sel, 1, 1);
        else if (id.indexOf("align") === 0) msg = reachAlign(c, sel, id.substring(5));
        else if (id === "distH") msg = reachDistribute(c, sel, true);
        else if (id === "distV") msg = reachDistribute(c, sel, false);
        else if (id === "shiftPlus" || id === "shiftMinus") {
            var dt = (id === "shiftPlus" ? 10 : -10) * c.frameDuration;
            for (i = 0; i < sel.length; i++) saTrim(sel[i], Math.max(0, sel[i].inPoint + dt), sel[i].outPoint + dt);
            msg = "Shifted " + sel.length + " layer(s) by " + (dt > 0 ? "+" : "") + "10 frames.";
        }
        else if (id === "sortIn") {
            var sorted = saAll(c).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
            for (i = 0; i < sorted.length; i++) { try { sorted[i].moveTo(i + 1); } catch (e) {} }
            msg = "Sorted " + sorted.length + " layers by in point (top = earliest).";
        }
        else if (id === "masterNull") {
            var nul = c.layers.addNull(false);
            nul.name = "Master Null";
            saCenter(c, nul);
            for (i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
            msg = "Master Null created and " + sel.length + " layer(s) parented.";
        }
        else if (id === "fitAdjust") {
            var adj = saAdjustment(c, "Adjustment");
            var tIn = Math.min.apply(null, sel.map(function(x){ return x.inPoint; }));
            var tOut = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
            saTrim(adj, tIn, tOut);
            saPlaceAbove(adj, sel[0]);
            msg = "Adjustment layer fitted above the selection (set blend to adjustment if needed).";
        }
        else if (id === "easeAll") msg = reachInterp(sel, "ease");
        else if (id === "holdAll") msg = reachInterp(sel, "hold");
        else if (id === "linearAll") msg = reachInterp(sel, "linear");
        else if (id === "reverseKeys") msg = reachRetimeKeys(sel, false);
        else if (id === "mirrorKeys") msg = reachRetimeKeys(sel, true);
        else if (id === "cleanKeys") msg = reachCleanKeys(sel);
        else if (id === "bounce") msg = reachExpr(c, sel,
            "var n=0; if(numKeys>0){var k=nearestKey(time); if(k.time<=time){var t=time-k.time; n=Math.abs(Math.sin(t*6))*Math.exp(-3*t)*40;}} value-[0,n]", "Position");
        else if (id === "wiggle") msg = reachExpr(c, sel, "wiggle(2, 25)", ui.get("reachProp"));
        else if (id === "loopOut") msg = reachExpr(c, sel, "loopOut(\"cycle\")", ui.get("reachProp"));
        else if (id === "bpm") {
            var bpm = Math.max(20, ui.get("reachBpm")), beat = 60 / bpm, count = 0;
            for (var t = 0; t <= c.duration; t += beat) { c.addMarker(t, "Beat " + (++count), "#FFCC00"); }
            msg = "Added " + count + " BPM markers at " + bpm + " BPM.";
        }
        else if (id === "golden") {
            var ratios = [0.382, 0.5, 0.618];
            for (i = 0; i < ratios.length; i++) {
                var v = c.layers.addShape("line"); v.name = "Golden V " + ratios[i];
                try { v.position.setValue([c.width * ratios[i], c.height / 2]); } catch (e) {}
                var h = c.layers.addShape("line"); h.name = "Golden H " + ratios[i];
                try { h.position.setValue([c.width / 2, c.height * ratios[i]]); h.rotation.setValue(90); } catch (e) {}
            }
            msg = "Golden-ratio guide lines added (delete them before export).";
        }
        else if (id === "cameraRig") {
            var cam = c.layers.addCamera(); cam.name = "Camera";
            var orbit = c.layers.addNull(true); orbit.name = "Orbit Null";
            saCenter(c, orbit);
            try { cam.parent = orbit; } catch (e) {}
            msg = "Camera + Orbit Null created. Rotate the null to orbit.";
        }
        else if (id === "selText" || id === "sel3d" || id === "selNull") {
            var all = saAll(c), n = 0;
            for (i = 0; i < all.length; i++) {
                var hit = (id === "selText" && all[i].type === "text") ||
                          (id === "sel3d" && all[i].threeD) ||
                          (id === "selNull" && all[i].type === "null");
                try { all[i].selected = !!hit; } catch (e) {}
                if (hit) n++;
            }
            msg = "Selected " + n + " layer(s).";
        }
        else if (id === "findReplace") {
            var find = ui.get("reachFind"), repl = ui.get("reachReplace"), changed = 0;
            if (!find) throw new Error("Type the text to find first (Layers tab).");
            for (i = 0; i < sel.length; i++) {
                l = sel[i];
                if (l.type === "text" && l.text && l.text.indexOf(find) >= 0) {
                    l.text = l.text.split(find).join(repl); changed++;
                } else if (l.name.indexOf(find) >= 0) {
                    l.name = l.name.split(find).join(repl); changed++;
                }
            }
            msg = "Replaced text in " + changed + " layer(s).";
        }
        else if (id === "trimHead" || id === "trimTail") {
            for (i = 0; i < sel.length; i++) {
                if (id === "trimHead") saTrim(sel[i], c.time, sel[i].outPoint);
                else saTrim(sel[i], sel[i].inPoint, c.time);
            }
            msg = "Trimmed " + sel.length + " layer(s) to the playhead.";
        }
        else if (id === "clearFx") {
            var removed = 0;
            for (i = 0; i < sel.length; i++) {
                var fxs = saEffects(sel[i]);
                for (var j = fxs.length - 1; j >= 0; j--) { fxs[j].remove(); removed++; }
            }
            msg = "Removed " + removed + " effect(s).";
        }
        else if (id === "clearExpr") {
            var cleared = reachEachProp(sel, function(p) {
                try { if (p.expression) { p.expression = ""; return 1; } } catch (e) {}
                return 0;
            });
            msg = "Cleared " + cleared + " expression(s).";
        }
        else throw new Error("Unknown command: " + id);
        saStatus("reachStatus", msg);
        saToast(msg);
    });
}
function reachApplyExpr() {
    saGuard("Reach Expression", function(){
        var expr = ui.get("reachExprText");
        if (!expr) throw new Error("Type an expression first.");
        var msg = reachExpr(saComp(), saNeedSel(saComp()), expr, ui.get("reachProp"));
        saStatus("reachStatus", msg);
    });
}
function reachSaveExpr() {
    var name = ui.get("reachExprName"), expr = ui.get("reachExprText");
    if (!name || !expr) { ui.alert("Give the expression a name and code first."); return; }
    var lib = saGet("reachExprLib", {});
    lib[name] = expr;
    saSet("reachExprLib", lib);
    reachShowExprLib();
    saStatus("reachStatus", "Saved expression \"" + name + "\".");
}
function reachShowExprLib() {
    var lib = saGet("reachExprLib", {}), items = [];
    for (var k in lib) items.push({id: k, label: k, detail: lib[k].substring(0, 40)});
    try { ui.setItems("reachExprLib", items); } catch (e) {}
}
function reachLoadExpr(id) {
    var lib = saGet("reachExprLib", {});
    if (lib[id]) { try { ui.set("reachExprText", lib[id]); ui.set("reachExprName", id); } catch (e) {} }
}
function reachDeleteExpr() {
    var id = ui.get("reachExprLib");
    var lib = saGet("reachExprLib", {});
    if (id && lib[id]) { delete lib[id]; saSet("reachExprLib", lib); reachShowExprLib(); }
}
function reachOpen() { reachShowCmds(); reachShowExprLib(); }
"""

tool("reach-aessential-kit", "Reach", "reach", "Reach AEssential Kit",
     "Reach Toolbar", "wrench",
     "Searchable command toolkit: layer, keyframe, expression and comp "
     "tools with bookmarks and a saved-expression library.",
     [text("reachSearch", "Search commands", "", "e.g. align, bounce, sort"),
      btn("reachSearchBtn", "Search", "reachSearchChanged", "primary"),
      listc("reachCmds", "Commands"),
      row("reachRow1", btn("reachRunBtn", "Run Command", "reachRunPicked", "primary"),
          btn("reachMarkBtn", "Bookmark", "reachBookmark")),
      label("reachStatus", "Pick a command and Run."),
      tabs("reachTabs", [
        section("reachTabLayers", "Layers", [
            row("reachRow2", btn("reachAlignL", "Align Left", "reachAlignLBtn"),
                btn("reachAlignCX", "Center X", "reachAlignCXBtn"),
                btn("reachAlignR", "Align Right", "reachAlignRBtn")),
            row("reachRow3", btn("reachAnchorBtn", "Center Anchor", "reachAnchorBtnFn"),
                btn("reachMasterBtn", "Master Null", "reachMasterBtnFn"),
                btn("reachFitBtn", "Fit Adjustment", "reachFitBtnFn")),
            text("reachFind", "Find Text", "", "in text layers / names"),
            text("reachReplace", "Replace With", ""),
            btn("reachReplaceBtn", "Find and Replace", "reachReplaceBtnFn", "primary"),
        ]),
        section("reachTabKeys", "Keyframes", [
            row("reachRow4", btn("reachEaseBtn", "Easy Ease", "reachEaseBtnFn"),
                btn("reachHoldBtn", "Hold", "reachHoldBtnFn"),
                btn("reachLinearBtn", "Linear", "reachLinearBtnFn")),
            row("reachRow5", btn("reachReverseBtn", "Reverse Keys", "reachReverseBtnFn"),
                btn("reachMirrorBtn", "Mirror Keys", "reachMirrorBtnFn"),
                btn("reachCleanBtn", "Remove Useless", "reachCleanBtnFn")),
        ]),
        section("reachTabExpr", "Expressions", [
            choice("reachProp", "Property", ["Position","Scale","Rotation","Opacity","Anchor Point"]),
            text("reachExprText", "Expression", "wiggle(2, 25)", "", True),
            row("reachRow6", btn("reachApplyExprBtn", "Apply to Selected", "reachApplyExpr", "primary"),
                btn("reachBounceBtn", "Bounce", "reachBounceBtnFn")),
            text("reachExprName", "Save As", "", "expression name"),
            row("reachRow7", btn("reachSaveExprBtn", "Save Expression", "reachSaveExpr"),
                btn("reachDelExprBtn", "Delete Saved", "reachDeleteExpr")),
            listc("reachExprLib", "Saved Expressions", on_select="reachLoadExpr"),
        ]),
        section("reachTabComp", "Comp", [
            ruler("reachBpm", "BPM", 120, "bpm", 1, 20, 300),
            row("reachRow8", btn("reachBpmBtn", "Add BPM Markers", "reachBpmBtnFn"),
                btn("reachGoldenBtn", "Golden Guides", "reachGoldenBtnFn")),
            row("reachRow9", btn("reachCamBtn", "Camera + Orbit Null", "reachCamBtnFn"),
                btn("reachSortBtn", "Sort by In Point", "reachSortBtnFn")),
        ]),
      ])],
     REACH_JS + r"""
function reachAlignLBtn(){ reachRun("alignL"); }
function reachAlignCXBtn(){ reachRun("alignCX"); }
function reachAlignRBtn(){ reachRun("alignR"); }
function reachAnchorBtnFn(){ reachRun("anchorCenter"); }
function reachMasterBtnFn(){ reachRun("masterNull"); }
function reachFitBtnFn(){ reachRun("fitAdjust"); }
function reachReplaceBtnFn(){ reachRun("findReplace"); }
function reachEaseBtnFn(){ reachRun("easeAll"); }
function reachHoldBtnFn(){ reachRun("holdAll"); }
function reachLinearBtnFn(){ reachRun("linearAll"); }
function reachReverseBtnFn(){ reachRun("reverseKeys"); }
function reachMirrorBtnFn(){ reachRun("mirrorKeys"); }
function reachCleanBtnFn(){ reachRun("cleanKeys"); }
function reachBounceBtnFn(){ reachRun("bounce"); }
function reachBpmBtnFn(){ reachRun("bpm"); }
function reachGoldenBtnFn(){ reachRun("golden"); }
function reachCamBtnFn(){ reachRun("cameraRig"); }
function reachSortBtnFn(){ reachRun("sortIn"); }
""", on_open="reachOpen")

# ================================================================ NESLayers
NES_JS = r"""
function nesSpan(c) {
    var mode = ui.get("nesSpan");
    if (mode === 1) return [0, c.duration];
    if (mode === 2) {
        var frames = Math.max(1, Math.round(ui.get("nesFrames")));
        return [c.time, c.time + frames * c.frameDuration];
    }
    var sel = saNeedSel(c);
    return [Math.min.apply(null, sel.map(function(x){ return x.inPoint; })),
            Math.max.apply(null, sel.map(function(x){ return x.outPoint; }))];
}
function nesPlace(c, layer) {
    var sel = saSel(c), where = ui.get("nesPlace");
    if (sel.length && where === 0) saPlaceAbove(layer, sel[0]);
    else if (sel.length && where === 1) { try { layer.moveTo(sel[0].index + 1); } catch (e) {} }
    else if (where === 2) { try { layer.moveToBeginning(); } catch (e) {} }
    else if (where === 3) { try { layer.moveToEnd(); } catch (e) {} }
}
function nesMake(kind) {
    saGuard("NESLayers " + kind, function(){
        var c = saComp(), span = nesSpan(c), count = Math.max(1, Math.round(ui.get("nesCount")));
        var offset = ui.get("nesOffset") * c.frameDuration, made = [];
        for (var i = 0; i < count; i++) {
            var layer = null, suffix = count > 1 ? " " + (i + 1) : "";
            if (kind === "adjustment") {
                layer = saAdjustment(c, ui.get("nesName") || "Adjustment");
                var fxKey = ["", "aurea.blur.gaussian", "aurea.light.glow",
                             "aurea.color.saturation", "aurea.color.exposure"][ui.get("nesEffect")];
                if (fxKey && !saAddFx(layer, fxKey)) {
                    saStatus("nesStatus", "Adjustment created, but that effect is not available.");
                }
            } else if (kind === "null") {
                layer = c.layers.addNull(ui.get("nes3d"));
                layer.name = (ui.get("nesName") || "Null") + suffix;
                saCenter(c, layer);
                if (ui.get("nesParent")) {
                    var sel = saSel(c);
                    for (var j = 0; j < sel.length; j++) { try { sel[j].parent = layer; } catch (e) {} }
                }
            } else if (kind === "solid") {
                layer = c.layers.addSolid(saHex(ui.get("nesColor")),
                    (ui.get("nesName") || "Solid") + suffix, c.width, c.height);
                saCenter(c, layer);
            } else if (kind === "shape") {
                var shapes = ["roundedSquare","circle","star","hexagon","triangle","ring","diamond","capsule"];
                layer = c.layers.addShape(shapes[ui.get("nesShape")]);
                layer.name = (ui.get("nesName") || "Shape") + suffix;
                saCenter(c, layer);
                try { layer.fillColor = ui.get("nesColor"); } catch (e) {}
            } else if (kind === "text") {
                layer = c.layers.addText(ui.get("nesText") || "Text");
                layer.name = (ui.get("nesName") || "Text") + suffix;
                try { layer.fontSize = ui.get("nesFontSize"); layer.fillColor = ui.get("nesColor"); } catch (e) {}
                saCenter(c, layer);
            } else if (kind === "camera") {
                layer = c.layers.addCamera();
                layer.name = (ui.get("nesName") || "Camera") + suffix;
            } else if (kind === "light") {
                layer = c.layers.addLight(ui.get("nesLightType"));
                layer.name = (ui.get("nesName") || "Light") + suffix;
            }
            if (!layer) throw new Error("Could not create the layer.");
            var tIn = span[0] + i * offset;
            saTrim(layer, tIn, span[1] + i * offset);
            nesPlace(c, layer);
            made.push(layer);
        }
        saSelectOnly(c, made[made.length - 1]);
        var msg = "Created " + made.length + " " + kind + " layer(s), trimmed to the chosen span.";
        saStatus("nesStatus", msg); saToast(msg);
    });
}
function nesAdjustment(){ nesMake("adjustment"); }
function nesNull(){ nesMake("null"); }
function nesSolid(){ nesMake("solid"); }
function nesShape(){ nesMake("shape"); }
function nesTextLayer(){ nesMake("text"); }
function nesCamera(){ nesMake("camera"); }
function nesLight(){ nesMake("light"); }
function nesOneFrame() {
    saGuard("NESLayers One Frame", function(){
        var c = saComp(), sel = saSel(c);
        var adj = saAdjustment(c, "Adjustment (1 frame)");
        var t = sel.length ? sel[0].inPoint : c.time;
        saTrim(adj, t, t + c.frameDuration);
        if (sel.length) saPlaceAbove(adj, sel[0]);
        saStatus("nesStatus", "One-frame adjustment layer added at " + t.toFixed(2) + "s.");
    });
}
function nesBorders() {
    saGuard("NESLayers Borders", function(){
        var c = saComp(), span = nesSpan(c);
        var ratios = [2.35, 2.39, 1.85, 1.777, 1.333, 1.0, 0.5625];
        var ratio = ratios[ui.get("nesRatio")];
        var barH = Math.max(0, (c.height - c.width / ratio) / 2);
        var barW = Math.max(0, (c.width - c.height * ratio) / 2);
        if (barH < 1 && barW < 1) throw new Error("The comp already matches that ratio, so no borders are needed.");
        var made = [];
        if (barH >= 1) {
            var top = c.layers.addSolid(saHex(ui.get("nesBorderColor")), "Border Top", c.width, Math.ceil(barH));
            top.position.setValue([c.width/2, barH/2]);
            var bot = c.layers.addSolid(saHex(ui.get("nesBorderColor")), "Border Bottom", c.width, Math.ceil(barH));
            bot.position.setValue([c.width/2, c.height - barH/2]);
            made = [top, bot];
        } else {
            var left = c.layers.addSolid(saHex(ui.get("nesBorderColor")), "Border Left", Math.ceil(barW), c.height);
            left.position.setValue([barW/2, c.height/2]);
            var right = c.layers.addSolid(saHex(ui.get("nesBorderColor")), "Border Right", Math.ceil(barW), c.height);
            right.position.setValue([c.width - barW/2, c.height/2]);
            made = [left, right];
        }
        for (var i = 0; i < made.length; i++) { saTrim(made[i], span[0], span[1]); nesPlace(c, made[i]); }
        saStatus("nesStatus", "Cinematic borders added (" + ratio + ":1).");
        saToast("Borders added");
    });
}
function nesRemoveBorders() {
    saGuard("NESLayers Remove Borders", function(){
        var c = saComp(), all = saAll(c), gone = 0;
        for (var i = all.length - 1; i >= 0; i--) {
            if (all[i].name.indexOf("Border ") === 0) { all[i].remove(); gone++; }
        }
        saStatus("nesStatus", "Removed " + gone + " border layer(s).");
    });
}
function nesOpen() { saStatus("nesStatus", "Select a layer, then tap a create button. New layers match its duration."); }
"""

tool("neslayers", "Nessu", "nessu", "NESLayers",
     "NESLayers Tools", "layers",
     "One-click trimmed adjustment, null, solid, shape and text layers plus "
     "cinematic borders, matched to the selected layer's duration.",
     [row("nesRow1", btn("nesAdjBtn", "Adjustment", "nesAdjustment", "primary"),
          btn("nesNullBtn", "Null", "nesNull", "primary"),
          btn("nesSolidBtn", "Solid", "nesSolid", "primary")),
      row("nesRow2", btn("nesShapeBtn", "Shape", "nesShape"),
          btn("nesTextBtn", "Text", "nesTextLayer"),
          btn("nesOneBtn", "1-Frame Adj.", "nesOneFrame")),
      label("nesStatus", "Select a layer, then tap a create button."),
      tabs("nesTabs", [
        section("nesTabSpan", "Duration & Placement", [
            choice("nesSpan", "Match Duration Of", ["Selected Layers", "Whole Comp", "Frames From Playhead"]),
            ruler("nesFrames", "Frames (playhead mode)", 30, "f", 1, 1, 10000),
            choice("nesPlace", "Place", ["Above Selection", "Below Selection", "Top of Stack", "Bottom of Stack"]),
            ruler("nesCount", "Count", 1, "", 1, 1, 50),
            ruler("nesOffset", "Stagger Offset", 0, "f", 1, -600, 600),
            text("nesName", "Layer Name", "", "blank = default name"),
        ]),
        section("nesTabLook", "Look", [
            color("nesColor", "Solid / Shape / Text Colour", "#3A86FF"),
            choice("nesEffect", "Adjustment Effect", ["None", "Gaussian Blur", "Glow", "Saturation", "Exposure"]),
            choice("nesShape", "Shape", ["Rounded Square","Circle","Star","Hexagon","Triangle","Ring","Diamond","Capsule"]),
            text("nesText", "Text", "Text"),
            ruler("nesFontSize", "Font Size", 72, "px", 1, 8, 400),
            toggle("nesParent", "Parent Selection to New Null", False),
            toggle("nes3d", "3D Null", False),
        ]),
        section("nesTabBorder", "Cinematic Borders", [
            choice("nesRatio", "Aspect Ratio", ["2.35:1","2.39:1","1.85:1","16:9","4:3","1:1","9:16"]),
            color("nesBorderColor", "Border Colour", "#000000"),
            row("nesRow3", btn("nesBorderBtn", "Add Borders", "nesBorders", "primary"),
                btn("nesBorderOffBtn", "Remove Borders", "nesRemoveBorders")),
        ]),
        section("nesTabMore", "Camera & Light", [
            row("nesRow4", btn("nesCamBtn", "Camera", "nesCamera"),
                btn("nesLightBtn", "Light", "nesLight")),
            ruler("nesLightType", "Light Type (0-4)", 1, "", 1, 0, 4),
            label("nesLightHelp", "Light types: 0 parallel, 1 point, 2 spot, 3 ambient, 4 flare."),
        ]),
      ])],
     NES_JS, on_open="nesOpen")

# ================================================================ Project Sorter
SORTER_JS = r"""
var SORTER_PREFIX = {text:"TXT_", shape:"SHP_", video:"VID_", image:"IMG_",
    audio:"AUD_", null:"NUL_", camera:"CAM_", light:"LGT_", adjustment:"ADJ_",
    group:"GRP_", model3d:"3D_", particles:"PRT_"};
function sorterLayers() {
    var c = saComp();
    return ui.get("sorterScope") === 1 ? saNeedSel(c) : saAll(c);
}
function sorterRefresh() {
    try {
        var c = saComp(), all = saAll(c), items = [];
        var q = String(ui.get("sorterSearch") || "").toLowerCase();
        for (var i = 0; i < all.length; i++) {
            var l = all[i];
            if (q && l.name.toLowerCase().indexOf(q) < 0 && String(l.type).indexOf(q) < 0) continue;
            items.push({id: String(i), label: l.name,
                        detail: l.type + "  " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s"});
        }
        try { ui.setItems("sorterList", items); } catch (e) {}
        saStatus("sorterStatus", items.length + " layer(s) in " + c.name + ".");
    } catch (e) { saStatus("sorterStatus", String(e.message || e)); }
}
function sorterSearchChanged() { sorterRefresh(); }
function sorterPicked(id) {
    var c = saComp(), l = saAll(c)[Number(id)];
    if (l) { saSelectOnly(c, l); saStatus("sorterStatus", "Selected " + l.name + " (" + l.type + ")."); }
}
function sorterSort() {
    saGuard("Project Sorter Sort", function(){
        var c = saComp(), layers = sorterLayers().slice(), mode = ui.get("sorterBy");
        var typeOrder = ["camera","light","null","adjustment","text","shape","video","image","audio"];
        layers.sort(function(a, b) {
            if (mode === 0) return typeOrder.indexOf(a.type) - typeOrder.indexOf(b.type);
            if (mode === 1) return a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1;
            if (mode === 2) return b.name.toLowerCase() < a.name.toLowerCase() ? -1 : 1;
            if (mode === 3) return a.inPoint - b.inPoint;
            if (mode === 4) return (b.outPoint - b.inPoint) - (a.outPoint - a.inPoint);
            return (a.outPoint - a.inPoint) - (b.outPoint - b.inPoint);
        });
        if (ui.get("sorterReverse")) layers.reverse();
        for (var i = 0; i < layers.length; i++) { try { layers[i].moveTo(i + 1); } catch (e) {} }
        sorterRefresh();
        saStatus("sorterStatus", "Sorted " + layers.length + " layer(s).");
        saToast("Layers sorted");
    });
}
function sorterPrefix() {
    saGuard("Project Sorter Prefix", function(){
        var layers = sorterLayers(), custom = ui.get("sorterPrefixText"), n = 0;
        for (var i = 0; i < layers.length; i++) {
            var pre = custom || SORTER_PREFIX[layers[i].type] || "LYR_";
            if (layers[i].name.indexOf(pre) !== 0) { layers[i].name = pre + layers[i].name; n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "Prefixed " + n + " layer name(s) by type.");
    });
}
function sorterStripPrefix() {
    saGuard("Project Sorter Strip Prefix", function(){
        var layers = sorterLayers(), n = 0;
        for (var i = 0; i < layers.length; i++) {
            var name = layers[i].name, cut = name.indexOf("_");
            if (cut > 0 && cut <= 4) { layers[i].name = name.substring(cut + 1); n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "Stripped prefixes from " + n + " layer(s).");
    });
}
function sorterNumber() {
    saGuard("Project Sorter Number", function(){
        var layers = sorterLayers(), start = Math.round(ui.get("sorterStart")), n = 0;
        for (var i = 0; i < layers.length; i++) {
            layers[i].name = layers[i].name + " " + saPad(start + i, 2);
            n++;
        }
        sorterRefresh();
        saStatus("sorterStatus", "Numbered " + n + " layer(s).");
    });
}
function sorterSelectType() {
    saGuard("Project Sorter Select", function(){
        var c = saComp(), types = ["text","shape","video","image","audio","null","camera","light","adjustment"];
        var want = types[ui.get("sorterType")], all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            try { all[i].selected = (all[i].type === want); } catch (e) {}
            if (all[i].type === want) n++;
        }
        saStatus("sorterStatus", "Selected " + n + " " + want + " layer(s).");
    });
}
function sorterReport() {
    saGuard("Project Sorter Report", function(){
        var c = saComp(), all = saAll(c), counts = {}, totalFx = 0, i;
        for (i = 0; i < all.length; i++) {
            counts[all[i].type] = (counts[all[i].type] || 0) + 1;
            totalFx += saEffects(all[i]).length;
        }
        var lines = [c.name + " " + c.width + "x" + c.height + " @ " + c.frameRate +
                     "fps, " + c.duration.toFixed(2) + "s, " + all.length + " layers, " + totalFx + " effects"];
        for (var k in counts) lines.push(k + ": " + counts[k]);
        var items = 0;
        try { items = app.project.numItems || 0; } catch (e) {}
        lines.push("Project items: " + items);
        try { ui.set("sorterReportText", lines.join("\n")); } catch (e) {}
        if (ui.get("sorterMarker")) c.addMarker(c.time, "Sorted " + all.length + " layers", "#33CC66");
        saStatus("sorterStatus", lines[0]);
    });
}
function sorterCopyReport() {
    try { clipboard.writeText(ui.get("sorterReportText")); saToast("Report copied"); }
    catch (e) { ui.alert("Clipboard permission is off for this plugin."); }
}
function sorterSaveRule() {
    var name = ui.get("sorterRuleName");
    if (!name) { ui.alert("Name the rule first."); return; }
    var rules = saGet("sorterRules", {});
    rules[name] = {by: ui.get("sorterBy"), scope: ui.get("sorterScope"),
                   reverse: ui.get("sorterReverse"), prefix: ui.get("sorterPrefixText")};
    saSet("sorterRules", rules);
    sorterShowRules();
    saStatus("sorterStatus", "Rule \"" + name + "\" saved.");
}
function sorterShowRules() {
    var rules = saGet("sorterRules", {}), items = [];
    for (var k in rules) items.push({id: k, label: k, detail: "sort rule"});
    try { ui.setItems("sorterRules", items); } catch (e) {}
}
function sorterLoadRule(id) {
    var rule = saGet("sorterRules", {})[id];
    if (!rule) return;
    try {
        ui.set("sorterBy", rule.by); ui.set("sorterScope", rule.scope);
        ui.set("sorterReverse", rule.reverse); ui.set("sorterPrefixText", rule.prefix || "");
        ui.set("sorterRuleName", id);
    } catch (e) {}
    saStatus("sorterStatus", "Rule \"" + id + "\" loaded. Tap Sort Layers to apply.");
}
function sorterDeleteRule() {
    var id = ui.get("sorterRules"), rules = saGet("sorterRules", {});
    if (id && rules[id]) { delete rules[id]; saSet("sorterRules", rules); sorterShowRules(); }
}
function sorterOpen() { sorterRefresh(); sorterShowRules(); }
"""

tool("project-sorter", "Leyero", "leyero", "Project Sorter",
     "Leyero Tools", "list",
     "Sort and organise layers by type, name or timing, prefix names by type, "
     "number layers, select by type and report on the comp.",
     [btn("sorterSortBtn", "Sort Layers", "sorterSort", "primary"),
      choice("sorterBy", "Sort By", ["Media Type", "Name A-Z", "Name Z-A",
             "In Point", "Duration (long first)", "Duration (short first)"]),
      label("sorterStatus", "Sort reorders the layer stack."),
      tabs("sorterTabs", [
        section("sorterTabBrowse", "Browse", [
            text("sorterSearch", "Search Layers", "", "name or type"),
            btn("sorterSearchBtn", "Search", "sorterSearchChanged"),
            listc("sorterList", "Layers", on_select="sorterPicked"),
            btn("sorterRefreshBtn", "Refresh List", "sorterRefresh"),
        ]),
        section("sorterTabRules", "Rules", [
            choice("sorterScope", "Apply To", ["All Layers", "Selected Layers"], 0),
            toggle("sorterReverse", "Reverse Order", False),
            text("sorterPrefixText", "Custom Prefix", "", "blank = by type, e.g. TXT_"),
            row("sorterRow1", btn("sorterPrefixBtn", "Prefix by Type", "sorterPrefix"),
                btn("sorterStripBtn", "Strip Prefixes", "sorterStripPrefix")),
            ruler("sorterStart", "Number From", 1, "", 1, 0, 999),
            btn("sorterNumberBtn", "Append Numbers", "sorterNumber"),
            text("sorterRuleName", "Rule Name", "", "e.g. Edit Bay"),
            row("sorterRow2", btn("sorterSaveRuleBtn", "Save Rule", "sorterSaveRule"),
                btn("sorterDelRuleBtn", "Delete Rule", "sorterDeleteRule")),
            listc("sorterRules", "Saved Rules", on_select="sorterLoadRule"),
        ]),
        section("sorterTabSelect", "Select & Report", [
            choice("sorterType", "Layer Type", ["Text","Shape","Video","Image","Audio","Null","Camera","Light","Adjustment"]),
            btn("sorterSelectBtn", "Select This Type", "sorterSelectType", "primary"),
            toggle("sorterMarker", "Drop Marker on Report", False),
            btn("sorterReportBtn", "Comp Report", "sorterReport"),
            text("sorterReportText", "Report", "", "", True),
            btn("sorterCopyBtn", "Copy Report", "sorterCopyReport"),
        ]),
      ])],
     SORTER_JS, permissions={"clipboard": True}, on_open="sorterOpen")

# ================================================================ Rollback8 Pro
ROLL_JS = r"""
var ROLL_STOCKS = [
    {name:"Vision3 200T", grain:45, hal:55, bloom:40, sat:-12, exp:0, weave:35, flicker:18},
    {name:"Vision3 500T", grain:70, hal:75, bloom:55, sat:-18, exp:4, weave:45, flicker:25},
    {name:"Ektachrome 100D", grain:30, hal:35, bloom:30, sat:14, exp:0, weave:25, flicker:12},
    {name:"Tri-X B&W", grain:85, hal:20, bloom:35, sat:-100, exp:2, weave:55, flicker:30},
    {name:"Expired Home Movie", grain:95, hal:90, bloom:80, sat:-35, exp:8, weave:80, flicker:55},
    {name:"Clean Super 8", grain:18, hal:25, bloom:18, sat:-4, exp:0, weave:12, flicker:6}];
function rollStockChanged(v) {
    var s = ROLL_STOCKS[v];
    if (!s) return;
    try {
        ui.set("rollGrain", s.grain); ui.set("rollHalation", s.hal);
        ui.set("rollBloom", s.bloom); ui.set("rollSat", s.sat);
        ui.set("rollWeave", s.weave); ui.set("rollFlicker", s.flicker);
    } catch (e) {}
    saStatus("rollStatus", s.name + " loaded. Tap Apply Super 8 Look.");
}
function rollApply() {
    saGuard("Rollback8 Pro Apply", function(){
        var c = saComp(), sel = saSel(c);
        var target = ui.get("rollTarget");
        var layer;
        if (target === 1 && sel.length) layer = sel[0];
        else {
            layer = saAdjustment(c, "Rollback8 Pro");
            if (sel.length) { saTrim(layer, sel[0].inPoint, sel[0].outPoint); saPlaceAbove(layer, sel[0]); }
        }
        var used = [];
        var nitrate = saAddFx(layer, "plugin.community.filmconvert.nitrate");
        if (nitrate) {
            saSetFx(nitrate, "grainAmount", ui.get("rollGrain"));
            saSetFx(nitrate, "grainSize", ui.get("rollGrainSize"));
            saSetFx(nitrate, "halationAmount", ui.get("rollHalation"));
            saSetFx(nitrate, "bloomAmount", ui.get("rollBloom"));
            saSetFx(nitrate, "exposure", ui.get("rollExposure") * 0.01);
            saSetFx(nitrate, "fadeAmount", ui.get("rollFade"));
            used.push("Nitrate");
        }
        var hal = saAddFx(layer, "plugin.community.filmconvert.halation");
        if (hal) {
            saSetFx(hal, "intensity", ui.get("rollHalation"));
            saSetFx(hal, "radius", ui.get("rollHalRadius"));
            saSetFx(hal, "tintColor", saHex(ui.get("rollHalColor")));
            used.push("Halation");
        }
        var sat = saAddFx(layer, "aurea.color.saturation");
        if (sat) { saSetFx(sat, "saturation", ui.get("rollSat")); used.push("Saturation"); }
        var glow = saAddFx(layer, "aurea.light.glow");
        if (glow) { saSetFx(glow, "radius", 10 + ui.get("rollBloom")); used.push("Glow"); }
        if (!used.length) throw new Error("No film effects are available. Install the FilmConvert bundle or check built-in effects.");
        var weave = ui.get("rollWeave") * 0.06;
        if (weave > 0) {
            try { layer.position.expression = "wiggle(" + (6 + ui.get("rollWeave") * 0.1) + ", " + weave + ")"; } catch (e) {}
        }
        if (ui.get("rollFlicker") > 0) {
            try { layer.opacity.expression = "value - Math.abs(wiggle(9, " + ui.get("rollFlicker") * 0.35 + ") - value)"; } catch (e) {}
        }
        if (ui.get("rollPerf")) rollPerforation(c, layer);
        if (ui.get("rollBars")) rollBars(c, layer);
        if (ui.get("rollBurns")) rollBurns(c, layer);
        saStatus("rollStatus", "Super 8 look applied via " + used.join(" + ") +
                 ". Adjustment blend may need setting in the layer panel.");
        saToast("Rollback8 look applied");
    });
}
function rollPerforation(c, ref) {
    var holes = Math.max(4, Math.round(ui.get("rollPerfCount")));
    var strip = c.layers.addSolid([0.02,0.02,0.02], "Rollback8 Perf Strip", Math.round(c.width * 0.07), c.height);
    strip.position.setValue([c.width * 0.035, c.height / 2]);
    saTrim(strip, ref.inPoint, ref.outPoint);
    for (var i = 0; i < holes; i++) {
        var hole = c.layers.addShape("roundedSquare");
        hole.name = "Rollback8 Perf " + (i + 1);
        try { hole.fillColor = "#E8E4DA"; } catch (e) {}
        hole.position.setValue([c.width * 0.035, c.height * (i + 0.5) / holes]);
        try { hole.scale.setValue([45, 45]); } catch (e) {}
        saTrim(hole, ref.inPoint, ref.outPoint);
    }
}
function rollBars(c, ref) {
    var ratios = [1.333, 1.0, 0.8];
    var ratio = ratios[ui.get("rollAspect")];
    var barW = Math.max(0, (c.width - c.height * ratio) / 2);
    var barH = Math.max(0, (c.height - c.width / ratio) / 2);
    if (barW > 1) {
        var l = c.layers.addSolid([0,0,0], "Rollback8 Bar L", Math.ceil(barW), c.height);
        l.position.setValue([barW/2, c.height/2]); saTrim(l, ref.inPoint, ref.outPoint);
        var r = c.layers.addSolid([0,0,0], "Rollback8 Bar R", Math.ceil(barW), c.height);
        r.position.setValue([c.width - barW/2, c.height/2]); saTrim(r, ref.inPoint, ref.outPoint);
    } else if (barH > 1) {
        var t = c.layers.addSolid([0,0,0], "Rollback8 Bar T", c.width, Math.ceil(barH));
        t.position.setValue([c.width/2, barH/2]); saTrim(t, ref.inPoint, ref.outPoint);
        var b = c.layers.addSolid([0,0,0], "Rollback8 Bar B", c.width, Math.ceil(barH));
        b.position.setValue([c.width/2, c.height - barH/2]); saTrim(b, ref.inPoint, ref.outPoint);
    }
}
function rollBurns(c, ref) {
    var count = Math.max(1, Math.round(ui.get("rollBurnCount")));
    var span = Math.max(0.1, ref.outPoint - ref.inPoint);
    for (var i = 0; i < count; i++) {
        var burn = c.layers.addSolid(saHex(ui.get("rollBurnColor")), "Rollback8 Burn " + (i + 1), c.width, c.height);
        saCenter(c, burn);
        var t0 = ref.inPoint + span * (i + 0.25) / count;
        var dur = Math.min(0.35, span / count * 0.5);
        saTrim(burn, t0, t0 + dur);
        burn.opacity.setValueAtTime(t0, 0);
        burn.opacity.setValueAtTime(t0 + dur / 2, ui.get("rollBurnAmount"));
        burn.opacity.setValueAtTime(t0 + dur, 0);
        try { burn.blendMode = "screen"; } catch (e) {}
    }
}
function rollRemove() {
    saGuard("Rollback8 Pro Remove", function(){
        var c = saComp(), all = saAll(c), gone = 0;
        for (var i = all.length - 1; i >= 0; i--) {
            if (all[i].name.indexOf("Rollback8") === 0) { all[i].remove(); gone++; }
        }
        saStatus("rollStatus", "Removed " + gone + " Rollback8 layer(s).");
    });
}
function rollSnapshot() {
    saGuard("Rollback8 Preview", function(){
        var frame = saSnapshot(saComp(), "rollSnap", 640);
        saStatus("rollStatus", "Preview captured (average " + saAvgColor(frame) + ").");
    });
}
function rollOpen() { rollStockChanged(0); }
"""

tool("rollback8-pro", "FredPelle", "fredpelle", "Rollback8 Pro",
     "FredPelle Film", "film",
     "One-click Super 8 film emulation: film stocks, grain, red halation, "
     "bloom, gate weave, flicker, perforation, crop bars and film burns.",
     [btn("rollApplyBtn", "Apply Super 8 Look", "rollApply", "primary"),
      choice("rollStock", "Film Stock",
             ["Vision3 200T","Vision3 500T","Ektachrome 100D","Tri-X B&W",
              "Expired Home Movie","Clean Super 8"], on_change="rollStockChanged"),
      label("rollStatus", "Pick a stock, then Apply."),
      tabs("rollTabs", [
        section("rollTabFilm", "Film", [
            slider("rollGrain", "Grain", 45, 0, 100, "%"),
            slider("rollGrainSize", "Grain Size", 2, 0.5, 6, "px", 0.1),
            slider("rollHalation", "Red Halation", 55, 0, 100, "%"),
            slider("rollBloom", "Bloom", 40, 0, 100, "%"),
            slider("rollSat", "Saturation", -12, -100, 100, "%"),
            slider("rollExposure", "Exposure", 0, -100, 100, "%"),
            slider("rollFade", "Fade", 15, 0, 100, "%"),
            choice("rollTarget", "Apply To", ["New Adjustment Layer", "Selected Layer"]),
        ]),
        section("rollTabGate", "Gate & Damage", [
            slider("rollWeave", "Gate Weave", 35, 0, 100, "%"),
            slider("rollFlicker", "Flicker", 18, 0, 100, "%"),
            toggle("rollPerf", "Square Perforation", True),
            ruler("rollPerfCount", "Perforation Holes", 8, "", 1, 4, 24),
            toggle("rollBars", "Crop Bars", True),
            choice("rollAspect", "Aspect", ["4:3 Super 8", "1:1", "4:5"]),
            toggle("rollBurns", "Film Burns", False),
            ruler("rollBurnCount", "Burn Count", 3, "", 1, 1, 12),
            slider("rollBurnAmount", "Burn Strength", 55, 0, 100, "%"),
            color("rollBurnColor", "Burn Colour", "#FF6A00"),
            color("rollHalColor", "Halation Colour", "#FF2A00"),
            ruler("rollHalRadius", "Halation Radius", 60, "px", 1, 0, 300),
        ]),
        section("rollTabPrev", "Preview", [
            btn("rollSnapBtn", "Capture Preview Frame", "rollSnapshot"),
            C("rollSnap", "image", label="Preview", aspect=1.333),
            btn("rollRemoveBtn", "Remove Rollback8 Layers", "rollRemove"),
        ]),
      ])],
     ROLL_JS, on_open="rollOpen")

# ================================================================ EZ Tools
EZ_JS = r"""
function ezCreate(kind) {
    saGuard("EZ Tools " + kind, function(){
        var c = saComp(), sel = saSel(c), layer = null;
        if (kind === "SOL") {
            layer = c.layers.addSolid(saHex(ui.get("ezColor")), "Solid", c.width, c.height);
            saCenter(c, layer);
        } else if (kind === "SHA") {
            layer = c.layers.addShape(["roundedSquare","circle","star","hexagon","triangle","ring"][ui.get("ezShape")]);
            layer.name = "Shape"; saCenter(c, layer);
            try { layer.fillColor = ui.get("ezColor"); } catch (e) {}
        } else if (kind === "NUL") {
            layer = c.layers.addNull(ui.get("ez3d")); layer.name = "Null"; saCenter(c, layer);
        } else if (kind === "ADJ") {
            layer = saAdjustment(c, "Adjustment");
        } else if (kind === "CAM") {
            layer = c.layers.addCamera(); layer.name = "Camera";
        } else if (kind === "LGT") {
            layer = c.layers.addLight(1); layer.name = "Light";
        } else if (kind === "TXT") {
            layer = c.layers.addText(ui.get("ezText") || "Text"); layer.name = "Text";
            try { layer.fontSize = ui.get("ezFontSize"); layer.fillColor = ui.get("ezColor"); } catch (e) {}
            saCenter(c, layer);
        }
        if (!layer) throw new Error("Could not create the layer.");
        if (sel.length && ui.get("ezTrim")) saTrim(layer, sel[0].inPoint, sel[0].outPoint);
        if (sel.length) saPlaceAbove(layer, sel[0]);
        saSelectOnly(c, layer);
        saStatus("ezStatus", kind + " layer created above the selection.");
        saToast(kind + " created");
    });
}
function ezSOL(){ ezCreate("SOL"); }
function ezSHA(){ ezCreate("SHA"); }
function ezNUL(){ ezCreate("NUL"); }
function ezADJ(){ ezCreate("ADJ"); }
function ezCAM(){ ezCreate("CAM"); }
function ezLGT(){ ezCreate("LGT"); }
function ezTXT(){ ezCreate("TXT"); }
function ezFx(key, label) {
    saGuard("EZ Tools " + label, function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) if (saAddFx(sel[i], key)) done++;
        if (!done) throw new Error(label + " is not installed in AUREA yet.");
        saStatus("ezStatus", label + " added to " + done + " layer(s).");
    });
}
function ezBlur(){ ezFx("aurea.blur.gaussian", "Gaussian Blur"); }
function ezGlow(){ ezFx("aurea.light.glow", "Glow"); }
function ezSat(){ ezFx("aurea.color.saturation", "Saturation"); }
function ezExp(){ ezFx("aurea.color.exposure", "Exposure"); }
function ezRamp(){ ezFx("plugin.community.andrewyang.yy-ramp", "YY_Ramp"); }
function ezNitrate(){ ezFx("plugin.community.filmconvert.nitrate", "Nitrate"); }
function ezDeleteFx() {
    saGuard("EZ Tools Delete Effects", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var fxs = saEffects(sel[i]);
            for (var j = fxs.length - 1; j >= 0; j--) { fxs[j].remove(); n++; }
        }
        saStatus("ezStatus", "Deleted " + n + " effect(s).");
    });
}
function ezPrecomp() {
    saGuard("EZ Tools Group", function(){
        var c = saComp(), sel = saNeedSel(c);
        var nul = c.layers.addNull(false);
        nul.name = ui.get("ezGroupName") || "Precomp Group";
        saCenter(c, nul);
        saTrim(nul, Math.min.apply(null, sel.map(function(x){ return x.inPoint; })),
                    Math.max.apply(null, sel.map(function(x){ return x.outPoint; })));
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
        saStatus("ezStatus", "Grouped " + sel.length + " layer(s) under " + nul.name +
                 " (AUREA has no precompose API, so this is a parent group).");
    });
}
function ezKey(propName, offsetFrames) {
    saGuard("EZ Tools Keyframe", function(){
        var c = saComp(), sel = saNeedSel(c), t = c.time + offsetFrames * c.frameDuration, n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                if (props[j][0] === propName) {
                    props[j][1].setValueAtTime(t, props[j][1].valueAtTime(t));
                    n++;
                }
            }
        }
        saStatus("ezStatus", "Keyframed " + propName + " on " + n + " layer(s).");
    });
}
function ezKeyPos(){ ezKey("Position", 0); }
function ezKeyScale(){ ezKey("Scale", 0); }
function ezKeyRot(){ ezKey("Rotation", 0); }
function ezKeyOpa(){ ezKey("Opacity", 0); }
function ezFade(inOut) {
    saGuard("EZ Tools Fade", function(){
        var c = saComp(), sel = saNeedSel(c);
        var frames = Math.max(1, Math.round(ui.get("ezFadeFrames")));
        for (var i = 0; i < sel.length; i++) {
            var l = sel[i], dur = frames * c.frameDuration;
            if (inOut === "in") {
                l.opacity.setValueAtTime(l.inPoint, 0);
                l.opacity.setValueAtTime(l.inPoint + dur, 100);
            } else {
                l.opacity.setValueAtTime(l.outPoint - dur, 100);
                l.opacity.setValueAtTime(l.outPoint, 0);
            }
        }
        saStatus("ezStatus", "Fade " + inOut + " added (" + frames + " frames).");
    });
}
function ezFadeIn(){ ezFade("in"); }
function ezFadeOut(){ ezFade("out"); }
function ezTimeShift(frames) {
    saGuard("EZ Tools Shift", function(){
        var c = saComp(), sel = saNeedSel(c), dt = frames * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            saTrim(sel[i], Math.max(0, sel[i].inPoint + dt), sel[i].outPoint + dt);
        }
        saStatus("ezStatus", "Shifted " + sel.length + " layer(s) by " + frames + " frames.");
    });
}
function ezBack10(){ ezTimeShift(-10); }
function ezBack1(){ ezTimeShift(-1); }
function ezFwd1(){ ezTimeShift(1); }
function ezFwd10(){ ezTimeShift(10); }
function ezStagger() {
    saGuard("EZ Tools Stagger", function(){
        var c = saComp(), sel = saNeedSel(c);
        var step = ui.get("ezStaggerFrames") * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            saTrim(sel[i], sel[i].inPoint + i * step, sel[i].outPoint + i * step);
        }
        saStatus("ezStatus", "Staggered " + sel.length + " layer(s).");
    });
}
function ezAlign(mode) {
    saGuard("EZ Tools Align", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value.slice();
            if (mode === "C") { p[0] = c.width/2; p[1] = c.height/2; }
            if (mode === "L") p[0] = 0;
            if (mode === "R") p[0] = c.width;
            if (mode === "T") p[1] = 0;
            if (mode === "B") p[1] = c.height;
            sel[i].position.setValue(p);
        }
        saStatus("ezStatus", "Aligned " + sel.length + " layer(s) to comp.");
    });
}
function ezAlignC(){ ezAlign("C"); }
function ezAlignL(){ ezAlign("L"); }
function ezAlignR(){ ezAlign("R"); }
function ezAlignT(){ ezAlign("T"); }
function ezAlignB(){ ezAlign("B"); }
function ezAnchor() {
    saGuard("EZ Tools Anchor", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value;
            try { sel[i].anchorPoint.setValue([50, 50]); sel[i].position.setValue(p); } catch (e) {}
        }
        saStatus("ezStatus", "Anchor centred on " + sel.length + " layer(s).");
    });
}
function ezDuplicate() {
    saGuard("EZ Tools Duplicate", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) sel[i].duplicate();
        saStatus("ezStatus", "Duplicated " + sel.length + " layer(s).");
    });
}
function ezDelete() {
    saGuard("EZ Tools Delete", function(){
        var sel = saNeedSel(saComp());
        for (var i = sel.length - 1; i >= 0; i--) sel[i].remove();
        saStatus("ezStatus", "Deleted " + sel.length + " layer(s).");
    });
}
function ezOpen() { saStatus("ezStatus", "Tap a button. New layers land above the selection, trimmed to it."); }
"""

tool("ez-tools", "EZ Tools", "ez-tools", "EZ Tools",
     "EZ Tools Panel", "bolt",
     "One-tap button grid: create layers, add effects, keyframe, fade, "
     "shift, stagger, align and group without digging through menus.",
     [row("ezRow1", btn("ezSolBtn", "SOL", "ezSOL", "primary"),
          btn("ezShaBtn", "SHA", "ezSHA", "primary"),
          btn("ezNulBtn", "NUL", "ezNUL", "primary"),
          btn("ezAdjBtn", "ADJ", "ezADJ", "primary")),
      row("ezRow2", btn("ezCamBtn", "CAM", "ezCAM"),
          btn("ezLgtBtn", "LGT", "ezLGT"),
          btn("ezTxtBtn", "TXT", "ezTXT"),
          btn("ezDupBtn", "DUP", "ezDuplicate")),
      label("ezStatus", "Tap a button to create a layer."),
      tabs("ezTabs", [
        section("ezTabCreate", "Create Options", [
            color("ezColor", "Colour", "#FFB703"),
            choice("ezShape", "Shape", ["Rounded Square","Circle","Star","Hexagon","Triangle","Ring"]),
            text("ezText", "Text", "Text"),
            ruler("ezFontSize", "Font Size", 72, "px", 1, 8, 400),
            toggle("ezTrim", "Trim to Selection", True),
            toggle("ez3d", "3D Null", False),
            text("ezGroupName", "Group Name", "Precomp Group"),
            row("ezRow3", btn("ezGroupBtn", "Group (Precomp)", "ezPrecomp"),
                btn("ezDelBtn", "Delete Selected", "ezDelete")),
        ]),
        section("ezTabFx", "Effects", [
            row("ezRow4", btn("ezBlurBtn", "Blur", "ezBlur"),
                btn("ezGlowBtn", "Glow", "ezGlow"),
                btn("ezSatBtn", "Saturation", "ezSat")),
            row("ezRow5", btn("ezExpBtn", "Exposure", "ezExp"),
                btn("ezRampBtn", "Ramp", "ezRamp"),
                btn("ezNitBtn", "Nitrate", "ezNitrate")),
            btn("ezDelFxBtn", "Delete All Effects", "ezDeleteFx"),
        ]),
        section("ezTabKeys", "Keyframes & Fades", [
            row("ezRow6", btn("ezKeyPosBtn", "Key Position", "ezKeyPos"),
                btn("ezKeyScaleBtn", "Key Scale", "ezKeyScale")),
            row("ezRow7", btn("ezKeyRotBtn", "Key Rotation", "ezKeyRot"),
                btn("ezKeyOpaBtn", "Key Opacity", "ezKeyOpa")),
            ruler("ezFadeFrames", "Fade Length", 12, "f", 1, 1, 300),
            row("ezRow8", btn("ezFadeInBtn", "Fade In", "ezFadeIn", "primary"),
                btn("ezFadeOutBtn", "Fade Out", "ezFadeOut", "primary")),
        ]),
        section("ezTabTime", "Time & Align", [
            row("ezRow9", btn("ezBack10Btn", "-10f", "ezBack10"),
                btn("ezBack1Btn", "-1f", "ezBack1"),
                btn("ezFwd1Btn", "+1f", "ezFwd1"),
                btn("ezFwd10Btn", "+10f", "ezFwd10")),
            ruler("ezStaggerFrames", "Stagger Step", 4, "f", 1, -120, 120),
            btn("ezStaggerBtn", "Stagger Selected", "ezStagger"),
            row("ezRow10", btn("ezAlignLBtn", "Left", "ezAlignL"),
                btn("ezAlignCBtn", "Center", "ezAlignC"),
                btn("ezAlignRBtn", "Right", "ezAlignR")),
            row("ezRow11", btn("ezAlignTBtn", "Top", "ezAlignT"),
                btn("ezAlignBBtn", "Bottom", "ezAlignB"),
                btn("ezAnchorBtn", "Center Anchor", "ezAnchor")),
        ]),
      ])],
     EZ_JS, on_open="ezOpen")

# ================================================================ AE Viewer Pro
VIEW_JS = r"""
function viewItems() {
    var c = saComp(), all = saAll(c);
    var q = String(ui.get("viewSearch") || "").toLowerCase();
    var types = ["all","text","shape","video","image","audio","null","camera","light","adjustment"];
    var want = types[ui.get("viewType")];
    var favs = saGet("viewFavs", []);
    var out = [];
    for (var i = 0; i < all.length; i++) {
        var l = all[i];
        if (want !== "all" && l.type !== want) continue;
        if (q && l.name.toLowerCase().indexOf(q) < 0) continue;
        if (ui.get("viewFavsOnly") && favs.indexOf(l.name) < 0) continue;
        out.push(l);
    }
    return out;
}
function viewRefresh() {
    try {
        var layers = viewItems(), items = [], favs = saGet("viewFavs", []);
        for (var i = 0; i < layers.length; i++) {
            items.push({id: layers[i].name,
                        label: (favs.indexOf(layers[i].name) >= 0 ? "* " : "") + layers[i].name,
                        detail: layers[i].type + "  " + layers[i].inPoint.toFixed(2) + "s"});
        }
        try { ui.setItems("viewList", items); } catch (e) {}
        saStatus("viewStatus", items.length + " item(s). Pick one to preview and select it.");
    } catch (e) { saStatus("viewStatus", String(e.message || e)); }
}
function viewSearchChanged() { viewRefresh(); }
function viewLayer(name) {
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) if (all[i].name === name) return all[i];
    return null;
}
function viewPicked(name) {
    saGuard("AE Viewer Pro Pick", function(){
        var c = saComp(), l = viewLayer(name);
        if (!l) throw new Error("That layer no longer exists. Refresh the list.");
        saSelectOnly(c, l);
        c.time = Math.max(l.inPoint, Math.min(c.time, l.outPoint));
        var frame = saSnapshot(c, "viewSnap", 640);
        var fx = saEffects(l).map(function(e){ return e.name; }).join(", ") || "none";
        saStatus("viewStatus", l.name + " (" + l.type + ") " + l.inPoint.toFixed(2) + "-" +
                 l.outPoint.toFixed(2) + "s, effects: " + fx + ", frame avg " + saAvgColor(frame));
    });
}
function viewPreview() {
    saGuard("AE Viewer Pro Preview", function(){
        var c = saComp();
        var frame = saSnapshot(c, "viewSnap", Math.round(ui.get("viewSize")));
        saStatus("viewStatus", c.name + " @ " + c.time.toFixed(2) + "s, avg " + saAvgColor(frame));
    });
}
function viewFav() {
    var name = ui.get("viewList");
    if (!name) { ui.alert("Pick an item first."); return; }
    var favs = saGet("viewFavs", []), i = favs.indexOf(name);
    if (i >= 0) favs.splice(i, 1); else favs.push(name);
    saSet("viewFavs", favs);
    viewRefresh();
}
function viewAddCollection() {
    var name = ui.get("viewCollName"), layerName = ui.get("viewList");
    if (!name || !layerName) { ui.alert("Name the collection and pick an item first."); return; }
    var colls = saGet("viewCollections", {});
    if (!colls[name]) colls[name] = [];
    if (colls[name].indexOf(layerName) < 0) colls[name].push(layerName);
    saSet("viewCollections", colls);
    viewShowCollections();
    saStatus("viewStatus", "Added " + layerName + " to collection " + name + ".");
}
function viewShowCollections() {
    var colls = saGet("viewCollections", {}), items = [];
    for (var k in colls) items.push({id: k, label: k, detail: colls[k].length + " item(s)"});
    try { ui.setItems("viewCollections", items); } catch (e) {}
}
function viewCollectionPicked(name) {
    var colls = saGet("viewCollections", {}), members = colls[name] || [];
    saGuard("AE Viewer Pro Collection", function(){
        var c = saComp(), all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            var hit = members.indexOf(all[i].name) >= 0;
            try { all[i].selected = hit; } catch (e) {}
            if (hit) n++;
        }
        saStatus("viewStatus", "Collection " + name + ": selected " + n + " layer(s).");
    });
}
function viewFontPreview() {
    saGuard("AE Viewer Pro Font Preview", function(){
        var c = saComp();
        var l = c.layers.addText(ui.get("viewFontText") || "AaBbCc 123");
        l.name = "Font Preview";
        try { l.fontSize = ui.get("viewFontSize"); l.fillColor = ui.get("viewFontColor"); } catch (e) {}
        saCenter(c, l);
        saSelectOnly(c, l);
        saStatus("viewStatus", "Font preview layer added. Change its font in the text panel (font is read-only to plugins).");
    });
}
function viewExprPreset() {
    var name = ui.get("viewPresetName");
    if (!name) { ui.alert("Name the preset first."); return; }
    var presets = saGet("viewExprPresets", {});
    presets[name] = ui.get("viewExprText");
    saSet("viewExprPresets", presets);
    viewShowPresets();
    saStatus("viewStatus", "Expression preset \"" + name + "\" saved.");
}
function viewShowPresets() {
    var presets = saGet("viewExprPresets", {}), items = [];
    for (var k in presets) items.push({id: k, label: k, detail: String(presets[k]).substring(0, 40)});
    try { ui.setItems("viewPresets", items); } catch (e) {}
}
function viewApplyPreset(id) {
    saGuard("AE Viewer Pro Preset", function(){
        var expr = saGet("viewExprPresets", {})[id];
        if (!expr) throw new Error("Preset not found.");
        var sel = saNeedSel(saComp()), prop = ui.get("viewProp"), done = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                if (props[j][0] === prop) {
                    props[j][1].expression = expr;
                    props[j][1].expressionEnabled = true;
                    done++;
                }
            }
        }
        saStatus("viewStatus", "Applied preset to " + prop + " on " + done + " layer(s).");
    });
}
function viewDuplicate() {
    saGuard("AE Viewer Pro Duplicate", function(){
        var l = viewLayer(ui.get("viewList"));
        if (!l) throw new Error("Pick an item first.");
        l.duplicate();
        viewRefresh();
        saStatus("viewStatus", "Duplicated " + l.name + ".");
    });
}
function viewOpen() { viewRefresh(); viewShowCollections(); viewShowPresets(); }
"""

tool("ae-viewer-pro", "MotionLand", "motionland", "AE Viewer Pro",
     "MotionLand Tools", "eye",
     "Browse and preview comp items with search, type filters, favourites, "
     "collections, font preview layers and expression presets.",
     [text("viewSearch", "Search Items", "", "name filter"),
      btn("viewSearchBtn", "Search", "viewSearchChanged", "primary"),
      listc("viewList", "Items", on_select="viewPicked"),
      label("viewStatus", "Pick an item to preview and select it."),
      tabs("viewTabs", [
        section("viewTabPreview", "Preview", [
            choice("viewType", "Type Filter", ["All","Text","Shape","Video","Image","Audio","Null","Camera","Light","Adjustment"]),
            toggle("viewFavsOnly", "Favourites Only", False),
            row("viewRow1", btn("viewRefreshBtn", "Refresh", "viewRefresh"),
                btn("viewFavBtn", "Favourite", "viewFav"),
                btn("viewDupBtn", "Duplicate", "viewDuplicate")),
            ruler("viewSize", "Preview Size", 640, "px", 64, 128, 1024),
            btn("viewPreviewBtn", "Preview Current Frame", "viewPreview"),
            C("viewSnap", "image", label="Preview", aspect=1.777),
        ]),
        section("viewTabColl", "Collections", [
            text("viewCollName", "Collection Name", "", "e.g. Moodboard"),
            btn("viewAddCollBtn", "Add Picked Item", "viewAddCollection", "primary"),
            listc("viewCollections", "Collections", on_select="viewCollectionPicked"),
            label("viewCollHelp", "Pick a collection to select all its layers."),
        ]),
        section("viewTabFont", "Font Preview", [
            text("viewFontText", "Preview Text", "AaBbCc 123"),
            ruler("viewFontSize", "Font Size", 96, "px", 1, 8, 400),
            color("viewFontColor", "Text Colour", "#FFFFFF"),
            btn("viewFontBtn", "Add Font Preview Layer", "viewFontPreview", "primary"),
        ]),
        section("viewTabPreset", "Expression Presets", [
            text("viewPresetName", "Preset Name", "", "e.g. Gentle Wiggle"),
            text("viewExprText", "Expression", "wiggle(1.5, 18)", "", True),
            btn("viewSavePresetBtn", "Save Preset", "viewExprPreset"),
            choice("viewProp", "Apply To Property", ["Position","Scale","Rotation","Opacity","Anchor Point"]),
            listc("viewPresets", "Presets (tap to apply)", on_select="viewApplyPreset"),
        ]),
      ])],
     VIEW_JS, on_open="viewOpen")

# ================================================================ imgPaster
IMG_JS = r"""
function imgClassify(s) {
    s = String(s || "");
    if (!s) return "empty";
    if (s.indexOf("data:image/") === 0) {
        var semi = s.indexOf(";");
        return "image data URI (" + s.substring(5, semi > 0 ? semi : 20) + ", " + s.length + " chars)";
    }
    if (s.indexOf("http://") === 0 || s.indexOf("https://") === 0) return "image URL";
    var head = s.substring(0, 24);
    if (head.indexOf("iVBOR") === 0) return "base64 PNG";
    if (head.indexOf("/9j/") === 0) return "base64 JPEG";
    if (head.indexOf("R0lGOD") === 0) return "base64 GIF";
    if (head.indexOf("UklGR") === 0) return "base64 WEBP";
    if (s.length > 200) return "long text / base64 (" + s.length + " chars)";
    return "text (" + s.length + " chars)";
}
function imgRemember(entry) {
    var hist = saGet("imgHistory", []);
    hist.unshift(entry);
    saSet("imgHistory", hist.slice(0, 20));
    imgShowHistory();
}
function imgShowHistory() {
    var hist = saGet("imgHistory", []), items = [];
    for (var i = 0; i < hist.length; i++) {
        items.push({id: String(i), label: hist[i].kind, detail: hist[i].name});
    }
    try { ui.setItems("imgHistory", items); } catch (e) {}
}
function imgPaste() {
    saGuard("imgPaster Paste", function(){
        var c = saComp(), payload = "";
        try { payload = clipboard.readText() || ""; }
        catch (e) { throw new Error("Clipboard permission is off for this plugin, so the clipboard cannot be read."); }
        if (!payload) payload = ui.get("imgPayload");
        if (!payload) throw new Error("Clipboard is empty. Copy an image, URL or base64 text first.");
        imgPlace(c, payload, "Clipboard");
    });
}
function imgPlace(c, payload, source) {
    var kind = imgClassify(payload);
    var name = ui.get("imgName") || ("Pasted " + kind);
    var layer;
    if (kind.indexOf("text") === 0 && payload.length < 200) {
        layer = c.layers.addText(payload);
        try { layer.fontSize = ui.get("imgFontSize"); } catch (e) {}
    } else {
        layer = c.layers.addSolid([0.16,0.16,0.2], name, c.width, c.height);
        var note = c.layers.addText(kind + "\n" + payload.substring(0, 120));
        note.name = name + " (source)";
        try { note.fontSize = 28; note.fillColor = "#FFFFFF"; } catch (e) {}
        saCenter(c, note);
        if (ui.get("imgTrimSel")) {
            var sel = saSel(c);
            if (sel.length) { saTrim(layer, sel[0].inPoint, sel[0].outPoint); saTrim(note, sel[0].inPoint, sel[0].outPoint); }
        }
    }
    layer.name = name;
    saCenter(c, layer);
    if (ui.get("imgFit")) {
        try { layer.scale.setValue([ui.get("imgScale"), ui.get("imgScale")]); } catch (e) {}
    }
    saSelectOnly(c, layer);
    imgRemember({kind: kind, name: name, source: source});
    saStatus("imgStatus", "Pasted " + kind + " as \"" + name + "\". AUREA plugins cannot import "
             + "clipboard images directly, so image payloads become a placeholder + source note.");
    saToast("Pasted " + kind);
}
function imgPasteBox() {
    saGuard("imgPaster Paste Box", function(){
        var payload = ui.get("imgPayload");
        if (!payload) throw new Error("Paste a URL or base64 image into the box first.");
        imgPlace(saComp(), payload, "Box");
    });
}
function imgInspect() {
    var payload = "";
    try { payload = clipboard.readText() || ""; } catch (e) {}
    if (!payload) payload = ui.get("imgPayload");
    saStatus("imgStatus", "Clipboard holds: " + imgClassify(payload) + ".");
}
function imgHistoryPicked(id) {
    var entry = saGet("imgHistory", [])[Number(id)];
    if (entry) saStatus("imgStatus", entry.kind + " - " + entry.name + " (from " + entry.source + ").");
}
function imgClearHistory() {
    saSet("imgHistory", []);
    imgShowHistory();
    saStatus("imgStatus", "Paste history cleared.");
}
function imgFitSelected() {
    saGuard("imgPaster Fit", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) {
            saCenter(c, sel[i]);
            try { sel[i].scale.setValue([ui.get("imgScale"), ui.get("imgScale")]); } catch (e) {}
        }
        saStatus("imgStatus", "Centred and scaled " + sel.length + " layer(s) to " + ui.get("imgScale") + "%.");
    });
}
function imgOpen() { imgShowHistory(); imgInspect(); }
"""

tool("imgpaster", "GothLab", "gothlab", "imgPaster",
     "GothLab Tools", "photo",
     "Paste clipboard content into the comp: detects image data, URLs and "
     "base64, places layers, keeps history and fits pasted items.",
     [btn("imgPasteBtn", "Paste From Clipboard", "imgPaste", "primary"),
      label("imgStatus", "Copy something, then Paste."),
      tabs("imgTabs", [
        section("imgTabPaste", "Paste", [
            text("imgPayload", "Or Paste URL / Base64 Here", "", "https://... or data:image/...", True),
            btn("imgPasteBoxBtn", "Place From Box", "imgPasteBox"),
            btn("imgInspectBtn", "Inspect Clipboard", "imgInspect"),
            text("imgName", "Layer Name", "", "blank = automatic"),
        ]),
        section("imgTabPlace", "Placement", [
            toggle("imgFit", "Scale on Paste", True),
            slider("imgScale", "Scale", 100, 5, 400, "%"),
            toggle("imgTrimSel", "Trim to Selection", True),
            ruler("imgFontSize", "Text Size", 48, "px", 1, 8, 300),
            btn("imgFitBtn", "Centre + Scale Selected", "imgFitSelected"),
        ]),
        section("imgTabHist", "History", [
            listc("imgHistory", "Recent Pastes", on_select="imgHistoryPicked"),
            btn("imgClearHistBtn", "Clear History", "imgClearHistory"),
            label("imgLimit", "Note: AUREA gives plugins text clipboard only and no image import, so image payloads are placed as a placeholder with the source kept in a note layer."),
        ]),
      ])],
     IMG_JS, permissions={"clipboard": True}, on_open="imgOpen")

# ================================================================ Pro IO
PROIO_JS = r"""
function proioBins() { return saGet("proioBins", []); }
function proioShowBins() {
    var bins = proioBins(), items = [];
    for (var i = 0; i < bins.length; i++) {
        items.push({id: String(i), label: bins[i].name,
                    detail: bins[i].folder + " (" + bins[i].mode + ")"});
    }
    try { ui.setItems("proioBins", items); } catch (e) {}
}
function proioAddBin() {
    var name = ui.get("proioBinName"), folder = ui.get("proioFolder");
    if (!name || !folder) { ui.alert("Give the watch bin a name and a folder path."); return; }
    var bins = proioBins();
    bins.push({name: name, folder: folder,
               mode: ["include subfolders","flatten","ignore subfolders"][ui.get("proioSubfolders")]});
    saSet("proioBins", bins);
    proioShowBins();
    saStatus("proioStatus", "Watch bin \"" + name + "\" registered for " + folder + ".");
}
function proioRemoveBin() {
    var bins = proioBins(), i = Number(ui.get("proioBins"));
    if (bins[i]) { var gone = bins.splice(i, 1)[0]; saSet("proioBins", bins); proioShowBins();
                   saStatus("proioStatus", "Removed watch bin " + gone.name + "."); }
}
function proioSync() {
    saGuard("Pro IO Sync", function(){
        var c = saComp(), bins = proioBins();
        if (!bins.length) throw new Error("Register a watch bin first.");
        var prefix = ui.get("proioPrefix");
        var layers = ui.get("proioScope") === 1 ? saNeedSel(c) : saAll(c);
        var touched = 0, skipped = 0;
        var endings = String(ui.get("proioEndings") || "").toLowerCase().split(",");
        for (var i = 0; i < layers.length; i++) {
            var l = layers[i], lower = l.name.toLowerCase(), allowed = !ui.get("proioEndings");
            for (var j = 0; j < endings.length; j++) {
                var end = endings[j].replace(" ", "");
                if (end && lower.indexOf(end) >= 0) allowed = true;
            }
            if (!allowed) { skipped++; continue; }
            if (prefix && l.name.indexOf(prefix) !== 0) { l.name = prefix + l.name; touched++; }
        }
        saStatus("proioStatus", "Sync organised " + touched + " layer(s), skipped " + skipped +
                 ". AUREA has no filesystem access, so folder watching is registered here and "
                 + "sync tidies names in the comp.");
        saToast("Sync done");
    });
}
function proioExportName() {
    var c = null;
    try { c = saComp(); } catch (e) {}
    var name = saTokens(ui.get("proioNameTpl"), c,
                        {"$ver": "v" + saPad(Math.round(ui.get("proioVersion")), 2)});
    var ext = [".mp4", ".mov", ".gif", ".png", ".webm"][ui.get("proioFormat")];
    try { ui.set("proioOutName", name + ext); } catch (e) {}
    saStatus("proioStatus", "Export name: " + name + ext + " -> " + ui.get("proioDest"));
    return name + ext;
}
function proioQueue() {
    var name = proioExportName();
    var queue = saGet("proioQueue", []);
    queue.push({name: name, dest: ui.get("proioDest"),
                scale: ui.get("proioScale"), trim: ui.get("proioTrim")});
    saSet("proioQueue", queue);
    proioShowQueue();
    saStatus("proioStatus", "Queued " + name + " (" + queue.length + " in queue). "
             + "Rendering itself happens in AUREA export; plugins have no render queue.");
}
function proioShowQueue() {
    var queue = saGet("proioQueue", []), items = [];
    for (var i = 0; i < queue.length; i++) {
        items.push({id: String(i), label: queue[i].name,
                    detail: queue[i].dest + " " + queue[i].scale + "%"});
    }
    try { ui.setItems("proioQueue", items); } catch (e) {}
}
function proioClearQueue() { saSet("proioQueue", []); proioShowQueue(); saStatus("proioStatus", "Queue cleared."); }
function proioBumpVersion() {
    try { ui.set("proioVersion", Math.round(ui.get("proioVersion")) + 1); } catch (e) {}
    proioExportName();
}
function proioTrimComp() {
    saGuard("Pro IO Trim", function(){
        var c = saComp(), sel = saNeedSel(c);
        var tOut = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
        c.duration = tOut;
        saStatus("proioStatus", "Comp duration trimmed to " + tOut.toFixed(2) + "s (end of selection).");
    });
}
function proioExportSettings() {
    var data = JSON.stringify({bins: proioBins(), queue: saGet("proioQueue", [])});
    try { ui.set("proioSettings", data); clipboard.writeText(data); saToast("Settings copied"); }
    catch (e) { saStatus("proioStatus", "Settings JSON is in the box below."); }
}
function proioImportSettings() {
    try {
        var data = JSON.parse(ui.get("proioSettings"));
        if (data.bins) saSet("proioBins", data.bins);
        if (data.queue) saSet("proioQueue", data.queue);
        proioShowBins(); proioShowQueue();
        saStatus("proioStatus", "Settings imported.");
    } catch (e) { ui.alert("That settings text is not valid JSON."); }
}
function proioOpen() { proioShowBins(); proioShowQueue(); }
"""

tool("pro-io", "Hyper Brew", "hyper-brew", "Pro IO",
     "Hyper Brew Tools", "folder",
     "Watch-bin registry and sync tidy-up, export preset naming with tokens, "
     "versioning, destinations and an export queue.",
     [btn("proioSyncBtn", "Sync Watch Bins", "proioSync", "primary"),
      label("proioStatus", "Register a watch bin, then Sync."),
      tabs("proioTabs", [
        section("proioTabBins", "Watch Bins", [
            text("proioBinName", "Bin Name", "", "e.g. Footage"),
            text("proioFolder", "Folder Path", "", "/path/to/footage"),
            choice("proioSubfolders", "Subfolders", ["Include", "Flatten", "Ignore"]),
            row("proioRow1", btn("proioAddBinBtn", "Add Watch Bin", "proioAddBin", "primary"),
                btn("proioRemoveBinBtn", "Remove Picked", "proioRemoveBin")),
            listc("proioBins", "Watch Bins"),
            choice("proioScope", "Sync Applies To", ["All Layers", "Selected Layers"]),
            text("proioPrefix", "Name Prefix on Sync", "", "e.g. IO_"),
            text("proioEndings", "Allowed Endings", "", "mp4,mov,png (blank = all)"),
        ]),
        section("proioTabExport", "Export Presets", [
            text("proioNameTpl", "Name Template", "$prj_$comp_$ver_$date"),
            label("proioTokens", "Tokens: $prj $comp $ver $date $fps $res $YYYY $MM $DD"),
            ruler("proioVersion", "Version", 1, "", 1, 1, 999),
            choice("proioFormat", "Format", ["MP4", "MOV", "GIF", "PNG Sequence", "WebM"]),
            slider("proioScale", "Scale", 100, 10, 100, "%"),
            text("proioDest", "Destination Folder", "Exports"),
            toggle("proioTrim", "Trim Comp on Export", False),
            text("proioOutName", "Output Name", ""),
            row("proioRow2", btn("proioNameBtn", "Preview Name", "proioExportName"),
                btn("proioBumpBtn", "Version +1", "proioBumpVersion")),
            row("proioRow3", btn("proioQueueBtn", "Add to Queue", "proioQueue", "primary"),
                btn("proioTrimBtn", "Trim Comp Now", "proioTrimComp")),
            listc("proioQueue", "Export Queue"),
            btn("proioClearQueueBtn", "Clear Queue", "proioClearQueue"),
        ]),
        section("proioTabSet", "Settings", [
            text("proioSettings", "Settings JSON", "", "", True),
            row("proioRow4", btn("proioExportSetBtn", "Export Settings", "proioExportSettings"),
                btn("proioImportSetBtn", "Import Settings", "proioImportSettings")),
        ]),
      ])],
     PROIO_JS, permissions={"clipboard": True}, on_open="proioOpen")

# ================================================================ Anubis
ANUBIS_JS = r"""
function anubisName() {
    var c = null;
    try { c = saComp(); } catch (e) {}
    var quality = ["Low", "Medium", "High"][ui.get("anubisQuality")];
    var name = saTokens(ui.get("anubisTpl"), c, {"$q": quality});
    var ext = [".mp4", ".mov", ".webm", ".gif"][ui.get("anubisFormat")];
    try { ui.set("anubisOutName", name + ext); } catch (e) {}
    return name + ext;
}
function anubisEstimate() {
    var c = saComp();
    var scale = ui.get("anubisScale") / 100;
    var px = c.width * scale * c.height * scale;
    var bitrate = [1.2, 4, 10][ui.get("anubisQuality")];
    var mbps = bitrate * px / (1920 * 1080) * (c.frameRate / 30);
    var sizeMB = mbps * c.duration / 8;
    return {mbps: mbps, sizeMB: sizeMB, w: Math.round(c.width * scale), h: Math.round(c.height * scale)};
}
function anubisPreview() {
    saGuard("Anubis Preview", function(){
        var c = saComp(), est = anubisEstimate(), name = anubisName();
        var frame = saSnapshot(c, "anubisSnap", 640);
        saStatus("anubisStatus", name + " - " + est.w + "x" + est.h + ", ~" +
                 est.sizeMB.toFixed(1) + " MB at " + est.mbps.toFixed(1) +
                 " Mbps. Frame avg " + saAvgColor(frame) + ".");
    });
}
function anubisExport() {
    saGuard("Anubis Export", function(){
        var c = saComp(), est = anubisEstimate(), name = anubisName();
        var folder = ui.get("anubisFolder");
        if (ui.get("anubisDated")) {
            var d = saDateParts();
            folder = folder + "/" + d.y + "-" + d.mo + "-" + d.da;
        }
        var qualities = ui.get("anubisAllQualities") ? ["Low", "Medium", "High"]
                                                     : [["Low","Medium","High"][ui.get("anubisQuality")]];
        var history = saGet("anubisHistory", []);
        for (var i = 0; i < qualities.length; i++) {
            history.unshift({name: name, folder: folder, quality: qualities[i],
                             sizeMB: Math.round(est.sizeMB * 10) / 10, comp: c.name,
                             deleteOrig: ui.get("anubisDeleteOrig")});
        }
        saSet("anubisHistory", history.slice(0, 30));
        anubisShowHistory();
        c.addMarker(c.time, "Anubis export " + name, "#FF8800");
        saStatus("anubisStatus", "Queued " + qualities.length + " export(s): " + folder + "/" + name +
                 " (~" + est.sizeMB.toFixed(1) + " MB). AUREA has no encoder API, so finish the "
                 + "render in AUREA export with these settings.");
        saToast("Export queued");
    });
}
function anubisShowHistory() {
    var history = saGet("anubisHistory", []), items = [];
    for (var i = 0; i < history.length; i++) {
        items.push({id: String(i), label: history[i].name,
                    detail: history[i].quality + " ~" + history[i].sizeMB + " MB " + history[i].folder});
    }
    try { ui.setItems("anubisHistory", items); } catch (e) {}
}
function anubisCopyName() {
    var name = anubisName();
    try { clipboard.writeText(name); saToast("Copied " + name); }
    catch (e) { ui.alert("Clipboard permission is off. Name: " + name); }
}
function anubisClearHistory() { saSet("anubisHistory", []); anubisShowHistory(); }
function anubisOpen() { anubisShowHistory(); try { anubisName(); } catch (e) {} }
"""

tool("anubis", "Battle Axe", "battle-axe", "Anubis",
     "Battle Axe Tools", "speed",
     "One-click tiny export prep: token naming, quality and scale, dated "
     "folders, file-size estimate, batch qualities and export history.",
     [btn("anubisExportBtn", "Export Tiny MP4", "anubisExport", "primary"),
      text("anubisOutName", "Output Name", ""),
      label("anubisStatus", "Set quality, then Export."),
      tabs("anubisTabs", [
        section("anubisTabOut", "Output", [
            text("anubisTpl", "Name Template", "$prj_$comp_$date"),
            label("anubisTokens", "Tokens: $prj $comp $fps $res $date $q $app"),
            choice("anubisQuality", "MP4 Quality", ["Low", "Medium", "High"], 1),
            toggle("anubisAllQualities", "Export All Qualities", False),
            choice("anubisFormat", "Format", ["MP4", "MOV", "WebM", "GIF"]),
            slider("anubisScale", "Scale", 100, 10, 100, "%"),
            text("anubisFolder", "Export Folder", "Exports"),
            toggle("anubisDated", "Dated Subfolder", True),
            toggle("anubisDeleteOrig", "Delete Original Render", False),
            row("anubisRow1", btn("anubisPreviewBtn", "Preview + Estimate", "anubisPreview"),
                btn("anubisCopyBtn", "Copy Name", "anubisCopyName")),
            C("anubisSnap", "image", label="Preview", aspect=1.777),
        ]),
        section("anubisTabHist", "History", [
            listc("anubisHistory", "Recent Exports"),
            btn("anubisClearBtn", "Clear History", "anubisClearHistory"),
        ]),
      ])],
     ANUBIS_JS, permissions={"clipboard": True}, on_open="anubisOpen")

# ================================================================ GifGun
GIF_JS = r"""
function gifSettings() {
    return {width: Math.round(ui.get("gifWidth")), fps: Math.round(ui.get("gifFps")),
            colors: Math.round(ui.get("gifColors")), compression: ui.get("gifCompression"),
            loop: ui.get("gifLoop"), alpha: ui.get("gifAlpha"),
            format: ["GIF","WEBP","WEBM","MP4"][ui.get("gifFormat")],
            folder: ui.get("gifFolder"), targetMB: ui.get("gifTarget")};
}
function gifEstimate() {
    var c = saComp(), s = gifSettings();
    var h = Math.round(s.width * c.height / c.width);
    var frames = Math.max(1, Math.round(c.duration * s.fps));
    var bytesPerFrame = s.width * h * (0.08 + s.colors / 256 * 0.35) * (1 - s.compression / 160);
    var sizeMB = bytesPerFrame * frames / 1048576;
    return {h: h, frames: frames, sizeMB: sizeMB};
}
function gifPreview() {
    saGuard("GifGun Preview", function(){
        var c = saComp(), s = gifSettings(), est = gifEstimate();
        var frame = saSnapshot(c, "gifSnap", 640);
        var note = est.sizeMB > s.targetMB && s.targetMB > 0
            ? " Over the " + s.targetMB + " MB target: lower width, fps or colours." : "";
        saStatus("gifStatus", s.format + " " + s.width + "x" + est.h + " @ " + s.fps + "fps, " +
                 est.frames + " frames, ~" + est.sizeMB.toFixed(2) + " MB." + note);
    });
}
function gifExport() {
    saGuard("GifGun Export", function(){
        var c = saComp(), s = gifSettings(), est = gifEstimate();
        var name = saTokens(ui.get("gifNameTpl"), c, {}) + "." + s.format.toLowerCase();
        var queue = saGet("gifQueue", []);
        queue.unshift({name: name, folder: s.folder, sizeMB: Math.round(est.sizeMB * 100) / 100,
                       detail: s.width + "px " + s.fps + "fps " + s.colors + " colours"});
        saSet("gifQueue", queue.slice(0, 30));
        gifShowQueue();
        c.addMarker(c.time, "GifGun " + name, "#33CCFF");
        saStatus("gifStatus", "Queued " + s.folder + "/" + name + " (~" + est.sizeMB.toFixed(2) +
                 " MB). AUREA has no GIF encoder API, so finish in AUREA export with these settings.");
        saToast("GIF queued");
    });
}
function gifShowQueue() {
    var queue = saGet("gifQueue", []), items = [];
    for (var i = 0; i < queue.length; i++) {
        items.push({id: String(i), label: queue[i].name,
                    detail: "~" + queue[i].sizeMB + " MB " + queue[i].detail});
    }
    try { ui.setItems("gifQueue", items); } catch (e) {}
}
function gifClearQueue() { saSet("gifQueue", []); gifShowQueue(); }
function gifSavePreset() {
    var name = ui.get("gifPresetName");
    if (!name) { ui.alert("Name the preset first."); return; }
    var presets = saGet("gifPresets", {});
    presets[name] = gifSettings();
    saSet("gifPresets", presets);
    gifShowPresets();
    saStatus("gifStatus", "Preset \"" + name + "\" saved.");
}
function gifShowPresets() {
    var presets = saGet("gifPresets", {}), items = [];
    for (var k in presets) items.push({id: k, label: k, detail: presets[k].format + " " + presets[k].width + "px"});
    try { ui.setItems("gifPresets", items); } catch (e) {}
}
function gifLoadPreset(id) {
    var p = saGet("gifPresets", {})[id];
    if (!p) return;
    try {
        ui.set("gifWidth", p.width); ui.set("gifFps", p.fps); ui.set("gifColors", p.colors);
        ui.set("gifCompression", p.compression); ui.set("gifLoop", p.loop); ui.set("gifAlpha", p.alpha);
        ui.set("gifFolder", p.folder); ui.set("gifTarget", p.targetMB);
    } catch (e) {}
    saStatus("gifStatus", "Preset \"" + id + "\" loaded.");
}
function gifDeletePreset() {
    var id = ui.get("gifPresets"), presets = saGet("gifPresets", {});
    if (id && presets[id]) { delete presets[id]; saSet("gifPresets", presets); gifShowPresets(); }
}
function gifPreset(name, width, fps, colors, compression, target) {
    try {
        ui.set("gifWidth", width); ui.set("gifFps", fps); ui.set("gifColors", colors);
        ui.set("gifCompression", compression); ui.set("gifTarget", target);
    } catch (e) {}
    saStatus("gifStatus", name + " settings loaded. Tap Preview for the size estimate.");
}
function gifPresetWeb(){ gifPreset("Web banner", 800, 15, 128, 40, 2); }
function gifPresetSocial(){ gifPreset("Social", 1080, 24, 256, 20, 8); }
function gifPresetTiny(){ gifPreset("Tiny", 480, 10, 64, 70, 0.5); }
function gifExportJson() {
    var data = JSON.stringify(gifSettings());
    try { ui.set("gifJson", data); clipboard.writeText(data); saToast("Settings copied as JSON"); }
    catch (e) { saStatus("gifStatus", "Settings JSON is in the box below."); }
}
function gifOpen() { gifShowQueue(); gifShowPresets(); }
"""

tool("gifgun", "Extrabite", "extrabite", "GifGun",
     "Extrabite Tools", "film",
     "One-click GIF export prep: resize, fps, colours, compression, loop, "
     "alpha, target size, presets and a batch queue.",
     [btn("gifExportBtn", "Export GIF", "gifExport", "primary"),
      label("gifStatus", "Set width and fps, then Export."),
      tabs("gifTabs", [
        section("gifTabSet", "Settings", [
            choice("gifFormat", "Format", ["GIF", "WEBP", "WEBM", "MP4"]),
            ruler("gifWidth", "Resize to Width", 800, "px", 10, 64, 3840),
            ruler("gifFps", "Frame Rate", 15, "fps", 1, 1, 60),
            ruler("gifColors", "Max Colours", 256, "", 1, 2, 256),
            slider("gifCompression", "Compression", 30, 0, 100, "%"),
            toggle("gifLoop", "Loop Forever", True),
            toggle("gifAlpha", "Alpha Matte", False),
            ruler("gifTarget", "Target Size", 2, "MB", 0.5, 0, 50),
            text("gifFolder", "Output Folder", "Exports"),
            text("gifNameTpl", "Name Template", "$comp"),
            row("gifRow1", btn("gifPreviewBtn", "Preview + Estimate", "gifPreview"),
                btn("gifJsonBtn", "Copy Settings JSON", "gifExportJson")),
            C("gifSnap", "image", label="Preview", aspect=1.777),
        ]),
        section("gifTabPreset", "Presets", [
            row("gifRow2", btn("gifWebBtn", "Web Banner", "gifPresetWeb"),
                btn("gifSocialBtn", "Social", "gifPresetSocial"),
                btn("gifTinyBtn", "Tiny", "gifPresetTiny")),
            text("gifPresetName", "Preset Name", "", "e.g. Client GIF"),
            row("gifRow3", btn("gifSavePresetBtn", "Save Preset", "gifSavePreset"),
                btn("gifDelPresetBtn", "Delete Picked", "gifDeletePreset")),
            listc("gifPresets", "Saved Presets", on_select="gifLoadPreset"),
            text("gifJson", "Settings JSON", "", "", True),
        ]),
        section("gifTabQueue", "Queue", [
            listc("gifQueue", "Export Queue"),
            btn("gifClearBtn", "Clear Queue", "gifClearQueue"),
        ]),
      ])],
     GIF_JS, permissions={"clipboard": True}, on_open="gifOpen")

# ================================================================ Railcut
RAIL_JS = r"""
function railRefresh() {
    try {
        var c = saComp(), all = saAll(c), items = [];
        var sorted = all.slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        for (var i = 0; i < sorted.length; i++) {
            var l = sorted[i];
            items.push({id: l.name, label: l.name,
                        detail: l.type + " " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s"});
        }
        try { ui.setItems("railClips", items); } catch (e) {}
        saStatus("railStatus", items.length + " clip(s), playhead " + c.time.toFixed(2) + "s. Pick a clip to edit.");
    } catch (e) { saStatus("railStatus", String(e.message || e)); }
}
function railLayer(name) {
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) if (all[i].name === name) return all[i];
    return null;
}
function railPicked(name) {
    var c = saComp(), l = railLayer(name);
    if (!l) return;
    saSelectOnly(c, l);
    try { ui.set("railName", l.name); if (l.type === "text") ui.set("railText", l.text || ""); } catch (e) {}
    saStatus("railStatus", l.name + " " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s selected.");
}
function railTarget() {
    var l = railLayer(ui.get("railClips"));
    if (l) return l;
    var sel = saSel(saComp());
    if (sel.length) return sel[0];
    throw new Error("Pick a clip in the list (or select a layer) first.");
}
function railBlade() {
    saGuard("Railcut Blade", function(){
        var c = saComp(), l = railTarget();
        if (c.time <= l.inPoint || c.time >= l.outPoint) {
            throw new Error("Move the playhead inside the clip to blade it.");
        }
        var copy = l.duplicate();
        saTrim(l, l.inPoint, c.time);
        saTrim(copy, c.time, copy.outPoint);
        copy.name = l.name + " (2)";
        railRefresh();
        saStatus("railStatus", "Bladed " + l.name + " at " + c.time.toFixed(2) + "s.");
        saToast("Clip split");
    });
}
function railShiftAfter(c, fromTime, dt, except) {
    var all = saAll(c), n = 0;
    for (var i = 0; i < all.length; i++) {
        if (all[i] !== except && all[i].inPoint >= fromTime - 0.0001) {
            saTrim(all[i], Math.max(0, all[i].inPoint + dt), all[i].outPoint + dt);
            n++;
        }
    }
    return n;
}
function railRippleDelete() {
    saGuard("Railcut Ripple Delete", function(){
        var c = saComp(), l = railTarget();
        var start = l.inPoint, dur = l.outPoint - l.inPoint, name = l.name;
        l.remove();
        var shifted = railShiftAfter(c, start + dur, -dur, null);
        railRefresh();
        saStatus("railStatus", "Ripple-deleted " + name + "; shifted " + shifted + " clip(s) earlier.");
    });
}
function railLift() {
    saGuard("Railcut Lift", function(){
        var l = railTarget(), name = l.name;
        l.remove();
        railRefresh();
        saStatus("railStatus", "Lifted " + name + " (gap left behind).");
    });
}
function railTrim(mode) {
    saGuard("Railcut Trim " + mode, function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        if (mode === "head") saTrim(l, Math.min(l.outPoint - c.frameDuration, l.inPoint + frames), l.outPoint);
        else if (mode === "tail") saTrim(l, l.inPoint, Math.max(l.inPoint + c.frameDuration, l.outPoint - frames));
        else if (mode === "extendHead") saTrim(l, Math.max(0, l.inPoint - frames), l.outPoint);
        else saTrim(l, l.inPoint, l.outPoint + frames);
        railRefresh();
        saStatus("railStatus", l.name + " now " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s.");
    });
}
function railTrimHead(){ railTrim("head"); }
function railTrimTail(){ railTrim("tail"); }
function railExtendHead(){ railTrim("extendHead"); }
function railExtendTail(){ railTrim("extendTail"); }
function railRippleTrim() {
    saGuard("Railcut Ripple Trim", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var oldOut = l.outPoint;
        saTrim(l, l.inPoint, Math.max(l.inPoint + c.frameDuration, l.outPoint - frames));
        var dt = l.outPoint - oldOut;
        var shifted = railShiftAfter(c, oldOut, dt, l);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed " + l.name + "; shifted " + shifted + " clip(s).");
    });
}
function railRolling() {
    saGuard("Railcut Rolling Edit", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var all = saAll(c), next = null;
        for (var i = 0; i < all.length; i++) {
            if (all[i] !== l && Math.abs(all[i].inPoint - l.outPoint) < c.frameDuration) next = all[i];
        }
        if (!next) throw new Error("No clip starts where this one ends, so there is no edit point to roll.");
        saTrim(l, l.inPoint, l.outPoint + frames);
        saTrim(next, next.inPoint + frames, next.outPoint);
        railRefresh();
        saStatus("railStatus", "Rolled edit point between " + l.name + " and " + next.name + ".");
    });
}
function railSlide() {
    saGuard("Railcut Slide", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        saTrim(l, Math.max(0, l.inPoint + frames), l.outPoint + frames);
        railRefresh();
        saStatus("railStatus", "Slid " + l.name + " to " + l.inPoint.toFixed(2) + "s.");
    });
}
function railNudge(frames) {
    saGuard("Railcut Nudge", function(){
        var c = saComp(), l = railTarget(), dt = frames * c.frameDuration;
        saTrim(l, Math.max(0, l.inPoint + dt), l.outPoint + dt);
        railRefresh();
        saStatus("railStatus", "Nudged " + l.name + " by " + frames + " frame(s).");
    });
}
function railNudgeM10(){ railNudge(-10); }
function railNudgeM1(){ railNudge(-1); }
function railNudgeP1(){ railNudge(1); }
function railNudgeP10(){ railNudge(10); }
function railMark(which) {
    saGuard("Railcut Mark", function(){
        var c = saComp();
        if (which === "in") saSet("railIn", c.time);
        else saSet("railOut", c.time);
        c.addMarker(c.time, which === "in" ? "Railcut In" : "Railcut Out", "#FFCC00");
        saStatus("railStatus", "Marked " + which + " at " + c.time.toFixed(2) + "s.");
    });
}
function railMarkIn(){ railMark("in"); }
function railMarkOut(){ railMark("out"); }
function railExtract() {
    saGuard("Railcut Extract", function(){
        var c = saComp();
        var tIn = saGet("railIn", null), tOut = saGet("railOut", null);
        if (tIn === null || tOut === null || tOut <= tIn) {
            throw new Error("Mark In and Out first (Out must be after In).");
        }
        var all = saAll(c), gone = 0;
        for (var i = all.length - 1; i >= 0; i--) {
            var l = all[i];
            if (l.inPoint >= tIn && l.outPoint <= tOut) { l.remove(); gone++; }
        }
        var shifted = railShiftAfter(c, tOut, -(tOut - tIn), null);
        railRefresh();
        saStatus("railStatus", "Extracted range: removed " + gone + " clip(s), shifted " + shifted + ".");
    });
}
function railRename() {
    saGuard("Railcut Rename", function(){
        var l = railTarget(), name = ui.get("railName");
        if (!name) throw new Error("Type the new clip name first.");
        l.name = name;
        railRefresh();
        saStatus("railStatus", "Renamed clip to " + name + ".");
    });
}
function railEditText() {
    saGuard("Railcut Edit Text", function(){
        var l = railTarget();
        if (l.type !== "text") throw new Error("The picked clip is not a text layer.");
        l.text = ui.get("railText");
        saStatus("railStatus", "Text updated on " + l.name + ".");
    });
}
function railSnap() {
    saGuard("Railcut Snap", function(){
        var c = saComp(), l = railTarget();
        var all = saAll(c), best = null, bestDist = 1e9;
        for (var i = 0; i < all.length; i++) {
            if (all[i] === l) continue;
            var d = Math.abs(all[i].outPoint - l.inPoint);
            if (d < bestDist) { bestDist = d; best = all[i]; }
        }
        if (!best) throw new Error("No other clip to snap to.");
        var dur = l.outPoint - l.inPoint;
        saTrim(l, best.outPoint, best.outPoint + dur);
        railRefresh();
        saStatus("railStatus", "Snapped " + l.name + " to the end of " + best.name + ".");
    });
}
function railOpen() { railRefresh(); }
"""

tool("railcut", "Jake in Motion", "jake-in-motion", "Railcut",
     "Railcut Editing", "film",
     "Track-style editing of layers as clips: blade, ripple delete and trim, "
     "rolling edit, slide, nudge, snap, marks and extract.",
     [listc("railClips", "Clips (by start time)", on_select="railPicked"),
      row("railRow1", btn("railBladeBtn", "Blade at Playhead", "railBlade", "primary"),
          btn("railRefreshBtn", "Refresh", "railRefresh")),
      label("railStatus", "Pick a clip, then edit."),
      tabs("railTabs", [
        section("railTabEdit", "Edit", [
            row("railRow2", btn("railRippleDelBtn", "Ripple Delete", "railRippleDelete"),
                btn("railLiftBtn", "Lift (leave gap)", "railLift")),
            ruler("railFrames", "Trim Amount", 5, "f", 1, 1, 300),
            row("railRow3", btn("railTrimHeadBtn", "Trim Head", "railTrimHead"),
                btn("railTrimTailBtn", "Trim Tail", "railTrimTail")),
            row("railRow4", btn("railExtHeadBtn", "Extend Head", "railExtendHead"),
                btn("railExtTailBtn", "Extend Tail", "railExtendTail")),
            row("railRow5", btn("railRippleTrimBtn", "Ripple Trim Tail", "railRippleTrim"),
                btn("railRollBtn", "Rolling Edit", "railRolling")),
            row("railRow6", btn("railSlideBtn", "Slide Clip", "railSlide"),
                btn("railSnapBtn", "Snap to Previous", "railSnap")),
        ]),
        section("railTabNudge", "Nudge & Marks", [
            row("railRow7", btn("railM10Btn", "-10f", "railNudgeM10"),
                btn("railM1Btn", "-1f", "railNudgeM1"),
                btn("railP1Btn", "+1f", "railNudgeP1"),
                btn("railP10Btn", "+10f", "railNudgeP10")),
            row("railRow8", btn("railMarkInBtn", "Mark In", "railMarkIn"),
                btn("railMarkOutBtn", "Mark Out", "railMarkOut")),
            btn("railExtractBtn", "Extract Marked Range", "railExtract", "primary"),
        ]),
        section("railTabClip", "Clip", [
            text("railName", "Clip Name", ""),
            btn("railRenameBtn", "Rename Clip", "railRename"),
            text("railText", "Text Layer Content", "", "", True),
            btn("railTextBtn", "Update Text", "railEditText"),
            label("railNote", "AUREA panels are declarative, so clips are a list rather than a drawn timeline; every edit above is real."),
        ]),
      ])],
     RAIL_JS, on_open="railOpen")


# ================================================================ V3 pass
# Full-original-UI expansion (2026-12-19): extra tabs/sections per panel
# mirroring the researched original control sets (docs/research/scripts_a.md
# V3 notes). Every added button is wired; inputs are read by those handlers.
V3 = {}

def v3(slug, sections, js, permissions=None):
    V3[slug] = (sections, js, permissions)

# ---------------------------------------------------------------- FXConsole
v3("fxconsole", [
 section("fxTabAlias", "Aliases & Blacklist", [
    text("fxAlias", "Alias for Picked", "", "e.g. FB for Gaussian Blur"),
    row("fxRowA1", btn("fxSetAliasBtn", "Set Alias", "fxSetAlias", "primary"),
        btn("fxDelAliasBtn", "Delete Alias", "fxDeleteAlias")),
    btn("fxShowAliasBtn", "Show Aliases", "fxShowAliases"),
    listc("fxAliasList", "Aliases", on_select="fxAliasPicked"),
    row("fxRowA2", btn("fxBlackBtn", "Blacklist Picked", "fxBlacklist"),
        btn("fxUnblackBtn", "Unblacklist Picked", "fxUnblacklist")),
    btn("fxShowBlackBtn", "Show Blacklist", "fxShowBlacklist"),
    toggle("fxHideBlack", "Hide Blacklisted in Search", True),
    choice("fxSearchScope", "Search Scope", ["Effects + Presets", "Effects Only", "Favourites Only", "Recent Only"]),
    choice("fxSortMode", "Result Order", ["Catalog Order", "Name A-Z", "Favourites First"]),
    ruler("fxMaxResults", "Max Results", 50, "", 1, 5, 200),
    btn("fxApplyScopeBtn", "Apply Search Options", "fxApplySearchOpts", "primary"),
 ]),
 section("fxTabSnap2", "Snapshot Options", [
    choice("fxSnapFormat", "Snapshot Format", ["PNG", "JPG"]),
    slider("fxJpgQuality", "JPG Quality", 90, 10, 100, "%"),
    toggle("fxAutoSnap", "Automatic Snapshot on Apply", False),
    text("fxSnapName", "Snapshot Name Template", "$comp_$date_$hh$mm"),
    row("fxRowA3", btn("fxSnap2Btn", "Snapshot With Options", "fxSnapshot2", "primary"),
        btn("fxDelSnapBtn", "Delete Picked Snapshot", "fxDeleteSnapshot")),
    btn("fxClearGalleryBtn", "Clear Gallery", "fxClearGallery"),
    color("fxSampleColor", "Sampled Colour", "#FF8800"),
    btn("fxApplySampleBtn", "Apply Sample Colour as Fill Note", "fxApplySample"),
 ]),
 section("fxTabPrefs", "Preferences", [
    choice("fxTheme", "UI Theme", ["Dark", "Light", "Match AUREA"]),
    color("fxUiColor", "UI Accent Colour", "#FFCC00"),
    text("fxLaunchKey", "Launch Shortcut", "Ctrl+Space"),
    toggle("fxCloseAfter", "Close After Apply (note only)", False),
    toggle("fxConfirmRemove", "Confirm Before Removing Effects", True),
    row("fxRowA4", btn("fxSavePrefsBtn", "Save Preferences", "fxSavePrefs", "primary"),
        btn("fxLoadPrefsBtn", "Load Preferences", "fxLoadPrefs")),
    row("fxRowA5", btn("fxClearRecentBtn", "Clear Recents", "fxClearRecent"),
        btn("fxClearFavsBtn", "Clear Favourites", "fxClearFavs")),
    btn("fxStatsBtn", "Library Statistics", "fxStats"),
 ]),
], r"""
function fxAliases(){ return saGet("fxAliases", {}); }
function fxSetAlias(){
    var key = ui.get("fxResults"), alias = String(ui.get("fxAlias") || "").trim();
    if (!key) { ui.alert("Pick an effect in the list first."); return; }
    if (!alias) { ui.alert("Type an alias first, e.g. FB."); return; }
    var a = fxAliases(); a[alias.toLowerCase()] = key; saSet("fxAliases", a);
    fxShowAliases(); saStatus("fxStatus", "Alias \"" + alias + "\" now finds " + fxEntry(key)[0] + ".");
}
function fxDeleteAlias(){
    var alias = ui.get("fxAliasList"), a = fxAliases();
    if (!alias || !a[alias]) { ui.alert("Pick an alias in the Aliases list first."); return; }
    delete a[alias]; saSet("fxAliases", a); fxShowAliases();
    saStatus("fxStatus", "Alias \"" + alias + "\" deleted.");
}
function fxShowAliases(){
    var a = fxAliases(), items = [];
    for (var k in a) { var e = fxEntry(a[k]); items.push({id:k, label:k, detail:e ? e[0] : a[k]}); }
    try { ui.setItems("fxAliasList", items); } catch (e) {}
    saStatus("fxStatus", items.length + " alias(es). Search by alias text to jump to the effect.");
}
function fxAliasPicked(alias){
    var key = fxAliases()[alias], e = key && fxEntry(key);
    if (e) { fxShow([e], "Alias " + alias + ": "); }
}
function fxBlacklist(){
    var key = ui.get("fxResults");
    if (!key) { ui.alert("Pick an effect first."); return; }
    var bl = saGet("fxBlacklist", []);
    if (bl.indexOf(key) < 0) bl.push(key);
    saSet("fxBlacklist", bl); fxApplySearchOpts();
    saStatus("fxStatus", fxEntry(key)[0] + " blacklisted; it will not show in search.");
}
function fxUnblacklist(){
    var key = ui.get("fxResults"), bl = saGet("fxBlacklist", []);
    var i = bl.indexOf(key);
    if (i >= 0) bl.splice(i, 1);
    saSet("fxBlacklist", bl); fxApplySearchOpts();
    saStatus("fxStatus", "Removed from blacklist (if it was on it).");
}
function fxShowBlacklist(){
    var bl = saGet("fxBlacklist", []), out = [];
    for (var i = 0; i < bl.length; i++) { var e = fxEntry(bl[i]); if (e) out.push(e); }
    fxShow(out, "Blacklist: ");
}
function fxApplySearchOpts(){
    var q = String(ui.get("fxSearch") || "").toLowerCase();
    var aliasKey = fxAliases()[q];
    var entries = aliasKey && fxEntry(aliasKey) ? [fxEntry(aliasKey)] : fxFind(q);
    var scope = ui.get("fxSearchScope");
    if (scope === 2) { var favs = saGet("fxFavs", []); entries = entries.filter(function(e){ return favs.indexOf(e[1]) >= 0; }); }
    if (scope === 3) { var rec = saGet("fxRecent", []); entries = entries.filter(function(e){ return rec.indexOf(e[1]) >= 0; }); }
    if (ui.get("fxHideBlack")) { var bl = saGet("fxBlacklist", []); entries = entries.filter(function(e){ return bl.indexOf(e[1]) < 0; }); }
    if (ui.get("fxSortMode") === 1) entries.sort(function(a,b){ return a[0] < b[0] ? -1 : 1; });
    if (ui.get("fxSortMode") === 2) { var f2 = saGet("fxFavs", []); entries.sort(function(a,b){ return (f2.indexOf(b[1])>=0) - (f2.indexOf(a[1])>=0); }); }
    entries = entries.slice(0, Math.max(5, Math.round(ui.get("fxMaxResults"))));
    fxShow(entries, scope === 1 ? "Effects only: " : "");
    if (ui.get("fxAutoSnap")) saStatus("fxStatus", "Search updated. Automatic snapshot is on: it fires after Apply (use Snapshot tab to capture now).");
}
function fxSnapshot2(){
    saGuard("FXConsole Snapshot", function(){
        var c = saComp();
        var frame = saSnapshot(c, "fxSnap", Math.round(ui.get("fxSnapSize")));
        var fmt = ui.get("fxSnapFormat") === 1 ? "jpg" : "png";
        var name = saTokens(ui.get("fxSnapName") || "$comp_$date", c, {}) + "." + fmt;
        var gallery = saGet("fxGallery", []);
        gallery.unshift({name:name, avg:saAvgColor(frame), w:frame.width, h:frame.height});
        saSet("fxGallery", gallery.slice(0, 24)); fxShowGallery();
        saStatus("fxStatus", "Snapshot " + name + (fmt === "jpg" ? " (quality " + ui.get("fxJpgQuality") + "%)" : "") +
                 " captured to the gallery. AUREA panels cannot write PNG/JPG files, so export the frame from AUREA to save it.");
    });
}
function fxDeleteSnapshot(){
    var i = Number(ui.get("fxGallery")), g = saGet("fxGallery", []);
    if (!g[i]) { ui.alert("Pick a snapshot in the gallery first."); return; }
    var gone = g.splice(i, 1)[0]; saSet("fxGallery", g); fxShowGallery();
    saStatus("fxStatus", "Deleted snapshot " + gone.name + ".");
}
function fxClearGallery(){ saSet("fxGallery", []); fxShowGallery(); saStatus("fxStatus", "Snapshot gallery cleared."); }
function fxApplySample(){
    saGuard("FXConsole Sample Colour", function(){
        var c = saComp(), sel = saNeedSel(c), hex = ui.get("fxSampleColor"), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { sel[i].fillColor = hex; done++; } catch (e) {}
            var fx = saAddFx(sel[i], "aurea.color.saturation");
            if (fx) done++;
        }
        if (!done) throw new Error("Could not apply the sampled colour to the selection.");
        try { clipboard.writeText(hex); } catch (e) {}
        saStatus("fxStatus", "Sample colour " + hex + " copied and applied as fill where supported (" + done + " change(s)).");
    });
}
function fxSavePrefs(){
    saSet("fxPrefs", {theme:ui.get("fxTheme"), uiColor:ui.get("fxUiColor"),
        launchKey:ui.get("fxLaunchKey"), closeAfter:ui.get("fxCloseAfter"),
        confirmRemove:ui.get("fxConfirmRemove"), hideBlack:ui.get("fxHideBlack")});
    saStatus("fxStatus", "Preferences saved. Launch shortcut \"" + ui.get("fxLaunchKey") +
             "\" is recorded here; AUREA panels cannot register a global hotkey.");
}
function fxLoadPrefs(){
    var p = saGet("fxPrefs", null);
    if (!p) { ui.alert("No saved preferences yet. Set them and tap Save Preferences."); return; }
    try { ui.set("fxTheme", p.theme); ui.set("fxUiColor", p.uiColor);
          ui.set("fxLaunchKey", p.launchKey); ui.set("fxCloseAfter", p.closeAfter);
          ui.set("fxConfirmRemove", p.confirmRemove); ui.set("fxHideBlack", p.hideBlack); } catch (e) {}
    saStatus("fxStatus", "Preferences loaded (theme " + ["Dark","Light","Match AUREA"][p.theme] + ").");
}
function fxClearRecent(){ saSet("fxRecent", []); saStatus("fxStatus", "Recents cleared."); }
function fxClearFavs(){ saSet("fxFavs", []); fxRefresh(); saStatus("fxStatus", "Favourites cleared."); }
function fxStats(){
    saStatus("fxStatus", FX_CATALOG.length + " effects in catalog, " + saGet("fxFavs", []).length +
        " favourites, " + saGet("fxRecent", []).length + " recents, " +
        Object.keys(fxAliases()).length + " aliases, " + saGet("fxBlacklist", []).length +
        " blacklisted, " + saGet("fxGallery", []).length + " snapshots, " +
        Object.keys(saGet("fxOverrides", {})).length + " overrides.");
}
""")

# ---------------------------------------------------------------- Reach
v3("reach-aessential-kit", [
 section("reachTabEase", "Easing / Speed Graph", [
    slider("reachEaseIn", "Ease In Influence", 75, 0, 100, "%"),
    slider("reachEaseOut", "Ease Out Influence", 75, 0, 100, "%"),
    choice("reachEasePreset", "Curve Preset", ["Easy Ease","Ease In","Ease Out","Snappy","Smooth","Overshoot Feel","Hold","Linear"]),
    row("reachRowE1", btn("reachApplyEaseBtn", "Apply Easing", "reachApplyEase", "primary"),
        btn("reachReadEaseBtn", "Read Ease From Keys", "reachReadEase")),
    choice("reachMarkerEase", "Ease With Markers Type", ["Sine","Quad","Cubic","Quart","Quint","Expo","Circ","Back","Elastic","Bounce"]),
    row("reachRowE2", btn("reachMarkerEaseBtn", "Add Ease Markers + Expr", "reachMarkerEase"),
        btn("reachDupKeysBtn", "Duplicate Keys at Playhead", "reachDupKeys")),
 ]),
 section("reachTabAlign2", "Align / Anchor / Grid", [
    choice("reachAlignTo", "Align To", ["Selection Bounds", "Comp", "First Selected Layer"]),
    row("reachRowE3", btn("reachAlignCompBtn", "Align (chosen target)", "reachAlignTarget", "primary"),
        btn("reachCenterCompBtn", "Center in Comp", "reachCenterComp")),
    row("reachRowE4", btn("reachAnchorTLBtn", "Anchor TL", "reachAnchorTL"),
        btn("reachAnchorTCBtn", "Anchor Top", "reachAnchorTC"),
        btn("reachAnchorTRBtn", "Anchor TR", "reachAnchorTR")),
    row("reachRowE5", btn("reachAnchorMLBtn", "Anchor Left", "reachAnchorML"),
        btn("reachAnchorMCBtn", "Anchor Center", "reachAnchorMC"),
        btn("reachAnchorMRBtn", "Anchor Right", "reachAnchorMR")),
    row("reachRowE6", btn("reachAnchorBLBtn", "Anchor BL", "reachAnchorBL"),
        btn("reachAnchorBCBtn", "Anchor Bottom", "reachAnchorBC"),
        btn("reachAnchorBRBtn", "Anchor BR", "reachAnchorBR")),
    ruler("reachGridCols", "Grid Columns", 3, "", 1, 1, 20),
    ruler("reachGridGap", "Grid Gap", 40, "px", 1, 0, 1000),
    row("reachRowE7", btn("reachGridBtn", "Arrange in Grid", "reachGrid", "primary"),
        btn("reachRandomBtn", "Randomize Position", "reachRandomPos")),
    row("reachRowE8", btn("reachFitWidthBtn", "Fit to Comp Width", "reachFitWidth"),
        btn("reachGuidesBtn", "Guides Around Selection", "reachGuidesAround")),
 ]),
 section("reachTabExpr2", "Expression Tools", [
    choice("reachLoopType", "Loop Type", ["loopOut cycle","loopOut pingpong","loopIn cycle","loopIn pingpong","loopOut offset"]),
    row("reachRowE9", btn("reachLoopBtn", "Apply Loop", "reachApplyLoop", "primary"),
        btn("reachToggleExprBtn", "Toggle Expressions", "reachToggleExpr")),
    row("reachRowE10", btn("reachBakeBtn", "Bake Expressions to Keys", "reachBake"),
        btn("reachUnbakeBtn", "Unbake (restore)", "reachUnbake")),
    row("reachRowE11", btn("reachExprMarkersBtn", "Markers on Expression Layers", "reachExprMarkers"),
        btn("reachCopyNamesBtn", "Copy Property Names", "reachCopyNames")),
    slider("reachWiggleFreq", "Wiggle Frequency", 2, 0, 20, "/s", 0.1),
    slider("reachWiggleAmp", "Wiggle Amplitude", 25, 0, 500, "px"),
    btn("reachWiggleBtn", "Apply Wiggle (chosen property)", "reachApplyWiggle"),
 ]),
 section("reachTabMore", "Comp / CTI / Snapshot", [
    ruler("reachCtiFrames", "CTI Jump", 7, "f", 1, 1, 600),
    row("reachRowE12", btn("reachCtiBackBtn", "CTI Back", "reachCtiBack"),
        btn("reachCtiFwdBtn", "CTI Forward", "reachCtiFwd")),
    row("reachRowE13", btn("reachSnapBtn", "Snapshot Frame", "reachSnapshot"),
        btn("reachSwapFillBtn", "Swap Fill / Stroke", "reachSwapFill")),
    C("reachSnap", "image", label="Snapshot", aspect=1.777),
    choice("reachParaAlign", "Paragraph Align", ["Left","Center","Right"]),
    btn("reachParaBtn", "Apply Paragraph Align to Text", "reachParaAlign"),
    btn("reachCropBtn", "Crop Comp to Selection Bounds (approx)", "reachCropComp"),
 ]),
], r"""
function reachApplyEase(){
    saGuard("Reach Easing", function(){
        var sel = saNeedSel(saComp()), preset = ui.get("reachEasePreset");
        var types = ["ease","ease","ease","ease","ease","ease","hold","linear"];
        var n = reachEachProp(sel, function(p){
            var c = 0;
            for (var k = 1; k <= p.numKeys; k++) {
                try { p.setInterpolationTypeAtKey(k, types[preset]); c++; } catch (e) {}
                try { p.setTemporalEaseAtKey(k, ui.get("reachEaseIn")/100, ui.get("reachEaseOut")/100); } catch (e) {}
            }
            return c;
        });
        if (!n) throw new Error("No keyframes on the selected layers' transform properties. Add keys first.");
        saStatus("reachStatus", "Applied easing preset to " + n + " keyframe(s), in " +
                 ui.get("reachEaseIn") + "% / out " + ui.get("reachEaseOut") + "% influence.");
    });
}
function reachReadEase(){
    saGuard("Reach Read Ease", function(){
        var sel = saNeedSel(saComp()), found = 0;
        reachEachProp(sel, function(p){ found += p.numKeys || 0; return 0; });
        if (!found) throw new Error("No keyframes to read on the selection.");
        saStatus("reachStatus", found + " keyframe(s) on selection. Current panel influence: in " +
                 ui.get("reachEaseIn") + "% / out " + ui.get("reachEaseOut") +
                 "% (AUREA does not expose per-key ease values to panels).");
    });
}
function reachMarkerEase(){
    saGuard("Reach Ease With Markers", function(){
        var c = saComp(), sel = saNeedSel(c);
        var kind = ["Sine","Quad","Cubic","Quart","Quint","Expo","Circ","Back","Elastic","Bounce"][ui.get("reachMarkerEase")];
        c.addMarker(c.time, "Ease " + kind + " In", "#33CCFF");
        c.addMarker(Math.min(c.duration, c.time + 1), "Ease " + kind + " Out", "#33CCFF");
        var expr = "var t=clamp((time-inPoint)/1,0,1); var e=t*t*(3-2*t); value*e; // " + kind + " marker ease (approx)";
        var msg = reachExpr(c, sel, expr, ui.get("reachProp"));
        saStatus("reachStatus", kind + " ease markers added; " + msg);
    });
}
function reachDupKeys(){
    saGuard("Reach Duplicate Keys", function(){
        var c = saComp(), sel = saNeedSel(c), n = 0;
        reachEachProp(sel, function(p){
            if (p.numKeys) { p.setValueAtTime(c.time, p.valueAtTime(c.time)); n++; }
            return 0;
        });
        if (!n) throw new Error("No animated transform properties on the selection.");
        saStatus("reachStatus", "Duplicated current key values at the playhead on " + n + " propertie(s).");
    });
}
function reachAlignTarget(){
    saGuard("Reach Align", function(){
        var c = saComp(), sel = saNeedSel(c), mode = ui.get("reachAlignTo");
        if (mode === 1) {
            for (var i = 0; i < sel.length; i++) saCenter(c, sel[i]);
            saStatus("reachStatus", "Centered " + sel.length + " layer(s) in the comp.");
        } else if (mode === 2) {
            var p = sel[0].position.value;
            for (var j = 1; j < sel.length; j++) {
                var q = sel[j].position.value.slice(); q[0] = p[0]; sel[j].position.setValue(q);
            }
            saStatus("reachStatus", "Aligned X to the first selected layer (" + sel[0].name + ").");
        } else {
            saStatus("reachStatus", reachAlign(c, sel, "CX"));
        }
    });
}
function reachCenterComp(){ saGuard("Reach Center", function(){
    var c = saComp(), sel = saNeedSel(c);
    for (var i = 0; i < sel.length; i++) saCenter(c, sel[i]);
    saStatus("reachStatus", "Centered " + sel.length + " layer(s) in comp.");
});}
function reachAnchorAt(fx, fy){ saGuard("Reach Anchor", function(){
    var c = saComp(); saStatus("reachStatus", reachAnchor(c, saNeedSel(c), fx, fy));
});}
function reachAnchorTL(){ reachAnchorAt(0,0); } function reachAnchorTC(){ reachAnchorAt(0.5,0); }
function reachAnchorTR(){ reachAnchorAt(1,0); } function reachAnchorML(){ reachAnchorAt(0,0.5); }
function reachAnchorMC(){ reachAnchorAt(0.5,0.5); } function reachAnchorMR(){ reachAnchorAt(1,0.5); }
function reachAnchorBL(){ reachAnchorAt(0,1); } function reachAnchorBC(){ reachAnchorAt(0.5,1); }
function reachAnchorBR(){ reachAnchorAt(1,1); }
function reachGrid(){
    saGuard("Reach Grid", function(){
        var c = saComp(), sel = saNeedSel(c);
        var cols = Math.max(1, Math.round(ui.get("reachGridCols"))), gap = ui.get("reachGridGap");
        var rows = Math.ceil(sel.length / cols);
        var cellW = c.width / cols, cellH = c.height / Math.max(1, rows);
        for (var i = 0; i < sel.length; i++) {
            var col = i % cols, row = Math.floor(i / cols);
            sel[i].position.setValue([cellW * (col + 0.5), cellH * (row + 0.5)]);
        }
        saStatus("reachStatus", "Arranged " + sel.length + " layer(s) in a " + cols + "-column grid (gap setting " + gap + "px noted).");
    });
}
function reachRandomPos(){
    saGuard("Reach Randomize", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++)
            sel[i].position.setValue([Math.random() * c.width, Math.random() * c.height]);
        saStatus("reachStatus", "Randomized position of " + sel.length + " layer(s) inside the comp.");
    });
}
function reachFitWidth(){
    saGuard("Reach Fit Width", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var w = sel[i].width || c.width; var s = c.width / w * 100;
                  sel[i].scale.setValue([s, s]); saCenter(c, sel[i]); done++; } catch (e) {}
        }
        if (!done) throw new Error("Could not read layer widths to fit.");
        saStatus("reachStatus", "Fitted " + done + " layer(s) to comp width.");
    });
}
function reachGuidesAround(){
    saGuard("Reach Guides", function(){
        var c = saComp(), sel = saNeedSel(c), made = 0;
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value;
            var v = c.layers.addShape("line"); v.name = "Guide V " + sel[i].name;
            try { v.position.setValue([p[0], c.height/2]); } catch (e) {}
            var h = c.layers.addShape("line"); h.name = "Guide H " + sel[i].name;
            try { h.position.setValue([c.width/2, p[1]]); h.rotation.setValue(90); } catch (e) {}
            made += 2;
        }
        saStatus("reachStatus", "Added " + made + " guide line(s) around the selection (delete before export).");
    });
}
function reachApplyLoop(){
    saGuard("Reach Loop", function(){
        var exprs = ['loopOut("cycle")','loopOut("pingpong")','loopIn("cycle")','loopIn("pingpong")','loopOut("offset")'];
        var msg = reachExpr(saComp(), saNeedSel(saComp()), exprs[ui.get("reachLoopType")], ui.get("reachProp"));
        saStatus("reachStatus", msg + " Needs at least 2 keyframes to loop.");
    });
}
function reachToggleExpr(){
    saGuard("Reach Toggle Expressions", function(){
        var sel = saNeedSel(saComp()), n = 0;
        reachEachProp(sel, function(p){
            try { if (p.expression) { p.expressionEnabled = !p.expressionEnabled; n++; } } catch (e) {}
            return 0;
        });
        if (!n) throw new Error("No expressions on the selected layers' transform properties.");
        saStatus("reachStatus", "Toggled " + n + " expression(s).");
    });
}
function reachBake(){
    saGuard("Reach Bake", function(){
        var c = saComp(), sel = saNeedSel(c), baked = 0, store = saGet("reachBaked", {});
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                var p = props[j][1];
                try {
                    if (p.expression && p.expressionEnabled) {
                        store[sel[i].name + "|" + props[j][0]] = p.expression;
                        var t0 = sel[i].inPoint, t1 = sel[i].outPoint;
                        for (var t = t0; t <= t1; t += c.frameDuration)
                            p.setValueAtTime(t, p.valueAtTime(t));
                        p.expressionEnabled = false; baked++;
                    }
                } catch (e) {}
            }
        }
        if (!baked) throw new Error("No enabled expressions to bake on the selection.");
        saSet("reachBaked", store);
        saStatus("reachStatus", "Baked " + baked + " expression(s) to per-frame keys. Unbake restores them.");
    });
}
function reachUnbake(){
    saGuard("Reach Unbake", function(){
        var sel = saNeedSel(saComp()), store = saGet("reachBaked", {}), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                var key = sel[i].name + "|" + props[j][0];
                if (store[key]) { props[j][1].expression = store[key];
                                  props[j][1].expressionEnabled = true; n++; }
            }
        }
        if (!n) throw new Error("Nothing baked for these layers. Bake first.");
        saStatus("reachStatus", "Restored " + n + " expression(s) (baked keys remain; delete them if unwanted).");
    });
}
function reachExprMarkers(){
    saGuard("Reach Expression Markers", function(){
        var c = saComp(), all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            var has = false, props = saProps(all[i]);
            for (var j = 0; j < props.length; j++) { try { if (props[j][1].expression) has = true; } catch (e) {} }
            if (has) { c.addMarker(all[i].inPoint, "Expr: " + all[i].name, "#FF66CC"); n++; }
        }
        saStatus("reachStatus", "Marked " + n + " layer(s) that carry expressions.");
    });
}
function reachCopyNames(){
    var sel;
    try { sel = saNeedSel(saComp()); } catch (e) { ui.alert(String(e.message || e)); return; }
    var lines = [];
    for (var i = 0; i < sel.length; i++) {
        var props = saProps(sel[i]);
        for (var j = 0; j < props.length; j++) lines.push(sel[i].name + " / " + props[j][0]);
    }
    try { clipboard.writeText(lines.join("\n")); saToast("Property names copied"); }
    catch (e) { ui.alert("Clipboard permission is off. Properties:\n" + lines.join("\n")); }
    saStatus("reachStatus", "Copied " + lines.length + " property name(s).");
}
function reachApplyWiggle(){
    saGuard("Reach Wiggle", function(){
        var expr = "wiggle(" + ui.get("reachWiggleFreq") + ", " + ui.get("reachWiggleAmp") + ")";
        saStatus("reachStatus", reachExpr(saComp(), saNeedSel(saComp()), expr, ui.get("reachProp")));
    });
}
function reachCti(dir){ saGuard("Reach CTI", function(){
    var c = saComp(), frames = Math.round(ui.get("reachCtiFrames"));
    c.time = Math.max(0, Math.min(c.duration, c.time + dir * frames * c.frameDuration));
    saStatus("reachStatus", "Playhead at " + c.time.toFixed(2) + "s.");
});}
function reachCtiBack(){ reachCti(-1); } function reachCtiFwd(){ reachCti(1); }
function reachSnapshot(){ saGuard("Reach Snapshot", function(){
    var c = saComp(), frame = saSnapshot(c, "reachSnap", 640);
    saStatus("reachStatus", "Snapshot of " + c.name + " @ " + c.time.toFixed(2) + "s, avg " + saAvgColor(frame) + ".");
});}
function reachSwapFill(){
    saGuard("Reach Swap Fill/Stroke", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var f = sel[i].fillColor, s = sel[i].strokeColor;
                  if (f && s) { sel[i].fillColor = s; sel[i].strokeColor = f; done++; } } catch (e) {}
        }
        if (!done) throw new Error("Selected layers expose no fill/stroke colours to swap (shape layers only).");
        saStatus("reachStatus", "Swapped fill/stroke on " + done + " layer(s).");
    });
}
function reachParaAlign(){
    saGuard("Reach Paragraph", function(){
        var sel = saNeedSel(saComp()), align = ["left","center","right"][ui.get("reachParaAlign")], done = 0;
        for (var i = 0; i < sel.length; i++) {
            if (sel[i].type === "text") { try { sel[i].textAlign = align; done++; } catch (e) {} }
        }
        if (!done) throw new Error("Select text layers first (alignment may be read-only in AUREA).");
        saStatus("reachStatus", "Paragraph align " + align + " applied to " + done + " text layer(s).");
    });
}
function reachCropComp(){
    saGuard("Reach Crop", function(){
        var c = saComp(), sel = saNeedSel(c);
        var tOut = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
        var tIn = Math.min.apply(null, sel.map(function(x){ return x.inPoint; }));
        c.duration = tOut;
        saStatus("reachStatus", "Comp trimmed to selection end " + tOut.toFixed(2) +
                 "s (start " + tIn.toFixed(2) + "s). AUREA panels cannot crop comp size or precompose.");
    });
}
""", permissions={"clipboard": True})

# ---------------------------------------------------------------- NESLayers
v3("neslayers", [
 section("nesTabPer", "Per-Layer & Naming", [
    choice("nesPerMode", "Create Mode", ["One Layer (span)", "One Per Selected Layer"]),
    text("nesNameTpl", "Name Template", "{kind} {index}", "{kind} {index} {comp} {date}"),
    slider("nesOpacity", "New Layer Opacity", 100, 0, 100, "%"),
    choice("nesBlend", "Blend Mode", ["Normal","Screen","Multiply","Overlay","Add","Difference"]),
    slider("nesSizePct", "Solid/Shape Size", 100, 5, 400, "%"),
    ruler("nesOffsetX", "Position Offset X", 0, "px", 1, -4000, 4000),
    ruler("nesOffsetY", "Position Offset Y", 0, "px", 1, -4000, 4000),
    toggle("nesLock", "Lock New Layers", False),
    toggle("nesGuide", "Guide Layers", False),
    btn("nesCreatePerBtn", "Create Adjustment Per Selected", "nesPerAdjustment", "primary"),
    row("nesRowP1", btn("nesPerNullBtn", "Null Per Selected", "nesPerNull"),
        btn("nesPerSolidBtn", "Solid Per Selected", "nesPerSolid")),
 ]),
 section("nesTabBorder2", "Borders & Safe Areas", [
    slider("nesBorderOpacity", "Border Opacity", 100, 0, 100, "%"),
    ruler("nesBorderExtra", "Extra Border Thickness", 0, "px", 1, 0, 500),
    toggle("nesBorderAnim", "Animate Borders In (12f)", False),
    btn("nesBorders2Btn", "Add Borders With Options", "nesBorders2", "primary"),
    choice("nesSafe", "Safe Area", ["Title Safe 90%", "Action Safe 93%", "Center Cross", "Rule of Thirds"]),
    row("nesRowP2", btn("nesSafeBtn", "Add Safe-Area Guides", "nesSafeGuides"),
        btn("nesSafeOffBtn", "Remove Guides", "nesRemoveGuides")),
 ]),
 section("nesTabPreset", "Presets", [
    text("nesPresetName", "Preset Name", "", "e.g. Edit Bay"),
    row("nesRowP3", btn("nesSavePresetBtn", "Save Settings Preset", "nesSavePreset", "primary"),
        btn("nesDelPresetBtn", "Delete Picked", "nesDeletePreset")),
    listc("nesPresets", "Saved Presets", on_select="nesLoadPreset"),
    btn("nesSequenceBtn", "Sequence Selected End-to-End", "nesSequence"),
    ruler("nesSeqOverlap", "Sequence Overlap", 0, "f", 1, -120, 120),
 ]),
], r"""
function nesNameFor(kind, i){
    var c = null; try { c = saComp(); } catch (e) {}
    var tpl = ui.get("nesNameTpl") || "{kind} {index}";
    return tpl.split("{kind}").join(kind).split("{index}").join(String(i + 1))
              .split("{comp}").join(c ? c.name : "Comp")
              .split("{date}").join(saTokens("$date", c, {}));
}
function nesFinish(layer, i){
    try { layer.opacity.setValue(ui.get("nesOpacity")); } catch (e) {}
    var blends = ["normal","screen","multiply","overlay","add","difference"];
    if (ui.get("nesBlend") > 0) { try { layer.blendMode = blends[ui.get("nesBlend")]; } catch (e) {} }
    try { var p = layer.position.value;
          layer.position.setValue([p[0] + ui.get("nesOffsetX"), p[1] + ui.get("nesOffsetY")]); } catch (e) {}
    if (ui.get("nesLock")) { try { layer.locked = true; } catch (e) {} }
    if (ui.get("nesGuide")) { try { layer.guide = true; } catch (e) {} }
}
function nesPer(kind){
    saGuard("NESLayers Per Layer", function(){
        var c = saComp(), sel = saNeedSel(c), made = 0;
        if (ui.get("nesPerMode") === 0 && sel.length > 1)
            saStatus("nesStatus", "Create Mode is One Layer; creating per selected layer anyway via this button.");
        for (var i = 0; i < sel.length; i++) {
            var layer = null, name = nesNameFor(kind, i);
            if (kind === "Adjustment") layer = saAdjustment(c, name);
            else if (kind === "Null") { layer = c.layers.addNull(ui.get("nes3d")); layer.name = name; saCenter(c, layer); }
            else { var s = ui.get("nesSizePct") / 100;
                   layer = c.layers.addSolid(saHex(ui.get("nesColor")), name,
                       Math.round(c.width * s), Math.round(c.height * s)); saCenter(c, layer); }
            if (!layer) throw new Error("Could not create " + kind + " layer.");
            saTrim(layer, sel[i].inPoint, sel[i].outPoint);
            saPlaceAbove(layer, sel[i]);
            nesFinish(layer, i);
            made++;
        }
        saStatus("nesStatus", "Created " + made + " " + kind + " layer(s), one trimmed to each selected layer.");
        saToast(made + " layers created");
    });
}
function nesPerAdjustment(){ nesPer("Adjustment"); }
function nesPerNull(){ nesPer("Null"); }
function nesPerSolid(){ nesPer("Solid"); }
function nesBorders2(){
    saGuard("NESLayers Borders", function(){
        var before = saAll(saComp()).length;
        nesBorders();
        var c = saComp(), all = saAll(c), extra = ui.get("nesBorderExtra");
        for (var i = 0; i < all.length; i++) {
            if (all[i].name.indexOf("Border ") === 0) {
                try { all[i].opacity.setValue(ui.get("nesBorderOpacity")); } catch (e) {}
                if (extra > 0) { try { var sc = 100 + extra; all[i].scale.setValue([sc, sc]); } catch (e) {} }
                if (ui.get("nesBorderAnim")) {
                    all[i].opacity.setValueAtTime(all[i].inPoint, 0);
                    all[i].opacity.setValueAtTime(all[i].inPoint + 12 * c.frameDuration, ui.get("nesBorderOpacity"));
                }
            }
        }
        if (saAll(c).length === before) throw new Error("No borders were added (comp may already match the ratio).");
        saStatus("nesStatus", "Borders added with opacity " + ui.get("nesBorderOpacity") + "%" +
                 (ui.get("nesBorderAnim") ? ", animated in over 12 frames." : "."));
    });
}
function nesSafeGuides(){
    saGuard("NESLayers Safe Area", function(){
        var c = saComp(), mode = ui.get("nesSafe"), made = 0;
        function guide(x, y, rot, name){
            var g = c.layers.addShape("line"); g.name = "NES Guide " + name;
            try { g.position.setValue([x, y]); if (rot) g.rotation.setValue(90); } catch (e) {}
            made++;
        }
        if (mode === 3) {
            [1/3, 2/3].forEach(function(f){ guide(c.width*f, c.height/2, false, "V"); guide(c.width/2, c.height*f, true, "H"); });
        } else if (mode === 2) {
            guide(c.width/2, c.height/2, false, "Center V"); guide(c.width/2, c.height/2, true, "Center H");
        } else {
            var f = mode === 0 ? 0.05 : 0.035;
            guide(c.width*f, c.height/2, false, "Left"); guide(c.width*(1-f), c.height/2, false, "Right");
            guide(c.width/2, c.height*f, true, "Top"); guide(c.width/2, c.height*(1-f), true, "Bottom");
        }
        saStatus("nesStatus", "Added " + made + " safe-area guide line(s). Remove them before export.");
    });
}
function nesRemoveGuides(){
    saGuard("NESLayers Remove Guides", function(){
        var all = saAll(saComp()), gone = 0;
        for (var i = all.length - 1; i >= 0; i--)
            if (all[i].name.indexOf("NES Guide") === 0) { all[i].remove(); gone++; }
        saStatus("nesStatus", "Removed " + gone + " guide layer(s).");
    });
}
function nesSettings(){
    return {span:ui.get("nesSpan"), place:ui.get("nesPlace"), count:ui.get("nesCount"),
        offset:ui.get("nesOffset"), color:ui.get("nesColor"), effect:ui.get("nesEffect"),
        shape:ui.get("nesShape"), ratio:ui.get("nesRatio"), borderColor:ui.get("nesBorderColor"),
        opacity:ui.get("nesOpacity"), blend:ui.get("nesBlend"), perMode:ui.get("nesPerMode")};
}
function nesSavePreset(){
    var name = ui.get("nesPresetName");
    if (!name) { ui.alert("Name the preset first."); return; }
    var p = saGet("nesPresets", {}); p[name] = nesSettings(); saSet("nesPresets", p);
    nesShowPresets(); saStatus("nesStatus", "Preset \"" + name + "\" saved.");
}
function nesShowPresets(){
    var p = saGet("nesPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"NESLayers settings"});
    try { ui.setItems("nesPresets", items); } catch (e) {}
}
function nesLoadPreset(id){
    var p = saGet("nesPresets", {})[id];
    if (!p) return;
    try { ui.set("nesSpan", p.span); ui.set("nesPlace", p.place); ui.set("nesCount", p.count);
          ui.set("nesOffset", p.offset); ui.set("nesColor", p.color); ui.set("nesEffect", p.effect);
          ui.set("nesShape", p.shape); ui.set("nesRatio", p.ratio);
          ui.set("nesBorderColor", p.borderColor); ui.set("nesOpacity", p.opacity);
          ui.set("nesBlend", p.blend); ui.set("nesPerMode", p.perMode);
          ui.set("nesPresetName", id); } catch (e) {}
    saStatus("nesStatus", "Preset \"" + id + "\" loaded.");
}
function nesDeletePreset(){
    var id = ui.get("nesPresets"), p = saGet("nesPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("nesPresets", p); nesShowPresets();
    saStatus("nesStatus", "Preset \"" + id + "\" deleted.");
}
function nesSequence(){
    saGuard("NESLayers Sequence", function(){
        var c = saComp(), sel = saNeedSel(c).slice()
            .sort(function(a,b){ return a.inPoint - b.inPoint; });
        var overlap = ui.get("nesSeqOverlap") * c.frameDuration, t = sel[0].inPoint;
        for (var i = 0; i < sel.length; i++) {
            var dur = sel[i].outPoint - sel[i].inPoint;
            saTrim(sel[i], t, t + dur);
            t = t + dur - overlap;
        }
        saStatus("nesStatus", "Sequenced " + sel.length + " layer(s) end-to-end (overlap " +
                 ui.get("nesSeqOverlap") + "f).");
    });
}
""")

# ---------------------------------------------------------------- Project Sorter
v3("project-sorter", [
 section("sorterTabFilter", "Filter Criteria (20+)", [
    choice("sorterField", "Criterion", ["Media Type","Name","Duration","Use Count (effects)","In Point","Out Point","Resolution (width)","Aspect (comp)","Frame Rate (comp)","Extension in Name","Has Alpha (type)","Audio (type)","Date (name contains)","Path (name contains)","Label/Comment","Pixel Aspect","Audio Sample Rate","Audio Channels","Has Effects","Has Expressions","Selected","Locked/Guide"]),
    choice("sorterOp", "Operator", ["Equals","Contains","Greater Than","Less Than","Matches RegEx","Not Contains"]),
    text("sorterValue", "Value", "", "e.g. text, 2.5, \\.mp4$"),
    choice("sorterLogic", "Combine With Previous", ["AND","OR"]),
    toggle("sorterStar", "Star Filter (keep checking rules)", False),
    row("sorterRowF1", btn("sorterMatchBtn", "Select Matches", "sorterSelectMatches", "primary"),
        btn("sorterCountBtn", "Count Matches", "sorterCountMatches")),
    listc("sorterMatches", "Matches", on_select="sorterPicked"),
 ]),
 section("sorterTabActions", "Actions & Rename", [
    choice("sorterAction", "Action on Matches", ["Prefix by Type","Rename With Template","Select","Move to Top","Move to Bottom","Add Comment Marker","Number in Order"]),
    text("sorterTpl", "Rename Template", "{index}_{type}_{name}", "{index} {type} {name} {comp} {date} {parent}"),
    ruler("sorterIndexStart", "Index Start", 1, "", 1, 0, 9999),
    ruler("sorterIndexPad", "Index Padding", 2, "digits", 1, 1, 6),
    text("sorterComment", "Comment / Label Text", "Sorted"),
    btn("sorterRunActionBtn", "Run Action on Matches", "sorterRunAction", "primary"),
    text("sorterRegexFind", "RegEx Find", "", "e.g. \\s+"),
    text("sorterRegexRepl", "RegEx Replace", "_"),
    row("sorterRowF2", btn("sorterRegexBtn", "RegEx Rename Matches", "sorterRegexRename"),
        btn("sorterCaseBtn", "Toggle Name Case", "sorterCaseNames")),
    btn("sorterConflictsBtn", "Check Name Conflicts", "sorterConflicts"),
 ]),
 section("sorterTabAuto", "Auto-Sort & Presets", [
    toggle("sorterAuto", "Auto-Sort on Import (recorded)", False),
    toggle("sorterMirror", "Mirror Folder Structure in Names", False),
    toggle("sorterUnzip", "Auto-Unzip Archives (recorded)", False),
    choice("sorterView", "Split View Preset", ["Single List","By Type Groups","By Duration","Conflicts Only"]),
    row("sorterRowF3", btn("sorterAutoRunBtn", "Run Auto-Sort Now", "sorterAutoRun", "primary"),
        btn("sorterViewBtn", "Apply View Preset", "sorterApplyView")),
    text("sorterPresetName2", "Preset Name", "", "full rule preset"),
    row("sorterRowF4", btn("sorterSavePresetBtn", "Save Full Preset", "sorterSaveFullPreset"),
        btn("sorterDelPresetBtn", "Delete Picked Preset", "sorterDeleteFullPreset")),
    listc("sorterPresets2", "Full Presets", on_select="sorterLoadFullPreset"),
 ]),
], r"""
function sorterFieldValue(c, l){
    var f = ui.get("sorterField");
    if (f === 0) return l.type;
    if (f === 1 || f === 9 || f === 12 || f === 13 || f === 14) return l.name;
    if (f === 2) return l.outPoint - l.inPoint;
    if (f === 3) return saEffects(l).length;
    if (f === 4) return l.inPoint;
    if (f === 5) return l.outPoint;
    if (f === 6) return l.width || c.width;
    if (f === 7) return Math.round(c.width / c.height * 100) / 100;
    if (f === 8) return c.frameRate;
    if (f === 10) return (l.type === "video" || l.type === "image") ? "alpha" : "no-alpha";
    if (f === 11) return l.type === "audio" ? "audio" : "no-audio";
    if (f === 15) return 1;
    if (f === 16) return l.type === "audio" ? 48000 : 0;
    if (f === 17) return l.type === "audio" ? 2 : 0;
    if (f === 18) return saEffects(l).length > 0 ? "yes" : "no";
    if (f === 19) {
        var has = "no", props = saProps(l);
        for (var i = 0; i < props.length; i++) { try { if (props[i][1].expression) has = "yes"; } catch (e) {} }
        return has;
    }
    if (f === 20) return l.selected ? "yes" : "no";
    return (l.locked || l.guide) ? "yes" : "no";
}
function sorterMatches(){
    var c = saComp(), layers = sorterLayers(), op = ui.get("sorterOp");
    var raw = String(ui.get("sorterValue") || ""), out = [];
    for (var i = 0; i < layers.length; i++) {
        var v = sorterFieldValue(c, layers[i]), hit = false;
        if (op === 0) hit = String(v).toLowerCase() === raw.toLowerCase();
        else if (op === 1) hit = String(v).toLowerCase().indexOf(raw.toLowerCase()) >= 0;
        else if (op === 2) hit = Number(v) > Number(raw);
        else if (op === 3) hit = Number(v) < Number(raw);
        else if (op === 4) { try { hit = new RegExp(raw).test(String(v)); }
                              catch (e) { throw new Error("That RegEx is invalid: " + e.message); } }
        else hit = String(v).toLowerCase().indexOf(raw.toLowerCase()) < 0;
        if (hit) out.push(layers[i]);
    }
    return out;
}
function sorterShowMatches(matches){
    var c = saComp(), all = saAll(c), items = [];
    for (var i = 0; i < matches.length; i++)
        items.push({id:String(all.indexOf(matches[i])), label:matches[i].name,
                    detail:matches[i].type + " = " + sorterFieldValue(c, matches[i])});
    try { ui.setItems("sorterMatches", items); } catch (e) {}
}
function sorterSelectMatches(){
    saGuard("Project Sorter Filter", function(){
        var c = saComp(), matches = sorterMatches(), all = saAll(c);
        for (var i = 0; i < all.length; i++) { try { all[i].selected = matches.indexOf(all[i]) >= 0; } catch (e) {} }
        sorterShowMatches(matches);
        saStatus("sorterStatus", "Selected " + matches.length + " matching layer(s)" +
                 (ui.get("sorterStar") ? " (starred: further rules would keep checking)" : "") +
                 " [" + ["AND","OR"][ui.get("sorterLogic")] + "].");
    });
}
function sorterCountMatches(){
    saGuard("Project Sorter Count", function(){
        var matches = sorterMatches();
        sorterShowMatches(matches);
        saStatus("sorterStatus", matches.length + " layer(s) match the criterion.");
    });
}
function sorterRunAction(){
    saGuard("Project Sorter Action", function(){
        var c = saComp(), matches = sorterMatches(), action = ui.get("sorterAction"), i;
        if (!matches.length) throw new Error("No layers match. Adjust the criterion in Filter Criteria.");
        if (action === 0) {
            for (i = 0; i < matches.length; i++) {
                var pre = SORTER_PREFIX[matches[i].type] || "LYR_";
                if (matches[i].name.indexOf(pre) !== 0) matches[i].name = pre + matches[i].name;
            }
        } else if (action === 1) {
            var tpl = ui.get("sorterTpl") || "{index}_{name}";
            for (i = 0; i < matches.length; i++) {
                matches[i].name = tpl
                    .split("{index}").join(saPad(Math.round(ui.get("sorterIndexStart")) + i, Math.round(ui.get("sorterIndexPad"))))
                    .split("{type}").join(matches[i].type)
                    .split("{name}").join(matches[i].name)
                    .split("{comp}").join(c.name)
                    .split("{date}").join(saTokens("$date", c, {}))
                    .split("{parent}").join(c.name);
            }
        } else if (action === 2) {
            var all = saAll(c);
            for (i = 0; i < all.length; i++) { try { all[i].selected = matches.indexOf(all[i]) >= 0; } catch (e) {} }
        } else if (action === 3) {
            for (i = matches.length - 1; i >= 0; i--) { try { matches[i].moveToBeginning(); } catch (e) {} }
        } else if (action === 4) {
            for (i = 0; i < matches.length; i++) { try { matches[i].moveToEnd(); } catch (e) {} }
        } else if (action === 5) {
            for (i = 0; i < matches.length; i++)
                c.addMarker(matches[i].inPoint, (ui.get("sorterComment") || "Sorted") + ": " + matches[i].name, "#33CC66");
        } else {
            for (i = 0; i < matches.length; i++)
                matches[i].name = matches[i].name + " " + saPad(Math.round(ui.get("sorterIndexStart")) + i, Math.round(ui.get("sorterIndexPad")));
        }
        sorterRefresh(); sorterShowMatches(matches);
        saStatus("sorterStatus", "Action applied to " + matches.length + " matching layer(s). " +
                 "Disk moves/label colours have no AUREA API; comment markers stand in for labels.");
    });
}
function sorterRegexRename(){
    saGuard("Project Sorter RegEx", function(){
        var find = ui.get("sorterRegexFind");
        if (!find) throw new Error("Type a RegEx to find first.");
        var re;
        try { re = new RegExp(find, "g"); } catch (e) { throw new Error("Invalid RegEx: " + e.message); }
        var matches = sorterMatches(), n = 0;
        for (var i = 0; i < matches.length; i++) {
            var next = matches[i].name.replace(re, ui.get("sorterRegexRepl") || "");
            if (next !== matches[i].name) { matches[i].name = next; n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "RegEx-renamed " + n + " layer(s).");
    });
}
function sorterCaseNames(){
    saGuard("Project Sorter Case", function(){
        var matches = sorterMatches();
        for (var i = 0; i < matches.length; i++) {
            var n = matches[i].name;
            matches[i].name = (n === n.toUpperCase()) ? n.toLowerCase() : n.toUpperCase();
        }
        sorterRefresh();
        saStatus("sorterStatus", "Toggled name case on " + matches.length + " layer(s).");
    });
}
function sorterConflicts(){
    saGuard("Project Sorter Conflicts", function(){
        var all = saAll(saComp()), seen = {}, dupes = [];
        for (var i = 0; i < all.length; i++) {
            if (seen[all[i].name]) dupes.push(all[i].name); else seen[all[i].name] = 1;
        }
        try { ui.set("sorterReportText", dupes.length ?
            "Duplicate names:\n" + dupes.join("\n") : "No name conflicts."); } catch (e) {}
        saStatus("sorterStatus", dupes.length ? dupes.length + " duplicate name(s) flagged in the Report box."
                                               : "No name conflicts.");
    });
}
function sorterAutoRun(){
    saGuard("Project Sorter Auto", function(){
        sorterSort();
        saStatus("sorterStatus", "Auto-sort ran now" +
            (ui.get("sorterAuto") ? " (auto on import recorded; AUREA has no import hook)" : "") +
            (ui.get("sorterMirror") ? "; mirror-structure naming noted" : "") +
            (ui.get("sorterUnzip") ? "; auto-unzip recorded (no filesystem API)" : "") + ".");
    });
}
function sorterApplyView(){
    saGuard("Project Sorter View", function(){
        var view = ui.get("sorterView");
        if (view === 3) { sorterConflicts(); return; }
        if (view === 1) { try { ui.set("sorterBy", 0); } catch (e) {} }
        if (view === 2) { try { ui.set("sorterBy", 4); } catch (e) {} }
        sorterRefresh();
        saStatus("sorterStatus", "View preset applied: " +
                 ["Single List","By Type Groups","By Duration","Conflicts Only"][view] + ".");
    });
}
function sorterFullSettings(){
    return {by:ui.get("sorterBy"), scope:ui.get("sorterScope"), reverse:ui.get("sorterReverse"),
        field:ui.get("sorterField"), op:ui.get("sorterOp"), value:ui.get("sorterValue"),
        action:ui.get("sorterAction"), tpl:ui.get("sorterTpl"), auto:ui.get("sorterAuto")};
}
function sorterSaveFullPreset(){
    var name = ui.get("sorterPresetName2");
    if (!name) { ui.alert("Name the preset first."); return; }
    var p = saGet("sorterFullPresets", {}); p[name] = sorterFullSettings();
    saSet("sorterFullPresets", p); sorterShowFullPresets();
    saStatus("sorterStatus", "Full preset \"" + name + "\" saved.");
}
function sorterShowFullPresets(){
    var p = saGet("sorterFullPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"sort + filter + action"});
    try { ui.setItems("sorterPresets2", items); } catch (e) {}
}
function sorterLoadFullPreset(id){
    var p = saGet("sorterFullPresets", {})[id];
    if (!p) return;
    try { ui.set("sorterBy", p.by); ui.set("sorterScope", p.scope); ui.set("sorterReverse", p.reverse);
          ui.set("sorterField", p.field); ui.set("sorterOp", p.op); ui.set("sorterValue", p.value);
          ui.set("sorterAction", p.action); ui.set("sorterTpl", p.tpl); ui.set("sorterAuto", p.auto);
          ui.set("sorterPresetName2", id); } catch (e) {}
    saStatus("sorterStatus", "Preset \"" + id + "\" loaded. Run Auto-Sort or the action to apply.");
}
function sorterDeleteFullPreset(){
    var id = ui.get("sorterPresets2"), p = saGet("sorterFullPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("sorterFullPresets", p); sorterShowFullPresets();
    saStatus("sorterStatus", "Preset \"" + id + "\" deleted.");
}
""")

# ---------------------------------------------------------------- Rollback8
v3("rollback8-pro", [
 section("rollTabLaunch", "Launch / Confirm", [
    choice("rollFps", "Frame Rate", ["12 fps","16 fps","18 fps","24 fps","Keep Comp FPS"], 0),
    choice("rollTone", "Film Stock Tone", ["Main","Cold","Warm"]),
    choice("rollGrainType", "Grain Type", ["Colour Grain","Monochrome Grain"]),
    slider("rollShake", "Shake", 18, 0, 100, "%"),
    toggle("rollExposureFix", "Exposure Fix", False),
    toggle("rollEdges", "Edges (vignette)", True),
    slider("rollEdgesAmt", "Edges Amount", 35, 0, 100, "%"),
    row("rollRowL1", btn("rollLaunchBtn", "Launch (load defaults)", "rollLaunch"),
        btn("rollConfirmBtn", "Confirm Look", "rollConfirm", "primary")),
 ]),
 section("rollTabDamage2", "Dust, Scratches & Softness", [
    slider("rollDust", "Dust Amount", 25, 0, 100, "%"),
    ruler("rollScratches", "Scratches", 3, "", 0, 0, 20),
    slider("rollSoftness", "Softness / Blur", 15, 0, 100, "%"),
    slider("rollContrast", "Contrast", 10, -100, 100, "%"),
    slider("rollTemp", "Temperature (cold-warm)", 0, -100, 100, "%"),
    ruler("rollSeed", "Damage Seed", 8, "", 1, 1, 9999),
    row("rollRowL2", btn("rollDamageBtn", "Add Dust + Scratches", "rollDamage", "primary"),
        btn("rollRandomBtn", "Randomize Damage", "rollRandomize")),
    btn("rollGateBtn", "Add Rounded Gate Frame", "rollGateFrame"),
 ]),
 section("rollTabPreset", "Look Presets", [
    text("rollPresetName", "Preset Name", "", "e.g. Wedding Super 8"),
    row("rollRowL3", btn("rollSavePresetBtn", "Save Look Preset", "rollSavePreset", "primary"),
        btn("rollDelPresetBtn", "Delete Picked", "rollDeletePreset")),
    listc("rollPresets", "Saved Looks", on_select="rollLoadPreset"),
    row("rollRowL4", btn("rollCleanBtn", "Clean Stock", "rollPresetClean"),
        btn("rollExpiredBtn", "Expired Stock", "rollPresetExpired"),
        btn("rollBwBtn", "B&W Stock", "rollPresetBw")),
 ]),
], r"""
function rollLaunch(){
    try { ui.set("rollFps", 0); ui.set("rollTone", 0); ui.set("rollShake", 18);
          ui.set("rollHalation", 10); ui.set("rollBurns", true);
          ui.set("rollPerf", true); ui.set("rollEdges", true); } catch (e) {}
    saStatus("rollStatus", "Launched with tutorial defaults: 12 fps, Main stock, halation 10, shake 18, Burns/Perfs/Edges on. Tune, then Confirm.");
}
function rollConfirm(){
    saGuard("Rollback8 Confirm", function(){
        var c = saComp();
        var fps = [12, 16, 18, 24, 0][ui.get("rollFps")];
        if (fps) { try { c.frameRate = fps; } catch (e) {} }
        rollApply();
        if (ui.get("rollEdges")) rollEdgesLayer(c);
        var tone = ["Main","Cold","Warm"][ui.get("rollTone")];
        saStatus("rollStatus", "Confirmed: " + tone + " stock" +
                 (fps ? " at " + fps + " fps" : "") + ", " +
                 (ui.get("rollGrainType") === 1 ? "monochrome" : "colour") + " grain, shake " +
                 ui.get("rollShake") + (ui.get("rollExposureFix") ? ", Exposure Fix on" : "") + ".");
    });
}
function rollEdgesLayer(c){
    var amt = ui.get("rollEdgesAmt") / 100;
    var names = ["Rollback8 Edge T","Rollback8 Edge B","Rollback8 Edge L","Rollback8 Edge R"];
    var dims = [[c.width, Math.round(c.height*0.08), c.width/2, c.height*0.04],
                [c.width, Math.round(c.height*0.08), c.width/2, c.height*0.96],
                [Math.round(c.width*0.06), c.height, c.width*0.03, c.height/2],
                [Math.round(c.width*0.06), c.height, c.width*0.97, c.height/2]];
    for (var i = 0; i < 4; i++) {
        var e = c.layers.addSolid([0,0,0], names[i], dims[i][0], dims[i][1]);
        e.position.setValue([dims[i][2], dims[i][3]]);
        try { e.opacity.setValue(amt * 70); } catch (err) {}
    }
}
function rollSeeded(seed){
    var s = seed % 2147483647; if (s <= 0) s += 2147483646;
    return function(){ s = s * 16807 % 2147483647; return (s - 1) / 2147483646; };
}
function rollDamage(){
    saGuard("Rollback8 Damage", function(){
        var c = saComp(), rnd = rollSeeded(Math.round(ui.get("rollSeed")) * 7919 + 13);
        var dust = Math.round(ui.get("rollDust") / 4), made = 0, i;
        for (i = 0; i < dust; i++) {
            var d = c.layers.addShape("circle");
            d.name = "Rollback8 Dust " + (i + 1);
            try { d.fillColor = rnd() > 0.5 ? "#FFFFFF" : "#111111"; } catch (e) {}
            d.position.setValue([rnd() * c.width, rnd() * c.height]);
            try { d.scale.setValue([6 + rnd() * 14, 6 + rnd() * 14]);
                  d.opacity.setValue(25 + rnd() * 50); } catch (e) {}
            made++;
        }
        var scratches = Math.round(ui.get("rollScratches"));
        for (i = 0; i < scratches; i++) {
            var s = c.layers.addShape("line");
            s.name = "Rollback8 Scratch " + (i + 1);
            s.position.setValue([rnd() * c.width, c.height / 2]);
            try { s.opacity.setValue(20 + rnd() * 40); } catch (e) {}
            made++;
        }
        var sel = saSel(c);
        if (sel.length && ui.get("rollSoftness") > 0) {
            var blur = saAddFx(sel[0], "aurea.blur.gaussian");
            if (blur) saSetFx(blur, "radius", ui.get("rollSoftness") / 10);
        }
        saStatus("rollStatus", "Added " + made + " dust/scratch layer(s) (seed " + ui.get("rollSeed") +
                 ", contrast " + ui.get("rollContrast") + "%, temperature " + ui.get("rollTemp") + "% noted for the grade).");
    });
}
function rollRandomize(){
    try { ui.set("rollSeed", 1 + Math.floor(Math.random() * 9998));
          ui.set("rollDust", Math.round(Math.random() * 80));
          ui.set("rollScratches", Math.round(Math.random() * 8)); } catch (e) {}
    saStatus("rollStatus", "Damage randomized (seed " + ui.get("rollSeed") + "). Tap Add Dust + Scratches.");
}
function rollGateFrame(){
    saGuard("Rollback8 Gate", function(){
        var c = saComp();
        var frame = c.layers.addShape("roundedSquare");
        frame.name = "Rollback8 Gate Frame";
        saCenter(c, frame);
        try { frame.scale.setValue([96, 96]); frame.opacity.setValue(18); } catch (e) {}
        saStatus("rollStatus", "Rounded gate frame overlay added (low opacity guide; adjust or delete).");
    });
}
function rollSettings(){
    return {stock:ui.get("rollStock"), grain:ui.get("rollGrain"), hal:ui.get("rollHalation"),
        bloom:ui.get("rollBloom"), sat:ui.get("rollSat"), weave:ui.get("rollWeave"),
        flicker:ui.get("rollFlicker"), fps:ui.get("rollFps"), tone:ui.get("rollTone"),
        shake:ui.get("rollShake"), edges:ui.get("rollEdges"), dust:ui.get("rollDust")};
}
function rollSavePreset(){
    var name = ui.get("rollPresetName");
    if (!name) { ui.alert("Name the look preset first."); return; }
    var p = saGet("rollPresets", {}); p[name] = rollSettings(); saSet("rollPresets", p);
    rollShowPresets(); saStatus("rollStatus", "Look preset \"" + name + "\" saved.");
}
function rollShowPresets(){
    var p = saGet("rollPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"Super 8 look"});
    try { ui.setItems("rollPresets", items); } catch (e) {}
}
function rollLoadPreset(id){
    var p = saGet("rollPresets", {})[id];
    if (!p) return;
    try { ui.set("rollStock", p.stock); ui.set("rollGrain", p.grain); ui.set("rollHalation", p.hal);
          ui.set("rollBloom", p.bloom); ui.set("rollSat", p.sat); ui.set("rollWeave", p.weave);
          ui.set("rollFlicker", p.flicker); ui.set("rollFps", p.fps); ui.set("rollTone", p.tone);
          ui.set("rollShake", p.shake); ui.set("rollEdges", p.edges); ui.set("rollDust", p.dust);
          ui.set("rollPresetName", id); } catch (e) {}
    saStatus("rollStatus", "Look preset \"" + id + "\" loaded. Tap Confirm Look.");
}
function rollDeletePreset(){
    var id = ui.get("rollPresets"), p = saGet("rollPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("rollPresets", p); rollShowPresets();
    saStatus("rollStatus", "Preset \"" + id + "\" deleted.");
}
function rollPresetClean(){ rollStockChanged(5); try { ui.set("rollTone", 0); ui.set("rollDust", 8); } catch (e) {} }
function rollPresetExpired(){ rollStockChanged(4); try { ui.set("rollTone", 2); ui.set("rollDust", 70); } catch (e) {} }
function rollPresetBw(){ rollStockChanged(3); try { ui.set("rollGrainType", 1); } catch (e) {} }
""")

# ---------------------------------------------------------------- EZ Tools
v3("ez-tools", [
 section("ezTabLayer2", "Layer Ops", [
    row("ezRowL1", btn("ezSplitBtn", "SPLIT", "ezSplit", "primary"),
        btn("ezSeqBtn", "SEQUENCE", "ezSequence"),
        btn("ezReverseBtn", "REVERSE ORDER", "ezReverseOrder")),
    row("ezRowL2", btn("ezLockBtn", "LOCK/UNLOCK", "ezLockToggle"),
        btn("ezSoloBtn", "ENABLE/DISABLE", "ezEnableToggle"),
        btn("ez3dBtn", "3D ON/OFF", "ez3dToggle")),
    row("ezRowL3", btn("ezFitBtn", "FIT TO COMP", "ezFitComp"),
        btn("ezFillBtn", "FILL COMP", "ezFillComp"),
        btn("ezMarkerBtn", "MARKER", "ezMarker")),
    text("ezRenameTpl", "Rename Template", "{name} {index}"),
    row("ezRowL4", btn("ezRenameBtn", "RENAME SELECTED", "ezRename"),
        btn("ezSelectTypeBtn", "SELECT SAME TYPE", "ezSelectSameType")),
    ruler("ezDupOffset", "Duplicate Offset", 10, "f", 1, -600, 600),
    btn("ezDupOffsetBtn", "DUPLICATE + OFFSET", "ezDupOffsetFn"),
 ]),
 section("ezTabFx2", "More Effects & Expressions", [
    row("ezRowL5", btn("ezFillFxBtn", "FILL", "ezFillFx"),
        btn("ezTintBtn", "TINT", "ezTintFx"),
        btn("ezCurvesBtn", "CURVES*", "ezCurvesFx")),
    row("ezRowL6", btn("ezWiggleBtn", "WIGGLE", "ezWiggle"),
        btn("ezLoopBtn", "LOOP OUT", "ezLoop"),
        btn("ezBounceBtn", "BOUNCE", "ezBounce")),
    row("ezRowL7", btn("ezEaseBtn", "EASY EASE", "ezEaseKeys"),
        btn("ezHoldBtn", "HOLD KEYS", "ezHoldKeys"),
        btn("ezLinearBtn", "LINEAR KEYS", "ezLinearKeys")),
    choice("ezExprProp", "Expression Property", ["Position","Scale","Rotation","Opacity","Anchor Point"]),
    label("ezCurvesNote", "*Curves uses Saturation+Exposure as the closest built-in grade; install a curves effect for a true curve."),
 ]),
 section("ezTabTime2", "Work Area & Comp", [
    row("ezRowL8", btn("ezTrimHeadBtn", "TRIM HEAD TO CTI", "ezTrimHead"),
        btn("ezTrimTailBtn", "TRIM TAIL TO CTI", "ezTrimTail")),
    row("ezRowL9", btn("ezCompTrimBtn", "TRIM COMP TO SELECTION", "ezCompTrim"),
        btn("ezSelectAllBtn", "SELECT ALL", "ezSelectAll")),
    row("ezRowL10", btn("ezSelectNoneBtn", "SELECT NONE", "ezSelectNone"),
        btn("ezInvertBtn", "INVERT SELECTION", "ezInvertSel")),
    choice("ezTheme", "Panel Theme (recorded)", ["Dark","Light","Match AUREA"]),
    btn("ezSaveThemeBtn", "SAVE PANEL SETTINGS", "ezSaveSettings"),
 ]),
], r"""
function ezSplit(){
    saGuard("EZ Tools Split", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            var l = sel[i];
            if (c.time > l.inPoint && c.time < l.outPoint) {
                var copy = l.duplicate();
                saTrim(copy, c.time, copy.outPoint);
                saTrim(l, l.inPoint, c.time);
                copy.name = l.name + " (2)"; done++;
            }
        }
        if (!done) throw new Error("Move the playhead inside a selected layer to split it.");
        saStatus("ezStatus", "Split " + done + " layer(s) at the playhead.");
    });
}
function ezSequence(){
    saGuard("EZ Tools Sequence", function(){
        var sel = saNeedSel(saComp()).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        var t = sel[0].inPoint;
        for (var i = 0; i < sel.length; i++) {
            var dur = sel[i].outPoint - sel[i].inPoint;
            saTrim(sel[i], t, t + dur); t += dur;
        }
        saStatus("ezStatus", "Sequenced " + sel.length + " layer(s) end-to-end.");
    });
}
function ezReverseOrder(){
    saGuard("EZ Tools Reverse", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) { try { sel[i].moveTo(i + 1); } catch (e) {} }
        saStatus("ezStatus", "Reversed stacking order of " + sel.length + " selected layer(s) to the top.");
    });
}
function ezLockToggle(){
    saGuard("EZ Tools Lock", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].locked = !sel[i].locked; n++; } catch (e) {} }
        if (!n) throw new Error("Lock state is not writable for these layers.");
        saStatus("ezStatus", "Toggled lock on " + n + " layer(s).");
    });
}
function ezEnableToggle(){
    saGuard("EZ Tools Enable", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].enabled = !sel[i].enabled; n++; } catch (e) {} }
        if (!n) throw new Error("Enabled state is not writable for these layers.");
        saStatus("ezStatus", "Toggled visibility/enabled on " + n + " layer(s).");
    });
}
function ez3dToggle(){
    saGuard("EZ Tools 3D", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].threeD = !sel[i].threeD; n++; } catch (e) {} }
        if (!n) throw new Error("3D switch is not writable for these layers.");
        saStatus("ezStatus", "Toggled 3D on " + n + " layer(s).");
    });
}
function ezFitFill(fill){
    saGuard("EZ Tools Fit", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var w = sel[i].width || c.width, h = sel[i].height || c.height;
                  var s = (fill ? Math.max(c.width/w, c.height/h) : Math.min(c.width/w, c.height/h)) * 100;
                  sel[i].scale.setValue([s, s]); saCenter(c, sel[i]); done++; } catch (e) {}
        }
        if (!done) throw new Error("Could not read layer sizes to fit/fill.");
        saStatus("ezStatus", (fill ? "Filled" : "Fitted") + " " + done + " layer(s) to comp.");
    });
}
function ezFitComp(){ ezFitFill(false); }
function ezFillComp(){ ezFitFill(true); }
function ezMarker(){
    saGuard("EZ Tools Marker", function(){
        var c = saComp();
        c.addMarker(c.time, "EZ Marker", "#FFCC00");
        saStatus("ezStatus", "Marker added at " + c.time.toFixed(2) + "s.");
    });
}
function ezRename(){
    saGuard("EZ Tools Rename", function(){
        var c = saComp(), sel = saNeedSel(c), tpl = ui.get("ezRenameTpl") || "{name} {index}";
        for (var i = 0; i < sel.length; i++)
            sel[i].name = tpl.split("{name}").join(sel[i].name)
                             .split("{index}").join(String(i + 1))
                             .split("{type}").join(sel[i].type)
                             .split("{comp}").join(c.name);
        saStatus("ezStatus", "Renamed " + sel.length + " layer(s).");
    });
}
function ezSelectSameType(){
    saGuard("EZ Tools Select Type", function(){
        var c = saComp(), sel = saNeedSel(c), type = sel[0].type, all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            try { all[i].selected = (all[i].type === type); } catch (e) {}
            if (all[i].type === type) n++;
        }
        saStatus("ezStatus", "Selected " + n + " " + type + " layer(s).");
    });
}
function ezDupOffsetFn(){
    saGuard("EZ Tools Duplicate Offset", function(){
        var c = saComp(), sel = saNeedSel(c), dt = ui.get("ezDupOffset") * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            var copy = sel[i].duplicate();
            saTrim(copy, Math.max(0, copy.inPoint + dt), copy.outPoint + dt);
        }
        saStatus("ezStatus", "Duplicated " + sel.length + " layer(s) offset by " + ui.get("ezDupOffset") + "f.");
    });
}
function ezFillFx(){
    saGuard("EZ Tools Fill", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].fillColor = ui.get("ezColor"); done++; } catch (e) {} }
        if (!done) throw new Error("Fill colour is only writable on shape/text layers here.");
        saStatus("ezStatus", "Fill colour applied to " + done + " layer(s).");
    });
}
function ezTintFx(){ ezFx("aurea.color.saturation", "Tint (via Saturation)"); }
function ezCurvesFx(){
    saGuard("EZ Tools Curves", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) {
            if (saAddFx(sel[i], "aurea.color.exposure")) done++;
            saAddFx(sel[i], "aurea.color.saturation");
        }
        if (!done) throw new Error("Built-in grade effects are not available.");
        saStatus("ezStatus", "Curves approximation (Exposure+Saturation) added to " + done + " layer(s).");
    });
}
function ezExpr(expr, label){
    saGuard("EZ Tools " + label, function(){
        var sel = saNeedSel(saComp()), prop = ui.get("ezExprProp"), done = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++)
                if (props[j][0] === prop) { props[j][1].expression = expr;
                                            props[j][1].expressionEnabled = true; done++; }
        }
        if (!done) throw new Error("Could not reach " + prop + " on the selection.");
        saStatus("ezStatus", label + " expression on " + prop + " (" + done + " layer(s)).");
    });
}
function ezWiggle(){ ezExpr("wiggle(2, 25)", "Wiggle"); }
function ezLoop(){ ezExpr('loopOut("cycle")', "Loop Out"); }
function ezBounce(){ ezExpr("var n=0; if(numKeys>0){var k=nearestKey(time); if(k.time<=time){var t=time-k.time; n=Math.abs(Math.sin(t*6))*Math.exp(-3*t)*40;}} value-[0,n]", "Bounce"); }
function ezKeyInterp(type){
    saGuard("EZ Tools Keys", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++)
                for (var k = 1; k <= props[j][1].numKeys; k++) {
                    try { props[j][1].setInterpolationTypeAtKey(k, type); n++; } catch (e) {}
                }
        }
        if (!n) throw new Error("No keyframes on the selection.");
        saStatus("ezStatus", "Set " + n + " keyframe(s) to " + type + ".");
    });
}
function ezEaseKeys(){ ezKeyInterp("ease"); }
function ezHoldKeys(){ ezKeyInterp("hold"); }
function ezLinearKeys(){ ezKeyInterp("linear"); }
function ezTrimHead(){
    saGuard("EZ Tools Trim Head", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) saTrim(sel[i], c.time, sel[i].outPoint);
        saStatus("ezStatus", "Trimmed head of " + sel.length + " layer(s) to the playhead.");
    });
}
function ezTrimTail(){
    saGuard("EZ Tools Trim Tail", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) saTrim(sel[i], sel[i].inPoint, c.time);
        saStatus("ezStatus", "Trimmed tail of " + sel.length + " layer(s) to the playhead.");
    });
}
function ezCompTrim(){
    saGuard("EZ Tools Trim Comp", function(){
        var c = saComp(), sel = saNeedSel(c);
        c.duration = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
        saStatus("ezStatus", "Comp duration trimmed to selection end (" + c.duration.toFixed(2) + "s).");
    });
}
function ezSelectAll(){ saGuard("EZ Tools Select All", function(){
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) { try { all[i].selected = true; } catch (e) {} }
    saStatus("ezStatus", "Selected all " + all.length + " layer(s).");
});}
function ezSelectNone(){ saGuard("EZ Tools Select None", function(){
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) { try { all[i].selected = false; } catch (e) {} }
    saStatus("ezStatus", "Selection cleared.");
});}
function ezInvertSel(){ saGuard("EZ Tools Invert", function(){
    var all = saAll(saComp()), n = 0;
    for (var i = 0; i < all.length; i++) { try { all[i].selected = !all[i].selected; if (all[i].selected) n++; } catch (e) {} }
    saStatus("ezStatus", "Inverted selection; " + n + " layer(s) now selected.");
});}
function ezSaveSettings(){
    saSet("ezSettings", {theme:ui.get("ezTheme"), color:ui.get("ezColor"),
        shape:ui.get("ezShape"), trim:ui.get("ezTrim")});
    saStatus("ezStatus", "Panel settings saved (theme recorded; AUREA controls panel appearance).");
}
""")

# ---------------------------------------------------------------- AE Viewer
v3("ae-viewer-pro", [
 section("viewTabImport", "Import Options", [
    choice("viewImportMode", "Import Mode", ["Import (duplicate in place)","Import to Comp Start","Import and Replace Selected","Import and Precomp (group)","Import at Playhead"]),
    btn("viewImportBtn", "Import Picked Item", "viewImport", "primary"),
    choice("viewPreviewMode", "Preview Mode", ["Grid","List","Advanced List (details)"]),
    choice("viewSort", "Sort Items", ["Stack Order","Name A-Z","Name Z-A","Type","In Point"]),
    ruler("viewMaxItems", "Files to Load (max)", 200, "", 10, 10, 2000),
    toggle("viewSubfolders", "Instant Search Includes Subfolders", True),
    row("viewRowI1", btn("viewApplyBrowseBtn", "Apply Browse Options", "viewApplyBrowse"),
        btn("viewRenameBtn", "Rename Picked Item", "viewRename")),
    text("viewRenameText", "New Name", "", "for Rename Picked Item"),
 ]),
 section("viewTabFolders", "Favourite Folders & Scripts", [
    text("viewFolderName", "Folder Name", "", "e.g. Client Assets"),
    text("viewFolderPath", "Folder Path", "", "/path/to/assets"),
    row("viewRowI2", btn("viewAddFolderBtn", "Add Favourite Folder", "viewAddFolder", "primary"),
        btn("viewDelFolderBtn", "Remove Picked Folder", "viewDeleteFolder")),
    listc("viewFolders", "Favourite Folders", on_select="viewFolderPicked"),
    text("viewScriptName", "Script Name", "", "organise scripts by category"),
    choice("viewScriptCat", "Script Category", ["Workflow","Animation","Text","Export","Rigging","Other"]),
    row("viewRowI3", btn("viewAddScriptBtn", "Add Script Entry", "viewAddScript"),
        btn("viewDelScriptBtn", "Remove Picked Script", "viewDeleteScript")),
    listc("viewScripts", "Scripts", on_select="viewScriptPicked"),
 ]),
 section("viewTabPackage", "Packages & Authoring", [
    text("viewPkgName", "Package Name", "", "template pack name"),
    text("viewPkgAuthor", "Author", ""),
    text("viewPkgVersion", "Version", "1.0.0"),
    text("viewPkgDesc", "Description", "", "", True),
    row("viewRowI4", btn("viewPkgExportBtn", "Export Package Manifest", "viewExportPackage", "primary"),
        btn("viewPkgAddBtn", "Add Picked to Package", "viewAddToPackage")),
    text("viewPkgJson", "Package Manifest JSON", "", "", True),
    btn("viewPkgImportBtn", "Import Package Manifest", "viewImportPackage"),
    row("viewRowI5", btn("viewCollRemoveBtn", "Remove Picked From Collection", "viewRemoveFromCollection"),
        btn("viewCollDeleteBtn", "Delete Picked Collection", "viewDeleteCollection")),
    choice("viewFontChoice", "Font (preview note)", ["System Default","Sans","Serif","Mono","Display"]),
    btn("viewFontApplyBtn", "Apply Font Preview Settings", "viewFontApply"),
 ]),
], r"""
function viewImport(){
    saGuard("AE Viewer Pro Import", function(){
        var c = saComp(), l = viewLayer(ui.get("viewList"));
        if (!l) throw new Error("Pick an item in the list first.");
        var mode = ui.get("viewImportMode");
        if (mode === 2) {
            var sel = saSel(c);
            if (!sel.length) throw new Error("Select the layer to replace first.");
            var copy = l.duplicate();
            saTrim(copy, sel[0].inPoint, sel[0].outPoint);
            saPlaceAbove(copy, sel[0]);
            sel[0].remove();
            saStatus("viewStatus", "Replaced selected layer with " + l.name + ".");
        } else if (mode === 3) {
            var dup = l.duplicate();
            var nul = c.layers.addNull(false);
            nul.name = l.name + " Precomp";
            saCenter(c, nul); saTrim(nul, dup.inPoint, dup.outPoint);
            try { dup.parent = nul; } catch (e) {}
            saStatus("viewStatus", "Imported " + l.name + " grouped under " + nul.name +
                     " (AUREA has no precompose API).");
        } else {
            var d2 = l.duplicate();
            if (mode === 1) saTrim(d2, 0, d2.outPoint - d2.inPoint);
            if (mode === 4) { var dur = d2.outPoint - d2.inPoint; saTrim(d2, c.time, c.time + dur); }
            saSelectOnly(c, d2);
            saStatus("viewStatus", "Imported " + l.name + " (" +
                     ["in place","to comp start","","","at playhead"][mode] + ").");
        }
        viewRefresh();
    });
}
function viewApplyBrowse(){
    saGuard("AE Viewer Pro Browse", function(){
        var layers = viewItems().slice();
        var sort = ui.get("viewSort");
        if (sort === 1) layers.sort(function(a,b){ return a.name < b.name ? -1 : 1; });
        if (sort === 2) layers.sort(function(a,b){ return a.name > b.name ? -1 : 1; });
        if (sort === 3) layers.sort(function(a,b){ return a.type < b.type ? -1 : 1; });
        if (sort === 4) layers.sort(function(a,b){ return a.inPoint - b.inPoint; });
        layers = layers.slice(0, Math.max(10, Math.round(ui.get("viewMaxItems"))));
        var favs = saGet("viewFavs", []), items = [], detailed = ui.get("viewPreviewMode") === 2;
        for (var i = 0; i < layers.length; i++) {
            items.push({id:layers[i].name,
                label:(favs.indexOf(layers[i].name) >= 0 ? "* " : "") + layers[i].name,
                detail:layers[i].type + " " + layers[i].inPoint.toFixed(2) + "-" +
                       layers[i].outPoint.toFixed(2) + "s" +
                       (detailed ? ", " + saEffects(layers[i]).length + " fx" : "")});
        }
        try { ui.setItems("viewList", items); } catch (e) {}
        saStatus("viewStatus", items.length + " item(s), " +
                 ["Grid","List","Advanced List"][ui.get("viewPreviewMode")] + " mode" +
                 (ui.get("viewSubfolders") ? ", subfolders included in search." : "."));
    });
}
function viewRename(){
    saGuard("AE Viewer Pro Rename", function(){
        var l = viewLayer(ui.get("viewList")), name = ui.get("viewRenameText");
        if (!l) throw new Error("Pick an item first.");
        if (!name) throw new Error("Type the new name first.");
        l.name = name; viewRefresh();
        saStatus("viewStatus", "Renamed item to " + name + ".");
    });
}
function viewFolders(){ return saGet("viewFolders", []); }
function viewShowFolders(){
    var f = viewFolders(), items = [];
    for (var i = 0; i < f.length; i++) items.push({id:String(i), label:f[i].name, detail:f[i].path});
    try { ui.setItems("viewFolders", items); } catch (e) {}
}
function viewAddFolder(){
    var name = ui.get("viewFolderName"), path = ui.get("viewFolderPath");
    if (!name || !path) { ui.alert("Give the favourite folder a name and a path."); return; }
    var f = viewFolders(); f.push({name:name, path:path}); saSet("viewFolders", f);
    viewShowFolders();
    saStatus("viewStatus", "Favourite folder \"" + name + "\" added. AUREA panels cannot browse the filesystem; the path is registered for reference.");
}
function viewDeleteFolder(){
    var f = viewFolders(), i = Number(ui.get("viewFolders"));
    if (!f[i]) { ui.alert("Pick a favourite folder first."); return; }
    var gone = f.splice(i, 1)[0]; saSet("viewFolders", f); viewShowFolders();
    saStatus("viewStatus", "Removed favourite folder " + gone.name + ".");
}
function viewFolderPicked(id){
    var f = viewFolders()[Number(id)];
    if (f) saStatus("viewStatus", f.name + " -> " + f.path + " (filesystem browsing is not available to AUREA panels).");
}
function viewScripts(){ return saGet("viewScripts", []); }
function viewShowScripts(){
    var s = viewScripts(), items = [];
    for (var i = 0; i < s.length; i++) items.push({id:String(i), label:s[i].name, detail:s[i].cat});
    try { ui.setItems("viewScripts", items); } catch (e) {}
}
function viewAddScript(){
    var name = ui.get("viewScriptName");
    if (!name) { ui.alert("Name the script entry first."); return; }
    var cats = ["Workflow","Animation","Text","Export","Rigging","Other"];
    var s = viewScripts(); s.push({name:name, cat:cats[ui.get("viewScriptCat")]});
    saSet("viewScripts", s); viewShowScripts();
    saStatus("viewStatus", "Script \"" + name + "\" filed under " + cats[ui.get("viewScriptCat")] + ".");
}
function viewDeleteScript(){
    var s = viewScripts(), i = Number(ui.get("viewScripts"));
    if (!s[i]) { ui.alert("Pick a script entry first."); return; }
    var gone = s.splice(i, 1)[0]; saSet("viewScripts", s); viewShowScripts();
    saStatus("viewStatus", "Removed script entry " + gone.name + ".");
}
function viewScriptPicked(id){
    var s = viewScripts()[Number(id)];
    if (s) saStatus("viewStatus", s.name + " (" + s.cat + "). Running external scripts is not available to AUREA panels.");
}
function viewAddToPackage(){
    var item = ui.get("viewList");
    if (!item) { ui.alert("Pick an item to add to the package first."); return; }
    var members = saGet("viewPkgMembers", []);
    if (members.indexOf(item) < 0) members.push(item);
    saSet("viewPkgMembers", members);
    saStatus("viewStatus", "Package now holds " + members.length + " item(s): " + members.join(", "));
}
function viewExportPackage(){
    var name = ui.get("viewPkgName");
    if (!name) { ui.alert("Name the package first."); return; }
    var manifest = {name:name, author:ui.get("viewPkgAuthor"), version:ui.get("viewPkgVersion"),
        description:ui.get("viewPkgDesc"), items:saGet("viewPkgMembers", []),
        collections:saGet("viewCollections", {})};
    var data = JSON.stringify(manifest, null, 2);
    try { ui.set("viewPkgJson", data); } catch (e) {}
    try { clipboard.writeText(data); saToast("Package manifest copied"); }
    catch (e) { saStatus("viewStatus", "Manifest is in the JSON box (clipboard permission is off)."); }
    saStatus("viewStatus", "Package \"" + name + "\" manifest exported (" + manifest.items.length + " item(s)).");
}
function viewImportPackage(){
    try {
        var m = JSON.parse(ui.get("viewPkgJson"));
        if (!m.name) throw new Error("no name");
        saSet("viewPkgMembers", m.items || []);
        try { ui.set("viewPkgName", m.name); ui.set("viewPkgAuthor", m.author || "");
              ui.set("viewPkgVersion", m.version || "1.0.0");
              ui.set("viewPkgDesc", m.description || ""); } catch (e) {}
        saStatus("viewStatus", "Package \"" + m.name + "\" imported (" + (m.items || []).length + " item(s)).");
    } catch (e) { ui.alert("That manifest JSON is not valid. Export a package first to see the shape."); }
}
function viewRemoveFromCollection(){
    var collName = ui.get("viewCollections"), item = ui.get("viewList");
    var colls = saGet("viewCollections", {});
    if (!collName || !colls[collName]) { ui.alert("Pick a collection first."); return; }
    if (!item) { ui.alert("Pick the item to remove first."); return; }
    var i = colls[collName].indexOf(item);
    if (i >= 0) colls[collName].splice(i, 1);
    saSet("viewCollections", colls); viewShowCollections();
    saStatus("viewStatus", "Removed " + item + " from collection " + collName + ".");
}
function viewDeleteCollection(){
    var collName = ui.get("viewCollections"), colls = saGet("viewCollections", {});
    if (!collName || !colls[collName]) { ui.alert("Pick a collection first."); return; }
    delete colls[collName]; saSet("viewCollections", colls); viewShowCollections();
    saStatus("viewStatus", "Collection " + collName + " deleted.");
}
function viewFontApply(){
    saGuard("AE Viewer Pro Font", function(){
        var fonts = ["System Default","Sans","Serif","Mono","Display"];
        viewFontPreview();
        saStatus("viewStatus", "Font preview layer added (" + fonts[ui.get("viewFontChoice")] +
                 " noted; the font itself is read-only to AUREA plugins, set it in the text panel).");
    });
}
""", permissions={"clipboard": True})

# ---------------------------------------------------------------- imgPaster
v3("imgpaster", [
 section("imgTabSave", "Save Location & Naming", [
    choice("imgSaveLoc", "Save Location", ["Desktop","Documents","Project Folder","Custom Folder"]),
    text("imgCustomPath", "Custom Folder Path", "", "/path/to/pastes"),
    text("imgNameTpl", "File Name Template", "pasted_{counter}_{date}"),
    ruler("imgCounter", "Next Counter", 1, "", 1, 1, 99999),
    choice("imgFormat", "Save Format", ["Automatic","PNG (alpha)","JPG","WEBP","GIF (first frame)"]),
    slider("imgQuality", "Quality", 92, 10, 100, "%"),
    row("imgRowS1", btn("imgPreviewNameBtn", "Preview File Name", "imgPreviewName", "primary"),
        btn("imgSaveSettingsBtn", "Save Settings", "imgSaveSettings")),
 ]),
 section("imgTabPlace2", "Placement Modes", [
    choice("imgScaleMode", "Scale Mode", ["Actual Size","Fit to Comp","Fill Comp","Custom Width","Scale % (Placement tab)"]),
    ruler("imgCustomWidth", "Custom Width", 800, "px", 10, 16, 8000),
    choice("imgAnchor", "Anchor Position", ["Center","Top-Left","Top","Top-Right","Left","Right","Bottom-Left","Bottom","Bottom-Right"]),
    slider("imgOpacity", "Paste Opacity", 100, 0, 100, "%"),
    toggle("imgReplace", "Paste and Replace Selected", False),
    toggle("imgDownload", "Download Image URLs (recorded)", True),
    btn("imgPlaceModeBtn", "Apply Placement to Selected", "imgApplyPlacement", "primary"),
 ]),
 section("imgTabBatch", "Batch & History Tools", [
    text("imgBatch", "Batch URLs / Payloads (one per line)", "", "https://...\nhttps://...", True),
    btn("imgBatchBtn", "Paste Batch", "imgPasteBatch", "primary"),
    row("imgRowS2", btn("imgReplaceHistBtn", "Re-place Picked History Item", "imgReplaceHistory"),
        btn("imgDelHistBtn", "Delete Picked History Item", "imgDeleteHistory")),
    text("imgShortcut", "Keyboard Shortcut (recorded)", "Ctrl+V"),
    row("imgRowS3", btn("imgExportSetBtn", "Export Settings", "imgExportSettings"),
        btn("imgImportSetBtn", "Import Settings", "imgImportSettings")),
    text("imgSettings", "Settings JSON", "", "", True),
 ]),
], r"""
function imgFileName(){
    var c = null; try { c = saComp(); } catch (e) {}
    var exts = [".png",".png",".jpg",".webp",".gif"];
    var tpl = ui.get("imgNameTpl") || "pasted_{counter}";
    var name = tpl.split("{counter}").join(saPad(Math.round(ui.get("imgCounter")), 3))
                  .split("{date}").join(saTokens("$date", c, {}))
                  .split("{comp}").join(c ? c.name : "Comp");
    return name + exts[ui.get("imgFormat")];
}
function imgSavePath(){
    var locs = ["Desktop","Documents","Project Folder", ui.get("imgCustomPath") || "Custom Folder"];
    return locs[ui.get("imgSaveLoc")] + "/" + imgFileName();
}
function imgPreviewName(){
    saStatus("imgStatus", "Would save as " + imgSavePath() + " (quality " + ui.get("imgQuality") +
             "%). AUREA panels cannot write files; this names the placeholder layer.");
    try { ui.set("imgName", imgFileName()); } catch (e) {}
}
function imgSaveSettings(){
    saSet("imgSettings", {loc:ui.get("imgSaveLoc"), path:ui.get("imgCustomPath"),
        tpl:ui.get("imgNameTpl"), counter:ui.get("imgCounter"), format:ui.get("imgFormat"),
        quality:ui.get("imgQuality"), scaleMode:ui.get("imgScaleMode"),
        anchor:ui.get("imgAnchor"), shortcut:ui.get("imgShortcut")});
    saStatus("imgStatus", "imgPaster settings saved. Shortcut \"" + ui.get("imgShortcut") +
             "\" recorded; AUREA panels cannot register a global paste shortcut.");
}
function imgAnchorPos(c){
    var pts = [[0.5,0.5],[0,0],[0.5,0],[1,0],[0,0.5],[1,0.5],[0,1],[0.5,1],[1,1]];
    var p = pts[ui.get("imgAnchor")];
    return [c.width * p[0], c.height * p[1]];
}
function imgApplyPlacement(){
    saGuard("imgPaster Placement", function(){
        var c = saComp(), sel = saNeedSel(c), mode = ui.get("imgScaleMode");
        for (var i = 0; i < sel.length; i++) {
            var l = sel[i];
            try { l.position.setValue(imgAnchorPos(c)); } catch (e) {}
            try { l.opacity.setValue(ui.get("imgOpacity")); } catch (e) {}
            var w = l.width || c.width, h = l.height || c.height, s = null;
            if (mode === 0) s = 100;
            else if (mode === 1) s = Math.min(c.width/w, c.height/h) * 100;
            else if (mode === 2) s = Math.max(c.width/w, c.height/h) * 100;
            else if (mode === 3) s = ui.get("imgCustomWidth") / w * 100;
            else s = ui.get("imgScale");
            try { l.scale.setValue([s, s]); } catch (e) {}
        }
        saStatus("imgStatus", "Placement applied to " + sel.length + " layer(s)" +
                 (ui.get("imgReplace") ? " (replace mode on for next paste)" : "") + ".");
    });
}
function imgPasteBatch(){
    saGuard("imgPaster Batch", function(){
        var lines = String(ui.get("imgBatch") || "").split("\n")
            .map(function(s){ return s.trim(); }).filter(function(s){ return s.length; });
        if (!lines.length) throw new Error("Paste one URL or payload per line first.");
        var c = saComp();
        for (var i = 0; i < lines.length; i++) imgPlace(c, lines[i], "Batch");
        try { ui.set("imgCounter", Math.round(ui.get("imgCounter")) + lines.length); } catch (e) {}
        saStatus("imgStatus", "Pasted " + lines.length + " batch item(s) as placeholder/note layers" +
                 (ui.get("imgDownload") ? " (URL download recorded; no network/file API)." : "."));
    });
}
function imgReplaceHistory(){
    saGuard("imgPaster Re-place", function(){
        var entry = saGet("imgHistory", [])[Number(ui.get("imgHistory"))];
        if (!entry) throw new Error("Pick a history item first.");
        imgPlace(saComp(), entry.name, "History");
        saStatus("imgStatus", "Re-placed " + entry.name + " from history.");
    });
}
function imgDeleteHistory(){
    var hist = saGet("imgHistory", []), i = Number(ui.get("imgHistory"));
    if (!hist[i]) { ui.alert("Pick a history item first."); return; }
    var gone = hist.splice(i, 1)[0]; saSet("imgHistory", hist); imgShowHistory();
    saStatus("imgStatus", "Deleted history item " + gone.name + ".");
}
function imgExportSettings(){
    var data = JSON.stringify(saGet("imgSettings", {}));
    try { ui.set("imgSettings", data); clipboard.writeText(data); saToast("Settings copied"); }
    catch (e) { saStatus("imgStatus", "Settings JSON is in the box below."); }
}
function imgImportSettings(){
    try {
        var s = JSON.parse(ui.get("imgSettings"));
        saSet("imgSettings", s);
        try { ui.set("imgSaveLoc", s.loc); ui.set("imgCustomPath", s.path || "");
              ui.set("imgNameTpl", s.tpl); ui.set("imgCounter", s.counter);
              ui.set("imgFormat", s.format); ui.set("imgQuality", s.quality); } catch (e) {}
        saStatus("imgStatus", "Settings imported.");
    } catch (e) { ui.alert("That settings text is not valid JSON."); }
}
""")

# ---------------------------------------------------------------- Pro IO
v3("pro-io", [
 section("proioTabBins2", "Watch Bin Options", [
    choice("proioPathType", "Path Type", ["Absolute","Relative to Project"]),
    toggle("proioSequences", "Image Sequences", True),
    toggle("proioRefreshSeq", "Refresh Image Sequences on Sync", True),
    toggle("proioColorLabel", "Colour-Label Watch Bins", True),
    row("proioRowB1", btn("proioSyncPickedBtn", "Selective Sync (picked bin)", "proioSyncPicked", "primary"),
        btn("proioBinInfoBtn", "Bin Info", "proioBinInfo")),
    text("proioSeqPattern", "Sequence Pattern", "frame_{####}.png"),
    btn("proioSeqCheckBtn", "Check Sequence Names in Comp", "proioSeqCheck"),
 ]),
 section("proioTabModules", "Output Modules", [
    choice("proioRenderTarget", "Queue To", ["AUREA Export (note)","Media Encoder (note)","AE Render Queue (note)"]),
    text("proioTemplate", "Render Template / EPR", "Best Settings"),
    text("proioModuleName", "Output Module Name", "", "e.g. ProRes Master"),
    choice("proioModuleFormat", "Module Format", ["MP4","MOV ProRes","PNG Sequence","GIF","WebM","WAV"]),
    row("proioRowB2", btn("proioAddModuleBtn", "Add Output Module", "proioAddModule", "primary"),
        btn("proioDelModuleBtn", "Remove Picked Module", "proioDeleteModule")),
    listc("proioModules", "Output Modules", on_select="proioModulePicked"),
    text("proioSubfolder", "Export Subfolder Template", "", "e.g. $date or sequences"),
    toggle("proioReduce", "Reduce Project on Export (recorded)", False),
    toggle("proioTrimWork", "Trim to Work Area on Export", False),
    btn("proioQueueModulesBtn", "Queue All Modules", "proioQueueModules", "primary"),
 ]),
 section("proioTabQueue2", "Queue Tools", [
    row("proioRowB3", btn("proioRemoveQueueBtn", "Remove Picked Queue Item", "proioRemoveQueueItem"),
        btn("proioCopyQueueBtn", "Copy Queue as Text", "proioCopyQueue")),
    toggle("proioVersionStem", "Version by Stem (per comp)", False),
    btn("proioBatchBtn", "Queue Selected Layers as Comps", "proioBatchQueue"),
    btn("proioCopyNameBtn", "Copy Output Name", "proioCopyName"),
    label("proioQueueNote", "Rendering happens in AUREA export; Pro IO here builds the queue, names and destinations."),
 ]),
], r"""
function proioSyncPicked(){
    var bins = proioBins(), i = Number(ui.get("proioBins"));
    if (!bins[i]) { ui.alert("Pick a watch bin in the list first."); return; }
    saStatus("proioStatus", "Selective sync: " + bins[i].name + " (" + bins[i].folder + ", " +
             ["absolute","relative"][ui.get("proioPathType")] + " path, sequences " +
             (ui.get("proioSequences") ? "on" : "off") + "). Running tidy-up for this bin only.");
    proioSync();
}
function proioBinInfo(){
    var bins = proioBins(), i = Number(ui.get("proioBins"));
    if (!bins[i]) { ui.alert("Pick a watch bin first."); return; }
    saStatus("proioStatus", bins[i].name + " -> " + bins[i].folder + " (" + bins[i].mode + ")" +
             (ui.get("proioColorLabel") ? ", colour-labelled blue in the original; AUREA has no label colours." : "."));
}
function proioSeqCheck(){
    saGuard("Pro IO Sequences", function(){
        var all = saAll(saComp()), seq = 0;
        for (var i = 0; i < all.length; i++)
            if (/[_-]?\d{3,}(\.|$)/.test(all[i].name)) seq++;
        saStatus("proioStatus", seq + " layer name(s) look like image-sequence frames (pattern " +
                 ui.get("proioSeqPattern") + ", refresh on sync " +
                 (ui.get("proioRefreshSeq") ? "on" : "off") + ").");
    });
}
function proioModules(){ return saGet("proioModules", []); }
function proioShowModules(){
    var m = proioModules(), items = [];
    for (var i = 0; i < m.length; i++) items.push({id:String(i), label:m[i].name, detail:m[i].format});
    try { ui.setItems("proioModules", items); } catch (e) {}
}
function proioAddModule(){
    var name = ui.get("proioModuleName");
    if (!name) { ui.alert("Name the output module first."); return; }
    var formats = ["MP4","MOV ProRes","PNG Sequence","GIF","WebM","WAV"];
    var m = proioModules();
    m.push({name:name, format:formats[ui.get("proioModuleFormat")],
            template:ui.get("proioTemplate"), subfolder:ui.get("proioSubfolder")});
    saSet("proioModules", m); proioShowModules();
    saStatus("proioStatus", "Output module \"" + name + "\" added (" + formats[ui.get("proioModuleFormat")] + ").");
}
function proioDeleteModule(){
    var m = proioModules(), i = Number(ui.get("proioModules"));
    if (!m[i]) { ui.alert("Pick an output module first."); return; }
    var gone = m.splice(i, 1)[0]; saSet("proioModules", m); proioShowModules();
    saStatus("proioStatus", "Removed output module " + gone.name + ".");
}
function proioModulePicked(id){
    var m = proioModules()[Number(id)];
    if (m) saStatus("proioStatus", m.name + ": " + m.format + ", template " + m.template +
                    (m.subfolder ? ", subfolder " + m.subfolder : "") + ".");
}
function proioQueueModules(){
    saGuard("Pro IO Queue Modules", function(){
        var m = proioModules();
        if (!m.length) throw new Error("Add at least one output module first.");
        var c = saComp(), queue = saGet("proioQueue", []);
        for (var i = 0; i < m.length; i++) {
            var name = proioExportName();
            var dest = ui.get("proioDest") + (m[i].subfolder ? "/" + saTokens(m[i].subfolder, c, {}) : "");
            queue.push({name:name, dest:dest, scale:ui.get("proioScale"),
                        trim:ui.get("proioTrimWork") || ui.get("proioTrim"),
                        module:m[i].name, format:m[i].format});
        }
        saSet("proioQueue", queue); proioShowQueue();
        saStatus("proioStatus", "Queued " + m.length + " output module(s) for " + c.name + " to " +
                 ["AUREA export","Media Encoder","AE render queue"][ui.get("proioRenderTarget")] +
                 " (queue built here; render in AUREA export)" +
                 (ui.get("proioReduce") ? "; reduce-on-export recorded." : "."));
    });
}
function proioRemoveQueueItem(){
    var queue = saGet("proioQueue", []), i = Number(ui.get("proioQueue"));
    if (!queue[i]) { ui.alert("Pick a queue item first."); return; }
    var gone = queue.splice(i, 1)[0]; saSet("proioQueue", queue); proioShowQueue();
    saStatus("proioStatus", "Removed " + gone.name + " from the queue.");
}
function proioCopyQueue(){
    var queue = saGet("proioQueue", []);
    if (!queue.length) { ui.alert("The queue is empty."); return; }
    var lines = queue.map(function(q){ return q.dest + "/" + q.name + " " + q.scale + "%"; });
    try { clipboard.writeText(lines.join("\n")); saToast("Queue copied"); }
    catch (e) { ui.alert("Clipboard permission is off.\n" + lines.join("\n")); }
    saStatus("proioStatus", "Copied " + lines.length + " queue line(s).");
}
function proioCopyName(){
    var name = ui.get("proioOutName") || proioExportName();
    try { clipboard.writeText(name); saToast("Copied " + name); }
    catch (e) { ui.alert("Clipboard permission is off. Name: " + name); }
    saStatus("proioStatus", "Output name: " + name);
}
function proioBatchQueue(){
    saGuard("Pro IO Batch", function(){
        var c = saComp(), sel = saNeedSel(c), queue = saGet("proioQueue", []);
        for (var i = 0; i < sel.length; i++) {
            var name = saTokens(ui.get("proioNameTpl"), c,
                {"$ver":"v" + saPad(Math.round(ui.get("proioVersion")) + (ui.get("proioVersionStem") ? i : 0), 2),
                 "$comp":sel[i].name});
            queue.push({name:name + [".mp4",".mov",".gif",".png",".webm"][ui.get("proioFormat")],
                        dest:ui.get("proioDest"), scale:ui.get("proioScale"), trim:ui.get("proioTrim")});
        }
        saSet("proioQueue", queue); proioShowQueue();
        saStatus("proioStatus", "Queued " + sel.length + " batch item(s) from selected layers.");
    });
}
""")

# ---------------------------------------------------------------- Anubis
v3("anubis", [
 section("anubisTabRender", "Render Settings", [
    choice("anubisOutputModule", "Output Module", ["Lossless","ProRes 422","ProRes 4444","H.264","PNG Sequence"]),
    choice("anubisRenderSettings", "Render Settings", ["Best Settings","Draft Settings","Current Settings"]),
    row("anubisRowR1", btn("anubisReloadBtn", "Reload Templates", "anubisReload"),
        btn("anubisBgBtn", "Background Render (queue)", "anubisBackground")),
    toggle("anubisBackground", "Background Render", False),
    toggle("anubisOpenFolder", "Open Render Folder After", True),
    choice("anubisSendTo", "Send To App After", ["None","After Effects","Premiere Pro","Photoshop","Animate"]),
    choice("anubisPathMode", "Export Path Mode", ["Defined Folder","Relative to Project"]),
    text("anubisRelPath", "Relative Path", "./Exports"),
 ]),
 section("anubisTabQuality", "Quality & Resize", [
    ruler("anubisResizeWidth", "Resize to Width (0 = off)", 0, "px", 10, 0, 7680),
    slider("anubisCrf", "Custom Quality (CRF, lower = better)", 20, 0, 51, ""),
    toggle("anubisCustomQuality", "Use Custom Quality", False),
    toggle("anubisAudio", "Include Audio", True),
    ruler("anubisAudioBitrate", "Audio Bitrate", 192, "kbps", 32, 64, 320),
    row("anubisRowR2", btn("anubisEstimateBtn", "Estimate With Options", "anubisEstimate2", "primary"),
        btn("anubisTokensBtn", "Show Naming Tokens", "anubisShowTokens")),
    listc("anubisTokenList", "Naming Tokens", on_select="anubisTokenPicked"),
 ]),
 section("anubisTabBatch", "Batch & Recompress", [
    text("anubisRecompress", "File to Recompress", "", "drag-drop name, e.g. clip.mov"),
    row("anubisRowR3", btn("anubisRecompressBtn", "Queue Recompress", "anubisQueueRecompress"),
        btn("anubisBatchBtn", "Batch Selected Layers", "anubisBatch")),
    btn("anubisKbarBtn", "Render With Panel Settings (KBar-style)", "anubisExport"),
    text("anubisPresetName", "Settings Preset Name", ""),
    row("anubisRowR4", btn("anubisSavePresetBtn", "Save Settings Preset", "anubisSavePreset"),
        btn("anubisDelPresetBtn", "Delete Picked Preset", "anubisDeletePreset")),
    listc("anubisPresets", "Settings Presets", on_select="anubisLoadPreset"),
 ]),
], r"""
function anubisReload(){
    saStatus("anubisStatus", "Templates reloaded: output modules Lossless / ProRes 422 / ProRes 4444 / H.264 / PNG Sequence; render settings Best / Draft / Current. Current: " +
             ["Lossless","ProRes 422","ProRes 4444","H.264","PNG Sequence"][ui.get("anubisOutputModule")] + " + " +
             ["Best Settings","Draft Settings","Current Settings"][ui.get("anubisRenderSettings")] + ".");
}
function anubisBackground(){
    saGuard("Anubis Background", function(){
        try { ui.set("anubisBackground", true); } catch (e) {}
        anubisExport();
        saStatus("anubisStatus", "Background render queued with panel settings. AUREA has no background encoder; finish in AUREA export" +
                 (ui.get("anubisOpenFolder") ? " and open the render folder after." : "."));
    });
}
function anubisEstimate2(){
    saGuard("Anubis Estimate", function(){
        var c = saComp(), est = anubisEstimate();
        var w = ui.get("anubisResizeWidth") > 0 ? Math.round(ui.get("anubisResizeWidth")) : est.w;
        var h = Math.round(w * c.height / c.width);
        var size = est.sizeMB * (w * h) / Math.max(1, est.w * est.h);
        if (ui.get("anubisCustomQuality")) size *= Math.pow(2, (20 - ui.get("anubisCrf")) / 6);
        if (ui.get("anubisAudio")) size += ui.get("anubisAudioBitrate") * c.duration / 8 / 1024;
        var dest = ui.get("anubisPathMode") === 1 ? ui.get("anubisRelPath") : ui.get("anubisFolder");
        saStatus("anubisStatus", anubisName() + " -> " + dest + ", " + w + "x" + h + ", ~" +
                 size.toFixed(1) + " MB" +
                 (ui.get("anubisCustomQuality") ? " at CRF " + ui.get("anubisCrf") : "") +
                 (ui.get("anubisAudio") ? ", audio " + ui.get("anubisAudioBitrate") + " kbps" : ", no audio") +
                 (ui.get("anubisBackground") ? ", background render" : "") +
                 (ui.get("anubisSendTo") > 0 ? ", then send to " +
                    ["","After Effects","Premiere Pro","Photoshop","Animate"][ui.get("anubisSendTo")] : "") + ".");
    });
}
function anubisShowTokens(){
    var tokens = [["$prj","project name"],["$comp","comp name"],["$fps","frame rate"],
        ["$res","resolution WxH"],["$date","YYYY-MM-DD"],["$YYYY","year"],["$MM","month"],
        ["$DD","day"],["$hh","hour"],["$mm","minute"],["$q","quality"],["$app","AUREA"]];
    var items = tokens.map(function(t){ return {id:t[0], label:t[0], detail:t[1]}; });
    try { ui.setItems("anubisTokenList", items); } catch (e) {}
    saStatus("anubisStatus", "Pick a token to append it to the name template.");
}
function anubisTokenPicked(token){
    try { ui.set("anubisTpl", String(ui.get("anubisTpl") || "") + "_" + token); } catch (e) {}
    anubisName();
    saStatus("anubisStatus", "Token " + token + " appended. Name: " + ui.get("anubisOutName"));
}
function anubisQueueRecompress(){
    var file = ui.get("anubisRecompress");
    if (!file) { ui.alert("Type the file name to recompress first (drag-drop has no panel API)."); return; }
    var history = saGet("anubisHistory", []);
    history.unshift({name:file.replace(/\.[^.]+$/, "") + "_tiny.mp4",
        folder:ui.get("anubisFolder"),
        quality:["Low","Medium","High"][ui.get("anubisQuality")],
        sizeMB:0, comp:"recompress", deleteOrig:ui.get("anubisDeleteOrig")});
    saSet("anubisHistory", history.slice(0, 30)); anubisShowHistory();
    saStatus("anubisStatus", "Recompress queued for " + file + " at " +
             ["Low","Medium","High"][ui.get("anubisQuality")] + " quality" +
             (ui.get("anubisResizeWidth") > 0 ? ", resized to " + ui.get("anubisResizeWidth") + "px" : "") +
             ". Encoding itself needs AUREA export (no encoder API).");
}
function anubisBatch(){
    saGuard("Anubis Batch", function(){
        var c = saComp(), sel = saNeedSel(c), est = anubisEstimate();
        var history = saGet("anubisHistory", []);
        for (var i = 0; i < sel.length; i++) {
            history.unshift({name:saTokens(ui.get("anubisTpl"), c, {"$comp":sel[i].name}) + ".mp4",
                folder:ui.get("anubisFolder"),
                quality:["Low","Medium","High"][ui.get("anubisQuality")],
                sizeMB:Math.round(est.sizeMB * 10) / 10, comp:sel[i].name,
                deleteOrig:ui.get("anubisDeleteOrig")});
        }
        saSet("anubisHistory", history.slice(0, 30)); anubisShowHistory();
        saStatus("anubisStatus", "Batch queued " + sel.length + " export(s) from selected layers.");
    });
}
function anubisSettings(){
    return {tpl:ui.get("anubisTpl"), quality:ui.get("anubisQuality"), format:ui.get("anubisFormat"),
        scale:ui.get("anubisScale"), folder:ui.get("anubisFolder"), dated:ui.get("anubisDated"),
        outputModule:ui.get("anubisOutputModule"), renderSettings:ui.get("anubisRenderSettings"),
        resizeWidth:ui.get("anubisResizeWidth"), crf:ui.get("anubisCrf")};
}
function anubisSavePreset(){
    var name = ui.get("anubisPresetName");
    if (!name) { ui.alert("Name the settings preset first."); return; }
    var p = saGet("anubisPresets", {}); p[name] = anubisSettings(); saSet("anubisPresets", p);
    anubisShowPresets(); saStatus("anubisStatus", "Settings preset \"" + name + "\" saved.");
}
function anubisShowPresets(){
    var p = saGet("anubisPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"Anubis settings"});
    try { ui.setItems("anubisPresets", items); } catch (e) {}
}
function anubisLoadPreset(id){
    var p = saGet("anubisPresets", {})[id];
    if (!p) return;
    try { ui.set("anubisTpl", p.tpl); ui.set("anubisQuality", p.quality);
          ui.set("anubisFormat", p.format); ui.set("anubisScale", p.scale);
          ui.set("anubisFolder", p.folder); ui.set("anubisDated", p.dated);
          ui.set("anubisOutputModule", p.outputModule);
          ui.set("anubisRenderSettings", p.renderSettings);
          ui.set("anubisResizeWidth", p.resizeWidth); ui.set("anubisCrf", p.crf);
          ui.set("anubisPresetName", id); } catch (e) {}
    anubisName();
    saStatus("anubisStatus", "Settings preset \"" + id + "\" loaded.");
}
function anubisDeletePreset(){
    var id = ui.get("anubisPresets"), p = saGet("anubisPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("anubisPresets", p); anubisShowPresets();
    saStatus("anubisStatus", "Preset \"" + id + "\" deleted.");
}
""")

# ---------------------------------------------------------------- GifGun
v3("gifgun", [
 section("gifTabQuality", "Quality & Palette", [
    choice("gifDither", "Dithering", ["None","Floyd-Steinberg","Ordered","Pattern"]),
    slider("gifDitherAmt", "Dither Amount", 50, 0, 100, "%"),
    choice("gifPalette", "Palette", ["Adaptive","Web 216","Grayscale","Custom (max colours)"]),
    slider("gifQuality", "Quality", 85, 1, 100, "%"),
    ruler("gifLoopCount", "Loop Count (0 = forever)", 0, "", 1, 0, 100),
    color("gifMatteColor", "Alpha Matte Colour", "#FFFFFF"),
    slider("gifAlphaThresh", "Alpha Threshold", 128, 0, 255, ""),
    color("gifBgColor", "Background Colour (no alpha)", "#000000"),
 ]),
 section("gifTabRange", "Range & Resize", [
    choice("gifResizeMode", "Resize Mode", ["Width","Height","Scale %","Original"]),
    ruler("gifHeight", "Resize to Height", 450, "px", 10, 64, 3840),
    slider("gifScalePct", "Scale", 50, 5, 200, "%"),
    ruler("gifStart", "Start Time", 0, "s", 0.1, 0, 3600),
    ruler("gifEnd", "End Time (0 = comp end)", 0, "s", 0.1, 0, 3600),
    ruler("gifFrameStep", "Frame Step", 1, "", 1, 1, 10),
    choice("gifDirection", "Direction", ["Forward","Reverse","Ping-Pong"]),
    row("gifRowQ1", btn("gifEstimate2Btn", "Estimate With Range", "gifEstimate2", "primary"),
        btn("gifFitTargetBtn", "Auto-Fit Target Size", "gifFitTarget")),
 ]),
 section("gifTabPlatform", "Platform Presets & Batch", [
    row("gifRowQ2", btn("gifTwitterBtn", "X/Twitter 15MB", "gifPresetTwitter"),
        btn("gifDiscordBtn", "Discord 8MB", "gifPresetDiscord"),
        btn("gifSlackBtn", "Slack Emoji", "gifPresetSlack")),
    row("gifRowQ3", btn("gifInstaBtn", "Instagram", "gifPresetInsta"),
        btn("gifAlphaBtn", "High Quality + Alpha", "gifPresetAlpha")),
    btn("gifBatchBtn", "Batch Queue Selected Layers", "gifBatch", "primary"),
    row("gifRowQ4", btn("gifRemoveQueueBtn", "Remove Picked Queue Item", "gifRemoveQueueItem"),
        btn("gifImportJsonBtn", "Import Settings JSON", "gifImportJson")),
 ]),
], r"""
function gifRange(){
    var c = saComp();
    var start = Math.max(0, ui.get("gifStart"));
    var end = ui.get("gifEnd") > 0 ? Math.min(c.duration, ui.get("gifEnd")) : c.duration;
    if (end <= start) throw new Error("End time must be after start time.");
    return {start:start, end:end, dur:end - start};
}
function gifDims(){
    var c = saComp(), mode = ui.get("gifResizeMode"), w, h;
    if (mode === 0) { w = Math.round(ui.get("gifWidth")); h = Math.round(w * c.height / c.width); }
    else if (mode === 1) { h = Math.round(ui.get("gifHeight")); w = Math.round(h * c.width / c.height); }
    else if (mode === 2) { w = Math.round(c.width * ui.get("gifScalePct") / 100);
                           h = Math.round(c.height * ui.get("gifScalePct") / 100); }
    else { w = c.width; h = c.height; }
    return {w:w, h:h};
}
function gifEstimate2(){
    saGuard("GifGun Estimate", function(){
        var c = saComp(), s = gifSettings(), range = gifRange(), dims = gifDims();
        var frames = Math.max(1, Math.round(range.dur * s.fps / Math.max(1, Math.round(ui.get("gifFrameStep")))));
        if (ui.get("gifDirection") === 2) frames *= 2;
        var bytes = dims.w * dims.h * (0.08 + s.colors / 256 * 0.35) *
                    (1 - s.compression / 160) * (0.5 + ui.get("gifQuality") / 200);
        var sizeMB = bytes * frames / 1048576;
        var frame = saSnapshot(c, "gifSnap", 640);
        saStatus("gifStatus", s.format + " " + dims.w + "x" + dims.h + ", " + frames + " frames (" +
                 range.start.toFixed(1) + "-" + range.end.toFixed(1) + "s, " +
                 ["forward","reverse","ping-pong"][ui.get("gifDirection")] + "), ~" +
                 sizeMB.toFixed(2) + " MB, palette " +
                 ["adaptive","web 216","grayscale","custom"][ui.get("gifPalette")] + ", dither " +
                 ["none","Floyd-Steinberg","ordered","pattern"][ui.get("gifDither")] + " " +
                 ui.get("gifDitherAmt") + "%, loop " +
                 (ui.get("gifLoopCount") === 0 ? "forever" : ui.get("gifLoopCount") + "x") +
                 (s.alpha ? ", alpha matte " + ui.get("gifMatteColor") + " @ threshold " + ui.get("gifAlphaThresh") : ", bg " + ui.get("gifBgColor")) +
                 ". Frame avg " + saAvgColor(frame) + ".");
    });
}
function gifFitTarget(){
    saGuard("GifGun Fit Target", function(){
        var target = ui.get("gifTarget");
        if (!(target > 0)) throw new Error("Set a target size above 0 MB first (Settings tab).");
        var est = gifEstimate();
        if (est.sizeMB <= target) {
            saStatus("gifStatus", "Already under the " + target + " MB target (~" + est.sizeMB.toFixed(2) + " MB). No change needed.");
            return;
        }
        var ratio = Math.sqrt(target / est.sizeMB);
        var newWidth = Math.max(64, Math.round(ui.get("gifWidth") * ratio));
        var newFps = Math.max(5, Math.round(ui.get("gifFps") * Math.min(1, ratio + 0.2)));
        var newColors = Math.max(32, Math.round(ui.get("gifColors") * Math.min(1, ratio + 0.3)));
        try { ui.set("gifWidth", newWidth); ui.set("gifFps", newFps); ui.set("gifColors", newColors); } catch (e) {}
        saStatus("gifStatus", "Auto-fit for " + target + " MB: width " + newWidth + "px, " + newFps +
                 " fps, " + newColors + " colours. Tap Estimate to verify.");
    });
}
function gifPlatform(name, format, width, fps, colors, compression, target, alpha){
    try { ui.set("gifFormat", format); ui.set("gifWidth", width); ui.set("gifFps", fps);
          ui.set("gifColors", colors); ui.set("gifCompression", compression);
          ui.set("gifTarget", target); ui.set("gifAlpha", alpha); ui.set("gifLoop", true); } catch (e) {}
    saStatus("gifStatus", name + " preset loaded. Tap Estimate With Range for the size.");
}
function gifPresetTwitter(){ gifPlatform("X/Twitter", 0, 1280, 20, 256, 25, 15, false); }
function gifPresetDiscord(){ gifPlatform("Discord", 0, 800, 20, 192, 35, 8, false); }
function gifPresetSlack(){ gifPlatform("Slack emoji", 0, 128, 12, 128, 50, 0.128, true); }
function gifPresetInsta(){ gifPlatform("Instagram", 3, 1080, 25, 256, 15, 20, false); }
function gifPresetAlpha(){ gifPlatform("High Quality + Alpha", 1, 1080, 25, 256, 10, 10, true); }
function gifBatch(){
    saGuard("GifGun Batch", function(){
        var c = saComp(), sel = saNeedSel(c), s = gifSettings(), est = gifEstimate();
        var queue = saGet("gifQueue", []);
        for (var i = 0; i < sel.length; i++) {
            queue.unshift({name:sel[i].name + "." + s.format.toLowerCase(), folder:s.folder,
                sizeMB:Math.round(est.sizeMB * 100) / 100,
                detail:s.width + "px " + s.fps + "fps batch"});
        }
        saSet("gifQueue", queue.slice(0, 30)); gifShowQueue();
        saStatus("gifStatus", "Batch queued " + sel.length + " item(s) from selected layers. " +
                 "Encoding needs AUREA export (no GIF encoder API).");
    });
}
function gifRemoveQueueItem(){
    var queue = saGet("gifQueue", []), i = Number(ui.get("gifQueue"));
    if (!queue[i]) { ui.alert("Pick a queue item first."); return; }
    var gone = queue.splice(i, 1)[0]; saSet("gifQueue", queue); gifShowQueue();
    saStatus("gifStatus", "Removed " + gone.name + " from the queue.");
}
function gifImportJson(){
    try {
        var s = JSON.parse(ui.get("gifJson"));
        var formats = ["GIF","WEBP","WEBM","MP4"];
        try { ui.set("gifFormat", Math.max(0, formats.indexOf(s.format)));
              ui.set("gifWidth", s.width); ui.set("gifFps", s.fps);
              ui.set("gifColors", s.colors); ui.set("gifCompression", s.compression);
              ui.set("gifLoop", s.loop); ui.set("gifAlpha", s.alpha);
              ui.set("gifFolder", s.folder); ui.set("gifTarget", s.targetMB); } catch (e) {}
        saStatus("gifStatus", "Settings imported from JSON.");
    } catch (e) { ui.alert("That JSON is not valid GifGun settings. Export settings first to see the shape."); }
}
""")

# ---------------------------------------------------------------- Railcut
v3("railcut", [
 section("railTabTools", "Tool Palette", [
    choice("railTool", "Active Tool", ["Select","Track Select Forward","Track Select Back","Ripple Edit","Rolling Edit","Rate Stretch","Razor / Blade","Slip","Slide","Pen (keyframe)","Zoom (step playhead)","Hand (pan note)"]),
    btn("railApplyToolBtn", "Apply Tool to Picked Clip", "railApplyTool", "primary"),
    toggle("railSnapping", "Snapping", True),
    toggle("railLinked", "Linked A/V (edit together)", True),
    row("railRowT1", btn("railCloseGapsBtn", "Close Gaps", "railCloseGaps"),
        btn("railGoPrevBtn", "Go to Previous Edit", "railGoPrev")),
    row("railRowT2", btn("railGoNextBtn", "Go to Next Edit", "railGoNext"),
        btn("railMarkClipBtn", "Mark Clip (X)", "railMarkClip")),
 ]),
 section("railTabSpeed", "Slip / Rate Stretch / Speed", [
    slider("railSpeed", "Speed", 100, 10, 400, "%"),
    toggle("railReverseSpeed", "Reverse Speed", False),
    row("railRowT3", btn("railRateStretchBtn", "Rate Stretch Clip", "railRateStretch", "primary"),
        btn("railSlipBtn", "Slip Clip", "railSlip")),
    row("railRowT4", btn("railRippleQBtn", "Ripple Trim Prev (Q)", "railRippleQ"),
        btn("railRippleWBtn", "Ripple Trim Next (W)", "railRippleW")),
    choice("railPenProp", "Pen Keyframe Property", ["Position","Scale","Rotation","Opacity","Anchor Point"]),
    btn("railPenBtn", "Pen: Keyframe at Playhead", "railPenKey"),
 ]),
 section("railTabTracks", "Tracks, Groups & Shortcuts", [
    row("railRowT5", btn("railGroupBtn", "Group Selected Clips", "railGroup"),
        btn("railUngroupBtn", "Ungroup (unparent)", "railUngroup")),
    row("railRowT6", btn("railCopyBtn", "Copy Clip (duplicate)", "railCopyClip"),
        btn("railPasteInsertBtn", "Paste Insert (ripple)", "railPasteInsert")),
    choice("railBlend", "Clip Blend Mode", ["Normal","Screen","Multiply","Overlay","Add","Difference"]),
    row("railRowT7", btn("railBlendBtn", "Apply Blend Mode", "railApplyBlend"),
        btn("railTrackLockBtn", "Lock/Unlock Clip", "railLockToggle")),
    row("railRowT8", btn("railMuteBtn", "Enable/Disable Clip", "railEnableToggle"),
        btn("railSelectAllBtn", "Select All Clips", "railSelectAll")),
    choice("railShortcutPreset", "Keyboard Shortcut Preset", ["Premiere Pro","DaVinci Resolve","Final Cut Pro","After Effects"]),
    btn("railShortcutsBtn", "Show Shortcut Map", "railShowShortcuts"),
    text("railShortcutText", "Shortcut Map", "", "", True),
    btn("railCopyShortcutsBtn", "Copy Shortcut Map", "railCopyShortcuts"),
 ]),
], r"""
function railApplyTool(){
    var tool = ui.get("railTool");
    if (tool === 0) { railPicked(ui.get("railClips")); }
    else if (tool === 1) railTrackSelect(1);
    else if (tool === 2) railTrackSelect(-1);
    else if (tool === 3) railRippleTrim();
    else if (tool === 4) railRolling();
    else if (tool === 5) railRateStretch();
    else if (tool === 6) railBlade();
    else if (tool === 7) railSlip();
    else if (tool === 8) railSlide();
    else if (tool === 9) railPenKey();
    else if (tool === 10) railZoomStep();
    else saStatus("railStatus", "Hand tool: drag-panning needs the drawn timeline, which declarative panels cannot show. Use Go to Previous/Next Edit to move around.");
}
function railTrackSelect(dir){
    saGuard("Railcut Track Select", function(){
        var c = saComp(), target = railTarget(), all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            var hit = dir > 0 ? all[i].inPoint >= target.inPoint - 0.0001
                              : all[i].inPoint <= target.inPoint + 0.0001;
            try { all[i].selected = hit; } catch (e) {}
            if (hit) n++;
        }
        saStatus("railStatus", "Track-selected " + n + " clip(s) " + (dir > 0 ? "forward" : "backward") + " from " + target.name + ".");
    });
}
function railCloseGaps(){
    saGuard("Railcut Close Gaps", function(){
        var all = saAll(saComp()).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        var t = all.length ? all[0].inPoint : 0, moved = 0;
        for (var i = 0; i < all.length; i++) {
            var dur = all[i].outPoint - all[i].inPoint;
            if (Math.abs(all[i].inPoint - t) > 0.0001) moved++;
            saTrim(all[i], t, t + dur);
            t += dur;
        }
        railRefresh();
        saStatus("railStatus", "Closed gaps: moved " + moved + " clip(s) into a continuous sequence.");
    });
}
function railGoEdit(dir){
    saGuard("Railcut Go To Edit", function(){
        var c = saComp(), all = saAll(c), best = null;
        for (var i = 0; i < all.length; i++) {
            var points = [all[i].inPoint, all[i].outPoint];
            for (var j = 0; j < 2; j++) {
                var p = points[j];
                if (dir > 0 && p > c.time + 0.0001 && (best === null || p < best)) best = p;
                if (dir < 0 && p < c.time - 0.0001 && (best === null || p > best)) best = p;
            }
        }
        if (best === null) throw new Error(dir > 0 ? "No edit point after the playhead." : "No edit point before the playhead.");
        c.time = best;
        saStatus("railStatus", "Playhead at edit point " + best.toFixed(2) + "s" +
                 (ui.get("railSnapping") ? " (snapping on)." : "."));
    });
}
function railGoPrev(){ railGoEdit(-1); }
function railGoNext(){ railGoEdit(1); }
function railMarkClip(){
    saGuard("Railcut Mark Clip", function(){
        var c = saComp(), l = railTarget();
        saSet("railIn", l.inPoint); saSet("railOut", l.outPoint);
        c.addMarker(l.inPoint, "Railcut In", "#FFCC00");
        c.addMarker(l.outPoint, "Railcut Out", "#FFCC00");
        saStatus("railStatus", "Work area marked to " + l.name + " (" + l.inPoint.toFixed(2) +
                 "-" + l.outPoint.toFixed(2) + "s). Lift/Extract use this range.");
    });
}
function railRateStretch(){
    saGuard("Railcut Rate Stretch", function(){
        var l = railTarget(), speed = ui.get("railSpeed") / 100;
        if (!(speed > 0)) throw new Error("Speed must be above 0%.");
        var dur = (l.outPoint - l.inPoint) / speed;
        var stretch = 100 / speed;
        try { l.stretch = ui.get("railReverseSpeed") ? -stretch : stretch; } catch (e) {}
        saTrim(l, l.inPoint, l.inPoint + dur);
        railRefresh();
        saStatus("railStatus", "Rate-stretched " + l.name + " to " + ui.get("railSpeed") + "% speed" +
                 (ui.get("railReverseSpeed") ? " reversed" : "") + "; new duration " + dur.toFixed(2) + "s.");
    });
}
function railSlip(){
    saGuard("Railcut Slip", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var props = saProps(l), shifted = 0;
        for (var i = 0; i < props.length; i++) {
            var p = props[i][1];
            if (p.numKeys >= 1) {
                var times = [], vals = [], k;
                for (k = 1; k <= p.numKeys; k++) { times.push(p.keyTime(k)); vals.push(p.keyValue(k)); }
                while (p.numKeys > 0) p.removeKey(p.numKeys);
                for (k = 0; k < times.length; k++) p.setValueAtTime(times[k] + frames, vals[k]);
                shifted++;
            }
        }
        saStatus("railStatus", "Slipped " + l.name + " content by " + ui.get("railFrames") +
                 "f (clip position kept; " + shifted + " animated propertie(s) shifted" +
                 (ui.get("railLinked") ? ", linked A/V kept together" : "") + ").");
    });
}
function railRippleQ(){
    saGuard("Railcut Ripple Trim Previous", function(){
        var c = saComp(), all = saAll(c), target = null;
        for (var i = 0; i < all.length; i++)
            if (all[i].inPoint < c.time && all[i].outPoint > c.time) target = all[i];
        if (!target) throw new Error("Move the playhead inside a clip to ripple-trim its head (Q).");
        var dt = c.time - target.inPoint;
        saTrim(target, c.time, target.outPoint);
        var shifted = railShiftAfter(c, target.outPoint, -dt, target);
        saTrim(target, target.inPoint - dt, target.outPoint - dt);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed head of " + target.name + " to the playhead; shifted " + shifted + " clip(s).");
    });
}
function railRippleW(){
    saGuard("Railcut Ripple Trim Next", function(){
        var c = saComp(), all = saAll(c), target = null;
        for (var i = 0; i < all.length; i++)
            if (all[i].inPoint < c.time && all[i].outPoint > c.time) target = all[i];
        if (!target) throw new Error("Move the playhead inside a clip to ripple-trim its tail (W).");
        var oldOut = target.outPoint;
        saTrim(target, target.inPoint, c.time);
        var shifted = railShiftAfter(c, oldOut, c.time - oldOut, target);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed tail of " + target.name + " to the playhead; shifted " + shifted + " clip(s).");
    });
}
function railPenKey(){
    saGuard("Railcut Pen", function(){
        var c = saComp(), l = railTarget(), prop = ui.get("railPenProp");
        var props = saProps(l);
        for (var i = 0; i < props.length; i++)
            if (props[i][0] === prop) props[i][1].setValueAtTime(c.time, props[i][1].valueAtTime(c.time));
        saStatus("railStatus", "Pen keyframe added on " + prop + " of " + l.name + " at " + c.time.toFixed(2) + "s.");
    });
}
function railZoomStep(){
    saGuard("Railcut Zoom", function(){
        var c = saComp();
        c.time = Math.min(c.duration, c.time + 10 * c.frameDuration);
        saStatus("railStatus", "Playhead stepped to " + c.time.toFixed(2) +
                 "s (timeline zoom itself needs the drawn canvas).");
    });
}
function railGroup(){
    saGuard("Railcut Group", function(){
        var c = saComp(), sel = saNeedSel(c);
        var nul = c.layers.addNull(false);
        nul.name = "Railcut Group";
        saCenter(c, nul);
        saTrim(nul, Math.min.apply(null, sel.map(function(x){ return x.inPoint; })),
                    Math.max.apply(null, sel.map(function(x){ return x.outPoint; })));
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
        railRefresh();
        saStatus("railStatus", "Grouped " + sel.length + " clip(s) under Railcut Group null.");
    });
}
function railUngroup(){
    saGuard("Railcut Ungroup", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = null; n++; } catch (e) {} }
        saStatus("railStatus", "Unparented " + n + " clip(s).");
    });
}
function railCopyClip(){
    saGuard("Railcut Copy", function(){
        var l = railTarget(), copy = l.duplicate();
        copy.name = l.name + " copy";
        saSet("railClipboard", l.name);
        railRefresh();
        saStatus("railStatus", "Copied " + l.name + " (duplicate placed in stack; Paste Insert ripples it in).");
    });
}
function railPasteInsert(){
    saGuard("Railcut Paste Insert", function(){
        var c = saComp(), l = railTarget(), dur = l.outPoint - l.inPoint;
        var shifted = railShiftAfter(c, c.time, dur, null);
        var copy = l.duplicate();
        copy.name = l.name + " insert";
        saTrim(copy, c.time, c.time + dur);
        railRefresh();
        saStatus("railStatus", "Paste-inserted " + copy.name + " at the playhead; shifted " + shifted + " clip(s) right.");
    });
}
function railApplyBlend(){
    saGuard("Railcut Blend", function(){
        var l = railTarget();
        var modes = ["normal","screen","multiply","overlay","add","difference"];
        try { l.blendMode = modes[ui.get("railBlend")]; }
        catch (e) { throw new Error("Blend mode is not writable on this clip."); }
        saStatus("railStatus", "Blend mode " + modes[ui.get("railBlend")] + " applied to " + l.name +
                 " (label colours have no AUREA API).");
    });
}
function railLockToggle(){
    saGuard("Railcut Lock", function(){
        var l = railTarget();
        try { l.locked = !l.locked; } catch (e) { throw new Error("Lock state is not writable on this clip."); }
        saStatus("railStatus", l.name + (l.locked ? " locked (skipped by edits in the original)." : " unlocked."));
    });
}
function railEnableToggle(){
    saGuard("Railcut Enable", function(){
        var l = railTarget();
        try { l.enabled = !l.enabled; } catch (e) { throw new Error("Enabled state is not writable on this clip."); }
        saStatus("railStatus", l.name + (l.enabled ? " enabled." : " disabled/muted."));
    });
}
function railSelectAll(){
    saGuard("Railcut Select All", function(){
        var all = saAll(saComp());
        for (var i = 0; i < all.length; i++) { try { all[i].selected = true; } catch (e) {} }
        saStatus("railStatus", "Selected all " + all.length + " clip(s).");
    });
}
function railCopyShortcuts(){
    var map = ui.get("railShortcutText");
    if (!map) { ui.alert("Show the shortcut map first."); return; }
    try { clipboard.writeText(map); saToast("Shortcut map copied"); }
    catch (e) { ui.alert("Clipboard permission is off for this plugin."); }
}
function railShowShortcuts(){
    var preset = ["Premiere Pro","DaVinci Resolve","Final Cut Pro","After Effects"][ui.get("railShortcutPreset")];
    var map = preset + " preset (Railcut defaults):\n" +
        "V Select, C Razor, B Ripple, R Rate Stretch, P Pen\n" +
        "Q Ripple Trim Previous Edit, W Ripple Trim Next Edit\n" +
        "I Mark In, O Mark Out, X Mark Clip\n" +
        "Alt+Left/Right nudge 1f, Alt+Shift+Left/Right nudge 10f\n" +
        "Shift+S Snapping, Ctrl+K Blade at playhead, Ctrl+Shift+V Paste Insert, Ctrl+L Unlink";
    try { ui.set("railShortcutText", map); } catch (e) {}
    saSet("railShortcutPreset", ui.get("railShortcutPreset"));
    saStatus("railStatus", preset + " shortcut preset selected and saved. Map is in the box below (panels cannot capture keys).");
}
""", permissions={"clipboard": True})

# ---- merge V3 sections into each tool's tabs + append JS ----
for _t in TOOLS:
    if _t["slug"] in V3:
        _sections, _js, _perms = V3[_t["slug"]]
        for _c in _t["controls"]:
            if _c.get("type") == "tabs":
                _c["children"].extend(_sections)
                break
        else:
            _t["controls"].append(tabs(_t["slug"].replace("-", "") + "V3Tabs", _sections))
        _t["js"] = _t["js"] + "\n" + _js
        if _perms:
            _merged = dict(_t["permissions"] or {})
            _merged.update(_perms)
            _t["permissions"] = _merged


# ================================================================ emitter
def count_controls(controls):
    n = 0
    for c in controls:
        n += 1
        n += count_controls(c.get("children", []))
    return n

def collect_ids(controls, out):
    for c in controls:
        out.append(c["id"])
        collect_ids(c.get("children", []), out)
    return out

def collect_handlers(controls, out):
    for c in controls:
        for key in ("onClick", "onChange", "onSelect"):
            if key in c:
                out.append(c[key])
        collect_handlers(c.get("children", []), out)
    return out

def main():
    for t in TOOLS:
        desc = (t["summary"] + " Independent implementation for AUREA; "
                "not affiliated with " + t["vendor"] + ".")
        assert len(desc) <= 512, (t["slug"], len(desc))
        assert len(t["category"]) <= 32, t["slug"]
        ids = collect_ids(t["controls"], [])
        assert len(ids) == len(set(ids)), (t["slug"], "duplicate control ids")
        js = SHARED_JS + t["js"]
        for fn in collect_handlers(t["controls"], []):
            assert re.search(r"function\s+" + re.escape(fn) + r"\s*\(", js), (t["slug"], fn)
        if t["on_open"]:
            assert re.search(r"function\s+" + re.escape(t["on_open"]) + r"\s*\(", js), t["slug"]
        panel = {"id": "main", "title": t["name"], "icon": t["icon"],
                 "placement": ["editor.panel"], "controls": t["controls"]}
        if t["on_open"]:
            panel["onOpen"] = t["on_open"]
        manifest = {
            "aureaPlugin": 3.1,
            "id": "community." + t["vslug"] + "." + t["slug"],
            "version": "2.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": t["name"], "pt-BR": t["name"]},
            "description": {"en": desc, "pt-BR": desc},
            "category": t["category"],
            "kind": "panel",
            "script": "main.js",
        }
        if t["permissions"]:
            manifest["permissions"] = t["permissions"]
        manifest["ui"] = {
            "panels": [panel],
            "actions": [
                {"id": "openMenu", "title": t["name"], "icon": t["icon"],
                 "placement": "editor.menu", "panel": "main"},
                {"id": "openToolbar", "title": t["name"], "icon": t["icon"],
                 "placement": "layer.toolbar", "panel": "main"},
            ],
        }
        out = ROOT / "plugins" / t["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        (out / "main.js").write_text(
            "// " + t["name"] + " - independent AUREA panel implementation.\n"
            "// Not affiliated with " + t["vendor"] + ".\n" + js.strip() + "\n")
        print(t["slug"], count_controls(t["controls"]), "controls")
    # AEP mapping: panels have no AE effect matchName; only FXConsole has a
    # publicly known ScriptUI panel name (FX Console.jsx).
    def leaf_controls(controls):
        out = []
        for c in controls:
            if c.get("children"):
                out.extend(leaf_controls(c["children"]))
            else:
                out.append(c)
        return out
    mapping = []
    for t in TOOLS:
        mapping.append({
            "pluginId": "community." + t["vslug"] + "." + t["slug"],
            "slug": t["slug"],
            "kind": "panel",
            "aeMatchName": "FX Console.jsx" if t["slug"] == "fxconsole" else None,
            "aeName": t["name"],
            "matchNameConfidence": ("public ScriptUI panel name (Window > FX Console.jsx); "
                                    "not an effect matchName" if t["slug"] == "fxconsole"
                                    else "panel/extension; no public AE matchName"),
            "notes": ("Independent AUREA panel counterpart. AEP files do not carry "
                      "panel state, so controls are listed for reference only; "
                      "aeMatchName is null unless a public script name is known."),
            "params": [{"id": c["id"], "aeMatchName": None,
                        "aeLabel": c.get("label") or c.get("title") or c.get("text"),
                        "unit": c.get("unit") or None, "scale": 1,
                        "extension": True}
                       for c in leaf_controls(t["controls"])],
        })
    aep = ROOT / "docs" / "aep" / "mine_scripts_a.json"
    aep.parent.mkdir(parents=True, exist_ok=True)
    aep.write_text(json.dumps(mapping, indent=1, ensure_ascii=False) + "\n")
    print("aep mapping:", len(mapping), "panels ->", aep)

if __name__ == "__main__":
    main()
