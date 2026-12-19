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
            choice("fxSlot", "Shortcut Slot", ["1","2","3","4","5","6","7","8"]),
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
            "version": "1.0.0",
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

if __name__ == "__main__":
    main()
