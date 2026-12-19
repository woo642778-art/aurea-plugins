# Sapphire Lighting part 1 — research notes (claude_sx_part1)

Effects: S_Glow, S_GlowAura, S_GlowDarks, S_GlowNoise, S_GlowRings,
S_EdgeRays, S_Rays, S_Glint, S_GlintRainbow, S_Aurora.
Generator: `tools/batches/claude_sx_part1.py` (uses `claude_sx_common.py`).
All maths/presets are our own; no original code, presets or assets.

## Sources (Boris FX Sapphire documentation, AE pages unless noted)

- S_Glow: https://borisfx.com/documentation/sapphire/ae/glow/
- S_GlowAura: https://borisfx.com/documentation/sapphire/ae/glowaura
  (+ OFX page for Frequency/Phase/Twist defaults)
- S_GlowDarks: https://borisfx.com/documentation/sapphire/ofx/glowdarks/
- S_GlowNoise: https://borisfx.com/documentation/sapphire/ae/glownoise/
- S_GlowRings: https://borisfx.com/documentation/sapphire/avx/glowrings/
- S_EdgeRays: https://borisfx.com/documentation/sapphire/ae/edgerays/
- S_Rays: https://genarts.net/documentation/sapphire/ofx/rays/
- S_Glint: https://genarts.org/documentation/sapphire/ae/glint/
- S_GlintRainbow: https://borisfx.com/documentation/sapphire/ae/glintrainbow/
- S_Aurora: https://borisfx.com/documentation/sapphire/ae/aurora/
- Effect summaries: https://borisfx.com/documentation/sapphire/avx/summary-index/

Technique references (concepts only, no code copied): threshold + multi-scale
blur bloom; radial "god ray" gather toward a centre point; anamorphic/streak
directional gathers for star glints; distance-field bands for rings;
procedural fbm curtain along a spline for aurora.

## Original controls (order/defaults kept first)

Common Sapphire pattern: Background + Matte inputs (unconnected background =
source; matte scales the seed before the glow is generated, so it does not
clip the glow), then Brightness/Color/Threshold/Threshold Add Color/Glow
Width/Width X/Y/Width R/G/B, Subpixel, Show, Combine, Edge Mode, Affect
Alpha, Glow From Alpha, Glow Under Source, Light Background, Source Opacity,
Bg Brightness, Invert Matte, Expand Borders, Atmosphere Amp/Freq/Detail/
Seed/Speed, Opacity. Defaults used as documented, e.g. S_Glow Brightness 2,
Threshold 0.5, Glow Width 0.4, Width G 1.2 / B 1.4, Combine Screen,
Edge Mode Reflect (mapped to Mirror); S_GlowAura Brightness 0.8, Outer
Brightness 1, Glow Saturation 1, Threshold 0, Frequency 8, Phase R/G/B
0.2/0.1/0, Twist 1; S_GlowDarks Darkness 0.5, Threshold 0.5, Glow Width 1;
S_GlowNoise Noise Amp 1, Freq 40, Octaves, Seed 0.123, Spread Speed,
Jitter Frames; S_GlowRings Brightness 1, Threshold 0, Width R/G/B
0.5/0.75/1, Thickness R/G/B 0.5; S_EdgeRays Center, Rays Length 0.25,
Length R/G/B, Reverse Rays, Rays Brightness 2, Blur Rays(+Rel), Rays Color,
Enable Dark Rays, Bias Outer Bright, Rays Res, Show Result/Edges/Rays, Edge
Thickness 0.022, Edge Brightness, Shimmer Amp/Freq/Seed/Shift/Speed;
S_Rays Mode, Rays Brightness 3, Rays Darkness, Threshold 0.5, Use Chroma;
S_Glint Brightness 1, Hue Shift, Scale Colors, Brightness X/Y/Diag1/Diag2,
Threshold 0.7, Threshold Blur 0.0896, Size 2, Size X/Y 1, Diag 0.75,
Size R/G/B 0.5/1/1.5, Blur Glint, Swap Diagonals; S_GlintRainbow replaces
Size R/G/B with Shift Out 1, Shift Red/Blue; S_Aurora Mode, Start/Control
Points 1-4 (enable flags)/End, Start/End Color (green to purple), Color
Phase, Stroke Size 0.25, Brightness 0.3, Softness 0.075, Softness Rel Y 10,
Swirl Complexity 3, Swirl Magnitude 0.7, Magnitude Rel Y 1.25, Swirl
Frequency 2, Frequency Rel Y 10, Swirl Speed X 0.1/Y 0, Light
Brightness/Pos/Color, Ambient Light, Light Radius/Softness, Seed, Bg
Brightness, Combine Screen/Add/Aurora Only, Mask Use/Blur Mask/Invert Mask.

Coordinate conversions: Sapphire points are centred (0,0 = frame centre,
y up). AUREA points are uv, so Center [0,0] -> [0.5,0.5]; Aurora Start
[-0.7,0.4] -> [0.15,0.30], CP2 [0.04,0.2] -> [0.52,0.40], CP3 [-0.1,-0.4]
-> [0.45,0.70], End [0.8,-0.5] -> [0.90,0.75], Light Pos [-0.3,-0.5] ->
[0.35,0.75]. Thresholds are compared in sRGB space so the documented
defaults bite at the same picture level in AUREA's linear pipeline.

## What Claude's previous version got wrong / lacked

- Names were "SX Glow" etc. instead of the searchable S_* names; only
  21-38 params, sparse presets.
- S_Glow used an 18-pass separable blur pyramid — heavy, and Width R/G/B
  were not honoured per channel in a single coherent falloff.
- S_GlowDarks was at risk of reading as a normal glow; the original blurs
  areas *darker* than threshold and combines them for a smoky darkening.
  Rebuilt as a dark field that multiplies the base down.
- S_GlowAura needs radial lines following the image gradient, not a plain
  halo: rebuilt with a gradient-aligned directional streak gather plus
  frequency/phase/twist colour bands.
- S_GlowRings needs concentric rings around threshold areas: rebuilt as
  per-channel bands of the blurred threshold field (Width/Thickness RGB put
  each colour's rings at different radii).
- S_EdgeRays must beam from *edges* (Sobel edge seed) while S_Rays beams
  from *bright areas* (threshold seed); both are radial gathers toward
  Center with per-channel length, reverse rays and Bias Outer Bright.
- S_Glint/S_GlintRainbow: star glints on highlights via 4 directional
  streak gathers (X/Y/Diag1/Diag2 with own size+brightness); rainbow version
  cycles hue along the streaks via Shift Out/Red/Blue.
- S_Aurora: Claude's spline points were not the documented defaults, Light
  Pos was wrong, Swirl Complexity/Mode were missing, and stale `main.frag`
  + `textures/` files were left in the folder (removed). Rebuilt as a
  Catmull-Rom spline curtain with fbm swirl displacement, vertical curtain
  rays, asymmetric fade, circular light and mask handling. Note the
  original is in Sapphire Render; per task it is grouped "Sapphire Lighting".
- Mocha tracking params from the docs are not reproduced (no Mocha in
  AUREA); Matte/Background layer inputs cover the masking role.

## Core design (own maths)

Glow family (Glow/Aura/Darks/Noise/Rings): pass 1 threshold/dark extract at
scale 0.5 (matte, from-alpha, core boost), pass 2 blur at scale 0.25
(channel-wise anisotropic disc blur honouring Width X/Y and Width R/G/B;
Aura uses gradient-aligned directional + disc), pass 3 composite
(inner/outer mix, colour/saturation, falloff shaping, atmosphere fbm,
flicker, combine modes, Light Background, under-source, alpha, Show modes)
ending in `sx_finish(...)`. Noise modulates the glow with two sliding fbm
layers, or per-frame jitter when Jitter Frames > 0. Rings band the blurred
field per channel. Darks multiplies the base by exp(-field).

Rays/EdgeRays: seed extract (threshold or Sobel edge, shimmer-modulated) at
0.5, radial gather toward Center at 0.5 (per-channel length, reverse rays,
Bias Outer Bright weighting, Rays Res tap scaling), composite with Blur
Rays. Glint: threshold extract (Threshold Blur pre-blur), two streak passes
(X+Y, Diag1+Diag2, rotation, swap diagonals), composite with streak
sharpness, Size RGB falloff or rainbow banding, Blur Glint. Aurora: field
pass at 0.5 (closest point on spline over <=48 segments, swirl displacement
layers = Swirl Complexity, curtain rays, light), composite pass with
softness/glow blur, mask, combine.

All loops <= 64 taps/pass; offset samples use textureLod; colour handled in
straight alpha via fx_straight/fx_out; margin 512 (Aurora 256). 50-65
params each including the 14 finishing params last; 14 presets each
(Default first, full sets via write_plugin).

## Limitations

- Width R/G/B and Length R/G/B are honoured per channel; Glint Size R/G/B is
  approximated as a per-channel falloff exponent on the streaks (true
  per-channel streak lengths would triple the gather cost).
- Aura lines are gradient-aligned streaks + contour bands, an approximation
  of the original's radial aura solver.
- Rays Res changes tap count rather than true render resolution.
- Aurora Follow Path mode approximates an AE path with the same spline at a
  tighter stroke; no Mocha/path input exists in AUREA.
- Expand Borders off clips the effect at the layer box via fx_inlayer;
  Edge Mode affects seed/background sampling, not the blur gather itself.
