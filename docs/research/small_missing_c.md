# small_missing_c — kx_all / hx_all / Rowbyte omission audit

Date: 2026-12-19. Generator: `tools/batches/small_missing_c.py`.
Output: `claude-src/small_missing/<slug>/` (7 new shaders).

## Vendor identification (evidence)

- **kx_all = CROSSPHERE (.Koizumi), aescripts.** Every existing
  `claude-src/kx_all/*/plugin.json` description ends "Independent counterpart
  of the CROSSPHERE tool … Not affiliated with or endorsed by CROSSPHERE or
  aescripts" (ids `community.kxfx.*`, names prefixed "KX …"). The 7 existing
  slugs match the historical CROSSPHERE bundle exactly (Bokeh, Fractal Noise
  3D, PixelBlend/Pixel Bender Accelerator, Power Cylinder / Droste /
  Hyperboloid / Sphere).
- **hx_all = Boris FX Silhouette nodes.** Every existing
  `claude-src/hx_all/*/plugin.json` description says "Independent counterpart
  of the Boris FX Silhouette node … Not affiliated with or endorsed by
  Boris FX" (ids `community.hxfx.*`, names prefixed "HX …"). Silhouette is a
  node-based roto/paint/compositing app also sold as an AE/OFX plug-in, so
  its "AE list" is its node list (154 nodes in 2021, 400+ now incl. Sapphire /
  Mocha / Particle Illusion / ML nodes — those belong to other suites or are
  not shader-feasible).
- **Rowbyte** is itself: Plexus, Aura, Stipple, Fast Bokeh Pro, the TV
  Distortion bundle (Data Glitch, Bad TV, TVPixel, Dot Pixels, Separate RGB)
  and Buena Depth Cue (Atmosphere, Camera Mapper, Depth, Falloff Lighting,
  Flipside, Rack Focus, and historically 3D Composite).

## Full lists vs existing (diff)

### CROSSPHERE (aescripts author page, 10 items incl. 1 bundle)
Existing: Bokeh, Fractal Noise 3D, Pixel Bender Accelerator (as
"PixelBlend Accelerator"), Power Cylinder, Power Droste, Power Hyperboloid,
Power Sphere.
**Missing: NormLight, Fractal Terrain** (both newer than the bundle the
existing set came from), plus **Vortex Sort** (free tool listed by PluginLane /
FolioPlugins, not on the aescripts author page). Fractal 3D Bundle is just
Fractal Noise 3D + Fractal Terrain. → Implemented all three.

### Boris FX Silhouette (node groups: Color, Composite, Diffusion, Filter,
Film Lab, Image, Key, Light, Special Effects, Time, Tints, Transform, Warp…)
Existing hx set covers the core keying/matte/color/filter nodes (Color
Correct, Curves, Defocus, Despill, Edge Blur, Erode/Dilate, Glow, Grain, Hue
Correct, Keyer, Levels, Light Wrap, Matte Blur/Edge/Ops, Power Matte,
Sharpen, Z Defocus).
**Missing well-known + shader-feasible: zMatte** (flagship keyer alongside
Power Matte), **Regrain** and **Degrain** (grain-management trio with
Denoiser ML). Implemented those three.
Skipped: Primatte (already exists elsewhere in repo as gx_all
`primatte-keyer`), Roto / Paint / Morph / Pin Warp / Power Mesh / Inpaint /
tracker / EZ Mask / Mask ML / Matte Assist ML / Denoiser ML / UpRes ML /
Retime ML / Stability (interactive or ML), Sapphire / Continuum / Mocha /
Particle Illusion nodes (other suites, covered elsewhere), and the long tail
of generic utility nodes (Crop, Flip/Flop, Invert, Clamp, Checkerboard,
Color Bars, OCIO, Cryptomatte, Cache, Note, DOD…) — not well-known effects
and mostly covered by AE-native equivalents; a full 400-node clone is out of
scope for an omission pass.

### Rowbyte
Existing 15 cover Plexus, Aura, Stipple, Fast Bokeh, all 5 TV Distortion
tools, and 6 Buena Depth Cue tools. **Missing: 3D Composite** (in the
original Buena Depth Cue list per Rowbyte's own announcement and the O'Reilly
plug-in guide; dropped from later 6-plugin listings when Falloff Lighting is
counted instead). Implemented it.
Skipped: Comp Screenshot and OBJ Sequence Exporter (utility/exporter, not
shaders). **Deep Glow / Deep Glow 2 are Plugin Everything, not Rowbyte**
(they appear on the aescripts Rowbyte page only via tag/cross-sell filtering;
already implemented in px_all). Render-only licences are not effects.

## Implemented (own maths, original names, no KX/HX prefixes)

| Slug | Name | Id | Params | Core algorithm |
|---|---|---|---|---|
| normlight | NormLight | community.crossphere.normlight | 64 | Normal/depth-map relighting: point/spot/parallel/ambient, Lambert/toon/wrapped, Blinn specular + roughness/metalness, depth-march self-shadow, alpha/depth/normal edge mask for backlight+rim, Fresnel env reflection (layer or procedural), IOR refraction |
| fractal-terrain | Fractal Terrain | community.crossphere.fractal-terrain | 61 | Heightfield ray-march (56 steps + bisection) over own value-noise fBm; mountain/lava/lunar-crater (Voronoi)/ripple/dune/canyon types, flatten band, terraces, sea/lava plane, snow line, slope colouring, sun shadow march, fog/atmosphere, sky+sun |
| vortex-sort | Vortex Sort | community.crossphere.vortex-sort | 53 | True rank pixel sort (12–24 samples, O(n²) rank select) along twisted tangent/radial spiral paths, sort keys, thresholds, blocks, mask-layer order |
| zmatte | zMatte | community.silhouette.zmatte | 56 | Screen-dominance keyer with bg/fg sliders, primary+secondary matte combine (fat/skinny/average/multiply), DeArtifact/screen smoother, spill modes, matte shrink/blur/wrap via re-keyed ring taps, edge colour/blur, light wrap, garbage/holdout |
| regrain | Regrain | community.silhouette.regrain | 53 | Grain extraction from sample layer (high-pass) + regeneration jitter, or synthesised gaussian/uniform/blue-noise/clumped cell grain; per-channel + shadow/mid/high response |
| degrain | Degrain | community.silhouette.degrain | 52 | Bilateral-style guided denoise (16–48 golden-angle taps, range weights), luma/chroma split, noise profiles, band/channel amounts, deband/block reduction, grain add-back |
| 3d-composite | 3D Composite | community.rowbyte.3d-composite | 51 | Depth-channel compositing: foreground-plane occlusion, camera parallax/zoom/roll, depth DOF, depth fog, cast shadow onto background, depth-gradient lighting |

All: 14 presets (Default = every default explicitly, others non-empty),
original controls first, 16-param finishing section last (grade, highlight
glow, grain, vignette, pulse, master blend/mix), category ≤ 32 chars,
description ≤ 512 chars with independent/not-affiliated line,
`aureaPlugin: 3.1`, shared.glsl prepended, loops ≤ 64, `textureLod` for
offset samples. Note bool/int params are `float` in GLSL — comparisons use
`> 0.5` / `int(x + 0.5)`.

## Validation

- `python3 tools/batches/small_missing_c.py` — regenerates all 7.
- `tools/pack_plugin.py --check` — ok for all 7.
- `node /tmp/glslwasm/check.mjs claude-src/small_missing/<7 dirs>` —
  compiled 7/7 passes, 0 failures.
- Param-use audit: every param id occurs in its shader (no filler).
- Not touched: existing plugins, dist/, git, Drive. (Other agents'
  `lxfx` plugins also appeared in `claude-src/small_missing/` during this
  run; left alone.)

## Sources

- https://aescripts.com/authors/crossphere-k/products/ (CROSSPHERE catalogue:
  NormLight, Fractal Terrain, Fractal 3D Bundle + the 7 existing)
- https://pluginlane.com/developer/crossphere-koizumi/ and
  https://pluginlane.com/plugin/crossphere-vortex-sort/ (Vortex Sort: twist,
  radial/rotational sorting, block size, sort-order layer)
- https://gfxplugin.com/product/43315/normlight (NormLight: normal+depth
  inputs, channel invert, AE light types, Lambert/toon, specular
  roughness/metal, backlight/rimlight edge mask, reflection/refraction
  Fresnel, visualisation)
- https://www.toolfarm.com/buy/fractal_terrain/ and
  https://aaeplugins.com/plugins/fractal-terrain/ (terrain types Mountain /
  Lava / Lunar / Ripple, Flatten Band, fog/atmosphere, camera/lights,
  texture projection, DOF)
- https://borisfx.com/products/silhouette (400+ nodes, node groups,
  zMatte/Power Matte/Primatte keying, matte shrink/grow/blur/wrap)
- https://cdn.borisfx.com/borisfx/store/silhouette/2023-0-0/Silhouette-2023-0-WhatsNew.pdf
  (Primatte, Denoiser ML, Regrain sampling/regenerating grain, UltraGrain)
- https://www.scribd.com/document/22474224/zMatte-User-Guide (zMatte:
  multiple mattes, bg/fg sliders, DeArtifact, spill, shrink/blur/wrap,
  light wrap, edge colour/blur)
- https://www.rowbyte.com/blog/buena-depth-cue (Buena list incl.
  3D Composite), https://docs.rowbyte.com/ (Rowbyte product docs list),
  https://www.oreilly.com/library/view/plug-in-to-after/9780240815657/xhtml/19_chapter10.xhtml
  (original Depth Cue set incl. 3D Composite, Fog→Atmosphere)
- https://aescripts.com/authors/rowbyte/products/?aes_compatibility_aftereffects=187
  (Rowbyte catalogue; TV Distortion bundle contents)
