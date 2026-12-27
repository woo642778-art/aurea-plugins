// Panel runtime shim (aurea-plugins editor, batch 7, 2026-12-27).
// New work for the panel API adapter; see editor/batches/panel.md and
// host/patches/0010-panel-adapter.patch (which ships this file verbatim
// as shared/assets/panels/panel_shim.js).
//
// The host builds one QuickJS source per handler invocation:
//   panel_shim.js + __panelScript(){ <panel main.js>; return handlers }
//   and panelMain dispatch (this file's
//   panelMain is called by the host with (payload, am)).
// Top-level code in main.js only defines functions, so the globals below
// can be installed before it runs; state is bound in panelMain.
//
// Model: a synchronous mirror of the comp snapshot in the payload.
// Scripts read/write AE-style objects (app.project.activeItem, layers,
// properties with keyframes, effects); mutations are recorded as ops
// and committed to the host at endUndoGroup depth 0, before any
// scene-dependent side effect (renderFrame/export/save), and at handler
// end. A throwing handler discards uncommitted ops, which is what makes
// beginUndoGroup/endUndoGroup an atomic undo step on the host.
// Units follow the scripts (AE conventions): seconds, position px,
// scale/opacity percent, rotation degrees, colours [r,g,b] 0..1 or
// "#rrggbb" depending on the property (both accepted on write).

var __panel = {
    am: null, payload: null, values: {}, ops: [], undoDepth: 0,
    layers: [], byId: {}, tempSeq: 0, selection: [], timeMs: 0,
    comp: null, project: null, committed: 0, nowMs: 0
};

function __pCall(name, args) {
    if (!__panel.am || !__panel.am.panel || !__panel.am.panel[name])
        throw new Error("panel host call unavailable: " + name);
    return __panel.am.panel[name].apply(null, args || []);
}
function __pOp(op) { __panel.ops.push(op); }
function __pClone(v) {
    if (v === null || v === undefined) return v;
    return JSON.parse(JSON.stringify(v));
}
function __pNum(v, dflt) {
    var n = Number(v);
    return isFinite(n) ? n : (dflt || 0);
}
function __pColorArray(v) {
    if (Array.isArray(v)) return [__pNum(v[0]), __pNum(v[1]), __pNum(v[2])];
    if (typeof v === "string") {
        var h = v.replace("#", "");
        if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
        if (h.length >= 6) return [parseInt(h.substr(0, 2), 16) / 255,
            parseInt(h.substr(2, 2), 16) / 255,
            parseInt(h.substr(4, 2), 16) / 255];
    }
    return [0, 0, 0];
}
function __pColorHex(v) {
    var a = __pColorArray(v), out = "#";
    for (var i = 0; i < 3; i++) {
        var s = Math.round(Math.max(0, Math.min(1, a[i])) * 255).toString(16);
        out += (s.length < 2 ? "0" : "") + s;
    }
    return out;
}

// ---------------------------------------------------------------- commit
function __pCommit() {
    if (!__panel.ops.length && !__panel.selectionDirty && !__panel.timeDirty)
        return;
    var result = __pCall("commit", [{
        ops: __panel.ops,
        selection: __panel.selection.slice(),
        timeMs: Math.round(__panel.timeMs)
    }]) || {};
    __panel.ops = [];
    __panel.selectionDirty = false;
    __panel.timeDirty = false;
    __panel.committed++;
    var map = result.idMap || {};
    for (var temp in map) {
        var layer = __panel.byId[temp];
        if (!layer) continue;
        delete __panel.byId[temp];
        layer.__data.id = map[temp];
        __panel.byId[map[temp]] = layer;
        __panel.selection = __panel.selection.map(function (id) {
            return String(id) === String(temp) ? map[temp] : id;
        });
        __panel.layers.forEach(function (l) {
            if (String(l.__data.parentId) === String(temp))
                l.__data.parentId = map[temp];
        });
    }
}
function __pFlushForSideEffect() { __pCommit(); }

// ------------------------------------------------------------ properties
// A property mirrors {value, keys:[{tMs,v,interp,easeIn,easeOut}],
// expression, expressionEnabled}. owner = layer mirror, path identifies
// the host slot ("position", "effect:2:amount", "prop:size", ...).
function __pProperty(owner, path, data, kind) {
    data = data || {};
    var prop = {
        __owner: owner, __path: path, __kind: kind || "number",
        __value: data.value, __keys: __pClone(data.keys || []),
        expression: data.expression || "",
        expressionEnabled: !!data.expressionEnabled
    };
    function norm(v) {
        if (prop.__kind === "color") return __pColorArray(v);
        if (Array.isArray(v)) return v.map(function (x) { return __pNum(x); });
        if (typeof v === "boolean" || typeof v === "string") return v;
        return __pNum(v);
    }
    function sendKeys() {
        __pOp({op: "keys", id: owner.__data.id, prop: path,
               keys: __pClone(prop.__keys)});
    }
    Object.defineProperty(prop, "value", {
        get: function () { return prop.valueAtTime(__panel.timeMs / 1000); },
        set: function (v) { prop.setValue(v); }
    });
    Object.defineProperty(prop, "numKeys", {
        get: function () { return prop.__keys.length; }
    });
    prop.setValue = function (v) {
        v = norm(v);
        if (prop.__keys.length) { prop.setValueAtTime(__panel.timeMs / 1000, v); return; }
        prop.__value = v;
        __pOp({op: "value", id: owner.__data.id, prop: path, value: __pClone(v),
               timeMs: Math.round(__panel.timeMs)});
    };
    prop.valueAtTime = function (t) {
        var tMs = __pNum(t) * 1000, keys = prop.__keys;
        if (!keys.length) return __pClone(prop.__value);
        if (tMs <= keys[0].tMs) return __pClone(keys[0].v);
        for (var i = 1; i < keys.length; i++) {
            if (tMs <= keys[i].tMs) {
                var a = keys[i - 1], b = keys[i];
                if (b.interp === "hold" || a.interp === "hold")
                    return __pClone(a.v);
                var u = (tMs - a.tMs) / Math.max(1, b.tMs - a.tMs);
                var e = __pEase(u, a.easeOut, b.easeIn, b.interp);
                return __pLerpValue(a.v, b.v, e);
            }
        }
        return __pClone(keys[keys.length - 1].v);
    };
    prop.setValueAtTime = function (t, v) {
        var tMs = Math.round(__pNum(t) * 1000);
        v = norm(v);
        var found = null;
        prop.__keys.forEach(function (k) { if (k.tMs === tMs) found = k; });
        if (found) found.v = v;
        else {
            prop.__keys.push({tMs: tMs, v: v, interp: "bezier",
                              easeIn: null, easeOut: null});
            prop.__keys.sort(function (a, b) { return a.tMs - b.tMs; });
        }
        sendKeys();
    };
    prop.setValuesAtTimes = function (times, values) {
        for (var i = 0; i < times.length; i++)
            prop.setValueAtTime(times[i], values[i]);
    };
    prop.keyTime = function (i) {
        var k = prop.__keys[i - 1];
        if (!k) throw new Error("no keyframe " + i);
        return k.tMs / 1000;
    };
    prop.keyValue = function (i) {
        var k = prop.__keys[i - 1];
        if (!k) throw new Error("no keyframe " + i);
        return __pClone(k.v);
    };
    prop.nearestKeyIndex = function (t) {
        var tMs = __pNum(t) * 1000, best = 0, dist = Infinity;
        prop.__keys.forEach(function (k, i) {
            var d = Math.abs(k.tMs - tMs);
            if (d < dist) { dist = d; best = i; }
        });
        return best + 1;
    };
    prop.removeKey = function (i) {
        if (!prop.__keys[i - 1]) throw new Error("no keyframe " + i);
        prop.__keys.splice(i - 1, 1);
        sendKeys();
    };
    prop.setTemporalEaseAtKey = function (i, easeIn, easeOut) {
        var k = prop.__keys[i - 1];
        if (!k) throw new Error("no keyframe " + i);
        k.easeIn = __pEaseNorm(easeIn);
        k.easeOut = __pEaseNorm(easeOut);
        if (k.interp === "linear") k.interp = "bezier";
        sendKeys();
    };
    prop.keyInTemporalEase = function (i) {
        var k = prop.__keys[i - 1];
        return k && k.easeIn ? __pClone(k.easeIn) : [{speed: 0, influence: 33.333}];
    };
    prop.keyOutTemporalEase = function (i) {
        var k = prop.__keys[i - 1];
        return k && k.easeOut ? __pClone(k.easeOut) : [{speed: 0, influence: 33.333}];
    };
    prop.setInterpolationTypeAtKey = function (i, type) {
        var k = prop.__keys[i - 1];
        if (!k) throw new Error("no keyframe " + i);
        k.interp = __pInterpNorm(type);
        sendKeys();
    };
    prop.setInterpolation = function (type) {
        prop.__keys.forEach(function (k) { k.interp = __pInterpNorm(type); });
        sendKeys();
    };
    // Expression writes are recorded; the host stores them on the
    // property node (not evaluated yet - see batches/panel.md stubs).
    var expr = prop.expression, exprOn = prop.expressionEnabled;
    Object.defineProperty(prop, "expression", {
        get: function () { return expr; },
        set: function (v) {
            expr = String(v || "");
            __pOp({op: "expression", id: owner.__data.id, prop: path,
                   expression: expr, enabled: exprOn});
        }
    });
    Object.defineProperty(prop, "expressionEnabled", {
        get: function () { return exprOn; },
        set: function (v) {
            exprOn = !!v;
            __pOp({op: "expression", id: owner.__data.id, prop: path,
                   expression: expr, enabled: exprOn});
        }
    });
    return prop;
}
function __pInterpNorm(type) {
    var t = String(type || "bezier").toLowerCase();
    if (t.indexOf("hold") >= 0 || t === "3") return "hold";
    if (t.indexOf("linear") >= 0 || t === "1") return "linear";
    return "bezier";
}
function __pEaseNorm(ease) {
    if (ease === null || ease === undefined) return null;
    if (typeof ease === "number")
        return [{speed: 0, influence: Math.max(0, Math.min(100, ease * 100))}];
    if (Array.isArray(ease)) return ease.map(function (e) {
        return {speed: __pNum(e && e.speed),
                influence: __pNum(e && e.influence, 33.333)};
    });
    return [{speed: __pNum(ease.speed),
             influence: __pNum(ease.influence, 33.333)}];
}
function __pEase(u, easeOut, easeIn, interp) {
    if (interp === "linear" || (!easeOut && !easeIn)) return u;
    var x1 = easeOut && easeOut[0] ? easeOut[0].influence / 100 : 0.42;
    var x2 = 1 - (easeIn && easeIn[0] ? easeIn[0].influence / 100 : 0.58);
    // Cubic bezier (x1,0,x2,1) solved by bisection; matches the host's
    // cubicBezier easing conversion in PanelOps.
    var lo = 0, hi = 1, t = u;
    for (var i = 0; i < 24; i++) {
        var x = 3 * (1 - t) * (1 - t) * t * x1 +
                3 * (1 - t) * t * t * x2 + t * t * t;
        if (x < u) lo = t; else hi = t;
        t = (lo + hi) / 2;
    }
    return 3 * (1 - t) * t * t + t * t * t;
}
function __pLerpValue(a, b, u) {
    if (Array.isArray(a) && Array.isArray(b))
        return a.map(function (x, i) { return x + (__pNum(b[i], x) - x) * u; });
    if (typeof a === "number" && typeof b === "number")
        return a + (b - a) * u;
    return u < 1 ? __pClone(a) : __pClone(b);
}

// ---------------------------------------------------------------- effects
function __pEffect(owner, data, index) {
    var fx = {__owner: owner, __data: data, __index: index};
    Object.defineProperty(fx, "name", {
        get: function () { return data.name; },
        set: function (v) {
            data.name = String(v);
            __pOp({op: "effectField", id: owner.__data.id, index: fx.__index,
                   field: "name", value: data.name});
        }
    });
    Object.defineProperty(fx, "matchName", {
        get: function () { return data.id; }
    });
    Object.defineProperty(fx, "enabled", {
        get: function () { return data.enabled !== false; },
        set: function (v) {
            data.enabled = !!v;
            __pOp({op: "effectField", id: owner.__data.id, index: fx.__index,
                   field: "enabled", value: data.enabled});
        }
    });
    fx.property = function (id) {
        var param = (data.params || {})[id];
        if (!param) {
            // Match by display name as a fallback (AE allows both).
            for (var key in data.params || {})
                if (data.params[key].name === id) { id = key; param = data.params[key]; break; }
        }
        if (!param) throw new Error("effect has no property " + id);
        if (!param.__prop)
            param.__prop = __pProperty(owner, "effect:" + fx.__index + ":" + id,
                                       param, param.type);
        return param.__prop;
    };
    fx.remove = function () {
        var i = owner.__data.effects.indexOf(data);
        if (i < 0) return;
        owner.__data.effects.splice(i, 1);
        __pReindexEffects(owner);
        __pOp({op: "removeEffect", id: owner.__data.id, index: i});
    };
    fx.duplicate = function () {
        var i = owner.__data.effects.indexOf(data);
        var copy = __pClone(data);
        owner.__data.effects.splice(i + 1, 0, copy);
        __pReindexEffects(owner);
        __pOp({op: "duplicateEffect", id: owner.__data.id, index: i});
        return owner.__effectObjects[i + 1];
    };
    return fx;
}
function __pReindexEffects(owner) {
    owner.__effectObjects = owner.__data.effects.map(function (data, i) {
        var fx = __pEffect(owner, data, i);
        for (var key in data.params || {}) delete data.params[key].__prop;
        return fx;
    });
}

// ----------------------------------------------------------------- layers
var __pTransformKinds = {
    position: "vec", scale: "vec", rotation: "number", opacity: "number",
    anchorPoint: "vec", skew: "vec", tilt: "vec"
};
function __pLayer(data) {
    var layer = {__data: data, __props: {}, __effectObjects: []};
    __panel.byId[data.id] = layer;
    function field(name, get, set) {
        Object.defineProperty(layer, name, {get: get, set: set,
                                            enumerable: true});
    }
    function stored(name, hostField, conv) {
        field(name,
            function () { return data[name]; },
            function (v) {
                data[name] = conv ? conv(v) : v;
                __pOp({op: "layerField", id: data.id,
                       field: hostField || name, value: __pClone(data[name])});
            });
    }
    field("id", function () { return data.id; });
    field("index", function () { return __panel.layers.indexOf(layer) + 1; });
    stored("name");
    field("type", function () { return data.type; });
    field("kind", function () { return data.kind; });
    stored("inPoint", "inPoint", function (v) { return __pNum(v); });
    stored("outPoint", "outPoint", function (v) { return __pNum(v); });
    stored("startTime", "startTime", function (v) { return __pNum(v); });
    field("duration", function () { return data.outPoint - data.inPoint; },
        function (v) { layer.outPoint = data.inPoint + __pNum(v); });
    field("selected",
        function () { return __panel.selection.indexOf(data.id) >= 0; },
        function (v) {
            var i = __panel.selection.indexOf(data.id);
            if (v && i < 0) __panel.selection.push(data.id);
            if (!v && i >= 0) __panel.selection.splice(i, 1);
            __panel.selectionDirty = true;
        });
    field("enabled",
        function () { return !data.hidden; },
        function (v) {
            data.hidden = !v;
            __pOp({op: "layerField", id: data.id, field: "hidden",
                   value: data.hidden});
        });
    stored("locked", "locked", function (v) { return !!v; });
    stored("blendMode", "blendMode", function (v) { return String(v); });
    stored("adjustment", "adjustment", function (v) { return !!v; });
    stored("guideLayer", "guide", function (v) { return !!v; });
    stored("label", "label", function (v) { return String(v); });
    stored("labelColor", "labelColor", function (v) { return v; });
    stored("stretch", "stretch", function (v) { return __pNum(v, 100); });
    stored("threeD", "threeD", function (v) { return !!v; });
    field("nullLayer", function () { return data.type === "null"; });
    field("camera", function () {
        return data.type === "camera" ? layer : null;
    });
    field("parent",
        function () {
            return data.parentId !== null && data.parentId !== undefined
                ? (__panel.byId[data.parentId] || null) : null;
        },
        function (v) {
            data.parentId = v ? v.__data.id : null;
            __pOp({op: "layerField", id: data.id, field: "parentId",
                   value: data.parentId});
        });
    field("width", function () { return data.width; });
    field("height", function () { return data.height; });
    field("source", function () { return data.source || null; });
    field("shape", function () {
        return data.type === "shape" ? (data.shape || {type: "shape"}) : null;
    });
    field("audioLevels", function () {
        return data.type === "audio" ? (data.audioLevels || [0, 0]) : null;
    });
    field("audioLevel", function () {
        return data.type === "audio" ? (data.audioLevels || [0, 0]) : null;
    });
    // Text conveniences (scripts assign these directly).
    stored("text", "text", function (v) { return String(v); });
    stored("fontSize", "fontSize", function (v) { return __pNum(v); });
    stored("font", "font", function (v) { return String(v); });
    field("fillColor",
        function () { return __pColorProp(layer, "fillColor"); },
        function (v) {
            data.fillColor = __pColorHex(v);
            __pOp({op: "layerField", id: data.id, field: "fillColor",
                   value: data.fillColor});
        });
    field("strokeColor",
        function () { return __pColorProp(layer, "strokeColor"); },
        function (v) {
            data.strokeColor = __pColorHex(v);
            __pOp({op: "layerField", id: data.id, field: "strokeColor",
                   value: data.strokeColor});
        });
    // Transform + named properties.
    ["position", "scale", "rotation", "opacity", "anchorPoint",
     "skew", "tilt"].forEach(function (name) {
        field(name, function () {
            if (!layer.__props[name])
                layer.__props[name] = __pProperty(
                    layer, name, (data.transform || {})[name],
                    __pTransformKinds[name]);
            return layer.__props[name];
        });
    });
    field("sourceText", function () {
        if (!layer.__props.sourceText)
            layer.__props.sourceText = __pProperty(
                layer, "sourceText", {value: data.text || ""}, "string");
        return layer.__props.sourceText;
    });
    layer.property = function (name) {
        var aliases = {Position: "position", Scale: "scale",
                       Rotation: "rotation", Opacity: "opacity",
                       "Anchor Point": "anchorPoint",
                       "Source Text": "sourceText"};
        if (aliases[name]) return layer[aliases[name]];
        if (name === "Mask Path" || name === "maskPath") {
            var mask = (data.masks || [])[0];
            if (!mask) throw new Error("layer has no mask");
            return mask.__pathProp || (mask.__pathProp = __pProperty(
                layer, "mask:0:path", {value: mask.path}, "path"));
        }
        var param = (data.props || {})[name];
        if (!param) throw new Error("layer has no property " + name);
        if (!layer.__props["prop:" + name])
            layer.__props["prop:" + name] =
                __pProperty(layer, "prop:" + name, param, param.type);
        return layer.__props["prop:" + name];
    };
    // Effects collection: 0-based array-like + numProperties (scripts
    // probe both conventions; see saEffects in the panel sources).
    field("effects", function () {
        var list = layer.__effectObjects.slice();
        list.numProperties = list.length;
        list.property = function (i) { return list[i - 1] || list[i]; };
        return list;
    });
    layer.effect = function (nameOrIndex) {
        if (typeof nameOrIndex === "number")
            return layer.__effectObjects[nameOrIndex - 1] ||
                   layer.__effectObjects[nameOrIndex] || null;
        for (var i = 0; i < data.effects.length; i++)
            if (data.effects[i].name === nameOrIndex ||
                data.effects[i].id === nameOrIndex)
                return layer.__effectObjects[i];
        return null;
    };
    layer.addEffect = function (key) {
        var def = __pCall("effectDef", [String(key)]);
        if (!def) throw new Error("unknown effect: " + key);
        var params = {};
        (def.params || []).forEach(function (p) {
            params[p.id] = {name: p.name || p.id, type: p.type || "number",
                            value: __pClone(p.default), keys: []};
        });
        var fxData = {id: def.id, name: def.name, enabled: true,
                      params: params};
        data.effects.push(fxData);
        __pReindexEffects(layer);
        __pOp({op: "addEffect", id: data.id, effectId: def.id,
               index: data.effects.length - 1});
        return layer.__effectObjects[data.effects.length - 1];
    };
    layer.duplicate = function () {
        var copyData = __pClone(data);
        copyData.id = --__panel.tempSeq;
        copyData.name = data.name + " copy";
        var copy = __pLayer(copyData);
        var at = __panel.layers.indexOf(layer);
        __panel.layers.splice(at + 1, 0, copy);
        __pOp({op: "duplicateLayer", id: data.id, tempId: copyData.id});
        return copy;
    };
    layer.remove = function () {
        var at = __panel.layers.indexOf(layer);
        if (at < 0) return;
        __panel.layers.splice(at, 1);
        delete __panel.byId[data.id];
        __panel.selection = __panel.selection.filter(function (id) {
            return id !== data.id;
        });
        __panel.selectionDirty = true;
        __pOp({op: "removeLayer", id: data.id});
    };
    layer.moveTo = function (index) {
        // Scripts pass a 1-based AE index (saPlaceAbove: ref.index).
        var to = Math.max(0, Math.min(__panel.layers.length - 1,
                                      Math.round(__pNum(index, 1)) - 1));
        var from = __panel.layers.indexOf(layer);
        if (from < 0 || from === to) return;
        __panel.layers.splice(from, 1);
        __panel.layers.splice(to, 0, layer);
        __pOp({op: "moveLayer", id: data.id, index: to});
    };
    layer.moveToBeginning = function () { layer.moveTo(1); };
    layer.moveToEnd = function () { layer.moveTo(__panel.layers.length); };
    layer.moveBefore = function (other) {
        if (other) layer.moveTo(other.index);
    };
    layer.addMarker = function (time, comment) {
        data.markers = data.markers || [];
        data.markers.push({tMs: Math.round(__pNum(time) * 1000),
                           comment: String(comment || ""), durationMs: 0});
        data.markers.sort(function (a, b) { return a.tMs - b.tMs; });
        __pOp({op: "markers", id: data.id, markers: __pClone(data.markers)});
    };
    layer.removeMarker = function (time) {
        var tMs = Math.round(__pNum(time) * 1000);
        data.markers = (data.markers || []).filter(function (m) {
            return m.tMs !== tMs;
        });
        __pOp({op: "markers", id: data.id, markers: __pClone(data.markers)});
    };
    field("markers", function () {
        return (data.markers || []).map(function (m) {
            return {time: m.tMs / 1000, comment: m.comment,
                    duration: (m.durationMs || 0) / 1000};
        });
    });
    field("marker", function () { return layer.markers; });
    layer.addMask = function () {
        data.masks = data.masks || [];
        var mask = {name: "Mask " + (data.masks.length + 1), mode: "add",
                    inverted: false, feather: [0, 0], opacity: 100,
                    expansion: 0,
                    path: {vertices: [], inTangents: [], outTangents: [],
                           closed: true}};
        data.masks.push(mask);
        __pOp({op: "masks", id: data.id, masks: __pClone(data.masks)});
        return __pMask(layer, mask);
    };
    field("masks", function () {
        var list = (data.masks || []).map(function (m) {
            return __pMask(layer, m);
        });
        list.numProperties = list.length;
        return list;
    });
    field("mask", function () { return layer.masks; });
    __pReindexEffects(layer);
    return layer;
}
function __pColorProp(layer, name) {
    var value = __pColorArray(layer.__data[name]);
    value.setValue = function (v) { layer[name] = v; };
    Object.defineProperty(value, "value", {
        get: function () { return __pColorArray(layer.__data[name]); }
    });
    return value;
}
function __pMask(owner, data) {
    var mask = {__data: data};
    ["name", "mode", "inverted", "feather", "opacity", "expansion"]
        .forEach(function (name) {
            Object.defineProperty(mask, name, {
                get: function () { return data[name]; },
                set: function (v) {
                    data[name] = v;
                    __pOp({op: "masks", id: owner.__data.id,
                           masks: __pClone(owner.__data.masks)});
                }
            });
        });
    Object.defineProperty(mask, "path", {
        get: function () { return data.path; },
        set: function (v) {
            data.path = v;
            __pOp({op: "masks", id: owner.__data.id,
                   masks: __pClone(owner.__data.masks)});
        }
    });
    mask.property = function (name) {
        if (name === "Mask Path" || name === "maskPath")
            return owner.property("Mask Path");
        throw new Error("mask has no property " + name);
    };
    mask.remove = function () {
        var i = owner.__data.masks.indexOf(data);
        if (i >= 0) owner.__data.masks.splice(i, 1);
        __pOp({op: "masks", id: owner.__data.id,
               masks: __pClone(owner.__data.masks)});
    };
    return mask;
}

// ------------------------------------------------------------------- comp
function __pAddLayer(kind, fields) {
    var comp = __panel.comp.__data;
    var data = {
        id: --__panel.tempSeq, kind: kind, type: fields.type || kind,
        name: fields.name || kind,
        inPoint: __panel.timeMs / 1000,
        outPoint: Math.max(comp.duration, __panel.timeMs / 1000 + 1),
        startTime: __panel.timeMs / 1000,
        hidden: false, locked: false, parentId: null, blendMode: "normal",
        adjustment: !!fields.adjustment, guideLayer: false, label: "",
        labelColor: null, stretch: 100, threeD: false,
        width: fields.width || comp.width, height: fields.height || comp.height,
        fillColor: fields.fillColor || "#ffffff",
        strokeColor: "#000000", text: fields.text || "",
        fontSize: fields.fontSize || 48, font: fields.font || "",
        source: null, shape: fields.shape || null,
        transform: {
            position: {value: [comp.width / 2, comp.height / 2, 0], keys: []},
            scale: {value: [100, 100], keys: []},
            rotation: {value: 0, keys: []},
            opacity: {value: 100, keys: []},
            anchorPoint: {value: [0, 0], keys: []},
            skew: {value: [0, 0], keys: []},
            tilt: {value: [0, 0], keys: []}
        },
        props: fields.props || {}, effects: [], masks: [], markers: []
    };
    var layer = __pLayer(data);
    __panel.layers.push(layer);
    __pOp({op: "addLayer", tempId: data.id, kind: kind,
           fields: __pClone(fields), layer: __pClone(data)});
    return layer;
}
function __pComp(data) {
    var comp = {__data: data};
    function field(name, get, set) {
        Object.defineProperty(comp, name, {get: get, set: set,
                                           enumerable: true});
    }
    function compField(name, hostField, conv) {
        field(name, function () { return data[name]; }, function (v) {
            data[name] = conv ? conv(v) : v;
            var fields = {};
            fields[hostField || name] = data[name];
            __pOp({op: "comp", fields: fields});
        });
    }
    compField("name", "name", String);
    compField("width", "width", function (v) { return Math.round(__pNum(v)); });
    compField("height", "height", function (v) { return Math.round(__pNum(v)); });
    compField("frameRate", "fps", function (v) { return __pNum(v, 30); });
    compField("duration", "durationMs",
              function (v) { return Math.round(__pNum(v) * 1000); });
    field("time", function () { return __panel.timeMs / 1000; },
        function (v) {
            __panel.timeMs = Math.round(__pNum(v) * 1000);
            __panel.timeDirty = true;
        });
    field("numLayers", function () { return __panel.layers.length; });
    field("allLayers", function () { return __panel.layers.slice(); });
    field("selectedLayers", function () {
        return __panel.layers.filter(function (l) { return l.selected; });
    });
    field("layers", function () {
        var list = __panel.layers.slice();
        list.toArray = function () { return __panel.layers.slice(); };
        list.addSolid = function (color, name, width, height) {
            return __pAddLayer("solid", {
                type: "shape", name: name || "Solid",
                width: width, height: height,
                fillColor: __pColorHex(color),
                shape: {type: "rect"}});
        };
        list.addShape = function (name) {
            return __pAddLayer("shape", {type: "shape",
                name: name || "Shape Layer", shape: {type: "rect"}});
        };
        list.addText = function (text) {
            return __pAddLayer("text", {type: "text",
                name: String(text || "Text").substr(0, 40),
                text: String(text || "")});
        };
        list.addNull = function () {
            return __pAddLayer("null", {type: "null", name: "Null"});
        };
        list.addCamera = function (name) {
            return __pAddLayer("camera", {type: "camera",
                name: name || "Camera",
                props: {fov: {type: "number", value: 60, keys: []}}});
        };
        list.addLight = function (name) {
            return __pAddLayer("light", {type: "light",
                name: name || "Light",
                props: {intensity: {type: "number", value: 1, keys: []},
                        color: {type: "color", value: [1, 1, 1], keys: []}}});
        };
        list.addAdjustment = function (name) {
            var layer = __pAddLayer("solid", {type: "shape",
                name: name || "Adjustment", adjustment: true,
                shape: {type: "rect"}});
            return layer;
        };
        return list;
    });
    comp.layer = function (indexOrName) {
        if (typeof indexOrName === "number")
            return __panel.layers[indexOrName - 1] || null;
        for (var i = 0; i < __panel.layers.length; i++)
            if (__panel.layers[i].name === indexOrName)
                return __panel.layers[i];
        return null;
    };
    field("markers", function () {
        return (data.markers || []).map(function (m) {
            return {time: m.tMs / 1000, comment: m.comment,
                    duration: (m.durationMs || 0) / 1000};
        });
    });
    comp.addMarker = function (time, comment) {
        data.markers = data.markers || [];
        data.markers.push({tMs: Math.round(__pNum(time) * 1000),
                           comment: String(comment || ""), durationMs: 0});
        data.markers.sort(function (a, b) { return a.tMs - b.tMs; });
        __pOp({op: "markers", id: null, markers: __pClone(data.markers)});
    };
    comp.removeMarker = function (time) {
        var tMs = Math.round(__pNum(time) * 1000);
        data.markers = (data.markers || []).filter(function (m) {
            return m.tMs !== tMs;
        });
        __pOp({op: "markers", id: null, markers: __pClone(data.markers)});
    };
    comp.renderFrame = function (options) {
        __pFlushForSideEffect();
        var frame = __pCall("renderFrame", [options || {}]);
        frame.average = function () { return frame.averageColor; };
        frame.pixel = function (x, y) {
            return __pCall("framePixel", [frame.id, x, y]);
        };
        return frame;
    };
    return comp;
}

// ---------------------------------------------------------------- globals
var app = {
    get project() {
        return {
            name: __panel.project ? __panel.project.name : "",
            activeItem: __panel.comp,
            numItems: 1,
            items: __panel.comp ? [__panel.comp] : []
        };
    },
    beginUndoGroup: function (name) {
        if (__panel.undoDepth === 0) __panel.undoName = String(name || "");
        __panel.undoDepth++;
    },
    endUndoGroup: function () {
        if (__panel.undoDepth > 0) __panel.undoDepth--;
        if (__panel.undoDepth === 0) __pCommit();
    },
    alert: function (msg) { __pCall("alert", [String(msg)]); }
};
var ui = {
    get: function (id, dflt) {
        var v = __panel.values[id];
        return v === undefined || v === null ? dflt : v;
    },
    set: function (id, value) {
        __panel.values[id] = value;
        __pCall("uiSet", [id, value === undefined ? null : value]);
    },
    setText: function (id, text) {
        __panel.values[id] = String(text);
        __pCall("uiSetText", [id, String(text)]);
    },
    setLabel: function (id, text) { ui.setText(id, text); },
    setItems: function (id, items) {
        __pCall("uiSetItems", [id, items || []]);
    },
    setImage: function (id, frame) {
        __pCall("uiSetImage", [id, frame && frame.id ? frame.id : frame]);
    },
    setVisible: function (id, visible) {
        __pCall("uiSetVisible", [id, !!visible]);
    },
    alert: function (msg) { __pCall("alert", [String(msg)]); },
    toast: function (msg) { __pCall("toast", [String(msg)]); },
    progress: function (fraction, label) {
        __pCall("progress", [__pNum(fraction), String(label || "")]);
    }
};
var storage = {
    get: function (key, dflt) {
        var v = __pCall("storageGet", [String(key)]);
        return v === null || v === undefined ? dflt : v;
    },
    set: function (key, value) {
        __pCall("storageSet", [String(key),
                               value === undefined ? null : value]);
    },
    remove: function (key) { __pCall("storageRemove", [String(key)]); }
};
var clipboard = {
    writeText: function (text) {
        __pCall("clipboardWriteText", [String(text)]);
    },
    readText: function () { return __pCall("clipboardReadText", []); },
    setText: function (text) { clipboard.writeText(text); },
    getText: function () { return clipboard.readText(); },
    // New-host capability (blocked in AUREA): image clipboard.
    writeImage: function (frame) {
        __pFlushForSideEffect();
        __pCall("clipboardWriteImage", [frame && frame.id ? frame.id : frame]);
    },
    readImage: function () { return __pCall("clipboardReadImage", []); }
};
function prompt(message, dflt) {
    return __pCall("prompt", [String(message || ""),
                              dflt === undefined ? "" : String(dflt)]);
}
function confirm(message) {
    return !!__pCall("confirm", [String(message || "")]);
}
function alert(message) { ui.alert(message); }
// AE scripting globals some panels construct directly.
function KeyframeEase(speed, influence) {
    this.speed = __pNum(speed);
    this.influence = __pNum(influence, 16.67);
}
var KeyframeInterpolationType = {LINEAR: 1, BEZIER: 2, HOLD: 3};

// New-host APIs that AUREA blocked (files, render queue, codecs).
// Every call is permission-gated on the host: file pick/save and
// export show the system picker/approval, so the user's gesture is
// the consent; see PanelSession in the host patch.
var editor = {
    files: {
        pick: function (options) { return __pCall("filesPick", [options || {}]); },
        readText: function (handle) { return __pCall("filesReadText", [handle]); },
        saveText: function (name, text) {
            return __pCall("filesSaveText", [String(name), String(text)]);
        },
        saveFrame: function (name, frame) {
            __pFlushForSideEffect();
            return __pCall("filesSaveFrame",
                           [String(name), frame && frame.id ? frame.id : frame]);
        },
        importMedia: function (handle, options) {
            __pFlushForSideEffect();
            return __pCall("filesImportMedia", [handle, options || {}]);
        }
    },
    renderQueue: {
        add: function (options) {
            __pFlushForSideEffect();
            return __pCall("renderQueueAdd", [options || {}]);
        },
        list: function () { return __pCall("renderQueueList", []); },
        remove: function (id) { return __pCall("renderQueueRemove", [id]); }
    },
    export: {
        codecs: function () { return __pCall("exportCodecs", []); },
        video: function (options) {
            __pFlushForSideEffect();
            return __pCall("exportVideo", [options || {}]);
        },
        frame: function (options) {
            __pFlushForSideEffect();
            return __pCall("exportFrame", [options || {}]);
        }
    },
    project: {
        save: function () {
            __pFlushForSideEffect();
            return __pCall("projectSave", []);
        },
        info: function () { return __pCall("projectInfo", []); }
    }
};

// Date is not in the host QuickJS context (tool_core.c installs base
// objects + RegExp + JSON + Map/Set only); polyfill the surface the
// panels use from the payload clock.
if (typeof Date === "undefined") {
    var __NativeDate = null;
    Date = function (value) {
        var ms = value === undefined ? __panel.nowMs
            : (typeof value === "number" ? value : __panel.nowMs);
        var d = new __pDateParts(ms);
        return d;
    };
    Date.now = function () { return __panel.nowMs; };
    Date.parse = function () { return NaN; };
}
function __pDateParts(ms) { this.__ms = ms; }
__pDateParts.prototype.getTime = function () { return this.__ms; };
__pDateParts.prototype.valueOf = function () { return this.__ms; };
function __pCivil(ms) {
    // UTC civil-from-days (Howard Hinnant's algorithm); panels only
    // format dates for file names, timezone offset comes in payload.
    var shifted = ms + (__panel.tzOffsetMs || 0);
    var days = Math.floor(shifted / 86400000);
    var rem = shifted - days * 86400000;
    var z = days + 719468;
    var era = Math.floor(z / 146097);
    var doe = z - era * 146097;
    var yoe = Math.floor((doe - Math.floor(doe / 1460) +
        Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
    var y = yoe + era * 400;
    var doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
    var mp = Math.floor((5 * doy + 2) / 153);
    var d = doy - Math.floor((153 * mp + 2) / 5) + 1;
    var m = mp < 10 ? mp + 3 : mp - 9;
    return {y: m <= 2 ? y + 1 : y, mo: m - 1, da: d,
            h: Math.floor(rem / 3600000),
            mi: Math.floor(rem / 60000) % 60,
            s: Math.floor(rem / 1000) % 60};
}
["getFullYear", "getMonth", "getDate", "getHours", "getMinutes",
 "getSeconds"].forEach(function (name, i) {
    var keys = ["y", "mo", "da", "h", "mi", "s"];
    __pDateParts.prototype[name] = function () {
        return __pCivil(this.__ms)[keys[i]];
    };
});
__pDateParts.prototype.toISOString = function () {
    var c = __pCivil(this.__ms - (__panel.tzOffsetMs || 0));
    function p(n, w) { var s = String(n); while (s.length < w) s = "0" + s; return s; }
    return p(c.y, 4) + "-" + p(c.mo + 1, 2) + "-" + p(c.da, 2) + "T" +
           p(c.h, 2) + ":" + p(c.mi, 2) + ":" + p(c.s, 2) + ".000Z";
};

// --------------------------------------------------------------- dispatch
// Called by the host as panelMain(payload, am). payload:
// {handler, arg, values, snapshot:{project, comp, layers, selection,
//  timeMs}, nowMs, tzOffsetMs}
function panelMain(payload, am) {
    __panel.am = am;
    __panel.payload = payload;
    __panel.values = payload.values || {};
    __panel.ops = [];
    __panel.undoDepth = 0;
    __panel.tempSeq = 0;
    __panel.byId = {};
    __panel.nowMs = payload.nowMs || 0;
    __panel.tzOffsetMs = payload.tzOffsetMs || 0;
    var snap = payload.snapshot || {};
    __panel.project = snap.project || {name: ""};
    __panel.timeMs = snap.timeMs || 0;
    __panel.selection = (snap.selection || []).slice();
    __panel.selectionDirty = false;
    __panel.timeDirty = false;
    __panel.comp = __pComp(snap.comp || {name: "", width: 1920,
        height: 1080, frameRate: 30, duration: 0, markers: []});
    __panel.layers = (snap.layers || []).map(function (data) {
        return __pLayer(data);
    });
    // The host wraps main.js in __panelScript() (returning a handler
    // map) so top-level init code runs after the bridge is bound;
    // unwrapped scripts fall back to global handler lookup.
    var handlers = typeof __panelScript === "function"
        ? __panelScript() : globalThis;
    var handler = handlers[payload.handler];
    if (typeof handler !== "function")
        throw new Error("panel handler not found: " + payload.handler);
    var result = handler(payload.arg);
    __pCommit();
    return {ok: true, commits: __panel.committed,
            result: result === undefined ? null : result};
}
