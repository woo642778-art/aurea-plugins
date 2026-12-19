#!/usr/bin/env python3
"""Shared framework for the Claude gx_all (Red Giant) quality rebuild.

Group generators (claude_gx_a.py ... claude_gx_f.py) import this, define
effects with original controls first + FINISH params last, and call emit().
emit() rewrites claude-src/gx_all/<slug>/ in place: original AE search name,
non-empty preset sets (Default lists every default; variants list the full
merged set), version bumped to 2.0.0, stale pass/texture files removed.
"""
import json
import re
import shutil
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).parent))
from gx_v3_ext import ext_params, EXT_GLSL

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")
DEST = ROOT / "claude-src" / "gx_all"


# ---- param helpers -------------------------------------------------------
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


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY_OPTS = ["Fast", "Medium", "High", "Ultra"]

# Generic finishing section: always LAST, neutral defaults (mix 100%).
FINISH = [
    F("finishExposure", "Finish: Exposure (stops)", 0, -3, 3),
    F("finishContrast", "Finish: Contrast (%)", 0, -100, 100),
    F("finishSaturation", "Finish: Saturation (%)", 100, 0, 300),
    F("finishHue", "Finish: Hue Shift (deg)", 0, -180, 180),
    F("finishGamma", "Finish: Gamma", 1, 0.3, 3),
    F("finishTemp", "Finish: Temperature", 0, -100, 100),
    F("finishGlow", "Finish: Glow (%)", 0, 0, 200),
    F("finishGrain", "Finish: Grain (%)", 0, 0, 100),
    F("finishVignette", "Finish: Vignette (%)", 0, 0, 100),
    F("finishFade", "Finish: Fade (%)", 0, 0, 100),
    F("finishSeed", "Finish: Grain Seed", 7, 0, 999),
    F("mixAmount", "Mix With Original (%)", 100, 0, 100),
]

# GLSL helpers beyond shared.glsl. gx_finish applies FINISH params; call it
# last with straight-alpha result + straight-alpha original.
GX_COMMON = r"""
float gx_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
int gx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 12;
    if (q_i == 1) return 24;
    if (q_i == 2) return 40;
    return 56;
}
vec2 gx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
vec3 gx_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 gx_hue(vec3 q_c, float q_deg) {
    if (abs(q_deg) < 0.01) return q_c;
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_deg / 360.0);
    return fx_hsv2rgb(q_hsv);
}
vec3 gx_contrast(vec3 q_c, float q_amt) {
    // q_amt -1..1, filmic-ish S around 0.18 linear pivot
    float q_k = 1.0 + q_amt * 1.6;
    vec3 q_x = max(q_c, vec3(0.0)) / 0.18;
    vec3 q_y = pow(q_x, vec3(q_k));
    return q_y * 0.18 / (1.0 + abs(q_amt) * 0.35 * max(q_y - 1.0, vec3(0.0)));
}
float gx_softknee(float q_x, float q_thresh, float q_soft) {
    return smoothstep(q_thresh, q_thresh + max(q_soft, 0.001), q_x);
}
vec4 gx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    q_c *= exp2(finishExposure);
    q_c = gx_contrast(q_c, finishContrast * 0.01);
    q_c = pow(q_c, vec3(1.0 / max(finishGamma, 0.05)));
    q_c *= vec3(1.0 + finishTemp * 0.0018, 1.0, 1.0 - finishTemp * 0.0018);
    q_c = gx_sat(q_c, finishSaturation * 0.01);
    q_c = gx_hue(q_c, finishHue);
    if (finishGlow > 0.1) {
        vec4 q_blur = fx_straight(fx_blur_src(q_uv, 26.0, 20));
        vec3 q_bright = q_blur.rgb * gx_softknee(fx_luma(q_blur.rgb), 0.25, 0.6);
        q_c += q_bright * finishGlow * 0.01;
        q_a = max(q_a, clamp(q_blur.a * finishGlow * 0.004, 0.0, 1.0));
    }
    if (finishGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(q_uv)) + finishSeed * 17.31
                            + floor(aurea.time.y) * 0.37) - 0.5;
        float q_l = fx_luma(q_c);
        q_c = max(q_c + q_g * finishGrain * 0.004 * (1.2 - clamp(q_l, 0.0, 1.0)), vec3(0.0));
    }
    if (finishVignette > 0.1) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_v = smoothstep(0.95, 0.35, length(q_d) * 1.35);
        q_c *= mix(1.0, q_v, finishVignette * 0.01);
    }
    if (finishFade > 0.1) {
        float q_f = finishFade * 0.01;
        q_c = q_c * (1.0 - q_f * 0.55) + vec3(0.09) * q_f;
    }
    vec4 q_out = gx_v3_apply(vec4(q_c, q_a), q_orig, q_uv);
    float q_m = clamp(mixAmount * 0.01, 0.0, 1.0);
    return mix(q_orig, q_out, q_m);
}
"""


def _defaults(params):
    out = {}
    for p in params:
        if p["type"] in ("layerImage", "curve", "gradient"):
            continue
        out[p["id"]] = p["default"]
    return out


def emit(slug, name, category, desc, tool, vendor, params, presets, passes,
         margin=128, uses=None, version="3.0.0"):
    """passes: list of dicts {body, scale?, inputs? list of target names}.
    Intermediate passes get targets fxa, fxb...; final pass has no target.
    presets: 13 (name, overrides) tuples; Default is added automatically."""
    if "x3ShowGrade" not in [p["id"] for p in params]:
        params = list(params) + ext_params()
    assert 80 <= len(params) <= 252, f"{slug}: {len(params)} params"
    assert len(presets) == 13, f"{slug}: {len(presets)} variant presets"
    assert len(category) <= 32, f"{slug}: category {category!r}"
    assert len(name) <= 64
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), f"{slug}: dup param ids"
    for p in params:
        assert len(p["id"]) <= 32 and "__" not in p["id"], p["id"]
        lab = p["label"]["en"] if isinstance(p["label"], dict) else p["label"]
        assert len(lab) <= 48, f"{slug}: label {lab!r}"
    en = (f"{desc} Independent counterpart of the {vendor} tool \"{tool}\" "
          f"for AUREA, written from scratch. Not affiliated with or endorsed "
          f"by Maxon or Red Giant.")
    pt = (f"{desc} Equivalente independente da ferramenta \"{tool}\" da "
          f"{vendor} para o AUREA, escrito do zero. Sem vinculo com a Maxon "
          f"ou a Red Giant.")
    assert len(en) <= 512 and len(pt) <= 512, f"{slug}: desc {len(en)}/{len(pt)}"
    shader_text = EXT_GLSL + GX_COMMON + "\n".join(p["body"] for p in passes)
    for pid in ids:
        assert re.search(rf"\b{re.escape(pid)}\b", shader_text), \
            f"{slug}: param {pid} unused in shader"
    defaults = _defaults(params)
    by_id = {p["id"]: p for p in params}
    preset_list = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    for pname, overrides in presets:
        merged = dict(defaults)
        for k, v in overrides.items():
            assert k in by_id, f"{slug}/{pname}: unknown param {k}"
            p = by_id[k]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= v <= p["max"], f"{slug}/{pname}: {k}={v} range"
            if p["type"] == "enum":
                assert isinstance(v, int) and 0 <= v < len(p["options"]), \
                    f"{slug}/{pname}: {k} enum"
            merged[k] = v
        pid = re.sub(r"[^a-z0-9]+", "-", pname.lower()).strip("-")
        preset_list.append({"id": pid, "name": pname, "set": merged})
    assert len({p["id"] for p in preset_list}) == 14, f"{slug}: preset id dup"

    d = DEST / slug
    d.mkdir(parents=True, exist_ok=True)
    for old in list(d.glob("*.frag")) + list(d.glob("*.js")):
        old.unlink()
    tex = d / "textures"
    if tex.is_dir():
        shutil.rmtree(tex)
    pass_specs = []
    targets = ["fxa", "fxb", "fxc", "fxd", "fxe", "fxf"]
    for i, pas in enumerate(passes):
        fname = f"pass{i + 1}.frag"
        (d / fname).write_text(SHARED + EXT_GLSL + GX_COMMON + pas["body"], encoding="utf-8")
        spec = {"shader": fname}
        if pas.get("scale"):
            spec["scale"] = pas["scale"]
        if pas.get("inputs"):
            spec["inputs"] = {t: t for t in pas["inputs"]}
        if i < len(passes) - 1:
            spec["target"] = targets[i]
        pass_specs.append(spec)
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.gxfx.{slug}",
        "version": version,
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": en, "pt-BR": pt},
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": preset_list,
        "passes": pass_specs,
        "margin": margin,
    }
    if uses:
        manifest["uses"] = uses
    (d / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {slug}: {name} ({len(params)} params, 14 presets, "
          f"{len(passes)} passes)")
