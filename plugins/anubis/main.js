// Anubis - independent AUREA panel implementation.
// Not affiliated with Battle Axe.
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
