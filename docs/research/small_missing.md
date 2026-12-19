# Small-vendor omissions audit (BAO/Mettle/Plugin Everything/LaForge/
RE:Vision/Video Copilot/Crossphere/Silhouette/Rowbyte/Satori/
Pixel Sorter Studio/Zaebects)

# Small-missing batch A — BAO / Mettle / Plugin Everything audit (2026-12-19)

Independent counterparts; own maths/presets only, no original code, presets
or assets. Generator: `tools/batches/small_missing_a.py` (imports
`other_b_common` plug/preset/COMMON finishing; own STD deep section + writer
targeting `claude-src/small_missing/`). Every plugin: 50-57 params, 14 presets
(Default = all defaults, non-empty), original controls first, finishing last.

## Sources

- BAO: aescripts BAO Plugins author/product pages + trending/tag listings
  (Boa, Bones, Joint, Layer Sculptor, Mask 3D Warper, Mask Avenger 2,
  Mask Brush, Distortion Selector 2, Dynamic Comp 2, Perspective Changer,
  Distortion Bundle = Boa+Layer Sculptor+Joint); toolfarm compatibility list;
  prior notes `docs/research/claude_bx.md`.
- Mettle: aescripts Mettle author page (FreeForm Pro, Mantra V2, Flux,
  SkyBox 360 Post FX / Post FX 2, SkyBox 360/VR Tools for Premiere,
  Transitions Pack 1/2); mettle.com SkyBox navigation chart PDF (Studio V2:
  Creator/Extractor/Composer/Convertor/Rotate Sphere/Viewer/Project 2D;
  360/VR Post FX: Blur, Chrom. Aberrations, Color Gradients, De-Noise,
  Digital Glitch, Fractal Noise, Glow, Sharpen; Premiere transitions:
  Iris Wipe, Mobius Zoom, Spherical Blur); SkyBox 360/VR Tools manual PDF
  (Blur Blurriness; Denoise Noise Type/Level; Glow Luma Threshold/Radius/
  Brightness/Saturation/Tint; Project 2D Scale deg, Stereo Disparity,
  Rotate Source/Projection X/Y/Z; Rotate Sphere Tilt X/Pan Y/Roll Z;
  Sharpen Amount 0-100); B&H SkyBox Suite / 360 Post FX listings (suite =
  Studio V2 + 360 Post FX + Premiere Tools/Transitions + VR Player; Post FX
  = Blur/Denoise/Sharpen/Glow, equirect mono 2:1 + stereo 1:1 over-under);
  aescripts Mantra V2 page + Mantra V2 manual (ObjX 3D import/export,
  Spherify, Graphix, Distribution controls); CG Channel Adobe SkyBox
  acquisition; prior notes `docs/research/claude_mx_mantra_a.md`.
- Plugin Everything: plugineverything.com/products-3 full product list
  (Repeater, AutoFill 2, Quick Chromatic Aberration 3, Shadow Studio 2,
  Deep Glow, Odometer, Better Bokeh, TextBox 2, Displacer Pro, Cartoon
  Moblur, Digit Fiddler, Thicc Stroke, Text Border, Discotext, Extended
  Coffee Break, Effect Matte, HandyCam, FXAA, Path Visualizer, Text Delay,
  Bezier Node, OCD Renamer, Monospacer, Label Maker, New Project Templates);
  plugineverything.com/thicc-pro (dashes/dots, pen/cap/join, gradient editor,
  built-in repeater, width modes); aescripts listings (Deep Glow 2,
  TextGrad per-character/word/line gradient, Effect Matte expansion/
  roundness/feather/invert); prior notes `docs/research/claude_px.md`.

## Audit diff

### BAO (bx_all) — complete, nothing implemented
Full catalog = Boa, Bones, Joint, Layer Sculptor, Mask 3D Warper,
Mask Avenger 2, Mask Brush (+ Mask Brush Fill module), Distortion
Selector 2, Dynamic Comp 2, Perspective Changer — all already in bx_all.
Sub-modules (Bones Puppeteer/Overlaps Manager, Mask Avenger Shape Avenger/
Mask Reader, Mask 3D Warper Distorter/Renderer) are covered inside the
existing counterparts, not separate products. Distortion Bundle is a bundle.

### Mettle (mx_all) — SkyBox suite missing
Existing: Mantra stylization set (16-ish incl. Globe Preview), Flux,
FreeForm Pro, ShapeShifter. Missing: the whole SkyBox suite (acquired by
Adobe, discontinued as Mettle product) and Mantra ObjX / FreeForm (non-Pro).
Implemented (AE effect names from the SkyBox chart, category
"Mettle SkyBox", ids `community.mettle.*`):
- `skybox-rotate-sphere` SkyBox Rotate Sphere — Tilt/Pan/Roll sphere
  rotation, frame layouts, pole pinch/patch, seam blend, auto-rotate.
- `skybox-project-2d` SkyBox Project 2D — Scale (deg FOV), Rotate
  Source/Projection XYZ, stereo disparity, transparent/original/solid bg.
  Limitation: one source layer serves as both graphic and 360 background.
- `skybox-viewer` SkyBox Viewer — sphere-to-plane rectilinear/fisheye/
  stereographic/cylindrical extraction, FOV, pan/tilt/roll, grid overlay.
- `skybox-convertor` SkyBox Convertor (original spelling) — equirect /
  cubemap cross / cubemap strip / little planet / fisheye both ways via a
  direction-vector intermediate.
- `skybox-360-post-fx` SkyBox 360 Post FX — documented Blur/Denoise/
  Sharpen/Glow controls (original names/order) plus Post FX 2 additions
  (Chrom. Aberrations, Digital Glitch, Fractal Noise, Color Gradients),
  all seamless via longitude wrap.
Skipped: SkyBox Studio Creator/Extractor/Composer + VR Player (comp/workflow
tools and a headset player app, not layer effects); SkyBox 360/VR Tools and
Transitions Pack 1/2 (Premiere Pro only; Iris Wipe/Mobius Zoom/Spherical
Blur are two-clip transitions); Mantra ObjX (3D file import + USDZ/glTF AR
export — codec/file tool, no shader equivalent); FreeForm non-Pro (subset of
existing FreeForm Pro); Mantra Node Panel (scripting panel).

### Plugin Everything (px_all) — newer/omitted effects missing
Existing: AutoFill, Cartoon Moblur, Quick Chromatic Aberration 3, Deep
Glow, Deep Glow 2, Discotext, Displacer Pro, Extrude, Shadow Studio 3,
TextBox 2, TextDelay. Implemented (ids `community.plugineverything.*`):
- `thicc-stroke` Thicc Stroke — variable-width contour stroke, trim, caps.
- `thicc-pro` Thicc Pro (newer flagship) — dashes/dots, pen shapes,
  3-colour gradient modes, built-in repeater with hue shift.
- `effect-matte` Effect Matte — alpha/rounded-box/ellipse/polygon matte,
  expansion/roundness/feather/invert/border.
- `fxaa` FXAA — own FXAA-style luma edge detection + directional blend.
- `path-visualizer` Path Visualizer — contour line, vertex dots, tangent
  handles, blueprint grid, draw-on. Limitation: contour from alpha, no
  glyph/path access, vertex placement is spacing-based approximation.
- `text-border` TextBorder — auto-fitting border ring around alpha with
  gap/gradient/dash/shadow.
- `textgrad` TextGrad (newer) — gradient fitted per character/word/line/
  layer (cell-size approximation of glyph bounds), stagger hue, blend modes.
- `repeater` Repeater — any-layer copies, linear/radial/grid, per-copy
  offset/scale/rotation/opacity/hue. (Distinct from Mantra Repeater.)
- `odometer` Odometer — rolling seven-segment digit wheels, start/target,
  easing, decimals, separator. Limitation: procedural digits, no font glyphs
  or word/glyph counting modes.
Skipped (script/panel/preset only): Digit Fiddler (expression text tool,
  overlaps Odometer), HandyCam (camera rig script), Bezier Node, Monospacer,
  OCD Renamer, Label Maker, New Project Templates, Extended Coffee Break
  (joke render-slowing script), Better Bokeh (gamma-correction preset).
Version bumps already covered: AutoFill 2, Shadow Studio 2/3, TextBox 2,
Quick Chromatic Aberration 3, Deep Glow 2.

## Techniques (own maths)
Equirect direction <-> uv, XYZ sphere rotation, longitude-wrap sampling for
seamless 360 work, stereo over-under/side-by-side eye remapping, cubemap
cross/strip face mapping both ways, stereographic/fisheye projections,
alpha-gradient signed-distance approximation for contour strokes/borders/
mattes, FXAA-style luma range + gradient-direction blending, inverse-
transform copy compositing for Repeater, seven-segment digit SDFs with
rolling-wheel interpolation for Odometer. Loops <= 64 taps (blur disc),
Repeater <= 32 copies, FXAA search <= 16 steps.

## Validation
- `python3 tools/batches/small_missing_a.py` — 14 plugins, 50-57 params,
  14 presets each.
- `python3 tools/pack_plugin.py --check claude-src/small_missing/<slug>`
  for all 14 — ok.
- `node /tmp/glslwasm/check.mjs <14 dirs>` — compiled 14/14, 0 failures.
- No slug/id/name collisions with existing small_missing or bx/mx/px sets.


---

# Small missing B — ProductionCrate LaForge / RE:VisionFX / Video Copilot audit

Date: 2026-12-19. Generator: `tools/batches/small_missing_b.py`
(regenerates only the 22 slugs below into `claude-src/small_missing/`).
Existing `lx_all` / `rx_all` / `vx_all` slugs were not touched.

## Sources

- ProductionCrate plugin suite (40 plugins, formerly LaForge Suite), full
  table with one-line descriptions: https://www.productioncrate.com/plugins
- RE:Vision Effects Effections for After Effects (current product table):
  https://revisionfx.com/products/effections/after-effects/
- REZup features (AI upscale, sharpness/contrast/noise controls):
  https://revisionfx.com/products/rezup/after-effects/
- VFR2CFR (variable frame rate handling):
  https://revisionfx.com/products/vfr2cfr_variable_frame_rate/
- RE:Flexor (Cut Morph 1-input / View Morph 2-input, spin/streak/swirl):
  https://www.motionmedia.com/mm-blog/reflexor-after-effects-frame-interpolation
- Video Copilot free plug-ins roundup (ORB, VC Reflect, Glass Eyes controls):
  https://www.toolfarm.com/news/freebies_video_copilot_freeafter_effects_plug_ins_templates_roundup/
- Video Copilot compatibility list (plug-in roster):
  https://www.videocopilot.net/support/category/compatibility
- VC Reflect control names seen in tutorials (Floor Position, Reflection
  Angle 180, Reflection Distance %, Reflection Falloff 0.30) — mirrored as
  the first controls/defaults of `vc-reflect`.

Techniques are standard (domain-warped fbm, Bayer/blue-noise dither, radial
occlusion godrays, Lucas–Kanade flow vs history frame, equirect sphere
mapping, mirrored floor reflection); all maths written from scratch, no
Shadertoy/vendor code, presets or assets copied.

## ProductionCrate LaForge (lx_all: 29 existing)

Vendor list (37 AE effects + apps): ASCII, Crates 3D Displace, Crates
Aurora, Crates Black Hole, Crates Camera Shake, Crates Chromatic
Aberration, Color Warp, CRT Factory, Cubic Fractal, Dither Works, Doodle
Outline, Easy Glow, Easy Godrays, Edge Blur, Crates Film Grade, Crates
Final Grain, Crates Glass, Crates Halation, Halftone, Height Relight,
HyperGlitch, Kaleidoscoper, Crates Lens Fog, Crates Light Wrap, Long
Gradient, Long Shadow, Crates Object Glow, Perfect Screen, Crates
Pixelate, Crates Rain, Crates Rec Overlay, Retro Film Essentials, Crates
Ring Bokeh, Crates Star Flare, Unmult, Crates Vibrance, Crates VHS Master.
Apps/tools: Portal, Crates Video Upscaler (standalone), RenderCrate,
SoundsCrate, FootageCrate/RenderCrate Blender.

Already covered (incl. renamed): crates-crt ≈ CRT Factory,
crates-lightray ≈ godrays concept (but not the searchable name),
crates-fidelityfx-upscale ≈ upscaler concept, plus legacy
crates-distortion / crates-glow not in the current vendor table.

Implemented (13): `color-warp`, `dither-works`, `doodle-outline`,
`easy-godrays`, `edge-blur`, `crates-film-grade`, `crates-halation`,
`kaleidoscoper`, `crates-lens-fog`, `crates-object-glow`,
`perfect-screen`, `retro-film-essentials`, `crates-vibrance`.

Skipped: Portal / RenderCrate / SoundsCrate / Blender tools (asset
browsers/installers, no shader equivalent); Crates Video Upscaler
(standalone AI app; upscale concept already covered by
crates-fidelityfx-upscale and now REZup).

## RE:VisionFX (rx_all: 14 existing)

Current Effections list: DEFlicker, DE:Noise, FieldsKit, ReelSmart Motion
Blur, RE:Flex, RE:Flexor, RE:Fill, RE:Grade, RE:Lens, RE:Match, RE:Map,
SmoothKit, Twixtor, Video Gogh, REZup, VFR2CFR. Legacy PV Feather and
Shade/Shape also already exist in rx_all.

Name audit: `rx_all/motion-blur` is named "RX Motion Blur" (description
cites ReelSmart Motion Blur) and `rx_all/retime` is "RX Retime"
(description cites Twixtor) — the searchable original names were missing,
so both were implemented under their original names as new slugs without
touching the existing ones. "RE:Timer" is not a current RE:Vision product
(not in the Effections table); Twixtor is the current retiming tool.

Implemented (6): `twixtor`, `reelsmart-motion-blur`, `re-grade`, `rezup`,
`re-flexor`, `vfr2cfr`. The four time tools use `uses:["history"]`.

Honest approximations: Twixtor / ReelSmart Motion Blur / RE:Flexor /
VFR2CFR use single-previous-frame Lucas–Kanade flow + warp/blend, not
RE:Vision's multi-frame tracking; they need sequential playback and will
artefact on large/occluding motion. RE:Flexor has no face tracking or true
second input (history frame stands in for the other view). VFR2CFR cannot
read source timestamps in AUREA, so phase/cadence are user-set. REZup is
edge-directed sharpening/detail synthesis, not the vendor's ML models.
All descriptions state the approximation.

Skipped: none of the current AE list remain unimplemented.

## Video Copilot (vx_all: 7 existing)

Plug-in roster: Color Vibrance, Element 3D, Heat Distortion, Optical
Flares, Saber, Twitch, Pro Shaders (material library), ORB, VC Reflect,
Glass Eyes, Sure Target 2, FXConsole. BackLight is an HDRI library.

Implemented (3): `orb` (layer as equirect surface map; no AE lights —
built-in light controls instead), `vc-reflect`, `glass-eyes` (no motion
tracking; position/look are manual controls).

Skipped: Sure Target 2 (AE camera-target controller; AUREA shader has no
camera API — script/panel territory, not a shader), FXConsole (effects
search panel; already exists as `plugins/fxconsole`), BackLight /
Pro Shaders asset libraries (pro-shaders already approximated in vx_all).

## Validation

- `python3 tools/batches/small_missing_b.py` — 22 plugins, 50–58 params,
  14 presets each (Default lists all defaults, all sets non-empty).
- `python3 tools/pack_plugin.py --check claude-src/small_missing/<slug>`
  — 22/22 ok.
- `node /tmp/glslwasm/check.mjs claude-src/small_missing/<slug>...`
  — compiled 22/22 passes, 0 failures.
- No name/id collisions with existing `claude-src/*/*` or `plugins/*`.
- Loops ≤64 taps, offset samples via `textureLod`, shared.glsl prepended,
  original/core controls first, finishing sections last.


---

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


---

# Small-missing batch D — Satori / Pixel Sorter Studio / Zaebects audit (2026-12-19)

Independent counterparts; own maths/presets only, no original code, presets
or assets. Generator: `tools/batches/small_missing_d.py` (imports
`other_b_common` plug/preset/COMMON finishing; own STD deep section + writer
targeting `claude-src/small_missing/`, refusing to overwrite a folder whose
plugin id is not this batch's). Every plugin: 52-65 params, 14 presets
(Default = all defaults listed explicitly, non-empty), original controls
first/in original order, promo defaults, finishing last, category <= 32,
description <= 512 with independent/not-affiliated line, `aureaPlugin` 3.1,
shared helpers prepended, `textureLod` sampling, strict GLSL 450.
Existing 43 `small_missing` slugs checked first; no collisions (59 total
after this batch). Existing vendor id prefixes kept: `community.pssx.*`,
`community.zbfx.*` (Satori would be `community.safx.*`).

## Sources

- Satori: aescripts tag/author listings showing Pixel Melt, Time Bend,
  Split Blur, Pixel Stretch, Pixelocybe, Block Swap, Recursive Mosaic,
  Geometric Filter, Curve Tracer (e.g.
  https://aescripts.com/tag/product/list/tag/pixelation/?aes_compatibility_premiere=231&cat=44 ,
  https://aescripts.com/tag/product/list/tag/distortion/?aes_compatibility_aftereffects=392&aes_compatibility_premiere=192);
  prior notes `docs/research/claude_satori.md` (all 9 names/controls verified
  against aescripts + toolfarm product pages). No tenth Satori product found
  in current listings; Split Blur v1.5 Twirl is an update of an existing
  effect, not a new one.
- Pixel Sorter Studio: vendor documentation index (the full current list of
  20) https://www.pixelsorter.studio/support/docs and per-effect docs pages
  read in full for controls/order/defaults:
  https://www.pixelsorter.studio/support/docs/pixelsorter4 ,
  /voxelsorter , /topograph , /comicvision , /amalgam , /crtpro , /heatmap ,
  /jlitch , /reallenses , /timefield , /vhspro (all under
  https://www.pixelsorter.studio/support/docs/); aescripts author listings
  (14 items incl. MAD PAINTER 2 and Pixel Sorter 4) via search; prior notes
  `docs/research/claude_pss.md`.
- Zaebects: aescripts listings (Signal, Physarum, Modulation 2, JPEG glitch,
  Zaebects Bundle = Signal+Physarum+Modulation 2), toolfarm Modulation page
  https://www.toolfarm.com/buy/zaebects_modulation/ (Omega/Phase/Distortion,
  lowpass filters, Greyscale/RGB/CMY/CMYK/HSV colour modes = v2 features),
  and current catalog listings naming the newer tools: Oscilloscope
  (https://aaeplugins.com/plugins/oscilloscope/ — test/picture/audio/path
  signal sources, picture/audio/path gain, signal resolution, steps per
  loop, beam point density, trace frequency, phosphor fade, beam
  width/brightness/flicker/curvature), Vectory
  (https://aaeplugins.com/plugins/vectory/ — Particles/Static Trails/Trails
  modes, gravity points, spawn rate, count, lifetime, size variation,
  directional bias, fluctuation, brightness cutoff), Slitscan
  (https://aaeplugins.com/plugins/slitscan/ — vertical/horizontal slices
  over time, expression-driven masks), Zaebects Fryer (iterative
  reprocessing / deep-fried buildup, intensity), Lorenz System (script
  turning Lorenz/Rossler strange attractors into paths). Lorenz/Rossler/
  Thomas/Aizawa equations are the standard published ODE systems
  (sigma=10, rho=28, beta=8/3 classic Lorenz values).

## Audit diff

### Satori — complete, nothing implemented
Full AE list (9): Block Swap, Curve Tracer, Geometric Filter, Pixel Melt,
Pixel Stretch, Pixelocybe, Recursive Mosaic, Split Blur, Time Bend — exactly
the existing `Satori_Plugins_Bundle` set. No missing effect found.

### Pixel Sorter Studio — 11 implemented, 2 skipped
Current docs list (20): Amalgam, BallPoint, Comic Vision, CRT Pro,
Face Director, Face Swapper, Glasswork, Heatmap, HydroChrome, Jlitch,
MAD PAINTER, Motion Extractor, Motion Mosh, Pixel Galactic, Pixel Sorter 4,
Real Lenses, Timefield 4D, Topograph, VHS Pro, Voxel Sorter.
Existing covered 7 of these plus legacy Pixel Sorter 2/3.
Implemented (category "Pixel Sorter Studio", the AE category in the docs):
- `pixel-sorter-4` Pixel Sorter 4 (65 params) — threshold-band strips
  reordered by rank along the sort angle (25-tap strip sampling, contiguous
  in-band run detection), Simple/Advanced, Affect inside/outside, Stretch +
  priority, Trigger/Sort By incl. XOR, Pop + Pop Where, strip blur, Block
  Width/Height, Invert/Mirror, Resolution, Cycle, Anim Growth, Offset +
  Random, Feather Start/End, noise-broken trigger, Sorted/Gradient/First/
  Last/Matte/Map outputs, Preserve Alpha.
- `voxel-sorter` Voxel Sorter (62) — heightfield voxel columns (luma /
  approx depth / external depth layer), grid size, depth steps/amplitude,
  Skirt/Solid/Surface, voxel sort by luma rank along X/Y or restacked Z,
  size gaps, bevel/roundness, specular + tint, AO from neighbour heights,
  world rotation view. No AI depth model (noted in description).
- `topograph` Topograph (57) — elevation contour lines via
  fract(elevation*N)/gradient distance (anti-aliased, constant px width),
  number/bias/gamma, dashes, trim draw-on, index lines, Custom/Reveal/
  Smooth/Elevation/Gradient colour, White/Black/Over Original/Transparent.
  SVG export is not a shader feature (noted).
- `comic-vision` Comic Vision (65, history) — flatten + tones posterize,
  ink lines, silhouette + rim glow, halftone Dots/Lines/Crosshatch in
  shadows, subject/background misregistration split, speed lines, Activate
  On Motion (history diff) / Always. Subject matte is an
  alpha/centre/skin-tone approximation or a matte layer, NOT the original
  AI person model (noted in description).
- `crt-pro` CRT Pro (64) — Input RGB/S-Video/Composite/RF (chroma bleed,
  dot crawl, ghosting, snow), Lines + Interlaced, TVL softness, sync
  jitter, vertical roll, tint, colour temperature, tube gamma, beam width
  widening with brightness (beam bloom), misconvergence, Aperture/Slot/
  Shadow phosphor masks, P22/P4/P1/P3 phosphors, curvature + corner
  radius, glow/halation, ambient, Black/Bezel/Transparent background,
  flicker, Power collapse to line/dot.
- `vhs-pro` VHS Pro (54) — SP/LP/EP, tape wear, snow, tracking noise band,
  head-switching tear, edge wave, ringing, luma smear, chroma bleed/delay,
  hue phase error, saturation, deck sharpen, interlaced fields, dropouts
  and colour-dropout bands, scale-with-size, Mix. Defaults near the docs'
  "typical tape" mid-slider values.
- `jlitch` Jlitch (53) — JPEG-style reconstruction (per-block quantised DC
  + two AC gradient terms, chroma subsampling 4:4:4/4:2:2/4:2:0), error =
  grained source − reconstruction, shaped by amplification/gamma/threshold/
  blur/colour space (RGB/YCbCr/LAB-approx/HSV/Luminance), Add/Subtract/
  Multiply/Screen/Overlay/Difference/Error Only blending, optional error
  source layer. Approximation of a real JPEG codec, own maths.
- `heatmap` Heatmap (60) — heat field from Auto Subject approximation
  (centre prior + skin/saturation/luma), Pick Point or Structure; sensor
  resolution grid, Blocky/Smooth/Edge Aware detail, relief, texture,
  material response, 12 thermal palettes (own gradient stops), sensor sim
  (thermal noise, fixed pattern, blooming, scan lines), auto/manual levels,
  readout markers. No AI model (noted in description).
- `amalgam` Amalgam (53) — Laplacian-style three-band frequency blend
  through target/source-brightness or directional-wipe mask, Transition,
  Smoothness, Pyramid Levels widening band softness, warp toward target,
  colour match, seam glow; target layer input with a mirrored/graded
  fallback so the default transition reads without a second layer.
- `real-lenses` Real Lenses (61) — glass object (Biconvex/Biconcave/
  Meniscus/Ball/Reeded/Fluted/Prism/Faceted/None) with material IOR
  (Crown/Flint/Silica/Dense Flint/Diamond/Water) driving bend + dispersion,
  housing ring, reflections/coating/wear; camera lens models (Ideal,
  Double-Gauss, Cooke Triplet, Petzval swirl, Retrofocus, Telephoto,
  Meniscus, Singlet) as distortion/swirl character, focal length, f-stop +
  defocus bokeh with blade polygon, anamorphic squeeze, cat eye, bokeh
  rim, highlight boost, flare. Analytic optics, not raytracing (noted).
- `timefield-4d` Timefield 4D (63, history) — 14-slice time volume
  (Solid/Translucent/Separated Slices/Cross Section), Over/Additive/
  Maximum/Average, opacity-from + threshold/softness, Motion Only,
  glass/frost/edge glow/iridescence, frames before/after/step, cut,
  trail fade/tint, length, bend to ring, rotation/scale, point cloud,
  Transition Completion. Slices interpolate current↔history frames, the
  only frames a shader can see (noted in description).
Skipped: Face Director and Face Swapper — AI face identity/expression
tools; no honest shader approximation exists, so none was faked.
MAD PAINTER 2 is a version update of the existing MAD PAINTER; Pixel
Sorter 2/3 are legacy versions already covered.

### Zaebects — 5 implemented
Existing: JPEG Glitch, Modulation, Physarum, Signal. Modulation 2's v2
features (colour modes, lowpass filters) are already in `zb-modulation`,
so no duplicate was made; the bundle is not an effect.
Implemented:
- `zb-oscilloscope` Oscilloscope (57, history) — Picture (contour beam +
  scanning waveform on the signal-resolution grid), Test Lissajous and
  Path rose parametric traces (min-distance beam), Audio approximated from
  image-column energy (noted), picture/audio/path gain, threshold, steps
  per loop, beam density/width/brightness/flicker, phosphor fade,
  curvature, graticule, transparent output, composite on original.
- `zb-fryer` Fryer (52) — iterative reprocessing loop (up to 16 passes of
  contrast/saturation/sharpen/posterize/hue-drift/channel-shift/block
  crush/noise with feedback zoom/rotate), process modes, glow buildup.
- `zb-vectory` Vectory (54, history) — brightness-steered streamline LIC
  for Static/Animated Trails; jittered-grid particles advected along the
  flow for Particles mode; spawn rate, lifetime, size variation,
  directional bias, fluctuation, brightness cutoff, gravity point.
- `zb-slitscan` Slitscan (52, history) — time profile (Linear/Centre/
  Wave/Radial/Rings/Luma) driving echo-tap interpolation between history
  and current along the scan direction, slit position/width staying sharp,
  time bands, RGB time split, scan speed/direction.
- `zb-lorenz-system` Lorenz System (56) — Lorenz/Rossler/Thomas/Aizawa
  ODEs integrated in-shader (RK2, capped warmup), projected with rotation,
  trail fade, colour by depth/speed/mono, glow, up to 3 trajectories,
  composite over layer. Shader counterpart of the path script.

## Validation
- `python3 tools/batches/small_missing_d.py` — 16 plugins, 52-65 params,
  14 presets each (generator asserts param/preset/category/description
  bars and refuses slug collisions with other batches).
- `python3 tools/pack_plugin.py --check` on all 16 folders — all ok.
- `node /tmp/glslwasm/check.mjs` on all 16 folders — compiled 16/16
  passes, 0 failures (strict GLSL 450 against the AUREA header stub).
- Not device-tested; defaults are promo-style approximations. Known
  approximations are listed per effect above (AI mattes/depth/heat,
  history-frame limits, analytic optics, JPEG-style error model).
