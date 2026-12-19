# Sapphire transitions rebuild (part 6) — research notes

Sources (Boris FX Sapphire AE documentation, control names/order/defaults
only; all maths and presets are our own):

- https://borisfx.com/documentation/sapphire/ae/dissolveblur/
- https://borisfx.com/documentation/sapphire/ae/dissolvedistort/
- https://borisfx.com/documentation/sapphire/ae/dissolveglow/
- https://borisfx.com/documentation/sapphire/ae/dissolvespeckle/
- https://borisfx.com/documentation/sapphire/ae/wipeline/
- https://borisfx.com/documentation/sapphire/ae/wipeblobs/ (via search result)
- https://borisfx.com/documentation/sapphire/ae/wipechecker/
- https://borisfx.com/documentation/sapphire/ae/wipecircle/
- https://borisfx.com/documentation/sapphire/ae/wipepixelate/
- https://borisfx.com/documentation/sapphire/ae/wipestripes/

## Shared Sapphire transition structure

Foreground = current layer (starts), Background input (ends, defaults to
None), Transition Dir (Off to Bg / On from Bg), Auto Trans, Percent
(animated 0→100; here Percent is first and defaults to 50 so the
mid-transition look is visible on install), Opacity popup
(All Opaque / Normal / As Premult). Wipes share a border group: Border
Width/Color (default rgb 0.75,0,0)/Opacity/Softness/Shift, Border Glow,
Glow Width (0.1), Width Red/Green/Blue (1/1.2/1.4), Glow Color, and a
noise group (Noise Amp 1, Noise Freq 16, Noise Speed 2) that modulates
the border/glow. Grad Add/Grad Angle add a directional timing gradient
to patterned wipes (blobs/checker/stripes).

AUREA adaptation: Background and Matte are `layerImage` params. When
Background is not connected the unconnected sampler would return the
source itself, making the transition invisible, so a visibly different
B clip is synthesised from the source (horizontal flip + zoom + hue
rotation, adjustable via the Synth B controls). Matte, when connected,
gates/delays the transition field by its luma. Auto Trans is driven by
`aurea.time` with Auto Start/Duration.

Core technique (own maths): patterned wipes compute a per-pixel timing
field in [0,1] (when that pixel transitions); the mix factor is a smooth
threshold of the field against Percent with Edge Softness, and the border
band / exponential edge glow are derived from |Percent − field|. Clips
are mixed in premultiplied space to avoid alpha halos; finishing is
applied last via `sx_finish`.

## Per-effect original controls (defaults)

- **S_DissolveBlur** — Blur Amount 2, Blur Rel [1 0] (horizontal-only by
  default in AE), Blur Rel From 1, Blur Rel To 1, Blur Filter Gauss
  (Box/Triangle/Gauss). Outgoing clip blurs+fades, incoming unblurs+fades
  in. Implemented as two half-res clip passes + final anisotropic
  golden-disc blur (`sx_blur_aniso`) of both clips with opposite radius
  ramps; filter choice scales radius (box widest). Margin 256.
- **S_DissolveDistort** — Amplitude 1, Rel Amp From 1, Rel Amp To −1,
  Smoothness 0.25, Rotate Warp Dir 0, Slow In/Out 0.2, Wrap Reflect,
  Filter on. Each clip is warped by the gradient of the other; without a
  Background the original just dissolves (here the synthesised B still
  provides a gradient). Gradient sampled at 1–3 scales (Smoothness =
  sample step, Filter/Quality add wider scales).
- **S_DissolveGlow** — Dissolve Speed 3 (dissolve shorter than the glow
  ramp), Glow Brightness 6, Glow Threshold 0.2, Glow Color white, Glow
  Width 0.4, Width X/Y 1, Width RGB 1/1.2/1.4, Rel From/To Brightness 1,
  Rel From/To Width 1, From/To Offset Threshold 0, Rel From/To Color
  white. Implemented as two half-res threshold-extract passes (From/To)
  + final anisotropic blur of both, glow envelopes staggered (From peaks
  earlier, To later), dissolve compressed around the midpoint by Dissolve
  Speed, plus a mid-transition flash. Margin 256.
- **S_DissolveSpeckle** — Frequency 40, Frequency Rel Y 1, Octaves 1,
  Seed 0.23, Edge Softness 0. Noise-field threshold; extra speckle shapes
  (cells/grain/dither), field contrast and Grad Add/Angle added.
- **S_WipeLine** (slug wipe-bands) — Edge Softness 0, Angle 45, border
  group. Line projection field; extra Band Count/Duty repeat the field
  into simultaneous bands, Center and Line Curve added.
- **S_WipeBlobs** — Edge Softness 0, Frequency 6, Rel Width 1, Octaves 1,
  Seed 0.432, Shift [0 0], Grad Add 0, Grad Angle 0, border group.
  FBM noise field with optional domain warp and contrast.
- **S_WipeChecker** — Checkers Grow (Shrink/Grow), Edge Softness 0,
  Angle 45, Frequency 6, Rel Width 1, Shift, Grad Add/Angle, border
  group. Per-cell distance field (square/circle/diamond/rounded cells),
  optional alternating-cell timing stagger.
- **S_WipeCircle** — Wipe Direction Circle In, Edge Softness 0,
  Rel Width 1, Rotate 0, Center (screen centre), border group. Radial
  distance field; extra shape (square/diamond/star), ring repeats and
  radius scale. "Circle In" here = incoming clip grows from the centre,
  "Circle Out" = incoming clip closes in from the edges.
- **S_WipePixelate** — Edge Width 1, Angle 0, Pixel Frequency 20, Pixel
  Rel Width 1, Chunky 0, Seed 0.23. Blocks of the incoming clip appear
  in semi-random order; both clips are additionally pixelated with a
  block size that grows to mid-transition and shrinks after. Extra block
  ordering modes (gradient/luma/radial).
- **S_WipeStripes** — Edge Softness 0, Angle 45, Frequency 6, Shift
  Stripes 0, Grad Add 0, Grad Angle 0, border group. Per-stripe growth
  field; extra duty cycle and slide/alternate stripe modes.

## Limitations

- No true optical-flow/temporal processing; Auto Trans is time-based
  only, and Percent must be keyframed by the user for a timed transition.
- DissolveBlur filter types approximate box/triangle kernels by radius
  scaling of a gaussian-weighted disc blur.
- DissolveGlow Width RGB is approximated by per-channel glow shaping
  after a single blur per clip (not three separate channel blurs).
- Border noise modulates border/glow intensity and slightly jitters the
  field; it is not a displaced border geometry.
