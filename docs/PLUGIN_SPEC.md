# AUREA plugin authoring spec (this repo)

Goal: independent, from-scratch AUREA counterparts of well-known After Effects
effects. Same searchable effect name and a closely matching control set /
look, own maths, own presets, no original code, presets or assets, and a
"not affiliated" line in every description (see the ElementSupply Co
examples Glitchify / Polytrace, which set the quality bar — and the user explicitly asked to go beyond it: **40-65 params
and 12+ presets per effect**, multi-pass where the effect needs it. Fewer
params/presets reads as a quality drop; take the time and do each effect
properly. Every param must do something audible/visible — no filler.

## Layout

- `plugins/<slug>/plugin.json` + `pass1.frag` (+ `pass2.frag`, ...)
- `tools/batches/<batch>.py` — generator that (re)writes that batch's plugin
  folders. Generators are the source of truth; generated folders are committed
  too so the repo is usable without running anything.
- `dist/<Vendor>.zip` — bundle of packed `.aureaplugin` files (built by
  `tools/pack_all.py`), same shape as `ElementSupply_Co.zip`.
- Validate everything with `python3 tools/validate.py` (manifest rules via
  `tools/pack_plugin.py --check`, duplicate ids/names, preset references,
  GLSL compile against an AUREA header stub when a compiler is available).

## Manifest conventions

```json
{
  "aureaPlugin": 3.1,
  "id": "community.<vendor-slug>.<effect-slug>",
  "version": "1.0.0",
  "author": "aurea-plugins (independent implementation)",
  "name": {"en": "<Exact AE effect name>", "pt-BR": "<same>"},
  "description": {"en": "<what it does>. Independent counterpart of the <Vendor> tool \"<Name>\" for AUREA, written from scratch. Not affiliated with or endorsed by <Vendor>.",
                  "pt-BR": "<same English summary> Equivalente independente ... Sem vinculo com <Vendor>."},
  "category": "<Vendor> <AE category, <=32 chars total>",
  "kind": "shader",
  "params": [ ... 40-65 params, AE-style labels with units, e.g. "Amount (%)" ... ],
  "presets": [ {"id": "default", "name": "Default", "set": {}}, ... >=12 total ],
  "passes": [{"shader": "pass1.frag", "target": "fxa", "scale": 0.5},
             {"shader": "pass2.frag", "inputs": {"fxa": "fxa"}}],
  "margin": 64
}
```

Limits that bite: description <= 512 chars per language, category <= 32,
name <= 64, label <= 48, param id <= 32 chars, no GLSL reserved words as
param ids (`distance`, `smooth`, `texture`, `filter`, `sample`, `input`,
`output`, `time`, `color` is fine? no — avoid; use `tintColor` etc.),
no `__`, no `aurea`/`gl_` prefix. Preset `set` must be NON-EMPTY (the app rejects an empty set at install:
"set precisa listar os parametros do preset") — the Default preset lists
every param's default explicitly. Preset `set` keys must be real param ids
with in-range values; color presets are `"#RRGGBB"`, point presets `[x, y]`.

Param types: `float`, `int`, `bool`, `enum` (+`options`), `color`, `point`,
`angle`, `curve`, `gradient`, `layerImage`. In GLSL: float/int/bool/enum =
`float`, color = `vec4` (linear, straight alpha), point = `vec2` in pass uv
space, angle = `float` radians, gradient = `vec4 id(float t)`,
curve = `float id(float t)`, layerImage = `sampler2D id` + `bool id_connected`.

Every effect gets, where it makes sense: a master Amount/Mix or Opacity,
blend-with-original (blend mode enum), seed for anything random, the controls
the original is known for, plus the deep sections a pro tool would have:
colour correction (brightness/contrast/saturation/hue/gamma), glow/bloom,
noise/grain/texture, edge handling, animation (speed/phase/loop), quality,
and view/debug modes where useful. Defaults must look good immediately
(the "Default" preset is the untouched defaults). Presets must be genuinely
different looks, not one-knob tweaks.

## Shader conventions

Write only `vec4 aurea_main(vec2 uv) { ... }` plus helper functions.
No `#version`. GLSL 4.50 / Vulkan semantics: strict types (no implicit
int->float), declare loop indices as `int`, compare with floats.

Engine symbols: `aurea_source` (sampler2D, the layer), named pass inputs,
`aurea.resolution` (xy texels of this pass, zw 1/xy), `aurea.time`
(x seconds, y frame, z fps), `aurea.layer` (xy layer px, zw texels per px),
`aurea.region` (xy origin px, zw size px the uv 0..1 covers),
`AUREA_PI`, `aurea_px_to_uv(px)`, `aurea_uv_to_px(uv)`,
`aurea_layer_uv(uv)`, `aurea_uv_from_layer(p)`, `aurea_srgb_to_linear(x)`,
`aurea_linear_to_srgb(x)`, `aurea_luma(rgb)`, `aurea_unpremultiply(c)`,
`aurea_premultiply(c)`, `aurea_hash(p)`, `aurea_hash2(p)`, `aurea_noise(p)`,
`aurea_fbm(p, octaves)`. uv (0,0) is top-left. Outside 0..1 textures read
transparent. Colour is linear RGB, premultiplied alpha: work in straight
alpha via unpremultiply/premultiply, or sample premultiplied directly for
displacement effects so edges stay clean.

Use `textureLod(sampler, uv, 0.0)` for offset/loop/branch samples (derivative
safety on Vulkan); plain `texture()` only for the straight-through sample.

Performance: mobile GPU, 256x256 test frame must render < 1000 ms at install.
Keep per-pixel loops <= ~64 taps total; put blurs/glows in a `scale: 0.25`
or `0.5` intermediate pass. `margin` must cover how far the effect draws
outside the layer box (glow radius, displacement, flare), 0..4096.

Prepend the shared helper block from `tools/shared.glsl` to every pass
(generators do this). Helpers are `fx_`-prefixed; do not redefine them.
Pass 2+ still sees `aurea_source` = original layer; the previous pass is the
named input sampler (e.g. `fxa`).

## Honesty rules

- AI/tracking/codec originals (Mask Prompter, Mocha, AfterCodecs...) get the
  closest shader/panel approximation AUREA allows, and the inventory notes
  the limitation. Never claim the approximation is the original algorithm.
- Names are for search compatibility; descriptions carry the independent /
  not-affiliated line. No original presets, LUTs, textures or code.

## Research-first quality rule (user feedback, 2026-12-19)

First versions worked but looked far below the originals. Before writing or
reworking an effect: research the original (vendor docs, tutorials, control
lists, promo look) and relevant Shadertoy techniques with web search, record
sources in `docs/research/<group>.md`, and implement the core algorithm
properly with own maths. Do NOT copy Shadertoy code (licences vary, often
non-commercial) — learn the technique, write your own. Match the original's
control names, order, ranges and defaults where documented; the default look
must resemble the original's promo, not a generic approximation. Adding
generic pro sections does not compensate for a weak core effect.

Usability (user: v1 was "very hard to use"): main/original controls first in
original order, defaults immediately usable like the promo, sensible ranges,
clear labels with units, generic finishing sections last. A flat list of
60 params with clutter first is a failure even if each param works.

## v3 pass: full original control sets + AEP compatibility (2026-12-19)
User asked 1000+ params: impossible in shader kind (max 252, shader3d 189;
stack/audio 1024 but stack = built-in effects only, loses custom shader).
Target instead: COMPLETE original control set first (exact AE labels, order,
defaults, ranges, units, enum options), then functional extensions, total
typically 80-160, complex systems (Particular/Form/Stardust) up to ~240.
Use visible_if section toggles so UI stays usable. Every param functional.
AEP import compat: research AE matchName per effect + param matchNames;
align param ids/labels/order/defaults to AE; record mapping in
docs/aep/<bundle>.json {pluginId, aeMatchName, params:[{id, aeMatchName,
aeLabel, unit, scale}]}. App AEP mapping mechanism unverified — sample AEP
test needed from user.
