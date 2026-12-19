#!/usr/bin/env python3
"""Misc omitted tools: AutoKroma (Influx, PlumePack, AfterCodecs,
BRAW Studio), Boris FX Mocha Pro (panel scope), and the two Cycore CC
effects Claude omitted (CC Rain, CC Snow - legacy, superseded by
CC Rainfall / CC Snowfall). Research: docs/research/misc_missing.md.
Codec/import/tracking originals cannot run inside AUREA, so panels do
the honest adjacent work (analysis, settings, queues, manifests,
manual track shapes) and state the limit in-panel and in descriptions.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "claude-src" / "misc_missing"
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

# ------------------------------------------------------------------ panels
def C(cid, ctype, **kw):
    d = {"id": cid, "type": ctype}
    d.update(kw)
    return d

def btn(cid, label, fn, style="secondary"):
    return C(cid, "button", label=label, onClick=fn, style=style)

def row(cid, *children):
    return C(cid, "row", children=list(children))

def section(cid, title, children, collapsed=False):
    return C(cid, "section", title=title, collapsed=collapsed, children=children)

def tabs(cid, sections):
    return C(cid, "tabs", children=sections)

def choice(cid, label, options, default=0):
    return C(cid, "choice", label=label, options=options, default=default)

def slider(cid, label, default, lo, hi, unit="", step=1):
    return C(cid, "slider", label=label, default=default, min=lo, max=hi,
             unit=unit, step=step)

def toggle(cid, label, default=False):
    return C(cid, "toggle", label=label, default=default)

def text(cid, label, default="", placeholder="", multiline=False):
    return C(cid, "text", label=label, default=default,
             placeholder=placeholder, multiline=multiline, maxLength=2000)

def label(cid, txt):
    return C(cid, "label", text=txt)

def listc(cid, label_, on_select=None):
    d = C(cid, "list", label=label_, items=[])
    if on_select:
        d["onSelect"] = on_select
    return d

SHARED_JS = r"""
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
"""

TOOLS = []
def tool(slug, vendor, vslug, name, category, icon, summary, controls, js,
         on_open=None):
    TOOLS.append(dict(slug=slug, vendor=vendor, vslug=vslug, name=name,
                      category=category, icon=icon, summary=summary,
                      controls=controls, js=js, on_open=on_open))

# ================================================================ Influx
INFLUX_JS = r"""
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
"""
tool("influx", "Autokroma", "autokroma", "Influx", "AutoKroma Import", "film",
     "Import planner for MKV/WebM/AVI/FLV/Bink and other containers: format analysis, .influx suffix builder, override rules, placeholders and reports. AUREA cannot decode these codecs, so decoding stays external.",
     [label("inNote", "Main: analyze footage names. AUREA has no codec importer, so this plans imports and placeholders instead of decoding."),
      text("inName", "File name(s)", "clip.mkv", "one per line, or select layers", True),
      btn("inAnalyzeBtn", "Analyze Import", "inAnalyze", "primary"),
      listc("inResults", "Analysis"),
      label("inStatus", "Select layers or type names, then Analyze."),
      tabs("inTabs", [
        section("inTabSuffix", "Import Suffix", [
          toggle("inForce", "Force Influx importer", True),
          slider("inWidth", "Width override (px, 0=auto)", 0, 0, 7680, "px"),
          slider("inHeight", "Height override (px, 0=auto)", 0, 0, 4320, "px"),
          slider("inFps", "Frame rate override (0=auto)", 0, 0, 240, "fps", 0.01),
          toggle("inAccurate", "Accurate duration scan", False),
          text("inSuffixOut", "Resulting import name", ""),
          row("inRow1", btn("inBuildBtn", "Build Suffix", "inBuildSuffix"),
              btn("inRenameBtn", "Rename Selected", "inRename")),
        ]),
        section("inTabRules", "Override Rules", [
          choice("inMode", "Importer behaviour",
                 ["New formats + fallback (default)", "Force override all", "Only listed extensions"]),
          text("inExts", "Extensions to override", "mkv, webm, avi, flv, bik", "comma separated"),
          btn("inRuleBtn", "Save Rule", "inSaveRule"),
          btn("inCopyBtn", "Copy Import Report (JSON)", "inCopyReport"),
        ]),
        section("inTabPlace", "Placeholder", [
          label("inPlaceNote", "Create a labelled placeholder to edit against while the file transcodes externally."),
          btn("inPlaceBtn", "Create Placeholder", "inPlaceholder", "primary"),
        ]),
      ])],
     INFLUX_JS, on_open="inOpen")

# ================================================================ PlumePack
PLUME_JS = r"""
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
"""
tool("plumepack", "Autokroma", "autokroma", "PlumePack", "AutoKroma Project", "folder",
     "Project packaging planner: scan layers, find duplicate names, trim plan with handles, size estimate and a collect manifest. AUREA cannot copy or transcode media files, so the manifest drives the external collect.",
     [label("ppNote", "Main: scan the comp, then export a collect manifest. File copying/transcoding happens outside AUREA."),
      btn("ppScanBtn", "Scan Project", "ppScan", "primary"),
      listc("ppResults", "Layers"),
      label("ppStatus", "Open a comp and Scan."),
      tabs("ppTabs", [
        section("ppTabPack", "Package", [
          choice("ppMode", "Mode", ["Collect + trim", "Collect only", "Trim + transcode", "Archive manifest"]),
          slider("ppHandles", "Handles", 12, 0, 250, "frames"),
          choice("ppCodec", "Transcode target", ["Keep original", "ProRes 422", "ProRes 4444", "H.264", "H.265", "HAP"]),
          toggle("ppAudio", "Include audio", True),
          row("ppRow1", btn("ppCopyBtn", "Copy Manifest (JSON)", "ppCopy"),
              btn("ppLayerBtn", "Manifest Layer", "ppManifestLayer")),
          btn("ppPresetBtn", "Save Package Preset", "ppSavePreset"),
        ]),
        section("ppTabFix", "Fix Before Packing", [
          btn("ppDedupeBtn", "Make Duplicate Names Unique", "ppDedupe"),
          btn("ppTrimBtn", "Trim Layers To Comp + Handles", "ppTrim"),
        ]),
      ])],
     PLUME_JS, on_open="ppOpen")

# ================================================================ AfterCodecs
AC_JS = r"""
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
"""
tool("aftercodecs", "Autokroma", "autokroma", "AfterCodecs", "AutoKroma Export", "film",
     "Export preset builder for ProRes/H.264/H.265/HAP/MP3: bitrate and size estimates, filename tokens, MultiRender queue and settings export. AUREA has no codec encoder, so encoding runs in AUREA export or externally.",
     [label("acNote", "Main: choose codec and queue the export. Encoding itself is AUREA export / external."),
      choice("acCodec", "Codec", ["ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes 422 Proxy",
             "ProRes 4444", "ProRes 4444 XQ", "H.264", "H.265 / HEVC", "HAP", "HAP Alpha", "HAP Q", "MP3 audio"]),
      btn("acQueueBtn", "Queue Export", "acQueue", "primary"),
      listc("acQueueList", "MultiRender Queue"),
      label("acStatus", "Pick a codec, then Queue."),
      tabs("acTabs", [
        section("acTabSet", "Settings", [
          choice("acScale", "Resolution", ["Full", "Half", "Quarter", "2x upscale"]),
          slider("acQuality", "Quality", 80, 1, 100, "%"),
          slider("acBitrate", "Bitrate override (Mbps, 0=auto)", 0, 0, 2000, "Mbps", 0.1),
          toggle("acAlpha", "Keep alpha channel", False),
          toggle("acTwoPass", "2-pass VBR (H.264/H.265)", False),
          choice("acHw", "Hardware encoding", ["Auto", "NVENC", "QuickSync", "AMF", "Software only"]),
          choice("acAudio", "Audio", ["AAC 320k", "PCM 48kHz", "MP3 320k", "None"]),
          text("acName", "File name tokens", "$comp_$codec_$res", "$comp $codec $res $fps"),
          row("acRow1", btn("acEstBtn", "Estimate Size", "acEstimate"),
              btn("acCopyBtn", "Copy Settings (JSON)", "acCopy")),
        ]),
        section("acTabQueue", "Queue Tools", [
          btn("acSlateBtn", "Export Slate + Marker", "acSlate"),
          btn("acClearBtn", "Clear Queue", "acClearQueue"),
        ]),
      ])],
     AC_JS, on_open="acOpen")

# ================================================================ BRAW Studio
BRAW_JS = r"""
function brSettings() {
  return {whiteBalanceK:Math.round(ui.get("brTemp")), tint:ui.get("brTint"),
    exposureEV:ui.get("brExposure"), contrast:ui.get("brContrast"),
    saturation:ui.get("brSat"), highlights:ui.get("brHigh"), shadows:ui.get("brShadow"),
    midtones:ui.get("brMid"), colorSpace:ui.get("brSpace"), gamma:ui.get("brGamma"),
    iso:Math.round(ui.get("brIso")), sharpness:ui.get("brSharp"),
    denoise:ui.get("brDenoise"), highlightRecovery:!!ui.get("brRecovery")};
}
function brApply() {
  mmGuard("BRAW Studio Apply", function() {
    var c = mmComp(), sel = mmNeedSel(c), s = brSettings(), applied = 0;
    for (var i = 0; i < sel.length; i++) {
      var l = sel[i];
      if (mmTryFx(l, "aurea.color.exposure", "exposure", s.exposureEV)) applied++;
      mmTryFx(l, "aurea.color.saturation", "saturation", 100 + s.saturation);
      mmTryFx(l, "aurea.color.temperature", "temperature", s.whiteBalanceK);
      l.name = l.name.replace(/ \[BRAW.*\]$/, "") +
        " [BRAW " + s.whiteBalanceK + "K " + (s.exposureEV >= 0 ? "+" : "") + s.exposureEV + "EV]";
    }
    mmSet("brLast", s);
    mmStatus("brStatus", "RAW grade noted on " + sel.length + " layer(s)" +
      (applied ? ", exposure effect applied." : ".") +
      " True .braw decoding needs the external BRAW tools.");
  });
}
function brAB() {
  mmGuard("BRAW Studio A/B", function() {
    var c = mmComp(), sel = mmNeedSel(c);
    var last = mmGet("brLast", null), cur = brSettings();
    mmSet("brLast", cur);
    if (last) {
      try { ui.set("brTemp", last.whiteBalanceK); ui.set("brExposure", last.exposureEV);
            ui.set("brSat", last.saturation); } catch (e) {}
      mmStatus("brStatus", "A/B swapped to previous grade (" + last.whiteBalanceK + "K). Apply to preview.");
    } else mmStatus("brStatus", "Stored current grade as A. Change settings, then A/B again.");
  });
}
function brPreset() {
  var presets = mmGet("brPresets", []);
  presets.push(brSettings()); mmSet("brPresets", presets);
  mmStatus("brStatus", "Global RAW preset saved (" + presets.length + " of 20 slots used).");
}
function brSidecar() {
  var c = null; try { c = mmComp(); } catch (e) {}
  var payload = {tool:"BRAW Studio (AUREA panel)", comp:c ? c.name : "",
                 settings:brSettings(), presets:mmGet("brPresets", [])};
  mmCopy(JSON.stringify(payload, null, 2), "brStatus", "Sidecar settings");
}
function brMetaLayer() {
  mmGuard("BRAW Studio Metadata", function() {
    var c = mmComp(), s = brSettings();
    mmTextLayer(c, "BRAW metadata",
      "White balance " + s.whiteBalanceK + "K tint " + s.tint +
      "\nExposure " + s.exposureEV + "EV  ISO " + s.iso +
      "\nContrast " + s.contrast + "  Saturation " + s.saturation);
    mmStatus("brStatus", "Metadata text layer created.");
  });
}
function brReset() {
  try { ui.set("brTemp", 5600); ui.set("brTint", 0); ui.set("brExposure", 0);
        ui.set("brContrast", 0); ui.set("brSat", 0); } catch (e) {}
  mmStatus("brStatus", "Reset to camera-metadata defaults (5600K, 0EV).");
}
function brOpen() { mmStatus("brStatus", "Grade selected layers. .braw decoding itself is external; settings travel via sidecar JSON."); }
"""
tool("braw-studio", "Autokroma", "autokroma", "BRAW Studio", "AutoKroma RAW", "camera",
     "Blackmagic RAW grade panel: white balance, exposure, contrast, saturation, ISO, A/B compare, global presets and sidecar settings export. AUREA cannot decode .braw, so decoding stays in the external BRAW tools.",
     [label("brNote", "Main: set the RAW grade and Apply. .braw decoding is external; settings export as sidecar JSON."),
      slider("brTemp", "White Balance", 5600, 2000, 10000, "K", 10),
      slider("brExposure", "Exposure", 0, -4, 4, "EV", 0.01),
      btn("brApplyBtn", "Apply RAW Grade", "brApply", "primary"),
      label("brStatus", "Select a layer, set WB/exposure, Apply."),
      tabs("brTabs", [
        section("brTabGrade", "Grade", [
          slider("brTint", "Tint", 0, -50, 50, "", 0.1),
          slider("brContrast", "Contrast", 0, -100, 100),
          slider("brSat", "Saturation", 0, -100, 100),
          slider("brHigh", "Highlights", 0, -100, 100),
          slider("brMid", "Midtones", 0, -100, 100),
          slider("brShadow", "Shadows", 0, -100, 100),
          slider("brIso", "ISO", 400, 100, 6400, "", 10),
          toggle("brRecovery", "Highlight recovery", True),
        ]),
        section("brTabColor", "Color Science", [
          choice("brSpace", "Color space", ["Blackmagic Design Film", "Blackmagic Design Video",
                 "Rec.709", "Rec.2020", "ACEScg"]),
          choice("brGamma", "Gamma", ["Film", "Video", "Linear", "sRGB", "Hybrid Log Gamma"]),
          slider("brSharp", "Sharpness", 0, -100, 100),
          slider("brDenoise", "Noise reduction", 0, 0, 100),
        ]),
        section("brTabTools", "Tools", [
          row("brRow1", btn("brABBtn", "A/B Compare", "brAB"),
              btn("brResetBtn", "Camera Defaults", "brReset")),
          btn("brPresetBtn", "Save Global Preset", "brPreset"),
          btn("brSidecarBtn", "Copy Sidecar Settings (JSON)", "brSidecar"),
          btn("brMetaBtn", "Metadata Text Layer", "brMetaLayer"),
        ]),
      ])],
     BRAW_JS, on_open="brOpen")

# ================================================================ Mocha Pro
MOCHA_JS = r"""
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
  var payload = {tool:"Mocha Pro (AUREA panel)", shape:moShapeName(),
    shapeType:ui.get("moShape"), widthPct:ui.get("moWidth"), heightPct:ui.get("moHeight"),
    feather:ui.get("moFeather"), drift:[ui.get("moDriftX"), ui.get("moDriftY")],
    note:"Manual keyframe track; no planar/PowerMesh/AI tracking in AUREA."};
  mmCopy(JSON.stringify(payload, null, 2), "moStatus", "Track data");
}
function moOpen() { mmStatus("moStatus", "Create a shape, corner nulls, then manual-track. Automatic planar tracking is not available in AUREA."); }
"""
tool("mocha-pro", "Boris FX", "boris-fx", "Mocha Pro", "Boris FX Tracking", "eye",
     "Manual planar-track workspace: track shapes, corner-pin nulls, insert and clean-plate placeholders, stabilize keyframes and track-data export. AUREA has no planar/PowerMesh/AI tracker, so tracking is manual keyframing.",
     [label("moNote", "Main: create the track shape. Tracking is manual keyframes - AUREA has no planar/AI tracker."),
      text("moName", "Shape name", "Mocha Shape"),
      btn("moShapeBtn", "Create Track Shape", "moCreateShape", "primary"),
      label("moStatus", "Create a shape to start."),
      tabs("moTabs", [
        section("moTabShape", "Shape", [
          choice("moShape", "Spline type", ["X-Spline (rounded)", "Ellipse", "Freehand star",
                 "Hexagon", "Triangle", "Ring / donut"]),
          slider("moWidth", "Shape width", 40, 2, 200, "%"),
          slider("moHeight", "Shape height", 30, 2, 200, "%"),
          slider("moFeather", "Edge feather", 4, 0, 100, "px"),
          btn("moNullsBtn", "Create Corner-Pin Nulls", "moCornerNulls"),
        ]),
        section("moTabTrack", "Track (manual)", [
          slider("moDriftX", "Surface drift X", 120, -2000, 2000, "px"),
          slider("moDriftY", "Surface drift Y", 40, -2000, 2000, "px"),
          slider("moTrackDur", "Track duration", 3, 0.1, 60, "s", 0.1),
          toggle("moStabilize", "Stabilize (inverse motion)", False),
          btn("moTrackBtn", "Keyframe Selected (Manual Track)", "moManualTrack", "primary"),
        ]),
        section("moTabModules", "Modules", [
          row("moRow1", btn("moInsertBtn", "Insert Placeholder", "moInsert"),
              btn("moRemoveBtn", "Clean Plate", "moRemovePlate")),
          btn("moExportBtn", "Copy Track Data (JSON)", "moExport"),
          label("moLimit", "Lens, Remove, MegaPlates, 3D camera solve and PowerMesh need the real Mocha; here they are placeholders + manual keys."),
        ]),
      ])],
     MOCHA_JS, on_open="moOpen")

# ------------------------------------------------------------------ shaders
def P(pid, label, default, lo, hi, ptype="float"):
    d = {"id": pid, "type": ptype, "label": label, "default": default}
    if ptype in ("float", "int", "angle"):
        d["min"], d["max"] = lo, hi
    return d

def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label,
            "options": options, "default": default}

def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}

def COL(pid, label, default):
    return {"id": pid, "type": "color", "label": label, "default": default}

def PT(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": default}

FINISH = [
    P("finBrightness", "Finish: Brightness", 0, -100, 100),
    P("finContrast", "Finish: Contrast", 0, -100, 100),
    P("finSaturation", "Finish: Saturation", 0, -100, 100),
    P("finHue", "Finish: Hue Shift (deg)", 0, -180, 180),
    P("finGamma", "Finish: Gamma", 1, 0.2, 3),
    P("finGlow", "Finish: Glow (%)", 0, 0, 100),
    P("finGrain", "Finish: Grain (%)", 0, 0, 100),
    P("finVignette", "Finish: Vignette (%)", 0, 0, 100),
    E("finBlend", "Finish: Blend Mode",
      ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
       "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]),
    P("finMix", "Finish: Mix (%)", 100, 0, 100),
]
FINISH_GLSL = r"""
vec4 mm_finish(vec4 fxCol, vec4 srcCol, vec2 uv) {
    vec3 c = fxCol.rgb / max(fxCol.a, 1e-4);
    c += finBrightness / 100.0;
    c = (c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    float l = fx_luma(c);
    c = mix(vec3(l), c, 1.0 + finSaturation / 100.0);
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    hsv.x = fract(hsv.x + finHue / 360.0);
    c = fx_hsv2rgb(hsv);
    c = pow(max(c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    c += fx_bright(vec4(c, 1.0), 0.6, 0.4).rgb * finGlow / 100.0;
    float gr = fx_hash(floor(uv * aurea.region.zw) + floor(aurea.time.x * 24.0)) - 0.5;
    c += gr * finGrain / 100.0 * 0.25;
    vec2 d = uv - 0.5;
    c *= 1.0 - finVignette / 100.0 * smoothstep(0.25, 0.85, length(d) * 1.4);
    vec4 outCol = vec4(c * fxCol.a, fxCol.a);
    vec4 blended = fx_composite(outCol, srcCol, finBlend);
    return mix(srcCol, blended, finMix / 100.0);
}
"""

RAIN_PARAMS = [
    # original CC Rain controls first, original order
    P("amount", "Amount", 5000, 0, 50000, "int"),
    P("speed", "Speed", 500, 0, 5000),
    P("angle", "Angle (deg)", -10, -90, 90),
    P("angleVariation", "Angle Variation (deg)", 5, 0, 90),
    P("dropSize", "Drop Size", 10, 0.1, 200),
    P("sourceDepth", "Source Depth (%)", 0, -100, 100),
    P("opacity", "Opacity (%)", 80, 0, 100),
    # extensions
    COL("dropColor", "Drop Color", "#BFD4E6"),
    P("streakLength", "Streak Length (px)", 60, 1, 600),
    P("streakWidth", "Streak Width (px)", 1.6, 0.2, 20),
    P("sizeVariation", "Size Variation (%)", 60, 0, 100),
    P("speedVariation", "Speed Variation (%)", 50, 0, 100),
    P("depthLayers", "Depth Layers", 3, 1, 5, "int"),
    P("depthFade", "Depth Fade (%)", 55, 0, 100),
    P("wind", "Wind (px/s)", 0, -1000, 1000),
    P("gustAmount", "Gust Amount (%)", 20, 0, 100),
    P("gustSpeed", "Gust Speed", 0.4, 0, 5),
    P("splashAmount", "Splash Amount (%)", 15, 0, 100),
    P("splashLevel", "Splash Level (%)", 92, 0, 100),
    P("refraction", "Refraction (%)", 25, 0, 100),
    P("highlight", "Highlight (%)", 40, 0, 200),
    P("softness", "Softness (%)", 35, 0, 100),
    P("motionBlur", "Motion Blur (%)", 60, 0, 200),
    P("fadeTop", "Fade Top (%)", 0, 0, 100),
    P("fadeBottom", "Fade Bottom (%)", 0, 0, 100),
    P("seed", "Random Seed", 7, 0, 999, "int"),
    PT("emitterCenter", "Emitter Center", [0.5, 0.5]),
    P("emitterWidth", "Emitter Width (%)", 120, 10, 300),
    P("emitterHeight", "Emitter Height (%)", 120, 10, 300),
    B("compositeOriginal", "Composite With Original", True),
    E("transferMode", "Transfer Mode", ["Composite", "Lighten", "Screen", "Add"]),
    P("bgDarken", "Background Darken (%)", 0, 0, 100),
    P("bgBlur", "Background Blur (px)", 0, 0, 60),
    P("bgDesaturate", "Background Desaturate (%)", 0, 0, 100),
    P("timeScale", "Time Scale (%)", 100, 0, 400),
    P("phase", "Phase", 0, 0, 100),
    B("loopable", "Loopable Animation", False),
    P("loopDuration", "Loop Duration (s)", 4, 0.5, 30),
    E("viewMode", "View", ["Result", "Rain Only", "Alpha"]),
    P("quality", "Quality (%)", 100, 10, 100),
] + FINISH

RAIN_GLSL = r"""
float mm_rain_layer(vec2 px, float layer, float t, vec2 res) {
    float density = clamp(amount / 50000.0, 0.0, 1.0);
    float cell = mix(90.0, 14.0, pow(density, 0.6)) * (1.0 + layer * 0.55);
    vec2 gp = px / cell;
    vec2 id = floor(gp);
    float acc = 0.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 cellId = id + vec2(float(i), float(j));
            vec2 rnd = fx_hash2(cellId * 1.7 + layer * 31.0 + seed);
            if (rnd.x > 0.25 + density * 0.75) continue;
            float spd = speed * (1.0 - layer * 0.22) *
                        (1.0 + (rnd.y - 0.5) * speedVariation / 50.0);
            float ang = radians(angle + (fx_hash(cellId + layer) - 0.5) *
                                2.0 * angleVariation);
            vec2 dir = normalize(vec2(sin(ang), cos(ang)));
            float fall = fract(rnd.y + t * max(spd, 1.0) / max(res.y, 1.0) +
                               phase * 0.01);
            vec2 head = (cellId + vec2(rnd.x, fall * 1.6 - 0.3)) * cell;
            head.x += wind * t * 0.15 + sin(t * gustSpeed * 6.2831 + rnd.x * 6.28) *
                      gustAmount * 0.6;
            vec2 rel = px - head;
            float along = dot(rel, dir);
            float across = dot(rel, vec2(-dir.y, dir.x));
            float len = streakLength * (dropSize / 10.0) *
                        (1.0 + motionBlur / 100.0) * (1.0 - layer * 0.25) *
                        (1.0 + (rnd.x - 0.5) * sizeVariation / 50.0);
            float wid = max(streakWidth * (1.0 - layer * 0.2), 0.4);
            float body = smoothstep(0.0, len * 0.25, along) *
                         smoothstep(len, len * 0.55, along);
            float core = exp(-across * across / (wid * wid)) * body;
            acc += core * (1.0 - layer * depthFade / 130.0);
        }
    }
    return acc;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 res = aurea.region.zw;
    vec2 px = uv * res;
    float t = aurea.time.x * timeScale / 100.0;
    if (loopable > 0.5) t = mod(t, max(loopDuration, 0.1));
    vec2 ec = emitterCenter * res;
    vec2 half_ = res * vec2(emitterWidth, emitterHeight) / 200.0;
    float emitMask = smoothstep(1.0, 0.85, abs(px.x - ec.x) / max(half_.x, 1.0)) *
                     smoothstep(1.0, 0.85, abs(px.y - ec.y) / max(half_.y, 1.0));
    float rain = 0.0;
    int layers = int(clamp(depthLayers, 1.0, 5.0));
    int maxLayers = quality > 66.0 ? layers : (quality > 33.0 ? min(layers, 3) : 2);
    for (int l = 0; l < 5; l++) {
        if (l >= maxLayers) break;
        rain += mm_rain_layer(px, float(l), t, res);
    }
    rain *= emitMask * opacity / 100.0;
    rain *= mix(1.0, smoothstep(0.0, 0.35, uv.y), fadeTop / 100.0);
    rain *= mix(1.0, smoothstep(1.0, 0.65, uv.y), fadeBottom / 100.0);
    float splashBand = smoothstep(0.06, 0.0, abs(uv.y - splashLevel / 100.0));
    float splash = splashBand * splashAmount / 100.0 *
        step(0.92, fx_hash(vec2(floor(px.x / 7.0), floor(t * 18.0) + seed)));
    vec2 refr = vec2(rain * refraction / 100.0 * 6.0, rain * 2.0) / res;
    vec4 bg = fx_blur_src(uv + refr, bgBlur, 16);
    vec3 bgRgb = bg.rgb / max(bg.a, 1e-4);
    bgRgb = mix(bgRgb, vec3(fx_luma(bgRgb)), bgDesaturate / 100.0);
    bgRgb *= 1.0 - bgDarken / 100.0;
    bg = vec4(bgRgb * bg.a, bg.a);
    float depthGate = clamp(0.5 + sourceDepth / 100.0, 0.0, 1.0);
    float vis = mix(1.0, 1.0 - src.a * 0.85, 1.0 - depthGate);
    vec3 dropRgb = dropColor.rgb * (0.75 + highlight / 100.0);
    float a = clamp((rain * vis + splash) * softness / 100.0 +
                    (rain * vis + splash) * (1.0 - softness / 100.0), 0.0, 1.0);
    vec4 rainCol = vec4(dropRgb * a, a);
    vec4 comp = bg;
    if (compositeOriginal > 0.5) {
        float mode = transferMode < 0.5 ? 0.0 : (transferMode < 1.5 ? 8.0 :
                     (transferMode < 2.5 ? 3.0 : 1.0));
        comp = fx_composite(rainCol, bg, mode);
    } else {
        comp = rainCol;
    }
    if (viewMode > 1.5) comp = vec4(vec3(a), 1.0);
    else if (viewMode > 0.5) comp = rainCol;
    return mm_finish(comp, src, uv);
}
"""

SNOW_PARAMS = [
    P("amount", "Amount", 3000, 0, 50000, "int"),
    P("speed", "Speed", 120, 0, 2000),
    P("amplitude", "Amplitude", 40, 0, 1000),
    P("frequency", "Frequency", 1, 0, 20),
    P("flakeSize", "Flake Size", 12, 0.1, 300),
    P("sourceDepth", "Source Depth (%)", 0, -100, 100),
    P("opacity", "Opacity (%)", 90, 0, 100),
    COL("flakeColor", "Flake Color", "#FFFFFF"),
    P("sizeVariation", "Size Variation (%)", 70, 0, 100),
    P("speedVariation", "Speed Variation (%)", 60, 0, 100),
    P("depthLayers", "Depth Layers", 3, 1, 5, "int"),
    P("depthBlur", "Depth Blur (px)", 6, 0, 60),
    P("depthFade", "Depth Fade (%)", 45, 0, 100),
    P("wind", "Wind (px/s)", 15, -1000, 1000),
    P("gustAmount", "Gust Amount (%)", 25, 0, 100),
    P("gustSpeed", "Gust Speed", 0.3, 0, 5),
    P("twinkle", "Twinkle (%)", 30, 0, 100),
    P("rotation", "Rotation (deg/s)", 20, -360, 360),
    E("flakeShape", "Flake Shape", ["Soft Round", "Crystal", "Hexagon", "Star"]),
    P("crystalDetail", "Crystal Detail (%)", 60, 0, 100),
    P("softness", "Softness (%)", 55, 0, 100),
    P("highlight", "Highlight (%)", 25, 0, 200),
    P("shadowAmount", "Flake Shadow (%)", 10, 0, 100),
    P("groundLevel", "Ground Level (%)", 100, 0, 100),
    P("accumulation", "Accumulation (%)", 0, 0, 100),
    P("fadeTop", "Fade Top (%)", 0, 0, 100),
    P("fadeBottom", "Fade Bottom (%)", 0, 0, 100),
    P("seed", "Random Seed", 11, 0, 999, "int"),
    PT("emitterCenter", "Emitter Center", [0.5, 0.5]),
    P("emitterWidth", "Emitter Width (%)", 120, 10, 300),
    P("emitterHeight", "Emitter Height (%)", 120, 10, 300),
    B("compositeOriginal", "Composite With Original", True),
    E("transferMode", "Transfer Mode", ["Composite", "Lighten", "Screen", "Add"]),
    P("bgDarken", "Background Darken (%)", 0, 0, 100),
    P("bgBlur", "Background Blur (px)", 0, 0, 60),
    P("bgBlue", "Background Blue (%)", 0, 0, 100),
    P("timeScale", "Time Scale (%)", 100, 0, 400),
    P("phase", "Phase", 0, 0, 100),
    B("loopable", "Loopable Animation", False),
    P("loopDuration", "Loop Duration (s)", 6, 0.5, 30),
    E("viewMode", "View", ["Result", "Snow Only", "Alpha"]),
    P("quality", "Quality (%)", 100, 10, 100),
] + FINISH

SNOW_GLSL = r"""
float mm_flake(vec2 rel, float radius, float rot, float shape) {
    float d = length(rel) / max(radius, 0.5);
    float soft = exp(-d * d * mix(1.2, 4.0, 1.0 - softness / 100.0));
    if (shape < 0.5) return soft;
    vec2 q = fx_rot(rel, rot) / max(radius, 0.5);
    float ang = atan(q.y, q.x);
    float arms = pow(abs(cos(ang * 3.0)), mix(2.0, 14.0, crystalDetail / 100.0));
    float crystal = arms * smoothstep(1.0, 0.15, d) + soft * 0.35;
    if (shape < 1.5) return crystal;
    float hex = smoothstep(1.0, 0.8, max(abs(q.x) * 0.866 + abs(q.y) * 0.5, abs(q.y)));
    if (shape < 2.5) return hex * (0.55 + 0.45 * soft);
    float star = pow(abs(cos(ang * 2.5)), 6.0) * smoothstep(1.0, 0.1, d);
    return star + soft * 0.3;
}
float mm_snow_layer(vec2 px, float layer, float t, vec2 res) {
    float density = clamp(amount / 50000.0, 0.0, 1.0);
    float cell = mix(110.0, 18.0, pow(density, 0.6)) * (1.0 + layer * 0.6);
    vec2 id = floor(px / cell);
    float acc = 0.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 cellId = id + vec2(float(i), float(j));
            vec2 rnd = fx_hash2(cellId * 2.3 + layer * 47.0 + seed);
            if (rnd.x > 0.2 + density * 0.8) continue;
            float spd = speed * (1.0 - layer * 0.25) *
                        (1.0 + (rnd.y - 0.5) * speedVariation / 50.0);
            float fall = fract(rnd.y + t * max(spd, 1.0) / max(res.y, 1.0) +
                               phase * 0.01);
            float wob = sin(t * frequency * 6.2831 + rnd.x * 6.2831) *
                        amplitude * (1.0 - layer * 0.3);
            vec2 center = (cellId + vec2(rnd.x, fall * 1.5 - 0.25)) * cell;
            center.x += wob + wind * t * 0.12 +
                        sin(t * gustSpeed * 6.2831 + layer) * gustAmount * 0.8;
            float radius = flakeSize * 0.5 * (1.0 - layer * 0.28) *
                           (1.0 + (rnd.x - 0.5) * sizeVariation / 50.0) +
                           depthBlur * layer * 0.35;
            float rot = radians(rotation) * t + rnd.y * 6.2831;
            float tw = 1.0 - twinkle / 100.0 * 0.6 *
                       (0.5 + 0.5 * sin(t * 7.0 + rnd.x * 40.0));
            acc += mm_flake(px - center, max(radius, 0.6), rot, flakeShape) *
                   tw * (1.0 - layer * depthFade / 140.0);
        }
    }
    return acc;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 res = aurea.region.zw;
    vec2 px = uv * res;
    float t = aurea.time.x * timeScale / 100.0;
    if (loopable > 0.5) t = mod(t, max(loopDuration, 0.1));
    vec2 ec = emitterCenter * res;
    vec2 half_ = res * vec2(emitterWidth, emitterHeight) / 200.0;
    float emitMask = smoothstep(1.0, 0.85, abs(px.x - ec.x) / max(half_.x, 1.0)) *
                     smoothstep(1.0, 0.85, abs(px.y - ec.y) / max(half_.y, 1.0));
    float snow = 0.0;
    int layers = int(clamp(depthLayers, 1.0, 5.0));
    int maxLayers = quality > 66.0 ? layers : (quality > 33.0 ? min(layers, 3) : 2);
    for (int l = 0; l < 5; l++) {
        if (l >= maxLayers) break;
        snow += mm_snow_layer(px, float(l), t, res);
    }
    snow *= emitMask * opacity / 100.0;
    snow *= smoothstep(groundLevel / 100.0 + 0.02, groundLevel / 100.0 - 0.05, uv.y);
    snow *= mix(1.0, smoothstep(0.0, 0.35, uv.y), fadeTop / 100.0);
    snow *= mix(1.0, smoothstep(1.0, 0.65, uv.y), fadeBottom / 100.0);
    float ground = accumulation / 100.0 *
        smoothstep(groundLevel / 100.0 - 0.08, groundLevel / 100.0, uv.y) *
        (0.7 + 0.3 * fx_noise(vec2(px.x * 0.02, seed)));
    vec4 bg = fx_blur_src(uv, bgBlur, 16);
    vec3 bgRgb = bg.rgb / max(bg.a, 1e-4);
    bgRgb *= 1.0 - bgDarken / 100.0;
    bgRgb = mix(bgRgb, bgRgb * vec3(0.82, 0.9, 1.12), bgBlue / 100.0);
    bg = vec4(bgRgb * bg.a, bg.a);
    float depthGate = clamp(0.5 + sourceDepth / 100.0, 0.0, 1.0);
    float vis = mix(1.0, 1.0 - src.a * 0.85, 1.0 - depthGate);
    float a = clamp(snow * vis + ground, 0.0, 1.0);
    vec3 flakeRgb = flakeColor.rgb * (0.8 + highlight / 100.0);
    vec4 snowCol = vec4(flakeRgb * a, a);
    vec4 shadowCol = vec4(vec3(0.0), a * shadowAmount / 100.0);
    vec4 comp = fx_composite(shadowCol, bg, 0.0);
    if (compositeOriginal > 0.5) {
        float mode = transferMode < 0.5 ? 0.0 : (transferMode < 1.5 ? 8.0 :
                     (transferMode < 2.5 ? 3.0 : 1.0));
        comp = fx_composite(snowCol, comp, mode);
    } else {
        comp = snowCol;
    }
    if (viewMode > 1.5) comp = vec4(vec3(a), 1.0);
    else if (viewMode > 0.5) comp = snowCol;
    return mm_finish(comp, src, uv);
}
"""

def presets_for(params, variants):
    defaults = {}
    for p in params:
        if p["type"] in ("curve", "gradient", "layerImage"):
            continue
        defaults[p["id"]] = p["default"]
    out = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    for name, over in variants:
        s = dict(defaults)
        s.update(over)
        out.append({"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                    "name": name, "set": s})
    assert len(out) == 14, len(out)
    return out

RAIN_PRESETS = [
    ("Light Drizzle", {"amount": 1200, "speed": 320, "opacity": 45, "streakLength": 34}),
    ("Heavy Downpour", {"amount": 26000, "speed": 900, "opacity": 95, "bgDarken": 18}),
    ("Storm Slant", {"amount": 16000, "angle": -38, "wind": -260, "gustAmount": 70}),
    ("Night Rain", {"amount": 9000, "bgDarken": 42, "bgDesaturate": 35, "highlight": 90}),
    ("Backlit Rain", {"amount": 11000, "highlight": 170, "dropColor": "#FFE9C4", "finGlow": 22}),
    ("Macro Drops", {"amount": 1800, "dropSize": 42, "streakLength": 130, "refraction": 70}),
    ("Fine Mist Rain", {"amount": 30000, "dropSize": 3, "streakLength": 22, "opacity": 38}),
    ("Splash Ground", {"amount": 14000, "splashAmount": 85, "splashLevel": 88}),
    ("Behind Subject", {"amount": 12000, "sourceDepth": -80, "opacity": 70}),
    ("Looping Rain", {"amount": 8000, "loopable": True, "loopDuration": 3}),
    ("Slow Motion", {"amount": 7000, "timeScale": 28, "motionBlur": 130, "streakLength": 110}),
    ("Monsoon", {"amount": 42000, "speed": 1300, "angle": -24, "bgDarken": 28, "splashAmount": 60}),
    ("Rain Only Matte", {"viewMode": 1, "amount": 10000, "opacity": 100}),
]
SNOW_PRESETS = [
    ("Light Flurry", {"amount": 900, "opacity": 65, "flakeSize": 8}),
    ("Heavy Snowfall", {"amount": 24000, "opacity": 96, "bgDarken": 12}),
    ("Blizzard", {"amount": 32000, "speed": 420, "wind": 420, "amplitude": 130, "gustAmount": 85}),
    ("Big Soft Flakes", {"amount": 1600, "flakeSize": 46, "softness": 85, "depthBlur": 14}),
    ("Crystal Snow", {"amount": 5000, "flakeShape": 1, "crystalDetail": 90, "twinkle": 65}),
    ("Night Snow", {"amount": 9000, "bgDarken": 45, "bgBlue": 55, "highlight": 70}),
    ("Golden Hour Snow", {"amount": 7000, "flakeColor": "#FFE3B8", "highlight": 90, "finGlow": 16}),
    ("Ground Accumulation", {"amount": 10000, "groundLevel": 88, "accumulation": 75}),
    ("Behind Subject", {"amount": 9000, "sourceDepth": -80}),
    ("Looping Snow", {"amount": 6000, "loopable": True, "loopDuration": 5}),
    ("Slow Dreamy", {"amount": 4500, "timeScale": 35, "amplitude": 90, "frequency": 0.5}),
    ("Wobble Flurry", {"amount": 8000, "amplitude": 180, "frequency": 2.6}),
    ("Snow Only Matte", {"viewMode": 1, "amount": 8000, "opacity": 100}),
]

SHADERS = [
    dict(slug="cc-rain", name="CC Rain", category="CC Simulation",
         summary="Legacy angled rain streaks with depth layers, wind gusts, splashes and refraction. Independent counterpart of the Cycore CC effect \"CC Rain\" (superseded by CC Rainfall) for AUREA, written from scratch. Not affiliated with Cycore Systems, Boris FX or Adobe.",
         params=RAIN_PARAMS, glsl=RAIN_GLSL, presets=RAIN_PRESETS, margin=128),
    dict(slug="cc-snow", name="CC Snow", category="CC Simulation",
         summary="Legacy gently falling, wobbling snow flakes with depth layers, crystal shapes, twinkle and ground accumulation. Independent counterpart of the Cycore CC effect \"CC Snow\" (superseded by CC Snowfall) for AUREA, written from scratch. Not affiliated with Cycore Systems, Boris FX or Adobe.",
         params=SNOW_PARAMS, glsl=SNOW_GLSL, presets=SNOW_PRESETS, margin=128),
]

# ------------------------------------------------------------------ emit
def collect(controls, key, out):
    for c in controls:
        if key == "id":
            out.append(c["id"])
        elif key in c:
            out.append(c[key])
        collect(c.get("children", []), key, out)
    return out

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for t in TOOLS:
        desc = (t["summary"] + " Independent implementation for AUREA; "
                "not affiliated with " + t["vendor"] + ".")
        assert len(desc) <= 512, (t["slug"], len(desc))
        assert len(t["category"]) <= 32, t["slug"]
        ids = collect(t["controls"], "id", [])
        assert len(ids) == len(set(ids)), (t["slug"], "duplicate ids")
        js = SHARED_JS + t["js"]
        handlers = []
        for key in ("onClick", "onChange", "onSelect"):
            handlers += collect(t["controls"], key, [])
        if t["on_open"]:
            handlers.append(t["on_open"])
        for fn in handlers:
            assert re.search(r"function\s+" + re.escape(fn) + r"\s*\(", js), (t["slug"], fn)
        panel = {"id": "main", "title": t["name"], "icon": t["icon"],
                 "placement": ["editor.panel"], "controls": t["controls"]}
        if t["on_open"]:
            panel["onOpen"] = t["on_open"]
        manifest = {
            "aureaPlugin": 3.1,
            "id": "community." + t["vslug"] + "." + t["slug"],
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": t["name"], "pt-BR": t["name"]},
            "description": {"en": desc, "pt-BR": desc},
            "category": t["category"],
            "kind": "panel",
            "script": "main.js",
            "permissions": {"clipboard": True},
            "ui": {"panels": [panel], "actions": [
                {"id": "openMenu", "title": t["name"], "icon": t["icon"],
                 "placement": "editor.menu", "panel": "main"},
                {"id": "openToolbar", "title": t["name"], "icon": t["icon"],
                 "placement": "layer.toolbar", "panel": "main"}]},
        }
        out = OUT / t["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        (out / "main.js").write_text(
            "// " + t["name"] + " - independent AUREA panel implementation.\n"
            "// Not affiliated with " + t["vendor"] + ".\n" + js.strip() + "\n")
        print(t["slug"], "panel", len(ids), "controls")
    for s in SHADERS:
        assert 50 <= len(s["params"]) <= 65, (s["slug"], len(s["params"]))
        assert len(s["summary"]) <= 512 and len(s["category"]) <= 32
        glsl = SHARED + FINISH_GLSL + s["glsl"]
        for p in s["params"]:
            assert re.search(r"\b" + re.escape(p["id"]) + r"\b", glsl), (s["slug"], p["id"])
        manifest = {
            "aureaPlugin": 3.1,
            "id": "community.ccfx." + s["slug"],
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": s["name"], "pt-BR": s["name"]},
            "description": {"en": s["summary"], "pt-BR": s["summary"]},
            "category": s["category"],
            "kind": "shader",
            "params": s["params"],
            "presets": presets_for(s["params"], s["presets"]),
            "passes": [{"shader": "pass1.frag"}],
            "margin": s["margin"],
        }
        out = OUT / s["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        (out / "pass1.frag").write_text(glsl)
        print(s["slug"], "shader", len(s["params"]), "params", len(manifest["presets"]), "presets")

if __name__ == "__main__":
    main()
