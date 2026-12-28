#!/usr/bin/env python3
"""Generate verify/golden_ae_comp_keyflow.json from the Python
originals (foundation/ae.py residual: Layer/Composition evaluation,
track mattes, masks, Camera3D; apps/keyflow.py residual: GraphView,
ShortcutMap, stagger).

The Kotlin side is animation/AeCompCore.kt + animation/
KeyflowViewCore.kt (patch 0032) plus the model/AeSceneEval.kt
adapter. AeCompKeyflowTest embeds these vectors. Regenerate only
when the Python originals change on purpose, and update the Kotlin
test in the same change.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "foundation"))
sys.path.insert(0, os.path.join(ROOT, "apps"))

from ae import (  # noqa: E402
    Camera3D, Composition, Keyframe, Layer, MaskPath, MaskVertex,
    PropertyTrack, apply_track_matte, combine_masks, evaluate_comp,
    layer_local_matrix, layer_world_matrix, mat_apply, mat_mul,
)
from keyflow import (  # noqa: E402
    GraphView, Key, KeyTrack, ShortcutMap, normalize_chord,
    stagger_tracks,
)


def square_mask(**kw):
    return MaskPath(
        [MaskVertex((0.0, 0.0)), MaskVertex((100.0, 0.0)),
         MaskVertex((100.0, 50.0)), MaskVertex((0.0, 50.0))],
        **kw)


def project():
    inner = Composition("inner", 640, 360, 30.0, 4.0, layers=[
        Layer("top", position=(10.0, 20.0), opacity=50.0),
        Layer("base", position=(0.0, 0.0),
              scale=PropertyTrack((100.0, 100.0), [
                  Keyframe(0.0, (100.0, 100.0)),
                  Keyframe(2.0, (200.0, 50.0))])),
    ])
    main = Composition("main", 1920, 1080, 30.0, 10.0, layers=[
        Layer("pre", source_comp="inner", position=(100.0, 50.0),
              rotation=30.0, opacity=80.0, start_time=1.0, stretch=2.0,
              masks=[square_mask(feather=10.0)]),
        Layer("matted", track_matte=("matteSrc", "luma"),
              position=(5.0, 5.0)),
        Layer("matteSrc", position=(0.0, 0.0)),
        Layer("child", parent="parent", position=(10.0, 0.0)),
        Layer("parent", position=(200.0, 100.0), rotation=90.0,
              scale=(50.0, 50.0), opacity=40.0),
        Layer("hidden", enabled=False),
        Layer("late", in_point=5.0, out_point=6.0),
    ])
    return {"main": main, "inner": inner}


def state_rows(states):
    return [{
        "path": list(st.path),
        "matrix": list(st.matrix),
        "opacity": st.opacity,
        "blend": st.blend_mode,
        "matte": list(st.track_matte) if st.track_matte else None,
        "masks": len(st.masks),
        "source_time": st.source_time,
        "is_3d": st.is_3d,
    } for st in states]


def compute():
    out = {}

    # --- affine matrices / layer matrices
    m = mat_mul((2.0, 0.0, 0.0, 3.0, 10.0, 20.0),
                (0.0, 1.0, -1.0, 0.0, 5.0, 5.0))
    out["mat"] = {"mul": list(m), "apply": list(mat_apply(m, (7.0, 11.0)))}
    ly = Layer("x", position=(100.0, 50.0), anchor=(10.0, 5.0),
               scale=(200.0, 50.0), rotation=30.0)
    out["local_matrix"] = list(layer_local_matrix(ly, 0.0))
    comp = project()["main"]
    wm, wop = layer_world_matrix(comp, comp.layer("child"), 0.0)
    out["world_matrix"] = {"matrix": list(wm), "opacity": wop}

    # --- composition helpers / layer timing
    out["comp"] = {
        "frame_time": [comp.frame_time(f) for f in (0, 1, 45)],
        # banker's rounding: 2.5 -> 2, 3.5 -> 4 at fps 1
        "time_to_frame": [Composition("c", fps=1.0).time_to_frame(t)
                          for t in (2.5, 3.5, 0.4, 0.6)],
        "visible": [Layer("v", in_point=1.0, out_point=2.0).visible_at(t)
                    for t in (0.5, 1.0, 1.5, 2.0)],
        "source_time": [
            Layer("s", start_time=1.0, stretch=2.0).source_time(3.0),
            Layer("r", time_remap=PropertyTrack(0.0, [
                Keyframe(0.0, 4.0), Keyframe(2.0, 0.0)])).source_time(1.0),
        ],
    }

    # --- flatten: parent chain, precomp+stretch, matte consumption,
    #     mask stamping, hidden/late culling (t=2: pre src=(2-1)/2)
    out["flatten_t2"] = state_rows(evaluate_comp(project(), "main", 2.0))
    out["flatten_t55"] = [list(st.path) for st in
                          evaluate_comp(project(), "main", 5.5)]

    # --- track matte pixels, all modes
    px = [[(1.0, 0.5, 0.0, 0.8), (0.2, 0.4, 0.6, 1.0)]]
    matte = [[(1.0, 1.0, 1.0, 0.5), (0.0, 1.0, 0.0, 0.25)]]
    out["matte"] = {
        mode: [[list(p) for p in row]
               for row in apply_track_matte(px, matte, mode)]
        for mode in ("alpha", "alpha_inverted", "luma", "luma_inverted")
    }

    # --- masks: flatten (bezier), distance, alpha, combine
    curved = MaskPath([
        MaskVertex((0.0, 0.0), out_tangent=(30.0, -20.0)),
        MaskVertex((100.0, 0.0), in_tangent=(-30.0, -20.0)),
        MaskVertex((100.0, 50.0)), MaskVertex((0.0, 50.0))])
    flat = curved.flatten(4)
    out["mask"] = {
        "flatten4": [list(p) for p in flat],
        "signed_distance": [
            square_mask().signed_distance(p)
            for p in ((50.0, 25.0), (150.0, 25.0), (50.0, -10.0),
                      (-30.0, -40.0))],
        "alpha": [
            square_mask().alpha_at((50.0, 25.0)),
            square_mask().alpha_at((150.0, 25.0)),
            square_mask(feather=20.0).alpha_at((100.0, 25.0)),
            square_mask(feather=20.0).alpha_at((110.0, 25.0)),
            square_mask(expansion=10.0).alpha_at((105.0, 25.0)),
            square_mask(inverted=True, opacity=0.5).alpha_at((50.0, 25.0)),
            square_mask(closed=False).alpha_at((50.0, 25.0)),
        ],
        "combine": [
            combine_masks([], (0.0, 0.0)),
            combine_masks([square_mask()], (50.0, 25.0)),
            combine_masks([square_mask(mode="subtract")], (50.0, 25.0)),
            combine_masks([square_mask(opacity=0.5),
                           square_mask(opacity=0.5, mode="add")],
                          (50.0, 25.0)),
            combine_masks([square_mask(),
                           square_mask(mode="subtract", opacity=0.25)],
                          (50.0, 25.0)),
            combine_masks([square_mask(opacity=0.8),
                           square_mask(opacity=0.3, mode="intersect")],
                          (50.0, 25.0)),
            combine_masks([square_mask(opacity=0.8),
                           square_mask(opacity=0.3, mode="lighten")],
                          (50.0, 25.0)),
            combine_masks([square_mask(opacity=0.8),
                           square_mask(opacity=0.3, mode="darken")],
                          (50.0, 25.0)),
        ],
    }

    # --- camera
    cam = Camera3D.from_focal_mm(50.0, 1920, 1080)
    rolled = Camera3D(position=(0.0, 0.0, -1000.0),
                      target=(0.0, 0.0, 0.0), zoom=1000.0,
                      roll_deg=30.0, comp_width=1920, comp_height=1080)
    tilted = Camera3D(position=(100.0, 200.0, -500.0),
                      target=(300.0, 100.0, 500.0), zoom=800.0,
                      comp_width=1280, comp_height=720)
    def proj(c, p):
        sx, sy, depth, front = c.project(p)
        return [None if math.isnan(sx) else sx,
                None if math.isnan(sy) else sy, depth, front]
    out["camera"] = {
        "zoom": cam.zoom,
        "position": list(cam.position),
        "fov": cam.fov_deg,
        "basis_tilted": [list(v) for v in tilted.basis()],
        "project": [
            proj(cam, (960.0, 540.0, 0.0)),
            proj(cam, (1060.0, 440.0, 1000.0)),
            proj(cam, (960.0, 540.0, -3000.0)),
            proj(rolled, (100.0, 0.0, 0.0)),
            proj(tilted, (300.0, 100.0, 500.0)),
        ],
        "ray": [list(v) for v in rolled.ray(1060.0, 440.0)],
        "quad": [list(p) for p in cam.project_quad([
            (860.0, 440.0, 0.0), (1060.0, 440.0, 0.0),
            (1060.0, 640.0, 0.0), (860.0, 640.0, 0.0)])],
        "quad_behind": cam.project_quad([
            (0.0, 0.0, -5000.0), (1.0, 0.0, 0.0),
            (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]),
    }

    # --- graph view
    gv = GraphView(t_min=0.0, t_max=10.0, v_min=-1.0, v_max=1.0,
                   width_px=800.0, height_px=400.0)
    track = KeyTrack([Key(1.0, -0.5), Key(3.0, 2.0), Key(6.0, 0.25)])
    pan = GraphView()
    pan.pan(80.0, -40.0)
    zoom = GraphView()
    zoom.zoom(2.0, (400.0, 200.0))
    fit = GraphView()
    fit.fit(track)
    out["graph"] = {
        "to_screen": [list(gv.to_screen(t, v))
                      for t, v in ((0.0, -1.0), (5.0, 0.0), (10.0, 1.0))],
        "to_data": [list(gv.to_data(x, y))
                    for x, y in ((0.0, 400.0), (400.0, 200.0),
                                 (800.0, 0.0))],
        "pan": [pan.t_min, pan.t_max, pan.v_min, pan.v_max],
        "zoom": [zoom.t_min, zoom.t_max, zoom.v_min, zoom.v_max],
        "zoom_centre_data": list(zoom.to_data(400.0, 200.0)),
        "fit": [fit.t_min, fit.t_max, fit.v_min, fit.v_max],
        "hit": [
            (gv.hit_test(track, *gv.to_screen(3.0, 2.0)) or Key(-1, -1)).time,
            gv.hit_test(track, 0.0, 0.0) is None,
        ],
    }

    # --- shortcuts
    sm = ShortcutMap()
    custom = ShortcutMap([])
    custom.bind("a", "cmd+k", "graph")
    custom.bind("b", "cmd+k", "timeline")     # other context: allowed
    conflict = [c.action for c in custom.conflicts_for("shift+cmd+k",
                                                       "graph")]
    conflict_same = [c.action for c in
                     custom.conflicts_for("cmd+k", "graph")]
    custom.bind("c", "cmd+k", "global", replace=True)  # shadows both
    roundtrip = ShortcutMap.from_dict(sm.to_dict())
    out["shortcuts"] = {
        "normalize": [normalize_chord(c) for c in (
            "Shift+Cmd+K", "⌘+⇧+k", "ctrl+alt+del", "esc", "return",
            "spacebar", "Cmd+Shift+Option+Control+F9", "k")],
        "defaults": [[b.action, b.chord, b.context]
                     for b in sm.bindings],
        "dispatch": [
            sm.dispatch("space", "timeline"),
            sm.dispatch("f9", "graph"),
            sm.dispatch("f9", "timeline"),
            sm.dispatch("cmd+shift+s", "timeline"),
            sm.dispatch("cmd+z", "graph"),
            sm.dispatch("cmd+q", "global"),
        ],
        "conflicts": [conflict, conflict_same,
                      [[a.action, b.action]
                       for a, b in custom.all_conflicts()]],
        "after_replace": [[b.action, b.chord, b.context]
                          for b in custom.bindings],
        "chord_for": [sm.chordFor("easy_ease", "graph")
                      if hasattr(sm, "chordFor")
                      else sm.chord_for("easy_ease", "graph"),
                      sm.chord_for("nope", "graph")],
        "roundtrip_dispatch": roundtrip.dispatch("cmd+shift+h", "graph"),
        "unbind": [custom.unbind("c", "global"),
                   custom.unbind("c", "global")],
    }

    # --- stagger (KeyTrack port from 0017, regression + wiring input)
    def staggered(order):
        tr = KeyTrack([Key(0.0, 3.0), Key(1.0, 1.0), Key(2.0, 2.0)])
        tr.stagger(0.5, order=order)
        return [[k.time, k.value] for k in tr.keys]
    tracks = [KeyTrack([Key(0.0, 0.0), Key(1.0, 1.0)]),
              KeyTrack([Key(0.0, 0.0)]),
              KeyTrack([Key(2.0, 0.0)])]
    stagger_tracks(tracks, 0.25)
    out["stagger"] = {
        "time": staggered("time"),
        "value": staggered("value"),
        "reverse": staggered("reverse"),
        "tracks": [[k.time for k in tr.keys] for tr in tracks],
    }
    return out


def main():
    path = os.path.join(ROOT, "verify", "golden_ae_comp_keyflow.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(compute(), f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
