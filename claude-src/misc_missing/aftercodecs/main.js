// AfterCodecs - independent AUREA panel implementation.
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

var AC_CODECS = [
  {name:"ProRes 422 HQ", ext:"mov", mbps1080:220, alpha:false},
  {name:"ProRes 422", ext:"mov", mbps1080:147, alpha:false},
  {name:"ProRes 422 LT", ext:"mov", mbps1080:102, alpha:false},
  {name:"ProRes 422 Proxy", ext:"mov", mbps1080:45, alpha:false},
  {name:"ProRes 4444", ext:"mov", mbps1080:330, alpha:true},
  {name:"ProRes 4444 XQ", ext:"mov", mbps1080:500, alpha:true},
  {name:"H.264", ext:"mp4", mbps1080:16, alpha:false},
  {name:"H.265 / HEVC", ext:"mp4", mbps1080:10, alpha:false},
  {name:"HAP", ext:"mov", mbps1080:90, alpha:false},
  {name:"HAP Alpha", ext:"mov", mbps1080:110, alpha:true},
  {name:"HAP Q", ext:"mov", mbps1080:180, alpha:false},
  {name:"MP3 audio", ext:"mp3", mbps1080:0.32, alpha:false}
];
function acSettings(c) {
  var codec = AC_CODECS[Math.round(ui.get("acCodec"))] || AC_CODECS[0];
  var scale = [1, 0.5, 0.25, 2][Math.round(ui.get("acScale"))] || 1;
  var w = Math.round(c.width * scale), h = Math.round(c.height * scale);
  var quality = ui.get("acQuality") / 100;
  var mbps = codec.mbps1080 * (w * h) / (1920 * 1080) * (0.4 + quality * 1.2);
  if (ui.get("acBitrate") > 0) mbps = ui.get("acBitrate");
  var dur = Math.max(0.1, c.duration || 1);
  var sizeMB = mbps * dur / 8;
  var name = String(ui.get("acName") || "$comp_$codec")
    .replace("$comp", c.name).replace("$codec", codec.name.replace(/[^A-Za-z0-9]+/g, ""))
    .replace("$res", w + "x" + h).replace("$fps", String(c.frameRate || 25));
  return {codec:codec.name, ext:codec.ext, alpha:codec.alpha && !!ui.get("acAlpha"),
          width:w, height:h, fps:c.frameRate, duration:dur,
          bitrateMbps:+mbps.toFixed(2), sizeMB:+sizeMB.toFixed(1),
          passes:ui.get("acTwoPass") ? 2 : 1, hardware:ui.get("acHw"),
          audio:ui.get("acAudio"), fileName:name + "." + codec.ext};
}
function acEstimate() {
  mmGuard("AfterCodecs Estimate", function() {
    var c = mmComp(), s = acSettings(c);
    mmStatus("acStatus", s.fileName + " - " + s.width + "x" + s.height + " @ " + s.fps +
      "fps, ~" + s.bitrateMbps + " Mbps, ~" + s.sizeMB + " MB. Encoding itself runs in AUREA export / external encoder.");
    return s;
  });
}
function acQueue() {
  mmGuard("AfterCodecs Queue", function() {
    var c = mmComp(), s = acSettings(c), q = mmGet("acQueue", []);
    q.push(s); mmSet("acQueue", q);
    var items = [];
    for (var i = 0; i < q.length; i++)
      items.push({id:"ac" + i, label:q[i].fileName, detail:q[i].codec + " ~" + q[i].sizeMB + " MB"});
    try { ui.setItems("acQueueList", items); } catch (e) {}
    mmStatus("acStatus", "Queued " + s.fileName + " (" + q.length + " job(s)). MultiRender list saved.");
  });
}
function acCopy() {
  mmGuard("AfterCodecs Copy", function() {
    var c = mmComp();
    mmCopy(JSON.stringify({tool:"AfterCodecs (AUREA panel)", current:acSettings(c),
                           queue:mmGet("acQueue", [])}, null, 2),
           "acStatus", "Export settings");
  });
}
function acSlate() {
  mmGuard("AfterCodecs Slate", function() {
    var c = mmComp(), s = acSettings(c);
    mmTextLayer(c, "EXPORT " + s.fileName,
      s.fileName + "\n" + s.codec + " " + s.width + "x" + s.height + " @ " + s.fps +
      "fps\n~" + s.bitrateMbps + " Mbps, ~" + s.sizeMB + " MB");
    try { c.addMarker(0, "Export " + s.codec, "#33CCFF"); } catch (e) {}
    mmStatus("acStatus", "Export slate layer + marker created.");
  });
}
function acClearQueue() {
  mmSet("acQueue", []);
  try { ui.setItems("acQueueList", []); } catch (e) {}
  mmStatus("acStatus", "Export queue cleared.");
}
function acOpen() { mmStatus("acStatus", "Pick a codec, Estimate, then Queue. AUREA export does the actual encoding."); }

// ---- V3 Studio tools (group D) ----
var V3_NAME = "AfterCodecs";
var V3_CONTROLS = [["acCodec", 0], ["acScale", 0], ["acQuality", 80], ["acBitrate", 0], ["acAlpha", false], ["acTwoPass", false], ["acHw", 0], ["acAudio", 0], ["acName", "$comp_$codec_$res"], ["v3PresetName", "My Preset"], ["v3Scope", 0], ["v3Mode", 0], ["v3Amount", 80], ["v3Duration", 0.8], ["v3Stagger", 2], ["v3Seed", 1], ["v3Keyframes", true], ["v3Prefix", ""], ["v3ExtraMode", 0], ["v3ExtraAmt", 12]];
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
