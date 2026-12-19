# Claude GX group F — Universe transitions research (2026-12-19)

Sources (Maxon help unless noted):
- Universe Tools Locator + Plugin Overview (transition roster, `uni.[effect]`
  naming, Mix 0-100% + Transition B layer in compositors):
  https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html
  https://help.maxon.net/rg/en-us/Content/html/plugin-overview.html
- Clock Wipe: Animation curve, Start Angle (default 90), Edge Softness,
  Mirror, Mirror Type (Vertical/Flipped), Counter Clockwise; dual-clock option.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_clock-wipe.html
- Shape Wipe: Shape (Star/Circle/Square/Rectangle), Position, Start Angle,
  Rotation Speed, Reverse, Edge Softness, inner/outer stroke + colors/widths,
  Stroke Blend Mode, Stroke Glow, Glow Intensity (def 2), Glow Radius (def 4),
  Glow Noise. https://help.maxon.net/rg/en-us/Content/html/shape-wipe.html
- Glitch Transition: Transition Style (14), Compression Max, Compression Last,
  RGB Split Max, Small/Wide Glitches Max, Size, Color Mode, Color Saturation,
  Displacement, Random Seed, Unmult.
  https://help.maxon.net/rg/en-us/Content/html/glitch-transition.html
- Color Mosaic Transition: Color Map, Highlights/Midtones/Shadows, Color Mix,
  Evolution Speed, Horizontal/Vertical Scroll, Scale, Aspect, Skew, Glow Mix,
  Glow Radius, Edge Mix, Blend Mode, Seed. Colorful mosaic overlay, not just
  pixelation. https://help.maxon.net/rg/en-us/Content/html/Transitions_color-mosaic.html
- Blinds: 3D sections rotate offset, Animation (Ease In Out Quad), Tiles,
  Dolly, Direction, Motion Blur, Edge Smoothing, Lights.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_blinds.html
- Swish Pan: fast camera pan, direction Right/Left/Up/Down, per-layer exposure.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_swish-pan.html
- VHS Transition: Transition Type (Slide Down default/Up/Wipe/Cut), Tape Noise
  Type (None/Color Noise/Bad Tracking/Very Bad Tracking/Degauss), Tape Noise,
  Tape Distortion (-500..500), Random Noise, Stroke, Wrinkle Distortion/Size
  (max 20%), Color Controls, Frame Jitter, Skew, Monochrome, Frame Style 4:3.
  https://help.maxon.net/rg/en-us/Content/html/vhs-transition.html
- HalfLight: optically captured light-leak transitions, dissolve/crash styles,
  opacity/brightness/hue/direction. Closest real tool to "Light Leaks".
  https://help.maxon.net/rg/en-us/Content/html/Transitions_halflight.html
- Warp: Zoom Forward/Backward/Slide, Lens Distortion, Clip A/B Position, Scale,
  Rotation, Animation Curve, Dissolve Start/End, per-channel distortion,
  Radial/Zoom/Slide Blur. Closest real tool to Lens/Zoom/Spin transitions.
  https://help.maxon.net/rg/en-us/Content/html/Transitions_warp-transition.html
- Dolly Fade: z-space dolly + fade, Direction In/Out, Animation, Dolly,
  Motion Blur/shutter, Edge Smoothing.
  https://help.maxon.net/rg/en-us/Content/html/dolly-fade.html
- Exposure Blur / Bokeh Transition: blur + exposure bump; defocus bokeh shape,
  Blur Amount/Angle, Highlight Boost, Bokeh Ratio. Closest to Blur/Flash/Glow
  Dissolve. https://www.maxon.net/en/product-detail/red-giant/transitions

## Name verification / corrections
Real current Universe transitions in this group: Clock Wipe, Glitch Transition,
Shape Wipe, Swish Pan, VHS Transition.
- mosaic-transition -> **Uni.Color Mosaic Transition** (locator name; older
  listings shorten to Color Mosaic). Implemented as color-mosaic overlay +
  pixel-block switch, per original controls above.
- stripe-wipe -> **Uni.Color Stripe** (real Universe tool; Blinds is the
  rotating-sections tool, Linear Wipe is a single feathered edge). Implemented
  with stripe/blinds/stagger styles, tiles, order, color stripes, flip shading.
- lens-transition -> no "Lens Transition" in Universe; closest are Warp
  (lens distortion + zoom + channel distortion) and Chromatic Aberration.
  Kept assigned searchable name Uni.Lens Transition, Warp-style controls.
- Also not current Universe tools (kept assigned names, noted honestly):
  Blur/Flash/Glow Dissolve (closest Exposure Blur, Bokeh Transition, Knoll
  Light Transition), Light Leaks Transition (closest HalfLight), Prism
  Transition (Prism Displacement is a distort effect), Ripple/Spin/Zoom
  Transition (closest Warp/Dolly Fade/Turbulence). Several of these names
  exist in other suites (e.g. BCC Blur Dissolve, Film Glow Dissolve, Lens
  Distortion Wipe), which is likely where Claude took them.

## Concept errors in Claude versions
- All: GX prefix unsearchable, 8-22 params, 3-7 presets (some empty-set risk),
  generic "Transition Completion" instead of Mix-style progress with easing,
  no background choice when B clip unconnected.
- Blur/Glow/Flash Dissolve: 15-20 passes of tiny blurs, weak highlight/bokeh
  treatment; rebuilt as 2-pass (half-res defocus/highlight pass + composite).
- Clock Wipe: wedges/border invented first, original Mirror/Mirror Type/
  Counter Clockwise/Start Angle missing or buried.
- Glitch: block params first; original Style/Compression/RGB Split/Small+Wide
  Glitches/Color Mode order restored.
- Color Mosaic: only pixel-cell switch, missing the defining color-map mosaic
  overlay (Highlights/Midtones/Shadows, Evolution, Scroll, Skew, Glow/Edge Mix).
- Shape Wipe: grid-of-shapes/cross invented; original inner/outer stroke,
  stroke blend/glow/noise, Reverse, Rotation Speed restored.
- Stripe: generic bars; rebuilt toward Color Stripe + Blinds (tiles, order,
  color bands, flip shading, dolly).
- VHS: generic roll/tracking; original Transition Type, Tape Noise Type,
  Wrinkle, Stroke, Skew, Monochrome, 4:3 Frame Style restored.
- Swish Pan: missing per-layer exposure; Spin/Zoom/Lens/Ripple/Prism: thin
  single-knob warps, rebuilt with envelope-driven A/B transforms, chroma,
  motion/radial blur taps, spectral/ripple displacement maths (own code).
