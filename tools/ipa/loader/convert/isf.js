// ISF 1 and 2, including what AUREA's own importer refuses: several passes, persistent buffers,
// imported images, audio inputs, more than one image and a vertex shader (.vs) next to the .fs.
"use strict";
if (typeof require !== "undefined") var AX = require("./core.js");
(function () {
    // The header is JSON, often written by hand: comments, trailing commas, raw newlines and missing commas happen.
    AX.looseJson = function (s) {
        try { return JSON.parse(s); } catch (e) { /* cleaned below */ }
        var o = "", i = 0, q = false;
        for (; i < s.length; i++) {
            var c = s[i];
            if (q) {
                if (c === "\\") { o += /["\\\/bfnrtu]/.test(s[i + 1] || "") ? c + s[++i] : "\\\\"; continue; }
                if (c === '"') q = false;
                o += c === "\n" ? "\\n" : c === "\t" ? "\\t" : c === "\r" ? "" : c < " " ? " " : c;
            } else if (c === '"') { q = true; o += c; }
            else if (c === "/" && s[i + 1] === "/") { while (i < s.length && s[i] !== "\n") i++; o += "\n"; }
            else if (c === "/" && s[i + 1] === "*") { i = s.indexOf("*/", i + 2); if (i < 0) break; i++; }
            else o += c;
        }
        o = o.replace(/"(?:[^"\\]|\\.)*"|[^"]+/g, function (t) {
            if (t[0] === '"') return t;
            return t.replace(/([:\[,]\s*)\+(?=[\d.])/g, "$1").replace(/([:\[,]\s*-?)\.(\d)/g, "$10.$2").replace(/(\d)\.(?=\s*[,\]}\s])/g, "$1.0").replace(/([:\[,]\s*-?)0+(?=\d)/g, "$1")
                .replace(/\bTRUE\b|\bTrue\b/g, "true").replace(/\bFALSE\b|\bFalse\b/g, "false");
        });
        o = o.replace(/("(?:[^"\\]|\\.)*")|,(\s*[}\]])/g, function (a, b, c) { return b ? a : c; });
        o = o.replace(/("(?:[^"\\]|\\.)*"|[}\]\de])(\s*\n\s*)(?=["{\[])/g, function (a, b, c) { return b + "," + c; });
        return JSON.parse(o);
    };
    AX.isfHeader = function (src) {
        var a = src.search(/\/\*/), b, i, d = 0, q = false;
        if (a < 0) return null;
        b = src.indexOf("{", a);
        if (b < 0 || /[^\s*!]/.test(src.slice(a + 2, b))) return null;
        for (i = b; i < src.length; i++) {
            if (q) { if (src[i] === "\\") i++; else if (src[i] === '"') q = false; }
            else if (src[i] === '"') q = true;
            else if (src[i] === "{") d++;
            else if (src[i] === "}" && --d === 0) break;
        }
        var e = src.indexOf("*/", i);
        if (d || e < 0) return null;
        try {
            var h = AX.looseJson(src.slice(b, i + 1));
            return h && typeof h === "object" ? { head: h, body: src.slice(0, a) + src.slice(e + 2) } : null;
        } catch (x) { return { error: String(x.message || x) }; }
    };
    // What AUREA's importer (single pass, one image) takes as it is.
    AX.isfNative = function (h, ctx) {
        var im = 0, au = 0;
        (h.INPUTS || []).forEach(function (i) { if (i.TYPE === "image") im++; if (/^audio/i.test(i.TYPE)) au++; });
        var p = h.PASSES || [];
        return im <= 1 && !au && !h.IMPORTED && !h.PERSISTENT_BUFFERS && p.length <= 1 && !(p[0] && (p[0].TARGET || p[0].PERSISTENT || p[0].persistent)) && !AX.sibling(ctx, ctx.stem + ".vs");
    };
    AX.sibling = function (ctx, path) {
        // Path relative to the shader, then the bare file name anywhere in the package.
        var dir = ctx.name.replace(/[^\/]*$/, ""), full = (dir + path).split("/"), o = [], k, want = AX.base(path).toLowerCase();
        full.forEach(function (p) { if (p === "..") o.pop(); else if (p && p !== ".") o.push(p); });
        full = o.join("/");
        var all = Object.keys(ctx.files || {}).concat(Object.keys(ctx.images || {}));
        for (k = 0; k < all.length; k++) if (all[k] === full) return all[k];
        for (k = 0; k < all.length; k++) if (AX.base(all[k]).toLowerCase() === want) return all[k];
        return null;
    };
    function size(expr, def, names, ko) {
        // "$WIDTH/4.0" -> GLSL text and its value at 1920x1080 with the default settings
        if (expr === undefined || expr === null || expr === "") return { g: "ax_full." + def, v: def === "x" ? 1920 : 1080, rel: true };
        var s = String(expr).trim();
        if (!/^[\w\s$+\-*\/().,]+$/.test(s)) AX.refuse("PASSES 크기 식을 읽을 수 없습니다: " + s, "Cannot read the PASSES size: " + s);
        var ok = true, rel = false;
        function sub(js) {
            return s.replace(/\$?[A-Za-z_]\w*|\d+\.?\d*|\.\d+/g, function (t) {
                if (/^[\d.]/.test(t)) return AX.num(t);
                if (/^\$?WIDTH$/.test(t)) { rel = true; return js ? "1920.0" : "ax_full.x"; }
                if (/^\$?HEIGHT$/.test(t)) { rel = true; return js ? "1080.0" : "ax_full.y"; }
                var n = t.replace("$", "");
                if (names[n] !== undefined) return js ? "(" + names[n] + ")" : "float(" + n + ")";
                if (/^(floor|ceil|max|min|abs|sqrt|pow|round)$/.test(n)) return js ? "Math." + n : n;
                ok = false;
                return "1.0";
            });
        }
        var g = sub(false), v = 0;
        if (ok) try { v = Function("return (" + sub(true) + ");")(); } catch (e) { ok = false; }
        if (!ok || !isFinite(v)) AX.refuse("PASSES 크기 식을 읽을 수 없습니다: " + s, "Cannot read the PASSES size: " + s);
        return { g: "max(" + g + ", 1.0)", v: Math.max(1, v), rel: rel };
    }
    AX.isf = function (ctx, h, body) {
        var p = new AX.Plugin(ctx, "isf", true), values = {}, map = {}, rename = { gl_FragColor: "isf_FragColor", gl_FragCoord: "isf_FragCoord", main: "isf_main", vv_FragNormCoord: "isf_FragNormCoord" };
        // Names of controls and images that 4.50 (or AUREA) cannot use.
        function safe(n) {
            if (AX.KEYWORDS[n] || AX.BUILTINS[n] || /^(gl_|aurea|AUREA)|__/.test(n)) rename[n] = "ax_n_" + n.replace(/_+/g, "_");
            return Object.prototype.hasOwnProperty.call(rename, n) ? rename[n] : n;
        }
        var first = true;
        (h.INPUTS || []).forEach(function (i) {
            var n = safe(String(i.NAME)), t = String(i.TYPE), l = i.LABEL || AX.human(String(i.NAME)), d = i.DEFAULT, a;
            if (t === "float") { p.decl.push("float " + n + " = " + p.param(n, "float", l, { default: d, min: i.MIN, max: i.MAX }) + ";"); values[n] = isFinite(d) ? +d : isFinite(i.MIN) ? +i.MIN : 0; }
            else if (t === "bool" || t === "event") { p.decl.push("bool " + n + " = " + p.param(n, "bool", l, { default: t === "bool" && !!+d }) + " > 0.5;"); values[n] = d ? 1 : 0; }
            else if (t === "long") {
                var vs = i.VALUES, ls = i.LABELS || vs;
                if (Array.isArray(vs) && vs.length) {
                    if (vs.length > 200) AX.refuse("선택지가 200개를 넘습니다", "More than 200 options");
                    var at = Math.max(0, vs.indexOf(d)), id = p.param(n, "enum", l, { default: at, options: vs.map(function (v, k) { return AX.clip(ls[k] === undefined ? v : ls[k], 48) || "?"; }) });
                    var plain = vs.every(function (v, k) { return v === k; });
                    p.decl.push("int " + n + " = " + (plain ? "int(" + id + " + 0.5)" : "int[" + vs.length + "](" + vs.map(function (v) { return Math.round(Number(v)) || 0; }).join(", ") + ")[int(" + id + " + 0.5)]") + ";");
                } else p.decl.push("int " + n + " = int(" + p.param(n, "int", l, { default: d, min: i.MIN, max: i.MAX }) + ");");
                values[n] = isFinite(d) ? +d : 0;
            } else if (t === "color") {
                a = AX.numbers(Array.isArray(d) ? d.join(",") : d);
                while (a.length < 4) a.push(1);
                p.decl.push("vec4 " + n + " = vec4(ax_enc(" + p.param(n, "color", l, { default: a.slice(0, 4).map(function (x) { return Math.min(1, Math.max(0, x)); }) }).replace(/(.*)/, "$1.rgb), $1.a)") + ";");
            } else if (t === "point2D") {
                a = AX.numbers(Array.isArray(d) ? d.join(",") : d);
                var mx = AX.numbers(Array.isArray(i.MAX) ? i.MAX.join(",") : i.MAX), mn = AX.numbers(Array.isArray(i.MIN) ? i.MIN.join(",") : i.MIN), unit = mx.length ? Math.max.apply(null, mx) <= 1 : a.length > 0 && (Math.abs(a[0]) <= 1 && Math.abs(a[1]) <= 1);
                if (mx.length > 1 && (!unit || Math.min.apply(null, mn.concat(0)) < 0)) {  // a count or a direction, not a place
                    p.decl.push("vec2 " + n + " = " + p.vector(n, "vec2", 2, l, a.length > 1 ? a : [0, 0], mn.length > 1 ? mn : [0, 0], mx, "float") + ";");
                    return;
                }
                if (a.length < 2) a = unit ? [0.5, 0.5] : [960, 540];
                var q = p.param(n, "point", l, { default: unit ? [a[0], 1 - a[1]] : [a[0] / 1920, 1 - a[1] / 1080] });
                p.decl.push("vec2 " + n + " = vec2(" + q + ".x, 1.0 - " + q + ".y)" + (unit ? "" : " * ax_full") + ";");
            } else if (t === "image" || t === "cube") {
                if (first || n === "inputImage" || n === "startImage") { map[n] = p.source({ kind: "source" }); first = false; }
                else map[n] = p.source({ kind: "layer", param: p.param(n, "layerImage", l, {}), fallback: /mask|end|to/i.test(n) ? "" : "source" });
            } else if (/^audio/i.test(t)) {
                map[n] = p.source({ kind: /fft/i.test(t) ? "fft" : "wave" });
                if (!/fft/i.test(t)) p.note("소리 파형은 AUREA가 주는 주파수 값으로 만든 근사입니다.", "The sound wave is built from AUREA's frequency bands, so it is an approximation.");
            } else AX.refuse("입력 형식 " + t + "은 지원되지 않습니다", "Input type " + t + " is not supported");
        });
        var im = h.IMPORTED || {};
        (Array.isArray(im) ? im : Object.keys(im).map(function (k) { return { NAME: k, PATH: (im[k] || {}).PATH, TYPE: (im[k] || {}).TYPE }; })).forEach(function (i) {
            if (/cube/i.test(i.TYPE || "") || Array.isArray(i.PATH)) AX.refuse("큐브맵 이미지는 지원되지 않습니다", "Cube map images are not supported");
            var f = AX.sibling(ctx, String(i.PATH));
            if (!f) AX.refuse("이미지가 필요합니다: " + i.PATH + ". 셰이더와 이미지를 ZIP 하나로 묶어 주세요.", "Needs the image " + i.PATH + ". Put the shader and the image in one ZIP.");
            map[safe(String(i.NAME))] = p.source({ kind: "image", tex: p.image(f) });
        });

        var passes = (h.PASSES && h.PASSES.length ? h.PASSES : [{}]).slice(), old = h.PERSISTENT_BUFFERS, keep = {};
        if (old) (Array.isArray(old) ? old : Object.keys(old)).forEach(function (n) { keep[n] = true; if (!Array.isArray(old)) passes.forEach(function (q) { if (q.TARGET === n && old[n]) { q.WIDTH = q.WIDTH || old[n].WIDTH; q.HEIGHT = q.HEIGHT || old[n].HEIGHT; } }); });
        var targets = [];
        passes.forEach(function (q) {
            if (!q.TARGET) return;
            if (q.PERSISTENT === true || q.persistent === true || /^(true|1)$/i.test(String(q.PERSISTENT))) keep[q.TARGET] = true;
            if (targets.indexOf(q.TARGET) < 0) targets.push(q.TARGET);
        });
        if (passes[passes.length - 1].TARGET) passes.push({ AX_COPY: safe(passes[passes.length - 1].TARGET) });  // the last buffer is what is shown

        var g = AX.glsl(body, rename), vs = "", vsFile = AX.sibling(ctx, ctx.stem + ".vs");
        g.uniforms.forEach(function (u) { u.names.forEach(function (n) { if (map[n] === undefined && p.decl.join().indexOf(" " + n + " =") < 0) AX.refuse("헤더에 없는 uniform: " + n, "Uniform " + n + " is not in the header"); }); });
        var global = "", there = {};
        function varying(o) { o.names.forEach(function (n) { var b = n.replace(/\s*\[.*/, ""); if (!there[b]) { there[b] = true; if (!/^(isf|vv)_FragNormCoord$/.test(b)) global += o.type + " " + n + ";\n"; } }); }
        g.ins.forEach(varying);
        if (vsFile && ctx.files[vsFile] !== undefined) {
            var v = AX.glsl(ctx.files[vsFile], { gl_Position: "ax_glpos", main: "ax_vs_main", vv_FragNormCoord: "isf_FragNormCoord", isf_vertShaderInit: "ax_vs_init", vv_vertShaderInit: "ax_vs_init", gl_FragCoord: "isf_FragCoord" });
            var code = v.code;
            Object.keys(v.own).forEach(function (n) { if (g.own[n] && n !== "main") code = code.replace(new RegExp("\\b" + n + "\\b", "g"), "ax_v_" + n); });
            v.outs.concat(v.ins).forEach(varying);
            vs = "vec4 ax_glpos = vec4(0.0);\nvoid ax_vs_init() {}\n" + code + "\n";
        } else if (g.ins.length && g.ins.some(function (i) { return i.names.some(function (n) { return !/^isf_|^vv_/.test(n); }); }) && /left_coord|right_coord|texOffsets|_coord/.test(global))
            AX.refuse("이 ISF는 같은 이름의 .vs 파일이 함께 있어야 합니다. 두 파일을 ZIP 하나로 묶어 주세요.", "This ISF needs its .vs file. Put both files in one ZIP.");

        var last = {}, exact = passes[passes.length - 1].AX_COPY;
        passes.forEach(function (q, k) {
            var m = {}, n, w = size(q.WIDTH, "x", values), hh = size(q.HEIGHT, "y", values), fixed = !(w.rel && hh.rel);
            for (n in map) m[n] = map[n];
            targets.forEach(function (t) {
                if (last[t] !== undefined && !(k === last[t])) m[safe(t)] = p.source({ kind: "pass", pass: last[t], nearest: p.passes[last[t]].quantized });
                else {
                    m[safe(t)] = p.source({ kind: "history" });
                    if (new RegExp("\\b" + safe(t) + "\\b").test(g.code)) p.stale = p.stale || !(exact === safe(t) || t === passes[passes.length - 1].TARGET);
                }
            });
            var legacy = "";
            Object.keys(m).forEach(function (n) {
                if (g.code.indexOf("_" + n + "_") < 0) return;
                legacy += "vec4 _" + n + "_imgRect = vec4(0.0, 0.0, ax_size(" + n + "));\nvec2 _" + n + "_imgSize = ax_size(" + n + ");\nbool _" + n + "_flip = false;\n";
            });
            var globals = [
                "const int PASSINDEX = " + k + ";", "vec2 RENDERSIZE = ax_res;", "float TIME = aurea.time.x;", "float TIMEDELTA = 1.0 / max(aurea.time.z, 1.0);", "int FRAMEINDEX = int(aurea.time.y + 0.5);",
                "vec4 DATE = vec4(2026.0, 1.0, 1.0, aurea.time.x);", "vec2 isf_FragNormCoord = " + (fixed ? "ax_uvq" : "ax_uv") + ";", "vec4 isf_FragCoord = vec4(isf_FragNormCoord * ax_res, 0.0, 1.0);", "vec4 isf_FragColor = vec4(0.0);",
                "vec2 IMG_SIZE(int s) { return ax_size(s); }", "vec4 IMG_NORM_PIXEL(int s, vec2 p) { return ax_at(s, p); }", "vec4 IMG_PIXEL(int s, vec2 p) { return ax_at(s, p / ax_size(s)); }",
                "vec4 IMG_NORM_PIXEL(int s, vec2 p, float b) { return ax_at(s, p); }", "vec4 IMG_PIXEL(int s, vec2 p, float b) { return IMG_PIXEL(s, p); }",
                "vec4 IMG_THIS_PIXEL(int s) { return ax_at(s, isf_FragNormCoord); }", "vec4 IMG_THIS_NORM_PIXEL(int s) { return ax_at(s, isf_FragNormCoord); }", "vec4 IMG_NORM_THIS_PIXEL(int s) { return ax_at(s, isf_FragNormCoord); }", ""].join("\n") + legacy + global + vs;
            var pass = { map: m, size: "vec2(" + w.g + ", " + hh.g + ")", scale: Math.max(w.v / 1920, hh.v / 1080), quantized: fixed, globals: globals, before: "ax_run();\n    ", call: "isf_FragColor", body: g.code + "\nvoid ax_run() { " + (vs ? "ax_vs_main(); " : "") + "isf_main(); }\n" };
            if (q.AX_COPY) { pass.body = "void ax_run() { isf_FragColor = IMG_THIS_PIXEL(" + q.AX_COPY + "); }\n"; pass.globals = globals.replace(vs, ""); }
            p.passes.push(pass);
            if (q.TARGET) last[q.TARGET] = k;
        });
        if (p.stale || (Object.keys(keep).length && !exact)) p.note("이전 프레임을 계속 쌓는 효과라서 원본과 다르게 보일 수 있습니다 (AUREA는 바로 전 프레임만 제공).", "It accumulates earlier frames, so it can look different: AUREA only gives the frame right before.");
        return p.finish({ name: AX.human(ctx.stem), author: h.CREDIT, description: h.DESCRIPTION, category: "ISF" });
    };
})();
if (typeof module !== "undefined") module.exports = AX;
