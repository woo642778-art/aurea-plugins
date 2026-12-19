# Research: Vimager + Other_A quality rebuild (2026-12-19)

# Vimager batch — research notes (quality rebuild, 2026-12-19)

Independent implementations. Techniques learned from sources below; no
original or Shadertoy code copied (licences vary). Where the original is an
AI model, a shader can only approximate — stated per effect and in each
plugin description.

Usability rule applied throughout (user follow-up): original/main controls
first in original order, defaults give the promo look immediately, sensible
ranges, labels with units, generic finishing (grade/glow/grain/vignette/
blend) last — and dropped entirely where it does not serve the effect
(e.g. no glow/grain/vignette on ScaleUp/ColorX/ContrastUp).

## Originals (vendor / aescripts listings and product write-ups)

### SpeedX — AI time remapping
- Optical-flow frame interpolation, occlusion-aware; slow motion, speed
  ramps, frame-rate conversion (e.g. 24→120 fps).
- Two retiming modes: **Speed Ratio** (multiplier) and **Frame Number**.
- Four interpolation modes: **Smooth, Sharp** (both AI; Sharp is the
  documented default since v1.2), **Nearest, Blend**.
- v1.3 adds AI **Motion Blur** up to **400%** (4× a 360° shutter).
- Promo look: clean intermediate frames, natural trails on speed-ups.
- Sources: https://gfxdeck.com/en/resources/aescripts-speedx-v1-3-0 ,
  https://aaeplugins.com/plugins/speedx/ ,
  https://prproplugins.com/plugins/speedx/
- Adopted: control names/order above (retime mode, ratio/frame number,
  interpolation mode default Sharp, motion blur 0–400%). Shader approx:
  half-res block-match motion estimation vs previous frame (patch cost,
  coarse+refine search, confidence/occlusion weight), motion-compensated
  warp of both frames to the intermediate phase, accumulation along the
  vector for motion blur. Honest limit: one history frame, no learned
  flow/occlusion inpainting; large/complex motion will artifact where the
  AI original would not.

### ScaleUp — AI upscaling
- Enlarge up to **10×** with a neural network; reduces noise and
  compression blocks while preserving/recovering detail.
- Two modes: **Sharp** (fine detail, realistic) and **Cartoon** (clean
  edges, removes compression artifacts in animation). Simple one-click
  controls, GPU/Vulkan.
- Sources: https://www.toolfarm.com/news/top-5-under-99-premiere-pro-plug-ins/ ,
  https://pluginlane.com/plugin/scaleup/
- Adopted: Sharp/Cartoon mode first, scale 1–10×. Shader approx: real
  reconstruction kernels (Catmull-Rom bicubic / Lanczos-2 / bilinear /
  nearest over the simulated low-res grid, 4×4 taps), guided-filter base,
  multi-band detail (micro/mid/large) with soft coring thresholds so noise
  is not amplified, edge-directed sharpening with halo suppression,
  flat-area denoise, deblock. Honest limit: cannot hallucinate lost
  texture like the network; it reconstructs and enhances what is there.

### StyleX — AI stylization
- Two modes: **Cartoon** (trained on tens of thousands of cartoon images;
  cartoon/drawing/painting/halftone looks) and **Style Transfer** (match
  any supplied reference image/video; 60+ sample styles included).
- Controls: **Style scale** slider (fine→coarse), **Chroma blend** (keep
  original colour in drawing/painting), **Luma blend** (colour transfer).
- Sources: https://www.toolfarm.com/buy/stylex/ ,
  https://pluginlane.com/plugin/stylex/ ,
  https://aaeplugins.com/plugins/stylex/
- Adopted: Cartoon/Style Transfer mode first, style scale, chroma blend,
  luma blend, reference layer input. Shader approx: anisotropic
  (structure-tensor-aligned) Kuwahara quadrant filter at half res for
  painterly flattening, bilateral refinement, posterize/palette mapping,
  ink/pencil-hatch/halftone-dot edges, paper/canvas texture, and for
  transfer: reference chroma/texture combined with stylized luma.
  Honest limit: no learned style representation; reference matching is
  colour/texture statistics, not semantic style.

### ContrastUp — contrast, shadows/midtones/highlights
- Global **and local** contrast enhancement; separate
  **Shadows / Midtones / Highlights** adjustment preserving a natural
  look without flicker artifacts; **histogram** adjustment slider.
  (Not a dehaze tool — v1 wrongly centred dehaze; removed.)
- Sources: https://prproplugins.com/plugins/contrastup/ ,
  https://pluginlane.com/plugin/contrastup/ ,
  https://gfxplugin.com/product/154/download-contrastup.html
- Adopted: Contrast, Shadows, Midtones, Highlights, Histogram first.
  Core: local mean/variance pass → CLAHE-style tile contrast with clip
  limit and bilinear tile-centre interpolation, zone gains with Gaussian
  luma weights, detail-band local contrast with halo gating. This one is
  not AI; a shader can match the class of algorithm closely.

### ClearPlus — dehaze / underwater / low light (NOT denoise)
- v1 mis-assigned this as a denoiser. Original: hazy, underwater and
  low-light enhancement; also sky enhancement.
- Controls: **Dehaze** slider with **advanced dehaze mode** (fewer halos
  around high-contrast edges), **Shadows/Highlights** recovery,
  **Histogram** equalization (flicker-reduced), **White balance**
  (pair with dehaze underwater), **Details** slider (added v2.2).
- Sources: https://prproplugins.com/plugins/clearplus/ ,
  https://pluginlane.com/plugin/clearplus/ ,
  https://aaeplugins.com/plugins/clearplus/
- Adopted: that control order. Core: dark-channel prior (min-filter patch
  at half res, atmospheric-light estimate, transmission map, guided
  refinement of transmission against image luma in Advanced mode to cut
  halos, sky protection because the prior fails on sky), underwater
  red-channel attenuation compensation + white balance, low-light shadow
  lift with shadow denoise, histogram/local contrast, detail band.
  References for the prior: He/Sun/Tang dark-channel work summarised at
  https://ikrar.dev/project/dehazing-dcp-from-scratch (model
  I = J·t + A(1−t), patch ~15, transmission floor, sky failure mode).
  Not AI; close algorithmic match is feasible.

### ColorX — selective colour (HSL + density)
- Adjust **hue, saturation, lightness and density simultaneously** on
  specific colours "with extreme precision"; subtractive saturation
  (saturate without brightening), filmic density.
- Five modes: **Hue** (red, green, blue, cyan, magenta, yellow
  individually), **Hue Custom** (pick 3 colours, individual hue ranges),
  **Saturation** (by original saturation region), **Lightness** (by
  lightness range; lift darks + pull highlights together), **Advanced**
  (define hue/saturation/luminance ranges, refine + invert mask).
- Sources: https://prproplugins.com/plugins/colorx/ ,
  https://www.psdly.co.uk/aescripts-colorx-v1-0-0-win (vendor copy),
  https://pluginlane.com/plugin/colorx/
- Adopted: mode enum first with those five modes; six hue ranges ×
  Hue/Saturation/Lightness/Density in original colour order; custom
  colours, saturation/lightness bands, advanced range mask + invert.
  Core: HSL-space adjustments with hue-distance feathered weights
  computed from a blurred (spatially feathered) guide, subtractive
  saturation coupling, density as a power-law filmic darkening.
  Defaults are neutral (identity) like the original grading tool;
  presets carry the looks. Not AI.

### DeepClear — AI deblur + denoise + contrast (NOT compression cleanup)
- v1 mis-assigned this as deblock/deband. Original has three features:
  **deblurring** (out-of-focus and motion blur), **AI noise reduction**
  (low-light/high-ISO, detail kept), **contrast enhancement** via
  advanced histogram equalization.
- Panel controls (documented): **Deblur Mode** (Defocus deblur /
  Defocus deblur sharp / Motion deblur), **Deblur** strength,
  **Contrast** (adaptive to black/white levels), **Histogram**, **Blend**
  with source.
- Sources: https://aescripts.com/deepclear/ (via search extract),
  https://prproplugins.com/plugins/deepclear/ ,
  https://gfxplugin.com/product/28804/download-aescripts-deepclear
- Adopted: Deblur Mode/strength, Denoise, Contrast, Histogram, Blend
  (blend-with-original in finishing) first. Shader approx: guided/
  bilateral denoise base + temporal blending on static areas, multi-band
  detail amplification with noise-aware regularization (Wiener-flavoured
  gain per band) for defocus, directional high-pass amplification along
  the motion angle for motion deblur, CLAHE-style histogram. Honest
  limit: no learned deblur/denoise; severe blur/noise cannot be truly
  inverted, ringing is damped not eliminated.

### FacePro — AI face masking + retouching
- Automatic face detection, pixel-level **skin mask** separating skin
  from hair/eyes/brows/lips/background, multi-face. Mask modes:
  **AI Mask, Skin Color, External, None**.
- **Blemish Removal** (trained model, context-aware, one slider),
  **Skin Smoothing** preserving fine detail (improved v1.1),
  **Whitening**, **Shine Removal**, **Color Correction** (hue,
  saturation, lightness, density, contrast for skin). Workflow order:
  blemish → smoothing/details/whitening/shine/colour → mask refine.
- Sources: https://prproplugins.com/plugins/facepro/ ,
  https://pluginlane.com/plugin/facepro/
- Adopted: mask mode first (Skin Color / External / None — no AI mask in
  a shader, stated honestly), then Blemish Removal, Smoothing, Details,
  Whitening, Shine Removal, skin HSL+density+contrast. Core: chroma-
  ellipse skin mask (more tone-robust than an HSV wedge), frequency
  separation (low tone / mid blemish band / high pore texture from two
  bilateral scales; attenuate mid band where it deviates like a blemish,
  keep high band), shine compression on skin highlights, tone evening on
  the low band only. Honest limit: colour mask cannot separate skin from
  skin-coloured background/hands like the AI mask; no semantic blemish
  inpainting.

## Technique sources (learned, not copied)

- Guided filter (local linear model q = a·I + b, a = cov/(var+eps);
  edge-preserving, no gradient reversal; dehaze/joint-upsample use):
  https://people.csail.mit.edu/kaiming/publications/eccv10guidedfilter.pdf ,
  https://en.wikipedia.org/wiki/Guided_filter ,
  https://mediacoding.dev/library/build-a-guided-filter-for-matting-and-denoising
  → guided base/detail split in ScaleUp, ClearPlus transmission
  refinement, DeepClear denoise.
- Bilateral vs guided vs Kuwahara (quadrant most-uniform) vs non-local
  means families: https://aligngeo.com/docs/map-builder/toolboxes/remote-sensing/filters/
  → bilateral bases, anisotropic Kuwahara in StyleX.
- Dark-channel prior + CLAHE baseline, failure on sky/white:
  https://ikrar.dev/project/dehazing-dcp-from-scratch
- Frequency separation (low = tone/colour, high = texture; bilateral
  low-pass preserves features; radius separates blemish from pore):
  https://www.affinity.studio/blog/frequency-separation-explained
  → FacePro three-band retouch.
- Shadertoy topic searches (bilateral denoise, Kuwahara, temporal
  accumulation) returned no indexable shader pages via search; technique
  choices above come from the papers/docs listed. No Shadertoy code was
  read or copied.
- Debanding: low-gradient detection + blur blend + interleaved-gradient-
  noise triangular dither (own formulation) in DeepClear/ClearPlus.
- Temporal accumulation: confidence-weighted blending with the previous
  frame only where frame difference is small (static areas) for
  DeepClear denoise; motion-compensated accumulation for SpeedX.

## Architecture adopted

4 passes/effect: (1) half-res core base — bilateral / Kuwahara /
dark-channel min-filter / local mean+variance / block-match motion /
mask guide; (2) quarter-res large-scale blur of the base (tone/transmission
smoothing); (3) quarter-res glow source (only composited where the effect
keeps a glow section); (4) full-res reconstruction. Loops ≤64 taps/pass.
Finishing sections tailored per effect and placed last; defaults clean
(glow/grain/vignette 0) so the core look is what you see first.

---

# Other_A research (Bendio, Color Llama, Colour Scheme Generator, Composite Brush,
# DehancerPro, Despill Maestro, Diopter, Dust Transition, FluidMap, Furikake)

Research-first notes, 2026-12-19. Techniques learned, all shader maths written
from scratch; no Shadertoy/vendor code copied. Usability rule applied throughout:
original/main controls first in original order, promo-look defaults, sensible
ranges, units in labels, generic finish last and trimmed to what serves the effect.

## Bendio (Animatable, aescripts)
- NOT a generic warp. Bend is an angle (90 = right angle, 180 = U, unlimited
  beyond 360), with Start and End points defining where the bend happens.
  Pixels before Start and after End stay rigid (Render Pre/Post-Bend = Static),
  unlike CC Bend It which crops aggressively. Width Ratio widens the revealed
  bent area. Composite Operator decides over/under when the bend overlaps
  itself; Composite Opacity affects that self-compositing. Up to 8 attach
  points generate nulls that follow the bend (character rigs); Convert To Mask
  workflow for continuously-rasterized layers. CC Bend It value x1.8 = Bendio
  degrees.
- Sources: https://bendio.docs.animatable.co/ ,
  https://bendio.docs.animatable.co/how-it-works/ ,
  https://bendio.docs.animatable.co/attach-points/ ,
  https://bendio.docs.animatable.co/tips-and-faq/
- Adopted: exact circular-arc bend geometry between Start/End with rigid
  pre/post sections, inverse mapping per region, multiple arc-wrap candidates
  composited by Composite Operator/Opacity, Width Ratio, attach-point markers
  drawn at forward-mapped positions (null parenting itself is not possible in
  a shader; markers show where attach layers would sit).

## Color Llama (Chris Vranos, aescripts)
- "Like Colorama, but fuzzier": pairs of colours turn one colour into another.
  Style: Change Color (offset: grey swatch + white target brightens similar
  colours) vs Replace Color (similar greys become exactly white). Color Blend:
  Smooth (gradual falloff), Sharp (Keying, less bleed, for greenscreen),
  Posterized (abrupt, stylized, e.g. poster look). LUT Softness blurs target
  colours together in 3D colour space. Swatch Color / Target Color pairs with
  Target Hue/Saturation/Lightness sliders; expand a swatch's reach by
  shift-clicking; brand-colour matching by hex, camera matching, .cube LUT
  export (not possible in shader; noted as limitation).
- Sources: https://aescripts.com/tag/product/list/tag/compositing-tools/?aes_compatibility_aftereffects=360
  (product copy), https://aedownload.com/aescripts-color-llama-v110 (control list)
- Adopted: 6 swatch/target pairs, fuzzy Gaussian weights in a perceptual
  (Lab-like) space, identity anchor pairs protect colours, Change = weighted
  offset field, Replace = coverage-weighted target blend, Sharp = sharpened
  weights, Posterized = winner-take-all, LUT Softness = targets pulled toward
  their weighted mean before use.

## Colour Scheme Generator (NT Productions, aescripts)
- Tiny utility: creates an adjustable 5-colour palette matching your image.
  Enable/Disable individual palette colours, adjust Gamma, Random Seed
  regenerates the palette. Pay-what-you-want.
- Sources: https://aaeplugins.com/plugins/colour-scheme-generator/ ,
  https://aescripts.com/authors/nt-productions/products/?tag=color-correction
- Adopted: real extraction, not harmony-from-base: stratified jittered samples
  across the frame (seeded), greedy maximin selection in Lab-like space with
  saturation/luma bias so the 5 colours are representative and distinct;
  per-colour enable toggles, Gamma, seed; swatch strip display plus optional
  remap/grade application and harmony snapping as extensions.

## Composite Brush (Chris Vranos, aescripts)
- NOT a paint reveal. Precise colour selector/matte tool: click-drag assigns
  selected (positive) colours, Alt-drag unselected (negative). Transfer Mode
  Color + Transfer Mode: HSV Color (copy hue, 2x saturation/lightness), Hue,
  Saturation, Luminance (2x), Normal, Increase Alpha, Stencil Alpha,
  Silhouette Alpha, Restore Original RGB/RGBA. Matte Type: Hard (fast, large
  regions), Medium (softer), Soft (deprecated), Hair v1.3 (one positive, many
  negatives, very soft, for hair/glass/smoke/fire), Soft 1.6 general. Matte
  Invert, Precision (similar pos/neg colours), Matte High/Low Level, Matte
  Blur, Matte Choke (like Simple Matte Choker), Hard Matte Gamma,
  Optimize and Soften.
- Sources: https://www.toolfarm.com/buy/composite_brush/ ,
  https://aaeplugins.com/plugins/composite-brush/
- Adopted: 4 positive + 4 negative colours, matte from signed distance
  difference (dNeg - dPos) in perceptual space through a precision-scaled
  sigmoid whose softness/gamma follows Matte Type (Hair = widest, alpha-aware),
  levels, blur/choke by ring sampling the matte, all transfer modes above
  (Restore = bypass, since a shader has no earlier effect stack).

## Dehancer Pro (Dehancer)
- Full photochemical chain, not a LUT: Input colour space, Film profile
  (60+ stocks, each at 3 exposures; Push/Pull), Film Developer (Contrast
  Boost, Colour Boost), Film Compression (Impact compresses highlights to
  midtones, White Point, Color Density), Expand (black/white point), Print
  (Kodak 2383 / Fujifilm 3513 print films, Endura paper; exposure, tonal
  contrast, color density, saturation, Analog Range Limiter), subtractive CMY
  Color Head + print toning, Film Grain (rebuilt granules, 8/16/35/65mm
  profiles, size/amount, shadow/midtone/highlight impact), Halation
  (red-orange halo; Source Limiter, Background Gain, Smoothness, Local
  Diffusion, Global Diffusion, Amplify, Hue, Blue Compensation, Impact),
  Bloom (Highlights threshold, Details, Diffusion), exposure-based Vignette,
  Film Breath (period; exposure/contrast/colour blips), Gate Weave (period,
  amount, angle), Film Damage (dust/hair/scratches), Total Impact.
- Sources: https://www.dehancer.com/features ,
  https://creativecow.net/dehancer-pro-plugin-in-after-effects/ ,
  https://www.editingcorp.com/dehancer-for-premiere-pro/
- Technique sources: halation = light through emulsion reflecting off base,
  re-exposing red layer; derive from scene highlights with soft knee, tight +
  wide halo lobes, subtract source core; per-layer H&D curves in log exposure
  with toe/shoulder; subtractive dye density with crosstalk/DIR inhibition;
  grain strongest in midtones, multi-scale clumps, correlated colour.
  https://www.komalab.app/guides/halation-and-film-grain
- Adopted: own generic stocks (no vendor LUTs/names beyond descriptive),
  density-domain crosstalk + DIR-style separation, per-layer H&D-style
  log curves, print stage, CMY density head, two-lobe halation from a
  downscaled highlight pass, bloom, multi-scale bell-weighted grain, breath,
  weave, damage. Default = daylight negative + theatrical print + grain +
  halation on, i.e. film look immediately.

## Despill Maestro (Jordan Steele, aescripts)
- Spill suppression for green/blue screen: 10 algorithms (simple averaging,
  skin-tone preservation, double green/blue bias, limit spill colour),
  suppression/softness/expansion/desaturation refinement, colour replacement
  preserving luminance, colour protection by independent Luma/Hue/Saturation
  ranges, alpha generation from spill intensity (softness, low/high
  thresholds, invert), preview modes (spill map, alpha, protection mask).
- Sources: https://www.toolfarm.com/buy/despill_maestro/ ,
  https://aaeplugins.com/plugins/despill-maestro/
- Algorithm maths (classic despill family): limit screen channel by a limit
  L from the other two channels: average (r+b)/2, double averages
  (2b+r)/3 / (b+2r)/3, min/max/red/blue limits; min ruins yellows/skin, max
  leaves spill, average is the compromise; removed spill can be returned as
  neutral/complement light to restore luminance; screen-colour subtraction
  for semi-transparent edges.
  https://www.andreageremia.it/tutorial_math_despill.html ,
  https://benmcewan.com/blog/understanding-despill-algorithms
- Adopted: 10 named algorithms implementing that family plus desaturate,
  complement-fill, skin-preserve (hue-gated), custom limit-colour projection
  and screen subtraction; soft knee, expansion via neighbour spill, protection
  ranges, replacement, alpha generation, preview views.

## Diopter (aescripts)
- Optical-effects lens: choose a lens shape (built-in shapes or another layer
  as luma matte), place/transform/feather it, apply inside the lens: fast
  blur, realistic blur, directional blur, trail, optical distortion,
  brightness, colour, chromatic aberration; overall intensity, blend modes
  Screen/Add/Multiply; 30 presets.
- Sources: https://cgarchives.com/aescripts-diopter-for-after-effects/
- Adopted: SDF lens shapes (circle, ellipse, rectangle, ring, diamond,
  half-plane split-diopter, luma-layer matte), feather/invert/transform,
  realistic bokeh gather in a half-res pass (highlight-weighted golden-disc,
  aperture shape shaping), fast blur, directional blur + trail by line
  sampling the blurred pass, barrel distortion inside lens, colour/brightness/
  chroma, blend modes. Default: feathered elliptical lens, realistic blur.

## Dust Transition (Irrealix, aescripts)
- Dissolve image into millions of pixel-sized particles. Animate Transition
  Completion 0-100%. Transition types: Linear (angle, feather), Noise (scale,
  contrast), Image (brightness drives; brighter dissolves first). Distortion
  noise types: Fractal, Fluid, Cubic, Spiral, Gabor; amplitude/scale/speed.
  Forces: gravity, wind (XY direction/strength, Z toward camera in 3D).
  Details: Gradient Ramp colourize + noise, particle Layers 1-10 (reduce
  opacity), Shine (random super-bright pixels, density), dust size,
  visibility probability, draw modes, MSAA.
- Sources: https://www.toolfarm.com/buy/dust_transition/ ,
  https://irrealix.com/docs/dust-transition/dust-transition
- Adopted: threshold field per type; particles by inverse gather over
  neighbouring cells (origin colour, age from completion minus threshold,
  displacement = wind + gravity age^2 + curl/fractal/cubic/spiral/gabor-ish
  distortion), gradient colourize by age, shine sparkles, layers as extra
  sub-cell particle sets. Default completion ~45% so the dissolve is visible.

## FluidMap (Grape Design, aescripts)
- Generates fluid mapping with noise (a map generator, used with
  Colorama/CC Toner or displacement): three fluid noise types Directional,
  Swirl, Turbulence; XY offset, scale, angle control; looping; partially
  sharp flow patterns; contrast and random seed; minimal UI.
- Sources: https://gfxplugin.com/product/39830/aescripts-download-fluidmap ,
  https://visualstorms.com/shop/fluidmap/
- Technique: curl noise = perpendicular gradient of a noise potential,
  divergence-free so flow swirls without piling up (Bridson); domain warping
  f(p + fbm(p + fbm(p))) for marbled flow (Quilez); iterative backtrace
  advection along the field for streaks.
  https://moonmodules.org/MoonLight/explanation/generative-effects.html
- Adopted: potential-field curl via finite differences, multi-step
  semi-Lagrangian backtrace, two-stage domain warp, directional streak field,
  seeded swirl vortices, sharp-flow ridging, seamless loop by circular time
  path in noise space, outputs: grayscale map (default, as original),
  colourized map, or displace the image by the field.

## Furikake (One Chance, aescripts)
- Lightweight high-performance particle generation: massive particle counts,
  GUI, Multi-Frame Rendering, Depth of Field, 32-bit colour; promo shows
  rainbow streaks, cascading shapes/cards/emoji-like sprites, geometric
  confetti. (Sprinkle = furikake.)
- Sources: https://aescripts.com/tag/product/list/tag/particles/?p=2
- Adopted: layered cell-gather particle system (3 depth layers, 3x3 cells),
  SDF shapes (sprinkle capsule, circle, confetti rectangle, star, ring,
  triangle), hashed birth/size/rotation/colour, fall + sway + spin + wind +
  turbulence, depth scale/softness (DOF), velocity stretch, palette/gradient/
  image colours, shadow/glow. Default: colourful sprinkles falling.
  Limitation: shader cell system, not a CPU sprite engine; counts are
  density-based, no custom sprite layers.

## Shared technique notes
- Palette extraction/quantization: greedy maximin (farthest-point) sampling
  in perceptual space beats plain region averaging, which muddies colours.
- Brush/matte selection: signed distance difference to positive vs negative
  colour sets gives a controllable soft matte; hair needs a much wider
  sigmoid and alpha awareness.
- Bokeh: highlight-weighted disc gather (bright samples dominate) reads as
  optical blur; plain gaussian reads as fog.
- Particle sprinkle/dust: inverse cell gather (each output pixel checks
  neighbouring cells' particles) is the single-pass way to splat particles
  in a fragment shader.
