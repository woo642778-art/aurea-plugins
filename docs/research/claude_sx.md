# Claude Sapphire bundle (sx_all, 58) — rebuild notes

Rebuilt 2026-12-19 in place under `claude-src/sx_all/<slug>/`.
Generators: `tools/batches/claude_sx.py` (runs parts 1-6) +
`tools/batches/claude_sx_common.py` (shared framework).
Per-group research: `claude_sx_part1.md` … `claude_sx_part6.md`.

## What was wrong (audit)
- Invented "SX <Name>" display names — unsearchable as the original AE
  effects. Now exact original names: S_Glow, S_BlurDirectional,
  S_EdgeRays, S_DissolveDistort, S_WipeLine, S_WarpVortex,
  S_KaleidoPolar, S_DistortChroma, S_HalfTone / S_HalfToneColor
  (Boris FX capital T), S_SpotLight (capital L), etc. All 58 verified
  against the Boris FX Sapphire AE documentation index.
- Categories "SX Lighting" etc. -> "Sapphire Lighting / Blur+Sharpen /
  Stylize / Distort / Render / Transitions / Adjust" (<=32 chars).
  S_DistortChroma moved Stylize -> Distort, S_BleachBypass/S_Tint in Adjust.
- Params median ~20, presets 0-10, some empty preset sets (app rejects).
  Now 50-65 functional params and 14 presets with full non-empty sets each.
- Absurd pass counts (glow family 18 passes, DissolveBlur 28, Glint 24)
  -> 1-4 passes, reduced-scale blur/extract passes, <=64 taps/pass.
- Version 3.0.0 -> 4.0.0. Plugin ids kept (`community.sxfx.<slug>`) so
  installs update in place; only display name/category changed.

## Method
Each effect researched against Boris FX AE docs (control names, order,
defaults, promo look); Shadertoy techniques consulted, no code/presets/
assets copied — own maths. Original controls first in original order with
original defaults; where the original default is a no-op/near-zero
(S_Tint, S_Blur width, transitions Percent), default is promo-visible
(Percent 50, split-tone tint, visible blur) and noted per group.
Generic finishing section (14 params, neutral) last in every effect.

Concept corrections found vs Claude's versions / naive reading:
- S_WarpBubble is a smooth-noise heat/underwater warp, not a bubble.
- S_Distort / S_DistortRGB / S_DistortChroma are lens-gradient warps
  (gradient of a Lens layer), not noise displacement / plain CA.
  Self-lens fallback keeps defaults visible with no lens connected.
- S_GlowDarks darkens (smoky glow from dark areas), S_GlowRings =
  concentric bands from threshold edges, S_GlowAura = aura lines along
  the image gradient, S_EdgeRays emits from edges (not highlights).
- Transitions synthesize a visibly different B clip when Background is
  unconnected so the mid-transition default is demonstrable.

## Validation
- `pack_plugin.py --check`: 58/58 ok.
- GLSL stub compile: 107/107 passes, 0 failures.
- Audit script: unique S_ names, params 50-65, 14 presets, non-empty
  sets, Default first, finishing last, no stale main.frag/textures,
  no unused params.
- No on-device render test yet — default strengths are analytically
  calibrated; device check recommended (esp. Distort self-lens, Shake
  amplitude, glow widths).

## Known limitations
Mocha masking -> layerImage Matte/Mask (no tracking). Zap bolts capped
for GPU cost. DigitalDamage Freeze/Flow simulated (no temporal buffer).
ZBlur pseudo-depth fallback without a depth layer. Sapphire relative
width units mapped to pixels by own scale factors (numeric parity with
AE approximate). Lens flare "types" are own approximations of the flare
families, not the original lens designs.
