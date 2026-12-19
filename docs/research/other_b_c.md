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
