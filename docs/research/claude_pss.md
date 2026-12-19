# Pixel Sorter Studio bundle — research notes (claude_pss)

Vendor: Pixel Sorter Studio (Vincent Raineri). All nine effects live in the
AE effect category **Pixel Sorter Studio**, so that is the category used here
(19 chars). Exact names verified on the vendor documentation index and the
aescripts author page: **BallPoint** (vendor docs capitalise the P; aescripts
lists "Ballpoint" — vendor spelling wins), **Glasswork**, **HydroChrome**,
**MAD PAINTER** (all caps), **Motion Extractor**, **Motion Mosh**,
**Pixel Galactic**, **Pixel Sorter 2**, **Pixel Sorter 3**. Pixel Sorter 4 is
the current version; its vendor doc page is the richest public control list
and documents the family behaviour that 2/3 share, while the v3 feature list
(constraint masks, noise section, mirror sort, floating particles, stretch
mode — new in v3, aescripts version history) separates 3 from 2.

## Sources

- Vendor documentation index: https://www.pixelsorter.studio/support/docs
  (one-line promo description of every effect; category name).
- BallPoint: https://www.pixelsorter.studio/support/docs/ballpoint
- Glasswork: https://www.pixelsorter.studio/support/docs/glasswork
- HydroChrome: https://www.pixelsorter.studio/support/docs/hydrochrome
- MAD PAINTER: https://www.pixelsorter.studio/support/docs/madpainter
- Motion Extractor: https://www.pixelsorter.studio/support/docs/motionextractor
- Motion Mosh: https://www.pixelsorter.studio/support/docs/motionmosh
- Pixel Galactic: https://www.pixelsorter.studio/support/docs/pixelgalactic
- Pixel Sorter 4 (family control list; 2/3 are earlier subsets):
  https://www.pixelsorter.studio/support/docs/pixelsorter4
- aescripts author page + Pixel Sorter product page (names, v3 feature list,
  version history): https://aescripts.com/authors/pixel-sorter-studio/products/
  and https://aescripts.com/pixel-sorter/
- Pixel-sorting technique background (interval/threshold model, Asendorf
  origin, shader approximations that find run ends and fill the sorted ramp
  instead of truly sorting; no code copied):
  https://kott.io/journal/pixel-sorting-explained-glitch-algorithm-settings
  https://lookbk.dev/effects/pixel-sorting
  https://www.shadcn.io/shaders/vue/pixel-sort-shader

## Per-effect findings (original controls first, in documented order)

### BallPoint
Thousands of simulated pen strokes: each stroke migrates toward strong
edges, then flows along/across image shapes as a tapered line, in ink or the
image's own colours; sketch on old notebook paper; still frame shows full
effect. Simulation: Detail Radius, Coverage Energy (how far/curly strokes
wander), Edge Tracking (steps searching for an edge), Stroke Angle / Cross
Angle (alternating = crosshatching), Random Seed. Stroke Rendering: Stroke
Count (to 32,768, main density), Stroke Length / Width, Subdivision / Trim
Segments, Ink Color / Use Original, Paint On (Transparent / Original /
Black / White), Blending Mode (Max/Min/Add/Multiply/Cutout), Glow (blur
types, Size, Intensity, Threshold).
Gap in Claude version: tone-driven hatch layers on aged paper — close in
spirit but missing the documented control order (no Detail Radius / Coverage
Energy / Edge Tracking / Paint On / Cutout), only 43 params, empty first
preset, description >512 chars. Rebuild: edge-seeking approximated by
structure-tensor orientation + edge-weighted stroke placement in a fragment
shader (no true particle simulation — honest limit), documented controls
first, paper/ruling/wash kept as deepening sections.

### Glasswork
Procedural glass surface refracting footage; default is a ready ribbed
glass. Pattern: Pattern Type (Strips default, ZigZag, Rhombuses, Waves,
Custom texture layer), Pattern Size / Angle / Position, Pattern Smoothness.
Distortion: X/Y Displacement, Refraction / Index of Refraction (1.33 water,
1.5 window), Chromatic Aberration (spectral split). Blur & frost: Bluriness /
Blur Samples, Frostiness / Frost Scale. Lighting: Specular / Roughness,
Light Position / Height / Color, Lighting Depth / Shading. Physical Glass:
softbox reflection (Width/Height/Rotation), Environment Fill, Reflection
Samples. No preset menu in original.
Gap: Claude invented hex/bubble/shard patterns first and buried the
documented five pattern types; 32 params. Rebuild: documented patterns first
(extra patterns after), analytic height field + finite-difference normals,
IOR-driven refraction, softbox reflection, frost from a half-res blur pass.

### HydroChrome
Animated liquid-metal pattern used three ways: bends footage as if through
rippling liquid, splits red/blue along the ripple, blends chrome colours
over the image. Output Alpha outputs only the pattern (background/gradient
generator). Animates with comp time. Pattern: Iterations (1–20, folds),
Seed, Follow Comp Time / Time Offset. Transform: Displace (Uniform or X/Y),
Displace Angle. Colour: Hue, Chromatic. Blending: Adding (how much original
stays under chrome), Power (chrome mask contrast), Multiplier (coverage),
Output Alpha.
Gap/concept error: Claude built a height-field/env-map "chromify the
footage" effect (normals from smoothed luminance, studio/sky environments) —
that is not the documented product, which is a procedural flowing pattern
that displaces + colour-blends. Rebuild around iterative domain-warped
pattern, documented controls first; env-ramp chrome shading kept only as a
deepening look section. 32 params / 10 presets before.

### MAD PAINTER
Repaints with brush strokes following image shapes: large strokes fill flat
areas, medium trace contours, small pick out edge detail; paint builds over
several passes; impasto lighting; procedural brush or six painted brush
textures; paint over Original/White/Black/Transparent; on moving footage
each pass samples an earlier frame so paint smears with motion. Controls:
Seed, Paint over n. frames, Light (Enabled, Normal Depth, Spread, Light
Position, Light Specular), Brush Type (Procedural, Brush 1–6), Size of
Fills / Contours / Details, Thickness / Length, Paint Thickness (colour mix
with neighbours), Spill / Randomize, Background, Paint Amount.
Gap: Claude had generic brush layers + canvas; missing fills/contours/
details sizing, brush types, paint-over-frames smear, background modes.
40 params. Rebuild: three stroke scales selected by local detail/edge
energy, structure-tensor orientation, procedural bristle brush variants
(no original brush textures), impasto light, history smear for paint-over-
frames.

### Motion Extractor
Compares each frame with previous ones; still areas turn black, only motion
remains, accumulated into glowing trails; still frame = black; also a motion
matte. Controls: Frames (3–50 accumulated), Frames offset (spacing),
Frames Fade, Blending mode (Add/Screen), Difference algorithm (Difference =
both edges, Subtract = one direction), Motion Amplification (warp/smear
trails along movement), Chromatic Aberration (split along motion),
Normalize, Output (Motion / Source / Luma). No preset menu.
Gap/concept error: Claude centred an inverted time-offset layer at 50%
(classic grey-cancel trick) plus optical-flow colour modes — not the
documented accumulate-difference trails. 24 params, and it required a
reference layer. Rebuild: history-based frame difference accumulated with
fade (echo sampling along estimated motion for Frames/offset), documented
controls first; reference layer kept as an optional deepening input.
`uses:["history"]`.

### Motion Mosh
Real-time datamosh fake: estimates pixel motion over previous frames, drags
the older image along that motion, blends frames, optional RGB fringing.
Motion: Frames (3–50), Frames offset (negative = future), Min/Max Velocity
window, Motion Angle / Motion Size. Look: Amount, Trails, Displacement
(the melting), Chromatic / Chromatic Offset, Premultiply.
Gap/concept error: Claude modelled codec internals (macroblocks, I-frames,
residual, intra drop) — a datamosh *simulation*, not the documented
motion-drag blend; 29 params. Rebuild: block motion search against history,
drag history along motion, velocity window, trails/amount/displacement/
chromatic in documented order; blockiness kept as a deepening section.
`uses:["history"]`.

### Pixel Galactic
NOT space/star pixels. Shrinks each frame into a low-res buffer, scrambles
it in drifting pixel blocks across previous frames with per-channel colour
separation; new frame fades in on top → streaming pixelated trails. Static
noise injection; blend only where there is motion. Trails: Trail Frames
(2–400), Trail Fade. Block Mixing: Buffer Size, Block Size X/Y (+Uniform),
Block Drift X/Y, Chromatic Offset. Noise Injection: Noise Intensity /
Injection Length, Pre-Trail Noise / Motion-Only Noise. Motion Mask
Blending: Blend With Source, Motion Threshold / Feather, Mask Preview.
Gap: Claude was broadly right (block feedback) but added swirl/zoom/galaxy
framing first, 29 params, empty first preset. Rebuild: documented order,
buffer/block/drift/noise/motion-mask core, swirl/zoom demoted to extras.
`uses:["history"]` (feedback trails need it; Claude had it too).

### Pixel Sorter 2 / 3
Finds runs (strips) along a direction wherever a trigger value (brightness
default; channel/min/max/saturation/hue) falls inside Threshold </> band,
reorders pixels inside each strip by Sort by key; Affect inside/outside
(Shadows/Highlights), Angle (0° horizontal, 90° vertical in v4 docs).
Stretch (Factor, Priority), Pop (+where), Blur along strip, Block
Width/Height caps, Invert/Mirror, Resolution (chunky) + Affect Background,
Cycle, Anim Growth, Offset/Random/seed, Feather Start/End, Noise
(Amount/Scale/Complexity/Seed) on the trigger, Output modes (Sorted /
Gradient / first / last / Matte / Map), Preserve alpha, constraint masks.
V3 added: constraint masks, noise section, mirror sort, floating particles,
stretch mode, Premiere support. V2 is the earlier subset (thresholds,
direction, sort key, length control).
Gap: Claude PS2 had 18 params / 6 presets, PS3 31 params; both 29 passes,
empty first preset, descriptions over limit (PS3). Rebuild: honest
fragment-shader sort approximation — walk the strip both ways (≤57 taps),
find the threshold run containing the pixel, compute its rank by sort key
among run samples, and take the run sample whose rank matches the pixel's
position (nearest-rank), blended with the min→max key-colour ramp; stretch,
mirror, cycle, feather, pop, blocks, resolution, output modes on top.
PS3 adds mask constraint, trigger noise, mirror, floating particles.
Limit: sampled runs (step grows with Max Length), so very long strips are
approximate and thin features can be skipped at large steps — stated, not
hidden. No 29-pass compare-exchange network.

## Cross-cutting gaps fixed for all nine
Empty `set:{}` first preset (app rejects at install) → Default lists every
scalar/colour/point default; 14 presets each with full sets. Params raised
to 50–65 functional (original controls first in documented order, generic
finishing last and neutral). Descriptions cut to ≤512 chars/lang with the
independent/not-affiliated line (en + pt-BR). Category = "Pixel Sorter
Studio". Version 2.0.0, ids kept `community.pssx.<slug>`.

## V3 pass (2026-12-19, tools/batches/claude_pss_v3.py)
Re-fetched all vendor doc pages above. Audit: v2.0.0 already had the full
documented control set (incl. documented ranges) for BallPoint, Glasswork,
HydroChrome, MAD PAINTER, Motion Extractor, Motion Mosh, Pixel Galactic.
Missing family controls added to Pixel Sorter 2/3 from the Pixel Sorter 4
doc page: Fill, Trigger from / Sort from (layer inputs), XOR sort key;
PS3 also Use all masks + Noise Seed (noise previously seeded by the strip
seed; default 9 = old seed, look unchanged). Presence/order of these in
the v2/v3 AE panels is unverified; Simple/Advanced Mode is v4-only and
was not added. MAD PAINTER Background option order corrected to
Original/White/Black/Transparent (preset indices remapped, look same).
Originals reordered first in documented order; v3_ext_common transform
adds 65 visible_if extension params (neutral), version 3.0.0, totals
120 (PS2 123, PS3 134), presets stay 14, promo defaults unchanged.
AE matchNames: no public source found (vendor docs + web search);
docs/aep/pixel_sorter_studio.json marks matchNameVerified=false with
display-name/sequential guesses. Needs sample AEP verification.
