#!/usr/bin/env python3
"""V3 Sapphire group 1: audit fixes vs Boris FX AE docs, then transform().

Effects: aurora bleach-bypass blur blur-directional cartoon caustics
chromatic-aberration clouds digital-damage dissolve-blur dissolve-distort
dissolve-glow dissolve-speckle distort distort-rgb edge-rays emboss
film-effect (claude-src/sx_all).

Per effect: original controls first in documented AE order (ORIG below),
label/default/range/option fixes (FIX), missing original params added and
wired into the core shader (ADD + PATCH), then claude_sx_v3_common.transform
adds the Sapphire-common masking/background + extension sections (v5.0.0).
Also writes docs/aep/sapphire_part1.json. Idempotent: plugins already at
5.0.0 are skipped (fixes are recorded here, not in the old generators).
Research: docs/research/sx_v3_part1.md. Own maths/presets only.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from claude_sx_v3_common import transform, VERSION

SLUGS = ("aurora bleach-bypass blur blur-directional cartoon caustics "
         "chromatic-aberration clouds digital-damage dissolve-blur "
         "dissolve-distort dissolve-glow dissolve-speckle distort "
         "distort-rgb edge-rays emboss film-effect").split()

# Original AE controls in documented order (Mocha tracking group and
# Load/Save Preset + Show-widget checkboxes omitted: no Mocha/widgets in
# AUREA; v3 masking section covers the masking role). Everything not listed
# here is an extension (incl. the old finishing section and v3 sections).
ORIG = {
 "aurora": "maskLayer mode startPt cp1On cp1 cp2On cp2 cp3On cp3 cp4On cp4 endPt startColor endColor colorPhase strokeSize brightness softness softRelY swirlComplexity swirlMag magRelY swirlFreq freqRelY swirlSpeedX swirlSpeedY lightBright lightPos lightColor ambientLight lightRadius lightSoft seed bgBright combine affectAlpha maskUse maskBlur maskInvert opacityMode",
 "bleach-bypass": "maskLayer amount softFocus sharpenAmt saturation scaleLights offsetDarks grainAmp grainAmpR grainAmpG grainAmpB grainDarks grainBrights grainBlur grainBlurR grainBlurG grainBlurB grainMono grainSeed scaleColors maskUse maskBlur maskInvert",
 "blur": "maskLayer blurMode blurAmt blurRelX blurRelY brightness scaleOpacity offsetDarks mixSrc filterType subpixel maskInvert maskUse softBorders opacityMode",
 "blur-directional": "maskLayer blurAmt dirAngle shift bias blurRed blurGreen blurBlue shiftRed shiftGreen shiftBlue brightness offsetDarks mixSrc edgeMode filterType maskInvert maskUse softBorders opacityMode",
 "cartoon": "maskLayer edgeWidth edgeStrength edgeThreshold edgeColor suppressSmall edgeSharpen smoothAmt posterizeAmt posterizeSmooth posterizePhase saturation scaleLights offsetDarks tintLights tintDarks mixWithSource maskUse maskBlur maskInvert opacityMode",
 "caustics": "bumpLayer maskLayer rayFocus rayDensity rayBlur frequency complexity shift speed seed blurBump brightness1 color1 color0 offset0 scaleLights hueShift saturation bgBright bgCombine inOpacity outOpacity maskUse maskBlur maskInvert",
 "chromatic-aberration": "lensLayer matteLayer amount blurLens rotateWarpDir warpRed warpBlue steps color1 amountRelX amountRelY wrapMode blurMatte invertMatte matteUse opacityMode",
 "clouds": "maskLayer frequency freqRelX octaves seed boilingMode boilDetails boilSpeed shiftStart shiftSpeed preScaleLights preOffsetDarks brightness1 color1 midEn1 midColor1 midEn2 midColor2 midEn3 midColor3 color0 offset0 scaleLights offsetDarks hueShift saturation bgBright combine inOpacity outOpacity maskUse maskBlur maskInvert",
 "digital-damage": "maskLayer intensity timeIntensity damageSize damageSizeRelX freezeOn freezeThreshold freezeSaturation freezeQuality freezeErrs freezeFrames freezeBlinkFreq freezeAlways shiftOn shiftAmount shiftThreshold shiftBlinkFreq shiftAlways brightsOn brightsThreshold brightsBandThreshold brightsBandFreq brightsBlinkFreq brightsAlways pixelateOn pixelateFreq pixelateThreshold pixelateOverdrive pixelateBlinkFreq pixelateAlways blockNoiseOn blocksIntensity blocksThreshold blocksSoftness blocksChroma blocksAffectAlpha blocksBlinkFreq blocksAlways invertOn invertThreshold invertDarken invertPatternFreq invertBlinkFreq invertAlways flowOn flowBlockFreq flowDamageAmt flowThreshold flowSpeed seed opacityMode maskUse maskBlur maskInvert",
 "dissolve-blur": "bgLayer transDir autoTrans percent blurAmt blurRelX blurRelY blurRelFrom blurRelTo blurFilter opacityMode",
 "dissolve-distort": "bgLayer transDir autoTrans percent amplitude relFrom relTo smoothness rotateWarp slowIn slowOut edgeMode filterOn opacityMode",
 "dissolve-glow": "bgLayer transDir autoTrans percent dissolveSpeed glowBright glowThr glowColor glowWidth widthX widthY widthR widthG widthB relFromBright relFromWidth fromOffThr relFromColor relToBright relToWidth toOffThr relToColor affectAlpha opacityMode",
 "dissolve-speckle": "bgLayer transDir autoTrans percent frequency freqRelY octaves seed edgeSoft opacityMode",
 "distort": "lensLayer matteLayer maskLens amount fine blurLens rotWarp amountRel wrapX wrapY filterOn blurMatte invertMatte matteUse opacityMode",
 "distort-rgb": "lensLayer matteLayer amount blurLens rotWarp warpRed warpGreen warpBlue amountRel wrapX wrapY filterOn blurMatte invertMatte matteUse opacityMode",
 "edge-rays": "bgLayer matteLayer center raysLength lengthRed lengthGreen lengthBlue reverseRays raysBright blurRays blurRel raysColor darkRays biasOuter raysRes showMode edgeThick edgeBright edgeSubpixel shimmerAmp shimmerFreq shimmerSeed shimmerShift shimmerSpeed atmoAmp atmoFreq atmoDetail atmoSeed atmoSpeed affectAlpha fromAlpha underSource srcOpacity bgBright matteType blurMatte invertMatte expandBorders opacityMode",
 "emboss": "bumpLayer maskLayer lightDir brightness lightColor bumpsScale bumpsThr bumpsSmooth subpixelSmooth maskUse maskBlur maskInvert opacityMode",
 "film-effect": "maskLayer negFilm printFilm blurInput scaleCC inputGamma outputGamma negExposure printExposure printRed printGreen printBlue scaleBrights offsetDarks glowBrightness glowSoftFocus glowWidth glowWidthRed glowWidthGreen glowWidthBlue grainAmp grainAmpRed grainAmpGreen grainAmpBlue grainAmpDarks grainAmpBrights midtoneRed midtoneGreen midtoneBlue grainBlur grainBlurRed grainBlurGreen grainBlurBlue grainMono grainHold grainSeed maskUse maskBlur maskInvert opacityMode",
}
ORIG = {k: v.split() for k, v in ORIG.items()}

OPACITY = ["All Opaque", "Normal", "As Premult"]
WRAP = ["No", "Extend Edge Pixels", "Tile", "Reflect"]  # orig: No/Tile/Reflect
# label/default/range/options/type fixes (documented AE values; promo-visible
# defaults kept where the original default is a no-op, noted in research)
FIX = {
 "aurora": {"_category": "Sapphire Render"},
 "bleach-bypass": {"_category": "Sapphire Stylize",
   "saturation": {"max": 10.0}, "offsetDarks": {"min": -8.0, "max": 2.0},
   "grainDarks": {"label": "Grain Amp Darks"},
   "grainBrights": {"label": "Grain Amp Brights"},
   "grainAmp": {"max": 5.0},
   "maskLayer": {"label": "Mask"},
   "maskBlur": {"label": "Blur Mask", "default": 0.05, "min": 0.0, "max": 2.0},
   "opacityMode": {"options": OPACITY, "default": 1}},
 "blur": {"offsetDarks": {"min": -8.0, "max": 2.0},
   "maskLayer": {"label": "Matte"},
   "opacityMode": {"options": OPACITY, "default": 1}},
 "blur-directional": {"offsetDarks": {"min": -8.0, "max": 2.0},
   "maskLayer": {"label": "Matte"}, "edgeMode": {"options": WRAP},
   "opacityMode": {"options": OPACITY, "default": 1}},
 "cartoon": {"offsetDarks": {"min": -8.0, "max": 2.0}},
 "caustics": {"rayBlur": {"max": 0.2}, "blurBump": {"max": 1.0},
   "saturation": {"min": -2.0, "max": 8.0}},
 "chromatic-aberration": {"lensLayer": {"label": "Lens"},
   "color1": {"label": "Color1"}, "steps": {"max": 32},
   "wrapMode": {"label": "Wrap", "options": WRAP},
   "rotateWarpDir": {"label": "Rotate Warp Dir"}},
 "clouds": {"midColor1": {"default": "#B3B3B3"},
   "offsetDarks": {"min": -8.0, "max": 2.0}},
 "digital-damage": {"blocksAffectAlpha": {"max": 4.0}},
 "dissolve-blur": {"percent": {"label": "Dissolve Percent"},
   "transDir": {"options": ["Dissolve Off to Bg", "Dissolve On from Bg"]},
   "autoTrans": {"type": "enum", "options": ["No", "Yes"], "default": 0},
   "edgeMode": {"label": "Wrap", "options": WRAP}},
 "dissolve-distort": {"percent": {"label": "Dissolve Percent"},
   "transDir": {"options": ["Dissolve Off to Bg", "Dissolve On from Bg"]},
   "autoTrans": {"type": "enum", "options": ["No", "Yes"], "default": 0},
   "edgeMode": {"label": "Wrap", "options": WRAP},
   "rotateWarp": {"label": "Rotate Warp Dir"}},
 "dissolve-glow": {"percent": {"label": "Dissolve Percent"},
   "transDir": {"options": ["Dissolve Off to Bg", "Dissolve On from Bg"]},
   "autoTrans": {"type": "enum", "options": ["No", "Yes"], "default": 0},
   "edgeMode": {"label": "Wrap", "options": WRAP}},
 "dissolve-speckle": {"percent": {"label": "Dissolve Percent"},
   "transDir": {"options": ["Dissolve Off to Bg", "Dissolve On from Bg"]},
   "autoTrans": {"type": "enum", "options": ["No", "Yes"], "default": 0},
   "edgeMode": {"label": "Wrap", "options": WRAP}},
 "distort": {"lensLayer": {"label": "Lens"}, "matteLayer": {"label": "Matte"},
   "wrapX": {"label": "Wrap X", "options": WRAP},
   "wrapY": {"label": "Wrap Y", "options": WRAP},
   "filterOn": {"label": "Filter"}},
 "distort-rgb": {"lensLayer": {"label": "Lens"}, "matteLayer": {"label": "Matte"},
   "wrapX": {"label": "Wrap X", "options": WRAP},
   "wrapY": {"label": "Wrap Y", "options": WRAP},
   "filterOn": {"label": "Filter"}},
 "edge-rays": {"bgLayer": {"label": "Background"}, "matteLayer": {"label": "Matte"},
   "raysRes": {"options": ["Full", "1/2", "1/4"]},
   "edgeMode": {"label": "Wrap", "options": WRAP}},
 "emboss": {"bumpLayer": {"label": "Bumps"}, "maskLayer": {"label": "Matte"},
   "lightDir": {"default": [0.25, 0.32]},  # AE [-0.5 0.361] centred, y up
   "bumpsScale": {"default": 1.0},
   "bumpsSmooth": {"label": "Bumps Smooth", "default": 0.025, "min": 0.0, "max": 2.0},
   "maskBlur": {"label": "Blur Matte", "default": 0.0, "min": 0.0, "max": 2.0},
   "opacityMode": {"options": OPACITY, "default": 1}},
 "film-effect": {"blurInput": {"max": 2.0},
   "offsetDarks": {"min": -8.0, "max": 2.0},
   "glowWidthBlue": {"default": 1.0},
   "grainHold": {"options": ["Field", "Frame", "3:2 Pulldown at 0", "3:2 Pulldown at 1"]}},
}

def F(i, l, d, lo, hi): return {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
def B(i, l, d=False): return {"id": i, "type": "bool", "label": l, "default": d}
def E(i, l, opts, d=0): return {"id": i, "type": "enum", "label": l, "options": opts, "default": d}
def L(i, l): return {"id": i, "type": "layerImage", "label": l}

MASK = lambda: [L("maskLayer", "Mask"), E("maskUse", "Mask Use", ["Luma", "Alpha", "Red", "Green", "Blue"]),
                F("maskBlur", "Blur Mask", 0.05, 0.0, 2.0), B("maskInvert", "Invert Mask"),
                E("opacityMode", "Opacity", OPACITY, 1)]
MATTE = lambda: [L("matteLayer", "Matte"), F("blurMatte", "Blur Matte", 0.0, 0.0, 2.0),
                 B("invertMatte", "Invert Matte"),
                 E("matteUse", "Matte Use", ["Luma", "Alpha", "Red", "Green", "Blue"]),
                 E("opacityMode", "Opacity", OPACITY, 1)]
ADD = {
 "cartoon": MASK(),
 "chromatic-aberration": MATTE(),
 "digital-damage": [F("freezeBlinkFreq", "Freeze Blink Freq", 15.0, 0.1, 60.0),
   F("shiftBlinkFreq", "Shift Blink Freq", 10.0, 0.1, 60.0),
   F("brightsBlinkFreq", "Brights Blink Freq", 10.0, 0.1, 60.0),
   F("brightsAlways", "Brights Always", 0.23, 0.0, 1.0),
   F("pixelateBlinkFreq", "Pixelate Blink Freq", 10.0, 0.1, 60.0),
   F("pixelateAlways", "Pixelate Always", 0.15, 0.0, 1.0),
   F("blocksBlinkFreq", "Blocks Blink Freq", 10.0, 0.1, 60.0),
   F("blocksAlways", "Blocks Always", 0.15, 0.0, 1.0),
   F("invertBlinkFreq", "Invert Blink Freq", 10.0, 0.1, 60.0),
   F("invertAlways", "Invert Always", 0.21, 0.0, 1.0)] + MASK(),
 "dissolve-glow": [F("affectAlpha", "Affect Alpha", 1.0, 0.0, 4.0)],
 "distort": [E("opacityMode", "Opacity", OPACITY, 1)],
 "distort-rgb": [E("opacityMode", "Opacity", OPACITY, 1)],
 "film-effect": MASK(),
}

# GLSL wiring patches: (pass file, old, new); old must occur exactly once.
MASK_GLSL = """
    if (maskLayer_connected) {
        vec4 q_mk = textureLod(maskLayer, uv, 0.0);
        if (maskBlur > 0.001) {
            vec2 q_mo = fx_uv(vec2(maskBlur * 60.0));
            q_mk = (q_mk + textureLod(maskLayer, uv + vec2(q_mo.x, 0.0), 0.0)
                  + textureLod(maskLayer, uv - vec2(q_mo.x, 0.0), 0.0)
                  + textureLod(maskLayer, uv + vec2(0.0, q_mo.y), 0.0)
                  + textureLod(maskLayer, uv - vec2(0.0, q_mo.y), 0.0)) * 0.2;
        }
        int q_mu = int(floor(maskUse + 0.5));
        float q_mv = q_mu == 1 ? q_mk.a : q_mu == 2 ? q_mk.r
                   : q_mu == 3 ? q_mk.g : q_mu == 4 ? q_mk.b
                   : dot(q_mk.rgb, vec3(0.2126, 0.7152, 0.0722));
        if (maskInvert > 0.5) q_mv = 1.0 - q_mv;
        col = mix(orig.rgb, col, clamp(q_mv, 0.0, 1.0));
        alpha = mix(orig.a, alpha, clamp(q_mv, 0.0, 1.0));
    }
    if (opacityMode < 0.5) alpha = 1.0;
    else if (opacityMode > 1.5) col *= max(alpha, 0.001);
"""
OPACITY_OLD = """    if (q_m == 1) q_res.rgb = q_orig.rgb;
    if (q_m == 2) q_res.a = q_orig.a;"""
OPACITY_NEW = """    if (q_m == 0) q_res.a = 1.0;
    if (q_m == 2) q_res.rgb *= max(q_res.a, 0.001);"""
PATCH = {
 "bleach-bypass": [("pass2.frag",
   "    if (maskBlur > 0.5) {\n        vec2 q_o = fx_uv(vec2(maskBlur));",
   "    if (maskBlur > 0.001) {\n        vec2 q_o = fx_uv(vec2(maskBlur * 60.0));"),
   ("pass2.frag", OPACITY_OLD, OPACITY_NEW)],
 "blur": [("pass3.frag", OPACITY_OLD, OPACITY_NEW)],
 "blur-directional": [("pass3.frag", OPACITY_OLD, OPACITY_NEW)],
 "cartoon": [("pass2.frag",
   "    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);",
   MASK_GLSL + "    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);")],
 "chromatic-aberration": [("pass2.frag",
   "    int nSteps = clamp(int(floor(steps + 0.5)), 3, 24);",
   "    int nSteps = clamp(int(floor(steps + 0.5)), 3, 32);"),
   ("pass2.frag", "    for (int i = 0; i < 24; ++i) {",
    "    for (int i = 0; i < 32; ++i) {"),
   ("pass2.frag", "    vec2 off = warpOffset(uv);",
    """    vec2 off = warpOffset(uv);
    if (matteLayer_connected) {
        vec4 q_mk = textureLod(matteLayer, uv, 0.0);
        if (blurMatte > 0.001) {
            vec2 q_mo = fx_uv(vec2(blurMatte * 60.0));
            q_mk = (q_mk + textureLod(matteLayer, uv + vec2(q_mo.x, 0.0), 0.0)
                  + textureLod(matteLayer, uv - vec2(q_mo.x, 0.0), 0.0)
                  + textureLod(matteLayer, uv + vec2(0.0, q_mo.y), 0.0)
                  + textureLod(matteLayer, uv - vec2(0.0, q_mo.y), 0.0)) * 0.2;
        }
        int q_mu = int(floor(matteUse + 0.5));
        float q_mv = q_mu == 1 ? q_mk.a : q_mu == 2 ? q_mk.r
                   : q_mu == 3 ? q_mk.g : q_mu == 4 ? q_mk.b
                   : dot(q_mk.rgb, vec3(0.2126, 0.7152, 0.0722));
        if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
        off *= clamp(q_mv, 0.0, 1.0);
    }"""),
   ("pass2.frag",
    "    return sx_finish(vec4(max(col, vec3(0.0)), orig.a), orig, uv);",
    """    float q_alpha = orig.a;
    if (opacityMode < 0.5) q_alpha = 1.0;
    else if (opacityMode > 1.5) col *= max(q_alpha, 0.001);
    return sx_finish(vec4(max(col, vec3(0.0)), q_alpha), orig, uv);""")],
 "digital-damage": [("pass1.frag",
   """float gate(float always, float salt, float frame) {
    // Blink gate: damage family active on a hash-chosen subset of frames.
    float slot = floor(frame * max(blinkFreq, 0.1) / 12.0);""",
   """float gate2(float always, float blink, float salt, float frame) {
    // Blink gate: damage family active on a hash-chosen subset of frames.
    float slot = floor(frame * max(blink, 0.1) * max(blinkFreq, 0.1) / 120.0);"""),
   ("pass1.frag", "    return step(h, clamp(always * timeIntensity, 0.0, 1.0));\n}",
    "    return step(h, clamp(always * timeIntensity, 0.0, 1.0));\n}\n"
    "float gate(float always, float salt, float frame) {\n"
    "    return gate2(always, blinkFreq, salt, frame);\n}"),
   ("pass1.frag", "* gate(shiftAlways, 2.0, frame);",
    "* gate2(shiftAlways, shiftBlinkFreq, 2.0, frame);"),
   ("pass1.frag", "* gate(0.6, 4.0, frame);",
    "* gate2(pixelateAlways + 0.45, pixelateBlinkFreq, 4.0, frame);"),
   ("pass1.frag", "* gate(freezeAlways + 0.35, 1.0, frame);",
    "* gate2(freezeAlways + 0.35, freezeBlinkFreq, 1.0, frame);"),
   ("pass1.frag", "* gate(0.65, 5.0, frame);",
    "* gate2(blocksAlways + 0.5, blocksBlinkFreq, 5.0, frame);"),
   ("pass1.frag", "* gate(0.6, 3.0, frame);",
    "* gate2(brightsAlways + 0.37, brightsBlinkFreq, 3.0, frame);"),
   ("pass1.frag", "* gate(0.55, 6.0, frame);",
    "* gate2(invertAlways + 0.34, invertBlinkFreq, 6.0, frame);"),
   ("pass1.frag",
    "    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);",
    MASK_GLSL + "    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);")],
 "dissolve-glow": [("pass3.frag",
   "    q_res.a = max(q_res.a, clamp(sx_lum(q_glow) * 0.6, 0.0, 1.0));",
   "    q_res.a = max(q_res.a, clamp(sx_lum(q_glow) * 0.6 * affectAlpha, 0.0, 1.0));")],
 "distort": [("pass1.frag",
   "    float q_m = (maskLens > 0.5) ? 1.0 : d5_matte(uv);",
   "    float q_m = d5_matte(uv) * ((maskLens > 0.5) ? d5_matte(uv) : 1.0);"),
   ("pass1.frag", "    return d5_done(d5_sample(q_wuv), uv, length(q_disp) * 5.0);",
    """    vec4 q_out = d5_done(d5_sample(q_wuv), uv, length(q_disp) * 5.0);
    if (opacityMode < 0.5) q_out.a = max(q_out.a, 0.001);
    return q_out;""")],
 "distort-rgb": [("pass1.frag", "    return d5_done(q_res, uv, length(q_base) * 5.0);",
    """    vec4 q_out = d5_done(q_res, uv, length(q_base) * 5.0);
    if (opacityMode < 0.5) q_out.a = max(q_out.a, 0.001);
    return q_out;""")],
 "emboss": [("pass1.frag",
   "    if (maskBlur > 0.5) {\n        vec2 q_o = fx_uv(vec2(maskBlur));",
   "    if (maskBlur > 0.001) {\n        vec2 q_o = fx_uv(vec2(maskBlur * 60.0));"),
   ("pass1.frag", OPACITY_OLD, OPACITY_NEW)],
 "film-effect": [("pass2.frag",
   "    return sx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv);",
   MASK_GLSL.replace("col = mix(orig.rgb, col,", "c = mix(orig.rgb, c,")
            .replace("alpha = mix(orig.a, alpha,", "alpha = mix(orig.a, alpha,")
            .replace("col *= max(alpha, 0.001);", "c *= max(alpha, 0.001);")
   + "    return sx_finish(vec4(max(c, vec3(0.0)), alpha), orig, uv);")],
}
# film-effect MASK_GLSL needs an alpha variable; declare it in the patch
PATCH["film-effect"][0] = ("pass2.frag", PATCH["film-effect"][0][1],
    "    float alpha = orig.a;\n" + PATCH["film-effect"][0][2])
# emboss bumpsSmooth is now relative: scale to px in the step computation
PATCH["emboss"].append(("pass1.frag", "max(floor(bumpsSmooth + edgeWidth + 0.5), 1.0)",
                        "max(floor(bumpsSmooth * 60.0 + edgeWidth + 0.5), 1.0)"))

AE_LABEL = {  # where the AUREA label differs from the documented AE label
 "blurRelX": "Blur Rel", "blurRelY": "Blur Rel", "percent": "Dissolve Percent",
 "dirAngle": "Angle", "shift": "Shift", "blurMode": "Mode",
 "filterType": "Filter", "sharpenAmt": "Sharpen", "smoothAmt": "Smooth",
 "freezeOn": "Freeze", "shiftOn": "Shift", "brightsOn": "Brights Noise",
 "pixelateOn": "Pixelate", "blockNoiseOn": "Block Noise",
 "invertOn": "Invert", "flowOn": "Flow", "grainAmpR": "Grain Amp Red",
 "grainAmpG": "Grain Amp Green", "grainAmpB": "Grain Amp Blue",
 "grainBlurR": "Grain Blur Red", "grainBlurG": "Grain Blur Green",
 "grainBlurB": "Grain Blur Blue", "maskLayer": None, "matteLayer": None,
 "lensLayer": "Lens", "bumpLayer": None, "bgLayer": "Background",
 "widthR": "Width Red", "widthG": "Width Green", "widthB": "Width Blue",
 "relFromBright": "Rel From Brightness", "relToBright": "Rel To Brightness",
 "fromOffThr": "From Offset Threshold", "toOffThr": "To Offset Threshold",
 "glowBright": "Glow Brightness", "glowThr": "Glow Threshold",
 "raysBright": "Rays Brightness", "darkRays": "Enable Dark Rays",
 "fromAlpha": "Rays From Alpha", "underSource": "Rays Under Source",
 "edgeThick": "Edge Thickness", "edgeBright": "Edge Brightness",
 "atmoAmp": "Atmosphere Amp", "atmoFreq": "Atmosphere Freq",
 "atmoDetail": "Atmosphere Detail", "atmoSeed": "Atmosphere Seed",
 "atmoSpeed": "Atmosphere Speed", "lightBright": "Light Brightness",
 "swirlMag": "Swirl Magnitude", "magRelY": "Magnitude Rel Y",
 "freqRelY": "Frequency Rel Y", "softRelY": "Softness Rel Y",
 "cp1On": "Point 1 Enable", "cp2On": "Point 2 Enable",
 "cp3On": "Point 3 Enable", "cp4On": "Point 4 Enable",
 "startPt": "Start", "endPt": "End", "cp1": "Control Point 1",
 "cp2": "Control Point 2", "cp3": "Control Point 3", "cp4": "Control Point 4",
 "mixSrc": "Mix With Source", "edgeMode": None, "wrapMode": "Wrap",
 "wrapX": "Wrap", "wrapY": "Wrap", "rotWarp": "Rotate Warp Dir",
 "rotateWarp": "Rotate Warp Dir", "relFrom": "Rel Amp From",
 "relTo": "Rel Amp To", "blurRelFrom": "Blur Rel From",
 "blurRelTo": "Blur Rel To", "midEn1": "Mid Color1 Enable",
 "midEn2": "Mid Color2 Enable", "midEn3": "Mid Color3 Enable",
 "freqRelX": "Frequency Rel X", "inOpacity": "Input Opacity",
 "outOpacity": "Output Opacity", "bgCombine": "Bg Combine",
 "bgBright": "Bg Brightness", "grainAmpDarks": "Grain Amp Darks",
 "grainAmpBrights": "Grain Amp Brights",
}
WIDTH_IDS = set("""blurAmt blurLens glowWidth edgeWidth smoothAmt maskBlur
blurMatte softness strokeSize raysLength blurRays edgeThick bumpsSmooth
blurInput grainBlur edgeSoft smoothness rayBlur blurBump softFocus
shimmerAmp""".split())
POINT_IDS = set("startPt endPt cp1 cp2 cp3 cp4 lightPos center lightDir".split())
RATIO_POINT = set("amountRel blurRel".split())
SHIFT_POINT = set("shift shiftStart shiftSpeed shimmerShift shimmerSpeed".split())

def unit_scale(pid, p):
    """(unit, scale, offset): aurea_value = ae_value * scale + offset.
    Sapphire spatial widths are relative (docs 0.4 = fraction of frame
    width); the AE slider shows them x1000 (e.g. Blur Lens 403)."""
    if pid in WIDTH_IDS:
        return "relative width (AE slider x1000)", 0.001, None
    if pid == "percent":
        return "% (AE 0-100)", 1, None
    if p["type"] == "angle":
        return "deg", 1, None
    if pid in POINT_IDS:
        return "centred XY (0,0 = frame centre, y up)", [0.5, -0.5], [0.5, 0.5]
    if pid in RATIO_POINT:
        return "XY ratio", 1, None
    if pid in SHIFT_POINT:
        return "centred XY offset (y up)", [1, -1], [0, 0]
    if "BlinkFreq" in pid or pid in ("frequency", "freqRelY", "pixelateFreq",
                                     "brightsBandFreq", "flowBlockFreq",
                                     "invertPatternFreq", "shimmerFreq"):
        return "cycles/frame-width or Hz (blink)", 1, None
    if pid in ("negExposure", "printExposure"):
        return "stops", 1, None
    if p["type"] == "color":
        return "rgb 0-1", 1, None
    return None, 1, None

def apply(slug):
    d = ROOT / "claude-src" / "sx_all" / slug
    m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m, False
    fixes = FIX.get(slug, {})
    if "_category" in fixes:
        m["category"] = fixes["_category"]
    by_id = {p["id"]: p for p in m["params"]}
    for p in ADD.get(slug, []):
        if p["id"] not in by_id:
            m["params"].append(p); by_id[p["id"]] = p
            for preset in m["presets"]:
                if p["type"] != "layerImage":
                    preset["set"].setdefault(p["id"], p["default"])
    for pid, edit in fixes.items():
        if pid.startswith("_"):
            continue
        p = by_id[pid]
        old_default = p.get("default")
        p.update(edit)
        if "default" in edit:  # Default preset tracks the new default
            for preset in m["presets"]:
                if preset["id"] == "default":
                    preset["set"][pid] = edit["default"]
                elif preset["set"].get(pid) == old_default and pid == "opacityMode":
                    preset["set"][pid] = edit["default"]
    # preset value hygiene after type/range changes
    for preset in m["presets"]:
        s = preset["set"]
        if isinstance(s.get("autoTrans"), bool):
            s["autoTrans"] = 1 if s["autoTrans"] else 0
        if slug == "emboss" and isinstance(s.get("bumpsSmooth"), (int, float)) \
                and s["bumpsSmooth"] > 2.0:
            s["bumpsSmooth"] = round(s["bumpsSmooth"] / 60.0, 4)
        for p in m["params"]:
            v = s.get(p["id"])
            if isinstance(v, (int, float)) and not isinstance(v, bool) \
                    and p["type"] in ("float", "int"):
                s[p["id"]] = min(max(v, p["min"]), p["max"])
            if p["type"] == "enum" and isinstance(v, (int, float)):
                s[p["id"]] = int(min(max(v, 0), len(p["options"]) - 1))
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
    # claude_sx_v3_common.transform assumes "vec4 aurea_main(vec2 uv)";
    # caustics/clouds name the arg q_uv. Normalize (bug reported, common
    # not edited here).
    final = d / m["passes"][-1]["shader"]
    text = final.read_text(encoding="utf-8")
    if "vec4 aurea_main(vec2 q_uv) {" in text:
        final.write_text(text.replace("vec4 aurea_main(vec2 q_uv) {",
                                      "vec4 aurea_main(vec2 uv) { vec2 q_uv = uv;", 1),
                         encoding="utf-8")
    name, n = transform(d)
    print(f"{slug}: {name} {n} params")
    return json.loads((d / "plugin.json").read_text(encoding="utf-8")), True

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
                label = AE_LABEL.get(pid, p["label"])
                if label is None:
                    label = p["label"]
                unit, scale, offset = unit_scale(pid, p)
                entry = {"id": pid, "aeMatchName": f"{ae}-{seq:04d}",
                         "aeLabel": label, "unit": unit, "scale": scale,
                         "extension": False}
                if offset is not None:
                    entry["offset"] = offset
                if p["type"] == "enum":
                    entry["options"] = p["options"]
            else:
                entry = {"id": pid, "aeMatchName": None, "aeLabel": None,
                         "unit": None, "scale": 1, "extension": True}
            params.append(entry)
        out.append({"pluginId": m["id"], "slug": slug, "aeMatchName": ae,
                    "aeName": ae,
                    "matchNameConfidence": "effect matchName = documented "
                    "S_<Name> (Boris FX AE docs); param matchNames "
                    "unverifiable from public docs, sequential "
                    "<aeMatchName>-<NNNN> over original params in AE order, "
                    "confidence low; needs sample AEP verification. Mocha "
                    "tracking group, Load/Save Preset and Show-widget "
                    "checkboxes omitted (no AUREA equivalent), so sequence "
                    "offsets will differ from a real AEP.",
                    "scaleNote": "aurea_value = ae_value * scale + offset "
                    "(offset only where present)",
                    "params": params})
    p = ROOT / "docs" / "aep" / "sapphire_part1.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", p)

if __name__ == "__main__":
    manifests = {}
    for slug in SLUGS:
        manifests[slug], _ = apply(slug)
    mapping(manifests)
