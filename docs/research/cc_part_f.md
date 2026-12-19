# CC part F research (Cylinder, Environment, Force Motion Blur, Sphere, Spotlight, Tiler, Time Blend, Time Blend FX, Vector Blur, Vignette, Wide Time)

Method: existing manifests in `claude-src/cycore_cc_all/<slug>/plugin.json` (the
previous Claude build, which already encodes the original AE control names,
order, ranges and defaults) cross-checked against web tutorials/docs below.
Original controls are kept first, in original order, with original labels;
extensions follow; the common finishing section is appended last by the
framework. No original or Shadertoy code was copied; techniques (analytic
ray/sphere and ray/cylinder intersection, Blinn-Phong, equirectangular /
angular-probe / cube-cross environment mapping, Lucas-Kanade-style flow,
line-integral convolution, cos^4 vignetting) are standard and re-derived.

Sources consulted (2026-12-19):
- CC Sphere/Cylinder controls and shading model (Rotation, Radius, Light
  Intensity/Color/Height/Direction, Ambient/Diffuse/Specular/Roughness/Metal,
  Reflective): https://docs.lumitlab.com/effects/distortion/sphere/ and
  tutorial summaries of the AE panels.
- CC Spotlight (From, To, Height, Cone Angle, Edge Softness, Color,
  Intensity, Render modes incl. Gel): AE tutorial summaries.
- CC Force Motion Blur / CC Wide Time (Motion Blur Samples, Shutter Angle,
  Shutter Phase; Forward/Backward Steps, Native Motion Blur):
  https://trydemotion.com/blog/after-effects-motion-blur-tutorial and
  tutorial summaries (samples 8 preview / 16-32 final, 180-degree shutter).
- CC Vector Blur (Type Natural/Constant Length/Perpendicular/Direction
  Center/Direction Fading, Amount, Angle Offset, Ridge Smoothness /
  Revolutions, Vector Map, Property, Map Softness):
  https://visualmotionlab.com/blog/after-effects-blur-sharpen/
- CC Vignette (Amount, Angle of View, Center, Pin Highlights): AE tutorial
  summaries showing the panel values.
- CC Environment (Environment layer, Mapping Spherical/Probe/Vertical Cross,
  Horizontal Pan, Filter Environment), CC Tiler (Scale, Center, Blend w.
  Original), CC Time Blend / FX (Clear, [Instance], Transfer, Accumulation,
  Clear To): existing manifests, consistent with the AE panels.

Concept notes / fixes vs the previous build:
- Cylinder/Sphere were `kind: shader3d` (or huge multi-pass); now plain
  `shader` with own camera FOV/distance/orbit extension params, analytic
  ray-shape intersection, surface normals, Blinn-Phong specular (exponent
  from Roughness, tint from Metal), inside/outside/full render, 4-ray AA.
- Environment: own camera (FOV/yaw/pitch/roll) replaces the comp camera;
  spherical, angular-probe and vertical-cross mappings implemented from the
  view ray; falls back to the layer itself when no Environment layer is
  connected so the default is visible.
- Force Motion Blur: honest approximation. AUREA gives one history frame,
  so velocity is estimated from current-vs-history (gradient/Lucas-Kanade
  style, smoothed in a half-res pass) and the shutter interval
  (angle/phase) is accumulated analytically along that velocity. It cannot
  re-render upstream effects at sub-frame times like AE. A Manual Velocity
  extension makes the shutter visible on stills; default is 0 so a static
  layer stays identity-correct (promo stills would need motion).
- Time Blend / FX: single history buffer feedback with exponential
  Accumulation and the original Transfer list; FX adds Instance plus a
  property-driven accumulation extension. Not a multi-frame store.
- Wide Time: backward echoes come from the history buffer, forward echoes
  are synthesized by shifting the current frame along the estimated flow;
  discrete ghost steps with decay, as in the original look.
- Vector Blur: property-map gradient field (half-res pass) + RK2 streamline
  line-integral convolution; Type transforms the field (natural / constant /
  perpendicular / direction-center / direction-fading), Revolutions twists
  the direction types.
- Spotlight: physical cone (angle to axis, edge softness), inverse-square
  falloff normalised at the To point, incidence cosine, gel projection for
  the Gel render modes.
- Tiler: Scale drives tile size (50 = 2x2), Center anchors the grid, Blend
  w. Original mixes back; extensions add mirror/gap/unfold/per-tile
  variation.
- Vignette: cos^4 law from Angle of View, negative Amount brightens,
  Pin Highlights protects bright areas; feather/shape/colour are extensions.

Defaults: original defaults kept where they show the effect (Sphere Radius
200, Cylinder Radius 30, Spotlight cone, Tiler Scale 50, Vignette Amount 50,
Time Blend Accumulation 90). Time effects are identity on a static first
frame by nature; presets use manual velocity / drift / accumulation so the
looks are visible.
