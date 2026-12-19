# Plugin Everything (px_all) — research notes (2026-12-19)

Independent counterparts; no original code/presets/assets used. Sources are
vendor/store pages and tutorials found by web search; technique notes are
general shader knowledge (multi-scale bloom, geodesic propagation, alpha
raymarching, jump-flood bounds), implemented with own maths.

## Names (AE search names, PX prefix dropped)
AutoFill, Cartoon Moblur, Quick Chromatic Aberration 3, Deep Glow,
Deep Glow 2, Discotext, Displacer Pro, Extrude, Shadow Studio 3,
TextBox 2, TextDelay. (Current vendor listings use the versioned names for
QCA 3 / Shadow Studio 3 / TextBox 2 / Deep Glow 2; AutoFill v2 is listed as
"AutoFill 2" as a product but commonly cited/applied as AutoFill.)
Category "Plugin Everything <group>" kept <= 32 chars.

## Sources
- Vendor: plugineverything.com (products, deep-glow, autofill-legacy,
  cartoon-moblur, discotext, textbox, extrude pages), aescripts author page.
- ToolFarm/aescripts listings: AutoFill (Style Builder, Bridges, speed maps,
  age modes), Deep Glow/2 (tonemapping, RGB radius multipliers, lens dirt,
  multicolor tint, image/iris glow, luminance threshold mode), Discotext
  (start/end/offset, caps, dash/gap, stagger, clone, motion blur),
  Shadow Studio 3 (light types, radius/softness, inverse/inner, gradient
  editor, texture, quality, compositing, GI/AO/SSS/glossy, extrusion/bevel),
  Extrude (Directional/Vanishing/3D Camera, inner, front/back depth, pivot,
  gradient colour wheel), TextDelay (char/word/line, 5 order modifiers,
  range selector, position/anchor/scale/opacity/hue/blur).
- Deep Glow v1.1 manual summary (Scribd): Threshold % (100% = 1.0, can exceed
  for HDR), Threshold Smooth, Blend Mode Screen/Add, Smooth Blending, Gamma
  correction, Aspect Ratio (1 equal, 2 horizontal only, 0 vertical only),
  Spread (33% default = physically correct), Chromatic Aberration, Tint.
- aaeplugins/pluginlane summaries: QCA 3 (per-channel translate/rotate/scale/
  blur, 360 hue, lens distortion, skew, anchor, transparency controls),
  Displacer Pro (translate/rotate/scale modes, channel sources, classic vs
  modern centred logic, map gamma/softness/easing, clamp overflow,
  iterations, chromatic dispersion), Cartoon Moblur (shutter angle/phase,
  solid/gradient colour, opacity start/end + easing, samples, alternate
  motion source), TextBox 2 (auto/square/circle/polygon, per-edge expansion
  incl. negative, individual corner rounding, linear/radial gradients,
  border dashes/caps, trim paths, lock ascenders/descenders, matting).

## Concept errors / weaknesses in the Claude versions
- All: invented "PX" names, sparse params/presets on several (QCA 23,
  Displacer 23, Deep Glow 24), presets below bar; finishing clutter mixed in.
- Deep Glow / 2: 20 passes (9 octave levels at mostly 0.5/0.25 scale) —
  wasteful; replaced with extract + 4 anisotropic octave levels (H/V) +
  composite = 10 passes, exponential octave weighting (Spread) giving the
  inverse-square core+skirt. Threshold was 0..1 instead of documented %
  (HDR >100%); Aspect semantics now documented 0..2.
- Cartoon Moblur: invented speed-lines/stretch sections; original is a
  shutter/echo trail from transform animation with solid/gradient colour and
  opacity start/end. Rebuilt around shutter angle/phase, samples, colour
  ramp, velocity/rotation/scale deltas (AUREA has no layer-history access,
  so motion is parameterised, plus a procedural orbit motion source).
- AutoFill: concept was right (geodesic flood) but 26 passes; rebuilt as
  seed + 8 multi-radius propagation iterations at 0.25 scale with speed-map,
  bridges (domain dilation), age/contour/front styling, second style layer.
- Discotext: 31-pass skeleton; rebuilt as contour-band trim with a path-order
  parameter (reading/radial/random order), stagger, dash/caps, clones.
  Limitation: no glyph-path access, so trim order is an approximation.
- Extrude: was shader3d; converted to shader (alpha raymarch extrusion:
  Directional/Vanishing/3D-perspective modes, inner, front/back, bevel,
  gradient-by-angle shading). No AE camera/scene depth in AUREA shader kind.
- Shadow Studio: rebuilt around alpha raymarch occlusion from directional/
  point light (long soft shadows), inner/inverse, gradient, texture, GI/AO/
  SSS/glossy approximations, bevel light.
- TextBox 2 / TextDelay: bounds/unit segmentation via jump-flood min/max
  reduction passes (own implementation); TextDelay order modifiers and
  range selector matched; per-unit transform sampled inversely.
- Displacer Pro: procedural map fallback so default is visible without a
  connected map layer; classic/modern centred modes kept.
- QCA: per-channel transform/blur + hue aberration added (v3 features).

## Limitations (honest approximations)
No live text/glyph paths, layer transform history, AE cameras, or true
raytracing in AUREA shaders: Discotext trim order, TextDelay unit splitting,
Cartoon Moblur motion source, Extrude 3D mode and Shadow Studio GI are
shader approximations, noted in descriptions where relevant.
