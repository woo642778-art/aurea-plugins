// 02_effect_params.jsx — add effects by matchName and set parameters.
// The matchName is recorded by aecompat for identification/reporting only
// (식별·리포트 전용, 대체 적용 없음).

app.beginUndoGroup("Sample 02: Effects");

var comp = app.project.items.addComp("Sample02_Comp", 1280, 720, 1, 4, 30);
var layer = comp.layers.addSolid([0.2, 0.6, 1], "Glow Source", 1280, 720, 1, 4);

var blur = layer.effects.addProperty("ADBE Gaussian Blur 2");
blur.name = "Soft Blur";
blur.property("Blurriness").setValue(25);
blur.property("ADBE Gaussian Blur 2-0002").setValue(1); // dimensions param

var glow = layer.property("Effects").addProperty("ADBE Glow");
glow.property("Glow Threshold").setValue(60);
glow.property("Glow Radius").setValueAtTime(0, 10);
glow.property("Glow Radius").setValueAtTime(2, 80);
glow.property("Glow Intensity").setValue(1.5);

var found = layer.effect("Soft Blur");
if (found === null) {
    throw new Error("Sample02: effect lookup by name failed");
}

app.endUndoGroup();
writeLn("Sample02 done: effects=" + layer.effects.numProperties);
