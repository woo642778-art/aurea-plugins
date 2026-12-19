
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
function status(msg) { ui.setText("status", msg); }
function guideName() { return ui.get("prefix") || "Universal Audio"; }
function onOpen() {
  status("Select your audio layer, then Universalize. The script API " +
         "reaches the active comp, so the guide is created and kept " +
         "aligned here; nested-comp traversal is not exposed.");
}
function isExcluded(comp) {
  var words = (ui.get("exclusions") || "").split(",");
  for (var i = 0; i < words.length; i++) {
    var w = words[i].replace(/^\s+|\s+$/g, "");
    if (w.length > 0 && comp.name.indexOf(w) >= 0) return w;
  }
  return "";
}
function findSource(comp) {
  var selected = comp.selectedLayers;
  var i;
  if (selected) {
    for (i = 0; i < selected.length; i++) {
      try {
        if (selected[i].name.indexOf(guideName()) !== 0) return selected[i];
      } catch (e) {}
    }
  }
  var layers = comp.layers;
  for (i = 0; i < layers.length; i++) {
    try {
      if (layers[i].type === "audio" &&
          layers[i].name.indexOf(guideName()) !== 0) return layers[i];
    } catch (e2) {}
  }
  return null;
}
function removeGuides(comp) {
  var removed = 0;
  var guard = 0;
  while (guard < 500) {
    guard++;
    var layers = comp.layers;
    var found = null;
    for (var i = 0; i < layers.length; i++) {
      if (layers[i].name.indexOf(guideName()) === 0) { found = layers[i]; break; }
    }
    if (!found) break;
    try { found.remove(); removed++; } catch (e) { break; }
  }
  return removed;
}
var universalize = withUndo("Universal Audio", universalizeInner);
function universalizeInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var excluded = isExcluded(comp);
  if (excluded) { status("Comp excluded by keyword: " + excluded); return; }
  var source = findSource(comp);
  if (!source) { ui.alert("Select an audio layer (or add one) first."); return; }
  removeGuides(comp);
  var offset = ui.get("offset");
  var stretch = ui.get("stretch");
  var guide = null;
  try {
    guide = source.duplicate();
  } catch (e) {
    guide = null;
  }
  if (!guide) { status("Could not duplicate the audio layer in this comp."); return; }
  try { guide.name = guideName() + " - " + source.name; } catch (e2) {}
  try { guide.inPoint = Math.max(0, source.inPoint + offset); } catch (e3) {}
  try { guide.stretch = stretch; } catch (e4) {}
  try { guide.opacity = ui.get("guideOpacity"); } catch (e5) {}
  try { guide.locked = true; } catch (e6) {}
  if (ui.get("copyMarkers")) {
    var markers = comp.markers;
    for (var i = 0; i < markers.length; i++) {
      try {
        comp.addMarker(markers[i].time + offset, markers[i].name, markers[i].color);
      } catch (e7) {}
    }
  }
  if (ui.get("visualReference")) {
    try {
      var solid = comp.addSolid("#2B5CFF", guideName() + " Visual",
                                comp.width, 36);
      solid.opacity = 35;
      solid.inPoint = Math.max(0, offset);
    } catch (e8) {}
  }
  status("Universalized '" + source.name + "' (offset " + offset +
         "s, stretch " + stretch + "%).");
  ui.toast("Universal Audio guide created");
}
function refreshGuide() { universalize(); }
var removeGuide = withUndo("Universal Audio Remove", removeGuideInner);
function removeGuideInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var removed = removeGuides(comp);
  status("Removed " + removed + " Universal Audio guide layer(s).");
}
function viewSource() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var source = findSource(comp);
  if (!source) { status("No source audio layer found in this comp."); return; }
  try { source.selected = true; } catch (e) {}
  status("Source: " + source.name + " (in " + source.inPoint.toFixed(2) + "s).");
}
function listAudio() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var names = [];
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    try {
      if (layers[i].type === "audio" || layers[i].name.indexOf(guideName()) === 0) {
        names.push(layers[i].name);
      }
    } catch (e) {}
  }
  ui.setItems("audioList", names.length ? names : ["(no audio layers)"]);
  status(names.length + " audio/guide layer(s) in this comp.");
}
