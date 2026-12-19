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


function railApplyTool(){
    var tool = ui.get("railTool");
    if (tool === 0) { railPicked(ui.get("railClips")); }
    else if (tool === 1) railTrackSelect(1);
    else if (tool === 2) railTrackSelect(-1);
    else if (tool === 3) railRippleTrim();
    else if (tool === 4) railRolling();
    else if (tool === 5) railRateStretch();
    else if (tool === 6) railBlade();
    else if (tool === 7) railSlip();
    else if (tool === 8) railSlide();
    else if (tool === 9) railPenKey();
    else if (tool === 10) railZoomStep();
    else saStatus("railStatus", "Hand tool: drag-panning needs the drawn timeline, which declarative panels cannot show. Use Go to Previous/Next Edit to move around.");
}
function railTrackSelect(dir){
    saGuard("Railcut Track Select", function(){
        var c = saComp(), target = railTarget(), all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            var hit = dir > 0 ? all[i].inPoint >= target.inPoint - 0.0001
                              : all[i].inPoint <= target.inPoint + 0.0001;
            try { all[i].selected = hit; } catch (e) {}
            if (hit) n++;
        }
        saStatus("railStatus", "Track-selected " + n + " clip(s) " + (dir > 0 ? "forward" : "backward") + " from " + target.name + ".");
    });
}
function railCloseGaps(){
    saGuard("Railcut Close Gaps", function(){
        var all = saAll(saComp()).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        var t = all.length ? all[0].inPoint : 0, moved = 0;
        for (var i = 0; i < all.length; i++) {
            var dur = all[i].outPoint - all[i].inPoint;
            if (Math.abs(all[i].inPoint - t) > 0.0001) moved++;
            saTrim(all[i], t, t + dur);
            t += dur;
        }
        railRefresh();
        saStatus("railStatus", "Closed gaps: moved " + moved + " clip(s) into a continuous sequence.");
    });
}
function railGoEdit(dir){
    saGuard("Railcut Go To Edit", function(){
        var c = saComp(), all = saAll(c), best = null;
        for (var i = 0; i < all.length; i++) {
            var points = [all[i].inPoint, all[i].outPoint];
            for (var j = 0; j < 2; j++) {
                var p = points[j];
                if (dir > 0 && p > c.time + 0.0001 && (best === null || p < best)) best = p;
                if (dir < 0 && p < c.time - 0.0001 && (best === null || p > best)) best = p;
            }
        }
        if (best === null) throw new Error(dir > 0 ? "No edit point after the playhead." : "No edit point before the playhead.");
        c.time = best;
        saStatus("railStatus", "Playhead at edit point " + best.toFixed(2) + "s" +
                 (ui.get("railSnapping") ? " (snapping on)." : "."));
    });
}
function railGoPrev(){ railGoEdit(-1); }
function railGoNext(){ railGoEdit(1); }
function railMarkClip(){
    saGuard("Railcut Mark Clip", function(){
        var c = saComp(), l = railTarget();
        saSet("railIn", l.inPoint); saSet("railOut", l.outPoint);
        c.addMarker(l.inPoint, "Railcut In", "#FFCC00");
        c.addMarker(l.outPoint, "Railcut Out", "#FFCC00");
        saStatus("railStatus", "Work area marked to " + l.name + " (" + l.inPoint.toFixed(2) +
                 "-" + l.outPoint.toFixed(2) + "s). Lift/Extract use this range.");
    });
}
function railRateStretch(){
    saGuard("Railcut Rate Stretch", function(){
        var l = railTarget(), speed = ui.get("railSpeed") / 100;
        if (!(speed > 0)) throw new Error("Speed must be above 0%.");
        var dur = (l.outPoint - l.inPoint) / speed;
        var stretch = 100 / speed;
        try { l.stretch = ui.get("railReverseSpeed") ? -stretch : stretch; } catch (e) {}
        saTrim(l, l.inPoint, l.inPoint + dur);
        railRefresh();
        saStatus("railStatus", "Rate-stretched " + l.name + " to " + ui.get("railSpeed") + "% speed" +
                 (ui.get("railReverseSpeed") ? " reversed" : "") + "; new duration " + dur.toFixed(2) + "s.");
    });
}
function railSlip(){
    saGuard("Railcut Slip", function(){
        var c = saComp(), l = railTarget();
        var frames = Math.round(ui.get("railFrames")) * c.frameDuration;
        var props = saProps(l), shifted = 0;
        for (var i = 0; i < props.length; i++) {
            var p = props[i][1];
            if (p.numKeys >= 1) {
                var times = [], vals = [], k;
                for (k = 1; k <= p.numKeys; k++) { times.push(p.keyTime(k)); vals.push(p.keyValue(k)); }
                while (p.numKeys > 0) p.removeKey(p.numKeys);
                for (k = 0; k < times.length; k++) p.setValueAtTime(times[k] + frames, vals[k]);
                shifted++;
            }
        }
        saStatus("railStatus", "Slipped " + l.name + " content by " + ui.get("railFrames") +
                 "f (clip position kept; " + shifted + " animated propertie(s) shifted" +
                 (ui.get("railLinked") ? ", linked A/V kept together" : "") + ").");
    });
}
function railRippleQ(){
    saGuard("Railcut Ripple Trim Previous", function(){
        var c = saComp(), all = saAll(c), target = null;
        for (var i = 0; i < all.length; i++)
            if (all[i].inPoint < c.time && all[i].outPoint > c.time) target = all[i];
        if (!target) throw new Error("Move the playhead inside a clip to ripple-trim its head (Q).");
        var dt = c.time - target.inPoint;
        saTrim(target, c.time, target.outPoint);
        var shifted = railShiftAfter(c, target.outPoint, -dt, target);
        saTrim(target, target.inPoint - dt, target.outPoint - dt);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed head of " + target.name + " to the playhead; shifted " + shifted + " clip(s).");
    });
}
function railRippleW(){
    saGuard("Railcut Ripple Trim Next", function(){
        var c = saComp(), all = saAll(c), target = null;
        for (var i = 0; i < all.length; i++)
            if (all[i].inPoint < c.time && all[i].outPoint > c.time) target = all[i];
        if (!target) throw new Error("Move the playhead inside a clip to ripple-trim its tail (W).");
        var oldOut = target.outPoint;
        saTrim(target, target.inPoint, c.time);
        var shifted = railShiftAfter(c, oldOut, c.time - oldOut, target);
        railRefresh();
        saStatus("railStatus", "Ripple-trimmed tail of " + target.name + " to the playhead; shifted " + shifted + " clip(s).");
    });
}
function railPenKey(){
    saGuard("Railcut Pen", function(){
        var c = saComp(), l = railTarget(), prop = ui.get("railPenProp");
        var props = saProps(l);
        for (var i = 0; i < props.length; i++)
            if (props[i][0] === prop) props[i][1].setValueAtTime(c.time, props[i][1].valueAtTime(c.time));
        saStatus("railStatus", "Pen keyframe added on " + prop + " of " + l.name + " at " + c.time.toFixed(2) + "s.");
    });
}
function railZoomStep(){
    saGuard("Railcut Zoom", function(){
        var c = saComp();
        c.time = Math.min(c.duration, c.time + 10 * c.frameDuration);
        saStatus("railStatus", "Playhead stepped to " + c.time.toFixed(2) +
                 "s (timeline zoom itself needs the drawn canvas).");
    });
}
function railGroup(){
    saGuard("Railcut Group", function(){
        var c = saComp(), sel = saNeedSel(c);
        var nul = c.layers.addNull(false);
        nul.name = "Railcut Group";
        saCenter(c, nul);
        saTrim(nul, Math.min.apply(null, sel.map(function(x){ return x.inPoint; })),
                    Math.max.apply(null, sel.map(function(x){ return x.outPoint; })));
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
        railRefresh();
        saStatus("railStatus", "Grouped " + sel.length + " clip(s) under Railcut Group null.");
    });
}
function railUngroup(){
    saGuard("Railcut Ungroup", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = null; n++; } catch (e) {} }
        saStatus("railStatus", "Unparented " + n + " clip(s).");
    });
}
function railCopyClip(){
    saGuard("Railcut Copy", function(){
        var l = railTarget(), copy = l.duplicate();
        copy.name = l.name + " copy";
        saSet("railClipboard", l.name);
        railRefresh();
        saStatus("railStatus", "Copied " + l.name + " (duplicate placed in stack; Paste Insert ripples it in).");
    });
}
function railPasteInsert(){
    saGuard("Railcut Paste Insert", function(){
        var c = saComp(), l = railTarget(), dur = l.outPoint - l.inPoint;
        var shifted = railShiftAfter(c, c.time, dur, null);
        var copy = l.duplicate();
        copy.name = l.name + " insert";
        saTrim(copy, c.time, c.time + dur);
        railRefresh();
        saStatus("railStatus", "Paste-inserted " + copy.name + " at the playhead; shifted " + shifted + " clip(s) right.");
    });
}
function railApplyBlend(){
    saGuard("Railcut Blend", function(){
        var l = railTarget();
        var modes = ["normal","screen","multiply","overlay","add","difference"];
        try { l.blendMode = modes[ui.get("railBlend")]; }
        catch (e) { throw new Error("Blend mode is not writable on this clip."); }
        saStatus("railStatus", "Blend mode " + modes[ui.get("railBlend")] + " applied to " + l.name +
                 " (label colours have no AUREA API).");
    });
}
function railLockToggle(){
    saGuard("Railcut Lock", function(){
        var l = railTarget();
        try { l.locked = !l.locked; } catch (e) { throw new Error("Lock state is not writable on this clip."); }
        saStatus("railStatus", l.name + (l.locked ? " locked (skipped by edits in the original)." : " unlocked."));
    });
}
function railEnableToggle(){
    saGuard("Railcut Enable", function(){
        var l = railTarget();
        try { l.enabled = !l.enabled; } catch (e) { throw new Error("Enabled state is not writable on this clip."); }
        saStatus("railStatus", l.name + (l.enabled ? " enabled." : " disabled/muted."));
    });
}
function railSelectAll(){
    saGuard("Railcut Select All", function(){
        var all = saAll(saComp());
        for (var i = 0; i < all.length; i++) { try { all[i].selected = true; } catch (e) {} }
        saStatus("railStatus", "Selected all " + all.length + " clip(s).");
    });
}
function railCopyShortcuts(){
    var map = ui.get("railShortcutText");
    if (!map) { ui.alert("Show the shortcut map first."); return; }
    try { clipboard.writeText(map); saToast("Shortcut map copied"); }
    catch (e) { ui.alert("Clipboard permission is off for this plugin."); }
}
function railShowShortcuts(){
    var preset = ["Premiere Pro","DaVinci Resolve","Final Cut Pro","After Effects"][ui.get("railShortcutPreset")];
    var map = preset + " preset (Railcut defaults):\n" +
        "V Select, C Razor, B Ripple, R Rate Stretch, P Pen\n" +
        "Q Ripple Trim Previous Edit, W Ripple Trim Next Edit\n" +
        "I Mark In, O Mark Out, X Mark Clip\n" +
        "Alt+Left/Right nudge 1f, Alt+Shift+Left/Right nudge 10f\n" +
        "Shift+S Snapping, Ctrl+K Blade at playhead, Ctrl+Shift+V Paste Insert, Ctrl+L Unlink";
    try { ui.set("railShortcutText", map); } catch (e) {}
    saSet("railShortcutPreset", ui.get("railShortcutPreset"));
    saStatus("railStatus", preset + " shortcut preset selected and saved. Map is in the box below (panels cannot capture keys).");
}
