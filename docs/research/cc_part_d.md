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
