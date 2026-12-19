#!/usr/bin/env python3
"""Other_B part A quality rebuild: Lockdown, Neat Video Pro, Newton,
Superluminal Stardust. Research: docs/research/other_b_a.md.

Usability rules (user feedback 2026-12-19): main/original controls first in
the original's order, promo-like defaults with zero tweaking, sensible ranges
(slider middle = useful), generic finishing last (common pro section appended
by plug()). Core algorithms rewritten from scratch; no original code/presets.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from other_b_common import (  # noqa: E402
    F, I, B, E, C, P, A, BLEND_OPTS, QUALITY_OPTS, EDGE_OPTS, preset, plug)

# ===========================================================================
# Lockdown - animated triangulated mesh warp (pseudo-track field)
# ===========================================================================
LOCKDOWN_GLSL = r"""
// Pseudo-track surface field: spatially coherent fbm drift shaped per
// surface type, so mesh vertices move like tracked cloth/skin/page points.
vec2 ld_surface(vec2 q_p, float q_t, out float q_z) {
    int q_type = int(floor(surfaceType + 0.5));
    float q_freq = 2.3; vec2 q_aniso = vec2(1.0, 0.72); float q_amp = 1.0;
    if (q_type == 1) { q_freq = 1.35; q_aniso = vec2(1.0, 1.15); q_amp = 0.72; }
    if (q_type == 2) { q_freq = 1.15; q_aniso = vec2(0.55, 1.5); q_amp = 0.85; }
    if (q_type == 3) { q_freq = 1.7; q_aniso = vec2(0.8, 1.25); q_amp = 1.3; }
    if (q_type == 4) { q_freq = 0.65; q_aniso = vec2(1.0, 1.0); q_amp = 0.5; }
    if (q_type == 5) { q_freq = 2.9; q_aniso = vec2(1.2, 0.9); q_amp = 1.1; }
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_a = vec2(q_p.x * q_aspect, q_p.y) * q_freq * q_aniso;
    float q_seed = seed * 0.173;
    // Periodic loop support: orbit the noise domain when loopDuration > 0.
    vec2 q_orb = vec2(0.0);
    float q_tt = q_t;
    if (loopDuration > 0.1) {
        float q_ph = q_t / loopDuration * 6.2831853;
        q_orb = vec2(cos(q_ph), sin(q_ph)) * 0.85;
        q_tt = 0.0;
    }
    float q_nx = fx_fbm(q_a + vec2(q_tt * 0.31, q_tt * 0.13) + q_orb
                        + vec2(q_seed, 3.7), 2);
    float q_ny = fx_fbm(q_a * 1.13 + vec2(-q_tt * 0.17, q_tt * 0.27) - q_orb
                        + vec2(9.2, q_seed), 2);
    q_z = fx_fbm(q_a * 0.62 + vec2(q_tt * 0.11, -q_tt * 0.09) + q_orb
                 + vec2(4.4, q_seed), 2);
    vec2 q_d = vec2(q_nx - 0.5, q_ny - 0.5) * 2.0;
    // Travelling wave for flag / page curl / face bulge shaping.
    if (q_type == 3) {
        float q_w = sin(q_p.x * 9.0 - q_t * 4.2 + q_p.y * 2.0);
        q_d += vec2(0.12 * q_w, 0.55 * q_w) * (0.25 + q_p.x);
        q_z += 0.16 * q_w * q_p.x;
    } else if (q_type == 2) {
        float q_curl = sin((q_p.x - 0.5) * 3.4 + sin(q_t * 0.8) * 0.7);
        q_d += vec2(q_curl * 0.35, q_curl * q_curl * 0.22);
        q_z += 0.22 * (1.0 - abs(q_p.x - 0.5) * 2.0);
    } else if (q_type == 1) {
        vec2 q_c = q_p - vec2(0.5, 0.46);
        float q_bulge = exp(-dot(q_c, q_c) * 5.5) * (0.75 + 0.25 * sin(q_t * 1.6));
        q_d += q_c * q_bulge * 0.9;
        q_z += q_bulge * 0.35;
    } else if (q_type == 4) {
        float q_tilt = sin(q_t * 0.55);
        q_d += vec2((q_p.y - 0.5) * q_tilt * 0.55,
                    (q_p.x - 0.5) * cos(q_t * 0.42) * 0.4);
        q_z += (q_p.x - 0.5) * q_tilt * 0.3;
    }
    // Whole-surface drift + slight rotation, like a tracked object moving.
    vec2 q_drift = vec2(sin(q_t * 0.62 + q_seed), cos(q_t * 0.47)) * 0.16;
    float q_rot = sin(q_t * 0.38) * 0.10;
    q_d += q_drift + fx_rot(q_p - vec2(0.5), q_rot) - (q_p - vec2(0.5));
    // Edge pinning: tracked mesh borders move less than the middle.
    vec2 q_edge = smoothstep(vec2(0.0), vec2(0.30), q_p)
                * smoothstep(vec2(1.0), vec2(0.70), q_p);
    float q_mask = mix(1.0, q_edge.x * q_edge.y, edgePinning * 0.01);
    float q_scale = surfaceMotion * 0.01 * 0.085 * q_amp * q_mask;
    return q_d * q_scale;
}
// Triangulated mesh displacement: barycentric interpolation inside the
// triangle containing q_p, blended toward the smooth field by meshSmoothing.
vec2 ld_mesh(vec2 q_p, float q_t, out float q_z, out vec3 q_bary,
             out vec2 q_cell) {
    vec2 q_grid = vec2(meshCols, meshRows);
    vec2 q_g = clamp(q_p, vec2(0.0), vec2(0.9999)) * q_grid;
    vec2 q_id = floor(q_g);
    vec2 q_f = q_g - q_id;
    q_cell = q_id;
    vec2 q_v00 = q_id / q_grid;
    vec2 q_v10 = (q_id + vec2(1.0, 0.0)) / q_grid;
    vec2 q_v01 = (q_id + vec2(0.0, 1.0)) / q_grid;
    vec2 q_v11 = (q_id + vec2(1.0, 1.0)) / q_grid;
    float q_z00; float q_z10; float q_z01; float q_z11;
    vec2 q_d00 = ld_surface(q_v00, q_t, q_z00);
    vec2 q_d10 = ld_surface(q_v10, q_t, q_z10);
    vec2 q_d01 = ld_surface(q_v01, q_t, q_z01);
    vec2 q_d11 = ld_surface(q_v11, q_t, q_z11);
    vec2 q_disp; float q_zz;
    if (q_f.x + q_f.y < 1.0) {
        q_bary = vec3(1.0 - q_f.x - q_f.y, q_f.x, q_f.y);
        q_disp = q_d00 * q_bary.x + q_d10 * q_bary.y + q_d01 * q_bary.z;
        q_zz = q_z00 * q_bary.x + q_z10 * q_bary.y + q_z01 * q_bary.z;
    } else {
        q_bary = vec3(q_f.x + q_f.y - 1.0, 1.0 - q_f.y, 1.0 - q_f.x);
        q_disp = q_d11 * q_bary.x + q_d01 * q_bary.y + q_d10 * q_bary.z;
        q_zz = q_z11 * q_bary.x + q_z01 * q_bary.y + q_z10 * q_bary.z;
    }
    float q_smooth = meshSmoothing * 0.01;
    if (q_smooth > 0.01) {
        float q_zs;
        vec2 q_ds = ld_surface(q_p, q_t, q_zs);
        q_disp = mix(q_disp, q_ds, q_smooth);
        q_zz = mix(q_zz, q_zs, q_smooth);
    }
    q_z = q_zz;
    return q_disp * (warpAmount * 0.01);
}
// Planar corner-pin: Newton solve of the bilinear patch through 4 corners.
vec2 ld_planar(vec2 q_p) {
    vec2 q_uv = clamp(q_p, vec2(0.0), vec2(1.0));
    for (int q_i = 0; q_i < 5; ++q_i) {
        vec2 q_top = mix(cornerTL, cornerTR, q_uv.x);
        vec2 q_bot = mix(cornerBL, cornerBR, q_uv.x);
        vec2 q_pos = mix(q_top, q_bot, q_uv.y);
        vec2 q_du = mix(cornerTR - cornerTL, cornerBR - cornerBL, q_uv.y);
        vec2 q_dv = q_bot - q_top;
        vec2 q_err = q_p - q_pos;
        float q_det = q_du.x * q_dv.y - q_du.y * q_dv.x;
        if (abs(q_det) < 1e-6) break;
        q_uv += vec2(q_err.x * q_dv.y - q_err.y * q_dv.x,
                     q_du.x * q_err.y - q_du.y * q_err.x) / q_det;
        q_uv = clamp(q_uv, vec2(-0.5), vec2(1.5));
    }
    return q_uv;
}
vec4 ld_graphic(vec2 q_s, float q_z, vec3 q_bary, float q_t) {
    int q_view = int(floor(viewMode + 0.5));
    vec2 q_c = (q_s - vec2(0.5)) / max(graphicScale * 0.01, 0.05);
    q_c = fx_rot(q_c, -graphicRotation) + vec2(0.5);
    vec4 q_layer = fx_src(ob_edge_uv(q_c, edgeMode));
    float q_check = mod(floor(q_s.x * checkerSize)
                        + floor(q_s.y * checkerSize), 2.0);
    vec3 q_check_col = mix(fx_lin(checkerColorA.rgb),
                           fx_lin(checkerColorB.rgb), q_check);
    vec4 q_col;
    if (q_view == 2) {
        q_col = vec4(q_check_col, 1.0);
    } else if (q_view == 5) {
        float q_depth = clamp(q_z * depthAmount * 0.01 + 0.5, 0.0, 1.0);
        q_col = vec4(mix(vec3(0.02, 0.05, 0.16), vec3(0.95, 0.75, 0.35),
                         q_depth), 1.0);
        q_col.rgb = mix(q_col.rgb, fx_straight(q_layer).rgb, 0.25);
    } else {
        q_col = fx_straight(q_layer);
        if (q_view == 3) q_col.rgb = mix(q_col.rgb, q_check_col, 0.35);
    }
    // Fold shading + depth relight from the mesh height gradient.
    vec3 q_n = normalize(vec3(-dFdx(q_z) * depthAmount * 0.55,
                              -dFdy(q_z) * depthAmount * 0.55, 1.0));
    vec2 q_ld = fx_dir(lightAngle);
    vec3 q_light = normalize(vec3(q_ld * 0.85, 0.75));
    float q_diff = clamp(dot(q_n, q_light), 0.0, 1.0);
    float q_shade = mix(1.0, 0.35 + 0.95 * q_diff, depthRelight * 0.01);
    float q_fold = 0.72 + 0.28 * min(min(q_bary.x, q_bary.y), q_bary.z) * 3.0;
    q_shade *= mix(1.0, clamp(q_fold, 0.55, 1.05), foldShading * 0.01);
    q_col.rgb *= q_shade;
    // Occlusion fade where the surface folds away from camera.
    float q_facing = clamp(q_n.z, 0.0, 1.0);
    q_col.a *= mix(1.0, smoothstep(0.15, 0.75, q_facing),
                   occlusionFade * 0.01);
    return q_col;
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x * motionSpeed + timeOffset;
    int q_view = int(floor(viewMode + 0.5));
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_acc = vec4(0.0);
    int q_samples = 1;
    if (motionBlur > 1.0 && q_view != 1) {
        q_samples = 1 + int(floor(quality + 0.5)) * 1;
        if (q_samples > 4) q_samples = 4;
        if (motionBlur > 55.0 && q_samples < 3) q_samples = 3;
    }
    float q_shutter = motionBlur * 0.01 * 0.045;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_samples) break;
        float q_frac = q_samples > 1
            ? float(q_i) / float(q_samples - 1) - 0.5 : 0.0;
        float q_tt = q_t + q_frac * q_shutter * 24.0;
        vec2 q_s; float q_z; vec3 q_bary; vec2 q_cell;
        if (q_view == 4) {
            q_s = ld_planar(uv);
            vec2 q_d = ld_mesh(q_s, q_tt, q_z, q_bary, q_cell);
            q_s -= q_d * 0.35;
        } else if (q_view == 1) {
            // Stabilized precomp: inverse warp holds the surface still.
            vec2 q_d = ld_mesh(uv, q_tt, q_z, q_bary, q_cell);
            q_s = uv + q_d * (stabilizeAmount * 0.01);
            q_s = uv + ld_mesh(q_s, q_tt, q_z, q_bary, q_cell)
                * (stabilizeAmount * 0.01);
        } else {
            // Forward warp via fixed-point inverse mapping.
            q_s = uv;
            for (int q_k = 0; q_k < 2; ++q_k) {
                vec2 q_d = ld_mesh(q_s, q_tt, q_z, q_bary, q_cell);
                q_s = uv - q_d;
            }
            ld_mesh(q_s, q_tt, q_z, q_bary, q_cell);
        }
        // Track-point jitter (imperfect tracks) in the mesh views.
        if (trackingJitter > 0.5) {
            vec2 q_j = fx_hash2(q_cell + vec2(seed, floor(q_tt * 24.0))) - 0.5;
            q_s += q_j * trackingJitter * 0.01 * 0.006;
        }
        q_acc += ld_graphic(q_s, q_z, q_bary, q_tt);
    }
    vec4 q_warped = q_acc / float(q_samples);
    // Mesh wireframe + track point overlay.
    if (q_view == 3 || showMeshOverlay > 0.5) {
        vec2 q_grid = vec2(meshCols, meshRows);
        vec2 q_g = clamp(uv, vec2(0.0), vec2(0.9999)) * q_grid;
        vec2 q_f = fract(q_g);
        vec2 q_cell_px = aurea.region.zw / q_grid;
        float q_edge_d = min(min(q_f.x, 1.0 - q_f.x) * q_cell_px.x,
                             min(q_f.y, 1.0 - q_f.y) * q_cell_px.y);
        float q_diag = abs(q_f.x + q_f.y - 1.0)
                     * min(q_cell_px.x, q_cell_px.y) * 0.7071;
        float q_line = 1.0 - smoothstep(meshLineWidth * 0.5,
                                        meshLineWidth * 0.5 + 1.2,
                                        min(q_edge_d, q_diag));
        vec2 q_vtx = (floor(q_g + 0.5) / q_grid - uv) * aurea.region.zw;
        float q_pt = 1.0 - smoothstep(pointSize * 0.5, pointSize * 0.5 + 1.2,
                                      length(q_vtx));
        vec3 q_mc = fx_lin(meshColor.rgb);
        float q_ov = q_view == 3 ? 0.9 : 0.55;
        q_warped.rgb = mix(q_warped.rgb, q_mc, q_line * q_ov);
        q_warped.rgb = mix(q_warped.rgb, vec3(1.0, 0.85, 0.25),
                           q_pt * q_ov);
        q_warped.a = max(q_warped.a, max(q_line, q_pt) * q_ov);
    }
    float q_op = graphicOpacity * 0.01;
    vec3 q_blended = fx_blend(q_orig.rgb, q_warped.rgb,
                              ob_blend_mode(graphicBlend));
    vec3 q_rgb = mix(q_orig.rgb, q_blended, q_op * q_warped.a);
    float q_a = mix(q_orig.a, max(q_orig.a, q_warped.a), q_op);
    if (q_view == 2 || q_view == 5) { q_rgb = q_warped.rgb; q_a = 1.0; }
    return vec4(q_rgb * q_a, q_a);
}
"""

LOCKDOWN = plug(
    "lockdown", "Lockdown", "chris-vranos", "Chris Vranos",
    "Chris Vranos Track",
    "Warping-surface mesh warp approximation: an animated triangulated "
    "tracked mesh deforms the graphic like cloth, skin or a page, with "
    "stabilized, checkerboard UV, mesh, planar corner-pin and depth views. "
    "No real tracking is performed.",
    [
        E("viewMode", "View / Workflow Step",
          ["Warped Graphic (Lockdown)", "Stabilized Precomp",
           "Checkerboard UV", "Mesh + Track Points", "Planar Corner Pin",
           "Depth Mesh + Relight"], 0),
        F("warpAmount", "Warp Amount (%)", 100, 0, 200),
        F("surfaceMotion", "Surface Motion (%)", 72, 0, 200),
        F("motionSpeed", "Track Motion Speed (x)", 1.0, 0, 4),
        E("surfaceType", "Surface Type",
          ["Cloth / Shirt", "Face / Skin", "Book Page", "Flag / Banner",
           "Screen / Planar", "Custom Folds"], 0),
        I("meshCols", "Mesh Columns (points)", 9, 2, 24),
        I("meshRows", "Mesh Rows (points)", 7, 2, 18),
        F("meshSmoothing", "Mesh Smoothing (%)", 22, 0, 100),
        F("edgePinning", "Edge Pinning (%)", 38, 0, 100),
        F("depthAmount", "Depth Estimator (%)", 55, 0, 200),
        F("depthRelight", "Relight Mesh (%)", 45, 0, 100),
        A("lightAngle", "Relight Direction", 35),
        F("foldShading", "Fold Shading (%)", 42, 0, 100),
        F("occlusionFade", "Occlusion Fade (%)", 30, 0, 100),
        F("motionBlur", "Motion Blur Shutter (%)", 38, 0, 100),
        F("stabilizeAmount", "Stabilize Amount (%)", 100, 0, 150),
        F("checkerSize", "Checkerboard Squares", 12, 2, 40),
        C("checkerColorA", "Checker Colour A", "#F2F2F2"),
        C("checkerColorB", "Checker Colour B", "#232323"),
        B("showMeshOverlay", "Show Mesh Overlay", False),
        F("meshLineWidth", "Mesh Line Width (px)", 1.6, 0.5, 8),
        C("meshColor", "Mesh Colour", "#37E0C8"),
        F("pointSize", "Track Point Size (px)", 7, 2, 24),
        F("trackingJitter", "Track Jitter (%)", 0, 0, 100),
        P("cornerTL", "Planar Corner: Top Left", [0.10, 0.14]),
        P("cornerTR", "Planar Corner: Top Right", [0.92, 0.07]),
        P("cornerBR", "Planar Corner: Bottom Right", [0.88, 0.90]),
        P("cornerBL", "Planar Corner: Bottom Left", [0.07, 0.94]),
        F("graphicOpacity", "Graphic Opacity (%)", 100, 0, 100),
        E("graphicBlend", "Graphic Blend Mode", BLEND_OPTS, 0),
        F("graphicScale", "Graphic Scale (%)", 100, 20, 300),
        A("graphicRotation", "Graphic Rotation", 0),
        F("timeOffset", "Track Time Offset (s)", 0, -30, 30),
        F("loopDuration", "Loop Duration (s, 0=off)", 0, 0, 30),
        I("seed", "Track Seed", 7, 0, 999),
        E("edgeMode", "Edge Behaviour", EDGE_OPTS, 1),
        E("quality", "Quality", QUALITY_OPTS, 2),
    ],
    [
        preset("Default"),
        preset("T-Shirt Graphic", surfaceType=0, surfaceMotion=88,
               meshCols=11, meshRows=9, foldShading=55, depthRelight=50),
        preset("Face Paint Lock", surfaceType=1, surfaceMotion=52,
               meshCols=13, meshRows=11, meshSmoothing=45, edgePinning=55,
               foldShading=30),
        preset("Book Page Curl", surfaceType=2, surfaceMotion=80,
               meshCols=12, meshRows=6, depthAmount=85, depthRelight=60),
        preset("Flag Wave", surfaceType=3, surfaceMotion=110,
               motionSpeed=1.5, meshCols=14, meshRows=7, edgePinning=70,
               motionBlur=55),
        preset("Stabilized Cleanup", viewMode=1, surfaceMotion=65,
               stabilizeAmount=100, meshCols=12, meshRows=9),
        preset("Checkerboard UV Check", viewMode=2, surfaceMotion=80,
               checkerSize=16, showMeshOverlay=True),
        preset("Mesh Track View", viewMode=3, meshCols=12, meshRows=9,
               pointSize=9, meshLineWidth=2.0, surfaceMotion=70),
        preset("Planar Screen Replace", viewMode=4, surfaceType=4,
               surfaceMotion=34, graphicScale=96),
        preset("Depth Relight", viewMode=5, depthAmount=120,
               depthRelight=80, lightAngle=-40, surfaceMotion=75),
        preset("Gentle Breathing Cloth", surfaceMotion=34, motionSpeed=0.55,
               meshSmoothing=60, foldShading=25, motionBlur=20),
        preset("Storm Fabric", surfaceType=3, surfaceMotion=150,
               motionSpeed=2.1, warpAmount=125, motionBlur=70,
               occlusionFade=55, seed=21),
        preset("Looped Logo Lock", surfaceMotion=62, loopDuration=6,
               meshCols=10, meshRows=8, graphicScale=88, foldShading=48),
        preset("Handheld Rough Track", surfaceMotion=95, trackingJitter=45,
               meshCols=8, meshRows=6, meshSmoothing=8, motionBlur=60,
               seed=33),
    ],
    [(1.0, LOCKDOWN_GLSL)],
    margin=160,
)

# ===========================================================================
# Neat Video Pro - profile-driven multi-scale + temporal denoise
# ===========================================================================
NEAT_PASS1 = r"""
// Pass 1: spatial filtration. Noise profile sigma per Y/Cr/Cb estimated from
// the sample area, multi-scale band decomposition, per-band per-channel
// soft-threshold shrinkage (wavelet-style), edge/adaptive protection.
vec3 nv_to_ycc(vec3 q_rgb) {
    float q_y = dot(q_rgb, vec3(0.299, 0.587, 0.114));
    return vec3(q_y, (q_rgb.r - q_y) * 0.713, (q_rgb.b - q_y) * 0.564);
}
vec3 nv_from_ycc(vec3 q_c) {
    float q_r = q_c.x + q_c.y / 0.713;
    float q_b = q_c.x + q_c.z / 0.564;
    float q_g = (q_c.x - 0.299 * q_r - 0.114 * q_b) / 0.587;
    return vec3(q_r, q_g, q_b);
}
vec3 nv_profile_sigma() {
    // Sample the profile area: variance of Y/Cr/Cb in a flat region is the
    // noise profile. 12 taps on a jittered grid inside the sample box.
    vec2 q_half = fx_uv(vec2(profileSize * 0.5));
    vec3 q_mean = vec3(0.0); vec3 q_sq = vec3(0.0);
    for (int q_i = 0; q_i < 12; ++q_i) {
        vec2 q_g = vec2(mod(float(q_i), 4.0) / 3.0 - 0.5,
                        floor(float(q_i) / 4.0) / 2.0 - 0.5);
        vec2 q_j = (fx_hash2(vec2(float(q_i), seed)) - 0.5) * 0.18;
        vec2 q_uv = clamp(profilePoint + (q_g + q_j) * 2.0 * q_half,
                          vec2(0.002), vec2(0.998));
        vec3 q_c = nv_to_ycc(fx_srgb(fx_straight(fx_src(q_uv)).rgb));
        q_mean += q_c; q_sq += q_c * q_c;
    }
    q_mean /= 12.0; q_sq /= 12.0;
    vec3 q_var = max(q_sq - q_mean * q_mean, vec3(0.0));
    vec3 q_auto = sqrt(q_var);
    // Manual / preset profile levels (Noise Level slider, middle = typical).
    int q_mode = int(floor(profileMode + 0.5));
    float q_base = noiseLevel * 0.01;
    vec3 q_manual = vec3(0.16, 0.11, 0.11) * q_base;
    if (q_mode == 2) q_manual *= 0.45;              // Low ISO
    if (q_mode == 3) q_manual *= 1.9;               // High ISO
    if (q_mode == 4) q_manual *= vec3(1.5, 0.55, 0.55);  // Film grain
    if (q_mode == 5) q_manual *= vec3(1.15, 1.5, 1.5);   // Webcam
    float q_blend = q_mode == 0 ? profileBlend * 0.01
                  : (q_mode == 1 ? 0.0 : 0.35);
    vec3 q_sigma = mix(q_manual, clamp(q_auto, vec3(0.004), vec3(0.18)),
                       q_blend);
    return q_sigma * (denoiseAmount * 0.01);
}
float nv_shrink(float q_band, float q_thr, float q_strength) {
    float q_soft = sign(q_band) * max(abs(q_band) - q_thr, 0.0);
    return mix(q_band, q_soft, clamp(q_strength, 0.0, 1.0));
}
vec3 nv_shrink3(vec3 q_band, vec3 q_thr, vec3 q_strength) {
    return vec3(nv_shrink(q_band.x, q_thr.x, q_strength.x),
                nv_shrink(q_band.y, q_thr.y, q_strength.y),
                nv_shrink(q_band.z, q_thr.z, q_strength.z));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_center = nv_to_ycc(fx_srgb(fx_straight(q_src).rgb));
    vec3 q_sigma = nv_profile_sigma();
    int q_taps = ob_taps(quality);
    float q_r = 1.6 + spatialAmount * 0.045;
    float q_cr = q_r * chromaRadiusScale * 0.01;
    // Multi-scale decomposition (blur levels). Chroma blurred wider: the
    // Y bands come from the luma-radius blurs, Cr/Cb from the wider ones.
    vec3 q_l1 = nv_to_ycc(fx_srgb(fx_straight(
        fx_blur_src(uv, q_r, q_taps * 3 / 8)).rgb));
    vec3 q_l2 = nv_to_ycc(fx_srgb(fx_straight(
        fx_blur_src(uv, q_r * 2.6, q_taps / 8)).rgb));
    vec3 q_l3 = nv_to_ycc(fx_srgb(fx_straight(
        fx_blur_src(uv, q_r * 6.0, q_taps / 8)).rgb));
    vec3 q_c1 = nv_to_ycc(fx_srgb(fx_straight(
        fx_blur_src(uv, q_cr, q_taps / 8)).rgb));
    q_l1.yz = q_c1.yz;
    vec3 q_high = q_center - q_l1;
    vec3 q_mid = q_l1 - q_l2;
    vec3 q_low = q_l2 - q_l3;
    vec3 q_base = q_l3;
    // Edge / adaptive protection: strong coherent detail raises the bar for
    // removal, flat areas get full filtration (adaptive filtration).
    float q_edge = clamp(abs(q_mid.x) * 6.0 + abs(q_low.x) * 4.0, 0.0, 1.0);
    float q_protect = 1.0 / (1.0 + detailPreserve * 0.01 * q_edge * 5.0);
    float q_adapt = mix(1.0, 0.45 + 0.55 * (1.0 - q_edge),
                        adaptiveAmount * 0.01);
    // Shadow / highlight weighting: noise hides in shadows, protect highlights.
    float q_lum_w = mix(shadowAmount, highlightAmount,
                        smoothstep(0.12, 0.75, q_center.x)) * 0.01;
    vec3 q_chan = vec3(yAmount, crAmount, cbAmount) * 0.01
                * (spatialAmount * 0.01) * q_adapt * q_lum_w;
    vec3 q_thr_h = q_sigma * (highFreq * 0.01) * 1.55 * q_protect;
    vec3 q_thr_m = q_sigma * (midFreq * 0.01) * 1.05 * q_protect;
    vec3 q_thr_l = q_sigma * (lowFreq * 0.01) * 0.62;
    vec3 q_thr_v = q_sigma * (veryLowFreq * 0.01) * 0.30;
    q_high = nv_shrink3(q_high, q_thr_h, q_chan);
    q_mid = nv_shrink3(q_mid, q_thr_m, q_chan * 0.92);
    q_low = nv_shrink3(q_low, q_thr_l, q_chan * 0.85);
    // Very-low band: pull the base toward a wider average via thresholding
    // its deviation from local mean luma/chroma (blotch removal).
    vec3 q_vlow = q_base - vec3(q_l2.x, 0.0, 0.0);
    q_base = vec3(q_l2.x, 0.0, 0.0)
           + nv_shrink3(q_vlow, q_thr_v, q_chan * 0.7);
    // Artifact removal: dots = outlier clamp vs neighbourhood, lines =
    // directional attenuation when one axis agrees and the other does not.
    vec2 q_px = fx_uv(vec2(2.0, 0.0)); vec2 q_py = fx_uv(vec2(0.0, 2.0));
    float q_h = nv_to_ycc(fx_srgb(fx_straight(fx_src(uv + q_px)).rgb)).x
              + nv_to_ycc(fx_srgb(fx_straight(fx_src(uv - q_px)).rgb)).x;
    float q_v = nv_to_ycc(fx_srgb(fx_straight(fx_src(uv + q_py)).rgb)).x
              + nv_to_ycc(fx_srgb(fx_straight(fx_src(uv - q_py)).rgb)).x;
    float q_dot_thr = mix(0.35, 0.03, artifactDots * 0.01)
                    + q_sigma.x * 2.0;
    float q_outlier = clamp(abs(q_high.x) / max(q_dot_thr, 0.01), 0.0, 1.0);
    q_high.x *= mix(1.0, 1.0 - q_outlier * 0.75, artifactDots * 0.01);
    float q_line = clamp(abs(q_h - q_v) * 3.0, 0.0, 1.0);
    q_high.x *= mix(1.0, 1.0 - q_line * 0.45, artifactLines * 0.01);
    vec3 q_ycc = q_base + q_low + q_mid + q_high;
    vec3 q_rgb = fx_lin(clamp(nv_from_ycc(q_ycc), vec3(0.0), vec3(1.5)));
    return vec4(q_rgb * q_src.a, q_src.a);
}
"""

NEAT_PASS2 = r"""
// Pass 2: temporal filtration vs previous frame, flicker stabilisation,
// Y-only smart sharpening, grain add-back, preview views.
vec3 nv_to_ycc(vec3 q_rgb) {
    float q_y = dot(q_rgb, vec3(0.299, 0.587, 0.114));
    return vec3(q_y, (q_rgb.r - q_y) * 0.713, (q_rgb.b - q_y) * 0.564);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 q_src = fx_src(uv);
    vec3 q_rgb = q_cur.rgb;
    float q_alpha = max(q_cur.a, q_src.a);
    // Temporal filter: radius scales how much history is trusted; motion
    // gate (widened by jitter-of-details) prevents ghosting.
    vec4 q_hist = textureLod(aurea_history, uv, 0.0);
    if (temporalRadius > 0.5 && q_hist.a > 0.01) {
        vec3 q_h = fx_straight(q_hist).rgb;
        float q_diff = abs(fx_luma(q_rgb) - fx_luma(q_h))
                     + length(q_rgb - q_h) * 0.35;
        float q_thr = 0.015 + motionThreshold * 0.01 * 0.16
                    + jitterDetails * 0.01 * 0.10;
        float q_gate = exp(-(q_diff * q_diff) / (2.0 * q_thr * q_thr));
        float q_radius_w = temporalRadius / (temporalRadius + 1.15);
        float q_w = temporalAmount * 0.01 * q_radius_w * q_gate
                  * (denoiseAmount * 0.01);
        q_w = min(q_w, 0.82 * (1.0 - ghostingProtection * 0.01 * 0.5));
        q_rgb = mix(q_rgb, q_h, clamp(q_w, 0.0, 0.85));
        // Flicker: local (per-pixel luma) + frame (global-ish pull).
        float q_luma_now = fx_luma(q_rgb);
        float q_luma_hist = fx_luma(q_h);
        float q_flick = (flickerLocal * 0.01 * q_gate
                       + flickerFrame * 0.01 * 0.5)
                      * clamp(1.0 - q_diff * 4.0, 0.0, 1.0);
        float q_target = mix(q_luma_now, q_luma_hist,
                             clamp(q_flick, 0.0, 0.8));
        q_rgb *= q_target / max(q_luma_now, 0.004);
    }
    // Smart sharpening: Y only, thresholded so residual noise is not boosted.
    if (sharpenAmount > 0.5) {
        vec4 q_blur = fx_blur_tex(fxa, uv, sharpenRadius,
                                  ob_taps(quality) / 4);
        float q_detail = fx_luma(q_cur.rgb) - fx_luma(q_blur.rgb);
        float q_gate = smoothstep(sharpenThreshold * 0.01 * 0.08,
                                  sharpenThreshold * 0.01 * 0.08 + 0.03,
                                  abs(q_detail));
        q_rgb += vec3(q_detail * sharpenAmount * 0.01 * 1.6 * q_gate);
    }
    // Grain preserve: add back a slice of the removed fine detail.
    if (grainPreserve > 0.5) {
        vec3 q_removed = fx_straight(q_src).rgb - q_cur.rgb;
        q_rgb += q_removed * grainPreserve * 0.01 * 0.8;
    }
    // Banding reduction: ordered dither in smooth gradients.
    if (bandingReduction > 0.5) {
        float q_d = ob_bayer8(fx_px(uv)) - 0.5;
        q_rgb += vec3(q_d) * bandingReduction * 0.01 * 0.012;
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_split = splitPosition * 0.01;
        float q_side = step(q_split, uv.x);
        q_rgb = mix(fx_straight(q_src).rgb, q_rgb, q_side);
        float q_line = 1.0 - smoothstep(0.0, 0.004, abs(uv.x - q_split));
        q_rgb = mix(q_rgb, vec3(1.0, 0.8, 0.2), q_line);
    } else if (q_view == 2) {
        vec3 q_noise = fx_straight(q_src).rgb - q_cur.rgb;
        q_rgb = vec3(0.5) + q_noise * 3.0;
    } else if (q_view == 3) {
        vec2 q_half = fx_uv(vec2(profileSize * 0.5));
        vec2 q_d = abs(uv - profilePoint) - q_half;
        float q_box = 1.0 - smoothstep(0.0, 0.004,
                                       max(q_d.x, q_d.y));
        float q_inside = step(max(q_d.x, q_d.y), 0.0);
        float q_var = abs(fx_luma(fx_straight(q_src).rgb)
                        - fx_luma(q_cur.rgb));
        vec3 q_tint = mix(vec3(0.15, 0.75, 0.35), vec3(0.9, 0.25, 0.2),
                          clamp(q_var * 7.0, 0.0, 1.0));
        q_rgb = mix(q_rgb, mix(q_rgb, q_tint, 0.45), q_inside);
        q_rgb = mix(q_rgb, vec3(1.0, 0.85, 0.25), q_box * 0.9);
    } else if (q_view == 4) {
        q_rgb = vec3(nv_to_ycc(fx_srgb(q_rgb)).x);
        q_rgb = fx_lin(q_rgb);
    } else if (q_view == 5) {
        vec3 q_ycc = nv_to_ycc(fx_srgb(q_rgb));
        q_rgb = fx_lin(clamp(vec3(0.5 + q_ycc.y, 0.5, 0.5 + q_ycc.z),
                             vec3(0.0), vec3(1.0)));
    }
    return vec4(max(q_rgb, vec3(0.0)) * q_alpha, q_alpha);
}
"""

NEAT = plug(
    "neat-video-pro", "Neat Video Pro", "neat-video", "Neat Video",
    "Neat Video Denoise",
    "Profile-driven denoise approximation: noise sigma is estimated from a "
    "flat sample area per Y/Cr/Cb channel, removed by multi-scale frequency "
    "shrinkage plus temporal history filtering, flicker control and Y-only "
    "sharpening. Not the original algorithm.",
    [
        F("denoiseAmount", "Denoise Amount (%)", 100, 0, 150),
        I("temporalRadius", "Temporal Filter Radius (frames)", 2, 0, 5),
        F("temporalAmount", "Temporal Amount (%)", 72, 0, 100),
        F("spatialAmount", "Spatial Filter Amount (%)", 82, 0, 150),
        F("noiseLevel", "Noise Level (%)", 50, 0, 100),
        E("profileMode", "Noise Profile",
          ["Auto Profile (sample area)", "Manual Noise Level", "Low ISO",
           "High ISO", "Film Grain", "Webcam / Stream"], 0),
        P("profilePoint", "Profile Sample Point", [0.5, 0.42]),
        F("profileSize", "Profile Sample Size (px)", 110, 24, 480),
        F("profileBlend", "Auto Profile Blend (%)", 72, 0, 100),
        F("yAmount", "Y (Luminance) Reduction (%)", 86, 0, 150),
        F("crAmount", "Cr Reduction (%)", 96, 0, 150),
        F("cbAmount", "Cb Reduction (%)", 96, 0, 150),
        F("highFreq", "High Frequency Noise (%)", 92, 0, 150),
        F("midFreq", "Mid Frequency Noise (%)", 82, 0, 150),
        F("lowFreq", "Low Frequency Noise (%)", 66, 0, 150),
        F("veryLowFreq", "Very Low Freq. / Blotch (%)", 48, 0, 150),
        F("detailPreserve", "Detail Preservation (%)", 62, 0, 100),
        F("jitterDetails", "Jitter of Details (%)", 42, 0, 100),
        F("motionThreshold", "Temporal Motion Threshold (%)", 38, 0, 100),
        F("ghostingProtection", "Ghosting Protection (%)", 55, 0, 100),
        F("flickerLocal", "Local Flicker Reduction (%)", 52, 0, 100),
        F("flickerFrame", "Frame Flicker Reduction (%)", 42, 0, 100),
        F("sharpenAmount", "Sharpening Amount (Y) (%)", 34, 0, 150),
        F("sharpenRadius", "Sharpening Radius (px)", 2.2, 0.5, 10),
        F("sharpenThreshold", "Sharpening Threshold (%)", 22, 0, 100),
        F("adaptiveAmount", "Adaptive Filtration (%)", 62, 0, 100),
        F("artifactDots", "Artifact Removal: Dots (%)", 34, 0, 100),
        F("artifactLines", "Artifact Removal: Lines (%)", 30, 0, 100),
        F("chromaRadiusScale", "Chroma Radius Scale (%)", 165, 50, 400),
        F("grainPreserve", "Grain Preserve / Add Back (%)", 18, 0, 100),
        F("shadowAmount", "Shadow Noise Amount (%)", 88, 0, 150),
        F("highlightAmount", "Highlight Noise Amount (%)", 62, 0, 150),
        F("bandingReduction", "Banding Reduction (%)", 42, 0, 100),
        E("viewMode", "Preview View",
          ["Result", "Before / After Split", "Noise Removed",
           "Profile Check", "Y Channel", "Cr/Cb Channels"], 0),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        I("seed", "Profile Seed", 3, 0, 999),
        E("quality", "Quality", QUALITY_OPTS, 2),
    ],
    [
        preset("Default"),
        preset("High ISO Night", profileMode=3, noiseLevel=72,
               temporalRadius=3, spatialAmount=105, yAmount=100,
               crAmount=120, cbAmount=120, shadowAmount=115,
               sharpenAmount=22),
        preset("Gentle Cleanup", denoiseAmount=62, temporalRadius=1,
               spatialAmount=55, noiseLevel=34, detailPreserve=82,
               grainPreserve=38, sharpenAmount=42),
        preset("Film Grain Keep", profileMode=4, noiseLevel=44,
               yAmount=52, crAmount=80, cbAmount=80, grainPreserve=55,
               highFreq=48, temporalAmount=45),
        preset("Webcam Stream", profileMode=5, noiseLevel=58,
               temporalRadius=2, crAmount=125, cbAmount=125,
               flickerLocal=75, flickerFrame=70, artifactLines=55),
        preset("Locked-Off Maximum", temporalRadius=5, temporalAmount=92,
               spatialAmount=95, noiseLevel=62, motionThreshold=22,
               ghostingProtection=35, jitterDetails=65),
        preset("Fast Action Safe", temporalRadius=1, temporalAmount=42,
               motionThreshold=68, ghostingProtection=88,
               spatialAmount=88, sharpenAmount=48),
        preset("Chroma Blotch Fix", crAmount=135, cbAmount=135,
               lowFreq=105, veryLowFreq=92, chromaRadiusScale=260,
               yAmount=58),
        preset("Underwater / Haze", noiseLevel=66, lowFreq=95,
               veryLowFreq=80, spatialAmount=100, temporalRadius=3,
               detailPreserve=48),
        preset("Before After Check", viewMode=1, splitPosition=50,
               denoiseAmount=110, temporalRadius=3),
        preset("Profile Check", viewMode=3, profileSize=160),
        preset("Noise Removed View", viewMode=2, denoiseAmount=115),
        preset("Crisp Detail Restore", spatialAmount=72,
               detailPreserve=88, sharpenAmount=78, sharpenRadius=1.6,
               sharpenThreshold=12, grainPreserve=26),
        preset("Archive Restoration", profileMode=4, noiseLevel=78,
               artifactDots=72, artifactLines=66, flickerFrame=78,
               temporalRadius=4, bandingReduction=70),
    ],
    [(1.0, NEAT_PASS1), (1.0, NEAT_PASS2)],
    margin=48, uses=["history"],
)

# ===========================================================================
# Newton - analytic rigid bodies: bounce series, friction roll, joints,
# magnetism, buoyancy, body types. No true body-body solver (honest approx).
# ===========================================================================
NEWTON_PASS1 = r"""
// Pass 1: render bodies + joints + shadows on transparent background.
struct NwBody { vec2 pos; float rot; float rad; float squash; float alpha;
                float kind; float shape; vec3 col; float seedv; };
vec3 nw_palette(float q_h) {
    int q_p = int(floor(colorPalette + 0.5));
    vec3 q_a = fx_lin(colorA.rgb); vec3 q_b = fx_lin(colorB.rgb);
    if (q_p == 0) {  // Candy
        vec3 q_cols[6];
        q_cols[0] = vec3(0.95, 0.30, 0.42); q_cols[1] = vec3(0.98, 0.65, 0.20);
        q_cols[2] = vec3(0.98, 0.85, 0.25); q_cols[3] = vec3(0.30, 0.80, 0.45);
        q_cols[4] = vec3(0.20, 0.60, 0.95); q_cols[5] = vec3(0.62, 0.40, 0.95);
        return fx_lin(q_cols[int(floor(q_h * 5.99))]);
    }
    if (q_p == 1) return fx_lin(mix(vec3(0.98, 0.45, 0.25),
                                    vec3(0.45, 0.20, 0.65), q_h));
    if (q_p == 2) return fx_lin(mix(vec3(0.10, 0.75, 0.85),
                                    vec3(0.08, 0.25, 0.70), q_h));
    if (q_p == 3) return fx_lin(mix(vec3(0.16), vec3(0.92), q_h));
    if (q_p == 4) return fx_hsv2rgb(vec3(q_h, 0.85, 1.0)) * 1.25;
    return mix(q_a, q_b, q_h);
}
NwBody nw_state(int q_i, float q_t) {
    NwBody q_b;
    float q_fi = float(q_i);
    vec2 q_h1 = fx_hash2(vec2(q_fi * 1.37 + seed, 4.1));
    vec2 q_h2 = fx_hash2(vec2(q_fi * 2.91 + seed, 9.7));
    float q_n = max(bodyCount, 1.0);
    q_b.seedv = q_h1.x;
    q_b.rad = bodySize * 0.5 * mix(1.0 - sizeRandom * 0.006,
                                   1.0 + sizeRandom * 0.009, q_h1.y);
    q_b.rad *= 0.82 + density * 0.10;
    // Body type assignment by mix mode: 0 dynamic 1 static 2 kinematic
    // 3 dormant 4 AEmatic 5 dead.
    q_b.kind = 0.0;
    int q_mix = int(floor(bodyTypeMix + 0.5));
    if (q_mix == 1) {
        if (mod(q_fi, 7.0) == 3.0) q_b.kind = 1.0;
        else if (mod(q_fi, 7.0) == 5.0) q_b.kind = 2.0;
        else if (mod(q_fi, 9.0) == 7.0) q_b.kind = 4.0;
    } else if (q_mix == 2) {
        if (mod(q_fi, 3.0) != 0.0) q_b.kind = 3.0;
    } else if (q_mix == 3) {
        if (q_fi < q_n * 0.3) q_b.kind = 2.0;
        else if (mod(q_fi, 8.0) == 6.0) q_b.kind = 5.0;
    }
    int q_shape_mode = int(floor(bodyShape + 0.5));
    q_b.shape = q_shape_mode == 0 ? floor(q_h2.x * 2.99)
              : float(q_shape_mode - 1);
    if (q_b.kind == 1.0) q_b.shape = 1.0;
    q_b.col = nw_palette(fract(q_h2.y * 7.31));
    vec2 q_res = aurea.region.zw;
    float q_ground = groundLevel * 0.01 * q_res.y;
    // Stratified spawn so bodies start spread out, not stacked in one column.
    float q_frac = q_n > 1.0 ? q_fi / (q_n - 1.0) : 0.5;
    vec2 q_spawn = spawnPoint * q_res
        + vec2((q_frac - 0.5) * spawnWidth
               + (q_h1.x - 0.5) * spawnWidth * 0.16,
               (q_h2.y - 0.5) * 150.0
               - floor(mod(q_fi, 3.0)) * bodySize * 0.9);
    float q_delay = q_fi * spawnStagger;
    if (q_b.kind == 3.0) q_delay += 0.9 + q_h1.x * 1.6;  // dormant wake-up
    float q_tb = q_t - q_delay;
    q_b.alpha = smoothstep(0.0, 0.12, q_tb + 0.12);
    q_b.squash = 0.0;
    q_b.rot = q_h2.x * 6.2831853;
    if (q_b.kind == 1.0) {  // static platform
        q_b.pos = vec2(q_spawn.x, q_ground - q_b.rad * 0.55
                       - mod(q_fi, 3.0) * bodySize * 1.15);
        q_b.rad *= 1.7; q_b.rot = (q_h1.y - 0.5) * 0.16;
        return q_b;
    }
    if (q_b.kind == 2.0) {  // kinematic mover on a sine path
        float q_ph = q_t * (0.5 + q_h1.y * 0.5) + q_h2.x * 6.2831853;
        q_b.pos = q_spawn + vec2(sin(q_ph) * spawnWidth * 0.22,
                                 cos(q_ph * 1.31) * bodySize * 1.1
                                 + q_res.y * 0.30);
        q_b.rot = sin(q_ph) * 0.35;
        return q_b;
    }
    if (q_tb <= 0.0) {  // not spawned / dormant: held at spawn, pulsing
        q_b.pos = q_spawn;
        if (q_b.kind == 3.0) q_b.alpha = 0.55 + 0.2 * sin(q_t * 3.0 + q_fi);
        return q_b;
    }
    vec2 q_gdir = fx_dir(gravityAngle);
    vec2 q_g = q_gdir * gravity * gravityScale;
    vec2 q_v0 = fx_dir(velocityDirection) * velocityMagnitude
              + vec2((q_h1.x - 0.5), (q_h2.x - 0.5)) * velocitySpread;
    float q_omega = angularVelocity * 0.0174533
                  * (0.4 + q_h2.y * 1.2) * sign(q_h1.x - 0.5 + 0.01);
    vec2 q_pos = q_spawn;
    vec2 q_vel = q_v0;
    float q_rest_y = containerMode > 2.5 ? q_res.y * 4.0
                                        : q_ground - q_b.rad;
    float q_bounce = clamp(bounciness * (0.82 + q_h1.y * 0.36)
                           / (0.75 + density * 0.25), 0.0, 0.98);
    float q_fric = clamp(friction, 0.0, 1.0);
    float q_tseg = 0.0;
    float q_roll_rot = q_b.rot;
    bool q_resting = false;
    float q_last_impact = -10.0; float q_impact_speed = 0.0;
    // Analytic bounce series against the ground plane.
    for (int q_k = 0; q_k < 8; ++q_k) {
        float q_remain = q_tb - q_tseg;
        if (q_remain <= 0.0) break;
        float q_gy = max(q_g.y, 1.0);
        float q_dy = q_rest_y - q_pos.y;
        float q_disc = q_vel.y * q_vel.y + 2.0 * q_gy * q_dy;
        float q_thit = q_disc > 0.0
            ? (-q_vel.y + sqrt(q_disc)) / q_gy : 1e5;
        if (q_thit < 0.0) q_thit = 1e5;
        if (q_remain < q_thit) {
            q_pos += q_vel * q_remain + 0.5 * q_g * q_remain * q_remain;
            q_vel += q_g * q_remain;
            q_roll_rot += q_omega * q_remain
                        * exp(-0.12 * q_remain);
            q_tseg = q_tb;
            break;
        }
        // Advance to impact.
        q_pos += q_vel * q_thit + 0.5 * q_g * q_thit * q_thit;
        q_vel += q_g * q_thit;
        q_roll_rot += q_omega * q_thit;
        q_tseg += q_thit;
        q_pos.y = q_rest_y;
        q_last_impact = q_tseg;
        q_impact_speed = abs(q_vel.y);
        if (q_impact_speed < 55.0 || q_bounce < 0.03) {
            q_resting = true;
            break;
        }
        q_vel.y = -q_vel.y * q_bounce;
        q_vel.x *= (1.0 - q_fric * 0.55);
        // Friction spins the body toward rolling without slipping.
        float q_roll_omega = q_vel.x / max(q_b.rad, 4.0);
        q_omega = mix(q_omega, q_roll_omega, q_fric * 0.8);
        q_vel.x = mix(q_vel.x, q_omega * q_b.rad, q_fric * 0.35);
    }
    if (q_resting) {
        float q_rt = max(q_tb - q_tseg, 0.0);
        float q_decel = q_fric * 900.0 + 30.0;
        float q_dir = sign(q_vel.x + 0.001);
        float q_stop_t = abs(q_vel.x) / q_decel;
        float q_slide_t = min(q_rt, q_stop_t);
        float q_dx = q_vel.x * q_slide_t
                   - q_dir * 0.5 * q_decel * q_slide_t * q_slide_t;
        q_pos.x += q_dx;
        q_pos.y = q_rest_y;
        q_roll_rot += q_dx / max(q_b.rad, 4.0);
        q_vel.x = q_dir * max(abs(q_vel.x) - q_decel * q_rt, 0.0);
    }
    q_b.rot = q_roll_rot;
    // Squash and stretch around impacts.
    float q_since = q_tb - q_last_impact;
    if (q_last_impact > 0.0 && q_since < 0.45) {
        float q_amp = clamp(q_impact_speed / 900.0, 0.0, 1.0)
                    * squashAmount * 0.01 / (0.6 + density * 0.4);
        q_b.squash = q_amp * exp(-q_since * 9.0)
                   * cos(q_since * 34.0);
    }
    // Container walls / infinite ground.
    int q_cont = int(floor(containerMode + 0.5));
    if (q_cont == 0 || q_cont == 1) {
        float q_wall = q_cont == 1 ? q_res.x * 0.06 : q_b.rad;
        q_pos.x = ob_reflect(q_pos.x, q_wall + q_b.rad,
                             q_res.x - q_wall - q_b.rad);
    }
    if (q_cont == 3) q_pos.y = min(q_pos.y, q_res.y + q_b.rad * 3.0);
    // Magnetism: attract / repel / orbit around the magnet point.
    int q_mag = int(floor(magnetismType + 0.5));
    if (q_mag > 0 && magnetIntensity > 0.5) {
        vec2 q_mp = magnetPoint * q_res;
        vec2 q_to = q_mp - q_pos;
        float q_dist = length(q_to);
        float q_fall = exp(-q_dist / 420.0);
        float q_pull = magnetIntensity * 0.01 * 260.0 * q_fall
                     / max(density, 0.2) * (1.0 - exp(-q_tb * 1.4));
        if (q_mag == 1) q_pos += normalize(q_to + vec2(0.01)) * q_pull;
        else if (q_mag == 2) q_pos -= normalize(q_to + vec2(0.01)) * q_pull;
        else {
            vec2 q_tan = vec2(-q_to.y, q_to.x) / max(q_dist, 1.0);
            q_pos += q_tan * q_pull * 1.4
                   + normalize(q_to + vec2(0.01)) * q_pull * 0.35;
            q_b.rot += q_tb * 0.6;
        }
    }
    // Buoyancy: float at the waterline with bob and drag.
    if (buoyancyAmount > 0.5) {
        float q_water = buoyancyLevel * 0.01 * q_res.y;
        float q_sub = clamp((q_pos.y + q_b.rad - q_water)
                            / (2.0 * q_b.rad), 0.0, 1.0);
        if (q_sub > 0.0) {
            float q_float_y = q_water - q_b.rad
                * (1.0 - buoyancyAmount * 0.01 / max(density, 0.25) * 0.9);
            float q_bob = sin(q_t * 2.1 + q_fi * 1.7) * q_b.rad * 0.10;
            float q_k = q_sub * clamp(buoyancyAmount * 0.01, 0.0, 1.0);
            q_pos.y = mix(q_pos.y, q_float_y + q_bob, q_k);
            q_b.rot = mix(q_b.rot, sin(q_t * 1.3 + q_fi) * 0.22, q_k);
            q_b.squash *= 1.0 - q_k * 0.7;
        }
    }
    // AEmatic: spring toward an animated target (tension / damping).
    if (q_b.kind == 4.0) {
        vec2 q_target = q_spawn + vec2(
            sin(q_t * 0.9 + q_fi) * spawnWidth * 0.30,
            q_res.y * 0.34 + cos(q_t * 1.27 + q_fi * 2.0) * bodySize);
        float q_k = clamp(aematicTension * 0.01, 0.0, 1.0);
        float q_wob = sin(q_t * (2.0 + aematicTension * 0.05) + q_fi * 3.0)
                    * exp(-0.76) * bodySize * 0.35;
        q_pos = mix(q_pos, q_target + vec2(0.0, q_wob), q_k);
        q_b.rot = mix(q_b.rot, sin(q_t + q_fi) * 0.4, q_k);
    }
    if (q_b.kind == 5.0) {  // dead: grey out and fade after settling
        float q_dead = smoothstep(2.2, 3.4, q_tb);
        q_b.col = mix(q_b.col, vec3(0.35), q_dead);
        q_b.alpha *= 1.0 - q_dead * 0.75;
    }
    q_b.pos = q_pos;
    return q_b;
}
float nw_sdf(NwBody q_b, vec2 q_px) {
    vec2 q_local = fx_rot(q_px - q_b.pos, -q_b.rot);
    q_local.x /= 1.0 + q_b.squash * 0.55;
    q_local.y /= max(1.0 - q_b.squash, 0.35);
    int q_shape = int(floor(q_b.shape + 0.5));
    if (q_shape == 1) {  // rounded box
        vec2 q_half = vec2(q_b.rad * (q_b.kind == 1.0 ? 1.55 : 0.92),
                           q_b.rad * 0.78);
        vec2 q_d = abs(q_local) - q_half + q_b.rad * 0.22;
        return length(max(q_d, vec2(0.0)))
             + min(max(q_d.x, q_d.y), 0.0) - q_b.rad * 0.22;
    }
    if (q_shape == 2) {  // polygon (5-6 sides by seed)
        float q_sides = q_b.seedv > 0.5 ? 6.0 : 5.0;
        float q_ang = atan(q_local.y, q_local.x);
        float q_seg = 6.2831853 / q_sides;
        float q_a = mod(q_ang, q_seg) - q_seg * 0.5;
        return cos(q_a) * length(q_local) - q_b.rad * 0.88;
    }
    return length(q_local) - q_b.rad;  // circle / sprite disc
}
float nw_seg_dist(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1.0), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec4 aurea_main(vec2 uv) {
    float q_t = mod(aurea.time.x,
                    max(loopDuration, 0.5));
    vec2 q_px = fx_px(uv);
    vec2 q_res = aurea.region.zw;
    float q_ground = groundLevel * 0.01 * q_res.y;
    vec4 q_acc = vec4(0.0);       // premultiplied bodies
    float q_shadow = 0.0;
    int q_count = int(floor(bodyCount + 0.5));
    // Joints first (under bodies): pair bodies (0,1), (2,3), ...
    int q_joint = int(floor(jointType + 0.5));
    if (q_joint > 0) {
        for (int q_k = 0; q_k < 8; ++q_k) {
            int q_i = q_k * 2;
            if (q_i + 1 >= q_count) break;
            NwBody q_a = nw_state(q_i, q_t);
            NwBody q_b = nw_state(q_i + 1, q_t);
            if (q_a.alpha < 0.05 || q_b.alpha < 0.05) continue;
            float q_d = nw_seg_dist(q_px, q_a.pos, q_b.pos);
            float q_w = 3.5;
            if (q_joint == 2) {  // spring zigzag
                vec2 q_axis = normalize(q_b.pos - q_a.pos + vec2(0.01));
                float q_along = dot(q_px - q_a.pos, q_axis);
                float q_perp = dot(q_px - q_a.pos,
                                   vec2(-q_axis.y, q_axis.x));
                float q_len = length(q_b.pos - q_a.pos);
                float q_zig = sin(q_along / max(q_len, 1.0) * 40.0)
                            * 9.1;
                q_d = abs(q_perp - q_zig);
                if (q_along < 0.0 || q_along > q_len) q_d = 1e4;
                q_w = 2.8;
            } else if (q_joint == 4) {  // piston: twin rails
                vec2 q_axis = normalize(q_b.pos - q_a.pos + vec2(0.01));
                vec2 q_off = vec2(-q_axis.y, q_axis.x) * 6.3;
                q_d = min(nw_seg_dist(q_px, q_a.pos + q_off, q_b.pos + q_off),
                          nw_seg_dist(q_px, q_a.pos - q_off, q_b.pos - q_off));
            } else if (q_joint == 5) q_w = 8.4;  // weld
            float q_line = (1.0 - smoothstep(q_w * 0.5, q_w * 0.5 + 1.4, q_d))
                         * min(q_a.alpha, q_b.alpha);
            if (q_joint == 3) {  // pivot anchor dot at midpoint
                float q_dot = 1.0 - smoothstep(5.6,
                    7.0,
                    length(q_px - (q_a.pos + q_b.pos) * 0.5));
                q_line = max(q_line, q_dot);
            }
            if (q_joint == 6) {  // blob: soft metaball field
                float q_f = exp(-pow(length(q_px - q_a.pos)
                                     / max(q_a.rad * 1.5, 1.0), 2.0))
                          + exp(-pow(length(q_px - q_b.pos)
                                     / max(q_b.rad * 1.5, 1.0), 2.0));
                q_line = smoothstep(0.42, 0.62, q_f) * 0.85;
            }
            vec3 q_jc = fx_lin(vec3(0.91, 0.93, 0.96));
            q_acc.rgb = mix(q_acc.rgb, q_jc * q_line, q_line);
            q_acc.a = max(q_acc.a, q_line);
        }
    }
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_count) break;
        NwBody q_b = nw_state(q_i, q_t);
        if (q_b.alpha < 0.01) continue;
        // Joint length constraint (approx): pull paired bodies together.
        if (q_joint > 0 && q_i < 16) {
            int q_partner = mod(float(q_i), 2.0) < 0.5 ? q_i + 1 : q_i - 1;
            if (q_partner < q_count) {
                NwBody q_p = nw_state(q_partner, q_t);
                vec2 q_to = q_p.pos - q_b.pos;
                float q_dist = length(q_to);
                float q_err = (q_dist - jointLength) / max(q_dist, 1.0);
                float q_k = jointStiffness * 0.01 * 0.5;
                if (q_joint == 3) q_k *= 1.6;        // pivot: rigid
                if (q_joint == 5) q_k = 0.5;         // weld: locked
                q_b.pos += q_to * q_err * clamp(q_k, 0.0, 0.5);
            }
        }
        // Contact shadow on the ground plane.
        if (shadowAmount > 0.5 && containerMode < 2.5) {
            float q_h = clamp((q_ground - q_b.pos.y) / max(q_res.y, 1.0),
                              0.0, 1.0);
            vec2 q_sp = vec2(q_b.pos.x + 26.0 * q_h,
                             q_ground + q_b.rad * 0.16);
            vec2 q_sd = (q_px - q_sp)
                      / vec2(q_b.rad * (1.05 + q_h * 0.8),
                             q_b.rad * 0.30 + 14.0);
            float q_sh = exp(-dot(q_sd, q_sd) * 1.6)
                       * (1.0 - q_h * 0.75) * q_b.alpha;
            q_shadow = max(q_shadow, q_sh);
        }
        float q_sdf = nw_sdf(q_b, q_px);
        float q_aa = 1.0 - smoothstep(-1.2, 1.2, q_sdf);
        if (q_aa <= 0.003) continue;
        vec2 q_local = fx_rot(q_px - q_b.pos, -q_b.rot) / max(q_b.rad, 1.0);
        vec3 q_col = q_b.col;
        int q_shape = int(floor(q_b.shape + 0.5));
        int q_shape_mode = int(floor(bodyShape + 0.5));
        if (q_shape_mode == 3) {  // layer sprite crop per body
            vec2 q_crop = vec2(fract(float(q_i) * 0.37 + seed * 0.11),
                               fract(float(q_i) * 0.53 + 0.21));
            vec2 q_suv = q_crop * 0.55 + (q_local * 0.5 + 0.5)
                       * 0.42;
            vec4 q_spr = fx_straight(fx_src(clamp(q_suv, vec2(0.01),
                                                  vec2(0.99))));
            q_col = mix(q_col, q_spr.rgb, 0.92);
        }
        // Glossy shading: top light, rim, specular dot.
        float q_grad = clamp(0.72 - q_local.y * 0.38, 0.35, 1.25);
        float q_spec = exp(-pow(length(q_local - vec2(-0.34, -0.42))
                                * 2.6, 2.0));
        float q_rim = smoothstep(0.55, 1.0, length(q_local));
        q_col *= mix(1.0, q_grad, glossAmount * 0.01);
        q_col += vec3(1.0) * q_spec * glossAmount * 0.01 * 0.55;
        q_col *= 1.0 - q_rim * glossAmount * 0.01 * 0.22;
        // Outline band inside the silhouette.
        if (outlineWidth > 0.1) {
            float q_ol = smoothstep(-outlineWidth - 1.0, -outlineWidth + 1.0,
                                    q_sdf);
            q_col = mix(q_col, fx_lin(vec3(0.08, 0.09, 0.12)), q_ol);
        }
        float q_a = q_aa * q_b.alpha;
        q_acc.rgb = q_col * q_a + q_acc.rgb * (1.0 - q_a);
        q_acc.a = q_a + q_acc.a * (1.0 - q_a);
    }
    // Ground / water / container rendering under bodies.
    vec4 q_bg = vec4(0.0);
    if (containerMode < 2.5) {
        float q_g = smoothstep(q_ground - 1.0, q_ground + 1.0, q_px.y);
        vec3 q_gc = fx_lin(vec3(0.165, 0.18, 0.23));
        float q_fade = exp(-(q_px.y - q_ground) / max(q_res.y * 0.16, 1.0));
        q_bg = vec4(q_gc * q_g * q_fade, q_g * 0.85 * q_fade);
        float q_edge = exp(-abs(q_px.y - q_ground) * 0.35);
        q_bg.rgb += vec3(1.0) * q_edge * 0.10;
        q_bg.a = max(q_bg.a, q_edge * 0.5);
    }
    if (buoyancyAmount > 0.5) {
        float q_water = buoyancyLevel * 0.01 * q_res.y
                      + sin(q_px.x * 0.02 + q_t * 2.4) * 3.0;
        float q_w = smoothstep(q_water - 1.5, q_water + 1.5, q_px.y);
        vec3 q_wc = fx_lin(vec3(0.12, 0.44, 0.66));
        q_bg.rgb = mix(q_bg.rgb, q_wc * 0.55, q_w * 0.55);
        q_bg.a = max(q_bg.a, q_w * 0.55);
        q_bg.rgb += vec3(0.7, 0.9, 1.0)
                  * exp(-abs(q_px.y - q_water) * 0.22) * 0.35;
    }
    vec4 q_out = q_bg;
    float q_sh_a = q_shadow * shadowAmount * 0.01;
    q_out.rgb = mix(q_out.rgb, vec3(0.0), q_sh_a * (1.0 - q_acc.a));
    q_out.a = max(q_out.a, q_sh_a);
    q_out.rgb = q_acc.rgb + q_out.rgb * (1.0 - q_acc.a);
    q_out.a = q_acc.a + q_out.a * (1.0 - q_acc.a);
    return q_out;
}
"""

NEWTON_PASS2 = r"""
// Pass 2: composite bodies over the layer, history motion trails, dim bg.
vec4 aurea_main(vec2 uv) {
    vec4 q_bodies = textureLod(fxa, uv, 0.0);
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_bg = q_src.rgb * (1.0 - backgroundDim * 0.01);
    float q_bg_a = q_src.a;
    if (backgroundMode > 1.5) {  // solid studio backdrop
        q_bg = fx_lin(vec3(0.14, 0.15, 0.20))
             * (0.75 + 0.45 * (1.0 - uv.y));
        q_bg_a = 1.0;
    } else if (backgroundMode > 0.5) {  // blurred layer backdrop
        vec4 q_blur = fx_blur_src(uv, 36.0,
                                  ob_taps(quality) / 2);
        q_bg = fx_straight(q_blur).rgb * (1.0 - backgroundDim * 0.01);
    }
    vec3 q_rgb = q_bodies.rgb + q_bg * (1.0 - q_bodies.a);
    float q_a = q_bodies.a + q_bg_a * (1.0 - q_bodies.a);
    // Motion trails from previous frame (decaying ghost of the bodies).
    if (trailAmount > 0.5) {
        vec4 q_hist = textureLod(aurea_history, uv, 0.0);
        if (q_hist.a > 0.01) {
            vec3 q_h = fx_straight(q_hist).rgb;
            float q_diff = clamp(length(q_h - q_bg) * 1.6, 0.0, 1.0);
            float q_w = trailAmount * 0.01 * 0.55 * q_diff
                      * (1.0 - q_bodies.a);
            q_rgb = mix(q_rgb, q_h, clamp(q_w, 0.0, 0.6));
        }
    }
    return vec4(q_rgb * q_a, q_a);
}
"""

NEWTON = plug(
    "newton", "Newton", "motion-boutique", "Motion Boutique",
    "Motion Boutique Physics",
    "2D rigid-body look approximation: analytic bodies drop, bounce with "
    "restitution, roll with friction, squash on impact and react to "
    "magnetism, buoyancy and joints. No true body-to-body collision solver.",
    [
        I("bodyCount", "Body Count", 16, 1, 32),
        E("bodyShape", "Body Shape",
          ["Mixed Shapes", "Circles", "Boxes", "Layer Sprites",
           "Polygons"], 0),
        F("bodySize", "Body Size (px)", 58, 10, 220),
        F("sizeRandom", "Size Randomness (%)", 55, 0, 100),
        E("bodyTypeMix", "Body Types",
          ["All Dynamic", "Mixed (Static/Kinematic/AEmatic)",
           "Dormant Wave", "Kinematic Row + Dead"], 1),
        F("gravity", "Gravity (px/s2)", 1500, 0, 3200),
        A("gravityAngle", "Gravity Direction", 180),
        F("gravityScale", "Gravity Scale (x)", 1.0, 0, 3),
        F("bounciness", "Bounciness (0-1)", 0.62, 0, 1),
        F("friction", "Friction (0-1)", 0.45, 0, 1),
        F("density", "Density", 1.0, 0.1, 4),
        F("velocityMagnitude", "Velocity Magnitude (px/s)", 240, 0, 1400),
        A("velocityDirection", "Velocity Direction", 115),
        F("velocitySpread", "Velocity Spread (px/s)", 190, 0, 900),
        F("angularVelocity", "Angular Velocity (deg/s)", 150, 0, 720),
        P("spawnPoint", "Spawn Point", [0.5, 0.14]),
        F("spawnWidth", "Spawn Width (px)", 620, 0, 1800),
        F("spawnStagger", "Spawn Stagger (s each)", 0.09, 0, 1),
        F("loopDuration", "Simulation Loop (s)", 7, 2, 30),
        E("containerMode", "World Container",
          ["Ground + Walls", "Box Container", "Infinite Ground",
           "No Container"], 0),
        F("groundLevel", "Ground Level (%)", 88, 30, 100),
        E("magnetismType", "Magnetism",
          ["Off", "Attract", "Repel", "Orbit"], 0),
        P("magnetPoint", "Magnet Point", [0.5, 0.45]),
        F("magnetIntensity", "Magnet Intensity (%)", 45, 0, 150),
        F("buoyancyAmount", "Buoyancy / Waterlike (%)", 0, 0, 150),
        F("buoyancyLevel", "Water Level (%)", 76, 20, 100),
        E("jointType", "Joints",
          ["None", "Distance", "Spring", "Pivot", "Piston", "Weld",
           "Blob"], 0),
        F("jointStiffness", "Joint Stiffness (%)", 55, 0, 100),
        F("jointLength", "Joint Rest Length (px)", 150, 20, 700),
        F("aematicTension", "AEmatic Tension (%)", 62, 0, 100),
        F("squashAmount", "Impact Squash (%)", 55, 0, 150),
        E("colorPalette", "Body Colours",
          ["Candy", "Sunset", "Ocean", "Mono Ink", "Neon",
           "Custom A-B"], 0),
        C("colorA", "Custom Colour A", "#FF5A76"),
        C("colorB", "Custom Colour B", "#2E7CF6"),
        F("glossAmount", "Glossy Shading (%)", 58, 0, 100),
        F("outlineWidth", "Outline Width (px)", 2.5, 0, 14),
        F("shadowAmount", "Contact Shadows (%)", 52, 0, 100),
        E("backgroundMode", "Background",
          ["Layer (dimmed)", "Layer Blurred", "Studio Backdrop"], 1),
        F("backgroundDim", "Background Dim (%)", 28, 0, 90),
        F("trailAmount", "Motion Trails (%)", 22, 0, 100),
        I("seed", "Simulation Seed", 11, 0, 999),
        E("quality", "Quality", QUALITY_OPTS, 2),
    ],
    [
        preset("Default"),
        preset("Candy Drop", backgroundMode=2, bodyCount=20, bounciness=0.72,
               colorPalette=0, spawnStagger=0.07, squashAmount=70),
        preset("Bouncy Balls", bodyShape=1, bodyCount=18, bounciness=0.88,
               friction=0.18, gravity=1350, angularVelocity=60),
        preset("Heavy Crates", bodyShape=2, bodyCount=12, density=2.6,
               bounciness=0.22, friction=0.82, gravity=1750,
               squashAmount=22, colorPalette=5, colorA="#C98A4B",
               colorB="#7A5230"),
        preset("Layer Pieces Fall", bodyShape=3, bodyCount=14,
               backgroundMode=0, backgroundDim=45, bounciness=0.5),
        preset("Magnet Vortex", magnetismType=3, magnetIntensity=85,
               bodyCount=18, gravity=650, bounciness=0.7, trailAmount=45),
        preset("Magnet Repel Burst", magnetismType=2, magnetIntensity=95,
               velocityMagnitude=420, gravity=900),
        preset("Pool Party", buoyancyAmount=95, buoyancyLevel=72,
               bodyCount=16, bounciness=0.45, gravity=1250,
               colorPalette=2),
        preset("Spring Chain", jointType=2, jointStiffness=72,
               jointLength=130, bodyCount=14, bounciness=0.55),
        preset("Pivot Mobile", jointType=3, jointStiffness=85,
               gravity=800, bodyCount=12, angularVelocity=220),
        preset("Blob Buddies", jointType=6, jointLength=105,
               bodyCount=14, squashAmount=85, colorPalette=1),
        preset("Dormant Dominoes", bodyTypeMix=2, spawnStagger=0.16,
               bodyCount=18, friction=0.6),
        preset("Zero Gravity Drift", gravity=60, velocityMagnitude=150,
               velocitySpread=260, angularVelocity=90, trailAmount=40,
               backgroundMode=2, backgroundDim=10),
        preset("Neon Arcade", backgroundMode=2, colorPalette=4, outlineWidth=0,
               glossAmount=30, trailAmount=55,
               bounciness=0.8),
    ],
    [(1.0, NEWTON_PASS1), (1.0, NEWTON_PASS2)],
    margin=96, uses=["history"],
)

# ===========================================================================
# Superluminal Stardust - analytic 3D-ish particles, replica, deformers
# ===========================================================================
STARDUST_PASS1 = r"""
// Pass 1: particles accumulated additively (rgb = light, a = coverage).
vec3 sd_color(float q_life, float q_h, vec2 q_birth_uv) {
    int q_mode = int(floor(paletteMode + 0.5));
    if (q_mode == 1) return fx_hsv2rgb(vec3(fract(q_h + q_life * 0.35),
                                            0.72, 1.0));
    if (q_mode == 2) return fx_lin(colorBirth.rgb)
                           * (0.55 + 0.65 * q_h);
    if (q_mode == 3) {
        vec4 q_s = fx_straight(fx_src(clamp(q_birth_uv, vec2(0.01),
                                            vec2(0.99))));
        return max(q_s.rgb, vec3(0.04)) * 1.35;
    }
    vec3 q_c = q_life < 0.5
        ? mix(fx_lin(colorBirth.rgb), fx_lin(colorMid.rgb), q_life * 2.0)
        : mix(fx_lin(colorMid.rgb), fx_lin(colorDeath.rgb),
              (q_life - 0.5) * 2.0);
    float q_hue = (q_h - 0.5) * 0.54;
    return ob_hue(q_c, q_hue);
}
float sd_life_curve(float q_life, float q_mode_f) {
    int q_mode = int(floor(q_mode_f + 0.5));
    if (q_mode == 1) return 1.0;
    if (q_mode == 2) return 0.25 + 0.95 * q_life;
    if (q_mode == 3) return 1.15 - 0.9 * q_life;
    if (q_mode == 4) return 0.65 + 0.55 * sin(q_life * 12.566);
    return smoothstep(0.0, 0.22, q_life)
         * (1.0 - smoothstep(0.62, 1.0, q_life) * 0.85) + 0.08;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_res = aurea.region.zw;
    vec2 q_center = emitterPoint * q_res;
    float q_t = aurea.time.x;
    vec3 q_light = vec3(0.0);
    float q_cover = 0.0;
    int q_count = int(floor(particleCount + 0.5));
    int q_replicas = replicaMode < 0.5 ? 1
                   : int(floor(replicaCount + 0.5));
    int q_emitter = int(floor(emitterType + 0.5));
    int q_deformer = int(floor(deformerType + 0.5));
    int q_sprite = int(floor(spriteType + 0.5));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_count) break;
        float q_fi = float(q_i);
        vec2 q_h1 = fx_hash2(vec2(q_fi * 1.71 + seed, 2.3));
        vec2 q_h2 = fx_hash2(vec2(q_fi * 3.17 + seed, 7.9));
        vec2 q_h3 = fx_hash2(vec2(q_fi * 5.03 + seed, 13.1));
        
        float q_life_dur = lifeDuration
            * mix(0.65, 1.46, q_h1.x);
        float q_phase = fract(q_t / max(q_life_dur, 0.1) + q_h1.y * 7.0);
        float q_age = q_phase * q_life_dur;
        // --- birth position by emitter type (px, z in px-ish units) ---
        vec3 q_birth = vec3(q_center, 0.0);
        float q_mask = 1.0;
        if (q_emitter == 1) {  // point
            q_birth.xy += (q_h2 - 0.5) * 6.0;
        } else if (q_emitter == 2) {  // box
            q_birth.xy += (q_h2 - 0.5) * vec2(emitterSizeX, emitterSizeY);
            q_birth.z = (q_h3.x - 0.5) * 272.0;
        } else if (q_emitter == 3) {  // grid
            float q_cols = ceil(sqrt(particleCount
                                     * emitterSizeX
                                     / max(emitterSizeY, 1.0)));
            vec2 q_g = vec2(mod(q_fi, q_cols), floor(q_fi / q_cols));
            vec2 q_rows = vec2(q_cols, ceil(particleCount / q_cols));
            q_birth.xy += ((q_g + 0.5) / q_rows - 0.5)
                        * vec2(emitterSizeX, emitterSizeY)
                        + (q_h2 - 0.5) * 14.0;
        } else if (q_emitter == 4) {  // ring
            float q_ang = q_h2.x * 6.2831853 + q_t * 0.12;
            float q_rr = 0.82 + q_h2.y * 0.30;
            q_birth.xy += vec2(cos(q_ang) * emitterSizeX,
                               sin(q_ang) * emitterSizeY) * 0.5 * q_rr;
            q_birth.z = sin(q_ang * 2.0) * 108.8;
        } else if (q_emitter == 5) {  // spline path (animated bezier)
            float q_u = fract(q_h2.x + q_t * 0.015);
            vec2 q_p0 = q_center + vec2(-emitterSizeX * 0.5,
                                        emitterSizeY * 0.35);
            vec2 q_p1 = q_center + vec2(-emitterSizeX * 0.1,
                -emitterSizeY * (0.7 + 0.25 * sin(q_t * 0.6)));
            vec2 q_p2 = q_center + vec2(emitterSizeX * 0.25,
                emitterSizeY * (0.65 + 0.25 * cos(q_t * 0.5)));
            vec2 q_p3 = q_center + vec2(emitterSizeX * 0.5,
                                        -emitterSizeY * 0.3);
            vec2 q_a = mix(q_p0, q_p1, q_u); vec2 q_b = mix(q_p1, q_p2, q_u);
            vec2 q_c = mix(q_p2, q_p3, q_u);
            q_birth.xy = mix(mix(q_a, q_b, q_u), mix(q_b, q_c, q_u), q_u)
                       + (q_h3 - 0.5) * 26.0;
        } else if (q_emitter == 6) {  // text & mask: layer alpha shapes it
            vec2 q_cand = emitterPoint
                + (q_h2 - 0.5) * vec2(emitterSizeX, emitterSizeY) / q_res;
            vec4 q_s = fx_src(clamp(q_cand, vec2(0.01), vec2(0.99)));
            q_mask = clamp(q_s.a * 1.4 + fx_luma(q_s.rgb) * 0.55,
                           0.0, 1.0);
            q_birth.xy = q_cand * q_res;
            if (q_mask < 0.04) continue;
        } else {  // sphere / disc (default formation)
            float q_ang = q_h2.x * 6.2831853;
            float q_rr = sqrt(q_h2.y);
            q_birth.xy += vec2(cos(q_ang) * emitterSizeX,
                               sin(q_ang) * emitterSizeY) * 0.5 * q_rr;
            q_birth.z = (q_h3.x - 0.5) * 299.2
                      * sqrt(max(1.0 - q_rr * q_rr, 0.0));
        }
        // --- forces over life: velocity + drag, gravity, wind, swirl ---
        float q_spread_ang = (q_h3.x - 0.5) * spread * 0.01 * 3.6;
        vec2 q_vel = fx_dir(direction + q_spread_ang)
                   * speed * mix(0.35, 1.65, q_h1.x);
        if (q_emitter == 0 || q_emitter == 4) {
            vec2 q_out = normalize(q_birth.xy - q_center + vec2(0.01));
            q_vel += q_out * speed * 0.55;
        }
        float q_drag_k = drag * 0.01 * 1.4;
        float q_travel = q_drag_k > 0.01
            ? (1.0 - exp(-q_drag_k * q_age)) / q_drag_k : q_age;
        vec3 q_pos = q_birth;
        q_pos.xy += q_vel * q_travel
                  + vec2(8.0, forceGravity) * 0.5 * q_age * q_age * 0.35
                  + vec2(3.2, 0.0) * q_age;
        q_pos.z += (q_h1.y - 0.5) * speed * q_travel * 0.8;
        // Orbital swirl around the emitter centre (formation rotation).
        vec2 q_rel = q_pos.xy - q_center;
        float q_r = length(q_rel);
        float q_swirl = swirlAmount * 0.01 * 1.5
                      * exp(-q_r / max(emitterSizeX * 0.75, 30.0))
                      * q_age;
        q_pos.xy = q_center + fx_rot(q_rel, q_swirl);
        // Turbulence: cheap curl-ish sine field, grows with age.
        float q_tk = 6.2831853 / max(turbulenceScale, 20.0);
        vec2 q_turb = vec2(
            sin(q_pos.y * q_tk + q_t * 0.7 + q_h2.x * 6.28)
          + 0.5 * sin(q_pos.x * q_tk * 1.7 - q_t * 0.91),
            cos(q_pos.x * q_tk - q_t * 0.7 + q_h2.y * 6.28)
          + 0.5 * cos(q_pos.y * q_tk * 1.7 + q_t * 0.7));
        q_pos.xy += q_turb * turbulenceAmount * 0.01 * 34.0
                  * (0.3 + q_phase);
        // --- space deformers ---
        vec2 q_dp = deformerPoint * q_res;
        if (q_deformer == 1) {  // black hole: attract as they age + spiral
            vec2 q_to = q_dp - q_pos.xy;
            float q_pull = deformerAmount * 0.01
                         * pow(q_phase, 1.7) * 0.92;
            q_pos.xy += q_to * q_pull;
            q_pos.xy = q_dp + fx_rot(q_pos.xy - q_dp,
                                     q_pull * 2.6 + q_phase * 1.2);
        } else if (q_deformer == 2) {  // sphere push / container
            vec2 q_from = q_pos.xy - q_dp;
            float q_d = length(q_from);
            float q_push = deformerAmount * 0.01
                * exp(-pow(q_d / max(deformerRadius, 20.0), 2.0)) * 190.0;
            q_pos.xy += normalize(q_from + vec2(0.01)) * q_push;
        } else if (q_deformer == 3) {  // box contain (reflect inside)
            vec2 q_half = vec2(deformerRadius, deformerRadius * 0.72);
            float q_k = clamp(deformerAmount * 0.01, 0.0, 1.0);
            vec2 q_clamped = vec2(
                ob_reflect(q_pos.x, q_dp.x - q_half.x, q_dp.x + q_half.x),
                ob_reflect(q_pos.y, q_dp.y - q_half.y, q_dp.y + q_half.y));
            q_pos.xy = mix(q_pos.xy, q_clamped, q_k);
        } else if (q_deformer == 4) {  // bend
            float q_k = deformerAmount * 0.01;
            q_pos.x += sin((q_pos.y - q_dp.y)
                           / max(deformerRadius, 20.0) * 3.14159)
                     * 130.0 * q_k;
            q_pos.y += ((q_pos.x - q_dp.x) * (q_pos.x - q_dp.x))
                     / max(deformerRadius * 6.0, 60.0) * q_k;
        } else if (q_deformer == 5) {  // twist
            float q_d = length(q_pos.xy - q_dp);
            float q_tw = deformerAmount * 0.01 * 2.4
                       * exp(-q_d / max(deformerRadius, 20.0));
            q_pos.xy = q_dp + fx_rot(q_pos.xy - q_dp, q_tw);
        } else if (q_deformer == 6) {  // wave map
            float q_k = deformerAmount * 0.01 * 46.0;
            q_pos.xy += vec2(sin(q_pos.y * 0.021 + q_t * 1.7),
                             cos(q_pos.x * 0.019 - q_t * 1.4)) * q_k;
        }
        // --- over-life size / opacity / colour, depth + DOF ---
        float q_size = particleSize
            * mix(1.0 - sizeRandom * 0.007, 1.0 + sizeRandom * 0.011, q_h3.y)
            * sd_life_curve(q_phase, sizeOverLife);
        float q_opacity = sd_life_curve(q_phase, opacityOverLife)
                        * q_mask;
        float q_persp = 620.0 / max(620.0 + q_pos.z, 160.0);
        q_size *= q_persp;
        float q_focus_z = 0.0;
        float q_dof = clamp(abs(q_pos.z - q_focus_z) / 300.0, 0.0, 1.0)
                    * dofAmount * 0.01;
        q_size *= 1.0 + q_dof * 2.6;
        q_opacity *= 1.0 - q_dof * 0.45;
        float q_twinkle = 1.0 - twinkleAmount * 0.01
            + twinkleAmount * 0.01
            * pow(0.5 + 0.5 * sin(q_t * 10.05
                                  + q_h1.x * 40.0), 2.0);
        q_opacity *= q_twinkle;
        vec3 q_col = sd_color(q_phase, q_h2.y,
                              q_birth.xy / q_res);
        vec2 q_vel_now = q_vel * exp(-q_drag_k * q_age)
                       + vec2(8.0, forceGravity) * q_age * 0.35;
        // --- replica copies ---
        for (int q_rp = 0; q_rp < 6; ++q_rp) {
            if (q_rp >= q_replicas) break;
            float q_fr = float(q_rp);
            vec2 q_rpos = q_pos.xy;
            float q_rsize = q_size;
            vec3 q_rcol = q_col;
            int q_rmode = int(floor(replicaMode + 0.5));
            if (q_rmode == 1) {  // offset cascade
                q_rpos += fx_dir(0.96)
                        * (q_fr - float(q_replicas - 1) * 0.5)
                        * replicaSpacing;
                q_rsize *= pow(0.84, q_fr);
                q_rcol = mix(q_rcol, q_rcol.gbr, fract(q_fr * 0.34));
            } else if (q_rmode == 2) {  // linear array
                q_rpos += vec2((q_fr - float(q_replicas - 1) * 0.5)
                               * replicaSpacing, 0.0);
                q_rcol = mix(q_rcol, q_rcol.gbr, fract(q_fr * 0.22));
            } else if (q_rmode == 3) {  // grid of copies
                vec2 q_g = vec2(mod(q_fr, 3.0), floor(q_fr / 3.0));
                q_rpos += (q_g - vec2(1.0, 0.5)) * replicaSpacing;
                q_rsize *= 0.84;
            } else if (q_rmode == 4) {  // corners / ring around centre
                float q_ang = q_fr / max(float(q_replicas), 1.0)
                            * 6.2831853;
                q_rpos = q_center + fx_rot(q_pos.xy - q_center, q_ang)
                       + vec2(cos(q_ang), sin(q_ang)) * replicaSpacing;
                q_rcol = mix(q_rcol, q_rcol.gbr, fract(q_fr * 0.5));
            } else if (q_rmode == 5) {  // mirror
                if (mod(q_fr, 2.0) > 0.5)
                    q_rpos.x = 2.0 * q_center.x - q_rpos.x;
                if (q_fr > 1.5)
                    q_rpos.y = 2.0 * q_center.y - q_rpos.y;
                q_rcol = mix(q_rcol, q_rcol.gbr, fract(q_fr * 0.28));
            }
            // Sprite shape in velocity-aligned space (motion streaks).
            vec2 q_local = q_px - q_rpos;
            float q_speed_now = length(q_vel_now);
            if (motionBlur > 0.5 && q_speed_now > 4.0) {
                vec2 q_axis = q_vel_now / q_speed_now;
                float q_along = dot(q_local, q_axis);
                float q_perp = dot(q_local, vec2(-q_axis.y, q_axis.x));
                float q_stretch = 1.0 + motionBlur * 0.01
                                * q_speed_now * 0.010;
                q_local = vec2(q_along / q_stretch, q_perp);
            }
            float q_rot = q_t * 0.96
                        * (q_h2.x - 0.5) * 2.0 + q_h1.y * 6.2831853;
            vec2 q_rl = fx_rot(q_local, q_rot);
            float q_d = length(q_rl) / max(q_rsize, 0.6);
            if (q_d > 4.5) continue;
            float q_soft = 1.84;
            float q_sprite_a;
            if (q_sprite == 1) {  // glow star with cross flare
                float q_core = exp(-q_d * q_d * 3.4);
                float q_cross = exp(-abs(q_rl.x) / max(q_rsize, 0.6) * 2.6)
                              * exp(-abs(q_rl.y) / max(q_rsize, 0.6) * 0.55)
                              + exp(-abs(q_rl.y) / max(q_rsize, 0.6) * 2.6)
                              * exp(-abs(q_rl.x) / max(q_rsize, 0.6) * 0.55);
                q_sprite_a = q_core + q_cross * 0.5;
            } else if (q_sprite == 2) {  // cloud / smoke puff
                float q_n = fx_fbm(q_rl / max(q_rsize, 0.6) * 1.6
                                   + vec2(q_h1.x * 19.0, q_h2.y * 23.0)
                                   + q_t * 0.07, 3);
                q_sprite_a = smoothstep(1.25, 0.15, q_d)
                           * (0.25 + 1.15 * q_n);
            } else if (q_sprite == 3) {  // ring
                q_sprite_a = exp(-pow((q_d - 0.72) * 3.4, 2.0));
            } else if (q_sprite == 4) {  // spark streak
                q_sprite_a = exp(-pow(q_rl.y / max(q_rsize * 0.30, 0.5),
                                      2.0))
                           * exp(-pow(q_rl.x / max(q_rsize * 2.6, 1.0),
                                      2.0));
            } else {  // soft round with hot core
                q_sprite_a = exp(-q_d * q_d * q_soft)
                           + exp(-q_d * q_d * 9.0) * 0.65;
            }
            float q_a = q_sprite_a * q_opacity * particleOpacity * 0.01;
            q_light += q_rcol * q_a;
            q_cover = max(q_cover, clamp(q_a, 0.0, 1.0));
            // Auxiliary satellite particle orbiting the parent.
            if (auxiliaryAmount > 0.5) {
                float q_oang = q_t * 2.6 + q_h3.x * 6.2831853;
                vec2 q_opos = q_rpos + vec2(cos(q_oang), sin(q_oang))
                            * q_rsize * 2.3;
                float q_od = length(q_px - q_opos)
                           / max(q_rsize * 0.42, 0.5);
                if (q_od < 3.5) {
                    float q_oa = exp(-q_od * q_od * 2.6) * q_opacity
                               * auxiliaryAmount * 0.01;
                    q_light += q_rcol * q_oa * 1.2;
                    q_cover = max(q_cover, clamp(q_oa, 0.0, 1.0));
                }
            }
        }
    }
    return vec4(q_light, q_cover);
}
"""

STARDUST_PASS2 = r"""
// Pass 2: glow, floor reflection, composite over the layer.
vec4 aurea_main(vec2 uv) {
    vec4 q_p = textureLod(fxa, uv, 0.0);
    vec3 q_light = q_p.rgb;
    float q_cover = q_p.a;
    if (glowAmount > 0.5 && glowRadius > 0.5) {
        vec4 q_glow = fx_blur_tex(fxa, uv, glowRadius,
                                  ob_taps(quality));
        q_light += q_glow.rgb * glowAmount * 0.01 * 1.15;
        q_cover = max(q_cover, q_glow.a * glowAmount * 0.01 * 0.7);
    }
    if (reflectionAmount > 0.5) {
        float q_level = 0.84;
        vec2 q_mirror = vec2(uv.x, 2.0 * q_level - uv.y);
        if (q_mirror.y >= 0.0 && q_mirror.y <= 1.0 && uv.y > q_level) {
            vec4 q_refl = fx_blur_tex(fxa, q_mirror, 7.0, 12);
            float q_fade = exp(-(uv.y - q_level) * 5.5);
            q_light += q_refl.rgb * reflectionAmount * 0.01 * q_fade;
            q_cover = max(q_cover, q_refl.a * reflectionAmount * 0.01
                                   * q_fade);
        }
    }
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_bg = q_src.rgb * (1.0 - backgroundDim * 0.01);
    vec3 q_rgb = q_bg + q_light;
    float q_a = max(q_src.a, clamp(q_cover, 0.0, 1.0));
    return vec4(max(q_rgb, vec3(0.0)) * q_a, q_a);
}
"""

STARDUST = plug(
    "superluminal-stardust", "Superluminal Stardust", "superluminal",
    "Superluminal", "Superluminal Particles",
    "Modular particle approximation: shaped emitters incl. spline and "
    "text/mask layer alpha, replica copies, space deformers incl. black "
    "hole, over-life colour/size/opacity, turbulence, DOF, motion streaks "
    "and glow. Analytic particles, no node graph.",
    [
        E("emitterType", "Emitter Type",
          ["Sphere / Disc", "Point", "Box", "Grid", "Ring", "Spline Path",
           "Text & Mask (Layer Alpha)"], 0),
        I("particleCount", "Particle Count", 64, 8, 64),
        P("emitterPoint", "Emitter Position", [0.5, 0.52]),
        F("emitterSizeX", "Emitter Width (px)", 460, 0, 1600),
        F("emitterSizeY", "Emitter Height (px)", 320, 0, 1200),
        F("lifeDuration", "Particle Life (s)", 4.6, 0.4, 20),
        F("speed", "Speed (px/s)", 58, 0, 900),
        A("direction", "Direction", 0),
        F("spread", "Spread (%)", 72, 0, 100),
        F("swirlAmount", "Swirl / Orbit (%)", 46, 0, 150),
        F("forceGravity", "Gravity Force (px/s2)", -26, -700, 700),
        F("drag", "Drag (%)", 32, 0, 100),
        F("turbulenceAmount", "Turbulence Amount (%)", 52, 0, 150),
        F("turbulenceScale", "Turbulence Scale (px)", 190, 30, 800),
        E("replicaMode", "Replica Mode",
          ["Off", "Offset Copies", "Linear Array", "Grid",
           "Corners / Ring", "Mirror"], 1),
        I("replicaCount", "Replica Copies", 3, 1, 6),
        F("replicaSpacing", "Replica Spacing (px)", 84, 0, 600),
        E("deformerType", "Space Deformer",
          ["None", "Black Hole (attract as age)", "Sphere Push",
           "Box Contain", "Bend", "Twist", "Wave Map"], 0),
        F("deformerAmount", "Deformer Amount (%)", 52, 0, 150),
        P("deformerPoint", "Deformer Position", [0.5, 0.5]),
        F("deformerRadius", "Deformer Radius (px)", 280, 30, 1200),
        E("spriteType", "Particle Type",
          ["Soft Round", "Glow Star", "Cloud / Smoke", "Ring",
           "Spark Streak"], 0),
        F("particleSize", "Particle Size (px)", 10, 1, 90),
        F("sizeRandom", "Size Randomness (%)", 62, 0, 100),
        F("particleOpacity", "Particle Opacity (%)", 82, 0, 200),
        E("sizeOverLife", "Size Over Life",
          ["Grow then Shrink", "Constant", "Grow", "Shrink", "Pulse"], 0),
        E("opacityOverLife", "Opacity Over Life",
          ["Fade In-Out", "Constant", "Grow", "Shrink", "Pulse"], 0),
        E("paletteMode", "Colour Mode",
          ["Birth-Mid-Death Gradient", "Rainbow", "Mono Tint",
           "Layer Colours"], 0),
        C("colorBirth", "Colour at Birth", "#FFF3C4"),
        C("colorMid", "Colour Mid-Life", "#FF9A3C"),
        C("colorDeath", "Colour at Death", "#7A2BD8"),
        F("twinkleAmount", "Twinkle (%)", 38, 0, 100),
        F("motionBlur", "Motion Blur Streaks (%)", 42, 0, 150),
        F("dofAmount", "Depth of Field (%)", 48, 0, 150),
        F("auxiliaryAmount", "Auxiliary Particles (%)", 30, 0, 150),
        F("glowAmount", "Glow Amount (%)", 78, 0, 250),
        F("glowRadius", "Glow Radius (px)", 44, 0, 240),
        F("reflectionAmount", "Floor Reflection (%)", 20, 0, 120),
        F("backgroundDim", "Background Dim (%)", 38, 0, 92),
        I("seed", "Particle Seed", 5, 0, 999),
        E("quality", "Quality", QUALITY_OPTS, 2),
    ],
    [
        preset("Default"),
        preset("Galaxy Formation", emitterType=0, swirlAmount=95,
               speed=34, particleSize=8, colorBirth="#FFFFFF",
               colorMid="#7AC7FF", colorDeath="#3B2BD8",
               replicaMode=4, replicaCount=4, replicaSpacing=40,
               glowAmount=110),
        preset("Black Hole Feast", deformerType=1, deformerAmount=88,
               emitterType=4, emitterSizeX=640, emitterSizeY=440,
               speed=22, swirlAmount=70, lifeDuration=6.5,
               colorMid="#FF5A3C", colorDeath="#2B0A4A"),
        preset("Text Dissolve", emitterType=6, emitterSizeX=760,
               emitterSizeY=460, speed=95, direction=35,
               turbulenceAmount=80, particleSize=7,
               paletteMode=3, backgroundDim=15),
        preset("Smoke Volume", spriteType=2, particleSize=42,
               particleOpacity=34, speed=42,
               direction=0, turbulenceAmount=95, replicaMode=0,
               colorBirth="#F4E9DC", colorMid="#B9A58F",
               colorDeath="#4A4238", glowAmount=18, dofAmount=80),
        preset("Replica Grid HUD", emitterType=3, replicaMode=3,
               replicaCount=6, replicaSpacing=150, speed=12,
               spriteType=3, particleSize=12, colorBirth="#BFF6FF",
               colorMid="#2BD8C8", colorDeath="#1E5FD8",
               turbulenceAmount=8, swirlAmount=0),
        preset("Fireflies", emitterType=2, emitterSizeX=900,
               emitterSizeY=560, speed=26, twinkleAmount=88,
               particleSize=6, colorBirth="#FFF7B0",
               colorMid="#C8F04A", colorDeath="#2E7A3C",
               replicaMode=0, backgroundDim=55),
        preset("Ember Rise", emitterType=1, emitterPoint=[0.5, 0.86],
               speed=190, direction=0, spread=34, forceGravity=-60,
               turbulenceAmount=68, particleSize=7,
               colorBirth="#FFE9A8", colorMid="#FF7A26",
               colorDeath="#5A1408", motionBlur=70),
        preset("Rainbow Replica Ring", replicaMode=4, replicaCount=6,
               replicaSpacing=120, paletteMode=1, emitterType=4,
               speed=40, spriteType=1, glowAmount=105),
        preset("Spline Ribbon", emitterType=5, emitterSizeX=820,
               emitterSizeY=420, speed=30, particleSize=9,
               replicaMode=5, replicaCount=2, swirlAmount=12,
               colorBirth="#FFD6F2", colorMid="#FF5AC8",
               colorDeath="#5A2BD8"),
        preset("Twist Vortex", deformerType=5, deformerAmount=95,
               deformerRadius=420, emitterType=2, speed=48,
               swirlAmount=60, glowAmount=90),
        preset("Mirror Kaleidoscope", replicaMode=5, replicaCount=4,
               emitterType=0, paletteMode=1, swirlAmount=55,
               particleSize=9),
        preset("Starfield DOF", emitterType=2, emitterSizeX=1100,
               emitterSizeY=700, speed=14, dofAmount=120,
               particleSize=5, twinkleAmount=70, spriteType=1,
               colorBirth="#FFFFFF", colorMid="#BFD9FF",
               colorDeath="#4A6AD8", backgroundDim=62, replicaMode=0),
        preset("Spark Burst", spriteType=4, emitterType=1,
               speed=520, spread=100, lifeDuration=1.6, drag=55,
               motionBlur=110, particleSize=10, forceGravity=320,
               replicaMode=0, glowAmount=95),
    ],
    [(1.0, STARDUST_PASS1), (1.0, STARDUST_PASS2)],
    margin=220,
)

PLUGINS = [LOCKDOWN, NEAT, NEWTON, STARDUST]
