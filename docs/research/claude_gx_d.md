# Claude GX group D research (2026-12-19)
Sources (Maxon help unless noted): Universe Tools Locator
https://help.maxon.net/rg/en-us/Content/html/universe-tools-locator.html ;
Glitch https://help.maxon.net/rg/en-us/Content/html/Stylize_glitch.html ;
Holomatrix II https://help.maxon.net/rg/en-us/Content/html/Stylize_holomatrix-ii.html ;
Long Shadow https://help.maxon.net/rg/en-us/Content/html/long-shadow.html ;
Retrograde https://help.maxon.net/rg/en-us/Content/html/Stylize_retrograde.html ;
Analog https://help.maxon.net/rg/en-us/Content/html/Stylize_analog.html ;
Universe 2025.1 pixel-dither tools
https://support.maxon.net/hc/en-us/articles/17217909363484-Universe-2025-1-0-November-6-2024 ;
ToonIt legacy styles (Adorama/B&H listings, Universe 1.3 notes).
No original/Shadertoy code, presets or textures copied; own maths.

## Name verification / concept errors in Claude bundle
- All: GX prefix unsearchable, 9-29 params, 4-7 presets, some empty sets,
  15-22 pass glow pyramids (slow), textures shipped (retro-pixel/retrograde).
- crt: no current "Uni.CRT"; current CRT tool is Uni.Analog (scan line
  direction/scale/spacing/feather/amount, interference, curvature, aspect).
  Kept assigned Uni.CRT slug/name, Analog-style controls + phosphor mask.
- datamosh / hex-tile / pixel-sort: no current Universe tool of that name in
  the Tools Locator; kept assigned Uni. names as legacy/search names.
  Datamosh core was sound (history) but buried; rebuilt block-advection.
- edge-glow: real, Blurs and Glows category (not Stylize); controls glow/
  brightness/saturation/tint for titles/logos. Claude put GX Stylize.
- glitch: real Stylize; documented order Compression, Compression Last,
  Glitch Frequency/Speed(+Random), Small/Wide Glitches (+height, blend,
  saturation, difference, displacement X/Y), Random Seed, Unmult.
- halftone: current tool is Halftone Dither (2025.1, dot size/spacing);
  kept Uni.Halftone, CMYK screen model retained (concept was correct).
- holomatrix: correct name Uni.Holomatrix II. Documented: More Damage,
  More Often, Punch It, Effect Scale, UnMult, Alpha Edge Fix, Frame Rate
  (10fps default)+randomness/duration, glow, Scan Lines, Color Separation.
- long-shadow: real; Angle, Length, Color, Shadow Opacity, Expansion,
  Source Crop, Mask, Composite Over Source. Claude had only 9 params.
- retro-pixel: no such tool; current pixel-art tool family is Pixel Dither
  (Halftone/Ordered/Error-Diffuse/Threshold/Custom Dither + Palettes).
  Renamed Uni.Pixel Dither; ordered dither only (no error diffusion).
- retrograde: real; Film Stock 8/16mm scanned textures, 18 FPS default,
  Frame Size 4:3 default/Square/16:9, Image Offset, Edge Style, Vignette,
  Film Fading, Color Process, Saturation, Exposure, Blur, Grime
  (Dust Count/Scale, Hair, Splotch). Ours procedural, no scanned textures.
- toonit: legacy Uni.Toonit (ToonIt Cartoon/Paint/Outlines/Retouch;
  styles Flat Cartoon, Graphic Novel, Comic Noir, Half-Tone, Stipple,
  Poster Paint, Marker, Gouache; Supersmart Blur). Not in current locator.
