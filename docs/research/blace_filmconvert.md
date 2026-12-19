# Blace Plugins + FilmConvert — research notes (quality rebuild, 2026-12-19)

Sources consulted 2026-12-19. Technique learned, own maths written; no vendor
or Shadertoy code, presets, LUTs or assets copied. Usability rule from user
follow-up: original/main controls first in original order, promo-like default
with zero tweaking, sensible ranges, generic finishing (grade/blend) last.

## 1. Depth Scanner (Blace Plugins)

- Docs: https://docs.blaceplugins.com/depthscanner.html and
  https://docs.blaceplugins.com/depth-scanner-2.html ;
  product: https://www.toolfarm.com/buy/depth_scanner/
- What it is: AI monocular depth estimation. Promo/default output is a
  **grayscale depth map** (near bright, far dark) used for DOF blur,
  displacement/parallax, depth reveals — not fog/DOF by default (v1 mistake).
- Control order (docs): Model (Fast/Accurate/Accurate 2023/Accurate Large
  2023; DS2 adds Depth Anything v2/v3, ML Depth Pro, Metric), Base Resolution,
  Temporal stabilize, Edges Enhancement, Subpixel smoothing, Mapping Mode
  (Raw / Normalize / Guided with Near+Far Guide Point and Near+Far Depth;
  DS2 also Depth Multiplier, Scene Depth m), Mode (Depth Map / Slicing),
  Colormap (DS2: None, AUTUMN, BONE, JET, WINTER, RAINBOW, OCEAN, SUMMER,
  SPRING, COOL, HSV, PINK, HOT, PARULA, MAGMA, INFERNO, PLASMA, VIRIDIS,
  CIVIDIS, TWILIGHT, SHIFTED, TURBO, DEEPGREEN), Minimum / Maximum /
  Soft Border (Slicing only; outside range transparent), backend options.
- Approximation in AUREA (honest, no AI model): fuse monocular cues —
  height vs horizon, texture gradient / local detail energy, atmospheric
  perspective (low local contrast + desaturation + blue veil = far), defocus
  (blur-difference), radial/centre prior, luma, chroma, alpha — then
  edge-aware (joint-bilateral, colour-guided) smoothing so depth edges snap
  to image edges, Edges Enhancement as guided unsharp, Subpixel smoothing as
  small depth blur. Mapping: Raw (fixed), Normalize (sampled grid min/max),
  Guided (sample depth at the two guide points, remap to Near/Far Depth).
  Cues: https://neurohandbook.org/senses/depth-perception/ ,
  https://aurel-c.github.io/learn/mono-depth/ ,
  https://en.wikipedia.org/wiki/Depth_perception

## 2. I Ate Mushrooms (Blace Plugins)

- Docs: https://docs.blaceplugins.com/i-ate-mushrooms.html ;
  product: https://www.toolfarm.com/buy/i_ate_mushrooms/
- What it is: pretrained **BigGAN image/noise generator**, applied to a solid.
  Modes: Generated, Neural Transition, Frame Interpolation, Text-to-Image.
  Promo look: bizarre, abstract, hypnotic morphing organic forms; loopable.
  Not a kaleidoscope/warp filter on footage (v1 mistake).
- Control order: Ingredients (number of classes from 1000 objects/beings,
  each class + influence; mixing classes = object fusion), Noise (Generated
  precoded noise + seed, loopable every 360 degrees; or Custom Layer),
  Resolution, Variety (ex-Creativity), Content Multiplicator (ex-Empty
  Stomach), Content Addition (ex-Bright Lights), Noise Multiplicator
  (ex-Funky Music), Noise Addition (ex-Overtired), Display: Scaling,
  Interpolation (Nearest blocky / Bilinear / Bicubic), Use Superresolution,
  Automatic keying (Text-to-Image), backend options. Noise Strength added
  later (distance travelled in latent space).
- Technique: latent interpolation between class embeddings + noise vectors
  gives smooth semantic morphing; truncation (Variety) trades fidelity vs
  diversity. https://thegradient.pub/bigganex-a-dive-into-the-latent-space-of-biggan/?ref=floydhub.ghost.io ,
  https://ar5iv.labs.arxiv.org/html/2009.00905
- Approximation (honest, no neural net): procedural latent field — several
  ingredient archetypes (own pattern/palette generators) blended *in field
  space* before colourising (morph, not crossfade), loopable phase via
  cos/sin of a 360-degree noise angle, domain-warped fbm/voronoi/ridged
  fields, truncation-style contrast, resolution grid + interpolation modes,
  superresolution detail octave, optional source-footage transition blend
  and automatic luminance keying.

## 3. Mask Prompter (Blace Plugins)

- Docs: https://docs.blaceplugins.com/mask-prompter.html and
  https://docs.blaceplugins.com/mask-prompter-3.html ;
  product: https://www.toolfarm.com/buy/mask_prompter/
- What it is: SAM-based AI rotoscoping. Promo: type/click prompt, subject
  isolated on transparency, no keyframing.
- Control order: Points (Active + coordinates, keyframable), Boxes (rectangle
  masks in 5 slots), Text Prompts (5 slots, e.g. "a horse"; Multiple,
  Detection Threshold default 25%, Scale Rectangles), Negative/Exclude
  Points, Models (Keying/Text), Matte Refinement (Legacy / HQ / HQ 2026,
  default HQ), Filter Width (small = minor correction, large = hair in wind),
  High Resolution, Output (Overlay with Overlay Strength / Matte /
  On Transparent), Overlay Hints (coloured rectangles per prompt point).
- Technique: guided filter / matting-Laplacian refinement snaps a rough
  matte to image edges: local linear model q = a*I + b,
  a = cov(I,p)/(var(I)+eps). https://people.csail.mit.edu/kaiming/publications/eccv10guidedfilter.pdf ,
  https://mediacoding.dev/library/build-a-guided-filter-for-matting-and-denoising
- Approximation (honest, no SAM): include prompts sample colour/texture
  statistics -> foreground Gaussian model in opponent space; exclude prompts
  -> background model; matte = log-likelihood ratio + spatial prior + box
  priors + concept selectors standing in for text prompts; refinement =
  colour-guided joint-bilateral + guided-filter-style local linear snap,
  trimap clamping, foreground decontamination. Default output On Transparent
  with a centre include prompt so it does something immediately; Overlay and
  Matte one tap away.

## 4. Nitrate (FilmConvert)

- Docs: https://www.filmconvert.com/tutorials?Product=nitrate ;
  stocks: https://www.cinematch.com/features/film-stocks ;
  product: https://www.toolfarm.com/buy/filmconvert_for_after_effects_and_premiere_pro/
- Promo look: authentic celluloid — print-density colour, soft highlight
  rolloff, organic per-stock grain; subtle at default, not vintage damage
  (v1 dust/scratches/gate-weave/flicker are not Nitrate; removed).
- Control order: Camera Settings; Primary (pre-emulation) Exposure, Temp
  (assumes 5600K daylight), Tint (green<->magenta), Saturation; Film Stock;
  Cineon LOG: Film Color (0-100), Cineon to Print Film (0-100, Print Film
  Emulation = projected look) — or sRGB: Film Luma, Film Chroma; Film Size
  (Super 8mm..35mm, smaller = larger grain, softer); Grain Response Curve
  (Blacks/Shadows/Midtones/Highlights/Whites), Grain Strength, Grain Size,
  Grain Saturation, Image Softness; Halation (Enable, View Halation Alone,
  Sensitivity, Strength, Hue, Soften, Highlights, Green Channel, Brightness,
  Saturation, Spread, Boost usually 0, Quality); Secondary: Film Response
  curves (Luma/R/G/B), Color Wheels (Shadows/Midtones/Highlights + brightness
  sliders), Levels (Blacks, Whites, Mid Point), LUT export.
- 19 stocks (names/categories): motion colour KD 5207 Vis3 (Vision3 250D,
  daylight, highlight latitude, reduced shadow grain), KD 5213 Vis3 (200T
  tungsten), FJ 8543 VD (Vivid, intense colour/high contrast, 160T),
  FJ 8553 ET (Eterna 250D, warm smooth, skin, shadow quality); stills colour
  FJ H400 Pro, FJ H160s Pro (portrait, faithful), FJ SuperX 400, KD P400 Ptra
  (Portra 400, skin + saturation), Plrd 600 (Polaroid, high contrast, soft
  saturation); B&W FJ Neo, IL D400, IL D3200, IL FN P4 (fine grain),
  KD TMx 100, KD TrX 400; reversal FJ Ast 100 (smooth skin), FJ Prov 100,
  FJ Velvia 100 (ultra-high saturation). Own parameterisation per stock
  (contrast/toe/shoulder/saturation/warmth/crossover/grain/mono), no LUTs.
- Grain technique: grain lives in density, per dye layer (blue layer
  loudest), variance peaks midtones, suppressed in clear shadows/blocked
  highlights, size scales with gauge, fresh pattern per frame, softness
  blurs grain not just image. https://arcbrush.com/docs/nodes/film-grain/ ,
  https://filmlab35.com/articles/grain-and-halation/

## 5. Cinematch (FilmConvert)

- Docs: https://www.filmconvert.com/tutorials?Product=cinematch ;
  product: https://secure.filmconvert.com/plugin/cinematch
- What it is: camera-to-camera matching via per-camera sensor profiling +
  colour-space transform, in Log, ready for creative grade. Promo: A-cam and
  B-cam become seamless; it is not a generic colour-match-to-reference tool,
  though reference statistics are our AUREA stand-in.
- Control order: Source camera/profile, Target camera/profile (leave Target
  blank on A-cam), Data Range, Primary Corrections Exposure, White Balance
  (Temperature, Tint; camera-mapped), Apply REC.709 Transform, False Color
  guides (Exposure-Middle Grey: green = middle grey; Exposure-Skin tones:
  orange = skin exposure; Temperature: warm orange / cool blue, neutral =
  grey; Tint: green/magenta, neutral = grey), HSL Match Refinement (Source
  and Target eyedroppers; Hue vs Hue / Hue vs Saturation / Hue vs Lightness),
  Secondary: RGB Curves, Color Wheels (Shadows/Midtones/Highlights),
  Saturation.
- Technique for reference matching: Reinhard transfer — match mean/std per
  channel in decorrelated l-alpha-beta opponent space; histogram matching
  maps through CDFs v' = F_r^-1(F_s(v)) (Gaussian-CDF quantile approximation
  in shader from sampled grid statistics).
  https://mohsenpirmoradiyan.com/notes/colour-transfer-and-histogram-matching/ ,
  https://people.csail.mit.edu/fredo/comp-photo-book/08-single-image-computational-photography-05-style-transfer.html
- Approximation (honest): Source/Target profile enums with own log-curve +
  primaries-matrix approximations, plus optional reference-layer statistics
  matching (Reinhard + CDF blend) when a reference is connected.

## 6. Hazy (FilmConvert)

- Docs: https://www.filmconvert.com/tutorials?Product=hazy ;
  launch: https://www.filmconvert.com/blog/introducing-hazy/ ;
  styles list: https://www.filmconvert.com/blog/hazy-for-lightroom-and-photoshop/
- What it is: mist/diffusion **filter** emulation in post. Promo: strong
  light diffuses, soft dreamy glow, blacks largely retained with Black
  Pro Mist. Not atmospheric fog/sun/god-rays (v1 mistake; removed).
- Control order: Manufacturer, Input Gamma; Filter Style (11: Black Pro
  Mist, Bloom, Diffusion, Glimmer, Haze, Edge Glow, Pearlescent, Pro Mist,
  Soft, Smoke, Smooth — Bloom for strong sources, Smooth for skin);
  Filter Strength (Eighth = subtle/tight .. One = spread over whole image);
  Intensity (overall blend); Spread (softer/more spread); Customize Response
  (up to 3 nodes; right = size, up = intensity, middle = main falloff);
  White Balance Temperature/Tint of the mist; Saturation (enable, slider,
  Color Averaging, Qualify highlights..middle grey); Exposure (enable,
  +/-5 stops, R/G/B channel exposure, Tone Mapping enable/slider, Qualify);
  Diffusion Map view (difference visualisation).
- Diffusion physics: particles scatter a small share of light — highlight
  bloom in the light's own colour, contrast loss, micro-contrast softening,
  detail retained. Black particles absorb: bloom with deep blacks; white
  particles lift shadows milky; Glimmerglass reflective specks, tight halo,
  apparent sharpness. Grades 1/8..1+. https://www.trycheese.app/blog/black-pro-mist-filter-explained ,
  https://www.dfirentals.com/news/black-pro-mist-vs-glimmerglass-diffusion-filters-compared
- Model: three-component scatter PSF (tight core / mid halo / wide veil),
  style table sets component weights, radii, shadow-lift (black vs white),
  sparkle (Glimmer), warmth (Pearlescent), desaturation (Smoke), skin-weighted
  softening (Smooth), edge extraction (Edge Glow); energy-conserving mix
  direct*(1-scatter)+scattered, highlight qualify in linear light.

## 7. Halation (FilmConvert)

- Docs: https://www.filmconvert.com/tutorials?Product=halation ;
  launch: https://www.filmconvert.com/blog/halation-now-available/
- Promo look: bright practicals/neon/windows wear a soft red-orange halo
  hugging the highlight edge, core stays white, shadows around it glow.
- Control order: Manufacturer, Input Gamma, View Halation Alone (Halation
  Map); Primary: Sensitivity (right = reaches midtones, left = brightest
  highlights only), Strength, Hue, Soften (right = softer/more spread, left
  = sharper defined edges); Additional: Highlights (response black..brightest;
  0 = halation on shadows surrounding highlights), Green Channel (more =
  brighter, classic orange), Brightness (chroma-only <-> luma), Saturation
  (0 = simple bloom), Spread (wider, keeps edge, unlike Soften), Boost
  (usually 0; helps when Sensitivity very low), Quality Control
  (Performance/Balanced/Quality).
- Physics: light passes through emulsion, reflects/scatters off film base,
  re-exposes layers laterally; red-sensitive layer sits deepest (nearest
  base) so return is red-orange, green less, blue almost none; anti-halation
  backing/undercoat/rem-jet absorbs return (CineStill-style = backing
  removed = strong). Threshold in linear light, stops above middle grey;
  tight + wide halo; subtract core so white core stays white.
  https://artifacts.gostrobrod.dev/effects/film-halation/ ,
  https://www.komalab.app/guides/what-is-halation ,
  https://filmlab35.com/articles/grain-and-halation/
- Model: red-weighted exposure above a soft linear threshold, anti-halation
  absorption factor, two-scale exponential scatter, core subtraction,
  per-channel return weights R>G>>B, added before a soft highlight rolloff.
