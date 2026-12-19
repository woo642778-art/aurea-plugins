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
