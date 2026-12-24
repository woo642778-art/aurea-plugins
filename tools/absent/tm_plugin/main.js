/* Newly written for this build. ES5 without regular expressions, dates or eval, as the plugin host asks. */
var PROPS = ['position', 'scale', 'rotation', 'opacity', 'skew', 'pivot'];
var HOLD = 'step 1 0';

function selected(api) {
  var l = api.layer(api.project.selected);
  if (!l) throw Error('Select a layer');
  return l;
}

function sizeOf(prop) { return prop === 'position' ? 3 : prop === 'scale' || prop === 'skew' ? 2 : prop === 'pivot' ? 2 : 1; }

/* The host wants an exact number of parts for each property. */
function fit(prop, v) {
  var n = sizeOf(prop), out = v.slice();
  if (prop === 'pivot' && out.length === 3) return out;
  while (out.length < n) out.push(prop === 'scale' ? (out.length ? out[0] : 1) : 0);
  return out.slice(0, n);
}

function words(text) {
  var out = [], w = '';
  for (var i = 0; i < text.length; i++) {
    var c = text.charAt(i);
    if (c === ' ' || c === '\n' || c === '\t' || c === '\r') { if (w) out.push(w); w = ''; } else w += c;
  }
  if (w) out.push(w);
  return out;
}

function curve(t, a, b) { var q = 1 - t; return 3 * q * q * t * a + 3 * q * t * t * b + t * t * t; }

/* The easing of a key belongs to the way into that key. */
function eased(text, u) {
  var p = words(String(text || 'linear'));
  if (p[0] === 'linear') return u;
  if (p[0] === 'step' && Number(p[1]) === 1) return u >= 1 ? 1 : 0;
  if (p[0] !== 'cubicBezier' || p.length < 5) throw Error('This easing cannot be read here. Set the keyframes to linear or a Bezier curve first');
  var lo = 0, hi = 1;
  for (var i = 0; i < 24; i++) { var m = (lo + hi) / 2; if (curve(m, Number(p[1]), Number(p[3])) < u) lo = m; else hi = m; }
  return curve((lo + hi) / 2, Number(p[2]), Number(p[4]));
}

function sample(keys, t) {
  if (t <= keys[0].time) return keys[0].value.slice();
  for (var i = 1; i < keys.length; i++) {
    if (t > keys[i].time) continue;
    var a = keys[i - 1], b = keys[i], f = eased(b.easing, (t - a.time) / (b.time - a.time)), v = [];
    for (var j = 0; j < a.value.length; j++) v.push(a.value[j] + (b.value[j] - a.value[j]) * f);
    return v;
  }
  return keys[keys.length - 1].value.slice();
}

function animated(l) {
  var out = [];
  for (var i = 0; i < PROPS.length; i++) if (l.keys[PROPS[i]] && l.keys[PROPS[i]].length) out.push(PROPS[i]);
  if (!out.length) throw Error('This layer has no keyframes');
  return out;
}

exports.commands.clear = function (api) {
  var l = selected(api), props = animated(l), data = {};
  for (var i = 0; i < props.length; i++) data[props[i]] = fit(props[i], l.transform[props[i]]);
  api.setTransform(l.id, data);
  api.log('Keyframes removed: ' + props.join(', '));
};

exports.commands.hold = function (api) {
  var l = selected(api), props = animated(l);
  for (var i = 0; i < props.length; i++) {
    var keys = l.keys[props[i]], out = [];
    for (var k = 0; k < keys.length; k++) out.push({ time: keys[k].time, value: fit(props[i], keys[k].value), easing: HOLD });
    api.setKeys(l.id, props[i], out);
  }
};

exports.commands.stepped = function (api, args) {
  var l = selected(api), props = animated(l), every = Math.max(1, Math.floor(args.frames)) / api.project.fps, total = 0;
  for (var i = 0; i < props.length; i++) {
    var keys = l.keys[props[i]], out = [], from = keys[0].time, to = keys[keys.length - 1].time, last = null;
    if (keys.length < 2) continue;
    var count = Math.floor((to - from) / every + 1e-6);
    total += count;
    if (total > 3000) throw Error('Too many keyframes. Use more frames per step or a shorter layer');
    for (var n = 0; n <= count; n++) {
      var t = Math.min(from + n * every, to), v = fit(props[i], sample(keys, t)), same = last !== null;
      for (var j = 0; same && j < v.length; j++) same = Math.abs(v[j] - last[j]) < 1e-6;
      if (!same) out.push({ time: t, value: v, easing: HOLD });
      last = v;
    }
    if (to > from + count * every + 1e-6) out.push({ time: to, value: fit(props[i], keys[keys.length - 1].value), easing: HOLD });
    api.setKeys(l.id, props[i], out);
  }
};

exports.commands.take = function (api, args) {
  var l = selected(api), source = null, name = String(args.source), i, k;
  for (i = 0; i < api.project.layers.length; i++) {
    var o = api.project.layers[i];
    if (o.id !== l.id && o.name === name) { source = o; break; }
  }
  if (!source) throw Error('No other layer is called "' + name + '"');
  var on = { position: args.position, scale: args.scale, rotation: args.rotation, opacity: args.opacity }, span = Math.round((l.end - l.start) * 1000) / 1000, any = false;
  for (i = 0; i < PROPS.length; i++) {
    var p = PROPS[i], keys = source.keys[p], out = [];
    if (!on[p]) continue;
    any = true;
    if (args.keyframes && keys && keys.length) {
      for (k = 0; k < keys.length && keys[k].time <= span + 1e-6; k++)
        out.push({ time: Math.min(keys[k].time, span), value: fit(p, keys[k].value), easing: keys[k].easing || 'linear' });
      if (k > 0 && k < keys.length && out[k - 1].time < span) out.push({ time: span, value: fit(p, sample(keys, span)), easing: 'linear' });
      if (out.length) { api.setKeys(l.id, p, out); continue; }
    }
    var data = {};
    data[p] = fit(p, source.transform[p]);
    api.setTransform(l.id, data);
  }
  if (!any) throw Error('Choose at least one value');
};

exports.commands.words = function (api, args) {
  var list = words(String(args.text)), w = api.project.width, h = api.project.height, at = api.project.time;
  if (!list.length || list.length > 300) throw Error('Use 1 to 300 words');
  for (var i = 0; i < list.length; i++) {
    var start = at + i * args.seconds, end = start + args.seconds;
    var id = api.addText({ name: 'Word ' + (i + 1), text: list[i], fontSize: args.size / 4, width: w * 0.9, x: w / 2, y: h * args.y / 100, color: args.color, start: start, end: end });
    if (args.pop) {
      var d = Math.min(0.12, args.seconds / 2);
      api.setKeys(id, 'scale', [{ time: 0, value: [0.6, 0.6] }, { time: d, value: [1, 1], easing: 'cubicBezier 0.2 0.9 0.3 1.2' }]);
    }
  }
  api.log(list.length + ' words added');
};
