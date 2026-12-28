"""AE text animator core + track-matte / mask-feather numerics.

Pure Python reference implementation (standard library only), in the same
spirit as editor/foundation/ae.py: the arithmetic is real (selector
falloff shapes, deterministic value noise, colour blending, signed
distance feathering) so a host patch can mirror it in Kotlin/C++.

Text animators
--------------
An Animator pairs selectors with animator properties.  Each selector
produces a per-character amount in percent (AE's model: 100% = the
animator property applies in full).  Selectors inside one animator
combine multiplicatively, which is how the common Range + Wiggly pairing
behaves (wiggle only inside the range); separate animators accumulate:

    position / rotation / tracking   additive, scaled by amount
    scale                            multiplicative (percent)
    opacity                          blended toward the animator value
    fill colour                      blended toward the animator colour

evaluate(text, animators, t) returns one CharTransform per character.

Track mattes and mask feather
-----------------------------
matte_factor / apply_track_matte extend foundation/ae.py's
apply_track_matte with AE's display names ("Alpha Matte", "Luma Matte
Inverted", ...) and flat pixel lists.  feather_alpha gives the numeric
falloff for a signed distance to a mask edge (negative = inside), and
mask_alpha evaluates a polygon mask at a point.

Limits (explicit)
-----------------
* No text rendering, glyph shaping, font metrics, kerning, ligatures or
  line breaking here -- that is the host's job.  This module only computes
  per-character transforms; the host lays out and draws the glyphs.
* Tracking is converted with tracking_px = tracking / 1000 * font_size
  (AE tracking units are 1/1000 em); without real font metrics that is
  exact only for the em size the host passes in.
* Wiggly noise is a deterministic value-noise approximation, not AE's
  proprietary noise field; amounts stay inside [min_amount, max_amount]
  and repeat exactly for the same seed, but will not match AE frame for
  frame.
* Expression selectors accept a callable, or a small arithmetic string
  over textIndex / textTotal / time / char with min/max/abs/sin/cos/
  sqrt/floor/ceil -- not the full AE expression language.
* Based-on words/lines splits on whitespace/newlines only; AE's
  paragraph-aware grouping is host layout territory.
"""
from __future__ import annotations

import ast
import math
import random
from dataclasses import dataclass, field

__all__ = [
    "RangeSelector", "WigglySelector", "ExpressionSelector",
    "AnimatorProperties", "Animator", "CharTransform", "evaluate",
    "normalize_matte_mode", "matte_factor", "apply_track_matte",
    "feather_alpha", "signed_distance_to_polygon", "mask_alpha",
]


def _clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def _smoothstep(x):
    x = _clamp(x)
    return x * x * (3.0 - 2.0 * x)


# --------------------------------------------------------------------------
# Character units (based-on grouping)
# --------------------------------------------------------------------------
def _units(text, based_on):
    """Per-character (unit_index, unit_total).  based_on: characters |
    words | lines.  Whitespace belongs to the preceding word's unit in
    AE-like fashion: it takes the index of the word it follows (or the
    next word at the start), so a word selection moves its trailing
    space with it."""
    n = len(text)
    if based_on == "characters":
        return [(i, n) for i in range(n)]
    if based_on == "lines":
        lines = text.split("\n")
        out = []
        for li, line in enumerate(lines):
            out.extend([(li, len(lines))] * (len(line) + (1 if li < len(lines) - 1 else 0)))
        return out
    if based_on == "words":
        # word id per character; -1 for whitespace, resolved afterwards
        ids = []
        word = -1
        in_word = False
        for ch in text:
            if ch.isspace():
                in_word = False
                ids.append(-1)
            else:
                if not in_word:
                    word += 1
                    in_word = True
                ids.append(word)
        total = word + 1
        last = 0
        for i, wid in enumerate(ids):
            if wid >= 0:
                last = wid
            else:
                ids[i] = last
        return [(wid, total) for wid in ids]
    raise ValueError(f"unknown based_on {based_on!r}")


# --------------------------------------------------------------------------
# Selectors: amount(index, text, t) -> percent (100 = full)
# --------------------------------------------------------------------------
_SHAPES = ("square", "ramp_up", "ramp_down", "triangle", "round", "smooth")


@dataclass
class RangeSelector:
    """AE Range Selector.  start/end/offset are percent of the unit total
    (units='percent') or unit indices (units='index').  The window
    [start+offset, end+offset] selects; `shape` is the falloff inside it;
    ease_low/ease_high (percent) soften the low/high ends of the shape."""
    start: float = 0.0
    end: float = 100.0
    offset: float = 0.0
    units: str = "percent"          # percent | index
    shape: str = "square"
    based_on: str = "characters"    # characters | words | lines
    ease_low: float = 0.0           # percent
    ease_high: float = 0.0          # percent
    randomize_order: bool = False
    seed: int = 0
    amount: float = 100.0           # selector Amount (percent)

    def __post_init__(self):
        if self.shape not in _SHAPES:
            raise ValueError(f"unknown range shape {self.shape!r}")
        if self.units not in ("percent", "index"):
            raise ValueError(f"unknown range units {self.units!r}")

    def _shape_value(self, x):
        """Falloff at normalised window position x in [0, 1]."""
        # Ease low/high soften the window ends by blending the position
        # toward a smoothstep curve (monotonic, endpoints fixed).
        ease = _clamp((self.ease_low + self.ease_high) / 200.0)
        if ease:
            x = x + (_smoothstep(x) - x) * ease
        if self.shape == "square":
            return 1.0
        if self.shape == "ramp_up":
            return x
        if self.shape == "ramp_down":
            return 1.0 - x
        if self.shape == "triangle":
            return 1.0 - abs(2.0 * x - 1.0)
        if self.shape == "round":
            return math.sin(math.pi * x)
        # smooth: smootherstep up then down
        u = 1.0 - abs(2.0 * x - 1.0)
        return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)

    def amounts(self, text, t=0.0):
        units = _units(text, self.based_on)
        total = units[0][1] if units else 0
        if total == 0:
            return [0.0] * len(text)
        order = list(range(total))
        if self.randomize_order:
            random.Random(self.seed).shuffle(order)
        rank = {unit: r for r, unit in enumerate(order)}
        lo = self.start + self.offset
        hi = self.end + self.offset
        if hi < lo:
            lo, hi = hi, lo
        out = []
        for unit_index, _ in units:
            r = rank[unit_index]
            # position of this unit's centre, in selector units
            pos = (r + 0.5) / total * 100.0 if self.units == "percent" else float(r)
            if pos < lo or pos > hi:
                out.append(0.0)
            elif hi == lo:
                out.append(self.amount)
            else:
                out.append(self.amount * self._shape_value((pos - lo) / (hi - lo)))
        return out


def _hash2(seed, ix, iy):
    """Deterministic lattice hash -> [0, 1)."""
    h = (seed * 374761393 + ix * 668265263 + iy * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0x1000000


def _value_noise(seed, x, y):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    sx, sy = _smoothstep(fx), _smoothstep(fy)
    a = _hash2(seed, ix, iy)
    b = _hash2(seed, ix + 1, iy)
    c = _hash2(seed, ix, iy + 1)
    d = _hash2(seed, ix + 1, iy + 1)
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy


@dataclass
class WigglySelector:
    """AE Wiggly Selector: per-character amount wandering between
    min_amount and max_amount (percent).  correlation 100% = every
    character gets the same amount; 0% = independent.  Deterministic for
    a given seed (approximation of AE's noise, see module limits)."""
    max_amount: float = 100.0
    min_amount: float = 0.0
    wiggles_per_second: float = 2.0
    correlation: float = 50.0       # percent
    temporal_phase: float = 0.0     # degrees
    spatial_phase: float = 0.0      # degrees
    seed: int = 0
    based_on: str = "characters"

    def amounts(self, text, t=0.0):
        units = _units(text, self.based_on)
        spread = 1.0 - _clamp(self.correlation / 100.0)
        time_axis = t * self.wiggles_per_second + self.temporal_phase / 360.0
        out = []
        for unit_index, _ in units:
            # correlation blends the spatial coordinate toward a shared one
            x = unit_index * spread + self.spatial_phase / 360.0
            n = _value_noise(self.seed, x, time_axis)
            out.append(self.min_amount + (self.max_amount - self.min_amount) * n)
        return out


_EXPR_FUNCS = {
    "min": min, "max": max, "abs": abs, "sin": math.sin, "cos": math.cos,
    "sqrt": math.sqrt, "floor": math.floor, "ceil": math.ceil,
}


def _eval_expr(node, env):
    if isinstance(node, ast.Expression):
        return _eval_expr(node.body, env)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError("only numeric constants in expression selector")
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise ValueError(f"unknown name {node.id!r} in expression selector")
    if isinstance(node, ast.BinOp):
        a, b = _eval_expr(node.left, env), _eval_expr(node.right, env)
        op = node.op
        if isinstance(op, ast.Add):
            return a + b
        if isinstance(op, ast.Sub):
            return a - b
        if isinstance(op, ast.Mult):
            return a * b
        if isinstance(op, ast.Div):
            return a / b
        if isinstance(op, ast.Mod):
            return a % b
        if isinstance(op, ast.Pow):
            return a ** b
        raise ValueError(f"unsupported operator {type(op).__name__}")
    if isinstance(node, ast.UnaryOp):
        v = _eval_expr(node.operand, env)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return v
        raise ValueError("unsupported unary operator")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _EXPR_FUNCS.get(node.func.id)
        if fn is None:
            raise ValueError(f"unsupported function {node.func.id!r}")
        return float(fn(*[_eval_expr(a, env) for a in node.args]))
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        a = _eval_expr(node.left, env)
        b = _eval_expr(node.comparators[0], env)
        op = node.ops[0]
        result = {ast.Lt: a < b, ast.LtE: a <= b, ast.Gt: a > b,
                  ast.GtE: a >= b, ast.Eq: a == b, ast.NotEq: a != b}[type(op)]
        return 100.0 if result else 0.0
    raise ValueError(f"unsupported expression element {type(node).__name__}")


@dataclass
class ExpressionSelector:
    """AE Expression Selector.  `expression` is either a callable
    fn(index, total, t, char) -> amount percent, or an arithmetic string
    over textIndex (1-based, as in AE), textTotal, time and amount
    (the incoming 100), e.g. "textIndex % 2 == 0 ? ..." is NOT supported;
    use "(textIndex % 2) * 100"."""
    expression: object = "100"
    based_on: str = "characters"

    def amounts(self, text, t=0.0):
        units = _units(text, self.based_on)
        total = units[0][1] if units else 0
        tree = None
        if isinstance(self.expression, str):
            tree = ast.parse(self.expression, mode="eval")
        out = []
        for i, ch in enumerate(text):
            unit_index = units[i][0]
            if callable(self.expression):
                out.append(float(self.expression(unit_index, total, t, ch)))
            else:
                env = {"textIndex": float(unit_index + 1),
                       "textTotal": float(total), "time": float(t),
                       "amount": 100.0, "pi": math.pi}
                out.append(float(_eval_expr(tree, env)))
        return out


# --------------------------------------------------------------------------
# Animator
# --------------------------------------------------------------------------
@dataclass
class AnimatorProperties:
    """Animator property values at 100% amount.  None = property absent
    from this animator (AE only applies properties that were added)."""
    position: tuple | None = None       # (x, y) or (x, y, z) px offset
    scale: tuple | None = None          # (x, y) percent, 100 = identity
    rotation: float | None = None       # degrees
    opacity: float | None = None        # percent, blended from 100
    tracking: float | None = None       # 1/1000 em, additive advance
    fill_color: tuple | None = None     # (r, g, b) or (r, g, b, a), 0..1


@dataclass
class Animator:
    properties: AnimatorProperties = field(default_factory=AnimatorProperties)
    selectors: list = field(default_factory=lambda: [RangeSelector()])
    name: str = "Animator"

    def amounts(self, text, t=0.0):
        """Combined per-character amount percent (selectors multiply)."""
        combined = [100.0] * len(text)
        for selector in self.selectors:
            for i, amount in enumerate(selector.amounts(text, t)):
                combined[i] *= amount / 100.0
        return combined


@dataclass
class CharTransform:
    index: int
    char: str
    position_offset: tuple = (0.0, 0.0)     # px, added to glyph origin
    scale: tuple = (100.0, 100.0)           # percent
    rotation: float = 0.0                   # degrees
    opacity: float = 100.0                  # percent
    tracking_offset: float = 0.0            # px of extra advance after glyph
    fill_color: tuple | None = None         # (r, g, b, a) 0..1, None = base
    amounts: tuple = ()                     # per-animator amount percent


def evaluate(text, animators, t=0.0, *, font_size=100.0, base_fill=None):
    """Per-character transforms for `text` under `animators` at time t.

    font_size (px) converts tracking (1/1000 em) to px.  base_fill is the
    text layer's fill colour (r, g, b[, a]) that fill-colour animators
    blend from; without it a fill animator blends from transparent black
    only in proportion to its amount and the result is reported as-is.
    """
    animators = list(animators)
    per_animator = [a.amounts(text, t) for a in animators]
    base = None
    if base_fill is not None:
        base = tuple(base_fill) + (1.0,) * (4 - len(base_fill))
    out = []
    for i, ch in enumerate(text):
        pos = [0.0, 0.0]
        scale = [100.0, 100.0]
        rotation = 0.0
        opacity = 100.0
        tracking_px = 0.0
        fill = base
        amounts = []
        for animator, animator_amounts in zip(animators, per_animator):
            amount = animator_amounts[i]
            amounts.append(amount)
            k = amount / 100.0
            props = animator.properties
            if props.position is not None:
                pos[0] += props.position[0] * k
                pos[1] += props.position[1] * k
            if props.scale is not None:
                # AE interpolates scale from 100% toward the animator value
                scale[0] *= (100.0 + (props.scale[0] - 100.0) * k) / 100.0
                scale[1] *= (100.0 + (props.scale[1] - 100.0) * k) / 100.0
            if props.rotation is not None:
                rotation += props.rotation * k
            if props.opacity is not None:
                opacity = opacity + (props.opacity - opacity) * _clamp(k, 0.0, 1.0) \
                    if k >= 0 else opacity + (props.opacity - 100.0) * k
            if props.tracking is not None:
                tracking_px += props.tracking * k / 1000.0 * font_size
            if props.fill_color is not None:
                target = tuple(props.fill_color) + (1.0,) * (4 - len(props.fill_color))
                start = fill if fill is not None else (0.0, 0.0, 0.0, 0.0)
                kk = _clamp(k, 0.0, 1.0)
                fill = tuple(s + (tg - s) * kk for s, tg in zip(start, target))
        out.append(CharTransform(
            index=i, char=ch,
            position_offset=(pos[0], pos[1]),
            scale=(scale[0], scale[1]),
            rotation=rotation,
            opacity=opacity,
            tracking_offset=tracking_px,
            fill_color=fill,
            amounts=tuple(amounts),
        ))
    return out


# --------------------------------------------------------------------------
# Track mattes (extension of foundation/ae.py apply_track_matte)
# --------------------------------------------------------------------------
_MATTE_ALIASES = {
    "alpha": "alpha", "alpha_matte": "alpha",
    "alpha_inverted": "alpha_inverted", "alpha_inverted_matte": "alpha_inverted",
    "alpha_matte_inverted": "alpha_inverted",
    "luma": "luma", "luma_matte": "luma",
    "luma_inverted": "luma_inverted", "luma_inverted_matte": "luma_inverted",
    "luma_matte_inverted": "luma_inverted",
    "no_track_matte": "none", "none": "none",
}


def normalize_matte_mode(mode):
    """Accept AE display names ('Alpha Matte', 'Luma Matte Inverted'),
    foundation names ('alpha_inverted') and return the canonical mode:
    alpha | alpha_inverted | luma | luma_inverted | none."""
    key = str(mode).strip().lower().replace(" ", "_").replace("-", "_")
    if key not in _MATTE_ALIASES:
        raise ValueError(f"unknown track matte mode {mode!r}")
    return _MATTE_ALIASES[key]


def matte_factor(matte_pixel, mode):
    """Alpha multiplier 0..1 from one matte pixel (r, g, b, a) 0..1.
    Luma is Rec.709 of the matte RGB premultiplied by matte alpha, as in
    AE; inverted modes return 1 - factor."""
    mode = normalize_matte_mode(mode)
    if mode == "none":
        return 1.0
    r, g, b, a = matte_pixel
    if mode.startswith("alpha"):
        f = a
    else:
        f = (0.2126 * r + 0.7152 * g + 0.0722 * b) * a
    if mode.endswith("inverted"):
        f = 1.0 - f
    return _clamp(f)


def apply_track_matte(pixels, matte_pixels, mode):
    """Multiply pixel alpha by the matte factor.  Accepts rows of
    (r, g, b, a) tuples (foundation layout) or a flat list of tuples;
    returns the same shape.  RGB is left untouched (straight alpha)."""
    mode = normalize_matte_mode(mode)
    if pixels and isinstance(pixels[0], (list, tuple)) and pixels[0] \
            and isinstance(pixels[0][0], (int, float)):
        return [(r, g, b, a * matte_factor(m, mode))
                for (r, g, b, a), m in zip(pixels, matte_pixels)]
    return [[(r, g, b, a * matte_factor(m, mode))
             for (r, g, b, a), m in zip(row, mrow)]
            for row, mrow in zip(pixels, matte_pixels)]


# --------------------------------------------------------------------------
# Mask feather numerics
# --------------------------------------------------------------------------
def feather_alpha(distance, feather, *, expansion=0.0, inverted=False,
                  opacity=1.0, profile="smoothstep"):
    """Mask alpha for a signed distance to the mask edge (px, negative
    inside).  The feather is centred on the (expanded) edge: alpha is
    0.5 exactly on the edge, 1 at feather/2 inside, 0 at feather/2
    outside -- matching foundation MaskPath.alpha_at.  profile:
    smoothstep (AE-like default here) | linear | gaussian (sigma =
    feather/4, so the falloff is ~98% complete across the feather)."""
    d = distance - expansion
    if feather <= 0:
        a = 1.0 if d <= 0 else 0.0
    elif profile == "linear":
        a = _clamp(0.5 - d / feather)
    elif profile == "smoothstep":
        a = _smoothstep(0.5 - d / feather)
    elif profile == "gaussian":
        sigma = feather / 4.0
        a = 0.5 * math.erfc(d / (sigma * math.sqrt(2.0)))
    else:
        raise ValueError(f"unknown feather profile {profile!r}")
    if inverted:
        a = 1.0 - a
    return a * opacity


def signed_distance_to_polygon(point, polygon):
    """Signed distance to a closed polygon outline, negative inside."""
    px, py = point
    best = math.inf
    n = len(polygon)
    inside = False
    for i in range(n):
        ax, ay = polygon[i]
        bx, by = polygon[(i + 1) % n]
        abx, aby = bx - ax, by - ay
        denom = abx * abx + aby * aby
        u = 0.0 if denom == 0 else _clamp(((px - ax) * abx + (py - ay) * aby) / denom)
        best = min(best, math.hypot(px - (ax + abx * u), py - (ay + aby * u)))
        if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return -best if inside else best


def mask_alpha(point, polygon, feather=0.0, *, expansion=0.0,
               inverted=False, opacity=1.0, profile="smoothstep"):
    """Feathered mask alpha at a point for a polygon mask."""
    return feather_alpha(signed_distance_to_polygon(point, polygon), feather,
                         expansion=expansion, inverted=inverted,
                         opacity=opacity, profile=profile)
