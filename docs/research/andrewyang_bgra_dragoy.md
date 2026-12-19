# Research: AndrewYang / BGRA Entertainment / Dragoy (quality rebuild)

Date: 2026-12-19. User feedback: v1 worked but looked far below the
originals. Method: vendor/catalogue pages for the original control sets and
promo look; Shadertoy-style technique references for the core algorithms.
No Shadertoy code was copied — techniques only, own maths throughout.

## Key corrections vs v1

- **Tracery is not contour tracing.** It is a TouchDesigner-style blob
  tracker: pick a colour, it tracks coloured regions per frame and draws
  bounding boxes, coordinate text, connection lines, centre markers and
  arrows (up to 512 objects). v1 drew glowing contour lines — wrong effect.
- **Bevelizer is matcap-driven.** Shape source (Luma / Alpha / Height Map),
  threshold, editable bevel curve (up to 16 points), 82 matcap presets in
  five families (Crystals, Matte, Metallic, Plastic, Stylized), bevel size,
  Gaussian smoothness, height/direction -100..+100 (negative = inset),
  360° environment rotation, MatCap vs Planar mapping, randomize.
- **YY_* are simple, clean generators**, not heavy stylizers. The promo look
  is crisp vector-clean graphics over the layer. v1 buried them under
  generic finish/glow defaults.
- **RetroDither**: 20 hardware palettes (CGA, ZX Spectrum, C64, Apple II…),
  12 dither methods (error diffusion family + ordered Bayer), downscale
  0–8x, threshold, grayscale pre-conversion, serpentine scanning, external
  palette from an image.
- **L3tt3rM4pp3r2**: textmode/ASCII mapping with built-in VGA/CGA symbol
  presets, custom symbol textures, Cl34rTyp3 letter interpolation,
  brightness control, simple colour modes, supersampling, texture
  interpolation, scale/filter controls.

## Per-effect original controls (documented)

### YY_Ramp (YY_Ramp+)
AE Gradient Ramp extended: start/end point, start/end colour, opacity per
colour, shapes Linear / Radial / Angle (conical sweep) / Reflected /
Diamond, ramp midpoint slider, ramp scatter (randomisation to break
banding), 20+ blend modes.

### YY_HexTex
Anchor point, hexagon diameter, angle, border thickness, border hardness,
colour, alpha, Invert Alpha (filled cells instead of lines), 20 blend
modes, Clip RGB (source layer as alpha matte). Tech honeycomb backgrounds.

### YY_MagicKey
Deliberately short panel: Background Color, Crush Transparent (more =
more keyed out), Crush Opaque (more = more opaque remainder), Despill
Amount, Despill Size (border width to despill, 0 = none … 1 = whole
image), Output: Source / Alpha Matte / Despill Matte / Final Output.

### YY_ShockRing
Ring graphic generator: centre, radius, expansion (thickness), feather,
opacity, two colours (outer/inner), blend modes None / Normal / Add /
Stencil Multiply / Multiply+Alpha, scatter (noise on the ring), smooth
interpolation toggle. Shockwaves, HUD circles, motion graphics.

### YY_Voronoi (v2)
Offset, Grid Size, Color Calculation (Square Distance = default fast,
Absolute Distance = high-contrast linear falloff, Edge Distance, Discrete
mosaic), Distance Metric (Euclidean organic / Manhattan 45°), Contrast 1,
Dispersion, Use Image To Disperse (black = none, white = full), Evolution,
Evolution Period (seamless loop rotations, 0 = no loop), Repeat X/Y
(tiling cells, 0 = none), Random Seed, blend mode, RGB Only.

### L3tt3rM4pp3r2
Textmode presets (VGA/CGA BIOS symbol sets…), custom texture symbol sets,
Cl34rTyp3 interpolation, brightness, colour modes (mono / tinted / full),
supersampling, texture interpolation, scale and filter parameters.

### RetroDither
20 palettes incl. hardware (CGA, ZX Spectrum, C64, Apple II) and adaptive,
12 methods: Floyd–Steinberg, Jarvis–Judice–Ninke, Stucki, Atkinson,
Burkes, Sierra, Stevenson–Arce, ordered Bayer…, downscale up to 8x,
threshold, grayscale conversion, serpentine scan, external palette image.

### Bevelizer
Shape Source (Luma / Alpha / Height Map) + threshold, bevel curve editor
(16 points), 82 matcaps (Crystals 10, Matte 31, Metallic 11, Plastic 12,
Stylized 18), custom matcap creator, bevel size, smoothness (separable
Gaussian), height -100..+100, environment rotation 360°, MatCap/Planar
mapping, randomize (smart jitter / full shuffle).

### Tracery
Colour keying with threshold + blur, mask preview, bounding boxes
(border, fill opacity, corner segments), X/Y coordinate text, centre
markers (dot / plus / cross, size, colour), connection lines (Sequential /
Star / Full mesh / nearest), arrows (size, angle, position along line,
fill), quality presets, up to 512 objects/layer.

## Technique references (learned, not copied)

- Voronoi: F1/F2 tracking in a 3×3 neighbourhood; F2−F1 is zero on cell
  borders but grows unevenly — exact border distance is the minimum over
  perpendicular bisectors between the nearest site and the others
  (two-pass). Metrics: Euclidean / Manhattan / Chebyshev change boundary
  shape. Smooth Voronoi via polynomial smooth-min. (iq's voronoi articles /
  Shadertoy ldl3W8, llG3zy lineage; Blender Cycles voronoi notes.)
- Hex tiling: two offset mod() grids, keep the nearer centre; hexagon
  distance `max(dot(|p|, (0.5, √3/2)), |p|.x)` gives 0.5 on the wall —
  crisp AA borders from true distance, not cell-local approximations.
- Ordered dithering: Bayer matrices are recursive
  `B2n = [[4Bn, 4Bn+2],[4Bn+3, 4Bn+1]]`; add `(B/N² − 0.5) / levels`
  before quantising. Blue noise / interleaved gradient noise gives a
  less regular threshold. Palette matching should be perceptual
  (weighted RGB / OKLab-ish), not raw RGB distance.
- Error diffusion is inherently sequential; in a fragment shader it can
  only be approximated (neighbour-error feedback), so ordered methods are
  exact and diffusion methods are labelled approximations in-shader.
- MatCap: view-space normal XY remapped −1..1 → 0..1 samples a lit-sphere
  image; centre = facing camera, rim = grazing. Procedural matcaps can be
  generated analytically (env gradient + key spec + fresnel rim + bands)
  per material family.
- Chroma key: CbCr-plane distance (similarity circle + smoothness ring)
  and/or Vlahos colour difference `excess = G − mix(R,B)`; despill caps
  the key channel at the other channels' level, strongest near the matte
  edge; crush = matte black/white clip curves.
- Blob tracking overlay: threshold → binary mask → connected regions →
  bbox/centroid per region → SDF-drawn boxes, markers, segment lines,
  digit readouts. A fragment shader cannot run connected components, so
  we approximate with a tracking grid: each cell estimates its blob
  centroid/bbox from mask samples; boxes/markers/lines/digits are SDFs.
- Ring SDF: `abs(length(p) − radius) − thickness/2` with smoothstep
  feather gives analytic AA; scatter displaces radius by angular noise.

## Sources

- https://aescripts.com/authors/andrew-yang
- https://pluginlane.com/plugin/yy-hextex/
- https://pluginlane.com/plugin/yy-shockring/
- https://pluginlane.com/plugin/yy-voronoi-2/
- https://www.toolfarm.com/buy/yy_voronoi/
- https://aaeplugins.com/plugins/yy-ramp-plus/
- https://anyplugins.com/plugin/yy-magickey
- https://aescripts.com/authors/bgra-entertainment
- https://pluginlane.com/plugin/retrodither/
- https://pluginlane.com/plugin/l3tt3rm4pp3r2/
- https://www.toolfarm.com/buy/l3tt3rm4pp3r2/
- https://aaeplugins.com/plugins/bevelizer/
- https://aaeplugins.com/plugins/tracery/
- https://docs.derivative.ca/Blob_Track_TOP
- https://blog.maximeheckel.com/posts/shading-motion/
- https://pixelartcode.uk/posts/bayer-dither-math
- https://www.teachme.sh/shader-programming/cellular-noise
- https://www.clicktorelease.com/blog/creating-spherical-environment-mapping-shader/
- https://mrscandrett.github.io/lessons/technical-elements/camera/green-screen-chroma-key.html
