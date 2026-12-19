// Motion 4 - independent AUREA panel implementation. Not affiliated with Mt. Mograph.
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


var m4SetAnchor = withUndo("Motion 4 Anchor", function () {
  var c = emComp(), sel = emSel(c, true), idx = emN("m4Anchor",0);
  var fx = [0.5,0,0.5,1,0,1,0,0.5,1][idx], fy = [0.5,0,0,0,0.5,0.5,1,1,1][idx];
  var n = 0;
  sel.forEach(function (l) {
    var size = emSize(l,c), ap = emProp(l,"anchorPoint"), pos = emPos(l);
    var old = emVec(emVal(ap),[0,0]);
    var nx = fx*size[0], ny = fy*size[1];
    try { ap.setValue([nx,ny]); emSetPos(l, pos[0]+(nx-old[0]), pos[1]+(ny-old[1])); n++; } catch (e) {}
  });
  emStatus("Anchor moved on " + n + " layer(s), position compensated so artwork stays put (size estimated when the API hides layer bounds).");
});
var m4Null = withUndo("Motion 4 Null", function () {
  var c = emComp(), sel = emSel(c, true);
  var p = emPos(sel[0]);
  var nul = emAddNull(c, sel[0].name + " CTRL", p[0], p[1]);
  sel.forEach(function (l) { try { l.parent = nul; } catch (e) {} });
  emStatus("Control null created and " + sel.length + " layer(s) parented.");
});
var m4Clone = withUndo("Motion 4 Clone", function () {
  var c = emComp(), sel = emSel(c, true), count = Math.round(emN("m4Clones",5)), n = 0;
  sel.forEach(function (l) {
    for (var i=1;i<=count;i++) { var d = emDup(l," " + (i+1)); var p = emPos(d); emSetPos(d,p[0]+i*30,p[1]+i*30); n++; }
  });
  emStatus("Created " + n + " clone(s), offset diagonally.");
});
var m4Center = withUndo("Motion 4 Center", function () {
  var c = emComp(), sel = emSel(c, true);
  sel.forEach(function (l) { emSetPos(l, c.width/2, c.height/2); });
  emStatus("Centered " + sel.length + " layer(s) in comp.");
});
function m4Keys(fn) {
  var c = emComp(), sel = emSel(c, true);
  var amt = emN("m4Amt",60), dur = emN("m4Dur",0.8), stag = emN("m4Stagger",4);
  var fd = c.frameDuration || 1/30, t0 = c.time||0;
  sel.forEach(function (l,i) { fn(l, t0 + i*stag*fd, amt, dur); });
  emEaseKeys(sel, 75, 75);
  return sel.length;
}
var m4Excite = withUndo("Motion 4 Excite", function () {
  var n = m4Keys(function (l,t,amt,dur) {
    var sc = emProp(l,"scale"), base = emVec(emVal(sc),[100,100]);
    sc.setValueAtTime(t,[base[0],base[1]]);
    sc.setValueAtTime(t+dur*0.35,[base[0]+amt*0.4,base[1]+amt*0.4]);
    sc.setValueAtTime(t+dur*0.65,[base[0]-amt*0.15,base[1]-amt*0.15]);
    sc.setValueAtTime(t+dur,[base[0],base[1]]);
  });
  emStatus("Excite overshoot keys on " + n + " layer(s).");
});
var m4Jump = withUndo("Motion 4 Jump", function () {
  var n = m4Keys(function (l,t,amt,dur) {
    var p = emProp(l,"position"), base = emPos(l);
    p.setValueAtTime(t,base);
    p.setValueAtTime(t+dur*0.5,[base[0],base[1]-amt*3]);
    p.setValueAtTime(t+dur,base);
  });
  emStatus("Jump keys on " + n + " layer(s).");
});
var m4Orbit = withUndo("Motion 4 Orbit", function () {
  var n = m4Keys(function (l,t,amt,dur) {
    var p = emProp(l,"position"), base = emPos(l), r = amt*2;
    for (var i=0;i<=8;i++) {
      var a = i/8*Math.PI*2;
      p.setValueAtTime(t+dur*i/8,[base[0]+Math.cos(a)*r, base[1]+Math.sin(a)*r]);
    }
  });
  emStatus("Orbit keys (full circle) on " + n + " layer(s).");
});
var m4Warp = withUndo("Motion 4 Warp", function () {
  var n = m4Keys(function (l,t,amt,dur) {
    var sc = emProp(l,"scale"), base = emVec(emVal(sc),[100,100]);
    sc.setValueAtTime(t,[base[0],base[1]]);
    sc.setValueAtTime(t+dur*0.4,[base[0]*(1+amt/200),base[1]*(1-amt/300)]);
    sc.setValueAtTime(t+dur,[base[0],base[1]]);
  });
  emStatus("Warp squash-stretch keys on " + n + " layer(s).");
});
var m4Burst = withUndo("Motion 4 Burst", function () {
  var c = emComp(), sel = emSel(c, true), amt = emN("m4Amt",60), dur = emN("m4Dur",0.8), t = c.time||0;
  sel.forEach(function (l,i) {
    var a = i/Math.max(1,sel.length)*Math.PI*2, p = emProp(l,"position"), base = emPos(l);
    p.setValueAtTime(t,base);
    p.setValueAtTime(t+dur,[base[0]+Math.cos(a)*amt*4, base[1]+Math.sin(a)*amt*4]);
    var op = emProp(l,"opacity"); if (op) { op.setValueAtTime(t,100); op.setValueAtTime(t+dur,0); }
  });
  emEaseKeys(sel,40,85);
  emStatus("Burst: " + sel.length + " layer(s) fly out and fade.");
});
var m4Ease = withUndo("Motion 4 Ease", function () {
  var c = emComp();
  emStatus("Eased " + emEaseKeys(emSel(c,true),75,75) + " keys.");
});

