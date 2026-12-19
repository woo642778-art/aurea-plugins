// EZ Tools - independent AUREA panel implementation.
// Not affiliated with EZ Tools.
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

function ezCreate(kind) {
    saGuard("EZ Tools " + kind, function(){
        var c = saComp(), sel = saSel(c), layer = null;
        if (kind === "SOL") {
            layer = c.layers.addSolid(saHex(ui.get("ezColor")), "Solid", c.width, c.height);
            saCenter(c, layer);
        } else if (kind === "SHA") {
            layer = c.layers.addShape(["roundedSquare","circle","star","hexagon","triangle","ring"][ui.get("ezShape")]);
            layer.name = "Shape"; saCenter(c, layer);
            try { layer.fillColor = ui.get("ezColor"); } catch (e) {}
        } else if (kind === "NUL") {
            layer = c.layers.addNull(ui.get("ez3d")); layer.name = "Null"; saCenter(c, layer);
        } else if (kind === "ADJ") {
            layer = saAdjustment(c, "Adjustment");
        } else if (kind === "CAM") {
            layer = c.layers.addCamera(); layer.name = "Camera";
        } else if (kind === "LGT") {
            layer = c.layers.addLight(1); layer.name = "Light";
        } else if (kind === "TXT") {
            layer = c.layers.addText(ui.get("ezText") || "Text"); layer.name = "Text";
            try { layer.fontSize = ui.get("ezFontSize"); layer.fillColor = ui.get("ezColor"); } catch (e) {}
            saCenter(c, layer);
        }
        if (!layer) throw new Error("Could not create the layer.");
        if (sel.length && ui.get("ezTrim")) saTrim(layer, sel[0].inPoint, sel[0].outPoint);
        if (sel.length) saPlaceAbove(layer, sel[0]);
        saSelectOnly(c, layer);
        saStatus("ezStatus", kind + " layer created above the selection.");
        saToast(kind + " created");
    });
}
function ezSOL(){ ezCreate("SOL"); }
function ezSHA(){ ezCreate("SHA"); }
function ezNUL(){ ezCreate("NUL"); }
function ezADJ(){ ezCreate("ADJ"); }
function ezCAM(){ ezCreate("CAM"); }
function ezLGT(){ ezCreate("LGT"); }
function ezTXT(){ ezCreate("TXT"); }
function ezFx(key, label) {
    saGuard("EZ Tools " + label, function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) if (saAddFx(sel[i], key)) done++;
        if (!done) throw new Error(label + " is not installed in AUREA yet.");
        saStatus("ezStatus", label + " added to " + done + " layer(s).");
    });
}
function ezBlur(){ ezFx("aurea.blur.gaussian", "Gaussian Blur"); }
function ezGlow(){ ezFx("aurea.light.glow", "Glow"); }
function ezSat(){ ezFx("aurea.color.saturation", "Saturation"); }
function ezExp(){ ezFx("aurea.color.exposure", "Exposure"); }
function ezRamp(){ ezFx("plugin.community.andrewyang.yy-ramp", "YY_Ramp"); }
function ezNitrate(){ ezFx("plugin.community.filmconvert.nitrate", "Nitrate"); }
function ezDeleteFx() {
    saGuard("EZ Tools Delete Effects", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var fxs = saEffects(sel[i]);
            for (var j = fxs.length - 1; j >= 0; j--) { fxs[j].remove(); n++; }
        }
        saStatus("ezStatus", "Deleted " + n + " effect(s).");
    });
}
function ezPrecomp() {
    saGuard("EZ Tools Group", function(){
        var c = saComp(), sel = saNeedSel(c);
        var nul = c.layers.addNull(false);
        nul.name = ui.get("ezGroupName") || "Precomp Group";
        saCenter(c, nul);
        saTrim(nul, Math.min.apply(null, sel.map(function(x){ return x.inPoint; })),
                    Math.max.apply(null, sel.map(function(x){ return x.outPoint; })));
        for (var i = 0; i < sel.length; i++) { try { sel[i].parent = nul; } catch (e) {} }
        saStatus("ezStatus", "Grouped " + sel.length + " layer(s) under " + nul.name +
                 " (AUREA has no precompose API, so this is a parent group).");
    });
}
function ezKey(propName, offsetFrames) {
    saGuard("EZ Tools Keyframe", function(){
        var c = saComp(), sel = saNeedSel(c), t = c.time + offsetFrames * c.frameDuration, n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++) {
                if (props[j][0] === propName) {
                    props[j][1].setValueAtTime(t, props[j][1].valueAtTime(t));
                    n++;
                }
            }
        }
        saStatus("ezStatus", "Keyframed " + propName + " on " + n + " layer(s).");
    });
}
function ezKeyPos(){ ezKey("Position", 0); }
function ezKeyScale(){ ezKey("Scale", 0); }
function ezKeyRot(){ ezKey("Rotation", 0); }
function ezKeyOpa(){ ezKey("Opacity", 0); }
function ezFade(inOut) {
    saGuard("EZ Tools Fade", function(){
        var c = saComp(), sel = saNeedSel(c);
        var frames = Math.max(1, Math.round(ui.get("ezFadeFrames")));
        for (var i = 0; i < sel.length; i++) {
            var l = sel[i], dur = frames * c.frameDuration;
            if (inOut === "in") {
                l.opacity.setValueAtTime(l.inPoint, 0);
                l.opacity.setValueAtTime(l.inPoint + dur, 100);
            } else {
                l.opacity.setValueAtTime(l.outPoint - dur, 100);
                l.opacity.setValueAtTime(l.outPoint, 0);
            }
        }
        saStatus("ezStatus", "Fade " + inOut + " added (" + frames + " frames).");
    });
}
function ezFadeIn(){ ezFade("in"); }
function ezFadeOut(){ ezFade("out"); }
function ezTimeShift(frames) {
    saGuard("EZ Tools Shift", function(){
        var c = saComp(), sel = saNeedSel(c), dt = frames * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            saTrim(sel[i], Math.max(0, sel[i].inPoint + dt), sel[i].outPoint + dt);
        }
        saStatus("ezStatus", "Shifted " + sel.length + " layer(s) by " + frames + " frames.");
    });
}
function ezBack10(){ ezTimeShift(-10); }
function ezBack1(){ ezTimeShift(-1); }
function ezFwd1(){ ezTimeShift(1); }
function ezFwd10(){ ezTimeShift(10); }
function ezStagger() {
    saGuard("EZ Tools Stagger", function(){
        var c = saComp(), sel = saNeedSel(c);
        var step = ui.get("ezStaggerFrames") * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            saTrim(sel[i], sel[i].inPoint + i * step, sel[i].outPoint + i * step);
        }
        saStatus("ezStatus", "Staggered " + sel.length + " layer(s).");
    });
}
function ezAlign(mode) {
    saGuard("EZ Tools Align", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value.slice();
            if (mode === "C") { p[0] = c.width/2; p[1] = c.height/2; }
            if (mode === "L") p[0] = 0;
            if (mode === "R") p[0] = c.width;
            if (mode === "T") p[1] = 0;
            if (mode === "B") p[1] = c.height;
            sel[i].position.setValue(p);
        }
        saStatus("ezStatus", "Aligned " + sel.length + " layer(s) to comp.");
    });
}
function ezAlignC(){ ezAlign("C"); }
function ezAlignL(){ ezAlign("L"); }
function ezAlignR(){ ezAlign("R"); }
function ezAlignT(){ ezAlign("T"); }
function ezAlignB(){ ezAlign("B"); }
function ezAnchor() {
    saGuard("EZ Tools Anchor", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) {
            var p = sel[i].position.value;
            try { sel[i].anchorPoint.setValue([50, 50]); sel[i].position.setValue(p); } catch (e) {}
        }
        saStatus("ezStatus", "Anchor centred on " + sel.length + " layer(s).");
    });
}
function ezDuplicate() {
    saGuard("EZ Tools Duplicate", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) sel[i].duplicate();
        saStatus("ezStatus", "Duplicated " + sel.length + " layer(s).");
    });
}
function ezDelete() {
    saGuard("EZ Tools Delete", function(){
        var sel = saNeedSel(saComp());
        for (var i = sel.length - 1; i >= 0; i--) sel[i].remove();
        saStatus("ezStatus", "Deleted " + sel.length + " layer(s).");
    });
}
function ezOpen() { saStatus("ezStatus", "Tap a button. New layers land above the selection, trimmed to it."); }


function ezSplit(){
    saGuard("EZ Tools Split", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            var l = sel[i];
            if (c.time > l.inPoint && c.time < l.outPoint) {
                var copy = l.duplicate();
                saTrim(copy, c.time, copy.outPoint);
                saTrim(l, l.inPoint, c.time);
                copy.name = l.name + " (2)"; done++;
            }
        }
        if (!done) throw new Error("Move the playhead inside a selected layer to split it.");
        saStatus("ezStatus", "Split " + done + " layer(s) at the playhead.");
    });
}
function ezSequence(){
    saGuard("EZ Tools Sequence", function(){
        var sel = saNeedSel(saComp()).slice().sort(function(a,b){ return a.inPoint - b.inPoint; });
        var t = sel[0].inPoint;
        for (var i = 0; i < sel.length; i++) {
            var dur = sel[i].outPoint - sel[i].inPoint;
            saTrim(sel[i], t, t + dur); t += dur;
        }
        saStatus("ezStatus", "Sequenced " + sel.length + " layer(s) end-to-end.");
    });
}
function ezReverseOrder(){
    saGuard("EZ Tools Reverse", function(){
        var sel = saNeedSel(saComp());
        for (var i = 0; i < sel.length; i++) { try { sel[i].moveTo(i + 1); } catch (e) {} }
        saStatus("ezStatus", "Reversed stacking order of " + sel.length + " selected layer(s) to the top.");
    });
}
function ezLockToggle(){
    saGuard("EZ Tools Lock", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].locked = !sel[i].locked; n++; } catch (e) {} }
        if (!n) throw new Error("Lock state is not writable for these layers.");
        saStatus("ezStatus", "Toggled lock on " + n + " layer(s).");
    });
}
function ezEnableToggle(){
    saGuard("EZ Tools Enable", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].enabled = !sel[i].enabled; n++; } catch (e) {} }
        if (!n) throw new Error("Enabled state is not writable for these layers.");
        saStatus("ezStatus", "Toggled visibility/enabled on " + n + " layer(s).");
    });
}
function ez3dToggle(){
    saGuard("EZ Tools 3D", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].threeD = !sel[i].threeD; n++; } catch (e) {} }
        if (!n) throw new Error("3D switch is not writable for these layers.");
        saStatus("ezStatus", "Toggled 3D on " + n + " layer(s).");
    });
}
function ezFitFill(fill){
    saGuard("EZ Tools Fit", function(){
        var c = saComp(), sel = saNeedSel(c), done = 0;
        for (var i = 0; i < sel.length; i++) {
            try { var w = sel[i].width || c.width, h = sel[i].height || c.height;
                  var s = (fill ? Math.max(c.width/w, c.height/h) : Math.min(c.width/w, c.height/h)) * 100;
                  sel[i].scale.setValue([s, s]); saCenter(c, sel[i]); done++; } catch (e) {}
        }
        if (!done) throw new Error("Could not read layer sizes to fit/fill.");
        saStatus("ezStatus", (fill ? "Filled" : "Fitted") + " " + done + " layer(s) to comp.");
    });
}
function ezFitComp(){ ezFitFill(false); }
function ezFillComp(){ ezFitFill(true); }
function ezMarker(){
    saGuard("EZ Tools Marker", function(){
        var c = saComp();
        c.addMarker(c.time, "EZ Marker", "#FFCC00");
        saStatus("ezStatus", "Marker added at " + c.time.toFixed(2) + "s.");
    });
}
function ezRename(){
    saGuard("EZ Tools Rename", function(){
        var c = saComp(), sel = saNeedSel(c), tpl = ui.get("ezRenameTpl") || "{name} {index}";
        for (var i = 0; i < sel.length; i++)
            sel[i].name = tpl.split("{name}").join(sel[i].name)
                             .split("{index}").join(String(i + 1))
                             .split("{type}").join(sel[i].type)
                             .split("{comp}").join(c.name);
        saStatus("ezStatus", "Renamed " + sel.length + " layer(s).");
    });
}
function ezSelectSameType(){
    saGuard("EZ Tools Select Type", function(){
        var c = saComp(), sel = saNeedSel(c), type = sel[0].type, all = saAll(c), n = 0;
        for (var i = 0; i < all.length; i++) {
            try { all[i].selected = (all[i].type === type); } catch (e) {}
            if (all[i].type === type) n++;
        }
        saStatus("ezStatus", "Selected " + n + " " + type + " layer(s).");
    });
}
function ezDupOffsetFn(){
    saGuard("EZ Tools Duplicate Offset", function(){
        var c = saComp(), sel = saNeedSel(c), dt = ui.get("ezDupOffset") * c.frameDuration;
        for (var i = 0; i < sel.length; i++) {
            var copy = sel[i].duplicate();
            saTrim(copy, Math.max(0, copy.inPoint + dt), copy.outPoint + dt);
        }
        saStatus("ezStatus", "Duplicated " + sel.length + " layer(s) offset by " + ui.get("ezDupOffset") + "f.");
    });
}
function ezFillFx(){
    saGuard("EZ Tools Fill", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) { try { sel[i].fillColor = ui.get("ezColor"); done++; } catch (e) {} }
        if (!done) throw new Error("Fill colour is only writable on shape/text layers here.");
        saStatus("ezStatus", "Fill colour applied to " + done + " layer(s).");
    });
}
function ezTintFx(){ ezFx("aurea.color.saturation", "Tint (via Saturation)"); }
function ezCurvesFx(){
    saGuard("EZ Tools Curves", function(){
        var sel = saNeedSel(saComp()), done = 0;
        for (var i = 0; i < sel.length; i++) {
            if (saAddFx(sel[i], "aurea.color.exposure")) done++;
            saAddFx(sel[i], "aurea.color.saturation");
        }
        if (!done) throw new Error("Built-in grade effects are not available.");
        saStatus("ezStatus", "Curves approximation (Exposure+Saturation) added to " + done + " layer(s).");
    });
}
function ezExpr(expr, label){
    saGuard("EZ Tools " + label, function(){
        var sel = saNeedSel(saComp()), prop = ui.get("ezExprProp"), done = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++)
                if (props[j][0] === prop) { props[j][1].expression = expr;
                                            props[j][1].expressionEnabled = true; done++; }
        }
        if (!done) throw new Error("Could not reach " + prop + " on the selection.");
        saStatus("ezStatus", label + " expression on " + prop + " (" + done + " layer(s)).");
    });
}
function ezWiggle(){ ezExpr("wiggle(2, 25)", "Wiggle"); }
function ezLoop(){ ezExpr('loopOut("cycle")', "Loop Out"); }
function ezBounce(){ ezExpr("var n=0; if(numKeys>0){var k=nearestKey(time); if(k.time<=time){var t=time-k.time; n=Math.abs(Math.sin(t*6))*Math.exp(-3*t)*40;}} value-[0,n]", "Bounce"); }
function ezKeyInterp(type){
    saGuard("EZ Tools Keys", function(){
        var sel = saNeedSel(saComp()), n = 0;
        for (var i = 0; i < sel.length; i++) {
            var props = saProps(sel[i]);
            for (var j = 0; j < props.length; j++)
                for (var k = 1; k <= props[j][1].numKeys; k++) {
                    try { props[j][1].setInterpolationTypeAtKey(k, type); n++; } catch (e) {}
                }
        }
        if (!n) throw new Error("No keyframes on the selection.");
        saStatus("ezStatus", "Set " + n + " keyframe(s) to " + type + ".");
    });
}
function ezEaseKeys(){ ezKeyInterp("ease"); }
function ezHoldKeys(){ ezKeyInterp("hold"); }
function ezLinearKeys(){ ezKeyInterp("linear"); }
function ezTrimHead(){
    saGuard("EZ Tools Trim Head", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) saTrim(sel[i], c.time, sel[i].outPoint);
        saStatus("ezStatus", "Trimmed head of " + sel.length + " layer(s) to the playhead.");
    });
}
function ezTrimTail(){
    saGuard("EZ Tools Trim Tail", function(){
        var c = saComp(), sel = saNeedSel(c);
        for (var i = 0; i < sel.length; i++) saTrim(sel[i], sel[i].inPoint, c.time);
        saStatus("ezStatus", "Trimmed tail of " + sel.length + " layer(s) to the playhead.");
    });
}
function ezCompTrim(){
    saGuard("EZ Tools Trim Comp", function(){
        var c = saComp(), sel = saNeedSel(c);
        c.duration = Math.max.apply(null, sel.map(function(x){ return x.outPoint; }));
        saStatus("ezStatus", "Comp duration trimmed to selection end (" + c.duration.toFixed(2) + "s).");
    });
}
function ezSelectAll(){ saGuard("EZ Tools Select All", function(){
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) { try { all[i].selected = true; } catch (e) {} }
    saStatus("ezStatus", "Selected all " + all.length + " layer(s).");
});}
function ezSelectNone(){ saGuard("EZ Tools Select None", function(){
    var all = saAll(saComp());
    for (var i = 0; i < all.length; i++) { try { all[i].selected = false; } catch (e) {} }
    saStatus("ezStatus", "Selection cleared.");
});}
function ezInvertSel(){ saGuard("EZ Tools Invert", function(){
    var all = saAll(saComp()), n = 0;
    for (var i = 0; i < all.length; i++) { try { all[i].selected = !all[i].selected; if (all[i].selected) n++; } catch (e) {} }
    saStatus("ezStatus", "Inverted selection; " + n + " layer(s) now selected.");
});}
function ezSaveSettings(){
    saSet("ezSettings", {theme:ui.get("ezTheme"), color:ui.get("ezColor"),
        shape:ui.get("ezShape"), trim:ui.get("ezTrim")});
    saStatus("ezStatus", "Panel settings saved (theme recorded; AUREA controls panel appearance).");
}
