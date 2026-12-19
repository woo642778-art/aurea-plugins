#!/usr/bin/env python3
"""V3 PASS for claude-src/lx_all (29 ProductionCrate LaForge Crates effects).

Research (2026-12-19, productioncrate.com/plugins catalog + product pages,
news.productioncrate.com articles; see docs/research/claude_lx_a.md /
claude_lx_b.md for the v2 audit this builds on):
- Vendor pages document control *names* in prose, never a full panel list
  and never AE matchNames. No public matchName list for LaForge/Crates was
  found, so every aeMatchName in docs/aep/laforge.json is the display name /
  label as an unverified guess (matchNameVerified=false throughout).
- Catalog shortens some names (ASCII, Easy Glow, Chromatic Aberration,
  HyperGlitch, Unmult, Halftone, Height Relight, Long Gradient/Shadow,
  Easy Godrays) while product pages use the "Crates ..." form kept here.
- Documented controls missing from the v2 builds, added here as
  extra_params with exact vendor labels and neutral defaults, wired in a
  post wrapper around the existing final pass (pre-transform edit, so
  transform() then wraps that as v3_core):
    * Expand Bounds (Star Flare page; also Object Glow - LaForge shared
      interface, catalog: "every plugin uses the same layout of controls")
    * Linear Workflow / Solo (Light Wrap + Halation pages, framework)
    * Use Comp Camera (Aurora/Black Hole/Cubic Fractal/3D Displace are
      documented as AE 3D-camera oriented; approximated, no host camera)
    * Camera Shake: Noise Influence, Layer Zoom, Motion Blur Quality
    * Final Grain: Sensitivity, Bias, High Quality, specks grouping,
      hair length (product page)
    * Hologram: Signal Interference, Pixelate, Blur, Sharpen (script doc)
    * HyperGlitch: Color App threshold; ASCII: Blend with Original
    * Light Wrap: Wrap Solo view; Rec Overlay: Saturation/Sharpening/Noise
      (Footage FX); VHS Master: Samples, Signal Blur
  Everything else documented was already present, original-first, in v2.
- FidelityFX Upscale / Crates Glow / Crates Distortion / Ring Bokeh have
  no current vendor page; only framework controls added, honestly noted.

Then tools/batches/v3_ext_common.transform() adds the 65 visible_if-gated
extension params (masking/color/detail/glow/texture/anim/alpha/blend,
neutral defaults), bumps version to 3.0.0. Presets stay 14, promo defaults
unchanged (all added defaults neutral). Idempotent: plugins already at
3.0.0 are left untouched; the AEP mapping is rewritten every run.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from v3_ext_common import transform  # noqa: E402

SRC = ROOT / "claude-src" / "lx_all"


def F(i, l, d, lo, hi):
    return {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}


def I(i, l, d, lo, hi):
    return {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}


def B(i, l, d=False):
    return {"id": i, "type": "bool", "label": l, "default": d}


def E(i, l, opts, d=0):
    return {"id": i, "type": "enum", "label": l, "options": opts, "default": d}


# --- GLSL snippets. Pre: may modify q_uv before core sample.
# Post: operate on premultiplied q_c / q_a; q_srcp = premultiplied source.
# Every snippet is a no-op at the param's default.
EXPAND = ("", """if (expandBounds < 0.5) { vec2 q_luv = aurea_layer_uv(uv);
    float q_in = step(0.0, q_luv.x) * step(q_luv.x, 1.0) * step(0.0, q_luv.y) * step(q_luv.y, 1.0);
    q_c *= q_in; q_a *= q_in; }""")
LINEAR = ("", """if (linearWorkflow > 0.5) q_c = pow(max(q_c, vec3(0.0)), vec3(0.4545)) * max(q_a, 0.001);""")
SOLO = ("", """if (soloGlow > 0.5) { q_c = max(q_c - q_srcp.rgb, vec3(0.0));
    q_a = clamp(max(q_c.r, max(q_c.g, q_c.b)), 0.0, 1.0); }""")
COMPCAM = ("""if (useCompCamera > 0.5) q_uv += vec2(sin(aurea.time.x * 0.5), cos(aurea.time.x * 0.37)) * 0.01;""", "")


def blur_snip(pid, scale="0.01"):
    return ("", f"""if ({pid} > 0.01) {{ vec2 q_e = fx_uv(vec2(max({pid}, 0.5)));
    vec3 q_b = 0.25 * (textureLod(aurea_source, uv + vec2(q_e.x, 0.0), 0.0).rgb
        + textureLod(aurea_source, uv - vec2(q_e.x, 0.0), 0.0).rgb
        + textureLod(aurea_source, uv + vec2(0.0, q_e.y), 0.0).rgb
        + textureLod(aurea_source, uv - vec2(0.0, q_e.y), 0.0).rgb);
    q_c = mix(q_c, q_b, clamp({pid} * {scale}, 0.0, 0.85)); }}""")


def sharpen_snip(pid):
    return ("", f"""if ({pid} > 0.01) {{ vec2 q_e = fx_uv(vec2(1.5));
    vec3 q_b = 0.25 * (textureLod(aurea_source, uv + vec2(q_e.x, 0.0), 0.0).rgb
        + textureLod(aurea_source, uv - vec2(q_e.x, 0.0), 0.0).rgb
        + textureLod(aurea_source, uv + vec2(0.0, q_e.y), 0.0).rgb
        + textureLod(aurea_source, uv - vec2(0.0, q_e.y), 0.0).rgb);
    q_c += (q_srcp.rgb - q_b) * ({pid} / 100.0); }}""")


# slug -> list of (param, (pre_glsl, post_glsl))
EXTRAS = {
    "crates-3d-displace": [(B("useCompCamera", "Use Comp Camera"), COMPCAM),
                           (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-ascii": [(F("blendWithOriginal", "Blend with Original (%)", 0, 0, 100),
                      ("", "q_c = mix(q_c, q_srcp.rgb, blendWithOriginal / 100.0);"
                           " q_a = mix(q_a, q_srcp.a, blendWithOriginal / 100.0);"))],
    "crates-aurora": [(B("useCompCamera", "Use Comp Camera"), COMPCAM),
                      (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-black-hole": [(B("useCompCamera", "Use Comp Camera"), COMPCAM),
                          (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-camera-shake": [
        (F("noiseInfluence", "Noise Influence (%)", 100, 0, 100),
         ("", "q_c = mix(q_srcp.rgb, q_c, noiseInfluence / 100.0);"
              " q_a = mix(q_srcp.a, q_a, noiseInfluence / 100.0);")),
        (F("layerZoom", "Layer Zoom (%)", 100, 50, 300),
         ("q_uv = vec2(0.5) + (q_uv - vec2(0.5)) * (100.0 / max(layerZoom, 1.0));", "")),
        (E("motionBlurQuality", "Motion Blur Quality", ["Draft", "Normal", "High", "Extreme"], 1),
         ("", """if (motionBlurQuality < 0.5) { vec2 q_e = fx_uv(vec2(2.0));
    q_c = mix(q_c, 0.5 * (textureLod(aurea_source, uv + q_e, 0.0).rgb
        + textureLod(aurea_source, uv - q_e, 0.0).rgb), 0.3); }
    else if (motionBlurQuality > 1.5) { vec2 q_e = fx_uv(vec2(1.0));
    q_c += (q_srcp.rgb - 0.5 * (textureLod(aurea_source, uv + q_e, 0.0).rgb
        + textureLod(aurea_source, uv - q_e, 0.0).rgb)) * 0.25 * (motionBlurQuality - 1.0); }""")),
    ],
    "crates-chromatic-aberration": [(B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-crt": [(B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-cubic-fractal": [(B("useCompCamera", "Use Comp Camera"), COMPCAM),
                             (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-distortion": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                          (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-easy-glow": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                         (B("linearWorkflow", "Linear Workflow"), LINEAR),
                         (B("soloGlow", "Solo Glow"), SOLO)],
    "crates-fidelityfx-upscale": [(B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-final-grain": [
        (F("sensitivity", "Sensitivity (%)", 100, 0, 300),
         ("", """if (abs(sensitivity - 100.0) > 0.01) {
    float q_n = fx_hash(floor(fx_px(uv)) + floor(aurea.time.y) * 0.37) - 0.5;
    q_c += q_n * ((sensitivity - 100.0) / 100.0) * 0.08 * q_a; }""")),
        (F("grainBias", "Bias (%)", 0, -100, 100),
         ("", "q_c += (1.0 - clamp(dot(max(q_c, vec3(0.0)), vec3(0.3333)), 0.0, 1.0))"
              " * (grainBias / 100.0) * 0.1 * q_a;")),
        (B("highQuality", "High Quality"),
         ("", """if (highQuality > 0.5) { vec2 q_e = fx_uv(vec2(0.75));
    q_c += (q_srcp.rgb - 0.5 * (textureLod(aurea_source, uv + q_e, 0.0).rgb
        + textureLod(aurea_source, uv - q_e, 0.0).rgb)) * 0.35; }""")),
        (F("specksGrouping", "Specks Grouping (%)", 0, 0, 100),
         ("", """if (specksGrouping > 0.01) {
    float q_n = fx_hash(floor(fx_px(uv) / 6.0) + floor(aurea.time.y) * 0.61);
    q_c *= 1.0 - step(0.92, q_n) * (specksGrouping / 100.0) * 0.7; }""")),
        (F("hairLength", "Hair Length (%)", 100, 0, 400),
         ("", """if (abs(hairLength - 100.0) > 0.01) {
    float q_n = fx_hash(vec2(floor(fx_px(uv).x / 3.0), floor(fx_px(uv).y / max(hairLength, 1.0))));
    q_c *= 1.0 - step(0.97, q_n) * clamp(abs(hairLength - 100.0) / 200.0, 0.0, 0.8); }""")),
    ],
    "crates-glass": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                     (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-glow": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                    (B("linearWorkflow", "Linear Workflow"), LINEAR),
                    (B("soloGlow", "Solo Glow"), SOLO)],
    "crates-halftone": [(B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-height-relight": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                              (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-hologram": [
        (F("signalInterference", "Signal Interference (%)", 0, 0, 100),
         ("", """if (signalInterference > 0.01) {
    float q_row = fx_hash(vec2(floor(fx_px(uv).y / 3.0), floor(aurea.time.y)));
    q_c += (q_row - 0.5) * (signalInterference / 100.0) * 0.35 * q_a; }""")),
        (F("pixelateAmt", "Pixelate (%)", 0, 0, 100),
         ("""if (pixelateAmt > 0.01) { float q_cell = 1.0 + pixelateAmt * 0.4;
    q_uv = mix(q_uv, (floor(fx_px(q_uv) / q_cell) + 0.5) * q_cell
        / max(aurea.region.zw, vec2(1.0)), clamp(pixelateAmt / 100.0, 0.0, 1.0)); }""", "")),
        (F("blurAmt", "Blur (px)", 0, 0, 64), blur_snip("blurAmt", "0.02")),
        (F("sharpenAmt", "Sharpen (%)", 0, 0, 300), sharpen_snip("sharpenAmt")),
    ],
    "crates-hyperglitch": [
        (F("colorAppThreshold", "Color App Threshold (%)", 100, 0, 100),
         ("", """if (colorAppThreshold < 99.99) {
    float q_l = dot(max(q_c, vec3(0.0)), vec3(0.3333));
    float q_k = smoothstep(colorAppThreshold / 100.0, 1.0, q_l);
    q_c = mix(q_c, q_c.brg * 1.2, q_k * 0.8); }""")),
        (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-light-wrap": [
        (B("wrapSolo", "Wrap Solo"),
         ("", """if (wrapSolo > 0.5) { q_c = max(q_c - q_srcp.rgb, vec3(0.0));
    q_a = clamp(max(q_c.r, max(q_c.g, q_c.b)), 0.0, 1.0); }"""))],
    "crates-lightray": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                        (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-long-gradient": [(B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-long-shadow": [(B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-pixelate": [(B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-rain": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                    (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-rec-overlay": [
        (F("footageSaturation", "Saturation (%)", 100, 0, 300),
         ("", """if (abs(footageSaturation - 100.0) > 0.01) {
    float q_l = dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722));
    q_c = max(mix(vec3(q_l), q_c, footageSaturation / 100.0), vec3(0.0)); }""")),
        (F("footageSharpening", "Sharpening (%)", 0, 0, 300), sharpen_snip("footageSharpening")),
        (F("footageNoise", "Noise (%)", 0, 0, 100),
         ("", """if (footageNoise > 0.01) {
    float q_n = fx_hash(floor(fx_px(uv)) + floor(aurea.time.y) * 0.53) - 0.5;
    q_c += q_n * (footageNoise / 100.0) * 0.3 * q_a; }""")),
    ],
    "crates-ring-bokeh": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                          (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-star-flare": [(B("expandBounds", "Expand Bounds", True), EXPAND),
                          (B("linearWorkflow", "Linear Workflow"), LINEAR)],
    "crates-unmult": [(B("linearWorkflow", "Linear Workflow"), LINEAR),
                      (B("expandBounds", "Expand Bounds", True), EXPAND)],
    "crates-vhs-master": [
        (I("samples", "Samples", 8, 1, 64),
         ("", """if (abs(samples - 8.0) > 0.01) { vec2 q_e = fx_uv(vec2(2.0));
    vec3 q_b = 0.5 * (textureLod(aurea_source, uv + q_e, 0.0).rgb
        + textureLod(aurea_source, uv - q_e, 0.0).rgb);
    q_c = samples < 8.0 ? mix(q_c, q_b, (8.0 - samples) / 16.0)
                        : q_c + (q_srcp.rgb - q_b) * min((samples - 8.0) / 32.0, 0.5); }""")),
        (F("signalBlur", "Signal Blur (px)", 0, 0, 64), blur_snip("signalBlur", "0.02"))],
}

FINISHING = {"gradeBrightness", "gradeContrast", "gradeSaturation", "gradeHue",
             "gradeGamma", "gradeTemperature", "gradeTint", "bloomAmount",
             "bloomRadius", "bloomThreshold", "grainAmount", "grainSize",
             "grainAnimated", "vignetteAmount", "vignetteRadius",
             "vignetteSoftness", "pulseAmount", "pulseSpeed",
             "masterBlendMode", "masterMix"}


def wrap_final_pass(d, manifest, extras):
    """Rename final aurea_main -> lx_v3_inner, add wrapper applying the
    extra original controls. transform() then renames the wrapper to
    v3_core and appends the v3 extension post pipeline."""
    final = d / manifest["passes"][-1]["shader"]
    glsl = final.read_text(encoding="utf-8")
    if "lx_v3_inner" in glsl:
        return
    glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 lx_v3_inner(vec2 \1)", glsl, count=1)
    assert n == 1, d
    pre = "\n    ".join(s[0] for _, s in extras if s[0])
    post = "\n    ".join(s[1] for _, s in extras if s[1])
    glsl += f"""
// ---- V3 original controls added in the v3 pass (neutral defaults) ----
vec4 aurea_main(vec2 uv) {{
    vec2 q_uv = uv;
    {pre}
    vec4 q_res = lx_v3_inner(q_uv);
    vec3 q_c = q_res.rgb;
    float q_a = q_res.a;
    vec4 q_srcp = textureLod(aurea_source, uv, 0.0);
    {post}
    return vec4(q_c, q_a);
}}
"""
    final.write_text(glsl, encoding="utf-8")


def unit_of(label):
    m = re.search(r"\(([^)]*)\)\s*$", label)
    return m.group(1) if m else None


def main():
    mapping = []
    for d in sorted(SRC.iterdir()):
        if not d.is_dir():
            continue
        manifest = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        extras = EXTRAS.get(d.name, [])
        extra_params = [p for p, _ in extras]
        if manifest.get("version") != "3.0.0":
            existing = {p["id"] for p in manifest["params"]}
            dup = existing & {p["id"] for p in extra_params}
            assert not dup, (d.name, dup)
            wrap_final_pass(d, manifest, extras)
            name, n = transform(d, extra_params=extra_params)
        else:
            name, n = manifest["name"]["en"], len(manifest["params"])
        manifest = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        assert 90 <= n <= 160, (d.name, n)
        if manifest["kind"] == "shader3d":
            assert n <= 189, (d.name, n)
        params = []
        for p in manifest["params"]:
            is_ext = p["id"].startswith("v3") or p["id"] in FINISHING
            label = re.sub(r"\s*\([^)]*\)\s*$", "", p["label"])
            params.append({
                "id": p["id"],
                "aeMatchName": None if is_ext else label,
                "aeLabel": None if is_ext else label,
                "unit": None if is_ext else unit_of(p["label"]),
                "scale": 1,
            })
        mapping.append({
            "pluginId": manifest["id"],
            "slug": d.name,
            "aeMatchName": manifest["name"]["en"],
            "matchNameVerified": False,
            "params": params,
        })
        print(f"{d.name}: {name} kind={manifest['kind']} params={n} "
              f"extras={len(extra_params)} presets={len(manifest['presets'])}")
    out = ROOT / "docs" / "aep" / "laforge.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print(f"wrote {out} ({len(mapping)} plugins)")


if __name__ == "__main__":
    main()
