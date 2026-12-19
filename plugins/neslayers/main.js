// NESLayers - independent AUREA panel implementation.
// Not affiliated with Nessu.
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
