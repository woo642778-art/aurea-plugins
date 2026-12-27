// Deterministic time-cache check (batch 5, time direction).
//
// Executes representative history effects (Echo, S_Trails, Twixtor,
// DE:Noise, S_Feedback) over a synthetic moving scene with CanvasKit
// (real Skia SkSL), following the host semantics of patch
// 0003-deterministic-history and each effect's declared
// x-compat.timeAccess:
//
//   sequential : frames 0..T rendered in order, history from the cache
//                (input[-1] = previous input, selfOutput[-1] = previous
//                own output; frame 0 history = input(0)).
//   scrub      : fresh cache, jump straight to frame T. A miss
//                re-renders deterministically: input kind renders the
//                chain prefix at T-1 (here: the scene itself, single
//                effect), self-output kind renders sequentially from
//                the nearest checkpoint (frame % 30 == 0; none cached
//                here, so from frame 0).
//   checkpoint : cache prefilled through frame 30, then jump to T;
//                self-output re-render starts at the checkpoint.
//   legacy     : negative control -- scrub with the pre-0003 semantics
//                (history = current input, nothing held), which must
//                differ from sequential or the test cannot tell.
//
// Sequential and scrub/checkpoint pixels at frame T must match; the
// report carries mean/max abs diff, differing-pixel fraction, cache
// entries and re-render counts. This verifies the cache semantics and
// SkSL execution offline; it is NOT an iPad/device render and does not
// exercise the C++ host code path (see batches/time-cache.md).
//
// Usage: node tools/time_cache_check.mjs [--out report.json]
//        [--png-dir dir] [--frame T] [--size WxH]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PROTO = path.dirname(HERE);
const args = process.argv.slice(2);
let out = null, pngDir = null, target = 37, sizeArg = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--out") out = args[++i];
  else if (args[i] === "--png-dir") pngDir = args[++i];
  else if (args[i] === "--frame") target = Number(args[++i]);
  else if (args[i] === "--size") sizeArg = args[++i];
}
const [W, H] = sizeArg ? sizeArg.split("x").map(Number) : [192, 108];
const FPS = 30, CHECKPOINT = 30;
const EFFECTS = [
  "community.ae-native.echo",
  "community.borisfx-sapphire.trails",
  "community.revisionfx.retime",
  "community.revisionfx.de-noise",
  "community.borisfx-sapphire.feedback",
];

function resolveCanvaskit(cand) {
  if (!cand) return null;
  const p = path.resolve(cand.replace(/^~/, os.homedir()));
  for (const t of [p, path.join(p, "node_modules", "canvaskit-wasm")]) {
    if (fs.existsSync(path.join(t, "bin", "canvaskit.js"))) return t;
  }
  return null;
}
async function loadCanvasKit() {
  const cands = [process.env.CANVASKIT_PATH,
    path.join(HERE, "node_modules", "canvaskit-wasm"),
    path.join(PROTO, "node_modules", "canvaskit-wasm"),
    path.join(os.homedir(), "workspace", ".scratch", "ck")];
  for (const c of cands) {
    const hit = resolveCanvaskit(c);
    if (!hit) continue;
    const require = createRequire(import.meta.url);
    const init = require(path.join(hit, "bin", "canvaskit.js"));
    return init({ locateFile: f => path.join(hit, "bin", f) });
  }
  console.error("canvaskit-wasm not found (see tools/sksl_check.mjs)");
  process.exit(2);
}

const srgbToLinear = c => c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);

function uniformDecls(sksl) {
  const decls = [];
  const re = /uniform\s+(?:layout\([^)]*\)\s*)?(float|int|half|float2|float3|float4|int2|int3|int4|half2|half3|half4|float2x2|float3x3|float4x4)\s+(\w+)(\[(\d+)\])?\s*;/g;
  let m;
  const sizes = { float: 1, int: 1, half: 1, float2: 2, int2: 2, half2: 2,
    float3: 3, int3: 3, half3: 3, float4: 4, int4: 4, half4: 4,
    float2x2: 4, float3x3: 9, float4x4: 16 };
  while ((m = re.exec(sksl))) decls.push({ name: m[2], floats: sizes[m[1]] * (m[4] ? +m[4] : 1) });
  return decls;
}
const childNames = sksl => [...sksl.matchAll(/uniform\s+shader\s+(\w+)\s*;/g)].map(m => m[1]);

function paramValues(def) {
  const values = new Map();
  for (const p of def.params || []) {
    const name = p.uniformName || p.id;
    const d = p.default;
    if (p.type === "color" && typeof d === "string") {
      const hex = d.replace("#", "");
      values.set(name, [0, 2, 4].map(i => srgbToLinear(parseInt(hex.substr(i, 2), 16) / 255)).concat(1));
    } else if (p.type === "point" && Array.isArray(d)) values.set(name, [d[0], d[1]]);
    else if (typeof d === "number") values.set(name, [p.unit === "deg" ? d * Math.PI / 180 : d]);
    else if (typeof d === "boolean") values.set(name, [d ? 1 : 0]);
  }
  return values;
}

async function main() {
  const CK = await loadCanvasKit();
  if (pngDir) fs.mkdirSync(pngDir, { recursive: true });
  const report = { tool: "time_cache_check", size: [W, H], fps: FPS,
    targetFrame: target, checkpointEvery: CHECKPOINT, effects: [] };

  // Synthetic scene at a frame: gradient, a disc travelling left->right
  // with a vertical bob, a counter-moving bar, and per-frame seeded
  // grain (so temporal denoise has something frame-specific to average).
  // Pure function of the frame number -- that is the determinism the
  // cache relies on.
  function sceneImage(frame) {
    const surface = CK.MakeSurface(W, H);
    const canvas = surface.getCanvas();
    const paint = new CK.Paint();
    paint.setShader(CK.Shader.MakeLinearGradient([0, 0], [0, H],
      [CK.Color(30, 50, 110, 1), CK.Color(200, 110, 60, 1)], [0, 1], CK.TileMode.Clamp));
    canvas.drawRect(CK.XYWHRect(0, 0, W, H), paint);
    paint.setShader(null);
    paint.setColor(CK.Color(40, 220, 120, 1));
    const barX = W - ((frame * 3) % (W + 40)) - 20;
    canvas.drawRect(CK.XYWHRect(barX, H * 0.72, 14, H * 0.28), paint);
    paint.setColor(CK.Color(255, 240, 200, 1));
    const cx = 16 + (frame * 4) % (W - 32);
    const cy = H * 0.45 + Math.sin(frame * 0.35) * H * 0.16;
    canvas.drawCircle(cx, cy, 13, paint);
    let seed = 1234567 + frame * 7919;
    const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
    for (let i = 0; i < 500; i++) {
      const v = Math.floor(rnd() * 255);
      paint.setColor(CK.Color(v, v, v, 0.35));
      canvas.drawRect(CK.XYWHRect(rnd() * W, rnd() * H, 2, 2), paint);
    }
    paint.delete();
    const img = surface.makeImageSnapshot();
    surface.delete();
    return img;
  }
  function blankImage() {
    const surface = CK.MakeSurface(1, 1);
    surface.getCanvas().clear(CK.Color(0, 0, 0, 0));
    const img = surface.makeImageSnapshot();
    surface.delete();
    return img;
  }
  const blank = blankImage();

  function readPixels(img) {
    const px = img.readPixels(0, 0, { width: W, height: H,
      colorType: CK.ColorType.RGBA_8888, alphaType: CK.AlphaType.Premul,
      colorSpace: CK.ColorSpace.SRGB }).subarray(0, W * H * 4);
    let scale = 1;
    for (let i = 0; i < px.length; i++) if (px[i] > 10) { scale = 255; break; }
    const outPx = new Float32Array(px.length);
    for (let i = 0; i < px.length; i++) outPx[i] = px[i] / scale;
    return outPx;
  }
  function diffStats(a, b) {
    let sum = 0, max = 0, differing = 0;
    for (let i = 0; i < a.length; i++) {
      const d = Math.abs(a[i] - b[i]);
      sum += d; if (d > max) max = d;
      if (i % 4 === 0 && (d > 1 / 255 || Math.abs(a[i + 1] - b[i + 1]) > 1 / 255 ||
          Math.abs(a[i + 2] - b[i + 2]) > 1 / 255)) differing++;
    }
    return { meanAbsDiff: +(sum / a.length).toFixed(8),
      maxAbsDiff: +max.toFixed(6),
      differingPixelFrac: +(differing / (W * H)).toFixed(6) };
  }
  function savePng(name, img) {
    if (!pngDir) return;
    const bytes = img.encodeToBytes(CK.ImageFormat.PNG);
    if (bytes) fs.writeFileSync(path.join(pngDir, name), bytes);
  }

  for (const id of EFFECTS) {
    const file = path.join(PROTO, "converted", id + ".json");
    if (!fs.existsSync(file)) {
      report.effects.push({ id, ok: false, error: "not in converted/" });
      console.log(id, "missing");
      continue;
    }
    const def = JSON.parse(fs.readFileSync(file, "utf8"));
    const compat = def["x-compat"] || {};
    const timeAccess = compat.timeAccess || { input: [-1] };
    const selfKind = (timeAccess.selfOutput || []).includes(-1);
    const values = paramValues(def);
    const compiled = def.passes.map(pass => {
      let error = null, effect = null;
      try { effect = CK.RuntimeEffect.Make(pass.sksl, e => { error = String(e).split("\n")[0]; }); }
      catch (e) { error = String(e).split("\n")[0]; }
      return { effect, error };
    });
    const compileErrors = compiled.map((c, i) => c.error ? { pass: i, error: c.error } : null).filter(Boolean);

    // One effect render at a frame with an explicit history image.
    // Returns a W x H image (final pass upscaled), caller deletes.
    function render(frame, history) {
      const source = sceneImage(frame);
      const buffers = new Map();
      let result = null, error = null;
      for (const [passIndex, pass] of def.passes.entries()) {
        const scale = pass.scale ?? 1;
        const pw = Math.max(1, Math.round(W * scale));
        const ph = Math.max(1, Math.round(H * scale));
        const effect = compiled[passIndex].effect;
        if (!effect) { error = compiled[passIndex].error; break; }
        const decls = uniformDecls(pass.sksl);
        const uniforms = new Float32Array(decls.reduce((a, d) => a + d.floats, 0));
        let at = 0;
        for (const d of decls) {
          let v = values.get(d.name);
          if (!v) {
            if (d.name === "size") v = [pw, ph];
            else if (d.name === "time") v = [frame / FPS];
            else if (d.name === "u_frame") v = [frame];
            else if (d.name === "u_fps") v = [FPS];
            else if (d.name === "u_resolution") v = [pw, ph, 1 / pw, 1 / ph];
            else if (d.name === "u_region") v = [0, 0, W, H];
            else if (d.name === "u_layer") v = [W, H, 1 / W, 1 / H];
            else if (d.name.endsWith("_connected_f")) v = [0];
            else if (d.name.endsWith("_size")) v = [pw, ph];
            else v = [0];
          }
          for (let i = 0; i < d.floats; i++) uniforms[at + i] = v[i] ?? 0;
          at += d.floats;
        }
        const children = childNames(pass.sksl).map(name => {
          const mapped = (pass.inputs || {})[name] || name;
          let image = blank, imageScale = 1;
          if (mapped === "image") image = source;
          else if (mapped === "aurea_history") image = history;
          else if (buffers.has(mapped)) { image = buffers.get(mapped).image; imageScale = buffers.get(mapped).scale; }
          const k = scale / imageScale;
          return image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
            CK.FilterMode.Linear, CK.MipmapMode.None, CK.Matrix.scaled(k, k));
        });
        if (uniforms.length !== effect.getUniformFloatCount()) {
          error = `uniform float count ${uniforms.length} != ${effect.getUniformFloatCount()}`;
          children.forEach(c => c.delete()); break;
        }
        const shader = effect.makeShaderWithChildren(uniforms, children);
        const surface = CK.MakeSurface(pw, ph);
        const paint = new CK.Paint();
        paint.setShader(shader);
        paint.setBlendMode(CK.BlendMode.Src);
        surface.getCanvas().drawRect(CK.XYWHRect(0, 0, pw, ph), paint);
        const image = surface.makeImageSnapshot();
        paint.delete(); shader.delete(); surface.delete();
        children.forEach(c => c.delete());
        if (pass.target) buffers.set(pass.target, { image, scale });
        else result = { image, scale };
      }
      for (const b of buffers.values()) b.image.delete();
      source.delete();
      if (error || !result) throw new Error(error || "no final pass");
      if (result.scale === 1 && result.image.width() === W) return result.image;
      const surface = CK.MakeSurface(W, H);
      const paint = new CK.Paint();
      paint.setShader(result.image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
        CK.FilterMode.Linear, CK.MipmapMode.None,
        CK.Matrix.scaled(1 / result.scale, 1 / result.scale)));
      paint.setBlendMode(CK.BlendMode.Src);
      surface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
      const img = surface.makeImageSnapshot();
      paint.delete(); surface.delete(); result.image.delete();
      return img;
    }

    // Cache model mirroring patch 0003: entries keyed (frame, kind),
    // kind 0 = input, 1 = self output. Input entries are the scene
    // (chain prefix of a single-effect chain); resolving a self-output
    // miss renders sequentially from the nearest checkpoint entry.
    function makeCache() {
      return { entries: new Map(), renders: 0,
        key: (frame, kind) => frame + ":" + kind };
    }
    function storeInput(cache, frame) {
      const k = cache.key(frame, 0);
      if (!cache.entries.has(k)) cache.entries.set(k, sceneImage(frame));
      return cache.entries.get(k);
    }
    function renderCached(cache, frame) {
      // History for this frame, resolving misses deterministically.
      let history;
      if (frame === 0) history = storeInput(cache, 0);
      else if (!selfKind) history = storeInput(cache, frame - 1);
      else {
        const k = cache.key(frame - 1, 1);
        if (!cache.entries.has(k)) {
          let from = 0;
          for (let n = frame - 1; n >= 0; n--)
            if (n % CHECKPOINT === 0 && cache.entries.has(cache.key(n, 1))) { from = n + 1; break; }
          for (let n = from; n <= frame - 1; n++) renderCached(cache, n);
        }
        history = cache.entries.get(k);
      }
      storeInput(cache, frame);
      const img = render(frame, history);
      cache.renders++;
      const k = cache.key(frame, 1);
      if (cache.entries.has(k)) cache.entries.get(k).delete();
      cache.entries.set(k, img);
      return img;
    }
    function freeCache(cache) {
      for (const img of cache.entries.values()) img.delete();
      cache.entries.clear();
    }

    const entry = { id, name: def.name, passes: def.passes.length,
      timeAccess, historyKind: selfKind ? "selfOutput[-1]" : "input[-1]",
      compileErrors };
    try {
      // Sequential 0..T. Snapshot the frame-30 self output as the
      // checkpoint entry the checkpoint path resumes from (in the host
      // this entry simply survives in the cache; copying it here avoids
      // re-rendering the prefill, whose cost is reported separately).
      const seqCache = makeCache();
      let seqImg = null, checkpointImg = null;
      for (let n = 0; n <= target; n++) {
        seqImg = renderCached(seqCache, n);
        if (n === CHECKPOINT) {
          const surface = CK.MakeSurface(W, H);
          const paint = new CK.Paint();
          paint.setShader(seqImg.makeShaderOptions(CK.TileMode.Clamp, CK.TileMode.Clamp,
            CK.FilterMode.Nearest, CK.MipmapMode.None, CK.Matrix.identity()));
          paint.setBlendMode(CK.BlendMode.Src);
          surface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
          checkpointImg = surface.makeImageSnapshot();
          paint.delete(); surface.delete();
        }
      }
      const seqPx = readPixels(seqImg);
      entry.sequential = { renders: seqCache.renders, cacheEntries: seqCache.entries.size };
      savePng(`${id}.sequential.png`, seqImg);

      // Scrub: fresh cache, jump to T.
      const scrubCache = makeCache();
      const scrubImg = renderCached(scrubCache, target);
      entry.scrub = { renders: scrubCache.renders, cacheEntries: scrubCache.entries.size,
        ...diffStats(seqPx, readPixels(scrubImg)) };
      savePng(`${id}.scrub.png`, scrubImg);
      freeCache(scrubCache);

      // Checkpoint: cache holds only the frame-30 checkpoint entry,
      // jump to T (prefill cost = CHECKPOINT+1 sequential renders,
      // already counted in the sequential path).
      const ckCache = makeCache();
      if (checkpointImg) ckCache.entries.set(ckCache.key(CHECKPOINT, 1), checkpointImg);
      const beforeJump = 0;
      const ckImg = renderCached(ckCache, target);
      entry.checkpoint = { prefillRenders: CHECKPOINT + 1,
        jumpRenders: ckCache.renders - beforeJump,
        cacheEntries: ckCache.entries.size,
        ...diffStats(seqPx, readPixels(ckImg)) };
      savePng(`${id}.checkpoint.png`, ckImg);
      freeCache(ckCache);

      // Legacy negative control: history = current input.
      const legacyHistory = sceneImage(target);
      const legacyImg = render(target, legacyHistory);
      entry.legacyScrub = diffStats(seqPx, readPixels(legacyImg));
      savePng(`${id}.legacy.png`, legacyImg);
      legacyImg.delete(); legacyHistory.delete();

      entry.ok = compileErrors.length === 0 &&
        entry.scrub.maxAbsDiff === 0 && entry.checkpoint.maxAbsDiff === 0;
      freeCache(seqCache);
    } catch (e) {
      entry.ok = false;
      entry.error = String(e && e.message || e);
    }
    compiled.forEach(c => c.effect && c.effect.delete());
    report.effects.push(entry);
    console.log(id, JSON.stringify(entry));
  }
  blank.delete();
  const failed = report.effects.filter(e => !e.ok);
  report.summary = { effects: report.effects.length, failed: failed.length };
  if (out) fs.writeFileSync(out, JSON.stringify(report, null, 2) + "\n");
  console.log(`time cache: ${report.effects.length - failed.length}/${report.effects.length} effects ok`);
  process.exit(failed.length ? 1 : 0);
}
main();
