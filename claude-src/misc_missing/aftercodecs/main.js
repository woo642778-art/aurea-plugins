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
