// node cli.mjs OUT [--all] file-or-folder...: converts every shader found, one plugin folder each. Prints a report.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
const AX = createRequire(import.meta.url)("./main.js");
let [out, ...args] = process.argv.slice(2);
const all = args.includes("--all"); args = args.filter(a => a !== "--all");
const walk = p => fs.statSync(p).isDirectory() ? fs.readdirSync(p).filter(f => !f.startsWith(".")).flatMap(f => walk(path.join(p, f))) : [p];
const SHADER = /\.(fs|frag|glsl|pbk|dctl|cube|json|txt|isf)$/i, TEXT = /\.(fs|vs|frag|vert|glsl|pbk|dctl|cube|json|txt|isf|h)$/i, IMAGE = /\.(png|jpe?g)$/i;
const rep = [], used = {};
for (const a of args) {
    const root = fs.statSync(a).isDirectory() ? a : path.dirname(a), list = fs.statSync(a).isDirectory() ? walk(a) : fs.readdirSync(root).map(f => path.join(root, f)).filter(f => fs.statSync(f).isFile());
    const files = {}, images = {};
    for (const f of list) {
        const r = path.relative(root, f);
        if (TEXT.test(f) && fs.statSync(f).size < 4e6) files[r] = fs.readFileSync(f, "utf8"); else if (IMAGE.test(f)) images[r] = 1;
    }
    for (const n of fs.statSync(a).isDirectory() ? Object.keys(files) : [path.basename(a)]) {
        if (!SHADER.test(n)) continue;
        const r = AX.convert({ name: n, text: files[n], files, images, lang: "ko", all });
        if (r.unknown) continue;
        rep.push({ file: path.join(root, n), ok: r.ok, native: r.native, id: r.id, format: r.format, error: r.error, bug: r.bug, notes: r.notes });
        if (!r.ok || r.native) continue;
        let id = r.id; used[id] = (used[id] || 0) + 1; if (used[id] > 1) id += "-" + used[id];
        const d = path.join(out, id);
        for (const [f, t] of Object.entries(r.files)) { fs.mkdirSync(path.dirname(path.join(d, f)), { recursive: true }); fs.writeFileSync(path.join(d, f), f === "plugin.json" ? JSON.stringify({ ...JSON.parse(t), id }, null, 1) : t); }
        for (const [f, b] of Object.entries(r.binary)) { fs.mkdirSync(path.dirname(path.join(d, f)), { recursive: true }); fs.writeFileSync(path.join(d, f), Buffer.from(b, "base64")); }
        for (const [f, src] of Object.entries(r.copy)) { fs.mkdirSync(path.dirname(path.join(d, f)), { recursive: true }); fs.copyFileSync(path.join(root, src), path.join(d, f)); }
    }
}
fs.mkdirSync(out, { recursive: true });
fs.writeFileSync(path.join(out, "report.json"), JSON.stringify(rep, null, 1));
const err = {};
for (const r of rep) if (!r.ok) (err[r.error.replace(/^[^:]*: /, "").slice(0, 110)] ??= []).push(path.basename(r.file));
console.log(`${rep.length} shaders, ${rep.filter(r => r.ok).length} converted (${rep.filter(r => r.native).length} left to AUREA), ${rep.filter(r => !r.ok).length} refused, ${rep.filter(r => r.bug).length} converter errors`);
for (const [e, l] of Object.entries(err).sort((a, b) => b[1].length - a[1].length).slice(0, 40)) console.log(` ${l.length}x ${e} [${l.slice(0, 3).join(", ")}]`);
