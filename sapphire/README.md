# SX 이펙트 플러그인 for AUREA (58종, Sapphire 대응, v3)

Boris FX Sapphire의 대표 이펙트 58종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI, 문서 문장은 사용하지 않았고, 이펙트 이름은 `SX` 접두어 뒤에 원본 필터/노드 이름을 그대로 붙였습니다(각 이름의 상표권은 해당 권리자에게 있습니다). 정확한 원본 이름은 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

v3는 공개된 Sapphire AE 문서의 컨트롤 이름, 기본값, 범위, 메뉴 항목을 인터페이스 사실로만 참고해 파라미터 구성을 원본에 맞추고(58종 합계 1472개), 렌더 코어를 다시 만든 버전입니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/sx-all.zip`(58개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `SX <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, 텍스처 파라미터 저장소, 프레임 히스토리 사용). 버전 3.0.0.
- ID: `community.sxfx.<slug>`(이전 버전과 같음). 파라미터 ID가 바뀌었으므로 이전 버전으로 만든 프로젝트의 값은 초기화됩니다.
- 이펙트마다 프리셋 2~6개가 들어 있습니다. Mid Color, Boiling Mode, Auto Trans 등 스위치에 딸린 컨트롤은 스위치가 꺼지면 숨겨집니다.
- 트랜지션 10종: `Transition Dir`을 고르고 `Dissolve Percent`/`Wipe Percent`(0~1)를 키프레임으로 움직입니다. `Back` 입력에 다음 클립을 연결합니다. 연결하지 않으면 뒤쪽이 투명해져 트랜지션 아웃으로 동작합니다. `Auto Trans`는 시작 시간과 길이(초) 파라미터로 진행합니다.
- 보조 입력(Background, Matte, Mask, Lens, Bump, Z Buffer, Back)은 layerImage입니다.
- 전체 크기: 개별 파일 합계 15.8 MB.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Lighting | SX Glow | S_Glow | `glow.aureaplugin` | 18 | 30 | 0 | 217 KB |
| Lighting | SX Glow Aura | S_GlowAura | `glow-aura.aureaplugin` | 18 | 31 | 0 | 217 KB |
| Lighting | SX Glow Darks | S_GlowDarks | `glow-darks.aureaplugin` | 18 | 21 | 0 | 217 KB |
| Lighting | SX Glow Rings | S_GlowRings | `glow-rings.aureaplugin` | 18 | 27 | 0 | 217 KB |
| Lighting | SX Glow Noise | S_GlowNoise | `glow-noise.aureaplugin` | 18 | 31 | 0 | 217 KB |
| Lighting | SX Glint | S_Glint | `glint.aureaplugin` | 24 | 31 | 0 | 292 KB |
| Lighting | SX Glint Rainbow | S_GlintRainbow | `glint-rainbow.aureaplugin` | 24 | 31 | 0 | 292 KB |
| Lighting | SX Rays | S_Rays | `rays.aureaplugin` | 7 | 38 | 0 | 87 KB |
| Lighting | SX Edge Rays | S_EdgeRays | `edge-rays.aureaplugin` | 7 | 37 | 0 | 87 KB |
| Lighting | SX Lens Flare | S_LensFlare | `lens-flare.aureaplugin` | 1 | 56 | 1 | 83 KB |
| Lighting | SX Zap | S_Zap | `zap.aureaplugin` | 1 | 51 | 0 | 17 KB |
| Lighting | SX Aurora | S_Aurora | `aurora.aureaplugin` | 1 | 38 | 1 | 81 KB |
| Lighting | SX Light Leak | S_LightLeak | `light-leak.aureaplugin` | 6 | 75 | 1 | 142 KB |
| Lighting | SX Spotlight | S_Spotlight | `spotlight.aureaplugin` | 1 | 47 | 1 | 80 KB |
| Stylize | SX Film Effect | S_FilmEffect | `film-effect.aureaplugin` | 13 | 45 | 2 | 3.8 MB |
| Stylize | SX Grain | S_Grain | `grain.aureaplugin` | 1 | 13 | 1 | 3.6 MB |
| Stylize | SX Digital Damage | S_DigitalDamage | `digital-damage.aureaplugin` | 1 | 56 | 0 | 17 KB |
| Stylize | SX Halftone | S_Halftone | `halftone.aureaplugin` | 3 | 15 | 0 | 39 KB |
| Stylize | SX Halftone Color | S_HalftoneColor | `halftone-color.aureaplugin` | 3 | 17 | 0 | 39 KB |
| Stylize | SX Kaleido Polar | S_KaleidoPolar | `kaleido.aureaplugin` | 1 | 14 | 0 | 15 KB |
| Stylize | SX Mosaic | S_Mosaic | `mosaic.aureaplugin` | 3 | 10 | 0 | 38 KB |
| Stylize | SX Emboss | S_Emboss | `emboss.aureaplugin` | 3 | 13 | 0 | 38 KB |
| Stylize | SX Sketch | S_Sketch | `sketch.aureaplugin` | 6 | 14 | 0 | 76 KB |
| Stylize | SX Vignette | S_Vignette | `vignette.aureaplugin` | 13 | 14 | 0 | 158 KB |
| Adjust | SX Tint | S_Tint | `tint.aureaplugin` | 1 | 9 | 0 | 14 KB |
| Stylize | SX Cartoon | S_Cartoon | `cartoon.aureaplugin` | 6 | 21 | 0 | 76 KB |
| Adjust | SX Bleach Bypass | S_BleachBypass | `bleach-bypass.aureaplugin` | 11 | 24 | 2 | 3.8 MB |
| Stylize | SX Distort Chroma | S_DistortChroma | `chromatic-aberration.aureaplugin` | 3 | 19 | 0 | 39 KB |
| Blur+Sharpen | SX Blur | S_Blur | `blur.aureaplugin` | 14 | 14 | 0 | 175 KB |
| Blur+Sharpen | SX Blur Directional | S_BlurDirectional | `blur-directional.aureaplugin` | 4 | 20 | 0 | 51 KB |
| Blur+Sharpen | SX Rack Defocus | S_RackDefocus | `rack-defocus.aureaplugin` | 7 | 28 | 0 | 87 KB |
| Blur+Sharpen | SX Z Blur | S_ZBlur | `z-blur.aureaplugin` | 8 | 16 | 0 | 99 KB |
| Blur+Sharpen | SX Sharpen | S_Sharpen | `sharpen.aureaplugin` | 9 | 19 | 0 | 110 KB |
| Distort | SX Shake | S_Shake | `shake.aureaplugin` | 1 | 50 | 0 | 15 KB |
| Distort | SX Distort | S_Distort | `distort.aureaplugin` | 6 | 16 | 0 | 74 KB |
| Distort | SX Distort RGB | S_DistortRGB | `distort-rgb.aureaplugin` | 6 | 19 | 0 | 74 KB |
| Distort | SX Warp Bubble | S_WarpBubble | `warp-bubble.aureaplugin` | 1 | 16 | 0 | 14 KB |
| Distort | SX Warp Fish Eye | S_WarpFishEye | `warp-fish-eye.aureaplugin` | 1 | 13 | 0 | 14 KB |
| Distort | SX Warp Polar | S_WarpPolar | `warp-polar.aureaplugin` | 1 | 19 | 0 | 14 KB |
| Distort | SX Warp Puddle | S_WarpPuddle | `warp-puddle.aureaplugin` | 1 | 20 | 0 | 14 KB |
| Distort | SX Warp Vortex | S_WarpVortex | `warp-twist.aureaplugin` | 1 | 14 | 0 | 14 KB |
| Distort | SX Warp Waves | S_WarpWaves | `warp-waves.aureaplugin` | 1 | 15 | 0 | 14 KB |
| Render | SX Clouds | S_Clouds | `clouds.aureaplugin` | 1 | 32 | 1 | 81 KB |
| Render | SX Gradient | S_Gradient | `gradient.aureaplugin` | 1 | 28 | 1 | 80 KB |
| Render | SX Grid | S_Grid | `grid.aureaplugin` | 1 | 24 | 0 | 15 KB |
| Render | SX Caustics | S_Caustics | `caustics.aureaplugin` | 1 | 21 | 1 | 80 KB |
| Render | SX Texture Plasma | S_TexturePlasma | `texture-plasma.aureaplugin` | 1 | 25 | 1 | 80 KB |
| Render | SX Texture Spots | S_TextureSpots | `texture-spots.aureaplugin` | 1 | 33 | 1 | 81 KB |
| Transitions | SX Dissolve Glow | S_DissolveGlow | `dissolve-glow.aureaplugin` | 18 | 24 | 0 | 217 KB |
| Transitions | SX Dissolve Blur | S_DissolveBlur | `dissolve-blur.aureaplugin` | 28 | 11 | 0 | 345 KB |
| Transitions | SX Dissolve Distort | S_DissolveDistort | `dissolve-distort.aureaplugin` | 4 | 16 | 0 | 50 KB |
| Transitions | SX Dissolve Speckle | S_DissolveSpeckle | `dissolve-speckle.aureaplugin` | 1 | 10 | 0 | 13 KB |
| Transitions | SX Wipe Blobs | S_WipeBlobs | `wipe-blobs.aureaplugin` | 1 | 27 | 0 | 15 KB |
| Transitions | SX Wipe Line | S_WipeLine | `wipe-bands.aureaplugin` | 1 | 22 | 0 | 14 KB |
| Transitions | SX Wipe Checker | S_WipeChecker | `wipe-checker.aureaplugin` | 1 | 29 | 0 | 15 KB |
| Transitions | SX Wipe Pixelate | S_WipePixelate | `wipe-pixelate.aureaplugin` | 1 | 12 | 0 | 14 KB |
| Transitions | SX Wipe Stripes | S_WipeStripes | `wipe-stripes.aureaplugin` | 1 | 26 | 0 | 14 KB |
| Transitions | SX Wipe Circle | S_WipeCircle | `wipe-circle.aureaplugin` | 1 | 25 | 0 | 15 KB |

## v3 변경점

SX 공통부는 `tools/ccfx/sx_common.py`, 공통 엔진은 `qlib.py`, `prolib.py`입니다.

- 공통 합성 파이프라인: Background/Matte 입력, 소프트 니 임계값과 채널별 Threshold Add Color, Matte Type, Glow From Alpha, Glow Under Source, Light Background, Source Opacity, Bg Brightness, Affect Alpha, Combine, Opacity(All Opaque/Normal/As Premult), Expand Borders, Atmosphere, Mask 그룹.
- Lighting: 서브픽셀 폭을 갖는 9단계 글로우, 8방향 체인의 Glint, 부호 있는 3패스 줌의 Rays와 Edge Rays, 자체 설계 8종의 Lens Flare(트리거, 매트 가림, 회절 글로우), Catmull-Rom 경로를 따르는 Zap과 Aurora, 요소 3개의 Light Leak, 조명 4개의 Spotlight.
- Stylize/Adjust: 필름 스톡 표를 쓰는 Film Effect, 플레이트 그레인, 컴포넌트별 깜빡임 마스크의 Digital Damage, 면적 보존 3x3 이웃 Halftone, 구조 텐서 흐름과 응집도 게이트로 해칭하는 Sketch, Kuwahara와 XDoG의 Cartoon, 9 스펙트럼 샘플의 Distort Chroma.
- Blur+Sharpen: 채널별 길이와 이동의 Directional Blur, 160샘플 다각형 보케 수집(렌즈 노이즈, Chroma Distort, Color Fringing, 감마 공간)의 Rack Defocus, 근경/원경 폭과 안개를 갖는 Z Blur, 4대역 Sharpen.
- Distort: Normal/Twitchy/Jumpy 스타일과 RGB 분리의 Shake, 렌즈 입력 굴절의 Distort/Distort RGB, Wrap X/Y, Filter, Matte를 공유하는 워프 7종.
- Render: Color0, Mid Color 1~3, Color1의 공통 색 램프와 Input/Output Opacity, 옥타브별 끓음 속도의 Clouds, 3D 평면 위 박스 필터 선의 Grid, 굴절 야코비안 행렬식의 Caustics, 등고선 거리 글로우의 Texture Plasma.
- Transitions: 와이프 패턴 값과 기울기를 해석적으로 계산해 가장자리를 레이어 px 부호 거리로 만들고, 테두리 밴드와 채널별 테두리 글로우를 블러 패스 없이 그 거리에서 계산합니다.

## Sapphire와 다른 점

사실:
- Sapphire 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- Mocha 트래킹/마스크, Flare Designer, Effect Builder, Follow Path, AE 3D 조명/레이어 연동, 화면 위젯 표시용 `Show ...` 체크박스, `Crop Input Parameters`는 제외했습니다.
- Lens Flare 렌즈는 원본 프리셋이 아닌 자체 설계 8종입니다. Film Effect의 필름 스톡 메뉴는 실제 제품명 대신 일반 이름을 씁니다.
- 대응 원본 문서가 S_WarpVortex와 S_WipeLine인 두 이펙트는 파일 이름(`warp-twist`, `wipe-bands`)을 이전 버전과 같게 두고 표시 이름만 `SX Warp Vortex`, `SX Wipe Line`으로 바꿨습니다.

추정(검증하지 못함):
- 단위: 폭, 길이, 진폭은 레이어 폭의 0.1배를 1로, 주파수는 레이어 폭당 주기 수로, 위치는 Sapphire 중심 좌표(+Y 위)로 해석했습니다. 원본의 실제 단위와 다를 수 있습니다.
- Wrap 메뉴 항목(No, Tile, Reflect), Hue Shift 단위(1 = 한 바퀴), Blur의 Box/Triangle 필터를 같은 분산의 가우시안으로 근사한 점, Sharpen `Quality` Fast의 동작, Shake 각 성분의 단위와 Twitchy/Jumpy의 세부 움직임.
- Rays Res는 사전 블러로 대신했고, Lens Flare의 Hotspots/Occlusion Layers 컨트롤은 생략했습니다. Film Effect의 Fields 메뉴에서 3:2 항목은 생략했습니다.
- 와이프의 Noise Amp/Freq/Speed는 테두리와 글로우의 밝기만 흔드는 것으로 해석했습니다. Wipe Pixelate의 Edge Width 단위, Z Blur `Layer Mode`(Comp/Interp)의 차이, Warp Vortex의 감쇠 법칙(1/r)도 추정입니다.
- 기본값은 원본 문서 값을 따랐으나, 위 단위 해석 때문에 같은 숫자에서 보이는 크기가 원본과 다를 수 있습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 58/58 통과 |
| glslangValidator(Vulkan) 컴파일, 에뮬레이트 헤더 | 58/58 통과 |
| 헤드리스 Chromium WebGL2(SwiftShader) 1920x1080 렌더, 육안 검토 | 58/58 렌더. 트랜지션은 Back 연결 상태로 45% 지점 검토 |
| AUREA 실기기 설치와 렌더 | 미검증(시험 플러그인 1개만 설치됨) |

## 다시 빌드하기

```
python3 tools/ccfx/assets.py                 # 텍스처 생성(이미 있으면 건너뜀)
python3 tools/ccfx/build.py --suite sapphire
python3 tools/ccfx/preview.py --suite sapphire --out /tmp/sx-preview
```

소스는 `tools/ccfx/sx_light.py`, `sx_style.py`, `sx_distort.py`, `sx_render.py`, SX 공통부는 `sx_common.py`입니다.
