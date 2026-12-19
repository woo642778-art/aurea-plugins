// Mocha Pro - independent AUREA panel implementation.
// Not affiliated with Boris FX.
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
