// node test.js host.js     host.js holds the function run(...) of True Motion's own plugin host
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const src = fs.readFileSync(__dirname + '/main.js', 'utf8'), man = JSON.parse(fs.readFileSync(__dirname + '/plugin.json', 'utf8'));
const host = fs.readFileSync(process.argv[2], 'utf8');
const L = (id, name, start, end, keys = {}, tr = {}) => ({ id, name, type: 'shape', start, end, transform: { position: [10, 20, 0], pivot: [0, 0, 0], scale: [1, 1], rotation: [0], opacity: [1], skew: [0], ...tr }, keys: { position: [], pivot: [], scale: [], rotation: [], opacity: [], skew: [], ...keys } });
const layers = [
  L('5', 'A', 1.1, 5.3, { position: [{ time: 0, value: [0, 0, 0] }, { time: 1, value: [100, 50, 0], easing: 'cubicBezier 0.42 0.0 0.58 1.0' }, { time: 4.2, value: [0, 0, 0], easing: 'linear' }], skew: [{ time: 0, value: [3] }] }),
  L('6', 'B', 0, 2, {}, { scale: [2, 2], opacity: [0.5] }), L('7', 'E', 0, 2, { rotation: [{ time: 0, value: [0] }, { time: 1, value: [9], easing: 'elastic 1 2 3 4' }] })];
function run(cmd, selected, args = {}) {
  const c = man.commands.find(x => x.id === cmd), all = Object.fromEntries(c.params.map(p => [p.key, p.default]));
  const ctx = JSON.stringify({ width: 1080, height: 1920, fps: 30, time: 0.5, duration: 6, selected, layers });
  const box = vm.createContext({}); vm.runInContext(host.replace('//PLUGIN//', () => src), box);
  const r = JSON.parse(vm.runInContext(`JSON.stringify(run(${JSON.stringify(cmd)},${JSON.stringify(ctx)},"{}",${JSON.stringify(JSON.stringify({ ...all, ...args }))},"{}"))`, box));
  const ids = new Set(layers.map(l => l.id)), dim = { position: [3], pivot: [2, 3], scale: [2], skew: [2] };
  for (const o of r.operations) {                                              // the checks of the host's own plan()
    const l = layers.find(x => x.id === o.id), vals = (p, v) => { assert((dim[p] || [1]).includes(v.length), p + v.length); assert(v.every(Number.isFinite)); };
    if (o.op === 'addShape') { assert(o.id.startsWith('new:') && !ids.has(o.id)); ids.add(o.id); assert(o.data.start >= 0 && Math.round(o.data.end * 1000) > Math.round(o.data.start * 1000)); continue; }
    assert(ids.has(o.id));
    if (o.op === 'keys') { let was = -1; const span = l ? Math.round((l.end - l.start) * 1000) / 1000 : 99; assert(o.keys.length); for (const k of o.keys) { assert(k.time > was && k.time >= 0 && k.time <= span, k.time + ' ' + span); was = k.time; vals(o.property, k.value); } }
    if (o.op === 'transform') for (const p in o.data) vals(p, o.data[p]);
  }
  return r.operations;
}
assert.deepEqual(run('clear', '5'), [{ op: 'transform', id: '5', data: { position: [10, 20, 0], skew: [0, 0] } }]);
assert(run('hold', '5')[0].keys.every(k => k.easing === 'step 1 0'));
const st = run('stepped', '5', { frames: 3 })[0].keys;
assert.equal(st.at(-1).time, 4.2); assert(Math.abs(st.find(k => Math.abs(k.time - 0.5) < 1e-9).value[0] - 50) < 1e-4); assert(st.every((k, i) => !i || Math.abs((k.time - st[i - 1].time) / 0.1 - 1) < 1e-6));
const tk = run('take', '6', { source: 'A' }); assert.equal(tk[0].keys.at(-1).time, 2); assert(Math.abs(tk[0].keys.at(-1).value[0] - 100 * (1 - 1 / 3.2)) < 1e-9); assert.equal(tk.length, 4);
assert.deepEqual(run('take', '5', { source: 'B', position: false, rotation: false }).map(o => o.data), [{ scale: [2, 2] }, { opacity: [0.5] }]);
const w = run('words', null, { text: '하나 둘  셋\n넷' }).filter(o => o.op === 'addShape'); assert.deepEqual(w.map(o => o.data.text), ['하나', '둘', '셋', '넷']); assert(w.every((o, i) => !i || Math.abs(o.data.start - w[i - 1].data.end) < 1e-9));
for (const [c, s, a] of [['clear', '6'], ['clear', null], ['take', '5', { source: 'none' }], ['stepped', '7'], ['words', null, { text: ' ' }]]) assert.throws(() => run(c, s, a), /./, c);
console.log('all checks passed');
