#!/usr/bin/env python3
"""Shared plumbing for suites_missing (DigiEffects / Ignite Pro / OLM / Omino).
Reuses other_b_common param builders + finishing section; writes into
claude-src/suites_missing/<slug>/ instead of plugins/."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from other_b_common import (F, I, B, E, C, P, A, COMMON_PARAMS, OWN_COMMON,
                            OWN_FINISH, SHARED, ROOT, preset, descriptions)

# Detail/animation/view section (functional, applied by sm_finish2 wrapper),
# sits between the original controls and the generic grade/finish section.
EXTRA_PARAMS = [
    F("detailAmount", "Detail Enhance (%)", 0, -100, 200),
    F("detailRadius", "Detail Radius (px)", 6, 0.5, 60),
    F("edgeAmount", "Edge Overlay (%)", 0, 0, 200),
    C("edgeColor", "Edge Overlay Color", "#FFFFFF"),
    F("edgeThreshold", "Edge Threshold (%)", 18, 0, 100),
    F("animSpeed", "Animation Speed (%)", 100, -400, 400),
    F("animPhase", "Animation Phase (s)", 0, -10, 10),
    F("loopDuration", "Loop Duration (s)", 0, 0, 30),
    E("viewMode", "View", ["Result", "Effect Only", "Alpha", "Luma", "Edges"], 0),
    B("protectAlpha", "Protect Source Alpha", False),
    F("seed", "Seed", 7, 0, 999),
    E("quality", "Quality", ["Fast (16 taps)", "Medium (32 taps)",
                              "High (48 taps)", "Ultra (64 taps)"], 1),
    F("outputGain", "Output Gain (%)", 100, 0, 300),
    F("radialFalloff", "Radial Falloff (%)", 0, 0, 100),
    P("falloffCenter", "Falloff Center", [0.5, 0.5]),
    F("falloffRadius", "Falloff Radius (%)", 65, 5, 150),
    F("highlightProtect", "Highlight Protect (%)", 0, 0, 100),
    F("shadowProtect", "Shadow Protect (%)", 0, 0, 100),
    F("alphaGain", "Alpha Gain (%)", 100, 0, 300),
    F("borderFade", "Border Fade (%)", 0, 0, 100),
    F("saturationGuard", "Saturation Guard (%)", 0, 0, 100),
    F("blackPoint", "Black Point (%)", 0, -50, 50),
]

SM_COMMON = r"""
float sm_time() {
    float q_t = aurea.time.x * (animSpeed * 0.01) + animPhase;
    if (loopDuration > 0.05) q_t = mod(q_t, loopDuration);
    return q_t;
}
int sm_taps() {
    int q_i = int(floor(quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
float sm_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = fx_luma(fx_straight(fx_src(q_uv)).rgb);
    float q_x = fx_luma(fx_straight(fx_src(q_uv + vec2(q_o.x, 0.0))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(q_o.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_o.y))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_o.y))).rgb);
    return clamp(length(vec2(q_x, q_y)) * 2.2 + abs(q_c - q_c), 0.0, 1.5);
}
vec4 sm_finish2(vec4 q_eff, vec2 q_uv) {
    vec4 q_c = fx_straight(q_eff);
    if (abs(detailAmount) > 0.5) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 16));
        q_c.rgb += (q_c.rgb - q_b.rgb) * (detailAmount * 0.01);
    }
    float q_e = sm_edge(q_uv, max(detailRadius * 0.5, 1.0));
    if (edgeAmount > 0.5) {
        float q_m = smoothstep(edgeThreshold * 0.01,
                               edgeThreshold * 0.01 + 0.25, q_e);
        q_c.rgb = mix(q_c.rgb, edgeColor.rgb,
                      clamp(q_m * edgeAmount * 0.01, 0.0, 1.0));
        q_c.a = max(q_c.a, q_m * clamp(edgeAmount * 0.01, 0.0, 1.0));
    }
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 2) q_c = vec4(vec3(q_c.a), 1.0);
    else if (q_v == 3) q_c = vec4(vec3(fx_luma(q_c.rgb)), 1.0);
    else if (q_v == 4) q_c = vec4(vec3(clamp(q_e, 0.0, 1.0)), 1.0);
    else if (q_v == 1) { /* effect only: already the effect */ }
    if (protectAlpha > 0.5) q_c.a = fx_src(q_uv).a;
    q_c.rgb *= outputGain * 0.01;
    q_c.rgb += blackPoint * 0.002;
    {
        vec4 q_s2 = fx_straight(fx_src(q_uv));
        float q_l2 = fx_luma(q_s2.rgb);
        float q_hp = smoothstep(0.65, 1.0, q_l2) * highlightProtect * 0.01;
        float q_sp = smoothstep(0.35, 0.0, q_l2) * shadowProtect * 0.01;
        q_c.rgb = mix(q_c.rgb, q_s2.rgb, clamp(q_hp + q_sp, 0.0, 1.0));
        if (saturationGuard > 0.5) {
            vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
            float q_max = 1.0 - saturationGuard * 0.006;
            q_hsv.y = min(q_hsv.y, q_max);
            q_c.rgb = fx_hsv2rgb(q_hsv);
        }
        if (borderFade > 0.5) {
            vec2 q_b = min(q_uv, 1.0 - q_uv);
            float q_bf = smoothstep(0.0, borderFade * 0.002, min(q_b.x, q_b.y));
            q_c = mix(q_s2, q_c, q_bf);
        }
    }
    q_c.a = clamp(q_c.a * alphaGain * 0.01, 0.0, 1.0);
    if (radialFalloff > 0.5) {
        float q_d = length(q_uv - falloffCenter) * 1.4142;
        float q_m = smoothstep(falloffRadius * 0.01,
                               falloffRadius * 0.01 + 0.35, q_d);
        vec4 q_s = fx_straight(fx_src(q_uv));
        q_c = mix(q_c, q_s, q_m * radialFalloff * 0.01);
    }
    return fx_out(vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0)));
}
"""


def plug(slug, name, vendor_slug, vendor_disp, category, summary,
         params, presets, body, margin=128, uses=None, passes=None):
    all_params = params + [dict(q) for q in EXTRA_PARAMS] + \
        [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    if passes is None:
        passes = [(1.0, body)]
    return dict(slug=slug, name=name, vendor_slug=vendor_slug,
                vendor_disp=vendor_disp, category=category, summary=summary,
                params=all_params, presets=presets, passes=passes,
                margin=margin, uses=uses)


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), (p["slug"], "dup ids")
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(b for _, b in p["passes"]) + OWN_FINISH + SM_COMMON
    for q in p["params"]:
        assert len(q["label"]) <= 48 and len(q["id"]) <= 32, q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused", q["id"])
    for pr in p["presets"]:
        assert pr["set"], (p["slug"], pr["name"])
        for k, v in pr["set"].items():
            assert k in by_id, (p["slug"], pr["name"], k)
            q = by_id[k]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= v <= q["max"], (p["slug"], k, v)
            elif q["type"] == "enum":
                assert 0 <= v < len(q["options"]), (p["slug"], k, v)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", v), (p["slug"], k)
            elif q["type"] == "bool":
                assert isinstance(v, bool), (p["slug"], k, v)


def write_plugins(plugins):
    targets = ["fxa", "fxb", "fxc"]
    for p in plugins:
        validate_local(p)
        folder = ROOT / "claude-src" / "suites_missing" / p["slug"]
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
            body = OWN_COMMON.rstrip() + "\n" + SM_COMMON.strip() + "\n" + \
                body.strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 ob_effect_main(vec2 uv)")
                # wrap: detail/view section before generic finish
                body = body.rstrip() + "\n" + OWN_FINISH.replace(
                    "return ob_finish(ob_effect_main(uv), uv);",
                    "return ob_finish(sm_finish2(ob_effect_main(uv), uv), uv);")
            text = (f"// {p['name']} - {shader}\n"
                    "// Generated by tools/batches/suites_missing.py; "
                    "edit that generator, not this file.\n"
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
              f"{len(p['presets'])} presets, {n} pass(es)")


def presets13(variations):
    """variations: list of 13 (name, set-dict); Default added first."""
    assert len(variations) == 13, len(variations)
    return [preset("Default")] + [preset(n, **s) for n, s in variations]
