# ElementSupply 플러그인 for AUREA (2종, ElementSupply Co. 대응)

ElementSupply Co.의 After Effects 플러그인 Glitchify와 Polytrace의 기능을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았습니다. 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(상표권은 해당 권리자에게 있습니다). ElementSupply Co.와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/ElementSupply Co.zip`(2개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins** 그룹의 `ElementSupply Stylize` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋). 버전 1.0.0.
- ID: `community.esfx.<slug>`.
- 전체 크기: 개별 파일 합계 36 KB. 파라미터 합계 91개. 프리셋 합계 22개.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 종류 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Stylize | Glitchify | Glitchify | `esc-glitchify.aureaplugin` | 2 | 53 | 12 | shader | 16 KB |
| Stylize | Polytrace | Polytrace | `esc-polytrace.aureaplugin` | 3 | 38 | 10 | shader | 20 KB |

## 구현 요약

모듈은 `tools/ccfx/es_fx.py`입니다.

- **Glitchify**
  - 공통 제어: Glitch Amount, Speed(초당 글리치 상태 수), Oscillation(버스트 확률), Always On, Block Speed, Seed, Time Offset. 시간 슬롯마다 해시로 켜지고 꺼지는 버스트 게이트를 효과마다 다른 채널로 굴려, 효과들이 같은 박자에 몰리지 않습니다.
  - 픽셀 정렬(1패스): 정렬 방향으로 sRGB 휘도가 임계 범위(낮음/높음, 반전 가능) 안에 있는 구간을 앞뒤 최대 64단계씩 찾아, 구간에서 가장 어둡고 밝은 색 사이의 램프로 바꿉니다. 줄마다 길이와 시작 위치가 다른 구간으로 잘라, 이웃 줄끼리 끝나는 곳이 달라지는 줄무늬가 생깁니다. 방향, 길이, 역순, 버스트에서만 정렬 옵션이 있습니다.
  - 최종 패스 순서: 전체 위치/크기 튐, 롤링 트래킹 파동, 줄 찢김, 3단 크기 블록 이동(블록별 RGB 분리, 채널 교체, 반전, 데이터 블록), RGB 분리(지터 포함), 채널 크기 차이, 비트 깎기, 반전 번쩍임, 깜빡임, 스캔라인, 노이즈, 가장자리 처리(투명/늘이기/감싸기), 섞기.
  - 프리셋 12개: Default Glitch, Subtle Digital, Heavy Corruption, RGB Jitter Only, Block Shift, Pixel Sort Streaks, Horizontal Sort Melt, Tracking Error, Transition Burst, Frozen State, Broken Signal, Data Transfer.
- **Polytrace**
  - 메시: 무작위성을 준 격자 정점에 노이즈 흔들림(시간 애니메이션)을 더하고, 사용자 점 8개(개수 지정)가 가까운 정점을 끌어당겨 그 자리에 디테일을 모읍니다. 삼각 분할은 짧은 대각선(가늘고 긴 삼각형을 줄이는 Delaunay 유사 방식), 균일, 무작위 3가지입니다. 디테일 값에 따라 대비가 큰 칸은 4개로 다시 나누는 적응형 분할입니다.
  - 채우기 5가지: Average(흐린 사본에서 삼각형 안 7점 평균), Centroid(무게중심 한 점), Vertex Gradient(꼭짓점 색 보간), Solid(단색), Original(원본 유지, 선만 그릴 때).
  - 색과 면: 채도, 대비, 밝기, 면 음영(돌출 세기, 빛 각도, 면별 밝기 변화)으로 결정면 느낌을 줍니다.
  - 선과 점: 와이어프레임(두께, 색 또는 면 색 사용, 불투명도, 투명 영역 위 표시), 꼭짓점 점(크기, 색). 알파 존중, 원본 위 합성, 섞기가 있습니다.
  - 프리셋 10개: Low Poly, Large Shards, Fine Mesh, Wireframe Overlay, Neon Mesh, Crystal Facets, Smooth Gradient Polys, Breathing Mesh, Uniform Grid, Glowing Edges On Art.

## 사실, 가정, 한계

- 사실: 기능 범위는 ElementSupply Co.의 공개 제품 페이지([Glitchify](https://elementsupplyco.gumroad.com/l/esc-glitchify), [Polytrace](https://elementsupplyco.gumroad.com/l/esc-polytrace))와 리뷰 글([styleframe.ai](https://www.styleframe.ai/blog/glitchify-plugin-after-effects))을 기준으로 정리했습니다.
- 가정: 원본의 정확한 파라미터 이름, 기본값, 내부 알고리즘은 공개되어 있지 않아, 기능 설명과 공개 데모 영상에서 보이는 모습에 맞춰 이름과 범위를 직접 정했습니다.
- 한계: Polytrace 원본은 AE 마스크로 디테일 영역을 지정합니다. AUREA 셰이더 플러그인은 레이어 마스크 경로를 읽을 수 없어, 위치 파라미터 8개(사용자 점)로 대신합니다.
- 한계: 픽셀 정렬은 GPU 한 패스 안의 근사입니다. 구간의 실제 픽셀을 하나씩 다시 배치하는 정확한 정렬이 아니라, 구간 양 끝 색 사이의 램프로 바꿉니다. 그래서 구간 안의 세부 무늬는 사라집니다.
- 한계: 미리보기는 WebGL 에뮬레이션 결과이며, 기기 렌더와 세부가 다를 수 있습니다.

## 다시 빌드

```
cd tools/ccfx
python3 build.py --suite elementsupply
python3 preview.py --suite elementsupply --out /tmp/es
```
