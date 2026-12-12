# SX 이펙트 플러그인 for AUREA (58종, Sapphire 대응, v2)

Boris FX Sapphire의 대표 이펙트 58종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI는 사용하지 않았고, 이름에도 상표를 쓰지 않았습니다(`SX` 접두어). 대응 원본은 아래 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

v2는 v1을 처음부터 다시 만든 버전입니다. 1920x1080 테스트 이미지에서 1:1 크롭으로 검토하며 조정했습니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/sx-all.zip`(58개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `SX <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3`, `kind: shader`, linear 프리멀티플라이드 HDR 작업 공간. 버전 2.0.0.
- ID: `community.sxfx.<slug>` (v1과 같음). 파라미터 구성은 v2에서 바뀌었으므로 v1으로 만든 프로젝트의 값은 일부 초기화될 수 있습니다.
- 길이 파라미터는 모두 레이어 px 단위입니다. 축소 프리뷰와 최종 내보내기 결과가 같습니다.
- 트랜지션 10종: `Transition Completion`(0~100)을 키프레임으로 움직이고, `Destination Layer`에 다음 클립을 연결합니다. 연결하지 않으면 B가 투명이 되어 트랜지션 아웃으로 동작합니다.
- Z Blur의 `Depth Layer`, Distort/Distort RGB의 `Distort Source`는 layerImage 입력입니다. 연결하지 않으면 Z Blur는 세로 그라데이션 깊이, Distort는 애니메이션 노이즈(또는 원본 휘도)를 씁니다.
- 전체 크기: 개별 파일 합계 25 MB. 필름, 그레인, 스케치, 렌즈 오염을 쓰는 이펙트는 패키지 텍스처를 포함해 파일이 큽니다.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Lighting | SX Glow | S_Glow | `glow.aureaplugin` | 18 | 13 | 0 | 90 KB |
| Lighting | SX Glow Aura | S_GlowAura | `glow-aura.aureaplugin` | 18 | 13 | 0 | 90 KB |
| Lighting | SX Glow Darks | S_GlowDarks | `glow-darks.aureaplugin` | 18 | 9 | 0 | 90 KB |
| Lighting | SX Glow Rings | S_GlowRings | `glow-rings.aureaplugin` | 18 | 15 | 0 | 90 KB |
| Lighting | SX Glow Noise | S_GlowNoise | `glow-noise.aureaplugin` | 18 | 12 | 0 | 90 KB |
| Lighting | SX Glint | S_Glint | `glint.aureaplugin` | 32 | 19 | 0 | 165 KB |
| Lighting | SX Glint Rainbow | S_GlintRainbow | `glint-rainbow.aureaplugin` | 32 | 22 | 0 | 167 KB |
| Lighting | SX Rays | S_Rays | `rays.aureaplugin` | 5 | 12 | 0 | 27 KB |
| Lighting | SX Edge Rays | S_EdgeRays | `edge-rays.aureaplugin` | 5 | 15 | 0 | 27 KB |
| Lighting | SX Lens Flare | S_LensFlare | `lens-flare.aureaplugin` | 1 | 17 | 1 | 751 KB |
| Lighting | SX Zap | S_Zap | `zap.aureaplugin` | 1 | 12 | 0 | 7 KB |
| Lighting | SX Aurora | S_Aurora | `aurora.aureaplugin` | 1 | 14 | 1 | 71 KB |
| Lighting | SX Light Leak | S_LightLeak | `light-leak.aureaplugin` | 1 | 11 | 1 | 71 KB |
| Lighting | SX Spotlight | S_Spotlight | `spotlight.aureaplugin` | 1 | 12 | 1 | 71 KB |
| Stylize | SX Film Effect | S_FilmEffect | `film-effect.aureaplugin` | 9 | 19 | 3 | 4.6 MB |
| Stylize | SX Grain | S_Grain | `grain.aureaplugin` | 1 | 11 | 1 | 3.4 MB |
| Stylize | SX Digital Damage | S_DigitalDamage | `digital-damage.aureaplugin` | 3 | 9 | 0 | 22 KB |
| Stylize | SX Halftone | S_Halftone | `halftone.aureaplugin` | 3 | 10 | 0 | 17 KB |
| Stylize | SX Halftone Color | S_HalftoneColor | `halftone-color.aureaplugin` | 3 | 14 | 0 | 18 KB |
| Stylize | SX Kaleido | S_Kaleido | `kaleido.aureaplugin` | 1 | 8 | 0 | 7 KB |
| Stylize | SX Mosaic | S_Mosaic | `mosaic.aureaplugin` | 15 | 7 | 0 | 76 KB |
| Stylize | SX Emboss | S_Emboss | `emboss.aureaplugin` | 4 | 7 | 0 | 22 KB |
| Stylize | SX Sketch | S_Sketch | `sketch.aureaplugin` | 7 | 10 | 2 | 13.1 MB |
| Adjust | SX Vignette | S_Vignette | `vignette.aureaplugin` | 13 | 11 | 1 | 131 KB |
| Adjust | SX Tint | S_Tint | `tint.aureaplugin` | 1 | 8 | 1 | 72 KB |
| Stylize | SX Cartoon | S_Cartoon | `cartoon.aureaplugin` | 7 | 9 | 0 | 37 KB |
| Adjust | SX Bleach Bypass | S_BleachBypass | `bleach-bypass.aureaplugin` | 1 | 5 | 1 | 71 KB |
| Stylize | SX Chromatic Aberration | S_ChromaticAberration | `chromatic-aberration.aureaplugin` | 1 | 6 | 0 | 7 KB |
| Blur+Sharpen | SX Blur | S_Blur | `blur.aureaplugin` | 17 | 5 | 0 | 88 KB |
| Blur+Sharpen | SX Blur Directional | S_BlurDirectional | `blur-directional.aureaplugin` | 4 | 6 | 0 | 21 KB |
| Blur+Sharpen | SX Rack Defocus | S_RackDefocus | `rack-defocus.aureaplugin` | 29 | 10 | 0 | 145 KB |
| Blur+Sharpen | SX Z Blur | S_ZBlur | `z-blur.aureaplugin` | 8 | 9 | 0 | 41 KB |
| Blur+Sharpen | SX Sharpen | S_Sharpen | `sharpen.aureaplugin` | 14 | 5 | 0 | 72 KB |
| Distort | SX Shake | S_Shake | `shake.aureaplugin` | 1 | 12 | 0 | 6 KB |
| Distort | SX Distort | S_Distort | `distort.aureaplugin` | 4 | 8 | 0 | 21 KB |
| Distort | SX Distort RGB | S_DistortRGB | `distort-rgb.aureaplugin` | 4 | 11 | 0 | 21 KB |
| Distort | SX Warp Bubble | S_WarpBubble | `warp-bubble.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distort | SX Warp Fish Eye | S_WarpFishEye | `warp-fish-eye.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distort | SX Warp Polar | S_WarpPolar | `warp-polar.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distort | SX Warp Puddle | S_WarpPuddle | `warp-puddle.aureaplugin` | 1 | 8 | 0 | 6 KB |
| Distort | SX Warp Twist | S_WarpTwist | `warp-twist.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distort | SX Warp Waves | S_WarpWaves | `warp-waves.aureaplugin` | 1 | 12 | 0 | 6 KB |
| Render | SX Clouds | S_Clouds | `clouds.aureaplugin` | 1 | 16 | 1 | 71 KB |
| Render | SX Gradient | S_Gradient | `gradient.aureaplugin` | 1 | 13 | 1 | 71 KB |
| Render | SX Grid | S_Grid | `grid.aureaplugin` | 1 | 16 | 1 | 72 KB |
| Render | SX Caustics | S_Caustics | `caustics.aureaplugin` | 1 | 11 | 1 | 71 KB |
| Render | SX Texture Plasma | S_TexturePlasma | `texture-plasma.aureaplugin` | 1 | 11 | 1 | 71 KB |
| Render | SX Texture Spots | S_TextureSpots | `texture-spots.aureaplugin` | 1 | 13 | 1 | 71 KB |
| Transitions | SX Dissolve Glow | S_DissolveGlow | `dissolve-glow.aureaplugin` | 18 | 8 | 0 | 90 KB |
| Transitions | SX Dissolve Blur | S_DissolveBlur | `dissolve-blur.aureaplugin` | 28 | 6 | 0 | 144 KB |
| Transitions | SX Dissolve Distort | S_DissolveDistort | `dissolve-distort.aureaplugin` | 1 | 6 | 0 | 6 KB |
| Transitions | SX Dissolve Speckle | S_DissolveSpeckle | `dissolve-speckle.aureaplugin` | 1 | 7 | 0 | 6 KB |
| Transitions | SX Wipe Blobs | S_WipeBlobs | `wipe-blobs.aureaplugin` | 1 | 9 | 0 | 6 KB |
| Transitions | SX Wipe Bands | S_WipeBands | `wipe-bands.aureaplugin` | 1 | 10 | 0 | 7 KB |
| Transitions | SX Wipe Checker | S_WipeChecker | `wipe-checker.aureaplugin` | 1 | 7 | 0 | 6 KB |
| Transitions | SX Wipe Pixelate | S_WipePixelate | `wipe-pixelate.aureaplugin` | 16 | 5 | 0 | 80 KB |
| Transitions | SX Wipe Stripes | S_WipeStripes | `wipe-stripes.aureaplugin` | 1 | 8 | 0 | 6 KB |
| Transitions | SX Wipe Circle | S_WipeCircle | `wipe-circle.aureaplugin` | 1 | 8 | 0 | 6 KB |

## 품질 설계 (v2)

공통 엔진은 `tools/ccfx/qlib.py`이고, 필름/아트 계열은 CX 스위트의 엔진(`tools/ccfx/cx_film.py`)을 공유합니다.

- Lighting: Glow 계열은 1.5~512 px 9단계 블룸 피라미드에 채널별 폭과 X/Y 비율을 적용합니다. Glint는 광선마다 2패스 정확 지수 체인(225 위치, 3중 지터)을 쓰고, 큰 하이라이트는 코어 블러로 압축해 굵은 십자가 생기지 않습니다. Glint Rainbow는 복소 체인으로 스펙트럼 순서(빨강에서 파랑)의 무지개 광선과 흰 코어를 만듭니다. Rays는 3패스 방사 체인(유효 4096샘플)과 Reinhard 압축 추출, Aurora는 리본 접힘, 줄무늬, 커튼 길이 변화, 블루 노이즈 디더를 씁니다.
- Stylize/Adjust: Digital Damage는 실제 8x8 DCT 코덱입니다(YCbCr, 표준 JPEG 양자화 표, 군집형 손상 블록, 행 찢김, AC 제거, 행 반복, 채널 교환). Tint는 OKLab에서 세 색을 정확히 지나는 2차 곡선으로 보간합니다. Chromatic Aberration은 RGB 3샘플 또는 6~32 파장 지터 적분입니다. Film Effect, Grain, Sketch, Cartoon, Vignette, Bleach Bypass, Halftone은 CX 엔진(플레이트 텍스처, LIC 연필, 양방향 필터 + XDoG, 프린트 커브, 셀 중심 하프톤)에 Sapphire식 퍼센트 파라미터와 추가 제어(디포커스, 잉크별 스크린 각도, 점 부드러움)를 붙였습니다.
- Blur+Sharpen: Blur는 정확한 시그마 가우시안 스택, 한 축만 쓸 때는 2048 위치 3패스 라인 커널입니다. Rack Defocus는 선 컨볼루션으로 만든 정확한 균일 12각형/육각형 보케, 또는 192샘플 면적 가중 조리개(날 수, 곡률, 링 강조)입니다. Z Blur는 픽셀별 착란원, 타일 최대값 팽창, 128샘플 scatter-as-gather 렌즈 블러이고 전경/배경 층을 분리해 흐린 전경은 선명한 영역 위로 번지고 배경은 번지지 않습니다. Sharpen은 헤일로 제한(국소 범위 클램프)이 있습니다.
- Distort: 모든 워프는 확대 구간 Catmull-Rom, 축소 구간 비등방 다중 탭으로 재샘플링합니다. Warp Bubble은 메타볼 돔의 해석적 기울기, Warp Puddle은 감쇠 링 파동 패킷의 간섭, Warp Fish Eye는 등거리 어안/핀쿠션 투영, Shake는 16개 서브프레임 변환을 적분하는 모션 블러입니다.
- Render: Clouds는 도메인 워프 프랙탈과 자기 그림자, Gradient는 OKLab 보간, Grid는 정확한 박스 필터 펄스열(원근 기울기에서도 앨리어싱 없음), Caustics는 굴절 야코비안 행렬식의 역수로 빛 밀도를 계산하는 물리 기반 커스틱(채널별 분산)입니다. 모두 블루 노이즈 디더를 넣었습니다.
- Transitions: 와이프 경계는 레이어 px 부호 거리와 최소 1 px 페더, 밴드 경계는 이웃 밴드와 안티에일리어싱합니다. Dissolve Glow는 블룸 스택, Dissolve Blur는 A/B 양쪽 가우시안 스택, Wipe Pixelate는 블록 면적 평균(균일 크로스페이드와 평균이 교환 가능하므로 피라미드 하나로 처리)입니다.

## Sapphire와 다른 점

사실:
- Sapphire 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 독자 구현입니다.
- 원본의 프리셋 브라우저, Effect/Transition Builder, Mocha 트래킹/마스크, Flicker Fixer 같은 분석형 기능은 AUREA 플러그인 구조에서 구현할 수 없어 제외했습니다.
- Lens Flare는 절차적 요소(코어, 스파이크, 스트릭, 분산 헤일로, 고스트, 무지개 고리, 렌즈 오염 텍스처)로 만들었고, 원본의 플레어 디자이너 프리셋 라이브러리는 포함하지 않았습니다.
- Rack Defocus의 이미지 기반 보케 모양과 깊이 맵 입력은 넣지 않았습니다. 깊이 기반 흐림은 Z Blur가 담당합니다.
- layerImage 입력(Destination, Depth Layer, Distort Source)은 컴포지션 크기로 들어온다고 가정합니다(레이어가 컴포지션과 정렬된 경우 정확).

추정(검증하지 못함):
- 기본값은 원본 문서와 일반적인 사용 감각으로 정했습니다. 원본과 다른 기본값이 있을 수 있습니다.
- 원본의 처리 비용과 비교한 속도는 측정하지 않았습니다. Shake(16 서브프레임)와 Digital Damage(64탭 DCT 2패스)는 상대적으로 무겁습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 58/58 통과 |
| glslangValidator(Vulkan) 컴파일, 에뮬레이트 헤더 | 58/58 통과 |
| 헤드리스 Chromium WebGL2(SwiftShader) 1920x1080 렌더, 1:1 크롭 육안 검토 | 58/58 렌더. 트랜지션은 Destination 연결 상태로 50% 지점 검토 |
| AUREA 실기기 설치와 렌더, 설치 시 256x256 1초 테스트 | 미검증 |

## 다시 빌드하기

```
python3 tools/ccfx/assets.py                 # 텍스처 생성(이미 있으면 건너뜀)
python3 tools/ccfx/build.py --suite sapphire
python3 tools/ccfx/preview.py --suite sapphire --out /tmp/sx-preview
python3 tools/ccfx/preview.py --suite sapphire --dest --only <트랜지션 slug들> --out /tmp/sx-preview
```

소스는 `tools/ccfx/sx_light.py`, `sx_style.py`, `sx_distort.py`, `sx_render.py`, 공통 엔진은 `tools/ccfx/qlib.py`와 `tools/ccfx/cx_film.py`입니다.
