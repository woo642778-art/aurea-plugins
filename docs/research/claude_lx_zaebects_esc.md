# Claude rebuild: ProductionCrate LaForge (lx_all) + Zaebects + ElementSupply Co

Combined notes; per-batch detail in claude_lx_a.md, claude_lx_b.md, claude_zaebects_esc.md.

---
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

---
# ProductionCrate (LaForge) rebuild B — research notes (2026-12-19)

14 plugins rebuilt in place in `claude-src/lx_all/` by
`tools/batches/claude_lx_b.py`. Techniques learned from sources below;
all maths, glyph tables and presets are our own. No original code,
presets or assets copied.

## Original names found

Catalog cards/table shorten several names ("Height Relight",
"HyperGlitch", "Long Gradient", "Long Shadow", "Unmult", "Easy
Godrays"); every individual product page uses the "Crates …" form,
which we use as the AE search name — verified per plugin, none of
these 14 genuinely lacks the prefix:

| Slug | Old (Claude) | Original name used | Evidence |
|---|---|---|---|
| crates-height-relight | LX Crates Height Relight | Crates Height Relight | product page title |
| crates-hologram | LX Crates Hologram | Crates Hologram | product page |
| crates-hyperglitch | LX Crates HyperGlitch | Crates HyperGlitch | product page title |
| crates-light-wrap | LX Crates Light Wrap | Crates Light Wrap | product page |
| crates-lightray | LX Crates Lightray | **Crates Easy Godrays** | no "Lightray" product exists; Claude's centre/length/decay/threshold set matches the Godrays product (see below) |
| crates-long-gradient | LX Crates Long Gradient | Crates Long Gradient | product page title |
| crates-long-shadow | LX Crates Long Shadow | Crates Long Shadow | product page title |
| crates-pixelate | LX Crates Pixelate | Crates Pixelate | product page |
| crates-rain | LX Crates Rain | Crates Rain | product page |
| crates-rec-overlay | LX Crates Rec Overlay | Crates Rec Overlay | product page |
| crates-ring-bokeh | LX Crates Ring Bokeh | Crates Ring Bokeh | catalog table (bundle only, no product page) |
| crates-star-flare | LX Crates Star Flare | Crates Star Flare | product page |
| crates-unmult | LX Crates Unmult | Crates Unmult | product page title |
| crates-vhs-master | LX Crates VHS Master | Crates VHS Master | product page |

Sources: productioncrate.com/plugins (catalog + full table, crawled
2026-12-19) and product pages /plugins/crates-height-relight,
/crates-hyperglitch, /crates-unmult, /crates-easy-godrays,
/crates-long-gradient, /crates-long-shadow, /crates-hologram,
/crates-light-wrap, /crates-pixelate---after-effects-plugin,
/crates-rec-overlay, /crates-star-flare, /crates-rain,
/crates-vhs-master; news.productioncrate.com Godrays article
(Threshold mode/amount/smoothness, Length, Exposure, Decay,
Direction, Chromatic Aberration, Quality, Blend, View control list).

## Vendor-documented controls matched first

- Height Relight: depth from luma or depth/Z map; up to 3 lights with
  colour, intensity, shadows, position. Preset themes party /
  minimal graphics.
- Hologram: Colour, Glow, Projection Rays, Chromatic Aberration,
  Scan Lines, Displacement. Preset themes Default/Alarm/Cyberpunk/
  Submarine/Matrix/Warning.
- HyperGlitch: **Amount = how much of the image glitches, Intensity =
  strength**; scale/rotation/speed; art styles (halftone, aberration,
  stripes, jitter) switch while animating; Colour App + thresholds.
  Preset themes Default/Tilted/Multiverse/Jittery/Subtle/Corrupt.
- Light Wrap: foreground + background layer pickers; Background Blur,
  Wrap Width, Blend Mode, Exposure, Tint, Luminance Bias, Linear
  Workflow, Premult.
- Easy Godrays: Length (default 100, negative inverts), Quality,
  Blurring, Tint; older docs add Threshold Mode (Luma/Chroma),
  Threshold Amount/Smoothness, Exposure, Decay, Direction,
  Chromatic Aberration, Blend (Screen/Add), View (Final/Rays Solo).
- Long Gradient vs Long Shadow: both extrude shape/text into a flat
  trail; Gradient fills it with a controlled colour gradient, Shadow
  casts a shadow.
- Pixelate: **independent size, rotation and position per R/G/B
  channel**, luma texture maps dictating where/how pixelation
  applies, optional blur.
- Rain: rain on glass; Depth of Field + Focal Point rack focus,
  Refraction + Refraction Variation, dual Highlight angle/colour,
  Fog Amount, Water Tint; physics Speed/Friction/Wind, droplets
  trickle/pool/stick. Preset themes Windy Lens/Pouring Lens/Macro
  Droplets.
- Rec Overlay: up to **four text elements** (Rec/Play/Rewind/Pause/
  Live/Action Replay, battery High/Medium/Low, HH:MM:SS timecode)
  with position/scale/visibility/offset; Border Thickness/Masking/
  Padding; Footage FX (scanlines, grain, rolling/tracking bar,
  glitches, blur/saturation/tint/sharpen, text shadow/box/border).
  Preset themes Basic REC/Pause/Play, Low Battery, Cam A/B, Tinted
  CCTV, REWIND/PAUSE, Action Replay, Live.
- Star Flare: Streaks, Rotation, Length, Threshold + Smoothness,
  Taper, Brightness, Halo Brightness/Radius, Diffraction with
  separate R/G/B frequencies, hue/saturation, Flicker Strength/Speed,
  Bloom, Falloff, Expand Bounds.
- Unmult: removes black backgrounds from emissive VFX; **Bias**
  controls the transparency threshold; better colour management than
  Add/Screen (effect becomes opaque).
- VHS Master: All Effects master + Noise/Distortion; static, tape
  colour noise, Headswitch Spikes, Splotch Noise, Tracking Noise,
  Flagging, Vertical Shake, Micro Warps, Sharpness/Brightness/
  Contrast, tint/saturation/black borders (4:3), signal echo.
  Preset themes Standard/Clean/Sharp/Camcorder/Retro/Corrupted/
  Streaks/Hue Wobble/Blue Bloom/Black and White.
- Ring Bokeh: no product page (bundle only); catalog: "lens blur
  with customisable out-of-focus light shapes".

## Technique notes (learned, not copied)

- Height relight: heightfield normals from blurred height gradient;
  per-light horizon shadow march toward the light comparing height
  vs ray height (own formulation), Blinn specular, distance falloff.
- Godrays: threshold extraction at half res, then radial accumulation
  toward the light point with power decay and hash jitter (classic
  screen-space light-shaft gather, own weights); parallel mode
  gathers along a direction instead.
- Long trail: march from each pixel back along the cast angle until
  the alpha mask is hit; hit distance drives gradient/fade — crisp
  flat-design edges, jittered steps hide banding.
- Rain on glass (Shadertoy-style technique, own maths): one droplet
  per grid cell, stick-slide sawtooth motion for runners, static
  condensation layer, dome height -> refraction normal, trails of
  beads behind runners, rim darkening + dual specular highlights;
  fog/DOF from a blurred plate pass. A real bead inverts the scene;
  we offset by the dome normal, which reads as lensing without a
  full inversion.
- Ring bokeh: golden-angle gather (<=64 taps) weighted by kernel
  shape — ring inner-radius cut + rim boost (mirror lens), bubble
  rim, polygonal aperture radius modulation by blade count,
  cat-eye squeeze toward frame edges, highlight boost before
  averaging so bright points bloom into the shape.
- Star flare: highlight extraction, per-streak directional gather
  with per-channel length scaling (diffraction frequencies),
  spectral hue rotation along the streak, halo/bloom disc blurs.
- HyperGlitch: row/block hash masks gated by Amount, burst envelope
  over time, art-style weights switching on a style clock.
- VHS: signal-path order — warp (flagging/tracking/head-switch/
  micro-warps) and chroma delay/blur in pass 1, then noise family
  (static, colour, splotch, tracking, spikes, dropouts) and level/
  colour degradation in pass 2.
- Rec Overlay: own 5x7 bitmap glyphs generated in the generator;
  timecode digits computed from time + offset; battery icon SDF.
- Unmult: alpha from max channel (black) / 1-min (white) / key
  distance (colour), straight colour recovered by division, despill
  toward luma near transparent edges.

## Concept errors fixed vs Claude versions

1. Lightray: no such ProductionCrate product — the effect is Crates
   Easy Godrays; renamed and rebuilt around its documented controls
   (Length default 100/negative inverts, Threshold Mode, Decay,
   View Rays Solo). Param id `length` is a GLSL reserved word and
   failed pack check; id is `rayLength`, label "Length (%)".
2. HyperGlitch: Amount/Intensity were conflated; now Amount gates
   the glitched fraction of rows/blocks, Intensity scales strength,
   and halftone/stripe styles switch over time as documented.
3. Pixelate: Claude had one shared cell; original is per-channel
   size/rotation/position plus luma-map cell sizing — implemented.
4. Rec Overlay: Claude was a fixed HUD; original is four free text
   elements + border system + Footage FX — rebuilt as such.
5. Rain: Claude leaned on falling streaks; original is droplets on
   glass with refraction/DOF/fog — streaks are now an optional
   extra, default off.
6. Star Flare: Claude used 21 passes; now 3 (extract / streak
   gather / composite) with diffraction frequencies and halo.
7. Unmult: Bias is now the first control; white/colour key modes,
   despill and edge refine added; alpha recovery is exact division.
8. Every plugin: empty first preset set (app rejects at install),
   sparse params/presets — now 50–65 params, exactly 14 presets,
   Default lists all defaults, finishing section last. Stale shader
   files (main.frag, pass3..pass21) removed by the generator.

## Limitations (honest approximations)

- No frame history: VHS/Rec tracking and Rain trails are procedural
  per-frame, not simulated tape/droplet state; droplet pooling and
  merging are faked with coverage max().
- Ring Bokeh gather radius comes from the destination pixel's CoC
  (no scatter), so foreground bokeh does not bleed over sharp
  background the way a true lens blur does; depth is a supplied map
  or radial falloff, not scene depth.
- Height Relight shadows are a heightfield horizon march, not true
  3D occlusion; lights are point lights in layer space.
- Godrays are screen-space: occluders outside the frame or depth
  cannot block rays.
- Rec Overlay text is a 5x7 bitmap font with fixed element strings
  (no custom text); date is fixed, timecode is procedural.
- Long Gradient/Shadow trail softness is mask-based; very long
  trails at low quality can band (quality raises march steps).
- Light Wrap without a background layer wraps a solid colour;
  wrap band is estimated from an alpha ring sample, not a true
  distance transform.

---
# Zaebects + Element Supply Co rebuild — research notes (2026-12-19)

6 plugins rebuilt in place by `tools/batches/claude_zaebects_esc.py`:
`claude-src/Zaebects_Bundle/{zb-jpeg-glitch,zb-modulation,zb-physarum,zb-signal}`
and `claude-src/ElementSupply_Co/{esc-glitchify,esc-polytrace}`.
Techniques learned from sources below; all maths and presets are our own.
No original code, presets or assets copied. No partial files from earlier
attempts existed (no generator/notes), so this is a fresh generator
following the `claude_lx_a.py` plumbing style.

## Original names found

| Slug | Old (Claude) | Original name used | Evidence |
|---|---|---|---|
| zb-jpeg-glitch | JPEG Glitch | **JPEG glitch** | aescripts product title "JPEG glitch" (Zaebects); ToolFarm card prefixes vendor "Zaebects JPEG Glitch" |
| zb-modulation | Modulation | **Modulation 2** | aescripts/aaeplugins current product "Modulation 2" (v2.1, 4 new colour modes + adjustable lowpass); bundle copy lists Signal, Physarum and Modulation 2 |
| zb-physarum | Physarum | Physarum | aescripts bundle copy, aaeplugins product page |
| zb-signal | Signal | Signal | aescripts product "Signal", bundle copy |
| esc-glitchify | Glitchify | Glitchify | ProVideo Coalition / Cinema Spice product coverage |
| esc-polytrace | Polytrace | Polytrace | no vendor/product page found in web search; kept existing name (see limitations) |

Sources: aescripts.com tag/trending listings (JPEG glitch, Modulation 2,
Signal, Zaebects Bundle), toolfarm.com/buy/zaebects_jpeg_glitch and
/buy/zaebects_modulation, aaeplugins.com/plugins/modulation-2, /physarum,
prproplugins.com Signal + Modulation 2 pages, provideocoalition.com
glitch roundup (Glitchify by Mikey Borup / Cinema Spice: pixel sort,
channel scale, RGB split, block shift, transform glitch), styleframe.ai
Glitchify overview (speed/oscillation animation system).

## Vendor-documented controls matched first

- JPEG glitch: compression quality, Broken Bytes, Quantization Table
  Values (any of 64 QTC positions, zig-zag) with checkbox toggle,
  Random Value Replacement (count + max random value), advanced/broken
  tools. Vendor notes Broken Bytes differs Mac vs Windows (real byte
  stream); ours is deterministic per seed.
- Modulation 2: Omega (wave scale), Phase (how much waves react to
  colour), Distortion (number of waves), Direction/Orientation,
  five colour modes (Greyscale, RGB, CMY, CMYK, HSV), three lowpass
  checkboxes + one adjustable lowpass (vendor tip: cutoff ~0.004 with
  Distortion 1000 gives the blurry look — kept as a preset theme).
- Signal: authentic analog transmission emulation — encodes to a
  modulated signal separating luminance/chrominance and decodes back;
  many parameters, several noise types, TV bend, VHS colour smearing.
- Physarum: organic slime-mould growth reacting to comp layers,
  expression-driven masks, small parameter changes reshape the network.
- Glitchify: Glitchify Amount with Speed/Oscillation burst timing,
  transform glitch, block shift, RGB split, channel scale, pixel sort.
- Polytrace: no public control list found; kept Claude's inferred
  low-poly set (polygon size, randomness, subdivision, fill, wireframe,
  vertex dots, custom points) and extended it.

## Technique notes (learned, not copied)

- JPEG: real pipeline — RGB→YCbCr, 8×8 blocks, forward DCT,
  divide-by-quantization-table and round (the lossy step), zig-zag
  order. Pass 1 stores dequantized coefficients (one texel per
  coefficient, 64-tap DCT); pass 2 damages coefficients in raster
  order (broken bytes, DC drift after stream errors, desync block
  shift, AC garbage streaks, restart-marker segments, truncation,
  overflow wrap vs clamp) and inverse-transforms (64 taps).
  Chroma subsampling is approximated by killing high-frequency chroma
  coefficients per mode (4:4:4/4:2:2/4:2:0/4:1:1).
- Modulation: brightness-as-frequency FM. Colour-mode channel values
  are lowpass-blurred in a half-res pass; the carrier phase is bent by
  the (optionally lowpassed) value per channel, giving contour-like
  wave lines that follow image brightness. Line/band/displacement
  styles, channel-switch permutations, phase spread.
- Physarum: Jeff Jones agent model (three forward sensors at sensor
  angle/distance, turn by rotation angle, deposit, diffuse, decay) is
  the reference behaviour; AUREA shader passes have no persistent agent
  state, so the trail field is procedural — domain-warped ridged fbm
  plus Voronoi veins, growth front from spawn shape (disc/ring/line/
  colonies), attractors/repellers, layer-luma guidance, deposit/decay
  contrast shaping, relief shading from the field gradient, glow pass.
- Signal: true composite encode/decode. Pass 1 warps geometry (bend,
  jitter, h-hold, roll), converts to YIQ and modulates chroma onto a
  subcarrier (line-alternating phase, frame phase for dot crawl).
  Pass 2 separates with a 25-tap horizontal FIR (luma lowpass, chroma
  bandpass demodulation), 2/3-line comb options, PAL delay-line chroma
  averaging, chroma delay/bandwidth, cross-colour leakage; ghost,
  noise, snow, interference and dropouts are injected into the
  composite waveform before decoding. Pass 3: hue/saturation/gain,
  black level, white clip, sharpening, scanlines, blanking bar,
  signal-loss snow.
- Glitchify: burst gate from Speed/Oscillation (hash per cycle with
  envelope), whole-layer transform jump + scale pop, three scales of
  block shift, line tears, tracking waves, directional pixel-sort
  streaks (extreme in-threshold sample pulled along sort direction,
  24 taps), per-block channel swap/invert/data blocks; pass 2 RGB
  split with jitter, channel scale, bit crush, invert flashes,
  flicker, scanlines, digital noise, burst-timing debug view.
- Polytrace: jittered-grid vertices (hash + noise drift), per-cell
  diagonal choice (auto/NW-SE/NE-SW), barycentric triangle test,
  centroid colour from a half-res blurred pass, vertex-gradient fill,
  adaptive half-cell subdivision where local variance is high, facet
  shading from vertex-luma heights, barycentric wireframe, vertex
  dots, custom anchor points pulling the colour sample.

## Concept errors / bugs fixed vs Claude versions

1. Modulation → **Modulation 2** and JPEG Glitch → **JPEG glitch**
   (exact current product names for AE search).
2. Every plugin had one empty preset `set:{}` (app rejects install) —
   including the Glitchify/Polytrace quality references. Now exactly
   14 presets each, Default lists all scalar/colour/point defaults.
3. Sparse params (27/31/60/43/53/38) → 56/56/64/63/63/59 functional
   params, original controls first, neutral finishing section last,
   version 2.0.0, ids/kind unchanged.
4. Modulation's 16-pass prefix chain and Physarum's stale unreferenced
   `sim*.comp` compute files removed; JPEG 5 passes → 2 (real DCT
   coefficient texture), Signal 3 passes kept but rebuilt as true
   composite encode/FIR-decode/finish.

## Limitations (honest approximations)

- JPEG glitch does not produce or parse an actual JPEG byte stream;
  broken bytes/errors act on DCT coefficients deterministically, so
  results differ from the original (and are platform-stable). Chroma
  subsampling is coefficient-domain, not sample-domain.
- Modulation 2 phase bending uses the lowpassed value field, not a
  true scanline phase integral of the modulated signal.
- Physarum has no persistent agents/trail history (no feedback in
  AUREA shader passes): the network is a procedural field with a
  growth front, so it cannot truly forage, connect food sources over
  time, or react to layer changes frame-to-frame. Expression-driven
  masks are not available; layer guidance + attractors approximate it.
- Signal is a single-field composite model: no interlace field
  pairing, no RF/tape transport physics; bend/roll are geometric.
- Glitchify pixel sort is a directional extreme-sample streak, not a
  true per-row sort of a thresholded run.
- Polytrace: no vendor documentation found, so name/controls are
  inferred from the existing build; triangulation is jittered-grid
  (not Delaunay), custom points pull colour samples rather than
  becoming true mesh vertices.

