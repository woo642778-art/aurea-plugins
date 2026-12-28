// test_dom.mjs — Node test harness for ae_dom.js + scriptui.js + samples.
// Run: node test_dom.mjs   (exit code 0 = all checks passed)
//
// Each sample runs in a fresh vm context with only ae_dom.js + scriptui.js
// loaded, mirroring how the QuickJS host will evaluate .jsx scripts.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = dirname(fileURLToPath(import.meta.url));
const aeDomCode = readFileSync(join(here, 'ae_dom.js'), 'utf8');
const scriptUiCode = readFileSync(join(here, 'scriptui.js'), 'utf8');

let checks = 0;
function ok(cond, msg) { checks += 1; assert.ok(cond, msg); }
function eq(actual, expected, msg) { checks += 1; assert.equal(actual, expected, msg); }
function deepEq(actual, expected, msg) {
  checks += 1;
  // Values created inside the vm context have foreign prototypes; compare
  // structurally via JSON instead of assert.deepStrictEqual.
  assert.equal(JSON.stringify(actual), JSON.stringify(expected), msg);
}
function throws(fn, pattern, msg) {
  checks += 1;
  assert.throws(fn, pattern, msg);
}

// Fresh ExtendScript-like global scope. extraGlobals lets a test inject
// host hooks (__aeHostCall / __aeConfirmResponse).
function makeContext(extraGlobals = {}) {
  const sandbox = { console, ...extraGlobals };
  sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);
  vm.runInContext(aeDomCode, ctx, { filename: 'ae_dom.js' });
  vm.runInContext(scriptUiCode, ctx, { filename: 'scriptui.js' });
  return sandbox;
}

function runSample(ctx, file) {
  const code = readFileSync(join(here, 'samples', file), 'utf8');
  vm.runInContext(code, ctx, { filename: file });
}

function logTypes(ctx) {
  return ctx.app.changeLog.map((e) => e.type);
}

/* ------------------------------------------------ sample 01: comp/keyframes */
{
  const ctx = makeContext();
  runSample(ctx, '01_comp_layer_keyframes.jsx');
  const { app } = ctx;

  eq(app.project.numItems, 1, '01: one project item');
  const comp = app.project.item(1);
  eq(comp.name, 'Sample01_Comp', '01: comp name');
  eq(comp.width, 1920, '01: comp width');
  eq(comp.height, 1080, '01: comp height');
  eq(comp.duration, 5, '01: comp duration');
  eq(comp.frameRate, 30, '01: comp frameRate');
  eq(app.project.activeItem, comp, '01: activeItem is the comp');
  eq(comp.numLayers, 3, '01: three layers');
  // AE stacking: last added layer is on top (index 1).
  eq(comp.layers.layer(1).name, 'Controller', '01: null on top');
  eq(comp.layers.layer('Background').index, 3, '01: background at bottom');

  const box = comp.layers.layer('Box');
  const position = box.property('Transform').property('Position');
  eq(position.numKeys, 2, '01: position keyframes');
  eq(position.keyTime(1), 0, '01: first key time (1-based)');
  eq(position.keyTime(2), 1, '01: second key time');
  deepEq(position.keyValue(2), [960, 540], '01: second key value');
  deepEq(position.valueAtTime(0.5), [580, 540], '01: interpolated midpoint');
  eq(box.opacity.valueAtTime(0.25), 50, '01: opacity interpolation');
  eq(box.parent.name, 'Controller', '01: parent set');
  eq(position.parentProperty.name, 'Transform', '01: parentProperty');
  ok(logTypes(ctx).includes('undo.begin'), '01: undo group logged');
  ok(logTypes(ctx).includes('undo.end'), '01: undo end logged');
  ok(app.__output.some((l) => l.includes('Sample01 done')), '01: writeLn recorded');
}

/* --------------------------------------------------- sample 02: effects */
{
  const ctx = makeContext();
  runSample(ctx, '02_effect_params.jsx');
  const comp = ctx.app.project.item('Sample02_Comp');
  const layer = comp.layers.layer('Glow Source');

  eq(layer.effects.numProperties, 2, '02: two effects');
  const blur = layer.effect('Soft Blur');
  eq(blur.matchName, 'ADBE Gaussian Blur 2', '02: matchName preserved');
  eq(blur.property('Blurriness').value, 25, '02: blur param by name');
  eq(blur.property('ADBE Gaussian Blur 2-0002').value, 1, '02: param by matchName');

  const glow = layer.effects.property(2);
  eq(glow.matchName, 'ADBE Glow', '02: glow matchName');
  eq(glow.property('Glow Radius').numKeys, 2, '02: keyframed effect param');
  eq(glow.property('Glow Radius').valueAtTime(1), 45, '02: param interpolation');

  const effectAdds = ctx.app.changeLog.filter((e) => e.type === 'effect.add');
  eq(effectAdds.length, 2, '02: effect.add logged twice');
  deepEq(effectAdds.map((e) => e.matchName),
    ['ADBE Gaussian Blur 2', 'ADBE Glow'], '02: matchNames in change log');
}

/* --------------------------------------------- sample 03: text/expression */
{
  const ctx = makeContext();
  runSample(ctx, '03_text_expression.jsx');
  const comp = ctx.app.project.item(1);

  const title = comp.layers.layer('Hello AECompat');
  eq(title.kind, 'text', '03: text layer kind');
  const doc = title.text.sourceText.value;
  eq(doc.text, 'Hello AECompat', '03: sourceText text');
  eq(doc.fontSize, 96, '03: fontSize');
  deepEq(doc.fillColor, [1, 0.9, 0.2], '03: fillColor');
  eq(title.property('Source Text'), title.text.sourceText, '03: property search');
  eq(title.position.expression, 'wiggle(2, 30)', '03: position expression');
  ok(title.opacity.expression.includes('linear(time'), '03: opacity expression');
  ok(title.opacity.expressionEnabled, '03: expressionEnabled');

  const plate = comp.layers.layer('Plate');
  eq(plate.masks.numProperties, 1, '03: one mask');
  const mask = plate.mask(1);
  eq(mask.matchName, 'ADBE Mask Atom', '03: mask matchName');
  eq(mask.maskOpacity.value, 80, '03: mask opacity');
  deepEq(mask.maskFeather.value, [20, 20], '03: mask feather');
}

/* ------------------------------------------------- sample 04: ScriptUI */
{
  const ctx = makeContext();
  runSample(ctx, '04_scriptui_panel.jsx');

  eq(ctx.__aeScriptUI.windows.length, 1, '04: one window collected');
  const win = ctx.__aeScriptUI.windows[0];
  eq(win.windowType, 'palette', '04: palette window');
  eq(win.text, 'AECompat Tools', '04: window title');
  eq(win.shown, true, '04: show() recorded (host renders)');

  const tree = win.__toJSON();
  eq(tree.type, 'window', '04: tree root type');
  const flatTypes = [];
  win.__walk((c) => flatTypes.push(c.type));
  for (const t of ['statictext', 'group', 'edittext', 'dropdownlist',
    'checkbox', 'slider', 'progressbar', 'button']) {
    ok(flatTypes.includes(t), `04: tree contains ${t}`);
  }

  const preset = win.__find('HD 1080p') || null;
  eq(preset, null, '04: __find searches controls, not dropdown items');
  const button = win.__find('Create Comp');
  ok(button && typeof button.onClick === 'function', '04: button handler present');
  eq(tree.children.at(-1).hasOnClick, true, '04: tree notes handler');

  // Drive the UI like a user: rename, pick 4K, set duration, click.
  const nameInput = win.__find('My Comp');
  nameInput.__setValue('From ScriptUI');
  const dropdown = win.children.find((c) => c.type === 'dropdownlist');
  eq(dropdown.selection.text, 'HD 1080p', '04: default selection');
  dropdown.__setValue(1);
  eq(dropdown.selection.text, '4K UHD', '04: selection by index');
  const slider = win.children
    .flatMap((c) => c.children || [])
    .find((c) => c.type === 'slider');
  slider.__setValue(12);

  eq(ctx.app.project.numItems, 0, '04: no comp before click');
  button.__click();
  eq(ctx.app.project.numItems, 1, '04: click created a comp');
  const comp = ctx.app.project.item(1);
  eq(comp.name, 'From ScriptUI', '04: comp name from edittext');
  eq(comp.width, 3840, '04: comp width from dropdown');
  eq(comp.duration, 12, '04: comp duration from slider');
  eq(comp.numLayers, 1, '04: controller null added (checkbox on)');
  eq(comp.layers.layer(1).kind, 'null', '04: null layer kind');
  const progress = win.children.find((c) => c.type === 'progressbar');
  eq(progress.value, 100, '04: progressbar updated by handler');
}

/* ------------------------------------------------ sample 05: File/Folder */
{
  const ctx = makeContext();
  runSample(ctx, '05_file_folder.jsx');

  const folder = new ctx.Folder('/aecompat-samples');
  eq(folder.exists, true, '05: folder exists in memory FS');
  const files = folder.getFiles();
  eq(files.length, 1, '05: one file in folder');
  eq(files[0].name, 'report.txt', '05: file name');
  const report = new ctx.File('/aecompat-samples/report.txt');
  ok(report.exists, '05: report exists');
  report.open('r');
  eq(report.readln(), 'aecompat report', '05: first line read back');
  ok(report.read().includes('done'), '05: remainder read');
  report.close();
  eq(ctx.app.__alerts.length, 1, '05: alert recorded (confirm defaulted true)');
  ok(ctx.app.__alerts[0].includes('aecompat report'), '05: alert content');
  ok(typeof ctx.$.os === 'string' && ctx.$.os.length > 0, '05: $.os present');
}

/* ------------------------------------------------------- host bridge */
{
  const hostCalls = [];
  const ctx = makeContext({
    __aeHostCall(name, json) {
      hostCalls.push({ name, detail: JSON.parse(json) });
      return undefined;
    },
  });
  vm.runInContext(`
    var comp = app.project.items.addComp("HostComp", 640, 480, 1, 2, 24);
    var layer = comp.layers.addSolid([0, 0, 0], "S", 640, 480, 1, 2);
    var fx = layer.effects.addProperty("ADBE Gaussian Blur 2");
    fx.property("Blurriness").setValue(10);
    layer.opacity.setValueAtTime(0, 0);
  `, ctx);

  ok(hostCalls.length >= 5, 'host: mutations delegated');
  const names = hostCalls.map((c) => c.name);
  for (const n of ['project.addItem', 'layer.add', 'effect.add',
    'property.setValue', 'property.setValueAtTime']) {
    ok(names.includes(n), `host: delegated ${n}`);
  }
  const effectCall = hostCalls.find((c) => c.name === 'effect.add');
  eq(effectCall.detail.matchName, 'ADBE Gaussian Blur 2', 'host: matchName sent');
  eq(effectCall.detail.name, 'ADBE Gaussian Blur 2',
    'host: name is the original matchName (no substitute applied)');

  const fx = ctx.app.project.item(1).layers.layer(1).effects.property(1);
  eq(fx.name, 'ADBE Gaussian Blur 2', 'host: effect name is the matchName');
  eq(fx.matchName, 'ADBE Gaussian Blur 2', 'host: original matchName kept');
  eq(fx.property('Blurriness').value, 10, 'host: param accepted permissively');

  // Host failure surfaces to the script and is recorded.
  const failing = makeContext({
    __aeHostCall() { return JSON.stringify({ error: 'host refused' }); },
  });
  throws(
    () => vm.runInContext('app.project.items.addComp("X", 10, 10, 1, 1, 30);', failing),
    /host refused/, 'host: error result throws');
  ok(logTypes(failing).includes('host.error') === false,
    'host: error-result path does not double-log as host.error');
}

/* ------------------------------------------------------ policy stubs */
{
  const ctx = makeContext();
  throws(() => ctx.system.callSystem('echo hi'),
    /rejected by aecompat policy/, 'policy: callSystem rejected');
  eq(ctx.system.__rejectedCalls.length, 1, 'policy: rejection recorded');
  eq(ctx.system.__rejectedCalls[0].command, 'echo hi', 'policy: command recorded');
  ok(logTypes(ctx).includes('system.callSystem.rejected'),
    'policy: rejection in change log');

  eq(ctx.$.evalFile.__isStub, true, 'policy: $.evalFile marked as stub');
  throws(() => ctx.$.evalFile(new ctx.File('/x.jsx')),
    /\$\.evalFile is a stub/, 'policy: $.evalFile throws as stub');
  ok(logTypes(ctx).includes('$.evalFile.stub'), 'policy: evalFile stub logged');
  eq(ctx.$.fileName, '', 'policy: $.fileName present for host to set');

  eq(ctx.confirm('proceed?'), true, 'policy: confirm defaults true');
  const noCtx = makeContext({ __aeConfirmResponse: false });
  eq(noCtx.confirm('proceed?'), false, 'policy: confirm honors host response');
}

/* ---------------------------------------------- project/items/misc DOM */
{
  const ctx = makeContext();
  const { app } = ctx;

  const folder = app.project.items.addFolder('Assets');
  const footage = app.project.addItem({
    type: 'footage', name: 'clip.mov', width: 1920, height: 1080,
    duration: 8, frameRate: 25, parentFolder: folder,
  });
  eq(footage.typeName, 'Footage', 'dom: FootageItem via addItem spec');
  eq(folder.numItems, 1, 'dom: FolderItem counts children');
  eq(folder.item(1), footage, 'dom: FolderItem.item(1)');

  const imported = app.project.importFile(
    new ctx.ImportOptions(new ctx.File('/media/intro.mp4')));
  eq(imported.name, 'intro.mp4', 'dom: importFile names footage from file');
  eq(app.project.numItems, 3, 'dom: numItems');
  eq(app.project.item('Assets'), folder, 'dom: item by name');
  eq(app.project.item(99), null, 'dom: item out of range is null');

  const comp = app.project.addItem({ type: 'comp', name: 'Main', width: 800, height: 600 });
  eq(app.project.activeItem, comp, 'dom: first comp becomes active');
  const shape = comp.layers.addShape();
  const group = shape.contents.addProperty('ADBE Vector Group');
  eq(group.matchName, 'ADBE Vector Group', 'dom: shape contents addProperty');
  const camera = comp.layers.addCamera('Cam', [400, 300, -800]);
  deepEq(camera.position.value, [400, 300, -800], 'dom: camera center point');
  ok(camera.cameraOption.zoom.value > 0, 'dom: camera zoom property');
  const footageLayer = comp.layers.add(footage);
  eq(footageLayer.source, footage, 'dom: footage layer source');
  eq(comp.layers.layer('nope'), null, 'dom: unknown layer is null');
  eq(shape.property('No Such Thing'), null, 'dom: unknown property is null');

  // Property value assignment + keyframe removal + range errors.
  shape.opacity.value = 42;
  eq(shape.opacity.value, 42, 'dom: property value assignment');
  shape.rotation.setValueAtTime(0, 0);
  shape.rotation.setValueAtTime(1, 90);
  shape.rotation.removeKey(1);
  eq(shape.rotation.numKeys, 1, 'dom: removeKey');
  throws(() => shape.rotation.keyTime(5), /out of range/, 'dom: keyTime range check');

  // Undo group nesting + stray endUndoGroup tolerance.
  app.beginUndoGroup('Outer');
  app.beginUndoGroup('Inner');
  app.endUndoGroup();
  app.endUndoGroup();
  app.endUndoGroup(); // stray: recorded, not thrown
  ok(logTypes(ctx).includes('undo.end.unmatched'), 'dom: stray endUndoGroup logged');

  // Change log entries are sequenced and carry the undo group.
  const seqs = app.changeLog.map((e) => e.seq);
  ok(seqs.every((s, i) => s === i + 1), 'dom: change log seq is contiguous');
}

/* ------------------------------------------------------ ScriptUI units */
{
  const ctx = makeContext();
  const panel = new ctx.Panel('Docked Tools');
  eq(ctx.__aeScriptUI.panels.length, 1, 'ui: panel registered');
  const group = panel.add('group');
  const check = group.add('checkbox', undefined, 'Enabled');
  let clicks = 0;
  check.onClick = () => { clicks += 1; };
  check.__click();
  eq(check.value, true, 'ui: checkbox toggles before onClick');
  eq(clicks, 1, 'ui: onClick invoked');
  check.__click();
  eq(check.value, false, 'ui: checkbox toggles back');

  const slider = group.add('slider', undefined, undefined,
    { minvalue: 0, maxvalue: 10, value: 5 });
  slider.__setValue(99);
  eq(slider.value, 10, 'ui: slider clamps to maxvalue');
  const bar = group.add('progressbar', undefined, undefined,
    { minvalue: 0, maxvalue: 100, value: 0 });
  bar.__setValue(-5);
  eq(bar.value, 0, 'ui: progressbar clamps to minvalue');

  const dd = group.add('dropdownlist', undefined, ['One']);
  dd.add('item', 'Two');
  eq(dd.items.length, 2, 'ui: dropdown add("item")');
  dd.selection = 'Two';
  eq(dd.selection.index, 1, 'ui: selection by text');

  const edit = group.add('edittext', undefined, 'hello');
  let changed = null;
  edit.onChange = (e) => { changed = e.target.text; };
  edit.__setValue('world');
  eq(changed, 'world', 'ui: edittext onChange via __setValue');

  throws(() => group.add('datagrid'), /unsupported control type/,
    'ui: unknown control type rejected');
  throws(() => check.add('button'), /cannot contain/,
    'ui: leaf control cannot contain children');
  throws(() => new ctx.Window('tooltip', 'x'), /must be "dialog"/,
    'ui: invalid window type rejected');
}

console.log(`test_dom.mjs: all ${checks} checks passed`);
