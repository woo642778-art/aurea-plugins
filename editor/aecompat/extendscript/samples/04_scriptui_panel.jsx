// 04_scriptui_panel.jsx — declarative ScriptUI palette.
// aecompat collects the control tree; the editor host renders it.
// The button handler is a plain function, so tests can invoke it directly
// (button.__click()) and assert the resulting project model.

var win = new Window("palette", "AECompat Tools");
win.orientation = "column";
win.alignChildren = ["fill", "top"];

var header = win.add("statictext", undefined, "Create a comp:");

var nameGroup = win.add("group");
nameGroup.orientation = "row";
nameGroup.add("statictext", undefined, "Name");
var nameInput = nameGroup.add("edittext", undefined, "My Comp");
nameInput.characters = 20;

var preset = win.add("dropdownlist", undefined, ["HD 1080p", "4K UHD", "Square"]);
preset.selection = 0;

var withNull = win.add("checkbox", undefined, "Add controller null");
withNull.value = true;

var durationGroup = win.add("group");
durationGroup.orientation = "row";
durationGroup.add("statictext", undefined, "Duration");
var durationSlider = durationGroup.add("slider", undefined, undefined,
    { minvalue: 1, maxvalue: 30, value: 5 });

var progress = win.add("progressbar", undefined, undefined,
    { minvalue: 0, maxvalue: 100, value: 0 });

var createButton = win.add("button", undefined, "Create Comp");
createButton.onClick = function () {
    var sizes = [[1920, 1080], [3840, 2160], [1080, 1080]];
    var size = sizes[preset.selection ? preset.selection.index : 0];
    app.beginUndoGroup("ScriptUI: Create Comp");
    var comp = app.project.items.addComp(
        nameInput.text, size[0], size[1], 1, durationSlider.value, 30);
    if (withNull.value) {
        comp.layers.addNull(durationSlider.value);
    }
    progress.value = 100;
    app.endUndoGroup();
    writeLn("ScriptUI created comp: " + comp.name);
};

win.center();
win.show();
