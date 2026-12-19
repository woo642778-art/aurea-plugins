
// Color Control - independent AUREA panel. Not affiliated with Adobe.
// Purpose: an expression control value other layers can reference. AUREA
// panels cannot register a pseudo-effect on a layer, so the value lives on
// a named control null (plus a readable label); Link writes expressions on
// selected layers that read the control, like an AE expression control.
var AE_CFG = {"type": "color", "defName": "Color", "title": "Color Control", "help": "Color is shown on the label and stored as luminance/scale proxies; copy the snippet for color expressions."};
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } catch (err) {
      try { ui.alert(String(err && err.message ? err.message : err)); } catch (e2) {}
    } finally { try { app.endUndoGroup(); } catch (e3) {} }
  };
}
function aeComp() {
  var c = app.project && app.project.activeItem;
  if (!c) throw new Error("Open a composition first.");
  return c;
}
function aeAll(c) {
  if (c.allLayers) return c.allLayers.slice();
  if (c.layers && c.layers.toArray) return c.layers.toArray();
  var out = []; for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
  return out;
}
function aeSel(c, need) {
  var s = (c.selectedLayers || []).slice();
  if (need && !s.length) throw new Error("Select at least one layer first.");
  return s;
}
function aeStatus(m) { try { ui.setText("status", m); } catch (e) {} }
function aeG(id, d) {
  try { var v = ui.get(id); return (v === null || v === undefined) ? d : v; }
  catch (e) { return d; }
}
function aeN(id, d) { var v = Number(aeG(id, d)); return isFinite(v) ? v : d; }
function aeClamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
function aeProps(l) {
  var names = ["position", "scale", "rotation", "opacity", "anchorPoint"], out = [];
  for (var i = 0; i < names.length; i++) {
    var p = null;
    try { p = l[names[i]] || (l.property ? l.property(names[i]) : null); } catch (e) { p = null; }
    if (p && p.setValueAtTime) out.push([names[i], p]);
  }
  return out;
}
function aeProp(l, name) {
  var ps = aeProps(l);
  for (var i = 0; i < ps.length; i++) if (ps[i][0] === name) return ps[i][1];
  return null;
}
function aeVal(p, t) { try { return (t === undefined) ? p.value : p.valueAtTime(t); } catch (e) { return null; } }
function aeVec(v, d) {
  if (Array.isArray(v)) return [Number(v[0]) || 0, Number(v[1]) || 0, Number(v[2]) || 0];
  if (typeof v === "number") return [v, v, v];
  return d || [0, 0, 0];
}
function aeSetPos(l, x, y) {
  var p = aeProp(l, "position");
  if (p) { try { p.setValue([x, y]); } catch (e) {} }
}
function aeName() {
  var n = String(aeG("ctlName", AE_CFG.defName) || AE_CFG.defName);
  return n.length ? n : AE_CFG.defName;
}
function aeCtrlName() { return aeName() + " CTRL"; }
function aeFindCtrl(c) {
  var all = aeAll(c);
  for (var i = 0; i < all.length; i++) if (all[i].name === aeCtrlName()) return all[i];
  return null;
}
function aeHexRgb(hex) {
  var h = String(hex || "#000000").split("#").join("");
  if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
  return [parseInt(h.substring(0, 2), 16) / 255,
          parseInt(h.substring(2, 4), 16) / 255,
          parseInt(h.substring(4, 6), 16) / 255];
}
function aeValueText() {
  var t = AE_CFG.type;
  if (t === "slider") {
    var dec = [0, 1, 2, 3][aeClamp(Math.round(aeN("ctlDecimals", 1)), 0, 3)];
    var pw = Math.pow(10, dec);
    return String(Math.round(aeN("ctlValue", 0) * pw) / pw) + String(aeG("ctlUnit", "") || "");
  }
  if (t === "angle") return String(Math.round(aeN("ctlValue", 0))) + " deg";
  if (t === "checkbox") return aeG("ctlCheck", true) ? "ON" : "OFF";
  if (t === "color") return String(aeG("ctlColor", "#FFCC00")) + " -> " +
    ["Fill", "Stroke", "Solid", "Glow"][aeClamp(Math.round(aeN("ctlTarget", 0)), 0, 3)] +
    " " + Math.round(aeN("ctlMix", 100)) + "%";
  if (t === "point") return Math.round(aeN("ctlX", 50)) + "%, " + Math.round(aeN("ctlY", 50)) + "%" +
    (aeG("ctlRelative", false) ? " (relative)" : "");
  if (t === "point3d") return Math.round(aeN("ctlX", 0)) + ", " + Math.round(aeN("ctlY", 0)) + ", " + Math.round(aeN("ctlZ", 0));
  if (t === "dropdown") {
    var opts = aeOptions(); var i = aeClamp(Math.round(aeN("ctlIndex", 0)), 0, opts.length - 1);
    return (aeG("ctlOneBased", true) ? (i + 1) : i) + ": " + opts[i];
  }
  if (t === "layer") return String(aeG("ctlLayerName", "(none)") || "(none)");
  return "";
}
function aeOptions() {
  var raw = String(aeG("ctlOptions", "Option 1, Option 2, Option 3") || "");
  var parts = raw.split(","), out = [];
  for (var i = 0; i < parts.length; i++) {
    var s = parts[i]; while (s.length && s.charAt(0) === " ") s = s.substring(1); while (s.length && s.charAt(s.length - 1) === " ") s = s.substring(0, s.length - 1);
    if (s.length) out.push(s);
  }
  return out.length ? out : ["Option 1"];
}
function aeApplyToCtrl(c, ctrl) {
  var t = AE_CFG.type;
  var op = aeProp(ctrl, "opacity"), sc = aeProp(ctrl, "scale"),
      rot = aeProp(ctrl, "rotation");
  if (t === "slider") {
    var v = aeN("ctlValue", 0);
    if (aeG("ctlClamp", false)) v = aeClamp(v, aeN("ctlMin", 0), aeN("ctlMax", 100));
    if (sc) { try { sc.setValue([v, v]); } catch (e) {} }
    if (op) { try { op.setValue(aeClamp(v, 0, 100)); } catch (e2) {} }
  } else if (t === "angle") {
    var a = aeN("ctlValue", 0) + aeN("ctlTurns", 0) * 360; if (Math.round(aeN("ctlDirection", 0)) === 1) a = -a;
    if (aeG("ctlWrap", false)) a = ((a % 360) + 360) % 360;
    if (rot) { try { rot.setValue(a); } catch (e3) {} }
    if (sc) { try { sc.setValue([a, a]); } catch (e4) {} }
  } else if (t === "checkbox") {
    var on = !!aeG("ctlCheck", true);
    if (aeG("ctlInvert", false)) on = !on;
    var cv = on ? aeN("ctlOnValue", 100) : aeN("ctlOffValue", 0);
    if (op) { try { op.setValue(aeClamp(cv, 0, 100)); } catch (e5) {} }
    if (sc) { try { sc.setValue([cv, cv]); } catch (e6) {} }
  } else if (t === "color") {
    var rgb = aeHexRgb(aeG("ctlColor", "#FFCC00"));
    var lum = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) * 100;
    var mixAmt = aeN("ctlMix", 100) / 100;
    if (op) { try { op.setValue(aeClamp(lum * mixAmt, 0, 100)); } catch (e7) {} }
    if (sc) { try { sc.setValue([rgb[0] * 100, rgb[1] * 100]); } catch (e8) {} }
    try { ctrl.fillColor = aeG("ctlColor", "#FFCC00"); } catch (e9) {}
  } else if (t === "point") {
    aeSetPos(ctrl, c.width * aeN("ctlX", 50) / 100, c.height * aeN("ctlY", 50) / 100);
  } else if (t === "point3d") {
    aeSetPos(ctrl, c.width / 2 + aeN("ctlX", 0), c.height / 2 + aeN("ctlY", 0));
    var zs = 100 + aeN("ctlZ", 0) * aeN("ctlZScale", 0.1);
    if (sc) { try { sc.setValue([zs, zs]); } catch (e10) {} }
  } else if (t === "dropdown") {
    var opts = aeOptions();
    var idx = aeClamp(Math.round(aeN("ctlIndex", 0)), 0, opts.length - 1);
    if (sc) { try { sc.setValue([idx + 1, idx + 1]); } catch (e11) {} }
    if (op) { try { op.setValue((idx + 1) / opts.length * 100); } catch (e12) {} }
  } else if (t === "layer") {
    var target = String(aeG("ctlLayerName", "") || "");
    var all = aeAll(c);
    for (var i = 0; i < all.length; i++) {
      if (all[i].name === target && all[i] !== ctrl) {
        var pp = aeVec(aeVal(aeProp(all[i], "position") || {}), [c.width / 2, c.height / 2]);
        aeSetPos(ctrl, pp[0], pp[1]);
        if (aeG("ctlParent", false)) { try { ctrl.parent = all[i]; } catch (e13) {} }
        if (Math.round(aeN("ctlFollow", 0)) === 1 && rot) {
          var lr = aeProp(all[i], "rotation");
          if (lr) { try { rot.setValue(Number(aeVal(lr)) || 0); } catch (e15) {} }
        }
      }
    }
  }
  var labelName = aeCtrlName() + " label";
  var all2 = aeAll(c);
  for (var j = 0; j < all2.length; j++) {
    if (all2[j].name === labelName) {
      try {
        var v2 = all2[j].sourceText.value;
        if (v2 && typeof v2 === "object") {
          var d = JSON.parse(JSON.stringify(v2));
          d.text = aeName() + ": " + aeValueText();
          all2[j].sourceText.setValue(d);
        } else all2[j].sourceText.setValue(aeName() + ": " + aeValueText());
      } catch (e14) {}
    }
  }
}
function aeExprFor(propName) {
  var ctrl = "thisComp.layer(\"" + aeCtrlName() + "\")";
  var mult = aeN("linkMult", 1), off = aeN("linkOffset", 0);
  var t = AE_CFG.type, src;
  if (t === "angle") src = ctrl + ".transform.rotation";
  else if (t === "point" || t === "point3d" || t === "layer")
    src = ctrl + ".transform.position";
  else src = ctrl + ".transform.scale[0]";
  if (propName === "position") {
    if (t === "point" || t === "point3d" || t === "layer")
      return "var p = " + src + "; [p[0] * " + mult + " + " + off + ", p[1] * " + mult + " + " + off + "]";
    return "var v = " + src + " * " + mult + " + " + off + "; [value[0], value[1] + v]";
  }
  if (propName === "scale") {
    if (t === "point" || t === "point3d")
      return "var p = " + src + "; [p[0] / thisComp.width * 100 * " + mult + ", p[1] / thisComp.height * 100 * " + mult + "]";
    return "var v = " + src + " * " + mult + " + " + off + "; [v, v]";
  }
  if (t === "point" || t === "point3d" || t === "layer")
    return src + "[0] / thisComp.width * 100 * " + mult + " + " + off;
  return src + " * " + mult + " + " + off;
}
var aeCreate = withUndo("Expression Control Create", function () {
  var c = aeComp();
  var ctrl = aeFindCtrl(c);
  if (!ctrl) {
    ctrl = c.layers.addNull(false);
    ctrl.name = aeCtrlName();
    aeSetPos(ctrl, c.width / 2, c.height * 0.15);
    var label = c.layers.addText(aeName() + ": " + aeValueText());
    label.name = aeCtrlName() + " label";
    try { label.fontSize = 28; } catch (e) {}
    try { label.fillColor = "#FFCC00"; } catch (e2) {}
    aeSetPos(label, c.width / 2, c.height * 0.15 - 44);
    try { label.parent = ctrl; } catch (e3) {}
  }
  aeApplyToCtrl(c, ctrl);
  aeStatus(AE_CFG.title + " '" + aeName() + "' = " + aeValueText() +
    " on null '" + aeCtrlName() + "'. Select layers and tap Link, or copy the expression snippet.");
});
var aeSet = withUndo("Expression Control Set", function () {
  var c = aeComp(); var ctrl = aeFindCtrl(c);
  if (!ctrl) throw new Error("Create the control first.");
  aeApplyToCtrl(c, ctrl);
  aeStatus(aeName() + " set to " + aeValueText() + ". Linked layers follow via their expressions.");
});
var aeLink = withUndo("Expression Control Link", function () {
  var c = aeComp(); var ctrl = aeFindCtrl(c);
  if (!ctrl) throw new Error("Create the control first.");
  var propName = ["opacity", "rotation", "scale", "position"][aeClamp(Math.round(aeN("linkProp", 0)), 0, 3)];
  var code = aeExprFor(propName), n = 0;
  aeSel(c, true).forEach(function (l) {
    if (l === ctrl) return;
    var p = aeProp(l, propName);
    if (p) { try { p.expression = code; p.expressionEnabled = true; n++; } catch (e) {} }
  });
  aeStatus("Linked " + propName + " of " + n + " layer(s) to '" + aeName() + "': " + code);
});
var aeUnlink = withUndo("Expression Control Unlink", function () {
  var c = aeComp(), n = 0;
  aeSel(c, true).forEach(function (l) {
    aeProps(l).forEach(function (pair) {
      try { if (pair[1].expression) { pair[1].expression = ""; n++; } } catch (e) {}
    });
  });
  aeStatus("Cleared " + n + " linked expression(s) on the selection.");
});
var aeKey = withUndo("Expression Control Keyframe", function () {
  var c = aeComp(); var ctrl = aeFindCtrl(c);
  if (!ctrl) throw new Error("Create the control first.");
  aeApplyToCtrl(c, ctrl);
  var t = c.time || 0, n = 0;
  aeProps(ctrl).forEach(function (pair) {
    try { pair[1].setValueAtTime(t, aeVal(pair[1])); n++; } catch (e) {}
  });
  aeStatus("Keyframed '" + aeName() + "' (" + aeValueText() + ") at " +
    Math.round(t * 100) / 100 + "s on " + n + " control properties. Move the playhead, change the value, key again to animate.");
});
var aeCopy = withUndo("Expression Control Copy", function () {
  var propName = ["opacity", "rotation", "scale", "position"][aeClamp(Math.round(aeN("linkProp", 0)), 0, 3)];
  var code = aeExprFor(propName);
  var ok = false;
  try { clipboard.writeText(code); ok = true; } catch (e) {}
  aeStatus((ok ? "Copied expression: " : "Expression: ") + code);
});
var aePickLayer = withUndo("Expression Control Pick Layer", function () {
  var c = aeComp(); var sel = aeSel(c, true);
  aeStatus("Picked layer '" + sel[0].name + "'. Type that name into Layer Name, then Create/Set. (Panel fields cannot be set programmatically.)");
  try { clipboard.writeText(sel[0].name); } catch (e) {}
});
var aeReport = withUndo("Expression Control Report", function () {
  var c = aeComp(); var ctrl = aeFindCtrl(c);
  var linked = 0;
  aeAll(c).forEach(function (l) {
    aeProps(l).forEach(function (pair) {
      try { if (pair[1].expression && String(pair[1].expression).indexOf(aeCtrlName()) >= 0) linked++; } catch (e) {}
    });
  });
  aeStatus(ctrl ? ("Control '" + aeCtrlName() + "' exists, value " + aeValueText() +
    ", " + linked + " linked propertie(s) in comp '" + c.name + "'.")
    : "No control '" + aeCtrlName() + "' yet. Tap Create Control.");
});
var aeReset = withUndo("Expression Control Reset", function () {
  var c = aeComp(); var ctrl = aeFindCtrl(c);
  if (!ctrl) throw new Error("Create the control first.");
  var op = aeProp(ctrl, "opacity"), sc = aeProp(ctrl, "scale"), rot = aeProp(ctrl, "rotation");
  if (op) { try { op.setValue(100); } catch (e) {} }
  if (sc) { try { sc.setValue([100, 100]); } catch (e2) {} }
  if (rot) { try { rot.setValue(0); } catch (e3) {} }
  aeSetPos(ctrl, c.width / 2, c.height * 0.15);
  aeStatus("Control '" + aeName() + "' reset to neutral transform values.");
});
var aeInfo = withUndo("Expression Control Info", function () {
  var c = aeComp();
  aeStatus(c.name + " " + c.width + "x" + c.height + " @ " +
    Math.round(c.frameRate || 30) + "fps, " + aeAll(c).length + " layers, " +
    aeSel(c).length + " selected. " + AE_CFG.help);
});
