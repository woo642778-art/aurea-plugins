// FXConsole - independent AUREA panel implementation.
// Not affiliated with Video Copilot.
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
