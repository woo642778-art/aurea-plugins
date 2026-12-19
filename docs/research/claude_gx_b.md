# Claude GX group B research (Magic Bullet color + VFX tools)

Date: 2026-12-19. Own maths/presets throughout; no original code, presets,
LUTs, measured stock data or assets copied. Techniques only.

## Name verification

Marketing names carry suite prefixes ("Magic Bullet Looks/Colorista/Cosmo/
Mojo/Denoiser/Film/Renoiser", "VFX Supercomp/Spot Clone Tracker"), while
Maxon help pages title the tools plainly (Looks tool pages, "Spot Clone
Tracker", "Supercomp", "Magic Bullet Cosmo II/Mojo II" overviews listing
plain control names). Kept the plain AE search names assigned for this
group — Looks, Colorista, Cosmo, Mojo, Denoiser, Film, Renoiser,
Supercomp, Primatte Keyer, Spot Clone Tracker, King Pin Tracker, Lens
Distortion Matcher — with suite in the category (Magic Bullet Color /
Red Giant Composite/Keying/Utility/Distort). No "GX" prefix. Note: some
retail listings use "VFX Supercomp" / "VFX Spot Clone Tracker"; if the
parent wants the VFX prefix for search parity it is a one-line rename in
the generator, but plain names match the help-doc titles.

## Sources

- Maxon color grading overview: https://www.maxon.net/en/solutions/color-grading
- Maxon compositing overview: https://www.maxon.net/en/solutions/compositing
- Looks color-correction tools (Colorista wheels = lift/gamma/gain, Pop
  -100..100, Mojo II tint/punch/bleach/fade/blue squeeze/skin squeeze):
  https://help.maxon.net/rg/en-us/Content/html/12-MBL-matte-tools.html
- Looks film tools (Film Negative stock/temp/tint/exposure/contrast/
  saturation/vintage-modern/grain/strength, Halation amount/size):
  https://help.maxon.net/rg/en-us/Content/html/13-MBL-film-tools.html
- Cosmo II overview (Show Selection, Skin Sample, Selection Offset/
  Tolerance, Skin Smooth, Preserve Detail/Contrast, Sharpen Texture,
  Restore Noise, Auto Color Correct, Skin Yellow/Pink, Skin Color Unify,
  Strength): https://help.maxon.net/rg/en-us/Content/html/03-Cosmo-overview.html
- Mojo II overview (My Footage Is, Mojo, Mojo Tint, Punch It, Bleach It,
  Fade It, Blue Squeeze, Skin Squeeze, Corrections exposure/cool-warm/
  green-magenta/skin yellow-pink, Show Skin Overlay, Strength):
  https://help.maxon.net/rg/en-us/Content/html/03-Mojo-overview.html
- Denoiser III overview (Reduce Noise, Smooth Colors, Preserve Details,
  Sharpen Amount/Radius — five sliders, per-frame noise profile):
  https://help.maxon.net/rg/en-us/Content/html/03-Denoiser-overview.html
- Renoiser overview (Sharpen, Sharpen Edges Only, Grain Amount/Preset/
  Size/Texture/Log Grain/Monochrome, per-channel amounts, tonal-range
  Highlight/Midtone/Shadow; rebuilds image from virtual grain):
  https://help.maxon.net/rg/en-us/Content/html/03-Renoiser-overview.html
- Colorista slider controls (Strength, Temperature/Tint/Exposure/
  Contrast, Highlight Boost, Saturation/Hue, HSL, Saturation EQ,
  Structure & Lighting highlight regions, Vignette):
  https://help.maxon.net/rg/en-us/Content/html/04-Colorista-slider-controls.html
- Supercomp layer effects (Blur Behind, Color Correction Match
  Background with black/white point %, Core Matte density/soften/grow,
  light wrap Diffusion vs Encroachment, reverse wrap, haze, edge
  erode/blend, grain management, heat blur, optical glow):
  https://help.maxon.net/rg/en-us/Content/html/06-Supercomp_layer-effects.html
- Spot Clone Tracker (Clone From + Spot reticles, inner zone + dashed
  feather ring, colour-matched clone, methods Clone/Repair/Texture
  Repair/Texture Clone/Fill/Custom, My Footage Is Video/Log/Linear):
  https://help.maxon.net/rg/en-us/Content/html/Spot-Clone.html
- Suite listings (Magic Bullet = Looks/Colorista/Denoiser/Mojo/Cosmo/
  Renoiser/Film; Film = 22 negative + 4 print stocks, grain, vignette;
  VFX suite tool list, King Pin planar pinning, Lens Distortion Matcher
  undistort/match for wide/GoPro/fisheye):
  https://www.bhphotovideo.com/c/product/1300889-REG/red_giant_mbt_suite_d_magic_bullet_suite_13.html
  https://www.bhphotovideo.com/c/product/1506300-REG/red_giant_vfx_suite_f_vfx_suite.html/overview
  https://www.bhphotovideo.com/c/product/1506302-REG/red_giant_vfx_supercomp_f_vfx_supercomp.html
- Primatte (Auto Compute, Adjust Light, Smart Sample, Clean BG/FG,
  hybrid/core matte, speck/hole, de-artifacting, spill sponge/killer,
  restore detail, light wrap, colour matcher):
  https://www.bhphotovideo.com/c/product/565071-REG/Red_Giant_PRIMK_PRO_D_Primatte_Keyer_v4_0_Software.html

## Concept errors / quality gaps in the Claude versions fixed here

- All: invented "GX ..." names (unsearchable), several with 0 presets
  (spot-clone, king-pin) or 4-6 sparse presets, most far under the
  50-65 param bar (cosmo 18, mojo 15, denoise 13, film-stock 16,
  grain-lab 20, primatte 19, king-pin 8, lens 8).
- looks-lab: 74 params / 40 presets but clutter-first flat chain; rebuilt
  as tool-chain order (style, subject, wheels, lens, camera, post) with
  promo default (teal shadows, warm highlights, diffusion, vignette).
- color-pro: 95 params (bloat, hard to use); rebuilt to 64 with original
  order first (strength/exposure/temp/tint/contrast, wheels, HSL, key,
  structure/pop/vignette) and a working HSL qualifier key.
- cosmo: generic smoothing; rebuilt around documented Skin Sample +
  Selection Offset/Tolerance, frequency separation, preserve detail/
  contrast, shine/blemish/wrinkle, colour unify. Colour-keyed only.
- mojo: mostly right control names but thin; added hue separation toward
  teal/orange, blue/skin squeeze, skin protection, footage-type curves.
- denoise: claimed temporal without a real history path; now uses
  `uses:["history"]` + `aurea_history` with a 3x3 block motion search
  and motion gate, plus multi-scale band shrinkage and bilateral pass.
- film-stock: generic stocks; now negative+print stock pairing,
  push/pull, vintage/modern, halation colour, gate weave, flicker.
  Stocks are own parameterisations, not measured data.
- grain-lab: overlay-style grain; now grain displaces sampling
  (texture rebuild), clumping, log grain, tonal response, adaptive
  edge-only sharpen before grain, per documented Renoiser controls.
- supercomp: 34 params, background handling thin; now light wrap
  (Diffusion/Encroachment), reverse wrap, edge erode/blend, core matte,
  black/white-point + colour match to background layerImage, haze/fog,
  glow, diffusion, heat blur, contact shadow, grain match. Limit: one
  foreground + one background, not the original multi-layer stack.
- primatte-keyer: basic chroma distance; now auto screen estimate from
  frame corners, clean BG/FG, core matte, speck/hole, de-artifact,
  adjust-light evening, four spill methods, light wrap, shadow keep.
- spot-clone: 0 presets, spots only; now documented cleanup methods,
  clone-from offset/rotate/scale per spot (4 spots), colour match,
  texture blend, overlay. Honest limit: no tracking.
- king-pin: 8 params, plain corner pin; now mesh subdivision/bulge,
  motion-blur feel, colour/haze/light-wrap/grain match, contact shadow,
  insert layerImage. Honest limit: no planar tracking.
- lens-distortion-matcher: 8 params; now k1/k2/k3 + tangential, optical
  centre/shift, anamorphic squeeze, focal/sensor scaling, CA correction,
  vignette correction, match/redistort modes, grid check. Manual
  coefficients; no automatic lens detection.

## Implementation notes

- Generator: tools/batches/claude_gx_b.py (imports claude_gx_common).
  Original controls first, FINISH last; 51-64 params, 14 presets each
  (Default + 13 variants), promo defaults.
- Multi-pass blur/energy passes at scale 0.25/0.5 where the effect needs
  them (Looks, Colorista, Cosmo, Denoiser, Film, Renoiser, Supercomp,
  Primatte, King Pin); Mojo, Spot Clone, Lens are single-pass.
- History sampler confirmed as `aurea_history` with `uses:["history"]`
  (see tools/batches/ob_part_a.py, vimager.py and the GLSL check stub).
- Param-id macro collisions: GLSL params are macros, so helper argument
  names must not equal param ids (tint/contrast/toe/shoulder/hueShift/
  method/opacity...). Local helpers use q_-prefixed argument names.
  `texture` is a reserved param id (Renoiser uses `grainTexture`).
- Validation: pack_plugin --check OK for all 12; GLSL compile 21/21
  passes, 0 failures.
