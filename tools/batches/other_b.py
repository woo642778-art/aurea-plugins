#!/usr/bin/env python3
"""Generator: Batch 2d "Other AE Plugins" (11 effects) for AUREA.

Lockdown, Memleak, Neat Video Pro, Newton, PathBlurFX, PixDither,
Pixel Extender, Superluminal Stardust, TheSauceCode, VariFont, xCloner.
Independent, from-scratch shader counterparts. Tracking (Lockdown),
physics (Newton) and denoise (Neat Video Pro) originals are honest
shader approximations, stated in their descriptions.
Run: python3 tools/batches/other_b.py
Writes plugins/<slug>/{plugin.json,passN.frag}; shared.glsl prepended.
Quality bar: 50-65 functional params, 14 presets per effect.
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


BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"]
QUALITY_OPTS = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]

# Common pro section appended to every effect (20 params, neutral defaults).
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
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100),
    F("pulseSpeed", "Pulse Speed (Hz)", 0.5, 0, 10),
    E("masterBlendMode", "Master Blend Mode", BLEND_OPTS, 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

OWN_COMMON = r"""
float ob_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 ob_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 ob_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int ob_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 ob_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float ob_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
float ob_bayer2(vec2 q_a) {
    q_a = floor(q_a);
    return fract(dot(q_a, vec2(0.5, q_a.y * 0.75)));
}
float ob_bayer4(vec2 q_a) { return ob_bayer2(q_a * 0.5) * 0.25 + ob_bayer2(q_a); }
float ob_bayer8(vec2 q_a) { return ob_bayer4(q_a * 0.5) * 0.25 + ob_bayer2(q_a); }
float ob_reflect(float q_x, float q_lo, float q_hi) {
    float q_w = max(q_hi - q_lo, 0.001);
    float q_t = mod(q_x - q_lo, q_w * 2.0);
    return q_lo + mix(q_t, q_w * 2.0 - q_t, step(q_w, q_t));
}
"""

OWN_FINISH = r"""
vec4 ob_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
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
    q_c.rgb = ob_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = ob_hue(q_c.rgb, gradeHue);
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853
                        + fx_hash1(seed) * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        float q_d = length(q_uv - vec2(0.5)) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(q_r, q_r + q_soft, q_d) * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, seed));
        vec3 q_grain = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_grain * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              ob_blend_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return ob_finish(ob_effect_main(uv), uv); }
"""


def preset(name, **kw):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return {"id": slug, "name": name, "set": kw}


def plug(slug, name, vendor_slug, vendor_disp, category, summary,
         params, presets, passes, margin, uses=None):
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    # App rejects a preset with an empty "set": the Default preset must
    # list every param default explicitly (skip curve/gradient/layerImage).
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, vendor_slug=vendor_slug,
                vendor_disp=vendor_disp, category=category, summary=summary,
                params=all_params,
                presets=presets, passes=passes, margin=margin, uses=uses)


PLUGINS = []

# ==========================================================================
# 1. Lockdown — planar-track warp approximation
# ==========================================================================
PLUGINS.append(plug(
    "lockdown", "Lockdown", "chris-vranos", "Chris Vranos",
    "Chris Vranos Track",
    "Planar-track style warp approximation: four corner pins with a "
    "projective solve, subdivided mesh warp, stabilize view, grid and "
    "marker overlays. No real tracking is performed.",
    [
        E("warpMode", "Warp Mode",
          ["Corner Pin", "Stabilize", "Mesh Warp", "Corner + Mesh"], 3),
        P("cornerTL", "Corner: Top Left", [0.06, 0.08]),
        P("cornerTR", "Corner: Top Right", [0.94, 0.05]),
        P("cornerBR", "Corner: Bottom Right", [0.96, 0.93]),
        P("cornerBL", "Corner: Bottom Left", [0.04, 0.95]),
        F("warpAmount", "Warp Amount (%)", 100, 0, 200),
        I("meshCols", "Mesh Columns", 10, 2, 40),
        I("meshRows", "Mesh Rows", 8, 2, 40),
        F("meshWarpAmount", "Mesh Warp Amount (px)", 14, 0, 200),
        F("meshNoiseScale", "Mesh Noise Scale", 1.0, 0.1, 6),
        F("meshAnimateSpeed", "Mesh Animation Speed", 0.35, 0, 5),
        F("meshPhase", "Mesh Phase", 0, 0, 100),
        F("meshDetail", "Mesh Detail (Octaves)", 3, 1, 6),
        F("bulgeAmount", "Bulge Amount (px)", 0, -300, 300),
        P("bulgeCenter", "Bulge Center", [0.5, 0.5]),
        F("bulgeRadius", "Bulge Radius (%)", 45, 5, 150),
        F("perspectiveAmount", "Perspective Amount (%)", 0, -100, 100),
        A("rotationAmount", "Rotation"),
        F("scaleX", "Scale X (%)", 100, 10, 400),
        F("scaleY", "Scale Y (%)", 100, 10, 400),
        F("offsetX", "Offset X (px)", 0, -1000, 1000),
        F("offsetY", "Offset Y (px)", 0, -1000, 1000),
        P("anchorPoint", "Anchor Point", [0.5, 0.5]),
        F("stabilizeAmount", "Stabilize Amount (%)", 70, 0, 150),
        F("trackSmooth", "Track Smoothing (%)", 40, 0, 100),
        B("invertWarp", "Invert Warp"),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        F("edgeFeather", "Edge Feather (px)", 2, 0, 80),
        F("motionBlurAmount", "Motion Blur (%)", 25, 0, 200),
        E("quality", "Quality", QUALITY_OPTS, 1),
        B("gridOverlay", "Show Mesh Grid", True),
        C("gridColor", "Grid Color", "#35E0FF"),
        F("gridOpacity", "Grid Opacity (%)", 45, 0, 100),
        F("gridWidth", "Grid Width (px)", 1.4, 0.4, 8),
        F("markerSize", "Corner Marker Size (px)", 11, 0, 60),
        E("viewMode", "View",
          ["Result", "Result + Grid", "Alpha Matte", "Warp Map"], 1),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Screen Insert", warpMode=0, gridOverlay=False, viewMode=0,
               cornerTL=[0.18, 0.22], cornerTR=[0.82, 0.18],
               cornerBR=[0.85, 0.78], cornerBL=[0.15, 0.82]),
        preset("Stabilized Plate", warpMode=1, stabilizeAmount=100,
               trackSmooth=75, viewMode=0, gridOverlay=False),
        preset("Soft Surface Bend", warpMode=2, meshWarpAmount=42,
               meshCols=14, meshRows=10, viewMode=0, gridOverlay=False),
        preset("Breathing Mesh", warpMode=3, meshWarpAmount=30,
               meshAnimateSpeed=1.2, viewMode=0, gridOverlay=False,
               pulseAmount=12),
        preset("Grid Check", viewMode=1, gridOpacity=90, markerSize=18,
               meshCols=16, meshRows=12),
        preset("Warp Map Debug", viewMode=3, meshWarpAmount=55),
        preset("Matte Check", viewMode=2, edgeFeather=8),
        preset("Fisheye Bulge", bulgeAmount=150, bulgeRadius=70,
               warpMode=3, viewMode=0, gridOverlay=False),
        preset("Pinch In", bulgeAmount=-130, bulgeRadius=55,
               viewMode=0, gridOverlay=False),
        preset("Tilted Billboard", perspectiveAmount=55, rotationAmount=8,
               scaleX=88, viewMode=0, gridOverlay=False),
        preset("Half Warp Blend", warpAmount=50, blendWithOriginal=35,
               viewMode=0, gridOverlay=False),
        preset("Motion Smeared Track", motionBlurAmount=140, quality=3,
               meshWarpAmount=36, viewMode=0, gridOverlay=False),
        preset("Warm Graded Insert", warpMode=0, viewMode=0,
               gridOverlay=False, gradeTemperature=35,
               gradeSaturation=112, vignetteAmount=22),
    ],
    [(1.0, r"""
// Projective map unit square -> quad (TL,TR,BR,BL); returns source uv.
vec2 ld_quad_uv(vec2 q_uv) {
    vec2 p0 = cornerTL; vec2 p1 = cornerTR;
    vec2 p2 = cornerBR; vec2 p3 = cornerBL;
    vec2 d1 = p1 - p2; vec2 d2 = p3 - p2;
    vec2 s = p0 - p1 + p2 - p3;
    float den = d1.x * d2.y - d1.y * d2.x;
    float g = 0.0; float h = 0.0;
    if (abs(den) > 1e-6) {
        g = (s.x * d2.y - s.y * d2.x) / den;
        h = (d1.x * s.y - d1.y * s.x) / den;
    }
    // Forward matrix columns for (u,v,1); invert 3x3 via adjugate.
    vec3 c0 = vec3(p1.x - p0.x + g * p1.x, p1.y - p0.y + g * p1.y, g);
    vec3 c1 = vec3(p3.x - p0.x + h * p3.x, p3.y - p0.y + h * p3.y, h);
    vec3 c2 = vec3(p0.x, p0.y, 1.0);
    vec3 r0 = cross(c1, c2); vec3 r1 = cross(c2, c0); vec3 r2 = cross(c0, c1);
    float det = dot(c0, r0);
    vec3 q = vec3(dot(r0, vec3(q_uv, 1.0)), dot(r1, vec3(q_uv, 1.0)),
                  dot(r2, vec3(q_uv, 1.0))) / max(det, 1e-9);
    if (abs(det) < 1e-9) return q_uv;
    return q.xy / max(q.z, 1e-6);
}
vec4 aurea_main(vec2 uv) {
    int mode = int(floor(warpMode + 0.5));
    float amt = warpAmount * 0.01;
    vec2 srcUv = uv;
    if (mode == 0 || mode == 3) {
        vec2 quad = ld_quad_uv(uv);
        srcUv = mix(uv, quad, clamp(amt, 0.0, 2.0));
    }
    if (mode == 1) {
        vec2 ctr = (cornerTL + cornerTR + cornerBR + cornerBL) * 0.25;
        vec2 drift = (ctr - vec2(0.5)) * (stabilizeAmount * 0.01);
        float sm = 1.0 - trackSmooth * 0.006;
        srcUv = uv + drift * sm
              + fx_uv(vec2(sin(aurea.time.x * 1.7 + seed),
                           cos(aurea.time.x * 1.3 + seed * 0.7))
                      * trackSmooth * 0.04);
    }
    // Anchor transform: rotate / scale / offset / perspective.
    vec2 rel = srcUv - anchorPoint;
    rel = fx_rot(rel, rotationAmount * amt);
    rel /= max(vec2(scaleX, scaleY) * 0.01, vec2(0.05));
    rel.x *= 1.0 + rel.y * (perspectiveAmount * 0.01) * 0.8;
    srcUv = anchorPoint + rel + fx_uv(vec2(offsetX, offsetY));
    // Bulge around a centre.
    vec2 bRel = fx_px(uv - bulgeCenter);
    float bDist = length(bRel);
    float bRad = max(bulgeRadius * 0.01, 0.01)
               * max(aurea.region.z, aurea.region.w);
    float bK = exp(-(bDist * bDist) / max(bRad * bRad, 1.0));
    srcUv -= fx_uv(normalize(bRel + vec2(1e-5)) * bulgeAmount * bK * amt);
    // Subdivided mesh warp (animated fbm displacement).
    if (mode == 2 || mode == 3) {
        vec2 cell = vec2(float(meshCols), float(meshRows));
        vec2 mp = uv * cell * meshNoiseScale;
        float tt = aurea.time.x * meshAnimateSpeed + meshPhase * 0.1
                 + float(seed) * 0.37;
        int oct = int(clamp(meshDetail, 1.0, 6.0));
        float nx = fx_fbm(mp + vec2(tt, 0.0), oct) - 0.5;
        float ny = fx_fbm(mp + vec2(31.7, tt * 0.83), oct) - 0.5;
        float cellK = sin(uv.x * cell.x * 3.14159)
                    * sin(uv.y * cell.y * 3.14159);
        srcUv += fx_uv(vec2(nx, ny) * meshWarpAmount * 2.0
                       * (0.35 + 0.65 * abs(cellK)) * amt);
    }
    if (invertWarp > 0.5) srcUv = uv - (srcUv - uv);
    vec2 delta = srcUv - uv;
    vec4 col = vec4(0.0);
    int taps = ob_taps(quality);
    float mb = motionBlurAmount * 0.01;
    int steps = mb > 0.02 ? min(taps, 16) : 1;
    for (int i = 0; i < 16; ++i) {
        if (i >= steps) break;
        float t = steps > 1 ? (float(i) / float(steps - 1) - 0.5) : 0.0;
        col += fx_src(ob_edge_uv(srcUv + delta * t * mb, edgeMode));
    }
    col /= float(steps);
    // Pack warp info into alpha-safe channels for pass 2 via rgb scaling:
    // pass 2 recomputes overlay from uv, so just return the warped image.
    return col;
}
"""),
     (1.0, r"""
float ld_line(float q_x, float q_w) {
    float q_f = abs(fract(q_x) - 0.5);
    return 1.0 - smoothstep(0.5 - q_w, 0.5, q_f);
}
vec4 aurea_main(vec2 uv) {
    vec4 warped = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    int view = int(floor(viewMode + 0.5));
    vec4 straight = fx_straight(warped);
    // Edge feather from the layer box.
    vec2 luv = aurea_layer_uv(uv);
    vec2 edgeDist = min(luv, vec2(1.0) - luv)
                  * vec2(aurea.layer.x, aurea.layer.y);
    float feather = smoothstep(0.0, max(edgeFeather, 0.01),
                               min(edgeDist.x, edgeDist.y));
    straight.a *= mix(1.0, feather, step(0.01, edgeFeather));
    vec4 col = fx_out(straight);
    if (view == 2) {
        return fx_out(vec4(vec3(straight.a), 1.0));
    }
    if (view == 3) {
        vec2 cell = vec2(float(meshCols), float(meshRows));
        vec3 map = vec3(uv.x, uv.y,
                        fx_fbm(uv * cell * meshNoiseScale
                               + float(seed) * 0.37, 3));
        return fx_out(vec4(map * 0.85, max(straight.a, 0.35)));
    }
    if ((view == 1 || gridOverlay > 0.5) && gridOpacity > 0.5) {
        vec2 gp = uv * vec2(float(meshCols), float(meshRows));
        vec2 px = fx_px(uv);
        float lw = gridWidth / max(aurea.region.z / float(meshCols), 1.0);
        float line = max(ld_line(gp.x, lw), ld_line(gp.y, lw));
        // Corner markers (rings).
        float marker = 0.0;
        vec2 corners[4];
        corners[0] = cornerTL; corners[1] = cornerTR;
        corners[2] = cornerBR; corners[3] = cornerBL;
        for (int i = 0; i < 4; ++i) {
            float d = length(px - fx_px(corners[i]));
            marker = max(marker,
                (1.0 - smoothstep(markerSize - 1.5, markerSize, d))
                * smoothstep(markerSize * 0.45, markerSize * 0.6, d));
        }
        float gk = clamp(max(line, marker) * gridOpacity * 0.01, 0.0, 1.0);
        vec4 top = fx_out(vec4(gridColor.rgb, gk));
        col = fx_composite(top, col, 0.0);
    }
    col = mix(src, col, clamp(opacityAmount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=256,
))

# ==========================================================================
# 2. Memleak — memory-corruption glitch
# ==========================================================================
PLUGINS.append(plug(
    "memleak", "Memleak", "memleak", "Memleak",
    "Memleak Glitch",
    "Memory-corruption glitch: leaking blocks, channel bleed, frozen "
    "regions held from the previous frame, data-moshing smear, tears, "
    "bit crush and scanline rot.",
    [
        F("amount", "Corruption Amount (%)", 70, 0, 200),
        F("glitchSpeed", "Glitch Speed (Hz)", 7, 0, 60),
        F("burstRate", "Burst Rate (Hz)", 1.4, 0, 20),
        F("burstDuty", "Burst Duty (% of time)", 45, 0, 100),
        F("timeOffset", "Time Offset (s)", 0, -100, 100),
        F("blockSizeX", "Block Width (px)", 150, 4, 1200),
        F("blockSizeY", "Block Height (px)", 42, 2, 600),
        F("blockDensity", "Block Density (%)", 26, 0, 100),
        F("blockShiftX", "Block Shift X (px)", 130, 0, 1200),
        F("blockShiftY", "Block Shift Y (px)", 18, 0, 600),
        F("blockColorAmount", "Block Data Colour (%)", 22, 0, 100),
        C("dataColor", "Data Colour", "#27FF6A"),
        F("channelLeak", "Channel Leak (px)", 16, 0, 300),
        A("channelLeakAngle", "Channel Leak Angle", 90),
        F("channelSwapChance", "Channel Swap Blocks (%)", 16, 0, 100),
        F("invertChance", "Invert Blocks (%)", 10, 0, 100),
        F("freezeAmount", "Freeze Blocks (%)", 35, 0, 100),
        F("freezeBlockSize", "Freeze Block Size (px)", 190, 8, 1200),
        F("historyAmount", "Previous Frame Leak (%)", 55, 0, 100),
        F("historyShiftX", "History Shift X (px)", 24, -600, 600),
        F("historyShiftY", "History Shift Y (px)", 0, -600, 600),
        F("moshAmount", "Data Mosh Smear (%)", 40, 0, 100),
        F("moshLength", "Mosh Length (px)", 170, 0, 1200),
        A("moshAngle", "Mosh Angle", 90),
        F("tearAmount", "Line Tears (px)", 55, 0, 800),
        F("tearDensity", "Tear Density (%)", 14, 0, 100),
        F("rollAmount", "Vertical Roll (px)", 0, -800, 800),
        F("rollSpeed", "Roll Speed (px/s)", 0, -600, 600),
        F("scanlineAmount", "Scanline Rot (%)", 28, 0, 100),
        F("scanlineSpacing", "Scanline Spacing (px)", 3, 1, 32),
        F("noiseAmount", "Digital Noise (%)", 30, 0, 100),
        F("noiseScale", "Noise Scale (px)", 2.2, 0.5, 24),
        F("bitCrush", "Bit Crush (%)", 24, 0, 100),
        I("posterizeLevels", "Posterize Levels", 24, 2, 64),
        F("hueCorrupt", "Hue Corruption (%)", 25, 0, 100),
        F("edgeSmear", "Edge Smear (%)", 30, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 1),
        E("viewMode", "View", ["Result", "Blocks Only", "Freeze Matte"], 0),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Subtle Leak", amount=28, blockDensity=10, noiseAmount=12,
               burstDuty=22, channelLeak=5),
        preset("Total Corruption", amount=165, blockDensity=55,
               blockColorAmount=55, invertChance=30, bitCrush=60,
               noiseAmount=65, burstDuty=85),
        preset("Frozen Buffer", freezeAmount=85, historyAmount=90,
               amount=55, moshAmount=65, glitchSpeed=2),
        preset("Datamosh Melt", moshAmount=95, moshLength=520,
               blockDensity=18, tearAmount=90, historyAmount=70),
        preset("RGB Bleed", channelLeak=64, channelSwapChance=35,
               blockDensity=14, hueCorrupt=55),
        preset("VHS Rot", scanlineAmount=70, rollAmount=120,
               rollSpeed=90, noiseAmount=45, bitCrush=35,
               gradeSaturation=78),
        preset("Matrix Data", dataColor="#27FF6A", blockColorAmount=70,
               blockSizeY=18, noiseAmount=40, gradeSaturation=130),
        preset("Magenta Crash", dataColor="#FF2BD6", blockColorAmount=60,
               invertChance=22, hueCorrupt=70),
        preset("Slow Decay", glitchSpeed=1.2, burstRate=0.4, burstDuty=70,
               freezeAmount=60, amount=85),
        preset("Strobe Bursts", burstRate=6, burstDuty=18, amount=140,
               invertChance=35, pulseAmount=25, pulseSpeed=6),
        preset("Blocks Debug", viewMode=1, blockDensity=45),
        preset("Freeze Matte Debug", viewMode=2, freezeAmount=60),
        preset("Clean Broadcast Glitch", amount=45, bitCrush=0,
               noiseAmount=8, scanlineAmount=0, blockDensity=16,
               gradeContrast=108),
    ],
    [(1.0, r"""
float ml_gate(float q_t) {
    float q_cycle = fract(q_t * burstRate);
    float q_on = step(q_cycle, burstDuty * 0.01);
    return mix(1.0, q_on, step(0.01, burstRate));
}
vec4 aurea_main(vec2 uv) {
    float amt = amount * 0.01;
    float t = aurea.time.x + timeOffset;
    float frame = floor(t * max(glitchSpeed, 0.001));
    float gate = ml_gate(t);
    float act = amt * mix(0.18, 1.0, gate);
    vec2 px = fx_px(uv);
    vec2 suv = uv;
    // Vertical roll.
    float roll = rollAmount + rollSpeed * t;
    suv.y = fract(suv.y + fx_uv(vec2(0.0, roll * act)).y);
    // Block corruption.
    vec2 cellSize = vec2(max(blockSizeX, 2.0), max(blockSizeY, 2.0));
    vec2 cell = floor(px / cellSize);
    float cellHash = fx_hash(cell + vec2(frame * 3.17, float(seed)));
    float blockOn = step(1.0 - blockDensity * 0.01 * act, cellHash);
    vec2 shift = (fx_hash2(cell * 1.71 + vec2(frame, float(seed))) - 0.5)
               * vec2(blockShiftX, blockShiftY) * 2.0 * act;
    suv += fx_uv(shift * blockOn);
    // Line tears.
    float row = floor(px.y / 6.0);
    float tearHash = fx_hash(vec2(row, frame * 1.93 + float(seed)));
    float tearOn = step(1.0 - tearDensity * 0.01 * act, tearHash);
    suv.x += fx_uv(vec2((tearHash - 0.5) * tearAmount * 2.0
                        * tearOn * act, 0.0)).x;
    // Data-mosh smear: stretch samples along the mosh direction in blocks.
    vec2 moshDir = fx_dir(moshAngle);
    vec4 col = fx_src(suv);
    if (moshAmount > 0.5 && moshLength > 1.0) {
        int taps = min(ob_taps(quality), 24);
        vec4 acc = vec4(0.0); float wsum = 0.0;
        float moshCell = fx_hash(floor(px / vec2(90.0, 34.0))
                                 + vec2(frame * 0.71, float(seed)));
        float moshK = step(0.35, moshCell) * (moshAmount * 0.01) * act;
        for (int i = 0; i < 24; ++i) {
            if (i >= taps) break;
            float tt = float(i) / float(max(taps - 1, 1));
            float w = exp(-tt * 2.6);
            acc += fx_src(suv - fx_uv(moshDir * moshLength * tt * moshK)) * w;
            wsum += w;
        }
        col = mix(col, acc / max(wsum, 1e-5), clamp(moshK, 0.0, 1.0));
    }
    // Channel leak.
    if (channelLeak > 0.1) {
        vec2 leak = fx_uv(fx_dir(channelLeakAngle) * channelLeak * act);
        vec4 cr = fx_src(suv + leak);
        vec4 cb = fx_src(suv - leak);
        col = vec4(cr.r, col.g, cb.b, max(col.a, max(cr.a, cb.a) * 0.85));
    }
    vec4 straight = fx_straight(col);
    // Per-block channel swap / invert / data colour.
    float swapHash = fx_hash(cell * 2.39 + vec2(frame * 5.1, float(seed)));
    if (blockOn > 0.5 && swapHash < channelSwapChance * 0.01 * act) {
        straight.rgb = straight.brg;
    }
    float invHash = fx_hash(cell * 3.71 + vec2(frame * 7.3, float(seed)));
    if (blockOn > 0.5 && invHash < invertChance * 0.01 * act) {
        straight.rgb = fx_lin(vec3(1.0) - fx_srgb(straight.rgb));
    }
    float dataHash = fx_hash(cell * 4.13 + vec2(frame * 9.7, float(seed)));
    float dataK = blockOn * step(1.0 - blockColorAmount * 0.01 * act, dataHash);
    straight.rgb = mix(straight.rgb,
                       dataColor.rgb * (0.35 + fx_luma(straight.rgb)),
                       clamp(dataK, 0.0, 1.0));
    if (hueCorrupt > 0.5) {
        float hk = (fx_hash(cell + vec2(frame, float(seed) * 1.3)) - 0.5)
                 * hueCorrupt * 0.01 * act * blockOn;
        straight.rgb = ob_hue(straight.rgb, hk * 6.2831853);
    }
    // Freeze matte is computed in pass 2; encode block mask in alpha lift.
    return fx_out(straight);
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    float amt = amount * 0.01;
    float t = aurea.time.x + timeOffset;
    float frame = floor(t * max(glitchSpeed, 0.001));
    vec2 px = fx_px(uv);
    // Frozen blocks leak the previous frame (history).
    vec2 fCell = floor(px / max(freezeBlockSize, 4.0));
    float fHash = fx_hash(fCell + vec2(float(seed) * 2.7, 4.2));
    float freezeMask = step(1.0 - freezeAmount * 0.01, fHash);
    vec4 hist = textureLod(aurea_history,
                           uv + fx_uv(vec2(historyShiftX, historyShiftY)), 0.0);
    float histK = freezeMask * (historyAmount * 0.01) * clamp(amt, 0.0, 1.5);
    col = mix(col, hist, clamp(histK, 0.0, 0.96));
    int view = int(floor(viewMode + 0.5));
    if (view == 2) return fx_out(vec4(vec3(freezeMask), 1.0));
    vec4 straight = fx_straight(col);
    if (view == 1) {
        vec2 cellSize = vec2(max(blockSizeX, 2.0), max(blockSizeY, 2.0));
        vec2 cell = floor(px / cellSize);
        float bh = fx_hash(cell + vec2(frame * 3.17, float(seed)));
        float on = step(1.0 - blockDensity * 0.01 * amt, bh);
        return fx_out(vec4(mix(straight.rgb * 0.25, dataColor.rgb, on), 1.0));
    }
    // Edge smear: blend toward a wide blur where alpha edges are.
    if (edgeSmear > 0.5) {
        vec4 blurred = fx_blur_tex(fxa, uv, 26.0, 16);
        float edge = clamp(abs(col.a - blurred.a) * 3.0, 0.0, 1.0);
        straight.rgb = mix(straight.rgb, fx_straight(blurred).rgb,
                           edge * edgeSmear * 0.01 * clamp(amt, 0.0, 1.0));
    }
    // Bit crush + posterize in sRGB.
    vec3 srgb = fx_srgb(straight.rgb);
    float levels = mix(256.0, float(posterizeLevels),
                       clamp(bitCrush * 0.01 * amt, 0.0, 1.0));
    srgb = floor(srgb * levels + 0.5) / levels;
    straight.rgb = fx_lin(srgb);
    // Digital noise + scanline rot.
    if (noiseAmount > 0.5) {
        vec2 nCell = floor(px / max(noiseScale, 0.25));
        float n = fx_hash(nCell + vec2(frame * 11.3, float(seed)));
        straight.rgb += (n - 0.5) * noiseAmount * 0.01 * 0.55 * amt;
    }
    if (scanlineAmount > 0.5) {
        float scan = 0.5 + 0.5 * sin(px.y / max(scanlineSpacing, 0.5)
                                      * 6.2831853);
        straight.rgb *= 1.0 - scan * scanlineAmount * 0.01 * 0.5 * amt;
    }
    vec4 outCol = fx_out(straight);
    outCol = mix(src, outCol, clamp(opacityAmount * 0.01, 0.0, 1.0));
    outCol = mix(outCol, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return outCol;
}
""")],
    margin=192, uses=["history"],
))

# ==========================================================================
# 3. Neat Video Pro — denoise approximation
# ==========================================================================
PLUGINS.append(plug(
    "neat-video-pro", "Neat Video Pro", "neat-video", "Neat Video",
    "Neat Video Denoise",
    "Spatial and temporal noise reduction approximation: profile-driven "
    "bilateral filtering, chroma cleanup, detail preservation, flicker "
    "reduction and sharpening. Not the original algorithm.",
    [
        F("amount", "Denoise Amount (%)", 80, 0, 150),
        E("profileMode", "Noise Profile",
          ["Auto", "Low ISO", "High ISO", "Film Grain", "Webcam / Stream",
           "Underwater"], 0),
        F("noiseLevel", "Noise Level (%)", 45, 0, 100),
        F("radius", "Spatial Radius (px)", 7, 0, 40),
        F("lumaAmount", "Luminance Noise Reduction (%)", 75, 0, 150),
        F("chromaAmount", "Chroma Noise Reduction (%)", 90, 0, 150),
        F("chromaRadius", "Chroma Radius (px)", 12, 0, 60),
        F("detailPreserve", "Detail Preservation (%)", 55, 0, 100),
        F("edgeProtect", "Edge Protection (%)", 70, 0, 100),
        F("threshold", "Noise Threshold (%)", 30, 0, 100),
        F("falloff", "Range Falloff", 2.0, 0.3, 6),
        F("shadowDenoise", "Shadow Denoise (%)", 85, 0, 150),
        F("midtoneDenoise", "Midtone Denoise (%)", 70, 0, 150),
        F("highlightDenoise", "Highlight Denoise (%)", 45, 0, 150),
        F("redNoise", "Red Channel Noise (%)", 60, 0, 150),
        F("greenNoise", "Green Channel Noise (%)", 45, 0, 150),
        F("blueNoise", "Blue Channel Noise (%)", 80, 0, 150),
        F("noiseScale", "Noise Grain Size (px)", 1.6, 0.5, 10),
        F("temporalAmount", "Temporal Reduction (%)", 55, 0, 100),
        F("temporalMotionProtect", "Motion Protection (%)", 65, 0, 100),
        F("ghostReduce", "Ghost Reduction (%)", 50, 0, 100),
        F("flickerReduce", "Flicker Reduction (%)", 40, 0, 100),
        F("sharpenAmount", "Sharpening (%)", 30, 0, 200),
        F("sharpenRadius", "Sharpen Radius (px)", 2.2, 0.4, 12),
        F("detailBoost", "Fine Detail Boost (%)", 20, 0, 150),
        F("softness", "Softness (%)", 15, 0, 100),
        F("contrastProtect", "Contrast Protection (%)", 50, 0, 100),
        F("skinProtect", "Skin Tone Protection (%)", 45, 0, 100),
        F("adaptiveAmount", "Adaptive Amount (%)", 60, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View",
          ["Result", "Noise Map", "Detail Only", "Before / After Split"], 0),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        B("splitVertical", "Vertical Split", True),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Gentle Cleanup", amount=45, radius=4, temporalAmount=35,
               detailPreserve=75, sharpenAmount=18),
        preset("High ISO Rescue", profileMode=2, amount=125, radius=13,
               noiseLevel=80, chromaAmount=135, temporalAmount=75,
               detailPreserve=35),
        preset("Webcam Stream", profileMode=4, amount=95, radius=9,
               flickerReduce=80, temporalAmount=80, sharpenAmount=45),
        preset("Film Grain Tame", profileMode=3, amount=60, radius=5,
               noiseScale=2.6, detailPreserve=65, grainAmount=18),
        preset("Chroma Only", lumaAmount=8, chromaAmount=145,
               chromaRadius=26, amount=100),
        preset("Shadow Lift Clean", shadowDenoise=145, highlightDenoise=15,
               amount=105, radius=10, gradeBrightness=112),
        preset("Portrait Skin Safe", skinProtect=90, detailPreserve=70,
               amount=70, radius=6, sharpenAmount=22),
        preset("Temporal Max", temporalAmount=95, ghostReduce=80,
               temporalMotionProtect=85, amount=90),
        preset("Detail Boost Finish", amount=75, sharpenAmount=95,
               detailBoost=85, detailPreserve=80),
        preset("Noise Map Check", viewMode=1, amount=100, radius=9),
        preset("Detail Only Check", viewMode=2, detailBoost=60),
        preset("Before After Split", viewMode=3, splitPosition=50,
               amount=110, radius=11),
        preset("Underwater Haze Clean", profileMode=5, amount=100,
               blueNoise=120, chromaAmount=120, gradeTemperature=-18,
               gradeContrast=112),
    ],
    [(1.0, r"""
float nv_profile_sigma() {
    int m = int(floor(profileMode + 0.5));
    float base = noiseLevel * 0.01;
    if (m == 1) return base * 0.45;
    if (m == 2) return base * 1.7;
    if (m == 3) return base * 0.9;
    if (m == 4) return base * 1.35;
    if (m == 5) return base * 1.15;
    return base;
}
vec4 aurea_main(vec2 uv) {
    vec4 center = fx_src(uv);
    vec4 cStraight = fx_straight(center);
    float amt = amount * 0.01;
    float sigma = max(nv_profile_sigma(), 0.004)
                * (0.35 + threshold * 0.01);
    float lum = fx_luma(cStraight.rgb);
    float zone = lum < 0.33 ? shadowDenoise
               : (lum > 0.66 ? highlightDenoise : midtoneDenoise);
    float zoneK = zone * 0.01;
    // Skin-tone protection: warm hue window reduces strength.
    vec3 hsv = fx_rgb2hsv(fx_srgb(cStraight.rgb));
    float skin = smoothstep(0.14, 0.03, abs(hsv.x - 0.07))
               * smoothstep(0.12, 0.35, hsv.y)
               * smoothstep(0.25, 0.6, hsv.z);
    float protect = 1.0 - skin * skinProtect * 0.006;
    float strength = clamp(amt * zoneK * protect, 0.0, 1.6);
    int taps = ob_taps(quality);
    float rad = max(radius, 0.0) * (0.6 + noiseScale * 0.25);
    vec4 acc = vec4(0.0); float wsum = 0.0;
    vec3 chromaAcc = vec3(0.0); float cwsum = 0.0;
    vec3 chanSigma = sigma * vec3(redNoise, greenNoise, blueNoise) * 0.02;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float tt = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + float(seed) * 0.01;
        vec2 off = vec2(cos(ang), sin(ang)) * rad * sqrt(tt);
        vec4 s = fx_src(uv + fx_uv(off));
        vec4 ss = fx_straight(s);
        float spatial = exp(-tt * falloff * 1.6);
        vec3 diff = (ss.rgb - cStraight.rgb) / max(chanSigma, vec3(0.002));
        float rangeW = exp(-dot(diff, diff) * (0.4 + edgeProtect * 0.012));
        float w = spatial * mix(1.0, rangeW,
                                clamp(edgeProtect * 0.01, 0.0, 1.0));
        acc += s * w; wsum += w;
        // Wider chroma gather reuses taps at chroma radius.
        vec2 coff = vec2(cos(ang), sin(ang)) * max(chromaRadius, rad) * sqrt(tt);
        vec4 cs = fx_straight(fx_src(uv + fx_uv(coff)));
        float cw = spatial * rangeW;
        chromaAcc += (cs.rgb - vec3(fx_luma(cs.rgb))) * cw;
        cwsum += cw;
    }
    vec4 denoised = acc / max(wsum, 1e-5);
    vec4 dStraight = fx_straight(denoised);
    // Recombine: denoised luma + cleaned chroma.
    float dLum = fx_luma(dStraight.rgb);
    vec3 cleanChroma = chromaAcc / max(cwsum, 1e-5);
    vec3 chromaMix = mix(dStraight.rgb - vec3(dLum), cleanChroma,
                         clamp(chromaAmount * 0.01 * amt, 0.0, 1.0));
    vec3 lumaMix = mix(cStraight.rgb,
                       vec3(dLum) + (dStraight.rgb - vec3(dLum)),
                       clamp(lumaAmount * 0.01, 0.0, 1.0));
    vec3 rgb = vec3(fx_luma(lumaMix)) + chromaMix;
    // Adaptive: keep more original where local contrast is high.
    float localContrast = clamp(abs(lum - dLum) * 6.0, 0.0, 1.0);
    float adapt = 1.0 - localContrast * adaptiveAmount * 0.007
                        * contrastProtect * 0.01;
    rgb = mix(cStraight.rgb, rgb, clamp(strength * adapt, 0.0, 1.0));
    if (softness > 0.5) {
        vec4 soft = fx_blur_src(uv, 3.0 + softness * 0.08, 16);
        rgb = mix(rgb, fx_straight(soft).rgb, softness * 0.004);
    }
    float alpha = mix(center.a, denoised.a, clamp(strength, 0.0, 1.0));
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 denoised = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    vec4 dS = fx_straight(denoised);
    vec4 sS = fx_straight(src);
    // Temporal: blend previous result where motion is low.
    vec4 hist = textureLod(aurea_history, uv, 0.0);
    vec4 hS = fx_straight(hist);
    float motion = clamp(length(sS.rgb - hS.rgb) * 3.0, 0.0, 1.0);
    float tempK = (temporalAmount * 0.01)
                * (1.0 - motion * temporalMotionProtect * 0.01)
                * (1.0 - ghostReduce * 0.004 * motion);
    vec3 rgb = mix(dS.rgb, hS.rgb, clamp(tempK * 0.75, 0.0, 0.9));
    // Flicker: pull toward history average luminance.
    float flick = (fx_luma(hS.rgb) - fx_luma(rgb)) * flickerReduce * 0.005;
    rgb += vec3(flick);
    // Detail preservation + sharpening.
    vec4 blurSmall = fx_blur_src(uv, max(sharpenRadius, 0.4), 16);
    vec3 detail = sS.rgb - fx_straight(blurSmall).rgb;
    rgb += detail * (detailPreserve * 0.006 + detailBoost * 0.008);
    rgb += (dS.rgb - fx_straight(fx_blur_tex(fxa, uv,
            max(sharpenRadius, 0.4), 16)).rgb) * (sharpenAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        vec3 noise = abs(sS.rgb - dS.rgb) * 5.0;
        return fx_out(vec4(noise, 1.0));
    }
    if (view == 2) {
        return fx_out(vec4(detail * 2.5 + vec3(0.18), 1.0));
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)),
                          clamp(mix(src.a, denoised.a, 0.8), 0.0, 1.0)));
    if (view == 3) {
        float coord = splitVertical > 0.5 ? uv.x : uv.y;
        float side = step(splitPosition * 0.01, coord);
        col = mix(src, col, side);
        float line = 1.0 - smoothstep(0.0, 0.0025,
                                      abs(coord - splitPosition * 0.01));
        col.rgb += vec3(line * 0.6);
    }
    col = mix(src, col, clamp(opacityAmount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=96, uses=["history"],
))

# ==========================================================================
# 4. Newton — 2D physics-look bodies (analytic, no true simulation)
# ==========================================================================
PLUGINS.append(plug(
    "newton", "Newton", "motion-boutique", "Motion Boutique",
    "Motion Boutique Physics",
    "2D physics-look bodies with gravity, bounce, friction, spin and "
    "trails, computed analytically in the shader. Approximation only: "
    "no true rigid-body simulation or body-to-body collision.",
    [
        I("bodyCount", "Body Count", 18, 1, 40),
        E("bodyShape", "Body Shape",
          ["Circles", "Boxes", "Mixed", "Layer Sprites"], 2),
        F("bodySize", "Body Size (px)", 46, 4, 300),
        F("sizeRandom", "Size Randomness (%)", 55, 0, 100),
        P("emitterPoint", "Emitter Point", [0.5, 0.18]),
        F("emitterWidth", "Emitter Width (px)", 420, 0, 1600),
        F("gravity", "Gravity (px/s^2)", 900, 0, 4000),
        A("gravityAngle", "Gravity Direction", 180),
        F("initialVelocity", "Initial Velocity (px/s)", 160, 0, 1600),
        A("velocityAngle", "Velocity Direction", 0),
        F("velocityRandom", "Velocity Randomness (%)", 60, 0, 100),
        F("bounce", "Bounciness (%)", 62, 0, 100),
        F("friction", "Floor Friction (%)", 35, 0, 100),
        F("floorY", "Floor Position (%)", 88, 10, 110),
        B("wallBounce", "Bounce Off Walls", True),
        F("airDrag", "Air Drag (%)", 12, 0, 100),
        F("spinAmount", "Spin (deg/s)", 140, -1080, 1080),
        F("spinRandom", "Spin Randomness (%)", 70, 0, 100),
        F("lifeTime", "Life Time (s)", 5, 0.5, 30),
        B("loopTime", "Loop Time", True),
        F("timeScale", "Time Scale (%)", 100, 0, 400),
        F("timeOffset", "Time Offset (s)", 0, -60, 60),
        F("turbulence", "Turbulence (px)", 26, 0, 300),
        F("turbulenceScale", "Turbulence Scale", 1.0, 0.1, 6),
        F("windX", "Wind X (px/s)", 0, -800, 800),
        F("windY", "Wind Y (px/s)", 0, -800, 800),
        P("attractorPoint", "Attractor Point", [0.5, 0.5]),
        F("attractorStrength", "Attractor Strength (%)", 0, -200, 200),
        E("colorMode", "Body Colour",
          ["Palette", "Source Colour", "Age Gradient", "Rainbow"], 0),
        C("bodyColor", "Body Colour A", "#FFB03A"),
        C("bodyColor2", "Body Colour B", "#3AC6FF"),
        F("bodyOpacity", "Body Opacity (%)", 95, 0, 100),
        F("edgeSoftness", "Edge Softness (px)", 2.5, 0.2, 30),
        F("trailAmount", "Motion Trail (%)", 45, 0, 100),
        F("trailLength", "Trail Length (s)", 0.16, 0, 1.5),
        F("shadowAmount", "Floor Shadow (%)", 45, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 14, -200, 200),
        F("shadowOffsetY", "Shadow Offset Y (px)", 10, -200, 200),
        F("backgroundMix", "Background Mix (%)", 100, 0, 100),
        F("massRandom", "Mass Randomness (%)", 40, 0, 100),
        F("restitutionRandom", "Bounce Randomness (%)", 35, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Bouncing Balls", bodyShape=0, bodyCount=24, bounce=82,
               gravity=1100, bodySize=38),
        preset("Falling Crates", bodyShape=1, bodyCount=16, bounce=28,
               friction=70, spinAmount=60, bodySize=64),
        preset("Confetti Burst", bodyShape=2, bodyCount=40, bodySize=22,
               initialVelocity=650, velocityAngle=0, gravity=520,
               colorMode=3, trailAmount=25),
        preset("Zero Gravity Drift", gravity=40, initialVelocity=90,
               turbulence=70, bounce=95, timeScale=60),
        preset("Heavy Rain Bodies", emitterPoint=[0.5, 0.02],
               emitterWidth=1400, gravity=1900, bounce=18, bodyCount=36,
               bodySize=26, trailAmount=80),
        preset("Sprite Rain", bodyShape=3, bodyCount=20, bodySize=72,
               bounce=55, backgroundMix=35),
        preset("Attractor Orbit", attractorStrength=130, gravity=120,
               initialVelocity=420, velocityAngle=90, bodyCount=26),
        preset("Repulsor Blast", attractorStrength=-160, gravity=300,
               bodyCount=32, initialVelocity=240),
        preset("Slow Motion Physics", timeScale=28, trailLength=0.5,
               trailAmount=75, bodyCount=22),
        preset("Windy Day", windX=340, windY=-60, turbulence=90,
               gravity=760, spinAmount=320),
        preset("Neon Bodies", bodyColor="#00F5FF", bodyColor2="#FF2BD6",
               bloomAmount=90, bloomThreshold=25, backgroundMix=55,
               gradeSaturation=135),
        preset("Mono Studio", colorMode=1, backgroundMix=80,
               gradeSaturation=35, shadowAmount=70, vignetteAmount=30),
        preset("Pile Up Illusion", floorY=82, bounce=12, friction=88,
               bodyCount=38, bodySize=54, gravity=1250, lifeTime=8),
    ],
    [(1.0, r"""
vec2 nw_body_pos(float q_id, float q_age, out vec2 q_vel) {
    vec2 h1 = fx_hash2(vec2(q_id * 1.37, float(seed) * 0.61));
    vec2 h2 = fx_hash2(vec2(q_id * 2.91 + 7.0, float(seed) * 1.13));
    vec2 emit = fx_px(emitterPoint);
    emit.x += (h1.x - 0.5) * emitterWidth;
    emit.y += (h1.y - 0.5) * emitterWidth * 0.12;
    float mass = 1.0 + (h2.x - 0.5) * massRandom * 0.01;
    vec2 vel = fx_dir(velocityAngle) * initialVelocity
             * (1.0 + (h2.y - 0.5) * velocityRandom * 0.02);
    vec2 grav = fx_dir(gravityAngle) * gravity / max(mass, 0.2);
    float dragK = exp(-airDrag * 0.01 * q_age * 0.9);
    vec2 pos = emit + vel * q_age * dragK
             + 0.5 * grav * q_age * q_age * (0.55 + 0.45 * dragK)
             + vec2(windX, windY) * q_age * 0.6;
    // Attractor / repulsor pull (analytic ease toward the point).
    vec2 att = fx_px(attractorPoint);
    float pull = attractorStrength * 0.01;
    pos = mix(pos, att, clamp(pull * 0.22 * sin(q_age * 1.4 + h1.x * 6.28),
                              -0.6, 0.6));
    // Turbulence wander.
    pos += (vec2(fx_fbm(vec2(q_id * 3.1, q_age * 0.7) * turbulenceScale, 3),
                 fx_fbm(vec2(q_id * 5.7 + 9.0, q_age * 0.6)
                        * turbulenceScale, 3)) - 0.5)
         * turbulence * 2.0;
    q_vel = vel + grav * q_age;
    // Floor / wall reflection with bounce energy loss faked by squash
    // of the reflected coordinate toward the floor line.
    float floorPx = aurea.region.w * floorY * 0.01;
    float rest = clamp(bounce * 0.01
                 * (1.0 + (h1.y - 0.5) * restitutionRandom * 0.01), 0.0, 1.0);
    if (pos.y > floorPx) {
        float over = pos.y - floorPx;
        pos.y = floorPx - over * rest;
        pos.x = mix(pos.x, emit.x, friction * 0.002
                    * clamp(over / 220.0, 0.0, 1.0));
        q_vel.y = -abs(q_vel.y) * rest;
    }
    if (wallBounce > 0.5) {
        pos.x = ob_reflect(pos.x, 0.0, aurea.region.z);
        pos.y = max(pos.y, -aurea.region.w * 0.25);
    }
    return pos;
}
float nw_sdf(vec2 q_local, float q_size, float q_shape) {
    int s = int(floor(q_shape + 0.5));
    if (s == 1 || s == 3) {
        vec2 d = abs(q_local) - vec2(q_size * 0.72);
        return length(max(d, vec2(0.0))) + min(max(d.x, d.y), 0.0);
    }
    return length(q_local) - q_size * 0.72;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    float now = aurea.time.x * timeScale * 0.01 + timeOffset;
    vec4 acc = vec4(0.0);
    float shadowAcc = 0.0;
    int count = int(clamp(float(bodyCount), 1.0, 40.0));
    int shapeMode = int(floor(bodyShape + 0.5));
    for (int i = 0; i < 40; ++i) {
        if (i >= count) break;
        float id = float(i) + 1.0;
        vec2 h = fx_hash2(vec2(id * 4.3, float(seed) * 0.97));
        float ageRaw = now + h.x * lifeTime;
        float age = loopTime > 0.5 ? mod(ageRaw, lifeTime)
                                   : clamp(ageRaw, 0.0, lifeTime);
        float lifeK = smoothstep(0.0, 0.12, age / lifeTime)
                    * (1.0 - smoothstep(0.88, 1.0, age / lifeTime));
        float size = bodySize * (1.0 + (h.y - 0.5) * sizeRandom * 0.02);
        float shape = float(shapeMode);
        if (shapeMode == 2) shape = h.x > 0.5 ? 1.0 : 0.0;
        float spin = (spinAmount * 0.0174533)
                   * (1.0 + (h.y - 0.5) * spinRandom * 0.02);
        // Trail ghosts first (3 analytic echoes).
        for (int g = 3; g >= 0; --g) {
            float gAge = max(age - float(g) * trailLength * 0.34, 0.0);
            vec2 vel;
            vec2 center = nw_body_pos(id, gAge, vel);
            vec2 local = fx_rot(px - center, -(spin * gAge + h.x * 6.28));
            float d = nw_sdf(local, size, shape);
            float cover = 1.0 - smoothstep(-edgeSoftness, edgeSoftness, d);
            if (cover <= 0.001) continue;
            float ghostK = g == 0 ? 1.0
                         : (trailAmount * 0.01) * (1.0 - float(g) * 0.26);
            vec3 rgb;
            int cm = int(floor(colorMode + 0.5));
            if (cm == 3) {
                rgb = fx_hsv2rgb(vec3(fract(h.x + age * 0.05), 0.85, 1.0));
            } else if (cm == 2) {
                rgb = mix(bodyColor.rgb, bodyColor2.rgb, age / lifeTime);
            } else if (cm == 1 || shapeMode == 3) {
                vec2 sUv = fx_uv(center)
                         + fx_uv(local) * (shapeMode == 3 ? 1.0 : 0.0);
                rgb = fx_straight(fx_src(clamp(sUv, vec2(0.0), vec2(1.0)))).rgb;
                if (shapeMode != 3) rgb = mix(rgb, bodyColor.rgb, 0.25);
            } else {
                rgb = mix(bodyColor.rgb, bodyColor2.rgb, h.y);
            }
            float a = cover * lifeK * ghostK * bodyOpacity * 0.01;
            vec4 body = vec4(rgb * a, a);
            acc = body + acc * (1.0 - a);
            if (g == 0 && shadowAmount > 0.5) {
                vec2 sLocal = px - center
                            - vec2(shadowOffsetX, shadowOffsetY);
                float sd = length(sLocal * vec2(1.0, 2.6)) - size * 0.9;
                shadowAcc = max(shadowAcc,
                    (1.0 - smoothstep(0.0, size * 0.8, sd)) * lifeK);
            }
        }
    }
    vec4 bg = src * (backgroundMix * 0.01);
    bg.rgb *= 1.0 - shadowAcc * shadowAmount * 0.01 * 0.75;
    vec4 col = acc + bg * (1.0 - acc.a);
    col = mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 bodies = textureLod(fxa, uv, 0.0);
    vec4 glowSrc = fx_bright(bodies, 0.32, 0.45);
    vec4 glow = fx_blur_tex(fxa, uv, 38.0, 24);
    glow = fx_bright(glow, 0.18, 0.5);
    vec4 col = bodies + glow * 0.5 + glowSrc * 0.18;
    col.a = clamp(max(bodies.a, glow.a * 0.6), 0.0, 1.0);
    return col;
}
""")],
    margin=384,
))

# ==========================================================================
# 5. PathBlurFX — blur along a bezier path
# ==========================================================================
PLUGINS.append(plug(
    "pathblurfx", "PathBlurFX", "pathblurfx", "PathBlurFX",
    "PathBlurFX Blur",
    "Motion blur that follows a four-point bezier path: tangent, inward "
    "or custom direction, distance falloff, taper, chromatic fringing "
    "and a path overlay for setup.",
    [
        P("pathPoint1", "Path Point 1 (Start)", [0.12, 0.78]),
        P("pathPoint2", "Path Point 2 (Control)", [0.35, 0.18]),
        P("pathPoint3", "Path Point 3 (Control)", [0.68, 0.88]),
        P("pathPoint4", "Path Point 4 (End)", [0.9, 0.3]),
        F("blurLength", "Blur Length (px)", 130, 0, 900),
        F("blurAmount", "Blur Amount (%)", 85, 0, 150),
        E("directionMode", "Blur Direction",
          ["Along Path Tangent", "Toward Path", "Away From Path",
           "Custom Angle"], 0),
        A("customAngle", "Custom Angle", 90),
        B("reverseDirection", "Reverse Direction"),
        F("pathInfluence", "Path Influence Radius (px)", 340, 10, 1600),
        F("falloff", "Distance Falloff", 1.8, 0.2, 6),
        F("centerWeight", "Centre Weight (%)", 55, 0, 100),
        F("taperStart", "Taper at Path Start (%)", 35, 0, 100),
        F("taperEnd", "Taper at Path End (%)", 35, 0, 100),
        F("speedMapAmount", "Speed Map From Luma (%)", 0, 0, 100),
        F("lumaInfluence", "Luma Influence (%)", 0, -100, 100),
        F("alphaInfluence", "Alpha Influence (%)", 30, 0, 100),
        F("chromaticAmount", "Chromatic Fringe (px)", 5, 0, 60),
        F("highlightBoost", "Highlight Boost (%)", 35, 0, 200),
        F("blurGamma", "Blur Gamma", 1.25, 0.4, 3),
        F("jitterAmount", "Sample Jitter (px)", 2.5, 0, 30),
        F("noiseAmount", "Blur Noise (%)", 12, 0, 100),
        F("sharpenAmount", "Post Sharpen (%)", 18, 0, 150),
        F("edgeProtect", "Edge Protection (%)", 40, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Path Overlay", "Blur Map"], 0),
        C("pathColor", "Path Colour", "#FFD23A"),
        F("pathWidth", "Path Width (px)", 2.4, 0.4, 16),
        B("animatePath", "Animate Path Flow"),
        F("animateSpeed", "Flow Speed (cycles/s)", 0.4, 0, 5),
        F("pathOffset", "Path Phase Offset (%)", 0, 0, 100),
        F("glowAmount", "Path Glow (%)", 20, 0, 200),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Swoosh Trail", blurLength=320, blurAmount=110,
               taperStart=80, taperEnd=10, highlightBoost=70),
        preset("Gentle Flow", blurLength=60, blurAmount=55,
               pathInfluence=600, falloff=2.6),
        preset("Toward Path Suck", directionMode=1, blurLength=210,
               blurAmount=100),
        preset("Away Burst", directionMode=2, blurLength=240,
               chromaticAmount=14),
        preset("Custom Angle Smear", directionMode=3, customAngle=35,
               blurLength=280, pathInfluence=1200),
        preset("Path Setup Overlay", viewMode=1, pathWidth=3.5),
        preset("Blur Map Check", viewMode=2, blurLength=200),
        preset("Animated Flow", animatePath=True, animateSpeed=1.1,
               blurLength=180, glowAmount=55),
        preset("Neon Path Glow", glowAmount=130, chromaticAmount=18,
               bloomAmount=70, bloomThreshold=35, gradeSaturation=130),
        preset("Luma Speed Map", speedMapAmount=85, lumaInfluence=70,
               blurLength=260),
        preset("Tight Ribbon", pathInfluence=130, falloff=3.2,
               blurLength=170, edgeProtect=75),
        preset("Full Frame Wash", pathInfluence=1500, falloff=0.7,
               blurLength=150, blurAmount=70, centerWeight=15),
        preset("Reverse Trail", reverseDirection=True, blurLength=300,
               taperStart=5, taperEnd=85),
    ],
    [(1.0, r"""
vec2 pb_bezier(float q_t) {
    float u = 1.0 - q_t;
    return u * u * u * pathPoint1 + 3.0 * u * u * q_t * pathPoint2
         + 3.0 * u * q_t * q_t * pathPoint3 + q_t * q_t * q_t * pathPoint4;
}
vec2 pb_tangent(float q_t) {
    float u = 1.0 - q_t;
    vec2 d = 3.0 * u * u * (pathPoint2 - pathPoint1)
           + 6.0 * u * q_t * (pathPoint3 - pathPoint2)
           + 3.0 * q_t * q_t * (pathPoint4 - pathPoint3);
    return normalize(d + vec2(1e-6));
}
vec4 aurea_main(vec2 uv) {
    // Closest point on the bezier (24 samples).
    float bestD = 1e9; float bestT = 0.0; vec2 bestP = pathPoint1;
    for (int i = 0; i <= 24; ++i) {
        float t = float(i) / 24.0;
        vec2 p = pb_bezier(t);
        float d = length(fx_px(uv - p));
        if (d < bestD) { bestD = d; bestT = t; bestP = p; }
    }
    float phase = pathOffset * 0.01;
    if (animatePath > 0.5) phase += aurea.time.x * animateSpeed;
    float flowT = fract(bestT + phase);
    vec2 tangent = pb_tangent(bestT);
    int dm = int(floor(directionMode + 0.5));
    vec2 dir;
    if (dm == 1) dir = normalize(bestP - uv + vec2(1e-6));
    else if (dm == 2) dir = normalize(uv - bestP + vec2(1e-6));
    else if (dm == 3) dir = fx_dir(customAngle);
    else dir = tangent;
    if (reverseDirection > 0.5) dir = -dir;
    // Strength: distance falloff, taper, luma/alpha influence.
    float distK = exp(-pow(bestD / max(pathInfluence, 1.0), falloff) * 1.8);
    float taper = mix(1.0 - taperStart * 0.01, 1.0,
                      smoothstep(0.0, 0.35, flowT))
                * mix(1.0, 1.0 - taperEnd * 0.01,
                      smoothstep(0.65, 1.0, flowT));
    vec4 src = fx_src(uv);
    vec4 srcS = fx_straight(src);
    float lum = fx_luma(srcS.rgb);
    float speedK = 1.0 + speedMapAmount * 0.01 * (lum - 0.5) * 1.6
                 + lumaInfluence * 0.01 * (lum - 0.5);
    float alphaK = mix(1.0, src.a, alphaInfluence * 0.01);
    float len = blurLength * (blurAmount * 0.01) * distK * taper
              * max(speedK, 0.05) * alphaK;
    int taps = ob_taps(quality);
    vec4 acc = vec4(0.0); float wsum = 0.0;
    float gamma = max(blurGamma, 0.1);
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float tt = taps > 1 ? float(i) / float(taps - 1) : 0.5;
        float off = (tt - 0.5) * len;
        float w = exp(-pow(abs(tt - 0.5) * 2.0, 2.0)
                      * (2.2 - centerWeight * 0.014));
        vec2 jit = (fx_hash2(vec2(float(i), float(seed))) - 0.5)
                 * jitterAmount;
        vec2 sUv = uv + fx_uv(dir * off + jit);
        vec4 s = fx_src(sUv);
        if (chromaticAmount > 0.1) {
            vec2 cOff = fx_uv(dir * chromaticAmount * (tt - 0.5) * 2.0);
            vec4 sr = fx_src(sUv + cOff);
            vec4 sb = fx_src(sUv - cOff);
            s = vec4(sr.r, s.g, sb.b, s.a);
        }
        float hi = 1.0 + highlightBoost * 0.01
                 * smoothstep(0.55, 1.0, fx_luma(s.rgb));
        vec3 rgb = pow(max(s.rgb, vec3(0.0)), vec3(gamma)) * hi;
        acc += vec4(rgb, pow(max(s.a, 0.0), gamma)) * w;
        wsum += w;
    }
    vec4 blurred = acc / max(wsum, 1e-5);
    blurred.rgb = pow(max(blurred.rgb, vec3(0.0)), vec3(1.0 / gamma));
    blurred.a = pow(clamp(blurred.a, 0.0, 1.0), 1.0 / gamma);
    // Edge protection: keep sharp where alpha edge is strong.
    float edge = clamp(abs(src.a - blurred.a) * 2.5, 0.0, 1.0);
    vec4 col = mix(blurred, src, edge * edgeProtect * 0.01);
    if (noiseAmount > 0.5) {
        vec4 st = fx_straight(col);
        float n = fx_hash(fx_px(uv) + vec2(float(seed),
                          floor(aurea.time.x * 24.0) * 3.1));
        st.rgb += (n - 0.5) * noiseAmount * 0.01 * 0.3
                * clamp(len / 160.0, 0.0, 1.0);
        col = fx_out(st);
    }
    // Stash blur length in a spare way for pass 2: alpha is untouched;
    // pass 2 recomputes the path distance itself.
    return col;
}
"""),
     (1.0, r"""
vec2 pb_bezier2(float q_t) {
    float u = 1.0 - q_t;
    return u * u * u * pathPoint1 + 3.0 * u * u * q_t * pathPoint2
         + 3.0 * u * q_t * q_t * pathPoint3 + q_t * q_t * q_t * pathPoint4;
}
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    if (sharpenAmount > 0.5) {
        vec4 soft = fx_blur_tex(fxa, uv, 2.4, 16);
        col.rgb += (col.rgb - soft.rgb) * sharpenAmount * 0.01;
    }
    float bestD = 1e9;
    for (int i = 0; i <= 32; ++i) {
        float t = float(i) / 32.0;
        bestD = min(bestD, length(fx_px(uv - pb_bezier2(t))));
    }
    int view = int(floor(viewMode + 0.5));
    if (view == 2) {
        float k = exp(-pow(bestD / max(pathInfluence, 1.0), falloff) * 1.8);
        return fx_out(vec4(vec3(k) * pathColor.rgb * 1.6, 1.0));
    }
    if (glowAmount > 0.5) {
        float glow = exp(-bestD / max(pathWidth * 9.0, 1.0))
                   * glowAmount * 0.01;
        col.rgb += pathColor.rgb * glow * 0.35;
        col.a = max(col.a, clamp(glow, 0.0, 1.0));
    }
    if (view == 1) {
        float line = 1.0 - smoothstep(pathWidth * 0.5, pathWidth, bestD);
        vec4 top = fx_out(vec4(pathColor.rgb, line));
        col = fx_composite(top, col, 0.0);
        // Control point markers.
        vec2 pts[4];
        pts[0] = pathPoint1; pts[1] = pathPoint2;
        pts[2] = pathPoint3; pts[3] = pathPoint4;
        for (int i = 0; i < 4; ++i) {
            float d = length(fx_px(uv - pts[i]));
            float m = 1.0 - smoothstep(6.0, 8.0, d);
            col = fx_composite(fx_out(vec4(vec3(1.0), m * 0.9)), col, 0.0);
        }
    }
    col = mix(src, col, clamp(opacityAmount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=384,
))

# ==========================================================================
# 6. PixDither — pixel + ordered dither
# ==========================================================================
PLUGINS.append(plug(
    "pixdither", "PixDither", "pixdither", "PixDither",
    "PixDither Stylize",
    "Pixelation with ordered Bayer, halftone, checker and noise dither, "
    "retro palettes, custom four-colour mapping, cell shapes, gaps and "
    "edge outlines.",
    [
        F("pixelSize", "Pixel Size (px)", 9, 1, 120),
        F("pixelAspect", "Pixel Aspect (%)", 100, 20, 400),
        E("ditherMode", "Dither Pattern",
          ["Bayer 2x2", "Bayer 4x4", "Bayer 8x8", "Blue Noise",
           "Halftone Dots", "Checker", "Crosshatch", "None"], 2),
        F("ditherStrength", "Dither Strength (%)", 80, 0, 200),
        F("ditherScale", "Dither Scale (%)", 100, 10, 400),
        E("paletteMode", "Palette",
          ["Original Colours", "Mono", "Duo Tone", "Game Boy", "CGA",
           "Sepia", "Custom 4 Colours", "Neon"], 0),
        C("color1", "Palette Colour 1 (Dark)", "#101018"),
        C("color2", "Palette Colour 2", "#3A5F8A"),
        C("color3", "Palette Colour 3", "#E8B34A"),
        C("color4", "Palette Colour 4 (Light)", "#F4EFE2"),
        I("levels", "Colour Levels", 6, 2, 32),
        F("threshold", "Threshold (%)", 50, 0, 100),
        F("contrastPre", "Pre Contrast (%)", 112, 0, 300),
        F("brightnessPre", "Pre Brightness (%)", 100, 0, 300),
        F("gammaPre", "Pre Gamma", 1.0, 0.2, 3),
        F("saturationPre", "Pre Saturation (%)", 108, 0, 300),
        A("hueRotate", "Hue Rotate"),
        A("halftoneAngle", "Halftone Angle", 25),
        F("dotGain", "Dot Gain (%)", 55, 0, 150),
        E("channelMode", "Channel Mode",
          ["Luminance", "RGB Separate", "Warm / Cool Split"], 1),
        E("pixelShape", "Pixel Shape",
          ["Square", "Circle", "Diamond", "Rounded"], 0),
        F("gapAmount", "Gap Between Pixels (%)", 8, 0, 90),
        C("gapColor", "Gap Colour", "#0A0A10"),
        F("edgeAmount", "Edge Outline (%)", 25, 0, 100),
        C("edgeColor", "Edge Colour", "#101018"),
        F("edgeThreshold", "Edge Threshold (%)", 32, 0, 100),
        F("alphaThreshold", "Alpha Threshold (%)", 12, 0, 100),
        B("invertImage", "Invert"),
        F("noiseAmount", "Dither Noise (%)", 14, 0, 100),
        F("offsetX", "Grid Offset X (px)", 0, -200, 200),
        F("offsetY", "Grid Offset Y (px)", 0, -200, 200),
        B("animateDither", "Animate Dither"),
        F("animateSpeed", "Animation Speed (Hz)", 6, 0, 30),
        F("scanlineAmount", "Scanlines (%)", 0, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Game Boy Screen", paletteMode=3, pixelSize=11,
               ditherMode=1, scanlineAmount=18, channelMode=0),
        preset("CGA Retro", paletteMode=4, pixelSize=8, ditherMode=2,
               channelMode=0),
        preset("Mono Print", paletteMode=1, channelMode=0, levels=2,
               ditherMode=2, contrastPre=130),
        preset("Halftone Poster", ditherMode=4, pixelSize=14,
               paletteMode=2, dotGain=85, channelMode=0),
        preset("Neon Arcade", paletteMode=7, pixelSize=7,
               saturationPre=160, bloomAmount=45, bloomThreshold=40),
        preset("Custom Sunset", paletteMode=6, color1="#1B1035",
               color2="#8A2B5A", color3="#FF7A3A", color4="#FFE8B0",
               channelMode=0, pixelSize=10),
        preset("Fine Dither Photo", pixelSize=3, ditherMode=3,
               levels=12, ditherStrength=55),
        preset("Chunky Pixels", pixelSize=26, gapAmount=22,
               pixelShape=3, ditherMode=7, levels=8),
        preset("Dot Matrix", pixelShape=1, gapAmount=38, pixelSize=13,
               ditherMode=4, channelMode=0),
        preset("Crosshatch Ink", ditherMode=6, paletteMode=1,
               channelMode=0, edgeAmount=70, pixelSize=6),
        preset("Animated Static", animateDither=True, animateSpeed=12,
               noiseAmount=55, ditherMode=3),
        preset("Inverted Blueprint", invertImage=True, paletteMode=6,
               color1="#EAF2FF", color2="#7FA8D8", color3="#2B5A9A",
               color4="#0A1E3A", channelMode=0),
        preset("Sepia Newspaper", paletteMode=5, channelMode=0,
               pixelSize=7, ditherMode=1, grainAmount=22,
               vignetteAmount=28),
    ],
    [(1.0, r"""
vec3 pd_palette(float q_t) {
    int m = int(floor(paletteMode + 0.5));
    vec3 c1 = color1.rgb; vec3 c2 = color2.rgb;
    vec3 c3 = color3.rgb; vec3 c4 = color4.rgb;
    if (m == 1) { c1 = vec3(0.004); c2 = vec3(0.05);
                  c3 = vec3(0.32); c4 = vec3(0.92); }
    else if (m == 2) { c1 = fx_lin(vec3(0.05, 0.04, 0.16));
                       c2 = fx_lin(vec3(0.16, 0.22, 0.45));
                       c3 = fx_lin(vec3(0.85, 0.45, 0.28));
                       c4 = fx_lin(vec3(0.98, 0.9, 0.72)); }
    else if (m == 3) { c1 = fx_lin(vec3(0.06, 0.13, 0.06));
                       c2 = fx_lin(vec3(0.19, 0.38, 0.19));
                       c3 = fx_lin(vec3(0.55, 0.67, 0.06));
                       c4 = fx_lin(vec3(0.61, 0.74, 0.06)); }
    else if (m == 4) { c1 = fx_lin(vec3(0.0, 0.0, 0.0));
                       c2 = fx_lin(vec3(0.0, 0.67, 0.67));
                       c3 = fx_lin(vec3(0.67, 0.0, 0.67));
                       c4 = fx_lin(vec3(1.0, 1.0, 1.0)); }
    else if (m == 5) { c1 = fx_lin(vec3(0.13, 0.08, 0.04));
                       c2 = fx_lin(vec3(0.42, 0.28, 0.16));
                       c3 = fx_lin(vec3(0.76, 0.6, 0.4));
                       c4 = fx_lin(vec3(0.96, 0.9, 0.78)); }
    else if (m == 7) { c1 = fx_lin(vec3(0.02, 0.0, 0.1));
                       c2 = fx_lin(vec3(0.45, 0.0, 0.85));
                       c3 = fx_lin(vec3(0.0, 0.9, 1.0));
                       c4 = fx_lin(vec3(1.0, 0.95, 0.4)); }
    float t = clamp(q_t, 0.0, 1.0) * 3.0;
    if (t < 1.0) return mix(c1, c2, t);
    if (t < 2.0) return mix(c2, c3, t - 1.0);
    return mix(c3, c4, t - 2.0);
}
float pd_pattern(vec2 q_cell, vec2 q_local) {
    int m = int(floor(ditherMode + 0.5));
    float frame = animateDither > 0.5
                ? floor(aurea.time.x * animateSpeed) : 0.0;
    vec2 c = q_cell * (ditherScale * 0.01) + vec2(seed, frame * 7.0);
    if (m == 0) return ob_bayer2(c);
    if (m == 1) return ob_bayer4(c);
    if (m == 2) return ob_bayer8(c);
    if (m == 3) return fx_hash(c * 1.37);
    if (m == 4) {
        vec2 r = fx_rot(q_local - 0.5, halftoneAngle);
        return clamp(length(r) * 1.9, 0.0, 1.0);
    }
    if (m == 5) return mod(q_cell.x + q_cell.y, 2.0) * 0.85;
    if (m == 6) {
        float d1 = abs(fract((q_local.x + q_local.y) * 2.0) - 0.5);
        float d2 = abs(fract((q_local.x - q_local.y) * 2.0) - 0.5);
        return clamp(min(d1, d2) * 2.0, 0.0, 1.0);
    }
    return 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv) + vec2(offsetX, offsetY);
    vec2 cellSize = vec2(max(pixelSize, 1.0),
                         max(pixelSize * pixelAspect * 0.01, 1.0));
    vec2 cell = floor(px / cellSize);
    vec2 local = fract(px / cellSize);
    vec2 centerPx = (cell + 0.5) * cellSize - vec2(offsetX, offsetY);
    vec4 srcC = fx_straight(fx_src(fx_uv(centerPx)));
    vec4 src = fx_src(uv);
    vec3 rgb = srcC.rgb * (brightnessPre * 0.01);
    rgb = (rgb - vec3(0.18)) * (contrastPre * 0.01) + vec3(0.18);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gammaPre, 0.05)));
    rgb = ob_sat(rgb, saturationPre * 0.01);
    if (abs(hueRotate) > 0.001) rgb = ob_hue(rgb, hueRotate);
    if (invertImage > 0.5) rgb = fx_lin(vec3(1.0) - fx_srgb(rgb));
    float pat = pd_pattern(cell, local);
    float noise = (fx_hash(cell + vec2(float(seed) * 3.1, 8.0)) - 0.5)
                * noiseAmount * 0.01;
    float dith = (pat - 0.5 + noise) * ditherStrength * 0.01;
    float lv = max(float(levels) - 1.0, 1.0);
    vec3 srgb = fx_srgb(rgb);
    int cm = int(floor(channelMode + 0.5));
    vec3 outRgb;
    if (paletteMode > 0.5 || cm == 0) {
        float lum = fx_luma(rgb);
        float t = clamp(pow(max(lum, 0.0), 0.4545), 0.0, 1.0);
        t = clamp((t - (threshold * 0.01 - 0.5)) + dith
                  / max(lv, 1.0), 0.0, 1.0);
        if (int(floor(ditherMode + 0.5)) == 4) {
            t = step(pat * (1.6 - dotGain * 0.01), t) * 0.85 + t * 0.15;
        }
        float qt = floor(t * lv + 0.5) / lv;
        outRgb = paletteMode > 0.5 ? pd_palette(qt)
                 : fx_lin(vec3(qt));
        if (cm == 2 && paletteMode < 0.5) {
            outRgb = mix(fx_lin(vec3(0.1, 0.16, 0.35)),
                         fx_lin(vec3(1.0, 0.72, 0.42)), qt);
        }
    } else {
        vec3 q = floor(clamp(srgb + dith / lv, 0.0, 1.0) * lv + 0.5) / lv;
        outRgb = fx_lin(q);
    }
    // Cell shape + gap mask.
    int shape = int(floor(pixelShape + 0.5));
    vec2 lc = abs(local - 0.5) * 2.0;
    float shapeD = max(lc.x, lc.y);
    if (shape == 1) shapeD = length(local - 0.5) * 2.0;
    else if (shape == 2) shapeD = (lc.x + lc.y) * 0.72;
    else if (shape == 3) shapeD = length(max(lc - 0.55, vec2(0.0))) + 0.55;
    float gapK = smoothstep(1.0 - gapAmount * 0.01,
                            1.0 - gapAmount * 0.01 + 0.08, shapeD);
    outRgb = mix(outRgb, gapColor.rgb, clamp(gapK, 0.0, 1.0));
    float alpha = srcC.a;
    if (alpha < alphaThreshold * 0.01) alpha = 0.0;
    // Edge outline from luma gradient between neighbouring cells.
    if (edgeAmount > 0.5) {
        vec4 right = fx_straight(fx_src(fx_uv(centerPx
                                       + vec2(cellSize.x, 0.0))));
        vec4 down = fx_straight(fx_src(fx_uv(centerPx
                                      + vec2(0.0, cellSize.y))));
        float grad = max(abs(fx_luma(srcC.rgb) - fx_luma(right.rgb)),
                         abs(fx_luma(srcC.rgb) - fx_luma(down.rgb)));
        float edgeK = smoothstep(edgeThreshold * 0.01,
                                 edgeThreshold * 0.01 + 0.18, grad)
                    * edgeAmount * 0.01;
        outRgb = mix(outRgb, edgeColor.rgb, clamp(edgeK, 0.0, 1.0));
        alpha = max(alpha, edgeK * max(srcC.a, 0.4));
    }
    if (scanlineAmount > 0.5) {
        float scan = 0.5 + 0.5 * sin(fx_px(uv).y * 2.094);
        outRgb *= 1.0 - scan * scanlineAmount * 0.01 * 0.55;
    }
    vec4 col = fx_out(vec4(max(outRgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    col = mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=64,
))

# ==========================================================================
# 7. Pixel Extender — edge pixel extension
# ==========================================================================
PLUGINS.append(plug(
    "pixel-extender", "Pixel Extender", "pixel-extender", "Pixel Extender",
    "Pixel Extender Utility",
    "Extends edge pixels outward to fill frames, fix borders and build "
    "streaked backgrounds, with direction modes, feathered falloff, "
    "mirror/repeat blending and animated growth.",
    [
        F("extendAmount", "Extend Amount (px)", 260, 0, 1600),
        E("directionMode", "Extend Direction",
          ["All Edges (Inward Search)", "Horizontal", "Vertical",
           "To Left", "To Right", "Upward", "Downward", "Radial Out"], 0),
        P("centerPoint", "Centre Point", [0.5, 0.5]),
        A("extendAngle", "Extend Angle", 90),
        F("feather", "Feather (px)", 60, 0, 600),
        F("falloff", "Distance Falloff", 1.6, 0.2, 6),
        F("edgeThreshold", "Edge Alpha Threshold (%)", 35, 0, 100),
        F("sourceInset", "Source Inset (px)", 4, 0, 200),
        F("stretchCurve", "Stretch Curve", 1.0, 0.2, 4),
        F("mirrorAmount", "Mirror Blend (%)", 0, 0, 100),
        F("repeatAmount", "Repeat Blend (%)", 0, 0, 100),
        F("blurAmount", "Extension Blur (%)", 35, 0, 100),
        F("blurRadius", "Blur Radius (px)", 18, 0, 160),
        F("colorShift", "Colour Shift (%)", 0, -100, 100),
        F("saturationShift", "Saturation Shift (%)", 0, -100, 200),
        F("brightnessShift", "Brightness Shift (%)", 0, -100, 200),
        A("hueShift", "Hue Shift"),
        F("contrastShift", "Contrast Shift (%)", 0, -100, 200),
        F("gammaShift", "Gamma Shift", 1.0, 0.2, 3),
        F("noiseBreakup", "Noise Breakup (%)", 18, 0, 100),
        F("noiseScale", "Noise Scale", 1.0, 0.1, 6),
        F("streakAmount", "Streak Texture (%)", 30, 0, 100),
        F("streakLength", "Streak Length (px)", 120, 0, 800),
        F("alphaFade", "Alpha Fade (%)", 25, 0, 100),
        E("alphaMode", "Alpha Mode",
          ["Fade Out", "Solid Fill", "Keep Source Alpha"], 0),
        F("innerKeep", "Keep Original (%)", 100, 0, 100),
        F("outerOpacity", "Extension Opacity (%)", 100, 0, 100),
        F("gradientFade", "Gradient Fade (%)", 20, 0, 100),
        C("fadeColor", "Fade Colour", "#0A0C14"),
        F("edgeGlowAmount", "Edge Glow (%)", 0, 0, 200),
        C("edgeGlowColor", "Edge Glow Colour", "#7FD4FF"),
        F("jitterAmount", "Edge Jitter (px)", 3, 0, 60),
        F("animateAmount", "Animate Growth (%)", 0, 0, 100),
        F("animateSpeed", "Growth Speed (Hz)", 0.5, 0, 5),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Extension Only", "Distance Map"], 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Fill Vertical Video", directionMode=2, extendAmount=520,
               blurAmount=55, blurRadius=34, feather=120),
        preset("Fill Widescreen", directionMode=1, extendAmount=620,
               mirrorAmount=35, feather=160),
        preset("Border Fix Small", extendAmount=36, feather=10,
               blurAmount=20, noiseBreakup=6),
        preset("Streak Background", streakAmount=90, streakLength=520,
               extendAmount=700, blurAmount=65, saturationShift=35),
        preset("Mirror Kaleido Edge", mirrorAmount=100, extendAmount=480,
               directionMode=0),
        preset("Repeat Tiles", repeatAmount=100, extendAmount=560,
               directionMode=1),
        preset("Radial Burst Fill", directionMode=7, extendAmount=640,
               gradientFade=45, edgeGlowAmount=40),
        preset("Dark Vignette Fill", gradientFade=85,
               brightnessShift=-45, saturationShift=-30, feather=220),
        preset("Glowing Edge", edgeGlowAmount=130, feather=90,
               bloomAmount=55, bloomThreshold=30),
        preset("Animated Grow", animateAmount=85, animateSpeed=0.8,
               extendAmount=420),
        preset("Extension Only Check", viewMode=1, extendAmount=380),
        preset("Distance Map Check", viewMode=2, extendAmount=420),
        preset("Painterly Smear", blurAmount=85, blurRadius=52,
               noiseBreakup=55, noiseScale=2.4, streakAmount=60,
               gradeSaturation=125),
    ],
    [(1.0, r"""
vec2 pe_search_dir(vec2 q_uv) {
    int m = int(floor(directionMode + 0.5));
    vec2 toCenter = centerPoint - q_uv;
    toCenter.x *= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 dir = normalize(toCenter + vec2(1e-5));
    if (m == 1) dir = vec2(sign(toCenter.x + 1e-5), 0.0);
    else if (m == 2) dir = vec2(0.0, sign(toCenter.y + 1e-5));
    else if (m == 3) dir = vec2(1.0, 0.0);
    else if (m == 4) dir = vec2(-1.0, 0.0);
    else if (m == 5) dir = vec2(0.0, 1.0);
    else if (m == 6) dir = vec2(0.0, -1.0);
    // Extend Angle rotates the search direction (90 deg = neutral).
    return fx_rot(dir, extendAngle - 1.5707963);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float grow = 1.0;
    if (animateAmount > 0.5) {
        grow = mix(1.0, 0.5 + 0.5 * sin(aurea.time.x * animateSpeed
                                         * 6.2831853),
                   animateAmount * 0.01);
    }
    float ext = extendAmount * grow;
    vec2 dir = pe_search_dir(uv);
    vec2 perp = vec2(-dir.y, dir.x);
    float jitter = (fx_noise(fx_px(uv) * 0.01 * noiseScale
                             + float(seed)) - 0.5) * jitterAmount;
    int taps = ob_taps(quality);
    float thresh = edgeThreshold * 0.01;
    vec4 found = vec4(0.0);
    float foundDist = -1.0;
    // Search inward for the first solid pixel.
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float tt = float(i) / float(max(taps - 1, 1));
        float dist = pow(tt, stretchCurve) * ext + sourceInset;
        vec2 sUv = uv + fx_uv(dir * dist + perp * jitter * tt);
        vec4 s = fx_src(sUv);
        if (s.a > thresh && foundDist < 0.0) {
            found = s; foundDist = dist;
        }
    }
    if (foundDist < 0.0) {
        // Mirror / repeat fallbacks sample the folded image.
        vec2 mUv = uv;
        vec2 w = mod(mUv, vec2(2.0));
        mUv = mix(w, vec2(2.0) - w, step(vec2(1.0), w));
        vec4 mirrored = fx_src(mUv);
        vec4 repeated = fx_src(fract(uv));
        found = mix(mirrored, repeated, repeatAmount * 0.01);
        foundDist = ext;
    } else {
        vec2 mUv = uv + fx_uv(dir * foundDist * 2.0);
        vec2 w = mod(mUv, vec2(2.0));
        mUv = mix(w, vec2(2.0) - w, step(vec2(1.0), w));
        found = mix(found, fx_src(mUv), mirrorAmount * 0.01);
        found = mix(found, fx_src(fract(uv + fx_uv(dir * foundDist))),
                    repeatAmount * 0.01);
    }
    float distK = clamp(foundDist / max(ext, 1.0), 0.0, 1.0);
    vec4 extS = fx_straight(found);
    // Streak texture: modulate along the extension direction.
    if (streakAmount > 0.5) {
        float streak = fx_fbm(vec2(dot(fx_px(uv), perp) * 0.02,
                                   dot(fx_px(uv), dir)
                                   / max(streakLength, 4.0))
                              + float(seed), 3);
        extS.rgb *= 1.0 + (streak - 0.5) * streakAmount * 0.01 * 0.9;
    }
    if (noiseBreakup > 0.5) {
        float n = fx_fbm(uv * 14.0 * noiseScale + float(seed) * 0.7, 4);
        extS.rgb *= 1.0 + (n - 0.5) * noiseBreakup * 0.01 * distK;
    }
    extS.rgb *= 1.0 + colorShift * 0.004 * distK;
    extS.rgb = ob_sat(extS.rgb, 1.0 + saturationShift * 0.01 * distK);
    extS.rgb *= 1.0 + brightnessShift * 0.01 * distK;
    extS.rgb = (extS.rgb - vec3(0.18))
             * (1.0 + contrastShift * 0.01 * distK) + vec3(0.18);
    extS.rgb = pow(max(extS.rgb, vec3(0.0)),
                   vec3(mix(1.0, 1.0 / max(gammaShift, 0.05), distK)));
    if (abs(hueShift) > 0.001) extS.rgb = ob_hue(extS.rgb, hueShift * distK);
    extS.rgb = mix(extS.rgb, fadeColor.rgb,
                   gradientFade * 0.01 * pow(distK, falloff));
    // Alpha by mode and feather.
    int am = int(floor(alphaMode + 0.5));
    float alpha = found.a;
    if (am == 0) alpha *= 1.0 - alphaFade * 0.01 * pow(distK, falloff);
    else if (am == 1) alpha = max(alpha, 1.0 - distK * 0.25);
    float featherK = smoothstep(0.0, max(feather, 1.0),
                                foundDist + feather * 0.35);
    alpha *= mix(1.0, featherK, 0.65) * (outerOpacity * 0.01);
    vec4 extension = fx_out(vec4(max(extS.rgb, vec3(0.0)),
                                 clamp(alpha, 0.0, 1.0)));
    int view = int(floor(viewMode + 0.5));
    if (view == 2) {
        return fx_out(vec4(vec3(distK), 1.0));
    }
    if (view == 1) return extension;
    // Original on top where it exists; extension fills the rest.
    float keepK = clamp(src.a * (innerKeep * 0.01)
                        + (1.0 - innerKeep * 0.01) * src.a, 0.0, 1.0);
    vec4 col = fx_composite(src, extension, 0.0);
    col = mix(extension, col, max(keepK, step(0.98, innerKeep * 0.01)));
    if (edgeGlowAmount > 0.5) {
        float edge = smoothstep(0.55, 0.0, abs(foundDist - feather * 0.4)
                                / max(feather, 8.0));
        col.rgb += edgeGlowColor.rgb * edge * edgeGlowAmount * 0.01 * 0.6;
        col.a = max(col.a, edge * 0.7);
    }
    col = mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    if (blurAmount > 0.5 && blurRadius > 0.5) {
        vec4 blurred = fx_blur_tex(fxa, uv, blurRadius, 24);
        // Blur mostly where the original is absent (the extension).
        float extMask = 1.0 - clamp(src.a * 1.6, 0.0, 1.0);
        col = mix(col, blurred,
                  extMask * blurAmount * 0.01);
    }
    return col;
}
""")],
    margin=768,
))

# ==========================================================================
# 8. Superluminal Stardust — particle system
# ==========================================================================
PLUGINS.append(plug(
    "superluminal-stardust", "Superluminal Stardust", "superluminal",
    "Superluminal", "Superluminal Particles",
    "Particle system with shaped emitters, forces, turbulence, colour "
    "and size over life, twinkle, trails and a glow pass, computed "
    "analytically per particle in the shader.",
    [
        P("emitterPoint", "Emitter Position", [0.5, 0.62]),
        E("emitterShape", "Emitter Shape",
          ["Point", "Disc", "Box", "Line", "Ring"], 1),
        F("emitterSizeX", "Emitter Width (px)", 260, 0, 1600),
        F("emitterSizeY", "Emitter Height (px)", 90, 0, 1200),
        I("particleCount", "Particle Count", 56, 1, 64),
        F("birthRate", "Birth Rate (%)", 100, 1, 100),
        F("particleSize", "Particle Size (px)", 13, 1, 160),
        F("sizeRandom", "Size Randomness (%)", 65, 0, 100),
        F("sizeOverLife", "Size Over Life (%)", -45, -95, 300),
        F("lifeTime", "Life Time (s)", 3.2, 0.2, 20),
        B("loopTime", "Loop Particles", True),
        F("timeScale", "Time Scale (%)", 100, 0, 400),
        F("timeOffset", "Time Offset (s)", 0, -60, 60),
        F("velocity", "Velocity (px/s)", 210, 0, 1600),
        A("velocityAngle", "Velocity Direction", 0),
        F("velocitySpread", "Velocity Spread (deg)", 55, 0, 360),
        F("velocityRandom", "Velocity Randomness (%)", 55, 0, 100),
        F("gravity", "Gravity (px/s^2)", 260, -2000, 2000),
        A("gravityAngle", "Gravity Direction", 180),
        F("drag", "Drag (%)", 18, 0, 100),
        F("turbulence", "Turbulence (px)", 55, 0, 500),
        F("turbulenceScale", "Turbulence Scale", 1.0, 0.1, 6),
        F("windX", "Wind X (px/s)", 0, -900, 900),
        F("windY", "Wind Y (px/s)", 0, -900, 900),
        P("attractorPoint", "Attractor Point", [0.5, 0.4]),
        F("attractorStrength", "Attractor Strength (%)", 0, -200, 200),
        E("particleShape", "Particle Shape",
          ["Soft Disc", "Spark", "Star", "Ring", "Square", "Streak"], 0),
        F("rotationAmount", "Particle Rotation (deg)", 0, -360, 360),
        F("spinAmount", "Spin (deg/s)", 60, -720, 720),
        E("colorMode", "Colour Mode",
          ["Life Gradient", "Palette Random", "Source Colour", "Rainbow"], 0),
        C("colorBirth", "Colour at Birth", "#FFF3C4"),
        C("colorMid", "Colour Mid Life", "#FF9A3A"),
        C("colorDeath", "Colour at Death", "#B03AFF"),
        F("opacityOverLife", "Opacity Over Life (%)", 100, 0, 200),
        F("twinkleAmount", "Twinkle (%)", 35, 0, 100),
        F("twinkleSpeed", "Twinkle Speed (Hz)", 3, 0, 30),
        F("trailAmount", "Trail (%)", 50, 0, 100),
        F("trailLength", "Trail Length (s)", 0.22, 0, 2),
        F("glowAmount", "Glow (%)", 70, 0, 300),
        F("glowRadius", "Glow Radius (px)", 46, 0, 240),
        F("depthAmount", "Fake Depth (%)", 40, 0, 100),
        F("backgroundMix", "Background Mix (%)", 100, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Magic Dust", particleCount=64, particleSize=8,
               velocity=90, gravity=-60, twinkleAmount=85,
               colorBirth="#FFFFFF", colorMid="#FFE9A8",
               colorDeath="#7FD4FF", glowAmount=95),
        preset("Ember Rise", gravity=-420, velocity=150,
               velocityAngle=0, turbulence=85, particleSize=10,
               colorBirth="#FFE9A8", colorMid="#FF7A2A",
               colorDeath="#5A1408", backgroundMix=70),
        preset("Spark Burst", emitterShape=0, velocity=780,
               velocitySpread=360, gravity=620, lifeTime=1.6,
               particleShape=1, trailAmount=85, particleCount=64),
        preset("Snowfall", emitterShape=3, emitterSizeX=1500,
               emitterPoint=[0.5, 0.02], velocity=55, velocityAngle=180,
               gravity=85, turbulence=65, particleSize=9,
               colorBirth="#FFFFFF", colorMid="#EAF2FF",
               colorDeath="#BFD4EE", twinkleAmount=15),
        preset("Starfield Twinkle", velocity=18, gravity=0,
               particleShape=2, twinkleAmount=100, twinkleSpeed=5,
               particleSize=15, lifeTime=6, backgroundMix=45),
        preset("Ring Shockwave", emitterShape=4, emitterSizeX=520,
               velocity=330, velocitySpread=18, particleShape=3,
               glowAmount=110),
        preset("Rain Streaks", emitterShape=3, emitterSizeX=1500,
               emitterPoint=[0.5, 0.0], velocity=900, velocityAngle=178,
               particleShape=5, particleSize=16, lifeTime=1.1,
               colorBirth="#CFE6FF", colorMid="#8AB6E8",
               colorDeath="#4A6A9A", trailAmount=90),
        preset("Fireflies", velocity=65, gravity=-25, turbulence=120,
               twinkleAmount=90, particleSize=11,
               colorBirth="#F4FF9A", colorMid="#B8E84A",
               colorDeath="#2A5A18", glowAmount=120),
        preset("Source Colour Sparks", colorMode=2, particleCount=52,
               velocity=420, velocitySpread=140, gravity=380),
        preset("Rainbow Confetti", colorMode=3, particleShape=4,
               spinAmount=340, velocity=520, velocitySpread=200,
               gravity=560, sizeOverLife=10),
        preset("Attractor Vortex", attractorStrength=150, gravity=0,
               velocity=260, velocitySpread=90, turbulence=70),
        preset("Slow Nebula", timeScale=32, particleSize=34,
               velocity=60, turbulence=160, depthAmount=85,
               glowAmount=130, glowRadius=90, backgroundMix=60),
        preset("Dense Fountain", emitterShape=0,
               emitterPoint=[0.5, 0.92], velocity=860, velocityAngle=0,
               velocitySpread=32, gravity=980, particleCount=64,
               trailAmount=70),
    ],
    [(1.0, r"""
vec2 sd_particle_pos(float q_id, float q_age, vec2 q_h1, vec2 q_h2) {
    vec2 emit = fx_px(emitterPoint);
    int es = int(floor(emitterShape + 0.5));
    vec2 off = vec2(0.0);
    if (es == 1) {
        float ang = q_h1.x * 6.2831853;
        float rr = sqrt(q_h1.y);
        off = vec2(cos(ang) * emitterSizeX, sin(ang) * emitterSizeY)
            * 0.5 * rr;
    } else if (es == 2) {
        off = (q_h1 - 0.5) * vec2(emitterSizeX, emitterSizeY);
    } else if (es == 3) {
        off = vec2((q_h1.x - 0.5) * emitterSizeX,
                   (q_h1.y - 0.5) * emitterSizeY * 0.15);
    } else if (es == 4) {
        float ang = q_h1.x * 6.2831853;
        off = vec2(cos(ang) * emitterSizeX, sin(ang) * emitterSizeY) * 0.5;
    }
    float spread = (q_h2.x - 0.5) * velocitySpread * 0.0174533;
    vec2 vel = fx_rot(fx_dir(velocityAngle), spread) * velocity
             * (1.0 + (q_h2.y - 0.5) * velocityRandom * 0.02);
    vec2 grav = fx_dir(gravityAngle) * gravity;
    float dragK = exp(-drag * 0.01 * q_age * 1.1);
    vec2 pos = emit + off + vel * q_age * dragK
             + 0.5 * grav * q_age * q_age * (0.5 + 0.5 * dragK)
             + vec2(windX, windY) * q_age * 0.7;
    vec2 att = fx_px(attractorPoint);
    float pull = attractorStrength * 0.01;
    pos = mix(pos, att, clamp(pull * 0.3 * sin(q_age * 1.6 + q_h1.x * 6.28),
                              -0.65, 0.65));
    float tt = q_age * 0.7;
    pos += (vec2(fx_fbm(vec2(q_id * 2.7, tt) * turbulenceScale, 3),
                 fx_fbm(vec2(q_id * 4.9 + 13.0, tt * 0.87)
                        * turbulenceScale, 3)) - 0.5)
         * turbulence * 2.0 * clamp(q_age, 0.0, 1.5);
    return pos;
}
float sd_shape(vec2 q_local, float q_size) {
    int s = int(floor(particleShape + 0.5));
    float d = length(q_local);
    if (s == 0) return exp(-d * d / max(q_size * q_size * 0.36, 0.01));
    if (s == 1) {
        float core = exp(-d * d / max(q_size * q_size * 0.05, 0.01));
        float streak = exp(-abs(q_local.y) / max(q_size * 0.16, 0.01))
                     * exp(-abs(q_local.x) / max(q_size * 1.5, 0.01));
        return clamp(core + streak * 0.8, 0.0, 1.4);
    }
    if (s == 2) {
        float ang = atan(q_local.y, q_local.x);
        float star = q_size * (0.42 + 0.58 * pow(abs(cos(ang * 2.5)), 3.0));
        return 1.0 - smoothstep(star * 0.55, star, d);
    }
    if (s == 3) {
        return exp(-pow(d - q_size * 0.72, 2.0)
                   / max(q_size * q_size * 0.045, 0.01));
    }
    if (s == 4) {
        vec2 dd = abs(q_local) - vec2(q_size * 0.62);
        float box = length(max(dd, vec2(0.0))) + min(max(dd.x, dd.y), 0.0);
        return 1.0 - smoothstep(-1.5, 1.5, box);
    }
    // Streak: elongated along local Y.
    return exp(-(q_local.x * q_local.x) / max(q_size * q_size * 0.03, 0.01)
               -(q_local.y * q_local.y) / max(q_size * q_size * 2.4, 0.01));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    float now = aurea.time.x * timeScale * 0.01 + timeOffset;
    vec4 acc = vec4(0.0);
    int count = int(clamp(float(particleCount), 1.0, 64.0));
    for (int i = 0; i < 64; ++i) {
        if (i >= count) break;
        float id = float(i) + 1.0;
        vec2 h1 = fx_hash2(vec2(id * 1.93, float(seed) * 0.53));
        vec2 h2 = fx_hash2(vec2(id * 3.71 + 5.0, float(seed) * 1.21));
        if (h2.x * 100.0 > birthRate) continue;
        float ageRaw = now + h1.x * lifeTime;
        float age = loopTime > 0.5 ? mod(ageRaw, lifeTime)
                                   : clamp(ageRaw, 0.0, lifeTime);
        float lifeT = age / lifeTime;
        float depth = mix(1.0, 0.35 + h2.y * 0.78,
                          depthAmount * 0.01);
        float size = particleSize * depth
                   * (1.0 + (h1.y - 0.5) * sizeRandom * 0.02)
                   * max(1.0 + sizeOverLife * 0.01 * lifeT, 0.05);
        float twinkle = 1.0 - twinkleAmount * 0.01 * 0.75
                      * (0.5 + 0.5 * sin(now * twinkleSpeed * 6.2831853
                                         + h1.x * 40.0));
        float fade = smoothstep(0.0, 0.08, lifeT)
                   * (1.0 - smoothstep(0.72, 1.0, lifeT))
                   * (opacityOverLife * 0.01) * twinkle;
        for (int g = 3; g >= 0; --g) {
            float gAge = max(age - float(g) * trailLength * 0.34, 0.0);
            vec2 center = sd_particle_pos(id, gAge, h1, h2);
            float rot = rotationAmount * 0.0174533
                      + spinAmount * 0.0174533 * gAge + h2.x * 6.28;
            vec2 local = fx_rot(px - center, -rot);
            if (length(local) > size * 3.2) continue;
            float cover = sd_shape(local, max(size, 0.6));
            if (cover <= 0.002) continue;
            int cm = int(floor(colorMode + 0.5));
            vec3 rgb;
            if (cm == 3) {
                rgb = fx_hsv2rgb(vec3(fract(h1.x + lifeT * 0.35), 0.85, 1.0));
            } else if (cm == 2) {
                rgb = fx_straight(fx_src(clamp(fx_uv(center),
                                          vec2(0.0), vec2(1.0)))).rgb * 1.6;
            } else if (cm == 1) {
                rgb = mix(colorBirth.rgb,
                          mix(colorMid.rgb, colorDeath.rgb, h2.y), h1.y);
            } else {
                rgb = lifeT < 0.5
                    ? mix(colorBirth.rgb, colorMid.rgb, lifeT * 2.0)
                    : mix(colorMid.rgb, colorDeath.rgb, lifeT * 2.0 - 1.0);
            }
            float ghostK = g == 0 ? 1.0
                         : trailAmount * 0.01 * (1.0 - float(g) * 0.27);
            float a = clamp(cover * fade * ghostK, 0.0, 1.0);
            acc.rgb += rgb * a;
            acc.a = max(acc.a, a);
        }
    }
    vec4 bg = src * (backgroundMix * 0.01);
    vec4 col = vec4(acc.rgb + bg.rgb * (1.0 - clamp(acc.a, 0.0, 1.0)),
                    max(acc.a, bg.a));
    col = mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 bodies = textureLod(fxa, uv, 0.0);
    vec4 glow = fx_blur_tex(fxa, uv, max(glowRadius, 1.0), 24);
    glow = fx_bright(glow, 0.14, 0.5);
    vec4 col = bodies + glow * (glowAmount * 0.01);
    col.a = clamp(max(bodies.a, glow.a * 0.55), 0.0, 1.0);
    return col;
}
""")],
    margin=512,
))

# ==========================================================================
# 9. TheSauceCode — glitch / datamosh sauce
# ==========================================================================
PLUGINS.append(plug(
    "thesaucecode", "TheSauceCode", "thesaucecode", "TheSauceCode",
    "TheSauceCode Glitch",
    "All-in-one glitch sauce: block shift, pixel sort streaks, RGB "
    "split, channel swap, invert flashes, tears, waves, pixelation "
    "and data-colour corruption with burst timing.",
    [
        F("sauceAmount", "Sauce Amount (%)", 75, 0, 200),
        F("speed", "Speed (glitches/s)", 9, 0, 60),
        F("burstDuty", "Burst Duty (% of time)", 55, 0, 100),
        F("timeOffset", "Time Offset (s)", 0, -100, 100),
        F("blockAmount", "Block Shift (%)", 85, 0, 200),
        F("blockSizeX", "Block Width (px)", 170, 4, 1200),
        F("blockSizeY", "Block Height (px)", 38, 2, 600),
        F("blockDensity", "Block Density (%)", 24, 0, 100),
        F("blockShiftX", "Block Shift X (px)", 150, 0, 1200),
        F("blockShiftY", "Block Shift Y (px)", 16, 0, 600),
        F("rgbSplit", "RGB Split (px)", 11, 0, 300),
        A("rgbAngle", "RGB Split Angle", 90),
        F("rgbJitter", "RGB Jitter (%)", 55, 0, 200),
        F("sortAmount", "Pixel Sort (%)", 45, 0, 100),
        F("sortThresholdLow", "Sort Threshold Low (%)", 32, 0, 100),
        F("sortThresholdHigh", "Sort Threshold High (%)", 82, 0, 100),
        F("sortLength", "Sort Length (px)", 420, 0, 1600),
        A("sortAngle", "Sort Angle", 180),
        F("channelSwap", "Channel Swap Blocks (%)", 18, 0, 100),
        F("invertFlash", "Invert Flash (%)", 14, 0, 100),
        F("noiseAmount", "Digital Noise (%)", 32, 0, 100),
        F("scanlineAmount", "Scanlines (%)", 30, 0, 100),
        F("tearAmount", "Line Tears (px)", 70, 0, 900),
        F("waveAmount", "Tracking Wave (px)", 22, 0, 300),
        F("waveFrequency", "Wave Frequency", 3.0, 0.1, 24),
        F("pixelateAmount", "Pixelate (px)", 0, 0, 80),
        F("bitCrush", "Bit Crush (%)", 22, 0, 100),
        F("hueShiftAmount", "Hue Shift Chaos (%)", 30, 0, 100),
        F("freezeChance", "Freeze Chance (%)", 18, 0, 100),
        F("dataColorAmount", "Data Colour Blocks (%)", 20, 0, 100),
        C("dataColor", "Data Colour", "#FF2BD6"),
        F("glowAmount", "Edge Glow (%)", 35, 0, 200),
        C("glowColor", "Glow Colour", "#35E0FF"),
        F("rollAmount", "Vertical Roll (px)", 0, -800, 800),
        E("quality", "Quality", QUALITY_OPTS, 1),
        E("viewMode", "View", ["Result", "Sort Mask", "Blocks Only"], 0),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Light Sauce", sauceAmount=32, blockDensity=10,
               sortAmount=15, noiseAmount=12, burstDuty=30),
        preset("Extra Sauce", sauceAmount=165, blockDensity=48,
               sortAmount=80, invertFlash=32, noiseAmount=60,
               burstDuty=90),
        preset("Pixel Sort Melt", sortAmount=100, sortLength=1100,
               sortThresholdLow=22, blockAmount=25, rgbSplit=4),
        preset("Horizontal Sort Streaks", sortAngle=90, sortAmount=95,
               sortLength=900, blockDensity=10),
        preset("RGB Chaos", rgbSplit=42, rgbJitter=140,
               channelSwap=45, hueShiftAmount=70),
        preset("VHS Tracking", waveAmount=70, waveFrequency=6,
               scanlineAmount=65, rollAmount=160, noiseAmount=45,
               gradeSaturation=80),
        preset("Datamosh Freeze", freezeChance=75, blockDensity=38,
               sortAmount=60, speed=3),
        preset("Neon Data", dataColor="#35E0FF", dataColorAmount=55,
               glowAmount=110, bloomAmount=60, bloomThreshold=30),
        preset("Magenta Corruption", dataColor="#FF2BD6",
               dataColorAmount=60, invertFlash=25, hueShiftAmount=60),
        preset("Pixel Crunch", pixelateAmount=14, bitCrush=65,
               blockSizeY=14, noiseAmount=40),
        preset("Strobe Sauce", burstDuty=16, speed=18,
               invertFlash=55, sauceAmount=150, pulseAmount=30,
               pulseSpeed=9),
        preset("Sort Mask Debug", viewMode=1, sortAmount=80),
        preset("Clean Music Video Glitch", sauceAmount=55, bitCrush=0,
               noiseAmount=10, scanlineAmount=0, blockDensity=16,
               gradeContrast=110, gradeSaturation=118),
    ],
    [(1.0, r"""
vec4 aurea_main(vec2 uv) {
    float amt = sauceAmount * 0.01;
    float t = aurea.time.x + timeOffset;
    float frame = floor(t * max(speed, 0.001));
    float gate = step(fract(t * 1.37), burstDuty * 0.01);
    float freeze = step(1.0 - freezeChance * 0.01,
                        fx_hash(vec2(floor(t * 2.0), float(seed))));
    if (freeze > 0.5) frame = floor(frame / 6.0) * 6.0;
    float act = amt * mix(0.15, 1.0, gate);
    vec2 px = fx_px(uv);
    vec2 suv = uv;
    suv.y = fract(suv.y + fx_uv(vec2(0.0, rollAmount * act)).y);
    // Tracking wave.
    suv.x += fx_uv(vec2(sin(uv.y * waveFrequency * 6.2831853
                            + t * 7.0) * waveAmount * act, 0.0)).x;
    // Pixelate.
    if (pixelateAmount > 0.5) {
        vec2 cell = floor(px / pixelateAmount) * pixelateAmount
                  + pixelateAmount * 0.5;
        suv = mix(suv, fx_uv(cell), clamp(act, 0.0, 1.0));
    }
    // Blocks.
    vec2 cellSize = vec2(max(blockSizeX, 2.0), max(blockSizeY, 2.0));
    vec2 cell = floor(px / cellSize);
    float cellHash = fx_hash(cell + vec2(frame * 3.71, float(seed)));
    float blockOn = step(1.0 - blockDensity * 0.01 * act, cellHash)
                  * clamp(blockAmount * 0.01, 0.0, 2.0);
    vec2 shift = (fx_hash2(cell * 1.93 + vec2(frame, float(seed))) - 0.5)
               * vec2(blockShiftX, blockShiftY) * 2.0 * act;
    suv += fx_uv(shift * clamp(blockOn, 0.0, 1.0));
    // Tears.
    float row = floor(px.y / 5.0);
    float tearHash = fx_hash(vec2(row, frame * 2.17 + float(seed)));
    suv.x += fx_uv(vec2((tearHash - 0.5) * tearAmount * act, 0.0)).x;
    vec4 col = fx_src(suv);
    // Pixel sort streaks: gather along sort direction where luma in band.
    float lum0 = fx_luma(fx_straight(col).rgb);
    float sortMask = smoothstep(sortThresholdLow * 0.01,
                                sortThresholdLow * 0.01 + 0.12, lum0)
                   * (1.0 - smoothstep(sortThresholdHigh * 0.01,
                                       sortThresholdHigh * 0.01 + 0.12, lum0));
    if (sortAmount > 0.5 && sortLength > 1.0) {
        vec2 sDir = fx_dir(sortAngle);
        int taps = min(ob_taps(quality), 32);
        vec4 acc = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 32; ++i) {
            if (i >= taps) break;
            float tt = float(i) / float(max(taps - 1, 1));
            vec4 s = fx_src(suv - fx_uv(sDir * sortLength * tt));
            float sl = fx_luma(fx_straight(s).rgb);
            float w = exp(-tt * 2.2)
                    * (0.25 + sortMask)
                    * (0.4 + sl);
            acc += s * w; wsum += w;
        }
        vec4 sorted = acc / max(wsum, 1e-5);
        col = mix(col, sorted,
                  clamp(sortAmount * 0.01 * act * (0.3 + sortMask), 0.0, 1.0));
    }
    // RGB split with jitter.
    if (rgbSplit > 0.1) {
        float jit = 1.0 + (fx_hash(vec2(frame, float(seed))) - 0.5)
                  * rgbJitter * 0.02;
        vec2 off = fx_uv(fx_dir(rgbAngle) * rgbSplit * act * jit);
        vec4 cr = fx_src(suv + off);
        vec4 cb = fx_src(suv - off);
        col = vec4(cr.r, col.g, cb.b, max(col.a, max(cr.a, cb.a) * 0.9));
    }
    vec4 straight = fx_straight(col);
    float swapHash = fx_hash(cell * 2.71 + vec2(frame * 5.3, float(seed)));
    if (blockOn > 0.4 && swapHash < channelSwap * 0.01 * act) {
        straight.rgb = straight.gbr;
    }
    float invHash = fx_hash(vec2(frame * 1.31, float(seed) * 2.9));
    if (invHash < invertFlash * 0.01 * act) {
        straight.rgb = fx_lin(vec3(1.0) - fx_srgb(straight.rgb));
    }
    float dataHash = fx_hash(cell * 4.37 + vec2(frame * 8.1, float(seed)));
    float dataK = clamp(blockOn, 0.0, 1.0)
                * step(1.0 - dataColorAmount * 0.01 * act, dataHash);
    straight.rgb = mix(straight.rgb,
                       dataColor.rgb * (0.3 + fx_luma(straight.rgb)),
                       clamp(dataK, 0.0, 1.0));
    if (hueShiftAmount > 0.5) {
        float hk = (fx_hash(cell + vec2(frame, float(seed) * 1.7)) - 0.5)
                 * hueShiftAmount * 0.01 * act * clamp(blockOn, 0.0, 1.0);
        straight.rgb = ob_hue(straight.rgb, hk * 6.2831853);
    }
    int view = int(floor(viewMode + 0.5));
    if (view == 1) return fx_out(vec4(vec3(sortMask), 1.0));
    if (view == 2) {
        return fx_out(vec4(mix(straight.rgb * 0.2, dataColor.rgb,
                               clamp(blockOn, 0.0, 1.0)), 1.0));
    }
    return fx_out(straight);
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 col = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    float amt = sauceAmount * 0.01;
    vec4 straight = fx_straight(col);
    // Edge glow from luma gradient.
    if (glowAmount > 0.5) {
        vec4 right = textureLod(fxa, uv + fx_uv(vec2(3.0, 0.0)), 0.0);
        vec4 down = textureLod(fxa, uv + fx_uv(vec2(0.0, 3.0)), 0.0);
        float grad = clamp(abs(fx_luma(col.rgb) - fx_luma(right.rgb))
                         + abs(fx_luma(col.rgb) - fx_luma(down.rgb)),
                           0.0, 1.0);
        straight.rgb += glowColor.rgb * grad * glowAmount * 0.01 * amt;
    }
    vec3 srgb = fx_srgb(straight.rgb);
    float levels = mix(256.0, 7.0, clamp(bitCrush * 0.01 * amt, 0.0, 1.0));
    srgb = floor(srgb * levels + 0.5) / levels;
    straight.rgb = fx_lin(srgb);
    vec2 px = fx_px(uv);
    float frame = floor((aurea.time.x + timeOffset) * max(speed, 0.001));
    if (noiseAmount > 0.5) {
        float n = fx_hash(floor(px / 2.0) + vec2(frame * 13.7, float(seed)));
        straight.rgb += (n - 0.5) * noiseAmount * 0.01 * 0.5 * amt;
    }
    if (scanlineAmount > 0.5) {
        float scan = 0.5 + 0.5 * sin(px.y * 2.094);
        straight.rgb *= 1.0 - scan * scanlineAmount * 0.01 * 0.5 * amt;
    }
    vec4 outCol = fx_out(straight);
    outCol = mix(src, outCol, clamp(opacityAmount * 0.01, 0.0, 1.0));
    outCol = mix(outCol, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return outCol;
}
""")],
    margin=256,
))

# ==========================================================================
# 10. VariFont — variable-font style text warp approximation
# ==========================================================================
PLUGINS.append(plug(
    "varifont", "VariFont", "varifont", "VariFont",
    "VariFont Text",
    "Variable-font style text shaping approximation on the layer alpha: "
    "weight dilation, width, slant, bend, twist, outline, inline, "
    "extrude, shadow and gradient or striped fills.",
    [
        F("weightAmount", "Weight (px, +/-)", 3, -30, 40),
        F("widthAmount", "Width (%)", 100, 30, 260),
        F("heightAmount", "Height (%)", 100, 30, 260),
        A("slantAngle", "Slant Angle"),
        F("trackingAmount", "Tracking Stretch (%)", 0, -60, 160),
        F("xHeightAmount", "X-Height Shift (%)", 0, -60, 60),
        P("anchorPoint", "Anchor Point", [0.5, 0.5]),
        F("bendAmount", "Bend Amount (px)", 0, -500, 500),
        P("bendCenter", "Bend Centre", [0.5, 0.5]),
        F("twistAmount", "Twist (deg)", 0, -180, 180),
        F("warpAmount", "Wave Warp (px)", 0, 0, 200),
        F("warpFrequency", "Wave Frequency", 2.0, 0.1, 20),
        F("warpSpeed", "Wave Speed (Hz)", 0.6, 0, 8),
        F("jitterAmount", "Jitter (px)", 0, 0, 60),
        F("jitterSpeed", "Jitter Speed (Hz)", 8, 0, 30),
        F("alphaThreshold", "Alpha Threshold (%)", 42, 0, 100),
        F("smoothAmount", "Edge Smoothness (px)", 2.2, 0.2, 30),
        F("roundness", "Corner Roundness (%)", 35, 0, 100),
        E("fillMode", "Fill Mode",
          ["Original", "Solid Colour", "Gradient", "Stripes",
           "Noise Texture"], 0),
        C("fillColor", "Fill Colour A", "#FFFFFF"),
        C("fillColor2", "Fill Colour B", "#3AC6FF"),
        A("gradientAngle", "Gradient Angle", 180),
        F("stripeWidth", "Stripe Width (px)", 16, 2, 160),
        F("textureAmount", "Texture Amount (%)", 35, 0, 100),
        F("textureScale", "Texture Scale", 1.0, 0.1, 6),
        F("outlineAmount", "Outline Width (px)", 0, 0, 60),
        C("outlineColor", "Outline Colour", "#101018"),
        F("inlineAmount", "Inline Width (px)", 0, 0, 40),
        C("inlineColor", "Inline Colour", "#FFD23A"),
        F("extrudeAmount", "Extrude Depth (px)", 0, 0, 160),
        A("extrudeAngle", "Extrude Angle", 135),
        C("extrudeColor", "Extrude Colour", "#2A2A3A"),
        F("shadowAmount", "Drop Shadow (%)", 0, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 10, -200, 200),
        F("shadowOffsetY", "Shadow Offset Y (px)", 12, -200, 200),
        F("shadowBlur", "Shadow Blur (px)", 14, 0, 120),
        C("shadowColor", "Shadow Colour", "#000000"),
        F("glowAmount", "Text Glow (%)", 0, 0, 200),
        C("glowColor", "Glow Colour", "#7FD4FF"),
        E("quality", "Quality", QUALITY_OPTS, 1),
        E("viewMode", "View", ["Result", "Alpha Matte", "Weight Map"], 0),
        F("opacityAmount", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Bold Display", weightAmount=11, widthAmount=112,
               smoothAmount=3),
        preset("Light Elegant", weightAmount=-6, widthAmount=94,
               slantAngle=4, trackingAmount=18),
        preset("Condensed Poster", widthAmount=58, heightAmount=128,
               weightAmount=7),
        preset("Wide Extended", widthAmount=175, trackingAmount=35,
               weightAmount=4),
        preset("Italic Slant", slantAngle=16, weightAmount=5),
        preset("Arched Title", bendAmount=190, weightAmount=6),
        preset("Twisted Type", twistAmount=38, warpAmount=26,
               warpSpeed=1.2),
        preset("Outlined Sticker", outlineAmount=13,
               outlineColor="#FFFFFF", fillMode=1,
               fillColor="#FF5A3A", shadowAmount=55),
        preset("Gradient Fill", fillMode=2, fillColor="#FFD23A",
               fillColor2="#FF2BD6", gradientAngle=120,
               weightAmount=6),
        preset("Striped Retro", fillMode=3, stripeWidth=13,
               fillColor="#FFE9A8", fillColor2="#E85A2A",
               outlineAmount=5),
        preset("3D Extrude", extrudeAmount=42, extrudeAngle=140,
               fillMode=1, fillColor="#F4EFE2",
               extrudeColor="#8A2B3A", shadowAmount=65),
        preset("Neon Sign", fillMode=1, fillColor="#D8FBFF",
               glowAmount=150, outlineAmount=4,
               outlineColor="#35E0FF", bloomAmount=80,
               bloomThreshold=35),
        preset("Jitter Glitch Type", jitterAmount=14, jitterSpeed=14,
               weightAmount=5, gradeSaturation=130),
    ],
    [(1.0, r"""
vec2 vf_transform(vec2 q_uv) {
    vec2 rel = fx_px(q_uv - anchorPoint);
    // Bend: vertical offset grows with horizontal distance.
    vec2 bendRel = fx_px(q_uv - bendCenter);
    rel.y -= bendAmount * (bendRel.x * bendRel.x)
             / max(aurea.region.z * 1.4, 1.0);
    // Twist around anchor.
    float distK = clamp(length(rel) / max(aurea.region.z * 0.55, 1.0),
                        0.0, 1.5);
    rel = fx_rot(rel, twistAmount * 0.0174533 * distK);
    // Width / height / tracking / x-height.
    rel.x /= max(widthAmount * 0.01
                 * (1.0 + trackingAmount * 0.004), 0.05);
    rel.y /= max(heightAmount * 0.01, 0.05);
    rel.y -= xHeightAmount * 0.6 * step(0.0, rel.y);
    // Slant.
    rel.x -= rel.y * tan(clamp(slantAngle, -1.2, 1.2));
    // Wave warp + jitter.
    float tt = aurea.time.x * warpSpeed;
    rel.x += sin(q_uv.y * warpFrequency * 6.2831853 + tt * 6.2831853)
           * warpAmount;
    rel.y += cos(q_uv.x * warpFrequency * 5.1 + tt * 5.3) * warpAmount * 0.6;
    if (jitterAmount > 0.1) {
        float jf = floor(aurea.time.x * jitterSpeed);
        rel += (fx_hash2(vec2(jf, float(seed))) - 0.5) * jitterAmount * 2.0;
    }
    return anchorPoint + fx_uv(rel);
}
float vf_alpha_at(vec2 q_uv) {
    return fx_src(vf_transform(q_uv)).a;
}
vec4 aurea_main(vec2 uv) {
    vec2 tUv = vf_transform(uv);
    vec4 srcT = fx_src(tUv);
    // Weight: dilate (positive) or erode (negative) the alpha field.
    float w = weightAmount;
    float alpha = srcT.a;
    int taps = min(ob_taps(quality), 32);
    if (abs(w) > 0.2) {
        float acc = w > 0.0 ? 0.0 : 1.0;
        for (int i = 0; i < 32; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps);
            float ang = float(i) * 2.39996323;
            vec2 off = vec2(cos(ang), sin(ang)) * abs(w) * sqrt(tt);
            float a = vf_alpha_at(uv + fx_uv(off));
            acc = w > 0.0 ? max(acc, a) : min(acc, a);
        }
        alpha = acc;
    }
    // Threshold + smoothness + roundness shaping.
    float th = alphaThreshold * 0.01;
    float soft = clamp(smoothAmount / 26.0, 0.004, 0.45)
               * (1.0 - roundness * 0.004);
    float shaped = smoothstep(th - soft, th + soft, alpha);
    shaped = mix(alpha, shaped, 0.82);
    // Fill.
    vec4 srcS = fx_straight(srcT);
    int fm = int(floor(fillMode + 0.5));
    vec3 fill = srcS.rgb;
    if (fm == 1) fill = fillColor.rgb;
    else if (fm == 2) {
        float gt = clamp(dot(uv - vec2(0.5), fx_dir(gradientAngle))
                         + 0.5, 0.0, 1.0);
        fill = mix(fillColor.rgb, fillColor2.rgb, gt);
    } else if (fm == 3) {
        float band = step(0.5, fract(dot(fx_px(uv),
                        fx_dir(gradientAngle)) / max(stripeWidth, 1.0)));
        fill = mix(fillColor.rgb, fillColor2.rgb, band);
    } else if (fm == 4) {
        float n = fx_fbm(uv * 18.0 * textureScale + float(seed), 4);
        fill = mix(fillColor.rgb, fillColor2.rgb,
                   clamp(n * textureAmount * 0.02, 0.0, 1.0));
    }
    if (fm == 0 && textureAmount > 0.5) {
        float n = fx_fbm(uv * 22.0 * textureScale + float(seed) * 0.7, 3);
        fill *= 1.0 + (n - 0.5) * textureAmount * 0.008;
    }
    // Pack shaped alpha; pass 2 adds outline/extrude/shadow/glow.
    return fx_out(vec4(fill, clamp(shaped, 0.0, 1.0)));
}
"""),
     (1.0, r"""
float vf_dilated_alpha(vec2 q_uv, float q_radius) {
    if (q_radius < 0.3) return textureLod(fxa, q_uv, 0.0).a;
    float acc = 0.0;
    for (int i = 0; i < 24; ++i) {
        float tt = (float(i) + 0.5) / 24.0;
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * q_radius * sqrt(tt);
        acc = max(acc, textureLod(fxa, q_uv + fx_uv(off), 0.0).a);
    }
    return acc;
}
vec4 aurea_main(vec2 uv) {
    vec4 body = textureLod(fxa, uv, 0.0);
    vec4 src = fx_src(uv);
    vec4 bodyS = fx_straight(body);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) return fx_out(vec4(vec3(bodyS.a), 1.0));
    if (view == 2) {
        float d = vf_dilated_alpha(uv, 26.0);
        return fx_out(vec4(vec3(d, bodyS.a, 1.0 - d), 1.0));
    }
    vec4 col = vec4(0.0);
    // Drop shadow.
    if (shadowAmount > 0.5) {
        vec2 sUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
        float sA = shadowBlur > 1.0
                 ? fx_blur_tex(fxa, sUv, shadowBlur, 24).a
                 : textureLod(fxa, sUv, 0.0).a;
        vec4 shadow = fx_out(vec4(shadowColor.rgb,
                                  sA * shadowAmount * 0.01));
        col = fx_composite(shadow, col, 0.0);
    }
    // Extrude: stepped copies along the angle.
    if (extrudeAmount > 0.5) {
        vec2 eDir = fx_dir(extrudeAngle);
        float eA = 0.0;
        for (int i = 1; i <= 12; ++i) {
            float tt = float(i) / 12.0;
            eA = max(eA, textureLod(fxa,
                     uv - fx_uv(eDir * extrudeAmount * tt), 0.0).a
                     * (1.0 - tt * 0.25));
        }
        vec4 extr = fx_out(vec4(extrudeColor.rgb, eA));
        col = fx_composite(extr, col, 0.0);
    }
    // Outline ring.
    if (outlineAmount > 0.3) {
        float dil = vf_dilated_alpha(uv, outlineAmount);
        float ring = clamp(dil - bodyS.a, 0.0, 1.0);
        vec4 outl = fx_out(vec4(outlineColor.rgb, ring));
        col = fx_composite(outl, col, 0.0);
    }
    // Body.
    col = fx_composite(body, col, 0.0);
    // Inline ring inside the body edge.
    if (inlineAmount > 0.3) {
        float inner = 1.0 - vf_dilated_alpha(uv, inlineAmount);
        float ringIn = clamp(bodyS.a - inner, 0.0, 1.0)
                     * step(0.5, bodyS.a);
        vec4 inl = fx_out(vec4(inlineColor.rgb, ringIn * 0.9));
        col = fx_composite(inl, col, 0.0);
    }
    // Glow.
    if (glowAmount > 0.5) {
        float gA = vf_dilated_alpha(uv, 34.0);
        col.rgb += glowColor.rgb * max(gA - bodyS.a, 0.0)
                 * glowAmount * 0.01 * 0.7;
        col.a = max(col.a, gA * glowAmount * 0.004);
    }
    col = mix(src, col, clamp(opacityAmount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=320,
))

# ==========================================================================
# 11. xCloner — cloner array
# ==========================================================================
PLUGINS.append(plug(
    "xcloner", "xCloner", "xcloner", "xCloner",
    "xCloner Clone",
    "Cloner array for the layer: grid, radial, linear, honeycomb and "
    "spiral layouts with per-clone offset, rotation, scale, opacity, "
    "hue, stagger animation and shadows.",
    [
        E("cloneMode", "Clone Mode",
          ["Grid", "Radial", "Linear", "Honeycomb", "Spiral"], 0),
        I("countX", "Count X / Radial Count", 3, 1, 24),
        I("countY", "Count Y", 3, 1, 8),
        F("spacingX", "Spacing X (px)", 330, -1600, 1600),
        F("spacingY", "Spacing Y (px)", 300, -1600, 1600),
        F("offsetX", "Offset X (px)", 0, -1200, 1200),
        F("offsetY", "Offset Y (px)", 0, -1200, 1200),
        P("centerPoint", "Array Centre", [0.5, 0.5]),
        F("cloneScale", "Clone Scale (%)", 46, 2, 300),
        F("scalePerClone", "Scale Step Per Clone (%)", 0, -60, 120),
        F("scaleRandom", "Scale Randomness (%)", 12, 0, 100),
        A("cloneRotation", "Clone Rotation"),
        F("rotationPerClone", "Rotation Step (deg)", 0, -180, 180),
        F("rotationRandom", "Rotation Randomness (deg)", 0, 0, 180),
        F("positionRandom", "Position Randomness (px)", 0, 0, 400),
        F("opacityPerClone", "Opacity Step Per Clone (%)", 0, -60, 60),
        F("opacityRandom", "Opacity Randomness (%)", 0, 0, 100),
        F("huePerClone", "Hue Step Per Clone (deg)", 0, -180, 180),
        F("saturationPerClone", "Saturation Step (%)", 0, -60, 120),
        C("tintColor", "Clone Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("radiusAmount", "Radial Radius (px)", 340, 0, 1600),
        A("startAngle", "Radial Start Angle"),
        F("arcAngle", "Radial Arc (deg)", 360, 10, 720),
        F("spiralTurns", "Spiral Turns", 2.0, 0.1, 8),
        B("faceCenter", "Face Centre (Radial)"),
        F("staggerAmount", "Stagger Animation (%)", 35, 0, 100),
        F("staggerSpeed", "Stagger Speed (Hz)", 0.7, 0, 6),
        F("waveAmount", "Wave Offset (px)", 0, 0, 400),
        F("waveFrequency", "Wave Frequency", 1.4, 0.1, 12),
        F("pulseCloneAmount", "Clone Pulse (%)", 0, 0, 100),
        F("animateRotationSpeed", "Array Rotation Speed (deg/s)", 0, -180, 180),
        F("depthScale", "Fake Depth Scale (%)", 0, 0, 100),
        B("showOriginal", "Show Original Underneath", True),
        F("shadowAmount", "Clone Shadow (%)", 30, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 12, -200, 200),
        F("shadowOffsetY", "Shadow Offset Y (px)", 16, -200, 200),
        E("cloneBlendMode", "Clone Blend Mode", BLEND_OPTS, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Wallpaper Grid", countX=6, countY=5, spacingX=300,
               spacingY=270, cloneScale=34, showOriginal=False),
        preset("Radial Burst", cloneMode=1, countX=12, radiusAmount=380,
               cloneScale=36, faceCenter=True, huePerClone=24),
        preset("Half Arc Fan", cloneMode=1, countX=9, arcAngle=180,
               startAngle=-90, radiusAmount=420, cloneScale=40,
               rotationPerClone=12),
        preset("Linear Echo Trail", cloneMode=2, countX=8,
               spacingX=150, spacingY=-70, cloneScale=72,
               opacityPerClone=-11, scalePerClone=-6),
        preset("Honeycomb Tiles", cloneMode=3, countX=6, countY=5,
               spacingX=290, spacingY=250, cloneScale=36),
        preset("Spiral Galaxy", cloneMode=4, countX=8, countY=8,
               spiralTurns=3.2, radiusAmount=460, cloneScale=30,
               huePerClone=16, animateRotationSpeed=14),
        preset("Stagger Wave", staggerAmount=90, staggerSpeed=1.3,
               waveAmount=70, countX=5, countY=4),
        preset("Random Scatter", positionRandom=130, rotationRandom=55,
               scaleRandom=60, opacityRandom=35, countX=6, countY=5,
               cloneScale=38),
        preset("Rainbow Clones", huePerClone=36, saturationPerClone=8,
               countX=6, countY=4, cloneScale=40),
        preset("Tinted Duotone Array", tintAmount=65,
               tintColor="#3AC6FF", countX=5, countY=5,
               gradeSaturation=70),
        preset("Depth Stack", depthScale=80, cloneMode=2, countX=7,
               spacingX=95, spacingY=60, scalePerClone=9,
               opacityPerClone=-8),
        preset("Pulsing Array", pulseCloneAmount=55, staggerAmount=70,
               staggerSpeed=1.6, countX=5, countY=5,
               bloomAmount=35, bloomThreshold=45),
        preset("Additive Light Clones", cloneBlendMode=1, countX=7,
               countY=6, cloneScale=42, showOriginal=False,
               gradeBrightness=82),
    ],
    [(1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    vec2 center = fx_px(centerPoint) + vec2(offsetX, offsetY);
    int mode = int(floor(cloneMode + 0.5));
    int nx = int(clamp(float(countX), 1.0, 8.0));
    int ny = int(clamp(float(countY), 1.0, 8.0));
    if (mode == 1) { nx = int(clamp(float(countX), 1.0, 24.0)); ny = 1; }
    if (mode == 2) { nx = int(clamp(float(countX), 1.0, 24.0)); ny = 1; }
    if (mode == 4) { nx = 8; ny = 8; }
    float arrayRot = animateRotationSpeed * 0.0174533 * aurea.time.x;
    vec4 acc = showOriginal > 0.5 ? src : vec4(0.0);
    float shadowAcc = 0.0;
    for (int iy = 0; iy < 8; ++iy) {
        if (iy >= ny) break;
        for (int ix = 0; ix < 24; ++ix) {
            if (ix >= nx) break;
            float idx = float(iy * 24 + ix);
            vec2 h = fx_hash2(vec2(idx * 1.61, float(seed) * 0.83));
            vec2 h2 = fx_hash2(vec2(idx * 2.87 + 3.0, float(seed) * 1.37));
            vec2 cPos;
            float stepIndex = idx;
            if (mode == 1) {
                float ang = startAngle
                          + (arcAngle * 0.0174533)
                          * (float(ix) / max(float(nx), 1.0));
                cPos = center + vec2(cos(ang), sin(ang)) * radiusAmount;
                stepIndex = float(ix);
            } else if (mode == 2) {
                cPos = center + vec2(float(ix) - float(nx - 1) * 0.5, 0.0)
                     * vec2(spacingX, spacingY)
                     + vec2(0.0, float(ix) * spacingY * 0.35);
                stepIndex = float(ix);
            } else if (mode == 4) {
                float total = 64.0;
                float tt = idx / total;
                float ang = tt * spiralTurns * 6.2831853 + startAngle;
                cPos = center + vec2(cos(ang), sin(ang))
                     * radiusAmount * (0.18 + 0.82 * tt);
                stepIndex = idx * 0.25;
            } else {
                vec2 grid = vec2(float(ix) - float(nx - 1) * 0.5,
                                 float(iy) - float(ny - 1) * 0.5);
                cPos = center + grid * vec2(spacingX, spacingY);
                if (mode == 3 && mod(float(iy), 2.0) > 0.5) {
                    cPos.x += spacingX * 0.5;
                }
                stepIndex = float(ix + iy);
            }
            cPos = center + fx_rot(cPos - center, arrayRot);
            cPos += (h - 0.5) * positionRandom * 2.0;
            // Stagger + wave animation.
            float stagger = sin(aurea.time.x * staggerSpeed * 6.2831853
                                - stepIndex * 0.85)
                          * staggerAmount * 0.01;
            cPos.y += stagger * 46.0;
            cPos.x += sin(stepIndex * waveFrequency
                          + aurea.time.x * 2.2) * waveAmount;
            float depthK = 1.0 - depthScale * 0.01
                         * clamp(stepIndex / 14.0, 0.0, 1.0) * 0.55;
            float pulse = 1.0 + pulseCloneAmount * 0.01 * 0.4
                        * sin(aurea.time.x * staggerSpeed * 6.2831853
                              - stepIndex * 0.7);
            float scale = max(cloneScale * 0.01
                        * (1.0 + scalePerClone * 0.01 * stepIndex)
                        * (1.0 + (h2.x - 0.5) * scaleRandom * 0.02)
                        * depthK * pulse, 0.02);
            float rot = cloneRotation
                      + rotationPerClone * 0.0174533 * stepIndex
                      + (h2.y - 0.5) * rotationRandom * 0.0174533 * 2.0;
            if (mode == 1 && faceCenter > 0.5) {
                vec2 toC = center - cPos;
                rot += atan(toC.y, toC.x) + 1.5707963;
            }
            // Inverse-map pixel into clone space, sample the layer.
            vec2 local = fx_rot(px - cPos, -rot) / scale;
            vec2 sUv = fx_uv(fx_px(centerPoint) + local);
            if (sUv.x < -0.05 || sUv.x > 1.05
                || sUv.y < -0.05 || sUv.y > 1.05) continue;
            vec4 clone = fx_src(sUv);
            if (clone.a <= 0.002) continue;
            vec4 cS = fx_straight(clone);
            if (abs(huePerClone) > 0.01) {
                cS.rgb = ob_hue(cS.rgb,
                                huePerClone * 0.0174533 * stepIndex);
            }
            cS.rgb = ob_sat(cS.rgb,
                            1.0 + saturationPerClone * 0.01 * stepIndex);
            cS.rgb = mix(cS.rgb, tintColor.rgb * fx_luma(cS.rgb) * 1.6,
                         tintAmount * 0.01);
            float alpha = clamp(clone.a
                          * (1.0 + opacityPerClone * 0.01 * stepIndex)
                          * (1.0 - h.x * opacityRandom * 0.01),
                          0.0, 1.0);
            vec4 top = fx_out(vec4(max(cS.rgb, vec3(0.0)), alpha));
            acc = fx_composite(top, acc, ob_blend_mode(cloneBlendMode));
            if (shadowAmount > 0.5) {
                vec2 sLocal = fx_rot(px - cPos
                              - vec2(shadowOffsetX, shadowOffsetY),
                              -rot) / scale;
                vec2 shUv = fx_uv(fx_px(centerPoint) + sLocal);
                shadowAcc = max(shadowAcc, fx_src(shUv).a * alpha);
            }
        }
    }
    if (shadowAmount > 0.5 && showOriginal < 0.5) {
        acc.rgb *= 1.0 - shadowAcc * shadowAmount * 0.01 * 0.45
                 * (1.0 - clamp(acc.a, 0.0, 1.0));
    }
    vec4 col = mix(src, acc, clamp(amount * 0.01, 0.0, 1.0));
    col = mix(col, src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return col;
}
""")],
    margin=640,
))


# ---- writer --------------------------------------------------------------
def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the "
          f"{p['vendor_disp']} tool \"{p['name']}\" for AUREA, written "
          f"from scratch. Not affiliated with or endorsed by "
          f"{p['vendor_disp']}.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da {p['vendor_disp']} para o AUREA, escrito "
          f"do zero. Sem vinculo com a {p['vendor_disp']}.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(body for _, body in p["passes"]) + OWN_FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32, q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for pr in p["presets"]:
        assert pr["set"], (p["slug"], pr["name"], "empty preset set")
        for key, val in pr["set"].items():
            assert key in by_id, (p["slug"], pr["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], key)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (p["slug"], key)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def main():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = ROOT / "plugins" / p["slug"]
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
            body = OWN_COMMON.rstrip() + "\n" + body.strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 ob_effect_main(vec2 uv)")
                body = body.rstrip() + "\n" + OWN_FINISH
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/other_b.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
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
              f"{len(p['presets'])} presets, {n} pass(es), "
              f"margin {p['margin']}")


if __name__ == "__main__":
    main()
