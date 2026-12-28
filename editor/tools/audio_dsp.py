#!/usr/bin/env python3
"""Reference DSP core for the editor audio graph (batch 8).

Added 2026-12-27 (aurea-plugins editor). Pure NumPy (+ SciPy lfilter when
available) implementation of every node type that appears in the 115
AUREA audio plugins, plus the extra families the host graph format
reserves (gate, de-esser, modulation, spectral denoise, pitch/time).
This is the semantic reference for the Kotlin host implementation in
host/patches/0007-audio-dsp.patch; it is not shipped in the app.

Signals are float64 stereo arrays of shape (frames, 2). Graph nodes use
the converted format emitted by convert_audio.py:
  {"id", "type", "inputs": [nodeId...], "controls": {field: binding}}
where a binding is a number or {"param": id, "scale": s, "offset": o}
evaluated as value*scale+offset (bool params read as 1.0/0.0).

Run directly to execute the numeric test suite and write
editor/render/audio-results.json.
"""
import json
import math
from pathlib import Path

import numpy as np

try:
    from scipy.signal import lfilter as _lfilter
except Exception:  # pragma: no cover - scipy present in this workspace
    _lfilter = None

SR = 48000


def db_to_lin(db):
    return 10.0 ** (np.asarray(db, dtype=np.float64) / 20.0)


def lin_to_db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


# ------------------------------------------------------------------ biquad
def biquad_coeffs(shape, sr, freq, q=0.70710678, gain_db=0.0):
    """RBJ Audio EQ Cookbook coefficients, normalised so a0 == 1."""
    freq = float(np.clip(freq, 10.0, sr * 0.495))
    q = float(np.clip(q, 0.05, 40.0))
    w = 2.0 * math.pi * freq / sr
    cw, sw = math.cos(w), math.sin(w)
    alpha = sw / (2.0 * q)
    if shape in ("lowshelf", "highshelf"):
        # Shelf slope S=1 expressed through alpha for a shelf.
        a = 10.0 ** (gain_db / 40.0)
        alpha = sw / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / 0.9 - 1.0) + 2.0)
        t = 2.0 * math.sqrt(a) * alpha
        if shape == "lowshelf":
            b = [a * ((a + 1) - (a - 1) * cw + t),
                 2 * a * ((a - 1) - (a + 1) * cw),
                 a * ((a + 1) - (a - 1) * cw - t)]
            acoef = [(a + 1) + (a - 1) * cw + t,
                     -2 * ((a - 1) + (a + 1) * cw),
                     (a + 1) + (a - 1) * cw - t]
        else:
            b = [a * ((a + 1) + (a - 1) * cw + t),
                 -2 * a * ((a - 1) + (a + 1) * cw),
                 a * ((a + 1) + (a - 1) * cw - t)]
            acoef = [(a + 1) - (a - 1) * cw + t,
                     2 * ((a - 1) - (a + 1) * cw),
                     (a + 1) - (a - 1) * cw - t]
    elif shape == "peaking":
        a = 10.0 ** (gain_db / 40.0)
        b = [1 + alpha * a, -2 * cw, 1 - alpha * a]
        acoef = [1 + alpha / a, -2 * cw, 1 - alpha / a]
    elif shape == "lowpass":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        acoef = [1 + alpha, -2 * cw, 1 - alpha]
    elif shape == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        acoef = [1 + alpha, -2 * cw, 1 - alpha]
    elif shape == "notch":
        b = [1, -2 * cw, 1]
        acoef = [1 + alpha, -2 * cw, 1 - alpha]
    elif shape == "bandpass":  # constant 0 dB peak gain
        b = [alpha, 0, -alpha]
        acoef = [1 + alpha, -2 * cw, 1 - alpha]
    elif shape == "allpass":
        b = [1 - alpha, -2 * cw, 1 + alpha]
        acoef = [1 + alpha, -2 * cw, 1 - alpha]
    else:
        raise ValueError(shape)
    b = np.array(b, dtype=np.float64) / acoef[0]
    acoef = np.array(acoef, dtype=np.float64) / acoef[0]
    return b, acoef


def biquad_run(x, b, a):
    if _lfilter is not None:
        return _lfilter(b, a, x, axis=0)
    y = np.zeros_like(x)
    for n in range(len(x)):
        acc = b[0] * x[n]
        if n >= 1:
            acc += b[1] * x[n - 1] - a[1] * y[n - 1]
        if n >= 2:
            acc += b[2] * x[n - 2] - a[2] * y[n - 2]
        y[n] = acc
    return y


def freq_response_db(shape, sr, freq, q, gain_db, probes):
    b, a = biquad_coeffs(shape, sr, freq, q, gain_db)
    out = []
    for f in probes:
        z = np.exp(-2j * np.pi * f / sr)
        h = (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
        out.append(float(20 * np.log10(abs(h))))
    return out


# --------------------------------------------------------------- dynamics
def _envelope(level, sr, attack_ms, release_ms):
    """Peak envelope with separate attack/release one-pole smoothing."""
    atk = math.exp(-1.0 / max(1.0, sr * attack_ms / 1000.0))
    rel = math.exp(-1.0 / max(1.0, sr * release_ms / 1000.0))
    env = np.empty_like(level)
    e = 0.0
    for n, v in enumerate(level):
        c = atk if v > e else rel
        e = c * e + (1 - c) * v
        env[n] = e
    return env


def compressor(x, sr, threshold_db=-18.0, ratio=4.0, attack_ms=10.0,
               release_ms=100.0, knee_db=6.0, makeup_db=0.0):
    ratio = max(1.0, ratio)
    if ratio <= 1.0001 and makeup_db == 0.0:
        return x.copy(), np.zeros(len(x))
    level = np.max(np.abs(x), axis=1)
    env_db = lin_to_db(_envelope(level, sr, attack_ms, release_ms))
    over = env_db - threshold_db
    # Soft-knee static curve (gain reduction in dB, <= 0).
    slope = 1.0 / ratio - 1.0
    gr = np.where(over <= -knee_db / 2, 0.0,
                  np.where(over >= knee_db / 2, slope * over,
                           slope * (over + knee_db / 2) ** 2 / (2 * max(knee_db, 1e-6))))
    gain = db_to_lin(gr + makeup_db)
    return x * gain[:, None], gr


def limiter(x, sr, threshold_db=-1.0, release_ms=100.0, lookahead_ms=0.0):
    """Peak limiter. Graph-format limiter nodes carry no lookahead, so the
    default is a zero-latency envelope limiter; lookahead>0 delays the
    signal (latency declared by the caller) for a true ceiling."""
    ceiling = float(db_to_lin(threshold_db))
    level = np.max(np.abs(x), axis=1)
    if lookahead_ms > 0:
        la = int(sr * lookahead_ms / 1000.0)
        # Gain must already be down when the peak arrives: look ahead by
        # taking the max of the next `la` samples.
        padded = np.concatenate([level, np.zeros(la)])
        ahead = np.maximum.reduce([padded[i:i + len(level)] for i in range(la + 1)]) \
            if la <= 512 else np.array([padded[i:i + la + 1].max() for i in range(len(level))])
        target = np.minimum(1.0, ceiling / np.maximum(ahead, 1e-12))
        x = np.concatenate([np.zeros((la, 2)), x])[:len(x)] if la else x
    else:
        target = np.minimum(1.0, ceiling / np.maximum(level, 1e-12))
    # Instant attack, smoothed release (gain only rises slowly).
    rel = math.exp(-1.0 / max(1.0, sr * release_ms / 1000.0))
    gain = np.empty(len(x))
    g = 1.0
    for n, t in enumerate(target):
        g = t if t < g else rel * g + (1 - rel) * t
        gain[n] = g
    return x * gain[:, None], lin_to_db(gain)


def gate(x, sr, threshold_db=-50.0, attack_ms=5.0, hold_ms=50.0,
         release_ms=100.0, range_db=80.0):
    level = np.max(np.abs(x), axis=1)
    env = _envelope(level, sr, attack_ms, release_ms)
    open_ = lin_to_db(env) >= threshold_db
    hold = int(sr * hold_ms / 1000.0)
    if hold > 0:  # extend open regions by the hold time
        idx = np.where(open_)[0]
        for i in idx:
            open_[i:i + hold] = True
    floor = float(db_to_lin(-abs(range_db)))
    target = np.where(open_, 1.0, floor)
    atk = math.exp(-1.0 / max(1.0, sr * attack_ms / 1000.0))
    rel = math.exp(-1.0 / max(1.0, sr * release_ms / 1000.0))
    gain = np.empty(len(x))
    g = floor
    for n, t in enumerate(target):
        c = atk if t > g else rel
        g = c * g + (1 - c) * t
        gain[n] = g
    return x * gain[:, None]


def deesser(x, sr, freq=6000.0, threshold_db=-24.0, ratio=4.0, amount=1.0):
    """Split-band de-esser: compress only the sibilance band."""
    b, a = biquad_coeffs("highpass", sr, freq, 0.7071)
    band = biquad_run(x, b, a)
    rest = x - band
    band_c, _ = compressor(band, sr, threshold_db, ratio, 1.0, 60.0, 6.0, 0.0)
    return rest + band * (1 - amount) + band_c * amount


# ------------------------------------------------------------ delay / verb
def _frac_read(buf, pos):
    i = int(math.floor(pos))
    frac = pos - i
    return buf[i % len(buf)] * (1 - frac) + buf[(i + 1) % len(buf)] * frac


def delay(x, sr, time_ms=250.0, feedback=0.35, damping_hz=8000.0,
          max_delay_ms=8000.0, wet=1.0):
    """Feedback delay; returns the wet signal only (graph mixes dry/wet).
    Damping is a one-pole lowpass inside the feedback path. Delay time
    is rounded to whole frames and processed in delay-length chunks
    (vectorised); the Kotlin host uses fractional reads."""
    n = len(x)
    d = max(1, int(round(sr * time_ms / 1000.0)))
    fb = float(np.clip(feedback, -0.98, 0.98))
    damp = 1.0 - math.exp(-2 * math.pi * min(damping_hz, sr / 2) / sr)
    buf = np.zeros((n, 2))          # what was written into the line
    low = np.zeros((n, 2))          # damped tap
    tap = np.zeros((n, 2))
    zi = np.zeros((1, 2))
    for start in range(0, n, d):
        end = min(n, start + d)
        if start >= d:
            tap[start:end] = buf[start - d:end - d]
        elif start > 0:
            tap[d:end] = buf[0:end - d]
        if _lfilter is not None:
            seg, zi = _lfilter([damp], [1.0, -(1.0 - damp)],
                               tap[start:end], axis=0, zi=zi)
        else:
            seg = np.empty((end - start, 2))
            state = zi[0] / max(damp, 1e-12) if damp else np.zeros(2)
            for i in range(end - start):
                state = state + damp * (tap[start + i] - state)
                seg[i] = state
            zi = (state * damp)[None, :]
        low[start:end] = seg
        buf[start:end] = x[start:end] + fb * seg
    return tap * wet


def allpass(x, sr, time_ms=5.0, feedback=0.5, max_delay_ms=2000.0):
    """Schroeder allpass diffuser (reverb building block), chunked
    like delay()."""
    n = len(x)
    d = max(1, int(round(sr * time_ms / 1000.0)))
    g = float(np.clip(feedback, -0.98, 0.98))
    v = np.zeros((n, 2))
    tap = np.zeros((n, 2))
    for start in range(0, n, d):
        end = min(n, start + d)
        if start >= d:
            tap[start:end] = v[start - d:end - d]
        elif start > 0:
            tap[d:end] = v[0:end - d]
        v[start:end] = x[start:end] + g * tap[start:end]
    return tap - g * v


# Freeverb-style comb/allpass network (public-domain structure, own code).
_COMBS = [1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617]
_ALLPASSES = [556, 441, 341, 225]


def reverb(x, sr, room=0.5, damping=0.5, wet=0.3, dry=1.0, width=1.0,
           pre_delay_ms=0.0):
    scale = sr / 44100.0
    fb = 0.70 + 0.28 * float(np.clip(room, 0, 1))
    damp = float(np.clip(damping, 0, 1)) * 0.4
    src = x
    if pre_delay_ms > 0:
        pd = int(sr * pre_delay_ms / 1000.0)
        src = np.concatenate([np.zeros((pd, 2)), x])[:len(x)]
    wet_sig = np.zeros_like(x)
    for ch in range(2):
        spread = 23 if ch else 0
        acc = np.zeros(len(x))
        for base in _COMBS:
            size = int((base + spread) * scale)
            buf = np.zeros(size)
            low = 0.0
            idx = 0
            inp = src[:, ch]
            out = np.empty(len(x))
            for n in range(len(x)):
                tap = buf[idx]
                low = tap * (1 - damp) + low * damp
                buf[idx] = inp[n] + low * fb
                out[n] = tap
                idx = (idx + 1) % size
            acc += out
        for base in _ALLPASSES:
            size = int((base + spread) * scale)
            buf = np.zeros(size)
            idx = 0
            out = np.empty(len(x))
            for n in range(len(x)):
                tap = buf[idx]
                v = acc[n] + 0.5 * tap
                buf[idx] = v
                out[n] = tap - 0.5 * v
                idx = (idx + 1) % size
            acc = out
        wet_sig[:, ch] = acc * 0.08
    if width < 1.0:
        mid = wet_sig.mean(axis=1, keepdims=True)
        wet_sig = mid + (wet_sig - mid) * width
    return x * dry + wet_sig * wet


def convolution(x, sr, impulse, mix=1.0):
    """Direct/FFT convolution with a supplied impulse (stereo or mono)."""
    ir = np.asarray(impulse, dtype=np.float64)
    if ir.ndim == 1:
        ir = np.stack([ir, ir], axis=1)
    n = len(x) + len(ir) - 1
    size = 1 << int(math.ceil(math.log2(max(n, 1))))
    wet = np.empty((len(x), 2))
    for ch in range(2):
        wet[:, ch] = np.fft.irfft(
            np.fft.rfft(x[:, ch], size) * np.fft.rfft(ir[:, ch], size), size)[:len(x)]
    return x * (1 - mix) + wet * mix


def synth_impulse(sr, seconds=1.2, decay=3.0, seed=7):
    """Deterministic decaying-noise room impulse (no third-party IR)."""
    rng = np.random.default_rng(seed)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    env = np.exp(-decay * t / seconds * 3)
    ir = rng.standard_normal((n, 2)) * env[:, None]
    ir *= 0.5 / max(1e-9, np.abs(ir).max())
    return ir


# -------------------------------------------------------------- modulation
def modulated_delay(x, sr, rate_hz=0.5, depth_ms=2.0, base_ms=7.0,
                    feedback=0.0, mix=0.5, phase_spread=0.25):
    """Chorus (base ~7-25 ms, low feedback) / flanger (base <5 ms,
    high feedback) share this LFO delay line."""
    frames = int(sr * (base_ms + depth_ms + 5) / 1000.0) + 4
    buf = np.zeros((frames, 2))
    y = np.zeros_like(x)
    w = 0
    fb = float(np.clip(feedback, -0.95, 0.95))
    for n in range(len(x)):
        for ch in range(2):
            lfo = math.sin(2 * math.pi * (rate_hz * n / sr + phase_spread * ch))
            d = max(1.0, sr * (base_ms + depth_ms * lfo) / 1000.0)
            tap = _frac_read(buf[:, ch:ch + 1], w - d)[0]
            buf[w, ch] = x[n, ch] + fb * tap
            y[n, ch] = x[n, ch] * (1 - mix) + tap * mix
        w = (w + 1) % frames
    return y


def phaser(x, sr, rate_hz=0.5, depth=0.7, stages=4, feedback=0.3, mix=0.5):
    """Cascade of swept first-order allpasses mixed with dry."""
    y = np.zeros_like(x)
    state = np.zeros((stages, 2, 2))  # per stage/channel: x[n-1], y[n-1]
    fb_sig = np.zeros(2)
    for n in range(len(x)):
        lfo = 0.5 + 0.5 * math.sin(2 * math.pi * rate_hz * n / sr)
        freq = 200.0 * (20.0 ** (depth * lfo))  # 200 Hz .. 4 kHz sweep
        t = math.tan(math.pi * min(freq, sr * 0.45) / sr)
        c = (t - 1) / (t + 1)
        sig = x[n] + feedback * fb_sig
        for s in range(stages):
            out = c * sig + state[s, :, 0] - c * state[s, :, 1]
            state[s, :, 0] = sig
            state[s, :, 1] = out
            sig = out
        fb_sig = sig
        y[n] = x[n] * (1 - mix) + sig * mix
    return y


def tremolo(x, sr, rate_hz=5.0, depth=0.5):
    t = np.arange(len(x)) / sr
    gain = 1.0 - depth * (0.5 + 0.5 * np.sin(2 * np.pi * rate_hz * t))
    return x * gain[:, None]


def ring_mod(x, sr, freq=100.0, mix=1.0):
    t = np.arange(len(x)) / sr
    carrier = np.sin(2 * np.pi * freq * t)[:, None]
    return x * (1 - mix) + x * carrier * mix


def distortion(x, drive_db=12.0, mix=1.0):
    drive = float(db_to_lin(drive_db))
    wet = np.tanh(x * drive) / max(1e-9, math.tanh(drive * 0.5))
    return x * (1 - mix) + wet * mix


# ------------------------------------------------------- spectral / pitch
def spectral_denoise(x, sr, amount=0.7, floor_db=-24.0, fft=2048, hop=512):
    """Classical spectral-gate stand-in (not an ML denoiser): estimates a
    per-bin noise floor from the quietest frames and attenuates bins
    near it. Needs the whole clip (offline / lookahead)."""
    window = np.hanning(fft)
    # Pad both ends so the OLA window norm never approaches zero on
    # real samples (dividing by a near-zero norm explodes the edges).
    padded = np.concatenate([np.zeros((fft, 2)), x, np.zeros((fft, 2))])
    out = np.zeros_like(padded)
    norm = np.zeros(len(padded))
    frames = []
    starts = list(range(0, len(padded) - fft + 1, hop))
    for start in starts:
        seg = padded[start:start + fft] * window[:, None]
        frames.append(np.fft.rfft(seg, axis=0))
    mags = np.stack([np.abs(f) for f in frames])          # (T, bins, ch)
    # 10th-percentile magnitude underestimates the mean noise magnitude
    # of a Rayleigh-distributed bin by ~2.8x; correct for that.
    noise = np.percentile(mags, 10, axis=0) * 2.8         # (bins, ch)
    floor = float(db_to_lin(floor_db))
    for i, spec in enumerate(frames):
        mag = np.abs(spec)
        # Wiener-style gain with 1.5x over-subtraction.
        gain = np.sqrt(np.maximum(
            1.0 - (1.5 * noise / np.maximum(mag, 1e-12)) ** 2, floor ** 2))
        gain = (1 - amount) + amount * gain
        seg = np.fft.irfft(spec * gain, n=fft, axis=0) * window[:, None]
        start = starts[i]
        out[start:start + fft] += seg
        norm[start:start + fft] += window ** 2
    norm[norm < 1e-8] = 1.0
    return (out / norm[:, None])[fft:fft + len(x)]


def pitch_shift(x, sr, semitones=0.0, grain=2048):
    """Granular (OLA) pitch shift, duration preserved. Classical
    stand-in; formants shift with pitch (no PSOLA/phase vocoder)."""
    if abs(semitones) < 1e-6:
        return x.copy()
    ratio = 2.0 ** (semitones / 12.0)
    hop = grain // 4
    window = np.hanning(grain)
    out = np.zeros_like(x)
    norm = np.zeros(len(x))
    read = 0.0
    write = 0
    while write + grain <= len(x):
        # Resample one grain by `ratio`, then overlap-add at fixed hop.
        src_idx = read + np.arange(grain) * ratio
        i0 = np.floor(src_idx).astype(int)
        frac = (src_idx - i0)[:, None]
        i0c = np.clip(i0, 0, len(x) - 2)
        seg = x[i0c] * (1 - frac) + x[i0c + 1] * frac
        seg = seg * window[:, None]
        out[write:write + grain] += seg
        norm[write:write + grain] += window
        write += hop
        read += hop  # same advance as write keeps duration
        if read + grain * ratio >= len(x):
            read = max(0.0, len(x) - grain * ratio - 1)
    norm[norm < 1e-8] = 1.0
    return out / norm[:, None]


def time_stretch(x, sr, factor=1.0, grain=2048):
    """OLA time stretch; factor>1 lengthens. Output length changes, so
    this is an offline/clip-level operation, not a realtime node."""
    if abs(factor - 1.0) < 1e-6:
        return x.copy()
    hop_out = grain // 4
    hop_in = hop_out / factor
    out_len = int(len(x) * factor)
    window = np.hanning(grain)
    out = np.zeros((out_len + grain, 2))
    norm = np.zeros(out_len + grain)
    read, write = 0.0, 0
    while write + grain <= len(out) and int(read) + grain <= len(x):
        seg = x[int(read):int(read) + grain] * window[:, None]
        out[write:write + grain] += seg
        norm[write:write + grain] += window
        write += hop_out
        read += hop_in
    norm[norm < 1e-8] = 1.0
    return (out / norm[:, None])[:out_len]


def backwards(x):
    """Reverse the clip (offline only; a realtime node cannot)."""
    return x[::-1].copy()


def tone(sr, seconds, freq=1000.0, waveform="sine", gain_db=-12.0):
    t = np.arange(int(sr * seconds)) / sr
    phase = 2 * np.pi * freq * t
    if waveform == "triangle":
        sig = 2 * np.abs(2 * (t * freq - np.floor(t * freq + 0.5))) - 1
    elif waveform == "square":
        sig = np.sign(np.sin(phase))
    elif waveform == "sawtooth":
        sig = 2 * (t * freq - np.floor(t * freq + 0.5))
    else:
        sig = np.sin(phase)
    return np.stack([sig, sig], axis=1) * float(db_to_lin(gain_db))


def spectrum_bands(x, sr, bands=64, fmin=20.0, fmax=20000.0):
    """64 log-spaced band levels in dBFS for aurea_audio_spectrum.
    Uses the most recent 4096 frames, Hann window, peak per band."""
    seg = x[-4096:] if len(x) > 4096 else x
    if len(seg) < 64:
        return [-90.0] * bands
    mono = seg.mean(axis=1) * np.hanning(len(seg))
    mag = np.abs(np.fft.rfft(mono)) * 2.0 / max(1.0, np.hanning(len(seg)).sum())
    freqs = np.fft.rfftfreq(len(seg), 1.0 / sr)
    edges = np.exp(np.linspace(math.log(fmin), math.log(min(fmax, sr / 2)), bands + 1))
    out = []
    for i in range(bands):
        sel = (freqs >= edges[i]) & (freqs < edges[i + 1])
        peak = mag[sel].max() if sel.any() else 1e-9
        out.append(float(max(-90.0, 20 * np.log10(max(peak, 1e-9)))))
    return out


# ------------------------------------------------------------ graph runner
def eval_binding(binding, values):
    if isinstance(binding, dict):
        v = values.get(binding["param"], 0.0)
        if isinstance(v, bool):
            v = 1.0 if v else 0.0
        return float(v) * binding.get("scale", 1.0) + binding.get("offset", 0.0)
    if isinstance(binding, bool):
        return 1.0 if binding else 0.0
    return float(binding)


def run_graph(graph, values, x, sr=SR, impulses=None):
    """Execute a converted graph. `values` maps param id -> value
    (defaults already merged by the caller). Returns stereo output."""
    signals = {}
    for node in graph["nodes"]:
        ntype = node["type"]
        inputs = [signals[i] for i in node.get("inputs", [])]
        c = {k: eval_binding(v, values)
             for k, v in node.get("controls", {}).items()
             if not isinstance(v, list)}
        if ntype == "input":
            y = x
        elif ntype == "gain":
            y = inputs[0] * c.get("gain", 1.0)
        elif ntype == "mix":
            gains = [eval_binding(g, values)
                     for g in node["controls"].get("gains", [])]
            y = sum(sig * (gains[i] if i < len(gains) else 1.0)
                    for i, sig in enumerate(inputs))
        elif ntype == "eq":
            # Graph eq nodes are peaking bands; 0 dB is exact identity.
            if abs(c.get("gainDb", 0.0)) < 1e-9:
                y = inputs[0]
            else:
                b, a = biquad_coeffs("peaking", sr, c["frequency"],
                                     c.get("q", 1.0), c["gainDb"])
                y = biquad_run(inputs[0], b, a)
        elif ntype in ("lowpass", "highpass"):
            b, a = biquad_coeffs(ntype, sr, c["frequency"],
                                 c.get("q", 0.70710678))
            y = biquad_run(inputs[0], b, a)
        elif ntype == "compressor":
            y, _ = compressor(inputs[0], sr, c.get("thresholdDb", 0.0),
                              c.get("ratio", 1.0), c.get("attackMs", 10.0),
                              c.get("releaseMs", 100.0), c.get("kneeDb", 6.0),
                              c.get("makeupDb", 0.0))
        elif ntype == "limiter":
            y, _ = limiter(inputs[0], sr, c.get("thresholdDb", 0.0),
                           c.get("releaseMs", 100.0))
        elif ntype == "gate":
            y = gate(inputs[0], sr, c.get("thresholdDb", -50.0),
                     c.get("attackMs", 5.0), c.get("holdMs", 50.0),
                     c.get("releaseMs", 100.0), c.get("rangeDb", 80.0))
        elif ntype == "delay":
            y = delay(inputs[0], sr, c.get("timeMs", 250.0),
                      c.get("feedback", 0.0), c.get("dampingHz", 8000.0),
                      c.get("maxDelayMs", 8000.0))
        elif ntype == "allpass":
            y = allpass(inputs[0], sr, c.get("timeMs", 5.0),
                        c.get("feedback", 0.0), c.get("maxDelayMs", 2000.0))
        elif ntype == "convolution":
            ir = (impulses or {}).get(node.get("impulse")) \
                or synth_impulse(sr)
            y = convolution(inputs[0], sr, ir, c.get("mix", 1.0))
        elif ntype == "reverb":
            y = reverb(inputs[0], sr, c.get("room", 0.5),
                       c.get("damping", 0.5), c.get("wet", 0.3),
                       c.get("dry", 1.0), c.get("width", 1.0),
                       c.get("preDelayMs", 0.0))
        elif ntype == "chorus":
            y = modulated_delay(inputs[0], sr, c.get("rateHz", 0.5),
                                c.get("depthMs", 2.0), c.get("baseMs", 12.0),
                                c.get("feedback", 0.0), c.get("mix", 0.5))
        elif ntype == "flanger":
            y = modulated_delay(inputs[0], sr, c.get("rateHz", 0.25),
                                c.get("depthMs", 1.0), c.get("baseMs", 2.5),
                                c.get("feedback", 0.5), c.get("mix", 0.5))
        elif ntype == "phaser":
            y = phaser(inputs[0], sr, c.get("rateHz", 0.5),
                       c.get("depth", 0.7), int(c.get("stages", 4)),
                       c.get("feedback", 0.3), c.get("mix", 0.5))
        elif ntype == "tremolo":
            y = tremolo(inputs[0], sr, c.get("rateHz", 5.0),
                        c.get("depth", 0.5))
        elif ntype == "ringmod":
            y = ring_mod(inputs[0], sr, c.get("frequency", 100.0),
                         c.get("mix", 1.0))
        elif ntype == "distortion":
            y = distortion(inputs[0], c.get("driveDb", 12.0),
                           c.get("mix", 1.0))
        elif ntype == "deesser":
            y = deesser(inputs[0], sr, c.get("frequency", 6000.0),
                        c.get("thresholdDb", -24.0), c.get("ratio", 4.0),
                        c.get("amount", 1.0))
        elif ntype == "denoise":
            y = spectral_denoise(inputs[0], sr, c.get("amount", 0.7),
                                 c.get("floorDb", -24.0))
        elif ntype == "restore":
            # Slice 0033 classical restoration (host: ClassicalRestoreStage).
            # Offline here: latency compensated by run_offline.
            import classical_restore as _cr
            flat = inputs[0].reshape(-1).tolist()
            out = _cr.run_offline(sr, node.get("mode", "denoise"),
                                  min(1.0, max(0.0, c.get("amount", 0.7))),
                                  flat, len(inputs[0]))
            y = np.asarray(out, dtype=np.float64).reshape(-1, 2)
        elif ntype == "pitch":
            y = pitch_shift(inputs[0], sr, c.get("semitones", 0.0))
        else:
            raise ValueError(f"unknown node type {ntype}")
        signals[node["id"]] = np.asarray(y, dtype=np.float64)
    return signals[graph["output"]]


# ------------------------------------------------------------------- tests
def _sine(sr, freq, seconds, amp=0.5):
    t = np.arange(int(sr * seconds)) / sr
    sig = amp * np.sin(2 * np.pi * freq * t)
    return np.stack([sig, sig], axis=1)


def _rms_db(x):
    return float(20 * np.log10(max(1e-12, np.sqrt(np.mean(x ** 2)))))


def run_tests():
    sr = SR
    results = {}

    # EQ: +12 dB peaking at 1 kHz, response at centre / far away.
    resp = freq_response_db("peaking", sr, 1000, 1.0, 12.0, [100, 1000, 10000])
    results["eq_peak_+12db"] = {"at_100hz": resp[0], "at_1khz": resp[1],
                                "at_10khz": resp[2]}
    # Lowpass/highpass -3 dB at cutoff (Q=0.7071).
    results["lowpass_1khz"] = dict(zip(
        ["100hz", "1khz", "10khz"],
        freq_response_db("lowpass", sr, 1000, 0.7071, 0, [100, 1000, 10000])))
    results["highpass_1khz"] = dict(zip(
        ["100hz", "1khz", "10khz"],
        freq_response_db("highpass", sr, 1000, 0.7071, 0, [100, 1000, 10000])))
    # Neutral identity for every filter shape at 0 dB / unity.
    x = _sine(sr, 440, 0.25) + 0.1 * np.random.default_rng(1).standard_normal((sr // 4, 2))
    ident = {}
    for shape in ("peaking", "lowshelf", "highshelf"):
        b, a = biquad_coeffs(shape, sr, 1000, 1.0, 0.0)
        ident[shape] = float(np.abs(biquad_run(x, b, a) - x).max())
    y, gr = compressor(x, sr, 0.0, 1.0, 10, 100, 6, 0.0)
    ident["compressor_ratio1"] = float(np.abs(y - x).max())
    y, _ = limiter(x * 0.5, sr, 0.0)
    ident["limiter_below_ceiling"] = float(np.abs(y - x * 0.5).max())
    ident["pitch_0st"] = float(np.abs(pitch_shift(x, sr, 0.0) - x).max())
    ident["stretch_1x"] = float(np.abs(time_stretch(x, sr, 1.0) - x).max())
    results["neutral_identity_max_err"] = ident

    # Compressor: -6 dBFS sine, threshold -18, ratio 4 -> GR ~ -9 dB.
    loud = _sine(sr, 1000, 1.0, amp=float(db_to_lin(-6)))
    y, gr = compressor(loud, sr, -18, 4, 5, 100, 0, 0)
    results["compressor"] = {
        "input_peak_db": float(lin_to_db(np.abs(loud).max())),
        "steady_gr_db": float(np.median(gr[sr // 2:])),
        "output_rms_db": _rms_db(y[sr // 2:]),
        "expected_gr_db": -9.0}
    # Limiter ceiling.
    y, _ = limiter(_sine(sr, 1000, 0.5, amp=2.0), sr, -1.0)
    results["limiter"] = {"ceiling_db": -1.0,
                          "output_peak_db": float(lin_to_db(np.abs(y).max()))}
    # Gate: quiet noise below threshold attenuated by range.
    rng = np.random.default_rng(2)
    quiet = 0.001 * rng.standard_normal((sr, 2))
    y = gate(quiet, sr, -40, 5, 50, 100, 60)
    results["gate"] = {"input_rms_db": _rms_db(quiet),
                       "output_rms_db": _rms_db(y[sr // 2:])}
    # Delay: impulse echo at exactly timeMs, feedback decay ratio.
    imp = np.zeros((sr, 2)); imp[0] = 1.0
    y = delay(imp, sr, 250.0, 0.5, 20000.0)
    peaks = [int(np.argmax(np.abs(y[i:i + sr // 4, 0]))) + i
             for i in (0, sr // 4, sr // 2)]
    results["delay"] = {"echo_frames": peaks,
                        "echo_ms": [p * 1000 / sr for p in peaks],
                        "echo_amps": [float(y[p, 0]) for p in peaks]}
    # Reverb tail energy after impulse.
    y = reverb(imp, sr, room=0.8, damping=0.4, wet=1.0, dry=0.0)
    results["reverb"] = {
        "tail_rms_0_100ms_db": _rms_db(y[:sr // 10]),
        "tail_rms_500_1000ms_db": _rms_db(y[sr // 2:]),
        "finite": bool(np.isfinite(y).all())}
    # Chorus/flanger/phaser/tremolo/ringmod: finite + changed.
    src = _sine(sr, 440, 0.5)
    for name, fn in [("chorus", lambda: modulated_delay(src, sr, 0.8, 3, 15, 0, 0.5)),
                     ("flanger", lambda: modulated_delay(src, sr, 0.25, 1, 2.5, 0.6, 0.5)),
                     ("phaser", lambda: phaser(src, sr)),
                     ("tremolo", lambda: tremolo(src, sr, 5, 0.8)),
                     ("ringmod", lambda: ring_mod(src, sr, 100))]:
        y = fn()
        results[name] = {"rms_in_db": _rms_db(src), "rms_out_db": _rms_db(y),
                         "changed": bool(np.abs(y - src).max() > 1e-3),
                         "finite": bool(np.isfinite(y).all())}
    # Denoise: speech-like harmonic bursts with pauses + white noise.
    # (A stationary tone defeats minimum-statistics noise estimation;
    # that limitation is documented, ML denoisers are the real answer.)
    rng = np.random.default_rng(3)
    t = np.arange(sr * 2) / sr
    clean = np.zeros((sr * 2, 2))
    for s in range(4):
        seg = slice(s * sr // 2, s * sr // 2 + sr // 4)
        sig = (0.3 * np.sin(2 * np.pi * 220 * t[seg])
               + 0.15 * np.sin(2 * np.pi * 440 * t[seg])
               + 0.08 * np.sin(2 * np.pi * 880 * t[seg]))
        clean[seg] = sig[:, None]
    noisy = clean + 0.05 * rng.standard_normal(clean.shape)
    y = spectral_denoise(noisy, sr, amount=0.9)
    def snr(sig):
        return float(10 * np.log10(np.mean(clean ** 2) /
                                   max(1e-15, np.mean((sig - clean) ** 2))))
    results["denoise"] = {"snr_in_db": snr(noisy), "snr_out_db": snr(y)}
    # Pitch +12 st: dominant frequency doubles.
    y = pitch_shift(_sine(sr, 440, 1.0), sr, 12.0)
    mag = np.abs(np.fft.rfft(y[sr // 4:3 * sr // 4, 0] * np.hanning(sr // 2)))
    results["pitch_+12st"] = {
        "dominant_hz": float(np.fft.rfftfreq(sr // 2, 1 / sr)[np.argmax(mag)])}
    # Time stretch 2x length.
    results["stretch_2x"] = {"in_frames": sr // 2,
                             "out_frames": len(time_stretch(src, sr, 2.0))}
    # De-esser reduces 8 kHz band more than 500 Hz.
    for f in (500, 8000):
        s = _sine(sr, f, 0.5, amp=0.8)
        results[f"deesser_{f}hz"] = {"rms_in_db": _rms_db(s),
                                     "rms_out_db": _rms_db(deesser(s, sr))}
    # Spectrum bands: 1 kHz sine peaks in the 1 kHz band.
    bands = spectrum_bands(_sine(sr, 1000, 0.5, amp=0.5), sr)
    edges = np.exp(np.linspace(math.log(20), math.log(20000), 65))
    peak_band = int(np.argmax(bands))
    results["spectrum"] = {"peak_band": peak_band,
                           "peak_band_hz": [float(edges[peak_band]),
                                            float(edges[peak_band + 1])],
                           "peak_db": bands[peak_band]}
    # Convolution with synth impulse: tail present, finite.
    y = convolution(imp, sr, synth_impulse(sr), mix=1.0)
    results["convolution"] = {"tail_rms_100_500ms_db": _rms_db(y[sr // 10:sr // 2]),
                              "finite": bool(np.isfinite(y).all())}
    return results


if __name__ == "__main__":
    res = run_tests()
    out = Path(__file__).resolve().parent.parent / "render" / "audio-results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    print("wrote", out)
