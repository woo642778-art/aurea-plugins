# CC 호환 이펙트 플러그인 for AUREA (71종)

After Effects에 기본 포함된 Cycore(CC) 이펙트 71종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 다시 구현한 패키지입니다. Cycore Systems, Boris FX, Adobe의 코드나 자산은 사용하지 않은 독자 구현이며 이들과 무관합니다. 파라미터 이름은 AE와 같게 맞췄습니다.

![preview](preview.jpg)

## 설치

1. `dist/` 폴더의 `.aureaplugin` 파일(개별) 또는 `dist/cycore-cc-all.zip`(71개 묶음, 압축을 풀어 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 각 파일을 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `CC <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3` (CC Environment만 `kind: shader3d`), 색공간 linear(프리멀티플라이드).
- ID: `community.ccfx.<slug>`. 이후 버전에서도 ID와 파라미터 순서는 유지해야 기존 프로젝트 값이 보존됩니다.
- 모든 길이 파라미터는 레이어 px 기준이라 축소 프리뷰와 최종 내보내기가 같은 결과를 냅니다. 시간 기반 효과(파티클, 비, 눈 등)는 레이어 시간만으로 계산되므로 프리뷰와 내보내기가 일치합니다.

## 목록

| 카테고리 | 이펙트 | 파일 | 패스 | 파라미터 |
| --- | --- | --- | --- | --- |
| Blur & Sharpen | CC Cross Blur | `cross-blur.aureaplugin` | 1 | 4 |
| Blur & Sharpen | CC Radial Blur | `radial-blur.aureaplugin` | 1 | 4 |
| Blur & Sharpen | CC Radial Fast Blur | `radial-fast-blur.aureaplugin` | 1 | 3 |
| Blur & Sharpen | CC Vector Blur | `vector-blur.aureaplugin` | 1 | 7 |
| Channel | CC Composite | `composite.aureaplugin` | 1 | 4 |
| Color Correction | CC Color Neutralizer | `color-neutralizer.aureaplugin` | 1 | 8 |
| Color Correction | CC Color Offset | `color-offset.aureaplugin` | 1 | 4 |
| Color Correction | CC Kernel | `kernel.aureaplugin` | 1 | 13 |
| Color Correction | CC Toner | `toner.aureaplugin` | 1 | 7 |
| Distort | CC Bend It | `bend-it.aureaplugin` | 1 | 5 |
| Distort | CC Bender | `bender.aureaplugin` | 1 | 5 |
| Distort | CC Blobbylize | `blobbylize.aureaplugin` | 2 | 15 |
| Distort | CC Flo Motion | `flo-motion.aureaplugin` | 1 | 6 |
| Distort | CC Griddler | `griddler.aureaplugin` | 1 | 5 |
| Distort | CC Lens | `lens.aureaplugin` | 1 | 3 |
| Distort | CC Page Turn | `page-turn.aureaplugin` | 1 | 8 |
| Distort | CC Power Pin | `power-pin.aureaplugin` | 1 | 5 |
| Distort | CC Ripple Pulse | `ripple-pulse.aureaplugin` | 1 | 4 |
| Distort | CC Slant | `slant.aureaplugin` | 1 | 4 |
| Distort | CC Smear | `smear.aureaplugin` | 1 | 4 |
| Distort | CC Split | `split.aureaplugin` | 1 | 3 |
| Distort | CC Split 2 | `split-2.aureaplugin` | 1 | 4 |
| Distort | CC Tiler | `tiler.aureaplugin` | 1 | 3 |
| Generate | CC Glue Gun | `glue-gun.aureaplugin` | 1 | 7 |
| Generate | CC Light Burst 2.5 | `light-burst.aureaplugin` | 1 | 7 |
| Generate | CC Light Rays | `light-rays.aureaplugin` | 1 | 9 |
| Generate | CC Light Sweep | `light-sweep.aureaplugin` | 1 | 9 |
| Generate | CC Threads | `threads.aureaplugin` | 1 | 9 |
| Keying | CC Simple Wire Removal | `simple-wire-removal.aureaplugin` | 1 | 6 |
| Perspective | CC Cylinder | `cylinder.aureaplugin` | 1 | 18 |
| Perspective | CC Environment | `environment.aureaplugin` | 1 | 4 |
| Perspective | CC Sphere | `sphere.aureaplugin` | 1 | 17 |
| Perspective | CC Spotlight | `spotlight.aureaplugin` | 1 | 8 |
| Simulation | CC Ball Action | `ball-action.aureaplugin` | 1 | 8 |
| Simulation | CC Bubbles | `bubbles.aureaplugin` | 1 | 7 |
| Simulation | CC Drizzle | `drizzle.aureaplugin` | 1 | 8 |
| Simulation | CC Hair | `hair.aureaplugin` | 1 | 11 |
| Simulation | CC Mr. Mercury | `mr-mercury.aureaplugin` | 1 | 19 |
| Simulation | CC Particle Systems II | `particle-systems-ii.aureaplugin` | 1 | 20 |
| Simulation | CC Particle World | `particle-world.aureaplugin` | 1 | 27 |
| Simulation | CC Pixel Polly | `pixel-polly.aureaplugin` | 1 | 9 |
| Simulation | CC Rainfall | `rainfall.aureaplugin` | 1 | 13 |
| Simulation | CC Scatterize | `scatterize.aureaplugin` | 1 | 4 |
| Simulation | CC Snowfall | `snowfall.aureaplugin` | 1 | 15 |
| Simulation | CC Star Burst | `star-burst.aureaplugin` | 1 | 6 |
| Stylize | CC Block Load | `block-load.aureaplugin` | 1 | 4 |
| Stylize | CC Burn Film | `burn-film.aureaplugin` | 1 | 3 |
| Stylize | CC Glass | `glass.aureaplugin` | 2 | 16 |
| Stylize | CC HexTile | `hextile.aureaplugin` | 1 | 5 |
| Stylize | CC Kaleida | `kaleida.aureaplugin` | 1 | 5 |
| Stylize | CC Mr. Smoothie | `mr-smoothie.aureaplugin` | 2 | 7 |
| Stylize | CC Plastic | `plastic.aureaplugin` | 2 | 17 |
| Stylize | CC RepeTile | `repetile.aureaplugin` | 1 | 6 |
| Stylize | CC Threshold | `threshold.aureaplugin` | 1 | 4 |
| Stylize | CC Threshold RGB | `threshold-rgb.aureaplugin` | 1 | 7 |
| Stylize | CC Vignette | `vignette.aureaplugin` | 1 | 4 |
| Time | CC Force Motion Blur | `force-motion-blur.aureaplugin` | 1 | 1 |
| Time | CC Time Blend | `time-blend.aureaplugin` | 1 | 2 |
| Time | CC Time Blend FX | `time-blend-fx.aureaplugin` | 1 | 3 |
| Time | CC Wide Time | `wide-time.aureaplugin` | 1 | 2 |
| Transition | CC Glass Wipe | `glass-wipe.aureaplugin` | 1 | 5 |
| Transition | CC Grid Wipe | `grid-wipe.aureaplugin` | 1 | 7 |
| Transition | CC Image Wipe | `image-wipe.aureaplugin` | 1 | 7 |
| Transition | CC Jaws | `jaws.aureaplugin` | 1 | 6 |
| Transition | CC Light Wipe | `light-wipe.aureaplugin` | 1 | 8 |
| Transition | CC Line Sweep | `line-sweep.aureaplugin` | 1 | 5 |
| Transition | CC Radial ScaleWipe | `radial-scalewipe.aureaplugin` | 1 | 3 |
| Transition | CC Scale Wipe | `scale-wipe.aureaplugin` | 1 | 3 |
| Transition | CC Twister | `twister.aureaplugin` | 1 | 5 |
| Transition | CC WarpoMatic | `warpomatic.aureaplugin` | 1 | 7 |
| Utility | CC Overbrights | `overbrights.aureaplugin` | 1 | 3 |

## AE와 다른 점 (AUREA 구조상 제약)

| 이펙트 | 차이 |
| --- | --- |
| CC Composite | AUREA는 이펙트 적용 전 원본을 셰이더에 주지 않습니다. `Original Layer`에 같은 레이어를 지정하거나, 비워 두면 현재 결과를 자기 자신과 합성합니다. |
| CC Force Motion Blur, CC Wide Time, CC Time Blend, CC Time Blend FX | AUREA의 프레임 히스토리(`uses: history`)는 직전 1프레임만 제공합니다. 여러 프레임 샘플링과 미래 프레임은 그 1프레임으로 근사합니다. 히스토리가 "이전 결과"로 들어오면 Time Blend는 여러 프레임에 걸쳐 누적됩니다. |
| CC Simple Wire Removal | Frame Offset 방식은 직전 프레임만 사용합니다. |
| CC Glue Gun | AE는 브러시 위치의 시간 경로로 획을 만듭니다. 여기서는 Start에서 Brush Position까지 획을 그리며 Time Span(%)으로 진행도를 애니메이트합니다. |
| CC Environment | 컴포지션 크기 솔리드에 적용하세요. 환경 레이어를 지정하지 않으면 자기 레이어를 맵으로 씁니다. |
| CC Particle Systems II, CC Particle World | 프레임마다 결정론적으로 계산되는 128개 파티클 슬롯입니다(상태 저장 시뮬레이션이 아님). |
| CC Pixel Polly | 조각 탐색을 근처 격자로 제한하므로 Speed/Direction Randomness를 크게 올리면 일부 조각이 누락될 수 있습니다. |
| 레이어 선택 파라미터 전반 | `layerImage`는 AUREA 문서상 컴포지션 크기로 들어옵니다. 레이어가 컴포지션보다 작거나 이동된 경우 맵 정렬이 어긋날 수 있습니다. |

## 검증 범위

| 항목 | 상태 |
| --- | --- |
| 매니페스트 규칙 (`tools/pack_plugin.py --check`, 앱과 같은 규칙) | 71/71 통과 |
| GLSL 4.50 컴파일 (glslangValidator, 문서 4장의 헤더를 재현한 에뮬레이션 헤더) | 71/71 통과 |
| 시각 확인 (Chromium WebGL2에서 GLSL ES로 변환해 테스트 이미지에 렌더링, `preview.jpg`) | 71/71 렌더링 |
| 실제 기기 설치(온디바이스 컴파일과 256x256 1초 테스트 프레임) | 미실행 |

실제 AUREA 헤더는 앱이 주입하므로, 에뮬레이션 헤더와 다른 부분이 있으면 설치 시 오류가 날 수 있습니다. 오류 메시지에는 파일과 줄 번호가 나오므로 그대로 알려 주시면 수정할 수 있습니다.

## 다시 빌드하기

이펙트 소스는 `tools/ccfx/fx_*.py`에 있고, `cycore/src`와 `cycore/dist`는 생성물입니다.

```
python3 tools/ccfx/build.py          # 생성, 규칙 검사, glslang 컴파일, 패킹
python3 tools/ccfx/preview.py        # WebGL 미리보기 시트 (cycore/preview.png)
```

`build.py`의 GLSL 검사에는 `glslangValidator`(Ubuntu: `apt install glslang-tools`)가, 미리보기에는 Node.js의 Playwright가 필요합니다.
