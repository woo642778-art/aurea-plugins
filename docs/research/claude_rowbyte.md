# Rowbyte rebuild — research notes (claude-src/Rowbyte_Plugins_Bundle)

Rebuild of Claude's 15 plugins in place. Generator:
`tools/batches/claude_rowbyte.py`. All implementations are from scratch;
no original code, presets or assets. Shadertoy was not copied (techniques
only: golden-angle gathers, segment SDFs, ordered/hash stipple gating).

## Sources
- Rowbyte Plexus product + Plexus 3 announcement: https://www.rowbyte.com/plexus ,
  https://www.rowbyte.com/blog/plexus-3-announcement ,
  Lines Render Object docs: https://docs.rowbyte.com/plexus/render_objects/lines_render_object/
- Rowbyte Aura product + full Effect Controls documentation:
  https://www.rowbyte.com/aura , https://docs.rowbyte.com/aura/
- Rowbyte TV Distortion Bundle (Bad TV, Data Glitch, TVPixel, Dot Pixels,
  Separate RGB): https://www.rowbyte.com/tv-distortion-bundle
- Rowbyte Stipple: https://www.rowbyte.com/stipple
- Rowbyte Fast Bokeh Pro (OpenFX page mirrors AE feature set; v2 blog):
  https://www.rowbyte.com/fast-bokeh-openfx ,
  https://www.rowbyte.com/blog/fast-bokeh-polygon-iris-anamorphic
- Buena Depth Cue docs (Rack Focus / Flipside / Camera Mapper / Falloff
  Lighting) + v2.5 manual: https://docs.rowbyte.com/buena-depth-cue/rackfocus/ ,
  https://docs.rowbyte.com/buena-depth-cue/flipside/ ,
  https://docs.rowbyte.com/buena-depth-cue/camera_mapper/ ,
  https://docs.rowbyte.com/buena-depth-cue/falloff_lighting/ ,
  https://aescripts.com/pub/media/author/author_media/rowbyte/BuenaDepthCue_v2.5_UserManual.pdf
- aescripts Rowbyte catalogue (product names/versions):
  https://aescripts.com/authors/rowbyte/products/

## Exact AE names (verified)
- "Plexus" in the AE menu (Effect > Rowbyte > Plexus); "Plexus 3" is the
  product/version name, not the effect name.
- "Aura" (Effects > Rowbyte > Aura).
- Buena Depth Cue six are unprefixed in AE: Atmosphere, Camera Mapper,
  Depth, Falloff Lighting, Rack Focus, Flipside (manual contents + docs).
  Suite originated with Digieffects, now sold by Rowbyte; category kept as
  "Rowbyte Buena Depth Cue".
- TV bundle: Bad TV, Data Glitch (product "Data Glitch 2"), TVPixel,
  Dot Pixels, Separate RGB.
- "Fast Bokeh Pro" (product Fast Bokeh Pro v2; slug stays fast-bokeh).
- "Stipple".

## Per-effect findings / gap analysis vs Claude's version

### Plexus (Claude: 40 params/11 presets)
Original: modular objects (Lights/Paths/OBJ/Layers) -> vertices, effectors
(Noise, Spherical Field, Transform, Color Map, Shade), render objects
(Points/Sprites, Lines, Facets, Triangulation, Beams). Lines controls:
Maximum/Minimum Distance, Max No. of Points to Search, Lines Color,
Get Color/Opacity From Vertices, Opacity/Thickness over Distance,
Lines Opacity, Line Thickness, Perspective Aware. Visibility near/far
fade, depth-of-field, depth-map culling. Claude's 2.5D grid was on-concept
but thin. Rebuild: jittered point grid in 3 depth planes with orbit
projection, segment-SDF lines to grid neighbours with max/min distance and
opacity/thickness over distance, triangle facets, points/sprites, noise +
spherical-field effectors, emitter from layer alpha/luma/emitter layer,
near/far visibility, DoF softening, glow pass. Limitation (in description):
no OBJ/path/light objects or true 3D scene; points come from a procedural
volume or the layer image.

### Aura (Claude: 43/12) — CONCEPT ERROR FIXED
Not a gradient glow, and not static 3D geometry (Claude built rings/knots/
helices). Aura is a Radio-Waves-like producer: waves are born at a point /
3D layers / motion path at Frequency per second, live Lifespan seconds,
grow Start Size -> End Size, with polygon (Sides, Star, Star Depth,
Even/Odd Curvature) or mask shape, Render Mode Line/Bands/Surface/Dots
(Num of Dots), Thickness Start/End, Color + Color Gradient Over Time /
Color Map + Gradient Position, Opacity, Velocity, Orientation, Spin,
Curviness, Fade In/Out, turbulent Noise (Start/End Amplitude, Complexity,
Variation, Evolution, Scale, Octaves), DoF, Near/Far Fade/Vanish,
Render/Subdivision Quality. Rebuild implements the wave-age field
analytically: pixel radius -> wave age -> discrete wave phase, so lines/
bands/surface/dots, gradient-over-age, spin, noise displacement and fades
all behave like the original. Producer is a point (no AE 3D layers);
color map layer supported.

### Bad TV (Claude: 27/8)
Original (after Memo Atken's algorithm): procedural analog distortion, no
displacement maps; Vertical Sync offset (jumpy roll), Horizontal Sync,
scan lines of varied thickness (DV tape), Manual Time Control. Rebuild:
thick/fine distortion bands, vertical roll + blanking bar, horizontal sync
tears, varied scanlines, manual time, plus ghosting from history, RGB
offset, colour bleed, static, interference, flicker, curvature. uses history.

### Data Glitch (Claude: 22/10)
Original: compression-glitch artifacts; 4 glitch types Scan / Block /
Offset / Rect, each with per-channel control and per-channel random seed,
YUV or RGB colour space, image compression control with optional image
map, alpha support for type/logos. Claude had generic blocks only.
Rebuild: the four named glitch types separately, per-channel amounts/seeds,
YUV chroma glitching, block compression (quantise + cell-average),
image-map modulation, history smear. uses history.

### TVPixel (Claude: 14/7)
Original: pixelates into R,G,B sub-pixels like a real TV/LCD, custom pixel
size. Rebuild: subpixel masks (aperture grille, shadow mask, slot mask,
LCD stripe, LED), pixel size X/Y, gap, mask strength, RGB/BGR order,
scanlines, bloom pass, curvature, phosphor persistence (history).

### Dot Pixels (Claude: 21/8)
Original: pixelates into circles and rings, LED/porous look, optional
shading simulating spherical and torus objects. Rebuild keeps
circle/ring first with sphere/torus shading + light angle, adds grid
angle/offset, size-from-brightness, averaged sampling, glow pass.

### Separate RGB (Claude: 27/8)
Original: move, rotate, scale, blur, blend, fade and distort (lens
distortion per channel) the RGB channels independently; chromatic
aberration; grows boundaries. Claude lacked per-channel blur/blend/fade/
distort. Rebuild adds all of them per channel.

### Stipple (Claude: 29/11)
Original: temporally coherent stippling driven by footage via a physics
simulation; dots interact with each other and the image map; dot size and
color can map to velocity; custom sprites; stretch dots into trails.
Rebuild approximates the physics: lattice dots gated by tone (ordered
threshold, blue-noise-like), relaxed down the tone gradient, velocity from
tone gradient + drift driving size/colour/stretch, sprite layer support.
No true inter-dot simulation (noted in description).

### Fast Bokeh Pro (Claude: 52/14, name was "Fast Bokeh")
Original: depth-map DoF; Blur Radius, Depth Map Layer, Invert Depth Map,
Focus Distance, Focus Point picker, Iris Shape Gaussian/Spherical/
Polygon/Polygon (HQ)/Custom Image, Iris Aspect Ratio (anamorphic),
Polygon Sides/Rotation/Curvature, Highlights Threshold/Brightness Gain/
Saturation Gain, Zone Control (v2), edge handling, linear colour.
Rebuild: variable-radius iris gather weighted by each tap's own CoC,
highlight boost pass, zones, custom shape layer, focus point.

### Buena Depth Cue six
Originals are composition-based: helper applies the effect to all 3D
layers and wires params to a master control; depth comes from layer Z.
AUREA shader approximation: depth from a depth-map layer (fallback:
luminance), layer luminance/alpha, ground plane or radial field, mapped
between Map Black/White distances. Noted in descriptions.
- Atmosphere: Color (default white), Start/End Depth, Input Gamma; haze
  immersion by distance. Rebuild adds density curve, height fog,
  turbulence/wind, light scattering pass, desaturation with distance.
- Camera Mapper: Projection Camera/Layer, Alpha Handling; project footage
  onto solids and move a camera. Approx: depth-relief parallax with
  truck/pedestal/dolly/orbit around a reference distance, hole fill.
- Depth: grayscale depth map from the comp ("alpha channel for focus"),
  precompose depth. Rebuild: near/far mapping, gamma, gradient/false
  colour output, quantise zones.
- Falloff Lighting: Distance Scale, Falloff Type Natural (1/r^2) /
  Distance (1/r) / Constant; AE lights dim with distance, material
  specular/shadows respected. Approx: two point lights + ambient, relief
  normals from depth gradient, diffuse/specular.
- Rack Focus: Focal Plane, Focal Plane Thickness, Near/Far In- and
  Out-of-Focus Planes, Blur Amount, Focal Bias, Circle of Confusion
  (Threshold, Diameter, Number of Aperture Blades, Aperture Blade Angle,
  Edge Softness), Simulate Anamorphic Lens, Anamorphic Breathing +
  Maximum Scale Amount, Input Gamma. Rebuild uses these names/order.
- Flipside: only Backside Layer, Flip Horizontal, Flip Vertical in the
  original; maps a layer onto the back of a 3D-rotated layer with no gap.
  Rebuild keeps those first, adds the flip animation itself (angle, axis,
  perspective, shading, edge) since AUREA has no AE 3D layer rotation.

## Audit fixes applied to all 15
50-65 functional params (original controls first, finishing last, neutral
defaults), 14 presets with non-empty sets (Default lists every
scalar/colour/point default), exact AE names, category <= 32 chars,
descriptions <= 512 chars with independent/not-affiliated line,
version 2.0.0, ids kept as community.rbfx.<slug>.

## V3 pass (2026-12-19)
Generator: `tools/batches/claude_rowbyte_v3.py` (idempotent; pre-wraps the
final pass as `rb_inner`, missing-original controls wired in `rb_extra`
passed as `extra_glsl` to `v3_ext_common.transform`, +65 visible_if
extension params, version 3.0.0, presets stay 14, promo defaults
unchanged — all added defaults neutral). Totals 125-155 params, Plexus
174 (modular original). AEP mapping: `docs/aep/rowbyte.json`.

Re-researched 2026-12-19: Aura full Effect Controls page
(docs.rowbyte.com/aura — Producer Type, Get Color/Opacity From Layers,
End of Motion Path, Radiowave Type/Path/All Paths, Scale, Velocity Over
Time, Orientation/Spin XYZ, Spin Factor/Thickness Over Time, Curviness
Start/End, Apply Noise Along/Scale/Offset/Axis, DoF mode, Near/Far
Vanish, Subdivision/Render Quality: 26 added); Plexus object docs
(Geometry Primitives/OBJ/Paths/Layers/Slicer, Noise/Spherical Field/
Container/Transform/Color Map/Shade/Sound effectors, Points/Lines/
Facets/Triangulation/Beams render objects, Visibility: 43 added);
Fast Bokeh (Intensity Boost, Remove Edge Leak, Detect Edge Threshold,
Use Focus Point Each Frame, Iris/Zone Preview, Linear Color, Zone
Count/Softness, HQ: 12 added); Stipple (Dot Count, Attraction/
Repulsion/Damping, Randomize Sprites, Use External Layer for Colors,
Simulation Quality: 12 added); TV bundle (per-type Data Glitch seeds +
audio-reactive, Bad TV distortion/scanline-distortion/roll direction,
Separate RGB per-channel blend/anchors/grow boundaries, Dot Pixels
aspect/offset/rotation, TVPixel aspect/mask offset/subpixel shape).
Buena Depth Cue originals were already complete (Atmosphere 4, Camera
Mapper 2-3, Depth no visible controls, Falloff Lighting 3, Flipside 3,
Rack Focus 17); their added params are depth-family extensions, not
claimed originals. Limitations unchanged: no AE 3D layers/OBJ/paths/
lights/audio in AUREA shader kind — those controls are functional
screen-space approximations (field transform, slab/container culling,
pulse-driven sound amount, etc.).

AE matchNames: only Plexus = "Plexus" verified. Others use the display
name as candidate with matchNameVerified=false; param matchNames are
sequential "<effect>-NNNN" placeholders in original order, unverified,
pending a sample AEP. Depth maps zero params (no visible originals).
Validated: pack_plugin --check 15/15, GLSL check 26/26 passes.
