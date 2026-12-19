# Research — Batch 3c (scripts/extensions C)

Sources consulted 2026-12-19 (web search; techniques learned, no code copied —
Shadertoy licences vary and are often non-commercial).

## Ray Dynamic Color 2 (Sander van Dijk) → panel+script
- Palette-based colour management: click a swatch to colour selected layers
  (fills, strokes, text, most colour properties), with or without expression
  links; extract scene colours into a palette; link/unlink (unlink bakes
  values); shape fill/stroke separately; swap two properties' colours;
  randomize/cycle palette; ASE import/export; merge-scene resolution.
- Sources: https://aaeplugins.com/plugins/ray-dynamic-color-2/ ·
  https://pluginlane.com/plugin/ray-dynamic-color-2/ ·
  https://lesterbanks.com/2016/08/relax-everyone-ray-dynamic-color-2/
- AUREA mapping: panel with 12 colour controls + palette list, script applies
  to selected layers' fillColor, extracts fill colours, harmony generation
  (complementary/analogous/triadic/split/tetradic/monochrome in HSV),
  randomize/cycle/swap, JSON export/import via clipboard permission,
  expression link attempt via property.expression (guarded try/catch),
  storage persistence. Limitation: script API exposes fillColor/text colour,
  not arbitrary shape fill/stroke sub-properties.

## Dynamic Shadow 2/3 → shader
- Visual Shadow engine: shadow + light reflection on selected objects, angle
  auto-adjusted from layer position, mimics sun lighting; 19 shadow styles +
  12 light styles (v3); 3D Shadow directional mode from any shape; flexible
  shadow/reflection settings.
- Sources: https://aaeplugins.com/plugins/dynamic-shadow/ ·
  https://motka.net/dynamic-shadow-2-v1-4-free-download/
- Technique: per-pixel ray march from the pixel toward the light through the
  layer alpha field; penumbra from nearest-occluder distance ratio
  (soft-shadow k·h/t idea adapted to an alpha field), distance fade,
  contact darkening, reflected copy below a horizon with fade/blur,
  rim light on the lit edge. Ref: https://shaders.stevejtrettel.site/notes/3d/05-lighting/notes/

## Matte Tool 2 (Motion Codes) → shader (matte/keying core)
- 20 layer/matte tools: Merge/Subtract/Intersect/Exclude mattes, split by
  mask (2 methods), split transparency parts, green/blue screen remover
  (auto keyer), fade transparency (linear, 2 points), blending reveal,
  crop, precompose, explode shape/text/AI layers.
- Sources: https://aescripts.com/matte-tool · https://aaeplugins.com/plugins/matte-tool/
- AUREA mapping: the pixel-level core as a shader — matte combine modes
  against a second layer (layerImage), auto green/blue keyer with despill,
  fade-transparency gradient, split/reveal masks, edge refine
  (choke/feather/contrast), view modes. Layer-management tools (crop,
  explode, precompose) have no shader equivalent and are out of scope.

## ChromeFX 1.0 (AnimaFX) → shader
- Iridescent chrome look for text/logos/shapes/3D, customizable colours,
  pre-animated, alpha preserved. Promo look: Y2K liquid chrome, sharp
  horizon reflection, hot softbox highlights on rounded bevels.
- Source: https://animafx.gumroad.com/l/chrome?layout=profile&recommended_by=search
- Technique (learned, own maths): chrome = environment reflected in a curved
  mirror. Height from blurred alpha (distance proxy) → bevel normals →
  procedural studio environment (sky/ground horizon, softbox strips, sun
  disc) sampled by reflected vector; thin-film iridescence by view angle;
  melt = blur+rethreshold silhouette before bevel; sparkle glints.
  Refs: https://10.tools/image/chrome-type-generator/ ·
  https://freedesignmd.com/blog/liquid-metal-effect

## Dresser (Berend van Eerde) → shader (full layer-styles stack)
- Layer Styles manager: Blending Options, Drop/Inner Shadow, Inner/Outer
  Glow, Bevel and Emboss, Satin, Color/Gradient/Pattern Overlays, Stroke;
  multi-layer apply/toggle/remove; preset library (100+ presets: Gradients,
  Metals, Neumorphism, Neon…).
- Sources: https://gfxplugin.com/product/25463/download-aescripts-dresser ·
  https://berendvaneerde.notion.site/Install-Dresser-5f05b45b0875482daee13080c5b561e1
- AUREA mapping: implement the whole style stack in one shader (each style:
  enable, opacity, colour, size/distance/angle, blend), presets act as the
  style library. Alpha-gradient normals for bevel; blurred-alpha distance
  proxy for stroke/glow/shadow spread.

## Fractal Noise Browser (synthetick) → shader (fractal noise generator)
- Panel with 250+ curated Fractal/Turbulent Noise presets in 9 categories
  (Atmospheric, Fluid, Glitch, Granular, Grunge, Organic, Stylistic,
  Terrain, patterns), thumbnails/animated previews, randomize seed,
  evolution animation options, user presets.
- Sources: https://www.toolfarm.com/buy/synthetick_fractal_noise_browser/ ·
  https://aaeplugins.com/plugins/fractal-noise-browser/
- AE Fractal Noise controls (Adobe docs): Fractal Type (Basic, Turbulent
  Smooth/Basic/Sharp, Dynamic, Max, Rocky, Strings…), Noise Type
  (Block/Linear/Soft Linear/Spline), Invert, Contrast (default 100),
  Brightness, Overflow (Clip/Wrap Back/Soft Clamp), Transform
  (Rotation, Uniform Scaling, Scale Width/Height, Offset Turbulence,
  Perspective Offset), Complexity (fractional octaves), Sub Influence /
  Sub Scaling / Sub Rotation / Sub Offset, Evolution + Cycle Evolution,
  Opacity. https://helpx.adobe.com/no/after-effects/using/noise-grain-effects.html
- Technique: fBm octaves with per-octave rotation, ridged/billow folding
  (abs), domain warping q→r→f for fluid presets, evolution as third-axis
  drift (seed-space offset), cycle via circular evolution path.
  Refs: https://glint.restokin.co.uk/learn/noise ·
  https://interactiveprimer.com/concepts/computer-science/computer-animation/fluids/procedural-noise-phenomena

## BeatEdit (mamoworld) → panel+script
- Auto beat detection (university beat tracker), beat markers (copy/paste/
  move, coloured), Beat Wiggle (sliders, 2D/3D layers, time remap, beat
  patterns), Repeat Keyframes (+continuous mode), Stagger Layers/Keyframes,
  Beat Selection (every Nth, random, subdivisions).
- Sources: https://www.toolfarm.com/buy/mamoworld_beatedit_for_after_effects/ ·
  https://aaeplugins.com/plugins/beatedit-for-after-effects/
- AUREA mapping: script API has comp markers (addMarker/removeMarker,
  comp.markers with beat flag) and keyframes, but no audio waveform/analysis
  access — so beats come from BPM + offset, tap tempo, or existing comp
  markers. Wiggle/repeat/stagger/selection implemented on selected layers.
  Honest limitation stated in description: no automatic beat detection.

## Universal Audio (Casey Baker) → panel+script (NOT audio DSP)
- Research correction: this is not an audio effect. It pushes one audio
  reference through all nested comps (universalize/refresh/remove/view),
  compensating stretch/time-remap, keeping markers, visual reference layer,
  exclusion keywords, single-comp mode, multiple audio trees.
- Sources: https://aaeplugins.com/plugins/universal-audio/ ·
  https://aescripts.com/universal-audio/?gad_source=1&gclid=Cj0KCQjw6uWyBhD1ARIsAIMcADpDqs8I211QeFsIl9HDuFE55v040JO9zVhreIcD8rztXzPJoic54goaAqGHEALw_wcB
- AUREA mapping: panel+script. Script API reaches the active comp only, so
  universalize = create/refresh/remove an aligned audio guide layer in the
  active comp (duplicate selected audio layer, rename with prefix, copy
  markers, offset/stretch compensation controls, exclusion keywords,
  visual reference solid). Nested-comp traversal is not exposed by the API;
  stated as limitation. Audio-kind DSP would be the wrong product.

## NovelPro (Jagnetics) → shader + panel (Launch)
- One-click modern "Novel" look on any layer (footage/text/logo/shape):
  grain, flicker, colour separation, high contrast, halftone/comic texture,
  chromatic aberration, glitch; panel controls EXP / GRAIN / FLICKER /
  LAUNCH; every parameter stays live; auto duration/resolution.
- Sources: https://jagnetics.com/shop/novel-pro ·
  https://www.instagram.com/reel/DbS91s9qhiu/
- AUREA mapping: shader implements the look properly (halftone dots,
  posterize, ink edges, RGB separation, grain, flicker, scanlines, vignette);
  panel with EXP/GRAIN/FLICKER sliders + Launch button that adds the effect
  to selected layers via script.
