# CX 이펙트 플러그인 for AUREA (53종, Continuum 대응, v3)

Boris FX Continuum의 주요 필터 53종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI, 문서 문장은 사용하지 않았고, 이펙트 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(각 이름의 상표권은 해당 권리자에게 있습니다). 정확한 원본 이름은 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

v3는 원본 문서의 컨트롤 이름, 순서, 메뉴 항목을 인터페이스 사실로만 참고해 파라미터 구성을 원본에 맞추고(53종 합계 1713개), 렌더 코어를 다시 만든 버전입니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/BorisFX Continuum.zip`(53개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `BCC <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, 텍스처 파라미터 저장소, 프레임 히스토리 사용). 버전 3.0.0. 252슬롯을 넘는 이펙트는 파라미터를 텍스처로 저장합니다.
- ID: `community.cxfx.<slug>`(v1, v2와 같음). 파라미터 ID가 바뀌었으므로 이전 버전으로 만든 프로젝트의 값은 초기화됩니다.
- 그룹 스위치(예: `Grain On`, `Borders On`)를 끄면 그 그룹의 하위 컨트롤이 숨겨집니다. 이펙트마다 프리셋 3~5개가 들어 있습니다.
- 길이 파라미터는 레이어 px 단위입니다. 축소 프리뷰와 최종 내보내기 결과가 같습니다.
- 트랜지션 11종: `Animation`을 `Manual`로 두고 `Percent Done`을 키프레임으로 움직이거나, `Auto`로 두고 시작 시간과 길이(레이어 초)를 지정합니다. `Layer to Reveal`에 다음 클립을 연결합니다. 연결하지 않으면 B가 투명이 되어 트랜지션 아웃으로 동작합니다.
- 전체 크기: 개별 파일 합계 66.1 MB. 필름, 그레인, 그런지, 스케치 계열은 패키지 텍스처를 포함해 파일이 큽니다.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Lights | BCC+ Glow | BCC+ Glow | `glow.aureaplugin` | 18 | 25 | 0 | 205 KB |
| Lights | BCC Glow Alpha Edges | BCC Glow Alpha Edges | `glow-alpha-edge.aureaplugin` | 17 | 6 | 0 | 194 KB |
| Lights | BCC Glint | BCC Glint | `glint.aureaplugin` | 30 | 18 | 0 | 348 KB |
| Lights | BCC Glare | BCC Glare | `glare.aureaplugin` | 30 | 24 | 0 | 349 KB |
| Lights | BCC Light Leaks | BCC Light Leaks | `light-leaks.aureaplugin` | 18 | 115 | 0 | 209 KB |
| Lights | BCC+ Light Wrap | BCC+ Light Wrap | `light-wrap.aureaplugin` | 15 | 9 | 0 | 172 KB |
| Lights | BCC Lens Flare | BCC Lens Flare | `lens-flare.aureaplugin` | 1 | 90 | 0 | 16 KB |
| Lights | BCC Lightning | BCC Lightning | `lightning.aureaplugin` | 1 | 43 | 0 | 16 KB |
| Lights | BCC Laser Beam | BCC Laser Beam | `laser-beam.aureaplugin` | 1 | 49 | 0 | 14 KB |
| Lights | BCC Rays Streaky | BCC Rays Streaky | `rays-streaky.aureaplugin` | 5 | 37 | 0 | 64 KB |
| Lights | BCC Rays Puffy | BCC Rays Puffy | `rays-puffy.aureaplugin` | 5 | 40 | 0 | 64 KB |
| Lights | BCC Rays Ring | BCC Rays Ring | `rays-ring.aureaplugin` | 5 | 43 | 0 | 64 KB |
| Lights | BCC Rays Corona | BCC Rays Corona | `rays-corona.aureaplugin` | 5 | 40 | 0 | 64 KB |
| Film Style | BCC Film Damage | BCC Film Damage | `film-damage.aureaplugin` | 1 | 52 | 3 | 4.6 MB |
| Film Style | BCC Film Glow | BCC Film Glow | `film-glow.aureaplugin` | 18 | 32 | 1 | 270 KB |
| Film Style | BCC Film Grain | BCC Film Grain | `film-grain.aureaplugin` | 1 | 14 | 1 | 3.4 MB |
| Film Style | BCC Film Process | BCC Film Process | `film-process.aureaplugin` | 15 | 28 | 1 | 236 KB |
| Film Style | BCC Bleach Bypass | BCC Bleach Bypass | `bleach-bypass.aureaplugin` | 1 | 5 | 1 | 78 KB |
| Film Style | BCC Two Strip | BCC Two Strip | `two-strip-color.aureaplugin` | 1 | 20 | 1 | 3.4 MB |
| Film Style | BCC Three Strip | BCC Three Strip | `three-strip-color.aureaplugin` | 11 | 19 | 0 | 126 KB |
| Film Style | BCC Damaged TV | BCC Damaged TV | `damaged-tv.aureaplugin` | 1 | 33 | 1 | 79 KB |
| Film Style | BCC Vignette | BCC Vignette | `vignette.aureaplugin` | 13 | 14 | 1 | 213 KB |
| Film Style | BCC Grunge | BCC Grunge | `grunge.aureaplugin` | 11 | 97 | 3 | 14.3 MB |
| Art Looks | BCC Cartoon Look | BCC Cartoon Look | `cartoon-look.aureaplugin` | 6 | 33 | 0 | 72 KB |
| Art Looks | BCC Halftone | BCC Halftone | `halftone.aureaplugin` | 3 | 33 | 0 | 37 KB |
| Art Looks | BCC Pencil Sketch | BCC Pencil Sketch | `pencil-sketch.aureaplugin` | 8 | 40 | 2 | 13.2 MB |
| Art Looks | BCC Charcoal Sketch | BCC Charcoal Sketch | `charcoal-sketch.aureaplugin` | 8 | 20 | 2 | 13.2 MB |
| Art Looks | BCC Watercolor | BCC Watercolor | `watercolor.aureaplugin` | 8 | 26 | 1 | 9.8 MB |
| Blurs | BCC Gaussian Blur | BCC Gaussian Blur | `gaussian-blur.aureaplugin` | 14 | 15 | 0 | 162 KB |
| Blurs | BCC Directional Blur | BCC Directional Blur | `directional-blur.aureaplugin` | 9 | 13 | 0 | 104 KB |
| Blurs | BCC Lens Blur | BCC Lens Blur | `lens-blur.aureaplugin` | 4 | 22 | 0 | 50 KB |
| Blurs | BCC Radial Blur | BCC Radial Blur | `radial-blur.aureaplugin` | 7 | 10 | 0 | 82 KB |
| Blurs | BCC Tilt-Shift | BCC Tilt-Shift | `tilt-shift.aureaplugin` | 15 | 15 | 0 | 171 KB |
| Blurs | BCC Unsharp Mask | BCC Unsharp Mask | `unsharp-mask.aureaplugin` | 14 | 10 | 0 | 162 KB |
| Distortion | BCC Turbulence | BCC Turbulence | `turbulence.aureaplugin` | 1 | 47 | 0 | 15 KB |
| Distortion | BCC Ripple | BCC Ripple | `ripple.aureaplugin` | 1 | 41 | 0 | 14 KB |
| Distortion | BCC Wave | BCC Wave | `wave.aureaplugin` | 1 | 49 | 0 | 14 KB |
| Distortion | BCC Bulge | BCC Bulge | `bulge.aureaplugin` | 1 | 29 | 0 | 14 KB |
| Distortion | BCC Fish Eye | BCC Fish Eye | `fish-eye.aureaplugin` | 1 | 10 | 0 | 13 KB |
| Distortion | BCC Prism | BCC Prism | `prism.aureaplugin` | 1 | 11 | 0 | 13 KB |
| Distortion | BCC Polar Displacement | BCC Polar Displacement | `polar-displacement.aureaplugin` | 1 | 40 | 0 | 14 KB |
| Distortion | BCC Displacement Map | BCC Displacement Map | `displacement-map.aureaplugin` | 1 | 39 | 0 | 14 KB |
| Transitions | BCC Flash | BCC Flash | `flash.aureaplugin` | 1 | 29 | 0 | 14 KB |
| Transitions | BCC Glitch Transition | BCC Glitch Transition | `glitch-transition.aureaplugin` | 1 | 36 | 0 | 14 KB |
| Transitions | BCC Burnt Film | BCC Burnt Film | `burnt-film.aureaplugin` | 1 | 24 | 0 | 14 KB |
| Transitions | BCC Blur Dissolve | BCC Blur Dissolve | `blur-dissolve.aureaplugin` | 28 | 25 | 0 | 332 KB |
| Transitions | BCC Film Dissolve | BCC Film Dissolve | `film-dissolve.aureaplugin` | 1 | 16 | 0 | 13 KB |
| Transitions | BCC Cross Zoom | BCC Cross Zoom | `cross-zoom.aureaplugin` | 9 | 22 | 0 | 107 KB |
| Transitions | BCC Swish Pan | BCC Swish Pan | `swish-pan.aureaplugin` | 8 | 27 | 0 | 95 KB |
| Transitions | BCC Linear Wipe | BCC Linear Wipe | `linear-wipe.aureaplugin` | 1 | 49 | 0 | 14 KB |
| Transitions | BCC Radial Wipe | BCC Radial Wipe | `radial-wipe.aureaplugin` | 1 | 54 | 0 | 14 KB |
| Transitions | BCC Rectangular Wipe | BCC Rectangular Wipe | `rectangular-wipe.aureaplugin` | 1 | 58 | 0 | 15 KB |
| Transitions | BCC Pixel Dissolve | BCC Pixel Dissolve | `pixel-dissolve.aureaplugin` | 1 | 17 | 0 | 13 KB |

## v3 변경점

공통 엔진은 `tools/ccfx/qlib.py`, `prolib.py`, CX 공통부는 `tools/ccfx/cx_common.py`입니다.

- 공통 컨트롤: Continuum 적용 모드 32종(`Apply Mode`, `Apply Mix`), `Mix with Original`, 색 보정 그룹(Hue, Saturation, Brightness, Contrast, Gamma, Temperature, Cyan/Magenta, Red, Green, Blue).
- Lights: 9단계 피라미드 글로우와 매트 그룹, 8x8 블록당 피크 하나를 고르는 스타 스프라이트(Glint, Glare), 생성기 4개의 Light Leaks, 요소 10종의 Lens Flare, 6가지 유형과 2단계 갈래의 Lightning, 3D 카메라를 쓰는 Laser Beam, Light From 11채널과 Look 프리셋의 Rays 4종.
- Film Style: 그룹별 On 스위치를 둔 Film Damage, RGB 독립 글로우와 매트 레이어의 Film Glow, 렌즈 미스팅과 3단 틴팅의 Film Process, 농도 기반 Two/Three Strip, 신호 체인 방식의 Damaged TV, 20개 그룹의 Grunge.
- Art Looks: 일반화 Kuwahara(8섹터 가우시안) 추상화, 가장자리 전용 XDoG 선과 형태학 연산(굵게, 수축/팽창, 메디안), LIC 흑연 획, 라인 매트, 이전 프레임과의 시간 평활화, 잉크별 색과 각도의 Halftone.
- Blurs: 블러 임계값과 최대 편차(가장자리 보존), 채널 선택, 불투명 소스. Lens Blur는 160샘플 골든앵글 산란 수집 방식으로 바꿔 깊이 레이어 또는 소스 휘도에 따른 가변 착란원, 원형 또는 3~16각 조리개, 하이라이트 모드 4종을 지원합니다.
- Distortion: 그리드 보기, 워프 법선 기반 조명, 색 분리, 가장자리 모드 4종, 포인트 핀 2개와 가장자리 핀. Turbulence는 변조 도형 9종, Wave는 파동 3개, Displacement Map과 Polar Displacement는 맵 처리와 블록 손상 글리치를 갖습니다.
- Transitions: Auto/Manual 애니메이션, Ease In/Out, 반전. 와이프 3종은 3중 테두리와 마스터 그룹, 가장자리 패턴, 영향 맵, 배경 모드, 매트 출력을 공유합니다.

## Continuum과 다른 점

사실:
- Continuum 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- Mocha 트래킹/마스크, Pixel Chooser, FX Browser, Beat Reactor, ML 기반 깊이/매트 기능은 AUREA 플러그인 구조에서 구현할 수 없어 제외했습니다.
- Lens Flare는 절차적 요소로 만들었고 원본의 실사 플레어 라이브러리와 렌즈 오염 이미지는 포함하지 않았습니다.
- 보조 레이어(Light Wrap 배경, 매트, 맵, Layer to Reveal 등)는 layerImage로 받으며 컴포지션 크기로 들어온다고 가정합니다.
- Tilt-Shift, Fish Eye, Pixel Dissolve, Film Dissolve, Rays Corona는 원본 문서 페이지를 찾지 못해(404) 컨트롤 구성을 직접 설계했습니다.

추정(검증하지 못함):
- 적용 모드 중 Scale Screen, Boost 계열, Transparency/Opacity의 수식, `Mix with Original`의 방향(0 = 효과 전체).
- Glow 매트 채널 목록, Glint의 `Background Map Layer`를 글린트 소스로 쓰는 해석, Light Leaks 도형 옵션, Lens Flare 요소별 파라미터, Lightning 유형별 기하와 장애물(픽셀 마스크), Laser의 `Target Layer Map`이 빔을 가리는 동작, Rays의 Look 프리셋 값과 색 프리셋, Glare 링 방식.
- Two Strip의 `Color 3 and 4 Layers On`은 생략, Halftone 색 구성 목록(Black and White, RGB, CMY, CMYK), Grunge 텍스처 유형과 오브 옵션, Grunge 블러/글로우 최대 32 px(패스 입력 수 제한), Damaged TV `Control Type` 목록.
- `Temporal Smoothing`은 이전 결과와 차이가 작은 곳만 섞는 방식으로 구현했습니다. `Soften Max Deviation`은 Kuwahara 섹터 분산 가중으로 대응시켰습니다.
- Gaussian Blur `Quality`와 블러 디졸브/스위시 팬의 `Blur Quality`는 모두 정확한 가우시안으로 처리되어 화면 차이가 없습니다. Directional Blur의 `Thin`은 가우시안 프로파일, `Displace Pixels`는 한쪽 방향 번짐으로 해석했습니다.
- Lens Blur의 ML 깊이 옵션은 Z 레이어와 소스 휘도로 대체했습니다. Displacement Map 보간 옵션 중 Triangle과 Gaussian은 쌍선형, 나머지는 선명한 리샘플러로 처리합니다.
- 트랜지션 `Auto`는 호스트가 전환 구간을 전달하지 않으므로 시작 시간과 길이 파라미터로 대신합니다. Radial Wipe는 원형 아이리스를 기본으로 하고 시계 방향 와이프를 옵션으로 두었습니다. Glitch Transition의 트리거, 간격, 지속 시간 의미와 테두리 `Balance` 의미는 추정입니다.
- 기본값은 원본 문서와 일반적인 사용 감각으로 정했습니다. 원본과 다른 기본값이 있을 수 있습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 53/53 통과 |
| glslangValidator(Vulkan) 컴파일, 에뮬레이트 헤더 | 53/53 통과 |
| 헤드리스 Chromium WebGL2(SwiftShader) 1920x1080 렌더, 육안 검토 | 53/53 렌더. 트랜지션은 Layer to Reveal 연결 상태로 50% 지점 검토 |
| AUREA 실기기 설치와 렌더 | 미검증(시험 플러그인 1개만 설치됨) |

## 다시 빌드하기

```
python3 tools/ccfx/assets.py                 # 텍스처 생성(이미 있으면 건너뜀)
python3 tools/ccfx/build.py --suite continuum
python3 tools/ccfx/preview.py --suite continuum --dest --out /tmp/cx-preview
```

소스는 `tools/ccfx/cx_lights.py`, `cx_film.py`, `cx_blur.py`, `cx_trans.py`, CX 공통부는 `cx_common.py`, 공통 엔진은 `qlib.py`와 `prolib.py`입니다.
