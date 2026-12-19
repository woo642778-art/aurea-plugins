// AE Viewer Pro - independent AUREA panel implementation.
// Not affiliated with MotionLand.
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
