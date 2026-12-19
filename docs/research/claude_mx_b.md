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
