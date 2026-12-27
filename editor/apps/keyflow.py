"""Keyflow feature core (original implementation, no app source).

Keyframe graph editing as pure operations over key lists, plus a
shortcut map.  This is the *editing* layer (what a graph editor does
to keys); curve evaluation data for a single property also exists in
``nodevideo.CurveTrack`` — here keys carry AE-style temporal easing
(cubic-bezier control points per segment, influence-based handles)
because the operations (stagger, offset, easing presets, tangent
modes) are defined in those terms.

Implemented operations, all real transforms with selection support:

* tangent modes: hold / linear / auto-bezier / continuous / broken,
  with handle dragging that respects the mode (continuous keeps both
  handles collinear, broken moves one side only);
* easing presets (named cubic-bezier curves incl. back/elastic
  approximations) applied to the segment leaving each selected key;
* stagger (offset selected keys by index * step, in time or value
  order), ripple offset, time scaling about an anchor, reverse,
  value mirror about a centre, frame quantisation, even distribution;
* segment sampling (value at time) so edits can be verified;
* graph view transform (data <-> screen, pan/zoom about a point);
* shortcut map: chord normalisation (cmd/ctrl aliases, modifier
  order), context scoping (global/timeline/graph), conflict
  detection, remapping with validation, dispatch lookup, JSON
  round-trip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable

# --------------------------------------------------------------- easing set

# name -> cubic-bezier (x1, y1, x2, y2); y may overshoot for back curves
EASING_PRESETS: dict[str, tuple[float, float, float, float]] = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0),
    "ease_in": (0.42, 0.0, 1.0, 1.0),
    "ease_out": (0.0, 0.0, 0.58, 1.0),
    "ease_in_out": (0.42, 0.0, 0.58, 1.0),
    "ease_in_quad": (0.11, 0.0, 0.5, 0.0),
    "ease_out_quad": (0.5, 1.0, 0.89, 1.0),
    "ease_in_cubic": (0.32, 0.0, 0.67, 0.0),
    "ease_out_cubic": (0.33, 1.0, 0.68, 1.0),
    "ease_in_out_cubic": (0.65, 0.0, 0.35, 1.0),
    "ease_in_quart": (0.5, 0.0, 0.75, 0.0),
    "ease_out_quart": (0.25, 1.0, 0.5, 1.0),
    "ease_out_back": (0.34, 1.56, 0.64, 1.0),
    "ease_in_back": (0.36, 0.0, 0.66, -0.56),
    "ease_in_out_back": (0.68, -0.6, 0.32, 1.6),
    "snap": (0.85, 0.0, 0.15, 1.0),
    "anticipate": (0.5, -0.4, 0.5, 1.0),
}


def bezier_ease(points: tuple[float, float, float, float],
                u: float) -> float:
    """Sample a cubic-bezier easing (solve x(t)=u, return y(t))."""
    x1, y1, x2, y2 = points
    u = min(1.0, max(0.0, u))
    if points == (0.0, 0.0, 1.0, 1.0):
        return u
    lo, hi, t = 0.0, 1.0, u
    for _ in range(40):
        mt = 1 - t
        x = 3 * mt * mt * t * x1 + 3 * mt * t * t * x2 + t ** 3
        if abs(x - u) < 1e-7:
            break
        if x < u:
            lo = t
        else:
            hi = t
        dx = (3 * mt * mt * x1 + 6 * mt * t * (x2 - x1)
              + 3 * t * t * (1 - x2))
        t = t - (x - u) / dx if dx > 1e-7 else (lo + hi) / 2
        if not lo <= t <= hi:
            t = (lo + hi) / 2
    mt = 1 - t
    return 3 * mt * mt * t * y1 + 3 * mt * t * t * y2 + t ** 3


# ------------------------------------------------------------------- keys

TANGENT_MODES = ("hold", "linear", "auto", "continuous", "broken")


@dataclass
class Key:
    time: float
    value: float
    mode: str = "auto"                    # tangent mode at this key
    # easing of the segment *leaving* this key (bezier control points)
    ease_out: tuple[float, float, float, float] = \
        EASING_PRESETS["ease_in_out"]
    # handle lengths as influence fractions of the neighbouring
    # segment (AE temporal-ease style); used by continuous/broken
    influence_in: float = 0.33
    influence_out: float = 0.33
    selected: bool = False

    def __post_init__(self):
        if self.mode not in TANGENT_MODES:
            raise ValueError(f"unknown tangent mode {self.mode!r}")


class KeyTrack:
    """One property's keys plus the graph-editor operations on them."""

    def __init__(self, keys: Iterable[Key] | None = None):
        self.keys: list[Key] = sorted(keys or [], key=lambda k: k.time)

    def __len__(self) -> int:
        return len(self.keys)

    # -- basic editing ------------------------------------------------
    def add(self, time: float, value: float | None = None,
            mode: str = "auto") -> Key:
        if value is None:
            value = self.value_at(time) if self.keys else 0.0
        existing = self.key_at(time)
        if existing is not None:
            existing.value = value
            return existing
        key = Key(time, value, mode=mode)
        self.keys.append(key)
        self.keys.sort(key=lambda k: k.time)
        return key

    def key_at(self, time: float, eps: float = 1e-9) -> Key | None:
        return next((k for k in self.keys
                     if abs(k.time - time) <= eps), None)

    def delete_selected(self) -> int:
        before = len(self.keys)
        self.keys = [k for k in self.keys if not k.selected]
        return before - len(self.keys)

    def select(self, times: Iterable[float] | None = None,
               additive: bool = False) -> list[Key]:
        if not additive:
            for k in self.keys:
                k.selected = False
        if times is None:
            for k in self.keys:
                k.selected = True
        else:
            wanted = set(times)
            for k in self.keys:
                if any(abs(k.time - t) <= 1e-9 for t in wanted):
                    k.selected = True
        return self.selected()

    def selected(self) -> list[Key]:
        return [k for k in self.keys if k.selected]

    def _targets(self, keys: list[Key] | None) -> list[Key]:
        if keys is not None:
            return keys
        sel = self.selected()
        return sel if sel else list(self.keys)

    # -- evaluation ---------------------------------------------------
    def value_at(self, time: float) -> float:
        if not self.keys:
            return 0.0
        if time <= self.keys[0].time:
            return self.keys[0].value
        if time >= self.keys[-1].time:
            return self.keys[-1].value
        for a, b in zip(self.keys, self.keys[1:]):
            if a.time <= time <= b.time:
                if a.mode == "hold":
                    return a.value
                u = (time - a.time) / (b.time - a.time)
                if a.mode == "linear":
                    e = u
                else:
                    e = bezier_ease(a.ease_out, u)
                return a.value + (b.value - a.value) * e
        return self.keys[-1].value  # pragma: no cover

    def sample(self, start: float, end: float,
               fps: float) -> list[tuple[float, float]]:
        n = max(1, round((end - start) * fps))
        return [(start + i / fps, self.value_at(start + i / fps))
                for i in range(n + 1)]

    # -- tangent / easing operations ----------------------------------
    def set_tangent_mode(self, mode: str,
                         keys: list[Key] | None = None) -> None:
        if mode not in TANGENT_MODES:
            raise ValueError(f"unknown tangent mode {mode!r}")
        for key in self._targets(keys):
            key.mode = mode
            if mode == "auto":
                key.ease_out = EASING_PRESETS["ease_in_out"]
                key.influence_in = key.influence_out = 0.33

    def apply_easing(self, preset: str,
                     keys: list[Key] | None = None) -> None:
        """Apply an easing preset to segments leaving target keys."""
        if preset not in EASING_PRESETS:
            raise ValueError(f"unknown easing preset {preset!r} "
                             f"(have {sorted(EASING_PRESETS)})")
        for key in self._targets(keys):
            key.ease_out = EASING_PRESETS[preset]
            if key.mode in ("hold", "linear"):
                key.mode = "auto"

    def drag_handle(self, key: Key, side: str,
                    influence: float, slope: float) -> None:
        """Drag a bezier handle: set influence + slope on one side.

        The slope is encoded into the segment's bezier y control
        point (y1 for out, y2 for in) relative to the value delta, so
        sampling reflects the drag.  In continuous mode the opposite
        handle mirrors the slope; in broken mode it is untouched.
        """
        if side not in ("in", "out"):
            raise ValueError("side must be 'in' or 'out'")
        influence = min(1.0, max(0.01, influence))
        idx = self.keys.index(key)
        x1, y1, x2, y2 = key.ease_out
        if side == "out":
            key.influence_out = influence
            nxt = self.keys[idx + 1] if idx + 1 < len(self.keys) else None
            dv = (nxt.value - key.value) if nxt else 1.0
            span = (nxt.time - key.time) if nxt else 1.0
            # bezier y1 such that initial slope == slope (dv per sec):
            # dy/du at 0 = 3*y1*dv_total, du/dt = 1/span (x1=infl/3
            # approx) -> keep it simple and exact at influence 1/3.
            y1 = (slope * span / dv) * influence if dv != 0 else y1
            key.ease_out = (influence, y1, x2, y2)
            if key.mode == "continuous":
                key.influence_in = influence
        else:
            key.influence_in = influence
            prev = self.keys[idx - 1] if idx > 0 else None
            if prev is not None:
                dv = key.value - prev.value
                span = key.time - prev.time
                px1, py1, px2, py2 = prev.ease_out
                py2 = 1.0 - (slope * span / dv) * influence \
                    if dv != 0 else py2
                prev.ease_out = (px1, py1, 1.0 - influence, py2)
            if key.mode == "continuous":
                key.influence_out = influence
                self.drag_handle(key, "out", influence, slope)
        if key.mode == "auto":
            key.mode = "broken"

    def easy_ease(self, keys: list[Key] | None = None) -> None:
        """AE F9: ease both sides of target keys (influence 33%)."""
        for key in self._targets(keys):
            key.mode = "auto"
            key.ease_out = EASING_PRESETS["ease_in_out"]
            key.influence_in = key.influence_out = 0.33
        # incoming segment of each target also eases out smoothly
        targets = set(id(k) for k in self._targets(keys))
        for prev, key in zip(self.keys, self.keys[1:]):
            if id(key) in targets:
                x1, y1, _x2, _y2 = prev.ease_out
                prev.ease_out = (x1, y1, 0.58, 1.0)

    # -- time operations ----------------------------------------------
    def offset(self, dt: float, keys: list[Key] | None = None,
               ripple: bool = False) -> None:
        """Shift target keys in time; ripple also shifts every key
        after the earliest target (timeline ripple edit)."""
        targets = self._targets(keys)
        if ripple and targets:
            start = min(k.time for k in targets)
            targets = [k for k in self.keys if k.time >= start - 1e-9]
        for key in targets:
            key.time += dt
        self.keys.sort(key=lambda k: k.time)
        self._dedupe()

    def stagger(self, step: float, keys: list[Key] | None = None,
                order: str = "time") -> None:
        """Offset each target key by index * step (cascade edit)."""
        targets = list(self._targets(keys))
        if order == "time":
            targets.sort(key=lambda k: k.time)
        elif order == "value":
            targets.sort(key=lambda k: k.value)
        elif order == "reverse":
            targets.sort(key=lambda k: -k.time)
        else:
            raise ValueError(f"unknown stagger order {order!r}")
        for i, key in enumerate(targets):
            key.time += i * step
        self.keys.sort(key=lambda k: k.time)
        self._dedupe()

    def scale_time(self, factor: float, anchor: float | None = None,
                   keys: list[Key] | None = None) -> None:
        """Stretch/compress target keys about an anchor time."""
        if factor <= 0:
            raise ValueError("factor must be positive")
        targets = self._targets(keys)
        if anchor is None:
            anchor = min((k.time for k in targets), default=0.0)
        for key in targets:
            key.time = anchor + (key.time - anchor) * factor
        self.keys.sort(key=lambda k: k.time)
        self._dedupe()

    def reverse(self, keys: list[Key] | None = None) -> None:
        """Mirror target keys in time within their span (values and
        easings travel with their keys; segment easings swap sides
        approximately by reversing control points)."""
        targets = sorted(self._targets(keys), key=lambda k: k.time)
        if len(targets) < 2:
            return
        t0, t1 = targets[0].time, targets[-1].time
        for key in targets:
            key.time = t0 + (t1 - key.time)
            x1, y1, x2, y2 = key.ease_out
            key.ease_out = (1 - x2, 1 - y2, 1 - x1, 1 - y1)
            key.influence_in, key.influence_out = \
                key.influence_out, key.influence_in
        self.keys.sort(key=lambda k: k.time)

    def quantize(self, fps: float,
                 keys: list[Key] | None = None) -> None:
        """Snap target key times to frame boundaries."""
        if fps <= 0:
            raise ValueError("fps must be positive")
        for key in self._targets(keys):
            key.time = round(key.time * fps) / fps
        self.keys.sort(key=lambda k: k.time)
        self._dedupe()

    def distribute(self, keys: list[Key] | None = None) -> None:
        """Space target keys evenly between first and last."""
        targets = sorted(self._targets(keys), key=lambda k: k.time)
        if len(targets) < 3:
            return
        t0, t1 = targets[0].time, targets[-1].time
        for i, key in enumerate(targets):
            key.time = t0 + (t1 - t0) * i / (len(targets) - 1)

    # -- value operations ---------------------------------------------
    def offset_values(self, dv: float,
                      keys: list[Key] | None = None) -> None:
        for key in self._targets(keys):
            key.value += dv

    def scale_values(self, factor: float, centre: float = 0.0,
                     keys: list[Key] | None = None) -> None:
        for key in self._targets(keys):
            key.value = centre + (key.value - centre) * factor

    def mirror_values(self, centre: float | None = None,
                      keys: list[Key] | None = None) -> None:
        targets = self._targets(keys)
        if centre is None:
            values = [k.value for k in targets]
            centre = (min(values) + max(values)) / 2 if values else 0.0
        for key in targets:
            key.value = 2 * centre - key.value

    def _dedupe(self) -> None:
        """After time transforms, colliding keys keep the later one."""
        seen: dict[float, Key] = {}
        for key in self.keys:
            seen[round(key.time, 9)] = key
        self.keys = sorted(seen.values(), key=lambda k: k.time)

    def to_dict(self) -> dict:
        return {"keys": [{"time": k.time, "value": k.value,
                          "mode": k.mode, "ease_out": list(k.ease_out),
                          "influence_in": k.influence_in,
                          "influence_out": k.influence_out}
                         for k in self.keys]}

    @classmethod
    def from_dict(cls, data: dict) -> "KeyTrack":
        return cls([Key(time=k["time"], value=k["value"],
                        mode=k.get("mode", "auto"),
                        ease_out=tuple(k.get("ease_out",
                                             EASING_PRESETS["ease_in_out"])),
                        influence_in=k.get("influence_in", 0.33),
                        influence_out=k.get("influence_out", 0.33))
                    for k in data.get("keys", [])])


def stagger_tracks(tracks: list[KeyTrack], step: float) -> None:
    """Cascade whole tracks (layer stagger): track i shifts by i*step."""
    for i, track in enumerate(tracks):
        if i:
            track.offset(i * step, keys=list(track.keys))


# ------------------------------------------------------------ graph view

@dataclass
class GraphView:
    """Data<->screen transform for the graph editor canvas."""
    t_min: float = 0.0
    t_max: float = 10.0
    v_min: float = -1.0
    v_max: float = 1.0
    width_px: float = 800.0
    height_px: float = 400.0

    def to_screen(self, time: float, value: float) -> tuple[float, float]:
        x = (time - self.t_min) / (self.t_max - self.t_min) \
            * self.width_px
        y = self.height_px - (value - self.v_min) \
            / (self.v_max - self.v_min) * self.height_px
        return (x, y)

    def to_data(self, x: float, y: float) -> tuple[float, float]:
        time = self.t_min + x / self.width_px * (self.t_max - self.t_min)
        value = self.v_min + (self.height_px - y) / self.height_px \
            * (self.v_max - self.v_min)
        return (time, value)

    def pan(self, dx_px: float, dy_px: float) -> None:
        dt = -dx_px / self.width_px * (self.t_max - self.t_min)
        dv = dy_px / self.height_px * (self.v_max - self.v_min)
        self.t_min += dt
        self.t_max += dt
        self.v_min += dv
        self.v_max += dv

    def zoom(self, factor: float, centre_px: tuple[float, float]) -> None:
        """Zoom about a screen point (the data under it stays put)."""
        if factor <= 0:
            raise ValueError("factor must be positive")
        ct, cv = self.to_data(*centre_px)
        self.t_min = ct - (ct - self.t_min) / factor
        self.t_max = ct + (self.t_max - ct) / factor
        self.v_min = cv - (cv - self.v_min) / factor
        self.v_max = cv + (self.v_max - cv) / factor

    def fit(self, track: KeyTrack, pad: float = 0.1) -> None:
        if not track.keys:
            return
        times = [k.time for k in track.keys]
        samples = track.sample(min(times), max(times), 120) \
            if max(times) > min(times) else [(times[0],
                                              track.keys[0].value)]
        values = [v for _t, v in samples]
        t_span = max(1e-6, max(times) - min(times))
        v_span = max(1e-6, max(values) - min(values))
        self.t_min = min(times) - t_span * pad
        self.t_max = max(times) + t_span * pad
        self.v_min = min(values) - v_span * pad
        self.v_max = max(values) + v_span * pad

    def hit_test(self, track: KeyTrack, x: float, y: float,
                 radius_px: float = 8.0) -> Key | None:
        best, best_d = None, radius_px
        for key in track.keys:
            kx, ky = self.to_screen(key.time, key.value)
            d = math.hypot(kx - x, ky - y)
            if d <= best_d:
                best, best_d = key, d
        return best


# -------------------------------------------------------------- shortcuts

_MOD_ALIASES = {"cmd": "meta", "command": "meta", "⌘": "meta",
                "ctrl": "control", "ctl": "control", "⌃": "control",
                "alt": "option", "⌥": "option", "shift": "shift",
                "⇧": "shift", "meta": "meta", "control": "control",
                "option": "option"}
_MOD_ORDER = ["control", "option", "shift", "meta"]
_KEY_ALIASES = {"esc": "escape", "del": "delete", "return": "enter",
                "spacebar": "space", " ": "space"}


def normalize_chord(chord: str) -> str:
    """Canonical chord: modifiers sorted, aliases folded, key lowered.

    ``"Shift+Cmd+K"`` and ``"⌘+⇧+k"`` both become ``"shift+meta+k"``.
    """
    parts = [p.strip().lower() for p in chord.replace(" ", "+")
             .split("+") if p.strip()]
    if not parts:
        raise ValueError("empty chord")
    mods, key = [], None
    for part in parts:
        if part in _MOD_ALIASES:
            mod = _MOD_ALIASES[part]
            if mod not in mods:
                mods.append(mod)
        elif key is None:
            key = _KEY_ALIASES.get(part, part)
        else:
            raise ValueError(f"chord {chord!r} has two keys")
    if key is None:
        raise ValueError(f"chord {chord!r} has no key")
    mods.sort(key=_MOD_ORDER.index)
    return "+".join(mods + [key])


@dataclass
class Binding:
    action: str
    chord: str
    context: str = "global"       # global|timeline|graph|preview


DEFAULT_BINDINGS: list[Binding] = [
    Binding("play_pause", "space", "global"),
    Binding("add_keyframe", "k", "timeline"),
    Binding("easy_ease", "f9", "graph"),
    Binding("hold_keyframe", "cmd+shift+h", "graph"),
    Binding("linear_keyframe", "cmd+shift+l", "graph"),
    Binding("stagger_selected", "cmd+shift+s", "timeline"),
    Binding("offset_keys", "alt+left", "graph"),
    Binding("offset_keys_right", "alt+right", "graph"),
    Binding("delete_selected", "delete", "graph"),
    Binding("select_all_keys", "cmd+a", "graph"),
    Binding("fit_graph", "cmd+shift+f", "graph"),
    Binding("zoom_graph_in", "=", "graph"),
    Binding("zoom_graph_out", "-", "graph"),
    Binding("next_keyframe", "j", "timeline"),
    Binding("prev_keyframe", "shift+j", "timeline"),
    Binding("split_layer", "cmd+shift+d", "timeline"),
    Binding("duplicate_layer", "cmd+d", "timeline"),
    Binding("undo", "cmd+z", "global"),
    Binding("redo", "cmd+shift+z", "global"),
    Binding("save_project", "cmd+s", "global"),
]


class ShortcutMap:
    """Context-scoped shortcut bindings with conflict detection.

    A chord may repeat across contexts (graph vs timeline) but not
    within one context, and a global binding shadows the same chord
    everywhere — that is reported as a conflict too.
    """

    def __init__(self, bindings: Iterable[Binding] | None = None):
        self.bindings: list[Binding] = []
        for b in (DEFAULT_BINDINGS if bindings is None else bindings):
            self.bind(b.action, b.chord, b.context, replace=True)

    def bind(self, action: str, chord: str, context: str = "global",
             replace: bool = False) -> Binding:
        chord = normalize_chord(chord)
        conflicts = self.conflicts_for(chord, context,
                                       ignore_action=action)
        if conflicts and not replace:
            raise ValueError(
                f"{chord} in {context} already bound to "
                f"{[c.action for c in conflicts]}")
        self.bindings = [b for b in self.bindings
                         if not (b.action == action
                                 and b.context == context)]
        if replace:
            self.bindings = [b for b in self.bindings
                             if b not in conflicts]
        binding = Binding(action, chord, context)
        self.bindings.append(binding)
        return binding

    def unbind(self, action: str, context: str = "global") -> bool:
        before = len(self.bindings)
        self.bindings = [b for b in self.bindings
                         if not (b.action == action
                                 and b.context == context)]
        return len(self.bindings) < before

    def conflicts_for(self, chord: str, context: str,
                      ignore_action: str | None = None
                      ) -> list[Binding]:
        chord = normalize_chord(chord)
        out = []
        for b in self.bindings:
            if b.chord != chord or b.action == ignore_action:
                continue
            if b.context == context or b.context == "global" \
                    or context == "global":
                out.append(b)
        return out

    def all_conflicts(self) -> list[tuple[Binding, Binding]]:
        pairs = []
        for i, a in enumerate(self.bindings):
            for b in self.bindings[i + 1:]:
                if a.chord == b.chord and (a.context == b.context
                                           or "global" in
                                           (a.context, b.context)):
                    pairs.append((a, b))
        return pairs

    def dispatch(self, chord: str, context: str = "global"
                 ) -> str | None:
        """Resolve a pressed chord: context binding wins over global."""
        chord = normalize_chord(chord)
        fallback = None
        for b in self.bindings:
            if b.chord != chord:
                continue
            if b.context == context:
                return b.action
            if b.context == "global":
                fallback = b.action
        return fallback

    def chord_for(self, action: str,
                  context: str = "global") -> str | None:
        for b in self.bindings:
            if b.action == action and b.context == context:
                return b.chord
        return None

    def to_dict(self) -> dict:
        return {"bindings": [{"action": b.action, "chord": b.chord,
                              "context": b.context}
                             for b in self.bindings]}

    @classmethod
    def from_dict(cls, data: dict) -> "ShortcutMap":
        return cls([Binding(b["action"], b["chord"],
                            b.get("context", "global"))
                    for b in data.get("bindings", [])])
