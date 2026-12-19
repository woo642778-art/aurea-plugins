# Sapphire V3 group 4 — research / audit notes

Scope: `claude-src/sx_all/{wipe-pixelate,wipe-stripes,z-blur,zap}` +
`claude-src/sx_missing/{autopaint,beauty,blur-motion,bokeh-lights,
crosshatch,drop-shadow,edge-aware-blur,edge-detect,etching,film-burn,
flashbulbs,flicker,glare,grunge}`. Generator:
`tools/batches/claude_sx_v3_part4.py` (audit/fix, then
`claude_sx_v3_common.transform()`). AEP mapping:
`docs/aep/sapphire_part4.json` (2478 params across 18 effects).

Sources (accessed 2026-12-19): Boris FX Sapphire AE documentation,
full parameter pages per effect — control names, order, defaults,
ranges, enum options, inputs:

- https://borisfx.com/documentation/sapphire/ae/wipepixelate/
- https://borisfx.com/documentation/sapphire/ae/wipestripes/
- https://borisfx.com/documentation/sapphire/ae/zblur/
- https://borisfx.com/documentation/sapphire/ae/zap/
- https://borisfx.com/documentation/sapphire/ae/autopaint/
- https://borisfx.com/documentation/sapphire/ae/beauty/
- https://borisfx.com/documentation/sapphire/ae/blurmotion/
- https://genarts.org/documentation/sapphire/ae/bokehlights/ (mirror)
- https://borisfx.com/documentation/sapphire/ae/crosshatch/
- https://genarts.org/documentation/sapphire/ae/dropshadow/ (mirror)
- https://borisfx.com/documentation/sapphire/ae/edgeawareblur/
- https://borisfx.com/documentation/sapphire/ae/edgedetect/
- https://borisfx.com/documentation/sapphire/ae/etching/
- https://borisfx.com/documentation/sapphire/ae/filmburn/
- https://borisfx.com/documentation/sapphire/ae/flashbulbs/
- https://borisfx.com/documentation/sapphire/ae/flicker/
- https://borisfx.com/documentation/sapphire/ae/glare/
- https://borisfx.com/documentation/sapphire/ae/grunge/

No original code, presets or assets used; all added maths is our own.
AE display names (`S_*`) are verified from these pages. No authoritative
public list of Sapphire AE `matchName`s was found, so `aeMatchName` is
assumed equal to the display name and param matchNames are sequential
(`S_Beauty-0001`, …) in documented order — low confidence, needs a
sample AEP to verify (same convention as sapphire_part3.json).

Common Sapphire sections in the originals: Load/Save Preset buttons
(not representable), Mocha group (Mocha Project, Blur Mocha, Mocha
Opacity, Invert Mocha, Resize Mocha, Shift Mocha, Dilate Mocha,
Combine Masks — mapped to the V3 matte/background layer inputs; Mocha
tracking itself is unavailable in AUREA), Mask/Matte + Background
inputs, Crop Input (Crop Top/Bottom/Left/Right), Opacity popup
(All Opaque/Normal/As Premult), Show-* widget checkboxes (UI only,
omitted). Crop Input was missing and is now added to all 18, wired as
"outside the crop rect show the unprocessed source" (approximation of
the original input-subsection selection, as in group 3). The Opacity
popup is implemented as an approximation on premultiplied colour
(All Opaque forces alpha 1; As Premult partially un-premultiplies).

Coordinates/units: Sapphire point defaults are screen coordinates
(origin centre, y up, frame height = 1). New point params keep those
values and the wrapper converts (`uv.x = 0.5 + x/aspect`,
`uv.y = 0.5 - y`). Pre-existing point params keep AUREA uv values
(Zap spline, BlurMotion Center, Etching Lines Shift [0.5,0.5] = Sapphire
[0,0]) — AEP import of points will need that conversion. Documented
"0 or greater" / "any" ranges get generous finite caps. Angle params
are degrees in the UI, radians in GLSL.

## Per effect (original controls first, in documented order)

- **S_WipePixelate** (Transitions; Foreground + Background): Transition
  Dir Wipe Off to Bg/Wipe On from Bg, Auto Trans, Wipe Percent,
  Edge Width 1, Angle 0, Pixel Frequency 20, Pixel Rel Width 1,
  Chunky 0, Seed 0.23. **Fix:** Transition Dir options renamed to the
  documented labels; border/glow/noise block (borrowed from
  S_WipeStripes) and the Matte input (not in the original) moved after
  the original block as extensions. Promo deviation kept: Wipe Percent
  50 on a 0–100 scale (documented 0 on 0–1; AEP scale 0.01 recorded).
- **S_WipeStripes** (Transitions; Foreground + Background): Transition
  Dir, Auto Trans, Wipe Percent, Edge Softness 0, Angle 45, Frequency
  6, Shift Stripes 0, Grad Add 0 (-10..10), Grad Angle 0, Border
  Width 0 / Color [0.75,0,0] / Opacity 1 / Softness 0 / Shift 0 /
  Glow 0, Glow Width 0.1, Width Red 1 / Green 1.2 / Blue 1.4, Glow
  Color white, Noise Amp 1 / Freq 16 / Speed 2, Opacity. **Fix:**
  Transition Dir labels; invented Stripe Duty/Mode/Alternate moved
  after the original block. Wipe Percent promo deviation as above.
- **S_ZBlur** (Blur+Sharpen; Source + ZBuffer): Focal Depth 0, Depth
  Of Field 0.1, Blur Width 0.168, Blur Rel XY [1,1] (split X/Y here),
  Z Buffer Type White is Near, Show Result/In Focus Zone, Layers 5
  (2..50), Layer Mode Comp/Interp (default Interp), Width Rel
  Near/Far 1, Fog Near/Far 0, Fog Color 0.5 grey, Zbuffer Use
  Luma/Alpha, Soft Borders off, Opacity. **Fixes:** Layer Mode was
  Interp/Sharp Layers — now documented Comp/Interp with the core's
  hard depth-quantization as Comp (presets remapped); Opacity was
  Normal/Alpha Only/Color Only — now documented popup, implemented in
  the wrapper (core hook neutralized). Deviations kept: Focal Depth
  promo default 0.4 (documented 0 is a near-no-op without a Z layer);
  Show/Zbuffer Use keep extra extension options after the documented
  ones.
- **S_Zap** (Render; Background + Matte): Mode 2D/3D/Follow Path,
  Path To Follow, Bolts 1 (1..500), Start/CP1–4/End spline with
  enables, Vary Endpoint 0, Bolt Width 0.07, Vary Width 0, End
  Pointiness 0.1, Wiggle Start 0/Speed 1, Jitter Frames 0, Rand Seed
  0.123, Wrinkle Amp 1, Curve Amp 0.5, Branchiness 1, Branch Angle
  65, Branch Length 0.5, Glow Bright 2 / Color [0.5,0.5,1] / Width
  0.224 / Width Red 0.5 Grn 1 Blue 1.5, Affect Alpha 1, Zap Bright 1,
  Zap Color white, Start Offset 0 (0..1), Length 1 (0..1), Bg
  Brightness 1, Combine Screen/Add/Zap Only, Atmosphere Amp 0 / Freq
  2 / Detail 0.7 / Seed 0.123 / Speed 1, Opacity, Show
  Result/ZBuffer, Swivel -45, Tilt -15, Camera Zoom 0 (-5..1), Glow
  Fade 0.2, Blur Matte 0.05, Invert Matte, Matte Use. **Fixes:**
  category Lighting -> Render; Follow Path option added (travelling
  glow head along Start→CP3→End, Path To Follow offsets phase —
  approximation; real path/Mocha tracking unavailable); Path To
  Follow, Jitter Frames, Atmosphere Detail/Seed added and wired;
  Camera Zoom / Start Offset / Length ranges corrected to documented
  (presets clamped). Bolts capped at 8 for performance (documented
  500). Point defaults stay in AUREA uv (see coordinates note).
- **S_AutoPaint** (Stylize; Source + Mask): Style Van Gogh/Hairy
  Paint/Pointalize, Frequency 50, Stroke Length 2, Stroke Align 0.2,
  Smooth Colors 0, Seed 0, Jitter Frames 0, Sharpen 1, Sharpen Width
  0.1, Opacity, Mix With Source 0, Mask Use Luma/Alpha, Blur Mask
  0.05, Invert Mask. **Fixes:** Style options were six invented styles
  — documented three first, invented kept after (presets remapped,
  Pointillist -> Pointalize); Smooth Colors default 0.25 -> 0;
  Frequency min 0.1, Stroke Length range widened (documented "any");
  Opacity popup added; Mix With Source moved into the original block.
- **S_Beauty** (Blur+Sharpen; Source + Matte): Enable Skin Detection,
  Skin Color [0.749,0.498,0.345], Luma Range 0.4, Chroma Range 0.2,
  Rel Orange 1, Rel Purple 0.3, Range Softness 0.75, Clip White 1,
  Clip Black 0, Post Blur 0, Show Final (Final/Skin Detect Matte/With
  Garbage Matte/Skin/Skin with Garbage Matte), Matte Use, Blur Matte
  0, Invert Matte, Suppress BG, Face Center [0,0] / Softness 0.1 /
  Radius 0.4 / Rel Height 1.33 / Rotate 0, Pore Size 0.01, Blur
  Amount 0.056, Edge Threshold 0.1, Soften Shadows 0.2, Shadow Thresh
  0.6, Reduce Shine 0, Shine Saturation 1, Shine Thresh 0.9, Hue
  Shift 0 (revolutions), Saturation 1.1, Brightness 1, Tint white,
  Soft Focus 0, Glow Brightness 0.1 / Color white / Threshold 0.2 /
  Width 0.1, Mix With Source 0, Opacity. **Fix:** almost none of this
  existed — full documented set added in order and wired in the
  wrapper (luma/chroma skin matte with orange/purple hue weighting,
  face ellipse suppression, show modes, skin smoothing with edge
  protection, shadow/shine treatment, colour, soft focus, glow).
  Existing invented controls kept after as extensions. Blur Matte
  default corrected 0.05 -> 0.
- **S_BlurMotion** (Blur+Sharpen; Source + Matte): Mode Blur
  Color/Blur Mono, Center [0,0], From Z Dist 1 / Rotate 0 / Shift
  [0,0], To Z Dist 0.8 / Rotate 0 / Shift [0,0], Exposure Bias 0.5,
  Brightness 1, Wrap X/Y No/Tile/Reflect, Blur Res Full/Half/Quarter,
  Subpixel on, Blur Matte 0, Invert Matte, Matte Use, Opacity, Crop
  Input. **Fix:** documented From/To set added and wired as a
  16-tap transform-interpolated motion blur (exposure-weighted, wrap
  modes, res grid snap, subpixel snap, mono mode) blended over the
  core; invented path controls kept as extensions ("Path Mode").
  Center stays uv, converted in the wrapper. Blur Matte default
  0.05 -> 0.
- **S_BokehLights** (Lighting; Source + Matte): Brightness 0.5, Color
  [1,1,0.3], Vary Hue/Saturation 0, Vary Brightness 1, Size 0.3, Rel
  Height 1, Vary Size 0.2, Softness 0.01, Lights 30, Drift Speed 0.2 /
  Distance 0.5 / Size Speed 0.1 / Size Distance 0.3 / Smoothness
  0.65, Shift Speed/Start [0,0], Use Source Color 0.25, Smooth Source
  Color 0.4, Shape 7 sides, Roundness 0.3, Rotate 0, Bokeh 0.5, Lens
  Noise 0.5, Noise Freq 20 / Rel X 1, Chroma Distort 0.05, Color
  Fringing 0, Flicker Amp 0.2 / Speed 0.5 / Randomness 0.7, Seed
  0.123, Combine Screen/Add/Lights Only, Affect Alpha 1, Blur Matte
  0, Invert Matte, Matte Type Luma/Color/Alpha, Opacity. **Fix:**
  existing core was a highlight glow, not generated lights — full
  documented set added and wired as a generated defocused-lights layer
  (polygon iris, drift, flicker, source/matte colour) over the core;
  loop capped at 40 lights (documented unbounded). Brightness default
  1.5 -> 0.5, Color -> #FFFF4D, Seed -> 0.123, Combine options
  documented-first (presets remapped).
- **S_Crosshatch** (Stylize; Source + Mask): Mode
  CrosshatchPencil/CrosshatchChalk, Stroke Frequency 100 (1..500),
  Stroke Length 10, Stroke Strength 0.55, Stroke Softness 0.1, Stroke
  Angle 45, Stroke Shift [0,0], Animate Speed 1, Threshold Darks 0.15
  / Mids 0.35 / Brights 0.6, Thresholds Add 0, Mix Threshold 0.005,
  Strokes Use Source 0, Stroke Color black, Posterize Amount/Smooth
  0, Posterize Phase 0, Edge Strength 0, Edge Width 0.002, Edge
  Threshold 0.5, Edge Color black, Suppress Small Edges 0.5, Edge
  Sharpen 0, Back Style Source/Solid Color (default Solid), Solid
  Color white, Pre Blur Bg 0, Use Source Alpha 1, Saturation 1, Scale
  Lights 1, Offset Darks 0, Tint Lights white, Tint Darks black, Mix
  With Source 0, Seed 0.123, Opacity, Mask Use, Blur Mask 0.05,
  Invert Mask. **Fix:** full documented set added and wired (four
  luma bands, three rotated dashed stroke sets, chalk inversion,
  posterize, cartoon edges, back style, tints) blended over the
  invented core hatch; Seed default -> 0.123.
- **S_DropShadow** (Lighting; Foreground + Background + Matte):
  Shadow Color black, Shadow Opacity 1, Shadow Blur 0.1, Shift
  [0.042,-0.042], Fg Opacity 1, Comp Premult on, Matte Use Alpha
  (default), Invert Matte, Expand Borders on, Opacity. **Fix:**
  documented set added (Sapphire-unit Shadow Blur/Shift alongside the
  existing px extensions) and wired as a blurred-alpha shadow
  composite (matte-aware, fg opacity, premult handling, border
  expansion); Shadow Opacity default 0.75 -> 1, range widened.
- **S_EdgeAwareBlur** (Blur+Sharpen; Source + Edge_Source + Matte):
  Blur Amount 0.4, Blur Rel [1,1], Edge Threshold 0.1, Edge Smooth 0,
  Use Alpha Edges off, Blur Type Sharp/Soft/Softer Edges, Filter
  Box/Triangle/Gauss/Smooth (default Gauss), Subpixel on, Invert
  Matte, Matte Use, Opacity. **Fix:** missing set + Edge_Source input
  added and wired as an edge-aware disc blur (filter weight curves,
  alpha edges, sharp-edge detail reinforcement, softer soft-focus)
  blended over the core; Edge Threshold default 0.16 -> 0.1.
- **S_EdgeDetect** (Stylize; Source + Mask): Mode RGB/Chroma/Mono
  Edges, Edge Smooth 0.0224, Subpixel Smooth on, Brightness 1,
  Saturation 1 (-2..10), Threshold 0, Weight Red/Green/Blue 1,
  Opacity, Mask Use, Blur Mask 0.05, Invert Mask. **Fix:** documented
  set added and wired (smoothed per-channel gradient, chroma/mono
  modes, threshold subtract, channel weights) blended over the core;
  Threshold default 0.08 -> 0.
- **S_Etching** (Stylize; Source + Mask): Lines Frequency 50, Lines1/2
  Frequency 1, Lines Angle 0, Lines1 Angle 30, Lines2 Angle -20,
  Lines Shift [0,0], Lines Sharpness 4, Lines Add Width 0, Smooth
  Source 0, Color1 white, Color0 black, Wave Amp 0.1, Wave Frequency
  2, Warp Amp 0.04, Warp Smooth 0.044, Edges Scale 0.5, Edges
  Threshold 0.3, Edges Width 0, Edges Sharpness 3, Opacity, Mask Use,
  Blur Mask 0.05, Invert Mask. **Fixes:** Smooth Source default
  0.2 -> 0, Warp Smooth 0.4 -> 0.044 (AE doc), Color2 renamed Color0
  with black default (was #14100C); Lines Add Width, Wave Frequency,
  Edges Threshold/Width/Sharpness, Opacity added and wired (line
  thickening remap, wave phase modulation, source-edge overlay).
- **S_FilmBurn** (Stylize; Source + Mask): element toggles Flash1/2/3
  on, Leader/Writing/Edges off, Scratches/Hairs And Stains/Dust/Grain
  on; three flashes each Size/Stretch/Rotation/Brightness/Center/
  Outer+Inner Color/Midpoint/Softness/Shape Circle-Polygon/Num
  Sides/Noise/Flicker/Motion; Flashes Combine Add; Leader/Writing/
  Edges detail; Scratches/Hairs/Stains/Dust/Grain detail; glow
  widths; Seed 0.123; Mask Use/Blur Mask/Invert Mask. **Fix:** budget
  (160 cap incl. V3 extension) allows the three flash cores — Flash2/3
  full core, Rotation/Center/Midpoint/Softness for Flash1, Flashes
  Combine, Dust Density, Grain Size added and wired procedurally
  (rotated elliptical/polygon flash gradients, dust specks, grain);
  Inner Color1 #FFF3D0 -> #3740FF and Outer Color1 -> #FF571B
  (documented rgb), Shape1 options Circle/Polygon, Edges Style
  options documented (default Sprockets Vertical B), Seed -> 0.123.
  **Omitted** (documented, over budget): per-flash Noise/Flicker/
  Motion, Num Sides1, Leader/Writing/Edges detail controls, Scratches
  lengths/width/opacity/roughness/colours, Stains, Dust size/colours,
  Grain Amp/Blur/Darks/Mids/Brights/Mono, Glow Widths. Original uses
  scanned film elements; ours is procedural.
- **S_Flashbulbs** (Lighting; Background + Matte): Flash Style 0,
  Brightness 5, Vary Brightness 0.2, Flashes 2, Flash Randomness 0.5,
  Flash Size 1, Flash Size Rel [1,1], Flash Gamma 1, Hold Frames 1,
  Flash Decay Rate 0.1, Bg Brightness 1, Combine Add
  (Screen/Add/Flashes Only), Seed 0.1, Affect Alpha 1, Opacity,
  Invert Matte, Matte Use, Flip Vertically. **Fix:** documented set +
  Matte input added and wired as generated flashes with hold/decay
  frame trails, style-dependent spikes, matte restriction, over the
  core; Seed -> 0.1. Deviations kept: Brightness default 1.6 and
  Flash Size 0.14 (core units differ from documented 5 / 1). Style
  library approximated by 4 own spike families.
- **S_Flicker** (Time; Source only): Amplitude 0.2, Rand Luma Amp 1,
  Rand Color Amp 0, Rand Freq 30, Wave Amp 0, Wave Freq 5, Wave
  R/G/B Phase 0, Red/Green/Blue Amp 1, Brightness 1, Seed 0.123.
  **Fix:** documented set added and wired (smooth-interpolated random
  luma/colour flicker + per-channel wave) over the core; Seed ->
  0.123; core Amount default lowered 0.35 -> 0.1 so the documented
  block is primary. Existing mask controls are extensions (original
  has no matte).
- **S_Glare** (Lighting; Source + Background + Matte): Style 0,
  Convolve off, Brightness 1, Scale Colors white, Saturation 1
  (-2..8), Hue Shift 0 (-1..1 revolutions), Threshold 0.8, Threshold
  Add Color black, Threshold Blur 0.0896, Size 0.8, Rel Height 1,
  Rotate 0, Rays Num Scale 1, Rays Length 1, Rays Thickness 1, Blur
  Glare 0, Glare Res Full/Half/Quarter, Affect Alpha 1, Glare From
  Alpha 0, Glare Under Source 0, Source Opacity 1, Bg Brightness 1,
  Invert Matte, Matte Type Luma/Color/Alpha, Expand Borders off,
  Opacity. **Fix:** documented set added and wired (thresholded
  blurred highlights, rotated ray sampling, halo/convolve blur,
  saturation/hue/scale colours, from-alpha, under-source, matte
  scaling) over the glow core; Brightness default 1.2 -> 1, Threshold
  0.55 -> 0.8. Style library approximated by 4 own families (incl.
  rainbow fringe); original style presets not reproduced.
- **S_Grunge** (Render; Background + Matte): Stamp Density 500, Stamp
  Size 1, Stamp Opacity 0.8, Stamp Brightness 1, Stamp Center,
  Fade Softness 0.3, Blink Amount 0 / Coherence 0.5 / Speed 6, Frame
  Amount 0.35 / Softness 0.5 / Center / Radius 1 / Rel Height 0.75 /
  Invert Frame, three stamp collections (Style from the documented
  37-option list, defaults Garage Floor / Paint Spray / None; Rel
  Density, Color1/2, Rel Brightness/Opacity/Size, Vary
  Brightness/Opacity/Size), Emboss Bumps Scale 0.15 / Light Angle 135
  / Smooth / Threshold, Blur Grunge, Shake, Combine Comp (18
  documented modes), Use Bg Alpha, Scale Background, Seed 0.123, Blur
  Matte, Invert Matte, Matte Use, Crop To Matte, Opacity, Flip
  Stamps. **Fix:** category Stylize -> Render; master/frame/blink +
  three collections + emboss scale/angle + Combine + Opacity added
  and wired as procedural stamp layers (style index selects pattern
  family: speckle/spray/cracks/splotch/geometric/texture) with frame
  falloff, blink, emboss shading and combine modes over the invented
  texture core; Seed -> 0.123. **Omitted** (over budget): Stamp/Frame
  Center + Mocha, Fade Softness, Blink Coherence/Speed, Vary
  Brightness, Vary Stamp3, Emboss Smooth/Threshold, Blur Grunge,
  Shake, Use Bg Alpha, Scale Background, Crop To Matte, Flip Stamps.
  Original stamp textures not reproduced.

## Validation (2026-12-19)

- Generator run + idempotent re-run: identical counts and AEP file.
- Param counts (80–160 required): WipePixelate 132, WipeStripes 132,
  ZBlur 127, Zap 137, AutoPaint 120, Beauty 155, BlurMotion 132,
  BokehLights 156, Crosshatch 154, DropShadow 127, EdgeAwareBlur 128,
  EdgeDetect 128, Etching 125, FilmBurn 156, Flashbulbs 134, Flicker
  132, Glare 144, Grunge 159. All 14 presets, non-empty sets, preset
  keys/values in range (script-checked).
- `tools/pack_plugin.py --check`: 18/18 ok.
- GLSL compile (`tools/glsl_check.mjs`, glslang): 48/48 passes, 0
  failures.
- Unused-param scan: only the common V3 section toggles
  (`v3ShowMask/Color/Detail/Anim/Alpha`, UI `visible_if` gating by
  design) are absent from GLSL; every other param is wired.
- Not device-tested; AEP import unverified (needs sample AEP).
