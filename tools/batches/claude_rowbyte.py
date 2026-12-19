#!/usr/bin/env python3
"""Rebuild Claude's Rowbyte bundle (claude-src/Rowbyte_Plugins_Bundle) in place.

15 plugins: Plexus, Aura, Stipple, Fast Bokeh Pro, the TV Distortion
Bundle five (Bad TV, Data Glitch, TVPixel, Dot Pixels, Separate RGB) and
the Buena Depth Cue six (Atmosphere, Camera Mapper, Depth, Falloff
Lighting, Rack Focus, Flipside). Research: docs/research/claude_rowbyte.md.
Original controls first in original order, promo-look defaults, generic
finishing section (other_b_common.COMMON_PARAMS) last with neutral defaults.
"""
import json
import re
from pathlib import Path

from other_b_common import (F, I, B, E, C, P, A, COMMON_PARAMS, OWN_COMMON,
                            OWN_FINISH, SHARED, preset)  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "Rowbyte_Plugins_Bundle"
VERSION = "2.0.0"
RESERVED = {"distance", "smooth", "texture", "filter", "sample", "input",
            "output", "time", "color", "normal", "point", "gradient",
            "curve", "layer", "image", "position", "offset", "scale"}


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def G(i, label):
    return {"id": i, "type": "gradient", "label": label}


def plug(slug, name, category, summary, params, presets, passes, margin,
         uses=None):
    """passes = [(scale, target_or_None, inputs_dict_or_None, body)].
    Last body defines vec4 aurea_main(vec2 uv) returning the effect result
    (premultiplied); finishing is wrapped around it."""
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=all_params, presets=presets, passes=passes,
                margin=margin, uses=uses)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the Rowbyte tool "
          f"\"{p['name']}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Rowbyte.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da Rowbyte para o AUREA, escrito do zero. "
          f"Sem vinculo com a Rowbyte.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    assert len(p["name"]) <= 64, p["name"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    assert "seed" in ids, (p["slug"], "missing seed param")
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(b for _, _, _, b in p["passes"]) + OWN_FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert q["id"] not in RESERVED, q
        assert not q["id"].startswith(("aurea", "gl_")), q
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


def write_plugins(PLUGINS):
    for p in PLUGINS:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
            old.unlink()
        passes = []
        n = len(p["passes"])
        for i, (scale, target, inputs, body) in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if scale != 1.0:
                entry["scale"] = scale
            if inputs:
                entry["inputs"] = inputs
            if target:
                entry["target"] = target
            passes.append(entry)
            body = OWN_COMMON.rstrip() + "\n" + body.strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 ob_effect_main(vec2 uv)")
                body = body.rstrip() + "\n" + OWN_FINISH
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_rowbyte.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.rbfx.{p['slug']}",
            "version": VERSION,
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


def pr13(*items):
    """Default + 13 named presets."""
    assert len(items) == 13, len(items)
    return [preset("Default")] + [preset(n, **kw) for n, kw in items]


# ---- shared GLSL snippets -------------------------------------------------
# Depth block: params depthSource/depthLayer/depthChannel/invertDepth/
# mapBlack/mapWhite/layerDistance/radialCentre/depthGamma/depthSmooth.
# rb_depth() returns a camera distance in px-like units (white = far in
# the map unless inverted). Falls back to layer luminance when no depth
# layer is connected, so defaults work with zero setup.
DEPTH_PARAMS = [
    E("depthSource", "Depth From",
      ["Depth Map Layer", "Layer Luminance", "Layer Alpha",
       "Ground Plane", "Radial", "Vertical Gradient"], 0),
    L("depthLayer", "Depth Map Layer"),
    E("depthChannel", "Depth Channel",
      ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    B("invertDepth", "Invert Depth Map (white = near)", False),
    F("mapBlack", "Map Black Distance", 0, -2000, 4000),
    F("mapWhite", "Map White Distance", 2000, -2000, 6000),
    F("layerDistance", "Layer Distance (flat depth)", 1000, 0, 6000),
    P("radialCentre", "Radial Centre", [0.5, 0.5]),
    F("depthGamma", "Depth Gamma", 1.0, 0.2, 3),
    F("depthSmooth", "Depth Smoothing (px)", 2, 0, 64),
]

RB_DEPTH = r"""
float rb_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r;
    if (q_m == 2) return q_c.g;
    if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(fx_straight(q_c).rgb);
}
float rb_depth_raw(vec2 q_uv) {
    int q_m = int(floor(depthSource + 0.5));
    float q_v;
    if (q_m == 0 && depthLayer_connected) {
        vec4 q_c = textureLod(depthLayer, q_uv, 0.0);
        if (depthSmooth > 0.5) {
            vec2 q_o = fx_uv(vec2(depthSmooth));
            q_c = (q_c + textureLod(depthLayer, q_uv + vec2(q_o.x, 0.0), 0.0)
                   + textureLod(depthLayer, q_uv - vec2(q_o.x, 0.0), 0.0)
                   + textureLod(depthLayer, q_uv + vec2(0.0, q_o.y), 0.0)
                   + textureLod(depthLayer, q_uv - vec2(0.0, q_o.y), 0.0)) * 0.2;
        }
        q_v = rb_chan(q_c, depthChannel);
    } else if (q_m == 2) {
        q_v = fx_src(q_uv).a;
    } else if (q_m == 3) {
        q_v = pow(clamp(1.0 - q_uv.y, 0.0, 1.0), 1.6);
    } else if (q_m == 4) {
        vec2 q_d = (q_uv - radialCentre) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_v = clamp(length(q_d) * 1.6, 0.0, 1.0);
    } else if (q_m == 5) {
        q_v = clamp(q_uv.y, 0.0, 1.0);
    } else {
        q_v = fx_luma(fx_straight(fx_src(q_uv)).rgb);
    }
    if (invertDepth > 0.5) q_v = 1.0 - q_v;
    q_v = pow(clamp(q_v, 0.0, 1.0), depthGamma);
    return mix(mapBlack, mapWhite, q_v);
}
float rb_depth(vec2 q_uv) {
    int q_m = int(floor(depthSource + 0.5));
    if (q_m == 0 && !depthLayer_connected) {
        // No map connected: blend luminance relief around the flat layer
        // distance so the effect still reads immediately.
        float q_v = fx_luma(fx_straight(fx_src(q_uv)).rgb);
        if (invertDepth > 0.5) q_v = 1.0 - q_v;
        q_v = pow(clamp(q_v, 0.0, 1.0), depthGamma);
        return layerDistance + (q_v - 0.5) * (mapWhite - mapBlack);
    }
    return rb_depth_raw(q_uv);
}
"""

# Iris/polygon radius factor for bokeh gathers. q_ang in radians.
RB_IRIS = r"""
float rb_iris(float q_ang, float q_shape, float q_sides, float q_curve) {
    int q_m = int(floor(q_shape + 0.5));
    if (q_m == 0) return 0.72;              // Gaussian-ish falloff handled by weights
    if (q_m == 1) return 1.0;               // Spherical
    float q_n = max(q_sides, 3.0);
    float q_sec = 6.2831853 / q_n;
    float q_a = mod(q_ang, q_sec) - q_sec * 0.5;
    float q_poly = cos(q_sec * 0.5) / max(cos(q_a), 0.2);
    return mix(q_poly, 1.0, clamp(q_curve, 0.0, 1.0));
}
float rb_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a;
    vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
"""

# ---- Atmosphere -----------------------------------------------------------
ATMOSPHERE = plug(
    "atmosphere", "Atmosphere", "Rowbyte Buena Depth Cue",
    "Depth-based haze and fog: layers fade into a coloured atmosphere "
    "between start and end depth, with height fog, drifting turbulence and "
    "light scattering. Depth comes from a map layer or the image itself, "
    "not AE 3D layer positions.",
    [
        C("fogColor", "Color", "#DCE8F2"),
        F("startDepth", "Start Depth", 250, -2000, 6000),
        F("endDepth", "End Depth", 1900, -2000, 8000),
        F("inputGamma", "Input Gamma", 1.0, 0.2, 3),
        E("densityCurve", "Density Curve",
          ["Linear", "Exponential", "Exponential Squared", "Smooth"], 3),
        F("fogDensity", "Density (%)", 100, 0, 300),
        F("maxFog", "Maximum Fog (%)", 88, 0, 100),
        B("reverseFog", "Reverse (fog in foreground)", False),
    ] + DEPTH_PARAMS + [
        F("heightFog", "Height Fog (%)", 0, 0, 100),
        F("heightTop", "Height Fog Top (%)", 35, 0, 100),
        F("heightBottom", "Height Fog Bottom (%)", 100, 0, 100),
        F("turbulence", "Turbulence (%)", 18, 0, 100),
        F("turbScale", "Turbulence Scale (px)", 220, 16, 1200),
        F("windX", "Wind X (px/s)", 6, -200, 200),
        F("windY", "Wind Y (px/s)", 0, -200, 200),
        F("scattering", "Light Scattering (%)", 35, 0, 300),
        F("scatterThresh", "Scattering Threshold (%)", 55, 0, 100),
        F("scatterRadius", "Scattering Radius (px)", 48, 0, 300),
        F("desatDistance", "Desaturate With Distance (%)", 25, 0, 100),
        C("fogColorFar", "Far Fog Color", "#B9C9DE"),
        F("farColorMix", "Far Color Mix (%)", 40, 0, 100),
        B("fillTransparent", "Fill Transparent Areas With Fog", False),
        F("seed", "Random Seed", 7, 0, 999),
    ],
    pr13(
        ("Morning Haze", dict(fogColor="#E8EEF4", startDepth=500, endDepth=2600,
                              maxFog=70, scattering=20, turbulence=10)),
        ("Thick Fog Bank", dict(startDepth=80, endDepth=900, maxFog=100,
                                fogDensity=160, heightFog=45, turbulence=35)),
        ("Golden Smog", dict(fogColor="#E8B06A", fogColorFar="#C96A3A",
                             farColorMix=80, startDepth=300, endDepth=1700,
                             scattering=70, desatDistance=10)),
        ("Blue Distance", dict(fogColor="#7FA6D9", fogColorFar="#4A6FA5",
                               farColorMix=85, desatDistance=60,
                               startDepth=200, endDepth=1500)),
        ("Ground Mist", dict(heightFog=90, heightTop=55, heightBottom=100,
                             startDepth=600, endDepth=2400, windX=18,
                             turbulence=30)),
        ("Storm Front", dict(fogColor="#5A6570", fogColorFar="#39424C",
                             farColorMix=70, turbulence=65, windX=55,
                             maxFog=95, scattering=10)),
        ("Desert Heat Haze", dict(fogColor="#F2D8A8", startDepth=700,
                                  endDepth=3000, maxFog=55, turbulence=45,
                                  turbScale=90, windX=25)),
        ("Night Fog Glow", dict(fogColor="#2A3648", fogColorFar="#16202E",
                                farColorMix=75, scattering=160,
                                scatterThresh=35, scatterRadius=90)),
        ("Foreground Veil", dict(reverseFog=True, startDepth=200,
                                 endDepth=1400, maxFog=65, turbulence=25)),
        ("Exponential Deep", dict(densityCurve=2, startDepth=0,
                                  endDepth=2200, fogDensity=130)),
        ("Studio Backdrop", dict(depthSource=4, startDepth=300,
                                 endDepth=1600, fogColor="#C9D4E2",
                                 maxFog=75, turbulence=0)),
        ("Ground Plane Valley", dict(depthSource=3, startDepth=200,
                                     endDepth=1800, heightFog=35,
                                     fogColor="#D8E4DA")),
        ("Scattering Sunbreak", dict(scattering=220, scatterThresh=30,
                                     scatterRadius=140, startDepth=400,
                                     endDepth=2000, fogColor="#F4E9D2")),
    ),
    [
        (0.25, "fxa", None, RB_DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_src(uv);
    float q_th = scatterThresh * 0.01;
    return fx_bright(q_c, q_th, 0.3);
}
"""),
        (1.0, None, {"fxa": "fxa"}, RB_DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    q_st.rgb = pow(max(q_st.rgb, vec3(0.0)), vec3(inputGamma));
    float q_d = rb_depth(uv);
    float q_f = clamp((q_d - startDepth) / max(endDepth - startDepth, 1.0), 0.0, 1.0);
    int q_cm = int(floor(densityCurve + 0.5));
    if (q_cm == 1) q_f = 1.0 - exp(-2.4 * q_f);
    else if (q_cm == 2) q_f = 1.0 - exp(-2.8 * q_f * q_f);
    else if (q_cm == 3) q_f = q_f * q_f * (3.0 - 2.0 * q_f);
    if (reverseFog > 0.5) q_f = 1.0 - q_f;
    float q_h = smoothstep(heightTop * 0.01, max(heightBottom * 0.01, heightTop * 0.01 + 0.01), uv.y);
    q_f = clamp(q_f + q_h * (heightFog * 0.01) * (1.0 - q_f), 0.0, 1.0);
    if (turbulence > 0.5) {
        vec2 q_p = (fx_px(uv) - vec2(windX, windY) * aurea.time.x)
                 / max(turbScale, 8.0) + seed * 0.37;
        float q_n = fx_fbm(q_p, 4);
        q_f = clamp(q_f + (q_n - 0.5) * (turbulence * 0.01) * 1.4 * q_f, 0.0, 1.0);
    }
    q_f *= clamp(fogDensity * 0.01, 0.0, 3.0);
    q_f = clamp(q_f, 0.0, 1.0) * (maxFog * 0.01);
    vec3 q_fog = mix(fogColor.rgb, fogColorFar.rgb,
                     clamp(q_f * (farColorMix * 0.01) * 1.6, 0.0, 1.0));
    vec3 q_desat = ob_sat(q_st.rgb, 1.0 - (desatDistance * 0.01) * q_f);
    vec3 q_col = mix(q_desat, q_fog, q_f);
    if (scattering > 0.5) {
        vec4 q_glow = fx_blur_tex(fxa, uv, scatterRadius, 24);
        q_col += q_glow.rgb * (scattering * 0.01) * (0.25 + 0.75 * q_f);
    }
    float q_a = q_src.a;
    if (fillTransparent > 0.5) q_a = max(q_a, q_f);
    return fx_out(vec4(q_col, q_a));
}
"""),
    ],
    margin=64)

# ---- Aura -----------------------------------------------------------------
AURA = plug(
    "aura", "Aura", "Rowbyte Generate",
    "Procedural radio waves in 2.5D: polygon or star waves are born at a "
    "producer point, expand, spin and fade over their lifespan, rendered "
    "as lines, bands, surface or dots with gradient colour and turbulent "
    "noise. No AE 3D layers or camera.",
    [
        P("producerPoint", "Point Location", [0.5, 0.5]),
        F("frequency", "Frequency (waves/s)", 2.5, 0, 40),
        F("timeFactor", "Time Factor", 1.0, 0, 4),
        I("sides", "Polygon Sides", 64, 3, 128),
        B("starShape", "Star", False),
        F("starDepth", "Star Depth (%)", 35, 0, 95),
        F("evenCurvature", "Even Curvature (%)", 60, 0, 100),
        F("oddCurvature", "Odd Curvature (%)", 60, 0, 100),
        E("renderMode", "Render Mode", ["Line", "Bands", "Surface", "Dots"], 0),
        I("numDots", "Num of Dots", 90, 3, 720),
        F("startSize", "Start Size (px)", 12, 0, 2000),
        F("endSize", "End Size (px)", 430, 0, 4000),
        F("scaleCurve", "Scale Over Time (curve)", 1.0, 0.2, 3),
        F("lifespan", "Lifespan (s)", 3.2, 0.1, 30),
        C("waveColor", "Color", "#7FD4FF"),
        B("gradientOverTime", "Color Gradient Over Time", True),
        G("waveGradient", "Color Gradient"),
        L("colorMapLayer", "Color Map Layer"),
        B("useColorMap", "Use Color Map", False),
        E("gradientPosition", "Gradient Position",
          ["Age of Each Wave", "Relative to Age of All Waves"], 0),
        F("waveOpacity", "Opacity (%)", 85, 0, 100),
        F("velocity", "Velocity (px/s)", 0, -600, 600),
        A("velocityAngle", "Velocity Direction", 0),
        A("orientation", "Orientation (rotation)", 0),
        F("tiltX", "Orientation Tilt X (%)", 0, 0, 92),
        F("spin", "Spin (deg/s)", 6, -360, 360),
        F("thicknessStart", "Thickness Start (px)", 2.5, 0, 80),
        F("thicknessEnd", "Thickness End (px)", 1.2, 0, 80),
        F("curviness", "Curviness (%)", 0, 0, 100),
        F("fadeIn", "Fade In (s)", 0.35, 0, 10),
        F("fadeOut", "Fade Out (s)", 0.9, 0, 10),
        F("noiseStartAmp", "Noise Start Amplitude (px)", 0, 0, 300),
        F("noiseEndAmp", "Noise End Amplitude (px)", 26, 0, 600),
        F("noiseComplexity", "Noise Complexity", 2.2, 0.1, 12),
        F("noiseVariation", "Noise Variation (%)", 55, 0, 100),
        F("noiseEvolution", "Noise Evolution Rate", 0.35, 0, 4),
        I("noiseOctaves", "Noise Octaves", 3, 1, 6),
        F("dofFactor", "Depth of Field Factor (px)", 0, 0, 60),
        F("nearFade", "Near Fade (px)", 0, 0, 1000),
        F("farFade", "Far Fade (px)", 900, 0, 4000),
        E("compositeMode", "Composite",
          ["Add Over Layer", "Normal Over Layer", "Screen Over Layer",
           "Replace Layer"], 0),
        C("bgColor", "Background Color", "#05070D"),
        F("seed", "Noise Seed", 11, 0, 999),
    ],
    pr13(
        ("Sonar Rings", dict(sides=64, frequency=1.2, lifespan=4,
                             endSize=520, waveColor="#54E0C8",
                             gradientOverTime=False, noiseEndAmp=0,
                             thicknessStart=3, thicknessEnd=1)),
        ("Hexagon Pulse", dict(sides=6, evenCurvature=0, oddCurvature=0,
                               frequency=2, endSize=460, spin=14,
                               waveColor="#FFB84D", gradientOverTime=False)),
        ("Star Burst Bands", dict(sides=9, starShape=True, starDepth=55,
                                  renderMode=1, frequency=3, lifespan=2.4,
                                  endSize=480, spin=-20)),
        ("Dot Orbitals", dict(renderMode=3, numDots=140, frequency=1.6,
                              endSize=500, thicknessStart=5,
                              thicknessEnd=3, spin=10)),
        ("Surface Bloom", dict(renderMode=2, frequency=1, lifespan=5,
                               endSize=560, waveOpacity=55,
                               noiseEndAmp=60)),
        ("Triangle Tunnel", dict(sides=3, evenCurvature=8, oddCurvature=8,
                                 frequency=4, lifespan=2, endSize=620,
                                 tiltX=38, spin=24)),
        ("Square Waves", dict(sides=4, evenCurvature=0, oddCurvature=0,
                              orientation=45, frequency=2.2, endSize=480,
                              waveColor="#B18CFF", gradientOverTime=False)),
        ("High Frequency Field", dict(frequency=14, lifespan=1.6,
                                      endSize=420, thicknessStart=1.2,
                                      thicknessEnd=0.6, waveOpacity=60,
                                      noiseEndAmp=14)),
        ("Slow Nebula Rings", dict(frequency=0.5, lifespan=9, endSize=700,
                                   noiseEndAmp=120, noiseComplexity=1.4,
                                   thicknessStart=7, thicknessEnd=3, bloomAmount=90)),
        ("Drifting Producer", dict(velocity=55, velocityAngle=90,
                                   frequency=3, lifespan=3, endSize=380)),
        ("Tilted Disc", dict(tiltX=68, frequency=2.4, endSize=560,
                             spin=18, thicknessStart=3)),
        ("Mono Ink Waves", dict(waveColor="#111111", gradientOverTime=False,
                                compositeMode=1, bgColor="#F4F1EA", noiseEndAmp=8)),
        ("Curvy Mask Waves", dict(curviness=70, sides=7, starShape=True,
                                  starDepth=30, evenCurvature=85,
                                  oddCurvature=20, frequency=2,
                                  noiseEndAmp=40)),
    ),
    [(1.0, None, None, r"""
float rb_poly_radius(float q_ang) {
    float q_n = max(float(sides), 3.0);
    float q_sec = 6.2831853 / q_n;
    float q_a = mod(q_ang, q_sec);
    float q_poly = cos(q_sec * 0.5) / max(cos(q_a - q_sec * 0.5), 0.15);
    float q_curv = (mod(floor(q_ang / q_sec), 2.0) < 0.5)
        ? evenCurvature : oddCurvature;
    float q_r = mix(q_poly, 1.0, clamp(q_curv * 0.01, 0.0, 1.0));
    if (starShape > 0.5) {
        float q_tri = abs(fract(q_ang / q_sec) - 0.5) * 2.0;
        q_r *= 1.0 - (starDepth * 0.01) * q_tri;
    }
    q_r *= 1.0 + (curviness * 0.01) * 0.35
         * sin(q_ang * 3.0 + seed) * sin(q_ang * 5.0 - seed * 1.7);
    return max(q_r, 0.05);
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x * timeFactor;
    vec2 q_p = fx_px(uv - producerPoint);
    q_p = fx_rot(q_p, -orientation);
    q_p.y /= max(1.0 - tiltX * 0.01, 0.08);
    float q_ang0 = atan(q_p.y, q_p.x);
    float q_rad = length(q_p);
    // First estimate of wave age from radius, then refine with spin/noise.
    float q_size0 = max(endSize - startSize, 1.0);
    float q_u = clamp((q_rad / rb_poly_radius(q_ang0)
                       - startSize) / q_size0, 0.0, 1.0);
    q_u = pow(q_u, 1.0 / max(scaleCurve, 0.05));
    float q_age = q_u * lifespan;
    float q_spin = radians(spin) * q_u * lifespan;
    float q_ang = q_ang0 - q_spin;
    vec2 q_vel = fx_dir(velocityAngle) * velocity * q_age;
    vec2 q_p2 = q_p - q_vel;
    q_rad = length(q_p2);
    float q_shape = rb_poly_radius(q_ang);
    float q_eff = q_rad / q_shape;
    float q_amp = mix(noiseStartAmp, noiseEndAmp, q_u);
    if (q_amp > 0.01) {
        float q_wave_id = floor(q_t * frequency - q_u * lifespan * frequency);
        vec2 q_np = vec2(cos(q_ang), sin(q_ang)) * noiseComplexity
                                    + vec2(seed * 0.61, q_wave_id * (noiseVariation * 0.01) * 3.1)
                  + q_t * noiseEvolution;
        q_eff += (fx_fbm(q_np, int(noiseOctaves)) - 0.5) * 2.0 * q_amp;
    }
    q_u = clamp((q_eff - startSize) / q_size0, 0.0, 1.0);
    q_u = pow(q_u, 1.0 / max(scaleCurve, 0.05));
    q_age = q_u * lifespan;
    float q_phase = q_t * frequency - q_u * lifespan * frequency;
    float q_frac = fract(q_phase);
    float q_du = min(q_frac, 1.0 - q_frac) / max(lifespan * frequency, 0.001);
    float q_dist_px = q_du * q_size0 * scaleCurve;
    float q_thick = mix(thicknessStart, thicknessEnd, q_u);
    float q_soft = 1.0 + dofFactor * q_u;
    int q_mode = int(floor(renderMode + 0.5));
    float q_mask = 0.0;
    if (q_mode == 0) {
        q_mask = 1.0 - smoothstep(q_thick * 0.5, q_thick * 0.5 + q_soft, q_dist_px);
        q_mask += 0.16
                * exp(-q_dist_px / max(q_thick * 3.0 + 2.0, 1.0));
    } else if (q_mode == 1) {
        float q_band = step(0.5, fract(q_phase * 0.5));
        q_mask = q_band * smoothstep(0.0, 0.06, q_frac)
               * (1.0 - smoothstep(0.94, 1.0, q_frac));
        q_mask *= 0.85;
    } else if (q_mode == 2) {
        q_mask = (1.0 - q_u * 0.75) * step(q_eff, endSize);
        q_mask *= 0.55 + 0.45 * sin(q_phase * 6.2831853);
    } else {
        float q_dot_ang = 6.2831853 / max(float(numDots), 1.0);
        float q_da = abs(mod(q_ang + q_dot_ang * 0.5, q_dot_ang) - q_dot_ang * 0.5);
        float q_arc = q_da * max(q_rad, 1.0);
        float q_dd = sqrt(q_dist_px * q_dist_px + q_arc * q_arc);
        q_mask = 1.0 - smoothstep(q_thick, q_thick + q_soft, q_dd);
        q_mask += 0.14 * exp(-q_dd / max(q_thick * 2.5, 1.0));
    }
    float q_fade = smoothstep(0.0, max(fadeIn, 0.001), q_age)
                 * (1.0 - smoothstep(lifespan - fadeOut, lifespan, q_age));
    q_fade *= smoothstep(nearFade, nearFade + 60.0, q_eff);
    q_fade *= 1.0 - smoothstep(farFade, farFade + 160.0, q_eff);
    q_mask *= q_fade * (waveOpacity * 0.01);
    q_mask *= step(q_eff, endSize + q_thick + 4.0);
    float q_gt = q_u;
    if (gradientPosition > 0.5) q_gt = clamp(q_frac, 0.0, 1.0);
    vec3 q_col = waveColor.rgb;
    if (useColorMap > 0.5 && colorMapLayer_connected) {
        q_col = fx_straight(textureLod(colorMapLayer, vec2(q_gt, 0.5), 0.0)).rgb;
    } else if (gradientOverTime > 0.5) {
        q_col = fx_straight(waveGradient(q_gt)).rgb;
    }
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_bg = q_st.rgb;
    float q_bg_a = q_src.a;
    int q_cm = int(floor(compositeMode + 0.5));
    vec3 q_out;
    float q_a;
    if (q_cm == 3) {
        q_out = mix(bgColor.rgb, q_col, clamp(q_mask, 0.0, 1.0));
        q_a = clamp(q_mask, 0.0, 1.0);
    } else if (q_cm == 1) {
        q_out = mix(q_bg, q_col, clamp(q_mask, 0.0, 1.0));
        q_a = max(q_bg_a, clamp(q_mask, 0.0, 1.0));
    } else if (q_cm == 2) {
        q_out = q_bg + q_col * q_mask - q_bg * q_col * q_mask;
        q_a = max(q_bg_a, clamp(q_mask, 0.0, 1.0));
    } else {
        q_out = q_bg + q_col * q_mask;
        q_a = max(q_bg_a, clamp(q_mask, 0.0, 1.0));
    }
    return fx_out(vec4(q_out, q_a));
}
""")],
    margin=160)

# ---- Bad TV ---------------------------------------------------------------
BAD_TV = plug(
    "bad-tv", "Bad TV", "Rowbyte Stylize",
    "Realistic analog TV distortion generated procedurally: vertical and "
    "horizontal sync offsets, thick and fine distortion, varied scan lines "
    "and manual time control, plus ghosting, static and colour bleed.",
    [
        F("vertSync", "Vertical Sync Offset (%)", 35, 0, 100),
        F("horizSync", "Horizontal Sync (px)", 14, 0, 300),
        F("thickDistort", "Thick Distortion (px)", 16, 0, 300),
        F("fineDistort", "Fine Distortion (px)", 4, 0, 80),
        F("scanlineThick", "Scan Line Thickness (px)", 3, 1, 32),
        F("scanlineAmount", "Scan Lines (%)", 32, 0, 100),
        B("manualTime", "Manual Time Control", False),
        F("manualTimeVal", "Manual Time (s)", 0, 0, 600),
        F("speed", "Distortion Speed", 1.0, 0, 8),
        F("rollSpeed", "Roll Speed (frames/s)", 0.35, -4, 4),
        F("rollBarHeight", "Roll Bar Height (px)", 46, 0, 400),
        F("rollBarDark", "Roll Bar Darkness (%)", 55, 0, 100),
        F("syncWobble", "Sync Wobble (px)", 5, 0, 80),
        F("wobbleFreq", "Wobble Frequency", 3.5, 0.1, 40),
        F("thickFreq", "Thick Distortion Frequency", 2.2, 0.1, 30),
        F("tearAmount", "Horizontal Tears (%)", 30, 0, 100),
        F("tearHeight", "Tear Height (px)", 9, 1, 120),
        F("rgbOffset", "RGB Offset (px)", 2.5, 0, 60),
        F("ghosting", "Ghosting (%)", 22, 0, 100),
        F("ghostOffset", "Ghost Offset (px)", 18, -300, 300),
        F("colorBleed", "Colour Bleed (px)", 3, 0, 60),
        F("staticAmount", "Static (%)", 10, 0, 100),
        F("staticSize", "Static Size (px)", 2, 0.5, 16),
        F("interference", "Interference Bars (%)", 14, 0, 100),
        F("interfFreq", "Interference Frequency", 9, 0.5, 60),
        F("flicker", "Flicker (%)", 8, 0, 100),
        F("curvature", "Screen Curvature (%)", 0, 0, 60),
        F("desaturate", "Desaturate (%)", 8, 0, 100),
        F("brightness", "Brightness (%)", 102, 0, 300),
        F("contrast", "Contrast (%)", 104, 0, 300),
        B("keepAlpha", "Keep Layer Alpha", True),
        F("seed", "Random Seed", 5, 0, 999),
    ],
    pr13(
        ("Poor Reception", dict(vertSync=55, thickDistort=26, staticAmount=24,
                                ghosting=35, scanlineAmount=40)),
        ("VCR Tracking", dict(rollSpeed=0.8, rollBarHeight=90,
                              rollBarDark=80, thickDistort=10,
                              colorBleed=7, rgbOffset=4)),
        ("DV Tape", dict(scanlineThick=6, scanlineAmount=55, fineDistort=8,
                         tearAmount=55, desaturate=20)),
        ("Gentle Wobble", dict(vertSync=10, thickDistort=5, fineDistort=1.5,
                               staticAmount=3, scanlineAmount=18, flicker=3)),
        ("Signal Lost", dict(vertSync=100, thickDistort=70, fineDistort=18,
                             staticAmount=55, horizSync=60, tearAmount=85)),
        ("Rolling Frame", dict(rollSpeed=1.6, vertSync=80, rollBarDark=90,
                               rollBarHeight=70)),
        ("Ghost Channel", dict(ghosting=65, ghostOffset=42, rgbOffset=5,
                               thickDistort=8)),
        ("CRT Curved", dict(curvature=32, scanlineAmount=45,
                            scanlineThick=2, brightness=108)),
        ("Interference Storm", dict(interference=60, interfFreq=16,
                                    staticAmount=30, flicker=25)),
        ("Frozen Manual Frame", dict(manualTime=True, manualTimeVal=1.37,
                                     thickDistort=30, vertSync=60)),
        ("Mono Broadcast", dict(desaturate=100, contrast=118, staticAmount=18,
                                scanlineAmount=38)),
        ("Tape Wrinkle", dict(thickDistort=38, thickFreq=5.5, wobbleFreq=9,
                              syncWobble=12, colorBleed=9)),
        ("Late Night Static", dict(staticAmount=42, brightness=82,
                                   desaturate=45, flicker=18,
                                   ghosting=40)),
    ),
    [(1.0, None, None, r"""
vec4 aurea_main(vec2 uv) {
    float q_t = (manualTime > 0.5 ? manualTimeVal : aurea.time.x) * speed;
    vec2 q_px = fx_px(uv);
    vec2 q_c = uv - vec2(0.5);
    vec2 q_wuv = uv + q_c * dot(q_c, q_c) * (curvature * 0.01) * 0.9;
    // Vertical roll with blanking bar.
    float q_roll = fract(q_t * rollSpeed + seed * 0.173);
    float q_y = q_wuv.y + (q_roll - 0.5) * (vertSync * 0.01) * 0.55;
    float q_bar_d = abs(fract(q_wuv.y + q_roll) - 0.5);
    float q_bar = smoothstep(rollBarHeight * 0.5, 0.0,
                             q_bar_d * aurea.region.w);
    // Thick + fine horizontal distortion (band noise over y and time).
    float q_thick = (fx_fbm(vec2(q_wuv.y * thickFreq, q_t * 0.7 + seed), 3) - 0.5)
                  * 2.0 * thickDistort;
    float q_fine = (fx_hash(vec2(floor(q_px.y / max(scanlineThick, 1.0)),
                                 floor(q_t * 24.0) + seed)) - 0.5)
                 * 2.0 * fineDistort;
    float q_wob = sin(q_wuv.y * wobbleFreq * 6.2831853 + q_t * 7.0)
                * syncWobble;
    float q_tear_band = floor(q_px.y / max(tearHeight, 1.0));
    float q_tear_r = fx_hash(vec2(q_tear_band, floor(q_t * 9.0) + seed * 3.1));
    float q_tear = step(1.0 - tearAmount * 0.01 * 0.35, q_tear_r)
                 * (fx_hash(vec2(q_tear_band * 1.7, floor(q_t * 9.0))) - 0.5)
                 * 2.0 * horizSync * 2.2;
    float q_dx = q_thick + q_fine + q_wob + q_tear
               + (fx_hash(vec2(floor(q_t * 13.0), seed)) - 0.5) * horizSync;
    vec2 q_suv = vec2(fract(q_wuv.x + fx_uv(vec2(q_dx, 0.0)).x),
                      fract(q_y));
    vec2 q_rgb_o = fx_uv(vec2(rgbOffset, 0.0));
    vec4 q_r = fx_src(q_suv + q_rgb_o);
    vec4 q_g = fx_src(q_suv);
    vec4 q_b = fx_src(q_suv - q_rgb_o);
    vec3 q_col = vec3(fx_straight(q_r).r, fx_straight(q_g).g,
                      fx_straight(q_b).b);
    if (colorBleed > 0.1) {
        vec2 q_bo = fx_uv(vec2(colorBleed, 0.0));
        vec3 q_bl = vec3(fx_straight(fx_src(q_suv + q_bo)).r,
                         fx_straight(fx_src(q_suv)).g,
                         fx_straight(fx_src(q_suv - q_bo)).b);
        q_col = mix(q_col, q_bl, 0.45);
    }
    if (ghosting > 0.5) {
        vec2 q_gu = q_suv + fx_uv(vec2(ghostOffset, 0.0));
        vec3 q_ghost = fx_straight(textureLod(aurea_history, q_gu, 0.0)).rgb;
        vec3 q_ghost2 = fx_straight(fx_src(q_gu)).rgb;
        q_col += mix(q_ghost2, q_ghost, 0.65) * (ghosting * 0.01) * 0.55;
    }
    float q_scan = 0.5 + 0.5 * sin(q_px.y / max(scanlineThick, 0.5) * 6.2831853);
    float q_scan_var = 0.65 + 0.7 * fx_hash(vec2(floor(q_px.y / 37.0),
                                                 floor(q_t * 6.0) + seed));
    q_col *= 1.0 - (scanlineAmount * 0.01) * q_scan * q_scan_var * 0.55;
    float q_bars = 0.5 + 0.5 * sin((q_wuv.y * interfFreq - q_t * 2.4) * 6.2831853);
    q_col *= 1.0 + (interference * 0.01) * (q_bars - 0.5) * 0.7;
    if (staticAmount > 0.5) {
        vec2 q_cell = floor(q_px / max(staticSize, 0.25));
        float q_n = fx_hash(q_cell + vec2(floor(q_t * 30.0) * 17.3, seed));
        q_col = mix(q_col, vec3(q_n), (staticAmount * 0.01) * 0.75);
    }
    float q_fl = 1.0 + (fx_hash(vec2(floor(q_t * 24.0), seed * 7.7)) - 0.5)
                     * (flicker * 0.01) * 0.9;
    q_col *= q_fl * (brightness * 0.01);
    q_col = (q_col - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    q_col = ob_sat(q_col, 1.0 - desaturate * 0.01);
    q_col *= 1.0 - q_bar * (rollBarDark * 0.01);
    float q_a = keepAlpha > 0.5 ? fx_src(uv).a : q_g.a;
    if (curvature > 0.5) {
        q_a *= ob_inside(q_wuv);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    margin=96, uses=["history"])

# ---- Camera Mapper --------------------------------------------------------
CAMERA_MAPPER = plug(
    "camera-mapper", "Camera Mapper", "Rowbyte Buena Depth Cue",
    "Simulates a 3D scene from 2D footage: the image is projected onto its "
    "depth relief and viewed from a moved camera (truck, pedestal, dolly, "
    "orbit) around a reference distance that stays still. Depth comes from "
    "a map layer or the image, not AE solids/cameras.",
    [
        L("projectionLayer", "Projection Layer"),
        E("alphaHandling", "Alpha Handling",
          ["Normal (use layer alpha)", "Ignore Alpha", "Alpha as Depth"], 0),
    ] + DEPTH_PARAMS + [
        F("refDistance", "Reference Distance (no movement)", 1000, 0, 6000),
        F("camTruck", "Camera Truck (px)", 46, -800, 800),
        F("camPedestal", "Camera Pedestal (px)", 0, -800, 800),
        F("camDolly", "Camera Dolly (%)", 0, -90, 300),
        F("orbitX", "Orbit X (deg)", 0, -60, 60),
        F("orbitY", "Orbit Y (deg)", 4, -60, 60),
        P("projCentre", "Projection Centre", [0.5, 0.5]),
        F("maxParallax", "Maximum Parallax (px)", 220, 0, 1200),
        F("focalLength", "Focal Length (px)", 1400, 200, 6000),
        A("camRoll", "Camera Roll", 0),
        F("holeFill", "Hole Fill (%)", 70, 0, 100),
        F("edgeStretch", "Edge Stretch (%)", 35, 0, 100),
        F("reliefAmount", "Depth Relief (%)", 100, 0, 300),
        F("shakeAmount", "Camera Shake (px)", 0, 0, 80),
        F("shakeSpeed", "Shake Speed (Hz)", 1.2, 0, 12),
        F("focusBlur", "Focus Blur (px)", 0, 0, 120),
        F("focusRange", "Focus Range", 700, 10, 6000),
        C("bgColor", "Background Color", "#0A0D12"),
        F("bgAlpha", "Background Alpha (%)", 0, 0, 100),
        E("viewMode", "View",
          ["Result", "Parallax Map", "Depth Map", "Hole Mask"], 0),
        F("seed", "Random Seed", 3, 0, 999),
    ],
    pr13(
        ("Slow Truck Right", dict(camTruck=90, orbitY=0)),
        ("Truck Left Reveal", dict(camTruck=-120, orbitY=-6)),
        ("Pedestal Up", dict(camPedestal=-80, camTruck=10)),
        ("Dolly In", dict(camDolly=45, camTruck=0, orbitY=0)),
        ("Dolly Out Wide", dict(camDolly=-35, camTruck=20)),
        ("Orbit Portrait", dict(orbitY=14, orbitX=4, camTruck=30)),
        ("Orbit Down", dict(orbitX=-16, camPedestal=40)),
        ("Ground Plane Move", dict(depthSource=3, camTruck=70,
                                   camPedestal=-30, refDistance=600)),
        ("Radial Diorama", dict(depthSource=4, camTruck=60, orbitY=8,
                                maxParallax=320)),
        ("Extreme Parallax", dict(camTruck=220, maxParallax=520,
                                  orbitY=10, holeFill=90)),
        ("Subtle Ken Burns", dict(camTruck=22, camDolly=12, orbitY=1.5)),
        ("Dutch Roll Move", dict(camRoll=7, camTruck=70, orbitY=5)),
        ("Parallax Preview", dict(viewMode=1, camTruck=90)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 26.0, 32);
}
"""),
        (1.0, None, {"fxa": "fxa"}, RB_DEPTH + r"""
vec2 rb_shift(float q_dist) {
    float q_k = clamp((refDistance - q_dist) / max(focalLength, 50.0),
                      -1.5, 1.5);
    vec2 q_shake = vec2(fx_noise(vec2(aurea.time.x * shakeSpeed, seed)),
                        fx_noise(vec2(seed * 2.3, aurea.time.x * shakeSpeed))) - vec2(0.5);
    vec2 q_s = (vec2(camTruck, camPedestal) + q_shake * shakeAmount * 2.0)
             * q_k * (reliefAmount * 0.01);
    q_s += vec2(tan(radians(orbitY)), tan(radians(orbitX)))
         * (refDistance - q_dist) * 0.35;
    float q_len = length(q_s);
    if (q_len > maxParallax) q_s *= maxParallax / max(q_len, 0.001);
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fx_px(uv - projCentre);
    q_p = fx_rot(q_p, -camRoll);
    float q_zoom = 1.0 + camDolly * 0.01;
    vec2 q_base = projCentre + fx_uv(q_p / q_zoom);
    // Iterate the inverse mapping so depth is read where the ray lands.
    vec2 q_suv = q_base;
    float q_dist = rb_depth(q_suv);
    for (int q_i = 0; q_i < 3; ++q_i) {
        q_dist = rb_depth(q_suv);
        if (alphaHandling > 1.5)
            q_dist = mix(mapWhite, mapBlack, fx_src(q_suv).a);
        q_suv = q_base - fx_uv(rb_shift(q_dist));
    }
    vec4 q_col;
    if (projectionLayer_connected) {
        q_col = textureLod(projectionLayer, q_suv, 0.0);
    } else {
        q_col = fx_src(q_suv);
    }
    vec4 q_st = fx_straight(q_col);
    float q_hole = 1.0 - q_col.a;
    if (alphaHandling > 0.5 && alphaHandling < 1.5) q_hole = 0.0;
    if (q_hole > 0.02 && holeFill > 0.5) {
        vec4 q_fill = fx_straight(fx_blur_tex(fxa, q_base, 30.0, 20));
        float q_k = q_hole * (holeFill * 0.01);
        q_st.rgb = mix(q_st.rgb, q_fill.rgb, q_k);
        q_st.a = max(q_st.a, q_k);
    }
    if (edgeStretch > 0.5) {
        vec2 q_clamped = clamp(q_suv, vec2(0.002), vec2(0.998));
        vec4 q_edge = fx_straight(fx_src(q_clamped));
        float q_out = 1.0 - ob_inside(q_suv);
        q_st.rgb = mix(q_st.rgb, q_edge.rgb, q_out * (edgeStretch * 0.01));
        q_st.a = max(q_st.a, q_out * (edgeStretch * 0.01));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) {
        float q_s = clamp(length(rb_shift(q_dist)) / max(maxParallax, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(q_s), 1.0));
    }
    if (q_vm == 2) {
        float q_s = clamp((q_dist - mapBlack) / max(mapWhite - mapBlack, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(q_s), 1.0));
    }
    if (q_vm == 3) return fx_out(vec4(vec3(q_hole), 1.0));
    if (focusBlur > 0.5) {
        float q_coc = clamp(abs(q_dist - refDistance) / max(focusRange, 1.0), 0.0, 1.0);
        vec4 q_bl = fx_straight(fx_blur_tex(fxa, q_suv, focusBlur * q_coc, 20));
        q_st.rgb = mix(q_st.rgb, q_bl.rgb, q_coc * 0.85);
    }
    q_st.rgb = mix(bgColor.rgb, q_st.rgb, max(q_st.a, 1.0 - bgAlpha * 0.01));
    q_st.a = max(q_st.a, bgAlpha * 0.01);
    return fx_out(q_st);
}
"""),
    ],
    margin=256)

# ---- Data Glitch ----------------------------------------------------------
DATA_GLITCH = plug(
    "data-glitch", "Data Glitch", "Rowbyte Stylize",
    "Digital compression glitch artifacts with four glitch types - Scan, "
    "Block, Offset and Rect - each with per-channel control and seeds, "
    "YUV or RGB processing, compression artifacts and an optional image "
    "map. Alpha-aware for type and logos.",
    [
        F("glitchAmount", "Glitch Amount (%)", 55, 0, 100),
        F("scanAmount", "Scan Glitch (%)", 45, 0, 100),
        F("blockAmount", "Block Glitch (%)", 50, 0, 100),
        F("offsetAmount", "Offset Glitch (%)", 35, 0, 100),
        F("rectAmount", "Rect Glitch (%)", 30, 0, 100),
        E("colorSpace", "Color Space", ["YUV", "RGB"], 0),
        F("compression", "Image Compression (%)", 35, 0, 100),
        L("imageMapLayer", "Compression Image Map"),
        F("imageMapAmount", "Image Map Amount (%)", 0, 0, 100),
        F("redAmount", "Red Channel (%)", 100, 0, 200),
        F("greenAmount", "Green Channel (%)", 100, 0, 200),
        F("blueAmount", "Blue Channel (%)", 100, 0, 200),
        F("seedRed", "Red Random Seed", 1, 0, 999),
        F("seedGreen", "Green Random Seed", 2, 0, 999),
        F("seedBlue", "Blue Random Seed", 3, 0, 999),
        F("patternRate", "Glitch Pattern Rate (Hz)", 7, 0, 60),
        F("holdFrames", "Hold (frames)", 2, 1, 60),
        F("blockWidth", "Block Width (px)", 64, 4, 512),
        F("blockHeight", "Block Height (px)", 36, 4, 512),
        F("scanHeight", "Scan Height (px)", 6, 1, 128),
        F("scanShift", "Scan Shift (px)", 90, 0, 800),
        F("offsetShift", "Offset Shift (px)", 26, 0, 400),
        F("rectWidth", "Rect Width (px)", 220, 16, 1600),
        F("rectHeight", "Rect Height (px)", 90, 8, 900),
        F("rectShift", "Rect Shift (px)", 120, 0, 900),
        F("colorCorrupt", "Colour Corruption (%)", 25, 0, 100),
        E("corruptMode", "Corruption Mode",
          ["Bit Shift", "Bit Flip", "Quantise", "Channel Swap", "Invert"], 0),
        F("historySmear", "History Smear (%)", 30, 0, 100),
        B("alphaSupport", "Alpha Support (glitch alpha)", True),
        B("wrapEdges", "Wrap Edges", True),
        F("seed", "Random Seed", 9, 0, 999),
    ],
    pr13(
        ("Satellite Dropout", dict(glitchAmount=80, blockAmount=85,
                                   scanAmount=60, compression=70,
                                   historySmear=55)),
        ("Subtle Compression", dict(glitchAmount=22, compression=55,
                                    scanAmount=12, rectAmount=0,
                                    colorCorrupt=8)),
        ("Scanline Tear", dict(scanAmount=95, scanHeight=3, scanShift=220,
                               blockAmount=10, rectAmount=10)),
        ("Block Mosaic Crash", dict(blockAmount=100, blockWidth=110,
                                    blockHeight=70, compression=85)),
        ("Channel Offset Storm", dict(offsetAmount=100, offsetShift=70,
                                      redAmount=160, blueAmount=160,
                                      greenAmount=40)),
        ("Rect Slices", dict(rectAmount=95, rectWidth=420, rectHeight=46,
                             rectShift=260, scanAmount=15)),
        ("YUV Chroma Rot", dict(colorSpace=0, colorCorrupt=70,
                                corruptMode=0, offsetAmount=60)),
        ("RGB Bit Flip", dict(colorSpace=1, colorCorrupt=80, corruptMode=1,
                              blockAmount=65)),
        ("Logo Alpha Glitch", dict(alphaSupport=True, glitchAmount=65,
                                   scanAmount=70, rectAmount=50)),
        ("Slow Pattern Hold", dict(patternRate=1.5, holdFrames=14,
                                   glitchAmount=70)),
        ("Frenetic Pattern", dict(patternRate=24, holdFrames=1,
                                  glitchAmount=75, scanShift=160)),
        ("Datamosh Smear", dict(historySmear=90, blockAmount=70,
                                compression=60, patternRate=4)),
        ("Transition Hit", dict(glitchAmount=100, scanAmount=90,
                                blockAmount=90, rectAmount=90,
                                offsetAmount=90, colorCorrupt=60)),
    ),
    [(1.0, None, None, r"""
vec3 rb_to_yuv(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(-0.147, -0.289, 0.436)),
                dot(q_c, vec3(0.615, -0.515, -0.100)));
}
vec3 rb_from_yuv(vec3 q_c) {
    return vec3(q_c.x + 1.140 * q_c.z,
                q_c.x - 0.395 * q_c.y - 0.581 * q_c.z,
                q_c.x + 2.032 * q_c.y);
}
vec3 rb_corrupt(vec3 q_c, float q_r) {
    int q_m = int(floor(corruptMode + 0.5));
    vec3 q_q = floor(q_c * 15.0) / 15.0;
    if (q_m == 0) return fract(q_c * 2.0 + q_r * 0.37);
    if (q_m == 1) return mix(q_c, vec3(1.0) - q_q, step(0.5, q_r));
    if (q_m == 2) return floor(q_c * 5.0) / 5.0;
    if (q_m == 3) return q_c.bgr;
    return vec3(1.0) - q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_step = floor(aurea.time.x * patternRate
                         / max(holdFrames, 1.0));
    float q_amt = glitchAmount * 0.01;
    if (imageMapAmount > 0.5 && imageMapLayer_connected) {
        float q_map = fx_luma(fx_straight(
            textureLod(imageMapLayer, uv, 0.0)).rgb);
        q_amt *= mix(1.0, q_map * 2.0, imageMapAmount * 0.01);
    }
    vec2 q_px = fx_px(uv);
    vec3 q_chan_amt = vec3(redAmount, greenAmount, blueAmount) * 0.01;
    vec3 q_chan_seed = vec3(seedRed, seedGreen, seedBlue);
    vec3 q_col = vec3(0.0);
    float q_alpha = 0.0;
    // Per-channel pass: each channel gets its own glitch pattern/seeds.
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_cs = q_chan_seed[q_ch] + seed * 13.7;
        float q_ca = q_amt * q_chan_amt[q_ch];
        vec2 q_suv = uv;
        // Scan glitch: horizontal strips jump sideways.
        float q_scan_row = floor(q_px.y / max(scanHeight, 1.0));
        float q_sr = fx_hash(vec2(q_scan_row, q_step + q_cs));
        if (q_sr < (scanAmount * 0.01) * q_ca) {
            float q_sh = (fx_hash(vec2(q_scan_row * 1.31, q_step - q_cs)) - 0.5)
                       * 2.0 * scanShift;
            q_suv.x += fx_uv(vec2(q_sh, 0.0)).x;
        }
        // Block glitch: macroblocks displace.
        vec2 q_cell = floor(q_px / vec2(max(blockWidth, 2.0),
                                        max(blockHeight, 2.0)));
        float q_br = fx_hash(q_cell + vec2(q_step * 3.7, q_cs));
        float q_block_on = step(q_br, (blockAmount * 0.01) * q_ca);
        if (q_block_on > 0.5) {
            vec2 q_off = (fx_hash2(q_cell * 1.73 + vec2(q_step, q_cs)) - vec2(0.5))
                       * vec2(blockWidth, blockHeight) * 2.4;
            q_suv += fx_uv(q_off);
        }
        // Rect glitch: larger rectangles copy from elsewhere.
        vec2 q_rcell = floor(q_px / vec2(max(rectWidth, 8.0),
                                         max(rectHeight, 4.0)));
        float q_rr = fx_hash(q_rcell + vec2(q_step * 7.1, q_cs * 2.9));
        float q_rect_on = step(q_rr, (rectAmount * 0.01) * q_ca * 0.6);
        if (q_rect_on > 0.5) {
            float q_sh = (fx_hash(q_rcell * 2.17 + vec2(q_cs, q_step)) - 0.5)
                       * 2.0 * rectShift;
            q_suv.x += fx_uv(vec2(q_sh, 0.0)).x;
        }
        // Offset glitch: whole channel shifts in bursts.
        float q_or = fx_hash(vec2(q_step * 1.9, q_cs * 5.3));
        if (q_or < (offsetAmount * 0.01) * q_ca) {
            vec2 q_off = (fx_hash2(vec2(q_step, q_cs)) - vec2(0.5))
                       * 2.0 * offsetShift;
            q_suv += fx_uv(q_off);
        }
        if (wrapEdges > 0.5) q_suv = fract(q_suv);
        vec4 q_s = fx_src(q_suv);
        vec3 q_rgb = fx_straight(q_s).rgb;
        // Compression: quantise + pull towards the macroblock average.
        if (compression > 0.5) {
            vec2 q_centre = (q_cell + vec2(0.5))
                          * vec2(blockWidth, blockHeight);
            vec3 q_avg = fx_straight(fx_src(fx_uv(q_centre))).rgb;
            float q_levels = mix(64.0, 5.0, compression * 0.01);
            vec3 q_quant = floor(q_rgb * q_levels) / q_levels;
            q_rgb = mix(q_rgb, mix(q_quant, q_avg, 0.55),
                        (compression * 0.01) * (0.35 + 0.65 * q_block_on));
        }
        if (historySmear > 0.5 && q_block_on > 0.5) {
            vec3 q_hist = fx_straight(
                textureLod(aurea_history, q_suv, 0.0)).rgb;
            q_rgb = mix(q_rgb, q_hist, (historySmear * 0.01) * 0.8);
        }
        float q_cr = fx_hash(q_cell * 3.11 + vec2(q_step * 5.3, q_cs));
        if (q_cr < (colorCorrupt * 0.01) * q_ca) {
            q_rgb = rb_corrupt(q_rgb, q_cr);
        }
        q_col[q_ch] = q_rgb[q_ch];
        q_alpha = max(q_alpha, q_s.a);
    }
    if (colorSpace < 0.5) {
        // YUV: glitch chroma harder than luma by re-sampling chroma offset.
        vec3 q_yuv = rb_to_yuv(q_col);
        vec2 q_coff = fx_uv(vec2(offsetShift * 0.6 * q_amt, 0.0));
        vec3 q_chroma = rb_to_yuv(fx_straight(fx_src(uv + q_coff)).rgb);
        q_yuv.yz = mix(q_yuv.yz, q_chroma.yz,
                       clamp((offsetAmount * 0.01) * q_amt, 0.0, 1.0));
        q_col = rb_from_yuv(q_yuv);
    }
    float q_a = alphaSupport > 0.5 ? q_alpha : fx_src(uv).a;
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    margin=128, uses=["history"])

# ---- Depth ----------------------------------------------------------------
DEPTH = plug(
    "depth", "Depth", "Rowbyte Buena Depth Cue",
    "Creates a grayscale depth map from a depth layer or the image itself "
    "- an alpha channel for focus - with near/far mapping, gamma, gradient "
    "or false-colour output and quantised zones for compound effects.",
    DEPTH_PARAMS + [
        F("nearDepth", "Near Depth (black)", 150, -2000, 6000),
        F("farDepth", "Far Depth (white)", 1850, -2000, 8000),
        F("outputGamma", "Output Gamma", 1.0, 0.2, 3),
        B("whiteIsNear", "White Is Near (invert output)", False),
        E("outputMode", "Output",
          ["Grayscale", "Gradient", "False Color", "Alpha Matte",
           "Depth Over Image", "Contour Bands"], 0),
        G("depthGradient", "Gradient"),
        F("quantiseSteps", "Quantise Zones (0 = off)", 0, 0, 32),
        F("contrast", "Contrast (%)", 100, 0, 300),
        F("brightness", "Brightness (%)", 100, 0, 300),
        F("bandCount", "Contour Bands", 12, 2, 64),
        F("bandWidth", "Contour Band Width (%)", 18, 1, 90),
        C("nearColor", "Near Color (false color)", "#FF4A2A"),
        C("midColor", "Mid Color (false color)", "#FFD23E"),
        C("farColor", "Far Color (false color)", "#2A5CFF"),
        F("imageMix", "Image Mix (%)", 35, 0, 100),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("ditherAmount", "Dither (%)", 12, 0, 100),
        F("edgeAmount", "Depth Edge Highlight (%)", 0, 0, 100),
        C("edgeColor", "Edge Colour", "#FFFFFF"),
        F("outputOpacity", "Output Opacity (%)", 100, 0, 100),
        F("seed", "Random Seed", 4, 0, 999),
    ],
    pr13(
        ("Focus Matte", dict(outputMode=3, nearDepth=400, farDepth=1400)),
        ("Inverted Z", dict(whiteIsNear=True)),
        ("Gradient Ramp", dict(outputMode=1)),
        ("False Color Thermal", dict(outputMode=2)),
        ("Quantised Zones 6", dict(quantiseSteps=6)),
        ("Contour Topo", dict(outputMode=5, bandCount=18)),
        ("Ground Plane Depth", dict(depthSource=3, nearDepth=100,
                                    farDepth=1600)),
        ("Radial Depth", dict(depthSource=4)),
        ("Alpha Depth", dict(depthSource=2)),
        ("High Contrast Z", dict(contrast=170, brightness=92,
                                 nearDepth=500, farDepth=1500)),
        ("Soft Gamma Z", dict(outputGamma=0.55, contrast=85)),
        ("Depth Over Image", dict(outputMode=4, imageMix=55)),
        ("Narrow Slice", dict(nearDepth=850, farDepth=1150, contrast=140)),
    ),
    [(1.0, None, None, RB_DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    float q_d = rb_depth(uv);
    float q_v = clamp((q_d - nearDepth) / max(farDepth - nearDepth, 1.0),
                      0.0, 1.0);
    q_v = pow(q_v, outputGamma);
    q_v = clamp((q_v - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    q_v = clamp(q_v * (brightness * 0.01), 0.0, 1.0);
    if (quantiseSteps > 0.5)
        q_v = floor(q_v * quantiseSteps) / max(quantiseSteps - 1.0, 1.0);
    if (whiteIsNear > 0.5) q_v = 1.0 - q_v;
    q_v += (fx_hash(fx_px(uv) + seed) - 0.5) * 0.03 * (ditherAmount * 0.01);
    int q_m = int(floor(outputMode + 0.5));
    vec3 q_col = vec3(clamp(q_v, 0.0, 1.0));
    float q_a = 1.0;
    if (q_m == 1) {
        q_col = fx_straight(depthGradient(clamp(q_v, 0.0, 1.0))).rgb;
    } else if (q_m == 2) {
        q_col = q_v < 0.5
            ? mix(nearColor.rgb, midColor.rgb, q_v * 2.0)
            : mix(midColor.rgb, farColor.rgb, q_v * 2.0 - 1.0);
    } else if (q_m == 3) {
        q_col = fx_straight(fx_src(uv)).rgb;
        q_a = clamp(q_v, 0.0, 1.0);
    } else if (q_m == 4) {
        vec3 q_img = fx_straight(fx_src(uv)).rgb;
        q_col = mix(q_img, vec3(clamp(q_v, 0.0, 1.0)), imageMix * 0.01);
    } else if (q_m == 5) {
        float q_band = fract(q_v * bandCount);
        float q_line = 1.0 - smoothstep(bandWidth * 0.01,
                                        bandWidth * 0.01 + 0.04, q_band);
        q_col = mix(vec3(clamp(q_v, 0.0, 1.0)) * 0.55, vec3(1.0), q_line);
    }
    if (edgeAmount > 0.5) {
        vec2 q_o = fx_uv(vec2(2.0));
        float q_e = abs(rb_depth(uv + vec2(q_o.x, 0.0)) - q_d)
                  + abs(rb_depth(uv + vec2(0.0, q_o.y)) - q_d);
        q_col = mix(q_col, edgeColor.rgb,
                    clamp(q_e / 160.0, 0.0, 1.0) * (edgeAmount * 0.01));
    }
    q_a *= outputOpacity * 0.01;
    if (keepAlpha > 0.5) q_a *= fx_src(uv).a;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""")],
    margin=32)

# ---- Dot Pixels -----------------------------------------------------------
DOT_PIXELS = plug(
    "dot-pixels", "Dot Pixels", "Rowbyte Stylize",
    "Pixelates the image into circles and rings for LED-screen and porous "
    "looks, with optional shading that simulates spherical and torus "
    "objects, size from brightness and a glow pass.",
    [
        F("dotSpacing", "Dot Spacing (px)", 18, 3, 160),
        F("dotSize", "Dot Size (%)", 82, 1, 160),
        E("dotShape", "Dot Shape",
          ["Circle", "Ring", "Square", "Diamond", "Cross"], 0),
        F("ringThickness", "Ring Thickness (%)", 32, 2, 95),
        E("shadingMode", "Shading", ["None", "Spherical", "Torus"], 1),
        F("shadingAmount", "Shading Amount (%)", 55, 0, 100),
        A("lightAngle", "Light Angle", -45),
        F("lightHeight", "Light Height (%)", 55, 0, 100),
        E("gridMode", "Grid", ["Square", "Hexagonal", "Offset Rows"], 0),
        A("gridAngle", "Grid Angle", 0),
        P("gridOffset", "Grid Offset", [0.5, 0.5]),
        F("sizeFromBright", "Size From Brightness (%)", 35, 0, 100),
        B("biggerInDark", "Bigger Dots In Dark Areas", False),
        E("samplingMode", "Sampling", ["Averaged", "Centre"], 0),
        E("colorMode", "Colour", ["Source", "Mono", "Gradient"], 0),
        C("monoColor", "Mono Colour", "#FFC46B"),
        G("dotGradient", "Gradient"),
        F("colorLevels", "Colour Levels (0 = off)", 0, 0, 32),
        F("brightness", "Brightness (%)", 108, 0, 300),
        F("bevelHighlight", "Bevel Highlight (%)", 25, 0, 100),
        C("unlitColor", "Unlit Dot Colour", "#101216"),
        F("unlitAmount", "Unlit Dots (%)", 35, 0, 100),
        C("bgColor", "Background Colour", "#050607"),
        B("transparentBg", "Transparent Background", False),
        F("glowAmount", "Glow (%)", 30, 0, 300),
        F("glowRadius", "Glow Radius (px)", 26, 0, 240),
        F("softness", "Dot Softness (px)", 1.2, 0, 12),
        F("jitter", "Dot Jitter (%)", 0, 0, 60),
        F("sizeRandom", "Size Randomness (%)", 0, 0, 90),
        F("dotOpacity", "Dot Opacity (%)", 100, 0, 100),
        F("seed", "Random Seed", 6, 0, 999),
    ],
    pr13(
        ("LED Wall", dict(dotSpacing=22, dotSize=78, shadingMode=0,
                          glowAmount=55, unlitAmount=55)),
        ("Porous Rings", dict(dotShape=1, dotSpacing=26, ringThickness=26,
                              shadingMode=2, shadingAmount=70)),
        ("Sphere Beads", dict(dotSpacing=30, dotSize=95, shadingMode=1,
                              shadingAmount=90, bevelHighlight=60)),
        ("Halftone Mono", dict(colorMode=1, sizeFromBright=85,
                               biggerInDark=True, dotSpacing=14,
                               monoColor="#161616", bgColor="#F2EFE6",
                               shadingMode=0, glowAmount=0)),
        ("Gradient Dots", dict(colorMode=2, dotSpacing=20, sizeFromBright=50)),
        ("Hex LED", dict(gridMode=1, dotSpacing=20, glowAmount=45)),
        ("Diamond Screen", dict(dotShape=3, gridAngle=15, dotSpacing=24)),
        ("Cross Stitch", dict(dotShape=4, dotSpacing=16, shadingMode=0,
                              brightness=100)),
        ("Fine Porous", dict(dotSpacing=9, dotShape=1, ringThickness=40,
                             shadingMode=2, unlitAmount=50)),
        ("Chunky Pixels", dict(dotSpacing=44, dotSize=92, samplingMode=1,
                               sizeFromBright=0)),
        ("Transparent Overlay", dict(transparentBg=True, dotSpacing=18,
                                     glowAmount=20)),
        ("Jittered Organic", dict(jitter=38, dotSpacing=20,
                                  sizeFromBright=55)),
        ("Dark Room Glow", dict(glowAmount=110, glowRadius=60,
                                brightness=95, unlitAmount=70)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(dotSpacing * 0.42, 1.0), 24);
}
"""),
        (0.25, "fxb", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_bright(fx_src(uv), 0.18, 0.35);
}
"""),
        (1.0, None, {"fxa": "fxa", "fxb": "fxb"}, r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv - gridOffset);
    q_px = fx_rot(q_px, -gridAngle);
    float q_sp = max(dotSpacing, 2.0);
    vec2 q_cell = q_px / q_sp;
    int q_gm = int(floor(gridMode + 0.5));
    if (q_gm == 1) {
        q_cell = vec2(q_cell.x + q_cell.y * 0.5, q_cell.y * 0.866);
    } else if (q_gm == 2) {
        q_cell.x += mod(floor(q_cell.y), 2.0) * 0.5;
    }
    vec2 q_id = floor(q_cell);
    vec2 q_local = (fract(q_cell) - vec2(0.5)) * q_sp;
    if (jitter > 0.5) {
        q_local -= (fx_hash2(q_id + seed) - vec2(0.5)) * q_sp
                 * (jitter * 0.01);
    }
    vec2 q_centre_px = (q_id + vec2(0.5)) * q_sp;
    if (q_gm == 1) q_centre_px = vec2(q_centre_px.x - q_centre_px.y * 0.577,
                                       q_centre_px.y / 0.866);
    if (q_gm == 2) q_centre_px.x -= mod(q_id.y, 2.0) * q_sp * 0.5;
    vec2 q_centre_uv = gridOffset
        + fx_uv(fx_rot(q_centre_px, gridAngle));
    vec4 q_sample = samplingMode < 0.5
        ? textureLod(fxa, q_centre_uv, 0.0) : fx_src(q_centre_uv);
    vec3 q_dot_col = fx_straight(q_sample).rgb;
    float q_lum = fx_luma(q_dot_col);
    float q_size_k = 1.0;
    if (sizeFromBright > 0.5) {
        float q_t = biggerInDark > 0.5 ? 1.0 - q_lum : q_lum;
        q_size_k = mix(1.0, 0.25 + 1.15 * clamp(q_t, 0.0, 1.0),
                       sizeFromBright * 0.01);
    }
    float q_r = q_sp * 0.5 * (dotSize * 0.01) * q_size_k
              * (1.0 + (fx_hash(q_id + seed * 1.7) - 0.5) * (sizeRandom * 0.01));
    int q_sm = int(floor(dotShape + 0.5));
    float q_d;
    if (q_sm == 1) {
        q_d = abs(length(q_local) - q_r * (1.0 - ringThickness * 0.005));
        q_d -= q_r * ringThickness * 0.005;
    } else if (q_sm == 2) {
        q_d = max(abs(q_local.x), abs(q_local.y)) - q_r;
    } else if (q_sm == 3) {
        q_d = (abs(q_local.x) + abs(q_local.y)) * 0.7071 - q_r;
    } else if (q_sm == 4) {
        vec2 q_a2 = abs(q_local);
        q_d = min(max(q_a2.x - q_r, q_a2.y - q_r * 0.34),
                  max(q_a2.y - q_r, q_a2.x - q_r * 0.34));
    } else {
        q_d = length(q_local) - q_r;
    }
    float q_mask = 1.0 - smoothstep(-softness, softness, q_d);
    int q_cm = int(floor(colorMode + 0.5));
    if (q_cm == 1) q_dot_col = monoColor.rgb * clamp(q_lum * 1.6, 0.0, 1.5);
    else if (q_cm == 2) q_dot_col = fx_straight(dotGradient(clamp(q_lum, 0.0, 1.0))).rgb;
    if (colorLevels > 0.5)
        q_dot_col = floor(q_dot_col * colorLevels) / colorLevels;
    q_dot_col *= brightness * 0.01;
    // Spherical / torus shading from the dot-local normal.
    int q_sh = int(floor(shadingMode + 0.5));
    if (q_sh > 0 && shadingAmount > 0.5) {
        vec2 q_n2 = q_local / max(q_r, 1.0);
        float q_z = sqrt(max(1.0 - dot(q_n2, q_n2), 0.0));
        if (q_sh == 2) {
            float q_ring = length(q_local) / max(q_r, 1.0);
            q_z = sin(clamp(q_ring, 0.0, 1.0) * 3.14159265);
            q_n2 *= 1.4;
        }
        vec3 q_n = normalize(vec3(q_n2, q_z + 0.25));
        vec2 q_ld = fx_dir(lightAngle);
        vec3 q_l = normalize(vec3(q_ld * (1.0 - lightHeight * 0.01),
                                  lightHeight * 0.01 + 0.15));
        float q_diff = clamp(dot(q_n, q_l), 0.0, 1.0);
        float q_spec = pow(clamp(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)),
                                 0.0, 1.0), 24.0);
        float q_k = shadingAmount * 0.01;
        q_dot_col *= mix(1.0, 0.35 + 0.95 * q_diff, q_k);
        q_dot_col += q_spec * (bevelHighlight * 0.01) * q_k;
    }
    q_dot_col = mix(q_dot_col, unlitColor.rgb,
                    (unlitAmount * 0.01) * (1.0 - clamp(q_lum * 2.2, 0.0, 1.0)));
    vec3 q_bg = bgColor.rgb;
    vec3 q_col = mix(q_bg, q_dot_col, q_mask * (dotOpacity * 0.01));
    float q_a = transparentBg > 0.5 ? q_mask * q_sample.a : 1.0;
    if (glowAmount > 0.5) {
        vec4 q_glow = fx_blur_tex(fxb, uv, glowRadius, 24);
        q_col += q_glow.rgb * (glowAmount * 0.01) * 0.6;
        q_a = max(q_a, clamp(fx_luma(q_glow.rgb) * (glowAmount * 0.01), 0.0, 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""),
    ],
    margin=96)

# ---- Falloff Lighting -----------------------------------------------------
FALLOFF = plug(
    "falloff-lighting", "Falloff Lighting", "Rowbyte Buena Depth Cue",
    "Lighting that dims with distance from the light, unlike AE's built-in "
    "lights: natural 1/r-squared, 1/r or constant falloff with distance "
    "scale, two point lights, ambient and relief shading from depth. "
    "Depth comes from a map layer or the image, not AE 3D layers.",
    [
        F("distanceScale", "Distance Scale", 900, 10, 8000),
        E("falloffType", "Falloff Type",
          ["Natural (1/r2)", "Distance (1/r)", "Constant"], 0),
        F("constantWeight", "Constant Weight", 1.0, 0, 4),
    ] + DEPTH_PARAMS + [
        P("light1Pos", "Light 1 Position", [0.32, 0.3]),
        F("light1Dist", "Light 1 Distance", 420, 0, 6000),
        C("light1Color", "Light 1 Color", "#FFE3B8"),
        F("light1Intensity", "Light 1 Intensity (%)", 150, 0, 600),
        F("light1Radius", "Light 1 Radius (px)", 520, 10, 3000),
        P("light2Pos", "Light 2 Position", [0.78, 0.72]),
        F("light2Dist", "Light 2 Distance", 900, 0, 6000),
        C("light2Color", "Light 2 Color", "#7FA8FF"),
        F("light2Intensity", "Light 2 Intensity (%)", 55, 0, 600),
        F("light2Radius", "Light 2 Radius (px)", 640, 10, 3000),
        C("ambientColor", "Ambient Color", "#33404F"),
        F("ambientAmount", "Ambient (%)", 26, 0, 200),
        F("reliefAmount", "Relief Shading (%)", 55, 0, 100),
        F("reliefScale", "Relief Scale (px)", 26, 2, 200),
        F("specularAmount", "Specular (%)", 30, 0, 200),
        F("specularPower", "Specular Power", 28, 2, 200),
        F("depthScale", "Depth Scale (%)", 100, 0, 400),
        E("viewMode", "View", ["Result", "Lighting Only", "Normals"], 0),
        F("seed", "Random Seed", 8, 0, 999),
    ],
    pr13(
        ("Warm Key Light", dict(light1Intensity=210, ambientAmount=16)),
        ("Cool Fill Only", dict(light1Intensity=30, light2Intensity=150,
                                ambientColor="#24303F")),
        ("Candle Falloff", dict(distanceScale=420, light1Color="#FF9A3C",
                                light1Intensity=260, ambientAmount=8,
                                light1Radius=340)),
        ("Stage Spot Pool", dict(light1Pos=[0.5, 0.42], light1Radius=380,
                                 light1Intensity=240, ambientAmount=10)),
        ("Natural Inverse Square", dict(falloffType=0, distanceScale=650)),
        ("Gradual 1/r", dict(falloffType=1, distanceScale=500,
                             light1Intensity=130)),
        ("Constant AE Lights", dict(falloffType=2, constantWeight=1.1)),
        ("Two Tone Portrait", dict(light1Color="#FFC98A",
                                   light2Color="#5A8CFF",
                                   light2Intensity=110, reliefAmount=70)),
        ("Moonlight Relief", dict(light1Color="#BFD4FF",
                                  light1Intensity=120, ambientAmount=34,
                                  ambientColor="#1C2733",
                                  specularAmount=55)),
        ("Ground Plane Light", dict(depthSource=3, light1Pos=[0.5, 0.25],
                                    reliefAmount=75)),
        ("Radial Vignette Light", dict(depthSource=4, light1Pos=[0.5, 0.5],
                                       light1Radius=700)),
        ("Hard Specular", dict(specularAmount=120, specularPower=90,
                               reliefAmount=80)),
        ("Lighting Preview", dict(viewMode=1)),
    ),
    [(1.0, None, None, RB_DEPTH + r"""
vec3 rb_normal(vec2 q_uv) {
    vec2 q_o = fx_uv(vec2(reliefScale));
    float q_c = rb_depth(q_uv);
    float q_x = rb_depth(q_uv + vec2(q_o.x, 0.0)) - q_c;
    float q_y = rb_depth(q_uv + vec2(0.0, q_o.y)) - q_c;
    float q_k = (reliefAmount * 0.01) * 0.02 * (depthScale * 0.01);
    return normalize(vec3(-q_x * q_k, -q_y * q_k, 1.0));
}
vec3 rb_light(vec2 q_uv, vec2 q_pos, float q_ldist, vec3 q_lcol,
              float q_inten, float q_radius, vec3 q_n, float q_dist) {
    vec2 q_dpx = fx_px(q_uv - q_pos);
    float q_xy = length(q_dpx);
    float q_z = (q_dist - q_ldist) * (depthScale * 0.01);
    float q_r = sqrt(q_xy * q_xy + q_z * q_z) + 1.0;
    float q_att;
    int q_ft = int(floor(falloffType + 0.5));
    if (q_ft == 0) {
        float q_s = distanceScale / q_r;
        q_att = q_s * q_s;
    } else if (q_ft == 1) {
        q_att = distanceScale / q_r;
    } else {
        q_att = constantWeight;
    }
    q_att *= smoothstep(q_radius, q_radius * 0.25, q_xy) * 0.85 + 0.15;
    vec3 q_l = normalize(vec3(-q_dpx / max(distanceScale, 1.0),
                              -q_z / max(distanceScale, 1.0) + 0.55));
    float q_diff = clamp(dot(q_n, q_l), 0.0, 1.0);
    float q_spec = pow(clamp(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)),
                             0.0, 1.0), specularPower);
    return q_lcol * q_att * (q_inten * 0.01)
         * (0.25 + 0.75 * q_diff)
         + q_lcol * q_spec * (specularAmount * 0.01) * q_att;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_base = fx_straight(q_src).rgb;
    float q_dist = rb_depth(uv);
    vec3 q_n = rb_normal(uv);
    vec3 q_light = ambientColor.rgb * (ambientAmount * 0.01);
    q_light += rb_light(uv, light1Pos, light1Dist, light1Color.rgb,
                        light1Intensity, light1Radius, q_n, q_dist);
    q_light += rb_light(uv, light2Pos, light2Dist, light2Color.rgb,
                        light2Intensity, light2Radius, q_n, q_dist);
    q_light *= 1.0 + (fx_hash(vec2(seed, 3.0)) - 0.5) * 0.02;
    int q_vm = int(floor(viewMode + 0.5));
    vec3 q_col = q_base * q_light;
    if (q_vm == 1) q_col = q_light * 0.6;
    else if (q_vm == 2) q_col = q_n * 0.5 + vec3(0.5);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""")],
    margin=64)

# ---- Fast Bokeh Pro -------------------------------------------------------
FAST_BOKEH = plug(
    "fast-bokeh", "Fast Bokeh Pro", "Rowbyte Blur & Sharpen",
    "Smooth depth-of-field bokeh blur from a depth map: Gaussian, "
    "spherical, polygonal or custom-image iris, anamorphic aspect, "
    "highlight brightness/saturation gain, focus point and zone control. "
    "Depth comes from a map layer or the image itself.",
    [
        F("blurRadius", "Blur Radius (px)", 26, 0, 240),
    ] + DEPTH_PARAMS + [
        F("focusDistance", "Focus Distance", 950, 0, 6000),
        B("useFocusPoint", "Use Focus Point", False),
        P("focusPoint", "Focus Point", [0.5, 0.5]),
        F("focusRange", "In-Focus Range", 260, 0, 4000),
        E("irisShape", "Iris Shape",
          ["Gaussian", "Spherical", "Polygon", "Polygon (HQ)",
           "Custom Image"], 2),
        F("irisAspect", "Iris Aspect Ratio", 1.0, 0.25, 3),
        I("polygonSides", "Polygon Sides", 6, 3, 18),
        A("polygonRotation", "Polygon Rotation", 0),
        F("polygonCurvature", "Polygon Curvature (%)", 18, 0, 100),
        L("shapeLayer", "Custom Shape Layer"),
        E("shapeChannel", "Shape Channel", ["Luminance", "Alpha"], 0),
        B("highlightsOn", "Highlights", True),
        F("highlightThresh", "Highlight Threshold (%)", 62, 0, 100),
        F("highlightGain", "Highlight Brightness Gain (x)", 2.4, 0, 12),
        F("highlightSat", "Highlight Saturation Gain (%)", 85, 0, 200),
        F("nearBlurScale", "Near Blur Scale (%)", 100, 0, 300),
        F("farBlurScale", "Far Blur Scale (%)", 100, 0, 300),
        F("zoneNear", "Zone Near Blur (%)", 100, 0, 300),
        F("zoneMid", "Zone Mid Blur (%)", 100, 0, 300),
        F("zoneFar", "Zone Far Blur (%)", 100, 0, 300),
        F("edgeExpand", "Edge Expand (%)", 55, 0, 100),
        E("qualityMode", "Quality",
          ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)",
           "Ultra (64 taps)"], 1),
        F("catEye", "Cat's Eye Vignetting (%)", 0, 0, 100),
        F("chromaAberr", "Chromatic Aberration (%)", 0, 0, 100),
        E("viewMode", "View", ["Result", "Depth Map", "Blur Map"], 0),
        F("seed", "Random Seed", 12, 0, 999),
    ],
    pr13(
        ("Portrait 85mm", dict(blurRadius=34, polygonSides=9,
                               focusRange=180, highlightGain=3)),
        ("Hexagon Night Lights", dict(polygonSides=6, polygonCurvature=0,
                                      blurRadius=44, highlightThresh=45,
                                      highlightGain=4.5)),
        ("Anamorphic Cinema", dict(irisAspect=0.5, blurRadius=38,
                                   polygonSides=8, catEye=35)),
        ("Gaussian Soft", dict(irisShape=0, blurRadius=22, highlightsOn=False)),
        ("Spherical Cream", dict(irisShape=1, blurRadius=30,
                                 highlightGain=1.6)),
        ("Pentagon Vintage", dict(polygonSides=5, polygonCurvature=5,
                                  blurRadius=36, polygonRotation=18)),
        ("Triangle Bokeh", dict(polygonSides=3, polygonCurvature=0,
                                blurRadius=40, highlightGain=3.5)),
        ("Tilt-Shift Miniature", dict(depthSource=5, focusDistance=1000,
                                      focusRange=120, blurRadius=30)),
        ("Ground Plane Focus", dict(depthSource=3, focusDistance=900,
                                    blurRadius=34)),
        ("Foreground Blur Only", dict(farBlurScale=15, nearBlurScale=160,
                                      blurRadius=36)),
        ("Background Melt", dict(nearBlurScale=20, farBlurScale=170,
                                 blurRadius=48, zoneFar=150)),
        ("Zone Control Demo", dict(zoneNear=40, zoneMid=100, zoneFar=180,
                                   blurRadius=32)),
        ("Chromatic Fringe", dict(chromaAberr=55, blurRadius=30,
                                  catEye=45)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_src(uv);
    vec4 q_st = fx_straight(q_c);
    if (highlightsOn > 0.5) {
        float q_l = fx_luma(q_st.rgb);
        float q_k = smoothstep(highlightThresh * 0.01,
                               highlightThresh * 0.01 + 0.25, q_l);
        vec3 q_boost = ob_sat(q_st.rgb * highlightGain,
                              highlightSat * 0.01);
        q_st.rgb = mix(q_st.rgb, q_boost, q_k);
    }
    return fx_out(q_st);
}
"""),
        (0.25, "fxb", {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, max(blurRadius * 0.9, 1.0), 32);
}
"""),
        (1.0, None, {"fxa": "fxa", "fxb": "fxb"}, RB_DEPTH + RB_IRIS + r"""
float rb_coc(float q_dist, float q_focus) {
    float q_off = q_dist - q_focus;
    float q_c = clamp((abs(q_off) - focusRange * 0.5)
                      / max(1400.0 - focusRange * 0.5, 60.0), 0.0, 1.0);
    q_c *= q_off < 0.0 ? nearBlurScale * 0.01 : farBlurScale * 0.01;
    float q_zone = q_dist < q_focus - focusRange
        ? zoneNear : (q_dist > q_focus + focusRange ? zoneFar : zoneMid);
    return clamp(q_c * (q_zone * 0.01), 0.0, 1.6);
}
vec4 aurea_main(vec2 uv) {
    float q_focus = focusDistance;
    if (useFocusPoint > 0.5) q_focus = rb_depth(focusPoint);
    float q_dist = rb_depth(uv);
    float q_coc = rb_coc(q_dist, q_focus);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) {
        float q_v = clamp((q_dist - mapBlack) / max(mapWhite - mapBlack, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    if (q_vm == 2) return fx_out(vec4(vec3(clamp(q_coc, 0.0, 1.0)), 1.0));
    float q_radius = blurRadius * q_coc;
    vec4 q_sharp = fx_src(uv);
    if (q_radius < 0.6) return q_sharp;
    int q_taps = ob_taps(qualityMode);
    if (irisShape > 2.5 && irisShape < 3.5) q_taps = 64;
    vec2 q_centre_d = uv - vec2(0.5);
    float q_cat = 1.0 - (catEye * 0.01) * clamp(length(q_centre_d) * 1.6, 0.0, 1.0) * 0.55;
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_seed_a = fx_hash(vec2(seed, 4.0)) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_seed_a;
        float q_rr = sqrt(q_t);
        float q_iris = rb_iris(q_ang - polygonRotation, irisShape,
                               float(polygonSides), polygonCurvature * 0.01);
        vec2 q_off = vec2(cos(q_ang), sin(q_ang) * irisAspect)
                   * q_rr * q_radius * q_iris * q_cat;
        vec2 q_suv = uv + fx_uv(q_off);
        float q_tap_coc = rb_coc(rb_depth(q_suv), q_focus);
        // Scatter approximation: a tap contributes fully only if its own
        // circle of confusion reaches this pixel; edgeExpand softens it.
        float q_reach = blurRadius * q_tap_coc;
        float q_w = mix(0.25, 1.0, edgeExpand * 0.01)
                  + (1.0 - mix(0.25, 1.0, edgeExpand * 0.01))
                  * smoothstep(q_reach + 2.0, max(q_reach - 6.0, 0.0),
                               length(q_off));
        if (irisShape < 0.5) q_w *= exp(-2.4 * q_t);
        if (irisShape > 3.5 && shapeLayer_connected) {
            vec2 q_shape_uv = vec2(cos(q_ang), sin(q_ang)) * q_rr * 0.5
                            + vec2(0.5);
            vec4 q_sh = textureLod(shapeLayer, q_shape_uv, 0.0);
            q_w *= shapeChannel < 0.5
                ? fx_luma(fx_straight(q_sh).rgb) : q_sh.a;
            q_w = max(q_w, 0.02);
        }
        vec4 q_tap = textureLod(fxa, q_suv, 0.0);
        if (chromaAberr > 0.5) {
            vec2 q_ca = fx_uv(q_off * (chromaAberr * 0.01) * 0.35);
            q_tap.r = textureLod(fxa, q_suv + q_ca, 0.0).r;
            q_tap.b = textureLod(fxa, q_suv - q_ca, 0.0).b;
        }
        q_sum += q_tap * q_w;
        q_wsum += q_w;
    }
    vec4 q_gather = q_sum / max(q_wsum, 1e-5);
    vec4 q_far = textureLod(fxb, uv, 0.0);
    vec4 q_blur = mix(q_gather, q_far,
                      clamp((q_radius - 30.0) / 70.0, 0.0, 0.65));
    float q_mixk = clamp(q_coc * 1.35, 0.0, 1.0);
    vec4 q_out = mix(q_sharp, q_blur, q_mixk);
    q_out.a = max(q_sharp.a, q_blur.a * q_mixk);
    return q_out;
}
"""),
    ],
    margin=192)

# ---- Flipside -------------------------------------------------------------
FLIPSIDE = plug(
    "flipside", "Flipside", "Rowbyte Buena Depth Cue",
    "Maps a second layer onto the back side of this layer so it can flip "
    "over and reveal it with no gap, with correct back orientation "
    "whether flipped horizontally, vertically or both. The flip itself "
    "is animated here since there is no AE 3D layer rotation.",
    [
        L("backLayer", "Backside Layer"),
        B("flipHorizontal", "Flip Horizontal", True),
        B("flipVertical", "Flip Vertical", False),
        F("flipAngle", "Flip Angle (deg)", 32, -720, 720),
        E("flipAxis", "Flip Axis", ["Vertical (Y)", "Horizontal (X)"], 0),
        P("axisPosition", "Axis Position", [0.5, 0.5]),
        F("perspective", "Perspective (field of view)", 55, 5, 140),
        C("backColor", "Back Colour (no layer)", "#2A6FD4"),
        F("backScale", "Back Layer Scale (%)", 100, 5, 400),
        P("backOffset", "Back Layer Offset", [0.5, 0.5]),
        F("shading", "Shading (%)", 45, 0, 100),
        F("edgeHighlight", "Edge Highlight (%)", 35, 0, 100),
        C("edgeColor", "Edge Colour", "#FFFFFF"),
        F("thickness", "Card Thickness (px)", 3, 0, 60),
        F("shadowAmount", "Drop Shadow (%)", 0, 0, 100),
        F("shadowOffset", "Shadow Offset (px)", 26, 0, 200),
        F("shadowBlur", "Shadow Blur (px)", 30, 0, 200),
        F("reflection", "Floor Reflection (%)", 0, 0, 100),
        F("frontOpacity", "Front Opacity (%)", 100, 0, 100),
        F("backOpacity", "Back Opacity (%)", 100, 0, 100),
        B("autoFlip", "Auto Flip Animation", False),
        F("autoFlipSpeed", "Auto Flip Speed (Hz)", 0.25, 0, 4),
        F("motionBlur", "Motion Blur (%)", 0, 0, 100),
        F("frontScale", "Front Layer Scale (%)", 100, 5, 400),
        P("frontOffset", "Front Layer Offset", [0.5, 0.5]),
        C("frontTint", "Front Tint", "#FFFFFF"),
        C("backTint", "Back Tint", "#FFFFFF"),
        F("edgeSoftness", "Edge Softness (px)", 2, 0, 40),
        F("flipEase", "Auto Flip Ease (%)", 35, 0, 100),
        E("viewMode", "View", ["Result", "Front Only", "Back Only"], 0),
        F("seed", "Random Seed", 2, 0, 999),
    ],
    pr13(
        ("Front Face", dict(flipAngle=0)),
        ("Back Revealed", dict(flipAngle=180)),
        ("Mid Flip Edge", dict(flipAngle=88, edgeHighlight=80, thickness=8)),
        ("Horizontal Flip", dict(flipAxis=1, flipAngle=40, flipVertical=True)),
        ("Card Trick Spin", dict(autoFlip=True, autoFlipSpeed=0.5,
                                 motionBlur=40)),
        ("Slow Reveal", dict(autoFlip=True, autoFlipSpeed=0.12)),
        ("No Back Layer Colour", dict(flipAngle=165, backColor="#E8452C")),
        ("Studio Card Shadow", dict(flipAngle=24, shadowAmount=55,
                                    shadowOffset=40, shadowBlur=48)),
        ("Glossy Floor Card", dict(flipAngle=18, reflection=45,
                                   shadowAmount=30)),
        ("Wide Perspective", dict(perspective=110, flipAngle=48)),
        ("Flat Orthographic", dict(perspective=8, flipAngle=55,
                                   shading=20)),
        ("Mirrored Back", dict(flipAngle=180, flipHorizontal=False)),
        ("Thick Board", dict(flipAngle=72, thickness=22, edgeHighlight=65,
                             edgeColor="#FFD9A0")),
    ),
    [(1.0, None, None, r"""
vec4 rb_card(vec2 q_uv, float q_ang_deg) {
    float q_ang = radians(q_ang_deg);
    float q_cos = cos(q_ang);
    float q_sin = sin(q_ang);
    vec2 q_p = fx_px(q_uv - axisPosition);
    vec2 q_size = aurea.region.zw;
    float q_focal = q_size.y / max(tan(radians(perspective) * 0.5), 0.05);
    bool q_horiz = flipAxis > 0.5;
    float q_along = q_horiz ? q_p.y : q_p.x;
    float q_across = q_horiz ? q_p.x : q_p.y;
    // Inverse-project: find the card coordinate that lands on this pixel.
    float q_denom = q_cos + q_along * q_sin / q_focal;
    float q_card = q_along / max(abs(q_denom), 0.02) * sign(q_denom);
    float q_z = q_card * q_sin;
    float q_persp = q_focal / max(q_focal + q_z, q_focal * 0.15);
    float q_across_card = q_across / max(q_persp, 0.05);
    vec2 q_card_px = q_horiz ? vec2(q_across_card, q_card)
                             : vec2(q_card, q_across_card);
    vec2 q_card_uv = axisPosition + fx_uv(q_card_px);
    bool q_back = q_cos < 0.0;
    vec4 q_col;
    if (viewMode > 0.5 && viewMode < 1.5) q_back = false;
    if (viewMode > 1.5) q_back = true;
    if (!q_back) {
        vec2 q_fuv = frontOffset + (q_card_uv - vec2(0.5))
                   / max(frontScale * 0.01, 0.02);
        q_col = fx_straight(fx_src(q_fuv));
        q_col.rgb *= frontTint.rgb;
        q_col.a *= frontOpacity * 0.01;
    } else {
        vec2 q_buv = q_card_uv;
        if (flipHorizontal > 0.5) q_buv.x = 1.0 - q_buv.x;
        if (flipVertical > 0.5) q_buv.y = 1.0 - q_buv.y;
        q_buv = backOffset + (q_buv - vec2(0.5)) / max(backScale * 0.01, 0.02);
        if (backLayer_connected) {
            q_col = fx_straight(textureLod(backLayer, q_buv, 0.0));
        } else {
            q_col = vec4(backColor.rgb, ob_inside(q_card_uv));
        }
        q_col.rgb *= backTint.rgb;
        q_col.a *= backOpacity * 0.01;
    }
    float q_shade = 1.0 - (shading * 0.01) * (1.0 - abs(q_cos)) * 0.75;
    q_col.rgb *= q_shade;
    // Card edge: bright line where the card is edge-on, plus thickness.
    float q_edge = (1.0 - abs(q_cos));
    float q_edge_line = smoothstep(thickness + edgeSoftness + 1.0, 0.0, abs(q_along))
                      * smoothstep(0.55, 0.95, q_edge)
                      * step(abs(q_across), (q_horiz ? q_size.x : q_size.y) * 0.5);
    q_col.rgb = mix(q_col.rgb, edgeColor.rgb,
                    q_edge_line * (edgeHighlight * 0.01));
    q_col.a = max(q_col.a, q_edge_line * (edgeHighlight * 0.01));
    return q_col;
}
vec4 aurea_main(vec2 uv) {
    float q_ang = flipAngle;
    if (autoFlip > 0.5) {
        float q_phase = aurea.time.x * autoFlipSpeed;
        float q_eased = q_phase + (flipEase * 0.01) * 0.22
                      * sin(q_phase * 6.2831853);
        q_ang += q_eased * 360.0;
    }
    q_ang += (fx_hash(vec2(seed, 5.0)) - 0.5) * 0.001;
    vec4 q_col = rb_card(uv, q_ang);
    if (motionBlur > 0.5) {
        float q_span = (motionBlur * 0.01) * 26.0;
        q_col = (q_col + rb_card(uv, q_ang - q_span)
               + rb_card(uv, q_ang + q_span)) / 3.0;
    }
    vec3 q_out = q_col.rgb;
    float q_a = q_col.a;
    if (shadowAmount > 0.5) {
        vec2 q_suv = uv - fx_uv(vec2(0.0, shadowOffset));
        vec4 q_sh = rb_card(q_suv, q_ang);
        float q_soft = fx_blur_src(q_suv, shadowBlur, 16).a;
        float q_shadow = max(q_sh.a, q_soft) * (shadowAmount * 0.01)
                       * (1.0 - q_a);
        q_out = mix(q_out, vec3(0.0), q_shadow);
        q_a = max(q_a, q_shadow);
    }
    if (reflection > 0.5 && uv.y > axisPosition.y) {
        vec4 q_ref = rb_card(vec2(uv.x, 2.0 * axisPosition.y - uv.y + 0.5),
                             q_ang);
        float q_fade = (reflection * 0.01)
                     * clamp(1.0 - (uv.y - axisPosition.y) * 1.8, 0.0, 1.0);
        q_out = mix(q_out, q_ref.rgb, q_fade * q_ref.a * (1.0 - q_a));
        q_a = max(q_a, q_fade * q_ref.a);
    }
    return fx_out(vec4(max(q_out, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""")],
    margin=160)

# ---- Plexus ---------------------------------------------------------------
PLEXUS = plug(
    "plexus", "Plexus", "Rowbyte Generate",
    "Generative point networks: vertices from a procedural volume or the "
    "layer image, connected by lines and facets within a maximum distance, "
    "with noise and spherical-field effectors, visibility fades and depth "
    "of field. No OBJ, path or light objects or true 3D scene.",
    [
        E("pointsFrom", "Points From",
          ["Grid Volume", "Sphere", "Ring", "Layer Alpha",
           "Layer Luminance", "Emitter Layer"], 0),
        L("emitterLayer", "Emitter Layer"),
        F("emitThreshold", "Emitter Threshold (%)", 30, 0, 100),
        B("invertEmitter", "Invert Emitter", False),
        P("centrePoint", "Centre", [0.5, 0.5]),
        F("radiusPx", "Radius (px)", 420, 20, 2400),
        F("pointSpacing", "Point Spacing (px)", 74, 18, 400),
        F("pointDensity", "Point Density (%)", 82, 1, 100),
        F("jitterAmount", "Jitter (%)", 62, 0, 100),
        I("depthPlanes", "Depth Planes", 3, 1, 3),
        F("depthSpread", "Depth Spread (%)", 55, 0, 160),
        F("orbitX", "Camera Orbit X (deg)", 6, -60, 60),
        F("orbitY", "Camera Orbit Y (deg)", -10, -60, 60),
        A("rotationAngle", "Rotation", 0),
        F("noiseAmount", "Noise Effector (px)", 16, 0, 240),
        F("noiseScale", "Noise Scale (px)", 260, 20, 1600),
        F("noiseSpeed", "Noise Evolution", 0.22, 0, 4),
        P("fieldCentre", "Spherical Field Centre", [0.5, 0.5]),
        F("fieldStrength", "Spherical Field (px)", 0, -400, 400),
        F("fieldRadius", "Field Radius (px)", 300, 20, 1600),
        F("maxDistance", "Maximum Distance (px)", 150, 10, 900),
        F("minDistance", "Minimum Distance (px)", 0, 0, 400),
        I("maxPointsSearch", "Max Points to Search", 4, 1, 4),
        C("linesColor", "Lines Color", "#9FD8FF"),
        B("colorFromVertices", "Get Color From Vertices", False),
        F("linesOpacity", "Lines Opacity (%)", 62, 0, 100),
        F("opacityOverDist", "Opacity Over Distance (curve)", 1.4, 0.2, 4),
        F("lineThickness", "Line Thickness (px)", 1.4, 0.2, 24),
        F("thickOverDist", "Thickness Over Distance (%)", 45, 0, 100),
        B("perspectiveAware", "Perspective Aware", True),
        C("pointsColor", "Points Color", "#FFFFFF"),
        F("pointRadius", "Point Radius (px)", 2.6, 0.2, 40),
        F("pointsOpacity", "Points Opacity (%)", 92, 0, 100),
        E("spriteShape", "Sprite Shape", ["Circle", "Square", "Diamond"], 0),
        F("facetOpacity", "Facets Opacity (%)", 14, 0, 100),
        C("facetColor", "Facets Color", "#3E7FC4"),
        F("nearFade", "Near Fade (%)", 12, 0, 100),
        F("farFade", "Far Fade (%)", 45, 0, 100),
        F("dofAmount", "Depth of Field (px)", 2.5, 0, 40),
        F("glowAmount", "Glow (%)", 40, 0, 300),
        E("compositeMode", "Composite",
          ["Add Over Layer", "Normal Over Layer", "Replace Layer"], 0),
        C("bgColor", "Background Color", "#04060B"),
        F("seed", "Random Seed", 21, 0, 999),
    ],
    pr13(
        ("Constellation", dict(pointSpacing=92, maxDistance=190,
                               linesOpacity=50, facetOpacity=0,
                               pointRadius=3.2)),
        ("Neural Mesh", dict(pointSpacing=58, maxDistance=128,
                             facetOpacity=22, noiseAmount=22)),
        ("Sphere Network", dict(pointsFrom=1, radiusPx=340,
                                pointSpacing=64, orbitY=18)),
        ("Ring Orbit", dict(pointsFrom=2, radiusPx=360, pointSpacing=56,
                            orbitX=24, facetOpacity=8)),
        ("Logo Alpha Points", dict(pointsFrom=3, pointSpacing=34,
                                   maxDistance=84, emitThreshold=45,
                                   facetOpacity=18)),
        ("Image Luminance Web", dict(pointsFrom=4, pointSpacing=42,
                                     emitThreshold=38, colorFromVertices=True)),
        ("Dense Facets", dict(pointSpacing=52, facetOpacity=42,
                              linesOpacity=35, maxDistance=120)),
        ("Sparse Long Lines", dict(pointSpacing=130, maxDistance=330,
                                   pointDensity=55, linesOpacity=70)),
        ("Spherical Repel", dict(fieldStrength=150, fieldRadius=380,
                                 pointSpacing=66)),
        ("Turbulent Field", dict(noiseAmount=64, noiseSpeed=0.7,
                                 pointSpacing=70)),
        ("Mono Technical", dict(linesColor="#E8E8E8", pointsColor="#FFFFFF",
                                facetColor="#8A8A8A", compositeMode=2,
                                bgColor="#0A0A0A")),
        ("Warm Sunset Web", dict(linesColor="#FFB37A",
                                 pointsColor="#FFE3C2",
                                 facetColor="#C45A3E", bgColor="#140806")),
        ("Deep Volume", dict(depthSpread=130, orbitY=-22, orbitX=12,
                             dofAmount=7, farFade=70)),
    ),
    [
        (0.5, "fxa", None, None),  # body filled below (shared plexus field)
        (1.0, None, {"fxa": "fxa"}, None),
    ],
    margin=192)

PLEXUS_FIELD = r"""
vec3 rb_point(vec2 q_cell, float q_plane) {
    vec2 q_hash = fx_hash2(q_cell * 1.37 + vec2(q_plane * 17.31, seed));
    vec2 q_pos = (q_cell + vec2(0.5)
                + (q_hash - vec2(0.5)) * (jitterAmount * 0.01))
               * pointSpacing;
    float q_z = (q_plane - 1.0) * pointSpacing * 1.35
              * (depthSpread * 0.01);
    // Noise effector (evolving) + spherical field effector.
    vec2 q_np = q_pos / max(noiseScale, 10.0)
              + vec2(aurea.time.x * noiseSpeed, seed * 0.43);
    q_pos += (vec2(fx_noise(q_np) + 0.5 * fx_noise(q_np * 2.3),
                   fx_noise(q_np + vec2(7.3, 2.9))
                   + 0.5 * fx_noise(q_np * 2.3 + vec2(3.1, 9.4)))
              / 1.5 - vec2(0.5)) * 2.0 * noiseAmount;
    vec2 q_fc = fx_px(fieldCentre - centrePoint);
    vec2 q_fd = q_pos - q_fc;
    float q_fl = length(q_fd);
    q_pos += (q_fd / max(q_fl, 1.0)) * fieldStrength
           * exp(-q_fl * q_fl / max(fieldRadius * fieldRadius, 100.0));
    // Orbit projection around the centre.
    float q_oy = radians(orbitY);
    float q_ox = radians(orbitX);
    vec2 q_rot = fx_rot(q_pos, rotationAngle);
    float q_x = q_rot.x * cos(q_oy) + q_z * sin(q_oy);
    float q_z2 = -q_rot.x * sin(q_oy) + q_z * cos(q_oy);
    float q_y = q_rot.y * cos(q_ox) - q_z2 * sin(q_ox);
    float q_z3 = q_rot.y * sin(q_ox) + q_z2 * cos(q_ox);
    float q_persp = perspectiveAware > 0.5
        ? clamp(900.0 / max(900.0 + q_z3, 200.0), 0.35, 2.4) : 1.0;
    return vec3(vec2(q_x, q_y) * q_persp, q_z3);
}
float rb_point_exists(vec2 q_cell, float q_plane, vec2 q_pos_px) {
    float q_h = fx_hash(q_cell * 2.91 + vec2(q_plane * 23.7, seed * 1.3));
    if (q_h > pointDensity * 0.01) return 0.0;
    int q_m = int(floor(pointsFrom + 0.5));
    vec2 q_uv = centrePoint + fx_uv(q_pos_px);
    if (q_m == 1) {
        return step(length(q_pos_px), radiusPx);
    }
    if (q_m == 2) {
        float q_d = abs(length(q_pos_px) - radiusPx);
        return 1.0 - smoothstep(pointSpacing * 0.8, pointSpacing * 1.6, q_d);
    }
    if (q_m >= 3) {
        float q_v;
        if (q_m == 3) q_v = fx_src(q_uv).a;
        else if (q_m == 4) q_v = fx_luma(fx_straight(fx_src(q_uv)).rgb);
        else q_v = emitterLayer_connected
            ? fx_straight(textureLod(emitterLayer, q_uv, 0.0)).a : fx_src(q_uv).a;
        if (invertEmitter > 0.5) q_v = 1.0 - q_v;
        return smoothstep(emitThreshold * 0.01 - 0.08,
                          emitThreshold * 0.01 + 0.08, q_v);
    }
    return 1.0;
}
vec3 rb_vertex_color(vec2 q_pos_px) {
    vec2 q_uv = centrePoint + fx_uv(q_pos_px);
    if (colorFromVertices > 0.5)
        return fx_straight(fx_src(q_uv)).rgb;
    return linesColor.rgb;
}
vec4 rb_plexus(vec2 q_uv, float q_soft) {
    vec2 q_p = fx_px(q_uv - centrePoint);
    vec2 q_cell0 = floor(q_p / max(pointSpacing, 8.0));
    vec3 q_acc = vec3(0.0);
    float q_alpha = 0.0;
    int q_planes = int(depthPlanes);
    for (int q_pl = 0; q_pl < 3; ++q_pl) {
        if (q_pl >= q_planes) break;
        float q_plane = float(q_pl) + (q_planes == 1 ? 1.0 : 0.0);
        float q_depth_k = 1.0 - abs(q_plane - 1.0) * 0.5;
        float q_vis = mix(1.0 - farFade * 0.01, 1.0, q_depth_k)
                    * mix(1.0, 1.0 - nearFade * 0.01, step(1.5, q_plane));
        float q_soft_px = q_soft + dofAmount * abs(q_plane - 1.0);
        for (int q_cy = -1; q_cy <= 1; ++q_cy) {
            for (int q_cx = -1; q_cx <= 1; ++q_cx) {
                vec2 q_cell = q_cell0 + vec2(float(q_cx), float(q_cy));
                if (fx_hash(q_cell * 2.91 + vec2(q_plane * 23.7, seed * 1.3))
                    > pointDensity * 0.01) continue;
                vec3 q_a3 = rb_point(q_cell, q_plane);
                float q_ex = rb_point_exists(q_cell, q_plane, q_a3.xy);
                if (q_ex < 0.01) continue;
                // Lines to right / down / diagonal neighbours.
                for (int q_dir = 0; q_dir < 4; ++q_dir) {
                    if (q_dir >= int(maxPointsSearch)) break;
                    vec2 q_off = q_dir == 0 ? vec2(1.0, 0.0)
                               : (q_dir == 1 ? vec2(0.0, 1.0)
                               : (q_dir == 2 ? vec2(1.0, 1.0) : vec2(1.0, -1.0)));
                    if (fx_hash((q_cell + q_off) * 2.91
                                + vec2(q_plane * 23.7, seed * 1.3))
                        > pointDensity * 0.01) continue;
                    vec3 q_b3 = rb_point(q_cell + q_off, q_plane);
                    float q_exb = rb_point_exists(q_cell + q_off, q_plane, q_b3.xy);
                    float q_len = length(q_b3.xy - q_a3.xy);
                    if (q_exb < 0.01 || q_len > maxDistance
                        || q_len < minDistance) continue;
                    float q_d = rb_seg(q_p, q_a3.xy, q_b3.xy);
                    float q_fade = pow(clamp(1.0 - q_len / max(maxDistance, 1.0),
                                             0.0, 1.0), opacityOverDist);
                    float q_th = lineThickness
                        * (1.0 - (thickOverDist * 0.01)
                           * clamp(q_len / max(maxDistance, 1.0), 0.0, 1.0));
                    float q_line = (1.0 - smoothstep(q_th * 0.5,
                        q_th * 0.5 + 1.0 + q_soft_px, q_d))
                        * q_fade * (linesOpacity * 0.01) * q_vis
                        * q_ex * q_exb;
                    vec3 q_lcol = mix(rb_vertex_color(q_a3.xy),
                                      rb_vertex_color(q_b3.xy), 0.5);
                    q_acc += q_lcol * q_line;
                    q_alpha = max(q_alpha, q_line);
                    // Facet: faint fill of the cell triangle.
                    if (q_dir == 2 && facetOpacity > 0.5) {
                        vec3 q_c3 = rb_point(q_cell + vec2(1.0, 0.0), q_plane);
                        vec2 q_e0 = q_b3.xy - q_a3.xy;
                        vec2 q_e1 = q_c3.xy - q_a3.xy;
                        vec2 q_ep = q_p - q_a3.xy;
                        float q_den = q_e0.x * q_e1.y - q_e0.y * q_e1.x;
                        if (abs(q_den) > 1.0) {
                            float q_u = (q_ep.x * q_e1.y - q_ep.y * q_e1.x) / q_den;
                            float q_v = (q_e0.x * q_ep.y - q_e0.y * q_ep.x) / q_den;
                            float q_in = step(0.0, q_u) * step(0.0, q_v)
                                       * step(q_u + q_v, 1.0);
                            float q_fa = q_in * (facetOpacity * 0.01)
                                       * q_fade * q_vis;
                            q_acc += facetColor.rgb * q_fa;
                            q_alpha = max(q_alpha, q_fa);
                        }
                    }
                }
                // Point / sprite.
                vec2 q_dp = q_p - q_a3.xy;
                float q_pd;
                int q_ss = int(floor(spriteShape + 0.5));
                if (q_ss == 1) q_pd = max(abs(q_dp.x), abs(q_dp.y));
                else if (q_ss == 2) q_pd = (abs(q_dp.x) + abs(q_dp.y)) * 0.7071;
                else q_pd = length(q_dp);
                float q_pt = (1.0 - smoothstep(pointRadius,
                    pointRadius + 1.0 + q_soft_px, q_pd))
                    * (pointsOpacity * 0.01) * q_vis * q_ex;
                q_acc += pointsColor.rgb * q_pt;
                q_alpha = max(q_alpha, q_pt);
            }
        }
    }
    return vec4(q_acc, clamp(q_alpha, 0.0, 1.0));
}
"""
PLEXUS["passes"] = [
    (0.5, "fxa", None, RB_IRIS + PLEXUS_FIELD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_p = rb_plexus(uv, 7.0);
    return fx_out(vec4(q_p.rgb * (glowAmount * 0.01), q_p.a));
}
"""),
    (1.0, None, {"fxa": "fxa"}, RB_IRIS + PLEXUS_FIELD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_p = rb_plexus(uv, 0.0);
    vec4 q_glow = fx_blur_tex(fxa, uv, 34.0, 20);
    vec3 q_web = q_p.rgb + q_glow.rgb * 0.55;
    vec4 q_src = fx_src(uv);
    vec3 q_base = fx_straight(q_src).rgb;
    int q_cm = int(floor(compositeMode + 0.5));
    vec3 q_col;
    float q_a;
    if (q_cm == 2) {
        q_col = bgColor.rgb + q_web;
        q_a = max(1.0, q_p.a);
    } else if (q_cm == 1) {
        q_col = mix(q_base, q_web, clamp(q_p.a, 0.0, 1.0));
        q_a = max(q_src.a, q_p.a);
    } else {
        q_col = q_base + q_web;
        q_a = max(q_src.a, q_p.a);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""),
]

# ---- Rack Focus -----------------------------------------------------------
RACK_FOCUS = plug(
    "rack-focus", "Rack Focus", "Rowbyte Buena Depth Cue",
    "Depth-of-field focus pulls: near and far planes blur by Blur Amount "
    "with focal bias, circle-of-confusion aperture shapes and anamorphic "
    "breathing. Depth comes from a map layer or the image itself, not AE "
    "3D layer positions.",
    [
        F("focalPlane", "Focal Plane", 1000, 0, 6000),
        F("focalThickness", "Focal Plane Thickness", 420, 0, 4000),
        F("nearOutPlane", "Near Out-of-Focus Plane", 250, -1000, 6000),
        F("nearInPlane", "Near In-Focus Plane", 790, -1000, 6000),
        F("farInPlane", "Far In-Focus Plane", 1210, 0, 8000),
        F("farOutPlane", "Far Out-of-Focus Plane", 2100, 0, 9000),
        F("blurAmount", "Blur Amount (px)", 30, 0, 240),
        F("focalBias", "Focal Bias", 1.25, 0.2, 4),
        F("cocThreshold", "Circle of Confusion Threshold (%)", 58, 0, 100),
        F("cocDiameter", "Circle of Confusion Diameter (px)", 34, 0, 240),
        I("apertureBlades", "Number of Aperture Blades (0 = circular)", 6, 0, 9),
        A("bladeAngle", "Aperture Blade Angle", 0),
        F("edgeSoftness", "Edge Softness (%)", 35, 0, 100),
        B("anamorphicLens", "Simulate Anamorphic Lens", False),
        B("anamorphicBreathing", "Simulate Anamorphic Breathing", False),
        F("maxScaleAmount", "Maximum Scale Amount (%)", 12, 0, 80),
        F("inputGamma", "Input Gamma", 1.0, 0.2, 3),
    ] + DEPTH_PARAMS + [
        F("nearBlurScale", "Near Blur Scale (%)", 100, 0, 300),
        F("highlightGain", "Highlight Gain (x)", 2.2, 0, 10),
        E("qualityMode", "Quality",
          ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)",
           "Ultra (64 taps)"], 1),
        E("viewMode", "View", ["Result", "Blur Map", "Depth Map"], 0),
        F("seed", "Random Seed", 15, 0, 999),
    ],
    pr13(
        ("Portrait Rack", dict(focalPlane=850, blurAmount=38,
                               apertureBlades=9)),
        ("Foreground Bokeh", dict(nearBlurScale=190, blurAmount=44,
                                  cocDiameter=60, highlightGain=3.4)),
        ("Deep Focus Slight", dict(blurAmount=12, focalThickness=900)),
        ("Shallow Slice", dict(focalThickness=90, blurAmount=42,
                               focalBias=1.8)),
        ("Anamorphic Night", dict(anamorphicLens=True,
                                  anamorphicBreathing=True,
                                  maxScaleAmount=22, blurAmount=36)),
        ("Circular Bokeh", dict(apertureBlades=0, cocDiameter=52,
                                highlightGain=3)),
        ("Hexagon Aperture", dict(apertureBlades=6, bladeAngle=15,
                                  cocDiameter=48)),
        ("Ground Plane Rack", dict(depthSource=3, focalPlane=900,
                                   blurAmount=34)),
        ("Radial Focus", dict(depthSource=4, focalPlane=700,
                              blurAmount=30)),
        ("Far Background Melt", dict(farOutPlane=1500, blurAmount=52,
                                     focalBias=0.8)),
        ("Near Macro", dict(focalPlane=420, nearOutPlane=60,
                            nearInPlane=300, farInPlane=560,
                            farOutPlane=1100, blurAmount=40)),
        ("Soft Edge CoC", dict(edgeSoftness=85, cocDiameter=44,
                               highlightGain=2.6)),
        ("Blur Map Preview", dict(viewMode=1)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_st = fx_straight(fx_src(uv));
    q_st.rgb = pow(max(q_st.rgb, vec3(0.0)), vec3(inputGamma));
    float q_l = fx_luma(q_st.rgb);
    float q_k = smoothstep(cocThreshold * 0.01,
                           cocThreshold * 0.01 + 0.3, q_l);
    q_st.rgb = mix(q_st.rgb, q_st.rgb * highlightGain, q_k);
    return fx_out(q_st);
}
"""),
        (1.0, None, {"fxa": "fxa"}, RB_DEPTH + RB_IRIS + r"""
float rb_blur_k(float q_dist) {
    float q_near_in = 0.5 * ((focalPlane - focalThickness * 0.5) + nearInPlane);
    float q_far_in = 0.5 * ((focalPlane + focalThickness * 0.5) + farInPlane);
    float q_k = 0.0;
    if (q_dist < q_near_in) {
        q_k = clamp((q_near_in - q_dist)
                    / max(q_near_in - nearOutPlane, 1.0), 0.0, 1.0);
        q_k *= nearBlurScale * 0.01;
    } else if (q_dist > q_far_in) {
        q_k = clamp((q_dist - q_far_in)
                    / max(farOutPlane - q_far_in, 1.0), 0.0, 1.0);
    }
    return pow(clamp(q_k, 0.0, 1.4), focalBias);
}
vec4 aurea_main(vec2 uv) {
    float q_dist = rb_depth(uv);
    float q_k = rb_blur_k(q_dist);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(clamp(q_k, 0.0, 1.0)), 1.0));
    if (q_vm == 2) {
        float q_v = clamp((q_dist - mapBlack) / max(mapWhite - mapBlack, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    vec2 q_wuv = uv;
    if (anamorphicBreathing > 0.5) {
        float q_stretch = 1.0 + (maxScaleAmount * 0.01) * q_k;
        q_wuv.y = 0.5 + (uv.y - 0.5) / q_stretch;
    }
    vec4 q_sharp = fx_src(q_wuv);
    float q_radius = max(blurAmount * q_k,
                         cocDiameter * q_k * 0.5);
    if (q_radius < 0.6) return q_sharp;
    int q_taps = ob_taps(qualityMode);
    float q_aspect = anamorphicLens > 0.5 ? 0.55 : 1.0;
    float q_shape = apertureBlades < 0.5 ? 1.0 : 2.0;
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_seed_a = fx_hash(vec2(seed, 6.0)) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_seed_a;
        float q_iris = rb_iris(q_ang - bladeAngle, q_shape,
                               max(float(apertureBlades), 3.0),
                               edgeSoftness * 0.01);
        vec2 q_off = vec2(cos(q_ang), sin(q_ang) * q_aspect)
                   * sqrt(q_t) * q_radius * q_iris;
        vec2 q_suv = q_wuv + fx_uv(q_off);
        float q_tap_k = rb_blur_k(rb_depth(q_suv));
        float q_w = 0.3 + 0.7 * smoothstep(q_radius + 2.0,
                                           max(q_radius * q_tap_k - 4.0, 0.0),
                                           length(q_off));
        q_w *= mix(1.0, exp(-1.6 * q_t), edgeSoftness * 0.01);
        q_sum += textureLod(fxa, q_suv, 0.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    vec4 q_out = mix(q_sharp, q_blur, clamp(q_k * 1.3, 0.0, 1.0));
    q_out.a = max(q_sharp.a, q_blur.a * clamp(q_k, 0.0, 1.0));
    return q_out;
}
"""),
    ],
    margin=192)

# ---- Separate RGB ---------------------------------------------------------
def _chan_params(name, dx, dy, distort):
    return [
        F(f"{name}OffsetX", f"{name.title()} Offset X (px)", dx, -600, 600),
        F(f"{name}OffsetY", f"{name.title()} Offset Y (px)", dy, -600, 600),
        F(f"{name}Scale", f"{name.title()} Scale (%)", 100, 20, 300),
        A(f"{name}Rotation", f"{name.title()} Rotation", 0),
        F(f"{name}Blur", f"{name.title()} Blur (px)", 0, 0, 80),
        F(f"{name}Opacity", f"{name.title()} Opacity / Fade (%)", 100, 0, 200),
        F(f"{name}Distort", f"{name.title()} Lens Distortion (%)", distort, -60, 60),
    ]


SEPARATE_RGB = plug(
    "separate-rgb", "Separate RGB", "Rowbyte Stylize",
    "Move, rotate, scale, blur, blend, fade and distort the red, green "
    "and blue channels independently in one layer - the easy way to make "
    "chromatic aberration and colour-split effects, with grown boundaries.",
    [P("anchorPoint", "Anchor Point", [0.5, 0.5])]
    + _chan_params("red", -7, 0, 2.2)
    + _chan_params("green", 0, 0, 0)
    + _chan_params("blue", 7, 0, -2.2)
    + [
        E("channelBlend", "Channel Blend",
          ["Add (screen-like)", "Maximum", "Average"], 0),
        F("radialSplit", "Radial Chromatic Split (px)", 5, 0, 200),
        P("splitCentre", "Split Centre", [0.5, 0.5]),
        F("wobbleAmount", "Wobble (px)", 0, 0, 80),
        F("wobbleSpeed", "Wobble Speed (Hz)", 1.2, 0, 12),
        C("redTint", "Red Channel Tint", "#FF0000"),
        C("greenTint", "Green Channel Tint", "#00FF00"),
        C("blueTint", "Blue Channel Tint", "#0000FF"),
        F("tintAmount", "Tint Amount (%)", 100, 0, 100),
        E("edgeMode", "Edge Mode",
          ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
        B("blackBackground", "Black Background", False),
        F("seed", "Random Seed", 1, 0, 999),
    ],
    pr13(
        ("Classic Chromatic Aberration", dict(radialSplit=14, redDistort=4,
                                              blueDistort=-4)),
        ("Anaglyph 3D", dict(redOffsetX=-22, blueOffsetX=22, greenOffsetX=22,
                             radialSplit=0)),
        ("RGB Glitch Split", dict(redOffsetX=-34, redOffsetY=8,
                                  blueOffsetX=30, blueOffsetY=-10,
                                  wobbleAmount=10)),
        ("Soft Channel Blur", dict(redBlur=14, blueBlur=14, redOffsetX=-12,
                                   blueOffsetX=12)),
        ("Rotated Channels", dict(redRotation=4, blueRotation=-4,
                                  redOffsetX=0, blueOffsetX=0)),
        ("Scaled Fringe", dict(redScale=104, blueScale=96, redOffsetX=0,
                               blueOffsetX=0, radialSplit=0)),
        ("Faded Red", dict(redOpacity=35, redOffsetX=-16)),
        ("Lens Distortion Only", dict(redOffsetX=0, blueOffsetX=0,
                                      redDistort=9, blueDistort=-9,
                                      radialSplit=0)),
        ("Vertical Split", dict(redOffsetX=0, blueOffsetX=0, redOffsetY=-16,
                                blueOffsetY=16)),
        ("Custom Tints", dict(redTint="#FF7A00", greenTint="#00FFC8",
                              blueTint="#7A00FF", redOffsetX=-14,
                              blueOffsetX=14)),
        ("Wobbling Signal", dict(wobbleAmount=16, wobbleSpeed=3,
                                 redOffsetX=-10, blueOffsetX=10)),
        ("Extreme Separation", dict(redOffsetX=-90, blueOffsetX=90,
                                    greenOffsetY=40, blackBackground=True)),
        ("Subtle Lens Fringe", dict(redOffsetX=-2, blueOffsetX=2,
                                    radialSplit=3, redDistort=1,
                                    blueDistort=-1)),
    ),
    [(1.0, None, None, r"""
vec2 rb_chan_uv(vec2 q_uv, float q_ox, float q_oy, float q_scale,
                float q_rot, float q_distort, float q_chan) {
    vec2 q_p = fx_px(q_uv - anchorPoint);
    q_p = fx_rot(q_p, -q_rot);
    q_p /= max(q_scale * 0.01, 0.05);
    float q_r2 = dot(q_p, q_p) / max(aurea.region.w * aurea.region.w, 1.0);
    q_p *= 1.0 + (q_distort * 0.01) * q_r2 * 2.2;
    vec2 q_radial = fx_px(q_uv - splitCentre);
    float q_rl = length(q_radial);
    q_p += (q_radial / max(q_rl, 1.0)) * radialSplit * q_chan
         * clamp(q_rl / max(aurea.region.w * 0.5, 1.0), 0.0, 1.4);
    if (wobbleAmount > 0.1) {
        float q_ph = aurea.time.x * wobbleSpeed * 6.2831853
                   + q_chan * 2.1 + seed;
        q_p += vec2(sin(q_ph), cos(q_ph * 1.31)) * wobbleAmount;
    }
    vec2 q_out = anchorPoint + fx_uv(q_p)
               - fx_uv(vec2(q_ox, q_oy));
    return ob_edge_uv(q_out, edgeMode);
}
float rb_chan_sample(vec2 q_uv, float q_blur, int q_ch) {
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_v = q_ch == 0 ? q_c.r : (q_ch == 1 ? q_c.g : q_c.b);
    if (q_blur > 0.4) {
        vec2 q_o = fx_uv(vec2(q_blur));
        vec4 q_s = fx_straight(fx_src(q_uv + vec2(q_o.x, 0.0)))
                 + fx_straight(fx_src(q_uv - vec2(q_o.x, 0.0)))
                 + fx_straight(fx_src(q_uv + vec2(0.0, q_o.y)))
                 + fx_straight(fx_src(q_uv - vec2(0.0, q_o.y)));
        float q_bv = q_ch == 0 ? q_s.r : (q_ch == 1 ? q_s.g : q_s.b);
        q_v = mix(q_v, q_bv * 0.25, clamp(q_blur / 18.0, 0.0, 0.9));
    }
    return q_v;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_ruv = rb_chan_uv(uv, redOffsetX, redOffsetY, redScale,
                            redRotation, redDistort, -1.0);
    vec2 q_guv = rb_chan_uv(uv, greenOffsetX, greenOffsetY, greenScale,
                            greenRotation, greenDistort, 0.0);
    vec2 q_buv = rb_chan_uv(uv, blueOffsetX, blueOffsetY, blueScale,
                            blueRotation, blueDistort, 1.0);
    vec3 q_parts = vec3(
        rb_chan_sample(q_ruv, redBlur, 0) * (redOpacity * 0.01),
        rb_chan_sample(q_guv, greenBlur, 1) * (greenOpacity * 0.01),
        rb_chan_sample(q_buv, blueBlur, 2) * (blueOpacity * 0.01));
    vec3 q_tinted = redTint.rgb * q_parts.r + greenTint.rgb * q_parts.g
                  + blueTint.rgb * q_parts.b;
    vec3 q_col = mix(q_parts, q_tinted, tintAmount * 0.01);
    int q_bm = int(floor(channelBlend + 0.5));
    if (q_bm == 1) q_col = max(q_col, q_parts);
    else if (q_bm == 2) q_col = (q_col + q_parts) * 0.5;
    float q_a = max(fx_src(q_ruv).a, max(fx_src(q_guv).a, fx_src(q_buv).a));
    if (blackBackground > 0.5) q_a = 1.0;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""")],
    margin=160)

# ---- Stipple --------------------------------------------------------------
STIPPLE = plug(
    "stipple", "Stipple", "Rowbyte Stylize",
    "Temporally coherent image stippling driven by the footage: dots "
    "gather where the image is dark, relax down the tone gradient, and "
    "can stretch, resize and recolour with their velocity. Approximates "
    "the original physics simulation with a tone-gated lattice.",
    [
        F("dotSpacing", "Dot Spacing (px)", 11, 3, 80),
        F("density", "Density (%)", 88, 1, 200),
        F("dotSize", "Dot Size (%)", 78, 5, 220),
        F("sizeFromDark", "Size From Darkness (%)", 55, 0, 100),
        F("sizeRandom", "Size Randomness (%)", 22, 0, 90),
        E("dotShape", "Dot Shape",
          ["Circle", "Square", "Diamond", "Cross", "Sprite Layer"], 0),
        L("spriteLayer", "Sprite Layer"),
        F("stretchAmount", "Stretch / Trails (%)", 30, 0, 100),
        A("stretchAngle", "Stretch Angle (flat areas)", -30),
        F("velocitySize", "Size From Velocity (%)", 25, 0, 100),
        F("velocityColor", "Colour From Velocity (%)", 0, 0, 100),
        C("velocityTint", "Velocity Tint", "#FF5A2A"),
        F("softness", "Dot Softness (px)", 1.1, 0, 10),
        F("relaxation", "Relaxation (%)", 55, 0, 100),
        F("jitterAmount", "Jitter (%)", 46, 0, 100),
        F("orderRandom", "Order Randomness (%)", 35, 0, 100),
        F("toneSmoothing", "Tone Smoothing (px)", 14, 0, 120),
        F("contrast", "Contrast (%)", 112, 0, 300),
        F("brightness", "Brightness (%)", 100, 0, 300),
        F("toneGamma", "Gamma", 1.05, 0.2, 3),
        B("dotsInBright", "Dots In Bright Areas (invert)", False),
        F("driftAmount", "Drift (px)", 3, 0, 60),
        F("driftSpeed", "Drift Speed", 0.35, 0, 4),
        E("colorMode", "Dot Colour", ["Ink", "Source", "Gradient"], 0),
        C("inkColor", "Ink Colour", "#14161C"),
        G("stippleGradient", "Gradient"),
        F("dotOpacity", "Dot Opacity (%)", 96, 0, 100),
        E("bgMode", "Background", ["Paper", "Transparent", "Source Image"], 0),
        C("paperColor", "Paper Colour", "#F4F0E6"),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("seed", "Random Seed", 17, 0, 999),
    ],
    pr13(
        ("Fine Ink Stipple", dict(dotSpacing=7, density=95, dotSize=62)),
        ("Coarse Poster", dict(dotSpacing=20, dotSize=95, contrast=135)),
        ("Colour Stipple", dict(colorMode=1, bgMode=0,
                                paperColor="#101216", dotSpacing=12)),
        ("Gradient Ink", dict(colorMode=2, dotSpacing=11)),
        ("Velocity Trails", dict(stretchAmount=85, velocitySize=60,
                                 velocityColor=55, driftAmount=14)),
        ("Inverted Stars", dict(dotsInBright=True, inkColor="#FFFFFF",
                                paperColor="#06080F", dotSpacing=10)),
        ("Transparent Overlay", dict(bgMode=1, dotSpacing=10)),
        ("Source Underlay", dict(bgMode=2, dotOpacity=70, dotSpacing=12)),
        ("Square Marks", dict(dotShape=1, dotSpacing=13)),
        ("Diamond Marks", dict(dotShape=2, dotSpacing=13, stretchAmount=10)),
        ("Sparse Sketch", dict(density=42, dotSpacing=15, contrast=90,
                               brightness=112)),
        ("Dense Shadow Mass", dict(density=150, dotSpacing=9, dotSize=105,
                                   sizeFromDark=80)),
        ("Drifting Particles", dict(driftAmount=22, driftSpeed=1.1,
                                    stretchAmount=55, jitterAmount=70)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(toneSmoothing, 1.0), 24);
}
"""),
        (1.0, None, {"fxa": "fxa"}, r"""
float rb_tone(vec2 q_uv) {
    vec3 q_c = fx_straight(textureLod(fxa, q_uv, 0.0)).rgb;
    float q_v = fx_luma(q_c);
    q_v = pow(clamp(q_v, 0.0, 1.0), toneGamma);
    q_v = clamp((q_v - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    q_v = clamp(q_v * (brightness * 0.01), 0.0, 1.0);
    return dotsInBright > 0.5 ? q_v : 1.0 - q_v;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_sp = max(dotSpacing, 2.0);
    vec2 q_cell0 = floor(q_px / q_sp);
    vec3 q_bg = paperColor.rgb;
    if (bgMode > 1.5) q_bg = fx_straight(fx_src(uv)).rgb;
    vec3 q_col = q_bg;
    float q_alpha = bgMode > 0.5 && bgMode < 1.5 ? 0.0 : 1.0;
    float q_best = 0.0;
    for (int q_cy = -1; q_cy <= 1; ++q_cy) {
        for (int q_cx = -1; q_cx <= 1; ++q_cx) {
            vec2 q_cell = q_cell0 + vec2(float(q_cx), float(q_cy));
            vec2 q_hash = fx_hash2(q_cell * 1.61 + seed);
            vec2 q_centre = (q_cell + vec2(0.5)
                + (q_hash - vec2(0.5)) * (jitterAmount * 0.01)) * q_sp;
            vec2 q_cuv = fx_uv(q_centre);
            float q_tone = rb_tone(q_cuv);
            // Ordered threshold: blue-noise-like admission by tone.
            float q_order = mix(fx_hash(q_cell * 3.77 + seed * 2.3),
                                ob_bayer8(q_cell), 1.0 - orderRandom * 0.01);
            float q_admit = step(q_order,
                                 clamp(q_tone * (density * 0.01) * 1.25, 0.0, 1.0));
            if (q_admit < 0.5) continue;
            // Relaxation: slide down the tone gradient (towards dark).
            vec2 q_go = fx_uv(vec2(q_sp));
            vec2 q_grad = vec2(rb_tone(q_cuv + vec2(q_go.x, 0.0))
                             - rb_tone(q_cuv - vec2(q_go.x, 0.0)),
                               rb_tone(q_cuv + vec2(0.0, q_go.y))
                             - rb_tone(q_cuv - vec2(0.0, q_go.y)));
            q_centre += q_grad * q_sp * (relaxation * 0.01) * 0.9;
            vec2 q_drift = vec2(fx_noise(q_cell * 0.37
                    + vec2(aurea.time.x * driftSpeed, seed)),
                fx_noise(q_cell * 0.41
                    + vec2(seed, aurea.time.x * driftSpeed))) - vec2(0.5);
            q_centre += q_drift * driftAmount * 2.0;
            vec2 q_vel = q_grad * 2.2 + q_drift * (driftAmount / max(q_sp, 1.0));
            float q_speed = clamp(length(q_vel), 0.0, 1.6);
            float q_r = q_sp * 0.5 * (dotSize * 0.01);
            q_r *= mix(1.0, 0.3 + 1.05 * q_tone, sizeFromDark * 0.01);
            q_r *= 1.0 + (fx_hash(q_cell + seed * 3.1) - 0.5)
                       * (sizeRandom * 0.01);
            q_r *= 1.0 + (velocitySize * 0.01) * q_speed * 0.7;
            vec2 q_local = q_px - q_centre;
            // Stretch along velocity (or the flat-area angle).
            vec2 q_dir = q_speed > 0.08 ? normalize(q_vel)
                                        : fx_dir(stretchAngle);
            vec2 q_rot = vec2(dot(q_local, q_dir),
                              dot(q_local, vec2(-q_dir.y, q_dir.x)));
            q_rot.x /= 1.0 + (stretchAmount * 0.01) * (0.4 + q_speed);
            int q_sm = int(floor(dotShape + 0.5));
            float q_d;
            if (q_sm == 1) q_d = max(abs(q_rot.x), abs(q_rot.y)) - q_r;
            else if (q_sm == 2) q_d = (abs(q_rot.x) + abs(q_rot.y)) * 0.7071 - q_r;
            else if (q_sm == 3) {
                vec2 q_a2 = abs(q_rot);
                q_d = min(max(q_a2.x - q_r, q_a2.y - q_r * 0.32),
                          max(q_a2.y - q_r, q_a2.x - q_r * 0.32));
            } else if (q_sm == 4 && spriteLayer_connected) {
                vec2 q_suv = q_rot / max(q_r * 2.0, 1.0) + vec2(0.5);
                float q_sa = textureLod(spriteLayer, q_suv, 0.0).a;
                q_d = (0.5 - q_sa) * q_r;
            } else {
                q_d = length(q_rot) - q_r;
            }
            float q_mask = (1.0 - smoothstep(-softness, softness, q_d))
                         * (dotOpacity * 0.01);
            if (q_mask <= q_best) continue;
            q_best = q_mask;
            vec3 q_dot;
            int q_cm = int(floor(colorMode + 0.5));
            if (q_cm == 1) q_dot = fx_straight(fx_src(q_cuv)).rgb;
            else if (q_cm == 2) q_dot = fx_straight(
                stippleGradient(clamp(q_tone, 0.0, 1.0))).rgb;
            else q_dot = inkColor.rgb;
            q_dot = mix(q_dot, velocityTint.rgb,
                        (velocityColor * 0.01) * clamp(q_speed, 0.0, 1.0));
            q_col = mix(q_col, q_dot, q_mask);
            q_alpha = max(q_alpha, q_mask);
        }
    }
    if (keepAlpha > 0.5) q_alpha *= fx_src(uv).a;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""),
    ],
    margin=64)

# ---- TVPixel --------------------------------------------------------------
TVPIXEL = plug(
    "tvpixel", "TVPixel", "Rowbyte Stylize",
    "Pixelates the image into red, green and blue sub-pixels like a real "
    "TV or LCD screen, with custom pixel size, aperture-grille, shadow-"
    "mask, slot-mask and LED layouts, scan lines, bloom and phosphor "
    "persistence.",
    [
        F("pixelSizeX", "Pixel Size X (px)", 12, 3, 160),
        F("pixelSizeY", "Pixel Size Y (px)", 12, 3, 160),
        E("maskType", "Mask Type",
          ["Aperture Grille", "Shadow Mask", "Slot Mask", "LCD Stripe",
           "LED Dots"], 0),
        F("gapAmount", "Gap (%)", 22, 0, 85),
        F("maskStrength", "Mask Strength (%)", 88, 0, 100),
        E("subpixelOrder", "Subpixel Order", ["RGB", "BGR"], 0),
        E("samplingMode", "Sampling", ["Averaged", "Centre"], 0),
        F("scanlineAmount", "Scan Lines (%)", 26, 0, 100),
        F("scanlineSize", "Scan Line Size (px)", 3, 1, 32),
        F("screenBloom", "Bloom (%)", 38, 0, 300),
        F("screenBloomRadius", "Bloom Radius (px)", 30, 0, 240),
        F("curvature", "Screen Curvature (%)", 0, 0, 60),
        F("brightness", "Brightness (%)", 112, 0, 300),
        F("brightnessComp", "Brightness Compensation (%)", 45, 0, 200),
        F("phosphorDecay", "Phosphor Persistence (%)", 18, 0, 95),
        F("subpixelSoft", "Subpixel Softness (%)", 30, 0, 100),
        A("gridAngle", "Grid Angle", 0),
        P("gridOffset", "Grid Offset", [0.5, 0.5]),
        C("bgColor", "Background Colour", "#030405"),
        B("transparentBg", "Transparent Background", False),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("redGain", "Red Subpixel Gain (%)", 100, 0, 300),
        F("greenGain", "Green Subpixel Gain (%)", 100, 0, 300),
        F("blueGain", "Blue Subpixel Gain (%)", 100, 0, 300),
        F("flickerAmount", "Refresh Flicker (%)", 6, 0, 100),
        F("interlaceAmount", "Interlace Offset (px)", 0, 0, 40),
        F("moireAmount", "Moire Pattern (%)", 0, 0, 100),
        F("moireScale", "Moire Scale (px)", 7, 1, 60),
        F("convergence", "Convergence Error (px)", 0, 0, 40),
        F("screenVignette", "Screen Vignette (%)", 18, 0, 100),
        F("seed", "Random Seed", 3, 0, 999),
    ],
    pr13(
        ("CRT Aperture Grille", dict(maskType=0, pixelSizeX=10,
                                     pixelSizeY=10, curvature=18,
                                     scanlineAmount=40)),
        ("Shadow Mask Arcade", dict(maskType=1, pixelSizeX=14,
                                    pixelSizeY=14, gapAmount=34)),
        ("Slot Mask TV", dict(maskType=2, pixelSizeX=13, pixelSizeY=16)),
        ("LCD Close-Up", dict(maskType=3, pixelSizeX=18, pixelSizeY=18,
                              gapAmount=14, scanlineAmount=0)),
        ("LED Billboard", dict(maskType=4, pixelSizeX=24, pixelSizeY=24,
                               screenBloom=70, gapAmount=30)),
        ("BGR Panel", dict(subpixelOrder=1, maskType=3, pixelSizeX=15,
                           pixelSizeY=15)),
        ("Fine Broadcast", dict(pixelSizeX=6, pixelSizeY=6,
                                scanlineAmount=35, screenBloom=22)),
        ("Chunky Retro", dict(pixelSizeX=30, pixelSizeY=30, gapAmount=28,
                              brightness=118)),
        ("Curved Tube", dict(curvature=38, maskType=1, scanlineAmount=45,
                             screenBloom=55)),
        ("Phosphor Trails", dict(phosphorDecay=72, screenBloom=60,
                                 maskType=0)),
        ("Transparent Screen", dict(transparentBg=True, pixelSizeX=14,
                                    pixelSizeY=14)),
        ("Angled Macro Shot", dict(gridAngle=7, pixelSizeX=20,
                                   pixelSizeY=20, maskType=3)),
        ("Dark Room Glow", dict(screenBloom=120, screenBloomRadius=70,
                                brightness=96, maskStrength=95)),
    ),
    [
        (0.5, "fxa", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(max(pixelSizeX, pixelSizeY) * 0.42, 1.0), 24);
}
"""),
        (0.25, "fxb", None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_bright(fx_src(uv), 0.16, 0.35);
}
"""),
        (1.0, None, {"fxa": "fxa", "fxb": "fxb"}, r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_c = uv - vec2(0.5);
    vec2 q_wuv = uv + q_c * dot(q_c, q_c) * (curvature * 0.01) * 0.9;
    vec2 q_px = fx_rot(fx_px(q_wuv - gridOffset), -gridAngle);
    vec2 q_size = vec2(max(pixelSizeX, 2.0), max(pixelSizeY, 2.0));
    vec2 q_cell = floor(q_px / q_size);
    vec2 q_local = fract(q_px / q_size);
    int q_mt = int(floor(maskType + 0.5));
    if (q_mt == 1) q_local.x = fract(q_local.x + mod(q_cell.y, 2.0) * 0.5);
    if (q_mt == 2) q_local.y = fract(q_local.y + mod(q_cell.x, 2.0) * 0.5);
    vec2 q_centre_px = (q_cell + vec2(0.5)) * q_size;
    vec2 q_centre_uv = gridOffset + fx_uv(fx_rot(q_centre_px, gridAngle));
    if (interlaceAmount > 0.1) {
        float q_row = mod(floor(fx_px(uv).y / max(scanlineSize, 1.0)), 2.0);
        q_centre_uv.x += fx_uv(vec2((q_row - 0.5) * interlaceAmount, 0.0)).x;
    }
    if (convergence > 0.1) q_centre_uv.x += fx_uv(vec2(convergence * 0.3, 0.0)).x;
    vec3 q_sample = samplingMode < 0.5
        ? fx_straight(textureLod(fxa, q_centre_uv, 0.0)).rgb
        : fx_straight(fx_src(q_centre_uv)).rgb;
    if (convergence > 0.1) {
        vec2 q_co = fx_uv(vec2(convergence, 0.0));
        q_sample.r = fx_straight(fx_src(q_centre_uv + q_co)).r;
        q_sample.b = fx_straight(fx_src(q_centre_uv - q_co)).b;
    }
    // Subpixel mask: three vertical stripes (or LED dots).
    float q_stripe = floor(q_local.x * 3.0);
    if (subpixelOrder > 0.5) q_stripe = 2.0 - q_stripe;
    vec3 q_mask = vec3(step(q_stripe, 0.5),
                       step(0.5, q_stripe) * step(q_stripe, 1.5),
                       step(1.5, q_stripe));
    float q_soft = max(subpixelSoft * 0.01, 0.02);
    vec2 q_gap = vec2(gapAmount * 0.01 * 0.5);
    float q_in_x = smoothstep(q_gap.x * 0.34, q_gap.x * 0.34 + q_soft * 0.2,
                              fract(q_local.x * 3.0))
                 * (1.0 - smoothstep(1.0 - q_gap.x * 0.34 - q_soft * 0.2,
                                     1.0 - q_gap.x * 0.34,
                                     fract(q_local.x * 3.0)));
    float q_in_y = smoothstep(q_gap.y, q_gap.y + q_soft * 0.25, q_local.y)
                 * (1.0 - smoothstep(1.0 - q_gap.y - q_soft * 0.25,
                                     1.0 - q_gap.y, q_local.y));
    float q_cell_mask = q_in_x * q_in_y;
    if (q_mt == 4) {
        vec2 q_dp = (q_local - vec2(0.5)) * q_size;
        float q_r = min(q_size.x, q_size.y) * 0.5
                  * (1.0 - gapAmount * 0.01 * 0.7);
        q_cell_mask = 1.0 - smoothstep(q_r - q_soft * 4.0, q_r, length(q_dp));
        q_mask = vec3(1.0);
    }
    if (q_mt == 3) q_cell_mask = q_in_x * mix(1.0, q_in_y, 0.35);
    vec3 q_lit = q_sample * q_mask * 3.0
               * vec3(redGain, greenGain, blueGain) * 0.01;
    q_lit *= brightness * 0.01;
    q_lit *= 1.0 + (brightnessComp * 0.01) * (gapAmount * 0.01);
    vec3 q_col = mix(q_sample * (brightness * 0.01), q_lit,
                     maskStrength * 0.01);
    q_col = mix(bgColor.rgb, q_col,
                mix(1.0, q_cell_mask, maskStrength * 0.01));
    float q_scan = 0.5 + 0.5 * sin(fx_px(uv).y
                     / max(scanlineSize, 0.5) * 6.2831853);
    q_col *= 1.0 - (scanlineAmount * 0.01) * q_scan * 0.5;
    if (phosphorDecay > 0.5) {
        vec3 q_hist = fx_straight(textureLod(aurea_history, uv, 0.0)).rgb;
        q_col = max(q_col, q_hist * (phosphorDecay * 0.01));
    }
    if (screenBloom > 0.5) {
        vec4 q_glow = fx_blur_tex(fxb, uv, screenBloomRadius, 24);
        q_col += q_glow.rgb * (screenBloom * 0.01) * 0.55;
    }
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.x * 60.0), seed)) - 0.5)
                        * (flickerAmount * 0.01) * 0.5;
    q_col *= q_flick;
    if (moireAmount > 0.5) {
        float q_moire = sin(fx_px(uv).x / max(moireScale, 0.5) * 6.2831853)
                      * sin(fx_px(uv).y / max(moireScale * 1.31, 0.5) * 6.2831853);
        q_col *= 1.0 + q_moire * (moireAmount * 0.01) * 0.35;
    }
    float q_vig = clamp(length(q_c) * 1.5, 0.0, 1.0);
    q_col *= 1.0 - (screenVignette * 0.01) * q_vig * q_vig * 0.7;
    float q_a = transparentBg > 0.5 ? q_cell_mask : 1.0;
    if (keepAlpha > 0.5) q_a *= fx_src(uv).a;
    if (curvature > 0.5) q_a *= ob_inside(q_wuv);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""),
    ],
    margin=96, uses=["history"])


PLUGINS = [ATMOSPHERE, AURA, BAD_TV, CAMERA_MAPPER, DATA_GLITCH, DEPTH,
           DOT_PIXELS, FALLOFF, FAST_BOKEH, FLIPSIDE, PLEXUS, RACK_FOCUS,
           SEPARATE_RGB, STIPPLE, TVPIXEL]

if __name__ == "__main__":
    write_plugins(PLUGINS)
