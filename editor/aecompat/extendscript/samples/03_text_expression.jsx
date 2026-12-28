// 03_text_expression.jsx — text layer, TextDocument, expressions, mask.

app.beginUndoGroup("Sample 03: Text + Expression");

var comp = app.project.items.addComp("Sample03_Comp", 1920, 1080, 1, 6, 30);

var title = comp.layers.addText("Hello AECompat");
var doc = title.text.sourceText.value;
doc.fontSize = 96;
doc.fillColor = [1, 0.9, 0.2];
doc.justification = "center";
title.text.sourceText.setValue(doc);

// Wiggle the title, fade it with a loopOut-style expression string.
// Expressions are stored verbatim by aecompat; evaluation is the host's job.
title.position.expression = "wiggle(2, 30)";
title.opacity.expression =
    "linear(time, inPoint, inPoint + 1, 0, 100)";

var plate = comp.layers.addSolid([0, 0, 0], "Plate", 1600, 300, 1, 6);
var mask = plate.masks.addProperty("ADBE Mask Atom");
mask.maskMode = "add";
mask.maskOpacity.setValue(80);
mask.maskFeather.setValue([20, 20]);

app.endUndoGroup();
writeLn("Sample03 done: text=" + title.text.sourceText.value.text);
