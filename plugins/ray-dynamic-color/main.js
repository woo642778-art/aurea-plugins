
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
var palette = ["#FF5533", "#FFB020", "#FFE93B", "#3BD16F", "#1FA8C9", "#2B5CFF",
               "#7A3BFF", "#FF3BA7", "#FFFFFF", "#B8BDC7", "#4A4F5A", "#14161C"];
function status(msg) { ui.setText("status", msg); }
function refreshList() {
  var items = [];
  for (var i = 0; i < palette.length; i++) items.push((i + 1) + "  " + palette[i]);
  ui.setItems("paletteList", items);
  for (var j = 0; j < 12; j++) ui.set("swatch" + j, palette[j]);
}
function onOpen() {
  var saved = storage.get("palette");
  if (saved) {
    var parts = saved.split(",");
    if (parts.length === 12) palette = parts;
  }
  refreshList();
  status("Pick a swatch, select layers, Apply. Extract pulls colours from the scene.");
}
function savePalette() {
  storage.set("palette", palette.join(","));
  status("Palette saved.");
}
function loadPalette() {
  var saved = storage.get("palette");
  if (!saved) { status("No saved palette yet."); return; }
  var parts = saved.split(",");
  if (parts.length === 12) { palette = parts; refreshList(); status("Palette loaded."); }
}
function swatchChanged() {
  for (var j = 0; j < 12; j++) palette[j] = ui.get("swatch" + j);
  refreshList();
}
var applySwatch = withUndo("Ray Dynamic Color Apply", applySwatchInner);
function applySwatchInner() {
  swatchChanged();
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to colour."); return; }
  var idx = Math.floor(ui.get("activeSwatch")) - 1;
  if (idx < 0) idx = 0;
  if (idx > 11) idx = 11;
  var hex = palette[idx];
  var link = ui.get("linkMode") === 1;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      layers[i].fillColor = hex;
      done++;
      if (link) {
        try {
          var prop = layers[i].property("fillColor");
          if (prop) prop.expression = "thisComp.layer(\"" + layers[i].name + "\").fillColor";
        } catch (e2) {}
      }
    } catch (e) {}
  }
  status("Applied " + hex + " to " + done + " layer(s)" + (link ? " (linked)" : "") + ".");
}
function extractColours() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) layers = comp.layers;
  var found = [];
  for (var i = 0; i < layers.length && found.length < 12; i++) {
    try {
      var hex = layers[i].fillColor;
      if (hex && found.indexOf(hex) < 0) found.push(hex);
    } catch (e) {}
  }
  if (found.length === 0) { status("No layer colours found to extract."); return; }
  for (var j = 0; j < found.length; j++) palette[j] = found[j];
  refreshList();
  status("Extracted " + found.length + " colour(s) from the scene.");
}
function hexToHsv(hex) {
  var r = parseInt(hex.substring(1, 3), 16) / 255;
  var g = parseInt(hex.substring(3, 5), 16) / 255;
  var b = parseInt(hex.substring(5, 7), 16) / 255;
  var mx = Math.max(r, Math.max(g, b));
  var mn = Math.min(r, Math.min(g, b));
  var d = mx - mn;
  var h = 0;
  if (d > 0.0001) {
    if (mx === r) h = ((g - b) / d) % 6;
    else if (mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, mx === 0 ? 0 : d / mx, mx];
}
function hsvToHex(h, s, v) {
  h = ((h % 360) + 360) % 360;
  var c = v * s;
  var x = c * (1 - Math.abs((h / 60) % 2 - 1));
  var m = v - c;
  var r = 0, g = 0, b = 0;
  if (h < 60) { r = c; g = x; }
  else if (h < 120) { r = x; g = c; }
  else if (h < 180) { g = c; b = x; }
  else if (h < 240) { g = x; b = c; }
  else if (h < 300) { r = x; b = c; }
  else { r = c; b = x; }
  function part(n) {
    var t = Math.round((n + m) * 255).toString(16);
    return t.length < 2 ? "0" + t : t;
  }
  return ("#" + part(r) + part(g) + part(b)).toUpperCase();
}
function generateHarmony() {
  var base = ui.get("baseColor");
  var hsv = hexToHsv(base);
  var mode = ui.get("harmony");
  var offsets = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330];
  if (mode === 1) offsets = [0, 180, 20, 200, 40, 220, 160, 340, 60, 240, 120, 300];
  else if (mode === 2) offsets = [0, 120, 240, 30, 150, 270, 60, 180, 300, 90, 210, 330];
  else if (mode === 3) offsets = [0, 150, 210, 20, 170, 230, 40, 190, 250, 60, 210, 270];
  else if (mode === 4) offsets = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  for (var i = 0; i < 12; i++) {
    var sat = mode === 4 ? hsv[1] * (0.25 + i * 0.065) : hsv[1];
    var val = mode === 4 ? 0.25 + i * 0.065 : hsv[2] * (0.72 + (i % 4) * 0.1);
    if (sat > 1) sat = 1;
    if (val > 1) val = 1;
    palette[i] = hsvToHex(hsv[0] + offsets[i], sat, val);
  }
  refreshList();
  status("Harmony generated from " + base + ".");
}
function randomizePalette() {
  var seedHue = Math.random() * 360;
  for (var i = 0; i < 12; i++) {
    palette[i] = hsvToHex(seedHue + i * 30 + Math.random() * 24,
                          0.45 + Math.random() * 0.5,
                          0.45 + Math.random() * 0.55);
  }
  refreshList();
  status("Random palette generated.");
}
function cyclePalette() {
  var first = palette[0];
  for (var i = 0; i < 11; i++) palette[i] = palette[i + 1];
  palette[11] = first;
  refreshList();
  status("Palette cycled.");
}
function swapSwatches() {
  var a = Math.floor(ui.get("activeSwatch")) - 1;
  var b = Math.floor(ui.get("swapWith")) - 1;
  if (a < 0) a = 0;
  if (b < 0) b = 0;
  var tmp = palette[a];
  palette[a] = palette[b];
  palette[b] = tmp;
  refreshList();
  status("Swapped swatches " + (a + 1) + " and " + (b + 1) + ".");
}
function exportPalette() {
  var json = JSON.stringify({ name: "Ray Dynamic Color palette", colors: palette });
  try {
    clipboard.setText(json);
    status("Palette JSON copied to clipboard (ASE-style colour list).");
  } catch (e) {
    ui.alert(json);
  }
}
function importPalette() {
  try {
    var text = clipboard.getText();
    var data = JSON.parse(text);
    var colors = data.colors || data;
    if (colors && colors.length > 0) {
      for (var i = 0; i < 12 && i < colors.length; i++) palette[i] = colors[i];
      refreshList();
      status("Imported " + Math.min(colors.length, 12) + " colour(s).");
      return;
    }
  } catch (e) {}
  status("Clipboard does not contain a palette JSON.");
}
