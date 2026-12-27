"""Audio animation: beat/spectrum -> any property, baked to keyframes.

Base already has: Beats.kt onset/tempo detection + Mark Beats, 9 beat-*
effects driven by beat uniforms, patch 0008 64-band spectrum tap feeding
shaders. Missing: (a) binding an audio envelope/band to an arbitrary
property, (b) baking that to editable keyframes/markers, (c) spectrum-bar
smoothing/peak-hold for visualizer layers. Implemented here, original code.
Samples are mono floats in [-1,1]; no external deps.
"""
from __future__ import annotations
import math

def envelope(samples, sr, attack_ms=5.0, release_ms=120.0, hop_ms=10.0):
    """Peak follower sampled every hop. Returns [(t_sec, level 0..1)]."""
    hop = max(1, int(sr*hop_ms/1000)); ka = 1-math.exp(-hop/(sr*attack_ms/1000))
    kr = 1-math.exp(-hop/(sr*release_ms/1000)); level = 0.0; out = []
    for i in range(0, len(samples), hop):
        peak = max((abs(x) for x in samples[i:i+hop]), default=0.0)
        level += (peak-level) * (ka if peak > level else kr)
        out.append((i/sr, min(1.0, level)))
    return out

def band_energy(samples, sr, freq, hop_ms=10.0, window_ms=46.0):
    """Goertzel magnitude at freq per hop, normalised so a full-scale sine
    at freq reads ~1.0. For bass/kick (60Hz), snare (1800Hz) style binds."""
    win = max(16, int(sr*window_ms/1000)); hop = max(1, int(sr*hop_ms/1000))
    w = 2*math.pi*freq/sr; coeff = 2*math.cos(w); out = []
    for start in range(0, max(1, len(samples)-win+1), hop):
        s1 = s2 = 0.0
        for n in range(win):
            x = samples[start+n] * (0.5-0.5*math.cos(2*math.pi*n/(win-1)))
            s0 = x + coeff*s1 - s2; s2, s1 = s1, s0
        mag = math.sqrt(max(0.0, s1*s1 + s2*s2 - coeff*s1*s2))
        out.append(((start+win/2)/sr, min(1.0, mag*4.0/win)))
    return out

def detect_onsets(samples, sr, hop_ms=10.0, threshold=1.6, min_gap_ms=140.0):
    """Energy-flux onset detector (complement to base Beats.kt tempo grid):
    returns [(t, strength)] for hits/kicks in arbitrary audio."""
    env = envelope(samples, sr, attack_ms=2, release_ms=45, hop_ms=hop_ms)
    vals = [v for _, v in env]; out = []; last = -1e9
    win = max(3, int(300/hop_ms))
    for i in range(1, len(vals)-1):
        lo = vals[max(0, i-win):i]
        avg = sum(lo)/len(lo) if lo else 0.0
        flux = vals[i] - vals[i-1]
        if flux > 0.04 and vals[i] > avg*threshold + 0.03 and vals[i] >= vals[i+1]:
            t = env[i][0]
            if (t-last)*1000 >= min_gap_ms:
                out.append((t, min(1.0, flux*2.5))); last = t
    return out

def estimate_bpm(onsets, lo=60.0, hi=200.0):
    """Median inter-onset interval folded into [lo,hi] BPM. None if <4."""
    if len(onsets) < 4: return None
    iv = sorted(onsets[i+1][0]-onsets[i][0] for i in range(len(onsets)-1))
    med = iv[len(iv)//2]
    if med <= 0: return None
    bpm = 60.0/med
    while bpm < lo: bpm *= 2
    while bpm > hi: bpm /= 2
    return bpm

def _rdp(points, eps):
    if len(points) <= 2: return points
    (x0, y0), (x1, y1) = points[0], points[-1]
    dx, dy = x1-x0, y1-y0; norm = math.hypot(dx, dy) or 1e-9
    idx, dist = max(((i, abs(dy*points[i][0]-dx*points[i][1]+x1*y0-y1*x0)/norm)
                     for i in range(1, len(points)-1)), key=lambda z: z[1])
    if dist <= eps: return [points[0], points[-1]]
    return _rdp(points[:idx+1], eps)[:-1] + _rdp(points[idx:], eps)

def bake_keyframes(curve, *, out_min=0.0, out_max=100.0, gate=0.0, gamma=1.0,
                   smoothing_ms=0.0, fps=30.0, simplify_eps=0.004, invert=False):
    """curve: [(t, level0..1)] -> keyframes [(frame:int, value, 'linear')]
    mapped to [out_min,out_max]. Gate kills below-threshold wobble, gamma
    shapes response, keys are frame-quantised + RDP-simplified so the baked
    track stays editable (not one key per hop)."""
    if not curve: return []
    pts = []
    # one-pole smoothing on level
    k = 1.0 if smoothing_ms <= 0 else None
    sm = None; prev_t = None
    for t, v in curve:
        if smoothing_ms > 0:
            dt = 0.01 if prev_t is None else max(1e-4, t-prev_t)
            kk = 1-math.exp(-dt/(smoothing_ms/1000))
            sm = v if sm is None else sm + (v-sm)*kk; v = sm
        prev_t = t
        v = 0.0 if v < gate else (v-gate)/max(1e-6, 1-gate)
        v = v ** gamma
        if invert: v = 1.0-v
        pts.append((t, out_min + v*(out_max-out_min)))
    span = max(1e-6, abs(out_max-out_min))
    simp = _rdp([(t, v/span) for t, v in pts], simplify_eps)
    keys, seen = [], {}
    for t, vn in simp:
        frame = int(round(t*fps)); seen[frame] = vn*span
    for frame in sorted(seen):
        keys.append((frame, round(seen[frame], 6), "linear"))
    return keys

def onset_markers(onsets, fps=30.0, label="Beat"):
    return [dict(frame=int(round(t*fps)), time=round(t, 4), label=label,
                 strength=round(s, 4)) for t, s in onsets]

def spectrum_bars(bands, smoothing=0.55, peak_decay=0.012, state=None):
    """One frame of visualizer bars: attack-fast/release-slow smoothing +
    peak-hold caps. state carries (levels, peaks) between frames."""
    n = len(bands)
    levels, peaks = state if state else ([0.0]*n, [0.0]*n)
    for i, v in enumerate(bands):
        v = max(0.0, min(1.0, v))
        levels[i] = v if v > levels[i] else levels[i]*(smoothing) + v*(1-smoothing)
        peaks[i] = max(levels[i], peaks[i]-peak_decay)
    return list(levels), list(peaks), (levels, peaks)

def bind_presets():
    """Named property binds a UI can offer (property, source, range)."""
    return [
        dict(name="Scale Pulse (kick)", property="scale", source=("band", 60), out=(100, 118), gate=0.25, gamma=1.4),
        dict(name="Glow on Beat", property="effect.glow.intensity", source="onset", out=(0.4, 2.2), gate=0.1, gamma=1.0),
        dict(name="Shake on Snare", property="position.y", source=("band", 1800), out=(0, -14), gate=0.35, gamma=1.8),
        dict(name="Opacity Breathe", property="opacity", source="envelope", out=(55, 100), gate=0.0, gamma=0.7),
        dict(name="Rotation Tick", property="rotation", source="onset", out=(0, 6), gate=0.2, gamma=1.2),
    ]
