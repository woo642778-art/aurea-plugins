# Sapphire rebuild part 3 — research notes

Sources: official Boris FX Sapphire documentation pages (AE/OFX/AVX variants,
borisfx.com/documentation/sapphire/...) for S_Blur, S_BlurDirectional,
S_RackDefocus, S_Sharpen, S_ZBlur, S_BleachBypass, S_Tint, S_Emboss,
S_Mosaic, S_Vignette; existing Claude plugin.json files as partial hints
(verified against docs, corrected where they disagreed, e.g. Mosaic Pixel
Frequency 20 in current docs vs 40 in the hint, Emboss Light Dir default
vector, Vignette Center). No original code, presets or assets used; all
maths below is our own. Mocha mask controls in the originals are mapped to a
layerImage mask/matte input (Mask Use / Blur Mask / Invert / Opacity);
Mocha tracking itself is not available in AUREA.

## S_Blur (Blur+Sharpen)
Gaussian/triangle/box convolution, fast even at large widths. Order: Mode
(Blur Color / mono), Blur Amount (0.4), Blur Rel X/Y [1 1] (0 on an axis =
blur only on the other), Brightness 1, Scale Opacity 1, Offset Darks,
Mix With Source 0, Filter (Gauss default; Box/Triangle), Subpixel on,
Matte input + Invert Matte / Matte Use, Soft Borders, Opacity popup.
Promo: clean soft defocus. Ours: half-res prep (highlight boost/gamma) +
anisotropic disc gather with Box/Triangle/Gauss radial weighting, per-channel
relative widths (BlurChannels-style extra), ellipse rotation, jitter.
Blur Amount 0.4 mapped to ~14 px radius so the default is visibly blurred.

## S_BlurDirectional (Blur+Sharpen)
Directional gaussian/triangle/box blur, per-channel amounts. Order: Blur
Amount 0.4, Angle 45 (0 = horizontal), Shift 0, Bias 0.5, Blur Red/Green/
Blue 1, Shift Red/Green/Blue 0, Brightness 1, Offset Darks, Mix With
Source, Edge Mode Reflect, Filter (Box default here), Matte controls.
Ours: line gather along the angle with bias/shift window, per-channel
length+shift sampling, optional perpendicular spread and streak threshold.

## S_RackDefocus (Blur+Sharpen)
Circle-of-confusion convolution: bright spots defocus into clean iris shapes
instead of smoothing away. Order: Mode (Defocus Color/mono), Defocus Width
0.088, Rel Height 1, Shape (Circle; iris points/pointiness/rotate), Roundness
0, Rotate 0, Bokeh 0, Lens Noise 0, Noise Freq 40, Noise Rel X, Noise Seed
0.123, Gauss Blur 0, Use Gamma 1 (>1 keeps highlight brightness), Boost
Highlights 0, Hilight Threshold 0.9, Chroma Distort 0, Color Fringe,
Brightness 1, Mix With Source, Edge Mode Reflect, Mask controls.
Ours: highlight-boost/gamma prep pass + shaped-disc gather (polygon iris via
angular radius modulation, rim-weighted bokeh, per-channel radius fringe),
optional in-focus disc (extra, default off = uniform like the original).

## S_Sharpen (Blur+Sharpen)
Amplifies high frequencies. Sharpen Amp 1, Edge Threshold 0.15 (edges
stronger than this are protected; 0.05-0.3 typical for SDR), Small Detail
Size, Scale Tiny/Small/Medium/Large Details, Sharpen Width 0.112 (fast
single-width mode), Sharpen Luma/Chroma/Red/Green/Blue 1, Quality
(Best/Fast), Matte controls. Ours: multi-band detail decomposition
(tiny/small from a full-res gather, medium/large from a half-res blur pass),
edge-strength protection, luma/chroma split, halo limiting.

## S_ZBlur (Blur+Sharpen)
Depth-of-field blur from a ZBuffer input, split into depth layers; linear
fog can be mixed in. Order: Focal Depth 0 (0 near, 1 far), Depth Of Field
0.1, Blur Width 0.168, Blur Rel [1 1], Z Buffer Type (White Is Near default),
Show (Result / In Focus Zone / depth views), Layers 5, Layer Mode Interp,
Width Rel Near/Far 1, Fog Near/Far 0, Fog Color mid grey, Zbuffer Use Luma,
Soft Borders, Opacity. Ours: per-tap circle-of-confusion gather (each tap
weighted by its own CoC, which prevents sharp background leaking into
blurred foreground and lets blurred foreground bleed correctly). Without a
connected depth layer, pseudo-depth from gradient+luma keeps the default
working; Focal Depth default moved to 0.4 so the promo focus plane sits
mid-frame with the pseudo-depth. Show modes implemented as view modes.

## S_BleachBypass (Adjust; docs also list under Stylize)
Silver-retention film process: increased contrast, reduced saturation.
Order: Amount 1, Soft Focus 0, Sharpen 0, Saturation 1, Scale Lights 1,
Offset Darks 0, Grain section (Grain Amp 0, Amp Red 0.9 / Green 1 / Blue
1.6, Grain Darks/Brights, Grain Blur + per-channel rel, Mono, Seed),
Scale Colors white, Mask controls. Ours: desaturated base overlaid with its
own luma (silver layer), S-curve contrast, saturation interplay, soft-focus
/ local-contrast blur pass, per-channel animated grain. Grain Amp default
raised slightly (0.12) so the film grain reads in the promo default.

## S_Tint (Adjust)
Tints dark/light regions toward given colours: Tint Lights white (scales
the result), Tint Darks black (added to dark regions), Source Saturation 1
(0 = only tint colours), Scale Lights 1, Offset Darks 0, Mask controls.
Original defaults are a no-op, so promo default uses warm lights / cool
darks with Source Saturation 0.35 (split-tone look). Ours adds mid-tone
tint, balance, preserve-luma and channel gains around the same core formula.

## S_Emboss (Stylize)
Relief shading from the Bumps input luminance (source itself when not
connected). Order: Light Dir vector, Brightness 1, Light Color white, Bumps
Scale 1, Bumps Threshold 0, Bumps Smooth 0 (blur bumps first; increase for
bolder/softer relief), Subpixel Smooth on, Blur Matte, Invert Matte, Matte
Use, Opacity. Ours: Sobel height gradient -> surface normal -> diffuse +
specular lighting, colourise/source-mix controls. Light Dir is a point
param here (0.5,0.5 = overhead); Bumps Smooth default 1.5 px for a clean
promo relief instead of single-pixel noise.

## S_Mosaic (Stylize)
Pixelated blocks; grey mask values fade blocks while keeping them whole.
Order: Pixel Frequency 20 (higher = smaller blocks), Pixel Rel Height 1,
Pixel Shift, Smooth Colors 0 (pre-blur so block colours are consistent /
less flickery), Wrap Reflect, Mix With Source 0, Mask controls. Promo
default uses Pixel Frequency 36 for clearly visible blocks on small frames
and Smooth Colors 0.35. Ours adds block shape (round/diamond/hex), gap,
outline, per-block jitter/variation and grid rotation.

## S_Vignette (Stylize)
Darkens borders. Order: Center, Squareness 0 (1 = rectangle), Radius 0.9,
Rel Height 0.75, Rel Width 1, Rotate 0, Edge Softness 1, Smooth Curve 0.4
(S-curve falloff reduces banding), Color black, Opacity 1, Blur Amount 0,
Blur Inside, Source Brightness 1 (0 shows vignette only), Combine
(Composite / vignette-only etc). Ours: superellipse SDF shape with the same
controls, blur pass for Blur Amount, second gradient colour, centre glow,
dither against banding. (Finishing section also has a vignette; it stays
neutral by default.)
