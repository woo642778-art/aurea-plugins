// GEOLayers 3 (independent counterpart): builds an editable stylised
// map scene from user-entered coordinates. No network: no live tiles,
// geocoding or geospatial database. Layers are named GEO_* so they can
// be removed or restyled as a group. Sections mirror the original
// panel: Mapcomp / Search / Features / Styling / Route / Labels /
// Data / Camera.
function onOpen() {
  ui.setText("status", "GEOLayers 3 - set mapcomp, then Build Map Scene");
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
                            park: "#1D3325", block: "#1C242F",
                            building: "#232E3C", border: "#4A5A70" };
  if (style === 2) return { base: "#2E4028", road: "#8A9478", water: "#1E4A5E",
                            park: "#3E5C33", block: "#46543C",
                            building: "#5A6B4E", border: "#9AA88A" };
  if (style === 3) return { base: "#10355E", road: "#7FB2E5", water: "#0A2748",
                            park: "#17497C", block: "#14406E",
                            building: "#1D4E82", border: "#A9CCE3" };
  if (style === 4) return { base: "#F4F4F2", road: "#C9C9C4", water: "#D8E2E8",
                            park: "#E2E8DC", block: "#EAEAE6",
                            building: "#DCDCD6", border: "#9A9A94" };
  if (style === 5) return { base: "#EFE3C8", road: "#C9B48A", water: "#A8C4BC",
                            park: "#CBD2A4", block: "#E6D8B4",
                            building: "#DCC9A0", border: "#A68B5B" };
  if (style === 6) return { base: "#FFFFFF", road: "#FFFFFF", water: "#000000",
                            park: "#FFFFFF", block: "#FFFFFF",
                            building: "#FFFFFF", border: "#000000" };
  if (style === 7) return { base: "#CFC4AE", road: "#E8E0CC", water: "#9DB8C4",
                            park: "#B4BE9A", block: "#BCAE92",
                            building: "#A99B7E", border: "#7A6E54" };
  return { base: "#EEF0EA", road: "#FFFFFF", water: "#A9CCE3",
           park: "#C8E2B8", block: "#E2E4DC",
           building: "#D8D2C4", border: "#8A94A6" };
}

function activeColors() {
  var colors = styleColors(Math.round(ui.get("style")));
  if (ui.get("styleFromComp")) {
    colors.base = ui.get("landColor");
    colors.water = ui.get("waterColor");
    colors.road = ui.get("roadColor");
    colors.building = ui.get("buildingColor");
    colors.border = ui.get("borderColor");
    colors.park = ui.get("parkColor");
  }
  if (ui.get("watermask")) {
    colors.base = "#FFFFFF"; colors.road = "#FFFFFF";
    colors.park = "#FFFFFF"; colors.building = "#FFFFFF";
    colors.water = "#000000";
  }
  return colors;
}

function addSolid(comp, color, name, w, h, x, y) {
  var layer = comp.layers.addSolid(color, name, w, h);
  layer.position.setValue([x, y]);
  return layer;
}

function qualityFactor() {
  var q = Math.round(ui.get("finalizeQuality"));
  return [0.5, 1, 1.6, 2.4][q] || 1;
}

function buildBase(comp, colors) {
  addSolid(comp, colors.base, "GEO_Base", comp.width, comp.height,
           comp.width * 0.5, comp.height * 0.5);
  var hill = ui.get("hillshade");
  if (hill > 0) {
    var shade = addSolid(comp, "#6B6250", "GEO_Hillshade",
                         comp.width, comp.height,
                         comp.width * 0.5, comp.height * 0.5);
    shade.opacity.setValue(Math.min(hill * 0.45, 45));
    shade.rotation.setValue(-18);
  }
  var density = Math.round(ui.get("gridDensity") * qualityFactor());
  var lineW = Math.max(ui.get("lineWidth"), 1);
  var i;
  if (ui.get("featStreets")) {
    for (i = 0; i < density; i++) {
      var fx = (i + 0.5) / Math.max(density, 1);
      var wobble = Math.sin(i * 12.9898) * 0.5 + 0.5;
      var roadW = lineW + wobble * 16;
      addSolid(comp, colors.road, "GEO_RoadV" + i, roadW, comp.height,
               fx * comp.width + (wobble - 0.5) * 60, comp.height * 0.5);
      var fy = (i + 0.5) / Math.max(density, 1);
      addSolid(comp, colors.road, "GEO_RoadH" + i, comp.width, roadW * 0.8,
               comp.width * 0.5, fy * comp.height + (0.5 - wobble) * 50);
    }
  }
  if (ui.get("featRegions") || ui.get("showParks")) {
    for (i = 0; i < 5; i++) {
      var px = comp.width * (0.14 + 0.19 * i);
      var py = comp.height * (0.2 + 0.15 * ((i * 37) % 4));
      var park = comp.layers.addShape("roundedSquare");
      park.name = (ui.get("featRegions") ? "GEO_Region" : "GEO_Park") + i;
      park.position.setValue([px, py]);
      park.scale.setValue([140 + i * 26, 100 + i * 18]);
      park.fillColor.setValue(colors.park);
      park.opacity.setValue(90);
    }
  }
  if (ui.get("featLakes") && ui.get("showWater")) {
    var lake = comp.layers.addShape("circle");
    lake.name = "GEO_Lake";
    lake.position.setValue([comp.width * 0.78, comp.height * 0.3]);
    lake.scale.setValue([comp.width * 0.2, comp.height * 0.14]);
    lake.fillColor.setValue(colors.water);
  }
  if (ui.get("featRivers") && ui.get("showWater")) {
    var river = addSolid(comp, colors.water, "GEO_River",
                         comp.width * 1.3, comp.height * 0.16,
                         comp.width * 0.5, comp.height * 0.78);
    river.rotation.setValue(-7);
  }
  if (ui.get("featBuildings")) {
    var count = Math.round(ui.get("buildingCount") * qualityFactor());
    var extrude = ui.get("extrudeBuildings");
    for (i = 0; i < count; i++) {
      var bx = comp.width * (0.06 + 0.88 * ((Math.sin(i * 78.233) * 0.5) + 0.5));
      var by = comp.height * (0.08 + 0.84 * ((Math.cos(i * 39.425) * 0.5) + 0.5));
      var bw = 26 + ((i * 37) % 54);
      var bh = 20 + ((i * 53) % 44);
      if (extrude > 0) {
        var shadow = addSolid(comp, colors.border, "GEO_BuildingSide" + i,
                              bw, bh, bx + extrude * 0.45, by - extrude * 0.45);
        shadow.opacity.setValue(55);
      }
      addSolid(comp, colors.building, "GEO_Building" + i, bw, bh, bx, by);
    }
  }
  if (ui.get("featBorders")) {
    var bw2 = Math.max(lineW * 1.6, 2);
    addSolid(comp, colors.border, "GEO_BorderTop", comp.width, bw2,
             comp.width * 0.5, comp.height * 0.06);
    addSolid(comp, colors.border, "GEO_BorderBottom", comp.width, bw2,
             comp.width * 0.5, comp.height * 0.94);
    addSolid(comp, colors.border, "GEO_BorderLeft", bw2, comp.height,
             comp.width * 0.05, comp.height * 0.5);
    addSolid(comp, colors.border, "GEO_BorderRight", bw2, comp.height,
             comp.width * 0.95, comp.height * 0.5);
  }
  if (ui.get("featPlaces")) {
    for (i = 0; i < 6; i++) {
      var dot = comp.layers.addShape("circle");
      dot.name = "GEO_Place" + i;
      dot.position.setValue([comp.width * (0.15 + 0.14 * i),
                             comp.height * (0.25 + 0.11 * ((i * 29) % 5))]);
      dot.scale.setValue([14, 14]);
      dot.fillColor.setValue(colors.border);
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
    seg.anchorPoint.setValue([-0.5, 0]);
    var t0 = start + duration * (total > 0 ? elapsed / total : 0);
    var t1 = start + duration * (total > 0 ? (elapsed + segLen) / total : 1);
    seg.scale.setValueAtTime(t0, [1, width]);
    seg.scale.setValueAtTime(Math.max(t1, t0 + 0.05), [Math.max(segLen, 1), width]);
    seg.opacity.setValueAtTime(t0, 0);
    seg.opacity.setValueAtTime(t0 + 0.05, 100);
    if (ui.get("routeArrows")) {
      var arrow = comp.layers.addShape("triangle");
      arrow.name = "GEO_RouteArrow" + i;
      arrow.position.setValue(b);
      arrow.scale.setValue([width * 2.2, width * 2.2]);
      arrow.rotation.setValue(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI + 90);
      arrow.fillColor.setValue(color);
      arrow.opacity.setValueAtTime(t0, 0);
      arrow.opacity.setValueAtTime(Math.max(t1, t0 + 0.05), 100);
    }
    elapsed += segLen;
  }
  for (i = 0; i < 2; i++) {
    var p = i === 0 ? points[0] : points[points.length - 1];
    var dot = comp.layers.addShape("circle");
    dot.name = i === 0 ? "GEO_RouteStart" : "GEO_RouteEnd";
    dot.position.setValue(p);
    dot.scale.setValue([width * 2.4, width * 2.4]);
    dot.fillColor.setValue(color);
  }
  var routeLabel = String(ui.get("routeLabel"));
  if (routeLabel.length > 0) {
    var mid = points[Math.floor(points.length / 2)];
    var lab = comp.layers.addText(routeLabel);
    lab.name = "GEO_RouteLabel";
    lab.position.setValue([mid[0] + 18, mid[1] - 18]);
    lab.fontSize.setValue(ui.get("labelSize"));
    lab.fillColor.setValue(ui.get("labelColor"));
  }
  return points;
}

function labelText(name, index) {
  var template = Math.round(ui.get("labelTemplate"));
  var lang = Math.round(ui.get("labelLanguage"));
  var suffix = ["", "", " (KO)", " (JA)", " (DE)", " (FR)", " (ES)"][lang] || "";
  if (template === 4) return (index + 1) + ". " + name + suffix;
  return name + suffix;
}

function addMarker(comp, name, p, index, sizeScale) {
  var color = ui.get("markerColor");
  var size = ui.get("markerSize") * (sizeScale || 1);
  var template = Math.round(ui.get("labelTemplate"));
  var shapeName = template === 3 ? "triangle" : "circle";
  var pin = comp.layers.addShape(shapeName);
  pin.name = "GEO_Pin_" + name;
  pin.position.setValue(p);
  pin.scale.setValue([size, size]);
  pin.fillColor.setValue(color);
  if (template === 0 || template === 4) {
    var core = comp.layers.addShape("circle");
    core.name = "GEO_PinCore_" + name;
    core.position.setValue(p);
    core.scale.setValue([size * 0.42, size * 0.42]);
    core.fillColor.setValue("#FFFFFF");
  }
  var lx = p[0] + size * 0.75 + ui.get("labelOffsetX");
  var ly = p[1] - size * 0.2 + ui.get("labelOffsetY");
  if (template === 2) {
    var plate = comp.layers.addShape("roundedSquare");
    plate.name = "GEO_LabelPlate_" + name;
    plate.position.setValue([lx + name.length * ui.get("labelSize") * 0.28, ly]);
    plate.scale.setValue([name.length * ui.get("labelSize") * 0.62 + 24,
                          ui.get("labelSize") * 1.5]);
    plate.fillColor.setValue("#FFFFFF");
    plate.opacity.setValue(88);
  }
  var label = comp.layers.addText(labelText(name, index));
  label.name = "GEO_Label_" + name;
  label.position.setValue([lx, ly]);
  label.fontSize.setValue(ui.get("labelSize"));
  label.fillColor.setValue(ui.get("labelColor"));
  label.rotation.setValue(ui.get("labelBearingOffset")
    + (ui.get("rotateWithMap") ? ui.get("bearing") : 0));
  if (ui.get("markerPop")) {
    var t0 = comp.time + 0.35 * index;
    pin.scale.setValueAtTime(t0, [1, 1]);
    pin.scale.setValueAtTime(t0 + 0.32, [size * 1.25, size * 1.25]);
    pin.scale.setValueAtTime(t0 + 0.5, [size, size]);
    label.opacity.setValueAtTime(t0, 0);
    label.opacity.setValueAtTime(t0 + 0.4, 100);
  }
  return pin;
}

function buildMarkers(comp, centerLat, centerLon, zoom) {
  var lines = String(ui.get("markerText")).split("\n");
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
    addMarker(comp, name, p, count, 1);
    count++;
  }
  if (ui.get("autoLabels")) {
    var autoNames = ["District A", "District B", "Old Town", "Harbor",
                     "University", "Airport Rd"];
    for (var j = 0; j < autoNames.length; j++) {
      var ap = [comp.width * (0.16 + 0.13 * j),
                comp.height * (0.3 + 0.09 * ((j * 31) % 5))];
      var lab = comp.layers.addText(labelText(autoNames[j], j));
      lab.name = "GEO_AutoLabel_" + autoNames[j];
      lab.position.setValue(ap);
      lab.fontSize.setValue(Math.max(ui.get("labelSize") * 0.7, 10));
      lab.fillColor.setValue(ui.get("labelColor"));
      lab.opacity.setValue(80);
    }
  }
  return count;
}

function buildChrome(comp) {
  if (ui.get("compass")) {
    var needle = comp.layers.addShape("triangle");
    needle.name = "GEO_Compass";
    needle.position.setValue([comp.width - 70, 84]);
    needle.scale.setValue([34, 52]);
    needle.fillColor.setValue("#C0392B");
    needle.rotation.setValue(ui.get("bearing"));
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
  if (ui.get("attribution")) {
    var attr = comp.layers.addText(String(ui.get("attributionText")));
    attr.name = "GEO_Attribution";
    attr.position.setValue([comp.width - 430, comp.height - 28]);
    attr.fontSize.setValue(20);
    attr.opacity.setValue(75);
  }
  var title = comp.layers.addText(String(ui.get("mapcompName")));
  title.name = "GEO_MapcompTitle";
  title.position.setValue([48, 52]);
  title.fontSize.setValue(30);
  title.opacity.setValue(85);
}

function buildCamera(comp, points) {
  var mode = Math.round(ui.get("cameraMove"));
  var bearing = ui.get("bearing");
  var pitch = ui.get("pitch");
  if (mode === 0 && bearing === 0 && pitch === 0) return null;
  var duration = ui.get("cameraDuration");
  var start = comp.time;
  var rig = comp.layers.addNull(mode === 3 || ui.get("rotateWithMap"));
  rig.name = "GEO_CameraRig";
  rig.position.setValue([comp.width * 0.5, comp.height * 0.5]);
  var pitchScaleY = 100 - pitch * 0.55;
  if (mode === 1) {
    rig.scale.setValueAtTime(start, [100, pitchScaleY]);
    rig.scale.setValueAtTime(start + duration, [165, pitchScaleY * 1.65]);
  } else if (mode === 2 && points.length >= 2) {
    rig.position.setValueAtTime(start, points[0]);
    rig.position.setValueAtTime(start + duration, points[points.length - 1]);
    rig.scale.setValue([130, pitchScaleY * 1.3]);
  } else if (mode === 3) {
    rig.rotation.setValueAtTime(start, bearing - 14);
    rig.rotation.setValueAtTime(start + duration, bearing + 14);
    rig.scale.setValueAtTime(start, [112, pitchScaleY * 1.12]);
    rig.scale.setValueAtTime(start + duration, [148, pitchScaleY * 1.48]);
  } else if (mode === 4) {
    var z0 = Math.pow(2, ui.get("zoom") - ui.get("zoom")) * 100;
    var z1 = Math.pow(2, ui.get("zoomEnd") - ui.get("zoom")) * 100;
    rig.scale.setValueAtTime(start, [z0, pitchScaleY]);
    rig.scale.setValueAtTime(start + duration,
                             [Math.min(z1, 400), pitchScaleY * Math.min(z1, 400) / 100]);
  } else if (mode === 5) {
    rig.rotation.setValueAtTime(start, bearing - 30);
    rig.rotation.setValueAtTime(start + duration, bearing + 30);
    rig.scale.setValue([120, pitchScaleY * 1.2]);
  } else {
    rig.rotation.setValue(bearing);
    rig.scale.setValue([100, pitchScaleY]);
  }
  if (ui.get("linkView") || ui.get("snapMarkers") || ui.get("scaleWithMap")) {
    var layers = comp.allLayers;
    for (var i = 0; i < layers.length; i++) {
      var layer = layers[i];
      if (layer.name && layer.name.indexOf("GEO_") === 0
          && layer.name !== "GEO_CameraRig") {
        if (ui.get("linkView")
            || (ui.get("snapMarkers")
                && (layer.name.indexOf("GEO_Pin") === 0
                    || layer.name.indexOf("GEO_Label") === 0))
            || (ui.get("scaleWithMap")
                && layer.name.indexOf("GEO_Label") === 0)) {
          layer.parent = rig;
        }
      }
    }
  }
  return rig;
}

function buildMap() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Build Map");
  var colors = activeColors();
  buildBase(comp, colors);
  var points = buildRoute(comp, ui.get("centerLat"), ui.get("centerLon"),
                          ui.get("zoom"));
  var markers = buildMarkers(comp, ui.get("centerLat"), ui.get("centerLon"),
                             ui.get("zoom"));
  buildChrome(comp);
  buildCamera(comp, points);
  app.endUndoGroup();
  ui.setText("status", "Built " + ui.get("mapcompName") + ": "
             + points.length + " route points, " + markers
             + " markers. Layers are GEO_*.");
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

function finalizeMap() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Finalize");
  var colors = activeColors();
  buildBase(comp, colors);
  buildChrome(comp);
  app.endUndoGroup();
  var q = ["Draft", "Medium", "High", "Ultra"][Math.round(ui.get("finalizeQuality"))];
  ui.setText("status", "Finalized " + ui.get("mapcompName") + " at " + q
             + " quality (generated features, no tiles downloaded).");
  ui.toast("GEOLayers finalize done");
}

function searchPlace() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var text = String(ui.get("searchText"));
  var pair = parsePair(text);
  if (!pair) {
    ui.alert("GEOLayers 3 Search",
             "No geocoding without network: enter lat,lon (e.g. 52.5214, 13.3841).");
    ui.setText("status", "Search needs lat,lon - no live geocoding.");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Search");
  var p = project(pair.lat, pair.lon, ui.get("centerLat"),
                  ui.get("centerLon"), ui.get("zoom"), comp);
  if (ui.get("searchMarker")) {
    addMarker(comp, text, p, 0, 1.15);
  }
  app.endUndoGroup();
  ui.setText("status", "Search result at " + pair.lat + ", " + pair.lon
             + " -> comp " + Math.round(p[0]) + ", " + Math.round(p[1]) + ".");
}

function importCsv() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var lines = String(ui.get("csvText")).split("\n");
  var count = 0;
  app.beginUndoGroup("GEOLayers 3 Import Dataset");
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    if (!line || line.length < 5) continue;
    var sep = line.indexOf("\t") >= 0 ? "\t" : ",";
    var cells = line.split(sep);
    if (cells.length < 3) continue;
    var lat = parseFloat(cells[1]);
    var lon = parseFloat(cells[2]);
    if (isNaN(lat) || isNaN(lon)) continue;
    var value = cells.length > 3 ? parseFloat(cells[3]) : 50;
    if (isNaN(value)) value = 50;
    var scale = 0.5 + (value / 100) * (ui.get("dataScale") / 100);
    var p = project(lat, lon, ui.get("centerLat"), ui.get("centerLon"),
                    ui.get("zoom"), comp);
    addMarker(comp, String(cells[0]), p, count, Math.max(scale, 0.2));
    count++;
  }
  app.endUndoGroup();
  ui.setText("status", "Imported " + count + " dataset markers (CSV/TSV).");
  if (count === 0) ui.toast("GEOLayers: no valid name,lat,lon rows found");
}

function featureLayers(comp) {
  var out = [];
  var layers = comp.allLayers;
  for (var i = 0; i < layers.length; i++) {
    var n = layers[i].name || "";
    if (n.indexOf("GEO_Building") === 0 || n.indexOf("GEO_Road") === 0
        || n.indexOf("GEO_Border") === 0 || n.indexOf("GEO_Region") === 0
        || n.indexOf("GEO_Place") === 0 || n === "GEO_Lake"
        || n === "GEO_River") {
      out.push(layers[i]);
    }
  }
  return out;
}

function mergeFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  if (feats.length === 0) {
    ui.toast("GEOLayers: build a map first, no feature layers to merge");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Merge Features");
  for (var i = 0; i < feats.length; i++) {
    feats[i].name = "GEO_Merged_" + feats[i].name.substring(4);
    feats[i].opacity.setValue(100);
  }
  app.endUndoGroup();
  ui.setText("status", "Merged " + feats.length
             + " feature layers into GEO_Merged_* group.");
}

function subtractFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  if (feats.length === 0) {
    ui.toast("GEOLayers: build a map first, no feature layers to subtract");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Subtract Features");
  for (var i = 0; i < feats.length; i++) {
    feats[i].name = "GEO_Subtract_" + feats[i].name.substring(4);
    feats[i].opacity.setValue(35);
  }
  app.endUndoGroup();
  ui.setText("status", "Subtract-marked " + feats.length
             + " feature layers (GEO_Subtract_*, 35% opacity).");
}

function exportFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  var names = [];
  for (var i = 0; i < feats.length && i < 12; i++) names.push(feats[i].name);
  ui.setText("status", "Export summary: " + feats.length
             + " feature layers in " + ui.get("mapcompName") + ": "
             + names.join(", ") + (feats.length > 12 ? ", ..." : ""));
  ui.toast("GEOLayers: " + feats.length + " feature layers");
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
