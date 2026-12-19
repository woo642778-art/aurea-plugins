# Suites Claude omitted — DigiEffects / Ignite Pro / OLM / Omino

Date: 2026-12-19. Generator: `tools/batches/suites_missing.py`
(aggregates `suites_digieffects.py`, `suites_ignite.py`, `suites_olm.py`,
`suites_omino.py`, shared plumbing `suites_common.py`).
Output: `claude-src/suites_missing/<slug>/` — **47 plugins**, 51–64 params,
14 presets each (Default lists all defaults, non-empty), original AE names,
original controls first, promo defaults, finishing sections last.
Validation: `pack_plugin.py --check` 47/47, GLSL stub compile 47/47 passes.
No name/id overlap with `docs/claude-catalog.json` or `plugins/`.
No original code/presets/assets copied; techniques reimplemented from
descriptions and general knowledge.

## Absence check / hx_all identity

`docs/claude-catalog.json` (23 bundles, 478 plugins) contains no
DigiEffects, HitFilm/Ignite, OLM or Omino effects. `claude-src/hx_all`
(18) is **Boris FX Silhouette** nodes (descriptions say so, e.g. HX Glow =
Silhouette "Glow"), not HitFilm — so Ignite Pro does not duplicate it.

## DigiEffects (14 implemented)

Suites: Delirium (44–45 plugins: Phenomena 11, Color 11, Distort 11,
Mood 6, Composite 5), Damage (7), Buena Depth Cue (6).
Sources: AWN / ProVideo Coalition / CGW release coverage of Delirium,
Damage, Buena Depth Cue v2.5; digieffects.com product pages.

Implemented — Damage (all 7): Aged Film, Artifact, Blockade,
Destabilizer, Interference, Overexpose, Skew.
Delirium Phenomena (7 of 11): Electrical Arcs, Fairy Dust, Fire,
Fog Factory, Rainfall, Snowstorm, Sparks.

Skipped: Bubbles, Fireworks, Muzzle Flash, Smoke (Phenomena remainder);
Delirium Color (Channel Noise/Offset/Range, Color Fill, Color Space,
Colorize, Edgex, Gradient Designer, Grayscaler, Multi-Gradient,
Solarize), Distort (Crazy Stripes, Crystallizer, Hyper Harmonizer,
Newsprint, Nexus, Perspectron, Schematic Grids, Stargate, Vangoughist,
Visual Harmonizer, Wave Displace), Mood (Channel Lighting, Glow,
Glower, Lightwrap, NightBloom, Specular Lighting), Composite
(Alpha Tool, Channel Composite/Viewer, Color Composite, Composite);
Buena Depth Cue (Depth, Falloff Lighting, Atmosphere, Rack Focus,
Camera Mapper, Flipside — comp/layer-depth based, poor shader fit).
Reason: scope — signature/well-known feasible effects first; generic
color/composite utilities overlap existing bundles.

## HitFilm Ignite Pro (14 implemented)

Ignite Pro: ~180 plugins, 173 usable in AE (ProVideo Coalition review;
B&H listing of 147-plugin Ignite with category lists: Blurs, Channel,
Color Correction/Grading, Stylize, Temporal, Distort, Generate,
Gradients & Fills, Grunge, Scene, Keying, Lights & Flares, Matte
Enhancement, Particles & Simulation, Video Clean-Up, Warp, 360°).
Standouts named in reviews: Rain on Glass, Heat Distortion, 3D
Extrusion, Shake, Lightswords, Atomic Particles, Shatter, Neon Path,
Chroma Key, lens flares.

Implemented (signature, feasible): Rain on Glass, Heat Distortion,
Lightsword, Atomic Particles, Gleam, Light Rays, Neon Path,
Chromenator, Insect Vision, Three Strip Color, Pro Skin Retouch,
Blood Spray, Gunfire, Shatter. Particle/3D originals are honest
shader approximations (grid-cell particles, no simulation state).

Skipped: the remaining ~159 (generic blurs/keys/grades duplicate other
bundles; 360° set, 3D Extrusion, Puppet, text crawls, LUT, audio
spectrum/waveform need host features AUREA shaders lack; muzzle-flash
library, Lightsword variants, transitions).

## OLM OpenTools (11 implemented — complete known AE set)

OLM Digital R&D free anime-compositing plugins, category "OLM Plug-ins".
Sources: CG Channel release notes (Blur/Radial/Directional/KiraKira),
OLM OpenTools listings. Implemented all 11: OLM Blur, OLM
DirectionalBlur, OLM RadialBlur, OLM Color Key, OLM Color Keep,
Distance Gradation, OLM Smoother v2, OLM Toon Dilate, OLM Kira Kira,
OLM Anti Anti Alias, OLM UV Map. (OLM Keylight is Nuke-side; OLM Wiggle
seen in tutorials but not in the OpenTools list — skipped.)
Originals are minimal (few controls); original controls come first,
pro extensions after. Note param id `distance` is GLSL-reserved, so
Distance Gradation uses `gradDistance`.

## Omino Suite (8 implemented)

David Van Brink's experimental suite. Known AE set: Color Extract,
Diffusion, Halftone, Kaleidoscope, Snake, Sphere Map, Squares
(+ test). Implemented those 7 plus Omino Glass (documented in Alight
Motion effect guide derived from Omino: bevel/refraction/light source/
roughness). Diffusion controls error across/aside + width per tutorials;
true error diffusion is sequential, so the shader approximates it with
a feedback-average + wave threshold (stated here, look matches the
famous wavy-line result). Skipped: "omino test" (not a real effect).

## Limitations

- No device render test; defaults tuned to promo descriptions.
- Particle effects (Atomic Particles, Blood Spray, Gunfire, Shatter,
  Sparks, Fairy Dust, Snow/Rain) are stateless grid particles, capped
  at 64 loop iterations/pass for mobile GPU.
- Distance Gradation approximates true distance transform with a
  64-tap disc search.
- Child subagents for this task all failed with inference 429s, so the
  parent agent implemented it directly.
