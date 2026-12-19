#!/usr/bin/env python3
"""Generator: Batch 3c scripts/extensions C for AUREA (V3 pass).

V3: complete original control sets first (Fractal Noise = AE native full
list incl. 15 fractal types, Allow HDR Results, Center Subscale, full AE
Blending Mode list; Dresser = full Photoshop layer-styles stack incl.
per-style blend modes/contours/techniques; Dynamic Shadow 19 shadow +
12 light styles; Matte Tool split-by-mask/transparency + crop tools),
then functional extension sections (finishing + shared V3 Masking/Color/
Detail/Glow/Texture/Animation/Alpha&Blend) behind visible_if toggles,
90-160 params per shader, neutral extension defaults so promo defaults
are unchanged. Panels expanded toward the original UIs, every control
wired. AEP mapping written to docs/aep/mine_scripts_c.json (only
publicly verified matchNames; see that file).

Ray Dynamic Color, Dynamic Shadow, Matte Tool, ChromeFX, Dresser,
Fractal Noise Browser, BeatEdit Bundle, Universal Audio, NovelPro.
Research: docs/research/scripts_c.md (originals + techniques, own maths).
Kinds: shader (Dynamic Shadow, Matte Tool, ChromeFX, Dresser,
Fractal Noise Browser), shader+panel (NovelPro), panel+script
(Ray Dynamic Color, BeatEdit, Universal Audio — research showed
Universal Audio is a nested-comp audio-reference tool, not DSP).
Run: python3 tools/batches/scripts_c.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from v3_ext_common import v3_params, V3_GLSL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


def _vis(p, vis):
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def F(i, label, d, lo, hi, vis=None):
    return _vis({"id": i, "type": "float", "label": label, "default": d,
                 "min": lo, "max": hi}, vis)


def I(i, label, d, lo, hi, vis=None):
    return _vis({"id": i, "type": "int", "label": label, "default": d,
                 "min": lo, "max": hi}, vis)


def B(i, label, d=False, vis=None):
    return _vis({"id": i, "type": "bool", "label": label, "default": d}, vis)


def E(i, label, options, d=0, vis=None):
    return _vis({"id": i, "type": "enum", "label": label, "options": options,
                 "default": d}, vis)


def C(i, label, d, vis=None):
    return _vis({"id": i, "type": "color", "label": label, "default": d}, vis)


def P(i, label, d, vis=None):
    return _vis({"id": i, "type": "point", "label": label, "default": d}, vis)


def A(i, label, d=0, vis=None):
    return _vis({"id": i, "type": "angle", "label": label, "default": d,
                 "min": -360, "max": 360}, vis)


def LI(i, label, vis=None):
    return _vis({"id": i, "type": "layerImage", "label": label}, vis)


def GR(i, label, stops=None, vis=None):
    d = {"id": i, "type": "gradient", "label": label}
    if stops:
        d["default"] = [{"at": j / max(len(stops) - 1, 1), "color": c}
                        for j, c in enumerate(stops)]
    return _vis(d, vis)


BLEND12 = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
           "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
CONTOURS = ["Linear", "Ease In", "Ease Out", "Ring", "Cone", "Cove"]
# AE Fractal Noise "Blending Mode" options (Timeline modes + None/Hue/
# Saturation exceptions documented by Adobe).
AE_BLEND = ["None", "Normal", "Dissolve", "Behind", "Multiply", "Screen",
            "Overlay", "Soft Light", "Hard Light", "Linear Light",
            "Vivid Light", "Pin Light", "Hard Mix", "Difference",
            "Exclusion", "Hue", "Saturation", "Color", "Luminosity",
            "Stencil Alpha", "Stencil Luma", "Silhouette Alpha",
            "Silhouette Luma", "Luminescent Premul", "Alpha Add",
            "Classic Color Dodge", "Classic Color Burn", "Subtract",
            "Divide", "Add"]

# Finish section shared by the shader effects (neutral defaults, gated).
COMMON = [B("finishingShow", "Finishing: Show Section", False)] + [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300, "finishingShow"),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300, "finishingShow"),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300, "finishingShow"),
    A("gradeHue", "Grade: Hue Shift", 0, "finishingShow"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3, "finishingShow"),
    F("grainAmount", "Film Grain (%)", 0, 0, 100, "finishingShow"),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8, "finishingShow"),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100, "finishingShow"),
    F("vignetteRadius", "Vignette Radius (%)", 68, 5, 150, "finishingShow"),
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100, "finishingShow"),
    E("masterBlendMode", "Master Blend Mode", BLEND12, 0, "finishingShow"),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100, "finishingShow"),
]

COMMON_GLSL = r"""
vec3 sc_grade(vec3 q_c) {
    q_c = max(q_c, vec3(0.0)) * (gradeBrightness * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = (q_c - 0.18) * (gradeContrast * 0.01) + 0.18;
    float q_l = fx_luma(q_c);
    q_c = mix(vec3(q_l), q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    return max(q_c, vec3(0.0));
}
vec4 sc_finish(vec4 q_straight, vec4 q_orig, vec2 q_uv) {
    vec3 q_rgb = sc_grade(q_straight.rgb);
    float q_a = clamp(q_straight.a, 0.0, 1.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = fx_px(q_uv) / max(grainSize, 0.25);
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 17.31) - 0.5;
        q_rgb = max(q_rgb + q_g * grainAmount * 0.004 * q_a, vec3(0.0));
    }
    if (vignetteAmount > 0.01) {
        vec2 q_c = aurea_layer_uv(q_uv) - 0.5;
        float q_d = length(q_c * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0)));
        float q_v = smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.005, q_d);
        q_rgb *= mix(1.0 - vignetteAmount * 0.01, 1.0, q_v);
    }
    vec4 q_top = vec4(q_rgb, q_a);
    vec4 q_comp = fx_composite(fx_out(q_top), fx_out(q_orig), masterBlendMode);
    float q_pulse = 1.0 + sin(aurea.time.x * 6.2831853) * pulseAmount * 0.005;
    float q_mix = clamp(masterMix * 0.01 * q_pulse, 0.0, 1.0);
    return fx_out(mix(q_orig, fx_straight(q_comp), q_mix));
}
float sc_alpha_at(vec2 q_uv) { return fx_src(q_uv).a; }
vec2 sc_alpha_grad(vec2 q_uv, float q_eps_px) {
    vec2 q_e = fx_uv(vec2(q_eps_px));
    float q_x = sc_alpha_at(q_uv + vec2(q_e.x, 0.0)) - sc_alpha_at(q_uv - vec2(q_e.x, 0.0));
    float q_y = sc_alpha_at(q_uv + vec2(0.0, q_e.y)) - sc_alpha_at(q_uv - vec2(0.0, q_e.y));
    return vec2(q_x, q_y);
}
"""

PLUGINS = []  # dicts: slug, manifest, files {name: text}


def desc(name, vendor, summary):
    en = (f"{summary} Independent counterpart of the {vendor} tool "
          f"\"{name}\" for AUREA, written from scratch (own maths, presets "
          f"and look; no original code, presets or assets). Not affiliated "
          f"with or endorsed by {vendor}.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" "
          f"para o AUREA, escrito do zero. Sem vinculo com {vendor}.")
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}


def fill_presets(params, presets):
    defaults = {p["id"]: p["default"] for p in params
                if p["type"] not in ("curve", "gradient", "layerImage", "layer")
                and "default" in p}
    out = []
    for pid, name, values in presets:
        full = dict(defaults)
        full.update(values or {})
        assert full, pid
        out.append({"id": pid, "name": name, "set": full})
    return out


def shader_plugin(slug, name, vendor_slug, vendor, category, summary,
                  params, presets, passes, margin, uses=None, ui=None, script=None,
                  common=True, gates=None):
    if gates:
        for toggle, gated in gates.items():
            for p in params:
                if p["id"] in gated:
                    p["visible_if"] = {"param": toggle, "equals": True}
    core_ids = {p["id"] for p in params}
    if common:
        params = params + [p for p in COMMON if p["id"] not in core_ids]
    params = params + v3_params({p["id"] for p in params})
    assert 90 <= len(params) <= 160, (slug, len(params))
    assert len(presets) >= 14, (slug, len(presets))
    assert len(category) <= 32, (slug, category)
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), (slug, "dup param")
    shader_text = COMMON_GLSL + V3_GLSL + "".join(body for body, _ in passes)
    for pid in ids:
        if pid.endswith("Show") or pid.startswith("v3Show"):  # visible_if section toggle (UI-functional)
            continue
        assert re.search(rf"\b{re.escape(pid)}\b", shader_text), (slug, "unused", pid)
    for p in params:
        assert len(p["id"]) <= 32 and len(p["label"]) <= 48, (slug, p)
        if "visible_if" in p:
            assert p["visible_if"]["param"] in ids, (slug, p["id"])
    pmap = {p["id"]: p for p in params}
    for pid, _n, values in presets:
        for k, v in (values or {}).items():
            assert k in pmap, (slug, pid, k)
            p = pmap[k]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= v <= p["max"], (slug, pid, k, v)
            if p["type"] == "enum":
                assert isinstance(v, int) and 0 <= v < len(p["options"]), (slug, pid, k, v)
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.{vendor_slug}.{slug}",
        "version": "3.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": desc(name, vendor, summary),
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": fill_presets(params, presets),
        "passes": [],
        "margin": margin,
    }
    if uses:
        manifest["uses"] = uses
    files = {}
    for idx, (body, spec) in enumerate(passes):
        fname = f"pass{idx + 1}.frag"
        if idx == len(passes) - 1:
            # V3 extension pipeline wraps the core final pass.
            body, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                              r"vec4 sc_core_main(vec2 \1)", body, count=1)
            assert n == 1, slug
            body += ("\n" + V3_GLSL +
                     "\nvec4 aurea_main(vec2 uv) "
                     "{ return v3_post(sc_core_main(uv), uv); }\n")
        if common:
            files[fname] = SHARED + COMMON_GLSL + body
        else:
            helpers = COMMON_GLSL.split("vec4 sc_finish")[0].split("vec3 sc_grade")[0]
            tail = "float sc_alpha_at" + COMMON_GLSL.split("float sc_alpha_at", 1)[1]
            files[fname] = SHARED + helpers + tail + body.replace(
                "return sc_finish(q_result, q_orig, uv);", "return fx_out(q_result);")
        entry = {"shader": fname}
        if spec:
            entry.update(spec)
        manifest["passes"].append(entry)
    if ui:
        manifest["ui"] = {"panels": [{
            "id": "main", "title": {"en": name, "pt-BR": name},
            "icon": "wand", "placement": ["editor.panel", "home.tab"],
            "onOpen": "onOpen", "controls": ui}], "actions": []}
    if script:
        manifest["script"] = "main.js"
        files["main.js"] = script
    PLUGINS.append({"slug": slug, "manifest": manifest, "files": files})


def panel_plugin(slug, name, vendor_slug, vendor, category, summary,
                 controls, script, actions=None, permissions=None, icon="wand"):
    assert len(category) <= 32, (slug, category)
    manifest = {
        "aureaPlugin": 3,
        "id": f"community.{vendor_slug}.{slug}",
        "version": "3.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": desc(name, vendor, summary),
        "category": category,
        "kind": "panel",
        "script": "main.js",
        "ui": {"panels": [{
            "id": "main", "title": {"en": name, "pt-BR": name}, "icon": icon,
            "placement": ["editor.panel", "home.tab"],
            "onOpen": "onOpen", "controls": controls,
        }], "actions": actions or []},
    }
    if permissions:
        manifest["permissions"] = permissions
    PLUGINS.append({"slug": slug, "manifest": manifest,
                    "files": {"main.js": script}})


def btn(cid, label, fn, style=None):
    c = {"id": cid, "type": "button", "label": label, "onClick": fn}
    if style:
        c["style"] = style
    return c


def sld(cid, label, d, lo, hi, step=0, unit=None):
    c = {"id": cid, "type": "slider", "label": label, "min": lo, "max": hi,
         "step": step, "default": d}
    if unit:
        c["unit"] = unit
    return c


def tog(cid, label, d=False):
    return {"id": cid, "type": "toggle", "label": label, "default": d}


def choice(cid, label, options, d=0):
    return {"id": cid, "type": "choice", "label": label, "options": options,
            "default": d}


def col(cid, label, d):
    return {"id": cid, "type": "color", "label": label, "default": d}


def txt(cid, label, d="", multiline=False, maxlen=2000):
    return {"id": cid, "type": "text", "label": label, "default": d,
            "multiline": multiline, "maxLength": maxlen}


def lab(cid, text):
    return {"id": cid, "type": "label", "text": text}


# ---------------------------------------------------------------- Dynamic Shadow
# Original workflow: pick a shadow/light style, sun angle follows the object,
# then tune shadow + reflection. Core first: style, light, shadow, reflection.
shader_plugin(
    "dynamic-shadow", "Dynamic Shadow", "dynamic-shadow", "Dynamic Shadow",
    "Dynamic Shadow Lighting",
    "Sun-style dynamic shadow and light reflection from the layer alpha: "
    "ray-marched soft shadow toward the light, contact darkening, 3D "
    "directional long shadow, floor reflection and lit-edge rim light.",
    [
        E("shadowStyle", "Shadow Style (19 styles)",
          ["Visual Shadow", "3D Directional", "Long Shadow", "Soft Drop",
           "Contact Only", "Reflection Only", "Shadow + Reflection",
           "Hard Sun", "Diffuse Sky", "Window Frame", "Venetian Blinds",
           "Spotlight Cone", "Sunset Stretch", "Studio Floor",
           "Floating Card", "Cutout Paper", "Neon Glow Shadow",
           "Double Shadow", "Inverted Light"], 0),
        P("lightPosition", "Light Position", [0.78, 0.16]),
        F("lightHeight", "Light Height (%)", 65, 2, 200),
        F("sunAngle", "Sun Angle Offset (deg)", 0, -180, 180),
        B("angleFromPosition", "Angle From Layer Position", True),
        F("shadowOpacity", "Shadow Opacity (%)", 55, 0, 100),
        C("shadowColor", "Shadow Color", "#10131F"),
        F("shadowLength", "Shadow Length (px)", 420, 0, 2400),
        F("shadowSoftness", "Shadow Softness (%)", 55, 0, 100),
        F("shadowSpread", "Shadow Spread (px)", 6, -60, 120),
        F("shadowFade", "Distance Fade (%)", 45, 0, 100),
        F("contactOpacity", "Contact Shadow (%)", 45, 0, 100),
        F("contactRadius", "Contact Radius (px)", 18, 0, 160),
        F("ambientOcclusion", "Ambient Occlusion (%)", 25, 0, 100),
        E("lightStyle", "Light Style (12 styles)",
          ["Sun", "Window", "Golden Hour", "Overcast", "Studio Softbox",
           "Neon Rim", "Moonlight", "Spotlight", "Sunset", "Neon Sign",
           "Candle", "Arctic Daylight"], 0),
        C("lightColor", "Light Color", "#FFE9C4"),
        F("lightIntensity", "Light Intensity (%)", 55, 0, 300),
        F("rimLight", "Rim Light (%)", 45, 0, 300),
        F("rimWidth", "Rim Width (px)", 3, 0.5, 40),
        B("reflectionOn", "Light Reflection", True),
        F("reflectionOpacity", "Reflection Opacity (%)", 32, 0, 100),
        F("reflectionBlur", "Reflection Blur (px)", 14, 0, 160),
        F("reflectionFade", "Reflection Fade (%)", 65, 0, 100),
        F("floorPosition", "Floor Position (%)", 82, 0, 140),
        F("floorGap", "Floor Gap (px)", 6, -200, 400),
        F("reflectionSquash", "Reflection Squash (%)", 72, 5, 150),
        F("reflectionWave", "Reflection Wave (px)", 3, 0, 60),
        F("reflectionWaveSpeed", "Wave Speed (Hz)", 0.6, 0, 8),
        F("shadowTintFromLayer", "Shadow Tint From Layer (%)", 18, 0, 100),
        F("shadowNoise", "Shadow Texture (%)", 8, 0, 100),
        F("shadowNoiseScale", "Texture Scale (px)", 90, 4, 600),
        B("animateSun", "Animate Sun", False),
        F("sunSpeed", "Sun Animation Speed (Hz)", 0.08, 0, 2),
        F("sunOrbit", "Sun Orbit Radius (%)", 18, 0, 80),
        E("quality", "Shadow Quality",
          ["Fast (24 steps)", "Medium (36 steps)", "High (48 steps)"], 1),
        E("viewMode", "View", ["Result", "Shadow Only", "Reflection Only",
                               "Light Map"], 0),
        C("groundColor", "Ground Colour", "#1A1E28"),
        F("groundOpacity", "Ground Tint (%)", 0, 0, 100),
        F("lightFalloff", "Light Falloff (%)", 35, 0, 100),
        C("reflectionTint", "Reflection Tint", "#FFFFFF", "reflectionOn"),
        F("reflectionStretch", "Reflection Stretch (%)", 100, 20, 300,
          "reflectionOn"),
        B("useGlobalLight", "Use Global Light", False),
        A("globalLightAngle", "Global Light Angle", 120, "useGlobalLight"),
        E("shadowBlendMode", "Shadow Blend Mode", BLEND12, 0),
        F("lightDistance", "Light Distance (%)", 100, 5, 400),
        F("shadowDensity", "Shadow Density (%)", 100, 0, 200),
        F("secondShadowAmt", "Second Shadow (%)", 0, 0, 100),
        A("secondShadowAngle", "Second Shadow Angle", -60),
        F("floorHorizonFade", "Floor Horizon Fade (%)", 0, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 999),
    ],
    [
        ("default", "Default", None),
        ("sunny-day", "Sunny Day", {"shadowOpacity": 62, "shadowSoftness": 30,
                                    "lightIntensity": 85, "rimLight": 65}),
        ("golden-hour", "Golden Hour", {"lightStyle": 2, "lightColor": "#FFB066",
                                        "shadowLength": 900, "shadowOpacity": 58,
                                        "lightPosition": [0.9, 0.35]}),
        ("overcast", "Overcast Soft", {"lightStyle": 3, "shadowSoftness": 92,
                                       "shadowOpacity": 34, "rimLight": 12}),
        ("long-shadow", "Long Shadow", {"shadowStyle": 2, "shadowLength": 1600,
                                        "shadowFade": 70, "shadowOpacity": 48}),
        ("3d-directional", "3D Directional", {"shadowStyle": 1, "shadowLength": 700,
                                              "shadowSoftness": 18}),
        ("contact-grounded", "Contact Grounded", {"shadowStyle": 4,
                                                  "contactOpacity": 78,
                                                  "contactRadius": 34}),
        ("glossy-floor", "Glossy Floor", {"reflectionOpacity": 58,
                                          "reflectionBlur": 6, "floorPosition": 78}),
        ("wet-floor", "Wet Floor", {"reflectionOpacity": 46, "reflectionWave": 12,
                                    "reflectionBlur": 22}),
        ("neon-rim", "Neon Rim", {"lightStyle": 5, "lightColor": "#33E1FF",
                                  "rimLight": 160, "shadowColor": "#0A1030"}),
        ("moonlight", "Moonlight", {"lightStyle": 6, "lightColor": "#B9CCFF",
                                    "shadowOpacity": 42, "lightIntensity": 30}),
        ("window-light", "Window Light", {"lightStyle": 1, "shadowSoftness": 65,
                                          "lightPosition": [0.12, 0.2]}),
        ("dramatic-backlight", "Dramatic Backlight",
         {"lightPosition": [0.5, 0.05], "rimLight": 190, "shadowLength": 1100,
          "shadowOpacity": 70}),
        ("venetian-light", "Venetian Light",
         {"shadowStyle": 10, "lightStyle": 1, "shadowOpacity": 60}),
        ("double-shadow", "Double Shadow",
         {"shadowStyle": 17, "secondShadowAmt": 60, "secondShadowAngle": 55}),
        ("floating-product", "Floating Product",
         {"floorPosition": 92, "floorGap": 90, "contactOpacity": 55,
          "reflectionOpacity": 20}),
    ],
    [
        # Pass 1 (half res): shadow field. rgb = shadow colour tint sample,
        # a = shadow density from marching toward the light.
        (r"""
vec2 ds_light_uv() {
    vec2 q_lp = lightPosition;
    if (animateSun > 0.5) {
        float q_t = aurea.time.x * sunSpeed * 6.2831853;
        q_lp += vec2(cos(q_t), sin(q_t) * 0.55) * sunOrbit * 0.01;
    }
    return q_lp;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_light_px = fx_px(ds_light_uv());
    vec2 q_to_light = q_light_px - q_px;
    float q_dist = length(q_to_light);
    vec2 q_dir = q_dist > 0.001 ? q_to_light / q_dist : vec2(0.0, -1.0);
    if (useGlobalLight > 0.5) {
        q_dir = fx_dir(globalLightAngle + 3.14159265);
        q_dist = shadowLength;
    } else if (angleFromPosition < 0.5) {
        q_dir = fx_dir(radians(sunAngle + 180.0));
        q_dist = shadowLength;
    } else {
        q_dir = fx_rot(q_dir, radians(sunAngle));
    }
    int q_steps = quality < 0.5 ? 24 : (quality < 1.5 ? 36 : 48);
    float q_reach = min(max(shadowLength, 1.0), max(q_dist, 1.0));
    float q_pen = 1.0;          // 1 = fully lit
    float q_occ = 0.0;          // accumulated occlusion
    vec3 q_tint = vec3(0.0);
    float q_tint_w = 0.0;
    float q_soft = mix(2.0, 60.0, shadowSoftness * 0.01);
    for (int q_i = 1; q_i <= 48; ++q_i) {
        if (q_i > q_steps) break;
        float q_t = (float(q_i) / float(q_steps)) * q_reach;
        vec2 q_sp = q_px + q_dir * q_t;
        // Spread: sample a small cross so the shadow fattens with softness.
        float q_a = sc_alpha_at(fx_uv(q_sp));
        float q_r = shadowSpread + q_t * shadowSoftness * 0.004;
        if (q_r > 1.0) {
            vec2 q_perp = vec2(-q_dir.y, q_dir.x) * q_r;
            q_a = max(q_a, 0.72 * sc_alpha_at(fx_uv(q_sp + q_perp)));
            q_a = max(q_a, 0.72 * sc_alpha_at(fx_uv(q_sp - q_perp)));
        }
        // Penumbra: occluder angular size shrinks with distance (k*h/t idea
        // adapted to an alpha field) — near occluders cast hard, far soft.
        float q_k = q_soft / max(q_t, 1.0);
        q_pen = min(q_pen, clamp(1.0 - q_a * clamp(q_k * 8.0, 0.0, 1.0), 0.0, 1.0));
        float q_fade = exp(-q_t / max(shadowLength, 1.0) * shadowFade * 0.045);
        q_occ = max(q_occ, q_a * q_fade);
        if (q_a > 0.02) {
            vec4 q_s = fx_straight(fx_src(fx_uv(q_sp)));
            q_tint += q_s.rgb * q_a;
            q_tint_w += q_a;
        }
    }
    float q_shadow = clamp(max(q_occ, 1.0 - q_pen), 0.0, 1.0);
    // The object itself is not its own shadow.
    q_shadow *= 1.0 - sc_alpha_at(uv) * 0.92;
    vec3 q_col = q_tint_w > 0.001 ? q_tint / q_tint_w : shadowColor.rgb;
    return vec4(q_col, q_shadow);
}
""", {"target": "fxa", "scale": 0.5}),
        # Pass 2: blur shadow, build reflection + contact, composite.
        (r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    int q_style = int(floor(shadowStyle + 0.5));
    // --- shadow ---
    float q_blur_r = mix(1.0, 42.0, shadowSoftness * 0.01);
    vec4 q_sh = fx_blur_tex(fxa, uv, q_blur_r, 32);
    float q_shadow = q_sh.a;
    if (shadowNoise > 0.01) {
        float q_n = fx_fbm(q_px / max(shadowNoiseScale, 1.0)
                           + float(seed) * 0.37, 4);
        q_shadow *= mix(1.0, 0.55 + q_n, shadowNoise * 0.01);
    }
    float q_sh_op = shadowOpacity * 0.01 * shadowDensity * 0.01;
    float q_refl_scale = 1.0;
    float q_rim_style = 1.0;
    // 19 shadow styles: each rescales opacity/softness/reflection/rim.
    if (q_style == 4 || q_style == 5) q_sh_op = 0.0;
    if (q_style == 3) q_sh_op *= 0.8;                    // Soft Drop
    if (q_style == 7) { q_sh_op *= 1.25; q_rim_style = 1.3; }   // Hard Sun
    if (q_style == 8) { q_sh_op *= 0.55; q_rim_style = 0.4; }   // Diffuse Sky
    if (q_style == 9) q_shadow *= 0.75 + 0.25 * step(0.5, fract(q_px.x / 90.0));
    if (q_style == 10) q_shadow *= 0.55 + 0.45 * step(0.45, fract(q_px.y / 34.0));
    if (q_style == 11) {                                 // Spotlight Cone
        float q_cone = exp(-abs(q_px.x - aurea.region.z * 0.5)
                           / max(aurea.region.z * 0.28, 1.0));
        q_shadow *= q_cone; q_rim_style = 1.6;
    }
    if (q_style == 12) { q_sh_op *= 1.1; q_refl_scale = 0.5; }  // Sunset
    if (q_style == 13) { q_refl_scale = 1.5; q_sh_op *= 0.7; }  // Studio Floor
    if (q_style == 14) { q_sh_op *= 0.65; q_refl_scale = 0.6; } // Floating Card
    if (q_style == 15) { q_sh_op *= 1.35; q_rim_style = 0.2; }  // Cutout Paper
    if (q_style == 16) { q_rim_style = 2.4; q_sh_op *= 0.8; }   // Neon Glow
    if (q_style == 18) { q_sh_op *= 0.9; q_rim_style = -1.2; }  // Inverted
    q_shadow = clamp(q_shadow, 0.0, 1.0);
    vec3 q_sh_col = mix(shadowColor.rgb, q_sh.rgb, shadowTintFromLayer * 0.01);
    q_sh_col = fx_blend(vec3(0.5), q_sh_col, shadowBlendMode) * 2.0
             * (0.35 + 0.65 * fx_luma(shadowColor.rgb) + 0.3);
    if (shadowBlendMode < 0.5) q_sh_col = mix(shadowColor.rgb, q_sh.rgb,
                                              shadowTintFromLayer * 0.01);
    vec4 q_canvas = vec4(q_sh_col, clamp(q_shadow * q_sh_op, 0.0, 1.0));
    if (secondShadowAmt > 0.01 || q_style == 17) {      // Double Shadow
        float q_amt = max(secondShadowAmt, q_style == 17 ? 55.0 : 0.0);
        vec2 q_off2 = fx_uv(fx_dir(secondShadowAngle) * shadowLength * 0.22);
        float q_sh2 = fx_blur_tex(fxa, uv - q_off2, q_blur_r, 16).a;
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(q_sh_col, clamp(q_sh2 * q_sh_op * q_amt * 0.01,
                                        0.0, 1.0) * (1.0 - q_orig.a))),
            fx_out(q_canvas), 0.0));
    }
    // --- contact shadow + AO (blurred alpha hugging the silhouette) ---
    if (contactOpacity > 0.01 || ambientOcclusion > 0.01) {
        float q_contact = fx_blur_src(uv, max(contactRadius, 1.0), 24).a;
        q_contact = clamp(q_contact - q_orig.a, 0.0, 1.0);
        float q_ao = clamp(fx_blur_src(uv, max(contactRadius * 2.6, 2.0), 24).a
                           - q_orig.a, 0.0, 1.0);
        float q_dark = clamp(q_contact * contactOpacity * 0.01
                             + q_ao * ambientOcclusion * 0.006, 0.0, 1.0);
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(shadowColor.rgb, q_dark)), fx_out(q_canvas), 0.0));
    }
    // --- floor reflection ---
    float q_refl_op = reflectionOpacity * 0.01 * q_refl_scale;
    if (q_style == 4 || reflectionOn < 0.5) q_refl_op = 0.0;
    if (q_refl_op > 0.003) {
        float q_floor_y = aurea.region.w * floorPosition * 0.01 + floorGap;
        float q_below = q_px.y - q_floor_y;
        if (q_below > 0.0) {
            float q_src_y = q_floor_y - q_below
                / max(reflectionSquash * 0.01, 0.05)
                * (100.0 / max(reflectionStretch, 1.0));
            float q_wave = sin(q_px.y * 0.11
                               - aurea.time.x * reflectionWaveSpeed * 6.2831853
                               + fx_noise(q_px * 0.02) * 6.0) * reflectionWave;
            vec2 q_ruv = fx_uv(vec2(q_px.x + q_wave, q_src_y));
            vec4 q_refl = fx_straight(fx_blur_src(q_ruv, max(reflectionBlur, 0.5), 24));
            float q_fade = exp(-q_below / max(aurea.region.w, 1.0)
                               * reflectionFade * 0.09);
            q_refl.rgb *= reflectionTint.rgb;
            float q_horizon = exp(-q_below / max(aurea.region.w, 1.0)
                                  * floorHorizonFade * 0.08);
            q_refl.a *= q_refl_op * q_fade * q_horizon * (1.0 - q_orig.a);
            q_canvas = fx_straight(fx_composite(fx_out(q_refl), fx_out(q_canvas), 0.0));
        }
    }
    // --- object with sun lighting + rim ---
    vec3 q_obj = q_orig.rgb;
    vec2 q_grad = sc_alpha_grad(uv, 2.0);
    vec2 q_light_px = fx_px(lightPosition);
    vec2 q_to_light = normalize(q_light_px - q_px + vec2(0.001));
    float q_edge = clamp(length(q_grad) * 2.4, 0.0, 1.0);
    float q_facing = clamp(dot(normalize(q_grad + vec2(0.0001)), q_to_light)
                           * 0.5 + 0.5, 0.0, 1.0);
    float q_height = clamp(lightHeight * 0.01, 0.02, 2.0);
    float q_diffuse = q_facing * q_height / (q_height + 0.45);
    float q_fall = exp(-length(q_light_px - q_px)
                       / max(aurea.region.z, 1.0) * lightFalloff * 0.03);
    q_diffuse *= mix(1.0, q_fall, 0.75);
    int q_ls = int(floor(lightStyle + 0.5));
    vec3 q_light_col = lightColor.rgb;
    float q_rim_scale = 1.0;
    if (q_ls == 2) q_light_col *= vec3(1.15, 0.82, 0.55);       // Golden Hour
    else if (q_ls == 3) { q_rim_scale = 0.35; q_light_col *= vec3(0.92, 0.97, 1.05); }
    else if (q_ls == 5) q_rim_scale = 2.1;                       // Neon Rim
    else if (q_ls == 6) { q_rim_scale = 0.7; q_light_col *= vec3(0.72, 0.82, 1.15); }
    else if (q_ls == 1) q_rim_scale = 0.8;                       // Window
    else if (q_ls == 4) q_rim_scale = 1.25;                      // Studio
    else if (q_ls == 7) { q_rim_scale = 1.7; q_light_col *= vec3(1.1, 1.05, 0.95); }
    else if (q_ls == 8) { q_rim_scale = 1.1; q_light_col *= vec3(1.2, 0.62, 0.38); }
    else if (q_ls == 9) { q_rim_scale = 2.6; q_light_col *= vec3(1.15, 0.45, 0.95); }
    else if (q_ls == 10) {                                       // Candle flicker
        q_rim_scale = 0.9 + 0.35 * sin(aurea.time.x * 11.0 + float(seed));
        q_light_col *= vec3(1.15, 0.78, 0.45);
    }
    else if (q_ls == 11) { q_rim_scale = 0.65; q_light_col *= vec3(0.85, 0.95, 1.12); }
    q_rim_scale *= q_rim_style;
    q_diffuse *= clamp(100.0 / max(lightDistance, 1.0), 0.25, 3.0);
    q_obj *= 1.0 + (q_diffuse - 0.42) * lightIntensity * 0.011;
    q_obj = mix(q_obj, q_obj * q_light_col * 1.6,
                clamp(q_diffuse * lightIntensity * 0.004, 0.0, 0.85));
    float q_rim = pow(q_facing, 3.0) * q_edge * rimLight * 0.01 * q_rim_scale
                * smoothstep(rimWidth * 2.0, 0.0, length(q_grad) * rimWidth);
    q_obj += q_light_col * q_rim;
    if (groundOpacity > 0.01) {
        float q_floor_y2 = aurea.region.w * floorPosition * 0.01 + floorGap;
        float q_ground = smoothstep(q_floor_y2 - 30.0, q_floor_y2 + 60.0, q_px.y);
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(groundColor.rgb,
                        q_ground * groundOpacity * 0.01 * (1.0 - q_orig.a))),
            fx_out(q_canvas), 0.0));
    }
    vec4 q_result = fx_straight(fx_composite(
        fx_out(vec4(max(q_obj, vec3(0.0)), q_orig.a)), fx_out(q_canvas), 0.0));
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_result = q_canvas;
    else if (q_view == 2) q_result = vec4(q_canvas.rgb, q_canvas.a);
    else if (q_view == 3) q_result = vec4(vec3(q_diffuse * q_orig.a
                                              + (1.0 - q_shadow) * 0.25), 1.0);
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", {"inputs": {"fxa": "fxa"}}),
    ],
    900,
    gates={"reflectionOn": ["reflectionOpacity", "reflectionBlur",
                            "reflectionFade", "floorPosition", "floorGap",
                            "reflectionSquash", "reflectionWave",
                            "reflectionWaveSpeed"]},
)

# ---------------------------------------------------------------- Matte Tool
# Original order: matte mode first, then keyer, fade, split/reveal, refine.
shader_plugin(
    "matte-tool", "Matte Tool", "motion-codes", "Motion Codes",
    "Matte Tool Keying",
    "Matte combining (merge, subtract, intersect, exclude) against a second "
    "layer, one-click green/blue screen remover with despill, linear fade "
    "transparency, split and blending-reveal masks, edge refinement.",
    [
        E("matteMode", "Matte Mode",
          ["Merge", "Subtract", "Intersect", "Exclude", "Alpha Matte",
           "Luma Matte", "Inverted Alpha", "Inverted Luma", "Keyer Only"], 0),
        LI("matteLayer", "Matte Layer"),
        F("matteStrength", "Matte Strength (%)", 100, 0, 200),
        F("matteGamma", "Matte Gamma", 1.0, 0.2, 3),
        B("premultiplyMatte", "Premultiply With Matte", True),
        E("keyMode", "Screen Remover",
          ["Off", "Auto Green/Blue", "Green Screen", "Blue Screen",
           "Custom Colour", "Luminance Key", "Chroma Difference"], 1),
        C("keyColor", "Key Colour", "#00B140"),
        F("keyTolerance", "Key Tolerance (%)", 32, 0, 100),
        F("keySoftness", "Key Softness (%)", 22, 0, 100),
        F("despillAmount", "Despill (%)", 70, 0, 100),
        F("despillDesaturate", "Despill Desaturate (%)", 30, 0, 100),
        F("blackClip", "Black Clip (%)", 3, 0, 60),
        F("whiteClip", "White Clip (%)", 97, 40, 100),
        B("fadeEnabled", "Fade Transparency", False),
        P("fadeStart", "Fade Start Point", [0.15, 0.5]),
        P("fadeEnd", "Fade End Point", [0.85, 0.5]),
        F("fadeSoftness", "Fade Softness (%)", 60, 0, 100),
        B("fadeInvert", "Invert Fade", False),
        E("splitMode", "Split / Reveal",
          ["Off", "Split Grid", "Split Columns", "Split Rows",
           "Blending Reveal", "Radial Reveal", "Split By Mask (Inside)",
           "Split By Mask (Outside)", "Split Transparency (Opaque)",
           "Split Transparency (Soft)"], 0),
        F("splitProgress", "Split Progress (%)", 100, 0, 100),
        F("splitColumns", "Split Columns", 4, 1, 24),
        F("splitRows", "Split Rows", 3, 1, 24),
        F("splitGap", "Split Gap (px)", 6, 0, 120),
        F("splitStagger", "Split Stagger (%)", 45, 0, 100),
        F("splitFeather", "Split Feather (px)", 4, 0, 80),
        P("revealCenter", "Reveal Center", [0.5, 0.5]),
        F("revealRadius", "Reveal Radius (%)", 65, 0, 200),
        F("revealSoftness", "Reveal Softness (%)", 35, 0, 100),
        F("chokeAmount", "Matte Choke (px)", 0, -30, 30),
        F("matteFeather", "Matte Feather (px)", 1.5, 0, 40),
        F("edgeContrast", "Edge Contrast (%)", 100, 10, 400),
        F("edgeWrap", "Edge Light Wrap (%)", 0, 0, 100),
        C("edgeWrapColor", "Edge Wrap Colour", "#FFFFFF"),
        F("foregroundSaturation", "Foreground Saturation (%)", 100, 0, 200),
        F("foregroundBrightness", "Foreground Brightness (%)", 100, 0, 200),
        E("viewMode", "View", ["Result", "Matte", "Result on Colour",
                               "Spill Map", "Split Compare"], 0),
        C("backgroundColor", "Background Colour", "#20242E"),
        B("matteInvert", "Invert Matte", False),
        P("matteOffset", "Matte Layer Offset", [0.5, 0.5]),
        F("matteScale", "Matte Layer Scale (%)", 100, 10, 400),
        B("cropOn", "Crop Tool", False),
        F("cropLeft", "Crop Left (%)", 0, 0, 90, "cropOn"),
        F("cropRight", "Crop Right (%)", 0, 0, 90, "cropOn"),
        F("cropTop", "Crop Top (%)", 0, 0, 90, "cropOn"),
        F("cropBottom", "Crop Bottom (%)", 0, 0, 90, "cropOn"),
        F("cropFeather", "Crop Feather (px)", 2, 0, 80, "cropOn"),
        F("spillHueShift", "Spill Hue Correction (deg)", 0, -90, 90),
        F("keyDetail", "Key Detail Recovery (%)", 0, 0, 100),
        F("garbageMatte", "Garbage Matte (%)", 0, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 999),
    ],
    [
        ("default", "Default", None),
        ("green-screen", "Green Screen", {"matteMode": 8, "keyMode": 2,
                                          "keyTolerance": 38, "despillAmount": 88}),
        ("blue-screen", "Blue Screen", {"matteMode": 8, "keyMode": 3,
                                        "keyColor": "#0047BB", "keyTolerance": 38}),
        ("subtract-matte", "Subtract Matte", {"matteMode": 1, "chokeAmount": 3, "matteFeather": 4}),
        ("intersect-matte", "Intersect Matte", {"matteMode": 2, "matteGamma": 1.4, "edgeContrast": 160}),
        ("exclude-matte", "Exclude Matte", {"matteMode": 3, "chokeAmount": -3, "matteFeather": 6}),
        ("luma-matte", "Luma Matte", {"matteMode": 5, "keyMode": 0, "matteGamma": 0.7, "edgeContrast": 180}),
        ("fade-left-right", "Fade Left to Right",
         {"fadeEnabled": True, "keyMode": 0, "matteMode": 4}),
        ("fade-vignette", "Fade Corners",
         {"fadeEnabled": True, "fadeStart": [0.5, 0.5], "fadeEnd": [1.0, 1.0],
          "keyMode": 0}),
        ("split-grid-reveal", "Split Grid Reveal",
         {"splitMode": 1, "splitProgress": 65, "keyMode": 0}),
        ("columns-wipe", "Columns Wipe",
         {"splitMode": 2, "splitColumns": 8, "splitProgress": 55, "keyMode": 0}),
        ("radial-reveal", "Radial Reveal",
         {"splitMode": 5, "revealRadius": 55, "keyMode": 0}),
        ("tight-edge-key", "Tight Edge Key",
         {"matteMode": 8, "chokeAmount": 3, "matteFeather": 0.5,
          "edgeContrast": 170, "blackClip": 10}),
        ("crop-letterbox", "Crop Letterbox",
         {"cropOn": True, "cropTop": 12, "cropBottom": 12, "keyMode": 0}),
        ("split-by-mask", "Split By Mask",
         {"splitMode": 6, "keyMode": 0, "matteMode": 4}),
        ("soft-hair-key", "Soft Hair Key",
         {"matteMode": 8, "keySoftness": 42, "matteFeather": 3.5,
          "chokeAmount": -1, "whiteClip": 88}),
    ],
    [
        (r"""
float mt_key_matte(vec4 q_src) {
    int q_mode = int(floor(keyMode + 0.5));
    if (q_mode == 0) return q_src.a;
    vec3 q_srgb = fx_srgb(q_src.rgb);
    float q_dist;
    if (q_mode == 2) {
        q_dist = clamp(0.5 - (q_srgb.g - max(q_srgb.r, q_srgb.b)) * 1.7, 0.0, 1.0);
    } else if (q_mode == 3) {
        q_dist = clamp(0.5 - (q_srgb.b - max(q_srgb.r, q_srgb.g)) * 1.7, 0.0, 1.0);
    } else if (q_mode == 1) {
        float q_green = clamp(0.5 - (q_srgb.g - max(q_srgb.r, q_srgb.b)) * 1.7, 0.0, 1.0);
        float q_blue = clamp(0.5 - (q_srgb.b - max(q_srgb.r, q_srgb.g)) * 1.7, 0.0, 1.0);
        q_dist = min(q_green, q_blue);
    } else if (q_mode == 5) {                            // Luminance Key
        q_dist = fx_luma(q_src.rgb);
    } else if (q_mode == 6) {                            // Chroma Difference
        vec3 q_key2 = fx_srgb(keyColor.rgb);
        q_dist = length(q_srgb - q_key2) * 0.85;
    } else {
        vec3 q_key = fx_srgb(keyColor.rgb);
        vec2 q_c1 = vec2(dot(q_srgb, vec3(-0.1687, -0.3313, 0.5)),
                         dot(q_srgb, vec3(0.5, -0.4187, -0.0813)));
        vec2 q_c2 = vec2(dot(q_key, vec3(-0.1687, -0.3313, 0.5)),
                         dot(q_key, vec3(0.5, -0.4187, -0.0813)));
        q_dist = length(q_c1 - q_c2) * 1.9;
    }
    float q_tol = keyTolerance * 0.01;
    float q_soft = max(keySoftness * 0.01, 0.002);
    float q_m = smoothstep(q_tol - q_soft, q_tol + q_soft, q_dist);
    return q_m * q_src.a;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_muv = (uv - 0.5) * (100.0 / max(matteScale, 1.0))
               + matteOffset;
    vec4 q_matte_src = matteLayer_connected
        ? fx_straight(textureLod(matteLayer, q_muv, 0.0)) : q_orig;
    float q_a = q_orig.a;
    float q_b = q_matte_src.a;
    float q_luma_b = fx_luma(q_matte_src.rgb) * q_b;
    int q_mode = int(floor(matteMode + 0.5));
    float q_matte;
    if (q_mode == 0) q_matte = max(q_a, q_b);
    else if (q_mode == 1) q_matte = clamp(q_a - q_b, 0.0, 1.0);
    else if (q_mode == 2) q_matte = min(q_a, q_b);
    else if (q_mode == 3) q_matte = abs(q_a - q_b);
    else if (q_mode == 4) q_matte = q_b;
    else if (q_mode == 5) q_matte = q_luma_b;
    else if (q_mode == 6) q_matte = q_a * (1.0 - q_b);
    else if (q_mode == 7) q_matte = q_a * (1.0 - q_luma_b);
    else q_matte = mt_key_matte(q_orig);
    if (q_mode != 8 && keyMode > 0.5) q_matte = min(q_matte, mt_key_matte(q_orig));
    q_matte = pow(clamp(q_matte * matteStrength * 0.01, 0.0, 1.0),
                  1.0 / max(matteGamma, 0.05));
    // Fade transparency: linear ramp between two points.
    if (fadeEnabled > 0.5) {
        vec2 q_axis = fadeEnd - fadeStart;
        float q_t = dot(uv - fadeStart, q_axis) / max(dot(q_axis, q_axis), 1e-5);
        float q_soft = fadeSoftness * 0.005;
        float q_fade = smoothstep(0.5 - q_soft - 0.5, 0.5 + q_soft + 0.5, q_t);
        q_fade = clamp(q_t + (q_fade - q_t) * fadeSoftness * 0.01, 0.0, 1.0);
        if (fadeInvert > 0.5) q_fade = 1.0 - q_fade;
        q_matte *= q_fade;
    }
    // Split / blending reveal.
    int q_split = int(floor(splitMode + 0.5));
    if (q_split > 0) {
        vec2 q_luv = aurea_layer_uv(uv);
        float q_prog = splitProgress * 0.01;
        float q_reveal = 1.0;
        if (q_split <= 3) {
            vec2 q_cells = vec2(q_split == 2 ? splitColumns : splitColumns,
                                q_split == 3 ? splitRows : splitRows);
            if (q_split == 2) q_cells.y = 1.0;
            if (q_split == 3) q_cells.x = 1.0;
            vec2 q_cell = floor(q_luv * q_cells);
            vec2 q_local = fract(q_luv * q_cells);
            float q_order = (q_cell.x + q_cell.y * q_cells.x)
                          / max(q_cells.x * q_cells.y, 1.0);
            float q_thresh = mix(q_prog, q_prog * 1.6 - q_order * 0.6,
                                 splitStagger * 0.01);
            q_reveal = smoothstep(q_thresh - 0.08, q_thresh + 0.08,
                                  1.0 - length(q_local - 0.5));
            vec2 q_gap = vec2(splitGap) / max(aurea.layer.xy, vec2(1.0)) * q_cells;
            vec2 q_edge = smoothstep(vec2(0.0), q_gap + splitFeather * 0.002, q_local)
                        * smoothstep(vec2(1.0), vec2(1.0) - q_gap
                                     - splitFeather * 0.002, q_local);
            q_reveal *= q_edge.x * q_edge.y;
        } else {
            float q_d = length((q_luv - revealCenter)
                               * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0)));
            float q_r = revealRadius * 0.01 * (q_split == 4 ? q_prog : 1.0);
            q_reveal = smoothstep(q_r, q_r - revealSoftness * 0.004, q_d);
            if (q_split == 4) {
                float q_n = fx_fbm(fx_px(uv) * 0.008 + float(seed) * 0.19, 4);
                q_reveal *= smoothstep(q_prog - 0.25, q_prog + 0.05, q_n + q_prog * 0.4);
            }
        }
        q_matte *= clamp(q_reveal, 0.0, 1.0);
    }
    if (q_split >= 6) {
        if (q_split == 6) q_matte *= q_b;                // inside mask
        else if (q_split == 7) q_matte *= 1.0 - q_b;     // outside mask
        else if (q_split == 8) q_matte *= step(0.92, q_a);
        else q_matte *= clamp(q_a * (1.0 - q_a) * 4.0, 0.0, 1.0);
    }
    if (matteInvert > 0.5) q_matte = q_a * (1.0 - clamp(q_matte, 0.0, 1.0));
    if (garbageMatte > 0.01) {
        vec2 q_c = abs(aurea_layer_uv(uv) - 0.5) * 2.0;
        float q_g = smoothstep(1.0, 1.0 - garbageMatte * 0.01,
                               max(q_c.x, q_c.y));
        q_matte *= q_g;
    }
    if (keyDetail > 0.01) {
        float q_hp = abs(q_a - sc_alpha_at(uv + fx_uv(vec2(2.0, 0.0))));
        q_matte = clamp(q_matte + q_hp * keyDetail * 0.004, 0.0, 1.0);
    }
    if (cropOn > 0.5) {
        vec2 q_l = aurea_layer_uv(uv);
        float q_f = max(cropFeather, 0.5) / max(aurea.layer.x, 1.0);
        float q_crop = smoothstep(cropLeft * 0.01 - q_f, cropLeft * 0.01 + q_f, q_l.x)
            * smoothstep(1.0 - cropRight * 0.01 + q_f,
                         1.0 - cropRight * 0.01 - q_f, q_l.x)
            * smoothstep(cropTop * 0.01 - q_f, cropTop * 0.01 + q_f, q_l.y)
            * smoothstep(1.0 - cropBottom * 0.01 + q_f,
                         1.0 - cropBottom * 0.01 - q_f, q_l.y);
        q_matte *= clamp(q_crop, 0.0, 1.0);
    }
    // Edge refine: choke by neighbour matte, feather by blur (approx in one
    // pass using source alpha neighbours).
    if (abs(chokeAmount) > 0.05 || matteFeather > 0.05) {
        float q_r = max(abs(chokeAmount), matteFeather);
        float q_acc = chokeAmount > 0.0 ? 1.0 : 0.0;
        float q_sum = 0.0;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * AUREA_PI * 0.25;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r);
            float q_na = sc_alpha_at(uv + q_off);
            q_acc = chokeAmount > 0.0 ? min(q_acc, q_na) : max(q_acc, q_na);
            q_sum += q_na;
        }
        float q_blurred = q_sum * 0.125;
        q_matte = mix(q_matte, q_matte * q_acc / max(q_a, 0.001),
                      clamp(abs(chokeAmount) / 4.0, 0.0, 1.0));
        q_matte = mix(q_matte, q_matte * q_blurred / max(q_a, 0.001),
                      clamp(matteFeather / 6.0, 0.0, 0.8));
    }
    float q_lo = blackClip * 0.01;
    float q_hi = max(whiteClip * 0.01, q_lo + 0.01);
    q_matte = clamp((q_matte - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_matte = pow(q_matte, edgeContrast * 0.01);
    // Despill + foreground grade.
    vec3 q_rgb = q_orig.rgb;
    if (keyMode > 0.5 && despillAmount > 0.01) {
        float q_w = despillAmount * 0.01 * (1.0 - q_matte * 0.5);
        vec3 q_srgb = fx_srgb(q_rgb);
        if (q_srgb.g >= q_srgb.b) {
            float q_cap = max(q_rgb.r, q_rgb.b);
            q_rgb.g = mix(q_rgb.g, min(q_rgb.g, q_cap * 1.04), q_w);
        } else {
            float q_cap = max(q_rgb.r, q_rgb.g);
            q_rgb.b = mix(q_rgb.b, min(q_rgb.b, q_cap * 1.04), q_w);
        }
        if (abs(spillHueShift) > 0.01) {
            vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + spillHueShift / 360.0
                            * (1.0 - q_matte));
            q_rgb = fx_hsv2rgb(q_hsv);
        }
        float q_l = fx_luma(q_rgb);
        q_rgb = mix(q_rgb, vec3(q_l),
                    clamp(despillDesaturate * 0.01 * (1.0 - q_matte), 0.0, 1.0));
    }
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, foregroundSaturation * 0.01)
          * (foregroundBrightness * 0.01);
    float q_band = q_matte * (1.0 - q_matte) * 4.0;
    q_rgb = mix(q_rgb, edgeWrapColor.rgb, clamp(q_band * edgeWrap * 0.01, 0.0, 1.0));
    float q_out_a = premultiplyMatte > 0.5 ? clamp(q_matte, 0.0, 1.0) : q_a;
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), q_out_a);
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_result = vec4(vec3(q_matte), 1.0);
    else if (q_view == 2) q_result = vec4(mix(backgroundColor.rgb, q_rgb, q_matte), 1.0);
    else if (q_view == 3) {
        vec3 q_srgb = fx_srgb(q_orig.rgb);
        float q_spill = clamp(max(q_srgb.g, q_srgb.b) - q_srgb.r, 0.0, 1.0);
        q_result = vec4(vec3(q_spill, q_spill * 0.35, 0.0), 1.0);
    } else if (q_view == 4) {
        q_result = aurea_layer_uv(uv).x < 0.5 ? q_orig : q_result;
    }
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", None),
    ],
    160,
)


# ---------------------------------------------------------------- ChromeFX
# Original: one-click Y2K liquid chrome. Main controls: metal type, bevel,
# environment bands, iridescence, melt. Defaults = promo look immediately.
shader_plugin(
    "chromefx", "ChromeFX", "animafx", "AnimaFX",
    "ChromeFX Metal",
    "Y2K liquid chrome for text, logos and shapes: bevel normals from the "
    "alpha, a procedural studio environment with sharp horizon and softbox "
    "strips, thin-film iridescence, melt, sparkle and chromatic separation.",
    [
        E("metalType", "Metal Type",
          ["Liquid Chrome", "Mirror Chrome", "Gold", "Rose Gold",
           "Black Chrome", "Holographic", "Oil Slick", "Copper"], 0),
        F("bevelWidth", "Bevel Width (px)", 26, 1, 160),
        F("bevelDepth", "Bevel Depth (%)", 85, 0, 300),
        F("bevelSoftness", "Bevel Softness (%)", 55, 0, 100),
        F("meltAmount", "Melt (%)", 22, 0, 100),
        F("meltDrips", "Melt Drips (%)", 18, 0, 100),
        F("horizonPosition", "Horizon Position (%)", 52, 0, 100),
        F("horizonSharpness", "Horizon Sharpness (%)", 82, 0, 100),
        C("skyColor", "Sky Colour", "#F4F8FF"),
        C("groundColor", "Ground Colour", "#14161D"),
        F("softboxAmount", "Softbox Highlights (%)", 80, 0, 300),
        F("softboxWidth", "Softbox Width (%)", 16, 1, 80),
        F("softboxCount", "Softbox Count", 2, 0, 4),
        F("softboxAngle", "Softbox Angle (deg)", -24, -180, 180),
        F("envRotation", "Environment Rotation (deg)", 0, -360, 360),
        F("envContrast", "Environment Contrast (%)", 115, 20, 300),
        F("envBrightness", "Environment Brightness (%)", 105, 0, 300),
        F("roughness", "Roughness (%)", 12, 0, 100),
        F("iridescence", "Iridescence (%)", 38, 0, 100),
        F("iridescenceScale", "Iridescence Scale", 2.2, 0.2, 8),
        F("iridescenceShift", "Iridescence Shift (deg)", 0, -360, 360),
        C("tintColor", "Metal Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("edgeHighlight", "Edge Highlight (%)", 55, 0, 300),
        F("edgeDarken", "Edge Darken (%)", 35, 0, 100),
        F("innerShadow", "Inner Shadow (%)", 30, 0, 100),
        F("sparkleAmount", "Sparkle (%)", 25, 0, 100),
        F("sparkleSize", "Sparkle Size (px)", 2.2, 0.5, 12),
        F("sparkleSpeed", "Sparkle Speed (Hz)", 0.7, 0, 6),
        F("chromaticAberration", "Chromatic Aberration (px)", 1.6, 0, 24),
        F("flowAmount", "Liquid Flow (%)", 20, 0, 100),
        F("flowSpeed", "Flow Speed (Hz)", 0.25, 0, 4),
        B("animateEnv", "Animate Environment", True),
        F("envSpeed", "Environment Speed (Hz)", 0.05, 0, 2),
        F("glowAmount", "Glow (%)", 18, 0, 200),
        C("glowColor", "Glow Colour", "#BFD4FF"),
        F("shadowOpacity", "Drop Shadow (%)", 30, 0, 100),
        F("shadowDistance", "Shadow Distance (px)", 14, 0, 160),
        F("shadowBlur", "Shadow Blur (px)", 18, 0, 160),
        A("shadowAngle", "Shadow Angle", 90),
        F("backgroundMix", "Keep Original Colour (%)", 0, 0, 100),
        LI("envLayer", "Environment Layer"),
        F("envLayerAmount", "Environment Layer Mix (%)", 80, 0, 100),
        B("preserveAlpha", "Preserve Alpha", True),
        E("bevelProfile", "Bevel Profile",
          ["Round", "Sharp", "Step", "Concave", "Inflated"], 0),
        A("sunAngle", "Sun Angle"),
        F("sunHeight", "Sun Height (%)", 65, 0, 100),
        F("sunIntensity", "Sun Glint (%)", 100, 0, 300),
        C("horizonColor", "Horizon Colour", "#FFFFFF"),
        F("horizonGlow", "Horizon Glow (%)", 35, 0, 200),
        F("reflectionBlur", "Reflection Blur (%)", 0, 0, 100),
        F("outlineAmount", "Outline (%)", 0, 0, 100),
        C("outlineColor", "Outline Colour", "#101018"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 999),
    ],
    [
        ("default", "Default", None),
        ("y2k-logo", "Y2K Logo", {"iridescence": 55, "bevelWidth": 34,
                                  "softboxAmount": 110, "meltAmount": 30}),
        ("mirror-chrome", "Mirror Chrome", {"metalType": 1, "roughness": 2,
                                            "iridescence": 8,
                                            "horizonSharpness": 96}),
        ("liquid-gold", "Liquid Gold", {"metalType": 2, "iridescence": 18, "skyColor": "#FFF3D6", "groundColor": "#3A2408", "envContrast": 150}),
        ("rose-gold", "Rose Gold", {"metalType": 3, "iridescence": 24, "skyColor": "#FFE9E4", "groundColor": "#33181C", "roughness": 18}),
        ("black-chrome", "Black Chrome", {"metalType": 4, "envContrast": 150,
                                          "skyColor": "#9FB4CC"}),
        ("holographic", "Holographic", {"metalType": 5, "iridescence": 92,
                                        "iridescenceScale": 3.6}),
        ("oil-slick", "Oil Slick", {"metalType": 6, "iridescence": 80,
                                    "groundColor": "#05060A"}),
        ("copper", "Copper", {"metalType": 7, "roughness": 20, "skyColor": "#FFE8D8", "groundColor": "#2A1408", "envContrast": 140}),
        ("melted-type", "Melted Type", {"meltAmount": 72, "meltDrips": 65,
                                        "bevelWidth": 44}),
        ("sharp-bevel", "Sharp Bevel", {"bevelSoftness": 8, "bevelDepth": 140,
                                        "edgeHighlight": 110}),
        ("soft-inflated", "Soft Inflated", {"bevelWidth": 80, "bevelSoftness": 92,
                                            "roughness": 30}),
        ("studio-product", "Studio Product", {"softboxCount": 3,
                                              "shadowOpacity": 45,
                                              "glowAmount": 8}),
        ("step-bevel", "Step Bevel", {"bevelProfile": 2, "bevelDepth": 150,
                                      "outlineAmount": 35}),
        ("inflated-balloon", "Inflated Balloon",
         {"bevelProfile": 4, "bevelWidth": 90, "roughness": 22,
          "iridescence": 60}),
        ("rainbow-chrome", "Rainbow Chrome", {"iridescence": 100,
                                              "tintColor": "#FFE0F4",
                                              "tintAmount": 30}),
    ],
    [
        # Pass 1 (half res): height field = blurred alpha (melt applied by
        # warping sample position downward with noise, then threshold soft).
        (r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_melt = meltAmount * 0.01;
    float q_drip = fx_noise(vec2(q_px.x * 0.012, float(seed) * 0.31));
    vec2 q_warp = vec2(0.0, -q_melt * (10.0 + meltDrips * 0.9 * q_drip));
    float q_flow = flowAmount * 0.01
        * fx_fbm(q_px * 0.006 + vec2(0.0, aurea.time.x * flowSpeed * 0.35)
                 + float(seed) * 0.17, 3);
    q_warp += vec2(q_flow * 26.0, q_flow * 10.0);
    vec4 q_h = fx_blur_src(uv + fx_uv(q_warp), max(bevelWidth, 1.0), 40);
    float q_height = clamp(q_h.a, 0.0, 1.0);
    q_height = pow(q_height, mix(0.55, 1.6, bevelSoftness * 0.01));
    int q_bp = int(floor(bevelProfile + 0.5));
    if (q_bp == 1) q_height = pow(q_height, 0.45);                 // Sharp
    else if (q_bp == 2) q_height = floor(q_height * 4.0) / 4.0
                                  + fract(q_height * 4.0) * 0.25;  // Step
    else if (q_bp == 3) q_height = 1.0 - pow(1.0 - q_height, 2.4); // Concave
    else if (q_bp == 4) q_height = sin(q_height * 1.5707963);      // Inflated
    return vec4(q_height, q_h.a, sc_alpha_at(uv), 1.0);
}
""", {"target": "fxa", "scale": 0.5}),
        (r"""
vec3 cx_metal_tint(float q_metal) {
    if (q_metal < 0.5) return vec3(1.0);
    if (q_metal < 1.5) return vec3(0.98, 1.0, 1.05);
    if (q_metal < 2.5) return vec3(1.0, 0.71, 0.29);      // gold
    if (q_metal < 3.5) return vec3(1.0, 0.62, 0.52);      // rose gold
    if (q_metal < 4.5) return vec3(0.32, 0.34, 0.40);     // black chrome
    if (q_metal < 5.5) return vec3(0.92, 0.95, 1.05);     // holographic
    if (q_metal < 6.5) return vec3(0.45, 0.48, 0.58);     // oil slick
    return vec3(0.95, 0.55, 0.35);                        // copper
}
vec3 cx_env(vec3 q_dir) {
    float q_rot = radians(envRotation)
        + (animateEnv > 0.5 ? aurea.time.x * envSpeed * 6.2831853 : 0.0);
    vec2 q_xz = fx_rot(q_dir.xz, q_rot);
    float q_horizon = (horizonPosition - 50.0) * 0.012;
    float q_sharp = mix(1.2, 26.0, horizonSharpness * 0.01);
    float q_band = smoothstep(q_horizon - 1.0 / q_sharp,
                              q_horizon + 1.0 / q_sharp, q_dir.y);
    vec3 q_col = mix(groundColor.rgb, skyColor.rgb, q_band);
    q_col += horizonColor.rgb * horizonGlow * 0.01
           * exp(-abs(q_dir.y - q_horizon) * 9.0);
    if (envLayer_connected) {
        vec2 q_euv = vec2(atan(q_xz.y, q_xz.x) / 6.2831853 + 0.5,
                          clamp(0.5 - q_dir.y * 0.5, 0.0, 1.0));
        vec4 q_env = fx_straight(textureLod(envLayer, q_euv, 0.0));
        q_col = mix(q_col, q_env.rgb, envLayerAmount * 0.01 * q_env.a);
    }
    // Ground reflection streak + sky gradient for value structure.
    q_col += groundColor.rgb * 0.6 * pow(clamp(1.0 - abs(q_dir.y - q_horizon) * 3.0,
                                               0.0, 1.0), 3.0);
    q_col *= 0.75 + 0.45 * clamp(q_dir.y, 0.0, 1.0);
    // Softbox strips: bright vertical bands in azimuth.
    float q_az = atan(q_xz.y, q_xz.x);
    float q_sb = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (float(q_i) >= softboxCount) break;
        float q_center = radians(softboxAngle) + float(q_i) * 2.094
                       + mod(float(seed), 7.0) * 0.11;
        float q_d = abs(mod(q_az - q_center + AUREA_PI, AUREA_PI * 2.0) - AUREA_PI);
        float q_w = max(softboxWidth * 0.01, 0.01);
        q_sb += exp(-q_d * q_d / (q_w * q_w))
              * smoothstep(-0.25, 0.35, q_dir.y);
    }
    q_col += vec3(1.0) * q_sb * softboxAmount * 0.012;
    // Sun disc glint.
    vec2 q_sun_xz = fx_dir(sunAngle);
    vec3 q_sun = normalize(vec3(q_sun_xz.x, sunHeight * 0.014, q_sun_xz.y));
    q_col += vec3(1.0, 0.97, 0.9)
           * pow(max(dot(q_dir, q_sun), 0.0),
                 mix(220.0, 24.0, reflectionBlur * 0.01))
           * 2.4 * sunIntensity * 0.01;
    q_col = pow(max(q_col, vec3(0.0)), vec3(envContrast * 0.01))
          * (envBrightness * 0.01);
    return q_col;
}
vec3 cx_shade(vec2 uv, float q_ca) {
    vec2 q_e = fx_uv(vec2(2.0));
    float q_hc = textureLod(fxa, uv, 0.0).r;
    float q_hx = textureLod(fxa, uv + vec2(q_e.x + q_ca, 0.0), 0.0).r
               - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).r;
    float q_hy = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).r
               - textureLod(fxa, uv - vec2(0.0, q_e.y + q_ca), 0.0).r;
    float q_depth = bevelDepth * 0.028;
    vec3 q_n = normalize(vec3(-q_hx * q_depth * 22.0,
                              q_hy * q_depth * 22.0, 1.0));
    if (roughness > 1.0) {
        vec2 q_jit = vec2(fx_hash(floor(fx_px(uv) / 3.0) + float(seed)),
                          fx_hash(floor(fx_px(uv) / 3.0) + 31.7)) - 0.5;
        q_n = normalize(q_n + vec3(q_jit * roughness * 0.004, 0.0));
    }
    vec3 q_view = vec3(0.0, 0.0, 1.0);
    vec3 q_refl = reflect(-q_view, q_n);
    q_refl.y = -q_refl.y;
    vec3 q_col = cx_env(normalize(q_refl));
    // Thin-film iridescence from view angle + height.
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 1.6);
    float q_phase = q_fres * iridescenceScale * 6.2831853
                  + radians(iridescenceShift) + q_hc * 2.2;
    vec3 q_film = 0.5 + 0.5 * cos(q_phase + vec3(0.0, 2.094, 4.188));
    float q_irid = iridescence * 0.01;
    if (metalType > 4.5 && metalType < 6.5) q_irid = max(q_irid, 0.75);
    q_col = mix(q_col, q_col * (0.35 + q_film * 1.5), clamp(q_irid, 0.0, 1.0));
    q_col *= cx_metal_tint(metalType);
    q_col = mix(q_col, q_col * tintColor.rgb, tintAmount * 0.01);
    // Edge highlight / darken / inner shadow from height.
    float q_edge = clamp(length(vec2(q_hx, q_hy)) * 9.0, 0.0, 1.0);
    q_col += vec3(1.0) * q_edge * edgeHighlight * 0.004
           * clamp(0.5 - q_hy * 4.0, 0.0, 1.0);
    q_col *= 1.0 - q_edge * edgeDarken * 0.006;
    q_col *= 1.0 - (1.0 - q_hc) * innerShadow * 0.005;
    return q_col;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_field = textureLod(fxa, uv, 0.0);
    float q_alpha = clamp(max(q_orig.a, smoothstep(0.42, 0.58, q_field.g)
                              * meltAmount * 0.01), 0.0, 1.0);
    if (preserveAlpha > 0.5) q_alpha = q_orig.a;
    float q_ca = chromaticAberration * fx_uv(vec2(1.0)).x;
    vec3 q_col;
    q_col.r = cx_shade(uv + vec2(q_ca, 0.0), 0.0).r;
    q_col.g = cx_shade(uv, 0.0).g;
    q_col.b = cx_shade(uv - vec2(q_ca, 0.0), 0.0).b;
    // Sparkle glints on bright bevel crests.
    if (sparkleAmount > 0.01) {
        vec2 q_cell = floor(fx_px(uv) / max(sparkleSize * 3.0, 1.0));
        float q_h = fx_hash(q_cell + float(seed) * 0.53);
        float q_tw = pow(0.5 + 0.5 * sin(aurea.time.x * sparkleSpeed * 6.2831853
                                         + q_h * 40.0), 6.0);
        float q_glint = step(0.93, q_h) * q_tw * fx_luma(q_col);
        q_col += vec3(1.0) * q_glint * sparkleAmount * 0.02;
    }
    if (outlineAmount > 0.01) {
        float q_band = clamp(q_field.g * (1.0 - q_field.g) * 4.0, 0.0, 1.0);
        q_col = mix(q_col, outlineColor.rgb,
                    q_band * outlineAmount * 0.01 * q_alpha);
    }
    q_col = mix(q_col, q_orig.rgb, backgroundMix * 0.01);
    vec4 q_result = vec4(max(q_col, vec3(0.0)), q_alpha);
    // Drop shadow + glow behind, from blurred height field.
    vec2 q_sh_off = fx_uv(fx_dir(shadowAngle) * shadowDistance);
    vec2 q_sh_e = fx_uv(vec2(max(shadowBlur, 0.5)));
    float q_sh = (textureLod(fxa, uv - q_sh_off, 0.0).g
        + textureLod(fxa, uv - q_sh_off + vec2(q_sh_e.x, 0.0), 0.0).g
        + textureLod(fxa, uv - q_sh_off - vec2(q_sh_e.x, 0.0), 0.0).g
        + textureLod(fxa, uv - q_sh_off + vec2(0.0, q_sh_e.y), 0.0).g
        + textureLod(fxa, uv - q_sh_off - vec2(0.0, q_sh_e.y), 0.0).g) * 0.2;
    vec4 q_canvas = vec4(vec3(0.0), q_sh * shadowOpacity * 0.01 * (1.0 - q_alpha));
    float q_glow = clamp(q_field.g - q_alpha, 0.0, 1.0) * glowAmount * 0.01;
    q_canvas = fx_straight(fx_composite(fx_out(vec4(glowColor.rgb, q_glow)),
                                        fx_out(q_canvas), 0.0));
    q_result = fx_straight(fx_composite(fx_out(q_result), fx_out(q_canvas), 0.0));
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", {"inputs": {"fxa": "fxa"}}),
    ],
    320,
)

# ---------------------------------------------------------------- Dresser
# Original: Photoshop-style layer styles manager. Main controls are the ten
# styles themselves, in Photoshop order, each enable-first with its key
# settings; presets act as the style library.
shader_plugin(
    "dresser", "Dresser", "berend-van-eerde", "Berend van Eerde",
    "Dresser Layer Styles",
    "Full layer-styles stack in one effect: drop shadow, inner shadow, "
    "outer/inner glow, bevel and emboss, satin, colour, gradient and "
    "pattern overlays and stroke, with a preset style library.",
    [
        E("layerBlendMode", "Blending Options: Blend Mode", BLEND12, 0),
        F("layerOpacity", "Blending Options: Opacity (%)", 100, 0, 100),
        B("useGlobalLight", "Use Global Light", True),
        A("globalLightAngle", "Global Light Angle", 120, "useGlobalLight"),
        B("dropShadowOn", "Drop Shadow", True),
        E("dropShadowBlend", "Drop Shadow Blend Mode", BLEND12, 2),
        C("dropShadowColor", "Drop Shadow Colour", "#000000"),
        F("dropShadowOpacity", "Drop Shadow Opacity (%)", 45, 0, 100),
        A("dropShadowAngle", "Drop Shadow Angle", 120),
        F("dropShadowDistance", "Drop Shadow Distance (px)", 10, 0, 300),
        F("dropShadowSize", "Drop Shadow Size (px)", 18, 0, 300),
        F("dropShadowSpread", "Drop Shadow Spread (%)", 8, 0, 100),
        E("dropShadowContour", "Drop Shadow Contour", CONTOURS, 0),
        F("dropShadowNoise", "Drop Shadow Noise (%)", 0, 0, 100),
        B("innerShadowOn", "Inner Shadow", False),
        E("innerShadowBlend", "Inner Shadow Blend Mode", BLEND12, 2),
        C("innerShadowColor", "Inner Shadow Colour", "#000000"),
        F("innerShadowOpacity", "Inner Shadow Opacity (%)", 55, 0, 100),
        A("innerShadowAngle", "Inner Shadow Angle", 120),
        F("innerShadowDistance", "Inner Shadow Distance (px)", 6, 0, 200),
        F("innerShadowSize", "Inner Shadow Size (px)", 12, 0, 200),
        F("innerShadowChoke", "Inner Shadow Choke (%)", 0, 0, 100),
        B("outerGlowOn", "Outer Glow", False),
        E("outerGlowBlend", "Outer Glow Blend Mode", BLEND12, 3),
        C("outerGlowColor", "Outer Glow Colour", "#66CCFF"),
        F("outerGlowOpacity", "Outer Glow Opacity (%)", 65, 0, 100),
        F("outerGlowSize", "Outer Glow Size (px)", 26, 0, 300),
        F("outerGlowSpread", "Outer Glow Spread (%)", 12, 0, 100),
        E("outerGlowTechnique", "Outer Glow Technique",
          ["Softer", "Precise"], 0),
        F("outerGlowRange", "Outer Glow Range (%)", 50, 1, 100),
        F("outerGlowJitter", "Outer Glow Jitter (%)", 0, 0, 100),
        B("innerGlowOn", "Inner Glow", False),
        E("innerGlowBlend", "Inner Glow Blend Mode", BLEND12, 3),
        C("innerGlowColor", "Inner Glow Colour", "#FFFFFF"),
        F("innerGlowOpacity", "Inner Glow Opacity (%)", 55, 0, 100),
        F("innerGlowSize", "Inner Glow Size (px)", 18, 0, 200),
        F("innerGlowChoke", "Inner Glow Choke (%)", 0, 0, 100),
        E("innerGlowSource", "Inner Glow Source", ["Edge", "Center"], 0),
        B("bevelOn", "Bevel and Emboss", True),
        E("bevelStyle", "Bevel Style",
          ["Inner Bevel", "Outer Bevel", "Emboss", "Pillow Emboss",
           "Stroke Emboss"], 0),
        E("bevelTechnique", "Bevel Technique",
          ["Smooth", "Chisel Hard", "Chisel Soft"], 0),
        E("bevelDirection", "Bevel Direction", ["Up", "Down"], 0),
        E("bevelGlossContour", "Gloss Contour", CONTOURS, 0),
        E("bevelHighlightBlend", "Highlight Blend Mode", BLEND12, 3),
        E("bevelShadowBlend", "Shadow Blend Mode", BLEND12, 2),
        F("bevelDepth", "Bevel Depth (%)", 120, 1, 1000),
        F("bevelSize", "Bevel Size (px)", 9, 0, 120),
        F("bevelSoften", "Bevel Soften (px)", 3, 0, 60),
        A("bevelAngle", "Bevel Light Angle", 120),
        F("bevelAltitude", "Bevel Altitude (deg)", 42, 0, 90),
        C("bevelHighlight", "Bevel Highlight Colour", "#FFFFFF"),
        F("bevelHighlightOpacity", "Highlight Opacity (%)", 75, 0, 100),
        C("bevelShadow", "Bevel Shadow Colour", "#000000"),
        F("bevelShadowOpacity", "Shadow Opacity (%)", 55, 0, 100),
        B("satinOn", "Satin", False),
        E("satinBlend", "Satin Blend Mode", BLEND12, 2),
        E("satinContour", "Satin Contour", CONTOURS, 0),
        C("satinColor", "Satin Colour", "#000000"),
        F("satinOpacity", "Satin Opacity (%)", 40, 0, 100),
        A("satinAngle", "Satin Angle", 19),
        F("satinDistance", "Satin Distance (px)", 14, 0, 200),
        F("satinSize", "Satin Size (px)", 16, 0, 200),
        B("satinInvert", "Satin Invert", False),
        B("colorOverlayOn", "Color Overlay", False),
        E("colorOverlayBlend", "Color Overlay Blend Mode", BLEND12, 0),
        C("colorOverlayColor", "Color Overlay Colour", "#FF5533"),
        F("colorOverlayOpacity", "Color Overlay Opacity (%)", 100, 0, 100),
        B("gradientOverlayOn", "Gradient Overlay", False),
        E("gradientBlend", "Gradient Blend Mode", BLEND12, 0),
        E("gradientStyle", "Gradient Style",
          ["Linear", "Radial", "Angle", "Reflected", "Diamond"], 0),
        B("gradientReverse", "Gradient Reverse", False),
        F("gradientDither", "Gradient Dither (%)", 0, 0, 100),
        GR("gradientOverlayColors", "Gradient Overlay Colours",
           ["#3A7BD5", "#00D2FF"]),
        F("gradientOverlayOpacity", "Gradient Opacity (%)", 85, 0, 100),
        A("gradientOverlayAngle", "Gradient Angle", 90),
        F("gradientOverlayScale", "Gradient Scale (%)", 100, 10, 300),
        B("patternOverlayOn", "Pattern Overlay", False),
        E("patternBlend", "Pattern Blend Mode", BLEND12, 0),
        E("patternType", "Pattern",
          ["Dots", "Stripes", "Diagonal", "Checker", "Grid", "Noise"], 0),
        C("patternColor", "Pattern Colour", "#000000"),
        F("patternOpacity", "Pattern Opacity (%)", 35, 0, 100),
        F("patternScale", "Pattern Scale (px)", 18, 2, 200),
        A("patternAngle", "Pattern Angle", 0),
        B("strokeOn", "Stroke", False),
        E("strokeFillType", "Stroke Fill Type",
          ["Color", "Gradient", "Pattern"], 0),
        GR("strokeGradient", "Stroke Gradient", ["#FF5533", "#FFB020"]),
        B("strokeOverprint", "Stroke Overprint", False),
        C("strokeColor", "Stroke Colour", "#FFFFFF"),
        F("strokeOpacity", "Stroke Opacity (%)", 100, 0, 100),
        F("strokeSize", "Stroke Size (px)", 4, 0, 80),
        E("strokePosition", "Stroke Position",
          ["Outside", "Inside", "Center"], 0),
        F("fillOpacity", "Fill Opacity (%)", 100, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 999),
    ],
    [
        ("default", "Default", None),
        ("neon-sign", "Neon Sign",
         {"dropShadowOn": False, "outerGlowOn": True, "outerGlowColor": "#FF2E88",
          "outerGlowSize": 42, "outerGlowOpacity": 90, "innerGlowOn": True,
          "innerGlowColor": "#FF9EC6", "colorOverlayOn": True,
          "colorOverlayColor": "#FFF0F6", "bevelOn": False}),
        ("gold-metal", "Gold Metal",
         {"gradientOverlayOn": True, "gradientOverlayOpacity": 100,
          "bevelDepth": 220, "bevelSize": 6, "dropShadowOpacity": 55}),
        ("chrome-plate", "Chrome Plate",
         {"gradientOverlayOn": True, "bevelDepth": 300, "bevelSize": 4,
          "bevelHighlightOpacity": 100, "bevelShadowOpacity": 80}),
        ("neumorphism-soft", "Neumorphism Soft",
         {"dropShadowColor": "#B8C4D4", "dropShadowOpacity": 70,
          "dropShadowDistance": 12, "dropShadowSize": 24,
          "innerShadowOn": False, "bevelOn": False,
          "colorOverlayOn": True, "colorOverlayColor": "#E6ECF5"}),
        ("neumorphism-dark", "Neumorphism Dark",
         {"dropShadowColor": "#0B0E14", "dropShadowOpacity": 80,
          "colorOverlayOn": True, "colorOverlayColor": "#232833",
          "bevelOn": False, "innerGlowOn": True,
          "innerGlowColor": "#3A4356", "innerGlowOpacity": 40}),
        ("glass", "Glass",
         {"fillOpacity": 35, "innerGlowOn": True, "innerGlowSize": 30,
          "innerShadowOn": True, "innerShadowOpacity": 25,
          "strokeOn": True, "strokeOpacity": 55, "strokeSize": 2}),
        ("candy", "Candy",
         {"colorOverlayOn": True, "colorOverlayColor": "#FF5E9C",
          "bevelSize": 16, "bevelDepth": 160, "innerGlowOn": True,
          "innerGlowColor": "#FFD3E6", "dropShadowColor": "#7A1038"}),
        ("retro-poster", "Retro Poster",
         {"colorOverlayOn": True, "colorOverlayColor": "#F2B705",
          "strokeOn": True, "strokeColor": "#1D1D1B", "strokeSize": 6,
          "dropShadowColor": "#1D1D1B", "dropShadowOpacity": 100,
          "dropShadowDistance": 12, "dropShadowSize": 0, "bevelOn": False}),
        ("outline-only", "Outline Only",
         {"fillOpacity": 0, "strokeOn": True, "strokeSize": 5,
          "dropShadowOn": False, "bevelOn": False}),
        ("inner-glow-soft", "Inner Glow Soft",
         {"innerGlowOn": True, "innerGlowSize": 42, "innerGlowOpacity": 80,
          "dropShadowOn": False, "bevelOn": False}),
        ("satin-silk", "Satin Silk",
         {"satinOn": True, "satinOpacity": 55, "satinSize": 34,
          "satinColor": "#FFFFFF", "bevelSize": 14}),
        ("embossed-paper", "Embossed Paper",
         {"bevelStyle": 2, "bevelDepth": 90, "fillOpacity": 92,
          "dropShadowOn": False, "bevelHighlightOpacity": 90,
          "bevelShadowOpacity": 45}),
        ("radial-gradient-gem", "Radial Gradient Gem",
         {"gradientOverlayOn": True, "gradientStyle": 1,
          "gradientOverlayOpacity": 100, "bevelTechnique": 1,
          "bevelGlossContour": 3}),
        ("chisel-engraved", "Chisel Engraved",
         {"bevelTechnique": 1, "bevelDirection": 1, "bevelDepth": 260,
          "innerShadowOn": True, "innerShadowChoke": 45}),
        ("pattern-pop", "Pattern Pop",
         {"patternOverlayOn": True, "patternType": 0, "patternOpacity": 55,
          "colorOverlayOn": True, "colorOverlayColor": "#FFD23F",
          "strokeOn": True, "strokeColor": "#111111", "strokeSize": 5}),
    ],
    [
        # Pass 1 (half res): blurred alpha fields at several radii.
        # r = small blur (bevel/inner), g = medium (glow/stroke), b = large.
        (r"""
vec4 aurea_main(vec2 uv) {
    float q_small = fx_blur_src(uv, max(bevelSize, 1.0), 32).a;
    float q_med = fx_blur_src(uv, max(max(outerGlowSize, strokeSize * 2.0), 2.0), 32).a;
    float q_large = fx_blur_src(uv, max(max(dropShadowSize, outerGlowSize * 1.6), 2.0), 32).a;
    return vec4(q_small, q_med, q_large, sc_alpha_at(uv));
}
""", {"target": "fxa", "scale": 0.5}),
        (r"""
float dr_contour(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return sqrt(q_t);
    if (q_m == 3) return sin(q_t * 3.14159265);
    if (q_m == 4) return 1.0 - abs(q_t * 2.0 - 1.0);
    if (q_m == 5) return q_t * q_t * (3.0 - 2.0 * q_t);
    return q_t;
}
vec3 dr_mix(vec3 q_base, vec3 q_col, float q_amt, float q_mode) {
    return mix(q_base, fx_blend(q_base, q_col, q_mode),
               clamp(q_amt, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_f = textureLod(fxa, uv, 0.0);
    float q_a = q_orig.a;
    vec4 q_canvas = vec4(0.0);
    // Drop shadow (offset large-blur alpha, spread tightens the falloff).
    if (dropShadowOn > 0.5) {
        float q_ang = useGlobalLight > 0.5 ? globalLightAngle
                                           : dropShadowAngle;
        vec2 q_off = fx_uv(fx_dir(q_ang) * dropShadowDistance);
        float q_sh = textureLod(fxa, uv - q_off, 0.0).b;
        q_sh = pow(clamp(q_sh, 0.0, 1.0), mix(1.0, 0.35, dropShadowSpread * 0.01));
        q_sh = dr_contour(q_sh, dropShadowContour);
        if (dropShadowNoise > 0.01) {
            q_sh *= mix(1.0, fx_hash(floor(fx_px(uv) / 2.0)
                                     + float(seed) * 0.71) * 1.7,
                        dropShadowNoise * 0.01);
        }
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(dropShadowColor.rgb,
                        clamp(q_sh, 0.0, 1.0) * dropShadowOpacity * 0.01
                        * (1.0 - q_a * 0.85))),
            fx_out(q_canvas), dropShadowBlend));
    }
    // Outer glow.
    if (outerGlowOn > 0.5) {
        float q_glow = clamp(q_f.b * 1.25 - q_a, 0.0, 1.0);
        float q_precise = outerGlowTechnique > 0.5 ? 0.55 : 1.0;
        q_glow = pow(q_glow, mix(1.4, 0.45, outerGlowSpread * 0.01)
                             * q_precise);
        q_glow = pow(q_glow, clamp(50.0 / max(outerGlowRange, 1.0),
                                   0.3, 3.0));
        if (outerGlowJitter > 0.01) {
            q_glow *= mix(1.0, fx_noise(fx_px(uv) * 0.06
                                        + float(seed) * 0.37) * 1.8,
                          outerGlowJitter * 0.01);
        }
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(outerGlowColor.rgb,
                        clamp(q_glow, 0.0, 1.0) * outerGlowOpacity * 0.01)),
            fx_out(q_canvas), outerGlowBlend));
    }
    vec3 q_stroke_col = strokeColor.rgb;
    if (strokeFillType > 0.5 && strokeFillType < 1.5) {
        vec2 q_luv2 = aurea_layer_uv(uv) - 0.5;
        q_stroke_col = strokeGradient(clamp(
            dot(q_luv2, fx_dir(gradientOverlayAngle)) + 0.5, 0.0, 1.0)).rgb;
    } else if (strokeFillType > 1.5) {
        vec2 q_pp = fx_px(uv) / max(patternScale, 1.0);
        float q_pat2 = step(0.5, fract(q_pp.x + q_pp.y));
        q_stroke_col = mix(patternColor.rgb, strokeColor.rgb, q_pat2);
    }
    // Stroke outside / center (inside handled on the fill below).
    float q_stroke_out = 0.0;
    if (strokeOn > 0.5 && strokePosition < 0.5) {
        q_stroke_out = clamp(smoothstep(0.08, 0.5, q_f.g) - q_a, 0.0, 1.0);
    } else if (strokeOn > 0.5 && strokePosition > 1.5) {
        q_stroke_out = clamp(smoothstep(0.25, 0.55, q_f.g) - q_a, 0.0, 1.0);
    }
    if (q_stroke_out > 0.001) {
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(q_stroke_col, q_stroke_out * strokeOpacity * 0.01)),
            fx_out(q_canvas), 0.0));
    }
    // ---- fill with overlays ----
    vec3 q_fill = q_orig.rgb;
    if (colorOverlayOn > 0.5) {
        q_fill = dr_mix(q_fill, colorOverlayColor.rgb,
                        colorOverlayOpacity * 0.01, colorOverlayBlend);
    }
    if (gradientOverlayOn > 0.5) {
        vec2 q_luv = aurea_layer_uv(uv) - 0.5;
        float q_sc = max(gradientOverlayScale * 0.01, 0.05);
        int q_gs2 = int(floor(gradientStyle + 0.5));
        float q_t;
        if (q_gs2 == 1) q_t = length(q_luv) * 2.0 / q_sc;
        else if (q_gs2 == 2)
            q_t = fract(atan(q_luv.y, q_luv.x) / 6.2831853
                        + gradientOverlayAngle / 6.2831853);
        else if (q_gs2 == 3)
            q_t = abs(dot(q_luv, fx_dir(gradientOverlayAngle))) * 2.0 / q_sc;
        else if (q_gs2 == 4)
            q_t = (abs(q_luv.x) + abs(q_luv.y)) / q_sc;
        else q_t = dot(q_luv, fx_dir(gradientOverlayAngle)) / q_sc + 0.5;
        if (gradientReverse > 0.5) q_t = 1.0 - q_t;
        if (gradientDither > 0.01)
            q_t += (fx_hash(fx_px(uv) + float(seed)) - 0.5)
                 * gradientDither * 0.0012;
        q_fill = dr_mix(q_fill,
                        gradientOverlayColors(clamp(q_t, 0.0, 1.0)).rgb,
                        gradientOverlayOpacity * 0.01, gradientBlend);
    }
    if (patternOverlayOn > 0.5) {
        vec2 q_p = fx_rot(fx_px(uv), -patternAngle) / max(patternScale, 1.0);
        int q_pt = int(floor(patternType + 0.5));
        float q_pat;
        if (q_pt == 0) q_pat = smoothstep(0.32, 0.26, length(fract(q_p) - 0.5));
        else if (q_pt == 1) q_pat = step(0.5, fract(q_p.x));
        else if (q_pt == 2) q_pat = step(0.5, fract(q_p.x + q_p.y));
        else if (q_pt == 3) q_pat = mod(floor(q_p.x) + floor(q_p.y), 2.0);
        else if (q_pt == 4) {
            vec2 q_g = min(fract(q_p), 1.0 - fract(q_p));
            q_pat = 1.0 - smoothstep(0.03, 0.09, min(q_g.x, q_g.y));
        } else q_pat = fx_noise(q_p * 2.0 + float(seed) * 0.23);
        q_fill = dr_mix(q_fill, patternColor.rgb,
                        clamp(q_pat, 0.0, 1.0) * patternOpacity * 0.01,
                        patternBlend);
    }
    // Satin: two offset blurred-alpha fields multiplied (classic recipe).
    if (satinOn > 0.5) {
        vec2 q_off = fx_uv(fx_dir(satinAngle) * satinDistance);
        float q_s1 = textureLod(fxa, uv - q_off, 0.0).r;
        float q_s2 = textureLod(fxa, uv + q_off, 0.0).r;
        float q_sat = clamp((1.0 - q_s1) * (1.0 - q_s2) * 2.6, 0.0, 1.0);
        if (satinInvert > 0.5) q_sat = 1.0 - q_sat;
        q_sat *= smoothstep(0.0, max(satinSize, 1.0) * 0.02, q_f.r);
        q_sat = dr_contour(q_sat, satinContour);
        q_fill = dr_mix(q_fill, satinColor.rgb,
                        q_sat * satinOpacity * 0.01, satinBlend);
    }
    // Inner shadow / inner glow: inverted blurred alpha inside the shape.
    if (innerShadowOn > 0.5) {
        float q_ang2 = useGlobalLight > 0.5 ? globalLightAngle
                                            : innerShadowAngle;
        vec2 q_off = fx_uv(fx_dir(q_ang2) * innerShadowDistance);
        float q_in = clamp(1.0 - textureLod(fxa, uv - q_off, 0.0).r * 1.15,
                           0.0, 1.0);
        q_in = pow(q_in, clamp(14.0 / max(innerShadowSize, 1.0), 0.35, 3.0)
                         * mix(1.0, 0.35, innerShadowChoke * 0.01));
        q_fill = dr_mix(q_fill, innerShadowColor.rgb,
                        q_in * innerShadowOpacity * 0.01, innerShadowBlend);
    }
    if (innerGlowOn > 0.5) {
        float q_in = innerGlowSource > 0.5
            ? clamp(q_f.r * 1.2 - 0.15, 0.0, 1.0)
            : clamp(1.0 - q_f.r * 1.2, 0.0, 1.0);
        q_in = pow(q_in, clamp(16.0 / max(innerGlowSize, 1.0), 0.35, 3.0)
                         * mix(1.0, 0.35, innerGlowChoke * 0.01));
        q_fill = dr_mix(q_fill, innerGlowColor.rgb,
                        q_in * innerGlowOpacity * 0.01, innerGlowBlend);
    }
    // Bevel & emboss: normal from height (blurred alpha) gradient.
    if (bevelOn > 0.5) {
        vec2 q_e = fx_uv(vec2(max(bevelSoften, 1.0)));
        float q_hx = textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).r
                   - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).r;
        float q_hy = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).r
                   - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).r;
        float q_depth = bevelDepth * 0.01;
        int q_bt = int(floor(bevelTechnique + 0.5));
        if (q_bt == 1) q_depth *= 1.9;
        else if (q_bt == 2) q_depth *= 0.65;
        vec3 q_n = normalize(vec3(-q_hx * q_depth * 6.0,
                                  q_hy * q_depth * 6.0, 1.0));
        float q_alt = radians(clamp(bevelAltitude, 1.0, 89.0));
        float q_bang = useGlobalLight > 0.5 ? globalLightAngle : bevelAngle;
        vec3 q_light = normalize(vec3(fx_dir(q_bang) * cos(q_alt),
                                      sin(q_alt)));
        float q_diff = dot(q_n, q_light);
        float q_hi = clamp(q_diff - sin(q_alt), 0.0, 1.0) * 2.2;
        float q_lo = clamp(sin(q_alt) - q_diff, 0.0, 1.0) * 2.2;
        int q_bs = int(floor(bevelStyle + 0.5));
        if (q_bs == 3 || bevelDirection > 0.5) {
            float q_tmp = q_hi; q_hi = q_lo; q_lo = q_tmp;
        }
        q_hi = dr_contour(clamp(q_hi, 0.0, 1.0), bevelGlossContour);
        q_lo = dr_contour(clamp(q_lo, 0.0, 1.0), bevelGlossContour);
        q_fill = dr_mix(q_fill, bevelHighlight.rgb,
                        q_hi * bevelHighlightOpacity * 0.01,
                        bevelHighlightBlend);
        q_fill = dr_mix(q_fill, bevelShadow.rgb,
                        q_lo * bevelShadowOpacity * 0.01, bevelShadowBlend);
        if (q_bs == 1 || q_bs == 2) {
            // Outer bevel/emboss also shades just outside the silhouette.
            float q_out_band = clamp(q_f.r * 1.6 - q_a, 0.0, 1.0);
            q_canvas = fx_straight(fx_composite(
                fx_out(vec4(bevelHighlight.rgb,
                            q_out_band * q_hi * bevelHighlightOpacity * 0.006)),
                fx_out(q_canvas), 0.0));
        }
    }
    // Stroke inside.
    if (strokeOn > 0.5 && ((strokePosition > 0.5 && strokePosition < 1.5)
                           || strokeOverprint > 0.5)) {
        float q_in = clamp(1.0 - smoothstep(0.35, 0.75, q_f.g), 0.0, 1.0) * q_a;
        if (strokeOverprint > 0.5) q_in = max(q_in, q_a * 0.35);
        q_fill = mix(q_fill, q_stroke_col, q_in * strokeOpacity * 0.01);
    }
    vec4 q_layer = vec4(max(q_fill, vec3(0.0)), q_a * fillOpacity * 0.01);
    vec4 q_result = fx_straight(fx_composite(fx_out(q_layer), fx_out(q_canvas), 0.0));
    q_result.rgb = dr_mix(q_orig.rgb, q_result.rgb,
                          clamp(q_result.a, 0.0, 1.0), layerBlendMode);
    q_result.a *= layerOpacity * 0.01;
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", {"inputs": {"fxa": "fxa"}}),
    ],
    420,
    common=False,
    gates={
        "dropShadowOn": ["dropShadowBlend", "dropShadowColor",
                         "dropShadowOpacity", "dropShadowAngle",
                         "dropShadowDistance", "dropShadowSize",
                         "dropShadowSpread", "dropShadowContour",
                         "dropShadowNoise"],
        "innerShadowOn": ["innerShadowBlend", "innerShadowColor",
                          "innerShadowOpacity", "innerShadowAngle",
                          "innerShadowDistance", "innerShadowSize",
                          "innerShadowChoke"],
        "outerGlowOn": ["outerGlowBlend", "outerGlowColor",
                        "outerGlowOpacity", "outerGlowSize",
                        "outerGlowSpread", "outerGlowTechnique",
                        "outerGlowRange", "outerGlowJitter",
                        "outerGlowContour"],
        "innerGlowOn": ["innerGlowBlend", "innerGlowColor",
                        "innerGlowOpacity", "innerGlowSize",
                        "innerGlowChoke", "innerGlowSource",
                        "innerGlowRange"],
        "bevelOn": ["bevelStyle", "bevelTechnique", "bevelDirection",
                    "bevelGlossContour", "bevelHighlightBlend",
                    "bevelShadowBlend", "bevelDepth", "bevelSize",
                    "bevelSoften", "bevelAngle", "bevelAltitude",
                    "bevelHighlight", "bevelHighlightOpacity",
                    "bevelShadow", "bevelShadowOpacity"],
        "satinOn": ["satinBlend", "satinContour", "satinColor",
                    "satinOpacity", "satinAngle", "satinDistance",
                    "satinSize", "satinInvert"],
        "colorOverlayOn": ["colorOverlayBlend", "colorOverlayColor",
                           "colorOverlayOpacity"],
        "gradientOverlayOn": ["gradientBlend", "gradientStyle",
                              "gradientReverse", "gradientDither",
                              "gradientOverlayColors",
                              "gradientOverlayOpacity",
                              "gradientOverlayAngle", "gradientOverlayScale"],
        "patternOverlayOn": ["patternBlend", "patternType",
                             "patternColor", "patternOpacity",
                             "patternScale", "patternAngle"],
        "strokeOn": ["strokeFillType", "strokeGradient", "strokeOverprint",
                     "strokeColor", "strokeOpacity", "strokeSize",
                     "strokePosition"],
    },
)


# ---------------------------------------------------------------- Fractal Noise Browser
# Original panel browses 250+ curated Fractal/Turbulent Noise presets.
# Here: the generator itself with AE's exact control names/order first
# (Fractal Type ... Evolution), browser category/preset controls after,
# colourise + blend last before generic finish.
shader_plugin(
    "fractal-noise-browser", "Fractal Noise Browser", "synthetick",
    "synthetick", "Fractal Noise Browser",
    "Fractal and turbulent noise generator with the classic control set "
    "(fractal type, noise type, contrast, overflow, transform, complexity, "
    "sub settings, evolution) plus a preset-browser category picker and "
    "colourise gradient.",
    [
        E("fractalType", "Fractal Type",
          ["Basic", "Turbulent Smooth", "Turbulent Basic", "Turbulent Sharp",
           "Dynamic", "Dynamic Progressive", "Dynamic Twist", "Max",
           "Smeary", "Swirly", "Rocky", "Cloudy", "Terrain", "Subscale",
           "Strings"], 1),
        E("noiseType", "Noise Type",
          ["Block", "Linear", "Soft Linear", "Spline"], 3),
        B("invertNoise", "Invert", False),
        F("contrast", "Contrast", 100, 0, 1000),
        F("brightness", "Brightness", 0, -100, 100),
        E("overflow", "Overflow",
          ["Clip", "Soft Clamp", "Wrap Back", "Allow HDR Results"], 0),
        A("rotation", "Rotation", 0),
        B("uniformScaling", "Uniform Scaling", True),
        F("scale", "Scale", 100, 1, 1000),
        F("scaleWidth", "Scale Width", 100, 1, 1000),
        F("scaleHeight", "Scale Height", 100, 1, 1000),
        P("offsetTurbulence", "Offset Turbulence", [0.5, 0.5]),
        B("perspectiveOffset", "Perspective Offset", False),
        F("complexity", "Complexity", 6, 1, 20),
        F("subInfluence", "Sub Influence", 70, 0, 100),
        F("subScaling", "Sub Scaling", 60, 1, 100),
        A("subRotation", "Sub Rotation", 0),
        P("subOffset", "Sub Offset", [0.5, 0.5]),
        B("centerSubscale", "Center Subscale", False),
        F("evolution", "Evolution", 0, -100, 100),
        B("cycleEvolution", "Cycle Evolution", False),
        F("cyclePeriod", "Cycle (in Revolutions)", 1, 1, 32,
          "cycleEvolution"),
        I("randomSeed", "Random Seed", 0, 0, 999),
        F("opacity", "Opacity", 100, 0, 100),
        E("blendMode", "Blending Mode", AE_BLEND, 0),
        B("animateEvolution", "Animate Evolution", False),
        F("evolutionSpeed", "Evolution Speed", 0.35, -4, 4,
          "animateEvolution"),
        E("browserCategory", "Preset Category",
          ["Atmospheric", "Fluid", "Glitch", "Granular", "Grunge", "Organic",
           "Stylistic", "Terrain", "Patterns"], 0),
        F("categoryAmount", "Category Character (%)", 55, 0, 100),
        F("domainWarp", "Domain Warp (%)", 30, 0, 200),
        F("warpScale", "Warp Scale", 100, 10, 400),
        GR("colorizeGradient", "Colourise Gradient",
           ["#000000", "#FFFFFF"]),
        F("colorizeAmount", "Colourise (%)", 0, 0, 100),
        F("blendAmount", "Blend With Layer (%)", 100, 0, 100),
        F("displaceAmount", "Displace Layer (px)", 0, 0, 200),
        F("alphaFromNoise", "Alpha From Noise (%)", 0, 0, 100),
        F("warpIterations", "Warp Iterations", 1, 1, 3),
        F("detailBoost", "Detail Boost (%)", 0, 0, 100),
        B("tileable", "Tileable", False),
        F("amount", "Amount (%)", 100, 0, 100),
    ],
    [
        ("default", "Default", None),
        ("clouds", "Clouds", {"browserCategory": 0, "contrast": 130,
                              "scale": 65, "complexity": 7}),
        ("smoke", "Smoke", {"browserCategory": 1, "domainWarp": 90,
                            "fractalType": 1, "contrast": 160}),
        ("fire", "Fire", {"browserCategory": 1, "domainWarp": 70,
                          "colorizeAmount": 100, "contrast": 220,
                          "animateEvolution": True}),
        ("marble", "Marble", {"fractalType": 14, "browserCategory": 6,
                              "contrast": 260, "domainWarp": 45}),
        ("terrain", "Terrain", {"browserCategory": 7, "fractalType": 12,
                                "contrast": 180, "colorizeAmount": 65}),
        ("grunge", "Grunge", {"browserCategory": 4, "fractalType": 3,
                              "contrast": 320, "complexity": 9}),
        ("glitch-blocks", "Glitch Blocks", {"browserCategory": 2,
                                            "noiseType": 0, "contrast": 420,
                                            "scaleWidth": 220, "scaleHeight": 40,
                                            "uniformScaling": False}),
        ("organic-cells", "Organic Cells", {"browserCategory": 5,
                                            "fractalType": 4, "contrast": 240}),
        ("fluid-ink", "Fluid Ink", {"browserCategory": 1, "domainWarp": 150,
                                    "warpScale": 60, "contrast": 200}),
        ("granular-sand", "Granular Sand", {"browserCategory": 3,
                                            "scale": 320, "complexity": 4,
                                            "contrast": 150}),
        ("turbulent-classic", "Turbulent Classic",
         {"fractalType": 2, "contrast": 100, "brightness": 0,
          "categoryAmount": 0, "domainWarp": 0}),
        ("rocky-cliff", "Rocky Cliff", {"fractalType": 10, "contrast": 300,
                                        "complexity": 8}),
        ("smeary-paint", "Smeary Paint",
         {"fractalType": 8, "contrast": 190, "domainWarp": 65}),
        ("subscale-depth", "Subscale Depth",
         {"fractalType": 13, "centerSubscale": True, "complexity": 9}),
        ("strings-web", "Strings Web", {"fractalType": 14, "contrast": 380,
                                        "invertNoise": True}),
    ],
    [
        (r"""
float fn_value_noise(vec2 q_p, float q_seed) {
    vec2 q_i = floor(q_p);
    vec2 q_f = fract(q_p);
    int q_nt = int(floor(noiseType + 0.5));
    if (q_nt == 0) return fx_hash(q_i + q_seed);
    vec2 q_u;
    if (q_nt == 1) q_u = q_f;
    else if (q_nt == 2) q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    else q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = fx_hash(q_i + q_seed);
    float q_b = fx_hash(q_i + vec2(1.0, 0.0) + q_seed);
    float q_c = fx_hash(q_i + vec2(0.0, 1.0) + q_seed);
    float q_d = fx_hash(q_i + vec2(1.0, 1.0) + q_seed);
    return mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y);
}
float fn_fold(float q_n, int q_type) {
    float q_v = q_n * 2.0 - 1.0;
    if (q_type == 0) return q_n;                                  // Basic
    if (q_type == 1) return 1.0 - abs(q_v);                       // Turbulent Smooth
    if (q_type == 2) return abs(q_v);                             // Turbulent Basic
    if (q_type == 3) return pow(abs(q_v), 0.55);                  // Turbulent Sharp
    if (q_type == 4) return 1.0 - pow(abs(q_v), 1.6);             // Dynamic
    if (q_type == 5) return q_n * q_n * (3.0 - 2.0 * q_n);       // Dyn Progressive
    if (q_type == 6) return 0.5 + 0.5 * sin(q_v * 4.4);           // Dynamic Twist
    if (q_type == 7) return max(q_n, 1.0 - q_n);                  // Max
    if (q_type == 8) return pow(1.0 - abs(q_v), 1.15) * 0.85
                           + q_n * 0.15;                          // Smeary
    if (q_type == 9) return 0.5 + 0.5 * sin(q_n * 12.566);        // Swirly
    if (q_type == 10) return pow(1.0 - abs(q_v), 2.2);            // Rocky
    if (q_type == 11) return pow(q_n, 1.35);                      // Cloudy
    if (q_type == 12) return floor(q_n * 7.0) / 7.0
                           + fract(q_n * 7.0) * 0.18;             // Terrain
    if (q_type == 13) return q_n * q_n * (3.0 - 2.0 * q_n) * 0.7
                           + pow(1.0 - abs(q_v), 3.0) * 0.3;      // Subscale
    return pow(1.0 - abs(q_v), 7.0);                              // Strings
}
float fn_fbm(vec2 q_p, float q_seed, float q_evo) {
    int q_type = int(floor(fractalType + 0.5));
    float q_amp = 1.0;
    float q_sum = 0.0;
    float q_norm = 0.0;
    vec2 q_q = q_p;
    float q_gain = clamp(subInfluence * 0.01, 0.05, 1.0);
    float q_lac = 100.0 / max(subScaling, 1.0);
    for (int q_i = 0; q_i < 20; ++q_i) {
        float q_w = clamp(complexity - float(q_i), 0.0, 1.0);
        if (q_w <= 0.001) break;
        // Evolution: drift each octave through seed space on a circle when
        // cycling, so the loop closes exactly.
        vec2 q_drift = cycleEvolution > 0.5
            ? vec2(cos(q_evo), sin(q_evo)) * cyclePeriod * 0.37
            : vec2(q_evo * 0.61, q_evo * 0.43);
        float q_n = fn_value_noise(q_q + q_drift * (0.6 + float(q_i) * 0.22),
                                   q_seed + float(q_i) * 17.31);
        q_sum += fn_fold(q_n, q_type) * q_amp * q_w;
        q_norm += q_amp * q_w;
        q_q = fx_rot(q_q * q_lac, subRotation)
            + (centerSubscale > 0.5 ? vec2(0.0) : (subOffset - 0.5) * 8.0);
        q_amp *= q_gain;
    }
    return q_norm > 0.001 ? q_sum / q_norm : 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_luv = aurea_layer_uv(uv);
    vec2 q_aspect = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    vec2 q_p = (q_luv - offsetTurbulence) * q_aspect;
    q_p = fx_rot(q_p, -rotation);
    vec2 q_scale = uniformScaling > 0.5
        ? vec2(scale) : vec2(scaleWidth, scaleHeight);
    q_p *= q_scale * 0.045;
    if (perspectiveOffset > 0.5)
        q_p.x += q_p.y * (100.0 - subScaling) * 0.004;
    float q_evo = evolution + (animateEvolution > 0.5
        ? aurea.time.x * evolutionSpeed : 0.0);
    float q_seed = float(randomSeed) * 0.731;
    // Category character: warp / fold tweaks per browser category.
    int q_cat = int(floor(browserCategory + 0.5));
    float q_cat_w = categoryAmount * 0.01;
    float q_warp = domainWarp * 0.01;
    if (q_cat == 1) q_warp += q_cat_w * 1.1;            // Fluid
    if (q_cat == 0) q_warp += q_cat_w * 0.25;           // Atmospheric
    if (q_warp > 0.01) {
        for (int q_wi = 0; q_wi < 3; ++q_wi) {
            if (float(q_wi) >= warpIterations) break;
            vec2 q_w = vec2(
                fn_fbm(q_p * warpScale * 0.01 + vec2(5.2, 1.3), q_seed + 91.0, q_evo),
                fn_fbm(q_p * warpScale * 0.01 + vec2(1.7, 9.2), q_seed + 47.0, q_evo));
            q_p += (q_w - 0.5) * q_warp * 2.4;
        }
    }
    if (tileable > 0.5) q_p = mod(q_p, 8.0);
    float q_n = fn_fbm(q_p, q_seed, q_evo);
    if (q_cat == 2) {                                    // Glitch: quantise rows
        float q_row = floor(q_luv.y * 42.0);
        q_n = mix(q_n, fx_hash(vec2(q_row, floor(q_evo * 3.0)) + q_seed),
                  q_cat_w * step(0.72, fx_hash(vec2(q_row, 3.0) + q_seed)));
    } else if (q_cat == 3) {                             // Granular
        q_n = mix(q_n, fx_hash(floor(fx_px(uv) / 2.0) + q_seed), q_cat_w * 0.55);
    } else if (q_cat == 5) {                             // Organic cells
        q_n = mix(q_n, pow(q_n, 2.6) * 1.7, q_cat_w);
    } else if (q_cat == 7) {                             // Terrain terraces
        q_n = mix(q_n, floor(q_n * 9.0) / 9.0 + fract(q_n * 9.0) * 0.12, q_cat_w);
    } else if (q_cat == 8) {                             // Patterns
        q_n = mix(q_n, 0.5 + 0.5 * sin((q_p.x + q_n * 6.0) * 3.14159), q_cat_w);
    }
    if (detailBoost > 0.01) {
        float q_hi = fn_fbm(q_p * 2.7, q_seed + 23.0, q_evo);
        q_n = clamp(q_n + (q_hi - 0.5) * detailBoost * 0.006, 0.0, 1.0);
    }
    if (invertNoise > 0.5) q_n = 1.0 - q_n;
    q_n = (q_n - 0.5) * (contrast * 0.01) + 0.5 + brightness * 0.01;
    int q_ov = int(floor(overflow + 0.5));
    if (q_ov == 0) q_n = clamp(q_n, 0.0, 1.0);
    else if (q_ov == 1) q_n = q_n / (1.0 + abs(q_n)) * 0.5 + 0.5;
    else if (q_ov == 2) q_n = 1.0 - abs(1.0 - mod(q_n, 2.0));
    // 3 = Allow HDR Results: values outside 0..1 are preserved.
    vec3 q_noise_col = vec3(q_n);
    if (colorizeAmount > 0.01) {
        q_noise_col = mix(q_noise_col,
                          colorizeGradient(clamp(q_n, 0.0, 1.0)).rgb,
                          colorizeAmount * 0.01);
    }
    // Optional displacement of the layer by the same field.
    vec4 q_base = q_orig;
    if (displaceAmount > 0.01) {
        float q_n2 = fn_fbm(q_p + vec2(13.7, 7.9), q_seed + 5.0, q_evo);
        vec2 q_off = (vec2(q_n, q_n2) - 0.5) * displaceAmount;
        q_base = fx_straight(fx_src(uv + fx_uv(q_off)));
    }
    int q_bm = int(floor(blendMode + 0.5));
    vec3 q_blended;
    float q_alpha_mode = 1.0;
    if (q_bm <= 1) q_blended = q_noise_col;                       // None/Normal
    else if (q_bm == 2) {                                        // Dissolve
        float q_h = fx_hash(floor(fx_px(uv)) + float(randomSeed) * 3.1);
        q_blended = q_h < opacity * 0.01 ? q_noise_col : q_base.rgb;
    } else if (q_bm == 3)                                        // Behind
        q_blended = mix(q_noise_col, q_base.rgb, q_base.a);
    else if (q_bm == 4) q_blended = fx_blend(q_base.rgb, q_noise_col, 2.0);
    else if (q_bm == 5) q_blended = fx_blend(q_base.rgb, q_noise_col, 3.0);
    else if (q_bm == 6) q_blended = fx_blend(q_base.rgb, q_noise_col, 4.0);
    else if (q_bm == 7) q_blended = fx_blend(q_base.rgb, q_noise_col, 5.0);
    else if (q_bm == 8) q_blended = fx_blend(q_base.rgb, q_noise_col, 6.0);
    else if (q_bm == 9)                                          // Linear Light
        q_blended = q_base.rgb + 2.0 * q_noise_col - 1.0;
    else if (q_bm == 10)                                         // Vivid Light
        q_blended = mix(1.0 - (1.0 - q_base.rgb)
                            / max(2.0 * q_noise_col, vec3(0.001)),
                        q_base.rgb / max(2.0 * (1.0 - q_noise_col),
                                         vec3(0.001)),
                        step(vec3(0.5), q_noise_col));
    else if (q_bm == 11)                                         // Pin Light
        q_blended = mix(min(q_base.rgb, 2.0 * q_noise_col),
                        max(q_base.rgb, 2.0 * q_noise_col - 1.0),
                        step(vec3(0.5), q_noise_col));
    else if (q_bm == 12)                                         // Hard Mix
        q_blended = step(vec3(1.0), q_base.rgb + q_noise_col);
    else if (q_bm == 13) q_blended = fx_blend(q_base.rgb, q_noise_col, 9.0);
    else if (q_bm == 14) q_blended = fx_blend(q_base.rgb, q_noise_col, 10.0);
    else if (q_bm >= 15 && q_bm <= 18) {                          // Hue/Sat/Color/Lum
        vec3 q_bh = fx_rgb2hsv(max(q_base.rgb, vec3(0.0)));
        vec3 q_nh = fx_rgb2hsv(max(q_noise_col, vec3(0.0)));
        if (q_bm == 15) q_bh.x = clamp(q_n, 0.0, 1.0);
        else if (q_bm == 16) q_bh.y = clamp(q_n, 0.0, 1.0);
        else if (q_bm == 17) { q_bh.x = q_nh.x; q_bh.y = q_nh.y; }
        else q_bh.z = clamp(q_n, 0.0, 1.0);
        q_blended = fx_hsv2rgb(q_bh);
    } else if (q_bm == 19) { q_blended = q_base.rgb; q_alpha_mode = clamp(q_n, 0.0, 1.0); }
    else if (q_bm == 20) { q_blended = q_base.rgb; q_alpha_mode = clamp(q_n, 0.0, 1.0); }
    else if (q_bm == 21) { q_blended = q_base.rgb; q_alpha_mode = 1.0 - clamp(q_n, 0.0, 1.0); }
    else if (q_bm == 22) { q_blended = q_base.rgb; q_alpha_mode = 1.0 - clamp(q_n, 0.0, 1.0); }
    else if (q_bm == 23) q_blended = q_base.rgb + q_noise_col * q_base.a;
    else if (q_bm == 24) { q_blended = q_noise_col; q_alpha_mode = 1.4; }
    else if (q_bm == 25)                                         // Classic Dodge
        q_blended = q_base.rgb / max(1.0 - q_noise_col, vec3(0.001));
    else if (q_bm == 26)                                         // Classic Burn
        q_blended = 1.0 - (1.0 - q_base.rgb) / max(q_noise_col, vec3(0.001));
    else if (q_bm == 27) q_blended = fx_blend(q_base.rgb, q_noise_col, 11.0);
    else if (q_bm == 28)                                         // Divide
        q_blended = q_base.rgb / max(q_noise_col, vec3(0.001));
    else q_blended = fx_blend(q_base.rgb, q_noise_col, 1.0);     // Add
    vec3 q_rgb = mix(q_base.rgb, q_blended,
                     clamp(blendAmount * 0.01, 0.0, 1.0));
    float q_alpha = mix(q_base.a, clamp(q_n, 0.0, 1.0), alphaFromNoise * 0.01)
                  * (opacity * 0.01) * q_alpha_mode;
    if (q_bm == 0) q_alpha = max(q_alpha, opacity * 0.01);
    if (blendAmount < 99.0) q_alpha = max(q_alpha, q_base.a * (1.0 - blendAmount * 0.01));
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0));
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", None),
    ],
    64,
)

# ---------------------------------------------------------------- NovelPro
# Original: one-click "Novel" look, panel EXP / GRAIN / FLICKER / LAUNCH.
# Shader implements the look; panel mirrors the original three sliders.
NOVEL_JS = r"""
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
function onOpen() {
  ui.setText("status", "Set EXP / GRAIN / FLICKER, select layers, press LAUNCH.");
}
var launchNovel = withUndo("NovelPro Launch", launchNovelInner);
function launchNovelInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) {
    ui.alert("Select at least one layer first.");
    return;
  }
  var exp = ui.get("exp");
  var grain = ui.get("grain");
  var flicker = ui.get("flicker");
  var preset = ui.get("preset");
  var presets = [
    { contrast: 112, halftoneAmount: 30, inkEdges: 32, saturation: 85 },
    { contrast: 150, halftoneAmount: 75, inkEdges: 80, saturation: 8 },
    { contrast: 112, halftoneAmount: 55, inkEdges: 30, saturation: 35 },
    { contrast: 145, halftoneAmount: 35, inkEdges: 40, saturation: 150 },
    { contrast: 135, halftoneAmount: 20, inkEdges: 25, saturation: 70 }
  ];
  var look = presets[preset] || presets[0];
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      var fx = layers[i].addEffect("plugin.community.jagnetics.novelpro");
      try { fx.property("exposure").setValue(exp); } catch (e1) {}
      try { fx.property("novelGrain").setValue(grain); } catch (e2) {}
      try { fx.property("flickerAmount").setValue(flicker); } catch (e3) {}
      try { fx.property("contrast").setValue(ui.get("contrast") + look.contrast - 128); } catch (e4) {}
      try { fx.property("halftoneAmount").setValue(ui.get("halftone")); } catch (e5) {}
      try { fx.property("inkEdges").setValue(ui.get("ink")); } catch (e6) {}
      try { fx.property("colorSeparation").setValue(ui.get("separation")); } catch (e7) {}
      try { fx.property("scanlineAmount").setValue(ui.get("scanlines")); } catch (e8) {}
      try { fx.property("duotoneAmount").setValue(ui.get("duotone")); } catch (e9) {}
      try { fx.property("paperTexture").setValue(ui.get("paper")); } catch (e10) {}
      try { fx.property("glitchAmount").setValue(ui.get("glitch")); } catch (e11) {}
      try { fx.property("bloomAmount").setValue(ui.get("bloom")); } catch (e12) {}
      try { fx.property("saturation").setValue(look.saturation); } catch (e13) {}
      try { fx.property("amount").setValue(ui.get("amount")); } catch (e14) {}
      done++;
    } catch (e) {}
  }
  ui.setText("status", "NovelPro applied to " + done + " layer(s), preset " + preset + ".");
  ui.toast("NovelPro launched on " + done + " layer(s)");
}
var launchAllNovel = withUndo("NovelPro Launch All", launchAllNovelInner);
function launchAllNovelInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.layers;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].selected = true; } catch (e) {}
  }
  launchNovelInner();
  ui.setText("status", "NovelPro launched on all layers in the comp.");
}
function novelInfo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var n = comp.selectedLayers ? comp.selectedLayers.length : 0;
  ui.setText("status", comp.name + ": " + n + " layer(s) selected. " +
             "EXP/GRAIN/FLICKER plus the look sliders are applied on LAUNCH; " +
             "duration and resolution follow the comp automatically.");
}
"""
shader_plugin(
    "novelpro", "NovelPro", "jagnetics", "Jagnetics",
    "NovelPro Stylize",
    "One-click modern Novel look for footage, type and logos: halftone "
    "print texture, ink edges, colour separation, grain, flicker, "
    "scanlines and high-contrast duotone, launched from the panel.",
    [
        F("exposure", "EXP (Exposure %)", 112, 0, 300),
        F("novelGrain", "GRAIN (%)", 42, 0, 100),
        F("flickerAmount", "FLICKER (%)", 26, 0, 100),
        F("contrast", "Contrast (%)", 128, 20, 300),
        F("blackPoint", "Black Point (%)", 6, 0, 60),
        F("whitePoint", "White Point (%)", 96, 40, 100),
        F("saturation", "Saturation (%)", 72, 0, 200),
        F("posterizeLevels", "Posterize Levels", 7, 2, 32),
        F("posterizeAmount", "Posterize (%)", 55, 0, 100),
        F("halftoneAmount", "Halftone (%)", 48, 0, 100),
        F("halftoneSize", "Halftone Dot Size (px)", 7, 2, 40),
        A("halftoneAngle", "Halftone Angle", 22),
        E("halftoneShape", "Halftone Shape",
          ["Round Dot", "Square", "Diamond", "Line"], 0),
        F("inkEdges", "Ink Edges (%)", 45, 0, 100),
        F("inkThreshold", "Ink Threshold (%)", 32, 0, 100),
        C("inkColor", "Ink Colour", "#101014"),
        F("colorSeparation", "Colour Separation (px)", 3.2, 0, 40),
        A("separationAngle", "Separation Angle", 0),
        F("novelGrainSize", "Grain Size (px)", 1.6, 0.5, 8),
        F("grainColor", "Coloured Grain (%)", 18, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 30),
        F("scanlineAmount", "Scanlines (%)", 16, 0, 100),
        F("scanlineSize", "Scanline Size (px)", 3, 1, 24),
        F("vignetteLook", "Vignette (%)", 34, 0, 100),
        F("duotoneAmount", "Duotone (%)", 22, 0, 100),
        C("duotoneShadow", "Duotone Shadow", "#141824"),
        C("duotoneHighlight", "Duotone Highlight", "#FFF3E0"),
        F("paperTexture", "Paper Texture (%)", 20, 0, 100),
        F("paperScale", "Paper Scale (px)", 26, 2, 200),
        F("glitchAmount", "Glitch Slices (%)", 10, 0, 100),
        F("glitchRate", "Glitch Rate (Hz)", 2.4, 0, 12),
        F("bloomAmount", "Bloom (%)", 14, 0, 100),
        F("sharpenAmount", "Sharpen (%)", 30, 0, 100),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("inkOpacity", "Ink Opacity (%)", 100, 0, 100),
        C("halftoneInkColor", "Halftone Ink Colour", "#1A1A22"),
        F("borderAmount", "Print Border (%)", 0, 0, 30),
        C("borderColor", "Border Colour", "#FFFFFF"),
        F("cmykHalftone", "CMYK Halftone (%)", 0, 0, 100),
        F("inkBleed", "Ink Bleed (%)", 18, 0, 100),
        E("flickerShape", "Flicker Shape",
          ["Random", "Sine", "Strobe", "Slow Drift"], 0),
        E("grainShape", "Grain Shape",
          ["Fine", "Coarse", "Horizontal Streak", "Vertical Streak"], 0),
        F("chromaBlur", "Colour Bleed Blur (px)", 0, 0, 24),
        F("printMisregister", "Print Misregister (px)", 0, 0, 30),
        A("misregisterAngle", "Misregister Angle", 35),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 999),
    ],
    [
        ("default", "Default", None),
        ("novel-classic", "Novel Classic", {"exposure": 100, "novelGrain": 28, "flickerAmount": 12, "contrast": 112, "halftoneAmount": 30, "inkEdges": 32}),
        ("manga-ink", "Manga Ink", {"halftoneAmount": 75, "inkEdges": 80,
                                    "saturation": 8, "posterizeLevels": 4,
                                    "duotoneAmount": 55}),
        ("newsprint", "Newsprint", {"halftoneSize": 5, "paperTexture": 55,
                                    "saturation": 35, "contrast": 112}),
        ("neon-novel", "Neon Novel", {"saturation": 150, "colorSeparation": 7,
                                      "bloomAmount": 45, "contrast": 145}),
        ("vhs-novel", "VHS Novel", {"scanlineAmount": 55, "flickerAmount": 55,
                                    "glitchAmount": 38, "novelGrain": 65}),
        ("soft-novel", "Soft Novel", {"contrast": 104, "halftoneAmount": 22,
                                      "novelGrain": 24, "posterizeAmount": 25}),
        ("hard-contrast", "Hard Contrast", {"contrast": 190, "blackPoint": 14,
                                            "posterizeLevels": 5,
                                            "posterizeAmount": 80}),
        ("duotone-print", "Duotone Print", {"duotoneAmount": 85,
                                            "saturation": 20,
                                            "halftoneAmount": 60}),
        ("glitch-novel", "Glitch Novel", {"glitchAmount": 70, "glitchRate": 5,
                                          "colorSeparation": 10,
                                          "flickerAmount": 45}),
        ("clean-type", "Clean Type", {"halftoneAmount": 12, "inkEdges": 25,
                                      "novelGrain": 15, "contrast": 118}),
        ("film-novel", "Film Novel", {"novelGrain": 58, "novelGrainSize": 2.4,
                                      "vignetteLook": 52, "temperature": 18}),
        ("cold-novel", "Cold Novel", {"temperature": -45,
                                      "duotoneShadow": "#0A1626",
                                      "saturation": 60}),
        ("cmyk-print", "CMYK Print", {"cmykHalftone": 85, "halftoneAmount": 10,
                                      "printMisregister": 3, "paperTexture": 40}),
        ("strobe-novel", "Strobe Novel", {"flickerShape": 2, "flickerAmount": 70,
                                          "flickerSpeed": 6}),
        ("warm-novel", "Warm Novel", {"temperature": 45,
                                      "duotoneHighlight": "#FFE3C2",
                                      "saturation": 88}),
    ],
    [
        (r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    // Glitch slices displace whole rows in bursts.
    vec2 q_uv = uv;
    if (glitchAmount > 0.01) {
        float q_row = floor(q_px.y / 14.0);
        float q_tick = floor(aurea.time.x * glitchRate);
        float q_h = fx_hash(vec2(q_row, q_tick) + float(seed) * 0.41);
        float q_burst = step(0.78, fx_hash(vec2(q_tick, 7.0) + float(seed)));
        q_uv.x += (q_h - 0.5) * glitchAmount * 0.0012 * q_burst
                * fx_uv(vec2(aurea.region.z)).x;
    }
    // Colour separation: sample R/B offset along the separation angle.
    vec2 q_sep = fx_uv(fx_dir(separationAngle) * colorSeparation);
    vec4 q_c = fx_straight(fx_src(q_uv));
    float q_r = fx_straight(fx_src(q_uv + q_sep)).r;
    float q_b = fx_straight(fx_src(q_uv - q_sep)).b;
    vec3 q_rgb = vec3(q_r, q_c.g, q_b);
    // Exposure, flicker, levels, contrast.
    int q_fs = int(floor(flickerShape + 0.5));
    float q_fv = fx_hash(vec2(floor(aurea.time.x * flickerSpeed),
                              float(seed))) - 0.5;
    if (q_fs == 1) q_fv = 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853);
    else if (q_fs == 2) q_fv = step(0.5, fract(aurea.time.x * flickerSpeed)) - 0.5;
    else if (q_fs == 3) q_fv = 0.5 * sin(aurea.time.x * flickerSpeed * 0.9
                                          + fx_noise(q_px * 0.01) * 4.0);
    float q_flick = 1.0 + q_fv * flickerAmount * 0.006;
    q_rgb *= (exposure * 0.01) * q_flick;
    q_rgb *= vec3(1.0 + temperature * 0.0016, 1.0,
                  1.0 - temperature * 0.0016);
    float q_lo = blackPoint * 0.01;
    float q_hi = max(whitePoint * 0.01, q_lo + 0.01);
    q_rgb = clamp((q_rgb - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_rgb = clamp((q_rgb - 0.5) * (contrast * 0.01) + 0.5, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
    q_rgb = fx_hsv2rgb(q_hsv);
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, saturation * 0.01);
    // Posterize.
    if (posterizeAmount > 0.01) {
        float q_levels = max(posterizeLevels, 2.0);
        vec3 q_post = floor(clamp(q_rgb, 0.0, 1.0) * (q_levels - 1.0) + 0.5)
                    / (q_levels - 1.0);
        q_rgb = mix(q_rgb, q_post, posterizeAmount * 0.01);
    }
    // Halftone: dot size follows darkness in a rotated grid.
    if (halftoneAmount > 0.01) {
        vec2 q_grid = fx_rot(q_px, -halftoneAngle) / max(halftoneSize, 1.0);
        vec2 q_cell = fract(q_grid) - 0.5;
        int q_shape = int(floor(halftoneShape + 0.5));
        float q_d;
        if (q_shape == 0) q_d = length(q_cell) * 2.0;
        else if (q_shape == 1) q_d = max(abs(q_cell.x), abs(q_cell.y)) * 2.0;
        else if (q_shape == 2) q_d = (abs(q_cell.x) + abs(q_cell.y)) * 1.414;
        else q_d = abs(q_cell.y) * 2.0;
        float q_dark = 1.0 - fx_luma(q_rgb);
        float q_dot = smoothstep(q_dark + 0.12, q_dark - 0.12, q_d);
        vec3 q_print = mix(vec3(1.0), halftoneInkColor.rgb, q_dot);
        q_rgb = mix(q_rgb, q_print, halftoneAmount * 0.01 * q_c.a);
    }
    if (cmykHalftone > 0.01) {
        vec3 q_cmy = vec3(1.0) - clamp(q_rgb, 0.0, 1.0);
        vec3 q_screen = vec3(0.0);
        for (int q_i = 0; q_i < 3; ++q_i) {
            float q_ang = halftoneAngle + float(q_i) * 0.5235988;
            vec2 q_g = fx_rot(q_px, -q_ang) / max(halftoneSize, 1.0);
            float q_d = length(fract(q_g) - 0.5) * 2.0;
            float q_amt = q_i == 0 ? q_cmy.x : (q_i == 1 ? q_cmy.y : q_cmy.z);
            q_screen[q_i] = smoothstep(q_amt + 0.12, q_amt - 0.12, q_d);
        }
        vec3 q_print2 = vec3(1.0) - q_screen;
        q_rgb = mix(q_rgb, q_print2, cmykHalftone * 0.01 * q_c.a);
    }
    if (printMisregister > 0.01 || chromaBlur > 0.01) {
        vec2 q_mo = fx_uv(fx_dir(misregisterAngle) * printMisregister);
        vec4 q_mis = chromaBlur > 0.01
            ? fx_straight(fx_blur_src(q_uv + q_mo, max(chromaBlur, 0.5), 16))
            : fx_straight(fx_src(q_uv + q_mo));
        q_rgb = mix(q_rgb, vec3(q_mis.r, q_rgb.g, q_mis.b), 0.65);
    }
    // Ink edges from luma gradient.
    if (inkEdges > 0.01) {
        vec2 q_e = fx_uv(vec2(1.5));
        float q_lx = fx_luma(fx_straight(fx_src(q_uv + vec2(q_e.x, 0.0))).rgb)
                   - fx_luma(fx_straight(fx_src(q_uv - vec2(q_e.x, 0.0))).rgb);
        float q_ly = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_e.y))).rgb)
                   - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_e.y))).rgb);
        float q_edge = smoothstep(inkThreshold * 0.004,
                                  inkThreshold * 0.004 + 0.22,
                                  length(vec2(q_lx, q_ly)));
        float q_bleed = inkBleed * 0.01
            * fx_noise(q_px * 0.08 + float(seed) * 0.29);
        q_rgb = mix(q_rgb, inkColor.rgb,
                    clamp(q_edge * (1.0 + q_bleed), 0.0, 1.0)
                    * inkEdges * 0.01 * inkOpacity * 0.01);
    }
    // Duotone, paper, scanlines, bloom-ish lift, sharpen, grain, vignette.
    if (duotoneAmount > 0.01) {
        vec3 q_duo = mix(duotoneShadow.rgb, duotoneHighlight.rgb,
                         clamp(fx_luma(q_rgb), 0.0, 1.0));
        q_rgb = mix(q_rgb, q_duo, duotoneAmount * 0.01);
    }
    if (paperTexture > 0.01) {
        float q_paper = fx_fbm(q_px / max(paperScale, 1.0) + float(seed) * 0.13, 4);
        q_rgb *= mix(1.0, 0.72 + q_paper * 0.55, paperTexture * 0.01);
    }
    if (scanlineAmount > 0.01) {
        float q_scan = 0.5 + 0.5 * sin(q_px.y * 6.2831853 / max(scanlineSize, 1.0));
        q_rgb *= 1.0 - q_scan * scanlineAmount * 0.004;
    }
    if (bloomAmount > 0.01) {
        vec4 q_blur = fx_blur_src(q_uv, 18.0, 24);
        q_rgb += max(q_blur.rgb - 0.55, vec3(0.0)) * bloomAmount * 0.012;
    }
    if (sharpenAmount > 0.01) {
        vec4 q_blur2 = fx_blur_src(q_uv, 2.0, 12);
        q_rgb += (q_rgb - fx_straight(q_blur2).rgb) * sharpenAmount * 0.008;
    }
    if (novelGrain > 0.01) {
        vec2 q_gpx = q_px;
        int q_gs = int(floor(grainShape + 0.5));
        if (q_gs == 1) q_gpx *= 0.4;
        else if (q_gs == 2) q_gpx.y *= 0.12;
        else if (q_gs == 3) q_gpx.x *= 0.12;
        vec2 q_cell = floor(q_gpx / max(novelGrainSize, 0.5));
        float q_frame = floor(aurea.time.x * max(aurea.time.z, 1.0));
        vec3 q_g = vec3(fx_hash(q_cell + q_frame * 0.37 + float(seed)),
                        fx_hash(q_cell + q_frame * 0.37 + 19.1 + float(seed)),
                        fx_hash(q_cell + q_frame * 0.37 + 43.7 + float(seed)));
        q_g = mix(vec3(q_g.r), q_g, grainColor * 0.01);
        q_rgb += (q_g - 0.5) * novelGrain * 0.0045;
    }
    vec2 q_cuv = aurea_layer_uv(uv) - 0.5;
    q_rgb *= 1.0 - smoothstep(0.35, 0.95, length(q_cuv) * 1.35)
                 * vignetteLook * 0.01;
    if (borderAmount > 0.01) {
        vec2 q_bl = aurea_layer_uv(uv);
        float q_bd = min(min(q_bl.x, 1.0 - q_bl.x), min(q_bl.y, 1.0 - q_bl.y));
        q_rgb = mix(borderColor.rgb, q_rgb,
                    smoothstep(borderAmount * 0.01, borderAmount * 0.01 + 0.004, q_bd));
    }
    vec4 q_result = vec4(max(q_rgb, vec3(0.0)), q_c.a);
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", None),
    ],
    80,
    ui=[
        lab("status", "NovelPro"),
        sld("exp", "EXP", 112, 0, 300),
        sld("grain", "GRAIN", 42, 0, 100),
        sld("flicker", "FLICKER", 26, 0, 100),
        choice("preset", "Preset", ["Novel Classic", "Manga Ink", "Newsprint",
                                    "Neon Novel", "VHS Novel"], 0),
        sld("contrast", "Contrast", 128, 20, 300),
        sld("halftone", "Halftone", 48, 0, 100),
        sld("ink", "Ink Edges", 45, 0, 100),
        sld("separation", "Colour Separation (px)", 3.2, 0, 40),
        sld("scanlines", "Scanlines", 16, 0, 100),
        sld("duotone", "Duotone", 22, 0, 100),
        sld("paper", "Paper Texture", 20, 0, 100),
        sld("glitch", "Glitch Slices", 10, 0, 100),
        sld("bloom", "Bloom", 14, 0, 100),
        sld("amount", "Amount", 100, 0, 100),
        btn("launch", "LAUNCH", "launchNovel"),
        btn("launchAll", "LAUNCH ON ALL LAYERS", "launchAllNovel"),
        btn("info", "Comp / Selection Info", "novelInfo"),
    ],
    script=NOVEL_JS,
)


# ---------------------------------------------------------------- Ray Dynamic Color (panel)
RAY_JS = r"""
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
var palette = ["#FF5533", "#FFB020", "#FFE93B", "#3BD16F", "#1FA8C9", "#2B5CFF",
               "#7A3BFF", "#FF3BA7", "#FFFFFF", "#B8BDC7", "#4A4F5A", "#14161C"];
function status(msg) { ui.setText("status", msg); }
function refreshList() {
  var items = [];
  for (var i = 0; i < palette.length; i++) items.push((i + 1) + "  " + palette[i]);
  ui.setItems("paletteList", items);
  for (var j = 0; j < 12; j++) ui.set("swatch" + j, palette[j]);
}
function onOpen() {
  var saved = storage.get("palette");
  if (saved) {
    var parts = saved.split(",");
    if (parts.length === 12) palette = parts;
  }
  refreshList();
  status("Pick a swatch, select layers, Apply. Extract pulls colours from the scene.");
}
function savePalette() {
  storage.set("palette", palette.join(","));
  status("Palette saved.");
}
function loadPalette() {
  var saved = storage.get("palette");
  if (!saved) { status("No saved palette yet."); return; }
  var parts = saved.split(",");
  if (parts.length === 12) { palette = parts; refreshList(); status("Palette loaded."); }
}
function swatchChanged() {
  for (var j = 0; j < 12; j++) palette[j] = ui.get("swatch" + j);
  refreshList();
}
var applySwatch = withUndo("Ray Dynamic Color Apply", applySwatchInner);
function applySwatchInner() {
  swatchChanged();
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to colour."); return; }
  var idx = Math.floor(ui.get("activeSwatch")) - 1;
  if (idx < 0) idx = 0;
  if (idx > 11) idx = 11;
  var hex = palette[idx];
  var link = ui.get("linkMode") === 1;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      if (applyToTarget(layers[i], hex) > 0) done++;
      if (link) {
        try {
          var prop = layers[i].property("fillColor");
          if (prop) prop.expression = "thisComp.layer(\"" + layers[i].name + "\").fillColor";
        } catch (e2) {}
      }
    } catch (e) {}
  }
  status("Applied " + hex + " to " + done + " layer(s)" + (link ? " (linked)" : "") + ".");
}
function extractColours() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if ((!layers || layers.length === 0) && !ui.get("extractSelectedOnly")) {
    layers = comp.layers;
  }
  if (!layers || layers.length === 0) {
    status("Select layers to extract colours from.");
    return;
  }
  var found = [];
  for (var i = 0; i < layers.length && found.length < 12; i++) {
    try {
      var hex = layers[i].fillColor;
      if (hex && found.indexOf(hex) < 0) found.push(hex);
    } catch (e) {}
  }
  if (found.length === 0) { status("No layer colours found to extract."); return; }
  for (var j = 0; j < found.length; j++) palette[j] = found[j];
  refreshList();
  status("Extracted " + found.length + " colour(s) from the scene.");
}
function hexToHsv(hex) {
  var r = parseInt(hex.substring(1, 3), 16) / 255;
  var g = parseInt(hex.substring(3, 5), 16) / 255;
  var b = parseInt(hex.substring(5, 7), 16) / 255;
  var mx = Math.max(r, Math.max(g, b));
  var mn = Math.min(r, Math.min(g, b));
  var d = mx - mn;
  var h = 0;
  if (d > 0.0001) {
    if (mx === r) h = ((g - b) / d) % 6;
    else if (mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, mx === 0 ? 0 : d / mx, mx];
}
function hsvToHex(h, s, v) {
  h = ((h % 360) + 360) % 360;
  var c = v * s;
  var x = c * (1 - Math.abs((h / 60) % 2 - 1));
  var m = v - c;
  var r = 0, g = 0, b = 0;
  if (h < 60) { r = c; g = x; }
  else if (h < 120) { r = x; g = c; }
  else if (h < 180) { g = c; b = x; }
  else if (h < 240) { g = x; b = c; }
  else if (h < 300) { r = x; b = c; }
  else { r = c; b = x; }
  function part(n) {
    var t = Math.round((n + m) * 255).toString(16);
    return t.length < 2 ? "0" + t : t;
  }
  return ("#" + part(r) + part(g) + part(b)).toUpperCase();
}
function generateHarmony() {
  var base = ui.get("baseFromActive")
    ? palette[Math.max(0, Math.min(11, Math.floor(ui.get("activeSwatch")) - 1))]
    : ui.get("baseColor");
  var hsv = hexToHsv(base);
  var mode = ui.get("harmony");
  var offsets = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330];
  if (mode === 1) offsets = [0, 180, 20, 200, 40, 220, 160, 340, 60, 240, 120, 300];
  else if (mode === 2) offsets = [0, 120, 240, 30, 150, 270, 60, 180, 300, 90, 210, 330];
  else if (mode === 3) offsets = [0, 150, 210, 20, 170, 230, 40, 190, 250, 60, 210, 270];
  else if (mode === 4) offsets = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  else if (mode === 5) offsets = [0, 90, 180, 270, 30, 120, 210, 300, 60, 150, 240, 330];
  for (var i = 0; i < 12; i++) {
    var sat = mode === 4 ? hsv[1] * (0.25 + i * 0.065) : hsv[1];
    var val = mode === 4 ? 0.25 + i * 0.065 : hsv[2] * (0.72 + (i % 4) * 0.1);
    if (sat > 1) sat = 1;
    if (val > 1) val = 1;
    palette[i] = hsvToHex(hsv[0] + offsets[i], sat, val);
  }
  refreshList();
  status("Harmony generated from " + base + ".");
}
function randomizePalette() {
  var seedHue = Math.random() * 360;
  for (var i = 0; i < 12; i++) {
    palette[i] = hsvToHex(seedHue + i * 30 + Math.random() * 24,
                          0.45 + Math.random() * 0.5,
                          0.45 + Math.random() * 0.55);
  }
  refreshList();
  status("Random palette generated.");
}
function cyclePalette() {
  var first = palette[0];
  for (var i = 0; i < 11; i++) palette[i] = palette[i + 1];
  palette[11] = first;
  refreshList();
  status("Palette cycled.");
}
function swapSwatches() {
  var a = Math.floor(ui.get("activeSwatch")) - 1;
  var b = Math.floor(ui.get("swapWith")) - 1;
  if (a < 0) a = 0;
  if (b < 0) b = 0;
  var tmp = palette[a];
  palette[a] = palette[b];
  palette[b] = tmp;
  refreshList();
  status("Swapped swatches " + (a + 1) + " and " + (b + 1) + ".");
}
function exportPalette() {
  var json = JSON.stringify({ name: "Ray Dynamic Color palette", colors: palette });
  try {
    clipboard.setText(json);
    status("Palette JSON copied to clipboard (ASE-style colour list).");
  } catch (e) {
    ui.alert(json);
  }
}
function applyToTarget(layer, hex) {
  var target = ui.get("target");
  var done = 0;
  if (target === 0 || target === 3) {
    try { layer.fillColor = hex; done++; } catch (e) {}
  }
  if (target === 1 || target === 3) {
    try { layer.strokeColor = hex; done++; } catch (e2) {}
    try {
      var sp = layer.property("strokeColor");
      if (sp) sp.setValue(hex);
    } catch (e3) {}
  }
  if (target === 2 || target === 3) {
    try { layer.textColor = hex; done++; } catch (e4) {}
    try {
      var tp = layer.property("textColor");
      if (tp) tp.setValue(hex);
    } catch (e5) {}
  }
  return done;
}
var applyAllLayers = withUndo("Ray Dynamic Color Apply All", applyAllInner);
function applyAllInner() {
  swatchChanged();
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var idx = Math.max(0, Math.min(11, Math.floor(ui.get("activeSwatch")) - 1));
  var layers = comp.layers;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    if (applyToTarget(layers[i], palette[idx]) > 0) done++;
  }
  status("Applied " + palette[idx] + " to " + done + " layer(s) in comp.");
}
var unlinkLayers = withUndo("Ray Dynamic Color Unlink", unlinkInner);
function unlinkInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to unlink."); return; }
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    var baked = null;
    try { baked = layers[i].fillColor; } catch (e) {}
    try {
      var prop = layers[i].property("fillColor");
      if (prop) prop.expression = "";
    } catch (e2) {}
    if (baked) { try { layers[i].fillColor = baked; } catch (e3) {} }
    done++;
  }
  status("Unlinked " + done + " layer(s); colours baked at current values.");
}
function sortPalette() {
  var mode = ui.get("sortMode");
  var decorated = [];
  for (var i = 0; i < 12; i++) {
    var hsv = hexToHsv(palette[i]);
    decorated.push({ hex: palette[i], key: mode === 0 ? hsv[0]
                     : mode === 1 ? hsv[2] : hsv[1] });
  }
  decorated.sort(function (a, b) { return a.key - b.key; });
  for (var j = 0; j < 12; j++) palette[j] = decorated[j].hex;
  refreshList();
  status("Palette sorted by " + ["hue", "lightness", "saturation"][mode] + ".");
}
function adjustPalette() {
  var dh = ui.get("hueShift");
  var ds = ui.get("satShift") / 100;
  var dv = ui.get("lightShift") / 100;
  for (var i = 0; i < 12; i++) {
    var hsv = hexToHsv(palette[i]);
    palette[i] = hsvToHex(hsv[0] + dh,
                          Math.max(0, Math.min(1, hsv[1] + ds)),
                          Math.max(0, Math.min(1, hsv[2] + dv)));
  }
  refreshList();
  status("Palette adjusted (hue " + dh + ", sat " + ui.get("satShift") +
         "%, light " + ui.get("lightShift") + "%).");
}
function invertPalette() {
  for (var i = 0; i < 12; i++) {
    var hsv = hexToHsv(palette[i]);
    palette[i] = hsvToHex(hsv[0] + 180, hsv[1], hsv[2]);
  }
  refreshList();
  status("Palette hues inverted (complementary).");
}
function grayscalePalette() {
  for (var i = 0; i < 12; i++) {
    var hsv = hexToHsv(palette[i]);
    palette[i] = hsvToHex(0, 0, hsv[2]);
  }
  refreshList();
  status("Palette converted to grayscale values.");
}
function mergeDuplicates() {
  var seen = {};
  var unique = [];
  for (var i = 0; i < 12; i++) {
    if (!seen[palette[i]]) { seen[palette[i]] = true; unique.push(palette[i]); }
  }
  var removed = 12 - unique.length;
  while (unique.length < 12) {
    var hsv = hexToHsv(unique[unique.length % Math.max(unique.length, 1)] || "#888888");
    unique.push(hsvToHex(hsv[0] + 30 * unique.length, hsv[1], hsv[2]));
  }
  palette = unique.slice(0, 12);
  refreshList();
  status("Merged scene palette: " + removed + " duplicate(s) resolved.");
}
function saveSlot() {
  var slot = Math.floor(ui.get("slot"));
  storage.set("paletteSlot" + slot,
              (ui.get("paletteName") || "Palette") + "|" + palette.join(","));
  status("Saved palette to slot " + slot + ".");
}
function loadSlot() {
  var slot = Math.floor(ui.get("slot"));
  var saved = storage.get("paletteSlot" + slot);
  if (!saved) { status("Slot " + slot + " is empty."); return; }
  var parts = saved.split("|");
  var colors = (parts[1] || parts[0]).split(",");
  if (colors.length === 12) {
    palette = colors;
    if (parts[1]) ui.set("paletteName", parts[0]);
    refreshList();
    status("Loaded palette from slot " + slot + ".");
  }
}
function exportText() {
  var format = ui.get("exportFormat");
  var name = ui.get("paletteName") || "Ray Palette";
  var text;
  if (format === 1) {
    text = ":root {\n";
    for (var i = 0; i < 12; i++) text += "  --ray-" + (i + 1) + ": " + palette[i] + ";\n";
    text += "}";
  } else if (format === 2) {
    text = "GIMP Palette\nName: " + name + "\nColumns: 12\n#\n";
    for (var j = 0; j < 12; j++) {
      text += parseInt(palette[j].substring(1, 3), 16) + " " +
              parseInt(palette[j].substring(3, 5), 16) + " " +
              parseInt(palette[j].substring(5, 7), 16) + " " + palette[j] + "\n";
    }
  } else {
    text = JSON.stringify({ name: name, colors: palette });
  }
  try { clipboard.setText(text); status("Palette copied (" +
        ["JSON", "CSS variables", "GPL"][format] + ")."); }
  catch (e) { ui.alert(text); }
}
function importText() {
  var text = ui.get("importField") || "";
  var found = text.match(/#[0-9A-Fa-f]{6}/g);
  if (!found || found.length === 0) {
    status("Paste hex colours or palette JSON into the import field first.");
    return;
  }
  for (var i = 0; i < 12 && i < found.length; i++) {
    palette[i] = found[i].toUpperCase();
  }
  refreshList();
  status("Imported " + Math.min(found.length, 12) + " colour(s) from text.");
}
function importPalette() {
  try {
    var text = clipboard.getText();
    var data = JSON.parse(text);
    var colors = data.colors || data;
    if (colors && colors.length > 0) {
      for (var i = 0; i < 12 && i < colors.length; i++) palette[i] = colors[i];
      refreshList();
      status("Imported " + Math.min(colors.length, 12) + " colour(s).");
      return;
    }
  } catch (e) {}
  status("Clipboard does not contain a palette JSON.");
}
"""
panel_plugin(
    "ray-dynamic-color", "Ray Dynamic Color", "sander-van-dijk",
    "Sander van Dijk", "Ray Dynamic Color",
    "Palette-based colour management: twelve swatches you click to colour "
    "selected layers, scene colour extraction, harmony generation, "
    "randomise, cycle, swap and JSON import/export.",
    [lab("status", "Ray Dynamic Color"),
     {"id": "paletteList", "type": "list", "label": "Palette", "items": []}]
    + [col("swatch%d" % i, "Swatch %d" % (i + 1),
           ["#FF5533", "#FFB020", "#FFE93B", "#3BD16F", "#1FA8C9", "#2B5CFF",
            "#7A3BFF", "#FF3BA7", "#FFFFFF", "#B8BDC7", "#4A4F5A",
            "#14161C"][i]) for i in range(12)]
    + [sld("activeSwatch", "Active Swatch", 1, 1, 12),
       sld("swapWith", "Swap With Swatch", 2, 1, 12),
       choice("linkMode", "Apply Mode",
              ["Apply Colour", "Apply + Expression Link"], 0),
       btn("apply", "Apply to Selected Layers", "applySwatch"),
       btn("extract", "Extract Colours From Scene", "extractColours"),
       col("baseColor", "Harmony Base Colour", "#2B5CFF"),
       choice("harmony", "Harmony",
              ["Analogous", "Complementary", "Triadic", "Split Complementary",
               "Monochrome", "Tetradic"], 0),
       btn("harmonyBtn", "Generate Harmony", "generateHarmony"),
       btn("randomize", "Randomize Palette", "randomizePalette"),
       btn("cycle", "Cycle Palette", "cyclePalette"),
       btn("swap", "Swap Swatches", "swapSwatches"),
       btn("save", "Save Palette", "savePalette"),
       btn("load", "Load Palette", "loadPalette"),
       btn("exportBtn", "Export Palette JSON", "exportPalette"),
       btn("importBtn", "Import Palette JSON", "importPalette"),
       txt("paletteName", "Palette Name", "My Palette"),
       choice("target", "Colour Target",
              ["Fill", "Stroke", "Text", "Fill + Stroke + Text"], 0),
       btn("applyAll", "Apply to All Layers in Comp", "applyAllLayers"),
       btn("unlink", "Unlink (Bake Colours)", "unlinkLayers"),
       tog("extractSelectedOnly", "Extract From Selected Only", False),
       tog("baseFromActive", "Harmony Base = Active Swatch", False),
       choice("sortMode", "Sort Palette By",
              ["Hue", "Lightness", "Saturation"], 0),
       btn("sortBtn", "Sort Palette", "sortPalette"),
       sld("hueShift", "Shift Hue (deg)", 0, -180, 180),
       sld("satShift", "Shift Saturation (%)", 0, -100, 100),
       sld("lightShift", "Shift Lightness (%)", 0, -100, 100),
       btn("adjustBtn", "Adjust Palette", "adjustPalette"),
       btn("invertBtn", "Invert Hues", "invertPalette"),
       btn("grayBtn", "Grayscale Palette", "grayscalePalette"),
       btn("mergeBtn", "Merge Duplicates", "mergeDuplicates"),
       sld("slot", "Palette Slot", 1, 1, 8),
       btn("saveSlotBtn", "Save to Slot", "saveSlot"),
       btn("loadSlotBtn", "Load From Slot", "loadSlot"),
       choice("exportFormat", "Export Format",
              ["JSON (ASE-style list)", "CSS Variables", "GPL Palette"], 0),
       btn("exportTextBtn", "Export Palette (chosen format)", "exportText"),
       txt("importField", "Import Colours (paste hex / JSON)", "", True),
       btn("importTextBtn", "Import From Text Field", "importText")],
    RAY_JS,
    permissions={"clipboard": True},
)

# ---------------------------------------------------------------- BeatEdit (panel)
BEAT_JS = r"""
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
var tapTimes = [];
function status(msg) { ui.setText("status", msg); }
function onOpen() {
  status("Set BPM (or tap), then create markers or beat wiggle. " +
         "Automatic audio analysis is not exposed by the script API, " +
         "so beats come from BPM/offset or existing markers.");
}
function tapTempo() {
  var now = Date.now();
  if (tapTimes.length > 0 && now - tapTimes[tapTimes.length - 1] > 2500) tapTimes = [];
  tapTimes.push(now);
  if (tapTimes.length > 8) tapTimes.shift();
  if (tapTimes.length >= 2) {
    var span = tapTimes[tapTimes.length - 1] - tapTimes[0];
    var bpm = Math.round(60000 * (tapTimes.length - 1) / span);
    if (bpm >= 30 && bpm <= 300) {
      ui.set("bpm", bpm);
      status("Tap tempo: " + bpm + " BPM (" + tapTimes.length + " taps).");
      return;
    }
  }
  status("Tap again on the beat...");
}
function seededRandom(seed) {
  var state = seed % 2147483647;
  if (state <= 0) state += 2147483646;
  return function () {
    state = state * 16807 % 2147483647;
    return (state - 1) / 2147483646;
  };
}
function beatTimes(comp) {
  var bpm = ui.get("bpm");
  var offset = ui.get("offset") + ui.get("offsetFrames") / Math.max(comp.frameRate || 25, 1);
  var sub = [1, 2, 3, 4, 8][ui.get("subdivision")];
  var swing = ui.get("swing") / 100;
  var countIn = Math.floor(ui.get("countInBars")) * Math.floor(ui.get("beatsPerBar"));
  var rand = ui.get("randomSeed") > 0 ? seededRandom(Math.floor(ui.get("randomSeed")))
                                      : Math.random;
  var mode = ui.get("selection");
  var perBar = Math.floor(ui.get("beatsPerBar"));
  var interval = 60 / bpm / sub;
  var times = [];
  if (ui.get("useMarkers")) {
    var markers = comp.markers;
    for (var m = 0; m < markers.length; m++) {
      if (markers[m].beat || markers.length > 0) times.push(markers[m].time);
    }
    times.sort(function (a, b) { return a - b; });
  } else {
    var t = offset;
    var index = 0;
    while (t < comp.duration) {
      var keep = true;
      if (mode === 1) keep = index % 2 === 0;
      else if (mode === 2) keep = index % 4 === 0;
      else if (mode === 3) keep = (index % (perBar * sub)) === 0;
      else if (mode === 4) keep = rand() < ui.get("randomAmount") / 100;
      if (index < countIn * sub) keep = false;
      var swung = t + (index % 2 === 1 ? swing * interval * 0.5 : 0);
      if (keep && swung >= 0) times.push(swung);
      t += interval;
      index++;
      if (index > 4000) break;
    }
  }
  return times;
}
var createMarkers = withUndo("BeatEdit Markers", createMarkersInner);
function createMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var times = beatTimes(comp);
  var name = ui.get("markerName") || "Beat";
  var colors = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink"];
  var color = colors[ui.get("markerColor")];
  for (var i = 0; i < times.length; i++) {
    try { comp.addMarker(times[i], name, color); } catch (e) {}
  }
  status("Created " + times.length + " beat marker(s).");
  ui.toast(times.length + " beat markers created");
}
var clearMarkers = withUndo("BeatEdit Clear Markers", clearMarkersInner);
function clearMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var name = ui.get("markerName") || "Beat";
  var removed = 0;
  var guard = 0;
  while (guard < 5000) {
    guard++;
    var markers = comp.markers;
    var found = -1;
    for (var i = 0; i < markers.length; i++) {
      if (markers[i].name === name || markers[i].beat) { found = markers[i].time; break; }
    }
    if (found < 0) break;
    try { comp.removeMarker(found); removed++; } catch (e) { break; }
  }
  status("Removed " + removed + " beat marker(s).");
}
function patternScale(index) {
  var pattern = ui.get("pattern");
  if (pattern === 1) return index % 2 === 0 ? 1 : 0.55;
  if (pattern === 2) return index % 4 === 0 ? 1.35 : 0.7;
  if (pattern === 3) return 0.5 + (index % 4) * 0.22;
  if (pattern === 4) return 1.2 - (index % 4) * 0.22;
  return 1;
}
var beatWiggle = withUndo("BeatEdit Wiggle", beatWiggleInner);
function beatWiggleInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to wiggle."); return; }
  var times = beatTimes(comp);
  var target = ui.get("wiggleTarget");
  var amount = ui.get("wiggleAmount");
  var decay = ui.get("wiggleDecay") / 100;
  var interval = times.length > 1 ? times[1] - times[0] : 0.5;
  for (var li = 0; li < layers.length; li++) {
    var layer = layers[li];
    for (var i = 0; i < times.length; i++) {
      var t = times[i];
      var amp = amount * patternScale(i);
      var settle = t + interval * (0.25 + decay * 0.7);
      try {
        if (target === 0 || target === 4) {
          var s = layer.property("scale");
          var base = 100;
          s.setValueAtTime(t, [base + amp, base + amp]);
          s.setValueAtTime(settle, [base, base]);
        }
        if (target === 1 || target === 4) {
          var p = layer.property("position");
          var cur = p.value;
          var dir = ui.get("wiggleDirection");
          var dx = dir === 1 ? amp * 1.6 : dir === 2 ? -amp * 1.6 : 0;
          var dy = dir === 0 ? -amp * 1.6 : dir === 3 ? amp * 1.6 : 0;
          p.setValueAtTime(t, [cur[0] + dx, cur[1] + dy]);
          p.setValueAtTime(settle, [cur[0], cur[1]]);
        }
        if (target === 2 || target === 4) {
          var r = layer.property("rotation");
          r.setValueAtTime(t, (i % 2 === 0 ? 1 : -1) * amp * 0.35);
          r.setValueAtTime(settle, 0);
        }
        if (target === 3 || target === 4) {
          var o = layer.property("opacity");
          o.setValueAtTime(t, Math.max(0, 100 - amp * 1.4));
          o.setValueAtTime(settle, 100);
        }
      } catch (e) {}
    }
  }
  var easing = ui.get("wiggleEasing");
  if (easing > 0) {
    for (var ei = 0; ei < layers.length; ei++) {
      try {
        var props = ["scale", "position", "rotation", "opacity"];
        for (var pi = 0; pi < props.length; pi++) {
          var prop = layers[ei].property(props[pi]);
          if (prop && prop.setInterpolation) {
            prop.setInterpolation(easing === 1 ? "bezier" : "hold");
          }
        }
      } catch (e) {}
    }
  }
  status("Beat wiggle: " + times.length + " beats on " + layers.length + " layer(s).");
}
var repeatAnimation = withUndo("BeatEdit Repeat", repeatAnimationInner);
function repeatAnimationInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers first."); return; }
  var times = beatTimes(comp);
  var continuous = ui.get("repeatMode") === 1;
  var amount = ui.get("wiggleAmount");
  for (var li = 0; li < layers.length; li++) {
    var layer = layers[li];
    try {
      var targetName = ["rotation", "scale", "position", "opacity"][ui.get("repeatTarget")];
      var prop = layer.property(targetName);
      var base = prop.value;
      for (var i = 0; i < times.length; i++) {
        var delta = continuous ? i * amount * 0.9
                               : (i % 2 === 0 ? amount * 0.45 : -amount * 0.45);
        if (targetName === "scale") {
          prop.setValueAtTime(times[i], [100 + delta, 100 + delta]);
        } else if (targetName === "position") {
          prop.setValueAtTime(times[i], [base[0], base[1] - delta * 1.6]);
        } else if (targetName === "opacity") {
          prop.setValueAtTime(times[i], Math.max(0, Math.min(100, 100 - Math.abs(delta) * 1.4)));
        } else {
          prop.setValueAtTime(times[i], delta);
        }
      }
    } catch (e) {}
  }
  status("Repeated animation over " + times.length + " beats" +
         (continuous ? " (continuous)" : "") + ".");
}
var staggerLayers = withUndo("BeatEdit Stagger", staggerLayersInner);
function staggerLayersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to stagger."); return; }
  var bpm = ui.get("bpm");
  var step = 60 / bpm * ui.get("staggerBeats");
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].inPoint = layers[i].inPoint + i * step; } catch (e) {}
  }
  status("Staggered " + layers.length + " layer(s) by " + step.toFixed(3) + "s each.");
}
function beatInfo() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var times = beatTimes(comp);
  status(times.length + " beat(s) at " + ui.get("bpm") + " BPM in " +
         comp.duration.toFixed(2) + "s comp; first at " +
         (times.length ? times[0].toFixed(3) : "-") + "s, last at " +
         (times.length ? times[times.length - 1].toFixed(3) : "-") + "s.");
}
function copyMarkers() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var out = [];
  var markers = comp.markers;
  for (var i = 0; i < markers.length; i++) {
    out.push({ time: markers[i].time, name: markers[i].name,
               color: markers[i].color });
  }
  try {
    clipboard.setText(JSON.stringify(out));
    status("Copied " + out.length + " marker(s) to clipboard.");
  } catch (e) { ui.alert(JSON.stringify(out)); }
}
var pasteMarkers = withUndo("BeatEdit Paste Markers", pasteMarkersInner);
function pasteMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  try {
    var data = JSON.parse(clipboard.getText());
    var shift = ui.get("markerShift");
    var done = 0;
    for (var i = 0; i < data.length; i++) {
      try {
        comp.addMarker(data[i].time + shift, data[i].name || "Beat",
                       data[i].color || "red");
        done++;
      } catch (e) {}
    }
    status("Pasted " + done + " marker(s), shifted " + shift + "s.");
  } catch (e2) {
    status("Clipboard does not contain marker JSON (use Copy Markers).");
  }
}
var shiftMarkers = withUndo("BeatEdit Shift Markers", shiftMarkersInner);
function shiftMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var shift = ui.get("markerShift");
  var markers = [];
  var existing = comp.markers;
  for (var i = 0; i < existing.length; i++) {
    markers.push({ time: existing[i].time, name: existing[i].name,
                   color: existing[i].color });
  }
  var guard = 0;
  while (comp.markers.length > 0 && guard < 5000) {
    guard++;
    try { comp.removeMarker(comp.markers[0].time); } catch (e) { break; }
  }
  for (var j = 0; j < markers.length; j++) {
    try {
      comp.addMarker(Math.max(0, markers[j].time + shift), markers[j].name,
                     markers[j].color);
    } catch (e2) {}
  }
  status("Shifted " + markers.length + " marker(s) by " + shift + "s.");
}
var thinMarkers = withUndo("BeatEdit Thin Markers", thinMarkersInner);
function thinMarkersInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var keepEvery = Math.max(2, Math.floor(ui.get("thinEvery")));
  var markers = comp.markers;
  var remove = [];
  for (var i = 0; i < markers.length; i++) {
    if (i % keepEvery !== 0) remove.push(markers[i].time);
  }
  var removed = 0;
  for (var j = remove.length - 1; j >= 0; j--) {
    try { comp.removeMarker(remove[j]); removed++; } catch (e) {}
  }
  status("Removed " + removed + " marker(s); kept every " + keepEvery + "th.");
}
function selectEveryNth() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var n = Math.max(2, Math.floor(ui.get("thinEvery")));
  var layers = comp.layers;
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      layers[i].selected = (i % n === 0);
      if (layers[i].selected) done++;
    } catch (e) {}
  }
  status("Selected every " + n + "th layer (" + done + " layer(s)).");
}
var staggerFrames = withUndo("BeatEdit Stagger Frames", staggerFramesInner);
function staggerFramesInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) { ui.alert("Select layers to stagger."); return; }
  var step = ui.get("staggerFrameCount") / Math.max(comp.frameRate || 25, 1);
  for (var i = 0; i < layers.length; i++) {
    try { layers[i].inPoint = layers[i].inPoint + i * step; } catch (e) {}
  }
  status("Staggered " + layers.length + " layer(s) by " +
         ui.get("staggerFrameCount") + " frame(s) each.");
}
"""
panel_plugin(
    "beat-edit", "BeatEdit", "mamoworld", "mamoworld",
    "BeatEdit Audio",
    "Beat markers, beat wiggle, repeated keyframes and layer staggering "
    "from BPM, tap tempo or existing markers. Note: the script API does "
    "not expose audio waveform analysis, so detection is tempo-based.",
    [lab("status", "BeatEdit"),
     sld("bpm", "BPM", 120, 30, 300),
     btn("tap", "Tap Tempo", "tapTempo"),
     sld("offset", "First Beat Offset (s)", 0, -2, 10),
     sld("beatsPerBar", "Beats Per Bar", 4, 1, 12),
     choice("subdivision", "Subdivision",
            ["Quarter Beats", "8ths", "Triplets", "16ths", "32nds"], 0),
     sld("swing", "Swing (%)", 0, 0, 75),
     sld("offsetFrames", "Offset Fine Tune (frames)", 0, -60, 60),
     sld("countInBars", "Count-In Bars (skip)", 0, 0, 16),
     sld("randomSeed", "Random Seed (0 = live random)", 0, 0, 9999),
     choice("selection", "Beat Selection",
            ["All Beats", "Every 2nd Beat", "Every 4th Beat",
             "Downbeats Only", "Random Beats"], 0),
     sld("randomAmount", "Random Keep (%)", 50, 1, 100),
     tog("useMarkers", "Use Existing Markers", False),
     txt("markerName", "Marker Name", "Beat"),
     choice("markerColor", "Marker Colour",
            ["Red", "Orange", "Yellow", "Green", "Cyan", "Blue", "Purple",
             "Pink"], 0),
     btn("markers", "Create Beat Markers", "createMarkers"),
     btn("clearMarkers", "Clear Beat Markers", "clearMarkers"),
     choice("wiggleTarget", "Beat Wiggle Target",
            ["Scale", "Position", "Rotation", "Opacity", "All"], 0),
     sld("wiggleAmount", "Wiggle Amount", 18, 0, 100),
     sld("wiggleDecay", "Wiggle Decay (%)", 55, 0, 100),
     choice("pattern", "Beat Pattern",
            ["Every Beat Equal", "Alternate", "Accent Downbeat",
             "Rising", "Falling"], 0),
     btn("wiggle", "Beat Wiggle Selected Layers", "beatWiggle"),
     choice("repeatMode", "Repeat Mode", ["Repeat", "Continuous"], 0),
     btn("repeat", "Repeat Keyframes On Beats", "repeatAnimation"),
     sld("staggerBeats", "Stagger (beats)", 0.5, 0, 8),
     btn("stagger", "Stagger Selected Layers", "staggerLayers"),
     choice("wiggleDirection", "Wiggle Direction",
            ["Up", "Right", "Left", "Down"], 0),
     choice("wiggleEasing", "Wiggle Keyframe Easing",
            ["Linear", "Bezier / Easy Ease", "Hold"], 0),
     choice("repeatTarget", "Repeat Keyframes Target",
            ["Rotation", "Scale", "Position", "Opacity"], 0),
     sld("markerShift", "Marker Shift (s)", 0, -10, 10),
     sld("thinEvery", "Keep / Select Every Nth", 2, 2, 16),
     sld("staggerFrameCount", "Stagger (frames)", 4, -120, 120),
     btn("info", "Beat Count / Info", "beatInfo"),
     btn("copyMarkers", "Copy Markers", "copyMarkers"),
     btn("pasteMarkers", "Paste Markers (shifted)", "pasteMarkers"),
     btn("shiftMarkersBtn", "Shift All Markers", "shiftMarkers"),
     btn("thinBtn", "Thin Markers (keep every Nth)", "thinMarkers"),
     btn("selectNth", "Select Every Nth Layer", "selectEveryNth"),
     btn("staggerFramesBtn", "Stagger Selected by Frames", "staggerFrames")],
    BEAT_JS,
    permissions={"clipboard": True},
)

# ---------------------------------------------------------------- Universal Audio (panel)
# Research: not a DSP effect — it universalizes one audio reference through
# nested comps. Audio-kind DSP would be the wrong product; panel+script.
UA_JS = r"""
function withUndo(name, fn) {
  return function () {
    try { app.beginUndoGroup(name); } catch (e) {}
    try { fn(); } finally { try { app.endUndoGroup(); } catch (e2) {} }
  };
}
function status(msg) { ui.setText("status", msg); }
function guideName() {
  var tree = (ui.get("treeName") || "").replace(/^\s+|\s+$/g, "");
  return (ui.get("prefix") || "Universal Audio") +
         (tree ? " [" + tree + "]" : "");
}
function onOpen() {
  status("Select your audio layer, then Universalize. The script API " +
         "reaches the active comp, so the guide is created and kept " +
         "aligned here; nested-comp traversal is not exposed.");
}
function isExcluded(comp) {
  var words = (ui.get("exclusions") || "").split(",");
  for (var i = 0; i < words.length; i++) {
    var w = words[i].replace(/^\s+|\s+$/g, "");
    if (w.length > 0 && comp.name.indexOf(w) >= 0) return w;
  }
  return "";
}
function findSource(comp) {
  var selected = comp.selectedLayers;
  var i;
  if (selected) {
    for (i = 0; i < selected.length; i++) {
      try {
        if (selected[i].name.indexOf(guideName()) !== 0) return selected[i];
      } catch (e) {}
    }
  }
  var layers = comp.layers;
  for (i = 0; i < layers.length; i++) {
    try {
      if (layers[i].type === "audio" &&
          layers[i].name.indexOf(guideName()) !== 0) return layers[i];
    } catch (e2) {}
  }
  return null;
}
function removeGuides(comp) {
  var removed = 0;
  var guard = 0;
  while (guard < 500) {
    guard++;
    var layers = comp.layers;
    var found = null;
    for (var i = 0; i < layers.length; i++) {
      if (layers[i].name.indexOf(guideName()) === 0) { found = layers[i]; break; }
    }
    if (!found) break;
    try { found.remove(); removed++; } catch (e) { break; }
  }
  return removed;
}
var universalize = withUndo("Universal Audio", universalizeInner);
function universalizeInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var excluded = isExcluded(comp);
  if (excluded && ui.get("exclusionMode") === 0) {
    status("Comp excluded by keyword: " + excluded);
    return;
  }
  if (excluded) status("Warning: comp matches exclusion keyword: " + excluded);
  var source = findSource(comp);
  if (!source) { ui.alert("Select an audio layer (or add one) first."); return; }
  removeGuides(comp);
  var offset = ui.get("offset");
  var stretch = ui.get("stretch") * ui.get("timeRemap") / 100;
  var guide = null;
  try {
    guide = source.duplicate();
  } catch (e) {
    guide = null;
  }
  if (!guide) { status("Could not duplicate the audio layer in this comp."); return; }
  try { guide.name = guideName() + " - " + source.name; } catch (e2) {}
  var startAt = ui.get("startAtCompStart") ? Math.max(0, offset)
                                           : Math.max(0, source.inPoint + offset);
  try { guide.inPoint = startAt; } catch (e3) {}
  try { guide.stretch = stretch; } catch (e4) {}
  try { guide.opacity = ui.get("guideOpacity"); } catch (e5) {}
  try { guide.locked = !!ui.get("lockGuide"); } catch (e6) {}
  try { guide.label = ui.get("guideLabel"); } catch (e7) {}
  if (ui.get("copyMarkers")) {
    var markers = comp.markers;
    var markerOffset = offset + ui.get("markerOffset");
    for (var i = 0; i < markers.length; i++) {
      try {
        comp.addMarker(markers[i].time + markerOffset, markers[i].name,
                       markers[i].color);
      } catch (e7) {}
    }
  }
  if (ui.get("visualReference")) {
    try {
      var colors = ["#2B5CFF", "#FF5533", "#3BD16F", "#FFB020", "#FF3BA7"];
      var solid = comp.addSolid(colors[ui.get("visualColor")],
                                guideName() + " Visual",
                                comp.width, Math.floor(ui.get("visualHeight")));
      solid.opacity = ui.get("visualOpacity");
      solid.inPoint = Math.max(0, offset);
      try {
        var posY = ui.get("visualPosition") === 0 ? ui.get("visualHeight") / 2
                 : ui.get("visualPosition") === 1 ? comp.height / 2
                 : comp.height - ui.get("visualHeight") / 2;
        solid.property("position").setValue([comp.width / 2, posY]);
      } catch (e9) {}
    } catch (e8) {}
  }
  status("Universalized '" + source.name + "' (offset " + offset +
         "s, stretch " + stretch + "%" +
         (ui.get("singleComp") ? ", single-comp mode" : ", tree mode") + ").");
  ui.toast("Universal Audio guide created");
}
function refreshGuide() { universalize(); }
var removeGuide = withUndo("Universal Audio Remove", removeGuideInner);
function removeGuideInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var removed = removeGuides(comp);
  status("Removed " + removed + " Universal Audio guide layer(s).");
}
function viewSource() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var source = findSource(comp);
  if (!source) { status("No source audio layer found in this comp."); return; }
  try { source.selected = true; } catch (e) {}
  status("Source: " + source.name + " (in " + source.inPoint.toFixed(2) + "s).");
}
function listAudio() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var names = [];
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    try {
      if (layers[i].type === "audio" || layers[i].name.indexOf(guideName()) === 0) {
        names.push(layers[i].name);
      }
    } catch (e) {}
  }
  ui.setItems("audioList", names.length ? names : ["(no audio layers)"]);
  status(names.length + " audio/guide layer(s) in this comp.");
}
function checkAlignment() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var source = findSource(comp);
  var guide = null;
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    if (layers[i].name.indexOf(guideName()) === 0 &&
        layers[i].name.indexOf("Visual") < 0) { guide = layers[i]; break; }
  }
  if (!source) { status("No source audio layer found."); return; }
  if (!guide) { status("No guide yet - press Universalize first."); return; }
  var drift = guide.inPoint - source.inPoint - ui.get("offset");
  status("Source in " + source.inPoint.toFixed(3) + "s, guide in " +
         guide.inPoint.toFixed(3) + "s, drift vs offset " +
         drift.toFixed(3) + "s" +
         (Math.abs(drift) < 0.001 ? " (aligned)." : " (press Refresh)."));
}
function offsetFromSelected() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var layers = comp.selectedLayers;
  if (!layers || layers.length === 0) {
    ui.alert("Select the layer whose in-point defines the offset.");
    return;
  }
  var source = findSource(comp);
  var base = source ? source.inPoint : 0;
  var value = layers[0].inPoint - base;
  ui.set("offset", Math.max(-30, Math.min(30, value)));
  status("Offset set to " + value.toFixed(3) + "s from '" +
         layers[0].name + "'.");
}
var removeVisual = withUndo("Universal Audio Remove Visual", removeVisualInner);
function removeVisualInner() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var removed = 0;
  var guard = 0;
  while (guard < 200) {
    guard++;
    var layers = comp.layers;
    var found = null;
    for (var i = 0; i < layers.length; i++) {
      if (layers[i].name === guideName() + " Visual") { found = layers[i]; break; }
    }
    if (!found) break;
    try { found.remove(); removed++; } catch (e) { break; }
  }
  status("Removed " + removed + " visual reference layer(s).");
}
function listGuides() {
  var comp = app.project.activeItem;
  if (!comp) { ui.alert("Open a composition first."); return; }
  var names = [];
  var layers = comp.layers;
  for (var i = 0; i < layers.length; i++) {
    if (layers[i].name.indexOf(ui.get("prefix") || "Universal Audio") === 0) {
      names.push(layers[i].name + "  (in " + layers[i].inPoint.toFixed(2) + "s)");
    }
  }
  ui.setItems("audioList", names.length ? names : ["(no guides)"]);
  status(names.length + " guide/visual layer(s) across all trees.");
}
"""
panel_plugin(
    "universal-audio", "Universal Audio", "casey-baker", "Casey Baker",
    "Universal Audio",
    "Keep one audio reference aligned while you work: universalize, "
    "refresh or remove an offset/stretch-compensated guide layer with "
    "markers and an optional visual reference. Not a DSP effect.",
    [lab("status", "Universal Audio"),
     txt("prefix", "Guide Layer Prefix", "Universal Audio"),
     txt("exclusions", "Exclusion Keywords (comma separated)", ""),
     sld("offset", "Offset Compensation (s)", 0, -30, 30),
     sld("stretch", "Stretch Compensation (%)", 100, 10, 400),
     sld("guideOpacity", "Guide Opacity (%)", 60, 0, 100),
     tog("copyMarkers", "Keep Markers Aligned", True),
     tog("visualReference", "Visual Reference Layer", True),
     tog("singleComp", "Single Comp Mode (active comp)", True),
     btn("universalize", "Universalize", "universalize"),
     btn("refresh", "Refresh", "refreshGuide"),
     btn("remove", "Remove", "removeGuide"),
     btn("view", "View Source", "viewSource"),
     btn("list", "List Audio Layers", "listAudio"),
     txt("treeName", "Audio Tree Name (multiple trees)", ""),
     choice("exclusionMode", "Exclusion Keyword Behaviour",
            ["Skip Excluded Comps", "Warn But Continue"], 0),
     sld("timeRemap", "Time Remap Compensation (%)", 100, 10, 400),
     sld("markerOffset", "Marker Offset (s)", 0, -30, 30),
     tog("lockGuide", "Lock Guide Layer", True),
     tog("startAtCompStart", "Guide Starts at Comp Start", False),
     sld("guideLabel", "Guide Label Colour Index", 0, 0, 16),
     choice("visualColor", "Visual Reference Colour",
            ["Blue", "Red", "Green", "Amber", "Pink"], 0),
     sld("visualHeight", "Visual Reference Height (px)", 36, 4, 400),
     sld("visualOpacity", "Visual Reference Opacity (%)", 35, 0, 100),
     choice("visualPosition", "Visual Reference Position",
            ["Top", "Center", "Bottom"], 2),
     btn("check", "Check Alignment", "checkAlignment"),
     btn("offsetFrom", "Set Offset From Selected Layer", "offsetFromSelected"),
     btn("removeVisualBtn", "Remove Visual Reference Only", "removeVisual"),
     btn("listGuidesBtn", "List Guides (all trees)", "listGuides"),
     {"id": "audioList", "type": "list", "label": "Audio Layers",
      "items": []}],
    UA_JS,
)


# AE native Fractal Noise controls (Adobe docs order). Only the effect
# matchName and Fractal Type param matchName are publicly verified
# (Adobe expression reference example:
# effect("ADBE Fractal Noise")("ADBE Fractal Noise-0001")); the rest of
# the param numbering is NOT extrapolated.
FRACTAL_NATIVE = {
    "fractalType": ("Fractal Type", "ADBE Fractal Noise-0001"),
    "noiseType": ("Noise Type", None),
    "invertNoise": ("Invert", None),
    "contrast": ("Contrast", None),
    "brightness": ("Brightness", None),
    "overflow": ("Overflow", None),
    "rotation": ("Rotation", None),
    "uniformScaling": ("Uniform Scaling", None),
    "scale": ("Scale", None),
    "scaleWidth": ("Scale Width", None),
    "scaleHeight": ("Scale Height", None),
    "offsetTurbulence": ("Offset Turbulence", None),
    "perspectiveOffset": ("Perspective Offset", None),
    "complexity": ("Complexity", None),
    "subInfluence": ("Sub Influence", None),
    "subScaling": ("Sub Scaling", None),
    "subRotation": ("Sub Rotation", None),
    "subOffset": ("Sub Offset", None),
    "centerSubscale": ("Center Subscale", None),
    "evolution": ("Evolution", None),
    "cycleEvolution": ("Cycle Evolution", None),
    "cyclePeriod": ("Cycle (in Revolutions)", None),
    "randomSeed": ("Random Seed", None),
    "opacity": ("Opacity", None),
    "blendMode": ("Blending Mode", None),
}
EXT_IDS = {p["id"] for p in COMMON}


def _unit(label):
    m = re.search(r"\((%|px|deg|s|Hz|frames)\)", label or "")
    return m.group(1) if m else None


def aep_entries():
    out = []
    for entry in PLUGINS:
        m = entry["manifest"]
        slug = entry["slug"]
        params = []
        if m["kind"] == "shader":
            for p in m["params"]:
                if slug == "fractal-noise-browser" and p["id"] in FRACTAL_NATIVE:
                    label, match = FRACTAL_NATIVE[p["id"]]
                    params.append({"id": p["id"], "aeMatchName": match,
                                   "aeLabel": label, "unit": _unit(p["label"]),
                                   "scale": 1, "extension": False})
                else:
                    params.append({
                        "id": p["id"], "aeMatchName": None,
                        "aeLabel": p["label"], "unit": _unit(p["label"]),
                        "scale": 1,
                        "extension": bool(p["id"] in EXT_IDS
                                          or p["id"].startswith("v3")
                                          or slug == "fractal-noise-browser")})
        else:
            for panel in m["ui"]["panels"]:
                for c in panel["controls"]:
                    params.append({"id": c["id"], "aeMatchName": None,
                                   "aeLabel": c.get("label") or c.get("text"),
                                   "unit": c.get("unit"), "scale": 1,
                                   "extension": False})
        if slug == "fractal-noise-browser":
            match, ae_name = "ADBE Fractal Noise", "Fractal Noise"
            confidence = ("effect matchName verified publicly (Adobe "
                          "expression reference; multiple public matchName "
                          "lists); Fractal Type param matchName "
                          "ADBE Fractal Noise-0001 verified in Adobe "
                          "expression reference dropdown example; other "
                          "param matchNames not publicly verified and not "
                          "extrapolated - needs sample AEP verification. "
                          "Plugin is the synthetick preset-browser "
                          "counterpart; mapping targets the underlying AE "
                          "Fractal Noise controls it browses.")
        elif m["kind"] == "panel":
            match, ae_name = None, m["name"]["en"]
            confidence = ("script/panel original, not an AE effect; no AE "
                          "matchName exists to verify - AEP import would "
                          "need the original script, not an effect mapping")
        else:
            match, ae_name = None, m["name"]["en"]
            confidence = ("no public AE matchName found in research "
                          "(docs/research/scripts_c.md, 2026-12-19); none "
                          "guessed - needs sample AEP verification")
        out.append({"pluginId": m["id"], "slug": slug, "kind": m["kind"],
                    "aeMatchName": match, "aeName": ae_name,
                    "matchNameConfidence": confidence, "params": params})
    return out


def audit_panels():
    """Every button handler defined; every ui.get/set id is a real control;
    every control is referenced by the script."""
    for entry in PLUGINS:
        m = entry["manifest"]
        script = entry["files"].get("main.js")
        if not script or "ui" not in m:
            continue
        controls = [c for panel in m["ui"]["panels"]
                    for c in panel["controls"]]
        ids = {c["id"] for c in controls}
        for c in controls:
            if c["type"] == "button":
                fn = c["onClick"]
                assert re.search(rf"function {fn}\b|var {fn} =", script), \
                    (entry["slug"], "missing handler", fn)
            if (c["type"] != "button" and c["id"] not in script
                    and not c["id"].startswith("swatch")):
                raise AssertionError((entry["slug"], "unwired control",
                                      c["id"]))
        for cid in re.findall(r'ui\.(?:get|set|setText|setItems)\("([^"]+)"',
                              script):
            assert cid in ids or cid == "swatch", \
                (entry["slug"], "ui id not a control", cid)


def main():
    audit_panels()
    aep_path = ROOT / "docs" / "aep" / "mine_scripts_c.json"
    aep_path.write_text(json.dumps(aep_entries(), indent=1,
                                   ensure_ascii=False) + "\n")
    print("aep mapping:", aep_path.relative_to(ROOT))
    for entry in PLUGINS:
        slug, manifest, files = entry["slug"], entry["manifest"], entry["files"]
        out = ROOT / "plugins" / slug
        out.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (out / name).write_text(content)
        (out / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        n_params = len(manifest.get("params", []))
        n_presets = len(manifest.get("presets", []))
        print("%-24s %-7s params=%d presets=%d" % (
            slug, manifest["kind"], n_params, n_presets))


if __name__ == "__main__":
    main()
