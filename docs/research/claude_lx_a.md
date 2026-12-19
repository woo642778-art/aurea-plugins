# ProductionCrate (LaForge) rebuild A — research notes (2026-12-19)

15 plugins rebuilt in place in `claude-src/lx_all/` by
`tools/batches/claude_lx_a.py`. Techniques learned from sources below;
all maths, glyph tables and presets are our own. No original code,
presets or assets copied.

## Original names found

Vendor catalog cards sometimes shorten names ("ASCII", "Halftone",
"Easy Glow", "Chromatic Aberration"); the individual product pages
consistently use the "Crates …" form, which is what we use as the AE
search name, except where the product itself has no prefix:

| Slug | Old (Claude) | Original name used | Evidence |
|---|---|---|---|
| crates-3d-displace | LX Crates 3D Displace | Crates 3D Displace | catalog table "Crates 3D Displace (beta)", depth maps |
| crates-ascii | LX Crates ASCII | Crates ASCII | product page title "Crates ASCII" |
| crates-aurora | LX Crates Aurora | Crates Aurora | catalog + table |
| crates-black-hole | LX Crates Black Hole | Crates Black Hole | product page |
| crates-camera-shake | LX Crates Camera Shake | Crates Camera Shake | product page |
| crates-chromatic-aberration | LX Crates Chromatic Aberration | Crates Chromatic Aberration | product page title |
| crates-crt | LX Crates CRT | **CRT Factory** | product page; "CRT" alone is not the product |
| crates-cubic-fractal | LX Crates Cubic Fractal | **Cubic Fractal** | product page, no prefix |
| crates-distortion | LX Crates Distortion | Crates Distortion | older LaForge listings; not in current 40 |
| crates-easy-glow | LX Crates Easy Glow | Crates Easy Glow | product page title (catalog card: "Easy Glow") |
| crates-fidelityfx-upscale | LX Crates FidelityFX Upscale | Crates FidelityFX Upscale | no current vendor page found; kept slug form, see limitations |
| crates-final-grain | LX Crates Final Grain | Crates Final Grain | product page |
| crates-glass | LX Crates Glass | Crates Glass | product page |
| crates-glow | LX Crates Glow | Crates Glow | older glow script/plugin page ("Crate's Glow") |
| crates-halftone | LX Crates Halftone | Crates Halftone | product page title (catalog card: "Halftone") |

Sources: productioncrate.com/plugins (catalog + full table, crawled
2026-12-19), individual pages /plugins/crates-ascii,
/plugins/crates-chromatic-aberration, /plugins/crt-factory,
/plugins/crates-glass, /plugins/crates-easy-glow,
/plugins/crates-final-grain, /plugins/crates-black-hole,
/plugins/crates-halftone, /plugins/cubic-fractal,
/plugins/crates-camera-shake, news.productioncrate.com glow script
page (Threshold/Intensity/Spread/Flicker/Tint/Vibrance control list).

## Vendor-documented controls matched first

- Chromatic Aberration: Aberration, Radial, Centre, Scale, Steps —
  in that order. Vendor page says Radial *rotates/twists* the image;
  Claude's version treated it as lateral radial shift. Fixed: Radial
  is now a spectral twist, lateral shift is a separate extension.
- Easy Glow / Glow: Intensity, Threshold, Spread/Smoothness, Tint
  Strength/Colour, Vibrance, built-in Aberration, Stretch Highlights
  + rotation, Flicker; inverse-square falloff across the whole frame.
  Easy Glow presets on vendor page (Default/Sunset/Retro/Colourful/
  Streaks) informed our preset *themes* only.
- CRT Factory: pixel shape/block size/density/spacing ratio/border
  threshold/jitter, bulge strength+centre, scan line intensity/speed,
  flicker, posterization, bulb reflections, screen tint, inner/outer
  blur + width/falloff/aspect/rotation, chromatic aberration, glow,
  input gamma, tone mapping, auto exposure. Preset themes Arcade /
  Degraded Video / Rave / Monitor 2000 / Plasma TV / Broken.
- Glass: applied over background, **shape defined by a chosen texture
  layer's alpha**; bevel width, smoothing, blur, reflections,
  chromatic aberration, absorption, "Only Foreground". Claude's
  version inverted this (shape = own layer, background seen through).
  Fixed. Preset themes Liquid Glass/Frosted/Bubble/Diamond/Rimlight/
  Emerald.
- ASCII: character sets, random values, speed, character scale and
  spacing, Invert Luma, tint strength, Blend with Original (our
  Master Mix). Preset themes Default/Corrupted/Crossword/Matrix/
  Punk Shapes/Circuits.
- Camera Shake: X/Y intensity, rotation, speed, scale, anchor point,
  noise layers, Repeat Edge, shutter angle, motion-blur gamma and
  quality, seed. Preset themes Handheld/Running/Boat/Earthquake/
  Vibrate/Trippy/Springy/Stutter.
- Final Grain: stock presets (70mm/16mm/Super 8 style), per-channel
  grain scale+intensity, Highlights/Midtones/Shadows luminance
  blending, procedural specks/dirt/hair, Time Stepping.
- Black Hole: mass, speed, thickness, density, colour, volumetric
  fog noise scale/octaves/roughness/lacunarity, light bending.
- Aurora / Cubic Fractal / 3D Displace: animated curtains / realtime
  3D fractals / depth-map displacement, all 3D-camera oriented in AE.

## Technique notes (learned, not copied)

- Black hole: integrate photon acceleration ~1.5 h²/r⁵ (h = ray
  angular momentum) along the ray; volumetric disc sampled during the
  march with Beer-Lambert transmittance; Doppler beaming and
  gravitational redshift as artistic factors. Shadow, photon ring and
  lensed far-side disc emerge from the bent march.
- Aurora: slab ray-march through meandering emissive curtains; sharp
  lower edge + exponential top falloff, pink lower fringe, vertical
  ray striations travelling along the band.
- Cubic fractal: Menger cross-fold SDF, Mandelbox box/sphere fold
  with derivative tracking, cube KIFS fold; orbit-trap colouring,
  tetrahedral normals, soft shadows, AO.
- CRT: aperture grille / shadow / slot / LCD phosphor masks, beam
  scanlines whose width follows brightness, barrel bulge, convergence
  error, rolling bar (classic CRT-shader components, e.g. Lottes-style
  pipeline described in public write-ups).
- Halftone: CMYK screens at classic 15°/75°/0°/45° angles, dot area
  coverage (radius = sqrt(amount/pi)), black generation, ink limit,
  misregistration, dot gain.
- ASCII: 5×7 dot-matrix glyphs (own bitmap table) chosen by
  prefiltered cell luma; edge glyphs (| / \ -) from cell gradient.
- Glow: thresholded highlight extraction + multi-scale blur octaves
  weighted by a falloff exponent (1 = inverse-square-ish), stretch
  by anisotropic offset sampling, spectral aberration on the wide
  octave.
- Upscale: EASU-inspired edge-adaptive anisotropic Lanczos-2
  reconstruction from a coarser input grid + RCAS-inspired
  contrast-adaptive sharpening with halo clamp and noise gate
  (FSR 1.0 concepts from public AMD/GPUOpen descriptions).
- Camera shake: multi-octave 1D value noise per axis, sub-frame
  shutter sampling accumulated in gamma space so highlights streak.
- Distortion: iterative advection through a curl+gradient noise field
  (or map luma slope / RG vectors), so warps flow instead of tearing.
- 3D Displace: heightfield ray-march with bisection refinement,
  height-gradient normals, heightfield shadow march.

## Concept errors fixed vs Claude versions

1. CRT: product is CRT Factory with a pixel-grid/mask/bulge control
   set, not a generic "CRT" — rebuilt around vendor controls.
2. Glass: shape/background roles were inverted (see above).
3. Chromatic Aberration: Radial is a twist, not lateral shift.
4. ASCII/Halftone/Easy Glow/Cubic Fractal names: dropped invented
   "LX" everywhere; kept "Crates" only where the product has it.
5. FidelityFX: 6 params and an implied AMD algorithm — now an honest
   spatial reconstruction + adaptive sharpen, described as not AMD FSR.
6. Shader3d plugins used comp-camera symbols (`aurea.comp`,
   `aurea_ray`, layer params, `aurea_depth`) that the GLSL checker
   stub does not provide; rebuilt with own camera controls so all
   passes compile, keeping kind `shader3d`.
7. Every plugin: empty first preset set (app rejects at install),
   sparse params/presets — now 50–65 params, exactly 14 presets,
   Default lists all defaults, finishing section last.

## Limitations (honest approximations)

- No AE comp camera / 3D null / scene depth: Aurora, Black Hole,
  Cubic Fractal and 3D Displace use built-in camera yaw/pitch/FOV/
  orbit controls instead of the host 3D camera. 3D Displace reads
  depth from a map layer (the documented workflow), not scene depth.
- FidelityFX Upscale is NOT AMD FidelityFX/FSR: single-frame spatial
  reconstruction only, no temporal accumulation, motion vectors or
  depth. It cannot invent detail; quality depends on input scale.
- Glow octave pyramid is 3 scales (0.5/0.25/0.125) vs Claude's
  10-octave/23-pass version — wider spread values approximate the
  whole-frame reach with far fewer passes.
- ASCII glyphs are a 5×7 dot-matrix approximation of character sets,
  not a real font; no custom text input.
- Final Grain stocks are our own parameter sets in the spirit of the
  named formats, not measured film-stock data; no trademarked stock
  names used.
- CRT phosphor persistence is faked with a directional trail sample
  (no frame history); Glass refraction is a bevel-heightfield slab,
  not true multi-bounce refraction.
- Black hole spin/frame-dragging and disc physics are artistic.
