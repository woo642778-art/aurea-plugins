# Sapphire rebuild part 4 — research notes

Sources (Boris FX Sapphire documentation, accessed 2026-12-19; control
names/order/defaults taken from these pages, all maths/presets own):
- Cartoon: https://borisfx.com/documentation/sapphire/ae/cartoon/
- Sketch: https://borisfx.com/documentation/sapphire/ofx/sketch/
- HalfTone: https://borisfx.com/documentation/sapphire/ae/halftone/
- HalfToneColor: https://borisfx.com/documentation/sapphire/ae/halftonecolor/
- KaleidoPolar: https://borisfx.com/documentation/sapphire/avx/kaleidopolar/
- Grain: https://borisfx.com/documentation/sapphire/avx/grain/
- FilmEffect: https://borisfx.com/documentation/sapphire/ae/filmeffect/
- DigitalDamage: https://borisfx.com/documentation/sapphire/ofx/digitaldamage/
- DistortChroma: https://borisfx.com/documentation/sapphire/ae/distortchroma/

Note: Boris FX spells the halftone effects S_HalfTone / S_HalfToneColor;
plugin names here follow the batch assignment (S_Halftone / S_HalftoneColor).

## Per effect

- **S_Cartoon** — Original: Edge Width 0.02, Edge Strength 2, Edge Threshold
  0.1, Edge Color black, Suppress Small Edges 0.5, Edge Sharpen 0, Smooth 0.1,
  Posterize Amount/Smooth 0.1/Phase, Saturation, Scale Lights, Tint
  Lights/Darks, Offset Darks, Mix With Source. Promo = black outlines over
  smoothed flat colour. Ours: bilateral (range-weighted golden-disc) smoothing
  pass at half res, Sobel outline with wide-scale persistence test for
  Suppress Small Edges, soft posterize. Posterize Amount default raised to
  0.35 and Saturation 1.15 so the default reads as the promo.
- **S_Sketch** — Original: Style Sketch/Bumpy Sketch (strokes align with /
  perpendicular to edges), Frequency 50, Stroke Length 2, Stroke Align 0.2,
  Smooth Colors, Seed, Jitter Frames, Background Color 0.8 grey, Line
  Thickness 0.04, Line Strength 0.3. Ours: line-integral accumulation of
  darkness along the edge tangent (or gradient for Bumpy), hatch/cross-hatch
  shading gated by tone, paper texture. Line Strength default raised to 0.85
  and Background to light grey so the sketch is clearly visible at default.
- **S_Halftone** — Original: Dots Black/White, Frequency 50, Angle 30,
  Rel Width 1, Sharpness 4, Lighten, Smooth Source, Color1 white / Color0
  black, Dots Shift. Ours: rotated cell grid, tone sampled at each cell
  centre (round consistent dots), SDF dot shapes with sharpness-controlled
  AA, sqrt tone->radius (area-correct), dot gain/jitter/stochastic extras.
- **S_HalftoneColor** — Original: Dots Color CMY (on white) / RGB (on black),
  same dot controls, Saturation, Shift Red [0,0.5] / Green [0,0] / Blue
  [0,-0.5]. Ours: three screens at classic relative plate angles (C 15 /
  M 75 / Y 0 / K 45 total incl. base 30) via relative-angle params, optional
  black plate from common CMY component, per-ink gain/colours, misregistration.
- **S_KaleidoPolar** — Original: Center, Z Dist 1, Rotate, Stretch,
  Inside Shift, Angle Repeats 6, Kaleido Amount 1, Filter. Warps into a disk
  with radial reflection (reflecting cylinder). Ours: polar fold (mirror /
  repeat / ping-pong), polar-unwrap sampling, radial repeat/mirror, spiral,
  disk/hole masking, supersampling AA when Filter on.
- **S_Grain** — Original: Color Scale, Color Amplitude 0.1, Color Frequency
  100, Red/Green/Blue Freq, Color Octaves, Bw Amplitude 0.05, Bw Frequency
  100, Bw Octaves, Seed 0.123, Jitter Frames 1. Ours: per-channel fbm/hash
  grain (Gaussian/uniform/salt-pepper), shadow/midtone/highlight tonal
  response per channel, clumping, stretch, blend modes. Octaves default 2
  (original 1) for a less uniform texture.
- **S_FilmEffect** — Original: Neg Film (Kodak 5245 default; 14 stocks),
  Print Film (2383 default; 7 incl. reversal), Blur Input, Scale CC, Input/
  Output Gamma 2.2, Neg/Print Exposure, Print Lights RGB 25, Scale Brights,
  Offset Darks, Glow Brightness/Soft Focus/Width 0.224/Width RGB, Grain Amp
  1, Amp RGB 0.9/1/1.6, Amp Darks 0.2, Amp Brights 0, Midtone Pos RGB,
  Grain Blur + RGB, Grain Mono, Grain Hold, Grain Seed. Ours: own per-stock
  contrast/saturation/warmth/grain model (no original LUTs), toe/shoulder
  S-curve, printer-light colour, blurred-pass glow + halation, tonal
  per-channel grain, plus gate weave/flicker/dust/scratches/vignette extras.
  Glow defaults slightly on (0.12/0.08, halation 18%) for a visible film look.
- **S_DigitalDamage** — Original families: Intensity/Time Intensity/Damage
  Size/Rel X/Seed, Freeze (threshold/saturation/quality/errs/frames/blink/
  always), Shift, Brights Noise bands, Pixelate, Block Noise, Invert bands,
  Flow. Ours implements every family with fbm area masks + per-family blink
  gates (single Blink Freq), block-hash displacement, slice tears, RGB split,
  scanlines. Limitation: no temporal frame buffer in AUREA shaders, so
  Freeze/Flow are simulated (quantized over-saturated areas / drifting block
  displacement) rather than true held frames.
- **S_DistortChroma** — Original is NOT plain chromatic aberration: it warps
  chrominance by the gradient of a Lens input (prism/glass look). Controls:
  Amount 1, Blur Lens 0.4, Rotate Warp Dir, Warp Red 0.5, Warp Blue 1,
  Steps 8, Color1 red, Amount Rel XY, Wrap. Ours: Lens Layer input with
  blurred-gradient warp and spectral stepping (red warps least, blue most);
  with no lens connected the source is its own lens plus a radial component
  so the default is visible. Extra modes: Radial CA, Linear CA, Prism, plus
  per-channel offsets, edge-only, fringe boost/tint, mask.

## Framework notes
- finishing() 14 params last on every plugin; final pass calls
  sx_finish(result_straight, original_straight, uv). The finishing param ids
  are named in a comment in the final pass because write_plugin's
  unused-param guard only scans pass GLSL, while the params are consumed
  inside sx_finish() in the common block.
- Generator cleans stale Claude-era main.frag/textures from its own 9 slugs.
