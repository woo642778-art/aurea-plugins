# Scripts/Extensions Batch 3a — research notes (2026-12-19)

Sources are vendor/product pages and reputable write-ups found via web
search; feature lists below are paraphrased. No original code, icons,
presets or assets are used. AUREA panel API limits that shape every tool:
no filesystem browsing, no render queue/encoder, no project bins, no
precompose, no layer label colours, clipboard is text-only, `files.pick`
returns bytes but there is no image-import API, adjustment layers are
solids whose blend must be set in the layer panel.

## FXConsole — Video Copilot
Free workflow plugin: keyboard-summoned console to search and apply effects
and presets to selected layers; custom FX shortcuts; FX overrides (your
saved settings replace the stock effect); PNG/JPG snapshot export with an
automatic snapshot gallery, colour sampling and re-import; settings
import/export; light/dark themes; custom launch shortcut.
Sources: https://gfxdeck.com/en/resources/video-copilot-fx-console-for-after-effects
https://www.styleframe.ai/blog/fx-console-after-effects-plugin
AUREA mapping: searchable catalog (built-ins + this repo's community
effects by `plugin.<id>` key), favourites/recents/shortcut slots/overrides
in `storage`, snapshot via `comp.renderFrame` into an image control +
gallery list. No global hotkey or PNG file write in the API.

## Reach AEssential Kit — aescripts
All-in-one toolkit: search bar over commands/effects/presets/extensions/
scripts; expression editor + pre-written expressions + storage; layer,
keyframe, colour, audio-sync, comp, optimisation, crop, bounce, puppet-pin
and camera tools; anchor manager, align tools, easing sliders; bookmark
manager and thematic toolbars. Exclusive features include find/replace
text, replicate comp, BPM markers, shift layers, fit adjustment above
layers, bounce with controllers, reverse/mirror/remove keyframes, sort
layers by inPoint, master null, golden-ratio map, organise project.
Sources: https://motka.net/reach-aessential-kit-v2-0-1-free-download/
https://www.editorengine.net/aescripts-reach-aessential-kit-v2-1-3/
AUREA mapping: command search list + layer/keyframe/expression/comp tabs
implementing the subset the API supports; bookmarks in storage.

## NESLayers — Nessu
Simple free script: one-click trimmed adjustment, null and solid layers
and cinematic borders matching the selected layer's duration, including
one-frame adjustment layers.
Source: https://effectscollective.com/article/free-tools-for-after-effect-editors/
AUREA mapping: create layers trimmed to selection/comp/playhead span,
border bars by aspect preset, stack/offset options, parent-to-null.

## Project Sorter — Leyero
Auto-sorts project media on import by 20+ criteria (media type, duration,
use count, name, dates, resolution, path, extension, aspect, FPS, alpha,
audio rate/channels) with actions: move in project or on disk, rename with
wildcards, label, comment, metadata; mirror folder structure; split-view
presets; conflict flags; drag-drop import; auto-unzip.
Sources: https://www.toolfarm.com/buy/project_sorter/
https://prproplugins.com/plugins/project-sorter-2/
AUREA mapping: no bins/filesystem API, so sorting = reorder + prefix-rename
layers by type/name/timing rules, project item listing/search, numbering,
reports. Disk moves and watch folders are out of API reach.

## Rollback8 Pro — FredPelle
Advanced Super 8 film emulation, one click: grain amount, red halation in
highlights, bloom, optional square perforation on the film edge, film
burns, dirty/scratchy edges, film-stock choice; adapts the look per clip
instead of rigid overlays.
Sources: https://freevideoeffect.com/wp-json/wp/v2/posts/23835
https://gfxplugin.com/tr/product/33828/download-fredpelle-rollback8-pro
Note: despite being listed under project/layer tools in the user's list,
this is a film-look tool, not a backup/versioning tool.
AUREA mapping: panel builds an adjustment stack (this repo's Nitrate /
Halation community effects when installed, built-in saturation/exposure/
glow/blur fallback), gate weave + flicker expressions, perforation and
crop-bar shape/solid layers, burn flashes as keyframed orange solids.

## EZ Tools
Button-grid workflow panel (SOL/SHA/NUL/ADJ/CAM abbreviations): one-tap
creation of solids/shapes/nulls/adjustments/cameras, delete all effects,
precompose, keyframe helpers, time manipulation, one-tap effects
(fill/tint/blur/glow/ramp/curves).
Sources: https://www.instagram.com/reel/DTnmSO3k_Fg/
https://www.instagram.com/reel/DWR4BKhjnn4/
AUREA mapping: same grid spirit with create/effects/keyframes/time/align
tabs; precompose approximated by parenting to a named null (no API).

## AE Viewer Pro — MotionLand
Media browser: preview/import AEP, MOGRT, FFX, C4D, PSD, AI, audio with
waveforms, video, images, fonts (custom preview text, double-click apply),
scripts; collections/moodboards, favourite folders, instant search across
subfolders, preview modes, import options (import, replace, precomp),
expression-to-preset, packages, template authoring tools.
Sources: https://aescripts.com/aeviewer/
https://aaeplugins.com/plugins/aeviewer-2/
AUREA mapping: project/layer browser with search + type filter, frame
preview via renderFrame, collections/favourites in storage, font-preview
text layer, expression presets; no filesystem browsing in the API.

## imgPaster — GothLab
Paste clipboard images (PNG+alpha, JPG, WEBP, JFIF, BASE64, AVIF, GIF
first frame) straight into AE/Photoshop timeline with Ctrl+V; choose save
location (Desktop/Documents/project folder/custom); keyboard shortcut.
Sources: https://aescripts.com/imgpaster/?aff=83
https://aaeplugins.com/plugins/imgpaster/
AUREA mapping: clipboard is text-only and there is no image-import API, so
the panel reads clipboard text/base64/hex/URL, identifies the payload,
creates text/solid/note layers, keeps a paste history, and fits/positions
the selected layer. True image pasting needs an engine API.

## Pro IO — Hyper Brew (Justin Taylor)
Watch Bins link system folders to project bins and sync new assets in one
click (subfolder include/flatten/ignore, image sequences, selective sync);
Export Presets queue multiple renders with naming wildcards (version,
project, comp, date/time), destinations, subfolders, multiple output
modules; reduce/trim comp on export; allowed file endings list.
Sources: https://justintaylor.tv/pro-io-post/
https://hyperbrew.co/tools/pro-io/
AUREA mapping: watch-bin registry + sync-as-organise, export preset
builder with token naming, queue list, settings JSON via clipboard;
no filesystem/render queue in the API.

## Anubis — Battle Axe
One-click tiny MP4 export for sharing updates: dynamic naming tokens
($prj $comp $fps $app $res $date, dated subfolders), export path absolute
or relative to project, output module/render settings, MP4 quality
Low/Med/High (multiple at once), delete original render, open folder,
background render, batch selected comps, drag-drop recompress, send to
other apps, KBar support.
Sources: https://help.battleaxe.co/anubis/workflow.html
https://battleaxe.co/anubis
https://battleaxe.co/docs/anubis-tokens
AUREA mapping: token naming builder, quality/scale settings, size
estimate, queue + history in storage, frame preview; no encoder API.

## GifGun — Extrabite
One-click GIF (v2 also WEBP/WEBM/MP4) export: output folder, resize to
width, maximum colours, FPS, compression amount, loop on/off, alpha matte,
target file size, batch comps, custom JSON presets, smart compression.
Sources: https://www.gifgun.io/
https://schoolofmotion.com/blog/gif-in-after-effects
AUREA mapping: full settings panel with presets (storage + JSON clipboard),
size estimation, batch queue, frame preview; no GIF encoder in the API.

## Railcut — Jake in Motion
Track-based NLE timeline inside AE: layers become clips on video/audio
tracks; Select, Track Select, Ripple, Rolling, Rate Stretch, Razor/Slip/
Slide, Pen, Zoom, Hand tools; thumbnails + audio waveforms; ripple
editing; linked A/V; clip groups; work-area tools (mark in/out/clip,
extract/lift); label colours/blend modes; nudge 1/10 frames; text editing;
paste insert; shortcut presets (Premiere/Resolve/FCP/AE); snapping.
Sources: https://docs.railcut.com/getting-started/what-is-railcut/
https://aaeplugins.com/plugins/railcut/
AUREA mapping: clip list (list control) + editing operations panel:
blade split, ripple delete/trim, rolling, slip/slide approximations,
rate stretch via retiming keys, nudge, markers, extract/lift. No custom
timeline canvas, waveforms or thumbnails in the declarative UI.
