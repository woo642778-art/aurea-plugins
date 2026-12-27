// Host pass-graph execution check (milestone 3, host extension).
//
// Executes converted compat effects the way the patched AbsentMotion host
// does: passes in order, fractional scale per pass, named inputs bound to
// earlier targets, layerImage/history/audio/texture externals bound
// transparent (history = source, matching render_qa semantics), compat
// host uniforms (size/time/u_resolution/u_region/u_layer/u_frame/u_fps,
// <input>_size, <input>_connected_f), angle params converted deg -> rad.
//
// Rendering uses CanvasKit WASM (real Skia SkSL). This verifies the graph
// semantics and SkSL execution offline; it is NOT an iPad/device render
// and does not exercise the C++ host code path.
//
// Usage: node tools/host_graph_check.mjs [effectsDir] [--out report.json]
//        [--list ids.txt] [--png-dir dir] [--probe]
// --list: one effect id (or .json filename) per line, resolved in effectsDir.
// --png-dir: write <id>.black.png / <id>.sunset.png renders there.
// --probe: extra sunset variants with layerInputs bound to a test image
//   (<id>_connected_f=1) and package textures bound to procedural noise,
//   to measure what connecting them changes at defaults vs blank.
// CanvasKit lookup matches tools/sksl_check.mjs.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PROTO = path.dirname(HERE);
const args = process.argv.slice(2);
let dir = path.join(PROTO, "effects");
let out = null, listFile = null, pngDir = null, probe = false, sizeArg = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--out") out = args[++i];
  else if (args[i] === "--size") sizeArg = args[++i];
  else if (args[i] === "--list") listFile = args[++i];
  else if (args[i] === "--png-dir") pngDir = args[++i];
  else if (args[i] === "--probe") probe = true;
  else dir = path.resolve(args[i]);
}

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

const [W, H] = sizeArg ? sizeArg.split("x").map(Number) : [320, 180];
// CanvasKit CK.Color takes RGB in 0..255, alpha in 0..1 (verified by pixel readback).
const srgbToLinear = c => c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);

function uniformDecls(sksl) {
  // Returns [{name, floats}] for non-shader uniforms in declaration order.
  const decls = [];
  const re = /uniform\s+(?:layout\([^)]*\)\s*)?(float|int|half|float2|float3|float4|int2|int3|int4|half2|half3|half4|float2x2|float3x3|float4x4)\s+(\w+)(\[(\d+)\])?\s*;/g;
  let m;
  const sizes = { float: 1, int: 1, half: 1, float2: 2, int2: 2, half2: 2,
    float3: 3, int3: 3, half3: 3, float4: 4, int4: 4, half4: 4,
    float2x2: 4, float3x3: 9, float4x4: 16 };
  while ((m = re.exec(sksl))) {
    decls.push({ name: m[2], floats: sizes[m[1]] * (m[4] ? +m[4] : 1) });
  }
  return decls;
}
function childNames(sksl) {
  return [...sksl.matchAll(/uniform\s+shader\s+(\w+)\s*;/g)].map(m => m[1]);
}

function paramValues(def) {
  const values = new Map();
  for (const p of def.params || []) {
    const name = p.uniformName || p.id;
    const d = p.default;
    if (p.type === "color" && typeof d === "string") {
      const hex = d.replace("#", "");
      const rgb = [0, 2, 4].map(i => srgbToLinear(parseInt(hex.substr(i, 2), 16) / 255));
      values.set(name, [...rgb, 1]);
    } else if (p.type === "point" && Array.isArray(d)) {
      values.set(name, [d[0], d[1]]);
    } else if (typeof d === "number") {
      values.set(name, [p.unit === "deg" ? d * Math.PI / 180 : d]);
    } else if (typeof d === "boolean") {
      values.set(name, [d ? 1 : 0]);
    }
  }
  return values;
}

async function main() {
  const CK = await loadCanvasKit();
  let files = fs.readdirSync(dir).filter(f => f.endsWith(".json")).sort();
  if (listFile) {
    const wanted = fs.readFileSync(listFile, "utf8").split("\n")
      .map(s => s.trim()).filter(s => s && !s.startsWith("#"))
      .map(s => s.endsWith(".json") ? s : s + ".json");
    const have = new Set(files);
    const missing = wanted.filter(f => !have.has(f));
    if (missing.length) console.error("list entries not in dir:", missing.join(", "));
    files = wanted.filter(f => have.has(f));
  }
  if (pngDir) fs.mkdirSync(pngDir, { recursive: true });
  const report = { tool: "host_graph_check", size: [W, H], effects: [] };

  function sceneImage(kind) {
    const surface = CK.MakeSurface(W, H);
    const canvas = surface.getCanvas();
    if (kind === "sunset") {
      const paint = new CK.Paint();
      paint.setShader(CK.Shader.MakeLinearGradient(
        [0, 0], [0, H],
        [CK.Color(38, 64, 140, 1), CK.Color(242, 115, 64, 1), CK.Color(64, 26, 51, 1)],
        [0, 0.62, 1], CK.TileMode.Clamp));
      canvas.drawRect(CK.XYWHRect(0, 0, W, H), paint);
      const sun = new CK.Paint();
      sun.setColor(CK.Color(255, 242, 217, 1));
      canvas.drawCircle(W * 0.62, H * 0.58, 16, sun);
      sun.delete(); paint.delete();
    } else {
      canvas.clear(CK.Color(0, 0, 0, 1));
    }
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
  // Probe externals: a bright disc + bars (layer stand-in) and value noise
  // (package-texture stand-in, e.g. dirt). Deterministic, no assets.
  function probeImage(kind) {
    const surface = CK.MakeSurface(W, H);
    const canvas = surface.getCanvas();
    if (kind === "layer") {
      canvas.clear(CK.Color(13, 13, 51, 1));
      const p = new CK.Paint();
      p.setColor(CK.Color(255, 255, 255, 1));
      canvas.drawCircle(W * 0.5, H * 0.5, 42, p);
      p.setColor(CK.Color(51, 230, 77, 1));
      canvas.drawRect(CK.XYWHRect(0, H * 0.75, W, H * 0.25), p);
      p.delete();
    } else {
      let seed = 1234567;
      const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
      const p = new CK.Paint();
      for (let y = 0; y < H; y += 4) for (let x = 0; x < W; x += 4) {
        const v = rnd();
        p.setColor(CK.Color(v * 255, v * 255, v * 255, 1));
        canvas.drawRect(CK.XYWHRect(x, y, 4, 4), p);
      }
      p.delete();
    }
    const img = surface.makeImageSnapshot();
    surface.delete();
    return img;
  }
  const layerProbe = probeImage("layer");
  const textureProbe = probeImage("texture");

  for (const file of files) {
    const def = JSON.parse(fs.readFileSync(path.join(dir, file), "utf8"));
    if (!def.passes) continue;
    const compat = def["x-compat"] || {};
    const layerIds = new Set((compat.layerInputs || []).map(l => l.id));
    const textureIds = new Set(Object.keys(compat.textures || {}));
    const entry = { id: def.id, name: def.name, file, passes: def.passes.length,
      layerInputs: [...layerIds], textures: [...textureIds], scenes: {} };
    const compiled = def.passes.map(pass => {
      let error = null;
      let effect = null;
      try { effect = CK.RuntimeEffect.Make(pass.sksl, e => { error = String(e).split("\n")[0]; }); }
      catch (e) { error = String(e).split("\n")[0]; }
      return { effect, error };
    });
    entry.compileErrors = compiled.map((c, i) => c.error ? { pass: i, error: c.error } : null).filter(Boolean);
    const variants = [
      { key: "black", scene: "black" },
      { key: "sunset", scene: "sunset" },
    ];
    if (probe && layerIds.size) variants.push({ key: "sunset+layer", scene: "sunset", bindLayer: true });
    if (probe && textureIds.size) variants.push({ key: "sunset+texture", scene: "sunset", bindTexture: true });
    for (const variant of variants) {
      const scene = variant.key;
      const source = sceneImage(variant.scene);
      const buffers = new Map(); // target -> {image, scale}
      let result = null, error = null;
      const values = paramValues(def);
      for (const [passIndex, pass] of def.passes.entries()) {
        const scale = pass.scale ?? 1;
        const pw = Math.max(1, Math.round(W * scale));
        const ph = Math.max(1, Math.round(H * scale));
        const effect = compiled[passIndex].effect;
        if (!effect) { error = compiled[passIndex].error; break; }
        // uniforms
        const decls = uniformDecls(pass.sksl);
        const total = decls.reduce((a, d) => a + d.floats, 0);
        const uniforms = new Float32Array(total);
        let at = 0;
        for (const d of decls) {
          let v = values.get(d.name);
          if (!v) {
            if (d.name === "size") v = [pw, ph];
            else if (d.name === "time") v = [0];
            else if (d.name === "u_frame") v = [0];
            else if (d.name === "u_fps") v = [30];
            else if (d.name === "u_resolution") v = [pw, ph, 1 / pw, 1 / ph];
            else if (d.name === "u_region") v = [0, 0, W, H];
            else if (d.name === "u_layer") v = [W, H, 1 / W, 1 / H];
            else if (d.name.endsWith("_connected_f"))
              v = [variant.bindLayer && layerIds.has(d.name.slice(0, -"_connected_f".length)) ? 1 : 0];
            else if (d.name.endsWith("_size")) v = [pw, ph];
            else v = [0];
          }
          for (let i = 0; i < d.floats; i++) uniforms[at + i] = v[i] ?? 0;
          at += d.floats;
        }
        // children
        const children = childNames(pass.sksl).map(name => {
          const mapped = (pass.inputs || {})[name] || name;
          let image = blank, imageScale = 1;
          if (mapped === "image" || mapped === "aurea_history") image = source;
          else if (buffers.has(mapped)) { image = buffers.get(mapped).image; imageScale = buffers.get(mapped).scale; }
          else if (variant.bindLayer && layerIds.has(mapped)) image = layerProbe;
          else if (variant.bindTexture && textureIds.has(mapped)) image = textureProbe;
          // SkShader local matrix maps destination (pass) coords into the
          // child's coordinate space inversely: a child rendered at
          // imageScale sampled from a pass at `scale` needs scale/imageScale.
          const k = scale / imageScale;
          const matrix = CK.Matrix.scaled(k, k);
          return image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
            CK.FilterMode.Linear, CK.MipmapMode.None, matrix);
        });
        if (uniforms.length !== effect.getUniformFloatCount()) {
          error = `uniform float count ${uniforms.length} != ${effect.getUniformFloatCount()}`;
          children.forEach(c => c.delete()); break;
        }
        const shader = effect.makeShaderWithChildren(uniforms, children);
        const surface = CK.MakeSurface(pw, ph);
        const paint = new CK.Paint();
        paint.setShader(shader);
        surface.getCanvas().drawRect(CK.XYWHRect(0, 0, pw, ph), paint);
        const image = surface.makeImageSnapshot();
        paint.delete(); shader.delete(); surface.delete();
        children.forEach(c => c.delete());
        if (pass.target) buffers.set(pass.target, { image, scale });
        else result = { image, scale };
      }
      if (error || !result) {
        entry.scenes[scene] = { ok: false, error: error || "no final pass" };
      } else {
        // Upscale final to W x H and measure.
        const surface = CK.MakeSurface(W, H);
        const paint = new CK.Paint();
        paint.setShader(result.image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
          CK.FilterMode.Linear, CK.MipmapMode.None,
          CK.Matrix.scaled(1 / result.scale, 1 / result.scale)));
        surface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
        const img = surface.makeImageSnapshot();
        const pixels = img.readPixels(0, 0, {
          width: W, height: H, colorType: CK.ColorType.RGBA_8888,
          alphaType: CK.AlphaType.Premul, colorSpace: CK.ColorSpace.SRGB,
        });
        // readPixels scale varies with surface colour type (normalized
        // floats vs bytes); detect and normalize to 0..1.
        let scale = 1;
        for (let i = 0; i < pixels.length; i++) if (pixels[i] > 10) { scale = 255; break; }
        let sum = 0, max = 0, nan = 0, edgeAlpha = 1, edgeLuma = 0, bright = 0;
        for (let i = 0; i < pixels.length; i += 4) {
          const lum = (pixels[i] + pixels[i + 1] + pixels[i + 2]) / (3 * scale);
          sum += lum; max = Math.max(max, lum);
          if (lum > 0.5) bright++;
          if (!Number.isFinite(lum)) nan++;
        }
        const edgeLum = i => (pixels[i] + pixels[i + 1] + pixels[i + 2]) / (3 * scale);
        for (let x = 0; x < W; x++) {
          edgeAlpha = Math.min(edgeAlpha, pixels[x * 4 + 3] / scale,
            pixels[((H - 1) * W + x) * 4 + 3] / scale);
          edgeLuma = Math.max(edgeLuma, edgeLum(x * 4), edgeLum(((H - 1) * W + x) * 4));
        }
        for (let y = 0; y < H; y++) {
          edgeAlpha = Math.min(edgeAlpha, pixels[y * W * 4 + 3] / scale,
            pixels[(y * W + W - 1) * 4 + 3] / scale);
          edgeLuma = Math.max(edgeLuma, edgeLum(y * W * 4), edgeLum((y * W + W - 1) * 4));
        }
        entry.scenes[scene] = {
          ok: true, meanLuma: +(sum / (W * H)).toFixed(6),
          maxLuma: +max.toFixed(4), edgeAlphaMin: +edgeAlpha.toFixed(4),
          edgeLumaMax: +edgeLuma.toFixed(4),
          brightFrac: +(bright / (W * H)).toFixed(6), nan,
        };
        if (pngDir && (scene === "black" || scene === "sunset")) {
          const bytes = img.encodeToBytes(CK.ImageFormat.PNG);
          if (bytes) fs.writeFileSync(path.join(pngDir, `${def.id}.${scene}.png`), bytes);
        }
        paint.delete(); img.delete(); surface.delete();
      }
      for (const b of buffers.values()) b.image.delete();
      if (result) result.image.delete();
      source.delete();
    }
    compiled.forEach(c => c.effect && c.effect.delete());
    report.effects.push(entry);
    console.log(entry.id, JSON.stringify(entry.scenes));
  }
  blank.delete(); layerProbe.delete(); textureProbe.delete();
  const failed = report.effects.filter(e =>
    Object.values(e.scenes).some(s => !s.ok || s.nan > 0));
  report.summary = { effects: report.effects.length, failed: failed.length };
  if (out) fs.writeFileSync(out, JSON.stringify(report, null, 2) + "\n");
  console.log(`host graph: ${report.effects.length - failed.length}/${report.effects.length} effects ok`);
  process.exit(failed.length ? 1 : 0);
}
main();
