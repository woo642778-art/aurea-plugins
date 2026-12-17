# HX 이펙트 플러그인 for AUREA (18종, Silhouette 노드 대응)

Boris FX Silhouette의 대표 합성/색 보정 노드 18종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, UI, 문서 문장은 사용하지 않았고, 이펙트 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(각 이름의 상표권은 해당 권리자에게 있습니다). 정확한 원본 이름은 표의 "대응 원본" 열에 적었습니다. Boris FX와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/BorisFX Silhouette.zip`(18개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `Boris FX Silhouette <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, 일부 이펙트는 프레임 히스토리 사용). 버전 1.0.0.
- ID: `community.hxfx.<slug>`.
- 전체 크기: 개별 파일 합계 4.6 MB. 파라미터 합계 231개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Keying | Silhouette Power Matte | Power Matte | `power-matte.aureaplugin` | 5 | 23 | 0 | 67 KB |
| Keying | Silhouette Keyer | Keyer | `keyer.aureaplugin` | 1 | 14 | 0 | 15 KB |
| Keying | Silhouette Despill | Despill | `despill.aureaplugin` | 1 | 8 | 0 | 14 KB |
| Matte | Silhouette Erode | Erode | `erode-dilate.aureaplugin` | 1 | 4 | 0 | 14 KB |
| Matte | Silhouette Matte Blur | Matte Blur | `matte-blur.aureaplugin` | 3 | 4 | 0 | 40 KB |
| Matte | Silhouette Matte Edge | Matte Edge | `matte-edge.aureaplugin` | 1 | 6 | 0 | 14 KB |
| Composite | Silhouette Light Wrap | Light Wrap | `light-wrap.aureaplugin` | 6 | 8 | 0 | 79 KB |
| Composite | Silhouette Edge Blur | Edge Blur | `edge-blur.aureaplugin` | 3 | 4 | 0 | 40 KB |
| Matte | Silhouette Composite (Matte) | Composite (Matte) | `matte-ops.aureaplugin` | 1 | 6 | 0 | 14 KB |
| Color | Silhouette Color Correct | Color Correct | `color-correct.aureaplugin` | 1 | 37 | 0 | 15 KB |
| Color | Silhouette Levels | Levels | `levels.aureaplugin` | 1 | 29 | 0 | 14 KB |
| Color | Silhouette Curves | Curves | `curves.aureaplugin` | 1 | 7 | 0 | 14 KB |
| Color | Silhouette Hue Correct | Hue Correct | `hue-correct.aureaplugin` | 1 | 28 | 0 | 14 KB |
| Filter | Silhouette Defocus | Defocus | `defocus.aureaplugin` | 28 | 8 | 0 | 366 KB |
| Filter | Silhouette Z Defocus | Z Defocus | `z-defocus.aureaplugin` | 15 | 10 | 0 | 197 KB |
| Filter | Silhouette Grain | Grain | `grain.aureaplugin` | 1 | 17 | 1 | 3.4 MB |
| Filter | Silhouette Glow | Glow | `glow.aureaplugin` | 19 | 13 | 0 | 277 KB |
| Filter | Silhouette Sharpen | Sharpen | `sharpen.aureaplugin` | 3 | 5 | 0 | 40 KB |

## 구현 요약

모듈은 `tools/ccfx/hx_key.py`(키잉/매트 9종), `hx_paint.py`(색/필터 9종)입니다.

- Silhouette Power Matte: 전경 색 샘플 최대 4개, 배경 색 샘플 최대 4개를 지각 대립 색 공간에서 비교해 확률 매트 `a = dB^p / (dF^p + dB^p)`를 만들고, 원본 영상 색을 가이드로 하는 7x7 가중 필터로 가장자리를 디테일에 맞춥니다. 클립, 초크, 블러, 감마, 가비지/홀드아웃 레이어, 오버레이 보기를 지원합니다.
- Silhouette Keyer: 휘도, 색상/채도, RGB 범위, 색차, HSV 범위의 5가지 모드와 스필 제거.
- 매트 도구: 17x17 적응 탭의 Erode/Dilate(원/사각/마름모), 알파 전용 블러, 안쪽/바깥/중앙 엣지 추출, Light Wrap, Edge Blur, 다른 레이어 매트와의 9가지 연산.
- Silhouette Color Correct: 선형광에서 노출, 색온도/틴트, 마스터와 섀도/미드/하이라이트 범위별 채도, 로그 대비, 감마, 게인, 오프셋, 틴트. 범위 경계와 부드러움을 조정하고 범위 보기로 확인합니다.
- Silhouette Defocus: 마름모 선 합성곱 3개로 만든 균일 육각형 보케(Round는 30도 돌린 육각형 2개), 회전, 종횡비, 하이라이트 증폭.
- Silhouette Z Defocus: 깊이 레이어로 픽셀마다 블러 반경을 정합니다. 초점면, 피사계 심도, 전환 폭, 근경/원경 양, 근경 번짐, 초점 맵/깊이 보기.

## 원본과 다른 점

사실:
- 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- Silhouette는 로토, 페인트, 트래킹, 노드 그래프 기반 독립 애플리케이션입니다. AUREA 이펙트로 옮길 수 있는 단일 이미지 처리 노드만 구현했습니다. 로토 스플라인, 페인트 브러시, 플래너/포인트 트래커, Mocha 연동, 스테레오, Optical Flow 기반 리타이밍, 머신러닝 기반 노드는 제외했습니다.
- Silhouette의 다중 입력 노드는 layerImage 보조 입력(가비지 매트, 배경, 깊이, 매트 레이어)으로 대신했습니다.

추정(검증하지 못함):
- Silhouette 2026.0.4의 노드 목록과 각 노드의 컨트롤 이름, 기본값, 범위는 이번 작업에서 확인하지 못했습니다. 노드 기능은 일반적인 합성 노드 지식에 근거했으므로 원본 노드와 컨트롤 구성이 다를 수 있습니다.

## 다시 빌드하기

```
python3 tools/ccfx/assets.py
python3 tools/ccfx/build.py --suite silhouette
python3 tools/ccfx/preview.py --suite silhouette --out /tmp/hx-preview --dest
```
