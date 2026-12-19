# Claude gx_all (Red Giant) rebuild research

Merged from group notes claude_gx_a..f.md (kept alongside).

---
# Red Giant group A research (2026-12-19)

Sources consulted (vendor docs first; technique only, no code/presets/assets copied):
- Particular: https://help.maxon.net/rg/en-us/Content/html/15-Trapcode-Particular-emitter.html ,
  https://help.maxon.net/rg/en-us/Content/html/03-Trapcode-Particular-overview-of-the-interface.html ,
  https://help.maxon.net/rg/en-us/Content/html/51-Trapcode-Particular-lighting-group.html ,
  https://www.surfacedstudio.com/tutorials/trapcode-particular-fireworks/
- Form: https://help.maxon.net/rg/en-us/Content/html/04-Form-summary-of-ui.html ,
  https://help.maxon.net/rg/en-us/Content/html/16-Form-base-form.html ,
  https://help.maxon.net/rg/en-us/Content/html/03-Form-what-is-form.html
- Mir: https://help.maxon.net/rg/en-us/Content/html/05-Mir-geometry.html ,
  https://help.maxon.net/rg/en-us/Content/html/07-Mir-fractal.html ,
  https://help.maxon.net/rg/en-us/Content/html/10-Mir-shader.html ,
  https://help.maxon.net/rg/en-us/Content/html/08-Mir-material.html
- Tao: https://help.maxon.net/rg/en-us/Content/html/05-Tao-path-generator.html ,
  https://help.maxon.net/rg/en-us/Content/html/08-Tao-segment.html ,
  https://help.maxon.net/rg/en-us/Content/html/04-Tao-interface-overview.html
- 3D Stroke: https://help.maxon.net/rg/en-us/Content/html/04-3D-Stroke-interface-overview.html
- Shine: https://help.maxon.net/rg/en-us/Content/html/03-Shine-pre-process.html ,
  https://help.maxon.net/rg/en-us/Content/html/04-Shine-source-point-and-ray-length.html ,
  https://help.maxon.net/rg/en-us/Content/html/05-Shine-shimmer.html
- Starglow: https://help.maxon.net/rg/en-us/Content/html/01-Starglow-trapcode-starglow.html ,
  https://help.maxon.net/rg/en-us/Content/html/05-Starglow-main-controls.html ,
  https://help.maxon.net/rg/en-us/Content/html/04-Starglow-pre-process.html
- Lux: https://help.maxon.net/rg/en-us/Content/html/04-Lux-interface-overview.html ,
  https://help.maxon.net/rg/en-us/Content/html/03-Lux-introduction.html
- Horizon: https://help.maxon.net/rg/en-us/Content/html/01-Horizon-trapcode-horizon.html ,
  https://help.maxon.net/rg/en-us/Content/html/03-Horizon-quickstart.html
- Knoll Light Factory: https://help.maxon.net/rg/en-us/Content/html/Stylize_knoll-light-factory-ez.html
  (EZ page documents the shared flare vocabulary: brightness/scale/light location/color/angle,
  obscuration layer+type; full version adds editable elements)
- Optical Glow: https://help.maxon.net/rg/en-us/Content/html/02-optical-glow.html
- Uni.Chromatic Glow: https://help.maxon.net/rg/en-us/Content/html/Blurs-and-Glows-chromatic-glow.html

AE search names verified against docs: Particular, Form, Mir, Tao, 3D Stroke, Shine,
Starglow, Lux, Horizon (Trapcode, plain names in Effect menu), Knoll Light Factory,
Optical Glow, Uni.Chromatic Glow (Universe prefix). All match the task list.

## Original concepts / control order (summary)
- Particular: Emitter (behavior, particles/sec, type point/box/sphere/grid/layer,
  position, direction+spread, velocity+random, emitter size) -> Particle (life,
  type sphere/glow/star/streaklet/sprite, size/opacity + over-life, color) ->
  Physics (gravity, air resistance, wind, turbulence field affect position/size,
  spherical field) -> Aux System (emit continuously, life/size/opacity) ->
  World transform / visibility (DOF, near/far fade) / rendering (motion blur).
  Promo: dense glowing fountain/explosion, soft round particles, trails.
- Form: Base Form (box grid/strings, sphere layered, size XYZ, particles XYZ,
  position/rotation) -> Particle (type, size, opacity, color) -> Layer Maps
  (color/alpha, displacement, size; audio-reactor style via layer) -> Disperse &
  Twist -> Fractal Field (displace, flow evolution, complexity) -> Spherical
  Field -> Kaleidospace. Promo: undulating dotted wave surface / sphere.
- Mir: Geometry (plane/OBJ, size, vertices XY, position/rotation, bend) ->
  Fractal (amplitude XYZ, frequency, evolution, complexity) -> Material (color,
  ambient/diffuse/specular/metal/reflectivity) -> Shader (flat/smooth/density,
  draw fill/wireframe/points) -> Visibility (fog). Promo: shaded fractal terrain.
- Tao: Path Generator (circle/line/fractal, size, center, taper start/end) ->
  Segment (extrude/repeat N-gon, repeat sphere, segments, sides, size, twist) ->
  Offset -> Repeat Paths -> Fractal Displacement -> Material & Lighting ->
  Visibility fog. Promo: glossy ribbon/tube sculpture along a path.
- 3D Stroke: Path/shape -> color (over path ramp) -> thickness/feather ->
  start/end/offset/loop -> taper -> transform bend/bend axis, position, rotation
  -> repeater (instances, scale, displacement, rotation). Promo: neon write-on
  stroke bent in 3D, repeated echoes.
- Shine: Pre-process threshold (+mask) -> source point -> ray length -> shimmer
  (amount/detail/phase/loop) -> boost light -> colorize (3/5-color) -> source/
  shine opacity, transfer mode. Rays emanate FROM source point through bright
  areas (radial blur toward source), not a generic glow.
- Starglow: Pre-process (input channel, threshold, threshold soft, mask) ->
  streak length, boost light -> individual lengths (8 directions) -> individual
  colors / colormaps A/B/C -> shimmer -> opacities/transfer. Star streaks only
  on highlights.
- Lux: renders AE point/spot lights themselves visible: point model
  (natural 1/R^2 / radius / radius+source / source), intensity, softness, radius;
  spot model (natural/distance/constant), cone. It does NOT primarily relight
  the layer; volumetric light representation is the point. (Our version adds
  optional layer illumination as a clearly-labelled extra, default modest.)
- Horizon: camera-aware infinite background: image/gradient mapped inside a
  giant sphere (equirect), pan/tilt/roll/FOV from camera, gradient stops.
  Not a flat gradient: must reproject spherically.
- Knoll Light Factory: lens flare from a light location: glow, halo, ring,
  streaks, sparkle/star, anamorphic, ghost elements along the light-to-center
  axis, brightness/scale/color/angle, obscuration by layer alpha/RGB.
- Optical Glow: photographic bloom: amount, size (uniform or XY, size by
  channel), falloff (100 = inverse-square), highlights only, highlight rolloff,
  radiate + center, vibrance, colorize, inner/outer tint, glow only, dimensions,
  quality, alpha handling, footage type (video/log/linear gamma).
- Uni.Chromatic Glow: threshold, highlight cutoff, threshold blur, intensity,
  boost, glow radius + radius X/Y, RGB split H/V, color from source, tint,
  per-channel shift H/V + blur H/V + mix, blend with original + blend mode, mask.

## Concept errors / weaknesses in the Claude GX versions
- All: invented "GX " name prefix (unsearchable), several sparse param sets
  (chromatic-glow 8, optical-glow 14, lux 19, shine 26, horizon 29,
  light-factory 30) and few presets; particular/form/stroke-3d had the opposite
  problem (66-125 params, cluttered, hard to use).
- Particular/Form/Starglow/Optical/Chromatic: 15-26 passes of generated code —
  heavy, slow to install/render; rebuilt with 3-5 passes, <=64 taps each.
- Lux was modelled as a generic light/fog overlay; original is visible
  point/spot light volumes with natural/radius/source models.
- Horizon risked reading as flat gradient; rebuilt as spherical reprojection
  with pan/tilt/roll/FOV + equirect layer map + procedural sky.
- Shine/Starglow rebuilt around true radial-ray / 8-direction streak maths on
  thresholded highlights with shimmer + colorize/colormaps, promo defaults.
- Mir/Tao/3D Stroke: rebuilt as heightfield raymarch / path-segment SDF /
  closest-path-sample SDF so taper, bend, wireframe, shading behave spatially.

## Honest limits (also in plugin descriptions)
Analytic shader approximations: no AE camera/lights/masks, no OBJ/3D model,
no layer emitter sampling of arbitrary layers beyond a connected layerImage,
particle counts capped by per-pixel loop budget (multi-pass splats), Lux light
is placed by point controls instead of reading comp lights, Horizon camera is
pan/tilt/roll/FOV controls. Own maths throughout; no original code/presets.

---
# Claude GX group B research (Magic Bullet color + VFX tools)

Date: 2026-12-19. Own maths/presets throughout; no original code, presets,
LUTs, measured stock data or assets copied. Techniques only.

## Name verification

Marketing names carry suite prefixes ("Magic Bullet Looks/Colorista/Cosmo/
Mojo/Denoiser/Film/Renoiser", "VFX Supercomp/Spot Clone Tracker"), while
Maxon help pages title the tools plainly (Looks tool pages, "Spot Clone
Tracker", "Supercomp", "Magic Bullet Cosmo II/Mojo II" overviews listing
plain control names). Kept the plain AE search names assigned for this
group — Looks, Colorista, Cosmo, Mojo, Denoiser, Film, Renoiser,
Supercomp, Primatte Keyer, Spot Clone Tracker, King Pin Tracker, Lens
Distortion Matcher — with suite in the category (Magic Bullet Color /
Red Giant Composite/Keying/Utility/Distort). No "GX" prefix. Note: some
retail listings use "VFX Supercomp" / "VFX Spot Clone Tracker"; if the
parent wants the VFX prefix for search parity it is a one-line rename in
the generator, but plain names match the help-doc titles.

## Sources

- Maxon color grading overview: https://www.maxon.net/en/solutions/color-grading
- Maxon compositing overview: https://www.maxon.net/en/solutions/compositing
- Looks color-correction tools (Colorista wheels = lift/gamma/gain, Pop
  -100..100, Mojo II tint/punch/bleach/fade/blue squeeze/skin squeeze):
  https://help.maxon.net/rg/en-us/Content/html/12-MBL-matte-tools.html
- Looks film tools (Film Negative stock/temp/tint/exposure/contrast/
  saturation/vintage-modern/grain/strength, Halation amount/size):
  https://help.maxon.net/rg/en-us/Content/html/13-MBL-film-tools.html
- Cosmo II overview (Show Selection, Skin Sample, Selection Offset/
  Tolerance, Skin Smooth, Preserve Detail/Contrast, Sharpen Texture,
  Restore Noise, Auto Color Correct, Skin Yellow/Pink, Skin Color Unify,
  Strength): https://help.maxon.net/rg/en-us/Content/html/03-Cosmo-overview.html
- Mojo II overview (My Footage Is, Mojo, Mojo Tint, Punch It, Bleach It,
  Fade It, Blue Squeeze, Skin Squeeze, Corrections exposure/cool-warm/
  green-magenta/skin yellow-pink, Show Skin Overlay, Strength):
  https://help.maxon.net/rg/en-us/Content/html/03-Mojo-overview.html
- Denoiser III overview (Reduce Noise, Smooth Colors, Preserve Details,
  Sharpen Amount/Radius — five sliders, per-frame noise profile):
  https://help.maxon.net/rg/en-us/Content/html/03-Denoiser-overview.html
- Renoiser overview (Sharpen, Sharpen Edges Only, Grain Amount/Preset/
  Size/Texture/Log Grain/Monochrome, per-channel amounts, tonal-range
  Highlight/Midtone/Shadow; rebuilds image from virtual grain):
  https://help.maxon.net/rg/en-us/Content/html/03-Renoiser-overview.html
- Colorista slider controls (Strength, Temperature/Tint/Exposure/
  Contrast, Highlight Boost, Saturation/Hue, HSL, Saturation EQ,
  Structure & Lighting highlight regions, Vignette):
  https://help.maxon.net/rg/en-us/Content/html/04-Colorista-slider-controls.html
- Supercomp layer effects (Blur Behind, Color Correction Match
  Background with black/white point %, Core Matte density/soften/grow,
  light wrap Diffusion vs Encroachment, reverse wrap, haze, edge
  erode/blend, grain management, heat blur, optical glow):
  https://help.maxon.net/rg/en-us/Content/html/06-Supercomp_layer-effects.html
- Spot Clone Tracker (Clone From + Spot reticles, inner zone + dashed
  feather ring, colour-matched clone, methods Clone/Repair/Texture
  Repair/Texture Clone/Fill/Custom, My Footage Is Video/Log/Linear):
  https://help.maxon.net/rg/en-us/Content/html/Spot-Clone.html
- Suite listings (Magic Bullet = Looks/Colorista/Denoiser/Mojo/Cosmo/
  Renoiser/Film; Film = 22 negative + 4 print stocks, grain, vignette;
  VFX suite tool list, King Pin planar pinning, Lens Distortion Matcher
  undistort/match for wide/GoPro/fisheye):
  https://www.bhphotovideo.com/c/product/1300889-REG/red_giant_mbt_suite_d_magic_bullet_suite_13.html
  https://www.bhphotovideo.com/c/product/1506300-REG/red_giant_vfx_suite_f_vfx_suite.html/overview
  https://www.bhphotovideo.com/c/product/1506302-REG/red_giant_vfx_supercomp_f_vfx_supercomp.html
- Primatte (Auto Compute, Adjust Light, Smart Sample, Clean BG/FG,
  hybrid/core matte, speck/hole, de-artifacting, spill sponge/killer,
  restore detail, light wrap, colour matcher):
  https://www.bhphotovideo.com/c/product/565071-REG/Red_Giant_PRIMK_PRO_D_Primatte_Keyer_v4_0_Software.html

## Concept errors / quality gaps in the Claude versions fixed here

- All: invented "GX ..." names (unsearchable), several with 0 presets
  (spot-clone, king-pin) or 4-6 sparse presets, most far under the
  50-65 param bar (cosmo 18, mojo 15, denoise 13, film-stock 16,
  grain-lab 20, primatte 19, king-pin 8, lens 8).
- looks-lab: 74 params / 40 presets but clutter-first flat chain; rebuilt
  as tool-chain order (style, subject, wheels, lens, camera, post) with
  promo default (teal shadows, warm highlights, diffusion, vignette).
- color-pro: 95 params (bloat, hard to use); rebuilt to 64 with original
  order first (strength/exposure/temp/tint/contrast, wheels, HSL, key,
  structure/pop/vignette) and a working HSL qualifier key.
- cosmo: generic smoothing; rebuilt around documented Skin Sample +
  Selection Offset/Tolerance, frequency separation, preserve detail/
  contrast, shine/blemish/wrinkle, colour unify. Colour-keyed only.
- mojo: mostly right control names but thin; added hue separation toward
  teal/orange, blue/skin squeeze, skin protection, footage-type curves.
- denoise: claimed temporal without a real history path; now uses
  `uses:["history"]` + `aurea_history` with a 3x3 block motion search
  and motion gate, plus multi-scale band shrinkage and bilateral pass.
- film-stock: generic stocks; now negative+print stock pairing,
  push/pull, vintage/modern, halation colour, gate weave, flicker.
  Stocks are own parameterisations, not measured data.
- grain-lab: overlay-style grain; now grain displaces sampling
  (texture rebuild), clumping, log grain, tonal response, adaptive
  edge-only sharpen before grain, per documented Renoiser controls.
- supercomp: 34 params, background handling thin; now light wrap
  (Diffusion/Encroachment), reverse wrap, edge erode/blend, core matte,
  black/white-point + colour match to background layerImage, haze/fog,
  glow, diffusion, heat blur, contact shadow, grain match. Limit: one
  foreground + one background, not the original multi-layer stack.
- primatte-keyer: basic chroma distance; now auto screen estimate from
  frame corners, clean BG/FG, core matte, speck/hole, de-artifact,
  adjust-light evening, four spill methods, light wrap, shadow keep.
- spot-clone: 0 presets, spots only; now documented cleanup methods,
  clone-from offset/rotate/scale per spot (4 spots), colour match,
  texture blend, overlay. Honest limit: no tracking.
- king-pin: 8 params, plain corner pin; now mesh subdivision/bulge,
  motion-blur feel, colour/haze/light-wrap/grain match, contact shadow,
  insert layerImage. Honest limit: no planar tracking.
- lens-distortion-matcher: 8 params; now k1/k2/k3 + tangential, optical
  centre/shift, anamorphic squeeze, focal/sensor scaling, CA correction,
  vignette correction, match/redistort modes, grid check. Manual
  coefficients; no automatic lens detection.

## Implementation notes

- Generator: tools/batches/claude_gx_b.py (imports claude_gx_common).
  Original controls first, FINISH last; 51-64 params, 14 presets each
  (Default + 13 variants), promo defaults.
- Multi-pass blur/energy passes at scale 0.25/0.5 where the effect needs
  them (Looks, Colorista, Cosmo, Denoiser, Film, Renoiser, Supercomp,
  Primatte, King Pin); Mojo, Spot Clone, Lens are single-pass.
- History sampler confirmed as `aurea_history` with `uses:["history"]`
  (see tools/batches/ob_part_a.py, vimager.py and the GLSL check stub).
- Param-id macro collisions: GLSL params are macros, so helper argument
  names must not equal param ids (tint/contrast/toe/shoulder/hueShift/
  method/opacity...). Local helpers use q_-prefixed argument names.
  `texture` is a reserved param id (Renoiser uses `grainTexture`).
- Validation: pack_plugin --check OK for all 12; GLSL compile 21/21
  passes, 0 failures.

---
# Claude GX group C research (2026-12-19)

Sources consulted (technique/control reference only, no code copied):
- Maxon Universe tools locator: https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
- Maxon Point Zoom: https://help.maxon.net/rg/en-us/Content/html/point-zoom.html
- Maxon Prism Displacement: https://help.maxon.net/rg/en-us/Content/html/Distortions_prism-displacement.html
- Maxon Chromatic Displacement: https://help.maxon.net/rg/en-us/Content/html/01-chromatic-displacement.html
- Maxon Fisheye Fixer: https://help.maxon.net/rg/en-us/Content/html/Utilities_fisheye-fixer.html
- Maxon Camera Shake Transition (control vocabulary): https://help.maxon.net/rg/en-us/Content/html/Transitions_camera-shake-transition.html
- Adobe Blur & Sharpen (Bilateral/Camera Lens): https://helpx-origin-ew1.aws116.adobeitc.com/uk/after-effects/using/blur-sharpen-effects.html
- Adobe Distort (Wave Warp/Mirror): https://helpx.adobe.com/cz/after-effects/using/distort-effects.html
- Adobe CC Kaleida: https://blog.adobe.com/en/publish/2019/08/30/create-beautiful-kaleidoscope-patterns-with-after-effects

## Name verification / corrections
- Current Universe locator lists Point Zoom (Blurs and Glows), Camera Shake
  (Utilities), Prism Displacement (Distortions), Fisheye Fixer (Utilities).
  AE prefix is lowercase `uni.` per Maxon plugin overview.
- `prism` slug: real name is **uni.Prism Displacement**, not "Uni.Prism".
  Core is luminance/alpha-map glass refraction with per-channel refraction,
  map levels and lighting — not a generic kaleidoscope (facets kept only as
  an extra section).
- `lens-distort` slug: real Universe tool is **uni.Fisheye Fixer**
  (Utilities), a correction tool (Lens Angle Narrow/Medium/Wide/Superview +
  Fine Tune), not a creative "Lens Distort". Rebuilt as correction-first
  with negative amount adding barrel/fisheye, category Universe Utilities.
- Bilateral Blur, Camera (Lens) Blur, Directional Blur, Radial Blur,
  Kaleidoscope (CC Kaleida), Mirror, Wave Warp are NOT in the current
  Universe locator; they are AE-native effect names (legacy Universe had
  e.g. Radial Blur / Fish Eye Distortion). Kept the assigned `uni.` search
  names + categories for this bundle, but matched AE-native control
  vocabulary/order (Radius/Threshold/Colorize; iris shape/roundness/aspect/
  rotation/diffraction fringe, blur-map focal distance, highlight gain/
  threshold/saturation; Wave Type/Height/Width/Direction/Speed/Pinning/
  Phase; CC Kaleida Center/Size/Mirroring/Rotation/Floating Center;
  Mirror Reflection Center/Angle).
- Chromatic Displacement is Red Giant VFX Suite (plain name, no uni.):
  Displacement layer, Map Behavior (Center/Stretch/Tile), Layer Alpha
  (Use/Ignore/Cut Out), Soften Displacement Layer, Uniform Displacement,
  Displace X/Y, Displace Spread, Spread Chroma, Chroma Tint, Spread
  Quality. Height-map gradient (organic), not AE Displacement Map value
  offset — Claude's version had map channel/midpoint value-offset thinking.
- Point Zoom is a glow/zoom-ray tool: Position, Length, Blend with
  Original, Blend Mode, mask section — rays converge on the point.
- Camera Shake (Utility): handheld/shakycam presets, frequency, scale/
  crop to hide edges, shake + crop sections; transition sibling adds
  Amplitude X/Y, Dampening, Position Random, Rotation, RGB Separation,
  Motion Blur Shutter, Random Seed.

## Claude concept errors found
- All: GX prefix names (unsearchable), 4-14 params, 3-6 presets, sparse.
- bilateral-blur: only radius/tolerance/iterations/mode/mix; no Colorize,
  detail/cartoon flatten, protections.
- camera-blur: 26 passes yet no depth/focus region, no roundness/fringe
  behaviour tied to iris; highlight controls present but no focal distance.
- directional-blur: 5 params, no falloff/center protection/bias.
- point-zoom: close in spirit but no mask, inner clear zone, ray decay
  shaping beyond one knob.
- radial-blur: type/center/amount/mix only; no inner/outer falloff.
- camera-shake: reasonable list but single-pass no shutter trajectory
  sampling distinction, no drift/breathe/rolling shutter, style vague.
- chromatic-displacement: value-offset displacement (AE style) instead of
  height-gradient; missing Spread Chroma/Tint/Quality, map behavior/alpha.
- kaleidoscope: generic segments; missing CC Kaleida tile/mirroring modes.
- lens-distort: invented creative distort; original is Fisheye Fixer
  correction with lens-angle presets.
- mirror: mode/center/angle/offset only; no seam blend/gap/quad detail.
- prism: generic center/amount prism; original is map-driven refraction
  with lighting and per-channel settings.
- wave-warp: decent list but no pinning/antialiasing/propagation; height/
  width semantics muddled.

## Implementation notes / honest limits
- Bokeh is a variable-radius gather (not true scatter), so bright discs
  behind sharp foregrounds are approximated.
- Displacement uses height gradients of source/map layer; no true 3D
  refraction or occlusion.
- Shake motion blur samples the analytic trajectory within one frame;
  no inter-frame history.
- Fisheye correction is a polynomial/equidistant model, not a calibrated
  GoPro profile.

---
# Claude GX group D research (2026-12-19)
Sources (Maxon help unless noted): Universe Tools Locator
https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html ;
Glitch https://help.maxon.net/rg/en-us/Content/html/Stylize_glitch.html ;
Holomatrix II https://help.maxon.net/rg/en-us/Content/html/Stylize_holomatrix-ii.html ;
Long Shadow https://help.maxon.net/rg/en-us/Content/html/long-shadow.html ;
Retrograde https://help.maxon.net/rg/en-us/Content/html/Stylize_retrograde.html ;
Analog https://help.maxon.net/rg/en-us/Content/html/Stylize_analog.html ;
Universe 2025.1 pixel-dither tools
https://support.maxon.net/hc/en-us/articles/17217909363484-Universe-2025-1-0-November-6-2024 ;
ToonIt legacy styles (Adorama/B&H listings, Universe 1.3 notes).
No original/Shadertoy code, presets or textures copied; own maths.

## Name verification / concept errors in Claude bundle
- All: GX prefix unsearchable, 9-29 params, 4-7 presets, some empty sets,
  15-22 pass glow pyramids (slow), textures shipped (retro-pixel/retrograde).
- crt: no current "Uni.CRT"; current CRT tool is Uni.Analog (scan line
  direction/scale/spacing/feather/amount, interference, curvature, aspect).
  Kept assigned Uni.CRT slug/name, Analog-style controls + phosphor mask.
- datamosh / hex-tile / pixel-sort: no current Universe tool of that name in
  the Tools Locator; kept assigned Uni. names as legacy/search names.
  Datamosh core was sound (history) but buried; rebuilt block-advection.
- edge-glow: real, Blurs and Glows category (not Stylize); controls glow/
  brightness/saturation/tint for titles/logos. Claude put GX Stylize.
- glitch: real Stylize; documented order Compression, Compression Last,
  Glitch Frequency/Speed(+Random), Small/Wide Glitches (+height, blend,
  saturation, difference, displacement X/Y), Random Seed, Unmult.
- halftone: current tool is Halftone Dither (2025.1, dot size/spacing);
  kept Uni.Halftone, CMYK screen model retained (concept was correct).
- holomatrix: correct name Uni.Holomatrix II. Documented: More Damage,
  More Often, Punch It, Effect Scale, UnMult, Alpha Edge Fix, Frame Rate
  (10fps default)+randomness/duration, glow, Scan Lines, Color Separation.
- long-shadow: real; Angle, Length, Color, Shadow Opacity, Expansion,
  Source Crop, Mask, Composite Over Source. Claude had only 9 params.
- retro-pixel: no such tool; current pixel-art tool family is Pixel Dither
  (Halftone/Ordered/Error-Diffuse/Threshold/Custom Dither + Palettes).
  Renamed Uni.Pixel Dither; ordered dither only (no error diffusion).
- retrograde: real; Film Stock 8/16mm scanned textures, 18 FPS default,
  Frame Size 4:3 default/Square/16:9, Image Offset, Edge Style, Vignette,
  Film Fading, Color Process, Saturation, Exposure, Blur, Grime
  (Dust Count/Scale, Hair, Splotch). Ours procedural, no scanned textures.
- toonit: legacy Uni.Toonit (ToonIt Cartoon/Paint/Outlines/Retouch;
  styles Flat Cartoon, Graphic Novel, Comic Noir, Half-Tone, Stipple,
  Poster Paint, Marker, Gouache; Supersmart Blur). Not in current locator.

---
# Claude GX group E research (2026-12-19)

Group: vhs, grid, star-field, light-leaks, day-for-night, unmult, shadow,
reflection. Rebuilt in place under `claude-src/gx_all/<slug>` by
`tools/batches/claude_gx_e.py`. Techniques learned from docs/tutorials and
general shader practice; all maths written from scratch, no Shadertoy or
vendor code/presets/textures copied.

## Name / category verification

Universe effects appear in AE as `uni.<Name>` (Maxon plugin overview says
tools are named `uni.[effect]`); this rebuild uses the `Uni.` capitalisation
requested for search consistency with the other GX groups.

- **vhs -> Uni.VHS, Universe Stylize.** Verified current Universe tool.
  Maxon help "VHS": real analog textures, 18 presets, Enable Color Controls
  (Black Level, Saturation 0-200, Luminance Blur to 20, Chroma Blur to 100,
  Sharpen Radius/Mix, Chroma Offset X/Y default 10/0, Chroma Weave X/Y +
  Speed X/Y, Red/Green/Blue Offset -100..100 and Blur, Color Mix), Enable
  Tape Damage (Tape Noise Type: None/VHS Noise/Bad Tracking/Very Bad
  Tracking/Blank Tape/Vertical Slip/Mixed Tracking/Color Noise/Vertical
  Slip2, Noise Scale, Pop Line Frequency, Frame Jitter to 20, Interlace
  Error Scale + Color 1/2, Offset, Tape Noise, Distortion, Tape Wrinkle
  on/Scroll Speed/Percent Chance/Radius), Enable Text (Play Status + icon,
  status list Play/Stop/Rewind/FF/Eject/Auto Calibration, position, Blink +
  speed; Timecode counter + format + position + Time Offset; Tape Speed
  SP/LP/SLP; Text Shadow, Solid Color, Text Size, Fill Color, Source
  From Tape/From VCR), Frame Style 4x3/Original, Image Offset, Tape Style
  LUT (VHS/Bad VHS/S-VHS/U-matic/Beta/None), Post Noise, Render Alpha,
  Random Seed, Blend with Original. Promo: instantly readable home-video
  tape, tracking damage, OSD text.
  https://help.maxon.net/rg/en-us/Content/html/vhs.html
- **grid -> Uni.Grid, Universe Generate.** Legacy only: "Grid" appears in a
  2018 Universe free-tools listing, but is absent from the current Maxon
  Universe Tools Locator (Generators now: Fractal Background, Gradient Ramp,
  Spectralicious, Turbulence Noise, dither tools; Motion Graphics has Array
  Gun for grid-of-shapes work). Kept as a legacy-name motion-graphics grid
  generator (flat/perspective lines/dots/crosses). No documented original
  control list found, so controls follow grid-generator convention.
  https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
- **star-field -> Uni.Star Field, Universe Generate.** NOT verified as a Red
  Giant/Universe tool: absent from the current Tools Locator and from older
  Universe listings found; "StarField" was a DigiEffects Berserk effect and
  Red Giant's star tools are Trapcode Starglow/Particular/Form. The slug/name
  comes from the Claude bundle, so it is kept for bundle continuity and built
  as a proper procedural starfield generator; description does not claim a
  specific original control set.
- **light-leaks -> Uni.OverLight, Universe Stylize (CORRECTED).** There is
  no Universe "Light Leaks" effect. The light-leak overlay tool is
  **OverLight** (CrumplePop, Universe Stylize): 13 optically captured static
  light-leak overlays, controls Blend Mode, Opacity (default 60), Brightness,
  Saturation, Hue + Hue Intensity, Flicker, Flip Light Leak
  (Vertical/Horizontal/Both), position. **HalfLight** is the separate
  light-leak *transition* library (the light-leaks-transition slug).
  Renamed accordingly; procedural leaks replace the captured textures.
  https://help.maxon.net/rg/en-us/Content/html/overlight.html
  https://www.maxon.net/en/product-detail/red-giant/universe/overlight
- **day-for-night -> Uni.Day For Night, Universe Color.** NOT verified as a
  Universe effect: absent from the Tools Locator. In Red Giant land
  day-for-night is a Magic Bullet Looks grade/preset technique (underexpose,
  blue/moonlight tint, protect practicals, darken sky). Kept under the
  bundle name as a dedicated night-grade tool built on that technique.
- **unmult -> Uni.Unmult, Universe Utilities.** Verified: Universe utility
  descended from Knoll Unmult (original had no controls; alpha from image on
  black, for flares/fire/smoke/water). Current Universe version adds black/
  white background presets, Invert and Tolerance. Extra matte-refinement
  controls (points, gamma, spill, edge) are our functional extension, placed
  after the original three.
  https://help.maxon.net/rg/en-us/Content/html/unmult.html
  http://www.Toolfarm.com/tutorial/toolfarm-plugin-shootout-unmult/
- **shadow -> Shadow, Red Giant Composite.** Verified VFX Suite tool.
  Maxon help "Shadow": T-bar baseline + vertical slant; Shadow Plane (Clip
  to Bounding Box, Axis Setup Bottom/Top/Left/Right/Custom, Axis Start/End,
  Slant & Height, Axis Color), Shadow Style (Shadow Source
  Alpha/Lightness/Luminance/Red/Green/Blue, Shadow Color, Add 2nd Color +
  2nd Color, Opacity, Softness, Softness Aspect default 1, Softness Type
  Simple/Mipmap/Progressive Linear default/Progressive Square, Fade
  Start/Length/Type, Scale Shadow, Offset Shadow), Shadow Bend (Enable,
  Bend Axis Center, Bend Slant & Height, Seam Style/Size/Intensity/Color),
  Shadow Blend (Gamma 0.1-10 default 1, Brightness 0-10 default 1, Random
  Seed, Fade Noise 0-10 default 1, Post Softness 0-10 default 1, Shadow
  Only, Source Opacity, Blend Mode), Displacement (map layer, channel,
  Horizontal/Vertical, Falloff, Contour Detail, Smooth, map behaviour),
  Motion Blur (shutter angle/phase/samples). It is a projected floor shadow,
  NOT a drop shadow.
  https://help.maxon.net/rg/en-us/Content/html/VFX-shadow.html
- **reflection -> Reflection, Red Giant Composite.** Verified VFX Suite
  tool, same plane/bend/blend/displacement architecture as Shadow, with
  Reflection Style Opacity/Softness/Aspect/Type, Fade Start/Length/Type
  (Linear default/Square/Inverse Square), Scale/Offset Reflection, Gamma,
  Brightness, Fade Noise, Source Opacity, Reflection Only, Blend Mode,
  displacement map (e.g. pond ripple footage) for water.
  https://help.maxon.net/rg/en-us/Content/html/Reflection.html

## Concept errors in the Claude versions

- All 8: GX-prefixed unsearchable names, sparse params/presets, empty
  preset sets (install rejection), generic ordering.
- light-leaks: wrong product concept/name entirely (no such Universe tool;
  OverLight is the overlay, HalfLight the transition).
- grid / star-field / day-for-night: presented as current Universe tools;
  Grid is legacy-removed, the other two are not Red Giant tools at all.
- shadow: described partly as a drop shadow; original is a T-bar floor-plane
  projection with slant, bend, seam and displacement - no offset drop shadow.
- unmult: only black removal; current original also inverts for white
  backgrounds and has Tolerance; no matte refinement.
- vhs: decent tape model but missing the documented control order/defaults
  and the OSD text generator (status/timecode/tape speed) that defines the
  promo look, plus Frame Style and Tape Style LUT selection.
- reflection: missing axis setup/start/end, bend+seam, softness types,
  fade types, displacement-map layer input.

## Implementation notes / honest limits

- VHS: procedural tape model (tracking band, head switching, chroma
  bleed/weave, pop lines, dropouts, wrinkle, interlace, block-glyph OSD);
  no captured analog textures or real LUTs - Tape Style is an analytic
  grade approximation.
- Grid/Star Field: analytic AA grid; layered cell-hash stars with radial
  fly-through, streaks, spikes, nebula fbm, shooting stars.
- OverLight: procedural domain-warped leak blooms at quarter res instead of
  optically captured overlays.
- Day For Night: luma/position sky mask, scotopic shift, practical-light
  protection + glow, optional stars/moon/fog; no semantic sky detection.
- Unmult: max-channel unmultiply with points/gamma/spill/edge refinement
  and matte view modes.
- Shadow/Reflection: axis-segment plane geometry in pixel space, progressive
  softness disc blur, bend seam, procedural ripple + optional displacement
  layer, contact darkening (shadow) / tint+ripple (reflection), big margin.
  Motion blur is approximated as directional blur along the slant (no
  temporal samples in AUREA shader kind).

---
# Claude GX group F — Universe transitions research (2026-12-19)

Sources (Maxon help unless noted):
- Universe Tools Locator + Plugin Overview (transition roster, `uni.[effect]`
  naming, Mix 0-100% + Transition B layer in compositors):
  https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
  https://help.maxon.net/rg/en-us/Content/html/plugin-overview.html
- Clock Wipe: Animation curve, Start Angle (default 90), Edge Softness,
  Mirror, Mirror Type (Vertical/Flipped), Counter Clockwise; dual-clock option.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_clock-wipe.html
- Shape Wipe: Shape (Star/Circle/Square/Rectangle), Position, Start Angle,
  Rotation Speed, Reverse, Edge Softness, inner/outer stroke + colors/widths,
  Stroke Blend Mode, Stroke Glow, Glow Intensity (def 2), Glow Radius (def 4),
  Glow Noise. https://help.maxon.net/rg/en-us/Content/html/shape-wipe.html
- Glitch Transition: Transition Style (14), Compression Max, Compression Last,
  RGB Split Max, Small/Wide Glitches Max, Size, Color Mode, Color Saturation,
  Displacement, Random Seed, Unmult.
  https://help.maxon.net/rg/en-us/Content/html/glitch-transition.html
- Color Mosaic Transition: Color Map, Highlights/Midtones/Shadows, Color Mix,
  Evolution Speed, Horizontal/Vertical Scroll, Scale, Aspect, Skew, Glow Mix,
  Glow Radius, Edge Mix, Blend Mode, Seed. Colorful mosaic overlay, not just
  pixelation. https://help.maxon.net/rg/en-us/Content/html/Transitions_color-mosaic.html
- Blinds: 3D sections rotate offset, Animation (Ease In Out Quad), Tiles,
  Dolly, Direction, Motion Blur, Edge Smoothing, Lights.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_blinds.html
- Swish Pan: fast camera pan, direction Right/Left/Up/Down, per-layer exposure.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_swish-pan.html
- VHS Transition: Transition Type (Slide Down default/Up/Wipe/Cut), Tape Noise
  Type (None/Color Noise/Bad Tracking/Very Bad Tracking/Degauss), Tape Noise,
  Tape Distortion (-500..500), Random Noise, Stroke, Wrinkle Distortion/Size
  (max 20%), Color Controls, Frame Jitter, Skew, Monochrome, Frame Style 4:3.
  https://help.maxon.net/rg/en-us/Content/html/vhs-transition.html
- HalfLight: optically captured light-leak transitions, dissolve/crash styles,
  opacity/brightness/hue/direction. Closest real tool to "Light Leaks".
  https://help.maxon.net/rg/en-us/Content/html/Transitions_halflight.html
- Warp: Zoom Forward/Backward/Slide, Lens Distortion, Clip A/B Position, Scale,
  Rotation, Animation Curve, Dissolve Start/End, per-channel distortion,
  Radial/Zoom/Slide Blur. Closest real tool to Lens/Zoom/Spin transitions.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_warp-transition.html
- Dolly Fade: z-space dolly + fade, Direction In/Out, Animation, Dolly,
  Motion Blur/shutter, Edge Smoothing.
  https://help.maxon.net/rg/en-us/Content/html/dolly-fade.html
- Exposure Blur / Bokeh Transition: blur + exposure bump; defocus bokeh shape,
  Blur Amount/Angle, Highlight Boost, Bokeh Ratio. Closest to Blur/Flash/Glow
  Dissolve. https://www.maxon.net/en/product-detail/red-giant/transitions

## Name verification / corrections
Real current Universe transitions in this group: Clock Wipe, Glitch Transition,
Shape Wipe, Swish Pan, VHS Transition.
- mosaic-transition -> **Uni.Color Mosaic Transition** (locator name; older
  listings shorten to Color Mosaic). Implemented as color-mosaic overlay +
  pixel-block switch, per original controls above.
- stripe-wipe -> **Uni.Color Stripe** (real Universe tool; Blinds is the
  rotating-sections tool, Linear Wipe is a single feathered edge). Implemented
  with stripe/blinds/stagger styles, tiles, order, color stripes, flip shading.
- lens-transition -> no "Lens Transition" in Universe; closest are Warp
  (lens distortion + zoom + channel distortion) and Chromatic Aberration.
  Kept assigned searchable name Uni.Lens Transition, Warp-style controls.
- Also not current Universe tools (kept assigned names, noted honestly):
  Blur/Flash/Glow Dissolve (closest Exposure Blur, Bokeh Transition, Knoll
  Light Transition), Light Leaks Transition (closest HalfLight), Prism
  Transition (Prism Displacement is a distort effect), Ripple/Spin/Zoom
  Transition (closest Warp/Dolly Fade/Turbulence). Several of these names
  exist in other suites (e.g. BCC Blur Dissolve, Film Glow Dissolve, Lens
  Distortion Wipe), which is likely where Claude took them.

## Concept errors in Claude versions
- All: GX prefix unsearchable, 8-22 params, 3-7 presets (some empty-set risk),
  generic "Transition Completion" instead of Mix-style progress with easing,
  no background choice when B clip unconnected.
- Blur/Glow/Flash Dissolve: 15-20 passes of tiny blurs, weak highlight/bokeh
  treatment; rebuilt as 2-pass (half-res defocus/highlight pass + composite).
- Clock Wipe: wedges/border invented first, original Mirror/Mirror Type/
  Counter Clockwise/Start Angle missing or buried.
- Glitch: block params first; original Style/Compression/RGB Split/Small+Wide
  Glitches/Color Mode order restored.
- Color Mosaic: only pixel-cell switch, missing the defining color-map mosaic
  overlay (Highlights/Midtones/Shadows, Evolution, Scroll, Skew, Glow/Edge Mix).
- Shape Wipe: grid-of-shapes/cross invented; original inner/outer stroke,
  stroke blend/glow/noise, Reverse, Rotation Speed restored.
- Stripe: generic bars; rebuilt toward Color Stripe + Blinds (tiles, order,
  color bands, flip shading, dolly).
- VHS: generic roll/tracking; original Transition Type, Tape Noise Type,
  Wrinkle, Stroke, Skew, Monochrome, 4:3 Frame Style restored.
- Swish Pan: missing per-layer exposure; Spin/Zoom/Lens/Ripple/Prism: thin
  single-knob warps, rebuilt with envelope-driven A/B transforms, chroma,
  motion/radial blur taps, spectral/ripple displacement maths (own code).
