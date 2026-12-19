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
