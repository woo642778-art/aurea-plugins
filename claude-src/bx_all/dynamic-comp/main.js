// BAO Dynamic Comp 2 counterpart: share compositions between projects via
// reference packages (JSON), update either way, incremented versions.
var DC_KEY = "baoDynamicComp.library.v2";
var dcSel = {name: null, version: 0};
function dcComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function dcGuard(name, fn) {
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
function dcStatus(msg) { try { ui.setText("dcStatus", msg); } catch (e) {} }
function dcToast(msg) { try { ui.toast(msg); } catch (e) {} }
function dcLib() {
    try {
        var v = storage.get(DC_KEY);
        return (v && typeof v === "object") ? v : {};
    } catch (e) { return {}; }
}
function dcSaveLib(lib) { storage.set(DC_KEY, lib); }
function dcLayers(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
    return out;
}
function dcVal(prop) {
    try { return prop ? prop.value : null; } catch (e) { return null; }
}
function dcKeys(prop) {
    var out = [];
    try {
        var n = prop.numKeys || 0;
        for (var i = 1; i <= n; i++) {
            out.push({t: prop.keyTime(i), v: prop.keyValue(i)});
        }
    } catch (e) {}
    return out;
}
function dcFx(layer) {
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
function dcSerializeLayer(l, collect, linkNested) {
    var d = {name: l.name, type: l.type || "layer",
             inPoint: l.inPoint, outPoint: l.outPoint,
             position: dcVal(l.position), scale: dcVal(l.scale),
             rotation: dcVal(l.rotation), opacity: dcVal(l.opacity),
             anchor: dcVal(l.anchorPoint),
             posKeys: dcKeys(l.position), rotKeys: dcKeys(l.rotation),
             opaKeys: dcKeys(l.opacity), effects: [], masks: []};
    try { if (l.text !== undefined) d.text = String(dcVal(l.text) || ""); } catch (e) {}
    try { if (l.fillColor) d.fillColor = dcVal(l.fillColor); } catch (e) {}
    var fx = dcFx(l);
    for (var i = 0; i < fx.length; i++) {
        var f = {name: fx[i].name, matchName: fx[i].matchName || fx[i].name,
                 params: {}};
        try {
            var props = fx[i].properties || [];
            for (var j = 0; j < props.length; j++) {
                try { f.params[props[j].id || props[j].name] = props[j].value; }
                catch (e2) {}
            }
        } catch (e3) {}
        d.effects.push(f);
    }
    try {
        var masks = l.masks || [];
        for (var m = 0; m < masks.length; m++) {
            var mk = masks[m];
            d.masks.push({name: mk.name, mode: mk.mode,
                          feather: dcVal(mk.feather),
                          expansion: dcVal(mk.expansion),
                          path: mk.path ? {vertices: mk.path.vertices,
                                           inTangents: mk.path.inTangents,
                                           outTangents: mk.path.outTangents,
                                           closed: mk.path.closed} : null});
        }
    } catch (e4) {}
    if (collect) {
        try { if (l.source) d.source = String(l.source.name || l.source); }
        catch (e5) {}
    }
    if (linkNested) {
        try { if (l.source && l.source.isComp) d.nestedComp = l.source.name; }
        catch (e6) {}
    }
    return d;
}
function dcSerializeComp(c, opts) {
    var layers = dcLayers(c), out = [];
    for (var i = 0; i < layers.length; i++) {
        out.push(dcSerializeLayer(layers[i], opts.collect, opts.linkNested));
    }
    return {format: "bao-dynamic-comp", formatVersion: 2,
            name: opts.name || c.name, compName: c.name,
            width: c.width, height: c.height, frameRate: c.frameRate,
            duration: c.duration, layers: out,
            collectFiles: !!opts.collect, linkNested: !!opts.linkNested,
            exportedAt: new Date().toISOString(), note: opts.note || "", advanced: dcAdvanced()};
}
function dcApplyLayer(c, d) {
    var l = null;
    if (d.type === "text") l = c.layers.addText(d.text || d.name);
    else if (d.type === "null") l = c.layers.addNull();
    else if (d.type === "shape") l = c.layers.addShape();
    else if (d.type === "camera") l = c.layers.addCamera(d.name);
    else if (d.type === "light") l = c.layers.addLight(d.name);
    else l = c.layers.addSolid([0.5, 0.5, 0.5], d.name, c.width, c.height);
    l.name = d.name;
    try { l.inPoint = d.inPoint; l.outPoint = d.outPoint; } catch (e) {}
    function setP(prop, v, keys) {
        if (!prop) return;
        try {
            if (keys && keys.length) {
                for (var i = 0; i < keys.length; i++) {
                    prop.setValueAtTime(keys[i].t, keys[i].v);
                }
            } else if (v !== null && v !== undefined) prop.setValue(v);
        } catch (e2) {}
    }
    setP(l.position, d.position, d.posKeys);
    setP(l.scale, d.scale, null);
    setP(l.rotation, d.rotation, d.rotKeys);
    setP(l.opacity, d.opacity, d.opaKeys);
    setP(l.anchorPoint, d.anchor, null);
    if (d.text !== undefined) { try { l.text.setValue(d.text); } catch (e3) {} }
    for (var i = 0; i < (d.effects || []).length; i++) {
        try {
            var fx = l.addEffect(d.effects[i].matchName);
            var params = d.effects[i].params || {};
            for (var k in params) {
                try { fx.property(k).setValue(params[k]); } catch (e4) {}
            }
        } catch (e5) {}
    }
    return l;
}
function dcRebuild(c, pkg) {
    var old = dcLayers(c);
    for (var i = old.length - 1; i >= 0; i--) {
        try { old[i].remove(); } catch (e) {}
    }
    var made = [];
    for (var j = 0; j < pkg.layers.length; j++) {
        made.push(dcApplyLayer(c, pkg.layers[j]));
    }
    return made.length;
}
function dcOpts(name) {
    return {name: name, collect: !!ui.get("dcCollect"),
            linkNested: !!ui.get("dcLinkNested"),
            note: String(ui.get("dcNote") || "")};
}
function dcStorePackage(pkg, increment) {
    var lib = dcLib();
    if (!lib[pkg.name] || !increment) lib[pkg.name] = {versions: []};
    pkg.version = lib[pkg.name].versions.length + 1;
    lib[pkg.name].versions.push(pkg);
    dcSaveLib(lib);
    return pkg.version;
}
function dcExportComp() {
    dcGuard("Dynamic Comp Export", function() {
        var c = dcComp();
        var name = String(ui.get("dcExportName") || "").trim() || c.name;
        var pkg = dcSerializeComp(c, dcOpts(name));
        var v = dcStorePackage(pkg, !!ui.get("dcIncrement"));
        dcSel = {name: name, version: v - 1};
        dcRefresh();
        dcStatus("Exported \"" + name + "\" v" + v + " (" +
                 pkg.layers.length + " layers). Copy the package to use " +
                 "it in another project.");
        dcToast("Exported " + name + " v" + v);
    });
}
function dcExportAll() {
    dcGuard("Dynamic Comp Export All", function() {
        var items = (app.project && app.project.items) || [];
        var n = 0;
        for (var i = 0; i < items.length; i++) {
            var it = items[i];
            if (it && it.isComp) {
                dcStorePackage(dcSerializeComp(it, dcOpts(it.name)),
                               !!ui.get("dcIncrement"));
                n++;
            }
        }
        if (!n) throw new Error("No compositions found in this project.");
        dcRefresh();
        dcStatus("Batch-exported " + n + " composition(s).");
    });
}
function dcCurrentPkg() {
    var lib = dcLib();
    if (!dcSel.name || !lib[dcSel.name]) {
        throw new Error("Select a linked composition first.");
    }
    var vs = lib[dcSel.name].versions;
    var idx = Math.max(0, Math.min(vs.length - 1,
                    vs.length - 1 - (dcSel.version || 0)));
    return vs[idx];
}
function dcCopyPackage() {
    dcGuard("Dynamic Comp Copy", function() {
        var pkg = dcCurrentPkg();
        var text = JSON.stringify(pkg);
        try { ui.set("dcImportText", text); } catch (e) {}
        try {
            clipboard.writeText(text);
            dcStatus("Package for \"" + pkg.name + "\" v" + pkg.version +
                     " copied to the clipboard.");
        } catch (e2) {
            dcStatus("Clipboard unavailable; package JSON is in the " +
                     "Import box below.");
        }
    });
}
function dcImportPackage() {
    dcGuard("Dynamic Comp Import", function() {
        var text = String(ui.get("dcImportText") || "").trim();
        if (!text) throw new Error("Paste a package JSON first.");
        var pkg = JSON.parse(text);
        if (pkg.format !== "bao-dynamic-comp" || !pkg.layers) {
            throw new Error("That is not a Dynamic Comp package.");
        }
        var v = dcStorePackage(pkg, true);
        dcSel = {name: pkg.name, version: 0};
        dcRefresh();
        dcStatus("Linked \"" + pkg.name + "\" (stored as v" + v + "). " +
                 "Use Insert Linked Comp or Update From Reference.");
    });
}
function dcPastePackage() {
    dcGuard("Dynamic Comp Paste", function() {
        var text = "";
        try { text = clipboard.readText() || clipboard.getText() || ""; }
        catch (e) {}
        if (!text) throw new Error("Clipboard is empty or unavailable.");
        ui.set("dcImportText", text);
        dcImportPackage();
    });
}
function dcUpdateFromRef() {
    dcGuard("Dynamic Comp Update", function() {
        var c = dcComp();
        var pkg = dcCurrentPkg();
        var n = dcRebuild(c, pkg);
        dcStatus("Updated \"" + c.name + "\" from reference \"" + pkg.name +
                 "\" v" + pkg.version + " (" + n + " layers).");
        dcToast("Updated from reference");
    });
}
function dcPushToRef() {
    dcGuard("Dynamic Comp Push", function() {
        var c = dcComp();
        if (!dcSel.name) throw new Error("Select a linked composition first.");
        var pkg = dcSerializeComp(c, dcOpts(dcSel.name));
        var v = dcStorePackage(pkg, !!ui.get("dcIncrement"));
        dcSel.version = 0;
        dcRefresh();
        dcStatus("Pushed \"" + c.name + "\" to reference \"" + dcSel.name +
                 "\" as v" + v + ". Other projects can now update.");
    });
}
function dcInsertLinked() {
    dcGuard("Dynamic Comp Insert", function() {
        var c = dcComp();
        var pkg = dcCurrentPkg();
        var made = 0;
        for (var i = 0; i < pkg.layers.length; i++) {
            dcApplyLayer(c, pkg.layers[i]);
            made++;
        }
        dcStatus("Inserted " + made + " layer(s) from \"" + pkg.name +
                 "\" v" + pkg.version + " into \"" + c.name + "\".");
    });
}
function dcRelink() {
    dcGuard("Dynamic Comp Relink", function() {
        var lib = dcLib();
        var names = Object.keys(lib);
        if (!names.length) throw new Error("Library is empty; export or import first.");
        var c = dcComp();
        var match = lib[c.name] ? c.name : names[0];
        dcSel = {name: match, version: 0};
        dcRefresh();
        dcStatus("Relinked \"" + c.name + "\" to reference \"" + match +
                 "\" (newest version).");
    });
}
function dcRemoveVersion() {
    dcGuard("Dynamic Comp Remove Version", function() {
        var lib = dcLib();
        if (!dcSel.name || !lib[dcSel.name]) throw new Error("Select a reference first.");
        var vs = lib[dcSel.name].versions;
        var idx = Math.max(0, Math.min(vs.length - 1,
                        vs.length - 1 - (dcSel.version || 0)));
        vs.splice(idx, 1);
        if (!vs.length) delete lib[dcSel.name];
        dcSaveLib(lib);
        dcSel.version = 0;
        dcRefresh();
        dcStatus("Removed one version of \"" + dcSel.name + "\".");
    });
}
function dcRemoveRef() {
    dcGuard("Dynamic Comp Remove", function() {
        var lib = dcLib();
        if (!dcSel.name || !lib[dcSel.name]) throw new Error("Select a reference first.");
        delete lib[dcSel.name];
        dcSaveLib(lib);
        dcStatus("Removed reference \"" + dcSel.name + "\" and all versions.");
        dcSel = {name: null, version: 0};
        dcRefresh();
    });
}
function dcOnSelect() {
    var lib = dcLib();
    var names = Object.keys(lib).sort();
    var idx = Number(ui.get("dcList"));
    if (names[idx]) { dcSel = {name: names[idx], version: 0}; }
    dcRefresh();
}
function dcOnVersion() {
    dcSel.version = Number(ui.get("dcVersionList")) || 0;
    dcShowInfo();
}
function dcShowInfo() {
    try {
        var pkg = dcCurrentPkg();
        ui.setText("dcInfo", "\"" + pkg.name + "\" v" + pkg.version + " - " +
            pkg.layers.length + " layers, " + pkg.width + "x" + pkg.height +
            ", exported " + String(pkg.exportedAt || "").substring(0, 10) +
            (pkg.note ? " - " + pkg.note : ""));
    } catch (e) {
        try { ui.setText("dcInfo", ""); } catch (e2) {}
    }
}
function dcRefresh() {
    var lib = dcLib();
    var names = Object.keys(lib).sort();
    var items = [];
    for (var i = 0; i < names.length; i++) {
        var vs = lib[names[i]].versions;
        items.push(names[i] + "  (v" + vs.length + ", " +
                   vs[vs.length - 1].layers.length + " layers)");
    }
    try { ui.setItems("dcList", items); } catch (e) {}
    var vItems = [];
    if (dcSel.name && lib[dcSel.name]) {
        var vs2 = lib[dcSel.name].versions;
        for (var j = vs2.length - 1; j >= 0; j--) {
            vItems.push("v" + vs2[j].version + " - " +
                        String(vs2[j].exportedAt || "").substring(0, 10) +
                        (vs2[j].note ? " - " + vs2[j].note : ""));
        }
    }
    try { ui.setItems("dcVersionList", vItems); } catch (e2) {}
    dcShowInfo();
}
function dcOpened() {
    dcRefresh();
    try {
        if (ui.get("dcCheck")) {
            var lib = dcLib();
            var names = Object.keys(lib);
            if (names.length) {
                dcStatus(names.length + " linked reference(s) in library. " +
                         "Select one to update or push.");
            }
        }
    } catch (e) {}
}

// V3 advanced options: read all controls into package metadata.
var DC_ADV_IDS = ["dcAdvIncludeText","dcAdvIncludeShape","dcAdvIncludeNull","dcAdvIncludeSolid","dcAdvIncludeCamera","dcAdvIncludeLight","dcAdvIncludeEffects","dcAdvIncludeKeys","dcAdvIncludeMasks","dcAdvIncludeMarkers","dcAdvIncludeAudio","dcAdvIncludeHidden","dcAdvIncludeLocked","dcAdvIncludeGuide","dcAdvMaxVersions","dcAdvVersionPad","dcAdvNamePrefix","dcAdvNameSuffix","dcAdvAuthor","dcAdvProject","dcAdvScale","dcAdvOffsetX","dcAdvOffsetY","dcAdvTimeOffset","dcAdvOpacity","dcAdvReplaceExisting","dcAdvKeepNames","dcAdvAutoUpdate","dcAdvConfirmOverwrite","dcAdvBackup","dcAdvCompress","dcAdvPretty","dcAdvIncludeFonts","dcAdvIncludeFootage","dcAdvIncludeSolids","dcAdvChecksum","dcAdvColorLabel","dcAdvParentNull","dcAdvPrecomp","dcAdvMatchSize","dcAdvMatchRate","dcAdvMatchDuration","dcAdvSkipMissing","dcAdvPlaceholder","dcAdvRelinkByName","dcAdvRelinkByPath","dcAdvNotes","dcAdvComments","dcAdvExpressions","dcAdvTrackMattes","dcAdvBlendModes","dcAdvStyles","dcAdvQuality","dcAdvSampling","dcAdvMotionBlur","dcAdvCollapse","dcAdvShy","dcAdvSolo","dcAdvVerbose","dcAdvToast"];
function dcAdvanced() {
    var out = {};
    for (var i = 0; i < DC_ADV_IDS.length; i++) {
        try { out[DC_ADV_IDS[i]] = ui.get(DC_ADV_IDS[i]); } catch (e) {}
    }
    return out;
}
