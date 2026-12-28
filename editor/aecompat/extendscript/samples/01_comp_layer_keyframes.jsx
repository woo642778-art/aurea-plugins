// 01_comp_layer_keyframes.jsx — comp creation, layers, keyframes.
// Self-written sample for the aecompat ExtendScript DOM (slice B).
// Runs in AE, QuickJS (editor host) and the Node test harness alike.

app.beginUndoGroup("Sample 01: Comp + Layers + Keyframes");

var comp = app.project.items.addComp("Sample01_Comp", 1920, 1080, 1, 5, 30);

var bg = comp.layers.addSolid([0.1, 0.1, 0.2], "Background", 1920, 1080, 1, 5);

var box = comp.layers.addSolid([1, 0.5, 0], "Box", 400, 400, 1, 5);

// Position: slide in from the left over the first second.
var position = box.property("Transform").property("Position");
position.setValueAtTime(0, [200, 540]);
position.setValueAtTime(1, [960, 540]);

// Opacity fade-in via the layer shortcut accessor.
box.opacity.setValueAtTime(0, 0);
box.opacity.setValueAtTime(0.5, 100);

// Scale pop.
box.scale.setValueAtTime(0, [50, 50]);
box.scale.setValueAtTime(1, [100, 100]);

var ctrl = comp.layers.addNull(5);
ctrl.name = "Controller";
box.parent = ctrl;

comp.openInViewer();
app.endUndoGroup();

writeLn("Sample01 done: " + comp.name + " layers=" + comp.numLayers);
