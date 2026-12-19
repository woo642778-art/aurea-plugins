# Irrealix — research notes (2026-12-19, quality rebuild)

Sources are vendor pages/docs and technique articles. No Shadertoy or vendor
code was copied; techniques were re-implemented with own maths.

## Vendor / product sources

- Irrealix home (product list + one-line positioning):
  http://irrealix.com/
- Dust Transition docs/product:
  https://irrealix.com/docs/dust-transition/dust-transition
  https://irrealix.com/plugin/dust-transition
- proGradient (evolution of freeGradient) product/interface:
  https://irrealix.com/plugin/progradient
  https://irrealix.com/docs/progradient/interface
- LoopFlow product: https://irrealix.com/plugin/loopflow
- Stretch product: https://irrealix.com/plugin/stretch
- MosaicArt interface/product:
  https://irrealix.com/docs/mosaic_art/interface
  https://irrealix.com/plugin/mosaic_art
- Nebulosity overview/product:
  https://irrealix.com/docs/nebulosity/overview
  https://irrealix.com/plugin/nebulosity
- Potok interface/product:
  https://irrealix.com/docs/potok/interface
  https://irrealix.com/plugin/potok
- Reka Grid basics: https://irrealix.com/docs/reka-grid/basics
- Volna product/interface/arrowhead/gradients:
  https://irrealix.com/plugin/volna
  https://irrealix.com/docs/volna/Interface
  https://irrealix.com/docs/volna/arrowhead
  https://irrealix.com/docs/volna/gradients

## What the originals actually are (v1 gap analysis)

1. **DustTransition** — GPU dissolve into *millions of pixel-sized
   particles*. Key control is **Transition Completion 0–100%**. Transition
   Type: Linear (Angle, Feather) / Noise (two algorithms, scale, contrast) /
   Image (brightness of another layer drives the dissolve shape; brighter
   dissolves first). Distortion: five noise types (Fractal, Fluid, Cubic,
   Spiral, Gabor), amplitude/scale/speed. Forces: Gravity, Wind (incl. Z
   toward camera in 3D mode). Details: Gradient Ramp colorize (+noise,
   blend mode), edge Roughness, Particle Layers 1–10 (opacity 10–30%
   recommended when layered), Shine (random super-bright pixels, Density).
   Later: MSAA, visibility probability, dust size, draw mode.
   *v1 gap: generic directional dissolve + blob particles; wrong control
   names, no image-driven mode, no gradient colorize/shine/layers.*
2. **FreeGradient** — now **proGradient**. Classic free modes: Linear,
   Radial, Angular with Offset animation, Scale (repeat), Loop/Mirror/Invert.
   Pro modes: **Magnet** (magnetic field lines, Along/Cross), **Contour**
   (fills closed shapes/alpha/text, gradient normal to boundary),
   **Mask Path** (bezier path, Along/Across), **Stripes** (discrete bands,
   random per-stripe offset), **Gradient from Layer** (incl. random stripes
   sampling), color interpolation **RGB / OKLAB / HCL** with hue direction
   (short/long, CW/CCW), opacity ramp, dithering, 2-points vs parametric
   placement, distortion noise types.
   *v1 gap: freeform point gradient only — a different tool.*
3. **Gaussian Splatting** — real-time renderer of 3D Gaussian Splatting
   (.ply) files with camera. A shader plugin cannot load .ply scenes, so
   ours is an honest 2D counterpart: anisotropic splats derived from the
   layer (structure-tensor orientation, depth from luma/layer, camera
   orbit parallax, view-dependent colour). Description must say so.
   *v1 gap: isotropic cell blobs, no covariance/orientation/depth/camera.*
4. **LoopFlow** — cinemagraph/plotagraph: **two masks** define flow area and
   direction; image slides along a mesh generated between the masks.
   Default loop duration **3 s**. Forward/backward, blend Linear / Soft
   Noised / Wiped with per-layer blend curves, Speed Ramp, Base Points
   Density, Animation Direction Along/Across, FlowMap noise shaped by mask
   direction, start/stop cycle.
   *v1 gap: generic looping warp, no masks, no two-phase loop crossfade.*
5. **MosaicArt** — grid split + **Unite Tiles Iterations/Threshold**: merge
   neighbouring cells of similar colour into bigger cells. Base Size,
   Base Grid Pivot/ScaleX/ScaleY/Rotation, Cell Scale (Value + Source
   lightness Factor + Randomize + Layer), Cell Offset With Ramp
   (Direction/Factor/Ramp/Animate, row delay), Tile Types: **Texture**
   (layer, Current Frame/Timeline multi-frame by lightness/random),
   **Color Circles**, **Color Lines** (hue offset per strip), **Stretch**
   (centre row stretched over cell), **Magnification** (Sphere/Waves/
   Displacement/Free Form lens array), Truchet rotation, built-in presets.
   *v1 gap: uniform tiles, no merging — the headline feature was missing.*
6. **Nebulosity** — **raymarched volume**. Base Form Box/Sphere
   (Width/Height/Depth, Diameter), Density Feather Ramp, layer masking
   Cut/Extrude + Subtract/Multiply, up to **3 noise layers** (Volume /
   Spiral / Worley / Inverted FBM; Density Offset/Contrast, Evolution),
   Scattering Density + Absorption Color, Emission Source Color/Layer/
   Gradient distributed by Density/Radial/Noise, up to 10 point lights,
   generated Stars, Mosaic post, Spiral distortion, Render Max Steps +
   step jittering, depth compositing.
   *v1 gap: flat 2D fbm nebula picture, no volume/light/absorption.*
7. **Potok** — fluid gradients: noise generator (Fluid/Voronoi/Smoke/Worley;
   Contrast/Brightness/Offset/Evolution+Loop/Complexity/Scale), masked by
   layers (multiply + add layers), Colorize Modes Gradient / Gradient from
   Layer / Reflection / Refraction, gradient Offset/Scale/Loop/Randomize,
   Alpha Threshold, **Lines**: isolines over noise height (count/width,
   gradient, blend Normal/Add/Multiply, randomize, alpha noise).
   *v1 gap: flow warp of the image instead of generated fluid gradient.*
8. **RekaGrid** — parametric shape instances on grid points (rows/cols,
   width/height/centre, regular/hexagonal). Shape: any point count
   (triangle/rect/hex/circle), Middle offset → star, Shelf Length,
   Rounding, fill or stroke. Almost every instance parameter is
   **Value + Noise + Layer** (Radius, Rotation, Offset X/Y, Color, Alpha,
   visibility), Noise&Layer Offset remaps range, textured quad / timeline
   frames sprites, per-instance scripts, 3D Z offset.
   *v1 gap: decorative grid lines, not shape instances.*
9. **Stretch** — stretch pixels along curved paths made with **two masks**,
   **Along or Across** masks. Stretch Ramp, noise+ramp distortion animated
   by Noise Offset, Strips Random Factor, one-click seamless loop flow,
   Opacity Ramps along/across, Mesh Wireframe Preview, Base Mesh Points.
   *v1 gap: directional smear, no mask paths/ramps/strips.*
10. **Volna** — **advanced stroke plugin** (not a wave distorter — v1 was
    simply the wrong effect). One/two masks blended into multiple strokes;
    gradient fill (unlimited stops, 3 interpolations), Perlin/sine
    distortion, Thickness Ramp, Opacity Ramp, Lines or Points mode,
    parametric Arrows at ends, Cross-Lines Gradient, gradient
    Offset/Random/Loop, randomize controls, sprites, trim Offset/End
    animation, Feather.
    *v1 gap: entire effect concept wrong.*

## Technique sources (learned, not copied)

- Particle dissolve: erode by moving threshold, emit at edge; per-speck
  seeded closed-form motion, luminance-scaled scatter, colour fringing
  while airborne, twinkle/shine, small grain size reads as dust.
  https://remocn.dev/docs/transitions/particle-dissolve
  https://edit.trysometh.ing/techniques/vfx-particle-dissolve
- Nebula raymarching: density = domain-warped fbm confined by soft shape,
  threshold carves holes, Beer–Lambert transmittance, front-to-back
  emission accumulation, jittered steps hide banding.
  https://flexarion.eu/en/devlog/raymarching-nebula-shader/
- Domain warping / fbm: nested fbm(p + fbm(p + fbm(p))) with rotated
  octaves gives marbled fluid shapes.
  https://antoineboucher.info/CV/blog/posts/shadertoy-six-shaders/
- Curl noise: curl of a noise potential is divergence-free (Bridson et
  al.); 2D form is the rotated gradient of a scalar potential; advect
  coordinates iteratively for fluid flow without sinks/sources.
  https://www.mysimulator.uk/articles/curl-noise-flow-field/
- Gaussian splatting maths: anisotropic covariance Σ = R·S·Sᵀ·Rᵀ,
  projected 2D ellipse, alpha = opacity·exp(−½ dᵀΣ⁻¹d), front-to-back
  transmittance compositing.
  https://www.masterallarts.com/learn/gaussian-splatting-from-zero/03-anisotropy-covariance/
  https://www.sahilramani.com/2026/06/how-gaussian-splatting-renders/
- Pixel stretch: repeat a thin sampled strip along a path; rows end at
  different lengths; protect subject, streak variation.
  https://lidatools.com/docs/grade/pixel-stretch/
- Quadtree mosaic: recursively split quads whose sampled colour variance
  exceeds a threshold; deterministic per-quad samples so all texels in a
  quad agree; flat areas stay large, detail splits fine.
  https://ciphrd.com/articles/building-a-quadtree-filter-in-glsl-using-a-probabilistic-approach/

## Rebuild decisions

- Masks (LoopFlow/Stretch/Volna/FreeGradient Mask Path) are represented by
  cubic-bezier control points (point params), since AUREA shader plugins
  have no AE mask access. Two-mask tools get two beziers.
- Ramps use AUREA `curve` params; gradients use 5 own colour stops so
  RGB/OKLAB/HCL interpolation is real (the built-in gradient param cannot
  be re-interpolated), except where a gradient param is the control itself.
- Layer-driven features use `layerImage` params with connected-guards.
- Default looks match promo intent: Dust mid-transition, FreeGradient
  vivid linear, Gaussian recognizable splat image, LoopFlow flowing band,
  MosaicArt merged flat tiles, Nebulosity coloured volume + stars on black,
  Potok smooth fluid gradient, RekaGrid shape-instance grid, Stretch
  mask-path smear, Volna multi-stroke gradient lines.

## Rebuild outcome (v1.1.0)
All 10 cores rewritten per above; main/original controls first in original
order, finishing sections (glow/grade/grain/vignette/final blend) last and
neutral by default (glow/grain/vignette 0 unless promo needs them), defaults
give the promo look with zero tweaking. 51-65 params, 14 presets each,
validate 0 errors/warnings, GLSL 30/30 passes. Known limits: Gaussian
Splatting is a 2D layer-derived approximation (no .ply); AE masks are bezier
point paths; Nebulosity raymarch bounded (half-res, <=56 steps, 2 lights vs
original 10); DustTransition particle layers capped at 4 visual layers.
