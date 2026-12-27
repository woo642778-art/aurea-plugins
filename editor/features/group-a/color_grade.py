"""Color grading tools missing from the base.

Base already has: Color Wheels (lift/gamma/gain/offset), Levels, Color
Balance, Hue/Saturation; patch 0012 adds curve/gradient LUT children +
color_lut.h (sRGB/linear, tonemap shoulder). Missing: editable curves
(master/RGB + hue-vs-*), .cube LUT import/export + trilinear apply,
temperature/tint white balance, HSL qualifier, grade node stack, and
scopes (histogram / waveform / parade / vectorscope). Original code.
Pixels are (r,g,b) floats, nominally 0..1.
"""
from __future__ import annotations
import colorsys, math

# --- curves: monotone cubic (Fritsch-Carlson), no overshoot ---------------
class Curve:
    def __init__(self, points=((0.0, 0.0), (1.0, 1.0))):
        pts = sorted((float(x), float(y)) for x, y in points)
        if len(pts) < 2: raise ValueError("curve needs >=2 points")
        self.pts = pts
        n = len(pts); d = [(pts[i+1][1]-pts[i][1])/max(1e-9, pts[i+1][0]-pts[i][0]) for i in range(n-1)]
        m = [d[0]] + [(d[i-1]+d[i])/2 for i in range(1, n-1)] + [d[-1]]
        for i in range(n-1):
            if d[i] == 0: m[i] = m[i+1] = 0.0
            else:
                a, b = m[i]/d[i], m[i+1]/d[i]; s = a*a+b*b
                if s > 9:
                    tau = 3/math.sqrt(s); m[i], m[i+1] = tau*a*d[i], tau*b*d[i]
        self.m = m
    def __call__(self, x):
        pts = self.pts
        if x <= pts[0][0]: return pts[0][1] + (x-pts[0][0])*self.m[0] if x < pts[0][0] else pts[0][1]
        if x >= pts[-1][0]: return pts[-1][1]
        i = max(j for j in range(len(pts)-1) if pts[j][0] <= x)
        h = pts[i+1][0]-pts[i][0]; u = (x-pts[i][0])/h
        h00, h10, h01, h11 = 2*u**3-3*u**2+1, u**3-2*u**2+u, -2*u**3+3*u**2, u**3-u**2
        return h00*pts[i][1] + h10*h*self.m[i] + h01*pts[i+1][1] + h11*h*self.m[i+1]
    def lut(self, n=256): return [self(i/(n-1)) for i in range(n)]
    @staticmethod
    def s_curve(strength=0.35):
        s = max(0.0, min(0.49, strength))
        return Curve([(0, 0), (0.25, 0.25-s*0.5), (0.5, 0.5), (0.75, 0.75+s*0.5), (1, 1)])

class RGBCurves:
    def __init__(self, master=None, r=None, g=None, b=None):
        self.master, self.r, self.g, self.b = master or Curve(), r or Curve(), g or Curve(), b or Curve()
    def apply(self, px):
        return tuple(self.master(c(px[i])) for i, c in enumerate((self.r, self.g, self.b)))

def hue_curve_apply(px, hue_vs_hue=None, hue_vs_sat=None, hue_vs_luma=None):
    """Curves over hue (x=0..1 around wheel, y=shift/scale). Wrap-aware:
    control points are duplicated at x-1 and x+1 before evaluation."""
    r, g, b = (max(0.0, min(1.0, v)) for v in px)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    def ev(curve_pts, default):
        if not curve_pts: return default
        pts = [(x-1, y) for x, y in curve_pts] + list(curve_pts) + [(x+1, y) for x, y in curve_pts]
        return Curve(pts)(h)
    h = (h + ev(hue_vs_hue, 0.0)) % 1.0
    s = max(0.0, min(1.0, s * ev(hue_vs_sat, 1.0)))
    v = max(0.0, min(1.0, v * ev(hue_vs_luma, 1.0)))
    return colorsys.hsv_to_rgb(h, s, v)

# --- wheels / white balance ------------------------------------------------
def wheel_rgb(x, y):
    """Color-wheel puck position (unit disc, angle=hue) -> RGB offset with
    zero luma, so pushing a wheel tints without changing brightness."""
    d = min(1.0, math.hypot(x, y))
    if d < 1e-9: return (0.0, 0.0, 0.0)
    hue = (math.degrees(math.atan2(y, x)) % 360)/360.0
    r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
    luma = 0.2126*r + 0.7152*g + 0.0722*b
    return tuple((c-luma)*d for c in (r, g, b))

def lift_gamma_gain(px, lift=(0, 0), gamma=(0, 0), gain=(0, 0),
                    lift_level=0.0, gamma_level=0.0, gain_level=0.0, offset_level=0.0):
    """ASC-CDL-flavoured wheels: out = (in*(1+gain) + lift*(1-in))^(1/(1+gamma))."""
    L, G, Gn = wheel_rgb(*lift), wheel_rgb(*gamma), wheel_rgb(*gain)
    out = []
    for i, v in enumerate(px):
        lift_i = L[i]*0.5 + lift_level; gain_i = 1 + Gn[i] + gain_level
        gamma_i = max(0.05, 1 + G[i] + gamma_level)
        out.append(max(0.0, v*gain_i + lift_i*(1-v)) ** (1.0/gamma_i) + offset_level)
    return tuple(out)

def white_balance(px, temperature=0.0, tint=0.0):
    """temperature -1..1 (cool..warm), tint -1..1 (green..magenta).
    Gains are luma-preserving-ish (green anchored)."""
    r_gain = 1 + 0.45*temperature; b_gain = 1 - 0.45*temperature
    g_gain = 1 - 0.22*tint
    return (px[0]*r_gain, px[1]*g_gain, px[2]*b_gain)

def hsl_qualifier(px, hue_center=0.0, hue_width=0.08, sat_min=0.0, luma_min=0.0, luma_max=1.0, softness=0.05):
    """Soft 0..1 selection mask (Resolve-style qualifier)."""
    h, s, v = colorsys.rgb_to_hsv(*(max(0.0, min(1.0, c)) for c in px))
    dh = min(abs(h-hue_center), 1-abs(h-hue_center))
    def ramp(x, edge):  # 1 inside, 0 beyond edge+softness
        return max(0.0, min(1.0, (edge+softness-x)/max(1e-6, softness))) if x > edge else 1.0
    m = ramp(dh, hue_width)
    m *= max(0.0, min(1.0, (s-sat_min)/max(1e-6, softness))) if s < sat_min+softness else 1.0
    m *= ramp(abs(v-(luma_min+luma_max)/2), (luma_max-luma_min)/2)
    return m

# --- .cube LUT --------------------------------------------------------------
class CubeLUT:
    def __init__(self, size, data, title=""):
        if len(data) != size**3: raise ValueError("LUT data size mismatch")
        self.size, self.data, self.title = size, data, title
    @staticmethod
    def identity(size=17):
        n = size-1
        return CubeLUT(size, [(r/n, g/n, b/n) for b in range(size) for g in range(size) for r in range(size)])
    @classmethod
    def parse(cls, text):
        size, data, title = None, [], ""
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"): continue
            parts = line.split()
            key = parts[0].upper()
            if key == "LUT_3D_SIZE": size = int(parts[1])
            elif key == "TITLE": title = line.split(None, 1)[1].strip('"') if len(parts) > 1 else ""
            elif key in ("DOMAIN_MIN", "DOMAIN_MAX", "LUT_1D_SIZE"): continue
            else:
                if len(parts) != 3: raise ValueError(f"bad LUT line: {line}")
                data.append(tuple(float(p) for p in parts))
        if size is None: raise ValueError("missing LUT_3D_SIZE")
        return cls(size, data, title)
    def to_cube(self):
        lines = [f'TITLE "{self.title}"', f"LUT_3D_SIZE {self.size}"]
        lines += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in self.data]
        return "\n".join(lines) + "\n"
    def apply(self, px):
        n = self.size-1
        coords = [max(0.0, min(1.0, v))*n for v in px]
        lo = [min(int(c), n-1) if n else 0 for c in coords]
        frac = [coords[i]-lo[i] for i in range(3)]
        def at(r, g, b): return self.data[(b*self.size + g)*self.size + r]
        out = [0.0, 0.0, 0.0]
        for dr in (0, 1):
            for dg in (0, 1):
                for db in (0, 1):
                    w = ((frac[0] if dr else 1-frac[0]) * (frac[1] if dg else 1-frac[1])
                         * (frac[2] if db else 1-frac[2]))
                    c = at(lo[0]+dr, lo[1]+dg, lo[2]+db)
                    for i in range(3): out[i] += w*c[i]
        return tuple(out)
    @classmethod
    def bake(cls, fn, size=33, title="baked"):
        n = size-1
        return cls(size, [fn((r/n, g/n, b/n)) for b in range(size) for g in range(size) for r in range(size)], title)

# --- grade stack + scopes ---------------------------------------------------
class GradeStack:
    """Ordered nodes; each node fn(px)->px, optional qualifier mask blends."""
    def __init__(self): self.nodes = []
    def add(self, name, fn, qualifier=None, enabled=True):
        self.nodes.append(dict(name=name, fn=fn, qualifier=qualifier, enabled=enabled)); return self
    def apply(self, px):
        for node in self.nodes:
            if not node["enabled"]: continue
            graded = node["fn"](px)
            if node["qualifier"]:
                m = node["qualifier"](px)
                px = tuple(px[i]*(1-m) + graded[i]*m for i in range(3))
            else: px = graded
        return px
    def apply_image(self, pixels): return [self.apply(p) for p in pixels]

def scopes(pixels, width, bins=64):
    """histogram (per channel), waveform (luma per column, bins rows),
    parade (per channel per column), vectorscope (Cb/Cr grid). Counts."""
    hist = [[0]*bins for _ in range(3)]
    cols = max(1, width)
    wave = [[0]*bins for _ in range(cols)]
    parade = [[[0]*bins for _ in range(cols)] for _ in range(3)]
    vector = [[0]*bins for _ in range(bins)]
    def idx(v): return max(0, min(bins-1, int(max(0.0, min(1.0, v))*bins)))
    for i, (r, g, b) in enumerate(pixels):
        col = i % cols
        for ch, v in enumerate((r, g, b)):
            hist[ch][idx(v)] += 1; parade[ch][col][idx(v)] += 1
        wave[col][idx(0.2126*r+0.7152*g+0.0722*b)] += 1
        cb = 0.5 + (b-(0.2126*r+0.7152*g+0.0722*b))*0.5389
        cr = 0.5 + (r-(0.2126*r+0.7152*g+0.0722*b))*0.6350
        vector[idx(cr)][idx(cb)] += 1
    return dict(histogram=hist, waveform=wave, parade=parade, vectorscope=vector)
