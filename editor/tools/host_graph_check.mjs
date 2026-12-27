// Host pass-graph execution check (milestone 3, host extension).
//
// Executes converted compat effects the way the patched AbsentMotion host
// does: passes in order, fractional scale per pass, named inputs bound to
// earlier targets, layerImage/history/audio/texture externals bound
// transparent (history = source, matching render_qa semantics), compat
// host uniforms (size/time/u_resolution/u_region/u_layer/u_frame/u_fps,
// <input>_size, <input>_connected_f), angle params converted deg -> rad.
// Scene binding (3D batch, host patch 0006): aurea_scene_* camera/light/
// null uniforms are filled with the engine default camera (centred eye,
// 60 degree fov); --probe layer variants also resolve the picked slots
// (null at comp centre, light upper-right) and one scene light, so the
// follow paths actually run. aurea_depth_* stays invalid (no producer).
//
// Rendering uses CanvasKit WASM (real Skia SkSL). This verifies the graph
// semantics and SkSL execution offline; it is NOT an iPad/device render
// and does not exercise the C++ host code path.
//
// Usage: node tools/host_graph_check.mjs [effectsDir] [--out report.json]
//        [--list ids.txt] [--png-dir dir] [--probe] [--hdr]
//        [--set param=value ...] [--texture-file dirt.png]
//        [--probe-kind layer|texture|both]
// --list: one effect id (or .json filename) per line, resolved in effectsDir.
// --png-dir: write <id>.black.png / <id>.sunset.png renders there.
// --probe: extra variants with layerInputs bound to a test image
//   (<id>_connected_f=1, sunset) and package textures bound to procedural
//   noise or --texture-file (sunset and black), to measure what connecting
//   them changes at defaults. Embedded package textures (def.images) bind
//   in every variant like the host; --no-embedded forces blank for A/B.
// --hdr: linear/HDR assumption. The scene is linearized (sRGB -> linear)
//   and every pass renders into an RGBA_F16 surface, so additive flare
//   energy above 1.0 is measured instead of clipped at the 8-bit surface.
//   Reports mean/max/p99 linear luma, fraction of pixels with a channel
//   above 1/2/4, and the mean after clamp-to-1 and after sRGB encode.
//   This is an offline measurement model, NOT the host colour pipeline:
//   the patched host surface is still sRGB premultiplied (colour-space
//   matching is the host's remaining task, HOST_EXTENSION.md).
// --set: override a parameter default for this run (repeatable), e.g.
//   --set threshold=30. Booleans accept true/false/1/0.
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
let hdr = false, textureFile = null, probeKind = "both", noEmbedded = false;
let timeSeconds = 0; // --time: host time uniform (particle age etc.)
const overrides = new Map();
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--out") out = args[++i];
  else if (args[i] === "--size") sizeArg = args[++i];
  else if (args[i] === "--list") listFile = args[++i];
  else if (args[i] === "--png-dir") pngDir = args[++i];
  else if (args[i] === "--probe") probe = true;
  else if (args[i] === "--hdr") hdr = true;
  else if (args[i] === "--texture-file") textureFile = args[++i];
  else if (args[i] === "--probe-kind") probeKind = args[++i];
  else if (args[i] === "--no-embedded") noEmbedded = true;
  else if (args[i] === "--time") timeSeconds = Number(args[++i]) || 0;
  else if (args[i] === "--set") {
    const kv = args[++i], eq = kv.indexOf("=");
    overrides.set(kv.slice(0, eq), kv.slice(eq + 1));
  }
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

// Scene-binding uniform values mirroring host patch 0006
// (scene_binding.h): comp pixels, +z toward the viewer.
function sceneUniform(name, def, bindSlots) {
  const focal = Math.max(W, H) / (2 * Math.tan(Math.PI / 6)); // 60 deg
  const bindings = (def["x-compat"] || {}).sceneBindings || [];
  const slotPos = i => {
    if (!bindSlots || i >= bindings.length) return [0, 0, 0, 0];
    const accept = bindings[i].accept || [];
    const light = accept.includes("light");
    return light ? [W * 0.75, H * 0.25, 200, 1] : [W / 2, H / 2, 0, 1];
  };
  switch (name) {
    case "screen": return [0, 0, W, H];
    case "aurea_scene_camera_pos": return [W / 2, H / 2, focal];
    case "aurea_scene_camera_right": return [1, 0, 0];
    case "aurea_scene_camera_down": return [0, 1, 0];
    case "aurea_scene_camera_forward": return [0, 0, -1];
    case "aurea_scene_camera_fov": return [Math.PI / 3];
    case "aurea_scene_camera_focal": return [focal];
    case "aurea_scene_camera_valid_f": return [0];
    case "aurea_scene_light_count_f": return [bindSlots ? 1 : 0];
    case "aurea_scene_light_pos":
      return [W * 0.75, H * 0.25, 200, 2, ...Array(12).fill(0)];
    case "aurea_scene_light_dir":
      return [0, 0, -1, 1, ...Array(12).fill(0)];
    case "aurea_scene_light_color":
      return [1, 1, 1, 0, ...Array(12).fill(0)];
    case "aurea_scene_layer_pos":
      return Array.from({ length: 8 }, (_, i) => slotPos(i)).flat();
    case "aurea_scene_layer_axis0":
      return Array.from({ length: 8 }, () => [1, 0, 0]).flat();
    case "aurea_scene_layer_axis1":
      return Array.from({ length: 8 }, () => [0, 1, 0]).flat();
    case "aurea_scene_layer_axis2":
      return Array.from({ length: 8 }, () => [0, 0, 1]).flat();
    case "aurea_scene_layer_misc":
      return Array.from({ length: 8 }, (_, i) => {
        const accept = (bindings[i] || {}).accept || [];
        const kind = accept.includes("light") ? 2 : accept.includes("null") ? 1 : 5;
        return [bindSlots && i < bindings.length ? kind : 0, 0, 1, 0];
      }).flat();
    case "aurea_scene_layer_color":
      return Array.from({ length: 8 }, () => [1, 1, 1, 1]).flat();
    case "aurea_depth_near": return [1];
    case "aurea_depth_far": return [10000];
    case "aurea_depth_valid_f": return [0];
    default: return [0];
  }
}

function paramValues(def) {
  const values = new Map();
  for (const p of def.params || []) {
    const name = p.uniformName || p.id;
    let d = p.default;
    if (overrides.has(p.id)) {
      const raw = overrides.get(p.id);
      d = raw === "true" ? true : raw === "false" ? false
        : Number.isFinite(Number(raw)) ? Number(raw) : raw;
    }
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
    } else if (p.type === "layer") {
      const bindings = (def["x-compat"] || {}).sceneBindings || [];
      const found = bindings.find(b => b.param === p.id);
      values.set(name, [found ? found.slot : -1]);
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
  const report = { tool: "host_graph_check", size: [W, H], hdr,
    overrides: Object.fromEntries(overrides), textureFile, effects: [] };

  // HDR surfaces: RGBA_F16 raster-direct (MakeSurface is 8-bit only).
  // Malloc'd backing is freed per variant once its images are deleted.
  let variantMems = [];
  function makeSurface(w, h) {
    if (!hdr) return CK.MakeSurface(w, h);
    const mem = CK.Malloc(Uint8Array, w * h * 8);
    variantMems.push(mem);
    return CK.MakeRasterDirectSurface(
      { width: w, height: h, colorType: CK.ColorType.RGBA_F16,
        alphaType: CK.AlphaType.Premul, colorSpace: CK.ColorSpace.SRGB },
      mem, w * 8);
  }
  const linearizeEffect = hdr ? CK.RuntimeEffect.Make(`
    uniform shader image;
    half lin(half c) { c = max(c, half(0)); return c <= 0.04045 ? c / 12.92
      : pow((c + 0.055) / 1.055, half(2.4)); }
    half4 main(float2 xy) { half4 c = image.eval(xy);
      return half4(lin(c.r), lin(c.g), lin(c.b), c.a); }`) : null;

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
    if (!hdr) return img;
    // Linear workflow: the shader contract is linear premultiplied input,
    // so convert the sRGB scene once and hand over an F16 image.
    const linSurface = makeSurface(W, H);
    const paint = new CK.Paint();
    const shader = linearizeEffect.makeShaderWithChildren([], [
      img.makeShaderOptions(CK.TileMode.Clamp, CK.TileMode.Clamp,
        CK.FilterMode.Nearest, CK.MipmapMode.None, CK.Matrix.identity())]);
    paint.setShader(shader);
    paint.setBlendMode(CK.BlendMode.Src); // F16 backing is uninitialized
    linSurface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
    const lin = linSurface.makeImageSnapshot();
    paint.delete(); shader.delete(); linSurface.delete(); img.delete();
    return lin;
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
  // --texture-file binds the real packaged asset (e.g. the generated dirt
  // map) instead of the noise stand-in, at its native resolution.
  const textureProbe = textureFile
    ? CK.MakeImageFromEncoded(fs.readFileSync(path.resolve(textureFile)))
    : probeImage("texture");
  if (textureFile && !textureProbe) {
    console.error("could not decode --texture-file", textureFile);
    process.exit(2);
  }

  for (const file of files) {
    const def = JSON.parse(fs.readFileSync(path.join(dir, file), "utf8"));
    if (!def.passes) continue;
    const compat = def["x-compat"] || {};
    const layerIds = new Set((compat.layerInputs || []).map(l => l.id));
    const textureIds = new Set(Object.keys(compat.textures || {}));
    const embeddedImages = new Map();
    for (const [name, b64] of Object.entries(def.images || {})) {
      const img = CK.MakeImageFromEncoded(Buffer.from(b64, "base64"));
      if (img) embeddedImages.set(name, img);
    }
    const entry = { id: def.id, name: def.name, file, passes: def.passes.length,
      layerInputs: [...layerIds], textures: [...textureIds],
      embeddedTextures: [...embeddedImages.keys()],
      elementGroups: compat.elementGroups || [],
      // Batch 2 (AI): ml passes run in fallback here -- targets bind
      // transparent blank and <target>_available_f is 0, exactly the
      // host's no-backend/cache-miss semantics (patch 0004). The render
      // measured is therefore the classical-shader path.
      mlPasses: (compat.ml?.passes || []).map(p => ({
        target: p.target, model: p.model, task: p.task, fallback: "blank+available_f=0" })),
      mlStatus: compat.ml?.status || null,
      scenes: {} };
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
    if (probe && probeKind !== "texture" && layerIds.size) variants.push({ key: "sunset+layer", scene: "sunset", bindLayer: true });
    if (probe && probeKind !== "layer" && textureIds.size) variants.push({ key: "sunset+texture", scene: "sunset", bindTexture: true });
    // Texture probe also on black: dirt reveals near the source, which the
    // sunset plate can mask.
    if (probe && probeKind !== "layer" && textureIds.size) variants.push({ key: "black+texture", scene: "black", bindTexture: true });
    for (const variant of variants) {
      variantMems = [];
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
            else if (d.name === "time") v = [timeSeconds];
            else if (d.name === "u_frame") v = [timeSeconds * 30];
            else if (d.name === "u_fps") v = [30];
            else if (d.name === "u_resolution") v = [pw, ph, 1 / pw, 1 / ph];
            else if (d.name === "u_region") v = [0, 0, W, H];
            else if (d.name === "u_layer") v = [W, H, 1 / W, 1 / H];
            else if (d.name.startsWith("aurea_scene_") || d.name.startsWith("aurea_depth_") || d.name === "screen")
              v = sceneUniform(d.name, def, variant.bindLayer);
            else if (d.name.endsWith("_available_f")) v = [0]; // ml fallback
            else if (d.name.startsWith("aurea_sim_")) v = [0]; // sim fallback (batch 6)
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
          // Package textures follow the host images path: Repeat tiling
          // and a unit local matrix, with the converted shader sampling
          // normalized uv (eval(uv)). Embedded images (def.images, the
          // converter's base64 asset) bind by default like the host;
          // --probe binds --texture-file/noise instead, --no-embedded
          // forces the old transparent-blank behaviour for A/B deltas.
          const embedded = !noEmbedded && embeddedImages.get(mapped);
          // Batch 10: curve/gradient LUT children bind their embedded
          // 256x2 default LUT, clamp-to-edge, normalized coords.
          if (mapped.endsWith("_lut") && embedded) {
            return embedded.makeShaderOptions(CK.TileMode.Clamp,
              CK.TileMode.Clamp, CK.FilterMode.Linear, CK.MipmapMode.None,
              CK.Matrix.scaled(1 / embedded.width(), 1 / embedded.height()));
          }
          if (textureIds.has(mapped) && (embedded || variant.bindTexture)) {
            const image = variant.bindTexture && textureFile ? textureProbe
              : embedded || textureProbe;
            return image.makeShaderOptions(CK.TileMode.Repeat, CK.TileMode.Repeat,
              CK.FilterMode.Linear, CK.MipmapMode.None,
              CK.Matrix.scaled(1 / image.width(), 1 / image.height()));
          }
          let image = blank, imageScale = 1;
          if (mapped === "image" || mapped === "aurea_history") image = source;
          else if (buffers.has(mapped)) { image = buffers.get(mapped).image; imageScale = buffers.get(mapped).scale; }
          else if (variant.bindLayer && layerIds.has(mapped)) image = layerProbe;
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
        const surface = makeSurface(pw, ph);
        const paint = new CK.Paint();
        paint.setShader(shader);
        paint.setBlendMode(CK.BlendMode.Src); // F16 backing is uninitialized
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
        const surface = makeSurface(W, H);
        const paint = new CK.Paint();
        paint.setShader(result.image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
          CK.FilterMode.Linear, CK.MipmapMode.None,
          CK.Matrix.scaled(1 / result.scale, 1 / result.scale)));
        paint.setBlendMode(CK.BlendMode.Src);
        surface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
        const img = surface.makeImageSnapshot();
        // CanvasKit F32 readback over-allocates (4x length, zero tail);
        // slice to the real pixel count.
        const pixels = img.readPixels(0, 0, {
          width: W, height: H,
          colorType: hdr ? CK.ColorType.RGBA_F32 : CK.ColorType.RGBA_8888,
          alphaType: CK.AlphaType.Premul, colorSpace: CK.ColorSpace.SRGB,
        }).subarray(0, W * H * 4);
        // LDR readPixels scale varies (normalized floats vs bytes); HDR
        // F32 readback is already linear float, unclamped.
        let scale = 1;
        if (!hdr) for (let i = 0; i < pixels.length; i++) if (pixels[i] > 10) { scale = 255; break; }
        const linearToSrgb = c => c <= 0.0031308 ? c * 12.92
          : 1.055 * Math.pow(Math.max(c, 0), 1 / 2.4) - 0.055;
        let sum = 0, sumClamped = 0, sumSrgb = 0, max = 0, maxChannel = 0;
        let nan = 0, bright = 0, above1 = 0, above2 = 0, above4 = 0;
        let alphaMin = 1, alphaMinAt = [0, 0];
        const lumas = new Float32Array(W * H);
        for (let i = 0, px = 0; i < pixels.length; i += 4, px++) {
          const r = pixels[i] / scale, g = pixels[i + 1] / scale, b = pixels[i + 2] / scale;
          const a = pixels[i + 3] / scale;
          const lum = (r + g + b) / 3;
          lumas[px] = Number.isFinite(lum) ? lum : 0;
          if (!Number.isFinite(lum) || !Number.isFinite(a)) { nan++; continue; }
          sum += lum; max = Math.max(max, lum);
          maxChannel = Math.max(maxChannel, r, g, b);
          const cl = v => Math.min(Math.max(v, 0), 1);
          sumClamped += (cl(r) + cl(g) + cl(b)) / 3;
          sumSrgb += (linearToSrgb(cl(r)) + linearToSrgb(cl(g)) + linearToSrgb(cl(b))) / 3;
          if (lum > 0.5) bright++;
          const mc = Math.max(r, g, b);
          if (mc > 1.001) above1++;
          if (mc > 2) above2++;
          if (mc > 4) above4++;
          if (a < alphaMin) { alphaMin = a; alphaMinAt = [px % W, Math.floor(px / W)]; }
        }
        const sorted = Float32Array.from(lumas).sort();
        const p99 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.99))];
        let edgeAlpha = 1, edgeLuma = 0;
        const edgeAlphaSides = { top: 1, bottom: 1, left: 1, right: 1 };
        const edgeLum = i => (pixels[i] + pixels[i + 1] + pixels[i + 2]) / (3 * scale);
        for (let x = 0; x < W; x++) {
          edgeAlphaSides.top = Math.min(edgeAlphaSides.top, pixels[x * 4 + 3] / scale);
          edgeAlphaSides.bottom = Math.min(edgeAlphaSides.bottom, pixels[((H - 1) * W + x) * 4 + 3] / scale);
          edgeLuma = Math.max(edgeLuma, edgeLum(x * 4), edgeLum(((H - 1) * W + x) * 4));
        }
        for (let y = 0; y < H; y++) {
          edgeAlphaSides.left = Math.min(edgeAlphaSides.left, pixels[y * W * 4 + 3] / scale);
          edgeAlphaSides.right = Math.min(edgeAlphaSides.right, pixels[(y * W + W - 1) * 4 + 3] / scale);
          edgeLuma = Math.max(edgeLuma, edgeLum(y * W * 4), edgeLum((y * W + W - 1) * 4));
        }
        edgeAlpha = Math.min(...Object.values(edgeAlphaSides));
        entry.scenes[scene] = {
          ok: true, meanLuma: +(sum / (W * H)).toFixed(6),
          maxLuma: +max.toFixed(4), maxChannel: +maxChannel.toFixed(4),
          p99Luma: +p99.toFixed(4),
          meanLumaClamped: +(sumClamped / (W * H)).toFixed(6),
          meanLumaSrgb: +(sumSrgb / (W * H)).toFixed(6),
          fracAbove1: +(above1 / (W * H)).toFixed(6),
          fracAbove2: +(above2 / (W * H)).toFixed(6),
          fracAbove4: +(above4 / (W * H)).toFixed(6),
          edgeAlphaMin: +edgeAlpha.toFixed(4),
          edgeAlphaSides: Object.fromEntries(Object.entries(edgeAlphaSides)
            .map(([k, v]) => [k, +v.toFixed(4)])),
          alphaMin: +alphaMin.toFixed(4), alphaMinAt,
          edgeLumaMax: +edgeLuma.toFixed(4),
          brightFrac: +(bright / (W * H)).toFixed(6), nan,
        };
        if (pngDir && (scene === "black" || scene === "sunset"
            || scene === "black+texture" || scene === "sunset+texture")) {
          const bytes = img.encodeToBytes(CK.ImageFormat.PNG);
          if (bytes) fs.writeFileSync(path.join(pngDir, `${def.id}.${scene.replace("+", "-")}.png`), bytes);
        }
        paint.delete(); img.delete(); surface.delete();
      }
      for (const b of buffers.values()) b.image.delete();
      if (result) result.image.delete();
      source.delete();
      for (const mem of variantMems) CK.Free(mem);
      variantMems = [];
    }
    compiled.forEach(c => c.effect && c.effect.delete());
    for (const img of embeddedImages.values()) img.delete();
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
