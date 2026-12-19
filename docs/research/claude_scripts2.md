# Claude scripts/extensions rebuild (34 plugins)

Bundles: Cut'n'Pack/CuttanaNir 2/Flex/Keystone/Liquids/Motion Path Pro (16),
expressCode/Karton/Textlab Pro/Text Animator Suite/TextEvo 2 (13),
Shake Sauce 2/XOscillator Pro/Camera3D Toolkit Pro (5).
Generator: `tools/batches/claude_scripts2.py` (idempotent transform, in place).
Child agents for this batch died on inference rate-limit (429) before doing
work; rebuild done directly.

## Problems found in Claude versions
- All 34 descriptions >512 chars (517-854) — over the manifest limit.
- All 16 panels had no `category` (unfindable/grouped nowhere in app).
- Main action button buried inside sections/tabs, not at top.
- Shaders: 16-43 params (median ~35), 6-12 presets, 2 empty preset
  `set:{}` (keyboardFX, Liquids — app rejects at install).
- Names mostly exact already; fixes: `expressCode` casing, `MazeFX`,
  companion panels kept distinct (`TextEvo 2 Presets` etc.) so search hits
  the original name without duplicate name+category.
- TextExploder panel too thin (12 controls, 2 buttons).
- Camera3D DOF uses real SDK shader3d symbols (`aurea_layer_valid(int)`,
  `aurea_camera_forward()`, `aurea_depth(uv)`, `AUREA_DEPTH_VALID` per
  Pluginv3.1.md §15) that the repo GLSL checker stub lacks — stub gap, not a
  plugin bug. Validated with a locally extended stub: 114/114 passes.
  Recommend adding layer/shader3d symbols to `tools/glsl_check.mjs`.

## Research (originals)
- Cut'n'Pack: cuts layers by masks into optimally-sized precomps; text/shape/
  vector/footage/solid. AUREA scripts cannot precompose -> pieces under a
  parent null, original hidden (stated in panel/description).
- CuttanaNir2: text -> character paths -> stroke paths -> write-on. Shader
  counterpart approximates with ordered alpha stroke bands + pen tip + fill;
  true path slicing is not possible in a fragment shader.
- Flex (Lovatt/Raineri): responsive flexbox-like line/grid rigs, neighbours
  realign on resize. Panel lays out/animates; live expression rig is partial.
- Keystone: keyframe alignment/staggering across layers.
- Motion Path Pro: link mask path to layers, 0-100 slider, auto-orient,
  reverse/offset. Panel bakes keyframes along the mask path.
- Flowers Bloom (MotionDesk): growing flower/bush studio with library.
- keyboardFX (Real Creations): customizable keyboards + typing animation,
  mobile/tablet layouts. Liquids/Splash: procedural liquid containers/trails.
  MazeFX, Moiré (WAINE, CRT/VHS tracking look), Origami, Polka Dots Maker
  (grape design), Super Lines (Motion Design School cartoon line anims),
  GridTrend: core concepts in Claude shaders already matched these; kept and
  extended rather than rewritten.
- expressCode: expression library apply/read/save/bake. Karton: responsive
  text boxes/shape backgrounds. Textlab Pro: safe-zone QA (6 ratios), batch
  fix, styling, per-character colour. Text Animator Suite/TextEvo 2 (delay
  by letter/word/line)/TextFlex (char/word/line without keyframes)/
  TextExploder V3 (split preserving placement)/Type (typewriter, counters,
  highlights, slicing): panel+shader split kept; shaders segment text alpha
  into units (no real glyph metrics — approximation stated).
- Camera3D Toolkit Pro: one-click camera rig, smart XYZ spacing, cinematic
  movement/shake presets, dynamic DOF, target tracking, speed ramp.
  XOscillator Pro: procedural oscillation expressions (position/scale/
  rotation/opacity/colour, waveforms, multi-layer wave, controller,
  Apply/Remove). Shake Sauce 2 (Bryan Delimata): custom/import/export shake
  presets. 21 Claude shake presets trimmed to the 14-preset standard.

## Changes applied to every plugin
- Exact original name, category (panels: Scripts Layout/Text/Camera/Motion/
  Keyframes/Expressions/Generate; shaders keep AE-style category), version
  1.1.0, description <=512 chars/lang with independent/not-affiliated line.
- Panels: main action button moved to top of the panel (Cut, Lay Out,
  Stagger, Explode, Apply, Set Up Camera, ...); all buttons verified wired
  to existing main.js handlers; TextExploder gained After Explode section
  (piece order, stagger frames, duration, animate style, Stagger/Animate
  Selected buttons with real handlers).
- Shaders: original core controls stay first/in order; finishing/framing/
  background/shadow sections appended last (own maths wrapper around the
  existing core pass) to reach 50-63 functional params, all verified used;
  14 presets, Default lists all defaults, no empty sets, preset values
  range-checked. Already-rich shaders (Flowers Bloom 53, Splash 50,
  Text Animator Suite 63) left unwrapped.
- Pass counts unchanged (some text shaders 9-13 passes, CuttanaNir 2 28):
  these are Claude's unit-segmentation chains; collapsing them risks
  breaking the core and needs device profiling first. Flagged, not hidden.

## Validation
- `pack_plugin.py --check`: 34/34 ok. `node --check main.js`: 16/16 ok.
- GLSL compile (extended stub, see above): 114/114 passes.
- Audit script: categories/descriptions within limits, 50-63 params,
  14 presets, no empty sets, no unused params, preset ranges ok,
  panel main button first, all handlers present. Clean.
- No device render test; defaults/promo look need on-device check.

## Limitations (honest)
- No precompose, global hotkeys, filesystem, or encoder in AUREA scripts;
  panels approximate with parent nulls, clipboard JSON, baked keyframes.
- Text shaders segment by alpha columns/rows, not glyph outlines; CuttanaNir
  write-on is band-based, not true stroke paths.
- Flex live re-layout and Motion Path live path-linking are baked/partial,
  not expression-live like the originals.
