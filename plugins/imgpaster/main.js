// imgPaster - independent AUREA panel implementation.
// Not affiliated with GothLab.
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
