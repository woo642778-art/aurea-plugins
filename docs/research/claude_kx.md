# Crossphere (kx_all) rebuild research — 2026-12-19

Vendor: CROSSPHERE .Koizumi (aescripts). Bundle previously used invented
"KX" prefixes; renamed to the original plain tool names, category
"Crossphere", ids `community.crossphere.<slug>`, version 2.0.0.

Sources (product pages / listings, accessed 2026-12-19):
- aescripts author page: https://aescripts.com/authors/crossphere-k/products/
- Bokeh: https://aescripts.com/crossphere-bokeh/ and
  http://www.Toolfarm.com/buy/crossphere_bokeh — parametric iris
  (Vertices, Roundness; 5 vertices + negative roundness = star), custom
  bokeh shape from any layer, depth-map DOF, HDR highlights/flares,
  Focal Distance range -1..2, Focus Point 0/1 + interpolation,
  Remove Edge Leak, Detect Edge Threshold, Edge Behavior, Composite Mode.
- Fractal Noise 3D: https://pluginlane.com/plugin/fractal-noise-3d/ and
  the v1 manual (Scribd) — true 3D volumetric noise reacting to comp
  camera/lights; geometry Uniform/Horizontal/Sphere (newer: box/sphere/
  cylinder), noise settings mirroring AE Fractal Noise (contrast,
  brightness, scale, sub influence, complexity), fadeout distance,
  obstacle layer, domain warp in v2.
- Pixel Bender Accelerator (bundle listings call it "PixelBlend
  Accelerator"): runs Adobe Pixel Bender (.pbk) filters on the GPU in
  CS6+. AUREA cannot load .pbk files, so the counterpart ships a built-in
  library of classic Pixel-Bender-style kernels (twirl, kaleidoscope,
  halftone, chroma key, displacement, dissolve, ...) with shared,
  usable controls instead of 167 mostly-irrelevant per-kernel params.
  This limitation is stated in the plugin description.
- Power Sphere / Power Cylinder / Power Hyperboloid:
  https://aaeplugins.com/plugins/power-sphere/ ,
  https://aaeplugins.com/plugins/power-cylinder/ ,
  https://aaeplugins.com/plugins/power-hyperboloid/ — 3D surface with
  elliptic distortion, unfolding to a plane (and inversion), repeated
  extension (cylinder), hyperboloid mode (cylinder), rich shading,
  self-shadowing, reflections, DOF, comp lights/camera.
- Power Droste: https://www.toolfarm.com/buy/power_droste — spiral
  deformation + Droste recursion, Levels and Strands rendering modes,
  3D rotation, unroll, individually textured multi-strands, extra
  deformation.

Audit of the previous build (why a core rewrite, not just a trim):
- 52–167 params per plugin; PixelBlend exposed every kernel's private
  controls at once; Fractal Noise 3D had 124 (3 light rigs etc.).
- Sphere-tracing loops up to 600 iterations (Power shapes), 256-step
  volume march (Fractal), 440-tap gather (Bokeh, 11 passes), 96-tap DOF.
  All far beyond the <=64 taps/pass mobile budget and install test.
- Several presets had empty `set:{}` (rejected by the app).
- Generic material-library bloat (30 preset materials, disco facets,
  floor rigs) unrelated to the originals' controls.

Rebuild approach (own maths throughout, no copied code):
- Power shapes: exact analytic ray/quadric intersection in object space
  (elliptic stretch + rotation + comp camera via shader3d `aurea_ray`).
  Sphere/cylinder unfolding as a constant-curvature peel (cap radius
  grows as curvature -> 0, ending in a flat disc/strip; negative
  curvature inverts). Hyperboloid: two-sheet/one-sheet quadric,
  unfolding flattens toward the equatorial plane. Self-shadow by one
  analytic shadow ray; procedural studio/outdoor/chrome/sunset
  environments plus optional environment layer; DOF from a depth pass
  with a 32-tap gather. 4x supersampling for silhouettes.
- Fractal Noise 3D: front-to-back volume march (<=32 steps at half
  resolution), 3D value-noise fBm with sub influence/scaling, fractal
  type shaping (basic/turbulent/ridged/billow/domain-warp), geometry
  bounds (box/sphere/cylinder/horizontal slab), key-light silver lining
  from one offset density sample per step, Henyey-Greenstein-ish phase,
  scene-depth occlusion, obstacle-layer cutout.
- Bokeh: 2 passes. HDR highlight expansion pre-pass, then a shaped
  gather (<=48 taps distributed in the parametric iris: vertices,
  roundness incl. star, rotation, aspect, custom shape layer weighting,
  soap-bubble edge, cat's-eye, chromatic aberration, iris dust).
  CoC from uniform / depth layer / tilt-shift / radial / luminance;
  focal distance -1..2 with focus-point interpolation; edge-leak
  suppression by depth-aware tap weighting; flare streak taps.
- Power Droste: log-polar tiling (own derivation) with Levels/Strands
  modes, per-strand textures/hue, per-level hue/fog, unroll toward a
  log-polar strip, elliptic/hyperbolic/vortex extra deformation,
  optional 3D plane placement with comp camera and simple lighting.
- PixelBlend Accelerator: one kernel enum, shared controls that stay
  meaningful across kernels; blur-based kernels share a half-res
  pre-pass; per-kernel branches capped at <=48 taps.

Control order: original/main controls first, then mapping/material/
lighting, DOF/output, and a short neutral finishing section last
(grade/grain/vignette/bloom/blend/mix) shared by all seven.
50–65 functional params and exactly 14 non-empty presets each;
Default preset lists every default explicitly.
