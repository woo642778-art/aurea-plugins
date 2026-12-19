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
