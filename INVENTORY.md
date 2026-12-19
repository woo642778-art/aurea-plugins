# Inventory

## 이미 만들어진 것 (Claude, Google Drive 폴더에서 확보·목록화 완료)

번들 zip 23개, 플러그인 총 478개 (shader 406, panel 43, shader3d 29).
전체 목록은 `docs/claude-catalog.json`. Batch 1 38개와 이름/id 겹침 없음.
참고: Claude 셰이더 플러그인의 파라미터 중앙값은 19개 — 사용자 요청으로
이후 작업은 40~65개 파라미터, 프리셋 12개 이상을 기준으로 한다.

Cycore Effects / BorisFX Continuum AE / BorisFX Sapphire AE /
BorisFX Silhouette / RedGiant (Magic Bullet, Trapcode, VFX, Universe) /
RE:VisionFX Bundle / Plugin Everything (11) / Video Copilot (8) /
BAO Bundle (10) / Mettle Bundle (4) / Crossphere Bundle (7) /
ProductionCrate LaForge Suite (25+) / ElementSupply Co (Glitchify, Polytrace) /
Zaebects (4) / Pixel Sorter Studio Bundle (8) / Rowbyte Bundle (10) /
Satori Bundle (9) / 스크립트·익스텐션: Workflow & Utilities, Media &
Production, Animation & Rigging, Shake/Camera, Text, Shapes & Patterns 일부.

## Batch 1 완료 (2026-12-19, 이 저장소, 38개)

- Irrealix (10): DustTransition, FreeGradient, Gaussian Splatting, LoopFlow,
  MosaicArt, Nebulosity, Potok, RekaGrid, Stretch, Volna
- AndrewYang (5): YY_Ramp, YY_HexTex, YY_MagicKey, YY_ShockRing, YY_Voronoi
- BGRA Entertainment (2): L3tt3rM4pp3r2, Retro Dither
- Dragoy (2): Bevelizer, Tracery
- Blace Plugins (3): Depth Scanner, I Ate Mushrooms, Mask Prompter
  (Mask Prompter는 AI가 아닌 셰이더 근사 — 설명에 명시)
- FilmConvert (4): Nitrate, Cinematch, Hazy, Halation
- Frischluft (12): FL Glow, Flair, Lenscare, Depth of Field, Amiga Rules,
  Box Blur, Glas Sphere, Mosaic Plane, Highlight, Radical Blur,
  Volumetrics, Out of Focus

품질 업그레이드 후: 파라미터 52~65개, 프리셋 14개씩.
검증: pack --check 38/38, GLSL 컴파일 (glslang 스텁) 95/95 패스.
앱 실기 설치 테스트는 아직 안 함.

## 남은 것

### Batch 2 — 셰이더 이펙트
- BASKl Suite (7): AI Relight, AI Color Match Pro, AI Depth of Field,
  Diffusae, Quick Matte, Concept Buddy, Vision (AI 계열은 셰이더 근사)
- Vimager Bundle (8): SpeedX, ScaleUp, StyleX, ContrastUp, ClearPlus,
  ColorX, DeepClear, FacePro
- AutoKroma: Influx, PlumePack (AfterCodecs/BRAW Studio는 코덱/임포트라
  셰이더로 불가 — 패널/스크립트 범위 확인 필요)
- BorisFX Mocha Pro (트래킹/마스킹 — 패널+스크립트 범위 확인 필요)
- Other AE Plugins (27): Bendio, Color Llama, Colour Scheme Generator,
  Composite Brush, DehancerPro, Despill Maestro, DigiEffects Suite,
  Diopter, Dust Transition, FluidMap, Furikake, HitFilm Plugins,
  IgnitePro, Lockdown, Memleak, Neat Video Pro, Newton, OLM Plugins,
  Omino Suite, PathBlurFX, PixDither, Pixel Extender, Superluminal
  Stardust, TheSauceCode, VariFont, xCloner (+ CycoreFX는 완료 목록에 있음)

### Batch 3 — 스크립트/익스텐션 잔여
- Toolbars: FXConsole, Reach AEssential Kit
- Project & Layer: NESLayers, Project Sorter, Rollback8 Pro
- Workflow: EZ Tools
- Assets & Rendering: AE Viewer Pro, imgPaster, Pro IO, Anubis, GifGun
- Animation: Railcut
- 3D & Maps: 3DfyPro, Face 3D, GEOLayers 3
- Glitch & Distortion: Datamosh 2, Dojo Glitch, Matrix
- Retro & Mixed Media: CRT Emulator, LoFi, FredPelle VHScam, VHScam,
  Bleed, MXM
- Color & Compositing: Ray Dynamic Color, Dynamic Shadow, Matte Tool,
  ChromeFX, Dresser, Fractal Noise Browser
- Audio & Beats: BeatEdit Bundle, Universal Audio
- Creative: NovelPro
