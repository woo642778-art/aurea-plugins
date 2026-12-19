// Pro IO - independent AUREA panel implementation.
// Not affiliated with Hyper Brew.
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
