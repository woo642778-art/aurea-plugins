# Sapphire Distort rebuild (part 5) — research notes

Sources: Boris FX Sapphire documentation pages (AE/OFX/AVX variants) for
Distort, DistortRGB, Shake, WarpBubble, WarpFishEye, WarpPolar, WarpPuddle,
WarpVortex, WarpWaves (borisfx.com/documentation/sapphire/...), plus the
Boris FX Shake tutorial blog. Control names/order/defaults below are from
those docs; all maths, extra controls and presets are our own. No original
code or presets used.

## S_Distort
Warps source by the gradient of a Lens clip — optical-glass look, best with
bold simple shapes. Inputs: Source, Lens (optional), Matte (scales amount).
Order/defaults: Mask Lens (off), Amount 1 (negative inverts), Fine (off;
÷100 for subtle matte-edge expansion), Blur Lens 0.4, Rotate Warp Dir 0,
Amount Rel [1 1], Wrap [Reflect Reflect], Filter on, Blur Matte 0,
Matte Use Luma, Opacity Normal.
Our take: height-field gradient of lens (self-lens fallback when no lens
connected so default is visible glass warp), blurred height sampling,
rotated/anisotropic displacement, optional procedural noise height blend.

## S_DistortRGB
Same lens gradient, per-channel warp scales: Amount 1, Blur Lens 0.4,
Rotate Warp Dir 0, Warp Red 0.5, Warp Green 0.75, Warp Blue 1
(Warp Alpha 0.75 in some hosts), Amount Rel [1 1], Wrap Reflect, Filter on.
Colour fringing grows with channel separation at lens edges.
Our take: per-channel inverse-mapped sampling along the same gradient field
with independent channel rotation/scale extras.

## S_Shake
Random-but-repeatable camera shake over time: translation, zoom, rotation.
Style Normal/Twitchy (stillness + bursts)/Jumpy (jumps + drift), Amplitude 1,
Frequency 8, Phase 0, Stillness 0.7, Twitch Frequency 2, Drift 0.3,
Center Bias 0, Z Dist 1, Motion Blur off, Mo Blur Length 1, Seed 0,
Wrap Reflect. Per-axis (X/Y/Z/Tilt) Rand Amp/Freq + Wave Amp/Freq
(X Rand Amp 0.2, Y 0.1, Z 0, Tilt small; Rand Freq 1), Channels group
(per-channel amp/phase, RGB randomness/frequency). Mask interpolates
result vs source.
Our take: smooth 1-D value noise + sine per axis, style gating/quantising,
motion-blur taps integrating the transform over the shutter interval,
per-channel transform offsets.

## S_WarpBubble
NOT a spherical bubble: smooth-noise warp for heat diffusion / underwater.
Amplitude 0.25, Frequency 16, Frequency Rel X 1, Octaves 1, Seed 0.23,
Rotate Warp Dir 0, Shift Start [0 0], Shift Speed [0.1 0], Z Dist 1,
Wrap Reflect, matte scales amplitude internally.
Our take: fbm potential gradient / curl / cellular / domain-warp modes,
animated shift, radial falloff option.

## S_WarpFishEye
Expands centre as through a fish-eye lens. Amount 1 (negative + large
Z Dist = 'bug eye'), Center frame centre, Z Dist 1, Rotate 0,
Shift Orig [0 0], Wrap Reflect (off = transparency beyond borders),
Filter on, matte scales amplitude.
Our take: radial remap family (sphere/barrel/pincushion/stereographic/
equisolid curves), aspect, crop/edge fade, glass shading extras.

## S_WarpPolar
Warps into a rounded disk: vertical axis maps between Inner Radius and
Outer Radius, horizontal wraps around by Angle Repeats, offset by Angle.
AE order/defaults: Angle 0, Angle Repeats 1 (integer avoids seam),
Center, Stretch [1 1], Inner Radius 0.028 (bottom edge), Outer Radius 0.84
(top edge), Wrap [Tile No], Filter on, Soften Outer/Inner Edge 0,
Soften Edge Mode blur, Soften Seam 0, matte.
Our take: inverse polar sampling, spiral/log/inverse modes, seam blending,
edge softening by alpha fade + blur radius, background fill option.

## S_WarpPuddle
Concentric waves from a centre; Phase Speed moves them outward.
Amplitude 0.1, Frequency 8, Rel Height 0.75, Rotate Puddle 0, Center,
Phase Start 0, Phase Speed 1, Inner Radius 0, Inner Softness 0.1,
Outer Radius 1.4, Outer Softness 0.42, Z Dist 1, Wrap Reflect, matte.
Our take: radial sine displacement (derivative phase), elliptical metric,
inner/outer falloff, decay, harmonics, second ripple centre, water
tint/specular/reflection extras.

## S_WarpVortex (slug warp-twist)
Twists into a vortex about Center. Vortex Start 36 (approx CCW degrees at
frame edge), Vortex Speed 0 (deg/sec, auto-animates), Angle Offset 0
(plain rotation combined), Center, Z Dist 1, Inner Radius 0.042,
Wrap Reflect, matte scales amplitude.
Our take: radius-falloff twist (strong centre, ~Vortex Start at edge),
pinch/radial pull, spiral-galaxy and counter-vortex modes.

## S_WarpWaves
Wave-pattern warp; Phase Speed animates travel. Amplitude 0.1,
Frequency 8, Angle 45, Displace Angle 90, Phase Start 0, Phase Speed 0,
Z Dist 1, Wrap Reflect, matte.
Our take: directional wave displacement (sine/triangle/soft-square/
sawtooth/noise shapes), harmonics, second wave set, amplitude envelope.

## Common
Matte grey values scale warp amplitude internally (not a crossfade) in the
originals — replicated. Wrap modes: No/transparent, Tile, Reflect (+extend
in ours). Filter = adaptive resampling — ours is jitter supersampling whose
radius grows with blur/sharpen controls. Defaults are the documented
originals and already show the promo warp; finishing section is ours, last.
