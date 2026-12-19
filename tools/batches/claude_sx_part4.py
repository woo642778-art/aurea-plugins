#!/usr/bin/env python3
"""Rebuild Sapphire part 4: Cartoon/Sketch/HalfTone/HalfToneColor/
KaleidoPolar/Grain/FilmEffect/DigitalDamage/DistortChroma.
Original controls first (Boris FX docs), own maths, finishing() last."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import F, I, B, E, C, P, A, L, finishing, write_plugin, BLEND_OPTS, QUALITY_OPTS, EDGE_OPTS

# finishing params are consumed inside sx_finish() (common block); name them
# in the final pass so the unused-param guard sees the dependency.
FIN = ("// finishing via sx_finish: finBrightness finContrast finSaturation "
       "finHue finGamma finTemp finTint finFade finGrain finGrainSize "
       "finVignette finVigSoft finBlend finOpacity\n")

# ---------------------------------------------------------------- Cartoon
cartoon_params = [
    F("edgeWidth", "Edge Width", 0.02, 0.0, 0.2),
    F("edgeStrength", "Edge Strength", 2.0, 0.0, 8.0),
    F("edgeThreshold", "Edge Threshold", 0.1, 0.0, 1.0),
    C("edgeColor", "Edge Color", "#000000"),
    F("suppressSmall", "Suppress Small Edges", 0.5, 0.0, 4.0),
    F("edgeSharpen", "Edge Sharpen", 0.0, 0.0, 4.0),
    F("smoothAmt", "Smooth", 0.1, 0.0, 0.5),
    F("posterizeAmt", "Posterize Amount", 0.35, 0.0, 1.0),
    F("posterizeSmooth", "Posterize Smooth", 0.1, 0.0, 1.0),
    F("posterizePhase", "Posterize Phase", 0.0, -2.0, 2.0),
    F("saturation", "Saturation", 1.15, 0.0, 4.0),
    F("scaleLights", "Scale Lights", 1.0, 0.0, 4.0),
    C("tintLights", "Tint Lights", "#FFFFFF"),
    C("tintDarks", "Tint Darks", "#000000"),
    F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    # deep section
    F("bilateralRange", "Smooth: Edge Preserve", 0.18, 0.01, 1.0),
    F("smoothMix", "Smooth: Mix (%)", 100.0, 0.0, 100.0),
    F("detailAmt", "Detail Back (%)", 8.0, 0.0, 100.0),
    F("flatAmt", "Flat Colour (%)", 35.0, 0.0, 100.0),
    F("posterizeGamma", "Posterize Gamma", 1.0, 0.2, 3.0),
    F("edgeSoft", "Edge Softness", 0.35, 0.0, 2.0),
    F("edgeOpacity", "Edge Opacity (%)", 100.0, 0.0, 100.0),
    F("edgeFromSource", "Edge Colour From Source (%)", 0.0, 0.0, 100.0),
    F("edgeDarken", "Edge Darken Source (%)", 60.0, 0.0, 100.0),
    F("edgeGlow", "Edge Halo (%)", 0.0, 0.0, 100.0),
    C("haloColor", "Edge Halo Colour", "#FFFFFF"),
    F("edgeShiftX", "Edge Shift X (px)", 0.0, -32.0, 32.0),
    F("edgeShiftY", "Edge Shift Y (px)", 0.0, -32.0, 32.0),
    F("inkTexture", "Ink Texture (%)", 0.0, 0.0, 100.0),
    F("paperGrain", "Paper Grain (%)", 0.0, 0.0, 100.0),
    F("seed", "Seed", 0.0, 0.0, 100.0),
    B("alphaEdges", "Outline Alpha Edge", True),
    E("viewMode", "Show", ["Result", "Edges Only", "Smoothed Only", "Posterize Only"], 0),
    E("quality", "Quality", QUALITY_OPTS, 1),
    A("colorHue", "Colour Hue Shift (deg)", 0),
    F("shadowLift", "Shadow Lift", 0.0, -0.5, 0.5),
    F("highlightRoll", "Highlight Roll-off (%)", 20.0, 0.0, 100.0),
] + finishing()

cartoon_p1 = r"""
vec4 aurea_main(vec2 uv) {
    // Edge-preserving (bilateral) smoothing of the colour areas.
    vec4 center = fx_src(uv);
    float minDim = min(aurea.region.z, aurea.region.w);
    float radius = smoothAmt * minDim * 0.5;
    if (radius < 0.6) return center;
    int taps = sx_taps(quality);
    vec3 cStraight = fx_straight(center).rgb;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * sqrt(t) * radius;
        vec4 s = fx_src(uv + fx_uv(off));
        vec3 d = fx_straight(s).rgb - cStraight;
        float rangeW = exp(-dot(d, d) / max(bilateralRange * bilateralRange, 1e-4));
        float w = exp(-2.2 * t) * rangeW;
        sum += s * w; wsum += w;
    }
    vec4 smoothed = sum / max(wsum, 1e-5);
    return mix(center, smoothed, smoothMix / 100.0);
}
"""

cartoon_p2 = FIN + r"""
vec3 posterize(vec3 c) {
    if (posterizeAmt < 0.001) return c;
    float levels = mix(48.0, 3.0, pow(posterizeAmt, 0.65));
    vec3 g = pow(max(c, vec3(0.0)), vec3(posterizeGamma));
    vec3 x = g * levels + posterizePhase;
    vec3 base = floor(x);
    vec3 f = fract(x);
    float soft = clamp(posterizeSmooth, 0.0, 1.0);
    vec3 stepped = base + smoothstep(0.5 - soft * 0.5, 0.5 + soft * 0.5, f);
    vec3 q = max(stepped - posterizePhase, vec3(0.0)) / levels;
    return pow(q, vec3(1.0 / max(posterizeGamma, 0.05)));
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 smoothC = fx_straight(textureLod(fxa, uv, 0.0));
    float minDim = min(aurea.region.z, aurea.region.w);
    vec2 euv = uv + fx_uv(vec2(edgeShiftX, edgeShiftY));
    float stepPx = max(edgeWidth * minDim * 0.5, 0.7);
    vec3 e = sx_edge(euv, stepPx);
    vec3 eWide = sx_edge(euv, stepPx * (1.0 + suppressSmall * 2.5));
    // Small isolated edges fade at the wider scale; keep those that persist.
    float persist = clamp(eWide.x / max(e.x, 1e-4), 0.0, 1.0);
    float suppress = mix(1.0, smoothstep(0.05, 0.75, persist),
                         clamp(suppressSmall, 0.0, 1.0));
    float mag = max(e.x * edgeStrength - edgeThreshold, 0.0) * suppress;
    float sharp = 1.0 + edgeSharpen * 2.0;
    float edge = pow(clamp(mag, 0.0, 1.0), sharp / (1.0 + edgeSoft));
    edge = smoothstep(0.0, 0.25 + edgeSoft * 0.6, edge);
    if (alphaEdges > 0.5) {
        float aEdge = abs(fx_src(euv + fx_uv(vec2(stepPx, 0.0))).a
                        - fx_src(euv - fx_uv(vec2(stepPx, 0.0))).a)
                    + abs(fx_src(euv + fx_uv(vec2(0.0, stepPx))).a
                        - fx_src(euv - fx_uv(vec2(0.0, stepPx))).a);
        edge = max(edge, clamp(aEdge * edgeStrength, 0.0, 1.0));
    }
    vec3 col = smoothC.rgb;
    col = mix(col, posterize(col), clamp(posterizeAmt * 2.2, 0.0, 1.0));
    col = mix(col, posterize(col), flatAmt / 100.0 * 0.5);
    col += (orig.rgb - smoothC.rgb) * (detailAmt / 100.0);
    col = sx_sat(col, saturation);
    col = col * scaleLights * tintLights.rgb
        + tintDarks.rgb * (1.0 - clamp(sx_lum(col) * 2.0, 0.0, 1.0))
        + offsetDarks * (1.0 - clamp(sx_lum(col) * 2.0, 0.0, 1.0));
    // Halo first (wider, weaker edge), then the ink outline.
    float halo = smoothstep(0.0, 0.9, clamp(eWide.x * edgeStrength - edgeThreshold, 0.0, 1.0));
    col = mix(col, haloColor.rgb, halo * (edgeGlow / 100.0) * (1.0 - edge));
    vec3 ink = mix(edgeColor.rgb,
                   orig.rgb * (1.0 - edgeDarken / 100.0),
                   edgeFromSource / 100.0);
    float inkTex = 1.0 - (inkTexture / 100.0) * 0.6
                 * fx_noise(fx_px(uv) * 0.35 + seed * 13.7);
    col = mix(col, ink, clamp(edge * (edgeOpacity / 100.0) * inkTex, 0.0, 1.0));
    float grain = (fx_hash(floor(fx_px(uv)) + seed * 7.1) - 0.5) * (paperGrain / 100.0) * 0.25;
    col += grain;
    if (abs(colorHue) > 0.0001) {
        vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
        hsv.x = fract(hsv.x + colorHue / 6.2831853);
        col = fx_hsv2rgb(hsv);
    }
    col += shadowLift * (1.0 - clamp(sx_lum(col) * 2.0, 0.0, 1.0));
    col = mix(col, col / (1.0 + max(col - vec3(0.75), vec3(0.0))),
              highlightRoll / 100.0);
    col = mix(col, orig.rgb, mixWithSource);
    float alpha = max(orig.a, edge * (edgeOpacity / 100.0));
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) { col = mix(vec3(1.0), ink, edge); alpha = 1.0; }
    if (vm == 2) { col = smoothC.rgb; alpha = smoothC.a; }
    if (vm == 3) { col = posterize(smoothC.rgb); alpha = smoothC.a; }
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

cartoon_presets = [
    ("Default", {}),
    ("Bold Comic Ink", {"edgeWidth": 0.045, "edgeStrength": 3.2, "posterizeAmt": 0.55, "saturation": 1.45, "smoothAmt": 0.16, "flatAmt": 60.0}),
    ("Soft Anime", {"edgeWidth": 0.012, "edgeStrength": 1.4, "edgeColor": "#2A1E2E", "smoothAmt": 0.2, "posterizeAmt": 0.22, "saturation": 1.25, "edgeSoft": 0.7}),
    ("Newsprint Mono", {"saturation": 0.0, "posterizeAmt": 0.7, "edgeStrength": 3.0, "paperGrain": 45.0, "scaleLights": 1.1}),
    ("Pop Art", {"posterizeAmt": 0.85, "posterizeSmooth": 0.02, "saturation": 2.2, "edgeWidth": 0.03, "flatAmt": 90.0, "detailAmt": 0.0}),
    ("Watercolour Wash", {"edgeStrength": 0.7, "edgeColor": "#4A3628", "edgeFromSource": 55.0, "smoothAmt": 0.3, "posterizeAmt": 0.15, "inkTexture": 50.0, "paperGrain": 35.0}),
    ("Noir Outline", {"saturation": 0.25, "edgeWidth": 0.035, "edgeStrength": 3.6, "offsetDarks": -0.18, "posterizeAmt": 0.5, "tintDarks": "#0A0A14"}),
    ("Pastel Storybook", {"saturation": 0.8, "scaleLights": 1.18, "edgeColor": "#6B4A3A", "edgeStrength": 1.1, "posterizeAmt": 0.3, "tintLights": "#FFF2E0", "paperGrain": 25.0}),
    ("Neon Edge Glow", {"edgeColor": "#00E5FF", "edgeGlow": 70.0, "haloColor": "#FF2BD6", "saturation": 1.6, "posterizeAmt": 0.45, "offsetDarks": -0.1}),
    ("Clean Vector", {"smoothAmt": 0.25, "bilateralRange": 0.1, "posterizeAmt": 0.6, "posterizeSmooth": 0.03, "edgeSharpen": 1.5, "detailAmt": 0.0, "flatAmt": 80.0}),
    ("Rough Sketch Ink", {"edgeWidth": 0.028, "inkTexture": 80.0, "paperGrain": 55.0, "edgeSoft": 0.9, "saturation": 0.6, "posterizeAmt": 0.2}),
    ("Golden Hour Toon", {"tintLights": "#FFD9A0", "tintDarks": "#2A1408", "saturation": 1.35, "edgeColor": "#331A0A", "posterizeAmt": 0.4}),
    ("Half Tone Toon Mix", {"mixWithSource": 0.45, "edgeStrength": 2.6, "posterizeAmt": 0.5, "saturation": 1.3}),
    ("Edges Only", {"viewMode": 1, "edgeWidth": 0.03, "edgeStrength": 3.0, "suppressSmall": 0.2}),
]

# ---------------------------------------------------------------- Sketch
sketch_params = [
    E("style", "Style", ["Sketch", "Bumpy Sketch"], 0),
    F("frequency", "Frequency", 50.0, 1.0, 300.0),
    F("strokeLength", "Stroke Length", 2.0, 0.0, 10.0),
    F("strokeAlign", "Stroke Align", 0.2, 0.0, 2.0),
    F("smoothColors", "Smooth Colors", 0.02, 0.0, 0.5),
    F("seed", "Seed", 0.0, 0.0, 100.0),
    I("jitterFrames", "Jitter Frames", 0, 0, 30),
    C("bgColor", "Background Color", "#CCCCCC"),
    F("lineThickness", "Line Thickness", 0.04, 0.0, 0.3),
    F("lineStrength", "Line Strength", 0.85, 0.0, 3.0),
    C("pencilColor", "Pencil Colour", "#1A1712"),
    F("shadingAmt", "Shading (%)", 55.0, 0.0, 100.0),
    F("hatchAmt", "Hatching (%)", 45.0, 0.0, 100.0),
    A("hatchAngle", "Hatch Angle (deg)", -35),
    F("crossHatch", "Cross Hatch (%)", 35.0, 0.0, 100.0),
    F("hatchWobble", "Hatch Wobble (%)", 30.0, 0.0, 100.0),
    F("edgeThreshold", "Edge Threshold", 0.06, 0.0, 1.0),
    F("edgeSoft", "Line Softness", 0.4, 0.0, 2.0),
    F("contrastPre", "Source Contrast", 1.15, 0.0, 3.0),
    F("brightnessPre", "Source Brightness", 1.0, 0.0, 3.0),
    F("colorWash", "Colour Wash (%)", 0.0, 0.0, 100.0),
    F("washSaturation", "Wash Saturation", 0.7, 0.0, 3.0),
    F("paperTexture", "Paper Texture (%)", 35.0, 0.0, 100.0),
    F("paperScale", "Paper Scale", 1.0, 0.1, 8.0),
    F("strokeBreakup", "Stroke Breakup (%)", 25.0, 0.0, 100.0),
    F("strokeDarken", "Stroke Darken (%)", 70.0, 0.0, 100.0),
    B("invertSketch", "Invert (Chalk)", False),
    F("smudge", "Smudge (%)", 15.0, 0.0, 100.0),
    F("vignetteSketch", "Paper Vignette (%)", 12.0, 0.0, 100.0),
    F("highlightProtect", "Highlight Paper (%)", 60.0, 0.0, 100.0),
    E("viewMode", "Show", ["Result", "Lines Only", "Shading Only"], 0),
    E("quality", "Quality", QUALITY_OPTS, 1),
    F("animWobble", "Boiling Lines (%)", 0.0, 0.0, 100.0),
    F("animSpeed", "Boil Speed", 1.0, 0.0, 8.0),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    B("alphaPaper", "Paper Fills Alpha", True),
] + finishing()

sketch_p1 = r"""
vec4 aurea_main(vec2 uv) {
    float minDim = min(aurea.region.z, aurea.region.w);
    vec4 blurred = fx_blur_src(uv, max(smoothColors * minDim * 0.5, 0.0), sx_taps(quality));
    vec4 s = fx_straight(blurred);
    vec3 c = max((s.rgb * brightnessPre - 0.18) * contrastPre + 0.18, vec3(0.0));
    return fx_out(vec4(c, s.a));
}
"""

sketch_p2 = FIN + r"""
float hatchLine(vec2 px, float ang, float spacing, float wobble, float phase) {
    vec2 dir = vec2(cos(ang), sin(ang));
    float w = (fx_noise(px * 0.045 + seed * 3.1 + phase) - 0.5) * wobble * spacing;
    float d = dot(px, dir) + w;
    float f = abs(fract(d / max(spacing, 0.5)) - 0.5) * 2.0;
    return 1.0 - smoothstep(0.55, 0.95, f);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 base = fx_straight(textureLod(fxa, uv, 0.0));
    float minDim = min(aurea.region.z, aurea.region.w);
    vec2 px = fx_px(uv);
    float frame = float(jitterFrames) > 0.5
        ? floor(aurea.time.y / max(float(jitterFrames), 1.0)) : 0.0;
    float boil = animWobble / 100.0;
    vec2 wob = vec2(fx_noise(px * 0.02 + floor(aurea.time.x * animSpeed * 6.0) * 7.0),
                    fx_noise(px * 0.02 + 31.0 + floor(aurea.time.x * animSpeed * 6.0) * 7.0)) - 0.5;
    vec2 euv = uv + fx_uv(wob * boil * 4.0);
    float stepPx = max(lineThickness * minDim * 0.25, 0.7);
    vec3 e = sx_edge(euv, stepPx);
    vec2 grad = e.yz;
    vec2 tangent = length(grad) > 1e-4 ? normalize(vec2(-grad.y, grad.x)) : vec2(1.0, 0.0);
    vec2 strokeDir = style > 0.5 ? normalize(grad + vec2(1e-5)) : tangent;
    strokeDir = normalize(mix(vec2(cos(hatchAngle), sin(hatchAngle)), strokeDir,
                              clamp(0.35 + strokeAlign, 0.0, 1.0)));
    // Line-integral strokes: accumulate darkness along the stroke direction.
    int taps = sx_taps(quality) / 2;
    float acc = 0.0; float wsum = 0.0;
    float lenPx = strokeLength * minDim * 0.03;
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        vec2 suv = euv + fx_uv(strokeDir * t * lenPx);
        float lum = sx_lum(fx_straight(textureLod(fxa, suv, 0.0)).rgb);
        float w = exp(-2.0 * t * t);
        acc += (1.0 - clamp(lum * 1.6, 0.0, 1.0)) * w; wsum += w;
    }
    float strokeShade = acc / max(wsum, 1e-5);
    float darkness = 1.0 - clamp(sx_lum(base.rgb) * 1.55, 0.0, 1.0);
    float shade = mix(darkness, strokeShade, 0.65);
    float spacing = max(minDim / max(frequency, 1.0), 1.5);
    float h1 = hatchLine(px, hatchAngle, spacing, hatchWobble / 100.0, frame);
    float h2 = hatchLine(px, hatchAngle + 1.5708, spacing * 1.15, hatchWobble / 100.0, frame + 9.0);
    float hatch = h1 * smoothstep(0.18, 0.75, shade)
                + h2 * (crossHatch / 100.0) * smoothstep(0.45, 0.95, shade);
    hatch = clamp(hatch, 0.0, 1.0) * (hatchAmt / 100.0);
    float line = smoothstep(edgeThreshold, edgeThreshold + 0.25 + edgeSoft * 0.5,
                            e.x * lineStrength);
    float breakup = 1.0 - (strokeBreakup / 100.0) * 0.7
                  * fx_noise(px * 0.22 + seed * 5.7 + frame * 0.31);
    float inkAmt = clamp(max(line, max(hatch, shade * (shadingAmt / 100.0)
                       * (strokeDarken / 100.0))) * breakup, 0.0, 1.0);
    inkAmt *= 1.0 - (highlightProtect / 100.0) * smoothstep(0.75, 1.0, sx_lum(base.rgb))
              * (1.0 - line);
    float paper = 1.0 - (paperTexture / 100.0) * 0.22
                * (sx_fbm(px * 0.08 * paperScale + seed, 3) - 0.5) * 2.0;
    float smudgeN = (smudge / 100.0) * 0.18 * fx_noise(px * 0.015 + seed * 9.3);
    vec3 paperCol = bgColor.rgb * paper;
    vec3 col = mix(paperCol, pencilColor.rgb, clamp(inkAmt + smudgeN, 0.0, 1.0));
    vec3 wash = sx_sat(base.rgb, washSaturation);
    col = mix(col, wash * (0.35 + 0.65 * paper), (colorWash / 100.0) * (1.0 - inkAmt * 0.75));
    if (invertSketch > 0.5) col = mix(vec3(0.06), vec3(0.92), inkAmt) * paper;
    vec2 vd = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    col *= 1.0 - (vignetteSketch / 100.0) * smoothstep(0.35, 0.85, length(vd));
    col = mix(col, orig.rgb, mixWithSource);
    float alpha = alphaPaper > 0.5 ? max(orig.a, 0.98) : orig.a;
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) { col = mix(vec3(1.0), pencilColor.rgb, line); alpha = 1.0; }
    if (vm == 2) { col = vec3(1.0 - shade); alpha = 1.0; }
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

sketch_presets = [
    ("Default", {}),
    ("Graphite Portrait", {"lineStrength": 1.1, "shadingAmt": 70.0, "hatchAmt": 30.0, "bgColor": "#E8E2D6", "paperTexture": 45.0}),
    ("Ink Crosshatch", {"pencilColor": "#0A0A0A", "hatchAmt": 85.0, "crossHatch": 80.0, "frequency": 80.0, "lineStrength": 1.3, "shadingAmt": 25.0, "bgColor": "#F4EFE2"}),
    ("Loose Gesture", {"strokeLength": 4.5, "strokeBreakup": 55.0, "lineThickness": 0.07, "hatchAmt": 15.0, "shadingAmt": 40.0, "hatchWobble": 65.0}),
    ("Bumpy Texture", {"style": 1, "lineStrength": 1.0, "shadingAmt": 65.0, "frequency": 65.0}),
    ("Colour Wash Sketch", {"colorWash": 65.0, "washSaturation": 0.9, "lineStrength": 0.9, "bgColor": "#EFE9DC"}),
    ("Chalkboard", {"invertSketch": True, "lineStrength": 1.2, "hatchAmt": 55.0, "paperTexture": 55.0}),
    ("Blueprint", {"bgColor": "#1D4E89", "pencilColor": "#EAF4FF", "lineStrength": 1.1, "hatchAmt": 35.0, "shadingAmt": 35.0}),
    ("Sepia Old Master", {"bgColor": "#E3D0AC", "pencilColor": "#4A2E18", "colorWash": 22.0, "washSaturation": 0.45, "vignetteSketch": 30.0}),
    ("Fine Pen", {"lineThickness": 0.018, "frequency": 110.0, "hatchAmt": 60.0, "crossHatch": 45.0, "strokeBreakup": 10.0, "bgColor": "#FAFAF6"}),
    ("Charcoal Smudge", {"smudge": 70.0, "shadingAmt": 85.0, "hatchAmt": 10.0, "lineThickness": 0.08, "contrastPre": 1.35}),
    ("Boiling Animation", {"animWobble": 70.0, "jitterFrames": 2, "lineStrength": 1.0, "colorWash": 30.0}),
    ("Minimal Line Art", {"shadingAmt": 0.0, "hatchAmt": 0.0, "lineStrength": 1.4, "edgeThreshold": 0.1, "bgColor": "#FFFFFF", "paperTexture": 8.0}),
    ("Dark Moody Etch", {"bgColor": "#9A958C", "shadingAmt": 90.0, "crossHatch": 70.0, "contrastPre": 1.5, "vignetteSketch": 40.0}),
]

# ---------------------------------------------------------------- Halftone
def halftone_extras():
    return [
        E("dotShape", "Dot Shape", ["Round", "Diamond", "Square", "Ellipse", "Line", "Cross"], 0),
        F("dotGain", "Dot Gain (%)", 0.0, -50.0, 100.0),
        F("gammaPre", "Source Gamma", 1.0, 0.2, 3.0),
        F("contrastPre", "Source Contrast", 1.05, 0.0, 3.0),
        F("minDot", "Min Dot (%)", 0.0, 0.0, 50.0),
        F("maxDot", "Max Dot (%)", 100.0, 10.0, 150.0),
        F("inkOpacity", "Ink Opacity (%)", 100.0, 0.0, 100.0),
        F("colorizeAmt", "Colour From Source (%)", 0.0, 0.0, 100.0),
        F("jitterDots", "Dot Jitter (%)", 0.0, 0.0, 100.0),
        F("stochastic", "Stochastic Breakup (%)", 0.0, 0.0, 100.0),
        F("edgeEnhance", "Edge Enhance (%)", 15.0, 0.0, 100.0),
        F("seed", "Seed", 0.0, 0.0, 100.0),
        F("animRotate", "Animate Angle (deg/s)", 0.0, -90.0, 90.0),
        F("animShiftX", "Animate Shift X (px/s)", 0.0, -100.0, 100.0),
        F("animShiftY", "Animate Shift Y (px/s)", 0.0, -100.0, 100.0),
        F("paperTexture", "Paper Texture (%)", 8.0, 0.0, 100.0),
        F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
        B("alphaDots", "Dots Cut Alpha", False),
        E("viewMode", "Show", ["Result", "Dot Mask", "Smoothed Source"], 0),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("thresholdBias", "Threshold Bias", 0.0, -0.5, 0.5),
        F("lumaRed", "Luma Weight Red", 0.2126, 0.0, 1.0),
        F("lumaGreen", "Luma Weight Green", 0.7152, 0.0, 1.0),
        F("lumaBlue", "Luma Weight Blue", 0.0722, 0.0, 1.0),
        F("dotOutline", "Dot Outline (%)", 0.0, 0.0, 100.0),
        C("outlineColor", "Outline Colour", "#FF2BD6"),
        F("gridLines", "Cell Grid Lines (%)", 0.0, 0.0, 100.0),
    ]

halftone_params = [
    E("dots", "Dots", ["Black", "White"], 0),
    F("dotsFreq", "Dots Frequency", 50.0, 2.0, 300.0),
    A("dotsAngle", "Dots Angle (deg)", 30),
    F("dotsRelWidth", "Dots Rel Width", 1.0, 0.1, 4.0),
    F("dotsSharpness", "Dots Sharpness", 4.0, 0.0, 20.0),
    F("dotsLighten", "Dots Lighten", 0.0, -1.0, 1.0),
    F("smoothSource", "Smooth Source", 0.02, 0.0, 0.5),
    C("color1", "Color1 (Bright)", "#FFFFFF"),
    C("color0", "Color0 (Dark)", "#000000"),
    P("dotsShift", "Dots Shift", [0.5, 0.5]),
] + halftone_extras() + finishing()

HT_HELPERS = r"""
float dotMask(vec2 cellLocal, float radius, float shape, float relW, float sharp) {
    vec2 q = cellLocal - 0.5;
    q.x /= max(relW, 0.05);
    int sh = int(floor(shape + 0.5));
    float d;
    if (sh == 1) d = (abs(q.x) + abs(q.y)) * 0.85;
    else if (sh == 2) d = max(abs(q.x), abs(q.y)) * 1.15;
    else if (sh == 3) d = length(q * vec2(1.0, 1.7));
    else if (sh == 4) d = abs(q.y) * 1.4;
    else if (sh == 5) d = min(abs(q.x), abs(q.y)) * 1.6;
    else d = length(q);
    float aa = clamp(0.9 / max(sharp, 0.05), 0.004, 0.45);
    return 1.0 - smoothstep(radius - aa, radius + aa, d);
}
vec2 cellCenterUv(vec2 cellId, float cellPx, float ang, vec2 shiftPx) {
    vec2 centerPx = fx_rot((cellId + 0.5) * cellPx, -ang) + shiftPx;
    return fx_uv(centerPx);
}
"""

halftone_p1 = r"""
vec4 aurea_main(vec2 uv) {
    float minDim = min(aurea.region.z, aurea.region.w);
    return fx_blur_src(uv, smoothSource * minDim * 0.5, sx_taps(quality));
}
"""

halftone_p2 = FIN + HT_HELPERS + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float minDim = min(aurea.region.z, aurea.region.w);
    float cellPx = max(minDim / max(dotsFreq, 1.0), 1.5);
    float ang = dotsAngle + animRotate * aurea.time.x * 0.0174533;
    vec2 shiftPx = (dotsShift - 0.5) * minDim
                 + vec2(animShiftX, animShiftY) * aurea.time.x;
    vec2 gridPx = fx_rot(fx_px(uv) - shiftPx, ang);
    vec2 cellId = floor(gridPx / cellPx);
    vec2 jitter = (fx_hash2(cellId + seed * 17.0) - 0.5) * (jitterDots / 100.0);
    vec2 local = fract(gridPx / cellPx) - jitter;
    vec2 cuv = cellCenterUv(cellId, cellPx, ang, shiftPx);
    vec4 cellCol = fx_straight(textureLod(fxa, cuv, 0.0));
    float lum = dot(cellCol.rgb, vec3(lumaRed, lumaGreen, lumaBlue))
              / max(lumaRed + lumaGreen + lumaBlue, 0.01);
    lum = pow(clamp((lum - 0.18) * contrastPre + 0.18, 0.0, 1.5), gammaPre);
    float edge = sx_edge(cuv, max(cellPx * 0.5, 1.0)).x;
    float tone = dots > 0.5 ? lum : 1.0 - lum;
    tone = clamp(tone + thresholdBias + dotsLighten * (dots > 0.5 ? 1.0 : -1.0)
               + edge * (edgeEnhance / 100.0) * 0.35, 0.0, 1.0);
    float stoch = (fx_hash(cellId * 1.7 + seed) - 0.5) * (stochastic / 100.0) * 0.6;
    float radius = sqrt(clamp(tone + stoch, 0.0, 1.0)) * 0.62
                 * (1.0 + dotGain / 100.0);
    radius = clamp(radius, minDot / 100.0 * 0.62, maxDot / 100.0 * 0.75);
    float mask = dotMask(local, radius, dotShape, dotsRelWidth, dotsSharpness)
               * (inkOpacity / 100.0);
    vec3 bright = dots > 0.5 ? color0.rgb : color1.rgb;
    vec3 dark = dots > 0.5 ? color1.rgb : color0.rgb;
    float paper = 1.0 - (paperTexture / 100.0) * 0.18
                * (fx_noise(fx_px(uv) * 0.12 + seed) - 0.5) * 2.0;
    vec3 col = mix(bright * paper, dark, mask);
    float ring = dotMask(local, radius + 0.07, dotShape, dotsRelWidth, dotsSharpness)
               * (1.0 - mask);
    col = mix(col, outlineColor.rgb, ring * (dotOutline / 100.0));
    vec2 gridD = min(local, 1.0 - local);
    float grid = 1.0 - smoothstep(0.0, 0.045, min(gridD.x, gridD.y));
    col = mix(col, outlineColor.rgb, grid * (gridLines / 100.0) * 0.7);
    col = mix(col, cellCol.rgb, (colorizeAmt / 100.0) * mask);
    col = mix(col, orig.rgb, mixWithSource);
    float alpha = alphaDots > 0.5 ? max(mask, orig.a * 0.15) : max(orig.a, 0.98);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) { col = vec3(mask); alpha = 1.0; }
    if (vm == 2) { col = fx_straight(textureLod(fxa, uv, 0.0)).rgb; alpha = orig.a; }
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

halftone_presets = [
    ("Default", {}),
    ("Comic Book", {"dotsFreq": 32.0, "colorizeAmt": 55.0, "contrastPre": 1.2, "dotGain": 12.0}),
    ("Fine Newsprint", {"dotsFreq": 110.0, "dotsAngle": 45.0, "paperTexture": 30.0, "color1": "#F2EDE0", "color0": "#181510"}),
    ("Bold Poster", {"dotsFreq": 18.0, "dotGain": 25.0, "contrastPre": 1.35, "dotsSharpness": 8.0}),
    ("White On Black", {"dots": 1, "dotsFreq": 42.0, "color1": "#FFFFFF", "color0": "#050505"}),
    ("Duotone Blue", {"color0": "#123A7A", "color1": "#E8F1FF", "dotsFreq": 45.0, "colorizeAmt": 15.0}),
    ("Diamond Screen", {"dotShape": 1, "dotsFreq": 40.0, "dotsAngle": 0.0}),
    ("Line Screen Engraving", {"dotShape": 4, "dotsFreq": 70.0, "dotsAngle": 15.0, "contrastPre": 1.25}),
    ("Retro Magenta", {"color0": "#C2187A", "color1": "#FFF3E0", "dotsFreq": 28.0, "dotGain": 15.0}),
    ("Soft Blurred Dots", {"dotsSharpness": 0.7, "smoothSource": 0.08, "dotsFreq": 38.0}),
    ("Stochastic Print", {"stochastic": 75.0, "jitterDots": 45.0, "dotsFreq": 65.0}),
    ("Animated Rotating Screen", {"animRotate": 12.0, "dotsFreq": 36.0, "colorizeAmt": 35.0}),
    ("Alpha Dot Cutout", {"alphaDots": True, "dotsFreq": 30.0, "color0": "#111111"}),
    ("Ghost Light Dots", {"dotsLighten": 0.35, "inkOpacity": 55.0, "mixWithSource": 0.35, "dotsFreq": 55.0}),
]

# ------------------------------------------------------------ HalftoneColor
htc_params = [
    E("dotsColor", "Dots Color", ["CMY", "RGB"], 0),
    F("dotsFreq", "Dots Frequency", 50.0, 2.0, 300.0),
    A("dotsAngle", "Dots Angle (deg)", 30),
    F("dotsRelWidth", "Dots Rel Width", 1.0, 0.1, 4.0),
    F("dotsSharpness", "Dots Sharpness", 4.0, 0.0, 20.0),
    F("dotsLighten", "Dots Lighten", 0.0, -1.0, 1.0),
    F("smoothSource", "Smooth Source", 0.02, 0.0, 0.5),
    F("saturation", "Saturation", 1.15, -2.0, 10.0),
    P("dotsShift", "Dots Shift", [0.5, 0.5]),
    P("shiftRed", "Shift Red", [0.5, 1.0]),
    P("shiftGreen", "Shift Green", [0.5, 0.5]),
    P("shiftBlue", "Shift Blue", [0.5, 0.0]),
    A("angleCyan", "Cyan Angle Rel (deg)", -15),
    A("angleMagenta", "Magenta Angle Rel (deg)", 45),
    A("angleYellow", "Yellow Angle Rel (deg)", -30),
    A("angleBlack", "Black Angle Rel (deg)", 15),
    F("blackPlate", "Black Plate (%)", 25.0, 0.0, 100.0),
    C("inkCyan", "Cyan Ink", "#00AEEF"),
    C("inkMagenta", "Magenta Ink", "#EC008C"),
    C("inkYellow", "Yellow Ink", "#FFF200"),
    C("paperColor", "Paper Colour", "#FFFFFF"),
    F("gainCyan", "Dot Gain Cyan (%)", 0.0, -50.0, 100.0),
    F("gainMagenta", "Dot Gain Magenta (%)", 0.0, -50.0, 100.0),
    F("gainYellow", "Dot Gain Yellow (%)", 0.0, -50.0, 100.0),
    F("misregX", "Misregistration X (px)", 0.0, -32.0, 32.0),
    F("misregY", "Misregistration Y (px)", 0.0, -32.0, 32.0),
    E("dotShape", "Dot Shape", ["Round", "Diamond", "Square", "Ellipse", "Line", "Cross"], 0),
    F("gammaPre", "Source Gamma", 1.0, 0.2, 3.0),
    F("contrastPre", "Source Contrast", 1.05, 0.0, 3.0),
    F("inkOpacity", "Ink Opacity (%)", 100.0, 0.0, 100.0),
    F("jitterDots", "Dot Jitter (%)", 0.0, 0.0, 100.0),
    F("seed", "Seed", 0.0, 0.0, 100.0),
    F("animRotate", "Animate Angle (deg/s)", 0.0, -90.0, 90.0),
    F("paperTexture", "Paper Texture (%)", 8.0, 0.0, 100.0),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    E("viewMode", "Show", ["Result", "Cyan Plate", "Magenta Plate", "Yellow Plate", "Black Plate"], 0),
    E("quality", "Quality", QUALITY_OPTS, 1),
] + finishing()

htc_p1 = halftone_p1
htc_p2 = FIN + HT_HELPERS + r"""
float plateMask(vec2 uv, float ang, vec2 shiftPx, float cellPx, int chan,
                float gain, out vec3 cellRgb) {
    vec2 gridPx = fx_rot(fx_px(uv) - shiftPx, ang);
    vec2 cellId = floor(gridPx / cellPx);
    vec2 jitter = (fx_hash2(cellId + seed * 17.0 + float(chan) * 31.0) - 0.5)
                * (jitterDots / 100.0);
    vec2 local = fract(gridPx / cellPx) - jitter;
    vec2 cuv = cellCenterUv(cellId, cellPx, ang, shiftPx);
    cellRgb = fx_straight(textureLod(fxa, cuv, 0.0)).rgb;
    vec3 c = sx_sat(cellRgb, saturation);
    c = pow(clamp((c - 0.18) * contrastPre + 0.18, 0.0, 1.5), vec3(gammaPre));
    float tone;
    if (dotsColor > 0.5) tone = chan == 0 ? c.r : (chan == 1 ? c.g : c.b);
    else tone = chan == 0 ? 1.0 - c.r : (chan == 1 ? 1.0 - c.g : 1.0 - c.b);
    tone = clamp(tone + dotsLighten * (dotsColor > 0.5 ? 1.0 : -1.0), 0.0, 1.0);
    float radius = sqrt(tone) * 0.62 * (1.0 + gain / 100.0);
    return dotMask(local, radius, dotShape, dotsRelWidth, dotsSharpness);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float minDim = min(aurea.region.z, aurea.region.w);
    float cellPx = max(minDim / max(dotsFreq, 1.0), 1.5);
    float baseAng = dotsAngle + animRotate * aurea.time.x * 0.0174533;
    vec2 shiftPx = (dotsShift - 0.5) * minDim;
    vec3 tmp;
    float mC = plateMask(uv, baseAng + angleCyan,
        shiftPx + (shiftRed - 0.5) * cellPx * 2.0 + vec2(misregX, misregY),
        cellPx, 0, gainCyan, tmp);
    float mM = plateMask(uv, baseAng + angleMagenta,
        shiftPx + (shiftGreen - 0.5) * cellPx * 2.0 - vec2(misregX, misregY) * 0.6,
        cellPx, 1, gainMagenta, tmp);
    float mY = plateMask(uv, baseAng + angleYellow,
        shiftPx + (shiftBlue - 0.5) * cellPx * 2.0 + vec2(-misregY, misregX) * 0.6,
        cellPx, 2, gainYellow, tmp);
    // Black plate from the common (min) CMY component at the classic 45 deg.
    vec2 gridK = fx_rot(fx_px(uv) - shiftPx, baseAng + angleBlack);
    vec2 cellK = floor(gridK / cellPx);
    vec2 cuvK = cellCenterUv(cellK, cellPx, baseAng + angleBlack, shiftPx);
    vec3 ck = fx_straight(textureLod(fxa, cuvK, 0.0)).rgb;
    float kTone = dotsColor > 0.5 ? 0.0
        : clamp(1.0 - max(max(ck.r, ck.g), ck.b), 0.0, 1.0) * (blackPlate / 100.0);
    float mK = dotMask(fract(gridK / cellPx), sqrt(kTone) * 0.62,
                       dotShape, dotsRelWidth, dotsSharpness);
    float ink = inkOpacity / 100.0;
    vec3 col;
    if (dotsColor > 0.5) {
        col = vec3(mC, mM, mY) * ink;
    } else {
        float paper = 1.0 - (paperTexture / 100.0) * 0.18
                    * (fx_noise(fx_px(uv) * 0.12 + seed) - 0.5) * 2.0;
        col = paperColor.rgb * paper;
        col = mix(col, col * inkCyan.rgb * 1.6, mC * ink);
        col = mix(col, col * inkMagenta.rgb * 1.6, mM * ink);
        col = mix(col, col * inkYellow.rgb * 1.6, mY * ink);
        col = mix(col, vec3(0.02), mK * ink);
    }
    col = mix(col, orig.rgb, mixWithSource);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = mix(vec3(1.0), inkCyan.rgb, mC);
    if (vm == 2) col = mix(vec3(1.0), inkMagenta.rgb, mM);
    if (vm == 3) col = mix(vec3(1.0), inkYellow.rgb, mY);
    if (vm == 4) col = vec3(1.0 - mK);
    float alpha = vm > 0 ? 1.0 : max(orig.a, 0.98);
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

htc_presets = [
    ("Default", {}),
    ("Comic CMYK", {"dotsFreq": 30.0, "saturation": 1.5, "blackPlate": 45.0, "gainCyan": 10.0, "gainMagenta": 10.0}),
    ("Fine Magazine", {"dotsFreq": 105.0, "blackPlate": 35.0, "paperColor": "#F6F1E6", "paperTexture": 22.0}),
    ("RGB LED Screen", {"dotsColor": 1, "dotsFreq": 42.0, "dotsSharpness": 7.0}),
    ("Misregistered Print", {"misregX": 5.0, "misregY": -3.0, "dotsFreq": 34.0, "saturation": 1.4}),
    ("Risograph", {"inkCyan": "#0078BF", "inkMagenta": "#FF48B0", "inkYellow": "#FFE800", "jitterDots": 35.0, "paperTexture": 45.0, "dotsFreq": 38.0, "blackPlate": 0.0}),
    ("Bold Pop CMYK", {"dotsFreq": 16.0, "saturation": 2.0, "contrastPre": 1.3, "blackPlate": 55.0}),
    ("Soft Pastel Dots", {"saturation": 0.65, "dotsLighten": 0.22, "dotsSharpness": 1.2, "paperColor": "#FFF8EE"}),
    ("Diamond Colour Screen", {"dotShape": 1, "dotsFreq": 40.0}),
    ("Single Angle Moire", {"angleCyan": 0.0, "angleMagenta": 0.0, "angleYellow": 0.0, "angleBlack": 0.0, "dotsFreq": 36.0}),
    ("Vintage Newspaper Colour", {"paperColor": "#EDE3CC", "saturation": 0.8, "dotsFreq": 70.0, "paperTexture": 40.0, "blackPlate": 50.0}),
    ("Animated Screen Spin", {"animRotate": 10.0, "dotsFreq": 34.0, "saturation": 1.35}),
    ("Heavy Ink", {"inkOpacity": 100.0, "gainCyan": 30.0, "gainMagenta": 30.0, "gainYellow": 20.0, "blackPlate": 65.0, "dotsFreq": 44.0}),
    ("Ghost CMYK Overlay", {"mixWithSource": 0.45, "inkOpacity": 65.0, "dotsFreq": 52.0}),
]

# ---------------------------------------------------------------- KaleidoPolar
kaleido_params = [
    P("center", "Center", [0.5, 0.5]),
    F("zDist", "Z Dist", 1.0, 0.05, 8.0),
    A("rotateAmt", "Rotate (deg)", 0),
    F("stretchX", "Stretch X", 1.0, 0.1, 4.0),
    F("stretchY", "Stretch Y", 1.0, 0.1, 4.0),
    F("insideShiftX", "Inside Shift X", 0.0, -2.0, 2.0),
    F("insideShiftY", "Inside Shift Y", 0.0, -2.0, 2.0),
    F("angleRepeats", "Angle Repeats", 6.0, 1.0, 64.0),
    F("kaleidoAmt", "Kaleido Amount", 1.0, 0.0, 2.0),
    B("filterOn", "Filter (Antialias)", True),
    A("insideRotate", "Inside Rotate (deg)", 0),
    F("insideZoom", "Inside Zoom", 1.0, 0.05, 8.0),
    F("radialRepeat", "Radial Repeat", 1.0, 0.1, 12.0),
    B("radialMirror", "Radial Mirror", True),
    F("spiral", "Spiral Twist", 0.0, -4.0, 4.0),
    F("centerHole", "Center Hole (%)", 0.0, 0.0, 90.0),
    F("diskRadius", "Disk Radius (%)", 100.0, 10.0, 200.0),
    F("edgeFade", "Disk Edge Fade (%)", 12.0, 0.0, 100.0),
    E("mirrorMode", "Mirror Mode", ["Fold", "Repeat", "Ping-Pong"], 0),
    P("sampleOffset", "Sample Offset", [0.5, 0.5]),
    F("chromaSplit", "Chroma Split (px)", 0.0, 0.0, 32.0),
    F("seamGlow", "Seam Glow (%)", 0.0, 0.0, 100.0),
    C("seamColor", "Seam Colour", "#FFFFFF"),
    C("bgColor", "Background Colour", "#000000"),
    F("bgOpacity", "Background Opacity (%)", 0.0, 0.0, 100.0),
    F("animRotate", "Animate Rotate (deg/s)", 0.0, -180.0, 180.0),
    F("animZoom", "Animate Zoom Pulse (%)", 0.0, 0.0, 100.0),
    F("animSpeed", "Animation Speed", 1.0, 0.0, 8.0),
    F("saturationBoost", "Saturation Boost", 1.05, 0.0, 3.0),
    F("contrastBoost", "Contrast Boost", 1.0, 0.0, 3.0),
    E("wrapMode", "Wrap", EDGE_OPTS, 3),
    E("quality", "Quality", QUALITY_OPTS, 1),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    B("showCenter", "Show Center", False),
    A("hueRotate", "Hue Rotate (deg)", 0),
    F("wedgeOffset", "Wedge Offset (deg)", 0.0, -180.0, 180.0),
    F("centerGlow", "Center Glow (%)", 0.0, 0.0, 100.0),
    C("glowColor", "Center Glow Colour", "#FFD9A0"),
] + finishing()

kaleido_glsl = FIN + r"""
vec2 kaleidoUv(vec2 uv) {
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - center) * vec2(aspect, 1.0);
    p /= max(zDist, 0.02);
    p *= vec2(1.0 / max(stretchX, 0.02), 1.0 / max(stretchY, 0.02));
    float r = length(p);
    float theta = atan(p.y, p.x) + rotateAmt + wedgeOffset * 0.0174533
                + animRotate * aurea.time.x * 0.0174533 * animSpeed
                + spiral * r * 3.14159;
    float seg = 6.2831853 / max(angleRepeats, 0.5);
    float folded = mod(theta, seg);
    int mm = int(floor(mirrorMode + 0.5));
    if (mm == 0) folded = abs(folded - seg * 0.5);
    else if (mm == 2) {
        float cyc = mod(theta, seg * 2.0);
        folded = cyc < seg ? cyc : seg * 2.0 - cyc;
    }
    float pulse = 1.0 + (animZoom / 100.0) * 0.35
                * sin(aurea.time.x * animSpeed * 2.0);
    float rr = r * radialRepeat * pulse;
    float radial = radialMirror > 0.5
        ? abs(fract(rr) * 2.0 - 1.0) : fract(rr);
    // Polar unwrap: angle across the wedge, radius down the source.
    vec2 polar = vec2(folded / seg, radial);
    polar = (polar - 0.5) / max(insideZoom, 0.02) + 0.5;
    polar = fx_rot(polar - 0.5, insideRotate) + 0.5;
    polar += vec2(insideShiftX, insideShiftY) * 0.25
           + (sampleOffset - 0.5);
    vec2 warped = center + (polar - 0.5) * vec2(1.0 / max(aspect, 0.1), 1.0) * 1.4;
    return mix(uv, warped, clamp(kaleidoAmt, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - center) * vec2(aspect, 1.0);
    float r = length(p) * 2.0;
    int taps = filterOn > 0.5 ? min(sx_taps(quality) / 4, 16) : 1;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jitter = taps > 1 ? vec2(cos(a), sin(a)) * 0.7 : vec2(0.0);
        vec2 suv = kaleidoUv(uv + fx_uv(jitter));
        suv = sx_edge_uv(suv, wrapMode);
        vec4 s = fx_straight(fx_src(suv));
        if (chromaSplit > 0.01) {
            vec2 dir = normalize(p + vec2(1e-5));
            s.r = fx_straight(fx_src(sx_edge_uv(suv + fx_uv(dir * chromaSplit), wrapMode))).r;
            s.b = fx_straight(fx_src(sx_edge_uv(suv - fx_uv(dir * chromaSplit), wrapMode))).b;
        }
        acc += s;
    }
    vec4 res = acc / float(taps);
    vec3 col = sx_sat(res.rgb, saturationBoost);
    col = max((col - 0.18) * contrastBoost + 0.18, vec3(0.0));
    float disk = smoothstep(diskRadius / 100.0,
                            diskRadius / 100.0 - max(edgeFade / 100.0, 0.001), r);
    float hole = smoothstep(centerHole / 100.0,
                            centerHole / 100.0 + 0.08, r);
    float mask = disk * hole;
    col = mix(bgColor.rgb, col, mix(1.0, mask, max(bgOpacity / 100.0, 0.001)));
    float alpha = mix(orig.a, max(res.a, bgOpacity / 100.0),
                      clamp(kaleidoAmt, 0.0, 1.0));
    alpha = mix(alpha, bgOpacity / 100.0, (1.0 - mask) * (bgOpacity / 100.0));
    // Seam lines at wedge boundaries.
    float theta = atan(p.y, p.x) + rotateAmt;
    float seg = 6.2831853 / max(angleRepeats, 0.5);
    float seamD = abs(fract(theta / seg) - 0.5) * seg * max(r, 0.05);
    float seam = (1.0 - smoothstep(0.0, 0.012, seamD)) * (seamGlow / 100.0) * mask;
    col = mix(col, seamColor.rgb, seam);
    if (showCenter > 0.5 && length(fx_px(uv - center)) < 5.0) col = vec3(1.0, 0.0, 1.0);
    if (abs(hueRotate) > 0.0001) {
        vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
        hsv.x = fract(hsv.x + hueRotate / 6.2831853);
        col = fx_hsv2rgb(hsv);
    }
    col += glowColor.rgb * (centerGlow / 100.0) * exp(-r * r * 3.5) * 0.6;
    col = mix(col, orig.rgb, mixWithSource);
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

kaleido_presets = [
    ("Default", {}),
    ("Classic Six Wedge", {"angleRepeats": 6.0, "insideZoom": 0.8, "saturationBoost": 1.2}),
    ("Mandala Twelve", {"angleRepeats": 12.0, "radialRepeat": 2.0, "seamGlow": 25.0, "saturationBoost": 1.25}),
    ("Spiral Vortex", {"spiral": 1.6, "angleRepeats": 8.0, "animRotate": 14.0}),
    ("Tight Disk", {"diskRadius": 62.0, "bgOpacity": 100.0, "bgColor": "#0A0A12", "edgeFade": 18.0, "zDist": 0.75}),
    ("Donut Ring", {"centerHole": 38.0, "bgOpacity": 100.0, "angleRepeats": 10.0, "radialRepeat": 1.6}),
    ("Stretched Ellipse", {"stretchX": 1.8, "stretchY": 0.65, "angleRepeats": 5.0}),
    ("Chromatic Mandala", {"chromaSplit": 7.0, "angleRepeats": 9.0, "saturationBoost": 1.45, "contrastBoost": 1.15}),
    ("Slow Hypnosis", {"animRotate": 22.0, "animZoom": 45.0, "angleRepeats": 7.0, "spiral": 0.7}),
    ("Repeat No Mirror", {"mirrorMode": 1, "angleRepeats": 8.0, "insideRotate": 25.0}),
    ("Macro Detail", {"insideZoom": 2.6, "zDist": 0.55, "angleRepeats": 6.0}),
    ("Wide Panorama Warp", {"zDist": 2.2, "angleRepeats": 4.0, "radialMirror": False}),
    ("Golden Seams", {"seamGlow": 75.0, "seamColor": "#FFC84A", "angleRepeats": 12.0, "contrastBoost": 1.1}),
    ("Subtle Amount", {"kaleidoAmt": 0.45, "mixWithSource": 0.25, "angleRepeats": 6.0}),
]

# ---------------------------------------------------------------- Grain
grain_params = [
    C("colorScale", "Color Scale", "#FFFFFF"),
    F("colorAmp", "Color Amplitude", 0.1, 0.0, 1.0),
    F("colorFreq", "Color Frequency", 100.0, 1.0, 600.0),
    F("redFreq", "Red Freq", 1.0, 0.0, 8.0),
    F("greenFreq", "Green Freq", 1.0, 0.0, 8.0),
    F("blueFreq", "Blue Freq", 1.0, 0.0, 8.0),
    I("colorOctaves", "Color Octaves", 2, 1, 6),
    F("bwAmp", "Bw Amplitude", 0.05, 0.0, 1.0),
    F("bwFreq", "Bw Frequency", 100.0, 1.0, 600.0),
    I("bwOctaves", "Bw Octaves", 2, 1, 6),
    F("seed", "Seed", 0.123, 0.0, 100.0),
    I("jitterFrames", "Jitter Frames", 1, 0, 30),
    F("shadowAmt", "Shadows Response", 0.55, 0.0, 3.0),
    F("midtoneAmt", "Midtones Response", 1.0, 0.0, 3.0),
    F("highlightAmt", "Highlights Response", 0.35, 0.0, 3.0),
    F("midtonePos", "Midtone Position", 0.42, 0.05, 0.95),
    F("grainSoftness", "Grain Softness (%)", 35.0, 0.0, 100.0),
    E("distribution", "Distribution", ["Gaussian", "Uniform", "Salt And Pepper"], 0),
    E("grainBlend", "Grain Blend", ["Add", "Overlay", "Soft Light", "Multiply"], 0),
    F("chromaCorr", "Colour Correlation (%)", 25.0, 0.0, 100.0),
    F("redAmp", "Red Amplitude", 0.9, 0.0, 3.0),
    F("greenAmp", "Green Amplitude", 1.0, 0.0, 3.0),
    F("blueAmp", "Blue Amplitude", 1.35, 0.0, 3.0),
    F("sizeX", "Grain Stretch X", 1.0, 0.1, 8.0),
    F("sizeY", "Grain Stretch Y", 1.0, 0.1, 8.0),
    F("alphaGrain", "Alpha Grain (%)", 0.0, 0.0, 100.0),
    B("protectAlpha", "Only Inside Alpha", True),
    F("preBlur", "Pre Blur (px)", 0.0, 0.0, 16.0),
    F("satProtect", "Saturation Protect (%)", 0.0, 0.0, 100.0),
    E("viewMode", "Show", ["Result", "Grain Only", "Response Mask"], 0),
    E("quality", "Quality", QUALITY_OPTS, 1),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    F("animSpeed", "Animation Speed", 1.0, 0.0, 8.0),
    F("clumpAmt", "Grain Clumping (%)", 20.0, 0.0, 100.0),
    F("clumpScale", "Clump Scale", 1.0, 0.1, 8.0),
    C("grainTint", "Grain Tint", "#FFFFFF"),
    F("responseGamma", "Response Gamma", 1.0, 0.2, 3.0),
    F("blackLift", "Black Lift", 0.0, -0.3, 0.3),
] + finishing()

grain_glsl = FIN + r"""
float grainNoise(vec2 p, int octaves, float soft) {
    float sharp = fx_hash(floor(p)) * 2.0 - 1.0;
    float smoothN = (sx_fbm(p, octaves) - 0.5) * 2.4;
    return mix(sharp, smoothN, soft);
}
float shaped(float n, vec2 p, float saltSeed) {
    int d = int(floor(distribution + 0.5));
    if (d == 1) return clamp(n, -1.0, 1.0);
    if (d == 2) {
        float h = fx_hash(floor(p) + saltSeed);
        return h > 0.92 ? 1.0 : (h < 0.08 ? -1.0 : n * 0.25);
    }
    // Gaussian-ish: average of the value with two shifted hashes.
    float g = n + (fx_hash(floor(p) + 13.1 + saltSeed) - 0.5)
              + (fx_hash(floor(p) + 47.7 + saltSeed) - 0.5);
    return clamp(g * 0.72, -1.2, 1.2);
}
float tonalWeight(float v) {
    float lo = mix(shadowAmt, midtoneAmt,
                   smoothstep(0.0, max(midtonePos, 0.01), v));
    float hi = mix(midtoneAmt, highlightAmt,
                   smoothstep(midtonePos, 1.0, v));
    return v < midtonePos ? lo : hi;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 base = orig.rgb;
    if (preBlur > 0.05) base = fx_straight(fx_blur_src(uv, preBlur, sx_taps(quality))).rgb;
    float minDim = min(aurea.region.z, aurea.region.w);
    float frame = float(jitterFrames) > 0.5
        ? floor(aurea.time.y * animSpeed / max(float(jitterFrames), 1.0)) : 0.0;
    vec2 px = fx_px(uv) / minDim;
    vec2 stretch = vec2(1.0 / max(sizeX, 0.05), 1.0 / max(sizeY, 0.05));
    float soft = grainSoftness / 100.0;
    float clump = 1.0 + (clumpAmt / 100.0)
        * (sx_fbm(px * 14.0 * clumpScale + seed * 3.0 + frame * 0.13, 3) - 0.5) * 2.0;
    vec2 pc = px * colorFreq * stretch + seed * 91.7 + frame * 17.31;
    float corr = chromaCorr / 100.0;
    float commonGrain = shaped(grainNoise(pc, int(floor(colorOctaves + 0.5)), soft), pc, 3.0);
    vec3 colGrain = vec3(
        shaped(grainNoise(pc * max(redFreq, 0.01) + 11.0, int(floor(colorOctaves + 0.5)), soft), pc, 5.0),
        shaped(grainNoise(pc * max(greenFreq, 0.01) + 23.0, int(floor(colorOctaves + 0.5)), soft), pc, 7.0),
        shaped(grainNoise(pc * max(blueFreq, 0.01) + 37.0, int(floor(colorOctaves + 0.5)), soft), pc, 9.0));
    colGrain = mix(colGrain, vec3(commonGrain), corr);
    colGrain *= vec3(redAmp, greenAmp, blueAmp) * colorScale.rgb;
    vec2 pb = px * bwFreq * stretch + seed * 57.3 + frame * 23.77;
    float bw = shaped(grainNoise(pb, int(floor(bwOctaves + 0.5)), soft), pb, 15.0);
    vec3 baseG = pow(clamp(base, vec3(0.0), vec3(1.0)), vec3(responseGamma));
    vec3 weights = vec3(tonalWeight(baseG.r), tonalWeight(baseG.g),
                        tonalWeight(baseG.b));
    float sat = fx_rgb2hsv(max(base, vec3(0.0))).y;
    weights *= 1.0 - (satProtect / 100.0) * sat * 0.8;
    vec3 grain = (colGrain * colorAmp + vec3(bw) * bwAmp) * weights * clump
               * grainTint.rgb;
    if (protectAlpha > 0.5) grain *= orig.a;
    vec3 col;
    int gb = int(floor(grainBlend + 0.5));
    if (gb == 1) col = fx_blend(base, clamp(base + grain * 2.2, 0.0, 1.5), 4.0);
    else if (gb == 2) col = fx_blend(base, clamp(base + grain * 2.2, 0.0, 1.5), 5.0);
    else if (gb == 3) col = base * (1.0 + grain * 2.5);
    else col = base + grain;
    float alpha = orig.a + bw * (alphaGrain / 100.0) * 0.3 * orig.a;
    col += blackLift * (1.0 - clamp(sx_lum(col) * 2.0, 0.0, 1.0));
    col = mix(col, orig.rgb, mixWithSource);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) { col = vec3(0.18) + grain * 1.6; alpha = 1.0; }
    if (vm == 2) { col = weights; alpha = 1.0; }
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

grain_presets = [
    ("Default", {}),
    ("Fine 35mm", {"colorAmp": 0.06, "bwAmp": 0.035, "colorFreq": 170.0, "bwFreq": 170.0, "grainSoftness": 45.0}),
    ("Coarse 16mm", {"colorAmp": 0.16, "bwAmp": 0.09, "colorFreq": 45.0, "bwFreq": 45.0, "clumpAmt": 55.0, "grainSoftness": 55.0}),
    ("Mono Tri-X Push", {"colorAmp": 0.0, "bwAmp": 0.14, "bwFreq": 80.0, "shadowAmt": 0.9, "highlightAmt": 0.15}),
    ("Colour Negative", {"colorAmp": 0.12, "blueAmp": 1.7, "redAmp": 0.75, "chromaCorr": 10.0}),
    ("Shadow Grain Only", {"shadowAmt": 1.8, "midtoneAmt": 0.35, "highlightAmt": 0.0, "colorAmp": 0.14}),
    ("Highlight Sparkle", {"highlightAmt": 1.9, "shadowAmt": 0.1, "midtoneAmt": 0.4, "distribution": 2}),
    ("Salt And Pepper", {"distribution": 2, "colorAmp": 0.05, "bwAmp": 0.12, "grainSoftness": 5.0}),
    ("Soft Overlay Grain", {"grainBlend": 1, "colorAmp": 0.18, "bwAmp": 0.1, "grainSoftness": 65.0}),
    ("Frozen Grain", {"jitterFrames": 0, "colorAmp": 0.11}),
    ("Slow Boil Grain", {"jitterFrames": 4, "animSpeed": 0.6, "colorAmp": 0.12}),
    ("Stretched Anamorphic", {"sizeX": 2.6, "sizeY": 0.7, "colorAmp": 0.1, "bwAmp": 0.06}),
    ("Blue Channel Heavy", {"blueAmp": 2.4, "blueFreq": 0.6, "redAmp": 0.5, "greenAmp": 0.7}),
    ("Grain Only Plate", {"viewMode": 1, "colorAmp": 0.16, "bwAmp": 0.08}),
]

# ---------------------------------------------------------------- FilmEffect
NEG_FILMS = ["None", "Kodak 5245", "Kodak 5246", "Kodak 5248", "Kodak 5274",
             "Kodak 5277", "Kodak 5279", "Kodak 5284", "Kodak 5289",
             "Kodak 5293", "Kodak 5298", "K SFX200T", "Kodak 5217", "Kodak 5218"]
PRINT_FILMS = ["None", "Kodak 2383", "Kodak 2393", "Kodak 2395",
               "Kodak 5386", "Kodak 5285 Rev", "Kodak 7270 Rev"]
film_params = [
    E("negFilm", "Neg Film", NEG_FILMS, 1),
    E("printFilm", "Print Film", PRINT_FILMS, 1),
    F("blurInput", "Blur Input", 0.0, 0.0, 0.3),
    F("scaleCC", "Scale CC", 1.0, 0.0, 5.0),
    F("inputGamma", "Input Gamma", 2.2, 0.1, 10.0),
    F("outputGamma", "Output Gamma", 2.2, 0.1, 10.0),
    F("negExposure", "Neg Exposure (stops)", 0.0, -4.0, 4.0),
    F("printExposure", "Print Exposure (stops)", 0.0, -4.0, 4.0),
    F("printRed", "Print Lights Red", 25.0, 0.0, 50.0),
    F("printGreen", "Print Lights Green", 25.0, 0.0, 50.0),
    F("printBlue", "Print Lights Blue", 25.0, 0.0, 50.0),
    F("scaleBrights", "Scale Brights", 1.0, 0.0, 4.0),
    F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
    F("glowBrightness", "Glow Brightness", 0.12, 0.0, 2.0),
    F("glowSoftFocus", "Glow Soft Focus", 0.08, 0.0, 1.0),
    F("glowWidth", "Glow Width", 0.224, 0.0, 1.0),
    F("glowWidthRed", "Glow Width Red", 1.0, 0.0, 4.0),
    F("glowWidthGreen", "Glow Width Green", 1.0, 0.0, 4.0),
    F("glowWidthBlue", "Glow Width Blue", 1.15, 0.0, 4.0),
    F("grainAmp", "Grain Amp", 1.0, 0.0, 5.0),
    F("grainAmpRed", "Grain Amp Red", 0.9, 0.0, 4.0),
    F("grainAmpGreen", "Grain Amp Green", 1.0, 0.0, 4.0),
    F("grainAmpBlue", "Grain Amp Blue", 1.6, 0.0, 4.0),
    F("grainAmpDarks", "Grain Amp Darks", 0.2, 0.0, 2.0),
    F("grainAmpBrights", "Grain Amp Brights", 0.0, 0.0, 2.0),
    F("midtoneRed", "Midtone Pos Red", 0.5, 0.0, 1.0),
    F("midtoneGreen", "Midtone Pos Green", 0.5, 0.0, 1.0),
    F("midtoneBlue", "Midtone Pos Blue", 0.5, 0.0, 1.0),
    F("grainBlur", "Grain Blur", 0.35, 0.0, 4.0),
    F("grainBlurRed", "Grain Blur Red", 1.0, 0.0, 4.0),
    F("grainBlurGreen", "Grain Blur Green", 0.9, 0.0, 4.0),
    F("grainBlurBlue", "Grain Blur Blue", 1.2, 0.0, 4.0),
    B("grainMono", "Grain Mono", False),
    E("grainHold", "Grain Hold", ["Field", "Frame", "3:2 Stutter"], 1),
    F("grainSeed", "Grain Seed", 0.123, 0.0, 100.0),
    F("halation", "Halation (%)", 18.0, 0.0, 100.0),
    C("halationColor", "Halation Colour", "#FF5A2A"),
    F("filmSaturation", "Film Saturation", 1.05, 0.0, 3.0),
    F("gateWeave", "Gate Weave (px)", 0.4, 0.0, 8.0),
    F("flicker", "Exposure Flicker (%)", 1.5, 0.0, 30.0),
    F("dustAmt", "Dust (%)", 0.0, 0.0, 100.0),
    F("scratchAmt", "Scratches (%)", 0.0, 0.0, 100.0),
    F("vignetteFilm", "Lens Vignette (%)", 10.0, 0.0, 100.0),
    E("quality", "Quality", QUALITY_OPTS, 1),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
] + finishing()

film_p1 = r"""
vec4 aurea_main(vec2 uv) {
    float minDim = min(aurea.region.z, aurea.region.w);
    float frame = aurea.time.y;
    vec2 weave = vec2(fx_noise(vec2(frame * 0.37, 3.1)),
                      fx_noise(vec2(9.7, frame * 0.41))) - 0.5;
    vec2 wuv = uv + fx_uv(weave * gateWeave * 2.0);
    float radius = max(glowWidth * minDim * 0.16, blurInput * minDim * 0.5);
    vec4 blurred = fx_blur_src(wuv, radius, sx_taps(quality));
    return blurred;
}
"""

film_p2 = FIN + r"""
// Own stock model: contrast, saturation, warmth, grain scale, toe lift.
vec4 negStock(float idx) {
    int i = int(floor(idx + 0.5));
    if (i == 0) return vec4(1.0, 1.0, 0.0, 0.0);
    if (i == 1) return vec4(1.08, 1.05, 0.04, 0.45);   // 5245 50D fine
    if (i == 2) return vec4(1.22, 1.12, 0.05, 0.65);   // 5246 250D contrast
    if (i == 3) return vec4(1.1, 1.04, -0.03, 0.5);    // 5248 100T
    if (i == 4) return vec4(1.14, 1.08, -0.04, 0.7);   // 5274 200T
    if (i == 5) return vec4(1.02, 1.0, -0.04, 0.9);    // 5277 320T low con
    if (i == 6) return vec4(1.16, 1.06, -0.05, 1.25);  // 5279 500T grainy
    if (i == 7) return vec4(1.0, 0.96, -0.04, 1.05);   // 5284 Expression
    if (i == 8) return vec4(1.12, 1.02, -0.05, 1.6);   // 5289 800T
    if (i == 9) return vec4(1.03, 1.0, -0.03, 0.85);   // 5293
    if (i == 10) return vec4(1.18, 1.08, -0.05, 1.3);  // 5298
    if (i == 11) return vec4(1.1, 1.02, -0.02, 0.95);  // SFX200T
    if (i == 12) return vec4(1.12, 1.07, -0.04, 0.6);   // 5217 Vision2 200T
    return vec4(1.15, 1.08, -0.04, 0.8);               // 5218 Vision2 500T
}
vec4 printStock(float idx) {
    int i = int(floor(idx + 0.5));
    if (i == 0) return vec4(1.0, 1.0, 0.0, 0.0);
    if (i == 1) return vec4(1.28, 1.14, 0.02, 0.35);   // 2383 rich blacks
    if (i == 2) return vec4(1.38, 1.22, 0.02, 0.55);   // 2393 Premier
    if (i == 3) return vec4(1.08, 1.02, 0.0, 0.4);     // 2395 teleprint
    if (i == 4) return vec4(1.2, 1.1, 0.03, 0.5);      // 5386
    if (i == 5) return vec4(1.42, 1.3, 0.06, 1.1);     // 5285 reversal
    return vec4(1.45, 1.25, 0.08, 0.9);                // 7270 Kodachrome-ish
}
vec3 filmic(vec3 c, float contrast) {
    // Toe + shoulder S-curve in display-referred space.
    vec3 x = clamp(c, 0.0, 1.6);
    vec3 s = x * x * (3.0 - 2.0 * clamp(x, 0.0, 1.0));
    return mix(x, s, clamp((contrast - 0.7) * 0.9, 0.0, 0.85));
}
float grainChan(vec2 px, float blurRel, float frame, float off) {
    float cell = 1.0 + grainBlur * blurRel * 2.2;
    vec2 p = px / cell + off + grainSeed * 71.0 + frame * 19.19;
    float sharp = fx_hash(floor(p)) - 0.5;
    float soft = fx_noise(p) - 0.5;
    return mix(sharp, soft, clamp(grainBlur * 0.45, 0.0, 0.85)) * 2.0;
}
float tonalGrain(float v, float mid) {
    float lo = mix(grainAmpDarks, 1.0, smoothstep(0.0, max(mid, 0.01), v));
    float hi = mix(1.0, grainAmpBrights, smoothstep(mid, 1.0, v));
    return v < mid ? lo : hi;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float frame = aurea.time.y;
    vec2 weave = vec2(fx_noise(vec2(frame * 0.37, 3.1)),
                      fx_noise(vec2(9.7, frame * 0.41))) - 0.5;
    vec2 wuv = uv + fx_uv(weave * gateWeave * 2.0);
    vec4 src = fx_straight(fx_src(wuv));
    vec4 glowTex = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 neg = negStock(negFilm);
    vec4 prt = printStock(printFilm);
    bool reversal = printFilm > 4.5;
    float contrast = reversal ? prt.x : neg.x * prt.x / 1.12;
    float sat = (reversal ? prt.y : neg.y * prt.y / 1.05) * filmSaturation;
    float warmth = reversal ? prt.z : neg.z + prt.z;
    float stockGrain = reversal ? prt.w : neg.w + prt.w * 0.4;
    vec3 c = src.rgb;
    if (blurInput > 0.001) c = mix(c, glowTex.rgb, clamp(blurInput * 3.0, 0.0, 0.8));
    // Exposure in stops through neg then print (print inverts).
    c *= pow(2.0, negExposure * 0.7 - printExposure * 0.7);
    vec3 lights = vec3(printRed, printGreen, printBlue);
    c *= pow(vec3(2.0), -(lights - 25.0) / 12.0 * 0.55);
    float gammaRatio = clamp(inputGamma / max(outputGamma, 0.05), 0.25, 4.0);
    vec3 graded = filmic(pow(max(c, vec3(0.0)), vec3(1.0 / gammaRatio)), contrast);
    graded = sx_sat(graded, sat);
    graded *= vec3(1.0 + warmth, 1.0, 1.0 - warmth);
    float ccAmt = clamp(scaleCC, 0.0, 2.0);
    c = mix(c, graded, clamp(ccAmt, 0.0, 1.0));
    if (ccAmt > 1.0) c = filmic(c, 1.0 + (ccAmt - 1.0) * 0.5);
    // Glow / soft focus / halation from the blurred pass, per-channel width.
    vec3 glow = vec3(glowTex.r * glowWidthRed, glowTex.g * glowWidthGreen,
                     glowTex.b * glowWidthBlue)
              / max(vec3(glowWidthRed, glowWidthGreen, glowWidthBlue), vec3(0.05));
    c = mix(c, glow, glowSoftFocus * 0.8);
    c += glow * glowBrightness * smoothstep(0.25, 0.9, sx_lum(glow));
    float haloMask = smoothstep(0.45, 1.0, sx_lum(glowTex.rgb))
                   * (1.0 - smoothstep(0.6, 1.0, sx_lum(src.rgb)));
    c += halationColor.rgb * haloMask * (halation / 100.0) * 0.55;
    // Grain, tonal per channel.
    float holdFrame = grainHold < 0.5 ? frame * 2.0
                    : (grainHold > 1.5 ? floor(frame * 0.8) : frame);
    vec2 px = fx_px(uv);
    vec3 g;
    if (grainMono > 0.5) {
        float m = grainChan(px, 1.0, holdFrame, 0.0);
        g = vec3(m);
    } else {
        g = vec3(grainChan(px, grainBlurRed, holdFrame, 11.0),
                 grainChan(px, grainBlurGreen, holdFrame, 23.0),
                 grainChan(px, grainBlurBlue, holdFrame, 37.0));
    }
    vec3 gw = vec3(tonalGrain(clamp(c.r, 0.0, 1.0), midtoneRed),
                   tonalGrain(clamp(c.g, 0.0, 1.0), midtoneGreen),
                   tonalGrain(clamp(c.b, 0.0, 1.0), midtoneBlue));
    c += g * gw * vec3(grainAmpRed, grainAmpGreen, grainAmpBlue)
       * grainAmp * stockGrain * 0.028;
    // Dust specks and vertical scratches (animated, sparse).
    if (dustAmt > 0.01) {
        vec2 cell = floor(px / 3.0);
        float h = fx_hash(cell + floor(frame) * 0.71);
        float speck = step(0.997 - dustAmt / 100.0 * 0.02, h);
        c = mix(c, vec3(0.92), speck * 0.8);
        float dark = step(0.997 - dustAmt / 100.0 * 0.015,
                          fx_hash(cell + 51.0 + floor(frame) * 0.53));
        c = mix(c, vec3(0.03), dark * 0.8);
    }
    if (scratchAmt > 0.01) {
        float colId = floor(px.x / 2.0);
        float line = step(0.995 - scratchAmt / 100.0 * 0.03,
                          fx_hash(vec2(colId, floor(frame * 0.25))));
        float wob = 0.6 + 0.4 * fx_noise(vec2(px.y * 0.01, colId));
        c += line * wob * (scratchAmt / 100.0) * 0.35;
    }
    float flick = 1.0 + (fx_noise(vec2(frame * 0.9, 7.7)) - 0.5)
                * (flicker / 100.0) * 2.0;
    c *= flick;
    c = c * scaleBrights + offsetDarks * (1.0 - clamp(sx_lum(c) * 2.0, 0.0, 1.0));
    vec2 vd = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    c *= 1.0 - (vignetteFilm / 100.0) * smoothstep(0.3, 0.85, length(vd));
    c = mix(c, orig.rgb, mixWithSource);
    return sx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv);
}
"""

film_presets = [
    ("Default", {}),
    ("Vision2 500T Night", {"negFilm": 13, "printFilm": 1, "grainAmp": 1.3, "halation": 35.0, "negExposure": 0.4}),
    ("50D Daylight Clean", {"negFilm": 1, "grainAmp": 0.55, "glowBrightness": 0.06, "filmSaturation": 1.1}),
    ("Kodachrome Revival", {"printFilm": 6, "negFilm": 0, "filmSaturation": 1.2, "vignetteFilm": 22.0, "grainAmp": 0.9}),
    ("Ektachrome Punch", {"printFilm": 5, "negFilm": 0, "scaleCC": 1.25, "halation": 25.0}),
    ("Premier Rich Blacks", {"negFilm": 12, "printFilm": 2, "offsetDarks": -0.06, "scaleBrights": 1.08}),
    ("Low Contrast Expression", {"negFilm": 7, "printFilm": 3, "scaleCC": 0.85, "glowSoftFocus": 0.22}),
    ("800T Grain Storm", {"negFilm": 8, "grainAmp": 1.8, "grainBlur": 0.7, "halation": 40.0}),
    ("Warm Printer Lights", {"printRed": 17.0, "printBlue": 32.0, "negFilm": 4, "filmSaturation": 1.12}),
    ("Cool Printer Lights", {"printRed": 33.0, "printGreen": 28.0, "printBlue": 18.0, "negFilm": 3}),
    ("Old Print Damage", {"dustAmt": 65.0, "scratchAmt": 55.0, "flicker": 6.0, "gateWeave": 1.6, "vignetteFilm": 30.0, "grainAmp": 1.4}),
    ("Soft Glow Romance", {"glowBrightness": 0.4, "glowSoftFocus": 0.3, "halation": 45.0, "negFilm": 5, "filmSaturation": 0.95}),
    ("Bleached Print", {"scaleCC": 1.6, "filmSaturation": 0.55, "offsetDarks": 0.08, "negFilm": 2, "printFilm": 2}),
    ("Mono Grain Film", {"grainMono": True, "filmSaturation": 0.0, "negFilm": 6, "grainAmp": 1.5, "grainAmpRed": 1.2, "grainAmpGreen": 1.2, "grainAmpBlue": 1.2}),
]

# ---------------------------------------------------------------- DigitalDamage
digital_params = [
    F("intensity", "Intensity", 1.0, 0.0, 4.0),
    F("timeIntensity", "Time Intensity", 1.0, 0.0, 4.0),
    F("damageSize", "Damage Size", 1.0, 0.05, 8.0),
    F("damageSizeRelX", "Damage Size Rel X", 1.0, 0.05, 8.0),
    F("seed", "Seed", 1.23, 0.0, 100.0),
    B("freezeOn", "Freeze", True),
    F("freezeThreshold", "Freeze Threshold", 0.09, 0.0, 1.0),
    F("freezeSaturation", "Freeze Saturation", 2.5, 0.0, 6.0),
    F("freezeQuality", "Freeze Quality", 0.1, 0.0, 2.0),
    F("freezeErrs", "Freeze Errs", 0.05, 0.0, 1.0),
    I("freezeFrames", "Freeze Frames", 10, 0, 20),
    F("freezeAlways", "Freeze Always", 0.3, 0.0, 1.0),
    B("shiftOn", "Shift", True),
    F("shiftAmount", "Shift Amount", 0.1, 0.0, 1.0),
    F("shiftThreshold", "Shift Threshold", 0.3, 0.0, 1.0),
    F("shiftAlways", "Shift Always", 0.3, 0.0, 1.0),
    B("brightsOn", "Brights Noise", True),
    F("brightsThreshold", "Brights Threshold", 0.6, 0.0, 1.0),
    F("brightsBandThreshold", "Brights Band Threshold", 0.4, 0.0, 1.0),
    F("brightsBandFreq", "Brights Band Freq", 6.0, 0.1, 40.0),
    B("pixelateOn", "Pixelate", True),
    F("pixelateFreq", "Pixelate Frequency", 40.0, 1.0, 300.0),
    F("pixelateThreshold", "Pixelate Threshold", 0.1, 0.0, 1.0),
    F("pixelateOverdrive", "Pixelate Overdrive", 1.6, 0.0, 5.0),
    B("blockNoiseOn", "Block Noise", True),
    F("blocksIntensity", "Blocks Intensity", 1.0, 0.0, 4.0),
    F("blocksThreshold", "Blocks Threshold", 0.4, 0.0, 1.0),
    F("blocksSoftness", "Blocks Softness", 0.2, 0.0, 2.0),
    F("blocksChroma", "Blocks Chroma", 0.95, 0.0, 1.0),
    F("blocksAffectAlpha", "Blocks Affect Alpha", 0.0, 0.0, 1.0),
    B("invertOn", "Invert", True),
    F("invertThreshold", "Invert Threshold", 0.35, 0.0, 1.0),
    F("invertDarken", "Invert Darken", 0.4, 0.0, 2.0),
    F("invertPatternFreq", "Invert Pattern Freq", 2.0, 0.1, 20.0),
    B("flowOn", "Flow", True),
    F("flowBlockFreq", "Flow Block Freq", 4.0, 0.1, 30.0),
    F("flowDamageAmt", "Flow Damage Amount", 1.0, 0.0, 4.0),
    F("flowThreshold", "Flow Threshold", 0.6, 0.0, 1.0),
    F("flowSpeed", "Flow Speed", 1.0, 0.0, 8.0),
    F("blinkFreq", "Blink Freq (all)", 10.0, 0.1, 40.0),
    F("rgbSplit", "RGB Split (px)", 3.0, 0.0, 64.0),
    F("scanlines", "Scanlines (%)", 18.0, 0.0, 100.0),
    F("sliceTear", "Slice Tears (%)", 35.0, 0.0, 100.0),
    F("chromaShift", "Chroma Shift (px)", 2.0, 0.0, 32.0),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
    E("quality", "Quality", QUALITY_OPTS, 1),
] + finishing()

digital_glsl = FIN + r"""
float gate(float always, float salt, float frame) {
    // Blink gate: damage family active on a hash-chosen subset of frames.
    float slot = floor(frame * max(blinkFreq, 0.1) / 12.0);
    float h = fx_hash(vec2(slot * 0.37 + salt * 13.7, seed * 3.1));
    return step(h, clamp(always * timeIntensity, 0.0, 1.0));
}
float areaMask(vec2 uv, float scale, float threshold, float salt, float frame) {
    vec2 p = uv * vec2(scale / max(damageSizeRelX, 0.05), scale)
           / max(damageSize, 0.02) + salt * 17.0 + seed;
    float n = sx_fbm(p + floor(frame * 0.5) * 0.13, 3);
    return smoothstep(threshold, threshold + 0.18, n);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float frame = aurea.time.y;
    vec2 px = fx_px(uv);
    vec2 suv = uv;
    float flowMask = 0.0;
    // Slice tears: whole rows jump sideways on some frames.
    float rowId = floor(px.y / max(6.0 * damageSize, 1.0));
    float tearH = fx_hash(vec2(rowId, floor(frame * 0.7) + seed * 9.0));
    float tear = step(1.0 - sliceTear / 100.0 * 0.22 * intensity, tearH);
    suv.x += tear * (fx_hash(vec2(rowId, 4.7)) - 0.5) * 0.14 * intensity;
    // Block shift displacement.
    if (shiftOn > 0.5) {
        float m = areaMask(uv, 7.0, shiftThreshold, 2.0, frame)
                * gate(shiftAlways, 2.0, frame);
        vec2 blockId = floor(uv * vec2(14.0 / max(damageSizeRelX, 0.05), 14.0)
                             / max(damageSize, 0.02));
        vec2 off = (fx_hash2(blockId + floor(frame) * 0.61 + seed) - 0.5)
                 * shiftAmount * 0.6 * intensity;
        suv += off * m;
    }
    // Flow: blocks drift as if motion vectors were lost.
    if (flowOn > 0.5) {
        float m = areaMask(uv, flowBlockFreq * 2.0, flowThreshold, 7.0, frame)
                * gate(0.55, 7.0, frame);
        vec2 blockId = floor(uv * flowBlockFreq * 3.0 / max(damageSize, 0.02));
        vec2 dir = fx_hash2(blockId + seed * 5.0) - 0.5;
        suv += dir * fract(frame * 0.03 * flowSpeed) * 0.08 * m * intensity;
        flowMask = m;
    }
    vec4 res = fx_straight(fx_src(sx_edge_uv(suv, 3.0)));
    vec3 col = sx_sat(res.rgb, 1.0 + flowMask * flowDamageAmt * 0.8);
    float alpha = res.a;
    // Pixelate areas with overdriven colour.
    if (pixelateOn > 0.5) {
        float m = areaMask(uv, 5.0, pixelateThreshold + 0.35, 4.0, frame)
                * gate(0.6, 4.0, frame);
        float cell = max(aurea.region.y / max(pixelateFreq, 1.0), 1.0);
        vec2 puv = fx_uv((floor(px / cell) + 0.5) * cell);
        vec3 pix = fx_straight(fx_src(puv)).rgb;
        pix = sx_sat(pix, pixelateOverdrive);
        if (pixelateOverdrive > 1.9) pix = mix(pix, 1.0 - pix, 0.35);
        col = mix(col, pix, m * clamp(intensity, 0.0, 1.0));
    }
    // Freeze areas: quantized, over-saturated, JPEG-error speckled.
    if (freezeOn > 0.5) {
        float m = areaMask(uv, 4.0, freezeThreshold + 0.45, 1.0, frame)
                * gate(freezeAlways + 0.35, 1.0, frame);
        float levels = mix(4.0, 32.0, clamp(freezeQuality, 0.0, 1.0));
        vec3 frozen = floor(col * levels) / levels;
        frozen = sx_sat(frozen, freezeSaturation);
        vec2 dct = floor(px / 8.0);
        frozen += (fx_hash(dct + floor(frame / max(float(freezeFrames), 1.0))) - 0.5)
                * freezeErrs * 2.4;
        col = mix(col, max(frozen, vec3(0.0)), m);
    }
    // Block noise bands with chroma overdrive.
    if (blockNoiseOn > 0.5) {
        float m = areaMask(uv, 9.0, blocksThreshold, 5.0, frame)
                * gate(0.65, 5.0, frame);
        vec2 blockId = floor(vec2(px.x / (26.0 * damageSize * damageSizeRelX),
                                  px.y / (9.0 * damageSize)));
        vec3 noiseCol = fx_hash2(blockId + floor(frame) * 0.83 + seed).xyx;
        noiseCol = sx_sat(noiseCol, 1.0 + blocksChroma * 2.2);
        float soft = clamp(1.0 - blocksSoftness * 0.35, 0.25, 1.0);
        col = mix(col, noiseCol, m * soft * clamp(blocksIntensity * intensity * 0.55, 0.0, 0.92));
        alpha = mix(alpha, 1.0, m * blocksAffectAlpha);
    }
    // Brights noise in horizontal bands.
    if (brightsOn > 0.5) {
        float band = sx_fbm(vec2(uv.y * brightsBandFreq * 3.0, floor(frame) * 0.29 + seed), 2);
        float m = smoothstep(brightsBandThreshold, brightsBandThreshold + 0.2, band)
                * smoothstep(brightsThreshold, brightsThreshold + 0.25, sx_lum(col))
                * gate(0.6, 3.0, frame);
        float n = fx_hash(floor(px / 2.0) + floor(frame) * 1.7);
        col += (n - 0.5) * m * 0.9 * intensity;
    }
    // Inverted recoloured bands.
    if (invertOn > 0.5) {
        float m = areaMask(uv, invertPatternFreq * 2.5, invertThreshold + 0.3, 6.0, frame)
                * gate(0.55, 6.0, frame);
        vec3 inv = (1.0 - col) * (1.0 - invertDarken * 0.45);
        inv = sx_sat(inv, 1.7);
        col = mix(col, max(inv, vec3(0.0)), m * 0.85);
    }
    // RGB split + chroma shift, stronger inside damaged areas.
    float dmg = areaMask(uv, 6.0, 0.45, 8.0, frame);
    vec2 splitOff = fx_uv(vec2(rgbSplit * (0.35 + dmg), 0.0));
    col.r = mix(col.r, fx_straight(fx_src(suv + splitOff)).r, 0.75);
    col.b = mix(col.b, fx_straight(fx_src(suv - splitOff)).b, 0.75);
    vec3 chromaSrc = fx_straight(fx_src(suv + fx_uv(vec2(0.0, chromaShift)))).rgb;
    col = mix(col, vec3(sx_lum(col)) + (chromaSrc - vec3(sx_lum(chromaSrc))),
              clamp(chromaShift / 16.0, 0.0, 0.7) * (0.4 + dmg));
    // Scanlines.
    float scan = 0.5 + 0.5 * sin(px.y * 3.14159);
    col *= 1.0 - (scanlines / 100.0) * 0.45 * scan;
    col = mix(col, orig.rgb, mixWithSource);
    // quality: extra smoothing tap count is honoured via a light denoise mix
    if (quality > 2.5) col = mix(col, fx_straight(fx_blur_src(uv, 1.2, 16)).rgb, 0.12);
    return sx_finish(vec4(max(col, vec3(0.0)), alpha), orig, uv);
}
"""

digital_presets = [
    ("Default", {}),
    ("Satellite Dropout", {"intensity": 1.7, "blocksIntensity": 1.8, "blockNoiseOn": True, "freezeAlways": 0.6, "scanlines": 25.0}),
    ("MPEG Melt", {"flowOn": True, "flowSpeed": 2.2, "flowThreshold": 0.35, "shiftAmount": 0.18, "pixelateOn": False}),
    ("Frozen Codec", {"freezeThreshold": 0.02, "freezeSaturation": 3.4, "freezeQuality": 0.03, "freezeErrs": 0.14, "blockNoiseOn": False}),
    ("Datamosh Smear", {"flowBlockFreq": 2.2, "flowSpeed": 0.5, "flowDamageAmt": 2.2, "rgbSplit": 6.0, "sliceTear": 15.0}),
    ("Pixelate Corruption", {"pixelateFreq": 16.0, "pixelateThreshold": 0.0, "pixelateOverdrive": 2.6, "shiftOn": False}),
    ("VHS Tracking", {"scanlines": 55.0, "sliceTear": 70.0, "chromaShift": 7.0, "rgbSplit": 5.0, "blockNoiseOn": False, "invertOn": False}),
    ("Invert Bands", {"invertThreshold": 0.08, "invertPatternFreq": 4.5, "invertDarken": 0.15, "blocksThreshold": 0.7}),
    ("Brights Blowout", {"brightsThreshold": 0.35, "brightsBandFreq": 11.0, "intensity": 1.5}),
    ("Subtle Glitch", {"intensity": 0.45, "timeIntensity": 0.5, "scanlines": 8.0, "rgbSplit": 1.5}),
    ("Total Signal Loss", {"intensity": 2.6, "timeIntensity": 2.0, "damageSize": 1.8, "blocksIntensity": 2.4, "sliceTear": 80.0, "rgbSplit": 12.0}),
    ("Wide Damage Bars", {"damageSizeRelX": 3.2, "damageSize": 1.4, "shiftAmount": 0.22}),
    ("Alpha Eating Blocks", {"blocksAffectAlpha": 0.9, "blocksIntensity": 1.6, "blocksThreshold": 0.25}),
    ("Clean With Tears", {"blockNoiseOn": False, "freezeOn": False, "pixelateOn": False, "invertOn": False, "sliceTear": 55.0, "rgbSplit": 8.0, "scanlines": 0.0}),
]

# ---------------------------------------------------------------- DistortChroma
chroma_params = [
    F("amount", "Amount", 1.0, -4.0, 4.0),
    F("blurLens", "Blur Lens", 0.4, 0.0, 2.0),
    A("rotateWarpDir", "Rotate Warp Dir (deg)", 0),
    F("warpRed", "Warp Red", 0.5, -3.0, 3.0),
    F("warpBlue", "Warp Blue", 1.0, -3.0, 3.0),
    I("steps", "Steps", 8, 3, 24),
    C("color1", "Color1 (Fringe Tint)", "#FF0000"),
    F("amountRelX", "Amount Rel X", 1.0, 0.0, 4.0),
    F("amountRelY", "Amount Rel Y", 1.0, 0.0, 4.0),
    E("wrapMode", "Wrap", EDGE_OPTS, 3),
    L("lensLayer", "Lens Layer"),
    E("mode", "Mode", ["Lens Gradient", "Radial CA", "Linear CA", "Prism"], 0),
    P("center", "Center", [0.5, 0.5]),
    F("radialAmt", "Radial Amount (px)", 14.0, -80.0, 80.0),
    F("falloffPow", "Falloff Power", 1.6, 0.1, 6.0),
    A("linearAngle", "Linear Angle (deg)", 0),
    F("linearAmt", "Linear Amount (px)", 10.0, -80.0, 80.0),
    F("offsetRedX", "Red Offset X (px)", 0.0, -64.0, 64.0),
    F("offsetRedY", "Red Offset Y (px)", 0.0, -64.0, 64.0),
    F("offsetGreenX", "Green Offset X (px)", 0.0, -64.0, 64.0),
    F("offsetGreenY", "Green Offset Y (px)", 0.0, -64.0, 64.0),
    F("offsetBlueX", "Blue Offset X (px)", 0.0, -64.0, 64.0),
    F("offsetBlueY", "Blue Offset Y (px)", 0.0, -64.0, 64.0),
    F("edgeOnly", "Edge Only (%)", 0.0, 0.0, 100.0),
    F("fringeBoost", "Fringe Boost (%)", 25.0, 0.0, 200.0),
    F("fringeTintAmt", "Fringe Tint (%)", 0.0, 0.0, 100.0),
    F("chromaBlur", "Chroma Blur (px)", 0.0, 0.0, 24.0),
    F("lumaProtect", "Luma Protect (%)", 65.0, 0.0, 100.0),
    F("maskRadius", "Mask Radius (%)", 100.0, 5.0, 200.0),
    F("maskSoft", "Mask Softness (%)", 35.0, 0.0, 100.0),
    B("invertMask", "Invert Mask", False),
    F("animPulse", "Animate Pulse (%)", 0.0, 0.0, 100.0),
    F("animSpeed", "Animation Speed", 1.0, 0.0, 8.0),
    A("animRotate", "Animate Rotate (deg/s)", 0),
    F("saturationBoost", "Saturation Boost", 1.0, 0.0, 3.0),
    E("quality", "Quality", QUALITY_OPTS, 1),
    F("mixWithSource", "Mix With Source", 0.0, 0.0, 1.0),
] + finishing()

chroma_p1 = r"""
vec4 aurea_main(vec2 uv) {
    // Blurred lens (or source-as-lens) for smooth gradient warping.
    float minDim = min(aurea.region.z, aurea.region.w);
    float radius = blurLens * minDim * 0.09;
    if (lensLayer_connected) {
        return sx_blur_aniso(lensLayer, uv, vec2(max(radius, 0.0)), sx_taps(quality));
    }
    return fx_blur_src(uv, max(radius, 0.0), sx_taps(quality));
}
"""

chroma_p2 = FIN + r"""
vec2 warpOffset(vec2 uv) {
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - center) * vec2(aspect, 1.0);
    float r = length(p) * 2.0;
    float pulse = 1.0 + (animPulse / 100.0) * 0.6
                * sin(aurea.time.x * animSpeed * 3.0);
    int m = int(floor(mode + 0.5));
    vec2 off = vec2(0.0);
    if (m == 1) {
        off = normalize(p + vec2(1e-5)) * radialAmt * pow(r, falloffPow) * pulse;
    } else if (m == 2) {
        float a = linearAngle + animRotate * aurea.time.x;
        off = vec2(cos(a), sin(a)) * linearAmt * pulse;
    } else if (m == 3) {
        float a = linearAngle + animRotate * aurea.time.x;
        off = vec2(cos(a), sin(a)) * linearAmt
            + normalize(p + vec2(1e-5)) * radialAmt * 0.4 * pow(r, falloffPow);
        off *= pulse;
    } else {
        // Lens-gradient warp: sample the blurred lens gradient (Sobel).
        float minDim = min(aurea.region.z, aurea.region.w);
        vec2 e = fx_uv(vec2(max(blurLens * minDim * 0.05, 1.5)));
        float l = sx_lum(fx_straight(textureLod(fxa, uv - vec2(e.x, 0.0), 0.0)).rgb);
        float rr = sx_lum(fx_straight(textureLod(fxa, uv + vec2(e.x, 0.0), 0.0)).rgb);
        float t = sx_lum(fx_straight(textureLod(fxa, uv - vec2(0.0, e.y), 0.0)).rgb);
        float b = sx_lum(fx_straight(textureLod(fxa, uv + vec2(0.0, e.y), 0.0)).rgb);
        vec2 grad = vec2(rr - l, b - t);
        // With no lens layer the source is its own lens; keep the default
        // clearly visible by also adding a radial component.
        float selfBoost = lensLayer_connected ? 1.0 : 2.6;
        off = fx_rot(grad, rotateWarpDir + animRotate * aurea.time.x)
            * minDim * 0.34 * selfBoost * pulse;
        if (!lensLayer_connected) {
            off += normalize(p + vec2(1e-5)) * radialAmt * 0.55 * pow(r, falloffPow);
        }
    }
    off *= vec2(amountRelX, amountRelY) * amount;
    float mask = smoothstep(maskRadius / 100.0,
                            maskRadius / 100.0 - max(maskSoft / 100.0, 0.001), r);
    if (invertMask > 0.5) mask = 1.0 - mask;
    if (edgeOnly > 0.01) {
        float e = sx_edge(uv, 2.0).x;
        mask *= mix(1.0, clamp(e * 3.0, 0.0, 1.0), edgeOnly / 100.0);
    }
    return off * mask;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec2 off = warpOffset(uv);
    int nSteps = clamp(int(floor(steps + 0.5)), 3, 24);
    vec3 acc = vec3(0.0);
    // Spectral stepping: red warps least, blue most (Warp Red / Warp Blue),
    // intermediate steps fill the fringe like real dispersion.
    for (int i = 0; i < 24; ++i) {
        if (i >= nSteps) break;
        float t = float(i) / float(max(nSteps - 1, 1));
        float w = mix(warpRed, warpBlue, t);
        vec2 suv = sx_edge_uv(uv + fx_uv(off * w), wrapMode);
        vec3 s = fx_straight(fx_src(suv)).rgb;
        vec3 weight = vec3(1.0 - t, 1.0 - abs(t - 0.5) * 2.0, t);
        acc += s * weight;
    }
    vec3 col = acc / max(float(nSteps) * 0.5, 1.0);
    // Per-channel manual offsets on top.
    col.r = mix(col.r, fx_straight(fx_src(sx_edge_uv(
        uv + fx_uv(off * warpRed + vec2(offsetRedX, offsetRedY)), wrapMode))).r, 0.65);
    col.g = mix(col.g, fx_straight(fx_src(sx_edge_uv(
        uv + fx_uv(off * mix(warpRed, warpBlue, 0.5)
                   + vec2(offsetGreenX, offsetGreenY)), wrapMode))).g, 0.65);
    col.b = mix(col.b, fx_straight(fx_src(sx_edge_uv(
        uv + fx_uv(off * warpBlue + vec2(offsetBlueX, offsetBlueY)), wrapMode))).b, 0.65);
    if (chromaBlur > 0.05) {
        vec3 blurred = fx_straight(fx_blur_src(uv, chromaBlur, sx_taps(quality))).rgb;
        col = vec3(sx_lum(col)) + (blurred - vec3(sx_lum(blurred))) * 0.6
            + (col - vec3(sx_lum(col))) * 0.4;
    }
    // Keep luminance anchored; exaggerate only the chroma fringe.
    float lumO = sx_lum(orig.rgb);
    vec3 chroma = col - vec3(sx_lum(col));
    col = mix(col, vec3(lumO) + chroma * (1.0 + fringeBoost / 100.0),
              lumaProtect / 100.0);
    float fringe = clamp(length(chroma) * 2.2, 0.0, 1.0);
    col = mix(col, col * color1.rgb * 1.8, fringe * (fringeTintAmt / 100.0));
    col = sx_sat(col, saturationBoost);
    col = mix(col, orig.rgb, mixWithSource);
    return sx_finish(vec4(max(col, vec3(0.0)), orig.a), orig, uv);
}
"""

chroma_presets = [
    ("Default", {}),
    ("Radial Lens CA", {"mode": 1, "radialAmt": 22.0, "falloffPow": 2.2, "fringeBoost": 45.0}),
    ("Subtle Optical", {"mode": 1, "radialAmt": 5.0, "falloffPow": 2.8, "amount": 0.8}),
    ("Anamorphic Fringe", {"mode": 2, "linearAngle": 0.0, "linearAmt": 16.0, "warpRed": 0.2, "warpBlue": 1.4}),
    ("Prism Split", {"mode": 3, "linearAmt": 26.0, "linearAngle": 24.0, "steps": 16, "saturationBoost": 1.25}),
    ("RGB Offset Glitch", {"mode": 2, "linearAmt": 0.0, "offsetRedX": -14.0, "offsetBlueX": 14.0, "offsetGreenY": 6.0, "amount": 1.0}),
    ("Edge Fringe Only", {"edgeOnly": 90.0, "mode": 1, "radialAmt": 30.0, "fringeBoost": 80.0}),
    ("Red Tinted Fringe", {"fringeTintAmt": 65.0, "color1": "#FF2200", "mode": 1, "radialAmt": 20.0}),
    ("Inverted Warp", {"amount": -1.4, "mode": 1, "radialAmt": 18.0}),
    ("Center Sharp Corners Wild", {"mode": 1, "radialAmt": 34.0, "falloffPow": 3.6, "maskRadius": 130.0}),
    ("Pulsing Aberration", {"animPulse": 80.0, "mode": 1, "radialAmt": 20.0, "animSpeed": 1.6}),
    ("Rotating Prism", {"mode": 3, "animRotate": 30.0, "linearAmt": 20.0}),
    ("Soft Chroma Bloom", {"chromaBlur": 9.0, "mode": 1, "radialAmt": 16.0, "fringeBoost": 60.0, "saturationBoost": 1.3}),
    ("Lens Gradient Strong", {"blurLens": 0.15, "amount": 1.8, "warpRed": 0.1, "warpBlue": 1.6, "steps": 14}),
]

# ---------------------------------------------------------------- build all
if __name__ == "__main__":
    # Remove stale Claude-era files from our own slugs (old main.frag/textures).
    import shutil
    from claude_sx_common import SRC
    for slug in ["cartoon", "sketch", "halftone", "halftone-color", "kaleido",
                 "grain", "film-effect", "digital-damage", "chromatic-aberration"]:
        d = SRC / slug
        if (d / "main.frag").exists():
            (d / "main.frag").unlink()
        if (d / "textures").exists():
            shutil.rmtree(d / "textures")
    write_plugin("cartoon", "S_Cartoon", "Stylize",
        "Cartoon look: edge outlines over smoothed, posterized colour areas.",
        cartoon_params, cartoon_presets,
        [{"glsl": cartoon_p1, "scale": 0.5},
         {"glsl": cartoon_p2, "inputs": {"fxa": "fxa"}}], margin=64)
    write_plugin("sketch", "S_Sketch", "Stylize",
        "Hand-drawn pencil sketch with edge-aligned strokes, hatching and paper.",
        sketch_params, sketch_presets,
        [{"glsl": sketch_p1, "scale": 0.5},
         {"glsl": sketch_p2, "inputs": {"fxa": "fxa"}}], margin=64)
    write_plugin("halftone", "S_HalfTone", "Stylize",
        "Black-and-white halftone dot screen with shape, angle and gain control.",
        halftone_params, halftone_presets,
        [{"glsl": halftone_p1, "scale": 0.5},
         {"glsl": halftone_p2, "inputs": {"fxa": "fxa"}}], margin=32)
    write_plugin("halftone-color", "S_HalfToneColor", "Stylize",
        "CMY/RGB colour halftone screens at classic plate angles with black plate.",
        htc_params, htc_presets,
        [{"glsl": htc_p1, "scale": 0.5},
         {"glsl": htc_p2, "inputs": {"fxa": "fxa"}}], margin=32)
    write_plugin("kaleido", "S_KaleidoPolar", "Stylize",
        "Polar kaleidoscope: radial wedge reflections in a disk, like a reflecting cylinder.",
        kaleido_params, kaleido_presets,
        [{"glsl": kaleido_glsl}], margin=128)
    write_plugin("grain", "S_Grain", "Stylize",
        "Colour and monochrome film grain with per-channel frequency and tonal response.",
        grain_params, grain_presets,
        [{"glsl": grain_glsl}], margin=16)
    write_plugin("film-effect", "S_FilmEffect", "Stylize",
        "Film stock emulation: negative/print stocks, printer lights, glow, halation and grain.",
        film_params, film_presets,
        [{"glsl": film_p1, "scale": 0.25},
         {"glsl": film_p2, "inputs": {"fxa": "fxa"}}], margin=96)
    write_plugin("digital-damage", "S_DigitalDamage", "Stylize",
        "Bad digital transmission: freeze, block shift, pixelate, block noise, invert and flow damage.",
        digital_params, digital_presets,
        [{"glsl": digital_glsl}], margin=96)
    write_plugin("chromatic-aberration", "S_DistortChroma", "Distort",
        "Chrominance warp by lens gradient, plus radial/linear chromatic aberration and prism modes.",
        chroma_params, chroma_presets,
        [{"glsl": chroma_p1, "scale": 0.5},
         {"glsl": chroma_p2, "inputs": {"fxa": "fxa"}}], margin=128)
