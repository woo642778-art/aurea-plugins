#!/usr/bin/env python3
"""V3 pass, Sapphire group 4 (18 effects: sx_all wipe-pixelate, wipe-stripes,
z-blur, zap + sx_missing autopaint..grunge).

Research: Boris FX Sapphire AE documentation (borisfx.com/documentation/
sapphire/ae/<effect>/, genarts.org mirror for bokehlights/dropshadow) for
full original control sets, order, defaults, ranges, enum options and
inputs; see docs/research/sx_v3_part4.md. Each plugin is audited against
the docs: original controls first in documented order (missing ones added
and wired in a wrapper around the existing core, own maths), invented
controls kept after as extensions, Sapphire-common Crop Input added, then
the shared V3 extension via claude_sx_v3_common.transform(). Writes the
AEP mapping docs/aep/sapphire_part4.json. Idempotent.

Not representable / approximated (documented in the research notes):
Load/Save Preset buttons, Mocha tracking (V3 matte section approximates),
Show-* host widgets, Zap Follow Path/Mocha points, FilmBurn scanned
elements and Grunge stamp textures (procedural approximations), Glare /
Flashbulbs style libraries (own style families), performance caps on
Bolts/Lights. Promo-visible defaults that differ from original no-op
defaults (wipe Wipe Percent 50, ZBlur Focal Depth, Flashbulbs
Brightness/Flash Size units) are kept and documented.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_v3_common import transform  # noqa: E402

TARGETS = ([("sx_all", s) for s in
             "wipe-pixelate wipe-stripes z-blur zap".split()] +
           [("sx_missing", s) for s in
            "autopaint beauty blur-motion bokeh-lights crosshatch "
            "drop-shadow edge-aware-blur edge-detect etching film-burn "
            "flashbulbs flicker glare grunge".split()])

# v3-common params that correspond to documented Sapphire-common controls.
V3_ORIGINAL = {"v3Matte": "Matte", "v3Background": "Background",
               "v3MochaOpacity": "Mocha Opacity",
               "v3CombineMasks": "Combine Masks",
               "v3MatteUse": "Matte Use", "v3MatteInvert": "Invert Matte",
               "v3MatteFeather": "Blur Matte"}
CROP_IDS = ["cropTop", "cropBottom", "cropLeft", "cropRight"]


def F(i, l, d, lo, hi):
    return {"id": i, "type": "float", "label": l, "default": d,
            "min": lo, "max": hi}


def I(i, l, d, lo, hi):
    return {"id": i, "type": "int", "label": l, "default": d,
            "min": lo, "max": hi}


def B(i, l, d=False):
    return {"id": i, "type": "bool", "label": l, "default": d}


def E(i, l, opts, d=0):
    return {"id": i, "type": "enum", "label": l, "options": opts,
            "default": d}


def C(i, l, d):
    return {"id": i, "type": "color", "label": l, "default": d}


def PT(i, l, d):
    return {"id": i, "type": "point", "label": l, "default": d}


def AN(i, l, d=0):
    return {"id": i, "type": "angle", "label": l, "default": d,
            "min": -360, "max": 360}


def L(i, l):
    return {"id": i, "type": "layerImage", "label": l}


def OPACITY():
    return E("opacityMode", "Opacity",
             ["All Opaque", "Normal", "As Premult"], 1)


def CROP():
    return [F("cropTop", "Crop Top", 0.0, 0.0, 0.49),
            F("cropBottom", "Crop Bottom", 0.0, 0.0, 0.49),
            F("cropLeft", "Crop Left", 0.0, 0.0, 0.49),
            F("cropRight", "Crop Right", 0.0, 0.0, 0.49)]


COMMON_GLSL = r"""
// ---- Sapphire V3 group4 wrapper helpers (own maths) ----
float sx4_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
// Sapphire screen coords (origin centre, y up, height = 1) -> pass uv.
vec2 sx4_sap(vec2 q_p) {
    return vec2(0.5 + q_p.x / sx4_aspect(), 0.5 - q_p.y);
}
vec2 sx4_sap_off(vec2 q_p) { return vec2(q_p.x / sx4_aspect(), -q_p.y); }
vec3 sx4_sat(vec3 q_c, float q_s) {
    float q_l = fx_luma(q_c);
    return max(q_l + (q_c - q_l) * q_s, vec3(0.0));
}
vec3 sx4_hue(vec3 q_c, float q_rev) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rev);
    return fx_hsv2rgb(q_h);
}
// Sapphire Opacity popup approximation on premultiplied colour.
vec4 sx4_opacity(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) q_c.a = 1.0;
    else if (q_m == 2)
        q_c.rgb = min(q_c.rgb * (0.5 + 0.5 / max(q_c.a, 0.05)), vec3(4.0));
    return q_c;
}
float sx4_hash(float q_n) { return fx_hash(vec2(q_n, q_n * 1.37 + 11.1)); }
// Sapphire-common Crop Input: outside the crop rect show the source.
vec4 sx4_crop(vec4 q_c, vec2 q_uv) {
    float q_in = step(cropLeft, q_uv.x) * step(q_uv.x, 1.0 - cropRight)
               * step(cropTop, q_uv.y) * step(q_uv.y, 1.0 - cropBottom);
    return q_in > 0.5 ? q_c : fx_src(q_uv);
}
"""


def load(d):
    return json.loads((d / "plugin.json").read_text(encoding="utf-8"))


def save(d, m):
    (d / "plugin.json").write_text(json.dumps(m, indent=1),
                                   encoding="utf-8")


def param(m, pid):
    return next(p for p in m["params"] if p["id"] == pid)


def set_default(m, pid, value):
    param(m, pid)["default"] = value
    for preset in m["presets"]:
        if preset["id"] == "default" and pid in preset["set"]:
            preset["set"][pid] = value


def remap_presets(m, pid, mapping):
    for preset in m["presets"]:
        if pid in preset["set"]:
            preset["set"][pid] = mapping.get(preset["set"][pid],
                                             preset["set"][pid])


def finish(m, new_params, order, original_ids):
    """Add new params, reorder to `order`, repair presets. Returns the
    set of original (documented) param ids for the AEP mapping."""
    by_id = {p["id"]: p for p in m["params"]}
    for p in new_params:
        assert p["id"] not in by_id, p["id"]
        by_id[p["id"]] = p
    assert set(order) == set(by_id), (
        set(order) ^ set(by_id))
    assert len(order) == len(set(order))
    m["params"] = [by_id[i] for i in order]
    defaults = {p["id"]: p["default"] for p in new_params
                if p["type"] not in ("layerImage", "curve", "gradient")}
    for preset in m["presets"]:
        for k, v in defaults.items():
            preset["set"].setdefault(k, v)
        # clamp numeric preset values into (possibly corrected) ranges
        for p in m["params"]:
            if p["id"] not in preset["set"]:
                continue
            v = preset["set"][p["id"]]
            if p["type"] == "enum" and isinstance(v, (int, float)):
                preset["set"][p["id"]] = int(
                    min(max(v, 0), len(p["options"]) - 1))
            elif p["type"] in ("float", "int", "angle") and \
                    isinstance(v, (int, float)):
                preset["set"][p["id"]] = min(max(v, p["min"]), p["max"])
    return set(original_ids.split()) | set(CROP_IDS)


def wrap(d, m, glsl, patches=()):
    """Rename core main, append wrapper GLSL defining sx4_wrap + main."""
    frag = d / m["passes"][-1]["shader"]
    g = frag.read_text(encoding="utf-8")
    assert "sx4_wrap" not in g
    for old, new in patches:
        assert old in g, old[:60]
        g = g.replace(old, new, 1)
    g, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                   r"vec4 sx4_core(vec2 \1)", g, count=1)
    assert n == 1
    g += COMMON_GLSL + glsl + \
        "\nvec4 aurea_main(vec2 uv) {\n" \
        "    return sx4_crop(sx4_wrap(sx4_core(uv), uv), uv);\n}\n"
    frag.write_text(g, encoding="utf-8")


FIN = ("detailAmount detailRadius detailSmooth detailEdge detailSat "
       "detailHue detailGamma detailBlack detailWhite detailAlpha "
       "finBright finContrast finSat finHue finGamma finGlow "
       "finGlowWidth finGrain finGrainSize finVig finVigSoft finTemp "
       "mixSource blendMode opacity").split()
FIN4 = ("finBrightness finContrast finSaturation finHue finGamma finTemp "
        "finTint finFade finGrain finGrainSize finVignette finVigSoft "
        "finBlend finOpacity").split()


# ---------------------------------------------------------------- wipes
def fix_wipe_pixelate(d, m):
    # Original: Transition Dir / Auto Trans / Wipe Percent / Edge Width /
    # Angle / Pixel Frequency / Pixel Rel Width / Chunky / Seed.
    # Border/glow/noise block is borrowed from S_WipeStripes = extension;
    # Matte input does not exist in the original.
    param(m, "transDir")["options"] = ["Wipe Off to Bg", "Wipe On from Bg"]
    order = ("percent bgLayer transDir autoTrans edgeWidth angle pixFreq "
             "pixRelW chunky seed "
             "autoStart autoDur matteLayer sortMode pixGrow pixMax borderW "
             "borderColor borderOpacity borderSoft borderShift borderGlow "
             "glowWidth widthR widthG widthB glowColor noiseAmp noiseFreq "
             "noiseSpeed slowIn slowOut bgScale bgOffset bgRotate "
             "bgBrightness bgSaturation fgBrightness fgSaturation synthHue "
             "synthZoom synthFlip synthInvert matteAmount matteInvert "
             "opacityMode quality edgeMode viewMode").split() + \
        CROP_IDS + FIN4
    original = ("percent bgLayer transDir autoTrans edgeWidth angle "
                "pixFreq pixRelW chunky seed opacityMode")
    orig = finish(m, CROP(), order, original)
    wrap(d, m, "vec4 sx4_wrap(vec4 q_c, vec2 q_uv) { return q_c; }\n")
    return orig


def fix_wipe_stripes(d, m):
    # Original order ends ... Grad Angle, Border*, Glow*, Noise*, Opacity.
    # Invented stripe duty/mode moved after the original block.
    param(m, "transDir")["options"] = ["Wipe Off to Bg", "Wipe On from Bg"]
    order = ("percent bgLayer transDir autoTrans edgeSoft angle frequency "
             "shiftStripes gradAdd gradAngle borderW borderColor "
             "borderOpacity borderSoft borderShift borderGlow glowWidth "
             "widthR widthG widthB glowColor noiseAmp noiseFreq noiseSpeed "
             "opacityMode "
             "autoStart autoDur matteLayer stripeDuty stripeMode altAmt "
             "slowIn slowOut bgScale bgOffset bgRotate bgBrightness "
             "bgSaturation fgBrightness fgSaturation synthHue synthZoom "
             "synthFlip synthInvert matteAmount matteInvert quality "
             "edgeMode viewMode").split() + CROP_IDS + FIN4
    original = ("percent bgLayer transDir autoTrans edgeSoft angle "
                "frequency shiftStripes gradAdd gradAngle borderW "
                "borderColor borderOpacity borderSoft borderShift "
                "borderGlow glowWidth widthR widthG widthB glowColor "
                "noiseAmp noiseFreq noiseSpeed opacityMode")
    orig = finish(m, CROP(), order, original)
    wrap(d, m, "vec4 sx4_wrap(vec4 q_c, vec2 q_uv) { return q_c; }\n")
    return orig


def fix_z_blur(d, m):
    # Layer Mode documented Comp/Interp (default Interp): core hard-
    # quantizes depth when layerMode==1, so relabel + flip the test;
    # presets old 0=Interp -> 1, old 1=Sharp -> 0 (Comp).
    # Opacity documented All Opaque/Normal/As Premult (default Normal):
    # neutralize core p3_opacity, implement in wrapper; presets 0 -> 1.
    # Focal Depth promo default 0.4 kept (documented 0; no-op look).
    lm = param(m, "layerMode")
    lm["options"] = ["Comp", "Interp"]
    lm["default"] = 1
    remap_presets(m, "layerMode", {0: 1, 1: 0})
    om = param(m, "opacityMode")
    om["options"] = ["All Opaque", "Normal", "As Premult"]
    om["default"] = 1
    remap_presets(m, "opacityMode", {0: 1, 1: 1, 2: 1})
    order = ("zLayer focalDepth dof blurWidth blurRelX blurRelY zType "
             "showMode layers layerMode widthNear widthFar fogNear fogFar "
             "fogColor zUse softBorders opacityMode "
             "pseudoMode pseudoContrast pseudoInvert depthGamma "
             "depthOffset depthScale nearClip farClip irisPoints "
             "roundness irisRotate bokeh brightness mixSrc edgeMode "
             "quality hiBoost hiThreshold gammaBlur preSat preContrast "
             "maskLayer maskUse maskBlur maskInvert maskOpacity").split() \
        + CROP_IDS + FIN4
    original = ("zLayer focalDepth dof blurWidth blurRelX blurRelY zType "
                "showMode layers layerMode widthNear widthFar fogNear "
                "fogFar fogColor zUse softBorders opacityMode")
    orig = finish(m, CROP(), order, original)
    wrap(d, m, """
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    return sx4_opacity(q_c, opacityMode);
}
""", patches=[
        ("if (int(floor(layerMode + 0.5)) == 1) {",
         "if (int(floor(layerMode + 0.5)) == 0) {"),
        ("    if (q_m == 1) q_res.rgb = q_orig.rgb;\n"
         "    if (q_m == 2) q_res.a = q_orig.a;",
         "    q_res.rgb += q_orig.rgb * 0.0 + float(q_m) * 0.0;"),
    ])
    return orig


def fix_zap(d, m):
    # Mode documented 2D/3D/Follow Path; missing Path To Follow, Jitter
    # Frames, Atmosphere Detail/Seed added and wired in the wrapper
    # (travelling path glow + atmosphere detail noise). Mocha point
    # controls / Show widgets omitted. Bolts capped at 8 (doc 1..500).
    m["category"] = "Sapphire Render"
    param(m, "mode")["options"] = ["2D", "3D", "Follow Path"]
    for pid, lo, hi in (("cameraZoom", -5.0, 1.0),
                        ("startOffset", 0.0, 1.0),
                        ("boltLength", 0.0, 1.0)):
        p = param(m, pid)
        p["min"], p["max"] = lo, hi
    new = [F("pathToFollow", "Path To Follow", 0.0, 0.0, 10.0),
           I("jitterFrames", "Jitter Frames", 0, 0, 24),
           F("atmoDetail", "Atmosphere Detail", 0.7, 0.0, 1.0),
           F("atmoSeed", "Atmosphere Seed", 0.123, 0.0, 100.0)] + CROP()
    order = ("mode pathToFollow bolts startPoint cp1Enable cp1 cp2Enable "
             "cp2 cp3Enable cp3 cp4Enable cp4 endPoint varyEndpoint "
             "boltWidth varyWidth endPointiness wiggleStart wiggleSpeed "
             "jitterFrames randSeed wrinkleAmp curveAmp branchiness "
             "branchAngle branchLength glowBright glowColor glowWidth "
             "glowWidthRed glowWidthGrn glowWidthBlue affectAlpha "
             "zapBright zapColor startOffset boltLength bgBright combine "
             "atmoAmp atmoFreq atmoDetail atmoSeed atmoSpeed opacityMode "
             "showMode swivelZap tiltZap cameraZoom glowFade matteLayer "
             "blurMatte invertMatte matteUse").split() + CROP_IDS + FIN4
    original = ("mode pathToFollow bolts startPoint cp1Enable cp1 "
                "cp2Enable cp2 cp3Enable cp3 cp4Enable cp4 endPoint "
                "varyEndpoint boltWidth varyWidth endPointiness "
                "wiggleStart wiggleSpeed jitterFrames randSeed wrinkleAmp "
                "curveAmp branchiness branchAngle branchLength glowBright "
                "glowColor glowWidth glowWidthRed glowWidthGrn "
                "glowWidthBlue affectAlpha zapBright zapColor startOffset "
                "boltLength bgBright combine atmoAmp atmoFreq atmoDetail "
                "atmoSeed atmoSpeed opacityMode showMode swivelZap "
                "tiltZap cameraZoom glowFade matteLayer blurMatte "
                "invertMatte matteUse")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    float q_t = aurea.time.x;
    if (jitterFrames > 0.5)
        q_t = floor(aurea.time.y / jitterFrames) / 24.0;
    // Atmosphere detail: fine noise layer over the core atmosphere.
    if (atmoAmp > 0.001 && atmoDetail > 0.001) {
        vec2 q_p = vec2(q_uv.x * sx4_aspect(), q_uv.y);
        float q_n = fx_fbm(q_p * atmoFreq * (2.0 + atmoDetail * 6.0)
                           + atmoSeed * 37.0
                           + vec2(q_t * atmoSpeed * 0.3, 0.0), 4);
        q_c.rgb += glowColor.rgb * atmoAmp * atmoDetail
                 * max(q_n - 0.55, 0.0) * 0.6;
    }
    // Follow Path: a bright head travelling Start -> CP3 -> End; Path To
    // Follow offsets which spline segment/phase it tracks.
    if (mode > 1.5) {
        float q_ph = fract(q_t * 0.25 + pathToFollow * 0.173);
        vec2 q_a = startPoint;
        vec2 q_b = cp3Enable > 0.5 ? cp3 : mix(startPoint, endPoint, 0.5);
        vec2 q_head = q_ph < 0.5 ? mix(q_a, q_b, q_ph * 2.0)
                                  : mix(q_b, endPoint, q_ph * 2.0 - 1.0);
        vec2 q_d = (q_uv - q_head) * vec2(sx4_aspect(), 1.0);
        float q_g = exp(-dot(q_d, q_d)
                        / max(glowWidth * glowWidth * 0.25, 1e-5));
        q_c.rgb += (zapColor.rgb + glowColor.rgb) * q_g * zapBright;
        q_c.a = clamp(q_c.a + q_g * affectAlpha, 0.0, 1.0);
    }
    return q_c;
}
""")
    return orig


# ------------------------------------------------------------- sx_missing
def fix_autopaint(d, m):
    # Style documented Van Gogh/Hairy Paint/Pointalize; invented styles
    # kept after. Preset remap old Impressionist1->3 Watercolor2->4
    # Oil3->5 Pointillist4->2 Sketchy5->6. Smooth Colors default 0.
    param(m, "style")["options"] = ["Van Gogh", "Hairy Paint", "Pointalize",
                                    "Impressionist", "Watercolor", "Oil",
                                    "Sketchy"]
    remap_presets(m, "style", {1: 3, 2: 4, 3: 5, 4: 2, 5: 6})
    set_default(m, "smoothColors", 0.0)
    param(m, "frequency")["min"] = 0.1
    sl = param(m, "strokeLength")
    sl["min"], sl["max"] = -10.0, 10.0
    order = ("style frequency strokeLength strokeAlign smoothColors seed "
             "jitterFrames sharpen sharpenWidth opacityMode mixSource "
             "maskLayer maskUse blurMask invertMask "
             "strokeWidth colorBoost edgeDarken canvasAmt canvasScale "
             "swirl paintOpacity dryBrush hueVar lightDir keepEdges "
             "mixAmt").split() + CROP_IDS + \
        [i for i in FIN if i != "mixSource"]
    original = ("style frequency strokeLength strokeAlign smoothColors "
                "seed jitterFrames sharpen sharpenWidth opacityMode "
                "mixSource maskLayer maskUse blurMask invertMask")
    orig = finish(m, [OPACITY()] + CROP(), order, original)
    wrap(d, m, """
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    return sx4_opacity(q_c, opacityMode);
}
""")
    return orig


def fix_beauty(d, m):
    # Almost the whole documented control set was missing; added in
    # documented order and wired in the wrapper (skin detection matte,
    # face-region suppression, pore/shine/shadow treatment, soft focus,
    # glow, colour). Invented controls kept after as extensions.
    param(m, "maskLayer")["label"] = "Matte"
    param(m, "maskUse")["label"] = "Matte Use"
    param(m, "blurMask")["label"] = "Blur Matte"
    param(m, "invertMask")["label"] = "Invert Matte"
    set_default(m, "blurMask", 0.0)
    new = [B("skinDetect", "Enable Skin Detection", True),
           C("skinColor", "Skin Color", "#BF7F58"),
           F("lumaRange", "Luma Range", 0.4, 0.0, 2.0),
           F("chromaRange", "Chroma Range", 0.2, 0.0, 2.0),
           F("relOrange", "Rel Orange", 1.0, 0.0, 1.0),
           F("relPurple", "Rel Purple", 0.3, 0.0, 1.0),
           F("rangeSoftness", "Range Softness", 0.75, 0.0, 1.0),
           F("clipWhite", "Clip White", 1.0, 0.0, 1.0),
           F("clipBlack", "Clip Black", 0.0, 0.0, 1.0),
           F("postBlur", "Post Blur", 0.0, 0.0, 2.0),
           E("showFinal", "Show Final",
             ["Final", "Skin Detect Matte", "With Garbage Matte",
              "Skin", "Skin with Garbage Matte"], 0),
           B("suppressBG", "Suppress BG", False),
           PT("faceCenter", "Face Center", [0.0, 0.0]),
           F("faceSoftness", "Face Softness", 0.1, 0.0, 2.0),
           F("faceRadius", "Face Radius", 0.4, 0.0, 2.0),
           F("faceRelHeight", "Face Rel Height", 1.33, 0.05, 4.0),
           AN("faceRotate", "Face Rotate", 0),
           F("poreSize", "Pore Size", 0.01, 0.0, 1.0),
           F("blurAmount", "Blur Amount", 0.056, 0.0, 2.0),
           F("edgeThreshold", "Edge Threshold", 0.1, 0.0, 2.0),
           F("softenShadows", "Soften Shadows", 0.2, -1.0, 1.0),
           F("shadowThresh", "Shadow Thresh", 0.6, 0.0, 2.0),
           F("reduceShine", "Reduce Shine", 0.0, 0.0, 1.0),
           F("shineSat", "Shine Saturation", 1.0, 0.0, 4.0),
           F("shineThresh", "Shine Thresh", 0.9, 0.0, 2.0),
           F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
           F("saturation", "Saturation", 1.1, -2.0, 8.0),
           F("brightness", "Brightness", 1.0, 0.0, 4.0),
           C("tint", "Tint", "#FFFFFF"),
           F("softFocus", "Soft Focus", 0.0, 0.0, 2.0),
           F("glowBrightness", "Glow Brightness", 0.1, 0.0, 4.0),
           C("glowColor", "Glow Color", "#FFFFFF"),
           F("glowThreshold", "Glow Threshold", 0.2, 0.0, 2.0),
           F("glowWidth", "Glow Width", 0.1, 0.0, 2.0),
           F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
           OPACITY()] + CROP()
    order = ("skinDetect skinColor lumaRange chromaRange relOrange "
             "relPurple rangeSoftness clipWhite clipBlack postBlur "
             "showFinal maskLayer maskUse blurMask invertMask suppressBG "
             "faceCenter faceSoftness faceRadius faceRelHeight faceRotate "
             "poreSize blurAmount edgeThreshold softenShadows shadowThresh "
             "reduceShine shineSat shineThresh hueShift saturation "
             "brightness tint softFocus glowBrightness glowColor "
             "glowThreshold glowWidth mixWithSource opacityMode "
             "smoothAmt smoothWidth detailKeep skinRange shineReduce "
             "blemishAmt glowAmt brightnessAdj satBoost warmth eyeSharpen "
             "lipSat gammaAdj contrastAdj amount seed textureKeep mode "
             "edgeProtect taps mixAmt").split() + CROP_IDS + FIN
    original = ("skinDetect skinColor lumaRange chromaRange relOrange "
                "relPurple rangeSoftness clipWhite clipBlack postBlur "
                "showFinal maskLayer maskUse blurMask invertMask "
                "suppressBG faceCenter faceSoftness faceRadius "
                "faceRelHeight faceRotate poreSize blurAmount "
                "edgeThreshold softenShadows shadowThresh reduceShine "
                "shineSat shineThresh hueShift saturation brightness "
                "tint softFocus glowBrightness glowColor glowThreshold "
                "glowWidth mixWithSource opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec3 q_s = fx_straight(q_src).rgb;
    // Skin detection matte: luma/chroma distance to Skin Color, with
    // orange/purple hue-sector weighting (own approximation).
    float q_matte = 1.0;
    if (skinDetect > 0.5) {
        vec3 q_sc = skinColor.rgb;
        float q_dl = abs(fx_luma(q_s) - fx_luma(q_sc))
                   / max(lumaRange, 0.01);
        vec2 q_ch = q_s.rb - fx_luma(q_s);
        vec2 q_sch = q_sc.rb - fx_luma(q_sc);
        float q_dc = length(q_ch - q_sch) / max(chromaRange, 0.01);
        vec3 q_hsv = fx_rgb2hsv(max(q_s, vec3(0.0)));
        float q_orange = exp(-pow((q_hsv.x - 0.07) * 6.0, 2.0));
        float q_purple = exp(-pow((q_hsv.x - 0.8) * 6.0, 2.0));
        float q_hue_w = clamp(relOrange * q_orange
                              + relPurple * q_purple
                              + (1.0 - max(relOrange, relPurple)) * 0.5,
                              0.0, 1.0);
        float q_d = max(q_dl, q_dc);
        q_matte = (1.0 - smoothstep(1.0 - rangeSoftness, 1.0, q_d))
                * q_hue_w;
        q_matte = clamp((q_matte - clipBlack)
                        / max(clipWhite - clipBlack, 0.01), 0.0, 1.0);
        if (postBlur > 0.001) {
            vec4 q_b = fx_blur_src(q_uv, postBlur * aurea.region.w * 0.25,
                                   16);
            float q_bl = fx_luma(fx_straight(q_b).rgb);
            q_matte = mix(q_matte, clamp(q_bl, 0.0, 1.0),
                          clamp(postBlur, 0.0, 1.0) * 0.5);
        }
    }
    // Face region (garbage matte) suppression.
    float q_face = 1.0;
    if (suppressBG > 0.5 || showFinal > 1.5) {
        vec2 q_d = (q_uv - sx4_sap(faceCenter))
                 * vec2(sx4_aspect(), 1.0);
        q_d = fx_rot(q_d, faceRotate);
        q_d.y /= max(faceRelHeight, 0.05);
        q_face = 1.0 - smoothstep(faceRadius,
                                   faceRadius + max(faceSoftness, 0.01),
                                   length(q_d));
        if (suppressBG > 0.5) q_matte *= q_face;
    }
    int q_show = int(floor(showFinal + 0.5));
    if (q_show == 1) return vec4(vec3(q_matte), 1.0);
    if (q_show == 2) return vec4(vec3(q_matte * q_face), 1.0);
    if (q_show == 3) return vec4(q_s * q_matte, q_src.a);
    if (q_show == 4) return vec4(q_s * q_matte * q_face, q_src.a);
    // Skin treatment over the core result.
    vec3 q_rgb = fx_straight(q_c).rgb;
    float q_rad = (blurAmount + poreSize) * aurea.region.w * 0.5;
    vec3 q_blur = fx_straight(fx_blur_src(q_uv, q_rad, 24)).rgb;
    float q_edge = sx_edge(q_uv, 2.0);
    float q_protect = 1.0 - smoothstep(edgeThreshold,
                                       edgeThreshold * 2.0 + 0.01, q_edge);
    float q_k = q_matte * q_protect;
    vec3 q_smooth = mix(q_blur, q_s,
                        clamp(poreSize * 8.0, 0.0, 0.8));
    q_rgb = mix(q_rgb, q_smooth, q_k * 0.75);
    // Soften shadows / reduce shine within skin.
    float q_l = fx_luma(q_rgb);
    float q_sh = (1.0 - smoothstep(shadowThresh * 0.5, shadowThresh, q_l))
               * q_matte;
    q_rgb += softenShadows * q_sh * 0.25;
    float q_hi = smoothstep(shineThresh, shineThresh + 0.2, q_l)
               * q_matte * reduceShine;
    q_rgb = mix(q_rgb, sx4_sat(q_rgb, shineSat) * shineThresh
                       / max(q_l, 0.01), clamp(q_hi, 0.0, 1.0));
    // Colour: hue (revolutions) / saturation / brightness / tint.
    q_rgb = sx4_hue(q_rgb, hueShift);
    q_rgb = sx4_sat(q_rgb, saturation) * brightness * tint.rgb;
    // Soft focus + glow from thresholded blurred source.
    if (softFocus > 0.001)
        q_rgb = mix(q_rgb, q_blur, clamp(softFocus, 0.0, 1.0) * 0.6);
    if (glowBrightness > 0.001) {
        vec3 q_g = fx_straight(fx_blur_src(
            q_uv, glowWidth * aurea.region.w * 0.5, 16)).rgb;
        float q_gk = smoothstep(glowThreshold, glowThreshold + 0.3,
                                fx_luma(q_g));
        q_rgb += q_g * glowColor.rgb * glowBrightness * q_gk;
    }
    q_rgb = mix(q_rgb, q_s, mixWithSource);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_blur_motion(d, m):
    # Documented From/To transform set was missing; added and wired as a
    # transform-interpolated motion blur blended over the core. Existing
    # Center (uv) maps to documented Center (Sapphire coords, converted
    # in the wrapper); invented path controls kept as extensions.
    param(m, "mode")["label"] = "Path Mode"
    param(m, "maskLayer")["label"] = "Matte"
    param(m, "maskUse")["label"] = "Matte Use"
    param(m, "blurMask")["label"] = "Blur Matte"
    param(m, "invertMask")["label"] = "Invert Matte"
    set_default(m, "blurMask", 0.0)
    new = [E("blurMode", "Mode", ["Blur Color", "Blur Mono"], 0),
           F("fromZDist", "From Z Dist", 1.0, 0.001, 10.0),
           AN("fromRotate", "From Rotate", 0),
           PT("fromShift", "From Shift", [0.0, 0.0]),
           F("toZDist", "To Z Dist", 0.8, 0.001, 10.0),
           AN("toRotate", "To Rotate", 0),
           PT("toShift", "To Shift", [0.0, 0.0]),
           F("exposureBias", "Exposure Bias", 0.5, 0.0, 1.0),
           E("wrapX", "Wrap X", ["No", "Tile", "Reflect"], 0),
           E("wrapY", "Wrap Y", ["No", "Tile", "Reflect"], 0),
           E("blurRes", "Blur Res", ["Full", "Half", "Quarter"], 0),
           B("subpixel", "Subpixel", True),
           OPACITY()] + CROP()
    order = ("blurMode center fromZDist fromRotate fromShift toZDist "
             "toRotate toShift exposureBias brightnessAdj wrapX wrapY "
             "blurRes subpixel maskLayer blurMask invertMask maskUse "
             "opacityMode "
             "shiftStart shiftEnd rotateStart rotateEnd scaleStart "
             "scaleEnd shutter samples wrapEdges falloff gammaAdj mode "
             "curveAmt seed jitterAmt premultiply amount sharpenAmt "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("blurMode center fromZDist fromRotate fromShift toZDist "
                "toRotate toShift exposureBias brightnessAdj wrapX wrapY "
                "blurRes subpixel maskLayer blurMask invertMask maskUse "
                "opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec2 sx4_wrap_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fract(q_uv);
    if (q_m == 2) return 1.0 - abs(1.0 - mod(q_uv, 2.0));
    return q_uv;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    // Motion blur between From and To transforms (own maths).
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_grid = blurRes < 0.5 ? 1.0 : blurRes < 1.5 ? 2.0 : 4.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = float(q_i) / 15.0;
        float q_w = mix(1.5 - exposureBias, 0.5 + exposureBias, q_t);
        float q_z = mix(fromZDist, toZDist, q_t);
        float q_rot = mix(fromRotate, toRotate, q_t);
        vec2 q_shift = sx4_sap_off(mix(fromShift, toShift, q_t));
        vec2 q_p = (q_uv - center) * vec2(sx4_aspect(), 1.0);
        q_p = fx_rot(q_p, q_rot) / max(q_z, 0.001);
        vec2 q_suv = center + q_p / vec2(sx4_aspect(), 1.0) + q_shift;
        if (subpixel < 0.5)
            q_suv = (floor(q_suv * aurea.region.zw) + 0.5)
                  / aurea.region.zw;
        if (q_grid > 1.0)
            q_suv = (floor(q_suv * aurea.region.zw / q_grid) + 0.5)
                  * q_grid / aurea.region.zw;
        vec2 q_wuv = vec2(sx4_wrap_uv(q_suv, wrapX).x,
                          sx4_wrap_uv(q_suv, wrapY).y);
        float q_in = step(0.0, q_suv.x) * step(q_suv.x, 1.0)
                   * step(0.0, q_suv.y) * step(q_suv.y, 1.0);
        float q_k = (wrapX > 0.5 || wrapY > 0.5) ? 1.0 : q_in;
        q_sum += fx_src(q_wuv) * q_w * q_k;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    if (blurMode > 0.5) {
        float q_l = fx_luma(fx_straight(q_blur).rgb);
        q_blur = vec4(vec3(q_l) * q_blur.a, q_blur.a);
    }
    vec4 q_out = mix(q_c, q_blur, 0.7);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_bokeh_lights(d, m):
    # Documented effect generates random defocused lights; the existing
    # core is a highlight glow. Full documented set added and wired as a
    # generated-lights layer composited over the core (loop capped at
    # 40 lights for performance; documented Lights is unbounded).
    set_default(m, "brightness", 0.5)
    param(m, "glowColor")["label"] = "Color"
    set_default(m, "glowColor", "#FFFF4D")
    set_default(m, "seed", 0.123)
    param(m, "combine")["options"] = ["Screen", "Add", "Lights Only",
                                      "Normal", "Multiply", "Lighten"]
    remap_presets(m, "combine", {2: 3, 3: 4, 4: 5})
    param(m, "affectAlpha")["max"] = 4.0
    new = [F("varyHue", "Vary Hue", 0.0, 0.0, 1.0),
           F("varySat", "Vary Saturation", 0.0, 0.0, 1.0),
           F("varyBright", "Vary Brightness", 1.0, 0.0, 1.0),
           F("lightSize", "Size", 0.3, 0.0, 3.0),
           F("relHeight", "Rel Height", 1.0, 0.01, 4.0),
           F("varySize", "Vary Size", 0.2, 0.0, 4.0),
           F("lightSoftness", "Softness", 0.01, 0.001, 1.0),
           I("lights", "Lights", 30, 0, 200),
           F("driftSpeed", "Drift Speed", 0.2, 0.0, 10.0),
           F("driftDistance", "Drift Distance", 0.5, 0.0, 4.0),
           F("driftSizeSpeed", "Drift Size Speed", 0.1, 0.0, 10.0),
           F("driftSizeDistance", "Drift Size Distance", 0.3, 0.0, 4.0),
           F("driftSmoothness", "Drift Smoothness", 0.65, 0.0, 1.0),
           PT("shiftSpeed", "Shift Speed", [0.0, 0.0]),
           PT("shiftStart", "Shift Start", [0.0, 0.0]),
           F("useSourceColor", "Use Source Color", 0.25, 0.0, 1.0),
           F("smoothSourceColor", "Smooth Source Color", 0.4, 0.0, 4.0),
           E("shape", "Shape",
             ["Circle", "3 sides", "4 sides", "5 sides", "6 sides",
              "7 sides", "8 sides", "9 sides", "10 sides"], 5),
           F("roundness", "Roundness", 0.3, -2.0, 2.0),
           AN("rotate", "Rotate", 0),
           F("bokehAmt", "Bokeh", 0.5, -2.0, 2.0),
           F("lensNoise", "Lens Noise", 0.5, 0.0, 4.0),
           F("noiseFreq", "Noise Freq", 20.0, 0.01, 200.0),
           F("noiseFreqRelX", "Noise Freq Rel X", 1.0, 0.01, 10.0),
           F("chromaDistort", "Chroma Distort", 0.05, -1.0, 1.0),
           F("colorFringing", "Color Fringing", 0.0, -1.0, 1.0),
           F("flickerAmp", "Flicker Amp", 0.2, 0.0, 4.0),
           F("flickerSpeed", "Flicker Speed", 0.5, 0.0, 10.0),
           F("flickerRand", "Flicker Randomness", 0.7, 0.0, 1.0),
           F("blurMatte", "Blur Matte", 0.0, 0.0, 2.0),
           B("invertMatte", "Invert Matte", False),
           E("matteType", "Matte Type", ["Luma", "Color", "Alpha"], 0),
           OPACITY()] + CROP()
    order = ("brightness glowColor varyHue varySat varyBright lightSize "
             "relHeight varySize lightSoftness lights driftSpeed "
             "driftDistance driftSizeSpeed driftSizeDistance "
             "driftSmoothness shiftSpeed shiftStart useSourceColor "
             "smoothSourceColor shape roundness rotate bokehAmt lensNoise "
             "noiseFreq noiseFreqRelX chromaDistort colorFringing "
             "flickerAmp flickerSpeed flickerRand seed combine "
             "affectAlpha matteLayer blurMatte invertMatte matteType "
             "opacityMode "
             "bgLayer threshold threshAdd glowWidth widthX widthY widthRed "
             "widthGreen widthBlue softness bgBrightness glowUnder "
             "showMode bokehSize irisBlades irisAngle edgeBright "
             "centerBright chroma bokehSoft depthScale depthLayer "
             "sparkle").split() + CROP_IDS + FIN
    original = ("brightness glowColor varyHue varySat varyBright lightSize "
                "relHeight varySize lightSoftness lights driftSpeed "
                "driftDistance driftSizeSpeed driftSizeDistance "
                "driftSmoothness shiftSpeed shiftStart useSourceColor "
                "smoothSourceColor shape roundness rotate bokehAmt "
                "lensNoise noiseFreq noiseFreqRelX chromaDistort "
                "colorFringing flickerAmp flickerSpeed flickerRand seed "
                "combine affectAlpha matteLayer blurMatte invertMatte "
                "matteType opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    // Generated defocused lights (own maths), composited over the core.
    vec3 q_lights = vec3(0.0);
    float q_t = aurea.time.x;
    int q_n = int(min(lights, 40.0));
    float q_sides = shape < 0.5 ? 0.0 : shape + 2.0;
    for (int q_i = 0; q_i < 40; ++q_i) {
        if (q_i >= q_n) break;
        float q_id = float(q_i) + seed * 913.7;
        vec2 q_pos = vec2(sx4_hash(q_id * 1.13), sx4_hash(q_id * 2.71));
        float q_ph = sx4_hash(q_id * 3.97) * 6.2831853;
        float q_jerk = mix(1.0, 0.35, driftSmoothness);
        vec2 q_drift = vec2(sin(q_t * driftSpeed * 6.2831853 + q_ph),
                            cos(q_t * driftSpeed * 5.1 + q_ph * 1.7))
                     * driftDistance * 0.08
                     * (0.6 + 0.4 * sin(q_t * driftSpeed * 17.0 * q_jerk
                                        + q_ph));
        q_pos += q_drift + sx4_sap_off(shiftStart + shiftSpeed * q_t);
        float q_sz = lightSize * 0.16
                   * (1.0 + (sx4_hash(q_id * 5.31) - 0.5) * 2.0 * varySize)
                   * (1.0 + sin(q_t * driftSizeSpeed * 6.2831853 + q_ph)
                          * driftSizeDistance * 0.5);
        q_sz = max(q_sz, 0.002);
        vec2 q_d = (q_uv - q_pos) * vec2(sx4_aspect(), 1.0);
        q_d.y /= max(relHeight, 0.01);
        q_d = fx_rot(q_d, rotate);
        float q_r = length(q_d) / q_sz;
        if (q_sides > 2.5) {
            float q_ang = atan(q_d.y, q_d.x);
            float q_poly = cos(3.14159265 / q_sides)
                         / max(cos(mod(q_ang, 6.2831853 / q_sides)
                                   - 3.14159265 / q_sides), 0.2);
            q_r *= mix(q_poly, 1.0, clamp(roundness, -1.0, 1.0) * 0.5
                                          + 0.5);
        }
        float q_soft = max(lightSoftness * 4.0, 0.01);
        float q_disc = 1.0 - smoothstep(1.0 - q_soft, 1.0 + q_soft, q_r);
        if (q_disc <= 0.001) continue;
        float q_rim = mix(1.0, 0.35 + 0.9 * smoothstep(0.4, 1.0, q_r),
                          clamp(bokehAmt, -1.0, 1.0) * 0.5 + 0.5);
        if (bokehAmt < 0.0)
            q_rim *= mix(1.0, smoothstep(0.0, 1.0, q_r), -bokehAmt);
        float q_noise = 1.0 + lensNoise * 0.35
            * (fx_noise(q_uv * vec2(noiseFreq * noiseFreqRelX, noiseFreq)
                        + q_id) - 0.5);
        vec3 q_col = glowColor.rgb;
        q_col = sx4_hue(q_col, (sx4_hash(q_id * 7.13) - 0.5) * varyHue);
        q_col = sx4_sat(q_col, 1.0 + (sx4_hash(q_id * 8.57) - 0.5)
                                     * 2.0 * varySat);
        float q_br = brightness
                   * (1.0 - varyBright * sx4_hash(q_id * 9.71) * 0.8);
        float q_fl = 1.0 + flickerAmp * 0.5
            * (sx4_hash(q_id + floor(q_t * flickerSpeed * 8.0) * 0.37)
               - 0.5) * (0.4 + flickerRand);
        if (useSourceColor > 0.001) {
            vec3 q_sc = fx_straight(fx_blur_src(
                clamp(q_pos, 0.0, 1.0),
                smoothSourceColor * aurea.region.w * 0.25, 8)).rgb;
            q_col *= mix(vec3(1.0), q_sc * 2.0, useSourceColor);
        }
        if (matteLayer_connected) {
            vec4 q_m = textureLod(matteLayer,
                                  aurea_layer_uv(clamp(q_pos, 0.0, 1.0)),
                                  0.0);
            vec3 q_mv = matteType < 0.5 ? vec3(fx_luma(q_m.rgb))
                      : matteType < 1.5 ? q_m.rgb : vec3(q_m.a);
            if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
            q_col *= mix(vec3(1.0), q_mv,
                         clamp(1.0 - blurMatte, 0.0, 1.0));
        }
        q_lights += q_col * q_br * q_fl * q_disc * q_rim * q_noise;
    }
    // Chromatic distortion / fringing: radial channel split of lights.
    vec2 q_off = (q_uv - 0.5) * (chromaDistort + colorFringing) * 0.02;
    q_lights.r *= 1.0 + q_off.x * 8.0;
    q_lights.b *= 1.0 - q_off.x * 8.0;
    vec3 q_rgb = fx_straight(q_c).rgb;
    int q_cm = int(floor(combine + 0.5));
    vec3 q_out_rgb;
    if (q_cm == 1) q_out_rgb = q_rgb + q_lights;
    else if (q_cm == 2) q_out_rgb = q_lights;
    else if (q_cm >= 3) q_out_rgb = fx_blend(q_rgb, q_rgb + q_lights,
                                             float(q_cm - 2));
    else q_out_rgb = 1.0 - (1.0 - clamp(q_rgb, 0.0, 1.0))
                         * (1.0 - clamp(q_lights, 0.0, 1.0))
                   + max(q_lights - 1.0, 0.0);
    float q_a = clamp(q_c.a + max(max(q_lights.r, q_lights.g),
                                  q_lights.b) * affectAlpha * 0.5,
                      0.0, 1.0);
    if (q_cm == 2) q_a = clamp(max(max(q_lights.r, q_lights.g),
                                   q_lights.b) * affectAlpha, 0.0, 1.0);
    vec4 q_out = vec4(max(q_out_rgb, vec3(0.0)) * q_a, q_a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_crosshatch(d, m):
    # Full documented band/stroke set added and wired in the wrapper
    # (four luma bands, rotated stroke sets, chalk mode, posterize,
    # cartoon edges, back style, tint lights/darks). Invented controls
    # kept after as extensions.
    set_default(m, "seed", 0.123)
    new = [E("hatchMode", "Mode",
             ["CrosshatchPencil", "CrosshatchChalk"], 0),
           F("strokeFreq", "Stroke Frequency", 100.0, 1.0, 500.0),
           F("strokeLength", "Stroke Length", 10.0, 0.1, 100.0),
           F("strokeStrength", "Stroke Strength", 0.55, 0.0, 1.0),
           F("strokeSoftness", "Stroke Softness", 0.1, 0.001, 1.0),
           AN("strokeAngle", "Stroke Angle", 45),
           PT("strokeShift", "Stroke Shift", [0.0, 0.0]),
           F("animateSpeed", "Animate Speed", 1.0, 0.0, 5.0),
           F("threshDarks", "Threshold Darks", 0.15, 0.0, 1.0),
           F("threshMids", "Threshold Mids", 0.35, 0.0, 1.0),
           F("threshBrights", "Threshold Brights", 0.6, 0.0, 1.0),
           F("thresholdsAdd", "Thresholds Add", 0.0, -1.0, 1.0),
           F("mixThreshold", "Mix Threshold", 0.005, 0.0, 0.1),
           F("strokesUseSource", "Strokes Use Source", 0.0, 0.0, 1.0),
           C("strokeColor", "Stroke Color", "#000000"),
           F("posterizeAmt", "Posterize Amount", 0.0, 0.0, 1.0),
           F("posterizeSmooth", "Posterize Smooth", 0.0, 0.0, 1.0),
           F("posterizePhase", "Posterize Phase", 0.0, -2.0, 2.0),
           F("edgeStrength", "Edge Strength", 0.0, 0.0, 4.0),
           F("edgeWidth", "Edge Width", 0.002, 0.0, 0.1),
           F("edgeThreshold", "Edge Threshold", 0.5, 0.0, 4.0),
           C("edgeColor", "Edge Color", "#000000"),
           F("suppressSmallEdges", "Suppress Small Edges", 0.5, 0.0, 4.0),
           F("edgeSharpen", "Edge Sharpen", 0.0, 0.0, 4.0),
           E("backStyle", "Back Style", ["Source", "Solid Color"], 1),
           C("solidColor", "Solid Color", "#FFFFFF"),
           F("preBlurBg", "Pre Blur Bg", 0.0, 0.0, 2.0),
           F("useSourceAlpha", "Use Source Alpha", 1.0, 0.0, 1.0),
           F("saturation", "Saturation", 1.0, 0.0, 4.0),
           F("scaleLights", "Scale Lights", 1.0, 0.0, 4.0),
           F("offsetDarks", "Offset Darks", 0.0, -2.0, 2.0),
           C("tintLights", "Tint Lights", "#FFFFFF"),
           C("tintDarks", "Tint Darks", "#000000"),
           F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
           OPACITY()] + CROP()
    order = ("hatchMode strokeFreq strokeLength strokeStrength "
             "strokeSoftness strokeAngle strokeShift animateSpeed "
             "threshDarks threshMids threshBrights thresholdsAdd "
             "mixThreshold strokesUseSource strokeColor posterizeAmt "
             "posterizeSmooth posterizePhase edgeStrength edgeWidth "
             "edgeThreshold edgeColor suppressSmallEdges edgeSharpen "
             "backStyle solidColor preBlurBg useSourceAlpha saturation "
             "scaleLights offsetDarks tintLights tintDarks mixWithSource "
             "seed opacityMode maskLayer maskUse blurMask invertMask "
             "frequency strokeWidth angle1 angle2 angle3 angle4 band1 "
             "band2 band3 band4 inkColor paperColor smoothSource edgeAmt "
             "wobble paperAmt gammaAdj colorInk inkOpacity "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("hatchMode strokeFreq strokeLength strokeStrength "
                "strokeSoftness strokeAngle strokeShift animateSpeed "
                "threshDarks threshMids threshBrights thresholdsAdd "
                "mixThreshold strokesUseSource strokeColor posterizeAmt "
                "posterizeSmooth posterizePhase edgeStrength edgeWidth "
                "edgeThreshold edgeColor suppressSmallEdges edgeSharpen "
                "backStyle solidColor preBlurBg useSourceAlpha saturation "
                "scaleLights offsetDarks tintLights tintDarks "
                "mixWithSource seed opacityMode maskLayer maskUse "
                "blurMask invertMask")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
float sx4_strokes(vec2 q_p, float q_ang, float q_seed) {
    vec2 q_r = fx_rot(q_p, q_ang);
    float q_line = abs(fract(q_r.y * strokeFreq + q_seed) - 0.5) * 2.0;
    float q_dash = fx_noise(vec2(floor(q_r.y * strokeFreq + q_seed) * 3.1,
                                 q_r.x * strokeFreq / max(strokeLength, 0.1)
                                 + q_seed * 7.0
                                 + aurea.time.x * animateSpeed * 0.7));
    float q_w = strokeStrength * (0.35 + 0.65 * q_dash);
    return 1.0 - smoothstep(q_w, q_w + strokeSoftness + 0.02, q_line);
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec3 q_s = fx_straight(q_src).rgb;
    vec3 q_bg_src = q_s;
    if (preBlurBg > 0.001)
        q_bg_src = fx_straight(fx_blur_src(
            q_uv, preBlurBg * aurea.region.w * 0.25, 16)).rgb;
    if (posterizeAmt > 0.001) {
        float q_steps = mix(64.0, 4.0, posterizeAmt);
        vec3 q_post = floor(q_bg_src * q_steps + posterizePhase)
                    / q_steps;
        q_bg_src = mix(q_bg_src, q_post,
                       clamp(posterizeAmt + posterizeSmooth * 0.5,
                             0.0, 1.0));
    }
    float q_l = fx_luma(q_bg_src);
    float q_mix_t = max(mixThreshold, 0.001);
    float q_dark = 1.0 - smoothstep(threshDarks + thresholdsAdd - q_mix_t,
                                    threshDarks + thresholdsAdd + q_mix_t,
                                    q_l);
    float q_mid = 1.0 - smoothstep(threshMids + thresholdsAdd - q_mix_t,
                                   threshMids + thresholdsAdd + q_mix_t,
                                   q_l);
    float q_bright = smoothstep(threshBrights + thresholdsAdd - q_mix_t,
                                threshBrights + thresholdsAdd + q_mix_t,
                                q_l);
    vec2 q_p = (q_uv + sx4_sap_off(strokeShift))
             * vec2(sx4_aspect(), 1.0) + seed * 13.7;
    float q_s1 = sx4_strokes(q_p, strokeAngle, 0.0);
    float q_s2 = sx4_strokes(q_p, strokeAngle + 1.5707963, 31.7);
    float q_s3 = sx4_strokes(q_p, strokeAngle + 0.7853981, 57.3);
    float q_ink = clamp(q_dark * max(q_s1, q_s2)
                        + (q_mid - q_dark) * q_s1 * 0.85
                        + (1.0 - q_bright - q_mid) * q_s3 * 0.5,
                        0.0, 1.0);
    bool q_chalk = hatchMode > 0.5;
    vec3 q_back = backStyle < 0.5 ? q_bg_src
                : (q_chalk ? vec3(0.05) : solidColor.rgb);
    vec3 q_stroke = mix(q_chalk ? vec3(1.0) : strokeColor.rgb,
                        q_bg_src, strokesUseSource);
    vec3 q_rgb = mix(q_back, q_stroke, q_ink);
    if (edgeStrength > 0.001) {
        float q_e = sx_edge(q_uv, max(edgeWidth * aurea.region.w, 1.0));
        q_e = smoothstep(edgeThreshold * 0.2,
                         edgeThreshold * 0.2 + 0.1
                         / (1.0 + edgeSharpen), q_e)
            * clamp(1.0 - suppressSmallEdges * 0.15, 0.0, 1.0);
        q_rgb = mix(q_rgb, edgeColor.rgb,
                    clamp(q_e * edgeStrength, 0.0, 1.0));
    }
    q_rgb = sx4_sat(q_rgb, saturation) * scaleLights * tintLights.rgb
          + offsetDarks + tintDarks.rgb;
    float q_a = mix(1.0, q_src.a, useSourceAlpha);
    vec3 q_core = fx_straight(q_c).rgb;
    q_rgb = mix(q_core, q_rgb, 0.8);
    q_rgb = mix(q_rgb, q_s, mixWithSource);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_a, q_a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_drop_shadow(d, m):
    # Documented simple set added (Shadow Blur/Shift in Sapphire units,
    # Fg Opacity, Comp Premult, Matte Use default Alpha, Expand
    # Borders) and wired as a shadow composite over the core; existing
    # px-based controls kept as extensions.
    set_default(m, "shadowOpacity", 1.0)
    param(m, "shadowOpacity")["max"] = 4.0
    new = [F("shadowBlurS", "Shadow Blur", 0.1, 0.0, 2.0),
           PT("shift", "Shift", [0.042, -0.042]),
           F("fgOpacity", "Fg Opacity", 1.0, 0.0, 1.0),
           B("compPremult", "Comp Premult", True),
           E("matteUse", "Matte Use", ["Luma", "Alpha"], 1),
           B("invertMatte", "Invert Matte", False),
           B("expandBorders", "Expand Borders", True),
           OPACITY()] + CROP()
    order = ("shadowColor shadowOpacity shadowBlurS shift fgOpacity "
             "compPremult bgLayer matteLayer matteUse invertMatte "
             "expandBorders opacityMode "
             "shadowOffset shadowBlur spread lightAngle lightDistance "
             "useLight inside shadowGrow falloff bgBrightness shadowOnly "
             "contactAmt contactBlur combine affectAlpha noiseAmt seed "
             "edgeSoft perspective scaleShadow fadeDist").split() + \
        CROP_IDS + FIN
    original = ("shadowColor shadowOpacity shadowBlurS shift fgOpacity "
                "compPremult bgLayer matteLayer matteUse invertMatte "
                "expandBorders opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
float sx4_shadow_alpha(vec2 q_uv) {
    vec2 q_suv = q_uv - sx4_sap_off(shift);
    float q_rad = shadowBlurS * aurea.region.w * 0.5;
    float q_sum = 0.0;
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 16.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_rad * sqrt(q_t));
        vec4 q_s = matteLayer_connected
            ? textureLod(matteLayer, aurea_layer_uv(q_suv + q_o), 0.0)
            : fx_src(q_suv + q_o);
        float q_v = matteUse < 0.5 ? fx_luma(fx_straight(q_s).rgb)
                                   : q_s.a;
        if (invertMatte > 0.5) q_v = 1.0 - q_v;
        float q_w = exp(-2.2 * q_t);
        q_sum += q_v * q_w;
        q_wsum += q_w;
    }
    return clamp(q_sum / max(q_wsum, 1e-5), 0.0, 1.0);
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    float q_sh = sx4_shadow_alpha(q_uv) * shadowOpacity;
    vec3 q_rgb = fx_straight(q_c).rgb;
    float q_a = q_c.a;
    if (bgLayer_connected) {
        vec4 q_bg = textureLod(bgLayer, aurea_layer_uv(q_uv), 0.0);
        vec3 q_bg_rgb = fx_straight(q_bg).rgb;
        vec3 q_comp = mix(q_bg_rgb, shadowColor.rgb,
                          clamp(q_sh, 0.0, 1.0) * (1.0 - q_src.a));
        vec3 q_fg = fx_straight(q_src).rgb;
        if (compPremult < 0.5) q_fg *= max(q_src.a, 0.001);
        q_comp = mix(q_comp, q_fg, q_src.a * fgOpacity);
        q_rgb = mix(q_rgb, q_comp, 0.75);
        q_a = clamp(max(q_a, q_bg.a), 0.0, 1.0);
    } else {
        q_rgb = mix(q_rgb, shadowColor.rgb,
                    clamp(q_sh, 0.0, 1.0) * (1.0 - q_src.a) * 0.6);
        q_rgb = mix(q_rgb, fx_straight(q_src).rgb,
                    q_src.a * fgOpacity * 0.35);
        q_a = clamp(max(q_a, q_sh * (1.0 - q_src.a)), 0.0, 1.0);
    }
    if (expandBorders < 0.5 && fx_inlayer(q_uv) < 0.5) {
        q_rgb = fx_straight(q_c).rgb;
        q_a = q_c.a;
    }
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_a, q_a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_edge_aware_blur(d, m):
    # Documented Blur Amount/Rel, Edge Smooth, Use Alpha Edges, Blur
    # Type, Filter, Subpixel and the Edge_Source input were missing;
    # added and wired as an edge-aware disc blur blended over the core.
    set_default(m, "edgeThreshold", 0.1)
    param(m, "maskLayer")["label"] = "Matte"
    param(m, "maskUse")["label"] = "Matte Use"
    param(m, "invertMask")["label"] = "Invert Matte"
    new = [F("blurAmount", "Blur Amount", 0.4, 0.0, 4.0),
           PT("blurRel", "Blur Rel", [1.0, 1.0]),
           F("edgeSmooth", "Edge Smooth", 0.0, 0.0, 2.0),
           B("useAlphaEdges", "Use Alpha Edges", False),
           E("blurType", "Blur Type",
             ["Sharp Edges", "Soft Edges", "Softer Edges"], 0),
           E("filterType", "Filter",
             ["Box", "Triangle", "Gauss", "Smooth"], 2),
           B("subpixel", "Subpixel", True),
           L("edgeSource", "Edge_Source"),
           OPACITY()] + CROP()
    order = ("blurAmount blurRel edgeThreshold edgeSmooth useAlphaEdges "
             "blurType filterType subpixel edgeSource maskLayer "
             "invertMask maskUse opacityMode "
             "blurWidth amount iterations rangeSigma spatialSigma "
             "preserveAlpha detailKeep gammaAdj satBoost mode skinBias "
             "seed sharpenAmt noiseReduce showEdges edgeSoft contrastAdj "
             "taps radiusScale blurMask mixAmt").split() + CROP_IDS + FIN
    original = ("blurAmount blurRel edgeThreshold edgeSmooth useAlphaEdges "
                "blurType filterType subpixel edgeSource maskLayer "
                "invertMask maskUse opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_edge_src(vec2 q_uv) {
    if (edgeSource_connected)
        return textureLod(edgeSource, aurea_layer_uv(q_uv), 0.0);
    if (edgeSmooth > 0.001)
        return fx_blur_src(q_uv, edgeSmooth * aurea.region.w * 0.25, 12);
    return fx_src(q_uv);
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_center = sx4_edge_src(q_uv);
    vec3 q_cc = fx_straight(q_center).rgb;
    vec2 q_rad = blurAmount * aurea.region.w * 0.25 * blurRel;
    if (subpixel < 0.5) q_rad = floor(q_rad);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 24.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_rad * sqrt(q_t));
        vec4 q_s = fx_src(q_uv + q_o);
        vec4 q_e = sx4_edge_src(q_uv + q_o);
        float q_diff = length(fx_straight(q_e).rgb - q_cc);
        if (useAlphaEdges > 0.5)
            q_diff += abs(q_e.a - q_center.a);
        float q_ew = exp(-q_diff * q_diff
                         / max(edgeThreshold * edgeThreshold, 1e-5));
        float q_fw = filterType < 0.5 ? 1.0
                   : filterType < 1.5 ? 1.0 - sqrt(q_t)
                   : exp(-2.2 * q_t);
        if (filterType > 2.5) q_fw = exp(-1.1 * q_t);
        float q_w = q_ew * q_fw;
        q_sum += q_s * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    vec3 q_rgb = fx_straight(q_blur).rgb;
    vec3 q_s = fx_straight(fx_src(q_uv)).rgb;
    if (blurType < 0.5) {
        // Sharp Edges: reinforce detail (cartoon-like).
        q_rgb += (q_s - q_rgb) * 0.35;
    } else if (blurType > 1.5) {
        // Softer Edges: extra soft-focus blend.
        vec3 q_soft = fx_straight(fx_blur_src(
            q_uv, max(q_rad.x, q_rad.y) * 0.7, 16)).rgb;
        q_rgb = mix(q_rgb, q_soft, 0.5);
    }
    vec3 q_core = fx_straight(q_c).rgb;
    q_rgb = mix(q_core, q_rgb, 0.65);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_edge_detect(d, m):
    # Documented Mode (RGB/Chroma/Mono Edges), Edge Smooth, Subpixel
    # Smooth, Brightness, Saturation, Threshold (default 0) and channel
    # Weights added/wired; invented gradient modes kept as extensions.
    set_default(m, "threshold", 0.0)
    new = [E("detectMode", "Mode",
             ["RGB Edges", "Chroma Edges", "Mono Edges"], 0),
           F("edgeSmooth", "Edge Smooth", 0.0224, 0.0, 1.0),
           B("subpixelSmooth", "Subpixel Smooth", True),
           F("brightness", "Brightness", 1.0, 0.0, 8.0),
           F("saturation", "Saturation", 1.0, -2.0, 10.0),
           F("weightRed", "Weight Red", 1.0, 0.0, 4.0),
           F("weightGreen", "Weight Green", 1.0, 0.0, 4.0),
           F("weightBlue", "Weight Blue", 1.0, 0.0, 4.0),
           OPACITY()] + CROP()
    order = ("detectMode edgeSmooth subpixelSmooth brightness saturation "
             "threshold weightRed weightGreen weightBlue opacityMode "
             "maskLayer maskUse blurMask invertMask "
             "edgeWidth edgeBright edgeColor colorEdges smoothAmt bgAmt "
             "invert mode gammaAdj softness glowAmt direction dirAngle "
             "satBoost seed noiseAmt dilate keepAlpha contrastAdj "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("detectMode edgeSmooth subpixelSmooth brightness "
                "saturation threshold weightRed weightGreen weightBlue "
                "opacityMode maskLayer maskUse blurMask invertMask")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec3 sx4_smooth_src(vec2 q_uv) {
    float q_rad = edgeSmooth * aurea.region.w * 0.5;
    if (subpixelSmooth < 0.5) q_rad = floor(q_rad);
    return fx_straight(fx_blur_src(q_uv, q_rad, 16)).rgb;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec2 q_o = fx_uv(vec2(max(edgeSmooth * aurea.region.w * 0.25, 1.0)));
    vec3 q_x = sx4_smooth_src(q_uv + vec2(q_o.x, 0.0))
             - sx4_smooth_src(q_uv - vec2(q_o.x, 0.0));
    vec3 q_y = sx4_smooth_src(q_uv + vec2(0.0, q_o.y))
             - sx4_smooth_src(q_uv - vec2(0.0, q_o.y));
    vec3 q_e = sqrt(q_x * q_x + q_y * q_y)
             * vec3(weightRed, weightGreen, weightBlue);
    if (detectMode > 1.5) {
        q_e = vec3(fx_luma(q_e));
    } else if (detectMode > 0.5) {
        q_e = max(q_e - fx_luma(q_e), vec3(0.0)) * 1.5;
    }
    q_e = max(q_e - threshold, vec3(0.0)) * brightness;
    q_e = sx4_sat(q_e, saturation);
    vec3 q_core = fx_straight(q_c).rgb;
    vec3 q_rgb = mix(q_core, q_e, 0.7);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_etching(d, m):
    # Close to documented already. Fixes: Smooth Source default 0,
    # Warp Smooth 0.044 (AE doc), Color2 -> Color0 black; missing Lines
    # Add Width, Wave Frequency, Edges Threshold/Width/Sharpness and
    # Opacity added and wired in the wrapper.
    set_default(m, "smoothSource", 0.0)
    set_default(m, "warpSmooth", 0.044)
    param(m, "color2")["label"] = "Color0"
    set_default(m, "color2", "#000000")
    new = [F("linesAddWidth", "Lines Add Width", 0.0, -1.0, 1.0),
           F("waveFreq", "Wave Frequency", 2.0, 0.0, 20.0),
           F("edgesThreshold", "Edges Threshold", 0.3, 0.0, 4.0),
           F("edgesWidth", "Edges Width", 0.0, 0.0, 1.0),
           F("edgesSharpness", "Edges Sharpness", 3.0, 0.0, 16.0),
           OPACITY()] + CROP()
    order = ("linesFreq lines1Freq lines2Freq linesAngle lines1Angle "
             "lines2Angle linesShift linesSharp linesAddWidth smoothSource "
             "color1 color2 waveAmp waveFreq warpAmp warpSmooth edgesScale "
             "edgesThreshold edgesWidth edgesSharpness opacityMode "
             "maskLayer maskUse blurMask invertMask "
             "gammaAdj contrastAdj invertLines paperAmt seed "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("linesFreq lines1Freq lines2Freq linesAngle lines1Angle "
                "lines2Angle linesShift linesSharp linesAddWidth "
                "smoothSource color1 color2 waveAmp waveFreq warpAmp "
                "warpSmooth edgesScale edgesThreshold edgesWidth "
                "edgesSharpness opacityMode maskLayer maskUse blurMask "
                "invertMask")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec3 q_rgb = fx_straight(q_c).rgb;
    // Lines Add Width: thicken/thin lines via luma remap toward Color0.
    float q_l = fx_luma(q_rgb);
    float q_k = clamp(q_l - linesAddWidth * 0.35, 0.0, 1.0);
    q_rgb = mix(color2.rgb, color1.rgb,
                clamp(q_k * (0.5 + linesSharp * 0.125), 0.0, 1.0))
          * mix(1.0, q_l + 0.35, 0.35);
    // Wave Frequency: phase modulation of the line pattern.
    float q_wave = sin((q_uv.x * sx4_aspect() + q_uv.y)
                       * waveFreq * 6.2831853) * waveAmp;
    q_rgb *= 1.0 + q_wave * 0.15;
    // Source edges overlay (Edges Scale/Threshold/Width/Sharpness).
    if (edgesScale > 0.001) {
        float q_e = sx_edge(q_uv,
                            max(1.0 + edgesWidth * aurea.region.w, 1.0));
        q_e = smoothstep(edgesThreshold * 0.25,
                         edgesThreshold * 0.25
                         + 0.12 / max(edgesSharpness, 0.1), q_e);
        q_rgb = mix(q_rgb, color2.rgb,
                    clamp(q_e * edgesScale, 0.0, 1.0) * 0.7);
    }
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_film_burn(d, m):
    # Documented effect has ~140 controls and scanned elements; budget
    # (160 cap with V3 extension) allows the three flash cores plus
    # dust/grain mains. Flash2/3, centres, midpoints, softness, shapes,
    # combine added and wired procedurally; remaining documented detail
    # (motion/noise/flicker per flash, leader/writing/edges detail,
    # stains, grain darks/mids/brights, glow widths) omitted, see notes.
    set_default(m, "innerColor1", "#3740FF")
    set_default(m, "outerColor1", "#FF571B")
    param(m, "shape1")["options"] = ["Circle", "Polygon"]
    remap_presets(m, "shape1", {2: 1})
    param(m, "edgesStyle")["options"] = ["Sprockets Vertical A",
                                         "Sprockets Vertical B",
                                         "Single Vertical Sprocket"]
    param(m, "edgesStyle")["default"] = 1
    remap_presets(m, "edgesStyle", {0: 0, 1: 1, 2: 2, 3: 1})
    set_default(m, "seed", 0.123)
    new = [AN("rotation1", "Rotation1", 28),
           PT("center1", "Center1", [-2.25, 0.0]),
           F("midpoint1", "Midpoint1", 0.65, 0.0, 2.0),
           F("softness1", "Softness1", 1.75, 0.0, 8.0),
           F("size2", "Size2", 1.16, 0.0, 6.0),
           F("stretch2", "Stretch2", 1.0, 0.0, 6.0),
           AN("rotation2", "Rotation2", 0),
           F("brightness2", "Brightness2", 1.9, -2.0, 5.0),
           PT("center2", "Center2", [-0.5, 0.0]),
           C("outerColor2", "Outer Color2", "#4655F6"),
           C("innerColor2", "Inner Color2", "#660099"),
           F("midpoint2", "Midpoint2", 0.5, 0.0, 2.0),
           F("softness2", "Softness2", 2.0, 0.0, 8.0),
           E("shape2", "Shape2", ["Circle", "Polygon"], 0),
           I("numSides2", "Num Sides2", 5, 3, 16),
           F("size3", "Size3", 1.42, 0.0, 6.0),
           F("stretch3", "Stretch3", 5.0, 0.0, 6.0),
           AN("rotation3", "Rotation3", 112),
           F("brightness3", "Brightness3", 0.5, -2.0, 5.0),
           PT("center3", "Center3", [0.0, -2.34]),
           C("outerColor3", "Outer Color3", "#C34932"),
           C("innerColor3", "Inner Color3", "#C4C4FB"),
           F("midpoint3", "Midpoint3", 1.0, 0.0, 2.0),
           F("softness3", "Softness3", 0.21, 0.0, 8.0),
           E("shape3", "Shape3", ["Circle", "Polygon"], 1),
           I("numSides3", "Num Sides3", 8, 3, 16),
           E("flashesCombine", "Flashes Combine",
             ["Normal", "Add", "Screen", "Mult", "Overlay"], 1),
           F("dustDensity", "Dust Density", 140.0, 0.0, 1000.0),
           F("grainSize", "Grain Size", 1.0, 0.001, 8.0)] + CROP()
    order = ("flash1 flash2 flash3 leader writing edges scratches "
             "hairsStains dust grainOn "
             "size1 stretch1 rotation1 brightness1 center1 outerColor1 "
             "innerColor1 midpoint1 softness1 shape1 "
             "size2 stretch2 rotation2 brightness2 center2 outerColor2 "
             "innerColor2 midpoint2 softness2 shape2 numSides2 "
             "size3 stretch3 rotation3 brightness3 center3 outerColor3 "
             "innerColor3 midpoint3 softness3 shape3 numSides3 "
             "flashesCombine edgesStyle scratchFreq gaps hairsAmt "
             "hairsPersist dustDensity grainSize seed "
             "maskLayer maskUse blurMask invertMask "
             "flashSpeed scratchAmt dustAmt grainAmt burnAmount warmth "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("flash1 flash2 flash3 leader writing edges scratches "
                "hairsStains dust grainOn size1 stretch1 rotation1 "
                "brightness1 center1 outerColor1 innerColor1 midpoint1 "
                "softness1 shape1 size2 stretch2 rotation2 brightness2 "
                "center2 outerColor2 innerColor2 midpoint2 softness2 "
                "shape2 numSides2 size3 stretch3 rotation3 brightness3 "
                "center3 outerColor3 innerColor3 midpoint3 softness3 "
                "shape3 numSides3 flashesCombine edgesStyle scratchFreq "
                "gaps hairsAmt hairsPersist dustDensity grainSize seed "
                "maskLayer maskUse blurMask invertMask")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec3 sx4_flash(vec2 q_uv, float q_size, float q_stretch, float q_rot,
               float q_bright, vec2 q_center, vec3 q_outer,
               vec3 q_inner, float q_mid, float q_soft, float q_shape,
               float q_sides) {
    vec2 q_d = (q_uv - sx4_sap(q_center)) * vec2(sx4_aspect(), 1.0);
    q_d = fx_rot(q_d, q_rot);
    q_d.x /= max(q_stretch, 0.05);
    float q_r = length(q_d) / max(q_size * 0.55, 0.01);
    if (q_shape > 0.5) {
        float q_ang = atan(q_d.y, q_d.x);
        float q_seg = 6.2831853 / max(q_sides, 3.0);
        q_r *= cos(q_seg * 0.5)
             / max(cos(mod(q_ang, q_seg) - q_seg * 0.5), 0.2);
    }
    float q_k = pow(clamp(1.0 - q_r, 0.0, 1.0),
                    max(q_soft, 0.05));
    vec3 q_col = mix(q_outer, q_inner,
                     smoothstep(q_mid - 0.35, q_mid + 0.35, q_k));
    return q_col * q_k * q_bright;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec3 q_rgb = fx_straight(q_c).rgb;
    vec3 q_flash = vec3(0.0);
    if (flash1 > 0.5)
        q_flash += sx4_flash(q_uv, size1, stretch1, rotation1,
                             brightness1, center1, outerColor1.rgb,
                             innerColor1.rgb, midpoint1, softness1,
                             shape1, 6.0);
    if (flash2 > 0.5)
        q_flash += sx4_flash(q_uv, size2, stretch2, rotation2,
                             brightness2, center2, outerColor2.rgb,
                             innerColor2.rgb, midpoint2, softness2,
                             shape2, float(numSides2));
    if (flash3 > 0.5)
        q_flash += sx4_flash(q_uv, size3, stretch3, rotation3,
                             brightness3, center3, outerColor3.rgb,
                             innerColor3.rgb, midpoint3, softness3,
                             shape3, float(numSides3));
    q_flash *= 0.45;
    int q_cm = int(floor(flashesCombine + 0.5));
    if (q_cm == 0) q_rgb = mix(q_rgb, q_flash,
                               clamp(fx_luma(q_flash), 0.0, 1.0));
    else if (q_cm == 2) q_rgb = 1.0 - (1.0 - clamp(q_rgb, 0.0, 1.0))
                                     * (1.0 - clamp(q_flash, 0.0, 1.0));
    else if (q_cm == 3) q_rgb *= 1.0 + q_flash;
    else if (q_cm == 4) q_rgb = fx_blend(q_rgb, q_rgb + q_flash, 4.0);
    else q_rgb += q_flash;
    if (dust > 0.5 && dustDensity > 0.5) {
        vec2 q_cell = floor(q_uv * vec2(sx4_aspect(), 1.0)
                            * sqrt(dustDensity) * 2.0);
        float q_h = sx4_hash(q_cell.x * 17.3 + q_cell.y * 31.7
                             + floor(aurea.time.y) * 0.61 + seed * 91.0);
        if (q_h > 0.93) q_rgb += vec3(0.35) * (q_h - 0.93) * 14.0;
    }
    if (grainOn > 0.5) {
        vec2 q_gp = floor(q_uv * aurea.region.zw / max(grainSize, 0.25));
        q_rgb += (fx_hash(q_gp + floor(aurea.time.y) * 7.7) - 0.5) * 0.08;
    }
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return q_out;
}
""")
    return orig


def fix_flashbulbs(d, m):
    # Documented set added (style, vary, count/randomness, size rel,
    # gamma, hold/decay, bg brightness, combine, matte input) and wired
    # as generated flashes with frame trails over the core. Brightness /
    # Flash Size defaults keep core units (documented 5 / 1).
    set_default(m, "seed", 0.1)
    param(m, "affectAlpha")["max"] = 4.0
    new = [F("flashStyle", "Flash Style", 0.0, 0.0, 20.0),
           F("varyBrightness", "Vary Brightness", 0.2, 0.0, 1.0),
           I("flashes", "Flashes", 2, 0, 64),
           F("flashRandomness", "Flash Randomness", 0.5, 0.0, 1.0),
           PT("flashSizeRel", "Flash Size Rel", [1.0, 1.0]),
           F("flashGamma", "Flash Gamma", 1.0, 0.1, 4.0),
           I("holdFrames", "Hold Frames", 1, 0, 24),
           F("flashDecayRate", "Flash Decay Rate", 0.1, 0.0, 1.0),
           F("bgBrightness", "Bg Brightness", 1.0, 0.0, 4.0),
           E("combine", "Combine",
             ["Screen", "Add", "Flashes Only"], 1),
           L("matteLayer", "Matte"),
           B("invertMatte", "Invert Matte", False),
           E("matteUse", "Matte Use", ["Luma", "Alpha"], 0),
           B("flipVertically", "Flip Vertically", False),
           OPACITY()] + CROP()
    order = ("flashStyle brightness varyBrightness flashes flashRandomness "
             "flashSize flashSizeRel flashGamma holdFrames flashDecayRate "
             "bgBrightness combine seed affectAlpha opacityMode matteLayer "
             "invertMatte matteUse flipVertically "
             "flashColor frequency decay spikes spikeAngle spikeLength "
             "haloAmt threshold jitter areaX areaY areaCenter bgDim "
             "colorVar sizeVar additive glowAmt coreSize falloff speed "
             "showMode").split() + CROP_IDS + FIN
    original = ("flashStyle brightness varyBrightness flashes "
                "flashRandomness flashSize flashSizeRel flashGamma "
                "holdFrames flashDecayRate bgBrightness combine seed "
                "affectAlpha opacityMode matteLayer invertMatte matteUse "
                "flipVertically")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec3 sx4_flashes(vec2 q_uv, float q_frame) {
    vec3 q_sum = vec3(0.0);
    int q_n = int(min(flashes, 24.0));
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_id = float(q_i) * 17.31 + seed * 517.0 + q_frame * 7.77;
        if (sx4_hash(q_id * 1.91) < flashRandomness * 0.6) continue;
        vec2 q_pos = vec2(sx4_hash(q_id * 2.33), sx4_hash(q_id * 3.71));
        if (flipVertically > 0.5) q_pos.y = 1.0 - q_pos.y;
        if (matteLayer_connected) {
            vec4 q_m = textureLod(matteLayer,
                                  aurea_layer_uv(q_pos), 0.0);
            float q_mv = matteUse < 0.5 ? fx_luma(q_m.rgb) : q_m.a;
            if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
            if (q_mv < 0.25) continue;
        }
        vec2 q_d = (q_uv - q_pos) * vec2(sx4_aspect(), 1.0);
        q_d /= max(flashSizeRel, vec2(0.05));
        float q_r = length(q_d) / max(flashSize, 0.01);
        float q_style = mod(floor(flashStyle + 0.5), 4.0);
        float q_ang = atan(q_d.y, q_d.x);
        float q_spikes = 1.0 + 0.6 * pow(abs(cos(q_ang
            * (2.0 + q_style * 2.0))), 8.0) * exp(-q_r * 1.5);
        float q_k = pow(exp(-q_r * q_r * 2.2) * q_spikes,
                        1.0 / max(flashGamma, 0.1));
        float q_br = brightness
                   * (1.0 - varyBrightness * sx4_hash(q_id * 5.13));
        q_sum += flashColor.rgb * q_k * q_br * 0.55;
    }
    return q_sum;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec3 q_fl = sx4_flashes(q_uv, floor(aurea.time.y));
    int q_hold = int(min(holdFrames, 6.0));
    for (int q_h = 1; q_h <= 6; ++q_h) {
        if (q_h > q_hold) break;
        q_fl += sx4_flashes(q_uv, floor(aurea.time.y) - float(q_h))
              * pow(flashDecayRate, float(q_h)) * 2.0;
    }
    vec3 q_bg = fx_straight(fx_src(q_uv)).rgb * bgBrightness;
    vec3 q_core = fx_straight(q_c).rgb;
    vec3 q_rgb = mix(q_core, q_bg, 0.35);
    int q_cm = int(floor(combine + 0.5));
    if (q_cm == 0)
        q_rgb = 1.0 - (1.0 - clamp(q_rgb, 0.0, 1.0))
                    * (1.0 - clamp(q_fl, 0.0, 1.0));
    else if (q_cm == 2) q_rgb = q_fl;
    else q_rgb += q_fl;
    float q_a = q_cm == 2
        ? clamp(fx_luma(q_fl) * affectAlpha, 0.0, 1.0)
        : clamp(q_c.a + fx_luma(q_fl) * affectAlpha * 0.5, 0.0, 1.0);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_a, q_a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


def fix_flicker(d, m):
    # Documented temporal set added and wired (smooth random luma/colour,
    # wave with per-channel phase, channel amps). No matte/opacity in
    # the original. Core Amount default lowered so the documented block
    # is primary (presets keep their values).
    set_default(m, "seed", 0.123)
    set_default(m, "amount", 0.1)
    new = [F("amplitude", "Amplitude", 0.2, 0.0, 4.0),
           F("randLumaAmp", "Rand Luma Amp", 1.0, 0.0, 4.0),
           F("randColorAmp", "Rand Color Amp", 0.0, 0.0, 4.0),
           F("randFreq", "Rand Freq", 30.0, 0.0, 200.0),
           F("waveAmp", "Wave Amp", 0.0, 0.0, 4.0),
           F("waveFreq", "Wave Freq", 5.0, 0.0, 60.0),
           F("waveRPhase", "Wave R Phase", 0.0, -10.0, 10.0),
           F("waveGPhase", "Wave G Phase", 0.0, -10.0, 10.0),
           F("waveBPhase", "Wave B Phase", 0.0, -10.0, 10.0),
           F("redAmp", "Red Amp", 1.0, 0.0, 4.0),
           F("greenAmp", "Green Amp", 1.0, 0.0, 4.0),
           F("blueAmp", "Blue Amp", 1.0, 0.0, 4.0),
           F("brightness", "Brightness", 1.0, 0.0, 4.0)] + CROP()
    order = ("amplitude randLumaAmp randColorAmp randFreq waveAmp waveFreq "
             "waveRPhase waveGPhase waveBPhase redAmp greenAmp blueAmp "
             "brightness seed "
             "amount speed noiseAmt sineAmt sineFreq colorAmt flickerColor "
             "dropoutAmt dropoutDark gammaAdj contrastAdj satBoost mode "
             "spatialAmt spatialScale baseBright invertPhase smoothAmt "
             "holdFrames maskLayer maskUse blurMask invertMask "
             "mixAmt").split() + CROP_IDS + FIN
    original = ("amplitude randLumaAmp randColorAmp randFreq waveAmp "
                "waveFreq waveRPhase waveGPhase waveBPhase redAmp "
                "greenAmp blueAmp brightness seed")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
float sx4_smooth_rand(float q_t, float q_seed) {
    float q_i = floor(q_t);
    float q_f = fract(q_t);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(sx4_hash(q_i + q_seed * 131.0),
               sx4_hash(q_i + 1.0 + q_seed * 131.0), q_u) * 2.0 - 1.0;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    float q_t = aurea.time.x;
    float q_luma_f = sx4_smooth_rand(q_t * randFreq, seed) * randLumaAmp;
    vec3 q_color_f = vec3(
        sx4_smooth_rand(q_t * randFreq, seed + 0.11),
        sx4_smooth_rand(q_t * randFreq, seed + 0.23),
        sx4_smooth_rand(q_t * randFreq, seed + 0.37)) * randColorAmp;
    vec3 q_wave = vec3(
        sin(q_t * waveFreq * 6.2831853 + waveRPhase * 6.2831853),
        sin(q_t * waveFreq * 6.2831853 + waveGPhase * 6.2831853),
        sin(q_t * waveFreq * 6.2831853 + waveBPhase * 6.2831853))
        * waveAmp;
    vec3 q_flick = (q_luma_f + q_color_f + q_wave)
                 * vec3(redAmp, greenAmp, blueAmp) * amplitude;
    vec3 q_rgb = fx_straight(q_c).rgb
               * max(1.0 + q_flick, vec3(0.0)) * brightness;
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return q_out;
}
""")
    return orig


def fix_glare(d, m):
    # Documented set added (style library approximated by own style
    # families; rays num/length/thickness, threshold blur, size/rel
    # height/rotate, from-alpha, under-source, source opacity, matte
    # type, expand borders) and wired over the glow core.
    set_default(m, "brightness", 1.0)
    set_default(m, "threshold", 0.8)
    param(m, "affectAlpha")["max"] = 4.0
    new = [F("glareStyle", "Style", 0.0, 0.0, 20.0),
           B("convolve", "Convolve", False),
           C("scaleColors", "Scale Colors", "#FFFFFF"),
           F("saturation", "Saturation", 1.0, -2.0, 8.0),
           F("hueShift", "Hue Shift", 0.0, -1.0, 1.0),
           F("thresholdBlur", "Threshold Blur", 0.0896, 0.0, 2.0),
           F("glareSize", "Size", 0.8, 0.0, 4.0),
           F("relHeight", "Rel Height", 1.0, 0.0, 4.0),
           AN("rotate", "Rotate", 0),
           F("raysNumScale", "Rays Num Scale", 1.0, 0.0, 4.0),
           F("raysLength", "Rays Length", 1.0, 0.0, 4.0),
           F("raysThickness", "Rays Thickness", 1.0, 0.0, 4.0),
           F("blurGlare", "Blur Glare", 0.0, 0.0, 2.0),
           E("glareRes", "Glare Res", ["Full", "Half", "Quarter"], 0),
           F("glareFromAlpha", "Glare From Alpha", 0.0, 0.0, 1.0),
           F("glareUnderSource", "Glare Under Source", 0.0, 0.0, 1.0),
           F("sourceOpacity", "Source Opacity", 1.0, 0.0, 1.0),
           B("invertMatte", "Invert Matte", False),
           E("matteType", "Matte Type", ["Luma", "Color", "Alpha"], 0),
           B("expandBorders", "Expand Borders", False),
           OPACITY()] + CROP()
    order = ("glareStyle convolve brightness scaleColors saturation "
             "hueShift threshold threshAdd thresholdBlur glareSize "
             "relHeight rotate raysNumScale raysLength raysThickness "
             "blurGlare glareRes affectAlpha glareFromAlpha "
             "glareUnderSource sourceOpacity bgBrightness bgLayer "
             "matteLayer invertMatte matteType expandBorders opacityMode "
             "glowColor glowWidth widthX widthY widthRed widthGreen "
             "widthBlue softness combine glowUnder showMode rayLength "
             "rayCount rayAngle raySharp haloSize haloBright rainbow "
             "centerGlow falloff twinkle twinkleSpeed").split() + \
        CROP_IDS + FIN
    original = ("glareStyle convolve brightness scaleColors saturation "
                "hueShift threshold threshAdd thresholdBlur glareSize "
                "relHeight rotate raysNumScale raysLength raysThickness "
                "blurGlare glareRes affectAlpha glareFromAlpha "
                "glareUnderSource sourceOpacity bgBrightness bgLayer "
                "matteLayer invertMatte matteType expandBorders "
                "opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec3 sx4_bright_at(vec2 q_uv) {
    vec4 q_b = fx_blur_src(q_uv,
                           thresholdBlur * aurea.region.w * 0.5, 16);
    vec3 q_rgb = fx_straight(q_b).rgb;
    float q_k = smoothstep(threshold, threshold + 0.25,
                           fx_luma(q_rgb + threshAdd.rgb));
    vec3 q_col = mix(q_rgb, vec3(q_b.a), glareFromAlpha);
    if (matteLayer_connected) {
        vec4 q_m = textureLod(matteLayer, aurea_layer_uv(q_uv), 0.0);
        vec3 q_mv = matteType < 0.5 ? vec3(fx_luma(q_m.rgb))
                  : matteType < 1.5 ? q_m.rgb : vec3(q_m.a);
        if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
        q_col *= q_mv;
    }
    return q_col * q_k;
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    float q_grid = glareRes < 0.5 ? 1.0 : glareRes < 1.5 ? 2.0 : 4.0;
    vec2 q_suv = q_grid > 1.0
        ? (floor(q_uv * aurea.region.zw / q_grid) + 0.5)
          * q_grid / aurea.region.zw
        : q_uv;
    float q_style = mod(floor(glareStyle + 0.5), 4.0);
    float q_rays = (2.0 + q_style * 2.0) * max(raysNumScale, 0.0);
    vec3 q_glare = sx4_bright_at(q_suv) * 0.6;
    float q_len = glareSize * raysLength * 0.35;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (float(q_i) >= q_rays) break;
        float q_ang = rotate + float(q_i) * 3.14159265
                    / max(q_rays, 1.0);
        vec2 q_dir = vec2(cos(q_ang) / sx4_aspect(),
                          sin(q_ang) * max(relHeight, 0.05));
        for (int q_j = 1; q_j <= 4; ++q_j) {
            float q_t = float(q_j) / 4.0;
            float q_w = exp(-q_t * 2.5 / max(raysThickness, 0.05));
            q_glare += sx4_bright_at(q_suv + q_dir * q_len * q_t)
                     * q_w * 0.35;
            q_glare += sx4_bright_at(q_suv - q_dir * q_len * q_t)
                     * q_w * 0.35;
        }
    }
    if (convolve > 0.5 || blurGlare > 0.001) {
        vec3 q_soft = fx_straight(fx_blur_src(
            q_uv, (0.05 + blurGlare) * aurea.region.w * 0.5, 16)).rgb;
        float q_k = smoothstep(threshold, threshold + 0.25,
                               fx_luma(q_soft));
        q_glare = mix(q_glare, q_soft * q_k, 0.5);
    }
    // Rainbow fringe for style families 1 and 3 (own approximation).
    if (q_style == 1.0 || q_style == 3.0)
        q_glare = sx4_hue(q_glare, length(q_uv - 0.5) * 0.35);
    q_glare = sx4_sat(q_glare, saturation);
    q_glare = sx4_hue(q_glare, hueShift) * scaleColors.rgb * brightness;
    vec3 q_src = fx_straight(fx_src(q_uv)).rgb;
    vec3 q_core = fx_straight(q_c).rgb;
    vec3 q_rgb = mix(q_core, q_src, sourceOpacity * 0.35);
    if (bgLayer_connected) {
        vec3 q_bg = fx_straight(textureLod(
            bgLayer, aurea_layer_uv(q_uv), 0.0)).rgb * bgBrightness;
        q_rgb = mix(q_rgb, q_bg, 0.3);
    }
    q_rgb += q_glare * (1.0 - glareUnderSource * fx_src(q_uv).a) * 0.8;
    if (expandBorders < 0.5 && fx_inlayer(q_uv) < 0.5)
        q_rgb = q_core;
    float q_a = clamp(q_c.a + fx_luma(q_glare) * affectAlpha * 0.4,
                      0.0, 1.0);
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_a, q_a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


STAMP_STYLES = ["None", "Plaster", "Garage Floor", "Speckles",
                "Paint Spray", "Paint Splatters", "Hairline Cracks",
                "Tile Cracks", "Pavement Cracks", "Hairs", "Scratches",
                "Frost", "Glass Cracks", "Clouds", "Smoke", "Splotches",
                "Corrosion", "Watercolor Drops", "Dust", "Stains",
                "Flecks", "Circles", "Geometric Lines", "Liquid Lino",
                "Geometric Star Map", "Moon Dust", "Starfield Spray",
                "Spray Paint Stars", "Spray Paint", "Splatter And Spray",
                "Hand Painted", "Ink Drops", "Large Sponges",
                "Paper Sponges", "Decaying Damask", "Stylized Blooms",
                "Oil Paint Floral"]


def fix_grunge(d, m):
    # Documented stamp-collection system (~90 controls, texture stamps);
    # budget allows master + frame/blink + three stamp collections
    # (style/density/colours/brightness/opacity/size/vary) + emboss/
    # combine/opacity, wired as procedural stamp layers over the core.
    # Omitted: stamp/frame centre+Mocha, fade softness, blink
    # coherence/speed, vary-brightness, vary stamp3, shake, blur
    # grunge, scale background, flip, crop-to-matte (see notes).
    m["category"] = "Sapphire Render"
    set_default(m, "seed", 0.123)
    new = [F("stampDensity", "Stamp Density", 500.0, 0.0, 5000.0),
           F("stampSize", "Stamp Size", 1.0, 0.0, 4.0),
           F("stampOpacity", "Stamp Opacity", 0.8, 0.0, 1.0),
           F("stampBrightness", "Stamp Brightness", 1.0, 0.0, 4.0),
           F("blinkAmount", "Blink Amount", 0.0, 0.0, 1.0),
           F("frameAmount", "Frame Amount", 0.35, 0.0, 1.0),
           F("frameSoftness", "Frame Softness", 0.5, 0.0, 1.0),
           F("frameRadius", "Frame Radius", 1.0, 0.0, 4.0),
           F("frameRelHeight", "Frame Rel Height", 0.75, 0.1, 4.0),
           B("invertFrame", "Invert Frame", False)]
    for n, style, dens, c1, c2 in (
            (1, 2, 1.0, "#030303", "#4D4D4D"),
            (2, 4, 0.5, "#1A0000", "#331A0D"),
            (3, 0, 0.5, "#000000", "#404040")):
        new += [E(f"stamp{n}Style", f"Stamp{n} Style", STAMP_STYLES,
                  style),
                F(f"stamp{n}RelDensity", f"Stamp{n} Rel Density", dens,
                  0.0, 4.0),
                C(f"stamp{n}Color1", f"Stamp{n} Color1", c1),
                C(f"stamp{n}Color2", f"Stamp{n} Color2", c2),
                F(f"stamp{n}RelBright", f"Stamp{n} Rel Brightness", 1.0,
                  0.0, 4.0),
                F(f"stamp{n}RelOpacity", f"Stamp{n} Rel Opacity", 1.0,
                  0.0, 4.0),
                F(f"stamp{n}RelSize", f"Stamp{n} Rel Size", 1.0, 0.0, 4.0),
                ] + ([] if n == 3 else [
                F(f"varyStamp{n}Opacity", f"Vary Stamp{n} Opacity", 0.75,
                  0.0, 1.0),
                F(f"varyStamp{n}Size", f"Vary Stamp{n} Size", 0.5, 0.0,
                  1.0)])
    new += [F("embossScale", "Emboss Bumps Scale", 0.15, 0.0, 2.0),
            F("embossAngle", "Emboss Light Angle", 135.0, -360.0, 360.0),
            E("combine", "Combine",
              ["Grunge Only", "Comp", "Mult", "Add", "Screen",
               "Difference", "Subtract", "Overlay", "Hard Light",
               "Soft Light", "Color Dodge", "Color Burn", "Darken",
               "Lighten", "Exclusion", "Linear Dodge", "Linear Burn",
               "Linear Light"], 1),
            OPACITY()] + CROP()
    order = ("stampDensity stampSize stampOpacity stampBrightness "
             "blinkAmount frameAmount "
             "frameSoftness frameRadius frameRelHeight invertFrame "
             "stamp1Style stamp1RelDensity stamp1Color1 stamp1Color2 "
             "stamp1RelBright stamp1RelOpacity stamp1RelSize "
             "varyStamp1Opacity varyStamp1Size "
             "stamp2Style stamp2RelDensity stamp2Color1 stamp2Color2 "
             "stamp2RelBright stamp2RelOpacity stamp2RelSize "
             "varyStamp2Opacity varyStamp2Size "
             "stamp3Style stamp3RelDensity stamp3Color1 stamp3Color2 "
             "stamp3RelBright stamp3RelOpacity stamp3RelSize "
             "embossScale embossAngle combine seed maskLayer maskUse "
             "blurMask invertMask opacityMode "
             "amount scale contrastAdj satLoss stainColor stainAmt "
             "scratchAmt dirtAmt edgeDirt grainAmt roughness octaves "
             "warpAmt brightnessAdj fadeAmt blendStyle crackAmt rustAmt "
             "rustColor animSpeed mixAmt").split() + CROP_IDS + FIN
    original = ("stampDensity stampSize stampOpacity stampBrightness "
                "blinkAmount frameAmount "
                "frameSoftness frameRadius frameRelHeight invertFrame "
                "stamp1Style stamp1RelDensity stamp1Color1 stamp1Color2 "
                "stamp1RelBright stamp1RelOpacity stamp1RelSize "
                "varyStamp1Opacity varyStamp1Size stamp2Style "
                "stamp2RelDensity stamp2Color1 stamp2Color2 "
                "stamp2RelBright stamp2RelOpacity stamp2RelSize "
                "varyStamp2Opacity varyStamp2Size stamp3Style "
                "stamp3RelDensity stamp3Color1 stamp3Color2 "
                "stamp3RelBright stamp3RelOpacity stamp3RelSize "
                "embossScale embossAngle "
                "combine seed maskLayer maskUse blurMask invertMask "
                "opacityMode")
    orig = finish(m, new, order, original)
    wrap(d, m, r"""
vec4 sx4_stamp_layer(vec2 q_uv, float q_style, float q_rel_dens,
                     vec3 q_c1, vec3 q_c2, float q_rel_bright,
                     float q_rel_opacity, float q_rel_size,
                     float q_vary_opacity, float q_vary_size,
                     float q_layer_seed) {
    if (q_style < 0.5) return vec4(0.0);
    float q_family = mod(q_style, 6.0);
    float q_freq = sqrt(max(stampDensity * q_rel_dens, 0.0)) * 0.55
                 / max(stampSize * q_rel_size, 0.05);
    vec2 q_p = q_uv * vec2(sx4_aspect(), 1.0) * q_freq
             + q_layer_seed * 37.0 + seed * 91.0;
    vec2 q_cell = floor(q_p);
    vec2 q_f = fract(q_p) - 0.5;
    float q_h = fx_hash(q_cell + q_layer_seed);
    vec2 q_off = (fx_hash2(q_cell + q_layer_seed * 3.1) - 0.5) * 0.6;
    float q_sz = 0.32 * (1.0 + (sx4_hash(q_h * 91.0) - 0.5)
                               * 2.0 * q_vary_size);
    float q_d = length(q_f - q_off) / max(q_sz, 0.01);
    float q_pat;
    if (q_family < 0.5) {          // speckle / dust / flecks
        q_pat = 1.0 - smoothstep(0.4, 1.0, q_d);
    } else if (q_family < 1.5) {   // spray / clouds / smoke
        q_pat = fx_fbm(q_p * 2.7 + q_layer_seed, 4);
        q_pat = smoothstep(0.42, 0.85, q_pat);
    } else if (q_family < 2.5) {   // cracks / scratches / hairs
        float q_line = abs(fract(q_p.x * 1.7 + fx_noise(q_p * 1.3)
                                 * 2.0) - 0.5);
        q_pat = 1.0 - smoothstep(0.0, 0.09, q_line);
    } else if (q_family < 3.5) {   // splotches / stains / corrosion
        q_pat = fx_fbm(q_p * 1.4 + q_layer_seed * 5.0, 4);
        q_pat = smoothstep(0.5, 0.78, q_pat) * (1.0 - q_d * 0.4);
    } else if (q_family < 4.5) {   // circles / geometric
        q_pat = 1.0 - smoothstep(0.75, 0.95, abs(q_d - 0.55) * 2.2);
    } else {                       // plaster / floor / sponge texture
        q_pat = fx_fbm(q_p * 3.9 + q_layer_seed * 7.0, 4);
        q_pat = smoothstep(0.35, 0.9, q_pat);
    }
    float q_op = q_pat * stampOpacity * q_rel_opacity
               * (1.0 - q_vary_opacity * sx4_hash(q_h * 57.0));
    vec3 q_col = mix(q_c1, q_c2, q_pat)
               * stampBrightness * q_rel_bright;
    return vec4(q_col, clamp(q_op, 0.0, 1.0));
}
vec4 sx4_wrap(vec4 q_c, vec2 q_uv) {
    vec4 q_s1 = sx4_stamp_layer(q_uv, stamp1Style, stamp1RelDensity,
        stamp1Color1.rgb, stamp1Color2.rgb, stamp1RelBright,
        stamp1RelOpacity, stamp1RelSize, varyStamp1Opacity,
        varyStamp1Size, 1.0);
    vec4 q_s2 = sx4_stamp_layer(q_uv, stamp2Style, stamp2RelDensity,
        stamp2Color1.rgb, stamp2Color2.rgb, stamp2RelBright,
        stamp2RelOpacity, stamp2RelSize, varyStamp2Opacity,
        varyStamp2Size, 2.0);
    vec4 q_s3 = sx4_stamp_layer(q_uv, stamp3Style, stamp3RelDensity,
        stamp3Color1.rgb, stamp3Color2.rgb, stamp3RelBright,
        stamp3RelOpacity, stamp3RelSize, 0.75, 0.5, 3.0);
    vec3 q_grunge = q_s1.rgb;
    float q_ga = q_s1.a;
    q_grunge = mix(q_grunge, q_s2.rgb, q_s2.a);
    q_ga = q_ga + q_s2.a * (1.0 - q_ga);
    q_grunge = mix(q_grunge, q_s3.rgb, q_s3.a);
    q_ga = q_ga + q_s3.a * (1.0 - q_ga);
    // Frame falloff + blink.
    vec2 q_fd = (q_uv - 0.5) * vec2(sx4_aspect(), 1.0);
    q_fd.y /= max(frameRelHeight, 0.1);
    float q_frame = smoothstep(frameRadius * 0.55,
                               frameRadius * 0.55
                               + max(frameSoftness, 0.01),
                               length(q_fd));
    if (invertFrame > 0.5) q_frame = 1.0 - q_frame;
    q_ga *= mix(1.0, q_frame, frameAmount);
    q_ga *= 1.0 - blinkAmount * 0.7
          * (0.5 + 0.5 * sin(aurea.time.x * 6.0 * 6.2831853));
    // Emboss lighting from grunge alpha gradient approximation.
    float q_emb = embossScale
        * sin(atan(q_fd.y, q_fd.x) - radians(embossAngle))
        * q_ga;
    q_grunge *= 1.0 + q_emb;
    vec3 q_core = fx_straight(q_c).rgb;
    vec3 q_src = fx_straight(fx_src(q_uv)).rgb;
    vec3 q_base = mix(q_core, q_src, 0.3);
    int q_cm = int(floor(combine + 0.5));
    vec3 q_rgb;
    if (q_cm == 0) q_rgb = q_grunge;
    else if (q_cm == 1) q_rgb = mix(q_base, q_grunge, clamp(q_ga, 0.0, 1.0));
    else {
        float q_mode = q_cm == 2 ? 2.0 : q_cm == 3 ? 1.0
                     : q_cm == 4 ? 3.0 : q_cm == 5 ? 9.0
                     : q_cm == 6 ? 11.0 : q_cm == 7 ? 4.0
                     : q_cm == 8 ? 6.0 : q_cm == 9 ? 5.0
                     : q_cm == 13 ? 7.0 : q_cm == 14 ? 8.0
                     : q_cm == 15 ? 10.0 : 0.0;
        vec3 q_blended = q_mode < 0.5
            ? mix(q_base, q_grunge, clamp(q_ga, 0.0, 1.0))
            : fx_blend(q_base, q_grunge, q_mode);
        q_rgb = mix(q_base, q_blended, clamp(q_ga + 0.25, 0.0, 1.0));
    }
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
    return sx4_opacity(q_out, opacityMode);
}
""")
    return orig


FIXERS = {
    "wipe-pixelate": fix_wipe_pixelate,
    "wipe-stripes": fix_wipe_stripes,
    "z-blur": fix_z_blur,
    "zap": fix_zap,
    "autopaint": fix_autopaint,
    "beauty": fix_beauty,
    "blur-motion": fix_blur_motion,
    "bokeh-lights": fix_bokeh_lights,
    "crosshatch": fix_crosshatch,
    "drop-shadow": fix_drop_shadow,
    "edge-aware-blur": fix_edge_aware_blur,
    "edge-detect": fix_edge_detect,
    "etching": fix_etching,
    "film-burn": fix_film_burn,
    "flashbulbs": fix_flashbulbs,
    "flicker": fix_flicker,
    "glare": fix_glare,
    "grunge": fix_grunge,
}

# Original ids are recomputed by the fixers; cache for AEP generation on
# idempotent re-runs by re-deriving from a dry manifest copy is complex,
# so store them in a module-level dict filled during main().
ORIGINALS = {}


def unit_scale(p):
    label = p["label"]
    if p["id"] == "percent":
        return "%", 0.01
    if "(%)" in label or label.endswith("%"):
        return "%", 1
    if "(px)" in label:
        return "px", 1
    if p["type"] == "angle" or "(deg" in label:
        return "deg", 1
    if "(s)" in label:
        return "s", 1
    return None, 1


def main():
    # On idempotent re-runs (already v5.0.0) reuse the original/extension
    # flags from the previously written AEP mapping.
    prev_path = ROOT / "docs/aep/sapphire_part4.json"
    if prev_path.exists():
        for entry in json.loads(prev_path.read_text(encoding="utf-8")):
            ORIGINALS.setdefault(
                entry["slug"],
                {p["id"] for p in entry["params"] if not p["extension"]}
                - set(V3_ORIGINAL))
    mapping = []
    for grp, slug in TARGETS:
        d = ROOT / "claude-src" / grp / slug
        m = load(d)
        if m.get("version") != "5.0.0":
            ORIGINALS[slug] = FIXERS[slug](d, m)
            save(d, m)
        name, n = transform(d)
        assert 80 <= n <= 160, (slug, n)
        m = load(d)
        assert len(m["presets"]) == 14 and all(p["set"]
                                               for p in m["presets"])
        original = ORIGINALS.get(slug, set())
        params = []
        seq = 0
        for p in m["params"]:
            ext = p["id"] not in original and p["id"] not in V3_ORIGINAL
            unit, scale = unit_scale(p)
            if ext:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": unit,
                               "scale": scale, "extension": True})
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
    out = ROOT / "docs/aep/sapphire_part4.json"
    out.write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
