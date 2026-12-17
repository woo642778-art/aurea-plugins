# KX 플러그인 for AUREA (7종, Crossphere 대응)

Crossphere의 After Effects 플러그인 7종(Bokeh, Fractal Noise 3D, PixelBlend Accelerator, Power Cylinder, Power Droste, Power Hyperboloid, Power Sphere)의 기능을 AUREA 플러그인(GLSL 셰이더, shader / shader3d)으로 독자 구현한 패키지입니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았습니다. 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(상표권은 해당 권리자에게 있습니다). 원본 제작자와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Crossphere Plugins Bundle.zip`(7개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins** 그룹의 `Crossphere <카테고리>` 하위 분류(3D, Distort, Blur & Sharpen, Generate, Stylize)에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage, shader3d 레이어 연결, 장면 깊이). 버전 1.0.0.
- ID: `community.kxfx.<slug>`.
- 전체 크기: 개별 파일 합계 344 KB. 파라미터 합계 685개. 프리셋 합계 98개.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 종류 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3D | Power Sphere | Power Sphere | `power-sphere.aureaplugin` | 5 | 88 | 14 | shader3d | 50 KB |
| 3D | Power Cylinder | Power Cylinder | `power-cylinder.aureaplugin` | 5 | 93 | 14 | shader3d | 49 KB |
| 3D | Power Hyperboloid | Power Hyperboloid | `power-hyperboloid.aureaplugin` | 5 | 88 | 10 | shader3d | 47 KB |
| Distort | Power Droste | Power Droste | `power-droste.aureaplugin` | 5 | 73 | 16 | shader3d | 46 KB |
| Blur & Sharpen | Bokeh | Bokeh | `bokeh.aureaplugin` | 11 | 52 | 14 | shader | 83 KB |
| Generate | Fractal Noise 3D | Fractal Noise 3D | `fractal-noise-3d.aureaplugin` | 4 | 124 | 14 | shader3d | 42 KB |
| Stylize | PixelBlend Accelerator | PixelBlend Accelerator | `pixelblend-accelerator.aureaplugin` | 2 | 167 | 16 | shader | 27 KB |

## 구현 요약

모듈은 `tools/ccfx/kx_power.py`(Power Sphere, Cylinder, Hyperboloid 공용 엔진), `kx_droste.py`, `kx_bokeh.py`, `kx_noise3d.py`, `kx_kernel.py`입니다. Power 계열은 VX 스위트의 재질 라이브러리(`vx_mat.py`: 물리 기반 재질, 환경, 키/필 조명)를 공유합니다.

- **Power 공통 엔진**: 레이어를 AUREA 컴프 카메라 안의 3D 곡면에 붙여 레이마칭으로 그립니다.
  - 위치, 회전, 회전 속도, 늘이기를 주고, 널 레이어를 연결하면 그 변환을 따라갑니다.
  - 앞면과 뒷면을 각각 처리하는 2~3회 투과로 반투명 레이어와 안쪽 면을 보여 줍니다. 뒷면은 같은 레이어, 어둡게, 단색, 두 번째 레이어(layerImage) 중에서 고릅니다.
  - 재질(광택, 금속, 거칠기, 굴절), 환경 조명, 키/필 조명, 두 번째 조명, 알파를 존중하는 지터 그림자 4광선, 바닥 그림자 받이가 있습니다.
  - 디스코(면 분할 거울)와 모자이크 면, 줄눈을 줄 수 있습니다.
  - 초점 거리 기반 피사계 심도(96탭 게더)와 합성 방식(앞, 뒤, 더하기, 단독)을 줍니다.
- **Power Sphere**: 구에 레이어를 등장방형, 원판, 평면 투영으로 감쌉니다.
  - 펼치기 두 방식: Peel(곡률을 일정하게 줄여 구를 원판으로 여는 해석적 변형)과 To Rectangle(회전체로 원통을 거쳐 평면으로 펴기).
  - 펼치는 방향(경도, 위도), 덮는 비율, 크기 유지, 중심 재배치(펼치는 동안 화면 위치 유지), 이음매 경도를 조절합니다.
- **Power Cylinder**: 단면 형태 4종(원통, 쌍곡면, 원뿔, 술통)과 벌어짐, 테이퍼, 볼록, 물결을 줍니다. 원하는 각도로 펼치기, 덮는 비율, 이음매, 위아래 뚜껑이 있습니다.
- **Power Hyperboloid**: 두 장 쌍곡면을 높이장 두 장으로 그립니다. 꼭짓점 간격, 반지름, 범위, 곡률, 장 수, 펼치기, 아래 장 전용 레이어, 평면 또는 극좌표 매핑을 조절합니다.
- **Power Droste**: 등각 로그 나선 드로스테입니다.
  - 닮음 변환 a = s·e^{iφ}과 오프셋으로 고정점을 계산하고, 나선 가닥 수와 위상(기준 반지름에 고정)을 줍니다.
  - 반복 수준을 줄인 뒤 바깥쪽과 안쪽으로 따라가며 구멍을 채웁니다(내부 복사 프레임, 레이어 투명 영역, 둘 다).
  - Box-Cox 펼치기, 최대 4개 레이어 순환(색조, 안개), 해석적 미분으로 구한 텍스처 기울기와 가장자리 클램프, 4배 슈퍼샘플링을 씁니다.
  - 3D 평면 모드에서는 소용돌이 깔때기와 계단 높이장을 레이마칭하고 조명, 그림자, 피사계 심도를 줍니다.
- **Bokeh**: 렌즈 흐림을 물리적 순서로 계산하는 11패스입니다.
  - HDR 하이라이트 확장(색조 유지 최대 채널 곡선), 부호 있는 CoC, 타일 최대값과 팽창, 사전 필터, 황금각 게더(배경 정규화, 전경 면적 가중과 번짐 규칙), 사후 필터, 근거리 커버리지 순서입니다.
  - 조리개: 날 수, 둥글기(음수는 별 모양), 날카로움, 회전, 종횡비, 사용자 모양 레이어, 비눗방울 테두리, 고양이 눈(화면 가장자리 잘림), 색수차, 먼지입니다.
  - 깊이 원천: 없음, 깊이 레이어, 원본 휘도, 틸트 시프트. 초점은 거리 또는 지정 지점, 범위, 근거리/원거리 양, 선형 또는 얇은 렌즈 모델입니다.
  - 하이라이트 플레어(추출과 줄무늬)를 더할 수 있습니다.
- **Fractal Noise 3D**: AE 프랙탈 노이즈 설정을 그대로 3D 볼륨으로 옮겼습니다.
  - 4D 값 노이즈(진화가 4번째 축, 주기 반복), 노이즈 종류 4가지, 프랙탈 13종, 대비/밝기/반전/넘침, 대리석과 나무결 패턴, 복잡도와 하위 설정, 바람입니다. Strings는 두 능선 필드의 교차로 실 모양을 만듭니다.
  - 형상: 공간 전체, 수평층, 구, 상자, 원통. 노이즈 침식 가장자리와 높이 감쇠가 있습니다.
  - 조명: 키 라이트와 AE 라이트 레이어 3개(점, 스포트, 평행), 볼륨 그림자, HG 위상과 후방 산란, 부드러움(다중 산란 근사), 어두운 가장자리(powder), 주변광, 자체 발광입니다.
  - 장애물: 장면 깊이로 볼륨을 가리고 화면 공간 빛줄기를 만들며, 장애물 레이어(알파)를 널 위치에 두어 그림자와 투과를 줍니다.
  - 전체, 1/2, 1/4 해상도 레이트레이싱과 가장자리 인식 업샘플을 씁니다.
- **PixelBlend Accelerator**: 커널 라이브러리 30종과 12슬롯 커널 머신입니다.
  - 라이브러리: 비틀기, 만화경, 육각 모자이크, CMYK 망점, 판화선, 디더, 네온 엣지, 연필, 엠보스, 줌 버스트, 열화상, 유화, CRT, 핀치/벌지, 디졸브 등입니다.
  - 머신: 슬롯마다 연산(32종), 대상 레지스터(r0~r7), 입력 A/B/C, 마스크를 고릅니다. r0은 커널 출력, r1은 원본, r2는 두 번째 레이어, r3은 좌표, r4는 시간으로 미리 채워집니다.
  - 마지막에 혼합 모드 11종과 양을 적용합니다(스크린은 HDR 안전).

## 사실, 가정, 한계

- 사실: 원본 Power 계열, Bokeh, Fractal Noise 3D, Power Droste의 기능 범위는 공개된 제품 페이지와 사용자 설명서를 기준으로 했습니다.
- 가정: 번들 사이트의 "PixelBlend Accelerator"는 Crossphere의 "Pixel Bender Accelerator"(Pixel Bender `.pbk`/`.pbg` 필터를 GPU로 실행하는 도구)를 잘못 적은 이름으로 판단했습니다.
- 한계: AUREA는 실행 중에 `.pbk` 파일을 읽어 컴파일할 수 없습니다. 그래서 자주 쓰던 커널 효과를 라이브러리로 내장하고, 사용자가 연산을 조합하는 커널 머신으로 대신했습니다.
- 한계: 장애물은 AE의 3D 레이어 대신 layerImage와 널 레이어 조합으로 구현했습니다. 장면 깊이 가림은 AUREA의 sceneDepth(반해상도)를 씁니다.
- 한계: 미리보기는 WebGL 에뮬레이션 결과이며, 기기 렌더와 세부가 다를 수 있습니다. Fractal Noise 3D는 무거운 볼륨 효과라 기본값을 1/2 해상도로 둡니다.

## 다시 빌드

```
cd tools/ccfx
python3 build.py --suite crossphere
python3 preview.py --suite crossphere --out /tmp/kx --dest --depth
```
