# Small-missing batch D — Satori / Pixel Sorter Studio / Zaebects audit (2026-12-19)

Independent counterparts; own maths/presets only, no original code, presets
or assets. Generator: `tools/batches/small_missing_d.py` (imports
`other_b_common` plug/preset/COMMON finishing; own STD deep section + writer
targeting `claude-src/small_missing/`, refusing to overwrite a folder whose
plugin id is not this batch's). Every plugin: 52-65 params, 14 presets
(Default = all defaults listed explicitly, non-empty), original controls
first/in original order, promo defaults, finishing last, category <= 32,
description <= 512 with independent/not-affiliated line, `aureaPlugin` 3.1,
shared helpers prepended, `textureLod` sampling, strict GLSL 450.
Existing 43 `small_missing` slugs checked first; no collisions (59 total
after this batch). Existing vendor id prefixes kept: `community.pssx.*`,
`community.zbfx.*` (Satori would be `community.safx.*`).

## Sources

- Satori: aescripts tag/author listings showing Pixel Melt, Time Bend,
  Split Blur, Pixel Stretch, Pixelocybe, Block Swap, Recursive Mosaic,
  Geometric Filter, Curve Tracer (e.g.
  https://aescripts.com/tag/product/list/tag/pixelation/?aes_compatibility_premiere=231&cat=44 ,
  https://aescripts.com/tag/product/list/tag/distortion/?aes_compatibility_aftereffects=392&aes_compatibility_premiere=192);
  prior notes `docs/research/claude_satori.md` (all 9 names/controls verified
  against aescripts + toolfarm product pages). No tenth Satori product found
  in current listings; Split Blur v1.5 Twirl is an update of an existing
  effect, not a new one.
- Pixel Sorter Studio: vendor documentation index (the full current list of
  20) https://www.pixelsorter.studio/support/docs and per-effect docs pages
  read in full for controls/order/defaults:
  https://www.pixelsorter.studio/support/docs/pixelsorter4 ,
  /voxelsorter , /topograph , /comicvision , /amalgam , /crtpro , /heatmap ,
  /jlitch , /reallenses , /timefield , /vhspro (all under
  https://www.pixelsorter.studio/support/docs/); aescripts author listings
  (14 items incl. MAD PAINTER 2 and Pixel Sorter 4) via search; prior notes
  `docs/research/claude_pss.md`.
- Zaebects: aescripts listings (Signal, Physarum, Modulation 2, JPEG glitch,
  Zaebects Bundle = Signal+Physarum+Modulation 2), toolfarm Modulation page
  https://www.toolfarm.com/buy/zaebects_modulation/ (Omega/Phase/Distortion,
  lowpass filters, Greyscale/RGB/CMY/CMYK/HSV colour modes = v2 features),
  and current catalog listings naming the newer tools: Oscilloscope
  (https://aaeplugins.com/plugins/oscilloscope/ — test/picture/audio/path
  signal sources, picture/audio/path gain, signal resolution, steps per
  loop, beam point density, trace frequency, phosphor fade, beam
  width/brightness/flicker/curvature), Vectory
  (https://aaeplugins.com/plugins/vectory/ — Particles/Static Trails/Trails
  modes, gravity points, spawn rate, count, lifetime, size variation,
  directional bias, fluctuation, brightness cutoff), Slitscan
  (https://aaeplugins.com/plugins/slitscan/ — vertical/horizontal slices
  over time, expression-driven masks), Zaebects Fryer (iterative
  reprocessing / deep-fried buildup, intensity), Lorenz System (script
  turning Lorenz/Rossler strange attractors into paths). Lorenz/Rossler/
  Thomas/Aizawa equations are the standard published ODE systems
  (sigma=10, rho=28, beta=8/3 classic Lorenz values).

## Audit diff

### Satori — complete, nothing implemented
Full AE list (9): Block Swap, Curve Tracer, Geometric Filter, Pixel Melt,
Pixel Stretch, Pixelocybe, Recursive Mosaic, Split Blur, Time Bend — exactly
the existing `Satori_Plugins_Bundle` set. No missing effect found.

### Pixel Sorter Studio — 11 implemented, 2 skipped
Current docs list (20): Amalgam, BallPoint, Comic Vision, CRT Pro,
Face Director, Face Swapper, Glasswork, Heatmap, HydroChrome, Jlitch,
MAD PAINTER, Motion Extractor, Motion Mosh, Pixel Galactic, Pixel Sorter 4,
Real Lenses, Timefield 4D, Topograph, VHS Pro, Voxel Sorter.
Existing covered 7 of these plus legacy Pixel Sorter 2/3.
Implemented (category "Pixel Sorter Studio", the AE category in the docs):
- `pixel-sorter-4` Pixel Sorter 4 (65 params) — threshold-band strips
  reordered by rank along the sort angle (25-tap strip sampling, contiguous
  in-band run detection), Simple/Advanced, Affect inside/outside, Stretch +
  priority, Trigger/Sort By incl. XOR, Pop + Pop Where, strip blur, Block
  Width/Height, Invert/Mirror, Resolution, Cycle, Anim Growth, Offset +
  Random, Feather Start/End, noise-broken trigger, Sorted/Gradient/First/
  Last/Matte/Map outputs, Preserve Alpha.
- `voxel-sorter` Voxel Sorter (62) — heightfield voxel columns (luma /
  approx depth / external depth layer), grid size, depth steps/amplitude,
  Skirt/Solid/Surface, voxel sort by luma rank along X/Y or restacked Z,
  size gaps, bevel/roundness, specular + tint, AO from neighbour heights,
  world rotation view. No AI depth model (noted in description).
- `topograph` Topograph (57) — elevation contour lines via
  fract(elevation*N)/gradient distance (anti-aliased, constant px width),
  number/bias/gamma, dashes, trim draw-on, index lines, Custom/Reveal/
  Smooth/Elevation/Gradient colour, White/Black/Over Original/Transparent.
  SVG export is not a shader feature (noted).
- `comic-vision` Comic Vision (65, history) — flatten + tones posterize,
  ink lines, silhouette + rim glow, halftone Dots/Lines/Crosshatch in
  shadows, subject/background misregistration split, speed lines, Activate
  On Motion (history diff) / Always. Subject matte is an
  alpha/centre/skin-tone approximation or a matte layer, NOT the original
  AI person model (noted in description).
- `crt-pro` CRT Pro (64) — Input RGB/S-Video/Composite/RF (chroma bleed,
  dot crawl, ghosting, snow), Lines + Interlaced, TVL softness, sync
  jitter, vertical roll, tint, colour temperature, tube gamma, beam width
  widening with brightness (beam bloom), misconvergence, Aperture/Slot/
  Shadow phosphor masks, P22/P4/P1/P3 phosphors, curvature + corner
  radius, glow/halation, ambient, Black/Bezel/Transparent background,
  flicker, Power collapse to line/dot.
- `vhs-pro` VHS Pro (54) — SP/LP/EP, tape wear, snow, tracking noise band,
  head-switching tear, edge wave, ringing, luma smear, chroma bleed/delay,
  hue phase error, saturation, deck sharpen, interlaced fields, dropouts
  and colour-dropout bands, scale-with-size, Mix. Defaults near the docs'
  "typical tape" mid-slider values.
- `jlitch` Jlitch (53) — JPEG-style reconstruction (per-block quantised DC
  + two AC gradient terms, chroma subsampling 4:4:4/4:2:2/4:2:0), error =
  grained source − reconstruction, shaped by amplification/gamma/threshold/
  blur/colour space (RGB/YCbCr/LAB-approx/HSV/Luminance), Add/Subtract/
  Multiply/Screen/Overlay/Difference/Error Only blending, optional error
  source layer. Approximation of a real JPEG codec, own maths.
- `heatmap` Heatmap (60) — heat field from Auto Subject approximation
  (centre prior + skin/saturation/luma), Pick Point or Structure; sensor
  resolution grid, Blocky/Smooth/Edge Aware detail, relief, texture,
  material response, 12 thermal palettes (own gradient stops), sensor sim
  (thermal noise, fixed pattern, blooming, scan lines), auto/manual levels,
  readout markers. No AI model (noted in description).
- `amalgam` Amalgam (53) — Laplacian-style three-band frequency blend
  through target/source-brightness or directional-wipe mask, Transition,
  Smoothness, Pyramid Levels widening band softness, warp toward target,
  colour match, seam glow; target layer input with a mirrored/graded
  fallback so the default transition reads without a second layer.
- `real-lenses` Real Lenses (61) — glass object (Biconvex/Biconcave/
  Meniscus/Ball/Reeded/Fluted/Prism/Faceted/None) with material IOR
  (Crown/Flint/Silica/Dense Flint/Diamond/Water) driving bend + dispersion,
  housing ring, reflections/coating/wear; camera lens models (Ideal,
  Double-Gauss, Cooke Triplet, Petzval swirl, Retrofocus, Telephoto,
  Meniscus, Singlet) as distortion/swirl character, focal length, f-stop +
  defocus bokeh with blade polygon, anamorphic squeeze, cat eye, bokeh
  rim, highlight boost, flare. Analytic optics, not raytracing (noted).
- `timefield-4d` Timefield 4D (63, history) — 14-slice time volume
  (Solid/Translucent/Separated Slices/Cross Section), Over/Additive/
  Maximum/Average, opacity-from + threshold/softness, Motion Only,
  glass/frost/edge glow/iridescence, frames before/after/step, cut,
  trail fade/tint, length, bend to ring, rotation/scale, point cloud,
  Transition Completion. Slices interpolate current↔history frames, the
  only frames a shader can see (noted in description).
Skipped: Face Director and Face Swapper — AI face identity/expression
tools; no honest shader approximation exists, so none was faked.
MAD PAINTER 2 is a version update of the existing MAD PAINTER; Pixel
Sorter 2/3 are legacy versions already covered.

### Zaebects — 5 implemented
Existing: JPEG Glitch, Modulation, Physarum, Signal. Modulation 2's v2
features (colour modes, lowpass filters) are already in `zb-modulation`,
so no duplicate was made; the bundle is not an effect.
Implemented:
- `zb-oscilloscope` Oscilloscope (57, history) — Picture (contour beam +
  scanning waveform on the signal-resolution grid), Test Lissajous and
  Path rose parametric traces (min-distance beam), Audio approximated from
  image-column energy (noted), picture/audio/path gain, threshold, steps
  per loop, beam density/width/brightness/flicker, phosphor fade,
  curvature, graticule, transparent output, composite on original.
- `zb-fryer` Fryer (52) — iterative reprocessing loop (up to 16 passes of
  contrast/saturation/sharpen/posterize/hue-drift/channel-shift/block
  crush/noise with feedback zoom/rotate), process modes, glow buildup.
- `zb-vectory` Vectory (54, history) — brightness-steered streamline LIC
  for Static/Animated Trails; jittered-grid particles advected along the
  flow for Particles mode; spawn rate, lifetime, size variation,
  directional bias, fluctuation, brightness cutoff, gravity point.
- `zb-slitscan` Slitscan (52, history) — time profile (Linear/Centre/
  Wave/Radial/Rings/Luma) driving echo-tap interpolation between history
  and current along the scan direction, slit position/width staying sharp,
  time bands, RGB time split, scan speed/direction.
- `zb-lorenz-system` Lorenz System (56) — Lorenz/Rossler/Thomas/Aizawa
  ODEs integrated in-shader (RK2, capped warmup), projected with rotation,
  trail fade, colour by depth/speed/mono, glow, up to 3 trajectories,
  composite over layer. Shader counterpart of the path script.

## Validation
- `python3 tools/batches/small_missing_d.py` — 16 plugins, 52-65 params,
  14 presets each (generator asserts param/preset/category/description
  bars and refuses slug collisions with other batches).
- `python3 tools/pack_plugin.py --check` on all 16 folders — all ok.
- `node /tmp/glslwasm/check.mjs` on all 16 folders — compiled 16/16
  passes, 0 failures (strict GLSL 450 against the AUREA header stub).
- Not device-tested; defaults are promo-style approximations. Known
  approximations are listed per effect above (AI mattes/depth/heat,
  history-frame limits, analytic optics, JPEG-style error model).
