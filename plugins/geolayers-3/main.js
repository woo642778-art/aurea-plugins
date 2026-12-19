// GEOLayers 3 (independent counterpart): builds an editable stylised
// map scene from user-entered coordinates. No network: no live tiles,
// geocoding or geospatial database. Layers are named GEO_* so they can
// be removed or restyled as a group.
function onOpen() {
  ui.setText("status", "GEOLayers 3 - enter coordinates, then Build Map Scene");
}

function parsePair(text) {
  var parts = String(text).split(",");
  if (parts.length < 2) return null;
  var lat = parseFloat(parts[0]);
  var lon = parseFloat(parts[1]);
  if (isNaN(lat) || isNaN(lon)) return null;
  return { lat: lat, lon: lon };
}

function project(lat, lon, centerLat, centerLon, zoom, comp) {
  // Equirectangular projection around the centre; zoom scales degrees.
  var scale = Math.pow(2, zoom) * 2.2;
  var x = comp.width * 0.5 + (lon - centerLon) * scale
        * Math.cos(centerLat * Math.PI / 180);
  var y = comp.height * 0.5 - (lat - centerLat) * scale;
  return [x, y];
}

function styleColors(style) {
  if (style === 1) return { base: "#141A22", road: "#2C3846", water: "#16324A",
                            park: "#1D3325", block: "#1C242F" };
  if (style === 2) return { base: "#2E4028", road: "#8A9478", water: "#1E4A5E",
                            park: "#3E5C33", block: "#46543C" };
  if (style === 3) return { base: "#10355E", road: "#7FB2E5", water: "#0A2748",
                            park: "#17497C", block: "#14406E" };
  if (style === 4) return { base: "#F4F4F2", road: "#C9C9C4", water: "#D8E2E8",
                            park: "#E2E8DC", block: "#EAEAE6" };
  if (style === 5) return { base: "#EFE3C8", road: "#C9B48A", water: "#A8C4BC",
                            park: "#CBD2A4", block: "#E6D8B4" };
  return { base: "#EEF0EA", road: "#FFFFFF", water: "#A9CCE3",
           park: "#C8E2B8", block: "#E2E4DC" };
}

function addSolid(comp, color, name, w, h, x, y) {
  var layer = comp.layers.addSolid(color, name, w, h);
  layer.position.setValue([x, y]);
  return layer;
}

function buildBase(comp, colors) {
  addSolid(comp, colors.base, "GEO_Base", comp.width, comp.height,
           comp.width * 0.5, comp.height * 0.5);
  var density = Math.round(ui.get("gridDensity"));
  var i;
  // City blocks + street grid (deterministic pseudo-random widths).
  for (i = 0; i < density; i++) {
    var fx = (i + 0.5) / Math.max(density, 1);
    var wobble = Math.sin(i * 12.9898) * 0.5 + 0.5;
    var roadW = 6 + wobble * 16;
    addSolid(comp, colors.road, "GEO_RoadV" + i, roadW, comp.height,
             fx * comp.width + (wobble - 0.5) * 60, comp.height * 0.5);
    var fy = (i + 0.5) / Math.max(density, 1);
    addSolid(comp, colors.road, "GEO_RoadH" + i, comp.width, roadW * 0.8,
             comp.width * 0.5, fy * comp.height + (0.5 - wobble) * 50);
  }
  if (ui.get("showWater")) {
    var river = addSolid(comp, colors.water, "GEO_Water",
                         comp.width * 1.3, comp.height * 0.16,
                         comp.width * 0.5, comp.height * 0.78);
    river.rotation.setValue(-7);
  }
  if (ui.get("showParks")) {
    for (i = 0; i < 5; i++) {
      var px = comp.width * (0.14 + 0.19 * i);
      var py = comp.height * (0.2 + 0.15 * ((i * 37) % 4));
      var park = comp.layers.addShape("roundedSquare");
      park.name = "GEO_Park" + i;
      park.position.setValue([px, py]);
      park.scale.setValue([140 + i * 26, 100 + i * 18]);
      park.fillColor.setValue(colors.park);
      park.opacity.setValue(90);
    }
  }
}

function buildRoute(comp, centerLat, centerLon, zoom) {
  var text = String(ui.get("routeText"));
  var chunks = text.split(";");
  var points = [];
  var i;
  for (i = 0; i < chunks.length; i++) {
    var pair = parsePair(chunks[i]);
    if (pair) points.push(project(pair.lat, pair.lon, centerLat, centerLon, zoom, comp));
  }
  if (points.length < 2) {
    ui.toast("GEOLayers: route needs at least two lat,lon points");
    return points;
  }
  var color = ui.get("routeColor");
  var width = ui.get("routeWidth");
  var duration = ui.get("routeDuration");
  var start = comp.time;
  var total = 0;
  var lengths = [];
  for (i = 1; i < points.length; i++) {
    var dx = points[i][0] - points[i - 1][0];
    var dy = points[i][1] - points[i - 1][1];
    var len = Math.sqrt(dx * dx + dy * dy);
    lengths.push(len);
    total += len;
  }
  var elapsed = 0;
  for (i = 1; i < points.length; i++) {
    var a = points[i - 1];
    var b = points[i];
    var segLen = lengths[i - 1];
    var seg = comp.layers.addShape("line");
    seg.name = "GEO_Route" + i;
    seg.position.setValue([(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5]);
    seg.scale.setValue([Math.max(segLen, 1), width]);
    seg.rotation.setValue(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI);
    seg.fillColor.setValue(color);
    // Draw-on: scale X grows from the segment start (anchor at left).
    seg.anchorPoint.setValue([-0.5, 0]);
    var t0 = start + duration * (total > 0 ? elapsed / total : 0);
    var t1 = start + duration * (total > 0 ? (elapsed + segLen) / total : 1);
    seg.scale.setValueAtTime(t0, [1, width]);
    seg.scale.setValueAtTime(Math.max(t1, t0 + 0.05), [Math.max(segLen, 1), width]);
    seg.opacity.setValueAtTime(t0, 0);
    seg.opacity.setValueAtTime(t0 + 0.05, 100);
    elapsed += segLen;
  }
  // Start / end dots.
  for (i = 0; i < 2; i++) {
    var p = i === 0 ? points[0] : points[points.length - 1];
    var dot = comp.layers.addShape("circle");
    dot.name = i === 0 ? "GEO_RouteStart" : "GEO_RouteEnd";
    dot.position.setValue(p);
    dot.scale.setValue([width * 2.4, width * 2.4]);
    dot.fillColor.setValue(color);
  }
  return points;
}

function buildMarkers(comp, centerLat, centerLon, zoom) {
  var lines = String(ui.get("markerText")).split("\n");
  var color = ui.get("markerColor");
  var size = ui.get("markerSize");
  var labelSize = ui.get("labelSize");
  var labelColor = ui.get("labelColor");
  var pop = ui.get("markerPop");
  var count = 0;
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    if (!line || line.length < 3) continue;
    var bar = line.indexOf("|");
    var name = bar >= 0 ? line.substring(0, bar) : "Marker " + (i + 1);
    var coordText = bar >= 0 ? line.substring(bar + 1) : line;
    var pair = parsePair(coordText);
    if (!pair) continue;
    var p = project(pair.lat, pair.lon, centerLat, centerLon, zoom, comp);
    var pin = comp.layers.addShape("circle");
    pin.name = "GEO_Pin_" + name;
    pin.position.setValue(p);
    pin.scale.setValue([size, size]);
    pin.fillColor.setValue(color);
    var core = comp.layers.addShape("circle");
    core.name = "GEO_PinCore_" + name;
    core.position.setValue(p);
    core.scale.setValue([size * 0.42, size * 0.42]);
    core.fillColor.setValue("#FFFFFF");
    var label = comp.layers.addText(name);
    label.name = "GEO_Label_" + name;
    label.position.setValue([p[0] + size * 0.75, p[1] - size * 0.2]);
    label.fontSize.setValue(labelSize);
    label.fillColor.setValue(labelColor);
    if (pop) {
      var t0 = comp.time + 0.35 * count;
      pin.scale.setValueAtTime(t0, [1, 1]);
      pin.scale.setValueAtTime(t0 + 0.32, [size * 1.25, size * 1.25]);
      pin.scale.setValueAtTime(t0 + 0.5, [size, size]);
      label.opacity.setValueAtTime(t0, 0);
      label.opacity.setValueAtTime(t0 + 0.4, 100);
    }
    count++;
  }
  return count;
}

function buildChrome(comp) {
  if (!ui.get("compass")) return;
  var needle = comp.layers.addShape("triangle");
  needle.name = "GEO_Compass";
  needle.position.setValue([comp.width - 70, 84]);
  needle.scale.setValue([34, 52]);
  needle.fillColor.setValue("#C0392B");
  var north = comp.layers.addText("N");
  north.name = "GEO_CompassN";
  north.position.setValue([comp.width - 82, 34]);
  north.fontSize.setValue(30);
  var bar = addSolid(comp, "#1C2733", "GEO_ScaleBar", 180, 8, 130, comp.height - 46);
  bar.opacity.setValue(85);
  var zoom = ui.get("zoom");
  var km = Math.pow(2, 14 - zoom);
  var scaleLabel = comp.layers.addText(km >= 1 ? Math.round(km) + " km"
                                               : Math.round(km * 1000) + " m");
  scaleLabel.name = "GEO_ScaleLabel";
  scaleLabel.position.setValue([52, comp.height - 84]);
  scaleLabel.fontSize.setValue(26);
}

function buildCamera(comp, points) {
  var mode = Math.round(ui.get("cameraMove"));
  if (mode === 0) return;
  var duration = ui.get("cameraDuration");
  var start = comp.time;
  var rig = comp.layers.addNull(mode === 3);
  rig.name = "GEO_CameraRig";
  rig.position.setValue([comp.width * 0.5, comp.height * 0.5]);
  if (mode === 1) {
    rig.scale.setValueAtTime(start, [100, 100]);
    rig.scale.setValueAtTime(start + duration, [165, 165]);
  } else if (mode === 2 && points.length >= 2) {
    rig.position.setValueAtTime(start, points[0]);
    rig.position.setValueAtTime(start + duration, points[points.length - 1]);
    rig.scale.setValue([130, 130]);
  } else if (mode === 3) {
    rig.rotation.setValueAtTime(start, -14);
    rig.rotation.setValueAtTime(start + duration, 14);
    rig.scale.setValueAtTime(start, [112, 112]);
    rig.scale.setValueAtTime(start + duration, [148, 148]);
  }
  // Parent the map layers to the rig so the move carries the scene.
  var layers = comp.allLayers;
  for (var i = 0; i < layers.length; i++) {
    var layer = layers[i];
    if (layer.name && layer.name.indexOf("GEO_") === 0
        && layer.name !== "GEO_CameraRig") {
      layer.parent = rig;
    }
  }
}

function buildMap() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Build Map");
  var colors = styleColors(Math.round(ui.get("style")));
  buildBase(comp, colors);
  var points = buildRoute(comp, ui.get("centerLat"), ui.get("centerLon"),
                          ui.get("zoom"));
  var markers = buildMarkers(comp, ui.get("centerLat"), ui.get("centerLon"),
                             ui.get("zoom"));
  buildChrome(comp);
  buildCamera(comp, points);
  app.endUndoGroup();
  ui.setText("status", "Built map scene: " + points.length
             + " route points, " + markers + " markers. Layers are GEO_*.");
  ui.toast("GEOLayers map scene built");
}

function buildRouteOnly() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Route");
  var points = buildRoute(comp, ui.get("centerLat"), ui.get("centerLon"),
                          ui.get("zoom"));
  var markers = buildMarkers(comp, ui.get("centerLat"), ui.get("centerLon"),
                             ui.get("zoom"));
  app.endUndoGroup();
  ui.setText("status", "Added route (" + points.length + " points) and "
             + markers + " markers.");
}

function clearGeo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Clear");
  var layers = comp.allLayers;
  var removed = 0;
  for (var i = layers.length - 1; i >= 0; i--) {
    var layer = layers[i];
    if (layer.name && layer.name.indexOf("GEO_") === 0) {
      layer.remove();
      removed++;
    }
  }
  app.endUndoGroup();
  ui.setText("status", "Removed " + removed + " GEOLayers layers.");
}
