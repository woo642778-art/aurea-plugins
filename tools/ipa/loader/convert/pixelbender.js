// Adobe Pixel Bender kernels (.pbk), the shader format After Effects and Photoshop could load.
"use strict";
if (typeof require !== "undefined") var AX = require("./core.js");
(function () {
    var TYPE = {
        pixel1: "float", pixel2: "vec2", pixel3: "vec3", pixel4: "vec4", float2: "vec2", float3: "vec3", float4: "vec4", int2: "ivec2", int3: "ivec3", int4: "ivec4", bool2: "bvec2", bool3: "bvec3", bool4: "bvec4",
        float2x2: "mat2", float3x3: "mat3", float4x4: "mat4", image1: "int", image2: "int", image3: "int", image4: "int", imageRef: "int"
    };
    var FN = { smoothStep: "ax_smooth", inverseSqrt: "inversesqrt", sample: "ax_pb_linear", sampleLinear: "ax_pb_linear", sampleNearest: "ax_pb_near", outCoord: "ax_pb_coord", pixelSize: "ax_pb_psize", outputPixelSize: "ax_pb_opsize", pixelAspectRatio: "ax_pb_par", dod: "ax_pb_dod", premultiply: "ax_pb_pre", unpremultiply: "ax_pb_unpre", luminance: "aurea_luma", evaluatePixel: "ax_pb_main", evaluateDependents: "ax_pb_dep", ax_n_sample: "ax_pb_linear" };
    var PRE = "vec2 ax_pb_coord() { return ax_uv * ax_res; }\nvec4 ax_pb_linear(int s, vec2 p) { return ax_at(s, p / ax_size(s)); }\nvec4 ax_pb_near(int s, vec2 p) { return ax_at(s, (floor(p) + 0.5) / ax_size(s)); }\n" +
        "vec2 ax_pb_psize(int s) { return vec2(1.0); }\nvec2 ax_pb_opsize() { return vec2(1.0); }\nfloat ax_pb_par(int s) { return 1.0; }\nvec4 ax_pb_dod(int s) { return vec4(0.0, 0.0, ax_size(s)); }\nvec4 ax_pb_pre(vec4 c) { return vec4(c.rgb * c.a, c.a); }\nvec4 ax_pb_unpre(vec4 c) { return ax_straight(c); }\n";
    // Skips a (...) or {...} or <...> block that starts at t[i]; returns the index after it.
    function block(t, i, a, b) { for (var d = 0; i < t.length; i++) { if (t[i] === a) d++; else if (t[i] === b && --d === 0) return i + 1; } return i; }
    AX.pixelbender = function (ctx, src) {
        var p = new AX.Plugin(ctx, "pixelbender", false), clean = src.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").replace(/^[ \t]*#(?:pragma|line).*$/gm, "");
        // Conditional code for Flash is dropped here, because the metadata has to be read without a compiler.
        clean = AX.clean(clean.replace(/"(?:[^"\\\n]|\\.)*"/g, function (q) { return q.replace(/\/\//g, "/\u0001/").replace(/\/\*/g, "/\u0001*").replace(/[^\x00-\x7f]/g, "?"); }));
        clean = AX.preprocessIf(clean, { AIF_FLASH_TARGET: 0, AIF_ATI: 0, AIF_NVIDIA: 0, AIF_INTEL: 0 });
        var defines = (clean.match(/^[ \t]*#.*$/gm) || []).join("\n");
        var t = AX.lex(clean.replace(/^[ \t]*#.*$/gm, "")).filter(function (x) { return !/^[ \t\f\r]+$/.test(x); }), i = 0, info = {}, name = AX.stem(ctx.name), map = {}, out = "", outName = "", outType = "vec4", deps = false, first = true;
        while (i < t.length && t[i] !== "kernel") i++;
        while (t[++i] === "\n");
        var kernel = t[i++];
        function skip() { while (t[i] === "\n") i++; }
        function meta() {
            var m = {}, j = i, e = block(t, i, "<", ">"), k;
            for (j = i + 1; j < e - 1;) {
                if (!AX.isId(t[j])) { j++; continue; }
                k = t[j++];
                while (t[j] === "\n") j++;
                if (t[j] !== ":") continue;
                var v = "";
                for (j++; j < e - 1 && t[j] !== ";"; j++) v += t[j];
                m[k] = v.trim();
            }
            i = e;
            return m;
        }
        function str(v) { return v ? v.replace(/^"|"$/g, "").replace(/\u0001/g, "").replace(/\|.*$/, "") : ""; }
        skip();
        if (t[i] === "<") info = meta();
        skip();
        if (t[i++] !== "{") AX.refuse("Pixel Bender 커널 본문을 찾을 수 없습니다", "The Pixel Bender kernel has no body");
        var end = block(t, i - 1, "{", "}") - 1, code = [], names = {};
        while (i < end) {
            var x = t[i];
            if (x === "parameter" || x === "input" || x === "output" || x === "dependent" || x === "region" || x === "const") {
                if (x === "region") {  // needed(), changed(), generated(): only hints for the host
                    while (i < end && t[i] !== "{" && t[i] !== ";") i++;
                    i = t[i] === "{" ? block(t, i, "{", "}") : i + 1;
                    continue;
                }
                if (x === "const") { while (i < end && t[i] !== ";") code.push(t[i++]); code.push(t[i++]); continue; }
                i++; skip();
                var type = t[i++]; skip();
                var n = t[i++], arr = ""; skip();
                if (t[i] === "[") { while (t[i] !== "]") arr += t[i++]; arr += t[i++]; skip(); }
                var m = {};
                if (t[i] === "<") { m = meta(); skip(); }
                if (t[i] === ";") i++;
                if (x === "input") {
                    names[n] = "ax_i_" + n;
                    if (first) { map["ax_i_" + n] = p.source({ kind: "source", wrap: "border" }); first = false; }
                    else map["ax_i_" + n] = p.source({ kind: "layer", param: p.param(n, "layerImage", AX.human(n), {}), fallback: "source", wrap: "border" });
                } else if (x === "output") { outName = "ax_o_" + n; names[n] = outName; outType = TYPE[type] || type; }
                else if (x === "dependent") { names[n] = "ax_d_" + n; p.decl.push((TYPE[type] || type) + " ax_d_" + n + arr + ";"); deps = true; }
                else { if (arr) AX.refuse("배열 조절값 " + n + "은 지원되지 않습니다", "Array parameter " + n + " is not supported"); names[n] = "ax_p_" + n; param(TYPE[type] || type, type, n, m); }
                continue;
            }
            code.push(x);
            if (x === "{") { var e2 = block(t, i, "{", "}"); for (i++; i < e2; i++) code.push(t[i]); continue; }
            i++;
        }
        function param(g, type, n, m) {
            var l = str(m.aeDisplayName) || str(m.displayName) || AX.human(n), d = AX.numbers(m.defaultValue), a = AX.numbers(m.minValue), b = AX.numbers(m.maxValue), ui = str(m.aeUIControl) || str(m.parameterType), v = "ax_p_" + n, k = /[234]$/.test(g) ? +g.slice(-1) : 1, q;
            if (g === "bool") return p.decl.push("bool " + v + " = " + p.param(n, "bool", l, { default: !!d[0] }) + " > 0.5;");
            if (g === "int" && /popup/i.test(ui) && m.aePopupString) {
                var o = str(m.aePopupString.replace(/\|/g, "\u0002")).split("\u0002");
                return p.decl.push("int " + v + " = int(" + p.param(n, "enum", l, { default: Math.max(0, Math.min(o.length - 1, d[0] || 0)), options: o.map(function (y) { return AX.clip(y, 48) || "?"; }) }) + " + 0.5);");
            }
            if (g === "int") return p.decl.push("int " + v + " = int(" + p.param(n, "int", l, { default: d[0], min: a[0], max: b[0] }) + ");");
            if (g === "float") {
                if (/angle/i.test(ui)) return p.decl.push("float " + v + " = degrees(" + p.param(n, "angle", l, { default: d[0] || 0 }) + ");");
                return p.decl.push("float " + v + " = " + p.param(n, "float", l, { default: d[0], min: a[0], max: b[0] }) + ";");
            }
            if (/color/i.test(ui) || (/^pixel[34]$/.test(type) && k >= 3)) {
                q = p.param(n, "color", l, { default: [0, 1, 2, 3].slice(0, k).map(function (j) { return Math.min(1, Math.max(0, d.length === 1 ? d[0] : d[j] === undefined ? 1 : d[j])); }) });
                return p.decl.push(g + " " + v + " = " + (k === 3 ? "ax_enc(" + q + ".rgb)" : "vec4(ax_enc(" + q + ".rgb), " + q + ".a)") + ";");
            }
            if (g === "vec2" && (/inputSize/i.test(ui) || (/^(in(put)?|out(put)?|im(a)?ge?|src|source|canvas)?_?(image)?_?(size|dimensions?|resolution|dims?)$/i.test(n) && Math.max.apply(null, b.concat(0)) >= 1000))) {
                p.note("크기 조절값 " + n + "은 레이어 크기로 자동 설정됩니다.", "The size control " + n + " follows the layer size on its own.");
                return p.decl.push("vec2 " + v + " = ax_full;");
            }
            var big = b.length && Math.max(b[0], b[1] === undefined ? b[0] : b[1]) > 64;
            if (g === "vec2" && (/point/i.test(ui) || (big && /cent|pos|point|orig|coord|focus/i.test(n)))) {
                // Points written in pixels of an unknown canvas start at the centre unless the default is relative.
                var w = b[0] || 1920, h = b[1] || b[0] || 1080, z = d.length ? [d[0] / w, (d[1] === undefined ? d[0] : d[1]) / h] : [0.5, 0.5];
                if (/point/i.test(ui) && !b.length) z = [0.5, 0.5];
                return p.decl.push("vec2 " + v + " = " + p.param(n, "point", l, { default: z.map(function (y) { return Math.min(2, Math.max(-1, y)); }) }) + " * ax_full;");
            }
            if (!/^(i?vec)[234]$/.test(g)) AX.refuse("조절값 " + n + " (" + type + ")은 지원되지 않습니다", "Parameter " + n + " (" + type + ") is not supported");
            function at(y, dflt) { return [0, 1, 2, 3].map(function (j) { return y.length === 1 ? y[0] : y[j] === undefined ? dflt : y[j]; }); }
            p.decl.push(g + " " + v + " = " + p.vector(n, g, k, l, at(d, 0), at(a, 0), at(b, 1), g[0] === "i" ? "int" : "float") + ";");
        }
        if (!outName) AX.refuse("출력(output)이 없는 커널입니다", "The kernel has no output");
        // Kernel-level names become their own names; local variables may still hide them like in the original.
        var user = AX.glsl(defines + "\n" + code.join(" ").replace(/ ?\n ?/g, "\n").replace(/\bin (?=\w+ \w+ [,)])/g, ""), TYPE);

        out = AX.lex(user.code).map(function (q) { return Object.prototype.hasOwnProperty.call(names, q) ? names[q] : q; });
        for (var j = 0; j < out.length; j++) if (Object.prototype.hasOwnProperty.call(FN, out[j]) && out[AX.nextTok(out, j, 1)] === "(") out[j] = FN[out[j]];
        for (j = 0; j < out.length; j++) if (/^ax_(i|p|d|o)_/.test(out[j]) && out[AX.nextTok(out, j, -1)] === ".") out[j] = out[j].slice(5);
        var body = out.join(""), call = outType === "vec4" ? outName : outType === "vec3" ? "vec4(" + outName + ", 1.0)" : outType === "vec2" ? "vec4(" + outName + ", 0.0, 1.0)" : "vec4(vec3(" + outName + "), 1.0)";
        p.passes.push({ map: map, size: "ax_full", body: body, globals: PRE + outType + " " + outName + " = " + outType + "(0.0);\n", before: (/\bax_pb_dep\s*\(/.test(body) ? "ax_pb_dep();\n    " : "") + "ax_pb_main();\n    ", call: call, alpha: first ? "one" : outType === "vec4" ? undefined : "source" });

        return p.finish({ name: AX.human(str(info.displayname) || str(info.displayName) || kernel || ctx.stem), author: str(info.vendor), description: str(info.description), id: "ax.pixelbender." + AX.slug(kernel || ctx.stem) });
    };
    // Resolves #if/#ifdef blocks whose conditions only use the given names and numbers; keeps #define lines.
    AX.preprocessIf = function (s, defs) {
        var on = [true], done = [], o = [];
        function live() { return on.every(Boolean); }
        function val(e) {
            e = e.replace(/defined\s*\(?\s*(\w+)\s*\)?/g, function (a, n) { return defs[n] !== undefined ? "1" : "0"; }).replace(/[A-Za-z_]\w*/g, function (n) { var v = defs[n]; return v === undefined ? "0" : isNaN(Number(v)) || v === "" ? "0" : "(" + Number(v) + ")"; }).replace(/(\d)[uUlLfF]+\b/g, "$1");
            if (!/^[\s\d.()+\-*\/%<>=!&|^~?:x]*$/.test(e) || !e.trim()) return false;
            try { return !!Function("return (" + e + ");")(); } catch (x) { return false; }
        }
        s.split("\n").forEach(function (l) {
            var m = /^\s*#\s*(\w+)\s*(.*)$/.exec(l), k = m && m[1];
            if (k === "if" || k === "ifdef" || k === "ifndef") { var v = k === "if" ? val(m[2]) : (defs[m[2].trim().split(/\W/)[0]] !== undefined) === (k === "ifdef"); on.push(v); done.push(v); }
            else if (k === "elif" && done.length) { v = !done[done.length - 1] && val(m[2]); on[on.length - 1] = v; if (v) done[done.length - 1] = true; }
            else if (k === "else" && done.length) { on[on.length - 1] = !done[done.length - 1]; done[done.length - 1] = true; }
            else if (k === "endif" && done.length) { on.pop(); done.pop(); }
            else if (live()) { if (k === "define") { var d = /^(\w+)(?:\s+(.*))?$/.exec(m[2]); if (d) defs[d[1]] = d[2] === undefined ? "" : d[2]; } else if (k === "undef") delete defs[m[2].trim()]; o.push(l); return; }
            o.push("");
        });
        return o.join("\n");
    };
})();
if (typeof module !== "undefined") module.exports = AX;
