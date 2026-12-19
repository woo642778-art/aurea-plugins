# Misc omitted tools — research notes

Scope: AutoKroma (Influx, PlumePack, AfterCodecs, BRAW Studio), Boris FX
Mocha Pro, and Cycore CC omissions vs `claude-src/cycore_cc_all` (71).
Output: `claude-src/misc_missing/<slug>/`, generator
`tools/batches/misc_missing.py`. No original code/presets/assets used;
techniques and control names only.

## Cycore CC diff

CycoreFX HD manual (1.8.1) table of contents lists 73 effects across
Blur & Sharpen / Channel / Color Correction / Distort / Generate /
Keying / Perspective / Simulation / Stylize / Time / Transition /
Utility. Existing 71 cover all except the two obsolete simulation
effects:

- **CC Rain** — angled rain streaks. Original controls, in order:
  Amount, Speed, Angle, Angle Variation, Drop Size, Source Depth,
  Opacity. Superseded by CC Rainfall (CS6+); old projects still render.
- **CC Snow** — gently falling wobbling flakes. Original controls:
  Amount, Speed, Amplitude, Frequency, Flake Size, Source Depth,
  Opacity. Superseded by CC Snowfall.

Implemented as shaders with the original 7 controls first, then depth
layers / wind / gusts / splash (Rain) and crystal shapes / twinkle /
accumulation (Snow), generic finishing last. 50/52 params, 14 presets,
non-empty sets, promo defaults (visible rain/snow immediately).
Cell-grid hash particles, 3x3 neighbourhood per depth layer (<=5
layers), own maths.

Note: vendor page claims 75 plug-ins in current HD package; the manual
TOC enumerates 73 named effects. The 71 existing + Rain + Snow = 73,
matching the manual. If two newer effects exist beyond HexTile/Vignette
(both already present), they are not in the 1.8.1 manual.

## AutoKroma — honest panel scope

These are importer/exporter/project tools, not effects. AUREA panels
cannot decode/encode codecs or copy media, so each panel does the
adjacent real work and states the limit in-panel + description:

- **Influx** (all-in-one importer: MKV/WebM/AVI/WMV/FLV/Bink/VOB/OGV,
  AV1/VP9/FFV1/Hap, FLAC/Opus/AC-3/DTS...). Panel: format analysis of
  selected layers or typed names, `.influx` suffix builder (force,
  w=/h=/fps=, accurate_duration), override rules, placeholder + note
  layers, JSON import report. Decoding stays external.
- **PlumePack** (project manager: collect/trim/transcode). Panel:
  comp scan (layers, duplicates, size estimate), handles, transcode
  target, manifest JSON + manifest text layer, dedupe names, trim to
  comp range. File copying/transcoding external.
- **AfterCodecs** (ProRes/H.264/H.265/HAP/MP3 exporter, MultiRender).
  Panel: codec list incl. 4444/XQ/HAP Alpha, resolution scale, quality,
  bitrate override, alpha, 2-pass, hardware encoder choice, filename
  tokens, size estimate, persistent MultiRender queue, settings JSON,
  export slate + marker. Encoding = AUREA export / external.
- **BRAW Studio** (.braw importer + Layer Settings grade: WB picker,
  exposure, ISO, color science, A/B, 20 global presets, sidecar).
  Panel: WB/tint/exposure/contrast/saturation/high-mid-shadow/ISO/
  recovery/sharpness/denoise, color space + gamma choices, apply
  (best-effort AUREA color effects + grade noted in layer name), A/B
  swap, global presets in storage, sidecar JSON copy, metadata layer.
  .braw decoding external.

## Mocha Pro — honest panel scope

Original: planar tracking, PowerMesh, roto/masking, Insert, Remove,
MegaPlates, Stabilize, Lens, 3D camera solve, AI mattes. AUREA has no
tracker, so the panel is a manual workspace: track shape creation
(spline approximations), corner-pin nulls, manual drift keyframes
(+ inverse for stabilize), insert placeholder, clean-plate placeholder,
track-data JSON export. Limit stated in-panel and description; never
claimed as automatic planar/PowerMesh/AI tracking.

## Validation

- `pack_plugin.py --check`: 7/7 ok (fixed unknown panel icons).
- GLSL stub compile: 2/2 passes, 0 failures.
- `node --check main.js`: 5/5 ok; generator asserts every handler
  exists, unique control ids, category/description limits.
- Duplicate-name check vs `plugins/` + `claude-src/`: all 7 names
  unique (Influx, PlumePack, AfterCodecs, BRAW Studio, Mocha Pro,
  CC Rain, CC Snow).
- Not device-tested; panel API calls are guarded (try/catch) following
  the scripts_a batch patterns.

## Sources

- CycoreFX HD 1.8.1 manual (cycorefx.com) — TOC + CC Rain/CC Snow
  control lists; Adobe AE manual simulation-effects page (Rain/Snow
  obsolete, Rainfall/Snowfall newer).
- Autokroma product pages / aescripts Influx listing (formats, suffix
  options, override behaviour), BRAW Studio overview (Layer Settings,
  WB picker, A/B, presets, sidecar), AfterCodecs feature lists
  (ProRes/HAP/H.264/H.265/MP3, MultiRender), PlumePack project-manager
  descriptions.
- Boris FX Mocha Pro product pages (planar/PowerMesh, Insert/Remove/
  Stabilize/Lens modules, AI masking) — scope reference only.
