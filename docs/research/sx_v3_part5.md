# Sapphire V3 group 5 — research & audit notes (2026-12-19)

Effects: S_Halation, S_HueSatBright, S_InfiniteZoom, S_MultiTone,
S_MuzzleFlash, S_NightSky, S_PixelSort, S_Posterize, S_ScanLines,
S_SoftFocus, S_Solarize, S_Sparkles, S_Streaks, S_Trails, S_UltraGlow,
S_UltraGrain, S_VHSDamage, S_WarpTransform
(`claude-src/sx_missing/…`). Build script:
`tools/batches/claude_sx_v3_part5.py` (original-control tables + GLSL
wiring, then `claude_sx_v3_common.transform()`). AEP map:
`docs/aep/sapphire_part5.json`.

## Sources & method

- Boris FX Sapphire AE documentation pages (borisfx.com/documentation/
  sapphire/ae/<effect>/; Posterize/UltraGlow via genarts.net mirror),
  read via search snippets 2026-12-19 (direct fetch returned HTTP 429).
  OFX/AVX pages used only where AE snippets were truncated and controls
  are shared. No original code, presets, LUTs or assets used.
- Host-only controls (Load/Save Preset, Mocha Project button) are not
  shader params; Mocha/matte masking is approximated by the V3 common
  Masking section. Widget-only toggles (Show MuzzleFlash / Show Size /
  Show Shift / Show Lines Angle) are kept and draw a faint marker.
- Where core shader semantics differ from original units, the promo
  default is kept and `scale` in the AEP file records the conversion
  (Halation Threshold 1.7→0.45, NightSky Star Size 0.05→1.6, UltraGrain
  Blur/amp channels, point params centred at [0.5,0.5]).
- AE matchName: `S_<Name>` display-name pattern is documented; exact AEP
  matchName and the sequential param matchNames (`S_Halation-0001`, …)
  are **low-confidence** — verify against a sample .aep. Extension/V3
  params are marked `extension: true` with null matchName.

## Per-effect original controls (documented order) & audit fixes

- **S_Halation** (Lighting; Source): Halo Strength 3, Halo Width 0.24,
  Halo Color Spread 2, Threshold 1.7, Inside Softness 0, Edge Band
  Width 0.006, Edge Band Falloff 0.06, Show Result/Threshold/Edges,
  Combine Screen/Add/Halation Only. Was: generic glow template first,
  halo controls buried, wrong Show/Combine options, Combine unused.
- **S_HueSatBright** (Adjust; Source+Mask): Hue Shift 0 (−1…1 rev),
  Preserve Luma, Saturation 1 (−2…8), Brightness 1, Scale Colors,
  Offset Darks, Mask Use/Blur/Invert. Was: angle-type Hue Shift divided
  by 360 in shader (nearly inert) — now float revolutions, presets
  converted; defaults were 1.15/1.02, now neutral 1/1.
- **S_InfiniteZoom** (Distort; Source+Mask): Transparent Area
  Outside/Inside, Shrink Per Level 0.5, Zoom 1, Zoom Center, Twist 0,
  Spiral Strands (default 1 Counterclockwise), Rotate 0, Wrap
  No/Tile/Reflect, mask tail. Was: invented speed/levels/hue controls;
  Twist/Rotate defaults non-zero.
- **S_MultiTone** (Adjust; Source+Mask): Color7…Color0 ramp (white →
  #FFDE8B → #FFB52C → #FF7600 → #E34000 → #940000 → #4D0000 → black),
  Color6…1 Enable, Color7…0 At Bright (1/0.85/0.7*/0.55*/0.45*/0.3/
  0.15/0; *interpolated, low-confidence), Softness 1, Mix With Source 0.
  Was: invented shadow/mid/high colours. Ramp now computed in GLSL.
- **S_MuzzleFlash** (Render; Background+Mask): Location, Smooth
  Location Track, Elevation, Rotation, Radius 0.2, Brightness 1, Gun
  (M16 default; full list low-confidence), Variant Two, Seed 0.123,
  Octaves 3, Blur 0.0015, Mid Density 0.4, Mid Color, Combine Screen,
  Primary Length/Width/Brightness/Puff/Detail, Secondary
  Number/Angle/Length/Width/Brightness/Puff/Detail, Time Mode
  Always/Repeat/Repeat+Fade, Start/Duration/Gap/Fade Time (frames),
  Glow Color/Bright/Width/Threshold, mask tail, Show MuzzleFlash.
  Primary/secondary directional flash + frame gating implemented.
- **S_NightSky** (Render; Background+Matte): Mode, Latitude 42.3,
  Longitude −71.1, GMT Offset −5, Location Boston (city list
  low-confidence), Altitude 30, Azimuth −12, Star Size/Brightness/
  Saturation, Magnitude Limit 6.5, Vary Size By Mag 0.2, Year/Month/
  Day/Hour/Minute, Field Of View 90, Glare group, Streak group, matte
  tail. **Approximation:** procedural star field — no star database or
  constellations; location/date/pointing shift the field.
- **S_PixelSort** (Stylize; Source+Matte): Mode Linear/Radial/Circular,
  Apply Mask, Sort Angle 0, Center, Start Angle/Degrees Sorted 360,
  Circular Start Angle/Degrees Sorted 270, Threshold 0.3, Sort
  Direction, Sort Type (Monochrome default; option list partly
  low-confidence), Randomly Restart Sort 100, Soften Threshold Mask
  0.1, Downsample, Sort Resolution 720, Seed 0.273, Show
  Result/Threshold Mask/Combined, matte tail, Opacity. Was: invented
  Bright/Dark/Edge modes, Threshold 0.45, angle offset 90°.
- **S_Posterize** (Stylize; Source+Mask): Amount 0.1, Preserve Chroma
  1, Smooth Edges 0.1, Smooth Source 0.008, Color Phase, Phase
  Red/Green/Blue, Scale Lights 1, Offset Darks 0, Saturation 1,
  Opacity, mask tail. Was: levels/dither inventions. Quantisation with
  chroma preservation implemented.
- **S_ScanLines** (Stylize; Source+Mask): Lines Frequency 50, Lines
  Sharpness 1, Lines Angle/Shift, Shift Red, Add Noise 0, Noise Freq
  Rel 1, Brightness 1, Scale Color, Offset 0, Gamma 1.5, Saturation 1,
  Smooth Source 0, Opacity, mask tail, Show Lines Angle. Was:
  frequency 240, CRT inventions first.
- **S_SoftFocus** (Blur+Sharpen; Source+Mask): Soft Width 0.224, Width
  Rel X/Y, Mix With Blurred 0, Mix With Source 0, Brightness 1, Offset
  Darks 0, Subpixel on, Opacity, mask tail.
- **S_Solarize** (Stylize; Source+Mask): Threshold 0.5, Saturation 1,
  Invert, Brightness 2, Offset Darks 0, mask tail. Brightness applied
  at half strength relative to the existing core look (documented
  default kept in manifest).
- **S_Sparkles** (Render — category fixed from Lighting;
  Background+Matte): Frequency 25, Density 0.65, Seed 0.23, Brightness
  1, Color, Brightness X/Y, Size, Size X/Y, Size Red 0.6/Green/Blue
  (G/B defaults low-confidence), Shift Start, Sparkle Speed, Matte Use
  RGB default, Blur Matte, Combine, Show Size. Cross-glints implemented.
- **S_Streaks** (Lighting; Source+Matte): Center, From Z Dist 1 /
  Rotate / Shift, To Z Dist 0.8 / Rotate / Shift, Exposure Bias 0,
  Streaks Brightness 1, Threshold 0.5, Threshold Add Color, Mix Source
  Darks 1, Mix Source Lights (inferred), Result Brightness 1, Combine
  Add default, Wrap, Streaks Res Full, Subpixel, Affect Alpha, Matte
  Type/Blur/Invert. Was: glint-style core; true From→To zoom-streak
  sampling added.
- **S_Trails** (Time; Source+Mask): Max Steps 15, Prev Brightness 0.8,
  Prev Color, Combine New Ave (option list partly low-confidence), New
  Color, New Opacity 1, Prev Hue Shift (inferred), Blur Amount 0, Blur
  Rel X/Y, Opacity, mask tail. **Approximation:** no previous-frame
  feedback buffer in AUREA shaders — echo approximation from
  shifted/blurred source samples.
- **S_UltraGlow** (Lighting; Source+Background+Mask): Brightness 1.8,
  Color, Threshold 0.4, Threshold Add Color, Glow Width 0.371, Glow
  Falloff 0.35, Glow Bias 0, Width X/Y/Red/Green/Blue, Show
  Result/Threshold, After Glow Width 0.808/Color white/Stretch X 0.3/
  Y 0.1, Horizontal Streaks 0.25/Vertical Streaks, Edge Detect/
  Combine/Smooth/Mode/Fill/Thin (defaults partly low-confidence),
  Atmosphere group (Amp 1, Freq 11.6, Detail 0.506, Speed, Lights 0.5,
  Seed 0.123), Apply Pre-Glow, Highlights group (Texture Plasma, Freq
  1.2, Freq Rel X), Combine Screen, Bg Brightness, Affect Alpha, matte
  tail. After Glow Color was #FFD9A0, now documented white.
- **S_UltraGrain** (Stylize; Source+Matte): Grain Amp 1 (0…2), Size 1,
  Blur 0.00567 (scale-noted), Amp Red 3.29/Green 3/Blue 3.52
  (scale-noted), Blur Red 0.572/Green/Blue, Amp Darks 0.37/Mids 1/
  Brights, Midtone Pos Red 0.27/Green 0.3/Blue 0.31, Grain Mono, Grain
  Seed 0.123, matte tail. Per-channel midtone response added.
- **S_VHSDamage** (Stylize; Source+Mask): Downsample on, Resolution
  720, Interlaced Combing, Color Style, Lut1/Lut2 selectors (four VHS
  colour styles; labels low-confidence) + strengths 0.45/1, Tint,
  Color Downsample/Scale 6.67/Rel Height 0.6, Color Aberration/Shift
  Amount/Blur/Saturation/Sharpen 2, Color Bloom, Luma Adjust/Offset
  Darks/Boost Mids/Scale Lights/Blur Luma 0.0115/Blur Rel, Tape Noise,
  Fast Forward, Scanlines, Add Streaks Noise 0.25, Streaks Color
  Generate, Streaks Amount 0.8/Opacity 0.9/Frequency 960/Band Roll
  Speed 0.43, Sparkles Amount 1.2/Opacity 1.2/Frequency 1200/Length 5,
  Seed, mask tail. LUT styles are procedural approximations — no
  original LUTs.
- **S_WarpTransform** (Distort; Source+Matte): Scale X/Y, Shift, Z Dist
  1, Rotate, Swivel, Tilt, Perspective Amount 1 (0.25…4), Shear X/Y,
  Wrap X/Y No/Tile/Reflect, Filter on, Crop L/R/T/B, Show Shift, matte
  tail. Perspective default was 0.35.

## Implementation notes

- Original controls first in documented order; pre-existing extension/
  finish controls keep relative order after them; V3 common sections
  last (via `transform()`). New originals are wired in an `sx_p5_post`
  wrapper on the final pass (runs before the V3 post pipeline).
- Presets: 14 each, Default lists every param default; other presets
  filled with defaults for new params, clamped to new ranges, enum
  indices remapped where option lists changed, Hue Shift converted
  degrees→revolutions, PixelSort angle de-offset.
- Counts (params / original): halation 124/9, hue-sat-bright 119/10,
  infinite-zoom 118/12, multitone 138/28, muzzle-flash 149/40,
  night-sky 144/32, pixel-sort 129/22, posterize 126/16, scan-lines
  127/19, soft-focus 120/13, solarize 118/9, sparkles 135/20, streaks
  138/22, trails 125/15, ultraglow 143/43, ultragrain 119/21,
  vhs-damage 152/49, warp-transform 124/22. All within 80–160.

## Validation (2026-12-19)

- `tools/pack_plugin.py --check` — 18/18 ok (version 5.0.0).
- GLSL compile (glslang WASM checker) — 54/54 passes, 0 failures.
- Custom audit: param counts 80–160, 14 non-empty presets each, preset
  values within ranges/enum bounds, no duplicate ids, every original
  param referenced in GLSL (only V3 `v3Show*` section toggles are
  GLSL-unused, by design), AEP file has 18 effects with complete param
  mappings. Build script rerun is idempotent.
- Not device-tested; visual quality vs originals unverified.
