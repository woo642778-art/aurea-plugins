// BRAW Studio - independent AUREA panel implementation.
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
