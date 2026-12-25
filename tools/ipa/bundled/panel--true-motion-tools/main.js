// The commands of the True Motion bundles (MIT, True Motion contributors) for AUREA:
// True Curves, True Tools, True Text, True Wiggle and the demo plugin.
const PROPS = ["position", "scale", "rotation", "opacity"];
function comp() { const c = app.project.activeItem; if (!c) throw new Error("Open a project first"); return c; }
function chosen() { const l = comp().selectedLayers; if (!l.length) throw new Error("Select a layer"); return l; }
function list(v) { return Array.isArray(v) ? v.slice() : [v]; }
function plain(v) { return v.length === 1 ? v[0] : v; }
function run(name, fn) {
  app.beginUndoGroup(name);
  try { const n = fn(); app.endUndoGroup(); ui.toast(name + (n ? ": " + n : "")); return n; }
  catch (e) { app.endUndoGroup(); ui.alert(e.message); }
}
function readKeys(prop) { const out = []; for (let k = 1; k <= prop.numKeys; k++) out.push({ time: prop.keyTime(k), value: list(prop.keyValue(k)) }); return out; }
function writeKeys(prop, keys) {
  while (prop.numKeys > 0) prop.removeKey(prop.numKeys);
  prop.setValuesAtTimes(keys.map(function (k) { return k.time; }), keys.map(function (k) { return plain(k.value); }));
  keys.forEach(function (k, n) { if (k.ease) prop.setInterpolationTypeAtKey(n + 1, k.ease); });
}
function sample(keys, t, fallback) {
  if (!keys.length) return fallback.slice();
  if (t <= keys[0].time) return keys[0].value.slice();
  for (let i = 1; i < keys.length; i++) if (t <= keys[i].time) {
    const a = keys[i - 1], b = keys[i], f = (t - a.time) / (b.time - a.time);
    return a.value.map(function (v, j) { return v + (b.value[j] - v) * f; });
  }
  return keys[keys.length - 1].value.slice();
}

// ---- True Curves ----
function cubic(t, a, b) { const q = 1 - t; return 3 * q * q * t * a + 3 * q * t * t * b + t * t * t; }
function ease(t, x1, y1, x2, y2) {
  let lo = 0, hi = 1;
  for (let i = 0; i < 16; i++) { const m = (lo + hi) / 2; if (cubic(m, x1, x2) < t) lo = m; else hi = m; }
  return cubic((lo + hi) / 2, y1, y2);
}
function bounceCurve(t) {
  const n = 7.5625, d = 2.75;
  if (t < 1 / d) return n * t * t;
  if (t < 2 / d) { t -= 1.5 / d; return n * t * t + 0.75; }
  if (t < 2.5 / d) { t -= 2.25 / d; return n * t * t + 0.9375; }
  t -= 2.625 / d;
  return n * t * t + 0.984375;
}
function bake(fn) {
  const c = comp();
  let made = 0;
  for (const l of chosen()) {
    const prop = l[PROPS[ui.get("curveProp")]], k = readKeys(prop), out = [];
    if (k.length < 2) throw new Error("This property needs at least two keys");
    for (let n = 1; n < k.length; n++) {
      const a = k[n - 1], b = k[n], count = Math.max(1, Math.ceil((b.time - a.time) * Math.min(60, c.frameRate)));
      if (out.length + count > 3000) throw new Error("Maximum 3000 baked keys");
      for (let i = 0; i < count; i++) {
        const f = fn(i / count);
        out.push({ time: a.time + (b.time - a.time) * i / count, value: a.value.map(function (v, j) { return v + (b.value[j] - v) * f; }), ease: "linear" });
      }
    }
    out.push(k[k.length - 1]);
    writeKeys(prop, out);
    made += out.length;
  }
  return made + " keys";
}
function applyBezier() { return run("Bezier", function () { return bake(function (t) { return ease(t, ui.get("x1"), ui.get("y1"), ui.get("x2"), ui.get("y2")); }); }); }
function applyBounce() { return run("Bounce", function () { return bake(bounceCurve); }); }

// ---- True Tools ----
function put(prop, v) { if (prop.numKeys) prop.setValueAtTime(comp().time, v); else prop.setValue(v); }
function center() {
  return run("Center in project", function () {
    const c = comp();
    for (const l of chosen()) { const p = list(l.position.value); p[0] = c.width / 2; p[1] = c.height / 2; put(l.position, p); }
  });
}
function mirror() { return run("Mirror X", function () { for (const l of chosen()) { const s = list(l.scale.value); s[0] = -s[0]; put(l.scale, s); } }); }
function solid() {
  return run("Full composition solid", function () {
    const c = comp(), l = c.layers.addSolid(ui.get("solidColor"), "True Solid", c.width, c.height);
    l.inPoint = c.time; l.outPoint = c.duration;
  });
}
function guide() { return run("Vertical guide", function () { const c = comp(), l = c.layers.addSolid("#00FFD5", "True Guide", 4, c.height); l.inPoint = 0; l.outPoint = c.duration; }); }
function number() {
  return run("Auto-name", function () {
    let n = storage.get("serial", 0);
    for (const l of chosen()) { n++; l.name = ui.get("prefix") + " " + n + " - " + l.name; }
    storage.set("serial", n);
  });
}

// ---- True Text ----
function letters() {
  return run("Letter animation", function () {
    const c = comp(), text = ui.get("letters"), chars = text.split(""), size = ui.get("size"), delay = ui.get("delay"), start = c.time;
    if (!chars.length || chars.length > 80) throw new Error("Use 1 to 80 characters");
    const end = Math.max(c.duration, start + chars.length * delay + 0.5), y = c.height / 2;
    chars.forEach(function (ch, j) {
      if (ch === " ") return;
      const l = c.layers.addText(ch), x = c.width / 2 + (j - (chars.length - 1) / 2) * size * 0.65, d = start + j * delay;
      l.name = "Text " + (j + 1); l.fontSize = size; l.fillColor = ui.get("textColor"); l.inPoint = start; l.outPoint = Math.min(end, c.duration);
      const o = [{ time: start, value: [0], ease: "linear" }];
      if (j * delay > 0) o.push({ time: d, value: [0], ease: "ease" });
      o.push({ time: d + 0.25, value: [100], ease: "ease" });
      writeKeys(l.opacity, o);
      writeKeys(l.position, [{ time: start, value: [x, y + ui.get("lift")], ease: "ease" }, { time: d + 0.25, value: [x, y], ease: "ease" }]);
    });
    return chars.length + " letters";
  });
}

// ---- True Wiggle ----
function hash(n, s) {
  let x = ((n | 0) ^ (s | 0)) >>> 0;
  for (let i = 0; i < 2; i++) x = times(x);
  return x / 4294967295 * 2 - 1;
}
// (x * 1664525 + 1013904223) mod 2^32, in two halves so that no digit is lost
function times(x) { const a = Math.floor(x / 65536), b = x % 65536; return ((a * 1664525 % 65536) * 65536 + b * 1664525 + 1013904223) % 4294967296; }
function noise(t, s) { const n = Math.floor(t); let f = t - n; f = f * f * (3 - 2 * f); return hash(n, s) * (1 - f) + hash(n + 1, s) * f; }
function wiggle(which, amount) {
  const c = comp();
  let made = 0;
  for (const l of chosen()) {
    const prop = l[which], span = l.outPoint - l.inPoint, count = Math.max(1, Math.ceil(span * Math.min(c.frameRate, 60))), was = readKeys(prop), now = list(prop.value), keys = [];
    if (count > 3000) throw new Error("Use a shorter layer: maximum 3000 baked keys");
    for (let i = 0; i <= count; i++) {
      const t = span * i / count, v = sample(was, l.inPoint + t, now);
      for (let j = 0; j < Math.min(v.length, 2); j++) v[j] += amount * noise(t * ui.get("frequency"), ui.get("seed") + j * 7919);
      keys.push({ time: l.inPoint + t, value: v });
    }
    writeKeys(prop, keys);
    made += keys.length;
  }
  return made + " keys";
}
function wigglePosition() { return run("Wiggle position", function () { return wiggle("position", ui.get("ampPx")); }); }
function wiggleRotation() { return run("Wiggle rotation", function () { return wiggle("rotation", ui.get("ampDeg")); }); }

// ---- True Motion demo ----
function gridShapes() {
  return run("Create shape grid", function () {
    const c = comp(), count = Math.floor(ui.get("count")), cols = Math.ceil(Math.sqrt(count)), rows = Math.ceil(count / cols);
    for (let i = 0; i < count; i++) {
      const l = i % 2 ? c.layers.addShape("circle") : c.layers.addSolid("#527AF0", "", 80, 80);
      l.name = "Plugin grid " + (i + 1);
      if (i % 2) l.fillColor = "#57DEC0";
      l.position.setValue([c.width / 2 + (i % cols - (cols - 1) / 2) * 105, c.height / 2 + (Math.floor(i / cols) - (rows - 1) / 2) * 105]);
      l.inPoint = c.time; l.outPoint = Math.min(c.duration, c.time + 3);
    }
    return count + " layers";
  });
}
function hop() {
  return run("Add bounce keyframes", function () {
    for (const l of chosen()) {
      const p = list(l.position.value), up = p.slice(), a = l.inPoint, n = Math.min(1, l.outPoint - a);
      up[1] -= 120;
      writeKeys(l.position, [{ time: a, value: p, ease: "ease" }, { time: a + n / 2, value: up, ease: "ease" }, { time: a + n, value: p, ease: "ease" }]);
    }
  });
}
function tint() {
  return run("Apply Duotone effect", function () {
    for (const l of chosen()) l.addEffect("community.absentmotion.plugin-duotone").property("p_amount").setValue(ui.get("amount"));
  });
}
