#!/usr/bin/env python3
"""V3 pass for Cycore CC (71) + CC Rain/Snow.

Adds 40 functional extension params (Detail / Colour Ext / Matte / Output,
behind visible_if section toggles) wired into a post wrapper in the final
pass, reorders CC Ball Action to the AE 24.2 panel order, bumps version,
extends presets, and writes docs/aep/cycore.json (AE matchName mapping).
Idempotent: re-running does not duplicate params or wrapper code.
Original controls stay first, in their existing documented order.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIRS = sorted((ROOT / "claude-src/cycore_cc_all").iterdir()) + [
    ROOT / "claude-src/misc_missing/cc-rain",
    ROOT / "claude-src/misc_missing/cc-snow",
]
VERSION = "4.0.0"


def F(i, label, d, lo, hi, sec=None):
    p = {"id": i, "type": "float", "label": label, "default": d,
         "min": lo, "max": hi}
    if sec:
        p["visible_if"] = {"param": sec, "equals": True}
    return p


def B(i, label, d=False, sec=None):
    p = {"id": i, "type": "bool", "label": label, "default": d}
    if sec:
        p["visible_if"] = {"param": sec, "equals": True}
    return p


def E(i, label, opts, d=0, sec=None):
    p = {"id": i, "type": "enum", "label": label, "options": opts,
         "default": d}
    if sec:
        p["visible_if"] = {"param": sec, "equals": True}
    return p


def C(i, label, d, sec=None):
    p = {"id": i, "type": "color", "label": label, "default": d}
    if sec:
        p["visible_if"] = {"param": sec, "equals": True}
    return p


def A(i, label, d=0, sec=None):
    p = {"id": i, "type": "angle", "label": label, "default": d,
         "min": -360, "max": 360}
    if sec:
        p["visible_if"] = {"param": sec, "equals": True}
    return p


EXT = [
    B("showDetail", "Show Detail Section"),
    F("detailSharpen", "Detail: Sharpen (%)", 0, 0, 300, "showDetail"),
    F("detailRadius", "Detail: Sharpen Radius (px)", 2, 0.5, 20, "showDetail"),
    F("detailThreshold", "Detail: Sharpen Threshold (%)", 4, 0, 100, "showDetail"),
    F("clarityAmount", "Detail: Clarity (%)", 0, -100, 100, "showDetail"),
    F("clarityRadius", "Detail: Clarity Radius (px)", 24, 2, 200, "showDetail"),
    F("edgeGlowAmount", "Detail: Edge Glow (%)", 0, 0, 300, "showDetail"),
    C("detailEdgeColor", "Detail: Edge Glow Color", "#FFFFFF", "showDetail"),
    F("edgeGlowThreshold", "Detail: Edge Threshold (%)", 12, 0, 100, "showDetail"),
    B("showColorExt", "Show Colour Ext Section"),
    F("vibrance", "Colour Ext: Vibrance (%)", 0, -100, 100, "showColorExt"),
    F("extBlackPoint", "Colour Ext: Black Point (%)", 0, -50, 50, "showColorExt"),
    F("extWhitePoint", "Colour Ext: White Point (%)", 100, 50, 150, "showColorExt"),
    C("extShadowTint", "Colour Ext: Shadow Tint", "#1A2A4A", "showColorExt"),
    F("extShadowTintAmt", "Colour Ext: Shadow Tint (%)", 0, 0, 100, "showColorExt"),
    C("highlightTintColor", "Colour Ext: Highlight Tint", "#FFE8C8", "showColorExt"),
    F("highlightTintAmount", "Colour Ext: Highlight Tint (%)", 0, 0, 100, "showColorExt"),
    F("splitBalance", "Colour Ext: Split Balance (%)", 0, -100, 100, "showColorExt"),
    E("channelMix", "Colour Ext: Channel Mix",
      ["Normal", "Swap R-B", "Swap R-G", "Swap G-B", "Mono Red",
       "Mono Green", "Mono Blue"], 0, "showColorExt"),
    B("showMatte", "Show Matte Section"),
    F("alphaGain", "Matte: Alpha Gain (%)", 100, 0, 400, "showMatte"),
    F("alphaGamma", "Matte: Alpha Gamma", 1.0, 0.2, 3, "showMatte"),
    F("alphaChoke", "Matte: Choke (px)", 0, -20, 20, "showMatte"),
    F("alphaFeather", "Matte: Feather (px)", 0, 0, 40, "showMatte"),
    E("maskSource", "Matte: Mask Source",
      ["None", "Source Alpha", "Source Luma", "Inverse Luma",
       "Effect Alpha"], 0, "showMatte"),
    F("maskAmount", "Matte: Mask Amount (%)", 100, 0, 100, "showMatte"),
    F("maskSoftness", "Matte: Mask Softness (%)", 10, 0, 100, "showMatte"),
    B("maskInvert", "Matte: Invert Mask", False, "showMatte"),
    C("bgColor", "Matte: Background Color", "#000000", "showMatte"),
    F("bgAmount", "Matte: Background Amount (%)", 0, 0, 100, "showMatte"),
    B("showOutput", "Show Output Section"),
    F("outScale", "Output: Scale (%)", 100, 10, 400, "showOutput"),
    {"id": "outOffset", "type": "point", "label": "Output: Offset",
     "default": [0.5, 0.5],
     "visible_if": {"param": "showOutput", "equals": True}},
    A("outRotation", "Output: Rotation", 0, "showOutput"),
    E("flipMode", "Output: Flip",
      ["None", "Flip Horizontal", "Flip Vertical", "Flip Both"],
      0, "showOutput"),
    F("caAmount", "Output: Chromatic Aberration (px)", 0, 0, 40, "showOutput"),
    A("caAngle", "Output: CA Angle", 0, "showOutput"),
    F("outPosterizeLevels", "Output: Posterize Levels", 256, 2, 256, "showOutput"),
    F("posterizeMix", "Output: Posterize Mix (%)", 0, 0, 100, "showOutput"),
    F("outDitherAmount", "Output: Dither (%)", 0, 0, 100, "showOutput"),
]

WRAPPER = r"""
// ---- v3 extension layer (Detail / Colour Ext / Matte / Output) ----
vec4 cc_v3_apply(vec2 q_uv) {
    vec2 q_p = q_uv - vec2(0.5);
    float q_sc = max(outScale * 0.01, 0.01);
    q_p = fx_rot(q_p, -outRotation) / q_sc;
    if (flipMode > 0.5 && flipMode < 1.5) q_p.x = -q_p.x;
    else if (flipMode > 1.5 && flipMode < 2.5) q_p.y = -q_p.y;
    else if (flipMode > 2.5) q_p = -q_p;
    vec2 q_suv = q_p + outOffset;
    vec4 q_eff = cc_v3_base_main(q_suv);
    vec4 q_c = fx_straight(q_eff);
    vec4 q_src = fx_src(q_suv);
    vec4 q_ss = fx_straight(q_src);
    // Detail: source high-frequency detail, clarity and edge glow.
    if (detailSharpen > 0.5 || clarityAmount != 0.0 || edgeGlowAmount > 0.5) {
        float q_r = max(detailRadius, 0.5);
        vec3 q_blur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_r, 0.0)))).rgb
                     + fx_straight(fx_src(q_suv - fx_uv(vec2(q_r, 0.0)))).rgb
                     + fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_r)))).rgb
                     + fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_r)))).rgb) * 0.25;
        vec3 q_hp = q_ss.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(detailThreshold * 0.002,
                                  detailThreshold * 0.002 + 0.05, q_mag);
        q_c.rgb += q_hp * (detailSharpen * 0.01) * q_gate * q_c.a;
        float q_cr = max(clarityRadius, 1.0);
        vec3 q_cblur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_cr, 0.0)))).rgb
                      + fx_straight(fx_src(q_suv - fx_uv(vec2(q_cr, 0.0)))).rgb
                      + fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_cr)))).rgb
                      + fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_cr)))).rgb) * 0.25;
        float q_mid = 1.0 - abs(clamp(fx_luma(q_c.rgb), 0.0, 1.0) * 2.0 - 1.0);
        q_c.rgb += (q_ss.rgb - q_cblur) * (clarityAmount * 0.01) * q_mid;
        q_c.rgb += detailEdgeColor.rgb * q_mag * (edgeGlowAmount * 0.01)
                 * smoothstep(edgeGlowThreshold * 0.002,
                              edgeGlowThreshold * 0.002 + 0.08, q_mag);
    }
    // Colour Ext: vibrance, levels, split tone, channel mix.
    float q_l = fx_luma(q_c.rgb);
    float q_sat = max(max(q_c.r, q_c.g), q_c.b) - min(min(q_c.r, q_c.g), q_c.b);
    q_c.rgb = mix(vec3(q_l), q_c.rgb,
                  1.0 + (vibrance * 0.01) * (1.0 - clamp(q_sat, 0.0, 1.0)));
    float q_bp = extBlackPoint * 0.01;
    float q_wp = max(extWhitePoint * 0.01, q_bp + 0.05);
    q_c.rgb = clamp((q_c.rgb - vec3(q_bp)) / (q_wp - q_bp), vec3(0.0), vec3(8.0));
    float q_bal = splitBalance * 0.005;
    float q_sh = clamp(1.0 - q_l * 2.0 + q_bal, 0.0, 1.0);
    float q_hi = clamp(q_l * 2.0 - 1.0 + q_bal, 0.0, 1.0);
    q_c.rgb = mix(q_c.rgb, extShadowTint.rgb * (0.25 + q_l),
                  q_sh * extShadowTintAmt * 0.01);
    q_c.rgb = mix(q_c.rgb, highlightTintColor.rgb * (0.5 + q_l * 0.5),
                  q_hi * highlightTintAmount * 0.01);
    int q_cm = int(floor(channelMix + 0.5));
    if (q_cm == 1) q_c.rgb = q_c.bgr;
    else if (q_cm == 2) q_c.rgb = q_c.grb;
    else if (q_cm == 3) q_c.rgb = q_c.rbg;
    else if (q_cm == 4) q_c.rgb = vec3(q_c.r);
    else if (q_cm == 5) q_c.rgb = vec3(q_c.g);
    else if (q_cm == 6) q_c.rgb = vec3(q_c.b);
    // Output: chromatic aberration from source, posterize, dither.
    if (caAmount > 0.01) {
        vec2 q_off = fx_dir(caAngle) * caAmount;
        vec3 q_ca = vec3(fx_straight(fx_src(q_suv + fx_uv(q_off))).r,
                         q_c.g,
                         fx_straight(fx_src(q_suv - fx_uv(q_off))).b);
        q_c.rgb = mix(q_c.rgb, q_ca, clamp(q_c.a, 0.0, 1.0));
    }
    if (posterizeMix > 0.5) {
        float q_lv = max(outPosterizeLevels - 1.0, 1.0);
        vec3 q_post = floor(clamp(q_c.rgb, 0.0, 1.0) * q_lv + 0.5) / q_lv;
        q_c.rgb = mix(q_c.rgb, q_post, posterizeMix * 0.01);
    }
    if (outDitherAmount > 0.5) {
        float q_d = fx_hash(floor(fx_px(q_uv))) - 0.5;
        q_c.rgb += vec3(q_d) * (outDitherAmount * 0.01) * 0.08;
    }
    // Matte: alpha shaping, mask, background.
    float q_a = q_c.a;
    if (alphaChoke != 0.0 || alphaFeather > 0.01) {
        float q_cr2 = max(abs(alphaChoke), alphaFeather);
        float q_na = (fx_src(q_suv + fx_uv(vec2(q_cr2, 0.0))).a
                    + fx_src(q_suv - fx_uv(vec2(q_cr2, 0.0))).a
                    + fx_src(q_suv + fx_uv(vec2(0.0, q_cr2))).a
                    + fx_src(q_suv - fx_uv(vec2(0.0, q_cr2))).a) * 0.25;
        float q_mixv = clamp(alphaFeather / max(q_cr2, 0.01), 0.0, 1.0);
        q_a = mix(q_a, q_na, q_mixv * 0.75);
        q_a = clamp(q_a + alphaChoke * 0.02 * (q_na - 0.5), 0.0, 1.0);
    }
    q_a = pow(clamp(q_a, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    q_a = clamp(q_a * alphaGain * 0.01, 0.0, 1.0);
    int q_ms = int(floor(maskSource + 0.5));
    if (q_ms > 0) {
        float q_m = q_src.a;
        if (q_ms == 2) q_m = clamp(fx_luma(q_ss.rgb), 0.0, 1.0);
        else if (q_ms == 3) q_m = 1.0 - clamp(fx_luma(q_ss.rgb), 0.0, 1.0);
        else if (q_ms == 4) q_m = q_c.a;
        float q_soft = max(maskSoftness * 0.01, 0.001);
        q_m = smoothstep(0.5 - q_soft, 0.5 + q_soft, q_m);
        if (maskInvert > 0.5) q_m = 1.0 - q_m;
        q_a *= mix(1.0, q_m, maskAmount * 0.01);
    }
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    if (bgAmount > 0.5) {
        q_rgb = mix(q_rgb, bgColor.rgb, (1.0 - q_a) * bgAmount * 0.01);
        q_a = mix(q_a, 1.0, bgAmount * 0.01);
    }
    return fx_out(vec4(q_rgb, clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return cc_v3_apply(uv); }
"""

# AE 24.2 CC Ball Action panel order for the original controls.
ORDER = {
    "ball-action": ["gridSpacing", "ballSize", "coloring", "shading",
                    "scatter", "scatterMotion", "displace",
                    "displaceProperty", "twistAngle", "twistProperty",
                    "rotationAxis", "rotation"],
}

COMMON_IDS = {"gradeBrightness", "gradeContrast", "gradeSaturation",
              "gradeHue", "gradeGamma", "gradeTemperature", "gradeTint",
              "bloomAmount", "bloomRadius", "bloomThreshold", "grainAmount",
              "grainSize", "grainAnimated", "vignetteAmount",
              "vignetteRadius", "vignetteSoftness", "pulseAmount",
              "pulseSpeed", "masterBlendMode", "masterMix"}


def unit_of(label):
    m = re.search(r"\(([^)]+)\)\s*$", label)
    return m.group(1) if m else None


def main():
    aep = []
    for folder in DIRS:
        mp = folder / "plugin.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        slug = folder.name
        ids = [p["id"] for p in m["params"]]
        # reorder original controls where the panel order is documented
        if slug in ORDER:
            head = [next(p for p in m["params"] if p["id"] == i)
                    for i in ORDER[slug] if i in ids]
            rest = [p for p in m["params"] if p["id"] not in ORDER[slug]]
            m["params"] = head + rest
            ids = [p["id"] for p in m["params"]]
        ren = {}
        if "showDetail" not in ids:
            ext = [dict(p) for p in EXT]
            for q in ext:
                if q["id"] in ids:
                    ren[q["id"]] = "v3" + q["id"][0].upper() + q["id"][1:]
                    q["id"] = ren[q["id"]]
            m["params"] = m["params"] + ext
        # presets: extend Default with new defaults, add section looks
        defaults = {p["id"]: p["default"] for p in m["params"]
                    if "default" in p
                    and p["type"] not in ("curve", "gradient", "layerImage")}
        for pr in m["presets"]:
            if pr["id"] == "default":
                pr["set"] = dict(defaults)
            else:
                for k, v in defaults.items():
                    pr["set"].setdefault(k, v)
        # enrich two presets with v3 sections so they are discoverable
        if len(m["presets"]) >= 14:
            m["presets"][-2]["set"].update(
                {"showDetail": True, "detailSharpen": 60,
                 "clarityAmount": 25, "edgeGlowAmount": 40})
            m["presets"][-1]["set"].update(
                {"showColorExt": True, "vibrance": 30,
                 "extShadowTintAmt": 25, "highlightTintAmount": 20})
        m["version"] = VERSION
        assert 70 <= len(m["params"]) <= 130, (slug, len(m["params"]))
        assert len(m["presets"]) == 14, slug
        mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
        # shader wrapper in final pass
        passes = m["passes"]
        final = folder / passes[-1]["shader"]
        text = final.read_text(encoding="utf-8")
        if "cc_v3_apply" not in text:
            assert text.count("vec4 aurea_main(vec2 uv)") == 1, slug
            text = text.replace("vec4 aurea_main(vec2 uv)",
                                "vec4 cc_v3_base_main(vec2 uv)")
            wrap = WRAPPER
            for old, new in ren.items():
                wrap = wrap.replace(old, new)
            text = text.rstrip() + "\n" + wrap
            final.write_text(text, encoding="utf-8")
        # AEP mapping: CC matchName = display name (verified pattern for
        # CC Particle World / Systems II); param matchNames are the
        # sequential "<Effect>-NNNN" form AE uses for Cycore params.
        name = m["name"]["en"]
        params = []
        seq = 0
        for p in m["params"]:
            is_ext = p["id"] in {q["id"] for q in EXT} or \
                p["id"] in COMMON_IDS or p["id"] in ("seed", "quality",
                                                     "viewMode")
            if is_ext:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": unit_of(p["label"]),
                               "scale": 1, "extension": True})
            else:
                seq += 1
                params.append({
                    "id": p["id"],
                    "aeMatchName": f"{name}-{seq:04d}",
                    "aeLabel": re.sub(r"\s*\([^)]+\)\s*$", "", p["label"]),
                    "unit": unit_of(p["label"]), "scale": 1,
                    "extension": False})
        aep.append({"pluginId": m["id"], "slug": slug,
                    "aeMatchName": name, "aeName": name,
                    "matchNameConfidence": "display-name pattern verified "
                    "for CC Particle World/Systems II; param sequence "
                    "assumed, needs sample AEP verification",
                    "params": params})
        print(slug, len(m["params"]), "params")
    out = ROOT / "docs/aep/cycore.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(aep, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print("wrote", out, len(aep), "effects")


if __name__ == "__main__":
    main()
