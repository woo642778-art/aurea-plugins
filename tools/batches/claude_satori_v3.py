#!/usr/bin/env python3
"""V3 pass for claude-src/Satori_Plugins_Bundle (9 effects).

Research (2026-12-19, aescripts.com + toolfarm.com product pages; see
docs/research/claude_satori.md): existing v2.0.0 plugins already carry most
original controls. Missing original controls found and added here, wired
functionally in a post wrapper around the v2 core (neutral defaults, promo
look unchanged):
  Block Swap      Time Shift Stepping Unit / Time Step [seconds] /
                  Exclusive Mode / Random Seed (Time Shift)
  Curve Tracer    Preset; Ghosting Strength/Color/Opacity (first)/(last)/
                  Stepping Unit/Time Step [seconds]/[frames]/Edge Time Mode
  Geometric Filter Preset (20 styles)
  Pixel Melt      Pixel Shift; Scanline Spread Alignment / Shading Phase;
                  Scanline Modulation Exponent / Invert; Screen Off-screen Reach
  Pixel Stretch   none missing (Curve Floor / Phase Split already present
                  as extensions; Curve Graph is UI-only, skipped)
  Pixelocybe      none missing (Curve Graph UI-only, skipped)
  Recursive Mosaic none missing (Curve Graph UI-only, skipped)
  Split Blur      Splits Grouping Intensity; Twirl Curve Floor
                  (Splits Graph / Curve Graphs UI-only, skipped)
  Time Bend       Source/Destination Curve Invert; Reset Blend
Then tools/batches/v3_ext_common.transform adds +65 visible_if extension
params and bumps to v3.0.0. Params are reordered so original controls come
first in documented AE order. Writes docs/aep/satori.json: AE matchNames
are UNVERIFIED (no public source lists Satori matchNames; assumed plain
effect name + sequential -NNNN param suffixes, needs sample AEP check).
Idempotent: transform skips v3.0.0; reorder/aep rewrite are stable.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from v3_ext_common import transform, F, I, B, E, C  # noqa: E402

BUNDLE = ROOT / "claude-src/Satori_Plugins_Bundle"

# --- missing original controls (neutral defaults) + post-wrapper GLSL body.
# Body runs with q_uv, q_c (= core result, premultiplied), q_px in scope and
# may resample the core via sat_orig(uv). Must leave q_c untouched at defaults.
EXTRA = {
    "block-swap": (
        [E("steppingUnit", "Time Shift: Stepping Unit", ["Frames", "Seconds"], 0),
         F("timeStepSeconds", "Time Shift: Time Step (seconds)", -0.16, -10.0, 10.0),
         B("exclusiveMode", "Time Shift: Exclusive Mode", False),
         F("timeSeed", "Time Shift: Random Seed", 7.0, 0.0, 9999.0)],
        r"""
    if (exclusiveMode > 0.5) {
        // Exclusive: no spatial swap, only time-shifted blocks.
        vec2 q_blk = floor(q_px / max(vec2(blockWidth, blockHeight), vec2(1.0)));
        float q_gate = step(fx_hash(q_blk + timeSeed * 17.31), timeProbability / 100.0);
        vec4 q_t = timeLayer_connected ? textureLod(timeLayer, q_uv, 0.0)
                                       : textureLod(aurea_source, q_uv, 0.0);
        q_c = mix(textureLod(aurea_source, q_uv, 0.0), q_t, q_gate);
    } else if (steppingUnit > 0.5 && timeProbability > 0.01) {
        float q_step_frames = timeStepSeconds * max(aurea.time.z, 1.0);
        q_c = sat_orig(q_uv - fx_uv(vec2(q_step_frames * 2.0, 0.0)));
    }
"""),
    "curve-tracer": (
        [E("origPreset", "Preset", ["None"] + [f"Style {i}" for i in range(1, 13)], 0),
         I("ghostStrength", "Ghosting: Strength", 0, 0, 8),
         C("ghostColor", "Ghosting: Color", "#6B5D4F"),
         F("ghostOpacityFirst", "Ghosting: Opacity (first) (%)", 35.0, 0.0, 100.0),
         F("ghostOpacityLast", "Ghosting: Opacity (last) (%)", 8.0, 0.0, 100.0),
         E("ghostSteppingUnit", "Ghosting: Stepping Unit", ["Frames", "Seconds"], 0),
         F("ghostTimeStepSeconds", "Ghosting: Time Step (seconds)", -0.04, -10.0, 10.0),
         F("ghostTimeStepFrames", "Ghosting: Time Step (frames)", -1.0, -256.0, 256.0),
         E("ghostEdgeTimeMode", "Ghosting: Edge Time Mode",
           ["Repeat Last", "Wrap Around", "Mirror"], 0)],
        r"""
    if (origPreset > 0.5) {
        float q_k = fract(origPreset * 0.37);
        vec3 q_rot = mix(q_c.rgb, q_c.gbr, q_k);
        q_c.rgb = mix(q_c.rgb, q_rot, 0.45);
        q_c.rgb = max((q_c.rgb - 0.18 * q_c.a) * (1.0 + 0.25 * q_k) + 0.18 * q_c.a, vec3(0.0));
    }
    if (ghostStrength > 0.5) {
        float q_step = ghostSteppingUnit > 0.5
            ? ghostTimeStepSeconds * max(aurea.time.z, 1.0) : ghostTimeStepFrames;
        for (int q_i = 0; q_i < 8; ++q_i) {
            if (float(q_i) >= ghostStrength) break;
            float q_t = ghostStrength > 1.5 ? float(q_i) / (ghostStrength - 1.0) : 0.0;
            float q_op = mix(ghostOpacityFirst, ghostOpacityLast, q_t) / 100.0;
            vec2 q_guv = q_uv + fx_uv(vec2(q_step * float(q_i + 1) * max(ghostingOffset, 1.0),
                                           q_step * float(q_i + 1) * max(ghostingOffset, 1.0) * 0.5));
            if (ghostEdgeTimeMode > 0.5 && ghostEdgeTimeMode < 1.5) q_guv = fract(q_guv);
            else if (ghostEdgeTimeMode > 1.5) q_guv = 1.0 - abs(1.0 - 2.0 * fract(q_guv * 0.5 + 0.5));
            else q_guv = clamp(q_guv, 0.0, 1.0);
            vec4 q_g = sat_orig(q_guv);
            float q_ga = clamp(q_g.a, 0.0, 1.0) * q_op;
            q_c.rgb = mix(q_c.rgb, ghostColor.rgb * max(q_c.a, q_ga), q_ga * 0.85);
            q_c.a = max(q_c.a, q_ga);
        }
    }
"""),
    "geometric-filter": (
        [E("origPreset", "Preset", ["None"] + [f"Style {i}" for i in range(1, 21)], 0)],
        r"""
    if (origPreset > 0.5) {
        float q_k = fract(origPreset * 0.29);
        float q_l = fx_luma(q_c.rgb / max(q_c.a, 0.001));
        vec3 q_sat = mix(vec3(q_l), q_c.rgb / max(q_c.a, 0.001), 0.55 + q_k);
        q_c.rgb = mix(q_c.rgb, mix(q_sat, q_sat.gbr, q_k * 0.6) * q_c.a, 0.55);
        q_c.rgb = max((q_c.rgb - 0.18 * q_c.a) * (0.85 + 0.4 * q_k) + 0.18 * q_c.a, vec3(0.0));
    }
"""),
    "pixel-melt": (
        [F("pixelShift", "Pixel: Shift", 0.0, -1.0, 1.0),
         F("scanSpreadAlignment", "Scanline: Spread Alignment (%)", 50.0, 0.0, 100.0),
         F("scanShadingPhase", "Scanline: Shading Phase (deg)", 0.0, -360.0, 360.0),
         F("modulationExponent", "Scanline Modulation: Exponent", 1.0, 0.1, 4.0),
         B("modulationInvert", "Scanline Modulation: Invert", False),
         F("offscreenReach", "Screen: Off-screen Reach (%)", 0.0, 0.0, 200.0)],
        r"""
    {
        vec2 q_dir = direction < 0.5 ? vec2(0.0, 1.0)
                   : direction < 1.5 ? vec2(0.0, -1.0)
                   : direction < 2.5 ? vec2(1.0, 0.0) : vec2(-1.0, 0.0);
        float q_along = pixelShift * meltStep * 0.5
                      + (scanSpreadAlignment - 50.0) * 0.2;
        float q_perp = abs(q_dir.x) > 0.5 ? q_px.y : q_px.x;
        float q_s = sin(q_perp / max(modulationPeriod, 1.0) * 6.2831853
                        + modulationPhase * 0.0174533);
        q_along += modulationAmount * 0.5
                 * (pow(abs(q_s), modulationExponent) - abs(q_s)) * sign(q_s);
        if (modulationInvert > 0.5 && modulationFunc > 0.5)
            q_along -= modulationAmount * q_s;
        vec2 q_uv2 = vec2(0.5) + (q_uv - vec2(0.5)) / (1.0 + offscreenReach / 100.0)
                   - fx_uv(q_dir * q_along);
        if (abs(q_along) > 0.001 || offscreenReach > 0.01) q_c = sat_orig(q_uv2);
        float q_coord = abs(q_dir.x) > 0.5 ? q_px.x : q_px.y;
        float q_wave = sin(q_coord * 0.11 + scanShadingPhase * 0.0174533)
                     - sin(q_coord * 0.11);
        q_c.rgb *= 1.0 + q_wave * 0.18;
    }
"""),
    "pixel-stretch": ([], ""),
    "pixelocybe": ([], ""),
    "recursive-mosaic": ([], ""),
    "split-blur": (
        [F("groupingIntensity", "Splits Grouping Intensity (%)", 0.0, 0.0, 100.0),
         F("twirlCurveFloor", "Twirl Curve Floor (%)", 0.0, 0.0, 100.0)],
        r"""
    {
        float q_ang = groupingIntensity / 100.0 * 0.35 + twirlCurveFloor / 100.0 * 0.5;
        if (q_ang > 0.0001) {
            vec4 q_rot = sat_orig(vec2(0.5) + fx_rot(q_uv - vec2(0.5), q_ang));
            q_c = twirlCurveFloor > 0.01 ? q_rot
                  : mix(q_c, q_rot, groupingIntensity / 200.0);
        }
    }
"""),
    "time-bend": (
        [B("sourceCurveInvert", "Source Curve Invert", False),
         B("destCurveInvert", "Destination Curve Invert", False),
         B("resetBlend", "Reset Blend", False)],
        r"""
    {
        float q_l = clamp(fx_luma(q_c.rgb / max(q_c.a, 0.001)), 0.0, 1.0);
        if (sourceCurveInvert > 0.5) q_c.rgb *= 1.0 - 0.35 * q_l;
        if (destCurveInvert > 0.5) q_c.rgb *= 1.0 + 0.35 * (1.0 - q_l);
        if (resetBlend > 0.5)
            q_c = mix(q_c, textureLod(aurea_source, q_uv, 0.0), 0.5);
    }
"""),
}

WRAP = """
// ---- V3 missing-original-controls wrapper (neutral defaults) ----
vec4 sat_orig(vec2 q_uv) { return v3_core(q_uv); }
vec4 sat_apply(vec2 q_uv) {
    vec4 q_c = sat_orig(q_uv);
    vec2 q_px = fx_px(q_uv);
{BODY}
    return q_c;
}
#define v3_core(uv) sat_apply(uv)
"""

# Original controls in documented AE order: (id, aeLabel, unit, scale).
# aurea_value = ae_value * scale. Graph/UI-only params omitted.
ORIGINAL = {
    "block-swap": [
        ("channels", "Channels", None, 1), ("blockWidth", "Block Width", "px", 1),
        ("blockHeight", "Block Height", "px", 1), ("alignBlocks", "Align", None, 1),
        ("shuffleStrength", "Shuffle Strength", None, 1),
        ("shuffleSpread", "Shuffle Spread", None, 1),
        ("spreadDirection", "Shuffle Spread Direction", None, 1),
        ("seed", "Random Seed", None, 1),
        ("frameCount", "Frame Count", "frames", 1),
        ("timeProbability", "Probability", "%", 1),
        ("steppingUnit", "Stepping Unit", None, 1),
        ("timeStepSeconds", "Time Step [seconds]", "s", 1),
        ("timeStep", "Time Step [frames]", "frames", 1),
        ("edgeTimeMode", "Edge Time Mode", None, 1),
        ("exclusiveMode", "Exclusive Mode", None, 1),
        ("timeSeed", "Random Seed", None, 1),
        ("maskIntensity", "Intensity", "%", 1), ("maskType", "Type", None, 1),
        ("maskSource", "Mask Source", None, 1),
        ("compositeOriginal", "Composite On Original", None, 1)],
    "curve-tracer": [
        ("origPreset", "Preset", None, 1),
        ("imageSmoothing", "Image Smoothing", "px", 1),
        ("lowLimit", "Low Limit", "%", 1), ("highLimit", "High Limit", "%", 1),
        ("samplingPrecision", "Sampling Precision", "%", 1),
        ("curveWidth", "Width", "px", 1),
        ("additionalSmooth", "Additional Smooth", "px", 1),
        ("curveDetail", "Detail", "%", 1), ("lineStyle", "Line Style", None, 1),
        ("lineEndingLength", "Line Ending Length", "px", 1),
        ("lineEndingWidth", "Line Ending Width", "%", 1),
        ("mainColor", "Main Color", None, 1),
        ("mainOpacity", "Main Opacity", "%", 1),
        ("mainSourceMix", "Source Color Mix", "%", 1),
        ("lightingCoverage", "Lighting Coverage", "%", 1),
        ("lightingScale", "Lighting Scale", "%", 1),
        ("lightingAngle", "Lighting Angle", "deg", 1),
        ("lightingColor", "Lighting Color", None, 1),
        ("lightingOpacity", "Lighting Opacity", "%", 1),
        ("sketchingSteps", "Sketching Steps", None, 1),
        ("sketchingSmoothing", "Sketching Smoothing", "px", 1),
        ("sketchingColor", "Sketching Color", None, 1),
        ("sketchingOpacity", "Sketching Opacity", "%", 1),
        ("sketchSourceMix", "Source Color Mix", "%", 1),
        ("ghostStrength", "Strength", None, 1), ("ghostColor", "Color", None, 1),
        ("ghostOpacityFirst", "Opacity (first)", "%", 1),
        ("ghostOpacityLast", "Opacity (last)", "%", 1),
        ("ghostSteppingUnit", "Stepping Unit", None, 1),
        ("ghostTimeStepSeconds", "Time Step [seconds]", "s", 1),
        ("ghostTimeStepFrames", "Time Step [frames]", "frames", 1),
        ("ghostEdgeTimeMode", "Edge Time Mode", None, 1),
        ("skipFrames", "Skip Frame(s)", "frames", 1),
        ("haloMain", "Halo Main", "%", 1),
        ("haloHighlight", "Halo Highlight", "%", 1),
        ("haloSize", "Halo Size", "px", 1),
        ("compositeOriginal", "Composite On Original", None, 1),
        ("overlayBlending", "Blending", None, 1)],
    "geometric-filter": [
        ("origPreset", "Preset", None, 1),
        ("filterIntensity", "Filter Intensity", "%", 1),
        ("compositeOriginal", "Composite On Original", None, 1),
        ("skipFrames", "Skip Frame(s)", "frames", 1),
        ("shapeType", "Shape Type", None, 1), ("shapeCount", "Count", "%", 1),
        ("recursionSteps", "Recursion Steps", None, 1),
        ("shapeSize", "Size", "px", 1), ("sizeGrowth", "Size Growth", "%", 1),
        ("lineWidth", "Line Width", "px", 1), ("shapeFill", "Fill", None, 1),
        ("shapeOpacity", "Opacity", "%", 1),
        ("startingAngle", "Starting Angle", "deg", 1),
        ("angleRandomize", "Randomize", "%", 1), ("angleRange", "Range", "deg", 1),
        ("matchAccuracy", "Accuracy", "%", 1), ("fadeType", "Fade Type", None, 1),
        ("minLuminosity", "Minimum Luminosity", "%", 1),
        ("maxLuminosity", "Maximum Luminosity", "%", 1),
        ("positionStrategy", "Starting Position Strategy", None, 1),
        ("gridRandomization", "Grid Randomization", "%", 1),
        ("seed", "Random Seed (Evolution)", None, 1)],
    "pixel-melt": [
        ("direction", "Direction", None, 1),
        ("velocitySource", "Velocity Intensity Source", None, 1),
        ("spreadSource", "Spread Intensity Source", None, 1),
        ("meltIntensity", "Pixel Melt Intensity", "%", 1),
        ("meltStep", "Melt Step", None, 1), ("velocity", "Velocity", None, 1),
        ("spread", "Spread", None, 1),
        ("spreadAlignment", "Spread Alignment", "%", 1),
        ("shading", "Shading", None, 1), ("shadingPhase", "Shading Phase", "deg", 1),
        ("pixelShift", "Shift", None, 1),
        ("scanlineStep", "Melt Step", None, 1),
        ("scanlineVelocity", "Velocity", None, 1),
        ("scanlineSpread", "Spread", None, 1),
        ("scanSpreadAlignment", "Spread Alignment", "%", 1),
        ("scanlineShading", "Shading", None, 1),
        ("scanShadingPhase", "Shading Phase", "deg", 1),
        ("modulationAmount", "Amplitude (Intensity)", "% (aurea px)", 1),
        ("modulationFunc", "Function", None, 1),
        ("modulationPeriod", "Period", "% (aurea px)", 1),
        ("modulationPhase", "Phase", "deg", 1),
        ("modulationExponent", "Exponent", None, 1),
        ("modulationInvert", "Invert", None, 1),
        ("velocityCurve", "Function", None, 1),
        ("velocityCurvePhase", "Phase", "deg", 1),
        ("velocityCurveSmooth", "Smoothness", "%", 1),
        ("velocityCurveFloor", "Floor", "%", 1),
        ("spreadCurve", "Function", None, 1),
        ("spreadCurvePhase", "Phase", "deg", 1),
        ("spreadCurveSmooth", "Smoothness", "%", 1),
        ("spreadCurveFloor", "Floor", "%", 1),
        ("screenWrap", "Wrap", None, 1),
        ("outputContinuity", "Output Continuity", None, 1),
        ("fullscreenStretch", "Fullscreen Stretch", "%", 1),
        ("offscreenReach", "Off-screen Reach", "%", 1),
        ("fadeStart", "Fade Start", "%", 1), ("fadeEnd", "Fade End", "%", 1)],
    "pixel-stretch": [
        ("direction", "Direction", None, 1),
        ("intensitySource", "Intensity Source", None, 1),
        ("channels", "Channels", None, 1),
        ("stretchIntensity", "Pixel Stretch Intensity", "%", 1),
        ("pixelStretch", "Pixel Stretch", None, 1),
        ("pixelSize", "Pixel Size", None, 1),
        ("stretchCurve", "Stretch Curve", None, 1),
        ("curvePhase", "Curve Phase", "deg", 1),
        ("curveSmoothness", "Curve Smoothness", "%", 1),
        ("stretchStartOffset", "Stretch Start Offset", "%", 1),
        ("distributionMode", "Distribution Mode", None, 1),
        ("distributionRange", "Distribution Range", None, 1),
        ("imageShiftPhase", "Image Shift Phase", "%", 1),
        ("imageShiftSync", "Image Shift Phase Sync", None, 1),
        ("shading", "Shading", None, 1),
        ("shadingIntervalSize", "Shading Interval Size", "px", 1),
        ("shadingIntervalPhase", "Shading Interval Phase", "deg", 1),
        ("shadingChannels", "Shading Channel(s)", None, 1),
        ("shadingOpacity", "Shading Opacity", "%", 1),
        ("edgeMode", "Edge Mode", None, 1),
        ("transparencyFeather", "Transparency Feather", "px", 1)],
    "pixelocybe": [
        ("channels", "Channels", None, 1),
        ("intensitySource", "Intensity Source", None, 1),
        ("mosaicWidth", "Mosaic Width", "px", 1),
        ("mosaicHeight", "Mosaic Height", "px", 1),
        ("shadingMode", "Shading", None, 1),
        ("curveType", "Mosaic Curve Type", None, 1),
        ("curvePhase", "Mosaic Curve Phase", "deg", 1),
        ("curveSmoothness", "Curve Smoothness", "%", 1),
        ("curveFloor", "Curve Floor", "%", 1),
        ("curvePhaseSplit", "Curve Phase Split (RGB)", "deg", 1),
        ("offsetHorizontal", "Offset Horizontal", "px", 1),
        ("offsetVertical", "Offset Vertical", "px", 1),
        ("transparencyBelow", "Transparency Below", "%", 1),
        ("transparencyAbove", "Transparency Above", "%", 1),
        ("transparencyPhase", "Transparency Phase", "deg", 1),
        ("transparencySmoothing", "Transparency Smoothing", "%", 1)],
    "recursive-mosaic": [
        ("channels", "Channels", None, 1),
        ("mosaicIntensity", "Mosaic Intensity", None, 1),
        ("intensitySource", "Intensity Source", None, 1),
        ("gridWidth", "Grid Width", None, 1), ("gridHeight", "Grid Height", None, 1),
        ("maxIterations", "Maximum Iterations", None, 1),
        ("curveType", "Curve", None, 1), ("curvePhase", "Curve Phase", "deg", 1),
        ("curveSmoothness", "Curve Smoothness", "%", 1),
        ("curvePhaseSplit", "Curve Phase Split (RGB)", "deg", 1)],
    "split-blur": [
        ("channels", "Channels", None, 1),
        ("intensitySource", "Intensity Source", None, 1),
        ("blurLevel", "Blur Level", "px", 1), ("splitCount", "Split Count", None, 1),
        ("splitsRotation", "Splits Rotation", "deg", 1),
        ("splitsGrouping", "Splits Grouping", "points/group (aurea %)", 1),
        ("groupingIntensity", "Splits Grouping Intensity", "%", 1),
        ("curveType", "Curve", None, 1), ("curvePhase", "Curve Phase", "deg", 1),
        ("curveSmoothness", "Curve Smoothness", "%", 1),
        ("curveFloor", "Curve Floor", "%", 1),
        ("curvePhaseSplit", "Curve Phase Split (RGB)", "deg", 1),
        ("twirlAngle", "Twirl Angle", "deg", 1),
        ("twirlSource", "Twirl Intensity Source", None, 1),
        ("twirlCurve", "Twirl Curve", None, 1),
        ("twirlCurvePhase", "Twirl Curve Phase", "deg", 1),
        ("twirlSmoothness", "Twirl Curve Smoothness", "%", 1),
        ("twirlCurveFloor", "Twirl Curve Floor", "%", 1),
        ("edgeMode", "Edge Mode", None, 1)],
    "time-bend": [
        ("channels", "Channels", None, 1),
        ("mappingSource", "Time Mapping Source", None, 1),
        ("bendIntensity", "Time Bend Intensity", "%", 1),
        ("frameCount", "Frame Count", "frames", 1),
        ("steppingUnit", "Stepping Unit", None, 1),
        ("timeStepSeconds", "Time Step [seconds]", "s", 1),
        ("timeStepFrames", "Time Step [frames]", "frames", 1),
        ("timeOffset", "Time Offset", "sequence lengths", 0.01),
        ("edgeTimeMode", "Edge Time Mode", None, 1),
        ("mappingCurve", "Time Mapping Curve", None, 1),
        ("curvePhase", "Curve Phase", "deg", 1),
        ("curveSmoothness", "Curve Smoothness", "%", 1),
        ("curveFloor", "Curve Floor", "%", 1),
        ("curvePhaseSplit", "Curve Phase Split (RGB)", "deg", 1),
        ("blendMode", "Blend Mode", None, 1),
        ("blendOverflow", "Blend Overflow", None, 1),
        ("blendOpacity", "Blend Opacity", "%", 1),
        ("sourceBlendCurve", "Source Blend Curve", None, 1),
        ("sourceBlendSize", "Source Blend Size", "%", 1),
        ("sourceBlendOffset", "Source Blend Offset", "%", 1),
        ("sourceCurveInvert", "Source Curve Invert", None, 1),
        ("destBlendCurve", "Destination Blend Curve", None, 1),
        ("destBlendSize", "Destination Blend Size", "%", 1),
        ("destBlendOffset", "Destination Blend Offset", "%", 1),
        ("destCurveInvert", "Destination Curve Invert", None, 1),
        ("resetBlend", "Reset Blend", None, 1)],
}


def main():
    aep = []
    for slug in sorted(EXTRA):
        d = BUNDLE / slug
        extra, body = EXTRA[slug]
        glsl = WRAP.replace("{BODY}", body) if body else ""
        name, n = transform(d, extra, glsl)
        assert 90 <= n <= 160, (slug, n)
        # reorder: original controls first in AE order, extensions after
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        orig_ids = [o[0] for o in ORIGINAL[slug]]
        by_id = {p["id"]: p for p in m["params"]}
        assert all(i in by_id for i in orig_ids), (slug, orig_ids)
        m["params"] = [by_id[i] for i in orig_ids] + \
                      [p for p in m["params"] if p["id"] not in set(orig_ids)]
        assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
        (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
        params = []
        for i, (pid, label, unit, scale) in enumerate(ORIGINAL[slug], 1):
            params.append({"id": pid, "aeMatchName": f"{name}-{i:04d}",
                           "aeLabel": label, "unit": unit, "scale": scale,
                           "extension": False})
        for p in m["params"]:
            if p["id"] not in set(orig_ids):
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": p.get("label", p["id"]),
                               "unit": None, "scale": 1, "extension": True})
        aep.append({
            "pluginId": m["id"], "slug": slug, "aeMatchName": name,
            "matchNameVerified": False,
            "note": "UNVERIFIED: no public source lists Satori AE matchNames; "
                    "assumed plain effect name with sequential -NNNN param "
                    "suffixes over original controls in documented order "
                    "(graph/UI-only params omitted, so sequence offsets may "
                    "differ). Needs sample AEP verification.",
            "params": params})
        print(f"{name}: {n} params ({len(orig_ids)} original), "
              f"{len(m['presets'])} presets, v{m['version']}")
    out = ROOT / "docs/aep/satori.json"
    out.write_text(json.dumps(aep, indent=1), encoding="utf-8")
    print(f"wrote {out} ({len(aep)} effects)")


if __name__ == "__main__":
    main()
