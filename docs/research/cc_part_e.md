# CC part E research — Color Neutralizer, Color Offset, Composite, Cross Blur, Kernel, Overbrights, Radial Blur, Radial Fast Blur, Simple Wire Removal, Threshold, Threshold RGB, Toner

Sources (concepts/control names only, no code copied):
- Cycore FX HD 1.8.1 Manual (cycorefx.com) — primary source for all twelve:
  Cross Blur p.5, Radial Blur pp.6-7, Radial Fast Blur p.8, Composite p.11,
  Color Neutralizer pp.12-13, Color Offset p.14, Kernel pp.15-16, Toner
  p.17, Simple Wire Removal pp.48-49, Threshold p.124, Threshold RGB p.125,
  Overbrights p.145.
- Adobe Help, Color Correction / Blur & Sharpen effects pages (category
  placement, Repeat Edge Pixels semantics, CC Toner duotone/tritone/pentone
  usage in Classroom in a Book).
- Lumit docs "Colour neutraliser" (cross-check of Neutralizer ranges:
  RGB sliders -100..100, Pinning/Blend/Black/White Point 0..100).
- Existing in-repo manifests for the twelve (prior param names/ranges/
  defaults, kept where they matched the manual).

## Per effect: original controls (first, in order) + concept + promo default

- **CC Color Neutralizer** — Shadows/Midtones/Highlights Unbalance pickers,
  Shadows/Midtones/Highlights RGB sliders (-100..100), Pinning, Blend w.
  Original, View (Final Result / View Correction B to W / Stair), Black
  Point, White Point. Pickers remove the picked colour (move it to the
  neutral grey of equal lightness), sliders add colour; ranges interpolate
  by lightness between Black/White Point; Pinning leaves extremes
  unchanged. Identity at original defaults -> promo warm-cast pickers.
  Own maths: tonal weights around a midtone centre, delta = grey-unbalance
  plus slider, lightness preservation, saturation limit, soft clip; View
  modes render ramp/stair + RGB correction curves with grid.
- **CC Color Offset** — Red/Green/Blue Phase (degrees; two revolutions
  return the original), Overflow Wrap/Solarize/Polarize (wrap = fract,
  solarize = reflected triangular wave, polarize = smooth cosine
  reflection). Identity at 0 -> promo phases 60/180/300. Extensions:
  per-channel amount/contrast/brightness, master phase + animation,
  channel order, soft seam blend, posterize, alpha phase, views.
- **CC Composite** — Opacity, Composite Original (In Front, Behind, Copy +
  all AE transfer modes except Dissolve), RGB Only (default on). Concept:
  composite the original layer with the result of effects applied before
  it. AUREA has no upstream stack, so the "effect result" is an honest
  built-in processed copy (half-res pass: Blur/Sharpen/Glow/Invert/
  Posterize/Threshold/Hue Shift/Edge Detect/Solarize/Channel Swap) with
  placement/tint controls; optional Original Layer input supplies the
  original explicitly. All 38 modes implemented in sRGB space incl.
  burn/dodge/divide, HSL Hue/Saturation/Color/Luminosity, Stencil/
  Silhouette Alpha+Luma, Alpha Add, Luminescent Premul. Promo: Behind +
  Glow (In Front at 100% would hide the processed copy).
- **CC Cross Blur** — Radius X, Radius Y, Transfer Mode (Blend/Add/Screen/
  Multiply/Lighten/Darken), Repeat Edge Pixels. Separate horizontal and
  vertical blurs composited together (cross-shaped kernel, not a 2D box).
  Half-res H pass + full-res V pass, stratified jittered taps (seed),
  curve shapes, diagonal cross, highlight boost, centre protection.
  Promo radii 48/18 + Screen.
- **CC Kernel** — 3x3 matrix 1-L1..3-L3 (centre 2-L2), Divider, Absolute
  Values, Blend w. Original. Identity at default -> promo sharpen kernel.
  Extensions: offset/bias, normalize-by-sum, spacing, rotation, channel
  targeting, second preset kernel (blur/edges/emboss/sharpen/Sobel),
  response/edge views. Convolution in sRGB at pixel spacing like AE.
- **CC Overbrights** — Channels (RGB/Lightness/Luminance x Solid/Clip),
  Clip Color. 32-bpc utility: finds values > 1.0; Solid extracts them on
  black colourised by channel, Clip marks them in Clip Color over the
  image. AUREA linear input can exceed 1.0; promo Pre-Exposure extension
  (+1.2 stops) reveals near-clipping highlights since typical layers have
  none. Extensions: threshold, soft knee, underbrights, zebra, outline,
  per-channel marks, dim/desaturate base, mask-only, highlight recovery.
- **CC Radial Blur** — Type (Straight Zoom, Fading Zoom, Centered Zoom,
  Rotate CW/CCW by sign, Scratch back-and-forth, Rotate Fading), Amount
  (-100..100), Quality (0..100 -> 16..64 taps), Center. Half-res pre-blur
  pass, then arc/zoom stratified sampling with seed jitter, falloff
  weights for Fading types, centre protection, ring mask, tint/boost.
- **CC Radial Fast Blur** — Center, Amount, Zoom (Standard/Brightest/
  Darkest). Fast zoom blur toward centre; Brightest/Darkest keep the
  extreme value along the ray (with falloff decay + threshold) for light
  streaks / dark smears. Half-res pre-blur + ray sampling.
- **CC Simple Wire Removal** — Point A, Point B, Removal Style (Fade /
  Frame Offset / Displace / Displace Horizontal), Thickness, Slope (edge
  softness), Mirror Blend (default 25, Displace only), Frame Offset.
  Displace interpolates from both sides averaged along the wire, blended
  with a mirrored sample. Extensions: curved wire (quadratic Bezier
  control point), second wire, sample distance, texture/grain restore,
  colour match, matte/sample views, optional Clean Plate layer.
  Limitation: AUREA cannot read other frames, so Frame Offset samples a
  spatially shifted copy (Frame Shift px/frame) or the Clean Plate.
- **CC Threshold** — Threshold (0..255), Channel (Luminance/RGB/
  Saturation/Alpha), Invert, Blend w. Original. Above = white, below =
  black; Alpha channel leaves RGB untouched and vice versa. Extensions:
  softness, low/high colours, half-res pre-blur, seed dither, multi-level
  steps, edge glow, weighted luminance, alpha output modes, views.
- **CC Threshold RGB** — Red/Green/Blue Threshold, Invert Red/Green/Blue
  Channels, Blend w. Original. Extensions: per-channel softness and
  low/high output values, pre-blur, dither, link/invert-all, edge glow,
  alpha-from-mask, views. Promo thresholds 110/150/90 (original 127 all).
- **CC Toner** — Tones (Duotone/Tritone/Pentone), Highlights, Brights,
  Midtones, Darktones, Shadows, Blend w. Original. Luminance colour
  mapping; Brights/Darktones only used by Pentone. Promo Pentone warm
  palette. Extensions: per-tone positions, smooth/linear/stepped
  interpolation, luminance source, input gamma/contrast, preserve
  detail/saturation, dither (seed), ramp view/overlay.

## Notes / limits
- Colour ops done in sRGB (straight alpha) where the AE original works on
  display values; Overbrights works in linear HDR as the original does.
- Every plugin: original controls first, extensions after, 20-param common
  finish appended by plug(); Random Seed used in-core (tap jitter, dither,
  grain restore, zebra phase) as well as by the finish grain.
- Blur passes capped at 64 taps; half-res intermediates for Cross Blur,
  Composite, Radial/Fast, Threshold/RGB.
- Composite and Wire Removal Frame Offset are honest approximations of
  host-dependent originals (upstream effect stack / other frames), as
  noted above; optional layer inputs recover the real data when supplied.
