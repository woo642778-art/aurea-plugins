# Research — Other_B part B quality rebuild (Memleak, TheSauceCode, PixDither, VariFont)

Date: 2026-12-19. Sources are vendor/product pages and technique references;
all shader code, bitmaps, palettes-as-typed-values and presets are our own.
Usability rule applied throughout: original/main controls first in the
original's order, promo-like default with zero tweaking, sensible slider
ranges (middle = useful), generic finishing section last (appended by
`other_b_common.plug`).

## Memleak (Haligonian) — v1 concept was WRONG

- It is NOT datamoshing. "memleak generates glitch effects by reading random
  parts of your computer's memory and interpreting it as pixel data";
  "infinite glitch visual generator… never looks the same twice"
  (haligonian.cc; pixelsorter.studio/store/memleak; aaeplugins.com/plugins/memleak).
- Only real controls: **Size** (allocated memory size, independent of layer
  dimensions; promo UI shows Size scrubbed ~134→300 changing static density)
  and **Bit Depth / Style**: "Zesty (8 bpc)", "Cloudy (16 bpc)",
  "Tripping (24/32 bpc)" — each wildly different (PluginPlay promo summary;
  vendor pages say 8/16/32 bpc). GPU-accelerated, stackable, regenerate by
  clearing AE's frame cache. Promo look: full-frame chaotic colourful memory
  texture, structured garbage (stripes, blocks), not a distorted source.
- Technique (ours): procedural byte-stream. A hash-chained byte generator
  with heap-block region types (random heap, ASCII/text runs, pointer tables
  with 0x7f/0x55 high bytes and zero high words, zero pages, float arrays,
  code-like opcode runs, 0xCD/0xDD debug-fill alignment padding), row stride
  from Size, byte misalignment, then decode the same bytes as RGBA8 /
  RGBA16 / RGBA32F (manual IEEE-754 decode: NaN/Inf holes, denormal-tiny and
  HDR-spike values, wrap/clamp/abs/fract float mapping). Seed = new dump;
  re-dump rate + byte scroll animate it. Honest limitation: procedural
  memory, not the machine's real RAM.

## TheSauceCode (Leshone Limited) — v1 concept was WRONG

- NOT a glitch effect. "Transform your After Effects footage into
  character-based ASCII art with complete creative control": captures comp
  frames, dedicated real-time editor, exports PNG sequences with alpha,
  procedural animation, an **Evolution** system interpolating settings across
  the timeline, full character customization with fills and strokes, isolated
  sessions per instance, 1:1 rendering (richardleshone.co.uk/store/thesaucecode;
  aescripts.com authors/leshone-limited; aaeplugins.com/plugins/thesaucecode).
  Promo: clean readable ASCII portrait/video, characters pulse/leap.
- Technique (ours): real glyph rendering in-shader. Own 5x7 bitmap font
  (density ramp of 16 glyphs + letters/binary/symbols/matrix-stroke sets,
  procedural braille-dot and shade-block sets), cell aspect correction
  (~0.6 width/height), per-cell multi-tap average colour, linear-light
  luminance → glyph density with gamma/contrast/cutoff, edge-boost density,
  bilinear bitmap sampling for smooth glyph edges, weight dilate/erode,
  stroke outline pass around glyphs, fill modes (source/mono/gradient/
  duotone/rainbow), background transparent/solid/darkened/blurred (alpha
  export), Evolution morphing cell size + density over time, per-character
  pulse/wave/rain/flicker/leap animation. ASCII references consulted for
  pipeline only (cell contract, aspect, ink-density ramp, 5x7 procedural
  glyphs): jpcasabianca.com ASCII density calibration; Codrops "Efecto"
  real-time ASCII; ascii-cam.com how ASCII art works. No code copied.
  Limitation: no external editor/session/PNG export — live shader equivalent.

## PixDither (Wunkolo)

- "Quantize your 8 or 16 bit per channel color footage back in time to the
  days of restricted color palettes. Featuring over 20 color palettes and
  dithering methods… Commodore 64… PICO-8… authentically recreate retro
  raster graphics" (wunkolo.itch.io/pixdither, read in full).
- Methods listed: Threshold; Floyd-Steinberg, False FS, Filter Lite,
  Zhigang Fan, Shiau-Fan, Jarvis-Judice-Ninke, Stucki, Burkes, Sierra,
  Two Row Sierra, Atkinson; Bayer 2x2/3x3/5x3/4x4/8x8; Cluster Dot 4x4/8x8;
  Horizontal 2x2/8x1/12x4; Vertical 2x2/1x8/4x12; Diagonal 5x5.
- Palettes listed: Custom (.ase swatch import), 1/2/4-bit Gray, 3/6/9-bit
  RGB, PICO-8, Gameboy, AppleII, CGA, VGA 2-bit, VGA 8-bit, VIC-20,
  Amstrad CPC, MSX, ZX Spectrum, Commodore 64, C64-Pepto, NES,
  FamiCube-Arne, Web Safe, Flipnote DSi/3DS. Operates on colour, not alpha
  (itch community thread). Controls therefore ordered Palette → Method →
  Pixel Size first.
- Technique (ours): own-typed standard palette tables (C64, PICO-8, Game
  Boy, CGA, NES, ZX, MSX, Apple II, VIC-20, custom 8) + procedural palettes
  (gray/RGB levels, Amstrad 27, Web Safe, VGA); nearest colour in Oklab /
  weighted-sRGB / redmean / luma distance; ordered Bayer 2/4/8/16,
  cluster-dot, horizontal/vertical/diagonal, interleaved-gradient
  blue-noise-ish and halftone thresholds perturbing colour pre-quantize;
  error-diffusion family approximated by one-step neighbour error feedback
  (quantize already-scanned neighbours, add kernel-weighted error — FS,
  False FS, Filter Lite, Atkinson, JJN, Stucki, Burkes, Sierra weights),
  honestly labelled approximate since true diffusion is serial; pixel size,
  palette cycling/shift, CRT mask + scanlines. Dither references: Bayer
  recursion and error-diffusion kernels (jeromem.dev Dither Lab;
  printerarchive.net ordered dithering; RWTH dithering seminar). No code copied.

## VariFont (Braindot Design)

- Native variable-font support for AE/Premiere: reads OpenType axes built
  into the font — weight, width, slant, optical size, custom axes — and
  keyframes them; **Animators** feature: Range selection (which glyphs),
  Shape control (how axes behave across the range), Randomness (organic
  variation), staggering axis values per character like AE text animators
  (aaeplugins.com/plugins/varifont; prproplugins.com; aescripts listing).
  Kinetic-typography promo: weight wave travelling across a word.
- Technique (ours, honest approximation — not real font axes): shader on the
  text layer's alpha/luma field. Weight = SDF-style threshold shift of a
  blurred-alpha pseudo-distance field (two blur scales; cf. SDF text
  weight/dilate technique, fragmentshack.com SDF text, TextMeshPro SDF
  bias/weight), width = per-character-cell horizontal stretch, slant =
  shear, optical size = field contrast/hairline thinning, custom axes =
  grade (ink density) and terminal flare (baseline/cap-band dilation).
  Animator: estimated character columns, range start/end/offset, shape
  falloffs (square/ramp/triangle/smooth/round/random), ease high/low,
  per-character randomness, axis deltas, wave/sweep/breathe/wiggly/reveal
  animation. Default visibly breathes weight+width across the word.
  Limitation stated in description: estimates characters; cannot re-shape
  real glyph outlines.
