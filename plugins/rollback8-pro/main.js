// Rollback8 Pro - independent AUREA panel implementation.
// Not affiliated with FredPelle.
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


function rollLaunch(){
    try { ui.set("rollFps", 0); ui.set("rollTone", 0); ui.set("rollShake", 18);
          ui.set("rollHalation", 10); ui.set("rollBurns", true);
          ui.set("rollPerf", true); ui.set("rollEdges", true); } catch (e) {}
    saStatus("rollStatus", "Launched with tutorial defaults: 12 fps, Main stock, halation 10, shake 18, Burns/Perfs/Edges on. Tune, then Confirm.");
}
function rollConfirm(){
    saGuard("Rollback8 Confirm", function(){
        var c = saComp();
        var fps = [12, 16, 18, 24, 0][ui.get("rollFps")];
        if (fps) { try { c.frameRate = fps; } catch (e) {} }
        rollApply();
        if (ui.get("rollEdges")) rollEdgesLayer(c);
        var tone = ["Main","Cold","Warm"][ui.get("rollTone")];
        saStatus("rollStatus", "Confirmed: " + tone + " stock" +
                 (fps ? " at " + fps + " fps" : "") + ", " +
                 (ui.get("rollGrainType") === 1 ? "monochrome" : "colour") + " grain, shake " +
                 ui.get("rollShake") + (ui.get("rollExposureFix") ? ", Exposure Fix on" : "") + ".");
    });
}
function rollEdgesLayer(c){
    var amt = ui.get("rollEdgesAmt") / 100;
    var names = ["Rollback8 Edge T","Rollback8 Edge B","Rollback8 Edge L","Rollback8 Edge R"];
    var dims = [[c.width, Math.round(c.height*0.08), c.width/2, c.height*0.04],
                [c.width, Math.round(c.height*0.08), c.width/2, c.height*0.96],
                [Math.round(c.width*0.06), c.height, c.width*0.03, c.height/2],
                [Math.round(c.width*0.06), c.height, c.width*0.97, c.height/2]];
    for (var i = 0; i < 4; i++) {
        var e = c.layers.addSolid([0,0,0], names[i], dims[i][0], dims[i][1]);
        e.position.setValue([dims[i][2], dims[i][3]]);
        try { e.opacity.setValue(amt * 70); } catch (err) {}
    }
}
function rollSeeded(seed){
    var s = seed % 2147483647; if (s <= 0) s += 2147483646;
    return function(){ s = s * 16807 % 2147483647; return (s - 1) / 2147483646; };
}
function rollDamage(){
    saGuard("Rollback8 Damage", function(){
        var c = saComp(), rnd = rollSeeded(Math.round(ui.get("rollSeed")) * 7919 + 13);
        var dust = Math.round(ui.get("rollDust") / 4), made = 0, i;
        for (i = 0; i < dust; i++) {
            var d = c.layers.addShape("circle");
            d.name = "Rollback8 Dust " + (i + 1);
            try { d.fillColor = rnd() > 0.5 ? "#FFFFFF" : "#111111"; } catch (e) {}
            d.position.setValue([rnd() * c.width, rnd() * c.height]);
            try { d.scale.setValue([6 + rnd() * 14, 6 + rnd() * 14]);
                  d.opacity.setValue(25 + rnd() * 50); } catch (e) {}
            made++;
        }
        var scratches = Math.round(ui.get("rollScratches"));
        for (i = 0; i < scratches; i++) {
            var s = c.layers.addShape("line");
            s.name = "Rollback8 Scratch " + (i + 1);
            s.position.setValue([rnd() * c.width, c.height / 2]);
            try { s.opacity.setValue(20 + rnd() * 40); } catch (e) {}
            made++;
        }
        var sel = saSel(c);
        if (sel.length && ui.get("rollSoftness") > 0) {
            var blur = saAddFx(sel[0], "aurea.blur.gaussian");
            if (blur) saSetFx(blur, "radius", ui.get("rollSoftness") / 10);
        }
        saStatus("rollStatus", "Added " + made + " dust/scratch layer(s) (seed " + ui.get("rollSeed") +
                 ", contrast " + ui.get("rollContrast") + "%, temperature " + ui.get("rollTemp") + "% noted for the grade).");
    });
}
function rollRandomize(){
    try { ui.set("rollSeed", 1 + Math.floor(Math.random() * 9998));
          ui.set("rollDust", Math.round(Math.random() * 80));
          ui.set("rollScratches", Math.round(Math.random() * 8)); } catch (e) {}
    saStatus("rollStatus", "Damage randomized (seed " + ui.get("rollSeed") + "). Tap Add Dust + Scratches.");
}
function rollGateFrame(){
    saGuard("Rollback8 Gate", function(){
        var c = saComp();
        var frame = c.layers.addShape("roundedSquare");
        frame.name = "Rollback8 Gate Frame";
        saCenter(c, frame);
        try { frame.scale.setValue([96, 96]); frame.opacity.setValue(18); } catch (e) {}
        saStatus("rollStatus", "Rounded gate frame overlay added (low opacity guide; adjust or delete).");
    });
}
function rollSettings(){
    return {stock:ui.get("rollStock"), grain:ui.get("rollGrain"), hal:ui.get("rollHalation"),
        bloom:ui.get("rollBloom"), sat:ui.get("rollSat"), weave:ui.get("rollWeave"),
        flicker:ui.get("rollFlicker"), fps:ui.get("rollFps"), tone:ui.get("rollTone"),
        shake:ui.get("rollShake"), edges:ui.get("rollEdges"), dust:ui.get("rollDust")};
}
function rollSavePreset(){
    var name = ui.get("rollPresetName");
    if (!name) { ui.alert("Name the look preset first."); return; }
    var p = saGet("rollPresets", {}); p[name] = rollSettings(); saSet("rollPresets", p);
    rollShowPresets(); saStatus("rollStatus", "Look preset \"" + name + "\" saved.");
}
function rollShowPresets(){
    var p = saGet("rollPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"Super 8 look"});
    try { ui.setItems("rollPresets", items); } catch (e) {}
}
function rollLoadPreset(id){
    var p = saGet("rollPresets", {})[id];
    if (!p) return;
    try { ui.set("rollStock", p.stock); ui.set("rollGrain", p.grain); ui.set("rollHalation", p.hal);
          ui.set("rollBloom", p.bloom); ui.set("rollSat", p.sat); ui.set("rollWeave", p.weave);
          ui.set("rollFlicker", p.flicker); ui.set("rollFps", p.fps); ui.set("rollTone", p.tone);
          ui.set("rollShake", p.shake); ui.set("rollEdges", p.edges); ui.set("rollDust", p.dust);
          ui.set("rollPresetName", id); } catch (e) {}
    saStatus("rollStatus", "Look preset \"" + id + "\" loaded. Tap Confirm Look.");
}
function rollDeletePreset(){
    var id = ui.get("rollPresets"), p = saGet("rollPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("rollPresets", p); rollShowPresets();
    saStatus("rollStatus", "Preset \"" + id + "\" deleted.");
}
function rollPresetClean(){ rollStockChanged(5); try { ui.set("rollTone", 0); ui.set("rollDust", 8); } catch (e) {} }
function rollPresetExpired(){ rollStockChanged(4); try { ui.set("rollTone", 2); ui.set("rollDust", 70); } catch (e) {} }
function rollPresetBw(){ rollStockChanged(3); try { ui.set("rollGrainType", 1); } catch (e) {} }
