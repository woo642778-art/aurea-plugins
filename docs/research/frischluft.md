# Frischluft research (2026-12-19, quality rebuild)

User device test: v1 works but quality far below originals, hard to use.
Rules for the rebuild: research first, proper core algorithm, original
controls first in original order with immediately usable defaults, generic
finishing sections last, own maths (no copied Shadertoy code).

## Sources

- Frischluft Flair for After Effects manual v1.1 (official PDF):
  https://frischluft.com/download/Flair for After Effects Manual.pdf
  — control names/semantics for Amiga Rulez, Box Blur, Glass Sphere, Glow,
  Highlight, Mosaic Plane, Radial Blur, Volumetrics + common parameters
  (Show, Blend, Color Bias, Channel Control, Selection lightness/hue/
  saturation start/end/climax/soften/offset).
- Frischluft Flair description page: http://www.taronites.com/flair/index.php
  — promo look descriptions per effect.
- Lenscare official pages: https://frischluft.digital-noises.com/1/ and /7/
  — Depth of Field (Z-pass, per-pixel distance, aperture shape, highlight
  boost, no glow at depth edges), Out of Focus (constant radius, custom
  aperture image, background distortion, border growing), iris blades
  5/6/8/rounded, highlight boost rationale (clipped footage loses energy).
- Creative COW Lenscare tutorial thread:
  https://creativecow.net/forums/thread/useful-tutorials-on-using-frischluft-lenscare-dept/
  — workflow: depth layer, Radius (iris), focal point = depth grey level
  (default 0 = white sharp), select-depth crosshair, gamma correction off
  for alpha work.
- Bloom pyramid technique: https://www.blowhole.net/articles/bloom.html and
  https://daslang.io/doc/reference/tutorials/vulkan/11_hdr.html
  — soft-knee threshold, downsample pyramid, progressive tent upsample,
  Karis anti-firefly weighting, 13-tap overlapping downsample.
- Screen-space lens flare: https://john-chapman.github.io/2017/11/05/pseudo-lens-flare.html
  — downsample, ghost sampling along vector through centre with threshold +
  edge fade, halo by fixed-length centre vector with cubic window,
  chromatic aberration by channel offsets, blur, composite.
- Bokeh/DOF: https://bartwronski.com/2017/08/06/separable-bokeh/ ,
  http://ivizlab.sfu.ca/papers/cgf2012.pdf ,
  https://www.patreon.com/chrumpet/posts/complex-bokeh-168496553
  — scatter-as-gather (sample accepted if its own CoC covers the pixel),
  polygonal aperture by acceptance region, highlight weighting, separable
  hexagonal bokeh, ringing trade-offs.
- Volumetric light scattering: https://developer.nvidia.com/gpugems/GPUGems3/gpugems3_ch13.html
  — radial march pixel→light, density/decay/weight/exposure, occlusion
  buffer, low-res pass.
- Glass refraction: https://www.scratchapixel.com/lessons/3d-basic-rendering/introduction-to-ray-tracing/adding-reflection-and-refraction.html
  — double refraction entry/exit, Fresnel mix, specular.

## Original control sets (manual) vs v1 gaps

Common to Flair filters: Show (normal / selected footage / selection only),
Blend mode (normal, max weight, screen, overlay, addition, subtraction,
multiply, divide, difference, exclusion, lighten, darken, maximum, minimum,
HSL modes, alpha add/sub/mult/replace, none), Color Bias (enable,
hue/saturation/lightness), Channel Control (enable, R/G/B/A multipliers),
Selection (enable, alternative selection layer, lightness/hue/saturation
start/end/climax/soften/offset). V1 had none of Selection/Color Bias/
Channel Control and only 6 blend modes. Rebuild adds selection + channel
control + color bias where the manual lists them, after the core controls.

- **Glow** (FL Glow): show, radius, amount, gamma (one-way brightness curve),
  aspect, aspect angle, glow mode (standard / angular / box / aberrative —
  aberrative spreads HSL), blend, Glow Selection, Channel Control, Color
  Bias. Attenuation tints. 4 algorithms, sub-pixel radius (no popping).
  V1 gap: single 0.25-scale disc blur = grey mush, no glow modes, no
  selection. Rebuild: soft-knee bright extract → multi-scale pyramid
  (0.5/0.25/0.125) with Karis weighting → tent upsample composite; glow
  modes change kernel shape (standard gaussian-ish, angular, box, aberrative
  HSL hue spread by radius).
- **Highlight**: show, radius, amount, gamma, streak count, angle, blend,
  Highlight Selection, Channel Control, Color Bias. Sparkling streaks from
  selected highlights, sub-pixel. V1 gap: bloom + fake spikes around every
  pixel. Rebuild: bright extract pyramid + directional streak gather along
  streak axes with exponential decay from the bright pass, so streaks only
  emanate from real highlights.
- **Volumetrics**: show, origin, intensity, ray length, radius (falloff,
  invisible outside), contrast, gamma, mode (2 algorithms, one smoother),
  blend, low color / high color / balance, transparency selection, channel
  control, color bias. Per-pixel transparency for the light. V1 gap: march
  existed but no low/high colour, no ray length/radius semantics, banding.
  Rebuild: occlusion-aware radial march at 0.25 scale with jittered samples,
  density/decay/weight/exposure mapping onto ray length/radius/intensity,
  smooth mode = extra tent blur pass, low/high colour balance.
- **Radial Blur** (Radical Blur): show, origin, intensity (1.0 = plain
  blur), strength, start (zoom factor), holdout radius, contrast, gamma,
  gamma correction, mode (normal / aberrative HSL), invert gradient, blend,
  low/high color, color balance, Transparency Selection, Channel Control,
  Color Bias. V1 gap: generic zoom/spin, no aberrative mode, no low/high.
  Rebuild: exponential-distribution zoom gather + spin, aberrative hue
  gradient along the blur, holdout, low/high colour.
- **Box Blur**: radius, aspect, gamma correction (linearise first — "usually
  on, simulates cameras"), outside X/Y assume (border/mirrored/repeated),
  mode (normal / aberrative HSL), invert gradient X/Y, offset layer +
  offset channel + focus (compound blur: per-pixel radius from layer, zero
  at focus value), mask per-pixel. Sub-pixel accurate. V1 gap: disc blur
  passes, no aberrative, no offset layer. Rebuild: true separable 1D box
  kernels with fractional-radius edge weights, H then V, per-pixel radius
  from offset layer/mask, aberrative hue spread.
- **Glass Sphere** (Glas Sphere): origin, direction, radius x/y, refraction,
  antialias, outside assume + outside color, refraction layer, light
  direction, light inclination, light color, diffuse, specular, glossiness,
  back light, fresnel + fresnel curve, material color, color fresnel +
  curve, transparency + transparency fresnel + curve. V1 gap: fake radial
  distortion + rim. Rebuild: analytic sphere, double refraction
  (entry/exit) sampling the layer, Schlick fresnel with curve shaping,
  Blinn specular with glossiness, back light, material/transparency fresnel.
- **Mosaic Plane**: origin, orientation / plane / z-axis (3-axis rotation),
  resolution (sub-pixel box size), origin offset x/y, rotation offset x/y,
  aspect, shear axis, shear strength, antialias, offset layer + alter +
  offset scale. V1 gap: flat tiles + fake perspective. Rebuild: inverse
  virtual-plane projection (ray→plane), cells in plane space with
  sub-pixel resolution, shear, supersampled edges.
- **Amiga Rulez** (Amiga Rules): NOT a CRT/palette effect — v1 was entirely
  wrong. It is the demoscene Zoom Rotator: image tiled/rotated freely on a
  virtual plane, 3-axis rotation. Controls: source layer, origin,
  orientation/plane/z-axis, size, repeat x/y, origin offset x/y, rotation
  offset x/y, aspect, shear axis, shear strength, distance falloff, falloff
  curve, outside X/Y assume (border/mirrored/repeated), outside color +
  alpha, antialias; colour adjusts toward background with distance (fog).
  Rebuild from scratch as zoom rotator plane.
- **Lenscare / Depth of Field**: depth layer (Z-pass), focal point (depth
  grey level, keyframable rack focus), iris radius, iris shape/blades,
  iris rotation, highlight boost, highlight threshold, highlight saturation,
  gamma correction, background distortion, no glow at depth edges.
  V1 gap: max-blur pass mixed by CoC = background bleeds over sharp
  foreground. Rebuild: scatter-as-gather — each tap accepted by its own
  CoC, aperture-shaped acceptance, highlight energy weighting, foreground/
  background separation.
- **Out of Focus**: constant-radius camera blur, custom aperture image,
  background distortion for semi-transparent areas, border growing, gamma
  correction, highlight boost. V1 gap: disc gather, no background
  distortion/border grow. Rebuild: shaped aperture gather with highlight
  weighting, alpha-gradient background bend, edge-extend border growth.
- **Flair**: in the original line-up Flair is the suite name (8 effects
  above); the user's list also names it separately, so it stays as the
  photographic lens-flare effect. V1 gap: analytic sprites only, ignores
  image highlights. Rebuild: screen-space flare from bright pass (ghosts
  through centre, halo ring, chromatic offsets) + point-light core/streaks,
  occlusion from layer alpha at the light.

## Usability rules applied

Core/original controls first in manual order; first screenful must be the
controls a user actually touches (Radius/Amount, Origin/Intensity/Ray
Length, Focal Point/Iris Radius...). Defaults = promo look immediately.
Selection/Color Bias/Channel Control next, generic grade/grain/vignette/
finish last (existing COMMON_PARAMS stay at the end). Sensible ranges in
original units (px, %, degrees), labels with units.

## Rebuild result (v1.1.0)

All 12 rewritten: FL Glow 54p/4 passes (pyramid), Flair 63p/3 (screen-space
ghosts/halo + point core), Lenscare 60p/1 (scatter-as-gather), Depth of
Field 63p/1, Amiga Rules 60p/1 (true zoom rotator), Box Blur 59p/2
(separable fractional box), Glas Sphere 61p/1 (double refraction),
Mosaic Plane 57p/1 (plane-space cells), Highlight 54p/3 (streak gather
from bright pass), Radical Blur 55p/1 (exponential zoom + aberrative),
Volumetrics 60p/4 (occlusion march + smooth tent), Out of Focus 55p/1
(shaped gather + background distortion + border grow). 14 presets each,
validate 0 errors/warnings, GLSL stub compile 23/23 passes. Not yet
device-tested; single-pass bokeh gathers are heavier than v1.

## v3 pass (2026-12-19)

Complete original sets first in manual order, then functional extensions
(138-154 params/effect, 14 presets, version 3.0.0). Completion vs v1.1:
Selection hue + saturation windows (start/end/climax/soften/offset each),
Selection enable + alternative selection layer, Color Bias / Channel
Control enable toggles, full Flair Blend list (max weight, subtraction,
divide, maximum, minimum, hue/saturation/color/luminosity, alpha
add/sub/mult/replace, none — appended after legacy indices so presets
keep working), Show "Selected Footage" mode, Volumetrics transparency
offset, Radical Blur selection climax/offset (previously hard-coded),
manual order fixes (Amiga source layer first, Mosaic origin/rotation
offsets before aspect/shear), manual labels (Blend, lightness start...,
Highlight Intensity, Lenscare Radius/Focal Point). Selection windows are
edge-neutral at full range (0/100 selects everything, per manual).
Extensions behind visible_if section toggles: Matte/Background, Color
(lift/gamma/gain/vibrance/tints), Optics/Detail, Texture/Animation,
Alpha/Output (incl. compare wipe), all wired in a post pipeline with
neutral defaults; presets exercise rotating v3 looks.
Defaults: manual defaults are not published in the sources above, so
promo defaults are kept (notably Lenscare focal point: original default
grey 0 = white sharp with a depth layer; ours 62% suits the no-layer
luminance fallback). Names kept searchable as before (FL Glow, Glas
Sphere, Amiga Rules, Radical Blur; manual: Glow, Glass Sphere, Amiga
Rulez, Radial Blur). Flair (lens flare) has no single original effect —
Flair is the suite name — so it gets the Flair-common sections only.
AE matchNames: none found in public sources (searched 2026-12-19);
docs/aep/mine_frischluft.json records aeMatchName null +
matchNameVerified false rather than inventing names, with manual
aeLabels and scale 2.55 for 0-255 grey-level params vs our percent.
Validate: 12 plugins, 0 errors, 0 warnings; GLSL stub compile 23/23.
Not device-tested.
