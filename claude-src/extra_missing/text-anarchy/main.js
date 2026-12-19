// Text Anarchy - independent AUREA panel implementation. Not affiliated with Digital Anarchy.
// Shared panel helpers (extra_missing batch). Independent implementation.
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } catch (err) {
      try { ui.alert(String(err && err.message ? err.message : err)); } catch (e2) {}
    } finally { try { app.endUndoGroup(); } catch (e3) {} }
  };
}
function emComp() { var c = app.project && app.project.activeItem; if (!c) throw new Error("Open a composition first."); return c; }
function emAll(c) {
  if (c.allLayers) return c.allLayers.slice();
  if (c.layers && c.layers.toArray) return c.layers.toArray();
  var out = []; for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i)); return out;
}
function emSel(c, need) { var s = (c.selectedLayers || []).slice(); if (need && !s.length) throw new Error("Select at least one layer first."); return s; }
function emStatus(m) { try { ui.setText("status", m); } catch (e) {} }
function emToast(m) { try { ui.toast(m); } catch (e) {} }
function emG(id, d) { try { var v = ui.get(id); return (v === null || v === undefined) ? d : v; } catch (e) { return d; } }
function emN(id, d) { var v = Number(emG(id, d)); return isFinite(v) ? v : d; }
function emClamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
function emPad(n, w) { var s = String(n); while (s.length < w) s = "0" + s; return s; }
function emStore(k, d) { try { var v = storage.get(k); return (v === null || v === undefined) ? d : v; } catch (e) { return d; } }
function emSave(k, v) { try { storage.set(k, v); } catch (e) {} }
function emCopy(t) { try { clipboard.writeText(String(t)); return true; } catch (e) { return false; } }
function emHexRgb(hex) {
  var h = String(hex || "#000000").split("#").join("");
  if (h.length === 3) h = h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
  return [parseInt(h.substring(0,2),16)/255, parseInt(h.substring(2,4),16)/255, parseInt(h.substring(4,6),16)/255];
}
function emRand(seed) {
  var s = Math.floor(Math.abs(seed || 1)) % 2147483647; if (s <= 0) s += 2147483646;
  return function () { s = s * 16807 % 2147483647; return (s - 1) / 2147483646; };
}
function emProps(l) {
  var names = ["position","scale","rotation","opacity","anchorPoint"], out = [];
  for (var i = 0; i < names.length; i++) {
    var p = null;
    try { p = l[names[i]] || (l.property ? l.property(names[i]) : null); } catch (e) { p = null; }
    if (p && p.setValueAtTime) out.push([names[i], p]);
  }
  return out;
}
function emProp(l, name) { var ps = emProps(l); for (var i = 0; i < ps.length; i++) if (ps[i][0] === name) return ps[i][1]; return null; }
function emVal(p, t) { try { return (t === undefined) ? p.value : p.valueAtTime(t); } catch (e) { return null; } }
function emVec(v, d) {
  if (Array.isArray(v)) return [Number(v[0]) || 0, Number(v[1]) || 0, Number(v[2]) || 0];
  if (typeof v === "number") return [v, v, v];
  return d || [0, 0, 0];
}
function emPos(l) { var p = emProp(l, "position"); return p ? emVec(emVal(p)) : [0, 0, 0]; }
function emSetPos(l, x, y) { var p = emProp(l, "position"); if (p) { try { p.setValue([x, y]); } catch (e) {} } }
function emSize(l, c) {
  var w = Number(l.width) || 0, h = Number(l.height) || 0;
  if (!w || !h) { w = c.width / 4; h = c.height / 4; }
  var sc = emVec(emVal(emProp(l, "scale") || {}), [100, 100]);
  return [w * Math.abs(sc[0]) / 100, h * Math.abs(sc[1]) / 100];
}
function emKeys(p) { try { return p.numKeys || 0; } catch (e) { return 0; } }
function emKeyList(p) {
  var out = [];
  for (var k = 1; k <= emKeys(p); k++) { var item = { t: 0, v: null }; try { item.t = p.keyTime(k); item.v = p.keyValue(k); } catch (e) {} out.push(item); }
  return out;
}
function emEaseKeys(layers, inInf, outInf, interp) {
  var n = 0;
  layers.forEach(function (l) { emProps(l).forEach(function (pair) {
    var p = pair[1];
    for (var k = 1; k <= emKeys(p); k++) {
      try {
        if (interp) p.setInterpolationTypeAtKey(k, interp);
        else if (p.setTemporalEaseAtKey) {
          try { p.setTemporalEaseAtKey(k, [new KeyframeEase(0, inInf)], [new KeyframeEase(0, outInf)]); }
          catch (e1) { p.setTemporalEaseAtKey(k, inInf / 100, outInf / 100); }
        }
        n++;
      } catch (e) {}
    }
  }); });
  return n;
}
function emShift(l, dt) {
  try { l.startTime = (l.startTime || 0) + dt; } catch (e) {}
  try { l.inPoint = l.inPoint + dt; l.outPoint = l.outPoint + dt; } catch (e2) {}
}
function emStagger(c, layers, frames, reverse, shuffleSeed) {
  var list = layers.slice(); if (reverse) list.reverse();
  if (shuffleSeed) { var r = emRand(shuffleSeed);
    for (var i = list.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var t = list[i]; list[i] = list[j]; list[j] = t; } }
  var fd = c.frameDuration || (1 / (c.frameRate || 30));
  list.forEach(function (l, i) { emShift(l, i * frames * fd); });
  return list.length;
}
function emSequence(c, layers, gapFrames, reverse) {
  var list = layers.slice(); if (reverse) list.reverse();
  var fd = c.frameDuration || (1 / (c.frameRate || 30));
  var t = list.length ? list[0].inPoint : 0;
  list.forEach(function (l) { var dur = Math.max(fd, l.outPoint - l.inPoint); emShift(l, t - l.inPoint); t += dur + gapFrames * fd; });
  return list.length;
}
function emAddNull(c, name, x, y) { var l = c.layers.addNull(false); l.name = name; emSetPos(l, x === undefined ? c.width/2 : x, y === undefined ? c.height/2 : y); return l; }
function emAddText(c, text, name, x, y, size, color) {
  var l = c.layers.addText(text); l.name = name || text.substring(0, 40);
  try { l.fontSize = size || 48; } catch (e) {}
  try { if (color) l.fillColor = color; } catch (e2) {}
  emSetPos(l, x === undefined ? c.width/2 : x, y === undefined ? c.height/2 : y); return l;
}
function emAddShape(c, kind, name, x, y, scale, color) {
  var l = c.layers.addShape(kind || "roundedSquare"); l.name = name;
  emSetPos(l, x === undefined ? c.width/2 : x, y === undefined ? c.height/2 : y);
  var sc = emProp(l, "scale"); if (sc && scale) { try { sc.setValue([scale, scale]); } catch (e) {} }
  try { if (color) l.fillColor = color; } catch (e2) {}
  return l;
}
function emAddSolid(c, name, color, w, h, x, y) {
  var l = c.layers.addSolid(emHexRgb(color || "#808080"), name, Math.round(w || c.width), Math.round(h || c.height));
  if (x !== undefined) emSetPos(l, x, y); return l;
}
function emDup(l, suffix) { var d = l.duplicate(); if (suffix) { try { d.name = l.name + suffix; } catch (e) {} } return d; }
function emMarker(c, t, name, color) { try { c.addMarker(t, name, color || "#FFCC00"); return true; } catch (e) { return false; } }
function emSelectOnly(c, layers) { emAll(c).forEach(function (l) { try { l.selected = layers.indexOf(l) >= 0; } catch (e) {} }); }
function emExpr(p, code) { if (!p) return false; try { p.expression = code; p.expressionEnabled = true; return true; } catch (e) { return false; } }
function emClearExpr(layers) {
  var n = 0;
  layers.forEach(function (l) { emProps(l).forEach(function (pair) {
    try { if (pair[1].expression) { pair[1].expression = ""; n++; } } catch (e) {} }); });
  return n;
}
function emEffects(l) {
  var out = [], e = l.effects; if (!e) return out;
  var n = (e.length !== undefined) ? e.length : (e.numProperties || 0);
  for (var i = 0; i <= n; i++) { var x = null; try { x = e[i]; } catch (err) {} if (x && out.indexOf(x) < 0) out.push(x); }
  return out;
}
function emTextOf(l) {
  try { var v = l.sourceText ? l.sourceText.value : null;
    if (v && typeof v === "object") return String(v.text || "");
    if (typeof v === "string") return v; } catch (e) {}
  return "";
}
function emSetText(l, text) {
  try { var v = l.sourceText.value;
    if (v && typeof v === "object") { var d = JSON.parse(JSON.stringify(v)); d.text = text; l.sourceText.setValue(d); }
    else l.sourceText.setValue(text);
    return true; } catch (e) { return false; }
}
function emIsText(l) { return l.type === "text" || !!l.sourceText; }
function emTimecode(t, fps) {
  var f = Math.round((t - Math.floor(t)) * fps), s = Math.floor(t) % 60, m = Math.floor(t/60) % 60, h = Math.floor(t/3600);
  return emPad(h,2) + ":" + emPad(m,2) + ":" + emPad(s,2) + ":" + emPad(f,2);
}
function emParseTime(s, fps) {
  var nums = String(s || "").split(":").map(function (p) { return parseFloat(p) || 0; });
  if (nums.length === 1) return nums[0];
  if (nums.length === 2) return nums[0]*60 + nums[1];
  if (nums.length === 3) return nums[0]*3600 + nums[1]*60 + nums[2];
  return nums[0]*3600 + nums[1]*60 + nums[2] + nums[3]/(fps || 30);
}
function emLines(text) {
  return String(text || "").split("\n").map(function (s) { return s.trim(); }).filter(function (s) { return s.length > 0; });
}
function emInfo() {
  var c = emComp(), all = emAll(c), sel = emSel(c), keys = 0;
  sel.forEach(function (l) { emProps(l).forEach(function (p) { keys += emKeys(p[1]); }); });
  emStatus(c.name + " " + c.width + "x" + c.height + " @ " + Math.round(c.frameRate || 30) + "fps, " +
    all.length + " layers, " + sel.length + " selected, " + keys + " keys on selection, playhead " +
    emTimecode(c.time || 0, c.frameRate || 30) + ".");
}


function taTextLayers(c) {
  var sel = emSel(c, true).filter(emIsText);
  if (!sel.length) throw new Error("Select a text layer first.");
  return sel;
}
function taSetKey(l, t, text) {
  try {
    var v = l.sourceText.value;
    if (v && typeof v === "object") { var d = JSON.parse(JSON.stringify(v)); d.text = text; l.sourceText.setValueAtTime(t,d); }
    else l.sourceText.setValueAtTime(t,text);
  } catch (e) {}
}
var taScramble = withUndo("Text Anarchy Scramble", function () {
  var c = emComp(), sel = taTextLayers(c), dur = emN("taDur",1.6), steps = Math.round(emN("taSteps",16));
  var chars = emG("taChars","#@$%") || "#@$%", r = emRand(emN("taSeed",42)), t0 = c.time||0;
  sel.forEach(function (l) {
    var finalText = emTextOf(l) || l.name;
    for (var s=0;s<=steps;s++) {
      var reveal = Math.floor(finalText.length * s/steps), out = "";
      for (var i=0;i<finalText.length;i++) {
        out += (i < reveal || finalText[i] === " ") ? finalText[i] : chars[Math.floor(r()*chars.length)];
      }
      taSetKey(l, t0 + dur*s/steps, out);
    }
  });
  emStatus("Scramble-decode reveal on " + sel.length + " text layer(s), " + steps + " steps.");
});
var taFlicker = withUndo("Text Anarchy Flicker", function () {
  var c = emComp(), sel = emSel(c, true), dur = emN("taDur",1.6), steps = Math.round(emN("taSteps",16));
  var r = emRand(emN("taSeed",42)), t0 = c.time||0;
  sel.forEach(function (l) {
    var op = emProp(l,"opacity");
    for (var s=0;s<=steps;s++) op.setValueAtTime(t0+dur*s/steps, s===steps ? 100 : (r()>0.45 ? 100 : Math.round(r()*30)));
  });
  emEaseKeys(sel,0,0,"hold");
  emStatus("Flicker opacity keys on " + sel.length + " layers.");
});
var taType = withUndo("Text Anarchy Type", function () {
  var c = emComp(), sel = taTextLayers(c), dur = emN("taDur",1.6), t0 = c.time||0;
  sel.forEach(function (l) {
    var text = emTextOf(l) || l.name;
    for (var i=0;i<=text.length;i++) taSetKey(l, t0 + dur*i/Math.max(1,text.length), text.substring(0,i) + (i<text.length ? "_" : ""));
  });
  emStatus("Type-on keys on " + sel.length + " text layer(s).");
});
var taJitter = withUndo("Text Anarchy Jitter", function () {
  var c = emComp(), sel = emSel(c, true), dur = emN("taDur",1.6), steps = Math.round(emN("taSteps",16));
  var jit = emN("taJitter",26), rot = emN("taRot",14), r = emRand(emN("taSeed",42)), t0 = c.time||0;
  sel.forEach(function (l) {
    var p = emProp(l,"position"), base = emPos(l), rp = emProp(l,"rotation");
    for (var s=0;s<=steps;s++) {
      var f = s===steps ? 0 : 1 - s/steps;
      p.setValueAtTime(t0+dur*s/steps,[base[0]+(r()*2-1)*jit*f, base[1]+(r()*2-1)*jit*f]);
      if (rp) rp.setValueAtTime(t0+dur*s/steps,(r()*2-1)*rot*f);
    }
  });
  emEaseKeys(sel,0,0,"hold");
  emStatus("Decaying jitter keys on " + sel.length + " layers.");
});
var taGlitch = withUndo("Text Anarchy Glitch", function () {
  var c = emComp(), sel = emSel(c, true), made = 0;
  sel.forEach(function (l) {
    ["#FF004C","#00E5FF"].forEach(function (col,i) {
      var d = emDup(l, i===0 ? " glitch R" : " glitch C");
      var p = emPos(d); emSetPos(d, p[0]+(i===0?-8:8), p[1]);
      try { d.fillColor = col; } catch (e) {}
      var op = emProp(d,"opacity"); if (op) op.setValue(65);
      made++;
    });
  });
  emStatus("Created " + made + " RGB-split glitch copies (offset + tinted).");
});
var taExpr = withUndo("Text Anarchy Wiggle", function () {
  var c = emComp(), sel = emSel(c, true), n = 0;
  sel.forEach(function (l) {
    if (emExpr(emProp(l,"position"), "wiggle(9," + emN("taJitter",26) + ")")) n++;
  });
  emStatus("Wiggle expression on " + n + " layers.");
});
var taClear = withUndo("Text Anarchy Clear", function () {
  var c = emComp(); emStatus("Cleared " + emClearExpr(emSel(c,true)) + " expressions.");
});

