// Shadertoy (single code, JSON export, or files of one project), GL Transitions and plain GLSL fragment shaders.
"use strict";
if (typeof require !== "undefined") var AX = require("./core.js");
(function () {
    var TOY = "iResolution iTime iGlobalTime iTimeDelta iFrame iFrameRate iMouse iDate iSampleRate iChannelTime iChannelResolution".split(" ");
    var CHANNEL = [{ ko: "원본", en: "Source" }, { ko: "다른 레이어", en: "Another layer" }, { ko: "노이즈 (흑백)", en: "Noise (gray)" }, { ko: "노이즈 (컬러)", en: "Noise (color)" }, { ko: "소리", en: "Sound" }];
    function toyGlobals(p, code) {
        var s = "vec3 iResolution = vec3(ax_res, 1.0);\nfloat iTime = aurea.time.x" + (p.speed ? " * " + p.speed : "") + ";\nfloat iGlobalTime = iTime;\nfloat iTimeDelta = 1.0 / max(aurea.time.z, 1.0);\nfloat iFrameRate = aurea.time.z;\n" +
            "int iFrame = int(aurea.time.y + 0.5);\nvec4 iDate = vec4(2026.0, 1.0, 1.0, iTime);\nfloat iSampleRate = 44100.0;\nfloat iChannelTime[4] = float[4](iTime, iTime, iTime, iTime);\n" +
            "vec3 iChannelResolution[4] = vec3[4](vec3(ax_size(iChannel0), 1.0), vec3(ax_size(iChannel1), 1.0), vec3(ax_size(iChannel2), 1.0), vec3(ax_size(iChannel3), 1.0));\n";
        if (/\biMouse\b/.test(code)) {
            if (!p.mouse) p.mouse = p.param("mouse", "point", { ko: "마우스 위치", en: "Mouse" }, { default: [0, 1] });
            s += "vec4 iMouse = vec4(vec2(" + p.mouse + ".x, 1.0 - " + p.mouse + ".y) * ax_res, vec2(" + p.mouse + ".x, 1.0 - " + p.mouse + ".y) * ax_res);\n";
        }
        return s;
    }
    // passes: [{name, code, channels: [spec, x4]}], the last one is the picture. spec: null (free channel) or a source.
    function toy(ctx, common, passes, o) {
        var p = new AX.Plugin(ctx, "shadertoy", true), all = common + passes.map(function (q) { return q.code; }).join("\n"), free = {}, usesSource = false;
        if (/\bi(Global)?Time\b|\biFrame\b/.test(all)) p.speed = p.param("speed", "float", { ko: "속도", en: "Speed" }, { default: 1, min: 0, max: 4 });
        function freeChannel(c) {
            if (free[c] !== undefined) return free[c];
            // What the channel held is not in the code: a control chooses it.
            var e = p.param("iChannel" + c, "enum", "iChannel" + c, { default: 0, options: CHANNEL }), l = p.param("iChannel" + c + "_layer", "layerImage", { ko: "iChannel" + c + " 레이어", en: "iChannel" + c + " layer" }, {});
            usesSource = true;
            return (free[c] = p.source({ kind: "choice", param: e, list: [p.source({ kind: "source" }), p.source({ kind: "layer", param: l, fallback: "source" }), p.source({ kind: "noise", gray: true }), p.source({ kind: "noise" }), p.source({ kind: "fft", both: true })] }));
        }
        passes.forEach(function (q, k) {
            // Older code of the same tools writes gl_FragColor in main() instead of using mainImage().
            var plain = !/\bmainImage\s*\(/.test(AX.clean(common + q.code)), g = AX.glsl(common + "\n" + q.code, { mainImage: "ax_mainImage", gl_FragColor: "ax_FragColor", gl_FragCoord: "ax_FragCoord", main: "ax_main" }), map = {}, choice = "";
            if (g.uniforms.length) g.uniforms.forEach(function (u) { u.names.forEach(function (n) { if (TOY.indexOf(n.replace(/\[.*/, "")) < 0 && !/^iChannel\d/.test(n)) p.decl.push(p.uniform(u.type, n, q.defaults && q.defaults[n])); }); });
            for (var c = 0; c < 4; c++) {
                var n = "iChannel" + c, s = q.channels[c];
                if (!new RegExp("\\b" + n + "\\b").test(g.code)) map[n] = p.none === undefined ? (p.none = p.source({ kind: "none" })) : p.none;
                else if (s === undefined || s === null) {
                    var i = freeChannel(c), src = p.sources[i];
                    src.list.forEach(function (x, j) { map["ax_c" + c + "_" + j] = x; });
                    choice += "int " + n + " = " + src.param + " < 0.5 ? ax_c" + c + "_0 : " + src.param + " < 1.5 ? ax_c" + c + "_1 : " + src.param + " < 2.5 ? ax_c" + c + "_2 : " + src.param + " < 3.5 ? ax_c" + c + "_3 : ax_c" + c + "_4;\n";
                } else { if (typeof s === "object") { if (s.kind === "source" || s.kind === "layer") usesSource = true; s = p.source(s); } map[n] = s; }
            }
            // iChannelN is a name in the original; the resolution array needs all four.
            var pass = { map: map, size: "ax_full", scale: 1, body: g.code, globals: choice + toyGlobals(p, all) + "vec4 ax_FragColor = vec4(0.0);\nvec4 ax_FragCoord = vec4(ax_uv * ax_res, 0.0, 1.0);\n", before: "vec4 ax_o = vec4(0.0, 0.0, 0.0, 1.0);\n    ax_mainImage(ax_o, ax_uv * ax_res);\n    ", call: "ax_o" };
            if (plain) { pass.before = "ax_main();\n    "; pass.call = g.outs.length ? g.outs[0].names[0] : "ax_FragColor"; }
            g.outs.forEach(function (o) { pass.globals += o.type + " " + o.names[0] + ";\n"; });
            p.passes.push(pass);
        });
        var img = p.passes[p.passes.length - 1];
        img.alpha = usesSource ? "source" : "one";
        if (p.sources.some(function (s) { return s.kind === "history"; })) p.note("이전 프레임을 쌓는 버퍼가 있어 원본과 다르게 보일 수 있습니다 (AUREA는 바로 전 프레임만 제공).", "A buffer feeds back into itself; AUREA only gives the frame right before, so it can look different.");
        return p.finish(o);
    }
    AX.shadertoy = function (ctx, src) {
        // VS Code "Shader Toy" directives: #iChannel0 "file://a.glsl", #include "x", #iUniform float x = 1.0 in { 0.0, 2.0 }
        var order = [], done = {}, defs = [];
        function load(name, text, depth) {
            if (depth > 6) AX.refuse("#include가 너무 깊습니다", "#include is nested too deeply");
            return text.replace(/^[ \t]*#[ \t]*include[ \t]+["<]([^">]+)[">].*$/gm, function (a, f) {
                var s = AX.sibling(ctx, f);
                if (!s || ctx.files[s] === undefined) AX.refuse("파일이 필요합니다: " + f + ". ZIP 하나로 묶어 주세요.", "Needs the file " + f + ". Put everything in one ZIP.");
                return load(s, ctx.files[s], depth + 1);
            }).replace(/^[ \t]*#[ \t]*iUniform[ \t]+(\w+)[ \t]+(\w+)[ \t]*(?:=[ \t]*([^\n]*?))?[ \t]*(?:in[ \t]*\{([^}]*)\})?[ \t]*$/gm, function (a, t, n, d) { defs.push([t.replace("color3", "vec3").replace("color4", "vec4"), n, d]); return "uniform " + t.replace("color3", "vec3").replace("color4", "vec4") + " " + n + ";"; });
        }
        function visit(name, text, stack) {
            if (done[name] !== undefined) return done[name];
            var ch = [null, null, null, null], code = load(name, text, 0).replace(/^[ \t]*#[ \t]*iChannel([0-3])(::\w+)?[ \t]*(.*)$/gm, function (a, c, opt, v) {
                if (opt) return "";
                v = v.replace(/^"|"\s*$/g, "").replace(/^file:\/\//, "").trim();
                if (v === "self" || v === AX.base(name)) ch[c] = { kind: "history" };
                else if (/^sound|\.(mp3|ogg|wav)$/i.test(v)) ch[c] = { kind: "fft", both: true };
                else if (/^keyboard/i.test(v)) ch[c] = { kind: "none" };
                else {
                    var s = AX.sibling(ctx, v);
                    if (!s) AX.refuse("파일이 필요합니다: " + v + ". ZIP 하나로 묶어 주세요.", "Needs the file " + v + ". Put everything in one ZIP.");
                    if (ctx.files[s] === undefined) ch[c] = { image: s };
                    else if (stack.indexOf(s) >= 0) ch[c] = { kind: "history" };
                    else ch[c] = { ref: visit(s, ctx.files[s], stack.concat([name])) };
                }
                return "";
            });
            var d = {};
            defs.forEach(function (x) { d[x[1]] = x[2]; });
            order.push({ name: name, code: code, channels: ch, defaults: d });
            return (done[name] = order.length - 1);
        }
        var every = src + Object.keys(ctx.files).filter(function (f) { return src.indexOf(AX.base(f)) >= 0; }).map(function (f) { return ctx.files[f]; }).join("\n");
        if (/#[ \t]*pragma[ \t]+glslify/.test(every)) AX.refuse("glslify 모듈을 쓰는 셰이더는 묶인(bundled) 코드가 필요합니다", "A shader that uses glslify modules must be bundled first");
        if (/^[ \t]*#[ \t]*i(Vertex|Keyboard|FirstPersonControls)\b/m.test(every)) AX.refuse("키보드, 카메라 조작, 정점 셰이더를 쓰는 Shadertoy는 지원되지 않습니다", "Shadertoys that use the keyboard, camera controls or a vertex shader are not supported");
        visit(ctx.name, src, []);
        return finishToy(ctx, "", order, { name: AX.human(ctx.stem), category: "Shadertoy" });
    };
    function finishToy(ctx, common, order, o) {
        // Images are registered on the plugin while it is built.
        order.forEach(function (q) {
            q.channels = q.channels.map(function (c) { return c && c.ref !== undefined ? { kind: "pass", pass: c.ref, wrap: c.wrap } : c && c.image ? { kind: "file", path: c.image, wrap: c.wrap || "repeat" } : c; });
        });
        return toy(ctx, common, order, o);
    }
    var old = AX.Plugin.prototype.source;
    AX.Plugin.prototype.source = function (s) {
        if (s.kind === "file") s = { kind: "image", tex: this.image(s.path, s.wrap) };
        return old.call(this, s);
    };
    // Shadertoy API / browser extension export
    AX.shadertoyJson = function (ctx, j) {
        if (Array.isArray(j)) j = j[0];
        j = j.Shader || j;
        var rp = j.renderpass || [], common = "", bufs = [], image = null, info = j.info || {}, at = {};
        rp.forEach(function (r) {
            if (r.type === "common") common += r.code + "\n";
            else if (r.type === "buffer") bufs.push(r);
            else if (r.type === "image") image = r;
            else if (r.type === "cubemap") AX.refuse("큐브맵 패스는 지원되지 않습니다", "Cube map passes are not supported");
        });
        if (!image) AX.refuse("Shadertoy JSON에 image 패스가 없습니다", "The Shadertoy JSON has no image pass");
        bufs.sort(function (a, b) { return String(a.name) < String(b.name) ? -1 : 1; });
        bufs.forEach(function (b, k) { at[String(((b.outputs || [])[0] || {}).id)] = k; });
        var order = bufs.concat([image]).map(function (r, k) {
            var ch = [{ kind: "none" }, { kind: "none" }, { kind: "none" }, { kind: "none" }];
            (r.inputs || []).forEach(function (i) {
                var t = i.ctype || i.type, w = (i.sampler || {}).wrap === "repeat" ? "repeat" : undefined, f = AX.sibling(ctx, String(i.src || i.filepath || ""));
                if (t === "buffer") { var b = at[String(i.id)]; ch[i.channel] = b === undefined ? { kind: "history", wrap: w } : b < k ? { ref: b, wrap: w } : { kind: "history", wrap: w }; }
                else if (t === "texture" || t === "volume" || t === "cubemap") ch[i.channel] = f ? { image: f, wrap: w } : null;
                else if (/music|mic/.test(t)) ch[i.channel] = { kind: "fft", both: true };
                else if (t === "video" || t === "webcam") ch[i.channel] = { kind: "source" };
            });
            return { name: r.name || r.type, code: r.code, channels: ch };
        });
        return finishToy(ctx, common, order, { name: info.name || AX.human(ctx.stem), author: info.username ? info.username + " (Shadertoy)" : "", description: String(info.description || "").replace(/\[\/?\w+[^\]]*\]/g, ""), id: info.id ? "ax.shadertoy." + String(info.id).toLowerCase().replace(/[^a-z0-9]/g, "") : undefined });
    };

    AX.transition = function (ctx, src) {
        var p = new AX.Plugin(ctx, "transition", true), g = AX.glsl(src, {}), d = AX.defaults(src), map = {};
        p.param("progress", "float", { ko: "진행 (0~1, 키프레임)", en: "Progress (0-1, keyframes)" }, { default: 0.5, min: 0, max: 1 });
        p.param("auto", "float", { ko: "자동 진행 시간 (초, 0 = 끔)", en: "Automatic length (s, 0 = off)" }, { default: 0, min: 0, max: 10 });
        map.ax_from = p.source({ kind: "source" });
        map.ax_to = p.source({ kind: "layer", param: p.param("to", "layerImage", { ko: "다음 장면 (레이어)", en: "Next scene (layer)" }, {}), fallback: "" });
        g.uniforms.forEach(function (u) {
            u.names.forEach(function (n) {
                if (/^(progress|ratio|from|to)$/.test(n)) return;
                if (/^sampler/.test(u.type)) map[n] = p.source({ kind: "layer", param: p.param(n, "layerImage", AX.human(n), {}), fallback: "source" });
                else p.decl.push(p.uniform(u.type, n, d[n]));
            });
        });
        p.passes.push({
            map: map, size: "ax_full", body: g.code, call: "transition(ax_uv)",
            globals: "float progress = axp_auto > 0.0 ? clamp(aurea.time.x / axp_auto, 0.0, 1.0) : axp_progress;\nfloat ratio = ax_res.x / max(ax_res.y, 1.0);\nvec4 getFromColor(vec2 p) { return ax_at(ax_from, p); }\nvec4 getToColor(vec2 p) { return ax_at(ax_to, p); }\n"
        });
        var a = /author\s*:\s*([^\n*]+)/i.exec(src), l = /license\s*:\s*([^\n*]+)/i.exec(src);
        return p.finish({ name: AX.human(ctx.stem), author: a && a[1], description: "GL Transition" + (l ? " (" + l[1].trim() + ")" : "") });
    };

    // Fragment shaders of web tools (glslsandbox, three.js, The Book of Shaders ...)
    AX.fragment = function (ctx, src) {
        if (/#[ \t]*pragma[ \t]+glslify/.test(src)) AX.refuse("glslify 모듈을 쓰는 셰이더는 묶인(bundled) 코드가 필요합니다", "A shader that uses glslify modules must be bundled first");
        var p = new AX.Plugin(ctx, "glsl", true), d = AX.defaults(src), map = {}, glob = "vec4 ax_FragColor = vec4(0.0);\nvec4 ax_FragCoord = vec4(ax_uv * ax_res, 0.0, 1.0);\n", hasSrc = false;
        var g = AX.glsl(src, { gl_FragColor: "ax_FragColor", gl_FragCoord: "ax_FragCoord", main: "ax_main" });
        g.outs.forEach(function (o) { glob += o.type + " " + o.names[0] + ";\n"; });
        g.uniforms.forEach(function (u) {
            u.names.forEach(function (n) {
                var k = n.toLowerCase().replace(/^[ui]_?(?=[a-z])/, "").replace(/_/g, "");
                if (/^sampler/.test(u.type)) {
                    if (/back|prev|feedback/.test(k)) map[n] = p.source({ kind: "history" });
                    else if (!hasSrc) { map[n] = p.source({ kind: "source" }); hasSrc = true; }
                    else map[n] = p.source({ kind: "layer", param: p.param(n, "layerImage", AX.human(n), {}), fallback: "source" });
                } else if (/^(time|globaltime|elapsed|elapsedtime|clock)$/.test(k)) glob += u.type + " " + n + " = " + u.type + "(aurea.time.x);\n";
                else if (/^(resolution|screensize|viewport|size|res|screen|texturesize|imagesize|dimensions|texsize)$/.test(k) && /^vec[234]$/.test(u.type)) glob += u.type + " " + n + " = " + (u.type === "vec2" ? "ax_res" : u.type === "vec3" ? "vec3(ax_res, 1.0)" : "vec4(ax_res, 1.0 / ax_res)") + ";\n";
                else if (/^(texelsize|pixelsize|pixel|onepixel|invresolution)$/.test(k) && u.type === "vec2") glob += "vec2 " + n + " = 1.0 / ax_res;\n";
                else if (/^frame(count|index)?$/.test(k)) glob += u.type + " " + n + " = " + u.type + "(aurea.time.y);\n";
                else if (/^mouse(pos|position)?$/.test(k) && /^vec[24]$/.test(u.type)) {
                    var m = p.param(n, "point", { ko: "마우스 위치", en: "Mouse" }, { default: [0.5, 0.5] }), px = n === "mouse" ? "" : " * ax_res";
                    glob += u.type + " " + n + " = " + (u.type === "vec2" ? "vec2(" + m + ".x, 1.0 - " + m + ".y)" + px : "vec4(vec2(" + m + ".x, 1.0 - " + m + ".y)" + px + ", 0.0, 0.0)") + ";\n";
                } else p.decl.push(p.uniform(u.type, n, d[n]));
            });
        });
        g.ins.forEach(function (v) {
            v.names.forEach(function (n) {
                var c = /colou?r/i.test(n) ? "1.0" : /norm/i.test(n) ? "0.0, 0.0, 1.0" : "";
                glob += v.type + " " + n + " = " + (v.type === "vec2" ? /pos/i.test(n) ? "ax_uv * 2.0 - 1.0" : "ax_uv" : v.type === "vec3" ? "vec3(" + (c || "ax_uv, 0.0") + ")" : v.type === "vec4" ? "vec4(" + (c === "1.0" ? c : "ax_uv, 0.0, 1.0") + ")" : v.type + "(0)") + ";\n";
            });
        });
        var out = g.outs.length ? g.outs[0].names[0] : "ax_FragColor", vec3 = g.outs.length && g.outs[0].type === "vec3";
        p.passes.push({ map: map, size: "ax_full", body: g.code, globals: glob, before: "ax_main();\n    ", call: vec3 ? "vec4(" + out + ", 1.0)" : out, alpha: hasSrc ? undefined : "one" });
        return p.finish({ name: AX.human(ctx.stem) });
    };
})();
if (typeof module !== "undefined") module.exports = AX;
