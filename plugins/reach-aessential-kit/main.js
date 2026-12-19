// Reach AEssential Kit - independent AUREA panel implementation.
// Not affiliated with Reach.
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

var REACH_CMDS = [
["Center Anchor Point","anchorCenter"],["Anchor Top-Left","anchorTL"],
["Anchor Bottom-Right","anchorBR"],["Align Left","alignL"],["Align Center X","alignCX"],
["Align Right","alignR"],["Align Top","alignT"],["Align Middle Y","alignCY"],
["Align Bottom","alignB"],["Distribute Horizontally","distH"],["Distribute Vertically","distV"],
["Shift Layers +10f","shiftPlus"],["Shift Layers -10f","shiftMinus"],
["Sort Layers by In Point","sortIn"],["Master Null","masterNull"],
["Fit Adjustment Above","fitAdjust"],["Easy Ease All Keys","easeAll"],
["Hold All Keys","holdAll"],["Linear All Keys","linearAll"],
["Reverse Keyframes","reverseKeys"],["Mirror Keyframes","mirrorKeys"],
["Remove Useless Keyframes","cleanKeys"],["Bounce Expression","bounce"],
["Wiggle Expression","wiggle"],["Loop Out Expression","loopOut"],
["BPM Markers","bpm"],["Golden Ratio Guides","golden"],
["Camera + Orbit Null","cameraRig"],["Select Text Layers","selText"],
["Select 3D Layers","sel3d"],["Select Null Layers","selNull"],
["Find and Replace Text","findReplace"],["Trim to Playhead (head)","trimHead"],
["Trim to Playhead (tail)","trimTail"],["Remove All Effects","clearFx"],
["Remove All Expressions","clearExpr"]];
function reachShowCmds() {
    var q = String(ui.get("reachSearch") || "").toLowerCase(), items = [];
    var marks = saGet("reachBookmarks", []);
    for (var i = 0; i < REACH_CMDS.length; i++) {
        if (!q || REACH_CMDS[i][0].toLowerCase().indexOf(q) >= 0) {
            items.push({id: REACH_CMDS[i][1],
                        label: (marks.indexOf(REACH_CMDS[i][1]) >= 0 ? "* " : "") + REACH_CMDS[i][0],
                        detail: "command"});
        }
    }
    try { ui.setItems("reachCmds", items); } catch (e) {}
    saStatus("reachStatus", items.length + " command(s). Pick one and Run.");
}
function reachSearchChanged() { reachShowCmds(); }
function reachBookmark() {
    var id = ui.get("reachCmds");
    if (!id) { ui.alert("Pick a command first."); return; }
    var marks = saGet("reachBookmarks", []), i = marks.indexOf(id);
    if (i >= 0) marks.splice(i, 1); else marks.push(id);
    saSet("reachBookmarks", marks);
    reachShowCmds();
}
function reachRunPicked() {
    var id = ui.get("reachCmds");
    if (!id) { ui.alert("Pick a command first."); return; }
    reachRun(id);
}
function reachAnchor(c, sel, fx, fy) {
    for (var i = 0; i < sel.length; i++) {
        var p = sel[i].position.value;
        try { sel[i].anchorPoint.setValue([fx * 100, fy * 100]); } catch (e) {}
        try { sel[i].position.setValue(p); } catch (e) {}
    }
    return "Anchor moved on " + sel.length + " layer(s) (position kept).";
}
function reachAlign(c, sel, mode) {
    var xs = [], ys = [], i;
    for (i = 0; i < sel.length; i++) { var p = sel[i].position.value; xs.push(p[0]); ys.push(p[1]); }
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
    var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    for (i = 0; i < sel.length; i++) {
        var q = sel[i].position.value.slice();
        if (mode === "L") q[0] = minX; if (mode === "CX") q[0] = (minX + maxX) / 2;
        if (mode === "R") q[0] = maxX; if (mode === "T") q[1] = minY;
        if (mode === "CY") q[1] = (minY + maxY) / 2; if (mode === "B") q[1] = maxY;
        sel[i].position.setValue(q);
    }
    return "Aligned " + sel.length + " layer(s).";
}
function reachDistribute(c, sel, horizontal) {
    if (sel.length < 3) throw new Error("Select at least 3 layers to distribute.");
    var idx = horizontal ? 0 : 1;
    var sorted = sel.slice().sort(function(a,b){ return a.position.value[idx] - b.position.value[idx]; });
    var first = sorted[0].position.value[idx], last = sorted[sorted.length-1].position.value[idx];
    for (var i = 1; i < sorted.length - 1; i++) {
        var p = sorted[i].position.value.slice();
        p[idx] = first + (last - first) * i / (sorted.length - 1);
        sorted[i].position.setValue(p);
    }
    return "Distributed " + sel.length + " layer(s).";
}
function reachEachProp(sel, fn) {
    var n = 0;
    for (var i = 0; i < sel.length; i++) {
        var props = saProps(sel[i]);
        for (var j = 0; j < props.length; j++) n += fn(props[j][1]) || 0;
    }
    return n;
}
function reachInterp(sel, type) {
    var n = reachEachProp(sel, function(p) {
        var c = 0;
        for (var k = 1; k <= p.numKeys; k++) { try { p.setInterpolationTypeAtKey(k, type); c++; } catch (e) {} }
        return c;
    });
    if (!n) throw new Error("No keyframes on the selected layers' transform properties.");
    return "Set " + n + " keyframe(s) to " + type + ".";
}
function reachRetimeKeys(sel, mirror) {
    var n = reachEachProp(sel, function(p) {
        if (p.numKeys < 2) return 0;
        var times = [], vals = [], k;
        for (k = 1; k <= p.numKeys; k++) { times.push(p.keyTime(k)); vals.push(p.keyValue(k)); }
        var t0 = times[0], t1 = times[times.length - 1];
        while (p.numKeys > 0) p.removeKey(p.numKeys);
        for (k = 0; k < times.length; k++) {
            var t = mirror ? (t0 + (t1 - times[k])) : times[k];
            var v = mirror ? vals[k] : vals[times.length - 1 - k];
            p.setValueAtTime(t, v);
        }
        return times.length;
    });
    if (!n) throw new Error("No animated transform properties with 2+ keys on the selection.");
    return (mirror ? "Mirrored " : "Reversed ") + n + " keyframe(s).";
}
function reachCleanKeys(sel) {
    var removed = reachEachProp(sel, function(p) {
        var gone = 0;
        for (var k = p.numKeys; k >= 2; k--) {
            if (JSON.stringify(p.keyValue(k)) === JSON.stringify(p.keyValue(k - 1))) {
                p.removeKey(k); gone++;
            }
        }
        return gone;
    });
    return "Removed " + removed + " duplicate-value keyframe(s).";
}
function reachExpr(c, sel, expr, propName) {
    var done = 0;
    for (var i = 0; i < sel.length; i++) {
        var p = null;
        try { p = sel[i].property(propName); } catch (e) { p = null; }
        if (!p) { var props = saProps(sel[i]); for (var j = 0; j < props.length; j++) if (props[j][0] === propName) p = props[j][1]; }
        if (p) { p.expression = expr; p.expressionEnabled = true; done++; }
    }
    if (!done) throw new Error("Could not reach " + propName + " on the selection.");
    return "Expression applied to " + propName + " on " + done + " layer(s).";
}
function reachRun(id) {
    saGuard("Reach " + id, function(){
        var c = saComp(), msg = "";
        var needsSel = ["selText","sel3d","selNull","bpm","golden","cameraRig"].indexOf(id) < 0;
        var sel = needsSel ? saNeedSel(c) : saSel(c);
        var i, l;
        if (id === "anchorCenter") msg = reachAnchor(c, sel, 0.5, 0.5);
        else if (id === "anchorTL") msg = reachAnchor(c, sel, 0, 0);
        else if (id === "anchorBR") msg = reachAnchor(c, sel, 1, 1);
        else if (id.indexOf("align") === 0) msg = reachAlign(c, sel, id.substring(5));
        else if (id === "distH") msg = reachDistribute(c, sel, true);
        else if (id === "distV") msg = reachDistribute(c, sel, false);
        else if (id === "shiftPlus" || id === "shiftMinus") {
            var dt = (id === "shiftPlus" ? 10 : -10) * c.frameDuration;
            for (i = 0; i < sel.length; i++) saTrim(sel[i], Math.max(0, sel[i].inPoint + dt), sel[i].outPoint + dt);
            msg = "Shifted " + sel.length + " layer(s) by " + (dt > 0 ? "+" : "") + "10 frames.";
        }
        else if (id === "sortIn") {
            var sorted = saAll(c).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
            for (i = 0; i < sorted.length; i++) { try { sorted[i].moveTo(i + 1); } catch (e) {} }
            msg = "Sorted " + sorted.length + " layers by in point (top = earliest).";
        }
        else if (id === "masterNull") {
            var nul = c.layers.addNull(false);
            nul.name = "Master Null";
            saCenter(c, nul);
            for (i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
            msg = "Master Null created and " + sel.length + " layer(s) parented.";
        }
        else if (id === "fitAdjust") {
            var adj = saAdjustment(c, "Adjustment");
            var tIn = Math.min.apply(null, sel.map(function(x){ return x.inPoint; }));
            var tOut = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
            saTrim(adj, tIn, tOut);
            saPlaceAbove(adj, sel[0]);
            msg = "Adjustment layer fitted above the selection (set blend to adjustment if needed).";
        }
        else if (id === "easeAll") msg = reachInterp(sel, "ease");
        else if (id === "holdAll") msg = reachInterp(sel, "hold");
        else if (id === "linearAll") msg = reachInterp(sel, "linear");
        else if (id === "reverseKeys") msg = reachRetimeKeys(sel, false);
        else if (id === "mirrorKeys") msg = reachRetimeKeys(sel, true);
        else if (id === "cleanKeys") msg = reachCleanKeys(sel);
        else if (id === "bounce") msg = reachExpr(c, sel,
            "var n=0; if(numKeys>0){var k=nearestKey(time); if(k.time<=time){var t=time-k.time; n=Math.abs(Math.sin(t*6))*Math.exp(-3*t)*40;}} value-[0,n]", "Position");
        else if (id === "wiggle") msg = reachExpr(c, sel, "wiggle(2, 25)", ui.get("reachProp"));
        else if (id === "loopOut") msg = reachExpr(c, sel, "loopOut(\"cycle\")", ui.get("reachProp"));
        else if (id === "bpm") {
            var bpm = Math.max(20, ui.get("reachBpm")), beat = 60 / bpm, count = 0;
            for (var t = 0; t <= c.duration; t += beat) { c.addMarker(t, "Beat " + (++count), "#FFCC00"); }
            msg = "Added " + count + " BPM markers at " + bpm + " BPM.";
        }
        else if (id === "golden") {
            var ratios = [0.382, 0.5, 0.618];
            for (i = 0; i < ratios.length; i++) {
                var v = c.layers.addShape("line"); v.name = "Golden V " + ratios[i];
                try { v.position.setValue([c.width * ratios[i], c.height / 2]); } catch (e) {}
                var h = c.layers.addShape("line"); h.name = "Golden H " + ratios[i];
                try { h.position.setValue([c.width / 2, c.height * ratios[i]]); h.rotation.setValue(90); } catch (e) {}
            }
            msg = "Golden-ratio guide lines added (delete them before export).";
        }
        else if (id === "cameraRig") {
            var cam = c.layers.addCamera(); cam.name = "Camera";
            var orbit = c.layers.addNull(true); orbit.name = "Orbit Null";
            saCenter(c, orbit);
            try { cam.parent = orbit; } catch (e) {}
            msg = "Camera + Orbit Null created. Rotate the null to orbit.";
        }
        else if (id === "selText" || id === "sel3d" || id === "selNull") {
            var all = saAll(c), n = 0;
            for (i = 0; i < all.length; i++) {
                var hit = (id === "selText" && all[i].type === "text") ||
                          (id === "sel3d" && all[i].threeD) ||
                          (id === "selNull" && all[i].type === "null");
                try { all[i].selected = !!hit; } catch (e) {}
                if (hit) n++;
            }
            msg = "Selected " + n + " layer(s).";
        }
        else if (id === "findReplace") {
            var find = ui.get("reachFind"), repl = ui.get("reachReplace"), changed = 0;
            if (!find) throw new Error("Type the text to find first (Layers tab).");
            for (i = 0; i < sel.length; i++) {
                l = sel[i];
                if (l.type === "text" && l.text && l.text.indexOf(find) >= 0) {
                    l.text = l.text.split(find).join(repl); changed++;
                } else if (l.name.indexOf(find) >= 0) {
                    l.name = l.name.split(find).join(repl); changed++;
                }
            }
            msg = "Replaced text in " + changed + " layer(s).";
        }
        else if (id === "trimHead" || id === "trimTail") {
            for (i = 0; i < sel.length; i++) {
                if (id === "trimHead") saTrim(sel[i], c.time, sel[i].outPoint);
                else saTrim(sel[i], sel[i].inPoint, c.time);
            }
            msg = "Trimmed " + sel.length + " layer(s) to the playhead.";
        }
        else if (id === "clearFx") {
            var removed = 0;
            for (i = 0; i < sel.length; i++) {
                var fxs = saEffects(sel[i]);
                for (var j = fxs.length - 1; j >= 0; j--) { fxs[j].remove(); removed++; }
            }
            msg = "Removed " + removed + " effect(s).";
        }
        else if (id === "clearExpr") {
            var cleared = reachEachProp(sel, function(p) {
                try { if (p.expression) { p.expression = ""; return 1; } } catch (e) {}
                return 0;
            });
            msg = "Cleared " + cleared + " expression(s).";
        }
        else throw new Error("Unknown command: " + id);
        saStatus("reachStatus", msg);
        saToast(msg);
    });
}
function reachApplyExpr() {
    saGuard("Reach Expression", function(){
        var expr = ui.get("reachExprText");
        if (!expr) throw new Error("Type an expression first.");
        var msg = reachExpr(saComp(), saNeedSel(saComp()), expr, ui.get("reachProp"));
        saStatus("reachStatus", msg);
    });
}
function reachSaveExpr() {
    var name = ui.get("reachExprName"), expr = ui.get("reachExprText");
    if (!name || !expr) { ui.alert("Give the expression a name and code first."); return; }
    var lib = saGet("reachExprLib", {});
    lib[name] = expr;
    saSet("reachExprLib", lib);
    reachShowExprLib();
    saStatus("reachStatus", "Saved expression \"" + name + "\".");
}
function reachShowExprLib() {
    var lib = saGet("reachExprLib", {}), items = [];
    for (var k in lib) items.push({id: k, label: k, detail: lib[k].substring(0, 40)});
    try { ui.setItems("reachExprLib", items); } catch (e) {}
}
function reachLoadExpr(id) {
    var lib = saGet("reachExprLib", {});
    if (lib[id]) { try { ui.set("reachExprText", lib[id]); ui.set("reachExprName", id); } catch (e) {} }
}
function reachDeleteExpr() {
    var id = ui.get("reachExprLib");
    var lib = saGet("reachExprLib", {});
    if (id && lib[id]) { delete lib[id]; saSet("reachExprLib", lib); reachShowExprLib(); }
}
function reachOpen() { reachShowCmds(); reachShowExprLib(); }

function reachAlignLBtn(){ reachRun("alignL"); }
function reachAlignCXBtn(){ reachRun("alignCX"); }
function reachAlignRBtn(){ reachRun("alignR"); }
function reachAnchorBtnFn(){ reachRun("anchorCenter"); }
function reachMasterBtnFn(){ reachRun("masterNull"); }
function reachFitBtnFn(){ reachRun("fitAdjust"); }
function reachReplaceBtnFn(){ reachRun("findReplace"); }
function reachEaseBtnFn(){ reachRun("easeAll"); }
function reachHoldBtnFn(){ reachRun("holdAll"); }
function reachLinearBtnFn(){ reachRun("linearAll"); }
function reachReverseBtnFn(){ reachRun("reverseKeys"); }
function reachMirrorBtnFn(){ reachRun("mirrorKeys"); }
function reachCleanBtnFn(){ reachRun("cleanKeys"); }
function reachBounceBtnFn(){ reachRun("bounce"); }
function reachBpmBtnFn(){ reachRun("bpm"); }
function reachGoldenBtnFn(){ reachRun("golden"); }
function reachCamBtnFn(){ reachRun("cameraRig"); }
function reachSortBtnFn(){ reachRun("sortIn"); }


function reachApplyEase(){
    saGuard("Reach Easing", function(){
        var sel = saNeedSel(saComp()), preset = ui.get("reachEasePreset");
        var types = ["ease","ease","ease","ease","ease","ease","hold","linear"];
        var n = reachEachProp(sel, function(p){
            var c = 0;
            for (var k = 1; k <= p.numKeys; k++) {
                try { p.setInterpolationTypeAtKey(k, types[preset]); c++; } catch (e) {}
                try { p.setTemporalEaseAtKey(k, ui.get("reachEaseIn")/100, ui.get("reachEaseOut")/100); } catch (e) {}
            }
            return c;
        });
        if (!n) throw new Error("No keyframes on the selected layers' transform properties. Add keys first.");
        saStatus("reachStatus", "Applied easing preset to " + n + " keyframe(s), in " +
                 ui.get("reachEaseIn") + "% / out " + ui.get("reachEaseOut") + "% influence.");
    });
}
function reachReadEase(){
    saGuard("Reach Read Ease", function(){
        var sel = saNeedSel(saComp()), found = 0;
        reachEachProp(sel, function(p){ found += p.numKeys || 0; return 0; });
        if (!found) throw new Error("No keyframes to read on the selection.");
        saStatus("reachStatus", found + " keyframe(s) on selection. Current panel influence: in " +
                 ui.get("reachEaseIn") + "% / out " + ui.get("reachEaseOut") +
                 "% (AUREA does not expose per-key ease values to panels).");
    });
}
function reachMarkerEase(){
    saGuard("Reach Ease With Markers", function(){
        var c = saComp(), sel = saNeedSel(c);
        var kind = ["Sine","Quad","Cubic","Quart","Quint","Expo","Circ","Back","Elastic","Bounce"][ui.get("reachMarkerEase")];
        c.addMarker(c.time, "Ease " + kind + " In", "#33CCFF");
        c.addMarker(Math.min(c.duration, c.time + 1), "Ease " + kind + " Out", "#33CCFF");
        var expr = "var t=clamp((time-inPoint)/1,0,1); var e=t*t*(3-2*t); value*e; // " + kind + " marker ease (approx)";
        var msg = reachExpr(c, sel, expr, ui.get("reachProp"));
        saStatus("reachStatus", kind + " ease markers added; " + msg);
    });
}
function reachDupKeys(){
    saGuard("Reach Duplicate Keys", function(){
        var c = saComp(), sel = saNeedSel(c), n = 0;
        reachEachProp(sel, function(p){
            if (p.numKeys) { p.setValueAtTime(c.time, p.valueAtTime(c.time)); n++; }
            return 0;
        });
        if (!n) throw new Error("No animated transform properties on the selection.");
        saStatus("reachStatus", "Duplicated current key values at the playhead on " + n + " propertie(s).");
    });
}
function reachAlignTarget(){
    saGuard("Reach Align", function(){
        var c = saComp(), sel = saNeedSel(c), mode = ui.get("reachAlignTo");
        if (mode === 1) {
            for (var i = 0; i < sel.length; i++) saCenter(c, sel[i]);
            saStatus("reachStatus", "Centered " + sel.length + " layer(s) in the comp.");
        } else if (mode === 2) {
            var p = sel[0].position.value;
            for (var j = 1; j < sel.length; j++) {
                var q = sel[j].position.value.slice(); q[0] = p[0]; sel[j].position.setValue(q);
            }
            saStatus("reachStatus", "Aligned X to the first selected layer (" + sel[0].name + ").");
        } else {
            saStatus("reachStatus", reachAlign(c, sel, "CX"));
        }
    });
}
function reachCenterComp(){ saGuard("Reach Center", function(){
    var c = saComp(), sel = saNeedSel(c);
    for (var i = 0; i < sel.length; i++) saCenter(c, sel[i]);
    saStatus("reachStatus", "Centered " + sel.length + " layer(s) in comp.");
});}
function reachAnchorAt(fx, fy){ saGuard("Reach Anchor", function(){
    var c = saComp(); saStatus("reachStatus", reachAnchor(c, saNeedSel(c), fx, fy));
});}
function reachAnchorTL(){ reachAnchorAt(0,0); } function reachAnchorTC(){ reachAnchorAt(0.5,0); }
function reachAnchorTR(){ reachAnchorAt(1,0); } function reachAnchorML(){ reachAnchorAt(0,0.5); }
function reachAnchorMC(){ reachAnchorAt(0.5,0.5); } function reachAnchorMR(){ reachAnchorAt(1,0.5); }
function reachAnchorBL(){ reachAnchorAt(0,1); } function reachAnchorBC(){ reachAnchorAt(0.5,1); }
function reachAnchorBR(){ reachAnchorAt(1,1); }
function reachGrid(){
    saGuard("Reach Grid", function(){
        var c = saComp(), sel = saNeedSel(c);
        var cols = Math.max(1, Math.round(ui.get("reachGridCols"))), gap = ui.get("reachGridGap");
        var rows = Math.ceil(sel.length / cols);
        var cellW = c.width / cols, cellH = c.height / Math.max(1, rows);
        for (var i = 0; i < sel.length; i++) {
            var col = i % cols, row = Math.floor(i / cols);
            sel[i].position.setValue([cellW * (col + 0.5), cellH * (row + 0.5)]);
        }
        saStatus("reachStatus", "Arranged " + sel.length + " layer(s) in a " + cols + "-column grid (gap setting " + gap + "px noted).");
    });
}
function reachRandomPos(){
    saGuard("Reach Randomize", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++)
            sel[i].position.setValue([Math.random() * c.width, Math.random() * c.height]);
        saStatus("reachStatus", "Randomized position of " + sel.length + " layer(s) inside the comp.");
    });
}
function reachFitWidth(){
    saGuard("Reach Fit Width", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var w = sel[i].width || c.width; var s = c.width / w * 100;
                  sel[i].scale.setValue([s, s]); saCenter(c, sel[i]); done++; } catch (e) {}
        }
        if (!done) throw new Error("Could not read layer widths to fit.");
        saStatus("reachStatus", "Fitted " + done + " layer(s) to comp width.");
    });
}
function reachGuidesAround(){
    saGuard("Reach Guides", function(){
        var c = saComp(), sel = saNeedSel(c), made = 0;
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value;
            var v = c.layers.addShape("line"); v.name = "Guide V " + sel[i].name;
            try { v.position.setValue([p[0], c.height/2]); } catch (e) {}
            var h = c.layers.addShape("line"); h.name = "Guide H " + sel[i].name;
            try { h.position.setValue([c.width/2, p[1]]); h.rotation.setValue(90); } catch (e) {}
            made += 2;
        }
        saStatus("reachStatus", "Added " + made + " guide line(s) around the selection (delete before export).");
    });
}
function reachApplyLoop(){
    saGuard("Reach Loop", function(){
        var exprs = ['loopOut("cycle")','loopOut("pingpong")','loopIn("cycle")','loopIn("pingpong")','loopOut("offset")'];
        var msg = reachExpr(saComp(), saNeedSel(saComp()), exprs[ui.get("reachLoopType")], ui.get("reachProp"));
        saStatus("reachStatus", msg + " Needs at least 2 keyframes to loop.");
    });
}
function reachToggleExpr(){
    saGuard("Reach Toggle Expressions", function(){
        var sel = saNeedSel(saComp()), n = 0;
        reachEachProp(sel, function(p){
            try { if (p.expression) { p.expressionEnabled = !p.expressionEnabled; n++; } } catch (e) {}
            return 0;
        });
        if (!n) throw new Error("No expressions on the selected layers' transform properties.");
        saStatus("reachStatus", "Toggled " + n + " expression(s).");
    });
}
function reachBake(){
    saGuard("Reach Bake", function(){
        var c = saComp(), sel = saNeedSel(c), baked = 0, store = saGet("reachBaked", {});
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                var p = props[j][1];
                try {
                    if (p.expression && p.expressionEnabled) {
                        store[sel[i].name + "|" + props[j][0]] = p.expression;
                        var t0 = sel[i].inPoint, t1 = sel[i].outPoint;
                        for (var t = t0; t <= t1; t += c.frameDuration)
                            p.setValueAtTime(t, p.valueAtTime(t));
                        p.expressionEnabled = false; baked++;
                    }
                } catch (e) {}
            }
        }
        if (!baked) throw new Error("No enabled expressions to bake on the selection.");
        saSet("reachBaked", store);
        saStatus("reachStatus", "Baked " + baked + " expression(s) to per-frame keys. Unbake restores them.");
    });
}
function reachUnbake(){
    saGuard("Reach Unbake", function(){
        var sel = saNeedSel(saComp()), store = saGet("reachBaked", {}), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                var key = sel[i].name + "|" + props[j][0];
                if (store[key]) { props[j][1].expression = store[key];
                                  props[j][1].expressionEnabled = true; n++; }
            }
        }
        if (!n) throw new Error("Nothing baked for these layers. Bake first.");
        saStatus("reachStatus", "Restored " + n + " expression(s) (baked keys remain; delete them if unwanted).");
    });
}
function reachExprMarkers(){
    saGuard("Reach Expression Markers", function(){
        var c = saComp(), all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            var has = false, props = saProps(all[i]);
            for (var j = 0; j < props.length; j++) { try { if (props[j][1].expression) has = true; } catch (e) {} }
            if (has) { c.addMarker(all[i].inPoint, "Expr: " + all[i].name, "#FF66CC"); n++; }
        }
        saStatus("reachStatus", "Marked " + n + " layer(s) that carry expressions.");
    });
}
function reachCopyNames(){
    var sel;
    try { sel = saNeedSel(saComp()); } catch (e) { ui.alert(String(e.message || e)); return; }
    var lines = [];
    for (var i = 0; i < sel.length; i++) {
        var props = saProps(sel[i]);
        for (var j = 0; j < props.length; j++) lines.push(sel[i].name + " / " + props[j][0]);
    }
    try { clipboard.writeText(lines.join("\n")); saToast("Property names copied"); }
    catch (e) { ui.alert("Clipboard permission is off. Properties:\n" + lines.join("\n")); }
    saStatus("reachStatus", "Copied " + lines.length + " property name(s).");
}
function reachApplyWiggle(){
    saGuard("Reach Wiggle", function(){
        var expr = "wiggle(" + ui.get("reachWiggleFreq") + ", " + ui.get("reachWiggleAmp") + ")";
        saStatus("reachStatus", reachExpr(saComp(), saNeedSel(saComp()), expr, ui.get("reachProp")));
    });
}
function reachCti(dir){ saGuard("Reach CTI", function(){
    var c = saComp(), frames = Math.round(ui.get("reachCtiFrames"));
    c.time = Math.max(0, Math.min(c.duration, c.time + dir * frames * c.frameDuration));
    saStatus("reachStatus", "Playhead at " + c.time.toFixed(2) + "s.");
});}
function reachCtiBack(){ reachCti(-1); } function reachCtiFwd(){ reachCti(1); }
function reachSnapshot(){ saGuard("Reach Snapshot", function(){
    var c = saComp(), frame = saSnapshot(c, "reachSnap", 640);
    saStatus("reachStatus", "Snapshot of " + c.name + " @ " + c.time.toFixed(2) + "s, avg " + saAvgColor(frame) + ".");
});}
function reachSwapFill(){
    saGuard("Reach Swap Fill/Stroke", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var f = sel[i].fillColor, s = sel[i].strokeColor;
                  if (f && s) { sel[i].fillColor = s; sel[i].strokeColor = f; done++; } } catch (e) {}
        }
        if (!done) throw new Error("Selected layers expose no fill/stroke colours to swap (shape layers only).");
        saStatus("reachStatus", "Swapped fill/stroke on " + done + " layer(s).");
    });
}
function reachParaAlign(){
    saGuard("Reach Paragraph", function(){
        var sel = saNeedSel(saComp()), align = ["left","center","right"][ui.get("reachParaAlign")], done = 0;
        for (var i = 0; i < sel.length; i++) {
            if (sel[i].type === "text") { try { sel[i].textAlign = align; done++; } catch (e) {} }
        }
        if (!done) throw new Error("Select text layers first (alignment may be read-only in AUREA).");
        saStatus("reachStatus", "Paragraph align " + align + " applied to " + done + " text layer(s).");
    });
}
function reachCropComp(){
    saGuard("Reach Crop", function(){
        var c = saComp(), sel = saNeedSel(c);
        var tOut = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
        var tIn = Math.min.apply(null, sel.map(function(x){ return x.inPoint; }));
        c.duration = tOut;
        saStatus("reachStatus", "Comp trimmed to selection end " + tOut.toFixed(2) +
                 "s (start " + tIn.toFixed(2) + "s). AUREA panels cannot crop comp size or precompose.");
    });
}
