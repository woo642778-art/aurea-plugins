# Small-missing batch A — BAO / Mettle / Plugin Everything audit (2026-12-19)

Independent counterparts; own maths/presets only, no original code, presets
or assets. Generator: `tools/batches/small_missing_a.py` (imports
`other_b_common` plug/preset/COMMON finishing; own STD deep section + writer
targeting `claude-src/small_missing/`). Every plugin: 50-57 params, 14 presets
(Default = all defaults, non-empty), original controls first, finishing last.

## Sources

- BAO: aescripts BAO Plugins author/product pages + trending/tag listings
  (Boa, Bones, Joint, Layer Sculptor, Mask 3D Warper, Mask Avenger 2,
  Mask Brush, Distortion Selector 2, Dynamic Comp 2, Perspective Changer,
  Distortion Bundle = Boa+Layer Sculptor+Joint); toolfarm compatibility list;
  prior notes `docs/research/claude_bx.md`.
- Mettle: aescripts Mettle author page (FreeForm Pro, Mantra V2, Flux,
  SkyBox 360 Post FX / Post FX 2, SkyBox 360/VR Tools for Premiere,
  Transitions Pack 1/2); mettle.com SkyBox navigation chart PDF (Studio V2:
  Creator/Extractor/Composer/Convertor/Rotate Sphere/Viewer/Project 2D;
  360/VR Post FX: Blur, Chrom. Aberrations, Color Gradients, De-Noise,
  Digital Glitch, Fractal Noise, Glow, Sharpen; Premiere transitions:
  Iris Wipe, Mobius Zoom, Spherical Blur); SkyBox 360/VR Tools manual PDF
  (Blur Blurriness; Denoise Noise Type/Level; Glow Luma Threshold/Radius/
  Brightness/Saturation/Tint; Project 2D Scale deg, Stereo Disparity,
  Rotate Source/Projection X/Y/Z; Rotate Sphere Tilt X/Pan Y/Roll Z;
  Sharpen Amount 0-100); B&H SkyBox Suite / 360 Post FX listings (suite =
  Studio V2 + 360 Post FX + Premiere Tools/Transitions + VR Player; Post FX
  = Blur/Denoise/Sharpen/Glow, equirect mono 2:1 + stereo 1:1 over-under);
  aescripts Mantra V2 page + Mantra V2 manual (ObjX 3D import/export,
  Spherify, Graphix, Distribution controls); CG Channel Adobe SkyBox
  acquisition; prior notes `docs/research/claude_mx_mantra_a.md`.
- Plugin Everything: plugineverything.com/products-3 full product list
  (Repeater, AutoFill 2, Quick Chromatic Aberration 3, Shadow Studio 2,
  Deep Glow, Odometer, Better Bokeh, TextBox 2, Displacer Pro, Cartoon
  Moblur, Digit Fiddler, Thicc Stroke, Text Border, Discotext, Extended
  Coffee Break, Effect Matte, HandyCam, FXAA, Path Visualizer, Text Delay,
  Bezier Node, OCD Renamer, Monospacer, Label Maker, New Project Templates);
  plugineverything.com/thicc-pro (dashes/dots, pen/cap/join, gradient editor,
  built-in repeater, width modes); aescripts listings (Deep Glow 2,
  TextGrad per-character/word/line gradient, Effect Matte expansion/
  roundness/feather/invert); prior notes `docs/research/claude_px.md`.

## Audit diff

### BAO (bx_all) — complete, nothing implemented
Full catalog = Boa, Bones, Joint, Layer Sculptor, Mask 3D Warper,
Mask Avenger 2, Mask Brush (+ Mask Brush Fill module), Distortion
Selector 2, Dynamic Comp 2, Perspective Changer — all already in bx_all.
Sub-modules (Bones Puppeteer/Overlaps Manager, Mask Avenger Shape Avenger/
Mask Reader, Mask 3D Warper Distorter/Renderer) are covered inside the
existing counterparts, not separate products. Distortion Bundle is a bundle.

### Mettle (mx_all) — SkyBox suite missing
Existing: Mantra stylization set (16-ish incl. Globe Preview), Flux,
FreeForm Pro, ShapeShifter. Missing: the whole SkyBox suite (acquired by
Adobe, discontinued as Mettle product) and Mantra ObjX / FreeForm (non-Pro).
Implemented (AE effect names from the SkyBox chart, category
"Mettle SkyBox", ids `community.mettle.*`):
- `skybox-rotate-sphere` SkyBox Rotate Sphere — Tilt/Pan/Roll sphere
  rotation, frame layouts, pole pinch/patch, seam blend, auto-rotate.
- `skybox-project-2d` SkyBox Project 2D — Scale (deg FOV), Rotate
  Source/Projection XYZ, stereo disparity, transparent/original/solid bg.
  Limitation: one source layer serves as both graphic and 360 background.
- `skybox-viewer` SkyBox Viewer — sphere-to-plane rectilinear/fisheye/
  stereographic/cylindrical extraction, FOV, pan/tilt/roll, grid overlay.
- `skybox-convertor` SkyBox Convertor (original spelling) — equirect /
  cubemap cross / cubemap strip / little planet / fisheye both ways via a
  direction-vector intermediate.
- `skybox-360-post-fx` SkyBox 360 Post FX — documented Blur/Denoise/
  Sharpen/Glow controls (original names/order) plus Post FX 2 additions
  (Chrom. Aberrations, Digital Glitch, Fractal Noise, Color Gradients),
  all seamless via longitude wrap.
Skipped: SkyBox Studio Creator/Extractor/Composer + VR Player (comp/workflow
tools and a headset player app, not layer effects); SkyBox 360/VR Tools and
Transitions Pack 1/2 (Premiere Pro only; Iris Wipe/Mobius Zoom/Spherical
Blur are two-clip transitions); Mantra ObjX (3D file import + USDZ/glTF AR
export — codec/file tool, no shader equivalent); FreeForm non-Pro (subset of
existing FreeForm Pro); Mantra Node Panel (scripting panel).

### Plugin Everything (px_all) — newer/omitted effects missing
Existing: AutoFill, Cartoon Moblur, Quick Chromatic Aberration 3, Deep
Glow, Deep Glow 2, Discotext, Displacer Pro, Extrude, Shadow Studio 3,
TextBox 2, TextDelay. Implemented (ids `community.plugineverything.*`):
- `thicc-stroke` Thicc Stroke — variable-width contour stroke, trim, caps.
- `thicc-pro` Thicc Pro (newer flagship) — dashes/dots, pen shapes,
  3-colour gradient modes, built-in repeater with hue shift.
- `effect-matte` Effect Matte — alpha/rounded-box/ellipse/polygon matte,
  expansion/roundness/feather/invert/border.
- `fxaa` FXAA — own FXAA-style luma edge detection + directional blend.
- `path-visualizer` Path Visualizer — contour line, vertex dots, tangent
  handles, blueprint grid, draw-on. Limitation: contour from alpha, no
  glyph/path access, vertex placement is spacing-based approximation.
- `text-border` TextBorder — auto-fitting border ring around alpha with
  gap/gradient/dash/shadow.
- `textgrad` TextGrad (newer) — gradient fitted per character/word/line/
  layer (cell-size approximation of glyph bounds), stagger hue, blend modes.
- `repeater` Repeater — any-layer copies, linear/radial/grid, per-copy
  offset/scale/rotation/opacity/hue. (Distinct from Mantra Repeater.)
- `odometer` Odometer — rolling seven-segment digit wheels, start/target,
  easing, decimals, separator. Limitation: procedural digits, no font glyphs
  or word/glyph counting modes.
Skipped (script/panel/preset only): Digit Fiddler (expression text tool,
  overlaps Odometer), HandyCam (camera rig script), Bezier Node, Monospacer,
  OCD Renamer, Label Maker, New Project Templates, Extended Coffee Break
  (joke render-slowing script), Better Bokeh (gamma-correction preset).
Version bumps already covered: AutoFill 2, Shadow Studio 2/3, TextBox 2,
Quick Chromatic Aberration 3, Deep Glow 2.

## Techniques (own maths)
Equirect direction <-> uv, XYZ sphere rotation, longitude-wrap sampling for
seamless 360 work, stereo over-under/side-by-side eye remapping, cubemap
cross/strip face mapping both ways, stereographic/fisheye projections,
alpha-gradient signed-distance approximation for contour strokes/borders/
mattes, FXAA-style luma range + gradient-direction blending, inverse-
transform copy compositing for Repeater, seven-segment digit SDFs with
rolling-wheel interpolation for Odometer. Loops <= 64 taps (blur disc),
Repeater <= 32 copies, FXAA search <= 16 steps.

## Validation
- `python3 tools/batches/small_missing_a.py` — 14 plugins, 50-57 params,
  14 presets each.
- `python3 tools/pack_plugin.py --check claude-src/small_missing/<slug>`
  for all 14 — ok.
- `node /tmp/glslwasm/check.mjs <14 dirs>` — compiled 14/14, 0 failures.
- No slug/id/name collisions with existing small_missing or bx/mx/px sets.
