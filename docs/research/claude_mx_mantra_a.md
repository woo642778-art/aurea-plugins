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
