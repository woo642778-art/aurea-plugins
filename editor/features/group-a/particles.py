"""Native-particle extensions missing from AbsentMotion 5.7.1 base.

Base already has: 9 kinds, point/line/area/outline emitters,
continuous/burst/beat emission, gravity/wind/swirl/drag/depth, closed-form
deterministic Simulate (shared/cpp/particles.{h,cpp}); patch 0007 adds
state-buffer simulation for compat effects.
Missing here, implemented as original reference logic:
  * emitter preset library (values map 1:1 onto base Settings fields)
  * force fields: attractor/repeller, vortex, turbulence, drag zone,
    floor/wall colliders with bounce+friction
  * sub-emitters (children spawned on death, hard-capped)
  * trail sampling
Deterministic: same seed+settings+fields -> identical output (scrub-safe
when re-simulated from t=0, matching patch 0007's resim contract).
Units: pixels, seconds, y down (screen space).
"""
from __future__ import annotations
import math, random
from dataclasses import dataclass, field as dc_field, replace

KINDS = ("snow", "sparks", "confetti", "bubbles", "dust", "hearts", "stars", "petals", "layer")

@dataclass
class Settings:
    kind: str = "snow"; emission: str = "continuous"  # continuous|burst|beats
    rate: float = 40.0; count: float = 100.0; bpm: float = 120.0; beat_every: int = 1
    lifetime: float = 10.0; life_variation: float = 0.2
    speed: float = 30.0; speed_variation: float = 0.5
    direction_deg: float = 90.0; spread_deg: float = 40.0
    gravity: float = 300.0; wind: float = 0.0; drag: float = 1.2
    swirl: float = 18.0; swirl_speed: float = 0.25
    size: float = 1.0; size_variation: float = 0.6; end_size: float = 1.0
    spin: float = 0.0; fade_in: float = 0.05; fade_out: float = 0.15
    twinkle: float = 0.0; color: tuple = (1.0, 1.0, 1.0); color2: tuple = (1.0, 1.0, 1.0)
    emitter: str = "area"; emitter_size: float = 100.0
    origin: tuple = (0.0, 0.0); seed: int = 1; prewarm: bool = True
    def validate(self):
        if self.kind not in KINDS: raise ValueError(f"kind {self.kind}")
        if self.emission not in ("continuous", "burst", "beats"): raise ValueError(self.emission)
        if self.emitter not in ("point", "line", "area", "outline"): raise ValueError(self.emitter)
        if self.lifetime <= 0 or self.rate < 0 or self.count < 0: raise ValueError("lifetime/rate/count")
        return self

# Preset library: name -> Settings overrides. All keys are base fields.
PRESETS: dict[str, dict] = {
    "Snowfall":      dict(kind="snow", rate=60, lifetime=9, speed=25, gravity=55, wind=12, size=1.0, spread_deg=25),
    "Blizzard":      dict(kind="snow", rate=220, lifetime=5, speed=140, direction_deg=35, gravity=90, wind=180, spread_deg=30),
    "Ember Rise":    dict(kind="sparks", rate=45, lifetime=2.6, speed=70, direction_deg=-90, gravity=-38, drag=0.7, twinkle=0.8, color=(1.0,0.55,0.15), color2=(1.0,0.2,0.05), fade_out=0.45),
    "Spark Burst":   dict(kind="sparks", emission="burst", count=160, lifetime=1.1, speed=320, speed_variation=0.85, direction_deg=0, spread_deg=360, gravity=520, drag=1.6, emitter="point"),
    "Confetti Rain": dict(kind="confetti", rate=70, lifetime=6, speed=40, gravity=150, drag=2.2, swirl=42, spin=240, size=1.3),
    "Confetti Cannon": dict(kind="confetti", emission="burst", count=220, lifetime=3.4, speed=520, direction_deg=-78, spread_deg=34, gravity=430, drag=1.1, spin=420, emitter="point"),
    "Bubbles Up":    dict(kind="bubbles", rate=26, lifetime=7, speed=34, direction_deg=-90, gravity=-46, swirl=26, size=1.5, size_variation=0.9),
    "Dust Motes":    dict(kind="dust", rate=34, lifetime=12, speed=9, gravity=2, drag=0.4, twinkle=0.55, fade_in=0.25, fade_out=0.3),
    "Heart Float":   dict(kind="hearts", rate=18, lifetime=5.5, speed=46, direction_deg=-90, gravity=-24, swirl=30, color=(1.0,0.35,0.55), size=1.4),
    "Star Twinkle":  dict(kind="stars", rate=42, lifetime=6, speed=6, gravity=0, twinkle=1.0, size=0.9),
    "Petal Drift":   dict(kind="petals", rate=30, lifetime=8, speed=30, gravity=58, wind=38, swirl=36, spin=90, color=(1.0,0.72,0.82)),
    "Beat Sparks":   dict(kind="sparks", emission="beats", count=42, lifetime=0.9, speed=260, spread_deg=360, direction_deg=0, gravity=380, emitter="point", twinkle=0.4),
    "Fireflies":     dict(kind="dust", rate=28, lifetime=9, speed=16, gravity=-4, swirl=34, twinkle=1.0, color=(0.85,1.0,0.45), fade_in=0.3, fade_out=0.3),
    "Rain Streaks":  dict(kind="layer", rate=300, lifetime=0.85, speed=40, direction_deg=82, spread_deg=6, gravity=1500, drag=0.15, size=0.7),
}

def preset(name: str, **over) -> Settings:
    if name not in PRESETS: raise KeyError(name)
    return replace(Settings(**PRESETS[name]), **over).validate()

@dataclass
class ForceField:
    """kind: attractor|repeller|vortex|turbulence|dragzone|floor|walls"""
    kind: str; center: tuple = (0.0, 0.0); strength: float = 100.0
    radius: float = 300.0; falloff: float = 1.0   # accel *= (1-d/r)^falloff inside r
    restitution: float = 0.45; friction: float = 0.25  # colliders
    bounds: tuple = (0.0, 0.0, 1920.0, 1080.0)    # walls: x0,y0,x1,y1 ; floor uses y1
    seed: int = 7
    def accel(self, x, y, vx, vy, t):
        dx, dy = self.center[0]-x, self.center[1]-y
        d = math.hypot(dx, dy)
        if self.kind in ("attractor", "repeller", "vortex"):
            if d < 1e-6 or d > self.radius: return (0.0, 0.0)
            w = self.strength * (1.0 - d/self.radius) ** self.falloff
            ux, uy = dx/d, dy/d
            if self.kind == "attractor": return (ux*w, uy*w)
            if self.kind == "repeller": return (-ux*w, -uy*w)
            return (-uy*w, ux*w)  # vortex: tangential, CCW in y-down = visually CW
        if self.kind == "turbulence":
            # Deterministic divergence-free-ish curl of a sum of sines.
            s = self.seed * 0.6180339887
            fx = math.sin(0.011*y + 0.9*t + s) + 0.5*math.sin(0.023*(x+y) - 1.7*t)
            fy = math.cos(0.013*x - 0.8*t + s) + 0.5*math.cos(0.019*(x-y) + 1.3*t)
            return (fx*self.strength, fy*self.strength)
        if self.kind == "dragzone":
            if d > self.radius: return (0.0, 0.0)
            k = min(1.0, abs(self.strength)) * (1.0 - d/self.radius)
            return (-vx*k*4.0, -vy*k*4.0)
        return (0.0, 0.0)  # colliders handled in integrate
    def collide(self, p):
        if self.kind == "floor" and p.y > self.bounds[3]:
            p.y = self.bounds[3]
            if p.vy > 0: p.vy = -p.vy * self.restitution
            p.vx *= (1.0 - self.friction)
            if abs(p.vy) < 4.0: p.vy = 0.0
        elif self.kind == "walls":
            x0, y0, x1, y1 = self.bounds
            if p.x < x0: p.x, p.vx = x0, abs(p.vx)*self.restitution
            if p.x > x1: p.x, p.vx = x1, -abs(p.vx)*self.restitution
            if p.y < y0: p.y, p.vy = y0, abs(p.vy)*self.restitution
            if p.y > y1: p.y, p.vy = y1, -abs(p.vy)*self.restitution

@dataclass
class Particle:
    x: float; y: float; vx: float; vy: float; age: float; life: float
    size: float; angle: float; spin: float; r: float; g: float; b: float
    generation: int = 0; trail: list = dc_field(default_factory=list)
    @property
    def alpha(self): return 1.0  # set by simulator via fade

def _spawn(rng, s: Settings, t, generation=0, at=None, vel=None):
    if at is None:
        ex, ey = s.origin; half = s.emitter_size/2
        if s.emitter == "line": ex += rng.uniform(-half, half)
        elif s.emitter == "area": ex += rng.uniform(-half, half); ey += rng.uniform(-half, half)*0.5625
        elif s.emitter == "outline":
            a = rng.uniform(0, 2*math.pi); ex += math.cos(a)*half; ey += math.sin(a)*half
        at = (ex, ey)
    if vel is None:
        ang = math.radians(s.direction_deg + rng.uniform(-s.spread_deg, s.spread_deg)/2)
        spd = s.speed * max(0.0, 1.0 + rng.uniform(-s.speed_variation, s.speed_variation))
        vel = (math.cos(ang)*spd, math.sin(ang)*spd)
    life = s.lifetime * max(0.05, 1.0 + rng.uniform(-s.life_variation, s.life_variation))
    mix = rng.random()
    col = tuple(s.color[i]*(1-mix) + s.color2[i]*mix for i in range(3))
    return Particle(at[0], at[1], vel[0], vel[1], 0.0, life,
                    s.size*max(0.05, 1+rng.uniform(-s.size_variation, s.size_variation)),
                    rng.uniform(0, 360), s.spin*rng.uniform(-1, 1), *col, generation)

def simulate(s: Settings, t_end: float, fields=(), sub_emitter: dict | None = None,
             dt: float = 1/60, cap: int = 1500, trail_len: int = 0, beat_times=None):
    """Step from 0 (or -lifetime if prewarm) to t_end. Returns live particles
    as dicts with alpha/size resolved. sub_emitter: {count, speed, life_scale,
    max_generation} spawned where a particle dies."""
    s.validate()
    rng = random.Random(s.seed)
    parts: list[Particle] = []
    t0 = -s.lifetime if (s.prewarm and s.emission == "continuous") else 0.0
    emit_acc = 0.0; burst_done = False
    beats = sorted(beat_times) if beat_times else (
        [i*60.0/s.bpm*s.beat_every for i in range(int(t_end*s.bpm/60)+2)] if s.emission == "beats" else [])
    beat_i = 0
    t = t0
    while t < t_end - 1e-9:
        step = min(dt, t_end - t)
        # emission
        if s.emission == "continuous":
            emit_acc += s.rate * step
            n = int(emit_acc); emit_acc -= n
            for _ in range(n):
                if len(parts) < cap: parts.append(_spawn(rng, s, t))
        elif s.emission == "burst" and not burst_done and t >= 0:
            burst_done = True
            for _ in range(min(int(s.count), cap)): parts.append(_spawn(rng, s, t))
        elif s.emission == "beats":
            while beat_i < len(beats) and beats[beat_i] <= t + step:
                if beats[beat_i] >= 0:
                    for _ in range(int(s.count)):
                        if len(parts) < cap: parts.append(_spawn(rng, s, t))
                beat_i += 1
        # integrate
        alive = []
        for p in parts:
            ax, ay = s.wind, s.gravity
            # swirl: tangential around origin, decaying with distance
            dx, dy = p.x-s.origin[0], p.y-s.origin[1]; d = math.hypot(dx, dy)
            if d > 1e-6 and s.swirl:
                w = s.swirl * math.sin(s.swirl_speed*2*math.pi*t) / (1.0 + d/240.0)
                ax += -dy/d*w*10; ay += dx/d*w*10
            for f in fields:
                fx, fy = f.accel(p.x, p.y, p.vx, p.vy, t); ax += fx; ay += fy
            drag_k = math.exp(-s.drag*step)
            p.vx = (p.vx + ax*step) * drag_k; p.vy = (p.vy + ay*step) * drag_k
            p.x += p.vx*step; p.y += p.vy*step; p.age += step; p.angle += p.spin*step
            for f in fields: f.collide(p)
            if trail_len:
                p.trail.append((p.x, p.y)); del p.trail[:-trail_len]
            if p.age < p.life:
                alive.append(p)
            elif sub_emitter and p.generation < sub_emitter.get("max_generation", 1):
                for _ in range(int(sub_emitter.get("count", 6))):
                    if len(alive) >= cap: break
                    ang = rng.uniform(0, 2*math.pi); spd = sub_emitter.get("speed", 90)*rng.uniform(0.3, 1.0)
                    child = _spawn(rng, s, t, p.generation+1, at=(p.x, p.y),
                                   vel=(p.vx*0.35+math.cos(ang)*spd, p.vy*0.35+math.sin(ang)*spd))
                    child.life = s.lifetime * sub_emitter.get("life_scale", 0.35)
                    child.size = p.size * 0.55; child.r, child.g, child.b = p.r, p.g, p.b
                    alive.append(child)
        parts = alive; t += step
    out = []
    for p in parts:
        u = p.age / p.life if p.life else 1.0
        a = min(1.0, u/max(s.fade_in, 1e-4), (1-u)/max(s.fade_out, 1e-4))
        a = max(0.0, a)
        if s.twinkle: a *= 1.0 - s.twinkle*0.5*(0.5+0.5*math.sin(6.2831*(p.age*2.7 + p.angle/360.0)))
        out.append(dict(x=p.x, y=p.y, vx=p.vx, vy=p.vy, age=p.age, life=p.life,
                        size=p.size*((1-u)+u*s.end_size), angle=p.angle % 360,
                        alpha=a, r=p.r, g=p.g, b=p.b, generation=p.generation,
                        trail=list(p.trail)))
    return out
