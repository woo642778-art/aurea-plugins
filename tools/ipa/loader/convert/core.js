// Converts shader files AUREA does not read into .aureaplugin folders.
// Runs inside JavaScriptCore on the phone and inside Node for the tests:
//   AX.convert({name, text, files: {path: text}, images: {path: [w, h]}, lang}) ->
//     {ok, id, name, format, files: {path: text}, copy: {path: source path}, binary: {path: base64}, notes: []}
//     or {ok: false, error}
"use strict";
var AX = {};
(function () {
    function Refuse(ko, en) { this.ko = ko; this.en = en; }
    AX.Refuse = Refuse;
    AX.refuse = function (ko, en) { throw new Refuse(ko, en); };

    // Words GLSL 4.50 reserves (or AUREA's header uses) that older shaders use as names.
    var KEYWORDS = ("active asm atomic_uint attribute bool break buffer bvec2 bvec3 bvec4 case cast centroid class coherent common const continue " +
        "default discard dmat2 dmat3 dmat4 do double dvec2 dvec3 dvec4 else enum extern external false filter fixed flat float for fvec2 fvec3 fvec4 " +
        "goto half highp hvec2 hvec3 hvec4 if in inline inout input int interface invariant isampler2D ivec2 ivec3 ivec4 layout long lowp mat2 mat3 mat4 " +
        "mat2x2 mat2x3 mat2x4 mat3x2 mat3x3 mat3x4 mat4x2 mat4x3 mat4x4 mediump namespace noinline noperspective out output partition patch precise precision " +
        "public readonly resource restrict return sample sampler sampler1D sampler2D sampler3D samplerCube shared short sizeof smooth static struct subroutine " +
        "superp switch template texture2D texture2DArray texture3D this true typedef uint uniform union unsigned using uvec2 uvec3 uvec4 varying vec2 vec3 vec4 void volatile while writeonly").split(" ");
    var BUILTINS = ("radians degrees sin cos tan asin acos atan sinh cosh tanh asinh acosh atanh pow exp log exp2 log2 sqrt inversesqrt abs sign floor trunc round " +
        "roundEven ceil fract mod modf min max clamp mix step smoothstep isnan isinf floatBitsToInt floatBitsToUint intBitsToFloat uintBitsToFloat fma frexp ldexp " +
        "packUnorm2x16 packHalf2x16 unpackHalf2x16 length distance dot cross normalize faceforward reflect refract matrixCompMult outerProduct transpose determinant inverse " +
        "lessThan lessThanEqual greaterThan greaterThanEqual equal notEqual any all not bitfieldExtract bitfieldInsert bitfieldReverse bitCount findLSB findMSB " +
        "textureSize textureLod texture texelFetch textureOffset textureGrad textureGather textureProj dFdx dFdy fwidth noise1 noise2 noise3 noise4 memoryBarrier barrier main").split(" ");
    function set(a) { var r = Object.create(null); a.forEach(function (x) { r[x] = true; }); return r; }
    AX.KEYWORDS = set(KEYWORDS);
    AX.BUILTINS = set(BUILTINS);
    // Renamed wherever an old shader uses them as plain names.
    var OLD_NAMES = set(("max3 min3 mid3 active asm atomic_uint buffer cast class coherent common enum extern external filter fixed fvec2 fvec3 fvec4 goto half hvec2 hvec3 hvec4 inline input " +
        "interface long namespace noinline noperspective output partition patch precise public readonly resource restrict sample sampler shared short sizeof smooth static " +
        "subroutine superp template this typedef union unsigned using volatile writeonly").split(" "));

    // ---- small helpers ----
    AX.num = function (x) {
        x = Number(x);
        if (!isFinite(x)) x = 0;
        var s = String(+x.toPrecision(9));
        return /[.e]/.test(s) ? s : s + ".0";
    };
    function clip(s, n) { s = String(s).replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "\u2026" : s; }
    AX.clip = clip;
    AX.hash = function (s) {
        var h = 2166136261;
        for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
        return (h >>> 0).toString(16);
    };
    AX.slug = function (s) {
        var r = s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 44).replace(/-+$/, "");
        return r.length >= 2 && !/[^\x00-\x7f]/.test(s) ? r : (r ? r.slice(0, 34) + "-" : "") + AX.hash(s);
    };
    AX.base = function (p) { return p.replace(/^.*\//, ""); };
    AX.stem = function (p) { return AX.base(p).replace(/\.[^.]*$/, ""); };
    AX.human = function (s) {
        return s.replace(/^u_(?=.)/, "").replace(/[_\-]+/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2").trim().replace(/^./, function (c) { return c.toUpperCase(); }) || s;
    };

    // ---- tokenizer shared by the GLSL-like formats: comments become blanks, preprocessor lines keep their tokens ----
    var TOK = /\/\/[^\n]*|\/\*[\s\S]*?\*\/|\\\r?\n|\r?\n|[ \t\f\r]+|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?[a-zA-Z0-9_]*|[A-Za-z_]\w*|"(?:[^"\\\n]|\\.)*"|<<=|>>=|\+\+|--|<=|>=|==|!=|&&|\|\||\^\^|[-+*\/%&|^]=|<<|>>|./g;
    AX.lex = function (s) { return s.match(TOK) || []; };
    AX.isId = function (t) { return /^[A-Za-z_]\w*$/.test(t); };
    AX.clean = function (s) {
        s = s.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").replace(/\\\n/g, " ");
        return AX.lex(s).map(function (t) {
            if (t.slice(0, 2) === "//") return "";
            if (t.slice(0, 2) === "/*") return t.replace(/[^\n]+/g, " ");
            return /[^\x00-\x7f]/.test(t) ? " " : t;
        }).join("");
    };
    AX.nextTok = function (t, i, d) {
        for (i += d; i >= 0 && i < t.length; i += d) if (!/^\s*$/.test(t[i])) return i;
        return -1;
    };

    // ---- a plugin being built ----
    // sources: how every sampler name of the original is read. Samplers become plain ints, so they can be
    // passed to functions like the original did.
    function Plugin(ctx, format, flip) {
        this.ctx = ctx; this.format = format; this.flip = flip;
        this.params = []; this.ids = Object.create(null); this.decl = [];
        this.sources = []; this.notes = []; this.textures = {}; this.copy = {}; this.binary = {};
        this.uses = {}; this.passes = []; this.layers = 0;
    }
    AX.Plugin = Plugin;
    var P = Plugin.prototype;
    P.note = function (ko, en) { var s = this.ctx.lang === "ko" ? ko : en; if (this.notes.indexOf(s) < 0) this.notes.push(s); };
    P.id = function (name) {
        var b = ("axp_" + name.replace(/[^A-Za-z0-9]+/g, "_").replace(/_+/g, "_")).slice(0, 27).replace(/_+$/, ""), r = b, k = 2;
        while (this.ids[r]) r = b + "_" + k++;
        this.ids[r] = true;
        return r;
    };
    // Adds a control; returns the GLSL expression of its raw value.
    P.param = function (name, type, label, o) {
        var id = this.id(name), p = { id: id, type: type, label: AX.loc(label, 48) };
        for (var k in o || {}) if (o[k] !== undefined) p[k] = o[k];
        if (type === "float" || type === "int") {
            var mn = isFinite(p.min) ? +p.min : 0, mx = isFinite(p.max) ? +p.max : type === "int" ? 100 : 1, d = isFinite(p.default) ? +p.default : mn;
            if (mn > mx) { var t = mn; mn = mx; mx = t; }
            if (d < mn) mn = d;
            if (d > mx) mx = d;
            if (mn === mx) mx = mn + 1;
            if (type === "int") { mn = Math.floor(mn); mx = Math.ceil(mx); d = Math.round(d); }
            p.min = mn; p.max = mx; p.default = d;
        }
        if (type === "color" && Array.isArray(p.default)) p.default = "#" + p.default.map(function (x) { return ("0" + Math.round(Math.min(1, Math.max(0, x)) * 255).toString(16)).slice(-2).toUpperCase(); }).join("");
        if (type === "layerImage") this.layers++;
        this.params.push(p);
        return id;
    };
    // One control per component for vectors that are not a colour or a point.
    P.vector = function (name, glsl, n, label, def, min, max, type) {
        var self = this, c = [];
        for (var i = 0; i < n; i++) c.push(self.param(name + "_" + "xyzw"[i], type || "float", label + " " + "XYZW"[i], { default: def[i], min: min[i], max: max[i] }));
        return glsl + "(" + c.join(", ") + ")";
    };
    P.source = function (s) { this.sources.push(s); return this.sources.length - 1; };
    P.image = function (path, wrap, filter) {
        var n = "ax_img" + Object.keys(this.textures).length, ext = path.replace(/^.*\./, "").toLowerCase();
        if (["png", "jpg", "jpeg"].indexOf(ext) < 0) AX.refuse("이미지 형식 ." + ext + "는 지원되지 않습니다 (PNG, JPG만 가능): " + path, "Image type ." + ext + " is not supported (PNG or JPG only): " + path);
        this.textures[n] = { file: "textures/" + n + "." + ext, colorSpace: "data", wrap: wrap || "clamp", filter: filter || "linear" };
        this.copy["textures/" + n + "." + ext] = path;
        if (Object.keys(this.textures).length > 8) AX.refuse("이미지가 8개를 넘습니다", "More than 8 images");
        return n;
    };

    // GLSL shared by every converted shader.
    var PRE = [
        "vec3 ax_enc(vec3 c) { vec3 a = abs(c); return sign(c) * mix(a * 12.92, 1.055 * pow(max(a, vec3(1e-6)), vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), a)); }",
        "vec3 ax_dec(vec3 c) { vec3 a = abs(c); return sign(c) * mix(a / 12.92, pow((a + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), a)); }",
        "vec4 ax_straight(vec4 c) { return c.a > 0.0 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }",
        ""].join("\n");
    AX.PREP = PRE + "vec4 aurea_main(vec2 uv) {\n    vec4 c = SRC;\n    vec3 e = ax_enc(ax_straight(c).rgb), r = floor(e + 0.5);\n    e = mix(e, r + r * 1e-6, step(abs(e - r), vec3(2e-5)));  // pure black and white stay exact\n    return vec4(e * c.a, c.a);\n}\n";
    // GLSL leaves smoothstep undefined when the edges are equal or swapped; shaders rely on what the formula gives.
    AX.SMOOTH = "float ax_smooth(float a, float b, float x) { if (a == b) return x > a ? 1.0 : 0.0; float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }\n" + [2, 3, 4].map(function (n) {
        var c = "xyzw".slice(0, n).split("");
        return "vec" + n + " ax_smooth(vec" + n + " a, vec" + n + " b, vec" + n + " x) { return vec" + n + "(" + c.map(function (q) { return "ax_smooth(a." + q + ", b." + q + ", x." + q + ")"; }).join(", ") + "); }\n" +
            "vec" + n + " ax_smooth(float a, float b, vec" + n + " x) { return ax_smooth(vec" + n + "(a), vec" + n + "(b), x); }\n";
    }).join("");
    var NOISE = [
        "float ax_h(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); uint n = (q.x ^ q.y) * 1597334673u; return float(n >> 8) / 16777215.0; }",
        "vec4 ax_h4(vec2 p) { return vec4(ax_h(p), ax_h(p + vec2(37.0, 17.0)), ax_h(p + vec2(71.0, 113.0)), ax_h(p + vec2(131.0, 59.0))); }",
        "vec4 ax_noise(vec2 uv, bool gray) {",
        "    vec2 p = uv * 256.0 - 0.5, i = floor(p), f = p - i;",
        "    vec4 a = ax_h4(mod(i, 256.0)), b = ax_h4(mod(i + vec2(1.0, 0.0), 256.0)), c = ax_h4(mod(i + vec2(0.0, 1.0), 256.0)), d = ax_h4(mod(i + 1.0, 256.0));",
        "    vec4 n = mix(mix(a, b, f.x), mix(c, d, f.x), f.y);",
        "    return gray ? vec4(n.xxx, 1.0) : n;",
        "}", ""].join("\n");
    var WAVE = [
        "float ax_wave(float x) {",
        "    float s = 0.0;",
        "    for (int k = 1; k <= 12; k++) s += aurea_audio(float(k) / 14.0) * sin(AUREA_PI * 2.0 * (x * float(k * k) * 0.5 + aurea.time.x * float(k) * 1.7)) / float(k);",
        "    return clamp(0.5 + 0.35 * s, 0.0, 1.0);",
        "}", ""].join("\n");

    // Builds the shader of pass k from the converted body of the original.
    // pass: {body, call, size: [w, h] GLSL, scale, map: {name: source index}, globals, out}
    P.shader = function (k, pass, last) {
        var self = this, s = PRE, need = {}, inputs = {}, fy = this.flip ? "p.y = 1.0 - p.y; " : "";
        var used = Object.create(null);
        AX.lex(pass.body + " " + (pass.globals || "")).forEach(function (t) { used[t] = true; });
        s += "vec2 ax_full = aurea.layer.xy;\n" + this.decl.map(function (d) { return d + "\n"; }).join("");
        var raw = "", px = "", size = "", names = "", seen = {};
        Object.keys(pass.map).forEach(function (n) {
            names += "const int " + n + " = " + pass.map[n] + ";\n";
            if (!used[n] || seen[pass.map[n]]) return;
            seen[pass.map[n]] = true;
            var i = pass.map[n], o = self.sources[i], wrap = o.wrap === "repeat" ? "p = fract(p); " : o.wrap === "mirror" ? "p = 1.0 - abs(1.0 - mod(p, 2.0)); " : "";
            var hp = "vec2 h = 0.5 / vec2(textureSize(T, 0)); ", edge = o.wrap === "border" ? "if (any(lessThan(p, vec2(0.0))) || any(greaterThan(p, vec2(1.0)))) return vec4(0.0); " : "";
            var body, z = "ax_full", exact = "";
            if (o.kind === "source" || o.kind === "history" || o.kind === "layer") {
                var t = o.kind === "source" ? "ax_src" : o.kind === "history" ? "ax_hist" : "ax_in_" + o.param;
                need[t] = o;
                inputs[t] = t;
                body = edge + hp + wrap + "return ax_straight(textureLod(T, clamp(p, h, 1.0 - h), 0.0));";
                body = body.replace(/\bT\b/g, t);
                exact = "return ax_straight(texelFetch(" + t + ", clamp(p, ivec2(0), textureSize(" + t + ", 0) - 1), 0));";
            } else if (o.kind === "pass") {
                inputs["ax_t" + o.pass] = "ax_t" + o.pass;
                body = (edge + hp + wrap + "return textureLod(T, " + (o.nearest ? "(floor(clamp(p, 0.0, 0.999999) * ax_size(" + i + ")) + 0.5) / ax_size(" + i + ")" : "clamp(p, h, 1.0 - h)") + ", 0.0);").replace(/\bT\b/g, "ax_t" + o.pass);
                z = self.passes[o.pass].size;
            } else if (o.kind === "image") {
                body = "return textureLod(" + o.tex + ", p, 0.0);";
                z = "vec2(textureSize(" + o.tex + ", 0))";
            } else if (o.kind === "noise") {
                need.noise = true;
                body = "return ax_noise(p, " + !!o.gray + ");";
                z = "vec2(256.0)";
            } else if (o.kind === "fft" || o.kind === "wave") {
                self.uses.audio = true;
                need[o.kind] = true;
                z = "vec2(512.0, 2.0)";
                body = o.both ? "return vec4(vec3(p.y > 0.5 ? aurea_audio(clamp(p.x * 0.5, 0.0, 1.0)) : ax_wave(p.x)), 1.0);"
                    : o.kind === "fft" ? "return vec4(vec3(aurea_audio(clamp(p.x, 0.0, 1.0))), 1.0);" : "return vec4(vec3(ax_wave(p.x)), 1.0);";
                if (o.both) need.wave = true;
            } else body = "return vec4(0.0);";
            if (o.kind === "none") z = "vec2(1.0)";
            if (exact) px += "    if (s == " + i + ") " + exact + "\n";
            raw += "    if (s == " + i + ") { " + body + " }\n";
            size += "    if (s == " + i + ") return " + z + ";\n";
        });
        if (need.noise) s += NOISE;
        if (need.wave) s += WAVE;
        s += names + "vec2 ax_size(int s) {\n" + size + "    return ax_full;\n}\n";
        s += "vec4 ax_at(int s, vec2 p) {\n" + (fy ? "    " + fy + "\n" : "") + raw + "    return vec4(0.0);\n}\n";
        s += "vec4 ax_tex(int s, vec2 p) { return ax_at(s, p); }\n";
        if (used.ax_lod || used.ax_tex || used.ax_grad) {
            // No mipmaps here: a higher level is an average over the area it would cover.
            s += "vec4 ax_lod(int s, vec2 p, float l) {\n    if (l < 0.5) return ax_at(s, p);\n    vec2 r = 0.5 * exp2(l) / ax_size(s);\n    vec4 c = vec4(0.0);\n" +
                "    for (int i = 0; i < 16; i++) c += ax_at(s, p + (vec2(float(i % 4), float(i / 4)) - 1.5) * 0.5 * r);\n    return c / 16.0;\n}\n" +
                "vec4 ax_tex(int s, vec2 p, float bias) { return ax_lod(s, p, bias); }\n" +
                "vec4 ax_grad(int s, vec2 p, vec2 dx, vec2 dy) { vec2 z = ax_size(s); return ax_lod(s, p, 0.5 * log2(max(max(dot(dx * z, dx * z), dot(dy * z, dy * z)), 1e-6))); }\n" +
                "vec4 ax_tex(int s, vec3 d) { d = normalize(d); return ax_at(s, vec2(atan(d.z, d.x) / (2.0 * AUREA_PI) + 0.5, acos(clamp(d.y, -1.0, 1.0)) / AUREA_PI)); }\n" +
                "vec4 ax_tex(int s, vec3 d, float bias) { return ax_tex(s, d); }\nvec4 ax_lod(int s, vec3 d, float l) { return ax_tex(s, d); }\n";
        }
        if (used.ax_fetch) s += "vec4 ax_fetch(int s, ivec2 p, int l) { return ax_at(s, (vec2(p) + 0.5) * float(1 << max(l, 0)) / ax_size(s)); }\nvec4 ax_fetch(int s, ivec2 p, float l) { return ax_fetch(s, p, int(l)); }\n";
        if (used.ax_isize) s += "ivec2 ax_isize(int s, int l) { return ivec2(ax_size(s)) >> max(l, 0); }\nivec2 ax_isize(int s) { return ivec2(ax_size(s)); }\n";
        if (used.ax_px) s += "vec4 ax_px(int s, ivec2 p) {\n" + px + "    return vec4(0.0);\n}\n";  // one stored pixel, without a filter
        if (used.ax_smooth || used.ax_fall) s += AX.SMOOTH;
        if (used.ax_fall) s += "#define ax_fall(a, b, x) (1.0 - ax_smooth(b, a, x))\n";
        if (used.ax_proj) s += "vec4 ax_proj(int s, vec3 p) { return ax_at(s, p.xy / p.z); }\nvec4 ax_proj(int s, vec4 p) { return ax_at(s, p.xy / p.w); }\n";
        if (used.ax_off) s += "vec4 ax_off(int s, vec2 p, ivec2 o) { return ax_at(s, p + vec2(o) / ax_size(s)); }\n";
        s += "vec2 ax_res = " + pass.size + ";\n";
        s += "vec2 ax_uv = " + (this.flip ? "vec2(v_uv.x, 1.0 - v_uv.y)" : "v_uv") + ";\n";
        if (pass.quantized) s = s.replace(/vec2 ax_uv = .*\n$/, function (l) { return l + "vec2 ax_uvq = (floor(ax_uv * ax_res) + 0.5) / ax_res;\n"; });
        s += (pass.globals || "") + "// ---- original ----\n" + pass.body.trim() + "\n// ---- end ----\n";
        s += "vec4 aurea_main(vec2 uv) {\n    " + (pass.before || "") + "vec4 c = " + pass.call + ";\n";
        if (!last) s += "    return c;\n}\n";
        else {
            need.ax_src = { kind: "source" };
            inputs.ax_src = "ax_src";
            s += "    vec4 o = ax_straight(texture(ax_src, uv));\n" + (pass.alpha === "source" ? "    c.a = o.a;\n" : pass.alpha === "one" ? "    c.a = 1.0;\n" : "") +
                "    c = axp_ax_hdr > 0.5 ? vec4(clamp(c.rgb, 0.0, 16.0), clamp(c.a, 0.0, 1.0)) : clamp(c, 0.0, 1.0);\n" +
                "    c = mix(vec4(o.rgb * o.a, o.a), vec4(c.rgb * c.a, c.a), axp_ax_mix);\n" +
                "    return vec4(ax_dec(ax_straight(c).rgb) * c.a, c.a);\n}\n";
        }
        pass.need = need;
        pass.inputs = inputs;
        return s;
    };

    P.finish = function (o) {
        var self = this, files = {}, list = [];
        this.params.push({ id: "axp_ax_mix", type: "float", label: { ko: "원본과 섞기", en: "Amount", "pt-BR": "Intensidade" }, default: 1, min: 0, max: 1 });
        this.params.push({ id: "axp_ax_hdr", type: "bool", label: { ko: "HDR 유지 (1.0 초과)", en: "Keep HDR (over 1.0)", "pt-BR": "Manter HDR" }, default: false });
        var texts = this.passes.map(function (p, k) { return self.shader(k, p, k === self.passes.length - 1); });
        // Layers, the previous frame and the input are first turned into display colours, once per frame.
        var prep = {};
        this.passes.forEach(function (p) {
            for (var n in p.need) if (/^ax_(src$|hist$|in_)/.test(n)) prep[n] = p.need[n];
        });
        Object.keys(prep).sort().forEach(function (n) {
            var o = prep[n], src = o.kind === "source" ? "texture(aurea_source, uv)" : o.kind === "history" ? "texture(aurea_history, uv)"
                : o.param + "_connected ? texture(" + o.param + ", uv) : " + (o.fallback === "source" ? "texture(aurea_source, uv)" : "vec4(0.0)");
            if (o.kind === "history") self.uses.history = true;
            files["shaders/" + n + ".frag"] = AX.PREP.replace("SRC", src);
            list.push({ shader: "shaders/" + n + ".frag", target: n });
        });
        texts.forEach(function (t, k) {
            var p = self.passes[k], f = "shaders/pass" + k + ".frag", e = { shader: f };
            files[f] = t;
            if (k < texts.length - 1) {
                e.target = "ax_t" + k;
                var sc = Math.min(1, Math.max(0.125, p.scale || 1));
                if (sc < 1) e.scale = +sc.toFixed(4);
            }
            if (Object.keys(p.inputs).length) e.inputs = p.inputs;
            list.push(e);
            var n = Object.keys(p.inputs).length + Object.keys(self.textures).length + self.layers;
            if (n + (self.uses.history ? 1 : 0) + (self.uses.audio ? 1 : 0) > 11) AX.refuse("한 패스에서 읽는 이미지가 11개를 넘습니다", "A pass reads more than 11 images");
        });
        if (list.length > 32) AX.refuse("패스가 32개를 넘습니다 (" + list.length + "개)", "More than 32 passes (" + list.length + ")");
        var m = {
            aureaPlugin: 3.1, id: o.id || "ax." + this.format + "." + AX.slug(o.name), version: "1.0.0", name: AX.loc(o.name, 64),
            author: clip(o.author || "", 128) || undefined, description: AX.loc(o.description || o.name, 512), category: o.category || AX.CATEGORY[this.format], kind: "shader", colorSpace: "linear", params: this.params, passes: list
        };
        if (this.params.length > 248) m.parameterStorage = "texture";
        if (Object.keys(this.textures).length) m.textures = this.textures;
        if (Object.keys(this.uses).length) m.uses = Object.keys(this.uses);
        files["plugin.json"] = JSON.stringify(m, null, 1);
        return { ok: true, id: m.id, name: clip(o.name, 64), format: this.format, files: files, copy: this.copy, binary: this.binary, notes: this.notes };
    };
    AX.loc = function (t, n) {
        if (t && typeof t === "object") { var r = {}; for (var k in t) r[k] = clip(t[k], n); return r; }
        return clip(t || "?", n);
    };
    AX.CATEGORY = { isf: "ISF", shadertoy: "Shadertoy", glsl: "GLSL", transition: "GL Transitions", pixelbender: "Pixel Bender", dctl: "DCTL", lut: "LUT" };

    // ---- GLSL dialects (GLSL ES 1/3, GLSL 1.20) to the 4.50 AUREA compiles ----
    var CALLS = {
        texture2D: "ax_tex", texture: "ax_tex", textureCube: "ax_tex", texture2DRect: "ax_tex", texture2DLod: "ax_lod", texture2DLodEXT: "ax_lod", textureLod: "ax_lod", textureCubeLod: "ax_lod", textureCubeLodEXT: "ax_lod",
        texelFetch: "ax_fetch", textureSize: "ax_isize", textureGrad: "ax_grad", texture2DGradEXT: "ax_grad", texture2DProj: "ax_proj", textureProj: "ax_proj", textureOffset: "ax_off", texture3D: "ax_tex3", texture1D: "ax_tex1"
    };
    var ARITY = { pow: [2], mod: [2], min: [2], max: [2], step: [2], distance: [2], dot: [2], cross: [2], reflect: [2], atan: [1, 2], clamp: [3], mix: [3], smoothstep: [3], refract: [3], faceforward: [3], outerProduct: [2], matrixCompMult: [2] };
    // Local variables without a value start at zero, as WebGL and CPU hosts guarantee and a phone GPU does not.
    var ZERO = { "float": "0.0", "int": "0", "uint": "0u", "bool": "false", vec2: "vec2(0.0)", vec3: "vec3(0.0)", vec4: "vec4(0.0)", ivec2: "ivec2(0)", ivec3: "ivec3(0)", ivec4: "ivec4(0)", mat2: "mat2(0.0)", mat3: "mat3(0.0)", mat4: "mat4(0.0)" };
    function zeros(t) {
        var o = [], d = 0, par = 0, struct = 0, line = false;
        for (var i = 0; i < t.length; i++) {
            var x = t[i];
            if (x === "\n") line = false;
            if (x === "#" || x[0] === "#") line = true;
            if (x === "struct") struct = d + 1;
            if (x === "{") d++;
            if (x === "}") { if (d === struct) struct = 0; d--; }
            if (x === "(") par++;
            if (x === ")") par--;
            o.push(x);
            if (!d || par || struct || line || !Object.prototype.hasOwnProperty.call(ZERO, x) || !/^[;{}]$/.test(t[AX.nextTok(t, i, -1)] || ";")) continue;
            var j = i + 1, set = false, name = false, arr = false, q = 0, l = [];
            for (; j < t.length; j++) {
                var y = t[j];
                if (y === "\n" && /^#/.test(t[AX.nextTok(t, j, 1)] || "")) { name = null; break; }
                if (/^[(\[{]$/.test(y)) { if (y === "[" && !q && !set) arr = true; q++; }
                if (/^[)\]}]$/.test(y)) q--;
                if (!q && (y === "," || y === ";")) { if (name && !set && !arr) l.push(" = " + ZERO[x]); set = arr = name = false; }
                l.push(y);
                if (!q && y === ";") break;
                if (!q && y === "=") set = true;
                if (!q && !set && AX.isId(y)) name = true;
            }
            if (name === null || j >= t.length) continue;
            o.push.apply(o, l);
            i = j;
        }
        return o;
    }
    // rename: names replaced one to one. Returns {code, uniforms, outs, ins} with the global declarations taken out.
    AX.glsl = function (src, rename) {
        var t = AX.lex(AX.clean(src).replace(/^[ \t]*#[ \t]*(version|extension|pragma|line)\b.*$/gm, "")), depth = 0, out = [], uniforms = [], ins = [], outs = [], i;
        rename = rename || {};
        var own = Object.create(null);  // functions the shader defines itself keep their name
        for (i = 0; i < t.length; i++) {
            if (t[i] === "{") depth++;
            else if (t[i] === "}") depth--;
            else if (!depth && AX.isId(t[i]) && t[AX.nextTok(t, i, 1)] === "(") { var pv = t[AX.nextTok(t, i, -1)]; if (pv && AX.isId(pv) && pv !== "define") own[t[i]] = true; }
        }
        // A definition with the exact signature of a built-in clashes with it, so it gets its own name.
        var clash = Object.create(null), txt = t.join(""), re = /\b(float|vec[234]|i?vec[234]|int|mat[234]|bool)\s+(\w+)\s*\(([^()]*)\)\s*\{/g, q;
        while ((q = re.exec(txt))) if (AX.BUILTINS[q[2]] && q[2] !== "main" && (ARITY[q[2]] || [1]).indexOf(q[3].split(",").length) >= 0) clash[q[2]] = q[3].split(",").length;
        depth = 0;
        for (i = 0; i < t.length; i++) {
            var x = t[i];
            if (x === "{" || x === "(") depth++;
            else if (x === "}" || x === ")") depth--;
            if (!AX.isId(x)) {
                if (/^(\d|\.\d)/.test(x) && /[fFhH]$/.test(x) && !/^0x/i.test(x)) x = /[.eE]/.test(x) ? x.slice(0, -1) : x.slice(0, -1) + ".0";
                out.push(x);
                continue;
            }
            if (!depth && (x === "uniform" || x === "varying" || x === "attribute" || x === "in" || x === "out" || x === "precision" || x === "layout" || ((x === "flat" || x === "smooth") && /^(in|out|varying)$/.test(t[AX.nextTok(t, i, 1)])))) {
                var j = i, d = "";
                while (j < t.length && t[j] !== ";") d += t[j++];
                if (/\{/.test(d) && x !== "precision") AX.refuse("uniform 블록은 지원되지 않습니다", "Uniform blocks are not supported");
                var trail = /^[ \t]*$/.test(t[j + 1] || "") ? 2 : 1;
                d = d.replace(/layout\s*\([^)]*\)\s*/, "").replace(/^(flat|smooth)\s+/, "").replace(/\s+/g, " ").trim();
                var m = /^(uniform|varying|attribute|in|out) (?:(?:lowp|mediump|highp) )?(\w+) ?(.*)$/.exec(d);
                if (m) (m[1] === "uniform" ? uniforms : m[1] === "out" ? outs : ins).push({ type: m[2], names: m[3].split(/,(?![^(]*\))/).map(function (n) { return n.trim(); }) });
                i = j;
                continue;
            }
            if (x === "lowp" || x === "mediump" || x === "highp") continue;
            var nx = t[AX.nextTok(t, i, 1)], pr = t[AX.nextTok(t, i, -1)];
            if (pr === ".") { out.push(OLD_NAMES[x] ? "ax_f_" + x : x); continue; }
            if (x === "sampler2D" || x === "samplerCube" || x === "sampler2DRect" || false) { out.push("int"); continue; }
            if (x === "sampler3D") AX.refuse("3D 텍스처(sampler3D)는 지원되지 않습니다", "3D textures (sampler3D) are not supported");
            if (Object.prototype.hasOwnProperty.call(CALLS, x)) {
                if (own[x]) out.push("ax_u_" + x);
                else if (nx === "(" || pr === "define") out.push(CALLS[x]);
                else out.push("ax_u_" + x);
                continue;
            }
            if (x === "smoothstep" && !own[x] && nx === "(") {
                // smoothstep(r, r - w, x) falls from r - w to r; written that way, w = 0 means nothing beyond r.
                var e1 = AX.nextTok(t, AX.nextTok(t, i, 1), 1), c1 = AX.nextTok(t, e1, 1), e2 = AX.nextTok(t, c1, 1);
                out.push(AX.isId(t[e1] || "") && t[c1] === "," && t[e2] === t[e1] && t[AX.nextTok(t, e2, 1)] === "-" ? "ax_fall" : "ax_smooth");
                continue;
            }
            if (Object.prototype.hasOwnProperty.call(rename, x)) { out.push(rename[x]); continue; }
            if (OLD_NAMES[x]) { out.push(pr && /^(flat|smooth)$/.test(x) ? x : "ax_n_" + x); continue; }
            if (clash[x]) { out.push("ax_u_" + x); continue; }
            if (/^(gl_|aurea|AUREA)/.test(x) && !/^gl_(FrontFacing|PointCoord)$/.test(x)) { out.push("ax_g_" + x); continue; }
            out.push(x);
        }
        // Calls of that name with other types still mean the built-in one.
        var extra = Object.keys(clash).map(function (n) {
            return "float vec2 vec3 vec4".split(" ").map(function (ty) {
                if (new RegExp("\\b" + n + "\\s*\\(\\s*(in\\s+|const\\s+)*((low|medium|high)p\\s+)?" + ty + "\\b").test(txt.replace(/\breturn\b/g, "")) ) return "";
                var a = []; for (var z = 0; z < clash[n]; z++) a.push("abcd"[z]);
                if (!/^(sin|cos|tan|asin|acos|atan|sinh|cosh|tanh|pow|exp|log|exp2|log2|sqrt|inversesqrt|abs|sign|floor|trunc|round|ceil|fract|mod|min|max|clamp|mix|step|smoothstep|length|distance|dot)$/.test(n)) return "";
                return (/^(length|distance|dot)$/.test(n) ? "float" : ty) + " ax_u_" + n + "(" + a.map(function (v) { return ty + " " + v; }).join(", ") + ") { return " + n + "(" + a.join(", ") + "); }\n";
            }).join("");
        }).join("");
        return { extra: extra, code: extra + zeros(out).join("").replace(/\n{3,}/g, "\n\n"), uniforms: uniforms, ins: ins, outs: outs, own: own };
    };
    // "0.5", "vec3(1.0, 0.5, 0.0)", "true" -> [numbers]
    AX.numbers = function (s) {
        if (s === undefined || s === null) return [];
        s = String(s).replace(/\b[a-z]+[1-4]\s*\(/g, "(").replace(/\btrue\b/g, "1").replace(/\bfalse\b/g, "0");
        return (s.match(/-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/g) || []).map(Number);
    };
    // Turns the free uniforms of a shader into controls. comments: name -> default written in a comment.
    P.uniform = function (type, name, def) {
        var v = AX.numbers(def), label = AX.human(name), self = this;
        function f(i) { return v.length ? (v[i] !== undefined ? v[i] : v.length === 1 ? v[0] : 0) : undefined; }
        function range(x) { if (x === undefined) return [0, 1, 0.5]; var a = Math.abs(x); return [x < 0 ? -4 * a : 0, a <= 1 ? 1 : 4 * a, x]; }
        var n = /[234]$/.test(type) ? +type.slice(-1) : 1, r, e;
        if (/^mat|^sampler/.test(type) || /\[/.test(name)) AX.refuse("조절값 " + name + " (" + type + ")은 지원되지 않습니다", "Uniform " + name + " (" + type + ") is not supported");
        if (type === "bool") return "bool " + name + " = " + this.param(name, "bool", label, { default: !!f(0) }) + " > 0.5;";
        if (type === "int" || type === "uint") { r = range(f(0) === undefined ? 1 : f(0)); return type + " " + name + " = " + type + "(" + this.param(name, "int", label, { default: r[2], min: r[0], max: Math.max(r[1], 10) }) + ");"; }
        if (type === "float") { r = range(f(0)); return "float " + name + " = " + this.param(name, "float", label, { default: r[2], min: r[0], max: r[1] }) + ";"; }
        if (n >= 3 && /^vec/.test(type) && (/colou?r|col$|tint|shadow|light|background|bg/i.test(name) || (v.length >= 3 && v.every(function (x) { return x >= 0 && x <= 1; })))) {
            e = this.param(name, "color", label, { default: v.length ? [f(0), f(1), f(2)].concat(n === 4 ? [f(3)] : []).map(function (x) { return Math.min(1, Math.max(0, x)); }) : "#FFFFFF" });
            return type + " " + name + " = " + (n === 3 ? "ax_enc(" + e + ".rgb)" : "vec4(ax_enc(" + e + ".rgb), " + e + ".a)") + ";";
        }
        if (type === "vec2" && /cent(er|re)|point|pos|origin|mouse|focus/i.test(name) && (!v.length || v.every(function (x) { return x >= 0 && x <= 1; }))) {
            e = this.param(name, "point", label, { default: v.length ? [f(0), this.flip ? 1 - f(1) : f(1)] : [0.5, 0.5] });
            return "vec2 " + name + " = " + (this.flip ? "vec2(" + e + ".x, 1.0 - " + e + ".y)" : e) + ";";
        }
        if (!/^(vec|ivec|bvec)[234]$/.test(type)) AX.refuse("조절값 " + name + " (" + type + ")은 지원되지 않습니다", "Uniform " + name + " (" + type + ") is not supported");
        var rs = []; for (var i = 0; i < n; i++) rs.push(range(f(i)));
        if (type[0] === "b") return type + " " + name + " = " + type + "(greaterThan(" + self.vector(name, "vec" + n, n, label, rs.map(function (q) { return q[2] ? 1 : 0; }), [0, 0, 0, 0], [1, 1, 1, 1], "int") + ", vec" + n + "(0.5)));";
        return type + " " + name + " = " + self.vector(name, type, n, label, rs.map(function (q) { return q[2]; }), rs.map(function (q) { return q[0]; }), rs.map(function (q) { return q[1]; }), type[0] === "i" ? "int" : "float") + ";";
    };
    // Defaults written after a uniform: "uniform float x; // = 1.0" or "/* = 1.0 */"
    AX.defaults = function (src) {
        var r = Object.create(null), re = /uniform\s+(?:(?:lowp|mediump|highp)\s+)?\w+\s+(\w+)\s*(?:=\s*([^;]+?))?\s*(?:;|\/\*)([^\n]*)/g, m, q;
        while ((m = re.exec(src))) {
            if (m[2]) r[m[1]] = m[2];
            else if ((q = /=\s*([^;*]+)/.exec(m[3])) || (q = /^\s*\/\/\s*(-?[\d.]+)/.exec(m[3]))) r[m[1]] = q[1];
        }
        return r;
    };
})();
if (typeof module !== "undefined") module.exports = AX;
