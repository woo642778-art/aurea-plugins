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
# Satori rebuild research (claude-src/Satori_Plugins_Bundle)

Vendor: Satori / SatoriFX (aescripts.com/authors/satori). All 9 effect names
are plain, no prefix: Block Swap, Curve Tracer, Geometric Filter, Pixel
Melt, Pixel Stretch, Pixelocybe, Recursive Mosaic, Split Blur, Time Bend.
Claude's names were already exact. Shared Satori UI idiom: Channels
(Luma/RGB/R/G/B/Alpha variants) first, an Intensity/Mapping Source layer,
then a luminosity->amount Curve (type/phase/smoothness/floor/phase-split).

Sources (accessed 2026-12-19):
- https://aescripts.com/pixel-stretch/ (full parameter rundown)
- https://aescripts.com/split-blur/ , https://aescripts.com/time-bend/ ,
  https://aescripts.com/pixel-melt/
- https://www.toolfarm.com/buy/geometric_filter/ ,
  https://www.toolfarm.com/buy/curve_tracer/ ,
  https://www.toolfarm.com/buy/block_swap/ ,
  https://www.toolfarm.com/buy/recursive_mosaic/ ,
  https://www.toolfarm.com/buy/pixelocybe/
- aescripts Satori author page (tagline/promo look per effect).

## Per-effect gap analysis (Claude -> original -> fix)

### Block Swap
Original: Channels (RGBA/R/G/B/Alpha), Block Width/Height (1..4096), Align,
Shuffle Strength (0..1), Shuffle Spread (0..1), Shuffle Spread Direction
(All/H/V), Random Seed; Time Shift (Frame Count <=16, Probability, Time
Step [frames], Edge Time Mode); Mask Filter (Intensity, Type:
Threshold/Randomized Threshold/Randomized Mask, Mask Source); Composite On
Original. Claude had the gist but invented names/order, no Channels/Align/
Composite, filter by saturation etc. Fix: original controls first in order,
true pair-swap permutation (XOR partner, involution), time-shift blocks from
history/time layers, mask filter types. Extensions after: offset, gap,
border, flips, channel shift, animate rate.

### Curve Tracer
Original: Preset; Canny (Image Smoothing, Low/High Limit ~2-3:1, Sampling
Precision); Curve Style (Width, Additional Smooth, Detail, Line Style
Solid/Dashed, Line Ending Length/Width); Main Contour (Main Color/Opacity,
Source Color Mix, Lighting Coverage/Scale/Angle/Color/Opacity); Sketch
Contour (Sketching Steps/Smoothing/Color/Opacity, Source Color Mix);
Rendering (Skip Frame(s), Halo Main/Highlight/Size, Composite On Original,
Blending Additive/Normal); v1.1 Ghosting (past/upcoming frames). Claude:
pencil/hatching/paper invention, no lighting contour, no ghosting/halo/
dashed/endings. Fix: original sections first, Canny-style edge map +
tangent line integral (shader approx of spline tracing, noted), lighting
contours by gradient-vs-light angle, sketch overlays, halo, ghosting from
history. Paper/hatching kept only as late extensions.

### Geometric Filter
Original: Shape Type (Lines/Curves/Triangles/Squares/Circles/Rectangles),
Count, Recursion Steps (follow similar colour -> traced outlines), Size,
Size Growth, Line Width, Fill, Opacity, Starting Angle/Randomize/Range;
Image Matching: Accuracy, Fade Type, Min/Max Luminosity, Starting Position
Strategy (Random/Stable Random/Grid), Grid Randomization, Random Seed
(Evolution); Filter Intensity, Composite On Original, Skip Frame(s).
Claude: wrong shape set (hex/diamond/stroke/mix), layered detail-gated
tiling, no count/recursion/accuracy/luminosity range/position strategy.
Fix: original shapes/controls; grid-of-shapes shader approx where recursion
elongates shapes along the local contour tangent and accuracy gates colour
match (noted: true proximity matching is sequential/CPU).

### Pixel Melt
Original: Direction (orthogonal edge), Velocity + Spread Intensity Sources
(two layers), Pixel Melt Intensity (%); Pixel section: Melt Step, Velocity,
Spread, Spread Alignment, Shading (Plain/Sine/Triangle/Ramp Up/Down),
Shading Phase; Scanline Step section (same set for scanlines) + Scanline
Modulation (function/amplitude/period/phase); Velocity Curve + Spread Curve
(type/phase/smoothness/floor); Screen: Wrap, Output Continuity, Fullscreen
Stretch, Fade Start/End. Key: each pixel independent, velocity+spread from
brightness, overlaps allowed, NOT cumulative. Claude: free angle, single
map, drip tint/fade inventions. Fix: orthogonal direction, separate
velocity/spread sources+curves, backward gather along direction (pixels
whose shift+spread covers the output), shading waves, scanline modulation,
screen options.

### Pixel Stretch
Original: Direction (orthogonal), Intensity Source, Channels (Luma/RGBA/
R/G/B/Alpha/Luma-noAlpha/RGB-noAlpha), Pixel Stretch Intensity (%),
Pixel Stretch (max growth), Pixel Size (base), Stretch Curve + Phase +
Smoothness, Stretch Start Offset, Distribution Mode (Constant/Ramp Up/
Ramp Down), Distribution Range (default 2 = infinity), Image Shift Phase +
Sync, Shading + Interval Size/Phase/Channel(s)/Opacity, Edge Mode,
Transparency Feather. Key concept: CUMULATIVE per row/column - a pixel
offsets all following pixels; subpixel. Claude implemented streak overlay
with priority/decay - wrong core. Fix: inverse cumulative mapping via
line-integral of per-pixel size factor (vec3 integral for RGB channels),
start offset/distribution/shift/shading/edge modes as documented.

### Pixelocybe
Original: Channels (Luma/RGB/R/G/B/Alpha), Intensity Source, Mosaic
Width/Height (max block), Shading (H/V/Both smoothing of flat luminosity),
Mosaic Curve Type/Phase/Smoothness/Floor, Curve Phase Split (RGB), Offset
Horizontal/Vertical, Transparency Below/Above/Phase/Smoothing. Core:
per-pixel mosaic block size from luminosity (quantised displacement),
psychedelic when curve phase animated. Claude: quadtree refinement, gaps,
hue rotation, zoom fills - invented. Fix: per-pixel block quantisation,
per-channel block sizes in RGB mode, shading-axis intensity smoothing,
transparency thresholds; gap/hue kept as late extensions only.

### Recursive Mosaic
Original: Channels (Luminosity/RGB/R/G/B/Alpha), Mosaic Intensity (0 =
original, 1 = largest blocks only), Intensity Source, Grid Width/Height
(initial subdivisions), Maximum Iterations, Curve (block complexity ->
threshold) + Phase/Smoothness/Phase Split. Claude: threshold/min-block/
fill modes/JPEG-DCT inventions, only 17 params. Fix: original controls;
quadtree descent where a cell subdivides while its detail (blurred gradient
energy) exceeds the curve-mapped threshold scaled by intensity; average
colour fill; RGB mode descends per channel. Border/JPEG-ish kept as
extensions.

### Split Blur
Original: Channels, Intensity Source, Blur Level (max split distance,
slider 512 / field 2048), Split Count, Splits Rotation, Splits Grouping,
Curve + Curve Phase (luminosity -> distance), Edge Mode
(Wrap/Mirror/Repeat Last/Transparent); v1.5 Twirl Angle + Twirl Intensity
Source + Twirl Curve/Phase (luma-driven extra rotation). Promo: kaleido-
scopic painterly copies. Claude: disc/ring/line/zoom distributions +
mirror copies - wrong model, only 14 params. Fix: N copies on a circle at
luma-curve distance, grouping quantises directions, twirl rotation,
per-channel distances in RGB mode, documented edge modes.

### Time Bend
Original: Channels, Time Mapping Source (layer; dark = first frame, light
= last), Time Bend Intensity, Frame Count (<=256), Stepping Unit
(Seconds/Frames), Time Step [seconds]/[frames], Time Offset, Edge Time
Mode (Repeat/Wrap/Mirror), Time Mapping Curve + Phase/Smoothness/Floor/
Phase Split, Blend Mode (Addition/Subtract/Multiply/Divide...), Blend
Opacity, Source/Destination Blend Curve + Size + Offset, Blend Overflow
(Clamp/Bounce/Overflow). Claude: invented gradient/band/noise maps as the
core. Fix: mapping-source luma core with curve, frame-sequence blending
across connected time layers + history echo fallback (noted: AUREA shader
cannot fetch arbitrary timeline frames), blend curves/modes/overflow,
edge time modes; procedural maps demoted to extensions.

## Shader technique notes (own maths, no copied code)
- Cumulative stretch: inverse-map by integrating the size factor along the
  scanline with fixed-point refinement.
- Independent melt: backward gather with exponentially spaced taps along
  the melt direction, testing coverage interval [shift, shift+spread].
- Pair swap: XOR permutation of block indices = true involution swaps.
- Quadtree: per-pixel descent sampling a blurred detail-energy pass.
- Curve tracing: Sobel + non-max suppression edge map, tangent line
  integral for continuous strokes.
# Pixel Sorter Studio bundle — research notes (claude_pss)

Vendor: Pixel Sorter Studio (Vincent Raineri). All nine effects live in the
AE effect category **Pixel Sorter Studio**, so that is the category used here
(19 chars). Exact names verified on the vendor documentation index and the
aescripts author page: **BallPoint** (vendor docs capitalise the P; aescripts
lists "Ballpoint" — vendor spelling wins), **Glasswork**, **HydroChrome**,
**MAD PAINTER** (all caps), **Motion Extractor**, **Motion Mosh**,
**Pixel Galactic**, **Pixel Sorter 2**, **Pixel Sorter 3**. Pixel Sorter 4 is
the current version; its vendor doc page is the richest public control list
and documents the family behaviour that 2/3 share, while the v3 feature list
(constraint masks, noise section, mirror sort, floating particles, stretch
mode — new in v3, aescripts version history) separates 3 from 2.

## Sources

- Vendor documentation index: https://www.pixelsorter.studio/support/docs
  (one-line promo description of every effect; category name).
- BallPoint: https://www.pixelsorter.studio/support/docs/ballpoint
- Glasswork: https://www.pixelsorter.studio/support/docs/glasswork
- HydroChrome: https://www.pixelsorter.studio/support/docs/hydrochrome
- MAD PAINTER: https://www.pixelsorter.studio/support/docs/madpainter
- Motion Extractor: https://www.pixelsorter.studio/support/docs/motionextractor
- Motion Mosh: https://www.pixelsorter.studio/support/docs/motionmosh
- Pixel Galactic: https://www.pixelsorter.studio/support/docs/pixelgalactic
- Pixel Sorter 4 (family control list; 2/3 are earlier subsets):
  https://www.pixelsorter.studio/support/docs/pixelsorter4
- aescripts author page + Pixel Sorter product page (names, v3 feature list,
  version history): https://aescripts.com/authors/pixel-sorter-studio/products/
  and https://aescripts.com/pixel-sorter/
- Pixel-sorting technique background (interval/threshold model, Asendorf
  origin, shader approximations that find run ends and fill the sorted ramp
  instead of truly sorting; no code copied):
  https://kott.io/journal/pixel-sorting-explained-glitch-algorithm-settings
  https://lookbk.dev/effects/pixel-sorting
  https://www.shadcn.io/shaders/vue/pixel-sort-shader

## Per-effect findings (original controls first, in documented order)

### BallPoint
Thousands of simulated pen strokes: each stroke migrates toward strong
edges, then flows along/across image shapes as a tapered line, in ink or the
image's own colours; sketch on old notebook paper; still frame shows full
effect. Simulation: Detail Radius, Coverage Energy (how far/curly strokes
wander), Edge Tracking (steps searching for an edge), Stroke Angle / Cross
Angle (alternating = crosshatching), Random Seed. Stroke Rendering: Stroke
Count (to 32,768, main density), Stroke Length / Width, Subdivision / Trim
Segments, Ink Color / Use Original, Paint On (Transparent / Original /
Black / White), Blending Mode (Max/Min/Add/Multiply/Cutout), Glow (blur
types, Size, Intensity, Threshold).
Gap in Claude version: tone-driven hatch layers on aged paper — close in
spirit but missing the documented control order (no Detail Radius / Coverage
Energy / Edge Tracking / Paint On / Cutout), only 43 params, empty first
preset, description >512 chars. Rebuild: edge-seeking approximated by
structure-tensor orientation + edge-weighted stroke placement in a fragment
shader (no true particle simulation — honest limit), documented controls
first, paper/ruling/wash kept as deepening sections.

### Glasswork
Procedural glass surface refracting footage; default is a ready ribbed
glass. Pattern: Pattern Type (Strips default, ZigZag, Rhombuses, Waves,
Custom texture layer), Pattern Size / Angle / Position, Pattern Smoothness.
Distortion: X/Y Displacement, Refraction / Index of Refraction (1.33 water,
1.5 window), Chromatic Aberration (spectral split). Blur & frost: Bluriness /
Blur Samples, Frostiness / Frost Scale. Lighting: Specular / Roughness,
Light Position / Height / Color, Lighting Depth / Shading. Physical Glass:
softbox reflection (Width/Height/Rotation), Environment Fill, Reflection
Samples. No preset menu in original.
Gap: Claude invented hex/bubble/shard patterns first and buried the
documented five pattern types; 32 params. Rebuild: documented patterns first
(extra patterns after), analytic height field + finite-difference normals,
IOR-driven refraction, softbox reflection, frost from a half-res blur pass.

### HydroChrome
Animated liquid-metal pattern used three ways: bends footage as if through
rippling liquid, splits red/blue along the ripple, blends chrome colours
over the image. Output Alpha outputs only the pattern (background/gradient
generator). Animates with comp time. Pattern: Iterations (1–20, folds),
Seed, Follow Comp Time / Time Offset. Transform: Displace (Uniform or X/Y),
Displace Angle. Colour: Hue, Chromatic. Blending: Adding (how much original
stays under chrome), Power (chrome mask contrast), Multiplier (coverage),
Output Alpha.
Gap/concept error: Claude built a height-field/env-map "chromify the
footage" effect (normals from smoothed luminance, studio/sky environments) —
that is not the documented product, which is a procedural flowing pattern
that displaces + colour-blends. Rebuild around iterative domain-warped
pattern, documented controls first; env-ramp chrome shading kept only as a
deepening look section. 32 params / 10 presets before.

### MAD PAINTER
Repaints with brush strokes following image shapes: large strokes fill flat
areas, medium trace contours, small pick out edge detail; paint builds over
several passes; impasto lighting; procedural brush or six painted brush
textures; paint over Original/White/Black/Transparent; on moving footage
each pass samples an earlier frame so paint smears with motion. Controls:
Seed, Paint over n. frames, Light (Enabled, Normal Depth, Spread, Light
Position, Light Specular), Brush Type (Procedural, Brush 1–6), Size of
Fills / Contours / Details, Thickness / Length, Paint Thickness (colour mix
with neighbours), Spill / Randomize, Background, Paint Amount.
Gap: Claude had generic brush layers + canvas; missing fills/contours/
details sizing, brush types, paint-over-frames smear, background modes.
40 params. Rebuild: three stroke scales selected by local detail/edge
energy, structure-tensor orientation, procedural bristle brush variants
(no original brush textures), impasto light, history smear for paint-over-
frames.

### Motion Extractor
Compares each frame with previous ones; still areas turn black, only motion
remains, accumulated into glowing trails; still frame = black; also a motion
matte. Controls: Frames (3–50 accumulated), Frames offset (spacing),
Frames Fade, Blending mode (Add/Screen), Difference algorithm (Difference =
both edges, Subtract = one direction), Motion Amplification (warp/smear
trails along movement), Chromatic Aberration (split along motion),
Normalize, Output (Motion / Source / Luma). No preset menu.
Gap/concept error: Claude centred an inverted time-offset layer at 50%
(classic grey-cancel trick) plus optical-flow colour modes — not the
documented accumulate-difference trails. 24 params, and it required a
reference layer. Rebuild: history-based frame difference accumulated with
fade (echo sampling along estimated motion for Frames/offset), documented
controls first; reference layer kept as an optional deepening input.
`uses:["history"]`.

### Motion Mosh
Real-time datamosh fake: estimates pixel motion over previous frames, drags
the older image along that motion, blends frames, optional RGB fringing.
Motion: Frames (3–50), Frames offset (negative = future), Min/Max Velocity
window, Motion Angle / Motion Size. Look: Amount, Trails, Displacement
(the melting), Chromatic / Chromatic Offset, Premultiply.
Gap/concept error: Claude modelled codec internals (macroblocks, I-frames,
residual, intra drop) — a datamosh *simulation*, not the documented
motion-drag blend; 29 params. Rebuild: block motion search against history,
drag history along motion, velocity window, trails/amount/displacement/
chromatic in documented order; blockiness kept as a deepening section.
`uses:["history"]`.

### Pixel Galactic
NOT space/star pixels. Shrinks each frame into a low-res buffer, scrambles
it in drifting pixel blocks across previous frames with per-channel colour
separation; new frame fades in on top → streaming pixelated trails. Static
noise injection; blend only where there is motion. Trails: Trail Frames
(2–400), Trail Fade. Block Mixing: Buffer Size, Block Size X/Y (+Uniform),
Block Drift X/Y, Chromatic Offset. Noise Injection: Noise Intensity /
Injection Length, Pre-Trail Noise / Motion-Only Noise. Motion Mask
Blending: Blend With Source, Motion Threshold / Feather, Mask Preview.
Gap: Claude was broadly right (block feedback) but added swirl/zoom/galaxy
framing first, 29 params, empty first preset. Rebuild: documented order,
buffer/block/drift/noise/motion-mask core, swirl/zoom demoted to extras.
`uses:["history"]` (feedback trails need it; Claude had it too).

### Pixel Sorter 2 / 3
Finds runs (strips) along a direction wherever a trigger value (brightness
default; channel/min/max/saturation/hue) falls inside Threshold </> band,
reorders pixels inside each strip by Sort by key; Affect inside/outside
(Shadows/Highlights), Angle (0° horizontal, 90° vertical in v4 docs).
Stretch (Factor, Priority), Pop (+where), Blur along strip, Block
Width/Height caps, Invert/Mirror, Resolution (chunky) + Affect Background,
Cycle, Anim Growth, Offset/Random/seed, Feather Start/End, Noise
(Amount/Scale/Complexity/Seed) on the trigger, Output modes (Sorted /
Gradient / first / last / Matte / Map), Preserve alpha, constraint masks.
V3 added: constraint masks, noise section, mirror sort, floating particles,
stretch mode, Premiere support. V2 is the earlier subset (thresholds,
direction, sort key, length control).
Gap: Claude PS2 had 18 params / 6 presets, PS3 31 params; both 29 passes,
empty first preset, descriptions over limit (PS3). Rebuild: honest
fragment-shader sort approximation — walk the strip both ways (≤57 taps),
find the threshold run containing the pixel, compute its rank by sort key
among run samples, and take the run sample whose rank matches the pixel's
position (nearest-rank), blended with the min→max key-colour ramp; stretch,
mirror, cycle, feather, pop, blocks, resolution, output modes on top.
PS3 adds mask constraint, trigger noise, mirror, floating particles.
Limit: sampled runs (step grows with Max Length), so very long strips are
approximate and thin features can be skipped at large steps — stated, not
hidden. No 29-pass compare-exchange network.

## Cross-cutting gaps fixed for all nine
Empty `set:{}` first preset (app rejects at install) → Default lists every
scalar/colour/point default; 14 presets each with full sets. Params raised
to 50–65 functional (original controls first in documented order, generic
finishing last and neutral). Descriptions cut to ≤512 chars/lang with the
independent/not-affiliated line (en + pt-BR). Category = "Pixel Sorter
Studio". Version 2.0.0, ids kept `community.pssx.<slug>`.
