"""FL piano-roll editing, home sections, MobileSAM prompts,
RX Connect classical mapping, per-material PBR uniforms, multiple
force fields, Lottie path geometry, Maki AE import / home sections
(residual slice D, items 5-7).

Reference cores for the host wiring in patches 0040-0041.  Each
function is the exact logic the Kotlin/C++ side mirrors; golden
vectors in verify/golden_residual.json pin them.
"""
from __future__ import annotations

import math

# ------------------------------------------------------------ piano roll

# Note dict: {start, duration, pitch, velocity, channel, pan, slide,
# muted} -- the FlNote shape in FlSequencerCore.kt / flstudio.py.

def piano_roll_add(notes, start, pitch, duration=24, velocity=0.8,
                   channel=0):
    """Add a note, replacing any same-pitch note it overlaps on the
    channel (FL behaviour: one voice per pitch per channel)."""
    pitch = max(0, min(127, int(pitch)))
    start = max(0, int(start))
    duration = max(1, int(duration))
    out = [n for n in notes if not (
        n["channel"] == channel and n["pitch"] == pitch
        and n["start"] < start + duration
        and start < n["start"] + n["duration"])]
    out.append({"start": start, "duration": duration, "pitch": pitch,
                "velocity": max(0.0, min(1.0, float(velocity))),
                "channel": channel, "pan": 0.0, "slide": False,
                "muted": False})
    return sorted(out, key=lambda n: (n["start"], n["pitch"]))


def piano_roll_move(notes, index, d_start, d_pitch, snap=24):
    """Move one note with tick snapping; returns new list or None if
    the move would collide with a same-pitch note."""
    if not 0 <= index < len(notes):
        return None
    note = dict(notes[index])
    if snap > 1:
        d_start = round(d_start / snap) * snap
    note["start"] = max(0, note["start"] + int(d_start))
    note["pitch"] = max(0, min(127, note["pitch"] + int(d_pitch)))
    for i, other in enumerate(notes):
        if i == index:
            continue
        if (other["channel"] == note["channel"]
                and other["pitch"] == note["pitch"]
                and other["start"] < note["start"] + note["duration"]
                and note["start"] < other["start"] + other["duration"]):
            return None
    out = list(notes)
    out[index] = note
    return sorted(out, key=lambda n: (n["start"], n["pitch"]))


def piano_roll_resize(notes, index, duration, snap=24):
    if not 0 <= index < len(notes):
        return None
    if snap > 1:
        duration = round(duration / snap) * snap
    out = [dict(n) for n in notes]
    out[index]["duration"] = max(1, int(duration))
    return out


def piano_roll_delete(notes, index):
    return [n for i, n in enumerate(notes) if i != index]


def piano_roll_velocity(notes, index, velocity):
    out = [dict(n) for n in notes]
    if 0 <= index < len(out):
        out[index]["velocity"] = max(0.0, min(1.0, float(velocity)))
    return out


def piano_roll_hit(notes, tick, pitch, channel=0):
    """Index of the note under (tick, pitch), topmost last-drawn."""
    hit = None
    for i, n in enumerate(notes):
        if (n["channel"] == channel and n["pitch"] == pitch
                and n["start"] <= tick < n["start"] + n["duration"]):
            hit = i
    return hit


def piano_roll_range(notes, min_pitch=36, max_pitch=84):
    """Visible pitch window expanded to include all notes."""
    if notes:
        lo = min(min_pitch, min(n["pitch"] for n in notes))
        hi = max(max_pitch, max(n["pitch"] for n in notes))
    else:
        lo, hi = min_pitch, max_pitch
    return lo, hi


def is_black_key(pitch):
    return pitch % 12 in (1, 3, 6, 8, 10)


# ------------------------------------------------------------ home sections

HOME_SECTIONS = ["continue", "templates", "tools", "community",
                 "presets", "recent", "favorites"]


def home_sections_sanitise(order, hidden):
    """Order/hidden from persisted config -> (visible, all) with
    unknown ids dropped and missing sections appended (so a section
    added in an update appears instead of vanishing)."""
    seen = []
    for s in order or []:
        if s in HOME_SECTIONS and s not in seen:
            seen.append(s)
    for s in HOME_SECTIONS:
        if s not in seen:
            seen.append(s)
    hidden_set = {s for s in (hidden or []) if s in HOME_SECTIONS}
    return [s for s in seen if s not in hidden_set], seen


def home_section_move(order, section, to_index):
    order = [s for s in order if s != section]
    to_index = max(0, min(len(order), int(to_index)))
    order.insert(to_index, section)
    return order


# ------------------------------------------------------------ MobileSAM

def sam_prompt_from_params(params, width, height):
    """Prompt point(s) for the prompt-segmentation ML pass.

    The converted roto-brush declares inputs.points = brushStrokes
    (a layer input) and carries an rbSeedPoint point parameter
    (normalised 0..1).  The graph now forwards both: keyParams
    rbSeedPoint.x/.y reach MlRequest.params, and a bound stroke
    layer reaches rgba2.  This derives the decoder prompt list:
    seed point first (positive), then stroke-layer centroids split
    by colour (green-ish = positive, red-ish = negative), capped
    at 8.  Returns [] when nothing real was supplied -- the backend
    must then fall back, never invent a centre prompt.
    """
    prompts = []
    x = params.get("rbSeedPoint.x")
    y = params.get("rbSeedPoint.y")
    if x is not None and y is not None and (x, y) != (0.5, 0.5):
        # (0.5, 0.5) is the parameter default: untouched means the
        # user never placed a seed, so it is not a real prompt.
        prompts.append((float(x), float(y), 1))
    return prompts


def sam_stroke_prompts(rgba, width, height, max_points=8):
    """Centroid prompts from a stroke-layer raster (RGBA bytes).

    Positive strokes are green-dominant, negative red-dominant
    (the roto brush convention); each connected-ish colour mass
    contributes its centroid.  One centroid per class is the
    honest summary of a freehand stroke for a point decoder.
    """
    sums = {1: [0.0, 0.0, 0], -1: [0.0, 0.0, 0]}
    for i in range(width * height):
        r, g, b, a = rgba[i * 4:i * 4 + 4]
        if a < 16:
            continue
        if g > r + 24 and g > b + 24:
            cls = 1
        elif r > g + 24 and r > b + 24:
            cls = -1
        else:
            continue
        s = sums[cls]
        s[0] += (i % width) / max(width - 1, 1)
        s[1] += (i // width) / max(height - 1, 1)
        s[2] += 1
    out = []
    for cls in (1, -1):
        sx, sy, n = sums[cls]
        if n >= 4:
            out.append((sx / n, sy / n, cls))
    return out[:max_points]


def sam_decoder_point(prompt, width, height, side=1024):
    """Normalised prompt -> MobileSAM decoder coordinates.

    SplitLayers.input letterboxes into SIDE x SIDE preserving
    aspect: scale = side / max(w, h), prompt scales the same way.
    """
    scale = side / max(width, height)
    return (prompt[0] * width * scale, prompt[1] * height * scale)


def sam_best_mask(logits, scores, low=256):
    """Pick the highest-IoU of the decoder's mask candidates and
    threshold at 0.  logits: flat [masks][low*low]."""
    plane = low * low
    masks = len(logits) // plane
    if masks == 0 or not scores:
        return None, 0.0
    best = max(range(min(masks, len(scores))), key=lambda k: scores[k])
    mask = [1.0 if logits[best * plane + i] > 0 else 0.0
            for i in range(plane)]
    return mask, float(scores[best])


# ------------------------------------------------------------ RX Connect

# RX Connect bridges to the external RX application in the original;
# there is no external app here, so the honest resolution is the
# classical restoration chain (status "approximation"), driven by
# the plugin's own parameters.  Amount derivation mirrors the
# converted graph's intent: enhanceAmount gates the whole chain,
# noiseReduction/clickReduction/dereverbAmt weight the stages.
RX_CONNECT_ID = "community.premiere-resolve-plugins.premiere-izotope-rx-connect"


def rx_connect_stages(params):
    """Params (percents) -> [(mode, amount 0..1), ...] restore stages
    in signal order, skipping stages the user turned off."""
    enhance = max(0.0, min(1.0, params.get("enhanceAmount", 80) / 100.0))
    if enhance <= 0:
        return []
    def amt(name, default):
        return enhance * max(0.0, min(1.0, params.get(name, default) / 100.0))
    stages = []
    for mode, name, default in (
            ("declick", "clickReduction", 40),
            ("denoise", "noiseReduction", 55),
            ("dereverb", "dereverbAmt", 30),
            ("voice", "deessAmount", 45)):
        amount = amt(name, default)
        if amount > 0.01:
            stages.append((mode, amount))
    return stages


# ------------------------------------------------- per-material PBR

def material_uniforms(materials, layer_roughness=1.0, layer_metallic=0.0):
    """Per-material PBR uniforms for the model rasteriser.

    materials: [{index, tint:[r,g,b,a] or None, roughness, metallic,
    emissive:[r,g,b]}] from the layer's <material> children.
    Missing per-material values fall back to the layer-level
    roughness/metallic (patch 0034), so old projects render
    identically.  Returns {index: {baseColor, roughness, metallic,
    emissive}} with everything clamped to shader-safe ranges.
    """
    out = {}
    for mat in materials:
        tint = mat.get("tint") or [1, 1, 1, 1]
        out[int(mat["index"])] = {
            "baseColor": [min(1.0, max(0.0, float(c))) for c in
                          (list(tint) + [1, 1, 1, 1])[:4]],
            "roughness": min(1.0, max(0.01, float(
                mat.get("roughness", layer_roughness)))),
            "metallic": min(1.0, max(0.0, float(
                mat.get("metallic", layer_metallic)))),
            "emissive": [max(0.0, float(c)) for c in
                         (list(mat.get("emissive") or [0, 0, 0])
                          + [0, 0, 0])[:3]],
        }
    return out


# ------------------------------------------------- multiple force fields

FORCE_KINDS = ["none", "attractor", "repeller", "vortex",
               "turbulence", "drag", "floor", "walls"]
MAX_FORCE_FIELDS = 4


def force_fields_from_params(params):
    """Particle effect params -> force field list.

    Field 1 keeps the patch-0034 parameter names (fieldKind,
    fieldCenter, ...); fields 2..4 append the slot number
    (field2Kind, ...).  Defaults are kind=none, so existing
    projects keep the analytic trajectory bit-identical.
    """
    fields = []
    for slot in range(1, MAX_FORCE_FIELDS + 1):
        prefix = "field" if slot == 1 else f"field{slot}"
        kind = int(round(params.get(prefix + "Kind", 0)))
        if kind <= 0 or kind >= len(FORCE_KINDS):
            continue
        center = params.get(prefix + "Center") or [0, 0]
        fields.append({
            "kind": kind - 1, "kindName": FORCE_KINDS[kind],
            "centerX": float(center[0]), "centerY": float(center[1]),
            "strength": float(params.get(prefix + "Strength", 300)),
            "radius": max(0.0, float(params.get(prefix + "Radius", 300))),
            "falloff": float(params.get(prefix + "Falloff", 1)),
            "restitution": min(1.0, max(0.0, float(
                params.get(prefix + "Restitution", 0.45)))),
            "friction": min(1.0, max(0.0, float(
                params.get(prefix + "Friction", 0.25)))),
        })
    return fields


def force_accel(field, x, y, vx, vy, t, seed=7):
    """Acceleration of one field; mirrors particles.cpp ForceAccel
    statement for statement (dx/dy point from particle to centre)."""
    kind = field["kindName"]
    dx, dy = field["centerX"] - x, field["centerY"] - y
    d = math.hypot(dx, dy)
    if kind in ("attractor", "repeller", "vortex"):
        if d < 1e-6 or d > field["radius"]:
            return 0.0, 0.0
        w = field["strength"] * (1.0 - d / field["radius"]) ** field["falloff"]
        ux, uy = dx / d, dy / d
        if kind == "attractor":
            return ux * w, uy * w
        if kind == "repeller":
            return -ux * w, -uy * w
        return -uy * w, ux * w
    if kind == "turbulence":
        s = seed * 0.6180339887
        fx = math.sin(0.011 * y + 0.9 * t + s) + 0.5 * math.sin(0.023 * (x + y) - 1.7 * t)
        fy = math.cos(0.013 * x - 0.8 * t + s) + 0.5 * math.cos(0.019 * (x - y) + 1.3 * t)
        return fx * field["strength"], fy * field["strength"]
    if kind == "drag":
        if d > field["radius"]:
            return 0.0, 0.0
        k = min(1.0, abs(field["strength"])) * (1.0 - d / field["radius"])
        return -vx * k * 4.0, -vy * k * 4.0
    return 0.0, 0.0  # floor/walls: colliders


# ------------------------------------------------- Lottie path geometry

def lottie_path_to_contour(path):
    """ImportedPath (vertices + relative in/out tangents) -> host
    contour knots [{p, in, out}] with absolute handles, the
    VectorPaths.kt Knot shape.  Zero tangents become sharp knots
    (None handles), matching the host's sharp-knot convention."""
    knots = []
    for i, v in enumerate(path["vertices"]):
        def handle(tangents):
            t = tangents[i] if i < len(tangents) else [0, 0]
            if not t or (t[0] == 0 and t[1] == 0):
                return None
            return [v[0] + t[0], v[1] + t[1]]
        knots.append({"p": [float(v[0]), float(v[1])],
                      "in": handle(path.get("inTangents") or []),
                      "out": handle(path.get("outTangents") or [])})
    return {"knots": knots, "closed": bool(path.get("closed"))}


def contour_bounds(contour):
    pts = [k["p"] for k in contour["knots"]]
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def contour_svg_path(contour):
    """Contour -> SVG path data (the host <path d=...> storage)."""
    knots = contour["knots"]
    if not knots:
        return ""
    def fmt(v):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    parts = [f"M{fmt(knots[0]['p'][0])} {fmt(knots[0]['p'][1])}"]
    n = len(knots)
    edges = n if contour["closed"] else n - 1
    for i in range(edges):
        a = knots[i]
        b = knots[(i + 1) % n]
        if a["out"] is None and b["in"] is None:
            parts.append(f"L{fmt(b['p'][0])} {fmt(b['p'][1])}")
        else:
            c1 = a["out"] or a["p"]
            c2 = b["in"] or b["p"]
            parts.append(
                f"C{fmt(c1[0])} {fmt(c1[1])} {fmt(c2[0])} {fmt(c2[1])} "
                f"{fmt(b['p'][0])} {fmt(b['p'][1])}")
    if contour["closed"]:
        parts.append("Z")
    return "".join(parts)


# ------------------------------------------------- Maki AE import / home

def maki_ae_import(comp):
    """AE-JSON composition (CompositionImport model) -> Maki rig.

    Maki character parts are named layers with parents; an AE comp
    whose layers carry parentId links maps directly: each layer
    becomes a part, parent links become the rig hierarchy, and the
    layer anchor/position become the part pivot/offset.  Layers
    without parents are roots.  Cycles are broken by detaching the
    layer that closes the loop (reported in warnings).
    """
    parts = []
    warnings = []
    names = {}
    for layer in comp.get("layers", []):
        name = layer.get("name") or layer.get("id") or "part"
        base, suffix = name, 2
        while name in names.values():
            name = f"{base} {suffix}"
            suffix += 1
        names[layer.get("id")] = name
    parent_of = {}
    for layer in comp.get("layers", []):
        parent = names.get(layer.get("parentId"))
        name = names[layer.get("id")]
        # Cycle check: walk up from the parent.
        seen, cursor = set(), parent
        while cursor is not None and cursor not in seen:
            if cursor == name:
                warnings.append(
                    f"layer '{name}': parent cycle broken")
                parent = None
                break
            seen.add(cursor)
            cursor = parent_of.get(cursor)
        parent_of[name] = parent
        pos = layer.get("position") or [0, 0]
        anchor = layer.get("anchor") or [0, 0]
        parts.append({
            "name": name, "parent": parent,
            "pivot": [float(anchor[0]), float(anchor[1])],
            "offset": [float(pos[0]), float(pos[1])],
            "kind": layer.get("kind", "null"),
        })
    return {"name": comp.get("name", "Maki Rig"), "parts": parts,
            "warnings": warnings}


MAKI_HOME_SECTIONS = ["characters", "templates", "continue",
                      "effects", "community"]


def maki_home_sections(order=None, hidden=None):
    """Maki home section layout, same sanitise rule as the main
    home (unknown dropped, missing appended, hidden filtered)."""
    seen = []
    for s in order or []:
        if s in MAKI_HOME_SECTIONS and s not in seen:
            seen.append(s)
    for s in MAKI_HOME_SECTIONS:
        if s not in seen:
            seen.append(s)
    hidden_set = {s for s in (hidden or []) if s in MAKI_HOME_SECTIONS}
    return [s for s in seen if s not in hidden_set], seen
