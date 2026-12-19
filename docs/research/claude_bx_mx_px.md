# BAO Plugins (claude-src/bx_all) — research notes

Vendor verified: **BAO Plugins** (aescripts author page; studio site
bobine-b.com). Not "Baku89" (that is a different author). Effects appear in
AE under their product names with the `BAO ` prefix. BAO Perspective
Changer is authored by reduxFX but sold/named as a BAO product.
Sources (accessed 2026-12-19): aescripts.com author/product pages for BAO
Boa/Bones/Joint/Layer Sculptor/Mask Avenger 2/Mask Brush/Mask 3D Warper/
Distortion Selector 2/Dynamic Comp 2/Perspective Changer; toolfarm.com
product pages; BAO Bones user guide (aescripts author media, control list
Part 3); Boa user guide summary (Scribd); baoplugins.blogspot.com (2013
posts for Dynamic Comp / Mask Brush). No code, presets or assets copied;
all maths below is our own.

## Per-plugin original concept + concept errors in the BX versions

- **BAO Boa** — spline deformer: warps a layer along a mask path.
  Controls (user guide): Source (+rotation 0/90/180/270), Mask,
  Stretch with verts match, Reference mask, Start/End point, Relative to
  source width, Stretch along path, Twist/Scale at start & end (source and
  maskpath coords), Reveal at start/end, per-vertex Z and Scale (linear or
  cosine interpolation), Extrusion, undistort part of texture, mesh
  definition/sub-sampling, 3D geometry controls. BX error: 144 params of
  filler, generic bend; rebuilt as true nearest-point-on-Bezier inverse
  warp with start/end/reveal/twist/scale/per-vertex Z+scale/undistort.
- **BAO Bones** — IK rig: 3 selection points (hip/knee/ankle style),
  Radius (mesh), Mesh Definition, Mask 1/2 skinning, Show, Select/Distort
  1/2/3, Scale Point 1/2/3, Auto-Scale, IK Scale, IK Mode (auto/manual),
  Clamp Max Size, Flip, IK Proportion L/R + U/D, Invert Order, Keep
  Original Bend, Bending Min/Max, Un-bend At Start, Start Angle, child
  bones, Overlaps Manager (Z at mesh start/end), Alpha Blending.
  BX error: 445 params (16 fake bones). Rebuilt: one 2-bone IK chain +
  optional child bone, segment-transform skinning blended by mesh radius.
- **BAO Distortion Selector 2** — a *script* that limits where distortion
  effects (Puppet, Liquify…) apply: define zone with masks and/or luma
  matte, feather-tool smoothness, multiple selectors, time control,
  adjustment-layer support. BX error: shader3d with 276 params pretending
  to be a 3D effect. Rebuilt as shader: built-in distortions (turbulent,
  liquify push, twirl, bulge, wave) gated by an analytic mask zone and/or
  luma matte with feather/smoothness/invert. Limitation: cannot gate other
  AUREA effects; distortion is built in.
- **BAO Dynamic Comp 2** — script sharing compositions between projects:
  select comp, "Export Composition" writes a reference .aep; other
  projects link to it and Update either way (reference→local or
  local→reference). Options: collect files, link nested pre-comps, use
  incremented versions; batch export; progress. BX error: master/instance
  layer-group tool inside one comp (different concept). Rebuilt panel
  around export/link/update-both-ways with those options; AUREA has no
  .aep, so the reference package is JSON (clipboard/file/storage library
  with versions) — noted limitation.
- **BAO Joint** — rigs one layer to 2 parents; layer distorts between
  them (IK limbs), Squash & Stretch, Bezier tension + midpoint.
  BX: shader3d, 36 params. Converted to shader (2D dual-parent blend).
- **BAO Layer Sculptor** — draw masks where you need them, animate the
  masks, layer warps to follow; multiple masks, reference masks,
  in-betweener (intermediate masks), time selection for morphs.
  BX error: 425 params. Rebuilt: 3 sculptor cages (reference shape →
  target transform) with falloff, in-between morph amount, time window.
- **BAO Mask 3D Warper** — modular: generate 3D shapes from masks,
  M3DW Distorter animates geometry, M3DW Renderer renders with
  intersections/lights/cameras; extrude (incl. light-path), explode,
  open masks, UV map, terrain + bump map, 2D warping mode.
  Rebuilt as heightfield extrusion of the layer alpha with bevel/inflate,
  terrain/bump, bend/twist/taper/wave distorters, orbit camera, lighting,
  explode. Limitation: no true multi-shape intersection renderer.
- **BAO Mask Avenger 2** — control mask vertices/tangents individually
  (keyframes, expressions, 3D), mask preview, Shape Avenger, Mask Reader.
  In a shader this becomes: an editable 8-vertex mask path (points +
  tangent tension) applied to the layer (add/subtract/intersect/stroke),
  per-vertex wiggle, 3D tilt, preview overlay. Limitation: cannot drive
  AUREA's own mask vertices.
- **BAO Mask Brush** — align custom brushes along a mask path, 2D/3D,
  per-brush motion blur, Squash & Stretch, Reveal start/end sliders.
  Rebuilt: stamps along a Bezier path, shape/color/jitter/squash/reveal/
  motion-blur samples. Brush artwork is procedural (or source-sampled
  colour); no custom brush layer texture beyond colour sampling.
- **BAO Mask Brush Fill** — fill a closed mask path with brushes →
  dynamic patterns. Rebuilt: scattered stamps clipped to a closed path
  shape with pattern controls.
- **BAO Perspective Changer** (reduxFX) — "corner pin on steroids":
  change image perspective without degrading it; selection points →
  transformation points. Rebuilt: exact homography corner-pin +
  camera tilt/pan/roll/FOV model, supersampling quality, crop/edge modes.

## Techniques (own maths)
Nearest-point-on-cubic-Bezier inverse warp (coarse sample + golden refine);
segment rigid-transform skinning with Gaussian weights; two-bone IK law of
cosines; homography from 4 point pairs (closed-form adjugate solve);
polygon SDF + winding sign; heightfield parallax + extrude-wall marching;
stamp SDFs placed by arc-length parameter; voronoi/grid scatter clipped by
shape SDF. Generic finishing (grade/glow/grain/vignette) last, neutral.
# Mettle Mantra rebuild A — research notes (2026-12-19)

Scope: chrome-spheres, circular-waves, escher-droste, globe-preview, graphix,
hyperbolix, magnifying-glass, meridian-waves, mirrors, mobius-raw
(claude-src/mx_all). Own maths/presets only; no original code, presets or assets.

## Naming / suite facts (verified)

- Mantra VR (2017) is a set of 16 stylization effects for 360/VR (later also
  flat) footage in After Effects/Premiere Pro, plus a Globe Preview panel and a
  Node Panel. Effect list includes Chrome Spheres, Circular Waves, Escher
  Droste, Mirrors, Graphix, Hyperbolix, Magnifying Glass, Meridian Waves,
  Mobius Raw. Source: Mettle press release
  https://www.mettle.com/press-release-mantra-vr-360vr-stylization-and-fx-now-available/
- In AE they live under Effects > Mettle > Mantra VR > <Effect> (some tutorial
  pages write "Mantra VR <Effect>"). Mantra V2 dropped "VR" from the name
  ("Mantra Graphix", "Mantra Spherify", "Mantra ObjX"), so the searchable AE
  name used here is **"Mantra <Effect>"**, category "Mettle Mantra".
  Sources: https://aescripts.com/mantra/ ,
  https://www.mettle.com/mantra-vr-after-effects-premiere-pro-tutorials/
- Common documented controls: Frame Layout (Monoscopic / Stereoscopic
  Over-Under / Side by Side / Rectilinear (Flat), flat added in v1.20),
  Interpolate 0–100% (blend effect <-> original), Point of Interest,
  Tilt (X) / Pan (Y) / Roll (Z) source rotation on some effects, and a
  Distribution section at the bottom of the settings: Distribution Type
  (Fibonacci, Circle, Tetrahedron, Cube, Octahedron, Dodecahedron,
  Icosahedron, Grid), Number of Instances (Fibonacci/Circle), Latitude
  (-100..100, 100 = all instances at Point of Interest, -100 = antipode,
  default 0), Instance/Incremental Scale X/Y/Z, Random Seed.
  Source: Mantra V2 manual update
  https://www.mettle.com/demo/Mettle%20Mantra V2 Manual Update.pdf and
  https://www.mettle.com/mantra-vr-free-update-v1-20-overview/
- Audio-reactive linking exists in the original (via the Node Panel); AUREA
  shader params have no audio input here, so animation is time/phase based.
  Limitation noted per plugin where relevant.

## Per-effect findings and concept errors in the old "MX" versions

### Chrome Spheres
Original: "Simulates one or more curved mirrors of arbitrary size and
distribution" reflecting the enclosing 360 sphere; distribution instances
(e.g. 1 vs 3 spheres). Promo: several polished chrome balls floating in the
panorama, each showing a fisheye reflection of the whole scene.
Old version concept was broadly right but params sparse (26), invented
layouts (ring/cloud/helix/wall) instead of the documented Distribution system,
no Interpolate/Frame Layout naming, glass/bubble materials presented as core.
Fix: true ray/sphere intersection from the panorama centre, reflected-ray
panorama sampling, documented Distribution + Latitude, Interpolate, Frame
Layout; material variants kept only as extensions after the chrome controls.
Source: tutorials index (above); V2 manual distribution example uses Chrome
Spheres instances.

### Circular Waves
Original: "Simulates capillary waves e.g. water ripples. Allows to control
wave length, wave amplitude, frequency, decay, etc." Tutorial: Wavelength and
Amplitude control density/number of waves, Displacement creates the distortion,
adding instances creates a glass-like effect, circular distribution shown.
Old version: only 2 hand-placed sources, no Displacement/Frequency naming, no
distribution. Fix: wave sources placed by the Distribution system, height
field h(theta,t) per source with wavelength/amplitude/frequency/decay,
displacement along the surface tangent from the wave slope, slope shading.
Sources: https://www.mettle.com/mantra-vr-circular-waves-tutorial/

### Escher Droste
Original: "Implements Escher & Droste effects, separately or combined. Droste
allows infinite recursive repetitions of the original frame. Escher twists
repetitions recursively into the spiral." Controls documented: Interpolate
(strength vs original), Zoom Factor (field of view of the spiral), Twirl
checkbox (off = series of circles), Feather Mode (Cross Dissolve /
Interpolation, added v1.22).
Old version: generic ring recursion in flat polar space, no Twirl/Feather Mode
naming, not spherical. Fix: stereographic plane about the Point of Interest,
log-polar recursion with zoom factor per level, twirl twist per level,
feather seam blending in both documented modes.
Sources: https://www.mettle.com/mantra-vr-esher-droste-tutorial/ ,
aescripts version history (Feather Mode).

### Globe Preview
Original is **not an effect**: it is a panel that displays the 360 comp wrapped
around a sphere — outside and interior of the sphere, HMD POV, mono/stereo,
rotating sphere, cubemap navigation, wireframe overlay, zoom to first-person.
Old version concept error: a flat-frame projection converter (rectilinear/
fisheye/little planet/mirror ball), i.e. a different tool. Fix: shader
adaptation of the panel — a globe (outside view) / interior HMD view /
first-person view with wireframe overlay, horizon/seam markers, rotation and
zoom; projection extras kept as secondary view modes. Limitation: a shader
cannot be an interactive panel; view is parameter-driven.
Sources: press release; https://www.mettle.com/getting-started-with-mantra-vr/
("see your effects on a rotating sphere… cubemap navigation tool and wireframe
overlay… zoomed into to get a first-person view"); aescripts ("preview the
360° sphere and HMD POV", "outside and interior of a sphere").

### Graphix
Original concept error in old version (procedural line graphics). Real
Graphix: "place and distribute flat 2D graphics or text across the sphere" —
select a Projected Layer (logo/text/subtitles), rotate on X/Y/Z, distribute
instances (e.g. Circle, 4 instances for subtitles), blending modes (v1.22),
Environment Light + Material/reflectivity for compositing (v1.20); V2 extrudes
2D graphics/text into 3D geometry with USDZ/glTF export.
Fix: projected-layer decal planes distributed on the sphere (layerImage param,
source-centre fallback when unconnected), X/Y/Z rotation, distribution,
blend modes, environment light/reflectivity/material, extrusion depth/bevel
shading as the shader approximation of V2 extrusion. Limitation: no true 3D
geometry export in a shader.
Sources: https://www.mettle.com/mantra-vr-graphix-tutorial/ ,
https://www.mettle.com/how-to-add-subtitles-to-a-360-video-in-premiere-pro-cc-2018-and-mantra-vr/ ,
https://www.mettle.com/new-environment-light-for-mantra-vr-graphix-effect-overview/

### Hyperbolix
Original: "Implements hyperbolic tiling algorithm for 360… kaleidoscope like
warps." Tutorial controls: Hyperbolic Tile presets (Kaleidoscope x5/x7, Warp
x3 rotation of the tile), Tilt (X)/Pan (Y)/Roll (Z) rotate the footage but not
the hyperbolic shapes, Interpolate 0–100%; blending options added v1.20,
proper alpha handling v1.23.
Old version: {p,q} disk was close, but no Kaleidoscope/Warp naming, no
Interpolate/blending, source rotation conflated with shape rotation.
Fix: Poincaré-disk {p,q} mirror folding about the Point of Interest with
Kaleidoscope/Warp tile modes, shape rotation separate from Tilt/Pan/Roll
footage rotation, Interpolate, blend modes, alpha-aware outside-disk modes.
Source: https://www.mettle.com/mantra-vr-hyperbolix-tutorial/

### Magnifying Glass
Original: "Simulates one or more magnifying glasses of arbitrary size and
distribution. Magnifying power can be adjusted." Tutorial: Field Of View,
Draw Background toggle (off = searchlight), Recursion zooms the magnifying
level, multiple instances on one point focus to a pixel; used to focus viewer
attention. Shares many parameters with Mirrors.
Old version: 3 hand-placed lenses with invented profiles, no Draw Background /
Recursion / distribution. Fix: distribution-placed lenses, angular size
(field of view), magnifying power mapping angle-from-centre, recursion
iterations, Draw Background, rim/shine/chroma as extensions.
Source: https://www.mettle.com/mantra-vr-magnifying-glass-tutorial/

### Meridian Waves
Original: "Simulates sinusoidal waves across the lines of longitude
(meridians) on the sphere. Allows to control wave length, wave amplitude,
frequency, decay, etc." Promo uses: liquid-chrome / distortion looks.
Old version: roughly right idea but 18 params, no wavelength/frequency/decay
naming, no axis/Point of Interest orientation controls. Fix: meridian-axis
frame about the Point of Interest, sinusoidal longitude/latitude displacement
with wavelength/amplitude/frequency/decay, harmonics and waveform extensions.
Source: tutorials index; https://vimeo.com/236632037 (tutorial description).

### Mirrors
Original concept error in old version (axial kaleidoscope wedges / polyhedral
reflection groups). Real Mirrors: "Simulates one or more flat mirrors of
arbitrary size and distribution. It reflects the opposite side of the
enclosing sphere." Tutorial: mirrors moved on X/Y/Z, Auto-orient reflects from
the camera perspective (off = reflect other areas), distribution options,
perfect 180° mirror reflecting one half seamlessly; shares parameters with
Magnifying Glass.
Fix: flat mirror discs/rectangles inside the panorama, ray/plane reflection
sampling the opposite side, Auto-orient toggle, X/Y/Z offset + manual tilt,
distribution, frame/rim extensions.
Source: https://www.mettle.com/how-to-add-reflections-in-your-360-footagemantra-vr-mirrors-tutorial/

### Mobius Raw
Original: complex 2x2 matrix A, B, C, D, each a real+imaginary pair (8 values);
can reproduce Mobius Rotate/Transform results and things they cannot (very
small little planets). Old version was conceptually right but sparse, no
Interpolate/Frame Layout, invented amount-only animation. Fix: A/B/C/D re/im
first in that order, stereographic sphere about the Point of Interest,
determinant normalisation, Interpolate, phase/scale animation extensions.
Source: https://www.mettle.com/mantra-vr-mobius-raw-tutorial/

## Shader techniques used (own implementation)

- Equirectangular <-> unit-sphere direction mapping, stereo eye sub-rects,
  rectilinear flat rays; longitude wrap + pole clamp on sampling.
  Background: https://www.ikyle.me/blog/2026/render-360-equirectangular
- Stereographic projection sphere<->plane and Möbius transforms
  w=(az+b)/(cz+d) as the natural spherical warp; spherical Droste via
  log-polar recursion. Background: Schleimer & Segerman, "Squares that Look
  Round" https://ar5iv.labs.arxiv.org/html/1605.01396
- Poincaré disk {p,q} tiling by folding into a fundamental triangle with
  mirror reflections + circle inversion; hyperbolic translation as a disk
  Möbius map; metric-scaled edge antialiasing near the rim.
  Background: https://www.akshaypachouri.com/shaders/heptagon-disc-tiling/
  (technique only, no code copied).
- Ray/sphere and ray/plane intersection from the panorama centre for Chrome
  Spheres / Mirrors / Graphix decals; reflected/refracted ray direction
  sampled back into the panorama. Blurred intermediate pass (scale 0.25) for
  roughness/environment/bloom; quality = AA taps + blur taps (<=64/pass).
# Mettle rebuild B — research notes (2026-12-19)

Scope: flux, freeform-pro, mobius-transform, mobius-twirl, primitivz,
repeater, shapeshifter, spherify, stretcher, turbulence
(claude-src/mx_all). Own maths/presets only; no original code, presets or
assets. State on entry: none rebuilt yet (all "MX ...", v1.0.0; flux 114,
freeform-pro 148, shapeshifter 89 params; Mantra ones 15-29 params, 6-9
presets).

## Naming / suite facts (verified)

- Standalone Mettle tools keep plain names in AE: **Flux** (sold as
  "Mettle Flux", 3D volumetric fractal flames), **FreeForm Pro** (3D mesh
  warp), **ShapeShifter AE** (organic 3D text/logo; searchable name used:
  "ShapeShifter AE"). Sources: https://aescripts.com/authors/mettle/ ,
  https://www.mettle.com/product/shapeshifter-ae/ ,
  https://www.toolfarm.com/buy/mettle_freeform_pro/
- Mantra effects: Mantra V2 dropped "VR", searchable name **"Mantra
  <Effect>"**, category "Mettle Mantra" (see claude_mx_mantra_a.md).
  Common controls: Frame Layout (360 Mono / Stereo Over-Under / Side by
  Side / Rectilinear Flat), Interpolate 0-100%, Point of Interest,
  Tilt (X)/Pan (Y)/Roll (Z), Distribution at the bottom (Fibonacci,
  Circle, Tetrahedron, Cube, Octahedron, Dodecahedron, Icosahedron, Grid;
  Number of Instances; Latitude -100..100; Instance/Incremental Scale;
  Random Seed). Sources: https://aescripts.com/mantra/ ,
  https://www.mettle.com/demo/Mettle%20Mantra V2 Manual Update.pdf
- Categories used: "Mettle" (Flux/FreeForm Pro/ShapeShifter AE, <=32),
  "Mettle Mantra" (the seven Mantra effects). Ids
  community.mettle.<slug> / community.mettle-mantra.<slug>.
- shader3d kind is valid (pack_plugin.py accepts; layer params only there),
  so flux/freeform-pro/shapeshifter keep kind shader3d with a linked
  null/light layer param, validated with check3d.mjs (check.mjs lacks the
  3D layer API stub). Others are plain shader, validated with check.mjs.

## Per-effect findings and concept errors in the old "MX" versions

### Flux
Original: GPU 3D volumetric fractal flames for traditional + 360 mono/
stereo; Force Field controls (incl. OBJ shapes, rotation X/Y/Z), up to
five Mutations per volume + Randomize (variations incl. Hourglass,
Butterfly, Jet, Bow Tie, Rune; Final Mutation), Iterations, Evolution,
Lighting, Symmetry, Recursive Zoom/Loop, Render Modes Normal / Depth
(Depth Threshold default 25, Soften 10, Near 0.3 m, Far) / Anaglyph /
Equiluma (Luma Value 0-100 default 40) / Cross Section (Distance default
50), Clipping Planes (Near 0-200 default 0) and Clipping Volume, native
AE 3D camera, preset panel (own presets here, not theirs).
Sources: https://aaeplugins.com/plugins/mettle-flux/ ,
https://www.mettle.com/demo/Mettle FLUX Manual Update V1-10.pdf
Old: 114 params (shear matrix, trap XYZ, ff XYZ/rot...) — filler-heavy,
core buried. Fix: 54 params, documented sections first (Render Mode,
Mutations, Force Field, Evolution, Recursive Zoom, Clipping), raymarched
iterated-folding density volume with absorption/emission, palette colour,
360 formats, depth/anaglyph/equiluma/cross-section modes. Limitation: no
OBJ import (force-field shapes are analytic + layer image), no audio.

### FreeForm Pro
Original: 3D mesh warp of a layer, up to 400 control points with bezier
tangents, Mesh Controls Position/Rotation/Anchor X/Y/Z, Displacement
Mapping from grayscale maps (terrain, water, flags) + Displacement Map
Noise/Channels, The Generator (replicate/clone, grid distribution,
mirroring), 3D Shape Morphs, primitives/arrays, Surface controls Diffuse/
Specular/Roughness, Fresnel, reflection mapping, backside image, render
levels Full/Shade/Wireframe, Mesh Subdivision + anti-aliasing, fog/mist.
Sources: https://www.toolfarm.com/buy/mettle_freeform_pro/ ,
https://www.mettle.com/advanced-3d-for-ae-freeform-pro-version-1-5/
Old: 148 params, 50 of them a 5x5 mesh-point grid (m00..z44) — unusable
filler in a shader. Fix: 54 params; displaced-surface parallax raymarch
(height from displacement layer / procedural noise / primitive / bend),
normal lighting, generator grid + mirror, subdivision quantisation,
wireframe/shade/depth render modes. Limitation: no draggable 400-point
mesh; mesh warp is parametric (bend/twist/bulge/wave + displacement).

### ShapeShifter AE
Original: organic 3D text/logo from shape layers/masks: extrude + bevel,
Bend/Bulge/Twist deformations, displacement mapping (linear + spherical,
bias, smooth normals, pre-blur, alpha options), Generator + grid
distribution + mirroring, Fresnel, reflection mapping spherical/cubic,
environment fog/mist + SkyDome, Xray render mode, render options Normals/
UV/Shadows/Xray/Points, subdivisions, field of view, screen-space
refraction. Source: https://www.mettle.com/product/shapeshifter-ae/
Old: 89 params, 32 passes (per-step SDF passes), morph-to-layer presented
as the core (it is not; extrusion of the layer alpha is). Fix: 54 params,
3 passes; alpha-distance bevel + depth-marched extruded sides, face/bevel/
side materials, bend/bulge/twist, displacement noise, generator grid,
render modes. Limitation: morph target layer kept as extension; no true
geometry/shadows.

### Mantra Mobius Transform
Original: Mobius (conformal) transform of the sphere — "Virtual Dolly"
and "Virtual Jib" for stationary 360 footage, wormholes and little
planets. Source: https://aescripts.com/mantra/
Old: axis lon/lat + zoom/dolly/spin/drift + invented view/src yaw-pitch-
roll sets, no Frame Layout/Interpolate/POI naming. Fix: true Mobius map
in stereographic plane about the Point of Interest (dolly toward POI is
exactly a Mobius map), modes Dolly/Jib/Wormhole/Little Planet, zoom,
spin, drift animation.

### Mantra Mobius Twirl
Original: twirl about a Mobius axis (two fixed points on the sphere),
loxodromic spiral flow. Old: 17 params, aLon/aLat/bLon/bLat raw angles.
Fix: axis from Point of Interest + second-point offset, rotation angle
profile vs angle-from-axis (width/falloff/profile), pinch (loxodromic
scale), speed, documented Mantra head/tail controls.

### Mantra Primitivz
Original: distributed 3D primitives (spheres/boxes/etc.) composited into
the panorama, reflecting/refracting it. Old: hand-rolled orbit/bob layout
instead of Distribution, 28 params. Fix: Distribution instances, analytic
primitive shading (sphere/box/torus/cone/capsule/cylinder) with panorama
reflection/refraction, fresnel, roughness blur, spin/orbit animation.

### Mantra Repeater
Original: conformal repetition of the panorama (kaleidoscopic copies
about an axis), used for tunnel/pattern looks. Old: 20 params, vague
copies/mirror/conformal flags. Fix: log-polar conformal tiling about the
Point of Interest axis — angular copies + radial (log-scale) repeats,
mirror folding, per-copy rotation/scale steps, seam feather, flow
animation.

### Mantra Spherify
Original: "Transform your layer into a Sphere"; V2 converts 360 stills/
footage into 3D spheres (portals) for AR, different image front/back,
full RGBA, USDZ/glTF export. Sources: https://aescripts.com/mantra/
Old: invented layouts/count/spacing, no front/back image, no distribution.
Fix: sphere(s) via Distribution, front = panorama wrapped on sphere,
back image layer (fallback: mirrored panorama), rim/shading/reflection,
background modes. Limitation: no USDZ/glTF export in a shader.

### Mantra Stretcher
Original: stretches the sphere along an axis (pole-to-pole smear);
v1.10 added independent north/south pole blurring. Source: aescripts
version history. Old: 15 params, power/squeeze/shift only. Fix: latitude
power-curve remap about POI axis, squeeze, shift, independent N/S pole
blur, equator pinch, twist, documented head/tail.

### Mantra Turbulence
Original: turbulent displacement of the panorama; blending modes added
v1.20. Old: 18 params. Fix: tangent-space curl/fbm displacement on the
sphere (seamless in direction space), type/amount/size/complexity/
evolution/flow/anisotropy/vortex, blend modes, documented head/tail.
Technique note: displacing the sample direction along sphere tangents
with 3D-ish noise from direction components avoids equirect seam/pole
pinching (own implementation).
# Plugin Everything (px_all) — research notes (2026-12-19)

Independent counterparts; no original code/presets/assets used. Sources are
vendor/store pages and tutorials found by web search; technique notes are
general shader knowledge (multi-scale bloom, geodesic propagation, alpha
raymarching, jump-flood bounds), implemented with own maths.

## Names (AE search names, PX prefix dropped)
AutoFill, Cartoon Moblur, Quick Chromatic Aberration 3, Deep Glow,
Deep Glow 2, Discotext, Displacer Pro, Extrude, Shadow Studio 3,
TextBox 2, TextDelay. (Current vendor listings use the versioned names for
QCA 3 / Shadow Studio 3 / TextBox 2 / Deep Glow 2; AutoFill v2 is listed as
"AutoFill 2" as a product but commonly cited/applied as AutoFill.)
Category "Plugin Everything <group>" kept <= 32 chars.

## Sources
- Vendor: plugineverything.com (products, deep-glow, autofill-legacy,
  cartoon-moblur, discotext, textbox, extrude pages), aescripts author page.
- ToolFarm/aescripts listings: AutoFill (Style Builder, Bridges, speed maps,
  age modes), Deep Glow/2 (tonemapping, RGB radius multipliers, lens dirt,
  multicolor tint, image/iris glow, luminance threshold mode), Discotext
  (start/end/offset, caps, dash/gap, stagger, clone, motion blur),
  Shadow Studio 3 (light types, radius/softness, inverse/inner, gradient
  editor, texture, quality, compositing, GI/AO/SSS/glossy, extrusion/bevel),
  Extrude (Directional/Vanishing/3D Camera, inner, front/back depth, pivot,
  gradient colour wheel), TextDelay (char/word/line, 5 order modifiers,
  range selector, position/anchor/scale/opacity/hue/blur).
- Deep Glow v1.1 manual summary (Scribd): Threshold % (100% = 1.0, can exceed
  for HDR), Threshold Smooth, Blend Mode Screen/Add, Smooth Blending, Gamma
  correction, Aspect Ratio (1 equal, 2 horizontal only, 0 vertical only),
  Spread (33% default = physically correct), Chromatic Aberration, Tint.
- aaeplugins/pluginlane summaries: QCA 3 (per-channel translate/rotate/scale/
  blur, 360 hue, lens distortion, skew, anchor, transparency controls),
  Displacer Pro (translate/rotate/scale modes, channel sources, classic vs
  modern centred logic, map gamma/softness/easing, clamp overflow,
  iterations, chromatic dispersion), Cartoon Moblur (shutter angle/phase,
  solid/gradient colour, opacity start/end + easing, samples, alternate
  motion source), TextBox 2 (auto/square/circle/polygon, per-edge expansion
  incl. negative, individual corner rounding, linear/radial gradients,
  border dashes/caps, trim paths, lock ascenders/descenders, matting).

## Concept errors / weaknesses in the Claude versions
- All: invented "PX" names, sparse params/presets on several (QCA 23,
  Displacer 23, Deep Glow 24), presets below bar; finishing clutter mixed in.
- Deep Glow / 2: 20 passes (9 octave levels at mostly 0.5/0.25 scale) —
  wasteful; replaced with extract + 4 anisotropic octave levels (H/V) +
  composite = 10 passes, exponential octave weighting (Spread) giving the
  inverse-square core+skirt. Threshold was 0..1 instead of documented %
  (HDR >100%); Aspect semantics now documented 0..2.
- Cartoon Moblur: invented speed-lines/stretch sections; original is a
  shutter/echo trail from transform animation with solid/gradient colour and
  opacity start/end. Rebuilt around shutter angle/phase, samples, colour
  ramp, velocity/rotation/scale deltas (AUREA has no layer-history access,
  so motion is parameterised, plus a procedural orbit motion source).
- AutoFill: concept was right (geodesic flood) but 26 passes; rebuilt as
  seed + 8 multi-radius propagation iterations at 0.25 scale with speed-map,
  bridges (domain dilation), age/contour/front styling, second style layer.
- Discotext: 31-pass skeleton; rebuilt as contour-band trim with a path-order
  parameter (reading/radial/random order), stagger, dash/caps, clones.
  Limitation: no glyph-path access, so trim order is an approximation.
- Extrude: was shader3d; converted to shader (alpha raymarch extrusion:
  Directional/Vanishing/3D-perspective modes, inner, front/back, bevel,
  gradient-by-angle shading). No AE camera/scene depth in AUREA shader kind.
- Shadow Studio: rebuilt around alpha raymarch occlusion from directional/
  point light (long soft shadows), inner/inverse, gradient, texture, GI/AO/
  SSS/glossy approximations, bevel light.
- TextBox 2 / TextDelay: bounds/unit segmentation via jump-flood min/max
  reduction passes (own implementation); TextDelay order modifiers and
  range selector matched; per-unit transform sampled inversely.
- Displacer Pro: procedural map fallback so default is visible without a
  connected map layer; classic/modern centred modes kept.
- QCA: per-channel transform/blur + hue aberration added (v3 features).

## Limitations (honest approximations)
No live text/glyph paths, layer transform history, AE cameras, or true
raytracing in AUREA shaders: Discotext trim order, TextDelay unit splitting,
Cartoon Moblur motion source, Extrude 3D mode and Shadow Studio GI are
shader approximations, noted in descriptions where relevant.
