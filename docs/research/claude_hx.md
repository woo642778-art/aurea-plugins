# Claude HX bundle rebuild — Boris FX Silhouette nodes (2026-12-19)

Scope: `claude-src/hx_all/` (18 plugins). Generator: `tools/batches/claude_hx.py`.
All names are the plain original node names (no invented HX prefix), category
"Boris FX Silhouette", id `community.silhouette.<slug>`, version 2.0.0.

## Sources consulted (technique/control reference only; no code copied)
- Boris FX Silhouette 2025 user guide index / Common Node Controls
  (cdn.borisfx.com/borisfx/Documentation/silhouette-2025/...): current node list
  confirms plain names Color Correct, Curves, Glow, Grain, Light Wrap,
  Power Matte, Sharpen, Matte Repair; Color Correct is a 4-way
  Master/Shadows/Midtones/Highlights wheel tool adjusting brightness/hue/
  saturation; Curves adjusts tonal range via RGB/R/G/B curves.
- Boris FX "Intro to Power Matte" (borisfx.com/videos/silhouette-intro-to-power-matte):
  interactive matting estimating per-pixel transparency from small foreground /
  background samples marked with shapes; handles semi-transparent objects.
  Silhouette 2022.5 notes: FG/BG type params, single-shape FG+Unknown trimap.
- Boris FX forum (Matte Repair / roto edge): matte manipulation = opacity,
  black/white clip, shrink+grow, blur, wrap; edge tools colour-correct or blur
  the composite edge. Basis for Matte Blur / Matte Edge / Matte Ops / Edge Blur /
  Erode / Dilate control sets.
- Despill maths references (andreageremia.it "The Math of Despill"; Foundry
  Ultimatte spill docs; Blender Keying node): limit despill
  `g' = min(g, L(r,b))` with L = min / average / weighted, spill map
  `max(0, g-L)`, screen subtraction, despill bias colour, HueCorrect-style
  per-hue suppression (r_sup/g_sup/b_sup). Basis for Despill + Hue Correct.
- Foundry Nuke ZDefocus / EdgeBlur docs and Natron ZDefocus: depth slices
  blurred per circle-of-confusion, composited back-to-front, blur size
  proportional to inverse-depth difference from focus, aperture shape
  (disc/blades/catadioptric), focal plane, maximum size; EdgeBlur blurs only
  detected matte edges (size, edge multiplier, tint, mix).
- McIntosh et al., "Efficiently Simulating the Bokeh of Polygonal Apertures"
  (ivizlab.sfu.ca) and Barré-Brisebois hexagonal bokeh notes: separable
  rhombus convolutions build hexagon bokeh; gather kernels must be shaped by
  the aperture polygon and highlights boosted pre-blur for crisp bokeh discs.
  We use an own shaped Fermat-spiral gather (<=48 taps, half-res pass) instead
  of the old 28-pass pyramid.

## Name verification
Confirmed current Silhouette nodes: Color Correct, Curves, Glow, Grain,
Light Wrap, Power Matte, Sharpen. The remaining names (Defocus, Despill,
Edge Blur, Erode / Dilate, Hue Correct, Keyer, Levels, Matte Blur,
Matte Edge, Matte Ops, Z Defocus) are legacy/generic compositing node names
from the SilhouetteFX-era node set that this bundle was built from; they are
kept as the plain searchable names the bundle already used, minus the HX
prefix. "Erode / Dilate" spelling kept as-is.

## Core fixes vs the Claude originals
- Defocus 28 passes -> 3 (highlight boost, shaped-aperture gather at 0.5
  scale, composite); Glow 19 -> 4 (extract, two blur scales, composite);
  Z Defocus 15 -> 4 (CoC, two blur scales, depth composite with near bleed).
- Grain: dropped the bundled 1024px texture; fully procedural per-channel
  grain with size/softness/response controls.
- Every plugin: 50-65 functional params (original controls first, generic
  finishing last and neutral), exactly 14 presets with non-empty `set`
  (Default lists all scalar/colour/point defaults), premultiplied alpha,
  `textureLod` for offset samples, loops <=64 taps/pass.

## Honest limits (also in descriptions where relevant)
- Power Matte: no interactive shape trimap or ML matting; alpha is estimated
  from foreground/background colour samples + edge-aware refinement.
- Z Defocus: needs a depth layer for real depth; without one it falls back to
  luminance/alpha/gradient. Single-layer gather, so occluded background
  cannot be truly reconstructed.
- Keyer/Despill: single-pass colour-difference/limit maths, not a
  proprietary keyer; fine hair still needs a good plate.
- Light Wrap / Matte Ops: second image comes from a layerImage param; without
  it they fall back to the source's own blurred colours / alpha.
