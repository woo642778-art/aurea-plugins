# RE:Vision Effects rebuild (claude-src/rx_all) — research notes

Generator: `tools/batches/claude_rx.py` (source of truth, rewrites the
14 folders in place). All maths written from scratch; vendor pages used
only for product purpose, control names/order and documented behaviour.
No original code, presets or assets; no Shadertoy code copied (standard
techniques only: Lucas–Kanade flow, jump-flood distance fields,
bilateral/Kuwahara filtering, RBF warping, spherical projections).

## Sources consulted (2026-12-19)

- RE:Vision product pages: DE:Noise (feature-sensitive spatial +
  time-based optical-flow temporal filtering, pre/post contrast, post
  sharpen), DEFlicker (High-Speed / Timelapse / Auto-Levels /
  Rolling Bands plug-ins, per-pixel tracking + local colour transfer,
  reference/key frames, noise preserve/smooth, band speed/height/
  spacing/feather), FieldsKit (field reconstruction, adaptive motion),
  SmoothKit (edge-preserving blur, luma/chroma/RGB selection, low-ring
  sharpen, dejaggie, median, compound, directional, temporal, Z-blur),
  PV Feather (inner mask fills, outer mask feathers, variable width),
  RE:Fill (matte-specified hole fill, alpha operators feather/shrink/
  grow/cleanup, clone/mirror/temporal sources), RE:Flex (spline
  from/to geometry, vertex matching, auto-alignment, per-spline
  amount), RE:Lens (rectilinear / fisheye equidistant+equisolid /
  super-fisheye / LatLong 180+360 / little planet / mirror ball,
  Undistort 1/2, Flatten X/Y, FOV, pan/tilt/roll, adaptive sharpen,
  chromatic fringe reduction, corner unflatten), RE:Map (UV rerender,
  inverse UV, displacement, corner pin), RE:Match (whole/crop-window
  colour match, reference frame, texture transfer, stereo registration),
  Shade/Shape (2D art to 3D shaded relief), Video Gogh (Oily /
  Watercolor / Chalk brushes, custom brush sets, clip-to-edges,
  stroke growth/death, width variability, direction maps, paint-over).
- Twixtor docs/tutorials: Display, Color/Alt Motion Source, Input
  Frame Rate / Fields, Motion Vectors quality, Image Prep
  (None / Contrast-Edge Enhance / Smoothed), Time Remap Mode = Speed,
  Speed %, Frame Interp (Nearest / Blend / Motion Weighted Blend),
  Warping Inverse, Motion Sensitivity limits tracked distance,
  Error Threshold, FG/BG separation, track points (Pro), motion
  vector import/export + Vec Scale X/Y sign flips, motion blur option.
- RSMB manual excerpts: BG_Main Blur Amt (default ~0.5) and Motion
  Sensitivity (default 70, limits how far pixels are tracked, distinct
  from blur amount), FG matte separation with its own Amt/Sensitivity,
  RSMB Vectors companion using supplied motion vectors.
- Vendor URLs: revisionfx.com/products/{denoise,deflicker,smoothkit,
  pvfeather,refill,rematch,relens,twixtor,products} and release notes
  for RE:Lens v2 / DEFlicker v2; toolfarm.com product summaries.

## Per-plugin implementation + honest limits

- **DE:Flicker** (2 passes, history): quarter-res local means of current
  + previous frame; per-channel gain toward previous local/global level
  or reference colour/exposure, motion protection, rolling-band model
  divided out, Auto Levels mode. Limit: one previous frame, no
  multi-frame analysis pass or key-frame selection.
- **DE:Noise** (2 passes, history): YCbCr bilateral spatial filter with
  separate luma/chroma thresholds, wide blotch scale, pre/post contrast
  + gamma, motion-gated temporal recursion vs previous output, flash
  protection, thresholded post sharpen, grain re-add. Limit: temporal
  stage is gated recursion, not optical-flow-compensated.
- **FieldsKit** (1 pass, history): motion-adaptive / bob / weave /
  edge-directed field reconstruction, dominance + auto-detect, comb/
  alias/ghost/flicker reduction, reinterlace, field shift, order
  convert. Limit: previous frame only, no multi-field lookahead.
- **ReelSmart Motion Blur** (3 passes, history): half-res Lucas–Kanade
  flow (image-prep aware, sensitivity-clamped), edge-aware vector
  smoothing, gather blur along flow with shutter angle/phase, FG/BG
  amounts via matte, supplied-vector mode. Limit: local LK flow, far
  weaker than the original tracker on large/occluded motion.
- **PV Feather** (6 passes, was 17): jump-flood signed distance field
  (inside + outside seeds) at 1/16→1/1024 steps, variable inner/outer
  widths, choke/expand, falloff curves, colour bleed from nearest
  inside seed. Limit: per-vertex control approximated by inner/outer
  mask layers + anisotropic widths; no host splines.
- **RE:Fill** (6 passes, was 20, history): hole matte (alpha/mask/key/
  luma), multi-scale diffusion 48→2 px, mirror/clone/texture/temporal
  sources, colour match, grain, alpha operators. Limit: smooth
  plausible fill, not content-aware synthesis for large holes.
- **RE:Flex** (1 pass): up to 6 from/to point pairs, Gaussian/TPS/
  inverse-distance/linear RBF warp, morph dissolve to destination
  layer, centroid auto-align, guide-point overlay. Limit: no splines
  or automatic registration.
- **RE:Lens** (1 pass): analytic ray conversion between rectilinear,
  equidistant/equisolid fisheye, super-fisheye, LatLong 180/360,
  little planet (stereographic), mirror ball; pan/tilt/roll,
  undistort polynomial, flatten X/Y, barrel/pincushion, perspective,
  chromatic aberration, adaptive sharpen/soften. Limit: stabilization
  is a manual counter-rotation amount, not spherical tracking.
- **RE:Map** (1 pass): UV / inverse-UV / displacement from map-layer
  channels, tile/wrap/rotate/flip, shading + normal-from-map lighting,
  procedural fallback maps when no layer is connected.
- **RE:Match** (3 passes, history): sampled global statistics of source
  and reference (mean + luma variance), mean / mean+contrast / colour
  transfer / texture / black-white-point matching, local-area blend,
  crop window, highlight/shadow/skin protection, temporal smoothing.
  Limit: statistics are disc-sampled approximations, no registration.
- **Twixtor** (slug retime, 3 passes, history): LK flow current→next
  (next-frame layer) or extrapolated from previous frame, Speed % /
  Frame Position / Frame Blend, Motion Weighted Blend with occlusion
  weighting, Image Prep, Error Threshold gate, FG separation, vector
  import, track-point guidance damping, optional shutter motion blur,
  cut handling. Limit: true slow motion needs the next frame supplied;
  flow quality is a local approximation.
- **Shade/Shape** (3 passes, was 15): height from alpha/luma/channel,
  bevel profile shaping, gradient normals, diffuse/specular/fresnel,
  metal/glass/matte surfaces, environment reflection, refraction
  offset, drop + inner shadow, second light.
- **SmoothKit** (2 passes, was 17, history): edge-preserving bilateral,
  compound (map-driven), directional, Z-blur (depth map), median-style
  cleanup, low-ring sharpen, dejaggie, block-artifact reduction,
  temporal mode, luma/chroma channel selection, iterations.
- **Video Gogh** (2 passes, history): half-res structure-tensor stroke
  orientation, anisotropic edge-clipped sampling along strokes,
  Oily/Watercolor/Chalk/custom-brush styles, palette posterize,
  bristle + canvas weave + emboss lighting, boil, growth/death
  density, temporal coherence vs previous output. Limit: no true
  stroke tracking; coherence is a motion-gated blend.

## Conventions applied

Original names (no RX prefix), category `RE:Vision Effects`,
id `community.revisionfx.<slug>`, version 2.0.0, 50–61 functional
params (original controls first with units, region/channel/view +
finishing last and neutral), exactly 14 presets with non-empty sets
(Default lists every default explicitly), loops ≤32 taps/pass,
`textureLod` for offset samples, `uses:["history"]` on temporal tools.
