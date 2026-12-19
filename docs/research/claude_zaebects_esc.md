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
