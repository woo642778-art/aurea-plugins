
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
function seededRandom(seed) {
  var state = seed % 2147483647;
  if (state <= 0) state += 2147483646;
  return function () {
    state = state * 16807 % 2147483647;
    return (state - 1) / 2147483646;
  };
}
function beatTimes(comp) {
  var bpm = ui.get("bpm");
  var offset = ui.get("offset") + ui.get("offsetFrames") / Math.max(comp.frameRate || 25, 1);
  var sub = [1, 2, 3, 4, 8][ui.get("subdivision")];
  var swing = ui.get("swing") / 100;
  var countIn = Math.floor(ui.get("countInBars")) * Math.floor(ui.get("beatsPerBar"));
  var rand = ui.get("randomSeed") > 0 ? seededRandom(Math.floor(ui.get("randomSeed")))
                                      : Math.random;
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
      else if (mode === 4) keep = rand() < ui.get("randomAmount") / 100;
      if (index < countIn * sub) keep = false;
      var swung = t + (index % 2 === 1 ? swing * interval * 0.5 : 0);
      if (keep && swung >= 0) times.push(swung);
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
          var dir = ui.get("wiggleDirection");
          var dx = dir === 1 ? amp * 1.6 : dir === 2 ? -amp * 1.6 : 0;
          var dy = dir === 0 ? -amp * 1.6 : dir === 3 ? amp * 1.6 : 0;
          p.setValueAtTime(t, [cur[0] + dx, cur[1] + dy]);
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
  var easing = ui.get("wiggleEasing");
  if (easing > 0) {
    for (var ei = 0; ei < layers.length; ei++) {
      try {
        var props = ["scale", "position", "rotation", "opacity"];
        for (var pi = 0; pi < props.length; pi++) {
          var prop = layers[ei].property(props[pi]);
          if (prop && prop.setInterpolation) {
            prop.setInterpolation(easing === 1 ? "bezier" : "hold");
          }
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
      var targetName = ["rotation", "scale", "position", "opacity"][ui.get("repeatTarget")];
      var prop = layer.property(targetName);
      var base = prop.value;
      for (var i = 0; i < times.length; i++) {
        var delta = continuous ? i * amount * 0.9
                               : (i % 2 === 0 ? amount * 0.45 : -amount * 0.45);
        if (targetName === "scale") {
          prop.setValueAtTime(times[i], [100 + delta, 100 + delta]);
        } else if (targetName === "position") {
          prop.setValueAtTime(times[i], [base[0], base[1] - delta * 1.6]);
        } else if (targetName === "opacity") {
          prop.setValueAtTime(times[i], Math.max(0, Math.min(100, 100 - Math.abs(delta) * 1.4)));
        } else {
          prop.setValueAtTime(times[i], delta);
        }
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
function beatInfo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var times = beatTimes(comp);
  status(times.length + " beat(s) at " + ui.get("bpm") + " BPM in " +
         comp.duration.toFixed(2) + "s comp; first at " +
         (times.length ? times[0].toFixed(3) : "-") + "s, last at " +
         (times.length ? times[times.length - 1].toFixed(3) : "-") + "s.");
}
function copyMarkers() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var out = [];
  var markers = comp.markers;
  for (var i = 0; i < markers.length; i++) {
    out.push({ time: markers[i].time, name: markers[i].name,
               color: markers[i].color });
  }
  try {
    clipboard.setText(JSON.stringify(out));
    status("Copied " + out.length + " marker(s) to clipboard.");
  } catch (e) { ui.alert(JSON.stringify(out)); }
}
var pasteMarkers = withUndo("BeatEdit Paste Markers", pasteMarkersInner);
function pasteMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  try {
    var data = JSON.parse(clipboard.getText());
    var shift = ui.get("markerShift");
    var done = 0;
    for (var i = 0; i < data.length; i++) {
      try {
        comp.addMarker(data[i].time + shift, data[i].name || "Beat",
                       data[i].color || "red");
        done++;
      } catch (e) {}
    }
    status("Pasted " + done + " marker(s), shifted " + shift + "s.");
  } catch (e2) {
    status("Clipboard does not contain marker JSON (use Copy Markers).");
  }
}
var shiftMarkers = withUndo("BeatEdit Shift Markers", shiftMarkersInner);
function shiftMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var shift = ui.get("markerShift");
  var markers = [];
  var existing = comp.markers;
  for (var i = 0; i < existing.length; i++) {
    markers.push({ time: existing[i].time, name: existing[i].name,
                   color: existing[i].color });
  }
  var guard = 0;
  while (comp.markers.length > 0 && guard < 5000) {
    guard++;
    try { comp.removeMarker(comp.markers[0].time); } catch (e) { break; }
  }
  for (var j = 0; j < markers.length; j++) {
    try {
      comp.addMarker(Math.max(0, markers[j].time + shift), markers[j].name,
                     markers[j].color);
    } catch (e2) {}
  }
  status("Shifted " + markers.length + " marker(s) by " + shift + "s.");
}
var thinMarkers = withUndo("BeatEdit Thin Markers", thinMarkersInner);
function thinMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var keepEvery = Math.max(2, Math.floor(ui.get("thinEvery")));
  var markers = comp.markers;
  var remove = [];
  for (var i = 0; i < markers.length; i++) {
    if (i % keepEvery !== 0) remove.push(markers[i].time);
  }
  var removed = 0;
  for (var j = remove.length - 1; j >= 0; j--) {
    try { comp.removeMarker(remove[j]); removed++; } catch (e) {}
  }
  status("Removed " + removed + " marker(s); kept every " + keepEvery + "th.");
}
function selectEveryNth() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var n = Math.max(2, Math.floor(ui.get("thinEvery")));
  var layers = comp.layers;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      layers[i].selected = (i % n === 0);
      if (layers[i].selected) done++;
    } catch (e) {}
  }
  status("Selected every " + n + "th layer (" + done + " layer(s)).");
}
var staggerFrames = withUndo("BeatEdit Stagger Frames", staggerFramesInner);
function staggerFramesInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to stagger."); return; }
  var step = ui.get("staggerFrameCount") / Math.max(comp.frameRate || 25, 1);
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].inPoint = layers[i].inPoint + i * step; } catch (e) {}
  }
  status("Staggered " + layers.length + " layer(s) by " +
         ui.get("staggerFrameCount") + " frame(s) each.");
}
