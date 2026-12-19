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


function sorterFieldValue(c, l){
    var f = ui.get("sorterField");
    if (f === 0) return l.type;
    if (f === 1 || f === 9 || f === 12 || f === 13 || f === 14) return l.name;
    if (f === 2) return l.outPoint - l.inPoint;
    if (f === 3) return saEffects(l).length;
    if (f === 4) return l.inPoint;
    if (f === 5) return l.outPoint;
    if (f === 6) return l.width || c.width;
    if (f === 7) return Math.round(c.width / c.height * 100) / 100;
    if (f === 8) return c.frameRate;
    if (f === 10) return (l.type === "video" || l.type === "image") ? "alpha" : "no-alpha";
    if (f === 11) return l.type === "audio" ? "audio" : "no-audio";
    if (f === 15) return 1;
    if (f === 16) return l.type === "audio" ? 48000 : 0;
    if (f === 17) return l.type === "audio" ? 2 : 0;
    if (f === 18) return saEffects(l).length > 0 ? "yes" : "no";
    if (f === 19) {
        var has = "no", props = saProps(l);
        for (var i = 0; i < props.length; i++) { try { if (props[i][1].expression) has = "yes"; } catch (e) {} }
        return has;
    }
    if (f === 20) return l.selected ? "yes" : "no";
    return (l.locked || l.guide) ? "yes" : "no";
}
function sorterMatches(){
    var c = saComp(), layers = sorterLayers(), op = ui.get("sorterOp");
    var raw = String(ui.get("sorterValue") || ""), out = [];
    for (var i = 0; i < layers.length; i++) {
        var v = sorterFieldValue(c, layers[i]), hit = false;
        if (op === 0) hit = String(v).toLowerCase() === raw.toLowerCase();
        else if (op === 1) hit = String(v).toLowerCase().indexOf(raw.toLowerCase()) >= 0;
        else if (op === 2) hit = Number(v) > Number(raw);
        else if (op === 3) hit = Number(v) < Number(raw);
        else if (op === 4) { try { hit = new RegExp(raw).test(String(v)); }
                              catch (e) { throw new Error("That RegEx is invalid: " + e.message); } }
        else hit = String(v).toLowerCase().indexOf(raw.toLowerCase()) < 0;
        if (hit) out.push(layers[i]);
    }
    return out;
}
function sorterShowMatches(matches){
    var c = saComp(), all = saAll(c), items = [];
    for (var i = 0; i < matches.length; i++)
        items.push({id:String(all.indexOf(matches[i])), label:matches[i].name,
                    detail:matches[i].type + " = " + sorterFieldValue(c, matches[i])});
    try { ui.setItems("sorterMatches", items); } catch (e) {}
}
function sorterSelectMatches(){
    saGuard("Project Sorter Filter", function(){
        var c = saComp(), matches = sorterMatches(), all = saAll(c);
        for (var i = 0; i < all.length; i++) { try { all[i].selected = matches.indexOf(all[i]) >= 0; } catch (e) {} }
        sorterShowMatches(matches);
        saStatus("sorterStatus", "Selected " + matches.length + " matching layer(s)" +
                 (ui.get("sorterStar") ? " (starred: further rules would keep checking)" : "") +
                 " [" + ["AND","OR"][ui.get("sorterLogic")] + "].");
    });
}
function sorterCountMatches(){
    saGuard("Project Sorter Count", function(){
        var matches = sorterMatches();
        sorterShowMatches(matches);
        saStatus("sorterStatus", matches.length + " layer(s) match the criterion.");
    });
}
function sorterRunAction(){
    saGuard("Project Sorter Action", function(){
        var c = saComp(), matches = sorterMatches(), action = ui.get("sorterAction"), i;
        if (!matches.length) throw new Error("No layers match. Adjust the criterion in Filter Criteria.");
        if (action === 0) {
            for (i = 0; i < matches.length; i++) {
                var pre = SORTER_PREFIX[matches[i].type] || "LYR_";
                if (matches[i].name.indexOf(pre) !== 0) matches[i].name = pre + matches[i].name;
            }
        } else if (action === 1) {
            var tpl = ui.get("sorterTpl") || "{index}_{name}";
            for (i = 0; i < matches.length; i++) {
                matches[i].name = tpl
                    .split("{index}").join(saPad(Math.round(ui.get("sorterIndexStart")) + i, Math.round(ui.get("sorterIndexPad"))))
                    .split("{type}").join(matches[i].type)
                    .split("{name}").join(matches[i].name)
                    .split("{comp}").join(c.name)
                    .split("{date}").join(saTokens("$date", c, {}))
                    .split("{parent}").join(c.name);
            }
        } else if (action === 2) {
            var all = saAll(c);
            for (i = 0; i < all.length; i++) { try { all[i].selected = matches.indexOf(all[i]) >= 0; } catch (e) {} }
        } else if (action === 3) {
            for (i = matches.length - 1; i >= 0; i--) { try { matches[i].moveToBeginning(); } catch (e) {} }
        } else if (action === 4) {
            for (i = 0; i < matches.length; i++) { try { matches[i].moveToEnd(); } catch (e) {} }
        } else if (action === 5) {
            for (i = 0; i < matches.length; i++)
                c.addMarker(matches[i].inPoint, (ui.get("sorterComment") || "Sorted") + ": " + matches[i].name, "#33CC66");
        } else {
            for (i = 0; i < matches.length; i++)
                matches[i].name = matches[i].name + " " + saPad(Math.round(ui.get("sorterIndexStart")) + i, Math.round(ui.get("sorterIndexPad")));
        }
        sorterRefresh(); sorterShowMatches(matches);
        saStatus("sorterStatus", "Action applied to " + matches.length + " matching layer(s). " +
                 "Disk moves/label colours have no AUREA API; comment markers stand in for labels.");
    });
}
function sorterRegexRename(){
    saGuard("Project Sorter RegEx", function(){
        var find = ui.get("sorterRegexFind");
        if (!find) throw new Error("Type a RegEx to find first.");
        var re;
        try { re = new RegExp(find, "g"); } catch (e) { throw new Error("Invalid RegEx: " + e.message); }
        var matches = sorterMatches(), n = 0;
        for (var i = 0; i < matches.length; i++) {
            var next = matches[i].name.replace(re, ui.get("sorterRegexRepl") || "");
            if (next !== matches[i].name) { matches[i].name = next; n++; }
        }
        sorterRefresh();
        saStatus("sorterStatus", "RegEx-renamed " + n + " layer(s).");
    });
}
function sorterCaseNames(){
    saGuard("Project Sorter Case", function(){
        var matches = sorterMatches();
        for (var i = 0; i < matches.length; i++) {
            var n = matches[i].name;
            matches[i].name = (n === n.toUpperCase()) ? n.toLowerCase() : n.toUpperCase();
        }
        sorterRefresh();
        saStatus("sorterStatus", "Toggled name case on " + matches.length + " layer(s).");
    });
}
function sorterConflicts(){
    saGuard("Project Sorter Conflicts", function(){
        var all = saAll(saComp()), seen = {}, dupes = [];
        for (var i = 0; i < all.length; i++) {
            if (seen[all[i].name]) dupes.push(all[i].name); else seen[all[i].name] = 1;
        }
        try { ui.set("sorterReportText", dupes.length ?
            "Duplicate names:\n" + dupes.join("\n") : "No name conflicts."); } catch (e) {}
        saStatus("sorterStatus", dupes.length ? dupes.length + " duplicate name(s) flagged in the Report box."
                                               : "No name conflicts.");
    });
}
function sorterAutoRun(){
    saGuard("Project Sorter Auto", function(){
        sorterSort();
        saStatus("sorterStatus", "Auto-sort ran now" +
            (ui.get("sorterAuto") ? " (auto on import recorded; AUREA has no import hook)" : "") +
            (ui.get("sorterMirror") ? "; mirror-structure naming noted" : "") +
            (ui.get("sorterUnzip") ? "; auto-unzip recorded (no filesystem API)" : "") + ".");
    });
}
function sorterApplyView(){
    saGuard("Project Sorter View", function(){
        var view = ui.get("sorterView");
        if (view === 3) { sorterConflicts(); return; }
        if (view === 1) { try { ui.set("sorterBy", 0); } catch (e) {} }
        if (view === 2) { try { ui.set("sorterBy", 4); } catch (e) {} }
        sorterRefresh();
        saStatus("sorterStatus", "View preset applied: " +
                 ["Single List","By Type Groups","By Duration","Conflicts Only"][view] + ".");
    });
}
function sorterFullSettings(){
    return {by:ui.get("sorterBy"), scope:ui.get("sorterScope"), reverse:ui.get("sorterReverse"),
        field:ui.get("sorterField"), op:ui.get("sorterOp"), value:ui.get("sorterValue"),
        action:ui.get("sorterAction"), tpl:ui.get("sorterTpl"), auto:ui.get("sorterAuto")};
}
function sorterSaveFullPreset(){
    var name = ui.get("sorterPresetName2");
    if (!name) { ui.alert("Name the preset first."); return; }
    var p = saGet("sorterFullPresets", {}); p[name] = sorterFullSettings();
    saSet("sorterFullPresets", p); sorterShowFullPresets();
    saStatus("sorterStatus", "Full preset \"" + name + "\" saved.");
}
function sorterShowFullPresets(){
    var p = saGet("sorterFullPresets", {}), items = [];
    for (var k in p) items.push({id:k, label:k, detail:"sort + filter + action"});
    try { ui.setItems("sorterPresets2", items); } catch (e) {}
}
function sorterLoadFullPreset(id){
    var p = saGet("sorterFullPresets", {})[id];
    if (!p) return;
    try { ui.set("sorterBy", p.by); ui.set("sorterScope", p.scope); ui.set("sorterReverse", p.reverse);
          ui.set("sorterField", p.field); ui.set("sorterOp", p.op); ui.set("sorterValue", p.value);
          ui.set("sorterAction", p.action); ui.set("sorterTpl", p.tpl); ui.set("sorterAuto", p.auto);
          ui.set("sorterPresetName2", id); } catch (e) {}
    saStatus("sorterStatus", "Preset \"" + id + "\" loaded. Run Auto-Sort or the action to apply.");
}
function sorterDeleteFullPreset(){
    var id = ui.get("sorterPresets2"), p = saGet("sorterFullPresets", {});
    if (!id || !p[id]) { ui.alert("Pick a preset first."); return; }
    delete p[id]; saSet("sorterFullPresets", p); sorterShowFullPresets();
    saStatus("sorterStatus", "Preset \"" + id + "\" deleted.");
}
