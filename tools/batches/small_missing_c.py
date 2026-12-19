#!/usr/bin/env python3
"""small_missing_c: omissions from CROSSPHERE (kx_all), Boris FX Silhouette
(hx_all) and Rowbyte. Research: docs/research/small_missing_c.md.
Writes claude-src/small_missing/<slug>/. Own maths throughout."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")
OUT = ROOT / "claude-src" / "small_missing"


def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def E(i, label, options, d=0): return {"id": i, "type": "enum", "label": label, "options": options, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def P(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}


# ---- finishing section, always last (16 params, neutral defaults) ----
FINISH = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Grade: Tint G-M (%)", 0, -100, 100),
    F("highlightGlow", "Finish Highlight Glow (%)", 0, 0, 300),
    F("glowThreshold", "Finish Glow Threshold (%)", 65, 0, 100),
    F("grainAmount", "Finish Film Grain (%)", 0, 0, 100),
    F("grainSize", "Finish Grain Size (px)", 1.5, 0.5, 8),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteRadius", "Vignette Radius (%)", 70, 5, 150),
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100),
    E("masterBlendMode", "Master Blend Mode",
      ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

FINISH_GLSL = r"""
float sm_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0; if (q_i == 2) return 3.0; if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0; if (q_i == 5) return 8.0; if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 sm_sat(vec3 q_c, float q_a) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_a), vec3(0.0));
}
vec4 sm_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_pulse = 1.0 + pulseAmount * 0.01 * 0.25 *
        sin(aurea.time.x * 6.2831853 * 0.5);
    q_c *= gradeBrightness * 0.01 * q_pulse;
    q_c = max((q_c - 0.18) * (gradeContrast * 0.01) + 0.18, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(gradeGamma, 0.05)));
    q_c = sm_sat(q_c, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_h = fx_rgb2hsv(q_c);
        q_h.x = fract(q_h.x + gradeHue / 6.2831853);
        q_c = fx_hsv2rgb(q_h);
    }
    q_c.r *= 1.0 + gradeTemperature * 0.002;
    q_c.b *= 1.0 - gradeTemperature * 0.002;
    q_c.g *= 1.0 - gradeTint * 0.0015;
    q_c.r *= 1.0 + gradeTint * 0.0008;
    q_c.b *= 1.0 + gradeTint * 0.0008;
    float q_gl = smoothstep(glowThreshold * 0.01, 1.0, fx_luma(q_c));
    q_c += q_c * q_gl * highlightGlow * 0.01;
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_gp + floor(aurea.time.x * 24.0) * 17.31) - 0.5;
        q_c += vec3(q_g) * grainAmount * 0.004;
    }
    float q_vd = length((q_uv - vec2(0.5)) * vec2(1.15, 1.0));
    float q_v = 1.0 - vignetteAmount * 0.01 *
        smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.01 + 0.45, q_vd);
    q_c *= q_v;
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_res.a, 0.0, 1.0));
    float q_mix = masterMix * 0.01;
    vec3 q_bl = fx_blend(max(q_orig.rgb, vec3(0.0)), q_out.rgb,
                         sm_blend_mode(masterBlendMode));
    q_out.rgb = mix(q_orig.rgb, mix(q_out.rgb, q_bl, step(0.5, masterBlendMode)
                        * q_orig.a), q_mix);
    q_out.a = mix(q_orig.a, q_out.a, q_mix);
    return fx_out(q_out);
}
float sm_chan(vec4 q_c, float q_mode) {
    int q_i = int(floor(q_mode + 0.5));
    if (q_i == 1) return q_c.r; if (q_i == 2) return q_c.g;
    if (q_i == 3) return q_c.b; if (q_i == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
"""


def plugin(slug, vendor, name, category, desc, core_params, glsl, presets,
           margin=64):
    params = core_params + FINISH
    assert 50 <= len(params) <= 65, (slug, len(params))
    assert len(category) <= 32, category
    assert len(desc) <= 512, (slug, len(desc))
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), slug
    by_id = {p["id"]: p for p in params}
    default_set = {}
    for p in params:
        if p["type"] == "layerImage":
            continue
        default_set[p["id"]] = p["default"]
    out_presets = [{"id": "default", "name": "Default", "set": default_set}]
    for pname, pset in presets:
        assert pset, (slug, pname)
        for k, v in pset.items():
            assert k in by_id, (slug, pname, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle", "enum"):
                lo = p.get("min", 0)
                hi = p.get("max", len(p.get("options", [1])) - 1)
                assert lo - 1e-6 <= v <= hi + 1e-6, (slug, pname, k, v)
        pid = "".join(ch if ch.isalnum() else "-" for ch in pname.lower())
        out_presets.append({"id": pid.strip("-"), "name": pname, "set": pset})
    assert len(out_presets) == 14, (slug, len(out_presets))
    manifest = {
        "aureaPlugin": 3.1,
        "id": "community.%s.%s" % (vendor, slug),
        "version": "1.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": desc, "pt-BR": desc},
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": out_presets,
        "passes": [{"shader": "pass1.frag"}],
        "margin": margin,
    }
    folder = OUT / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    (folder / "pass1.frag").write_text(SHARED + "\n" + FINISH_GLSL + glsl,
                                       encoding="utf-8")
    print(slug, len(params), "params", len(out_presets), "presets")


# ============================ 1. NormLight ============================
NORMLIGHT_PARAMS = [
    L("normalLayer", "Normal Map Layer"),
    L("depthLayer", "Depth Map Layer"),
    L("envLayer", "Environment / HDRI Layer"),
    L("bgLayer", "Background Layer (Refraction)"),
    E("lightType", "Light Type", ["Point", "Spot", "Parallel", "Ambient"], 0),
    P("lightPos", "Light Position", [0.32, 0.28]),
    F("lightHeight", "Light Height (%)", 55, 1, 300),
    C("lightColor", "Light Color", "#FFD9A8"),
    F("lightIntensity", "Light Intensity (%)", 135, 0, 500),
    F("lightFalloff", "Light Falloff Radius (%)", 85, 5, 300),
    A("spotAngle", "Spot Cone Angle", 42),
    F("spotSoftness", "Spot Softness (%)", 55, 0, 100),
    C("ambientColor", "Ambient Color", "#33415E"),
    F("ambientIntensity", "Ambient Intensity (%)", 38, 0, 300),
    F("diffuseAmount", "Diffuse Amount (%)", 100, 0, 300),
    E("normalSource", "Normal Source",
      ["Normal Layer / Image", "From Image Relief", "From Depth Map"], 0),
    F("normalStrength", "Normal Strength (%)", 120, 0, 400),
    F("reliefBlur", "Relief Blur (px)", 2.0, 0, 24),
    B("invertNormalX", "Invert Normal X"),
    B("invertNormalY", "Invert Normal Y", True),
    B("invertNormalZ", "Invert Normal Z"),
    E("normalSwap", "Normal Channel Swap",
      ["RGB = XYZ", "RBG = XZY", "GRB = YXZ", "BGR = ZYX"], 0),
    F("depthStrength", "Depth Strength (%)", 60, 0, 300),
    F("depthScale", "Depth Scale (%)", 100, 1, 400),
    B("invertDepth", "Invert Depth"),
    E("shadingMode", "Shading Mode", ["Lambert", "Toon", "Wrapped"], 0),
    I("toonSteps", "Toon Steps", 4, 2, 12),
    F("toonSoftness", "Toon Softness (%)", 18, 0, 100),
    F("wrapAmount", "Wrap Amount (%)", 45, 0, 100),
    F("shadowAmount", "Self Shadow (%)", 35, 0, 100),
    F("specularAmount", "Specular Amount (%)", 55, 0, 400),
    C("specularColor", "Specular Color", "#FFFFFF"),
    F("roughness", "Roughness (%)", 38, 1, 100),
    F("metalness", "Metalness (%)", 12, 0, 100),
    F("fresnelAmount", "Fresnel Amount (%)", 35, 0, 300),
    F("fresnelPower", "Fresnel Power", 3.0, 0.5, 10),
    F("backlightAmount", "Backlight Amount (%)", 30, 0, 300),
    C("backlightColor", "Backlight Color", "#FFB37A"),
    F("rimAmount", "Rimlight Amount (%)", 45, 0, 300),
    C("rimColor", "Rimlight Color", "#9FD0FF"),
    F("rimWidth", "Rim Width (px)", 7, 0.5, 60),
    E("edgeMaskSource", "Edge Mask Source", ["Alpha", "Depth", "Normal Facing"], 0),
    F("reflectionAmount", "Reflection Amount (%)", 22, 0, 200),
    F("reflectionBlur", "Reflection Blur (px)", 6, 0, 60),
    F("refractionAmount", "Refraction Amount (%)", 0, 0, 200),
    F("ior", "Index of Refraction", 1.42, 1.0, 2.5),
    A("envRotation", "Environment Rotation"),
    E("viewMode", "View",
      ["Result", "Normal Map", "Depth Map", "Lighting Only", "Edge Mask"], 0),
]

NORMLIGHT_GLSL = r"""
float nl_height(vec2 q_uv) {
    if (depthLayer_connected) {
        float q_d = fx_luma(fx_straight(textureLod(depthLayer, q_uv, 0.0)).rgb);
        return (invertDepth > 0.5 ? 1.0 - q_d : q_d) * depthScale * 0.01;
    }
    vec4 q_s = fx_blur_src(q_uv, reliefBlur, 16);
    return fx_luma(fx_straight(q_s).rgb);
}
vec3 nl_normal(vec2 q_uv) {
    vec3 q_n = vec3(0.0, 0.0, 1.0);
    bool q_use_layer = normalLayer_connected && normalSource < 0.5;
    if (q_use_layer) {
        vec3 q_m = fx_straight(textureLod(normalLayer, q_uv, 0.0)).rgb * 2.0 - 1.0;
        int q_sw = int(floor(normalSwap + 0.5));
        if (q_sw == 1) q_m = q_m.xzy;
        else if (q_sw == 2) q_m = q_m.yxz;
        else if (q_sw == 3) q_m = q_m.zyx;
        q_n = q_m;
    } else {
        float q_e = max(reliefBlur, 1.0);
        vec2 q_dx = fx_uv(vec2(q_e, 0.0));
        vec2 q_dy = fx_uv(vec2(0.0, q_e));
        float q_hl = nl_height(q_uv - q_dx);
        float q_hr = nl_height(q_uv + q_dx);
        float q_ht = nl_height(q_uv - q_dy);
        float q_hb = nl_height(q_uv + q_dy);
        float q_k = normalStrength * 0.01 * 2.2;
        q_n = normalize(vec3((q_hl - q_hr) * q_k, (q_ht - q_hb) * q_k, 1.0));
        return q_n;
    }
    q_n.xy *= normalStrength * 0.01;
    if (invertNormalX > 0.5) q_n.x = -q_n.x;
    if (invertNormalY > 0.5) q_n.y = -q_n.y;
    if (invertNormalZ > 0.5) q_n.z = -q_n.z;
    return normalize(q_n + vec3(0.0, 0.0, 0.001));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec3 q_n = nl_normal(uv);
    float q_h = nl_height(uv);
    vec3 q_pos = vec3(uv, q_h * depthStrength * 0.004);
    vec3 q_lpos = vec3(lightPos, lightHeight * 0.01);
    vec3 q_to_l = q_lpos - q_pos;
    float q_dist = length(q_to_l);
    vec3 q_ldir = q_to_l / max(q_dist, 1e-4);
    int q_lt = int(floor(lightType + 0.5));
    float q_atten = 1.0;
    if (q_lt == 2) { q_ldir = normalize(vec3(lightPos - vec2(0.5), 0.85)); }
    else if (q_lt == 3) { q_atten = 0.0; }
    else {
        float q_r = max(lightFalloff * 0.01, 0.02);
        q_atten = 1.0 / (1.0 + (q_dist * q_dist) / (q_r * q_r));
        if (q_lt == 1) {
            vec3 q_axis = normalize(vec3(0.0, 0.0, -1.0) +
                vec3((vec2(0.5) - lightPos) * 0.6, 0.0));
            float q_cos = dot(-q_ldir, q_axis);
            float q_cone = cos(clamp(abs(spotAngle), 0.02, 1.55));
            float q_soft = max(spotSoftness * 0.01, 0.001) * (1.0 - q_cone);
            q_atten *= smoothstep(q_cone - q_soft, q_cone + q_soft * 0.25, q_cos);
        }
    }
    float q_ndl = dot(q_n, q_ldir);
    float q_diff;
    int q_sm = int(floor(shadingMode + 0.5));
    if (q_sm == 1) {
        float q_t = clamp(q_ndl * 0.5 + 0.5, 0.0, 1.0);
        float q_steps = max(toonSteps, 1.0);
        float q_q = floor(q_t * q_steps) / q_steps;
        float q_f = fract(q_t * q_steps);
        float q_soft = max(toonSoftness * 0.01, 0.001);
        q_diff = (q_q + smoothstep(1.0 - q_soft, 1.0, q_f) / q_steps) * 1.15;
    } else if (q_sm == 2) {
        float q_w = wrapAmount * 0.01;
        q_diff = clamp((q_ndl + q_w) / (1.0 + q_w), 0.0, 1.0);
        q_diff *= q_diff;
    } else {
        q_diff = clamp(q_ndl, 0.0, 1.0);
    }
    float q_shadow = 1.0;
    if (shadowAmount > 0.5 && q_lt != 3) {
        vec2 q_dir2 = normalize(q_ldir.xy + vec2(1e-4));
        float q_block = 0.0;
        for (int q_i = 1; q_i <= 8; ++q_i) {
            float q_t = float(q_i) / 8.0;
            float q_hh = nl_height(uv + fx_uv(q_dir2 * q_t * 42.0));
            float q_ray = q_h + q_t * q_ldir.z * 0.55;
            q_block = max(q_block, smoothstep(0.0, 0.22, q_hh - q_ray) *
                          (1.0 - q_t * 0.55));
        }
        q_shadow = 1.0 - q_block * shadowAmount * 0.01;
    }
    vec3 q_view = vec3(0.0, 0.0, 1.0);
    vec3 q_half = normalize(q_ldir + q_view);
    float q_shin = mix(220.0, 6.0, roughness * 0.01);
    float q_spec = pow(clamp(dot(q_n, q_half), 0.0, 1.0), q_shin) *
        specularAmount * 0.01 * q_atten * q_shadow;
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), fresnelPower) *
        fresnelAmount * 0.01;
    float q_edge;
    int q_em = int(floor(edgeMaskSource + 0.5));
    if (q_em == 1) {
        q_edge = clamp(abs(nl_height(uv + fx_uv(vec2(rimWidth, 0.0))) - q_h) +
                       abs(nl_height(uv + fx_uv(vec2(0.0, rimWidth))) - q_h),
                       0.0, 1.0);
    } else if (q_em == 2) {
        q_edge = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 1.6);
    } else {
        float q_blur_a = fx_blur_src(uv, rimWidth, 24).a;
        q_edge = clamp(q_orig.a - q_blur_a, 0.0, 1.0) * 2.2 +
                 pow(1.0 - clamp(q_n.z, 0.0, 1.0), 2.0) * 0.55;
    }
    q_edge = clamp(q_edge, 0.0, 1.0);
    float q_back = q_edge * clamp(-q_ndl * 0.5 + 0.5, 0.0, 1.0) *
        backlightAmount * 0.01;
    float q_rim = q_edge * rimAmount * 0.01 *
        (0.35 + 0.65 * clamp(q_ndl * 0.5 + 0.5, 0.0, 1.0));
    vec3 q_light = ambientColor.rgb * ambientIntensity * 0.01 +
        lightColor.rgb * lightIntensity * 0.01 * q_atten * q_shadow *
        q_diff * diffuseAmount * 0.01;
    vec3 q_base = q_orig.rgb;
    vec3 q_metal_tint = mix(vec3(1.0), q_base * 2.2, metalness * 0.01);
    vec3 q_col = q_base * q_light +
        specularColor.rgb * q_metal_tint * q_spec +
        backlightColor.rgb * q_back + rimColor.rgb * q_rim;
    if (reflectionAmount > 0.01) {
        vec2 q_ruv = uv + q_n.xy * 0.28;
        q_ruv = vec2(0.5) + fx_rot(q_ruv - vec2(0.5), envRotation);
        vec3 q_env;
        if (envLayer_connected) {
            q_env = fx_straight(fx_blur_tex(envLayer, q_ruv,
                        reflectionBlur, 24)).rgb;
        } else {
            float q_g = clamp(0.55 - q_n.y * 0.6 + q_n.x * 0.25, 0.0, 1.0);
            q_env = mix(vec3(0.03, 0.04, 0.07), vec3(0.75, 0.82, 0.95), q_g);
            q_env += lightColor.rgb *
                pow(clamp(dot(reflect(-q_view, q_n), q_ldir), 0.0, 1.0), 24.0);
        }
        q_col += q_env * (reflectionAmount * 0.01) *
            (0.25 + q_fres) * mix(vec3(1.0), q_base * 2.0, metalness * 0.01);
    }
    q_col += q_base * q_fres * 0.6;
    if (refractionAmount > 0.01) {
        vec2 q_off = q_n.xy * (ior - 1.0) * refractionAmount * 0.0016;
        vec3 q_bg = bgLayer_connected
            ? fx_straight(textureLod(bgLayer, uv + q_off, 0.0)).rgb
            : fx_straight(fx_src(uv + q_off)).rgb;
        q_col = mix(q_col, q_bg * (0.35 + q_light), refractionAmount * 0.005 *
                    clamp(q_orig.a, 0.0, 1.0));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_col = q_n * 0.5 + 0.5;
    else if (q_vm == 2) q_col = vec3(clamp(q_h, 0.0, 1.0));
    else if (q_vm == 3) q_col = q_light + vec3(q_spec);
    else if (q_vm == 4) q_col = vec3(q_edge);
    vec4 q_res = vec4(q_col, q_orig.a);
    if (q_vm != 0) q_res.a = max(q_orig.a, 0.001);
    return sm_finish(q_res, q_orig, uv);
}
"""

NORMLIGHT_PRESETS = [
    ("Warm Point Light", {"lightType": 0, "lightPos": [0.25, 0.2],
     "lightColor": "#FFC98A", "lightIntensity": 180, "ambientIntensity": 22,
     "specularAmount": 80, "rimAmount": 60}),
    ("Cool Spot Stage", {"lightType": 1, "lightPos": [0.5, 0.12],
     "spotAngle": 30, "lightColor": "#BFD9FF", "lightIntensity": 220,
     "ambientColor": "#10182E", "ambientIntensity": 30, "backlightAmount": 70}),
    ("Sun Parallel", {"lightType": 2, "lightPos": [0.85, 0.15],
     "lightColor": "#FFF2D8", "lightIntensity": 165, "shadowAmount": 65,
     "ambientIntensity": 45, "specularAmount": 35}),
    ("Toon Cel Shade", {"shadingMode": 1, "toonSteps": 3, "toonSoftness": 6,
     "normalStrength": 170, "specularAmount": 18, "rimAmount": 85,
     "rimColor": "#FFE9A8", "ambientIntensity": 55}),
    ("Soft Wrapped Skin", {"shadingMode": 2, "wrapAmount": 75,
     "lightColor": "#FFD7C2", "lightIntensity": 115, "roughness": 72,
     "specularAmount": 28, "fresnelAmount": 55}),
    ("Chrome Metal", {"metalness": 92, "roughness": 14, "reflectionAmount": 150,
     "diffuseAmount": 35, "specularAmount": 190, "ambientIntensity": 18,
     "normalStrength": 150}),
    ("Glass Refraction", {"refractionAmount": 130, "ior": 1.52,
     "reflectionAmount": 90, "fresnelAmount": 130, "fresnelPower": 2.2,
     "diffuseAmount": 55, "specularAmount": 160}),
    ("Neon Rim Night", {"ambientColor": "#0A0E24", "ambientIntensity": 34,
     "lightColor": "#7A5CFF", "rimAmount": 190, "rimColor": "#37E0FF",
     "backlightAmount": 120, "backlightColor": "#FF4FD8",
     "lightIntensity": 95}),
    ("Golden Backlight", {"lightPos": [0.5, 0.45], "lightHeight": 22,
     "backlightAmount": 210, "backlightColor": "#FFB04F",
     "diffuseAmount": 60, "ambientIntensity": 26, "rimAmount": 90}),
    ("Flat Ambient Only", {"lightType": 3, "ambientIntensity": 105,
     "ambientColor": "#E8ECF5", "specularAmount": 0, "rimAmount": 0,
     "backlightAmount": 0, "reflectionAmount": 0}),
    ("Deep Relief Sculpt", {"normalSource": 1, "normalStrength": 280,
     "reliefBlur": 4.5, "depthStrength": 130, "shadowAmount": 80,
     "lightIntensity": 175, "ambientIntensity": 20}),
    ("Pearl Sheen", {"roughness": 55, "metalness": 30, "fresnelAmount": 150,
     "fresnelPower": 1.6, "reflectionAmount": 85, "rimColor": "#FFD6F2",
     "lightColor": "#FFF0FA", "specularAmount": 95}),
    ("Hard Noir", {"lightPos": [0.12, 0.3], "lightHeight": 30,
     "lightFalloff": 48, "ambientIntensity": 9, "shadowAmount": 90,
     "normalStrength": 190, "gradeSaturation": 35, "gradeContrast": 128}),
]

# ========================= 2. Fractal Terrain =========================
TERRAIN_PARAMS = [
    E("terrainType", "Terrain Type",
      ["Mountain Range", "Lava Field", "Lunar Surface", "Ripple Waves",
       "Sand Dunes", "Canyon"], 0),
    F("terrainScale", "Scale (%)", 100, 10, 500),
    F("terrainHeight", "Height (%)", 100, 0, 400),
    F("roughness", "Roughness (%)", 52, 0, 100),
    I("detail", "Detail (Octaves)", 6, 1, 9),
    F("seed", "Seed", 7, 0, 999),
    P("terrainOffset", "Offset", [0.5, 0.5]),
    F("evolutionSpeed", "Evolution Speed", 0, -5, 5),
    F("ridgeAmount", "Ridge Amount (%)", 55, 0, 100),
    F("warpAmount", "Domain Warp (%)", 35, 0, 200),
    F("valleyDepth", "Valley Depth (%)", 45, 0, 100),
    F("flattenBand", "Flatten Band (%)", 0, 0, 100),
    F("flattenHeight", "Flatten Height (%)", 42, 0, 100),
    I("terraceSteps", "Terrace Steps", 0, 0, 24),
    F("seaLevel", "Sea / Lava Level (%)", 18, -20, 90),
    F("waterAmount", "Water / Lava Amount (%)", 65, 0, 100),
    C("waterColor", "Water / Lava Color", "#1D4E6B"),
    F("snowLine", "Snow Line (%)", 68, 0, 120),
    C("lowColor", "Lowland Color", "#4A5D3A"),
    C("rockColor", "Rock Color", "#6B5A4E"),
    C("peakColor", "Peak / Snow Color", "#F2F5FA"),
    F("slopeColorAmount", "Slope Coloring (%)", 70, 0, 100),
    L("textureLayer", "Texture Layer"),
    F("textureAmount", "Texture Amount (%)", 0, 0, 100),
    F("cameraHeight", "Camera Height (%)", 58, 2, 300),
    A("cameraPitch", "Camera Pitch", -14),
    A("cameraYaw", "Camera Yaw"),
    F("cameraFov", "Field of View (%)", 100, 30, 220),
    F("cameraForward", "Camera Forward (%)", 0, -200, 200),
    A("sunAngle", "Sun Angle", -38),
    F("sunElevation", "Sun Elevation (%)", 46, 2, 100),
    C("sunColor", "Sun Color", "#FFE3B3"),
    F("sunIntensity", "Sun Intensity (%)", 135, 0, 400),
    F("ambientAmount", "Ambient / Sky Light (%)", 42, 0, 200),
    F("shadowAmount", "Terrain Shadows (%)", 55, 0, 100),
    F("specularAmount", "Specular (%)", 30, 0, 300),
    F("fogAmount", "Fog Amount (%)", 38, 0, 100),
    C("fogColor", "Fog Color", "#A8BEDD"),
    F("fogStart", "Fog Start (%)", 22, 0, 100),
    F("atmosphereAmount", "Atmosphere / Haze (%)", 30, 0, 100),
    C("skyColor", "Sky Color", "#7FA8D9"),
    C("horizonColor", "Horizon Color", "#E8D9BE"),
    F("dofAmount", "Depth of Field (%)", 0, 0, 100),
    F("focusDistance", "Focus Distance (%)", 45, 0, 100),
    E("viewMode", "View", ["Result", "Height Map", "Depth", "Normals"], 0),
]

TERRAIN_GLSL = r"""
float ft_noise(vec2 q_p) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    vec2 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(mix(fx_hash(q_i), fx_hash(q_i + vec2(1.0, 0.0)), q_u.x),
               mix(fx_hash(q_i + vec2(0.0, 1.0)),
                   fx_hash(q_i + vec2(1.0, 1.0)), q_u.x), q_u.y);
}
float ft_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_a = 0.5; float q_norm = 0.0;
    mat2 q_rot = mat2(0.80, 0.60, -0.60, 0.80);
    for (int q_i = 0; q_i < 9; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_a * ft_noise(q_p);
        q_norm += q_a;
        q_p = q_rot * q_p * 2.03 + vec2(11.3, 7.1);
        q_a *= mix(0.32, 0.68, roughness * 0.01);
    }
    return q_v / max(q_norm, 1e-4);
}
float ft_height(vec2 q_p) {
    float q_t = aurea.time.x * evolutionSpeed;
    vec2 q_off = (terrainOffset - vec2(0.5)) * 14.0 + seed * 0.731;
    vec2 q_q = q_p * (terrainScale * 0.01) * 0.55 + q_off;
    vec2 q_warp = vec2(ft_fbm(q_q + vec2(3.1, 8.7), 4),
                       ft_fbm(q_q + vec2(9.2, 1.4), 4)) - 0.5;
    q_q += q_warp * warpAmount * 0.012;
    int q_type = int(floor(terrainType + 0.5));
    float q_h;
    if (q_type == 3) {
        float q_wave = sin(q_q.x * 2.4 + q_t * 2.0 +
                           ft_fbm(q_q * 0.7, 3) * 5.0) * 0.5 + 0.5;
        float q_wave2 = sin(q_q.y * 3.1 - q_t * 1.6 +
                            ft_fbm(q_q * 0.9 + 4.0, 3) * 4.0) * 0.5 + 0.5;
        q_h = q_wave * 0.62 + q_wave2 * 0.38;
        q_h = q_h * 0.55 + ft_fbm(q_q, int(detail + 0.5)) * 0.2;
    } else if (q_type == 4) {
        float q_dune = sin(q_q.x * 1.35 + ft_fbm(q_q * 0.45, 4) * 7.0);
        q_h = pow(q_dune * 0.5 + 0.5, 1.7) * 0.8 + ft_fbm(q_q * 2.0, int(detail + 0.5)) * 0.22;
    } else if (q_type == 2) {
        vec2 q_id; float q_edge;
        float q_cell = fx_voronoi(q_q * 1.15, q_id, q_edge);
        float q_crater = smoothstep(0.12, 0.42, q_cell) *
                         (1.0 - smoothstep(0.42, 0.85, q_cell));
        q_h = ft_fbm(q_q, int(detail + 0.5)) * 0.55 - q_crater * 0.38 +
              smoothstep(0.75, 0.95, q_cell) * 0.10;
    } else {
        float q_base = ft_fbm(q_q, int(detail + 0.5));
        float q_ridge = 1.0 - abs(ft_fbm(q_q * 1.35 + 5.0, int(detail + 0.5)) * 2.0 - 1.0);
        q_ridge = q_ridge * q_ridge;
        q_h = mix(q_base, q_ridge, ridgeAmount * 0.01);
        if (q_type == 1) q_h = pow(q_h, 1.35) * 0.9 +
                               ft_fbm(q_q * 3.4, 4) * 0.16;
        if (q_type == 5) {
            q_h = 0.78 - pow(1.0 - q_h, 2.4) * 0.85;
        }
        q_h = pow(clamp(q_h, 0.0, 1.2), mix(1.0, 1.9, valleyDepth * 0.01));
    }
    q_h += q_t * 0.012 * step(0.5, abs(evolutionSpeed)) *
           float(1 - int(step(2.5, terrainType) * step(terrainType, 3.5)));
    if (flattenBand > 0.5) {
        float q_fh = flattenHeight * 0.01;
        float q_band = flattenBand * 0.01 * 0.30;
        q_h = mix(q_h, q_fh, smoothstep(q_band, 0.0, abs(q_h - q_fh)));
    }
    if (terraceSteps > 0) {
        float q_steps = float(terraceSteps);
        float q_q = floor(clamp(q_h, 0.0, 1.0) * q_steps) / q_steps;
        q_h = mix(q_h, q_q + 0.5 / q_steps, 0.82);
    }
    return q_h * terrainHeight * 0.01 * 1.55;
}
vec3 ft_normal(vec2 q_p, float q_h) {
    float q_e = 0.045;
    float q_hx = ft_height(q_p + vec2(q_e, 0.0));
    float q_hz = ft_height(q_p + vec2(0.0, q_e));
    return normalize(vec3(q_h - q_hx, q_e, q_h - q_hz));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_ndc = vec2((uv.x - 0.5) * 2.0 * q_aspect, (0.5 - uv.y) * 2.0);
    float q_fov = cameraFov * 0.01;
    vec3 q_cam = vec3(0.0, cameraHeight * 0.01 * 1.9,
                      -cameraForward * 0.01 * 3.0);
    vec3 q_dir = normalize(vec3(q_ndc.x * q_fov, q_ndc.y * q_fov - 0.42, 1.35));
    float q_pitch = cameraPitch;
    q_dir = vec3(q_dir.x,
                 cos(q_pitch) * q_dir.y - sin(q_pitch) * q_dir.z,
                 sin(q_pitch) * q_dir.y + cos(q_pitch) * q_dir.z);
    q_dir = vec3(cos(cameraYaw) * q_dir.x + sin(cameraYaw) * q_dir.z,
                 q_dir.y,
                 -sin(cameraYaw) * q_dir.x + cos(cameraYaw) * q_dir.z);
    q_dir = normalize(q_dir);
    vec3 q_sun = normalize(vec3(sin(sunAngle),
                                sunElevation * 0.01 * 1.3 + 0.08,
                                -cos(sunAngle) * 0.55));
    float q_t = 0.35;
    float q_dt = 0.16;
    float q_prev_d = 1.0;
    float q_prev_t = q_t;
    bool q_hit = false;
    float q_sea = seaLevel * 0.01 * terrainHeight * 0.01 * 1.55;
    for (int q_i = 0; q_i < 56; ++q_i) {
        vec3 q_pos = q_cam + q_dir * q_t;
        float q_ground = max(ft_height(q_pos.xz), q_sea);
        float q_d = q_pos.y - q_ground;
        if (q_d < 0.0) {
            float q_lo = q_prev_t; float q_hi = q_t;
            for (int q_j = 0; q_j < 6; ++q_j) {
                float q_mid = (q_lo + q_hi) * 0.5;
                vec3 q_mp = q_cam + q_dir * q_mid;
                if (q_mp.y - max(ft_height(q_mp.xz), q_sea) < 0.0) q_hi = q_mid;
                else q_lo = q_mid;
            }
            q_t = (q_lo + q_hi) * 0.5;
            q_hit = true;
            break;
        }
        q_prev_d = q_d; q_prev_t = q_t;
        q_t += max(q_d * 0.55, q_dt);
        q_dt *= 1.055;
        if (q_t > 42.0) break;
    }
    vec3 q_col;
    float q_depth = clamp(q_t / 30.0, 0.0, 1.0);
    if (!q_hit || q_dir.y > 0.30) {
        float q_sky_t = clamp(uv.y * 1.25 - 0.08, 0.0, 1.0);
        q_col = mix(horizonColor.rgb, skyColor.rgb, pow(q_sky_t, 0.72));
        float q_sun_amt = pow(clamp(dot(q_dir, q_sun), 0.0, 1.0), 260.0);
        float q_halo = pow(clamp(dot(q_dir, q_sun), 0.0, 1.0), 7.0);
        q_col += sunColor.rgb * (q_sun_amt * 2.4 + q_halo * 0.34) *
                 sunIntensity * 0.01;
        q_col = mix(q_col, fogColor.rgb, atmosphereAmount * 0.01 *
                    (1.0 - q_sky_t) * 0.75);
        if (!q_hit) {
            vec4 q_res = vec4(q_col, max(q_orig.a, 0.001));
            int q_vm0 = int(floor(viewMode + 0.5));
            if (q_vm0 == 1) q_res.rgb = vec3(0.0);
            else if (q_vm0 == 2) q_res.rgb = vec3(1.0);
            else if (q_vm0 == 3) q_res.rgb = vec3(0.5, 0.5, 1.0);
            return sm_finish(q_res, q_orig, uv);
        }
    }
    vec3 q_pos = q_cam + q_dir * q_t;
    float q_h = ft_height(q_pos.xz);
    bool q_is_sea = q_h < q_sea && waterAmount > 0.5;
    vec3 q_n = q_is_sea ? vec3(0.0, 1.0, 0.0) : ft_normal(q_pos.xz, q_h);
    if (q_is_sea) {
        float q_rip = ft_noise(q_pos.xz * 6.0 +
                               aurea.time.x * evolutionSpeed * 1.7);
        q_n = normalize(vec3((q_rip - 0.5) * 0.16, 1.0,
                             (ft_noise(q_pos.xz * 6.0 + 9.0) - 0.5) * 0.16));
    }
    float q_hn = clamp(q_h / max(terrainHeight * 0.01 * 1.55, 0.01), 0.0, 1.0);
    float q_slope = 1.0 - clamp(q_n.y, 0.0, 1.0);
    vec3 q_albedo = mix(lowColor.rgb, rockColor.rgb,
                        smoothstep(0.22, 0.62, q_hn));
    q_albedo = mix(q_albedo, rockColor.rgb * 0.82,
                   q_slope * slopeColorAmount * 0.01 * 1.7);
    float q_snow = smoothstep(snowLine * 0.01, snowLine * 0.01 + 0.13, q_hn) *
                   (1.0 - smoothstep(0.34, 0.62, q_slope));
    q_albedo = mix(q_albedo, peakColor.rgb, clamp(q_snow, 0.0, 1.0));
    int q_type = int(floor(terrainType + 0.5));
    if (q_type == 1) {
        float q_glow = smoothstep(0.30, 0.02, q_hn);
        q_albedo = mix(q_albedo, vec3(0.16, 0.10, 0.09), 0.72);
        q_albedo += vec3(1.15, 0.34, 0.05) * q_glow * 1.5;
    }
    if (textureLayer_connected && textureAmount > 0.5) {
        vec2 q_tuv = fract(q_pos.xz * 0.16);
        vec3 q_tex = fx_straight(textureLod(textureLayer, q_tuv, 0.0)).rgb;
        q_albedo = mix(q_albedo, q_tex, textureAmount * 0.01);
    }
    float q_shadow = 1.0;
    if (shadowAmount > 0.5 && !q_is_sea) {
        float q_block = 0.0;
        for (int q_i = 1; q_i <= 8; ++q_i) {
            float q_s = float(q_i) * 0.30;
            vec3 q_sp = q_pos + q_sun * q_s;
            float q_sh = ft_height(q_sp.xz);
            q_block = max(q_block,
                smoothstep(0.0, 0.30, q_sh - q_sp.y) * (1.0 - float(q_i) / 11.0));
        }
        q_shadow = 1.0 - q_block * shadowAmount * 0.01;
    }
    float q_diff = clamp(dot(q_n, q_sun), 0.0, 1.0);
    vec3 q_light = skyColor.rgb * ambientAmount * 0.01 *
                       (0.45 + 0.55 * clamp(q_n.y, 0.0, 1.0)) +
                   sunColor.rgb * sunIntensity * 0.01 * q_diff * q_shadow;
    q_col = q_albedo * q_light;
    vec3 q_half = normalize(q_sun - q_dir);
    float q_spec = pow(clamp(dot(q_n, q_half), 0.0, 1.0),
                       q_is_sea ? 140.0 : 34.0) * specularAmount * 0.01;
    q_col += sunColor.rgb * q_spec * q_shadow;
    if (q_is_sea) {
        float q_fres = pow(1.0 - clamp(dot(-q_dir, q_n), 0.0, 1.0), 3.0);
        vec3 q_sea_col = waterColor.rgb * (0.30 + q_light) +
            mix(waterColor.rgb, skyColor.rgb, q_fres * 0.8);
        if (q_type == 1) q_sea_col = vec3(1.25, 0.38, 0.06) *
            (0.8 + 0.5 * ft_noise(q_pos.xz * 3.0));
        q_col = mix(q_col, q_sea_col, waterAmount * 0.01);
    }
    float q_fog = fogAmount * 0.01 *
        smoothstep(fogStart * 0.01, 1.0, q_depth);
    q_fog += atmosphereAmount * 0.01 * q_depth * 0.35;
    q_col = mix(q_col, fogColor.rgb * (0.65 + 0.35 * q_diff),
                clamp(q_fog, 0.0, 0.96));
    if (dofAmount > 0.5) {
        float q_coc = abs(q_depth - focusDistance * 0.01) * dofAmount * 0.01;
        vec4 q_blur = fx_blur_src(uv, q_coc * 26.0, 24);
        q_col = mix(q_col, fx_straight(q_blur).rgb, clamp(q_coc, 0.0, 0.65));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_col = vec3(q_hn);
    else if (q_vm == 2) q_col = vec3(1.0 - q_depth);
    else if (q_vm == 3) q_col = q_n * 0.5 + 0.5;
    return sm_finish(vec4(q_col, max(q_orig.a, 0.001)), q_orig, uv);
}
"""

TERRAIN_PRESETS = [
    ("Alpine Vista", {"terrainHeight": 135, "snowLine": 52, "fogAmount": 48,
     "sunAngle": -55, "cameraHeight": 72, "ridgeAmount": 78}),
    ("Cooled Lava Field", {"terrainType": 1, "lowColor": "#2A201C",
     "rockColor": "#17130F", "peakColor": "#4A3A30", "seaLevel": 26,
     "waterColor": "#FF5A1A", "skyColor": "#3A2E33", "fogColor": "#5A4038",
     "sunColor": "#FF9A5C", "atmosphereAmount": 55}),
    ("Lunar Surface", {"terrainType": 2, "lowColor": "#8A8D94",
     "rockColor": "#5E6168", "peakColor": "#C9CCD4", "seaLevel": -10,
     "waterAmount": 0, "skyColor": "#05070D", "horizonColor": "#11151F",
     "fogAmount": 0, "atmosphereAmount": 0, "ambientAmount": 12,
     "sunIntensity": 190}),
    ("Moving Ripple Waves", {"terrainType": 3, "evolutionSpeed": 0.7,
     "lowColor": "#1C4E66", "rockColor": "#2E7FA3", "peakColor": "#D9F2F7",
     "seaLevel": 8, "waterAmount": 85, "specularAmount": 120,
     "terrainHeight": 62}),
    ("Sahara Dunes", {"terrainType": 4, "lowColor": "#C99A5B",
     "rockColor": "#A87B42", "peakColor": "#F0D29A", "seaLevel": -5,
     "waterAmount": 0, "skyColor": "#8FC3E8", "horizonColor": "#F5DDB0",
     "sunElevation": 30, "fogColor": "#E8CF9F"}),
    ("Grand Canyon", {"terrainType": 5, "lowColor": "#8A5A3C",
     "rockColor": "#B0784C", "peakColor": "#D9A877", "terraceSteps": 9,
     "seaLevel": 4, "cameraHeight": 88, "sunAngle": 48}),
    ("Fog Valley", {"fogAmount": 82, "fogStart": 6, "atmosphereAmount": 70,
     "cameraHeight": 40, "sunElevation": 24, "ambientAmount": 58,
     "flattenBand": 45, "flattenHeight": 30}),
    ("Terraced Plateaus", {"terraceSteps": 12, "flattenBand": 30,
     "terrainHeight": 120, "ridgeAmount": 25, "lowColor": "#5D7042",
     "snowLine": 95}),
    ("Sunset Ridge", {"sunAngle": 12, "sunElevation": 12,
     "sunColor": "#FF8F4D", "skyColor": "#4A5A96", "horizonColor": "#FFB37A",
     "fogColor": "#C98A7A", "shadowAmount": 85, "ambientAmount": 26}),
    ("Arctic Coast", {"snowLine": 30, "lowColor": "#9FB4C4",
     "rockColor": "#6E8296", "peakColor": "#FFFFFF", "seaLevel": 30,
     "waterColor": "#2A5A78", "fogAmount": 55, "skyColor": "#B9CFE8"}),
    ("Low Orbit Survey", {"cameraHeight": 190, "cameraPitch": -52,
     "terrainScale": 65, "fogAmount": 18, "detail": 8, "viewMode": 0}),
    ("Height Map Export", {"viewMode": 1, "fogAmount": 0,
     "atmosphereAmount": 0, "gradeSaturation": 0}),
    ("Volcanic Island", {"terrainType": 1, "seaLevel": 34,
     "waterAmount": 90, "waterColor": "#1E5A74", "terrainHeight": 150,
     "cameraHeight": 80, "snowLine": 110, "peakColor": "#3A3230"}),
]

# =========================== 3. Vortex Sort ===========================
VORTEX_PARAMS = [
    P("center", "Center", [0.5, 0.5]),
    F("twist", "Twist (%)", 62, -200, 200),
    F("radialAmount", "Radial Sorting (%)", 38, 0, 100),
    E("direction", "Direction", ["Counter-Clockwise", "Clockwise"], 0),
    E("sortKey", "Sort By",
      ["Luminance", "Hue", "Saturation", "Red", "Green", "Blue", "Alpha"], 0),
    F("thresholdLow", "Threshold Low (%)", 8, 0, 100),
    F("thresholdHigh", "Threshold High (%)", 92, 0, 100),
    F("sortSpan", "Sort Span (px)", 150, 4, 900),
    F("sortAmount", "Sort Amount (%)", 92, 0, 100),
    B("reverseSort", "Reverse Sort Order"),
    F("blockSize", "Block Size (px)", 1, 1, 64),
    E("blockShape", "Block Shape", ["Square", "Wide", "Tall", "Diamond"], 0),
    F("spiralTightness", "Spiral Tightness (%)", 45, 0, 200),
    F("innerRadius", "Inner Radius (%)", 0, 0, 100),
    F("outerRadius", "Outer Radius (%)", 100, 5, 200),
    F("radiusFalloff", "Radius Falloff (%)", 35, 0, 100),
    L("maskLayer", "Sort Order / Mask Layer"),
    F("maskAmount", "Mask Layer Amount (%)", 0, 0, 100),
    E("maskChannel", "Mask Channel",
      ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    B("invertMask", "Invert Mask"),
    E("quality", "Quality (Samples)",
      ["12 Samples", "16 Samples", "20 Samples", "24 Samples"], 2),
    F("edgeSoftness", "Threshold Softness (%)", 12, 0, 100),
    F("animateSpeed", "Animation Speed", 0, -5, 5),
    F("phase", "Phase (%)", 0, 0, 100),
    F("channelShift", "Channel Shift (px)", 0, 0, 60),
    F("streakGlow", "Streak Glow (%)", 0, 0, 200),
    B("preserveAlpha", "Preserve Alpha", True),
    F("centerPull", "Center Pull (%)", 0, -100, 100),
    F("noiseBreakup", "Noise Breakup (%)", 12, 0, 100),
    F("seed", "Seed", 3, 0, 999),
    E("edgeMode", "Edge Mode", ["Transparent", "Extend", "Wrap", "Mirror"], 1),
    E("viewMode", "View", ["Result", "Sort Key", "Mask"], 0),
    F("preBlur", "Pre-Blur (px)", 0, 0, 24),
    F("postSharpen", "Post Sharpen (%)", 0, 0, 200),
    F("colorizeAmount", "Colorize Sorted (%)", 0, 0, 100),
    C("colorizeColor", "Colorize Color", "#FF7A3C"),
    F("alphaThreshold", "Alpha Threshold (%)", 0, 0, 100),
]

VORTEX_GLSL = r"""
float vs_key(vec4 q_c) {
    int q_k = int(floor(sortKey + 0.5));
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    if (q_k == 1) return fx_rgb2hsv(q_rgb).x;
    if (q_k == 2) return fx_rgb2hsv(q_rgb).y;
    if (q_k == 3) return q_rgb.r;
    if (q_k == 4) return q_rgb.g;
    if (q_k == 5) return q_rgb.b;
    if (q_k == 6) return q_c.a;
    return fx_luma(q_rgb);
}
vec2 vs_edge(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cpx = fx_px(center);
    vec2 q_rel = q_px - q_cpx;
    float q_aspect_fix = aurea.region.z / max(aurea.region.w, 1.0);
    float q_rad = length(q_rel);
    float q_max_rad = max(length(aurea.region.zw) * 0.5, 1.0);
    float q_rad_n = q_rad / q_max_rad;
    vec2 q_radial = q_rel / max(q_rad, 1.0);
    float q_dir_sign = direction > 0.5 ? -1.0 : 1.0;
    vec2 q_tangent = vec2(-q_radial.y, q_radial.x) * q_dir_sign;
    float q_tw = twist * 0.01;
    vec2 q_sort_dir = normalize(q_tangent * q_tw +
        q_radial * (radialAmount * 0.01 + 0.02) + vec2(1e-5));
    float q_rot = (phase * 0.01 + aurea.time.x * animateSpeed * 0.06) *
        6.2831853 + q_rad_n * spiralTightness * 0.01 * 2.4 * q_dir_sign;
    q_sort_dir = fx_rot(q_sort_dir, q_rot * 0.22);
    float q_mask = 1.0;
    if (maskLayer_connected) {
        vec4 q_m = fx_straight(textureLod(maskLayer, uv, 0.0));
        q_mask = sm_chan(q_m, maskChannel);
        if (invertMask > 0.5) q_mask = 1.0 - q_mask;
    }
    float q_radial_mask =
        smoothstep(innerRadius * 0.01, innerRadius * 0.01 +
                   radiusFalloff * 0.01 * 0.4 + 0.001, q_rad_n) *
        (1.0 - smoothstep(outerRadius * 0.01 -
                   radiusFalloff * 0.01 * 0.4, outerRadius * 0.01 + 0.001,
                   q_rad_n));
    float q_gate = mix(1.0, clamp(q_mask, 0.0, 1.0), maskAmount * 0.01) *
                   q_radial_mask;
    float q_block = max(blockSize, 1.0);
    vec2 q_block_px = q_px;
    if (q_block > 1.5) {
        vec2 q_cell = vec2(q_block);
        int q_bs = int(floor(blockShape + 0.5));
        if (q_bs == 1) q_cell = vec2(q_block * 2.2, q_block * 0.6);
        else if (q_bs == 2) q_cell = vec2(q_block * 0.6, q_block * 2.2);
        else if (q_bs == 3) q_cell = vec2(q_block * 1.4);
        q_block_px = (floor(q_px / q_cell) + 0.5) * q_cell;
        if (q_bs == 3) {
            vec2 q_off = q_px - q_block_px;
            q_block_px += vec2(sign(q_off.x) * abs(q_off.y),
                               sign(q_off.y) * abs(q_off.x)) * 0.18;
        }
    }
    vec2 q_base_uv = fx_uv(q_block_px);
    int q_n = 12 + int(floor(quality + 0.5)) * 4;
    float q_span = sortSpan * (0.35 + 0.65 * q_gate);
    float q_noise = fx_hash(floor(q_px / max(q_block, 1.0)) + seed * 13.7);
    q_span *= 1.0 + (q_noise - 0.5) * noiseBreakup * 0.01 * 1.4;
    vec4 q_cols[24];
    float q_keys[24];
    float q_inrange[24];
    float q_lo = min(thresholdLow, thresholdHigh) * 0.01;
    float q_hi = max(thresholdLow, thresholdHigh) * 0.01;
    float q_soft = max(edgeSoftness * 0.01, 0.001);
    int q_center_idx = q_n / 2;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) - float(q_center_idx)) /
                    max(float(q_n - 1), 1.0);
        vec2 q_off_px = q_sort_dir * q_t * q_span +
            q_radial * centerPull * 0.01 * q_t * 60.0;
        vec2 q_suv = vs_edge(q_base_uv + fx_uv(q_off_px));
        vec4 q_s = fx_straight(fx_src(q_suv));
        q_cols[q_i] = q_s;
        float q_k = vs_key(q_s);
        if (maskLayer_connected && maskAmount > 0.5) {
            vec4 q_m = fx_straight(textureLod(maskLayer, q_suv, 0.0));
            q_k = mix(q_k, sm_chan(q_m, maskChannel), maskAmount * 0.01);
        }
        q_keys[q_i] = reverseSort > 0.5 ? 1.0 - q_k : q_k;
        q_inrange[q_i] = smoothstep(q_lo - q_soft, q_lo + q_soft, q_k) *
                         (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_k));
    }
    float q_center_key = q_keys[q_center_idx];
    float q_center_gate = q_inrange[q_center_idx];
    int q_rank = 0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        if (q_keys[q_i] < q_center_key ||
            (abs(q_keys[q_i] - q_center_key) < 1e-6 && q_i < q_center_idx))
            q_rank += 1;
    }
    vec4 q_sorted = q_orig;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        int q_r = 0;
        for (int q_j = 0; q_j < 24; ++q_j) {
            if (q_j >= q_n) break;
            if (q_keys[q_j] < q_keys[q_i] ||
                (abs(q_keys[q_j] - q_keys[q_i]) < 1e-6 && q_j < q_i))
                q_r += 1;
        }
        if (q_r == q_center_idx) q_sorted = q_cols[q_i];
    }
    float q_amt = sortAmount * 0.01 * q_gate *
        mix(0.25, 1.0, q_center_gate);
    vec4 q_res = mix(q_orig, q_sorted, clamp(q_amt, 0.0, 1.0));
    if (channelShift > 0.5) {
        vec2 q_sh = fx_uv(q_sort_dir * channelShift);
        q_res.r = mix(q_res.r,
            fx_straight(fx_src(vs_edge(uv + q_sh))).r, q_amt * 0.8);
        q_res.b = mix(q_res.b,
            fx_straight(fx_src(vs_edge(uv - q_sh))).b, q_amt * 0.8);
    }
    if (streakGlow > 0.5) {
        vec4 q_blur = fx_blur_src(uv, 18.0, 24);
        q_res.rgb += fx_straight(q_blur).rgb * streakGlow * 0.01 * q_amt *
                     smoothstep(0.45, 1.0, fx_luma(q_res.rgb));
    }
    if (preBlur > 0.5) {
        vec3 q_pb = fx_straight(fx_blur_src(uv, preBlur, 24)).rgb;
        q_res.rgb = mix(q_res.rgb, q_pb, clamp(preBlur / 14.0, 0.0, 0.75) * q_amt);
    }
    if (postSharpen > 0.5) {
        vec3 q_pb2 = fx_straight(fx_blur_src(uv, 2.4, 16)).rgb;
        q_res.rgb += (q_res.rgb - q_pb2) * postSharpen * 0.01 * 0.8;
    }
    if (colorizeAmount > 0.5) {
        float q_ck = vs_key(q_res);
        vec3 q_tint = mix(colorizeColor.rgb * 0.25, colorizeColor.rgb * 1.7, q_ck);
        q_res.rgb = mix(q_res.rgb, q_tint * (0.35 + fx_luma(q_res.rgb)),
                        colorizeAmount * 0.01 * q_amt);
    }
    if (alphaThreshold > 0.5) {
        q_res.a *= smoothstep(alphaThreshold * 0.01,
                              alphaThreshold * 0.01 + 0.12, q_orig.a);
    }
    if (preserveAlpha > 0.5) q_res.a = q_orig.a;
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_res = vec4(vec3(vs_key(q_orig)), 1.0);
    else if (q_vm == 2) q_res = vec4(vec3(q_gate), 1.0);
    return sm_finish(q_res, q_orig, uv);
}
"""

VORTEX_PRESETS = [
    ("Gentle Swirl", {"twist": 38, "sortSpan": 85, "sortAmount": 70,
     "thresholdLow": 18, "thresholdHigh": 85}),
    ("Hard Vortex", {"twist": 150, "sortSpan": 320, "radialAmount": 12,
     "spiralTightness": 110, "quality": 3, "channelShift": 9}),
    ("Radial Burst Sort", {"twist": 8, "radialAmount": 100, "sortSpan": 260,
     "centerPull": 45, "thresholdLow": 5, "thresholdHigh": 95}),
    ("Hue Spiral", {"sortKey": 1, "twist": 95, "sortSpan": 210,
     "thresholdLow": 0, "thresholdHigh": 100, "edgeSoftness": 4}),
    ("Highlight Streaks", {"thresholdLow": 55, "thresholdHigh": 100,
     "twist": 80, "sortSpan": 280, "streakGlow": 70, "sortAmount": 100}),
    ("Shadow Drain", {"thresholdLow": 0, "thresholdHigh": 42,
     "reverseSort": True, "twist": -90, "sortSpan": 240,
     "centerPull": -55}),
    ("Block Vortex", {"blockSize": 14, "blockShape": 0, "twist": 85,
     "sortSpan": 190, "noiseBreakup": 30}),
    ("Diamond Blocks", {"blockSize": 18, "blockShape": 3, "twist": 70,
     "sortSpan": 170, "channelShift": 6}),
    ("Ring Sort Only", {"innerRadius": 32, "outerRadius": 68,
     "radiusFalloff": 55, "twist": 110, "sortSpan": 220}),
    ("Animated Whirlpool", {"animateSpeed": 0.8, "twist": 105,
     "spiralTightness": 85, "sortSpan": 230, "phase": 20}),
    ("Saturation Swirl", {"sortKey": 2, "twist": 88, "sortSpan": 200,
     "gradeSaturation": 135}),
    ("Clockwise Drain", {"direction": 1, "twist": 120, "centerPull": -70,
     "sortSpan": 300, "spiralTightness": 70}),
    ("Subtle Texture Sort", {"sortAmount": 42, "sortSpan": 70, "twist": 45,
     "noiseBreakup": 45, "edgeSoftness": 30, "blockSize": 3}),
]

# ============================= 4. zMatte ==============================
ZMATTE_PARAMS = [
    E("screenType", "Screen Type", ["Green Screen", "Blue Screen",
      "Red Screen", "Custom Color"], 0),
    C("keyColor", "Key / Screen Color", "#1FA83C"),
    L("bgLayer", "Background Layer"),
    L("garbageLayer", "Garbage Matte Layer"),
    L("holdoutLayer", "Holdout Matte Layer"),
    F("bgSlider", "Primary Background Slider (%)", 62, 0, 100),
    F("fgSlider", "Primary Foreground Slider (%)", 18, 0, 100),
    F("matteSoftness", "Matte Softness (%)", 22, 0, 100),
    F("matteGamma", "Matte Gamma", 1.0, 0.2, 3),
    F("blackClip", "Black Clip (%)", 4, 0, 90),
    F("whiteClip", "White Clip (%)", 96, 10, 100),
    B("secondaryEnable", "Enable Secondary Matte"),
    F("secondaryBg", "Secondary Background Slider (%)", 45, 0, 100),
    F("secondaryFg", "Secondary Foreground Slider (%)", 8, 0, 100),
    E("secondaryCombine", "Secondary Combine",
      ["Maximum (Fat)", "Minimum (Skinny)", "Average", "Multiply"], 0),
    F("secondaryAmount", "Secondary Amount (%)", 70, 0, 100),
    F("deartifactAmount", "DeArtifact Amount (%)", 35, 0, 100),
    F("deartifactRadius", "DeArtifact Radius (px)", 3, 0, 24),
    F("screenSmoother", "Screen Smoother (%)", 30, 0, 100),
    F("spillAmount", "Spill Suppression (%)", 85, 0, 100),
    E("spillMode", "Spill Mode",
      ["Limit to Average", "Limit to Max", "Desaturate", "Replace Color"], 0),
    C("spillReplaceColor", "Spill Replacement Color", "#8A7A66"),
    F("spillEdgeOnly", "Spill Edge Only (%)", 35, 0, 100),
    F("edgeShrink", "Matte Shrink / Grow (px)", 0, -24, 24),
    F("matteBlur", "Matte Blur (px)", 1.2, 0, 32),
    F("matteWrapAmount", "Matte Wrap (%)", 25, 0, 100),
    F("edgeBlurAmount", "Edge Blur (%)", 25, 0, 100),
    F("edgeBlurRadius", "Edge Blur Radius (px)", 4, 0, 40),
    F("lightWrapAmount", "Light Wrap Amount (%)", 35, 0, 200),
    F("lightWrapWidth", "Light Wrap Width (px)", 14, 1, 80),
    F("lightWrapSaturation", "Light Wrap Saturation (%)", 90, 0, 200),
    F("edgeBrightness", "Edge Color: Brightness (%)", 100, 0, 300),
    F("edgeSaturation", "Edge Color: Saturation (%)", 92, 0, 300),
    F("fgBrightness", "Foreground Brightness (%)", 100, 0, 300),
    F("fgContrast", "Foreground Contrast (%)", 100, 0, 300),
    F("fgSaturation", "Foreground Saturation (%)", 100, 0, 300),
    F("garbageAmount", "Garbage Matte Amount (%)", 100, 0, 100),
    F("holdoutAmount", "Holdout Amount (%)", 100, 0, 100),
    B("invertMatte", "Invert Matte"),
    E("viewMode", "View",
      ["Composite", "Matte", "Foreground Only", "Spill Map", "Edge"], 0),
]

ZMATTE_GLSL = r"""
vec3 zm_screen_rgb() {
    int q_t = int(floor(screenType + 0.5));
    if (q_t == 1) return vec3(0.05, 0.25, 0.95);
    if (q_t == 2) return vec3(0.95, 0.12, 0.08);
    if (q_t == 3) return max(keyColor.rgb, vec3(0.001));
    return vec3(0.08, 0.85, 0.18);
}
float zm_dominance(vec3 q_c) {
    vec3 q_s = zm_screen_rgb();
    int q_t = int(floor(screenType + 0.5));
    if (q_t == 0) return q_c.g - max(q_c.r, q_c.b);
    if (q_t == 1) return q_c.b - max(q_c.r, q_c.g);
    if (q_t == 2) return q_c.r - max(q_c.g, q_c.b);
    vec3 q_sn = normalize(q_s);
    float q_along = dot(q_c, q_sn);
    vec3 q_perp = q_c - q_sn * q_along;
    return q_along - length(q_perp) * 1.35;
}
float zm_alpha_from(float q_dom, float q_bg, float q_fg) {
    float q_lo = q_fg * 0.01 * 0.55 - 0.06;
    float q_hi = q_bg * 0.01 * 0.62;
    float q_soft = matteSoftness * 0.01 * 0.16;
    float q_a = 1.0 - smoothstep(q_lo - q_soft, q_hi + q_soft, q_dom);
    return clamp(q_a, 0.0, 1.0);
}
vec3 zm_clean(vec2 q_uv) {
    vec3 q_c = fx_straight(fx_src(q_uv)).rgb;
    if (deartifactAmount > 0.5 || screenSmoother > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(q_uv,
            max(deartifactRadius, 0.5), 24)).rgb;
        float q_dom = zm_dominance(q_c);
        float q_screen_w = smoothstep(-0.02, 0.30, q_dom);
        float q_amt = clamp(deartifactAmount * 0.01 * 0.75 +
                            screenSmoother * 0.01 * q_screen_w, 0.0, 0.92);
        q_c = mix(q_c, q_blur, q_amt * (0.35 + 0.65 * q_screen_w));
    }
    return q_c;
}
float zm_matte(vec2 q_uv) {
    vec3 q_c = zm_clean(q_uv);
    float q_dom = zm_dominance(q_c);
    float q_a = zm_alpha_from(q_dom, bgSlider, fgSlider);
    if (secondaryEnable > 0.5) {
        float q_a2 = zm_alpha_from(q_dom, secondaryBg, secondaryFg);
        int q_cm = int(floor(secondaryCombine + 0.5));
        float q_comb = q_a;
        if (q_cm == 0) q_comb = max(q_a, q_a2);
        else if (q_cm == 1) q_comb = min(q_a, q_a2);
        else if (q_cm == 2) q_comb = (q_a + q_a2) * 0.5;
        else q_comb = q_a * q_a2;
        q_a = mix(q_a, q_comb, secondaryAmount * 0.01);
    }
    float q_bc = blackClip * 0.01;
    float q_wc = max(whiteClip * 0.01, q_bc + 0.01);
    q_a = clamp((q_a - q_bc) / (q_wc - q_bc), 0.0, 1.0);
    q_a = pow(q_a, matteGamma);
    if (garbageLayer_connected) {
        float q_g = fx_straight(textureLod(garbageLayer, q_uv, 0.0)).a;
        q_a *= mix(1.0, q_g, garbageAmount * 0.01);
    }
    if (holdoutLayer_connected) {
        float q_h = fx_straight(textureLod(holdoutLayer, q_uv, 0.0)).a;
        q_a = max(q_a, q_h * holdoutAmount * 0.01);
    }
    return invertMatte > 0.5 ? 1.0 - q_a : q_a;
}
vec3 zm_despill(vec3 q_c, float q_edge_w) {
    int q_t = int(floor(screenType + 0.5));
    float q_amt = spillAmount * 0.01 *
        mix(1.0, q_edge_w, spillEdgeOnly * 0.01);
    if (q_amt < 0.003) return q_c;
    int q_mode = int(floor(spillMode + 0.5));
    vec3 q_out = q_c;
    float q_lim;
    if (q_t == 1) {
        q_lim = q_mode == 1 ? max(q_c.r, q_c.g) : (q_c.r + q_c.g) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.b - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.b = mix(q_c.b, min(q_c.b, q_lim), q_amt);
    } else if (q_t == 2) {
        q_lim = q_mode == 1 ? max(q_c.g, q_c.b) : (q_c.g + q_c.b) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.r - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.r = mix(q_c.r, min(q_c.r, q_lim), q_amt);
    } else {
        q_lim = q_mode == 1 ? max(q_c.r, q_c.b) : (q_c.r + q_c.b) * 0.5;
        if (q_mode == 3) q_out = mix(q_c, spillReplaceColor.rgb,
            clamp((q_c.g - q_lim) * 2.4, 0.0, 1.0) * q_amt);
        else q_out.g = mix(q_c.g, min(q_c.g, q_lim), q_amt);
    }
    if (q_mode == 2) {
        float q_spill = clamp(zm_dominance(q_c) * 2.2, 0.0, 1.0);
        q_out = sm_sat(q_out, 1.0 - q_spill * q_amt * 0.85);
    }
    return max(q_out, vec3(0.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_a = zm_matte(uv);
    if (abs(edgeShrink) > 0.05 || matteBlur > 0.05) {
        float q_r = max(abs(edgeShrink), matteBlur);
        float q_min_a = 1.0; float q_max_a = 0.0; float q_sum = 0.0;
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_ang = float(q_i) * 0.5235988;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r);
            float q_s = zm_matte(uv + q_off);
            q_min_a = min(q_min_a, q_s);
            q_max_a = max(q_max_a, q_s);
            q_sum += q_s;
        }
        float q_blurred = q_sum / 12.0;
        q_a = mix(q_a, q_blurred, clamp(matteBlur / 6.0, 0.0, 0.85));
        if (edgeShrink > 0.05)
            q_a = mix(q_a, q_min_a, clamp(edgeShrink / 8.0, 0.0, 1.0));
        else if (edgeShrink < -0.05)
            q_a = mix(q_a, q_max_a, clamp(-edgeShrink / 8.0, 0.0, 1.0));
    }
    float q_wrap_a = q_a;
    if (matteWrapAmount > 0.5) {
        float q_wide = zm_matte(uv + fx_uv(vec2(matteBlur + 3.0, 0.0))) * 0.25 +
            zm_matte(uv - fx_uv(vec2(matteBlur + 3.0, 0.0))) * 0.25 +
            zm_matte(uv + fx_uv(vec2(0.0, matteBlur + 3.0))) * 0.25 +
            zm_matte(uv - fx_uv(vec2(0.0, matteBlur + 3.0))) * 0.25;
        q_wrap_a = mix(q_a, max(q_a, q_wide), matteWrapAmount * 0.01);
    }
    vec3 q_fg = zm_clean(uv);
    float q_edge_w = clamp(1.0 - abs(q_a * 2.0 - 1.0), 0.0, 1.0);
    q_edge_w = max(q_edge_w, clamp(q_wrap_a - q_a, 0.0, 1.0) * 1.6);
    q_fg = zm_despill(q_fg, q_edge_w);
    q_fg *= fgBrightness * 0.01;
    q_fg = max((q_fg - 0.18) * (fgContrast * 0.01) + 0.18, vec3(0.0));
    q_fg = sm_sat(q_fg, fgSaturation * 0.01);
    vec3 q_edge_col = sm_sat(q_fg, edgeSaturation * 0.01) *
                      edgeBrightness * 0.01;
    q_fg = mix(q_fg, q_edge_col, q_edge_w);
    if (edgeBlurAmount > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(uv,
            max(edgeBlurRadius, 0.5), 24)).rgb;
        q_blur = zm_despill(q_blur, 1.0);
        q_fg = mix(q_fg, q_blur, q_edge_w * edgeBlurAmount * 0.01);
    }
    vec3 q_bg = vec3(0.0);
    float q_bg_a = 0.0;
    if (bgLayer_connected) {
        vec4 q_b = fx_straight(textureLod(bgLayer, uv, 0.0));
        q_bg = q_b.rgb; q_bg_a = q_b.a;
    }
    if (lightWrapAmount > 0.5 && bgLayer_connected) {
        vec3 q_bg_blur = fx_straight(fx_blur_tex(bgLayer, uv,
            lightWrapWidth, 32)).rgb;
        q_bg_blur = sm_sat(q_bg_blur, lightWrapSaturation * 0.01);
        float q_lw = q_edge_w * lightWrapAmount * 0.01 *
                     clamp(fx_luma(q_bg_blur) * 1.8, 0.0, 1.0);
        q_fg = q_fg + q_bg_blur * q_lw * 0.55;
    }
    int q_vm = int(floor(viewMode + 0.5));
    vec4 q_res;
    if (q_vm == 1) {
        q_res = vec4(vec3(q_a), 1.0);
    } else if (q_vm == 3) {
        float q_sp = clamp(zm_dominance(q_orig.rgb) * 2.0, 0.0, 1.0);
        q_res = vec4(vec3(q_sp, q_sp * 0.35, 0.0), 1.0);
    } else if (q_vm == 4) {
        q_res = vec4(vec3(q_edge_w), 1.0);
    } else if (q_vm == 2) {
        q_res = vec4(q_fg, q_a);
    } else if (bgLayer_connected) {
        vec3 q_comp = q_fg * q_a + q_bg * q_bg_a * (1.0 - q_a);
        float q_out_a = q_a + q_bg_a * (1.0 - q_a);
        q_res = vec4(q_comp / max(q_out_a, 1e-4), q_out_a);
    } else {
        q_res = vec4(q_fg, q_a);
    }
    return sm_finish(q_res, q_orig, uv);
}
"""

ZMATTE_PRESETS = [
    ("Clean Green Screen", {"bgSlider": 58, "fgSlider": 16,
     "spillAmount": 92, "lightWrapAmount": 30, "matteBlur": 1.0}),
    ("Blue Screen", {"screenType": 1, "keyColor": "#1A4FD8",
     "bgSlider": 60, "fgSlider": 18, "spillAmount": 88}),
    ("Fat Primary Hair", {"secondaryEnable": True, "secondaryCombine": 0,
     "secondaryBg": 38, "secondaryFg": 4, "matteSoftness": 38,
     "edgeShrink": -1.5, "lightWrapAmount": 55}),
    ("Skinny Secondary Edge", {"secondaryEnable": True,
     "secondaryCombine": 1, "secondaryBg": 72, "secondaryFg": 30,
     "edgeShrink": 2.0, "spillEdgeOnly": 80, "edgeSaturation": 70}),
    ("Compressed Footage Rescue", {"deartifactAmount": 85,
     "deartifactRadius": 6, "screenSmoother": 75, "matteBlur": 2.6,
     "matteSoftness": 34, "spillAmount": 95}),
    ("Hard Matte Graphic", {"matteSoftness": 3, "blackClip": 18,
     "whiteClip": 82, "matteBlur": 0.2, "edgeBlurAmount": 0,
     "lightWrapAmount": 0}),
    ("Soft Dream Composite", {"matteSoftness": 55, "matteBlur": 4.5,
     "edgeBlurAmount": 70, "edgeBlurRadius": 9, "lightWrapAmount": 110,
     "lightWrapWidth": 30, "fgSaturation": 112}),
    ("Heavy Spill Fix", {"spillAmount": 100, "spillMode": 2,
     "spillEdgeOnly": 15, "edgeSaturation": 55, "fgSaturation": 88,
     "deartifactAmount": 55}),
    ("Warm Replacement Spill", {"spillMode": 3, "spillReplaceColor": "#9A7B5A",
     "spillAmount": 95, "lightWrapSaturation": 120,
     "fgBrightness": 104}),
    ("Matte Check View", {"viewMode": 1, "blackClip": 8, "whiteClip": 92}),
    ("Red Screen", {"screenType": 2, "keyColor": "#D8261A",
     "bgSlider": 60, "fgSlider": 20, "spillAmount": 85}),
    ("Night Composite Match", {"fgBrightness": 82, "fgContrast": 108,
     "fgSaturation": 86, "lightWrapAmount": 70, "lightWrapWidth": 20,
     "edgeBrightness": 88}),
    ("Wrap Matte Smoke", {"matteWrapAmount": 90, "matteGamma": 0.65,
     "matteSoftness": 48, "blackClip": 0, "whiteClip": 100,
     "spillAmount": 60, "edgeBlurAmount": 55}),
]

# ============================= 5. Regrain ==============================
REGRAIN_PARAMS = [
    L("sampleLayer", "Grain Sample Layer"),
    F("amount", "Grain Amount (%)", 55, 0, 300),
    F("size", "Grain Size (px)", 1.6, 0.4, 12),
    F("grainSizeX", "Grain Size X (%)", 100, 20, 400),
    F("grainSizeY", "Grain Size Y (%)", 100, 20, 400),
    F("grainSoftness", "Grain Softness (%)", 35, 0, 100),
    F("colorAmount", "Color Grain (%)", 42, 0, 100),
    F("redAmount", "Red Channel Amount (%)", 100, 0, 200),
    F("greenAmount", "Green Channel Amount (%)", 92, 0, 200),
    F("blueAmount", "Blue Channel Amount (%)", 115, 0, 200),
    F("shadowResponse", "Shadow Response (%)", 75, 0, 200),
    F("midResponse", "Midtone Response (%)", 100, 0, 200),
    F("highlightResponse", "Highlight Response (%)", 45, 0, 200),
    F("responseGamma", "Response Gamma", 1.0, 0.3, 3),
    F("seed", "Seed", 11, 0, 999),
    F("animationRate", "Animation Rate (fps)", 24, 0, 60),
    B("freezeGrain", "Freeze Grain"),
    F("regenerateAmount", "Regenerate / Randomize (%)", 100, 0, 100),
    P("sampleOffset", "Sample Offset", [0.5, 0.5]),
    F("sampleScale", "Sample Scale (%)", 100, 10, 400),
    F("sampleExtract", "Sample Extract Radius (px)", 3, 0.5, 24),
    F("preserveDetail", "Preserve Detail (%)", 55, 0, 100),
    E("compositeMode", "Composite Mode",
      ["Add", "Overlay", "Soft Light", "Screen", "Multiply"], 0),
    B("luminanceOnly", "Luminance Only"),
    F("chromaAmount", "Chroma Grain (%)", 60, 0, 200),
    E("distribution", "Distribution",
      ["Gaussian", "Uniform", "Blue Noise", "Clumped"], 0),
    F("clumpAmount", "Clumping (%)", 30, 0, 100),
    F("streakAmount", "Streak Amount (%)", 0, 0, 100),
    A("streakAngle", "Streak Angle", 90),
    F("grainContrast", "Grain Contrast (%)", 100, 10, 300),
    F("grainBrightness", "Grain Brightness (%)", 0, -50, 50),
    B("alphaGrain", "Grain in Alpha"),
    E("viewMode", "View", ["Result", "Grain Only", "Difference"], 0),
    A("grainRotation", "Grain Rotation"),
    P("grainOffset", "Grain Offset", [0.5, 0.5]),
    F("responseSoftness", "Response Softness (%)", 40, 0, 100),
    F("highlightClip", "Highlight Grain Clip (%)", 25, 0, 100),
]

REGRAIN_GLSL = r"""
float rg_cell(vec2 q_p, float q_frame, float q_chan) {
    vec2 q_cell = floor(q_p);
    vec2 q_f = fract(q_p);
    float q_sum = 0.0; float q_wsum = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_g = vec2(float(q_x), float(q_y));
            vec2 q_pt = fx_hash2(q_cell + q_g + q_chan * 31.7 +
                                 q_frame * 7.13 + seed * 3.71);
            vec2 q_d = q_g + q_pt - q_f;
            float q_w = exp(-dot(q_d, q_d) * mix(2.2, 7.0,
                            grainSoftness * 0.01));
            float q_v = fx_hash(q_cell + q_g + q_chan * 57.3 +
                                q_frame * 11.7 + seed * 5.13);
            q_sum += q_v * q_w; q_wsum += q_w;
        }
    }
    return q_sum / max(q_wsum, 1e-4);
}
float rg_value(vec2 q_p, float q_frame, float q_chan) {
    int q_dist = int(floor(distribution + 0.5));
    float q_v;
    if (q_dist == 1) {
        q_v = fx_hash(floor(q_p) + q_chan * 41.3 + q_frame * 9.1 + seed);
    } else if (q_dist == 2) {
        vec2 q_c = floor(q_p);
        float q_b = fx_hash(q_c + q_chan * 13.1 + q_frame * 3.7 + seed);
        float q_nb = 0.0;
        q_nb += fx_hash(q_c + vec2(1.0, 0.0) + q_chan * 13.1 + q_frame * 3.7 + seed);
        q_nb += fx_hash(q_c + vec2(-1.0, 0.0) + q_chan * 13.1 + q_frame * 3.7 + seed);
        q_nb += fx_hash(q_c + vec2(0.0, 1.0) + q_chan * 13.1 + q_frame * 3.7 + seed);
        q_nb += fx_hash(q_c + vec2(0.0, -1.0) + q_chan * 13.1 + q_frame * 3.7 + seed);
        q_v = clamp(q_b * 1.7 - q_nb * 0.18, 0.0, 1.0);
    } else if (q_dist == 3) {
        float q_fine = rg_cell(q_p, q_frame, q_chan);
        float q_coarse = rg_cell(q_p * 0.32, q_frame, q_chan + 4.0);
        q_v = mix(q_fine, q_coarse, clumpAmount * 0.01 * 0.85);
    } else {
        float q_a = rg_cell(q_p, q_frame, q_chan);
        float q_b = rg_cell(q_p + 19.7, q_frame, q_chan + 2.0);
        float q_c = rg_cell(q_p + 43.1, q_frame, q_chan + 5.0);
        q_v = (q_a + q_b + q_c) / 3.0;
        q_v = clamp((q_v - 0.5) * 1.65 + 0.5, 0.0, 1.0);
    }
    return q_v - 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_frame = freezeGrain > 0.5 ? 0.0
        : floor(aurea.time.x * max(animationRate, 0.0));
    vec2 q_px = fx_px(uv);
    vec2 q_gp = q_px / max(size, 0.1);
    q_gp = vec2(q_gp.x / max(grainSizeX * 0.01, 0.05),
                q_gp.y / max(grainSizeY * 0.01, 0.05));
    if (streakAmount > 0.5) {
        vec2 q_dir = fx_dir(streakAngle);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_along = dot(q_gp, q_dir);
        float q_across = dot(q_gp, q_perp);
        q_gp = q_dir * q_along * mix(1.0, 0.14, streakAmount * 0.01) +
               q_perp * q_across;
    }
    q_gp = fx_rot(q_gp, grainRotation) + (grainOffset - vec2(0.5)) * 240.0;
    float q_mono = rg_value(q_gp, q_frame, 0.0);
    vec3 q_grain = vec3(q_mono);
    if (colorAmount > 0.5 && luminanceOnly < 0.5) {
        vec3 q_col_g = vec3(rg_value(q_gp, q_frame, 1.0),
                            rg_value(q_gp, q_frame, 2.0),
                            rg_value(q_gp, q_frame, 3.0));
        q_grain = mix(q_grain, q_col_g, colorAmount * 0.01);
    }
    if (sampleLayer_connected) {
        vec2 q_suv = sampleOffset + (uv - vec2(0.5)) /
                     max(sampleScale * 0.01, 0.05);
        vec2 q_jitter = (fx_hash2(vec2(q_frame, seed)) - 0.5) *
                        regenerateAmount * 0.01 * 0.35;
        vec3 q_plate = fx_straight(textureLod(sampleLayer,
            q_suv + q_jitter, 0.0)).rgb;
        vec3 q_plate_blur = fx_straight(fx_blur_tex(sampleLayer,
            q_suv + q_jitter, sampleExtract, 24)).rgb;
        vec3 q_extracted = (q_plate - q_plate_blur) * 2.6;
        float q_regen = regenerateAmount * 0.01;
        q_grain = mix(q_extracted, q_grain * (0.55 + abs(q_extracted) * 1.8),
                      q_regen * 0.72);
    }
    q_grain *= vec3(redAmount, greenAmount, blueAmount) * 0.01;
    float q_l = clamp(fx_luma(q_orig.rgb), 0.0, 1.0);
    float q_sh_w = pow(1.0 - q_l, 2.0);
    float q_hi_w = pow(q_l, 2.0);
    float q_mid_w = clamp(1.0 - q_sh_w - q_hi_w, 0.0, 1.0);
    float q_resp = (shadowResponse * q_sh_w + midResponse * q_mid_w +
                    highlightResponse * q_hi_w) * 0.01;
    q_resp = pow(max(q_resp, 0.0), responseGamma);
    q_resp = mix(q_resp, clamp(q_resp, 0.0, 1.0),
                 responseSoftness * 0.01 * 0.55);
    q_resp *= 1.0 - smoothstep(0.82, 1.0, q_l) * highlightClip * 0.01;
    float q_detail = 1.0;
    if (preserveDetail > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(uv, 3.0, 16)).rgb;
        float q_edge = clamp(length(q_orig.rgb - q_blur) * 3.2, 0.0, 1.0);
        q_detail = 1.0 - q_edge * preserveDetail * 0.01 * 0.65;
    }
    float q_amp = amount * 0.01 * 0.16 * q_resp * q_detail;
    q_grain = q_grain * grainContrast * 0.01 + grainBrightness * 0.002;
    if (luminanceOnly < 0.5) {
        float q_gl = fx_luma(q_grain);
        q_grain = mix(vec3(q_gl), q_grain, chromaAmount * 0.01);
    }
    vec3 q_delta = q_grain * q_amp;
    vec3 q_col;
    int q_cm = int(floor(compositeMode + 0.5));
    if (q_cm == 1) q_col = fx_blend(q_orig.rgb,
        clamp(q_orig.rgb + q_delta * 2.0, 0.0, 1.0), 4.0);
    else if (q_cm == 2) q_col = fx_blend(q_orig.rgb,
        clamp(vec3(0.5) + q_delta * 2.0, 0.0, 1.0), 5.0);
    else if (q_cm == 3) q_col = q_orig.rgb + max(q_delta, vec3(0.0));
    else if (q_cm == 4) q_col = q_orig.rgb * (1.0 + q_delta * 1.6);
    else q_col = q_orig.rgb + q_delta;
    float q_alpha = q_orig.a;
    if (alphaGrain > 0.5) q_alpha = clamp(q_alpha + q_mono * q_amp, 0.0, 1.0);
    int q_vm = int(floor(viewMode + 0.5));
    vec4 q_res = vec4(max(q_col, vec3(0.0)), q_alpha);
    if (q_vm == 1) q_res = vec4(vec3(0.5) + q_delta * 2.4, 1.0);
    else if (q_vm == 2) q_res = vec4(abs(q_delta) * 4.0, 1.0);
    return sm_finish(q_res, q_orig, uv);
}
"""

REGRAIN_PRESETS = [
    ("35mm Film Grain", {"amount": 70, "size": 1.8,
     "colorAmount": 35, "shadowResponse": 85, "highlightResponse": 38,
     "distribution": 0}),
    ("16mm Gritty", {"amount": 125, "size": 2.6,
     "clumpAmount": 55, "distribution": 3, "colorAmount": 48,
     "grainContrast": 125}),
    ("Fine Digital Sensor", {"amount": 38, "size": 1.1,
     "colorAmount": 65, "blueAmount": 145, "shadowResponse": 120,
     "highlightResponse": 22, "distribution": 1}),
    ("Mono Newsprint Grain", {"luminanceOnly": True, "amount": 85,
     "size": 2.2, "colorAmount": 0, "distribution": 2,
     "grainContrast": 135}),
    ("Shadow-Only Grain", {"shadowResponse": 165, "midResponse": 35,
     "highlightResponse": 5, "amount": 80, "responseGamma": 1.4}),
    ("Highlight Sparkle", {"shadowResponse": 15, "midResponse": 55,
     "highlightResponse": 150, "amount": 65, "size": 1.3,
     "compositeMode": 3}),
    ("Frozen Plate Grain", {"freezeGrain": True, "amount": 60,
     "regenerateAmount": 25, "size": 1.7}),
    ("Slow Boiling Grain", {"animationRate": 8, "amount": 95,
     "size": 2.4, "clumpAmount": 65, "distribution": 3}),
    ("Vertical Streak Grain", {"streakAmount": 85, "streakAngle": 0,
     "amount": 75, "size": 1.5, "colorAmount": 30}),
    ("Chroma Noise Burst", {"colorAmount": 100, "chromaAmount": 185,
     "amount": 90, "redAmount": 130, "blueAmount": 160,
     "greenAmount": 70}),
    ("Subtle Composite Match", {"amount": 30, "size": 1.4,
     "preserveDetail": 85, "shadowResponse": 70, "midResponse": 85,
     "highlightResponse": 50}),
    ("Grain Only Plate", {"viewMode": 1, "amount": 110,
     "size": 2.0, "colorAmount": 55}),
    ("Coarse Push Process", {"amount": 150, "size": 3.4,
     "grainContrast": 145, "shadowResponse": 110, "midResponse": 125,
     "gradeContrast": 118, "gradeSaturation": 82}),
]

# ============================= 6. Degrain ==============================
DEGRAIN_PARAMS = [
    F("amount", "Degrain Amount (%)", 72, 0, 100),
    F("radius", "Radius (px)", 5, 0.5, 40),
    E("noiseProfile", "Noise Profile",
      ["Film Grain", "Digital Sensor", "Compression", "Blue Channel",
       "Chroma Noise"], 0),
    F("lumaAmount", "Luma Degrain (%)", 80, 0, 100),
    F("chromaAmount", "Chroma Degrain (%)", 88, 0, 100),
    F("detailPreserve", "Detail Preserve (%)", 62, 0, 100),
    F("edgeThreshold", "Edge Threshold (%)", 34, 0, 100),
    F("redAmount", "Red Channel Amount (%)", 82, 0, 100),
    F("greenAmount", "Green Channel Amount (%)", 76, 0, 100),
    F("blueAmount", "Blue Channel Amount (%)", 92, 0, 100),
    F("shadowAmount", "Shadow Amount (%)", 90, 0, 100),
    F("midAmount", "Midtone Amount (%)", 78, 0, 100),
    F("highlightAmount", "Highlight Amount (%)", 55, 0, 100),
    F("softness", "Softness (%)", 42, 0, 100),
    E("quality", "Quality (Taps)",
      ["16 Taps", "24 Taps", "36 Taps", "48 Taps"], 2),
    F("iterations", "Strength Iterations (%)", 55, 0, 100),
    F("sharpenAfter", "Sharpen After (%)", 22, 0, 200),
    F("sharpenRadius", "Sharpen Radius (px)", 2.2, 0.5, 16),
    F("grainBackAmount", "Add Back Fine Grain (%)", 12, 0, 100),
    F("grainBackSize", "Add Back Grain Size (px)", 1.3, 0.4, 6),
    F("seed", "Seed", 5, 0, 999),
    B("animatedGrainBack", "Animated Add-Back Grain", True),
    F("blockArtifact", "Block Artifact Reduction (%)", 25, 0, 100),
    F("bandingAmount", "Debanding (%)", 20, 0, 100),
    F("skinSmooth", "Skin / Flat Area Smooth (%)", 30, 0, 100),
    F("textureProtect", "Texture Protect (%)", 55, 0, 100),
    B("alphaDegrain", "Degrain Alpha"),
    E("viewMode", "View",
      ["Result", "Removed Noise", "Detail / Edges", "Split Before-After"], 0),
    F("splitPosition", "Split Position (%)", 50, 0, 100),
    F("chromaRadiusScale", "Chroma Radius Scale (%)", 145, 20, 400),
    F("noiseFloor", "Noise Floor (%)", 6, 0, 80),
    F("maxReduction", "Max Reduction (%)", 96, 10, 100),
    F("preserveHighlights", "Preserve Highlights (%)", 35, 0, 100),
    F("preserveShadows", "Preserve Shadows (%)", 18, 0, 100),
    F("detailBoost", "Detail Boost (%)", 0, 0, 200),
    F("alphaAmount", "Alpha Amount (%)", 70, 0, 100),
]

DEGRAIN_GLSL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec3 q_center = q_orig.rgb;
    float q_l = clamp(fx_luma(q_center), 0.0, 1.0);
    float q_sh_w = pow(1.0 - q_l, 2.0);
    float q_hi_w = pow(q_l, 2.0);
    float q_mid_w = clamp(1.0 - q_sh_w - q_hi_w, 0.0, 1.0);
    float q_band = (shadowAmount * q_sh_w + midAmount * q_mid_w +
                    highlightAmount * q_hi_w) * 0.01;
    int q_profile = int(floor(noiseProfile + 0.5));
    vec3 q_chan_amt = vec3(redAmount, greenAmount, blueAmount) * 0.01;
    float q_profile_radius = 1.0;
    float q_profile_edge = 1.0;
    if (q_profile == 1) { q_chan_amt *= vec3(0.9, 0.8, 1.25); }
    else if (q_profile == 2) { q_profile_radius = 1.7; q_profile_edge = 0.7; }
    else if (q_profile == 3) { q_chan_amt *= vec3(0.45, 0.5, 1.45); }
    else if (q_profile == 4) { q_chan_amt *= vec3(1.1, 0.9, 1.2); }
    int q_taps = 16;
    int q_q = int(floor(quality + 0.5));
    if (q_q == 1) q_taps = 24; else if (q_q == 2) q_taps = 36;
    else if (q_q == 3) q_taps = 48;
    float q_r = radius * q_profile_radius *
                (0.55 + iterations * 0.01 * 0.8);
    float q_sigma_c = mix(0.035, 0.42, edgeThreshold * 0.01) *
                      q_profile_edge * (0.6 + softness * 0.01);
    vec3 q_sum = vec3(0.0);
    float q_wsum = 0.0;
    float q_alpha_sum = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323;
        vec2 q_off_px = vec2(cos(q_ang), sin(q_ang)) * q_r * sqrt(q_t);
        vec4 q_s = fx_straight(fx_src(uv + fx_uv(q_off_px)));
        float q_spatial = exp(-2.4 * q_t);
        vec3 q_diff = q_s.rgb - q_center;
        float q_color_d = dot(q_diff, q_diff);
        float q_range_w = exp(-q_color_d /
                              max(q_sigma_c * q_sigma_c, 1e-5));
        float q_w = q_spatial * mix(1.0, q_range_w,
                    detailPreserve * 0.01);
        q_sum += q_s.rgb * q_w;
        q_alpha_sum += q_s.a * q_w;
        q_wsum += q_w;
    }
    vec3 q_smooth = q_sum / max(q_wsum, 1e-4);
    float q_smooth_a = q_alpha_sum / max(q_wsum, 1e-4);
    vec3 q_detail_vec = q_center - q_smooth;
    float q_edge = clamp(length(q_detail_vec) * 4.5, 0.0, 1.0);
    float q_texture_w = 1.0 - q_edge * textureProtect * 0.01 * 0.75;
    float q_flat_w = 1.0 + (1.0 - q_edge) * skinSmooth * 0.01 * 0.45;
    float q_amt = amount * 0.01 * q_band * q_texture_w * q_flat_w;
    q_amt *= clamp(1.0 - noiseFloor * 0.01 * (1.0 - q_edge), 0.0, 1.0);
    q_amt *= 1.0 - q_hi_w * preserveHighlights * 0.01 * 0.8;
    q_amt *= 1.0 - q_sh_w * preserveShadows * 0.01 * 0.8;
    q_amt = min(q_amt, maxReduction * 0.01);
    vec3 q_chan_mix = clamp(q_chan_amt * q_amt * 1.25, 0.0, 1.0);
    vec3 q_denoised = mix(q_center, q_smooth, q_chan_mix);
    float q_luma_c = fx_luma(q_center);
    float q_luma_s = fx_luma(q_smooth);
    vec3 q_chroma_c = q_center - vec3(q_luma_c);
    vec3 q_chroma_s = q_smooth - vec3(q_luma_s);
    vec3 q_split = vec3(mix(q_luma_c, q_luma_s,
                        clamp(q_amt * lumaAmount * 0.01 * 1.3, 0.0, 1.0))) +
        mix(q_chroma_c, q_chroma_s,
            clamp(q_amt * chromaAmount * 0.01 * 1.35 *
                  clamp(chromaRadiusScale * 0.01, 0.2, 2.2), 0.0, 1.0));
    q_denoised = mix(q_denoised, q_split, 0.72);
    if (blockArtifact > 0.5) {
        vec2 q_px = fx_px(uv);
        vec2 q_block_uv = fx_uv((floor(q_px / 8.0) + 0.5) * 8.0);
        vec3 q_block = fx_straight(fx_blur_src(q_block_uv, 5.0, 16)).rgb;
        q_denoised = mix(q_denoised, q_block,
            blockArtifact * 0.01 * (1.0 - q_edge) * 0.4);
    }
    if (sharpenAfter > 0.5) {
        vec3 q_blur = fx_straight(fx_blur_src(uv, sharpenRadius, 24)).rgb;
        q_denoised += (q_denoised - q_blur) * sharpenAfter * 0.01 * 0.7 *
                      (0.35 + 0.65 * q_edge);
    }
    if (detailBoost > 0.5)
        q_denoised += q_detail_vec * detailBoost * 0.01 * q_edge;
    vec3 q_col = max(q_denoised, vec3(0.0));
    if (bandingAmount > 0.5 || grainBackAmount > 0.5) {
        float q_frame = animatedGrainBack > 0.5
            ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_gp = floor(fx_px(uv) / max(grainBackSize, 0.2));
        float q_g = fx_hash(q_gp + q_frame * 13.7 + seed * 7.9) - 0.5;
        q_col += vec3(q_g) * (grainBackAmount * 0.0016 +
                              bandingAmount * 0.00045);
    }
    float q_alpha = q_orig.a;
    if (alphaDegrain > 0.5) q_alpha = mix(q_alpha, q_smooth_a,
                                    q_amt * alphaAmount * 0.01);
    int q_vm = int(floor(viewMode + 0.5));
    vec4 q_res = vec4(q_col, q_alpha);
    if (q_vm == 1) q_res = vec4(vec3(0.5) + (q_center - q_col) * 3.0, 1.0);
    else if (q_vm == 2) q_res = vec4(vec3(q_edge), 1.0);
    else if (q_vm == 3) {
        float q_side = step(splitPosition * 0.01, uv.x);
        q_res = vec4(mix(q_center, q_col, q_side), q_orig.a);
        float q_line = smoothstep(0.0035, 0.0,
            abs(uv.x - splitPosition * 0.01));
        q_res.rgb = mix(q_res.rgb, vec3(1.0, 0.85, 0.2), q_line);
    }
    return sm_finish(q_res, q_orig, uv);
}
"""

DEGRAIN_PRESETS = [
    ("Gentle Cleanup", {"amount": 48, "radius": 3.5, "detailPreserve": 78,
     "sharpenAfter": 14, "grainBackAmount": 8}),
    ("Heavy Film Degrain", {"amount": 92, "radius": 8, "noiseProfile": 0,
     "lumaAmount": 92, "chromaAmount": 95, "iterations": 85,
     "grainBackAmount": 20}),
    ("Low Light Sensor", {"noiseProfile": 1, "amount": 88, "radius": 6.5,
     "shadowAmount": 100, "blueAmount": 100, "chromaAmount": 96,
     "detailPreserve": 55}),
    ("Blue Channel Rescue", {"noiseProfile": 3, "blueAmount": 100,
     "redAmount": 35, "greenAmount": 40, "amount": 85, "radius": 7}),
    ("Compression Artifact Fix", {"noiseProfile": 2, "blockArtifact": 85,
     "bandingAmount": 65, "amount": 80, "radius": 7.5,
     "edgeThreshold": 26}),
    ("Skin Beauty Smooth", {"skinSmooth": 88, "amount": 68, "radius": 6,
     "detailPreserve": 72, "textureProtect": 80, "sharpenAfter": 30,
     "midAmount": 92}),
    ("Chroma Noise Only", {"lumaAmount": 18, "chromaAmount": 100,
     "noiseProfile": 4, "amount": 90, "radius": 8,
     "detailPreserve": 88}),
    ("Detail Protect Max", {"detailPreserve": 100, "textureProtect": 95,
     "edgeThreshold": 18, "amount": 62, "radius": 4.5,
     "sharpenAfter": 42}),
    ("Flat Animation Clean", {"amount": 85, "radius": 9, "softness": 75,
     "detailPreserve": 45, "bandingAmount": 80, "grainBackAmount": 4}),
    ("Shadow Noise Lift", {"shadowAmount": 100, "midAmount": 55,
     "highlightAmount": 25, "amount": 90, "radius": 7,
     "gradeBrightness": 112}),
    ("Removed Noise View", {"viewMode": 1, "amount": 85, "radius": 6}),
    ("Split Compare", {"viewMode": 3, "splitPosition": 50, "amount": 82,
     "radius": 6.5}),
    ("Degrain Then Regrain", {"amount": 88, "radius": 7,
     "grainBackAmount": 55, "grainBackSize": 1.6, "sharpenAfter": 26,
     "detailPreserve": 66}),
]

# ========================== 7. 3D Composite ===========================
COMPOSITE_PARAMS = [
    L("depthLayer", "Depth Map Layer"),
    L("bgLayer", "Background Layer"),
    L("fgLayer", "Foreground Plane Layer"),
    E("depthChannel", "Depth Channel",
      ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
    F("depthNear", "Depth Near (%)", 8, 0, 100),
    F("depthFar", "Depth Far (%)", 92, 0, 100),
    F("depthGamma", "Depth Gamma", 1.0, 0.2, 3),
    B("invertDepth", "Invert Depth (White = Far)"),
    F("depthBlur", "Depth Smooth (px)", 3, 0, 40),
    F("compositeDepth", "Foreground Plane Depth (%)", 46, 0, 100),
    F("occlusionSoftness", "Occlusion Softness (%)", 18, 0, 100),
    F("edgeFeather", "Edge Feather (px)", 2.5, 0, 40),
    F("parallaxAmount", "Parallax Amount (%)", 55, 0, 300),
    P("cameraShift", "Camera Shift", [0.5, 0.5]),
    F("cameraZoom", "Camera Zoom (%)", 100, 40, 300),
    A("cameraRoll", "Camera Roll"),
    F("fogAmount", "Depth Fog Amount (%)", 32, 0, 100),
    C("fogColor", "Fog Color", "#9DB4CC"),
    F("fogStart", "Fog Start (%)", 35, 0, 100),
    F("fogEnd", "Fog End (%)", 95, 10, 100),
    F("dofAmount", "Depth of Field (%)", 38, 0, 100),
    F("focusDepth", "Focus Depth (%)", 42, 0, 100),
    F("focusRange", "Focus Range (%)", 22, 0, 100),
    F("nearBlurScale", "Near Blur Scale (%)", 115, 0, 300),
    F("farBlurScale", "Far Blur Scale (%)", 85, 0, 300),
    F("shadowAmount", "Cast Shadow Amount (%)", 38, 0, 100),
    P("shadowOffset", "Shadow Offset", [0.54, 0.58]),
    F("shadowSoftness", "Shadow Softness (px)", 14, 0, 80),
    F("lightAmount", "Depth Lighting (%)", 30, 0, 200),
    A("lightAngle", "Light Angle", -35),
    C("bgColorTop", "Backdrop Top Color", "#7E9CC4"),
    C("bgColorBottom", "Backdrop Bottom Color", "#2E3B4E"),
    F("bgParallax", "Background Parallax (%)", 25, 0, 100),
    E("blendMode", "Foreground Blend",
      ["Normal", "Add", "Screen", "Multiply", "Overlay"], 0),
    E("viewMode", "View",
      ["Composite", "Depth Map", "Occlusion", "Foreground Only"], 0),
]

COMPOSITE_GLSL = r"""
float dc_depth_raw(vec2 q_uv) {
    float q_d;
    if (depthLayer_connected) {
        q_d = sm_chan(fx_straight(textureLod(depthLayer, q_uv, 0.0)),
                      depthChannel);
    } else {
        q_d = 1.0 - fx_luma(fx_straight(fx_src(q_uv)).rgb);
    }
    if (invertDepth > 0.5) q_d = 1.0 - q_d;
    float q_lo = min(depthNear, depthFar) * 0.01;
    float q_hi = max(depthNear, depthFar) * 0.01;
    q_d = clamp((q_d - q_lo) / max(q_hi - q_lo, 0.01), 0.0, 1.0);
    return pow(q_d, depthGamma);
}
float dc_depth(vec2 q_uv) {
    if (depthBlur < 0.5) return dc_depth_raw(q_uv);
    float q_sum = dc_depth_raw(q_uv) * 2.0;
    float q_w = 2.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_ang = float(q_i) * 0.7853982;
        vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * depthBlur);
        q_sum += dc_depth_raw(q_uv + q_off);
        q_w += 1.0;
    }
    return q_sum / q_w;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_cam = (cameraShift - vec2(0.5)) * 2.0;
    vec2 q_view_uv = vec2(0.5) + fx_rot(uv - vec2(0.5), cameraRoll) /
                     max(cameraZoom * 0.01, 0.05);
    float q_depth0 = dc_depth(q_view_uv);
    vec2 q_para = q_cam * parallaxAmount * 0.01 * 0.09 *
                  (q_depth0 - 0.45);
    vec2 q_src_uv = q_view_uv + q_para;
    float q_depth = dc_depth(q_src_uv);
    vec4 q_src = fx_straight(fx_src(q_src_uv));
    float q_coc = clamp(abs(q_depth - focusDepth * 0.01) -
                        focusRange * 0.01 * 0.5, 0.0, 1.0);
    float q_blur_px = q_coc * dofAmount * 0.01 * 34.0 *
        (q_depth < focusDepth * 0.01 ? nearBlurScale : farBlurScale) * 0.01;
    if (q_blur_px > 0.6) {
        vec4 q_blurred = fx_blur_src(q_src_uv, q_blur_px, 32);
        q_src = fx_straight(q_blurred);
    }
    float q_plane = compositeDepth * 0.01;
    float q_occ_soft = max(occlusionSoftness * 0.01 * 0.35, 0.004);
    float q_behind = smoothstep(q_plane - q_occ_soft,
                                q_plane + q_occ_soft, q_depth);
    vec2 q_bg_uv = q_view_uv + q_cam * bgParallax * 0.01 * 0.05;
    vec3 q_bg;
    float q_bg_a = 1.0;
    if (bgLayer_connected) {
        vec4 q_b = fx_straight(textureLod(bgLayer, q_bg_uv, 0.0));
        q_bg = q_b.rgb; q_bg_a = q_b.a;
    } else {
        q_bg = mix(bgColorTop.rgb, bgColorBottom.rgb,
                   pow(clamp(uv.y, 0.0, 1.0), 1.25));
    }
    if (shadowAmount > 0.5) {
        vec2 q_sh_uv = q_src_uv - (shadowOffset - vec2(0.5)) * 0.22;
        float q_sh_a = fx_blur_src(q_sh_uv, max(shadowSoftness, 0.5), 24).a;
        float q_sh_d = dc_depth(q_sh_uv);
        float q_sh = q_sh_a * shadowAmount * 0.01 *
                     smoothstep(0.02, 0.4, q_depth - q_sh_d + 0.18);
        q_bg *= 1.0 - clamp(q_sh, 0.0, 0.85);
    }
    vec3 q_fg_col = q_src.rgb;
    float q_fg_a = q_src.a;
    if (fgLayer_connected) {
        vec2 q_fg_uv = q_view_uv - q_cam * parallaxAmount * 0.01 * 0.045;
        vec4 q_fg = fx_straight(textureLod(fgLayer, q_fg_uv, 0.0));
        float q_fg_w = q_fg.a * q_behind;
        float q_feather = clamp(edgeFeather / 18.0, 0.0, 0.7);
        if (q_feather > 0.02) {
            float q_blur_a = fx_blur_tex(fgLayer, q_fg_uv,
                max(edgeFeather, 0.5), 24).a;
            q_fg_w = mix(q_fg_w, q_blur_a * q_behind, q_feather);
        }
        int q_bm = int(floor(blendMode + 0.5));
        float q_fx_mode = 0.0;
        if (q_bm == 1) q_fx_mode = 1.0;
        else if (q_bm == 2) q_fx_mode = 3.0;
        else if (q_bm == 3) q_fx_mode = 2.0;
        else if (q_bm == 4) q_fx_mode = 4.0;
        vec3 q_blended = fx_blend(q_fg_col, q_fg.rgb, q_fx_mode);
        q_fg_col = mix(q_fg_col, q_blended, clamp(q_fg_w, 0.0, 1.0));
        q_fg_a = max(q_fg_a, q_fg_w);
    }
    if (lightAmount > 0.5) {
        vec2 q_ld = fx_dir(lightAngle);
        float q_e = 3.0;
        float q_gx = dc_depth(q_src_uv + fx_uv(vec2(q_e, 0.0))) -
                     dc_depth(q_src_uv - fx_uv(vec2(q_e, 0.0)));
        float q_gy = dc_depth(q_src_uv + fx_uv(vec2(0.0, q_e))) -
                     dc_depth(q_src_uv - fx_uv(vec2(0.0, q_e)));
        float q_shade = clamp(1.0 - (q_gx * q_ld.x + q_gy * q_ld.y) *
                              lightAmount * 0.01 * 2.6, 0.25, 1.9);
        q_fg_col *= q_shade;
    }
    float q_fog = fogAmount * 0.01 * smoothstep(fogStart * 0.01,
        max(fogEnd * 0.01, fogStart * 0.01 + 0.01), q_depth);
    q_fg_col = mix(q_fg_col, fogColor.rgb, clamp(q_fog, 0.0, 0.94));
    vec3 q_comp = q_fg_col * q_fg_a + q_bg * q_bg_a * (1.0 - q_fg_a);
    float q_out_a = q_fg_a + q_bg_a * (1.0 - q_fg_a);
    vec4 q_res = vec4(q_comp / max(q_out_a, 1e-4), q_out_a);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_res = vec4(vec3(1.0 - q_depth), 1.0);
    else if (q_vm == 2) q_res = vec4(vec3(q_behind), 1.0);
    else if (q_vm == 3) q_res = vec4(q_fg_col, q_fg_a);
    return sm_finish(q_res, q_orig, uv);
}
"""

COMPOSITE_PRESETS = [
    ("Depth Composite Default", {"compositeDepth": 46, "parallaxAmount": 55,
     "dofAmount": 38, "fogAmount": 32}),
    ("Foreground Plane Insert", {"compositeDepth": 30,
     "occlusionSoftness": 10, "edgeFeather": 1.5, "shadowAmount": 55,
     "parallaxAmount": 70}),
    ("Deep Background Push", {"compositeDepth": 68, "fogAmount": 58,
     "fogStart": 22, "dofAmount": 62, "focusDepth": 30,
     "farBlurScale": 130}),
    ("Camera Truck Left", {"cameraShift": [0.28, 0.5],
     "parallaxAmount": 110, "bgParallax": 45, "dofAmount": 30}),
    ("Camera Truck Right", {"cameraShift": [0.72, 0.5],
     "parallaxAmount": 110, "bgParallax": 45, "dofAmount": 30}),
    ("Crane Up Reveal", {"cameraShift": [0.5, 0.26], "cameraZoom": 112,
     "parallaxAmount": 95, "fogAmount": 42}),
    ("Tilt-Shift Miniature", {"dofAmount": 95, "focusRange": 10,
     "nearBlurScale": 150, "farBlurScale": 140, "gradeSaturation": 128,
     "parallaxAmount": 25}),
    ("Foggy Depth Layers", {"fogAmount": 85, "fogStart": 12,
     "fogEnd": 80, "fogColor": "#B9C9D9", "dofAmount": 45,
     "lightAmount": 15}),
    ("Hard Occlusion Cut", {"occlusionSoftness": 2, "edgeFeather": 0.5,
     "depthBlur": 0.5, "dofAmount": 0, "fogAmount": 8}),
    ("Soft Dream Depth", {"occlusionSoftness": 55, "edgeFeather": 12,
     "depthBlur": 10, "dofAmount": 70, "fogAmount": 50,
     "shadowSoftness": 34}),
    ("Sunset Backdrop", {"bgColorTop": "#F2A65E", "bgColorBottom": "#4A2E3E",
     "fogColor": "#E8A87C", "lightAngle": 65, "lightAmount": 55,
     "shadowAmount": 60}),
    ("Night Depth Composite", {"bgColorTop": "#16233E",
     "bgColorBottom": "#05080F", "fogColor": "#24344E",
     "fogAmount": 55, "gradeBrightness": 88, "shadowAmount": 25}),
    ("Depth Map View", {"viewMode": 1, "depthBlur": 5,
     "gradeSaturation": 0}),
]


def main():
    plugin("normlight", "crossphere", "NormLight", "CROSSPHERE Lighting",
           "Relight a 2D layer from normal and depth maps: point, spot, "
           "parallel and ambient lights, Lambert / toon / wrapped shading, "
           "specular with roughness and metalness, backlight and rimlight "
           "edge masks, Fresnel reflection and refraction. Independent "
           "counterpart of the CROSSPHERE tool \"NormLight\" for AUREA, "
           "written from scratch. Not affiliated with or endorsed by "
           "CROSSPHERE or aescripts.",
           NORMLIGHT_PARAMS, NORMLIGHT_GLSL, NORMLIGHT_PRESETS, margin=48)
    plugin("fractal-terrain", "crossphere", "Fractal Terrain",
           "CROSSPHERE Generate",
           "Ray-marched procedural 3D terrain: mountain ranges, lava "
           "fields, lunar craters, ripple waves, dunes and canyons with "
           "flatten band, terraces, sea level, snow line, sun shadows, fog "
           "and atmosphere. Independent counterpart of the CROSSPHERE tool "
           "\"Fractal Terrain\" for AUREA, written from scratch. Not "
           "affiliated with or endorsed by CROSSPHERE or aescripts.",
           TERRAIN_PARAMS, TERRAIN_GLSL, TERRAIN_PRESETS, margin=0)
    plugin("vortex-sort", "crossphere", "Vortex Sort", "CROSSPHERE Stylize",
           "True pixel sorting along a spiral: pixels are rank-sorted by "
           "luminance, hue, saturation or channel along twisted radial / "
           "tangential paths, with thresholds, blocks, mask-layer order "
           "and animation. Independent counterpart of the CROSSPHERE tool "
           "\"Vortex Sort\" for AUREA, written from scratch. Not affiliated "
           "with or endorsed by CROSSPHERE.",
           VORTEX_PARAMS, VORTEX_GLSL, VORTEX_PRESETS, margin=256)
    plugin("zmatte", "silhouette", "zMatte", "Silhouette Keying",
           "Full keying suite in one effect: primary and secondary mattes "
           "from background / foreground sliders, DeArtifact and screen "
           "smoother, spill suppression, matte shrink / blur / wrap, edge "
           "colour and blur, light wrap and garbage / holdout mattes. "
           "Independent counterpart of the Boris FX Silhouette node "
           "\"zMatte\" for AUREA, written from scratch. Not affiliated "
           "with or endorsed by Boris FX.",
           ZMATTE_PARAMS, ZMATTE_GLSL, ZMATTE_PRESETS, margin=64)
    plugin("regrain", "silhouette", "Regrain", "Silhouette Film Lab",
           "Sample, regenerate and re-apply film grain: extract grain from "
           "a sample layer or synthesise gaussian, uniform, blue-noise or "
           "clumped grain with per-channel amounts and shadow / midtone / "
           "highlight response. Independent counterpart of the Boris FX "
           "Silhouette node \"Regrain\" for AUREA, written from scratch. "
           "Not affiliated with or endorsed by Boris FX.",
           REGRAIN_PARAMS, REGRAIN_GLSL, REGRAIN_PRESETS, margin=16)
    plugin("degrain", "silhouette", "Degrain", "Silhouette Film Lab",
           "Edge-aware degraining with film, sensor, compression, blue-"
           "channel and chroma noise profiles, separate luma / chroma and "
           "per-channel amounts, luminance-band control, debanding and "
           "fine grain add-back. Independent counterpart of the Boris FX "
           "Silhouette node \"Degrain\" for AUREA, written from scratch. "
           "Not affiliated with or endorsed by Boris FX.",
           DEGRAIN_PARAMS, DEGRAIN_GLSL, DEGRAIN_PRESETS, margin=48)
    plugin("3d-composite", "rowbyte", "3D Composite",
           "Rowbyte Buena Depth Cue",
           "Composite 2D footage with a depth channel against background "
           "and foreground planes: depth occlusion, camera parallax, "
           "depth fog, depth of field, cast shadows and depth lighting. "
           "Independent counterpart of the Rowbyte Buena Depth Cue tool "
           "\"3D Composite\" for AUREA, written from scratch. Not "
           "affiliated with or endorsed by Rowbyte.",
           COMPOSITE_PARAMS, COMPOSITE_GLSL, COMPOSITE_PRESETS, margin=96)


if __name__ == "__main__":
    main()
