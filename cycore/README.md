# CC 호환 이펙트 플러그인 for AUREA (71종, v2)

After Effects에 기본 포함된 Cycore(CC) 이펙트 71종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 독자 구현한 패키지입니다. Cycore Systems, Boris FX, Adobe의 코드, 프리셋, 이미지 자산은 사용하지 않았고 이들과 무관합니다. 이펙트 이름과 파라미터 이름은 AE 메뉴와 같게 맞췄습니다.

v2는 v1을 처음부터 다시 만든 버전입니다. 1920x1080 테스트 이미지에서 1:1 크롭으로 검토하며 조정했습니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/cycore-cc-all.zip`(71개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `CC <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3`, linear 프리멀티플라이드 HDR 작업 공간. CC Environment만 `kind: shader3d`, 나머지는 `kind: shader`. 버전 2.0.0.
- ID: `community.ccfx.<slug>` (v1과 같음). 파라미터 구성은 v2에서 바뀌었으므로 v1으로 만든 프로젝트의 값은 일부 초기화될 수 있습니다.
- 길이 파라미터는 모두 레이어 px 단위입니다. 축소 프리뷰와 최종 내보내기 결과가 같습니다. 시간 기반 이펙트(파티클, 비, 눈 등)는 레이어 시간만으로 계산되므로 어느 프레임에서 렌더링해도 같은 결과가 나옵니다.
- 트랜지션 10종: `Completion`(0~100)을 키프레임으로 움직입니다. 사라진 영역은 투명이 되어 아래 레이어가 보입니다. Glass Wipe와 WarpoMatic은 `Layer to Reveal`, Twister는 `Backside`를 연결하면 그 레이어가 보이고, Glass Wipe와 Image Wipe의 `Gradient Layer`는 와이프 순서를 정하는 맵입니다(연결하지 않으면 자기 레이어를 씁니다).
- 전체 크기: 개별 파일 합계 1.4 MB. CC 계열은 텍스처 자산 없이 절차적으로 계산하므로 파일이 작습니다. 파일 크기는 셰이더 코드 길이와 패스 수에 비례하며 품질과는 직접 관계가 없습니다.

## 목록

| 카테고리 | 이펙트 | 파일 | 패스 | 파라미터 | 크기 |
| --- | --- | --- | --- | --- | --- |
| Blur & Sharpen | CC Cross Blur | `cross-blur.aureaplugin` | 7 | 4 | 51 KB |
| Blur & Sharpen | CC Radial Blur | `radial-blur.aureaplugin` | 4 | 3 | 30 KB |
| Blur & Sharpen | CC Radial Fast Blur | `radial-fast-blur.aureaplugin` | 10 | 3 | 74 KB |
| Blur & Sharpen | CC Vector Blur | `vector-blur.aureaplugin` | 6 | 8 | 44 KB |
| Channel | CC Composite | `composite.aureaplugin` | 1 | 4 | 8 KB |
| Color Correction | CC Color Neutralizer | `color-neutralizer.aureaplugin` | 1 | 8 | 9 KB |
| Color Correction | CC Color Offset | `color-offset.aureaplugin` | 1 | 4 | 8 KB |
| Color Correction | CC Kernel | `kernel.aureaplugin` | 1 | 13 | 8 KB |
| Color Correction | CC Toner | `toner.aureaplugin` | 1 | 7 | 8 KB |
| Distort | CC Bend It | `bend-it.aureaplugin` | 1 | 5 | 8 KB |
| Distort | CC Bender | `bender.aureaplugin` | 1 | 5 | 8 KB |
| Distort | CC Blobbylize | `blobbylize.aureaplugin` | 4 | 15 | 30 KB |
| Distort | CC Flo Motion | `flo-motion.aureaplugin` | 1 | 6 | 8 KB |
| Distort | CC Griddler | `griddler.aureaplugin` | 1 | 5 | 8 KB |
| Distort | CC Lens | `lens.aureaplugin` | 1 | 3 | 8 KB |
| Distort | CC Page Turn | `page-turn.aureaplugin` | 1 | 8 | 9 KB |
| Distort | CC Power Pin | `power-pin.aureaplugin` | 1 | 5 | 8 KB |
| Distort | CC Ripple Pulse | `ripple-pulse.aureaplugin` | 1 | 5 | 8 KB |
| Distort | CC Slant | `slant.aureaplugin` | 1 | 4 | 8 KB |
| Distort | CC Smear | `smear.aureaplugin` | 1 | 4 | 8 KB |
| Distort | CC Split | `split.aureaplugin` | 1 | 3 | 8 KB |
| Distort | CC Split 2 | `split-2.aureaplugin` | 1 | 4 | 8 KB |
| Distort | CC Tiler | `tiler.aureaplugin` | 15 | 3 | 108 KB |
| Generate | CC Glue Gun | `glue-gun.aureaplugin` | 1 | 7 | 9 KB |
| Generate | CC Light Burst 2.5 | `light-burst.aureaplugin` | 5 | 7 | 37 KB |
| Generate | CC Light Rays | `light-rays.aureaplugin` | 5 | 9 | 37 KB |
| Generate | CC Light Sweep | `light-sweep.aureaplugin` | 3 | 9 | 23 KB |
| Generate | CC Threads | `threads.aureaplugin` | 3 | 9 | 23 KB |
| Perspective | CC Cylinder | `cylinder.aureaplugin` | 1 | 18 | 9 KB |
| Perspective | CC Sphere | `sphere.aureaplugin` | 1 | 17 | 9 KB |
| Perspective | CC Environment | `environment.aureaplugin` | 1 | 4 | 8 KB |
| Perspective | CC Spotlight | `spotlight.aureaplugin` | 1 | 8 | 8 KB |
| Simulation | CC Ball Action | `ball-action.aureaplugin` | 1 | 8 | 9 KB |
| Simulation | CC Bubbles | `bubbles.aureaplugin` | 1 | 7 | 9 KB |
| Simulation | CC Drizzle | `drizzle.aureaplugin` | 1 | 8 | 9 KB |
| Simulation | CC Hair | `hair.aureaplugin` | 1 | 11 | 9 KB |
| Simulation | CC Mr. Mercury | `mr-mercury.aureaplugin` | 2 | 19 | 20 KB |
| Simulation | CC Particle Systems II | `particle-systems-ii.aureaplugin` | 2 | 20 | 20 KB |
| Simulation | CC Particle World | `particle-world.aureaplugin` | 2 | 27 | 21 KB |
| Simulation | CC Pixel Polly | `pixel-polly.aureaplugin` | 1 | 9 | 9 KB |
| Simulation | CC Rainfall | `rainfall.aureaplugin` | 1 | 13 | 9 KB |
| Simulation | CC Scatterize | `scatterize.aureaplugin` | 1 | 4 | 8 KB |
| Simulation | CC Snowfall | `snowfall.aureaplugin` | 1 | 15 | 9 KB |
| Simulation | CC Star Burst | `star-burst.aureaplugin` | 1 | 6 | 9 KB |
| Stylize | CC Block Load | `block-load.aureaplugin` | 4 | 4 | 29 KB |
| Stylize | CC Burn Film | `burn-film.aureaplugin` | 1 | 3 | 8 KB |
| Stylize | CC Glass | `glass.aureaplugin` | 4 | 16 | 30 KB |
| Stylize | CC Plastic | `plastic.aureaplugin` | 4 | 17 | 30 KB |
| Stylize | CC HexTile | `hextile.aureaplugin` | 1 | 5 | 9 KB |
| Stylize | CC Kaleida | `kaleida.aureaplugin` | 1 | 5 | 9 KB |
| Stylize | CC Mr. Smoothie | `mr-smoothie.aureaplugin` | 4 | 7 | 29 KB |
| Stylize | CC RepeTile | `repetile.aureaplugin` | 1 | 6 | 8 KB |
| Stylize | CC Threshold | `threshold.aureaplugin` | 1 | 4 | 8 KB |
| Stylize | CC Threshold RGB | `threshold-rgb.aureaplugin` | 1 | 7 | 8 KB |
| Stylize | CC Vignette | `vignette.aureaplugin` | 1 | 4 | 8 KB |
| Time | CC Force Motion Blur | `force-motion-blur.aureaplugin` | 17 | 1 | 125 KB |
| Time | CC Wide Time | `wide-time.aureaplugin` | 17 | 2 | 125 KB |
| Time | CC Time Blend | `time-blend.aureaplugin` | 1 | 2 | 8 KB |
| Time | CC Time Blend FX | `time-blend-fx.aureaplugin` | 1 | 3 | 8 KB |
| Transition | CC Glass Wipe | `glass-wipe.aureaplugin` | 4 | 5 | 29 KB |
| Transition | CC Grid Wipe | `grid-wipe.aureaplugin` | 1 | 7 | 8 KB |
| Transition | CC Image Wipe | `image-wipe.aureaplugin` | 4 | 7 | 29 KB |
| Transition | CC Jaws | `jaws.aureaplugin` | 1 | 6 | 8 KB |
| Transition | CC Light Wipe | `light-wipe.aureaplugin` | 1 | 8 | 8 KB |
| Transition | CC Line Sweep | `line-sweep.aureaplugin` | 1 | 5 | 8 KB |
| Transition | CC Radial ScaleWipe | `radial-scalewipe.aureaplugin` | 1 | 3 | 8 KB |
| Transition | CC Scale Wipe | `scale-wipe.aureaplugin` | 1 | 3 | 8 KB |
| Transition | CC Twister | `twister.aureaplugin` | 1 | 5 | 8 KB |
| Transition | CC WarpoMatic | `warpomatic.aureaplugin` | 4 | 7 | 30 KB |
| Utility | CC Overbrights | `overbrights.aureaplugin` | 1 | 3 | 8 KB |
| Utility | CC Simple Wire Removal | `simple-wire-removal.aureaplugin` | 1 | 6 | 9 KB |

## 품질 설계 (v2)

공통 엔진은 `tools/ccfx/qlib.py`(가우시안 스택, 블러 피라미드, 방사/스트릭 체인, 바이큐빅, 노이즈)와 `tools/ccfx/cc_common.py`(범프 맵, 조명 BRDF, 커버리지 안티에일리어싱, 야코비안 기반 이방성 재샘플링)입니다.

Blur & Sharpen은 정확한 박스/가우시안 커널을 다중 패스 라인 커널(최대 2048 위치)로 쌓아 큰 반경에서도 띠가 생기지 않습니다. Radial Blur와 Radial Fast Blur는 지수 감쇠 방사 체인으로 줌과 회전 블러를 만듭니다. Color Correction은 sRGB 값 기준 AE식 연산과 OKLab 보간을 함께 씁니다. Distort 14종은 해석적 역변환(Bend It의 원호 극좌표 역변환, Power Pin의 호모그래피 역변환, Griddler의 해석적 야코비안)과 출력 픽셀 발자국에 맞춘 이방성 재샘플링을 사용하고, 잘리는 경계는 1 px 커버리지로 안티에일리어싱합니다. Smear는 움직이는 가우시안 브러시의 역방향 RK2 흐름(40단계)이라 이미지가 찢어지지 않습니다. Page Turn은 원통 말림의 앞면/뒷면, 그림자, 앰비언트 오클루전, 종이 뒷면 색을 계산합니다.

Generate의 Light Burst, Light Rays는 밝은 영역 추출 후 방사 체인, Light Sweep은 알파 가장자리 법선을 이용한 하이라이트입니다. Glue Gun은 메타볼 높이장의 해석적 기울기로 굴절(n=1.5), 프레넬 반사, 스펙큘러, 접촉 그림자를 계산합니다. Perspective의 Cylinder와 Sphere는 해석적 광선 추적(8개 서브 광선 커버리지, 앞면/뒷면, 조명)이고, Spotlight는 역제곱 감쇠와 입사각 코사인을 적용합니다.

Simulation의 Particle Systems II, Particle World, Mr. Mercury는 입자별 닫힌 형식 궤적(발사, 중력, 공기 저항, 회전, 소용돌이)과 블록 단위 컬링 패스를 사용하며 최대 2048개의 입자를 그립니다. Particle Systems II는 생성 순서대로 겹치고, Particle World는 순서 무관 가중 투명도(WBOIT)로 3D 카메라 투영을 합성하며, Mr. Mercury는 메타볼 장에 환경 반사와 조명을 적용합니다. Rainfall, Snowfall, Star Burst는 깊이 층을 나눈 셀 기반 생성이고, Ball Action은 격자 광선 순회로 구를 그리며, Pixel Polly는 조각마다 정확한 아핀 역변환을 씁니다.

Stylize의 Block Load는 2x2 박스 피라미드로 블록 평균을 정확히 구하고, Glass/Plastic/Mr. Smoothie는 범프 맵 기반 굴절과 조명, HexTile/Kaleida/RepeTile은 대칭 군별 좌표 접기와 경계 안티에일리어싱, Threshold는 화면 도함수 기반 안티에일리어싱, Vignette는 cos^4 법칙입니다. Time 4종은 AUREA 프레임 히스토리(이전 결과)를 사용합니다. Force Motion Blur와 Wide Time은 이전 프레임과 현재 프레임 사이 움직임을 추정해 시간 커널을 적용합니다.

## AE와 다른 점

사실:
- Cycore 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 독자 구현입니다.
- AUREA 플러그인은 이전 프레임의 결과(`history`)만 읽을 수 있고 다른 시간의 원본 프레임은 읽을 수 없습니다. 그래서 Force Motion Blur, Wide Time, Time Blend, Time Blend FX는 이전 결과와 움직임 추정으로 근사합니다. 반복 무늬가 있는 영역에서는 움직임 추정 오차가 남을 수 있습니다.
- 파티클 3종은 최대 2048개 입자로 제한됩니다(블록 32개 x 블록당 64개).
- Simple Wire Removal의 Frame Offset은 이 레이어의 이전 렌더 프레임에서 채웁니다. 배경이 정지해 있을 때 가장 잘 동작합니다.
- CC Environment는 컴포지션 크기 단색 레이어에 적용하는 것을 전제로 합니다. 환경 레이어가 없으면 자기 레이어를 맵으로 씁니다.
- layerImage 입력(맵 레이어, 그라데이션 레이어, 뒷면 레이어 등)은 컴포지션 크기로 들어온다고 가정합니다. 레이어가 컴포지션과 정렬되어 있을 때 정확합니다.

추정(검증하지 못함):
- 기본값과 파라미터 단위 해석(예: 입자 속도 px/s, Birth Rate 환산)은 원본 문서와 일반적인 사용 감각으로 정했습니다. 원본과 다른 기본값이나 배율이 있을 수 있습니다.
- 원본과 비교한 처리 속도는 측정하지 않았습니다. Tiler(15패스), Force Motion Blur와 Wide Time(17패스)이 상대적으로 무겁습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 71/71 통과 |
| glslangValidator(Vulkan) 컴파일, 에뮬레이트 헤더 | 71/71 통과 |
| 헤드리스 Chromium WebGL2 1920x1080 렌더, 1:1 크롭 육안 검토 | 71/71 렌더. 트랜지션은 50% 지점, 시간 이펙트는 이동하는 레이어 시퀀스로 검토 |
| AUREA 실기기 설치와 렌더, 설치 시 256x256 1초 테스트 | 미검증 |

실제 AUREA 헤더는 앱이 주입하므로 에뮬레이트 헤더와 다른 부분이 있으면 설치 시 오류가 날 수 있습니다. 오류 메시지에 파일과 줄 번호가 나오므로 그대로 알려 주시면 수정할 수 있습니다.

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite cycore
python3 tools/ccfx/preview.py --suite cycore --out /tmp/cc-preview
python3 tools/ccfx/preview.py --suite cycore --dest --only <트랜지션 slug들> --out /tmp/cc-preview
python3 tools/ccfx/preview.py --suite cycore --motion 24,0,8 --only <시간 이펙트 slug들> --out /tmp/cc-preview
```

소스는 `tools/ccfx/fx_*.py`(blur, color, distort, generate, perspective, simulation, stylize, time, transition, utility), 공통 엔진은 `tools/ccfx/qlib.py`와 `tools/ccfx/cc_common.py`입니다. `cycore/src`와 `cycore/dist`는 생성물입니다. GLSL 검사에는 `glslangValidator`(Ubuntu: `apt install glslang-tools`), 미리보기에는 Node.js Playwright가 필요합니다.
