"""Shake / camera effects: Shake Sauce 2 (procedural shake with ten styles, real motion blur and RGB split computed
from the shake signal itself, 3D tilt, auto scale and edge modes) and Camera3D Toolkit Pro Depth of Field (scene
depth based lens blur with focus by distance, linked layer or screen point, shaped bokeh and highlight bloom).

Shake signal: 1D gradient noise fBm per channel (x, y, rotation, zoom, tilt x, tilt y), shaped per style: Smooth,
Handheld (slow sway plus fast jitter), Twitchy (noise gated bursts), Jumpy (held random positions with snappy
moves), Impact (decaying ring after an impact time, optionally repeating), Earthquake (big slow plus rumble),
Vibrate, Drunk (slow sway), Explosion (violent decaying noise plus long rumble) and Heartbeat (double pulse). The
signal is analytic in time, so motion blur integrates the real transform over the shutter and the RGB split takes
the red and blue channels slightly earlier and later along the actual motion.

Depth of field: pass 1 turns scene depth into a signed circle of confusion (near negative), with an in-focus band,
near and far multipliers and a maximum; pass 2 gathers on a golden-angle spiral shaped into a disc or polygon,
scatter-as-gather weighting (a sample counts when its own blur reaches the pixel; background never bleeds over a
sharper foreground), highlight boost for bright bokeh, and a focus map view.
"""
from lib import F, A, PT, C, B, E, LY
from px_common import fx, G, PX
from lib import vis

EFFECTS = []

SS_STYLES = ["Smooth", "Handheld", "Twitchy", "Jumpy", "Impact", "Earthquake", "Vibrate", "Drunk", "Explosion", "Heartbeat"]

SS = PX + r"""
// integer hash (bit exact in the panel's JS mirror, so baked shakes equal the rendered one)
uint ss_mix(uint q_h) { q_h ^= q_h >> 16; q_h *= 0x7feb352du; q_h ^= q_h >> 15; q_h *= 0x846ca68bu; q_h ^= q_h >> 16; return q_h; }
float ss_hu(int q_i, int q_k) {
    uint q_h = uint(q_i) * 0x9E3779B1u + uint(q_k) * 0x85EBCA77u + uint(int(floor(seed))) * 0xC2B2AE3Du;
    return float(ss_mix(q_h) >> 8u) / 16777216.0;
}
float ss_gn(float q_x, int q_k) {
    float q_fl = floor(q_x), q_f = q_x - q_fl;
    int q_i = int(q_fl);
    float q_g0 = ss_hu(q_i, q_k) * 2.0 - 1.0, q_g1 = ss_hu(q_i + 1, q_k) * 2.0 - 1.0;
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(q_g0 * q_f, q_g1 * (q_f - 1.0), q_u) * 2.0;
}
float ss_fbm(float q_x, int q_c) {
    float q_s = 0.0, q_a = 1.0, q_n = 0.0;
    float q_r = clamp(roughness * 0.01, 0.0, 0.95);
    for (int q_o = 0; q_o < 4; ++q_o) {
        q_s += q_a * ss_gn(q_x * exp2(float(q_o)) + float(q_o) * 5.17 + float(q_c) * 1.731, q_c * 16 + q_o);
        q_n += q_a; q_a *= q_r;
    }
    return q_s / q_n * 1.6;
}
float ss_impact(float q_t, int q_c, bool q_boom) {
    float q_tt = q_t - impactTime;
    if (q_tt < 0.0) return 0.0;
    if (repeatEvery > 0.0) q_tt = mod(q_tt, repeatEvery);
    float q_e = exp(-decay * q_tt);
    // displacement starts at zero (the hit is a velocity kick): sine from phase 0 with a random direction and size,
    // noise faded in over the first frames
    float q_on = 1.0 - exp(-q_tt * 40.0);
    float q_h = ss_hu(q_c, 300);
    float q_dir = (q_h < 0.5 ? -1.0 : 1.0) * (0.55 + 0.9 * abs(q_h - 0.5));
    if (q_boom) return q_on * (q_e * ss_fbm(q_tt * frequency * 3.0, q_c) * 1.3 + 0.25 * exp(-decay * 0.3 * q_tt) * ss_fbm(q_tt * frequency * 6.0, q_c + 6));
    return q_e * (0.85 * q_dir * sin(6.2831853 * frequency * q_tt) + 0.35 * q_on * ss_fbm(q_tt * frequency * 2.0, q_c));
}
float ss_sig(float q_t, int q_c) {
    int q_st = int(style + 0.5);
    float q_f = frequency, q_t2 = q_t + timeOffset;
    if (q_st == 0) return ss_fbm(q_t2 * q_f, q_c);
    if (q_st == 1) return 0.8 * ss_fbm(q_t2 * q_f * 0.5, q_c) + 0.25 * ss_fbm(q_t2 * q_f * 4.0, q_c + 6);
    if (q_st == 2) {
        float q_b = smoothstep(0.55, 0.75, ss_gn(q_t2 * burstRate, 400) * 0.5 + 0.5);
        return ss_fbm(q_t2 * q_f * 2.5, q_c) * q_b * 1.4 + 0.12 * ss_fbm(q_t2 * q_f * 0.5, q_c + 6);
    }
    if (q_st == 3) {
        float q_x = q_t2 * q_f, q_k = floor(q_x), q_u = q_x - q_k;
        int q_ki = int(q_k);
        float q_a = ss_hu(q_ki, 200 + q_c) * 2.0 - 1.0, q_p = ss_hu(q_ki - 1, 200 + q_c) * 2.0 - 1.0;
        return mix(q_p, q_a, smoothstep(0.0, max(snap * 0.01, 0.001), q_u));
    }
    if (q_st == 4) return ss_impact(q_t, q_c, false);
    if (q_st == 5) return 0.9 * ss_fbm(q_t2 * q_f * 0.3, q_c) + 0.45 * ss_fbm(q_t2 * q_f * 3.0, q_c + 6);
    if (q_st == 6) return 0.7 * sin(6.2831853 * q_f * 4.0 * q_t2 + ss_hu(q_c, 300) * 6.2831853) + 0.3 * ss_fbm(q_t2 * q_f * 6.0, q_c);
    if (q_st == 7) return 0.8 * sin(6.2831853 * q_f * 0.25 * q_t2 + ss_hu(q_c, 300) * 6.2831853) + 0.3 * ss_fbm(q_t2 * q_f * 0.4, q_c);
    if (q_st == 8) return ss_impact(q_t, q_c, true);
    float q_p2 = q_t2 * q_f - floor(q_t2 * q_f);
    float q_beat = exp(-pow((q_p2 - 0.05) / 0.03, 2.0)) + 0.6 * exp(-pow((q_p2 - 0.25) / 0.04, 2.0));
    return q_c == 3 ? q_beat : q_beat * 0.3 * (ss_hu(q_c, 301) * 2.0 - 1.0);
}
float ss_env(float q_t) {
    float q_e = intensity * 0.01;
    float q_u = q_t - startTime;
    if (rampIn > 0.0) q_e *= clamp(q_u / rampIn, 0.0, 1.0);
    if (q_u < 0.0) q_e = 0.0;
    if (endTime > startTime && rampOut > 0.0) q_e *= clamp((endTime - q_t) / rampOut, 0.0, 1.0);
    if (endTime > startTime && q_t > endTime) q_e = 0.0;
    return q_e;
}
mat3 ss_rx(float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return mat3(1.0, 0.0, 0.0, 0.0, q_c, q_s, 0.0, -q_s, q_c); }
mat3 ss_ry(float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return mat3(q_c, 0.0, -q_s, 0.0, 1.0, 0.0, q_s, 0.0, q_c); }
vec2 ss_edge(vec2 q_u, int q_m) {
    if (q_m == 0) { vec2 q_f = mod(q_u, 2.0); return mix(q_f, 2.0 - q_f, step(1.0, q_f)); }
    if (q_m == 1) return fract(q_u);
    if (q_m == 2) return clamp(q_u, 0.0, 1.0);
    return q_u;
}
float ss_autoscale() {
    if (autoScale < 0.5) return 1.0;
    vec2 q_L = aurea.layer.xy;
    float q_i = intensity * 0.01 * 1.6;
    float q_tr = 2.0 * max(amplitudeX * px_k() / q_L.x, amplitudeY * px_k() / q_L.y);
    float q_rt = abs(rotationAmount) * (q_L.x + q_L.y) / (2.0 * min(q_L.x, q_L.y));
    float q_ti = (abs(tiltX) + abs(tiltY)) * 0.6;
    return 1.0 + (q_tr + q_rt + q_ti) * q_i + max(zoomAmount, 0.0) * 0.01 * intensity * 0.01;
}
// sample the source through the shake transform at time q_t
vec4 ss_tap(vec2 q_p, float q_t) {
    vec2 q_L = aurea.layer.xy;
    vec2 q_c = px_pt(center);
    float q_e = ss_env(q_t);
    vec2 q_off = vec2(amplitudeX * ss_sig(q_t, 0), amplitudeY * ss_sig(q_t, 1)) * px_k() * q_e;
    float q_r = rotationAmount * ss_sig(q_t, 2) * q_e;
    float q_z = (1.0 + zoomAmount * 0.01 * ss_sig(q_t, 3) * q_e) * ss_autoscale() * extraZoom * 0.01;
    float q_tx = tiltX * ss_sig(q_t, 4) * q_e, q_ty = tiltY * ss_sig(q_t, 5) * q_e;
    vec2 q_d = q_p - q_c - q_off;
    // undo the perspective tilt (plane through the centre, eye at focal length f)
    if (abs(q_tx) + abs(q_ty) > 1e-5) {
        float q_f = max(q_L.x, q_L.y) * 1.2;
        mat3 q_R = ss_ry(q_ty) * ss_rx(q_tx);
        vec3 q_n = q_R * vec3(0.0, 0.0, 1.0), q_eye = vec3(0.0, 0.0, -q_f), q_dir = vec3(q_d, q_f);
        float q_den = dot(q_n, q_dir);
        if (q_den <= 1e-4) return vec4(0.0);
        vec3 q_hit = q_eye + q_dir * (-dot(q_n, q_eye) / q_den);
        q_d = (transpose(q_R) * q_hit).xy;
    }
    float q_cs = cos(-q_r), q_sn = sin(-q_r);
    q_d = mat2(q_cs, q_sn, -q_sn, q_cs) * q_d / max(q_z, 0.01);
    vec2 q_u = (q_c + q_d) / q_L;
    int q_m = int(edges + 0.5);
    if (q_m == 3 && (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0)) return vec4(0.0);
    return texture(aurea_source, px_uv(ss_edge(q_u, q_m) * q_L));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_t = aurea.time.x;
    float q_fps = max(aurea.time.z, 1.0);
    int q_n = motionBlur > 0.5 ? (int(blurQuality + 0.5) == 0 ? 6 : int(blurQuality + 0.5) == 1 ? 12 : 24) : 1;
    float q_sh = shutterAngle / 360.0 / q_fps;
    float q_rgb = rgbSplit * 0.01 * 2.0 / q_fps;
    float q_j = q_jit();
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_dt = q_n > 1 ? ((float(q_i) + q_j) / float(q_n) - 0.5 + shutterPhase / 360.0) * q_sh : 0.0;
        vec4 q_s = ss_tap(q_p, q_t + q_dt);
        if (q_rgb > 0.0) {
            vec4 q_r = ss_tap(q_p, q_t + q_dt + q_rgb), q_b = ss_tap(q_p, q_t + q_dt - q_rgb);
            q_s = vec4(q_r.r, q_s.g, q_b.b, (q_r.a + q_s.a + q_b.a) / 3.0);
        }
        q_acc += q_s;
    }
    return q_acc / float(q_n);
}
"""

# presets: (name, values). Unlisted values keep the defaults below.
SS_DEFAULTS = dict(style=0, intensity=100, amplitudeX=20, amplitudeY=20, rotationAmount=1.5, zoomAmount=0, tiltX=0, tiltY=0,
                   frequency=6, roughness=45, seed=1, timeOffset=0, burstRate=1.2, snap=20, impactTime=0, decay=4,
                   repeatEvery=0, motionBlur=True, shutterAngle=180, shutterPhase=0, blurQuality=1, rgbSplit=0,
                   edges=0, autoScale=True, extraZoom=100, startTime=0, rampIn=0, endTime=0, rampOut=0)
SS_PRESETS = [
    ("Handheld Light", dict(style=1, amplitudeX=10, amplitudeY=12, rotationAmount=0.8, frequency=2.5)),
    ("Handheld Heavy", dict(style=1, amplitudeX=28, amplitudeY=32, rotationAmount=2.2, frequency=3)),
    ("Run And Gun", dict(style=1, amplitudeX=30, amplitudeY=45, rotationAmount=2.5, frequency=5, roughness=60)),
    ("Subtle Drift", dict(style=0, amplitudeX=6, amplitudeY=6, rotationAmount=0.3, frequency=0.8, motionBlur=False)),
    ("Smooth Float", dict(style=0, amplitudeX=18, amplitudeY=14, rotationAmount=1, frequency=1.2, roughness=20)),
    ("Twitch", dict(style=2, amplitudeX=40, amplitudeY=40, rotationAmount=3, frequency=10, burstRate=1.5, rgbSplit=20)),
    ("Nervous", dict(style=2, amplitudeX=18, amplitudeY=18, rotationAmount=1.2, frequency=14, burstRate=3)),
    ("Jumpy Cuts", dict(style=3, amplitudeX=35, amplitudeY=25, rotationAmount=2, frequency=4, snap=12)),
    ("Glitch Jumps", dict(style=3, amplitudeX=60, amplitudeY=10, rotationAmount=0, frequency=8, snap=2, rgbSplit=60, motionBlur=False)),
    ("Impact Hit", dict(style=4, amplitudeX=45, amplitudeY=55, rotationAmount=3, zoomAmount=6, frequency=9, decay=6)),
    ("Bass Drop", dict(style=4, amplitudeX=30, amplitudeY=70, rotationAmount=2, zoomAmount=12, frequency=7, decay=3.5, rgbSplit=35)),
    ("Punch Zoom", dict(style=4, amplitudeX=8, amplitudeY=8, rotationAmount=0.5, zoomAmount=18, frequency=5, decay=7)),
    ("Footsteps", dict(style=4, amplitudeX=4, amplitudeY=22, rotationAmount=0.6, frequency=6, decay=9, repeatEvery=0.5)),
    ("Earthquake", dict(style=5, amplitudeX=50, amplitudeY=40, rotationAmount=2, frequency=3, roughness=55)),
    ("Rumble", dict(style=5, amplitudeX=12, amplitudeY=16, rotationAmount=0.5, frequency=5, roughness=70)),
    ("Engine Vibration", dict(style=6, amplitudeX=4, amplitudeY=6, rotationAmount=0.2, frequency=9, motionBlur=True)),
    ("Drunk", dict(style=7, amplitudeX=40, amplitudeY=25, rotationAmount=5, zoomAmount=4, frequency=1, tiltX=4, tiltY=6)),
    ("Seasick", dict(style=7, amplitudeX=20, amplitudeY=35, rotationAmount=7, frequency=0.6, tiltX=6)),
    ("Explosion", dict(style=8, amplitudeX=90, amplitudeY=90, rotationAmount=5, zoomAmount=10, frequency=8, decay=2.5, rgbSplit=40)),
    ("Heartbeat", dict(style=9, amplitudeX=6, amplitudeY=6, rotationAmount=0.4, zoomAmount=6, frequency=1.2, motionBlur=False)),
    ("3D Wobble", dict(style=0, amplitudeX=8, amplitudeY=8, rotationAmount=1, frequency=1.5, tiltX=8, tiltY=10, roughness=30)),
]


def shake_sauce():
    g = G()
    g.final(SS, [])
    D = SS_DEFAULTS
    params = [
        E("style", "Style", SS_STYLES, D["style"]),
        F("intensity", "Intensity (%)", D["intensity"], 0, 1000),
        F("amplitudeX", "Shake X (px at 1920)", D["amplitudeX"], 0, 2000),
        F("amplitudeY", "Shake Y (px at 1920)", D["amplitudeY"], 0, 2000),
        A("rotationAmount", "Rotation", D["rotationAmount"], 0, 180),
        F("zoomAmount", "Zoom (%)", D["zoomAmount"], 0, 200),
        A("tiltX", "3D Tilt X", D["tiltX"], 0, 60), A("tiltY", "3D Tilt Y", D["tiltY"], 0, 60),
        F("frequency", "Frequency (Hz)", D["frequency"], 0, 60),
        F("roughness", "Roughness (%)", D["roughness"], 0, 95),
        F("seed", "Random Seed", D["seed"], 0, 10000),
        F("timeOffset", "Time Offset (s)", D["timeOffset"], -3600, 3600),
        vis(F("burstRate", "Burst Rate (Hz)", D["burstRate"], 0, 20), "style", 2),
        vis(F("snap", "Jump Snap (% of step)", D["snap"], 0, 100), "style", 3),
        F("impactTime", "Impact Time (s, layer time)", D["impactTime"], -3600, 3600),
        F("decay", "Impact Decay (per s)", D["decay"], 0, 50),
        F("repeatEvery", "Repeat Impact Every (s, 0 = once)", D["repeatEvery"], 0, 60),
        B("motionBlur", "Motion Blur", D["motionBlur"]),
        A("shutterAngle", "Shutter Angle", D["shutterAngle"], 0, 720),
        A("shutterPhase", "Shutter Phase", D["shutterPhase"], -360, 360),
        E("blurQuality", "Blur Quality", ["Draft (6)", "Normal (12)", "High (24)"], D["blurQuality"]),
        F("rgbSplit", "RGB Split (%)", D["rgbSplit"], 0, 300),
        E("edges", "Edges", ["Mirror", "Repeat", "Edge Pixels", "Transparent"], D["edges"]),
        B("autoScale", "Auto Scale (hide edges)", D["autoScale"]),
        F("extraZoom", "Scale (%)", D["extraZoom"], 10, 400),
        PT("center", "Center"),
        F("startTime", "Start Time (s, layer time)", D["startTime"], -3600, 3600), F("rampIn", "Ramp In (s)", D["rampIn"], 0, 60),
        F("endTime", "End Time (s, layer time, 0 = never)", D["endTime"], 0, 36000), F("rampOut", "Ramp Out (s)", D["rampOut"], 0, 60),
    ]
    presets = [{"name": n, "set": dict(v)} for n, v in SS_PRESETS]
    return fx("shake-sauce", "Shake Sauce 2", "Shake Sauce 2", "Distort",
              "Procedural shake for a layer or an adjustment layer: ten styles (smooth, handheld, twitchy, jumpy,"
              " impact, earthquake, vibrate, drunk, explosion, heartbeat), position, rotation, zoom and 3D tilt,"
              " frequency, roughness, seed, repeating impacts, ramps, motion blur and RGB split computed from the"
              " real motion, mirror / repeat / edge / transparent edges and auto scale. 21 presets.",
              params, g.passes, presets=presets)


EFFECTS.append(shake_sauce())

# ================================================================================================= Depth of field
DOF_COMMON = PX + r"""
float dof_maxr() { return max(maxBlur, 0.5) * px_k(); }
float dof_focus() {
    int q_m = int(focusMode + 0.5);
    if (q_m == 1 && aurea_layer_valid(focusLayer)) {
        vec3 q_d = aurea_layer_position(focusLayer) - aurea_camera_position();
        return max(dot(q_d, aurea_camera_forward()), 1.0);
    }
#ifdef AUREA_SCENE3D
    if (q_m == 2 && AUREA_DEPTH_VALID) {
        vec2 q_u = aurea_uv_from_layer(focusPoint);
        float q_s = 0.0, q_w = 0.0;
        for (int q_i = 0; q_i < 5; ++q_i) {
            vec2 q_o = q_i == 0 ? vec2(0.0) : vec2(q_i == 1 ? 1.0 : q_i == 2 ? -1.0 : 0.0, q_i == 3 ? 1.0 : q_i == 4 ? -1.0 : 0.0) * 4.0 / aurea.resolution.xy;
            float q_d = aurea_depth(q_u + q_o);
            if (q_d < 1e19) { q_s += q_d; q_w += 1.0; }
        }
        if (q_w > 0.0) return q_s / q_w;
    }
#endif
    return max(focusDistance, 1.0);
}
// signed circle of confusion in layer px (negative = in front of the focus plane)
float dof_coc(float q_d) {
    float q_F = dof_focus();
    float q_r = focusRange * 0.5;
    float q_dd = q_d > q_F + q_r ? q_d - q_r : (q_d < q_F - q_r ? q_d + q_r : q_F);
    float q_c = blurAmount * (1.0 - q_F / max(q_dd, 1.0));
    q_c *= q_c > 0.0 ? farBlur * 0.01 : nearBlur * 0.01;
    return clamp(q_c * px_k(), -dof_maxr(), dof_maxr());
}
"""

DOF_P1 = DOF_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (!AUREA_DEPTH_VALID) return vec4(0.5, 0.0, 0.0, 1.0);
    float q_d = aurea_depth(uv);
    float q_c = q_d >= 1e19 ? (skyBlur > 0.5 ? dof_maxr() * farBlur * 0.01 : 0.0) : dof_coc(q_d);
    q_c = clamp(q_c, -dof_maxr(), dof_maxr());
    return vec4(q_c / dof_maxr() * 0.5 + 0.5, 1.0, 0.0, 1.0);
}
"""

DOF_P2 = DOF_COMMON + r"""
float dof_read(vec2 q_u) { return (texture(cocMap, q_u).r - 0.5) * 2.0 * dof_maxr(); }
float dof_poly(float q_a) {
    int q_s = int(bokehShape + 0.5);
    if (q_s == 0) return 1.0;
    float q_n = q_s == 1 ? 5.0 : q_s == 2 ? 6.0 : 8.0;
    float q_k = 3.14159265 / q_n;
    float q_x = mod(q_a - bokehRotation, 2.0 * q_k) - q_k;
    return cos(q_k) / cos(q_x);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    if (!AUREA_DEPTH_VALID) return q_src;
    float q_cc = dof_read(uv);
    if (showFocus > 0.5) {
        float q_a = abs(q_cc) / dof_maxr();
        vec3 q_tint = q_cc < 0.0 ? vec3(1.0, 0.25, 0.2) : vec3(0.25, 0.45, 1.0);
        vec3 q_col = mix(vec3(0.2, 1.0, 0.35), q_tint, smoothstep(0.02, 0.25, q_a));
        return vec4(mix(q_src.rgb, q_col * q_src.a, 0.55), q_src.a);
    }
    int q_n = int(quality + 0.5) == 0 ? 32 : int(quality + 0.5) == 1 ? 64 : 128;
    float q_R = dof_maxr();
    vec2 q_p0 = px_px(uv);
    float q_j = q_jit() * 6.2831853;
    vec4 q_acc = q_src;
    float q_ws = 1.0;
    float q_bt = highlightThreshold * 0.01, q_bb = highlightBoost * 0.01;
    for (int q_i = 1; q_i < 128; ++q_i) {
        if (q_i >= q_n) break;
        float q_fi = float(q_i);
        float q_r = sqrt(q_fi / float(q_n)) * q_R;
        float q_a = q_fi * 2.39996323 + q_j;
        float q_rr = q_r * dof_poly(q_a);
        vec2 q_o = vec2(cos(q_a), sin(q_a)) * q_rr;
        vec2 q_u = px_uv(clamp(q_p0 + q_o, vec2(0.5), aurea.layer.xy - 0.5));
        float q_sc = dof_read(q_u);
        // a sample in front of this pixel counts by its own blur; one behind by the smaller of the two
        float q_reach = q_sc < q_cc ? abs(q_sc) : min(abs(q_sc), abs(q_cc));
        float q_w = smoothstep(q_rr - 1.5, q_rr + 0.5, q_reach);
        if (q_w <= 0.0) continue;
        vec4 q_s = texture(aurea_source, q_u);
        float q_l = dot(q_s.rgb, vec3(0.2126, 0.7152, 0.0722));
        q_w *= 1.0 + q_bb * max(q_l - q_bt * q_s.a, 0.0) * 4.0;
        q_acc += q_s * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}
"""


def camera_dof():
    g = G()
    g.add(DOF_P1, "cocMap")
    g.final(DOF_P2, ["cocMap"])
    params = [
        E("focusMode", "Focus", ["Distance", "Linked Layer", "Screen Point (auto focus)"], 0),
        F("focusDistance", "Focus Distance (px)", 2666.7, 1, 100000),
        LY("focusLayer", "Focus Layer", ("null", "any")),
        PT("focusPoint", "Auto Focus Point"),
        F("focusRange", "In-Focus Range (px)", 100, 0, 50000),
        F("blurAmount", "Blur Amount (px)", 40, 0, 1000),
        F("maxBlur", "Maximum Blur (px at 1920)", 48, 1, 200),
        F("nearBlur", "Near Blur (%)", 100, 0, 400), F("farBlur", "Far Blur (%)", 100, 0, 400),
        B("skyBlur", "Blur Empty Background", True),
        E("bokehShape", "Bokeh Shape", ["Disc", "Pentagon", "Hexagon", "Octagon"], 0),
        A("bokehRotation", "Bokeh Rotation", 0),
        F("highlightBoost", "Highlight Boost (%)", 60, 0, 1000), F("highlightThreshold", "Highlight Threshold (%)", 70, 0, 100),
        E("quality", "Quality", ["Draft (32)", "Normal (64)", "High (128)"], 1),
        B("showFocus", "Show Focus Map"),
    ]
    presets = [
        {"name": "Shallow Portrait", "set": {"blurAmount": 80, "maxBlur": 60, "focusRange": 50, "bokehShape": 0}},
        {"name": "Subtle Depth", "set": {"blurAmount": 18, "maxBlur": 20, "focusRange": 200}},
        {"name": "Hexagon Bokeh", "set": {"blurAmount": 60, "bokehShape": 2, "highlightBoost": 200}},
        {"name": "Tilt Shift Miniature", "set": {"blurAmount": 120, "maxBlur": 40, "focusRange": 20, "nearBlur": 150}},
        {"name": "Focus On Null", "set": {"focusMode": 1, "blurAmount": 50}},
        {"name": "Auto Focus Center", "set": {"focusMode": 2, "blurAmount": 50}},
    ]
    return fx("camera3d-toolkit-pro-depth-of-field", "Camera3D Toolkit Pro Depth of Field", "Camera3D Toolkit Pro", "Blur",
              "Lens depth of field from the scene depth, for an adjustment layer over a 3D scene: focus by distance,"
              " on a linked layer or by auto focus at a screen point, in-focus range, near and far blur, disc or"
              " polygon bokeh with rotation, highlight bloom, scatter-as-gather weighting so the background never"
              " bleeds over a sharp foreground, and a focus map. The Camera3D Toolkit Pro panel keys its focus.",
              params, g.passes, presets=presets, kind="shader3d", depth="full")


EFFECTS.append(camera_dof())
