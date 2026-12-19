#!/usr/bin/env python3
"""Regenerate the 7 Crossphere plugins in claude-src/kx_all/ in place.

Run from anywhere:  python3 tools/batches/claude_kx.py [slug ...]
Research: docs/research/claude_kx.md. Original/main controls first,
neutral finishing section last. 50-65 functional params, 14 presets.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import F, I, B, E, C, P, A, SHARED, preset  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "kx_all"
VERSION = "2.0.0"


def L(i, label, accept):
    return {"id": i, "type": "layer", "label": label, "accept": accept}


def LI(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def vis(param, equals):
    return {"visible_if": {"param": param, "equals": equals}}


# Short neutral finishing section appended to every effect (12 params).
FINISH_PARAMS = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("finishBloom", "Finish Bloom (%)", 0, 0, 300),
    F("grainAmount", "Film Grain (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteSoftness", "Vignette Softness (%)", 45, 0, 100),
    E("masterBlendMode", "Master Blend Mode",
      ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten",
       "Multiply"], 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

KX_COMMON = r"""
// ---- Crossphere rebuild shared helpers ----
vec3 kx_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 kx_hue(vec3 q_c, float q_ang) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float kx_blendmode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
mat3 kx_rotmat(vec3 q_a) {
    float q_cx = cos(q_a.x), q_sx = sin(q_a.x);
    float q_cy = cos(q_a.y), q_sy = sin(q_a.y);
    float q_cz = cos(q_a.z), q_sz = sin(q_a.z);
    mat3 q_rx = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_ry = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_rz = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_rz * q_ry * q_rx;
}
// Direction TO the key light. World: x right, y down, z away from camera.
vec3 kx_sundir(float q_az, float q_el) {
    return normalize(vec3(sin(q_az) * cos(q_el), -sin(q_el),
                          -cos(q_az) * cos(q_el)));
}
float kx_softbox(vec3 q_d, vec3 q_c, vec2 q_sz, float q_soft) {
    vec3 q_cn = normalize(q_c);
    vec3 q_u = normalize(cross(abs(q_cn.y) < 0.95 ? vec3(0.0, 1.0, 0.0)
                                                  : vec3(1.0, 0.0, 0.0), q_cn));
    vec3 q_v = cross(q_cn, q_u);
    float q_f = dot(q_d, q_cn);
    if (q_f <= 0.05) return 0.0;
    vec2 q_p = vec2(dot(q_d, q_u), dot(q_d, q_v)) / q_f;
    vec2 q_e = abs(q_p) - q_sz;
    float q_o = length(max(q_e, 0.0)) + min(max(q_e.x, q_e.y), 0.0);
    return (1.0 - smoothstep(-q_soft, q_soft, q_o))
         * smoothstep(0.05, 0.25, q_f);
}
// Procedural environments. q_type: 0 Studio 1 Outdoor 2 Chrome 3 Sunset 4 None
vec3 kx_envproc(vec3 q_d, float q_r, float q_type, vec3 q_sun) {
    int q_t = int(floor(q_type + 0.5));
    if (q_t == 4) return vec3(0.0);
    float q_up = -q_d.y;
    float q_s = 0.03 + q_r * 0.65;
    if (q_t == 1) {
        vec3 q_sky = mix(vec3(0.55, 0.65, 0.78), vec3(0.10, 0.28, 0.72),
                         smoothstep(0.0, 0.65, q_up));
        vec3 q_gr = mix(vec3(0.08, 0.07, 0.06), vec3(0.30, 0.27, 0.23),
                        smoothstep(-0.6, 0.0, q_up));
        vec3 q_c = mix(q_gr, q_sky,
                       smoothstep(-0.03 - q_r * 0.3, 0.03 + q_r * 0.3, q_up));
        float q_sd = max(dot(q_d, q_sun), 0.0);
        q_c += vec3(1.0, 0.9, 0.75)
             * (pow(q_sd, mix(1200.0, 10.0, q_r)) * mix(40.0, 1.2, q_r)
                + pow(q_sd, 5.0) * 0.3);
        return q_c;
    }
    if (q_t == 2) {
        vec3 q_sky = mix(vec3(0.95, 1.0, 1.08), vec3(0.10, 0.20, 0.48),
                         pow(smoothstep(0.0, 0.9, q_up), 0.6));
        vec3 q_gr = mix(vec3(0.14, 0.11, 0.09), vec3(0.012, 0.010, 0.008),
                        smoothstep(0.0, 0.5, -q_up));
        float q_w = 0.015 + q_r * 0.4;
        vec3 q_c = mix(q_gr, q_sky, smoothstep(-q_w, q_w, q_up));
        q_c += vec3(1.5, 1.4, 1.25) * exp(-abs(q_up + 0.01) / q_w)
             * mix(1.0, 0.3, q_r);
        q_c += vec3(3.5) * mix(1.0, 0.35, q_r)
             * kx_softbox(q_d, vec3(0.0, -1.0, -0.3), vec2(0.5), q_s);
        return q_c;
    }
    if (q_t == 3) {
        vec3 q_sky = mix(vec3(0.85, 0.42, 0.22), vec3(0.12, 0.16, 0.38),
                         smoothstep(0.0, 0.7, q_up));
        vec3 q_gr = mix(vec3(0.16, 0.08, 0.06), vec3(0.02, 0.015, 0.02),
                        smoothstep(-0.5, 0.0, q_up));
        vec3 q_c = mix(q_gr, q_sky,
                       smoothstep(-0.04 - q_r * 0.3, 0.04 + q_r * 0.3, q_up));
        float q_sd = max(dot(q_d, q_sun), 0.0);
        q_c += vec3(1.0, 0.45, 0.18)
             * (pow(q_sd, mix(600.0, 8.0, q_r)) * mix(25.0, 1.0, q_r)
                + pow(q_sd, 3.0) * 0.45);
        return q_c;
    }
    // Studio: dark room, big soft key box, rim strip, floor bounce.
    vec3 q_c = mix(vec3(0.05, 0.05, 0.055), vec3(0.16, 0.17, 0.19),
                   smoothstep(-0.7, 0.8, q_up));
    q_c += vec3(4.2, 4.0, 3.8)
         * kx_softbox(q_d, q_sun, vec2(0.55, 0.38), q_s) * mix(1.0, 0.4, q_r);
    q_c += vec3(1.6, 1.8, 2.2)
         * kx_softbox(q_d, vec3(-0.8, -0.25, 0.55), vec2(0.10, 0.7), q_s)
         * mix(1.0, 0.4, q_r);
    q_c += vec3(0.35, 0.33, 0.30) * smoothstep(0.1, -0.9, q_up);
    return q_c;
}
vec4 kx_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (finishBloom > 0.5) {
        float q_l = fx_luma(q_c.rgb);
        q_c.rgb += q_c.rgb * smoothstep(0.45, 1.1, q_l)
                 * (finishBloom * 0.01) * 0.6;
    }
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = kx_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = kx_hue(q_c.rgb, gradeHue);
    if (vignetteAmount > 0.5) {
        float q_d = length(q_uv - vec2(0.5)) * 1.4142;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(1.0 - q_soft, 1.0, q_d)
                       * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_fr = floor(aurea.time.x * 24.0);
        float q_g = fx_hash(q_cell + vec2(seed * 17.0, q_fr * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_fr * 7.1, seed * 29.0));
        vec3 q_gr = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_gr * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              kx_blendmode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""


def plug(slug, name, summary, params, presets, passes, margin=128,
         kind="shader", scene_depth=None, note=""):
    """params = core controls (must include `seed`); finishing appended.
    passes = list of dicts: body, optional scale/target/inputs/prefix.
    The last pass body defines vec4 aurea_main(vec2 uv) returning the
    effect result (premultiplied); finishing is wrapped around it."""
    all_params = params + [dict(q) for q in FINISH_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage",
                                     "layer") and "default" in q}
    full_presets = []
    for pr in presets:
        merged = dict(defaults)
        merged.update(pr["set"])
        full_presets.append({"id": pr["id"], "name": pr["name"],
                             "set": merged})
    return dict(slug=slug, name=name, summary=summary, params=all_params,
                presets=full_presets, passes=passes, margin=margin,
                kind=kind, scene_depth=scene_depth, note=note)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the Crossphere "
          f"tool \"{p['name']}\" for AUREA, written from scratch. "
          f"Not affiliated with or endorsed by Crossphere.{p['note']}")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da Crossphere para o AUREA, escrito do zero. "
          f"Sem vinculo com a Crossphere.{p['note']}")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    assert "seed" in ids, (p["slug"], "missing seed")
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(q["body"] for q in p["passes"]) + KX_COMMON
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    names = [pr["name"] for pr in p["presets"]]
    assert names[0] == "Default" and len(set(names)) == 14, p["slug"]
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


def write_plugins(plugins):
    for p in plugins:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
            old.unlink()
        passes = []
        n = len(p["passes"])
        for i, spec in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if spec.get("scale", 1.0) != 1.0:
                entry["scale"] = spec["scale"]
            if spec.get("inputs"):
                entry["inputs"] = spec["inputs"]
            if i < n - 1:
                entry["target"] = spec["target"]
            passes.append(entry)
            body = spec["body"].strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 kx_effect_main(vec2 uv)")
                body += ("\nvec4 aurea_main(vec2 uv) "
                         "{ return kx_finish(kx_effect_main(uv), uv); }\n")
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_kx.py; "
                    f"edit that generator, not this file.\n"
                    + spec.get("prefix", "")
                    + SHARED.rstrip() + "\n" + KX_COMMON.strip() + "\n"
                    + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.crossphere.{p['slug']}",
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": "Crossphere",
            "kind": p["kind"],
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["scene_depth"]:
            manifest["sceneDepth"] = p["scene_depth"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), kind={p['kind']}")


# ---------------------------------------------------------------------------
# Power shapes (Sphere / Cylinder / Hyperboloid): shared controls + shading.
# Shape-specific params are inserted after the transform block; each shape
# supplies kx_trace_local(lo, ld, tmin, out hit) in object space.
# ---------------------------------------------------------------------------

def power_params(shape_params, rot=(-12, 20, 0)):
    return [
        L("centerNull", "Object Null (follow)", ["null"]),
        F("posX", "Position X Offset (px)", 0, -4000, 4000),
        F("posY", "Position Y Offset (px)", 0, -4000, 4000),
        F("posZ", "Position Z Offset (px)", 0, -4000, 4000),
        A("rotX", "Rotation X", rot[0]),
        A("rotY", "Rotation Y", rot[1]),
        A("rotZ", "Rotation Z", rot[2]),
        F("spinY", "Spin Y (deg/s)", 0, -720, 720),
        F("objScale", "Scale (%)", 100, 1, 800),
        F("stretchX", "Elliptic Stretch X (%)", 100, 5, 600),
        F("stretchY", "Elliptic Stretch Y (%)", 100, 5, 600),
    ] + shape_params + [
        F("repeatU", "Repeat U", 1, 0.05, 32),
        F("repeatV", "Repeat V", 1, 0.05, 32),
        F("offsetU", "Offset U (%)", 0, -400, 400),
        F("offsetV", "Offset V (%)", 0, -400, 400),
        F("scrollU", "Scroll U (%/s)", 0, -400, 400),
        B("mapTile", "Tile Texture", True),
        F("texOpacity", "Opacity (%)", 100, 0, 100),
        E("backMode", "Inside / Back Side",
          ["Texture", "Solid Colour", "Hidden"], 0),
        C("backColor", "Back Side Colour", "#303038"),
        F("roughness", "Roughness (%)", 38, 0, 100),
        F("metalness", "Metalness (%)", 0, 0, 100),
        F("clearCoat", "Clear Coat (%)", 25, 0, 100),
        F("selfIllum", "Self Illumination (%)", 0, 0, 400),
        E("envType", "Environment",
          ["Studio", "Outdoor", "Chrome Horizon", "Sunset", "None",
           "Layer (below)"], 0),
        F("envBright", "Environment Intensity (%)", 100, 0, 600),
        A("envRot", "Environment Rotation"),
        LI("envLayer", "Environment Layer"),
        L("lightLayer", "Key Light Layer (follow)", ["light", "null"]),
        A("keyAz", "Key Light Direction", -40),
        A("keyEl", "Key Light Height", 35),
        C("keyColor", "Key Light Colour", "#FFF4E6"),
        F("keyInt", "Key Light Intensity (%)", 120, 0, 800),
        F("fillInt", "Fill Light Intensity (%)", 25, 0, 400),
        F("shadowAmt", "Self Shadow (%)", 80, 0, 100),
        B("dofOn", "Depth Of Field", False),
        E("focusMode", "Focus On", ["Object", "Manual Distance"], 0),
        dict(F("focusDist", "Focus Distance (px)", 1800, 10, 20000),
             **vis("focusMode", 1)),
        F("dofBlur", "Blur At Infinity (px)", 42, 0, 240),
        F("dofMax", "Maximum Blur (px)", 36, 0, 240),
        F("exposure", "Exposure (stops)", 0, -8, 8),
        E("outMode", "Output",
          ["Shaded", "Normals", "Depth", "UV", "Alpha"], 0),
        I("seed", "Random Seed", 1, 0, 9999),
    ]


# Shared Power shading. Expects the shape to define:
#   struct KH { float t; vec3 lp; vec3 ln; vec2 tuv; float sheet; };
#   bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h);
POWER_COMMON = r"""
struct KH { float t; vec3 lp; vec3 ln; vec2 tuv; float sheet; };
vec3 kx_c; mat3 kx_R; mat3 kx_Ri; vec3 kx_k; vec3 kx_L; float kx_t;
bool kx_ptl; vec3 kx_lp;
void kx_setup() {
    kx_t = aurea.time.x;
    kx_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0)
         + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0),
                  aurea_layer_axis(centerNull, 1),
                  aurea_layer_axis(centerNull, 2));
        kx_c = aurea_layer_position(centerNull)
             + nb * vec3(posX, posY, posZ);
    }
    vec3 ang = vec3(rotX, rotY + radians(spinY) * kx_t, rotZ);
    kx_R = nb * kx_rotmat(ang);
    kx_Ri = transpose(kx_R);
    kx_k = max(vec3(stretchX, stretchY, 100.0) * 0.01, vec3(0.01))
         * max(objScale * 0.01, 0.001);
    kx_L = kx_sundir(keyAz, keyEl);
    kx_ptl = aurea_layer_valid(lightLayer);
    kx_lp = kx_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
}
bool kx_trace(vec3 ro, vec3 rd, float tmin, out KH h);
vec3 kx_nworld(vec3 ln) { return normalize(kx_R * (ln / kx_k)); }
vec3 kx_pworld(vec3 lp) { return kx_c + kx_R * (lp * kx_k); }
vec2 kx_map(vec2 tu) {
    vec2 q = vec2(tu.x * repeatU + offsetU * 0.01
                      + scrollU * 0.01 * kx_t,
                  tu.y * repeatV + offsetV * 0.01);
    return q;
}
vec4 kx_tex(vec2 tu) {
    vec2 q = kx_map(tu);
    if (mapTile > 0.5) q = fract(q);
    else if (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0)
        return vec4(0.0);
    vec2 a = aurea_uv_from_layer(q);
    float lod = clamp(log2(max(fwidth(q.x), fwidth(q.y))
                           * max(aurea.region.x, aurea.region.y)
                           + 1.0), 0.0, 6.0);
    return textureLod(aurea_source, a, lod * 0.7);
}
vec3 kx_env(vec3 d, float rough) {
    vec2 e = fx_rot(d.xz, envRot);
    vec3 ed = vec3(e.x, d.y, e.y);
    int et = int(floor(envType + 0.5));
    if (et == 5 && envLayer_connected) {
        vec2 q = vec2(0.5 + atan(ed.x, -ed.z) / 6.2831853,
                      0.5 - asin(clamp(-ed.y, -1.0, 1.0)) / 3.14159265);
        vec4 s = textureLod(envLayer, fract(q),
                            rough * 5.0);
        return fx_straight(s).rgb * (envBright * 0.01);
    }
    return kx_envproc(ed, rough, et == 5 ? 0.0 : envType, kx_L)
         * (envBright * 0.01);
}
vec4 kx_shade(KH h, vec3 ro, vec3 rd) {
    vec3 N = kx_nworld(h.ln);
    vec3 P = kx_pworld(h.lp);
    bool back = dot(N, rd) > 0.0;
    if (back) N = -N;
    vec4 tex = fx_straight(kx_tex(h.tuv));
    vec3 alb = tex.rgb;
    float alpha = tex.a * (texOpacity * 0.01);
    int bm = int(floor(backMode + 0.5));
    if (back && bm == 1) { alb = backColor.rgb; alpha = texOpacity * 0.01; }
    if (back && bm == 2) return vec4(0.0);
    vec3 V = -rd;
    vec3 L = kx_L;
    float ldist = 1e7;
    if (kx_ptl) {
        vec3 lv = kx_lp - P;
        ldist = length(lv);
        L = lv / max(ldist, 1.0);
    }
    float ndl = dot(N, L);
    float wrap = clamp((ndl + 0.35) / 1.35, 0.0, 1.0);
    float shadow = 1.0;
    if (shadowAmt > 0.5 && ndl > -0.2) {
        KH sh;
        vec3 so = P + N * 1.5;
        if (kx_trace(so, L, 0.5, sh) && sh.t < ldist) {
            vec4 st = fx_straight(kx_tex(sh.tuv));
            float occ = st.a * (texOpacity * 0.01);
            if (dot(kx_nworld(sh.ln), L) > 0.0 && bm == 2) occ = 0.0;
            shadow = 1.0 - clamp(occ, 0.0, 1.0) * (shadowAmt * 0.01);
        }
    }
    float rough = clamp(roughness * 0.01, 0.02, 1.0);
    float metal = clamp(metalness * 0.01, 0.0, 1.0);
    vec3 F0 = mix(vec3(0.04), alb, metal);
    float nv = clamp(dot(N, V), 0.0, 1.0);
    vec3 fres = F0 + (1.0 - F0) * pow(1.0 - nv, 5.0);
    vec3 Hv = normalize(L + V);
    float specPow = mix(420.0, 6.0, rough * rough);
    float spec = pow(clamp(dot(N, Hv), 0.0, 1.0), specPow)
               * mix(1.0, 0.25, rough) * clamp(ndl, 0.0, 1.0);
    float coat = pow(clamp(dot(N, Hv), 0.0, 1.0), 700.0)
               * (clearCoat * 0.01) * clamp(ndl, 0.0, 1.0);
    vec3 R = reflect(rd, N);
    vec3 env = kx_env(R, rough);
    vec3 irr = kx_env(N, 1.0);
    vec3 key = keyColor.rgb * (keyInt * 0.01);
    vec3 fill = vec3(0.75, 0.83, 1.0) * (fillInt * 0.01)
              * clamp(dot(N, normalize(vec3(-kx_L.x, 0.25, -0.4))), 0.0, 1.0);
    vec3 col = alb * (1.0 - metal * 0.85)
             * (irr * 0.55 + key * wrap * shadow + fill);
    col += (spec * key * shadow + coat * key * shadow) * fres * 2.2;
    col += env * fres * mix(0.55, 1.0, metal) * (1.0 - rough * 0.55);
    col += alb * (selfIllum * 0.01);
    col *= exp2(exposure);
    return vec4(col * alpha, alpha);
}
vec4 kx_render(vec2 uv, bool depthOnly) {
    kx_setup();
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    KH h;
    if (!kx_trace(ro, rd, 0.0, h)) return vec4(0.0);
    if (depthOnly) {
        float d = clamp(h.t / 8000.0, 0.0, 1.0);
        vec4 tex = fx_straight(kx_tex(h.tuv));
        float a = tex.a * (texOpacity * 0.01);
        if (dot(kx_nworld(h.ln), rd) > 0.0
            && int(floor(backMode + 0.5)) == 2) a = 0.0;
        return vec4(vec3(d), a);
    }
    int om = int(floor(outMode + 0.5));
    if (om == 1) {
        vec3 N = kx_nworld(h.ln);
        if (dot(N, rd) > 0.0) N = -N;
        return vec4(N * vec3(0.5, -0.5, -0.5) + 0.5, 1.0);
    }
    if (om == 2) {
        float v = 1.0 - clamp(h.t / 8000.0, 0.0, 1.0);
        return vec4(vec3(v), 1.0);
    }
    if (om == 3) return vec4(fract(kx_map(h.tuv)), 0.0, 1.0);
    vec4 obj = kx_shade(h, ro, rd);
    if (om == 4) return vec4(obj.a);
    if (obj.a < 0.999) {
        KH h2;
        if (kx_trace(ro, rd, h.t + 0.5, h2)) {
            vec4 o2 = kx_shade(h2, ro, rd);
            obj += o2 * (1.0 - obj.a);
            if (obj.a < 0.999) {
                KH h3;
                if (kx_trace(ro, rd, h2.t + 0.5, h3))
                    obj += kx_shade(h3, ro, rd) * (1.0 - obj.a);
            }
        }
    }
    return obj;
}
"""

# Final Power pass: DOF gather over colour (kxR) + depth (kxZ) targets.
POWER_DOF = r"""
float kx_coc(float depthPx, float focusPx) {
    float rel = abs(depthPx - focusPx) / max(depthPx, 1.0);
    return min(rel * dofBlur * 2.2, dofMax);
}
vec4 aurea_main(vec2 uv) {
    vec4 c0 = textureLod(kxR, uv, 0.0);
    if (dofOn < 0.5 || dofMax < 0.5) return c0;
    kx_setup();
    float focusPx = focusDist;
    if (int(floor(focusMode + 0.5)) == 0)
        focusPx = length(kx_c - aurea_camera_position());
    vec4 z0 = textureLod(kxZ, uv, 0.0);
    float coc0 = z0.a > 0.01 ? kx_coc(z0.r * 8000.0, focusPx) : dofMax;
    vec4 sum = c0;
    float wsum = 1.0;
    for (int i = 0; i < 32; ++i) {
        float t = (float(i) + 0.5) / 32.0;
        float a = float(i) * 2.39996323 + seed * 0.37;
        float r = sqrt(t) * dofMax;
        vec2 off = fx_uv(vec2(cos(a), sin(a)) * r);
        vec4 cs = textureLod(kxR, uv + off, 0.0);
        vec4 zs = textureLod(kxZ, uv + off, 0.0);
        float cocs = zs.a > 0.01 ? kx_coc(zs.r * 8000.0, focusPx) : dofMax;
        float w = smoothstep(r - 2.0, r + 2.0, max(cocs, coc0 * 0.65));
        sum += cs * w;
        wsum += w;
    }
    return sum / wsum;
}
"""


def power_passes(trace_body):
    body = POWER_COMMON + trace_body
    return [
        {"target": "kxR",
         "body": body + r"""
vec4 aurea_main(vec2 uv) {
    vec2 e = aurea.resolution.zw * 0.25;
    vec4 s = kx_render(uv + vec2(-e.x, -e.y), false)
           + kx_render(uv + vec2(e.x, -e.y), false)
           + kx_render(uv + vec2(-e.x, e.y), false)
           + kx_render(uv + vec2(e.x, e.y), false);
    return s * 0.25;
}
"""},
        {"target": "kxZ",
         "body": body + "\nvec4 aurea_main(vec2 uv) "
                        "{ return kx_render(uv, true); }\n"},
        {"inputs": {"kxR": "kxR", "kxZ": "kxZ"},
         "body": POWER_COMMON + trace_body + POWER_DOF},
    ]


# --- Power Sphere -----------------------------------------------------------
SPHERE_TRACE = r"""
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, 0.0, -1.0);
    h.tuv = vec2(0.0); h.sheet = 0.0;
    float R = max(objRadius, 1.0);
    float k = 1.0 - unfold * 0.01;
    vec3 n0 = vec3(sin(unfoldLon) * cos(unfoldLat), -sin(unfoldLat),
                   -cos(unfoldLon) * cos(unfoldLat));
    vec3 t1 = normalize(cross(vec3(0.0, 1.0, 0.0), n0)
                        + vec3(0.0001, 0.0, 0.0));
    vec3 t2 = cross(n0, t1);
    float smax = 3.14159265 * R * clamp(coverage * 0.01, 0.0, 1.0);
    float best = 1e30;
    vec3 bp = vec3(0.0); vec3 bn = n0; float bs = 0.0; float bph = 0.0;
    if (abs(k) < 0.002) {
        float dn = dot(ld, n0);
        if (abs(dn) < 1e-9) return false;
        float t = dot(-lo, n0) / dn;
        if (t <= tmin) return false;
        vec3 p = lo + ld * t;
        float s = length(p);
        if (s > smax) return false;
        best = t; bp = p; bn = n0; bs = s;
        bph = atan(dot(p, t2), dot(p, t1));
    } else {
        float r = R / abs(k);
        vec3 C = n0 * R * (k - 1.0 / k);
        vec3 oc = lo - C;
        float a = dot(ld, ld), b = dot(oc, ld), c = dot(oc, oc) - r * r;
        float disc = b * b - a * c;
        if (disc < 0.0) return false;
        float sq = sqrt(disc);
        for (int i = 0; i < 2; ++i) {
            float t = (i == 0 ? -b - sq : -b + sq) / a;
            if (t <= tmin || t >= best) continue;
            vec3 p = lo + ld * t;
            vec3 d = (p - C) / r;
            float ca = clamp(dot(d, n0) * sign(k), -1.0, 1.0);
            float s = acos(ca) * R / abs(k);
            if (s > smax) continue;
            best = t; bp = p; bn = d * sign(k); bs = s;
            vec3 tang = d - n0 * dot(d, n0);
            bph = atan(dot(tang, t2), dot(tang, t1));
        }
        if (best > 1e29) return false;
    }
    float th = bs / R;
    vec3 no = cos(th) * n0 + sin(th) * (cos(bph) * t1 + sin(bph) * t2);
    int mp = int(floor(mapping + 0.5));
    vec2 tu;
    if (mp == 1) {
        float ph = atan(no.y, no.x);
        tu = vec2(0.5 + cos(ph) * th / 3.14159265 * 0.5,
                  0.5 + sin(ph) * th / 3.14159265 * 0.5);
    } else if (mp == 2) {
        tu = vec2(0.5 + no.x * 0.5, 0.5 + no.y * 0.5);
    } else {
        float lon = atan(no.x, -no.z) + seamLon;
        float lat = asin(clamp(-no.y, -1.0, 1.0));
        tu = vec2(0.5 + lon / 6.2831853, 0.5 - lat / 3.14159265);
    }
    h.t = best; h.lp = bp; h.ln = bn; h.tuv = tu;
    return true;
}
bool kx_trace(vec3 ro, vec3 rd, float tmin, out KH h) {
    vec3 lo = kx_Ri * (ro - kx_c) / kx_k;
    vec3 ld = kx_Ri * rd / kx_k;
    return kx_trace_local(lo, ld, tmin, h);
}
"""

SPHERE = plug(
    "power-sphere", "Power Sphere",
    "Wraps the layer around a shaded 3D sphere with elliptic distortion, "
    "peel unfolding to a flat disc, reflections, self-shadowing and "
    "depth of field, following the comp camera and lights.",
    power_params([
        F("objRadius", "Radius (px)", 340, 1, 4000),
        F("unfold", "Unfold (%)", 0, -100, 200),
        A("unfoldLon", "Unfold Centre Longitude"),
        A("unfoldLat", "Unfold Centre Latitude"),
        F("coverage", "Coverage (%)", 100, 1, 100),
        E("mapping", "Texture Mapping",
          ["Equirectangular", "Azimuthal (disc)", "Planar"], 0),
        A("seamLon", "Texture Longitude Offset"),
    ], rot=(-12, 20, 0)),
    [preset("Default"),
     preset("Spinning Planet", spinY=24, roughness=62, clearCoat=8,
            envBright=45, keyInt=165, fillInt=8),
     preset("Peel Open To Disc", mapping=1, unfold=100, rotX=-6, rotY=8,
            roughness=30),
     preset("Half Peeled Bowl", mapping=1, unfold=55, rotX=-24, rotY=-18,
            coverage=92),
     preset("Inside Out", unfold=165, rotX=8, rotY=-30, backMode=1,
            backColor="#7A2E1D"),
     preset("Chrome Ball", metalness=100, roughness=6, clearCoat=60,
            envType=2, envBright=130, texOpacity=55),
     preset("Matte Clay Globe", roughness=92, metalness=0, clearCoat=0,
            envBright=55, keyInt=90, fillInt=45),
     preset("Sunset Globe", envType=3, keyAz=-72, keyEl=12,
            keyColor="#FFB37A", roughness=48, exposure=0.2),
     preset("Elliptic Egg", stretchX=72, stretchY=138, rotZ=14,
            roughness=26, clearCoat=55),
     preset("Tiled Ornament", repeatU=6, repeatV=3, scrollU=6,
            metalness=35, roughness=22, envType=2),
     preset("Glass Sphere", texOpacity=32, roughness=4, clearCoat=90,
            envBright=160, backMode=0, shadowAmt=25),
     preset("Night Side", keyAz=118, keyEl=18, keyInt=210, fillInt=4,
            envBright=22, selfIllum=14),
     preset("DOF Close Up", objRadius=520, dofOn=True, dofBlur=70,
            dofMax=54, rotY=-34),
     preset("Flat Poster Disc", mapping=2, unfold=100, rotX=0, rotY=0,
            objRadius=430, roughness=70, envBright=35)],
    power_passes(SPHERE_TRACE), margin=256, kind="shader3d")


# --- Power Cylinder ---------------------------------------------------------
CYL_TRACE = r"""
// Implicit: (x)^2 + (z-Cz)^2 = r^2 * prof(y), prof quadratic in y.
// prof(y) = 1 + flare*q^2 + taper*q + bulge*(1-q^2), q = 2y/height.
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, 0.0, -1.0);
    h.tuv = vec2(0.0); h.sheet = 0.0;
    float R = max(objRadius, 1.0);
    float H = max(cylHeight, 2.0);
    float k = 1.0 - unfold * 0.01;
    float kk = abs(k) < 0.002 ? (k < 0.0 ? -0.002 : 0.002) : k;
    float r = R / abs(kk);
    float Cz = -R * kk + R / kk;
    float fl = flare * 0.01, tp = taper * 0.01, bg = bulge * 0.01;
    float iq = 2.0 / H;
    // F(p) = x^2 + (z-Cz)^2 - r^2*(1+bg + tp*q + (fl-bg)*q^2), q = iq*y
    float A0 = 1.0 + bg, A1 = tp * iq, A2 = (fl - bg) * iq * iq;
    float oz = lo.z - Cz;
    float qa = ld.x * ld.x + ld.z * ld.z - r * r * A2 * ld.y * ld.y;
    float qb = lo.x * ld.x + oz * ld.z
             - r * r * (A1 * ld.y * 0.5 + A2 * lo.y * ld.y);
    float qc = lo.x * lo.x + oz * oz
             - r * r * (A0 + A1 * lo.y + A2 * lo.y * lo.y);
    float best = 1e30;
    vec3 bp = vec3(0.0); vec3 bn = vec3(0.0, 0.0, -1.0);
    float bs = 0.0;
    float smax = 3.14159265 * R * clamp(coverage * 0.01, 0.0, 1.0);
    if (abs(qa) > 1e-12) {
        float disc = qb * qb - qa * qc;
        if (disc >= 0.0) {
            float sq = sqrt(disc);
            for (int i = 0; i < 2; ++i) {
                float t = (i == 0 ? -qb - sq : -qb + sq) / qa;
                if (t <= tmin || t >= best) continue;
                vec3 p = lo + ld * t;
                if (abs(p.y) > H * 0.5) continue;
                vec2 rad = vec2(p.x, p.z - Cz);
                float ang = atan(rad.x, -rad.y * sign(kk));
                float s = ang * R / abs(kk);
                if (abs(s) > smax) continue;
                vec3 grad = vec3(2.0 * p.x,
                                 -r * r * (A1 + 2.0 * A2 * p.y),
                                 2.0 * (p.z - Cz));
                best = t; bp = p; bs = s;
                bn = normalize(grad) * sign(kk);
            }
        }
    }
    if (caps > 0.5 && abs(k) > 0.85) {
        for (int i = 0; i < 2; ++i) {
            float cy = (i == 0 ? -H * 0.5 : H * 0.5);
            if (abs(ld.y) < 1e-9) continue;
            float t = (cy - lo.y) / ld.y;
            if (t <= tmin || t >= best) continue;
            vec3 p = lo + ld * t;
            float q = iq * cy;
            float pr = R * sqrt(max(A0 + A1 * cy + A2 * cy * cy, 0.001));
            if (length(p.xz) > pr) continue;
            best = t; bp = p; bs = p.x;
            bn = vec3(0.0, i == 0 ? -1.0 : 1.0, 0.0);
            h.sheet = 1.0;
        }
    }
    if (best > 1e29) return false;
    vec2 tu;
    if (h.sheet > 0.5) {
        tu = vec2(0.5 + bp.x / (2.0 * R), 0.5 + bp.z / (2.0 * R));
    } else {
        tu = vec2(0.5 + bs / (6.2831853 * R), 0.5 + bp.y / H);
    }
    h.t = best; h.lp = bp; h.ln = bn; h.tuv = tu;
    return true;
}
bool kx_trace(vec3 ro, vec3 rd, float tmin, out KH h) {
    vec3 lo = kx_Ri * (ro - kx_c) / kx_k;
    vec3 ld = kx_Ri * rd / kx_k;
    return kx_trace_local(lo, ld, tmin, h);
}
"""

CYLINDER = plug(
    "power-cylinder", "Power Cylinder",
    "Wraps the layer around a shaded 3D cylinder with elliptic "
    "distortion, cone/barrel/hyperboloid profiles, unrolling to a flat "
    "strip, reflections, self-shadowing and depth of field.",
    power_params([
        F("objRadius", "Radius (px)", 300, 1, 4000),
        F("cylHeight", "Height (px)", 640, 2, 8000),
        F("flare", "Hyperboloid Flare (%)", 0, -90, 600),
        F("taper", "Cone Taper (%)", 0, -95, 400),
        F("bulge", "Barrel Bulge (%)", 0, -90, 400),
        B("caps", "End Caps", False),
        F("unfold", "Unfold (%)", 0, -100, 200),
        F("coverage", "Coverage (%)", 100, 1, 100),
    ], rot=(-10, 25, 0)),
    [preset("Default"),
     preset("Spinning Column", spinY=36, repeatU=3, roughness=30,
            clearCoat=45),
     preset("Unrolled Poster", unfold=100, rotX=0, rotY=0, roughness=66,
            envBright=40),
     preset("Half Unrolled Scroll", unfold=52, rotY=-38, rotX=-16,
            backMode=1, backColor="#E8DFC8"),
     preset("Inside Out Tube", unfold=160, rotY=140, backMode=0,
            keyInt=150),
     preset("Hyperboloid Tower", flare=260, cylHeight=860, objRadius=210,
            roughness=24, envType=2),
     preset("Cone Shade", taper=120, caps=True, rotX=-28, keyEl=55,
            selfIllum=22),
     preset("Barrel Can", bulge=85, caps=True, metalness=55,
            roughness=28, envBright=120),
     preset("Chrome Pipe", metalness=100, roughness=8, texOpacity=45,
            envType=2, envBright=140),
     preset("Elliptic Pillar", stretchX=58, stretchY=112, rotZ=8,
            roughness=44),
     preset("Tiled Wrap", repeatU=8, repeatV=4, scrollU=10,
            roughness=34),
     preset("Glass Tube", texOpacity=30, roughness=5, clearCoat=85,
            shadowAmt=20, envBright=150),
     preset("Sunset Silo", envType=3, keyAz=-80, keyEl=10,
            keyColor="#FFAA66", roughness=58),
     preset("DOF Column", objRadius=430, cylHeight=900, dofOn=True,
            dofBlur=64, dofMax=48, rotY=-42)],
    power_passes(CYL_TRACE), margin=256, kind="shader3d")


# --- Power Hyperboloid ------------------------------------------------------
HYP_TRACE = r"""
// Two sheets: rho^2 = a^2*(y^2/c^2 - 1); one sheet: rho^2 = a^2*(1+y^2/c^2).
// Unfold flattens the surface toward the equatorial plane (y squash).
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, 0.0, -1.0);
    h.tuv = vec2(0.0); h.sheet = 0.0;
    float a = max(openingWidth, 1.0);
    float c = max(apexDist, 1.0);
    float ext = max(extentRadius, a * 0.2);
    float k = clamp(1.0 - unfold * 0.01, 0.03, 2.0);
    int sh = int(floor(sheets + 0.5));
    float sgn = sh == 3 ? 1.0 : -1.0;
    vec3 o = vec3(lo.x, lo.y / k, lo.z);
    vec3 d = vec3(ld.x, ld.y / k, ld.z);
    // F = x^2+z^2 - a^2*(y^2/c^2 + sgn)
    float qa = d.x * d.x + d.z * d.z - a * a * d.y * d.y / (c * c);
    float qb = o.x * d.x + o.z * d.z - a * a * o.y * d.y / (c * c);
    float qc = o.x * o.x + o.z * o.z
             - a * a * (o.y * o.y / (c * c) + sgn);
    if (abs(qa) < 1e-12) return false;
    float disc = qb * qb - qa * qc;
    if (disc < 0.0) return false;
    float sq = sqrt(disc);
    float best = 1e30;
    vec3 bp = vec3(0.0); vec3 bn = vec3(0.0, 0.0, -1.0);
    float bang = 0.0;
    float amax = 3.14159265 * clamp(coverage * 0.01, 0.0, 1.0);
    for (int i = 0; i < 2; ++i) {
        float t = (i == 0 ? -qb - sq : -qb + sq) / qa;
        if (t <= tmin || t >= best) continue;
        vec3 p = o + d * t;
        float rho = length(p.xz);
        if (rho > ext) continue;
        if (sh == 1 && p.y > 0.0) continue;
        if (sh == 2 && p.y < 0.0) continue;
        float ang = atan(p.x, -p.z);
        if (abs(ang) > amax) continue;
        vec3 grad = vec3(2.0 * p.x, -2.0 * a * a * p.y / (c * c),
                         2.0 * p.z);
        best = t; bang = ang;
        bp = vec3(p.x, p.y * k, p.z);
        bn = normalize(vec3(grad.x, grad.y / k, grad.z));
        h.sheet = p.y < 0.0 ? 0.0 : 1.0;
    }
    if (best > 1e29) return false;
    float rho = length(bp.xz);
    vec2 tu;
    if (int(floor(mapping + 0.5)) == 1) {
        tu = vec2(0.5 + bp.x / (2.0 * ext), 0.5 + bp.z / (2.0 * ext));
    } else {
        float vv = 0.5 + (h.sheet > 0.5 ? 0.5 : -0.5) * rho / ext;
        tu = vec2(0.5 + bang / 6.2831853, vv);
    }
    h.t = best; h.lp = bp; h.ln = bn; h.tuv = tu;
    return true;
}
bool kx_trace(vec3 ro, vec3 rd, float tmin, out KH h) {
    vec3 lo = kx_Ri * (ro - kx_c) / kx_k;
    vec3 ld = kx_Ri * rd / kx_k;
    return kx_trace_local(lo, ld, tmin, h);
}
"""

HYPERBOLOID = plug(
    "power-hyperboloid", "Power Hyperboloid",
    "Draws the layer on a shaded 3D hyperboloid with elliptic "
    "distortion, flattening unfold, reflections, self-shadowing and "
    "depth of field, following the comp camera and lights.",
    power_params([
        F("openingWidth", "Opening Width (px)", 190, 1, 3000),
        F("apexDist", "Apex Distance (px)", 95, 1, 3000),
        F("extentRadius", "Extent Radius (px)", 390, 10, 6000),
        E("sheets", "Sheets",
          ["Both Sheets", "Upper Sheet", "Lower Sheet",
           "One Sheet (waist)"], 0),
        F("unfold", "Unfold (%)", 0, -50, 97),
        F("coverage", "Coverage (%)", 100, 1, 100),
        E("mapping", "Texture Mapping", ["Cylindrical", "Planar"], 0),
    ], rot=(-18, 20, 0)),
    [preset("Default"),
     preset("Spinning Bowls", spinY=30, roughness=28, clearCoat=50),
     preset("Flattened Discs", unfold=88, mapping=1, rotX=-38, rotY=6,
            roughness=52),
     preset("Upper Bowl Only", sheets=1, rotX=-30, backMode=1,
            backColor="#2E4A6B", keyEl=60),
     preset("Lower Chalice", sheets=2, rotX=14, metalness=70,
            roughness=18, envType=2),
     preset("Cooling Tower", sheets=3, openingWidth=230, apexDist=420,
            extentRadius=430, roughness=62, envType=1),
     preset("Narrow Waist", sheets=3, openingWidth=95, apexDist=150,
            extentRadius=460, spinY=18),
     preset("Chrome Sculpture", metalness=100, roughness=7,
            texOpacity=40, envType=2, envBright=150),
     preset("Elliptic Saddle", stretchX=140, stretchY=76, rotZ=12,
            roughness=36),
     preset("Tiled Funnel", repeatU=10, repeatV=2, scrollU=8,
            roughness=30),
     preset("Glass Bowls", texOpacity=34, roughness=5, clearCoat=88,
            shadowAmt=22, envBright=145),
     preset("Sunset Hourglass", envType=3, keyAz=-76, keyEl=14,
            keyColor="#FF9E57", roughness=46),
     preset("Deep Apex", apexDist=260, openingWidth=130,
            extentRadius=520, rotX=-26),
     preset("DOF Sculpture", extentRadius=560, dofOn=True, dofBlur=66,
            dofMax=50, rotY=-40)],
    power_passes(HYP_TRACE), margin=256, kind="shader3d")


# --- Power Droste -----------------------------------------------------------
DROSTE_BODY = r"""
vec3 dr_c; mat3 dr_R;
vec4 dr_tex(vec2 q, float lod) {
    return textureLod(aurea_source, aurea_uv_from_layer(q), lod);
}
vec4 aurea_main(vec2 uv) {
    float tm = aurea.time.x;
    vec2 layerPx = max(aurea.layer.xy, vec2(1.0));
    float R = min(layerPx.x, layerPx.y) * 0.5;
    vec2 p;
    vec3 N = vec3(0.0, 0.0, -1.0);
    float planeA = 1.0;
    if (threeD > 0.5) {
        dr_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0)
             + vec3(posX, posY, posZ);
        mat3 nb = mat3(1.0);
        if (aurea_layer_valid(centerNull)) {
            nb = mat3(aurea_layer_axis(centerNull, 0),
                      aurea_layer_axis(centerNull, 1),
                      aurea_layer_axis(centerNull, 2));
            dr_c = aurea_layer_position(centerNull)
                 + nb * vec3(posX, posY, posZ);
        }
        dr_R = nb * kx_rotmat(vec3(rotX,
                                   rotY + radians(spinY) * tm, rotZ));
        vec3 ro, rd;
        aurea_ray(uv, ro, rd);
        vec3 lo = transpose(dr_R) * (ro - dr_c);
        vec3 ld = transpose(dr_R) * rd;
        if (abs(ld.z) < 1e-9) return vec4(0.0);
        float t = -lo.z / ld.z;
        if (t <= 0.0) return vec4(0.0);
        vec3 lp = lo + ld * t;
        float sc = max(objScale * 0.01, 0.001);
        p = lp.xy / sc;
        N = dr_R * vec3(0.0, 0.0, -1.0);
        if (dot(N, rd) > 0.0) N = -N;
        vec2 half_ = layerPx * 0.5 * (shapeSize * 0.01);
        vec2 e = abs(p) - half_;
        float sd = length(max(e, vec2(0.0)))
                 + min(max(e.x, e.y), 0.0);
        planeA = 1.0 - smoothstep(-2.0, 2.0, sd);
        if (planeA <= 0.001) return vec4(0.0);
    } else {
        vec2 luv = aurea_layer_uv(uv);
        p = (luv - innerPos) * layerPx;
    }
    // Extra deformation.
    int dm = int(floor(deform + 0.5));
    float da = deformAmt * 0.01;
    if (dm == 1) p.x *= 1.0 + da;
    else if (dm == 2) {
        float r0 = length(p);
        float kk = max(da, 0.001) * 2.0;
        p *= (r0 > 0.001) ? (R * tanh(r0 / R * kk) / kk) / r0 : 1.0;
    } else if (dm == 3) {
        float r0 = length(p);
        p = fx_rot(p, da * 2.2 * exp(-r0 / max(R, 1.0)));
    }
    float r = max(length(p), 0.001);
    float theta = atan(p.y, p.x);
    // Unroll toward a log-polar strip.
    float un = clamp(unroll * 0.01, 0.0, 1.0);
    if (un > 0.001) {
        vec2 strip = vec2((theta / 6.2831853) * layerPx.x,
                          log(r / R) * R * 0.55);
        strip = fx_rot(strip, unrollAngle);
        vec2 pu = mix(p, strip, un);
        r = max(length(pu), 0.001);
        theta = atan(pu.y, pu.x);
    }
    float s = clamp(innerScale * 0.01, 0.03, 0.97);
    float L = log(1.0 / s);
    float zoomT = zoom + zoomSpeed * tm;
    float depth = log(R / r) / L + zoomT;
    float level = floor(depth);
    float phase = fract(depth);
    int md = int(floor(mode + 0.5));
    float nStrands = max(float(int(floor(strands + 0.5))), 1.0);
    float sector = 0.0;
    float a01 = theta / 6.2831853 + 0.5;
    if (md == 1) sector = floor(fract(a01) * nStrands);
    float rotOff = (spin + spinSpeed * tm * 0.0174533)
                 + phase * innerRot
                 + sector * (strandRot / nStrands);
    float aSrc = theta + rotOff;
    float rSrc = R * pow(s, phase);
    vec2 pSrc = vec2(cos(aSrc), sin(aSrc)) * rSrc;
    vec2 q = innerPos + pSrc / layerPx;
    float lod = clamp(log2(max(fwidth(q.x), fwidth(q.y))
                           * max(layerPx.x, layerPx.y) + 1.0), 0.0, 6.0);
    vec4 tex = dr_tex(q, lod * 0.7);
    // Seam blend where the angle wraps.
    float seamW = 0.012 + seamSoft * 0.0004;
    float seamD = abs(fract(a01 + phase * innerRot / 6.2831853) - 0.5);
    if (seamD > 0.5 - seamW) {
        vec2 q2 = innerPos + fx_rot(pSrc, 6.2831853 * sign(innerRot + 0.001)
                                          / max(nStrands, 1.0)) / layerPx;
        tex = mix(tex, dr_tex(q2, lod * 0.7), 0.5);
    }
    if (md == 1 && sector > 0.5) {
        vec4 alt = tex;
        if (sector < 1.5 && strandLayer2_connected)
            alt = textureLod(strandLayer2, aurea_uv_from_layer(q),
                             lod * 0.7);
        else if (sector >= 1.5 && strandLayer3_connected)
            alt = textureLod(strandLayer3, aurea_uv_from_layer(q),
                             lod * 0.7);
        tex = alt;
    }
    vec4 col = fx_straight(tex);
    float hueShift = radians(levelHue) * level
                   + radians(strandHue) * sector;
    if (abs(hueShift) > 0.001) col.rgb = kx_hue(col.rgb, hueShift);
    float fog = clamp(fogAmt * 0.01 * max(level, 0.0), 0.0, 0.92);
    col.rgb = mix(col.rgb, fogColor.rgb, fog);
    float alpha = col.a;
    if (md == 0 && level > float(int(floor(maxLevels + 0.5))))
        alpha *= clamp(1.0 - (level - float(int(floor(maxLevels + 0.5)))),
                       0.0, 1.0);
    int shp = int(floor(shape + 0.5));
    if (shp == 1) {
        float rr = R * (shapeSize * 0.01);
        alpha *= 1.0 - smoothstep(rr - max(cropSoft, 1.0), rr, r);
    } else if (shp == 2) {
        vec2 half_ = layerPx * 0.5 * (shapeSize * 0.01);
        vec2 e = abs(p) - half_;
        float sd = length(max(e, vec2(0.0))) + min(max(e.x, e.y), 0.0);
        alpha *= 1.0 - smoothstep(-max(cropSoft, 1.0), 0.0, sd);
    }
    if (threeD > 0.5 && lit > 0.5) {
        vec3 Ld = kx_sundir(keyAz, keyEl);
        float dif = clamp((dot(N, Ld) + 0.4) / 1.4, 0.0, 1.0);
        vec3 env = kx_envproc(reflect(vec3(0.0, 0.0, 1.0), N),
                              roughness * 0.01, envType, Ld);
        col.rgb *= 0.35 + dif * (keyInt * 0.01) * 0.75;
        col.rgb += env * (envBright * 0.01) * (1.0 - roughness * 0.01)
                 * 0.18;
    }
    col.rgb *= exp2(exposure);
    alpha *= planeA * (opacity * 0.01);
    return vec4(col.rgb * alpha, alpha);
}
"""

DROSTE = plug(
    "power-droste", "Power Droste",
    "Spiral Droste recursion with Levels and multi-Strand modes, "
    "per-strand textures, unroll, extra deformation and 3D rotation "
    "following the comp camera.",
    [
        E("mode", "Rendering Mode", ["Levels", "Strands"], 1),
        I("strands", "Strands", 2, 1, 12),
        F("innerScale", "Inner Copy Scale (%)", 34, 3, 97),
        P("innerPos", "Inner Copy Position", [0.5, 0.5]),
        A("innerRot", "Inner Copy Rotation", 24),
        F("zoom", "Zoom (levels)", 0, -20, 20),
        F("zoomSpeed", "Zoom Speed (levels/s)", 0, -4, 4),
        A("spin", "Spiral Rotation"),
        F("spinSpeed", "Spiral Rotation Speed (deg/s)", 0, -360, 360),
        F("unroll", "Unroll (%)", 0, 0, 100),
        A("unrollAngle", "Unroll Cut Angle", 180),
        I("maxLevels", "Maximum Levels Deep", 12, 1, 40),
        LI("strandLayer2", "Strand 2 Texture Layer"),
        LI("strandLayer3", "Strand 3+ Texture Layer"),
        F("strandHue", "Hue Shift Per Strand (deg)", 0, -360, 360),
        A("strandRot", "Rotation Per Strand", 0),
        F("levelHue", "Hue Shift Per Level (deg)", 0, -180, 180),
        F("fogAmt", "Depth Fog (% per level)", 4, 0, 60),
        C("fogColor", "Depth Fog Colour", "#0A0E18"),
        E("shape", "Shape", ["Full Frame", "Circle", "Rectangle"], 0),
        F("shapeSize", "Shape Size (%)", 100, 5, 300),
        F("cropSoft", "Shape Edge Softness (px)", 3, 0, 200),
        F("seamSoft", "Seam Blend (%)", 25, 0, 100),
        E("deform", "Extra Deformation",
          ["None", "Elliptic", "Hyperbolic", "Vortex"], 0),
        F("deformAmt", "Deformation Amount (%)", 35, -200, 200),
        B("threeD", "3D Plane In Comp Camera", True),
        L("centerNull", "Plane Null (follow)", ["null"]),
        F("posX", "Position X Offset (px)", 0, -4000, 4000),
        F("posY", "Position Y Offset (px)", 0, -4000, 4000),
        F("posZ", "Position Z Offset (px)", 0, -4000, 4000),
        A("rotX", "Rotation X", -32),
        A("rotY", "Rotation Y", 14),
        A("rotZ", "Rotation Z", 0),
        F("spinY", "Spin Y (deg/s)", 0, -360, 360),
        F("objScale", "Plane Scale (%)", 108, 5, 600),
        B("lit", "Lighting", True),
        A("keyAz", "Key Light Direction", -40),
        A("keyEl", "Key Light Height", 40),
        F("keyInt", "Key Light Intensity (%)", 110, 0, 600),
        F("roughness", "Roughness (%)", 45, 0, 100),
        E("envType", "Environment",
          ["Studio", "Outdoor", "Chrome Horizon", "Sunset", "None"], 0),
        F("envBright", "Environment Intensity (%)", 70, 0, 400),
        F("exposure", "Exposure (stops)", 0, -8, 8),
        F("opacity", "Opacity (%)", 100, 0, 100),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [preset("Default"),
     preset("Classic Levels", mode=0, threeD=False, innerScale=30,
            innerRot=0, fogAmt=7, shape=1, shapeSize=96),
     preset("Endless Zoom", mode=0, threeD=False, zoomSpeed=0.35,
            innerScale=36, innerRot=18, spinSpeed=6),
     preset("Four Strand Spiral", strands=4, innerRot=42, strandHue=38,
            strandRot=30, rotX=-18),
     preset("Flat Kaleidoscope Spiral", threeD=False, strands=6,
            innerScale=46, innerRot=60, strandHue=55, fogAmt=0),
     preset("Unrolled Strip", unroll=100, threeD=False, innerScale=40,
            innerRot=12, shape=2),
     preset("Half Unroll", unroll=52, rotX=-22, rotY=26, innerRot=30),
     preset("Vortex Deform", deform=3, deformAmt=80, strands=3,
            innerScale=42),
     preset("Hyperbolic Well", deform=2, deformAmt=65, mode=0,
            threeD=False, fogAmt=10, fogColor="#000000"),
     preset("Elliptic Tilt", deform=1, deformAmt=55, rotX=-44, rotY=-20,
            strands=2),
     preset("Rainbow Levels", mode=0, threeD=False, levelHue=36,
            innerScale=38, fogAmt=0),
     preset("Deep Fog Tunnel", mode=0, innerScale=24, fogAmt=16,
            fogColor="#05070D", rotX=-12, maxLevels=20),
     preset("Chrome Lit Plane", envType=2, envBright=150, roughness=12,
            keyInt=160, rotX=-38, rotY=30),
     preset("Spinning 3D Spiral", spinY=22, zoomSpeed=0.18, strands=3,
            strandHue=24, rotX=-26)],
    [{"body": DROSTE_BODY}], margin=256, kind="shader3d")


# --- Fractal Noise 3D -------------------------------------------------------
FRACTAL_BODY = r"""
vec3 fn_c; mat3 fn_R; mat3 fn_Ri; float fn_t;
float fn_hash3(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.17, 0.13));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float fn_vnoise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    vec3 u = f * f * (3.0 - 2.0 * f);
    float n000 = fn_hash3(i);
    float n100 = fn_hash3(i + vec3(1.0, 0.0, 0.0));
    float n010 = fn_hash3(i + vec3(0.0, 1.0, 0.0));
    float n110 = fn_hash3(i + vec3(1.0, 1.0, 0.0));
    float n001 = fn_hash3(i + vec3(0.0, 0.0, 1.0));
    float n101 = fn_hash3(i + vec3(1.0, 0.0, 1.0));
    float n011 = fn_hash3(i + vec3(0.0, 1.0, 1.0));
    float n111 = fn_hash3(i + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(n000, n100, u.x), mix(n010, n110, u.x), u.y),
               mix(mix(n001, n101, u.x), mix(n011, n111, u.x), u.y), u.z);
}
float fn_gnoise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float v = 0.0;
    for (int z = 0; z < 2; ++z)
    for (int y = 0; y < 2; ++y)
    for (int x = 0; x < 2; ++x) {
        vec3 g = vec3(float(x), float(y), float(z));
        vec3 h = vec3(fn_hash3(i + g), fn_hash3(i + g + 19.19),
                      fn_hash3(i + g + 7.31)) * 2.0 - 1.0;
        vec3 d = f - g;
        float w = mix(1.0 - u.x, u.x, g.x) * mix(1.0 - u.y, u.y, g.y)
                * mix(1.0 - u.z, u.z, g.z);
        v += w * dot(h, d);
    }
    return clamp(v * 0.9 + 0.5, 0.0, 1.0);
}
float fn_worley(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    float dmin = 8.0;
    for (int z = -1; z <= 1; ++z)
    for (int y = -1; y <= 1; ++y)
    for (int x = -1; x <= 1; ++x) {
        vec3 g = vec3(float(x), float(y), float(z));
        vec3 o = vec3(fn_hash3(i + g), fn_hash3(i + g + 3.7),
                      fn_hash3(i + g + 9.1));
        vec3 d = g + o - f;
        dmin = min(dmin, dot(d, d));
    }
    return clamp(1.0 - sqrt(dmin), 0.0, 1.0);
}
float fn_base(vec3 p) {
    int nt = int(floor(noiseType + 0.5));
    if (nt == 1) return fn_gnoise(p);
    if (nt == 2) return fn_worley(p);
    return fn_vnoise(p);
}
// Fractal field value 0..1 (before density shaping) at local point lp.
float fn_field(vec3 lp) {
    float feat = max(featureSize, 1.0) * 100.0 / max(scaleAmt, 1.0);
    vec3 p = lp / feat;
    p += vec3(offsetX, offsetY, evolution * 40.0) / feat;
    p += vec3(windX, windY, 0.0) * fn_t / feat;
    p.z += fn_t * evoSpeed * 0.0174533 * 2.0;
    p += vec3(seed * 13.73, seed * 7.91, seed * 3.17);
    int ft = int(floor(fractalType + 0.5));
    if (ft == 4) {
        vec3 w = vec3(fn_vnoise(p + 11.3), fn_vnoise(p + 27.7),
                      fn_vnoise(p + 5.1)) - 0.5;
        p += w * 1.6;
    }
    float amp = 1.0, norm = 0.0, sum = 0.0;
    float gain = clamp(subInfluence * 0.01, 0.05, 0.95);
    float lac = clamp(subScaling * 0.01, 0.2, 4.0) * 4.0;
    int oct = int(clamp(floor(complexity + 0.5), 1.0, 7.0));
    vec3 q = p;
    for (int i = 0; i < 7; ++i) {
        if (i >= oct) break;
        float n = fn_base(q);
        if (ft == 1) n = abs(n * 2.0 - 1.0);
        else if (ft == 2) n = 1.0 - abs(n * 2.0 - 1.0);
        else if (ft == 3) n = abs(n * 2.0 - 1.0) * abs(n * 2.0 - 1.0);
        sum += amp * n;
        norm += amp;
        amp *= gain;
        q = q * lac + vec3(17.1, 9.7, 13.3);
        q.xy = fx_rot(q.xy, subRotation);
    }
    float v = sum / max(norm, 0.001);
    if (ft == 2) v = v * v * 1.35;
    v = (v - 0.5) * (contrast * 0.01) + 0.5;
    int ov = int(floor(overflow + 0.5));
    if (ov == 0) v = clamp(v, 0.0, 1.0);
    else if (ov == 1) v = v / (1.0 + abs(v)) * 1.6;
    else v = abs(fract(v * 0.5) * 2.0 - 1.0);
    if (invertNoise > 0.5) v = 1.0 - v;
    return clamp(v, 0.0, 1.0);
}
float fn_geomfall(vec3 lp) {
    vec3 h = vec3(sizeX, sizeY, sizeZ) * 0.5;
    int gm = int(floor(geometry + 0.5));
    float soft = max(edgeSoft * 0.01, 0.01);
    if (gm == 1) {
        vec3 q = lp / max(h, vec3(1.0));
        return 1.0 - smoothstep(1.0 - soft, 1.0, length(q));
    }
    if (gm == 2) {
        float rad = length(lp.xz / max(h.xz, vec2(1.0)));
        float yy = abs(lp.y) / max(h.y, 1.0);
        return (1.0 - smoothstep(1.0 - soft, 1.0, rad))
             * (1.0 - smoothstep(1.0 - soft, 1.0, yy));
    }
    if (gm == 3) {
        float top = smoothstep(h.y, h.y - soft * sizeY, lp.y);
        float rad = length(lp.xz / max(h.xz, vec2(1.0)));
        return top * (1.0 - smoothstep(1.0 - soft, 1.0, rad));
    }
    vec3 q = abs(lp) / max(h, vec3(1.0));
    float m = max(q.x, max(q.y, q.z));
    return 1.0 - smoothstep(1.0 - soft, 1.0, m);
}
float fn_density(vec3 lp, out float v) {
    v = fn_field(lp);
    float d = pow(clamp((v - 0.38) / 0.62, 0.0, 1.0),
                  max(densityGamma * 0.01, 0.05));
    return d * fn_geomfall(lp) * (densityAmt * 0.01);
}
vec3 fn_color(float v, vec3 lp) {
    int cm = int(floor(colorMode + 0.5));
    if (cm == 0) return cloudColor.rgb;
    if (cm == 2) {
        float hh = clamp(0.5 - lp.y / max(sizeY, 1.0), 0.0, 1.0);
        return mix(colLow.rgb, colHigh.rgb, hh);
    }
    return mix(colLow.rgb, colHigh.rgb, smoothstep(0.25, 0.9, v));
}
vec4 aurea_main(vec2 uv) {
    fn_t = aurea.time.x;
    fn_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0)
         + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0),
                  aurea_layer_axis(centerNull, 1),
                  aurea_layer_axis(centerNull, 2));
        fn_c = aurea_layer_position(centerNull)
             + nb * vec3(posX, posY, posZ);
    }
    fn_R = nb * kx_rotmat(vec3(rotX, rotY, rotZ));
    fn_Ri = transpose(fn_R);
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    vec3 lo = fn_Ri * (ro - fn_c);
    vec3 ld = fn_Ri * rd;
    vec3 h = vec3(sizeX, sizeY, sizeZ) * 0.5;
    int gm = int(floor(geometry + 0.5));
    float t0 = 0.0, t1 = 20000.0;
    if (gm == 1) {
        vec3 o = lo / max(h, vec3(1.0)), d = ld / max(h, vec3(1.0));
        float qa = dot(d, d), qb = dot(o, d), qc = dot(o, o) - 1.0;
        float disc = qb * qb - qa * qc;
        if (disc < 0.0) return vec4(0.0);
        float sq = sqrt(disc);
        t0 = max((-qb - sq) / qa, 0.0);
        t1 = (-qb + sq) / qa;
    } else {
        vec3 iv = 1.0 / (abs(ld) + 1e-9) * sign(ld + 1e-12);
        vec3 hh = h;
        if (gm == 3) hh.xz = vec2(1e6);
        vec3 ta = (-hh - lo) * iv, tb = (hh - lo) * iv;
        vec3 mn = min(ta, tb), mx = max(ta, tb);
        t0 = max(max(mn.x, max(mn.y, mn.z)), 0.0);
        t1 = min(min(mx.x, min(mx.y, mx.z)), 20000.0);
    }
    if (gm == 3) {
        float br = length(h);
        float qa = dot(ld, ld), qb = dot(lo, ld);
        float qc = dot(lo, lo) - br * br;
        float disc = qb * qb - qa * qc;
        if (disc < 0.0) return vec4(0.0);
        t1 = min(t1, (-qb + sqrt(disc)) / qa);
        t0 = max(t0, (-qb - sqrt(disc)) / qa);
    }
    if (sceneOcclude > 0.5) {
#if defined(AUREA_DEPTH_VALID) && AUREA_DEPTH_VALID
        t1 = min(t1, aurea_depth(uv));
#endif
    }
    if (t1 <= t0) return vec4(0.0);
    int q = int(floor(quality + 0.5));
    int steps = q == 0 ? 16 : (q == 1 ? 24 : 32);
    float dt = (t1 - t0) / float(steps);
    float jit = fx_hash(gl_FragCoord.xy + seed * 31.7);
    vec3 L = kx_sundir(keyAz, keyEl);
    vec3 Ll = fn_Ri * L;
    float cosT = dot(rd, L);
    float g = clamp(scatterG * 0.01, -0.9, 0.9);
    float phase = (1.0 - g * g)
                / pow(max(1.0 + g * g - 2.0 * g * cosT, 0.001), 1.5)
                * 0.25;
    vec3 key = keyColor.rgb * (keyInt * 0.01);
    vec3 amb = ambColor.rgb * (ambInt * 0.01);
    float ext = extinction * 0.0016;
    vec3 T = vec3(1.0), acc = vec3(0.0);
    float t = t0 + dt * jit;
    for (int i = 0; i < 32; ++i) {
        if (i >= steps || max(T.r, max(T.g, T.b)) < 0.004) break;
        vec3 lp = lo + ld * t;
        float v;
        float d = fn_density(lp, v);
        if (d > 0.001) {
            float vl;
            float dl = fn_density(lp + Ll * dt * 1.6, vl);
            float silver = clamp(1.0 - dl * 2.4, 0.0, 1.0);
            vec3 alb = fn_color(v, lp);
            vec3 Lin = amb + key * phase
                     * (0.35 + 0.65 * silver)
                     * (0.55 + 0.45 * clamp(v * 1.6, 0.0, 1.0));
            Lin += alb * (emission * 0.01);
            float sig = d * ext;
            float tr = exp(-sig * dt);
            acc += T * alb * Lin * (1.0 - tr);
            T *= tr;
        }
        t += dt;
    }
    float alpha = clamp(1.0 - (T.r + T.g + T.b) / 3.0, 0.0, 1.0)
                * (opacity * 0.01);
    vec3 col = acc * exp2(exposure) * (opacity * 0.01);
    int om = int(floor(outMode + 0.5));
    if (om == 1) return vec4(vec3(alpha), 1.0);
    if (om == 2) return vec4(col, 1.0);
    if (obstacleLayer_connected) {
        vec4 ob = textureLod(obstacleLayer, uv, 0.0);
        float cut = clamp(ob.a, 0.0, 1.0) * (obstacleAmt * 0.01);
        col *= 1.0 - cut;
        alpha *= 1.0 - cut;
    }
    return vec4(col, alpha);
}
"""

FRACTAL_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    return textureLod(fxa, uv, 0.0);
}
"""

FRACTAL = plug(
    "fractal-noise-3d", "Fractal Noise 3D",
    "Generates a true 3D volumetric fractal cloud that reacts to the "
    "comp camera and key light, for clouds, fog and atmosphere in 3D "
    "composites, with an obstacle layer and scene-depth occlusion.",
    [
        E("fractalType", "Fractal Type",
          ["Basic", "Turbulent", "Ridged", "Billow", "Domain Warp"], 4),
        E("noiseType", "Noise Type", ["Value", "Gradient", "Worley"], 0),
        B("invertNoise", "Invert", False),
        F("contrast", "Contrast", 165, 0, 600),
        E("overflow", "Overflow", ["Clip", "Soft Clip", "Wrap"], 1),
        F("scaleAmt", "Scale (%)", 100, 1, 1000),
        F("featureSize", "Base Feature Size (px)", 300, 8, 4000),
        F("offsetX", "Offset Turbulence X (px)", 0, -8000, 8000),
        F("offsetY", "Offset Turbulence Y (px)", 0, -8000, 8000),
        F("windX", "Wind X (px/s)", 26, -2000, 2000),
        F("windY", "Wind Y (px/s)", 0, -2000, 2000),
        F("complexity", "Complexity", 5, 1, 7),
        F("subInfluence", "Sub Influence (%)", 55, 5, 95),
        F("subScaling", "Sub Scaling (%)", 50, 20, 100),
        A("subRotation", "Sub Rotation", 18),
        A("evolution", "Evolution"),
        F("evoSpeed", "Evolution Speed (deg/s)", 14, -360, 360),
        I("seed", "Random Seed", 3, 0, 9999),
        E("geometry", "Geometry",
          ["Box", "Sphere", "Cylinder", "Horizontal"], 1),
        L("centerNull", "Volume Null (follow)", ["null"]),
        F("posX", "Position X Offset (px)", 0, -6000, 6000),
        F("posY", "Position Y Offset (px)", 30, -6000, 6000),
        F("posZ", "Position Z Offset (px)", 0, -6000, 6000),
        A("rotX", "Volume Rotation X"),
        A("rotY", "Volume Rotation Y", 12),
        A("rotZ", "Volume Rotation Z"),
        F("sizeX", "Size X / Diameter (px)", 1500, 10, 12000),
        F("sizeY", "Size Y / Thickness (px)", 860, 10, 12000),
        F("sizeZ", "Size Z (px)", 1500, 10, 12000),
        F("edgeSoft", "Edge Softness (%)", 55, 1, 100),
        F("densityAmt", "Density (%)", 115, 0, 600),
        F("densityGamma", "Density Curve (%)", 135, 10, 500),
        F("extinction", "Light Extinction", 60, 0, 400),
        F("opacity", "Opacity (%)", 100, 0, 100),
        E("colorMode", "Colour", ["Single Colour", "Density Ramp",
                                  "Height Ramp"], 1),
        C("cloudColor", "Cloud Colour", "#FFFFFF"),
        C("colLow", "Low Colour", "#4E5A72"),
        C("colHigh", "High Colour", "#FFF3E0"),
        C("ambColor", "Ambient Colour", "#AFC4E6"),
        F("ambInt", "Ambient Intensity (%)", 30, 0, 400),
        A("keyAz", "Key Light Direction", 62),
        A("keyEl", "Key Light Height", 34),
        C("keyColor", "Key Light Colour", "#FFF1DC"),
        F("keyInt", "Key Light Intensity (%)", 230, 0, 1000),
        F("scatterG", "Forward Scattering (%)", 42, -90, 90),
        F("emission", "Self Illumination (%)", 0, 0, 400),
        LI("obstacleLayer", "Obstacle Layer (alpha)"),
        F("obstacleAmt", "Obstacle Amount (%)", 100, 0, 100),
        B("sceneOcclude", "Scene Occludes Volume", True),
        E("quality", "Raytrace Quality", ["Draft", "Normal", "High"], 1),
        F("exposure", "Exposure (stops)", 0, -8, 8),
        E("outMode", "Output", ["Shaded", "Density (alpha)",
                                "Colour Only"], 0),
    ],
    [preset("Default"),
     preset("Horizon Cloud Deck", geometry=3, sizeX=4200, sizeY=340,
            sizeZ=4200, posY=330, featureSize=420, windX=42,
            densityAmt=95),
     preset("Storm Cell", fractalType=2, contrast=230, densityAmt=170,
            colLow="#2C3444", colHigh="#C9D2DE", keyInt=150, ambInt=18),
     preset("Golden Hour Fog", geometry=3, sizeY=520, posY=260,
            keyAz=-78, keyEl=10, keyColor="#FFB066", colLow="#6B4A5E",
            colHigh="#FFD9A8", scatterG=72),
     preset("Wispy Cirrus", densityAmt=55, densityGamma=210,
            featureSize=520, complexity=6, subInfluence=68,
            opacity=72),
     preset("Billow Cumulus", fractalType=3, featureSize=240,
            densityAmt=150, contrast=190, keyInt=280),
     preset("Turbulent Smoke", fractalType=1, colorMode=0,
            cloudColor="#8A8D91", densityAmt=130, windX=70,
            evoSpeed=42),
     preset("Nebula", colorMode=1, colLow="#1B1040", colHigh="#B46BE0",
            emission=38, ambColor="#33255E", ambInt=42, keyColor="#8FD0FF",
            densityAmt=90),
     preset("Box Fog Volume", geometry=0, sizeX=1200, sizeY=700,
            sizeZ=1200, edgeSoft=24, densityAmt=80, opacity=82),
     preset("Cylinder Vortex", geometry=2, sizeX=950, sizeY=1100,
            sizeZ=950, subRotation=55, evoSpeed=70),
     preset("Backlit Silver Lining", keyAz=168, keyEl=22, scatterG=84,
            keyInt=340, densityAmt=105),
     preset("Inverted Cavern", invertNoise=True, fractalType=2,
            colLow="#14100C", colHigh="#7A5C38", keyInt=180),
     preset("Worley Cells", noiseType=2, fractalType=0, featureSize=210,
            complexity=3, densityAmt=125),
     preset("Thin Mist Layer", geometry=3, sizeY=190, posY=390,
            densityAmt=42, opacity=55, featureSize=640, windX=18)],
    [{"target": "fxa", "scale": 0.5, "body": FRACTAL_BODY},
     {"inputs": {"fxa": "fxa"}, "body": FRACTAL_PASS2}],
    margin=256, kind="shader3d", scene_depth="half")


# --- Bokeh ------------------------------------------------------------------
BOKEH_PASS1 = r"""
// HDR highlight expansion pre-pass (half resolution).
vec4 aurea_main(vec2 uv) {
    vec4 s = fx_src(uv);
    vec4 st = fx_straight(s);
    float l = fx_luma(st.rgb);
    float th = hiThresh * 0.01;
    float over = smoothstep(th, th + 0.35, l);
    float gain = 1.0 + over * (hiExpansion * 0.01) * (hiBoost - 1.0);
    vec3 rgb = st.rgb * gain;
    rgb = kx_sat(rgb, mix(1.0, hiSat * 0.01, over));
    rgb *= exp2(bokehExposure);
    return vec4(rgb * s.a, s.a);
}
"""

BOKEH_PASS2 = r"""
float bk_depth(vec2 uv) {
    int ds = int(floor(depthSource + 0.5));
    if (ds == 0) return 0.5;
    if (ds == 1 && depthLayer_connected) {
        vec4 d = textureLod(depthLayer, uv, 0.0);
        int ch = int(floor(depthChannel + 0.5));
        float v = ch == 0 ? fx_luma(fx_straight(d).rgb)
                : ch == 1 ? d.a
                : ch == 2 ? fx_straight(d).r : fx_straight(d).b;
        return invertDepth > 0.5 ? 1.0 - v : v;
    }
    if (ds == 2) {
        vec2 d = (uv - tiltCenter) * aurea.region.zw;
        vec2 dir = vec2(sin(tiltAngle), -cos(tiltAngle));
        float dist = abs(dot(d, vec2(-dir.y, dir.x)));
        float w = max(tiltWidth, 1.0);
        return clamp(0.5 + (dist - w) / (w * 2.2), 0.0, 1.0);
    }
    if (ds == 3) {
        vec2 d = (uv - focusPoint0) * aurea.region.zw;
        float rr = length(d) / max(0.5 * min(aurea.region.z,
                                              aurea.region.w), 1.0);
        return clamp(rr * 0.85, 0.0, 1.0);
    }
    vec4 s = fx_src(uv);
    return clamp(fx_luma(fx_straight(s).rgb), 0.0, 1.0);
}
float bk_focal(vec2 uv) {
    if (int(floor(depthSource + 0.5)) == 3
        && useFocusPoint < 0.5) return 0.0;
    if (useFocusPoint > 0.5) {
        vec2 fp = mix(focusPoint0, focusPoint1, focusInterp * 0.01);
        return bk_depth(fp);
    }
    return clamp(focalDistance * 0.5 + 0.5, -0.5, 1.5);
}
float bk_coc_d(float d, float focal) {
    if (int(floor(depthSource + 0.5)) == 0) return blurRadius;
    float diff = d - focal;
    float range_ = max(focusRange * 0.01, 0.001);
    float amt = smoothstep(range_ * 0.4, range_ * 0.4 + 0.55, abs(diff));
    float side = diff < 0.0 ? nearScale * 0.01 : farScale * 0.01;
    return blurRadius * amt * side;
}
// Iris shape radius factor for a unit-disc sample at angle a, radius t.
float bk_shape(float a, float t) {
    float v = clamp(vertices, 2.0, 24.0);
    float seg = 6.2831853 / v;
    float aa = mod(a - irisRot, seg) - seg * 0.5;
    float poly = cos(seg * 0.5) / max(cos(aa), 0.05);
    float round_ = clamp(roundness * 0.01, -1.0, 1.0);
    float star = 0.42 + 0.58 * pow(abs(sin(aa * v * 0.5)), 1.5);
    float shape = round_ >= 0.0 ? mix(poly, 1.0, round_)
                                : mix(poly, star, -round_);
    return shape;
}
vec4 aurea_main(vec2 uv) {
    float focal = bk_focal(uv);
    float depth0 = bk_depth(uv);
    float coc0 = bk_coc_d(depth0, focal);
    vec4 center = textureLod(fxa, uv, 0.0);
    int q = int(floor(quality + 0.5));
    int taps = q == 0 ? 16 : (q == 1 ? 32 : 48);
    vec2 ctrPx = (uv - vec2(0.5)) * aurea.region.zw;
    float cat = clamp(catEye * 0.01, 0.0, 1.0)
              * clamp(length(ctrPx) / max(0.62 * length(aurea.region.zw),
                                           1.0), 0.0, 1.0);
    vec2 catDir = length(ctrPx) > 1.0 ? normalize(ctrPx) : vec2(1.0, 0.0);
    vec4 sum = center;
    float wsum = 1.0;
    float maxR = max(blurRadius * max(nearScale, farScale) * 0.01, 1.0);
    for (int i = 0; i < 48; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + seed * 0.618;
        float rr = sqrt(t);
        vec2 off = vec2(cos(a), sin(a)) * rr;
        off.x *= 1.0 + irisAspect * 0.01;
        off = fx_rot(off, irisRot * 0.35);
        float shapeF = bk_shape(a, rr);
        vec2 offPx = off * maxR * shapeF;
        // Cat's-eye: squeeze the iris tangentially toward frame edges.
        float along = dot(offPx, catDir);
        vec2 tang = offPx - catDir * along;
        offPx = catDir * along * (1.0 - cat * 0.55) + tang;
        vec2 suv = uv + fx_uv(offPx);
        float depthS = bk_depth(suv);
        float cocS = bk_coc_d(depthS, focal);
        float dist = length(off) * maxR;
        float w = smoothstep(dist - maxR * 0.14, dist + 1.0,
                             max(cocS, coc0 * 0.55));
        if (removeEdgeLeak > 0.5) {
            float dd = abs(depthS - depth0);
            float edge = smoothstep(edgeThreshold * 0.01,
                                    edgeThreshold * 0.01 + 0.22, dd);
            float nearer = depthS < depth0 ? 1.0 : 0.0;
            w *= 1.0 - edge * nearer * 0.92;
        }
        if (shapeLayer_connected) {
            vec2 squv = vec2(0.5) + off * 0.5
                      / max(shapeZoom * 0.01, 0.01);
            vec4 sh = textureLod(shapeLayer, squv, 0.0);
            int ch = int(floor(shapeChannel + 0.5));
            float sv = ch == 0 ? sh.a : fx_luma(fx_straight(sh).rgb);
            if (shapeInvert > 0.5) sv = 1.0 - sv;
            w *= mix(1.0, clamp(sv, 0.0, 1.0), customShapeMix * 0.01);
        }
        float bubbleW = 1.0 + (bubble * 0.01)
                      * smoothstep(0.55, 1.0, rr) * 1.6;
        float dust = 1.0 - (irisDust * 0.01)
                   * step(0.86, fx_hash(vec2(float(i), seed * 7.0)));
        w *= bubbleW * dust;
        vec4 s = textureLod(fxa, suv, 0.0);
        if (chromAb > 0.5) {
            vec2 ca = fx_uv(offPx) * (chromAb * 0.0016);
            s.r = textureLod(fxa, suv + ca, 0.0).r;
            s.b = textureLod(fxa, suv - ca, 0.0).b;
        }
        sum += s * w;
        wsum += w;
    }
    vec4 blurred = sum / wsum;
    // Keep in-focus areas at full resolution (pre-pass is half res).
    vec4 sharpS = fx_src(uv);
    vec4 sharpSt = fx_straight(sharpS);
    float sl = fx_luma(sharpSt.rgb);
    float sth = hiThresh * 0.01;
    float sover = smoothstep(sth, sth + 0.35, sl);
    sharpSt.rgb *= 1.0 + sover * (hiExpansion * 0.01) * (hiBoost - 1.0);
    sharpSt.rgb *= exp2(bokehExposure);
    vec4 sharp = vec4(sharpSt.rgb * sharpS.a, sharpS.a);
    float bf = smoothstep(0.75, max(maxR * 0.4, 1.5), coc0);
    blurred = mix(sharp, blurred, bf);
    // Flare streaks from bright areas along a few arms.
    if (flareAmount > 0.5) {
        vec3 fl = vec3(0.0);
        int arms = int(clamp(floor(flareArms + 0.5), 2.0, 8.0));
        for (int i = 0; i < 8; ++i) {
            if (i >= arms) break;
            float a = float(i) / float(arms) * 6.2831853 + flareRot;
            for (int j = 0; j < 2; ++j) {
                float d = flareLength * (0.35 + 0.45 * float(j));
                vec2 suv = uv + fx_uv(vec2(cos(a), sin(a)) * d);
                vec4 s = textureLod(fxa, suv, 0.0);
                float l = fx_luma(fx_straight(s).rgb);
                float over = smoothstep(flareThresh * 0.01, 1.4, l);
                fl += fx_straight(s).rgb * over
                    * exp(-float(j) * (flareFall * 0.02));
            }
        }
        blurred.rgb += fl * flareColor.rgb * (flareAmount * 0.01) * 0.16
                     * blurred.a;
    }
    // Tonal compression of the HDR expansion.
    vec4 st = fx_straight(blurred);
    float l = fx_luma(st.rgb);
    float comp = l > 0.001 ? (1.0 - exp(-l * 1.35)) / (l * 1.35) : 1.0;
    float toneAmt = clamp(hiExpansion * 0.01, 0.0, 1.0);
    st.rgb *= mix(1.0, comp * 1.22, toneAmt * 0.75);
    int om = int(floor(outMode + 0.5));
    if (om == 1) {
        float v = clamp(coc0 / max(maxR, 1.0), 0.0, 1.0);
        return vec4(vec3(v), 1.0);
    }
    if (om == 2) return vec4(vec3(depth0), 1.0);
    float mixAmt = clamp(blurMix * 0.01, 0.0, 1.0);
    vec4 orig = fx_src(uv);
    vec4 outc = vec4(st.rgb * st.a, st.a);
    return mix(orig, outc, mixAmt);
}
"""

BOKEH = plug(
    "bokeh", "Bokeh",
    "Cinematic lens blur with a fully parametric iris (vertices, "
    "roundness, star shapes, custom shape layer), depth-map depth of "
    "field, HDR highlight rendering and flares.",
    [
        F("blurRadius", "Blur Radius (px)", 26, 0, 300),
        E("quality", "Quality", ["Fast (16 taps)", "Normal (32 taps)",
                                 "High (48 taps)"], 1),
        F("vertices", "Vertices", 6, 2, 24),
        F("roundness", "Roundness (%)", 35, -100, 100),
        A("irisRot", "Iris Rotation"),
        F("irisAspect", "Iris Aspect (anamorphic %)", 0, -80, 200),
        LI("shapeLayer", "Custom Shape Layer"),
        E("shapeChannel", "Shape Channel", ["Alpha", "Luminance"], 0),
        B("shapeInvert", "Invert Shape", False),
        F("customShapeMix", "Custom Shape Mix (%)", 100, 0, 100),
        F("shapeZoom", "Shape Size In Layer (%)", 100, 5, 400),
        F("bubble", "Edge Brightness / Soap Bubble (%)", 12, -100, 300),
        F("catEye", "Cat's Eye Vignetting (%)", 18, 0, 100),
        F("chromAb", "Chromatic Aberration (%)", 8, 0, 200),
        F("irisDust", "Iris Dust (%)", 0, 0, 100),
        E("depthSource", "Depth Source",
          ["Uniform Blur", "Depth Layer", "Tilt-Shift", "Radial",
           "Luminance"], 0),
        LI("depthLayer", "Depth Layer"),
        E("depthChannel", "Depth Channel",
          ["Luminance", "Alpha", "Red", "Blue"], 0),
        B("invertDepth", "Invert Depth (white = near)", False),
        F("focalDistance", "Focal Distance", 0, -1, 2),
        B("useFocusPoint", "Use Focus Point", False),
        P("focusPoint0", "Focus Point 0", [0.5, 0.5]),
        P("focusPoint1", "Focus Point 1", [0.5, 0.35]),
        F("focusInterp", "Focus Point 0-1 Interpolation (%)", 0, 0, 100),
        F("focusRange", "In-Focus Range (%)", 6, 0, 100),
        F("nearScale", "Near Blur (%)", 100, 0, 300),
        F("farScale", "Far Blur (%)", 100, 0, 300),
        P("tiltCenter", "Tilt-Shift Centre", [0.5, 0.55]),
        A("tiltAngle", "Tilt-Shift Angle"),
        F("tiltWidth", "Tilt-Shift Focus Width (px)", 130, 1, 2000),
        B("removeEdgeLeak", "Remove Edge Leak", True),
        F("edgeThreshold", "Detect Edge Threshold (%)", 8, 0, 100),
        F("hiThresh", "Highlight Threshold (%)", 72, 0, 200),
        F("hiExpansion", "HDR Highlight Expansion (%)", 85, 0, 300),
        F("hiBoost", "Highlight Boost (x)", 2.6, 1, 12),
        F("hiSat", "Highlight Saturation (%)", 105, 0, 300),
        F("bokehExposure", "Bokeh Exposure (stops)", 0, -6, 6),
        F("flareAmount", "Flare Amount (%)", 0, 0, 300),
        F("flareThresh", "Flare Threshold (%)", 88, 0, 200),
        I("flareArms", "Flare Rays", 6, 2, 8),
        F("flareLength", "Flare Length (px)", 150, 1, 1200),
        A("flareRot", "Flare Rotation", 15),
        F("flareFall", "Flare Falloff", 40, 1, 200),
        C("flareColor", "Flare Colour", "#FFFFFF"),
        E("outMode", "Output", ["Blurred", "Blur Map", "Depth Map"], 0),
        F("blurMix", "Blur Mix (%)", 100, 0, 100),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [preset("Default"),
     preset("Creamy Portrait", depthSource=3, blurRadius=38,
            vertices=9, roundness=78, bubble=4, catEye=8,
            focusRange=16),
     preset("Hexagon Night Lights", vertices=6, roundness=2,
            blurRadius=44, hiExpansion=150, hiBoost=4.2, bubble=38),
     preset("Star Highlights", vertices=5, roundness=-72,
            blurRadius=40, flareAmount=55, hiBoost=3.6),
     preset("Anamorphic Oval", irisAspect=85, vertices=12,
            roundness=85, blurRadius=34, chromAb=22, catEye=30),
     preset("Tilt-Shift Miniature", depthSource=2, blurRadius=42,
            tiltWidth=95, tiltAngle=8, vertices=8, roundness=60),
     preset("Depth Map DOF", depthSource=1, blurRadius=52,
            focalDistance=0.25, focusRange=10, nearScale=130),
     preset("Soap Bubble", bubble=120, vertices=14, roundness=92,
            blurRadius=48, hiSat=150),
     preset("Vintage Swirl Edge", catEye=78, vertices=7, roundness=18,
            blurRadius=36, chromAb=30, irisDust=22),
     preset("Dreamy Glow Blur", blurRadius=60, hiExpansion=190,
            hiBoost=5, bokehExposure=0.35, blurMix=82),
     preset("Sharp Subject Soft Back", depthSource=3, blurRadius=56,
            farScale=150, nearScale=35, focusRange=22),
     preset("Flare Festival", flareAmount=130, flareArms=8,
            flareLength=260, blurRadius=30, hiExpansion=140),
     preset("Custom Shape Ready", customShapeMix=100, shapeZoom=80,
            blurRadius=46, vertices=4, roundness=-20),
     preset("Subtle Lens Softness", blurRadius=9, vertices=10,
            roundness=88, hiExpansion=35, bubble=0, catEye=4)],
    [{"target": "fxa", "scale": 0.5, "body": BOKEH_PASS1},
     {"inputs": {"fxa": "fxa"}, "body": BOKEH_PASS2}],
    margin=220, kind="shader")


# --- PixelBlend Accelerator -------------------------------------------------
PB_PASS1 = r"""
// Half-resolution blurred source shared by blur-based kernels.
vec4 aurea_main(vec2 uv) {
    int q = int(floor(quality + 0.5));
    int taps = q == 0 ? 12 : (q == 1 ? 24 : 32);
    return fx_blur_src(uv, max(blurRadius, 0.5), taps);
}
"""

PB_PASS2 = r"""
vec4 pb_raw(vec2 q) {
    vec2 e = q;
    if (tile > 0.5) e = fract(e);
    return fx_src(e);
}
vec4 pb_st(vec2 q) {
    vec4 s = fx_straight(pb_raw(q));
    s.rgb = (s.rgb * (preBrightness * 0.01) - vec3(0.18))
          * (preContrast * 0.01) + vec3(0.18);
    return vec4(max(s.rgb, vec3(0.0)), s.a);
}
vec4 pb_layer2(vec2 q) {
    if (!layer2_connected) return pb_st(q);
    vec4 s = fx_straight(textureLod(layer2, q, 0.0));
    return s;
}
float pb_luma(vec3 c) { return fx_luma(c); }
vec4 aurea_main(vec2 uv) {
    float tm = aurea.time.x;
    vec2 px = fx_px(uv);
    vec2 ctr = fx_px(center) + vec2(offsetX, offsetY);
    vec2 d = px - ctr;
    d.x /= max(1.0 + aspect * 0.01, 0.05);
    float dist = length(d);
    float rad = max(radius, 1.0);
    float fall = pow(clamp(1.0 - dist / rad, 0.0, 1.0),
                     max(falloff * 0.01, 0.05));
    float amt = amount * 0.01;
    float ang = angle + radians(rotSpeed) * tm + phase * 6.2831853;
    vec4 src = pb_st(uv);
    vec4 outc = src;
    int k = int(floor(kernel + 0.5));
    vec2 luv = aurea_layer_uv(uv);
    if (k == 0) {           // Twirl
        float tw = ang * amt * fall;
        vec2 q = ctr + fx_rot(px - ctr, tw);
        outc = pb_st(fx_uv(q));
    } else if (k == 1) {    // Pinch / Bulge
        float f = 1.0 + amt * fall * (amt >= 0.0 ? 1.4 : 0.75);
        vec2 q = ctr + (px - ctr) * f;
        outc = pb_st(fx_uv(q));
    } else if (k == 2) {    // Spherize
        float rr = clamp(dist / rad, 0.0, 1.0);
        float sph = sqrt(max(1.0 - rr * rr, 0.0));
        float f = mix(1.0, rr / max(1.0 - sph * 0.72, 0.05),
                      clamp(amt, 0.0, 1.5) * step(dist, rad));
        vec2 q = ctr + (px - ctr) * f;
        outc = pb_st(fx_uv(q));
        if (dist > rad && softness > 50.0) outc.a = 0.0;
    } else if (k == 3) {    // Ripple
        float w = sin(dist / max(wavelength, 1.0) * 6.2831853
                      - tm * speed * 6.2831853);
        vec2 dir = dist > 0.001 ? d / dist : vec2(1.0, 0.0);
        vec2 q = px + dir * w * size * amt * fall;
        outc = pb_st(fx_uv(q));
    } else if (k == 4) {    // Wave
        vec2 q = px + vec2(
            sin(px.y / max(wavelength, 1.0) * 6.2831853
                + tm * speed * 6.2831853) * size,
            cos(px.x / max(wavelength, 1.0) * 6.2831853
                + tm * speed * 6.2831853) * size * 0.7) * amt;
        outc = pb_st(fx_uv(q));
    } else if (k == 5) {    // Kaleidoscope
        float seg = max(segments, 1.0);
        float a = atan(d.y, d.x) + ang;
        float segA = 6.2831853 / seg;
        float aa = mod(a, segA);
        if (aa > segA * 0.5) aa = segA - aa;
        vec2 q = ctr + vec2(cos(aa - ang), sin(aa - ang))
               * dist / max(scaleAmt * 0.01, 0.05);
        outc = pb_st(fx_uv(q));
    } else if (k == 6) {    // Polar Coordinates
        float a = atan(d.y, d.x);
        vec2 q = vec2(0.5 + a / 6.2831853,
                      clamp(dist / rad, 0.0, 1.0));
        vec2 qq = mix(uv, q, clamp(amt, 0.0, 1.0));
        outc = pb_st(qq);
    } else if (k == 7) {    // Pixelate
        float cell = max(size * max(amt, 0.02), 1.0);
        vec2 q = (floor(px / cell) + 0.5) * cell;
        outc = pb_st(fx_uv(q));
        vec2 f = fract(px / cell);
        float gapW = gap * 0.005;
        float edge = smoothstep(gapW, gapW + 0.06, min(f.x, f.y))
                   * smoothstep(gapW, gapW + 0.06,
                                min(1.0 - f.x, 1.0 - f.y));
        outc.rgb = mix(colorB.rgb, outc.rgb, edge);
    } else if (k == 8 || k == 9) {   // Halftone / Line Screen
        float cell = max(size, 1.0);
        vec2 rp = fx_rot(px - ctr, ang) + ctr;
        vec2 cellId = floor(rp / cell);
        vec2 cellC = (cellId + 0.5) * cell;
        vec2 samplePx = fx_rot(cellC - ctr, -ang) + ctr;
        vec4 base = pb_st(fx_uv(samplePx));
        float lum = clamp(pb_luma(base.rgb), 0.0, 1.0);
        float tone = pow(clamp((lum - blackPoint * 0.01)
                               / max(whitePoint * 0.01
                                     - blackPoint * 0.01, 0.01),
                               0.0, 1.0), 1.0 / max(gamma, 0.05));
        vec2 f = fract(rp / cell) - 0.5;
        float dd;
        int ds = int(floor(dotShape + 0.5));
        if (k == 9) dd = abs(f.y) * 2.0;
        else if (ds == 1) dd = max(abs(f.x), abs(f.y)) * 2.0;
        else if (ds == 2) dd = (abs(f.x) + abs(f.y)) * 1.4;
        else if (ds == 3) dd = abs(f.x) * 2.0;
        else dd = length(f) * 2.0;
        float dotR = sqrt(clamp(1.0 - tone, 0.0, 1.0)) * (1.0 + gap * 0.01);
        float ink = 1.0 - smoothstep(dotR - 0.08, dotR + 0.08, dd);
        vec3 inkCol = monochrome > 0.5 ? colorA.rgb
                    : base.rgb * 0.25 + colorA.rgb * 0.75;
        outc = vec4(mix(colorB.rgb, inkCol, ink * clamp(amt, 0.0, 1.5)),
                    base.a);
    } else if (k == 10) {   // Duotone
        float lum = clamp(pb_luma(src.rgb), 0.0, 1.0);
        float tone = pow(clamp((lum - blackPoint * 0.01)
                               / max(whitePoint * 0.01
                                     - blackPoint * 0.01, 0.01),
                               0.0, 1.0), 1.0 / max(gamma, 0.05));
        vec3 duo = mix(colorA.rgb, colorB.rgb, tone);
        outc = vec4(mix(src.rgb, duo, clamp(amt, 0.0, 1.0)), src.a);
    } else if (k == 11) {   // Levels
        vec3 c = clamp((src.rgb - vec3(blackPoint * 0.01))
                       / max(whitePoint * 0.01 - blackPoint * 0.01, 0.01),
                       0.0, 1.5);
        c = pow(c, vec3(1.0 / max(gamma, 0.05)));
        outc = vec4(mix(src.rgb, c, clamp(amt, 0.0, 1.0)), src.a);
    } else if (k == 12) {   // Hue / Saturation
        vec3 c = kx_sat(src.rgb, saturation * 0.01);
        c = kx_hue(c, hueShift + ang * 0.0);
        c *= 1.0 + (threshold - 50.0) * 0.004;
        outc = vec4(mix(src.rgb, c, clamp(amt, 0.0, 1.0)), src.a);
    } else if (k == 13) {   // Posterize + Dither
        float lv = max(levels, 2.0);
        vec2 cell = floor(px / max(size * 0.25, 1.0));
        float dith = (fx_hash(cell + seed * 3.1) - 0.5)
                   * (noiseAmt * 0.01) / lv;
        vec3 c = src.rgb;
        if (monochrome > 0.5) c = vec3(pb_luma(c));
        c = floor(clamp(c + dith, 0.0, 1.0) * (lv - 1.0) + 0.5)
          / (lv - 1.0);
        outc = vec4(mix(src.rgb, c, clamp(amt, 0.0, 1.0)), src.a);
    } else if (k == 14 || k == 15) {   // Edge Detect / Emboss
        float e = max(size * 0.12, 0.75);
        vec2 ex = fx_uv(vec2(e, 0.0)), ey = fx_uv(vec2(0.0, e));
        float l0 = pb_luma(pb_st(uv).rgb);
        float lx = pb_luma(pb_st(uv + ex).rgb)
                 - pb_luma(pb_st(uv - ex).rgb);
        float ly = pb_luma(pb_st(uv + ey).rgb)
                 - pb_luma(pb_st(uv - ey).rgb);
        if (k == 14) {
            float edge = clamp(length(vec2(lx, ly)) * amt * 3.0
                               - threshold * 0.002, 0.0, 1.0);
            vec3 c = mix(colorB.rgb, colorA.rgb, edge);
            if (monochrome < 0.5) c = mix(src.rgb * 0.25, c, edge);
            outc = vec4(c, src.a);
        } else {
            vec2 dir = vec2(sin(ang), -cos(ang));
            float relief = dot(vec2(lx, ly), dir) * amt * 2.4;
            vec3 c = vec3(0.5 + relief);
            if (monochrome < 0.5) c = src.rgb * (0.55 + relief);
            outc = vec4(max(c, vec3(0.0)), src.a);
        }
    } else if (k == 16) {   // Sharpen
        vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
        vec3 c = src.rgb + (src.rgb - blur.rgb) * amt * 1.6;
        outc = vec4(max(c, vec3(0.0)), src.a);
    } else if (k == 17 || k == 18 || k == 19) {  // Zoom/Spin/Directional
        int q = int(floor(quality + 0.5));
        int taps = q == 0 ? 12 : (q == 1 ? 24 : 40);
        vec4 sum = vec4(0.0);
        for (int i = 0; i < 40; ++i) {
            if (i >= taps) break;
            float t = float(i) / max(float(taps - 1), 1.0) - 0.5;
            vec2 q;
            if (k == 17) q = ctr + (px - ctr) * (1.0 + t * amt * 0.9);
            else if (k == 18) q = ctr + fx_rot(px - ctr, t * ang);
            else q = px + vec2(sin(ang), -cos(ang)) * t * size * 4.0 * amt;
            sum += pb_st(fx_uv(q));
        }
        outc = sum / float(taps);
    } else if (k == 20) {   // Chromatic Aberration
        vec2 dir = dist > 0.001 ? d / dist : vec2(1.0, 0.0);
        vec2 off = fx_uv(dir * size * amt
                         * (0.35 + 0.65 * clamp(dist / rad, 0.0, 1.0)));
        outc = vec4(pb_st(uv + off).r, src.g, pb_st(uv - off).b, src.a);
    } else if (k == 21) {   // Chroma Key
        vec3 key = colorA.rgb;
        float dd = length(src.rgb - key);
        float tol = tolerance * 0.01;
        float soft = max(softness * 0.01, 0.01);
        float matte = smoothstep(tol, tol + soft, dd);
        vec3 c = src.rgb;
        float spillAmt = clamp(spill * 0.01, 0.0, 1.0)
                       * (1.0 - matte);
        float avg = (c.r + c.b) * 0.5;
        if (key.g > key.r && key.g > key.b)
            c.g = mix(c.g, min(c.g, avg * 1.15), spillAmt);
        vec4 bg = pb_layer2(uv);
        float a = matte * src.a;
        outc = vec4(mix(bg.rgb, c, a), max(a, bg.a * layer2Mix * 0.01));
    } else if (k == 22) {   // Displacement
        int ds = int(floor(dispSource + 0.5));
        vec2 dv;
        if (ds == 1) {
            float n1 = fx_fbm(px / max(size * 4.0, 1.0) + seed, 4);
            float n2 = fx_fbm(px / max(size * 4.0, 1.0) + 31.7 + seed, 4);
            dv = vec2(n1, n2) - 0.5;
        } else {
            vec4 m = ds == 0 ? pb_layer2(uv) : src;
            dv = vec2(pb_luma(m.rgb) - 0.5,
                      (m.r - m.b) * 0.5);
        }
        vec2 q = px + dv * size * 4.0 * amt
               + vec2(sin(ang), -cos(ang)) * threshold * 0.1;
        outc = pb_st(fx_uv(q));
    } else if (k == 23) {   // Dissolve
        float n = fx_fbm(px / max(size * 3.0, 1.0) + seed * 7.0, 4);
        float th = clamp(amt, 0.0, 1.0);
        float soft = max(softness * 0.002, 0.004);
        float keep = smoothstep(th - soft, th + soft, n);
        vec4 bg = pb_layer2(uv);
        float edge = 1.0 - abs(keep - 0.5) * 2.0;
        vec3 c = mix(bg.rgb, src.rgb, keep);
        c = mix(c, colorA.rgb, edge * clamp(noiseAmt * 0.01, 0.0, 1.0));
        outc = vec4(c, max(src.a * keep, bg.a * layer2Mix * 0.01));
    } else if (k == 24) {   // Bloom
        vec4 blur = fx_straight(textureLod(fxa, uv, 0.0));
        float l = pb_luma(blur.rgb);
        float over = smoothstep(threshold * 0.01,
                                threshold * 0.01 + 0.3, l);
        vec3 c = src.rgb + blur.rgb * over * amt * 1.8
               * mix(vec3(1.0), colorA.rgb, 0.35);
        outc = vec4(c, src.a);
    } else {                // Vignette
        float v = smoothstep(1.0 - softness * 0.01, 1.25,
                             dist / rad);
        vec3 c = mix(src.rgb, colorA.rgb, v * clamp(amt, 0.0, 1.5));
        outc = vec4(c, src.a);
    }
    if (invert > 0.5 && k >= 7) outc.rgb = vec3(1.0) - outc.rgb;
    float aMode = alphaMode;
    if (int(floor(aMode + 0.5)) == 1) outc.a = src.a;
    else if (int(floor(aMode + 0.5)) == 2) outc.a = 1.0;
    vec4 mixed = mix(src, outc, clamp(mixAmt * 0.01, 0.0, 1.0));
    return vec4(mixed.rgb * mixed.a, mixed.a);
}
"""

PB_KERNELS = ["Twirl", "Pinch / Bulge", "Spherize", "Ripple", "Wave",
              "Kaleidoscope", "Polar Coordinates", "Pixelate", "Halftone",
              "Line Screen", "Duotone", "Levels", "Hue / Saturation",
              "Posterize + Dither", "Edge Detect", "Emboss", "Sharpen",
              "Zoom Blur", "Spin Blur", "Directional Blur",
              "Chromatic Aberration", "Chroma Key", "Displacement",
              "Dissolve", "Bloom", "Vignette"]

PIXELBLEND = plug(
    "pixelblend-accelerator", "PixelBlend Accelerator",
    "A GPU kernel library in the spirit of classic Pixel Bender "
    "filters: twirl, kaleidoscope, halftone, chroma key, displacement, "
    "dissolve, bloom and more, with shared controls.",
    [
        E("kernel", "Kernel", PB_KERNELS, 0),
        F("amount", "Amount (%)", 65, -200, 300),
        P("center", "Centre", [0.5, 0.5]),
        F("radius", "Radius (px)", 460, 1, 4000),
        A("angle", "Angle", 130),
        F("size", "Size (px)", 16, 0.25, 600),
        F("softness", "Softness (%)", 35, 0, 100),
        C("colorA", "Colour A / Ink / Key", "#101010"),
        C("colorB", "Colour B / Paper", "#F3E9D2"),
        LI("layer2", "Layer 2 (key bg / dissolve / displace)"),
        F("layer2Mix", "Layer 2 Mix (%)", 100, 0, 100),
        F("threshold", "Threshold (%)", 55, 0, 200),
        F("gamma", "Gamma", 1.0, 0.1, 4),
        F("saturation", "Saturation (%)", 100, 0, 400),
        A("hueShift", "Hue Shift"),
        F("segments", "Segments", 6, 1, 48),
        F("wavelength", "Wavelength (px)", 90, 2, 2000),
        F("speed", "Speed (cycles/s)", 0.6, -8, 8),
        F("levels", "Levels", 5, 2, 64),
        F("tolerance", "Key Tolerance", 26, 0, 150),
        B("invert", "Invert Result", False),
        B("monochrome", "Monochrome", False),
        F("falloff", "Radial Falloff (%)", 100, 5, 600),
        F("aspect", "Aspect (%)", 0, -90, 300),
        F("offsetX", "Centre Offset X (px)", 0, -2000, 2000),
        F("offsetY", "Centre Offset Y (px)", 0, -2000, 2000),
        F("scaleAmt", "Kernel Scale (%)", 100, 5, 800),
        F("rotSpeed", "Rotation Speed (deg/s)", 0, -360, 360),
        F("phase", "Phase (cycles)", 0, -10, 10),
        F("preBrightness", "Pre Brightness (%)", 100, 0, 300),
        F("preContrast", "Pre Contrast (%)", 100, 0, 300),
        F("blackPoint", "Black Point (%)", 0, 0, 95),
        F("whitePoint", "White Point (%)", 100, 5, 200),
        F("gap", "Cell Gap / Dot Gain (%)", 0, -60, 90),
        E("dotShape", "Dot Shape", ["Round", "Square", "Diamond",
                                    "Line"], 0),
        E("alphaMode", "Alpha", ["From Effect", "Keep Original",
                                 "Opaque"], 0),
        E("quality", "Quality", ["Fast", "Normal", "High"], 1),
        F("blurRadius", "Pre-Blur Radius (px)", 26, 0, 300),
        E("dispSource", "Displace From", ["Layer 2", "Noise",
                                          "Source"], 1),
        F("spill", "Spill Suppression (%)", 70, 0, 100),
        F("noiseAmt", "Noise / Dither / Edge (%)", 60, 0, 200),
        B("tile", "Tile Sampling", False),
        F("mixAmt", "Kernel Mix (%)", 100, 0, 100),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [preset("Default"),
     preset("Kaleidoscope Mandala", kernel=5, segments=8, angle=18,
            rotSpeed=9, tile=True),
     preset("Halftone Print", kernel=8, size=11, angle=24,
            colorA="#14100C", colorB="#F6ECD8", amount=100),
     preset("Duotone Poster", kernel=10, colorA="#1D2A6B",
            colorB="#F2C14E", amount=100, gamma=0.85),
     preset("Posterize Dither", kernel=13, levels=4, noiseAmt=110,
            size=6, amount=100),
     preset("Edge Neon", kernel=14, colorA="#7DF9FF", colorB="#05070D",
            amount=130, size=14, monochrome=True),
     preset("Emboss Relief", kernel=15, amount=90, angle=135,
            monochrome=False),
     preset("Zoom Burst", kernel=17, amount=55, quality=2),
     preset("Spin Blur", kernel=18, angle=26, quality=2),
     preset("Chromatic Split", kernel=20, size=13, amount=100,
            radius=700),
     preset("Green Screen Key", kernel=21, colorA="#00B140",
            tolerance=30, softness=22, spill=80),
     preset("Noise Displacement", kernel=22, dispSource=1, size=22,
            amount=80),
     preset("Burning Dissolve", kernel=23, amount=46, size=30,
            colorA="#FF8A2A", noiseAmt=95, softness=14),
     preset("Soft Bloom", kernel=24, amount=85, threshold=48,
            blurRadius=44, colorA="#FFD9A0")],
    [{"target": "fxa", "scale": 0.5, "body": PB_PASS1},
     {"inputs": {"fxa": "fxa"}, "body": PB_PASS2}],
    margin=160, kind="shader",
    note=" Built-in kernels only; it cannot load Pixel Bender files.")


PLUGINS = [BOKEH, FRACTAL, PIXELBLEND, CYLINDER, DROSTE, HYPERBOLOID,
           SPHERE]

if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    sel = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert sel, "no matching slugs"
    write_plugins(sel)
    print(f"wrote {len(sel)} plugins")
