// Entry point: recognises the file and picks the converter.
"use strict";
if (typeof require !== "undefined") { var AX = require("./core.js"); ["isf", "glsl", "pixelbender", "dctl", "lut"].forEach(function (f) { require("./" + f + ".js"); }); }
(function () {
    var DESKTOP = {
        aex: 1, plugin: 1, ofx: 1, prm: 1, bundle: 1, dll: 1, dylib: 1, "8bf": 1, dctle: 2, jsxbin: 3, ffx: 4, aep: 4, aepx: 4, aet: 4, jsx: 4, mogrt: 4, atn: 5
    };
    AX.unsupported = function (ext) {
        var k = DESKTOP[ext];
        if (k === 1) return ["." + ext + "는 PC용 실행 코드라 iPhone에서 실행할 수 없습니다. 셰이더 형식(.fs, .glsl, .pbk, .dctl, .cube) 또는 .aureaplugin이 필요합니다.", "." + ext + " is compiled desktop code and cannot run on an iPhone. A shader format (.fs, .glsl, .pbk, .dctl, .cube) or .aureaplugin is needed."];
        if (k === 2) return [".dctle는 암호화된 DCTL이라 읽을 수 없습니다. 원본 .dctl이 필요합니다.", ".dctle is an encrypted DCTL and cannot be read. The original .dctl is needed."];
        if (k === 3) return [".jsxbin은 컴파일된 스크립트입니다. 원본 .jsx가 필요합니다.", ".jsxbin is a compiled script. The original .jsx is needed."];
        if (k === 4) return ["." + ext + " 파일은 플러그인이 아니라 AE 프로젝트 자료입니다. 편집 화면의 After Effects 가져오기(.ffx, .jsx) 또는 홈의 가져오기(.aep, .zip)에서 여세요.", "." + ext + " is After Effects project data, not a plugin. Open it with the After Effects import of the editor (.ffx, .jsx) or of the home screen (.aep, .zip)."];
        return null;
    };
    // "native": give the file to AUREA as it is. null: not something this converter knows.
    AX.detect = function (ctx) {
        var ext = (/\.([A-Za-z0-9]+)$/.exec(ctx.name) || [])[1], s = ctx.text;
        ext = ext ? ext.toLowerCase() : "";
        if (AX.unsupported(ext)) return "unsupported";
        if (/^\s*(#[^\n]*\n|TITLE[^\n]*\n|LUT_|DOMAIN_|\s)*\s*LUT_[13]D_SIZE\s+\d+/i.test(s.slice(0, 65536))) return "lut";
        if (ext === "json") { return /"renderpass"\s*:/.test(s) ? "shadertoyJson" : null; }
        if (/__DEVICE__/.test(s) && /\b(transform|transition)\s*\(/.test(s)) return "dctl";
        if (/\bkernel\s+\w+\s*(<|\{)/.test(s) && /\bevaluatePixel\s*\(/.test(s)) return "pixelbender";
        var h = AX.isfHeader(s);
        if (h && h.error && /INPUTS|ISFVSN|PASSES/.test(s.slice(0, 4000))) AX.refuse("ISF 헤더(JSON)를 읽을 수 없습니다: " + h.error, "Cannot read the ISF header (JSON): " + h.error);
        if (h && h.head && (h.head.INPUTS || h.head.ISFVSN || h.head.PASSES || h.head.CATEGORIES || h.head.DESCRIPTION !== undefined)) { ctx.isf = h; return "isf"; }
        var c = AX.clean(s);
        if (/\bvoid\s+mainImage\s*\(/.test(c)) return "shadertoy";
        if (/\bvec4\s+transition\s*\(\s*(in\s+)?vec2\b/.test(c)) return "transition";
        if (/\bvoid\s+main\s*\(/.test(c) && /gl_FragColor|gl_FragData|\bout\s+(\w+\s+)?vec[34]\b/.test(c) && !/gl_Position/.test(c)) return /\biResolution\b|^\s*#\s*iChannel/m.test(s) && !/uniform\s+(\w+\s+)?vec[23]\s+iResolution/.test(c) ? "shadertoy" : "fragment";
        return null;
    };
    AX.convert = function (ctx) {
        try {
            ctx.files = ctx.files || {};
            ctx.images = ctx.images || {};
            ctx.stem = AX.stem(ctx.name);
            var ext = ctx.name.replace(/^.*\./, "").toLowerCase(), k = AX.detect(ctx), r;
            if (k === "unsupported") AX.refuse.apply(null, AX.unsupported(ext));
            if (!k) return { ok: false, unknown: true, error: ctx.lang === "ko" ? "지원하는 플러그인 형식이 아닙니다: " + AX.base(ctx.name) : "Not a plugin format this app reads: " + AX.base(ctx.name) };
            if (k === "isf") {
                if (!ctx.all && AX.isfNative(ctx.isf.head, ctx) && /\.fs$/i.test(ctx.name)) return { ok: true, native: true, name: ctx.stem };
                r = AX.isf(ctx, ctx.isf.head, ctx.isf.body);
            } else if (k === "shadertoyJson") r = AX.shadertoyJson(ctx, JSON.parse(ctx.text));
            else r = AX[k](ctx, ctx.text);
            return r;
        } catch (e) {
            if (e instanceof AX.Refuse) return { ok: false, error: AX.base(ctx.name) + ": " + (ctx.lang === "ko" ? e.ko : e.en) };
            return { ok: false, error: AX.base(ctx.name) + ": " + (e && e.message || e), bug: String(e && e.stack || "") };
        }
    };
    // The rules of repair.py: what AUREA checks in a plugin.json and refuses the whole plugin for. Returns the repaired text, or "" when it is fine.
    AX.repair = function (text) {
        var m = JSON.parse(text.replace(/^\uFEFF/, "")), by = Object.create(null), changed = false;
        var params = (Array.isArray(m.params) ? m.params : []).filter(function (p) { return p && typeof p.id === "string"; });
        params.forEach(function (p) { by[p.id] = p; });
        params.forEach(function (p) {
            var v = p.visible_if, c = v && by[v.param];
            if (!v) return;
            if (c && (c.type === "bool" ? typeof v.equals === "boolean" : c.type === "enum" && v.equals === Math.floor(v.equals) && v.equals >= 0 && v.equals < (c.options || []).length)) return;
            delete p.visible_if;
            changed = true;
        });
        params.forEach(function (p) {
            var c = p.visible_if && by[p.visible_if.param];
            if (c && c.visible_if) { delete c.visible_if; changed = true; }
        });
        (Array.isArray(m.presets) ? m.presets : []).forEach(function (s) {
            Object.keys(s && s.set || {}).forEach(function (k) {
                var p = by[k] || {}, v = s.set[k], w = v;
                if (typeof v === "number" && (p.type === "float" || p.type === "int" || p.type === "angle")) {
                    if (typeof p.min === "number") w = Math.max(w, Math.fround(p.min));
                    if (typeof p.max === "number") w = Math.min(w, Math.fround(p.max));
                    if (w !== v) { s.set[k] = w; changed = true; }
                } else if (p.type === "point" && Array.isArray(v) && !v.every(function (x) { return x >= -1 && x <= 2; })) { delete s.set[k]; changed = true; }
            });
        });
        return changed ? JSON.stringify(m) : "";
    };
    // The call the app makes. taken: ids already used by the same pack, so equal names do not replace each other.
    AX.convertJson = function (s) {
        var ctx = JSON.parse(s), r;
        if (ctx.repair !== undefined) {
            try { return JSON.stringify({ ok: true, manifest: AX.repair(ctx.repair) }); } catch (e) { return JSON.stringify({ ok: true, manifest: "" }); }
        }
        r = AX.convert(ctx);
        if (r.ok && r.files) {
            var m = JSON.parse(r.files["plugin.json"]), k = 2, id = m.id;
            while ((ctx.taken || []).indexOf(m.id) >= 0) m.id = id + "-" + k++;
            if (m.id !== id) m.name = AX.clip(m.name, 58) + " " + (k - 1);
            if (r.notes.length) m.description = AX.clip((typeof m.description === "string" ? m.description + ". " : "") + r.notes.join(" "), 512);
            r.id = m.id;
            r.files["plugin.json"] = JSON.stringify(m, null, 1);
        }
        return JSON.stringify(r);
    };
})();
if (typeof module !== "undefined") module.exports = AX;
