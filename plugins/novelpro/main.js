
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
function onOpen() {
  ui.setText("status", "Set EXP / GRAIN / FLICKER, select layers, press LAUNCH.");
}
var launchNovel = withUndo("NovelPro Launch", launchNovelInner);
function launchNovelInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) {
    ui.alert("Select at least one layer first.");
    return;
  }
  var exp = ui.get("exp");
  var grain = ui.get("grain");
  var flicker = ui.get("flicker");
  var preset = ui.get("preset");
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      var fx = layers[i].addEffect("plugin.community.jagnetics.novelpro");
      try { fx.property("exposure").setValue(exp); } catch (e1) {}
      try { fx.property("novelGrain").setValue(grain); } catch (e2) {}
      try { fx.property("flickerAmount").setValue(flicker); } catch (e3) {}
      done++;
    } catch (e) {}
  }
  ui.setText("status", "NovelPro applied to " + done + " layer(s), preset " + preset + ".");
  ui.toast("NovelPro launched on " + done + " layer(s)");
}
