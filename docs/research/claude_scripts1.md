# Claude scripts1 rebuild (Animation/Workflow/Media, 34)

Research: vendor/aescripts listings and roundups for original names and
workflows (AutoSway puppet-pin sway, Limber IK/FK/FreeK, Joysticks 'n Sliders
pose rigging, ChronoKeys keyframe-to-layer sync, Flow easing curves,
kbar/MoBar/Motion Tools Pro customizable toolbars, Align Pro, Dupli-Kit
pattern duplication, MoveAnchorPoint 4, Reach Pro search launcher, Motion Bro
preset/transition library, Overlord design-to-AE bridge, Cyclops guides,
Rapid Reel Composer marker-based clip splitting, waifu2x style/noise/scale/TTA
controls, TheAnimeScripter restore/interpolate/upscale stages). No original
code, presets or assets copied; shader maths written from scratch.

## Panels (26)
Existing UI/JS was already wired (main section first, handlers present,
clear no-comp/no-selection errors via shared library). Fixed what was broken:
- category added to all 26 (was missing on every panel), <=32 chars
- descriptions trimmed to <=512 chars per language (most were 490-660)
- version 1.0.0 -> 2.0.0
- name fix: SwissKnife -> Swiss Knife (searchable original spacing)
- handler audit: every onClick/onChange/onSelect/onOpen exists in main.js

## Shaders (8) — rewritten cores, 50-54 params, 14 presets, finishing last
- AutoSway (24->50): bend/swing/wave/hang modes, base side, lag, gusts,
  turbulence, virtual pins, loop period, motion-blur taps, axis guide.
- JerryFlow 2 (16->52): progress/auto modes, 7 easings, zoom/spin/slide blur
  taps, flash, RGB split, shake, hold ends.
- Limber (37->54): two-bone IK with soft-IK + auto-stretch, FK blend, curved
  segments (bezier polyline distance), sleeve/two-tone/shade/extremity,
  rig guides.
- Smart Patterns (23->50, empty preset fixed): 12 pattern kinds incl.
  hexagons/halftone/brick, scroll/rotation/pulse, second layer, mask mode.
- Motion Bro Transitions (24->50, 30 presets -> 14): 16 transition types,
  incoming layerImage blending, wipe/ink/tile masks, edge glow, flash.
- TheAnimeScripter (15->53, empty preset fixed): stage/model selectors plus
  edge-aware bilateral restore (denoise/deblock/deband/line/detail/halo),
  split/difference/edge views. Honest: no AI model, shader approximation.
- Uwu2x (7->52, empty preset fixed): waifu2x-style/noise-level/scale/TTA
  controls over the same restore core. Honest: no AI model.
- Soft Body 2 (61 params, core kept): empty preset fixed, presets rebuilt
  to 14 non-empty, description trimmed, version bump. Compute sim untouched.

## Validation
- pack_plugin.py --check: 34/34 ok
- GLSL stub compile: 7/7 rewritten passes + Soft Body main pass ok
  (compute .comp sim passes not covered by the fragment stub)
- node --check main.js: 26/26 ok
- audit script: category/description/version, params 50-65, presets 14
  non-empty, no unused shader params, panel handlers all present

## Limitations
- No device render test; defaults are analytic promo approximations.
- Anime/Uwu2x are not neural upscalers; interpolation is approximated.
- Panels depend on AUREA script API surface already used by Claude's JS
  (no hotkeys/filesystem/encoder); errors surface via alert/toast.
- Generator: tools/batches/claude_scripts1.py (source of truth; rerunning
  regenerates shaders and re-applies panel fixes idempotently).
