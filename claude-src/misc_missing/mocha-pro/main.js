// Mocha Pro - independent AUREA panel implementation.
// Not affiliated with Boris FX.
// ---- shared panel library (misc_missing batch) ----
function mmComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function mmAll(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
    return out;
}
function mmSel(c) { return c.selectedLayers || []; }
function mmNeedSel(c) {
    var s = mmSel(c);
    if (!s.length) throw new Error("Select at least one layer first.");
    return s;
}
function mmGuard(name, fn) {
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
function mmStatus(id, msg) { try { ui.setText(id, msg); } catch (e) {} }
function mmGet(key, dflt) {
    try { var v = storage.get(key); return (v === null || v === undefined) ? dflt : v; }
    catch (e) { return dflt; }
}
function mmSet(key, v) { try { storage.set(key, v); } catch (e) {} }
function mmCopy(txt, statusId, what) {
    try { clipboard.writeText(txt); mmStatus(statusId, what + " copied to clipboard."); }
    catch (e) { ui.alert("Clipboard unavailable: " + e); }
}
function mmPad(n, w) { var s = String(n); while (s.length < w) s = "0" + s; return s; }
function mmCenter(c, layer) {
    try { layer.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
}
function mmTextLayer(c, name, body) {
    var l = c.layers.addText(body);
    l.name = name;
    mmCenter(c, l);
    return l;
}
function mmTryFx(layer, key, prop, value) {
    try {
        var fx = layer.addEffect(key);
        if (fx && prop) { try { fx.property(prop).setValue(value); } catch (e) {} }
        return !!fx;
    } catch (e) { return false; }
}

function moShapeName() { return String(ui.get("moName") || "Mocha Shape"); }
function moCreateShape() {
  mmGuard("Mocha Pro Create Shape", function() {
    var c = mmComp();
    var shapes = ["roundedSquare", "circle", "star", "hexagon", "triangle", "ring"];
    var l = c.layers.addShape(shapes[Math.round(ui.get("moShape"))] || "roundedSquare");
    l.name = moShapeName();
    mmCenter(c, l);
    var w = ui.get("moWidth") / 100, h = ui.get("moHeight") / 100;
    try { l.scale.setValue([w * 100, h * 100]); } catch (e) {}
    try { l.opacity.setValue(ui.get("moFeather") > 0 ? 85 : 100); } catch (e) {}
    mmSet("moShapeLayer", l.name);
    mmStatus("moStatus", "Track shape '" + l.name + "' created. Keyframe it over the surface; no planar tracker runs in AUREA.");
  });
}
function moCornerNulls() {
  mmGuard("Mocha Pro Corner Nulls", function() {
    var c = mmComp(), w = c.width * ui.get("moWidth") / 200, h = c.height * ui.get("moHeight") / 200;
    var cx = c.width / 2, cy = c.height / 2, names = ["UL", "UR", "LR", "LL"];
    var pts = [[cx - w, cy - h], [cx + w, cy - h], [cx + w, cy + h], [cx - w, cy + h]];
    for (var i = 0; i < 4; i++) {
      var n = c.layers.addNull(false);
      n.name = moShapeName() + " Corner " + names[i];
      try { n.position.setValue(pts[i]); } catch (e) {}
    }
    mmStatus("moStatus", "4 corner-pin nulls created around the shape. Animate them to follow the plane.");
  });
}
function moManualTrack() {
  mmGuard("Mocha Pro Manual Track", function() {
    var c = mmComp(), sel = mmNeedSel(c);
    var dx = ui.get("moDriftX"), dy = ui.get("moDriftY");
    var t0 = c.time, t1 = Math.min(c.duration, t0 + ui.get("moTrackDur"));
    for (var i = 0; i < sel.length; i++) {
      var p = sel[i].position, cur = [c.width / 2, c.height / 2];
      try { cur = p.value || cur; } catch (e) {}
      p.setValueAtTime(t0, [cur[0], cur[1]]);
      p.setValueAtTime(t1, [cur[0] + dx, cur[1] + dy]);
      if (ui.get("moStabilize")) {
        p.setValueAtTime(t0, [cur[0] - dx, cur[1] - dy]);
        p.setValueAtTime(t1, [cur[0], cur[1]]);
      }
    }
    try { c.addMarker(t0, "Mocha track start", "#FF66CC"); } catch (e) {}
    mmStatus("moStatus", "Manual track keyframes set on " + sel.length +
      " layer(s) over " + ui.get("moTrackDur") + "s. Refine per frame - this is not automatic planar tracking.");
  });
}
function moInsert() {
  mmGuard("Mocha Pro Insert", function() {
    var c = mmComp();
    var l = c.layers.addSolid([0.9, 0.9, 0.92], moShapeName() + " Insert",
                              Math.round(c.width * ui.get("moWidth") / 100),
                              Math.round(c.height * ui.get("moHeight") / 100));
    mmCenter(c, l);
    mmTextLayer(c, moShapeName() + " Insert label", "INSERT\n(replace with artwork)");
    mmStatus("moStatus", "Insert placeholder created at shape size; parent it to the corner nulls.");
  });
}
function moRemovePlate() {
  mmGuard("Mocha Pro Clean Plate", function() {
    var c = mmComp();
    var l = c.layers.addSolid([0.5, 0.5, 0.5], moShapeName() + " Clean Plate",
                              Math.round(c.width * ui.get("moWidth") / 100),
                              Math.round(c.height * ui.get("moHeight") / 100));
    mmCenter(c, l);
    try { l.opacity.setValue(60); } catch (e) {}
    mmStatus("moStatus", "Clean-plate placeholder created. Paint/clone the real plate externally or with masks.");
  });
}
function moExport() {
  var corners = {};
  try {
    var c = mmComp(), layers = moCornerLayers(c), names = ["UL","UR","LR","LL"];
    for (var i = 0; i < 4; i++) {
      if (!layers[i]) continue;
      var p = layers[i].position, keys = [];
      for (var k = 1; k <= (p.numKeys || 0); k++)
        keys.push({t: p.keyTime(k), pos: p.keyValue(k)});
      corners[names[i]] = keys;
    }
  } catch (e) {}
  var payload = {tool:"Mocha Pro (AUREA panel)", shape:moShapeName(),
    cornerKeys: corners,
    shapeType:ui.get("moShape"), widthPct:ui.get("moWidth"), heightPct:ui.get("moHeight"),
    feather:ui.get("moFeather"), drift:[ui.get("moDriftX"), ui.get("moDriftY")],
    note:"Manual keyframe track; no planar/PowerMesh/AI tracking in AUREA."};
  mmCopy(JSON.stringify(payload, null, 2), "moStatus", "Track data");
}
function moOpen() { mmStatus("moStatus", "Create a shape, corner nulls, then manual-track. Automatic planar tracking is not available in AUREA."); }

// ---- V3 Studio tools (group D) ----
var V3_NAME = "Mocha Pro";
var V3_CONTROLS = [["moName", "Mocha Shape"], ["moShape", 0], ["moWidth", 40], ["moHeight", 30], ["moFeather", 4], ["moDriftX", 120], ["moDriftY", 40], ["moTrackDur", 3], ["moStabilize", false], ["v3PresetName", "My Preset"], ["v3Scope", 0], ["v3Mode", 0], ["v3Amount", 0], ["v3Duration", 0.8], ["v3Stagger", 2], ["v3Seed", 1], ["v3Keyframes", true], ["v3Prefix", ""], ["v3ExtraMode", 0], ["v3ExtraAmt", 40]];
var V3_OPA = "stagger", V3_OPB = "fade", V3_OPC = "summary";
function v3Status(msg) { try { ui.setText("v3Status", msg); } catch (e) {} }
function v3Guard(label, fn) {
    try {
        try { app.beginUndoGroup(V3_NAME + " " + label); } catch (e0) {}
        var r = fn();
        try { app.endUndoGroup(); } catch (e1) {}
        return r;
    } catch (e) {
        try { app.endUndoGroup(); } catch (e2) {}
        var msg = String(e && e.message ? e.message : e);
        v3Status("Error: " + msg);
        try { ui.alert(V3_NAME + ": " + msg); } catch (e3) {}
    }
}
function v3Comp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first, then try again.");
    return c;
}
function v3AllLayers(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
    return out;
}
function v3Layers(c) {
    var scope = Math.round(Number(ui.get("v3Scope")) || 0);
    var layers = scope === 1 ? v3AllLayers(c) : (c.selectedLayers || []);
    if (!layers.length)
        throw new Error(scope === 1 ? "This composition has no layers yet."
                                    : "Select at least one layer first (or set Scope to All layers).");
    return layers;
}
function v3Settings() {
    var s = {};
    for (var i = 0; i < V3_CONTROLS.length; i++) {
        try { s[V3_CONTROLS[i][0]] = ui.get(V3_CONTROLS[i][0]); } catch (e) {}
    }
    return s;
}
function v3ApplySettings(s) {
    var n = 0;
    for (var i = 0; i < V3_CONTROLS.length; i++) {
        var id = V3_CONTROLS[i][0];
        if (s && s[id] !== undefined) { try { ui.set(id, s[id]); n++; } catch (e) {} }
    }
    return n;
}
function v3PresetName() {
    var name = String(ui.get("v3PresetName") || "").trim();
    if (!name) throw new Error("Type a preset name first.");
    return name;
}
function v3SavePreset() {
    v3Guard("Save Preset", function () {
        var name = v3PresetName(), all = {};
        try { all = storage.get("v3Presets") || {}; } catch (e) {}
        all[name] = v3Settings();
        storage.set("v3Presets", all);
        v3Status("Saved panel preset \"" + name + "\" (" + Object.keys(all).length + " stored).");
    });
}
function v3LoadPreset() {
    v3Guard("Load Preset", function () {
        var name = v3PresetName(), all = {};
        try { all = storage.get("v3Presets") || {}; } catch (e) {}
        if (!all[name]) throw new Error("No saved preset named \"" + name + "\". Save it first, or check the spelling.");
        var n = v3ApplySettings(all[name]);
        v3Status("Loaded preset \"" + name + "\" (" + n + " controls restored).");
    });
}
function v3ResetPanel() {
    v3Guard("Reset Panel", function () {
        var d = {};
        for (var i = 0; i < V3_CONTROLS.length; i++) d[V3_CONTROLS[i][0]] = V3_CONTROLS[i][1];
        var n = v3ApplySettings(d);
        v3Status("Panel reset to defaults (" + n + " controls).");
    });
}
function v3CopySettings() {
    v3Guard("Copy Settings", function () {
        var txt = JSON.stringify({tool: V3_NAME, version: "3.0.0", settings: v3Settings()}, null, 2);
        try { clipboard.writeText(txt); v3Status("Settings copied to clipboard as JSON."); }
        catch (e) { ui.alert(txt); v3Status("Clipboard unavailable; settings shown in a dialog instead."); }
    });
}
function v3Rand(seed) {
    var s = (Math.abs(Math.round(seed)) % 2147483646) + 1;
    return function () { s = (s * 48271) % 2147483647; return s / 2147483647; };
}
function v3Prop(layer, names) {
    for (var i = 0; i < names.length; i++) if (layer[names[i]]) return layer[names[i]];
    return null;
}
function v3SetProp(layer, names, value, t, keyframed) {
    var p = v3Prop(layer, names);
    if (!p) return false;
    try {
        if (keyframed && p.setValueAtTime) p.setValueAtTime(t, value);
        else if (p.setValue) p.setValue(value);
        else return false;
        return true;
    } catch (e) { return false; }
}
function v3Run(op, label) {
    v3Guard(label, function () {
        var c = v3Comp(), layers = v3Layers(c);
        var amount = Number(ui.get("v3Amount")) || 0;
        var dur = Math.max(0.05, Number(ui.get("v3Duration")) || 0.8);
        var staggerF = Number(ui.get("v3Stagger")) || 0;
        var mode = Math.round(Number(ui.get("v3Mode")) || 0);
        var keyframed = !!ui.get("v3Keyframes");
        var prefix = String(ui.get("v3Prefix") || "");
        var fps = c.frameRate || 25, t0 = c.time || 0, done = 0, i, l;
        var rnd = v3Rand(Number(ui.get("v3Seed")) || 1);
        if (op === "summary") {
            var lines = [V3_NAME + " summary", c.name + " " + c.width + "x" + c.height +
                         " @ " + fps + "fps, " + layers.length + " layer(s)"];
            for (i = 0; i < layers.length; i++)
                lines.push((i + 1) + ". " + layers[i].name +
                           "  in " + Number(layers[i].inPoint || 0).toFixed(2) +
                           "s out " + Number(layers[i].outPoint || 0).toFixed(2) + "s");
            lines.push(JSON.stringify(v3Settings()));
            var tl = c.layers.addText(lines.join("\n"));
            tl.name = V3_NAME + " Summary";
            try { tl.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
            v3Status("Summary text layer created (" + layers.length + " layers listed).");
            return;
        }
        for (i = 0; i < layers.length; i++) {
            l = layers[i];
            var t = t0 + i * staggerF / fps, ok = false;
            try {
                if (op === "stagger") {
                    var shift = i * (staggerF || 2) / fps;
                    if (l.startTime !== undefined) { l.startTime = (l.startTime || 0) + shift; ok = true; }
                    else { l.inPoint = (l.inPoint || 0) + shift; l.outPoint = (l.outPoint || 0) + shift; ok = true; }
                } else if (op === "randomize") {
                    var p = v3Prop(l, ["position"]);
                    if (p && p.value) {
                        var dx = (rnd() * 2 - 1) * amount, dy = (rnd() * 2 - 1) * amount;
                        if (mode === 1) dy = 0; if (mode === 2) dx = 0;
                        ok = v3SetProp(l, ["position"], [p.value[0] + dx, p.value[1] + dy], t, keyframed);
                        v3SetProp(l, ["rotation", "rotationZ"], (rnd() * 2 - 1) * 15, t, keyframed);
                    }
                } else if (op === "distribute") {
                    var vertical = (mode === 1);
                    var span = amount * Math.max(0, layers.length - 1);
                    var start = (vertical ? c.height : c.width) / 2 - span / 2 + i * amount;
                    var pp = v3Prop(l, ["position"]);
                    if (pp && pp.value)
                        ok = v3SetProp(l, ["position"],
                            vertical ? [pp.value[0], start] : [start, pp.value[1]], t, keyframed);
                } else if (op === "center") {
                    ok = v3SetProp(l, ["position"], [c.width / 2, c.height / 2], t, keyframed);
                } else if (op === "fade" || op === "fadeRise") {
                    var o = v3Prop(l, ["opacity"]);
                    if (o && o.setValueAtTime) {
                        if (mode === 0) { o.setValueAtTime(t, 0); o.setValueAtTime(t + dur, 100); }
                        else { o.setValueAtTime(t, 100); o.setValueAtTime(t + dur, 0); }
                        ok = true;
                    }
                    if (op === "fadeRise") {
                        var rp = v3Prop(l, ["position"]);
                        if (rp && rp.value && rp.setValueAtTime) {
                            rp.setValueAtTime(t, [rp.value[0], rp.value[1] + amount]);
                            rp.setValueAtTime(t + dur, [rp.value[0], rp.value[1]]);
                        }
                    }
                } else if (op === "scalePulse") {
                    var sc = v3Prop(l, ["scale"]);
                    if (sc && sc.setValueAtTime) {
                        var base = sc.value && sc.value[0] ? sc.value[0] : 100;
                        sc.setValueAtTime(t, [base * amount / 100, base * amount / 100]);
                        sc.setValueAtTime(t + dur, [base, base]);
                        ok = true;
                    }
                } else if (op === "rename") {
                    l.name = (prefix || V3_NAME) + " " + (i + 1); ok = true;
                } else if (op === "label") {
                    l.label = mode + 1; ok = true;
                } else if (op === "duplicate") {
                    var dup = l.duplicate ? l.duplicate() : null;
                    if (dup) {
                        dup.name = (prefix || l.name) + " copy";
                        var dp = v3Prop(dup, ["position"]);
                        if (dp && dp.value) {
                            var ox = mode === 2 ? 0 : amount, oy = mode === 1 ? 0 : amount;
                            v3SetProp(dup, ["position"], [dp.value[0] + ox, dp.value[1] + oy], t, false);
                        }
                        ok = true;
                    }
                } else if (op === "trim") {
                    if (mode === 0 || mode === 2) l.inPoint = (l.inPoint || 0) + amount;
                    if (mode === 1 || mode === 2) l.outPoint = Math.max((l.inPoint || 0) + 0.04, (l.outPoint || 0) - amount);
                    ok = true;
                }
            } catch (e) { ok = false; }
            if (ok) done++;
        }
        if (!done) throw new Error("Nothing changed - the selected layers may be locked, or this operation does not apply to them. Unlock a layer and try again.");
        v3Status(label + ": applied to " + done + " of " + layers.length + " layer(s).");
    });
}
function v3ActionA() { v3Run(V3_OPA, "Studio action A"); }
function v3ActionB() { v3Run(V3_OPB, "Studio action B"); }
function v3ActionC() { v3Run(V3_OPC || "summary", "Studio action C"); }
function v3Summary() { v3Run("summary", "Summary"); }

// ---- B2 manual point refinement helpers (no automatic tracking) ----
function moCornerLayers(c) {
    var names = ["UL", "UR", "LR", "LL"], out = [], all = mmAll(c);
    for (var i = 0; i < names.length; i++) {
        var want = moShapeName() + " Corner " + names[i], found = null;
        for (var k = 0; k < all.length; k++)
            if (all[k].name === want) { found = all[k]; break; }
        out.push(found);
    }
    return out;
}
function moRefineTargets(c) {
    var idx = Math.round(Number(ui.get("moCorner")) || 0);
    if (idx >= 4) return mmNeedSel(c);
    var corners = moCornerLayers(c);
    if (!corners[idx])
        throw new Error("Corner null not found. Create Corner-Pin Nulls first (same shape name), or choose Selected layer(s).");
    return [corners[idx]];
}
function moPosAt(layer, t) {
    var p = layer.position;
    try { if (p.valueAtTime) return p.valueAtTime(t); } catch (e) {}
    return p.value;
}
function moNudgeKey() {
    mmGuard("Mocha Pro Nudge + Key", function () {
        var c = mmComp(), targets = moRefineTargets(c);
        var dx = Number(ui.get("moNudgeX")) || 0;
        var dy = Number(ui.get("moNudgeY")) || 0;
        for (var i = 0; i < targets.length; i++) {
            var cur = moPosAt(targets[i], c.time);
            targets[i].position.setValueAtTime(c.time,
                [cur[0] + dx, cur[1] + dy]);
        }
        mmStatus("moStatus", "Nudged " + targets.length + " point(s) by (" +
            dx.toFixed(1) + ", " + dy.toFixed(1) +
            ") px and keyframed at the playhead. Step a frame and repeat to hand-track.");
    });
}
function moKeyCorners() {
    mmGuard("Mocha Pro Key Corners", function () {
        var c = mmComp(), corners = moCornerLayers(c), done = 0;
        for (var i = 0; i < corners.length; i++) {
            if (!corners[i]) continue;
            var cur = moPosAt(corners[i], c.time);
            corners[i].position.setValueAtTime(c.time, [cur[0], cur[1]]);
            done++;
        }
        if (!done) throw new Error("No corner nulls found for this shape name. Create Corner-Pin Nulls first.");
        mmStatus("moStatus", "Keyframed " + done +
            " corner null(s) at the playhead. Move the playhead, drag/nudge the nulls onto the plane corners, key again.");
    });
}
function moSmoothKeys() {
    mmGuard("Mocha Pro Smooth Keys", function () {
        var c = mmComp(), targets = moRefineTargets(c);
        var amt = Math.max(0, Math.min(100,
            Number(ui.get("moSmoothAmt")) || 0)) / 100;
        var total = 0;
        for (var i = 0; i < targets.length; i++) {
            var p = targets[i].position, n = p.numKeys || 0;
            if (n < 3) continue;
            var ts = [], vs = [], k;
            for (k = 1; k <= n; k++) {
                ts.push(p.keyTime(k)); vs.push(p.keyValue(k));
            }
            for (k = 1; k < n - 1; k++) {
                var sx = 0.25 * vs[k - 1][0] + 0.5 * vs[k][0]
                       + 0.25 * vs[k + 1][0];
                var sy = 0.25 * vs[k - 1][1] + 0.5 * vs[k][1]
                       + 0.25 * vs[k + 1][1];
                p.setValueAtTime(ts[k], [
                    vs[k][0] + (sx - vs[k][0]) * amt,
                    vs[k][1] + (sy - vs[k][1]) * amt]);
                total++;
            }
        }
        if (!total)
            throw new Error("Need at least 3 position keys on the target to smooth. Key the corner at several frames first.");
        mmStatus("moStatus", "Smoothed " + total +
            " interior key(s) at " + Math.round(amt * 100) +
            "% (endpoints untouched). Undo if the plane really moves that fast.");
    });
}
function moBezierKeys() {
    mmGuard("Mocha Pro Bezier Keys", function () {
        var c = mmComp(), targets = moRefineTargets(c), total = 0;
        for (var i = 0; i < targets.length; i++) {
            var p = targets[i].position, n = p.numKeys || 0;
            for (var k = 1; k <= n; k++) {
                try { p.setInterpolationTypeAtKey(k, "bezier"); total++; }
                catch (e) {}
            }
        }
        if (!total) throw new Error("No position keys on the target yet.");
        mmStatus("moStatus", "Set " + total +
            " key(s) to Bezier interpolation for smoother manual tracks.");
    });
}
