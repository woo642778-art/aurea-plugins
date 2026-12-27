"""After Effects foundation: compositions, keyframes, expressions,
track mattes, precomps, masks and 3D camera projection.

Pure Python reference implementation (standard library only).  This is the
evaluation core a host patch can mirror in Kotlin/C++: every function here
performs the real arithmetic (bezier solving, affine composition, noise,
perspective division) rather than returning placeholders.

Coordinate conventions follow AE: origin top-left, x right, y down,
z increasing away from the viewer; a default camera sits at z = -zoom
looking along +z.  Scale/opacity are expressed in percent (100 = identity),
rotation in degrees, time in seconds.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

Vec = tuple  # tuple[float, ...]


# --------------------------------------------------------------------------
# small vector helpers (scalar-or-vector broadcasting)
# --------------------------------------------------------------------------
def _is_vec(v):
    return isinstance(v, (list, tuple))


def _lerp(a, b, t):
    if _is_vec(a):
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    return a + (b - a) * t


def _binop(a, b, fn):
    if _is_vec(a) and _is_vec(b):
        if len(a) != len(b):
            raise ValueError(f"dimension mismatch {len(a)} vs {len(b)}")
        return tuple(fn(x, y) for x, y in zip(a, b))
    if _is_vec(a):
        return tuple(fn(x, b) for x in a)
    if _is_vec(b):
        return tuple(fn(a, y) for y in b)
    return fn(a, b)


# --------------------------------------------------------------------------
# Keyframes
# --------------------------------------------------------------------------
@dataclass
class Keyframe:
    time: float
    value: object                      # float or tuple[float, ...]
    interp: str = "linear"             # linear | hold | bezier
    # Bezier handles in (dt, dv) space, relative to this keyframe.
    # out_handle applies to the segment leaving this key; the next key's
    # in_handle (dt <= 0) applies to the same segment from the other end.
    out_handle: tuple | None = None    # (dt, dv) dv scalar-or-vector
    in_handle: tuple | None = None


def _cubic(p0, p1, p2, p3, u):
    w = 1.0 - u
    return (w ** 3 * p0 + 3 * w * w * u * p1
            + 3 * w * u * u * p2 + u ** 3 * p3)


def _solve_bezier_u(x0, x1, x2, x3, x):
    """Invert the cubic bezier x(u) by Newton iteration with bisection
    fallback.  x(u) is monotonic for valid AE handles (x1, x2 in range)."""
    lo, hi, u = 0.0, 1.0, 0.5
    for _ in range(64):
        xu = _cubic(x0, x1, x2, x3, u)
        err = xu - x
        if abs(err) < 1e-12:
            break
        if err > 0:
            hi = u
        else:
            lo = u
        w = 1.0 - u
        dx = 3 * w * w * (x1 - x0) + 6 * w * u * (x2 - x1) + 3 * u * u * (x3 - x2)
        step = u - err / dx if abs(dx) > 1e-12 else (lo + hi) / 2
        u = step if lo < step < hi else (lo + hi) / 2
    return u


class PropertyTrack:
    """One animatable property: static value and/or keyframes."""

    def __init__(self, static=0.0, keyframes=()):
        self.static = static
        self.keyframes = sorted(keyframes, key=lambda k: k.time)
        for a, b in zip(self.keyframes, self.keyframes[1:]):
            if b.time <= a.time:
                raise ValueError("keyframe times must strictly increase")

    def value_at(self, t):
        kfs = self.keyframes
        if not kfs:
            return self.static
        if t <= kfs[0].time:
            return kfs[0].value
        if t >= kfs[-1].time:
            return kfs[-1].value
        # binary search for the segment [kfs[i], kfs[i+1])
        lo, hi = 0, len(kfs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if kfs[mid].time <= t:
                lo = mid
            else:
                hi = mid
        a, b = kfs[lo], kfs[lo + 1]
        if a.interp == "hold":
            return a.value
        span = b.time - a.time
        if a.interp == "linear":
            return _lerp(a.value, b.value, (t - a.time) / span)
        if a.interp == "bezier":
            # Default handles = AE "easy ease"-ish thirds if unspecified.
            out = a.out_handle or (span / 3.0, _binop(b.value, a.value,
                                                      lambda y, x: (y - x) / 3.0))
            inn = b.in_handle or (-span / 3.0, _binop(a.value, b.value,
                                                      lambda x, y: (x - y) / 3.0))
            x1 = a.time + out[0]
            x2 = b.time + inn[0]
            u = _solve_bezier_u(a.time, x1, x2, b.time, t)
            v1 = _binop(a.value, out[1], lambda x, d: x + d)
            v2 = _binop(b.value, inn[1], lambda x, d: x + d)
            if _is_vec(a.value):
                return tuple(_cubic(a.value[i], v1[i], v2[i], b.value[i], u)
                             for i in range(len(a.value)))
            return _cubic(a.value, v1, v2, b.value, u)
        raise ValueError(f"unknown interpolation {a.interp!r}")

    def velocity_at(self, t, eps=1e-4):
        """Numeric derivative (units/second), scalar or vector."""
        return _binop(self.value_at(t + eps), self.value_at(t - eps),
                      lambda x, y: (x - y) / (2 * eps))


def easy_ease(track: PropertyTrack, influence=0.3333):
    """Convert every keyframe of a track to bezier with zero end slopes
    (AE F9 easy ease): handles horizontal in value, `influence` of the
    segment in time.  Returns a new track."""
    kfs = []
    src = track.keyframes
    for i, k in enumerate(src):
        out = inn = None
        if i + 1 < len(src):
            span = src[i + 1].time - k.time
            zero = tuple(0.0 for _ in k.value) if _is_vec(k.value) else 0.0
            out = (span * influence, zero)
        if i > 0:
            span = k.time - src[i - 1].time
            zero = tuple(0.0 for _ in k.value) if _is_vec(k.value) else 0.0
            inn = (-span * influence, zero)
        kfs.append(Keyframe(k.time, k.value, "bezier", out, inn))
    return PropertyTrack(track.static, kfs)


# --------------------------------------------------------------------------
# Composition / layer tree
# --------------------------------------------------------------------------
@dataclass
class Layer:
    name: str
    parent: str | None = None
    source_comp: str | None = None     # precomp source composition name
    in_point: float = 0.0
    out_point: float = math.inf
    start_time: float = 0.0            # source time 0 sits at this comp time
    stretch: float = 1.0               # 2.0 = plays at half speed
    enabled: bool = True
    is_3d: bool = False
    track_matte: tuple | None = None   # (matte_layer_name, mode)
    blend_mode: str = "normal"
    masks: list = field(default_factory=list)
    # transform properties (PropertyTrack or raw static values)
    anchor: object = (0.0, 0.0)
    position: object = (0.0, 0.0)
    scale: object = (100.0, 100.0)
    rotation: object = 0.0
    opacity: object = 100.0
    time_remap: object = None          # PropertyTrack of source seconds

    def prop(self, name, t):
        v = getattr(self, name)
        return v.value_at(t) if isinstance(v, PropertyTrack) else v

    def visible_at(self, t):
        return self.enabled and self.in_point <= t < self.out_point

    def source_time(self, t):
        if self.time_remap is not None:
            return self.time_remap.value_at(t)
        return (t - self.start_time) / self.stretch


@dataclass
class Composition:
    name: str
    width: int = 1920
    height: int = 1080
    fps: float = 30.0
    duration: float = 10.0
    layers: list = field(default_factory=list)   # index 0 = top layer (AE #1)

    def layer(self, name):
        for ly in self.layers:
            if ly.name == name:
                return ly
        raise KeyError(f"no layer {name!r} in {self.name!r}")

    def validate(self):
        names = [ly.name for ly in self.layers]
        if len(set(names)) != len(names):
            raise ValueError(f"duplicate layer names in {self.name!r}")
        known = set(names)
        for ly in self.layers:
            if ly.parent is not None and ly.parent not in known:
                raise ValueError(f"layer {ly.name!r}: unknown parent {ly.parent!r}")
            if ly.track_matte is not None and ly.track_matte[0] not in known:
                raise ValueError(f"layer {ly.name!r}: unknown matte "
                                 f"{ly.track_matte[0]!r}")
            if ly.stretch == 0:
                raise ValueError(f"layer {ly.name!r}: stretch must be non-zero")
        # parent cycle check
        for ly in self.layers:
            seen, cur = set(), ly
            while cur.parent is not None:
                if cur.parent in seen:
                    raise ValueError(f"parent cycle at {ly.name!r}")
                seen.add(cur.parent)
                cur = self.layer(cur.parent)
        return True

    def frame_time(self, frame):
        return frame / self.fps

    def time_to_frame(self, t):
        return int(round(t * self.fps))


# 2D affine matrices as (a, b, c, d, e, f): x' = a x + c y + e, y' = b x + d y + f
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def mat_mul(m, n):
    """m ∘ n (apply n first)."""
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n
    return (a * g + c * h, b * g + d * h,
            a * i + c * j, b * i + d * j,
            a * k + c * l + e, b * k + d * l + f)


def mat_apply(m, p):
    a, b, c, d, e, f = m
    return (a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f)


def layer_local_matrix(layer: Layer, t):
    """T(position) · R(rotation) · S(scale) · T(-anchor)."""
    pos = layer.prop("position", t)
    anc = layer.prop("anchor", t)
    scl = layer.prop("scale", t)
    rot = math.radians(layer.prop("rotation", t))
    sx, sy = scl[0] / 100.0, scl[1] / 100.0
    cosr, sinr = math.cos(rot), math.sin(rot)
    m = (cosr * sx, sinr * sx, -sinr * sy, cosr * sy, 0.0, 0.0)
    m = mat_mul((1, 0, 0, 1, pos[0], pos[1]), m)
    m = mat_mul(m, (1, 0, 0, 1, -anc[0], -anc[1]))
    return m


def layer_world_matrix(comp: Composition, layer: Layer, t):
    """Compose the parent chain (parents evaluated at the same comp time,
    as in AE).  Returns (matrix, opacity_factor 0..1)."""
    chain = []
    cur = layer
    while cur is not None:
        chain.append(cur)
        cur = comp.layer(cur.parent) if cur.parent else None
    m = IDENTITY
    opacity = 1.0
    for ly in reversed(chain):
        m = mat_mul(m, layer_local_matrix(ly, t))
        opacity *= ly.prop("opacity", t) / 100.0
    return m, opacity


@dataclass
class LayerState:
    path: tuple                # (comp, layer, [precomp, layer...])
    matrix: tuple
    opacity: float             # 0..1 accumulated
    blend_mode: str
    track_matte: tuple | None  # (matte layer name in same comp, mode)
    masks: list
    source_time: float
    is_3d: bool = False


def evaluate_comp(project: dict, comp_name: str, t: float,
                  _stack=(), _parent_matrix=IDENTITY, _parent_opacity=1.0,
                  _path=()):
    """Flatten a composition at time t into render-order LayerStates
    (bottom layer first).  Precomp layers are recursively evaluated at
    their source time and their children inherit the precomp layer's
    transform/opacity.  Matte source layers are consumed (not emitted)
    and recorded on the matted layer's state."""
    if comp_name in _stack:
        raise ValueError(f"precomp cycle: {' -> '.join(_stack + (comp_name,))}")
    comp = project[comp_name]
    comp.validate()
    matte_sources = {ly.track_matte[0] for ly in comp.layers if ly.track_matte}
    states = []
    for ly in reversed(comp.layers):          # bottom first
        if not ly.visible_at(t) or ly.name in matte_sources:
            continue
        m, op = layer_world_matrix(comp, ly, t)
        m = mat_mul(_parent_matrix, m)
        op *= _parent_opacity
        src_t = ly.source_time(t)
        path = _path + (comp_name, ly.name)
        if ly.source_comp is not None:
            child = evaluate_comp(project, ly.source_comp, src_t,
                                  _stack + (comp_name,), m, op, path)
            # a matte/mask on the precomp layer itself applies to the
            # flattened group as a whole: stamp it on every child so the
            # renderer groups them (documented simplification).
            for st in child:
                if ly.track_matte and st.track_matte is None:
                    st.track_matte = ly.track_matte
                if ly.masks:
                    st.masks = list(ly.masks) + list(st.masks)
            states.extend(child)
        else:
            states.append(LayerState(path, m, op, ly.blend_mode,
                                     ly.track_matte, list(ly.masks),
                                     src_t, ly.is_3d))
    return states


# --------------------------------------------------------------------------
# Track mattes (pixel level)
# --------------------------------------------------------------------------
def apply_track_matte(pixels, matte_pixels, mode):
    """pixels/matte_pixels: rows of (r,g,b,a) floats 0..1, same size.
    Returns new rows with alpha multiplied by the matte factor.
    Modes: alpha, alpha_inverted, luma, luma_inverted (Rec.709 luma of
    the matte's RGB, premultiplied by matte alpha as in AE)."""
    if mode not in ("alpha", "alpha_inverted", "luma", "luma_inverted"):
        raise ValueError(f"unknown matte mode {mode!r}")
    out = []
    for row, mrow in zip(pixels, matte_pixels):
        orow = []
        for (r, g, b, a), (mr, mg, mb, ma) in zip(row, mrow):
            if mode.startswith("alpha"):
                f = ma
            else:
                f = (0.2126 * mr + 0.7152 * mg + 0.0722 * mb) * ma
            if mode.endswith("inverted"):
                f = 1.0 - f
            orow.append((r, g, b, a * max(0.0, min(1.0, f))))
        out.append(orow)
    return out


# --------------------------------------------------------------------------
# Mask paths (bezier + feather approximation)
# --------------------------------------------------------------------------
@dataclass
class MaskVertex:
    point: tuple
    in_tangent: tuple = (0.0, 0.0)    # relative offset
    out_tangent: tuple = (0.0, 0.0)


@dataclass
class MaskPath:
    vertices: list                     # list[MaskVertex]
    closed: bool = True
    feather: float = 0.0               # px, symmetric falloff width
    expansion: float = 0.0             # px, + grows the mask
    opacity: float = 1.0
    inverted: bool = False
    mode: str = "add"                  # add | subtract | intersect | lighten | darken

    def flatten(self, segments_per_curve=24):
        """Polyline approximation of the bezier outline."""
        pts = []
        n = len(self.vertices)
        last = n if self.closed else n - 1
        for i in range(last):
            v = self.vertices[i]
            w = self.vertices[(i + 1) % n]
            p0 = v.point
            p1 = (p0[0] + v.out_tangent[0], p0[1] + v.out_tangent[1])
            p3 = w.point
            p2 = (p3[0] + w.in_tangent[0], p3[1] + w.in_tangent[1])
            for s in range(segments_per_curve):
                u = s / segments_per_curve
                pts.append((_cubic(p0[0], p1[0], p2[0], p3[0], u),
                            _cubic(p0[1], p1[1], p2[1], p3[1], u)))
        if not self.closed and n:
            pts.append(self.vertices[-1].point)
        return pts

    def signed_distance(self, p, poly=None):
        """Distance to outline, negative inside (for closed masks)."""
        poly = poly if poly is not None else self.flatten()
        best = math.inf
        n = len(poly)
        edges = n if self.closed else n - 1
        for i in range(edges):
            a = poly[i]
            b = poly[(i + 1) % n]
            abx, aby = b[0] - a[0], b[1] - a[1]
            denom = abx * abx + aby * aby
            u = 0.0 if denom == 0 else max(0.0, min(1.0,
                ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / denom))
            dx = p[0] - (a[0] + abx * u)
            dy = p[1] - (a[1] + aby * u)
            best = min(best, math.hypot(dx, dy))
        if self.closed and not _point_in_polygon(p, poly):
            return best
        return -best if self.closed else best

    def alpha_at(self, p, poly=None):
        """Mask alpha 0..1 at a point: hard edge moved by expansion,
        smoothstep falloff across the feather width."""
        d = self.signed_distance(p, poly) - self.expansion
        if self.feather <= 0:
            a = 1.0 if d <= 0 else 0.0
        else:
            x = max(0.0, min(1.0, 0.5 - d / self.feather))
            a = x * x * (3 - 2 * x)
        if self.inverted:
            a = 1.0 - a
        return a * self.opacity


def _point_in_polygon(p, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > p[1]) != (y2 > p[1]):
            xint = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
            if p[0] < xint:
                inside = not inside
    return inside


def combine_masks(masks, p):
    """AE mask mode combination at a point, in list order."""
    polys = [m.flatten() for m in masks]
    result = None
    for m, poly in zip(masks, polys):
        a = m.alpha_at(p, poly)
        if result is None:
            result = a if m.mode != "subtract" else 1.0 - a
        elif m.mode == "add":
            result = result + a - result * a
        elif m.mode == "subtract":
            result = result * (1.0 - a)
        elif m.mode == "intersect":
            result = result * a
        elif m.mode == "lighten":
            result = max(result, a)
        elif m.mode == "darken":
            result = min(result, a)
        else:
            raise ValueError(f"unknown mask mode {m.mode!r}")
    return 1.0 if result is None else result


# --------------------------------------------------------------------------
# 3D camera
# --------------------------------------------------------------------------
@dataclass
class Camera3D:
    position: tuple = (960.0, 540.0, -1000.0)
    target: tuple = (960.0, 540.0, 0.0)
    zoom: float = 1000.0               # px focal distance
    roll_deg: float = 0.0
    comp_width: int = 1920
    comp_height: int = 1080

    @classmethod
    def from_focal_mm(cls, focal_mm, comp_width, comp_height,
                      film_width_mm=36.0, **kw):
        zoom = focal_mm * comp_width / film_width_mm
        pos = kw.pop("position", (comp_width / 2, comp_height / 2, -zoom))
        tgt = kw.pop("target", (comp_width / 2, comp_height / 2, 0.0))
        return cls(pos, tgt, zoom, comp_width=comp_width,
                   comp_height=comp_height, **kw)

    @property
    def fov_deg(self):
        return math.degrees(2 * math.atan(self.comp_width / 2 / self.zoom))

    def basis(self):
        """(right, up, forward) orthonormal camera basis."""
        f = _norm3(_sub3(self.target, self.position))
        world_up = (0.0, -1.0, 0.0)    # y is down in AE space
        r = _cross3(f, world_up)
        if _len3(r) < 1e-9:            # looking straight up/down
            r = (1.0, 0.0, 0.0)
        r = _norm3(r)
        u = _cross3(r, f)
        return r, u, f

    def project(self, p):
        """World point -> (screen_x, screen_y, depth, in_front)."""
        r, u, f = self.basis()
        d = _sub3(p, self.position)
        xc, yc, zc = _dot3(d, r), _dot3(d, u), _dot3(d, f)
        if zc <= 1e-9:
            return (math.nan, math.nan, zc, False)
        sx = self.comp_width / 2 + self.zoom * xc / zc
        sy = self.comp_height / 2 - self.zoom * yc / zc
        if self.roll_deg:
            a = math.radians(self.roll_deg)
            dx, dy = sx - self.comp_width / 2, sy - self.comp_height / 2
            sx = self.comp_width / 2 + dx * math.cos(a) - dy * math.sin(a)
            sy = self.comp_height / 2 + dx * math.sin(a) + dy * math.cos(a)
        return (sx, sy, zc, True)

    def ray(self, sx, sy):
        """Screen pixel -> (origin, unit direction) world ray."""
        r, u, f = self.basis()
        dx = (sx - self.comp_width / 2) / self.zoom
        dy = -(sy - self.comp_height / 2) / self.zoom
        if self.roll_deg:
            a = math.radians(-self.roll_deg)
            dx, dy = (dx * math.cos(a) - dy * math.sin(a),
                      dx * math.sin(a) + dy * math.cos(a))
        direction = _norm3(tuple(f[i] + dx * r[i] + dy * u[i] for i in range(3)))
        return self.position, direction

    def project_quad(self, corners):
        """Project 4 world corners; returns screen corners or None if any
        corner is behind the camera (host should clip instead)."""
        out = [self.project(c) for c in corners]
        if any(not o[3] for o in out):
            return None
        return [(o[0], o[1]) for o in out]


def _sub3(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot3(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _len3(a):
    return math.sqrt(_dot3(a, a))


def _norm3(a):
    n = _len3(a)
    if n == 0:
        raise ValueError("zero-length vector")
    return tuple(x / n for x in a)


# --------------------------------------------------------------------------
# Expression evaluator (safe parser, no eval)
# --------------------------------------------------------------------------
_TOKEN_RE = re.compile(r"""
    \s*(?:
      (?P<num>\d+\.\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?|\d+(?:[eE][+-]?\d+)?)
    | (?P<str>"[^"]*"|'[^']*')
    | (?P<name>[A-Za-z_$][A-Za-z0-9_$]*)
    | (?P<op>==|!=|<=|>=|&&|\|\||\*\*|[-+*/%<>()\[\],.?:!])
    )""", re.VERBOSE)


def _tokenize(src):
    toks, pos = [], 0
    while pos < len(src):
        if src[pos:].strip() == "":
            break
        m = _TOKEN_RE.match(src, pos)
        if not m:
            raise SyntaxError(f"expression: bad character at {pos}: {src[pos]!r}")
        pos = m.end()
        kind = m.lastgroup
        toks.append((kind, m.group(kind)))
    toks.append(("end", ""))
    return toks


def _hash_noise(seed, i):
    """Deterministic lattice value in [-1, 1]."""
    x = math.sin(seed * 127.1 + i * 311.7) * 43758.5453
    return (x - math.floor(x)) * 2.0 - 1.0


def _value_noise(seed, x):
    i = math.floor(x)
    f = x - i
    s = f * f * (3 - 2 * f)
    return _hash_noise(seed, i) * (1 - s) + _hash_noise(seed, i + 1) * s


class ExpressionContext:
    """Values an expression can read.  `track`/`time` enable loopOut etc."""

    def __init__(self, time=0.0, value=0.0, index=1, track=None,
                 comp=None, seed=0, variables=None):
        self.time = time
        self.value = value
        self.index = index
        self.track = track
        self.comp = comp
        self.seed = seed
        self.variables = variables or {}


class _Parser:
    def __init__(self, src, ctx):
        self.toks = _tokenize(src)
        self.i = 0
        self.ctx = ctx

    # token plumbing -------------------------------------------------------
    def peek(self):
        return self.toks[self.i]

    def next(self):
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def expect(self, text):
        kind, val = self.next()
        if val != text:
            raise SyntaxError(f"expression: expected {text!r}, got {val!r}")

    # grammar --------------------------------------------------------------
    def parse(self):
        v = self.ternary()
        if self.peek()[0] != "end":
            raise SyntaxError(f"expression: trailing {self.peek()[1]!r}")
        return v

    def ternary(self):
        cond = self.logic_or()
        if self.peek()[1] == "?":
            self.next()
            yes = self.ternary()
            self.expect(":")
            no = self.ternary()
            return yes if cond else no
        return cond

    def logic_or(self):
        v = self.logic_and()
        while self.peek()[1] == "||":
            self.next()
            v = bool(v) or bool(self.logic_and())
        return v

    def logic_and(self):
        v = self.comparison()
        while self.peek()[1] == "&&":
            self.next()
            v = bool(v) and bool(self.comparison())
        return v

    def comparison(self):
        v = self.additive()
        while self.peek()[1] in ("==", "!=", "<", ">", "<=", ">="):
            op = self.next()[1]
            rhs = self.additive()
            v = {"==": v == rhs, "!=": v != rhs, "<": v < rhs,
                 ">": v > rhs, "<=": v <= rhs, ">=": v >= rhs}[op]
        return v

    def additive(self):
        v = self.multiplicative()
        while self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            rhs = self.multiplicative()
            v = _binop(v, rhs, (lambda a, b: a + b) if op == "+"
                       else (lambda a, b: a - b))
        return v

    def multiplicative(self):
        v = self.power()
        while self.peek()[1] in ("*", "/", "%"):
            op = self.next()[1]
            rhs = self.power()
            fn = {"*": lambda a, b: a * b, "/": lambda a, b: a / b,
                  "%": lambda a, b: a % b}[op]
            v = _binop(v, rhs, fn)
        return v

    def power(self):
        v = self.unary()
        if self.peek()[1] == "**":
            self.next()
            v = _binop(v, self.power(), lambda a, b: a ** b)
        return v

    def unary(self):
        if self.peek()[1] == "-":
            self.next()
            return _binop(self.unary(), -1.0, lambda a, b: a * b)
        if self.peek()[1] == "!":
            self.next()
            return not self.unary()
        if self.peek()[1] == "+":
            self.next()
            return self.unary()
        return self.postfix()

    def postfix(self):
        v = self.primary()
        while True:
            if self.peek()[1] == ".":
                self.next()
                kind, name = self.next()
                if kind != "name" or name.startswith("_"):
                    raise SyntaxError("expression: bad member access")
                if isinstance(v, dict) and name in v:
                    v = v[name]
                elif name == "length" and _is_vec(v):
                    v = len(v)
                else:
                    raise NameError(f"expression: no member {name!r}")
            elif self.peek()[1] == "[":
                self.next()
                idx = self.ternary()
                self.expect("]")
                v = v[int(idx)]
            else:
                return v

    def primary(self):
        kind, val = self.next()
        if kind == "num":
            return float(val)
        if kind == "str":
            return val[1:-1]
        if val == "(":
            v = self.ternary()
            self.expect(")")
            return v
        if val == "[":
            items = []
            if self.peek()[1] != "]":
                items.append(self.ternary())
                while self.peek()[1] == ",":
                    self.next()
                    items.append(self.ternary())
            self.expect("]")
            return tuple(items)
        if kind == "name":
            if val.startswith("__"):
                raise NameError(f"expression: forbidden name {val!r}")
            if self.peek()[1] == "(":
                self.next()
                args = []
                if self.peek()[1] != ")":
                    args.append(self.ternary())
                    while self.peek()[1] == ",":
                        self.next()
                        args.append(self.ternary())
                self.expect(")")
                return self.call(val, args)
            return self.lookup(val)
        raise SyntaxError(f"expression: unexpected {val!r}")

    # names & functions ----------------------------------------------------
    def lookup(self, name):
        ctx = self.ctx
        if name == "time":
            return ctx.time
        if name == "value":
            return ctx.value
        if name == "index":
            return float(ctx.index)
        if name == "pi":
            return math.pi
        if name in ("true", "false"):
            return name == "true"
        if name == "thisComp" and ctx.comp is not None:
            c = ctx.comp
            return {"width": float(c.width), "height": float(c.height),
                    "duration": c.duration, "frameDuration": 1.0 / c.fps,
                    "name": c.name}
        if name in ctx.variables:
            return ctx.variables[name]
        raise NameError(f"expression: unknown name {name!r}")

    def call(self, name, args):
        ctx = self.ctx
        scalar1 = {"sin": math.sin, "cos": math.cos, "tan": math.tan,
                   "asin": math.asin, "acos": math.acos, "atan": math.atan,
                   "abs": abs, "sqrt": math.sqrt, "floor": math.floor,
                   "ceil": math.ceil, "round": round, "exp": math.exp,
                   "log": math.log}
        if name in scalar1:
            return _binop(args[0], 0.0, lambda a, _b: float(scalar1[name](a)))
        if name in ("min", "max"):
            fn = min if name == "min" else max
            return _binop(args[0], args[1], fn)
        if name == "pow":
            return _binop(args[0], args[1], lambda a, b: a ** b)
        if name == "clamp":
            v, lo, hi = args
            return _binop(_binop(v, lo, max), hi, min)
        if name == "degreesToRadians":
            return _binop(args[0], math.pi / 180.0, lambda a, b: a * b)
        if name == "radiansToDegrees":
            return _binop(args[0], 180.0 / math.pi, lambda a, b: a * b)
        if name == "length":
            if len(args) == 2:
                d = _binop(args[0], args[1], lambda a, b: a - b)
            else:
                d = args[0]
            if _is_vec(d):
                return math.sqrt(sum(x * x for x in d))
            return abs(d)
        if name == "normalize":
            v = args[0]
            n = math.sqrt(sum(x * x for x in v)) if _is_vec(v) else abs(v)
            if n == 0:
                raise ValueError("normalize(0)")
            return _binop(v, n, lambda a, b: a / b)
        if name == "dot":
            return sum(x * y for x, y in zip(args[0], args[1]))
        if name in ("linear", "ease", "easeIn", "easeOut"):
            t, t0, t1, v0, v1 = args
            u = max(0.0, min(1.0, (t - t0) / (t1 - t0))) if t1 != t0 else 1.0
            if name == "ease":
                u = u * u * (3 - 2 * u)
            elif name == "easeIn":
                u = u * u
            elif name == "easeOut":
                u = 1 - (1 - u) ** 2
            return _lerp(v0, v1, u)
        if name == "wiggle":
            return self._wiggle(args)
        if name == "seedRandom":
            ctx.seed = int(args[0])
            return 0.0
        if name == "random":
            lo, hi = (0.0, 1.0) if not args else (
                (0.0, args[0]) if len(args) == 1 else (args[0], args[1]))
            u = _hash_noise(ctx.seed + ctx.index * 7919,
                            int(ctx.time * 1000)) * 0.5 + 0.5
            return lo + (hi - lo) * u
        if name in ("loopOut", "loopIn"):
            return self._loop(name, args)
        if name == "valueAtTime":
            if ctx.track is None:
                raise NameError("valueAtTime needs a track in context")
            return ctx.track.value_at(args[0])
        raise NameError(f"expression: unknown function {name!r}")

    def _wiggle(self, args):
        ctx = self.ctx
        freq, amp = args[0], args[1]
        octaves = int(args[2]) if len(args) > 2 else 1
        amp_mult = args[3] if len(args) > 3 else 0.5
        t = args[4] if len(args) > 4 else ctx.time
        base = ctx.value

        def noise(dim):
            total, a, f, norm = 0.0, 1.0, freq, 0.0
            for o in range(max(1, octaves)):
                total += a * _value_noise(ctx.seed * 131 + dim * 17 + o * 101,
                                          t * f)
                norm += a
                a *= amp_mult
                f *= 2.0
            return total / norm if norm else 0.0

        if _is_vec(base):
            return tuple(base[d] + noise(d) * (amp[d] if _is_vec(amp) else amp)
                         for d in range(len(base)))
        return base + noise(0) * amp

    def _loop(self, name, args):
        ctx = self.ctx
        if ctx.track is None or len(ctx.track.keyframes) < 2:
            return ctx.value
        mode = args[0] if args else "cycle"
        kfs = ctx.track.keyframes
        t0, t1 = kfs[0].time, kfs[-1].time
        span = t1 - t0
        t = ctx.time
        if name == "loopOut":
            if t <= t1:
                return ctx.track.value_at(t)
            cycles = (t - t1) / span
            phase = (t - t0) % span
            if mode == "cycle":
                return ctx.track.value_at(t0 + phase)
            if mode == "pingpong":
                n = int((t - t0) // span)
                local = phase if n % 2 == 0 else span - phase
                return ctx.track.value_at(t0 + local)
            if mode == "offset":
                delta = _binop(kfs[-1].value, kfs[0].value,
                               lambda a, b: a - b)
                base = ctx.track.value_at(t0 + phase)
                return _binop(base, _binop(delta, math.floor(cycles) + 1,
                                           lambda a, b: a * b),
                              lambda a, b: a + b)
            if mode == "continue":
                vel = ctx.track.velocity_at(t1 - 1e-3)
                return _binop(kfs[-1].value,
                              _binop(vel, t - t1, lambda a, b: a * b),
                              lambda a, b: a + b)
        else:  # loopIn, mirror of loopOut before the first key
            if t >= t0:
                return ctx.track.value_at(t)
            phase = (t - t0) % span
            if mode == "pingpong":
                n = int((t - t0) // span)
                local = phase if n % 2 == 0 else span - phase
                return ctx.track.value_at(t0 + local)
            return ctx.track.value_at(t0 + phase)
        raise ValueError(f"unknown loop mode {mode!r}")


def evaluate_expression(src, ctx: ExpressionContext):
    """Evaluate an AE-style expression.  Safe: hand-written recursive
    descent, whitelisted names/functions only, no eval/exec, no attribute
    access except dict members supplied through the context."""
    if not isinstance(src, str) or len(src) > 10000:
        raise ValueError("expression must be a string <= 10000 chars")
    return _Parser(src, ctx).parse()
