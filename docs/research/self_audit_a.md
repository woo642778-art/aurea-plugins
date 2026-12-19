
## Blace/FilmConvert

Generator: `tools/batches/blace_filmconvert.py` (7 effects, regenerated).
Common: all seeds capped 9999->999; unit labels added where missing
(loops/s, bands count, gamma, x multipliers); every non-Default preset
rewritten to 7-11 changed params (verified programmatically vs defaults;
Default = full defaults, 14 presets, 50-64 params each). Exposure/temp
ranges already centred/useful; wheel amounts 0-80 default 0 kept.
Alpha: all finish via premultiplied `bf_finish`/`fx_out`; mask/depth-slice/
mushrooms alpha paths unchanged and correct. Grain animates per frame
(`floor(aurea.time.y)`) = film-like, not frozen/boiling beyond 1 frame.

- **depth-scanner**: presets min 2 diffs -> min 7. Default depth was
  mid-grey compressed: Normalize now shrinks the sampled span 10% each end
  (full-range blacks/whites), depthContrast 10->28, edges 35->50,
  subpixel 25->35, horizon/texture cues up. Passes 0.25/0.5 scale kept.
- **i-ate-mushrooms**: presets -> min 9 diffs. Default diluted by 18%
  source footage + muted palette: sourceAmount 18->8, variety/noise/
  influence/warp/glow up, HSV saturation floor 0.45->0.68, value floor up,
  class-tint mix 0.42->0.58. Transformation now dominates frame 1.
- **mask-prompter**: presets min 1 -> min 8. Cutout was soft/uncertain:
  concept weight 0.022->0.032, spatial term up, sigmoid k 2.6->3.4,
  textStrength1 40->60, detectionThreshold 25->15, tolerance 42->52,
  softness 30->20, matteContrast 15->30, clips 6/94, decontaminate 60.
- **nitrate**: 'KD 5207 Daylight' differed by 1 param -> all presets
  10-11 diffs, each stock now also shifts exposure/temp/saturation/grain/
  size/softness/halation/contrast/fade/vignette. Default grade too subtle
  (stock contrast/sat = 1.0): stock-0 contrast 1.09, sat 1.15, warmth up;
  primarySaturation 112, grainStrength 50 with grain coeff 0.0038->0.0052,
  halation sensitivity/strength 58/55 + coeff up, printContrast 60,
  crossover 60. Visible film look, print curve prevents blowout.
- **cinematch**: presets min 1 -> min 8. Critical: default was identity
  without a reference layer (Rec709->Rec709). Added built-in warm/contrasty
  target look (luma S-curve 1.24x, chroma 1.14-1.20x + warm shift) blended
  by matchStrength/zone weights when no reference is connected; matchMode
  WB-only/Luma-only respected. Also fixed target encode firing when
  Apply REC.709 was on (now encodes only when it is off); profile presets
  set it accordingly. Defaults: matchStrength 85, saturation 110, temp 8.
- **hazy**: presets min 2 -> min 8. Order fixed: filterStyle/filterStrength/
  intensity/spread first, inputGamma after spread, diffusionMap moved next
  to quality. Mist too faint: intensity 65->90, spread 48, threshold
  38->26, blackProtect 65->40, extraction floor 0.25->0.48 and subtract
  less, scatter coeff 0.85->1.08, contrastLoss/blackLift up. Perf:
  quality default Quality(40 taps)->Balanced(24); passes already 0.5/0.25
  scale with early break at tap count.
- **halation**: presets min 2 -> min 9. Order fixed: sensitivity/strength/
  hue/soften/highlights/green/brightness/saturation/spread/boost first,
  inputGamma+viewHalationAlone after quality. Halo missed typical
  highlights (threshold 0.54 linear at default): threshold map
  mix(0.92,0.08)->mix(0.78,0.03), sensitivity 45->60 (thresh ~0.33 linear),
  strength 55->75, coeff 0.016->0.021, antiHalation 35->18, spread/soften/
  wide/inner/shadowBleed/boost up. Perf already 0.25/0.25 passes, Balanced
  24 taps default with early break.

Validation: `python3 tools/validate.py <7 slugs>` = 7 ok, 0 errors,
0 warnings. GLSL `node /tmp/glslwasm/check.mjs plugins/<each>` = all
passes compiled (3/3, 2/2, 2/2, 3/3, 1/1, 3/3, 3/3), 0 failures.

## Irrealix

Generator: `tools/batches/irrealix.py` (10 effects, regenerated). All 14 presets
kept per effect; every non-Default preset now changes 12-18 params vs Default
(was 1-9; free-gradient/nebulosity/potok/reka-grid/volna/loop-flow had
near-Default presets), spanning core controls + colours + finishing
(glow/grade/grain/vignette) + seed, with min pairwise difference 10-16 params.
Default preset = full defaults (non-empty). Params 52-65 per effect.

Cross-cutting: seed ranges capped 0-999; glowAmount/glowSaturation and grade
brightness/contrast/saturation capped 300->200, glowRadius 240->180; other
oversized ranges tightened (noise/distortion scales 40->20, gradient/free
scale 800->400, flowSpeed 800->500, light intensity 400->250, scattering
300->200, densityContrast 400->250, splatSize 500->350, radius/offset
300->200, stripes 128->64, wind/gravity +-600->+-450). Main controls moved
first everywhere; mask/path points in loop-flow/stretch/volna now sit after
the primary mode/amount controls instead of burying them. Alpha: finishing
already unpremultiplies/repremultiplies; mosaic block average fixed to
average premultiplied then unpremultiply once (was averaging straight
colours = dark-fringe/bleed risk). Radial/shape maths is in layer px or
aspect-corrected (free-gradient, reka-grid, potok, nebulosity ray).

Per effect:
- dust-transition: completion 45% kept mid; gradient ramp 0->35, particle
  opacity 85->90, visibility 72->82, dust size 1.6->2.0, shine density
  6->10 so the default dissolve reads immediately. First controls now
  completion/type/algorithm/amplitude/wind/gravity.
- free-gradient: loop mode default Loop->None (fract wrap made a hard seam
  at the gradient end); mode+5 colours already first. Sunset preset was
  ~Default, now distinct points/interpolation/colours.
- gaussian-splatting: default was a slight blur over the original. Density
  cell 7->10px, size 150->190, anisotropy 65->80, orientation 85->90,
  depth scale 100->130, orbit X 14->18, background Original->Blurred,
  DOF 25->35, jitter 30->40; new Splat Saturation (118) wired in shader.
  5x5 gather kept, transmittance early-continue added.
- loop-flow: mask points moved after duration/direction/blend/animation
  direction/flow speed; flow speed 130->175, noise 45->55, start offset
  0->20, feather 35->45; new Flow Opacity wired into final mix.
- mosaic-art: base 26->30, unite threshold 38->48 (uniting actually
  happens), cell scale 92->88 + gap colour 0->35 so tile grid/gaps read;
  tile type/cell scale/gap moved into first 6; new Tile Saturation (112).
- nebulosity: default was far too dim (sigma factor 0.028 gave ~10%
  transmittance loss over the march). Scattering factor 0.028->0.085,
  scattering density 62->95, density offset 8->16, contrast 115->125,
  diameter 78->85, stars 65->75, lights up; final blend default Screen so
  it composites over footage instead of covering it black. Perf: core pass
  verified half-res (scale 0.5), maxSteps default 32 (12-56) with
  transmittance early-break; noise octaves 4->3 and noise layers 2/3
  skipped when amount is 0.
- potok: contrast 85->110, lines 35->45/14->16, evolution 25->30, scale
  2.6->2.8 for a strong default flow; height-gradient taps now only
  computed when lines/reflection/refraction need them (was always 3x
  height evals).
- reka-grid: shapes were sparse dots (radius 26 in ~147px cells).
  Columns/rows 12x8->10x7, radius 26->42, radius noise 9->12, rotation
  noise 28->35, colour noise 70->75, alpha 92->95; noise evolution
  18->10 (was frantic); shape points/radius moved into first 6.
- stretch: amount 78->85, noise 35->40, strips 30->35; mode/amount first,
  masks after; new Band Edge Feather wired into band smoothstep (was a
  hard-coded feather).
- volna: strokes were hairlines (thickness 5.5 halved by ramp profiles).
  Count 9->11, spacing 13->15, thickness 5.5->8, distortion 14->16,
  cross-lines 35->40, opacity ramp 35->25; count/thickness/spacing first,
  masks after; new Stroke Opacity (95) wired into stroke alpha.
  Arrow size default 0 kept (opt-in), strokes now clearly visible without it.

Validation: `python3 tools/validate.py <10 slugs>` = 10 plugins, 0 errors,
0 warnings. GLSL: `node /tmp/glslwasm/check.mjs plugins/<each>` = 3/3 passes
compiled, 0 failures, for all 10.

## AndrewYang/BGRA/Dragoy (self-audit)
- Presets were 1-2 param tweaks; tracery 'Red Tracking' == Default, magickey
  White/Black key differed only by colour. Generator now fills missing
  finishing values from 13 curated grades (saturation/contrast/temp/grain/
  vignette/glow/brightness/seed); explicit values win. Every non-Default
  preset now changes >=8 params. View/matte presets excluded from
  grain/vignette/glow so matte views stay clean (gamma/lift/gain/tint instead).
- Default visibility: yy-hextex thickness 3->5px; tracery border 2.5->4px,
  colour threshold 42->32 (catches typical coloured regions). Ramp/shockring/
  voronoi/l3tt3r/retro-dither/bevelizer/magickey defaults already strong
  (full opacity, bold colours, crush 38/62 + despill 85).
- Ranges: seed 0-100000 -> 0-999 (default 7), randomSeed -> 0-9999,
  glowAmount 300->200, glowRadius 220->180, finish sat/bright/contrast/gain
  250->200 (useful zone was first ~40% of slider).
- Alpha: composite helpers unpremultiply/repremultiply (fx_straight/fx_out);
  keyer/bevelizer alpha paths unchanged. Aspect: hex/voronoi/ring use px
  space. Time: grain animated default on; evolution defaults off as original.

## Frischluft (self-audit)
- Presets were 1-2 param tweaks (fl-glow/flair/lenscare/highlight/OOF min 1).
  Same curated-grade fill as above (grade sat/contrast/temp/grain/vignette/
  bloom/brightness); every non-Default preset now changes >=7 params, view
  presets excluded from grain/vignette/bloom.
- Main-first: lenscare started with depthLayer (unconnected by default) ->
  irisRadius/focalPoint/irisShape/highlightBoost first, depth picker 5th.
  amiga-rules sourceLayer moved after origin/orientation/size/repeat.
  out-of-focus apertureLayer moved after radius/shape/boost/distortion.
- Default visibility: highlight selection start 62->45% (streaks actually
  appear on typical highlights). Glow/flair/lenscare/DOF/box-blur/glas/
  mosaic/radical/volumetrics defaults already strong.
- Performance: quality default High(48 taps) -> Medium(32) for lenscare, DOF,
  box-blur, radical-blur, volumetrics, out-of-focus full-res gathers;
  presets can still raise to Ultra. Loops already early-break by tap count.
- Ranges: seed 0-100000 -> 0-999, bloom 300->200, bloomRadius 300->200,
  grade brightness/contrast/saturation 300->200.
- Alpha premultiplied via own_finish fx_straight/fx_out; bokeh/radial shapes
  aspect-corrected in gather; flicker/pulse defaults off (not distracting).

## Validation (all 38 Batch 1)
- tools/validate.py <38 slugs>: 0 errors, 0 warnings.
- GLSL check per plugin: 38/38, 0 failures.
- Preset audit: min changed vs Default >=7 params for every effect
  (was 0-4; three presets were identical to Default).
