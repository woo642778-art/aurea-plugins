// PlumePack - independent AUREA panel implementation.
// Not affiliated with Autokroma.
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

function ppScanData(c) {
  var layers = mmAll(c), seen = {}, dup = 0, rows = [], totalFrames = 0;
  for (var i = 0; i < layers.length; i++) {
    var l = layers[i];
    if (seen[l.name]) dup++; seen[l.name] = true;
    var dur = Math.max(0, (l.outPoint || 0) - (l.inPoint || 0));
    totalFrames += Math.round(dur * (c.frameRate || 25));
    rows.push({name:l.name, type:l.type || "layer",
               inPoint:+(l.inPoint || 0).toFixed(3), outPoint:+(l.outPoint || 0).toFixed(3),
               width:l.width || c.width, height:l.height || c.height});
  }
  return {comp:c.name, width:c.width, height:c.height, fps:c.frameRate,
          duration:c.duration, layers:rows, duplicates:dup, layerFrames:totalFrames};
}
function ppScan() {
  mmGuard("PlumePack Scan", function() {
    var c = mmComp(), d = ppScanData(c), items = [];
    for (var i = 0; i < d.layers.length; i++)
      items.push({id:"pp" + i, label:d.layers[i].name,
                  detail:d.layers[i].type + " " + d.layers[i].inPoint + "s-" + d.layers[i].outPoint + "s"});
    try { ui.setItems("ppResults", items); } catch (e) {}
    mmSet("ppManifest", d);
    var handles = Math.round(ui.get("ppHandles"));
    var estMB = Math.round(d.layerFrames * c.width * c.height * 0.02 / 1048576);
    mmStatus("ppStatus", d.layers.length + " layers, " + d.duplicates +
      " duplicate name(s), ~" + estMB + " MB trimmed estimate with " + handles + "f handles.");
  });
}
function ppManifestText() {
  var d = mmGet("ppManifest", null);
  if (!d) throw new Error("Run Scan Project first.");
  return JSON.stringify({tool:"PlumePack (AUREA panel)", mode:ui.get("ppMode"),
    handlesFrames:Math.round(ui.get("ppHandles")), transcode:ui.get("ppCodec"),
    includeAudio:!!ui.get("ppAudio"), project:d}, null, 2);
}
function ppCopy() {
  try { mmCopy(ppManifestText(), "ppStatus", "Package manifest"); }
  catch (e) { ui.alert(String(e.message || e)); }
}
function ppManifestLayer() {
  mmGuard("PlumePack Manifest Layer", function() {
    var c = mmComp(), d = ppScanData(c);
    var lines = ["PLUMEPACK MANIFEST", d.comp + " " + d.width + "x" + d.height +
                 " @ " + d.fps + "fps", d.layers.length + " layers"];
    for (var i = 0; i < Math.min(d.layers.length, 18); i++)
      lines.push("- " + d.layers[i].name + " (" + d.layers[i].type + ")");
    mmTextLayer(c, "PLUMEPACK Manifest", lines.join("\n"));
    mmStatus("ppStatus", "Manifest text layer created (top of comp).");
  });
}
function ppDedupe() {
  mmGuard("PlumePack Dedupe Names", function() {
    var c = mmComp(), layers = mmAll(c), seen = {}, renamed = 0;
    for (var i = 0; i < layers.length; i++) {
      var base = layers[i].name;
      if (seen[base]) { layers[i].name = base + " " + (++seen[base]); renamed++; }
      else seen[base] = 1;
    }
    mmStatus("ppStatus", renamed + " duplicate layer name(s) made unique for packaging.");
  });
}
function ppTrim() {
  mmGuard("PlumePack Trim To Comp", function() {
    var c = mmComp(), layers = mmAll(c), handles = Math.round(ui.get("ppHandles")) / (c.frameRate || 25);
    var changed = 0;
    for (var i = 0; i < layers.length; i++) {
      var l = layers[i];
      var ni = Math.max(0, Math.max(l.inPoint || 0, -handles));
      var no = Math.min(c.duration + handles, l.outPoint || c.duration);
      if (ni !== l.inPoint || no !== l.outPoint) { l.inPoint = ni; l.outPoint = Math.max(no, ni + 0.001); changed++; }
    }
    mmStatus("ppStatus", "Trimmed " + changed + " layer(s) to comp range + handles (collect plan).");
  });
}
function ppSavePreset() {
  var presets = mmGet("ppPresets", []);
  presets.push({mode:ui.get("ppMode"), handles:Math.round(ui.get("ppHandles")),
                codec:ui.get("ppCodec"), audio:!!ui.get("ppAudio")});
  mmSet("ppPresets", presets);
  mmStatus("ppStatus", "Package preset saved (" + presets.length + " total).");
}
function ppOpen() { mmStatus("ppStatus", "Scan first. AUREA cannot copy media files; this builds the collect/trim manifest."); }

// ---- V3 Studio tools (group D) ----
var V3_NAME = "PlumePack";
var V3_CONTROLS = [["ppMode", 0], ["ppHandles", 12], ["ppCodec", 0], ["ppAudio", true], ["v3PresetName", "My Preset"], ["v3Scope", 0], ["v3Mode", 0], ["v3Amount", 2], ["v3Duration", 0.8], ["v3Stagger", 2], ["v3Seed", 1], ["v3Keyframes", true], ["v3Prefix", ""], ["v3ExtraMode", 0], ["v3ExtraAmt", 12]];
var V3_OPA = "rename", V3_OPB = "label", V3_OPC = "summary";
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
    var name = String(ui.get("v3PresetName") || "").replace(/^\s+|\s+$/g, "");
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
