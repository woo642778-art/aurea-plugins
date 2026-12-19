# Small missing B — ProductionCrate LaForge / RE:VisionFX / Video Copilot audit

Date: 2026-12-19. Generator: `tools/batches/small_missing_b.py`
(regenerates only the 22 slugs below into `claude-src/small_missing/`).
Existing `lx_all` / `rx_all` / `vx_all` slugs were not touched.

## Sources

- ProductionCrate plugin suite (40 plugins, formerly LaForge Suite), full
  table with one-line descriptions: https://www.productioncrate.com/plugins
- RE:Vision Effects Effections for After Effects (current product table):
  https://revisionfx.com/products/effections/after-effects/
- REZup features (AI upscale, sharpness/contrast/noise controls):
  https://revisionfx.com/products/rezup/after-effects/
- VFR2CFR (variable frame rate handling):
  https://revisionfx.com/products/vfr2cfr_variable_frame_rate/
- RE:Flexor (Cut Morph 1-input / View Morph 2-input, spin/streak/swirl):
  https://www.motionmedia.com/mm-blog/reflexor-after-effects-frame-interpolation
- Video Copilot free plug-ins roundup (ORB, VC Reflect, Glass Eyes controls):
  https://www.toolfarm.com/news/freebies_video_copilot_freeafter_effects_plug_ins_templates_roundup/
- Video Copilot compatibility list (plug-in roster):
  https://www.videocopilot.net/support/category/compatibility
- VC Reflect control names seen in tutorials (Floor Position, Reflection
  Angle 180, Reflection Distance %, Reflection Falloff 0.30) — mirrored as
  the first controls/defaults of `vc-reflect`.

Techniques are standard (domain-warped fbm, Bayer/blue-noise dither, radial
occlusion godrays, Lucas–Kanade flow vs history frame, equirect sphere
mapping, mirrored floor reflection); all maths written from scratch, no
Shadertoy/vendor code, presets or assets copied.

## ProductionCrate LaForge (lx_all: 29 existing)

Vendor list (37 AE effects + apps): ASCII, Crates 3D Displace, Crates
Aurora, Crates Black Hole, Crates Camera Shake, Crates Chromatic
Aberration, Color Warp, CRT Factory, Cubic Fractal, Dither Works, Doodle
Outline, Easy Glow, Easy Godrays, Edge Blur, Crates Film Grade, Crates
Final Grain, Crates Glass, Crates Halation, Halftone, Height Relight,
HyperGlitch, Kaleidoscoper, Crates Lens Fog, Crates Light Wrap, Long
Gradient, Long Shadow, Crates Object Glow, Perfect Screen, Crates
Pixelate, Crates Rain, Crates Rec Overlay, Retro Film Essentials, Crates
Ring Bokeh, Crates Star Flare, Unmult, Crates Vibrance, Crates VHS Master.
Apps/tools: Portal, Crates Video Upscaler (standalone), RenderCrate,
SoundsCrate, FootageCrate/RenderCrate Blender.

Already covered (incl. renamed): crates-crt ≈ CRT Factory,
crates-lightray ≈ godrays concept (but not the searchable name),
crates-fidelityfx-upscale ≈ upscaler concept, plus legacy
crates-distortion / crates-glow not in the current vendor table.

Implemented (13): `color-warp`, `dither-works`, `doodle-outline`,
`easy-godrays`, `edge-blur`, `crates-film-grade`, `crates-halation`,
`kaleidoscoper`, `crates-lens-fog`, `crates-object-glow`,
`perfect-screen`, `retro-film-essentials`, `crates-vibrance`.

Skipped: Portal / RenderCrate / SoundsCrate / Blender tools (asset
browsers/installers, no shader equivalent); Crates Video Upscaler
(standalone AI app; upscale concept already covered by
crates-fidelityfx-upscale and now REZup).

## RE:VisionFX (rx_all: 14 existing)

Current Effections list: DEFlicker, DE:Noise, FieldsKit, ReelSmart Motion
Blur, RE:Flex, RE:Flexor, RE:Fill, RE:Grade, RE:Lens, RE:Match, RE:Map,
SmoothKit, Twixtor, Video Gogh, REZup, VFR2CFR. Legacy PV Feather and
Shade/Shape also already exist in rx_all.

Name audit: `rx_all/motion-blur` is named "RX Motion Blur" (description
cites ReelSmart Motion Blur) and `rx_all/retime` is "RX Retime"
(description cites Twixtor) — the searchable original names were missing,
so both were implemented under their original names as new slugs without
touching the existing ones. "RE:Timer" is not a current RE:Vision product
(not in the Effections table); Twixtor is the current retiming tool.

Implemented (6): `twixtor`, `reelsmart-motion-blur`, `re-grade`, `rezup`,
`re-flexor`, `vfr2cfr`. The four time tools use `uses:["history"]`.

Honest approximations: Twixtor / ReelSmart Motion Blur / RE:Flexor /
VFR2CFR use single-previous-frame Lucas–Kanade flow + warp/blend, not
RE:Vision's multi-frame tracking; they need sequential playback and will
artefact on large/occluding motion. RE:Flexor has no face tracking or true
second input (history frame stands in for the other view). VFR2CFR cannot
read source timestamps in AUREA, so phase/cadence are user-set. REZup is
edge-directed sharpening/detail synthesis, not the vendor's ML models.
All descriptions state the approximation.

Skipped: none of the current AE list remain unimplemented.

## Video Copilot (vx_all: 7 existing)

Plug-in roster: Color Vibrance, Element 3D, Heat Distortion, Optical
Flares, Saber, Twitch, Pro Shaders (material library), ORB, VC Reflect,
Glass Eyes, Sure Target 2, FXConsole. BackLight is an HDRI library.

Implemented (3): `orb` (layer as equirect surface map; no AE lights —
built-in light controls instead), `vc-reflect`, `glass-eyes` (no motion
tracking; position/look are manual controls).

Skipped: Sure Target 2 (AE camera-target controller; AUREA shader has no
camera API — script/panel territory, not a shader), FXConsole (effects
search panel; already exists as `plugins/fxconsole`), BackLight /
Pro Shaders asset libraries (pro-shaders already approximated in vx_all).

## Validation

- `python3 tools/batches/small_missing_b.py` — 22 plugins, 50–58 params,
  14 presets each (Default lists all defaults, all sets non-empty).
- `python3 tools/pack_plugin.py --check claude-src/small_missing/<slug>`
  — 22/22 ok.
- `node /tmp/glslwasm/check.mjs claude-src/small_missing/<slug>...`
  — compiled 22/22 passes, 0 failures.
- No name/id collisions with existing `claude-src/*/*` or `plugins/*`.
- Loops ≤64 taps, offset samples via `textureLod`, shared.glsl prepended,
  original/core controls first, finishing sections last.
