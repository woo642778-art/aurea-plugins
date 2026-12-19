#!/usr/bin/env python3
"""Hard-effects quality pass A3: fluid / stroke / feedback group.

Re-appliable core patches for Volna, Potok, FluidMap, Datamosh 2, S_Trails,
CC Time Blend, CC Time Blend FX, CC Wide Time, CC Force Motion Blur.
Generators remain the historical source; run this after regenerating those
batches to restore the A3 cores. Idempotent-ish: replacements that are
already applied are skipped (marker check), missing anchors raise.
"""
import json, os, re, sys
ROOT = os.path.expanduser("~/workspace/aurea-plugins")

def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.read()
def write(p, s):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8") as f: f.write(s)

def repl(path, old, new, marker):
    s = read(path)
    if marker in s:
        print("skip (applied)", path, marker); return
    if old not in s:
        raise SystemExit(f"ANCHOR MISSING in {path}: {old[:120]!r}")
    write(path, s.replace(old, new, 1)); print("patched", path, marker)

def repl_fn(path, start_anchor, end_anchor, new, marker):
    """Replace text from start_anchor up to (not incl.) end_anchor."""
    s = read(path)
    if marker in s:
        print("skip (applied)", path, marker); return
    i = s.find(start_anchor); j = s.find(end_anchor, i)
    if i < 0 or j < 0: raise SystemExit(f"FN ANCHOR MISSING {path} {start_anchor[:80]!r}")
    write(path, s[:i] + new + s[j:]); print("patched fn", path, marker)

def manifest(d, version, defaults=None, uses=None, passes=None, preset_fix=None):
    p = os.path.join(ROOT, d, "plugin.json"); j = json.load(open(p))
    j["version"] = version
    if uses is not None: j["uses"] = uses
    if passes is not None: j["passes"] = passes
    byid = {q["id"]: q for q in j["params"]}
    for k, v in (defaults or {}).items():
        if k not in byid: raise SystemExit(f"{d}: no param {k}")
        byid[k]["default"] = v
    for pr in j["presets"]:
        if pr["name"] in ("Default", "Classic Mosh"):
            for k, v in (defaults or {}).items():
                if k in pr["set"]: pr["set"][k] = v
        if preset_fix: preset_fix(pr)
    with open(p, "w", encoding="utf-8") as f: json.dump(j, f, indent=2, ensure_ascii=False)
    print("manifest", d, version)

# ---------------------------------------------------------------- Volna
V = "plugins/volna/pass1.frag"
# Newton-refined closest point on the cubic (was 32-segment polyline only).
repl(V, """    vec2 q_tan = ir_bez_tan(q_a, q_b, q_c, q_d, q_bestU);""",
"""    // Newton refinement: solve (B(t)-p).B'(t)=0 from the polyline seed.
    for (int q_n = 0; q_n < 3; ++q_n) {
        vec2 q_bp = ir_bez(q_a, q_b, q_c, q_d, q_bestU);
        float q_u = q_bestU; float q_w = 1.0 - q_u;
        vec2 q_d1 = 3.0 * q_w * q_w * (q_b - q_a)
                  + 6.0 * q_w * q_u * (q_c - q_b)
                  + 3.0 * q_u * q_u * (q_d - q_c);
        vec2 q_d2 = 6.0 * q_w * (q_c - 2.0 * q_b + q_a)
                  + 6.0 * q_u * (q_d - 2.0 * q_c + q_b);
        vec2 q_r = q_bp - q_p;
        float q_den = dot(q_d1, q_d1) + dot(q_r, q_d2);
        if (abs(q_den) < 1e-4) break;
        q_bestU = clamp(q_bestU - dot(q_r, q_d1) / q_den, 0.0, 1.0);
    }
    q_bestP = ir_bez(q_a, q_b, q_c, q_d, q_bestU);
    q_bestD = length(q_p - q_bestP);
    vec2 q_tan = ir_bez_tan(q_a, q_b, q_c, q_d, q_bestU);""", "Newton refinement")
repl(V, "ir_closest_bez(q_px, q_p1, q_p2, q_p3, q_p4, 32)",
        "ir_closest_bez(q_px, q_p1, q_p2, q_p3, q_p4, 40)", "q_p4, 40)")

# Arc-length parameter + remove the u-snapping hack.
repl(V, """    if (invertPathDirection > 0.5) q_u = 1.0 - q_u;
    {
        float q_cells = 4.0 + basePointsDensity * 0.3;
        float q_snap = (floor(q_u * q_cells)
                        + smoothstep(0.15, 0.85, fract(q_u * q_cells)))
                     / q_cells;
        q_u = mix(q_u, q_snap, 0.25);
    }""",
"""    // True arc-length parameter (8-step Simpson on |B'|) so gradient,
    // trim, taper and dots are evenly spaced along the stroke, plus the
    // total path length in px for round caps / dab spacing.
    float q_pathLen = 0.0; float q_arc = 0.0; float q_prevArc = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_t0 = float(q_i) / 8.0; float q_t1 = float(q_i + 1) / 8.0;
        float q_tm = (q_t0 + q_t1) * 0.5;
        vec2 q_d0 = 3.0 * (1.0 - q_t0) * (1.0 - q_t0) * (q_p2 - q_p1)
                  + 6.0 * (1.0 - q_t0) * q_t0 * (q_p3 - q_p2)
                  + 3.0 * q_t0 * q_t0 * (q_p4 - q_p3);
        vec2 q_dm = 3.0 * (1.0 - q_tm) * (1.0 - q_tm) * (q_p2 - q_p1)
                  + 6.0 * (1.0 - q_tm) * q_tm * (q_p3 - q_p2)
                  + 3.0 * q_tm * q_tm * (q_p4 - q_p3);
        vec2 q_d1 = 3.0 * (1.0 - q_t1) * (1.0 - q_t1) * (q_p2 - q_p1)
                  + 6.0 * (1.0 - q_t1) * q_t1 * (q_p3 - q_p2)
                  + 3.0 * q_t1 * q_t1 * (q_p4 - q_p3);
        float q_seg = (length(q_d0) + 4.0 * length(q_dm)
                       + length(q_d1)) / 48.0;
        if (q_u >= q_t0 && q_u <= q_t1)
            q_arc = q_prevArc + q_seg * (q_u - q_t0) * 8.0;
        q_prevArc += q_seg; q_pathLen += q_seg;
    }
    q_pathLen = max(q_pathLen, 1.0);
    q_arc = clamp(q_arc, 0.0, q_pathLen);
    q_u = q_arc / q_pathLen;
    if (invertPathDirection > 0.5) { q_u = 1.0 - q_u; q_arc = q_pathLen - q_arc; }""",
"arc-length parameter")

# Per-stroke weave in distortion (lines no longer move as one rigid ribbon).
repl(V, """    // distortion displaces the stroke bundle sideways
    if (distortionAmount > 0.01) {
        if (distortionType < 0.5)
            q_d += ir_fbm(vec2(q_u * 6.0, seed * 0.31)
                          + aurea.time.x * 0.12, 4) * distortionAmount;
        else
            q_d += sin(q_u * 42.0 - aurea.time.x * 2.4) * distortionAmount * 0.55;
    }""",
"""    // Distortion displaces each stroke sideways with its own phase, so
    // the bundle weaves like real parallel brush strokes. The stroke
    // index estimate comes from the signed distance before displacement.
    float q_kEst = clamp(round(q_d / max(strokeSpacing, 0.5)),
                         -floor(float(strokeCount) * 0.5),
                         ceil(float(strokeCount) * 0.5) - 1.0);
    if (distortionAmount > 0.01) {
        float q_detail = 2.0 + basePointsDensity * 0.06;
        if (distortionType < 0.5)
            q_d += ir_fbm(vec2(q_u * q_detail + q_kEst * 0.37,
                               seed * 0.31 + q_kEst * 0.91)
                          + aurea.time.x * 0.12, 4) * distortionAmount;
        else
            q_d += sin(q_u * 42.0 - aurea.time.x * 2.4
                       + q_kEst * 0.55) * distortionAmount * 0.55;
    }""", "bundle weaves")

# End taper: pointed brush tips instead of the old fixed sin bulge.
repl(V, "    q_thickProfile *= sin(clamp(q_u, 0.0, 1.0) * 3.14159265) * 0.55 + 0.45;",
"""    float q_tip = pow(sin(clamp(q_u, 0.0, 1.0) * 3.14159265), 0.38);
    q_thickProfile *= mix(0.12, 1.0, q_tip);""", "q_tip")

# Round caps + round dabs + bristle breakup, replacing hard trim/dot cuts.
repl(V, """    float q_aa = 1.0 + feather;
    float q_cover = smoothstep(q_half + q_aa, max(q_half - q_aa, 0.0), q_lineDist);
    if (strokeMode > 0.5) {
        float q_dotPhase = fract(q_u * aurea.layer.xy.x
                                 / max(strokeSpacing * 2.2, 4.0)
                                 + q_k * 0.37);
        q_cover *= smoothstep(0.42, 0.30, abs(q_dotPhase - 0.5));
    }
    // trim window along the path
    float q_trimU = fract(q_u - trimOffset * 0.01);
    q_cover *= smoothstep(trimEnd * 0.01 + 0.004,
                          trimEnd * 0.01 - 0.004, q_trimU)
             * smoothstep(trimStart * 0.01 - 0.004,
                          trimStart * 0.01 + 0.004, q_trimU);""",
"""    float q_aa = 1.0 + feather;
    // Trim window in arc px; outside it the distance grows along the
    // path too, which rounds the caps like a lifted brush.
    float q_trimU = fract(q_u - trimOffset * 0.01);
    float q_outPx = max(max(trimStart * 0.01 - q_trimU,
                            q_trimU - trimEnd * 0.01), 0.0) * q_pathLen;
    float q_effDist = sqrt(q_lineDist * q_lineDist + q_outPx * q_outPx);
    if (strokeMode > 0.5) {
        // Points mode: round dabs spaced in arc px, staggered per stroke.
        float q_dab = max(strokeSpacing * 2.2, thickness * 2.4);
        float q_phase = fract(q_arc / q_dab + q_k * 0.37) - 0.5;
        float q_along = abs(q_phase) * q_dab;
        q_effDist = sqrt(q_effDist * q_effDist + q_along * q_along);
    }
    float q_cover = smoothstep(q_half + q_aa, max(q_half - q_aa, 0.0),
                               q_effDist);
    // Bristle breakup: fine streaks along the stroke eat the edges.
    float q_bristle = ir_fbm(vec2(q_arc * 0.045, q_k * 7.31 + seed), 3);
    q_cover *= 0.82 + 0.36 * q_bristle
             + smoothstep(q_half, 0.0, q_lineDist) * 0.18;""", "q_outPx")

# Tube shading + per-stroke opacity variation.
repl(V, """    float q_alpha = clamp(q_cover * q_opProfile * strokeOpacity * 0.01, 0.0, 1.0);""",
"""    float q_strokeVar = 0.86 + 0.28 * fx_hash(vec2(q_k * 3.17, seed));
    float q_alpha = clamp(q_cover * q_opProfile * q_strokeVar
                          * strokeOpacity * 0.01, 0.0, 1.0);""", "q_strokeVar")
repl(V, """    vec4 q_src = fx_src(uv);
    vec4 q_stroke = fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));""",
"""    // Cylindrical tube shading across each stroke + hot centre line.
    float q_tube = clamp(q_lineDist / max(q_half, 0.5), 0.0, 1.0);
    q_col *= 0.78 + 0.42 * cos(q_tube * 1.5707963);
    q_col += q_col * exp(-q_tube * q_tube * 6.0) * 0.35;
    vec4 q_src = fx_src(uv);
    vec4 q_stroke = fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));""", "tube shading")
manifest("plugins/volna", "2.1.0",
         {"strokeCount": 13, "thickness": 5.5, "strokeSpacing": 13,
          "distortionAmount": 22, "glowAmount": 14, "crossLinesAmount": 55})

# ---------------------------------------------------------------- Potok
P = "plugins/potok/pass1.frag"
# Fluid branch: semi-Lagrangian backtrace through the curl field so dye
# filaments stretch along the flow instead of a static warped fbm.
repl(P, """    } else {
        // fluid: curl-advected domain warp, two warp stages
        vec2 q_curl = ir_curl(q_p * 0.8, q_evo * 0.4);
        vec2 q_w1 = q_p + q_curl * 0.32 + vec2(q_evo * 0.14, -q_evo * 0.09);
        vec2 q_warp = vec2(ir_fbm(q_w1, 3),
                           ir_fbm(q_w1 + vec2(5.2, 1.3), 3));
        q_h = 0.5 + 0.5 * ir_fbm(q_w1 + q_warp * 1.7, q_oct);
    }""",
"""    } else {
        // Fluid: RK2 backtrace through the divergence-free curl field
        // (dye advection), then a two-stage domain warp at the traced
        // position. Filaments stretch along streamlines and thin out
        // in strain regions, like real gradient advection.
        vec2 q_q = q_p;
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec2 q_v1 = ir_curl(q_q * 0.8, q_evo * 0.4);
            vec2 q_mid = q_q - q_v1 * 0.11;
            vec2 q_v2 = ir_curl(q_mid * 0.8, q_evo * 0.4);
            q_q -= q_v2 * 0.22;
        }
        vec2 q_w1 = q_q + vec2(q_evo * 0.14, -q_evo * 0.09);
        vec2 q_warp = vec2(ir_fbm(q_w1, 3),
                           ir_fbm(q_w1 + vec2(5.2, 1.3), 3));
        float q_dye = ir_fbm(q_w1 + q_warp * 1.7, q_oct);
        // Fine filament detail advected the same way, ridged.
        float q_fil = 1.0 - abs(ir_fbm(q_q * 2.6 - q_warp * 1.2
                                       + q_evo * 0.3, 3));
        q_h = 0.5 + 0.5 * q_dye;
        q_h = clamp(q_h + (pow(clamp(q_fil, 0.0, 1.0), 3.0) - 0.35) * 0.22,
                    0.0, 1.0);
    }""", "RK2 backtrace")
# Circular evolution for looping (no ping-pong reversal).
repl(P, """    float q_evo = evolution * 0.02 * noiseSpeed * 0.01
                  * (loopEvolution > 0.5
                     ? sin(q_time * 0.45) * 2.2 : q_time * 0.35);""",
"""    float q_evo = evolution * 0.02 * noiseSpeed * 0.01
                  * (loopEvolution > 0.5
                     ? q_time * 0.45 : q_time * 0.35);
    // Looping evolution travels a circle in noise space (below, via
    // the offset) so the flow never reverses or jumps.""", "circle in noise space")
repl(P, """    vec2 q_p = (q_luv - noiseOffset)
             * vec2(q_aspect, noiseScaleY * 0.01) * noiseScale
             + seed * 0.43;""",
"""    vec2 q_p = (q_luv - noiseOffset)
             * vec2(q_aspect, noiseScaleY * 0.01) * noiseScale
             + seed * 0.43
             + (loopEvolution > 0.5
                ? vec2(cos(q_evo * 2.2), sin(q_evo * 2.2)) * 0.85
                : vec2(0.0));""", "cos(q_evo * 2.2)")
# Liquid relief shading + foam ridges from the height gradient.
repl(P, """    float q_alpha = 1.0;""",
"""    // Liquid relief: gradient-normal lighting, valley depth darkening
    // and a foam/specular ridge where the surface crests.
    if (q_cm == 0) {
        vec3 q_n = normalize(vec3(-q_grad * 0.55, 1.0));
        vec3 q_light = normalize(vec3(-0.45, -0.65, 0.75));
        float q_diff = clamp(dot(q_n, q_light), 0.0, 1.0);
        float q_spec = pow(clamp(dot(reflect(-q_light, q_n),
                                     vec3(0.0, 0.0, 1.0)), 0.0, 1.0), 24.0);
        q_col *= 0.72 + 0.5 * q_diff;
        q_col *= 0.82 + 0.36 * q_h;
        q_col += vec3(1.0, 0.98, 0.94) * q_spec
               * smoothstep(0.55, 0.92, q_h) * 0.35;
    }
    float q_alpha = 1.0;""", "Liquid relief")
# Gradient must exist for relief even when lines are off.
repl(P, "    if (linesAmount > 0.01 || q_cmEarly == 2 || q_cmEarly == 3) {",
        "    if (linesAmount > 0.01 || q_cmEarly != 1) {", "q_cmEarly != 1")
manifest("plugins/potok", "2.1.0",
         {"noiseScale": 2.3, "noiseContrast": 122, "linesAmount": 38,
          "complexity": 4, "glowAmount": 10})
print("part1 done")

# ---------------------------------------------------------------- FluidMap
F = "plugins/fluidmap/pass1.frag"
# Central-difference curl of a two-scale potential (was forward-diff, biased).
repl(F, """    // Curl of the noise potential: divergence-free flow.
    float q_e = mix(0.10, 0.42, viscosity * 0.01);
    float q_c = fluid_potential(q_p, q_timeOff);
    float q_x = fluid_potential(q_p + vec2(q_e, 0.0), q_timeOff);
    float q_y = fluid_potential(q_p + vec2(0.0, q_e), q_timeOff);
    vec2 q_curl = vec2(q_c - q_y, q_x - q_c) / q_e;""",
"""    // Curl of a two-scale potential, central differences: truly
    // divergence-free flow with large swirls carrying fine detail.
    float q_e = mix(0.06, 0.30, viscosity * 0.01);
    float q_x1 = fluid_potential(q_p + vec2(q_e, 0.0), q_timeOff)
               + 0.45 * fluid_potential(q_p * 2.7 + vec2(q_e, 0.0), q_timeOff);
    float q_x0 = fluid_potential(q_p - vec2(q_e, 0.0), q_timeOff)
               + 0.45 * fluid_potential(q_p * 2.7 - vec2(q_e, 0.0), q_timeOff);
    float q_y1 = fluid_potential(q_p + vec2(0.0, q_e), q_timeOff)
               + 0.45 * fluid_potential(q_p * 2.7 + vec2(0.0, q_e), q_timeOff);
    float q_y0 = fluid_potential(q_p - vec2(0.0, q_e), q_timeOff)
               + 0.45 * fluid_potential(q_p * 2.7 - vec2(0.0, q_e), q_timeOff);
    vec2 q_curl = vec2(q_y1 - q_y0, -(q_x1 - q_x0)) / (2.0 * q_e) * 0.62;""",
"two-scale potential")
# RK2 backtrace + two-phase animated flow-map sampling.
repl(F, """    // Semi-Lagrangian backtrace along the velocity field + domain warp.
    vec2 q = p;
    int steps = int(clamp(advectionSteps, 1.0, 8.0));
    float stepLen = flowStrength * 0.01 * 0.34 / float(steps);
    vec2 vel = vec2(0.0);
    for (int i = 0; i < 8; ++i) {
        if (i >= steps) break;
        vel = fluid_velocity(q, timeOff);
        q -= vel * stepLen * 2.2;
    }
    vec2 warp = vec2(fx_fbm(q + timeOff, 4),
                     fx_fbm(q + vec2(5.2, 1.3) + timeOff, 4)) - vec2(0.5);
    vec2 r = q + warp * flowStrength * 0.011;
    float field = fx_fbm(r + timeOff * 0.6,
                         int(clamp(detailOctaves, 1.0, 6.0)));
    float field2 = fx_fbm(r * 2.3 + vec2(9.1, 2.8) - timeOff * 0.4, 4);
    float map = field * 0.72 + field2 * 0.28;""",
"""    // Semi-Lagrangian RK2 backtrace along the velocity field.
    int steps = int(clamp(advectionSteps, 1.0, 8.0));
    float stepLen = flowStrength * 0.01 * 0.75 / float(steps);
    vec2 vel = fluid_velocity(p, timeOff);
    // Two-phase flow-map animation: advect the dye by phase and by
    // phase-1 and crossfade, so the map flows forever without the
    // stretching/smearing a single ever-growing offset produces.
    float phase = looping > 0.5
        ? fract(aurea.time.x / max(loopDuration, 0.1)) : 0.5;
    float mapAcc = 0.0; vec2 warp = vec2(0.0);
    for (int ph = 0; ph < 2; ++ph) {
        float phT = phase - float(ph);
        vec2 q = p;
        for (int i = 0; i < 8; ++i) {
            if (i >= steps) break;
            vec2 v1 = fluid_velocity(q, timeOff);
            vec2 mid = q - v1 * stepLen * phT * 0.5;
            vec2 v2 = fluid_velocity(mid, timeOff);
            q -= v2 * stepLen * phT;
        }
        vec2 w = vec2(fx_fbm(q + timeOff, 4),
                      fx_fbm(q + vec2(5.2, 1.3) + timeOff, 4)) - vec2(0.5);
        vec2 r = q + w * flowStrength * 0.011;
        float field = fx_fbm(r + timeOff * 0.6,
                             int(clamp(detailOctaves, 1.0, 6.0)));
        float field2 = fx_fbm(r * 2.3 + vec2(9.1, 2.8) - timeOff * 0.4, 4);
        float wgt = ph == 0 ? 1.0 - phase : phase;
        mapAcc += (field * 0.72 + field2 * 0.28) * wgt;
        warp += w * wgt;
    }
    float map = mapAcc;""", "Two-phase flow-map")
# Mode 0 = true RG flow map (0.5 neutral) + B height; default = colourised.
repl(F, """    if (outMode == 0) {
        result = vec3(clamp(map, 0.0, 1.0));
    } else if (outMode == 1) {""",
"""    if (outMode == 0) {
        // True flow map: RG = velocity (0.5 = still), B = dye height.
        vec2 enc = clamp(vel * 0.16 * (flowStrength * 0.01), -0.5, 0.5);
        result = vec3(0.5 + enc.x, 0.5 + enc.y, clamp(map, 0.0, 1.0));
        result = fx_lin(result);
    } else if (outMode == 1) {""", "True flow map")
manifest("plugins/fluidmap", "2.1.0",
         {"outputMode": 1, "noiseType": 2, "flowStrength": 85,
          "advectionSteps": 6, "contrast": 64, "colorizeAmount": 100})

# ---------------------------------------------------------------- S_Trails
# Was: spatial echoes of the CURRENT frame + a fake useHistory multiplier,
# and no "uses":["history"] at all. Now: real temporal feedback.
T = "claude-src/sx_missing/trails/pass1.frag"
repl_fn(T, "vec4 sx_core(vec2 uv) {", "\nvec4 sx_detail",
'''vec4 sx_core(vec2 uv) {
    // True temporal feedback: history is last frame's OUTPUT, so the
    // transform/decay below compound frame over frame into real trails
    // (Sapphire semantics: Prev Brightness/Color/Hue, Combine New).
    vec4 q_srcP = fx_src(uv);
    vec4 q_new = q_srcP * clamp(newOpacity, 0.0, 2.0);
    q_new.rgb *= fx_lin(newColor.rgb) * 1.6;
    // Per-frame echo transform (drift/rotate/scale accumulate over time).
    vec2 q_huv = uv - 0.5;
    q_huv = fx_rot(q_huv, -rotateEcho);
    q_huv /= max(scaleEcho, 0.5);
    q_huv += 0.5 - drift;
    vec4 q_prev = vec4(0.0);
    if (useHistory > 0.5) {
        if (blurEcho > 0.005) {
            vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
            float q_rad = blurEcho * 26.0;
            for (int q_i = 0; q_i < 12; ++q_i) {
                float q_t = (float(q_i) + 0.5) / 12.0;
                float q_a = float(q_i) * 2.39996323;
                vec2 q_off = fx_uv(vec2(cos(q_a) * blurRelX,
                                        sin(q_a) * blurRelY)
                                   * q_rad * sqrt(q_t));
                float q_w = exp(-2.0 * q_t);
                q_sum += textureLod(aurea_history, q_huv + q_off, 0.0) * q_w;
                q_wsum += q_w;
            }
            q_prev = q_sum / max(q_wsum, 1e-5);
        } else {
            q_prev = textureLod(aurea_history, q_huv, 0.0);
        }
    }
    // Decay: Prev Brightness, capped so trails die within Max Steps;
    // Trail Length / History Mix are the extension trims on top.
    float q_cap = exp(-3.912 / max(float(maxSteps), 1.0));
    float q_decay = min(clamp(prevBrightness, 0.0, 0.98), q_cap + 0.08);
    q_decay = pow(q_decay, 1.0 / max(decayPow, 0.2));
    q_decay *= mix(0.55, 1.0, trailLength) * clamp(historyMix, 0.0, 1.0);
    // Echoes = how many past frames stay visible: fold into decay so
    // the Ave normalisation below stays a fixed point at any setting.
    q_decay = 1.0 - (1.0 - q_decay) * 7.0 / max(float(echoes), 1.0);
    q_decay = clamp(q_decay, 0.0, 0.97);
    // Age the echo: hue walks every frame, colour fades toward Fade
    // Color, saturation boosts; threshold keeps only bright trails.
    vec4 q_prevS = fx_straight(q_prev);
    float q_gate = threshold <= 0.001 ? 1.0
        : smoothstep(threshold, threshold + max(softness, 0.01),
                     fx_luma(q_prevS.rgb));
    vec3 q_pc = sx_hsvAdj(q_prevS.rgb, prevHueShift + hueShift, satBoost);
    q_pc *= fx_lin(prevColor.rgb) * 1.6;
    q_pc = mix(q_pc, fx_lin(fadeColor.rgb) * fx_luma(q_pc) * 2.2,
               fadeAmt * (1.0 - q_decay));
    q_prev = fx_out(vec4(max(q_pc, vec3(0.0)), q_prevS.a));
    q_prev *= q_decay * q_gate * clamp(amount, 0.0, 2.0);
    q_prev = min(q_prev, vec4(1.5));
    // Combine New (Sapphire modes) in premultiplied space. Ave is
    // normalised so a static image is a fixed point (no grey fog).
    int q_mode = int(floor(combineNew + 0.5));
    vec4 q_res;
    if (q_mode == 1) q_res = max(q_new, q_prev);
    else if (q_mode == 2) q_res = q_new + q_prev * (1.0 - clamp(q_new, 0.0, 1.0));
    else if (q_mode == 3) q_res = q_new + q_prev;
    else if (q_mode == 4) q_res = q_new + q_prev * (1.0 - q_new.a);
    else if (q_mode == 5) q_res = q_prev + q_new * (1.0 - clamp(q_prev.a, 0.0, 1.0));
    else if (q_mode == 6) q_res = min(q_new + q_prev, q_new + q_prev * 0.15);
    else q_res = (q_new + q_prev)
               / (1.0 + q_decay * q_gate * clamp(amount, 0.0, 2.0));
    // Extension blend styles re-weight the echo for non-Ave looks.
    if (blendStyle > 0.5 && q_mode == 0)
        q_res = mix(q_res, max(q_new, q_prev), 0.55);
    q_res.rgb *= brightnessAdj;
    if (glowAmt > 0.01)
        q_res.rgb += q_prev.rgb * glowAmt * 0.35
                   * smoothstep(0.3, 1.0, fx_luma(q_prev.rgb));
    int q_om = int(floor(opacityMode + 0.5));
    if (q_om == 1) q_res.a = clamp(q_res.a, 0.0, 1.0);
    else if (q_om == 2) q_res = fx_out(fx_straight(q_res));
    q_res.rgb += (fx_hash(floor(fx_px(uv)) + seed * 37.0) - 0.5) * 0.004;
    q_res.a = clamp(max(q_res.a, q_srcP.a), 0.0, 1.0);
    q_res.rgb = max(q_res.rgb, vec3(0.0));
    return sx_maskMix(q_res, uv);
}
''', "True temporal feedback")
def trails_preset(pr):
    s = pr["set"]
    if s.get("prevBrightness") == 0.85 and s.get("threshold") == 0.02: return
    if "historyMix" in s: s["historyMix"] = round(min(1.0, s["historyMix"] * 1.45), 4)
    if "prevBrightness" in s: s["prevBrightness"] = 0.85
    if "threshold" in s: s["threshold"] = 0.02
manifest("claude-src/sx_missing/trails", "5.1.0",
         {"prevBrightness": 0.85, "maxSteps": 24, "trailLength": 0.85,
          "historyMix": 1.0, "threshold": 0.02, "fadeAmt": 0.35,
          "glowAmt": 0.25, "drift": [0.002, 0.0], "rotateEcho": 0.35,
          "hueShift": 2.5},
         uses=["history"], preset_fix=trails_preset)

# ------------------------------------------------- CC Time Blend / FX
for d in ("claude-src/cycore_cc_all/time-blend",
          "claude-src/cycore_cc_all/time-blend-fx"):
    f = d + "/pass1.frag"
    # Aspect-correct rotation, drift sign (image drifts WITH the value),
    # proper 2-axis blur disc.
    repl(f, """    vec2 huv = uv - 0.5;
    huv = fx_rot(huv, radians(feedbackRotate));
    huv /= max(feedbackZoom * 0.01, 0.2);
    huv += 0.5 + fx_uv(vec2(driftX, driftY));""",
"""    vec2 huv = uv - 0.5;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    huv.x *= q_asp;
    huv = fx_rot(huv, -radians(feedbackRotate));
    huv /= max(feedbackZoom * 0.01, 0.2);
    huv.x /= q_asp;
    huv += 0.5 - fx_uv(vec2(driftX, driftY));""", "q_asp")
    repl(f, """            vec2 off = vec2(cos(ang), sin(ang)) * feedbackBlur
                       / max(aurea.region.z, 1.0);""",
"""            vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * feedbackBlur
                             * (0.35 + 0.65 * float(i) / 7.0));""",
"0.35 + 0.65 * float(i)")
    # Decay applied once (was pow() twice in Blend mode); first-frame
    # guard; soft knee so accumulation cannot fog to grey/white.
    repl(f, "        float k = mode == 14 ? acc : pow(acc, decayCurve);",
         "        float k = acc;", "float k = acc;")
    repl(f, """    vec4 hist = f_history_sample(uv);
    float acc = pow(accumulation * 0.01, decayCurve);""",
"""    vec4 hist = f_history_sample(uv);
    float acc = pow(clamp(accumulation * 0.01, 0.0, 0.99), decayCurve);
    if (hist.a < 0.004 && fx_luma(hist.rgb) < 0.004) acc = 0.0;""",
"hist.a < 0.004")
    repl(f, """    vec3 hcol = hs.rgb * historyBrightness * 0.01;""",
"""    vec3 hcol = hs.rgb * historyBrightness * 0.01;
    hcol = hcol / (1.0 + max(hcol - vec3(1.0), vec3(0.0)) * 0.6);""",
"hcol / (1.0 + max")
    manifest(d, "4.1.0", {"accumulation": 88, "alphaAccumulation": 88})
print("part2 done")

# ------------------------------------------- shared LK motion estimator
LK = '''
// Lucas-Kanade structure-tensor flow vs the history frame, with one
// warp refinement iteration. Returns vec3(velocity px/frame in THIS
// pass's pixels, confidence 0..1). Colour+alpha gradients, regularised
// 2x2 solve: far stabler than single-pixel aperture flow.
vec3 ha3_flow(vec2 uv, float detail, float rad) {
    vec2 vel = vec2(0.0); float conf = 0.0;
    for (int iter = 0; iter < 2; ++iter) {
        float Axx = 0.0; float Axy = 0.0; float Ayy = 0.0;
        float bx = 0.0; float by = 0.0;
        for (int iy = -1; iy <= 1; ++iy)
        for (int ix = -1; ix <= 1; ++ix) {
            vec2 suv = uv + fx_uv(vec2(float(ix), float(iy)) * rad * 0.5);
            vec4 c = fx_src(suv);
            vec4 h = textureLod(aurea_history, suv - fx_uv(vel), 0.0);
            vec2 ex = fx_uv(vec2(detail, 0.0));
            vec2 ey = fx_uv(vec2(0.0, detail));
            float lx = (fx_luma(fx_src(suv + ex).rgb)
                      - fx_luma(fx_src(suv - ex).rgb)) / (2.0 * detail);
            float ly = (fx_luma(fx_src(suv + ey).rgb)
                      - fx_luma(fx_src(suv - ey).rgb)) / (2.0 * detail);
            float ax = (fx_src(suv + ex).a - fx_src(suv - ex).a)
                     / (2.0 * detail);
            float ay = (fx_src(suv + ey).a - fx_src(suv - ey).a)
                     / (2.0 * detail);
            float dt = fx_luma(c.rgb) - fx_luma(h.rgb);
            float dta = c.a - h.a;
            float w = (ix == 0 && iy == 0) ? 2.0 : 1.0;
            w *= 0.3 + 0.7 * max(c.a, h.a);
            Axx += w * (lx * lx + 0.6 * ax * ax);
            Axy += w * (lx * ly + 0.6 * ax * ay);
            Ayy += w * (ly * ly + 0.6 * ay * ay);
            bx += w * (lx * dt + 0.6 * ax * dta);
            by += w * (ly * dt + 0.6 * ay * dta);
        }
        float trace = Axx + Ayy;
        float lam = trace * 0.03 + 1e-5;
        float det = (Axx + lam) * (Ayy + lam) - Axy * Axy;
        vec2 dv = -vec2((Ayy + lam) * bx - Axy * by,
                        (Axx + lam) * by - Axy * bx) / max(det, 1e-9);
        float dl = length(dv);
        float cap = iter == 0 ? 30.0 : 12.0;
        if (dl > cap) dv *= cap / dl;
        vel += dv;
        float iso = clamp(det * 4.0 / (trace * trace + 1e-9), 0.0, 1.0);
        conf = clamp(trace * 45.0, 0.0, 1.0) * (0.35 + 0.65 * iso);
    }
    return vec3(vel, conf);
}
'''
for d, ver in (("claude-src/cycore_cc_all/wide-time", "4.1.0"),
               ("claude-src/cycore_cc_all/force-motion-blur", "4.1.0")):
    f = d + "/pass1.frag"
    repl_fn(f, "vec2 f_vel_at(vec2 uv, vec2 step) {", "\nvec4 aurea_main",
            LK.strip() + "\n", "ha3_flow")
    # pass1 runs at scale 0.5: convert pass px -> full-res px (x2).
    # rebuild tail from aurea_main to EOF (idempotent)
    _s = read(f); _i = _s.index("vec4 aurea_main(vec2 uv) {")
    write(f, _s[:_i] + '''vec4 aurea_main(vec2 uv) {
    vec3 fl = ha3_flow(uv, max(flowDetail, 1.0),
                       clamp(flowSmoothing, 1.0, 16.0));
    vec2 vel = fl.xy * 2.0 * (flowStrength * 0.01)
             + vec2(manualVelocityX, manualVelocityY);
    float speed = length(vel);
    // Soft velocity threshold (shrink, do not hard-cut: no popping).
    vel *= clamp((speed - velocityThreshold) / max(speed, 1e-4), 0.0, 1.0);
    speed = length(vel);
    vel *= min(1.0, maxVelocity / max(speed, 1e-4));
    float conf = fl.z * clamp(speed / 3.0, 0.0, 1.0);
    return vec4(vel / max(maxVelocity, 1.0) * 0.5 + 0.5, conf, 1.0);
}
''')
    manifest(d, ver, {"flowSmoothing": 7, "flowDetail": 2})

# Wide Time: backward echoes sample history at the correct offset
# (k=-1 is history itself), per-pixel jitter, foreground velocity dilation.
W = "claude-src/cycore_cc_all/wide-time/pass2.frag"
repl(W, """    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity * stepScale * 0.01;""",
"""    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity * stepScale * 0.01;
    // Foreground dilation: fastest nearby vector wins, so moving
    // subjects drag their echoes over the background, not vice versa.
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_off = fx_uv(vec2(q_i == 0 ? 6.0 : q_i == 1 ? -6.0 : 0.0,
                                q_i == 2 ? 6.0 : q_i == 3 ? -6.0 : 0.0));
        vec2 q_v = (textureLod(fxa, uv + q_off, 0.0).rg - 0.5) * 2.0
                 * maxVelocity * stepScale * 0.01;
        if (length(q_v) > length(vel)) vel = q_v;
    }""", "Foreground dilation")
repl(W, """        float jit = (fx_hash(vec2(fk, seed)) - 0.5)
                    * sampleJitter * 0.01;
        vec2 off = fx_uv(vel * (spaced + jit));
        vec4 s = k < 0 ? textureLod(aurea_history, uv - off, 0.0)
                       : fx_src(uv - off);""",
"""        float jit = (fx_hash(floor(fx_px(uv)) + vec2(fk * 7.1, seed)) - 0.5)
                    * sampleJitter * 0.01;
        // Backward: history IS frame -1 (echo -1 samples it directly);
        // older echoes extrapolate from it. Forward: extrapolate source.
        vec4 s = k < 0
            ? textureLod(aurea_history,
                         uv - fx_uv(vel * (spaced + jit + 1.0)), 0.0)
            : fx_src(uv - fx_uv(vel * (spaced + jit)));""",
"history IS frame -1")

# Force Motion Blur: dilation, speed-adaptive samples, per-pixel jitter.
FB = "claude-src/cycore_cc_all/force-motion-blur/pass2.frag"
repl(FB, """    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity;""",
"""    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_off = fx_uv(vec2(q_i == 0 ? 6.0 : q_i == 1 ? -6.0 : 0.0,
                                q_i == 2 ? 6.0 : q_i == 3 ? -6.0 : 0.0));
        vec2 q_v = (textureLod(fxa, uv + q_off, 0.0).rg - 0.5) * 2.0
                 * maxVelocity;
        if (length(q_v) > length(vel)) vel = q_v;
    }""", "q_i == 0 ? 6.0")
repl(FB, """    int n = int(clamp(float(motionBlurSamples), 2.0, 32.0));""",
"""    // Sample count adapts to shutter travel: long streaks get the
    // full budget, still areas stay cheap and clean.
    float q_travel = length(vel) * frac;
    int n = int(clamp(max(float(motionBlurSamples), q_travel * 1.4),
                      2.0, 32.0));""", "q_travel")
repl(FB, """        float jit = (fx_hash(vec2(float(i), seed)) - 0.5)
                    * sampleJitter * 0.01 / float(n);""",
"""        float jit = (fx_hash(floor(fx_px(uv))
                             + vec2(float(i) * 7.1, seed)) - 0.5)
                    * sampleJitter * 0.01 / float(n);""", "float(i) * 7.1")

# ---------------------------------------------------------------- Datamosh 2
# Restructure to 3 passes: (1) quarter-res LK motion field vs history,
# (2) macroblock codec core advecting history, (3) old finishing pass.
DM = "plugins/datamosh-2"
if not os.path.exists(os.path.join(ROOT, DM, "pass3.frag")):
    old1 = read(DM + "/pass1.frag"); old2 = read(DM + "/pass2.frag")
    shared = old1[:old1.index("float sb_blend_mode")]
    helpers = old1[old1.index("float sb_blend_mode"):old1.index("vec4 aurea_main")]
    pass1 = shared + LK + '''
vec4 aurea_main(vec2 uv) {
    // Quarter-res motion field: RG velocity (full-res px, /128),
    // B confidence, A temporal change. History is the reconstructed
    // previous output, exactly what a codec P-frame references.
    float detail = moshPrecision < 0.5 ? 3.0 : moshPrecision < 1.5 ? 2.0 : 1.0;
    vec3 fl = ha3_flow(uv, detail, clamp(blockSize * 0.16, 2.0, 14.0));
    vec2 vel = fl.xy * 4.0;
    vec4 c = fx_src(uv);
    vec4 h = textureLod(aurea_history, uv, 0.0);
    float change = clamp(length(fx_straight(c).rgb - fx_straight(h).rgb)
                         * 1.8 + abs(c.a - h.a), 0.0, 1.0);
    return vec4(clamp(vel / 128.0, -0.5, 0.5) + 0.5, fl.z, change);
}
'''
    core = '''
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float qt = t;
    if (freezeAmount > 0.5) qt = floor(t * mix(24.0, 2.0, freezeAmount * 0.01))
                               / mix(24.0, 2.0, freezeAmount * 0.01);
    if (timeStutter > 0.5 && fx_hash(vec2(floor(t * 8.0), seed)) < timeStutter * 0.01)
        qt = floor(t * 2.0) / 2.0;
    vec2 res = aurea.region.zw;
    vec2 blockPx = vec2(max(blockSize, 2.0),
                        max(blockSize, 2.0) * 100.0 / max(blockAspect, 10.0));
    vec2 blockId = floor(uv * res / blockPx);
    vec2 blockUv = (blockId + 0.5) * blockPx / res;
    float mapK = 1.0;
    if (moshMap_connected) {
        vec4 m = textureLod(moshMap, blockUv, 0.0);
        int ch = int(floor(moshMapChannel + 0.5));
        float mv = fx_luma(fx_straight(m).rgb);
        if (ch == 1) mv = fx_straight(m).r;
        else if (ch == 2) mv = fx_straight(m).g;
        else if (ch == 3) mv = fx_straight(m).b;
        else if (ch == 4) mv = m.a;
        if (invertMoshMap > 0.5) mv = 1.0 - mv;
        mapK = clamp(mv * (moshMapAmount * 0.01), 0.0, 1.5);
        if (mapFeather > 0.5)
            mapK = mix(mapK, clamp(mapK, 0.0, 1.0), mapFeather * 0.01);
    }
    vec4 cur = fx_src(uv);
    // Block-constant motion: estimated (pass 1) blended with the
    // named algorithm field; Engine 1 = field only (legacy look).
    vec4 flow = textureLod(fxa, blockUv, 0.0);
    vec2 estVel = (flow.rg - 0.5) * 128.0;
    float conf = flow.b; float change = flow.a;
    vec2 fieldVel = dm_field(blockUv, blockId, qt) * blockSize * 1.35;
    int algo = int(floor(algorithm + 0.5));
    float fieldW = algo < 4 ? 0.30 : algo < 7 ? 0.82 : 0.55;
    if (moshEngine < 0.5) fieldW = 1.0;
    vec2 vel = mix(estVel * (0.45 + 0.55 * conf), fieldVel, fieldW);
    vel *= (intensity * 0.01) * (motionScale * 0.01)
         * (1.0 + acceleration * 0.006);
    vec2 jitter = (vec2(fx_hash(blockId + floor(qt * 6.0)),
                        fx_hash(blockId * 2.3 + floor(qt * 6.0))) - 0.5)
                * blockSize * 0.36 * (blockJitter * 0.01);
    vel += jitter;
    float gate = smoothstep(threshold * 0.01, threshold * 0.01 + 0.25, change);
    gate = mix(0.55, 1.0, gate);
    // Macroblock copy: every pixel in the block reads history shifted
    // by the same vector, so block texture survives the smear.
    vec2 advUv = uv - fx_uv(vel * mapK * gate);
    vec4 hist = textureLod(aurea_history, advUv, 0.0);
    if (trailBlur > 0.5) {
        vec4 h2 = textureLod(aurea_history,
                             advUv + fx_uv(vel * 0.5), 0.0);
        hist = mix(hist, h2, trailBlur * 0.004);
    }
    // Chroma dragged further than luma (4:2:0-style error).
    vec2 chromaUv = advUv - fx_uv(vel * (chromaSmear * 0.01) * 0.22
                                  + vec2(blockPx.x * 0.25, 0.0)
                                  * (chromaSmear * 0.01));
    vec4 histChroma = textureLod(aurea_history, chromaUv, 0.0);
    vec4 moshed = hist;
    float ck = clamp(chromaSmear * 0.01, 0.0, 1.0);
    moshed.r = mix(hist.r, histChroma.r, ck);
    moshed.b = mix(hist.b, histChroma.b, ck);
    moshed = mix(cur, moshed, clamp(lumaSmear * 0.01, 0.0, 1.0));
    // I-frame refresh: a rotating subset of macroblocks snaps back to
    // the true frame; refreshFlash adds a global punch on the beat.
    float refresh = 0.0;
    if (refreshRate > 0.01) {
        float period = floor(t * refreshRate);
        float rh = fx_hash(blockId * 1.93 + period * 17.7 + seed);
        refresh = step(rh, refreshAmount * 0.01 * 0.55);
        float phase = fract(t * refreshRate);
        refresh = max(refresh, smoothstep(0.10, 0.0, phase)
                               * refreshFlash * 0.01);
    }
    float blendK = clamp(blend * 0.01, 0.0, 1.0)
                 * clamp(0.30 + feedbackDecay * 0.007, 0.0, 1.0)
                 * clamp(mapK, 0.0, 1.0);
    if (hist.a < 0.004 && fx_luma(hist.rgb) < 0.004) blendK = 0.0;
    vec4 col = mix(cur, moshed, blendK * (1.0 - refresh));
    // Hold / inject marker modes.
    if (holdAmount > 0.5) col = mix(col, hist, holdAmount * 0.008);
    if (injectAmount > 0.5) col = mix(col, cur, injectAmount * 0.01);
    // Error blocks: stale garbage macroblocks, tinted only on request.
    float errRnd = fx_hash(blockId * 3.7 + floor(qt * 3.0) + seed);
    if (errRnd < errorBlocks * 0.01 * 0.35) {
        vec4 garbage = textureLod(aurea_history,
                                  blockUv + vec2(errRnd - 0.5) * 0.35, 0.0);
        vec3 g = garbage.a > 0.01 ? fx_straight(garbage).rgb
                                  : fx_straight(col).rgb;
        if (errRnd < errorBlocks * 0.0015) g = g.brg;
        g = mix(g, errorColor.rgb * (0.35 + fx_luma(g)),
                errorColorAmount * 0.01);
        col = mix(col, fx_out(vec4(max(g, vec3(0.0)),
                                   max(col.a, garbage.a))), 0.85);
    }
    // Per-macroblock DC error, scaled by Error Blocks (was always on).
    float dc = fx_hash(blockId * 1.37 + seed + floor(qt * 3.0) * 7.31);
    vec3 colS = fx_straight(col).rgb;
    colS *= 1.0 + (dc - 0.5) * 0.30 * (errorBlocks * 0.01)
          * clamp(intensity * 0.01, 0.0, 1.5);
    col = fx_out(vec4(max(colS, vec3(0.0)), col.a));
    return col;
}
'''
    write(DM + "/pass1.frag", pass1)
    write(DM + "/pass2.frag", shared + helpers + core)
    write(DM + "/pass3.frag", old2.replace("fxa", "fxb"))
    print("datamosh restructured to 3 passes")
manifest(DM, "3.2.0",
         {"intensity": 95, "blend": 88, "feedbackDecay": 90,
          "blockJitter": 35, "errorBlocks": 30, "pixelSortAmount": 18,
          "scanlineTear": 16, "rgbSplit": 6, "colorShift": 22},
         uses=["history"],
         passes=[{"shader": "pass1.frag", "target": "fxa", "scale": 0.25},
                 {"shader": "pass2.frag", "target": "fxb",
                  "inputs": {"fxa": "fxa"}},
                 {"shader": "pass3.frag", "inputs": {"fxb": "fxb"}}])
print("part3 done")
