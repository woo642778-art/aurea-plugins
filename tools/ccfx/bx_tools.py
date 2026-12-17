"""BX tools (independent counterpart of BAO Dynamic Comp).

Dynamic Comp   AUREA has no precompositions in its script API, so the counterpart works on layer groups in the open
               composition. A master is a set of layers. An instance is a linked copy of the master: every master layer
               is duplicated (footage included), the copies hang from one controller null that moves, scales, rotates
               and fades the whole instance, and a time offset slides its animation and in / out points. Update pushes
               the master's current state (transform keyframes with their ease, expressions, effects and their
               keyframes, masks, text, font size, fill colour, timing, names and hierarchy; layers added to or removed
               from the master) into every instance, while each instance keeps its own overrides: exposed properties
               (text, colours, numbers, points, any effect parameter) set per instance, or edits made by hand on the
               instance and captured. A library keeps masters across projects with versions and notes, exports and
               imports JSON (clipboard or file) and rebuilds them in another composition.
"""
from px_common import fx
from bx_common import BX_JS

EFFECTS = []

DC_JS = r"""
// ---- BX Dynamic Comp ----
var DC_M = "dc.masters", DC_I = "dc.instances", DC_L = "dc.library", DC_SEQ = "dc.seq";
var DC_FORMAT = "bx-dynamic-comp";
var DC_MAXVER = 30;
var dcSel = {master: null, instance: null, prop: null, exposed: null, slot: null, lib: null, version: null};
var DC_T2 = ["anchorPoint", "position", "scale", "rotation", "opacity"];
var DC_T3 = ["rotationX", "rotationY"];

// ---------------------------------------------------------------- storage and small helpers
function dcLoad(k) { var v = storage.get(k, null); return (v && typeof v === "object") ? v : {}; }
function dcStore(k, v) { storage.set(k, v); }
function dcNextId(prefix) {
    var n = Number(storage.get(DC_SEQ, 0)) || 0;
    n += 1;
    storage.set(DC_SEQ, n);
    return prefix + n;
}
function dcClone(v) { return v === undefined ? undefined : JSON.parse(JSON.stringify(v)); }
function dcLayers(c) {
    if (c.allLayers) return c.allLayers;
    var out = [];
    for (var i = 1; i <= c.numLayers; i++) out.push(c.layer(i));
    return out;
}
function dcFind(c, id) {
    if (id === null || id === undefined) return null;
    var a = dcLayers(c);
    for (var i = 0; i < a.length; i++) if (String(a[i].id) === String(id)) return a[i];
    return null;
}
function dcParentId(l) { var p = null; try { p = l.parent; } catch (err) { p = null; } return p ? String(p.id) : null; }
function dcFmtTime(ms) {
    var d = new Date(ms);
    var p2 = function (n) { return String(n).padStart(2, "0"); };
    return d.getFullYear() + "-" + p2(d.getMonth() + 1) + "-" + p2(d.getDate()) + " " + p2(d.getHours()) + ":" + p2(d.getMinutes());
}
function dcNum(v, f) { var n = Number(v); return isFinite(n) ? n : f; }
function dcIsText(l) { return l.type === "text"; }
function dcHasFill(l) { return l.type === "text" || l.type === "shape"; }
function dcMsg(s) { try { ui.toast(s); } catch (err) { console.log(s); } }

// ---------------------------------------------------------------- property paths
// t:<name>   transform property            a:text | a:fontSize | a:fillColor   text and shape attributes
// s:text     keyed source text document     fx:<i>:<j>   effect i (from 1), parameter j (from 1)
function dcFxList(layer) { return bxEffects(layer); }
function dcTNames(layer) { return layer.threeD ? DC_T2.concat(DC_T3) : DC_T2; }
function dcProp(layer, path) {
    var parts = path.split(":");
    try {
        if (parts[0] === "t") return layer[parts[1]] || null;
        if (parts[0] === "s") return layer.sourceText || null;
        if (parts[0] === "fx") {
            var f = dcFxList(layer)[Number(parts[1]) - 1];
            return f ? f.property(Number(parts[2])) : null;
        }
    } catch (err) { return null; }
    return null;
}
function dcKeyedText(layer) {
    var st = null;
    try { st = layer.sourceText; } catch (err) { st = null; }
    return (st && st.numKeys > 0) ? st : null;
}
// every path the sync copies, with a label and a kind for the override editor
function dcPaths(layer) {
    var out = [];
    var tn = dcTNames(layer);
    for (var i = 0; i < tn.length; i++) {
        var p = layer[tn[i]];
        if (p) out.push({path: "t:" + tn[i], label: p.name || tn[i], kind: dcKindOf(p.value, tn[i])});
    }
    if (dcIsText(layer)) {
        out.push({path: "a:text", label: "Source Text", kind: "text"});
        out.push({path: "a:fontSize", label: "Font Size", kind: "num"});
    }
    if (dcHasFill(layer)) out.push({path: "a:fillColor", label: "Fill Color", kind: "color"});
    var fl = dcFxList(layer);
    for (var e = 0; e < fl.length; e++) {
        var n = fl[e].numProperties || 0;
        for (var j = 1; j <= n; j++) {
            var q = null;
            try { q = fl[e].property(j); } catch (err) { q = null; }
            if (!q) continue;
            var v = null;
            try { v = q.value; } catch (err) { v = null; }
            if (v === null || v === undefined || typeof v === "object" && !Array.isArray(v)) continue;
            out.push({path: "fx:" + (e + 1) + ":" + j, label: fl[e].name + " / " + (q.name || ("#" + j)), kind: dcKindOf(v, q.name || "")});
        }
    }
    return out;
}
function dcKindOf(v, name) {
    if (typeof v === "string") return "text";
    if (typeof v === "boolean") return "bool";
    if (typeof v === "number") return "num";
    if (Array.isArray(v)) {
        var low = String(name || "").toLowerCase();
        if ((v.length === 3 || v.length === 4) && (low.includes("color") || low.includes("colour") || low.includes("fill") || low.includes("tint")))
            return "color";
        return "vec";
    }
    return "num";
}

// ---------------------------------------------------------------- read and write property data
// data: {v: value} or {k: [[time, value], ...], e: [[inEase, outEase], ...]} plus x: expression text
function dcRead(layer, path) {
    if (path === "a:text") return {v: layer.text};
    if (path === "a:fontSize") return {v: layer.fontSize};
    if (path === "a:fillColor") return {v: dcClone(layer.fillColor)};
    var p = dcProp(layer, path);
    if (!p) return null;
    var d = {};
    var n = p.numKeys || 0;
    if (n > 0) {
        d.k = [];
        d.e = [];
        for (var k = 1; k <= n; k++) {
            d.k.push([p.keyTime(k), dcClone(p.keyValue(k))]);
            var ei = null, eo = null;
            try { ei = p.keyInTemporalEase(k); eo = p.keyOutTemporalEase(k); } catch (err) { ei = null; eo = null; }
            d.e.push([dcClone(ei), dcClone(eo)]);
        }
    } else {
        d.v = dcClone(p.value);
    }
    try { if (p.expression) d.x = String(p.expression); } catch (err) { /* no expressions */ }
    return d;
}
function dcShift(v, s) {
    if (!s || !Array.isArray(v)) return v;
    var o = v.slice();
    for (var i = 0; i < 2 && i < o.length; i++) o[i] = Number(o[i]) + s[i];
    return o;
}
function dcEase(list) {
    if (!list || typeof KeyframeEase !== "function") return null;
    var out = [];
    for (var i = 0; i < list.length; i++) out.push(new KeyframeEase(dcNum(list[i].speed, 0), dcNum(list[i].influence, 33.33)));
    return out;
}
function dcWriteText(layer, key, v) {
    var st = dcKeyedText(layer);
    if (st) {                                   // keyed source text: change that field in every key
        for (var k = 1; k <= st.numKeys; k++) {
            var doc = st.keyValue(k);
            doc[key] = dcClone(v);
            st.setValueAtTime(st.keyTime(k), doc);
        }
        return;
    }
    layer[key] = dcClone(v);
}
function dcWrite(layer, path, d, dt, shift) {
    if (!d) return;
    if (path === "a:text") { dcWriteText(layer, "text", String(d.v)); return; }
    if (path === "a:fontSize") { dcWriteText(layer, "fontSize", Number(d.v)); return; }
    if (path === "a:fillColor") { dcWriteText(layer, "fillColor", d.v); return; }
    var p = dcProp(layer, path);
    if (!p) return;
    bxClearKeys(p);
    if (d.k && d.k.length) {
        var ts = [], vs = [];
        for (var i = 0; i < d.k.length; i++) { ts.push(d.k[i][0] + (dt || 0)); vs.push(dcShift(dcClone(d.k[i][1]), shift)); }
        if (p.setValuesAtTimes) p.setValuesAtTimes(ts, vs);
        else for (var j = 0; j < ts.length; j++) p.setValueAtTime(ts[j], vs[j]);
        if (d.e) {
            for (var q = 0; q < d.e.length; q++) {
                var ei = dcEase(d.e[q][0]), eo = dcEase(d.e[q][1]);
                if (ei && eo && ei.length && eo.length) { try { p.setTemporalEaseAtKey(q + 1, ei, eo); } catch (err) { /* ease not supported */ } }
            }
        }
    } else if (d.v !== undefined) {
        p.setValue(dcShift(dcClone(d.v), shift));
    }
    try {
        var x = d.x || "";
        var cur = p.expression || "";
        if (cur !== x) p.expression = x;
    } catch (err) { /* no expressions */ }
}
function dcNear(a, b) {
    if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= 1e-3 * Math.max(1, Math.abs(a), Math.abs(b));
    if (Array.isArray(a) && Array.isArray(b)) {
        if (a.length !== b.length) return false;
        for (var i = 0; i < a.length; i++) if (!dcNear(a[i], b[i])) return false;
        return true;
    }
    if (a && b && typeof a === "object" && typeof b === "object") {
        var ka = Object.keys(a);
        if (ka.length !== Object.keys(b).length) return false;
        for (var j = 0; j < ka.length; j++) if (!dcNear(a[ka[j]], b[ka[j]])) return false;
        return true;
    }
    return a === b;
}
// expected instance data from master data (time offset and position shift applied), for comparison
function dcExpect(d, dt, shift) {
    if (!d) return d;
    var o = dcClone(d);
    if (o.k) for (var i = 0; i < o.k.length; i++) { o.k[i][0] += dt; o.k[i][1] = dcShift(o.k[i][1], shift); }
    else if (o.v !== undefined) o.v = dcShift(o.v, shift);
    delete o.e;
    return o;
}
function dcStrip(d) { if (!d) return d; var o = dcClone(d); delete o.e; return o; }

// ---------------------------------------------------------------- masters and instances
function dcMasters() { return dcLoad(DC_M); }
function dcInstances() { return dcLoad(DC_I); }
function dcMasterLayers(c, M) {
    var all = dcLayers(c), out = [];
    for (var i = 0; i < all.length; i++) if (M.layers.indexOf(String(all[i].id)) >= 0) out.push(all[i]);
    return out;                                // composition order, top to bottom
}
function dcOwner(id) {                         // is this layer already part of a master or an instance?
    id = String(id);
    var ms = dcMasters(), is = dcInstances();
    var mk = Object.keys(ms);
    for (var i = 0; i < mk.length; i++) if (ms[mk[i]].layers.indexOf(id) >= 0) return "master " + ms[mk[i]].name;
    var ik = Object.keys(is);
    for (var j = 0; j < ik.length; j++) {
        var I = is[ik[j]];
        if (String(I.ctrl) === id) return "instance " + I.name;
        var vals = Object.values(I.map);
        for (var q = 0; q < vals.length; q++) if (String(vals[q]) === id) return "instance " + I.name;
    }
    return null;
}
function dcCurMaster(need) {
    var ms = dcMasters();
    var M = dcSel.master ? ms[dcSel.master] : null;
    if (!M && need) throw new Error("Choose a master in the Masters list first.");
    return M;
}
function dcCurInstance(need) {
    var is = dcInstances();
    var I = dcSel.instance ? is[dcSel.instance] : null;
    if (!I && need) throw new Error("Choose an instance in the Instances list first.");
    return I;
}
function dcSelected(c) {
    var s = c.selectedLayers || [];
    if (!s.length) throw new Error("Select one or more layers first.");
    return s;
}

function dcNewMaster() {
    var c = bxComp();
    var s = dcSelected(c);
    var ids = [];
    for (var i = 0; i < s.length; i++) {
        var o = dcOwner(s[i].id);
        if (o) throw new Error("Layer \"" + s[i].name + "\" already belongs to " + o + ".");
        ids.push(String(s[i].id));
    }
    var ms = dcMasters();
    var id = dcNextId("m");
    var name = String(ui.get("dcMasterName") || "").trim() || ("Master " + id.slice(1));
    ms[id] = {name: name, comp: c.name, layers: ids, exposed: [], created: Date.now()};
    dcStore(DC_M, ms);
    dcSel.master = id;
    if (ui.get("dcAutoExpose")) dcAutoExposeIn(c, id);
    dcRefresh();
    dcMsg("Master \"" + name + "\" created with " + ids.length + " layer(s).");
}
function dcAddToMaster() {
    var c = bxComp(), M = dcCurMaster(true), s = dcSelected(c);
    var ms = dcMasters(), added = 0;
    for (var i = 0; i < s.length; i++) {
        var o = dcOwner(s[i].id);
        if (o) { if (o !== "master " + M.name) dcMsg("Skipped \"" + s[i].name + "\": part of " + o + "."); continue; }
        ms[dcSel.master].layers.push(String(s[i].id));
        added++;
    }
    dcStore(DC_M, ms);
    dcRefresh();
    dcMsg(added + " layer(s) added. Update the instances to copy them.");
}
function dcRemoveFromMaster() {
    var c = bxComp(), M = dcCurMaster(true), s = dcSelected(c);
    var ms = dcMasters(), mm = ms[dcSel.master], n = 0;
    for (var i = 0; i < s.length; i++) {
        var k = mm.layers.indexOf(String(s[i].id));
        if (k >= 0) { mm.layers.splice(k, 1); n++; }
    }
    mm.exposed = mm.exposed.filter(function (x) { return mm.layers.indexOf(String(x.layer)) >= 0; });
    dcStore(DC_M, ms);
    dcRefresh();
    dcMsg(n + " layer(s) removed from the master. Update the instances to remove their copies.");
}
function dcRenameMaster() {
    var M = dcCurMaster(true);
    var name = String(ui.get("dcMasterName") || "").trim();
    if (!name) throw new Error("Type the new name in Master Name.");
    var ms = dcMasters();
    ms[dcSel.master].name = name;
    dcStore(DC_M, ms);
    dcRefresh();
}
function dcDeleteMaster() {
    dcCurMaster(true);
    var ms = dcMasters(), is = dcInstances();
    var ik = Object.keys(is), n = 0;
    for (var i = 0; i < ik.length; i++) if (is[ik[i]].master === dcSel.master) { delete is[ik[i]]; n++; }
    delete ms[dcSel.master];
    dcStore(DC_M, ms);
    dcStore(DC_I, is);
    dcSel.master = null;
    dcSel.instance = null;
    dcRefresh();
    dcMsg("Master removed; its layers and " + n + " instance(s) stay as plain layers.");
}
function dcSelectLayers(c, ids) {
    var all = dcLayers(c);
    for (var i = 0; i < all.length; i++) {
        try { all[i].selected = ids.indexOf(String(all[i].id)) >= 0; } catch (err) { /* read-only */ }
    }
}
function dcSelectMaster() { var c = bxComp(), M = dcCurMaster(true); dcSelectLayers(c, M.layers); }

// ---------------------------------------------------------------- exposed properties
function dcPropItems(c, M) {
    var items = [];
    var ml = dcMasterLayers(c, M);
    for (var i = 0; i < ml.length && items.length < 200; i++) {
        var ps = dcPaths(ml[i]);
        for (var j = 0; j < ps.length && items.length < 200; j++) {
            var key = String(ml[i].id) + "|" + ps[j].path;
            var on = M.exposed.some(function (x) { return x.layer + "|" + x.path === key; });
            items.push({id: key, label: (on ? "* " : "") + ml[i].name + " / " + ps[j].label, detail: ps[j].kind});
        }
    }
    return items;
}
function dcExpose() {
    var c = bxComp(), M = dcCurMaster(true);
    if (!dcSel.prop) throw new Error("Choose a property in the Master Properties list.");
    var parts = dcSel.prop.split("|");
    var l = dcFind(c, parts[0]);
    if (!l) throw new Error("That layer is no longer in the composition.");
    var found = dcPaths(l).filter(function (x) { return x.path === parts[1]; })[0];
    if (!found) throw new Error("That property is no longer on the layer.");
    var ms = dcMasters(), mm = ms[dcSel.master];
    if (!mm.exposed.some(function (x) { return x.layer === parts[0] && x.path === parts[1]; })) {
        var label = String(ui.get("dcExposeLabel") || "").trim() || (l.name + " / " + found.label);
        mm.exposed.push({layer: parts[0], path: parts[1], label: label, kind: found.kind});
    }
    dcStore(DC_M, ms);
    dcRefresh();
}
function dcUnexpose() {
    dcCurMaster(true);
    if (!dcSel.exposed) throw new Error("Choose a property in the Exposed list.");
    var ms = dcMasters(), mm = ms[dcSel.master];
    mm.exposed = mm.exposed.filter(function (x) { return x.layer + "|" + x.path !== dcSel.exposed; });
    dcStore(DC_M, ms);
    dcSel.exposed = null;
    dcRefresh();
}
function dcExposedUp() { dcMoveExposed(-1); }
function dcExposedDown() { dcMoveExposed(1); }
function dcMoveExposed(dir) {
    dcCurMaster(true);
    if (!dcSel.exposed) return;
    var ms = dcMasters(), ex = ms[dcSel.master].exposed;
    var i = ex.findIndex(function (x) { return x.layer + "|" + x.path === dcSel.exposed; });
    var j = i + dir;
    if (i < 0 || j < 0 || j >= ex.length) return;
    var t = ex[i]; ex[i] = ex[j]; ex[j] = t;
    dcStore(DC_M, ms);
    dcRefresh();
}
function dcAutoExposeIn(c, mid) {
    var ms = dcMasters(), mm = ms[mid];
    var ml = dcMasterLayers(c, mm);
    for (var i = 0; i < ml.length; i++) {
        var ps = dcPaths(ml[i]);
        for (var j = 0; j < ps.length; j++) {
            var want = ps[j].path === "a:text" || ps[j].path === "a:fillColor" || ps[j].kind === "color";
            var id = String(ml[i].id);
            if (want && !mm.exposed.some(function (x) { return x.layer === id && x.path === ps[j].path; }))
                mm.exposed.push({layer: id, path: ps[j].path, label: ml[i].name + " / " + ps[j].label, kind: ps[j].kind});
        }
    }
    dcStore(DC_M, ms);
}
function dcAutoExpose() { var c = bxComp(); dcCurMaster(true); dcAutoExposeIn(c, dcSel.master); dcRefresh(); }

// ---------------------------------------------------------------- building and syncing instances
function dcScope() {
    var s = Math.round(dcNum(ui.get("dcSyncScope"), 0));
    return {
        transform: s === 0 || s === 1,
        effects: s === 0 || s === 2,
        text: s === 0 || s === 3,
        masks: s === 0 || s === 2,
        timing: !!ui.get("dcSyncTiming") && (s === 0 || s === 1),
        names: s === 0
    };
}
function dcCentroid(c, M, ml) {
    var top = ml.filter(function (l) { var p = dcParentId(l); return !p || M.layers.indexOf(p) < 0; });
    if (!top.length) top = ml;
    var x = 0, y = 0;
    for (var i = 0; i < top.length; i++) {
        var v = top[i].position.valueAtTime ? top[i].position.valueAtTime(c.time) : top[i].position.value;
        x += Number(v[0]) || 0;
        y += Number(v[1]) || 0;
    }
    return [x / top.length, y / top.length];
}
function dcSetTiming(d, ip, op) {
    if (ip >= d.outPoint) { d.outPoint = op; d.inPoint = ip; }
    else { d.inPoint = ip; d.outPoint = op; }
}
function dcSyncPair(m, d, key0, I, isTop, scope) {
    var dt = I.dt || 0;
    var shift = isTop ? I.add : null;
    var ov = I.overrides || {};
    var keyed = dcKeyedText(m);
    var paths = dcPaths(m);
    if (scope.text && !keyed && dcIsText(m) && dcKeyedText(d)) bxClearKeys(d.sourceText);   // master text became static
    for (var i = 0; i < paths.length; i++) {
        var path = paths[i].path;
        var group = path.charAt(0) === "t" ? "transform" : (path.charAt(0) === "a" ? "text" : "effects");
        if (!scope[group]) continue;
        if (group === "effects") continue;             // effects are synced below, after matching the stack
        if (keyed && path.charAt(0) === "a") continue;  // keyed text: copied as a whole document below
        var k = key0 + "|" + path;
        try {
            if (ov[k]) dcWrite(d, path, ov[k], 0, null);
            else dcWrite(d, path, dcRead(m, path), dt, path === "t:position" ? shift : null);
        } catch (err) { console.warn("Dynamic Comp: " + d.name + " " + path + ": " + err.message); }
    }
    if (scope.text && keyed) {
        try {
            var dst = d.sourceText;
            if (dst) dcWrite(d, "s:text", dcRead(m, "s:text"), dt, null);
            var tk = ["a:text", "a:fontSize", "a:fillColor"];
            for (var q = 0; q < tk.length; q++) if (ov[key0 + "|" + tk[q]]) dcWrite(d, tk[q], ov[key0 + "|" + tk[q]], 0, null);
        } catch (err) { console.warn("Dynamic Comp: text of " + d.name + ": " + err.message); }
    }
    if (scope.effects) {
        var mf = dcFxList(m), df = dcFxList(d);
        var same = 0;
        while (same < mf.length && same < df.length && df[same].matchName === mf[same].matchName) same++;
        for (var r = df.length - 1; r >= same; r--) df[r].remove();
        for (var a = same; a < mf.length; a++) d.addEffect(mf[a].matchName);
        df = dcFxList(d);
        for (var e = 0; e < mf.length && e < df.length; e++) {
            try { df[e].enabled = mf[e].enabled; } catch (err) { /* read-only */ }
            var n = mf[e].numProperties || 0;
            for (var j = 1; j <= n; j++) {
                var fp = "fx:" + (e + 1) + ":" + j;
                try {
                    if (ov[key0 + "|" + fp]) dcWrite(d, fp, ov[key0 + "|" + fp], 0, null);
                    else dcWrite(d, fp, dcRead(m, fp), dt, null);
                } catch (err) { /* parameter that cannot be written (layer link, etc.) */ }
            }
        }
    }
    if (scope.masks) dcSyncMasks(m, d);
    if (scope.timing) {
        dcSetTiming(d, m.inPoint + dt, m.outPoint + dt);
        try { d.enabled = m.enabled; } catch (err) { /* read-only */ }
    }
    if (scope.names) d.name = m.name + " [" + I.name + "]";
    try { if (d.threeD !== m.threeD) d.threeD = m.threeD; } catch (err) { /* read-only */ }
}
function dcSyncMasks(m, d) {
    var mm = bxMasks(m), dm = bxMasks(d);
    if (!mm.length && !dm.length) return;
    for (var j = dm.length - 1; j >= mm.length; j--) dm[j].remove();
    for (var a = dm.length; a < mm.length; a++) d.addMask(bxNormPath(mm[a].path));
    dm = bxMasks(d);
    for (var i = 0; i < mm.length && i < dm.length; i++) {
        var src = mm[i], dst = dm[i];
        try { if (!bxSamePath(bxNormPath(src.path), bxNormPath(dst.path))) dst.path = bxNormPath(src.path); } catch (err) { /* animated path */ }
        var f = ["mode", "feather", "expansion", "opacity", "inverted"];
        for (var q = 0; q < f.length; q++) { try { if (src[f[q]] !== undefined) dst[f[q]] = dcClone(src[f[q]]); } catch (err) { /* field missing */ } }
    }
}
// make sure every master layer has its copy, drop copies of removed layers, rebuild hierarchy, copy the data
function dcSyncInstance(c, iid, scope) {
    var is = dcInstances(), ms = dcMasters();
    var I = is[iid];
    if (!I) return 0;
    var M = ms[I.master];
    if (!M) throw new Error("The master of " + I.name + " was deleted.");
    var ctrl = dcFind(c, I.ctrl);
    if (!ctrl) throw new Error("The controller null of " + I.name + " is gone: delete or make the instance unique.");
    // prune master layers that were deleted from the composition
    var alive = M.layers.filter(function (id) { return !!dcFind(c, id); });
    if (alive.length !== M.layers.length) { M.layers = alive; dcStore(DC_M, ms); }
    var ml = dcMasterLayers(c, M);
    var created = 0, removed = 0;
    var mk = Object.keys(I.map);
    for (var i = 0; i < mk.length; i++) {
        if (M.layers.indexOf(mk[i]) < 0) {
            var gone = dcFind(c, I.map[mk[i]]);
            if (gone) gone.remove();
            delete I.map[mk[i]];
            removed++;
        }
    }
    for (var j = 0; j < ml.length; j++) {
        var id = String(ml[j].id);
        if (!I.map[id] || !dcFind(c, I.map[id])) {
            var dup = ml[j].duplicate();
            I.map[id] = String(dup.id);
            try { dup.moveTo(ctrl.index + 1); } catch (err) { /* keep where duplicate() put it */ }
            created++;
        }
    }
    // hierarchy: copies of child layers follow the copies of their parents, the rest hang from the controller
    for (var h = 0; h < ml.length; h++) {
        var d = dcFind(c, I.map[String(ml[h].id)]);
        var pid = dcParentId(ml[h]);
        var want = (pid && I.map[pid]) ? dcFind(c, I.map[pid]) : ctrl;
        if (dcParentId(d) !== String(want.id)) d.parent = want;
    }
    for (var s = 0; s < ml.length; s++) {
        var mid = String(ml[s].id);
        var pid2 = dcParentId(ml[s]);
        var isTop = !(pid2 && M.layers.indexOf(pid2) >= 0);
        dcSyncPair(ml[s], dcFind(c, I.map[mid]), mid, I, isTop, scope);
    }
    if (scope.names) ctrl.name = "DC " + I.name;
    I.synced = Date.now();
    is[iid] = I;
    dcStore(DC_I, is);
    return created + removed;
}
function dcBuildInstance(c, mid, name, off, dt) {
    var ms = dcMasters();
    var M = ms[mid];
    var ml = dcMasterLayers(c, M);
    if (!ml.length) throw new Error("The master has no layers in this composition.");
    var cen = dcCentroid(c, M, ml);
    var ctrl = c.layers.addNull(false);
    ctrl.name = "DC " + name;
    var A = ctrl.anchorPoint.value || [0, 0];
    var P0 = ctrl.position.value || [0, 0];
    var P = P0.slice();
    P[0] = cen[0] + off[0];
    P[1] = cen[1] + off[1];
    ctrl.position.setValue(P);
    dcSetTiming(ctrl, Math.min.apply(null, ml.map(function (l) { return l.inPoint; })) + dt,
                Math.max.apply(null, ml.map(function (l) { return l.outPoint; })) + dt);
    var iid = dcNextId("i");
    var map = {};
    for (var i = 0; i < ml.length; i++) map[String(ml[i].id)] = String(ml[i].duplicate().id);
    // order: the instance block on top, in master order, the controller above it
    for (var k = ml.length - 1; k >= 0; k--) dcFind(c, map[String(ml[k].id)]).moveToBeginning();
    ctrl.moveToBeginning();
    var is = dcInstances();
    // world = P + (local - A) for an unrotated, unscaled controller, so local = world + (A - centroid) - offset + offset
    is[iid] = {master: mid, name: name, ctrl: String(ctrl.id), map: map, dt: dt,
               add: [Number(A[0]) - cen[0], Number(A[1]) - cen[1]], overrides: {}, created: Date.now()};
    dcStore(DC_I, is);
    dcSyncInstance(c, iid, {transform: true, effects: true, text: true, masks: true, timing: true, names: true});
    return iid;
}
function dcCreateInstances() {
    var c = bxComp();
    dcCurMaster(true);
    var mid = dcSel.master;
    var M = dcMasters()[mid];
    var count = Math.max(1, Math.min(50, Math.round(dcNum(ui.get("dcCount"), 1))));
    var base = String(ui.get("dcInstName") || "").trim() || M.name;
    var off = [dcNum(ui.get("dcOffX"), 0), dcNum(ui.get("dcOffY"), 0)];
    var step = [dcNum(ui.get("dcStepX"), 0), dcNum(ui.get("dcStepY"), 0)];
    var dt0 = dcNum(ui.get("dcTimeOffset"), 0), dts = dcNum(ui.get("dcStepTime"), 0);
    var existing = Object.values(dcInstances()).filter(function (x) { return x.master === mid; }).length;
    var last = null;
    for (var n = 0; n < count; n++) {
        ui.progress(n / count, "Instance " + (n + 1) + " / " + count);
        var name = base + " " + (existing + n + 1);
        last = dcBuildInstance(c, mid, name, [off[0] + step[0] * n, off[1] + step[1] * n], dt0 + dts * n);
    }
    ui.progress(null);
    dcSel.instance = last;
    dcRefresh();
    dcMsg(count + " instance(s) of \"" + M.name + "\" created.");
}
function dcUpdateSelected() {
    var c = bxComp();
    dcCurInstance(true);
    var ch = dcSyncInstance(c, dcSel.instance, dcScope());
    dcRefresh();
    dcMsg("Instance updated" + (ch ? " (" + ch + " layer(s) added or removed)." : "."));
}
function dcUpdateAll() {
    var c = bxComp();
    var is = dcInstances(), ms = dcMasters();
    var ids = Object.keys(is).filter(function (k) { var M = ms[is[k].master]; return M && M.comp === c.name; });
    if (dcSel.master && ui.get("dcOnlyMaster")) ids = ids.filter(function (k) { return is[k].master === dcSel.master; });
    if (!ids.length) throw new Error("No instances in this composition.");
    var scope = dcScope(), bad = [];
    for (var i = 0; i < ids.length; i++) {
        ui.progress(i / ids.length, is[ids[i]].name);
        try { dcSyncInstance(c, ids[i], scope); } catch (err) { bad.push(is[ids[i]].name + ": " + err.message); }
    }
    ui.progress(null);
    dcRefresh();
    if (bad.length) ui.alert("Updated " + (ids.length - bad.length) + " of " + ids.length + ".\n" + bad.join("\n"));
    else dcMsg(ids.length + " instance(s) updated.");
}
function dcApplyTimeOffset() {
    var c = bxComp();
    dcCurInstance(true);
    var is = dcInstances();
    var I = is[dcSel.instance];
    var nd = dcNum(ui.get("dcTimeOffset"), 0);
    var delta = nd - (I.dt || 0);
    I.dt = nd;
    // overrides with keys move with the instance
    var ok = Object.keys(I.overrides || {});
    for (var i = 0; i < ok.length; i++) {
        var d = I.overrides[ok[i]];
        if (d.k) for (var j = 0; j < d.k.length; j++) d.k[j][0] += delta;
    }
    is[dcSel.instance] = I;
    dcStore(DC_I, is);
    var ctrl = dcFind(c, I.ctrl);
    if (ctrl) dcSetTiming(ctrl, ctrl.inPoint + delta, ctrl.outPoint + delta);
    dcSyncInstance(c, dcSel.instance, {transform: true, effects: true, text: true, masks: false, timing: true, names: false});
    dcRefresh();
}
function dcSelectInstance() {
    var c = bxComp(), I = dcCurInstance(true);
    dcSelectLayers(c, [String(I.ctrl)].concat(Object.values(I.map).map(String)));
}
function dcDetach() {
    var I = dcCurInstance(true);
    var is = dcInstances();
    delete is[dcSel.instance];
    dcStore(DC_I, is);
    dcSel.instance = null;
    dcRefresh();
    dcMsg("\"" + I.name + "\" is now plain layers; updates no longer reach it.");
}
function dcDeleteInstance() {
    var c = bxComp(), I = dcCurInstance(true);
    var ids = Object.values(I.map).map(String);
    for (var i = 0; i < ids.length; i++) { var l = dcFind(c, ids[i]); if (l) l.remove(); }
    var ctrl = dcFind(c, I.ctrl);
    if (ctrl) ctrl.remove();
    var is = dcInstances();
    delete is[dcSel.instance];
    dcStore(DC_I, is);
    dcSel.instance = null;
    dcRefresh();
}
function dcRenameInstance() {
    var c = bxComp();
    dcCurInstance(true);
    var name = String(ui.get("dcInstName") || "").trim();
    if (!name) throw new Error("Type the new name in Instance Name.");
    var is = dcInstances();
    is[dcSel.instance].name = name;
    dcStore(DC_I, is);
    dcSyncInstance(c, dcSel.instance, {transform: false, effects: false, text: false, masks: false, timing: false, names: true});
    dcRefresh();
}

// ---------------------------------------------------------------- overrides
function dcSlots(M, I) {
    var out = M.exposed.map(function (x) { return {key: x.layer + "|" + x.path, layer: x.layer, path: x.path, label: x.label, kind: x.kind}; });
    var ok = Object.keys(I.overrides || {});
    for (var i = 0; i < ok.length; i++) {
        if (out.some(function (s) { return s.key === ok[i]; })) continue;
        var p = ok[i].split("|");
        out.push({key: ok[i], layer: p[0], path: p[1], label: "(edited) " + p[1], kind: "data"});
    }
    return out;
}
function dcSlot(need) {
    var I = dcCurInstance(need);
    if (!I) return null;
    var M = dcMasters()[I.master];
    var s = dcSlots(M, I).filter(function (x) { return x.key === dcSel.slot; })[0];
    if (!s && need) throw new Error("Choose a property in the Overrides list.");
    return s ? {I: I, M: M, s: s} : null;
}
function dcHex(v) {
    if (typeof v === "string") return v.slice(0, 7);
    var h = function (x) { return Math.round(Math.max(0, Math.min(1, Number(x) || 0)) * 255).toString(16).padStart(2, "0"); };
    return "#" + h(v[0]) + h(v[1]) + h(v[2]);
}
function dcFromHex(hex, like) {
    var r = parseInt(hex.slice(1, 3), 16) / 255, g = parseInt(hex.slice(3, 5), 16) / 255, b = parseInt(hex.slice(5, 7), 16) / 255;
    if (typeof like === "string") return hex.slice(0, 7);
    var o = [r, g, b];
    if (Array.isArray(like) && like.length > 3) o.push(like[3]);
    return o;
}
function dcShowEditor(kind) {
    ui.setVisible("dcOvrText", kind === "text");
    ui.setVisible("dcOvrColor", kind === "color");
    ui.setVisible("dcOvrNumber", kind === "num" || kind === "bool");
    ui.setVisible("dcOvrVec", kind === "vec");
}
function dcInstLayer(c, I, layerId) { return dcFind(c, I.map[String(layerId)]); }
function dcOnSlot(id) {
    dcSel.slot = id;
    var c = bxComp();
    var r = dcSlot(false);
    if (!r) { dcShowEditor(""); return; }
    dcShowEditor(r.s.kind);
    var d = dcInstLayer(c, r.I, r.s.layer);
    if (!d) return;
    var cur = dcRead(d, r.s.path);
    var v = cur ? (cur.k ? cur.k[0][1] : cur.v) : null;
    if (cur && cur.k) {
        var p = dcProp(d, r.s.path);
        try { v = p.valueAtTime(c.time); } catch (err) { /* keep the first key */ }
    }
    if (v === null || v === undefined) return;
    if (r.s.kind === "text") ui.set("dcOvrText", String(v));
    else if (r.s.kind === "color") ui.set("dcOvrColor", dcHex(v));
    else if (r.s.kind === "num") ui.set("dcOvrNumber", Number(v));
    else if (r.s.kind === "bool") ui.set("dcOvrNumber", v ? 1 : 0);
    else if (r.s.kind === "vec") { ui.set("dcOvrX", Number(v[0])); ui.set("dcOvrY", Number(v[1])); }
    var o = (r.I.overrides || {})[r.s.key];
    ui.setText("dcOvrInfo", (o ? "Overridden" + (o.k ? " (animated, " + o.k.length + " keys)" : "") : "Follows the master") + ".");
}
function dcApplyOverride() {
    var c = bxComp();
    var r = dcSlot(true);
    if (r.s.kind === "data") throw new Error("Captured edits hold animation: edit the layer and capture again, or revert it.");
    var d = dcInstLayer(c, r.I, r.s.layer);
    if (!d) throw new Error("The instance copy of that layer is gone: update the instance.");
    var cur = dcRead(d, r.s.path) || {};
    var like = cur.k ? cur.k[0][1] : cur.v;
    var v;
    if (r.s.kind === "text") v = String(ui.get("dcOvrText"));
    else if (r.s.kind === "color") v = dcFromHex(ui.get("dcOvrColor"), like);
    else if (r.s.kind === "num") v = dcNum(ui.get("dcOvrNumber"), 0);
    else if (r.s.kind === "bool") v = dcNum(ui.get("dcOvrNumber"), 0) !== 0;
    else {
        v = Array.isArray(like) ? like.slice() : [0, 0];
        v[0] = dcNum(ui.get("dcOvrX"), 0);
        v[1] = dcNum(ui.get("dcOvrY"), 0);
    }
    var data = {v: v};
    if (cur.x) data.x = cur.x;
    var is = dcInstances();
    is[dcSel.instance].overrides = is[dcSel.instance].overrides || {};
    is[dcSel.instance].overrides[r.s.key] = data;
    dcStore(DC_I, is);
    dcWrite(d, r.s.path, data, 0, null);
    dcRefreshSlots();
    ui.setText("dcOvrInfo", "Overridden.");
}
function dcClearOverride() {
    var c = bxComp();
    var r = dcSlot(true);
    var is = dcInstances();
    delete is[dcSel.instance].overrides[r.s.key];
    dcStore(DC_I, is);
    dcSyncInstance(c, dcSel.instance, {transform: true, effects: true, text: true, masks: false, timing: false, names: false});
    dcRefreshSlots();
    dcOnSlot(dcSel.slot);
}
function dcClearAllOverrides() {
    var c = bxComp();
    dcCurInstance(true);
    var is = dcInstances();
    is[dcSel.instance].overrides = {};
    dcStore(DC_I, is);
    dcSyncInstance(c, dcSel.instance, {transform: true, effects: true, text: true, masks: false, timing: false, names: false});
    dcRefreshSlots();
}
// compare every synced property of the instance with what the master would give; differences become overrides
function dcCaptureOverrides() {
    var c = bxComp();
    dcCurInstance(true);
    var is = dcInstances(), I = is[dcSel.instance], M = dcMasters()[I.master];
    var ml = dcMasterLayers(c, M);
    var n = 0;
    I.overrides = I.overrides || {};
    for (var i = 0; i < ml.length; i++) {
        var mid = String(ml[i].id);
        var d = dcFind(c, I.map[mid]);
        if (!d) continue;
        var pid = dcParentId(ml[i]);
        var isTop = !(pid && M.layers.indexOf(pid) >= 0);
        var ps = dcPaths(ml[i]);
        for (var j = 0; j < ps.length; j++) {
            var path = ps[j].path, key = mid + "|" + path;
            var have = dcRead(d, path);
            if (!have) continue;
            var want = dcExpect(dcRead(ml[i], path), I.dt || 0, (path === "t:position" && isTop) ? I.add : null);
            var prev = I.overrides[key];
            if (!dcNear(dcStrip(have), want)) {
                if (!prev || !dcNear(dcStrip(prev), dcStrip(have))) n++;
                I.overrides[key] = have;
            }
        }
    }
    is[dcSel.instance] = I;
    dcStore(DC_I, is);
    dcRefreshSlots();
    dcMsg(n ? n + " edit(s) captured as overrides." : "No new edits found on this instance.");
}

// ---------------------------------------------------------------- library: serialise, rebuild, versions, JSON
function dcSerialize(c, M) {
    var ml = dcMasterLayers(c, M);
    var out = {name: M.name, comp: {width: c.width, height: c.height, frameRate: c.frameRate}, layers: [], exposed: dcClone(M.exposed)};
    for (var i = 0; i < ml.length; i++) {
        var l = ml[i];
        var rec = {id: String(l.id), type: l.type, name: l.name, parent: dcParentId(l), threeD: !!l.threeD,
                   inPoint: l.inPoint, outPoint: l.outPoint, enabled: l.enabled !== false, props: {}, effects: [], masks: []};
        if (dcIsText(l)) { rec.text = l.text; rec.fontSize = l.fontSize; }
        if (dcHasFill(l)) rec.fillColor = dcClone(l.fillColor);
        var extra = ["shape", "shapeType", "lightType", "width", "height"];
        for (var x = 0; x < extra.length; x++) { try { if (l[extra[x]] !== undefined && typeof l[extra[x]] !== "object") rec[extra[x]] = l[extra[x]]; } catch (err) { /* absent */ } }
        var tn = dcTNames(l);
        for (var t = 0; t < tn.length; t++) { var d = dcRead(l, "t:" + tn[t]); if (d) rec.props["t:" + tn[t]] = d; }
        if (dcKeyedText(l)) rec.props["s:text"] = dcRead(l, "s:text");
        var fl = dcFxList(l);
        for (var e = 0; e < fl.length; e++) {
            var fr = {matchName: fl[e].matchName, name: fl[e].name, enabled: fl[e].enabled !== false, props: []};
            for (var j = 1; j <= (fl[e].numProperties || 0); j++) {
                var fd = null;
                try { fd = dcRead(l, "fx:" + (e + 1) + ":" + j); } catch (err) { fd = null; }
                fr.props.push(fd);
            }
            rec.effects.push(fr);
        }
        var mk = bxMasks(l);
        for (var m = 0; m < mk.length; m++) {
            var mr = {path: bxNormPath(mk[m].path)};
            var f = ["mode", "feather", "expansion", "opacity", "inverted"];
            for (var q = 0; q < f.length; q++) { try { mr[f[q]] = dcClone(mk[m][f[q]]); } catch (err) { /* absent */ } }
            rec.masks.push(mr);
        }
        out.layers.push(rec);
    }
    return out;
}
function dcCreateLayer(c, rec, report) {
    var L = c.layers;
    var t = rec.type;
    try {
        if (t === "text") return L.addText(rec.text || rec.name);
        if (t === "null") return L.addNull(!!rec.threeD);
        if (t === "camera") return L.addCamera();
        if (t === "light") return L.addLight(rec.lightType || "point");
        if (t === "shape") return L.addShape(rec.shape || rec.shapeType || "square");
    } catch (err) { report.push(rec.name + ": " + err.message); }
    // footage, 3D models, particles and groups cannot be created by a script: reuse a layer of the same name, or a stand-in
    var same = null;
    try { same = L.byName ? L.byName(rec.name) : null; } catch (err) { same = null; }
    if (same && same.type === t) return same.duplicate();
    report.push(rec.name + " (" + t + "): stand-in null; replace it with the media");
    var n = L.addNull(!!rec.threeD);
    n.name = "[" + t + "] " + rec.name;
    return n;
}
function dcRebuild(c, data, sx, sy) {
    var report = [];
    var map = {};
    var made = [];
    for (var i = 0; i < data.layers.length; i++) {
        var rec = data.layers[i];
        var l = dcCreateLayer(c, rec, report);
        map[rec.id] = String(l.id);
        made.push([rec, l]);
    }
    for (var k = made.length - 1; k >= 0; k--) made[k][1].moveToBeginning();
    for (var j = 0; j < made.length; j++) {
        var r = made[j][0], l2 = made[j][1];
        if (l2.name.charAt(0) !== "[") l2.name = r.name;
        try { if (r.threeD && !l2.threeD) l2.threeD = true; } catch (err) { /* read-only */ }
        if (r.text !== undefined) { try { l2.text = r.text; l2.fontSize = r.fontSize; } catch (err) { report.push(r.name + ": text"); } }
        if (r.fillColor !== undefined) { try { l2.fillColor = r.fillColor; } catch (err) { /* no fill */ } }
        var pk = Object.keys(r.props);
        for (var q = 0; q < pk.length; q++) {
            var d = dcClone(r.props[pk[q]]);
            if (pk[q] === "t:position" && (sx !== 1 || sy !== 1) && !r.parent) {
                var sc = function (v) { var o = v.slice(); o[0] *= sx; o[1] *= sy; return o; };
                if (d.k) d.k = d.k.map(function (kv) { return [kv[0], sc(kv[1])]; }); else d.v = sc(d.v);
            }
            try { dcWrite(l2, pk[q], d, 0, null); } catch (err) { report.push(r.name + " " + pk[q] + ": " + err.message); }
        }
        for (var e = 0; e < r.effects.length; e++) {
            var fr = r.effects[e];
            var fxo = null;
            try { fxo = l2.addEffect(fr.matchName); } catch (err) { report.push(r.name + ": effect " + fr.name + " is not installed"); continue; }
            try { fxo.enabled = fr.enabled; } catch (err) { /* read-only */ }
            var idx = dcFxList(l2).length;
            for (var p = 0; p < fr.props.length; p++) {
                if (!fr.props[p]) continue;
                try { dcWrite(l2, "fx:" + idx + ":" + (p + 1), fr.props[p], 0, null); } catch (err) { /* parameter not writable */ }
            }
        }
        for (var m = 0; m < r.masks.length; m++) {
            try {
                var mo = l2.addMask(r.masks[m].path);
                var f = ["mode", "feather", "expansion", "opacity", "inverted"];
                for (var z = 0; z < f.length; z++) if (r.masks[m][f[z]] !== undefined) mo[f[z]] = r.masks[m][f[z]];
            } catch (err) { report.push(r.name + ": mask " + (m + 1)); }
        }
        try { dcSetTiming(l2, r.inPoint, r.outPoint); l2.enabled = r.enabled; } catch (err) { /* timing */ }
    }
    for (var h = 0; h < made.length; h++) {
        var rp = made[h][0].parent;
        if (rp && map[rp]) { try { made[h][1].parent = dcFind(c, map[rp]); } catch (err) { report.push(made[h][0].name + ": parent"); } }
    }
    return {map: map, report: report};
}
function dcLibrary() { return dcLoad(DC_L); }
function dcLibSave() {
    var c = bxComp(), M = dcCurMaster(true);
    var lib = dcLibrary();
    var key = String(ui.get("dcLibName") || "").trim() || M.name;
    var entry = lib[key] || {versions: []};
    entry.versions.push({time: Date.now(), note: String(ui.get("dcLibNote") || ""), data: dcSerialize(c, M)});
    while (entry.versions.length > DC_MAXVER) entry.versions.shift();
    lib[key] = entry;
    dcStore(DC_L, lib);
    dcSel.lib = key;
    dcSel.version = entry.versions.length - 1;
    dcRefresh();
    dcMsg("Saved \"" + key + "\" version " + entry.versions.length + ".");
}
function dcLibInsert() {
    var c = bxComp();
    var lib = dcLibrary();
    var entry = dcSel.lib ? lib[dcSel.lib] : null;
    if (!entry) throw new Error("Choose an entry in the Library list.");
    var vi = dcSel.version === null || dcSel.version === undefined ? entry.versions.length - 1 : dcSel.version;
    var v = entry.versions[Math.max(0, Math.min(entry.versions.length - 1, vi))];
    var data = v.data;
    var sx = 1, sy = 1;
    if (ui.get("dcLibFit") && data.comp && data.comp.width) { sx = c.width / data.comp.width; sy = c.height / data.comp.height; }
    var res = dcRebuild(c, data, sx, sy);
    if (ui.get("dcLibAsMaster")) {
        var ms = dcMasters();
        var id = dcNextId("m");
        var ids = data.layers.map(function (r) { return res.map[r.id]; });
        var ex = (data.exposed || []).filter(function (x) { return !!res.map[x.layer]; })
            .map(function (x) { var o = dcClone(x); o.layer = res.map[x.layer]; return o; });
        ms[id] = {name: data.name, comp: c.name, layers: ids, exposed: ex, created: Date.now(), library: dcSel.lib};
        dcStore(DC_M, ms);
        dcSel.master = id;
    }
    dcRefresh();
    if (res.report.length) ui.alert("Inserted \"" + dcSel.lib + "\" with notes:\n" + res.report.join("\n"));
    else dcMsg("Inserted \"" + dcSel.lib + "\".");
}
function dcLibDelete() {
    var lib = dcLibrary();
    if (!dcSel.lib || !lib[dcSel.lib]) throw new Error("Choose an entry in the Library list.");
    if (ui.get("dcLibDeleteVersion") && dcSel.version !== null && lib[dcSel.lib].versions.length > 1) {
        lib[dcSel.lib].versions.splice(dcSel.version, 1);
        dcSel.version = null;
    } else {
        delete lib[dcSel.lib];
        dcSel.lib = null;
        dcSel.version = null;
    }
    dcStore(DC_L, lib);
    dcRefresh();
}
function dcExportText() {
    var lib = dcLibrary();
    var entries = {};
    if (Math.round(dcNum(ui.get("dcExportScope"), 0)) === 0) {
        if (!dcSel.lib || !lib[dcSel.lib]) throw new Error("Choose an entry in the Library list, or export the whole library.");
        entries[dcSel.lib] = lib[dcSel.lib];
    } else entries = lib;
    return JSON.stringify({format: DC_FORMAT, version: 1, exported: Date.now(), entries: entries});
}
function dcImportObject(o) {
    if (!o || o.format !== DC_FORMAT || !o.entries) throw new Error("This is not a Dynamic Comp library file.");
    var lib = dcLibrary();
    var ks = Object.keys(o.entries), added = 0;
    for (var i = 0; i < ks.length; i++) {
        var src = o.entries[ks[i]];
        if (!src || !Array.isArray(src.versions)) continue;
        var dst = lib[ks[i]] || {versions: []};
        for (var j = 0; j < src.versions.length; j++) {
            var v = src.versions[j];
            if (!v || !v.data || !Array.isArray(v.data.layers)) continue;
            if (dst.versions.some(function (w) { return w.time === v.time && JSON.stringify(w.data) === JSON.stringify(v.data); })) continue;
            dst.versions.push(v);
            added++;
        }
        dst.versions.sort(function (a, b) { return a.time - b.time; });
        while (dst.versions.length > DC_MAXVER) dst.versions.shift();
        lib[ks[i]] = dst;
    }
    dcStore(DC_L, lib);
    dcRefresh();
    dcMsg(added + " version(s) imported.");
}
function dcCopyJson() { clipboard.writeText(dcExportText()); dcMsg("Library JSON copied to the clipboard."); }
function dcPasteJson() {
    var t = clipboard.readText();
    var o = null;
    try { o = JSON.parse(t); } catch (err) { throw new Error("The clipboard does not hold JSON."); }
    dcImportObject(o);
}
function dcImportFile() {
    var f = files.pick({types: ["json", "txt"]});
    if (!f) return;
    var o = null;
    try { o = f.json(); } catch (err) { throw new Error(f.name + " is not valid JSON."); }
    dcImportObject(o);
}

// ---------------------------------------------------------------- panel state
function dcRefreshSlots() {
    var I = dcCurInstance(false);
    if (!I) { ui.setItems("dcSlotList", []); dcShowEditor(""); return; }
    var M = dcMasters()[I.master];
    if (!M) { ui.setItems("dcSlotList", []); return; }
    var c = null;
    try { c = bxComp(); } catch (err) { c = null; }
    var items = dcSlots(M, I).slice(0, 200).map(function (s) {
        var o = (I.overrides || {})[s.key];
        var det = o ? "override" : "master";
        if (o && o.v !== undefined && s.kind === "text") det = "override: " + String(o.v).slice(0, 40);
        return {id: s.key, label: s.label, detail: det};
    });
    ui.setItems("dcSlotList", items);
}
function dcRefresh() {
    var c = null;
    try { c = app.project && app.project.activeItem; } catch (err) { c = null; }
    var ms = dcMasters(), is = dcInstances();
    var mk = Object.keys(ms);
    var here = c ? mk.filter(function (k) { return ms[k].comp === c.name; }) : [];
    if (dcSel.master && !ms[dcSel.master]) dcSel.master = null;
    if (dcSel.instance && !is[dcSel.instance]) dcSel.instance = null;
    ui.setItems("dcMasterList", here.map(function (k) {
        var n = Object.values(is).filter(function (x) { return x.master === k; }).length;
        return {id: k, label: ms[k].name, detail: ms[k].layers.length + " layer(s), " + n + " instance(s), " + ms[k].exposed.length + " exposed"};
    }));
    var M = dcSel.master ? ms[dcSel.master] : null;
    ui.setText("dcMasterInfo", c ? (M ? "Master \"" + M.name + "\" in " + M.comp + "." : here.length + " master(s) in " + c.name + ".")
                                 : "Open a composition.");
    ui.setItems("dcPropList", (c && M) ? dcPropItems(c, M) : []);
    ui.setItems("dcExposedList", M ? M.exposed.map(function (x) { return {id: x.layer + "|" + x.path, label: x.label, detail: x.kind}; }) : []);
    var ik = Object.keys(is).filter(function (k) { return M ? is[k].master === dcSel.master : (c && ms[is[k].master] && ms[is[k].master].comp === c.name); });
    ui.setItems("dcInstList", ik.map(function (k) {
        var I = is[k];
        var no = Object.keys(I.overrides || {}).length;
        return {id: k, label: I.name, detail: "offset " + (I.dt || 0) + " s, " + no + " override(s)" + (I.synced ? ", updated " + dcFmtTime(I.synced) : "")};
    }));
    var lib = dcLibrary();
    ui.setItems("dcLibList", Object.keys(lib).sort().map(function (k) {
        var v = lib[k].versions;
        return {id: k, label: k, detail: v.length + " version(s), last " + dcFmtTime(v[v.length - 1].time)};
    }));
    var e = dcSel.lib ? lib[dcSel.lib] : null;
    ui.setItems("dcVerList", e ? e.versions.map(function (v, i) {
        return {id: String(i), label: "v" + (i + 1) + " " + dcFmtTime(v.time), detail: (v.note || "") + " (" + v.data.layers.length + " layer(s))"};
    }).reverse() : []);
    dcRefreshSlots();
}
function dcOpened() { dcShowEditor(""); dcRefresh(); }
function dcOnMaster(id) { dcSel.master = id; dcSel.instance = null; dcSel.prop = null; dcSel.exposed = null; dcRefresh(); var M = dcCurMaster(false); if (M) ui.set("dcMasterName", M.name); }
function dcOnProp(id) { dcSel.prop = id; }
function dcOnExposed(id) { dcSel.exposed = id; }
function dcOnInstance(id) {
    dcSel.instance = id;
    dcSel.slot = null;
    var I = dcCurInstance(false);
    if (I) {
        if (!dcSel.master) dcSel.master = I.master;
        ui.set("dcInstName", I.name);
        ui.set("dcTimeOffset", I.dt || 0);
    }
    dcRefreshSlots();
    dcShowEditor("");
}
function dcOnLib(id) { dcSel.lib = id; dcSel.version = null; ui.set("dcLibName", id || ""); dcRefresh(); }
function dcOnVersion(id) { dcSel.version = id === null ? null : Number(id); }
// layer menu: master from the selection with an automatic name, then one instance to the right
function dcQuickMaster() {
    ui.set("dcMasterName", "");
    dcNewMaster();
}
"""


def _controls():
    T = lambda i, label, d="", ph="", **k: dict(id=i, type="text", label=label, default=d, placeholder=ph, **k)
    BT = lambda i, label, fn, st="secondary": dict(id=i, type="button", label=label, onClick=fn, style=st)
    RU = lambda i, label, d=0, unit="", step=0, **k: dict(id=i, type="ruler", label=label, default=d, unit=unit, step=step, **k)
    TG = lambda i, label, d: dict(id=i, type="toggle", label=label, default=d)
    L = lambda i, label, fn: dict(id=i, type="list", label=label, items=[], onSelect=fn)
    LB = lambda i, text: dict(id=i, type="label", text=text)
    ROW = lambda i, *ch: dict(id=i, type="row", children=list(ch))
    SEC = lambda i, title, *ch, collapsed=False: dict(id=i, type="section", title=title, collapsed=collapsed, children=list(ch))
    masters = SEC("dcTabMasters", "Masters",
        LB("dcMasterInfo", "Select layers and make them a master."),
        L("dcMasterList", "Masters in this composition", "dcOnMaster"),
        T("dcMasterName", "Master Name", "", "Name for a new master"),
        TG("dcAutoExpose", "Expose Texts and Colours Automatically", True),
        BT("dcNew", "New Master From Selected Layers", "dcNewMaster", "primary"),
        ROW("dcRowM1", BT("dcAdd", "Add Selected", "dcAddToMaster"), BT("dcRem", "Remove Selected", "dcRemoveFromMaster")),
        ROW("dcRowM2", BT("dcSelM", "Select Layers", "dcSelectMaster"), BT("dcRenM", "Rename", "dcRenameMaster"),
            BT("dcDelM", "Delete Master", "dcDeleteMaster", "danger")),
        SEC("dcSecExpose", "Exposed Properties",
            LB("dcExposeHelp", "Exposed properties can be set per instance in Overrides. * marks the exposed ones."),
            L("dcPropList", "Master Properties", "dcOnProp"),
            T("dcExposeLabel", "Label (optional)", "", "Shown in Overrides"),
            ROW("dcRowE1", BT("dcExp", "Expose", "dcExpose", "primary"), BT("dcAuto", "Auto: Texts and Colours", "dcAutoExpose")),
            L("dcExposedList", "Exposed", "dcOnExposed"),
            ROW("dcRowE2", BT("dcUp", "Move Up", "dcExposedUp"), BT("dcDown", "Move Down", "dcExposedDown"),
                BT("dcUnexp", "Remove", "dcUnexpose", "danger")),
            collapsed=True))
    instances = SEC("dcTabInst", "Instances",
        L("dcInstList", "Instances", "dcOnInstance"),
        T("dcInstName", "Instance Name", "", "Base name (numbered)"),
        ROW("dcRowI1", RU("dcOffX", "Offset X", 300, "px"), RU("dcOffY", "Offset Y", 0, "px")),
        RU("dcTimeOffset", "Time Offset", 0, "s", 0),
        dict(id="dcCount", type="slider", label="Count", min=1, max=20, step=1, default=1),
        SEC("dcSecArray", "Repeat Step (count above 1)",
            ROW("dcRowI2", RU("dcStepX", "Step X", 300, "px"), RU("dcStepY", "Step Y", 0, "px")),
            RU("dcStepTime", "Step Time", 0, "s"), collapsed=True),
        BT("dcCreate", "Create Instances", "dcCreateInstances", "primary"),
        SEC("dcSecSync", "Update",
            dict(id="dcSyncScope", type="choice", label="Copy From Master",
                 options=["Everything", "Transform and animation", "Effects and masks", "Text and colours"], default=0),
            TG("dcSyncTiming", "Copy In / Out Points", True),
            TG("dcOnlyMaster", "Update All: Only The Chosen Master", False),
            ROW("dcRowI3", BT("dcUpd", "Update Selected", "dcUpdateSelected"), BT("dcUpdAll", "Update All", "dcUpdateAll", "primary"))),
        ROW("dcRowI4", BT("dcTimeApply", "Apply Time Offset", "dcApplyTimeOffset"), BT("dcRenI", "Rename", "dcRenameInstance")),
        ROW("dcRowI5", BT("dcSelI", "Select Layers", "dcSelectInstance"), BT("dcDet", "Make Unique", "dcDetach"),
            BT("dcDelI", "Delete", "dcDeleteInstance", "danger")))
    overrides = SEC("dcTabOvr", "Overrides",
        LB("dcOvrHelp", "Choose an instance, then a property. Overrides survive updates from the master."),
        L("dcSlotList", "Properties of the chosen instance", "dcOnSlot"),
        T("dcOvrText", "Text", "", "", multiline=True, maxLength=10000),
        dict(id="dcOvrColor", type="color", label="Colour", default="#FFFFFF"),
        RU("dcOvrNumber", "Value", 0),
        ROW("dcOvrVec", RU("dcOvrX", "X", 0), RU("dcOvrY", "Y", 0)),
        LB("dcOvrInfo", ""),
        ROW("dcRowO1", BT("dcOvrSet", "Apply Override", "dcApplyOverride", "primary"), BT("dcOvrClr", "Back To Master", "dcClearOverride")),
        BT("dcCapture", "Capture Edits Made On The Instance", "dcCaptureOverrides"),
        BT("dcClrAll", "Clear All Overrides", "dcClearAllOverrides", "danger"))
    library = SEC("dcTabLib", "Library",
        L("dcLibList", "Library", "dcOnLib"),
        L("dcVerList", "Versions (newest first)", "dcOnVersion"),
        T("dcLibName", "Entry Name", "", "Defaults to the master name"),
        T("dcLibNote", "Version Note", "", "What changed"),
        BT("dcLibSaveB", "Save Chosen Master As New Version", "dcLibSave", "primary"),
        TG("dcLibAsMaster", "Insert As A Master", True),
        TG("dcLibFit", "Scale Positions To This Composition", True),
        BT("dcLibIns", "Insert Into This Composition", "dcLibInsert", "primary"),
        TG("dcLibDeleteVersion", "Delete Only The Chosen Version", True),
        BT("dcLibDel", "Delete", "dcLibDelete", "danger"),
        SEC("dcSecJson", "Share",
            dict(id="dcExportScope", type="choice", label="Export", options=["Chosen entry", "Whole library"], default=0),
            ROW("dcRowL1", BT("dcCopy", "Copy JSON", "dcCopyJson"), BT("dcPaste", "Paste JSON", "dcPasteJson")),
            BT("dcFile", "Import JSON File", "dcImportFile"), collapsed=True))
    return [dict(id="dcTabs", type="tabs", children=[masters, instances, overrides, library])]


def dynamic_comp():
    script = BX_JS + '\nvar BX_NAME = "BX Dynamic Comp";\nvar BX_KEY = "community.bxfx.dynamic-comp";\n' + DC_JS
    ui = {
        "panels": [{"id": "dcMain", "title": "BX Dynamic Comp", "icon": "layers", "placement": ["editor.panel"],
                    "onOpen": "dcOpened", "controls": _controls()}],
        "actions": [
            {"id": "dcOpen", "title": "Dynamic Comp", "placement": "editor.menu", "panel": "dcMain"},
            {"id": "dcQuick", "title": "Dynamic Comp: New Master From Selection", "placement": "layer.menu", "call": "dcQuickMaster"},
            {"id": "dcUpdAllA", "title": "Dynamic Comp: Update All Instances", "placement": "layer.menu", "call": "dcUpdateAll",
             "needsLayer": False},
            {"id": "dcBar", "title": "Dynamic Comp", "placement": "layer.toolbar", "icon": "layers", "panel": "dcMain"},
        ],
    }
    return fx("dynamic-comp", "BX Dynamic Comp", "Dynamic Comp", "Utility",
              "Reusable layer groups with per-instance content. A master is a set of layers; instances are linked"
              " copies hung from a controller null with their own position, time offset and overrides (text, colours,"
              " numbers, points, any effect parameter, or edits captured from the instance). Update pushes the"
              " master's keyframes, ease, expressions, effects, masks, text, timing and hierarchy into every instance"
              " and keeps the overrides. Library with versions and notes, JSON export / import through the clipboard"
              " or a file, rebuild in another composition.",
              [], [], kind="panel", script=script, ui=ui, permissions={"clipboard": True, "files": True})


EFFECTS.append(dynamic_comp())
