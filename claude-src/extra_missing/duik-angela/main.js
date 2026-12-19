// Duik Angela - independent AUREA panel implementation. Not affiliated with Rainbox Laboratory.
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


function dkCtrl(c,name,x,y,size) {
  var n = emAddNull(c,name,x,y);
  var dot = emAddShape(c,"circle",name + " Shape",x,y,size||16,emG("dkColor","#E74C3C"));
  try { dot.parent = n; } catch (e) {}
  return n;
}
var dkBuild = withUndo("Duik Angela Build", function () {
  var c = emComp(), nm = emG("dkName","Hero") || "Hero", H = emN("dkHeight",900);
  var cx = c.width/2, ground = c.height/2 + H/2;
  var hips = dkCtrl(c,nm + " Hips",cx,ground-H*0.52,22);
  var chest = dkCtrl(c,nm + " Chest",cx,ground-H*0.78,20);
  try { chest.parent = hips; } catch (e) {}
  var made = ["Hips","Chest"];
  if (emG("dkHead",true)) { var head = dkCtrl(c,nm + " Head",cx,ground-H*0.94,18); try { head.parent = chest; } catch (e) {} made.push("Head"); }
  if (emG("dkArms",true)) {
    ["L","R"].forEach(function (s) { var dir = s === "L" ? -1 : 1;
      var sh = dkCtrl(c,nm + " Shoulder " + s,cx+dir*H*0.16,ground-H*0.80,14);
      var el = dkCtrl(c,nm + " Elbow " + s,cx+dir*H*0.30,ground-H*0.62,13);
      var ha = dkCtrl(c,nm + " Hand " + s,cx+dir*H*0.36,ground-H*0.44,14);
      try { sh.parent = chest; el.parent = sh; ha.parent = el; } catch (e) {} });
    made.push("Arms x2");
  }
  if (emG("dkLegs",true)) {
    ["L","R"].forEach(function (s) { var dir = s === "L" ? -1 : 1;
      var kn = dkCtrl(c,nm + " Knee " + s,cx+dir*H*0.10,ground-H*0.28,14);
      var ft = dkCtrl(c,nm + " Foot " + s,cx+dir*H*0.12,ground,15);
      try { kn.parent = hips; ft.parent = kn; } catch (e) {} });
    made.push("Legs x2");
  }
  if (emG("dkParentSel",false)) emSel(c).forEach(function (l) { try { l.parent = hips; } catch (e) {} });
  emStatus("Rig '" + nm + "' built: " + made.join(", ") + ". Parent artwork to matching controllers. No IK/puppet API in AUREA, chains are FK parented nulls.");
});
function dkFind(c,suffix) {
  var nm = emG("dkName","Hero");
  var l = emAll(c).filter(function (x) { return x.name === nm + " " + suffix; })[0];
  if (!l) throw new Error("Build the rig first (missing " + nm + " " + suffix + ").");
  return l;
}
var dkWalk = withUndo("Duik Angela Walk", function () {
  var c = emComp(), hips = dkFind(c,"Hips"), p = emProp(hips,"position"), base = emPos(hips);
  var d = emN("dkCycle",1), bob = emN("dkBob",24), t = c.time||0;
  for (var i=0;i<=4;i++) p.setValueAtTime(t+d*i/4,[base[0],base[1]+(i%2?-bob:0)]);
  ["Foot L","Foot R"].forEach(function (s,idx) { try {
    var f = dkFind(c,s), fp = emProp(f,"position"), fb = emPos(f);
    for (var i=0;i<=4;i++) { var ph = (i+idx*2)%4;
      fp.setValueAtTime(t+d*i/4,[fb[0]+(ph===0?-70:ph===2?70:0),fb[1]+(ph===1?-46:0)]); }
  } catch (e) {} });
  emStatus("Walk cycle keys on Hips + Feet.");
});
var dkBlink = withUndo("Duik Angela Blink", function () {
  var c = emComp(), sel = emSel(c,true), t = c.time||0;
  sel.forEach(function (l) { var sc = emProp(l,"scale"), base = emVec(emVal(sc),[100,100]);
    [0,2.4].forEach(function (o) {
      sc.setValueAtTime(t+o,[base[0],base[1]]);
      sc.setValueAtTime(t+o+0.07,[base[0],base[1]*0.08]);
      sc.setValueAtTime(t+o+0.14,[base[0],base[1]]);
    }); });
  emStatus("Blink keys on " + sel.length + " selected layer(s).");
});
var dkBreathe = withUndo("Duik Angela Breathe", function () {
  var c = emComp(), chest = dkFind(c,"Chest");
  var ok = emExpr(emProp(chest,"scale"), "var b=Math.sin(time*2.2)*1.6; [value[0]+b, value[1]+b*0.6]");
  emStatus(ok ? "Breathing expression on Chest scale." : "Expression rejected.");
});
var dkReport = withUndo("Duik Angela Report", function () {
  var c = emComp(), nm = emG("dkName","Hero");
  var rig = emAll(c).filter(function (l) { return l.name.indexOf(nm) === 0; }), keys = 0;
  rig.forEach(function (l) { emProps(l).forEach(function (p) { keys += emKeys(p[1]); }); });
  emStatus("Rig '" + nm + "': " + rig.length + " layers, " + keys + " keys.");
});

