#!/usr/bin/env python3
"""V3 pass, Sapphire group 3 (18 effects in claude-src/sx_all).

Research: Boris FX Sapphire AE documentation (borisfx.com/documentation/
sapphire/ae/<effect>/) for full original control sets, order, defaults,
ranges, enum options and inputs; see docs/research/sx_v3_part3.md.
Existing plugins already carried the original controls first; this script
audits them against the docs, fixes the problems found, adds the missing
Sapphire-common Crop Input section (functional), then applies the shared
V3 extension via claude_sx_v3_common.transform() and writes the AEP
mapping docs/aep/sapphire_part3.json. Idempotent.

Fixes vs the pre-V3 plugins:
 * S_Shake: missing Channels controls Red/Green/Blue Phase added and wired
   (per-channel time offset + split trigger); "Flip Vertical" renamed to
   the original "Flip Shake Vertically".
 * S_Sharpen: Scale Tiny/Small/Medium/Large Details defaults corrected to
   the documented 3 / 1.5 / 1 / 2 (were 1.6/1.2/0.7/0.45); Quality options
   renamed to the original Best/Fast.
 * S_Sketch: Smooth Colors default corrected to documented 0 (was 0.02).
 * S_SpotLight: Light2 Color default corrected to white (was warm promo
   tint; Light2 is off by default so the default look is unchanged).
 * S_Tint: Source Saturation range widened to documented -2..8 and
   Offset Darks to -8..2.
 * S_Vignette: Combine option "Multiply" renamed to original "Mult".
 * Warps/Shake: Wrap options renamed to original No/Tile/Reflect naming
   (indices/semantics unchanged: No, Extend, Tile, Reflect).
 * Wipes: Transition Dir options renamed to original
   "Wipe Off to Bg" / "Wipe On from Bg".
 * All: Sapphire-common Crop Input (Crop Top/Bottom/Left/Right) added,
   wired as a post-core mask back to the source outside the crop rect
   (approximation of the original input-subsection selection).
Promo-visible defaults that intentionally differ from the original no-op
defaults (S_Tint colours/Source Saturation, S_Sketch Line Strength,
wipe Wipe Percent 50) are kept and documented in the research notes.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_v3_common import transform  # noqa: E402

SLUGS = ("shake sharpen sketch spotlight texture-plasma texture-spots tint "
         "vignette warp-bubble warp-fish-eye warp-polar warp-puddle "
         "warp-twist warp-waves wipe-bands wipe-blobs wipe-checker "
         "wipe-circle").split()

# Original (documented) param ids per effect, for the AEP mapping's
# extension flag. Everything else (fin*, v3* extensions, invented deep
# controls) is an extension. Crop + the v3 matte/background inputs map to
# documented Sapphire-common controls.
ORIGINAL = {
    "shake": "style amplitude frequency phase stillness twitchFreq drift "
             "centerBias zDist moBlur moBlurLen seed xRandAmp xRandFreq "
             "xWaveAmp xWaveFreq xPhase yRandAmp yRandFreq yWaveAmp "
             "yWaveFreq yPhase zRandAmp zRandFreq zWaveAmp zWaveFreq zPhase "
             "tiltRandAmp tiltRandFreq tiltWaveAmp tiltWaveFreq tiltPhase "
             "redAmp greenAmp blueAmp redPhase greenPhase bluePhase rgbRand "
             "rgbFreq flipV wrapX wrapY filterOn matteLayer blurMatte "
             "invertMatte matteUse",
    "sharpen": "qualityMode sharpAmp edgeThr smallSize scaleTiny scaleSmall "
               "scaleMedium scaleLarge sharpWidth sharpLuma sharpChroma "
               "sharpRed sharpGreen sharpBlue maskLayer maskUse maskBlur "
               "maskInvert",
    "sketch": "style frequency strokeLength strokeAlign smoothColors seed "
              "jitterFrames bgColor lineThickness lineStrength",
    "spotlight": "light1Enable light1Bright light1Color light1Pos light1Z "
                 "aim1 spreadAngle1 softness1 falloffPower1 light2Enable "
                 "light2Bright light2Color light2Pos light2Z aim2 "
                 "spreadAngle2 softness2 falloffPower2 ambientBright "
                 "ambientColor allLightsBright allLightsColor allAimsShift "
                 "allShift combine maskLayer maskUse maskBlur maskInvert",
    "texture-plasma": "noiseFreq noiseFreqRelX noiseOctaves noiseSeed "
                      "addGrad layers threshold shift phaseStart phaseSpeed "
                      "brightness plasmaColor glowBright glowColor glowWidth "
                      "glowWidthRed glowWidthGrn glowWidthBlue bgBright "
                      "combine maskLayer maskUse maskBlur maskInvert",
    "texture-spots": "frequency spotRadius seed randWarpAmp randWarpFreq "
                     "shift warpStart warpSpeed preScaleLights "
                     "preOffsetDarks brightness1 color1 midEn1 midColor1 "
                     "midEn2 midColor2 midEn3 midColor3 color0 offset0 "
                     "scaleLights offsetDarks hueShift saturation bgBright "
                     "combine maskLayer maskUse maskBlur maskInvert",
    "tint": "tintLights tintDarks srcSat scaleLights offsetDarks maskLayer "
            "maskUse maskBlur maskInvert",
    "vignette": "vigCenter squareness radius relHeight relWidth vigRotate "
                "edgeSoft smoothCurve vigColor vigOpacity blurAmount "
                "blurInside srcBright combine",
    "warp-bubble": "amplitude frequency freqRelX octaves seed rotWarp "
                   "shiftStart shiftSpeed zDist wrapX wrapY filterOn "
                   "matteLayer blurMatte invertMatte matteUse",
    "warp-fish-eye": "amount center zDist rotate shiftOrig wrapX wrapY "
                     "filterOn matteLayer blurMatte invertMatte matteUse",
    "warp-polar": "angle angleRep center stretch innerR outerR softOuter "
                  "softInner softMode softSeam wrapX wrapY filterOn "
                  "matteLayer blurMatte invertMatte matteUse",
    "warp-puddle": "amplitude frequency relHeight rotPuddle center "
                   "phaseStart phaseSpeed innerR innerSoft outerR outerSoft "
                   "zDist wrapX wrapY filterOn matteLayer blurMatte "
                   "invertMatte matteUse",
    "warp-twist": "vortexStart vortexSpeed angleOffset center zDist "
                  "innerRadius wrapX wrapY filterOn matteLayer blurMatte "
                  "invertMatte matteUse",
    "warp-waves": "amplitude frequency angle dispAngle phaseStart phaseSpeed "
                  "zDist wrapX wrapY filterOn matteLayer blurMatte "
                  "invertMatte matteUse",
    "wipe-bands": "percent bgLayer transDir autoTrans edgeSoft angle "
                  "borderW borderColor borderOpacity borderSoft borderShift "
                  "noiseAmp noiseFreq noiseSpeed opacityMode",
    "wipe-blobs": "percent bgLayer transDir autoTrans edgeSoft frequency "
                  "relWidth octaves seed shift gradAdd gradAngle borderW "
                  "borderColor borderOpacity borderSoft borderShift "
                  "noiseAmp noiseFreq noiseSpeed opacityMode",
    "wipe-checker": "percent bgLayer transDir autoTrans checkers edgeSoft "
                    "angle frequency relWidth shift gradAdd gradAngle "
                    "borderW borderColor borderOpacity borderSoft "
                    "borderShift noiseAmp noiseFreq noiseSpeed opacityMode",
    "wipe-circle": "percent bgLayer transDir autoTrans wipeDir edgeSoft "
                   "relWidth rotate center borderW borderColor "
                   "borderOpacity borderSoft borderShift noiseAmp noiseFreq "
                   "noiseSpeed opacityMode",
}
# v3-common params that correspond to documented Sapphire-common controls.
V3_ORIGINAL = {"v3Matte": "Matte", "v3Background": "Background",
               "v3MochaOpacity": "Mocha Opacity",
               "v3CombineMasks": "Combine Masks",
               "v3MatteUse": "Matte Use", "v3MatteInvert": "Invert Matte",
               "v3MatteFeather": "Blur Matte"}
CROP = [("cropTop", "Crop Top"), ("cropBottom", "Crop Bottom"),
        ("cropLeft", "Crop Left"), ("cropRight", "Crop Right")]

CROP_GLSL = """
// ---- Sapphire-common Crop Input (own maths): outside the crop rect the
// unprocessed source is shown, approximating the original subsection crop.
vec4 sx_crop_apply(vec4 q_c, vec2 q_uv) {
    float q_in = step(cropLeft, q_uv.x) * step(q_uv.x, 1.0 - cropRight)
               * step(cropTop, q_uv.y) * step(q_uv.y, 1.0 - cropBottom);
    if (q_in > 0.5) return q_c;
    return textureLod(aurea_source, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) { return sx_crop_apply(sx_crop_core(uv), uv); }
"""


def load(d):
    return json.loads((d / "plugin.json").read_text(encoding="utf-8"))


def save(d, m):
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")


def param(m, pid):
    return next(p for p in m["params"] if p["id"] == pid)


def set_default(m, pid, value):
    """Set a param default and keep the Default preset in sync."""
    param(m, pid)["default"] = value
    for preset in m["presets"]:
        if preset["id"] == "default" and pid in preset["set"]:
            preset["set"][pid] = value


def fix(slug, d, m):
    ids = {p["id"] for p in m["params"]}
    if slug == "shake":
        param(m, "flipV")["label"] = "Flip Shake Vertically"
        if "redPhase" not in ids:
            phases = [{"id": pid, "type": "float", "label": label,
                       "default": 0.0, "min": -10.0, "max": 10.0}
                      for pid, label in (("redPhase", "Red Phase"),
                                         ("greenPhase", "Green Phase"),
                                         ("bluePhase", "Blue Phase"))]
            at = [p["id"] for p in m["params"]].index("blueAmp") + 1
            m["params"][at:at] = phases
            for preset in m["presets"]:
                for ph in phases:
                    preset["set"].setdefault(ph["id"], 0.0)
            frag = d / m["passes"][-1]["shader"]
            g = frag.read_text(encoding="utf-8")
            g = g.replace(
                "bool q_split = rgbRand > 0.001 || abs(redAmp - greenAmp) > 0.001\n"
                "                || abs(blueAmp - greenAmp) > 0.001;",
                "bool q_split = rgbRand > 0.001 || abs(redAmp - greenAmp) > 0.001\n"
                "                || abs(blueAmp - greenAmp) > 0.001\n"
                "                || abs(redPhase - greenPhase) > 0.001\n"
                "                || abs(bluePhase - greenPhase) > 0.001;")
            g = g.replace("d5_shake_uv(q_base, q_tt, redAmp, 0.0)",
                          "d5_shake_uv(q_base, q_tt, redAmp, redPhase)")
            g = g.replace("d5_shake_uv(q_base, q_tt, greenAmp, 0.37)",
                          "d5_shake_uv(q_base, q_tt, greenAmp, greenPhase)")
            g = g.replace("d5_shake_uv(q_base, q_tt, blueAmp, 0.71)",
                          "d5_shake_uv(q_base, q_tt, blueAmp, bluePhase)")
            assert "redPhase" in g and "bluePhase" in g, slug
            frag.write_text(g, encoding="utf-8")
    elif slug == "sharpen":
        for pid, v in (("scaleTiny", 3.0), ("scaleSmall", 1.5),
                       ("scaleMedium", 1.0), ("scaleLarge", 2.0)):
            set_default(m, pid, v)
        param(m, "qualityMode")["options"] = ["Best", "Fast"]
    elif slug == "sketch":
        set_default(m, "smoothColors", 0.0)
    elif slug == "spotlight":
        set_default(m, "light2Color", "#FFFFFF")
    elif slug == "tint":
        p = param(m, "srcSat"); p["min"], p["max"] = -2.0, 8.0
        p = param(m, "offsetDarks"); p["min"], p["max"] = -8.0, 2.0
    elif slug == "vignette":
        opts = param(m, "combine")["options"]
        param(m, "combine")["options"] = ["Mult" if o == "Multiply" else o
                                          for o in opts]
    # Wrap option naming (original: No / Tile / Reflect; Extend is ours).
    for pid in ("wrapX", "wrapY"):
        if pid in ids:
            param(m, pid)["options"] = ["No", "Extend", "Tile", "Reflect"]
    if "transDir" in ids:
        param(m, "transDir")["options"] = ["Wipe Off to Bg", "Wipe On from Bg"]
    # Sapphire-common Crop Input section, before the finishing section.
    if "cropTop" not in ids:
        crop = [{"id": pid, "type": "float", "label": label, "default": 0.0,
                 "min": 0.0, "max": 0.49} for pid, label in CROP]
        at = next((i for i, p in enumerate(m["params"])
                   if p["id"].startswith("fin")), len(m["params"]))
        m["params"][at:at] = crop
        for preset in m["presets"]:
            for c in crop:
                preset["set"].setdefault(c["id"], 0.0)
        frag = d / m["passes"][-1]["shader"]
        g = frag.read_text(encoding="utf-8")
        assert "sx_crop_core" not in g, slug
        g, nsub = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                          r"vec4 sx_crop_core(vec2 \1)", g, count=1)
        assert nsub == 1, slug
        g += "\n" + CROP_GLSL
        frag.write_text(g, encoding="utf-8")


def unit_scale(p):
    label = p["label"]
    if "(%)" in label or label.endswith("%"):
        return "%", 1
    if "(px)" in label:
        return "px", 1
    if "(deg" in label:
        return "deg", 1
    if "(s)" in label:
        return "s", 1
    return None, 1


def main():
    mapping = []
    for slug in SLUGS:
        d = ROOT / "claude-src/sx_all" / slug
        m = load(d)
        if m.get("version") != "5.0.0":
            fix(slug, d, m)
            save(d, m)
        # Repair: shaders whose main arg is not named uv kept a duplicate
        # aurea_main and no sx_crop_core definition.
        frag = d / m["passes"][-1]["shader"]
        g = frag.read_text(encoding="utf-8")
        if "sx_crop_apply(sx_crop_core" in g and "vec4 sx_crop_core" not in g:
            g, nsub = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                              r"vec4 sx_crop_core(vec2 \1)", g, count=1)
            assert nsub == 1, slug
            frag.write_text(g, encoding="utf-8")
        name, n = transform(d)
        assert 80 <= n <= 160, (slug, n)
        m = load(d)
        assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
        original = set(ORIGINAL[slug].split()) | {c[0] for c in CROP}
        params = []
        seq = 0
        for p in m["params"]:
            ext = p["id"] not in original and p["id"] not in V3_ORIGINAL
            unit, scale = unit_scale(p)
            if ext:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": unit, "scale": scale,
                               "extension": True})
            else:
                seq += 1
                label = V3_ORIGINAL.get(p["id"], p["label"])
                params.append({
                    "id": p["id"],
                    "aeMatchName": f"{name}-{seq:04d}",
                    "aeLabel": label, "unit": unit, "scale": scale,
                    "extension": False})
        mapping.append({
            "pluginId": m["id"], "slug": slug, "aeMatchName": name,
            "aeName": name,
            "matchNameConfidence": "AE display name verified in Boris FX "
            "Sapphire AE documentation; matchName assumed equal to the "
            "display name and param matchNames are a sequential pattern "
            "(low confidence) - needs sample AEP verification",
            "params": params})
        print(f"{slug}: {name} {n} params, 14 presets")
    out = ROOT / "docs/aep/sapphire_part3.json"
    out.write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
