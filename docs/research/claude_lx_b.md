# ProductionCrate (LaForge) rebuild B — research notes (2026-12-19)

14 plugins rebuilt in place in `claude-src/lx_all/` by
`tools/batches/claude_lx_b.py`. Techniques learned from sources below;
all maths, glyph tables and presets are our own. No original code,
presets or assets copied.

## Original names found

Catalog cards/table shorten several names ("Height Relight",
"HyperGlitch", "Long Gradient", "Long Shadow", "Unmult", "Easy
Godrays"); every individual product page uses the "Crates …" form,
which we use as the AE search name — verified per plugin, none of
these 14 genuinely lacks the prefix:

| Slug | Old (Claude) | Original name used | Evidence |
|---|---|---|---|
| crates-height-relight | LX Crates Height Relight | Crates Height Relight | product page title |
| crates-hologram | LX Crates Hologram | Crates Hologram | product page |
| crates-hyperglitch | LX Crates HyperGlitch | Crates HyperGlitch | product page title |
| crates-light-wrap | LX Crates Light Wrap | Crates Light Wrap | product page |
| crates-lightray | LX Crates Lightray | **Crates Easy Godrays** | no "Lightray" product exists; Claude's centre/length/decay/threshold set matches the Godrays product (see below) |
| crates-long-gradient | LX Crates Long Gradient | Crates Long Gradient | product page title |
| crates-long-shadow | LX Crates Long Shadow | Crates Long Shadow | product page title |
| crates-pixelate | LX Crates Pixelate | Crates Pixelate | product page |
| crates-rain | LX Crates Rain | Crates Rain | product page |
| crates-rec-overlay | LX Crates Rec Overlay | Crates Rec Overlay | product page |
| crates-ring-bokeh | LX Crates Ring Bokeh | Crates Ring Bokeh | catalog table (bundle only, no product page) |
| crates-star-flare | LX Crates Star Flare | Crates Star Flare | product page |
| crates-unmult | LX Crates Unmult | Crates Unmult | product page title |
| crates-vhs-master | LX Crates VHS Master | Crates VHS Master | product page |

Sources: productioncrate.com/plugins (catalog + full table, crawled
2026-12-19) and product pages /plugins/crates-height-relight,
/crates-hyperglitch, /crates-unmult, /crates-easy-godrays,
/crates-long-gradient, /crates-long-shadow, /crates-hologram,
/crates-light-wrap, /crates-pixelate---after-effects-plugin,
/crates-rec-overlay, /crates-star-flare, /crates-rain,
/crates-vhs-master; news.productioncrate.com Godrays article
(Threshold mode/amount/smoothness, Length, Exposure, Decay,
Direction, Chromatic Aberration, Quality, Blend, View control list).

## Vendor-documented controls matched first

- Height Relight: depth from luma or depth/Z map; up to 3 lights with
  colour, intensity, shadows, position. Preset themes party /
  minimal graphics.
- Hologram: Colour, Glow, Projection Rays, Chromatic Aberration,
  Scan Lines, Displacement. Preset themes Default/Alarm/Cyberpunk/
  Submarine/Matrix/Warning.
- HyperGlitch: **Amount = how much of the image glitches, Intensity =
  strength**; scale/rotation/speed; art styles (halftone, aberration,
  stripes, jitter) switch while animating; Colour App + thresholds.
  Preset themes Default/Tilted/Multiverse/Jittery/Subtle/Corrupt.
- Light Wrap: foreground + background layer pickers; Background Blur,
  Wrap Width, Blend Mode, Exposure, Tint, Luminance Bias, Linear
  Workflow, Premult.
- Easy Godrays: Length (default 100, negative inverts), Quality,
  Blurring, Tint; older docs add Threshold Mode (Luma/Chroma),
  Threshold Amount/Smoothness, Exposure, Decay, Direction,
  Chromatic Aberration, Blend (Screen/Add), View (Final/Rays Solo).
- Long Gradient vs Long Shadow: both extrude shape/text into a flat
  trail; Gradient fills it with a controlled colour gradient, Shadow
  casts a shadow.
- Pixelate: **independent size, rotation and position per R/G/B
  channel**, luma texture maps dictating where/how pixelation
  applies, optional blur.
- Rain: rain on glass; Depth of Field + Focal Point rack focus,
  Refraction + Refraction Variation, dual Highlight angle/colour,
  Fog Amount, Water Tint; physics Speed/Friction/Wind, droplets
  trickle/pool/stick. Preset themes Windy Lens/Pouring Lens/Macro
  Droplets.
- Rec Overlay: up to **four text elements** (Rec/Play/Rewind/Pause/
  Live/Action Replay, battery High/Medium/Low, HH:MM:SS timecode)
  with position/scale/visibility/offset; Border Thickness/Masking/
  Padding; Footage FX (scanlines, grain, rolling/tracking bar,
  glitches, blur/saturation/tint/sharpen, text shadow/box/border).
  Preset themes Basic REC/Pause/Play, Low Battery, Cam A/B, Tinted
  CCTV, REWIND/PAUSE, Action Replay, Live.
- Star Flare: Streaks, Rotation, Length, Threshold + Smoothness,
  Taper, Brightness, Halo Brightness/Radius, Diffraction with
  separate R/G/B frequencies, hue/saturation, Flicker Strength/Speed,
  Bloom, Falloff, Expand Bounds.
- Unmult: removes black backgrounds from emissive VFX; **Bias**
  controls the transparency threshold; better colour management than
  Add/Screen (effect becomes opaque).
- VHS Master: All Effects master + Noise/Distortion; static, tape
  colour noise, Headswitch Spikes, Splotch Noise, Tracking Noise,
  Flagging, Vertical Shake, Micro Warps, Sharpness/Brightness/
  Contrast, tint/saturation/black borders (4:3), signal echo.
  Preset themes Standard/Clean/Sharp/Camcorder/Retro/Corrupted/
  Streaks/Hue Wobble/Blue Bloom/Black and White.
- Ring Bokeh: no product page (bundle only); catalog: "lens blur
  with customisable out-of-focus light shapes".

## Technique notes (learned, not copied)

- Height relight: heightfield normals from blurred height gradient;
  per-light horizon shadow march toward the light comparing height
  vs ray height (own formulation), Blinn specular, distance falloff.
- Godrays: threshold extraction at half res, then radial accumulation
  toward the light point with power decay and hash jitter (classic
  screen-space light-shaft gather, own weights); parallel mode
  gathers along a direction instead.
- Long trail: march from each pixel back along the cast angle until
  the alpha mask is hit; hit distance drives gradient/fade — crisp
  flat-design edges, jittered steps hide banding.
- Rain on glass (Shadertoy-style technique, own maths): one droplet
  per grid cell, stick-slide sawtooth motion for runners, static
  condensation layer, dome height -> refraction normal, trails of
  beads behind runners, rim darkening + dual specular highlights;
  fog/DOF from a blurred plate pass. A real bead inverts the scene;
  we offset by the dome normal, which reads as lensing without a
  full inversion.
- Ring bokeh: golden-angle gather (<=64 taps) weighted by kernel
  shape — ring inner-radius cut + rim boost (mirror lens), bubble
  rim, polygonal aperture radius modulation by blade count,
  cat-eye squeeze toward frame edges, highlight boost before
  averaging so bright points bloom into the shape.
- Star flare: highlight extraction, per-streak directional gather
  with per-channel length scaling (diffraction frequencies),
  spectral hue rotation along the streak, halo/bloom disc blurs.
- HyperGlitch: row/block hash masks gated by Amount, burst envelope
  over time, art-style weights switching on a style clock.
- VHS: signal-path order — warp (flagging/tracking/head-switch/
  micro-warps) and chroma delay/blur in pass 1, then noise family
  (static, colour, splotch, tracking, spikes, dropouts) and level/
  colour degradation in pass 2.
- Rec Overlay: own 5x7 bitmap glyphs generated in the generator;
  timecode digits computed from time + offset; battery icon SDF.
- Unmult: alpha from max channel (black) / 1-min (white) / key
  distance (colour), straight colour recovered by division, despill
  toward luma near transparent edges.

## Concept errors fixed vs Claude versions

1. Lightray: no such ProductionCrate product — the effect is Crates
   Easy Godrays; renamed and rebuilt around its documented controls
   (Length default 100/negative inverts, Threshold Mode, Decay,
   View Rays Solo). Param id `length` is a GLSL reserved word and
   failed pack check; id is `rayLength`, label "Length (%)".
2. HyperGlitch: Amount/Intensity were conflated; now Amount gates
   the glitched fraction of rows/blocks, Intensity scales strength,
   and halftone/stripe styles switch over time as documented.
3. Pixelate: Claude had one shared cell; original is per-channel
   size/rotation/position plus luma-map cell sizing — implemented.
4. Rec Overlay: Claude was a fixed HUD; original is four free text
   elements + border system + Footage FX — rebuilt as such.
5. Rain: Claude leaned on falling streaks; original is droplets on
   glass with refraction/DOF/fog — streaks are now an optional
   extra, default off.
6. Star Flare: Claude used 21 passes; now 3 (extract / streak
   gather / composite) with diffraction frequencies and halo.
7. Unmult: Bias is now the first control; white/colour key modes,
   despill and edge refine added; alpha recovery is exact division.
8. Every plugin: empty first preset set (app rejects at install),
   sparse params/presets — now 50–65 params, exactly 14 presets,
   Default lists all defaults, finishing section last. Stale shader
   files (main.frag, pass3..pass21) removed by the generator.

## Limitations (honest approximations)

- No frame history: VHS/Rec tracking and Rain trails are procedural
  per-frame, not simulated tape/droplet state; droplet pooling and
  merging are faked with coverage max().
- Ring Bokeh gather radius comes from the destination pixel's CoC
  (no scatter), so foreground bokeh does not bleed over sharp
  background the way a true lens blur does; depth is a supplied map
  or radial falloff, not scene depth.
- Height Relight shadows are a heightfield horizon march, not true
  3D occlusion; lights are point lights in layer space.
- Godrays are screen-space: occluders outside the frame or depth
  cannot block rays.
- Rec Overlay text is a 5x7 bitmap font with fixed element strings
  (no custom text); date is fixed, timecode is procedural.
- Long Gradient/Shadow trail softness is mask-based; very long
  trails at low quality can band (quality raises march steps).
- Light Wrap without a background layer wraps a solid colour;
  wrap band is estimated from an alpha ring sample, not a true
  distance transform.
