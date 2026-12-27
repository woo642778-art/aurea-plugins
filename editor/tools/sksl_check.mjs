#!/usr/bin/env node
// sksl_check.mjs — compile every converted pass's SkSL with the real Skia
// compiler (CanvasKit WASM, CK.RuntimeEffect.Make) and report failures.
//
// This is the check the GLSL-shim render comparison cannot do: SkSL is
// stricter than GLSL (no implicit int->float, reserved names, array
// constructor rules, ...), so a pass can render fine through the shim and
// still be rejected by Skia. Run this over the whole converted corpus
// (converted/) before claiming conversion success.
//
// Usage:
//   node tools/sksl_check.mjs [path ...] [options]
//     path              converted effect JSON file(s) and/or directory(ies)
//                       (directories are walked recursively for *.json).
//                       Default: ../converted if it exists, else ../effects.
//   --canvaskit <path>  canvaskit-wasm package dir, a dir containing
//                       node_modules/canvaskit-wasm, or bin/canvaskit.js.
//                       Also via env CANVASKIT_PATH. Default search:
//                       ./node_modules, ../node_modules,
//                       ~/workspace/.scratch/ck (this workspace's install).
//   --out <file>        JSON report path (default: ./sksl-check-report.json
//                       next to this script's parent dir; "-" = stdout only
//                       summary, no file). Use --out - to skip writing.
//   --batch <n>         print progress every n passes (default 100).
//   --limit <n>         stop after n files (smoke test).
//   --quiet             only the final summary.
//   --no-fail-exit      exit 0 even when passes fail (default: exit 1).
//
// Error capture: RuntimeEffect.Make(sksl, callback) delivers the compiler
// error text to the callback. Without a callback CanvasKit prints it via
// console.log (i.e. process.stdout.write) — NOT console.error/stderr —
// verified against canvaskit-wasm 0.42.0. We pass the callback and also
// intercept stdout/console during the call as a fallback, so no error
// text leaks into the progress output either way.
//
// Exit codes: 0 = all passes compiled, 1 = some failed, 2 = setup/usage.
import { createRequire } from "node:module";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PROTO = path.dirname(HERE);

// ---------------------------------------------------------------- args
function parseArgs(argv) {
  const opts = { paths: [], canvaskit: null, out: null, batch: 100,
                 limit: 0, quiet: false, failExit: true };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--canvaskit") opts.canvaskit = argv[++i];
    else if (a === "--out") opts.out = argv[++i];
    else if (a === "--batch") opts.batch = Math.max(1, parseInt(argv[++i], 10) || 100);
    else if (a === "--limit") opts.limit = Math.max(0, parseInt(argv[++i], 10) || 0);
    else if (a === "--quiet") opts.quiet = true;
    else if (a === "--no-fail-exit") opts.failExit = false;
    else if (a === "-h" || a === "--help") { printHelp(); process.exit(0); }
    else if (a.startsWith("--")) { console.error(`unknown option: ${a}`); process.exit(2); }
    else opts.paths.push(a);
  }
  return opts;
}
function printHelp() {
  console.log(fs.readFileSync(fileURLToPath(import.meta.url), "utf8")
    .split("\n").filter(l => l.startsWith("//")).map(l => l.slice(3)).join("\n"));
}

// ------------------------------------------------------- canvaskit load
function canvaskitCandidates(explicit) {
  const cands = [];
  if (explicit) cands.push(explicit);
  if (process.env.CANVASKIT_PATH) cands.push(process.env.CANVASKIT_PATH);
  if (process.env.CANVASKIT_WASM_PATH) cands.push(process.env.CANVASKIT_WASM_PATH);
  if (cands.length) return cands; // explicit location: no silent fallback
  cands.push(
    path.join(HERE, "node_modules", "canvaskit-wasm"),
    path.join(PROTO, "node_modules", "canvaskit-wasm"),
    path.join(os.homedir(), "workspace", ".scratch", "ck"),
    path.join(os.homedir(), "workspace", ".scratch", "ck", "node_modules", "canvaskit-wasm"),
  );
  return cands;
}
// Resolve a candidate to {pkgDir, jsFile} or null. Accepts: package dir,
// dir containing node_modules/canvaskit-wasm, or the canvaskit.js file.
function resolveCanvaskit(cand) {
  if (!cand) return null;
  const p = path.resolve(cand.replace(/^~/, os.homedir()));
  const tries = [p, path.join(p, "node_modules", "canvaskit-wasm")];
  for (const t of tries) {
    if (fs.existsSync(path.join(t, "bin", "canvaskit.js")) &&
        fs.existsSync(path.join(t, "bin", "canvaskit.wasm")))
      return { pkgDir: t, jsFile: path.join(t, "bin", "canvaskit.js") };
    if (t.endsWith(".js") && fs.existsSync(t) &&
        fs.existsSync(path.join(path.dirname(t), "canvaskit.wasm")))
      return { pkgDir: path.dirname(path.dirname(t)), jsFile: t };
  }
  return null;
}
async function loadCanvasKit(explicit) {
  for (const cand of canvaskitCandidates(explicit)) {
    const hit = resolveCanvaskit(cand);
    if (!hit) continue;
    const require = createRequire(import.meta.url);
    const CanvasKitInit = require(hit.jsFile);
    const CK = await CanvasKitInit({
      locateFile: f => path.join(hit.pkgDir, "bin", f),
    });
    let version = null;
    try {
      version = JSON.parse(fs.readFileSync(
        path.join(hit.pkgDir, "package.json"), "utf8")).version;
    } catch { /* version is informational only */ }
    return { CK, pkgDir: hit.pkgDir, version };
  }
  console.error(`canvaskit-wasm not found. Install it, e.g.:

  mkdir -p ~/workspace/.scratch/ck && cd ~/workspace/.scratch/ck
  npm init -y && npm install canvaskit-wasm

then re-run, or point at an existing install:

  node tools/sksl_check.mjs converted --canvaskit /path/to/canvaskit-wasm
  CANVASKIT_PATH=/path/to/dir-with-node_modules node tools/sksl_check.mjs converted`);
  process.exit(2);
}

// ------------------------------------------------------------- inputs
function collectFiles(paths, excludeAbs) {
  const files = [];
  const walk = dir => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })
             .sort((a, b) => a.name.localeCompare(b.name))) {
      const p = path.join(dir, e.name);
      if (e.isDirectory()) walk(p);
      else if (e.isFile() && e.name.endsWith(".json") && p !== excludeAbs)
        files.push(p);
    }
  };
  for (const p of paths) {
    const abs = path.resolve(p.replace(/^~/, os.homedir()));
    if (!fs.existsSync(abs)) { console.error(`not found: ${p}`); process.exit(2); }
    if (fs.statSync(abs).isDirectory()) walk(abs);
    else files.push(abs);
  }
  return files;
}
// Pass list for one effect JSON. Converted format: passes[{target,sksl}].
// Stock AbsentMotion format (single top-level "sksl") counts as one pass.
function effectPasses(eff) {
  if (Array.isArray(eff.passes))
    return eff.passes.map((ps, i) => ({
      index: i, target: ps?.target ?? null,
      sksl: typeof ps?.sksl === "string" ? ps.sksl : null }));
  if (typeof eff.sksl === "string")
    return [{ index: 0, target: null, sksl: eff.sksl }];
  return [];
}

// ---------------------------------------------------- error classifying
// Group compiler errors into actionable buckets. The first "error:" line
// decides; quoted identifiers are normalised away for grouping but kept
// separately for the unknown-identifier tally.
function classifyError(firstLine) {
  const msg = (firstLine || "").replace(/^error:\s*\d+:\s*/, "").trim();
  const rules = [
    [/unknown identifier '([^']+)'/, m => ["unknown-identifier", m[1]]],
    [/variables of type 'bool' may not be uniform/, () => ["bool-uniform"]],
    [/parameters of type 'shader' not allowed/, () => ["shader-parameter"]],
    [/may not be uniform|uniform .* not allowed/, () => ["uniform-not-allowed"]],
    [/no match for (?:operator|function)/, () => ["no-matching-function/operator"]],
    [/no match for (\w+)\(/, m => ["no-matching-function/operator", m[1]]],
    [/no matching function for call to '([^']+)'/, m => ["no-matching-function/operator", m[1]]],
    [/cannot assign|type mismatch|expected '[^']+', but found|incompatible/, () => ["type-mismatch"]],
    [/is a reserved (?:name|word)|reserved identifier/, () => ["reserved-name"]],
    [/duplicate definition|redefinition|already defined/, () => ["duplicate-definition"]],
    [/construction of array|array (?:size|constructor|initiali)|index .* out of bounds/, () => ["array"]],
    [/expected .* but found|expected '[^']+'|syntax error/, () => ["syntax"]],
    [/constructor|too (?:many|few) arguments/, () => ["constructor/arity"]],
    [/swizzle/, () => ["swizzle"]],
    [/break|continue|return/, () => ["control-flow"]],
    [/division by zero|constant .* overflow/, () => ["constant-fold"]],
  ];
  for (const [re, fn] of rules) {
    const m = msg.match(re);
    if (m) { const [cat, detail] = fn(m); return { category: cat, detail: detail || null, message: msg }; }
  }
  return { category: "other", detail: null, message: msg };
}

// Compile one SkSL string; returns {ok, errorText}. Callback is the
// primary channel; stdout/console interception is the fallback (see header).
function compilePass(CK, sksl) {
  let cbError = null;
  const captured = [];
  const origStdout = process.stdout.write.bind(process.stdout);
  const origLog = console.log, origErr = console.error;
  process.stdout.write = (chunk, ...rest) => {
    captured.push(String(chunk)); return true;
  };
  console.log = console.error = (...a) => captured.push(a.join(" "));
  let eff = null;
  try {
    eff = CK.RuntimeEffect.Make(sksl, err => { cbError = err; });
  } catch (e) {
    cbError = cbError || `exception: ${e && e.message || e}`;
  } finally {
    process.stdout.write = origStdout;
    console.log = origLog; console.error = origErr;
  }
  if (eff) { try { eff.delete(); } catch { /* already gone */ } }
  const errorText = cbError || (eff ? null : captured.join("").trim() || "(no error text)");
  return { ok: !!eff, errorText };
}

// ---------------------------------------------------------------- main
async function main() {
  const opts = parseArgs(process.argv.slice(2));
  let inputs = opts.paths;
  if (!inputs.length) {
    const converted = path.join(PROTO, "converted");
    inputs = [fs.existsSync(converted) ? converted : path.join(PROTO, "effects")];
  }
  const outPath = opts.out === "-" ? null
    : path.resolve(opts.out || path.join(PROTO, "sksl-check-report.json"));
  const files = collectFiles(inputs, outPath);
  const selected = opts.limit ? files.slice(0, opts.limit) : files;
  if (!selected.length) { console.error("no .json files found in input"); process.exit(2); }

  const { CK, pkgDir, version } = await loadCanvasKit(opts.canvaskit);
  if (!opts.quiet)
    console.log(`canvaskit-wasm ${version || "?"} (${pkgDir})\n` +
                `checking ${selected.length} file(s) from ${inputs.join(", ")}`);

  const t0 = Date.now();
  const report = {
    tool: "sksl_check.mjs", generatedAt: new Date().toISOString(),
    canvaskit: { path: pkgDir, version },
    inputs, totals: { files: 0, filesOk: 0, filesFail: 0, filesSkipped: 0,
                      passes: 0, passesOk: 0, passesFail: 0, elapsedMs: 0 },
    errorCategories: [], unknownIdentifiers: [], files: [],
  };
  const catMap = new Map();   // category -> {category,count,examples[]}
  const identMap = new Map(); // identifier -> count
  let passesDone = 0;

  for (const file of selected) {
    let eff = null, parseError = null;
    try { eff = JSON.parse(fs.readFileSync(file, "utf8")); }
    catch (e) { parseError = String(e.message || e); }
    const rel = path.relative(process.cwd(), file);
    const row = { file: rel, id: eff?.id ?? null, name: eff?.name ?? null,
                  ok: true, passes: [] };
    if (parseError) {
      row.ok = false; row.error = `JSON parse error: ${parseError}`;
    } else if (!eff || typeof eff !== "object" || Array.isArray(eff)) {
      row.skipped = "not an effect object (manifest/report JSON?)";
      report.totals.filesSkipped++;
    } else {
      const passes = effectPasses(eff);
      if (!passes.length) {
        row.skipped = "no passes[]/sksl (panel/audio or non-effect JSON)";
        report.totals.filesSkipped++;
      }
      for (const ps of passes) {
        report.totals.passes++;
        if (ps.sksl == null) {
          row.ok = false;
          row.passes.push({ index: ps.index, target: ps.target, ok: false,
                            category: "missing-sksl",
                            errorFirstLines: ["pass has no sksl string"] });
          report.totals.passesFail++;
          continue;
        }
        const { ok, errorText } = compilePass(CK, ps.sksl);
        const prow = { index: ps.index, target: ps.target, ok };
        if (ok) report.totals.passesOk++;
        else {
          row.ok = false; report.totals.passesFail++;
          const lines = String(errorText).split("\n").map(s => s.trim())
            .filter(Boolean);
          const first = lines.find(l => l.startsWith("error:")) || lines[0] || "";
          const { category, detail, message } = classifyError(first);
          prow.category = category;
          prow.errorFirstLines = lines.slice(0, 3);
          if (!catMap.has(category))
            catMap.set(category, { category, count: 0, examples: [] });
          const c = catMap.get(category); c.count++;
          if (c.examples.length < 5)
            c.examples.push({ file: rel, id: row.id, pass: ps.index, message });
          if (category === "unknown-identifier" && detail)
            identMap.set(detail, (identMap.get(detail) || 0) + 1);
        }
        row.passes.push(prow);
        passesDone++;
        if (!opts.quiet && passesDone % opts.batch === 0) {
          const s = ((Date.now() - t0) / 1000).toFixed(1);
          console.log(`  ... ${passesDone} passes, ` +
            `${report.totals.passesOk} ok / ${report.totals.passesFail} fail (${s}s)`);
          await new Promise(r => setImmediate(r)); // let stdout flush
        }
      }
    }
    report.totals.files++;
    if (row.ok && !row.skipped) report.totals.filesOk++;
    else if (!row.ok) report.totals.filesFail++;
    report.files.push(row);
  }

  report.totals.elapsedMs = Date.now() - t0;
  report.errorCategories = [...catMap.values()]
    .sort((a, b) => b.count - a.count);
  report.unknownIdentifiers = [...identMap.entries()]
    .map(([identifier, count]) => ({ identifier, count }))
    .sort((a, b) => b.count - a.count).slice(0, 50);

  if (outPath) {
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, JSON.stringify(report, null, 1));
  }
  const T = report.totals;
  console.log(`\nSkSL compile: ${T.passesOk}/${T.passes} passes ok, ` +
    `${T.passesFail} failed; files ${T.filesOk} ok / ${T.filesFail} fail / ` +
    `${T.filesSkipped} skipped of ${T.files} ` +
    `(${(T.elapsedMs / 1000).toFixed(1)}s)`);
  for (const c of report.errorCategories)
    console.log(`  ${c.category}: ${c.count}  e.g. ${c.examples[0]?.message || ""}`);
  if (report.unknownIdentifiers.length)
    console.log("  top unknown identifiers: " + report.unknownIdentifiers
      .slice(0, 10).map(x => `${x.identifier}×${x.count}`).join(", "));
  const failed = report.files.filter(f => !f.ok);
  for (const f of failed.slice(0, 20))
    console.log(`  FAIL ${f.id || f.file}: ` + f.passes.filter(p => !p.ok)
      .map(p => `pass${p.index} [${p.category}] ${p.errorFirstLines?.[0] || ""}`)
      .join("; "));
  if (failed.length > 20) console.log(`  ... and ${failed.length - 20} more failing files (see report)`);
  if (outPath) console.log(`report: ${outPath}`);
  if (T.passes === 0)
    console.log("WARNING: no passes were checked (wrong directory/format?)");
  process.exit(opts.failExit && (T.passesFail > 0 || T.passes === 0 ||
                                T.filesFail > 0) ? 1 : 0);
}

main().catch(e => { console.error(e); process.exit(2); });
