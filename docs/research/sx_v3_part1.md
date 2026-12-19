# Sapphire V3 group 1 — research / audit notes

Effects (18): S_Aurora, S_BleachBypass, S_Blur, S_BlurDirectional,
S_Cartoon, S_Caustics, S_DistortChroma, S_Clouds, S_DigitalDamage,
S_DissolveBlur, S_DissolveDistort, S_DissolveGlow, S_DissolveSpeckle,
S_Distort, S_DistortRGB, S_EdgeRays, S_Emboss, S_FilmEffect.
Generator: `tools/batches/claude_sx_v3_part1.py` (fixes + original-first
reorder + added originals, then `claude_sx_v3_common.transform()`).
Mapping: `docs/aep/sapphire_part1.json`. All maths/presets own; no original
code, presets or assets. Result: 115–140 params/effect, 14 presets,
version 5.0.0.

## Sources

Boris FX Sapphire AE documentation (control names/order/defaults/ranges/
enum options/inputs), one page per effect, accessed 2026-12-19 via web
search snippets (direct page fetch was rate-limited, HTTP 429):
https://borisfx.com/documentation/sapphire/ae/aurora/ ,
.../bleachbypass/ , .../blur/ , .../blurdirectional/ , .../cartoon/ ,
.../caustics/ , .../distortchroma/ , .../clouds/ , .../digitaldamage/ ,
.../dissolveblur/ , .../dissolvedistort/ , .../dissolveglow/ ,
.../dissolvespeckle/ , .../distort/ , .../distortrgb/ , .../edgerays/ ,
.../emboss/ , .../filmeffect/ . Cross-checked against the OFX/AVX variants
of the same pages where AE snippets were truncated, and against the prior
rebuild notes `claude_sx_part1.md` … `claude_sx_part6.md` (which had already
researched most core defaults correctly). Common Sapphire patterns verified
on multiple pages: Opacity popup = All Opaque / Normal / As Premult
(default Normal; Input Opacity same, Output Opacity = All Opaque /
Copy From Input), Mask/Matte Use = Luma / Alpha, Wrap = No / Tile /
Reflect (default Reflect), Transition Dir = Dissolve Off to Bg /
Dissolve On from Bg, Auto Trans = No/Yes popup, Dissolve Percent animated
0→100 in AE (docs range 0–1), Mocha group (Mocha Project, Blur Mocha,
Mocha Opacity, Invert Mocha, Resize Mocha/Rel X/Rel Y, Shift Mocha,
Dilate Mocha, Dilation Quality, Bypass/Show Mocha, Combine Masks
Union/Intersect/Mocha Only) before the effect controls on almost every
effect, Load/Save Preset buttons first, Show-<widget> checkboxes last.

## Units / AEP mapping conventions

Effect matchName = documented `S_<Name>` (verified, incl. S_DistortChroma
for the chromatic-aberration slug). Param matchNames are not in public
docs: sequential `<aeMatchName>-<NNNN>` over original params in AE order,
confidence low, recorded per effect in the mapping JSON. Because the Mocha
group, preset buttons and Show-widget checkboxes are omitted (no AUREA
equivalent), sequence offsets will differ from a real AEP; sample AEP
needed. Extensions (old deep/finishing sections + v3 sections) have
`aeMatchName: null`.
Scale convention: `aurea = ae * scale + offset`. Sapphire spatial widths
are relative fractions of frame width in the docs (Blur Amount 0.4, Glow
Width 0.4, Blur Lens 0.4, Rays Length 0.25); the AE slider shows them
×1000 (tutorial values Blur Lens 403, Rays Length 1000), so width params
record unit "relative width (AE slider x1000)", scale 0.001. Dissolve
Percent is AE 0–100, scale 1. Angles are degrees. Points are centred
(0,0 = frame centre, y up) in AE vs uv in AUREA: scale [0.5,-0.5],
offset [0.5,0.5] (Aurora Start [-0.7 0.4] → [0.15 0.30] etc.). Shift-type
points are centred offsets, scale [1,-1]. Amount Rel / Blur Rel are XY
ratios. Exposure params are stops; blink/frequency params Hz-ish.

## Missing original controls found (added + wired)

- S_Cartoon, S_DigitalDamage, S_FilmEffect: entire Mask input group was
  missing (Mask layer, Mask Use, Blur Mask 0.05, Invert Mask, Opacity).
  Added; mask interpolates result↔source as documented.
- S_DistortChroma: Matte group missing (Matte layer, Blur Matte,
  Invert Matte, Matte Use, Opacity). Added; matte scales warp amount.
  Steps range raised 24→32 (docs 3–100; 32-tap perf cap, loop widened).
- S_DigitalDamage: per-family Blink Freq / Always were collapsed into one
  global Blink Freq. Added Freeze Blink Freq 15, Shift/Brights/Pixelate/
  Blocks/Invert Blink Freq 10, Brights Always 0.23, Pixelate/Blocks
  Always 0.15, Invert Always 0.21 (Freeze/Shift Always 0.3 existed),
  wired through a per-family gate; global Blink Freq now scales them.
  Seed moved to its documented position after the Flow group.
- S_DissolveGlow: Affect Alpha missing. Added, wired to glow alpha.
- S_Distort / S_DistortRGB: Opacity popup missing. Added.
- Not added (no AUREA equivalent, noted in mapping): Mocha tracking group
  on all effects (v3 masking section covers the role), Load/Save Preset,
  Show-widget checkboxes, S_Aurora Path To Follow (AE path selector;
  Follow Path mode approximates with the spline), S_FilmEffect Fields
  popup (field handling), S_Blur Show Blur Amount etc.

## Problems fixed

- Invented Opacity options "Normal / Alpha Only / Color Only" (Bleach,
  Blur, BlurDirectional, Emboss) with matching invented shader semantics:
  now All Opaque / Normal / As Premult, default Normal, shader
  `p3_opacity` rewritten to documented semantics.
- Wrap/Edge Mode options relabelled to documented No / Tile / Reflect
  (plus our Extend Edge Pixels extension option, index 1 — AEP enum
  indices for Tile/Reflect therefore differ by one; flagged here).
  Mask/Matte Use keep extra Red/Green/Blue extension options after the
  documented Luma/Alpha.
- Transition Dir options were shortened ("Off to Bg"): now exact
  "Dissolve Off to Bg / Dissolve On from Bg". Auto Trans bool → No/Yes
  enum. Dissolve Percent label de-suffixed (unit in mapping).
- S_Emboss: Bumps Scale default 1.5→1 (documented), Light Dir default
  corrected to the documented [-0.5 0.361] centred vector (uv
  [0.25 0.32]), Bumps Smooth was px (1.5) → relative (0.025, docs
  default 0; promo smoothing kept), Blur Matte px→relative. Preset
  values rescaled/clamped.
- S_BleachBypass: category Adjust→Stylize (AE submenu), Grain Darks/
  Brights relabelled Grain Amp Darks/Brights, Saturation max 4→10,
  Offset Darks range → -8..2, Grain Amp max→5, Blur Mask px→relative
  0.05 default, Scale Colors moved after the Grain group (Other group).
- S_Aurora: category Lighting→Render (AE submenu). S_Caustics: Ray Blur
  max 0.5→0.2, Blur Bump Image max 2→1. S_Clouds: Mid Color1
  #B2B2B2→#B3B3B3 (0.7), Offset Darks range → -8..2.
- S_Blur / S_BlurDirectional: Offset Darks range → -8..2; original
  order restored (Filter/Subpixel/Invert Matte/Matte Use/Soft Borders/
  Opacity tail; BlurDirectional Angle/Shift/Bias order already right,
  Filter default Box kept, S_Blur Filter default Gauss kept).
- S_Cartoon: Offset Darks moved before Tint Lights/Darks (Color Correct
  order), range → -8..2. Edge Width kept 0.02 (AE; AVX docs say 0.04).
- S_Distort: Mask Lens semantics bug — enabling it ignored the matte
  entirely; now matte scales displacement and additionally masks the
  lens. S_DistortRGB: Amount Rel moved after Warp Blue (documented
  order); Mask Lens / Warp Alpha are not in the AE version (Warp Alpha
  is AVX-only) — kept as extensions after the originals.
- S_DistortChroma: Color1 label de-suffixed, Amount Rel X/Y moved after
  Color1, Lens label exact. (Original is a lens-gradient chrominance
  warp, not plain CA — already correct in core.)
- S_EdgeRays: Rays Res options Full/Half/Quarter → Full / 1/2 / 1/4;
  Atmosphere Seed grouped with Atmosphere controls; Expand Borders /
  Opacity tail order restored.
- S_FilmEffect: Blur Input max 0.3→2, Offset Darks range → -8..2,
  Glow Width Blue default 1.15→1, Grain Hold options → Field / Frame /
  3:2 Pulldown at 0 / at 1.
- All effects: originals reordered first in documented AE order
  (generator ORIG lists); extensions/finishing keep relative order after
  them; v3 sections last. Promo defaults kept where documented default
  is a no-op (Dissolve Percent 50, Cartoon Posterize 0.35/Saturation
  1.15, Bleach Grain Amp 0.12, Film glow/grain slightly on) — these are
  the only intentional default deviations besides Emboss Bumps Smooth.

## claude_sx_v3_common.py bugs found (not edited, per instructions)

1. `transform()` asserts the final pass contains exactly
   `vec4 aurea_main(vec2 uv)`; S_Caustics/S_Clouds use `vec2 q_uv` and
   crash it. Worked around by normalizing the signature in this
   generator; common should regex the arg name.
2. The five `v3Show*` section toggles are referenced only by
   `visible_if`, never in GLSL — a textual unused-param guard would flag
   them (they are UI-only by design; confirm the app accepts that).
3. `v3Matte`/`v3Background` layer inputs have no `visible_if`, so the
   Masking toggle does not hide them (may be intentional).
4. In `sx_v3_post`, Matte Feather/Choke averaging samples only the matte
   alpha channel, ignoring Matte Use channel selection.
5. Alpha Choke positive branch is `min(q_a, q_na + … + min(q_a,q_na))`,
   i.e. just `min(q_a, q_na)` with dead terms — works, but not a true
   choke.
6. Background "Under Result" mixes colour by result alpha but ignores
   `v3BgOpacity` in the colour mix (only in output alpha).

## Validation

- `tools/pack_plugin.py --check`: 18/18 ok.
- `node /tmp/glslwasm/check.mjs <18 dirs>`: 35/35 passes, 0 failures.
- Audit: params 115–140 (in 80–160), presets 14 non-empty each,
  originals first in ORIG order, no unused params except the five v3
  UI toggles above, mapping JSON ids/order match plugin.json exactly.
- Generator re-run is idempotent (v5.0.0 plugins skipped, mapping
  rewritten identically).
- No on-device render test; default strengths unchanged from v4 except
  the documented-default fixes above.
