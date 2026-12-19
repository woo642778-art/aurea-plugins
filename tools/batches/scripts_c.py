#!/usr/bin/env python3
"""Generator: Batch 3c scripts/extensions C for AUREA.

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


def LI(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def GR(i, label, stops=None):
    d = {"id": i, "type": "gradient", "label": label}
    if stops:
        d["default"] = [{"at": j / max(len(stops) - 1, 1), "color": c}
                        for j, c in enumerate(stops)]
    return d


BLEND12 = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
           "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]

# Finish section shared by the shader effects (12 params, neutral defaults).
COMMON = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("grainAmount", "Film Grain (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteRadius", "Vignette Radius (%)", 68, 5, 150),
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100),
    E("masterBlendMode", "Master Blend Mode", BLEND12, 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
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
        out.append({"id": pid, "name": name, "set": values if values else dict(defaults)})
    return out


def shader_plugin(slug, name, vendor_slug, vendor, category, summary,
                  params, presets, passes, margin, uses=None, ui=None, script=None,
                  common=True):
    if common:
        params = params + COMMON
    assert 50 <= len(params) <= 65, (slug, len(params))
    assert len(presets) >= 14, (slug, len(presets))
    assert len(category) <= 32, (slug, category)
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), (slug, "dup param")
    shader_text = COMMON_GLSL + "".join(body for body, _ in passes)
    for pid in ids:
        assert re.search(rf"\b{re.escape(pid)}\b", shader_text), (slug, "unused", pid)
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
        "version": "1.1.0",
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
        "version": "1.1.0",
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
        E("shadowStyle", "Shadow Style",
          ["Visual Shadow", "3D Directional", "Long Shadow", "Soft Drop",
           "Contact Only", "Reflection Only", "Shadow + Reflection"], 0),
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
        E("lightStyle", "Light Style",
          ["Sun", "Window", "Golden Hour", "Overcast", "Studio Softbox",
           "Neon Rim", "Moonlight"], 0),
        C("lightColor", "Light Color", "#FFE9C4"),
        F("lightIntensity", "Light Intensity (%)", 55, 0, 300),
        F("rimLight", "Rim Light (%)", 45, 0, 300),
        F("rimWidth", "Rim Width (px)", 3, 0.5, 40),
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
    if (angleFromPosition < 0.5) {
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
    float q_sh_op = shadowOpacity * 0.01;
    if (q_style == 4 || q_style == 5) q_sh_op = 0.0;
    if (q_style == 3) q_sh_op *= 0.8;
    vec3 q_sh_col = mix(shadowColor.rgb, q_sh.rgb, shadowTintFromLayer * 0.01);
    vec4 q_canvas = vec4(q_sh_col, clamp(q_shadow * q_sh_op, 0.0, 1.0));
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
    float q_refl_op = reflectionOpacity * 0.01;
    if (q_style == 4) q_refl_op = 0.0;
    if (q_refl_op > 0.003) {
        float q_floor_y = aurea.region.w * floorPosition * 0.01 + floorGap;
        float q_below = q_px.y - q_floor_y;
        if (q_below > 0.0) {
            float q_src_y = q_floor_y - q_below / max(reflectionSquash * 0.01, 0.05);
            float q_wave = sin(q_px.y * 0.11
                               - aurea.time.x * reflectionWaveSpeed * 6.2831853
                               + fx_noise(q_px * 0.02) * 6.0) * reflectionWave;
            vec2 q_ruv = fx_uv(vec2(q_px.x + q_wave, q_src_y));
            vec4 q_refl = fx_straight(fx_blur_src(q_ruv, max(reflectionBlur, 0.5), 24));
            float q_fade = exp(-q_below / max(aurea.region.w, 1.0)
                               * reflectionFade * 0.09);
            q_refl.a *= q_refl_op * q_fade * (1.0 - q_orig.a);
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
           "Custom Colour"], 1),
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
           "Blending Reveal", "Radial Reveal"], 0),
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
    vec4 q_matte_src = matteLayer_connected
        ? fx_straight(textureLod(matteLayer, uv, 0.0)) : q_orig;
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
    vec3 q_sun = normalize(vec3(0.45, 0.72, 0.55));
    q_col += vec3(1.0, 0.97, 0.9)
           * pow(max(dot(q_dir, q_sun), 0.0), 220.0) * 2.4;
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
        B("dropShadowOn", "Drop Shadow", True),
        C("dropShadowColor", "Drop Shadow Colour", "#000000"),
        F("dropShadowOpacity", "Drop Shadow Opacity (%)", 45, 0, 100),
        A("dropShadowAngle", "Drop Shadow Angle", 120),
        F("dropShadowDistance", "Drop Shadow Distance (px)", 10, 0, 300),
        F("dropShadowSize", "Drop Shadow Size (px)", 18, 0, 300),
        F("dropShadowSpread", "Drop Shadow Spread (%)", 8, 0, 100),
        B("innerShadowOn", "Inner Shadow", False),
        C("innerShadowColor", "Inner Shadow Colour", "#000000"),
        F("innerShadowOpacity", "Inner Shadow Opacity (%)", 55, 0, 100),
        A("innerShadowAngle", "Inner Shadow Angle", 120),
        F("innerShadowDistance", "Inner Shadow Distance (px)", 6, 0, 200),
        F("innerShadowSize", "Inner Shadow Size (px)", 12, 0, 200),
        B("outerGlowOn", "Outer Glow", False),
        C("outerGlowColor", "Outer Glow Colour", "#66CCFF"),
        F("outerGlowOpacity", "Outer Glow Opacity (%)", 65, 0, 100),
        F("outerGlowSize", "Outer Glow Size (px)", 26, 0, 300),
        F("outerGlowSpread", "Outer Glow Spread (%)", 12, 0, 100),
        B("innerGlowOn", "Inner Glow", False),
        C("innerGlowColor", "Inner Glow Colour", "#FFFFFF"),
        F("innerGlowOpacity", "Inner Glow Opacity (%)", 55, 0, 100),
        F("innerGlowSize", "Inner Glow Size (px)", 18, 0, 200),
        B("bevelOn", "Bevel and Emboss", True),
        E("bevelStyle", "Bevel Style",
          ["Inner Bevel", "Outer Bevel", "Emboss", "Pillow Emboss",
           "Stroke Emboss"], 0),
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
        C("satinColor", "Satin Colour", "#000000"),
        F("satinOpacity", "Satin Opacity (%)", 40, 0, 100),
        A("satinAngle", "Satin Angle", 19),
        F("satinDistance", "Satin Distance (px)", 14, 0, 200),
        F("satinSize", "Satin Size (px)", 16, 0, 200),
        B("satinInvert", "Satin Invert", False),
        B("colorOverlayOn", "Color Overlay", False),
        C("colorOverlayColor", "Color Overlay Colour", "#FF5533"),
        F("colorOverlayOpacity", "Color Overlay Opacity (%)", 100, 0, 100),
        B("gradientOverlayOn", "Gradient Overlay", False),
        GR("gradientOverlayColors", "Gradient Overlay Colours",
           ["#3A7BD5", "#00D2FF"]),
        F("gradientOverlayOpacity", "Gradient Opacity (%)", 85, 0, 100),
        A("gradientOverlayAngle", "Gradient Angle", 90),
        F("gradientOverlayScale", "Gradient Scale (%)", 100, 10, 300),
        B("patternOverlayOn", "Pattern Overlay", False),
        E("patternType", "Pattern",
          ["Dots", "Stripes", "Diagonal", "Checker", "Grid", "Noise"], 0),
        C("patternColor", "Pattern Colour", "#000000"),
        F("patternOpacity", "Pattern Opacity (%)", 35, 0, 100),
        F("patternScale", "Pattern Scale (px)", 18, 2, 200),
        A("patternAngle", "Pattern Angle", 0),
        B("strokeOn", "Stroke", False),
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
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_f = textureLod(fxa, uv, 0.0);
    float q_a = q_orig.a;
    vec4 q_canvas = vec4(0.0);
    // Drop shadow (offset large-blur alpha, spread tightens the falloff).
    if (dropShadowOn > 0.5) {
        vec2 q_off = fx_uv(fx_dir(dropShadowAngle) * dropShadowDistance);
        float q_sh = textureLod(fxa, uv - q_off, 0.0).b;
        q_sh = pow(clamp(q_sh, 0.0, 1.0), mix(1.0, 0.35, dropShadowSpread * 0.01));
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(dropShadowColor.rgb,
                        q_sh * dropShadowOpacity * 0.01 * (1.0 - q_a * 0.85))),
            fx_out(q_canvas), 0.0));
    }
    // Outer glow.
    if (outerGlowOn > 0.5) {
        float q_glow = clamp(q_f.b * 1.25 - q_a, 0.0, 1.0);
        q_glow = pow(q_glow, mix(1.4, 0.45, outerGlowSpread * 0.01));
        q_canvas = fx_straight(fx_composite(
            fx_out(vec4(outerGlowColor.rgb,
                        q_glow * outerGlowOpacity * 0.01)),
            fx_out(q_canvas), 0.0));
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
            fx_out(vec4(strokeColor.rgb, q_stroke_out * strokeOpacity * 0.01)),
            fx_out(q_canvas), 0.0));
    }
    // ---- fill with overlays ----
    vec3 q_fill = q_orig.rgb;
    if (colorOverlayOn > 0.5) {
        q_fill = mix(q_fill, colorOverlayColor.rgb, colorOverlayOpacity * 0.01);
    }
    if (gradientOverlayOn > 0.5) {
        vec2 q_luv = aurea_layer_uv(uv) - 0.5;
        float q_t = dot(q_luv, fx_dir(gradientOverlayAngle))
                  / max(gradientOverlayScale * 0.01, 0.05) + 0.5;
        q_fill = mix(q_fill, gradientOverlayColors(clamp(q_t, 0.0, 1.0)).rgb,
                     gradientOverlayOpacity * 0.01);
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
        q_fill = mix(q_fill, patternColor.rgb,
                     clamp(q_pat, 0.0, 1.0) * patternOpacity * 0.01);
    }
    // Satin: two offset blurred-alpha fields multiplied (classic recipe).
    if (satinOn > 0.5) {
        vec2 q_off = fx_uv(fx_dir(satinAngle) * satinDistance);
        float q_s1 = textureLod(fxa, uv - q_off, 0.0).r;
        float q_s2 = textureLod(fxa, uv + q_off, 0.0).r;
        float q_sat = clamp((1.0 - q_s1) * (1.0 - q_s2) * 2.6, 0.0, 1.0);
        if (satinInvert > 0.5) q_sat = 1.0 - q_sat;
        q_sat *= smoothstep(0.0, max(satinSize, 1.0) * 0.02, q_f.r);
        q_fill = mix(q_fill, satinColor.rgb, q_sat * satinOpacity * 0.01);
    }
    // Inner shadow / inner glow: inverted blurred alpha inside the shape.
    if (innerShadowOn > 0.5) {
        vec2 q_off = fx_uv(fx_dir(innerShadowAngle) * innerShadowDistance);
        float q_in = clamp(1.0 - textureLod(fxa, uv - q_off, 0.0).r * 1.15,
                           0.0, 1.0);
        q_in = pow(q_in, clamp(14.0 / max(innerShadowSize, 1.0), 0.35, 3.0));
        q_fill = mix(q_fill, innerShadowColor.rgb,
                     q_in * innerShadowOpacity * 0.01);
    }
    if (innerGlowOn > 0.5) {
        float q_in = clamp(1.0 - q_f.r * 1.2, 0.0, 1.0);
        q_in = pow(q_in, clamp(16.0 / max(innerGlowSize, 1.0), 0.35, 3.0));
        q_fill = mix(q_fill, innerGlowColor.rgb,
                     q_in * innerGlowOpacity * 0.01);
    }
    // Bevel & emboss: normal from height (blurred alpha) gradient.
    if (bevelOn > 0.5) {
        vec2 q_e = fx_uv(vec2(max(bevelSoften, 1.0)));
        float q_hx = textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).r
                   - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).r;
        float q_hy = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).r
                   - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).r;
        float q_depth = bevelDepth * 0.01;
        vec3 q_n = normalize(vec3(-q_hx * q_depth * 6.0,
                                  q_hy * q_depth * 6.0, 1.0));
        float q_alt = radians(clamp(bevelAltitude, 1.0, 89.0));
        vec3 q_light = normalize(vec3(fx_dir(bevelAngle) * cos(q_alt),
                                      sin(q_alt)));
        float q_diff = dot(q_n, q_light);
        float q_hi = clamp(q_diff - sin(q_alt), 0.0, 1.0) * 2.2;
        float q_lo = clamp(sin(q_alt) - q_diff, 0.0, 1.0) * 2.2;
        int q_bs = int(floor(bevelStyle + 0.5));
        if (q_bs == 3) { float q_tmp = q_hi; q_hi = q_lo; q_lo = q_tmp; }
        q_fill = mix(q_fill, bevelHighlight.rgb,
                     clamp(q_hi, 0.0, 1.0) * bevelHighlightOpacity * 0.01);
        q_fill = mix(q_fill, bevelShadow.rgb,
                     clamp(q_lo, 0.0, 1.0) * bevelShadowOpacity * 0.01);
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
    if (strokeOn > 0.5 && strokePosition > 0.5 && strokePosition < 1.5) {
        float q_in = clamp(1.0 - smoothstep(0.35, 0.75, q_f.g), 0.0, 1.0) * q_a;
        q_fill = mix(q_fill, strokeColor.rgb, q_in * strokeOpacity * 0.01);
    }
    vec4 q_layer = vec4(max(q_fill, vec3(0.0)), q_a * fillOpacity * 0.01);
    vec4 q_result = fx_straight(fx_composite(fx_out(q_layer), fx_out(q_canvas), 0.0));
    q_result = mix(q_orig, q_result, clamp(amount * 0.01, 0.0, 1.0));
    return sc_finish(q_result, q_orig, uv);
}
""", {"inputs": {"fxa": "fxa"}}),
    ],
    420,
    common=False,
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
           "Dynamic", "Dynamic Progressive", "Dynamic Twist", "Max", "Rocky",
           "Strings", "Swirly", "Cloudy"], 1),
        E("noiseType", "Noise Type",
          ["Block", "Linear", "Soft Linear", "Spline"], 3),
        B("invertNoise", "Invert", False),
        F("contrast", "Contrast", 100, 0, 1000),
        F("brightness", "Brightness", 0, -100, 100),
        E("overflow", "Overflow", ["Clip", "Wrap Back", "Soft Clamp"], 0),
        A("rotation", "Rotation", 0),
        B("uniformScaling", "Uniform Scaling", True),
        F("scale", "Scale", 100, 1, 1000),
        F("scaleWidth", "Scale Width", 100, 1, 1000),
        F("scaleHeight", "Scale Height", 100, 1, 1000),
        P("offsetTurbulence", "Offset Turbulence", [0.5, 0.5]),
        F("perspectiveOffset", "Perspective Offset", 0, -100, 100),
        F("complexity", "Complexity", 6, 1, 20),
        F("subInfluence", "Sub Influence (%)", 70, 0, 100),
        F("subScaling", "Sub Scaling (%)", 60, 1, 100),
        A("subRotation", "Sub Rotation", 0),
        P("subOffset", "Sub Offset", [0.5, 0.5]),
        F("evolution", "Evolution", 0, -100, 100),
        B("cycleEvolution", "Cycle Evolution", False),
        F("cyclePeriod", "Cycle (in Revolutions)", 1, 1, 32),
        B("animateEvolution", "Animate Evolution", False),
        F("evolutionSpeed", "Evolution Speed", 0.35, -4, 4),
        I("randomSeed", "Random Seed", 0, 0, 999),
        F("opacity", "Opacity (%)", 100, 0, 100),
        E("browserCategory", "Preset Category",
          ["Atmospheric", "Fluid", "Glitch", "Granular", "Grunge", "Organic",
           "Stylistic", "Terrain", "Patterns"], 0),
        F("categoryAmount", "Category Character (%)", 55, 0, 100),
        F("domainWarp", "Domain Warp (%)", 30, 0, 200),
        F("warpScale", "Warp Scale", 100, 10, 400),
        GR("colorizeGradient", "Colourise Gradient",
           ["#000000", "#FFFFFF"]),
        F("colorizeAmount", "Colourise (%)", 0, 0, 100),
        E("blendMode", "Blending Mode", BLEND12, 0),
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
        ("marble", "Marble", {"fractalType": 9, "browserCategory": 6,
                              "contrast": 260, "domainWarp": 45}),
        ("terrain", "Terrain", {"browserCategory": 7, "fractalType": 8,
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
        ("rocky-cliff", "Rocky Cliff", {"fractalType": 8, "contrast": 300,
                                        "complexity": 8}),
        ("strings-web", "Strings Web", {"fractalType": 9, "contrast": 380,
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
    if (q_type == 8) return pow(1.0 - abs(q_v), 2.2);             // Rocky (ridged)
    if (q_type == 9) return pow(1.0 - abs(q_v), 7.0);             // Strings
    if (q_type == 10) return 0.5 + 0.5 * sin(q_n * 12.566);       // Swirly
    return pow(q_n, 1.35);                                        // Cloudy
}
float fn_fbm(vec2 q_p, float q_seed, float q_evo) {
    int q_type = int(floor(fractalType + 0.5));
    float q_amp = 1.0;
    float q_sum = 0.0;
    float q_norm = 0.0;
    vec2 q_q = q_p;
    float q_gain = clamp(subInfluence * 0.01, 0.05, 1.0);
    float q_lac = 100.0 / max(subScaling, 1.0);
    for (int q_i = 0; q_i < 12; ++q_i) {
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
        q_q = fx_rot(q_q * q_lac, subRotation) + (subOffset - 0.5) * 8.0;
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
    q_p.x += q_p.y * perspectiveOffset * 0.004;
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
    else if (q_ov == 1) q_n = 1.0 - abs(1.0 - mod(q_n, 2.0));
    else q_n = q_n / (1.0 + abs(q_n)) * 0.5 + 0.5;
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
    vec3 q_blended = fx_blend(q_base.rgb, q_noise_col, blendMode);
    vec3 q_rgb = mix(q_base.rgb, q_blended,
                     clamp(blendAmount * 0.01, 0.0, 1.0));
    float q_alpha = mix(q_base.a, q_n, alphaFromNoise * 0.01)
                  * (opacity * 0.01);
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
  var done = 0;
  for (var i = 0; i < layers.length; i++) {
    try {
      var fx = layers[i].addEffect("plugin.community.jagnetics.novelpro");
      try { fx.property("exposure").setValue(exp); } catch (e1) {}
      try { fx.property("novelGrain").setValue(grain); } catch (e2) {}
      try { fx.property("flickerAmount").setValue(flicker); } catch (e3) {}
      done++;
    } catch (e) {}
  }
  ui.setText("status", "NovelPro applied to " + done + " layer(s), preset " + preset + ".");
  ui.toast("NovelPro launched on " + done + " layer(s)");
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
    float q_flick = 1.0 + (fx_hash(vec2(floor(aurea.time.x * flickerSpeed),
                                         float(seed))) - 0.5)
                        * flickerAmount * 0.006;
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
        q_rgb = mix(q_rgb, inkColor.rgb, q_edge * inkEdges * 0.01 * inkOpacity * 0.01);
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
        vec2 q_cell = floor(q_px / max(novelGrainSize, 0.5));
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
        btn("launch", "LAUNCH", "launchNovel"),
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
      layers[i].fillColor = hex;
      done++;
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
  if (!layers || layers.length === 0) layers = comp.layers;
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
  var base = ui.get("baseColor");
  var hsv = hexToHsv(base);
  var mode = ui.get("harmony");
  var offsets = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330];
  if (mode === 1) offsets = [0, 180, 20, 200, 40, 220, 160, 340, 60, 240, 120, 300];
  else if (mode === 2) offsets = [0, 120, 240, 30, 150, 270, 60, 180, 300, 90, 210, 330];
  else if (mode === 3) offsets = [0, 150, 210, 20, 170, 230, 40, 190, 250, 60, 210, 270];
  else if (mode === 4) offsets = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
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
               "Monochrome"], 0),
       btn("harmonyBtn", "Generate Harmony", "generateHarmony"),
       btn("randomize", "Randomize Palette", "randomizePalette"),
       btn("cycle", "Cycle Palette", "cyclePalette"),
       btn("swap", "Swap Swatches", "swapSwatches"),
       btn("save", "Save Palette", "savePalette"),
       btn("load", "Load Palette", "loadPalette"),
       btn("exportBtn", "Export Palette JSON", "exportPalette"),
       btn("importBtn", "Import Palette JSON", "importPalette")],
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
function beatTimes(comp) {
  var bpm = ui.get("bpm");
  var offset = ui.get("offset");
  var sub = [1, 2, 3, 4][ui.get("subdivision")];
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
      else if (mode === 4) keep = Math.random() < ui.get("randomAmount") / 100;
      if (keep && t >= 0) times.push(t);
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
          p.setValueAtTime(t, [cur[0], cur[1] - amp * 1.6]);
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
      var rot = layer.property("rotation");
      for (var i = 0; i < times.length; i++) {
        var value = continuous ? i * amount * 0.9 : (i % 2 === 0 ? amount * 0.45 : -amount * 0.45);
        rot.setValueAtTime(times[i], value);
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
            ["Quarter Beats", "8ths", "Triplets", "16ths"], 0),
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
     btn("stagger", "Stagger Selected Layers", "staggerLayers")],
    BEAT_JS,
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
function guideName() { return ui.get("prefix") || "Universal Audio"; }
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
  if (excluded) { status("Comp excluded by keyword: " + excluded); return; }
  var source = findSource(comp);
  if (!source) { ui.alert("Select an audio layer (or add one) first."); return; }
  removeGuides(comp);
  var offset = ui.get("offset");
  var stretch = ui.get("stretch");
  var guide = null;
  try {
    guide = source.duplicate();
  } catch (e) {
    guide = null;
  }
  if (!guide) { status("Could not duplicate the audio layer in this comp."); return; }
  try { guide.name = guideName() + " - " + source.name; } catch (e2) {}
  try { guide.inPoint = Math.max(0, source.inPoint + offset); } catch (e3) {}
  try { guide.stretch = stretch; } catch (e4) {}
  try { guide.opacity = ui.get("guideOpacity"); } catch (e5) {}
  try { guide.locked = true; } catch (e6) {}
  if (ui.get("copyMarkers")) {
    var markers = comp.markers;
    for (var i = 0; i < markers.length; i++) {
      try {
        comp.addMarker(markers[i].time + offset, markers[i].name, markers[i].color);
      } catch (e7) {}
    }
  }
  if (ui.get("visualReference")) {
    try {
      var solid = comp.addSolid("#2B5CFF", guideName() + " Visual",
                                comp.width, 36);
      solid.opacity = 35;
      solid.inPoint = Math.max(0, offset);
    } catch (e8) {}
  }
  status("Universalized '" + source.name + "' (offset " + offset +
         "s, stretch " + stretch + "%).");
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
     {"id": "audioList", "type": "list", "label": "Audio Layers",
      "items": []}],
    UA_JS,
)


def main():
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
