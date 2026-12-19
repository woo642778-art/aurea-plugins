# Cycore CC rebuild research (71 effects)

Generator: tools/batches/claude_cycore.py (+ cc_part_a..f, claude_cycore_common). Original CC controls first in documented order, extensions after, common finishing last; 50-65 params, 14 presets, version 3.2.0. Per-group notes merged below.

---

# CC part A research (Ball Action, Bubbles, Drizzle, Glue Gun, Hair,
# Mr. Mercury, Particle Systems II, Particle World, Pixel Polly, Rainfall,
# Scatterize, Snowfall)

Method: existing manifests in `claude-src/cycore_cc_all/<slug>/plugin.json`
(previous Claude build: original AE control names/order, only 2-28 params,
0-4 presets) cross-checked against web docs/tutorials below. Original
controls kept first, in original order, with original labels/ranges;
extensions follow; common finishing appended by the framework. Promo
defaults are used only where the original default is identity/invisible
and are noted per effect. No original or Shadertoy code copied; all maths
is own analytic per-pixel gather (bounded loops, no simulation state).

Sources consulted (2026-12-19):
- Simulation effect control tables (names, menus, defaults, ranges) for
  Ball Action, Bubbles, Drizzle, Hair, Mr. Mercury, Particle Systems II,
  Particle World, Pixel Polly, Rainfall, Scatterize, Snowfall:
  https://wiki.methodox.io/Editors/DivookaMotionEditor/Effects/Simulation/index.html
  (simplified menus in places; fuller menus from the existing manifests
  were kept where they match the AE panels, e.g. Ball Action Twist
  Property, Rainfall/Snowfall Extras, PSII Opacity/Color Map).
- AE 24.2 CC Ball Action rework (Coloring, Shading -75, Scatter Motion,
  Displace + Displace Property added; Instability State renamed):
  https://code.reedpeople.com/tehgreedo/effectcraft/src/commit/26dc7b3a5e6a40e13c83665dffaf5fc41aedf7bf
  and tutorial usage (Grid Spacing 3-15, Ball Size 20-100, Scatter ~1000
  for explosions, X15Z/XY15Z = Z rotates 15x per X/XY rotation):
  https://community.adobe.com/questions-529/cc-ball-action-effect-49138
- Cycore FX manual (Glue Gun concept: brush paints blobby reflective
  glue/toothpaste along animated Brush Position; Paint Style Plain =
  static toothpaste, Wobbly = liquid moving stroke; Simulation menu
  contents): http://cycorefx.com/downloads/cfx_hd_std/CycoreFX%201.6%20Manual.pdf
  and HD manual: http://www.cycorefx.com/downloads/cfx_hd_std/CycoreFX%20HD%201.7.1%20Manual.pdf
- CC Mr. Mercury usage (Producer, Direction, Velocity, Birth Rate,
  Longevity, Gravity, Extra, Animation, Blob Influence, Influence Map
  Blob In for transitions, Blob Birth/Death Size):
  https://creativecow.net/forums/thread/cc-mrmercury-as-transitionae/
- CC Particle World structure (Birth Rate/Longevity, Producer Position +
  Radius X/Y/Z, Physics Animation/Velocity/Gravity/Resistance/Extra,
  Particle Type/Birth+Death Size/Color/Transfer, floor, camera; smoke =
  Direction Axis + negative Gravity + Faded Sphere growing):
  https://eduhakimov.github.io/animatsiya/en/2_Laboratoriya_ishlari/20_Particle_systems_yordamida_tutun_yomgir_olov_yoki_chang_effe.html
- CC Pixel Polly (shatters layer into polygons; Grid Spacing = piece
  size, Force Center = explosion origin, Force + Direction Randomness):
  https://www.beanmediaproductions.com/project/how-to-use-cc-pixel-polly-in-adobe-after-effects/
- Adobe Help simulation overview (CC Rainfall/Snowfall replace obsolete
  CC Rain/Snow; common Light/Material controls):
  https://www.manua.ls/adobe/after-effects/manual?p=558

Concept notes / fixes vs the previous build:
- Ball Action: grid of sphere-shaded balls sampled from the layer;
  Scatter offsets balls (Instability State = scatter phase, Scatter
  Motion extension animates it), Twist rotates ball positions by a
  per-ball property value, Rotation Axis foreshortens/rotates the grid
  in pseudo-3D with depth-scaled ball size. AE 24.2 Coloring/Shading/
  Displace(+Property) added as first extensions. Gather is 5x5 local
  cells + 24 ring candidates so large Scatter still finds balls.
- Bubbles: hash-grid bubbles rise with wobble sway + elliptical squash;
  inside each bubble the layer is reflected (Inverse = flipped through
  centre, World = chrome-ball mirror), plus soap-film iridescence, rim
  and glint. Wobble Amplitude default corrected 6 -> 5, Shading Type
  default None (was Lighten).
- Drizzle: expanding ring-wave height field from hash-placed drips
  (analytic gradient), refracting the layer with Blinn-Phong glisten and
  splash crowns. Defaults corrected to panel values (Longevity 1,
  Displacement 5 -> promo 14, Ripple Height 30, Light Height 25,
  Ambient/Diffuse 0, Specular 20, Roughness 0.05 on the 0.001-0.5
  scale). Optional falling rain streaks are an extension.
- Glue Gun: NOT an alpha-edge effect. Original paints a blobby
  reflective stroke following keyframed Brush Position. AUREA has no
  keyframe-trail state, so the stroke is reconstructed analytically as a
  metaball trail along a path from Stroke Start (extension) to Brush
  Position, revealed over Time Span; Path Style extensions (Arc, Sine
  Writing, Circle, Lissajous) give writing-like strokes. Plain = static
  toothpaste, Wobbly = blobs orbit the path. Reflection mirrors source.
- Hair: strands grow from roots where source alpha / Hairfall Map
  passes, droop under Weight, curl, wind sway, anisotropic-ish tangent
  shading, root-to-tip taper/tint. Defaults corrected (Weight 0.2,
  Density 100, Color #594026, Brightness 100 added, Color Inheritance
  0 -> promo 55). There is no Map Property in the original Hairfall Map
  group, so it was removed; map value is luminance/alpha of Map Layer
  (or source), Map Softness blurs it.
- Mr. Mercury: metaball field from up to 64 analytic blobs emitted in
  the Producer ellipse; Animation menu velocities (Explosive, Twirl,
  Vortex, Fire, Direction, Jet, ...), gravity/resistance, Influence Map
  threshold shaping (Blob out/in/in&out/sharp/constant), refraction by
  field gradient, metal specular. Radius defaults kept from existing
  build (40/40).
- Particle Systems II: up to 64 analytic particles, full Particle Type
  menu as SDF sprites (Line streak, Star, shaded/faded spheres, Bubble,
  polygons, Cube/TetraHedron facets, Lens family refracts), Opacity Map
  and Color Map (incl. Origin = colour at birth point), Transfer modes.
  Composite With Original is an extension (original replaces the layer).
- Particle World: 3D producer + own Effect Camera (Distance/Rotation/
  FOV), perspective projection, floor grid, Floor is Ice/Glue/Bounce
  (analytic), depth-cue fade/fog, textured types sample Texture Layer.
  The full original panel exceeds the 65-param budget, so Options-dialog
  items were trimmed: Direction/Gravity axis vectors became a single
  Direction Angle extension, custom opacity/color maps, Scatter,
  Texture Time, Initial Rotation, Bounce Random/Spread and Depth Cue
  Distance were dropped (behaviour approximated in-shader).
- Pixel Polly: pieces blown from Force Center with falloff, gravity,
  spinning/flip shading, depth sort. Defaults corrected (Force 100,
  randomness 10, Grid Spacing 10, Object Polygon; Spinning promo 90).
  Gather is 5x5 local + 24 ring candidates along the travel direction.
- Rainfall: 3 depth layers of falling streaks, wind slant, Refracting
  vs Soft Solid appearance, Influence (luma-driven opacity), Embed
  Depth occlusion approx., ground splash rings. Defaults corrected
  (Color #CCCCCC, Size promo 1.6, Spread promo 15).
- Scatterize: original label is "Scatter" (was "Amount"), default 0 is
  identity so promo default 65. Pieces scatter/twist (Right Twist for
  rightward pieces, Left Twist for the rest), transfer modes incl.
  Alpha Add; 5x5 + ring gather.
- Snowfall: 3 depth layers of tumbling flakes (Flake Flatness squash,
  stochastic wiggle), crystal/puff/disc shapes, ground accumulation.
  Defaults corrected (Speed promo 160, Wind 25, Variation Wind 50,
  Spread promo 15, Wiggle Amount 2/Frequency 1, Transfer Composite).

Limitations (honest): no simulation state, so particle counts are capped
at 64 analytic particles/blobs per pixel gather (Birth Rate x Longevity
maps onto that cap); Ball Action/Pixel Polly/Scatterize gathers can miss
pieces displaced far beyond the ring-candidate reach at extreme values;
AE Lights / comp camera have no AUREA equivalent (Using = AE Lights
falls back to a point light at Light Position; Particle World uses its
own Effect Camera); Glue Gun stroke follows the analytic path, not a
recorded brush trail; Hair strand count is bounded by the 7x7 root
gather, so very long hair at high density thins out.

---

# CC part B research — Bend It, Bender, Flo Motion, Griddler, Lens,
# Page Turn, Power Pin, Ripple Pulse, Slant, Smear, Split, Split 2

Sources (accessed 2026-12-19):
- CycoreFX 1.6 / HD 1.7.1 / HD 1.8.1 manuals (cycorefx.com): control
  names, order, semantics for every effect below.
- Methodox wiki "Distort Effects" (wiki.methodox.io): AE control kinds,
  slider/typed ranges and defaults, cross-checked against the manuals.
- Adobe Help "Distort effects" lists all twelve as bundled CC effects;
  tutorials (Video Copilot glass orbs, sticker-peel and fisheye guides)
  for promo looks. No code copied anywhere; all maths written here.

## Per effect (original controls first, in order)

- **CC Bend It** — Bend (angle, default 0; promo 55), Start
  (50%/20%), End (50%/80%), Render Prestart (None/Static/Bend/Mirror,
  default Static), Distort (Legal/Extended). Manual: Legal does *not*
  render beyond End, Extended renders to the layer extent (promo
  Extended). Core: exact circular-arc inverse map around the centre of
  curvature, rigid continuation past End, prestart modes incl. Mirror
  reflection across the Start line. Concept fix vs previous build:
  Legal previously only clamped the angle and still rendered past End.
- **CC Bender** — Amount (-200..200 typed, default 0; promo 35), Style
  (Bend/Marilyn/Sharp/Boxer), Adjust To Distance (default off), Top
  (50%/0%), Base (50%/100%). Core: inverse shear along the Base->Top
  axis with the four documented profile shapes (parabolic continuing
  straight past Top, raised-cosine Marilyn between fixed ends, linear
  Sharp kink, smoothstep Boxer S).
- **CC Flo Motion** — Finer Controls (off; amounts 20x finer), Knot 1
  (25%/50%), Amount 1 (50), Knot 2 (75%/50%), Amount 2 (-50), Tile
  Edges (on, mirrored tiling), Antialiasing (Low/Medium/High, default
  Medium), Falloff (default 2). Amount typed range is -400..100:
  positive pulls/sucks into the knot, negative pushes out (range sign
  fixed vs previous build). Core: sequential inverse radial warp per
  knot, rational falloff, rotated-grid supersampling for AA.
- **CC Griddler** — Horizontal Scale, Vertical Scale (100; negative
  mirrors, per manual), Tile Size (10), Rotation (0; promo 28), Cut
  Tiles (on per manual: tiles render only their normal size, leaving
  gaps). Promo scales 72 so tiles read immediately. Core: per-tile
  inverse rotate/scale about each tile centre, AA cut edges.
  Extensions add per-tile random/checker/property-driven rotation and
  scale (property sampled at tile centre), borders, bevel light.
- **CC Lens** — Center, Size (default 50, typed 0..400), Convergence
  (default 0; promo 55). Concept fix: at Convergence 0 the effect is
  identity, so the image outside the lens stays original (previous
  build cut everything outside the circle to transparent); cut-out is
  now an "Outside Lens" extension mode. Core: ball-lens radial remap
  (centre magnified, rim compressed) for positive convergence, pinch
  power curve for negative, glass rim/reflection/highlight shading.
- **CC Page Turn** — Controls (Classic UI/Top Left/Top Right/Bottom
  Left/Bottom Right corners), Fold Position (70%/70%), Fold Direction
  (315deg = -45), Fold Radius (default 20; promo 45), Light Direction
  (-45), Render (Front & Back Page/Back Page/Front Page), Back Page
  layer, Back Opacity (75), Paper Color (white). Fold Direction is the
  fold-line angle; the peel normal points toward the peeled corner.
  Core: exact cylinder curl — flipped back over flat page, back and
  front halves of the curl composited front-to-back, cylinder diffuse
  + specular, cast/contact shadow, paper edge. Corner UI places the
  fold so the chosen corner lands on Fold Position.
- **CC Power Pin** — Top Left, Top Right, Bottom Left, Bottom Right
  (identity corners; promo trapezoid), Perspective (100 = natural,
  0 = counteract perspective), Unstretch (reverse pins), Expansion (%)
  Top/Left/Right/Bottom (0). Core: exact inverse homography blended
  with closed-form inverse bilinear patch by Perspective; Unstretch
  uses the forward map. Extensions: quad transform, grid/edge/marker
  overlays in pin space, foreshortening shade.
- **CC Ripple Pulse** — Center, Pulse Level (animate) (default 0;
  promo 60), Time Span (sec) (1), Amplitude (100, typed -1000..1000),
  Render Bump As Well. In AE the waveform is the keyframed history of
  Pulse Level over the Time Span; a shader cannot read past parameter
  values, so Pulse Level scales an analytic damped wave train whose
  phase advances with time/Time Span, and an Auto Pulse extension
  simulates keyframed pulsing. Render Bump As Well writes the bump
  height into alpha (for downstream glass/bump use). Displacement is
  the analytic slope of the height field; crest highlight + caustics.
- **CC Slant** — Slant (default 0; promo 35), Stretching (off),
  Height (100), Floor (50%/100%), Set Color, Color (matte colour for
  cast shadows). Without Stretching the column keeps its length and
  swings around the floor (flat at +-100, flips beyond); with
  Stretching it shears. Extensions: shadow blur/opacity, height
  gradient/fades, floor reflection, perspective, bend, sway.
- **CC Smear** — From (35%/50%), To (65%/50%), Reach (50, -100..100),
  Radius (50, typed 0..4000). Core: the brush travels From->To
  carrying pixels; the flow is integrated backwards with RK2 steps so
  the map is a diffeomorphism (never folds/tears). Extensions: brush
  shape/falloff curves, multi-stroke, curved drag path, turbulence,
  streak blur along the drag, edge pinning.
- **CC Split** — Point A (25%/50%), Point B (75%/50%), Split (50,
  typed 0..1000). **CC Split 2** — same points, Split 1 / Split 2
  (50/50, one opening per side). Core: elliptical opening between the
  points (profile extensions: rectangle/lens/triangle), pixels beside
  it pushed aside by a monotone falloff so nothing folds, AA gap edge
  with bevel light, optional gap colour and ragged tear edge.

## Shared extension section (all twelve)
Seed, Quality (blur taps), Edge Mode (Transparent/Extend/Wrap/Mirror),
Edge Feather, Sample Softness, Chromatic Aberration (along the
displacement), Sharpen, Effect Opacity, Noise Warp/Scale/Speed, View
(Result/Displacement/Alpha Matte/Original), Background
(Transparent/Color/Original) + colour/opacity. Sampling is
premultiplied throughout so displaced edges stay clean; margins cover
the displacement (400-1200 px).

## Limitations
- Ripple Pulse cannot read keyframe history (see above).
- Page Turn back page uses the connected layer if present, else Paper
  Color blended by Back Opacity over the front image.
- Griddler Tile Size is % of layer width (previous build's mapping
  kept); exact AE tile-size units are undocumented.
- Single pass per effect; softness/CA/sharpen are in-pass taps capped
  by Quality (<=64 taps total in the blur path).

---

# CC rebuild part C — research notes

Effects: Blobbylize, Block Load, Burn Film, Glass, HexTile, Kaleida,
Light Burst 2.5, Light Rays, Light Sweep, Mr. Smoothie, Plastic, RepeTile.
Generator: `tools/batches/cc_part_c.py`. All maths written from scratch;
sources used only for control names/order/ranges/defaults and the look.

## Sources

- Adobe Help, Distort effects (CC Blobbylize listed under Distort):
  https://helpx.adobe.com/in/after-effects/using/distort-effects.html
- Cycore FX Manual (control lists/descriptions for Light Burst 2.5 —
  Straight/Fade/Center, Halo Alpha, Replace Colors; Kaleida mirroring
  names; RepeTile tiling names and Blend Borders; Burn Film):
  http://cycorefx.com/downloads/cfx_hd_std/CycoreFX 1.6 Manual.pdf
  and https://www.yumpu.com/en/document/view/28024425/cycore-fx-manual-10pdf-dicevideo/109
- Methodox effect reference (AE-matching control tables with defaults;
  used for ranges/defaults, cross-checked against tutorials — a few of
  its menus are simplified, e.g. Kaleida/HexTile/RepeTile, where the
  manual + tutorials win):
  https://wiki.methodox.io/Editors/DivookaMotionEditor/Effects/Stylize/index.html
  https://wiki.methodox.io/Editors/DivookaMotionEditor/Effects/Generate/index.html
  https://wiki.methodox.io/Editors/DivookaMotionEditor/Effects/Distort/index.html
- Tutorials confirming values in the real UI: CC Plastic settings
  (Softness/Height/Cut Min/Cut Max, Light Height, Dust, Roughness as a
  small decimal) https://mikemurphy.ai/tutorials/ccplastic.md ;
  CC Kaleida Size/Mirroring/Rotation https://mikemurphy.ai/tutorials/cckaleida/ ;
  CC Block Load Completion/Scans/Start Cleared (Scans 3 = 8 px blocks)
  https://www.premiumbeat.com/blog/8-bit-motion-graphics-after-effects/ ;
  CC Light Sweep defaults (Direction −30, Width 50, Sweep 50, Edge 100,
  Edge Thickness 1) https://captyne.com/tutorials/light-sweep-text-preset-after-effects

## Concept corrections vs the previous build / brief

- **Block Load** is not property/order-based: it simulates a progressive
  (interlaced) image download. Completion sweeps `Scans` refinement
  passes from coarse square blocks to full detail; Start Cleared begins
  blank, Bilinear softens block edges. Implemented exactly that, with
  reveal-order extensions (direction/radial/random/luminance) after the
  original four controls.
- **Burn Film** burns outward from Center (not by property): Burn /
  Center / Random Seed only. FBM-perturbed front, ember edge, char and
  heat bands, smoke, melt warp.
- **Light Burst 2.5** is a radial-blur explosion gated by brightness /
  alpha silhouette (Halo Alpha lets rays cast through the alpha shape;
  Replace Colors tints them). Burst default is Straight.
- **Light Rays**: a round/square source of Radius % shining through the
  image; Direction applies to the square shape; Color from Source /
  Allow Brightening / Transfer Mode (Add default) as documented.
- **Mr. Smoothie**: color is sampled along the Sample A→B line indexed
  by the smoothed Flow Layer property; Phase rotates the gradient,
  Color Loop AB/BA/ABA/BAB (default AB). Sample A/B default to
  mid-left/mid-right; the control is "Smoothness", not Softness.
- **Plastic / Glass / Blobbylize** share Surface–Light–Shading groups.
  Roughness is a 0.001–0.5 decimal (default 0.05), not a percent.
  Glass Height default 50, Ambient 75 / Diffuse 32 / Specular 26;
  Plastic Ambient 100 / Diffuse 70 / Specular 50 / Metal 50, with
  Ambient Light Color in the Light group and Dust in Shading;
  Blobbylize Ambient 20 / Diffuse 70 / Specular 40 / Metal 100.
  Property menus: 8 entries (with Hue/Saturation) for Blobbylize and
  Mr. Smoothie, 6 for Glass/Plastic.
- **Kaleida**: Size default 100, Mirroring default Flower, nine modes
  (Unfold, Wheel, Fish Head, Can Meas, Flip Flop, Flower, Dia Cross,
  Flipper, Starlish); Rotation rotates the source tile; Floating Center
  off = pattern layer-centred, Center picks the source area.
- **HexTile**: Render Tile / Fold Aligned / Fold Seamlessly, Radius
  default 50, Lock Center Tile, Rotate, Smearing.
- **RepeTile**: Expand Right/Left/Down/Up (px), 16 Tiling modes
  (incl. Turn CW/CCW, Twist, Slide, Brick), Blend Borders cross-fades
  tile seams. Default Tiling Unfold.
- **Light Sweep**: Center / Direction −30 / Shape Linear-Smooth-Sharp /
  Width 50 / Sweep Intensity 50 / Edge Intensity 100 / Edge Thickness 1
  / Light Color / Light Reception Add-Composite-Cutout; the edge term
  embosses alpha (and luminance) edges inside the band.

## Promo defaults (original default is identity/invisible)

- Block Load: Completion 45 (original 0 = cleared/blank).
- Burn Film: Burn 38 (original 0 = untouched).
- RepeTile: Expand 240 px each side (original 0 = no tiling).
- Blobbylize: Softness 20, Cut Away 10 (original 6/0 reads flat;
  matches liquid-chrome tutorial settings).
- Glass: Property Luminance (original Alpha is flat on opaque layers).

## Implementation notes / limits

- Surface effects (Blobbylize/Glass/Plastic/Mr. Smoothie): half-res
  disc-blurred property height field (≤64 taps by Quality), then a
  full-res pass deriving normals from the height gradient, refracting /
  lighting with distant or point light, GGX-style specular exponent from
  Roughness, metal-tinted reflections, fresnel and environment tint.
  Map layer params (`layerImage`) fall back to the layer itself.
- "Using: AE Lights" has no AUREA light-layer equivalent; it is
  approximated as a point light at Light Position. No separate AE Light
  Layer param is exposed.
- Light Burst / Light Rays accumulate ≤64 radial taps in a quarter-res
  pass, composite full-res (core glow, chromatic aberration, transfer
  modes). Light Sweep blurs alpha/luminance at half res for the edge
  emboss. Everything else is single-pass, ≤64 taps.
- Kaleida/HexTile/RepeTile symmetry modes are own approximations of the
  named patterns (wedge counts, folds, tile transforms), not the
  original tiling code; RepeTile Slide is a row shear and Blend Borders
  cross-fades with the mirrored neighbour tile.
- Every effect: 54–58 params (originals first, extensions, common
  finish last), 14 presets (Default = explicit defaults), `seed`
  (Random Seed) used in the shader.

---

# CC part D research — transitions, Star Burst, Threads

Generator: `tools/batches/cc_part_d.py` (12 plugins, 53–55 params incl.
20 common finish, 14 presets each, 1–2 passes).

## Sources

- Adobe Help, "Transition effects in After Effects" — lists the CC
  transition set (Glass/Grid/Image Wipe, Jaws, Light Wipe, Line Sweep,
  Radial ScaleWipe, Scale Wipe, Twister, WarpoMatic) and the Transition
  Completion convention: animate 0→100%, at 100% the layer is entirely
  transparent and underlying layers show through.
  https://helpx-origin-ew1.aws116.adobeitc.com/uk/after-effects/using/transition-effects.html
- Existing `claude-src/cycore_cc_all/<slug>/plugin.json` manifests
  (Claude's earlier build) for exact original control names, order,
  ranges, defaults and enum options; kept verbatim, with Completion
  defaults moved to 40–45% (Scale Wipe: Scale 80; Star Burst/Threads
  have no Completion) so the effect is visible on apply instead of the
  original identity default. Presets span early/mid/late completion
  stages plus distinct looks.
- `docs/PLUGIN_SPEC.md`, `tools/shared.glsl`,
  `tools/batches/claude_cycore_common.py` for format/shader rules.
  No Shadertoy code used; all maths written from scratch.

## Per-effect notes (original controls first, then extensions)

- **CC Glass Wipe** (Completion, Layer to Reveal, Gradient Layer,
  Softness, Displacement Amount): blurred gradient-property map pass
  (0.5×, quality taps); final pass thresholds the map, refracts source
  and reveal in opposite directions along the map gradient inside the
  soft band, adds bevel specular, glass tint, melt drift, swirl and
  chromatic split. Dark gradient areas wipe first; Invert flips.
- **CC Grid Wipe** (Completion, Center, Rotation, Border, Tiles,
  Shape Doors/Radial/Rectangle, Reverse Transition): per-tile local
  completion staggered by center distance / direction / diagonal /
  seeded random; exact door/radial/rounded-rectangle hole distances,
  border gap, tile zoom/spin/random offset/fade sampled per cell.
- **CC Image Wipe** (Completion, Border Softness, Auto Softness,
  Gradient Layer, Property Red…Saturation, Blur, Inverse Gradient):
  blurred property map, contrast/gamma/posterize shaping, softness
  curves, Auto Softness widens mid-transition, optional reveal layer,
  edge colour/darken/displacement extensions.
- **CC Jaws** (Completion, Center, Direction, Height, Width, Shape
  Spikes/Robo Jaw/Block/Waves): analytic tooth profiles (triangle,
  trapezoid, square, sine) along the jaw line, interlocking opposite
  row, asymmetry, bite curvature, second row, fold shadow/highlight;
  gap reveals transparency (optional gap colour).
- **CC Light Wipe** (Completion, Center, Intensity, Shape
  Doors/Round/Square, Direction, Color from Source, Color, Reverse
  Transition): shape distance field, exponential core + falloff glow,
  angular rays, trail inside the wiped area, burn-darkened rim,
  flicker, sparkles; light is added premultiplied so it glows over
  the transparent reveal.
- **CC Line Sweep** (Completion, Direction, Thickness, Slant, Flip
  Direction): sweep field offset by a sawtooth slant per line
  (linear/smooth/step), per-line stagger/random/thickness variation,
  wave, alternate slant, optional second sweep direction, edge
  stretch/chroma.
- **CC Radial ScaleWipe** (Completion, Center, Reverse Transition):
  hole radius from Completion; outside image is compressed toward the
  hole with smooth/linear/sharp/elastic falloff (never folds);
  reverse shrinks the whole image into the center. Swirl, rotation,
  radial chroma/zoom blur, ring glow, square/diamond holes.
- **CC Scale Wipe** (Scale, Center, Direction — no Completion in the
  original): beyond the center line the sample coordinate is divided
  by 1+Scale with an eased profile, smearing line pixels outward;
  both-sides mode, wave, mirror sampling, smear blur taps, fade/
  darken/highlight of the stretched region, edge line.
- **CC Star Burst** (Scatter, Speed, Phase, Grid Spacing, Size,
  Blend w. Original; Simulation): up to 8 depth layers of jittered
  dot grids zooming toward the viewer with perspective; each dot is
  coloured by the layer at its cell center, with radial trails/
  streaks, glow, twinkle, near/far fade, source/tint/rainbow modes.
- **CC Threads** (Width, Height, Overlaps, Direction, Center,
  Coverage, Shadowing, Texture; Generate): blurred-source pass, then
  warp/weft threads with cylindrical profiles; plain/twill/satin/
  basket over-under patterns driven by Overlaps, crossing shadows,
  fibre noise + twist, warp/weft tints, gap colour/background.
- **CC Twister** (Completion, Backside, Shading, Center, Axis): twist
  front propagates along the axis; each slice's apparent width is
  |cos θ| with perspective, backside layer (or mirrored self) shown
  when cos θ < 0, fold shading/shadow, edge highlight, motion blur
  and chroma near the fold.
- **CC WarpoMatic** (Completion, Layer to Reveal, Reactor
  Brightness/Contrast Differences/Brightness Differences/Local
  Differences, Smoothness, Warp Amount, Warp Direction
  Joint/Opposing/Twisting, Blend Span): reactor map pass (local mean
  and gradient estimated with offset taps, then disc-blurred by
  Smoothness); final pass blends across Blend Span while warping both
  layers along the reactor gradient inside the blend envelope.

## Shared transition extensions

Every effect also gets Opacity, Edge Softness/Glow/Glow Color/Width,
Noise Breakup + Scale (seeded fbm perturbs the wipe field), Auto
Animate (%/s, offsets Completion/Scale/Speed over time), Quality
(tap counts / AA width), View (Result/Matte/Edge) and Random Seed —
all functional, before the common grade/bloom/grain finish.

## Limits / honesty

- No second layer by default: transitions reveal transparency, as in
  AE. Where the original has Layer to Reveal / Gradient Layer /
  Backside, those layer inputs are kept and used when connected;
  Image Wipe gains an optional reveal layer as an extension.
- Gradient/reactor maps fall back to the layer itself when no map
  layer is connected (same fallback the earlier build used).
- Star Burst dot colour is sampled at cell centers (one tap per depth
  layer), so very fine image detail is approximated, as in the
  original's dot mapping. Threads colour comes from a half-res
  blurred source. WarpoMatic contrast/local reactors are estimated
  from offset taps rather than a full two-pass local statistic.
- Tap budget: map passes ≤64 disc taps at 0.5× scale; final passes
  ≤8 extra taps (zoom/smear/motion blur) plus chroma splits.

---

# CC part E research — Color Neutralizer, Color Offset, Composite, Cross Blur, Kernel, Overbrights, Radial Blur, Radial Fast Blur, Simple Wire Removal, Threshold, Threshold RGB, Toner

Sources (concepts/control names only, no code copied):
- Cycore FX HD 1.8.1 Manual (cycorefx.com) — primary source for all twelve:
  Cross Blur p.5, Radial Blur pp.6-7, Radial Fast Blur p.8, Composite p.11,
  Color Neutralizer pp.12-13, Color Offset p.14, Kernel pp.15-16, Toner
  p.17, Simple Wire Removal pp.48-49, Threshold p.124, Threshold RGB p.125,
  Overbrights p.145.
- Adobe Help, Color Correction / Blur & Sharpen effects pages (category
  placement, Repeat Edge Pixels semantics, CC Toner duotone/tritone/pentone
  usage in Classroom in a Book).
- Lumit docs "Colour neutraliser" (cross-check of Neutralizer ranges:
  RGB sliders -100..100, Pinning/Blend/Black/White Point 0..100).
- Existing in-repo manifests for the twelve (prior param names/ranges/
  defaults, kept where they matched the manual).

## Per effect: original controls (first, in order) + concept + promo default

- **CC Color Neutralizer** — Shadows/Midtones/Highlights Unbalance pickers,
  Shadows/Midtones/Highlights RGB sliders (-100..100), Pinning, Blend w.
  Original, View (Final Result / View Correction B to W / Stair), Black
  Point, White Point. Pickers remove the picked colour (move it to the
  neutral grey of equal lightness), sliders add colour; ranges interpolate
  by lightness between Black/White Point; Pinning leaves extremes
  unchanged. Identity at original defaults -> promo warm-cast pickers.
  Own maths: tonal weights around a midtone centre, delta = grey-unbalance
  plus slider, lightness preservation, saturation limit, soft clip; View
  modes render ramp/stair + RGB correction curves with grid.
- **CC Color Offset** — Red/Green/Blue Phase (degrees; two revolutions
  return the original), Overflow Wrap/Solarize/Polarize (wrap = fract,
  solarize = reflected triangular wave, polarize = smooth cosine
  reflection). Identity at 0 -> promo phases 60/180/300. Extensions:
  per-channel amount/contrast/brightness, master phase + animation,
  channel order, soft seam blend, posterize, alpha phase, views.
- **CC Composite** — Opacity, Composite Original (In Front, Behind, Copy +
  all AE transfer modes except Dissolve), RGB Only (default on). Concept:
  composite the original layer with the result of effects applied before
  it. AUREA has no upstream stack, so the "effect result" is an honest
  built-in processed copy (half-res pass: Blur/Sharpen/Glow/Invert/
  Posterize/Threshold/Hue Shift/Edge Detect/Solarize/Channel Swap) with
  placement/tint controls; optional Original Layer input supplies the
  original explicitly. All 38 modes implemented in sRGB space incl.
  burn/dodge/divide, HSL Hue/Saturation/Color/Luminosity, Stencil/
  Silhouette Alpha+Luma, Alpha Add, Luminescent Premul. Promo: Behind +
  Glow (In Front at 100% would hide the processed copy).
- **CC Cross Blur** — Radius X, Radius Y, Transfer Mode (Blend/Add/Screen/
  Multiply/Lighten/Darken), Repeat Edge Pixels. Separate horizontal and
  vertical blurs composited together (cross-shaped kernel, not a 2D box).
  Half-res H pass + full-res V pass, stratified jittered taps (seed),
  curve shapes, diagonal cross, highlight boost, centre protection.
  Promo radii 48/18 + Screen.
- **CC Kernel** — 3x3 matrix 1-L1..3-L3 (centre 2-L2), Divider, Absolute
  Values, Blend w. Original. Identity at default -> promo sharpen kernel.
  Extensions: offset/bias, normalize-by-sum, spacing, rotation, channel
  targeting, second preset kernel (blur/edges/emboss/sharpen/Sobel),
  response/edge views. Convolution in sRGB at pixel spacing like AE.
- **CC Overbrights** — Channels (RGB/Lightness/Luminance x Solid/Clip),
  Clip Color. 32-bpc utility: finds values > 1.0; Solid extracts them on
  black colourised by channel, Clip marks them in Clip Color over the
  image. AUREA linear input can exceed 1.0; promo Pre-Exposure extension
  (+1.2 stops) reveals near-clipping highlights since typical layers have
  none. Extensions: threshold, soft knee, underbrights, zebra, outline,
  per-channel marks, dim/desaturate base, mask-only, highlight recovery.
- **CC Radial Blur** — Type (Straight Zoom, Fading Zoom, Centered Zoom,
  Rotate CW/CCW by sign, Scratch back-and-forth, Rotate Fading), Amount
  (-100..100), Quality (0..100 -> 16..64 taps), Center. Half-res pre-blur
  pass, then arc/zoom stratified sampling with seed jitter, falloff
  weights for Fading types, centre protection, ring mask, tint/boost.
- **CC Radial Fast Blur** — Center, Amount, Zoom (Standard/Brightest/
  Darkest). Fast zoom blur toward centre; Brightest/Darkest keep the
  extreme value along the ray (with falloff decay + threshold) for light
  streaks / dark smears. Half-res pre-blur + ray sampling.
- **CC Simple Wire Removal** — Point A, Point B, Removal Style (Fade /
  Frame Offset / Displace / Displace Horizontal), Thickness, Slope (edge
  softness), Mirror Blend (default 25, Displace only), Frame Offset.
  Displace interpolates from both sides averaged along the wire, blended
  with a mirrored sample. Extensions: curved wire (quadratic Bezier
  control point), second wire, sample distance, texture/grain restore,
  colour match, matte/sample views, optional Clean Plate layer.
  Limitation: AUREA cannot read other frames, so Frame Offset samples a
  spatially shifted copy (Frame Shift px/frame) or the Clean Plate.
- **CC Threshold** — Threshold (0..255), Channel (Luminance/RGB/
  Saturation/Alpha), Invert, Blend w. Original. Above = white, below =
  black; Alpha channel leaves RGB untouched and vice versa. Extensions:
  softness, low/high colours, half-res pre-blur, seed dither, multi-level
  steps, edge glow, weighted luminance, alpha output modes, views.
- **CC Threshold RGB** — Red/Green/Blue Threshold, Invert Red/Green/Blue
  Channels, Blend w. Original. Extensions: per-channel softness and
  low/high output values, pre-blur, dither, link/invert-all, edge glow,
  alpha-from-mask, views. Promo thresholds 110/150/90 (original 127 all).
- **CC Toner** — Tones (Duotone/Tritone/Pentone), Highlights, Brights,
  Midtones, Darktones, Shadows, Blend w. Original. Luminance colour
  mapping; Brights/Darktones only used by Pentone. Promo Pentone warm
  palette. Extensions: per-tone positions, smooth/linear/stepped
  interpolation, luminance source, input gamma/contrast, preserve
  detail/saturation, dither (seed), ramp view/overlay.

## Notes / limits
- Colour ops done in sRGB (straight alpha) where the AE original works on
  display values; Overbrights works in linear HDR as the original does.
- Every plugin: original controls first, extensions after, 20-param common
  finish appended by plug(); Random Seed used in-core (tap jitter, dither,
  grain restore, zebra phase) as well as by the finish grain.
- Blur passes capped at 64 taps; half-res intermediates for Cross Blur,
  Composite, Radial/Fast, Threshold/RGB.
- Composite and Wire Removal Frame Offset are honest approximations of
  host-dependent originals (upstream effect stack / other frames), as
  noted above; optional layer inputs recover the real data when supplied.

---

# CC part F research (Cylinder, Environment, Force Motion Blur, Sphere, Spotlight, Tiler, Time Blend, Time Blend FX, Vector Blur, Vignette, Wide Time)

Method: existing manifests in `claude-src/cycore_cc_all/<slug>/plugin.json` (the
previous Claude build, which already encodes the original AE control names,
order, ranges and defaults) cross-checked against web tutorials/docs below.
Original controls are kept first, in original order, with original labels;
extensions follow; the common finishing section is appended last by the
framework. No original or Shadertoy code was copied; techniques (analytic
ray/sphere and ray/cylinder intersection, Blinn-Phong, equirectangular /
angular-probe / cube-cross environment mapping, Lucas-Kanade-style flow,
line-integral convolution, cos^4 vignetting) are standard and re-derived.

Sources consulted (2026-12-19):
- CC Sphere/Cylinder controls and shading model (Rotation, Radius, Light
  Intensity/Color/Height/Direction, Ambient/Diffuse/Specular/Roughness/Metal,
  Reflective): https://docs.lumitlab.com/effects/distortion/sphere/ and
  tutorial summaries of the AE panels.
- CC Spotlight (From, To, Height, Cone Angle, Edge Softness, Color,
  Intensity, Render modes incl. Gel): AE tutorial summaries.
- CC Force Motion Blur / CC Wide Time (Motion Blur Samples, Shutter Angle,
  Shutter Phase; Forward/Backward Steps, Native Motion Blur):
  https://trydemotion.com/blog/after-effects-motion-blur-tutorial and
  tutorial summaries (samples 8 preview / 16-32 final, 180-degree shutter).
- CC Vector Blur (Type Natural/Constant Length/Perpendicular/Direction
  Center/Direction Fading, Amount, Angle Offset, Ridge Smoothness /
  Revolutions, Vector Map, Property, Map Softness):
  https://visualmotionlab.com/blog/after-effects-blur-sharpen/
- CC Vignette (Amount, Angle of View, Center, Pin Highlights): AE tutorial
  summaries showing the panel values.
- CC Environment (Environment layer, Mapping Spherical/Probe/Vertical Cross,
  Horizontal Pan, Filter Environment), CC Tiler (Scale, Center, Blend w.
  Original), CC Time Blend / FX (Clear, [Instance], Transfer, Accumulation,
  Clear To): existing manifests, consistent with the AE panels.

Concept notes / fixes vs the previous build:
- Cylinder/Sphere were `kind: shader3d` (or huge multi-pass); now plain
  `shader` with own camera FOV/distance/orbit extension params, analytic
  ray-shape intersection, surface normals, Blinn-Phong specular (exponent
  from Roughness, tint from Metal), inside/outside/full render, 4-ray AA.
- Environment: own camera (FOV/yaw/pitch/roll) replaces the comp camera;
  spherical, angular-probe and vertical-cross mappings implemented from the
  view ray; falls back to the layer itself when no Environment layer is
  connected so the default is visible.
- Force Motion Blur: honest approximation. AUREA gives one history frame,
  so velocity is estimated from current-vs-history (gradient/Lucas-Kanade
  style, smoothed in a half-res pass) and the shutter interval
  (angle/phase) is accumulated analytically along that velocity. It cannot
  re-render upstream effects at sub-frame times like AE. A Manual Velocity
  extension makes the shutter visible on stills; default is 0 so a static
  layer stays identity-correct (promo stills would need motion).
- Time Blend / FX: single history buffer feedback with exponential
  Accumulation and the original Transfer list; FX adds Instance plus a
  property-driven accumulation extension. Not a multi-frame store.
- Wide Time: backward echoes come from the history buffer, forward echoes
  are synthesized by shifting the current frame along the estimated flow;
  discrete ghost steps with decay, as in the original look.
- Vector Blur: property-map gradient field (half-res pass) + RK2 streamline
  line-integral convolution; Type transforms the field (natural / constant /
  perpendicular / direction-center / direction-fading), Revolutions twists
  the direction types.
- Spotlight: physical cone (angle to axis, edge softness), inverse-square
  falloff normalised at the To point, incidence cosine, gel projection for
  the Gel render modes.
- Tiler: Scale drives tile size (50 = 2x2), Center anchors the grid, Blend
  w. Original mixes back; extensions add mirror/gap/unfold/per-tile
  variation.
- Vignette: cos^4 law from Angle of View, negative Amount brightens,
  Pin Highlights protects bright areas; feather/shape/colour are extensions.

Defaults: original defaults kept where they show the effect (Sphere Radius
200, Cylinder Radius 30, Spotlight cone, Tiler Scale 50, Vignette Amount 50,
Time Blend Accumulation 90). Time effects are identity on a static first
frame by nature; presets use manual velocity / drift / accumulation so the
looks are visible.
