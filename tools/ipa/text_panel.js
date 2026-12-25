// Text effects of True Motion as one AUREA panel. The build script puts AM (simplex noise)
// and FX (every effect with its original animate(env, el, p)) in front of this file.
// AureaScript has no regular expressions, so a small matcher runs the patterns of the scripts.
const RX = {};
function __rx(p, f) {
  const key = f + "/" + p;
  if (!RX[key]) RX[key] = { node: parse(p), g: f.includes("g"), i: f.includes("i"), groups: GROUPS };
  return RX[key];
}
let GROUPS = 0;
const DIGIT = [[48, 57]], WORD = [[48, 57], [65, 90], [95, 95], [97, 122]], SPACE = [[9, 13], [32, 32], [160, 160], [5760, 5760], [8192, 8202], [8232, 8233], [8239, 8239], [8287, 8287], [12288, 12288], [65279, 65279]];
function not(r) {
  const out = []; let at = 0;
  for (const x of r) { if (x[0] > at) out.push([at, x[0] - 1]); at = x[1] + 1; }
  out.push([at, 1114111]);
  return out;
}
const CLASS = { d: DIGIT, w: WORD, s: SPACE, D: not(DIGIT), W: not(WORD), S: not(SPACE) };
const CTRL = { n: 10, r: 13, t: 9, f: 12, v: 11 };
function parse(p) {
  let at = 0; GROUPS = 0;
  function set() {
    const r = [], neg = p[at] === "^";
    if (neg) at++;
    function one() {
      let c = p[at++];
      if (c !== "\\") return c.codePointAt(0);
      c = p[at++];
      if (CLASS[c]) return CLASS[c];
      return CTRL[c] || c.codePointAt(0);
    }
    while (p[at] !== "]") {
      const a = one();
      if (typeof a !== "number") { for (const x of a) r.push(x); continue; }
      if (p[at] === "-" && p[at + 1] !== "]") { at++; r.push([a, one()]); } else r.push([a, a]);
    }
    at++;
    return { t: "set", r: r, neg: neg };
  }
  function atom() {
    const c = p[at++];
    if (c === "[") return set();
    if (c === ".") return { t: "set", r: [[10, 10], [13, 13]], neg: true };
    if (c === "^") return { t: "start" };
    if (c === "$") return { t: "end" };
    if (c === "(") {
      let n;
      if (p.startsWith("?:", at)) { at += 2; n = alt(); }
      else if (p.startsWith("?=", at) || p.startsWith("?!", at)) { const neg = p[at + 1] === "!"; at += 2; n = { t: "look", neg: neg, n: alt() }; }
      else { const k = ++GROUPS; n = { t: "cap", k: k, n: alt() }; }
      at++;
      return n;
    }
    if (c === "\\") {
      const e = p[at++];
      if (e === "b" || e === "B") return { t: "edge", neg: e === "B" };
      if (CLASS[e]) return { t: "set", r: CLASS[e], neg: false };
      const k = CTRL[e] || e.codePointAt(0);
      return { t: "set", r: [[k, k]], neg: false };
    }
    const k = c.codePointAt(0);
    return { t: "set", r: [[k, k]], neg: false };
  }
  function seq() {
    const out = [];
    while (at < p.length && p[at] !== "|" && p[at] !== ")") {
      let n = atom(), lo = -1, hi = 1e9;
      const q = p[at];
      if (q === "*") lo = 0; else if (q === "+") lo = 1; else if (q === "?") { lo = 0; hi = 1; }
      else if (q === "{") {
        const e = p.indexOf("}", at), ab = p.slice(at + 1, e).split(",");
        lo = parseInt(ab[0]); hi = ab.length < 2 ? lo : ab[1] === "" ? 1e9 : parseInt(ab[1]); at = e;
      }
      if (lo >= 0) { at++; const lazy = p[at] === "?"; if (lazy) at++; n = { t: "rep", n: n, lo: lo, hi: hi, lazy: lazy }; }
      out.push(n);
    }
    return { t: "seq", l: out };
  }
  function alt() {
    const l = [seq()];
    while (p[at] === "|") { at++; l.push(seq()); }
    return l.length === 1 ? l[0] : { t: "alt", l: l };
  }
  return alt();
}
function hasCode(r, c) { for (const x of r) if (c >= x[0] && c <= x[1]) return true; return false; }
function hit(n, ch, i) {
  let yes = hasCode(n.r, ch.codePointAt(0));
  if (!yes && i) yes = hasCode(n.r, ch.toLowerCase().codePointAt(0)) || hasCode(n.r, ch.toUpperCase().codePointAt(0));
  return yes !== n.neg;
}
function isWord(s, k) { return k >= 0 && k < s.length && hasCode(WORD, s.charCodeAt(k)); }
// next(at) goes on with the rest of the pattern and returns the end of the match or -1.
function step(n, s, at, cap, i, next) {
  if (n.t === "set") return at < s.length && hit(n, s[at], i) ? next(at + 1) : -1;
  if (n.t === "seq") {
    const go = function (k, p) { return k === n.l.length ? next(p) : step(n.l[k], s, p, cap, i, function (q) { return go(k + 1, q); }); };
    return go(0, at);
  }
  if (n.t === "alt") { for (const x of n.l) { const r = step(x, s, at, cap, i, next); if (r >= 0) return r; } return -1; }
  if (n.t === "cap") {
    const old = cap[n.k];
    const r = step(n.n, s, at, cap, i, function (p) { const was = cap[n.k]; cap[n.k] = [at, p]; const e = next(p); if (e < 0) cap[n.k] = was; return e; });
    if (r < 0) cap[n.k] = old;
    return r;
  }
  if (n.t === "look") return (step(n.n, s, at, cap, i, function (p) { return p; }) >= 0) !== n.neg ? next(at) : -1;
  if (n.t === "start") return at === 0 ? next(at) : -1;
  if (n.t === "end") return at === s.length ? next(at) : -1;
  if (n.t === "edge") return (isWord(s, at - 1) !== isWord(s, at)) !== n.neg ? next(at) : -1;
  // rep: single characters are counted in a loop, so long runs need no deep calls
  if (n.n.t === "set") {
    let k = at;
    const most = Math.min(s.length, at + n.hi);
    if (n.lazy) {
      while (k < at + n.lo) { if (k >= s.length || !hit(n.n, s[k], i)) return -1; k++; }
      while (true) { const r = next(k); if (r >= 0) return r; if (k >= most || !hit(n.n, s[k], i)) return -1; k++; }
    }
    while (k < most && hit(n.n, s[k], i)) k++;
    for (; k >= at + n.lo; k--) { const r = next(k); if (r >= 0) return r; }
    return -1;
  }
  const more = function (c, p) {
    if (n.lazy && c >= n.lo) { const r = next(p); if (r >= 0) return r; }
    if (c < n.hi) { const r = step(n.n, s, p, cap, i, function (q) { return q === p && c >= n.lo ? -1 : more(c + 1, q); }); if (r >= 0) return r; }
    return !n.lazy && c >= n.lo ? next(p) : -1;
  };
  return more(0, at);
}
function find(rx, s, from) {
  for (let k = from; k <= s.length; k++) {
    const cap = [], e = step(rx.node, s, k, cap, rx.i, function (p) { return p; });
    if (e >= 0) {
      const g = [];
      for (let j = 1; j <= rx.groups; j++) g.push(cap[j] ? s.slice(cap[j][0], cap[j][1]) : undefined);
      return { a: k, b: e, g: g };
    }
  }
  return null;
}
function __test(rx, s) { return find(rx, "" + s, 0) !== null; }
function __search(s, rx) { const m = find(rx, s, 0); return m ? m.a : -1; }
function __exec(rx, s) { const m = find(rx, "" + s, 0); return m ? [s.slice(m.a, m.b)].concat(m.g) : null; }
function __match(s, rx) {
  if (!rx.g) return __exec(rx, s);
  const out = [];
  for (let at = 0; at <= s.length;) { const m = find(rx, s, at); if (!m) break; out.push(s.slice(m.a, m.b)); at = m.b > m.a ? m.b : m.b + 1; }
  return out.length ? out : null;
}
function __fill(rep, m, s) {
  const all = s.slice(m.a, m.b);
  if (typeof rep === "function") return "" + rep(...[all].concat(m.g, [m.a, s]));
  let out = "";
  rep = "" + rep;
  for (let i = 0; i < rep.length; i++) {
    const n = rep[i + 1];
    if (rep[i] !== "$" || n === undefined) out += rep[i];
    else if (n === "$") { out += "$"; i++; }
    else if (n === "&") { out += all; i++; }
    else if (n >= "1" && n <= "9" && parseInt(n) <= m.g.length) { const v = m.g[parseInt(n) - 1]; out += v === undefined ? "" : v; i++; }
    else out += "$";
  }
  return out;
}
function __replace(s, rx, rep) {
  s = "" + s;
  if (typeof rx === "string") { const k = s.indexOf(rx); return k < 0 ? s : s.slice(0, k) + __fill(rep, { a: k, b: k + rx.length, g: [] }, s) + s.slice(k + rx.length); }
  let out = "", last = 0;
  for (let at = 0; at <= s.length;) {
    const m = find(rx, s, at);
    if (!m) break;
    out += s.slice(last, m.a) + __fill(rep, m, s);
    last = m.b;
    if (!rx.g) break;
    at = m.b > m.a ? m.b : m.b + 1;
  }
  return out + s.slice(last);
}
function __split(s, rx) {
  s = "" + s;
  if (rx === undefined) return [s];
  if (typeof rx === "string") return s.split(rx);
  if (s === "") return find(rx, s, 0) ? [] : [s];
  const out = [];
  let last = 0;
  for (let at = 0; at < s.length;) {
    const m = find(rx, s, at);
    if (!m || m.a >= s.length) break;
    if (m.b === m.a && m.a === last) { at = m.a + 1; if (at >= s.length) break; const z = find(rx, s, at); if (!z || z.a >= s.length) break; out.push(s.slice(last, z.a)); for (const g of z.g) out.push(g); last = z.b; at = z.b; continue; }
    out.push(s.slice(last, m.a));
    for (const g of m.g) out.push(g);
    last = m.b; at = m.b > m.a ? m.b : m.b;
  }
  out.push(s.slice(last));
  return out;
}
function __chars(...c) {
  let out = "";
  for (let i = 0; i < c.length; i++) {
    const a = c[i], b = c[i + 1];
    if (a >= 55296 && a < 56320 && b >= 56320 && b < 57344) { out += String.fromCodePoint(65536 + (a - 55296) * 1024 + b - 56320); i++; }
    else out += String.fromCodePoint(a);
  }
  return out;
}

// ---- the panel ----
let current = 0;
const LAST = {};   // layer id -> { src, out, fx } so that a second Apply starts from the first text

function shown() {
  const q = ("" + (ui.get("search") || "")).trim().toLowerCase(), out = [];
  FX.forEach(function (f, k) { if (!q || (f.name + " " + f.about).toLowerCase().includes(q)) out.push({ id: "" + k, label: f.name, detail: f.about + (f.timed ? " (animated)" : "") }); });
  return out;
}
function opened() { ui.setItems("fx", shown()); choose("" + current); }
function filter() { const l = shown(); ui.setItems("fx", l); if (l.length === 1) choose(l[0].id); }
function choose(id) {
  if (id === null || id === undefined) return;
  current = parseInt(id);
  FX.forEach(function (f, k) { f.params.forEach(function (p) { ui.setVisible(p.c, k === current); }); });
  const f = FX[current], nums = f.params.filter(function (p) { return p.t === "n"; });
  ui.setText("info", f.name + ": " + f.about + (f.timed ? "\nChanges over time: one trimmed copy of the layer is made for every change of the text." : ""));
  ["animate", "which", "from", "to"].forEach(function (x) { ui.setVisible(x, nums.length > 0); });
  if (nums.length) ui.setLabel("which", "Animated value: " + nums.map(function (p, k) { return (k + 1) + " " + p.label; }).join(", "));
  ui.setVisible("rate", f.timed || nums.length > 0);
}
// Text of effect f at composition time t for a layer that runs from a to b.
function textAt(f, src, t, a, b, fps, moving) {
  const u = b > a ? Math.min(1, Math.max(0, (t - a) / (b - a))) : 0, p = {}, prev = {};
  for (const q of f.params) {
    let v = ui.get(q.c);
    if (q.t === "c") v = q.values[v];
    prev[q.id] = v;
    if (moving && moving.id === q.id) { const w = ui.get("to") - ui.get("from"); v = ui.get("from") + w * u; prev[q.id] = v - w / Math.max(1, (b - a) * fps); }
    p[q.id] = v;
  }
  const env = { time: u, absTime: t, duration: b - a, startTime: a, inTime: 0, endTime: b, fps: fps, frame: Math.round(t * fps), prevFrameTime: Math.max(0, u - 1 / Math.max(1, (b - a) * fps)), selected: false, editMode: false };
  const el = { text: src, alpha: 1 };
  const r = f.animate(env, el, p, prev) || el;
  return "" + r.text;
}
function pieces(f, src, a, b, fps) {
  const nums = f.params.filter(function (p) { return p.t === "n"; });
  const moving = nums.length && ui.get("animate") ? nums[Math.min(nums.length, Math.max(1, Math.round(ui.get("which")))) - 1] : null;
  if (!f.timed && !moving) return [{ a: a, b: b, text: textAt(f, src, a, a, b, fps, null) }];
  const hop = Math.max(1, Math.round(fps / Math.max(1, ui.get("rate")))) / fps, n = Math.max(1, Math.ceil((b - a) / hop - 1e-6)), out = [];
  for (let k = 0; k < n; k++) {
    const t = a + k * hop, x = textAt(f, src, t, a, b, fps, moving);
    if (out.length && out[out.length - 1].text === x) out[out.length - 1].b = Math.min(b, t + hop);
    else out.push({ a: t, b: Math.min(b, t + hop), text: x });
  }
  if (moving && out.length) out[out.length - 1].b = b;
  return out;
}
function applyFx() {
  const comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a project first."); return; }
  const f = FX[current], list = comp.selectedLayers.filter(function (l) { return l.type === "text"; });
  if (!list.length) { ui.alert("Select a text layer on the timeline, then tap Apply."); return; }
  const fps = comp.frameRate || 30;
  let made = 0;
  app.beginUndoGroup("True Motion Text: " + f.name);
  for (const l of list) {
    const old = LAST[l.id], src = old && old.fx === current && old.out === l.text ? old.src : l.text, got = pieces(f, src, l.inPoint, l.outPoint, fps);
    if (got.length > 400) { app.endUndoGroup(); ui.alert(f.name + " would need " + got.length + " layers here. Lower Changes per second or trim the layer (limit 400)."); return; }
    if (got.length === 1) { l.text = got[0].text; LAST[l.id] = { src: src, out: l.text, fx: current }; made++; continue; }
    const name = l.name;
    got.forEach(function (g, k) {
      if (g.text === "") return;      // nothing to show for this stretch
      const c = l.duplicate();
      c.name = name + " [" + f.name + " " + (k + 1) + "]";
      c.text = g.text; c.inPoint = g.a; c.outPoint = g.b; made++;
      if (k % 10 === 0) ui.progress(k / got.length, f.name);
    });
    l.enabled = false;                 // the source layer stays, hidden, for another try
  }
  app.endUndoGroup();
  ui.progress(null);
  ui.toast(f.name + ": " + made + " text layer" + (made === 1 ? "" : "s"));
  return made;
}
function newText() {
  const comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a project first."); return; }
  const l = comp.layers.addText(ui.get("words") || "True Motion"), f = FX[current], got = pieces(f, l.text, l.inPoint, l.outPoint, comp.frameRate || 30);
  l.selected = true;
  if (got.length === 1) { const src = l.text; l.text = got[0].text; LAST[l.id] = { src: src, out: l.text, fx: current }; ui.toast(f.name); return; }
  ui.toast("Text layer added. Select it and tap Apply.");
}
