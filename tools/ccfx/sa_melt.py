"""Satori Pixel Melt and Pixel Stretch counterparts.

Both move every pixel's colour along a direction by a length that comes from its own brightness (or another
channel, or a map layer). They share one engine: a directional jump-flood. The init pass gives each pixel its reach
(the length its colour travels). Twelve passes then halve a step from 2048 px down to 1 px. In each pass a pixel looks
at the pixels one step behind it (and, for Pixel Melt, also one step behind and to the side, scaled by the spread)
and keeps the source that wins under the chosen priority. A source is valid when the pixel lies within its reach
and, sideways, within the spread cone. The state carries the exact offset to the winning source, so the final pass
samples the source with sub-pixel precision and any length up to 4096 px costs the same.

Pixel Melt: gravity drips. The reach is modulated per scanline (column bands with random separation and a moving
sine/noise modulation), quantised into melt steps, grows with Progress, widens with Spread, fades along the drip and
fades out at the layer edges.
Pixel Stretch: straight streaks. One or both directions, a response curve, threshold window, decay along the
streak, blend modes, and a Slit mode where the pixels past an anchor line repeat the line itself (stretched by the
line's brightness).
"""
from lib import F, I, A, PT, C, B, E, LI, CV, vis
from px_common import G, PX, fx

CHANNELS = ["Luminance", "Inverse Luminance", "Red", "Green", "Blue", "Alpha", "Saturation", "Map Layer Luminance"]

SAMPLE = r"""
float sm_chan(vec4 q_c, int q_m) {
    vec3 q_s = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0));
    float q_l = dot(q_s, vec3(0.2126, 0.7152, 0.0722));
    if (q_m == 0) return q_l;
    if (q_m == 1) return 1.0 - q_l;
    if (q_m == 2) return q_s.r;
    if (q_m == 3) return q_s.g;
    if (q_m == 4) return q_s.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) { float q_mx = max(q_s.r, max(q_s.g, q_s.b)), q_mn = min(q_s.r, min(q_s.g, q_s.b)); return q_mx > 1e-4 ? (q_mx - q_mn) / q_mx : 0.0; }
    return q_l;
}
"""


def engine(g, p, init_body, dir_glsl, spread_glsl, bidir_glsl, prio_glsl, prelude):
    """Adds the init pass and 12 jump passes. State texture: (offset x, offset y, reach, valid)."""
    g.add(prelude + init_body, f"{p}0", 1.0, [])
    prev = f"{p}0"
    for i in range(12):
        tgt = f"{p}{i + 1}"
        body = prelude + f"""
vec4 sm_cand(vec2 q_p, vec2 q_c, vec2 q_dir, float q_spr, bool q_bi) {{
    vec4 q_s = texture({prev}, px_uv(q_c));
    if (q_s.w < 0.5) return vec4(0.0, 0.0, 0.0, -1.0);
    if (q_c.x < 0.0 || q_c.y < 0.0 || q_c.x > aurea.layer.x || q_c.y > aurea.layer.y) return vec4(0.0, 0.0, 0.0, -1.0);
    vec2 q_off = q_s.xy + (q_p - q_c);
    float q_dd = dot(q_off, q_dir);
    if (q_bi) q_dd = abs(q_dd);
    float q_lat = abs(dot(q_off, vec2(-q_dir.y, q_dir.x)));
    if (q_dd < -0.01 || q_dd > q_s.z + 0.01 || q_lat > q_spr * q_dd + 0.51) return vec4(0.0, 0.0, 0.0, -1.0);
    return vec4(q_off, q_s.z, q_dd);
}}
float sm_score(vec4 q_c) {{
    int q_pr = int({prio_glsl} + 0.5);
    if (q_pr == 0) return q_c.w;                 // longest travel (the farthest source still reaching)
    if (q_pr == 1) return -q_c.w;                // nearest source
    return q_c.z * 4096.0 - q_c.w;               // longest reach (brightest), nearest among equals
}}
vec4 aurea_main(vec2 uv) {{
    vec2 q_p = px_px(uv);
    vec2 q_dir = {dir_glsl};
    float q_spr = {spread_glsl};
    bool q_bi = {bidir_glsl};
    float q_s = floor(4096.0 / exp2(float({i + 1})) + 0.5);
    vec4 q_best = texture({prev}, uv);
    float q_bs = -1e9;
    if (q_best.w > 0.5) {{
        float q_dd = dot(q_best.xy, q_dir);
        q_best = vec4(q_best.xy, q_best.z, q_bi ? abs(q_dd) : q_dd);
        q_bs = sm_score(q_best);
    }} else q_best = vec4(0.0, 0.0, 0.0, -1.0);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    for (int q_k = 0; q_k < 6; ++q_k) {{
        if (q_k >= 3 && !q_bi) break;
        float q_sg = q_k < 3 ? 1.0 : -1.0;
        float q_lt = float(q_k % 3 - 1) * q_spr;
        if (q_k % 3 != 1 && q_spr <= 0.0) continue;
        vec2 q_c = q_p - q_sg * q_dir * q_s + q_perp * q_s * q_lt;
        vec4 q_n = sm_cand(q_p, q_c, q_dir, q_spr, q_bi);
        if (q_n.w < 0.0) continue;
        float q_sc = sm_score(q_n);
        if (q_sc > q_bs) {{ q_bs = q_sc; q_best = q_n; }}
    }}
    if (q_best.w < 0.0) return vec4(0.0);
    return vec4(q_best.xy, q_best.z, 1.0);
}}"""
        g.add(body, tgt, 1.0, [prev])
        prev = tgt
    return prev


# ======================================================================== Pixel Melt
PM_PRE = PX + SAMPLE + r"""
vec2 pm_dir() { float q_a = meltDirection; return vec2(cos(q_a), sin(q_a)); }
"""
PM_INIT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    if (q_c.a < 0.002 && meltTransparent < 0.5) return vec4(0.0);
    int q_m = int(velocitySource + 0.5);
    float q_v = q_m == 7 ? (mapLayer_connected ? sm_chan(texture(mapLayer, aurea_layer_uv(uv)), 0) : sm_chan(q_c, 0))
                         : sm_chan(q_c, q_m);
    if (invertSource > 0.5) q_v = 1.0 - q_v;
    float q_lo = thresholdLow * 0.01, q_hi = thresholdHigh * 0.01;
    if (q_v < q_lo || q_v > q_hi) return vec4(0.0);
    float q_t = clamp((q_v - q_lo) / max(q_hi - q_lo, 1e-4), 0.0, 1.0);
    q_t = useCurve > 0.5 ? clamp(response(q_t), 0.0, 1.0) : pow(q_t, exp2(-gravityShape * 0.02));
    vec2 q_p = px_px(uv);
    vec2 q_dir = pm_dir();
    // scanline separation: bands across the melt direction with their own speed
    float q_u = dot(q_p, vec2(-q_dir.y, q_dir.x));
    float q_w = max(scanlineWidth * px_k(), 1.0);
    float q_col = floor(q_u / q_w);
    float q_h = q_hash1(vec3(q_col, randomSeed, 7.0));
    float q_sep = 1.0 - scanlineSeparation * 0.01 * q_h;
    float q_mod = modulationAmount * 0.01 * (0.6 * sin(q_col * modulationFrequency * 0.1 + aurea.time.x * modulationSpeed)
                + 0.4 * q_noise(vec3(q_col * modulationFrequency * 0.05, aurea.time.x * modulationSpeed * 0.3, randomSeed)));
    float q_r = velocity * px_k() * progress * 0.01 * q_t * max(q_sep + q_mod, 0.0);
    q_r *= 1.0 + velocityRandom * 0.01 * (q_hash1(vec3(q_p, randomSeed + 3.0)) - 0.5);
    if (meltStep > 0.0) { float q_st = meltStep * px_k(); q_r = floor(q_r / q_st + 0.5) * q_st; }
    return vec4(0.0, 0.0, max(q_r, 0.0), 1.0);
}
"""
PM_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_s = texture(pmS, uv);
    vec2 q_p = px_px(uv);
    if (q_s.w < 0.5) return q_src;
    vec2 q_q = q_p - q_s.xy;
    vec4 q_c = texture(aurea_source, px_uv(q_q));
    float q_dd = dot(q_s.xy, pm_dir());
    float q_t = q_s.z > 0.0 ? clamp(q_dd / q_s.z, 0.0, 1.0) : 0.0;
    // drip body: fade and tint toward the end, thinning by spread
    vec3 q_rgb = q_c.rgb * (1.0 - dripFade * 0.01 * q_t);
    q_rgb = mix(q_rgb, px_tolin(dripTint.rgb) * q_c.a, dripTintAmount * 0.01 * q_t);
    float q_a = q_c.a * (1.0 - dripAlphaFade * 0.01 * q_t);
    // fade at the layer edges (where the melt runs out of the frame)
    if (edgeFade > 0.0) {
        float q_e = edgeFade * px_k();
        vec2 q_L = aurea.layer.xy;
        float q_m = min(min(q_p.x, q_L.x - q_p.x), min(q_p.y, q_L.y - q_p.y));
        float q_f = smoothstep(0.0, q_e, q_m);
        q_rgb *= q_f; q_a *= q_f;
    }
    vec4 q_out = vec4(q_rgb * (q_c.a > 0.0 ? q_a / q_c.a : 0.0), q_a);
    if (meltOver > 0.5) q_out = q_out + q_src * (1.0 - q_out.a);
    if (keepAlpha > 0.5) q_out *= q_src.a > 0.0 ? 1.0 : 0.0;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def pixel_melt():
    g = G()
    last = engine(g, "pm", PM_INIT, "pm_dir()", "spread * 0.01", "false", "priority", PM_PRE)
    g.final(PM_PRE + PM_FINAL.replace("pmS", last), [last])
    params = [
        A("meltDirection", "Melt Direction", 90),
        F("velocity", "Velocity (max length px)", 400, 0, 4000),
        F("progress", "Progress (%)", 100, 0, 200),
        F("velocityRandom", "Velocity Randomness (%)", 0, 0, 200),
        E("velocitySource", "Velocity From", CHANNELS, 0),
        LI("mapLayer", "Map Layer"),
        B("invertSource", "Invert Velocity Source"),
        F("thresholdLow", "Melt Threshold Low (%)", 0, 0, 100), F("thresholdHigh", "Melt Threshold High (%)", 100, 0, 100),
        F("gravityShape", "Response (- soft, + hard)", 0, -100, 100),
        B("useCurve", "Use Response Curve"), vis(CV("response", "Response Curve"), "useCurve", True),
        F("spread", "Spread (%)", 0, 0, 100),
        F("scanlineSeparation", "Scanline Separation (%)", 30, 0, 100),
        F("scanlineWidth", "Scanline Width (px)", 2, 1, 200),
        F("modulationAmount", "Modulation Amount (%)", 0, 0, 200),
        F("modulationFrequency", "Modulation Frequency", 3, 0, 100),
        F("modulationSpeed", "Modulation Speed", 1, -20, 20),
        F("meltStep", "Melt Step (px)", 0, 0, 500),
        E("priority", "Overlap Priority", ["Longest Drip On Top", "Nearest Pixel On Top", "Brightest On Top"], 0),
        F("dripFade", "Darken Along Drip (%)", 0, 0, 100),
        F("dripAlphaFade", "Fade Along Drip (%)", 0, 0, 100),
        C("dripTint", "Drip Tint", "#FF3B6B"), F("dripTintAmount", "Drip Tint Amount (%)", 0, 0, 100),
        F("edgeFade", "Edge Fade (px)", 0, 0, 1000),
        B("meltTransparent", "Transparent Pixels Melt Too"),
        B("meltOver", "Composite Over Original", False),
        B("keepAlpha", "Keep Layer Alpha"),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Classic Melt", "set": {}},
        {"name": "Bright Drips", "set": {"thresholdLow": 55, "velocity": 600, "meltOver": True, "scanlineSeparation": 60}},
        {"name": "Dark Drips", "set": {"velocitySource": 1, "thresholdLow": 50, "velocity": 500, "meltOver": True}},
        {"name": "Liquid Spread", "set": {"spread": 25, "velocity": 350, "scanlineSeparation": 10}},
        {"name": "Wavy Scanlines", "set": {"modulationAmount": 80, "modulationFrequency": 6, "modulationSpeed": 3, "scanlineWidth": 4}},
        {"name": "Stepped Melt", "set": {"meltStep": 40, "scanlineWidth": 12, "scanlineSeparation": 70}},
        {"name": "Upward Smoke", "set": {"meltDirection": -90, "dripAlphaFade": 90, "spread": 15, "meltOver": True, "velocity": 500}},
        {"name": "Sideways Smear", "set": {"meltDirection": 0, "velocity": 700, "scanlineWidth": 1, "scanlineSeparation": 80}},
        {"name": "Burning Edges", "set": {"meltDirection": -90, "thresholdLow": 60, "dripTintAmount": 80, "dripTint": "#FF7A1A", "dripFade": 40, "meltOver": True}},
        {"name": "Glitch Columns", "set": {"scanlineWidth": 24, "scanlineSeparation": 100, "meltStep": 60, "thresholdLow": 35, "meltOver": True}},
        {"name": "Fade Out At Edges", "set": {"edgeFade": 200, "velocity": 900}},
        {"name": "Half Melted", "set": {"progress": 45, "scanlineSeparation": 50}},
    ]
    return fx("pixel-melt", "Pixel Melt", "Pixel Melt", "Distort",
              "Melts the image pixel by pixel: every pixel gets a velocity (drip length) from its brightness or another"
              " channel or a map layer, with threshold window, response curve, scanline separation and modulation,"
              " melt steps, spread, overlap priority, fade and tint along the drip and edge fade; exact to the"
              " sub-pixel for any length (directional jump flood).",
              params, g.passes, presets=presets)


# ======================================================================== Pixel Stretch
PS_PRE = PX + SAMPLE + r"""
vec2 ps_dir() { float q_a = stretchAngle; return vec2(cos(q_a), sin(q_a)); }
"""
PS_INIT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_dir = ps_dir();
    int q_mode = int(stretchMode + 0.5);
    if (q_mode == 1) {                         // slit: only pixels on the anchor line are sources
        vec2 q_a = px_pt(anchorPoint);
        float q_d = dot(q_p - q_a, q_dir);
        if (abs(q_d) > 0.5 * max(slitWidth * px_k(), 1.0)) return vec4(0.0);
    }
    if (q_c.a < 0.002) return vec4(0.0);
    int q_m = int(lengthSource + 0.5);
    float q_v = q_m == 7 ? (mapLayer_connected ? sm_chan(texture(mapLayer, aurea_layer_uv(uv)), 0) : sm_chan(q_c, 0))
                         : sm_chan(q_c, q_m);
    if (invertSource > 0.5) q_v = 1.0 - q_v;
    float q_lo = thresholdLow * 0.01, q_hi = thresholdHigh * 0.01;
    if (q_v < q_lo || q_v > q_hi) return vec4(0.0);
    float q_t = clamp((q_v - q_lo) / max(q_hi - q_lo, 1e-4), 0.0, 1.0);
    q_t = useCurve > 0.5 ? clamp(response(q_t), 0.0, 1.0) : pow(q_t, exp2(-responseShape * 0.02));
    float q_r = mix(minLength, maxLength, q_t) * px_k() * amount * 0.01;
    q_r *= 1.0 + lengthRandom * 0.01 * (q_hash1(vec3(floor(dot(q_p, vec2(-q_dir.y, q_dir.x))), randomSeed, 5.0)) - 0.5);
    return vec4(0.0, 0.0, max(q_r, 0.0), 1.0);
}
"""
PS_FINAL = r"""
vec3 ps_blend(vec3 q_b, vec3 q_s, int q_m) {
    if (q_m == 1) return max(q_b, q_s);
    if (q_m == 2) return q_b + q_s - q_b * q_s;
    if (q_m == 3) return q_b + q_s;
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_s = texture(psS, uv);
    if (q_s.w < 0.5) return int(stretchMode + 0.5) == 1 && hideUnstretched > 0.5 ? vec4(0.0) : q_src;
    vec2 q_p = px_px(uv);
    vec4 q_c = texture(aurea_source, px_uv(q_p - q_s.xy));
    float q_dd = length(q_s.xy);
    float q_t = q_s.z > 0.0 ? clamp(q_dd / q_s.z, 0.0, 1.0) : 0.0;
    float q_k = pow(1.0 - q_t, max(decayShape, 0.05));
    float q_f = mix(1.0, q_k, decay * 0.01);
    vec4 q_str = q_c * q_f;
    q_str.rgb = mix(q_str.rgb, px_tolin(streakTint.rgb) * q_str.a, streakTintAmount * 0.01 * q_t);
    int q_bm = int(blendMode + 0.5);
    vec4 q_out;
    if (q_dd < 0.5) q_out = q_src;
    else if (q_bm == 0) q_out = q_str + q_src * (1.0 - q_str.a) * (1.0 - opaqueStreaks);
    else q_out = vec4(ps_blend(q_src.rgb, q_str.rgb, q_bm), max(q_src.a, q_str.a));
    if (keepAlpha > 0.5) q_out *= q_src.a > 0.0 ? 1.0 : 0.0;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def pixel_stretch():
    g = G()
    last = engine(g, "ps", PS_INIT, "ps_dir()", "0.0", "bothDirections > 0.5", "priority", PS_PRE)
    g.final(PS_PRE + PS_FINAL.replace("psS", last), [last])
    params = [
        E("stretchMode", "Mode", ["Brightness Stretch", "Slit Stretch From Line"], 0),
        A("stretchAngle", "Stretch Direction", 0),
        B("bothDirections", "Both Directions"),
        F("amount", "Amount (%)", 100, 0, 400),
        F("minLength", "Length At Threshold (px)", 0, 0, 4000),
        F("maxLength", "Length At Full (px)", 300, 0, 4000),
        F("lengthRandom", "Length Randomness Per Line (%)", 0, 0, 200),
        E("lengthSource", "Length From", CHANNELS, 0),
        LI("mapLayer", "Map Layer"),
        B("invertSource", "Invert Length Source"),
        F("thresholdLow", "Threshold Low (%)", 30, 0, 100), F("thresholdHigh", "Threshold High (%)", 100, 0, 100),
        F("responseShape", "Response (- soft, + hard)", 0, -100, 100),
        B("useCurve", "Use Response Curve"), vis(CV("response", "Response Curve"), "useCurve", True),
        PT("anchorPoint", "Slit Anchor", (0.5, 0.5)),
        F("slitWidth", "Slit Width (px)", 1, 1, 50),
        B("hideUnstretched", "Hide Pixels Not Reached (slit)"),
        E("priority", "Overlap Priority", ["Longest Streak On Top", "Nearest Pixel On Top", "Brightest On Top"], 2),
        F("decay", "Decay Along Streak (%)", 0, 0, 100), F("decayShape", "Decay Shape", 1, 0.05, 8),
        C("streakTint", "Streak Tint", "#66CCFF"), F("streakTintAmount", "Streak Tint Amount (%)", 0, 0, 100),
        E("blendMode", "Streak Blend", ["Normal", "Lighten", "Screen", "Add"], 0),
        F("opaqueStreaks", "Opaque Streaks", 1, 0, 1),
        B("keepAlpha", "Keep Layer Alpha"),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Horizontal Highlights", "set": {}},
        {"name": "Vertical Light Streaks", "set": {"stretchAngle": 90, "bothDirections": True, "thresholdLow": 60, "decay": 80, "blendMode": 2}},
        {"name": "Long Smear", "set": {"maxLength": 900, "thresholdLow": 0, "priority": 0}},
        {"name": "Dark Stretch", "set": {"lengthSource": 1, "thresholdLow": 40, "maxLength": 400}},
        {"name": "Glowing Streaks", "set": {"thresholdLow": 65, "decay": 100, "decayShape": 2, "blendMode": 3, "bothDirections": True, "maxLength": 500}},
        {"name": "Slit Scan Right", "set": {"stretchMode": 1, "anchorPoint": [0.4, 0.5], "maxLength": 2000, "minLength": 2000, "thresholdLow": 0}},
        {"name": "Slit By Brightness", "set": {"stretchMode": 1, "stretchAngle": 90, "anchorPoint": [0.5, 0.45], "minLength": 50, "maxLength": 900, "thresholdLow": 0}},
        {"name": "Diagonal Rain", "set": {"stretchAngle": 70, "thresholdLow": 50, "lengthRandom": 120, "decay": 70, "blendMode": 1}},
        {"name": "Tinted Trails", "set": {"streakTintAmount": 70, "decay": 40, "maxLength": 450}},
        {"name": "Subtle Drag", "set": {"maxLength": 60, "thresholdLow": 0, "priority": 0}},
    ]
    return fx("pixel-stretch", "Pixel Stretch", "Pixel Stretch", "Distort",
              "Stretches pixels by their brightness with sub-pixel precision: one or both directions, length range,"
              " threshold window, response curve, per-line randomness, overlap priority, decay and tint along the"
              " streak, blend modes, and a slit mode that stretches an anchor line across the frame.",
              params, g.passes, presets=presets)


EFFECTS = [pixel_melt(), pixel_stretch()]
