#!/usr/bin/env python3
"""V3 pass for Pixel Sorter Studio bundle (9 effects, claude-src).

Audit vs vendor docs (pixelsorter.studio/support/docs/{ballpoint,glasswork,
hydrochrome,madpainter,motionextractor,motionmosh,pixelgalactic,
pixelsorter4}, fetched 2026-12-19; see docs/research/claude_pss.md):
the v2.0.0 rebuild already carries the FULL documented control set for
BallPoint, Glasswork, HydroChrome, MAD PAINTER, Motion Extractor,
Motion Mosh and Pixel Galactic (documented ranges already match:
Iterations 1-20, Frames 3-50, Trail Frames 2-400, Stroke Count <=32768),
so for those this pass only fixes original order/labels/option order and
applies the v3 extension framework. Pixel Sorter 2/3 were missing
family controls documented for Pixel Sorter 4 (Fill, Trigger From,
Sort From, XOR sort key; PS3 also Use All Masks and Noise Seed) - added
here functionally with neutral defaults; their presence in the v2/v3
AE panels is UNVERIFIED (v4 docs are the public source), as are all
AE matchNames (no public source found): aeMatchName = display name,
param matchNames sequential, matchNameVerified=false in the mapping.
Preset-menu / Register (licence) controls omitted: no AUREA equivalent.
Simple/Advanced Mode is a v4 feature, not added to 2/3.
Promo defaults unchanged. Idempotent: v3.0.0 plugins are skipped.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from v3_ext_common import transform, VERSION  # noqa: E402

BUNDLE = ROOT / "claude-src" / "Pixel_Sorter_Studio_Bundle"
SLUGS = ("ballpoint glasswork hydrochrome mad-painter motion-extractor "
         "motion-mosh pixel-galactic pixel-sorter-2 pixel-sorter-3").split()

# Original documented controls, in documented order (vendor docs).
ORIG = {
 "ballpoint": "detailRadius coverageEnergy edgeTracking strokeAngle crossAngle randomSeed strokeCount strokeLength strokeWidth subdivision trimSegments inkColor useOriginal paintOn blendingMode glowType glowSize glowIntensity glowThreshold",
 "glasswork": "patternType patternSize patternAngle patternPosition patternSmoothness customTexture xDisplacement yDisplacement refraction ior chromaticAberration bluriness blurSamples frostiness frostScale specular roughness lightPosition lightHeight lightColor lightingDepth shading physicalGlass softboxWidth softboxHeight softboxRotation envFill reflectionSamples",
 "hydrochrome": "iterations seed followCompTime timeOffset displace uniformDisplace displaceX displaceY displaceAngle hue chromatic adding power multiplier outputAlpha",
 "mad-painter": "seed paintFrames lightEnabled normalDepth lightSpread lightPosition lightSpecular brushType sizeFills sizeContours sizeDetails thickness brushLength paintThickness spill randomize background paintAmount",
 "motion-extractor": "frames framesOffset framesFade blendingMode diffAlgorithm motionAmplification chromaticAberration normalizeMotion outputMode",
 "motion-mosh": "frames framesOffset minVelocity maxVelocity motionAngle motionSize amount trails displacement chromatic chromaticOffset premultiply",
 "pixel-galactic": "trailFrames trailFade bufferSize blockSizeX blockSizeY blockUniform blockDriftX blockDriftY chromaticOffset noiseIntensity noiseLength preTrailNoise motionOnlyNoise blendWithSource motionThreshold motionFeather maskPreview",
 "pixel-sorter-2": "thresholdLow thresholdHigh affect sortAngle stretch stretchFactor stretchPriority trigger sortBy triggerFrom sortFrom fill pop popWhere stripBlur blockWidth blockHeight maxLength invertSort resolution affectBackground cycle animGrowth stripOffset offsetRandom seed featherStart featherEnd outputMode preserveAlpha",
 "pixel-sorter-3": "thresholdLow thresholdHigh affect sortAngle maskLayer useAllMasks stretch stretchFactor stretchPriority trigger sortBy triggerFrom sortFrom fill pop popWhere stripBlur blockWidth blockHeight maxLength invertSort mirrorSort resolution affectBackground cycle animGrowth stripOffset offsetRandom seed featherStart featherEnd noiseAmount noiseScale noiseComplexity noiseSeed particles particleSpacing particleLength particleSize particleSpeed particleDirection particleBrightness outputMode preserveAlpha",
}
ORIG = {k: v.split() for k, v in ORIG.items()}

# Exact AE labels as documented (section prefixes dropped).
AE_LABEL = {
 "detailRadius": "Detail Radius", "coverageEnergy": "Coverage Energy",
 "edgeTracking": "Edge Tracking", "strokeAngle": "Stroke Angle",
 "crossAngle": "Cross Angle", "randomSeed": "Random Seed",
 "strokeCount": "Stroke Count", "strokeLength": "Stroke Length",
 "strokeWidth": "Stroke Width", "subdivision": "Subdivision",
 "trimSegments": "Trim Segments", "inkColor": "Ink Color",
 "useOriginal": "Use Original", "paintOn": "Paint On",
 "blendingMode": "Blending Mode", "glowType": "Glow Type",
 "glowSize": "Glow Size", "glowIntensity": "Glow Intensity",
 "glowThreshold": "Glow Threshold",
 "patternType": "Pattern Type", "patternSize": "Pattern Size",
 "patternAngle": "Pattern Angle", "patternPosition": "Pattern Position",
 "patternSmoothness": "Pattern Smoothness",
 "customTexture": "Custom Texture",
 "xDisplacement": "X Displacement", "yDisplacement": "Y Displacement",
 "refraction": "Refraction", "ior": "Index of Refraction",
 "chromaticAberration": "Chromatic Aberration",
 "bluriness": "Bluriness", "blurSamples": "Blur Samples",
 "frostiness": "Frostiness", "frostScale": "Frost Scale",
 "specular": "Specular", "roughness": "Roughness",
 "lightPosition": "Light Position", "lightHeight": "Light Height",
 "lightColor": "Light Color", "lightingDepth": "Lighting Depth",
 "shading": "Shading", "physicalGlass": "Enable Physical Glass",
 "softboxWidth": "Softbox Width", "softboxHeight": "Softbox Height",
 "softboxRotation": "Softbox Rotation", "envFill": "Environment Fill",
 "reflectionSamples": "Reflection Samples",
 "iterations": "Iterations", "seed": "Seed",
 "followCompTime": "Follow Comp Time", "timeOffset": "Time Offset",
 "displace": "Displace", "uniformDisplace": "Uniform Displace",
 "displaceX": "Displace X", "displaceY": "Displace Y",
 "displaceAngle": "Displace Angle", "hue": "Hue",
 "chromatic": "Chromatic", "adding": "Adding", "power": "Power",
 "multiplier": "Multiplier", "outputAlpha": "Output Alpha",
 "paintFrames": "Paint over n. frames", "lightEnabled": "Enabled",
 "normalDepth": "Normal Depth", "lightSpread": "Spread",
 "lightSpecular": "Light Specular", "brushType": "Type",
 "sizeFills": "Size of Fills", "sizeContours": "Size of Contours",
 "sizeDetails": "Size of Details", "thickness": "Thickness",
 "brushLength": "Length", "paintThickness": "Paint Thickness",
 "spill": "Spill", "randomize": "Randomize", "background": "Background",
 "paintAmount": "Paint Amount",
 "frames": "Frames", "framesOffset": "Frames offset",
 "framesFade": "Frames Fade", "diffAlgorithm": "Difference algorithm",
 "motionAmplification": "Motion Amplification",
 "normalizeMotion": "Normalize", "outputMode": "Output",
 "minVelocity": "Min Velocity", "maxVelocity": "Max Velocity",
 "motionAngle": "Motion Angle", "motionSize": "Motion Size",
 "amount": "Amount", "trails": "Trails", "displacement": "Displacement",
 "chromaticOffset": "Chromatic Offset", "premultiply": "Premultiply",
 "trailFrames": "Trail Frames", "trailFade": "Trail Fade",
 "bufferSize": "Buffer Size", "blockSizeX": "Block Size X",
 "blockSizeY": "Block Size Y", "blockUniform": "Block Size Uniform",
 "blockDriftX": "Block Drift X", "blockDriftY": "Block Drift Y",
 "noiseIntensity": "Noise Intensity",
 "noiseLength": "Noise Injection Length",
 "preTrailNoise": "Pre-Trail Noise",
 "motionOnlyNoise": "Motion-Only Noise",
 "blendWithSource": "Blend With Source",
 "motionThreshold": "Motion Threshold",
 "motionFeather": "Motion Feather", "maskPreview": "Mask Preview",
 "thresholdLow": "Threshold <", "thresholdHigh": "Threshold >",
 "affect": "Affect", "sortAngle": "Angle", "stretch": "Stretch",
 "stretchFactor": "Factor", "stretchPriority": "Priority",
 "trigger": "Trigger", "sortBy": "Sort by",
 "triggerFrom": "Trigger from", "sortFrom": "Sort from", "fill": "Fill",
 "pop": "Pop", "popWhere": "Pop where", "stripBlur": "Blur",
 "blockWidth": "Block Width", "blockHeight": "Block Height",
 "maxLength": "Length", "invertSort": "Invert", "mirrorSort": "Mirror",
 "resolution": "Resolution", "affectBackground": "Affect Background",
 "cycle": "Cycle", "animGrowth": "Anim Growth", "stripOffset": "Offset",
 "offsetRandom": "Offset Random", "featherStart": "Feather Start",
 "featherEnd": "Feather End", "preserveAlpha": "Preserve alpha channel",
 "maskLayer": "Constraint", "useAllMasks": "Use all masks",
 "noiseAmount": "Noise Amount", "noiseScale": "Noise Scale",
 "noiseComplexity": "Noise Complexity", "noiseSeed": "Noise Seed",
 "particles": "Floating Particles",
 "particleSpacing": "Particle Spacing", "particleLength": "Particle Length",
 "particleSize": "Particle Size", "particleSpeed": "Particle Speed",
 "particleDirection": "Particle Direction",
 "particleBrightness": "Particle Brightness",
}
# per-slug label overrides (same id, different documented label)
AE_LABEL_SLUG = {
 ("motion-mosh", "chromaticOffset"): "Chromatic Offset (angle)",
 ("pixel-sorter-2", "seed"): "Random seed",
 ("pixel-sorter-3", "seed"): "Random seed",
 ("pixel-sorter-2", "outputMode"): "Output Mode",
 ("pixel-sorter-3", "outputMode"): "Output Mode",
}


def B(i, label, d=False):
    return {"id": i, "type": "bool", "label": label, "default": d}


def I(i, label, d, lo, hi):
    return {"id": i, "type": "int", "label": label, "default": d,
            "min": lo, "max": hi}


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# Missing original-family controls (neutral defaults, wired via PATCH).
ADD = {
 "pixel-sorter-2": [L("triggerFrom", "Trigger From (layer)"),
                    L("sortFrom", "Sort From (layer)"),
                    B("fill", "Fill (edge strip)", False)],
 "pixel-sorter-3": [L("triggerFrom", "Trigger From (layer)"),
                    L("sortFrom", "Sort From (layer)"),
                    B("fill", "Fill (edge strip)", False),
                    B("useAllMasks", "Use All Masks", False),
                    I("noiseSeed", "Noise: Seed", 9, 0, 999)],
}

_PS_PATCH = [
 ("pass1.frag",
  "    return dot(q_rgb, vec3(0.2126, 0.7152, 0.0722));",
  "    if (q_m == 10) {  // XOR key (documented for Pixel Sorter 4)\n"
  "        int q_x = int(q_rgb.r * 255.0) ^ int(q_rgb.g * 255.0) ^\n"
  "                  int(q_rgb.b * 255.0);\n"
  "        return float(q_x) / 255.0;\n"
  "    }\n"
  "    return dot(q_rgb, vec3(0.2126, 0.7152, 0.0722));"),
 ("pass1.frag",
  "        float q_trig = ps_key(q_c, trigger);",
  "        float q_trig = triggerFrom_connected\n"
  "            ? ps_key(textureLod(triggerFrom, q_suv, 0.0), trigger)\n"
  "            : ps_key(q_c, trigger);"),
 ("pass1.frag",
  "        q_in *= step(0.02, q_c.a + 0.001);",
  "        // Fill: also sort the last strip touching the frame edge\n"
  "        // (no alpha gate on edge samples).\n"
  "        q_in *= fill > 0.5 ? 1.0 : step(0.02, q_c.a + 0.001);"),
]
PATCH = {
 "pixel-sorter-2": _PS_PATCH + [
  ("pass1.frag",
   "        float q_key = ps_key(q_c, sortBy) + keyOffset / 100.0;",
   "        float q_key = (sortFrom_connected\n"
   "            ? ps_key(textureLod(sortFrom, q_suv, 0.0), sortBy)\n"
   "            : ps_key(q_c, sortBy)) + keyOffset / 100.0;")],
 "pixel-sorter-3": _PS_PATCH + [
  ("pass1.frag",
   "        float q_key = ps_key(q_c, sortBy);",
   "        float q_key = sortFrom_connected\n"
   "            ? ps_key(textureLod(sortFrom, q_suv, 0.0), sortBy)\n"
   "            : ps_key(q_c, sortBy);"),
  ("pass1.frag",
   "                              aurea.time.x * noiseSpeed * 0.35 + float(seed),",
   "                              aurea.time.x * noiseSpeed * 0.35 + float(noiseSeed),"),
  ("pass1.frag",
   "            q_in *= mix(1.0, step(0.5, q_m), maskAmount / 100.0);",
   "            // Use All Masks: soft combined-mask value instead of a\n"
   "            // hard single-mask threshold.\n"
   "            q_in *= useAllMasks > 0.5\n"
   "                ? mix(1.0, clamp(q_m, 0.0, 1.0), maskAmount / 100.0)\n"
   "                : mix(1.0, step(0.5, q_m), maskAmount / 100.0);")],
}

# Manifest label fixes toward documented names (defaults untouched).
LABEL_FIX = {
 "glasswork": {"physicalGlass": "Physical Glass: Enable Physical Glass"},
 "mad-painter": {"paintFrames": "Paint Over n. Frames"},
 "pixel-sorter-2": {"invertSort": "Invert", "stripBlur": "Look: Blur (px)"},
 "pixel-sorter-3": {"invertSort": "Invert", "mirrorSort": "Mirror",
                    "stripBlur": "Look: Blur (px)"},
}


def apply(slug):
    d = BUNDLE / slug
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m
    by_id = {p["id"]: p for p in m["params"]}
    for p in ADD.get(slug, []):
        if p["id"] not in by_id:
            m["params"].append(p)
            by_id[p["id"]] = p
            for preset in m["presets"]:
                if p["type"] != "layerImage":
                    preset["set"].setdefault(p["id"], p["default"])
    for pid, label in LABEL_FIX.get(slug, {}).items():
        by_id[pid]["label"] = label
    if slug in ("pixel-sorter-2", "pixel-sorter-3"):
        # XOR is a documented Sort-by option (v4); append so existing
        # preset enum indices keep their meaning.
        opts = by_id["sortBy"]["options"]
        if "XOR" not in opts:
            opts.append("XOR")
    if slug == "mad-painter":
        # Documented Background order: Original / White / Black /
        # Transparent (was Original / Black / White / Transparent).
        bg = by_id["background"]
        if bg["options"] == ["Original", "Black", "White", "Transparent"]:
            bg["options"] = ["Original", "White", "Black", "Transparent"]
            remap = {0: 0, 1: 2, 2: 1, 3: 3}
            bg["default"] = remap[bg["default"]]
            for preset in m["presets"]:
                if "background" in preset["set"]:
                    preset["set"]["background"] = remap[
                        preset["set"]["background"]]
            # shader: q_bg 1=Black 2=White -> swap to 1=White 2=Black
            for fname in ("pass1.frag", "pass2.frag"):
                f = d / fname
                text = f.read_text(encoding="utf-8")
                if "q_bg == 1" in text or "q_bg == 2" in text:
                    text = (text.replace("q_bg == 1", "q_bg == @@")
                                .replace("q_bg == 2", "q_bg == 1")
                                .replace("q_bg == @@", "q_bg == 2"))
                    f.write_text(text, encoding="utf-8")
    # originals first in documented order, extensions keep relative order
    orig = [by_id[i] for i in ORIG[slug]]
    rest = [p for p in m["params"] if p["id"] not in set(ORIG[slug])]
    m["params"] = orig + rest
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    for fname, old, new in PATCH.get(slug, []):
        f = d / fname
        text = f.read_text(encoding="utf-8")
        assert text.count(old) == 1, (slug, fname, old[:60], text.count(old))
        f.write_text(text.replace(old, new), encoding="utf-8")
    name, n = transform(d)
    print(f"{slug}: {name} {n} params")
    return json.loads((d / "plugin.json").read_text(encoding="utf-8"))


def unit_scale(slug, p):
    """(unit, scale): aurea_value = ae_value * scale. AE thresholds are
    documented 0..1 while AUREA shows %; angles are degrees in the
    manifest (radians only inside GLSL)."""
    pid = p["id"]
    if pid in ("thresholdLow", "thresholdHigh"):
        return "0-1", 100
    if p["type"] == "angle":
        return "deg", 1
    if p["type"] == "color":
        return "rgb 0-1", 1
    if p["type"] == "point":
        return "uv 0-1", 1
    label = p.get("label", "")
    if "(%)" in label:
        return "%", 1
    if "(px)" in label:
        return "px", 1
    if "(s)" in label:
        return "s", 1
    return None, 1


def mapping(manifests):
    out = []
    for slug in SLUGS:
        m = manifests[slug]
        ae = m["name"]["en"]
        orig = ORIG[slug]
        params, seq = [], 0
        for p in m["params"]:
            pid = p["id"]
            if pid in orig:
                seq += 1
                unit, scale = unit_scale(slug, p)
                params.append({
                    "id": pid, "aeMatchName": f"{ae}-{seq:04d}",
                    "aeLabel": AE_LABEL_SLUG.get((slug, pid),
                                                 AE_LABEL.get(pid, p["label"])),
                    "unit": unit, "scale": scale, "extension": False})
            else:
                params.append({"id": pid, "aeMatchName": None,
                               "aeLabel": None, "unit": None, "scale": 1,
                               "extension": True})
        out.append({
            "pluginId": m["id"], "slug": slug, "aeMatchName": ae,
            "matchNameVerified": False,
            "note": "No public source for Pixel Sorter Studio AE "
                    "matchNames (vendor docs + web search 2026-12-19); "
                    "aeMatchName assumed = display name, param "
                    "matchNames sequential over documented original "
                    "controls in documented order. Preset/Register "
                    "controls omitted. Pixel Sorter 2/3 Fill, Trigger "
                    "from, Sort from, XOR (and PS3 Use all masks, Noise "
                    "Seed) documented for Pixel Sorter 4 / v3 feature "
                    "list; presence/order in v2/v3 panels unverified. "
                    "Needs sample AEP verification.",
            "scaleNote": "aurea_value = ae_value * scale",
            "params": params})
    p = ROOT / "docs" / "aep" / "pixel_sorter_studio.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", p)


if __name__ == "__main__":
    manifests = {slug: apply(slug) for slug in SLUGS}
    mapping(manifests)
