from lib import F, I, A, PT, C, B, E, LI

HIST_NOTE = ("Uses AUREA frame history (uses: history), which holds one previous frame. Effects that need "
             "several past or future frames are approximated from that single frame.")

FORCE_MB = r"""
vec4 aurea_main(vec2 uv) {
    vec4 cur = cc_tex(uv);
    vec4 prev = texture(aurea_history, uv);
    float k = clamp(shutterAngle / 360.0, 0.0, 2.0) * 0.5;
    return mix(cur, prev, clamp(k, 0.0, 1.0));
}
"""

WIDE_TIME = r"""
vec4 aurea_main(vec2 uv) {
    vec4 cur = cc_tex(uv);
    vec4 prev = texture(aurea_history, uv);
    float back = max(backwardSteps, 0.0);
    float fwd = max(forwardSteps, 0.0);
    float wPrev = back / (back + fwd + 1.0);
    return mix(cur, prev, wPrev);
}
"""

TIME_BLEND = r"""
vec4 aurea_main(vec2 uv) {
    vec4 cur = cc_tex(uv);
    if (aurea.time.x <= CLEARCOND + 0.5 / max(aurea.time.z, 1.0)) return cur;
    float acc = clamp(accumulation / 100.0, 0.0, 1.0);
    vec4 raw = texture(aurea_history, uv);
    vec4 hist = raw * acc;
    int m = cc_i(transferMode);
    if (m == 0) return mix(cur, raw, acc * 0.5);
    if (m == 1) return cur + hist;
    if (m == 2) return cur + hist - cur * hist;
    if (m == 3) return max(cur, hist);
    if (m == 4) return mix(min(cur, hist), cur, step(hist.a, 0.0));
    if (m == 5) return vec4(abs(cur.rgb - hist.rgb), max(cur.a, hist.a));
    return cc_over(cur, hist);
}
"""

TB_PARAMS = lambda: [E("transferMode", "Transfer Mode",
                       ["Blend", "Add", "Screen", "Lighten", "Darken", "Difference", "Composite"], 0),
                     F("accumulation", "Accumulation", 90, 0, 100)]

EFFECTS = [
    dict(slug="force-motion-blur", name="CC Force Motion Blur", cat="Time", uses=["history"],
         desc="Blends the current frame toward the previous one over the shutter angle.",
         notes=HIST_NOTE,
         params=[F("shutterAngle", "Shutter Angle", 180, 0, 720)],
         frag=FORCE_MB),
    dict(slug="wide-time", name="CC Wide Time", cat="Time", uses=["history"],
         desc="Echo of neighbouring frames blended into the current one.",
         notes=HIST_NOTE + " Forward steps only reduce the weight of the past frame.",
         params=[I("forwardSteps", "Forward Steps", 3, 0, 32), I("backwardSteps", "Backward Steps", 3, 0, 32)],
         frag=WIDE_TIME),
    dict(slug="time-blend", name="CC Time Blend", cat="Time", uses=["history"],
         desc="Accumulates frames over time with a transfer mode (trails, light painting).",
         notes=HIST_NOTE + " When AUREA hands back the previous result the trail accumulates over many frames.",
         params=TB_PARAMS(), frag=TIME_BLEND.replace("CLEARCOND", "-1.0")),
    dict(slug="time-blend-fx", name="CC Time Blend FX", cat="Time", uses=["history"],
         desc="Time Blend with a clear point: accumulation restarts at the chosen time.",
         notes=HIST_NOTE,
         params=TB_PARAMS() + [F("clearAt", "Clear At (sec)", 0, 0, 3600)],
         frag=TIME_BLEND.replace("CLEARCOND", "clearAt")),
]
