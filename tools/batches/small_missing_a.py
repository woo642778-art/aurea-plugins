#!/usr/bin/env python3
"""Small-missing batch A: BAO / Mettle / Plugin Everything omissions found by
auditing vendor lists against bx_all/mx_all/px_all + small_missing.
Writes claude-src/small_missing/<slug>/ only. Research:
docs/research/small_missing_a.md. Reuses other_b_common helpers (plug/preset/
COMMON finishing section); custom writer targets small_missing instead of
plugins/. Own maths throughout; no original code/presets/assets.
BAO: full catalog already covered (see research notes) -> no new BAO plugins.
New: Mettle SkyBox suite effects + Plugin Everything newer/omitted effects.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import (  # noqa: E402
    A, B, C, E, F, I, OWN_COMMON, OWN_FINISH, P, SHARED,
    descriptions, plug, preset, validate_local,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "small_missing"

# Standard deep section (after original/core controls, before the common
# finishing section appended by plug()). All functional via SM_COMMON.
STD = [
    I("seed", "Random Seed", 7, 0, 999),
    E("quality", "Quality", ["Fast (16 taps)", "Medium (32 taps)",
                              "High (48 taps)", "Ultra (64 taps)"], 1),
    E("edgeMode", "Edge Handling",
      ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
    F("softenAmount", "Soften With Source Blur (%)", 0, 0, 100),
    F("detailEnhance", "Detail Enhance (%)", 0, -100, 200),
    F("detailRadius", "Detail Radius (px)", 6, 1, 60),
    F("chromaAmount", "Chromatic Shift (px)", 0, 0, 24),
    A("chromaAngle", "Chromatic Shift Angle", 90),
    F("highlightProtect", "Highlight Protect (%)", 0, 0, 100),
    F("shadowLift", "Shadow Lift (%)", 0, 0, 100),
    F("alphaFeather", "Alpha Feather (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "Alpha", "Luma", "Edges",
                           "Split With Original"], 0),
]

STD2 = [
    F("outBlackLevel", "Output Black Level (%)", 0, -30, 60),
    F("outWhiteLevel", "Output White Level (%)", 100, 40, 200),
    F("outAlphaGain", "Output Alpha Gain (%)", 100, 0, 200),
    F("preSharpen", "Pre Sharpen (%)", 0, 0, 150),
    F("preSharpenRadius", "Pre Sharpen Radius (px)", 3, 0.5, 20),
]

SM_COMMON = r"""
int sm_taps() { return ob_taps(quality); }
vec4 sm_src(vec2 q_uv) { return fx_src(ob_edge_uv(q_uv, edgeMode)); }
// Equirectangular sample: wrap longitude, clamp latitude (seamless 360).
vec4 sm_wrap(vec2 q_uv) {
    return fx_src(vec2(fract(q_uv.x), clamp(q_uv.y, 0.001, 0.999)));
}
vec4 sm_blur(vec2 q_uv, float q_r) {
    if (q_r < 0.5) return sm_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_rr = q_r * sqrt(q_t);
        float q_ww = exp(-2.2 * q_t);
        q_sum += sm_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rr)) * q_ww;
        q_w += q_ww;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 sm_wblur(vec2 q_uv, float q_r) {
    if (q_r < 0.5) return sm_wrap(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_rr = q_r * sqrt(q_t);
        float q_ww = exp(-2.2 * q_t);
        q_sum += sm_wrap(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rr)) * q_ww;
        q_w += q_ww;
    }
    return q_sum / max(q_w, 1e-5);
}
float sm_edge(vec2 q_uv) {
    vec2 q_d = fx_uv(vec2(1.5));
    float q_x = fx_luma(fx_straight(sm_src(q_uv + vec2(q_d.x, 0.0))).rgb)
              - fx_luma(fx_straight(sm_src(q_uv - vec2(q_d.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(sm_src(q_uv + vec2(0.0, q_d.y))).rgb)
              - fx_luma(fx_straight(sm_src(q_uv - vec2(0.0, q_d.y))).rgb);
    float q_a = sm_src(q_uv + vec2(q_d.x, 0.0)).a
              - sm_src(q_uv - vec2(q_d.x, 0.0)).a;
    return clamp(length(vec2(q_x, q_y)) * 2.2 + abs(q_a), 0.0, 1.0);
}
// Signed distance (px, + outside) to the alpha contour, from the alpha
// gradient: dist ~= (0.5 - a) / |grad a| with grad measured per pixel.
float sm_signed_dist(vec2 q_uv, float q_thresh) {
    vec2 q_d = fx_uv(vec2(1.0));
    float q_a = sm_src(q_uv).a;
    float q_gx = (sm_src(q_uv + vec2(q_d.x, 0.0)).a
                - sm_src(q_uv - vec2(q_d.x, 0.0)).a) * 0.5;
    float q_gy = (sm_src(q_uv + vec2(0.0, q_d.y)).a
                - sm_src(q_uv - vec2(0.0, q_d.y)).a) * 0.5;
    float q_g = length(vec2(q_gx, q_gy));
    float q_fallback = (q_thresh - q_a) * 64.0;
    float q_dist = (q_thresh - q_a) / max(q_g, 0.004);
    return clamp(mix(q_fallback, q_dist, clamp(q_g * 24.0, 0.0, 1.0)),
                 -512.0, 512.0);
}
// ---- spherical helpers (equirectangular, uv 0,0 top-left) ----
// Frame layout: 0 mono, 1 stereo over-under, 2 stereo side-by-side,
// 3 rectilinear (treated as mono equirect for sampling purposes).
vec2 sm_eye_uv(vec2 q_uv, float q_layout, out float q_eye) {
    int q_l = int(floor(q_layout + 0.5));
    q_eye = 0.0;
    if (q_l == 1) {
        q_eye = step(0.5, q_uv.y) * 2.0 - 1.0;
        return vec2(q_uv.x, fract(q_uv.y * 2.0));
    }
    if (q_l == 2) {
        q_eye = step(0.5, q_uv.x) * 2.0 - 1.0;
        return vec2(fract(q_uv.x * 2.0), q_uv.y);
    }
    return q_uv;
}
vec2 sm_eye_place(vec2 q_uv, vec2 q_orig, float q_layout) {
    int q_l = int(floor(q_layout + 0.5));
    if (q_l == 1) return vec2(q_uv.x, q_uv.y * 0.5 + step(0.5, q_orig.y) * 0.5);
    if (q_l == 2) return vec2(q_uv.x * 0.5 + step(0.5, q_orig.x) * 0.5, q_uv.y);
    return q_uv;
}
vec3 sm_dir_from_uv(vec2 q_uv) {
    float q_lon = (q_uv.x - 0.5) * 6.2831853;
    float q_lat = (0.5 - q_uv.y) * 3.14159265;
    float q_c = cos(q_lat);
    return vec3(q_c * sin(q_lon), sin(q_lat), -q_c * cos(q_lon));
}
vec2 sm_uv_from_dir(vec3 q_d) {
    q_d = normalize(q_d);
    float q_lon = atan(q_d.x, -q_d.z);
    float q_lat = asin(clamp(q_d.y, -1.0, 1.0));
    return vec2(q_lon / 6.2831853 + 0.5, 0.5 - q_lat / 3.14159265);
}
vec3 sm_rot3(vec3 q_d, float q_tilt, float q_pan, float q_roll) {
    float q_c = cos(q_pan); float q_s = sin(q_pan);
    q_d = vec3(q_c * q_d.x + q_s * q_d.z, q_d.y, -q_s * q_d.x + q_c * q_d.z);
    q_c = cos(q_tilt); q_s = sin(q_tilt);
    q_d = vec3(q_d.x, q_c * q_d.y - q_s * q_d.z, q_s * q_d.y + q_c * q_d.z);
    q_c = cos(q_roll); q_s = sin(q_roll);
    q_d = vec3(q_c * q_d.x - q_s * q_d.y, q_s * q_d.x + q_c * q_d.y, q_d.z);
    return q_d;
}
vec4 sm_post(vec4 q_eff, vec2 q_uv) {
    vec4 q_c = fx_straight(q_eff);
    vec4 q_src = fx_straight(sm_src(q_uv));
    if (softenAmount > 0.5) {
        vec4 q_b = fx_straight(sm_blur(q_uv, 4.0 + softenAmount * 0.22));
        q_c = mix(q_c, q_b, clamp(softenAmount * 0.01, 0.0, 1.0) * 0.85);
    }
    if (abs(detailEnhance) > 0.5) {
        vec4 q_b = fx_straight(sm_blur(q_uv, detailRadius));
        q_c.rgb += (q_src.rgb - q_b.rgb) * (detailEnhance * 0.01);
    }
    if (chromaAmount > 0.05) {
        vec2 q_off = fx_uv(fx_dir(chromaAngle) * chromaAmount);
        q_c.r += (fx_straight(sm_src(q_uv + q_off)).r - q_src.r) * 0.8;
        q_c.b += (fx_straight(sm_src(q_uv - q_off)).b - q_src.b) * 0.8;
    }
    if (shadowLift > 0.5) {
        float q_l = fx_luma(q_c.rgb);
        q_c.rgb += vec3(shadowLift * 0.01 * 0.22) * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
    }
    if (highlightProtect > 0.5) {
        float q_k = highlightProtect * 0.01;
        q_c.rgb = mix(q_c.rgb, q_c.rgb / (1.0 + max(q_c.rgb - vec3(0.75), vec3(0.0)) * 2.0), q_k);
    }
    if (alphaFeather > 0.5) {
        float q_ba = sm_blur(q_uv, 2.0 + alphaFeather * 0.16).a;
        q_c.a = mix(q_c.a, q_ba, clamp(alphaFeather * 0.01, 0.0, 1.0));
    }
    if (preSharpen > 0.5) {
        vec4 q_b2 = fx_straight(sm_blur(q_uv, preSharpenRadius));
        q_c.rgb += (q_src.rgb - q_b2.rgb) * preSharpen * 0.01 * 0.8;
    }
    float q_ob = outBlackLevel * 0.01;
    float q_ow = max(outWhiteLevel * 0.01, q_ob + 0.05);
    q_c.rgb = clamp((q_c.rgb - q_ob) / (q_ow - q_ob), 0.0, 4.0)
            * (q_ow - q_ob) + q_ob;
    q_c.a = clamp(q_c.a * outAlphaGain * 0.01, 0.0, 1.0);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) return fx_out(vec4(vec3(q_c.a), 1.0));
    if (q_v == 2) return fx_out(vec4(vec3(fx_luma(q_c.rgb)), 1.0));
    if (q_v == 3) return fx_out(vec4(vec3(sm_edge(q_uv)), 1.0));
    if (q_v == 4 && q_uv.x < 0.5) return sm_src(q_uv);
    return fx_out(q_c);
}
"""

WRAP = r"""
vec4 ob_effect_main(vec2 uv) { return sm_post(sm_core(uv), uv); }
"""

PLUGINS = []
LAYOUT = ["Monoscopic 2:1", "Stereoscopic Over-Under",
          "Stereoscopic Side-by-Side", "Rectilinear (Flat)"]


def make(slug, name, vendor, vendor_disp, category, summary, core,
         presets, shader, margin=128, wrap=False):
    assert len(presets) == 13, (slug, len(presets))
    std = [dict(q) for q in STD]
    if wrap:  # equirectangular: seamless longitude wrap by default
        for q in std:
            if q["id"] == "edgeMode":
                q["default"] = 2
    body = SM_COMMON + shader + WRAP
    PLUGINS.append(plug(
        slug, name, vendor, vendor_disp, category, summary,
        core + std + [dict(q) for q in STD2],
        [preset("Default")] + [preset(n, **kw) for n, kw in presets],
        [(1.0, body)], margin))


MT, MTD = "mettle", "Mettle"
PE, PED = "plugineverything", "Plugin Everything"

# ================= Mettle SkyBox suite =================
make("skybox-rotate-sphere", "SkyBox Rotate Sphere", MT, MTD, "Mettle SkyBox",
     "Reorient equirectangular 360 footage on the sphere: tilt, pan and roll "
     "to correct the horizon or recentre the focal point, with seamless "
     "longitude wrap, stereo layouts and pole patching.",
     [E("frameLayout", "Frame Layout", LAYOUT, 0),
      A("tiltX", "Tilt (X-axis)", -12),
      A("panY", "Pan (Y-axis)", 35),
      A("rollZ", "Roll (Z-axis)", 0),
      F("interpolate", "Interpolate (%)", 100, 0, 100),
      F("autoRotate", "Auto Rotate (deg/sec)", 0, -90, 90),
      E("rotateAxis", "Auto Rotate Axis", ["Pan (Y)", "Tilt (X)", "Roll (Z)"], 0),
      F("polePinch", "Pole Pinch Fix (%)", 35, 0, 100),
      F("nadirPatch", "Nadir Patch (%)", 0, 0, 100),
      C("nadirColor", "Nadir Patch Color", "#101418"),
      F("zenithPatch", "Zenith Patch (%)", 0, 0, 100),
      C("zenithColor", "Zenith Patch Color", "#B8CCE0"),
      F("patchRadius", "Patch Radius (deg)", 18, 2, 80),
      F("stereoDisparity", "Stereo Disparity (deg)", 0, -10, 10),
      F("seamBlend", "Seam Blend (%)", 50, 0, 100),
      B("mirrorPoles", "Mirror At Poles", False)],
     [("Level Horizon", dict(tiltX=0, panY=0, rollZ=0)),
      ("Look Left", dict(panY=-70, tiltX=-5)),
      ("Look Up", dict(tiltX=-55, panY=10)),
      ("Look Down", dict(tiltX=55, panY=-20)),
      ("Dutch Roll", dict(rollZ=28, panY=45)),
      ("Slow Spin", dict(autoRotate=12, tiltX=-8)),
      ("Fast Spin", dict(autoRotate=60, rotateAxis=0)),
      ("Tilt Orbit", dict(autoRotate=20, rotateAxis=1, panY=0)),
      ("Nadir Logo Cover", dict(nadirPatch=100, patchRadius=24, tiltX=20)),
      ("Zenith Sky Patch", dict(zenithPatch=100, patchRadius=30)),
      ("Stereo Over-Under", dict(frameLayout=1, stereoDisparity=2.5)),
      ("Half Blend", dict(interpolate=50, panY=90)),
      ("Mirror Poles", dict(mirrorPoles=True, polePinch=80, tiltX=-30))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_eye = 0.0;
    vec2 q_euv = sm_eye_uv(uv, frameLayout, q_eye);
    vec3 q_dir = sm_dir_from_uv(q_euv);
    float q_t = aurea.time.x * autoRotate * 0.0174533;
    float q_tilt = tiltX; float q_pan = panY; float q_roll = rollZ;
    int q_ax = int(floor(rotateAxis + 0.5));
    if (q_ax == 0) q_pan += q_t;
    else if (q_ax == 1) q_tilt += q_t;
    else q_roll += q_t;
    q_pan += q_eye * stereoDisparity * 0.0174533;
    vec3 q_src_dir = sm_rot3(q_dir, -q_tilt, -q_pan, -q_roll);
    if (mirrorPoles > 0.5) q_src_dir.y = abs(q_src_dir.y) * sign(q_dir.y + 0.001);
    vec2 q_suv = sm_uv_from_dir(q_src_dir);
    // Pole pinch fix: pull samples away from the singular pole rows.
    float q_pole = smoothstep(0.72, 1.0, abs(q_src_dir.y));
    q_suv.y = mix(q_suv.y, 0.5 + sign(q_suv.y - 0.5) * 0.36,
                  q_pole * polePinch * 0.01 * 0.6);
    vec2 q_place = sm_eye_place(q_suv, uv, frameLayout);
    vec4 q_col = sm_wrap(q_place);
    if (seamBlend > 0.5) {
        float q_seam = smoothstep(0.06, 0.0, min(q_suv.x, 1.0 - q_suv.x));
        vec4 q_other = sm_wrap(sm_eye_place(
            vec2(fract(q_suv.x + 0.5), q_suv.y), uv, frameLayout));
        q_col = mix(q_col, q_other, q_seam * seamBlend * 0.01 * 0.25);
    }
    float q_lat = asin(clamp(q_dir.y, -1.0, 1.0)) * 57.29578;
    float q_nadir = smoothstep(-90.0 + patchRadius, -90.0 + patchRadius * 0.3, q_lat);
    float q_zen = smoothstep(90.0 - patchRadius, 90.0 - patchRadius * 0.3, q_lat);
    vec4 q_st = fx_straight(q_col);
    q_st.rgb = mix(q_st.rgb, nadirColor.rgb, q_nadir * nadirPatch * 0.01);
    q_st.rgb = mix(q_st.rgb, zenithColor.rgb, q_zen * zenithPatch * 0.01);
    q_st.a = max(q_st.a, max(q_nadir * nadirPatch, q_zen * zenithPatch) * 0.01);
    vec4 q_orig = sm_wrap(uv);
    return mix(q_orig, fx_out(q_st), clamp(interpolate * 0.01, 0.0, 1.0));
}
""", margin=0, wrap=True)

make("skybox-project-2d", "SkyBox Project 2D", MT, MTD, "Mettle SkyBox",
     "Project a flat 2D layer (text, logo, graphic) onto the 360 sphere: "
     "place it by rotation, size it in degrees of field of view, with stereo "
     "disparity and a transparent, solid or original-360 background.",
     [E("frameLayout", "Frame Layout", LAYOUT, 0),
      F("scaleDeg", "Scale (deg FOV)", 70, 5, 320),
      A("rotateProjX", "Rotate Projection X", -8),
      A("rotateProjY", "Rotate Projection Y", 0),
      A("rotateProjZ", "Rotate Projection Z", 0),
      A("rotateSrcX", "Rotate Source X", 0),
      A("rotateSrcY", "Rotate Source Y", 0),
      A("rotateSrcZ", "Rotate Source Z", 0),
      F("opacity", "Opacity (%)", 100, 0, 100),
      E("backgroundMode", "Background",
        ["Transparent", "Original 360", "Solid Color"], 1),
      C("bgColor", "Background Color", "#0A1420"),
      F("stereoDisparity", "Stereo Disparity (deg)", 0, -10, 10),
      F("edgeFeather", "Edge Feather (%)", 12, 0, 100),
      F("curvature", "Sphere Curvature (%)", 100, 0, 200),
      P("center", "Projection Center", [0.5, 0.5]),
      F("interpolate", "Interpolate (%)", 100, 0, 100)],
     [("Logo Front", dict(scaleDeg=55, rotateProjX=0)),
      ("Wide Banner", dict(scaleDeg=150, rotateProjX=-15)),
      ("Behind You", dict(rotateProjY=180, scaleDeg=80)),
      ("Floor Graphic", dict(rotateProjX=72, scaleDeg=90)),
      ("Ceiling Graphic", dict(rotateProjX=-72, scaleDeg=90)),
      ("Small Badge", dict(scaleDeg=28, rotateProjY=-35, rotateProjX=-20)),
      ("Tilted Poster", dict(rotateSrcZ=18, rotateProjY=25, scaleDeg=85)),
      ("Flat Overlay", dict(curvature=15, scaleDeg=100)),
      ("Wrap Around", dict(scaleDeg=300, curvature=130)),
      ("Transparent BG", dict(backgroundMode=0, scaleDeg=75)),
      ("Solid BG", dict(backgroundMode=2, bgColor="#1B2A4A")),
      ("Stereo Card", dict(frameLayout=1, stereoDisparity=3)),
      ("Ghost Projection", dict(opacity=45, scaleDeg=120, edgeFeather=45))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_eye = 0.0;
    vec2 q_euv = sm_eye_uv(uv, frameLayout, q_eye);
    vec3 q_dir = sm_dir_from_uv(q_euv);
    float q_pan = rotateProjY + (center.x - 0.5) * 6.2831853
                + q_eye * stereoDisparity * 0.0174533;
    float q_tilt = rotateProjX + (0.5 - center.y) * 3.14159265;
    vec3 q_local = sm_rot3(q_dir, -q_tilt, -q_pan, -rotateProjZ);
    q_local = sm_rot3(q_local, -rotateSrcX, -rotateSrcY, -rotateSrcZ);
    vec4 q_bg = vec4(0.0);
    int q_bm = int(floor(backgroundMode + 0.5));
    if (q_bm == 1) q_bg = sm_wrap(uv);
    else if (q_bm == 2) q_bg = fx_out(vec4(bgColor.rgb, 1.0));
    float q_half = tan(clamp(scaleDeg, 4.0, 340.0) * 0.00872665);
    float q_curve = max(curvature * 0.01, 0.02);
    vec2 q_plane = vec2(q_local.x, -q_local.y)
                 / max(-q_local.z, 0.02) / max(q_half, 0.01);
    q_plane = mix(q_plane, vec2(atan(q_local.x, -q_local.z),
                                atan(-q_local.y, -q_local.z))
                        / max(scaleDeg * 0.00872665, 0.01), q_curve - 0.5);
    vec2 q_suv = q_plane * 0.5 + vec2(0.5);
    float q_inside = step(0.0, q_suv.x) * step(q_suv.x, 1.0)
                   * step(0.0, q_suv.y) * step(q_suv.y, 1.0)
                   * step(0.02, -q_local.z);
    vec2 q_edge_d = min(q_suv, vec2(1.0) - q_suv);
    float q_feather = smoothstep(0.0, max(edgeFeather * 0.004, 0.001),
                                 min(q_edge_d.x, q_edge_d.y));
    vec4 q_graphic = fx_src(clamp(q_suv, vec2(0.0), vec2(1.0)));
    float q_a = q_graphic.a * q_inside * q_feather * opacity * 0.01;
    vec4 q_res = vec4(q_graphic.rgb * (q_a / max(q_graphic.a, 0.001))
                      + q_bg.rgb * (1.0 - q_a),
                      q_a + q_bg.a * (1.0 - q_a));
    return mix(sm_wrap(uv), q_res, clamp(interpolate * 0.01, 0.0, 1.0));
}
""", margin=0, wrap=True)

make("skybox-viewer", "SkyBox Viewer", MT, MTD, "Mettle SkyBox",
     "Sphere-to-plane viewer: extract a rectilinear, fisheye, stereographic "
     "or cylindrical camera view from equirectangular 360 footage with pan, "
     "tilt, roll, field of view and lens distortion.",
     [E("frameLayout", "Frame Layout", LAYOUT, 0),
      E("projection", "Projection",
        ["Rectilinear", "Fisheye", "Stereographic", "Cylindrical"], 0),
      F("fovDeg", "Field Of View (deg)", 95, 20, 320),
      A("panY", "Pan (Y-axis)", 25),
      A("tiltX", "Tilt (X-axis)", -10),
      A("rollZ", "Roll (Z-axis)", 0),
      P("center", "View Center", [0.5, 0.5]),
      F("lensDistortion", "Lens Distortion (%)", 0, -100, 100),
      E("stereoEye", "Stereo Eye", ["Left / Top", "Right / Bottom"], 0),
      F("autoPan", "Auto Pan (deg/sec)", 0, -90, 90),
      B("gridOverlay", "Grid Overlay", False),
      C("gridColor", "Grid Color", "#FFFFFF"),
      F("gridSpacing", "Grid Spacing (deg)", 15, 5, 90),
      F("horizonLevel", "Horizon Level (%)", 0, 0, 100),
      F("interpolate", "Interpolate (%)", 100, 0, 100)],
     [("Standard View", dict(fovDeg=90, panY=0, tiltX=0)),
      ("Wide Angle", dict(fovDeg=140, panY=-30)),
      ("Telephoto", dict(fovDeg=40, panY=55, tiltX=-18)),
      ("Little Planet", dict(projection=2, fovDeg=300, tiltX=65)),
      ("Fisheye Dome", dict(projection=1, fovDeg=220, tiltX=-25)),
      ("Cylinder Wrap", dict(projection=3, fovDeg=200)),
      ("Slow Tour", dict(autoPan=10, fovDeg=100)),
      ("Dutch View", dict(rollZ=24, fovDeg=110)),
      ("Look Behind", dict(panY=180, fovDeg=95)),
      ("Grid Check", dict(gridOverlay=True, gridSpacing=10)),
      ("Barrel Lens", dict(lensDistortion=55, fovDeg=120)),
      ("Pincushion", dict(lensDistortion=-45, fovDeg=80)),
      ("Right Eye", dict(frameLayout=1, stereoEye=1, fovDeg=100))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_p = (uv - center) * 2.0;
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    q_p.x *= q_aspect;
    float q_r2 = dot(q_p, q_p);
    q_p *= 1.0 + lensDistortion * 0.01 * 0.35 * q_r2;
    float q_half = clamp(fovDeg, 10.0, 340.0) * 0.00872665;
    int q_proj = int(floor(projection + 0.5));
    vec3 q_dir = vec3(0.0, 0.0, -1.0);
    if (q_proj == 0) {
        q_dir = normalize(vec3(q_p.x * tan(q_half), -q_p.y * tan(q_half), -1.0));
    } else if (q_proj == 1) {
        float q_r = length(q_p);
        float q_theta = q_r * q_half;
        vec2 q_u = q_r > 0.001 ? q_p / q_r : vec2(0.0);
        q_dir = vec3(q_u.x * sin(q_theta), -q_u.y * sin(q_theta), -cos(q_theta));
    } else if (q_proj == 2) {
        float q_k = 2.0 / (1.0 + q_r2 * tan(q_half * 0.5) * tan(q_half * 0.5));
        q_dir = normalize(vec3(q_p.x * tan(q_half * 0.5) * q_k,
                               -q_p.y * tan(q_half * 0.5) * q_k,
                               1.0 - q_k));
    } else {
        float q_lon = q_p.x * q_half;
        float q_lat = atan(-q_p.y * tan(min(q_half, 1.4)));
        q_dir = vec3(cos(q_lat) * sin(q_lon), sin(q_lat),
                     -cos(q_lat) * cos(q_lon));
    }
    float q_pan = panY + aurea.time.x * autoPan * 0.0174533;
    float q_tilt = tiltX * (1.0 - horizonLevel * 0.01);
    float q_roll = rollZ * (1.0 - horizonLevel * 0.01);
    q_dir = sm_rot3(q_dir, q_tilt, q_pan, q_roll);
    vec2 q_suv = sm_uv_from_dir(q_dir);
    vec2 q_fake_orig = uv;
    int q_l = int(floor(frameLayout + 0.5));
    if (q_l == 1) q_fake_orig = vec2(0.5, stereoEye > 0.5 ? 0.75 : 0.25);
    if (q_l == 2) q_fake_orig = vec2(stereoEye > 0.5 ? 0.75 : 0.25, 0.5);
    vec4 q_col = sm_wrap(sm_eye_place(q_suv, q_fake_orig, frameLayout));
    if (gridOverlay > 0.5) {
        vec2 q_g = abs(fract(q_suv * vec2(360.0, 180.0) / gridSpacing) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        vec4 q_st = fx_straight(q_col);
        q_st.rgb = mix(q_st.rgb, gridColor.rgb, q_line * 0.65);
        q_st.a = max(q_st.a, q_line);
        q_col = fx_out(q_st);
    }
    return mix(sm_wrap(uv), q_col, clamp(interpolate * 0.01, 0.0, 1.0));
}
""", margin=0, wrap=True)

make("skybox-convertor", "SkyBox Convertor", MT, MTD, "Mettle SkyBox",
     "Convert between 360 formats: equirectangular, cubemap cross, cubemap "
     "strip, little-planet stereographic and fisheye, with sphere rotation, "
     "stereo layouts and seam blending.",
     [E("inputFormat", "Input Format",
        ["Equirectangular", "Cubemap Cross", "Cubemap Strip",
         "Little Planet", "Fisheye 180"], 0),
      E("outputFormat", "Output Format",
        ["Equirectangular", "Cubemap Cross", "Cubemap Strip",
         "Little Planet", "Fisheye 180"], 1),
      E("frameLayout", "Frame Layout", LAYOUT, 0),
      A("panY", "Pan (Y-axis)", 0),
      A("tiltX", "Tilt (X-axis)", 0),
      A("rollZ", "Roll (Z-axis)", 0),
      F("fovDeg", "Fisheye / Planet FOV (deg)", 240, 60, 360),
      F("scalePct", "Output Scale (%)", 100, 20, 200),
      P("center", "Output Center", [0.5, 0.5]),
      C("bgColor", "Background Color", "#000000"),
      F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
      B("flipHorizontal", "Flip Horizontal", False),
      B("flipVertical", "Flip Vertical", False),
      F("seamBlend", "Seam Blend (%)", 50, 0, 100),
      F("interpolate", "Interpolate (%)", 100, 0, 100)],
     [("Equirect To Cube", dict(outputFormat=1)),
      ("Cube To Equirect", dict(inputFormat=1, outputFormat=0)),
      ("Equirect To Strip", dict(outputFormat=2)),
      ("Strip To Equirect", dict(inputFormat=2, outputFormat=0)),
      ("Little Planet", dict(outputFormat=3, tiltX=55, fovDeg=300)),
      ("Planet To Equirect", dict(inputFormat=3, outputFormat=0, fovDeg=300)),
      ("Fisheye Dome", dict(outputFormat=4, fovDeg=180, tiltX=-20)),
      ("Fisheye To Equirect", dict(inputFormat=4, outputFormat=0)),
      ("Rotated Cube", dict(outputFormat=1, panY=45, tiltX=-15)),
      ("Cube To Planet", dict(inputFormat=1, outputFormat=3, fovDeg=280)),
      ("Mirrored Equirect", dict(outputFormat=0, flipHorizontal=True)),
      ("Small Cube Cross", dict(outputFormat=1, scalePct=70, bgColor="#101820")),
      ("Stereo Convert", dict(frameLayout=1, outputFormat=1))],
     r"""
vec3 sb_cube_dir(vec2 q_uv, float q_strip) {
    vec2 q_cell; vec2 q_f;
    if (q_strip > 0.5) {
        q_cell = vec2(floor(q_uv.x * 6.0), 0.0);
        q_f = vec2(fract(q_uv.x * 6.0), q_uv.y);
    } else {
        q_cell = floor(q_uv * vec2(4.0, 3.0));
        q_f = fract(q_uv * vec2(4.0, 3.0));
    }
    vec2 q_p = q_f * 2.0 - 1.0;
    int q_face = -1;
    if (q_strip > 0.5) q_face = int(q_cell.x);
    else if (q_cell.y < 0.5 && q_cell.x > 0.5 && q_cell.x < 1.5) q_face = 4;
    else if (q_cell.y > 1.5 && q_cell.x > 0.5 && q_cell.x < 1.5) q_face = 5;
    else if (q_cell.y > 0.5 && q_cell.y < 1.5) q_face = int(q_cell.x);
    if (q_face == 0) return normalize(vec3(1.0, -q_p.y, q_p.x));
    if (q_face == 1) return normalize(vec3(-q_p.x, -q_p.y, -1.0));
    if (q_face == 2) return normalize(vec3(-1.0, -q_p.y, -q_p.x));
    if (q_face == 3) return normalize(vec3(q_p.x, -q_p.y, 1.0));
    if (q_face == 4) return normalize(vec3(q_p.x, 1.0, q_p.y));
    if (q_face == 5) return normalize(vec3(q_p.x, -1.0, -q_p.y));
    return vec3(0.0);
}
vec2 sb_cube_uv(vec3 q_d, float q_strip, out float q_ok) {
    vec3 q_a = abs(q_d);
    int q_face = 0; vec2 q_p = vec2(0.0);
    if (q_a.x >= q_a.y && q_a.x >= q_a.z) {
        if (q_d.x > 0.0) { q_face = 0; q_p = vec2(q_d.z, -q_d.y) / q_a.x; }
        else { q_face = 2; q_p = vec2(-q_d.z, -q_d.y) / q_a.x; }
    } else if (q_a.z >= q_a.y) {
        if (q_d.z < 0.0) { q_face = 1; q_p = vec2(-q_d.x, -q_d.y) / q_a.z; }
        else { q_face = 3; q_p = vec2(q_d.x, -q_d.y) / q_a.z; }
    } else {
        if (q_d.y > 0.0) { q_face = 4; q_p = vec2(q_d.x, q_d.z) / q_a.y; }
        else { q_face = 5; q_p = vec2(q_d.x, -q_d.z) / q_a.y; }
    }
    vec2 q_f = q_p * 0.5 + 0.5;
    q_ok = 1.0;
    if (q_strip > 0.5) return vec2((float(q_face) + q_f.x) / 6.0, q_f.y);
    vec2 q_cell = vec2(0.0);
    if (q_face < 4) q_cell = vec2(float(q_face), 1.0);
    else if (q_face == 4) q_cell = vec2(1.0, 0.0);
    else q_cell = vec2(1.0, 2.0);
    return (q_cell + q_f) / vec2(4.0, 3.0);
}
vec3 sb_dir_for(vec2 q_uv, float q_fmt) {
    int q_f = int(floor(q_fmt + 0.5));
    if (q_f == 0) return sm_dir_from_uv(q_uv);
    if (q_f == 1) return sb_cube_dir(q_uv, 0.0);
    if (q_f == 2) return sb_cube_dir(q_uv, 1.0);
    vec2 q_p = (q_uv - 0.5) * 2.0;
    float q_r = length(q_p);
    if (q_r > 1.0) return vec3(0.0);
    float q_half = clamp(fovDeg, 30.0, 360.0) * 0.00872665;
    if (q_f == 4) {
        float q_theta = q_r * q_half;
        vec2 q_u = q_r > 0.001 ? q_p / q_r : vec2(0.0);
        return vec3(q_u.x * sin(q_theta), -q_u.y * sin(q_theta), -cos(q_theta));
    }
    float q_k = 2.0 / (1.0 + q_r * q_r * tan(q_half * 0.5) * tan(q_half * 0.5));
    return normalize(vec3(q_p.x * tan(q_half * 0.5) * q_k,
                          -q_p.y * tan(q_half * 0.5) * q_k, 1.0 - q_k));
}
vec2 sb_uv_for(vec3 q_d, float q_fmt, out float q_ok) {
    int q_f = int(floor(q_fmt + 0.5));
    q_ok = 1.0;
    if (q_f == 0) return sm_uv_from_dir(q_d);
    if (q_f == 1) return sb_cube_uv(q_d, 0.0, q_ok);
    if (q_f == 2) return sb_cube_uv(q_d, 1.0, q_ok);
    float q_half = clamp(fovDeg, 30.0, 360.0) * 0.00872665;
    if (q_f == 4) {
        float q_theta = acos(clamp(-q_d.z, -1.0, 1.0));
        float q_r = q_theta / max(q_half, 0.01);
        vec2 q_u = normalize(q_d.xy + vec2(0.0001));
        q_ok = step(q_r, 1.0);
        return vec2(0.5) + vec2(q_u.x, -q_u.y) * q_r * 0.5;
    }
    float q_den = max(1.0 - q_d.z, 0.001);
    vec2 q_p = vec2(q_d.x, -q_d.y) / q_den / max(tan(q_half * 0.5), 0.01);
    q_ok = step(length(q_p), 1.0);
    return vec2(0.5) + q_p * 0.5;
}
vec4 sm_core(vec2 uv) {
    vec2 q_uv = (uv - center) / max(scalePct * 0.01, 0.05) + vec2(0.5);
    if (flipHorizontal > 0.5) q_uv.x = 1.0 - q_uv.x;
    if (flipVertical > 0.5) q_uv.y = 1.0 - q_uv.y;
    vec3 q_dir = sb_dir_for(q_uv, outputFormat);
    vec4 q_bg = fx_out(vec4(bgColor.rgb, bgOpacity * 0.01));
    if (dot(q_dir, q_dir) < 0.001) return q_bg;
    q_dir = sm_rot3(normalize(q_dir), tiltX, panY, rollZ);
    float q_ok = 1.0;
    vec2 q_suv = sb_uv_for(q_dir, inputFormat, q_ok);
    float q_eye = 0.0;
    vec2 q_euv = sm_eye_uv(uv, frameLayout, q_eye);
    vec4 q_col = sm_wrap(sm_eye_place(q_suv, uv, frameLayout));
    if (seamBlend > 0.5 && inputFormat < 0.5) {
        float q_seam = smoothstep(0.05, 0.0, min(q_suv.x, 1.0 - q_suv.x));
        q_col = mix(q_col, sm_wblur(sm_eye_place(q_suv, uv, frameLayout), 6.0),
                    q_seam * seamBlend * 0.01);
    }
    vec4 q_res = mix(q_bg, q_col, q_ok);
    return mix(sm_wrap(uv), q_res, clamp(interpolate * 0.01, 0.0, 1.0));
}
""", margin=0, wrap=True)

make("skybox-360-post-fx", "SkyBox 360 Post FX", MT, MTD, "Mettle SkyBox",
     "Seamless post effects for equirectangular 360 footage: blur, denoise, "
     "sharpen and glow (plus chromatic aberration, digital glitch, fractal "
     "noise and colour gradients) with longitude wrap so no seam shows.",
     [E("frameLayout", "Frame Layout", LAYOUT, 0),
      F("blurriness", "Blur: Blurriness (px)", 6, 0, 120),
      F("denoiseAmount", "Denoise: Amount (%)", 35, 0, 100),
      E("noiseType", "Denoise: Noise Type",
        ["Random Valued", "Salt-and-Pepper"], 0),
      F("noiseLevel", "Denoise: Noise Level (%)", 40, 0, 100),
      F("sharpenAmount", "Sharpen: Amount (%)", 35, 0, 100),
      F("glowThreshold", "Glow: Luma Threshold", 0.65, 0, 1),
      F("glowRadius", "Glow: Radius (px)", 42, 0, 300),
      F("glowBrightness", "Glow: Brightness", 0.8, 0, 4),
      F("glowSaturation", "Glow: Saturation", 1.1, 0, 3),
      B("useTint", "Glow: Use Tint Color", False),
      C("tintColor", "Glow: Tint Color", "#FFD9A0"),
      F("chromAberr", "Chrom. Aberrations (px)", 0, 0, 40),
      F("glitchAmount", "Digital Glitch (%)", 0, 0, 100),
      F("fractalAmount", "Fractal Noise (%)", 0, 0, 100),
      F("gradientAmount", "Color Gradients (%)", 0, 0, 100),
      C("gradientTop", "Gradient Top Color", "#2A4A7A"),
      C("gradientBottom", "Gradient Bottom Color", "#E88A4A")],
     [("Gentle Polish", dict(blurriness=3, sharpenAmount=45, glowBrightness=0.5)),
      ("Dreamy Glow", dict(blurriness=14, glowRadius=90, glowBrightness=1.6,
                           glowThreshold=0.45)),
      ("Clean Denoise", dict(denoiseAmount=85, noiseLevel=65, blurriness=2)),
      ("Salt Pepper Fix", dict(noiseType=1, denoiseAmount=90, noiseLevel=70)),
      ("Crisp Sharpen", dict(sharpenAmount=90, blurriness=0, denoiseAmount=10)),
      ("Warm Tint Glow", dict(useTint=True, tintColor="#FFB060",
                              glowBrightness=1.4, glowSaturation=1.5)),
      ("VR Glitch", dict(glitchAmount=65, chromAberr=14)),
      ("Fractal Sky", dict(fractalAmount=55, gradientAmount=35)),
      ("Sunset Gradient", dict(gradientAmount=70, gradientTop="#1B2A6B",
                               gradientBottom="#FF7A3D")),
      ("Soft Focus", dict(blurriness=28, glowBrightness=0.9, sharpenAmount=0)),
      ("Neon Saturation", dict(glowSaturation=2.4, glowBrightness=1.2,
                               glowThreshold=0.35)),
      ("Stereo Polish", dict(frameLayout=1, denoiseAmount=50)),
      ("Heavy Diffusion", dict(blurriness=55, glowRadius=160,
                               glowBrightness=1.8, denoiseAmount=60))],
     r"""
vec4 sm_core(vec2 uv) {
    vec2 q_uv = uv;
    // Stereo layouts halve the per-eye height/width, so pixel radii scale.
    float q_layout_scale = frameLayout > 0.5 && frameLayout < 2.5 ? 0.62 : 1.0;
    if (glitchAmount > 0.5) {
        float q_row = floor(q_uv.y * 90.0);
        float q_frame = floor(aurea.time.x * 12.0);
        float q_h = fx_hash(vec2(q_row, q_frame + seed));
        float q_shift = step(0.82, q_h) * (q_h - 0.9)
                      * glitchAmount * 0.01 * 0.6;
        q_uv.x = fract(q_uv.x + q_shift);
    }
    vec4 q_src = sm_wrap(q_uv);
    vec4 q_blur = sm_wblur(q_uv, max(blurriness * q_layout_scale, 1.0));
    vec4 q_c = fx_straight(mix(q_src, q_blur,
                               clamp(blurriness / 60.0, 0.0, 0.85)));
    if (denoiseAmount > 0.5) {
        vec4 q_nb = fx_straight(sm_wblur(q_uv, 2.0 + noiseLevel * 0.08));
        float q_dev = length(q_c.rgb - q_nb.rgb);
        float q_gate = noiseType > 0.5
            ? smoothstep(0.12, 0.55, q_dev)
            : smoothstep(0.02, 0.35, q_dev) * (0.4 + noiseLevel * 0.006);
        q_c.rgb = mix(q_c.rgb, q_nb.rgb,
                      clamp(q_gate, 0.0, 1.0) * denoiseAmount * 0.01);
    }
    if (sharpenAmount > 0.5) {
        vec4 q_nb2 = fx_straight(sm_wblur(q_uv, 3.0));
        q_c.rgb += (q_c.rgb - q_nb2.rgb) * sharpenAmount * 0.01 * 1.4;
    }
    if (chromAberr > 0.05) {
        vec2 q_off = fx_uv(vec2(chromAberr, 0.0));
        q_c.r = fx_straight(sm_wrap(q_uv + q_off)).r;
        q_c.b = fx_straight(sm_wrap(q_uv - q_off)).b;
    }
    if (glowBrightness > 0.01 && glowRadius > 0.5) {
        vec4 q_gb = fx_straight(sm_wblur(q_uv, glowRadius * q_layout_scale));
        float q_l = fx_luma(q_gb.rgb);
        float q_k = smoothstep(glowThreshold, glowThreshold + 0.35, q_l);
        vec3 q_glow = q_gb.rgb * q_k;
        float q_gl = fx_luma(q_glow);
        q_glow = max(mix(vec3(q_gl), q_glow, glowSaturation), vec3(0.0));
        if (useTint > 0.5) q_glow *= tintColor.rgb * 1.6;
        q_c.rgb += q_glow * glowBrightness;
    }
    if (fractalAmount > 0.5) {
        vec3 q_dir = sm_dir_from_uv(q_uv);
        float q_n = fx_fbm(q_dir.xy * 3.0 + vec2(seed, q_dir.z * 2.0), 5);
        q_c.rgb += (q_n - 0.5) * fractalAmount * 0.01 * 0.7;
    }
    if (gradientAmount > 0.5) {
        vec3 q_grad = mix(gradientTop.rgb, gradientBottom.rgb,
                          smoothstep(0.05, 0.95, q_uv.y));
        q_c.rgb = mix(q_c.rgb, q_c.rgb * q_grad * 1.8,
                      gradientAmount * 0.01);
    }
    q_c.a = max(q_c.a, fx_straight(q_src).a);
    return fx_out(q_c);
}
""", margin=0, wrap=True)

# ================= Plugin Everything =================
make("thicc-stroke", "Thicc Stroke", PE, PED, "Plugin Everything Stylize",
     "Variable-width stroke drawn around the layer contour with start/end "
     "width, trim paths, gradient colour along the stroke and cap styles, "
     "for masks, shapes and text-like alpha.",
     [F("widthStart", "Width Start (px)", 14, 0, 240),
      F("widthEnd", "Width End (px)", 5, 0, 240),
      E("widthProfile", "Width Profile",
        ["Taper Start-End", "Constant", "Bulge Middle", "Pinch Middle"], 0),
      F("trimStart", "Trim Start (%)", 0, 0, 100),
      F("trimEnd", "Trim End (%)", 100, 0, 100),
      F("trimOffset", "Trim Offset (%)", 0, -100, 100),
      E("trimAxis", "Trim Order", ["Around Center", "Left To Right",
                                   "Top To Bottom"], 0),
      C("colorA", "Stroke Color A", "#FF5DA2"),
      C("colorB", "Stroke Color B", "#7A4DFF"),
      F("gradientAlong", "Gradient Along Stroke (%)", 100, 0, 100),
      F("strokeOpacity", "Stroke Opacity (%)", 100, 0, 100),
      E("capStyle", "Cap Style", ["Round", "Square", "Tapered"], 0),
      F("insideOutside", "Inside / Outside (%)", 55, -100, 100),
      F("contourThreshold", "Contour Threshold (%)", 50, 5, 95),
      F("strokeSoftness", "Stroke Softness (px)", 1.5, 0, 40),
      F("originalMix", "Original Layer Mix (%)", 100, 0, 100),
      F("animateTrim", "Animate Trim (cycles/sec)", 0, -2, 2)],
     [("Pink Taper", dict(colorA="#FF5DA2", colorB="#FFC24D")),
      ("Neon Outline", dict(widthStart=8, widthEnd=8, widthProfile=1,
                            colorA="#00E5FF", colorB="#0077FF")),
      ("Calligraphy", dict(widthStart=34, widthEnd=2, capStyle=2)),
      ("Half Trim", dict(trimEnd=55, animateTrim=0.15)),
      ("Bulge Ribbon", dict(widthProfile=2, widthStart=26, widthEnd=26)),
      ("Pinch Ribbon", dict(widthProfile=3, widthStart=30, widthEnd=30)),
      ("Inside Stroke", dict(insideOutside=-80, widthStart=18, widthEnd=18)),
      ("Outside Halo", dict(insideOutside=95, widthStart=22, widthEnd=22,
                            strokeSoftness=8)),
      ("Mono Ink", dict(colorA="#111111", colorB="#111111", gradientAlong=0)),
      ("Rainbow Sweep", dict(colorA="#FF3B30", colorB="#5856D6",
                             animateTrim=0.3, trimStart=10, trimEnd=90)),
      ("Left Reveal", dict(trimAxis=1, trimEnd=65, widthStart=12)),
      ("Thick Poster", dict(widthStart=52, widthEnd=52, widthProfile=1,
                            capStyle=1, originalMix=85)),
      ("Ghost Stroke", dict(strokeOpacity=40, widthStart=20, widthEnd=20,
                            strokeSoftness=14))],
     r"""
float ts_trim_t(vec2 q_uv) {
    int q_ax = int(floor(trimAxis + 0.5));
    if (q_ax == 1) return clamp(q_uv.x, 0.0, 1.0);
    if (q_ax == 2) return clamp(q_uv.y, 0.0, 1.0);
    vec2 q_c = q_uv - vec2(0.5);
    return fract(atan(q_c.y, q_c.x) / 6.2831853 + 0.5);
}
vec4 sm_core(vec2 uv) {
    float q_d = sm_signed_dist(uv, contourThreshold * 0.01);
    float q_t = ts_trim_t(uv);
    float q_off = fract(trimOffset * 0.01 + aurea.time.x * animateTrim);
    float q_tt = fract(q_t - q_off + 1.0);
    float q_lo = min(trimStart, trimEnd) * 0.01;
    float q_hi = max(trimStart, trimEnd) * 0.01;
    float q_in_trim = smoothstep(q_lo - 0.01, q_lo + 0.01, q_tt)
                    * (1.0 - smoothstep(q_hi - 0.01, q_hi + 0.01, q_tt));
    float q_w = mix(widthStart, widthEnd, q_tt);
    int q_prof = int(floor(widthProfile + 0.5));
    if (q_prof == 1) q_w = widthStart;
    else if (q_prof == 2) q_w = mix(widthStart, widthEnd, q_tt)
                               * (0.35 + 1.3 * sin(q_tt * 3.14159265));
    else if (q_prof == 3) q_w = mix(widthStart, widthEnd, q_tt)
                               * (1.25 - 0.9 * sin(q_tt * 3.14159265));
    int q_cap = int(floor(capStyle + 0.5));
    float q_cap_fade = 1.0;
    if (q_cap == 2) q_cap_fade = smoothstep(q_lo, q_lo + 0.12, q_tt)
                               * (1.0 - smoothstep(q_hi - 0.12, q_hi, q_tt));
    else if (q_cap == 0) q_cap_fade = smoothstep(q_lo - 0.03, q_lo + 0.03, q_tt)
                                    * (1.0 - smoothstep(q_hi - 0.03, q_hi + 0.03, q_tt));
    q_w *= max(q_cap_fade, 0.02);
    float q_center = insideOutside * 0.01 * q_w * 0.5;
    float q_band = 1.0 - smoothstep(q_w * 0.5,
                                    q_w * 0.5 + max(strokeSoftness, 0.4),
                                    abs(q_d - q_center));
    float q_a = q_band * q_in_trim * strokeOpacity * 0.01;
    vec3 q_col = mix(colorA.rgb, colorB.rgb,
                     clamp(q_tt * gradientAlong * 0.01, 0.0, 1.0));
    vec4 q_src = sm_src(uv);
    vec4 q_base = vec4(q_src.rgb * originalMix * 0.01,
                       q_src.a * originalMix * 0.01);
    return vec4(q_col * q_a + q_base.rgb * (1.0 - q_a),
                q_a + q_base.a * (1.0 - q_a));
}
""", margin=256)

make("thicc-pro", "Thicc Pro", PE, PED, "Plugin Everything Stylize",
     "Pro gradient stroke generator: dashes and dots, pen shapes, caps, "
     "trim-path transitions, a built-in repeater and multi-colour gradients "
     "along the layer contour.",
     [F("thiccness", "Thiccness (px)", 18, 0, 300),
      E("widthMode", "Width Mode",
        ["Graph Taper", "Constant", "Noise Wobble", "Pulse"], 0),
      F("widthEndPct", "End Width (%)", 45, 0, 300),
      F("dashLength", "Dash Length (%)", 60, 0, 100),
      F("gapLength", "Gap Length (%)", 25, 0, 100),
      F("dashFrequency", "Dash Frequency", 18, 1, 120),
      B("dotMode", "Dot Mode", False),
      E("penShape", "Pen Shape", ["Round", "Square", "Diamond", "Slash"], 0),
      C("colorA", "Gradient Color A", "#00E5FF"),
      C("colorB", "Gradient Color B", "#7A4DFF"),
      C("colorC", "Gradient Color C", "#FF2EA6"),
      E("gradientMode", "Gradient Mode",
        ["Along Path", "Across Width", "Radial", "Non-Interpolated"], 0),
      F("trimStart", "Trim Start (%)", 0, 0, 100),
      F("trimEnd", "Trim End (%)", 100, 0, 100),
      F("trimOffset", "Trim Offset (%)", 0, -100, 100),
      I("repeaterCount", "Repeater Copies", 3, 1, 12),
      F("repeaterSpacing", "Repeater Spacing (px)", 26, -160, 160),
      F("repeaterHue", "Repeater Hue Shift (deg)", 24, -180, 180),
      F("insideOutside", "Inside / Outside (%)", 60, -100, 100),
      F("strokeOpacity", "Stroke Opacity (%)", 100, 0, 100)],
     [("Gradient Dash", dict()),
      ("Dot Trail", dict(dotMode=True, dashFrequency=26, thiccness=22)),
      ("Solid Ribbon", dict(dashLength=100, gapLength=0, repeaterCount=1)),
      ("Echo Rings", dict(repeaterCount=6, repeaterSpacing=34,
                          repeaterHue=36, dashLength=100, gapLength=0)),
      ("Square Pen", dict(penShape=1, thiccness=24)),
      ("Diamond Pen", dict(penShape=2, thiccness=30, dashFrequency=12)),
      ("Slash Hatch", dict(penShape=3, dashFrequency=34, thiccness=14)),
      ("Noise Wobble", dict(widthMode=2, thiccness=26)),
      ("Pulse Width", dict(widthMode=3, thiccness=24)),
      ("Hard Bands", dict(gradientMode=3, dashLength=85, gapLength=10)),
      ("Across Gradient", dict(gradientMode=1, thiccness=42,
                               dashLength=100, gapLength=0)),
      ("Trim Reveal", dict(trimEnd=58, trimOffset=12)),
      ("Inside Echo", dict(insideOutside=-70, repeaterSpacing=-24,
                           repeaterCount=4))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_d = sm_signed_dist(uv, 0.5);
    vec2 q_c = uv - vec2(0.5);
    float q_t = fract(atan(q_c.y, q_c.x) / 6.2831853 + 0.5);
    float q_tt = fract(q_t - trimOffset * 0.01 + 1.0);
    float q_lo = min(trimStart, trimEnd) * 0.01;
    float q_hi = max(trimStart, trimEnd) * 0.01;
    float q_in_trim = smoothstep(q_lo - 0.008, q_lo + 0.008, q_tt)
                    * (1.0 - smoothstep(q_hi - 0.008, q_hi + 0.008, q_tt));
    float q_w = thiccness;
    int q_wm = int(floor(widthMode + 0.5));
    if (q_wm == 0) q_w *= mix(1.0, widthEndPct * 0.01, q_tt);
    else if (q_wm == 2) q_w *= 0.55 + 0.9 * fx_noise(vec2(q_tt * 14.0, seed));
    else if (q_wm == 3) q_w *= 0.7 + 0.55 * (0.5 + 0.5 * sin(
        aurea.time.x * 3.14159265 + q_tt * 12.566));
    float q_dash_phase = fract(q_tt * dashFrequency);
    float q_duty = dashLength / max(dashLength + gapLength, 0.01);
    float q_dash = 1.0 - smoothstep(q_duty - 0.04, q_duty + 0.04, q_dash_phase);
    if (dotMode > 0.5) {
        float q_dot = 1.0 - smoothstep(0.16, 0.24, abs(q_dash_phase - 0.5));
        q_dash = q_dot;
    }
    int q_pen = int(floor(penShape + 0.5));
    float q_pen_mod = 1.0;
    if (q_pen == 1) q_pen_mod = 1.18;
    else if (q_pen == 2) q_pen_mod = 0.45 + 1.1 * abs(q_dash_phase - 0.5);
    else if (q_pen == 3) q_pen_mod = 0.6 + 0.8 * q_dash_phase;
    vec4 q_src = sm_src(uv);
    vec4 q_res = q_src;
    float q_center0 = insideOutside * 0.01 * q_w * 0.5;
    for (int q_i = 11; q_i >= 0; --q_i) {
        if (q_i >= repeaterCount) continue;
        float q_center = q_center0 + float(q_i) * repeaterSpacing;
        float q_band = 1.0 - smoothstep(q_w * q_pen_mod * 0.5,
                                        q_w * q_pen_mod * 0.5 + 1.2,
                                        abs(q_d - q_center));
        float q_a = q_band * q_dash * q_in_trim * strokeOpacity * 0.01
                  * pow(0.82, float(q_i));
        float q_gt = q_tt;
        int q_gm = int(floor(gradientMode + 0.5));
        if (q_gm == 1) q_gt = clamp((q_d - q_center) / max(q_w, 1.0) + 0.5, 0.0, 1.0);
        else if (q_gm == 2) q_gt = clamp(length(q_c) * 1.6, 0.0, 1.0);
        else if (q_gm == 3) q_gt = floor(q_tt * 3.0) / 2.0;
        vec3 q_col = q_gt < 0.5 ? mix(colorA.rgb, colorB.rgb, q_gt * 2.0)
                                : mix(colorB.rgb, colorC.rgb, q_gt * 2.0 - 1.0);
        if (abs(repeaterHue) > 0.5 && q_i > 0) {
            vec3 q_hsv = fx_rgb2hsv(max(q_col, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + repeaterHue / 360.0 * float(q_i));
            q_col = fx_hsv2rgb(q_hsv);
        }
        q_res = vec4(q_col * q_a + q_res.rgb * (1.0 - q_a),
                     q_a + q_res.a * (1.0 - q_a));
    }
    return q_res;
}
""", margin=384)

make("effect-matte", "Effect Matte", PE, PED, "Plugin Everything Matte",
     "A perfectly sized, customisable matte applied directly to the layer: "
     "alpha-shaped, rounded-box, ellipse or polygon matte with expansion, "
     "roundness, feathering, border and invert, no track-matte layer needed.",
     [E("matteShape", "Matte Shape",
        ["Alpha Shape", "Rounded Box", "Ellipse", "Polygon"], 1),
      F("expansion", "Expansion (px)", 26, -200, 400),
      F("roundness", "Roundness (%)", 22, 0, 100),
      F("feather", "Feather (px)", 10, 0, 200),
      B("invertMatte", "Invert Matte", False),
      F("matteOpacity", "Matte Opacity (%)", 100, 0, 100),
      P("matteCenter", "Matte Center", [0.5, 0.5]),
      F("matteWidth", "Matte Width (%)", 82, 5, 200),
      F("matteHeight", "Matte Height (%)", 76, 5, 200),
      A("matteRotation", "Matte Rotation", 0),
      F("borderWidth", "Border Width (px)", 4, 0, 120),
      C("borderColor", "Border Color", "#FFFFFF"),
      C("fillColor", "Outside Fill Color", "#0A1420"),
      F("fillOpacity", "Outside Fill Opacity (%)", 0, 0, 100),
      I("polygonSides", "Polygon Sides", 6, 3, 12),
      F("alphaThreshold", "Alpha Threshold (%)", 50, 5, 95),
      F("originalMix", "Original Layer Mix (%)", 100, 0, 100)],
     [("Rounded Card", dict()),
      ("Alpha Hug", dict(matteShape=0, expansion=18, feather=6)),
      ("Tight Alpha", dict(matteShape=0, expansion=-8, feather=2)),
      ("Circle Crop", dict(matteShape=2, matteWidth=72, matteHeight=72)),
      ("Hexagon", dict(matteShape=3, polygonSides=6, matteWidth=80,
                       matteHeight=80)),
      ("Triangle", dict(matteShape=3, polygonSides=3, matteRotation=0)),
      ("Inverted Frame", dict(invertMatte=True, fillOpacity=85)),
      ("Soft Vignette Matte", dict(matteShape=2, feather=90, expansion=60)),
      ("Tilted Matte", dict(matteRotation=14, matteWidth=74)),
      ("Bold Border", dict(borderWidth=18, borderColor="#FFC24D")),
      ("No Border", dict(borderWidth=0, roundness=45)),
      ("Letterbox", dict(matteWidth=110, matteHeight=52, roundness=4)),
      ("Ghost Matte", dict(matteOpacity=55, fillOpacity=40))],
     r"""
float em_shape_dist(vec2 q_uv) {
    vec2 q_px = fx_px(q_uv);
    vec2 q_c = fx_px(matteCenter);
    vec2 q_size = aurea.region.zw * vec2(matteWidth, matteHeight) * 0.005;
    vec2 q_rel = fx_rot(q_px - q_c, -matteRotation);
    int q_shape = int(floor(matteShape + 0.5));
    if (q_shape == 0) return sm_signed_dist(q_uv, alphaThreshold * 0.01);
    if (q_shape == 2) {
        vec2 q_n = q_rel / max(q_size, vec2(1.0));
        return (length(q_n) - 1.0) * min(q_size.x, q_size.y);
    }
    if (q_shape == 3) {
        float q_ang = atan(q_rel.y, q_rel.x) + 1.5707963;
        float q_seg = 6.2831853 / float(max(polygonSides, 3));
        float q_a = mod(q_ang, q_seg) - q_seg * 0.5;
        float q_r = length(q_rel / max(q_size, vec2(1.0)));
        return (q_r * cos(q_a) - cos(q_seg * 0.5)) * min(q_size.x, q_size.y);
    }
    float q_rad = roundness * 0.01 * min(q_size.x, q_size.y);
    vec2 q_q = abs(q_rel) - (q_size - vec2(q_rad));
    return length(max(q_q, vec2(0.0))) + min(max(q_q.x, q_q.y), 0.0) - q_rad;
}
vec4 sm_core(vec2 uv) {
    float q_d = em_shape_dist(uv) - expansion;
    float q_m = 1.0 - smoothstep(-max(feather, 0.5), max(feather, 0.5), q_d);
    if (invertMatte > 0.5) q_m = 1.0 - q_m;
    q_m *= matteOpacity * 0.01;
    vec4 q_src = fx_straight(sm_src(uv));
    vec3 q_col = q_src.rgb;
    float q_a = q_src.a * q_m * originalMix * 0.01;
    float q_out_a = (1.0 - q_m) * fillOpacity * 0.01;
    q_col = mix(fillColor.rgb, q_col, clamp(q_m + (1.0 - fillOpacity * 0.01), 0.0, 1.0));
    q_a = max(q_a, q_out_a);
    if (borderWidth > 0.5) {
        float q_border = 1.0 - smoothstep(borderWidth * 0.5,
                                          borderWidth * 0.5 + max(feather * 0.4, 0.6),
                                          abs(q_d));
        q_col = mix(q_col, borderColor.rgb, q_border);
        q_a = max(q_a, q_border);
    }
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
""", margin=256)

make("fxaa", "FXAA", PE, PED, "Plugin Everything Stylize",
     "Industry-standard fast approximate anti-aliasing for aliased edges: "
     "luma edge detection with directional blending, subpixel quality and "
     "contrast controls, alpha-safe.",
     [F("amount", "Amount (%)", 100, 0, 100),
      F("edgeThreshold", "Edge Threshold (%)", 16, 1, 80),
      F("edgeThresholdMin", "Edge Threshold Min (%)", 4, 0, 40),
      F("subpixelQuality", "Subpixel Quality (%)", 75, 0, 100),
      I("searchSteps", "Search Steps", 6, 1, 16),
      F("contrastBoost", "Contrast Boost (%)", 0, -50, 100),
      E("lumaMode", "Luma Mode", ["Rec.709", "Green Channel", "Max RGB"], 0),
      F("sharpenAfter", "Sharpen After (%)", 18, 0, 150),
      B("gammaCorrect", "Gamma Correct Luma", True),
      F("alphaProtect", "Alpha Edge Protect (%)", 60, 0, 100),
      I("iterations", "Iterations", 1, 1, 4),
      F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
      B("showEdges", "Show Detected Edges", False)],
     [("Default AA", dict()),
      ("Strong AA", dict(amount=100, edgeThreshold=8, subpixelQuality=100,
                         iterations=2)),
      ("Subtle AA", dict(amount=55, edgeThreshold=28, subpixelQuality=40)),
      ("Text Crisp", dict(edgeThreshold=10, sharpenAfter=55,
                          subpixelQuality=60)),
      ("Logo Smooth", dict(subpixelQuality=100, searchSteps=12,
                           alphaProtect=90)),
      ("Low Quality Fast", dict(searchSteps=2, subpixelQuality=25)),
      ("High Quality", dict(searchSteps=16, iterations=3, edgeThreshold=6)),
      ("Edge Debug", dict(showEdges=True)),
      ("Gamma Off", dict(gammaCorrect=False, edgeThreshold=20)),
      ("Green Luma", dict(lumaMode=1)),
      ("Max RGB Luma", dict(lumaMode=2, edgeThreshold=12)),
      ("Punchy AA", dict(contrastBoost=45, sharpenAfter=70)),
      ("Half Blend", dict(blendOriginal=50, amount=90))],
     r"""
float fxaa_luma(vec4 q_c) {
    vec3 q_rgb = fx_straight(q_c).rgb;
    if (gammaCorrect > 0.5) q_rgb = fx_srgb(q_rgb);
    int q_m = int(floor(lumaMode + 0.5));
    if (q_m == 1) return q_rgb.g;
    if (q_m == 2) return max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    return fx_luma(q_rgb);
}
vec4 fxaa_pass(vec2 q_uv, out float q_edge_amt) {
    vec2 q_d = fx_uv(vec2(1.0));
    vec4 q_c = sm_src(q_uv);
    float q_lc = fxaa_luma(q_c);
    float q_ln = fxaa_luma(sm_src(q_uv + vec2(0.0, -q_d.y)));
    float q_ls = fxaa_luma(sm_src(q_uv + vec2(0.0, q_d.y)));
    float q_lw = fxaa_luma(sm_src(q_uv + vec2(-q_d.x, 0.0)));
    float q_le = fxaa_luma(sm_src(q_uv + vec2(q_d.x, 0.0)));
    float q_lmin = min(q_lc, min(min(q_ln, q_ls), min(q_lw, q_le)));
    float q_lmax = max(q_lc, max(max(q_ln, q_ls), max(q_lw, q_le)));
    float q_range = q_lmax - q_lmin;
    float q_thresh = max(edgeThresholdMin * 0.01,
                         q_lmax * edgeThreshold * 0.01);
    q_edge_amt = clamp(q_range / max(q_thresh, 0.001) - 1.0, 0.0, 1.0);
    if (q_range < q_thresh) return q_c;
    float q_lnw = fxaa_luma(sm_src(q_uv + vec2(-q_d.x, -q_d.y)));
    float q_lne = fxaa_luma(sm_src(q_uv + vec2(q_d.x, -q_d.y)));
    float q_lsw = fxaa_luma(sm_src(q_uv + vec2(-q_d.x, q_d.y)));
    float q_lse = fxaa_luma(sm_src(q_uv + vec2(q_d.x, q_d.y)));
    float q_edge_h = abs(q_lnw + q_lne - 2.0 * q_ln)
                   + abs(q_lw + q_le - 2.0 * q_lc) * 2.0
                   + abs(q_lsw + q_lse - 2.0 * q_ls);
    float q_edge_v = abs(q_lnw + q_lsw - 2.0 * q_lw)
                   + abs(q_ln + q_ls - 2.0 * q_lc) * 2.0
                   + abs(q_lne + q_lse - 2.0 * q_le);
    bool q_horiz = q_edge_h >= q_edge_v;
    float q_grad = q_horiz ? max(abs(q_ln - q_lc), abs(q_ls - q_lc))
                           : max(abs(q_lw - q_lc), abs(q_le - q_lc));
    vec2 q_dir = q_horiz ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    vec2 q_perp = vec2(q_dir.y, q_dir.x);
    float q_sign = 1.0;
    if (q_horiz && abs(q_ln - q_lc) > abs(q_ls - q_lc)) q_sign = -1.0;
    if (!q_horiz && abs(q_lw - q_lc) > abs(q_le - q_lc)) q_sign = -1.0;
    float q_sub = clamp((q_lnw + q_lne + q_lsw + q_lse + q_ln + q_ls
                         + q_lw + q_le) * 0.125 - q_lc, -1.0, 1.0);
    float q_blend = clamp(abs(q_sub) / max(q_range, 0.001), 0.0, 1.0);
    q_blend = q_blend * q_blend * (3.0 - 2.0 * q_blend)
            * subpixelQuality * 0.01 * 0.75;
    float q_search = 1.0;
    for (int q_i = 1; q_i <= 16; ++q_i) {
        if (q_i > searchSteps) break;
        float q_lp = fxaa_luma(sm_src(q_uv + q_dir * q_d * float(q_i)));
        float q_lm = fxaa_luma(sm_src(q_uv - q_dir * q_d * float(q_i)));
        if (abs(q_lp - q_lc) > q_grad * 0.5
            || abs(q_lm - q_lc) > q_grad * 0.5) {
            q_search = float(q_i);
            break;
        }
        q_search = float(q_i);
    }
    float q_offset = clamp(0.5 - q_blend, 0.05, 0.5)
                   * (0.6 + 0.4 / max(q_search, 1.0));
    vec2 q_off = q_perp * q_d * q_offset * q_sign;
    vec4 q_a1 = sm_src(q_uv + q_off);
    vec4 q_a2 = sm_src(q_uv - q_off * 0.5);
    vec4 q_aa = mix(q_a1, q_a2, 0.35);
    float q_alpha_guard = 1.0 - alphaProtect * 0.01
                        * clamp(abs(q_c.a - q_aa.a) * 2.0, 0.0, 1.0);
    return mix(q_c, q_aa, amount * 0.01 * q_alpha_guard);
}
vec4 sm_core(vec2 uv) {
    float q_edge_amt = 0.0;
    vec4 q_c = fxaa_pass(uv, q_edge_amt);
    for (int q_i = 1; q_i < 4; ++q_i) {
        if (q_i >= iterations) break;
        float q_e2 = 0.0;
        vec4 q_next = fxaa_pass(uv + fx_uv(vec2(0.35 * float(q_i))), q_e2);
        q_c = mix(q_c, q_next, 0.6);
    }
    if (showEdges > 0.5) {
        return fx_out(vec4(mix(vec3(0.02), vec3(1.0, 0.25, 0.1), q_edge_amt), 1.0));
    }
    vec4 q_st = fx_straight(q_c);
    if (abs(contrastBoost) > 0.5) {
        q_st.rgb = max((q_st.rgb - 0.18)
                       * (1.0 + contrastBoost * 0.01) + 0.18, vec3(0.0));
    }
    if (sharpenAfter > 0.5) {
        vec4 q_b = fx_straight(sm_blur(uv, 1.6));
        q_st.rgb += (q_st.rgb - q_b.rgb) * sharpenAfter * 0.01;
    }
    vec4 q_res = fx_out(q_st);
    return mix(q_res, sm_src(uv), blendOriginal * 0.01);
}
""", margin=8)

make("path-visualizer", "Path Visualizer", PE, PED, "Plugin Everything Stylize",
     "Draws stylish vertices, bezier curves and handles from the layer "
     "contour for a blueprint look: contour line, vertex dots, tangent "
     "handles, grid and animated draw-on.",
     [F("lineWidth", "Line Width (px)", 3, 0, 40),
      C("lineColor", "Line Color", "#7AD0FF"),
      F("vertexSize", "Vertex Size (px)", 9, 0, 60),
      C("vertexColor", "Vertex Color", "#FFFFFF"),
      F("vertexSpacing", "Vertex Spacing (px)", 90, 16, 400),
      F("handleLength", "Handle Length (px)", 42, 0, 240),
      C("handleColor", "Handle Color", "#FFC24D"),
      B("showHandles", "Show Handles", True),
      B("showVertices", "Show Vertices", True),
      F("contourThreshold", "Contour Threshold (%)", 50, 5, 95),
      E("backgroundMode", "Background",
        ["Original Layer", "Dark Blueprint", "Transparent",
         "Light Blueprint"], 1),
      C("bgColor", "Blueprint Color", "#0D2A4A"),
      F("gridAmount", "Grid Amount (%)", 45, 0, 100),
      F("gridSpacing", "Grid Spacing (px)", 48, 8, 240),
      F("dashAmount", "Line Dash (%)", 0, 0, 100),
      F("drawOn", "Draw On (%)", 100, 0, 100),
      F("animateDraw", "Animate Draw (cycles/sec)", 0, -2, 2),
      F("lineGlow", "Line Glow (%)", 35, 0, 100)],
     [("Blueprint", dict()),
      ("White On Dark", dict(lineColor="#FFFFFF", vertexColor="#FF5DA2",
                             handleColor="#7AD0FF")),
      ("Light Blueprint", dict(backgroundMode=3, bgColor="#E8F2FA",
                               lineColor="#1B5A9E", vertexColor="#E8487A",
                               handleColor="#E88A1B")),
      ("Overlay Original", dict(backgroundMode=0, gridAmount=15)),
      ("No Handles", dict(showHandles=False, vertexSpacing=60)),
      ("Dense Vertices", dict(vertexSpacing=38, vertexSize=7)),
      ("Big Vertices", dict(vertexSize=20, vertexSpacing=140, lineWidth=4)),
      ("Dashed Contour", dict(dashAmount=65, lineWidth=4)),
      ("Draw On Anim", dict(animateDraw=0.12, drawOn=70)),
      ("Neon Path", dict(lineColor="#00FFC8", lineGlow=90, lineWidth=4,
                         bgColor="#04140F")),
      ("Transparent Path", dict(backgroundMode=2, gridAmount=0)),
      ("Fine Grid", dict(gridSpacing=20, gridAmount=60, lineWidth=2)),
      ("Bold Handles", dict(handleLength=110, handleColor="#FF2EA6",
                            vertexSize=13))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_d = sm_signed_dist(uv, contourThreshold * 0.01);
    vec2 q_px = fx_px(uv);
    vec2 q_c = uv - vec2(0.5);
    float q_t = fract(atan(q_c.y, q_c.x) / 6.2831853 + 0.5);
    float q_draw = fract(drawOn * 0.01 + aurea.time.x * animateDraw);
    float q_drawn = 1.0 - smoothstep(q_draw - 0.01, q_draw + 0.01, q_t);
    if (drawOn > 99.5 && abs(animateDraw) < 0.001) q_drawn = 1.0;
    float q_dash = 1.0;
    if (dashAmount > 0.5) {
        float q_phase = fract(q_t * 90.0);
        q_dash = mix(1.0, step(q_phase, 0.55), dashAmount * 0.01);
    }
    float q_line = (1.0 - smoothstep(lineWidth * 0.5, lineWidth * 0.5 + 1.2,
                                     abs(q_d))) * q_dash * q_drawn;
    float q_glow = exp(-abs(q_d) / max(lineWidth * 2.2, 1.0))
                 * lineGlow * 0.01 * q_drawn;
    vec2 q_cell = mod(q_px, vec2(vertexSpacing)) - vertexSpacing * 0.5;
    float q_vertex = 0.0;
    if (showVertices > 0.5) {
        q_vertex = (1.0 - smoothstep(vertexSize * 0.5, vertexSize * 0.5 + 1.2,
                                     length(q_cell)))
                 * smoothstep(vertexSpacing * 0.42, vertexSpacing * 0.12,
                              abs(q_d)) * q_drawn;
        float q_ring = 1.0 - smoothstep(1.6, 2.8,
                                        abs(length(q_cell) - vertexSize * 0.85));
        q_vertex = max(q_vertex, q_ring * smoothstep(vertexSpacing * 0.42,
                                                     vertexSpacing * 0.12,
                                                     abs(q_d)) * q_drawn);
    }
    float q_handle = 0.0;
    if (showHandles > 0.5 && handleLength > 0.5) {
        vec2 q_hcell = mod(q_px + vertexSpacing * 0.5, vec2(vertexSpacing))
                     - vertexSpacing * 0.5;
        float q_hdist = abs(q_hcell.y);
        float q_hlen = 1.0 - smoothstep(handleLength * 0.5,
                                        handleLength * 0.5 + 2.0,
                                        abs(q_hcell.x));
        q_handle = (1.0 - smoothstep(1.0, 2.2, q_hdist)) * q_hlen
                 * smoothstep(vertexSpacing * 0.5, vertexSpacing * 0.15,
                              abs(q_d)) * q_drawn;
        float q_tip = 1.0 - smoothstep(3.2, 4.4,
            length(q_hcell - vec2(sign(q_hcell.x) * handleLength * 0.5, 0.0)));
        q_handle = max(q_handle, q_tip * smoothstep(vertexSpacing * 0.5,
                                                    vertexSpacing * 0.15,
                                                    abs(q_d)) * q_drawn);
    }
    int q_bm = int(floor(backgroundMode + 0.5));
    vec4 q_res = vec4(0.0);
    if (q_bm == 0) q_res = sm_src(uv);
    else if (q_bm == 1 || q_bm == 3) q_res = fx_out(vec4(bgColor.rgb, 1.0));
    if (gridAmount > 0.5 && q_bm != 2) {
        vec2 q_g = abs(mod(q_px, vec2(gridSpacing)) - gridSpacing * 0.5);
        float q_grid = smoothstep(gridSpacing * 0.5 - 1.4,
                                  gridSpacing * 0.5, max(q_g.x, q_g.y));
        vec4 q_st = fx_straight(q_res);
        vec3 q_grid_col = q_bm == 3 ? vec3(0.55, 0.7, 0.85)
                                    : vec3(0.35, 0.6, 0.9);
        q_st.rgb = mix(q_st.rgb, q_grid_col, q_grid * gridAmount * 0.01 * 0.55);
        q_res = fx_out(vec4(q_st.rgb, max(q_st.a, q_grid * gridAmount * 0.01)));
    }
    q_res = vec4(handleColor.rgb * q_handle + q_res.rgb * (1.0 - q_handle),
                 q_handle + q_res.a * (1.0 - q_handle));
    float q_line_a = clamp(q_line + q_glow * 0.7, 0.0, 1.0);
    q_res = vec4(lineColor.rgb * q_line_a + q_res.rgb * (1.0 - q_line_a),
                 q_line_a + q_res.a * (1.0 - q_line_a));
    q_res = vec4(vertexColor.rgb * q_vertex + q_res.rgb * (1.0 - q_vertex),
                 q_vertex + q_res.a * (1.0 - q_vertex));
    return q_res;
}
""", margin=128)

make("text-border", "TextBorder", PE, PED, "Plugin Everything Text",
     "Adds a perfectly sized border that automatically fits the text or "
     "layer alpha: width, gap, gradient, dashes, rounded joins and shadow, "
     "updating with the layer content.",
     [F("borderWidth", "Border Width (px)", 16, 0, 240),
      C("borderColor", "Border Color", "#FFFFFF"),
      C("colorB", "Gradient Color B", "#FFC24D"),
      F("gradientAmount", "Gradient Amount (%)", 0, 0, 100),
      A("gradientAngle", "Gradient Angle", 90),
      F("gap", "Gap From Text (px)", 6, -60, 200),
      F("roundness", "Corner Roundness (px)", 6, 0, 80),
      F("dashLength", "Dash Length (%)", 100, 0, 100),
      F("dashFrequency", "Dash Frequency", 24, 1, 120),
      F("borderOpacity", "Border Opacity (%)", 100, 0, 100),
      F("originalMix", "Original Layer Mix (%)", 100, 0, 100),
      F("shadowAmount", "Shadow Amount (%)", 35, 0, 100),
      F("shadowOffsetX", "Shadow Offset X (px)", 6, -120, 120),
      F("shadowOffsetY", "Shadow Offset Y (px)", 8, -120, 120),
      C("shadowColor", "Shadow Color", "#101018"),
      F("contourThreshold", "Contour Threshold (%)", 50, 5, 95),
      B("borderBehind", "Border Behind Text", True)],
     [("White Border", dict()),
      ("Sticker Outline", dict(borderWidth=30, gap=2, roundness=18,
                               shadowAmount=55)),
      ("Gold Gradient", dict(gradientAmount=100, borderColor="#FFC24D",
                             colorB="#B85C1B", borderWidth=12)),
      ("Neon Border", dict(borderColor="#00E5FF", borderWidth=8, gap=14,
                           shadowAmount=0)),
      ("Dashed Border", dict(dashLength=55, dashFrequency=30,
                             borderWidth=10)),
      ("No Gap", dict(gap=0, borderWidth=20)),
      ("Floating Frame", dict(gap=42, borderWidth=6, roundness=4)),
      ("In Front", dict(borderBehind=False, borderOpacity=75,
                        borderWidth=22)),
      ("Soft Shadow", dict(shadowAmount=80, shadowOffsetX=14,
                           shadowOffsetY=18, borderWidth=14)),
      ("Rainbow Edge", dict(gradientAmount=100, borderColor="#FF3B30",
                            colorB="#5856D6", gradientAngle=35)),
      ("Thin Keyline", dict(borderWidth=3, gap=3, shadowAmount=15)),
      ("Chunky Poster", dict(borderWidth=48, roundness=24, gap=0)),
      ("Ghost Border", dict(borderOpacity=40, borderWidth=26, gap=18))],
     r"""
vec4 sm_core(vec2 uv) {
    float q_d = sm_signed_dist(uv, contourThreshold * 0.01);
    float q_center = gap + borderWidth * 0.5;
    float q_soft = max(roundness * 0.35, 0.7);
    float q_band = 1.0 - smoothstep(borderWidth * 0.5,
                                    borderWidth * 0.5 + q_soft,
                                    abs(q_d - q_center));
    if (dashLength < 99.5) {
        vec2 q_c = uv - vec2(0.5);
        float q_t = fract(atan(q_c.y, q_c.x) / 6.2831853 + 0.5);
        float q_phase = fract(q_t * dashFrequency);
        q_band *= 1.0 - smoothstep(dashLength * 0.01 - 0.03,
                                   dashLength * 0.01 + 0.03, q_phase);
    }
    float q_gt = clamp(dot(uv - vec2(0.5), fx_dir(gradientAngle)) + 0.5,
                       0.0, 1.0);
    vec3 q_bcol = mix(borderColor.rgb,
                      mix(borderColor.rgb, colorB.rgb, q_gt),
                      gradientAmount * 0.01);
    float q_ba = q_band * borderOpacity * 0.01;
    vec2 q_shadow_uv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
    float q_sd = sm_signed_dist(q_shadow_uv, contourThreshold * 0.01);
    float q_shadow = (1.0 - smoothstep(0.0, borderWidth + gap + 18.0, q_sd))
                   * shadowAmount * 0.01;
    vec4 q_src = sm_src(uv);
    vec4 q_base = vec4(q_src.rgb * originalMix * 0.01,
                       q_src.a * originalMix * 0.01);
    vec4 q_res = vec4(shadowColor.rgb * q_shadow, q_shadow);
    if (borderBehind > 0.5) {
        q_res = vec4(q_bcol * q_ba + q_res.rgb * (1.0 - q_ba),
                     q_ba + q_res.a * (1.0 - q_ba));
        q_res = vec4(q_base.rgb + q_res.rgb * (1.0 - q_base.a),
                     q_base.a + q_res.a * (1.0 - q_base.a));
    } else {
        q_res = vec4(q_base.rgb + q_res.rgb * (1.0 - q_base.a),
                     q_base.a + q_res.a * (1.0 - q_base.a));
        q_res = vec4(q_bcol * q_ba + q_res.rgb * (1.0 - q_ba),
                     q_ba + q_res.a * (1.0 - q_ba));
    }
    return q_res;
}
""", margin=320)

make("textgrad", "TextGrad", PE, PED, "Plugin Everything Text",
     "A unique gradient fitted to each character, word or line of the text "
     "layer, fully procedural and updating with the source: gradient angle, "
     "offset, scale, stagger and colourise blend.",
     [E("fitMode", "Fit Gradient To",
        ["Each Character", "Each Word", "Each Line", "Whole Layer"], 0),
      F("charWidth", "Character Width (px)", 64, 8, 400),
      F("lineHeight", "Line Height (px)", 84, 10, 500),
      C("colorA", "Gradient Color A", "#FF5DA2"),
      C("colorB", "Gradient Color B", "#FFC24D"),
      C("colorC", "Gradient Color C", "#7A4DFF"),
      A("gradientAngle", "Gradient Angle", 90),
      F("gradientOffset", "Gradient Offset (%)", 0, -100, 100),
      F("gradientScale", "Gradient Scale (%)", 100, 10, 400),
      F("colorizeAmount", "Colorize Amount (%)", 100, 0, 100),
      E("blendMode", "Blend Mode",
        ["Normal", "Multiply", "Screen", "Overlay", "Hue"], 0),
      F("staggerHue", "Stagger Hue Per Unit (deg)", 0, -180, 180),
      F("animateOffset", "Animate Offset (cycles/sec)", 0, -2, 2),
      F("alphaThreshold", "Alpha Threshold (%)", 8, 0, 95),
      F("lumaPreserve", "Preserve Luma Shading (%)", 35, 0, 100)],
     [("Per Character Pop", dict()),
      ("Per Word", dict(fitMode=1, charWidth=210)),
      ("Per Line", dict(fitMode=2, gradientAngle=0)),
      ("Whole Title", dict(fitMode=3, gradientAngle=35)),
      ("Sunset Type", dict(colorA="#FF7A3D", colorB="#E8487A",
                           colorC="#2B1055")),
      ("Ocean Type", dict(colorA="#00E5FF", colorB="#1280C8",
                          colorC="#062A6B", gradientAngle=65)),
      ("Rainbow Stagger", dict(staggerHue=28, colorA="#FF3B30",
                               colorB="#FFC24D", colorC="#34C759")),
      ("Animated Flow", dict(animateOffset=0.25, fitMode=3)),
      ("Multiply Ink", dict(blendMode=1, colorizeAmount=85)),
      ("Screen Glow Type", dict(blendMode=2, colorizeAmount=90)),
      ("Vertical Fade", dict(gradientAngle=180, gradientScale=160)),
      ("Tight Gradient", dict(gradientScale=45, charWidth=48)),
      ("Subtle Tint", dict(colorizeAmount=45, lumaPreserve=80))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_src = fx_straight(sm_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cell_size = vec2(charWidth, lineHeight);
    int q_mode = int(floor(fitMode + 0.5));
    if (q_mode == 1) q_cell_size.x = charWidth * 3.4;
    else if (q_mode == 2) q_cell_size.x = max(aurea.region.z, 1.0);
    else if (q_mode == 3) q_cell_size = max(aurea.region.zw, vec2(1.0));
    vec2 q_cell = floor(q_px / max(q_cell_size, vec2(1.0)));
    vec2 q_local = fract(q_px / max(q_cell_size, vec2(1.0)));
    vec2 q_dir = fx_dir(gradientAngle);
    float q_t = dot(q_local - vec2(0.5), q_dir) + 0.5;
    q_t = q_t * gradientScale * 0.01
        + gradientOffset * 0.01
        + aurea.time.x * animateOffset;
    q_t = fract(q_t);
    vec3 q_grad = q_t < 0.5 ? mix(colorA.rgb, colorB.rgb, q_t * 2.0)
                            : mix(colorB.rgb, colorC.rgb, q_t * 2.0 - 1.0);
    float q_unit = q_mode == 2 ? q_cell.y : q_cell.x + q_cell.y * 7.0;
    if (abs(staggerHue) > 0.5) {
        vec3 q_hsv = fx_rgb2hsv(max(q_grad, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + staggerHue / 360.0 * q_unit);
        q_grad = fx_hsv2rgb(q_hsv);
    }
    float q_luma = fx_luma(q_src.rgb);
    vec3 q_shaded = q_grad * mix(1.0, 0.35 + q_luma * 1.3,
                                 lumaPreserve * 0.01);
    int q_bm = int(floor(blendMode + 0.5));
    float q_fx_mode = 0.0;
    if (q_bm == 1) q_fx_mode = 2.0;
    else if (q_bm == 2) q_fx_mode = 3.0;
    else if (q_bm == 3) q_fx_mode = 4.0;
    vec3 q_blended = fx_blend(q_src.rgb, q_shaded, q_fx_mode);
    if (q_bm == 4) {
        vec3 q_hsv2 = fx_rgb2hsv(max(q_grad, vec3(0.0)));
        vec3 q_src_hsv = fx_rgb2hsv(max(q_src.rgb, vec3(0.0)));
        q_blended = fx_hsv2rgb(vec3(q_hsv2.x, q_hsv2.y, q_src_hsv.z));
    }
    float q_gate = smoothstep(alphaThreshold * 0.01,
                              alphaThreshold * 0.01 + 0.08, q_src.a);
    vec3 q_col = mix(q_src.rgb, q_blended,
                     colorizeAmount * 0.01 * q_gate);
    return fx_out(vec4(q_col, q_src.a));
}
""", margin=0)

make("repeater", "Repeater", PE, PED, "Plugin Everything Generate",
     "Shape-layer style repeating for any layer type: live copies with "
     "offset, scale, rotation, opacity and hue per copy, in linear, radial "
     "or grid arrangements.",
     [I("copies", "Copies", 7, 1, 32),
      E("arrangeMode", "Arrange Mode", ["Linear", "Radial", "Grid"], 0),
      F("offsetX", "Offset X (px)", 46, -600, 600),
      F("offsetY", "Offset Y (px)", -28, -600, 600),
      F("scalePerCopy", "Scale Per Copy (%)", 92, 10, 200),
      A("rotationPerCopy", "Rotation Per Copy", 6),
      F("opacityFalloff", "Opacity Per Copy (%)", 88, 0, 100),
      F("huePerCopy", "Hue Per Copy (deg)", 14, -180, 180),
      P("anchor", "Anchor Point", [0.5, 0.5]),
      I("gridColumns", "Grid Columns", 4, 1, 12),
      F("gridSpacingX", "Grid Spacing X (px)", 150, -800, 800),
      F("gridSpacingY", "Grid Spacing Y (px)", 130, -800, 800),
      F("radialRadius", "Radial Radius (px)", 190, 0, 900),
      F("randomAmount", "Random Amount (%)", 0, 0, 100),
      F("animateOffset", "Animate Offset (%)", 0, -100, 100),
      B("frontToBack", "Front Copy On Top", True)],
     [("Echo Trail", dict()),
      ("Radial Burst", dict(arrangeMode=1, copies=12, radialRadius=230,
                            rotationPerCopy=30, huePerCopy=30)),
      ("Grid Wall", dict(arrangeMode=2, copies=16, gridColumns=4,
                         scalePerCopy=100, huePerCopy=0, opacityFalloff=100)),
      ("Shrinking Stack", dict(offsetX=0, offsetY=-38, scalePerCopy=82,
                               rotationPerCopy=0)),
      ("Spiral", dict(offsetX=30, offsetY=18, rotationPerCopy=22,
                      scalePerCopy=90, copies=14)),
      ("Rainbow Echo", dict(huePerCopy=36, copies=10, offsetX=58)),
      ("Ghost Copies", dict(opacityFalloff=62, copies=12, offsetX=34,
                            offsetY=0, rotationPerCopy=0)),
      ("Random Scatter", dict(randomAmount=70, copies=16, offsetX=70,
                              offsetY=40)),
      ("Animated March", dict(animateOffset=35, copies=9)),
      ("Back On Top", dict(frontToBack=False, copies=8)),
      ("Big Grid", dict(arrangeMode=2, copies=24, gridColumns=6,
                        gridSpacingX=110, gridSpacingY=100, huePerCopy=8)),
      ("Ring Of Copies", dict(arrangeMode=1, copies=8, radialRadius=300,
                              scalePerCopy=100, opacityFalloff=100)),
      ("Diagonal Cascade", dict(offsetX=64, offsetY=52, copies=9,
                                scalePerCopy=96))],
     r"""
vec4 sm_core(vec2 uv) {
    vec4 q_res = vec4(0.0);
    float q_anim = 1.0 + animateOffset * 0.01
                 * sin(aurea.time.x * 1.5707963);
    int q_mode = int(floor(arrangeMode + 0.5));
    for (int q_i = 31; q_i >= 0; --q_i) {
        if (q_i >= int(copies + 0.5)) continue;
        int q_idx = frontToBack > 0.5 ? q_i : (int(copies + 0.5) - 1 - q_i);
        float q_k = float(q_idx);
        vec2 q_off_px = vec2(0.0);
        float q_rot = rotationPerCopy * q_k;
        if (q_mode == 0) {
            q_off_px = vec2(offsetX, offsetY) * q_k * q_anim;
        } else if (q_mode == 1) {
            float q_ang = q_k / max(copies, 1.0) * 6.2831853;
            q_off_px = vec2(cos(q_ang), sin(q_ang)) * radialRadius * q_anim;
            q_rot = rotationPerCopy * q_k + q_ang;
        } else {
            float q_col = mod(q_k, max(gridColumns, 1.0));
            float q_row = floor(q_k / max(gridColumns, 1.0));
            q_off_px = vec2((q_col - (gridColumns - 1.0) * 0.5)
                            * gridSpacingX,
                            q_row * gridSpacingY) * q_anim;
        }
        if (randomAmount > 0.5) {
            vec2 q_rnd = fx_hash2(vec2(q_k * 3.7, seed)) - vec2(0.5);
            q_off_px += q_rnd * randomAmount * 2.4;
            q_rot += (fx_hash1(q_k + seed) - 0.5) * randomAmount * 0.01;
        }
        float q_scale = pow(max(scalePerCopy * 0.01, 0.02), q_k);
        vec2 q_rel = fx_px(uv) - fx_px(anchor) - q_off_px;
        q_rel = fx_rot(q_rel, -q_rot) / max(q_scale, 0.02);
        vec2 q_suv = anchor + fx_uv(q_rel);
        float q_inside = step(0.0, q_suv.x) * step(q_suv.x, 1.0)
                       * step(0.0, q_suv.y) * step(q_suv.y, 1.0);
        vec4 q_copy = fx_src(clamp(q_suv, vec2(0.0), vec2(1.0))) * q_inside;
        float q_op = pow(clamp(opacityFalloff * 0.01, 0.0, 1.0), q_k);
        if (abs(huePerCopy) > 0.5 && q_k > 0.5) {
            vec4 q_st = fx_straight(q_copy);
            vec3 q_hsv = fx_rgb2hsv(max(q_st.rgb, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + huePerCopy / 360.0 * q_k);
            q_copy = fx_out(vec4(fx_hsv2rgb(q_hsv), q_st.a));
        }
        q_copy *= q_op;
        q_res = q_copy + q_res * (1.0 - q_copy.a);
    }
    return q_res;
}
""", margin=640)

make("odometer", "Odometer", PE, PED, "Plugin Everything Text",
     "Count numbers in the most visually appealing way: rolling digit "
     "wheels with easing, decimals, separators, slant, glow and a styled "
     "counter background, driven by start and target values.",
     [F("startValue", "Start Value", 0, -9999999, 9999999),
      F("targetValue", "Target Value", 12840, -9999999, 9999999),
      I("digits", "Digits", 5, 1, 9),
      I("decimals", "Decimal Places", 0, 0, 4),
      F("countSpeed", "Count Speed (cycles/sec)", 0.22, 0, 4),
      F("manualProgress", "Manual Progress (%)", 0, 0, 100),
      E("easing", "Easing", ["Ease Out", "Linear", "Ease In Out",
                             "Bounce End"], 0),
      B("loopCount", "Loop Count", True),
      F("digitWidth", "Digit Width (px)", 74, 16, 320),
      F("digitHeight", "Digit Height (px)", 118, 24, 480),
      C("digitColor", "Digit Color", "#FFFFFF"),
      C("bgColor", "Background Color", "#101820"),
      F("bgOpacity", "Background Opacity (%)", 88, 0, 100),
      F("segmentThickness", "Segment Thickness (%)", 20, 4, 45),
      F("slant", "Slant (%)", 6, -60, 60),
      F("digitGlow", "Digit Glow (%)", 35, 0, 100),
      B("showSeparator", "Thousands Separator", True),
      P("center", "Counter Center", [0.5, 0.5])],
     [("Count Up", dict()),
      ("Big Score", dict(targetValue=99999, digits=5, digitWidth=96,
                         digitHeight=150, digitColor="#FFC24D")),
      ("Percentage", dict(targetValue=100, digits=3, digitColor="#34C759")),
      ("Price Counter", dict(targetValue=2499, digits=4, decimals=2,
                             digitColor="#7AD0FF")),
      ("Countdown", dict(startValue=10000, targetValue=0, digits=5)),
      ("Manual Scrub", dict(countSpeed=0, manualProgress=62)),
      ("Bounce End", dict(easing=3, targetValue=50000)),
      ("Neon Counter", dict(digitColor="#00FFC8", digitGlow=90,
                            bgColor="#04140F")),
      ("Retro Amber", dict(digitColor="#FF9A1B", bgColor="#1A0E02",
                           segmentThickness=26, slant=0)),
      ("Minimal No BG", dict(bgOpacity=0, digitGlow=0, slant=0)),
      ("Seven Digits", dict(digits=7, targetValue=1234567, digitWidth=58)),
      ("Slow Ticker", dict(countSpeed=0.06, targetValue=86400)),
      ("Negative Drop", dict(startValue=500, targetValue=-2500, digits=4,
                             digitColor="#FF5DA2"))],
     r"""
float od_seg(vec2 q_p, vec2 q_a, vec2 q_b, float q_thick) {
    vec2 q_pa = q_p - q_a;
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 0.001), 0.0, 1.0);
    float q_d = length(q_pa - q_ba * q_h);
    return 1.0 - smoothstep(q_thick, q_thick + 0.035, q_d);
}
float od_digit(vec2 q_p, int q_digit, float q_thick) {
    // q_p in digit cell space, x 0..1, y 0..1 (top to bottom)
    float q_a = 0.0;
    bool q_top = q_digit != 1 && q_digit != 4;
    bool q_ul = q_digit == 0 || q_digit == 4 || q_digit == 5
             || q_digit == 6 || q_digit == 8 || q_digit == 9;
    bool q_ur = q_digit != 5 && q_digit != 6;
    bool q_mid = q_digit != 0 && q_digit != 1 && q_digit != 7;
    bool q_ll = q_digit == 0 || q_digit == 2 || q_digit == 6 || q_digit == 8;
    bool q_lr = q_digit != 2;
    bool q_bot = q_digit != 1 && q_digit != 4 && q_digit != 7;
    if (q_top) q_a = max(q_a, od_seg(q_p, vec2(0.14, 0.05), vec2(0.86, 0.05), q_thick));
    if (q_ul) q_a = max(q_a, od_seg(q_p, vec2(0.08, 0.10), vec2(0.08, 0.44), q_thick));
    if (q_ur) q_a = max(q_a, od_seg(q_p, vec2(0.92, 0.10), vec2(0.92, 0.44), q_thick));
    if (q_mid) q_a = max(q_a, od_seg(q_p, vec2(0.14, 0.5), vec2(0.86, 0.5), q_thick));
    if (q_ll) q_a = max(q_a, od_seg(q_p, vec2(0.08, 0.56), vec2(0.08, 0.90), q_thick));
    if (q_lr) q_a = max(q_a, od_seg(q_p, vec2(0.92, 0.56), vec2(0.92, 0.90), q_thick));
    if (q_bot) q_a = max(q_a, od_seg(q_p, vec2(0.14, 0.95), vec2(0.86, 0.95), q_thick));
    return q_a;
}
vec4 sm_core(vec2 uv) {
    float q_prog = manualProgress * 0.01;
    if (countSpeed > 0.001) {
        float q_cycle = aurea.time.x * countSpeed;
        q_prog = loopCount > 0.5 ? fract(q_cycle) : clamp(q_cycle, 0.0, 1.0);
    }
    int q_ease = int(floor(easing + 0.5));
    float q_e = q_prog;
    if (q_ease == 0) q_e = 1.0 - pow(1.0 - q_prog, 3.0);
    else if (q_ease == 2) q_e = q_prog * q_prog * (3.0 - 2.0 * q_prog);
    else if (q_ease == 3) q_e = 1.0 - pow(1.0 - q_prog, 2.0)
                               + sin(q_prog * 18.0) * (1.0 - q_prog) * 0.04;
    float q_value = mix(startValue, targetValue, clamp(q_e, 0.0, 1.0));
    float q_scale10 = pow(10.0, decimals);
    float q_scaled = abs(q_value) * q_scale10;
    vec2 q_px = fx_px(uv);
    vec2 q_c = fx_px(center);
    float q_total_w = digitWidth * digits
                    + (decimals > 0 ? digitWidth * 0.45 : 0.0)
                    + (showSeparator > 0.5 ? digitWidth * 0.35 : 0.0);
    vec2 q_rel = q_px - q_c;
    q_rel.x -= q_rel.y * slant * 0.01 * 0.35;
    vec2 q_box = vec2(q_total_w * 0.5 + 26.0, digitHeight * 0.5 + 22.0);
    vec2 q_qb = abs(q_rel) - q_box;
    float q_box_d = length(max(q_qb, vec2(0.0)))
                  + min(max(q_qb.x, q_qb.y), 0.0);
    float q_bg_a = (1.0 - smoothstep(-2.0, 2.0, q_box_d)) * bgOpacity * 0.01;
    vec4 q_res = vec4(bgColor.rgb * q_bg_a, q_bg_a);
    float q_thick = segmentThickness * 0.01 * 0.5;
    float q_x0 = -q_total_w * 0.5;
    float q_cursor = q_x0;
    float q_digit_a = 0.0;
    float q_glow_a = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        if (q_i >= int(digits + 0.5)) break;
        int q_place = int(digits + 0.5) - 1 - q_i;
        float q_pow = pow(10.0, float(q_place));
        float q_digit_f = mod(q_scaled / q_pow, 10.0);
        int q_digit = int(floor(q_digit_f));
        float q_roll = fract(q_digit_f);
        // Only the least significant wheels roll visibly.
        float q_roll_amt = q_place < 2 ? q_roll : 0.0;
        vec2 q_cell = vec2((q_rel.x - q_cursor) / digitWidth,
                           q_rel.y / digitHeight + 0.5);
        if (q_cell.x > -0.25 && q_cell.x < 1.25
            && q_cell.y > -0.3 && q_cell.y < 1.3) {
            vec2 q_p = vec2(q_cell.x, q_cell.y + q_roll_amt);
            float q_a1 = od_digit(q_p, q_digit, q_thick);
            int q_next = q_digit >= 9 ? 0 : q_digit + 1;
            float q_a2 = od_digit(vec2(q_cell.x, q_cell.y + q_roll_amt - 1.0),
                                  q_next, q_thick);
            float q_clip = smoothstep(-0.06, 0.02, q_cell.y)
                         * (1.0 - smoothstep(0.98, 1.06, q_cell.y));
            q_digit_a = max(q_digit_a, max(q_a1, q_a2) * q_clip);
            q_glow_a = max(q_glow_a, od_digit(q_p, q_digit, q_thick * 2.6)
                                     * q_clip);
        }
        q_cursor += digitWidth;
        if (showSeparator > 0.5 && q_place == 3 && decimals < 0.5) {
            vec2 q_sep = vec2(q_rel.x - q_cursor - digitWidth * 0.12,
                              q_rel.y - digitHeight * 0.42);
            q_digit_a = max(q_digit_a,
                1.0 - smoothstep(digitWidth * 0.07, digitWidth * 0.07 + 2.0,
                                 length(q_sep)));
            q_cursor += digitWidth * 0.35;
        }
        if (decimals > 0 && q_place == int(decimals + 0.5)) {
            vec2 q_dot = vec2(q_rel.x - q_cursor - digitWidth * 0.14,
                              q_rel.y - digitHeight * 0.44);
            q_digit_a = max(q_digit_a,
                1.0 - smoothstep(digitWidth * 0.08, digitWidth * 0.08 + 2.0,
                                 length(q_dot)));
            q_cursor += digitWidth * 0.45;
        }
    }
    if (q_value < 0.0) {
        vec2 q_minus = vec2(q_rel.x - q_x0 + digitWidth * 0.55, q_rel.y);
        float q_m = (1.0 - smoothstep(3.0, 5.0, abs(q_minus.y)))
                  * (1.0 - smoothstep(digitWidth * 0.28, digitWidth * 0.34,
                                      abs(q_minus.x)));
        q_digit_a = max(q_digit_a, q_m);
    }
    float q_glow = q_glow_a * digitGlow * 0.01 * 0.55;
    q_res = vec4(digitColor.rgb * q_glow + q_res.rgb * (1.0 - q_glow),
                 q_glow + q_res.a * (1.0 - q_glow));
    q_res = vec4(digitColor.rgb * q_digit_a + q_res.rgb * (1.0 - q_digit_a),
                 q_digit_a + q_res.a * (1.0 - q_digit_a));
    return q_res;
}
""", margin=128)


def write_plugins():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        n = len(p["passes"])
        for i, (scale, body) in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if scale != 1.0:
                entry["scale"] = scale
            if i > 0:
                entry["inputs"] = {targets[i - 1]: targets[i - 1]}
            if i < n - 1:
                entry["target"] = targets[i]
            passes.append(entry)
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/small_missing_a.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + OWN_COMMON.rstrip() + "\n"
                    + body.strip() + "\n" + OWN_FINISH.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, margin {p['margin']}")


if __name__ == "__main__":
    write_plugins()
    print(f"total {len(PLUGINS)} plugins -> {OUT}")
