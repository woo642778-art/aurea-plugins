# GX 이펙트 플러그인 for AUREA (41종, Red Giant 대응)

Red Giant 제품군(Magic Bullet, Trapcode, VFX Suite, Universe)의 대표 도구 41종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Maxon/Red Giant의 코드, 프리셋, 이미지 자산, UI, 문서 문장은 사용하지 않았고, 이름에도 상표를 쓰지 않았습니다(`GX` 접두어). 대응 원본은 표의 "대응 원본" 열에만 적었습니다. Maxon/Red Giant와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/gx-all.zip`(41개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `GX <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, 일부 이펙트는 프레임 히스토리 사용). 버전 1.0.0.
- ID: `community.gxfx.<slug>`.
- 전체 크기: 개별 파일 합계 16.8 MB. 파라미터 합계 1055개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Color | GX Color Pro | Magic Bullet Colorista | `color-pro.aureaplugin` | 1 | 95 | 0 | 17 KB |
| Color | GX Looks Lab | Magic Bullet Looks | `looks-lab.aureaplugin` | 23 | 74 | 1 | 3.7 MB |
| Color | GX Mojo | Magic Bullet Mojo | `mojo.aureaplugin` | 1 | 15 | 0 | 15 KB |
| Color | GX Cosmo | Magic Bullet Cosmo | `cosmo.aureaplugin` | 3 | 18 | 0 | 41 KB |
| Color | GX Film Stock | Magic Bullet Film | `film-stock.aureaplugin` | 18 | 16 | 1 | 3.6 MB |
| Color | GX Grain Lab | Magic Bullet Renoiser | `grain-lab.aureaplugin` | 1 | 20 | 1 | 3.4 MB |
| Color | GX Denoise | Magic Bullet Denoiser | `denoise.aureaplugin` | 2 | 13 | 0 | 28 KB |
| Light | GX Shine | Trapcode Shine | `shine.aureaplugin` | 5 | 26 | 0 | 76 KB |
| Light | GX Starglow | Trapcode Starglow | `starglow.aureaplugin` | 26 | 53 | 0 | 384 KB |
| Generate | GX 3D Stroke | Trapcode 3D Stroke | `stroke-3d.aureaplugin` | 2 | 66 | 0 | 38 KB |
| Generate | GX Horizon | Trapcode Horizon | `horizon.aureaplugin` | 1 | 29 | 1 | 81 KB |
| Light | GX Lux | Trapcode Lux | `lux.aureaplugin` | 1 | 19 | 0 | 17 KB |
| Generate | GX Mir | Trapcode Mir | `mir.aureaplugin` | 1 | 42 | 0 | 18 KB |
| Generate | GX Tao | Trapcode Tao | `tao.aureaplugin` | 2 | 40 | 0 | 34 KB |
| Particles | GX Particular | Trapcode Particular | `particular.aureaplugin` | 4 | 105 | 0 | 77 KB |
| Particles | GX Form | Trapcode Form | `form.aureaplugin` | 4 | 97 | 0 | 76 KB |
| Composite | GX Supercomp | Red Giant Supercomp | `supercomp.aureaplugin` | 32 | 34 | 0 | 467 KB |
| Keying | GX Primatte Keyer | Red Giant Primatte Keyer | `primatte-keyer.aureaplugin` | 5 | 19 | 0 | 67 KB |
| Light | GX Optical Glow | Red Giant Optical Glow | `optical-glow.aureaplugin` | 19 | 14 | 0 | 278 KB |
| Distort | GX Chromatic Displacement | Red Giant Chromatic Displacement | `chromatic-displacement.aureaplugin` | 1 | 13 | 0 | 15 KB |
| Light | GX Light Factory | Knoll Light Factory (Red Giant) | `light-factory.aureaplugin` | 1 | 30 | 0 | 16 KB |
| Composite | GX Shadow | Red Giant Shadow | `shadow.aureaplugin` | 15 | 12 | 0 | 196 KB |
| Composite | GX Reflection | Red Giant Reflection | `reflection.aureaplugin` | 15 | 14 | 0 | 196 KB |
| Utility | GX Spot Clone | Red Giant Spot Clone Tracker | `spot-clone.aureaplugin` | 3 | 19 | 0 | 41 KB |
| Utility | GX King Pin | Red Giant King Pin Tracker | `king-pin.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Distort | GX Lens Distortion Matcher | Red Giant Lens Distortion Matcher | `lens-distortion-matcher.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Stylize | GX Glitch | Red Giant Universe Glitch | `glitch.aureaplugin` | 1 | 18 | 0 | 15 KB |
| Stylize | GX Datamosh | Red Giant Universe Datamosh | `datamosh.aureaplugin` | 1 | 9 | 0 | 14 KB |
| Stylize | GX VHS | Red Giant Universe VHS | `vhs.aureaplugin` | 1 | 14 | 0 | 15 KB |
| Stylize | GX Retrograde | Red Giant Universe Retrograde | `retrograde.aureaplugin` | 3 | 16 | 1 | 3.4 MB |
| Stylize | GX Holomatrix | Red Giant Universe Holomatrix | `holomatrix.aureaplugin` | 1 | 17 | 0 | 14 KB |
| Stylize | GX Pixel Sort | Red Giant Universe Pixel Sort | `pixel-sort.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Blur | GX Point Zoom | Red Giant Universe Point Zoom | `point-zoom.aureaplugin` | 5 | 8 | 0 | 66 KB |
| Light | GX Chromatic Glow | Red Giant Universe Chromatic Glow | `chromatic-glow.aureaplugin` | 19 | 8 | 0 | 248 KB |
| Utility | GX Unmult | Knoll Unmult (Red Giant Universe) | `unmult.aureaplugin` | 1 | 4 | 0 | 14 KB |
| Distort | GX Prism | Red Giant Universe Prism | `prism.aureaplugin` | 1 | 7 | 0 | 14 KB |
| Distort | GX Camera Shake | Red Giant Universe Camera Shake | `camera-shake.aureaplugin` | 1 | 10 | 0 | 14 KB |
| Light | GX Light Leaks | Red Giant Universe Light Leaks | `light-leaks.aureaplugin` | 1 | 13 | 0 | 14 KB |
| Stylize | GX Toonit | Red Giant Universe Toonit | `toonit.aureaplugin` | 3 | 11 | 0 | 41 KB |
| Stylize | GX Long Shadow | Red Giant Universe Long Shadow | `long-shadow.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Transition | GX Swish Pan | Red Giant Universe Swish Pan | `swish-pan.aureaplugin` | 1 | 5 | 0 | 14 KB |

## 구현 요약

공통부는 `tools/ccfx/gx_common.py`, 모듈은 `gx_mb.py`(Magic Bullet 7), `gx_tc.py`(Trapcode 7), `gx_part.py`(Particular, Form), `gx_vfx.py`(VFX Suite 10), `gx_uni.py`(Universe 15)입니다.

- Magic Bullet: ACEScct 로그 공간의 3-way 휠, 8벡터 보조 보정, 커브, 피부톤 보호 등 Colorista형 파이프라인. Looks는 렌즈/카메라/필름/후반 단계 도구 체인. Film은 필름 스톡 표와 할레이션, 실측 그레인 플레이트.
- Trapcode: Shine과 Starglow는 다방향 줌/선 블러 체인, 3D Stroke는 경로 테이퍼와 반복 복제, Mir와 Tao는 레이마칭 지형/튜브, Horizon은 360 배경 투영.
- Particular / Form: 컴퓨트 셰이더 없이 동작하는 무상태 입자 엔진. 4096개 입자를 위치 패스에서 닫힌 형태 물리(중력, 공기 저항과 바람 종단 속도, 회전, 난류 fbm, 구형 필드)로 계산하고, 1/8 해상도 타일 마스크로 그릴 입자만 골라 8가지 입자 모양, 글로우, 꼬리, 블렌드 모드로 그립니다.
- VFX Suite: 32패스 Supercomp(빛 감쌈, 엣지 블러, 대기, 글로우), 지배 채널 회전 방식의 Primatte형 키어, 9단계 피라미드 Optical Glow, 호모그래피 King Pin, 플레어 10종 Light Factory.
- Universe: 글리치, 데이터모시(히스토리), VHS, 픽셀 정렬, 툰, 롱 섀도 등 스타일/트랜지션 15종.

## 원본과 다른 점

사실:
- 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- 제외: Echospace, Sound Keys(오디오 분석과 레이어 복제가 필요), PluralEyes, Trapcode Particular의 Designer 창과 OBJ/스프라이트 시퀀스 입자, 3D 카메라/조명 레이어 연동, Magic Bullet Looks의 별도 UI, Universe의 텍스트/트랜지션 대부분, 트래킹이 필요한 기능(Spot Clone과 King Pin은 수동 점 지정으로만 동작).
- 입자 수는 이펙트당 최대 4096개입니다. 원본의 수십만 개와 다릅니다. 입자 상태를 프레임 사이에 저장하지 않으므로 충돌(Bounce), 입자 간 상호작용, 보조 방출기의 연쇄는 근사하거나 생략했습니다.
- Datamosh는 이전 프레임 출력(히스토리)을 기준으로 근사합니다. 원본처럼 코덱 키프레임 구조를 쓰지 않습니다.

추정(검증하지 못함):
- 컨트롤 이름, 기본값, 범위는 제품 지식에 근거해 구성했습니다. 이번 작업에서 Maxon 문서를 직접 읽지 못했으므로 일부 항목의 이름, 범위, 단위가 원본과 다를 수 있습니다.
- Universe 이펙트 목록은 버전마다 바뀝니다. 2026.5.1에 포함된 정확한 목록은 확인하지 못했습니다.

## 다시 빌드하기

```
python3 tools/ccfx/assets.py
python3 tools/ccfx/build.py --suite redgiant
python3 tools/ccfx/preview.py --suite redgiant --out /tmp/gx-preview
```
