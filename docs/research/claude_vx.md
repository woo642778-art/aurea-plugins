# Video Copilot rebuild research (claude-src/vx_all)

Sources consulted 2026-12-19 (vendor pages, tutorials, reviews; techniques
only, no code/presets/assets copied):

- Saber: videocopilot.net tutorial + aj-graphics.org guide, webdew,
  nobledesktop neon workflow, Motion Array review. Confirmed: Effects >
  Video Copilot > Saber; Preset styles (energy/neon/electric/fire...),
  Glow Color/Intensity/Spread/Bias, Core Size, Customize Core (Saber /
  Layer Masks / Text Layer), Start/End Offset trim, Start/End Size,
  Distortion + Flicker sections, Render Settings composite
  (black/transparent). Default promo = blue blade on black.
- Twitch: videocopilot.net/products/twitch/features, educba walkthrough,
  B&H Pro Bundle listing. Six operators (Blur with threshold/transfer/
  aspect, Color colorize+random, Light brighter/darker/both, Scale with
  motion blur + random anchor, Slide with motion blur/tendency/RGB split,
  Time offset), master Enable/Amount/Speed, per-operator on/off + own
  Amount/Speed/seed, Behaviour ease, Border, Freeze Twitch, Twitch Only.
  A twitch = random value at a random time -> implemented as a seeded
  event train per operator: events on a rate grid, each fires with
  Chance probability, random signed magnitude, Behaviour envelope.
- Optical Flares: videocopilot.net product/tutorial pages, jonnyelwyn
  review, editionsphotoart tutorial. Position XY, Center Position,
  Brightness, Scale, Color, Rotation Offset, Flicker, Positioning Mode
  2D/3D/Track Lights, Foreground Layers obscuration (alpha/luma), Flare
  Editor element stack (Glow, Glint, Streak, Rays/Starburst, Halo/Hoop,
  Iris/Multi-Iris ghosts, Orbs, Lens Dirt), chromatic aberration.
  Ghosts lie on the optical axis through the centre, opposite the source,
  polygonal aperture shapes with rim/fill; streak is a thin tapered
  anamorphic line (technique cross-checked against general lens-flare
  references, e.g. ollin.art lens flare notes: ghost chain through frame
  centre, streak from cylindrical glass).
- VC Color Vibrance: name verified with the "VC" prefix (enzeefx,
  vfxfreak listings of the free plug-in). Intense bright colorization
  driven by luminance, alpha creation (unmultiply) from footage/pre-matted
  clips, works on pre-matted clips, fixes faded colours from mask
  feathering. Default = hot orange colorize.
- Heat Distortion: name verified WITHOUT a VC prefix (Video Copilot
  product/blog pages: "Heat Distortion plug-in", Flight Kit). Animated
  heat waves, advanced noise types, wind, heat direction/pattern,
  distortion + heat-blur blend, isolated to exhausts/fire/hot surfaces.
  Implemented as a refraction field pass (gradient + curl of evolving
  fbm/billow/ridged/cellular noise, wind + rise advection) and a refract
  pass where blur follows field strength (mirage softening) plus
  chromatic dispersion.
- Element 3D: postPerspective review, surfacedstudio guide, Creative
  Bloq review, user-guide excerpts. Scene Setup, OBJ/C4D import, extrude
  text/masks (Custom Layers > Path Layer) with bevel roundness/depth/
  extrusion amount, material slots + bevel browser, environment map
  (gamma/contrast/saturation/UV), 5 groups, particle replicator shapes
  (plane/sphere/ring/model points), Particle Look size/tint/rotation,
  noise displacement, animate-in. HONEST LIMIT: AUREA shader3d cannot
  import models or texture assets, so this is a raymarched approximation:
  extruded layer silhouette (blurred-alpha distance + bevel profiles) or
  procedural primitives, one replicator group (grid/ring/sphere/line,
  randomisation, wave, explode, animate-in), procedural materials,
  environment lighting, soft shadows, AO, floor catcher, fog, render
  passes. No model import, no multi-group scene, stated in description.
- Pro Shaders: postPerspective / Creative Bloq: library of ~200 seamless
  material textures (glass, metal, plastic...) + bevel presets for
  Element 3D. HONEST LIMIT: no asset library in AUREA; implemented as 16
  procedural materials (own maths) applied to the layer as a beveled,
  environment-lit plate with separate bevel material, AO, drop shadow,
  glass refraction. Stated in description.

Quality decisions:
- Saber glow = multi-lobe falloff (hot core gaussian, tight glow, wide
  halo, ambient) with Glow Bias shifting tight/wide weight and a falloff
  power, instead of one radial gradient; distortion warps the sample
  point before the SDF so the core itself bends (electric = ridged noise,
  smoke = billow, strands offset copies).
- Twitch timing: probability per event + random magnitude + envelope,
  per-operator rate/seed, so operators desync like the original instead
  of a continuous sine wobble.
- Optical Flares ghosts: polygonal aperture SDF, rim + fill, chromatic
  rim, per-ghost size/hue, strength rising away from centre; streak with
  length breakup; rays with per-ray random lengths; dirt lit by glow.
- Heat: refraction along the noise density gradient plus curl (swirl),
  heat blur only in the strongest pockets.
- Element 3D: sphere-traced SDFs, GGX-ish specular + fresnel environment
  reflection, shadow marching, AO taps; replicator instances culled by
  bounding sphere. Loops capped at 64 steps / 64 instances.
- Every plugin: original controls first in original order with units,
  promo defaults, generic finishing (mix/blend/grade/glow/grain/vignette/
  opacity) last and neutral, 50-65 functional params, 14 presets with
  Default listing all defaults explicitly.
