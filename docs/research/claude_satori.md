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
