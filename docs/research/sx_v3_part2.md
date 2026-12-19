# Sapphire V3 part 2 — research notes (2026-12-19)

Group: glint, glint-rainbow, glow, glow-aura, glow-darks, glow-noise,
glow-rings, gradient, grain, grid, halftone, halftone-color, kaleido,
lens-flare, light-leak, mosaic, rack-defocus, rays
(`claude-src/sx_all/<slug>`, generator `tools/batches/claude_sx_v3_part2.py`,
AEP mapping `docs/aep/sapphire_part2.json`).

## Sources and method

- Boris FX Sapphire **After Effects** documentation pages
  (`borisfx.com/documentation/sapphire/ae/<slug>/`, genarts.org mirror for
  glint/grid/lightleak), read via search snippets because direct page
  fetches returned HTTP 429. OFX/AVX/Autodesk pages were used only to
  cross-check; where defaults differ by host the AE value wins (e.g.
  Affect Alpha default 1 in AE vs 0 in OFX; Mosaic Pixel Frequency 40 in
  AE vs 20 in AVX; Glint Size 2 in AE vs 1 in AVX; Grain Bw Amplitude 0
  in AE vs 0.05 in AVX).
- Prior repo notes `docs/research/claude_sx_part1..4.md` and
  `claude_sx.md` (name verification: S_HalfTone / S_HalfToneColor with
  capital T, S_KaleidoPolar, etc., against the Boris FX AE index).
- Each effect's current params were compared against the documented
  control list: label, default, range, enum options, order, inputs.
  Original controls now come first in documented order, then the
  Sapphire-common Crop Input section, then functional extensions, with
  the Finish section and the shared V3 sections last
  (`claude_sx_v3_common.transform()`, version 5.0.0).
- Own maths/presets throughout; no original code, presets or assets.
  "Not affiliated" lines were already present in descriptions.

## Sapphire-common structure (all 18)

- Inputs: Source = current layer; Background and Matte (Lighting
  family) / Mask (others) default None. The V3 common transform adds
  its own Matte/Background inputs and masking section on top.
- Mocha group in the originals (Mocha Project, Blur Mocha, Mocha
  Opacity 1, Invert Mocha, Resize Mocha 1, Resize Rel X/Y, Shift Mocha,
  Dilate Mocha, Combine Masks Union/Intersect/Mocha Only) is represented
  by the V3 common masking section. Note: the common section's Combine
  Masks options are Union/Intersect/Subtract/Difference, which do not
  match the documented Union/Intersect/Mocha Only — left as-is because
  the common file is shared (flagged for the parent).
- Opacity popup: All Opaque / Normal (default) / As Premult.
- Expand Borders checkbox: documented default **off** everywhere.
- AE on-screen widget toggles (Show Glow Width, Show Glint Size, Show
  Defocus Width, Show Rays Length, Show Scale Widths, Show Pivot, …)
  have no render effect and are omitted.
- Crop Input (Crop Top/Bottom/Left/Right) added to all 18, wired as a
  post-core mask back to the unprocessed source outside the crop rect —
  an approximation of the original input-subsection selection (same
  approach as part 3).
- Point params: Sapphire uses centre-origin screen coordinates; these
  plugins store uv points (0..1, top-left origin) or offsets around 0.5,
  and the shaders already convert. Defaults were verified equivalent
  (e.g. S_Gradient Start [0 0.596] screen = [0.5, 0.1648] uv;
  S_LensFlare Hotspot [-0.444 0.176] = [0.056, 0.324] uv; Dots Shift /
  Pixel Shift / Shift [0 0] = stored [0.5, 0.5] offset-style). AEP
  mapping records unit "screen", scale 1; a real AEP importer must apply
  the centre-origin ↔ uv conversion.

## Per-effect findings and fixes

### S_Glint / S_GlintRainbow
Documented: Brightness 1, Hue Shift 0 (-1..1), Scale Colors white,
Brightness X/Y/Diag1/Diag2 1, Threshold 0.7, Threshold Add Color black,
Threshold Blur 0.0896, Size 2, Size X/Y 1, Size Diag1/2 0.75; Glint adds
Size Red 0.5 / Green 1 / Blue 1.5, Rainbow instead Shift Out 1, Shift
Red 0.3, Shift Blue -0.3. Then Blur Glint 0, Affect Alpha 1, Glint From
Alpha 0, Glint Under Source 0, Source Opacity 1, Bg Brightness 1, Invert
Matte off, Matte Type Luma/Color/Alpha, Expand Borders off, Opacity
Normal, Swap Diagonals off. Inputs Source/Background/Matte.
Fix: Expand Borders on→off; extensions (rotation, streak, atmosphere,
quality, falloff, combine, edge mode…) moved after originals.

### S_Glow
Brightness 2, Color white, Threshold 0.5, Threshold Add Color black,
Glow Width 0.4, Width X/Y 1, Width Red 1 / Green 1.2 / Blue 1.4,
Subpixel on, Show Result/Threshold…, Combine Screen (Mult/Add/Screen/…),
Affect Alpha 1, Glow From Alpha 0, Glow Under Source 0, Light Background
0, Source Opacity 1, Bg Brightness 1, Invert Matte off, Expand Borders
off, Opacity Normal, Atmosphere Amp 0 / Freq 1 (0.1..20) / Detail 0.6 /
Seed 0.123.
Fix: Expand Borders on→off; original order restored (atmosphere and
matte controls were interleaved with extensions).

### S_GlowAura
Brightness 0.8, Color white, Outer Brightness 1, Glow Saturation 1,
Threshold 0, Threshold Add Color black, Glow Width 0.4, Frequency 8,
Frequency Red/Green/Blue 1, Phase 0, Phase Speed 1, Phase Red 0.2 /
Green 0.1 / Blue 0, Twist 1, then the Glow tail.
Fix: Expand Borders on→off; Subpixel (unconfirmed for Aura) treated as
extension; reorder.

### S_GlowDarks
Darkness 0.5, Threshold 0.5, Glow Saturation 1 (-2..8), Glow Width 1,
Width X/Y 1, Show, Glow Under Source 0, Source Opacity 1.
Fix: Expand Borders on→off; originals first. Bg Brightness / Invert
Matte / Matte Type / Opacity / Glow From Alpha kept as originals by
family pattern (tail not fully confirmed in snippets); Atmosphere,
Affect Alpha, Dark Color, Width RGB, Combine, Light Background are
extensions.

### S_GlowNoise
Like S_Glow plus Noise Amplitude 1, Noise Frequency 40, Noise Octaves
**1** (1..10), Noise Seed 0.123, Noise Shift [0 0], Spread Speed
[0.1 0], Jitter Frames **1**.
Fix: Noise Octaves 2→1 (max 10), Jitter Frames 0→1, Expand Borders
on→off; Noise Freq Rel Y is an extension.

### S_GlowRings
Brightness 1, Color white, Threshold 0, Threshold Add Color black, Glow
Width 0.4, Width Red 0.5 / Green 0.75 / Blue 1, Thickness
Red/Green/Blue 0.5 (0..1), then the Glow tail.
Fix: Expand Borders on→off; ring count/softness/offset/speed are
extensions.

### S_Gradient
Start [0 0.596], End [0 -0.596] (screen coords), Pre Scale Lights 1,
Pre Offset Darks 0, Start Color white, Mid Color1/2/3 Enable off with
greys (Mid1 [0.7 0.7 0.7]), End Color black, Scale Lights 1, Offset
Darks 0 (-8..2), Hue Shift 0, Saturation 1 (-2..8), Swap Colors off,
Brightness 1, Add Noise 0, Smooth Curve 0 (0..1), Bg Brightness 1,
Combine Grad Only (Grad Only/Mult/Add/Screen/Difference/Overlay), Input
Opacity Normal, Output Opacity Copy From Input, Mask Use Luma, Blur
Mask 0.05, Invert Mask off. Mask input.
Fix: Hue Shift range widened to ±5 (documented "any"), Pre Offset Darks
range -8..2; mid positions/shape/repeat/warp/posterize are extensions,
moved after originals. Already mostly correct.

### S_Grain
Color Scale white, Color Amplitude 0.1, Color Frequency 100 (≥0.1),
Red/Green/Blue Freq 1 (≥0.01), Color Octaves **1** (1..10), Bw Amplitude
**0**, Bw Frequency 100, Bw Octaves **1**, Seed 0.123, Jitter Frames 1,
Mask Use Luma, Blur Mask 0.05, Invert Mask off. Mask input.
Fix: octaves 2→1, Bw Amplitude 0.05→0, frequency minimums; missing Mask
input + Mask Use/Blur Mask/Invert Mask/Opacity added and wired in a
post-core wrapper (mask blends result back to source; All Opaque forces
alpha 1). Response/distribution/clumping controls are extensions.

### S_Grid
Boxes [24 16], Grid Size 1, Grid Size X 1, Grid Size Y 0.75, Shift
[0 0], Line Width 1.16, H/V Line Rel Width 1, Major Line Spacing 4,
Major Line Width 2.5 (≥1), Brightness 1, Color white, Grid Opacity 1
(**0..1**), Latitude 0 (-89..89), Swing 0, Roll 0, Z Dist 1 (≥0.01),
Tele Lens Width 1 (**0.2..3**), Bg Brightness 1, Combine Over, Opacity
Normal, Mask Use Luma, Blur Mask 0.05, Invert Mask off. Mask input.
Fix: Grid Opacity max 2→1, Tele Lens Width range 0.1..8→0.2..3, Z Dist
min 0.05→0.01, "(deg)" label suffixes removed (unit recorded in AEP
mapping). Major Line Color / line style / glow / fill are extensions;
Combine Exclusion/Grid Only options unconfirmed, kept.

### S_HalfTone
Dots Black/White (default Black), Dots Frequency 50, Dots Angle 30,
Dots Rel Width 1 (≥0.01), Dots Sharpness 4, Dots Lighten 0, Smooth
Source **0**, Color1 white, Color0 black, Dots Shift [0 0], Opacity
Normal, Mask Use Luma. Mask input.
Fix: Smooth Source 0.02→0, labels "Color1 (Bright)"/"Color0 (Dark)"→
Color1/Color0, "Dots Angle (deg)"→Dots Angle, Dots Rel Width min 0.01;
Mask/Opacity added and wired as for Grain.

### S_HalfToneColor
Dots Color CMY/RGB (default CMY), same dots controls, Smooth Source 0,
Saturation **1** (-2..10), Dots Shift [0 0], Shift Red [0 0.5], Shift
Green [0 0], Shift Blue [0 -0.5], Opacity/Mask Use as above.
Fix: Smooth Source 0.02→0, Saturation 1.15→1, Dots Angle label;
Mask/Opacity added. Per-plate angles/inks/black plate are extensions.

### S_KaleidoPolar
Small original: Center [0 0], Z Dist 1 (≥0.001), Rotate 0, Stretch
[1 1] (≥0.1; stored split as Stretch X/Y), Inside Shift Y 0 (only Y —
Inside Shift X is invented), Angle Repeats 6 (≥0.01), Kaleido Amount 1,
Filter on, Wrap Reflect (No/Tile/Reflect), Opacity, Mask.
Fix: labels "Rotate (deg)"→Rotate, "Filter (Antialias)"→Filter; Z Dist
min 0.001, Angle Repeats min 0.01; Wrap options renamed
No/Extend/Tile/Reflect (default Reflect, index unchanged);
Mask/Opacity added; originals reordered first.

### S_LensFlare
Lens is a **numeric** flare-design selector (default 0, ≥0), not a named
popup — the named options (Classic 35mm, Anamorphic Blue, …) were a
concept error. Order: Lens, Scale Widths 1.15, Rel Heights 1, Rays
Rotate 0, Hotspot [-0.444 0.176], Hotspots 0 (AE lights), Pivot [0 0],
Brightness 1, Color white, Gamma 1, Saturation 1 (-2..8), Hue Shift 0,
Hotspot Bright 1, Hotspot Color white, Rays Brightness 1, Rays Num
Scale 1, Rays Length 1, Rays Thickness 1, Other Brightness 1, Other
Color white, Other Width 1, Atmosphere Amp/Freq/Detail/Seed/Speed,
Flicker Amp 0, Flicker Speed 1, **Flicker Randomness 0.6 (0..1)**, Blur
Flare 0, Bg Brightness 1, Combine Screen (Screen/Add/Flare Only), Tint
Bg Whites off, Affect Alpha 1, Edge Width 0.3, Edge Falloff 2 (≥0.01),
Shift Out 0, Edge Scale Brightness 1.5, **Edge Scale Widths 1.2**,
Occlusion Softness **0.0224**, Occlusion From Alpha, Invert Occlusion
off, Use Color on, Diffraction Glow **0**, Glow Width 0.4, Glow Color
white, Glow Radius 0.2, Occlusion Scale Brightness 1, Occlusion Scale
Widths 1, Performance, Opacity Normal. Occlusion input.
Fix: Lens enum→int 0..63 (preset values 0..7 unchanged; shader already
branches on the number); added Hotspots (approximation: shifted
screen-blended copies, neutral at 0 — AE lights have no equivalent),
Atmosphere Detail (fbm octaves, neutral at 0.6), Flicker Randomness
(sine/hash mix, neutral at 0.6), Shift Out (edge-trigger distance),
Edge Scale Widths / Occlusion Scale Widths (flare width scaling);
Occlusion Softness 0.05→0.0224, Diffraction Glow 0.35→0. Ghost/halo/
streak controls are extensions.

### S_LightLeak
Global: Scale Lights 1, **Offset Darks 0 (-8..2)**, Color white, **Hue
Shift 0**, Saturation 1 (-2..8), Gamma 1 (≥0.1), Speed 1, Shift [0 0],
Flicker Amp 0.2, **Flicker Freq 4**, Random Motion 0, Random Frequency
4, Seed 0.123, Bg Brightness 1, Combine Screen (Screen/Add/Leaks Only),
Affect Alpha 1 (AE; OFX 0), Glow Brightness 1, Glow Width 0.4, Glow
Threshold 0.8. Per element ×3: Enable (1 on, 2/3 off), Size (2/2/0.25),
Rel Height (2/2/1), Brightness (0.2/1/1), **Speed 1**, Angle 175,
Center (el1 [0 0] screen, el2 [-0.5 -0.5]), Outer/Mid/Center colors
(el1 [1 1 0.15]/[1 0.7 0.3]/[1 0.1 0], el2 outer [0.25 0.15 0.1]),
**Midpoint 0.5 (0..1)**, Softness 0.4, Noise Amp (2/1/0.5), **Noise
Freq 1.5**. Mask Use Luma, Blur Mask 0.05, Invert Mask off.
Fix: added Offset Darks, Hue Shift, Flicker Freq, Random Motion, Random
Frequency, Speed1/2/3, Midpoint1/2/3, Noise Freq1/2/3 — all wired in
both passes with neutral defaults (flicker rate rescaled so default 4
matches the previous look; noise freq normalised by 1.5). Angle labels
without "(deg)". Element1 centre kept at the promo corner placement
[0.88, 0.12] uv instead of the documented screen centre — intentional
promo default, kept and documented here. Noise Rel Y / Detail / Boil
Speed per element exist in the original but were not added (param
budget; Noise Freq covers the main control).

### S_Mosaic
Pixel Frequency **40** (AE), Pixel Rel Height 1 (≥0.01), Pixel Shift
[0 0], Smooth Colors **0**, Mix With Source 0 (0..1), Wrap Reflect,
Opacity Normal, Mask Use Luma, Blur Mask, Invert Mask. Mask input.
Fix: Pixel Frequency 36→40, Smooth Colors 0.35→0, Wrap options renamed
No/Extend/Tile/Reflect, mask input label "Mask Layer"→"Mask". The
existing Opacity param (Normal/Alpha Only/Color Only) and Blur Mask in
px are different concepts from the documented Opacity popup / Blur Mask
0.05, so they are recorded as extensions rather than renamed; block
shape/gap/jitter/quantize etc. are extensions. Crop comes from the
common Crop Input section.

### S_RackDefocus
Mode Defocus Color/Defocus Mono (default Color), Defocus Width 0.088,
Rel Height 1 (≥0.01), Shape **Circle / 3 Sides / 4 Sides / 5 Sides /
6 Sides / 7 Sides / …**, Roundness 0, Rotate 0, Bokeh **0**, Gauss Blur
0, Use Gamma **1**, Boost Highlights, Chroma Distort 0, Lens Noise 0,
Edge Mode Reflect, Opacity Normal, Mask interpolate.
Fix: Shape options were Circle/Polygon/Star/Square (wrong concept) —
now Circle + 3..10 Sides with shader mapping sides = index + 2; preset
values remapped (Polygon→6 Sides, Star→6 Sides, Square→4 Sides).
Bokeh 0.35→0 and label "Bokeh (rim)"→"Bokeh"; Use Gamma 1.6→1; labels
Rotate/Mask; Edge Mode options renamed No/Extend/Tile/Reflect.
Boost Highlights default kept at promo 0.6 (documented default
unconfirmed for RackDefocus; DefocusPrism shows 0). Iris Points, Show
Shape, focus point/radius, anamorphic etc. are extensions. Roundness
mapping (0 = half-blended polygon) kept from the previous build.

### S_Rays
Mode Light Rays/Dark Rays/Light And Dark, Center [0 0], Rays Length
0.25 (-5..3), Length Red/Green/Blue 1, Reverse Rays 0 (0..5), Rays
Brightness 3, Rays Darkness 3, Blur Rays 0, Blur Rays Rel [1 1], Rays
Color white, second Rays Color black (dark rays; stored as "Dark
Color"), Bias Outer Bright 0 (0..1), Rays Res Full (Full/1/2/…),
Threshold 0.5, Threshold Add Color black, Shimmer Amp 0.5 / Freq 40 /
Seed 0.123 / Shift [0 0] / Speed [0 0], Atmosphere set, Affect Alpha 1,
Rays From Alpha 0, Rays Under Source 0, Source Opacity 1, Bg Brightness
1, **Use Source Chroma 1**, Matte Type, Blur Matte, Invert Matte,
Expand Borders off, Opacity Normal, Show Result/Threshold/Rays.
Fix: Expand Borders on→off, "Use Chroma"→"Use Source Chroma" (range
widened to 0..4), Rays Res options Full/Half/Quarter→Full/1/2/1/4,
Atmosphere Seed moved back into the atmosphere block; falloff/inner/
outer/core/flicker/combine/light-bg/edge-mode are extensions.

## AEP mapping confidence

`docs/aep/sapphire_part2.json` covers all params of all 18 plugins.
Effect matchNames (`S_Glint`, `S_HalfTone`, …) are the verified AE
display names; that the AE matchName equals the display name is an
assumption. Param matchNames use the sequential pattern
`<aeMatchName>-<NNNN>` over original params in documented order —
**low confidence**, needs a sample AEP to verify (same convention as
parts 1/3). Extensions (fin*, v3* sections, invented controls) have
`aeMatchName: null`, `extension: true`. V3-common Matte/Background/
Mocha Opacity/Combine Masks/Matte Use/Invert Matte/Blur Matte and the
Crop Input params map to documented Sapphire-common controls. Units:
angle params "deg", point params "screen" (see conversion note above),
percent/px-labelled extensions "%"/"px", everything else null, scale 1.

## Validation (2026-12-19)

- Param counts 119–148 per plugin (80–160 required), version 5.0.0,
  14 non-empty presets each, Default preset equals param defaults,
  preset values within ranges, no duplicate ids.
- `python3 tools/pack_plugin.py --check` passes for all 18.
- GLSL: `node tools/glsl_check.mjs` (glslang WASM, run from /tmp so the
  repo stays clean) — 43/43 passes compile, 0 failures.
- Unused-param scan: only the five V3-common section toggles
  (v3ShowMask/Color/Detail/Anim/Alpha, visible_if UI toggles) are not
  referenced in GLSL — identical to part 3 plugins.
- Generator is idempotent (second run regenerates the mapping only).
