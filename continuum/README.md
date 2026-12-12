# CX 이펙트 플러그인 for AUREA (53종, Continuum 대응)

Boris FX Continuum의 주요 필터 53종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI는 사용하지 않았고, 이름에도 상표를 쓰지 않았습니다(`CX` 접두어). 각 효과의 대응 원본은 아래 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/cx-all.zip`(53개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `CX <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3`, `kind: shader`, linear 프리멀티플라이드 작업 공간.
- ID: `community.cxfx.<slug>`. 이후 버전에서도 ID와 파라미터 순서를 유지해야 기존 프로젝트 값이 보존됩니다.
- 길이 파라미터는 모두 레이어 px 단위이므로 축소 프리뷰와 최종 내보내기 결과가 같습니다.
- 트랜지션 11종: `Transition Completion`(0~100)을 키프레임으로 움직이고, `Destination Layer`에 다음 클립을 연결합니다. 연결하지 않으면 B가 투명이 되어 트랜지션 아웃으로 동작합니다.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 |
| --- | --- | --- | --- | --- | --- |
| Lights | CX Glow | BCC Glow | `glow.aureaplugin` | 6 | 12 |
| Lights | CX Glow Alpha Edge | BCC Glow Alpha Edge | `glow-alpha-edge.aureaplugin` | 6 | 8 |
| Lights | CX Glint | BCC Glint | `glint.aureaplugin` | 3 | 10 |
| Lights | CX Glare | BCC Glare | `glare.aureaplugin` | 6 | 11 |
| Lights | CX Light Leaks | BCC Light Leaks | `light-leaks.aureaplugin` | 1 | 11 |
| Lights | CX Light Wrap | BCC Light Wrap | `light-wrap.aureaplugin` | 4 | 6 |
| Lights | CX Lens Flare | BCC Lens Flare | `lens-flare.aureaplugin` | 1 | 10 |
| Lights | CX Lightning | BCC Lightning | `lightning.aureaplugin` | 1 | 12 |
| Lights | CX Laser Beam | BCC Laser Beam | `laser-beam.aureaplugin` | 1 | 11 |
| Lights | CX Rays Streaky | BCC Rays Streaky | `rays-streaky.aureaplugin` | 4 | 10 |
| Lights | CX Rays Puffy | BCC Rays Puffy | `rays-puffy.aureaplugin` | 4 | 9 |
| Lights | CX Rays Ring | BCC Rays Ring | `rays-ring.aureaplugin` | 4 | 10 |
| Lights | CX Rays Corona | BCC Rays Corona | `rays-corona.aureaplugin` | 4 | 9 |
| Film Style | CX Film Damage | BCC Film Damage | `film-damage.aureaplugin` | 1 | 10 |
| Film Style | CX Film Glow | BCC Film Glow | `film-glow.aureaplugin` | 6 | 6 |
| Film Style | CX Film Grain | BCC Film Grain | `film-grain.aureaplugin` | 1 | 9 |
| Film Style | CX Film Process | BCC Film Process | `film-process.aureaplugin` | 1 | 8 |
| Film Style | CX Bleach Bypass | BCC Bleach Bypass | `bleach-bypass.aureaplugin` | 1 | 4 |
| Film Style | CX Two Strip Color | BCC Two Strip | `two-strip-color.aureaplugin` | 1 | 3 |
| Film Style | CX Three Strip Color | BCC Three Strip | `three-strip-color.aureaplugin` | 1 | 6 |
| Film Style | CX Damaged TV | BCC Damaged TV | `damaged-tv.aureaplugin` | 1 | 12 |
| Film Style | CX Vignette | BCC Vignette | `vignette.aureaplugin` | 1 | 9 |
| Film Style | CX Grunge | BCC Grunge | `grunge.aureaplugin` | 1 | 8 |
| Art Looks | CX Cartoon Look | BCC Cartoon Look | `cartoon-look.aureaplugin` | 3 | 8 |
| Art Looks | CX Halftone | BCC Halftone | `halftone.aureaplugin` | 1 | 7 |
| Art Looks | CX Pencil Sketch | BCC Pencil Sketch | `pencil-sketch.aureaplugin` | 1 | 10 |
| Art Looks | CX Charcoal Sketch | BCC Charcoal Sketch | `charcoal-sketch.aureaplugin` | 1 | 9 |
| Art Looks | CX Watercolor | BCC Watercolor | `watercolor.aureaplugin` | 3 | 6 |
| Blurs | CX Gaussian Blur | BCC Gaussian Blur | `gaussian-blur.aureaplugin` | 5 | 4 |
| Blurs | CX Directional Blur | BCC Directional Blur | `directional-blur.aureaplugin` | 2 | 3 |
| Blurs | CX Lens Blur | BCC Lens Blur | `lens-blur.aureaplugin` | 1 | 11 |
| Blurs | CX Radial Blur | BCC Radial Blur | `radial-blur.aureaplugin` | 2 | 3 |
| Blurs | CX Tilt-Shift | BCC Tilt-Shift | `tilt-shift.aureaplugin` | 5 | 9 |
| Blurs | CX Unsharp Mask | BCC Unsharp Mask | `unsharp-mask.aureaplugin` | 3 | 4 |
| Distortion | CX Turbulence | BCC Turbulence | `turbulence.aureaplugin` | 1 | 7 |
| Distortion | CX Ripple | BCC Ripple | `ripple.aureaplugin` | 1 | 9 |
| Distortion | CX Wave | BCC Wave | `wave.aureaplugin` | 1 | 7 |
| Distortion | CX Bulge | BCC Bulge | `bulge.aureaplugin` | 1 | 4 |
| Distortion | CX Fish Eye | BCC Fish Eye | `fish-eye.aureaplugin` | 1 | 5 |
| Distortion | CX Prism | BCC Prism | `prism.aureaplugin` | 1 | 5 |
| Distortion | CX Polar Displacement | BCC Polar Displacement | `polar-displacement.aureaplugin` | 1 | 5 |
| Distortion | CX Displacement Map | BCC Displacement Map | `displacement-map.aureaplugin` | 1 | 8 |
| Transitions | CX Flash | BCC Flash | `flash.aureaplugin` | 1 | 8 |
| Transitions | CX Glitch Transition | BCC Glitch Transition | `glitch-transition.aureaplugin` | 1 | 9 |
| Transitions | CX Burnt Film | BCC Burnt Film | `burnt-film.aureaplugin` | 1 | 10 |
| Transitions | CX Blur Dissolve | BCC Blur Dissolve | `blur-dissolve.aureaplugin` | 5 | 4 |
| Transitions | CX Film Dissolve | BCC Film Dissolve | `film-dissolve.aureaplugin` | 1 | 4 |
| Transitions | CX Cross Zoom | BCC Cross Zoom | `cross-zoom.aureaplugin` | 1 | 6 |
| Transitions | CX Swish Pan | BCC Swish Pan | `swish-pan.aureaplugin` | 1 | 6 |
| Transitions | CX Linear Wipe | BCC Linear Wipe | `linear-wipe.aureaplugin` | 1 | 6 |
| Transitions | CX Radial Wipe | BCC Radial Wipe | `radial-wipe.aureaplugin` | 1 | 8 |
| Transitions | CX Rectangular Wipe | BCC Rectangular Wipe | `rectangular-wipe.aureaplugin` | 1 | 10 |
| Transitions | CX Pixel Dissolve | BCC Pixel Dissolve | `pixel-dissolve.aureaplugin` | 1 | 6 |

## 품질 설계

- 글로우 계열(Glow, Glare, Film Glow, Rays): 밝기 추출과 박스 프리필터(1/4 해상도), 분리형 33탭 가우시안(H/V), 3배 반경의 넓은 가우시안(1/8 해상도)을 단계별 패스로 계산한 뒤 합성합니다. 단일 패스 근사보다 띠(banding)가 적습니다.
- Gaussian Blur: 원 해상도와 1/4 해상도 두 단계를 계산하고 반경에 따라 섞어, 작은 반경의 디테일과 큰 반경의 부드러움을 함께 확보합니다.
- Directional / Radial Blur: 2패스(49x9탭, 40x8탭)로 계단 현상을 줄였습니다.
- Lens Blur: 128탭 황금각 나선 샘플, 다각형 조리개(5/6/8각), 하이라이트 증폭, 링 강조, 아나모픽 비율, 깊이 맵(layerImage)을 지원합니다.
- Cartoon Look은 양방향(bilateral) 필터 2패스, Watercolor는 Kuwahara 필터 2패스로 경계를 보존하며 면을 단순화합니다.
- 색 처리(필름, 아트 룩)는 sRGB 감마 공간에서 계산한 뒤 linear로 되돌려, AE 8/16bpc 프로젝트에서 보던 톤과 비슷하게 맞췄습니다.

## Continuum과 다른 점

사실:
- Continuum 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 근사 구현입니다.
- 원본의 프리셋 브라우저, FX Editor, Mocha 트래킹/마스크, Pixel Chooser, 빌트인 Beat Reactor는 AUREA 플러그인 구조에서 구현할 수 없어 제외했습니다.
- Lens Flare는 절차적 요소(코어, 헤일로, 스트릭, 고스트, 무지개 링)로 만들었고, 원본의 실사 플레어 라이브러리는 포함하지 않았습니다.
- 다중 프레임 Optical Flow, ML 업스케일, Particle Illusion, Title Studio 계열은 범위에서 제외했습니다.
- Light Wrap은 배경을 `Background Layer`(layerImage)로 받습니다. 연결하지 않으면 `Wrap Color` 단색을 씁니다.

추정(검증하지 못함):
- 기본값은 원본 UI의 기본값을 문서와 일반적인 사용 감각으로 추정해 정했습니다. 원본과 다른 기본값이 있을 수 있습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 53/53 통과 |
| glslangValidator(Vulkan 1.0) 컴파일, 에뮬레이트 헤더 사용 | 53/53 통과 |
| 헤드리스 Chromium WebGL2 미리보기 렌더(`preview.jpg`, 트랜지션은 50% 지점) | 53/53 렌더, 육안 검토 후 기본값 조정 |
| AUREA 실기기 설치와 렌더 | 미검증 |

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite continuum
python3 tools/ccfx/preview.py --suite continuum --out $PWD/continuum/preview.png
```

소스는 `tools/ccfx/cx_lights.py`, `cx_film.py`, `cx_blur.py`, `cx_trans.py`이며, 공통 GLSL은 `tools/ccfx/lib.py`의 `GLSL_CX`입니다.
