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
