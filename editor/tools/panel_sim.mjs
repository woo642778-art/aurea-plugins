// Offline panel simulation (aurea-plugins editor, batch 7, 2026-12-27).
// Runs converted panels exactly as the host does - panel_shim.js +
// main.js, panelMain(payload, am) - against a fake host that records
// ops and answers panel.* calls. This verifies the shim + scripts, not
// the Kotlin host (no local Kotlin/Android toolchain; see panel.md).
//
// Usage: node tools/panel_sim.mjs [--all-handlers] [--out results.json]
// Default: syntax-check all 446, run every onOpen, and run a
// representative set of handlers end to end.
import {readFileSync, writeFileSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";
import vm from "node:vm";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "converted-panels");
const shim = readFileSync(join(here, "panel_shim.js"), "utf8");
const index = JSON.parse(readFileSync(join(root, "index.json"), "utf8"));

function defaults(panel) {
    const values = {};
    const walk = (controls) => {
        for (const c of controls || []) {
            if (c.type === "list") values[c.id] = c.items?.[0]?.id ?? null;
            else if ("default" in c) values[c.id] = c.default;
            else if (c.type === "text") values[c.id] = "";
            else if (c.type === "label") values[c.id] = c.text || "";
            walk(c.children);
        }
    };
    for (const p of panel.panels) walk(p.controls);
    return values;
}

function layer(id, type, name, extra = {}) {
    return {
        id, kind: extra.kind || type, type, name,
        inPoint: 0, outPoint: 10, startTime: 0, hidden: false,
        locked: false, parentId: null, blendMode: "normal",
        adjustment: false, guideLayer: false, label: "", labelColor: null,
        stretch: 100, threeD: false, width: 1920, height: 1080,
        fillColor: "#3366cc", strokeColor: "#000000",
        text: extra.text || "", fontSize: 64, font: "",
        source: extra.source || null, shape: type === "shape" ? {type: "rect"} : null,
        transform: {
            position: {value: [960, 540, 0], keys: [
                {tMs: 0, v: [400, 540, 0], interp: "bezier", easeIn: null, easeOut: null},
                {tMs: 2000, v: [1520, 540, 0], interp: "bezier", easeIn: null, easeOut: null}]},
            scale: {value: [100, 100], keys: []},
            rotation: {value: 0, keys: []},
            opacity: {value: 100, keys: []},
            anchorPoint: {value: [0, 0], keys: []},
            skew: {value: [0, 0], keys: []},
            tilt: {value: [0, 0], keys: []}
        },
        props: extra.props || {},
        effects: extra.effects || [], masks: [], markers: [],
        audioLevels: type === "audio" ? [0.5, 0.5] : null
    };
}

function snapshot() {
    return {
        project: {name: "Sim Project", id: "sim"},
        comp: {name: "Sim Comp", width: 1920, height: 1080, frameRate: 30,
               duration: 10, markers: [{tMs: 1000, comment: "beat", durationMs: 0}]},
        layers: [
            layer(101, "text", "Title", {text: "Hello Panel"}),
            layer(102, "shape", "Box", {effects: [{
                id: "community.ae-native.gaussian-blur", name: "Gaussian Blur",
                enabled: true,
                params: {amount: {name: "Amount", type: "number", value: 10, keys: []}}
            }]}),
            layer(103, "video", "Clip", {kind: "shape",
                source: {name: "clip.mp4", width: 1920, height: 1080, duration: 10}}),
            layer(104, "audio", "Music", {kind: "audio",
                source: {name: "music.mp3", width: 0, height: 0, duration: 10}}),
            layer(105, "null", "Control", {kind: "nullobj"})
        ],
        selection: [101, 102],
        timeMs: 1000
    };
}

function fakeHost(record) {
    let nextId = 1000;
    const storage = new Map();
    const panel = {
        commit: (env) => {
            record.commits.push(env);
            const idMap = {};
            for (const op of env.ops) {
                if (op.tempId !== undefined) idMap[op.tempId] = nextId++;
            }
            return {idMap, selection: env.selection, timeMs: env.timeMs};
        },
        effectDef: (key) => {
            record.effectDefs.push(key);
            const id = String(key).replace(/^plugin\./, "");
            return {id, name: id.split(".").pop(),
                    params: [{id: "amount", name: "Amount", type: "number", default: 50},
                             {id: "opacity", name: "Opacity", type: "number", default: 100}]};
        },
        renderFrame: (opts) => ({id: "frame1", width: 640, height: 360,
                                 averageColor: [0.25, 0.5, 0.75, 1]}),
        framePixel: () => [0.25, 0.5, 0.75, 1],
        uiSet: (id, v) => { record.ui.push(["set", id, v]); },
        uiSetText: (id, t) => { record.ui.push(["setText", id, t]); },
        uiSetItems: (id, items) => { record.ui.push(["setItems", id, items.length]); },
        uiSetImage: (id, f) => { record.ui.push(["setImage", id, f]); },
        uiSetVisible: (id, v) => { record.ui.push(["setVisible", id, v]); },
        alert: (m) => { record.alerts.push(m); },
        toast: (m) => { record.toasts.push(m); },
        progress: () => {},
        prompt: (m, d) => d || "sim",
        confirm: () => true,
        storageGet: (k) => storage.has(k) ? storage.get(k) : null,
        storageSet: (k, v) => { storage.set(k, v); },
        storageRemove: (k) => { storage.delete(k); },
        clipboardWriteText: (t) => { record.clipboard = t; },
        clipboardReadText: () => record.clipboard || "",
        clipboardWriteImage: () => {},
        clipboardReadImage: () => null,
        filesPick: () => [{handle: "f1", name: "notes.txt", mime: "text/plain", size: 5}],
        filesReadText: () => "hello",
        filesSaveText: (name) => ({handle: "f2", name}),
        filesSaveFrame: (name) => ({handle: "f3", name}),
        filesImportMedia: () => ({layerId: 2000}),
        renderQueueAdd: (o) => ({id: "job1", status: "queued", ...o}),
        renderQueueList: () => [],
        renderQueueRemove: () => true,
        exportCodecs: () => [{id: "h264", name: "H.264"}, {id: "hevc", name: "HEVC"}],
        exportVideo: (o) => ({id: "job2", status: "queued", ...o}),
        exportFrame: () => ({handle: "f4", name: "frame.png"}),
        projectSave: () => true,
        projectInfo: () => ({name: "Sim Project"})
    };
    return {panel};
}

function wrapped(panel) {
    const map = panel.handlers.map((h) => `${JSON.stringify(h.name)}:${h.name}`).join(",");
    return shim + "\nfunction __panelScript(){\n" + panel.script.source +
        "\n;return {" + map + "};\n}\n";
}

function runHandler(panel, handler, arg) {
    const record = {commits: [], ui: [], alerts: [], toasts: [],
                    effectDefs: [], clipboard: null};
    const source = wrapped(panel);
    const context = vm.createContext({console});
    const script = new vm.Script(source, {filename: panel.id + ".js"});
    script.runInContext(context, {timeout: 5000});
    const payload = {
        handler, arg: arg ?? null, values: defaults(panel),
        snapshot: snapshot(), nowMs: 1798000000000, tzOffsetMs: 9 * 3600000
    };
    const result = context.panelMain(payload, fakeHost(record));
    const ops = record.commits.flatMap((c) => c.ops);
    return {result, record, ops};
}

const args = process.argv.slice(2);
const allHandlers = args.includes("--all-handlers");
const outAt = args.indexOf("--out");
const panels = index.map((e) => JSON.parse(readFileSync(join(root, e.file), "utf8")));

// 1. Syntax: shim + script must compile for every panel.
let syntaxOk = 0;
const syntaxFail = [];
for (const panel of panels) {
    try {
        new vm.Script(wrapped(panel),
                      {filename: panel.id + ".js"});
        syntaxOk++;
    } catch (e) {
        syntaxFail.push({id: panel.id, error: String(e.message).slice(0, 200)});
    }
}
console.log(`syntax ${syntaxOk}/${panels.length}`);

// 2. Every onOpen handler.
let openOk = 0, openTotal = 0;
const openFail = [];
for (const panel of panels) {
    for (const p of panel.panels) {
        if (!p.onOpen) continue;
        openTotal++;
        try {
            runHandler(panel, p.onOpen);
            openOk++;
        } catch (e) {
            openFail.push({id: panel.id, handler: p.onOpen,
                           error: String(e.message || e).slice(0, 200)});
        }
    }
}
console.log(`onOpen ${openOk}/${openTotal}`);

// 3. Representative end-to-end handlers (layer creation, markers,
//    storage/clipboard, effect apply, keyframe easing, snapshot).
const representatives = [
    ["community.nessu.neslayers", null],
    ["community.mamoworld.beat-edit", "createMarkers"],
    ["community.motionland.ae-viewer-pro", "viewPreview"],
    ["community.video-copilot.fxconsole", null],
    ["community.leyero.project-sorter", "sorterSort"]
];
const reps = [];
for (const [id, handler] of representatives) {
    const panel = panels.find((p) => p.id === id);
    if (!panel) { reps.push({id, status: "missing"}); continue; }
    const name = handler || panel.panels[0].onOpen ||
        panel.handlers[0]?.name;
    try {
        const {ops, record} = runHandler(panel, name);
        reps.push({id, handler: name, status: "pass", ops: ops.length,
                   opTypes: [...new Set(ops.map((o) => o.op))],
                   alerts: record.alerts.length});
        console.log(`rep ${id} ${name}: pass, ${ops.length} ops`);
    } catch (e) {
        reps.push({id, handler: name, status: "fail",
                   error: String(e.message || e).slice(0, 300)});
        console.log(`rep ${id} ${name}: FAIL ${e.message}`);
    }
}

// 4. Optional: every handler with default control values.
let handlerStats = null;
if (allHandlers) {
    let ok = 0, total = 0;
    const errors = new Map();
    for (const panel of panels) {
        for (const h of panel.handlers) {
            total++;
            try {
                runHandler(panel, h.name);
                ok++;
            } catch (e) {
                const key = String(e.message || e).slice(0, 120);
                errors.set(key, (errors.get(key) || 0) + 1);
            }
        }
    }
    handlerStats = {ok, total,
        topErrors: [...errors.entries()].sort((a, b) => b[1] - a[1]).slice(0, 20)};
    console.log(`handlers ${ok}/${total}`);
}

const report = {
    panels: panels.length, syntaxOk, syntaxFail,
    onOpen: {ok: openOk, total: openTotal, fail: openFail.slice(0, 30)},
    representatives: reps, handlers: handlerStats
};
if (outAt >= 0) writeFileSync(args[outAt + 1], JSON.stringify(report, null, 1));
if (syntaxFail.length) process.exitCode = 1;
