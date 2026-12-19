
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
var tapTimes = [];
function status(msg) { ui.setText("status", msg); }
function onOpen() {
  status("Set BPM (or tap), then create markers or beat wiggle. " +
         "Automatic audio analysis is not exposed by the script API, " +
         "so beats come from BPM/offset or existing markers.");
}
function tapTempo() {
  var now = Date.now();
  if (tapTimes.length > 0 && now - tapTimes[tapTimes.length - 1] > 2500) tapTimes = [];
  tapTimes.push(now);
  if (tapTimes.length > 8) tapTimes.shift();
  if (tapTimes.length >= 2) {
    var span = tapTimes[tapTimes.length - 1] - tapTimes[0];
    var bpm = Math.round(60000 * (tapTimes.length - 1) / span);
    if (bpm >= 30 && bpm <= 300) {
      ui.set("bpm", bpm);
      status("Tap tempo: " + bpm + " BPM (" + tapTimes.length + " taps).");
      return;
    }
  }
  status("Tap again on the beat...");
}
function beatTimes(comp) {
  var bpm = ui.get("bpm");
  var offset = ui.get("offset");
  var sub = [1, 2, 3, 4][ui.get("subdivision")];
  var mode = ui.get("selection");
  var perBar = Math.floor(ui.get("beatsPerBar"));
  var interval = 60 / bpm / sub;
  var times = [];
  if (ui.get("useMarkers")) {
    var markers = comp.markers;
    for (var m = 0; m < markers.length; m++) {
      if (markers[m].beat || markers.length > 0) times.push(markers[m].time);
    }
    times.sort(function (a, b) { return a - b; });
  } else {
    var t = offset;
    var index = 0;
    while (t < comp.duration) {
      var keep = true;
      if (mode === 1) keep = index % 2 === 0;
      else if (mode === 2) keep = index % 4 === 0;
      else if (mode === 3) keep = (index % (perBar * sub)) === 0;
      else if (mode === 4) keep = Math.random() < ui.get("randomAmount") / 100;
      if (keep && t >= 0) times.push(t);
      t += interval;
      index++;
      if (index > 4000) break;
    }
  }
  return times;
}
var createMarkers = withUndo("BeatEdit Markers", createMarkersInner);
function createMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var times = beatTimes(comp);
  var name = ui.get("markerName") || "Beat";
  var colors = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink"];
  var color = colors[ui.get("markerColor")];
  for (var i = 0; i < times.length; i++) {
    try { comp.addMarker(times[i], name, color); } catch (e) {}
  }
  status("Created " + times.length + " beat marker(s).");
  ui.toast(times.length + " beat markers created");
}
var clearMarkers = withUndo("BeatEdit Clear Markers", clearMarkersInner);
function clearMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var name = ui.get("markerName") || "Beat";
  var removed = 0;
  var guard = 0;
  while (guard < 5000) {
    guard++;
    var markers = comp.markers;
    var found = -1;
    for (var i = 0; i < markers.length; i++) {
      if (markers[i].name === name || markers[i].beat) { found = markers[i].time; break; }
    }
    if (found < 0) break;
    try { comp.removeMarker(found); removed++; } catch (e) { break; }
  }
  status("Removed " + removed + " beat marker(s).");
}
function patternScale(index) {
  var pattern = ui.get("pattern");
  if (pattern === 1) return index % 2 === 0 ? 1 : 0.55;
  if (pattern === 2) return index % 4 === 0 ? 1.35 : 0.7;
  if (pattern === 3) return 0.5 + (index % 4) * 0.22;
  if (pattern === 4) return 1.2 - (index % 4) * 0.22;
  return 1;
}
var beatWiggle = withUndo("BeatEdit Wiggle", beatWiggleInner);
function beatWiggleInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to wiggle."); return; }
  var times = beatTimes(comp);
  var target = ui.get("wiggleTarget");
  var amount = ui.get("wiggleAmount");
  var decay = ui.get("wiggleDecay") / 100;
  var interval = times.length > 1 ? times[1] - times[0] : 0.5;
  for (var li = 0; li < layers.length; li++) {
    var layer = layers[li];
    for (var i = 0; i < times.length; i++) {
      var t = times[i];
      var amp = amount * patternScale(i);
      var settle = t + interval * (0.25 + decay * 0.7);
      try {
        if (target === 0 || target === 4) {
          var s = layer.property("scale");
          var base = 100;
          s.setValueAtTime(t, [base + amp, base + amp]);
          s.setValueAtTime(settle, [base, base]);
        }
        if (target === 1 || target === 4) {
          var p = layer.property("position");
          var cur = p.value;
          p.setValueAtTime(t, [cur[0], cur[1] - amp * 1.6]);
          p.setValueAtTime(settle, [cur[0], cur[1]]);
        }
        if (target === 2 || target === 4) {
          var r = layer.property("rotation");
          r.setValueAtTime(t, (i % 2 === 0 ? 1 : -1) * amp * 0.35);
          r.setValueAtTime(settle, 0);
        }
        if (target === 3 || target === 4) {
          var o = layer.property("opacity");
          o.setValueAtTime(t, Math.max(0, 100 - amp * 1.4));
          o.setValueAtTime(settle, 100);
        }
      } catch (e) {}
    }
  }
  status("Beat wiggle: " + times.length + " beats on " + layers.length + " layer(s).");
}
var repeatAnimation = withUndo("BeatEdit Repeat", repeatAnimationInner);
function repeatAnimationInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers first."); return; }
  var times = beatTimes(comp);
  var continuous = ui.get("repeatMode") === 1;
  var amount = ui.get("wiggleAmount");
  for (var li = 0; li < layers.length; li++) {
    var layer = layers[li];
    try {
      var rot = layer.property("rotation");
      for (var i = 0; i < times.length; i++) {
        var value = continuous ? i * amount * 0.9 : (i % 2 === 0 ? amount * 0.45 : -amount * 0.45);
        rot.setValueAtTime(times[i], value);
      }
    } catch (e) {}
  }
  status("Repeated animation over " + times.length + " beats" +
         (continuous ? " (continuous)" : "") + ".");
}
var staggerLayers = withUndo("BeatEdit Stagger", staggerLayersInner);
function staggerLayersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to stagger."); return; }
  var bpm = ui.get("bpm");
  var step = 60 / bpm * ui.get("staggerBeats");
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].inPoint = layers[i].inPoint + i * step; } catch (e) {}
  }
  status("Staggered " + layers.length + " layer(s) by " + step.toFixed(3) + "s each.");
}
