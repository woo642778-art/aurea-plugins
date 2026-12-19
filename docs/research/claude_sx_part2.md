# Sapphire rebuild part 2 — research notes (Lighting + Render generators)

Sources: Boris FX Sapphire documentation pages (AE/OFX/AVX variants, accessed
2026-12-19) for control names/order/defaults and promo behaviour; existing
Claude `plugin.json` files in `claude-src/sx_all/<slug>/` as a starting hint,
verified against the docs. No original code, presets or assets copied; all
maths below is our own. Shadertoy-class techniques (ghost-chain flares,
distance-to-segment lightning, domain-warped fbm clouds, voronoi-edge
caustics, cellular spots) were re-derived, not copied.

- S_LensFlare — https://borisfx.com/documentation/sapphire/ae/lensflare/
  Flare elements aligned on the Hotspot→Pivot line; Lens type menu, Scale
  Widths 1.15, Rel Heights, Rays Rotate, Hotspot default lower-left area
  ([-0.444 0.176] screen coords ≈ uv [0.056 0.324]), Pivot centre, Brightness
  1, Color, Gamma/Saturation/Hue Shift, Hotspot/Rays/Other Brightness+Color,
  Rays Num Scale/Length/Thickness, Other Width, Atmosphere, Flicker, Blur
  Flare, Bg Brightness, Combine (Screen/Add/Flare Only), Tint Bg Whites,
  Affect Alpha, Edge/Center trigger groups, Occlusion input (softness/from/
  invert/use color, scale brightness/widths), Diffraction Glow + Glow
  Width/Color/Radius, Performance, Opacity. Promo: bright core + rays at
  hotspot, coloured ghost discs/rings marching through pivot to opposite side,
  faint halo. Ours: analytic ghost chain (16 max, hex/circle/ring shapes per
  Lens type), angular-spike rays, anamorphic streak, halo ring, bright-extract
  blur pass for diffraction glow, occlusion sampled at hotspot.
- S_LightLeak — https://borisfx.com/documentation/sapphire/ofx/lightleak/
  Three independently adjusted leak elements over Background, optional Mask.
  Global Scale Lights 1, Offset Darks, Color, Hue Shift, Saturation 1
  (-2..8), Gamma 1, Speed 1, Shift, Flicker Amp 0.2/Freq, Random Motion,
  Seed 0.123, Bg Brightness, Combine Screen, Affect Alpha, Glow
  Brightness/Width/Threshold. Per element: Enable (1 on, 2/3 off), Size
  (2/2/0.25), Rel Height, Brightness (0.2/1/1), Speed, Angle 175, Center,
  Outer/Mid/Center colors (el1 yellow→orange→red), Midpoint, Softness,
  Noise Amp/Freq/RelY/Detail/Boil Speed. Promo: huge soft warm wash bleeding
  from a corner/edge. Ours: elliptical noise-warped 3-stop radial blobs
  drifting along their Angle, flicker, half-res glow pass. (Param cap forces
  dropping some per-element noise sub-controls; kept the visible ones.)
- S_SpotLight — https://borisfx.com/documentation/sapphire/ofx/spotlight/
  (Note capital L in the original name.) One/two spotlights: intersection of a
  3D cone with the image plane from Light position + Z, Aim, Spread Angle 45,
  Softness 0.3, Falloff Power; Light Bright 0.8 (negative = dark spot), Color;
  Ambient Bright 0.2 + Color, All Lights Bright/Color, All Aims/All Shift,
  Combine (Lights Only/Mult/Add/Screen/Overlay, default Mult), Mask. Moving
  Aim away from Light turns circle into ellipse/hyperbola. Ours: exact
  cone-plane cosine test per pixel (ellipse emerges naturally), distance
  attenuation, optional gobo patterns + beam haze as deep extras.
- S_Zap — https://borisfx.com/documentation/sapphire/ae/zap/
  Lightning between Start/End with optional spline Control Points 1-4
  (Point 3 enabled by default), Bolts 1, Vary Endpoint, Bolt Width, Vary
  Width, End Pointiness, Wiggle Start/Speed, Rand Seed 0.123, Wrinkle Amp 1,
  Curve Amp 0.5, Branchiness 1 (0..20), Branch Angle 65, Branch Length 0.5,
  Glow Bright 2, Glow Color [0.5 0.5 1], Glow Width 0.224, Glow Width
  R/G/B 0.5/1/1.5, Zap Bright/Color, Start Offset, Length, Bg Brightness,
  Combine Screen, Atmosphere, Opacity, Show, 3D Swivel/Tilt/Camera Zoom,
  Matte. Promo: white crackling bolt, blue-violet glow, small branches.
  Ours: Catmull-Rom spline sampled to segments, multi-scale perpendicular
  fractal displacement re-seeded per frame step, distance-to-segment core,
  recursive-look branches, half-res field + per-channel-width glow blur.
- S_Caustics — https://borisfx.com/documentation/sapphire/ofx/caustics/
  Pool-bottom light patterns; Source + Bumps height input + Mask. Ray Focus
  15, Ray Density 2, Ray Blur 0.02, Frequency 3, Complexity 2.5, Shift,
  Speed 1, Seed 0.123, Blur Bump Image, Brightness1 0.5, Color1 white,
  Color0 deep blue [0 0.05 1], Offset0, Bg Brightness, Bg Combine Screen,
  Input/Output Opacity, Mask group. Ours: animated voronoi-edge web
  (F2-F1) at 2-3 warped scales, focus exponent, chromatic fringe, bump-layer
  gradient distortion when connected.
- S_Clouds — https://borisfx.com/documentation/sapphire/ae/clouds/
  Procedural noise texture; Frequency 2, Frequency Rel X 0.4, Octaves 8,
  Seed 0.234, Boiling Mode/Details 0.55/Speed, Shift Start, Shift Speed
  [0.5 0], Pre Scale Lights/Offset Darks, Brightness1, Color1 white, optional
  Mid Colors, Color0 black, Offset0, Scale Lights, Offset Darks, Hue Shift,
  Saturation, Bg Brightness, Combine Clouds Only, opacities, Mask. Promo:
  grayscale fractal cloud field. Ours: domain-warped multi-octave fbm density
  at half res with stored gradient for sun shading, coverage/softness shaping.
- S_Gradient — https://borisfx.com/documentation/sapphire/ae/gradient/
  Start (top) / End (bottom) points + colors (white→black), Pre Scale/Offset,
  optional Mid Colors 1-3, Scale Lights, Offset Darks, Hue Shift, Saturation,
  Swap Colors, Brightness, Add Noise (anti-banding), Smooth Curve (S-curve),
  Bg Brightness, Combine Grad Only, opacities, Mask. Ours adds shape modes
  (radial/conical/reflected/diamond/square/spiral), stop positions, repeat,
  warp and posterize as deep extras; default stays the original linear ramp.
- S_Grid — https://borisfx.com/documentation/sapphire/avx/grid/
  Boxes [24 16], Grid Size 1, Size X 1, Size Y 0.75, Shift, Line Width,
  H/V Line Rel Width, Major Line Spacing 4, Major Line Width 2.5, Brightness,
  Color, Grid Opacity, Latitude/Swing/Roll rotation, Z Dist 1, Tele Lens
  Width, Bg Brightness, Combine Over, Opacity, Mask. Ours: perspective plane
  projection (tilt/swing foreshortening + divide), analytic AA line distance,
  major/minor colors, dash/dot/cross styles, distance fade, glow pass.
- S_TexturePlasma — https://borisfx.com/documentation/sapphire/ofx/textureplasma/
  Electrical plasma texture; Noise Frequency 1.2, Freq Rel X, Noise Octaves 4,
  Noise Seed 0.12, Add Grad [0.1 0], Layers 4.5, Threshold 0.5, Shift, Phase
  Start/Speed 1 (undulating lines), Brightness, Color, Glow Brightness 3,
  Glow Color light blue, Glow Width + R/G/B widths, Bg Brightness, Combine,
  opacities, Mask. Ours: warped-fbm phase field, sine-layer filaments with
  ridged sharpening, colour ramp, per-channel glow blur.
- S_TextureSpots — https://borisfx.com/documentation/sapphire/ae/texturespots/
  Distortable spot field; Frequency 8, Radius 1, Seed 0.23, Rand Warp
  Amp 0.2/Freq 1, Shift, Warp Start, Warp Speed [0.5 0], Pre Scale/Offset,
  Brightness1, Color1 white, optional Mid Colors, Color0 black, Offset0,
  Scale Lights, Offset Darks, Hue Shift, Saturation, Invert, Bg Brightness,
  Combine Texture Only, opacities, Mask. Ours: jittered cellular (voronoi F1)
  spots with per-cell size/brightness/hue variation, ring/star shapes, warp.
