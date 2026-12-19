# Self-audit B — Batch 2+3 (69 plugins)

Scope: BASKl(7), Vimager(8), Other_A(10), Other_B(11), scripts_a/b/c(33).
Method: scripted audit of every plugin.json (preset distinctness vs Default,
defaults pinned at range edge, extreme ranges), panel handler/alert/undo
scan, first-controls/default review, then fixes in generators + regenerate.
Note: 3 delegated audit agents died on inference rate-limit (429) before
editing; audit was completed directly instead. No device render available —
default-look judgments are from parameter/shader inspection, not screenshots.

## Problems found + fixed

1. **NovelPro "Novel Classic" preset was an exact duplicate of Default**
   (0 differing keys). Now a genuinely milder classic look (exposure 100,
   grain 28, flicker 12, contrast 112, halftone 30, ink 32).
2. **Weak presets** (only 1–2 keys differing from Default, several where the
   changed key was already at its default value, e.g. Composite Brush
   "Green To Teal", FluidMap "Colourised Fluid", PixDither presets whose
   extra keys equalled defaults). Strengthened 55 presets across Bendio,
   Colour Scheme Generator, Composite Brush, Despill Maestro,
   Dust Transition, FluidMap, Color Llama, Furikake, Matte Tool, ChromeFX,
   Face 3D, VHScam, MXM, PixDither with additional core-parameter changes
   (shadow/chroma/profile, strip/harmony/diversity, precision/matte levels,
   protection/replacement, wind/particles, flow/caustics, metal env colours,
   matte gamma/choke, etc.) so each preset is a visibly distinct look.
   View/debug presets (Spill Map, Match Map, Depth/Normals, Split Compare)
   kept as views but given stronger underlying settings so the view shows
   something meaningful.
3. **Seed sliders 0–100000** (33 occurrences across baskl/vimager/other_a/
   scripts_b/scripts_c/ob_part_c) — unusable slider travel. Capped at 999;
   generationSeed -1..99999 → -1..999. No preset used a seed above 999.
4. **Panels without undo groups**: BeatEdit (markers/clear/wiggle/repeat/
   stagger), Ray Dynamic Color (apply), Universal Audio (universalize/
   remove), NovelPro (launch) mutated the project with no undo grouping.
   Added `withUndo` wrapper (begin/end in try/finally) around 9 handlers.
5. **Version bumps so reinstall replaces**: BASKl/Vimager 1.1.0→1.2.0;
   Other_A/Other_B/scripts 1.0.0→1.1.0 (Other_A had never been bumped after
   its quality rebuild).

## Checked, found OK (no change)

- Panel handlers: every onClick/onChange/onSelect/onOpen handler exists in
  main.js; error paths alert (throw→alert wrapper in scripts_a; explicit
  "Open a composition first / Select layers" alerts in scripts_c). Main
  action is at top in scripts_a panels per original workflow.
- Defaults: spot-checked identity-risk plugins — Matte Tool defaults to
  keyer-assisted matte (keyMode on) so it does something with no matte
  layer; Face 3D/3DfyPro auto-animate by default; AI Relight light 1 on;
  ColorX identity default matches original correction tool; FluidMap
  default is the map output (original behaviour); DehancerPro film profile
  active at exposure 0.
- Alpha/aspect: shared helpers (fx_straight/fx_out, aurea.region-based px
  conversion) used throughout; offset samples use textureLod.
- Param counts 50–65, presets 14, non-empty sets — enforced by validate.py.

## Remaining limitations (honest)

- No device render: default strength/look and preset distinctness are
  inferred, not seen. User screenshots would let us tune precisely.
- AI-original tools remain shader approximations (no models): BASKl,
  Vimager AI tools, Face 3D, Quick Matte, Diffusae, Vision, etc.
- Panel API gaps unchanged: no hotkeys, file write, encoder, audio
  analysis, filesystem/bins (stated in-panel).
- Large-but-legit ranges kept where original uses them (Fractal Noise
  contrast/scale 0–1000, Newton gravity, Pixel Extender length) — these
  match AE conventions; seed was the only clearly broken one.

## Validation

- Regenerated all 7 generators (baskl, vimager, other_a, other_b,
  scripts_a, scripts_b, scripts_c).
- `tools/validate.py` on 69 slugs: 0 errors, 0 warnings.
- GLSL compile: 109/109 passes.
- `node --check` on all panel main.js: pass.
