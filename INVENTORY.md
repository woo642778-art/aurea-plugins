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

### Batch 2 — 완료 (2026-12-19, 36개, 파라미터 53~65개, 프리셋 14개씩)
- BASKl Suite (7): AI Relight, AI Color Match Pro, AI Depth of Field,
  Diffusae, Quick Matte, Concept Buddy, Vision (AI 계열은 셰이더 근사)
- Vimager Bundle (8): SpeedX, ScaleUp, StyleX, ContrastUp, ClearPlus,
  ColorX, DeepClear, FacePro
- Other AE Plugins 중 21개: Bendio, Color Llama, Colour Scheme Generator,
  Composite Brush, DehancerPro, Despill Maestro, Diopter, Dust Transition,
  FluidMap, Furikake, Lockdown, Memleak, Neat Video Pro, Newton,
  PathBlurFX, PixDither, Pixel Extender, Superluminal Stardust,
  TheSauceCode, VariFont, xCloner

주의: 앱은 빈 `set: {}` 프리셋을 설치 시 거부한다 (실기 확인). Default
프리셋은 전체 파라미터 기본값을 명시해야 한다.
- AutoKroma: Influx, PlumePack (AfterCodecs/BRAW Studio는 코덱/임포트라
  셰이더로 불가 — 패널/스크립트 범위 확인 필요)
- BorisFX Mocha Pro (트래킹/마스킹 — 패널+스크립트 범위 확인 필요)
- Other AE Plugins 스위트 잔여: DigiEffects Suite, HitFilm Plugins,
  IgnitePro, OLM Plugins, Omino Suite (하위 이펙트 구성 확인 필요)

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

## 품질 리빌드 + Batch 3 완료 (2026-12-19)

사용자 실기 피드백: v1 전체가 원본 대비 품질이 매우 낮고 사용하기 힘듦.
→ 74개 전부 연구 우선(원본 문서/컨트롤/프로모 + Shadertoy 기법, 코드 복사
없음)으로 코어 재작성, 원본 컨트롤 맨 앞·원본 순서, 기본값=프로모 룩,
제네릭 피니싱 맨 뒤. 연구 기록: `docs/research/*.md`.
개념 오류 다수 발견·수정 (예: Amiga Rules=줌 로테이터, Tracery=블롭
트래킹 오버레이, Memleak=바이트 덤프 생성기, Hazy=미스트 필터,
Vision=검출 HUD, ClearPlus=디헤이즈).

Batch 3 스크립트/익스텐션 33개 완료 (`Scripts_Extensions.zip`):
FXConsole, Reach AEssential Kit, NESLayers, Project Sorter, Rollback8 Pro,
EZ Tools, AE Viewer Pro, imgPaster, Pro IO, Anubis, GifGun, Railcut,
3DfyPro, Face 3D, GEOLayers 3, Datamosh 2, Dojo Glitch, Matrix,
CRT Emulator, LoFi, FredPelle VHScam, VHScam, Bleed, MXM,
Ray Dynamic Color, Dynamic Shadow, Matte Tool, ChromeFX, Dresser,
Fractal Noise Browser, BeatEdit, Universal Audio, NovelPro.
패널 16개 + 셰이더 17개. API 한계(핫키/파일쓰기/인코더/오디오 분석 등)는
각 패널·설명에 명시.

총 107개. 검증: validate.py 0 errors/0 warnings, GLSL 206/206 패스,
main.js node --check 전부 통과. 실기 룩 검증 대기 중.

## Claude 전수 재작업 + 누락분 구현 (2026-12-19)
클로드 478개 감사: 빈 프리셋 126개(설치 거부), 파라미터 중앙값 20,
프리셋 중앙값 4, CX/GX/SX 등 임의 접두사 이름, 패널 카테고리 없음.
전부 원본 AE 이름(BCC/S_/Uni./CC/Crates/BAO/Mantra 등)으로 개명,
50~65 파라미터, 프리셋 14개, 원본 컨트롤 맨 앞, 프로모 기본값으로 재작업
(claude-src/). 누락분 신규: Sapphire 32, Continuum 30, Red Giant 30,
DigiEffects/IgnitePro/OLM/Omino 46, 작은 벤더 56, AutoKroma/Mocha/CC Rain·Snow 7.
중복 이름 4쌍 제거. 총 786개, 번들 39개 원본 벤더명으로 재구성
(tools/pack_all_v2.py). 검증: pack 786/786, GLSL 1405/1423
(실패 18은 shader3d 스텁 차이, 3D 스텁으로 검증됨), 빈 프리셋 0, 중복 0.
잔여 누락(Continuum ~220, Sapphire 208 등)은 docs/research/*missing*.md 참조.

## V3 pass (2026-12-19)
전 플러그인 파라미터 확장: 셰이더 중앙값 131개 (82~240, 상한 252라
1000개 불가), 원본 컨트롤 세트 완비 우선 + visible_if 확장 섹션.
AEP 매핑 docs/aep/*.json (matchName 공개 검증된 것만 기록, 나머지는
샘플 AEP 필요). 번들 39개 Drive 교체 완료.

> ⚠️ 2026-12-19 quality rebuild (flare/glow, particles, other families): plugin folders edited directly; generators in tools/batches/ NOT synced. Regenerating will revert rebuilds. Re-run tools/fix_install_failures.py after any regeneration.

## Hard-effects + AI/depth quality passes (2026-12-19 evening)
A(3D/sim 31) + B(keying/tracking/AI 30) + C(optics/film/stylize 38) +
AI/depth(29) 코어 재작성, 폴더 직접 수정(생성기 미동기화 주의 위 경고 동일).
AureaMCP로 수정 폴더 103개 재설치 전부 성공, 기기 플러그인 852개 중
작동 불가 0. 감사: 786개, 중복 이름/ID 0, 빈 프리셋 0.
번들 39개 재패키징, Drive 폴더 전량 교체·크기 일치 검증, GitHub 푸시.
QA 테스트 프로젝트 다수 기기에 잔존(delete는 사용자 승인 필요).
AEP: 플러그인 aeMatchName 필드는 앱이 무시함을 실측 — AEP 가져오기는
공식 내장 이펙트만 매핑됨(앱 측 한계).

## 전체 스위트 완성 패스 (2026-12-19)
Sapphire 나머지 208 (총 298), Continuum 나머지 298 (총 381), Ignite Pro 나머지 95 (총 108),
extra_missing 164 (AE 네이티브 47, DigiEffects Delirium, Silhouette, Universe/Trapcode,
aescripts 패널 등). 총 1551개, 번들 41개 (AE_Native_Effects, aescripts_Tools 신규).
신규 765개 일괄 설치 (docs/install_new_log.jsonl).

## 최종 통합 (2026-12-20)
총 2648개, 번들 58개. Sapphire 298, Continuum 381, Ignite 108, AE Native+Presets,
extra_missing/2/3, templates 12, film_lut_pack 포함. 카테고리 66개 벤더로 재분류.
Drive 58개 번들 크기 일치 검증 완료 (2026-12-20). 설치 오류 수정(fix_install_failures2) 후 재패키징·Drive 8개 교체.
기기 설치/GitHub 푸시는 사용자 조치 대기: iPad Aurea 앱 foreground 유지, GitHub 승인 카드 승인(항상 허용 권장).

## Mobile Motion + Premiere/Resolve + catalog limit (2026-12-20)
Mobile Motion 453, Premiere/Resolve native 518 + third-party 475 (총 4094, 번들 61).
기기 설치: Mobile 453 완료, Premiere/Resolve 798/993 후 이펙트 카탈로그 가득 참.
중복 제거: Resolve Sapphire/Continuum/RE:Vision 등 중복 벤더 셰이더 66 + Premiere 네이티브 AE 중복 107
+ Resolve 네이티브 generic 중복 17 + Premiere obsolete 42 + Premiere transition 중복 33 + 패널/오디오 프로브 2
= 267개를 기기·소스 폴더·Premiere_Pro/DaVinci_Resolve 번들·Drive에서 삭제 (목록 docs/removed_duplicate_plugins.md,
로그 docs/device_removed_catalog.jsonl). Resolve-only/Premiere-only 유니크(Krokodove, Vonk, MotionVFX,
MrAlexTech, DCTL, Knights, FireCut 등)는 유지. 번들 Premiere_Pro 396개, DaVinci_Resolve 330개로 재패킹,
Drive 교체·크기 일치 검증 완료. 소스 총 3827개.
주의: 셰이더 265개를 제거해도 카탈로그가 여전히 가득 참으로 보고됨 — 남은 195개는 아직 미설치.
앱 재시작 후 카탈로그 재계산 확인 또는 추가 중복 제거(약 300개 추정) 결정 필요.
