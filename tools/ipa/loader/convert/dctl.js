// DaVinci Resolve DCTL (.dctl). DCTL is C, so it is parsed with types and written again as GLSL:
// C converts between int, float and bool on its own, passes arrays by reference and has pointers; GLSL does not.
"use strict";
if (typeof require !== "undefined") { var AX = require("./core.js"); require("./lut.js"); require("./pixelbender.js"); }
(function () {
    var VEC = { float2: "vec2", float3: "vec3", float4: "vec4", int2: "ivec2", int3: "ivec3", int4: "ivec4", uint2: "uvec2", uint3: "uvec3", uint4: "uvec4" };
    var DROP = { __DEVICE__: 1, __CONSTANT__: 1, __CONSTANTREF__: 1, __PRIVATE__: 1, __GLOBAL__: 1, __THREAD__: 1, inline: 1, "static": 1, "extern": 1, __HOSTDEVICE__: 1, "volatile": 1, __inline__: 1, "register": 1 };
    // name: [GLSL, kind] kind 1: every argument becomes float (vectors allowed), "i": integers
    var FN = {
        _fabs: "abs", _powf: "ax_pow", _logf: "log", _log2f: "log2", _log10f: "ax_log10", _expf: "exp", _exp2f: "exp2", _exp10f: "ax_exp10", _copysignf: "ax_copysign", _fmaxf: "max", _fminf: "min", _fmax: "max", _fmin: "min",
        _clampf: "clamp", _saturatef: "ax_sat", _sqrtf: "sqrt", _cbrtf: "ax_cbrt", _ceilf: "ceil", _ceil: "ceil", _floorf: "floor", _floor: "floor", _truncf: "trunc", _trunc: "trunc", _round: "ax_round", _roundf: "ax_round", _fmod: "ax_fmod", _fmodf: "ax_fmod",
        _hypotf: "ax_hypot", _cosf: "cos", _sinf: "sin", _cospif: "ax_cospi", _sinpif: "ax_sinpi", _tanf: "tan", _acosf: "acos", _asinf: "asin", _atanf: "atan", _atan2f: "atan", _acoshf: "acosh", _asinhf: "asinh", _atanhf: "atanh", _coshf: "cosh", _sinhf: "sinh", _tanhf: "tanh",
        _fdimf: "ax_fdim", _fmaf: "fma", _rsqrtf: "inversesqrt", _fdivide: "ax_div", _frecip: "ax_rcp", _mix: "mix", _fract: "ax_fract1", _sign: "sign", _step: "step", _smoothstep: "ax_smooth", _radians: "radians", _degrees: "degrees",
        fabs: "abs", powf: "ax_pow", pow: "ax_pow", sqrtf: "sqrt", sqrt: "sqrt", expf: "exp", exp: "exp", logf: "log", log: "log", log2f: "log2", log10f: "ax_log10", sinf: "sin", cosf: "cos", tanf: "tan", sin: "sin", cos: "cos", tan: "tan", floorf: "floor", ceilf: "ceil", floor: "floor", ceil: "ceil",
        fmaxf: "max", fminf: "min", fmax: "max", fmin: "min", fmodf: "ax_fmod", fmod: "ax_fmod", atan2f: "atan", atan2: "atan", atanf: "atan", acosf: "acos", asinf: "asin", tanhf: "tanh", round: "ax_round", roundf: "ax_round", hypotf: "ax_hypot", copysignf: "ax_copysign", dot: "dot", length: "length", normalize: "normalize", cross: "cross", mix: "mix", clamp: "clamp", _mixf: "mix", lerp: "mix", _lerp: "mix",
        smoothstep: "ax_smooth", step: "step", reflect: "reflect", atan: "atan", asin: "asin", acos: "acos", fract: "ax_fract1", fractf: "ax_fract1", log2: "log2", log10: "ax_log10", exp2: "exp2", exp2f: "exp2", sinh: "sinh", cosh: "cosh", tanh: "tanh", sinhf: "sinh", coshf: "cosh", cbrt: "ax_cbrt", cbrtf: "ax_cbrt", trunc: "trunc", truncf: "trunc", sign: "sign", radians: "radians", degrees: "degrees", distance: "distance", hypot: "ax_hypot", fdim: "ax_fdim", saturate: "ax_sat", rsqrt: "inversesqrt", copysign: "ax_copysign", _dot: "dot", _length: "length", _normalize: "normalize", _cross: "cross", _distance: "distance", _reflect: "reflect", _fractf: "ax_fract1", _atan2: "atan", _sqrt: "sqrt", _pow: "ax_pow", _exp: "exp", _log: "log", _sin: "sin", _cos: "cos", _tan: "tan"
    };
    var SCALAR_RESULT = { dot: 1, length: 1, distance: 1 };
    var LIB = [
        "float ax_pow(float a, float b) { if (a >= 0.0) return a == 0.0 ? (b == 0.0 ? 1.0 : 0.0) : pow(a, b); float r = pow(-a, b); return b == floor(b) ? (mod(b, 2.0) > 0.5 ? -r : r) : 0.0; }",
        "float ax_log10(float x) { return log(x) * 0.4342944819; }", "float ax_exp10(float x) { return exp(x * 2.302585093); }",
        "float ax_copysign(float a, float b) { return b < 0.0 ? -abs(a) : abs(a); }", "float ax_sat(float x) { return clamp(x, 0.0, 1.0); }", "float ax_cbrt(float x) { return sign(x) * pow(abs(x), 1.0 / 3.0); }",
        "float ax_round(float x) { return sign(x) * floor(abs(x) + 0.5); }", "float ax_fmod(float a, float b) { return a - b * trunc(a / b); }", "float ax_hypot(float a, float b) { return length(vec2(a, b)); }",
        "float ax_cospi(float x) { return cos(x * AUREA_PI); }", "float ax_sinpi(float x) { return sin(x * AUREA_PI); }", "float ax_fdim(float a, float b) { return max(a - b, 0.0); }", "float ax_div(float a, float b) { return a / b; }",
        "float ax_rcp(float a) { return 1.0 / a; }", "float ax_fract1(float x) { return x - floor(x); }",
        "uint ax_hashu(uint x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }", "float ax_rand(uint s) { return float(ax_hashu(s) >> 8) / 16777216.0; }",
        "float ax_tex2D(int t, float x, float y) { if (x == floor(x) && y == floor(y)) return ax_px(t / 4, ivec2(x, y))[t % 4]; return ax_at(t / 4, (vec2(x, y) + 0.5) / ax_full)[t % 4]; }", "float ax_ldexp(float x, int e) { return x * exp2(float(e)); }",
        "float ax_frexp(float x, out int e) { return frexp(x, e); }", ""].join("\n");
    function bad(ko, en) { AX.refuse(ko, en); }

    // ---- preprocessor ----
    function preprocess(ctx, src, name, defs, depth, sink) {
        if (depth > 8) bad("#include가 너무 깊습니다", "#include is nested too deeply");
        var on = [true], done = [], out = [];
        src = src.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").replace(/\\\n/g, " ");
        // Controls first: their labels are free text (apostrophes, commas in braces)
        src = src.replace(/\/\*[\s\S]*?\*\//g, function (c) { return c.replace(/[^\n]/g, " "); }).replace(/\/\/[^\n]*/g, "");
        src = src.replace(/'(\\?)([^\n'])'/g, function (a, e, c) { return " " + (e ? { n: 10, t: 9, r: 13, "0": 0 }[c] === undefined ? c.charCodeAt(0) : { n: 10, t: 9, r: 13, "0": 0 }[c] : c.charCodeAt(0)) + " "; });
        function live() { return on.every(Boolean); }
        function cond(e) {
            e = e.replace(/defined\s*(?:\(\s*(\w+)\s*\)|(\w+))/g, function (a, x, y) { return defs[x || y] ? "1" : "0"; });
            e = expand(AX.lex(e), defs, 0).join("").replace(/[A-Za-z_]\w*/g, "0").replace(/(\d)[uUlLfF]+\b/g, "$1");
            if (!/^[\s\d.()+\-*\/%<>=!&|^~?:]*$/.test(e) || !e.trim()) return false;
            try { return !!Function("return (" + e + ");")(); } catch (x) { return false; }
        }
        src.split("\n").forEach(function (l) {
            var m = /^\s*#\s*(\w+)\s*(.*)$/.exec(l), k = m && m[1], v;
            if (k === "if" || k === "ifdef" || k === "ifndef") { v = !live() ? false : k === "if" ? cond(m[2]) : !!defs[m[2].trim().split(/\W/)[0]] === (k === "ifdef"); on.push(v); done.push(v); }
            else if (k === "elif") { v = !done[done.length - 1]; on[on.length - 1] = true; v = v && live() && cond(m[2]); on[on.length - 1] = v; if (v) done[done.length - 1] = true; }
            else if (k === "else") { on[on.length - 1] = !done[done.length - 1]; done[done.length - 1] = true; }
            else if (k === "endif") { on.pop(); done.pop(); }
            else if (!live()) { /* skipped */ }
            else if (k === "define") {
                var d = /^(\w+)(\(([^)]*)\))?\s*(.*)$/.exec(m[2]);
                if (d) defs[d[1]] = { args: d[2] ? d[3].split(",").map(function (x) { return x.trim(); }).filter(Boolean) : null, body: AX.lex(d[4].trim()) };
            } else if (k === "undef") delete defs[m[2].trim()];
            else if (k === "include") {
                var f = (/["<]([^">]+)[">]/.exec(m[2]) || [])[1] || "", s = AX.sibling(ctx, f);
                if (!s || ctx.files[s] === undefined) bad("헤더 파일이 필요합니다: " + f + ". DCTL과 함께 ZIP 하나로 묶어 주세요.", "Needs the header " + f + ". Put it in one ZIP with the DCTL.");
                out.push(preprocess(ctx, ctx.files[s], s, defs, depth + 1, sink));
            } else if (!k) out.push(l);
        });
        return out.join("\n");
    }
    function expand(t, defs, depth, hide) {
        var o = [], i;
        if (depth > 40) return t;
        for (i = 0; i < t.length; i++) {
            var x = t[i], d = Object.prototype.hasOwnProperty.call(defs, x) ? defs[x] : null;
            if (!d || (hide && hide[x])) { o.push(x); continue; }
            var h = Object.assign({}, hide); h[x] = true;
            if (!d.args) { o.push.apply(o, expand(d.body, defs, depth + 1, h)); continue; }
            var j = AX.nextTok(t, i, 1);
            if (t[j] !== "(") { o.push(x); continue; }
            var a = [[]], n = 1;
            for (j++; j < t.length; j++) {
                if (/^[(\[{]$/.test(t[j])) n++;
                if (/^[)\]}]$/.test(t[j]) && --n === 0) break;
                if (t[j] === "," && n === 1) a.push([]); else a[a.length - 1].push(t[j]);
            }
            var body = [];
            d.body.forEach(function (y) { var k = d.args.indexOf(y); if (k < 0) body.push(y); else body.push.apply(body, expand(a[k] || [], defs, depth + 1, hide)); });
            o.push.apply(o, expand(body, defs, depth + 1, h));
            i = j;
        }
        return o;
    }

    // ---- parser ----
    function Parser(t) { this.t = t; this.i = 0; this.types = Object.create(null); this.structs = Object.create(null); this.enums = Object.create(null); this.consts = Object.create(null); }
    var Q = Parser.prototype;
    Q.peek = function (k) { return this.t[this.i + (k || 0)]; };
    Q.eat = function (x) { if (this.t[this.i] === x) { this.i++; return true; } return false; };
    Q.need = function (x) { if (!this.eat(x)) bad("DCTL 문법을 읽을 수 없습니다: '" + x + "' 자리에 '" + this.t.slice(this.i, this.i + 6).join(" ") + "'", "Cannot parse the DCTL: expected '" + x + "' at '" + this.t.slice(this.i, this.i + 6).join(" ") + "'"); };
    var BASE = { "float": "float", "double": "float", half: "float", "int": "int", "uint": "uint", "bool": "bool", "void": "void", __TEXTURE__: "tex", "short": "int", "long": "int", "char": "int", uchar: "uint", ushort: "uint", size_t: "uint", uint32_t: "uint", int32_t: "int", __TEXTURE2D__: "tex", "unsigned": "uint", "signed": "int" };
    Q.isType = function (x) { return x === "const" || x === "struct" || x === "enum" || DROP[x] === 1 || BASE[x] !== undefined && Object.prototype.hasOwnProperty.call(BASE, x) || Object.prototype.hasOwnProperty.call(VEC, x) || this.types[x] !== undefined; };
    // qualifiers and base type -> {t, konst, constant}
    Q.type = function () {
        var r = { t: null, konst: false, constant: false };
        for (;;) {
            var x = this.peek();
            if (x === "const") { r.konst = true; this.i++; }
            else if (DROP[x] === 1) { if (x === "__CONSTANT__") r.constant = true; if (x === "__CONSTANTREF__") r.konst = true; this.i++; }
            else if (r.t) break;
            else if (x === "struct" || x === "union") { this.i++; if (this.peek(1) === "{" || this.peek() === "{") r.t = this.struct(this.peek() === "{" ? "ax_anon" + this.i : this.t[this.i++]); else r.t = this.types[this.t[this.i++]] || "?"; }
            else if (x === "enum") { this.i++; if (this.peek() !== "{") this.i++; if (this.peek() === "{") this.enumBody(); r.t = "int"; }
            else if (x === "unsigned" || x === "signed" || x === "long" || x === "short") { this.i++; while (/^(int|long|short|char)$/.test(this.peek())) this.i++; r.t = x === "unsigned" ? "uint" : "int"; }
            else if (Object.prototype.hasOwnProperty.call(BASE, x)) { r.t = BASE[x]; this.i++; }
            else if (Object.prototype.hasOwnProperty.call(VEC, x) && this.types[x] === undefined) { r.t = VEC[x]; this.i++; }
            else if (this.types[x] !== undefined) { r.t = this.types[x]; this.i++; }
            else bad("모르는 형식입니다: " + x, "Unknown type: " + x);
        }
        return r;
    };
    Q.enumBody = function () { this.need("{"); var v = 0; while (!this.eat("}")) { var n = this.t[this.i++]; if (this.eat("=")) v = this.constInt(this.ternary()); this.enums[n] = v; this.consts[n] = v++; this.eat(","); } };
    Q.struct = function (name) {
        this.need("{");
        var f = [];
        while (!this.eat("}")) {
            var b = this.type();
            do { var d = this.declarator(b.t); f.push({ n: d.n, t: d.t }); } while (this.eat(","));
            this.need(";");
        }
        var g = "S_" + name.replace(/_+/g, "_");
        this.structs[g] = f;
        this.types[name] = g;
        this.order = this.order || [];
        this.order.push(g);
        return g;
    };
    // arrays are {of: type, n: size}
    Q.declarator = function (t) {
        var ptr = 0, n = "", dims = [];
        while (this.eat("*") || this.eat("const") || this.eat("&")) if (this.t[this.i - 1] !== "const") ptr++;
        if (AX.isId(this.peek() || "")) n = this.t[this.i++];
        while (this.eat("[")) { if (this.eat("]")) dims.push(0); else { dims.push(this.constInt(this.ternary())); this.need("]"); } }
        for (var k = dims.length - 1; k >= 0; k--) t = { of: t, n: dims[k] };
        return { n: n, t: t, ptr: ptr };
    };
    Q.constInt = function (e) {
        var c = this.consts;
        function v(x) {
            if (x.k === "num") return Number(String(x.v).replace(/[uUlLfF]+$/, ""));
            if (x.k === "id" && c[x.v] !== undefined) return c[x.v];
            if (x.k === "bin") { var a = v(x.a), b = v(x.b); switch (x.op) { case "+": return a + b; case "-": return a - b; case "*": return a * b; case "/": return Math.trunc(a / b); case "%": return a % b; case "<<": return a << b; case ">>": return a >> b; } }
            if (x.k === "un" && x.op === "-") return -v(x.a);
            if (x.k === "par") return v(x.a);
            if (x.k === "cast") return Math.trunc(v(x.a));
            bad("배열 크기는 상수여야 합니다: " + JSON.stringify(x).slice(0, 60), "Array sizes must be constant");
        }
        return v(e);
    };
    Q.expr = function () { var e = this.assign(); while (this.eat(",")) e = { k: "comma", a: e, b: this.assign() }; return e; };
    Q.assign = function () { var a = this.ternary(), o = this.peek(); if (/^([-+*\/%&|^]|<<|>>)?=$/.test(o)) { this.i++; return { k: "set", op: o.slice(0, -1), a: a, b: this.assign() }; } return a; };
    Q.ternary = function () { var c = this.binary(0); if (this.eat("?")) { var a = this.assign(); this.need(":"); return { k: "if", c: c, a: a, b: this.assign() }; } return c; };
    var PREC = [["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", ">", "<=", ">="], ["<<", ">>"], ["+", "-"], ["*", "/", "%"]];
    Q.binary = function (l) { if (l === PREC.length) return this.unary(); var a = this.binary(l + 1); while (PREC[l].indexOf(this.peek()) >= 0) { var o = this.t[this.i++]; a = { k: "bin", op: o, a: a, b: this.binary(l + 1) }; } return a; };
    Q.unary = function () {
        var x = this.peek();
        if (/^(-|\+|!|~|\+\+|--|\*|&)$/.test(x)) { this.i++; return { k: "un", op: x, a: this.unary() }; }
        if (x === "(" && this.isType(this.peek(1))) {
            var s = this.i; this.i++;
            var t = this.type().t, p = 0; while (this.eat("*") || this.eat("const")) p++;
            if (this.eat(")")) { if (this.peek() === "{") return { k: "cast", t: t, a: this.init() }; return { k: "cast", t: t, ptr: p, a: this.unary() }; }
            this.i = s;
        }
        if (x === "sizeof") bad("sizeof는 지원되지 않습니다", "sizeof is not supported");
        if (this.peek(1) === "(" && Object.prototype.hasOwnProperty.call(BASE, x)) { this.i += 2; var y = this.expr(); this.need(")"); return this.tail({ k: "par", a: { k: "cast", t: BASE[x], a: y } }); }
        return this.postfix();
    };
    Q.postfix = function () {
        var x = this.t[this.i++], e;
        if (x === undefined) bad("DCTL이 중간에 끝납니다", "The DCTL ends early");
        if (x === "(") { e = { k: "par", a: this.expr() }; this.need(")"); }
        else if (/^(\d|\.\d)/.test(x)) e = { k: "num", v: x };
        else if (x[0] === '"') e = { k: "str", v: x };
        else if (AX.isId(x)) e = { k: "id", v: x };
        else bad("DCTL 문법을 읽을 수 없습니다: '" + this.t.slice(Math.max(0, this.i - 4), this.i + 4).join(" ") + "'", "Cannot parse the DCTL at '" + this.t.slice(Math.max(0, this.i - 4), this.i + 4).join(" ") + "'");
        return this.tail(e);
    };
    Q.tail = function (e) {
        for (;;) {
            if (this.eat("(")) { var a = []; if (!this.eat(")")) { do a.push(this.peek() === "{" ? this.init() : this.assign()); while (this.eat(",")); this.need(")"); } e = { k: "call", f: e, a: a }; }
            else if (this.eat("[")) { e = { k: "at", a: e, i: this.expr() }; this.need("]"); }
            else if (this.eat(".")) e = { k: "dot", a: e, n: this.t[this.i++] };
            else if (this.peek() === "-" && this.peek(1) === ">" || this.peek() === "->") { this.i += this.peek() === "->" ? 1 : 2; e = { k: "dot", a: e, n: this.t[this.i++] }; }
            else if (this.peek() === "++" || this.peek() === "--") e = { k: "post", op: this.t[this.i++], a: e };
            else return e;
        }
    };
    Q.init = function () { this.need("{"); var l = []; while (!this.eat("}")) { l.push(this.peek() === "{" ? this.init() : this.assign()); this.eat(","); } return { k: "list", l: l }; };
    Q.decl = function () {
        var b = this.type(), l = [];
        if (this.eat(";")) return { k: "decl", b: b, l: l };
        do {
            var d = this.declarator(b.t);
            if (this.eat("=")) d.v = this.peek() === "{" ? this.init() : this.assign();
            if (d.v && !d.ptr && /^u?int$/.test(d.t)) try { this.consts[d.n] = this.constInt(d.v); } catch (e) { delete this.consts[d.n]; }
            l.push(d);
        } while (this.eat(","));
        this.need(";");
        return { k: "decl", b: b, l: l };
    };
    Q.stmt = function () {
        var x = this.peek(), s;
        if (x === "{") return this.block();
        if (this.eat(";")) return { k: "nop" };
        if (this.eat("if")) { this.need("("); s = { k: "sif", c: this.expr() }; this.need(")"); s.a = this.stmt(); if (this.eat("else")) s.b = this.stmt(); return s; }
        if (this.eat("for")) { this.need("("); s = { k: "for" }; s.i = this.eat(";") ? null : this.isType(this.peek()) ? this.decl() : { k: "ex", e: this.expr() }; if (s.i && s.i.k === "ex") this.need(";"); s.c = this.peek() === ";" ? null : this.expr(); this.need(";"); s.s = this.peek() === ")" ? null : this.expr(); this.need(")"); s.b = this.stmt(); return s; }
        if (this.eat("while")) { this.need("("); s = { k: "while", c: this.expr() }; this.need(")"); s.b = this.stmt(); return s; }
        if (this.eat("do")) { s = { k: "do", b: this.stmt() }; this.need("while"); this.need("("); s.c = this.expr(); this.need(")"); this.need(";"); return s; }
        if (this.eat("switch")) { this.need("("); s = { k: "switch", c: this.expr() }; this.need(")"); s.b = this.block(); return s; }
        if (this.eat("case")) { s = { k: "case", v: this.constInt(this.ternary()) }; this.need(":"); return s; }
        if (this.eat("default")) { this.need(":"); return { k: "case" }; }
        if (this.eat("return")) { s = { k: "ret" }; if (this.peek() !== ";") s.v = this.peek() === "{" ? this.init() : this.expr(); this.need(";"); return s; }
        if (x === "break" || x === "continue") { this.i++; this.need(";"); return { k: x }; }
        if (this.isType(x) && !((this.peek(1) === "(" && !BASE[x]) || (this.peek(1) === "(" && BASE[x]) || this.peek(1) === "." || this.peek(1) === "=")) return this.decl();
        s = { k: "ex", e: this.expr() }; this.need(";"); return s;
    };
    Q.block = function () { this.need("{"); var l = []; while (!this.eat("}")) l.push(this.stmt()); return { k: "block", l: l }; };
    Q.file = function () {
        var l = [];
        while (this.i < this.t.length) {
            if (this.eat(";")) continue;
            if (this.eat("typedef")) {
                var b = this.type(), d = this.declarator(b.t);
                if (d.n) { this.types[d.n] = d.t; }
                while (this.eat(",")) { d = this.declarator(b.t); this.types[d.n] = d.t; }
                this.need(";");
                continue;
            }
            var s = this.i, q = this.type();
            if (this.eat(";")) continue;
            var h = this.declarator(q.t);
            if (this.eat("(")) {
                var a = [];
                if (!this.eat(")")) {
                    do { if (this.peek() === "void" && this.peek(1) === ")") { this.i++; break; } var pt = this.type(), pd = this.declarator(pt.t); a.push({ n: pd.n, t: pd.t, ptr: pd.ptr, konst: pt.konst }); } while (this.eat(","));
                    this.need(")");
                }
                if (h.ptr) bad("포인터를 돌려주는 함수는 지원되지 않습니다: " + h.n, "Functions that return pointers are not supported: " + h.n);
                if (this.eat(";")) continue;
                l.push({ k: "fn", n: h.n, t: h.t, a: a, b: this.block() });
                continue;
            }
            this.i = s;
            l.push(this.decl());
        }
        return l;
    };

    // ---- writer ----
    function Writer(ps) { this.ps = ps; this.fn = Object.create(null); this.scopes = [Object.create(null)]; this.names = Object.create(null); this.lits = {}; }
    var W = Writer.prototype;
    function tname(t) { return typeof t === "string" ? t === "tex" ? "int" : t : tname(t.of); }
    function dims(t) { return typeof t === "string" ? "" : "[" + t.n + "]" + dims(t.of); }
    function size(t) { return typeof t === "string" ? 1 : t.n * size(t.of); }
    function comp(t) { return typeof t === "string" ? /^(float|vec)/.test(t) ? "float" : /^(int|ivec|tex)/.test(t) ? "int" : /^(uint|uvec)/.test(t) ? "uint" : t === "bool" ? "bool" : null : null; }
    function width(t) { var m = /^[iu]?vec([234])$/.exec(t); return m ? +m[1] : 1; }
    W.name = function (n) {
        // C names GLSL reserves, or that would hide one of its functions or this file's helpers
        if (AX.KEYWORDS[n] || AX.BUILTINS[n] || /^(gl_|aurea|AUREA|ax_|axp_)|__/.test(n) || /^(d?mat[234]|[iub]?vec[234])/.test(n) || n === "S_" + n.slice(2)) return "k_" + n.replace(/_+/g, "_");
        return n;
    };
    W.look = function (n) { for (var i = this.scopes.length - 1; i >= 0; i--) if (this.scopes[i][n]) return this.scopes[i][n]; return null; };
    W.def = function (n, t, o) { return (this.scopes[this.scopes.length - 1][n] = Object.assign({ t: t, g: this.name(n) }, o || {})); };
    W.to = function (e, t) {
        if (e.t === t || t === undefined || typeof t !== "string") return e.s;
        var a = comp(e.t), b = comp(t);
        if (!a || !b) return e.s;
        var wa = width(e.t), wb = width(t);
        if (wa === 1 && wb === 1) {
            if (a === b) return e.s;
            if (b === "bool") return "(" + e.s + (a === "float" ? " != 0.0)" : a === "uint" ? " != 0u)" : " != 0)");
            var m = /^-?\d+$/.exec(e.s);
            if (m && b === "float") return e.s + ".0";
            if (m && b === "uint" && e.s[0] !== "-") return e.s + "u";
            return b + "(" + e.s + ")";
        }
        if (wa === 1) return t + "(" + (a === b ? e.s : this.to(e, b)) + ")";
        if (wa === wb && a !== b) return t + "(" + e.s + ")";
        return e.s;
    };
    W.args = function (l) { var s = this; return l.map(function (a) { return s.ex(a); }); };
    // An initialiser list written for a type, missing values being zero like in C
    W.list = function (e, t) {
        var self = this;
        if (e.k === "str") e = chars(e);
        if (e.k !== "list") return this.to(this.ex(e, t), t);
        if (typeof t !== "string") {
            var n = t.n || e.l.length, inner = width(typeof t.of === "string" ? t.of : "x"), l = e.l, o = [];
            // flat lists for nested arrays
            if (typeof t.of !== "string" && l.length && l[0].k !== "list") { var per = t.of.n, g = []; for (var i = 0; i < l.length; i += per) g.push({ k: "list", l: l.slice(i, i + per) }); l = g; }
            void inner;
            for (i = 0; i < n; i++) o.push(l[i] ? this.list(l[i], t.of) : this.zero(t.of));
            return tname(t) + dims({ of: t.of, n: n }) + "(" + o.join(", ") + ")";
        }
        if (this.ps.structs[t]) {
            return t + "(" + this.ps.structs[t].map(function (f, i) { return e.l[i] ? self.list(e.l[i], f.t) : self.zero(f.t); }).join(", ") + ")";
        }
        var w = width(t), c = comp(t), v = e.l.map(function (x) { return self.list(x, w === 1 ? t : c); });
        if (w === 1) return v[0] || this.zero(t);
        while (v.length < w) v.push(this.zero(c));
        return t + "(" + v.join(", ") + ")";
    };
    function chars(e) {
        var l = [], v = e.v.slice(1, -1).replace(/\\n/g, "\n").replace(/\\(.)/g, "$1");
        for (var i = 0; i < v.length; i++) l.push({ k: "num", v: String(v.charCodeAt(i)) });
        l.push({ k: "num", v: "0" });
        return { k: "list", l: l };
    }
    W.zero = function (t) {
        var self = this;
        if (typeof t !== "string") { var o = []; for (var i = 0; i < t.n; i++) o.push(this.zero(t.of)); return tname(t) + dims(t) + "(" + o.join(", ") + ")"; }
        if (this.ps.structs[t]) return t + "(" + this.ps.structs[t].map(function (f) { return self.zero(f.t); }).join(", ") + ")";
        return t === "float" ? "0.0" : t === "int" || t === "tex" ? "0" : t === "uint" ? "0u" : t === "bool" ? "false" : t + "(0)";
    };
    function uni(a, b) {
        // the usual arithmetic conversions, with vectors taking over scalars
        var w = Math.max(width(a), width(b)), ca = comp(a), cb = comp(b), c = ca === "float" || cb === "float" ? "float" : ca === "uint" || cb === "uint" ? "uint" : "int";
        return w === 1 ? c : { "float": "vec", "int": "ivec", "uint": "uvec" }[c] + w;
    }
    W.arith = function (e, t) {  // to the component type of t, keeping scalars scalar (GLSL mixes scalars and vectors)
        var c = comp(t), w = width(e.t);
        return this.to(e, w === 1 ? c : { "float": "vec", "int": "ivec", "uint": "uvec" }[c] + w);
    };
    W.bin = function (op, a, b) {
        if (op === "&&" || op === "||") return { s: "(" + this.to(a, "bool") + " " + op + " " + this.to(b, "bool") + ")", t: "bool" };
        // Two arrays are never the same storage here
        if (typeof a.t !== "string" && typeof b.t !== "string" && /^[!=]=$/.test(op)) return { s: op === "!=" ? "true" : "false", t: "bool" };
        if (!comp(a.t) || !comp(b.t)) bad("구조체 연산은 지원되지 않습니다 (" + a.s + " " + op + " " + b.s + ")", "Operators on structures are not supported");
        var t = uni(a.t, b.t);
        if (/^(==|!=|<|>|<=|>=)$/.test(op)) {
            if (width(t) > 1) bad("벡터 비교는 지원되지 않습니다", "Vector comparisons are not supported");
            return { s: "(" + this.to(a, t) + " " + op + " " + this.to(b, t) + ")", t: "bool" };
        }
        if (/^(%|&|\||\^|<<|>>)$/.test(op) && comp(t) === "float") { t = "int"; }
        return { s: "(" + this.arith(a, t) + " " + op + " " + this.arith(b, t) + ")", t: t };
    };
    W.ex = function (e, want) {
        var a, b, t, v, self = this;
        switch (e.k) {
        case "par": a = this.ex(e.a, want); if (a.lv) return a; return a.s[0] === "(" && a.s.slice(-1) === ")" ? { s: "(" + a.s + ")", t: a.t, lv: a.lv, from: a.from } : { s: a.from ? a.s : "(" + a.s + ")", t: a.t, lv: a.lv, from: a.from };
        case "num":
            v = e.v;
            if (/^0[xX]/.test(v)) return /[uU]/.test(v) || parseInt(v, 16) > 0x7fffffff ? { s: v.replace(/[uUlL]+$/, "") + "u", t: "uint" } : { s: v.replace(/[lL]+$/, ""), t: "int" };
            if (/[.eE]/.test(v) || /[fF]$/.test(v)) { v = v.replace(/[fFlLhH]+$/, ""); if (!/[.eE]/.test(v)) v += ".0"; return { s: v.replace(/^\./, "0.").replace(/\.(?=$|[eE])/, ".0"), t: "float" }; }
            t = /[uU]/.test(v) ? "uint" : "int"; v = v.replace(/[uUlL]+$/, "").replace(/^0+(?=\d)/, "");
            if (t === "int" && Number(v) > 2147483647) { t = "uint"; }
            return { s: v + (t === "uint" ? "u" : ""), t: t };
        case "id":
            v = this.look(e.v);
            if (v) return { s: v.g, t: v.t, lv: true };
            if (this.ps.enums[e.v] !== undefined) return { s: String(this.ps.enums[e.v]), t: "int" };
            if (e.v === "true" || e.v === "false") return { s: e.v, t: "bool" };
            if (e.v === "TIMELINE_FRAME_INDEX") return { s: "ax_frame", t: "int" };
            if (e.v === "TRANSITION_PROGRESS") return { s: "ax_progress", t: "float" };
            if (e.v === "NULL") return { s: "0", t: "int" };
            if (/^(M_PI|M_PI_F|_PI)$/.test(e.v)) return { s: "AUREA_PI", t: "float" };
            bad("정의되지 않은 이름: " + e.v, "Undefined name: " + e.v); break;
        case "cast":
            if (e.a.k === "list") return { s: this.list(e.a, e.t), t: e.t };
            a = this.ex(e.a);
            if (e.ptr) return { s: a.s, t: typeof a.t === "string" ? e.t : a.t, from: a.t, lv: true };
            return { s: this.to(a, e.t), t: comp(e.t) ? e.t : a.t };
        case "bin": return this.bin(e.op, this.ex(e.a), this.ex(e.b));
        case "un":
            a = this.ex(e.a);
            if (e.op === "*") {  // *(uint*)&x reads the bits of x as another type
                var c = e.a; while (c.k === "par") c = c.a;
                if (c.k === "cast" && c.ptr && c.t !== a.from && comp(c.t) && comp(a.from || "")) { if (a.from === "float" && c.t !== "bool") return { s: (c.t === "int" ? "floatBitsToInt(" : "floatBitsToUint(") + a.s + ")", t: c.t }; if (c.t === "float") return { s: a.from + "BitsToFloat(" + a.s + ")", t: "float" }; return { s: this.to({ s: a.s, t: a.from }, c.t), t: c.t }; }
                if (typeof a.t !== "string") return { s: a.s + "[0]", t: a.t.of, lv: true };
                return a;
            }
            if (e.op === "&") {  // &x[0] is the array itself
                b = e.a; while (b.k === "par") b = b.a;
                if (b.k === "at") { v = this.ex(b.a); if (typeof v.t !== "string") { if (b.i.k === "num" && Number(b.i.v) === 0) return v; bad("배열 중간을 가리키는 포인터는 지원되지 않습니다", "Pointers into the middle of an array are not supported"); } }
                return a;
            }
            if (e.op === "!") return { s: "(!" + this.to(a, "bool") + ")", t: "bool" };
            if (e.op === "++" || e.op === "--") return { s: e.op + a.s, t: a.t };
            if (a.t === "bool") a = { s: this.to(a, "int"), t: "int" };
            return { s: "(" + e.op + a.s + ")", t: a.t };
        case "post": a = this.ex(e.a); return { s: a.s + e.op, t: a.t };
        case "if":
            a = this.ex(e.a); b = this.ex(e.b);
            t = a.t === b.t ? a.t : comp(a.t) && comp(b.t) ? uni(a.t, b.t) : a.t;
            return { s: "(" + this.to(this.ex(e.c), "bool") + " ? " + this.to(a, t) + " : " + this.to(b, t) + ")", t: t };
        case "comma": a = this.ex(e.a); b = this.ex(e.b); return { s: "(" + a.s + ", " + b.s + ")", t: b.t };
        case "set":
            a = this.ex(e.a);
            if (e.op) { b = this.bin(e.op, a, this.ex(e.b)); return { s: "(" + a.s + " = " + this.to(b, a.t) + ")", t: a.t, bare: 1 }; }
            return { s: "(" + a.s + " = " + (e.b.k === "list" ? this.list(e.b, a.t) : this.to(this.ex(e.b, a.t), a.t)) + ")", t: a.t, bare: 1 };
        case "at":
            a = this.ex(e.a); b = this.ex(e.i);
            return { s: a.s + "[" + this.to(b, "int") + "]", t: typeof a.t === "string" ? comp(a.t) : a.t.of, lv: true };
        case "dot":
            a = this.ex(e.a);
            if (this.ps.structs[a.t]) {
                v = this.ps.structs[a.t].filter(function (f) { return f.n === e.n; })[0];
                if (!v) bad("구조체에 없는 이름: " + e.n, "No such member: " + e.n);
                return { s: a.s + "." + this.name(e.n), t: v.t, lv: true };
            }
            t = comp(a.t);
            v = e.n.replace(/^s(?=[0-3]+$)/, "").replace(/[0-3]/g, function (d) { return "xyzw"[d]; });
            return { s: a.s + "." + v, t: v.length === 1 ? t : { "float": "vec", "int": "ivec", "uint": "uvec" }[t] + v.length, lv: true };
        case "call": return this.call(e);
        case "list": if (want) return { s: this.list(e, want), t: want }; bad("중괄호 목록을 읽을 수 없습니다", "Cannot read a braced list here"); break;
        case "str": a = chars(e); return { s: this.list(a, { of: "int", n: 0 }), t: { of: "int", n: a.l.length } };
        }
        void self;
    };
    W.call = function (e) {
        var n = e.f.k === "id" ? e.f.v : "", a, self = this, m, t, f = null;
        if (this.fn[n]) {
            // Overloads: the version whose parameter types fit best
            var ts = e.a.map(function (x) { return x.k === "list" ? null : self.ex(x).t; }), best = -1;
            this.fn[n].forEach(function (c) {
                if (c.a.length !== ts.length) return;
                var q = 1;
                c.a.forEach(function (p, i) {
                    var y = ts[i], arr = typeof p.t !== "string";
                    if (y === null) return;
                    if (arr !== (typeof y !== "string") && !(p.ptr && typeof y !== "string")) q = -1e6;
                    else if (y === p.t) q += 8;
                    else if (!arr && comp(p.t) && comp(y)) q += width(p.t) === width(y) ? 2 : width(y) === 1 ? 0 : -1e6;
                    else if (!arr && (this.ps.structs[p.t] || this.ps.structs[y])) q = -1e6;
                }, self);
                if (q > best) { best = q; f = c; }
            });
            if (f) {
                var list = f.a.map(function (p, i) {
                    var y = ts[i];
                    // Array parameters take the size of what is passed
                    return y && typeof y !== "string" && (typeof p.t !== "string" || p.ptr) ? y : p.t;
                }), g0 = this.instance(f, list);
                return { s: g0 + "(" + e.a.map(function (x, i) { return x.k === "list" ? self.list(x, list[i]) : self.arg(x, { t: list[i], out: f.a[i].out }); }).join(", ") + ")", t: f.t };
            }
            if (!Object.prototype.hasOwnProperty.call(FN, n) && !/^(min|max|abs|clamp|_clamp|_min|_max|(make_|to_)?(float|int|uint)[234])$/.test(n)) bad("함수 " + n + "의 인수가 맞지 않습니다", "The arguments of " + n + " do not fit");
        }
        if ((m = /^(?:make_|to_)((?:float|int|uint)[234])$/.exec(n)) || (m = /^((?:float|int|uint)[234])$/.exec(n))) {
            t = VEC[m[1]]; a = this.args(e.a);
            var c = comp(t);
            return { s: t + "(" + a.map(function (x) { return width(x.t) === 1 ? self.to(x, c) : x.s; }).join(", ") + ")", t: t };
        }
        if (/^to_(float[234])_[sv]$/.test(n)) { t = VEC[n.slice(3, 9)]; a = this.args(e.a); return { s: t + "(" + a.map(function (x) { return width(x.t) === 1 ? self.to(x, "float") : x.s; }).join(", ") + ")", t: t }; }
        a = this.args(n === "APPLY_LUT" ? e.a.slice(0, 3) : e.a);
        if (n === "_tex2D" || n === "_tex2DVec4" || n === "_tex2Dvec4") {
            if (a.length < 3) bad("_tex2D 인수가 부족합니다", "_tex2D needs three arguments");
            return { s: "ax_tex2D(" + a[0].s + ", " + this.to(a[1], "float") + ", " + this.to(a[2], "float") + ")", t: "float" };
        }
        if (n === "RAND") return { s: "ax_rand(" + this.to(a[0], "uint") + ")", t: "float" };
        if (/^(isnan|isinf|_isnan|_isinf)$/.test(n)) return { s: n.replace("_", "") + "(" + this.to(a[0], "float") + ")", t: "bool" };
        if (n === "signbit") return { s: "(" + this.to(a[0], "float") + " < 0.0)", t: "bool" };
        if (n === "isfinite") return { s: "(!isnan(" + this.to(a[0], "float") + ") && !isinf(" + this.to(a[0], "float") + "))", t: "bool" };
        if (n === "_ldexp") return { s: "ax_ldexp(" + this.to(a[0], "float") + ", " + this.to(a[1], "int") + ")", t: "float" };
        if (n === "_frexp") return { s: "ax_frexp(" + this.to(a[0], "float") + ", " + a[1].s + ")", t: "float" };
        if (n === "APPLY_LUT") { if (!e.a[3] || e.a[3].k !== "id" || !this.luts[e.a[3].v]) bad("정의되지 않은 LUT", "Undefined LUT"); return { s: "ax_dl_" + e.a[3].v + "(vec3(" + this.to(a[0], "float") + ", " + this.to(a[1], "float") + ", " + this.to(a[2], "float") + "))", t: "vec3" }; }
        if (/^(min|max|abs|clamp|_clamp|_min|_max)$/.test(n)) {
            t = a.reduce(function (p, x) { return p ? uni(p, x.t) : comp(x.t) === "bool" ? "int" : x.t; }, "");
            return { s: n.replace("_", "") + "(" + a.map(function (x, i) { return i ? self.arith(x, t) : self.to(x, t); }).join(", ") + ")", t: t };
        }
        if (Object.prototype.hasOwnProperty.call(FN, n)) {
            t = a.reduce(function (p, x) { return width(x.t) > width(p) ? x.t : p; }, "float");
            if (comp(t) !== "float") t = "vec" + width(t);
            var g = FN[n];
            if (width(t) > 1 && /^ax_/.test(g) && g !== "ax_smooth") this.wide[g] = this.wide[g] || {}, this.wide[g][t] = a.length;
            var scalarOk = /^(max|min|clamp|mix)$/.test(g);
            return { s: g + "(" + a.map(function (x, i) { return width(x.t) === 1 && width(t) > 1 ? scalarOk && i ? self.to(x, "float") : t + "(" + self.to(x, "float") + ")" : self.to(x, width(x.t) === 1 ? "float" : t); }).join(", ") + ")", t: SCALAR_RESULT[g] ? "float" : t };
        }
        bad("지원되지 않는 함수: " + (n || "?"), "Unsupported function: " + (n || "?"));
    };
    // Writes a function the first time it is called with these parameter types.
    W.instance = function (f, list) {
        var key = JSON.stringify(list), self = this, o = f.made || (f.made = {}), keep, code;
        if (o[key]) { if (o[key].busy) bad("재귀 함수는 지원되지 않습니다: " + f.n, "Recursion is not supported: " + f.n); return o[key].g; }
        o[key] = { g: f.g, busy: true };
        keep = [this.scopes, this.ret];
        this.scopes = [this.scopes[0], Object.create(null)];
        this.ret = f.t;
        var a = f.a.map(function (q, i) {
            var t = list[i];
            if (typeof t !== "string" && !t.n) bad("크기를 모르는 배열 인수입니다: " + f.n + "(" + q.n + ")", "Array argument of unknown size: " + f.n + "(" + q.n + ")");
            var d = self.def(q.n || "ax_a" + i, t);
            return (q.out ? "inout " : "") + tname(t) + " " + d.g + dims(t);
        });
        code = tname(f.t) + " " + f.g + "(" + a.join(", ") + ")\n{\n" + f.b.l.map(function (y) { return self.st(y, "    "); }).join("") + (f.t !== "void" && !(f.b.l.length && f.b.l[f.b.l.length - 1].k === "ret") ? "    return " + this.zero(f.t) + ";\n" : "") + "}\n";
        this.scopes = keep[0]; this.ret = keep[1];
        this.out.push(code);
        o[key].busy = false;
        return f.g;
    };
    W.arg = function (x, p) {
        var e = this.ex(x, p.t);
        // An inout argument has to be the exact same type
        return p.out ? e.s : this.to(e, p.t);
    };
    W.push = function () { this.scopes.push(Object.create(null)); };
    W.pop = function () { this.scopes.pop(); };
    W.declare = function (d, ind, global) {
        var self = this;
        return d.l.map(function (v) {
            if (v.ptr) {  // a pointer that never moves is another name for what it points to
                if (v.v && v.v.k === "str") { var cs = chars(v.v), ty = { of: "int", n: cs.l.length }, dd = self.def(v.n, ty); return ind + "int " + dd.g + dims(ty) + " = " + self.list(cs, ty) + ";\n"; }
                var tgt = v.v && self.ex(v.v);
                if (!tgt || !tgt.lv || self.moved[v.n]) bad("움직이는 포인터는 지원되지 않습니다: " + v.n, "Moving pointers are not supported: " + v.n);
                if (tgt.from && tgt.from !== tgt.t) {  // the same bits read as another type: a copy is enough
                    var bits = self.ex({ k: "un", op: "*", a: v.v });
                    return ind + tname(tgt.t) + " " + self.def(v.n, tgt.t).g + " = " + self.to(bits, tgt.t) + ";\n";
                }
                self.scopes[self.scopes.length - 1][v.n] = { t: tgt.t, g: tgt.s };
                return "";
            }
            if (v.v && v.v.k === "str") v.v = chars(v.v);
            if (typeof v.t !== "string" && !v.t.n && v.v) v.t = { of: v.t.of, n: v.v.k === "list" ? v.v.l.length : 0 };
            var val = v.v ? self.list(v.v, v.t) : null, o = self.def(v.n, v.t), pre = "";
            // Tables stay constant data when the compiler can evaluate them.
            if (global && val && !self.moved[v.n] && self.pure(v.v)) { pre = "const "; o.pure = true; }
            return ind + pre + tname(v.t) + " " + o.g + dims(v.t) + (val || size(v.t) <= 64 ? " = " + (val || self.zero(v.t)) : "") + ";\n";
        }).join("");
    };
    W.pure = function (e) {
        var self = this, ok = true;
        (function go(x) {
            if (!x || typeof x !== "object" || !ok) return;
            if (x.k === "id") { var v = self.look(x.v); ok = v ? !!v.pure : self.ps.enums[x.v] !== undefined; return; }
            if (x.k === "call") { var n = x.f.v; if (!/^(make_)?(float|int|uint)[234]$/.test(n || "")) { ok = false; return; } x.a.forEach(go); return; }
            if (x.k === "set" || x.k === "post") { ok = false; return; }
            ["a", "b", "c", "i"].forEach(function (k) { if (x[k] && x[k].k) go(x[k]); });
            (x.l || []).forEach(go);
        })(e);
        return ok;
    };
    W.st = function (s, ind) {
        var self = this, o;
        switch (s.k) {
        case "block": this.push(); o = ind + "{\n" + s.l.map(function (x) { return self.st(x, ind + "    "); }).join("") + ind + "}\n"; this.pop(); return o;
        case "decl": return this.declare(s, ind);
        case "ex": o = this.ex(s.e); return ind + (o.bare ? o.s.slice(1, -1) : o.s) + ";\n";
        case "nop": return ind + ";\n";
        case "sif": return ind + "if (" + this.to(this.ex(s.c), "bool") + ")\n" + this.body(s.a, ind) + (s.b ? ind + "else\n" + this.body(s.b, ind) : "");
        case "for":
            this.push();
            o = s.i ? s.i.k === "decl" ? this.multi(s.i, ind) : { pre: "", s: this.ex(s.i.e).s } : { pre: "", s: "" };
            o = o.pre + ind + "for (" + o.s + "; " + (s.c ? this.to(this.ex(s.c), "bool") : "true") + "; " + (s.s ? this.ex(s.s).s.replace(/^\((.*, .*)\)$/, "$1") : "") + ")\n" + this.body(s.b, ind);
            this.pop();
            return ind + "{\n" + o + ind + "}\n";
        case "while": return ind + "while (" + this.to(this.ex(s.c), "bool") + ")\n" + this.body(s.b, ind);
        case "do": return ind + "do\n" + this.body(s.b, ind) + ind + "while (" + this.to(this.ex(s.c), "bool") + ");\n";
        case "switch": return ind + "switch (" + this.to(this.ex(s.c), "int") + ")\n" + this.st(s.b, ind);
        case "case": return ind + (s.v === undefined ? "default:" : "case " + s.v + ":") + "\n";
        case "ret": return ind + "return" + (!s.v && this.ret !== "void" ? " " + this.zero(this.ret) : s.v ? " " + (s.v.k === "list" ? this.list(s.v, this.ret) : this.to(this.ex(s.v, this.ret), this.ret)) : "") + ";\n";
        default: return ind + s.k + ";\n";
        }
    };
    W.multi = function (d, ind) { return { pre: this.declare(d, ind), s: "" }; };
    W.body = function (s, ind) { return s.k === "block" ? this.st(s, ind) : this.st({ k: "block", l: [s] }, ind); };
    // Which array and pointer parameters are written, following calls until nothing changes
    W.assigned = function (file) {
        var set = this.moved = Object.create(null);
        (function go(x) {
            if (!x || typeof x !== "object") return;
            if (Array.isArray(x)) { x.forEach(go); return; }
            var e = x.k === "set" || x.k === "post" || (x.k === "un" && /^(\+\+|--)$/.test(x.op)) ? x.a : null;
            while (e && /^(at|dot|par)$/.test(e.k)) e = e.a;
            if (e && e.k === "id") set[e.v] = true;
            for (var k in x) if (k !== "t" && typeof x[k] === "object") go(x[k]);
        })(file);
    };
    W.outs = function (fns) {
        var self = this, more = true;
        function root(e) { while (e && (e.k === "at" || e.k === "dot" || e.k === "cast" || e.k === "par" || (e.k === "un" && (e.op === "*" || e.op === "&")))) e = e.a; return e && e.k === "id" ? e.v : null; }
        while (more) {
            more = false;
            fns.forEach(function (f) {
                function mark(e) { var n = root(e); f.a.forEach(function (p) { if (p.n === n && !p.out && (p.ptr || typeof p.t !== "string")) { p.out = true; more = true; } }); }
                (function go(x) {
                    if (!x || typeof x !== "object") return;
                    if (Array.isArray(x)) { x.forEach(go); return; }
                    if (x.k === "set") mark(x.a);
                    if (x.k === "post" || (x.k === "un" && /^(\+\+|--)$/.test(x.op))) mark(x.a);
                    if (x.k === "call" && x.f.k === "id") { (self.fn[x.f.v] || []).forEach(function (g) { if (g.a.length === x.a.length) x.a.forEach(function (y, i) { if (g.a[i].out) mark(y); }); }); }
                    for (var k in x) if (k !== "t" && typeof x[k] === "object") go(x[k]);
                })(f.b);
            });
        }
    };

    AX.dctl = function (ctx, src) {
        var p = new AX.Plugin(ctx, "dctl", false), defs = Object.create(null), luts = {}, lutCode = "", controls = [];
        function def(n, v) { defs[n] = { args: null, body: [String(v)] }; }
        def("__RESOLVE_VER_MAJOR__", 19); def("__RESOLVE_VER_MINOR__", 1); def("DEVICE_IS_METAL", 1);
        var s = preprocess(ctx, src, ctx.name, defs, 0), straight = /DEFINE_DCTL_ALPHA_MODE_STRAIGHT/.test(s);
        s = s.replace(/DEFINE_DCTL_ALPHA_MODE_\w+/g, "").replace(/DEFINE_UI_TOOLTIP\s*\([^\n]*\)/g, "");
        if (/DEFINE_ACES_PARAM/.test(s)) bad("ACES 변환용 DCTL은 지원되지 않습니다", "ACES transform DCTLs are not supported");
        s = s.replace(/DEFINE_CUBE_LUT\s*\(\s*(\w+)\s*\)\s*\{([^}]*)\}/g, function (a, n, b) { luts[n] = AX.parseCube(b); return ""; });
        s = s.replace(/DEFINE_LUT\s*\(\s*(\w+)\s*,\s*([^)]*)\)\s*;?/g, function (a, n, f) {
            var q = AX.sibling(ctx, f.trim().replace(/^"|"$/g, "").replace(/\\/g, "/"));
            if (!q || ctx.files[q] === undefined) bad("LUT 파일이 필요합니다: " + f.trim() + ". DCTL과 함께 ZIP 하나로 묶어 주세요.", "Needs the LUT " + f.trim() + ". Put it in one ZIP with the DCTL.");
            luts[n] = AX.parseCube(ctx.files[q]);
            return "";
        });
        // DEFINE_UI_PARAMS(name, label, type, ...)
        s = s.replace(/DEFINE_UI_PARAMS\s*\(([^\n]*(?:\n(?!\s*DEFINE_|\s*__|\s*#)[^\n]*)*?)\)\s*;?[ \t]*(?=\n|$|DEFINE_)/g, function (a, b) {
            var l = [""], d = 0;
            for (var i = 0; i < b.length; i++) { var c = b[i]; if (c === "{") d++; if (c === "}") d--; if (c === "," && !d) l.push(""); else l[l.length - 1] += c; }
            controls.push(l.map(function (x) { return x.trim(); }));
            return "";
        });
        if (/DEFINE_UI_PARAMS/.test(s)) bad("DEFINE_UI_PARAMS를 읽을 수 없습니다", "Cannot read a DEFINE_UI_PARAMS");
        var ps = new Parser(expand(AX.lex(s), defs, 0).filter(function (x) { return !/^\s+$/.test(x); })), w = new Writer(ps), g = "";
        w.luts = luts; w.wide = {};
        controls.forEach(function (c) {
            var n = c[0], label = c[1].replace(/^"|"$/g, "") || n, k = c[2], v = c.slice(3).map(function (x) { return parseFloat(expand(AX.lex(x), defs, 0).join("").replace(/^\s*\((.*)\)\s*$/, "$1")); }), list = function (x) { return (x || "").replace(/^\{|\}$/g, "").split(",").map(function (y) { return y.trim().replace(/^"|"$/g, ""); }).filter(Boolean); };
            if (/^DCTLUI_SLIDER_FLOAT$/.test(k)) { g += "float " + w.def(n, "float").g + " = " + p.param(n, "float", label, { default: v[0], min: v[1], max: v[2] }) + ";\n"; }
            else if (k === "DCTLUI_SLIDER_INT") g += "int " + w.def(n, "int").g + " = int(" + p.param(n, "int", label, { default: v[0], min: v[1], max: v[2] }) + ");\n";
            else if (k === "DCTLUI_VALUE_BOX") { var m = Math.max(100, Math.abs(v[0] || 0) * 10); g += "float " + w.def(n, "float").g + " = " + p.param(n, "float", label, { default: v[0], min: -m, max: m }) + ";\n"; }
            else if (k === "DCTLUI_CHECK_BOX") g += "int " + w.def(n, "int").g + " = int(" + p.param(n, "bool", label, { default: !!v[0] }) + " + 0.5);\n";
            else if (k === "DCTLUI_COMBO_BOX") {
                var en = list(c[4]), la = list(c[5]);
                en.forEach(function (x, i) { ps.enums[x] = i; ps.consts[x] = i; });
                g += "int " + w.def(n, "int").g + " = int(" + p.param(n, "enum", label, { default: Math.max(0, Math.min(en.length - 1, v[0] || 0)), options: en.map(function (x, i) { return AX.clip(la[i] || x, 48); }) }) + " + 0.5);\n";
            } else if (k === "DCTLUI_COLOR_PICKER") g += "vec3 " + w.def(n, "vec3").g + " = ax_enc(" + p.param(n, "color", label, { default: [0, 1, 2].map(function (i) { return Math.min(1, Math.max(0, v[i] || 0)); }) }) + ".rgb);\n";
            else bad("모르는 조절 형식: " + k, "Unknown control type: " + k);
        });
        var file = ps.file(), fns = file.filter(function (x) { return x.k === "fn"; });
        fns.forEach(function (f) { (w.fn[f.n] = w.fn[f.n] || []).push(f); f.g = w.name(f.n === "transform" || f.n === "transition" ? "k_" + f.n : f.n); });
        w.outs(fns);
        w.assigned(file);
        w.out = [];
        var main = (w.fn.transform || w.fn.transition || [])[0], code;
        if (!main) bad("transform 함수가 없습니다", "There is no transform function");
        file.forEach(function (x) { if (x.k === "decl") { var y = w.declare(x, "", true); w.out.push(y); } });
        w.instance(main, main.a.map(function (x) { return x.t; }));
        code = w.out.join("");
        Object.keys(luts).forEach(function (n) { lutCode += AX.addLut(p, luts[n], "ax_dl_" + n); });
        var structs = (ps.order || []).map(function (n) { return "struct " + n + " {\n" + ps.structs[n].map(function (f) { return "    " + tname(f.t) + " " + w.name(f.n) + dims(f.t) + ";\n"; }).join("") + "};\n"; }).join("");
        var wide = Object.keys(w.wide).map(function (f) {
            return Object.keys(w.wide[f]).map(function (t) {
                var n = w.wide[f][t], q = "abc".slice(0, n).split("");
                return t + " " + f + "(" + q.map(function (x) { return t + " " + x; }).join(", ") + ") { return " + t + "(" + "xyzw".slice(0, width(t)).split("").map(function (c) { return f + "(" + q.map(function (x) { return x + "." + c; }).join(", ") + ")"; }).join(", ") + "); }\n";
            }).join("");
        }).join("");

        // The call: size, position, then channels as values or as textures
        var map = {}, from = p.source({ kind: "source" }), args = [], tex = 0, val = 0, count = main.a.filter(function (x) { return x.t === "tex"; }).length, to;
        map.ax_from = from;
        if (main.n === "transition") {
            p.param("progress", "float", { ko: "진행 (0~1, 키프레임)", en: "Progress (0-1, keyframes)" }, { default: 0.5, min: 0, max: 1 });
            to = p.source({ kind: "layer", param: p.param("to", "layerImage", { ko: "다음 장면 (레이어)", en: "Next scene (layer)" }, {}), fallback: "" });
            map.ax_to = to;
        }
        // Premultiplied is what DCTL gives a transform with alpha unless it asks for straight.
        var pre = main.t === "vec4" && main.n === "transform" && !straight, at = 0;
        main.a.forEach(function (x) {
            if (x.t === "tex") { var per = main.n === "transition" ? count / 2 : count; args.push(String((tex < per ? from : to) * 4 + tex % per)); tex++; }
            else if (at < 4 && (x.t === "int" || x.t === "uint")) args.push(["int(ax_full.x + 0.5)", "int(ax_full.y + 0.5)", "int(ax_uv.x * ax_full.x)", "int(ax_uv.y * ax_full.y)"][at++]);
            else if (at < 4 && x.t === "float") args.push(["ax_full.x", "ax_full.y", "floor(ax_uv.x * ax_full.x)", "floor(ax_uv.y * ax_full.y)"][at++]);
            else if (x.t === "float") args.push("ax_c." + "rgba"[val++]);
            else bad("transform의 인수를 이해할 수 없습니다", "Unknown transform signature");
        });
        var c4 = main.t === "vec4", call = main.g + "(" + args.join(", ") + ")";
        if (!c4 && main.t !== "vec3") bad("transform은 float3 또는 float4를 돌려줘야 합니다", "transform must return float3 or float4");
        code += "vec4 ax_run() {\n    vec4 ax_s = ax_px(ax_from, ivec2(ax_uv * ax_full)), ax_c = " + (pre && val ? "vec4(ax_s.rgb * ax_s.a, ax_s.a)" : "ax_s") + ";\n" + (c4 ? "    vec4 c = " + call + ";\n    return " + (pre && val ? "ax_straight(c)" : "c") + ";\n" : "    return vec4(" + call + ", ax_s.a);\n") + "}\n";
        p.passes.push({ map: map, size: "ax_full", body: structs + g + code, globals: LIB + wide + lutCode + "int ax_frame = int(aurea.time.y + 0.5);\n" + (main.n === "transition" ? "float ax_progress = axp_progress;\n" : ""), call: "ax_run()" });
        return p.finish({ name: AX.human(ctx.stem), description: "DCTL" });
    };
})();
if (typeof module !== "undefined") module.exports = AX;
