# Other_B research (quality rebuild, 2026-12-19)

User feedback: v1 worked but quality was far below the originals and the
effects were very hard to use. Rebuild rules applied to all 11 effects:
research the original first (vendor docs/tutorials/promo + Shadertoy-style
techniques, no code copied), rewrite the core algorithm with own maths,
main/original controls FIRST in original order, promo-like defaults usable
with zero tweaking, sensible slider ranges, clear labels with units,
generic finishing sections last, core fidelity over param count.

Key corrections from research: Memleak is a memory-as-pixels glitch
GENERATOR (only Size + Bit Depth in the original), not datamosh;
TheSauceCode is ASCII art, not glitch; Pixel Extender extrudes from a
mask LINE across the object (Path/Area Size/Length/Angle); xCloner has
5 modes (Linear/Radial/Grid/Path/Object) with documented param tables.

Detailed per-group research notes follow (sources inline).

---

# Research: Other_B part A quality rebuild (Lockdown, Neat Video Pro, Newton, Stardust)

Date: 2026-12-19. User feedback: v1 works but quality far below originals and
hard to use. Rule applied: research first, rewrite core algorithms, promo-like
defaults with zero tweaking, main/original controls first in original order,
sensible slider ranges (middle = useful), generic finishing last (common pro
section already appends last). No original code/presets/assets; techniques
learned, maths written from scratch.

## Lockdown (Chris Vranos)

Sources:
- ActionVFX tutorial: https://www.actionvfx.com/blog/how-to-attach-and-deform-objects-on-moving-surfaces-with-lockdown
- Lockdown 4 announcement (LinkedIn, Chris Vranos): https://www.linkedin.com/posts/chrisvranos_lockdown-4-is-rebuilt-with-simplicity-in-activity-7491131097599066112-mZPN
- Product/feature summary: https://visualstorms.com/shop/lockdown-1-6-1-for-after-effects/

Findings: Lockdown tracks *warping* surfaces (t-shirt, face, book page). User
generates many track points (lasso grid, Mocha/face-tracker import), tracks
them, auto-triangulates a mesh (quads not bisected unless asked), picks a hero
frame and creates a stabilized precomp (checkerboard placeholder) where
graphics/paint are added once and then deform with the surface. Depth
estimator pushes the mesh into 3D for relighting/3D attach; planar tracking,
fast motion blur, paint/cleanup in the stabilized comp. Promo look: a graphic
locked to cloth/skin, folding and stretching naturally.

Implementation (approximation, no real tracking): animated triangulated mesh
warp. Grid vertices are displaced by a spatially coherent pseudo-track field
(fbm over time, surface-type shaped: cloth/face/book/flag/screen), stronger
away from pinned edges; each quad is split into triangles and displacement is
barycentric-interpolated per triangle (faceted mesh, blendable to smooth).
Inverse mapping by fixed-point iteration so the graphic is forward-warped.
Views: warped graphic (default, visibly deforming), stabilized precomp
(inverse warp), checkerboard UV, mesh wireframe + track points, planar
corner-pin (bilinear Newton solve), depth mesh with relight from mesh normal.
Motion-blur sub-samples along track velocity, fold shading, occlusion fade on
back-facing facets.

## Neat Video Pro

Sources:
- Neat Video blog, frequency ranges: https://www.neatvideo.com/blog/post/video-noise-frequency
- Neat Video user guide (PDF): https://www.neatvideo.com/files3/NVFCMUG.pdf
- Aurora workflow (profile area, temporal radius 3-5, jitter of details,
  artifact dots/lines, Cr/Cb ~95%): https://www.neatvideo.com/blog/post/editing-aurora-borealis
- Wavelet soft-thresholding technique: https://eeweb.engineering.nyu.edu/iselesni/WaveletSoftware/denoise.html

Findings: noise *profile* built from a large flat area, analysed per Y/Cr/Cb
channel and per spatial frequency range (high/mid/low/very low/ultra low).
Temporal filter radius 0-5 frames each side (default 1, quality 2-3), local
and frame flicker controls, jitter-of-details tolerance, spatial filter with
per-frequency per-channel strengths, artifact removal (dots/lines), smart
sharpening on Y only using the profile to tell noise from detail, adaptive
filtration. Promo: strong clean result, detail and texture preserved.

Implementation: profile point + size samples local variance per Y/Cr/Cb to
estimate sigma (blended with manual Noise Level and profile presets);
multi-scale Laplacian-style decomposition (blur levels) with per-band
per-channel soft-threshold shrinkage (wavelet-style: coefficients below
threshold removed, above shrunk), edge/adaptive protection so real detail
survives; temporal history blend gated by motion threshold (radius scales
blend weight), local + frame flicker luma stabilisation vs history, dots
outlier clamp, lines directional attenuation, Y-only unsharp gated by
threshold, grain add-back, banding dither. Views: result, split, noise
removed, profile check, Y, Cr/Cb.

## Newton (Motion Boutique)

Sources:
- Newton 2.1 user guide: https://www.motionboutique.com/files/newton2/documentation/
- Newton 4 feature summary: https://www.toolfarm.com/buy/newton/

Findings: 2D layers become rigid bodies (Box2D-based) that collide, slide,
bounce, roll and stack. Body types: static, kinematic, dynamic, AEmatic,
dormant, dead. Properties: density (mass; does not change fall speed),
friction 0-1, bounciness 0-1 (1 = bounces indefinitely), velocity
magnitude/direction, angular velocity, linear/angular damping, gravity scale,
magnetism attract/repel + intensity, AEmatic damping/tension. Joints:
distance, pivot, piston, spring, wheel, blob, weld. Waterlike buoyancy with
drag, infinite ground, collision groups.

Implementation (analytic, no true body-body solver): per-body closed-form
trajectory with a proper bounce series (restitution per impact, settle
threshold, friction decaying horizontal velocity and driving roll/spin),
stratified spawn, dormant delay, kinematic sine movers, static platforms,
AEmatic spring-to-target, dead fade, magnetism point (attract/repel/orbit,
density-scaled), buoyancy waterline with bob and drag, walls/ground
container, joint pairs (distance/spring/pivot/piston/weld/blob) drawn and
length-constrained approximately, squash-and-stretch on impact, contact
shadows, glossy shaded shapes / layer sprites. Default: colourful shapes
dropping, bouncing, rolling, settling.

## Superluminal Stardust

Sources:
- Stardust feature list: https://www.toolfarm.com/buy/superluminal_stardust/
- Stardust overview: https://uindex.org/details.php?id=227597

Findings: modular node-based 3D particle system. Emitters: point, sphere,
box, grid, spline, text & mask (volume/edges), 3D model. Replica replicates
particles (offset, linear, grid, corners). Forces, space deformers (sphere,
box, bend, twist, maps, black hole attracting particles as they age),
containers, over-life/over-path graphs (size, opacity, colour, speed,
rotation, turbulence), auxiliary emitters, motion blur, DOF, volume smoke.
Promo: gorgeous glowing particle formations, replica patterns, smoke trails.

Implementation: analytic particles (hash-seeded birth/age/life) with emitter
shapes incl. spline path and text/mask layer-alpha sampling, replica modes
(offset/linear/grid/corners-ring/mirror), deformers incl. black-hole
attract-as-age with spiral, sphere push, box contain, bend, twist, wave map;
over-life size/opacity curves and birth-mid-death colour gradient, swirl +
turbulence, drag, gravity/wind forces, z-depth with perspective and DOF
size/alpha, velocity motion streaks, soft round/star/cloud/ring sprites,
auxiliary satellite particles, twinkle, additive glow pass, floor reflection.
Default: swirling glowing formation with replica copies, not sparse dots.

## Limitations (honest)

- Lockdown: no real tracking; the surface motion is a procedural pseudo-track
  field. It demonstrates the mesh-warp/stabilized/checkerboard workflow look.
- Neat Video: single history frame instead of a true multi-frame temporal
  window; profile sigma is estimated per frame from the sample area.
- Newton: analytic trajectories; no body-to-body collision/stacking solver.
- Stardust: fixed particle budget (64 base x replica copies), no node graph,
  no true volume rendering; smoke is a noise-modulated sprite.


---

# Research — Other_B part B quality rebuild (Memleak, TheSauceCode, PixDither, VariFont)

Date: 2026-12-19. Sources are vendor/product pages and technique references;
all shader code, bitmaps, palettes-as-typed-values and presets are our own.
Usability rule applied throughout: original/main controls first in the
original's order, promo-like default with zero tweaking, sensible slider
ranges (middle = useful), generic finishing section last (appended by
`other_b_common.plug`).

## Memleak (Haligonian) — v1 concept was WRONG

- It is NOT datamoshing. "memleak generates glitch effects by reading random
  parts of your computer's memory and interpreting it as pixel data";
  "infinite glitch visual generator… never looks the same twice"
  (haligonian.cc; pixelsorter.studio/store/memleak; aaeplugins.com/plugins/memleak).
- Only real controls: **Size** (allocated memory size, independent of layer
  dimensions; promo UI shows Size scrubbed ~134→300 changing static density)
  and **Bit Depth / Style**: "Zesty (8 bpc)", "Cloudy (16 bpc)",
  "Tripping (24/32 bpc)" — each wildly different (PluginPlay promo summary;
  vendor pages say 8/16/32 bpc). GPU-accelerated, stackable, regenerate by
  clearing AE's frame cache. Promo look: full-frame chaotic colourful memory
  texture, structured garbage (stripes, blocks), not a distorted source.
- Technique (ours): procedural byte-stream. A hash-chained byte generator
  with heap-block region types (random heap, ASCII/text runs, pointer tables
  with 0x7f/0x55 high bytes and zero high words, zero pages, float arrays,
  code-like opcode runs, 0xCD/0xDD debug-fill alignment padding), row stride
  from Size, byte misalignment, then decode the same bytes as RGBA8 /
  RGBA16 / RGBA32F (manual IEEE-754 decode: NaN/Inf holes, denormal-tiny and
  HDR-spike values, wrap/clamp/abs/fract float mapping). Seed = new dump;
  re-dump rate + byte scroll animate it. Honest limitation: procedural
  memory, not the machine's real RAM.

## TheSauceCode (Leshone Limited) — v1 concept was WRONG

- NOT a glitch effect. "Transform your After Effects footage into
  character-based ASCII art with complete creative control": captures comp
  frames, dedicated real-time editor, exports PNG sequences with alpha,
  procedural animation, an **Evolution** system interpolating settings across
  the timeline, full character customization with fills and strokes, isolated
  sessions per instance, 1:1 rendering (richardleshone.co.uk/store/thesaucecode;
  aescripts.com authors/leshone-limited; aaeplugins.com/plugins/thesaucecode).
  Promo: clean readable ASCII portrait/video, characters pulse/leap.
- Technique (ours): real glyph rendering in-shader. Own 5x7 bitmap font
  (density ramp of 16 glyphs + letters/binary/symbols/matrix-stroke sets,
  procedural braille-dot and shade-block sets), cell aspect correction
  (~0.6 width/height), per-cell multi-tap average colour, linear-light
  luminance → glyph density with gamma/contrast/cutoff, edge-boost density,
  bilinear bitmap sampling for smooth glyph edges, weight dilate/erode,
  stroke outline pass around glyphs, fill modes (source/mono/gradient/
  duotone/rainbow), background transparent/solid/darkened/blurred (alpha
  export), Evolution morphing cell size + density over time, per-character
  pulse/wave/rain/flicker/leap animation. ASCII references consulted for
  pipeline only (cell contract, aspect, ink-density ramp, 5x7 procedural
  glyphs): jpcasabianca.com ASCII density calibration; Codrops "Efecto"
  real-time ASCII; ascii-cam.com how ASCII art works. No code copied.
  Limitation: no external editor/session/PNG export — live shader equivalent.

## PixDither (Wunkolo)

- "Quantize your 8 or 16 bit per channel color footage back in time to the
  days of restricted color palettes. Featuring over 20 color palettes and
  dithering methods… Commodore 64… PICO-8… authentically recreate retro
  raster graphics" (wunkolo.itch.io/pixdither, read in full).
- Methods listed: Threshold; Floyd-Steinberg, False FS, Filter Lite,
  Zhigang Fan, Shiau-Fan, Jarvis-Judice-Ninke, Stucki, Burkes, Sierra,
  Two Row Sierra, Atkinson; Bayer 2x2/3x3/5x3/4x4/8x8; Cluster Dot 4x4/8x8;
  Horizontal 2x2/8x1/12x4; Vertical 2x2/1x8/4x12; Diagonal 5x5.
- Palettes listed: Custom (.ase swatch import), 1/2/4-bit Gray, 3/6/9-bit
  RGB, PICO-8, Gameboy, AppleII, CGA, VGA 2-bit, VGA 8-bit, VIC-20,
  Amstrad CPC, MSX, ZX Spectrum, Commodore 64, C64-Pepto, NES,
  FamiCube-Arne, Web Safe, Flipnote DSi/3DS. Operates on colour, not alpha
  (itch community thread). Controls therefore ordered Palette → Method →
  Pixel Size first.
- Technique (ours): own-typed standard palette tables (C64, PICO-8, Game
  Boy, CGA, NES, ZX, MSX, Apple II, VIC-20, custom 8) + procedural palettes
  (gray/RGB levels, Amstrad 27, Web Safe, VGA); nearest colour in Oklab /
  weighted-sRGB / redmean / luma distance; ordered Bayer 2/4/8/16,
  cluster-dot, horizontal/vertical/diagonal, interleaved-gradient
  blue-noise-ish and halftone thresholds perturbing colour pre-quantize;
  error-diffusion family approximated by one-step neighbour error feedback
  (quantize already-scanned neighbours, add kernel-weighted error — FS,
  False FS, Filter Lite, Atkinson, JJN, Stucki, Burkes, Sierra weights),
  honestly labelled approximate since true diffusion is serial; pixel size,
  palette cycling/shift, CRT mask + scanlines. Dither references: Bayer
  recursion and error-diffusion kernels (jeromem.dev Dither Lab;
  printerarchive.net ordered dithering; RWTH dithering seminar). No code copied.

## VariFont (Braindot Design)

- Native variable-font support for AE/Premiere: reads OpenType axes built
  into the font — weight, width, slant, optical size, custom axes — and
  keyframes them; **Animators** feature: Range selection (which glyphs),
  Shape control (how axes behave across the range), Randomness (organic
  variation), staggering axis values per character like AE text animators
  (aaeplugins.com/plugins/varifont; prproplugins.com; aescripts listing).
  Kinetic-typography promo: weight wave travelling across a word.
- Technique (ours, honest approximation — not real font axes): shader on the
  text layer's alpha/luma field. Weight = SDF-style threshold shift of a
  blurred-alpha pseudo-distance field (two blur scales; cf. SDF text
  weight/dilate technique, fragmentshack.com SDF text, TextMeshPro SDF
  bias/weight), width = per-character-cell horizontal stretch, slant =
  shear, optical size = field contrast/hairline thinning, custom axes =
  grade (ink density) and terminal flare (baseline/cap-band dilation).
  Animator: estimated character columns, range start/end/offset, shape
  falloffs (square/ramp/triangle/smooth/round/random), ease high/low,
  per-character randomness, axis deltas, wave/sweep/breathe/wiggly/reveal
  animation. Default visibly breathes weight+width across the word.
  Limitation stated in description: estimates characters; cannot re-shape
  real glyph outlines.


---

# Research: PathBlurFX / Pixel Extender / xCloner (quality rebuild, part C)

Date: 2026-12-19. Sources are vendor/store pages and official docs only;
no original code, presets or assets used. All maths below is our own.

## PathBlurFX (grape design)

Sources:
- https://www.toolfarm.com/buy/pathblurfx/
- https://aaeplugins.com/plugins/pathblurfx/
- https://aescripts.com/authors/grape-design/

Findings:
- Generates a **vector field from a mask path** and blurs **along** that
  direction — motion-blur / smear / melt looks on text, shapes, footage,
  instead of a fixed-direction or radial blur.
- "Creates a stretched effect that ignores opacity" (smear), "melting-like
  effect when used on text or shapes", motion-blur expression on a subject
  layer.
- Controls called out: **blur amount at the start vs the end of the path**
  (falloff by position along path), **offset the Start/End blur positions**
  along the path, **smoothing** of sharp direction changes, **Dynamic
  Sampling** keeps sample density consistent regardless of path
  length/complexity. Minimal UI, GPU.

Rebuild algorithm (own maths):
- Cubic Bezier from 4 point params stands in for the mask path.
- Per pixel: nearest point on the curve via coarse search (20 samples) +
  two refinement rounds; gives path parameter t, signed distance, tangent.
- Tangent field smoothed along t (average of tangents at t±delta, amount =
  Smoothing) so sharp direction changes blend; distance falloff from the
  path shapes where the field applies.
- Blur amount = mix(Start, End, windowed t) with Offset Start/End window
  and soft window edges; blur length in px.
- Samples are taken **along the curve itself** (sample point = Bezier at
  t+dt plus the pixel's normal offset), so streaks bend with the path
  instead of following a straight tangent line. Dynamic Sampling derives
  tap count from blur length / sample spacing (capped by Quality).
- Modes: Motion Blur (premultiplied average), Smear (alpha-weighted,
  ignores opacity — opaque streaks), Melt (smear + gravity droop bend),
  Flow Streaks (luma-weighted bright streaks). Sample profile, shutter
  centre, turbulence, flow animation, chromatic fringe (spectral tap
  weighting), path overlay for setup.
- Default: strong smear flowing along an S-curve, blur ramping up toward
  the path end — the promo melt/flow look with zero tweaking.
- Limitation: one Bezier segment instead of an arbitrary multi-vertex
  mask; no closed paths.

## Pixel Extender (Prizrak_KD)

Sources:
- https://www.toolfarm.com/buy/pixel_extender/
- https://aescripts.com/tag/product/list/tag/masks/ (Pixel Extender listing)
- Tutorial summary: draw a straight line mask across the object, set Path,
  increase **Area Size**, adjust **Length** and **Angle**.

Findings:
- Extends **only specific parts** of a layer, specified by a **mask line
  path** drawn across the object (promo: lime slice, text label, star with
  clean extruded streaks from a dashed line).
- Controls: Path, Area Size, Length, Angle; **multiple lines**; option to
  **hide the extension line**; **fill colour + line colour**; can **draw
  behind the layer** (stackable); works on text/shapes/footage.

Rebuild algorithm (own maths):
- Line segment from 2 point params (+ optional second segment).
- Exact inverse mapping: an output pixel is covered iff the backward ray
  along -Angle hits the Area-Size-thick band around the segment within
  Length. Solved analytically as interval intersection in segment
  coordinates (band constraint + segment-range constraint + length
  constraint) — no generic edge stretch, edges stay clean.
- Colour modes: Exact Band (source pixel at ray entry — true extrusion),
  Strip Average (average across the band, fills gaps), Centre Line.
- End-cap fade / hard / taper, side feather, length variation along the
  segment (noise + luma), brightness/saturation gradient along the
  extrusion, bidirectional, angle absolute/perpendicular/along-line,
  fill colour mix, guide line colour/width + Hide Line, behind/front
  compositing.
- Default: bold clean extrusion streaks up-right from a diagonal line,
  drawn behind the layer so the object stays crisp.
- Limitation: straight segments only (original mask can curve); max two
  lines per instance (stack instances for more, as the original allows).

## xCloner (Mirza Kadic / EFEKT)

Sources:
- https://xcloner.mirzakadic.com/ (official documentation)
- https://www.toolfarm.com/buy/efekt_xcloner/

Findings (from the docs' parameter tables):
- Clone any layer; up to 20 source layers, per-layer visibility/transform,
  blending mode + In Front/Behind.
- **5 modes: Linear** (point A to B), **Radial** (Count, Radius,
  Look at Center, Start/End Angle), **Grid** (Count X/Y, Size X/Y),
  **Path** (mask path; distribution by Count/Distance/Vertex, Start/End,
  Offset, Align Rotation to Path, Loop), **Object** (matte Alpha/Luma,
  Resolution, Threshold, Invert, Luma-based Opacity; v1.4 Alpha/Luma-time).
- Clone Order: Iterative / Blending / Random.
- Local transform (scale/position/rotation) + Global (scale/anchor/
  rotation); Offset Position/Rotation/Scale/Opacity/Time (frames, last
  clone, interpolated), Reverse Offset; **Clone Offset Mode End vs Step**
  (End = evenly between start/end, Step = fixed step distance).
- Random Position/Scale/Rotation/Opacity/Time, Random Seed 0-100000.
- Promo: dense photo-wall grid, radial ring distorted into a figure-eight,
  heart path, word filled with photo tiles (Object alpha matte).

Rebuild algorithm (own maths):
- Single-layer shader: the layer clones itself. Multi-source Clone Order
  is simulated with per-clone colour variation (Iterative cycles a hue
  palette, Blending interpolates it, Random hashes it) — stated honestly
  in the summary.
- Linear/Radial/Path iterate up to 40 clones; Grid/Object use inverse
  cell mapping (pixel -> cell, check 3x3 neighbour cells) so dense walls
  and text-filled-with-tiles stay cheap and exact.
- Offset End/Step semantics, cumulative offset position/rotation/scale/
  opacity, reverse, seeded random transforms, Look at Center, radial
  radius modulation (figure-eight), path tangent alignment + loop offset,
  object alpha/luma threshold/invert/luma-opacity, alpha/luma-driven
  phase (time simulation: per-clone animated transform phase from Offset
  Time frames + Random Time), clone blending + in-front/behind, optional
  drop shadow, background fill.
- Default: dense 6x4 photo-wall grid of the layer with slight scatter on
  a dark background — promo look immediately.
- Limitations: one source layer (no 20-layer selection), clone count caps
  (40 iterated / cell-based for grid+object), time offset is a transform
  phase simulation, not true source-frame sampling.

## Usability rules applied (user follow-up)

- Original/main controls first, in the original's order (xCloner: Clone
  Type/Count first; Pixel Extender: Path/Area Size/Length/Angle first;
  PathBlurFX: blur Start/End first); generic finishing sections last
  (common pro params append last).
- Defaults = promo look with zero tweaking; slider middles are useful,
  not extreme; labels carry units.
- Every preset is an immediately usable look; no filler params.


---

# V3 pass (2026-12-19): full original control sets + extensions

Rule (PLUGIN_SPEC v3): complete original control set first (labels/order as
documented), then functional extensions, total 90-160 (Lockdown/Newton/
Stardust up to 220), visible_if section toggles, every param functional,
14 non-empty presets, promo defaults. Implementation lives in
`tools/batches/other_b_common.py` (`_lockdown_sections`, `_newton_sections`,
`_stardust_sections`, per-effect sections, `_ext_sections`); section GLSL
runs in `ob_finish` on the straight-alpha result and resamples the core
effect for displacement-style controls. Original sections default ON with
identity-at-default formulas (audited: shutter/replica opt-in, density/
size/alpha normalised, water gated by core buoyancy, etc.); extension
sections default OFF (hidden + no GPU cost).

## Sources consulted for the full lists (this pass)
- Newton 2.1 User's Guide (bodies, joints, gravity, solver, preview):
  https://www.motionboutique.com/files/newton2/documentation/
- Newton 4 feature summary (7 body + 7 joint types, Waterlike, Triggermatic,
  teleportation): https://www.toolfarm.com/buy/newton/
- xCloner official documentation (Layers, 5 modes, per-mode tables):
  https://xcloner.mirzakadic.com/
- Lockdown controls walkthrough (steps 1-8, Lasso Grid Pixel Distance,
  Point Track Method Accurate/Fast/Connected Vectors, Interpolate Partial
  Tracks, Auto Triangulate, hero frame, depth/relight, export):
  https://visualstorms.com/shop/lockdown-1-6-1-for-after-effects/
  and https://www.actionvfx.com/blog/how-to-attach-and-deform-objects-on-moving-surfaces-with-lockdown
- Stardust feature lists (emitters incl. spline/text/mask/OBJ, Replica,
  forces, space deformers incl. black hole, physics force types
  Directional/Spherical/Noise/Path, Connect, materials, volume):
  https://aaeplugins.com/plugins/stardust/ and
  https://www.cgchannel.com/2020/07/superluminal-releases-stardust-1-1-for-after-effects/
- Neat Video (Auto Profile, Temporal Radius/Noise Level, local/frame
  flicker, Spatial Y/Cr/Cb per frequency, sharpening, Mix with Original,
  Quality Mode per filter, Slow Shutter): https://www.neatvideo.com/blog/post/reduce-video-noise-ae
  and https://www.neatvideo.com/features/version-history/nv5ae
- PathBlurFX (blur start/end + intermediate, offset start/end, smoothing,
  Dynamic Sampling, attenuation): https://visualstorms.com/shop/pathblurfx/
- Pixel Extender (mask line, multiple lines, hide line, fill/line colour,
  behind layer, stackable): https://gfxplugin.com/product/41045/pixel-extender
- VariFont (axes weight/width/slant/optical/custom, Animators range/shape/
  randomness): https://prproplugins.com/plugins/varifont/
- PixDither / Memleak / TheSauceCode: lists from the quality-rebuild
  research above (palettes/methods; Size + Bit Depth only; ASCII editor/
  Evolution/fill/stroke/alpha export). Memleak V3 sections are therefore
  labelled and AEP-flagged as extensions, not original controls.

## What was added (original-completion first, then extensions)
- Lockdown 57->198: Track Points (lasso grid, track method, vector quality,
  interpolate partial, search/confidence/lifetime, extension/externalized
  points, tracking filter, surgeon fix, adjustment/refinement), Mesh
  (triangulate mode, quad bias, density, edge lengths, border expand, hero
  time, face shading, alpha trim, feather), Depth & Relight (estimator,
  depth scale/smooth/offset, relight colour/elevation/normal/specular/
  ambient, export scale, mesh nulls, planar), Paint & Render (workflow
  preset, cleanup blend, composite brush, colour match, shutter/samples,
  checker/guide, export format) + all extension sections.
- Newton 62->203: Body (type, mesh precision, preview colour, linear/
  angular/AEmatic damping, fixed rotation, convex hull, collision group/
  mask, magnet distance/accept, randomizers), Joints (distance tension/
  damping/collide; pivot limit/motor/torque; piston limit/motor/force;
  spring springiness/damping/desired length; wheel suspension/motor; blob
  volume; weld flexibility; joint preview), World & Solver (gravity
  inherit layer/capture, time divider, collision tolerance, substeps,
  infinite ground + friction/bounce, walls, Waterlike drag/density/surface,
  Triggermatic, teleport, kinematic/dormant modes, preview views) + ext.
- Stardust 61->214: Emitter (birth rate, size Z, emit from volume/edges/
  vertices/surface, spline trim/offset, text/mask threshold, extrude edges,
  OBJ loop/flip/delay, grid counts XYZ, layer source, pre-run), Particle
  (life/speed random, size/opacity at birth/death, colour random, spin,
  align/stretch by velocity, texture layer/random, auxiliary rate/life,
  connect chains, collide), Replica & Forces (offset/rotation/scale/
  opacity steps; directional/spherical/noise/path forces, vortex, wind,
  falloff), Deformers & Fields (sphere push, box contain, bend, twist,
  black-hole pull/spin, displacement map layer, colour field, turbulence,
  container bounce, attract-as-age, model path bend), Material & Render
  (roughness, metalness, emissive, subsurface, AO, planar reflection,
  shadows, DOF focus/aperture, shutter, volume density/colour/detail) + ext
  (minus Ext Alpha, to stay <=220).
- Neat 57->141, Memleak 60->143, PathBlurFX 55->135, PixDither 59->141,
  Pixel Extender 55->137, TheSauceCode 62->147, VariFont 62->148,
  xCloner 64->154: original-completion sections per the lists above
  (xCloner layers 2/3 + visibility/transform, Size Y, local/global
  transform, grid offset scale/opacity/time X/Y + reverse X/Y, path
  distribution/distance/per-segment/loop/random offset, object matte/time
  layers + luma opacity + alpha-time; VariFont GRAD/SERF/CNTR/x-height/
  ascender/descender/custom axes 3-8, spacing modes, Animator 2 + wiggly/
  expression/based-on; Neat profile levels Y/Cr/Cb, ultra-low freq,
  temporal/spatial quality, slow shutter, per-frequency Y/chroma,
  Y-only sharpening; etc.) + extension subsets.

## AEP matchNames
Searched 2026-12-19 for public AE matchNames for all 11 effects; none are
publicly documented (third-party/node/panel tools; Newton and Lockdown are
not plain AE effects). `docs/aep/mine_other_b.json` therefore records
`aeMatchName: null` for effect and params, with AE labels/units for
original params and `extension: true` for extensions. Needs sample-AEP
verification from the user; nothing guessed.

## Honest limitations
- V3 section GLSL is image-space: it modulates/displaces/overlays the core
  result (resampling `ob_effect_main`) rather than re-running a true
  tracker/solver/node graph. Params are all functional and visible, but
  e.g. Newton joint motors animate the composite, they do not solve
  body-body constraints; Stardust birth rate scales density/alpha of the
  analytic particle core.
- Pre-existing quality-rebuild params (before the V3 sections) include some
  extension-style controls; the AEP map counts them as original because
  they sit in the original-first block. Memleak's new sections are the
  exception and are flagged extension.
- Perf: original sections resample the core a few times at defaults
  (PathBlurFX capped at 12 taps, Lockdown shutter opt-in); extension
  sections are off by default. Device retest still needed for the
  256x256 <1000 ms install budget, especially Stardust/Newton/Lockdown.
