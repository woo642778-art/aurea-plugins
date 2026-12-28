// Node tests for csinterface.js -- run: node test_cep.mjs
import assert from 'node:assert/strict';
import pkg from './csinterface.js';

const { CSInterface, CSEvent, SystemPath, EVAL_ERROR, THEME_EVENT } = pkg;

const cs = new CSInterface({ projectName: 'My Movie.aep' });
const evalScript = (script) =>
  new Promise((resolve) => cs.evalScript(script, resolve));

// --- evalScript against the mini ExtendScript evaluator -----------------
// (ae_dom.js from slice B is used instead when present; either way these
// scripts must run and return CEP-style strings.)
assert.equal(await evalScript('app.project.name'), 'My Movie.aep');
assert.equal(await evalScript('app.project.numItems'), '0');

const compJson = await evalScript(
  "app.project.items.addComp('Main', 1920, 1080, 1, 10, 30)");
const comp = JSON.parse(compJson);
assert.equal(comp.name, 'Main');
assert.equal(comp.width, 1920);
assert.equal(comp.height, 1080);
assert.equal(comp.frameRate, 30);

assert.equal(await evalScript('app.project.numItems'), '1');
assert.equal(await evalScript('app.project.item(1).name'), 'Main');
assert.equal(await evalScript('app.project.activeItem.name'), 'Main');
assert.equal(
  await evalScript("app.project.activeItem.layers.addText('Hello').name"),
  'Hello');
assert.equal(await evalScript('app.project.activeItem.numLayers'), '1');
assert.equal(await evalScript('1 + 2'), '3');
assert.ok((await evalScript('app.version')).startsWith('24.0.0'));

// Statement scripts run too (value is undefined, as documented).
assert.equal(
  await evalScript("var c = app.project.items.addComp('Second', 640, 480, 1, 5, 24);"),
  'undefined');
assert.equal(await evalScript('app.project.numItems'), '2');

// Errors follow Adobe's convention, with detail on lastEvalError.
assert.equal(await evalScript('app.project.noSuchThing.deep'), EVAL_ERROR);
assert.match(cs.lastEvalError, /noSuchThing|undefined/);
assert.equal(await evalScript('app.project.name'), 'My Movie.aep');
assert.equal(cs.lastEvalError, null);

// ae_dom.js load outcome is always recorded, never silent.
assert.equal(typeof cs.aeDomStatus.loaded, 'boolean');
if (!cs.aeDomStatus.loaded) assert.ok(cs.aeDomStatus.error.length > 0);

// requireAeDom turns a missing ae_dom.js into an explicit error
// (only assertable while slice B's file is absent).
const strict = new CSInterface({ requireAeDom: true });
const strictResult = await new Promise((r) => strict.evalScript('1', r));
if (!strict.aeDomStatus.loaded) {
  assert.equal(strictResult, EVAL_ERROR);
  assert.match(strict.lastEvalError, /ae_dom\.js/);
} else {
  assert.equal(strictResult, '1');
}

// --- host bridge delegation ---------------------------------------------
globalThis.__cepHostEval = (script, callback) => callback('host:' + script);
assert.equal(await evalScript('app.project.name'), 'host:app.project.name');
delete globalThis.__cepHostEval;
assert.equal(await evalScript('app.project.name'), 'My Movie.aep');

// --- host environment / system paths ------------------------------------
const env = cs.getHostEnvironment();
assert.equal(env.appName, 'AEFT');
assert.equal(env.appVersion, '24.0.0');
assert.ok(env.skinInfo.panelBackgroundColor.color.red >= 0);
assert.ok(cs.getSystemPath(SystemPath.EXTENSION).endsWith('cep'));
assert.ok(cs.getSystemPath(SystemPath.MY_DOCUMENTS).endsWith('Documents'));
assert.equal(cs.getSystemPath('nonsense'), '');
assert.equal(cs.getExtensionID(), 'com.aurea.cep.panel');
assert.deepEqual(cs.getCurrentApiVersion(), { major: 11, minor: 0, micro: 0 });

// --- events round-trip ----------------------------------------------------
const received = [];
const listener = (event) => received.push(event);
cs.addEventListener('com.example.Ping', listener);
const ping = new CSEvent('com.example.Ping', 'APPLICATION');
ping.data = JSON.stringify({ n: 42 });
assert.equal(cs.dispatchEvent(ping), true);
assert.equal(received.length, 1);
assert.equal(JSON.parse(received[0].data).n, 42);
assert.equal(received[0].appId, 'AEFT');
assert.equal(received[0].extensionId, 'com.aurea.cep.panel');

cs.removeEventListener('com.example.Ping', listener);
assert.equal(cs.dispatchEvent(new CSEvent('com.example.Ping')), false);
assert.equal(received.length, 1);

// --- theme synchronisation hook -------------------------------------------
const themes = [];
cs.onThemeChanged((skin) => themes.push(skin));
const themeEvents = [];
cs.addEventListener(THEME_EVENT, (e) => themeEvents.push(e));
globalThis.__cepSetTheme({
  baseFontFamily: 'Adobe Clean',
  baseFontSize: 12,
  panelBackgroundColor: { type: 1, antialiasLevel: 0,
    color: { red: 240, green: 240, blue: 240, alpha: 255 } },
});
assert.equal(themes.length, 1);
assert.equal(themes[0].panelBackgroundColor.color.red, 240);
assert.equal(themeEvents.length, 1);
assert.equal(cs.getHostEnvironment().skinInfo.panelBackgroundColor.color.red, 240);

// --- extension lifecycle ---------------------------------------------------
const extensions = cs.getExtensions();
assert.equal(extensions.length, 1);
assert.equal(extensions[0].id, 'com.aurea.cep.panel');
assert.equal(cs.getExtensions(['com.aurea.cep.panel']).length, 1);
assert.equal(cs.getExtensions(['com.nope']).length, 0);
assert.equal(cs.requestOpenExtension('com.aurea.cep.panel'), true);
assert.equal(cs.requestOpenExtension('com.nope'), false);
cs.closeExtension();
assert.equal(cs.requestOpenExtension('com.aurea.cep.panel'), true);

console.log('test_cep.mjs: all assertions passed ' +
  `(ae_dom.js loaded: ${cs.aeDomStatus.loaded}` +
  (cs.aeDomStatus.loaded ? ` from ${cs.aeDomStatus.path}` : ', mini DOM fallback') + ')');
