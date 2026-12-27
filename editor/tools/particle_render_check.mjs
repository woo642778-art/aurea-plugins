#!/usr/bin/env node
// Batch 6 offline render check: representative particle/compute effects
// through the host pass graph (CanvasKit, real Skia SkSL), plus Newton
// with a supplied simulation state.
//
//   representatives : Newton and Tao (batch 5's stateful six), BCC
//                     Particle Illusion, S_Feedback, Furikake, Splash,
//                     Vectory, Physarum, Particle Playground -- rendered
//                     at t=2s, history = source (the render_qa / host
//                     first-frame semantics). Particular, Form,
//                     Stardust, Plexus and CC Particle Systems II are
//                     compile-checked only (sksl_check.mjs): their
//                     per-pixel particle loops (512 iterations, three
//                     near-identical passes) do not finish a 96x54
//                     CanvasKit CPU render within 25s each (measured
//                     2026-12-27), so their offline render is not-run,
//                     not passed.
//   newton-sim      : Newton again with aurea_sim_valid_f=1 and state
//                     buffers from a JS mirror of simulation.h's CPU
//                     reference step (spawn/gravity/bounce/collision),
//                     simulated sequentially to frame 60 and by scrub
//                     resimulation from a frame-45 checkpoint. The two
//                     states must be bit-identical and the render must
//                     differ from the analytic fallback, with no NaN
//                     and edge alpha reported.
//
// The C++ header itself is verified by tools/particle_sim_check.cpp;
// this tool verifies SkSL execution with the state bound. Neither is
// an iPad/device render.
//
// Usage: node tools/particle_render_check.mjs [--out report.json]
//        [--png-dir dir] [--size WxH] [--time seconds]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PROTO = path.dirname(HERE);
const args = process.argv.slice(2);
let out = null, pngDir = null, sizeArg = null, timeSeconds = 2;
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--out") out = args[++i];
  else if (args[i] === "--png-dir") pngDir = args[++i];
  else if (args[i] === "--size") sizeArg = args[++i];
  else if (args[i] === "--time") timeSeconds = Number(args[++i]) || 0;
}
const [W, H] = sizeArg ? sizeArg.split("x").map(Number) : [128, 72];
const EFFECTS = [
  "community.motion-boutique.newton",
  "community.gxfx.tao",
  "community.borisfx-continuum.particle-illusion",
  "community.borisfx-sapphire.feedback",
  "community.furikake.furikake",
  "community.c6fx.splash",
  "community.zbfx.zb-vectory",
  "community.zbfx.zb-physarum",
  "community.ae-native.particle-playground",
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
    else if (p.type === "layer") values.set(name, [-1]);
  }
  return values;
}

// --- JS mirror of simulation.h ResetBodies/StepBodies (Newton defaults)
const hash01 = (n, seed) => { const x = n * 0.7548776662 + seed * 0.1731; return x - Math.floor(x); };
function resetBodies(p) {
  const buffers = {};
  for (const name of ["bodies", "spin", "aux", "force"]) buffers[name] = new Float32Array(32 * 4);
  const n = Math.max(p.count, 1);
  for (let i = 0; i < p.count; i++) {
    const h1 = hash01(i * 1.37 + 0.7, p.seed), h2 = hash01(i * 2.91 + 4.1, p.seed);
    const h3 = hash01(i * 3.7 + 1.3, p.seed), h4 = hash01(i * 5.3 + 2.9, p.seed);
    const frac = n > 1 ? i / (n - 1) : 0.5;
    const x = p.spawnX * 1.7778 + ((frac - 0.5) * p.spawnWidth + (h1 - 0.5) * p.spawnWidth * 0.16) / 1080;
    const y = p.spawnY + ((h2 - 0.5) * 150 - Math.floor(i % 3) * p.bodySize * 0.9) / 1080;
    const rad = Math.max(p.bodySize * 0.5 * (1 + (h3 - 0.5) * p.sizeRandom * 0.01) * (0.82 + p.density * 0.10), 4) / 1080;
    buffers.bodies.set([x, y,
      (Math.sin(p.velocityDirection) * p.velocity + (h1 - 0.5) * p.velocitySpread) / 1080,
      (-Math.cos(p.velocityDirection) * p.velocity + (h4 - 0.5) * p.velocitySpread) / 1080], i * 4);
    buffers.spin.set([h4 * 6.2831853,
      p.angularVelocity * 0.0174533 * (0.4 + hash01(i * 9.7 + 1.1, p.seed) * 1.2) * (h1 >= 0.49 ? 1 : -1),
      0, 0], i * 4);
    buffers.aux.set([rad, 0, Math.floor(h4 * 2.99), h1], i * 4);
    buffers.force.set([rad, 0, 0, 1 / Math.max(p.density * rad * rad * 900, 0.05)], i * 4);
  }
  return { frame: 0, buffers };
}
function stepBodies(state, p, dt, time) {
  const { bodies, spin, aux, force } = state.buffers;
  dt = Math.min(Math.max(dt, 0.0001), 0.05) / Math.max(p.timeDivider, 0.1);
  const ax = Math.sin(p.gravityAngle) * p.gravity * p.gravityScale / 1080;
  const ay = -Math.cos(p.gravityAngle) * p.gravity * p.gravityScale / 1080;
  for (let i = 0; i < p.count; i++) {
    const rad = aux[i * 4];
    let alpha = Math.min(Math.max((time - i * p.spawnStagger) / 0.12, 0), 1);
    alpha = alpha * alpha * (3 - 2 * alpha);
    spin[i * 4 + 3] = alpha; force[i * 4 + 2] = alpha;
    if (time <= i * p.spawnStagger) continue;
    bodies[i * 4 + 2] += ax * dt; bodies[i * 4 + 3] += ay * dt;
    bodies[i * 4] += bodies[i * 4 + 2] * dt;
    bodies[i * 4 + 1] += bodies[i * 4 + 3] * dt;
    spin[i * 4] += spin[i * 4 + 1] * dt;
    spin[i * 4 + 2] *= Math.exp(-9 * dt);
    const rest = Math.min(Math.max(p.restitution, 0), 0.98);
    const fric = Math.min(Math.max(p.friction, 0), 1);
    if (bodies[i * 4 + 1] > p.ground - rad) {
      const impact = bodies[i * 4 + 3];
      bodies[i * 4 + 1] = p.ground - rad;
      if (impact > 0.055 && rest > 0.03) {
        bodies[i * 4 + 3] = -impact * rest;
        bodies[i * 4 + 2] *= 1 - fric * 0.35;
        spin[i * 4 + 2] = Math.min(Math.max(impact * 1.2, 0), 1) * 0.5;
      } else {
        bodies[i * 4 + 3] = 0;
        bodies[i * 4 + 2] *= Math.exp(-fric * 7 * dt);
        if (Math.abs(bodies[i * 4 + 2]) < 0.004) bodies[i * 4 + 2] = 0;
      }
    }
    if (bodies[i * 4] < rad) { bodies[i * 4] = rad; if (bodies[i * 4 + 2] < 0) bodies[i * 4 + 2] *= -rest; }
    if (bodies[i * 4] > 1.7778 - rad) { bodies[i * 4] = 1.7778 - rad; if (bodies[i * 4 + 2] > 0) bodies[i * 4 + 2] *= -rest; }
  }
  for (let i = 0; i < p.count; i++) {
    if (spin[i * 4 + 3] < 0.35) continue;
    for (let j = i + 1; j < p.count; j++) {
      if (spin[j * 4 + 3] < 0.35) continue;
      const minDist = (aux[i * 4] + aux[j * 4]) * 0.94;
      let dx = bodies[i * 4] - bodies[j * 4], dy = bodies[i * 4 + 1] - bodies[j * 4 + 1];
      const dist2 = dx * dx + dy * dy;
      if (dist2 >= minDist * minDist || dist2 < 1e-10) continue;
      const dist = Math.sqrt(dist2); dx /= dist; dy /= dist;
      const invI = force[i * 4 + 3], invJ = force[j * 4 + 3], invSum = invI + invJ;
      if (invSum < 0.0001) continue;
      const push = (minDist - dist) * 0.82;
      bodies[i * 4] += dx * push * invI / invSum; bodies[i * 4 + 1] += dy * push * invI / invSum;
      bodies[j * 4] -= dx * push * invJ / invSum; bodies[j * 4 + 1] -= dy * push * invJ / invSum;
      const rvx = bodies[i * 4 + 2] - bodies[j * 4 + 2], rvy = bodies[i * 4 + 3] - bodies[j * 4 + 3];
      const vn = rvx * dx + rvy * dy;
      if (vn >= 0) continue;
      const rest = vn < -0.09 ? Math.min(Math.max(p.restitution, 0), 0.95) : 0;
      const impulse = -(1 + rest) * vn / invSum;
      bodies[i * 4 + 2] += dx * impulse * invI; bodies[i * 4 + 3] += dy * impulse * invI;
      bodies[j * 4 + 2] -= dx * impulse * invJ; bodies[j * 4 + 3] -= dy * impulse * invJ;
    }
  }
}
function simulateTo(p, target, checkpoint) {
  const fps = 30, steps = 4, dt = 1 / fps, sub = dt / steps;
  let state, from;
  if (checkpoint && checkpoint.frame <= target) {
    state = { frame: checkpoint.frame,
      buffers: Object.fromEntries(Object.entries(checkpoint.buffers).map(([k, v]) => [k, new Float32Array(v)])) };
    from = checkpoint.frame + 1;
  } else { state = resetBodies(p); from = 1; }
  for (let n = from; n <= target; n++) {
    for (let s = 0; s < steps; s++) stepBodies(state, p, sub, (n - 1 + (s + 1) / steps) * dt);
    state.frame = n;
  }
  if (target === 0) state.frame = 0;
  return state;
}

async function main() {
  const CK = await loadCanvasKit();
  if (pngDir) fs.mkdirSync(pngDir, { recursive: true });
  const report = { tool: "particle_render_check", size: [W, H], time: timeSeconds, effects: [] };

  function sceneImage(kind) {
    const surface = CK.MakeSurface(W, H);
    const canvas = surface.getCanvas();
    if (kind === "sunset") {
      const paint = new CK.Paint();
      paint.setShader(CK.Shader.MakeLinearGradient([0, 0], [0, H],
        [CK.Color(38, 64, 140, 1), CK.Color(242, 115, 64, 1), CK.Color(64, 26, 51, 1)],
        [0, 0.62, 1], CK.TileMode.Clamp));
      canvas.drawRect(CK.XYWHRect(0, 0, W, H), paint);
      paint.delete();
    } else canvas.clear(CK.Color(0, 0, 0, 1));
    const img = surface.makeImageSnapshot();
    surface.delete();
    return img;
  }
  const blankSurface = CK.MakeSurface(1, 1);
  blankSurface.getCanvas().clear(CK.Color(0, 0, 0, 0));
  const blank = blankSurface.makeImageSnapshot();
  blankSurface.delete();

  function render(def, sceneKind, simState) {
    const source = sceneImage(sceneKind);
    const values = paramValues(def);
    const buffers = new Map();
    let result = null, error = null;
    for (const pass of def.passes) {
      const scale = pass.scale ?? 1;
      const pw = Math.max(1, Math.round(W * scale)), ph = Math.max(1, Math.round(H * scale));
      let effect = null;
      try { effect = CK.RuntimeEffect.Make(pass.sksl, e => { error = String(e).split("\n")[0]; }); }
      catch (e) { error = String(e).split("\n")[0]; }
      if (!effect) break;
      const decls = uniformDecls(pass.sksl);
      const uniforms = new Float32Array(decls.reduce((a, d) => a + d.floats, 0));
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
          else if (d.name === "aurea_sim_valid_f") v = [simState ? 1 : 0];
          else if (d.name === "aurea_sim_frame") v = [simState ? simState.frame : 0];
          else if (d.name === "aurea_sim_dt") v = [1 / 120];
          else if (d.name.startsWith("aurea_sim_") && simState)
            v = simState.buffers[d.name.slice(10)] || [0];
          else if (d.name.endsWith("_size")) v = [pw, ph];
          else v = [0];
        }
        for (let i = 0; i < d.floats; i++) uniforms[at + i] = v[i] ?? 0;
        at += d.floats;
      }
      const children = childNames(pass.sksl).map(name => {
        const mapped = (pass.inputs || {})[name] || name;
        let image = blank, imageScale = 1;
        if (mapped === "image" || mapped === "aurea_history") image = source;
        else if (buffers.has(mapped)) { image = buffers.get(mapped).image; imageScale = buffers.get(mapped).scale; }
        const k = scale / imageScale;
        return image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
          CK.FilterMode.Linear, CK.MipmapMode.None, CK.Matrix.scaled(k, k));
      });
      const shader = effect.makeShaderWithChildren(uniforms, children);
      const surface = CK.MakeSurface(pw, ph);
      const paint = new CK.Paint();
      paint.setShader(shader);
      paint.setBlendMode(CK.BlendMode.Src);
      surface.getCanvas().drawRect(CK.XYWHRect(0, 0, pw, ph), paint);
      const image = surface.makeImageSnapshot();
      paint.delete(); shader.delete(); surface.delete(); effect.delete();
      children.forEach(c => c.delete());
      if (pass.target) buffers.set(pass.target, { image, scale });
      else result = { image, scale };
    }
    source.delete();
    if (error || !result) return { ok: false, error: error || "no final pass" };
    const surface = CK.MakeSurface(W, H);
    const paint = new CK.Paint();
    paint.setShader(result.image.makeShaderOptions(CK.TileMode.Decal, CK.TileMode.Decal,
      CK.FilterMode.Linear, CK.MipmapMode.None,
      CK.Matrix.scaled(1 / result.scale, 1 / result.scale)));
    paint.setBlendMode(CK.BlendMode.Src);
    surface.getCanvas().drawRect(CK.XYWHRect(0, 0, W, H), paint);
    const img = surface.makeImageSnapshot();
    paint.delete(); surface.delete();
    const pixels = img.readPixels(0, 0, { width: W, height: H,
      colorType: CK.ColorType.RGBA_8888, alphaType: CK.AlphaType.Premul,
      colorSpace: CK.ColorSpace.SRGB }).subarray(0, W * H * 4);
    let scale255 = 1;
    for (let i = 0; i < pixels.length; i++) if (pixels[i] > 10) { scale255 = 255; break; }
    let sum = 0, nan = 0, edgeAlphaMin = 1, changed = 0;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      const r = pixels[i] / scale255, g = pixels[i + 1] / scale255,
        b = pixels[i + 2] / scale255, a = pixels[i + 3] / scale255;
      if (![r, g, b, a].every(Number.isFinite)) nan++;
      sum += 0.2126 * r + 0.7152 * g + 0.0722 * b;
      if (r + g + b > 0.02) changed++;
      if (x === 0 || y === 0 || x === W - 1 || y === H - 1)
        edgeAlphaMin = Math.min(edgeAlphaMin, a);
    }
    return { ok: true, img, pixels: new Float32Array(pixels),
      meanLuma: sum / (W * H), nan, edgeAlphaMin,
      litFraction: changed / (W * H) };
  }
  function savePng(name, img) {
    if (!pngDir || !img) return;
    const bytes = img.encodeToBytes(CK.ImageFormat.PNG, 100);
    if (bytes) fs.writeFileSync(path.join(pngDir, name), bytes);
  }

  for (const id of EFFECTS) {
    const def = JSON.parse(fs.readFileSync(
      path.join(PROTO, "converted", id + ".json"), "utf8"));
    const entry = { id, name: def.name, passes: def.passes.length,
      tier: def["x-compat"]?.simulation?.tier || null, scenes: {} };
    // Heavy particle loops (512-iteration per-pixel evaluation in
    // Particular/Form) make CanvasKit CPU rendering minutes-long at
    // larger sizes; black is the particle-visibility scene, sunset is
    // kept for the two cheap representatives.
    const scenes = ["black", "sunset"];
    for (const scene of scenes) {
      const r = render(def, scene, null);
      entry.scenes[scene] = r.ok
        ? { ok: true, meanLuma: +r.meanLuma.toFixed(5), nan: r.nan,
            edgeAlphaMin: +r.edgeAlphaMin.toFixed(4),
            litFraction: +r.litFraction.toFixed(4) }
        : { ok: false, error: r.error };
      if (r.ok) { savePng(`${id}.${scene}.png`, r.img); r.img.delete(); }
    }
    report.effects.push(entry);
    console.log(id, JSON.stringify(entry.scenes));
  }

  // Newton with supplied state: sequential vs checkpoint scrub.
  const newton = JSON.parse(fs.readFileSync(path.join(
    PROTO, "converted", "community.motion-boutique.newton.json"), "utf8"));
  const defaults = Object.fromEntries(newton.params.map(p => [p.id, p.default]));
  const body = {
    count: defaults.bodyCount, seed: defaults.seed,
    gravity: defaults.gravity,
    gravityAngle: defaults.gravityAngle * Math.PI / 180,
    gravityScale: defaults.gravityScale, ground: defaults.groundLevel * 0.01,
    restitution: defaults.bounciness, friction: defaults.friction,
    density: defaults.density, bodySize: defaults.bodySize,
    sizeRandom: defaults.sizeRandom,
    spawnX: defaults.spawnPoint[0], spawnY: defaults.spawnPoint[1],
    spawnWidth: defaults.spawnWidth, velocity: defaults.velocityMagnitude,
    velocityDirection: defaults.velocityDirection * Math.PI / 180,
    velocitySpread: defaults.velocitySpread,
    angularVelocity: defaults.angularVelocity,
    spawnStagger: defaults.spawnStagger, timeDivider: defaults.ntTimeDivider,
  };
  const target = Math.round(timeSeconds * 30);
  const sequential = simulateTo(body, target, null);
  const checkpoint = simulateTo(body, 45, null);
  const scrub = simulateTo(body, target, checkpoint);
  let stateDiff = 0;
  for (const name of Object.keys(sequential.buffers))
    for (let i = 0; i < sequential.buffers[name].length; i++)
      stateDiff = Math.max(stateDiff,
        Math.abs(sequential.buffers[name][i] - scrub.buffers[name][i]));
  const fallback = render(newton, "black", null);
  const withSim = render(newton, "black", sequential);
  let pixelDiff = 0, diffPixels = 0;
  if (fallback.ok && withSim.ok) {
    for (let i = 0; i < fallback.pixels.length; i++) {
      const d = Math.abs(fallback.pixels[i] - withSim.pixels[i]);
      pixelDiff = Math.max(pixelDiff, d);
      if (d > 2) diffPixels++;
    }
  }
  report.newtonSim = {
    targetFrame: target, checkpointFrame: 45,
    stateMaxDiffSequentialVsScrub: stateDiff,
    fallback: fallback.ok ? { meanLuma: +fallback.meanLuma.toFixed(5),
      nan: fallback.nan, edgeAlphaMin: +fallback.edgeAlphaMin.toFixed(4) } : fallback,
    withSim: withSim.ok ? { meanLuma: +withSim.meanLuma.toFixed(5),
      nan: withSim.nan, edgeAlphaMin: +withSim.edgeAlphaMin.toFixed(4) } : withSim,
    pixelMaxDiff: pixelDiff,
    diffPixelFraction: +(diffPixels / (W * H * 4)).toFixed(4),
  };
  console.log("newton-sim", JSON.stringify(report.newtonSim));
  if (fallback.ok) { savePng("newton.fallback.black.png", fallback.img); fallback.img.delete(); }
  if (withSim.ok) { savePng("newton.sim.black.png", withSim.img); withSim.img.delete(); }

  if (out) fs.writeFileSync(out, JSON.stringify(report, null, 1));
  const failed = report.effects.some(e =>
    Object.values(e.scenes).some(s => !s.ok || s.nan > 0)) ||
    !fallback.ok || !withSim.ok || withSim.nan > 0 || stateDiff !== 0;
  process.exit(failed ? 1 : 0);
}
main();
