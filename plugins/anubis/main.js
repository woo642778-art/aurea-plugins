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
