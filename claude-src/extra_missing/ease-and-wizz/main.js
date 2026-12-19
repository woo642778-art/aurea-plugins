// Ease and Wizz - independent AUREA panel implementation. Not affiliated with Ian Haigh.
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


function ewCode() {
  var type = emN("ewType",0), mode = emN("ewMode",0), over = (emN("ewOver",170)/100).toFixed(2);
  var names = ["back","bounce","elastic","expo","circ","sine","quad","cubic"];
  var fn = "function ease(t){var s=" + over + ";" +
    "if(t<=0)return 0;if(t>=1)return 1;" +
    "var kind=\"" + names[type] + "\";" +
    "if(kind===\"back\")return 1+(s+1)*Math.pow(t-1,3)+s*Math.pow(t-1,2);" +
    "if(kind===\"elastic\")return Math.pow(2,-10*t)*Math.sin((t*10-0.75)*(2*Math.PI/3))*s*0.6+1;" +
    "if(kind===\"bounce\"){var n=7.5625,d=2.75;if(t<1/d)return n*t*t;if(t<2/d)return n*(t-=1.5/d)*t+0.75;if(t<2.5/d)return n*(t-=2.25/d)*t+0.9375;return n*(t-=2.625/d)*t+0.984375;}" +
    "if(kind===\"expo\")return 1-Math.pow(2,-10*t);" +
    "if(kind===\"circ\")return Math.sqrt(1-Math.pow(t-1,2));" +
    "if(kind===\"sine\")return Math.sin(t*Math.PI/2);" +
    "if(kind===\"quad\")return 1-(1-t)*(1-t);" +
    "return 1-Math.pow(1-t,3);}";
  var wrap = mode === 0 ? "ease(t)" : mode === 1 ? "(1-ease(1-t))" : "(t<0.5?(1-ease(1-2*t))/2:(1+ease(2*t-1))/2)";
  return fn + "var t=0;if(numKeys>=2){var a=key(1),b=key(numKeys);t=clamp((time-a.time)/Math.max(0.001,b.time-a.time),0,1);" +
    "var e=" + wrap + ";if(value.length!==undefined){var out=[];for(var i=0;i<value.length;i++)out.push(a.value[i]+(b.value[i]-a.value[i])*e);out;}" +
    "else a.value+(b.value-a.value)*e;}else value;";
}
var ewApply = withUndo("Ease and Wizz Apply", function () {
  var c = emComp(), sel = emSel(c, true);
  var propName = ["position","scale","rotation","opacity"][emN("ewProp",0)], n = 0, warned = 0;
  sel.forEach(function (l) {
    var p = emProp(l, propName);
    if (p && emKeys(p) < 2) warned++;
    if (emExpr(p, ewCode())) n++;
  });
  emStatus("Easing expression on " + n + " " + propName + " properties." +
    (warned ? " " + warned + " layer(s) need 2+ keys on that property for the ease to run." : ""));
});
function ewEaseValue(t) {
  var type = emN("ewType",0), mode = emN("ewMode",0), s = emN("ewOver",170)/100;
  function out(x) {
    if (x <= 0) return 0; if (x >= 1) return 1;
    if (type === 0) return 1+(s+1)*Math.pow(x-1,3)+s*Math.pow(x-1,2);
    if (type === 1) { var n=7.5625,d=2.75; if(x<1/d)return n*x*x; if(x<2/d)return n*Math.pow(x-1.5/d,2)+0.75; if(x<2.5/d)return n*Math.pow(x-2.25/d,2)+0.9375; return n*Math.pow(x-2.625/d,2)+0.984375; }
    if (type === 2) return Math.pow(2,-10*x)*Math.sin((x*10-0.75)*(2*Math.PI/3))*s*0.6+1;
    if (type === 3) return 1-Math.pow(2,-10*x);
    if (type === 4) return Math.sqrt(1-Math.pow(x-1,2));
    if (type === 5) return Math.sin(x*Math.PI/2);
    if (type === 6) return 1-(1-x)*(1-x);
    return 1-Math.pow(1-x,3);
  }
  if (mode === 0) return out(t);
  if (mode === 1) return 1-out(1-t);
  return t < 0.5 ? (1-out(1-2*t))/2 : (1+out(2*t-1))/2;
}
var ewBake = withUndo("Ease and Wizz Bake", function () {
  var c = emComp(), sel = emSel(c, true), dur = emN("ewDur",1.2), t0 = c.time||0, steps = 24, n = 0;
  var propName = ["position","scale","rotation","opacity"][emN("ewProp",0)];
  sel.forEach(function (l) {
    var p = emProp(l, propName), ks = emKeyList(p);
    if (ks.length < 2) return;
    var a = ks[0], b = ks[ks.length-1];
    while (emKeys(p) > 0) p.removeKey(emKeys(p));
    for (var i=0;i<=steps;i++) {
      var t = i/steps, e = ewEaseValue(t), v;
      if (Array.isArray(a.v)) v = a.v.map(function (av,j) { return av + ((b.v[j]||0)-av)*e; });
      else v = a.v + (b.v-a.v)*e;
      p.setValueAtTime(a.t + (b.t-a.t)*t, v); n++;
    }
  });
  emStatus(n ? "Baked easing into " + n + " keys." : "Need 2+ keys on the chosen property to bake.");
});
var ewClear = withUndo("Ease and Wizz Clear", function () {
  var c = emComp(); emStatus("Cleared " + emClearExpr(emSel(c,true)) + " expressions.");
});

