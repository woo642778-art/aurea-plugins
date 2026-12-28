"""ExtendScript change-log -> scene application (residual slice D, item 1).

The host runs .jsx on QuickJS with the AE DOM shim (patch 0035) and
gets back ``{"log": [...]}``.  Until now the importer only reported
the entry types and stored an empty scene.  This module is the
reference implementation of the applier the host now runs
(``AeSceneApply.kt``, patch 0037): it replays the log into scene
documents in the host's own terms (composition size/fps, layers with
kind/label/times, transform values + keyframes normalised over the
layer span, text content, recorded effects).

Owner enrichment: raw log entries for ``property.*`` carry only
``propertyId``.  The host wrapper (AeCompat.scriptSource) walks the
final DOM after the user script and annotates each entry with
``ownerLayerId`` / ``ownerComp`` / ``ownerPath`` (e.g.
``Transform/Position``, ``Effects/<matchName>/Blur Amount``,
``Text/Source Text``).  This applier consumes the enriched form and
falls back to "most recently added layer" for unenriched entries,
recording a warning so the loss is visible, never silent.

Effects are recorded by matchName for identification only.  There is
NO catalog substitution (user directive 2026-12-28): an effect the
script added becomes a recorded placeholder entry on the layer plus
a warning; executing it is the native-binary interpreter's job.
"""
from __future__ import annotations

import copy

TRANSFORM_MAP = {
    "Anchor Point": "pivot", "ADBE Anchor Point": "pivot",
    "Position": "location", "ADBE Position": "location",
    "Scale": "scale", "ADBE Scale": "scale",
    "Rotation": "rotation", "ADBE Rotate Z": "rotation",
    "Opacity": "opacity", "ADBE Opacity": "opacity",
}
LAYER_KIND = {
    "solid": "shape", "text": "text", "null": "nullobj",
    "shape": "shape", "camera": "camera", "light": "light",
    "footage": "shape", "comp": "embedScene",
}


def _num_list(value):
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, (list, tuple)):
        return [float(v) for v in value if isinstance(v, (int, float))]
    return []


def convert_transform(name, value, comp):
    """AE transform value -> host transform components.

    AE: position/anchor in comp pixels (origin top-left), scale and
    opacity in percent, rotation in degrees (clockwise positive).
    Host: location/pivot pixels, scale/opacity 0..1-ish factors,
    rotation stored negated (Layer.rotation = -transform value).
    """
    vals = _num_list(value)
    if name == "location":
        defaults = [comp["width"] / 2, comp["height"] / 2, 0.0]
        return [vals[i] if i < len(vals) else defaults[i] for i in range(3)]
    if name == "pivot":
        return [vals[i] if i < len(vals) else 0.0 for i in range(2)]
    if name == "scale":
        return [(vals[i] if i < len(vals) else 100.0) / 100.0
                for i in range(2)]
    if name == "rotation":
        return [-(vals[0] if vals else 0.0)]
    if name == "opacity":
        return [(vals[0] if vals else 100.0) / 100.0]
    return vals


def default_transform(comp):
    return {
        "location": [comp["width"] / 2, comp["height"] / 2, 0.0],
        "pivot": [0.0, 0.0], "scale": [1.0, 1.0],
        "rotation": [0.0], "opacity": [1.0],
    }


class Comp:
    def __init__(self, name, width, height, duration, frame_rate):
        self.name = name or "Comp"
        self.width = int(width or 1920)
        self.height = int(height or 1080)
        self.duration = float(duration if duration is not None else 10.0)
        self.fps = float(frame_rate or 30.0)
        self.layers = []          # AE order: index 0 = top layer
        self.by_id = {}

    def scene(self):
        return {
            "title": self.name, "width": self.width,
            "height": self.height, "fps": int(round(self.fps)) or 30,
            "durationMs": int(round(self.duration * 1000)),
            # Host layer list is bottom-first (later = on top), the
            # reverse of AE's top-first stack.
            "layers": [copy.deepcopy(l) for l in reversed(self.layers)],
        }


def _new_layer(entry, comp):
    kind = entry.get("kind") or "solid"
    layer = {
        "aeId": entry.get("layerId"), "kind": LAYER_KIND.get(kind, "shape"),
        "aeKind": kind, "label": entry.get("name") or "Layer",
        "startMs": 0, "endMs": int(round(comp.duration * 1000)),
        "transform": default_transform(comp.__dict__ | {
            "width": comp.width, "height": comp.height}),
        "keyframes": {}, "text": None, "fillColor": None,
        "effects": [], "masks": [], "hidden": False,
        "source": entry.get("source"),
    }
    if kind == "solid" and entry.get("color") is not None:
        c = _num_list(entry["color"]) + [0, 0, 0]
        layer["fillColor"] = [min(1.0, max(0.0, v)) for v in c[:3]]
        if entry.get("width"):
            layer["size"] = [entry["width"] / 2, (entry.get("height") or entry["width"]) / 2]
    if kind == "text":
        layer["text"] = {"text": entry.get("text") or layer["label"],
                         "fontSize": 36.0, "fillColor": [1.0, 1.0, 1.0]}
    if entry.get("centerPoint"):
        layer["transform"]["location"] = convert_transform(
            "location", entry["centerPoint"],
            {"width": comp.width, "height": comp.height})
    return layer


def apply_change_log(log):
    """Replay an enriched change log.

    Returns (scenes, warnings): one scene dict per composition the
    script created (in creation order), warnings for everything that
    could not be carried faithfully.
    """
    comps = []
    comp_by_name = {}
    warnings = []
    last_layer = None       # (comp, layer) fallback owner
    active_comp = None

    def comp_for(entry):
        name = entry.get("ownerComp") or entry.get("comp")
        if name and name in comp_by_name:
            return comp_by_name[name]
        return active_comp or (comps[-1] if comps else None)

    def layer_for(entry):
        comp = comp_for(entry)
        lid = entry.get("ownerLayerId") or entry.get("layerId")
        if comp is not None and lid and lid in comp.by_id:
            return comp, comp.by_id[lid]
        for c in comps:
            if lid and lid in c.by_id:
                return c, c.by_id[lid]
        if last_layer is not None:
            warnings.append(
                f"{entry.get('type')}: no owner in log, applied to "
                f"most recent layer '{last_layer[1]['label']}'")
            return last_layer
        return comp, None

    for entry in log:
        kind = entry.get("type")
        if kind == "project.addItem":
            if entry.get("typeName") == "Composition":
                comp = Comp(entry.get("name"), entry.get("width"),
                            entry.get("height"), entry.get("duration"),
                            entry.get("frameRate"))
                comps.append(comp)
                comp_by_name[comp.name] = comp
                if active_comp is None:
                    active_comp = comp
            elif entry.get("typeName") not in (None, "Folder"):
                warnings.append(
                    f"item '{entry.get('name')}' ({entry.get('typeName')}) "
                    "recorded only; footage is not embedded by scripts")
        elif kind == "project.activeItem.set":
            if entry.get("name") in comp_by_name:
                active_comp = comp_by_name[entry["name"]]
        elif kind == "project.importFile":
            warnings.append(
                f"importFile '{entry.get('name')}': file not read by the "
                "script host; import the footage separately")
        elif kind == "layer.add":
            comp = comp_for(entry)
            if comp is None:
                comp = Comp("ExtendScript", 1920, 1080, 10.0, 30.0)
                comps.append(comp)
                comp_by_name[comp.name] = comp
                active_comp = comp
            layer = _new_layer(entry, comp)
            comp.layers.insert(0, layer)   # AE: new layer on top
            if layer["aeId"]:
                comp.by_id[layer["aeId"]] = layer
            last_layer = (comp, layer)
        elif kind == "layer.remove":
            comp, layer = layer_for(entry)
            if comp is not None and layer is not None:
                comp.layers = [l for l in comp.layers if l is not layer]
                comp.by_id.pop(layer["aeId"], None)
        elif kind == "layer.rename":
            _, layer = layer_for(entry)
            if layer is not None:
                layer["label"] = entry.get("to") or layer["label"]
        elif kind == "item.rename":
            comp = comp_by_name.pop(entry.get("from"), None)
            if comp is not None:
                comp.name = entry.get("to") or comp.name
                comp_by_name[comp.name] = comp
        elif kind in ("property.setValue", "property.setValueAtTime",
                      "property.removeKey", "property.expression.set"):
            comp, layer = layer_for(entry)
            if layer is None:
                warnings.append(f"{kind}: no layer to apply to, skipped")
                continue
            _apply_property(comp, layer, entry, warnings)
        elif kind == "effect.add":
            _, layer = layer_for(entry)
            if layer is not None:
                layer["effects"].append({
                    "matchName": entry.get("matchName"),
                    "name": entry.get("name") or entry.get("matchName"),
                    "params": {}, "recordedOnly": True,
                })
                warnings.append(
                    f"effect '{entry.get('matchName')}' on "
                    f"'{layer['label']}' recorded by matchName only; "
                    "no substitute applied (native execution is the "
                    "interpreter path)")
        elif kind == "effect.addProperty":
            _, layer = layer_for(entry)
            if layer is not None and layer["effects"]:
                layer["effects"][-1]["params"][entry.get("property")] = 0
        elif kind == "mask.add":
            _, layer = layer_for(entry)
            if layer is not None:
                layer["masks"].append({"matchName": entry.get("matchName")})
                warnings.append(
                    f"mask on '{layer['label']}' recorded; mask path "
                    "geometry is not in the change log")
        elif kind in ("shape.addProperty", "propertyGroup.addProperty"):
            warnings.append(
                f"{kind} '{entry.get('matchName') or entry.get('property')}' "
                "recorded only; shape contents are not rebuilt from the log")
        elif kind in ("undo.begin", "undo.end", "alert", "confirm",
                      "writeLn", "project.save", "file.write",
                      "folder.create", "file.remove", "folder.remove",
                      "file.openDialog.stub", "file.saveDialog.stub",
                      "undo.end.unmatched", "property.remove",
                      "propertyGroup.remove"):
            pass  # host-side bookkeeping / in-memory FS: no scene effect
        elif kind == "system.callSystem.rejected":
            warnings.append("system.callSystem rejected by policy")
        elif kind == "host.error":
            warnings.append(f"host error in {entry.get('forType')}: "
                            f"{entry.get('message')}")
        else:
            warnings.append(f"unhandled change-log entry '{kind}'")
    if not comps:
        comp = Comp("ExtendScript", 1920, 1080, 10.0, 30.0)
        comps.append(comp)
        warnings.append("script created no composition; empty scene stored")
    return [c.scene() for c in comps], warnings


def _apply_property(comp, layer, entry, warnings):
    path = entry.get("ownerPath") or ""
    prop = entry.get("property") or ""
    match = entry.get("matchName") or ""
    value = entry.get("value")
    comp_dict = {"width": comp.width, "height": comp.height}
    if entry["type"] == "property.expression.set":
        warnings.append(
            f"expression on '{layer['label']}.{prop}' recorded, not "
            "evaluated by the scene applier")
        layer.setdefault("expressions", {})[prop] = entry.get("expression")
        return
    # Text document.
    if isinstance(value, dict) and value.get("__type") == "TextDocument":
        layer["text"] = {
            "text": value.get("text") or "",
            "fontSize": float(value.get("fontSize") or 36),
            "fillColor": _num_list(value.get("fillColor")) or [1, 1, 1],
        }
        if layer["kind"] != "text":
            layer["kind"] = "text"
        return
    # Effect parameter: ownerPath Effects/<matchName>/<param>.
    if path.startswith("Effects/"):
        parts = path.split("/", 2)
        if len(parts) == 3:
            for fx in layer["effects"]:
                if fx["matchName"] == parts[1]:
                    fx["params"][parts[2]] = value
                    return
            warnings.append(f"effect param '{path}' has no recorded effect")
            return
    host_name = TRANSFORM_MAP.get(prop) or TRANSFORM_MAP.get(match)
    if host_name is None and path.startswith("Transform/"):
        host_name = TRANSFORM_MAP.get(path.split("/", 1)[1])
    if host_name is None:
        warnings.append(
            f"property '{prop}' on '{layer['label']}' has no host "
            "transform mapping; recorded only")
        layer.setdefault("recordedProps", {})[prop] = value
        return
    converted = convert_transform(host_name, value, comp_dict)
    if entry["type"] == "property.setValue":
        layer["transform"][host_name] = converted
        layer["keyframes"].pop(host_name, None)
    elif entry["type"] == "property.setValueAtTime":
        t = float(entry.get("time") or 0.0)
        span = max(comp.duration, 1e-9)
        keys = layer["keyframes"].setdefault(host_name, [])
        keys[:] = [k for k in keys if abs(k[0] - t) > 1e-9]
        keys.append([min(1.0, max(0.0, t / span)), converted])
        keys.sort(key=lambda k: k[0])
        layer["transform"][host_name] = converted
    elif entry["type"] == "property.removeKey":
        t = float(entry.get("time") or 0.0)
        span = max(comp.duration, 1e-9)
        keys = layer["keyframes"].get(host_name, [])
        layer["keyframes"][host_name] = [
            k for k in keys if abs(k[0] - t / span) > 1e-6]
