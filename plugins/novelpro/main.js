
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
  var presets = [
    { contrast: 112, halftoneAmount: 30, inkEdges: 32, saturation: 85 },
    { contrast: 150, halftoneAmount: 75, inkEdges: 80, saturation: 8 },
    { contrast: 112, halftoneAmount: 55, inkEdges: 30, saturation: 35 },
    { contrast: 145, halftoneAmount: 35, inkEdges: 40, saturation: 150 },
    { contrast: 135, halftoneAmount: 20, inkEdges: 25, saturation: 70 }
  ];
  var look = presets[preset] || presets[0];
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      var fx = layers[i].addEffect("plugin.community.jagnetics.novelpro");
      try { fx.property("exposure").setValue(exp); } catch (e1) {}
      try { fx.property("novelGrain").setValue(grain); } catch (e2) {}
      try { fx.property("flickerAmount").setValue(flicker); } catch (e3) {}
      try { fx.property("contrast").setValue(ui.get("contrast") + look.contrast - 128); } catch (e4) {}
      try { fx.property("halftoneAmount").setValue(ui.get("halftone")); } catch (e5) {}
      try { fx.property("inkEdges").setValue(ui.get("ink")); } catch (e6) {}
      try { fx.property("colorSeparation").setValue(ui.get("separation")); } catch (e7) {}
      try { fx.property("scanlineAmount").setValue(ui.get("scanlines")); } catch (e8) {}
      try { fx.property("duotoneAmount").setValue(ui.get("duotone")); } catch (e9) {}
      try { fx.property("paperTexture").setValue(ui.get("paper")); } catch (e10) {}
      try { fx.property("glitchAmount").setValue(ui.get("glitch")); } catch (e11) {}
      try { fx.property("bloomAmount").setValue(ui.get("bloom")); } catch (e12) {}
      try { fx.property("saturation").setValue(look.saturation); } catch (e13) {}
      try { fx.property("amount").setValue(ui.get("amount")); } catch (e14) {}
      done++;
    } catch (e) {}
  }
  ui.setText("status", "NovelPro applied to " + done + " layer(s), preset " + preset + ".");
  ui.toast("NovelPro launched on " + done + " layer(s)");
}
var launchAllNovel = withUndo("NovelPro Launch All", launchAllNovelInner);
function launchAllNovelInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.layers;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].selected = true; } catch (e) {}
  }
  launchNovelInner();
  ui.setText("status", "NovelPro launched on all layers in the comp.");
}
function novelInfo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var n = comp.selectedLayers ? comp.selectedLayers.length : 0;
  ui.setText("status", comp.name + ": " + n + " layer(s) selected. " +
             "EXP/GRAIN/FLICKER plus the look sliders are applied on LAUNCH; " +
             "duration and resolution follow the comp automatically.");
}
