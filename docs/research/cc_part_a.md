# CC part A research (Ball Action, Bubbles, Drizzle, Glue Gun, Hair,
# Mr. Mercury, Particle Systems II, Particle World, Pixel Polly, Rainfall,
# Scatterize, Snowfall)

Method: existing manifests in `claude-src/cycore_cc_all/<slug>/plugin.json`
(previous Claude build: original AE control names/order, only 2-28 params,
0-4 presets) cross-checked against web docs/tutorials below. Original
controls kept first, in original order, with original labels/ranges;
extensions follow; common finishing appended by the framework. Promo
defaults are used only where the original default is identity/invisible
and are noted per effect. No original or Shadertoy code copied; all maths
is own analytic per-pixel gather (bounded loops, no simulation state).

Sources consulted (2026-12-19):
- Simulation effect control tables (names, menus, defaults, ranges) for
  Ball Action, Bubbles, Drizzle, Hair, Mr. Mercury, Particle Systems II,
  Particle World, Pixel Polly, Rainfall, Scatterize, Snowfall:
  https://wiki.methodox.io/Editors/DivookaMotionEditor/Effects/Simulation/index.html
  (simplified menus in places; fuller menus from the existing manifests
  were kept where they match the AE panels, e.g. Ball Action Twist
  Property, Rainfall/Snowfall Extras, PSII Opacity/Color Map).
- AE 24.2 CC Ball Action rework (Coloring, Shading -75, Scatter Motion,
  Displace + Displace Property added; Instability State renamed):
  https://code.reedpeople.com/tehgreedo/effectcraft/src/commit/26dc7b3a5e6a40e13c83665dffaf5fc41aedf7bf
  and tutorial usage (Grid Spacing 3-15, Ball Size 20-100, Scatter ~1000
  for explosions, X15Z/XY15Z = Z rotates 15x per X/XY rotation):
  https://community.adobe.com/questions-529/cc-ball-action-effect-49138
- Cycore FX manual (Glue Gun concept: brush paints blobby reflective
  glue/toothpaste along animated Brush Position; Paint Style Plain =
  static toothpaste, Wobbly = liquid moving stroke; Simulation menu
  contents): http://cycorefx.com/downloads/cfx_hd_std/CycoreFX%201.6%20Manual.pdf
  and HD manual: http://www.cycorefx.com/downloads/cfx_hd_std/CycoreFX%20HD%201.7.1%20Manual.pdf
- CC Mr. Mercury usage (Producer, Direction, Velocity, Birth Rate,
  Longevity, Gravity, Extra, Animation, Blob Influence, Influence Map
  Blob In for transitions, Blob Birth/Death Size):
  https://creativecow.net/forums/thread/cc-mrmercury-as-transitionae/
- CC Particle World structure (Birth Rate/Longevity, Producer Position +
  Radius X/Y/Z, Physics Animation/Velocity/Gravity/Resistance/Extra,
  Particle Type/Birth+Death Size/Color/Transfer, floor, camera; smoke =
  Direction Axis + negative Gravity + Faded Sphere growing):
  https://eduhakimov.github.io/animatsiya/en/2_Laboratoriya_ishlari/20_Particle_systems_yordamida_tutun_yomgir_olov_yoki_chang_effe.html
- CC Pixel Polly (shatters layer into polygons; Grid Spacing = piece
  size, Force Center = explosion origin, Force + Direction Randomness):
  https://www.beanmediaproductions.com/project/how-to-use-cc-pixel-polly-in-adobe-after-effects/
- Adobe Help simulation overview (CC Rainfall/Snowfall replace obsolete
  CC Rain/Snow; common Light/Material controls):
  https://www.manua.ls/adobe/after-effects/manual?p=558

Concept notes / fixes vs the previous build:
- Ball Action: grid of sphere-shaded balls sampled from the layer;
  Scatter offsets balls (Instability State = scatter phase, Scatter
  Motion extension animates it), Twist rotates ball positions by a
  per-ball property value, Rotation Axis foreshortens/rotates the grid
  in pseudo-3D with depth-scaled ball size. AE 24.2 Coloring/Shading/
  Displace(+Property) added as first extensions. Gather is 5x5 local
  cells + 24 ring candidates so large Scatter still finds balls.
- Bubbles: hash-grid bubbles rise with wobble sway + elliptical squash;
  inside each bubble the layer is reflected (Inverse = flipped through
  centre, World = chrome-ball mirror), plus soap-film iridescence, rim
  and glint. Wobble Amplitude default corrected 6 -> 5, Shading Type
  default None (was Lighten).
- Drizzle: expanding ring-wave height field from hash-placed drips
  (analytic gradient), refracting the layer with Blinn-Phong glisten and
  splash crowns. Defaults corrected to panel values (Longevity 1,
  Displacement 5 -> promo 14, Ripple Height 30, Light Height 25,
  Ambient/Diffuse 0, Specular 20, Roughness 0.05 on the 0.001-0.5
  scale). Optional falling rain streaks are an extension.
- Glue Gun: NOT an alpha-edge effect. Original paints a blobby
  reflective stroke following keyframed Brush Position. AUREA has no
  keyframe-trail state, so the stroke is reconstructed analytically as a
  metaball trail along a path from Stroke Start (extension) to Brush
  Position, revealed over Time Span; Path Style extensions (Arc, Sine
  Writing, Circle, Lissajous) give writing-like strokes. Plain = static
  toothpaste, Wobbly = blobs orbit the path. Reflection mirrors source.
- Hair: strands grow from roots where source alpha / Hairfall Map
  passes, droop under Weight, curl, wind sway, anisotropic-ish tangent
  shading, root-to-tip taper/tint. Defaults corrected (Weight 0.2,
  Density 100, Color #594026, Brightness 100 added, Color Inheritance
  0 -> promo 55). There is no Map Property in the original Hairfall Map
  group, so it was removed; map value is luminance/alpha of Map Layer
  (or source), Map Softness blurs it.
- Mr. Mercury: metaball field from up to 64 analytic blobs emitted in
  the Producer ellipse; Animation menu velocities (Explosive, Twirl,
  Vortex, Fire, Direction, Jet, ...), gravity/resistance, Influence Map
  threshold shaping (Blob out/in/in&out/sharp/constant), refraction by
  field gradient, metal specular. Radius defaults kept from existing
  build (40/40).
- Particle Systems II: up to 64 analytic particles, full Particle Type
  menu as SDF sprites (Line streak, Star, shaded/faded spheres, Bubble,
  polygons, Cube/TetraHedron facets, Lens family refracts), Opacity Map
  and Color Map (incl. Origin = colour at birth point), Transfer modes.
  Composite With Original is an extension (original replaces the layer).
- Particle World: 3D producer + own Effect Camera (Distance/Rotation/
  FOV), perspective projection, floor grid, Floor is Ice/Glue/Bounce
  (analytic), depth-cue fade/fog, textured types sample Texture Layer.
  The full original panel exceeds the 65-param budget, so Options-dialog
  items were trimmed: Direction/Gravity axis vectors became a single
  Direction Angle extension, custom opacity/color maps, Scatter,
  Texture Time, Initial Rotation, Bounce Random/Spread and Depth Cue
  Distance were dropped (behaviour approximated in-shader).
- Pixel Polly: pieces blown from Force Center with falloff, gravity,
  spinning/flip shading, depth sort. Defaults corrected (Force 100,
  randomness 10, Grid Spacing 10, Object Polygon; Spinning promo 90).
  Gather is 5x5 local + 24 ring candidates along the travel direction.
- Rainfall: 3 depth layers of falling streaks, wind slant, Refracting
  vs Soft Solid appearance, Influence (luma-driven opacity), Embed
  Depth occlusion approx., ground splash rings. Defaults corrected
  (Color #CCCCCC, Size promo 1.6, Spread promo 15).
- Scatterize: original label is "Scatter" (was "Amount"), default 0 is
  identity so promo default 65. Pieces scatter/twist (Right Twist for
  rightward pieces, Left Twist for the rest), transfer modes incl.
  Alpha Add; 5x5 + ring gather.
- Snowfall: 3 depth layers of tumbling flakes (Flake Flatness squash,
  stochastic wiggle), crystal/puff/disc shapes, ground accumulation.
  Defaults corrected (Speed promo 160, Wind 25, Variation Wind 50,
  Spread promo 15, Wiggle Amount 2/Frequency 1, Transfer Composite).

Limitations (honest): no simulation state, so particle counts are capped
at 64 analytic particles/blobs per pixel gather (Birth Rate x Longevity
maps onto that cap); Ball Action/Pixel Polly/Scatterize gathers can miss
pieces displaced far beyond the ring-candidate reach at extreme values;
AE Lights / comp camera have no AUREA equivalent (Using = AE Lights
falls back to a point light at Light Position; Particle World uses its
own Effect Camera); Glue Gun stroke follows the analytic path, not a
recorded brush trail; Hair strand count is bounded by the 7x7 root
gather, so very long hair at high density thins out.
