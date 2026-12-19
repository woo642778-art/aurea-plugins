// GifGun - independent AUREA panel implementation.
// Not affiliated with Extrabite.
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
