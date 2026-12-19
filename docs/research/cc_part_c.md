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
