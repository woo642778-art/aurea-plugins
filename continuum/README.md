# CX 이펙트 플러그인 for AUREA (53종, Continuum 대응, v2)

Boris FX Continuum의 주요 필터 53종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI는 사용하지 않았고, 이름에도 상표를 쓰지 않았습니다(`CX` 접두어). 대응 원본은 아래 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

v2는 v1을 처음부터 다시 만든 버전입니다. 1920x1080 테스트 이미지에서 1:1 크롭으로 검토하며 조정했습니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/cx-all.zip`(53개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `CX <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3`, `kind: shader`, linear 프리멀티플라이드 HDR 작업 공간. 버전 2.0.0.
- ID: `community.cxfx.<slug>` (v1과 같음). 파라미터 구성은 v2에서 바뀌었으므로 v1으로 만든 프로젝트의 값은 일부 초기화될 수 있습니다.
- 길이 파라미터는 모두 레이어 px 단위입니다. 축소 프리뷰와 최종 내보내기 결과가 같습니다.
- 트랜지션 11종: `Transition Completion`(0~100)을 키프레임으로 움직이고, `Destination Layer`에 다음 클립을 연결합니다. 연결하지 않으면 B가 투명이 되어 트랜지션 아웃으로 동작합니다.
- 전체 크기: 개별 파일 합계 57 MB. 필름, 그레인, 그런지, 스케치 계열은 패키지 텍스처(아래 참조)를 포함해 파일이 큽니다.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Lights | CX Glow | BCC Glow | `glow.aureaplugin` | 18 | 10 | 0 | 89 KB |
| Lights | CX Glow Alpha Edge | BCC Glow Alpha Edge | `glow-alpha-edge.aureaplugin` | 18 | 8 | 0 | 89 KB |
| Lights | CX Glint | BCC Glint | `glint.aureaplugin` | 28 | 13 | 0 | 146 KB |
| Lights | CX Glare | BCC Glare | `glare.aureaplugin` | 26 | 14 | 0 | 135 KB |
| Lights | CX Light Leaks | BCC Light Leaks | `light-leaks.aureaplugin` | 1 | 12 | 0 | 6 KB |
| Lights | CX Light Wrap | BCC Light Wrap | `light-wrap.aureaplugin` | 15 | 6 | 0 | 77 KB |
| Lights | CX Lens Flare | BCC Lens Flare | `lens-flare.aureaplugin` | 1 | 17 | 1 | 750 KB |
| Lights | CX Lightning | BCC Lightning | `lightning.aureaplugin` | 1 | 16 | 0 | 7 KB |
| Lights | CX Laser Beam | BCC Laser Beam | `laser-beam.aureaplugin` | 1 | 15 | 0 | 6 KB |
| Lights | CX Rays Streaky | BCC Rays Streaky | `rays-streaky.aureaplugin` | 5 | 12 | 0 | 26 KB |
| Lights | CX Rays Puffy | BCC Rays Puffy | `rays-puffy.aureaplugin` | 5 | 12 | 0 | 26 KB |
| Lights | CX Rays Ring | BCC Rays Ring | `rays-ring.aureaplugin` | 5 | 15 | 0 | 26 KB |
| Lights | CX Rays Corona | BCC Rays Corona | `rays-corona.aureaplugin` | 5 | 13 | 0 | 26 KB |
| Film Style | CX Film Damage | BCC Film Damage | `film-damage.aureaplugin` | 1 | 20 | 3 | 4.6 MB |
| Film Style | CX Film Glow | BCC Film Glow | `film-glow.aureaplugin` | 18 | 9 | 1 | 155 KB |
| Film Style | CX Film Grain | BCC Film Grain | `film-grain.aureaplugin` | 1 | 13 | 1 | 3.4 MB |
| Film Style | CX Film Process | BCC Film Process | `film-process.aureaplugin` | 1 | 12 | 1 | 72 KB |
| Film Style | CX Bleach Bypass | BCC Bleach Bypass | `bleach-bypass.aureaplugin` | 1 | 5 | 1 | 71 KB |
| Film Style | CX Two Strip Color | BCC Two Strip | `two-strip-color.aureaplugin` | 1 | 4 | 0 | 7 KB |
| Film Style | CX Three Strip Color | BCC Three Strip | `three-strip-color.aureaplugin` | 1 | 7 | 0 | 7 KB |
| Film Style | CX Damaged TV | BCC Damaged TV | `damaged-tv.aureaplugin` | 1 | 16 | 1 | 72 KB |
| Film Style | CX Vignette | BCC Vignette | `vignette.aureaplugin` | 13 | 11 | 1 | 131 KB |
| Film Style | CX Grunge | BCC Grunge | `grunge.aureaplugin` | 1 | 13 | 2 | 10.8 MB |
| Art Looks | CX Cartoon Look | BCC Cartoon Look | `cartoon-look.aureaplugin` | 7 | 9 | 0 | 37 KB |
| Art Looks | CX Halftone | BCC Halftone | `halftone.aureaplugin` | 3 | 9 | 0 | 17 KB |
| Art Looks | CX Pencil Sketch | BCC Pencil Sketch | `pencil-sketch.aureaplugin` | 7 | 10 | 2 | 13.1 MB |
| Art Looks | CX Charcoal Sketch | BCC Charcoal Sketch | `charcoal-sketch.aureaplugin` | 7 | 9 | 2 | 13.1 MB |
| Art Looks | CX Watercolor | BCC Watercolor | `watercolor.aureaplugin` | 5 | 11 | 1 | 9.7 MB |
| Blurs | CX Gaussian Blur | BCC Gaussian Blur | `gaussian-blur.aureaplugin` | 14 | 4 | 0 | 72 KB |
| Blurs | CX Directional Blur | BCC Directional Blur | `directional-blur.aureaplugin` | 4 | 3 | 0 | 21 KB |
| Blurs | CX Lens Blur | BCC Lens Blur | `lens-blur.aureaplugin` | 26 | 6 | 0 | 130 KB |
| Blurs | CX Radial Blur | BCC Radial Blur | `radial-blur.aureaplugin` | 6 | 3 | 0 | 31 KB |
| Blurs | CX Tilt-Shift | BCC Tilt-Shift | `tilt-shift.aureaplugin` | 15 | 9 | 0 | 75 KB |
| Blurs | CX Unsharp Mask | BCC Unsharp Mask | `unsharp-mask.aureaplugin` | 14 | 4 | 0 | 72 KB |
| Distortion | CX Turbulence | BCC Turbulence | `turbulence.aureaplugin` | 1 | 9 | 0 | 6 KB |
| Distortion | CX Ripple | BCC Ripple | `ripple.aureaplugin` | 1 | 10 | 0 | 6 KB |
| Distortion | CX Wave | BCC Wave | `wave.aureaplugin` | 1 | 7 | 0 | 6 KB |
| Distortion | CX Bulge | BCC Bulge | `bulge.aureaplugin` | 1 | 4 | 0 | 6 KB |
| Distortion | CX Fish Eye | BCC Fish Eye | `fish-eye.aureaplugin` | 1 | 6 | 0 | 6 KB |
| Distortion | CX Prism | BCC Prism | `prism.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distortion | CX Polar Displacement | BCC Polar Displacement | `polar-displacement.aureaplugin` | 1 | 5 | 0 | 6 KB |
| Distortion | CX Displacement Map | BCC Displacement Map | `displacement-map.aureaplugin` | 1 | 9 | 0 | 6 KB |
| Transitions | CX Flash | BCC Flash | `flash.aureaplugin` | 1 | 8 | 0 | 6 KB |
| Transitions | CX Glitch Transition | BCC Glitch Transition | `glitch-transition.aureaplugin` | 1 | 9 | 0 | 7 KB |
| Transitions | CX Burnt Film | BCC Burnt Film | `burnt-film.aureaplugin` | 1 | 10 | 0 | 7 KB |
| Transitions | CX Blur Dissolve | BCC Blur Dissolve | `blur-dissolve.aureaplugin` | 28 | 5 | 0 | 144 KB |
| Transitions | CX Film Dissolve | BCC Film Dissolve | `film-dissolve.aureaplugin` | 1 | 4 | 0 | 6 KB |
| Transitions | CX Cross Zoom | BCC Cross Zoom | `cross-zoom.aureaplugin` | 9 | 6 | 0 | 47 KB |
| Transitions | CX Swish Pan | BCC Swish Pan | `swish-pan.aureaplugin` | 6 | 6 | 0 | 31 KB |
| Transitions | CX Linear Wipe | BCC Linear Wipe | `linear-wipe.aureaplugin` | 1 | 6 | 0 | 6 KB |
| Transitions | CX Radial Wipe | BCC Radial Wipe | `radial-wipe.aureaplugin` | 1 | 8 | 0 | 6 KB |
| Transitions | CX Rectangular Wipe | BCC Rectangular Wipe | `rectangular-wipe.aureaplugin` | 1 | 10 | 0 | 6 KB |
| Transitions | CX Pixel Dissolve | BCC Pixel Dissolve | `pixel-dissolve.aureaplugin` | 1 | 6 | 0 | 6 KB |

## 품질 설계 (v2)

공통 엔진은 `tools/ccfx/qlib.py`입니다.

- 반경과 무관한 다중 해상도 블러: 정확한 시그마의 가우시안 스택(13패스), 1.5~512 px 9단계 블룸 피라미드, 3패스 지수 스트릭(자릿수 분해), 3패스 방사(줌/회전) 체인(유효 4096샘플), 4패스 방향 체인, 육각/원형 보케(로즘비 분해). 큰 반경에서도 계단이나 띠가 생기지 않습니다.
- 모든 길이는 레이어 px를 `aurea_px_to_uv`로 변환합니다. 얇은 선(스크래치, 와이프 경계, 하프톤 점)은 박스 필터 커버리지로 그려 1 px 미만에서도 앨리어싱이 없습니다.
- 부드러운 그라데이션(비네트, 필름 계열)은 블루 노이즈 디더를 넣어 8비트 내보내기에서 띠가 생기지 않게 했습니다.
- 패키지 텍스처는 `tools/ccfx/assets.py`가 결정론적으로 생성합니다(외부 이미지 없음): `bluenoise_128`(void-and-cluster), `grain_1024`(염료층 3장 + 굵은 그레인), `dust_2048`(먼지, 머리카락, 스크래치, 얼룩), `paper_2048`(섬유, 얼룩, 요철, 캔버스 결), `lensdirt_2048`(렌즈 오염).
- 필름 계열: Film Process와 Bleach Bypass는 scene-linear 입력에 하이라이트 숄더와 logit 대비 커브를 적용합니다(HDR도 부드럽게 말림). Two/Three Strip은 농도(density) 공간의 염료 흡수 모델입니다. Film Damage는 플레이트 텍스처 먼지, 수명과 드리프트가 있는 해석적 스크래치, 게이트 위브, 플리커, 실제 그레인 플레이트를 씁니다.
- 아트 룩: Cartoon Look은 2D 양방향 필터 2패스 + XDoG 잉크선, Halftone은 셀 중심 샘플링과 이웃 셀 합집합 + CMYK 분해(15/75/0/45도), Pencil/Charcoal은 Mao 외(2001)의 LIC 연필 획 + 종이 요철, Watercolor는 Bousseau 외(2006)의 안료 농도 모델입니다.
- 트랜지션: 와이프는 레이어 px 부호 거리와 최소 1 px 페더, Blur Dissolve는 A/B 양쪽 가우시안 스택, Cross Zoom과 Swish Pan은 방사/방향 체인, Burnt Film은 도메인 워프 연소 전선 + 흑체 색 불씨 + 탄화 + 그을림입니다.

## Continuum과 다른 점

사실:
- Continuum 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 독자 구현입니다.
- 원본의 프리셋 브라우저, FX Editor, Mocha 트래킹/마스크, Pixel Chooser, Beat Reactor는 AUREA 플러그인 구조에서 구현할 수 없어 제외했습니다.
- Lens Flare는 절차적 요소(코어, 헤일로, 스트릭, 고스트, 무지개 링, 렌즈 오염 텍스처)로 만들었고, 원본의 실사 플레어 라이브러리는 포함하지 않았습니다.
- Light Wrap, Displacement Map의 보조 레이어와 트랜지션의 Destination은 layerImage로 받으며 컴포지션 크기로 들어온다고 가정합니다(레이어가 컴포지션과 정렬된 경우 정확).

추정(검증하지 못함):
- 기본값은 원본 문서와 일반적인 사용 감각으로 정했습니다. 원본과 다른 기본값이 있을 수 있습니다.
- 원본의 처리 비용과 비교한 속도는 측정하지 않았습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 53/53 통과 |
| glslangValidator(Vulkan) 컴파일, 에뮬레이트 헤더 | 53/53 통과 |
| 헤드리스 Chromium WebGL2(SwiftShader) 1920x1080 렌더, 1:1 크롭 육안 검토 | 53/53 렌더. 트랜지션은 Destination 연결 상태로 25~50% 지점 검토 |
| AUREA 실기기 설치와 렌더, 설치 시 256x256 1초 테스트 | 미검증 |

## 다시 빌드하기

```
python3 tools/ccfx/assets.py                 # 텍스처 생성(이미 있으면 건너뜀)
python3 tools/ccfx/build.py --suite continuum
python3 tools/ccfx/preview.py --suite continuum --dest --out /tmp/cx-preview
```

소스는 `tools/ccfx/cx_lights.py`, `cx_film.py`, `cx_blur.py`, `cx_trans.py`, 공통 엔진은 `tools/ccfx/qlib.py`입니다.
