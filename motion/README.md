# Shake Sauce, XOscillator Pro & Camera3D Toolkit Pro for AUREA (이펙트 2종 + 패널 3종)

After Effects 도구 Shake Sauce 2, XOscillator Pro, Camera3D Toolkit Pro를 AUREA용 GLSL 이펙트와 AureaScript 패널로 독자 구현했습니다. 원본의 코드, 프리셋 값, UI, 문서 문장, 이미지는 쓰지 않았고, 이름은 원본과 같게 붙여 AUREA 검색에서 원본 이름으로 찾을 수 있습니다(상표권은 각 권리자에게 있음). 원본 제작자와 관련이 없고 승인받지도 않았습니다.

![Motion preview](preview.jpg)

미리보기 순서: Shake Sauce 2(Impact Hit 모션 블러, Explosion RGB 분리, Drunk 3D 기울기), Camera3D Toolkit Pro Depth of Field(얕은 심도, 육각 보케, 초점 맵).

## 설치와 여는 법

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Shake Sauce, XOscillator Pro & Camera3D Toolkit Pro Bundle.zip`(5개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins > Motion Distort**(Shake Sauce 2), **Motion Blur**(Camera3D Toolkit Pro Depth of Field)에 있습니다.
4. 패널은 편집기 상단 플러그인 메뉴(렌치 버튼)와 레이어 툴바 아이콘으로 엽니다.

- 형식: 포맷 3.1, 버전 1.0.0, ID `community.mofx.<slug>`.
- 권한: Shake Sauce 2 Presets만 클립보드 권한을 요청합니다(사용자 프리셋 내보내기/가져오기).
- 패널 동작 하나가 실행 취소 한 단계입니다.

## 목록

| 이름 | 대응 원본 | 파일 | 종류 | 구성 | 크기 |
| --- | --- | --- | --- | --- | --- |
| Shake Sauce 2 | Shake Sauce 2 | `shake-sauce.aureaplugin` | 이펙트 | 스타일 10종, 파라미터 30, 프리셋 21 | 10 KB |
| Shake Sauce 2 Presets | Shake Sauce 2 | `shake-sauce-panel.aureaplugin` | 패널 | 프리셋 브라우저, 사용자 프리셋, 히트, 트랜스폼 셰이크 | 28 KB |
| XOscillator Pro | XOscillator Pro | `xoscillator-pro.aureaplugin` | 패널 | 알고리즘 37종, AM/FM, 2차 오실레이터, ADSR, 스태거, 프리셋 16 | 29 KB |
| Camera3D Toolkit Pro | Camera3D Toolkit Pro | `camera3d-toolkit-pro.aureaplugin` | 패널 | 카메라 리그, 깊이 배치, 무브 18종, 투어, 셰이크, 초점 | 30 KB |
| Camera3D Toolkit Pro Depth of Field | Camera3D Toolkit Pro | `camera3d-toolkit-pro-depth-of-field.aureaplugin` | 이펙트(shader3d, 장면 깊이) | 2패스, 파라미터 16, 프리셋 6 | 14 KB |

## 도구별 기능

- **Shake Sauce 2 (이펙트)**: 레이어나 조정 레이어에 거는 절차적 셰이크입니다.
  - 스타일 10종: Smooth, Handheld(느린 흔들림+빠른 떨림), Twitchy(노이즈로 켜지는 버스트), Jumpy(홀드 후 빠른 점프), Impact(감쇠 링잉, 반복 가능), Earthquake, Vibrate, Drunk, Explosion(격렬한 감쇠+긴 럼블), Heartbeat(이중 박동 줌).
  - 채널 6개(X, Y, 회전, 줌, 3D 기울기 X/Y)가 각각 독립 신호입니다. 기울기는 중심 평면의 원근 역변환으로 계산합니다.
  - 조절: 강도, 주파수, 거칠기(옥타브 감쇠), 시드, 시간 오프셋, 임팩트 시점/감쇠/반복 주기, 버스트 빈도, 점프 스냅, 시작/끝과 램프.
  - 신호가 시간의 해석 함수이므로 모션 블러는 셔터 구간의 실제 변환을 적분하고(6/12/24 샘플, 셔터 각도와 위상), RGB 분리는 빨강과 파랑을 실제 움직임의 앞뒤 시점에서 가져옵니다.
  - 가장자리: Mirror, Repeat, Edge Pixels, Transparent. Auto Scale은 진폭, 회전, 기울기, 줌에서 필요한 확대량을 계산해 테두리를 숨깁니다.
  - 해시는 정수 연산이라 패널의 JS 미러와 비트 단위로 같습니다. 그래서 카메라에 베이크한 셰이크와 이펙트가 같은 움직임을 냅니다.
- **Shake Sauce 2 Presets (패널)**:
  - 프리셋 21종을 목록에서 탭하면 선택 레이어에 이펙트를 추가하고 모든 값을 설정합니다. 강도 배율, 레이어별 고유 시드, 플레이헤드 임팩트 옵션이 있습니다.
  - 타이밍: 시작(플레이헤드/레이어 인), 길이, 램프 인/아웃.
  - 히트: 강도를 순간 올렸다 지수적으로 떨어뜨리는 키를 플레이헤드 또는 컴포지션 마커마다 만듭니다. 기본/최대 강도, 길이를 정합니다.
  - 사용자 프리셋: 이펙트에서 저장, 삭제, 클립보드 내보내기/가져오기.
  - 트랜스폼 셰이크: 같은 신호를 카메라, 널, 아무 레이어의 위치, 회전, 스케일에 라이브 표현식(거부되면 키)이나 베이크 키로 겁니다. Shake Null은 선택 레이어를 화면 위치를 유지한 채 널에 부모 연결하고 널을 흔듭니다.
- **XOscillator Pro (패널)**:
  - 알고리즘 37종: Sine, Cosine, Triangle, Square, Pulse, Sawtooth, Reverse Saw, Half/Full-Wave Sine, Bounce, Elastic, Damped Sine, Spring, Exponential Rise/Fall, Smooth Step, Stairs, Random Steps, Smooth Random, Fractal Noise, Random Walk, Chaos(로지스틱 사상), Heartbeat, Breath, Wobble, Flicker, Glitch Spikes, Blink, Sine Squared, Sinc Pulse, Gaussian Pulse, Trapezoid, 그리고 2D 경로 Circle, Lissajous, Figure Eight, Spiral, Rose.
  - 대상: Position X/Y/XY(2D)/Z, Scale(균일/X/Y), Rotation, Opacity(0~100 제한), Anchor X/Y, 이름으로 찾는 이펙트 속성.
  - 변조: AM(깊이, 속도), FM(위상 적분 방식), 2차 오실레이터(Add, Multiply, Min, Max, Crossfade, 주파수 비, 위상), 반전, 미러, 양자화, 클램프, 스무딩.
  - 엔벨로프: Attack, Decay, Sustain, Release, 지수 감쇠.
  - 스태거: 위상 오프셋, 프레임 지연, 무작위 위상, 전체 지연 분배. 순서는 레이어 순, 역순, 무작위이며 진폭/주파수 무작위성을 더할 수 있습니다.
  - 미리보기: 유니코드 막대 그래프로 파형과 값 범위를 보여 줍니다(2D는 두 축).
  - 출력: 라이브 표현식(거부되면 키), 베이크(선형/자동 베지어), 라이브 표현식 베이크, 제거. 프리셋 16종.
- **Camera3D Toolkit Pro (패널)**:
  - Set Up Camera: 카메라를 만들거나 찾고, 3D "Camera Control" 널에 부모 연결해 50 mm 화각 거리(컴포지션 너비 x 1.389)에 둡니다. 선택 레이어를 3D로 바꿀 수 있습니다.
  - 깊이 배치: Even Depth, Random Depth, Random X/Y/Z, Tunnel(중앙 정렬). 겉보기 크기 유지(원근 축소만큼 스케일 보정), Flatten(z = 0).
  - 무브 18종(플레이헤드부터, 길이와 이즈 인/아웃 지정): Push In, Pull Out, Truck, Pedestal, Orbit, Tilt, Roll, Crane, Fly Through, Dolly Zoom, Reveal, Spiral In.
  - Go To Layer와 Tour: 컨트롤 널이 레이어 위치로 이동(회전 맞춤 옵션)하고, 투어는 순서(레이어 순, 역순, 가까운 순)와 홀드 시간을 정합니다.
  - 카메라 셰이크: Shake Sauce 프리셋 21종을 카메라 위치와 Z 회전에 겁니다.
  - 초점: 조정 레이어에 Depth of Field 이펙트 추가, 선택 레이어에 초점, 두 레이어 사이 Focus Pull, 움직이는 레이어를 따라가는 초점 키(카메라 전방 축 거리).
- **Camera3D Toolkit Pro Depth of Field (이펙트)**: 3D 장면 위 조정 레이어에 거는 렌즈 심도입니다.
  - 1패스: 장면 깊이에서 부호 있는 착란원(앞쪽 음수)을 계산합니다. 초점 방식은 거리, 연결 레이어(카메라 전방 축 거리), 화면 지점 자동 초점(5점 평균)입니다. 초점 범위, 앞/뒤 배율, 최대 블러, 빈 배경 블러를 조절합니다.
  - 2패스: 황금각 나선 32/64/128탭 수집, 원판 또는 5/6/8각 보케(회전), scatter-as-gather 가중(샘플 자신의 블러가 닿을 때만 반영, 뒤 배경이 선명한 전경 위로 번지지 않음), 하이라이트 강조, 초점 맵 보기.
  - 깊이가 없는 경우(3D 평면 위, 설치 시험 프레임)에는 원본을 그대로 통과시킵니다.

## 제외하거나 바꾼 것

| 원본 기능 | 처리 | 이유 |
| --- | --- | --- |
| Shake Sauce의 AE 표현식 컨트롤 방식 | 이펙트 + 패널로 분리 | AUREA는 이펙트 파라미터를 직접 키프레임할 수 있어 셰이크를 셰이더 하나로 처리하는 편이 빠르고, 모션 블러와 RGB 분리를 실제 움직임에서 계산할 수 있습니다. |
| Camera3D Toolkit Pro의 AE 카메라 피사계 심도 설정 | 별도 이펙트로 구현 | AureaScript 문서에 카메라 조리개/초점 거리 속성이 없습니다. 장면 깊이 shader3d 이펙트로 같은 결과를 냅니다. |
| Dolly Zoom | 조건부 | 카메라의 Zoom 속성이 스크립트에 노출될 때만 키를 만듭니다. 노출되지 않으면 이유를 알리고 중단합니다. |

## 한계(사실과 가정 구분)

- 사실: 셰이더와 JS 신호의 일치를 GPU 렌더로 확인했습니다. Smooth, Jumpy, Earthquake 스타일에서 렌더 이미지의 이동량이 JS 계산값과 0.15 px 이내(위상 상관 서브픽셀 추정 오차 수준)로 같았습니다.
- 사실: 이펙트의 시간 파라미터(Start, End, Impact Time)는 레이어 시간(레이어 시작 = 0) 기준입니다. 패널은 플레이헤드를 레이어 시간으로 바꿔 넣습니다.
- 가정: AUREA 표현식 엔진이 `Math.imul`과 함수 선언을 지원하는지 모릅니다. 셰이크와 오실레이터는 표현식을 먼저 걸고 `expressionError`가 있으면 지운 뒤 같은 값을 키로 베이크하고 알립니다.
- 가정: AUREA 카메라가 AE의 원노드 카메라처럼 회전으로 방향을 정한다고 가정했습니다(문서에 관심점 속성이 없음). 회전 순서는 Z, Y, X로 계산하며, 부모의 스케일은 100%로 가정합니다. 정확한 초점이 필요하면 이펙트의 Linked Layer 초점 방식을 쓰십시오(GPU에서 정확한 월드 좌표 사용).
- Auto Scale은 최악의 경우(신호 크기 1.6배)를 기준으로 하므로 기울기나 회전이 큰 프리셋에서는 확대가 눈에 띕니다. 끄고 Scale로 직접 조절할 수 있습니다.

## 검증

- 5개 모두 빌드 검사(`build.py --suite motion`)를 통과했습니다: GLSL 컴파일, 매니페스트, 컨트롤 ID, 핸들러, 정규식 금지.
- 패널 3종은 모의 AUREA 환경(AE식 베지어 시간 이즈 평가 포함)에서 테스트를 통과했습니다:
  - Shake Sauce: 프리셋 21종 적용(스타일, 강도 배율, 고유 시드, 타이밍, 임팩트 시점), 히트 키 값, 사용자 프리셋 저장/내보내기/가져오기/삭제, 라이브 표현식과 베이크 키와 코어 신호의 일치, 스타일 10종의 연속성(Impact는 변위 0에서 시작), Jumpy 홀드 구간, Shake Null 부모 연결.
  - XOscillator Pro: 37종 모두 AM, FM, 2차 오실레이터, 스무딩, 엔벨로프를 켠 상태에서 유한값이고 표현식 결과가 베이크와 같음, Circle 반지름, 스태거 위상/지연, 불투명도 제한, 클램프, 프리셋, 라이브 베이크, 제거.
  - Camera3D Toolkit Pro: 리그 월드 좌표, 깊이 배치와 크기 보정, 무브 18종(Dolly Zoom은 Zoom 없음 오류 확인), 이즈 중간점 대칭, 오빗 반지름, Go To Layer, 투어, 셰이크, Depth of Field 추가 조건, 초점 거리, Focus Pull, 초점 추적.
- 셰이더 2종은 WebGL 미리보기로 렌더해 확인했습니다(Depth of Field는 에뮬레이션한 장면 깊이 사용).
