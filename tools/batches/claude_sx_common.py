#!/usr/bin/env python3
"""Shared framework for rebuilding Claude's Sapphire (sx_all) bundle.

Every rebuilt plugin: original AE search name (S_<Name>), category
"Sapphire <Group>", version 4.0.0, 50-65 functional params (original
controls first in original order, finishing section last), 14 presets
with full non-empty sets. Generators in claude_sx_part*.py import this.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src" / "sx_all"
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

VERSION = "4.0.0"
AUTHOR = "aurea-plugins (independent implementation)"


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


BLEND_OPTS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
              "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
QUALITY_OPTS = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]


def finishing():
    """Generic finishing section, always last, neutral defaults (14 params).
    GLSL: sx_finish(vec4 straight_result, vec4 straight_original, vec2 uv)."""
    return [
        F("finBrightness", "Finish: Brightness", 1.0, 0.0, 4.0),
        F("finContrast", "Finish: Contrast", 1.0, 0.0, 4.0),
        F("finSaturation", "Finish: Saturation", 1.0, 0.0, 4.0),
        A("finHue", "Finish: Hue Shift (deg)", 0),
        F("finGamma", "Finish: Gamma", 1.0, 0.1, 4.0),
        F("finTemp", "Finish: Temperature", 0.0, -1.0, 1.0),
        F("finTint", "Finish: Tint (G-M)", 0.0, -1.0, 1.0),
        F("finFade", "Finish: Fade (%)", 0.0, 0.0, 100.0),
        F("finGrain", "Finish: Grain (%)", 0.0, 0.0, 100.0),
        F("finGrainSize", "Finish: Grain Size (px)", 1.0, 0.25, 8.0),
        F("finVignette", "Finish: Vignette (%)", 0.0, 0.0, 100.0),
        F("finVigSoft", "Finish: Vignette Softness", 0.5, 0.0, 1.0),
        E("finBlend", "Finish: Blend With Original", BLEND_OPTS, 0),
        F("finOpacity", "Finish: Opacity (%)", 100.0, 0.0, 100.0),
    ]


SX_COMMON = r"""
// ---- Sapphire rebuild common helpers (own maths) ----
float sx_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 sx_sat(vec3 q_c, float q_amt) {
    float q_l = sx_lum(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int sx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 sx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
// Anisotropic golden-disc blur of a sampler; radius in layer px, aspect xy.
vec4 sx_blur_aniso(sampler2D q_s, vec2 q_uv, vec2 q_radius_px, int q_taps) {
    if (max(q_radius_px.x, q_radius_px.y) < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_radius_px;
        float q_w = exp(-2.4 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Directional (line) blur of a sampler along unit dir, half-length px.
vec4 sx_blur_dir(sampler2D q_s, vec2 q_uv, vec2 q_dir, float q_len_px, int q_taps) {
    if (q_len_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1)) * 2.0 - 1.0;
        float q_w = exp(-2.0 * q_t * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(q_dir * q_t * q_len_px), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Sapphire-style threshold extraction: keep amount above threshold (per channel,
// threshold add colour shifts the threshold per channel), soft knee.
vec3 sx_thresh(vec3 q_c, float q_thr, vec3 q_add, float q_soft) {
    vec3 q_t = vec3(q_thr) + q_add;
    vec3 q_k = smoothstep(q_t, q_t + max(q_soft, 0.001), q_c);
    return max(q_c - q_t, vec3(0.0)) * q_k;
}
// Sobel edge magnitude + direction on source luma; q_step in px.
vec3 sx_edge(vec2 q_uv, float q_step_px) {
    vec2 q_e = fx_uv(vec2(q_step_px));
    float q_tl = sx_lum(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = sx_lum(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = sx_lum(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = sx_lum(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = sx_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = sx_lum(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = sx_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = sx_lum(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    vec2 q_g = vec2(q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl,
                    q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr);
    return vec3(length(q_g), q_g);
}
float sx_fbm(vec2 q_p, int q_oct) {
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_oct) break;
        q_v += q_amp * fx_noise(q_p);
        q_norm += q_amp;
        q_p = q_p * 2.03 + vec2(17.3, 9.1);
        q_amp *= 0.5;
    }
    return q_v / max(q_norm, 1e-5);
}
vec4 sx_finish(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    q_c *= finBrightness;
    q_c = max((q_c - 0.18) * finContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, finSaturation);
    if (abs(finHue) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(q_c);
        q_hsv.x = fract(q_hsv.x + finHue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = pow(q_c, vec3(1.0 / max(finGamma, 0.05)));
    q_c *= vec3(1.0 + finTemp * 0.25, 1.0 - finTint * 0.18, 1.0 - finTemp * 0.25);
    q_c = mix(q_c, vec3(sx_lum(q_c) * 0.85 + 0.08), finFade / 100.0);
    if (finGrain > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(finGrainSize, 0.1));
        float q_g = fx_hash(q_gp + floor(aurea.time.y) * 0.37) - 0.5;
        q_c += q_g * (finGrain / 100.0) * 0.35;
    }
    if (finVignette > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(1.0, 1.0 - max(finVigSoft, 0.01), q_r);
        q_c *= mix(1.0, q_v, finVignette / 100.0);
    }
    vec3 q_blended = fx_blend(max(q_orig.rgb, vec3(0.0)), max(q_c, vec3(0.0)), finBlend);
    float q_a = mix(q_orig.a, q_res.a, finOpacity / 100.0);
    vec3 q_rgb = mix(max(q_orig.rgb, vec3(0.0)), q_blended, finOpacity / 100.0);
    return fx_out(vec4(q_rgb, q_a));
}
"""


def desc(name, summary):
    en = (f"{summary} Independent counterpart of the Boris FX Sapphire effect "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated with or endorsed by Boris FX.")
    pt = (f"{summary} Equivalente independente do efeito \"{name}\" do Boris FX Sapphire "
          f"para o AUREA, escrito do zero. Sem vinculo com a Boris FX.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


def _defaults(params):
    out = {}
    for p in params:
        if p["type"] in ("layerImage", "curve", "gradient"):
            continue
        out[p["id"]] = p["default"]
    return out


def write_plugin(slug, name, group, summary, params, presets, passes,
                 margin=64, uses=None):
    """passes: list of dicts {glsl, scale?, target?, inputs?}. Last pass is final.
    presets: list of (preset_name, overrides_dict); first must be Default-ish.
    Exactly 14 presets; each set = defaults merged with overrides."""
    assert 50 <= len(params) <= 65, (slug, len(params))
    assert len(presets) == 14, (slug, len(presets))
    category = f"Sapphire {group}"
    assert len(category) <= 32, category
    ids = [p["id"] for p in params]
    assert len(ids) == len(set(ids)), (slug, "dup param ids")
    for p in params:
        assert len(p["id"]) <= 32 and "__" not in p["id"], p
        assert len(p["label"]) <= 48, p
    all_glsl = "\n".join(pa["glsl"] for pa in passes)
    for pid in ids:
        assert re.search(rf"\b{re.escape(pid)}\b", all_glsl), (slug, pid, "unused param")
    defaults = _defaults(params)
    by_id = {p["id"]: p for p in params}
    preset_list = []
    for pname, overrides in presets:
        s = dict(defaults)
        for k, v in overrides.items():
            assert k in by_id, (slug, pname, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= v <= p["max"], (slug, pname, k, v)
            if p["type"] == "enum":
                assert isinstance(v, int) and 0 <= v < len(p["options"]), (slug, pname, k, v)
            s[k] = v
        pid = re.sub(r"[^a-z0-9]+", "-", pname.lower()).strip("-")
        preset_list.append({"id": pid, "name": pname, "set": s})
    assert preset_list[0]["id"] == "default", (slug, preset_list[0]["id"])
    pass_list = []
    for idx, pa in enumerate(passes):
        entry = {"shader": f"pass{idx + 1}.frag"}
        if idx < len(passes) - 1:
            entry["target"] = pa.get("target", f"fx{chr(97 + idx)}")
            if pa.get("scale"):
                entry["scale"] = pa["scale"]
        if pa.get("inputs"):
            entry["inputs"] = pa["inputs"]
        pass_list.append(entry)
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.sxfx.{slug}",
        "version": VERSION,
        "author": AUTHOR,
        "name": {"en": name, "pt-BR": name},
        "description": desc(name, summary),
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": preset_list,
        "passes": pass_list,
        "margin": margin,
    }
    if uses:
        manifest["uses"] = uses
    d = SRC / slug
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("pass*.frag"):
        old.unlink()
    (d / "plugin.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    for idx, pa in enumerate(passes):
        (d / f"pass{idx + 1}.frag").write_text(
            SHARED + SX_COMMON + "\n" + pa["glsl"].strip() + "\n", encoding="utf-8")
    print(f"wrote {slug}: {name} ({len(params)} params, {len(passes)} passes)")
    return manifest
