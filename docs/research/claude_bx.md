# BAO Plugins (claude-src/bx_all) — research notes

Vendor verified: **BAO Plugins** (aescripts author page; studio site
bobine-b.com). Not "Baku89" (that is a different author). Effects appear in
AE under their product names with the `BAO ` prefix. BAO Perspective
Changer is authored by reduxFX but sold/named as a BAO product.
Sources (accessed 2026-12-19): aescripts.com author/product pages for BAO
Boa/Bones/Joint/Layer Sculptor/Mask Avenger 2/Mask Brush/Mask 3D Warper/
Distortion Selector 2/Dynamic Comp 2/Perspective Changer; toolfarm.com
product pages; BAO Bones user guide (aescripts author media, control list
Part 3); Boa user guide summary (Scribd); baoplugins.blogspot.com (2013
posts for Dynamic Comp / Mask Brush). No code, presets or assets copied;
all maths below is our own.

## Per-plugin original concept + concept errors in the BX versions

- **BAO Boa** — spline deformer: warps a layer along a mask path.
  Controls (user guide): Source (+rotation 0/90/180/270), Mask,
  Stretch with verts match, Reference mask, Start/End point, Relative to
  source width, Stretch along path, Twist/Scale at start & end (source and
  maskpath coords), Reveal at start/end, per-vertex Z and Scale (linear or
  cosine interpolation), Extrusion, undistort part of texture, mesh
  definition/sub-sampling, 3D geometry controls. BX error: 144 params of
  filler, generic bend; rebuilt as true nearest-point-on-Bezier inverse
  warp with start/end/reveal/twist/scale/per-vertex Z+scale/undistort.
- **BAO Bones** — IK rig: 3 selection points (hip/knee/ankle style),
  Radius (mesh), Mesh Definition, Mask 1/2 skinning, Show, Select/Distort
  1/2/3, Scale Point 1/2/3, Auto-Scale, IK Scale, IK Mode (auto/manual),
  Clamp Max Size, Flip, IK Proportion L/R + U/D, Invert Order, Keep
  Original Bend, Bending Min/Max, Un-bend At Start, Start Angle, child
  bones, Overlaps Manager (Z at mesh start/end), Alpha Blending.
  BX error: 445 params (16 fake bones). Rebuilt: one 2-bone IK chain +
  optional child bone, segment-transform skinning blended by mesh radius.
- **BAO Distortion Selector 2** — a *script* that limits where distortion
  effects (Puppet, Liquify…) apply: define zone with masks and/or luma
  matte, feather-tool smoothness, multiple selectors, time control,
  adjustment-layer support. BX error: shader3d with 276 params pretending
  to be a 3D effect. Rebuilt as shader: built-in distortions (turbulent,
  liquify push, twirl, bulge, wave) gated by an analytic mask zone and/or
  luma matte with feather/smoothness/invert. Limitation: cannot gate other
  AUREA effects; distortion is built in.
- **BAO Dynamic Comp 2** — script sharing compositions between projects:
  select comp, "Export Composition" writes a reference .aep; other
  projects link to it and Update either way (reference→local or
  local→reference). Options: collect files, link nested pre-comps, use
  incremented versions; batch export; progress. BX error: master/instance
  layer-group tool inside one comp (different concept). Rebuilt panel
  around export/link/update-both-ways with those options; AUREA has no
  .aep, so the reference package is JSON (clipboard/file/storage library
  with versions) — noted limitation.
- **BAO Joint** — rigs one layer to 2 parents; layer distorts between
  them (IK limbs), Squash & Stretch, Bezier tension + midpoint.
  BX: shader3d, 36 params. Converted to shader (2D dual-parent blend).
- **BAO Layer Sculptor** — draw masks where you need them, animate the
  masks, layer warps to follow; multiple masks, reference masks,
  in-betweener (intermediate masks), time selection for morphs.
  BX error: 425 params. Rebuilt: 3 sculptor cages (reference shape →
  target transform) with falloff, in-between morph amount, time window.
- **BAO Mask 3D Warper** — modular: generate 3D shapes from masks,
  M3DW Distorter animates geometry, M3DW Renderer renders with
  intersections/lights/cameras; extrude (incl. light-path), explode,
  open masks, UV map, terrain + bump map, 2D warping mode.
  Rebuilt as heightfield extrusion of the layer alpha with bevel/inflate,
  terrain/bump, bend/twist/taper/wave distorters, orbit camera, lighting,
  explode. Limitation: no true multi-shape intersection renderer.
- **BAO Mask Avenger 2** — control mask vertices/tangents individually
  (keyframes, expressions, 3D), mask preview, Shape Avenger, Mask Reader.
  In a shader this becomes: an editable 8-vertex mask path (points +
  tangent tension) applied to the layer (add/subtract/intersect/stroke),
  per-vertex wiggle, 3D tilt, preview overlay. Limitation: cannot drive
  AUREA's own mask vertices.
- **BAO Mask Brush** — align custom brushes along a mask path, 2D/3D,
  per-brush motion blur, Squash & Stretch, Reveal start/end sliders.
  Rebuilt: stamps along a Bezier path, shape/color/jitter/squash/reveal/
  motion-blur samples. Brush artwork is procedural (or source-sampled
  colour); no custom brush layer texture beyond colour sampling.
- **BAO Mask Brush Fill** — fill a closed mask path with brushes →
  dynamic patterns. Rebuilt: scattered stamps clipped to a closed path
  shape with pattern controls.
- **BAO Perspective Changer** (reduxFX) — "corner pin on steroids":
  change image perspective without degrading it; selection points →
  transformation points. Rebuilt: exact homography corner-pin +
  camera tilt/pan/roll/FOV model, supersampling quality, crop/edge modes.

## Techniques (own maths)
Nearest-point-on-cubic-Bezier inverse warp (coarse sample + golden refine);
segment rigid-transform skinning with Gaussian weights; two-bone IK law of
cosines; homography from 4 point pairs (closed-form adjugate solve);
polygon SDF + winding sign; heightfield parallax + extrude-wall marching;
stamp SDFs placed by arc-length parameter; voronoi/grid scatter clipped by
shape SDF. Generic finishing (grade/glow/grain/vignette) last, neutral.
