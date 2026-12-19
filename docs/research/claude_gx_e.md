# Claude GX group E research (2026-12-19)

Group: vhs, grid, star-field, light-leaks, day-for-night, unmult, shadow,
reflection. Rebuilt in place under `claude-src/gx_all/<slug>` by
`tools/batches/claude_gx_e.py`. Techniques learned from docs/tutorials and
general shader practice; all maths written from scratch, no Shadertoy or
vendor code/presets/textures copied.

## Name / category verification

Universe effects appear in AE as `uni.<Name>` (Maxon plugin overview says
tools are named `uni.[effect]`); this rebuild uses the `Uni.` capitalisation
requested for search consistency with the other GX groups.

- **vhs -> Uni.VHS, Universe Stylize.** Verified current Universe tool.
  Maxon help "VHS": real analog textures, 18 presets, Enable Color Controls
  (Black Level, Saturation 0-200, Luminance Blur to 20, Chroma Blur to 100,
  Sharpen Radius/Mix, Chroma Offset X/Y default 10/0, Chroma Weave X/Y +
  Speed X/Y, Red/Green/Blue Offset -100..100 and Blur, Color Mix), Enable
  Tape Damage (Tape Noise Type: None/VHS Noise/Bad Tracking/Very Bad
  Tracking/Blank Tape/Vertical Slip/Mixed Tracking/Color Noise/Vertical
  Slip2, Noise Scale, Pop Line Frequency, Frame Jitter to 20, Interlace
  Error Scale + Color 1/2, Offset, Tape Noise, Distortion, Tape Wrinkle
  on/Scroll Speed/Percent Chance/Radius), Enable Text (Play Status + icon,
  status list Play/Stop/Rewind/FF/Eject/Auto Calibration, position, Blink +
  speed; Timecode counter + format + position + Time Offset; Tape Speed
  SP/LP/SLP; Text Shadow, Solid Color, Text Size, Fill Color, Source
  From Tape/From VCR), Frame Style 4x3/Original, Image Offset, Tape Style
  LUT (VHS/Bad VHS/S-VHS/U-matic/Beta/None), Post Noise, Render Alpha,
  Random Seed, Blend with Original. Promo: instantly readable home-video
  tape, tracking damage, OSD text.
  https://help.maxon.net/rg/en-us/Content/html/vhs.html
- **grid -> Uni.Grid, Universe Generate.** Legacy only: "Grid" appears in a
  2018 Universe free-tools listing, but is absent from the current Maxon
  Universe Tools Locator (Generators now: Fractal Background, Gradient Ramp,
  Spectralicious, Turbulence Noise, dither tools; Motion Graphics has Array
  Gun for grid-of-shapes work). Kept as a legacy-name motion-graphics grid
  generator (flat/perspective lines/dots/crosses). No documented original
  control list found, so controls follow grid-generator convention.
  https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
- **star-field -> Uni.Star Field, Universe Generate.** NOT verified as a Red
  Giant/Universe tool: absent from the current Tools Locator and from older
  Universe listings found; "StarField" was a DigiEffects Berserk effect and
  Red Giant's star tools are Trapcode Starglow/Particular/Form. The slug/name
  comes from the Claude bundle, so it is kept for bundle continuity and built
  as a proper procedural starfield generator; description does not claim a
  specific original control set.
- **light-leaks -> Uni.OverLight, Universe Stylize (CORRECTED).** There is
  no Universe "Light Leaks" effect. The light-leak overlay tool is
  **OverLight** (CrumplePop, Universe Stylize): 13 optically captured static
  light-leak overlays, controls Blend Mode, Opacity (default 60), Brightness,
  Saturation, Hue + Hue Intensity, Flicker, Flip Light Leak
  (Vertical/Horizontal/Both), position. **HalfLight** is the separate
  light-leak *transition* library (the light-leaks-transition slug).
  Renamed accordingly; procedural leaks replace the captured textures.
  https://help.maxon.net/rg/en-us/Content/html/overlight.html
  https://www.maxon.net/en/product-detail/red-giant/universe/overlight
- **day-for-night -> Uni.Day For Night, Universe Color.** NOT verified as a
  Universe effect: absent from the Tools Locator. In Red Giant land
  day-for-night is a Magic Bullet Looks grade/preset technique (underexpose,
  blue/moonlight tint, protect practicals, darken sky). Kept under the
  bundle name as a dedicated night-grade tool built on that technique.
- **unmult -> Uni.Unmult, Universe Utilities.** Verified: Universe utility
  descended from Knoll Unmult (original had no controls; alpha from image on
  black, for flares/fire/smoke/water). Current Universe version adds black/
  white background presets, Invert and Tolerance. Extra matte-refinement
  controls (points, gamma, spill, edge) are our functional extension, placed
  after the original three.
  https://help.maxon.net/rg/en-us/Content/html/unmult.html
  http://www.Toolfarm.com/tutorial/toolfarm-plugin-shootout-unmult/
- **shadow -> Shadow, Red Giant Composite.** Verified VFX Suite tool.
  Maxon help "Shadow": T-bar baseline + vertical slant; Shadow Plane (Clip
  to Bounding Box, Axis Setup Bottom/Top/Left/Right/Custom, Axis Start/End,
  Slant & Height, Axis Color), Shadow Style (Shadow Source
  Alpha/Lightness/Luminance/Red/Green/Blue, Shadow Color, Add 2nd Color +
  2nd Color, Opacity, Softness, Softness Aspect default 1, Softness Type
  Simple/Mipmap/Progressive Linear default/Progressive Square, Fade
  Start/Length/Type, Scale Shadow, Offset Shadow), Shadow Bend (Enable,
  Bend Axis Center, Bend Slant & Height, Seam Style/Size/Intensity/Color),
  Shadow Blend (Gamma 0.1-10 default 1, Brightness 0-10 default 1, Random
  Seed, Fade Noise 0-10 default 1, Post Softness 0-10 default 1, Shadow
  Only, Source Opacity, Blend Mode), Displacement (map layer, channel,
  Horizontal/Vertical, Falloff, Contour Detail, Smooth, map behaviour),
  Motion Blur (shutter angle/phase/samples). It is a projected floor shadow,
  NOT a drop shadow.
  https://help.maxon.net/rg/en-us/Content/html/VFX-shadow.html
- **reflection -> Reflection, Red Giant Composite.** Verified VFX Suite
  tool, same plane/bend/blend/displacement architecture as Shadow, with
  Reflection Style Opacity/Softness/Aspect/Type, Fade Start/Length/Type
  (Linear default/Square/Inverse Square), Scale/Offset Reflection, Gamma,
  Brightness, Fade Noise, Source Opacity, Reflection Only, Blend Mode,
  displacement map (e.g. pond ripple footage) for water.
  https://help.maxon.net/rg/en-us/Content/html/Reflection.html

## Concept errors in the Claude versions

- All 8: GX-prefixed unsearchable names, sparse params/presets, empty
  preset sets (install rejection), generic ordering.
- light-leaks: wrong product concept/name entirely (no such Universe tool;
  OverLight is the overlay, HalfLight the transition).
- grid / star-field / day-for-night: presented as current Universe tools;
  Grid is legacy-removed, the other two are not Red Giant tools at all.
- shadow: described partly as a drop shadow; original is a T-bar floor-plane
  projection with slant, bend, seam and displacement - no offset drop shadow.
- unmult: only black removal; current original also inverts for white
  backgrounds and has Tolerance; no matte refinement.
- vhs: decent tape model but missing the documented control order/defaults
  and the OSD text generator (status/timecode/tape speed) that defines the
  promo look, plus Frame Style and Tape Style LUT selection.
- reflection: missing axis setup/start/end, bend+seam, softness types,
  fade types, displacement-map layer input.

## Implementation notes / honest limits

- VHS: procedural tape model (tracking band, head switching, chroma
  bleed/weave, pop lines, dropouts, wrinkle, interlace, block-glyph OSD);
  no captured analog textures or real LUTs - Tape Style is an analytic
  grade approximation.
- Grid/Star Field: analytic AA grid; layered cell-hash stars with radial
  fly-through, streaks, spikes, nebula fbm, shooting stars.
- OverLight: procedural domain-warped leak blooms at quarter res instead of
  optically captured overlays.
- Day For Night: luma/position sky mask, scotopic shift, practical-light
  protection + glow, optional stars/moon/fog; no semantic sky detection.
- Unmult: max-channel unmultiply with points/gamma/spill/edge refinement
  and matte view modes.
- Shadow/Reflection: axis-segment plane geometry in pixel space, progressive
  softness disc blur, bend seam, procedural ripple + optional displacement
  layer, contact darkening (shadow) / tint+ripple (reflection), big margin.
  Motion blur is approximated as directional blur along the slant (no
  temporal samples in AUREA shader kind).
