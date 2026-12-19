# Claude cx_all (BorisFX Continuum) rebuild — research notes

53 plugins rebuilt in place in `claude-src/cx_all/` by
`tools/batches/claude_cx.py` (source of truth). Independent implementations,
own maths/presets; no vendor or Shadertoy code copied.

## Sources consulted

- Boris FX BCC effects list (names + categories):
  https://borisfx.com/documentation/continuum/bcc-effects-list/
- BCC Film Grain docs (Monochromatic, Red/Green/Blue Amount + Size, Blur
  Quality Pyramid..Gaussian Highest, Random Seed, Auto Animate, Compare Mode):
  https://borisfx.com/documentation/continuum/bcc-film-grain/
- BCC Film Damage docs/tutorial (Color/Flicker/Shake groups, Edge Type
  Mirror/Black/Smear/Transparent, scratches/hair/dirt, BCC Film Style):
  https://borisfx.com/blog/film-damage-effect-tutorial-a-step-by-step-guide/
- BCC Damaged TV Dissolve docs (Layer to Reveal, Animation/Percent Done,
  Image Roll, Damage group: Edge Distortion, Static, Degraded Color,
  Interference; Chromatic Aberration and Scanline groups):
  https://borisfx.com/documentation/continuum/bcc-damaged-tv-dissolve/
- BCC Glare docs (Glare Threshold/Brightness/Scale/Scale Aspect/Angle/Ray
  Color/Ray Shape Taper|Straight/Ray Width/Height/Counts/Scale Variance/
  Color Variance, Ring On/Scale/Saturation/Intensity, Preserve Alpha,
  Mix with Original): https://borisfx.com/documentation/continuum/bcc-glare/
- BCC Rays Puffy docs (Light Source, Intensity, Ray Length, Ray Style
  Detailed|Fat, Look, Custom Look: Extend/Contract Rays, Holdout Radius,
  Color Colorize|Image|Light Matte; Composite: Source/Light Threshold,
  Source/Light Opacity, soften 1-2-1/2-3-2/1-1-1, Light From channel):
  https://borisfx.com/documentation/continuum/bcc-rays-puffy/
- BCC+ Lens Flare docs (element model: hot spot, ghosts, halo/ring, streaks,
  iris/polygon; Blend Add/Screen) — name kept as "BCC Lens Flare" for search:
  https://borisfx.com/documentation/continuum/bcc-lens-flare/
- BCC Charcoal Sketch docs (Temporal Smoothing, Soften, Line Style
  Light/Medium/Heavy, Line Threshold/Width; Advanced: Boost Contrast,
  Soften Max Deviation/Iterations, Sensitivity; Lines: Thicken, Blur,
  Median, Contract/Expand, FG/BG Opacity+Color, Reverse Colors, Apply Mode):
  https://borisfx.com/documentation/continuum/bcc-charcoal-sketch/
- BCC Cartooner / painterly family notes (Cartoon Look lines + contouring
  groups, Pencil Sketch line threshold, Water Color wash, Halftone type):
  https://borisfx.com/documentation/continuum/bcc-cartooner/

Techniques (own implementations): multi-scale bright-pass glow pyramid,
golden-angle disc/bilateral gathers, scatter bokeh with shaped aperture,
radial occlusion-style ray march toward light source, star streak axis
gathers, Sobel edge + threshold ink lines, CMYK dot screens with classic
15/75/0/45 angles, dye-transfer two/three-strip models, separable Gaussian,
FBM domain-warp turbulence, SDF rounded-rect/segment distance fields.

## Gaps found in Claude's version (fixed)

- Invented "CX ..." names unsearchable in AE terms -> renamed to original
  "BCC ..." names (incl. BCC Cross Glitch for glitch-transition,
  BCC Film Grunge for grunge, BCC Fisheye, BCC Water Color,
  BCC Tilt-Shift, BCC Glow Alpha Edge). IDs moved from `community.cxfx.*`
  to `community.borisfx-continuum.<slug>` (prefix was misleading).
  Categories CX * -> real BCC categories (Film Style 10, Transitions 11,
  Lights 14, Warp 6, Art Looks 5, Blur & Sharpen 6, Lens 1).
- Sparse params (Bleach Bypass 5, Glow Alpha Edge 6, Light Wrap 9,
  Fish Eye 10, Radial Blur 10, Unsharp Mask 10, Prism 11) and bloated
  unusable ones (Light Leaks was in another bundle; here Grunge 97,
  Lens Flare 90) -> all 50-56 functional params, original controls first
  in documented order, BCC common controls (Compare Mode, Edge Mode,
  Quality, Random Seed, Auto Animate) after core, generic finishing last
  with neutral defaults.
- Presets 2-5 per effect, some empty `set:{}` (app rejects at install)
  -> 14 presets each, all non-empty, Default lists every default.
- Absurd pass counts (Glare/Glint 30 passes, Blur Dissolve 28, Glow 18,
  Film Glow 18, Light Wrap 15, Tilt-Shift 15, Gaussian Blur 14) ->
  1 pass each except BCC Gaussian Blur (true separable 2-pass).
  Stale pass files and bundled blue-noise textures removed.
- Laser Beam was kind shader3d -> plain shader (2D beam SDF; no 3D needed).
- Transitions had no reveal-layer concept -> layerImage "Layer to Reveal"
  (BCC transition convention), Percent Done default 50 so the effect is
  visible immediately; without a reveal layer a graded copy of the source
  is used so defaults still show the transition.
- Defaults now show the promo look immediately (e.g. Damaged TV signal
  damage on, Film Grain per-channel amounts, Rays from image channel,
  Cartoon Look lines+contouring on).

## Validation

- Generator asserts: 50-65 params, unique ids, 14 presets, non-empty sets,
  preset keys exist, description <=512/lang, category <=32, no unused params.
- `tools/pack_plugin.py --check`: 53/53 ok.
- GLSL stub compile (`node /tmp/glslwasm/check.mjs claude-src/cx_all/*`):
  54/54 passes, 0 failures.
- No main.js (all shader kind), so no node --check needed.
- Preset values audited in-range; no stale files left in slug dirs.

## Limitations (honest)

- No device render test; default intensities are reasoned, not eyeballed
  on the AUREA app. Heavy effects (Rays with soften = 3 ray marches,
  Glare/Glint star axes, Lens Blur/Tilt-Shift 48-64 tap bokeh) may be
  slow at full res on mobile; Quality param reduces taps.
- BCC+ successors (Bleach Bypass, Three Strip, Film Grunge, Lens Flare,
  Glare->Multi-Star, Film Grain->Grain) use the classic BCC search name
  per task instruction; FX Editor element-level flare editing, Mocha
  masks/Pixel Chooser, Beat Reactor and ML features are not reproduced.
- Damaged TV is the Film Style filter form, not the Dissolve transition
  variant. Light Wrap without a connected background layer wraps from a
  blurred copy of the source. Displacement Map without a map layer uses
  the source itself / procedural fields. Film stocks/dyes are original
  parametric looks, not measured profiles. Error-diffusion-style and
  true temporal accumulation effects are approximated per-frame.
