# Sapphire missing effects (Claude omissions)

## Sources (researched 2026-12-19, no code/presets/assets copied)
- Boris FX Sapphire AE documentation, Picture Index (full effect list):
  https://borisfx.com/documentation/sapphire/ae/picture-index/
- Per-effect docs for control names/order/defaults, e.g.
  https://borisfx.com/documentation/sapphire/ae/autopaint/ (Style=Van Gogh,
  Frequency 50, Stroke Length 2, Stroke Align 0.2, Sharpen 1, Blur Mask 0.05)
  https://borisfx.com/documentation/sapphire/ae/filmburn/ (Flash1-3, Leader,
  Writing, Edges, Scratches, Hairs And Stains, Dust, Grain, Size1 1.5,
  Brightness1 1.1, Outer Color1 orange, Scratches Rough Freq 150, Gaps 0.11,
  Hairs Amount 1.5, Hairs Persistence 4.5)
  UltraGlow (Brightness 1.8, Threshold 0.4, Glow Width 0.371, Glow Falloff
  0.35, Glow Bias 0, After Glow Width 0.808), VHSDamage (Downsample 720,
  Lut Strength 0.45, Streaks Amount 0.8/Opacity 0.9/Frequency 960,
  Sparkles Amount 1.2), UltraGrain (Grain Amp 1, Size 1, per-channel
  amp/blur, Amp Darks 0.37, Midtone Pos 0.27, Seed 0.123), Etching
  (Lines Frequency 50, Lines1/2 Angle 30/-20, Lines Sharpness 4, Wave Amp
  0.1, Warp Amp 0.04, Edges Scale 0.5). Sapphire naming: effects searchable
  as S_<Name> in ten submenus (Adjust, Blur+Sharpen, Builder, Composite,
  Distort, Lighting, Render, Stylize, Time, Transitions).

## Diff
- Full Sapphire AE list (docs picture index): 298 effects.
- Claude sx_all: 58. Missing: 240.
- Implemented here (well-known + feasible as single-layer shader): 32.
- Still skipped: 208 (below).

## Implemented (claude-src/sx_missing/, generator tools/batches/claude_sx_missing.py)
Lighting: S_UltraGlow, S_Glare, S_Streaks, S_BokehLights, S_Halation,
S_DropShadow, S_Flashbulbs, S_Sparkles.
Stylize: S_AutoPaint, S_Etching, S_Crosshatch, S_Posterize, S_FilmBurn,
S_VHSDamage, S_UltraGrain, S_EdgeDetect, S_Grunge, S_PixelSort,
S_ScanLines, S_Solarize.
Adjust: S_MultiTone, S_HueSatBright.
Blur+Sharpen: S_BlurMotion, S_EdgeAwareBlur, S_SoftFocus, S_Beauty.
Distort/Time/Render: S_WarpTransform, S_InfiniteZoom, S_Trails, S_Flicker,
S_NightSky, S_MuzzleFlash.
Each: original S_ name, Sapphire category, 50-58 functional params
(original controls first/order, promo defaults, Finish sections last),
14 presets (Default lists all defaults; no empty sets), 3 passes,
independent/not-affiliated description. Own maths throughout.

## Honest approximations
- S_Beauty: skin-tone heuristic smoothing, no face detection/AI.
- S_Trails: echo approximation from current frame (no true feedback buffer
  accumulation); History Mix is a strength control only.
- S_AutoPaint: cell-stroke approximation, not the original stroke solver.
- S_FilmBurn: procedural flashes/scratches/hairs, not scanned film assets.
- S_VHSDamage: procedural tape artefacts, no original LUTs.
- S_BlurMotion: transform interpolation, not optical-flow motion blur.
- S_EdgeAwareBlur: bilateral-style gather, not the original guided filter.

## Skipped (208) and why
Mostly: (a) transition variants (S_Dissolve*, S_Wipe* rest, S_Swish*,
S_FilmRoll, S_CardFlip, S_HyperPush/Pull, S_WhipLash, S_MochaWhip) — need
two-clip transition host semantics; (b) time/retime tools needing frame
access (S_Retime, S_FreezeFrame, S_GetFrame, S_Reverse*, S_RandomEdits,
S_TimeSlice, S_TimeDisplace, S_TimeWarpRGB, S_FlickerMatch/Remove family,
S_RepairFrames, S_MotionDetect, S_FieldRemove, S_FlutterCut,
S_JitterFrames); (c) Builder/composite/math utilities (S_Effect,
S_Transition, S_Layer, S_MathOps, S_MatteOps*, S_ZComp, S_OCIOTransform,
S_ShowBadColors, S_ChannelSwitcher); (d) Z/depth-comp variants needing a
depth input convention (S_ZGlow, S_ZDefocus, S_ZConvolve, S_ZFog*,
S_RackDfComp); (e) near-duplicates of existing/implemented effects
(Clouds*, Texture* rest, Kaleido* rest, FlysEye*, Glow* rest, Emboss*
rest, Warp* rest, Brush*, DuoTone/TriTone/QuadTone vs MultiTone,
ScanLinesMono, SparklesColor, GrainStatic/GrainRemove, BlurChannels/
BlurChroma/BlurMoCurves, AdvancedDefocus/DefocusPrism/FreeLens vs
RackDefocus, VintageColor*, Zebrafy*); (f) remaining niche stylize/render
(BandPass, ColorFuse, DogVision, JpegDamage, TVDamage, PixelMosh,
PrismLens, PseudoColor, Psyko*, RomanTile, StripSlide, TileScramble,
LaserBeam, Light3D, Luna, Shape, Dust, Feedback*, Hotspots, Invert,
Monochrome, Threshold, Gamma, ClampChroma, NearestColor, Median, Deband,
Diffuse, EdgeBlur, EdgeColorize, EdgeDetectDouble, EdgesInDirection,
EdgeFlash, GrainRemove, HalfToneRings, LensFlareAutoTrack (tracking),
ParallaxStrips*, StretchFrameEdges, TrailsDiffuse, UltraZap, ZapFrom/To,
CartoonPaint, Convolve*, CutToDissolve, Dissolve plain).
Full skipped list:
S_AdvancedDefocus, S_BandPass, S_BlurChannels, S_BlurChroma, S_BlurMoCurves, S_BrushChalk, S_BrushOil, S_CardFlip, S_CartoonPaint, S_ChannelSwitcher, S_ClampChroma, S_CloudsColorSmooth, S_CloudsMultColor, S_CloudsPerspective, S_CloudsPsyko, S_CloudsVortex, S_ColorFuse, S_Convolve, S_ConvolveComp, S_CutToDissolve, S_Deband, S_DefocusPrism, S_Diffuse, S_Dissolve, S_DissolveAutoPaint, S_DissolveBubble, S_DissolveDefocus, S_DissolveDiffuse, S_DissolveDigitalDamage, S_DissolveEdgeRays, S_DissolveFilm, S_DissolveFlashbulbs, S_DissolveGlare, S_DissolveGlint, S_DissolveGlintRainbow, S_DissolveLensFlare, S_DissolveLightLeak, S_DissolveLuma, S_DissolvePixelMosh, S_DissolvePixelSort, S_DissolvePuddle, S_DissolveRays, S_DissolveShake, S_DissolveStatic, S_DissolveTiles, S_DissolveUltraGlow, S_DissolveVortex, S_DissolveWaves, S_DissolveZap, S_DistortBlur, S_DogVision, S_DuoTone, S_Dust, S_EdgeBlur, S_EdgeColorize, S_EdgeDetectDouble, S_EdgeFlash, S_EdgesInDirection, S_Effect, S_EmbossDistort, S_EmbossGlass, S_EmbossShiny, S_Feedback, S_FeedbackBubble, S_FeedbackDistort, S_FieldRemove, S_FilmBurnTransition, S_FilmDamage, S_FilmRoll, S_FlickerMatch, S_FlickerMatchColor, S_FlickerMatchMatte, S_FlickerMchMatteColor, S_FlickerRemove, S_FlickerRemoveColor, S_FlickerRemoveMatte, S_FlickerRmMatteColor, S_FlutterCut, S_FlysEyeCircles, S_FlysEyeHex, S_FlysEyeRect, S_FreeLens, S_Gamma, S_GlowDist, S_GlowEdges, S_GlowOrthicon, S_GlowRainbow, S_GradientMulti, S_GradientRadial, S_GrainRemove, S_GrainStatic, S_HalfToneRings, S_Hotspots, S_HyperPull, S_HyperPush, S_Invert, S_JpegDamage, S_KaleidoDiamonds, S_KaleidoOct, S_KaleidoSquares, S_KaleidoTriangles, S_KaleidoRadial, S_LaserBeam, S_Layer, S_LensFlareAutoTrack, S_Light3D, S_Luna, S_MathOps, S_MatteOps, S_MatteOpsComp, S_Median, S_MochaWhip, S_Monochrome, S_MotionDetect, S_FreezeFrame, S_GetFrame, S_JitterFrames, S_RandomEdits, S_ReverseClip, S_ReverseEdits, S_NearestColor, S_OCIOTransform, S_ParallaxStrips, S_ParallaxStripsTransition, S_PixelMosh, S_PrismLens, S_PseudoColor, S_PsykoBlobs, S_PsykoStripes, S_QuadTone, S_RackDfComp, S_RepairFrames, S_Retime, S_RomanTile, S_ScanLinesMono, S_Shape, S_ShowBadColors, S_SparklesColor, S_StretchFrameEdges, S_StripSlide, S_StripSlideTransition, S_Swish3D, S_SwishPan, S_TVChannelChange, S_TVDamage, S_TextureCells, S_TextureChromaSpiral, S_TextureFlux, S_TextureFolded, S_TextureLoops, S_TextureMicro, S_TextureMoire, S_TextureNeurons, S_TextureNoiseEmboss, S_TextureNoisePaint, S_TextureRidges, S_TextureTiles, S_TextureWeave, S_Threshold, S_TileScramble, S_TimeAverage, S_TimeDisplace, S_TimeSlice, S_TimeWarpRGB, S_TrailsDiffuse, S_Transition, S_TriTone, S_UltraZap, S_VintageColor2Strip, S_VintageColor3Strip, S_WarpBubble2, S_WarpChroma, S_WarpCornerPin, S_WarpDrops, S_WarpMagnify, S_WarpPerspective, S_WarpPuff, S_WarpRepeat, S_WarpWaves2, S_WhipLash, S_WipeBubble, S_WipeCells, S_WipeClock, S_WipeClouds, S_WipeDiffuse, S_WipeDots, S_WipeDoubleWedge, S_WipeFlux, S_WipeFourWedges, S_WipeMoire, S_WipePlasma, S_WipePointalize, S_WipeRectangle, S_WipeRings, S_WipeStar, S_WipeTiles, S_WipeWeave, S_WipeWedge, S_ZComp, S_ZConvolve, S_ZDefocus, S_ZFogExponential, S_ZFogLinear, S_ZGlow, S_ZapFrom, S_ZapTo, S_Zebrafy, S_ZebrafyColor

## Validation
- pack_plugin.py --check: 32/32 ok.
- GLSL (glslang stub, /tmp/glslwasm/check.mjs): 96/96 passes.
- Params 50-58, presets 14, no empty preset sets, no unused params.
- No device render test available; defaults tuned to documented promo look.
