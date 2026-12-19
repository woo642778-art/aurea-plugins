// Project Sorter - independent AUREA panel implementation.
// Not affiliated with Leyero.
// ---- shared panel library (scripts_a batch) ----
function saComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function saAll(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= c.numLayers; i++) out.push(c.layer(i));
    return out;
}
function saSel(c) { return c.selectedLayers || []; }
function saNeedSel(c) {
    var s = saSel(c);
    if (!s.length) throw new Error("Select at least one layer first.");
    return s;
}
function saGuard(name, fn) {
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
function saStatus(id, msg) { try { ui.setText(id, msg); } catch (e) {} }
function saToast(msg) { try { ui.toast(msg); } catch (e) {} }
function saGet(key, dflt) {
    try { var v = storage.get(key); return (v === null || v === undefined) ? dflt : v; }
    catch (e) { return dflt; }
}
function saSet(key, v) { try { storage.set(key, v); } catch (e) {} }
function saHex(hex) {
    var h = String(hex || "#000000").replace("#", "");
    if (h.length === 3) h = h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
    return [parseInt(h.substring(0,2),16)/255, parseInt(h.substring(2,4),16)/255,
            parseInt(h.substring(4,6),16)/255];
}
function saPad(n, w) { var s = String(n); while (s.length < w) s = "0" + s; return s; }
function saTrim(layer, tIn, tOut) {
    layer.inPoint = tIn;
    layer.outPoint = Math.max(tOut, tIn + 0.001);
}
function saPlaceAbove(layer, ref) {
    try { layer.moveTo(Math.max(1, ref.index)); } catch (e) {}
}
function saSelectOnly(c, layer) {
    var all = saAll(c);
    for (var i = 0; i < all.length; i++) {
        try { all[i].selected = (all[i] === layer); } catch (e) {}
    }
}
function saEffects(layer) {
    var out = [], e = layer.effects;
    if (!e) return out;
    var n = (e.length !== undefined) ? e.length : (e.numProperties || 0);
    for (var i = 0; i <= n; i++) {
        var x = null;
        try { x = e[i]; } catch (err) { x = null; }
        if (x && out.indexOf(x) < 0) out.push(x);
    }
    return out;
}
function saAddFx(layer, key) {
    try { return layer.addEffect(key); } catch (e) { return null; }
}
function saSetFx(fx, id, v) {
    if (!fx) return false;
    try { fx.property(id).setValue(v); return true; } catch (e) { return false; }
}
function saProps(layer) {
    return [["Position", layer.position], ["Scale", layer.scale],
            ["Rotation", layer.rotation], ["Opacity", layer.opacity],
            ["Anchor Point", layer.anchorPoint]];
}
function saDateParts() {
    var d = new Date();
    return {y: d.getFullYear(), mo: saPad(d.getMonth()+1,2), da: saPad(d.getDate(),2),
            h: saPad(d.getHours(),2), mi: saPad(d.getMinutes(),2)};
}
function saTokens(tpl, c, extra) {
    var d = saDateParts(), out = String(tpl || "");
    var map = {"$comp": c ? c.name : "Comp", "$prj": (app.project && app.project.name) || "Project",
        "$fps": c ? String(Math.round(c.frameRate)) : "30",
        "$res": c ? (c.width + "x" + c.height) : "1920x1080",
        "$date": d.y + "-" + d.mo + "-" + d.da, "$YYYY": String(d.y),
        "$MM": d.mo, "$DD": d.da, "$hh": d.h, "$mm": d.mi, "$app": "AUREA"};
    if (extra) { for (var k in extra) map[k] = extra[k]; }
    var keys = Object.keys(map).sort(function(a,b){ return b.length - a.length; });
    for (var i = 0; i < keys.length; i++) out = out.split(keys[i]).join(map[keys[i]]);
    return out;
}
function saSnapshot(c, imageId, maxSize) {
    var frame = c.renderFrame({maxSize: maxSize || 640});
    try { ui.setImage(imageId, frame); } catch (e) {}
    return frame;
}
function saAvgColor(frame) {
    try {
        var a = frame.average();
        function h(v) { return saPad(Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16), 2); }
        return "#" + h(a[0]) + h(a[1]) + h(a[2]);
    } catch (e) { return ""; }
}
function saAdjustment(c, name) {
    var l = c.layers.addSolid([1,1,1], name || "Adjustment", c.width, c.height);
    try { l.adjustment = true; } catch (e) {}
    try { l.blendMode = "adjustment"; } catch (e) {}
    return l;
}
function saCenter(c, layer) {
    try { layer.position.setValue([c.width/2, c.height/2]); } catch (e) {}
}

var SORTER_PREFIX = {text:"TXT_", shape:"SHP_", video:"VID_", image:"IMG_",
    audio:"AUD_", null:"NUL_", camera:"CAM_", light:"LGT_", adjustment:"ADJ_",
    group:"GRP_", model3d:"3D_", particles:"PRT_"};
function sorterLayers() {
    var c = saComp();
    return ui.get("sorterScope") === 1 ? saNeedSel(c) : saAll(c);
}
function sorterRefresh() {
    try {
        var c = saComp(), all = saAll(c), items = [];
        var q = String(ui.get("sorterSearch") || "").toLowerCase();
        for (var i = 0; i < all.length; i++) {
            var l = all[i];
            if (q && l.name.toLowerCase().indexOf(q) < 0 && String(l.type).indexOf(q) < 0) continue;
            items.push({id: String(i), label: l.name,
                        detail: l.type + "  " + l.inPoint.toFixed(2) + "-" + l.outPoint.toFixed(2) + "s"});
        }
        try { ui.setItems("sorterList", items); } catch (e) {}
        saStatus("sorterStatus", items.length + " layer(s) in " + c.name + ".");
    } catch (e) { saStatus("sorterStatus", String(e.message || e)); }
}
function sorterSearchChanged() { sorterRefresh(); }
function sorterPicked(id) {
    var c = saComp(), l = saAll(c)[Number(id)];
    if (l) { saSelectOnly(c, l); saStatus("sorterStatus", "Selected " + l.name + " (" + l.type + ")."); }
}
function sorterSort() {
    saGuard("Project Sorter Sort", function(){
        var c = saComp(), layers = sorterLayers().slice(), mode = ui.get("sorterBy");
        var typeOrder = ["camera","light","null","adjustment","text","shape","video","image","audio"];
        layers.sort(function(a, b) {
            if (mode === 0) return typeOrder.indexOf(a.type) - typeOrder.indexOf(b.type);
            if (mode === 1) return a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1;
            if (mode === 2) return b.name.toLowerCase() < a.name.toLowerCase() ? -1 : 1;
            if (mode === 3) return a.inPoint - b.inPoint;
            if (mode === 4) return (b.outPoint - b.inPoint) - (a.outPoint - a.inPoint);
            return (a.outPoint - a.inPoint) - (b.outPoint - b.inPoint);
        });
        if (ui.get("sorterReverse")) layers.reverse();
        for (var i = 0; i < layers.length; i++) { try { layers[i].moveTo(i + 1); } catch (e) {} }
        sorterRefresh();
        saStatus("sorterStatus", "Sorted " + layers.length + " layer(s).");
        saToast("Layers sorted");
    });
}
function sorterPrefix() {
    saGuard("Project Sorter Prefix", function(){
        var layers = sorterLayers(), custom = ui.get("sorterPrefixText"), n = 0;
        for (var i = 0; i < layers.length; i++) {
            var pre = custom || SORTER_PREFIX[layers[i].type] || "LYR_";
            if (layers[i].name.indexOf(pre) !== 0) { layers[i].name = pre + layers[i].name; n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "Prefixed " + n + " layer name(s) by type.");
    });
}
function sorterStripPrefix() {
    saGuard("Project Sorter Strip Prefix", function(){
        var layers = sorterLayers(), n = 0;
        for (var i = 0; i < layers.length; i++) {
            var name = layers[i].name, cut = name.indexOf("_");
            if (cut > 0 && cut <= 4) { layers[i].name = name.substring(cut + 1); n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "Stripped prefixes from " + n + " layer(s).");
    });
}
function sorterNumber() {
    saGuard("Project Sorter Number", function(){
        var layers = sorterLayers(), start = Math.round(ui.get("sorterStart")), n = 0;
        for (var i = 0; i < layers.length; i++) {
            layers[i].name = layers[i].name + " " + saPad(start + i, 2);
            n++;
        }
        sorterRefresh();
        saStatus("sorterStatus", "Numbered " + n + " layer(s).");
    });
}
function sorterSelectType() {
    saGuard("Project Sorter Select", function(){
        var c = saComp(), types = ["text","shape","video","image","audio","null","camera","light","adjustment"];
        var want = types[ui.get("sorterType")], all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            try { all[i].selected = (all[i].type === want); } catch (e) {}
            if (all[i].type === want) n++;
        }
        saStatus("sorterStatus", "Selected " + n + " " + want + " layer(s).");
    });
}
function sorterReport() {
    saGuard("Project Sorter Report", function(){
        var c = saComp(), all = saAll(c), counts = {}, totalFx = 0, i;
        for (i = 0; i < all.length; i++) {
            counts[all[i].type] = (counts[all[i].type] || 0) + 1;
            totalFx += saEffects(all[i]).length;
        }
        var lines = [c.name + " " + c.width + "x" + c.height + " @ " + c.frameRate +
                     "fps, " + c.duration.toFixed(2) + "s, " + all.length + " layers, " + totalFx + " effects"];
        for (var k in counts) lines.push(k + ": " + counts[k]);
        var items = 0;
        try { items = app.project.numItems || 0; } catch (e) {}
        lines.push("Project items: " + items);
        try { ui.set("sorterReportText", lines.join("\n")); } catch (e) {}
        if (ui.get("sorterMarker")) c.addMarker(c.time, "Sorted " + all.length + " layers", "#33CC66");
        saStatus("sorterStatus", lines[0]);
    });
}
function sorterCopyReport() {
    try { clipboard.writeText(ui.get("sorterReportText")); saToast("Report copied"); }
    catch (e) { ui.alert("Clipboard permission is off for this plugin."); }
}
function sorterSaveRule() {
    var name = ui.get("sorterRuleName");
    if (!name) { ui.alert("Name the rule first."); return; }
    var rules = saGet("sorterRules", {});
    rules[name] = {by: ui.get("sorterBy"), scope: ui.get("sorterScope"),
                   reverse: ui.get("sorterReverse"), prefix: ui.get("sorterPrefixText")};
    saSet("sorterRules", rules);
    sorterShowRules();
    saStatus("sorterStatus", "Rule \"" + name + "\" saved.");
}
function sorterShowRules() {
    var rules = saGet("sorterRules", {}), items = [];
    for (var k in rules) items.push({id: k, label: k, detail: "sort rule"});
    try { ui.setItems("sorterRules", items); } catch (e) {}
}
function sorterLoadRule(id) {
    var rule = saGet("sorterRules", {})[id];
    if (!rule) return;
    try {
        ui.set("sorterBy", rule.by); ui.set("sorterScope", rule.scope);
        ui.set("sorterReverse", rule.reverse); ui.set("sorterPrefixText", rule.prefix || "");
        ui.set("sorterRuleName", id);
    } catch (e) {}
    saStatus("sorterStatus", "Rule \"" + id + "\" loaded. Tap Sort Layers to apply.");
}
function sorterDeleteRule() {
    var id = ui.get("sorterRules"), rules = saGet("sorterRules", {});
    if (id && rules[id]) { delete rules[id]; saSet("sorterRules", rules); sorterShowRules(); }
}
function sorterOpen() { sorterRefresh(); sorterShowRules(); }
