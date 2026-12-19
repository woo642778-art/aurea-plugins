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
