// Railcut - independent AUREA panel implementation.
// Not affiliated with Jake in Motion.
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

function railRefresh() {
    try {
        var c = saComp(), all = saAll(c), items = [];
        var sorted = all.slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        for (var i = 0; i < sorted.length; i++) {
            var l = sorted[i];
            items.push({id: l.name, label: l.name,
                        detail: l.type + " " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s"});
        }
        try { ui.setItems("railClips", items); } catch (e) {}
        saStatus("railStatus", items.length + " clip(s), playhead " + c.time.toFixed(2) + "s. Pick a clip to edit.");
    } catch (e) { saStatus("railStatus", String(e.message || e)); }
}
function railLayer(name) {
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) if (all[i].name === name) return all[i];
    return null;
}
function railPicked(name) {
    var c = saComp(), l = railLayer(name);
    if (!l) return;
    saSelectOnly(c, l);
    try { ui.set("railName", l.name); if (l.type === "text") ui.set("railText", l.text || ""); } catch (e) {}
    saStatus("railStatus", l.name + " " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s selected.");
}
function railTarget() {
    var l = railLayer(ui.get("railClips"));
    if (l) return l;
    var sel = saSel(saComp());
    if (sel.length) return sel[0];
    throw new Error("Pick a clip in the list (or select a layer) first.");
}
function railBlade() {
    saGuard("Railcut Blade", function(){
        var c = saComp(), l = railTarget();
        if (c.time <= l.inPoint || c.time >= l.outPoint) {
            throw new Error("Move the playhead inside the clip to blade it.");
        }
        var copy = l.duplicate();
        saTrim(l, l.inPoint, c.time);
        saTrim(copy, c.time, copy.outPoint);
        copy.name = l.name + " (2)";
        railRefresh();
        saStatus("railStatus", "Bladed " + l.name + " at " + c.time.toFixed(2) + "s.");
        saToast("Clip split");
    });
}
function railShiftAfter(c, fromTime, dt, except) {
    var all = saAll(c), n = 0;
    for (var i = 0; i < all.length; i++) {
        if (all[i] !== except && all[i].inPoint >= fromTime - 0.0001) {
            saTrim(all[i], Math.max(0, all[i].inPoint + dt), all[i].outPoint + dt);
            n++;
        }
    }
    return n;
}
function railRippleDelete() {
    saGuard("Railcut Ripple Delete", function(){
        var c = saComp(), l = railTarget();
        var start = l.inPoint, dur = l.outPoint - l.inPoint, name = l.name;
        l.remove();
        var shifted = railShiftAfter(c, start + dur, -dur, null);
        railRefresh();
        saStatus("railStatus", "Ripple-deleted " + name + "; shifted " + shifted + " clip(s) earlier.");
    });
}
function railLift() {
    saGuard("Railcut Lift", function(){
        var l = railTarget(), name = l.name;
        l.remove();
        railRefresh();
        saStatus("railStatus", "Lifted " + name + " (gap left behind).");
    });
}
function railTrim(mode) {
    saGuard("Railcut Trim " + mode, function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        if (mode === "head") saTrim(l, Math.min(l.outPoint - c.frameDuration, l.inPoint + frames), l.outPoint);
        else if (mode === "tail") saTrim(l, l.inPoint, Math.max(l.inPoint + c.frameDuration, l.outPoint - frames));
        else if (mode === "extendHead") saTrim(l, Math.max(0, l.inPoint - frames), l.outPoint);
        else saTrim(l, l.inPoint, l.outPoint + frames);
        railRefresh();
        saStatus("railStatus", l.name + " now " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s.");
    });
}
function railTrimHead(){ railTrim("head"); }
function railTrimTail(){ railTrim("tail"); }
function railExtendHead(){ railTrim("extendHead"); }
function railExtendTail(){ railTrim("extendTail"); }
function railRippleTrim() {
    saGuard("Railcut Ripple Trim", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var oldOut = l.outPoint;
        saTrim(l, l.inPoint, Math.max(l.inPoint + c.frameDuration, l.outPoint - frames));
        var dt = l.outPoint - oldOut;
        var shifted = railShiftAfter(c, oldOut, dt, l);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed " + l.name + "; shifted " + shifted + " clip(s).");
    });
}
function railRolling() {
    saGuard("Railcut Rolling Edit", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var all = saAll(c), next = null;
        for (var i = 0; i < all.length; i++) {
            if (all[i] !== l && Math.abs(all[i].inPoint - l.outPoint) < c.frameDuration) next = all[i];
        }
        if (!next) throw new Error("No clip starts where this one ends, so there is no edit point to roll.");
        saTrim(l, l.inPoint, l.outPoint + frames);
        saTrim(next, next.inPoint + frames, next.outPoint);
        railRefresh();
        saStatus("railStatus", "Rolled edit point between " + l.name + " and " + next.name + ".");
    });
}
function railSlide() {
    saGuard("Railcut Slide", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        saTrim(l, Math.max(0, l.inPoint + frames), l.outPoint + frames);
        railRefresh();
        saStatus("railStatus", "Slid " + l.name + " to " + l.inPoint.toFixed(2) + "s.");
    });
}
function railNudge(frames) {
    saGuard("Railcut Nudge", function(){
        var c = saComp(), l = railTarget(), dt = frames * c.frameDuration;
        saTrim(l, Math.max(0, l.inPoint + dt), l.outPoint + dt);
        railRefresh();
        saStatus("railStatus", "Nudged " + l.name + " by " + frames + " frame(s).");
    });
}
function railNudgeM10(){ railNudge(-10); }
function railNudgeM1(){ railNudge(-1); }
function railNudgeP1(){ railNudge(1); }
function railNudgeP10(){ railNudge(10); }
function railMark(which) {
    saGuard("Railcut Mark", function(){
        var c = saComp();
        if (which === "in") saSet("railIn", c.time);
        else saSet("railOut", c.time);
        c.addMarker(c.time, which === "in" ? "Railcut In" : "Railcut Out", "#FFCC00");
        saStatus("railStatus", "Marked " + which + " at " + c.time.toFixed(2) + "s.");
    });
}
function railMarkIn(){ railMark("in"); }
function railMarkOut(){ railMark("out"); }
function railExtract() {
    saGuard("Railcut Extract", function(){
        var c = saComp();
        var tIn = saGet("railIn", null), tOut = saGet("railOut", null);
        if (tIn === null || tOut === null || tOut <= tIn) {
            throw new Error("Mark In and Out first (Out must be after In).");
        }
        var all = saAll(c), gone = 0;
        for (var i = all.length - 1; i >= 0; i--) {
            var l = all[i];
            if (l.inPoint >= tIn && l.outPoint <= tOut) { l.remove(); gone++; }
        }
        var shifted = railShiftAfter(c, tOut, -(tOut - tIn), null);
        railRefresh();
        saStatus("railStatus", "Extracted range: removed " + gone + " clip(s), shifted " + shifted + ".");
    });
}
function railRename() {
    saGuard("Railcut Rename", function(){
        var l = railTarget(), name = ui.get("railName");
        if (!name) throw new Error("Type the new clip name first.");
        l.name = name;
        railRefresh();
        saStatus("railStatus", "Renamed clip to " + name + ".");
    });
}
function railEditText() {
    saGuard("Railcut Edit Text", function(){
        var l = railTarget();
        if (l.type !== "text") throw new Error("The picked clip is not a text layer.");
        l.text = ui.get("railText");
        saStatus("railStatus", "Text updated on " + l.name + ".");
    });
}
function railSnap() {
    saGuard("Railcut Snap", function(){
        var c = saComp(), l = railTarget();
        var all = saAll(c), best = null, bestDist = 1e9;
        for (var i = 0; i < all.length; i++) {
            if (all[i] === l) continue;
            var d = Math.abs(all[i].outPoint - l.inPoint);
            if (d < bestDist) { bestDist = d; best = all[i]; }
        }
        if (!best) throw new Error("No other clip to snap to.");
        var dur = l.outPoint - l.inPoint;
        saTrim(l, best.outPoint, best.outPoint + dur);
        railRefresh();
        saStatus("railStatus", "Snapped " + l.name + " to the end of " + best.name + ".");
    });
}
function railOpen() { railRefresh(); }
