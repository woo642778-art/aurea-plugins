
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
function status(msg) { ui.setText("status", msg); }
function guideName() {
  var tree = (ui.get("treeName") || "").replace(/^\s+|\s+$/g, "");
  return (ui.get("prefix") || "Universal Audio") +
         (tree ? " [" + tree + "]" : "");
}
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
  if (excluded && ui.get("exclusionMode") === 0) {
    status("Comp excluded by keyword: " + excluded);
    return;
  }
  if (excluded) status("Warning: comp matches exclusion keyword: " + excluded);
  var source = findSource(comp);
  if (!source) { ui.alert("Select an audio layer (or add one) first."); return; }
  removeGuides(comp);
  var offset = ui.get("offset");
  var stretch = ui.get("stretch") * ui.get("timeRemap") / 100;
  var guide = null;
  try {
    guide = source.duplicate();
  } catch (e) {
    guide = null;
  }
  if (!guide) { status("Could not duplicate the audio layer in this comp."); return; }
  try { guide.name = guideName() + " - " + source.name; } catch (e2) {}
  var startAt = ui.get("startAtCompStart") ? Math.max(0, offset)
                                           : Math.max(0, source.inPoint + offset);
  try { guide.inPoint = startAt; } catch (e3) {}
  try { guide.stretch = stretch; } catch (e4) {}
  try { guide.opacity = ui.get("guideOpacity"); } catch (e5) {}
  try { guide.locked = !!ui.get("lockGuide"); } catch (e6) {}
  try { guide.label = ui.get("guideLabel"); } catch (e7) {}
  if (ui.get("copyMarkers")) {
    var markers = comp.markers;
    var markerOffset = offset + ui.get("markerOffset");
    for (var i = 0; i < markers.length; i++) {
      try {
        comp.addMarker(markers[i].time + markerOffset, markers[i].name,
                       markers[i].color);
      } catch (e7) {}
    }
  }
  if (ui.get("visualReference")) {
    try {
      var colors = ["#2B5CFF", "#FF5533", "#3BD16F", "#FFB020", "#FF3BA7"];
      var solid = comp.addSolid(colors[ui.get("visualColor")],
                                guideName() + " Visual",
                                comp.width, Math.floor(ui.get("visualHeight")));
      solid.opacity = ui.get("visualOpacity");
      solid.inPoint = Math.max(0, offset);
      try {
        var posY = ui.get("visualPosition") === 0 ? ui.get("visualHeight") / 2
                 : ui.get("visualPosition") === 1 ? comp.height / 2
                 : comp.height - ui.get("visualHeight") / 2;
        solid.property("position").setValue([comp.width / 2, posY]);
      } catch (e9) {}
    } catch (e8) {}
  }
  status("Universalized '" + source.name + "' (offset " + offset +
         "s, stretch " + stretch + "%" +
         (ui.get("singleComp") ? ", single-comp mode" : ", tree mode") + ").");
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
function checkAlignment() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var source = findSource(comp);
  var guide = null;
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    if (layers[i].name.indexOf(guideName()) === 0 &&
        layers[i].name.indexOf("Visual") < 0) { guide = layers[i]; break; }
  }
  if (!source) { status("No source audio layer found."); return; }
  if (!guide) { status("No guide yet - press Universalize first."); return; }
  var drift = guide.inPoint - source.inPoint - ui.get("offset");
  status("Source in " + source.inPoint.toFixed(3) + "s, guide in " +
         guide.inPoint.toFixed(3) + "s, drift vs offset " +
         drift.toFixed(3) + "s" +
         (Math.abs(drift) < 0.001 ? " (aligned)." : " (press Refresh)."));
}
function offsetFromSelected() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) {
    ui.alert("Select the layer whose in-point defines the offset.");
    return;
  }
  var source = findSource(comp);
  var base = source ? source.inPoint : 0;
  var value = layers[0].inPoint - base;
  ui.set("offset", Math.max(-30, Math.min(30, value)));
  status("Offset set to " + value.toFixed(3) + "s from '" +
         layers[0].name + "'.");
}
var removeVisual = withUndo("Universal Audio Remove Visual", removeVisualInner);
function removeVisualInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var removed = 0;
  var guard = 0;
  while (guard < 200) {
    guard++;
    var layers = comp.layers;
    var found = null;
    for (var i = 0; i < layers.length; i++) {
      if (layers[i].name === guideName() + " Visual") { found = layers[i]; break; }
    }
    if (!found) break;
    try { found.remove(); removed++; } catch (e) { break; }
  }
  status("Removed " + removed + " visual reference layer(s).");
}
function listGuides() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var names = [];
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    if (layers[i].name.indexOf(ui.get("prefix") || "Universal Audio") === 0) {
      names.push(layers[i].name + "  (in " + layers[i].inPoint.toFixed(2) + "s)");
    }
  }
  ui.setItems("audioList", names.length ? names : ["(no guides)"]);
  status(names.length + " guide/visual layer(s) across all trees.");
}
