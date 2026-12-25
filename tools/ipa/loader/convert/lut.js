// .cube look-up tables (1D, 3D, or a 1D shaper followed by a 3D table), kept in 16 bits per channel.
"use strict";
if (typeof require !== "undefined") var AX = require("./core.js");
(function () {
    var B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", CRC = null;
    function base64(b) {
        var o = [], s = "";
        for (var i = 0; i < b.length; i += 3) {
            var n = b[i] << 16 | (b[i + 1] || 0) << 8 | (b[i + 2] || 0);
            s += B64[n >> 18] + B64[n >> 12 & 63] + (i + 1 < b.length ? B64[n >> 6 & 63] : "=") + (i + 2 < b.length ? B64[n & 63] : "=");
            if (s.length > 8000) { o.push(s); s = ""; }
        }
        return o.join("") + s;
    }
    // 8-bit RGB PNG with stored (uncompressed) blocks
    AX.png = function (w, h, rgb) {
        var row = w * 3 + 1, raw = new Uint8Array(row * h), y, i;
        for (y = 0; y < h; y++) raw.set(rgb.subarray(y * w * 3, (y + 1) * w * 3), y * row + 1);
        if (!CRC) { CRC = new Uint32Array(256); for (i = 0; i < 256; i++) { var c = i; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ c >>> 1 : c >>> 1; CRC[i] = c >>> 0; } }
        var blocks = Math.ceil(raw.length / 65535), z = new Uint8Array(2 + blocks * 5 + raw.length + 4), p = 0, a = 1, b = 0;
        z[p++] = 0x78; z[p++] = 1;
        for (i = 0; i < blocks; i++) {
            var n = Math.min(65535, raw.length - i * 65535);
            z[p++] = i === blocks - 1 ? 1 : 0; z[p++] = n & 255; z[p++] = n >> 8; z[p++] = ~n & 255; z[p++] = ~n >> 8 & 255;
            z.set(raw.subarray(i * 65535, i * 65535 + n), p); p += n;
        }
        for (i = 0; i < raw.length; i++) { a = (a + raw[i]) % 65521; b = (b + a) % 65521; }
        z[p++] = b >> 8; z[p++] = b & 255; z[p++] = a >> 8; z[p++] = a & 255;
        function be(x) { return [x >>> 24, x >>> 16 & 255, x >>> 8 & 255, x & 255]; }
        function chunk(t, d) {
            var o = new Uint8Array(d.length + 12), c = 0xFFFFFFFF;
            o.set(be(d.length)); for (var i = 0; i < 4; i++) o[4 + i] = t.charCodeAt(i);
            o.set(d, 8);
            for (i = 4; i < d.length + 8; i++) c = CRC[(c ^ o[i]) & 255] ^ c >>> 8;
            o.set(be((c ^ 0xFFFFFFFF) >>> 0), d.length + 8);
            return o;
        }
        var parts = [new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", be(w).concat(be(h), [8, 2, 0, 0, 0])), chunk("IDAT", z), chunk("IEND", [])], len = 0;
        parts.forEach(function (q) { len += q.length; });
        var o = new Uint8Array(len); p = 0;
        parts.forEach(function (q) { o.set(q, p); p += q.length; });
        return o;
    };
    AX.parseCube = function (s) {
        var r = { n1: 0, n3: 0, min: [0, 0, 0], max: [1, 1, 1], min3: null, max3: null, title: "", v: [] }, m;
        s.split(/[\r\n]+/).forEach(function (l) {
            l = l.replace(/#.*/, "").trim();
            if (!l) return;
            if (/^[-+.\d]/.test(l)) { var a = l.split(/[\s,]+/); if (a.length >= 3) r.v.push(+a[0], +a[1], +a[2]); return; }
            if ((m = /^TITLE\s+"?([^"]*)/i.exec(l))) r.title = m[1].trim();
            else if ((m = /^LUT_1D_SIZE\s+(\d+)/i.exec(l))) r.n1 = +m[1];
            else if ((m = /^LUT_3D_SIZE\s+(\d+)/i.exec(l))) r.n3 = +m[1];
            else if ((m = /^DOMAIN_MIN\s+(.*)/i.exec(l))) r.min = AX.numbers(m[1]);
            else if ((m = /^DOMAIN_MAX\s+(.*)/i.exec(l))) r.max = AX.numbers(m[1]);
            else if ((m = /^LUT_1D_INPUT_RANGE\s+(.*)/i.exec(l))) { var x = AX.numbers(m[1]); r.min = [x[0], x[0], x[0]]; r.max = [x[1], x[1], x[1]]; }
            else if ((m = /^LUT_3D_INPUT_RANGE\s+(.*)/i.exec(l))) { x = AX.numbers(m[1]); r.min3 = x[0]; r.max3 = x[1]; if (!r.n1) { r.min = [x[0], x[0], x[0]]; r.max = [x[1], x[1], x[1]]; } }
        });
        var want = 3 * (r.n1 + r.n3 * r.n3 * r.n3);
        if (!want || r.v.length < want || r.n3 > 129 || r.n1 > 65536) AX.refuse("LUT 데이터가 완전하지 않습니다 (" + r.v.length / 3 + "/" + want / 3 + "줄)", "The LUT data is incomplete (" + r.v.length / 3 + " of " + want / 3 + " lines)");
        return r;
    };
    // Adds the table to a plugin; returns GLSL of `vec3 NAME(vec3 c)`.
    AX.addLut = function (p, r, name) {
        var g = "", k = Object.keys(p.textures).length, lo = Infinity, hi = -Infinity;
        r.v.forEach(function (x) { if (!isFinite(x)) x = 0; lo = Math.min(lo, x); hi = Math.max(hi, x); });
        if (!(hi > lo)) hi = lo + 1;
        function tex(w, h, at) {  // the high bytes in the upper half, the low bytes in the lower half
            var d = new Uint8Array(w * h * 6);
            for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) for (var c = 0; c < 3; c++) {
                var v = Math.round((at(x, y, c) - lo) / (hi - lo) * 65535);
                d[(y * w + x) * 3 + c] = v >> 8; d[((y + h) * w + x) * 3 + c] = v & 255;
            }
            var n = "ax_lut" + k++;
            p.textures[n] = { file: "textures/" + n + ".png", colorSpace: "data", filter: "nearest" };
            p.binary["textures/" + n + ".png"] = base64(AX.png(w, h * 2, d));
            return n;
        }
        function fetch(n, w, h) { return "vec3 " + n + "_at(ivec2 p) { return (texelFetch(" + n + ", p, 0).rgb * 65280.0 + texelFetch(" + n + ", p + ivec2(0, " + h + "), 0).rgb * 255.0) / 65535.0 * " + AX.num(hi - lo) + " + (" + AX.num(lo) + "); }\n"; }
        var dom = "    c = (c - vec3(" + r.min.map(AX.num).join(", ") + ")) / vec3(" + r.max.map(function (x, i) { return AX.num(x - r.min[i] || 1); }).join(", ") + ");\n", one = "", three = "", off = r.n1 * 3;
        if (r.n1) {
            var w1 = Math.min(r.n1, 4096), h1 = Math.ceil(r.n1 / w1), a = tex(w1, h1, function (x, y, c) { return r.v[Math.min(r.n1 - 1, y * w1 + x) * 3 + c]; });
            g += fetch(a, w1, h1) + "vec3 " + a + "_i(int i) { return " + a + "_at(ivec2(i % " + w1 + ", i / " + w1 + ")); }\n";
            one = "    { vec3 q = clamp(c, 0.0, 1.0) * " + AX.num(r.n1 - 1) + "; ivec3 i = ivec3(min(floor(q), " + AX.num(Math.max(0, r.n1 - 2)) + ")); vec3 f = q - vec3(i);\n" +
                "      c = vec3(mix(" + a + "_i(i.x).r, " + a + "_i(i.x + 1).r, f.x), mix(" + a + "_i(i.y).g, " + a + "_i(i.y + 1).g, f.y), mix(" + a + "_i(i.z).b, " + a + "_i(i.z + 1).b, f.z)); }\n";
            if (r.n3 && r.min3 !== null) one += "    c = (c - (" + AX.num(r.min3) + ")) / " + AX.num(r.max3 - r.min3 || 1) + ";\n";
        }
        if (r.n3) {
            var n = r.n3, col = Math.ceil(Math.sqrt(n)), rows = Math.ceil(n / col), b = tex(col * n, rows * n, function (x, y, c) {
                var z = Math.floor(y / n) * col + Math.floor(x / n);
                return z >= n ? lo : r.v[off + ((z * n + y % n) * n + x % n) * 3 + c];
            });
            g += fetch(b, col * n, rows * n) + "vec3 " + b + "_i(ivec3 i) { return " + b + "_at(ivec2(i.z % " + col + ", i.z / " + col + ") * " + n + " + i.xy); }\n";
            // Tetrahedral interpolation, like Resolve and After Effects at high quality
            three = "    vec3 q = clamp(c, 0.0, 1.0) * " + AX.num(n - 1) + ", b = min(floor(q), " + AX.num(n - 2) + "), f = q - b;\n    ivec3 i = ivec3(b);\n" +
                "    vec3 r = step(f.yzx, f.xyz), l = 1.0 - r, i1 = min(r.xyz, l.zxy), i2 = max(r.xyz, l.zxy);\n" +
                "    float hi = max(f.x, max(f.y, f.z)), lo = min(f.x, min(f.y, f.z)), mid = f.x + f.y + f.z - hi - lo;\n" +
                "    c = " + b + "_i(i) * (1.0 - hi) + " + b + "_i(i + ivec3(i1)) * (hi - mid) + " + b + "_i(i + ivec3(i2)) * (mid - lo) + " + b + "_i(i + 1) * lo;\n";
        }
        return g + "vec3 " + name + "(vec3 c) {\n" + dom + one + three + "    return c;\n}\n";
    };
    AX.lut = function (ctx, s) {
        var p = new AX.Plugin(ctx, "lut", false), r = AX.parseCube(s), map = {};
        map.ax_in = p.source({ kind: "source" });
        p.param("exposure", "float", { ko: "LUT 전 노출", en: "Exposure before the LUT" }, { default: 0, min: -4, max: 4 });
        var g = AX.addLut(p, r, "ax_lut");
        p.passes.push({ map: map, size: "ax_full", globals: g, body: "vec4 ax_run() { vec4 c = ax_at(ax_in, ax_uv); return vec4(ax_lut(ax_enc(ax_dec(c.rgb) * exp2(axp_exposure))), c.a); }\n", call: "ax_run()" });
        return p.finish({ name: AX.human(ctx.stem), description: "LUT " + (r.n3 ? r.n3 + "x" + r.n3 + "x" + r.n3 : r.n1) + (r.title ? ": " + r.title : "") });
    };
})();
if (typeof module !== "undefined") module.exports = AX;
