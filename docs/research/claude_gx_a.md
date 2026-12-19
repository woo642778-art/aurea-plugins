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

## V3 pass (2026-12-19, group A)
Researched full original control trees (Maxon help: Particular parameter
overview/particle/sprite, Form summary/layer-maps/fractal-field/base-form,
Mir interface/geometry, Tao interface/segment, Shine pre-process/source/
shimmer/colorize/blend, Starglow main/pre-process, Lux interface, Horizon
interface, 3D Stroke overview) and added missing original controls before
FINISH/ext, wired into core shader variables: Particular 140->240,
Form 137->214, Mir 137->192, Tao 138->194, 3D Stroke 130->158,
Shine 128->154, Starglow 134->158, Lux 127->155, Horizon 127->157,
Knoll 128->158, Optical 127->155, Chromatic 132->156.
MatchNames (docs/aep/redgiant_a.json): only verified values recorded -
"tc Particular", "tc Shine" (ProVideo Coalition match-name list examples),
"tc 3DStrokePath" + Motion Blur param "tc 3DStrokePath-0041" (Adobe forum
scripting thread). All other effect/param matchNames null (unverified,
never invented); Particular property label tree cross-checked against the
Adobe forum property dump. Needs a sample AEP / AE scripting dump to fill.
Audit: Starglow streak taps 168->56 samples, Optical blur capped 20 taps
x3 channels; defaults kept promo-neutral; premultiplied intermediates
unchanged. Limits: analytic mappings (e.g. grid emitter counts quantise
positions, audio-react uses synthetic spectrum without a layer, repeater
ghosts are shading modulation not true instancing, Lux/Horizon camera and
lights remain control-placed).
