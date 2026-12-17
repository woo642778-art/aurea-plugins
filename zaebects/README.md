# Zaebects 플러그인 for AUREA (4종, Zaebects 대응)

Zaebects의 After Effects 플러그인 JPEG Glitch, Modulation, Physarum, Signal의 기능을 AUREA 플러그인(GLSL 셰이더, Physarum은 포맷 3.2 GPU compute)으로 독자 구현한 패키지입니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았습니다. 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(상표권은 해당 권리자에게 있습니다). Zaebects와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Zaebects Bundle.zip`(4개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins** 그룹의 `Zaebects Stylize`, `Zaebects Generate` 하위 분류에 나타납니다.

- 형식: 포맷 3.2(Physarum의 GPU 시뮬레이션 버퍼), `visible_if`, 그라디언트 파라미터, 프리셋. 버전 1.0.0.
- ID: `community.zbfx.<slug>`.
- 전체 크기: 개별 파일 합계 194 KB. 파라미터 합계 161개. 프리셋 합계 50개.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 종류 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Stylize | JPEG Glitch | JPEG Glitch | `zb-jpeg-glitch.aureaplugin` | 5 | 27 | 12 | shader | 35 KB |
| Stylize | Modulation | Modulation | `zb-modulation.aureaplugin` | 16 | 31 | 12 | shader | 102 KB |
| Generate | Physarum | Physarum | `zb-physarum.aureaplugin` | 4 + compute 3 | 60 | 14 | shader + compute | 31 KB |
| Stylize | Signal | Signal | `zb-signal.aureaplugin` | 3 | 43 | 12 | shader | 22 KB |

## 구현 요약

모듈은 `tools/ccfx/zb_jpeg.py`, `zb_mod.py`, `zb_phys.py`, `zb_signal.py`입니다.

- **JPEG Glitch**
  - 실제 JPEG 왕복을 GPU에서 5패스로 돌립니다. sRGB를 JFIF YCbCr로 바꾸고, 크로마 서브샘플링(4:4:4, 4:2:2, 4:2:0, 4:1:1)을 적용합니다. 이어서 행/열로 나눈 8x8 DCT, 품질로 크기를 조절한 표준 양자화 테이블(ITU-T T.81 부록 K, IJG 방식 스케일), 역 DCT, 픽셀 복제 크로마 업샘플링 순서로 처리합니다.
  - 양자화 테이블 손상: 인코더는 정상 테이블로 양자화하고, 디코더는 편집된 테이블로 되돌립니다. 그래서 특정 주파수가 너무 강하게 살아나 줄무늬와 격자가 생깁니다. 지그재그 순서의 위치 하나와 값(QTC Position/Value), 그리고 무작위 항목 여러 개(Broken Bytes, 최대값)를 바꿀 수 있고, 대상은 휘도/색차/둘 다입니다.
  - 비트스트림 손상: 스트림 오류가 스캔 순서의 블록에 자리 잡습니다.
    - DC는 차분 부호화이므로, 다음 리스타트 마커까지 뒤의 모든 블록 색이 밀립니다(색 띠).
    - 동기를 잃으면 뒤 블록이 옆으로 밀립니다(desync).
    - 오류 블록과 그 뒤 몇 블록은 쓰레기 AC 계수를 받아 줄무늬가 생깁니다.
    - 파일 잘림(회색), 8비트 오버플로 감싸기(네온색), 오류 위치 치우침, 픽셀 스케일(큰 블록), 초당 재손상(애니메이션), 시드가 있습니다.
- **Modulation**
  - 각 띠(Distortion = 띠 개수)는 채널마다 파형 하나를 실어 나릅니다. 색 모드는 Greyscale, RGB, CMY, CMYK, HSV입니다. 채널 값이 순간 주파수를 정합니다. Omega는 기본 파장이고, Phase는 색이 주파수를 얼마나 휘게 하는지입니다.
  - 위상은 주파수를 스캔 방향으로 적분한 값입니다. 스캔 축에 맞춘 격자에서 Hillis-Steele 누적합 11패스로 정확히 계산합니다. 위상은 주기 단위의 소수부로만 저장해 정밀도가 무너지지 않습니다.
  - 그리기 4가지: 선(띠 안에서 휘는 궤적, 기울기 보정 두께), 줄무늬, 채운 막대, 펄스 폭(듀티비 = 값). 파형은 사인, 삼각, 사각, 톱니입니다.
  - 색 재조합: CMY는 흰 바탕에서 잉크를 빼므로 세 채널이 겹치는 곳에 검정(Key)이 나옵니다. CMYK는 K를 따로 변조합니다.
  - 스캔 방향으로 거는 로우패스: 고정 필터 3개(체크박스)와 컷오프를 조절하는 4번째 필터가 있습니다. 4번째 컷오프를 아주 낮게 하면 흐릿한 영상이 됩니다.
  - 방향(가로/세로와 각도), 방향 뒤집기, 채널 순서 바꾸기, 채널 위상 벌리기, 파동 속도, 진화, 진폭, 선 두께, 입력/출력 반전, 대비, 밝기가 있습니다.
- **Physarum**
  - Jones(2010) 다중 에이전트 점균 모델을 640x360 격자에서 GPU compute로 실제로 시뮬레이션합니다. 한 칸에는 에이전트가 최대 하나이고, 방향과 칸 안 위치, 흔적 값을 버퍼 하나(3.7 MB)에 담습니다.
  - 한 스텝은 compute 3패스입니다.
    - 감지/회전: 앞 3개 센서(센서 각도, 센서 거리, 쌍선형 읽기)로 흔적을 읽고 회전 각도만큼 돕니다. 무작위 회전과 이동 확률도 여기서 적용합니다.
    - 이동: 5x5 이웃 중 우선순위가 가장 높은 후보만 빈칸에 들어가므로 원자 연산 없이도 충돌이 없습니다. 막힌 에이전트는 새 방향을 고릅니다.
    - 흔적: 확산, 감쇠, 침착, 끌개/밀개 점 3개(먹이 역할)를 처리합니다.
  - 생성 모양 8가지(전체, 원판, 고리, 점, 사각형, 가로선, 세로선, 군락), 시작 방향(무작위, 바깥, 안쪽, 한 방향), 가장자리(감싸기, 튕기기), 시드가 있습니다.
  - 그리기: 격자를 3차 B-스플라인으로 부드럽게 복원한 뒤, 노출 곡선과 레벨을 적용합니다. 색은 그라디언트, 3색, 단색, 레이어 색 중에서 고릅니다. 높낮이 음영과 반사광, 글로, 입자 보기가 있고, 합성 7가지(배경 위, 레이어 위, 더하기, 스크린, 곱하기, 레이어 매트, 레이어 변위)를 제공합니다.
  - 시뮬레이션은 프레임당 2스텝, 30프레임마다 체크포인트를 둡니다. 파라미터를 바꿔도 처음부터 다시 시작하지 않고 계속 자랍니다.
- **Signal**
  - 아날로그 복합 영상을 실제로 인코딩하고 디코딩합니다.
  - 인코더: 그림을 주사선(Lines)마다 읽는데, 동기 결함(줄 떨림, 물결 떨림, TV 휨, 수평 동기 이탈, 수직 롤과 블랭킹 바)이 읽는 위치를 바꿉니다. 이어서 YIQ(NTSC) 또는 YUV(PAL)를 색 부반송파에 싣습니다. NTSC는 줄과 프레임마다 반 주기씩 돌아 도트 크롤이 생기고, PAL은 줄마다 V를 뒤집습니다.
  - 전송: 이득, 블랙 레벨, 화이트 클립, 가우스 잡음, 임펄스 눈(snow), 다중경로 고스트, 간섭 반송파, 테이프 드롭아웃이 더해집니다.
  - 디코더: 휘도를 로우패스, 노치(반송파 한 주기 평균), 1줄 콤 중 하나로 분리합니다. 크로마는 디코더 자체의 반송파로 복조하며 색상 오차와 위상 잡음이 생깁니다. 이후 크로마 대역 제한(번짐), 크로마 지연, PAL 지연선 평균, 채도, 피킹 선명도, 스캔라인을 적용합니다.

## 사실, 가정, 한계

- 사실: 기능 범위는 공개 판매 페이지와 리뷰 기사를 기준으로 정리했습니다.
  - Modulation: Omega, Phase, Distortion과 색 모드 5종(Greyscale, RGB, CMY, CMYK, HSV), 로우패스 3개 + 조절형 1개, 방향/방향 뒤집기/채널 바꾸기([aescripts Modulation 2](https://aescripts.com/modulation/), [PremiumBeat](https://www.premiumbeat.com/blog/video-tutorial-modulation-after-effects-plugin/)).
  - JPEG Glitch: QTC Position/Value, Broken Bytes, 압축률([aescripts JPEG Glitch](https://aescripts.com/jpeg-glitch/)).
  - Physarum: 입자 수, 센서 각도, 센서 거리, 감쇠, 생성 레이어([Physarum manual on Scribd](https://www.scribd.com/document/942743553/Physarum-Manual-Eng)).
  - Signal: 휘도/색차 신호 인코딩과 디코딩, TV 휨, 잡음, 트래킹 오류, 신호 끊김([aescripts Signal](https://aescripts.com/signal/), [styleframe.ai](https://www.styleframe.ai/blog/signal-plugin-after-effects)).
- 가정: 원본의 내부 알고리즘, 정확한 파라미터 이름, 범위, 기본값은 공개되어 있지 않아 기능 설명에 맞춰 직접 정했습니다.
  - Modulation의 출력은 주파수와 진폭을 함께 변조한 파형으로 해석했습니다. "낮은 로우패스에서 흐릿한 영상"이라는 설명이 성립하려면 파형이 밝기를 실어야 하기 때문입니다(Amplitude From Colour 0%로 순수 FM).
  - JPEG Glitch의 "Broken Bytes"는 디코더 양자화 테이블의 무작위 항목으로, "Stream Errors"는 비트스트림 오류의 결과(DC 드리프트, 동기 이탈, 쓰레기 AC)로 모델링했습니다. 실제 파일 바이트를 깨는 방식이 아니라, 깨진 바이트가 디코더에서 만드는 결과를 재현합니다.
- 한계: Physarum 원본은 생성 위치를 레이어로 받습니다. AUREA의 compute 패스는 이미지를 읽을 수 없어 생성 모양 8가지와 끌개 점으로 대신합니다. 레이어는 색, 매트, 변위로만 씁니다.
- 한계: Physarum 격자는 640x360입니다(AUREA 상태 한도 4 MiB와 프레임당 호출 수 한도 안에서 가장 큰 크기). 1080p에서는 3배 확대한 부드러운 그물망입니다. 화면 비율이 16:9가 아니면 격자가 늘어납니다.
- 한계: Physarum 위치 파라미터는 레이어가 화면을 채운다고 보고 계산합니다.
- 한계: Signal의 사운드 효과(일부 판매 페이지에서 언급)는 영상 플러그인 범위 밖이라 넣지 않았습니다.
- 한계: 미리보기는 WebGL 에뮬레이션 결과이며, 기기 렌더와 세부가 다를 수 있습니다. 특히 compute 시뮬레이션은 기기에서 확인하지 않았습니다.

## 다시 빌드

```
cd tools/ccfx
python3 build.py --suite zaebects
python3 preview.py --suite zaebects --out /tmp/zb --time 8
```
