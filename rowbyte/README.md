# Rowbyte 플러그인 for AUREA (15종, Rowbyte 대응)

Rowbyte의 After Effects 플러그인 Plexus, Aura, Stipple, Fast Bokeh, Buena Depth Cue(Depth, Atmosphere, Rack Focus, Camera Mapper, Falloff Lighting, Flipside), TVDistortion(Data Glitch, Bad TV, TVPixel, Dot Pixels, Separate RGB)의 기능을 AUREA 플러그인(GLSL 다중 패스 셰이더)으로 독자 구현했습니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 쓰지 않았습니다. 이펙트 이름은 After Effects에 표시되는 원본 이름과 같게 붙였고, AUREA 검색도 원본 이름으로 됩니다(상표권은 해당 권리자에게 있습니다). Rowbyte와 관련이 없고 승인받지도 않았습니다.

![preview](preview.jpg)

## 설치

1. `dist/`에 있는 개별 `.aureaplugin` 파일이나 `dist/Rowbyte Plugins Bundle.zip`(15개 묶음, 압축을 풀어서 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 설치한 이펙트는 **Plugins** 그룹 아래 `Rowbyte Generate`, `Rowbyte Stylize`, `Rowbyte Blur & Sharpen`, `Rowbyte Buena Depth Cue`에 나타납니다.

- 형식: 포맷 3.2(`visible_if`, 레이어 입력, 그라디언트 파라미터, 프리셋). 버전 1.0.0.
- ID: `community.rbfx.<slug>`.
- 크기: 개별 파일 합계 291 KB. 파라미터는 모두 395개, 프리셋은 모두 120개입니다.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Generate | Plexus | Plexus | `plexus.aureaplugin` | 1 | 40 | 11 | 9 KB |
| Generate | Aura | Aura | `aura.aureaplugin` | 1 | 43 | 12 | 9 KB |
| Stylize | Stipple | Stipple | `stipple.aureaplugin` | 3 | 29 | 11 | 19 KB |
| Blur & Sharpen | Fast Bokeh | Fast Bokeh | `fast-bokeh.aureaplugin` | 11 | 52 | 14 | 83 KB |
| Buena Depth Cue | Depth | Buena Depth Cue: Depth | `depth.aureaplugin` | 1 | 16 | 5 | 6 KB |
| Buena Depth Cue | Atmosphere | Buena Depth Cue: Atmosphere | `atmosphere.aureaplugin` | 4 | 27 | 7 | 23 KB |
| Buena Depth Cue | Rack Focus | Buena Depth Cue: Rack Focus | `rack-focus.aureaplugin` | 2 | 21 | 6 | 13 KB |
| Buena Depth Cue | Camera Mapper | Buena Depth Cue: Camera Mapper | `camera-mapper.aureaplugin` | 4 | 20 | 4 | 23 KB |
| Buena Depth Cue | Falloff Lighting | Buena Depth Cue: Falloff Lighting | `falloff-lighting.aureaplugin` | 1 | 26 | 5 | 7 KB |
| Buena Depth Cue | Flipside | Buena Depth Cue: Flipside | `flipside.aureaplugin` | 1 | 10 | 4 | 6 KB |
| Stylize | Data Glitch | TVDistortion: Data Glitch | `data-glitch.aureaplugin` | 1 | 22 | 10 | 7 KB |
| Stylize | Bad TV | TVDistortion: Bad TV | `bad-tv.aureaplugin` | 1 | 27 | 8 | 7 KB |
| Stylize | TVPixel | TVDistortion: TVPixel | `tvpixel.aureaplugin` | 5 | 14 | 7 | 28 KB |
| Stylize | Dot Pixels | TVDistortion: Dot Pixels | `dot-pixels.aureaplugin` | 5 | 21 | 8 | 29 KB |
| Stylize | Separate RGB | TVDistortion: Separate RGB | `separate-rgb.aureaplugin` | 1 | 27 | 8 | 7 KB |

## 구현 요약

모듈은 `tools/ccfx/rb_plexus.py`, `rb_stipple.py`, `rb_bdc.py`, `rb_tv.py`입니다.

- **Plexus**
  - 점, 연결선, 삼각면으로 된 네트워크를 생성합니다.
  - 점: 깊이가 다른 3개 평면에 지터 격자로 흩뿌립니다. 각 평면은 시간에 따라 노이즈로 떠다니고, 궤도 카메라(orbit X/Y)에 따라 깊이별 시차로 움직입니다.
  - 픽셀마다 주변 9x9 셀의 점을 한 번만 계산해 배열에 저장한 뒤 재사용합니다. 그래서 연결 탐색이 빠릅니다.
  - 연결선: 최대 거리 안의 이웃 점(최대 12개 방향)을 잇고, 거리에 따라 투명도와 두께가 줄어듭니다. 삼각면은 격자 삼각형 2개를 거리 조건으로 채웁니다.
  - 점 소스 6가지: 화면 전체, 원, 링, 레이어 알파, 레이어 휘도, 다른 레이어. 임계값과 반전이 있습니다.
  - 색: 단색, 레이어에서 샘플, 깊이 그라디언트, 길이 그라디언트. 피사계 심도(초점면, 번짐 크기), 깊이 감쇠, 글로, 합성 방식 3가지(레이어 위에 더하기, 배경 위, 네트워크만).
- **Aura**
  - Rowbyte Aura는 3D 선형 지오메트리 생성기입니다. 글로 효과가 아닙니다.
  - 지오메트리 9종: Rings, Sphere Latitudes, Meridians, Helix, Torus Knot, Lissajous, Starburst, Cube, Wave Grid.
  - 곡선 최대 64개, 곡선당 세그먼트 최대 160개. 원근 카메라(거리, 시야각), 회전 3축과 축별 자동 회전, 비틀림, 회전 수, 안쪽 반경, 축별 크기, 난류 변위, 물결 속도를 지원합니다.
  - 픽셀마다 곡선별로 가장 가까운 지점을 찾아 한 번만 칠합니다. 세그먼트 이음매가 밝게 겹치지 않습니다.
  - 선 두께는 거리에 따라 원근으로 줄어듭니다. 초점 밖은 번지고 흐려지는 피사계 심도, 깊이 감쇠, 글로, 두 색 또는 그라디언트(곡선을 따라, 또는 곡선 사이를 가로질러)를 씁니다. 합성 방식은 3가지입니다.
- **Stipple**
  - 이미지를 점묘(잉크 점)로 다시 그립니다.
  - 점 배치: 8x8 Bayer 순위에 해시 무작위를 섞어, 어두운 곳일수록 많은 순위의 점이 살아남게 합니다. 이어서 밝기 기울기 방향으로 3단계 이완을 해서 점이 경계에 모이게 합니다.
  - 점 모양: 원, 사각형, 획(가장자리 방향으로 눕힌 짧은 선). 점 크기는 어두움에 비례하게 할 수 있고, 크기 무작위가 있습니다.
  - 톤 조정: 톤 평활화, 대비, 밝기, 감마, 밝은 영역의 점 허용.
  - 그 밖에: 밀도, 이완 강도, 지터, 순위 무작위, 드리프트, 재배치 빈도(0이면 시간에 일관, 값을 주면 끓는 듯한 손그림 느낌), 잉크/레이어/톤 그라디언트 색, 종이/투명/레이어 위 배경.
- **Fast Bokeh**
  - KX 스위트의 Bokeh 엔진(분리형 원형 커널과 다각형 조리개, 하이라이트 부스트, 색수차, 고양이 눈 비네팅)을 그대로 씁니다. 이름과 카테고리를 원본에 맞췄습니다.
- **Buena Depth Cue 6종**
  - 공통 깊이 소스 5가지: 레이어 거리(하나의 값), 깊이 맵 레이어(휘도, R, 알파 채널 선택, 검정과 흰색의 거리 지정, 반전), 레이어 휘도, 바닥면(화면 아래가 가깝게), 방사형(중심 지정).
  - Depth: 깊이를 흑백 또는 그라디언트(히트맵 등)로 출력합니다. 근거리, 원거리, 감마, 흰색이 가까움 선택이 있습니다.
  - Atmosphere: 깊이에 따른 안개(선형, 지수, 지수 제곱), 높이 안개, 바람에 흐르는 난류 안개, 빛 산란(밝은 부분을 흐려서 더함), 거리에 따른 채도 감소, 투명 영역 안개 채우기.
  - Rack Focus: 부호 있는 착란원(CoC)으로 초점 앞뒤를 구분하고, 골든 앵글 조리개 샘플로 모읍니다. 뒤쪽 샘플은 자기 CoC만큼만 번져서 전경 경계가 배경에 새지 않습니다. 조리개 날 수, 회전, 둥글기, 하이라이트 부스트, 블러 맵 보기가 있습니다. 초점 거리에 키프레임을 주면 랙 포커스가 됩니다.
  - Camera Mapper: 깊이를 이용한 2.5D 카메라 이동(트럭, 페데스탈, 돌리, 궤도 X/Y). 깊이를 시차 가중치로 바꿔 흐리게 다듬은 뒤, 픽셀마다 가까운 면부터 48단계로 광선 탐색하고 이분법으로 다듬어 원본 위치를 찾습니다. 그래서 가까운 면이 먼 면을 가리고, 드러나는 부분은 늘어납니다. 최대 시차, 깊이 평활화, 시차 맵 보기가 있습니다.
  - Falloff Lighting: 점광원 2개(위치, 깊이 거리, 색, 세기, 반경)를 역제곱 또는 선형 감쇠로 비춥니다. 깊이 기울기로 요철 음영을 더하고, 주변광과 빛만 보기가 있습니다.
  - Flipside: 세로축 또는 가로축으로 원근 카드 뒤집기. 뒷면 레이어(또는 색), 뒷면 좌우 반전, 음영, 가장자리 하이라이트가 있습니다.
- **TVDistortion 5종**
  - Data Glitch: 크기가 다른 두 블록 격자에서 무작위 블록을 손상시킵니다. 손상 방식은 비트 시프트, 비트 반전, 양자화, 채널 교환, 무작위입니다. 그 밖에 찢김, 인터레이스, 발생률과 유지 시간이 있습니다.
  - Bad TV: 수평 동기 흔들림, 굵은 왜곡과 가는 왜곡, 롤 바, 수직 롤, RGB 어긋남, 고스트, 색 번짐, 스태틱 노이즈, 간섭 줄무늬, 스캔라인, 깜빡임, 채도 감소, 비네팅.
  - TVPixel: 디스플레이 서브픽셀 마스크 5종(애퍼처 그릴, 섀도 마스크, 슬롯 마스크, LCD, LED). 밝기 보정, 스캔라인, 블룸, 화면 곡률, 비네팅이 있습니다.
  - Dot Pixels: 사각 또는 육각 격자 위의 LED 점. 점 모양 6종, 밝기에 따른 크기, 어두운 곳에서 커지는 점(하프톤), 색 단계 양자화, 꺼진 점 표시, 베벨 하이라이트, 글로가 있습니다.
  - Separate RGB: 채널별 X/Y 이동, 크기, 회전, 불투명도, 표시 색. 방사형 렌즈 분리, 흔들림, 합성 방식이 있습니다.

## 한계

사실(구현 범위):

- Buena Depth Cue 원본은 컴포지션의 3D 카메라와 레이어 위치에서 깊이를 계산합니다. AUREA 플러그인은 컴포지션 카메라에 접근할 수 없습니다. 그래서 이 구현은 위의 깊이 소스 5가지 중 하나를 씁니다. 실제 3D 장면처럼 동작시키려면 깊이 맵 레이어를 연결하는 방식이 가장 가깝습니다.
- Plexus 원본은 OBJ, 마스크, 레이어 등 임의의 점 소스와 다양한 렌더러를 지원합니다. 이 구현은 3개 깊이 평면의 2.5D 격자 네트워크입니다. 임의의 3D 모델을 불러올 수는 없습니다.
- Stipple의 점 배치는 Bayer 순위와 3단계 기울기 이완으로 만든 근사입니다. Lloyd 이완처럼 반복 최적화를 수렴할 때까지 돌리는 방식이 아닙니다. 원본의 배치 알고리즘은 공개되어 있지 않아 같은지 알 수 없습니다.
- Camera Mapper는 단일 깊이 맵에서 시차를 만들기 때문에, 원래 가려져 있던 부분은 늘어난 주변 픽셀로 채워집니다.

의견:

- Plexus와 Aura는 점과 곡선을 픽셀마다 다시 계산하는 방식이라, 해상도가 높고 곡선 수가 많을수록 느려집니다. 느리면 곡선 수와 세그먼트 수를 먼저 줄이는 것을 권합니다.
