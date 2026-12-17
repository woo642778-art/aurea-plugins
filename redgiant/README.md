# GX 이펙트 플러그인 for AUREA (72종, Red Giant 대응)

Red Giant 제품군(Magic Bullet, Trapcode, VFX Suite, Universe)의 대표 도구 72종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Maxon/Red Giant의 코드, 프리셋, 이미지 자산, UI, 문서 문장은 사용하지 않았고, 이펙트 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(각 이름의 상표권은 해당 권리자에게 있습니다). Maxon/Red Giant와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Red Giant.zip`(72개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `Red Giant <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, 일부 이펙트는 프레임 히스토리 사용). 버전 1.0.0.
- ID: `community.gxfx.<slug>`.
- 전체 크기: 개별 파일 합계 21.8 MB. 파라미터 합계 1594개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Color | Magic Bullet Colorista | Magic Bullet Colorista | `color-pro.aureaplugin` | 1 | 95 | 0 | 17 KB |
| Color | Magic Bullet Looks | Magic Bullet Looks | `looks-lab.aureaplugin` | 23 | 74 | 1 | 3.7 MB |
| Color | Magic Bullet Mojo | Magic Bullet Mojo | `mojo.aureaplugin` | 1 | 15 | 0 | 15 KB |
| Color | Magic Bullet Cosmo | Magic Bullet Cosmo | `cosmo.aureaplugin` | 3 | 18 | 0 | 41 KB |
| Color | Magic Bullet Film | Magic Bullet Film | `film-stock.aureaplugin` | 18 | 16 | 1 | 3.6 MB |
| Color | Magic Bullet Renoiser | Magic Bullet Renoiser | `grain-lab.aureaplugin` | 1 | 20 | 1 | 3.4 MB |
| Color | Magic Bullet Denoiser | Magic Bullet Denoiser | `denoise.aureaplugin` | 2 | 13 | 0 | 28 KB |
| Light | Trapcode Shine | Trapcode Shine | `shine.aureaplugin` | 5 | 26 | 0 | 76 KB |
| Light | Trapcode Starglow | Trapcode Starglow | `starglow.aureaplugin` | 26 | 53 | 0 | 384 KB |
| Generate | Trapcode 3D Stroke | Trapcode 3D Stroke | `stroke-3d.aureaplugin` | 2 | 66 | 0 | 38 KB |
| Generate | Trapcode Horizon | Trapcode Horizon | `horizon.aureaplugin` | 1 | 29 | 1 | 81 KB |
| Light | Trapcode Lux | Trapcode Lux | `lux.aureaplugin` | 1 | 19 | 0 | 17 KB |
| Generate | Trapcode Mir | Trapcode Mir | `mir.aureaplugin` | 1 | 42 | 0 | 18 KB |
| Generate | Trapcode Tao | Trapcode Tao | `tao.aureaplugin` | 2 | 40 | 0 | 34 KB |
| Particles | Trapcode Particular | Trapcode Particular | `particular.aureaplugin` | 15 | 125 | 0 | 294 KB |
| Particles | Trapcode Form | Trapcode Form | `form.aureaplugin` | 15 | 110 | 0 | 279 KB |
| Composite | Red Giant Supercomp | Red Giant Supercomp | `supercomp.aureaplugin` | 32 | 34 | 0 | 467 KB |
| Keying | Red Giant Primatte Keyer | Red Giant Primatte Keyer | `primatte-keyer.aureaplugin` | 5 | 19 | 0 | 67 KB |
| Light | Red Giant Optical Glow | Red Giant Optical Glow | `optical-glow.aureaplugin` | 19 | 14 | 0 | 278 KB |
| Distort | Red Giant Chromatic Displacement | Red Giant Chromatic Displacement | `chromatic-displacement.aureaplugin` | 1 | 13 | 0 | 15 KB |
| Light | Knoll Light Factory (Red Giant) | Knoll Light Factory (Red Giant) | `light-factory.aureaplugin` | 1 | 30 | 0 | 16 KB |
| Composite | Red Giant Shadow | Red Giant Shadow | `shadow.aureaplugin` | 15 | 12 | 0 | 196 KB |
| Composite | Red Giant Reflection | Red Giant Reflection | `reflection.aureaplugin` | 15 | 14 | 0 | 196 KB |
| Utility | Red Giant Spot Clone Tracker | Red Giant Spot Clone Tracker | `spot-clone.aureaplugin` | 3 | 19 | 0 | 41 KB |
| Utility | Red Giant King Pin Tracker | Red Giant King Pin Tracker | `king-pin.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Distort | Red Giant Lens Distortion Matcher | Red Giant Lens Distortion Matcher | `lens-distortion-matcher.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Stylize | Red Giant Universe Glitch | Red Giant Universe Glitch | `glitch.aureaplugin` | 7 | 29 | 0 | 97 KB |
| Stylize | Red Giant Universe Datamosh | Red Giant Universe Datamosh | `datamosh.aureaplugin` | 15 | 22 | 0 | 201 KB |
| Stylize | Red Giant Universe VHS | Red Giant Universe VHS | `vhs.aureaplugin` | 4 | 23 | 0 | 55 KB |
| Stylize | Red Giant Universe Retrograde | Red Giant Universe Retrograde | `retrograde.aureaplugin` | 21 | 25 | 1 | 3.7 MB |
| Stylize | Red Giant Universe Holomatrix | Red Giant Universe Holomatrix | `holomatrix.aureaplugin` | 20 | 28 | 0 | 262 KB |
| Stylize | Red Giant Universe Pixel Sort | Red Giant Universe Pixel Sort | `pixel-sort.aureaplugin` | 3 | 12 | 0 | 41 KB |
| Blur | Red Giant Universe Point Zoom | Red Giant Universe Point Zoom | `point-zoom.aureaplugin` | 11 | 9 | 0 | 145 KB |
| Light | Red Giant Universe Chromatic Glow | Red Giant Universe Chromatic Glow | `chromatic-glow.aureaplugin` | 19 | 8 | 0 | 248 KB |
| Utility | Knoll Unmult (Red Giant Universe) | Knoll Unmult (Red Giant Universe) | `unmult.aureaplugin` | 1 | 4 | 0 | 14 KB |
| Distort | Red Giant Universe Prism | Red Giant Universe Prism | `prism.aureaplugin` | 1 | 9 | 0 | 14 KB |
| Distort | Red Giant Universe Camera Shake | Red Giant Universe Camera Shake | `camera-shake.aureaplugin` | 1 | 13 | 0 | 15 KB |
| Light | Red Giant Universe Light Leaks | Red Giant Universe Light Leaks | `light-leaks.aureaplugin` | 4 | 19 | 0 | 54 KB |
| Stylize | Red Giant Universe Toonit | Red Giant Universe Toonit | `toonit.aureaplugin` | 6 | 18 | 0 | 81 KB |
| Stylize | Red Giant Universe Long Shadow | Red Giant Universe Long Shadow | `long-shadow.aureaplugin` | 17 | 9 | 0 | 223 KB |
| Transition | Red Giant Universe Swish Pan | Red Giant Universe Swish Pan | `swish-pan.aureaplugin` | 4 | 8 | 0 | 54 KB |
| Stylize | Red Giant Universe Halftone | Red Giant Universe Halftone | `halftone.aureaplugin` | 3 | 28 | 0 | 42 KB |
| Stylize | Red Giant Universe Hex Tile | Red Giant Universe Hex Tile | `hex-tile.aureaplugin` | 3 | 19 | 0 | 42 KB |
| Distort | Red Giant Universe Kaleidoscope | Red Giant Universe Kaleidoscope | `kaleidoscope.aureaplugin` | 1 | 13 | 0 | 15 KB |
| Distort | Red Giant Universe Mirror | Red Giant Universe Mirror | `mirror.aureaplugin` | 1 | 7 | 0 | 14 KB |
| Distort | Red Giant Universe Fisheye / Lens Distort | Red Giant Universe Fisheye / Lens Distort | `lens-distort.aureaplugin` | 1 | 14 | 0 | 15 KB |
| Stylize | Red Giant Universe Fluo / Edge Glow | Red Giant Universe Fluo / Edge Glow | `edge-glow.aureaplugin` | 22 | 17 | 0 | 288 KB |
| Stylize | Red Giant Universe Retro / Pixel Art | Red Giant Universe Retro / Pixel Art | `retro-pixel.aureaplugin` | 3 | 21 | 1 | 107 KB |
| Stylize | Red Giant Universe CRT | Red Giant Universe CRT | `crt.aureaplugin` | 20 | 27 | 0 | 263 KB |
| Color | Red Giant Universe Day for Night | Red Giant Universe Day for Night | `day-for-night.aureaplugin` | 3 | 17 | 0 | 41 KB |
| Generate | Red Giant Universe Star Field | Red Giant Universe Star Field | `star-field.aureaplugin` | 20 | 24 | 0 | 262 KB |
| Generate | Red Giant Universe Grid | Red Giant Universe Grid | `grid.aureaplugin` | 20 | 26 | 0 | 262 KB |
| Blur | Red Giant Universe Bilateral Blur | Red Giant Universe Bilateral Blur | `bilateral-blur.aureaplugin` | 5 | 5 | 0 | 68 KB |
| Blur | Red Giant Universe Camera Blur | Red Giant Universe Camera Blur | `camera-blur.aureaplugin` | 26 | 9 | 0 | 341 KB |
| Blur | Red Giant Universe Directional Blur | Red Giant Universe Directional Blur | `directional-blur.aureaplugin` | 5 | 5 | 0 | 66 KB |
| Blur | Red Giant Universe Radial Blur | Red Giant Universe Radial Blur | `radial-blur.aureaplugin` | 10 | 4 | 0 | 132 KB |
| Distort | Red Giant Universe Wave Warp | Red Giant Universe Wave Warp | `wave-warp.aureaplugin` | 1 | 14 | 0 | 15 KB |
| Transition | Red Giant Universe Blur Dissolve | Red Giant Universe Blur Dissolve | `blur-dissolve.aureaplugin` | 15 | 8 | 0 | 208 KB |
| Transition | Red Giant Universe Flash Dissolve | Red Giant Universe Flash Dissolve | `flash-dissolve.aureaplugin` | 20 | 11 | 0 | 263 KB |
| Transition | Red Giant Universe Glow Dissolve | Red Giant Universe Glow Dissolve | `glow-dissolve.aureaplugin` | 20 | 11 | 0 | 262 KB |
| Transition | Red Giant Universe Glitch Transition | Red Giant Universe Glitch Transition | `glitch-transition.aureaplugin` | 7 | 20 | 0 | 98 KB |
| Transition | Red Giant Universe VHS Transition | Red Giant Universe VHS Transition | `vhs-transition.aureaplugin` | 1 | 9 | 0 | 15 KB |
| Transition | Red Giant Universe Clock Wipe | Red Giant Universe Clock Wipe | `clock-wipe.aureaplugin` | 1 | 12 | 0 | 15 KB |
| Transition | Red Giant Universe Shape Wipe | Red Giant Universe Shape Wipe | `shape-wipe.aureaplugin` | 1 | 22 | 0 | 16 KB |
| Transition | Red Giant Universe Zoom Transition | Red Giant Universe Zoom Transition | `zoom-transition.aureaplugin` | 5 | 10 | 0 | 69 KB |
| Transition | Red Giant Universe Spin Transition | Red Giant Universe Spin Transition | `spin-transition.aureaplugin` | 5 | 9 | 0 | 69 KB |
| Transition | Red Giant Universe Mosaic Transition | Red Giant Universe Mosaic Transition | `mosaic-transition.aureaplugin` | 28 | 8 | 0 | 386 KB |
| Transition | Red Giant Universe Light Leaks Transition | Red Giant Universe Light Leaks Transition | `light-leaks-transition.aureaplugin` | 4 | 14 | 0 | 55 KB |
| Transition | Red Giant Universe Prism Transition | Red Giant Universe Prism Transition | `prism-transition.aureaplugin` | 1 | 10 | 0 | 15 KB |
| Transition | Red Giant Universe Ripple Transition | Red Giant Universe Ripple Transition | `ripple-transition.aureaplugin` | 1 | 10 | 0 | 15 KB |
| Transition | Red Giant Universe Lens Distort Transition | Red Giant Universe Lens Distort Transition | `lens-transition.aureaplugin` | 1 | 9 | 0 | 15 KB |
| Transition | Red Giant Universe Stripe Wipe | Red Giant Universe Stripe Wipe | `stripe-wipe.aureaplugin` | 1 | 13 | 0 | 15 KB |

## 구현 요약

공통부는 `tools/ccfx/gx_common.py`, 모듈은 `gx_mb.py`(Magic Bullet 7), `gx_tc.py`(Trapcode 7), `gx_part.py`(Particular, Form), `gx_vfx.py`(VFX Suite 10), `gx_uni.py`(Universe 15, v2), `gx_uni2.py`(Universe 스타일/왜곡/블러/생성기 16), `gx_unit.py`(Universe 트랜지션 15), `gx_jpeg.py`(8x8 DCT 코덱 엔진)입니다.

- Magic Bullet: ACEScct 로그 공간의 3-way 휠, 8벡터 보조 보정, 커브, 피부톤 보호 등 Colorista형 파이프라인. Looks는 렌즈/카메라/필름/후반 단계 도구 체인. Film은 필름 스톡 표와 할레이션, 실측 그레인 플레이트.
- Trapcode: Shine과 Starglow는 다방향 줌/선 블러 체인, 3D Stroke는 경로 테이퍼와 반복 복제, Mir와 Tao는 레이마칭 지형/튜브, Horizon은 360 배경 투영.
- Particular / Form: 컴퓨트 셰이더 없이 동작하는 무상태 입자 엔진(15패스). 최대 16384개 입자를 위치 패스에서 닫힌 형태 물리(중력, 공기 저항과 바람 종단 속도, 바닥 충돌의 반발/마찰/정지/소멸, 회전, 난류 fbm, 구형 필드)로 계산합니다. 64개 묶음 256개의 경계 상자, 1/32 거친 타일, 1/8 타일 마스크의 3단계 선별로 그릴 입자만 고르고, 8가지 입자 모양, 방향광 구 셰이딩(확산, 반사광), 셔터 각도/위상 기반 해석적 모션 블러, 가까운 입자가 위에 오는 깊이 가중 합성, 글로우, 꼬리, 블렌드 모드로 그립니다.
- VFX Suite: 32패스 Supercomp(빛 감쌈, 엣지 블러, 대기, 글로우), 지배 채널 회전 방식의 Primatte형 키어, 9단계 피라미드 Optical Glow, 호모그래피 King Pin, 플레어 10종 Light Factory.
- Universe v2(15종): Glitch와 Datamosh는 실제 8x8 DCT 압축(ITU T.81 Annex K 양자화 표, 4:2:0, 계수 영역 블록 손상)을 거칩니다. Datamosh는 광학 흐름으로 이전 출력의 매크로블록을 움직여 번지게 합니다. Pixel Sort는 구간 끝을 이분 탐색으로 찾고 32개 순위 표본을 보간합니다. Long Shadow는 13개 배가 패스로 최대 8191 px까지 빈틈 없이 늘립니다.
- Universe 추가 16종: Halftone(면적 정확 망점 표, 이웃 망점 병합, CMYK/RGB/모노/컬러 도트, 6가지 모양), Hex Tile(육각/사각/삼각/벽돌/보로노이, 베벨 조명), Kaleidoscope(방사형, 닫힌 형태 삼각 3거울, 4/8거울), Mirror, Lens Distort(다항식, 어안 4종, 디피시, 분광 색수차), Edge Glow, Retro Pixel(OKLab 최근접 두 색 사이 Bayer/블루노이즈 디더), CRT(밝기에 따라 굵어지는 빔 주사선, 그릴/섀도/슬롯 마스크), Day for Night(암소시 Purkinje 휘도), Star Field, Grid(박스 필터 선으로 무아레 없음), Bilateral Blur, Camera Blur(육각/원형 보케), Directional Blur, Radial Blur, Wave Warp.
- Universe 트랜지션 15종: Blur/Flash/Glow Dissolve, Glitch(블록 전환과 DCT), VHS(세로 롤과 프레임 바), Clock Wipe, Shape Wipe(정확한 게이지 함수 7종, 격자 시차), Zoom, Spin, Mosaic(가우시안 스택 2개), Light Leaks, Prism, Ripple, Lens, Stripe Wipe. 모두 Transition Completion(0~100)과 Incoming Layer를 씁니다.

## 원본과 다른 점

사실:
- 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- 제외: Echospace, Sound Keys(오디오 분석과 레이어 복제가 필요), PluralEyes, Trapcode Particular의 Designer 창과 OBJ/스프라이트 시퀀스 입자, 3D 카메라/조명 레이어 연동, Magic Bullet Looks의 별도 UI, Universe의 텍스트 도구와 일부 트랜지션, 트래킹이 필요한 기능(Spot Clone과 King Pin은 수동 점 지정으로만 동작).
- 입자 수는 이펙트당 최대 16384개입니다(아주 작은 미리보기 해상도에서는 위치 텍스처 높이에 맞춰 줄어듭니다). 원본의 수십만 개와 다릅니다. 입자 상태를 프레임 사이에 저장하지 않으므로 바닥 충돌은 해석적 경로 위에서만 계산하며(난류는 충돌 후 더해짐), 임의 레이어 형상과의 충돌, 입자 간 상호작용, 보조 방출기의 연쇄는 생략했습니다. Normal 모드 깊이 정렬은 가중 근사(OIT)입니다.
- Datamosh는 이전 프레임 출력(히스토리) 또는 지정한 이전 프레임 레이어를 기준으로, 광학 흐름과 매크로블록 보상으로 근사합니다. 실제 코덱의 GOP/키프레임 구조를 재현하지는 않습니다.

추정(검증하지 못함):
- 컨트롤 이름, 기본값, 범위는 제품 지식에 근거해 구성했습니다. 이번 작업에서 Maxon 문서를 직접 읽지 못했으므로 일부 항목의 이름, 범위, 단위가 원본과 다를 수 있습니다.
- Universe 이펙트 목록은 버전마다 바뀝니다. 2026.5.1에 포함된 정확한 목록은 확인하지 못했습니다.

## 다시 빌드하기

```
python3 tools/ccfx/assets.py
python3 tools/ccfx/build.py --suite redgiant
python3 tools/ccfx/preview.py --suite redgiant --out /tmp/gx-preview
```
