# Continuum + Red Giant omitted effects (2026-12-19)

Sources: Boris FX BCC Effects List (borisfx.com/documentation/continuum/
bcc-effects-list), Continuum 2021 release notes (BCC+ Cinematographer's
Toolkit categories), Maxon/Red Giant Universe/Trapcode/Magic Bullet/VFX
product pages and release coverage (Universe 6: Sketchify, ChromaTown,
Box Bokeh, Stretch; Universe 2023.1: Symbol Mapper; VFX: Real Lens
Flares). Techniques are standard (gradient/height-field relighting,
directional/spiral blur gathers, particle fields, fbm fog, channel-split
warp, symbol grids); no vendor/Shadertoy code, presets or assets copied.

## Diff
- Continuum: 300+ effects in suite; Claude cx_all had 53. Implemented 30
  well-known missing: BCC+ Night Vision, BCC+ Infrared, BCC Posterize,
  BCC Median, BCC Bump Map, BCC+ Harris Shutter, BCC+ X-Ray, BCC Motion
  Blur, BCC Spiral Blur, BCC Pyramid Blur, BCC Z Blur, BCC Color Balance,
  BCC Colorize, BCC Tritone, BCC Invert Solarize, BCC Levels Gamma,
  BCC Drop Shadow, BCC Emboss, BCC Edge Lighting, BCC Witness Protection,
  BCC 2D Particles, BCC Snow, BCC Rain, BCC DeNoise, BCC Magic Sharp,
  BCC UpRez, BCC Beauty Studio, BCC Lens Correction, BCC+ Fog, BCC+ Frost.
- Red Giant: Claude gx_all had 72. Implemented 30 missing: Uni.Sketchify,
  Uni.ChromaTown, Uni.Box Bokeh, Uni.Stretch, Uni.Symbol Mapper,
  Uni.Electrify, Uni.Line, Uni.RGB Separation, Uni.Hacker Text, Uni.Bokeh,
  Uni.Chromatic Aberration, Uni.Cube Transition, Uni.Dolly Zoom,
  Uni.Film Frame, Uni.Lomo, Uni.MisFire, Uni.Neon, Uni.Noir Moderne,
  Uni.Text Tile, Uni.Whip, Real Lens Flares, Uni.Analog, Uni.Aura,
  Uni.Carousel, Uni.Channel Blur, Uni.Halation, Uni.HUD Components,
  Uni.Lower Thirds, Uni.Spotlight, Uni.Turbulence.
- Duplicate-name check against plugins/ + all claude-src: none
  (generator asserts).

## Skipped (documented, for later waves)
Continuum remaining ~220: 3D Objects (Extruded Text/EPS, Title Studio),
Particle Illusion, Beat Reactor, Mocha-tracked/keying (Primatte Studio,
Chroma Key), time/retime (Optical Flow, Velocity Remap), transitions
library, BCC+ Grads & Tints remainder, Textures generators, Match Move.
Red Giant remaining: Trapcode Sound Keys (audio), Magic Bullet remainder,
Universe generators/transitions remainder, PluralEyes (sync, not shader).

## Honest approximations
DeNoise/UpRez/Beauty Studio: no ML/face detection, edge-aware shader.
Z Blur/Box Bokeh/Bokeh: luma pseudo-depth, no Z pass. Real Lens Flares:
procedural, no optical model. Transitions: single-layer warp look,
Progress-driven, no second clip. Witness Protection: whole-layer
pixelate (region via amount/mix), no tracked mask.
