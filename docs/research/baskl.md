# BASKl Suite — research notes (quality rebuild, 2026-12-19)

Independent implementation notes. Vendor pages were read for control names,
order, ranges, defaults and promo look only. No vendor/Shadertoy code, presets,
LUTs or assets were copied; all maths below is written from scratch for AUREA.
Every original here is an AI tool; the AUREA versions are honest shader
approximations with no AI model (stated in each description).

Usability rule for this rebuild (user feedback): the original's main controls
come FIRST, in the original order, with the original defaults where documented,
so the effect looks right with zero tweaking. Generic finishing (grade, grain,
vignette, blend) goes LAST and is trimmed. Presets are one-tap looks.

## Sources

Vendor documentation (primary, control tables below):
- AI Relight: https://baskl.ai/support/docs/ai-relight
  Product: https://baskl.ai/ai-relight
- AI Color Match (Pro = 16/32 bpc + Save LUT):
  https://baskl.ai/support/docs/ai-color-match
  Product: https://baskl.ai/ai-color-match
- AI Depth of Field: https://baskl.ai/support/docs/ai-depth-of-field
- Diffusae 2 (the current Diffusae): https://baskl.ai/support/docs/diffusae-2
- Quick Matte 2 (the current Quick Matte):
  https://baskl.ai/support/docs/quick-matte-2
- Vision 2 (the current Vision): https://baskl.ai/support/docs/vision-2
- Concept Buddy (discontinued; no vendor docs page found):
  https://aaeplugins.com/plugins/concept-buddy/ and
  https://aescripts.com/authors/baskl-ai/products/?tag=image
  ("Design by interacting with AI in realtime", packshots, sketch iteration,
  VJ loops; Windows/NVIDIA, 8/32 bpc.)

Technique references (learned from, not copied):
- 2.5D relighting, raymarched height-field shadows, Blinn-Phong/GGX,
  wrap/half-Lambert: https://people.it.tamu.edu/~ps41/pr03/index.html
- Reinhard colour transfer vs CDF histogram matching:
  https://mohsenpirmoradiyan.com/notes/colour-transfer-and-histogram-matching/
  https://www.tonecopy.com/en/blog/reinhard-color-transfer
- DoF circle of confusion, scatter-as-gather, highlight-weighted bokeh:
  https://gamedev.net/shaderlab/56-depth-of-field-and-bokeh/
  https://www.patreon.com/chrumpet/posts/complex-bokeh-168496553
- Chroma/subject matte refinement, despill (clamp dominant channel toward the
  other two), choke/feather/levels, light wrap:
  https://www.aphelion-community.com/docs/editor/tutorials/06-keying-and-compositing
  https://vectree.io/pdf/c/chroma-key-mathematical-logic
- Halation vs bloom vs mist diffusion physics:
  https://lumiere-camera.com/blog/halation-bloom-mist-film-glow
- Kuwahara / anisotropic Kuwahara painterly abstraction (sector means weighted
  by variance, structure-tensor orientation):
  https://vidar.games/posts/anisotropic-kuwahara/
  https://vinniegarcia.com/tech/vision/kuwahara/
- Saliency/attention heatmaps and detection overlays:
  https://nonstrict.eu/wwdcindex/wwdc2019/222/

## 1. AI Relight

Original: neural net estimates surface orientation + depth; up to 3 virtual
lights wrap around faces/objects as if the shot were 3D. Promo: warm key
raking across a dancer/portrait, light-only render used creatively (neon).

| Control (original order) | Range / default |
|---|---|
| Output Mode: Result / Light | Result |
| Model Type: Original / Normalized w Padding / w/o Padding / w Resize | Original |
| Quality: Fastest 256 … Fast 768 … Accurate 2048, Custom | Fast |
| Custom Resolution | 256–8196, 512 |
| Use Comp Lights (Pro, AE) | — |
| Temporal Consistency Enable / Frames to Average (Pro) | off / 2–10, 5 |
| Depth Cut Enabled / Near / Far / Smooth | off / −100–100, 1 / −100–100, 20 / 0–100, 5 |
| Light 1/2/3 Enabled | 1 on, 2+3 off |
| Light Position X, Y, Z (Z toward camera) | — |
| Light Color | white |
| Light Intensity | 0–500%, 100% |
| Light Gamma (falloff as surface turns away; higher = tighter) | 0–10, 2.2 |

AUREA approximation: height field = large-form blurred luma + detail
(luma − blur) + alpha edge; Sobel normals at two scales blended; pseudo-depth
from blurred luma/detail/chroma/radial/vertical cues. Each of 3 lights:
wrap diffuse `pow(clamp((N·L+wrap)/(1+wrap)), gamma)`, inverse-square-ish
attenuation from XYZ position, GGX-ish specular, height-field raymarch
self-shadow toward the light, depth-cut mask. Light is *added* over the
footage (albedo × light), matching "Result"; "Light" outputs light on black.
Default: Light 1 warm-white, upper-left, intensity 100 — visible but natural.

## 2. AI Color Match Pro

Original: pick a Color Style Image layer, click Match at Playhead; a neural
net compares frames and bakes a 3D LUT matching exposure, contrast, white
balance "and more". Pro adds 16/32 bpc and Save LUT (.cube, 32-point).

| Control | Range / default |
|---|---|
| Color Style Image (layer) | — |
| Match at Playhead (button) | — |
| Save LUT (Pro, button) | — |
| Intensity | 0–200%, 100%; above 100 diminishing (200% ≈ 150% strength) |

AUREA approximation: statistics are gathered live in-shader from a jittered
grid over source and reference (downsampled passes): per-channel mean/std in
an opponent (luma + two chroma) space (Reinhard transfer), 8-bin luma
histograms for CDF quantile mapping, shadow/midtone/highlight zone means,
hue-bin palette means, soft black/white points. Skin-tone protection,
highlight/shadow protection. Intensity uses the documented diminishing curve
above 100%. With no reference connected, a built-in "style target" statistic
set (teal-orange, faded film, etc.) is matched instead so the default still
does something promo-like. No LUT export is possible in a shader; noted.

## 3. AI Depth of Field

Original: depth-estimating net + subject-finding net; bokeh blur by distance
from focus plane; alpha kept. Promo: subject tack sharp, background melted
into round bokeh, highlights glowing.

| Control (original order) | Range / default |
|---|---|
| Different Radius Near/Far | off |
| Radius (near, or both) | 0–100, 30 |
| Radius Far | 0–100, 30 |
| Aspect Ratio (bokeh shape; >1 vertical stretch) | 0–2, 1 |
| Highlight Glow | 0–100%, 10% |
| Quality (blur samples) | 0–100%, 100% |
| Auto Focus on Subject | on |
| Show Focus Mask (white sharp, black most blur) | off |
| Focus By Point / Focus Point | off / centre |
| Focus Distance (0 nearest – 100 farthest) | 50 |
| Focus Region Size (depth of sharp zone) | 0.1–50, 5 |
| Depth Quality | 1–5, 3 |
| Enable Focus Clarity / Focus Clarity Amount | on / 100–1000, 500 |

AUREA approximation: pseudo-depth (blurred luma + detail + chroma + radial +
vertical + alpha cues, edge-aware smoothed in a half-res pass). Auto focus =
saliency-weighted depth near frame centre (subject prior); focus-by-point
samples depth at the point; focus distance maps 0–100 onto depth. Signed CoC
from depth vs focus plane and region size; scatter-as-gather disc sampling
(golden-angle spiral) where each tap's weight depends on whether that tap's
own CoC covers the output pixel (prevents sharp foreground bleeding into
blurred background and vice versa), highlight pre-boost for glowing bokeh
balls, aperture shape (round/hex/square/triangle/anamorphic via Aspect
Ratio), edge-brightened bokeh rim, focus-clarity blend of untouched pixels
near the plane.

## 4. Diffusae

Original (v2): generative image-to-image redraw inside the host. 10+ models
(SD 1.5/2.1, SD2-Depth, LCM/Turbo fast models, SDXL, temporal, Instruct
Pix2Pix, Illusion Diffusion, ControlNet Scribble/Canny, FLUX). Promo: footage
restyled as anime/oil/cyberpunk while keeping composition.

| Control (original order) | Range / default |
|---|---|
| Model | SD-Turbo default |
| Prompt(s), each with Strength (blended by relative strength) | — |
| Negative Prompt (only when Guidance > 1) | — |
| Strength (distance from original) | 0–100%, 70% |
| Quality: Normal / High / Very High / Custom steps | Normal |
| Custom Steps | 1–49, 20 |
| Seed (−1 = random) | 42 |
| ControlNet Strength (Illusion) | 0–200%, 150% |
| Guidance Start / End | 0% / 100% |
| Guidance Scale | 0–50, 7.5 |
| Image Guidance Scale (Instruct) | 0–10, 1.35 |
| Scheduler: Auto / PNDM / DDPM / DDIM / Heun / Euler / LMS / LCM / DPM | Auto |
| Internal Render Size / Resize Method | Auto |

Note: v1 of this batch wrongly treated Diffusae as a diffusion *filter*
(mist/halation). It is a generative restyler; rebuilt as such.

AUREA approximation (no diffusion model, no text prompts): "prompt" becomes a
Prompt Style selector (two blended styles with strengths, like weighted
prompts) driving palette/hue/detail synthesis; the redraw core is multi-scale
edge-preserving abstraction (bilateral pre-pass + sector/Kuwahara flattening),
soft palette quantisation, seeded fbm detail synthesis modulated by edges and
luma, and model modes that change the conditioning: Depth (depth-shaded),
ControlNet Canny/Scribble (edge-line guided), Illusion (luma-layout pattern),
Instruct (gentler, image-guidance weighted), Temporal (steadier detail).
Strength mixes original→redrawn; Guidance Scale pushes style harder;
negative-prompt strength suppresses saturation/detail noise.

## 5. Quick Matte

Original (v2): AI background removal on any scene, no green screen. Refine
Edges runs a second matting net (Full Image or edge Patches) for hair.

| Control (original order) | Range / default |
|---|---|
| Output: Cutout / Matte | Cutout |
| Refine Edges: None / Full Image / Patches | None |
| Resolution (analysis size) | 256/512/768/1024; 512 Mac, 1024 Win |
| 256 at Non-Full Res (AE) | off |
| Despill Strength (green spill, Cutout only) | 0–1, 0 |
| Threshold (shifts soft matte; 0.5 = as-is) | 0–1, 0.5 |
| Feather | 0–50, 0 |
| Invert Matte | off |

Note: v1 treated this mainly as a chroma keyer. It is a subject cutout;
rebuilt as such (chroma distance is only one cue).

AUREA approximation: subject matte from a background colour model sampled
along the frame border, colour/chroma distance from that model, centre
subject prior, centre-surround saliency, detail/alpha cues, combined
logistically; edge refinement by bilateral (guided-filter-style) smoothing of
the matte against the image colours, choke/erode-dilate, levels
(black/white clip, gamma), feather blur, threshold shift exactly as
documented, despill by clamping the dominant spill channel toward the mean
of the other two (green/blue/auto), light wrap and contact shadow for
compositing. Honest limit: without a segmentation net, busy backgrounds that
match the subject's colours will leak; centre prior + border model is the
best shader-only prior.

## 6. Concept Buddy

Original (discontinued, sparse docs): realtime AI design assistant in AE —
interact with an AI render as you work; packshot mockups, iterating on
hand-drawn sketches, VJ loops. Windows + NVIDIA ≥6 GB VRAM, 8/32 bpc.

AUREA approximation: a realtime concept-render styliser. Workflow modes first
(Packshot / Sketch Render / VJ Loop / Matte Painting / Environment), prompt
style + creativity (strength), structure preservation, seed; core is the same
family of painterly abstraction as Diffusae but presented as concept art:
sector/Kuwahara flattening with structure-tensor-ish orientation, tri-tone
colour script, ink edge lines, hatching in shadows, paper texture, wash,
atmosphere, studio backdrop + floor shadow for packshots, looping animated
shimmer/hue drift for VJ loops. Distinct from Diffusae by presentation
(paper/ink/backdrop/VJ) rather than model conditioning.

## 7. Vision

Original (v2): computer-vision overlays for surveillance/sci-fi HUD looks.
Six modes: Classic Object Detection, Any Object Detection (default), Pose
Estimation, Saliency Map, Face Detection, Scene Captioning. Presets: Default,
Faces Network, Anonymizer, Anonymizer (FUI), Terminator, Edges Attention,
Floating Boxes.

| Control (original order, abridged) | Range / default |
|---|---|
| Mode | Any Object Detection |
| Model Size: Fastest / Medium / Precise | Fastest |
| Search for Objects (text) | — |
| Confidence Threshold | 0–100%, 50% |
| Image Size | 32–4096, 640 |
| Overlap Tolerance | 0–1, 0.6 |
| Max Detections | 0–10000, 300 |
| Enable Tracking | off |
| Render: On Image / On Black / On Transparent | On Image |
| Color Palette: Random/Poppy/Military/Pastel/Turbo/Red Alert/Neon/Sunset/Retro | Random |
| Pixelate (inside boxes) | 0–256, 0 |
| Show Boxes / Box Corner Radius / Fill Opacity / Line Width | on / 0–40, 5 / 0–100%, 12% / 0–20, 2 |
| Show Labels / Show Confidence / Show as Percentage | on / off / on |
| Font Size / Text Background Opacity | 8–72, 24 / 0–100%, 90% |
| Network Lines / Connections / Type (Straight/Curved) | off / 1–5, 3 / Straight |
| Saliency Model: SimDINOv2 / Vanilla Gradients / Guided Backprop | SimDINOv2 |
| Saliency Output: Heatmap Overlay / Only / Grayscale / Masked Original | Overlay |
| Colormap: Jet/Hot/Viridis/Plasma/Inferno/Magma/Turbo | Jet |
| Overlay Opacity / Threshold / Blur Radius / Grid Resolution | 0–1, 0.5 / 0–1, 0 / 0–50, 0 / 0–128, 64 |
| Tile Count / Attention Head / Target Class | 1–8, 1 / −1 avg / −1 auto |

Note: v1 treated Vision as a cinematic film grade — wrong product. Rebuilt
as the detection/saliency HUD.

AUREA approximation (no vision model, no real labels): saliency field from
centre-surround contrast (image vs two blur scales), chroma pop, edge energy
and centre prior. Detection = grid cells whose centre saliency/contrast pass
the confidence threshold (overlap tolerance suppresses weaker neighbours,
max detections caps by rank hash); boxes are drawn per cell with rounded
corners, fill, label bar with pseudo-text ticks and confidence bar, palette
colours per cell, pixelation inside boxes, network lines to active
neighbours. Pose = skeleton nodes/lines at salient cell points; Face = oval
rings; Caption = caption bar with pseudo-text. Saliency mode = colormapped
heatmap with grid quantisation exactly as documented. Labels cannot be real
words in a shader; pseudo-text ticks stand in, noted in the description.

## Cross-cutting technique notes

- Pseudo-depth/normals are the weak point of every approximation here; the
  rebuild invests in multi-cue depth (blurred luma for large form, detail
  energy, chroma, radial/vertical priors, alpha) and two-scale normals
  instead of v1's single-gradient normals, which looked embossed.
- Loops stay ≤64 taps/pass; blurs/glows/statistics live in 0.25/0.5 passes.
- Defaults are the promo: Relight Light 1 on at 100%, Color Match Intensity
  100%, DoF Radius 30 auto-focus, Diffusae Strength 70% seed 42, Quick Matte
  Cutout threshold 0.5, Vision Any Object boxes+labels, Concept Buddy
  realtime concept render. Finishing controls default near-neutral.
