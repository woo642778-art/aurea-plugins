# Sapphire V3 group 3 — research / audit notes

Scope: `claude-src/sx_all/{shake,sharpen,sketch,spotlight,texture-plasma,
texture-spots,tint,vignette,warp-bubble,warp-fish-eye,warp-polar,
warp-puddle,warp-twist,warp-waves,wipe-bands,wipe-blobs,wipe-checker,
wipe-circle}`. Generator: `tools/batches/claude_sx_v3_part3.py` (audit/fix,
then `claude_sx_v3_common.transform()`). AEP mapping:
`docs/aep/sapphire_part3.json` (all 2258 params).

Sources: Boris FX Sapphire AE documentation, per effect (control names,
order, defaults, ranges, enum options, inputs), cross-checked against the
OFX/AVX variants where AE snippets were truncated. Verified AE pages
include e.g. https://borisfx.com/documentation/sapphire/ae/sharpen/ ,
https://borisfx.com/documentation/sapphire/ae/sketch/ ,
https://borisfx.com/documentation/sapphire/ae/tint/ ,
https://borisfx.com/documentation/sapphire/ae/textureplasma/ ,
https://borisfx.com/documentation/sapphire/ae/texturespots/ ,
https://borisfx.com/documentation/sapphire/ae/warppolar/ ,
https://borisfx.com/documentation/sapphire/ae/warpvortex/ ,
https://borisfx.com/documentation/sapphire/ae/warpwaves/ ,
https://borisfx.com/documentation/sapphire/ae/wipeline/ ,
https://borisfx.com/documentation/sapphire/ae/wipechecker/ ,
https://borisfx.com/documentation/sapphire/ae/wipecircle/ .
No original code, presets or assets used. Note slug/name mapping:
warp-twist = S_WarpVortex, wipe-bands = S_WipeLine (no S_WarpTwist /
S_WipeBands exists in Sapphire).

Common Sapphire sections in the originals: Load/Save Preset buttons (not
representable), Mocha group (Mocha Project, Blur Mocha, Mocha Opacity,
Invert Mocha, Resize Mocha, Shift Mocha, Dilate Mocha, Combine Masks —
mapped to the V3 matte/background layer inputs; Mocha tracking itself is
unavailable in AUREA), Mask/Matte + Background inputs, Crop Input
(Crop Top/Bottom/Left/Right), Opacity popup, Show-widget checkboxes
(UI only, omitted). Crop Input was missing and is now added to all 18,
wired as "outside the crop rect show the unprocessed source" (approximation
of the original input-subsection selection).

## Per effect (original controls first, in documented order)

- **S_Shake** (Distort; Source + Mask inputs): Style Normal/Twitchy/Jumpy,
  Amplitude 1, Frequency 8, Phase 0, Stillness 0.7, Twitch Frequency 2,
  Drift 0.3, Center Bias 0, Z Dist 1, Motion Blur off, Mo Blur Length 1,
  Seed 0, Wrap [Reflect Reflect], then X/Y/Z/Tilt Shake groups (Rand Amp
  0.2/0.1/0/0, Rand Freq 1, Wave Amp 0, Wave Freq 2.5/2.5/3.5/3.5, Phase 0),
  Channels (Red/Green/Blue Amp 1, Red/Green/Blue Phase 0, RGB Randomness 0,
  RGB Frequency 2), Flip Shake Vertically off. **Fix:** the three channel
  Phase controls were missing — added and wired (per-channel time offset);
  Flip label corrected. Wrap options renamed No/Extend/Tile/Reflect
  (original No/Tile/Reflect + our Extend).
- **S_Sharpen** (Blur+Sharpen; Source + Mask): Quality Best/Fast (Best),
  Sharpen Amp 1, Edge Threshold 0.15, Small Detail Size 0.01, Scale
  Tiny/Small/Medium/Large Details **3/1.5/1/2**, Sharpen Width 0.112,
  Sharpen Luma/Chroma/Red/Green/Blue 1, Mask Use Luma, Blur Mask 0.05.
  **Fix:** detail-scale defaults were 1.6/1.2/0.7/0.45 — corrected to
  documented values; Quality options renamed Best/Fast.
- **S_Sketch** (Stylize; Source + Mask): Style Sketch/Bumpy Sketch,
  Frequency 50, Stroke Length 2 (negative flips style), Stroke Align 0.2,
  Smooth Colors **0**, Seed, Jitter Frames, Background Color 0.8 grey
  (#CCCCCC), Line Thickness 0.04, Line Strength 0.3. **Fix:** Smooth
  Colors default 0.02 -> 0. Deviation kept: Line Strength 0.85 so the
  default sketch reads clearly (promo-visible default rule).
- **S_SpotLight** (Lighting; Background + Mask): per light (1 on, 2 off):
  LightN Enable, LightN Bright 0.8 (negative = dark spot), LightN Color
  white, LightN [-0.5 0.361] / mirrored for light 2 (screen coords; ours
  converted to uv), LightN Z 0.5, AimN [-0.167 0], Spread AngleN 45,
  SoftnessN 0.3, Falloff PowerN 0; Ambient Bright 0.2 + Ambient Color,
  All Lights Bright/Color, All Aims Shift, All Shift, Combine Mult
  (Lights Only/Mult/Add/Screen/Overlay). **Fix:** Light2 Color default
  warm tint -> white.
- **S_TexturePlasma** (Render; Background + Mask): Noise Frequency 1.2,
  Noise Freq Rel X 1, Noise Octaves 4, Noise Seed 0.12, Add Grad [0.1 0],
  Layers 4.5, Threshold 0.5, Shift, Phase Start 0, Phase Speed 1,
  Brightness 1, Color white, Glow Brightness 3, Glow Color [0.6 0.8 1],
  Glow Width 1, Glow Width Red/Grn/Blue 0.6/1.2/1.8, Bg Brightness 1,
  Combine **Texture Only** in AE (Screen in OFX/AVX) — ours already
  Texture Only. No fix needed beyond Crop.
- **S_TextureSpots** (Render; Background + Mask): Frequency 8, Radius 1,
  Seed 0.23, Rand Warp Amp 0.2, Rand Warp Freq 1, Shift, Warp Start,
  Warp Speed [0.5 0], Pre Scale Lights 1, Pre Offset Darks 0,
  Brightness1 1, Color1 white, Mid Color1/2/3 Enable off with colours
  0.7/0.5/0.2 grey, Color0 black, Offset0, Scale Lights 1, Offset Darks,
  Hue Shift, Saturation, Bg Brightness 1, Combine Texture Only (AE).
  Verified against docs; no fix beyond Crop.
- **S_Tint** (Adjust; Source + Mask): Tint Lights white, Tint Darks black,
  Source Saturation 1 (range -2..8), Scale Lights 1, Offset Darks 0
  (range -8..2). **Fix:** ranges widened to documented. Deviation kept:
  promo split-tone defaults (warm lights/cool darks, Source Saturation
  0.35) because documented defaults are a no-op.
- **S_Vignette** (Stylize; Source): Center, Squareness 0, Radius 0.9,
  Rel Height 0.75, Rel Width 1, Rotate 0, Edge Softness 1, Smooth Curve
  0.4, Color black, Opacity 1, Blur Amount 0, Blur Inside off, Source
  Brightness 1, Combine Composite (Composite/Mult/Add...). **Fix:**
  "Multiply" option renamed to original "Mult".
- **S_WarpBubble** (Distort; Source + Matte): Amplitude 0.25, Frequency
  16, Frequency Rel X 1, Octaves 1, Seed 0.23, Rotate Warp Dir 0,
  Shift Start, Shift Speed [0.1 0], Z Dist 1, Wrap Reflect, Filter on,
  Blur Matte 0, Matte Use Luma. Verified; Wrap renamed only.
- **S_WarpFishEye**: Amount 1, Center, Z Dist 1, Rotate 0, Shift Orig,
  Wrap Reflect, Filter on, matte group. Verified.
- **S_WarpPolar**: Angle 0, Angle Repeats 1, Center, Stretch [1 1],
  Inner Radius 0.028, Outer Radius 0.84, Wrap [Tile No], Filter on,
  Soften Outer/Inner Edge 0, Soften Edge Mode, Soften Seam 0, matte group.
  Verified (Wrap X=Tile, Y=No already).
- **S_WarpPuddle**: Amplitude 0.1, Frequency 8, Rel Height 0.75, Rotate
  Puddle 0, Center, Phase Start 0, Phase Speed 1, Inner Radius 0, Inner
  Softness 0.1, Outer Radius 1.4, Outer Softness 0.42, Z Dist 1, Wrap
  Reflect, matte group. Verified.
- **S_WarpVortex** (warp-twist): Vortex Start 36, Vortex Speed 0, Angle
  Offset 0, Center, Z Dist 1, Inner Radius 0.042, Wrap Reflect, matte
  group. Verified.
- **S_WarpWaves**: Amplitude 0.1, Frequency 8, Angle 45, Displace Angle
  90, Phase Start 0, Phase Speed 0, Z Dist 1, Wrap Reflect, matte group.
  Verified.
- **S_WipeLine** (wipe-bands; Foreground + Background): Transition Dir
  Wipe Off to Bg / Wipe On from Bg, Auto Trans No, Wipe Percent 0,
  Edge Softness 0, Angle 45, Border Width 0, Border Color [0.75 0 0]
  (#BF0000), Border Opacity/Softness/Shift, border Noise Amp/Freq 16/
  Speed 2, Opacity Normal. **Fix:** Transition Dir option names.
  Deviation kept: Wipe Percent default 50 (%) so the transition is visible
  at default; AE value is percent-scale (animate 0->100).
- **S_WipeBlobs**: Transition Dir, Auto Trans, Wipe Percent, Edge
  Softness 0, Frequency 6, Rel Width 1, Octaves 1, Seed 0.432, Shift,
  Grad Add 0 (-10..10), Grad Angle 0, border group as above. Verified.
- **S_WipeChecker**: Transition Dir, Auto Trans, Wipe Percent, Checkers
  Grow (Shrink/Grow), Edge Softness 0, Angle 45, Frequency 6, Rel Width 1,
  Shift, Grad Add/Angle, border group. Verified.
- **S_WipeCircle**: Transition Dir, Auto Trans, Wipe Percent, Wipe
  Direction Circle In (Circle In/Out), Edge Softness 0, Rel Width 1,
  Rotate, Center, border group. Verified.

## Result

All 18 at version 5.0.0, 119-136 params (original first, then deep
extensions, Crop, finishing, V3 sections behind visible_if toggles),
14 non-empty presets each. `pack_plugin.py --check` passes for all 18;
GLSL compiles 23/23 passes (glslang stub). Only unused params are the
V3 section-visibility toggles (by design). Script is idempotent
(re-run verified, including a repair path for shaders whose main
argument is not named `uv`).

## AEP mapping confidence

Effect `aeMatchName` = AE display name (S_Shake etc.), verified as the
effect name in Boris FX AE documentation; that the AE matchName equals
the display name is assumed, not verified against a sample .aep.
Param matchNames are a sequential `<Effect>-NNNN` pattern over the
documented original controls only (low confidence); extension params
have `aeMatchName: null, extension: true`. Needs a sample AEP from the
user to verify.
