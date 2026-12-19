#!/usr/bin/env python3
"""Generator: Batch 3b (3D & Maps / Glitch / Retro & Mixed Media).

3DfyPro, Face 3D, GEOLayers 3 (panel+script), Datamosh 2, Dojo Glitch,
Matrix, CRT Emulator, LoFi, FredPelle VHScam, VHScam, Bleed, MXM.
Research notes: docs/research/scripts_b.md. Independent, from-scratch
counterparts; AI/tracking/codec originals are honest approximations,
stated in their descriptions. No Shadertoy code copied.
Run: python3 tools/batches/scripts_b.py
Writes plugins/<slug>/...; shared.glsl prepended to shader passes.
V3 PASS: complete original control sets first (documented missing
controls added), then visible_if-gated V3 extension sections;
90-160 functional params per shader, 14 presets, non-empty sets.
Also writes docs/aep/mine_scripts_b.json (AE matchNames: none
public for these script/panel tools, left null, never invented).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


def F(i, label, d, lo, hi):
    return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}


def I(i, label, d, lo, hi):
    return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}


def B(i, label, d=False):
    return {"id": i, "type": "bool", "label": label, "default": d}


def E(i, label, options, d=0):
    return {"id": i, "type": "enum", "label": label, "options": options, "default": d}


def C(i, label, d):
    return {"id": i, "type": "color", "label": label, "default": d}


def P(i, label, d):
    return {"id": i, "type": "point", "label": label, "default": d}


def A(i, label, d=0):
    return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}


def GR(i, label):
    return {"id": i, "type": "gradient", "label": label}


def LI(i, label):
    return {"id": i, "type": "layerImage", "label": label}


BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"]
QUALITY_OPTS = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]

# Common pro finish section (18 params, neutral defaults).
COMMON_PARAMS = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Grade: Tint G-M (%)", 0, -100, 100),
    F("bloomAmount", "Finish Bloom (%)", 0, 0, 300),
    F("bloomRadius", "Finish Bloom Radius (px)", 36, 0, 300),
    F("bloomThreshold", "Finish Bloom Threshold (%)", 60, 0, 100),
    F("grainAmount", "Film Grain (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
    B("grainAnimated", "Animated Grain", True),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteRadius", "Vignette Radius (%)", 68, 5, 150),
    F("vignetteSoftness", "Vignette Softness (%)", 45, 0, 100),
    E("masterBlendMode", "Master Blend Mode", BLEND_OPTS, 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

OWN_COMMON = r"""
float sb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int sb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
vec2 sb_mirror_uv(vec2 q_uv) {
    vec2 q_w = mod(q_uv, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
// RGB <-> YIQ (NTSC). Chroma lives in I/Q so it can be smeared/delayed
// while luma stays sharp: the core of composite/VHS looks.
vec3 sb_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 sb_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
// 7-segment digit, q_p in cell space 0..1, returns coverage.
float sb_seg_digit(vec2 q_p, float q_digit) {
    int q_d = int(floor(q_digit + 0.5));
    float q_a = 1.0; float q_b = 1.0; float q_c = 1.0; float q_dd = 1.0;
    float q_e = 1.0; float q_f = 1.0; float q_g = 1.0;
    if (q_d == 0) { q_g = 0.0; }
    else if (q_d == 1) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 2) { q_c = 0.0; q_f = 0.0; }
    else if (q_d == 3) { q_e = 0.0; q_f = 0.0; }
    else if (q_d == 4) { q_a = 0.0; q_dd = 0.0; q_e = 0.0; }
    else if (q_d == 5) { q_b = 0.0; q_e = 0.0; }
    else if (q_d == 6) { q_b = 0.0; }
    else if (q_d == 7) { q_dd = 0.0; q_e = 0.0; q_f = 0.0; q_g = 0.0; }
    else if (q_d == 9) { q_e = 0.0; }
    float q_t = 0.16;
    float q_hseg = step(abs(q_p.x - 0.5), 0.42);
    float q_vseg = step(abs(q_p.y - 0.25), 0.25) + step(abs(q_p.y - 0.75), 0.25);
    float q_cov = 0.0;
    q_cov = max(q_cov, q_a * q_hseg * step(abs(q_p.y - 0.06), q_t * 0.5));
    q_cov = max(q_cov, q_g * q_hseg * step(abs(q_p.y - 0.5), q_t * 0.5));
    q_cov = max(q_cov, q_dd * q_hseg * step(abs(q_p.y - 0.94), q_t * 0.5));
    q_cov = max(q_cov, q_f * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_b * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.25), 0.25));
    q_cov = max(q_cov, q_e * step(abs(q_p.x - 0.08), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    q_cov = max(q_cov, q_c * step(abs(q_p.x - 0.92), q_t * 0.5) * step(abs(q_p.y - 0.75), 0.25));
    return q_cov * step(0.0, q_vseg);
}
"""

OWN_FINISH = r"""
vec4 sb_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5 && bloomRadius > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec4 q_b = fx_bright(q_eff, q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 5.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22, 1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = sb_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = sb_hue(q_c.rgb, gradeHue);
    if (grainAmount > 0.5) {
        float q_gt = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + vec2(q_gt * 17.31, q_gt * 9.17)) - 0.5;
        q_c.rgb += vec3(q_g) * (grainAmount * 0.01) * 0.35 * max(q_c.a, 0.15);
    }
    if (vignetteAmount > 0.5) {
        float q_d = length((q_uv - vec2(0.5)) * vec2(1.0, aurea.region.z / max(aurea.region.w, 1.0))) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_s = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(q_r - q_s, q_r + q_s, q_d) * (vignetteAmount * 0.01);
    }
    vec4 q_out = fx_out(q_c);
    vec4 q_comp = fx_composite(q_out, q_src, sb_blend_mode(masterBlendMode));
    return mix(q_src, q_comp, clamp(masterMix * 0.01, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) { return sb_finish(sb_effect_main(uv), uv); }
"""

PLUGINS = []


def plugin(slug, vendor_disp, vendor_slug, name, category, summary,
           params, presets, passes, margin=128, uses=None):
    PLUGINS.append({
        "slug": slug, "vendor_disp": vendor_disp, "vendor_slug": vendor_slug,
        "name": name, "category": category, "summary": summary,
        "core": params, "params": params + COMMON_PARAMS,
        "presets": presets,
        "passes": passes, "margin": margin, "uses": uses or [],
    })


def presets(*items):
    """items: (id, name, set-dict). Default preset is added by the writer
    with every param default listed (app rejects empty sets)."""
    return [{"id": i, "name": n, "set": s} for i, n, s in items]


# ============================================================ 3DfyPro
# Original: one-click 2D scene -> 3D camera, layers placed in 3D space,
# auto-scaled to camera, Room Size slider, realistic camera shake.
# Here: the layer becomes a perspective room (back wall + stretched
# floor/ceiling/side walls) with pseudo-depth parallax and an animated
# camera, so a flat scene gains real depth cues in one effect.
plugin(
    "3dfypro", "FXHaven", "fxhaven", "3DfyPro", "FXHaven 3D",
    "Turns a flat layer into a 3D room: back wall, stretched floor, ceiling "
    "and side walls, pseudo-depth parallax, animated camera orbit, dolly "
    "and realistic shake, depth fog and depth of field. Shader "
    "approximation of the scene tool; it does not move other layers.",
    [
        F("roomSize", "Room Size (%)", 55, 0, 100),
        F("roomDepth", "Room Depth (%)", 65, 0, 200),
        F("cameraZoom", "Camera Zoom (%)", 100, 40, 250),
        P("cameraCenter", "Camera Center", [0.5, 0.5]),
        F("orbitYaw", "Camera Orbit Yaw (deg)", 0, -60, 60),
        F("orbitPitch", "Camera Orbit Pitch (deg)", 0, -45, 45),
        F("dollyAmount", "Dolly In/Out (%)", 0, -100, 100),
        B("autoOrbit", "Auto Orbit Animation", True),
        F("orbitSpeed", "Orbit Speed (Hz)", 0.08, 0, 2),
        F("orbitRange", "Orbit Range (deg)", 14, 0, 60),
        F("shakeAmount", "Camera Shake (%)", 18, 0, 100),
        F("shakeSpeed", "Shake Speed (Hz)", 1.6, 0, 12),
        F("shakeSmoothness", "Shake Smoothness (%)", 70, 0, 100),
        E("depthSource", "Depth Source",
          ["Luminance", "Blur Difference", "Radial", "Alpha", "Mixed"], 4),
        F("parallaxAmount", "Parallax Amount (px)", 46, 0, 300),
        F("depthContrast", "Depth Contrast (%)", 120, 20, 300),
        F("depthGamma", "Depth Gamma", 1.0, 0.3, 3),
        B("invertDepth", "Invert Depth"),
        F("floorAmount", "Floor Amount (%)", 80, 0, 150),
        F("ceilingAmount", "Ceiling Amount (%)", 55, 0, 150),
        F("wallAmount", "Side Walls (%)", 75, 0, 150),
        F("wallStretch", "Wall Stretch (%)", 100, 20, 300),
        F("wallDarken", "Wall Shading (%)", 42, 0, 100),
        F("floorReflection", "Floor Reflection (%)", 22, 0, 100),
        F("fogAmount", "Depth Fog (%)", 16, 0, 100),
        C("fogColor", "Fog Color", "#10141C"),
        F("fogNear", "Fog Near (%)", 35, 0, 100),
        F("fogFar", "Fog Far (%)", 95, 0, 150),
        F("dofAmount", "Depth Of Field (%)", 25, 0, 100),
        F("focusDepth", "Focus Depth (%)", 55, 0, 100),
        F("focusRange", "Focus Range (%)", 30, 1, 100),
        F("edgeStretch", "Edge Stretch (%)", 60, 0, 100),
        E("edgeMode", "Outside Room",
          ["Extend Edge Pixels", "Mirror", "Darken", "Transparent"], 0),
        F("lightAmount", "Room Light (%)", 30, 0, 150),
        P("lightPosition", "Light Position", [0.5, 0.28]),
        C("lightColor", "Light Color", "#FFE9C9"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    presets(
        ("default", "Default Room", {"roomSize": 55, "shakeAmount": 18}),
        ("gentle-parallax", "Gentle Parallax",
         {"roomDepth": 30, "parallaxAmount": 70, "shakeAmount": 0, "dofAmount": 10}),
        ("deep-room", "Deep Room",
         {"roomSize": 78, "roomDepth": 120, "wallDarken": 58, "fogAmount": 30}),
        ("orbit-showcase", "Orbit Showcase",
         {"orbitRange": 30, "orbitSpeed": 0.14, "parallaxAmount": 80, "dofAmount": 40}),
        ("handheld-doc", "Handheld Documentary",
         {"shakeAmount": 55, "shakeSpeed": 2.4, "autoOrbit": False, "roomDepth": 40}),
        ("dolly-push", "Dolly Push-In",
         {"dollyAmount": 55, "cameraZoom": 128, "orbitRange": 6, "dofAmount": 45}),
        ("mirror-floor", "Mirror Floor Stage",
         {"floorReflection": 75, "floorAmount": 110, "ceilingAmount": 20, "lightAmount": 55}),
        ("foggy-depth", "Foggy Depth",
         {"fogAmount": 55, "fogColor": "#1A2433", "depthContrast": 150, "parallaxAmount": 65}),
        ("tilt-shift", "Tilt-Shift Miniature",
         {"dofAmount": 80, "focusRange": 14, "gradeSaturation": 130, "orbitPitch": -18}),
        ("wide-room", "Wide Room",
         {"roomSize": 30, "cameraZoom": 82, "wallAmount": 110, "orbitRange": 20}),
        ("dark-stage", "Dark Stage",
         {"wallDarken": 78, "lightAmount": 70, "fogAmount": 35, "vignetteAmount": 45}),
        ("photo-parallax", "Photo Parallax",
         {"roomDepth": 18, "wallAmount": 0, "floorAmount": 0, "ceilingAmount": 0,
          "parallaxAmount": 90, "shakeAmount": 0}),
        ("storm-shake", "Storm Shake",
         {"shakeAmount": 90, "shakeSpeed": 3.2, "shakeSmoothness": 35, "orbitRange": 22}),
        ("clean-3d", "Clean 3D",
         {"shakeAmount": 0, "fogAmount": 0, "dofAmount": 0, "wallDarken": 25,
          "gradeSaturation": 108}),
    ),
    [(1.0, r"""
float fy_depth(vec2 uv) {
    vec4 blur = fx_blur_src(uv, 26.0, 16);
    vec4 sharp = fx_src(uv);
    int mode = int(floor(depthSource + 0.5));
    float lum = fx_luma(fx_straight(blur).rgb);
    float detail = clamp(abs(fx_luma(fx_straight(sharp).rgb) - lum) * 3.0, 0.0, 1.0);
    float radial = 1.0 - clamp(length(uv - cameraCenter) * 1.5, 0.0, 1.0);
    float d = lum;
    if (mode == 1) d = detail;
    else if (mode == 2) d = radial;
    else if (mode == 3) d = blur.a;
    else if (mode == 4) d = clamp(lum * 0.55 + radial * 0.3 + detail * 0.35, 0.0, 1.0);
    d = pow(clamp(d, 0.0, 1.0), depthGamma);
    d = clamp((d - 0.5) * (depthContrast * 0.01) + 0.5, 0.0, 1.0);
    if (invertDepth > 0.5) d = 1.0 - d;
    return d;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float yaw = orbitYaw;
    float pitch = orbitPitch;
    if (autoOrbit > 0.5) {
        yaw += sin(t * orbitSpeed * 6.2831853) * orbitRange;
        pitch += cos(t * orbitSpeed * 6.2831853 * 0.83) * orbitRange * 0.45;
    }
    // Realistic handheld shake: layered smooth noise, not white jitter.
    float shT = t * shakeSpeed;
    float shAmt = shakeAmount * 0.01;
    float shSm = mix(0.35, 1.0, shakeSmoothness * 0.01);
    vec2 shake = vec2(
        fx_noise(vec2(shT * shSm, seed * 0.37)) - 0.5
            + (fx_noise(vec2(shT * 2.7, seed * 0.91)) - 0.5) * 0.35,
        fx_noise(vec2(seed * 0.53, shT * shSm * 0.9)) - 0.5
            + (fx_noise(vec2(seed * 1.13, shT * 3.1)) - 0.5) * 0.35);
    shake *= shAmt * 0.045;
    float zoom = (cameraZoom * 0.01) * (1.0 + dollyAmount * 0.004);
    vec2 cam = (uv - cameraCenter) / max(zoom, 0.05) + cameraCenter + shake;
    cam.x += yaw * 0.0016;
    cam.y += pitch * 0.0016;
    // Room geometry: back wall is an inset rect; outside it the image is
    // stretched along the wall direction (floor/ceiling/sides).
    float inset = roomSize * 0.01 * 0.34 * (0.4 + roomDepth * 0.01);
    vec2 lo = vec2(inset * (wallAmount * 0.01), inset * (ceilingAmount * 0.01));
    vec2 hi = vec2(1.0 - inset * (wallAmount * 0.01),
                   1.0 - inset * (floorAmount * 0.01));
    vec2 backUv = (cam - lo) / max(hi - lo, vec2(0.05));
    float inBack = step(lo.x, cam.x) * step(cam.x, hi.x)
                 * step(lo.y, cam.y) * step(cam.y, hi.y);
    vec2 wallUv = backUv;
    float wallShade = 1.0;
    float stretch = wallStretch * 0.01;
    if (cam.y > hi.y) {           // floor: stretch downward, optional mirror
        float k = (cam.y - hi.y) / max(1.0 - hi.y, 0.01);
        wallUv = vec2(backUv.x, 1.0 - k * 0.22 * stretch);
        if (floorReflection > 0.5) {
            vec2 refl = vec2(backUv.x, 1.0 + k * 0.55);
            wallUv = mix(wallUv, refl, floorReflection * 0.01);
        }
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.8;
    } else if (cam.y < lo.y) {    // ceiling
        float k = (lo.y - cam.y) / max(lo.y, 0.01);
        wallUv = vec2(backUv.x, k * 0.22 * stretch);
        wallShade = 1.0 - k * (wallDarken * 0.01);
    } else if (cam.x < lo.x) {    // left wall
        float k = (lo.x - cam.x) / max(lo.x, 0.01);
        wallUv = vec2(k * 0.22 * stretch, backUv.y);
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.9;
    } else if (cam.x > hi.x) {    // right wall
        float k = (cam.x - hi.x) / max(1.0 - hi.x, 0.01);
        wallUv = vec2(1.0 - k * 0.22 * stretch, backUv.y);
        wallShade = 1.0 - k * (wallDarken * 0.01) * 0.9;
    }
    vec2 sceneUv = mix(wallUv, backUv, inBack);
    // Pseudo-depth parallax inside the room.
    float depth = fy_depth(clamp(sceneUv, 0.0, 1.0));
    vec2 par = vec2(yaw, -pitch) * 0.01 * (parallaxAmount / 46.0) * 0.012;
    sceneUv += par * (depth - 0.5) * 2.0;
    sceneUv += shake * (depth - 0.3) * 0.6;
    int emode = int(floor(edgeMode + 0.5));
    vec2 sampleUv = sceneUv;
    if (emode == 0) sampleUv = clamp(sceneUv, vec2(0.001), vec2(0.999));
    else if (emode == 1) sampleUv = sb_mirror_uv(sceneUv);
    vec4 col = fx_src(sampleUv);
    if (emode == 2) col.rgb *= mix(0.25, 1.0, sb_inside(sceneUv));
    if (emode == 3) col *= sb_inside(sceneUv);
    vec4 straight = fx_straight(col);
    straight.rgb *= mix(1.0, wallShade, 1.0 - inBack);
    // Edge stretch softens the wall/back seam.
    float seam = smoothstep(0.0, 0.02 + edgeStretch * 0.0006,
        min(min(abs(cam.x - lo.x), abs(cam.x - hi.x)),
            min(abs(cam.y - lo.y), abs(cam.y - hi.y))));
    straight.rgb *= mix(0.82, 1.0, seam);
    // Room light falloff + depth fog; pack depth in alpha for the DOF pass
    // is not possible (alpha is the layer's), so fog is applied here and
    // DOF in pass 2 re-derives depth from luminance.
    float lightD = length(uv - lightPosition);
    straight.rgb += lightColor.rgb * (lightAmount * 0.01) * 0.22
                  * exp(-lightD * lightD * 3.5) * straight.a;
    float fogK = smoothstep(fogNear * 0.01, max(fogFar * 0.01, fogNear * 0.01 + 0.01),
                            1.0 - depth) * (fogAmount * 0.01);
    straight.rgb = mix(straight.rgb, fogColor.rgb, clamp(fogK, 0.0, 1.0));
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 sharp = textureLod(fxa, uv, 0.0);
    if (dofAmount < 0.5) return sharp;
    float depth = clamp(fx_luma(fx_straight(sharp).rgb) * 0.7
                        + (1.0 - clamp(length(uv - cameraCenter) * 1.4, 0.0, 1.0)) * 0.3,
                        0.0, 1.0);
    float coc = clamp(abs(depth - focusDepth * 0.01)
                      / max(focusRange * 0.01, 0.02), 0.0, 1.0);
    vec4 blurred = fx_blur_tex(fxa, uv, 4.0 + coc * 26.0, 32);
    return mix(sharp, blurred, coc * (dofAmount * 0.01));
}
""")],
    margin=320,
)

# ============================================================ Face 3D
# Original: AI photo -> animatable 3D portrait (depth map, mesh, relight,
# background removal). Here: analytic face-oval depth + image depth,
# parallax head turn, normal relighting, depth background separation.
plugin(
    "face-3d", "Nataworkstudio", "nataworkstudio", "Face 3D", "Natawork 3D",
    "Brings a portrait photo to life: face-oval depth model plus image "
    "depth, parallax head turn and nod, normal-based relighting with "
    "key/fill/rim, background separation and depth/normal views. Shader "
    "approximation with no AI model and no mesh.",
    [
        P("faceCenter", "Face Center", [0.5, 0.42]),
        F("faceWidth", "Face Width (%)", 46, 10, 100),
        F("faceHeight", "Face Height (%)", 62, 10, 120),
        F("headTurn", "Head Turn (deg)", 0, -45, 45),
        F("headNod", "Head Nod (deg)", 0, -35, 35),
        F("headTilt", "Head Tilt (deg)", 0, -30, 30),
        B("autoAnimate", "Auto Animate Head", True),
        F("animateSpeed", "Animate Speed (Hz)", 0.12, 0, 2),
        F("animateRange", "Animate Range (deg)", 12, 0, 40),
        F("depthAmount", "Depth Amount (%)", 80, 0, 200),
        E("depthMode", "Depth Mode",
          ["Face Model", "Image Depth", "Model + Image", "Luminance"], 2),
        F("depthContrast", "Depth Contrast (%)", 115, 20, 300),
        F("noseHeight", "Nose Height (%)", 70, 0, 200),
        F("cheekHeight", "Cheek Height (%)", 45, 0, 200),
        F("browHeight", "Brow Height (%)", 35, 0, 200),
        F("chinHeight", "Chin Height (%)", 30, 0, 200),
        F("parallaxAmount", "Parallax Amount (px)", 60, 0, 300),
        F("edgeSoftness", "Edge Softness (%)", 40, 0, 100),
        F("backgroundBlur", "Background Blur (px)", 18, 0, 120),
        F("backgroundDarken", "Background Darken (%)", 25, 0, 100),
        F("backgroundSaturation", "Background Saturation (%)", 70, 0, 200),
        B("removeBackground", "Remove Background"),
        F("relightAmount", "Relight Amount (%)", 45, 0, 150),
        P("keyLightPosition", "Key Light Position", [0.72, 0.3]),
        C("keyLightColor", "Key Light Color", "#FFE7C4"),
        F("keyIntensity", "Key Intensity (%)", 80, 0, 250),
        C("fillLightColor", "Fill Light Color", "#B9D2FF"),
        F("fillIntensity", "Fill Intensity (%)", 35, 0, 200),
        C("rimLightColor", "Rim Light Color", "#FFFFFF"),
        F("rimIntensity", "Rim Intensity (%)", 40, 0, 250),
        F("specularAmount", "Specular (%)", 25, 0, 150),
        F("specularSharpness", "Specular Sharpness", 28, 2, 128),
        F("skinSmooth", "Skin Smooth (%)", 20, 0, 100),
        F("eyeSparkle", "Eye Sparkle (%)", 30, 0, 150),
        E("viewMode", "View",
          ["Result", "Depth Map", "Normals", "Split Compare"], 0),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 3, 0, 999),
    ],
    presets(
        ("default", "Living Portrait", {"headTurn": 0, "relightAmount": 45}),
        ("look-left", "Look Left", {"headTurn": -26, "autoAnimate": False, "headTilt": -6, "rimIntensity": 85}),
        ("look-right", "Look Right", {"headTurn": 26, "autoAnimate": False, "headTilt": 6, "relightAmount": 75}),
        ("gentle-sway", "Gentle Sway",
         {"animateRange": 7, "animateSpeed": 0.07, "parallaxAmount": 45}),
        ("studio-relight", "Studio Relight",
         {"relightAmount": 95, "keyIntensity": 130, "fillIntensity": 55, "rimIntensity": 80}),
        ("golden-hour", "Golden Hour",
         {"keyLightColor": "#FFB066", "keyIntensity": 140, "fillLightColor": "#7A86FF",
          "gradeTemperature": 35, "backgroundDarken": 40}),
        ("noir-portrait", "Noir Portrait",
         {"keyIntensity": 160, "fillIntensity": 8, "gradeSaturation": 35,
          "backgroundDarken": 70, "vignetteAmount": 55}),
        ("cutout", "Background Cutout",
         {"removeBackground": True, "edgeSoftness": 25, "animateRange": 16}),
        ("dreamy-bg", "Dreamy Background",
         {"backgroundBlur": 55, "backgroundSaturation": 130, "bloomAmount": 35}),
        ("sculpted", "Sculpted Features",
         {"noseHeight": 130, "cheekHeight": 95, "browHeight": 80, "depthAmount": 130}),
        ("depth-view", "Depth Map View", {"viewMode": 1}),
        ("normal-view", "Normals View", {"viewMode": 2}),
        ("beauty", "Beauty Retouch",
         {"skinSmooth": 65, "eyeSparkle": 80, "relightAmount": 60, "gradeSaturation": 112}),
        ("dramatic-turn", "Dramatic Turn",
         {"animateRange": 30, "animateSpeed": 0.2, "parallaxAmount": 110, "rimIntensity": 110}),
    ),
    [(0.5, r"""
// Pass 1 (half res): blurred base for skin smoothing / background / depth.
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 14.0, 32);
}
"""),
     (1.0, r"""
float fc_face_depth(vec2 uv) {
    vec2 q = (uv - faceCenter) / vec2(faceWidth * 0.005, faceHeight * 0.005);
    float oval = clamp(1.0 - dot(q, q), 0.0, 1.0);
    float dome = sqrt(oval);
    // Analytic facial features in face-local space (y down, centre 0,0).
    float nose = exp(-pow(length((q - vec2(0.0, 0.08)) * vec2(2.6, 1.5)), 2.0))
               * (noseHeight * 0.01) * 0.35;
    float cheekL = exp(-pow(length((q - vec2(-0.42, 0.12)) * 2.2), 2.0));
    float cheekR = exp(-pow(length((q - vec2(0.42, 0.12)) * 2.2), 2.0));
    float cheeks = (cheekL + cheekR) * (cheekHeight * 0.01) * 0.18;
    float brow = exp(-pow((q.y + 0.38) * 4.5, 2.0)) * exp(-pow(q.x * 1.1, 2.0))
               * (browHeight * 0.01) * 0.14;
    float chin = exp(-pow(length((q - vec2(0.0, 0.82)) * vec2(2.4, 2.8)), 2.0))
               * (chinHeight * 0.01) * 0.16;
    float eyeL = exp(-pow(length((q - vec2(-0.34, -0.22)) * 3.4), 2.0));
    float eyeR = exp(-pow(length((q - vec2(0.34, -0.22)) * 3.4), 2.0));
    float sockets = (eyeL + eyeR) * -0.10;
    float model = clamp(dome * 0.72 + nose + cheeks + brow + chin + sockets,
                        0.0, 1.25);
    vec4 blur = textureLod(fxa, uv, 0.0);
    float img = fx_luma(fx_straight(blur).rgb);
    int mode = int(floor(depthMode + 0.5));
    float d = model;
    if (mode == 1) d = img;
    else if (mode == 2) d = clamp(model * 0.75 + img * 0.4, 0.0, 1.25);
    else if (mode == 3) d = img * dome + (1.0 - dome) * 0.15;
    d = clamp((d - 0.45) * (depthContrast * 0.01) + 0.45, 0.0, 1.25);
    return d * (depthAmount * 0.01);
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float turn = headTurn;
    float nod = headNod;
    if (autoAnimate > 0.5) {
        turn += sin(t * animateSpeed * 6.2831853 + seed * 0.13) * animateRange;
        nod += cos(t * animateSpeed * 6.2831853 * 0.77) * animateRange * 0.45;
    }
    vec2 tiltUv = faceCenter + fx_rot(uv - faceCenter, -headTilt * 0.0174533);
    float depth = fc_face_depth(tiltUv);
    vec2 e = fx_uv(vec2(3.0, 3.0));
    float dL = fc_face_depth(tiltUv - vec2(e.x, 0.0));
    float dR = fc_face_depth(tiltUv + vec2(e.x, 0.0));
    float dU = fc_face_depth(tiltUv - vec2(0.0, e.y));
    float dD = fc_face_depth(tiltUv + vec2(0.0, e.y));
    vec3 normal = normalize(vec3((dL - dR) * 2.4, (dU - dD) * 2.4, 1.0));
    // Parallax head turn: nearer surface (nose) shifts most.
    vec2 shift = vec2(turn, nod) * 0.01 * (parallaxAmount / 60.0) * 0.016;
    vec2 sampleUv = tiltUv - shift * depth;
    // Face mask from the oval for background separation.
    vec2 q = (tiltUv - faceCenter) / vec2(faceWidth * 0.005, faceHeight * 0.005);
    float faceMask = smoothstep(1.05, 1.05 - 0.25 - edgeSoftness * 0.006,
                                dot(q, q));
    vec4 sharp = fx_src(sampleUv);
    vec4 soft = textureLod(fxa, sampleUv, 0.0);
    vec4 face = mix(sharp, soft, clamp(skinSmooth * 0.01, 0.0, 1.0) * faceMask);
    vec4 bg = fx_blur_src(sampleUv, max(backgroundBlur, 0.5), 32);
    vec4 bgS = fx_straight(bg);
    bgS.rgb = sb_sat(bgS.rgb, backgroundSaturation * 0.01)
            * (1.0 - backgroundDarken * 0.01);
    bg = fx_out(bgS);
    vec4 col = mix(bg, face, faceMask);
    if (removeBackground > 0.5) {
        vec4 fs = fx_straight(face);
        col = fx_out(vec4(fs.rgb, fs.a * faceMask));
    }
    vec4 straight = fx_straight(col);
    // Normal relighting: key + fill + rim + specular, face area only.
    vec2 keyDir2 = normalize(keyLightPosition - faceCenter + vec2(0.001));
    vec3 keyDir = normalize(vec3(keyDir2.x, keyDir2.y, 0.85));
    vec3 fillDir = normalize(vec3(-keyDir2.x, 0.25, 0.9));
    float keyDiff = clamp(dot(normal, keyDir), 0.0, 1.0);
    float fillDiff = clamp(dot(normal, fillDir), 0.0, 1.0);
    float rim = pow(1.0 - clamp(normal.z, 0.0, 1.0), 2.2);
    vec3 halfVec = normalize(keyDir + vec3(0.0, 0.0, 1.0));
    float spec = pow(clamp(dot(normal, halfVec), 0.0, 1.0),
                     max(specularSharpness, 1.0));
    float relightK = (relightAmount * 0.01) * faceMask;
    vec3 lit = straight.rgb * (0.55 + 0.45 * keyDiff);
    lit += keyLightColor.rgb * keyDiff * (keyIntensity * 0.01) * 0.28 * straight.a;
    lit += fillLightColor.rgb * fillDiff * (fillIntensity * 0.01) * 0.18 * straight.a;
    lit += rimLightColor.rgb * rim * (rimIntensity * 0.01) * 0.35 * straight.a;
    lit += keyLightColor.rgb * spec * (specularAmount * 0.01) * 0.4 * straight.a;
    // Eye sparkle: brighten the eye band highlights.
    float eyeBand = exp(-pow((q.y + 0.22) * 5.0, 2.0)) * faceMask;
    lit += vec3(1.0) * eyeBand * smoothstep(0.55, 0.95, fx_luma(straight.rgb))
         * (eyeSparkle * 0.01) * 0.25;
    straight.rgb = mix(straight.rgb, lit, clamp(relightK, 0.0, 1.0));
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        float dv = clamp(depth, 0.0, 1.0);
        straight = vec4(vec3(dv), 1.0);
    } else if (view == 2) {
        straight = vec4(normal * 0.5 + 0.5, 1.0);
    } else if (view == 3 && uv.x > 0.5) {
        straight = fx_straight(fx_src(uv));
    }
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=256,
)


# ============================================================ Datamosh 2
# Original: 60+ marker-driven algorithms (Default/Zoom/Random Blocks/
# Spatial/Average/Mirror/Sin-Cos/Sweep/Experimental), I-frame removal,
# hijack/swap motion, Mosh Maps, Intensity/Acceleration/Blend/Threshold.
# Here: history feedback advected by a block-grid motion field whose
# pattern follows the chosen algorithm family; Mosh Map is a layerImage.
plugin(
    "datamosh-2", "Studio Autodidact", "studio-autodidact", "Datamosh 2",
    "Studio Autodidact",
    "Codec-style datamoshing: previous frames smear through block motion "
    "fields (Default, Zoom, Random Blocks, Spatial, Average, Mirror, "
    "Sin/Cos, Sweep, Swap), with Intensity, Acceleration, Blend and "
    "Threshold, Mosh Map layer control and macroblock artefacts.",
    [
        E("algorithm", "Algorithm",
          [
           "Multiply", "Add to X and Y", "Move Vertical",
           "Move Horizontal", "Zoom", "Zoom Sin",
           "Shear", "Random Blocks 1", "Random Blocks 2",
           "Random Blocks 3", "Random Blocks 4", "Multiply by X",
           "Multiply by X no Y", "Multiply by Y", "Multiply by Y no X",
           "Multiply by Inverse X", "Multiply by Inverse X no Y", "Multiply by Inverse Y",
           "Multiply by Inverse Y no X", "Multiply by X&Y", "Multiply by Inverse X&Y",
           "Multiply by X & Inverse Y", "Multiply by Y & Inverse X", "Average X and Y",
           "Average Previous 3", "Average Previous 5", "Average Previous 10",
           "Average Previous 15", "Average 1 Neighbors", "Average 2 Neighbors",
           "Average 3 Neighbors", "Average 4 Neighbors", "Add Previous 3",
           "Add Previous 5", "Add Previous 10", "Mirror",
           "Mirror Left", "Mirror Right", "Mirror Top",
           "Mirror Bottom", "Sweep Horizontal", "Sweep Horizontal Opposite",
           "Sweep Vertical", "Sweep Vertical Opposite", "Middle Sin X",
           "Middle Sin X no Y", "Middle Sin Y", "Middle Sin Y no X",
           "Oscillate Sin X", "Oscillate Sin Y", "Right Horizontal Sin Tapered V1",
           "Right Horizontal Sin Tapered V2", "Right Horizontal Sin Tapered V3", "Cos X & Sin Y",
           "Sin X & Cos Y", "Swap",
          ], 0),
        F("intensity", "Intensity (%)", 65, 0, 200),
        F("acceleration", "Acceleration (%)", 40, 0, 200),
        F("blend", "Blend (%)", 55, 0, 100),
        F("threshold", "Threshold (%)", 18, 0, 100),
        F("blockSize", "Block Size (px)", 16, 4, 128),
        F("motionScale", "Motion Scale (%)", 100, 0, 400),
        A("motionAngle", "Motion Angle", 0),
        F("zoomCenterX", "Zoom Center X (%)", 50, 0, 100),
        F("zoomCenterY", "Zoom Center Y (%)", 50, 0, 100),
        F("feedbackDecay", "Feedback Decay (%)", 88, 0, 100),
        F("refreshRate", "I-Frame Refresh (Hz)", 0.5, 0, 10),
        F("refreshAmount", "Refresh Amount (%)", 70, 0, 100),
        LI("moshMap", "Mosh Map Layer"),
        F("moshMapAmount", "Mosh Map Amount (%)", 80, 0, 200),
        E("moshMapChannel", "Mosh Map Channel",
          ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
        B("invertMoshMap", "Invert Mosh Map"),
        F("chromaSmear", "Chroma Smear (%)", 45, 0, 200),
        F("lumaSmear", "Luma Smear (%)", 100, 0, 200),
        F("blockJitter", "Block Jitter (%)", 30, 0, 100),
        F("errorBlocks", "Error Blocks (%)", 22, 0, 100),
        F("colorShift", "Color Shift (%)", 18, 0, 100),
        F("rgbSplit", "RGB Split (px)", 4, 0, 60),
        F("scanlineTear", "Scanline Tear (%)", 15, 0, 100),
        F("pixelSortAmount", "Pixel Sort (%)", 0, 0, 100),
        E("sortDirection", "Sort Direction",
          ["Right", "Left", "Down", "Up"], 0),
        F("sortThreshold", "Sort Threshold (%)", 55, 0, 100),
        F("freezeAmount", "Freeze Frames (%)", 0, 0, 100),
        F("timeStutter", "Time Stutter (%)", 0, 0, 100),
        B("hijackMotion", "Hijack Motion"),
        F("swapAmount", "Swap Amount (%)", 50, 0, 100),
        F("edgeBleed", "Edge Bleed (%)", 35, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 11, 0, 999),
    ],
    presets(
        ("default", "Classic Mosh", {"intensity": 65, "blend": 55}),
        ("heavy-melt", "Heavy Melt",
         {"intensity": 140, "feedbackDecay": 96, "blend": 80, "blockSize": 24}),
        ("zoom-bloom", "Zoom Bloom",
         {"algorithm": 4, "intensity": 110, "acceleration": 80, "chromaSmear": 80}),
        ("zoom-collapse", "Zoom Collapse",
         {"algorithm": 5, "intensity": 120, "feedbackDecay": 94}),
        ("random-blocks", "Random Blocks",
         {"algorithm": 8, "blockSize": 32, "blockJitter": 80, "errorBlocks": 55}),
        ("spatial-drift", "Spatial Drift",
         {"algorithm": 19, "intensity": 80, "motionScale": 160}),
        ("average-soup", "Average Soup",
         {"algorithm": 26, "blend": 85, "feedbackDecay": 97, "refreshRate": 0.2}),
        ("mirror-mosh", "Mirror Mosh",
         {"algorithm": 35, "intensity": 90, "chromaSmear": 70}),
        ("sine-wave", "Sine Wave",
         {"algorithm": 53, "intensity": 100, "scanlineTear": 45}),
        ("sweep-smear", "Sweep Smear",
         {"algorithm": 40, "intensity": 130, "motionScale": 200}),
        ("hijack-swap", "Hijack Swap",
         {"algorithm": 55, "hijackMotion": True, "swapAmount": 85, "intensity": 100}),
        ("pixel-sort", "Pixel Sort Melt",
         {"pixelSortAmount": 75, "sortThreshold": 45, "intensity": 40, "blend": 40}),
        ("subtle-codec", "Subtle Codec",
         {"intensity": 30, "blend": 35, "errorBlocks": 8, "threshold": 35}),
        ("broken-stream", "Broken Stream",
         {"algorithm": 10, "errorBlocks": 80, "freezeAmount": 45,
          "timeStutter": 50, "rgbSplit": 14, "refreshRate": 1.2}),
    ),
    [(1.0, r"""
vec2 dm_field(vec2 uv, vec2 blockId, float t) {
    // 56 named algorithms (documented families): Default 0-3, Zoom 4-6,
    // Random Blocks 7-10, Spatial 11-22, Average 23-34, Mirror 35-39,
    // Sweep 40-43, Sin/Cos 44-54, Experimental Swap 55. Each variant
    // changes axis mask, sign, scale or waveform of its family field.
    int algo = int(floor(algorithm + 0.5));
    vec2 center = vec2(zoomCenterX, zoomCenterY) * 0.01;
    float rnd = fx_hash(blockId + seed * 0.37);
    float rnd2 = fx_hash(blockId * 1.71 + seed * 0.53);
    float accel = 1.0 + acceleration * 0.01 * fract(t * 0.5);
    vec2 dir = vec2(cos(motionAngle), sin(motionAngle));
    vec2 d = uv - center;
    vec2 v = dir * 0.5;
    if (algo < 4) {             // Default
        if (algo == 0) v = dir * (0.4 + rnd * 0.6)
                         + vec2(rnd2 - 0.5, rnd - 0.5) * 0.35;
        else if (algo == 1) v = vec2(rnd - 0.5, rnd2 - 0.5) * 1.4 + dir * 0.4;
        else if (algo == 2) v = vec2(0.0, (rnd - 0.25) * 1.8);
        else v = vec2((rnd2 - 0.25) * 1.8, 0.0);
    } else if (algo < 7) {      // Zoom / Shear
        if (algo == 4) v = d * 2.2;
        else if (algo == 5) v = d * (1.4 + sin(t * 2.4) * 1.2);
        else v = vec2(d.y * 2.4, d.x * 0.7);
    } else if (algo < 11) {     // Random Blocks 1-4 (seed/scale variants)
        float q_s = 1.2 + float(algo - 7) * 0.55;
        float q_r = fx_hash(blockId * (1.0 + float(algo - 7) * 0.37)
                            + seed * 0.53);
        v = vec2(q_r - 0.5, rnd2 - 0.5) * q_s;
        if (algo >= 9) v = floor(v * 4.0) / 4.0;
    } else if (algo < 23) {     // Spatial multiply-by-position variants
        vec2 q_m = vec2(uv.x, uv.y);
        if (algo == 11) v = vec2(q_m.x * 1.6 - 0.4, 0.25);
        else if (algo == 12) v = vec2(q_m.x * 1.8 - 0.5, 0.0);
        else if (algo == 13) v = vec2(0.25, q_m.y * 1.6 - 0.4);
        else if (algo == 14) v = vec2(0.0, q_m.y * 1.8 - 0.5);
        else if (algo == 15) v = vec2((1.0 - q_m.x) * 1.6 - 0.4, 0.25);
        else if (algo == 16) v = vec2((1.0 - q_m.x) * 1.8 - 0.5, 0.0);
        else if (algo == 17) v = vec2(0.25, (1.0 - q_m.y) * 1.6 - 0.4);
        else if (algo == 18) v = vec2(0.0, (1.0 - q_m.y) * 1.8 - 0.5);
        else if (algo == 19) v = (q_m - 0.25) * 1.7;
        else if (algo == 20) v = (0.75 - q_m) * 1.7;
        else if (algo == 21) v = vec2(q_m.x - 0.25, 0.75 - q_m.y) * 1.7;
        else v = vec2(0.75 - q_m.x, q_m.y - 0.25) * 1.7;
        float q_a = fx_noise(uv * 3.0 + seed * 0.11) * 6.2831853;
        v += vec2(cos(q_a), sin(q_a)) * 0.22;
    } else if (algo < 35) {     // Average / Add previous & neighbours
        float q_n = algo < 28 ? float(algo - 22) * 2.0
                  : algo < 32 ? float(algo - 27) : float(algo - 29) * 3.0;
        float q_pull = algo >= 32 ? -0.55 : 0.7;
        v = -d * q_pull * (0.55 + q_n * 0.09) + dir * 0.2
          + vec2(rnd - 0.5, rnd2 - 0.5) * (0.3 / max(q_n, 1.0));
        if (algo >= 28 && algo < 32)
            v += vec2(sin(uv.y * 14.0), cos(uv.x * 14.0)) * 0.12 * q_n;
    } else if (algo < 40) {     // Mirror variants
        if (algo == 35) v = vec2(sign(d.x), sign(d.y)) * 0.55;
        else if (algo == 36) v = vec2(-abs(d.x) * 2.0, 0.1);
        else if (algo == 37) v = vec2(abs(d.x) * 2.0, 0.1);
        else if (algo == 38) v = vec2(0.1, -abs(d.y) * 2.0);
        else v = vec2(0.1, abs(d.y) * 2.0);
    } else if (algo < 44) {     // Sweep variants
        if (algo == 40) v = vec2(1.2, (rnd - 0.5) * 0.2);
        else if (algo == 41) v = vec2(-1.2, (rnd - 0.5) * 0.2);
        else if (algo == 42) v = vec2((rnd2 - 0.5) * 0.2, 1.2);
        else v = vec2((rnd2 - 0.5) * 0.2, -1.2);
    } else if (algo < 55) {     // Sin / cos variants
        float q_taper = smoothstep(0.0, 1.0, uv.x);
        if (algo == 44) v = vec2(sin((uv.y - 0.5) * 18.0 + t * 2.0), 0.3) * 0.8;
        else if (algo == 45) v = vec2(sin((uv.y - 0.5) * 18.0 + t * 2.0), 0.0) * 0.9;
        else if (algo == 46) v = vec2(0.3, sin((uv.x - 0.5) * 18.0 - t * 1.7)) * 0.8;
        else if (algo == 47) v = vec2(0.0, sin((uv.x - 0.5) * 18.0 - t * 1.7)) * 0.9;
        else if (algo == 48) v = vec2(sin(t * 3.0 + uv.y * 9.0), 0.0) * 0.9;
        else if (algo == 49) v = vec2(0.0, sin(t * 2.6 + uv.x * 9.0)) * 0.9;
        else if (algo == 50) v = vec2(sin(uv.y * 22.0 + t * 2.0) * q_taper, 0.0);
        else if (algo == 51) v = vec2(sin(uv.y * 34.0 - t * 3.0) * q_taper * q_taper, 0.15);
        else if (algo == 52) v = vec2(sin(uv.y * 12.0 + t * 1.4) * pow(q_taper, 3.0), -0.15);
        else if (algo == 53) v = vec2(cos(uv.x * 18.0 - t * 1.7),
                                      sin(uv.y * 22.0 + t * 2.0)) * 0.8;
        else v = vec2(sin(uv.y * 22.0 + t * 2.0),
                      cos(uv.x * 18.0 - t * 1.7)) * 0.8;
    } else {                    // Swap (Experimental)
        vec2 swapId = vec2(floor(rnd * 8.0), floor(rnd2 * 8.0)) / 8.0;
        v = (swapId - uv) * (swapAmount * 0.01) * 1.6;
    }
    if (hijackMotion > 0.5) v = vec2(v.y, -v.x) * 1.15;
    return v * accel * (motionScale * 0.01);
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    // Freeze / stutter quantise time for the field.
    float qt = t;
    if (freezeAmount > 0.5) qt = floor(t * mix(24.0, 2.0, freezeAmount * 0.01))
                               / mix(24.0, 2.0, freezeAmount * 0.01);
    if (timeStutter > 0.5 && fx_hash(vec2(floor(t * 8.0), seed)) < timeStutter * 0.01)
        qt = floor(t * 2.0) / 2.0;
    vec2 res = aurea.region.zw;
    vec2 blockPx = vec2(max(blockSize, 2.0));
    vec2 blockId = floor(uv * res / blockPx);
    vec2 blockUv = (blockId + 0.5) * blockPx / res;
    // Mosh Map gates where the mosh is allowed to live.
    float mapK = 1.0;
    if (moshMap_connected) {
        vec4 m = textureLod(moshMap, uv, 0.0);
        int ch = int(floor(moshMapChannel + 0.5));
        float mv = fx_luma(fx_straight(m).rgb);
        if (ch == 1) mv = fx_straight(m).r;
        else if (ch == 2) mv = fx_straight(m).g;
        else if (ch == 3) mv = fx_straight(m).b;
        else if (ch == 4) mv = m.a;
        if (invertMoshMap > 0.5) mv = 1.0 - mv;
        mapK = clamp(mv * (moshMapAmount * 0.01), 0.0, 1.5);
    }
    vec4 cur = fx_src(uv);
    // Threshold: only areas that changed enough (vs blurred self) mosh.
    vec4 blur = fx_blur_src(uv, 10.0, 16);
    float change = clamp(length(fx_straight(cur).rgb - fx_straight(blur).rgb)
                         * 2.2, 0.0, 1.0);
    float gate = smoothstep(threshold * 0.01, threshold * 0.01 + 0.25, change);
    gate = mix(1.0, gate, 0.75);
    vec2 jitter = (vec2(fx_hash(blockId + floor(qt * 6.0)),
                        fx_hash(blockId * 2.3 + floor(qt * 6.0))) - 0.5)
                * (blockJitter * 0.01) * 0.03;
    vec2 vel = dm_field(blockUv, blockId, qt) + jitter * 30.0;
    vec2 advUv = uv - vel * (intensity * 0.01) * 0.035 * mapK * gate;
    // History feedback: previous output advected along the field.
    vec4 hist = textureLod(aurea_history, advUv, 0.0);
    vec4 histChroma = textureLod(aurea_history, advUv - vel * (chromaSmear * 0.01) * 0.012, 0.0);
    vec4 moshed = hist;
    moshed.r = mix(hist.r, histChroma.r, clamp(chromaSmear * 0.01, 0.0, 1.0));
    moshed.b = mix(hist.b, histChroma.b, clamp(chromaSmear * 0.01, 0.0, 1.0));
    moshed = mix(cur, moshed, clamp(lumaSmear * 0.01, 0.0, 1.0));
    // I-frame refresh: periodically the true frame punches back in.
    float refresh = 0.0;
    if (refreshRate > 0.01) {
        float phase = fract(t * refreshRate);
        refresh = smoothstep(0.12, 0.0, phase) * (refreshAmount * 0.01);
    }
    float blendK = clamp(blend * 0.01, 0.0, 1.0)
                 * clamp(feedbackDecay * 0.01 + 0.25, 0.0, 1.0)
                 * clamp(mapK, 0.0, 1.0);
    vec4 col = mix(cur, moshed, blendK * (1.0 - refresh));
    // Error blocks: some macroblocks freeze on stale/garbage colours.
    float errRnd = fx_hash(blockId * 3.7 + floor(qt * 3.0) + seed);
    if (errRnd < errorBlocks * 0.01 * 0.35) {
        vec4 garbage = textureLod(aurea_history, blockUv + vec2(errRnd - 0.5) * 0.2, 0.0);
        col = mix(col, garbage, 0.75);
    }
    return col;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    vec2 px = fx_uv(vec2(1.0, 1.0));
    vec2 split = vec2(rgbSplit, rgbSplit * 0.35) * px;
    vec4 col = textureLod(fxa, uv, 0.0);
    col.r = textureLod(fxa, uv + split, 0.0).r;
    col.b = textureLod(fxa, uv - split, 0.0).b;
    // Scanline tear: whole rows offset in bursts.
    float row = floor(uv.y * aurea.region.zw.y / 3.0);
    float tearGate = step(1.0 - scanlineTear * 0.01,
                          fx_hash(vec2(row, floor(t * 9.0) + seed)));
    if (tearGate > 0.5) {
        float off = (fx_hash(vec2(row * 1.3, floor(t * 9.0))) - 0.5) * 0.08;
        col = textureLod(fxa, vec2(uv.x + off, uv.y), 0.0);
    }
    vec4 straight = fx_straight(col);
    // Colour shift: hue-rotate the moshed result.
    straight.rgb = sb_hue(straight.rgb, colorShift * 0.01 * 0.5);
    // Pixel sort: streak bright pixels along the sort direction.
    if (pixelSortAmount > 0.5) {
        int dirMode = int(floor(sortDirection + 0.5));
        vec2 dir = vec2(1.0, 0.0);
        if (dirMode == 1) dir = vec2(-1.0, 0.0);
        else if (dirMode == 2) dir = vec2(0.0, 1.0);
        else if (dirMode == 3) dir = vec2(0.0, -1.0);
        vec4 sorted = straight;
        float best = fx_luma(straight.rgb);
        for (int i = 1; i <= 24; i++) {
            vec2 suv = uv - dir * px * float(i) * 3.0;
            vec4 s = fx_straight(textureLod(fxa, suv, 0.0));
            float lum = fx_luma(s.rgb);
            if (lum > sortThreshold * 0.01 && lum >= best - 0.02) {
                sorted = s;
                best = lum;
            }
        }
        float sortK = smoothstep(sortThreshold * 0.01 - 0.15,
                                 sortThreshold * 0.01 + 0.1, best);
        straight = mix(straight, sorted, sortK * (pixelSortAmount * 0.01));
    }
    // Edge bleed: soften block boundaries with a small blur blend.
    if (edgeBleed > 0.5) {
        vec4 soft = fx_blur_tex(fxa, uv, 3.0, 16);
        straight = mix(straight, fx_straight(soft), edgeBleed * 0.01 * 0.6);
    }
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=256, uses=["history"],
)

# ============================================================ Dojo Glitch
# Original: RGB split / chromatic aberration with per-axis control,
# frequency/amount/probability, digital artefacts + coloured bars,
# flicker and lens distortion.
plugin(
    "dojo-glitch", "Dojo", "dojo", "Dojo Glitch", "Dojo Glitch",
    "Digital glitch bursts: per-axis RGB split and chromatic aberration, "
    "slice displacement, coloured artefact bars, pixel blocks, scanline "
    "tears, flicker and lens distortion, gated by frequency and "
    "probability so hits land like real signal damage.",
    [
        F("glitchAmount", "Master Glitch Amount (%)", 70, 0, 200),
        F("frequency", "Frequency (Hz)", 1.4, 0, 12),
        F("probability", "Probability (%)", 55, 0, 100),
        F("burstLength", "Burst Length (%)", 35, 1, 100),
        F("rgbSplitX", "RGB Split X (px)", 14, -120, 120),
        F("rgbSplitY", "RGB Split Y (px)", 3, -120, 120),
        A("splitAngle", "Split Angle", 0),
        B("splitRed", "Split Red Channel", True),
        B("splitGreen", "Split Green Channel"),
        B("splitBlue", "Split Blue Channel", True),
        F("chromaAberration", "Chromatic Aberration (px)", 8, 0, 80),
        P("aberrationCenter", "Aberration Center", [0.5, 0.5]),
        F("sliceAmount", "Slice Displacement (px)", 42, 0, 300),
        F("sliceCount", "Slice Count", 18, 1, 80),
        F("sliceHeight", "Slice Height (%)", 30, 1, 100),
        F("blockAmount", "Pixel Blocks (%)", 35, 0, 100),
        F("blockSize", "Block Size (px)", 18, 4, 160),
        F("colorBars", "Color Bars (%)", 30, 0, 100),
        F("barHeight", "Bar Height (px)", 26, 2, 200),
        F("scanlineTear", "Scanline Tear (%)", 25, 0, 100),
        F("flickerAmount", "Flicker (%)", 30, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 40),
        F("lensDistortion", "Lens Distortion (%)", 12, -100, 100),
        F("waveDistortion", "Wave Distortion (px)", 6, 0, 80),
        F("waveFrequency", "Wave Frequency", 24, 1, 120),
        F("noiseAmount", "Digital Noise (%)", 22, 0, 100),
        F("staticAmount", "Static (%)", 12, 0, 100),
        F("colorShift", "Color Shift (%)", 25, 0, 100),
        F("invertChance", "Invert Chance (%)", 8, 0, 100),
        F("freezeChance", "Freeze Chance (%)", 10, 0, 100),
        F("zoomPunch", "Zoom Punch (%)", 10, 0, 100),
        F("shakeAmount", "Shake (px)", 8, 0, 80),
        B("alwaysOn", "Always On (No Bursts)"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 5, 0, 999),
    ],
    presets(
        ("default", "Signature Glitch", {"glitchAmount": 70, "probability": 55}),
        ("rgb-split", "Pure RGB Split",
         {"rgbSplitX": 42, "sliceAmount": 0, "colorBars": 0, "blockAmount": 0,
          "alwaysOn": True, "chromaAberration": 18}),
        ("heavy-damage", "Heavy Damage",
         {"glitchAmount": 150, "probability": 80, "sliceAmount": 110,
          "colorBars": 65, "flickerAmount": 60}),
        ("subtle-hits", "Subtle Hits",
         {"glitchAmount": 35, "probability": 25, "frequency": 0.7, "rgbSplitX": 8}),
        ("slice-storm", "Slice Storm",
         {"sliceAmount": 160, "sliceCount": 42, "rgbSplitX": 6, "colorBars": 15}),
        ("color-bars", "Color Bars",
         {"colorBars": 90, "barHeight": 48, "sliceAmount": 30, "probability": 70}),
        ("pixel-blocks", "Pixel Blocks",
         {"blockAmount": 85, "blockSize": 34, "sliceAmount": 20, "staticAmount": 30}),
        ("lens-break", "Lens Break",
         {"lensDistortion": 65, "chromaAberration": 42, "waveDistortion": 22}),
        ("wave-warp", "Wave Warp",
         {"waveDistortion": 38, "waveFrequency": 42, "alwaysOn": True, "sliceAmount": 0}),
        ("strobe-flicker", "Strobe Flicker",
         {"flickerAmount": 85, "flickerSpeed": 16, "invertChance": 35, "probability": 75}),
        ("vertical-split", "Vertical Split",
         {"rgbSplitX": 0, "rgbSplitY": 36, "splitGreen": True, "alwaysOn": True}),
        ("diagonal-split", "Diagonal Split",
         {"splitAngle": 40, "rgbSplitX": 34, "alwaysOn": True, "chromaAberration": 14}),
        ("freeze-frame", "Freeze Frame Hits",
         {"freezeChance": 65, "zoomPunch": 45, "shakeAmount": 26, "probability": 60}),
        ("chaos", "Chaos",
         {"glitchAmount": 190, "frequency": 4.5, "probability": 95,
          "sliceAmount": 200, "colorBars": 80, "blockAmount": 70, "noiseAmount": 60}),
    ),
    [(1.0, r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    // Burst gate: frequency sets the clock, probability decides which
    // ticks fire, burst length shapes the envelope inside a tick.
    float tick = floor(t * max(frequency, 0.01));
    float tickPhase = fract(t * max(frequency, 0.01));
    float fire = step(1.0 - probability * 0.01,
                      fx_hash(vec2(tick, seed * 0.77)));
    float envelope = smoothstep(0.0, 0.06, tickPhase)
                   * smoothstep(burstLength * 0.01, burstLength * 0.01 * 0.4,
                                tickPhase);
    float gate = fire * envelope;
    if (alwaysOn > 0.5) gate = 0.85 + 0.15 * sin(t * 7.0);
    float amt = gate * (glitchAmount * 0.01);
    float frame = floor(t * 24.0);
    vec2 px = fx_uv(vec2(1.0, 1.0));
    vec2 work = uv;
    // Lens distortion + zoom punch + shake.
    vec2 fromCenter = work - aberrationCenter;
    float r2 = dot(fromCenter, fromCenter);
    work += fromCenter * r2 * (lensDistortion * 0.01) * (0.35 + amt);
    float punch = 1.0 - (zoomPunch * 0.01) * amt * 0.25;
    work = aberrationCenter + (work - aberrationCenter) * punch;
    work += (vec2(fx_hash(vec2(frame, seed)), fx_hash(vec2(seed, frame))) - 0.5)
          * shakeAmount * px * amt;
    // Slice displacement: horizontal bands shoved sideways.
    float sliceId = floor(work.y * sliceCount);
    float sliceRnd = fx_hash(vec2(sliceId, tick * 3.1 + seed));
    float sliceOn = step(1.0 - sliceHeight * 0.01 * 0.8, sliceRnd);
    work.x += (sliceRnd - 0.5) * 2.0 * sliceAmount * px.x * amt * sliceOn;
    // Wave distortion.
    work.x += sin(work.y * waveFrequency * 6.2831853 + t * 9.0)
            * waveDistortion * px.x * (0.25 + amt);
    // Pixel blocks: quantise UV inside random blocks.
    vec2 blockId = floor(work * aurea.region.zw / max(blockSize, 2.0));
    float blockRnd = fx_hash(blockId + tick + seed * 0.31);
    if (blockRnd < blockAmount * 0.01 * amt) {
        work = (blockId + 0.5) * max(blockSize, 2.0) / aurea.region.zw;
    }
    // Scanline tear.
    float row = floor(work.y * aurea.region.zw.y / 2.0);
    if (fx_hash(vec2(row, frame + seed)) < scanlineTear * 0.01 * amt * 0.4) {
        work.x += (fx_hash(vec2(row * 1.7, frame)) - 0.5) * 0.06;
    }
    // Per-axis RGB split + radial chromatic aberration.
    vec2 splitVec = fx_rot(vec2(rgbSplitX, rgbSplitY), splitAngle) * px * amt;
    vec2 caVec = normalize(fromCenter + vec2(0.0001))
               * length(fromCenter) * chromaAberration * px * (0.4 + amt);
    vec4 base = fx_src(work);
    vec4 col = base;
    if (splitRed > 0.5) col.r = fx_src(work + splitVec + caVec).r;
    if (splitGreen > 0.5) col.g = fx_src(work - splitVec * 0.5).g;
    if (splitBlue > 0.5) col.b = fx_src(work - splitVec - caVec).b;
    vec4 straight = fx_straight(col);
    // Coloured artefact bars.
    float barId = floor(uv.y * aurea.region.zw.y / max(barHeight, 2.0));
    float barRnd = fx_hash(vec2(barId * 2.9, tick + seed * 0.57));
    if (barRnd < colorBars * 0.01 * amt * 0.55) {
        vec3 barColor = fx_hsv2rgb(vec3(fract(barRnd * 7.31), 0.85, 0.95));
        straight.rgb = mix(straight.rgb, barColor, 0.72);
    }
    // Digital noise + static.
    float n = fx_hash(floor(uv * aurea.region.zw / 3.0) + frame);
    straight.rgb += (n - 0.5) * (noiseAmount * 0.01) * amt * 0.8;
    float st = fx_hash(floor(uv * aurea.region.zw) + frame * 1.3);
    straight.rgb = mix(straight.rgb, vec3(st),
                       clamp(staticAmount * 0.01 * amt, 0.0, 1.0) * 0.7);
    // Colour shift + invert chance.
    straight.rgb = sb_hue(straight.rgb, colorShift * 0.01 * amt * 0.6);
    if (fx_hash(vec2(tick * 1.9, seed)) < invertChance * 0.01 * gate) {
        straight.rgb = vec3(1.0) - straight.rgb;
    }
    // Flicker.
    float flick = 1.0 - (flickerAmount * 0.01) * amt
                * step(0.5, fx_hash(vec2(floor(t * flickerSpeed), seed * 0.19)));
    straight.rgb *= flick;
    // Freeze chance: hold the previous frame during a burst.
    vec4 outCol = fx_out(straight);
    if (fx_hash(vec2(tick * 2.7, seed * 0.41)) < freezeChance * 0.01 * gate) {
        outCol = mix(outCol, textureLod(aurea_history, uv, 0.0), 0.9);
    }
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=256, uses=["history"],
)


# ============================================================ Matrix
# Original (FredPelle): retro computer-screen pixel styles - pixel
# resolution, style, distortion, brightness. Combined here with the
# code-rain look the name promises: glyph columns whose brightness is
# driven by the layer image, plus the original pixel-screen modes.
plugin(
    "matrix", "FredPelle", "fredpelle", "Matrix", "FredPelle Retro",
    "Retro computer screen: falling code rain shaped by your image, "
    "procedural glyphs with glowing heads and fading trails, plus pixel "
    "screen styles (LED, LCD, terminal, phosphor) with distortion and "
    "brightness controls.",
    [
        E("mode", "Mode",
          ["Code Rain", "Pixel Screen", "Rain + Pixels", "Terminal Text"], 0),
        F("pixelResolution", "Pixel Resolution (px)", 14, 4, 64),
        E("pixelStyle", "Pixel Style",
          ["Square", "Round LED", "LCD Stripes", "Diamond", "Cross"], 1),
        F("pixelGap", "Pixel Gap (%)", 22, 0, 80),
        F("distortion", "Distortion (%)", 18, -100, 100),
        F("brightness", "Brightness (%)", 115, 20, 300),
        F("rainSpeed", "Rain Speed", 1.0, 0, 5),
        F("rainDensity", "Rain Density (%)", 72, 0, 100),
        F("trailLength", "Trail Length (%)", 55, 5, 100),
        F("glyphSize", "Glyph Size (px)", 16, 6, 64),
        F("glyphChangeRate", "Glyph Change Rate (Hz)", 6, 0, 30),
        F("headGlow", "Head Glow (%)", 80, 0, 200),
        C("rainColor", "Rain Color", "#39FF6A"),
        C("headColor", "Head Color", "#E8FFF0"),
        C("backgroundColor", "Background Color", "#020A04"),
        F("imageInfluence", "Image Influence (%)", 75, 0, 100),
        F("imageThreshold", "Image Threshold (%)", 12, 0, 90),
        F("imageContrast", "Image Contrast (%)", 130, 20, 300),
        B("invertImage", "Invert Image"),
        F("colorizeAmount", "Colorize From Image (%)", 0, 0, 100),
        F("scanlines", "Scanlines (%)", 30, 0, 100),
        F("scanlineCount", "Scanline Count", 240, 40, 800),
        F("phosphorGlow", "Phosphor Glow (%)", 45, 0, 200),
        F("screenCurvature", "Screen Curvature (%)", 14, 0, 100),
        F("flickerAmount", "Flicker (%)", 10, 0, 100),
        F("rgbSplit", "RGB Split (px)", 2, 0, 40),
        F("depthFade", "Depth Fade (%)", 35, 0, 100),
        F("columnVariance", "Column Variance (%)", 60, 0, 100),
        F("glyphSharpness", "Glyph Sharpness (%)", 60, 0, 100),
        F("trailGlow", "Trail Glow (%)", 40, 0, 200),
        F("backgroundImage", "Background Image (%)", 12, 0, 100),
        B("mirrorRain", "Mirror Rain (Rises Up)"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 9, 0, 999),
    ],
    presets(
        ("default", "Code Rain", {"mode": 0, "imageInfluence": 75}),
        ("pure-rain", "Pure Rain (No Image)",
         {"imageInfluence": 0, "rainDensity": 90, "trailLength": 70}),
        ("image-rain", "Image Rain",
         {"imageInfluence": 100, "imageContrast": 170, "rainDensity": 95}),
        ("led-wall", "LED Wall",
         {"mode": 1, "pixelStyle": 1, "pixelResolution": 18, "pixelGap": 35,
          "brightness": 150}),
        ("lcd-screen", "LCD Screen",
         {"mode": 1, "pixelStyle": 2, "pixelResolution": 12, "scanlines": 15}),
        ("terminal", "Green Terminal",
         {"mode": 3, "rainColor": "#33FF66", "scanlines": 55,
          "screenCurvature": 35, "flickerAmount": 22}),
        ("amber-terminal", "Amber Terminal",
         {"mode": 3, "rainColor": "#FFB000", "headColor": "#FFF3D6",
          "backgroundColor": "#120A00", "scanlines": 50}),
        ("cyan-grid", "Cyan Grid",
         {"rainColor": "#22E6FF", "headColor": "#E6FBFF", "mode": 2,
          "pixelStyle": 0, "pixelResolution": 16}),
        ("red-alert", "Red Alert",
         {"rainColor": "#FF3B30", "headColor": "#FFE9E6", "rainSpeed": 1.8,
          "flickerAmount": 30}),
        ("slow-drizzle", "Slow Drizzle",
         {"rainSpeed": 0.35, "rainDensity": 45, "trailLength": 80, "headGlow": 120}),
        ("data-storm", "Data Storm",
         {"rainSpeed": 2.6, "rainDensity": 100, "glyphChangeRate": 16,
          "rgbSplit": 7, "flickerAmount": 35}),
        ("big-glyphs", "Big Glyphs",
         {"glyphSize": 34, "rainDensity": 60, "imageInfluence": 85}),
        ("color-rain", "Color Rain",
         {"colorizeAmount": 85, "imageInfluence": 90, "brightness": 130}),
        ("crt-matrix", "CRT Matrix",
         {"mode": 2, "screenCurvature": 45, "scanlines": 60, "phosphorGlow": 90,
          "vignetteAmount": 50}),
    ),
    [(1.0, r"""
// Procedural 5x7 glyph: bits from a hash of the glyph id, so characters
// look like dense katakana-ish strokes without any font asset.
float mx_glyph(vec2 cellUv, float glyphId) {
    vec2 g = vec2(5.0, 7.0);
    vec2 cell = floor(cellUv * g);
    if (cell.x < 0.0 || cell.x > 4.0 || cell.y < 0.0 || cell.y > 6.0) return 0.0;
    float bit = fx_hash(vec2(glyphId * 17.31 + cell.x * 3.7,
                             glyphId * 9.13 + cell.y * 5.9));
    // Bias toward vertical strokes for a code feel.
    float vStroke = fx_hash(vec2(glyphId * 3.1 + cell.x * 7.7, glyphId));
    float on = step(0.52 - vStroke * 0.25, bit);
    vec2 f = fract(cellUv * g);
    float shape = smoothstep(0.08, 0.3, f.x) * smoothstep(0.92, 0.7, f.x)
                * smoothstep(0.08, 0.3, f.y) * smoothstep(0.92, 0.7, f.y);
    return on * shape;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    vec2 res = aurea.region.zw;
    // Screen curvature + distortion first, everything samples through it.
    vec2 cuv = uv - 0.5;
    float curve = screenCurvature * 0.01;
    cuv *= 1.0 + dot(cuv, cuv) * curve * 0.55;
    cuv *= 1.0 + distortion * 0.01 * 0.12;
    vec2 work = cuv + 0.5;
    vec4 src = fx_src(work);
    vec4 srcS = fx_straight(src);
    float imgLum = fx_luma(srcS.rgb);
    if (invertImage > 0.5) imgLum = 1.0 - imgLum;
    imgLum = clamp((imgLum - 0.5) * (imageContrast * 0.01) + 0.5, 0.0, 1.0);
    imgLum = smoothstep(imageThreshold * 0.01, 1.0, imgLum);
    int modeI = int(floor(mode + 0.5));
    vec3 col = backgroundColor.rgb
             + srcS.rgb * (backgroundImage * 0.01) * 0.6;
    // ---- Code rain ----
    if (modeI == 0 || modeI == 2 || modeI == 3) {
        float cellPx = max(glyphSize, 4.0);
        vec2 grid = vec2(res.x / cellPx, res.y / (cellPx * 1.35));
        vec2 cellId = floor(work * grid);
        vec2 cellUv = fract(work * grid);
        float colRnd = fx_hash(vec2(cellId.x, seed * 0.61));
        float colOn = step(1.0 - rainDensity * 0.01, colRnd);
        float speed = rainSpeed * mix(1.0, 0.35 + colRnd * 1.5,
                                      columnVariance * 0.01);
        float trail = mix(4.0, grid.y * 0.9, trailLength * 0.01);
        float headPos = fract(colRnd * 7.0 + t * speed * 0.14) * (grid.y + trail);
        if (mirrorRain > 0.5) headPos = grid.y + trail - headPos;
        float distBehind = headPos - cellId.y;
        float trailFade = clamp(1.0 - distBehind / max(trail, 1.0), 0.0, 1.0);
        trailFade = pow(trailFade, 1.6);
        float inTrail = step(0.0, distBehind) * step(distBehind, trail);
        float headK = smoothstep(1.6, 0.0, abs(distBehind));
        float glyphTick = floor(t * glyphChangeRate
                                + fx_hash(cellId + seed) * 4.0);
        float glyphId = floor(fx_hash(cellId * 1.37 + glyphTick * 0.71
                                      + seed * 0.23) * 64.0);
        float glyph = mx_glyph(cellUv, glyphId);
        glyph = pow(glyph, mix(0.55, 1.7, glyphSharpness * 0.01));
        float imgK = mix(1.0, imgLum * 1.6, imageInfluence * 0.01);
        float rainK = glyph * inTrail * trailFade * colOn * imgK;
        vec3 glyphColor = mix(rainColor.rgb, srcS.rgb, colorizeAmount * 0.01);
        col += glyphColor * rainK * (brightness * 0.01);
        col += headColor.rgb * glyph * headK * colOn * imgK
             * (headGlow * 0.01) * 0.9;
        col += rainColor.rgb * rainK * (trailGlow * 0.01) * 0.35;
        // Depth fade: dimmer rain toward the bottom of the screen.
        col *= 1.0 - (depthFade * 0.01) * work.y * 0.5;
        if (modeI == 3) {
            // Terminal: static text rows brightened by the image.
            float textGlyph = mx_glyph(cellUv,
                floor(fx_hash(cellId * 2.11 + seed) * 64.0));
            col += rainColor.rgb * textGlyph * imgLum * 0.85
                 * (brightness * 0.01);
        }
    }
    // ---- Pixel screen ----
    if (modeI == 1 || modeI == 2) {
        float cellPx = max(pixelResolution, 3.0);
        vec2 grid = res / cellPx;
        vec2 cellId = floor(work * grid);
        vec2 cellUv = fract(work * grid) - 0.5;
        vec2 sampleUv = (cellId + 0.5) / grid;
        vec4 cellSrc = fx_straight(fx_src(sampleUv));
        int style = int(floor(pixelStyle + 0.5));
        float gap = pixelGap * 0.01 * 0.5;
        float shape = 1.0;
        if (style == 0) {
            shape = step(abs(cellUv.x), 0.5 - gap) * step(abs(cellUv.y), 0.5 - gap);
        } else if (style == 1) {
            shape = smoothstep(0.5 - gap, 0.38 - gap, length(cellUv));
        } else if (style == 2) {
            float stripe = floor((cellUv.x + 0.5) * 3.0);
            vec3 mask = vec3(stripe < 0.5 ? 1.6 : 0.25,
                             (stripe > 0.5 && stripe < 1.5) ? 1.6 : 0.25,
                             stripe > 1.5 ? 1.6 : 0.25);
            cellSrc.rgb *= mask;
            shape = step(abs(cellUv.y), 0.5 - gap * 0.6);
        } else if (style == 3) {
            shape = smoothstep(0.52 - gap, 0.4 - gap,
                               abs(cellUv.x) + abs(cellUv.y));
        } else {
            shape = max(step(abs(cellUv.x), 0.16) * step(abs(cellUv.y), 0.5 - gap),
                        step(abs(cellUv.y), 0.16) * step(abs(cellUv.x), 0.5 - gap));
        }
        vec3 pixelCol = cellSrc.rgb * (brightness * 0.01);
        if (modeI == 1) col = mix(backgroundColor.rgb, pixelCol, shape);
        else col += pixelCol * shape * 0.55;
    }
    // Scanlines + flicker + split.
    float scan = 1.0 - (scanlines * 0.01) * 0.55
               * (0.5 + 0.5 * sin(work.y * scanlineCount * 6.2831853));
    col *= scan;
    col *= 1.0 - (flickerAmount * 0.01) * 0.35
         * fx_hash(vec2(floor(t * 24.0), seed));
    vec4 outCol = fx_out(vec4(col, max(srcS.a, 0.0)));
    if (rgbSplit > 0.5) {
        vec2 off = fx_uv(vec2(rgbSplit, 0.0));
        vec4 shifted = fx_out(vec4(col, srcS.a));
        outCol.r = shifted.r;
        outCol.b = fx_out(vec4(col * vec3(0.6, 0.8, 1.15), srcS.a)).b;
    }
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
"""),
     (0.5, r"""
// Phosphor glow: blurred copy of the rain added back in the finish pass
// is approximated here by brightening highlights of the previous pass.
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    if (phosphorGlow < 0.5) return col;
    vec4 blur = fx_blur_tex(fxa, uv, 10.0, 32);
    vec4 glow = fx_bright(blur, 0.12, 0.35);
    return col + glow * (phosphorGlow * 0.01) * 0.8;
}
""")],
    margin=192,
)

# ============================================================ CRT Emulator
# Two-pass chain after the CRT shader literature: (1) signal pass -
# composite/RF artefacts, NTSC dot crawl, chroma bleed; (2) display
# pass - beam scanlines that widen in highlights, aperture grille /
# slot / shadow mask, curvature, misconvergence, halation, persistence,
# interlace combing, rolling scan bar, power collapse.
plugin(
    "crt-emulator", "CRT Emulator", "crt-emulator", "CRT Emulator",
    "CRT Emulator",
    "Full CRT chain: composite signal artefacts with NTSC dot crawl and "
    "chroma bleed, beam scanlines that widen in highlights, aperture "
    "grille, slot and shadow masks, curvature, misconvergence, "
    "halation, phosphor persistence and interlace combing.",
    [
        E("signalType", "Signal Type",
          ["RGB", "S-Video", "Composite", "RF Antenna"], 2),
        F("scanlineCount", "Scanlines (TV Lines)", 240, 60, 720),
        F("scanlineStrength", "Scanline Strength (%)", 65, 0, 100),
        F("beamWidth", "Beam Width (%)", 55, 5, 100),
        F("beamSoftness", "Beam Softness (%)", 45, 0, 100),
        E("maskType", "Mask Type",
          ["None", "Aperture Grille", "Slot Mask", "Shadow Mask"], 1),
        F("maskStrength", "Mask Strength (%)", 55, 0, 100),
        F("maskPitch", "Mask Pitch (px)", 3, 2, 12),
        F("curvature", "Screen Curvature (%)", 28, 0, 100),
        F("overscan", "Overscan (%)", 6, 0, 40),
        F("cornerRoundness", "Corner Roundness (%)", 35, 0, 100),
        F("misconvergence", "Misconvergence (px)", 2.5, 0, 24),
        F("chromaBleed", "Chroma Bleed (px)", 14, 0, 80),
        F("dotCrawl", "Dot Crawl (%)", 40, 0, 100),
        F("rainbowAmount", "Rainbow Artifacts (%)", 30, 0, 100),
        F("signalNoise", "Signal Noise (%)", 18, 0, 100),
        F("rfInterference", "RF Interference (%)", 0, 0, 100),
        F("halation", "Halation (%)", 35, 0, 150),
        F("bloomStrength", "Bloom (%)", 30, 0, 150),
        F("persistence", "Phosphor Persistence (%)", 25, 0, 95),
        F("interlace", "Interlace (%)", 35, 0, 100),
        F("rollingBar", "Rolling Scan Bar (%)", 18, 0, 100),
        F("rollingSpeed", "Rolling Speed (Hz)", 0.35, 0, 4),
        F("brightness", "Brightness (%)", 112, 30, 250),
        F("contrast", "Contrast (%)", 108, 40, 200),
        F("saturation", "Saturation (%)", 112, 0, 250),
        F("gammaCurve", "Gamma", 1.12, 0.5, 2.5),
        F("whiteBalance", "White Balance (Warm-Cool)", 12, -100, 100),
        F("phosphorTint", "Phosphor Tint (%)", 20, 0, 100),
        F("geometryPin", "Pincushion (%)", 10, -60, 60),
        F("geometryTilt", "Tilt (deg)", 0, -8, 8),
        F("powerCollapse", "Power Collapse (%)", 0, 0, 100),
        F("degauss", "Degauss Wobble (%)", 0, 0, 100),
        B("showBezel", "Show Bezel"),
        C("bezelColor", "Bezel Color", "#17181C"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 4, 0, 999),
    ],
    presets(
        ("default", "Living Room TV", {"signalType": 2, "scanlineCount": 240}),
        ("pvm-monitor", "PVM Broadcast Monitor",
         {"signalType": 0, "scanlineCount": 480, "scanlineStrength": 80,
          "maskStrength": 70, "curvature": 12, "chromaBleed": 2, "dotCrawl": 0}),
        ("trinitron", "Trinitron Grille",
         {"maskType": 1, "maskPitch": 3, "brightness": 125, "saturation": 125,
          "curvature": 22}),
        ("slot-mask-tv", "Slot Mask TV",
         {"maskType": 2, "maskPitch": 4, "signalType": 1, "scanlineCount": 260}),
        ("shadow-mask-arcade", "Arcade Shadow Mask",
         {"maskType": 3, "maskPitch": 4, "scanlineCount": 224,
          "scanlineStrength": 75, "overscan": 10}),
        ("rf-antenna", "RF Antenna",
         {"signalType": 3, "signalNoise": 55, "rfInterference": 60,
          "chromaBleed": 34, "dotCrawl": 75, "rainbowAmount": 60}),
        ("composite-ntsc", "Composite NTSC",
         {"signalType": 2, "dotCrawl": 80, "rainbowAmount": 70, "chromaBleed": 26}),
        ("worn-tube", "Worn Tube",
         {"brightness": 88, "contrast": 92, "misconvergence": 7,
          "persistence": 55, "halation": 60, "whiteBalance": 38}),
        ("bright-arcade", "Bright Arcade",
         {"brightness": 145, "bloomStrength": 70, "halation": 55,
          "saturation": 140, "scanlineStrength": 55}),
        ("curved-bubble", "Curved Bubble Screen",
         {"curvature": 75, "cornerRoundness": 80, "overscan": 14, "showBezel": True}),
        ("interlaced-broadcast", "Interlaced Broadcast",
         {"interlace": 90, "scanlineCount": 480, "rollingBar": 35}),
        ("power-off", "Power Collapse",
         {"powerCollapse": 82, "brightness": 160, "bloomStrength": 90}),
        ("degauss-hit", "Degauss Hit",
         {"degauss": 80, "misconvergence": 12, "rainbowAmount": 45}),
        ("clean-retro", "Clean Retro",
         {"signalType": 0, "scanlineStrength": 40, "maskStrength": 30,
          "curvature": 10, "signalNoise": 0, "dotCrawl": 0, "chromaBleed": 3}),
    ),
    [(1.0, r"""
// Signal pass: bandwidth-limit chroma, add NTSC artefacts.
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    int signal = int(floor(signalType + 0.5));
    float bleedScale = signal == 0 ? 0.12 : signal == 1 ? 0.45
                     : signal == 2 ? 1.0 : 1.5;
    float bleed = chromaBleed * bleedScale;
    vec4 sharp = fx_src(uv);
    // Horizontal chroma low-pass: 9 taps along x in YIQ space.
    vec3 yiq = vec3(0.0);
    float wsum = 0.0;
    for (int i = -4; i <= 4; i++) {
        float w = exp(-float(i * i) * 0.28);
        vec2 suv = uv + fx_uv(vec2(float(i) * max(bleed, 0.5) * 0.4, 0.0));
        yiq += sb_rgb2yiq(fx_straight(fx_src(suv)).rgb) * w;
        wsum += w;
    }
    yiq /= max(wsum, 0.001);
    vec3 sharpYiq = sb_rgb2yiq(fx_straight(sharp).rgb);
    // Luma stays sharp (less so on RF), chroma comes from the low-pass.
    float lumaKeep = signal == 3 ? 0.55 : signal == 2 ? 0.8 : 1.0;
    vec3 outYiq = vec3(mix(yiq.x, sharpYiq.x, lumaKeep), yiq.yz);
    vec3 col = sb_yiq2rgb(outYiq);
    // Dot crawl: subcarrier checkerboard crawling on chroma edges.
    float chromaEdge = length(yiq.yz - sharpYiq.yz);
    vec2 pxPos = uv * aurea.region.zw;
    float crawlPhase = (pxPos.x + pxPos.y) * 3.14159265
                     + t * 60.0 + seed;
    float crawl = sin(crawlPhase) * chromaEdge * 2.4
                * (dotCrawl * 0.01) * (signal >= 2 ? 1.0 : 0.25);
    col += vec3(crawl);
    // Rainbow artefacts on fine luma detail (cross-colour).
    float detail = abs(sharpYiq.x - yiq.x);
    vec3 rainbow = fx_hsv2rgb(vec3(fract(pxPos.x * 0.021 + t * 0.7), 0.75, 1.0));
    col += rainbow * detail * (rainbowAmount * 0.01)
         * (signal >= 2 ? 0.9 : 0.2);
    // Signal noise + RF interference bands.
    float n = fx_hash(floor(pxPos / 2.0) + floor(t * 30.0) + seed);
    col += (n - 0.5) * (signalNoise * 0.01) * 0.55;
    float rf = sin(uv.y * 320.0 - t * 47.0) * sin(uv.x * 24.0 + t * 3.0);
    col += vec3(rf) * (rfInterference * 0.01) * 0.16;
    col += vec3(0.9, 0.3, 0.6) * max(rf, 0.0) * (rfInterference * 0.01) * 0.08;
    return fx_out(vec4(col, fx_straight(sharp).a));
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    // Geometry: curvature, pincushion, tilt, overscan, power collapse.
    vec2 cuv = uv - 0.5;
    cuv = fx_rot(cuv, geometryTilt * 0.0174533);
    float r2 = dot(cuv, cuv);
    cuv *= 1.0 + r2 * (curvature * 0.01) * 0.85
         + r2 * r2 * (geometryPin * 0.01) * 0.6;
    cuv /= 1.0 + overscan * 0.01;
    float collapse = powerCollapse * 0.01;
    cuv.y /= max(1.0 - collapse * 0.985, 0.015);
    cuv.x /= max(1.0 - collapse * collapse * 0.9, 0.05);
    // Degauss wobble decays like a struck tube.
    float degaussK = (degauss * 0.01) * exp(-fract(t * 0.25) * 3.0);
    cuv += vec2(sin(uv.y * 40.0 + t * 30.0), cos(uv.x * 34.0 - t * 26.0))
         * degaussK * 0.012;
    vec2 work = cuv + 0.5;
    // Rounded screen corners / bezel.
    vec2 cornerQ = abs(cuv) * 2.0;
    float cornerD = length(max(cornerQ - (1.0 - cornerRoundness * 0.01 * 0.45),
                               0.0));
    float screenMask = smoothstep(0.46, 0.40, cornerD)
                     * sb_inside(work);
    vec2 px = fx_uv(vec2(1.0, 1.0));
    // Misconvergence: R/B sampled apart, worse toward the edges.
    vec2 conv = (uv - 0.5) * misconvergence * px * 2.2
              + vec2(misconvergence * px.x * 0.35, 0.0);
    vec4 center = textureLod(fxa, work, 0.0);
    vec4 col4 = center;
    col4.r = textureLod(fxa, work + conv, 0.0).r;
    col4.b = textureLod(fxa, work - conv, 0.0).b;
    // Interlace combing: alternate fields offset on moving edges.
    float field = mod(floor(t * 60.0), 2.0);
    float lineParity = mod(floor(work.y * scanlineCount), 2.0);
    if (interlace > 0.5 && lineParity != field) {
        vec4 other = textureLod(fxa, work + vec2(px.x * 3.0, 0.0), 0.0);
        col4 = mix(col4, other, interlace * 0.01 * 0.55);
    }
    vec4 straight = fx_straight(col4);
    vec3 col = straight.rgb;
    // Beam scanlines: bright areas bloom wider, dark gaps stay dark.
    float linePhase = fract(work.y * scanlineCount);
    float lum = fx_luma(col);
    float beam = mix(beamWidth * 0.01, 1.0, clamp(lum * 1.4, 0.0, 1.0));
    float beamProfile = smoothstep(0.0, beam * (0.4 + beamSoftness * 0.01),
                                   linePhase)
                      * smoothstep(1.0, 1.0 - beam * (0.4 + beamSoftness * 0.01),
                                   linePhase);
    float scanK = mix(1.0, 0.25 + 0.75 * beamProfile,
                      scanlineStrength * 0.01);
    col *= scanK;
    // Phosphor mask.
    int mask = int(floor(maskType + 0.5));
    if (mask > 0) {
        vec2 mpos = uv * aurea.region.zw / max(maskPitch, 1.0);
        vec3 maskCol = vec3(1.0);
        if (mask == 1) {          // aperture grille: vertical RGB stripes
            float s = mod(floor(mpos.x), 3.0);
            maskCol = vec3(s < 0.5 ? 1.35 : 0.45,
                           (s > 0.5 && s < 1.5) ? 1.35 : 0.45,
                           s > 1.5 ? 1.35 : 0.45);
        } else if (mask == 2) {   // slot mask: staggered slots
            float rowOff = mod(floor(mpos.y), 2.0) * 1.5;
            float s = mod(floor(mpos.x + rowOff), 3.0);
            float slot = step(0.25, fract(mpos.y * 0.5));
            maskCol = vec3(s < 0.5 ? 1.3 : 0.5,
                           (s > 0.5 && s < 1.5) ? 1.3 : 0.5,
                           s > 1.5 ? 1.3 : 0.5) * mix(0.55, 1.0, slot);
        } else {                  // shadow mask: dot triads
            vec2 cell = fract(mpos) - 0.5;
            float d = length(cell * vec2(1.0, 1.25));
            float dotK = smoothstep(0.52, 0.3, d);
            float s = mod(floor(mpos.x) + floor(mpos.y), 3.0);
            vec3 tint = vec3(s < 0.5 ? 1.3 : 0.55,
                             (s > 0.5 && s < 1.5) ? 1.3 : 0.55,
                             s > 1.5 ? 1.3 : 0.55);
            maskCol = tint * mix(0.35, 1.15, dotK);
        }
        col *= mix(vec3(1.0), maskCol, maskStrength * 0.01);
    }
    // Halation + bloom from a blurred highlight copy.
    vec4 blur = fx_blur_tex(fxa, work, 12.0, 32);
    vec3 glow = fx_straight(fx_bright(blur, 0.18, 0.4)).rgb;
    col += glow * vec3(1.0, 0.82, 0.62) * (halation * 0.01) * 0.55;
    col += glow * (bloomStrength * 0.01) * 0.5;
    // Phosphor persistence: previous input frame trails behind.
    if (persistence > 0.5) {
        vec4 prev = textureLod(aurea_history, work, 0.0);
        col = mix(col, fx_straight(prev).rgb * scanK,
                  persistence * 0.01 * 0.55);
    }
    // Rolling scan bar (camera filming a screen).
    float barPos = fract(t * rollingSpeed);
    float bar = exp(-pow((uv.y - barPos) * 7.0, 2.0));
    col *= 1.0 - bar * (rollingBar * 0.01) * 0.45;
    col += vec3(0.75, 0.85, 1.0) * bar * (rollingBar * 0.01) * 0.06;
    // Tube grade: brightness/contrast/saturation/gamma/white balance.
    col *= brightness * 0.01;
    col = (col - 0.18) * (contrast * 0.01) + 0.18;
    col = sb_sat(col, saturation * 0.01);
    col = pow(max(col, vec3(0.0)), vec3(1.0 / max(gammaCurve, 0.1)));
    col *= vec3(1.0 + whiteBalance * 0.0018, 1.0,
                1.0 - whiteBalance * 0.0018);
    col = mix(col, col * vec3(0.92, 1.05, 0.95), phosphorTint * 0.01);
    // Power collapse bright line.
    col += vec3(1.0) * collapse * exp(-pow((uv.y - 0.5) * 60.0, 2.0)) * 1.6;
    vec3 finalCol = col;
    float finalAlpha = straight.a;
    if (showBezel > 0.5) {
        finalCol = mix(bezelColor.rgb, col, screenMask);
        finalAlpha = max(finalAlpha, 1.0 - screenMask);
    } else {
        finalCol = col * screenMask;
        finalAlpha = straight.a * screenMask;
    }
    vec4 outCol = fx_out(vec4(finalCol, finalAlpha));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=192, uses=["history"],
)


# ============================================================ LoFi
# Era-based degradation chain: resolution drop, chroma subsampling
# bleed, soft focus, faded blacks, colour cast, grain, vignette,
# frame jitter. Presets are the decades/cameras.
plugin(
    "lofi", "FredPelle", "fredpelle", "LoFi", "FredPelle Retro",
    "Lo-fi degradation by era: resolution drop, chroma bleed, soft "
    "focus, faded blacks, colour casts, tape grain, frame jitter and "
    "vignette, with presets from 70s film to early digital and toy "
    "cameras.",
    [
        E("era", "Era",
          ["Custom", "1970s Film", "1980s VHS", "1990s Camcorder",
           "Early Digital", "Toy Camera", "Photocopy", "Super 8"], 3),
        F("eraAmount", "Era Amount (%)", 80, 0, 150),
        F("resolutionDrop", "Resolution Drop (%)", 45, 0, 95),
        F("pixelSize", "Pixel Size (px)", 3, 1, 24),
        F("softFocus", "Soft Focus (px)", 5, 0, 60),
        F("chromaBleed", "Chroma Bleed (px)", 16, 0, 90),
        F("chromaDelay", "Chroma Delay (px)", 6, -60, 60),
        F("fadedBlacks", "Faded Blacks (%)", 30, 0, 100),
        F("highlightRollOff", "Highlight Roll-Off (%)", 40, 0, 100),
        F("colorCastAmount", "Color Cast (%)", 35, 0, 100),
        C("castColor", "Cast Color", "#FFD9A8"),
        F("saturationLoss", "Saturation Loss (%)", 25, 0, 100),
        F("contrastLoss", "Contrast Loss (%)", 20, 0, 100),
        F("tapeGrain", "Tape Grain (%)", 35, 0, 100),
        F("grainChroma", "Colored Grain (%)", 45, 0, 100),
        F("frameJitter", "Frame Jitter (px)", 3, 0, 30),
        F("jitterSpeed", "Jitter Speed (Hz)", 7, 0, 30),
        F("rollingShutter", "Rolling Shutter (%)", 12, 0, 100),
        F("lightLeak", "Light Leak (%)", 18, 0, 150),
        C("leakColor", "Leak Color", "#FF7A3C"),
        P("leakPosition", "Leak Position", [0.92, 0.15]),
        F("dustAmount", "Dust & Scratches (%)", 15, 0, 100),
        F("halationAmount", "Halation (%)", 25, 0, 150),
        F("vignetteEra", "Era Vignette (%)", 40, 0, 100),
        F("aspectCrop", "Aspect Crop (%)", 0, 0, 60),
        E("cropRatio", "Crop Ratio",
          ["4:3", "3:2", "16:9 Letterbox", "1:1 Square"], 0),
        F("interlaceAmount", "Interlace (%)", 20, 0, 100),
        F("dropoutAmount", "Dropouts (%)", 10, 0, 100),
        F("wowFlutter", "Wow & Flutter (%)", 15, 0, 100),
        F("monoAmount", "Mono Mix (%)", 0, 0, 100),
        F("blackLevel", "Black Level (%)", 0, -50, 100),
        F("verticalBleed", "Vertical Color Bleed (%)", 10, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 6, 0, 999),
    ],
    presets(
        ("default", "90s Camcorder", {"era": 3, "eraAmount": 80}),
        ("seventies-film", "1970s Film",
         {"era": 1, "castColor": "#FFC98A", "fadedBlacks": 45, "lightLeak": 40,
          "dustAmount": 45, "saturationLoss": 35}),
        ("eighties-vhs", "1980s VHS",
         {"era": 2, "chromaBleed": 34, "interlaceAmount": 55, "dropoutAmount": 30,
          "frameJitter": 6}),
        ("early-digital", "Early Digital 2003",
         {"era": 4, "pixelSize": 5, "resolutionDrop": 65, "saturationLoss": 10,
          "highlightRollOff": 75, "tapeGrain": 18}),
        ("toy-camera", "Toy Camera",
         {"era": 5, "vignetteEra": 80, "lightLeak": 65, "softFocus": 12,
          "castColor": "#A8FFD9", "aspectCrop": 35, "cropRatio": 3}),
        ("photocopy", "Photocopy",
         {"era": 6, "saturationLoss": 95, "contrastLoss": 0, "tapeGrain": 55,
          "fadedBlacks": 15, "gradeContrast": 140}),
        ("super-8", "Super 8",
         {"era": 7, "frameJitter": 9, "jitterSpeed": 12, "dustAmount": 60,
          "halationAmount": 55, "vignetteEra": 60}),
        ("faded-memory", "Faded Memory",
         {"fadedBlacks": 65, "highlightRollOff": 70, "saturationLoss": 55,
          "softFocus": 14, "halationAmount": 65, "castColor": "#FFE9C9"}),
        ("security-cam", "Security Cam",
         {"saturationLoss": 80, "resolutionDrop": 70, "interlaceAmount": 70,
          "castColor": "#B9FFC9", "tapeGrain": 60, "aspectCrop": 25}),
        ("dreamy-lofi", "Dreamy LoFi",
         {"softFocus": 22, "halationAmount": 90, "bloomAmount": 45,
          "fadedBlacks": 40, "lightLeak": 45}),
        ("gritty-tape", "Gritty Tape",
         {"tapeGrain": 80, "dropoutAmount": 45, "wowFlutter": 55,
          "chromaBleed": 40, "contrastLoss": 35}),
        ("warm-nostalgia", "Warm Nostalgia",
         {"castColor": "#FFB877", "colorCastAmount": 60, "gradeTemperature": 30,
          "vignetteEra": 50, "grainAmount": 25}),
        ("cold-digital", "Cold Digital",
         {"castColor": "#A8C8FF", "colorCastAmount": 45, "saturationLoss": 30,
          "pixelSize": 4, "gradeTemperature": -25}),
        ("barely-there", "Barely There",
         {"eraAmount": 35, "resolutionDrop": 20, "tapeGrain": 15,
          "fadedBlacks": 15, "softFocus": 3}),
    ),
    [(0.5, r"""
// Half-res base: soft focus + halation source.
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(softFocus, 1.0), 32);
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float eraK = eraAmount * 0.01;
    int eraI = int(floor(era + 0.5));
    // Era character multipliers (Custom = neutral).
    float resMul = 1.0; float chromaMul = 1.0; float grainMul = 1.0;
    float fadeMul = 1.0; float jitterMul = 1.0;
    if (eraI == 1) { resMul = 0.7; grainMul = 1.5; fadeMul = 1.4; }
    else if (eraI == 2) { chromaMul = 1.7; jitterMul = 1.6; grainMul = 1.2; }
    else if (eraI == 4) { resMul = 1.6; chromaMul = 0.5; grainMul = 0.6; }
    else if (eraI == 5) { fadeMul = 1.3; grainMul = 0.8; }
    else if (eraI == 6) { grainMul = 1.8; chromaMul = 0.2; }
    else if (eraI == 7) { jitterMul = 2.2; grainMul = 1.6; fadeMul = 1.2; }
    vec2 work = uv;
    // Frame jitter + wow/flutter (slow vertical wander).
    float jTick = floor(t * max(jitterSpeed, 0.1));
    vec2 jitter = (vec2(fx_hash(vec2(jTick, seed)),
                        fx_hash(vec2(seed, jTick))) - 0.5)
                * frameJitter * jitterMul * eraK;
    work += fx_uv(jitter);
    work.y += sin(t * 0.9 + seed) * (wowFlutter * 0.01) * eraK * 0.006;
    work.x += sin(uv.y * 90.0 + t * 22.0) * (wowFlutter * 0.01) * 0.0012;
    // Rolling shutter skew.
    work.x += (uv.y - 0.5) * (rollingShutter * 0.01) * eraK * 0.05
            * sin(t * 2.3);
    // Resolution drop: quantise to chunky pixels, blended by amount.
    float cell = max(pixelSize * resMul * (0.4 + resolutionDrop * 0.01), 1.0);
    vec2 grid = aurea.region.zw / cell;
    vec2 pixUv = (floor(work * grid) + 0.5) / grid;
    vec2 sampleUv = mix(work, pixUv, clamp(resolutionDrop * 0.01 * eraK, 0.0, 1.0));
    vec4 sharp = fx_src(sampleUv);
    vec4 soft = textureLod(fxa, sampleUv, 0.0);
    vec4 base = mix(sharp, soft, clamp(softFocus / 30.0, 0.0, 0.85) * eraK);
    // Chroma bleed + delay in YIQ: luma from base, chroma smeared/delayed.
    vec3 yiq = sb_rgb2yiq(fx_straight(base).rgb);
    vec3 chromaSum = vec3(0.0);
    float wsum = 0.0;
    float bleed = chromaBleed * chromaMul * eraK;
    for (int i = -3; i <= 3; i++) {
        float w = exp(-float(i * i) * 0.35);
        vec2 cuv = sampleUv + fx_uv(vec2(float(i) * max(bleed, 0.5) * 0.35
                                         + chromaDelay * eraK, 0.0));
        chromaSum += sb_rgb2yiq(fx_straight(fx_src(cuv)).rgb) * w;
        wsum += w;
    }
    chromaSum /= max(wsum, 0.001);
    vec3 col = sb_yiq2rgb(vec3(yiq.x, chromaSum.yz));
    // Faded blacks + highlight roll-off + contrast/saturation loss.
    float fade = fadedBlacks * 0.01 * fadeMul * eraK;
    col = col * (1.0 - fade * 0.55) + vec3(fade * 0.16);
    float roll = highlightRollOff * 0.01 * eraK;
    col = mix(col, col / (1.0 + max(col - 0.55, vec3(0.0)) * 1.6), roll);
    col = (col - 0.18) * (1.0 - contrastLoss * 0.01 * eraK * 0.7) + 0.18;
    col = sb_sat(col, 1.0 - saturationLoss * 0.01 * eraK);
    // Colour cast toward the cast colour in the shadows/mids.
    float lum = fx_luma(col);
    col = mix(col, castColor.rgb * (0.25 + lum),
              clamp(colorCastAmount * 0.01 * eraK, 0.0, 1.0) * 0.55);
    // Halation glow.
    vec3 glow = fx_straight(fx_bright(soft, 0.22, 0.4)).rgb;
    col += glow * vec3(1.0, 0.72, 0.5) * (halationAmount * 0.01) * eraK * 0.6;
    // Light leak from a corner.
    float leakD = length((uv - leakPosition) * vec2(1.0, 1.4));
    col += leakColor.rgb * exp(-leakD * leakD * 4.5)
         * (lightLeak * 0.01) * eraK * 0.8;
    // Tape grain, partly coloured.
    float gTick = floor(t * 24.0);
    vec2 gPos = floor(uv * aurea.region.zw / 2.0);
    float gMono = fx_hash(gPos + gTick * 1.71 + seed) - 0.5;
    vec3 gCol = vec3(fx_hash(gPos + gTick + seed),
                     fx_hash(gPos * 1.3 + gTick + seed),
                     fx_hash(gPos * 1.7 + gTick + seed)) - 0.5;
    vec3 grain = mix(vec3(gMono), gCol, grainChroma * 0.01);
    col += grain * (tapeGrain * 0.01) * grainMul * eraK * 0.4;
    // Dust specks + vertical scratches.
    float dust = step(0.997 - dustAmount * 0.00012,
                      fx_hash(floor(uv * aurea.region.zw / 3.0)
                              + floor(t * 8.0) + seed));
    col += vec3(dust) * 0.5 * eraK;
    float scratchX = fx_hash(vec2(floor(uv.x * aurea.region.z), seed));
    float scratch = step(0.9985 - dustAmount * 0.00008, scratchX)
                  * step(0.4, fx_noise(vec2(uv.y * 6.0, seed)));
    col += vec3(scratch) * 0.35 * eraK;
    // Interlace: alternate lines dimmed/shifted.
    float line = mod(floor(uv.y * aurea.region.w / 2.0), 2.0);
    col *= 1.0 - line * (interlaceAmount * 0.01) * eraK * 0.35;
    // Dropouts: brief white/black streaks.
    float dropRow = floor(uv.y * 90.0);
    float dropRnd = fx_hash(vec2(dropRow, floor(t * 6.0) + seed * 0.43));
    if (dropRnd < dropoutAmount * 0.01 * eraK * 0.12) {
        float streak = smoothstep(0.0, 0.25, uv.x)
                     * smoothstep(1.0, 0.6, uv.x);
        col = mix(col, vec3(0.92), streak * 0.8);
    }
    // Era vignette.
    float vd = length((uv - 0.5) * vec2(1.0, 1.25)) * 1.5;
    col *= 1.0 - smoothstep(0.55, 1.25, vd) * (vignetteEra * 0.01) * eraK;
    // Mono mix, black level, vertical colour bleed smear.
    col = mix(col, vec3(fx_luma(col)), monoAmount * 0.01 * eraK);
    col += vec3(blackLevel * 0.01) * 0.12;
    vec3 above = fx_straight(fx_src(sampleUv - fx_uv(vec2(0.0, 18.0)))).rgb;
    col = mix(col, above, (verticalBleed * 0.01) * eraK * 0.22);
    float alpha = fx_straight(base).a;
    // Aspect crop bars.
    if (aspectCrop > 0.5) {
        int ratio = int(floor(cropRatio + 0.5));
        float barY = aspectCrop * 0.01 * 0.28;
        float barX = aspectCrop * 0.01 * 0.28;
        if (ratio == 0) barX *= 0.6;
        else if (ratio == 1) barY *= 0.55;
        else if (ratio == 2) barX = 0.0;
        else barY *= 0.4;
        if (uv.y < barY || uv.y > 1.0 - barY
            || uv.x < barX || uv.x > 1.0 - barX) {
            col = vec3(0.008);
            alpha = 1.0;
        }
    }
    vec4 outCol = fx_out(vec4(col, alpha));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=192,
)

# ---- Shared VHS tape core (used by both VHScam variants) ----
# Both plugins declare the same tape parameter ids so this code is valid
# in either. YIQ split: sharp luma, low-passed + delayed chroma,
# per-line wobble, rolling tracking band, head-switching tear at the
# bottom, tape noise and dropout streaks.
VHS_TAPE_GLSL = r"""
vec4 vhs_tape(vec2 uv, float t) {
    vec2 res = aurea.region.zw;
    vec2 work = uv;
    // Vertical shake (whole frame) + per-line wobble (tape path).
    float vShake = (fx_noise(vec2(t * 3.1, seed * 0.37)) - 0.5)
                 * (vShakeAmount * 0.01) * 0.02;
    work.y += vShake;
    float lineId = floor(uv.y * res.y / 2.0);
    float wobble = (fx_noise(vec2(lineId * 0.14, t * 2.2 + seed)) - 0.5)
                 * (lineWobble * 0.01) * 0.012;
    work.x += wobble;
    // Tracking band: a noisy horizontal band that rolls through.
    float trackPos = fract(t * trackingSpeed * 0.12 + seed * 0.07);
    float trackDist = abs(uv.y - trackPos);
    float trackBand = smoothstep(trackingWidth * 0.01, 0.0, trackDist)
                    * (trackingAmount * 0.01);
    work.x += trackBand * (fx_hash(vec2(lineId, floor(t * 24.0))) - 0.5) * 0.09;
    // Head-switching tear near the bottom edge.
    float headZone = smoothstep(1.0 - headSwitchHeight * 0.01, 1.0, uv.y);
    float headTear = headZone * (headSwitchAmount * 0.01);
    work.x += headTear * (0.03 + 0.05 * fx_noise(vec2(t * 5.0, seed)));
    work.y -= headTear * 0.012;
    // Glitch bursts: random slice shoves.
    float gTick = floor(t * 3.0);
    float gFire = step(1.0 - glitchProbability * 0.01,
                       fx_hash(vec2(gTick, seed * 0.83)));
    float sliceId = floor(uv.y * 28.0);
    float sliceRnd = fx_hash(vec2(sliceId, gTick + seed));
    if (gFire > 0.5 && sliceRnd < glitches * 0.01 * 0.6) {
        work.x += (sliceRnd - 0.5) * (glitches * 0.01) * 0.22;
    }
    // Aspect ratio squeeze (4:3 pillarbox feel).
    float squeeze = aspectRatio * 0.01;
    work.x = 0.5 + (work.x - 0.5) / max(1.0 - squeeze * 0.22, 0.4);
    // Sample: luma sharp, chroma low-passed and delayed (YIQ).
    vec4 sharp = fx_src(work);
    vec3 sharpYiq = sb_rgb2yiq(fx_straight(sharp).rgb);
    vec3 chromaSum = vec3(0.0);
    float wsum = 0.0;
    for (int i = -4; i <= 4; i++) {
        float w = exp(-float(i * i) * 0.3);
        vec2 cuv = work + fx_uv(vec2(float(i) * max(chromaBleed, 0.5) * 0.38
                                     + chromaDelay, 0.0));
        chromaSum += sb_rgb2yiq(fx_straight(fx_src(cuv)).rgb) * w;
        wsum += w;
    }
    chromaSum /= max(wsum, 0.001);
    // Sharpness: luma unsharp against a small blur.
    vec4 blur = fx_blur_src(work, 3.0, 16);
    float blurLuma = fx_luma(fx_straight(blur).rgb);
    float luma = sharpYiq.x + (sharpYiq.x - blurLuma) * (sharpness * 0.01 - 0.5);
    vec3 col = sb_yiq2rgb(vec3(luma, chromaSum.yz * (chromaAmount * 0.01)));
    // Camera grade: exposure, gamma, shadows, brightness.
    col *= exposure * 0.01;
    col = pow(max(col, vec3(0.0)), vec3(1.0 / max(gammaCurve, 0.1)));
    col += vec3(shadows * 0.01) * (1.0 - clamp(fx_luma(col), 0.0, 1.0)) * 0.25;
    col *= brightness * 0.01;
    // Tracking band noise + static + flicker.
    float n = fx_hash(floor(uv * res / 2.0) + floor(t * 30.0) + seed);
    col = mix(col, vec3(n), trackBand * 0.75);
    col += (n - 0.5) * (staticAmount * 0.01) * 0.5;
    float flick = 1.0 - (flickerAmount * 0.01) * 0.3
                * fx_hash(vec2(floor(t * 18.0), seed * 0.29));
    col *= flick;
    // Mosaic blocks (digital zoom / censorship blocks).
    if (mosaicAmount > 0.5) {
        vec2 grid = res / max(mosaicSize, 2.0);
        vec2 pixUv = (floor(uv * grid) + 0.5) / grid;
        vec3 pixCol = fx_straight(fx_src(pixUv)).rgb;
        col = mix(col, pixCol, clamp(mosaicAmount * 0.01, 0.0, 1.0));
    }
    // Interlace combing.
    float line = mod(floor(uv.y * res.y / 2.0), 2.0);
    col *= 1.0 - line * (interlaceAmount * 0.01) * 0.32;
    // Dropout streaks.
    float dropRow = floor(uv.y * 110.0);
    float dropRnd = fx_hash(vec2(dropRow, floor(t * 7.0) + seed * 0.51));
    if (dropRnd < dropoutAmount * 0.01 * 0.14) {
        float streak = smoothstep(0.0, 0.3, uv.x) * smoothstep(1.0, 0.55, uv.x);
        col = mix(col, vec3(0.9), streak * 0.85);
    }
    float alpha = fx_straight(sharp).a;
    if (squeeze > 0.5 && (work.x < 0.0 || work.x > 1.0)) {
        col = vec3(0.01);
        alpha = 1.0;
    }
    return fx_out(vec4(col, alpha));
}
"""

VHS_TAPE_PARAMS = [
    F("glitches", "Glitches (%)", 35, 0, 100),
    F("glitchProbability", "Glitch Probability (%)", 30, 0, 100),
    F("trackingAmount", "Tracking (%)", 30, 0, 100),
    F("trackingWidth", "Tracking Band Width (%)", 14, 1, 60),
    F("trackingSpeed", "Tracking Roll Speed", 1.0, 0, 6),
    F("headSwitchAmount", "Head Switching (%)", 55, 0, 100),
    F("headSwitchHeight", "Head Switch Height (%)", 7, 1, 30),
    F("lineWobble", "Line Wobble (%)", 35, 0, 100),
    F("vShakeAmount", "V.Shake (%)", 25, 0, 100),
    F("chromaBleed", "Chroma Bleed (px)", 22, 0, 90),
    F("chromaDelay", "Chroma Delay (px)", 8, -60, 60),
    F("chromaAmount", "Chroma (%)", 115, 0, 300),
    F("sharpness", "Sharpness (%)", 55, 0, 200),
    F("exposure", "Exposure (%)", 104, 20, 300),
    F("gammaCurve", "Gamma", 1.08, 0.4, 2.5),
    F("shadows", "Shadows (%)", 18, -100, 100),
    F("brightness", "Brightness (%)", 103, 20, 250),
    F("staticAmount", "Static (%)", 22, 0, 100),
    F("flickerAmount", "Flicker (%)", 20, 0, 100),
    F("mosaicAmount", "Mosaic (%)", 0, 0, 100),
    F("mosaicSize", "Mosaic Size (px)", 18, 4, 120),
    F("interlaceAmount", "Interlace (%)", 40, 0, 100),
    F("dropoutAmount", "Dropouts (%)", 25, 0, 100),
    F("aspectRatio", "Aspect Ratio Squeeze (%)", 0, 0, 100),
]


# ============================================================ FredPelle VHScam
# Original: one-click VHS camera looks (Broadcast 1/2, Camcorder 1/2/3,
# Point & Shoot, Pro Camcorder, Surveillance, Thermal) with Glitches,
# Overlays, Mosaic, Static, Flicker, V.Shake, Interlace, aspect ratio,
# exposure, gamma, shadows, brightness, chroma, sharpness.
plugin(
    "fredpelle-vhscam", "FredPelle", "fredpelle", "FredPelle VHScam",
    "FredPelle Retro",
    "One-click VHS camera: Broadcast, Camcorder, Point & Shoot, Pro "
    "Camcorder, Surveillance and Thermal presets, tape glitches, "
    "tracking and head-switching, plus a procedural camcorder OSD "
    "(REC, battery, corner brackets, date and timecode).",
    [
        E("cameraPreset", "Camera Preset",
          ["Custom", "Broadcast 1", "Broadcast 2", "Camcorder 1",
           "Camcorder 2", "Camcorder 3", "Point & Shoot", "Pro Camcorder",
           "Surveillance", "Thermal"], 3),
        F("presetAmount", "Preset Amount (%)", 85, 0, 150),
    ] + VHS_TAPE_PARAMS + [
        F("overlays", "Overlays (%)", 80, 0, 100),
        B("showRec", "Show REC Indicator", True),
        B("showBattery", "Show Battery", True),
        F("batteryLevel", "Battery Level (%)", 72, 0, 100),
        B("showCorners", "Show Corner Brackets", True),
        B("showDate", "Show Date Stamp", True),
        I("osdYear", "OSD Year", 1994, 1970, 2035),
        I("osdMonth", "OSD Month", 8, 1, 12),
        I("osdDay", "OSD Day", 21, 1, 31),
        B("showTimecode", "Show Timecode", True),
        I("osdHour", "OSD Start Hour", 15, 0, 23),
        I("osdMinute", "OSD Start Minute", 42, 0, 59),
        F("osdSize", "OSD Size (%)", 100, 40, 220),
        C("osdColor", "OSD Color", "#F4F7FF"),
        F("osdGlow", "OSD Glow (%)", 45, 0, 150),
        F("thermalAmount", "Thermal Amount (%)", 0, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 8, 0, 999),
    ],
    presets(
        ("default", "Camcorder 1", {"cameraPreset": 3, "overlays": 80}),
        ("broadcast-1", "Broadcast 1",
         {"cameraPreset": 1, "glitches": 12, "staticAmount": 8,
          "chromaBleed": 10, "overlays": 35, "sharpness": 80}),
        ("broadcast-2", "Broadcast 2",
         {"cameraPreset": 2, "glitches": 22, "trackingAmount": 18,
          "brightness": 110, "overlays": 45}),
        ("camcorder-2", "Camcorder 2",
         {"cameraPreset": 4, "glitches": 50, "vShakeAmount": 45,
          "flickerAmount": 35, "osdYear": 1997}),
        ("camcorder-3", "Camcorder 3 (Worn)",
         {"cameraPreset": 5, "glitches": 75, "trackingAmount": 65,
          "dropoutAmount": 55, "staticAmount": 45, "batteryLevel": 18}),
        ("point-and-shoot", "Point & Shoot",
         {"cameraPreset": 6, "exposure": 122, "sharpness": 35,
          "chromaAmount": 140, "overlays": 90}),
        ("pro-camcorder", "Pro Camcorder",
         {"cameraPreset": 7, "glitches": 8, "chromaBleed": 8,
          "sharpness": 95, "interlaceAmount": 55, "overlays": 60}),
        ("surveillance", "Surveillance",
         {"cameraPreset": 8, "chromaAmount": 25, "staticAmount": 40,
          "aspectRatio": 55, "osdColor": "#D8FFE2", "flickerAmount": 40}),
        ("thermal", "Thermal Camera",
         {"cameraPreset": 9, "thermalAmount": 100, "overlays": 70,
          "staticAmount": 15}),
        ("birthday-94", "Birthday Tape '94",
         {"osdYear": 1994, "osdMonth": 5, "osdDay": 14, "vShakeAmount": 55,
          "glitches": 40, "gradeTemperature": 22}),
        ("no-osd", "Clean Tape (No OSD)",
         {"overlays": 0, "glitches": 28, "trackingAmount": 22}),
        ("mosaic-face", "Mosaic Blocks",
         {"mosaicAmount": 70, "mosaicSize": 26, "overlays": 65}),
        ("dying-battery", "Dying Battery",
         {"batteryLevel": 6, "flickerAmount": 65, "brightness": 82,
          "trackingAmount": 70, "glitches": 65}),
        ("four-three", "4:3 Pillarbox",
         {"aspectRatio": 80, "cameraPreset": 4, "overlays": 85}),
    ),
    [(1.0, VHS_TAPE_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 col = vhs_tape(uv, aurea.time.x);
    // Camera preset character on top of the tape core.
    int preset = int(floor(cameraPreset + 0.5));
    float k = presetAmount * 0.01;
    vec4 straight = fx_straight(col);
    vec3 c = straight.rgb;
    if (preset == 1 || preset == 7) {          // Broadcast / Pro: clean
        c = sb_sat(c, 1.0 + 0.12 * k);
        c *= 1.0 + 0.05 * k;
    } else if (preset == 2) {                  // Broadcast 2: warm studio
        c *= vec3(1.0 + 0.07 * k, 1.0, 1.0 - 0.07 * k);
    } else if (preset >= 3 && preset <= 5) {   // Camcorders: consumer look
        c = sb_sat(c, 1.0 + 0.18 * k);
        c = mix(c, c * vec3(1.04, 0.99, 0.94), k);
    } else if (preset == 6) {                  // Point & Shoot: punchy
        c = sb_sat(c, 1.0 + 0.3 * k);
        c = (c - 0.18) * (1.0 + 0.15 * k) + 0.18;
    } else if (preset == 8) {                  // Surveillance: green-grey
        float lum = fx_luma(c);
        c = mix(c, vec3(lum) * vec3(0.85, 1.08, 0.9), 0.75 * k);
    }
    // Thermal palette (preset or manual amount).
    float thermalK = clamp(thermalAmount * 0.01
                           + (preset == 9 ? k : 0.0), 0.0, 1.0);
    if (thermalK > 0.01) {
        float lum = clamp(fx_luma(c), 0.0, 1.0);
        vec3 thermal = fx_hsv2rgb(vec3(mix(0.72, 0.0, lum), 0.95,
                                       0.25 + lum * 0.95));
        c = mix(c, thermal, thermalK);
    }
    return fx_out(vec4(c, straight.a));
}
"""),
     (1.0, r"""
// Camcorder OSD drawn procedurally: REC dot, battery, corner brackets,
// 7-segment date + running timecode. No font assets.
float osd_digit(vec2 p, vec2 origin, vec2 size, float digit) {
    vec2 q = (p - origin) / size;
    if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return 0.0;
    return sb_seg_digit(q, digit);
}
float osd_number(vec2 p, vec2 origin, vec2 size, float value, float digits) {
    float cov = 0.0;
    float v = value;
    for (int i = 0; i < 4; i++) {
        if (float(i) >= digits) break;
        float place = pow(10.0, digits - 1.0 - float(i));
        float digit = floor(mod(v / place, 10.0));
        cov = max(cov, osd_digit(p, origin + vec2(size.x * 1.35 * float(i), 0.0),
                                 size, digit));
    }
    return cov;
}
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    float t = aurea.time.x;
    float osdK = overlays * 0.01;
    if (osdK < 0.01) return mix(fx_src(uv), col, clamp(amount * 0.01, 0.0, 1.0));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = vec2(uv.x * aspect, uv.y);
    float s = osdSize * 0.01;
    vec2 digitSize = vec2(0.016, 0.03) * s;
    float cov = 0.0;
    float recCov = 0.0;
    // REC indicator (blinking dot) top-left.
    if (showRec > 0.5) {
        float blink = step(0.45, fract(t * 0.9));
        vec2 dotC = vec2(0.055 * aspect, 0.075);
        recCov = smoothstep(0.016 * s, 0.012 * s, length(p - dotC)) * blink;
        // Blocky "REC" suggestion: three glyph blocks beside the dot.
        for (int i = 0; i < 3; i++) {
            vec2 o = vec2((0.085 + float(i) * 0.026) * aspect, 0.058);
            cov = max(cov, osd_digit(p, o, digitSize * 1.15,
                                     float(8 - i * 3)));
        }
    }
    // Battery outline + level bars top-right.
    if (showBattery > 0.5) {
        vec2 b0 = vec2(aspect - 0.135 * aspect, 0.052);
        vec2 b1 = vec2(aspect - 0.045 * aspect, 0.098);
        vec2 q = (p - b0) / (b1 - b0);
        float outline = step(0.0, q.x) * step(q.x, 1.0)
                      * step(0.0, q.y) * step(q.y, 1.0)
                      * (1.0 - step(0.08, q.x) * step(q.x, 0.92)
                             * step(0.16, q.y) * step(q.y, 0.84));
        float bars = step(0.12, q.x) * step(q.x, 0.12 + batteryLevel * 0.0076)
                   * step(0.24, q.y) * step(q.y, 0.76);
        float nub = step(1.0, q.x) * step(q.x, 1.12)
                  * step(0.3, q.y) * step(q.y, 0.7);
        cov = max(cov, max(outline, max(bars, nub)));
    }
    // Corner brackets.
    if (showCorners > 0.5) {
        vec2 m = vec2(0.035 * aspect, 0.045);
        vec2 q = abs(p - vec2(aspect * 0.5, 0.5));
        vec2 lim = vec2(aspect * 0.5, 0.5) - m;
        float arm = 0.055 * s;
        float thick = 0.006 * s;
        float nearX = step(lim.x - arm, q.x) * step(q.x, lim.x);
        float nearY = step(lim.y - arm, q.y) * step(q.y, lim.y);
        float edgeX = step(abs(q.x - lim.x), thick);
        float edgeY = step(abs(q.y - lim.y), thick);
        cov = max(cov, max(edgeX * nearY, edgeY * nearX));
    }
    // Date stamp bottom-left: YYYY MM DD.
    if (showDate > 0.5) {
        vec2 o = vec2(0.045 * aspect, 0.905);
        cov = max(cov, osd_number(p, o, digitSize, osdYear, 4.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 6.2, 0.0),
                                  digitSize, osdMonth, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 9.6, 0.0),
                                  digitSize, osdDay, 2.0));
    }
    // Running timecode bottom-right: HH:MM:SS from the start time.
    if (showTimecode > 0.5) {
        float total = osdHour * 3600.0 + osdMinute * 60.0 + t;
        float hh = mod(floor(total / 3600.0), 24.0);
        float mm = mod(floor(total / 60.0), 60.0);
        float ss = mod(floor(total), 60.0);
        vec2 o = vec2(aspect - digitSize.x * 12.5, 0.905);
        cov = max(cov, osd_number(p, o, digitSize, hh, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 3.4, 0.0),
                                  digitSize, mm, 2.0));
        cov = max(cov, osd_number(p, o + vec2(digitSize.x * 6.8, 0.0),
                                  digitSize, ss, 2.0));
        // Colon dots.
        vec2 c1 = o + vec2(digitSize.x * 3.05, digitSize.y * 0.32);
        vec2 c2 = o + vec2(digitSize.x * 6.45, digitSize.y * 0.32);
        cov = max(cov, smoothstep(0.005, 0.003, length(p - c1)));
        cov = max(cov, smoothstep(0.005, 0.003, length(p - c2)));
    }
    vec4 straight = fx_straight(col);
    // OSD glow: soft halo approximated by a blurred coverage estimate.
    float glow = cov * (osdGlow * 0.01) * 0.35;
    straight.rgb += osdColor.rgb * glow;
    straight.rgb = mix(straight.rgb, osdColor.rgb, clamp(cov, 0.0, 1.0) * osdK);
    straight.rgb = mix(straight.rgb, vec3(1.0, 0.08, 0.05),
                       clamp(recCov, 0.0, 1.0) * osdK);
    straight.a = max(straight.a, max(cov, recCov) * osdK);
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=160,
)

# ============================================================ VHScam
# Same product line, transport-focused variant: tracking, head
# switching, dropouts, rewind/FF streaks, pause bar, tape ageing.
plugin(
    "vhscam", "FredPelle", "fredpelle", "VHScam", "FredPelle Retro",
    "VHS tape transport: rolling tracking band, head-switching tear, "
    "dropout streaks, rewind and fast-forward smear, pause bar, tape "
    "ageing, chroma bleed and interlace, with the original Glitches, "
    "Static, Flicker, V.Shake and camera grade controls.",
    VHS_TAPE_PARAMS + [
        E("transportMode", "Transport Mode",
          ["Play", "Pause", "Rewind", "Fast Forward", "Slow Motion",
           "Frame Advance"], 0),
        F("transportAmount", "Transport Amount (%)", 70, 0, 150),
        F("pauseBarHeight", "Pause Bar Height (%)", 16, 2, 50),
        F("pauseBarPosition", "Pause Bar Position (%)", 72, 0, 100),
        F("rewindStreaks", "Rewind Streaks (%)", 65, 0, 150),
        F("tapeAge", "Tape Age (%)", 35, 0, 100),
        F("oxideShed", "Oxide Shedding (%)", 20, 0, 100),
        F("audioBar", "Audio Level Bar (%)", 0, 0, 100),
        B("showPlayIndicator", "Show Play Indicator", True),
        F("indicatorSize", "Indicator Size (%)", 100, 40, 220),
        C("indicatorColor", "Indicator Color", "#F4F7FF"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 13, 0, 999),
    ],
    presets(
        ("default", "Play Tape", {"transportMode": 0, "tapeAge": 35}),
        ("pause-frame", "Pause Frame",
         {"transportMode": 1, "pauseBarHeight": 22, "flickerAmount": 45}),
        ("rewind", "Rewind",
         {"transportMode": 2, "rewindStreaks": 95, "trackingAmount": 60}),
        ("fast-forward", "Fast Forward",
         {"transportMode": 3, "rewindStreaks": 85, "vShakeAmount": 40}),
        ("slow-motion", "Slow Motion",
         {"transportMode": 4, "interlaceAmount": 75, "trackingAmount": 45}),
        ("frame-advance", "Frame Advance",
         {"transportMode": 5, "flickerAmount": 55, "headSwitchAmount": 80}),
        ("rental-tape", "Rental Tape (Be Kind)",
         {"tapeAge": 80, "oxideShed": 60, "dropoutAmount": 65,
          "trackingAmount": 70, "glitches": 60}),
        ("fresh-tape", "Fresh Tape",
         {"tapeAge": 5, "glitches": 10, "staticAmount": 8,
          "chromaBleed": 12, "trackingAmount": 10}),
        ("tracking-fight", "Tracking Fight",
         {"trackingAmount": 95, "trackingWidth": 30, "trackingSpeed": 2.4,
          "headSwitchAmount": 85}),
        ("head-switch", "Head Switch Tear",
         {"headSwitchAmount": 100, "headSwitchHeight": 16, "lineWobble": 65}),
        ("oxide-storm", "Oxide Storm",
         {"oxideShed": 90, "dropoutAmount": 80, "staticAmount": 60,
          "tapeAge": 70}),
        ("audio-meter", "With Audio Meter",
         {"audioBar": 85, "transportMode": 0, "indicatorSize": 140, "tapeAge": 45}),
        ("mosaic-tape", "Mosaic Tape",
         {"mosaicAmount": 65, "mosaicSize": 22, "glitches": 45}),
        ("four-three-tape", "4:3 Tape",
         {"aspectRatio": 80, "tapeAge": 45, "interlaceAmount": 55}),
    ),
    [(1.0, VHS_TAPE_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    vec4 col = vhs_tape(uv, t);
    vec4 straight = fx_straight(col);
    vec3 c = straight.rgb;
    // Tape ageing: faded, warm, desaturated, lifted blacks.
    float age = tapeAge * 0.01;
    c = sb_sat(c, 1.0 - age * 0.45);
    c = c * (1.0 - age * 0.18) + vec3(age * 0.07, age * 0.055, age * 0.03);
    // Oxide shedding: brown/black specks and streaks.
    float shed = step(0.996 - oxideShed * 0.00025,
                      fx_hash(floor(uv * aurea.region.zw / 3.0)
                              + floor(t * 12.0) + seed));
    c = mix(c, vec3(0.05, 0.03, 0.02), shed * 0.85);
    float shedRow = floor(uv.y * 140.0);
    if (fx_hash(vec2(shedRow, floor(t * 5.0) + seed)) < oxideShed * 0.01 * 0.1) {
        c = mix(c, vec3(0.85), smoothstep(0.0, 0.4, uv.x)
                              * smoothstep(1.0, 0.5, uv.x) * 0.7);
    }
    return fx_out(vec4(c, straight.a));
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    int transport = int(floor(transportMode + 0.5));
    float tk = transportAmount * 0.01;
    vec2 work = uv;
    vec4 col = textureLod(fxa, work, 0.0);
    if (transport == 1 || transport == 5) {
        // Pause / frame advance: noisy bar + field flicker + jitter.
        float barY = pauseBarPosition * 0.01;
        float barH = pauseBarHeight * 0.01 * 0.5;
        float inBar = smoothstep(barH, barH * 0.55, abs(uv.y - barY));
        float jitter = (fx_hash(vec2(floor(uv.y * 160.0), floor(t * 24.0))) - 0.5)
                     * inBar * tk * 0.12;
        col = textureLod(fxa, vec2(uv.x + jitter, uv.y), 0.0);
        vec4 s = fx_straight(col);
        float n = fx_hash(floor(uv * aurea.region.zw / 2.0) + floor(t * 30.0));
        s.rgb = mix(s.rgb, vec3(n), inBar * tk * 0.8);
        s.rgb *= 1.0 - 0.22 * tk * step(0.5, fract(t * 12.0));
        col = fx_out(s);
    } else if (transport == 2 || transport == 3) {
        // Rewind / FF: horizontal streak smear + rolling bands.
        float dirSign = transport == 2 ? -1.0 : 1.0;
        vec4 sum = vec4(0.0);
        float wsum = 0.0;
        for (int i = 0; i < 16; i++) {
            float fi = float(i) / 15.0;
            float w = exp(-fi * 2.4);
            vec2 suv = uv + vec2(dirSign * fi * (rewindStreaks * 0.01) * 0.16
                                 * tk, 0.0);
            sum += textureLod(fxa, suv, 0.0) * w;
            wsum += w;
        }
        col = sum / max(wsum, 0.001);
        vec4 s = fx_straight(col);
        float band = 0.5 + 0.5 * sin((uv.y * 9.0 - t * 6.0 * dirSign) * 6.2831853);
        s.rgb *= 1.0 - band * 0.28 * tk;
        float n = fx_hash(floor(uv * aurea.region.zw / 2.0) + floor(t * 30.0));
        s.rgb += (n - 0.5) * 0.22 * tk;
        col = fx_out(s);
    } else if (transport == 4) {
        // Slow motion: field combing + tracking shimmer.
        float line = mod(floor(uv.y * aurea.region.w / 2.0), 2.0);
        vec2 off = vec2(line * 0.004 * tk, 0.0);
        col = textureLod(fxa, uv + off, 0.0);
        vec4 s = fx_straight(col);
        s.rgb *= 1.0 - line * 0.18 * tk;
        col = fx_out(s);
    }
    vec4 straight = fx_straight(col);
    // Play/pause/rewind indicator (procedural triangles/bars).
    if (showPlayIndicator > 0.5) {
        float aspect = aurea.region.z / max(aurea.region.w, 1.0);
        vec2 p = vec2(uv.x * aspect, uv.y);
        float s = indicatorSize * 0.01;
        vec2 o = vec2(0.06 * aspect, 0.07);
        vec2 q = (p - o) / (vec2(0.045, 0.06) * s);
        float cov = 0.0;
        if (transport == 0 || transport == 4) {
            // Right-pointing triangle.
            cov = step(0.0, q.x) * step(q.x, 1.0)
                * step(abs(q.y - 0.5), (1.0 - q.x) * 0.5);
        } else if (transport == 1 || transport == 5) {
            cov = step(0.0, q.y) * step(q.y, 1.0)
                * max(step(0.08, q.x) * step(q.x, 0.34),
                      step(0.58, q.x) * step(q.x, 0.84));
        } else {
            float dirSign = transport == 2 ? -1.0 : 1.0;
            for (int i = 0; i < 2; i++) {
                vec2 qq = q - vec2(float(i) * 0.55 * dirSign, 0.0);
                float tri = dirSign > 0.0
                    ? step(0.0, qq.x) * step(qq.x, 0.8)
                      * step(abs(qq.y - 0.5), (0.8 - qq.x) * 0.55)
                    : step(0.0, qq.x) * step(qq.x, 0.8)
                      * step(abs(qq.y - 0.5), qq.x * 0.55);
                cov = max(cov, tri);
            }
        }
        straight.rgb = mix(straight.rgb, indicatorColor.rgb, clamp(cov, 0.0, 1.0));
        straight.a = max(straight.a, cov);
    }
    // Audio level bar (animated meter, bottom).
    if (audioBar > 0.5) {
        float level = 0.45 + 0.4 * fx_noise(vec2(t * 7.0, seed))
                    + 0.15 * sin(t * 23.0);
        float inBarX = step(0.06, uv.x) * step(uv.x, 0.06 + level * 0.5);
        float inBarY = step(0.925, uv.y) * step(uv.y, 0.95);
        float seg = step(0.35, fract(uv.x * 90.0));
        float cov = inBarX * inBarY * seg * (audioBar * 0.01);
        vec3 meterCol = mix(vec3(0.2, 0.95, 0.3), vec3(1.0, 0.25, 0.15),
                            smoothstep(0.32, 0.52, uv.x));
        straight.rgb = mix(straight.rgb, meterCol, clamp(cov, 0.0, 1.0));
        straight.a = max(straight.a, cov);
    }
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=160,
)


# ============================================================ Bleed
# Original "Bleed!": dripping blood for text/images, loopable, density
# and pressure controls, colour controllers, scene modes, SFX (no SFX
# in a shader). Drips grow from the layer's lower alpha edge with
# gravity-shaped loop phase, glossy liquid shading and a bottom pool.
plugin(
    "bleed", "Bleed", "bleed", "Bleed", "Bleed FX",
    "Dripping liquid from your layer's edges: per-column drips with "
    "droplet heads, gravity loop timing, density and pressure controls, "
    "glossy shading, splatter and a pooling base. Works on text and "
    "logos; colour controllers cover blood, paint, slime and ink.",
    [
        F("density", "Density (%)", 55, 0, 100),
        F("pressure", "Pressure (%)", 60, 0, 200),
        F("dripLength", "Drip Length (%)", 55, 0, 150),
        F("dripWidth", "Drip Width (px)", 9, 2, 60),
        F("flowSpeed", "Flow Speed", 1.0, 0, 5),
        B("loopable", "Loopable Animation", True),
        F("loopDuration", "Loop Duration (s)", 4.0, 0.5, 20),
        F("gravity", "Gravity (%)", 70, 0, 200),
        F("viscosity", "Viscosity (%)", 45, 0, 100),
        C("liquidColor", "Liquid Color", "#8F0E14"),
        C("liquidHighlight", "Highlight Color", "#E5484D"),
        C("liquidShadow", "Shadow Color", "#3D0508"),
        F("glossiness", "Glossiness (%)", 65, 0, 150),
        F("opacity", "Liquid Opacity (%)", 96, 0, 100),
        F("edgeThreshold", "Edge Threshold (%)", 45, 1, 99),
        F("edgeSoftness", "Edge Softness (%)", 30, 0, 100),
        F("sourceTint", "Tint Source (%)", 25, 0, 100),
        F("dropletSize", "Droplet Size (%)", 70, 0, 200),
        F("dropletTrail", "Droplet Trail (%)", 40, 0, 100),
        F("splatterAmount", "Splatter (%)", 30, 0, 100),
        F("splatterSize", "Splatter Size (px)", 5, 1, 30),
        F("poolAmount", "Pool Amount (%)", 35, 0, 100),
        F("poolHeight", "Pool Height (%)", 10, 0, 50),
        F("poolWave", "Pool Wave (%)", 30, 0, 100),
        E("sceneMode", "Scene Mode",
          ["Drips Only", "Drips + Pool", "Flood", "Rain"], 1),
        F("rainAmount", "Rain Amount (%)", 40, 0, 100),
        F("streakAmount", "Wall Streaks (%)", 25, 0, 100),
        F("dryingAmount", "Drying / Darkening (%)", 20, 0, 100),
        P("lightPosition", "Light Position", [0.35, 0.2]),
        F("rimLight", "Rim Light (%)", 35, 0, 150),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 17, 0, 999),
    ],
    presets(
        ("default", "Classic Bleed", {"density": 55, "pressure": 60}),
        ("horror-title", "Horror Title",
         {"density": 75, "dripLength": 85, "liquidColor": "#7A0A10",
          "poolAmount": 55, "splatterAmount": 45, "sourceTint": 45}),
        ("fresh-blood", "Fresh Blood",
         {"liquidColor": "#B3121F", "liquidHighlight": "#FF6B6B",
          "glossiness": 110, "flowSpeed": 1.4}),
        ("dried-blood", "Dried Blood",
         {"liquidColor": "#4A0D0D", "dryingAmount": 80, "glossiness": 15,
          "flowSpeed": 0.4, "viscosity": 85}),
        ("paint-drips", "Paint Drips",
         {"liquidColor": "#2456E6", "liquidHighlight": "#7FA8FF",
          "liquidShadow": "#0E1E52", "density": 65, "glossiness": 80}),
        ("slime", "Slime",
         {"liquidColor": "#3FAE2A", "liquidHighlight": "#A8FF7A",
          "liquidShadow": "#14400C", "viscosity": 90, "dropletSize": 120}),
        ("ink", "Ink Bleed",
         {"liquidColor": "#101018", "liquidHighlight": "#4A4A66",
          "liquidShadow": "#000000", "density": 45, "streakAmount": 60}),
        ("gold-drip", "Gold Drip",
         {"liquidColor": "#C9920E", "liquidHighlight": "#FFE98A",
          "liquidShadow": "#5C3D04", "glossiness": 140, "rimLight": 80}),
        ("chocolate", "Chocolate",
         {"liquidColor": "#4A2410", "liquidHighlight": "#9A5A34",
          "liquidShadow": "#1E0E06", "viscosity": 80, "dropletSize": 110}),
        ("flood", "Flood Scene",
         {"sceneMode": 2, "poolAmount": 90, "poolHeight": 26,
          "density": 85, "pressure": 130}),
        ("blood-rain", "Blood Rain",
         {"sceneMode": 3, "rainAmount": 80, "density": 35, "splatterAmount": 60}),
        ("subtle-drips", "Subtle Drips",
         {"density": 28, "dripLength": 35, "pressure": 35, "poolAmount": 12}),
        ("heavy-flow", "Heavy Flow",
         {"density": 95, "pressure": 170, "dripLength": 120,
          "dripWidth": 15, "poolAmount": 70}),
        ("loop-perfect", "Perfect Loop",
         {"loopable": True, "loopDuration": 3.0, "flowSpeed": 1.2,
          "density": 65}),
    ),
    [(1.0, r"""
// Distance below the layer's lower alpha edge, found by marching up.
// Returns -1 inside the layer, else 0..1 normalised distance below edge.
float bl_edge_dist(vec2 uv) {
    float thresh = edgeThreshold * 0.01;
    float here = fx_src(uv).a;
    if (here > thresh) return -1.0;
    float stepY = 1.0 / 48.0;
    for (int i = 1; i <= 48; i++) {
        float a = fx_src(uv - vec2(0.0, stepY * float(i))).a;
        if (a > thresh) return float(i) * stepY;
    }
    return 2.0;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    float phase = loopable > 0.5 ? fract(t / max(loopDuration, 0.1))
                                 : fract(t * 0.14 * flowSpeed);
    vec4 src = fx_src(uv);
    vec4 srcS = fx_straight(src);
    float dist = bl_edge_dist(uv);
    // Per-column drip field.
    float colPx = max(dripWidth, 2.0);
    float colId = floor(uv.x * aurea.region.z / colPx);
    float colRnd = fx_hash(vec2(colId, seed * 0.71));
    float colRnd2 = fx_hash(vec2(colId * 1.93, seed * 0.37));
    float dripOn = step(1.0 - density * 0.01, colRnd);
    // Gravity-shaped growth: slow start, accelerating fall, then reset.
    float localPhase = fract(phase + colRnd2 * 0.85);
    float grow = pow(localPhase, mix(1.6, 0.55, gravity * 0.01));
    float maxLen = (dripLength * 0.01) * 0.55 * (pressure * 0.01)
                 * (0.45 + colRnd * 0.9);
    float len = maxLen * grow;
    float colCenter = (colId + 0.5) * colPx / aurea.region.z;
    float colDist = abs(uv.x - colCenter) * aurea.region.z;
    float halfW = colPx * 0.5 * (0.55 + viscosity * 0.01 * 0.5);
    float body = smoothstep(halfW, halfW * (1.0 - edgeSoftness * 0.01 * 0.7),
                            colDist);
    float inDrip = step(0.0, dist) * step(dist, len) * dripOn * body;
    // Taper: thinner near the tip, thicker at the source.
    float taper = dist >= 0.0 && len > 0.001
        ? mix(1.0, 0.45, clamp(dist / len, 0.0, 1.0)) : 1.0;
    inDrip *= smoothstep(halfW, halfW * taper * 0.6, colDist + 0.001)
            * 0.5 + inDrip * 0.5;
    // Droplet head at the tip.
    float headR = (dropletSize * 0.01) * colPx * 0.85 / aurea.region.w;
    float headDist = length(vec2((uv.x - colCenter) * aurea.region.z
                                 / aurea.region.w, dist - len));
    float head = smoothstep(headR, headR * 0.72, headDist) * dripOn
               * step(0.0, dist);
    // Fading trail behind the droplet.
    float trail = inDrip * (dropletTrail * 0.01)
                * smoothstep(len, len * 0.35, dist);
    float liquid = clamp(max(inDrip, head) + trail * 0.4, 0.0, 1.0);
    // Scene modes: flood raises the pool, rain adds falling streaks.
    int scene = int(floor(sceneMode + 0.5));
    float poolK = poolAmount * 0.01;
    if (scene == 0) poolK = 0.0;
    if (scene == 2) poolK = max(poolK, 0.75);
    float poolTop = 1.0 - (poolHeight * 0.01) * poolK * 2.2
                  + sin(uv.x * 34.0 + t * 1.7 + seed) * 0.006
                    * (poolWave * 0.01);
    float pool = smoothstep(poolTop, poolTop + 0.012, uv.y) * step(0.01, poolK);
    liquid = max(liquid, pool);
    if (scene == 3) {
        float rainCol = floor(uv.x * aurea.region.z / max(dripWidth * 0.7, 2.0));
        float rainRnd = fx_hash(vec2(rainCol, seed * 0.53));
        float rainY = fract(rainRnd * 9.0 + t * flowSpeed * 0.55);
        float rainBody = smoothstep(0.16, 0.02, abs(uv.y - rainY))
                       * step(1.0 - rainAmount * 0.01, rainRnd);
        liquid = max(liquid, rainBody * 0.9);
    }
    // Splatter specks around the drip zone.
    float splat = step(0.9985 - splatterAmount * 0.00022,
                       fx_hash(floor(uv * aurea.region.zw
                                     / max(splatterSize, 1.0)) + seed));
    liquid = max(liquid, splat * step(0.0, dist) * step(dist, 0.4));
    // Wall streaks: faint vertical smears below the edge.
    float streak = step(0.0, dist) * (streakAmount * 0.01)
                 * fx_noise(vec2(colId * 2.7, uv.y * 3.0 - t * 0.05))
                 * smoothstep(0.5, 0.0, dist);
    liquid = clamp(liquid + streak * 0.5, 0.0, 1.0);
    // Glossy liquid shading: cylindrical highlight across each drip.
    float across = clamp(1.0 - colDist / max(halfW, 0.5), 0.0, 1.0);
    float spec = pow(across, 3.0) * (glossiness * 0.01);
    float lightK = clamp(1.0 - length(uv - lightPosition) * 1.1, 0.0, 1.0);
    vec3 liquidCol = mix(liquidShadow.rgb, liquidColor.rgb,
                         0.35 + across * 0.65);
    liquidCol += liquidHighlight.rgb * spec * (0.35 + lightK * 0.65);
    liquidCol += liquidHighlight.rgb * pow(across, 8.0)
               * (rimLight * 0.01) * 0.5;
    liquidCol *= 1.0 - (dryingAmount * 0.01) * 0.45
               * clamp(dist * 2.2, 0.0, 1.0);
    // Pool surface sheen.
    liquidCol += liquidHighlight.rgb * pool
               * smoothstep(0.03, 0.0, abs(uv.y - poolTop)) * 0.35;
    // Composite: tint the source, then lay liquid over/under by alpha.
    vec3 baseCol = mix(srcS.rgb, liquidColor.rgb * (0.4 + fx_luma(srcS.rgb)),
                       (sourceTint * 0.01) * srcS.a);
    float liquidAlpha = liquid * (opacity * 0.01);
    vec3 finalCol = mix(baseCol, liquidCol, liquidAlpha);
    float finalAlpha = max(srcS.a, liquidAlpha);
    vec4 outCol = fx_out(vec4(finalCol, finalAlpha));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=320,
)

# ============================================================ MXM
# Original (FredPelle): mixed-media emulator with 7 effects - Paper
# Cuts, Ink Cartridges, Overlay Effects, Scan Lines, Paint FX,
# Halftone Dots, Paper Frame Borders. One shader, mode enum, real
# controls per look.
plugin(
    "mxm", "FredPelle", "fredpelle", "MXM", "FredPelle Mixed Media",
    "Mixed-media emulator with seven looks: Paper Cuts, Ink "
    "Cartridges, Overlay Effects, Scan Lines, Paint FX, Halftone Dots "
    "and Paper Frame Borders, each with its own texture, colour and "
    "edge controls.",
    [
        E("effectMode", "Effect",
          ["Paper Cuts", "Ink Cartridges", "Overlay Effects", "Scan Lines",
           "Paint FX", "Halftone Dots", "Paper Frame Borders"], 0),
        F("effectAmount", "Effect Amount (%)", 85, 0, 150),
        F("posterizeLevels", "Posterize Levels", 6, 2, 24),
        F("paperTexture", "Paper Texture (%)", 45, 0, 100),
        F("paperScale", "Paper Scale", 1.0, 0.2, 5),
        C("paperColor", "Paper Color", "#F2EAD8"),
        F("cutEdgeWidth", "Cut Edge Width (px)", 5, 0, 40),
        F("cutShadow", "Cut Shadow (%)", 45, 0, 100),
        F("cutLayers", "Cut Layers", 5, 2, 12),
        F("inkBleed", "Ink Bleed (px)", 7, 0, 60),
        F("inkSaturation", "Ink Saturation (%)", 135, 0, 300),
        E("inkPalette", "Ink Palette",
          ["CMYK", "Risograph", "Duotone", "Newsprint", "Custom"], 0),
        C("inkColorA", "Ink Color A", "#0E7C86"),
        C("inkColorB", "Ink Color B", "#E4572E"),
        F("misregistration", "Misregistration (px)", 5, 0, 60),
        F("overlayAmount", "Overlay Amount (%)", 55, 0, 150),
        E("overlayType", "Overlay Type",
          ["Grain", "Halftone Wash", "Light Leak", "Dust", "Scratches",
           "Vignette Burn"], 0),
        F("scanlineCount", "Scanline Count", 220, 40, 800),
        F("scanlineStrength", "Scanline Strength (%)", 55, 0, 100),
        F("scanlineRoll", "Scanline Roll (Hz)", 0.4, 0, 6),
        F("paintBrushSize", "Brush Size (px)", 14, 3, 80),
        F("paintStroke", "Stroke Strength (%)", 60, 0, 150),
        A("paintAngle", "Stroke Angle", 25),
        F("paintTexture", "Canvas Texture (%)", 40, 0, 100),
        F("halftoneSize", "Halftone Dot Size (px)", 11, 3, 60),
        A("halftoneAngle", "Halftone Angle", 15),
        E("halftoneShape", "Dot Shape",
          ["Round", "Square", "Diamond", "Line"], 0),
        B("halftoneColor", "Color Halftone (CMYK)", True),
        F("frameWidth", "Frame Width (%)", 9, 0, 40),
        F("frameRoughness", "Frame Roughness (%)", 55, 0, 100),
        C("frameColor", "Frame Color", "#EFE6D0"),
        F("frameShadow", "Frame Shadow (%)", 40, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 21, 0, 999),
    ],
    presets(
        ("default", "Paper Cuts", {"effectMode": 0, "effectAmount": 85}),
        ("layered-paper", "Layered Paper Art",
         {"effectMode": 0, "cutLayers": 8, "cutShadow": 70, "posterizeLevels": 8}),
        ("risograph", "Risograph Print",
         {"effectMode": 1, "inkPalette": 1, "misregistration": 9,
          "paperTexture": 65, "inkBleed": 10}),
        ("cmyk-print", "CMYK Print",
         {"effectMode": 1, "inkPalette": 0, "inkSaturation": 150,
          "misregistration": 4}),
        ("duotone-ink", "Duotone Ink",
         {"effectMode": 1, "inkPalette": 2, "inkColorA": "#123B6D",
          "inkColorB": "#F2A65A"}),
        ("newsprint", "Newsprint",
         {"effectMode": 1, "inkPalette": 3, "paperColor": "#E8E2D2",
          "paperTexture": 80, "inkBleed": 12}),
        ("grain-overlay", "Grain Overlay",
         {"effectMode": 2, "overlayType": 0, "overlayAmount": 75, "paperTexture": 70, "inkBleed": 14}),
        ("light-leak-overlay", "Light Leak Overlay",
         {"effectMode": 2, "overlayType": 2, "overlayAmount": 90}),
        ("scan-lines", "Scan Lines",
         {"effectMode": 3, "scanlineStrength": 70, "scanlineCount": 260}),
        ("paint-fx", "Paint FX",
         {"effectMode": 4, "paintBrushSize": 18, "paintStroke": 80,
          "paintTexture": 55}),
        ("oil-paint", "Oil Paint",
         {"effectMode": 4, "paintBrushSize": 26, "paintAngle": 40,
          "posterizeLevels": 9, "gradeSaturation": 125}),
        ("halftone-comic", "Halftone Comic",
         {"effectMode": 5, "halftoneSize": 13, "halftoneColor": True,
          "inkSaturation": 160}),
        ("halftone-mono", "Halftone Mono",
         {"effectMode": 5, "halftoneColor": False, "halftoneSize": 9,
          "paperColor": "#F7F3E8"}),
        ("torn-frame", "Torn Paper Frame",
         {"effectMode": 6, "frameWidth": 13, "frameRoughness": 85,
          "frameShadow": 60, "paperTexture": 60}),
    ),
    [(0.5, r"""
// Half-res blurred base for paint/ink smoothing.
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(paintBrushSize * 0.6, 2.0), 32);
}
"""),
     (1.0, r"""
float mx_paper(vec2 uv) {
    vec2 p = uv * aurea.region.zw / 90.0 * paperScale + seed * 0.13;
    return fx_fbm(p, 4) * 0.6 + fx_noise(p * 7.0) * 0.4;
}
vec3 mx_posterize(vec3 c, float levels) {
    return floor(c * levels + 0.5) / max(levels, 1.0);
}
float mx_halftone(vec2 uv, float angle, float size, float value) {
    vec2 p = fx_rot(uv * aurea.region.zw, angle) / max(size, 2.0);
    vec2 cell = fract(p) - 0.5;
    int shape = int(floor(halftoneShape + 0.5));
    float d = length(cell);
    if (shape == 1) d = max(abs(cell.x), abs(cell.y)) * 1.2;
    else if (shape == 2) d = (abs(cell.x) + abs(cell.y)) * 0.85;
    else if (shape == 3) d = abs(cell.y) * 1.4;
    float radius = sqrt(clamp(value, 0.0, 1.0)) * 0.62;
    return smoothstep(radius, radius - 0.12, d);
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    int effect = int(floor(effectMode + 0.5));
    float amt = effectAmount * 0.01;
    vec4 src = fx_src(uv);
    vec4 srcS = fx_straight(src);
    vec4 soft = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 col = srcS.rgb;
    float paper = mx_paper(uv);
    if (effect == 0) {
        // Paper Cuts: posterised colour layers with torn edges + shadow.
        float lum = fx_luma(soft.rgb);
        float layer = floor(lum * cutLayers) / max(cutLayers - 1.0, 1.0);
        vec3 cutCol = mx_posterize(soft.rgb, posterizeLevels);
        cutCol = sb_sat(cutCol, 1.15);
        // Torn edge: noise-displaced layer boundary darkening.
        float edgeNoise = fx_fbm(uv * 26.0 + seed, 3);
        float layerFrac = fract(lum * cutLayers + edgeNoise * 0.35);
        float edge = smoothstep(0.0, 0.14, layerFrac)
                   * smoothstep(1.0, 0.86, layerFrac);
        float shadow = (1.0 - edge) * (cutShadow * 0.01);
        vec3 paperMix = mix(paperColor.rgb, cutCol, 0.25 + layer * 0.75);
        col = mix(col, paperMix * (1.0 - shadow * 0.6), clamp(amt, 0.0, 1.0));
        // White cut rim on the bright side of each boundary.
        float rim = smoothstep(0.86, 0.98, layerFrac)
                  * (cutEdgeWidth / 12.0);
        col = mix(col, paperColor.rgb * 1.05, clamp(rim, 0.0, 0.8) * amt);
    } else if (effect == 1) {
        // Ink Cartridges: palette-mapped inks, bleed, misregistration.
        vec2 px = fx_uv(vec2(1.0, 1.0));
        vec2 mis = vec2(misregistration, misregistration * 0.4) * px;
        vec4 srcA = fx_straight(fx_src(uv + mis));
        vec4 srcB = fx_straight(fx_src(uv - mis));
        float lumA = fx_luma(srcA.rgb);
        float lumB = fx_luma(srcB.rgb);
        int palette = int(floor(inkPalette + 0.5));
        vec3 inkA = inkColorA.rgb;
        vec3 inkB = inkColorB.rgb;
        if (palette == 0) { inkA = vec3(0.0, 0.62, 0.85); inkB = vec3(0.92, 0.1, 0.45); }
        else if (palette == 1) { inkA = vec3(0.0, 0.48, 0.55); inkB = vec3(1.0, 0.42, 0.25); }
        else if (palette == 3) { inkA = vec3(0.12); inkB = vec3(0.45); }
        vec3 inked = paperColor.rgb;
        inked = mix(inked, inkA, clamp((1.0 - lumA) * 1.25, 0.0, 1.0));
        inked = mix(inked, inkB, clamp((lumB - 0.25) * 1.1, 0.0, 1.0) * 0.75);
        if (palette == 0) {
            float yellow = clamp(srcS.r - srcS.b, 0.0, 1.0);
            inked = mix(inked, vec3(1.0, 0.85, 0.0), yellow * 0.55);
        }
        inked = sb_sat(inked, inkSaturation * 0.01);
        // Ink bleed: soften with the blurred base at edges.
        float bleedK = clamp(inkBleed / 30.0, 0.0, 0.8);
        inked = mix(inked, soft.rgb * inked * 1.6, bleedK * 0.5);
        col = mix(col, inked, clamp(amt, 0.0, 1.0));
    } else if (effect == 2) {
        // Overlay Effects.
        int overlay = int(floor(overlayType + 0.5));
        float ok = overlayAmount * 0.01 * amt;
        if (overlay == 0) {
            float g = fx_hash(floor(uv * aurea.region.zw / 2.0)
                              + floor(t * 24.0) + seed) - 0.5;
            col += vec3(g) * ok * 0.55;
        } else if (overlay == 1) {
            float wash = mx_halftone(uv, halftoneAngle, halftoneSize * 1.6,
                                     1.0 - fx_luma(col));
            col = mix(col, inkColorA.rgb, wash * ok * 0.5);
        } else if (overlay == 2) {
            float leakD = length((uv - vec2(0.9, 0.12)) * vec2(1.0, 1.4));
            col += vec3(1.0, 0.45, 0.18) * exp(-leakD * leakD * 4.0) * ok;
            float leak2 = length((uv - vec2(0.05, 0.9)) * vec2(1.0, 1.4));
            col += vec3(0.9, 0.25, 0.35) * exp(-leak2 * leak2 * 5.0) * ok * 0.7;
        } else if (overlay == 3) {
            float dust = step(0.997 - ok * 0.004,
                              fx_hash(floor(uv * aurea.region.zw / 3.0)
                                      + floor(t * 6.0) + seed));
            col += vec3(dust) * 0.6;
        } else if (overlay == 4) {
            float scratchX = fx_hash(vec2(floor(uv.x * aurea.region.z), seed));
            float scratch = step(0.998 - ok * 0.003, scratchX);
            col += vec3(scratch) * 0.4;
        } else {
            float vd = length((uv - 0.5) * vec2(1.0, 1.25)) * 1.5;
            col *= 1.0 - smoothstep(0.5, 1.3, vd) * ok * 0.85;
            col = mix(col, vec3(0.25, 0.12, 0.05),
                      smoothstep(0.85, 1.35, vd) * ok * 0.6);
        }
    } else if (effect == 3) {
        // Scan Lines.
        float roll = fract(t * scanlineRoll);
        float phase = fract((uv.y + roll * 0.05) * scanlineCount);
        float line = smoothstep(0.0, 0.35, phase) * smoothstep(1.0, 0.65, phase);
        col *= 1.0 - (1.0 - line) * (scanlineStrength * 0.01) * amt;
        float bar = exp(-pow((uv.y - roll) * 6.0, 2.0));
        col *= 1.0 - bar * 0.18 * amt;
        col = sb_sat(col, 1.12);
    } else if (effect == 4) {
        // Paint FX: directional stroke smear + posterise + canvas.
        vec2 dir = fx_rot(vec2(1.0, 0.0), paintAngle);
        vec4 sum = vec4(0.0);
        float wsum = 0.0;
        for (int i = -6; i <= 6; i++) {
            float w = exp(-float(i * i) * 0.16);
            vec2 suv = uv + dir * fx_uv(vec2(float(i) * paintBrushSize * 0.32,
                                             0.0));
            sum += fx_src(suv) * w;
            wsum += w;
        }
        vec3 painted = fx_straight(sum / max(wsum, 0.001)).rgb;
        painted = mix(painted, soft.rgb, 0.35);
        painted = mx_posterize(painted, posterizeLevels + 3.0);
        painted = sb_sat(painted, 1.18);
        float canvas = fx_noise(uv * aurea.region.zw / 3.0 + seed);
        painted *= 1.0 + (canvas - 0.5) * (paintTexture * 0.01) * 0.35;
        col = mix(col, painted, clamp(amt * (paintStroke * 0.01), 0.0, 1.0));
    } else if (effect == 5) {
        // Halftone Dots (mono or CMYK at classic screen angles).
        vec3 printed = paperColor.rgb;
        if (halftoneColor > 0.5) {
            vec3 cmy = vec3(1.0) - clamp(srcS.rgb, 0.0, 1.0);
            float k = min(cmy.r, min(cmy.g, cmy.b));
            float dC = mx_halftone(uv, 0.2618, halftoneSize, cmy.r - k * 0.5);
            float dM = mx_halftone(uv, 1.309, halftoneSize, cmy.g - k * 0.5);
            float dY = mx_halftone(uv, 0.0, halftoneSize, cmy.b - k * 0.5);
            float dK = mx_halftone(uv, halftoneAngle, halftoneSize, k);
            printed *= mix(vec3(1.0), vec3(0.05, 0.65, 0.85), dC);
            printed *= mix(vec3(1.0), vec3(0.9, 0.1, 0.45), dM);
            printed *= mix(vec3(1.0), vec3(1.0, 0.85, 0.05), dY);
            printed *= mix(vec3(1.0), vec3(0.08), dK);
            printed = sb_sat(printed, inkSaturation * 0.01);
        } else {
            float dots = mx_halftone(uv, halftoneAngle, halftoneSize,
                                     1.0 - fx_luma(srcS.rgb));
            printed = mix(paperColor.rgb, inkColorA.rgb * 0.35, dots);
        }
        col = mix(col, printed, clamp(amt, 0.0, 1.0));
    } else {
        // Paper Frame Borders: torn paper frame over the image.
        float fw = frameWidth * 0.01;
        float rough = (fx_fbm(uv * 14.0 + seed * 0.31, 4) - 0.5)
                    * (frameRoughness * 0.01) * 0.09;
        vec2 q = abs(uv - 0.5) * 2.0;
        float edgeDist = max(q.x, q.y);
        float frame = smoothstep(1.0 - fw * 2.0 + rough,
                                 1.0 - fw * 2.0 + rough + 0.012, edgeDist);
        float shadowBand = smoothstep(1.0 - fw * 2.0 + rough - 0.05,
                                      1.0 - fw * 2.0 + rough, edgeDist)
                         * (1.0 - frame);
        col *= 1.0 - shadowBand * (frameShadow * 0.01) * 0.7;
        vec3 frameCol = frameColor.rgb * (0.88 + paper * 0.24);
        col = mix(col, frameCol, frame * clamp(amt, 0.0, 1.0));
    }
    // Paper texture over everything except pure overlays.
    if (effect != 2) {
        col *= 1.0 + (paper - 0.5) * (paperTexture * 0.01) * 0.32;
    }
    vec4 outCol = fx_out(vec4(col, srcS.a));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=192,
)


# GEOLayers 3 panel (V3): expanded toward the original UI sections --
# Mapcomp (create/style/zoom/bearing/pitch/finalize), Search, Features
# (buildings/borders/streets/lakes/rivers/places/regions/routes,
# extrude, merge/subtract), Labels (templates, auto labels, language,
# scale/rotate with map, offsets), Map Styling (per-group colours,
# line width, hillshading, show/hide groups), Data (CSV/TSV) and
# Preferences. No network: no live tiles, geocoding or feature
# database; features are generated editable shape/solid/text layers
# from user coordinates. Every control is read by the script.
GEO_CONTROLS = [
    {"id": "status", "type": "label",
     "text": "GEOLayers 3 - map scene generator"},
    {"id": "build", "type": "button", "label": "Build Map Scene",
     "onClick": "buildMap"},
    # --- Mapcomp ---
    {"id": "mapcompName", "type": "text", "label": "Mapcomp Name",
     "default": "Mapcomp 1", "maxLength": 80},
    {"id": "style", "type": "choice", "label": "Mapcomp Imagery / Style",
     "options": ["Streets Light", "Streets Dark", "Satellite Tint",
                 "Blueprint", "Minimal Mono", "Vintage Atlas",
                 "Watermask", "Hillshade Relief"], "default": 0},
    {"id": "centerLat", "type": "slider", "label": "Center Latitude",
     "min": -85, "max": 85, "step": 0, "default": 37.5665},
    {"id": "centerLon", "type": "slider", "label": "Center Longitude",
     "min": -180, "max": 180, "step": 0, "default": 126.978},
    {"id": "zoom", "type": "slider", "label": "Zoom Level",
     "min": 1, "max": 18, "step": 0, "default": 11},
    {"id": "zoomEnd", "type": "slider", "label": "Zoom End Level",
     "min": 1, "max": 18, "step": 0, "default": 13},
    {"id": "bearing", "type": "slider", "label": "Bearing (deg)",
     "min": -180, "max": 180, "step": 0, "default": 0},
    {"id": "pitch", "type": "slider", "label": "Pitch (deg)",
     "min": 0, "max": 60, "step": 0, "default": 0},
    {"id": "finalizeQuality", "type": "choice",
     "label": "Finalization Quality",
     "options": ["Draft", "Medium", "High", "Ultra"], "default": 1},
    {"id": "finalizeBtn", "type": "button", "label": "Finalize Mapcomp",
     "onClick": "finalizeMap"},
    {"id": "linkView", "type": "toggle", "label": "Link View To Camera Rig",
     "default": True},
    {"id": "attribution", "type": "toggle",
     "label": "Show Service Attribution", "default": True},
    {"id": "attributionText", "type": "text", "label": "Attribution Text",
     "default": "Map data: generated scene (no live tiles)",
     "maxLength": 160},
    # --- Search ---
    {"id": "searchText", "type": "text",
     "label": "Search Place or Lat,Lon", "default": "37.5665,126.9780",
     "maxLength": 200},
    {"id": "searchBtn", "type": "button", "label": "Search / Go To",
     "onClick": "searchPlace"},
    {"id": "searchMarker", "type": "toggle",
     "label": "Add Marker For Search Result", "default": True},
    # --- Features ---
    {"id": "featBuildings", "type": "toggle", "label": "Features: Buildings",
     "default": True},
    {"id": "featBorders", "type": "toggle",
     "label": "Features: Country / Admin Borders", "default": True},
    {"id": "featStreets", "type": "toggle", "label": "Features: Streets",
     "default": True},
    {"id": "featLakes", "type": "toggle", "label": "Features: Lakes",
     "default": True},
    {"id": "featRivers", "type": "toggle", "label": "Features: Rivers",
     "default": True},
    {"id": "featPlaces", "type": "toggle", "label": "Features: Places",
     "default": False},
    {"id": "featRegions", "type": "toggle", "label": "Features: Regions",
     "default": False},
    {"id": "extrudeBuildings", "type": "slider",
     "label": "Extrude Buildings (px)", "min": 0, "max": 80, "step": 0,
     "default": 14},
    {"id": "buildingCount", "type": "slider", "label": "Building Count",
     "min": 0, "max": 80, "step": 1, "default": 26},
    {"id": "gridDensity", "type": "slider", "label": "Street Grid Density",
     "min": 0, "max": 40, "step": 1, "default": 14},
    {"id": "mergeBtn", "type": "button", "label": "Merge Features",
     "onClick": "mergeFeatures"},
    {"id": "subtractBtn", "type": "button", "label": "Subtract Features",
     "onClick": "subtractFeatures"},
    {"id": "exportBtn", "type": "button", "label": "Export Features Summary",
     "onClick": "exportFeatures"},
    # --- Map styling ---
    {"id": "styleFromComp", "type": "toggle",
     "label": "Style From Custom Colours Below", "default": False},
    {"id": "landColor", "type": "color", "label": "Style: Land / Background",
     "default": "#EEF0EA"},
    {"id": "waterColor", "type": "color", "label": "Style: Water",
     "default": "#A9CCE3"},
    {"id": "roadColor", "type": "color", "label": "Style: Streets",
     "default": "#FFFFFF"},
    {"id": "buildingColor", "type": "color", "label": "Style: Buildings",
     "default": "#D8D2C4"},
    {"id": "borderColor", "type": "color", "label": "Style: Borders",
     "default": "#8A94A6"},
    {"id": "parkColor", "type": "color", "label": "Style: Parks / Regions",
     "default": "#C8E2B8"},
    {"id": "lineWidth", "type": "slider", "label": "Style: Line Width (px)",
     "min": 1, "max": 24, "step": 0, "default": 4},
    {"id": "hillshade", "type": "slider", "label": "Hillshading (%)",
     "min": 0, "max": 100, "step": 0, "default": 0},
    {"id": "showWater", "type": "toggle", "label": "Water / River Band",
     "default": True},
    {"id": "showParks", "type": "toggle", "label": "Parks", "default": True},
    # --- Route ---
    {"id": "routeText", "type": "text",
     "label": "Route Points (lat,lon; lat,lon; ...)",
     "default": "37.5796,126.9770; 37.5665,126.9780; 37.5512,126.9882; 37.5345,127.0096",
     "multiline": True, "maxLength": 2000},
    {"id": "routeColor", "type": "color", "label": "Route Color",
     "default": "#E4572E"},
    {"id": "routeWidth", "type": "slider", "label": "Route Width (px)",
     "min": 2, "max": 40, "step": 0, "default": 10},
    {"id": "routeDuration", "type": "slider", "label": "Route Draw-On (s)",
     "min": 0.2, "max": 20, "step": 0, "default": 3},
    {"id": "routeArrows", "type": "toggle", "label": "Route Direction Arrows",
     "default": True},
    {"id": "routeLabel", "type": "text", "label": "Route Label",
     "default": "", "maxLength": 80},
    # --- Labels / markers ---
    {"id": "markerText", "type": "text",
     "label": "Markers (name|lat,lon per line)",
     "default": "Gyeongbokgung|37.5796,126.9770\nCity Hall|37.5665,126.9780\nN Seoul Tower|37.5512,126.9882",
     "multiline": True, "maxLength": 2000},
    {"id": "labelTemplate", "type": "choice", "label": "Label Template",
     "options": ["Pin + Label", "Dot + Label", "Label Plate",
                 "Flag", "Numbered"], "default": 0},
    {"id": "autoLabels", "type": "toggle",
     "label": "Automatic Mapcomp Labels", "default": False},
    {"id": "labelLanguage", "type": "choice", "label": "Label Language",
     "options": ["Local", "English", "Korean", "Japanese", "German",
                 "French", "Spanish"], "default": 1},
    {"id": "markerColor", "type": "color", "label": "Marker Color",
     "default": "#E4572E"},
    {"id": "markerSize", "type": "slider", "label": "Marker Size (px)",
     "min": 8, "max": 120, "step": 0, "default": 42},
    {"id": "labelSize", "type": "slider", "label": "Label Size (px)",
     "min": 10, "max": 120, "step": 0, "default": 34},
    {"id": "labelColor", "type": "color", "label": "Label Color",
     "default": "#1C2733"},
    {"id": "labelOffsetX", "type": "slider", "label": "Label Pixel Offset X",
     "min": -200, "max": 200, "step": 0, "default": 0},
    {"id": "labelOffsetY", "type": "slider", "label": "Label Pixel Offset Y",
     "min": -200, "max": 200, "step": 0, "default": 0},
    {"id": "labelBearingOffset", "type": "slider",
     "label": "Label Bearing Offset (deg)", "min": -180, "max": 180,
     "step": 0, "default": 0},
    {"id": "scaleWithMap", "type": "toggle", "label": "Scale Labels With Map",
     "default": True},
    {"id": "rotateWithMap", "type": "toggle",
     "label": "Rotate Labels With Map (3D)", "default": False},
    {"id": "markerPop", "type": "toggle", "label": "Animate Marker Pop-In",
     "default": True},
    {"id": "addLabelBtn", "type": "button",
     "label": "Add Labels / Markers Only", "onClick": "buildRouteOnly"},
    # --- Data ---
    {"id": "csvText", "type": "text",
     "label": "Dataset CSV/TSV (name,lat,lon,value per line)",
     "default": "Alpha,37.5796,126.9770,80\nBeta,37.5665,126.9780,45\nGamma,37.5512,126.9882,65",
     "multiline": True, "maxLength": 4000},
    {"id": "csvBtn", "type": "button", "label": "Import Dataset As Markers",
     "onClick": "importCsv"},
    {"id": "dataScale", "type": "slider",
     "label": "Data-Driven Marker Scale (%)", "min": 0, "max": 300,
     "step": 0, "default": 100},
    # --- Camera / chrome / preferences ---
    {"id": "cameraMove", "type": "choice", "label": "Camera Move",
     "options": ["None", "Slow Push-In", "Pan Along Route",
                 "Orbit Tilt (3D Null)", "Zoom To End Level",
                 "Bearing Sweep"], "default": 1},
    {"id": "cameraDuration", "type": "slider", "label": "Camera Move (s)",
     "min": 0.5, "max": 30, "step": 0, "default": 6},
    {"id": "compass", "type": "toggle", "label": "Compass + Scale Bar",
     "default": True},
    {"id": "watermask", "type": "toggle", "label": "Watermask Mapcomp",
     "default": False},
    {"id": "snapMarkers", "type": "toggle",
     "label": "Snap Markers To Mapcomp (Parent)", "default": True},
    {"id": "routeOnly", "type": "button", "label": "Add Route + Markers Only",
     "onClick": "buildRouteOnly"},
    {"id": "clearGeo", "type": "button", "label": "Remove GEOLayers Layers",
     "onClick": "clearGeo"},
]

GEO_SCRIPT = r"""
// GEOLayers 3 (independent counterpart): builds an editable stylised
// map scene from user-entered coordinates. No network: no live tiles,
// geocoding or geospatial database. Layers are named GEO_* so they can
// be removed or restyled as a group. Sections mirror the original
// panel: Mapcomp / Search / Features / Styling / Route / Labels /
// Data / Camera.
function onOpen() {
  ui.setText("status", "GEOLayers 3 - set mapcomp, then Build Map Scene");
}

function parsePair(text) {
  var parts = String(text).split(",");
  if (parts.length < 2) return null;
  var lat = parseFloat(parts[0]);
  var lon = parseFloat(parts[1]);
  if (isNaN(lat) || isNaN(lon)) return null;
  return { lat: lat, lon: lon };
}

function project(lat, lon, centerLat, centerLon, zoom, comp) {
  // Equirectangular projection around the centre; zoom scales degrees.
  var scale = Math.pow(2, zoom) * 2.2;
  var x = comp.width * 0.5 + (lon - centerLon) * scale
        * Math.cos(centerLat * Math.PI / 180);
  var y = comp.height * 0.5 - (lat - centerLat) * scale;
  return [x, y];
}

function styleColors(style) {
  if (style === 1) return { base: "#141A22", road: "#2C3846", water: "#16324A",
                            park: "#1D3325", block: "#1C242F",
                            building: "#232E3C", border: "#4A5A70" };
  if (style === 2) return { base: "#2E4028", road: "#8A9478", water: "#1E4A5E",
                            park: "#3E5C33", block: "#46543C",
                            building: "#5A6B4E", border: "#9AA88A" };
  if (style === 3) return { base: "#10355E", road: "#7FB2E5", water: "#0A2748",
                            park: "#17497C", block: "#14406E",
                            building: "#1D4E82", border: "#A9CCE3" };
  if (style === 4) return { base: "#F4F4F2", road: "#C9C9C4", water: "#D8E2E8",
                            park: "#E2E8DC", block: "#EAEAE6",
                            building: "#DCDCD6", border: "#9A9A94" };
  if (style === 5) return { base: "#EFE3C8", road: "#C9B48A", water: "#A8C4BC",
                            park: "#CBD2A4", block: "#E6D8B4",
                            building: "#DCC9A0", border: "#A68B5B" };
  if (style === 6) return { base: "#FFFFFF", road: "#FFFFFF", water: "#000000",
                            park: "#FFFFFF", block: "#FFFFFF",
                            building: "#FFFFFF", border: "#000000" };
  if (style === 7) return { base: "#CFC4AE", road: "#E8E0CC", water: "#9DB8C4",
                            park: "#B4BE9A", block: "#BCAE92",
                            building: "#A99B7E", border: "#7A6E54" };
  return { base: "#EEF0EA", road: "#FFFFFF", water: "#A9CCE3",
           park: "#C8E2B8", block: "#E2E4DC",
           building: "#D8D2C4", border: "#8A94A6" };
}

function activeColors() {
  var colors = styleColors(Math.round(ui.get("style")));
  if (ui.get("styleFromComp")) {
    colors.base = ui.get("landColor");
    colors.water = ui.get("waterColor");
    colors.road = ui.get("roadColor");
    colors.building = ui.get("buildingColor");
    colors.border = ui.get("borderColor");
    colors.park = ui.get("parkColor");
  }
  if (ui.get("watermask")) {
    colors.base = "#FFFFFF"; colors.road = "#FFFFFF";
    colors.park = "#FFFFFF"; colors.building = "#FFFFFF";
    colors.water = "#000000";
  }
  return colors;
}

function addSolid(comp, color, name, w, h, x, y) {
  var layer = comp.layers.addSolid(color, name, w, h);
  layer.position.setValue([x, y]);
  return layer;
}

function qualityFactor() {
  var q = Math.round(ui.get("finalizeQuality"));
  return [0.5, 1, 1.6, 2.4][q] || 1;
}

function buildBase(comp, colors) {
  addSolid(comp, colors.base, "GEO_Base", comp.width, comp.height,
           comp.width * 0.5, comp.height * 0.5);
  var hill = ui.get("hillshade");
  if (hill > 0) {
    var shade = addSolid(comp, "#6B6250", "GEO_Hillshade",
                         comp.width, comp.height,
                         comp.width * 0.5, comp.height * 0.5);
    shade.opacity.setValue(Math.min(hill * 0.45, 45));
    shade.rotation.setValue(-18);
  }
  var density = Math.round(ui.get("gridDensity") * qualityFactor());
  var lineW = Math.max(ui.get("lineWidth"), 1);
  var i;
  if (ui.get("featStreets")) {
    for (i = 0; i < density; i++) {
      var fx = (i + 0.5) / Math.max(density, 1);
      var wobble = Math.sin(i * 12.9898) * 0.5 + 0.5;
      var roadW = lineW + wobble * 16;
      addSolid(comp, colors.road, "GEO_RoadV" + i, roadW, comp.height,
               fx * comp.width + (wobble - 0.5) * 60, comp.height * 0.5);
      var fy = (i + 0.5) / Math.max(density, 1);
      addSolid(comp, colors.road, "GEO_RoadH" + i, comp.width, roadW * 0.8,
               comp.width * 0.5, fy * comp.height + (0.5 - wobble) * 50);
    }
  }
  if (ui.get("featRegions") || ui.get("showParks")) {
    for (i = 0; i < 5; i++) {
      var px = comp.width * (0.14 + 0.19 * i);
      var py = comp.height * (0.2 + 0.15 * ((i * 37) % 4));
      var park = comp.layers.addShape("roundedSquare");
      park.name = (ui.get("featRegions") ? "GEO_Region" : "GEO_Park") + i;
      park.position.setValue([px, py]);
      park.scale.setValue([140 + i * 26, 100 + i * 18]);
      park.fillColor.setValue(colors.park);
      park.opacity.setValue(90);
    }
  }
  if (ui.get("featLakes") && ui.get("showWater")) {
    var lake = comp.layers.addShape("circle");
    lake.name = "GEO_Lake";
    lake.position.setValue([comp.width * 0.78, comp.height * 0.3]);
    lake.scale.setValue([comp.width * 0.2, comp.height * 0.14]);
    lake.fillColor.setValue(colors.water);
  }
  if (ui.get("featRivers") && ui.get("showWater")) {
    var river = addSolid(comp, colors.water, "GEO_River",
                         comp.width * 1.3, comp.height * 0.16,
                         comp.width * 0.5, comp.height * 0.78);
    river.rotation.setValue(-7);
  }
  if (ui.get("featBuildings")) {
    var count = Math.round(ui.get("buildingCount") * qualityFactor());
    var extrude = ui.get("extrudeBuildings");
    for (i = 0; i < count; i++) {
      var bx = comp.width * (0.06 + 0.88 * ((Math.sin(i * 78.233) * 0.5) + 0.5));
      var by = comp.height * (0.08 + 0.84 * ((Math.cos(i * 39.425) * 0.5) + 0.5));
      var bw = 26 + ((i * 37) % 54);
      var bh = 20 + ((i * 53) % 44);
      if (extrude > 0) {
        var shadow = addSolid(comp, colors.border, "GEO_BuildingSide" + i,
                              bw, bh, bx + extrude * 0.45, by - extrude * 0.45);
        shadow.opacity.setValue(55);
      }
      addSolid(comp, colors.building, "GEO_Building" + i, bw, bh, bx, by);
    }
  }
  if (ui.get("featBorders")) {
    var bw2 = Math.max(lineW * 1.6, 2);
    addSolid(comp, colors.border, "GEO_BorderTop", comp.width, bw2,
             comp.width * 0.5, comp.height * 0.06);
    addSolid(comp, colors.border, "GEO_BorderBottom", comp.width, bw2,
             comp.width * 0.5, comp.height * 0.94);
    addSolid(comp, colors.border, "GEO_BorderLeft", bw2, comp.height,
             comp.width * 0.05, comp.height * 0.5);
    addSolid(comp, colors.border, "GEO_BorderRight", bw2, comp.height,
             comp.width * 0.95, comp.height * 0.5);
  }
  if (ui.get("featPlaces")) {
    for (i = 0; i < 6; i++) {
      var dot = comp.layers.addShape("circle");
      dot.name = "GEO_Place" + i;
      dot.position.setValue([comp.width * (0.15 + 0.14 * i),
                             comp.height * (0.25 + 0.11 * ((i * 29) % 5))]);
      dot.scale.setValue([14, 14]);
      dot.fillColor.setValue(colors.border);
    }
  }
}

function buildRoute(comp, centerLat, centerLon, zoom) {
  var text = String(ui.get("routeText"));
  var chunks = text.split(";");
  var points = [];
  var i;
  for (i = 0; i < chunks.length; i++) {
    var pair = parsePair(chunks[i]);
    if (pair) points.push(project(pair.lat, pair.lon, centerLat, centerLon, zoom, comp));
  }
  if (points.length < 2) {
    ui.toast("GEOLayers: route needs at least two lat,lon points");
    return points;
  }
  var color = ui.get("routeColor");
  var width = ui.get("routeWidth");
  var duration = ui.get("routeDuration");
  var start = comp.time;
  var total = 0;
  var lengths = [];
  for (i = 1; i < points.length; i++) {
    var dx = points[i][0] - points[i - 1][0];
    var dy = points[i][1] - points[i - 1][1];
    var len = Math.sqrt(dx * dx + dy * dy);
    lengths.push(len);
    total += len;
  }
  var elapsed = 0;
  for (i = 1; i < points.length; i++) {
    var a = points[i - 1];
    var b = points[i];
    var segLen = lengths[i - 1];
    var seg = comp.layers.addShape("line");
    seg.name = "GEO_Route" + i;
    seg.position.setValue([(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5]);
    seg.scale.setValue([Math.max(segLen, 1), width]);
    seg.rotation.setValue(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI);
    seg.fillColor.setValue(color);
    seg.anchorPoint.setValue([-0.5, 0]);
    var t0 = start + duration * (total > 0 ? elapsed / total : 0);
    var t1 = start + duration * (total > 0 ? (elapsed + segLen) / total : 1);
    seg.scale.setValueAtTime(t0, [1, width]);
    seg.scale.setValueAtTime(Math.max(t1, t0 + 0.05), [Math.max(segLen, 1), width]);
    seg.opacity.setValueAtTime(t0, 0);
    seg.opacity.setValueAtTime(t0 + 0.05, 100);
    if (ui.get("routeArrows")) {
      var arrow = comp.layers.addShape("triangle");
      arrow.name = "GEO_RouteArrow" + i;
      arrow.position.setValue(b);
      arrow.scale.setValue([width * 2.2, width * 2.2]);
      arrow.rotation.setValue(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI + 90);
      arrow.fillColor.setValue(color);
      arrow.opacity.setValueAtTime(t0, 0);
      arrow.opacity.setValueAtTime(Math.max(t1, t0 + 0.05), 100);
    }
    elapsed += segLen;
  }
  for (i = 0; i < 2; i++) {
    var p = i === 0 ? points[0] : points[points.length - 1];
    var dot = comp.layers.addShape("circle");
    dot.name = i === 0 ? "GEO_RouteStart" : "GEO_RouteEnd";
    dot.position.setValue(p);
    dot.scale.setValue([width * 2.4, width * 2.4]);
    dot.fillColor.setValue(color);
  }
  var routeLabel = String(ui.get("routeLabel"));
  if (routeLabel.length > 0) {
    var mid = points[Math.floor(points.length / 2)];
    var lab = comp.layers.addText(routeLabel);
    lab.name = "GEO_RouteLabel";
    lab.position.setValue([mid[0] + 18, mid[1] - 18]);
    lab.fontSize.setValue(ui.get("labelSize"));
    lab.fillColor.setValue(ui.get("labelColor"));
  }
  return points;
}

function labelText(name, index) {
  var template = Math.round(ui.get("labelTemplate"));
  var lang = Math.round(ui.get("labelLanguage"));
  var suffix = ["", "", " (KO)", " (JA)", " (DE)", " (FR)", " (ES)"][lang] || "";
  if (template === 4) return (index + 1) + ". " + name + suffix;
  return name + suffix;
}

function addMarker(comp, name, p, index, sizeScale) {
  var color = ui.get("markerColor");
  var size = ui.get("markerSize") * (sizeScale || 1);
  var template = Math.round(ui.get("labelTemplate"));
  var shapeName = template === 3 ? "triangle" : "circle";
  var pin = comp.layers.addShape(shapeName);
  pin.name = "GEO_Pin_" + name;
  pin.position.setValue(p);
  pin.scale.setValue([size, size]);
  pin.fillColor.setValue(color);
  if (template === 0 || template === 4) {
    var core = comp.layers.addShape("circle");
    core.name = "GEO_PinCore_" + name;
    core.position.setValue(p);
    core.scale.setValue([size * 0.42, size * 0.42]);
    core.fillColor.setValue("#FFFFFF");
  }
  var lx = p[0] + size * 0.75 + ui.get("labelOffsetX");
  var ly = p[1] - size * 0.2 + ui.get("labelOffsetY");
  if (template === 2) {
    var plate = comp.layers.addShape("roundedSquare");
    plate.name = "GEO_LabelPlate_" + name;
    plate.position.setValue([lx + name.length * ui.get("labelSize") * 0.28, ly]);
    plate.scale.setValue([name.length * ui.get("labelSize") * 0.62 + 24,
                          ui.get("labelSize") * 1.5]);
    plate.fillColor.setValue("#FFFFFF");
    plate.opacity.setValue(88);
  }
  var label = comp.layers.addText(labelText(name, index));
  label.name = "GEO_Label_" + name;
  label.position.setValue([lx, ly]);
  label.fontSize.setValue(ui.get("labelSize"));
  label.fillColor.setValue(ui.get("labelColor"));
  label.rotation.setValue(ui.get("labelBearingOffset")
    + (ui.get("rotateWithMap") ? ui.get("bearing") : 0));
  if (ui.get("markerPop")) {
    var t0 = comp.time + 0.35 * index;
    pin.scale.setValueAtTime(t0, [1, 1]);
    pin.scale.setValueAtTime(t0 + 0.32, [size * 1.25, size * 1.25]);
    pin.scale.setValueAtTime(t0 + 0.5, [size, size]);
    label.opacity.setValueAtTime(t0, 0);
    label.opacity.setValueAtTime(t0 + 0.4, 100);
  }
  return pin;
}

function buildMarkers(comp, centerLat, centerLon, zoom) {
  var lines = String(ui.get("markerText")).split("\n");
  var count = 0;
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    if (!line || line.length < 3) continue;
    var bar = line.indexOf("|");
    var name = bar >= 0 ? line.substring(0, bar) : "Marker " + (i + 1);
    var coordText = bar >= 0 ? line.substring(bar + 1) : line;
    var pair = parsePair(coordText);
    if (!pair) continue;
    var p = project(pair.lat, pair.lon, centerLat, centerLon, zoom, comp);
    addMarker(comp, name, p, count, 1);
    count++;
  }
  if (ui.get("autoLabels")) {
    var autoNames = ["District A", "District B", "Old Town", "Harbor",
                     "University", "Airport Rd"];
    for (var j = 0; j < autoNames.length; j++) {
      var ap = [comp.width * (0.16 + 0.13 * j),
                comp.height * (0.3 + 0.09 * ((j * 31) % 5))];
      var lab = comp.layers.addText(labelText(autoNames[j], j));
      lab.name = "GEO_AutoLabel_" + autoNames[j];
      lab.position.setValue(ap);
      lab.fontSize.setValue(Math.max(ui.get("labelSize") * 0.7, 10));
      lab.fillColor.setValue(ui.get("labelColor"));
      lab.opacity.setValue(80);
    }
  }
  return count;
}

function buildChrome(comp) {
  if (ui.get("compass")) {
    var needle = comp.layers.addShape("triangle");
    needle.name = "GEO_Compass";
    needle.position.setValue([comp.width - 70, 84]);
    needle.scale.setValue([34, 52]);
    needle.fillColor.setValue("#C0392B");
    needle.rotation.setValue(ui.get("bearing"));
    var north = comp.layers.addText("N");
    north.name = "GEO_CompassN";
    north.position.setValue([comp.width - 82, 34]);
    north.fontSize.setValue(30);
    var bar = addSolid(comp, "#1C2733", "GEO_ScaleBar", 180, 8, 130, comp.height - 46);
    bar.opacity.setValue(85);
    var zoom = ui.get("zoom");
    var km = Math.pow(2, 14 - zoom);
    var scaleLabel = comp.layers.addText(km >= 1 ? Math.round(km) + " km"
                                                 : Math.round(km * 1000) + " m");
    scaleLabel.name = "GEO_ScaleLabel";
    scaleLabel.position.setValue([52, comp.height - 84]);
    scaleLabel.fontSize.setValue(26);
  }
  if (ui.get("attribution")) {
    var attr = comp.layers.addText(String(ui.get("attributionText")));
    attr.name = "GEO_Attribution";
    attr.position.setValue([comp.width - 430, comp.height - 28]);
    attr.fontSize.setValue(20);
    attr.opacity.setValue(75);
  }
  var title = comp.layers.addText(String(ui.get("mapcompName")));
  title.name = "GEO_MapcompTitle";
  title.position.setValue([48, 52]);
  title.fontSize.setValue(30);
  title.opacity.setValue(85);
}

function buildCamera(comp, points) {
  var mode = Math.round(ui.get("cameraMove"));
  var bearing = ui.get("bearing");
  var pitch = ui.get("pitch");
  if (mode === 0 && bearing === 0 && pitch === 0) return null;
  var duration = ui.get("cameraDuration");
  var start = comp.time;
  var rig = comp.layers.addNull(mode === 3 || ui.get("rotateWithMap"));
  rig.name = "GEO_CameraRig";
  rig.position.setValue([comp.width * 0.5, comp.height * 0.5]);
  var pitchScaleY = 100 - pitch * 0.55;
  if (mode === 1) {
    rig.scale.setValueAtTime(start, [100, pitchScaleY]);
    rig.scale.setValueAtTime(start + duration, [165, pitchScaleY * 1.65]);
  } else if (mode === 2 && points.length >= 2) {
    rig.position.setValueAtTime(start, points[0]);
    rig.position.setValueAtTime(start + duration, points[points.length - 1]);
    rig.scale.setValue([130, pitchScaleY * 1.3]);
  } else if (mode === 3) {
    rig.rotation.setValueAtTime(start, bearing - 14);
    rig.rotation.setValueAtTime(start + duration, bearing + 14);
    rig.scale.setValueAtTime(start, [112, pitchScaleY * 1.12]);
    rig.scale.setValueAtTime(start + duration, [148, pitchScaleY * 1.48]);
  } else if (mode === 4) {
    var z0 = Math.pow(2, ui.get("zoom") - ui.get("zoom")) * 100;
    var z1 = Math.pow(2, ui.get("zoomEnd") - ui.get("zoom")) * 100;
    rig.scale.setValueAtTime(start, [z0, pitchScaleY]);
    rig.scale.setValueAtTime(start + duration,
                             [Math.min(z1, 400), pitchScaleY * Math.min(z1, 400) / 100]);
  } else if (mode === 5) {
    rig.rotation.setValueAtTime(start, bearing - 30);
    rig.rotation.setValueAtTime(start + duration, bearing + 30);
    rig.scale.setValue([120, pitchScaleY * 1.2]);
  } else {
    rig.rotation.setValue(bearing);
    rig.scale.setValue([100, pitchScaleY]);
  }
  if (ui.get("linkView") || ui.get("snapMarkers") || ui.get("scaleWithMap")) {
    var layers = comp.allLayers;
    for (var i = 0; i < layers.length; i++) {
      var layer = layers[i];
      if (layer.name && layer.name.indexOf("GEO_") === 0
          && layer.name !== "GEO_CameraRig") {
        if (ui.get("linkView")
            || (ui.get("snapMarkers")
                && (layer.name.indexOf("GEO_Pin") === 0
                    || layer.name.indexOf("GEO_Label") === 0))
            || (ui.get("scaleWithMap")
                && layer.name.indexOf("GEO_Label") === 0)) {
          layer.parent = rig;
        }
      }
    }
  }
  return rig;
}

function buildMap() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Build Map");
  var colors = activeColors();
  buildBase(comp, colors);
  var points = buildRoute(comp, ui.get("centerLat"), ui.get("centerLon"),
                          ui.get("zoom"));
  var markers = buildMarkers(comp, ui.get("centerLat"), ui.get("centerLon"),
                             ui.get("zoom"));
  buildChrome(comp);
  buildCamera(comp, points);
  app.endUndoGroup();
  ui.setText("status", "Built " + ui.get("mapcompName") + ": "
             + points.length + " route points, " + markers
             + " markers. Layers are GEO_*.");
  ui.toast("GEOLayers map scene built");
}

function buildRouteOnly() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Route");
  var points = buildRoute(comp, ui.get("centerLat"), ui.get("centerLon"),
                          ui.get("zoom"));
  var markers = buildMarkers(comp, ui.get("centerLat"), ui.get("centerLon"),
                             ui.get("zoom"));
  app.endUndoGroup();
  ui.setText("status", "Added route (" + points.length + " points) and "
             + markers + " markers.");
}

function finalizeMap() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Finalize");
  var colors = activeColors();
  buildBase(comp, colors);
  buildChrome(comp);
  app.endUndoGroup();
  var q = ["Draft", "Medium", "High", "Ultra"][Math.round(ui.get("finalizeQuality"))];
  ui.setText("status", "Finalized " + ui.get("mapcompName") + " at " + q
             + " quality (generated features, no tiles downloaded).");
  ui.toast("GEOLayers finalize done");
}

function searchPlace() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var text = String(ui.get("searchText"));
  var pair = parsePair(text);
  if (!pair) {
    ui.alert("GEOLayers 3 Search",
             "No geocoding without network: enter lat,lon (e.g. 52.5214, 13.3841).");
    ui.setText("status", "Search needs lat,lon - no live geocoding.");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Search");
  var p = project(pair.lat, pair.lon, ui.get("centerLat"),
                  ui.get("centerLon"), ui.get("zoom"), comp);
  if (ui.get("searchMarker")) {
    addMarker(comp, text, p, 0, 1.15);
  }
  app.endUndoGroup();
  ui.setText("status", "Search result at " + pair.lat + ", " + pair.lon
             + " -> comp " + Math.round(p[0]) + ", " + Math.round(p[1]) + ".");
}

function importCsv() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var lines = String(ui.get("csvText")).split("\n");
  var count = 0;
  app.beginUndoGroup("GEOLayers 3 Import Dataset");
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    if (!line || line.length < 5) continue;
    var sep = line.indexOf("\t") >= 0 ? "\t" : ",";
    var cells = line.split(sep);
    if (cells.length < 3) continue;
    var lat = parseFloat(cells[1]);
    var lon = parseFloat(cells[2]);
    if (isNaN(lat) || isNaN(lon)) continue;
    var value = cells.length > 3 ? parseFloat(cells[3]) : 50;
    if (isNaN(value)) value = 50;
    var scale = 0.5 + (value / 100) * (ui.get("dataScale") / 100);
    var p = project(lat, lon, ui.get("centerLat"), ui.get("centerLon"),
                    ui.get("zoom"), comp);
    addMarker(comp, String(cells[0]), p, count, Math.max(scale, 0.2));
    count++;
  }
  app.endUndoGroup();
  ui.setText("status", "Imported " + count + " dataset markers (CSV/TSV).");
  if (count === 0) ui.toast("GEOLayers: no valid name,lat,lon rows found");
}

function featureLayers(comp) {
  var out = [];
  var layers = comp.allLayers;
  for (var i = 0; i < layers.length; i++) {
    var n = layers[i].name || "";
    if (n.indexOf("GEO_Building") === 0 || n.indexOf("GEO_Road") === 0
        || n.indexOf("GEO_Border") === 0 || n.indexOf("GEO_Region") === 0
        || n.indexOf("GEO_Place") === 0 || n === "GEO_Lake"
        || n === "GEO_River") {
      out.push(layers[i]);
    }
  }
  return out;
}

function mergeFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  if (feats.length === 0) {
    ui.toast("GEOLayers: build a map first, no feature layers to merge");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Merge Features");
  for (var i = 0; i < feats.length; i++) {
    feats[i].name = "GEO_Merged_" + feats[i].name.substring(4);
    feats[i].opacity.setValue(100);
  }
  app.endUndoGroup();
  ui.setText("status", "Merged " + feats.length
             + " feature layers into GEO_Merged_* group.");
}

function subtractFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  if (feats.length === 0) {
    ui.toast("GEOLayers: build a map first, no feature layers to subtract");
    return;
  }
  app.beginUndoGroup("GEOLayers 3 Subtract Features");
  for (var i = 0; i < feats.length; i++) {
    feats[i].name = "GEO_Subtract_" + feats[i].name.substring(4);
    feats[i].opacity.setValue(35);
  }
  app.endUndoGroup();
  ui.setText("status", "Subtract-marked " + feats.length
             + " feature layers (GEO_Subtract_*, 35% opacity).");
}

function exportFeatures() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  var feats = featureLayers(comp);
  var names = [];
  for (var i = 0; i < feats.length && i < 12; i++) names.push(feats[i].name);
  ui.setText("status", "Export summary: " + feats.length
             + " feature layers in " + ui.get("mapcompName") + ": "
             + names.join(", ") + (feats.length > 12 ? ", ..." : ""));
  ui.toast("GEOLayers: " + feats.length + " feature layers");
}

function clearGeo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("GEOLayers 3", "Open a composition first."); return; }
  app.beginUndoGroup("GEOLayers 3 Clear");
  var layers = comp.allLayers;
  var removed = 0;
  for (var i = layers.length - 1; i >= 0; i--) {
    var layer = layers[i];
    if (layer.name && layer.name.indexOf("GEO_") === 0) {
      layer.remove();
      removed++;
    }
  }
  app.endUndoGroup();
  ui.setText("status", "Removed " + removed + " GEOLayers layers.");
}
"""


# ============================================================ V3 PASS
# Complete original control sets first (documented controls that were
# missing are added below, in original terminology, before the generic
# finishing section), then the shared V3 extension sections from
# v3_ext_common (Masking/Color/Detail/Glow/Texture/Animation/Alpha &
# Blend, visible_if gated, neutral defaults). Total 90-160 params.
# Every extra is wired: UV ops transform the sample position of the
# whole effect (camera/glitch geometry), post ops run on the result.
# Research audit 2026-12-19 (docs/research/scripts_b.md + vendor pages):
# Datamosh 60+ named algorithms, Dojo RGB Separation / probabilities /
# Artifact Detail-Width-Height-Displacement-Speed, Face 3D expressions /
# depth-map input / Z-scale / lighting presets, GEOLayers mapcomp /
# features / labels / styling / data, VHScam night-shot / focus-error
# overlays, Bleed density/pressure/scene (SFX cannot exist in a shader
# and is not faked), MXM 7 modes with per-mode controls.
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from v3_ext_common import v3_params, V3_GLSL  # noqa: E402


def _xf(i, label, d, lo, hi, op, arg=None):
    return (F(i, label, d, lo, hi), op, arg)


def _xi(i, label, d, lo, hi, op, arg=None):
    return (I(i, label, d, lo, hi), op, arg)


def _xb(i, label, d, op, arg=None):
    return (B(i, label, d), op, arg)


def _xe(i, label, options, d, op, arg=None):
    return (E(i, label, options, d), op, arg)


def _xc(i, label, d, op, arg=None):
    return (C(i, label, d), op, arg)


def _xl(i, label, op, arg=None):
    return (LI(i, label), op, arg)


# op vocabulary (see sb_x_glsl): partner = referenced by another op.
V3_EXTRAS = {
    "3dfypro": [
        _xf("focalLength", "Camera Focal Length (mm)", 35, 14, 200, "focalMm"),
        _xf("cameraRoll", "Camera Roll (deg)", 0, -45, 45, "rollDeg"),
        _xf("cameraPanX", "Camera Pan X (px)", 0, -400, 400, "panXPx"),
        _xf("cameraPanY", "Camera Pan Y (px)", 0, -400, 400, "panYPx"),
        _xf("layerSpacingZ", "Layer Spacing Z (%)", 0, -100, 100, "pinchPct"),
        _xb("autoScaleFit", "Auto-Scale Layers To Camera", False, "boolZoom", 0.92),
        _xf("shakeRotation", "Camera Shake Rotation (deg)", 0, 0, 20, "shakeRoll"),
        _xf("aperture", "Aperture Softness (%)", 0, 0, 100, "blurPct"),
        _xf("motionBlurAmt", "Motion Blur (%)", 0, 0, 100, "blurPct"),
        _xf("lensChroma", "Lens Chromatic Aberration (px)", 0, 0, 40, "chromaPx"),
        _xf("lensVignette", "Lens Vignette (%)", 0, 0, 100, "vignettePct"),
        _xf("roomWarmth", "Room Warmth (%)", 0, -100, 100, "tempPct"),
    ],
    "face-3d": [
        _xe("expression", "Expression",
            ["Neutral", "Blink", "Smile", "Surprise", "Wink", "Talking",
             "Frown", "Sleepy"], 0, "enumLook",
            [(1.0, 1.0, 0), (0.95, 0.82, 0), (1.08, 1.06, 4),
             (1.05, 1.12, -4), (1.0, 0.94, 2), (1.02, 0.98, 0),
             (0.9, 0.9, -6), (0.85, 0.8, 8)]),
        _xf("blinkAmount", "Blink (%)", 0, 0, 100, "bandDark", 0.40),
        _xf("smileAmount", "Smile Warmth (%)", 0, 0, 100, "tempPct"),
        _xf("eyeMoveX", "Eye / Head Shift X (px)", 0, -120, 120, "panXPx"),
        _xf("eyeMoveY", "Eye / Head Shift Y (px)", 0, -120, 120, "panYPx"),
        _xf("jawOpen", "Jaw Open Shadow (%)", 0, 0, 100, "bandDark", 0.72),
        _xf("browRaise", "Brow Highlight (%)", 0, 0, 100, "bandBright", 0.30),
        _xl("depthMapLayer", "Depth Map Layer", "matteMix", "depthMapAmount"),
        _xf("depthMapAmount", "Depth Map Amount (%)", 60, 0, 100, "partner"),
        _xf("zScale", "Model Z-Scale (%)", 100, 40, 250, "stretchYPct"),
        _xe("lightingPreset", "Lighting Preset",
            ["Studio Soft", "Rim Light", "Metallic", "Golden Hour",
             "Moonlight", "Noir"], 0, "enumLook",
            [(1.0, 1.0, 0), (1.1, 1.05, -6), (0.55, 1.15, 0),
             (1.2, 1.08, 14), (0.8, 0.85, -18), (0.35, 1.1, 0)]),
        _xf("meshSmooth", "Mesh Smooth (%)", 0, 0, 100, "blurPct"),
        _xc("bgReplaceColor", "Background Replace Color", "#1A2433",
            "tintColor", "bgReplaceAmount"),
        _xf("bgReplaceAmount", "Background Replace (%)", 0, 0, 100, "partner"),
    ],
    "datamosh-2": [
        _xe("markerMode", "Marker Mode",
            ["Mosh", "Hold Frames", "Inject Frames", "Swap Motion"], 0,
            "enumLook",
            [(1.0, 1.0, 0), (0.85, 0.95, 0), (1.15, 1.05, 10),
             (1.05, 1.0, -14)]),
        _xe("moshEngine", "Moshing Engine", ["Engine 1", "Engine 2"], 1,
            "enumPixel", [0, 3]),
        _xe("moshPrecision", "Precision", ["1x", "4x", "16x"], 2,
            "enumSharpen", [0, 18, 40]),
        _xf("holdAmount", "Hold Frames Amount (%)", 0, 0, 100, "noisePct"),
        _xf("injectAmount", "Inject Frames Amount (%)", 0, 0, 100, "glowPct"),
        _xf("trailBlur", "Motion Trail Blur (%)", 0, 0, 100, "blurPct"),
        _xf("blockAspect", "Macroblock Aspect (%)", 100, 25, 400, "stretchXPct"),
        _xf("chromaPhase", "Chroma Phase (deg)", 0, -180, 180, "hueDeg"),
        _xc("errorColor", "Error Block Color", "#00FF41",
            "tintColor", "errorColorAmount"),
        _xf("errorColorAmount", "Error Color Amount (%)", 0, 0, 100, "partner"),
        _xf("refreshFlash", "I-Frame Refresh Flash (%)", 0, 0, 100, "pulsePct"),
        _xf("mapFeather", "Mosh Map Feather (%)", 0, 0, 100, "blurPct"),
    ],
    "dojo-glitch": [
        _xf("rgbSeparation", "RGB Separation (px)", 0, 0, 80, "chromaPx"),
        _xf("artifactProbability", "Artifact Probability (%)", 45, 0, 100,
            "gateNoise"),
        _xf("flickerProbability", "Flicker Probability (%)", 40, 0, 100,
            "gateFlicker"),
        _xf("artifactDetail", "Artifact Detail (%)", 50, 0, 100, "noisePct"),
        _xf("artifactWidth", "Artifact Width (px)", 90, 8, 400, "partner"),
        _xf("artifactHeight", "Artifact Height (px)", 26, 2, 200, "partner"),
        _xf("artifactDisplacement", "Artifact Displacement (px)", 24, 0, 300,
            "blockPx", "artifactWidth"),
        _xf("artifactSpeed", "Artifact Speed (Hz)", 6, 0, 30, "speedFlicker"),
        _xf("artifactSize", "Artifact Size", 60, 0, 200, "slicePx",
            "artifactHeight"),
        _xb("mirrorEdges", "Mirror / Wrap Edges", True, "wrapBool"),
        _xf("glitchMotionBlur", "Motion Blur (%)", 0, 0, 100, "blurPct"),
        _xf("exposureFlicker", "Flicker Exposure (%)", 0, 0, 100, "flickerPct"),
    ],
    "matrix": [
        _xe("glyphSet", "Glyph Set",
            ["Katakana Mix", "Binary", "Hex", "Blocks", "ASCII"], 0,
            "enumPixel", [0, 4, 3, 6, 2]),
        _xe("palette", "Palette",
            ["Matrix Green", "Amber Terminal", "Cyan Ice", "Magenta",
             "Mono White"], 0, "enumLook",
            [(1.0, 1.0, 0), (1.1, 1.0, -95), (1.0, 1.05, 55),
             (1.15, 1.0, 130), (0.05, 1.1, 0)]),
        _xe("rainDirection", "Rain Direction",
            ["Down", "Up", "Left", "Right"], 0, "enumMirror"),
        _xf("cursorBlink", "Terminal Cursor Blink (%)", 0, 0, 100, "stampBox"),
        _xf("screenBezel", "Screen Bezel (%)", 0, 0, 40, "borderPct",
            "bezelTint"),
        _xc("bezelTint", "Bezel Color", "#0A0D0A", "partner"),
        _xf("textSharpness", "Glyph Edge Sharpness (%)", 0, 0, 100,
            "sharpenPct"),
        _xf("backgroundDim", "Background Dim (%)", 0, 0, 100, "shadowDarkPct"),
        _xf("pixelAspect", "Pixel Aspect (%)", 100, 40, 250, "stretchXPct"),
        _xf("bootFlicker", "Boot Flicker (%)", 0, 0, 100, "flickerPct"),
        _xf("codeGlow", "Code Bloom (%)", 0, 0, 100, "glowPct"),
        _xf("columnJitter", "Column Jitter (px)", 0, 0, 40, "jitterRowPx"),
    ],
    "crt-emulator": [
        _xe("tvStandard", "TV Standard", ["NTSC", "PAL", "SECAM"], 0,
            "enumLook", [(1.0, 1.0, 0), (0.94, 1.0, 6), (1.06, 0.98, -8)]),
        _xf("verticalHold", "Vertical Hold (%)", 0, -100, 100, "vRollPct"),
        _xf("horizontalHold", "Horizontal Hold (px)", 0, -200, 200, "panXPx"),
        _xf("tintKnob", "Tint Knob (deg)", 0, -60, 60, "hueDeg"),
        _xf("sharpnessPeaking", "Sharpness / Peaking (%)", 0, 0, 100,
            "sharpenPct"),
        _xf("blackSetup", "Black Level Setup (%)", 0, -50, 100, "blackLiftPct"),
        _xf("colorKiller", "Color Killer (%)", 0, 0, 100, "monoPct"),
        _xe("tubeAspect", "Tube Aspect", ["4:3", "16:9", "1:1", "21:9"], 0,
            "enumLetterbox", [0, 8, 16, 22]),
        _xf("warmUp", "Tube Warm-Up Flicker (%)", 0, 0, 100, "flickerPct"),
        _xf("geometryHSize", "Geometry H-Size (%)", 100, 60, 160, "stretchXPct"),
        _xf("geometryVSize", "Geometry V-Size (%)", 100, 60, 160, "stretchYPct"),
        _xf("focusSoftness", "Focus Softness (%)", 0, 0, 100, "blurPct"),
        _xf("screenReflection", "Glass Reflection (%)", 0, 0, 100, "glowPct"),
    ],
    "lofi": [
        _xe("tapeSpeed", "Tape Speed", ["SP", "LP", "EP / SLP"], 0,
            "enumPixel", [0, 3, 6]),
        _xf("dateStamp", "Date Stamp (%)", 0, 0, 100, "stampBox"),
        _xf("autoExposure", "Auto Exposure Pumping (%)", 0, 0, 100,
            "exposurePumpPct"),
        _xf("wbDrift", "White Balance Drift (%)", 0, 0, 100, "wbDriftPct"),
        _xf("zoomNoise", "Digital Zoom Noise (%)", 0, 0, 100, "noisePct"),
        _xf("headClog", "Head Clog Band (%)", 0, 0, 100, "bandNoise"),
        _xf("colorUnder", "Color-Under Loss (%)", 0, 0, 100, "monoPct"),
        _xf("frameLine", "Frame Line Bar (%)", 0, 0, 60, "letterboxPct"),
        _xf("overscanCrop", "Overscan Crop (%)", 100, 80, 160, "zoomPct"),
        _xf("chromaPhase", "Chroma Phase (deg)", 0, -90, 90, "hueDeg"),
        _xf("lumaNoise", "Luma Noise (%)", 0, 0, 100, "noisePct"),
        _xf("tapeStretch", "Tape Stretch (%)", 0, -50, 50, "skewXPct"),
    ],
    "fredpelle-vhscam": [
        _xf("nightShot", "Overlay: Night Shot (%)", 0, 0, 100, "nightPct"),
        _xf("focusError", "Overlay: Focus Error (%)", 0, 0, 100, "focusHuntPct"),
        _xf("zoomIndicator", "Overlay: Zoom Indicator (%)", 0, 0, 100,
            "stampBox"),
        _xf("tapeCounter", "Overlay: Tape Counter (%)", 0, 0, 100, "stampBox"),
        _xe("wbPreset", "White Balance Preset",
            ["Auto", "Daylight", "Tungsten", "Fluorescent"], 0, "enumLook",
            [(1.0, 1.0, 0), (1.05, 1.02, 8), (0.95, 1.0, -16),
             (0.9, 0.98, 22)]),
        _xf("autoFocusHunt", "Auto Focus Hunting (%)", 0, 0, 100,
            "focusHuntPct"),
        _xf("digitalZoom", "Digital Zoom (%)", 100, 100, 400, "zoomPct"),
        _xf("gainNoise", "Gain Noise (%)", 0, 0, 100, "noisePct"),
        _xf("backlight", "Backlight Compensation (%)", 0, 0, 100,
            "blackLiftPct"),
        _xe("spLpMode", "SP / LP Mode", ["SP", "LP", "EP"], 0,
            "enumPixel", [0, 3, 6]),
        _xf("recBlink", "REC Blink (%)", 0, 0, 100, "flickerPct"),
        _xf("headClog", "Head Clog Band (%)", 0, 0, 100, "bandNoise"),
    ],
    "vhscam": [
        _xf("nightShot", "Night Shot (%)", 0, 0, 100, "nightPct"),
        _xf("focusError", "Focus Error (%)", 0, 0, 100, "focusHuntPct"),
        _xf("tapeCounter", "Tape Counter (%)", 0, 0, 100, "stampBox"),
        _xf("channelDisplay", "Channel Display (%)", 0, 0, 100, "stampBox"),
        _xf("autoTracking", "Auto Tracking Tear (%)", 0, 0, 100, "tearBand"),
        _xf("jogShuttle", "Jog / Shuttle Slices (px)", 0, 0, 200, "slicePx",
            "jogHeight"),
        _xf("jogHeight", "Jog Slice Height (px)", 18, 2, 120, "partner"),
        _xf("stillNoise", "Still Frame Noise (%)", 0, 0, 100, "noisePct"),
        _xf("colorStripe", "Color Stripe Noise (%)", 0, 0, 100, "scanPct",
            "stripeCount"),
        _xi("stripeCount", "Color Stripe Count", 160, 20, 600, "partner"),
        _xf("headClog", "Head Clog Band (%)", 0, 0, 100, "bandNoise"),
        _xf("digitalZoom", "Digital Zoom (%)", 100, 100, 400, "zoomPct"),
    ],
    "bleed": [
        _xf("dripDirection", "Drip Direction (deg)", 0, -45, 45, "skewXPct"),
        _xf("surfaceTension", "Surface Tension (%)", 0, 0, 100, "sharpenPct"),
        _xf("stainAmount", "Wall Stain (%)", 0, 0, 100, "shadowDarkPct"),
        _xf("splatterGravity", "Splatter Gravity (%)", 0, 0, 100, "bandNoise"),
        _xf("liquidThickness", "Liquid Thickness (%)", 100, 0, 200, "alphaPct"),
        _xf("wetSheen", "Wet Sheen (%)", 0, 0, 100, "glowPct"),
        _xf("driedEdge", "Dried Edge Darkening (%)", 0, 0, 100, "edgeInkPct"),
        _xf("colorVariation", "Color Variation (deg)", 0, -60, 60, "hueDeg"),
        _xf("sceneDarken", "Scene Darken (%)", 0, 0, 100, "vignettePct"),
        _xf("loopCrossfade", "Loop Crossfade Pulse (%)", 0, 0, 100, "pulsePct"),
        _xf("poolReflection", "Pool Reflection (%)", 0, 0, 100, "mirrorMixPct"),
        _xf("sourceEdgeGlow", "Source Edge Glow (%)", 0, 0, 100, "glowPct"),
    ],
    "mxm": [
        _xe("cutLayout", "Paper Cuts: Layout",
            ["Scattered", "Grid", "Diagonal", "Circular", "Strips"], 0,
            "enumPixel", [0, 2, 3, 4, 5]),
        _xe("cartridge", "Ink Cartridges: Cartridge",
            ["CMYK Fresh", "CMYK Low", "Riso Teal", "Riso Fluoro",
             "Mono Toner"], 0, "enumLook",
            [(1.0, 1.0, 0), (0.7, 1.05, 6), (1.1, 1.0, 40),
             (1.3, 1.05, -30), (0.05, 1.08, 0)]),
        _xe("overlayBlend", "Overlay Effects: Blend",
            ["Normal", "Multiply", "Screen", "Overlay"], 0, "enumLook",
            [(1.0, 1.0, 0), (1.05, 0.92, 0), (0.95, 1.1, 0),
             (1.15, 1.02, 0)]),
        _xe("scanDirection", "Scan Lines: Direction",
            ["Horizontal", "Vertical", "Diagonal"], 0, "enumMirror"),
        _xf("paintSplatter", "Paint FX: Splatter (%)", 0, 0, 100, "noisePct"),
        _xf("cmykAngle", "Halftone: CMYK Angle Offset (deg)", 0, -45, 45,
            "rollDeg"),
        _xf("subjectBorder", "Paper Frame: Subject Border (%)", 0, 0, 40,
            "borderPct", "subjectBorderColor"),
        _xc("subjectBorderColor", "Subject Border Color", "#FFFFFF", "partner"),
        _xf("paperCurl", "Paper Curl (%)", 0, -100, 100, "lensPct"),
        _xf("inkDensity", "Ink Density (%)", 100, 40, 220, "contrastPct"),
        _xf("printOffsetX", "Print Offset X (px)", 0, -120, 120, "panXPx"),
        _xf("printOffsetY", "Print Offset Y (px)", 0, -120, 120, "panYPx"),
        _xf("foldLine", "Fold Lines (%)", 0, 0, 100, "gridPct", "foldSpacing"),
        _xf("foldSpacing", "Fold Spacing (px)", 180, 40, 600, "partner"),
    ],
}

_UV_OPS = {"focalMm", "rollDeg", "panXPx", "panYPx", "pinchPct", "boolZoom",
           "shakeRoll", "zoomPct", "stretchXPct", "stretchYPct", "skewXPct",
           "lensPct", "vRollPct", "slicePx", "blockPx", "jitterRowPx",
           "wrapBool", "enumPixel", "enumMirror"}


def _x_uv_code(pid, op, arg):
    if op == "focalMm":
        return ("q_uv = vec2(0.5) + (q_uv - vec2(0.5)) * (35.0 / max(%s, 1.0));"
                % pid)
    if op == "zoomPct":
        return ("q_uv = vec2(0.5) + (q_uv - vec2(0.5)) * (100.0 / max(%s, 1.0));"
                % pid)
    if op == "rollDeg":
        return ("{ float q_a = %s * 0.0174533; vec2 q_d = q_uv - vec2(0.5);"
                " q_uv = vec2(0.5) + mat2(cos(q_a), -sin(q_a), sin(q_a),"
                " cos(q_a)) * q_d; }" % pid)
    if op == "panXPx":
        return "q_uv.x -= fx_uv(vec2(%s, 0.0)).x;" % pid
    if op == "panYPx":
        return "q_uv.y -= fx_uv(vec2(0.0, %s)).y;" % pid
    if op == "pinchPct":
        return ("{ vec2 q_d = q_uv - vec2(0.5); q_uv = vec2(0.5) + q_d *"
                " (1.0 - %s * 0.004 * exp(-dot(q_d, q_d) * 5.0)); }" % pid)
    if op == "boolZoom":
        return ("if (%s > 0.5) q_uv = vec2(0.5) + (q_uv - vec2(0.5)) * %s;"
                % (pid, arg))
    if op == "shakeRoll":
        return ("{ float q_a = sin(aurea.time.x * 7.3) * %s * 0.0174533;"
                " vec2 q_d = q_uv - vec2(0.5); q_uv = vec2(0.5) +"
                " mat2(cos(q_a), -sin(q_a), sin(q_a), cos(q_a)) * q_d; }" % pid)
    if op == "stretchXPct":
        return "q_uv.x = 0.5 + (q_uv.x - 0.5) * (100.0 / max(%s, 1.0));" % pid
    if op == "stretchYPct":
        return "q_uv.y = 0.5 + (q_uv.y - 0.5) * (100.0 / max(%s, 1.0));" % pid
    if op == "skewXPct":
        return "q_uv.x += (q_uv.y - 0.5) * %s * 0.01;" % pid
    if op == "lensPct":
        return ("{ vec2 q_d = q_uv - vec2(0.5); q_uv = vec2(0.5) + q_d *"
                " (1.0 + %s * 0.01 * dot(q_d, q_d) * 2.0); }" % pid)
    if op == "vRollPct":
        return "q_uv.y = fract(q_uv.y + %s * 0.01);" % pid
    if op == "slicePx":
        return ("{ float q_row = floor(fx_px(q_uv).y / max(%s, 1.0));"
                " float q_h = fx_hash(vec2(q_row, floor(aurea.time.x * 8.0)));"
                " q_uv.x += (q_h - 0.5) * fx_uv(vec2(%s, 0.0)).x"
                " * step(0.55, q_h); }" % (arg, pid))
    if op == "blockPx":
        return ("{ vec2 q_b = floor(fx_px(q_uv) / vec2(max(%s, 1.0),"
                " max(artifactHeight, 1.0)));"
                " float q_h = fx_hash(q_b + floor(aurea.time.x * 6.0));"
                " q_uv += (vec2(q_h, fx_hash(q_b + 31.7)) - 0.5)"
                " * fx_uv(vec2(%s)) * step(0.6, q_h); }" % (arg, pid))
    if op == "jitterRowPx":
        return ("{ float q_row = floor(fx_px(q_uv).y);"
                " q_uv.x += (fx_hash(vec2(q_row, floor(aurea.time.x * 12.0)))"
                " - 0.5) * fx_uv(vec2(%s, 0.0)).x; }" % pid)
    if op == "wrapBool":
        return "if (%s > 0.5) q_uv = fract(q_uv);" % pid
    if op == "enumPixel":
        cases = "".join(
            "if (q_i == %d) q_px = %s;" % (i, float(v))
            for i, v in enumerate(arg))
        return ("{ int q_i = int(floor(%s + 0.5)); float q_px = 0.0; %s"
                " if (q_px > 0.5) { vec2 q_g = fx_uv(vec2(q_px));"
                " q_uv = (floor(q_uv / q_g) + 0.5) * q_g; } }" % (pid, cases))
    if op == "enumMirror":
        return ("{ int q_i = int(floor(%s + 0.5));"
                " if (q_i == 1) q_uv.y = 1.0 - q_uv.y;"
                " else if (q_i == 2) { float q_t = q_uv.x; q_uv.x = q_uv.y;"
                " q_uv.y = q_t; }"
                " else if (q_i == 3) { float q_t = 1.0 - q_uv.x;"
                " q_uv.x = q_uv.y; q_uv.y = q_t; } }" % pid)
    raise ValueError(op)


def _x_post_code(pid, op, arg):
    if op == "partner":
        return ""
    if op == "blurPct":
        return ("if (%s > 0.01) { vec2 q_e = fx_uv(vec2(4.0 + %s * 0.12));"
                " vec3 q_b = 0.25 * (textureLod(aurea_source, q_uv +"
                " vec2(q_e.x, 0.0), 0.0).rgb + textureLod(aurea_source,"
                " q_uv - vec2(q_e.x, 0.0), 0.0).rgb +"
                " textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb"
                " + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y),"
                " 0.0).rgb); q_c = mix(q_c, q_b, clamp(%s * 0.01, 0.0, 1.0)); }"
                % (pid, pid, pid))
    if op == "focusHuntPct":
        return ("if (%s > 0.01) { float q_k = %s * 0.01 * (0.5 + 0.5 *"
                " sin(aurea.time.x * 2.7)); vec2 q_e = fx_uv(vec2(6.0));"
                " vec3 q_b = 0.5 * (textureLod(aurea_source, q_uv +"
                " vec2(q_e.x, 0.0), 0.0).rgb + textureLod(aurea_source,"
                " q_uv - vec2(q_e.x, 0.0), 0.0).rgb);"
                " q_c = mix(q_c, q_b, clamp(q_k, 0.0, 1.0)); }" % (pid, pid))
    if op in ("sharpenPct", "enumSharpen"):
        if op == "enumSharpen":
            cases = "".join("if (q_i == %d) q_amt = %s;" % (i, float(v))
                            for i, v in enumerate(arg))
            return ("{ int q_i = int(floor(%s + 0.5)); float q_amt = 0.0; %s"
                    " vec2 q_e = fx_uv(vec2(1.5));"
                    " vec3 q_b = 0.25 * (textureLod(aurea_source, q_uv +"
                    " vec2(q_e.x, 0.0), 0.0).rgb + textureLod(aurea_source,"
                    " q_uv - vec2(q_e.x, 0.0), 0.0).rgb +"
                    " textureLod(aurea_source, q_uv + vec2(0.0, q_e.y),"
                    " 0.0).rgb + textureLod(aurea_source, q_uv -"
                    " vec2(0.0, q_e.y), 0.0).rgb);"
                    " q_c += (q_c - q_b) * q_amt * 0.01; }" % (pid, cases))
        return ("if (%s > 0.01) { vec2 q_e = fx_uv(vec2(1.5));"
                " vec3 q_b = 0.25 * (textureLod(aurea_source, q_uv +"
                " vec2(q_e.x, 0.0), 0.0).rgb + textureLod(aurea_source,"
                " q_uv - vec2(q_e.x, 0.0), 0.0).rgb +"
                " textureLod(aurea_source, q_uv + vec2(0.0, q_e.y), 0.0).rgb"
                " + textureLod(aurea_source, q_uv - vec2(0.0, q_e.y),"
                " 0.0).rgb); q_c += (q_c - q_b) * %s * 0.01; }"
                % (pid, pid))
    if op == "chromaPx":
        return ("if (%s > 0.01) { vec2 q_e = fx_uv(vec2(%s, 0.0));"
                " q_c.r = mix(q_c.r, textureLod(aurea_source, q_uv + q_e,"
                " 0.0).r, 0.65); q_c.b = mix(q_c.b,"
                " textureLod(aurea_source, q_uv - q_e, 0.0).b, 0.65); }"
                % (pid, pid))
    if op == "glowPct":
        return ("if (%s > 0.01) { vec2 q_e = fx_uv(vec2(14.0));"
                " vec3 q_g = 0.25 * (max(textureLod(aurea_source, q_uv +"
                " vec2(q_e.x, 0.0), 0.0).rgb - 0.45, vec3(0.0)) +"
                " max(textureLod(aurea_source, q_uv - vec2(q_e.x, 0.0),"
                " 0.0).rgb - 0.45, vec3(0.0)) +"
                " max(textureLod(aurea_source, q_uv + vec2(0.0, q_e.y),"
                " 0.0).rgb - 0.45, vec3(0.0)) +"
                " max(textureLod(aurea_source, q_uv - vec2(0.0, q_e.y),"
                " 0.0).rgb - 0.45, vec3(0.0)));"
                " q_c += q_g * %s * 0.02; }" % (pid, pid))
    if op == "noisePct":
        return ("if (%s > 0.01) { float q_n = fx_hash(floor(fx_px(q_uv))"
                " + floor(aurea.time.y) * 0.37) - 0.5;"
                " q_c += vec3(q_n) * %s * 0.004; }" % (pid, pid))
    if op == "gateNoise":
        return ("{ float q_g = step(fx_hash(vec2(floor(aurea.time.x * 6.0),"
                " 3.7)), %s * 0.01); float q_n = fx_hash(floor(fx_px(q_uv)"
                " / 6.0) + floor(aurea.time.y) * 0.61) - 0.5;"
                " q_c += vec3(q_n) * q_g * 0.22; }" % pid)
    if op == "gateFlicker":
        return ("{ float q_g = step(fx_hash(vec2(floor(aurea.time.x * 9.0),"
                " 8.1)), %s * 0.01); q_c *= 1.0 + q_g *"
                " (fx_hash(vec2(floor(aurea.time.x * 9.0), 1.3)) - 0.5)"
                " * 0.5; }" % pid)
    if op == "flickerPct":
        return ("if (%s > 0.01) q_c *= 1.0 + (fx_hash(vec2(floor("
                "aurea.time.x * 11.0), 4.2)) - 0.5) * %s * 0.01;"
                % (pid, pid))
    if op == "pulsePct":
        return ("if (%s > 0.01) q_c *= 1.0 + sin(aurea.time.x * 3.14159)"
                " * %s * 0.003;" % (pid, pid))
    if op == "exposurePumpPct":
        return ("if (%s > 0.01) q_c *= 1.0 + sin(aurea.time.x * 0.9)"
                " * %s * 0.004;" % (pid, pid))
    if op == "wbDriftPct":
        return ("if (%s > 0.01) { float q_w = sin(aurea.time.x * 0.6)"
                " * %s * 0.01; q_c *= vec3(1.0 + q_w * 0.3, 1.0,"
                " 1.0 - q_w * 0.3); }" % (pid, pid))
    if op == "tempPct":
        return ("q_c *= vec3(1.0 + %s * 0.003, 1.0, 1.0 - %s * 0.003);"
                % (pid, pid))
    if op == "hueDeg":
        return "if (abs(%s) > 0.01) q_c = sb_hue(q_c, %s * 0.0174533);" % (pid, pid)
    if op == "contrastPct":
        return ("q_c = max((q_c - vec3(0.18)) * (%s * 0.01) + vec3(0.18),"
                " vec3(0.0));" % pid)
    if op == "monoPct":
        return ("if (%s > 0.01) q_c = mix(q_c, vec3(fx_luma(q_c)),"
                " clamp(%s * 0.01, 0.0, 1.0));" % (pid, pid))
    if op == "nightPct":
        return ("if (%s > 0.01) { float q_l = fx_luma(q_c);"
                " vec3 q_n = vec3(q_l * 0.25, q_l * 1.25 + 0.03, q_l * 0.35);"
                " q_c = mix(q_c, q_n, clamp(%s * 0.01, 0.0, 1.0)); }"
                % (pid, pid))
    if op == "blackLiftPct":
        return ("q_c += vec3(%s * 0.0025) * (1.0 - clamp(fx_luma(q_c),"
                " 0.0, 1.0));" % pid)
    if op == "alphaPct":
        return "q_a = clamp(q_a * %s * 0.01, 0.0, 1.0);" % pid
    if op == "vignettePct":
        return ("if (%s > 0.01) { float q_d = length(q_uv - vec2(0.5))"
                " * 1.4142; q_c *= 1.0 - smoothstep(0.45, 1.05, q_d)"
                " * %s * 0.01; }" % (pid, pid))
    if op == "shadowDarkPct":
        return "q_c *= 1.0 - smoothstep(0.45, 1.0, q_uv.y) * %s * 0.008;" % pid
    if op == "bandDark":
        return ("if (%s > 0.01) { float q_b = exp(-pow((q_uv.y - %s)"
                " * 9.0, 2.0)); q_c *= 1.0 - q_b * %s * 0.007; }"
                % (pid, arg, pid))
    if op == "bandBright":
        return ("if (%s > 0.01) { float q_b = exp(-pow((q_uv.y - %s)"
                " * 9.0, 2.0)); q_c *= 1.0 + q_b * %s * 0.005; }"
                % (pid, arg, pid))
    if op == "bandNoise":
        return ("if (%s > 0.01) { float q_b = exp(-pow((q_uv.y -"
                " fract(aurea.time.x * 0.13)) * 7.0, 2.0));"
                " float q_n = fx_hash(floor(fx_px(q_uv) / 3.0)"
                " + floor(aurea.time.y) * 0.43);"
                " q_c = mix(q_c, vec3(q_n), q_b * %s * 0.008); }"
                % (pid, pid))
    if op == "tearBand":
        return ("if (%s > 0.01) { float q_b = exp(-pow((q_uv.y -"
                " fract(aurea.time.x * 0.21)) * 10.0, 2.0));"
                " q_c = mix(q_c, vec3(fx_hash(floor(fx_px(q_uv) / 4.0)"
                " + floor(aurea.time.y) * 0.29)), q_b * %s * 0.009); }"
                % (pid, pid))
    if op == "scanPct":
        return ("if (%s > 0.01) q_c *= 1.0 - %s * 0.005 * (0.5 + 0.5 *"
                " sin(q_uv.y * float(%s) * 6.2831853));" % (pid, pid, arg))
    if op == "gridPct":
        return ("if (%s > 0.01) { vec2 q_g = abs(fract(fx_px(q_uv)"
                " / max(%s, 1.0)) - 0.5); float q_l = 1.0 - smoothstep("
                "0.46, 0.5, max(q_g.x, q_g.y)); q_c *= 1.0 - q_l * %s"
                " * 0.006; }" % (pid, arg, pid))
    if op == "edgeInkPct":
        return ("if (%s > 0.01) { vec2 q_e = fx_uv(vec2(1.5));"
                " float q_g = abs(fx_luma(textureLod(aurea_source, q_uv +"
                " vec2(q_e.x, 0.0), 0.0).rgb) - fx_luma(textureLod("
                "aurea_source, q_uv - vec2(q_e.x, 0.0), 0.0).rgb))"
                " + abs(fx_luma(textureLod(aurea_source, q_uv +"
                " vec2(0.0, q_e.y), 0.0).rgb) - fx_luma(textureLod("
                "aurea_source, q_uv - vec2(0.0, q_e.y), 0.0).rgb));"
                " q_c *= 1.0 - clamp(q_g * 2.5, 0.0, 1.0) * %s * 0.008; }"
                % (pid, pid))
    if op == "stampBox":
        return ("if (%s > 0.01) { vec2 q_p = q_uv - vec2(0.06, 0.88);"
                " float q_in = step(abs(q_p.x - 0.09), 0.09)"
                " * step(abs(q_p.y), 0.035);"
                " float q_seg = step(0.5, fract(q_uv.x * 90.0))"
                " * step(0.4, fract(q_uv.y * 160.0));"
                " float q_blink = 0.65 + 0.35 * step(0.0,"
                " sin(aurea.time.x * 6.2831853));"
                " q_c = mix(q_c, vec3(1.0, 0.85, 0.55), q_in * q_seg"
                " * q_blink * %s * 0.009); q_a = max(q_a, q_in * %s"
                " * 0.01); }" % (pid, pid, pid))
    if op == "borderPct":
        return ("if (%s > 0.01) { float q_b = %s * 0.005;"
                " float q_in = step(q_b, q_uv.x) * step(q_uv.x, 1.0 - q_b)"
                " * step(q_b, q_uv.y) * step(q_uv.y, 1.0 - q_b);"
                " q_c = mix(%s.rgb, q_c, q_in); q_a = max(q_a, 1.0 - q_in); }"
                % (pid, pid, arg))
    if op == "letterboxPct":
        return ("if (%s > 0.01) { float q_b = %s * 0.005;"
                " float q_in = step(q_b, q_uv.y)"
                " * step(q_uv.y, 1.0 - q_b); q_c *= q_in;"
                " q_a = max(q_a, 1.0 - q_in); }" % (pid, pid))
    if op == "enumLetterbox":
        cases = "".join("if (q_i == %d) q_b = %s;" % (i, float(v) * 0.005)
                        for i, v in enumerate(arg))
        return ("{ int q_i = int(floor(%s + 0.5)); float q_b = 0.0; %s"
                " float q_in = step(q_b, q_uv.y)"
                " * step(q_uv.y, 1.0 - q_b); q_c *= q_in;"
                " q_a = max(q_a, 1.0 - q_in); }" % (pid, cases))
    if op == "tintColor":
        return ("if (%s > 0.01) q_c = mix(q_c, %s.rgb * (0.3 +"
                " fx_luma(q_c)), clamp(%s * 0.01, 0.0, 1.0));"
                % (arg, pid, arg))
    if op == "matteMix":
        return ("if (%s_connected) { float q_m = fx_luma(textureLod(%s,"
                " q_uv, 0.0).rgb); vec3 q_s = textureLod(aurea_source,"
                " q_uv, 0.0).rgb; q_c = mix(q_c, q_s * (0.35 + q_m),"
                " clamp(%s * 0.01, 0.0, 1.0) * q_m); }" % (pid, pid, arg))
    if op == "mirrorMixPct":
        return ("if (%s > 0.01) { vec3 q_m = textureLod(aurea_source,"
                " vec2(q_uv.x, 1.0 - q_uv.y), 0.0).rgb;"
                " q_c = mix(q_c, q_m, smoothstep(0.55, 1.0, q_uv.y)"
                " * %s * 0.008); }" % (pid, pid))
    if op == "enumLook":
        cases = "".join(
            "if (q_i == %d) { q_sat = %s; q_bri = %s; q_hue = %s; }"
            % (i, float(s), float(b), float(h))
            for i, (s, b, h) in enumerate(arg))
        return ("{ int q_i = int(floor(%s + 0.5)); float q_sat = 1.0;"
                " float q_bri = 1.0; float q_hue = 0.0; %s"
                " q_c = sb_sat(q_c, q_sat) * q_bri;"
                " if (abs(q_hue) > 0.01) q_c = sb_hue(q_c,"
                " q_hue * 0.0174533); }" % (pid, cases))
    if op == "speedFlicker":
        return ("q_c *= 1.0 + (fx_hash(vec2(floor(aurea.time.x *"
                " max(%s, 0.1)), 6.3)) - 0.5) * 0.18;" % pid)
    raise ValueError(op)


def sb_x_glsl(slug):
    extras = V3_EXTRAS.get(slug, [])
    uv_lines, post_lines = [], []
    for param, op, arg in extras:
        if op in _UV_OPS:
            uv_lines.append("    " + _x_uv_code(param["id"], op, arg))
        else:
            code = _x_post_code(param["id"], op, arg)
            if code:
                post_lines.append("    " + code)
    return (
        "// ---- V3 original-control completion (own maths) ----\n"
        "vec2 sb_x_uv(vec2 q_uv) {\n" + "\n".join(uv_lines) +
        "\n    return q_uv;\n}\n"
        "vec4 sb_x_post(vec4 q_premul, vec2 q_uv) {\n"
        "    float q_a = q_premul.a;\n"
        "    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;\n" +
        "\n".join(post_lines) +
        "\n    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);\n}\n")


def sb_v3_params(slug, core_params):
    """core (original) + V3 original extras + finishing + V3 sections."""
    extras = [p for p, _op, _arg in V3_EXTRAS.get(slug, [])]
    have = {p["id"] for p in core_params} | {p["id"] for p in extras} \
        | {p["id"] for p in COMMON_PARAMS}
    return core_params + extras + COMMON_PARAMS + v3_params(have)


_V3_PRESET_TOUCH = {
    2: {"v3ShowColor": True, "v3Vibrance": 25},
    4: {"v3ShowDetail": True, "v3Sharpen": 35, "v3GlowAmt": 18},
    6: {"v3ShowAnim": True, "v3GrainAmt": 10, "v3VigAmt": 18},
    9: {"v3ShowColor": True, "v3MidContrast": 1.15, "v3SoftClip": 0.35},
    12: {"v3ShowAlpha": True, "v3BlendMode": 3, "v3Mix": 92},
}


def _lively_value(param):
    t = param["type"]
    if t == "bool":
        return not param["default"]
    if t == "enum":
        return (param["default"] + 1) % len(param["options"])
    if t == "color":
        return "#E4572E" if param["default"] != "#E4572E" else "#1FA8C9"
    if t == "point":
        return [min(param["default"][0] + 0.18, 1.0),
                max(param["default"][1] - 0.14, 0.0)]
    if t in ("float", "int", "angle"):
        d, lo, hi = param["default"], param["min"], param["max"]
        v = d + 0.3 * (hi - d) if d < lo + 0.7 * (hi - lo) \
            else d - 0.3 * (d - lo)
        return int(round(v)) if t == "int" else round(float(v), 3)
    return None


def sb_enrich_preset(slug, index, preset_set):
    """Presets exercise the new original + V3 sections (non-empty sets)."""
    if index == 0:
        return preset_set
    extras = [p for p, _o, _a in V3_EXTRAS.get(slug, [])
              if p["type"] != "layerImage"]
    if extras:
        for k in (0, 1):
            p = extras[(index * 2 + k) % len(extras)]
            if p["id"] not in preset_set:
                v = _lively_value(p)
                if v is not None:
                    preset_set[p["id"]] = v
    for k, v in _V3_PRESET_TOUCH.get(index, {}).items():
        preset_set.setdefault(k, v)
    return preset_set


# ============================================================ writer
MARGIN_OVERRIDE = {
    "3dfypro": 128, "face-3d": 96, "datamosh-2": 96, "dojo-glitch": 96,
    "matrix": 32, "crt-emulator": 32, "lofi": 32,
    "fredpelle-vhscam": 32, "vhscam": 32, "bleed": 320, "mxm": 64,
}
RESERVED = {"distance", "smooth", "sample", "filter", "texture", "time",
            "length", "color", "mix", "float", "uv", "main", "source"}


def description_en(vendor, name, summary):
    text = (summary + " Independent counterpart of the " + vendor
            + " tool \"" + name + "\" for AUREA, written from scratch "
            "(own maths, presets and look; no original code, presets or "
            "assets). Not affiliated with or endorsed by " + vendor + ".")
    assert len(text) <= 512, (name, len(text))
    return text


def description_pt(vendor, name, summary):
    text = (summary + " Equivalente independente da ferramenta \"" + name
            + "\" (" + vendor + ") para o AUREA, escrito do zero. "
            "Sem vinculo com " + vendor + ".")
    if len(text) > 512:
        text = text[:509] + "..."
    return text


def write_shader_plugin(p):
    slug = p["slug"]
    out = ROOT / "plugins" / slug
    out.mkdir(parents=True, exist_ok=True)
    params = sb_v3_params(slug, p["core"])
    ids = [q["id"] for q in params]
    assert len(ids) == len(set(ids)), (slug, "duplicate param ids")
    assert 90 <= len(params) <= 160, (slug, len(params))
    for q in params:
        assert q["id"] not in RESERVED, (slug, q["id"])
        assert len(q["id"]) <= 32 and len(q["label"]) <= 48, (slug, q)
    assert len(p["category"]) <= 32, slug
    # Presets: first entry must be the default; its set lists every
    # scalar/colour/point default explicitly (app rejects empty sets).
    preset_list = []
    defaults = {}
    for q in params:
        if q["type"] in ("layerImage", "gradient", "curve"):
            continue
        defaults[q["id"]] = q["default"]
    for i, preset in enumerate(p["presets"]):
        s = sb_enrich_preset(slug, i, dict(preset["set"]))
        if i == 0:
            assert preset["id"] == "default", slug
            merged = dict(defaults)
            merged.update(s)
            s = merged
        assert s, (slug, preset["id"], "empty preset set")
        for key, value in s.items():
            assert key in ids, (slug, preset["id"], key)
            q = next(x for x in params if x["id"] == key)
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= value <= q["max"], (slug, preset["id"], key, value)
            if q["type"] == "enum":
                assert 0 <= value < len(q["options"]), (slug, preset["id"], key)
        preset_list.append({"id": preset["id"], "name": preset["name"],
                            "set": s})
    assert len(preset_list) == 14, (slug, len(preset_list))
    passes = []
    targets = ["fxa", "fxb"]
    n = len(p["passes"])
    for i, (scale, code) in enumerate(p["passes"]):
        fname = "pass%d.frag" % (i + 1)
        body = code.strip() + "\n"
        if i == n - 1:
            # Finish wrapper owns aurea_main; effect code is sb_effect_main.
            assert "vec4 aurea_main" in body, slug
            body = body.replace("vec4 aurea_main", "vec4 sb_effect_main", 1)
            finish = OWN_FINISH.replace(
                "vec4 aurea_main(vec2 uv) { return sb_finish(sb_effect_main(uv), uv); }",
                "")
            body = (body + "\n" + finish.strip() + "\n"
                    + sb_x_glsl(slug) + "\n" + V3_GLSL.strip() + "\n"
                    + "vec4 aurea_main(vec2 uv) { vec2 q_uv = sb_x_uv(uv);"
                      " return v3_post(sb_x_post(sb_finish("
                      "sb_effect_main(q_uv), q_uv), uv), uv); }\n")
        text = SHARED.rstrip() + "\n\n" + OWN_COMMON.strip() + "\n\n" + body
        (out / fname).write_text(text, encoding="utf-8")
        entry = {"shader": fname}
        if i < n - 1:
            entry["target"] = targets[i]
        if scale != 1.0:
            entry["scale"] = scale
        if i > 0:
            entry["inputs"] = {targets[j]: targets[j] for j in range(i)}
        passes.append(entry)
    manifest = {
        "aureaPlugin": 3.1,
        "id": "community.%s.%s" % (p["vendor_slug"], slug),
        "version": "3.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": p["name"], "pt-BR": p["name"]},
        "description": {
            "en": description_en(p["vendor_disp"], p["name"], p["summary"]),
            "pt-BR": description_pt(p["vendor_disp"], p["name"], p["summary"]),
        },
        "category": p["category"],
        "kind": "shader",
        "params": params,
        "presets": preset_list,
        "passes": passes,
        "margin": MARGIN_OVERRIDE.get(slug, p["margin"]),
    }
    if p["uses"]:
        manifest["uses"] = p["uses"]
    (out / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    return len(params), len(preset_list), n


def write_geo_panel():
    slug = "geolayers-3"
    out = ROOT / "plugins" / slug
    out.mkdir(parents=True, exist_ok=True)
    summary = ("Map scene generator: mapcomp style, bearing and pitch, "
               "feature layers (buildings, borders, streets, lakes, "
               "rivers), animated route, labels, CSV data and camera "
               "move from entered coordinates. No live tiles.")
    manifest = {
        "aureaPlugin": 3,
        "id": "community.aescripts.geolayers-3",
        "version": "3.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": "GEOLayers 3", "pt-BR": "GEOLayers 3"},
        "description": {
            "en": description_en("aescripts + aeplugins", "GEOLayers 3", summary),
            "pt-BR": description_pt("aescripts + aeplugins", "GEOLayers 3", summary),
        },
        "category": "GEOLayers Maps",
        "kind": "panel",
        "script": "main.js",
        "ui": {
            "panels": [{
                "id": "main",
                "title": {"en": "GEOLayers 3", "pt-BR": "GEOLayers 3"},
                "icon": "flag",
                "placement": ["editor.panel", "home.tab"],
                "onOpen": "onOpen",
                "controls": GEO_CONTROLS,
            }],
            "actions": [],
        },
    }
    (out / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    (out / "main.js").write_text(GEO_SCRIPT.strip() + "\n", encoding="utf-8")
    return len(GEO_CONTROLS)


def write_aep():
    """docs/aep/mine_scripts_b.json: AE matchNames are not public for
    these script/panel/one-click tools (vendor pages and aescripts
    listings searched 2026-12-19), so aeMatchName stays null rather
    than invented; labels/units/order align to the originals."""
    import re as _re
    entries = []
    for p in PLUGINS:
        slug = p["slug"]
        params = sb_v3_params(slug, p["core"])
        core_ids = {q["id"] for q in p["core"]} | {
            q["id"] for q, _o, _a in V3_EXTRAS.get(slug, [])}
        plist = []
        for q in params:
            m = _re.search(r"\(([^)]+)\)\s*$", q["label"])
            unit = m.group(1) if m else None
            label = _re.sub(r"\s*\([^)]+\)\s*$", "", q["label"])
            plist.append({
                "id": q["id"], "aeMatchName": None, "aeLabel": label,
                "unit": unit,
                "scale": 1 if q["type"] in ("float", "int", "angle") else None,
                "extension": q["id"] not in core_ids,
            })
        entries.append({
            "pluginId": "community.%s.%s" % (p["vendor_slug"], slug),
            "slug": slug, "aeMatchName": None, "aeName": p["name"],
            "matchNameConfidence": "no public AE matchName found for "
            "this script/panel tool (vendor/aescripts pages searched "
            "2026-12-19); labels from vendor documentation, matchNames "
            "left null rather than invented",
            "params": plist,
        })
    entries.append({
        "pluginId": "community.aescripts.geolayers-3",
        "slug": "geolayers-3", "aeMatchName": None,
        "aeName": "GEOLayers 3",
        "matchNameConfidence": "panel/extension, no AE effect "
        "matchName; control labels follow the original panel sections",
        "params": [{
            "id": c["id"], "aeMatchName": None,
            "aeLabel": c.get("label", c.get("text", c["id"])),
            "unit": None, "scale": None, "extension": False,
        } for c in GEO_CONTROLS],
    })
    out = ROOT / "docs" / "aep" / "mine_scripts_b.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    return len(entries)


def main():
    for p in PLUGINS:
        n_params, n_presets, n_passes = write_shader_plugin(p)
        print("%-18s shader  params=%d presets=%d passes=%d"
              % (p["slug"], n_params, n_presets, n_passes))
    n_controls = write_geo_panel()
    print("%-18s panel   controls=%d" % ("geolayers-3", n_controls))
    print("aep entries=%d -> docs/aep/mine_scripts_b.json" % write_aep())


if __name__ == "__main__":
    main()
