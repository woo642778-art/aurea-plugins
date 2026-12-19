# Claude GX group C research (2026-12-19)

Sources consulted (technique/control reference only, no code copied):
- Maxon Universe tools locator: https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
- Maxon Point Zoom: https://help.maxon.net/rg/en-us/Content/html/point-zoom.html
- Maxon Prism Displacement: https://help.maxon.net/rg/en-us/Content/html/Distortions_prism-displacement.html
- Maxon Chromatic Displacement: https://help.maxon.net/rg/en-us/Content/html/01-chromatic-displacement.html
- Maxon Fisheye Fixer: https://help.maxon.net/rg/en-us/Content/html/Utilities_fisheye-fixer.html
- Maxon Camera Shake Transition (control vocabulary): https://help.maxon.net/rg/en-us/Content/html/Transitions_camera-shake-transition.html
- Adobe Blur & Sharpen (Bilateral/Camera Lens): https://helpx-origin-ew1.aws116.adobeitc.com/uk/after-effects/using/blur-sharpen-effects.html
- Adobe Distort (Wave Warp/Mirror): https://helpx.adobe.com/cz/after-effects/using/distort-effects.html
- Adobe CC Kaleida: https://blog.adobe.com/en/publish/2019/08/30/create-beautiful-kaleidoscope-patterns-with-after-effects

## Name verification / corrections
- Current Universe locator lists Point Zoom (Blurs and Glows), Camera Shake
  (Utilities), Prism Displacement (Distortions), Fisheye Fixer (Utilities).
  AE prefix is lowercase `uni.` per Maxon plugin overview.
- `prism` slug: real name is **uni.Prism Displacement**, not "Uni.Prism".
  Core is luminance/alpha-map glass refraction with per-channel refraction,
  map levels and lighting — not a generic kaleidoscope (facets kept only as
  an extra section).
- `lens-distort` slug: real Universe tool is **uni.Fisheye Fixer**
  (Utilities), a correction tool (Lens Angle Narrow/Medium/Wide/Superview +
  Fine Tune), not a creative "Lens Distort". Rebuilt as correction-first
  with negative amount adding barrel/fisheye, category Universe Utilities.
- Bilateral Blur, Camera (Lens) Blur, Directional Blur, Radial Blur,
  Kaleidoscope (CC Kaleida), Mirror, Wave Warp are NOT in the current
  Universe locator; they are AE-native effect names (legacy Universe had
  e.g. Radial Blur / Fish Eye Distortion). Kept the assigned `uni.` search
  names + categories for this bundle, but matched AE-native control
  vocabulary/order (Radius/Threshold/Colorize; iris shape/roundness/aspect/
  rotation/diffraction fringe, blur-map focal distance, highlight gain/
  threshold/saturation; Wave Type/Height/Width/Direction/Speed/Pinning/
  Phase; CC Kaleida Center/Size/Mirroring/Rotation/Floating Center;
  Mirror Reflection Center/Angle).
- Chromatic Displacement is Red Giant VFX Suite (plain name, no uni.):
  Displacement layer, Map Behavior (Center/Stretch/Tile), Layer Alpha
  (Use/Ignore/Cut Out), Soften Displacement Layer, Uniform Displacement,
  Displace X/Y, Displace Spread, Spread Chroma, Chroma Tint, Spread
  Quality. Height-map gradient (organic), not AE Displacement Map value
  offset — Claude's version had map channel/midpoint value-offset thinking.
- Point Zoom is a glow/zoom-ray tool: Position, Length, Blend with
  Original, Blend Mode, mask section — rays converge on the point.
- Camera Shake (Utility): handheld/shakycam presets, frequency, scale/
  crop to hide edges, shake + crop sections; transition sibling adds
  Amplitude X/Y, Dampening, Position Random, Rotation, RGB Separation,
  Motion Blur Shutter, Random Seed.

## Claude concept errors found
- All: GX prefix names (unsearchable), 4-14 params, 3-6 presets, sparse.
- bilateral-blur: only radius/tolerance/iterations/mode/mix; no Colorize,
  detail/cartoon flatten, protections.
- camera-blur: 26 passes yet no depth/focus region, no roundness/fringe
  behaviour tied to iris; highlight controls present but no focal distance.
- directional-blur: 5 params, no falloff/center protection/bias.
- point-zoom: close in spirit but no mask, inner clear zone, ray decay
  shaping beyond one knob.
- radial-blur: type/center/amount/mix only; no inner/outer falloff.
- camera-shake: reasonable list but single-pass no shutter trajectory
  sampling distinction, no drift/breathe/rolling shutter, style vague.
- chromatic-displacement: value-offset displacement (AE style) instead of
  height-gradient; missing Spread Chroma/Tint/Quality, map behavior/alpha.
- kaleidoscope: generic segments; missing CC Kaleida tile/mirroring modes.
- lens-distort: invented creative distort; original is Fisheye Fixer
  correction with lens-angle presets.
- mirror: mode/center/angle/offset only; no seam blend/gap/quad detail.
- prism: generic center/amount prism; original is map-driven refraction
  with lighting and per-channel settings.
- wave-warp: decent list but no pinning/antialiasing/propagation; height/
  width semantics muddled.

## Implementation notes / honest limits
- Bokeh is a variable-radius gather (not true scatter), so bright discs
  behind sharp foregrounds are approximated.
- Displacement uses height gradients of source/map layer; no true 3D
  refraction or occlusion.
- Shake motion blur samples the analytic trajectory within one frame;
  no inter-frame history.
- Fisheye correction is a polynomial/equidistant model, not a calibrated
  GoPro profile.
