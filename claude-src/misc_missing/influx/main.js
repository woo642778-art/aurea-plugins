// Influx - independent AUREA panel implementation.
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

var IN_FORMATS = {
  mkv:["Matroska","AV1/VP9/H.264/H.265/FFV1 + Opus/FLAC"], webm:["WebM","VP9/VP8 + Opus/Vorbis"],
  avi:["AVI","H.264/Canopus HQ/Hap"], mov:["QuickTime","ProRes/H.264/Hap"],
  mp4:["MP4","H.264/H.265/AV1"], wmv:["Windows Media","VC-1/WMA"], flv:["Flash Video","H.264/VP6"],
  bik:["Bink","Bink v1/v2"], vob:["DVD-Video","MPEG-2/AC-3"], ogv:["Ogg Video","Theora/Vorbis"],
  mjpg:["Motion-JPEG","MJPEG"], y4m:["YUV4MPEG2","Raw YUV"], "360":["GoPro 360","HEVC"],
  flac:["FLAC audio","FLAC"], opus:["Opus audio","Opus"], ogg:["Ogg audio","Vorbis/Opus"],
  ac3:["Dolby AC-3","AC-3"], dts:["DTS audio","DTS/DTS-HD"], mka:["Matroska audio","FLAC/Opus"],
  ts:["MPEG-TS","H.264/H.265"], m2ts:["Blu-ray TS","H.264/VC-1"], mlv:["Magic Lantern RAW","MLV"],
  braw:["Blackmagic RAW","Use BRAW Studio instead"], gif:["GIF","GIF"], mxf:["MXF","DNxHD/XDCAM"]
};
function inExt(name) {
  var m = String(name || "").toLowerCase().match(/\.([a-z0-9]+)(?:\.influx)?$/);
  return m ? m[1] : "";
}
function inAnalyzeName(name) {
  var ext = inExt(name), f = IN_FORMATS[ext];
  if (!f) return {name:name, ext:ext || "?", verdict:"Unknown extension - check manually"};
  return {name:name, ext:ext, verdict:f[0] + " (" + f[1] + ") - Influx-class import"};
}
function inReport(names) {
  var lines = [], items = [];
  for (var i = 0; i < names.length; i++) {
    var a = inAnalyzeName(names[i]);
    lines.push(a.name + " -> " + a.verdict);
    items.push({id:"in" + i, label:a.name, detail:a.verdict});
  }
  try { ui.setItems("inResults", items); } catch (e) {}
  return lines;
}
function inAnalyze() {
  mmGuard("Influx Analyze", function() {
    var c = mmComp(), sel = mmSel(c), names = [];
    var typed = String(ui.get("inName") || "").trim();
    if (typed) names = typed.split(/\n|,/).map(function(s){ return s.trim(); }).filter(Boolean);
    else for (var i = 0; i < sel.length; i++) names.push(sel[i].name);
    if (!names.length) throw new Error("Select layers or type file names first.");
    var lines = inReport(names);
    mmSet("inLastReport", lines.join("\n"));
    mmStatus("inStatus", lines.length + " file(s) analyzed. AUREA cannot decode these codecs; this panel plans the import.");
  });
}
function inBuildSuffix() {
  var opts = [];
  if (ui.get("inForce")) opts.push("force");
  var w = Math.round(ui.get("inWidth")), h = Math.round(ui.get("inHeight"));
  if (w > 0) opts.push("w=" + w);
  if (h > 0) opts.push("h=" + h);
  if (ui.get("inAccurate")) opts.push("accurate_duration");
  var fps = ui.get("inFps");
  if (fps > 0) opts.push("fps=" + fps);
  var base = String(ui.get("inName") || "clip.mkv").split(/\n|,/)[0].trim() || "clip.mkv";
  base = base.replace(/(![^.]*)?\.influx$/i, "");
  var out = base + (opts.length ? "!" + opts.join(",") : "") + ".influx";
  try { ui.set("inSuffixOut", out); } catch (e) {}
  mmStatus("inStatus", "Import name: " + out);
  return out;
}
function inRename() {
  mmGuard("Influx Rename", function() {
    var c = mmComp(), sel = mmNeedSel(c), suffix = inBuildSuffix();
    for (var i = 0; i < sel.length; i++) {
      var ext = inExt(sel[i].name);
      var stem = sel[i].name.replace(/(![^.]*)?(\.[a-z0-9]+)?(\.influx)?$/i, "");
      sel[i].name = stem + (ext ? "." + ext : "") +
        suffix.replace(/^[^.!]*/, "").replace(/^\.[a-z0-9]+/i, "");
    }
    mmStatus("inStatus", "Renamed " + sel.length + " layer(s) with the .influx import suffix.");
  });
}
function inSaveRule() {
  var rules = mmGet("inRules", []);
  var rule = {mode:ui.get("inMode"), extensions:String(ui.get("inExts") || ""),
              accurate:!!ui.get("inAccurate")};
  rules.push(rule); mmSet("inRules", rules);
  mmStatus("inStatus", "Override rule saved (" + rules.length + " total).");
}
function inCopyReport() {
  var report = mmGet("inLastReport", "");
  if (!report) { ui.alert("Run Analyze first."); return; }
  var payload = {tool:"Influx (AUREA panel)", mode:ui.get("inMode"),
                 extensions:String(ui.get("inExts") || ""), report:report.split("\n")};
  mmCopy(JSON.stringify(payload, null, 2), "inStatus", "Import report");
}
function inPlaceholder() {
  mmGuard("Influx Placeholder", function() {
    var c = mmComp();
    var name = String(ui.get("inName") || "clip.mkv").split(/\n|,/)[0].trim();
    var a = inAnalyzeName(name);
    var l = c.layers.addSolid([0.08, 0.1, 0.16], "INFLUX " + name, c.width, c.height);
    mmCenter(c, l);
    mmTextLayer(c, "INFLUX note " + name,
      name + "\n" + a.verdict + "\nDecode externally, then replace this placeholder.");
    mmStatus("inStatus", "Placeholder + note created for " + name + ".");
  });
}
function inOpen() { mmStatus("inStatus", "Analyze selected layers or typed names. Decoding itself needs an external transcoder."); }
