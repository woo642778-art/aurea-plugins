# Animation & Rigging Tools for AUREA (패널 9종 + 이펙트 4종)

After Effects 애니메이션/리깅 도구(ChronoKeys, Flow, JerryFlow V2, Keyfast, Loopy, React, Soft Body 2, Vybe, AutoSway, Deekay Tool, Joysticks 'n Sliders, Limber)를 AUREA 패널 플러그인(AureaScript)과 GLSL 이펙트로 독자 구현했습니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 쓰지 않았고, 이름은 원본과 같게 붙여 AUREA 검색에서도 원본 이름으로 찾을 수 있습니다(상표권은 각 권리자에게 있음). 원본 제작자와 관련이 없고 승인받지도 않았습니다.

![Animation & Rigging preview](preview.jpg)

미리보기 순서: Limber(IK 팔), AutoSway(굽힘), Soft Body 2(텍스트 낙하 후 찌그러짐), JerryFlow 2 Transform(줌 블러, 회전 블러), Flow 내장 커브 그림.

## 설치와 여는 법

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Animation & Rigging Tools Bundle.zip`(13개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 패널은 편집기 상단 플러그인 메뉴(렌치 버튼)와 레이어 툴바 아이콘으로 엽니다.
4. 이펙트는 **Plugins > Animation Generate**(Limber), **Animation Distort**(AutoSway), **Animation Simulation**(Soft Body 2), **Animation Transition**(JerryFlow 2 Transform)에 있습니다.

- 형식: 포맷 3.1(Soft Body 2만 3.2 컴퓨트), 버전 1.0.0, ID `community.anfx.<slug>`.
- 권한: Flow와 Deekay Tool만 클립보드 권한을 요청합니다(라이브러리 내보내기/가져오기, CSS 복사/붙여넣기).
- 패널 동작 하나가 실행 취소 한 단계입니다.

## 목록

| 이름 | 대응 원본 | 파일 | 종류 | 구성 | 크기 |
| --- | --- | --- | --- | --- | --- |
| ChronoKeys | ChronoKeys | `chronokeys.aureaplugin` | 패널 | 리타임 3모드, 피벗 5종, 링크 4모드 | 23 KB |
| Flow | Flow 1.5.2 / 1.4.2 | `flow.aureaplugin` | 패널 | 커브 42종(그림 포함), 사용자 라이브러리, 베이크 6종 | 436 KB |
| Keyfast | Keyfast | `keyfast.aureaplugin` | 패널 | 원클릭 애니 8종, 와이프, 이즈, 스태거, 오버슈트 | 23 KB |
| Loopy | Loopy | `loopy.aureaplugin` | 패널 | 루프 4종 x 3방향, 라이브/베이크, 생성기 8종 | 24 KB |
| JerryFlow 2 | JerryFlow V2 | `jerryflow-2.aureaplugin` | 패널 | 전환 18종, 즐겨찾기 | 24 KB |
| JerryFlow 2 Transform | JerryFlow V2 (전환 엔진) | `jerryflow-2-transform.aureaplugin` | 이펙트 | 파라미터 16, 프리셋 5 | 7 KB |
| React | React | `react.aureaplugin` | 패널 | 리피터 6종, 이펙터 5종, 모디파이어 7종, 모프 | 27 KB |
| Vybe | Vybe | `vybe.aureaplugin` | 패널 | 파형 11종, 대상 11종, 프리셋 12 | 24 KB |
| Deekay Tool | Deekay Tool | `deekay-tool.aureaplugin` | 패널 | 리그, IK 베이크, 2차 모션 4종, 포즈 | 26 KB |
| Joysticks 'n Sliders | Joysticks 'n Sliders | `joysticks-n-sliders.aureaplugin` | 패널 | 조이스틱/슬라이더, 5포즈 블렌드 | 24 KB |
| Limber | Limber | `limber.aureaplugin` | 이펙트 | 파라미터 37, 프리셋 9 | 10 KB |
| AutoSway | AutoSway | `autosway.aureaplugin` | 이펙트 | 파라미터 24, 프리셋 9 | 8 KB |
| Soft Body 2 | Soft Body 2 | `soft-body-2.aureaplugin` | 이펙트(컴퓨트) | 파라미터 61, 프리셋 12 | 18 KB |

## 도구별 기능

- **ChronoKeys**: 키프레임 리타임 도구입니다.
  - 적용 범위는 전체 레이어(Global), 선택 레이어(Layer), 선택 레이어의 특정 속성(Property) 중에서 고릅니다.
  - 피벗은 First Key, Playhead, Layer In, Layer Out, Last Key 중에서 고릅니다.
  - 조작은 ±1/±5프레임, 임의 프레임 수, 퍼센트, 총 길이 맞춤(Fit)입니다.
  - 길이가 바뀌어도 키의 속도 값을 같은 비율로 다시 계산하므로 이즈 커브 모양이 유지됩니다.
  - 링크 모드(Lock In, Lock Out, Stretch, Protect)는 레이어의 인/아웃과 키 시점을 저장해 둡니다. 레이어를 자른 뒤 Sync를 누르면 키가 따라옵니다.
  - In/Out To Playhead 버튼은 자르기와 동기화를 한 번에 합니다.
  - Protect는 앞 절반의 키가 인 포인트를, 뒤 절반이 아웃 포인트를 따라가는 방식으로 해석했습니다.
- **Flow**: 그래프 에디터 없이 이즈를 다루는 커브 도구입니다. 1.4.2와 1.5.2를 이 패널 하나로 합쳤습니다.
  - 정규화 큐빅 베지어(x1, y1, x2, y2; y는 -1~2)를 AE식 시간 이즈(영향도 %, 초당 속도)로 정확히 변환합니다. 위치는 경로를 따라 변환합니다.
  - 내장 라이브러리 두 개, 42종: Flow Basics 18종과 표준 easing 상수(Sine~Back) 24종. 빌드할 때 커브마다 그림을 만들어 넣었습니다.
  - 사용자 라이브러리는 저장, 삭제, 새 라이브러리, 내보내기/가져오기를 지원합니다.
  - 기존 키에서 커브를 읽어 오고, CSS `cubic-bezier()`를 복사하거나 붙여 넣을 수 있습니다. 미러(인/아웃 뒤집기)도 됩니다.
  - 적용 범위는 플레이헤드 구간, 모든 구간, 앞 구간, 뒤 구간이고 속성 필터를 걸 수 있습니다.
  - 0~1을 벗어나는 커브(오버슈트, 앤티시페이트)는 세 방식 중 고릅니다.
    - Clamp: 0~1로 자릅니다.
    - Speed: 1차원 값은 속도만으로 표현합니다.
    - Extra Keys: 값의 극점에서 de Casteljau 분할로 키를 추가해 정확히 재현합니다.
  - Elastic, Bounce, Spring, Steps는 하나의 큐빅으로 표현할 수 없어 프레임 키로 베이크합니다.
- **Keyfast**:
  - 원클릭 인/아웃 애니메이션: 네 방향 슬라이드, 스케일 업/다운, 회전, 페이드. 시작점은 플레이헤드 또는 레이어 끝이고, 길이, 이즈 강도, 레이어별 스태거, 페이드 동시 적용을 고릅니다.
  - 마스크 와이프(네 방향, 페더).
  - 키 편집: Ease In/Out, Easy Ease, Linear, Hold, 키 뒤집기, 단계 회전.
  - 레이어 순서 기준 스태거: 위→아래, 아래→위, 왼→오, 위쪽 먼저, 무작위. 레이어째 옮기거나 키만 옮길 수 있습니다.
  - 감쇠 오버슈트: 양, 횟수, 주기, 감쇠를 정합니다.
- **Loopy**:
  - 루프 종류는 Cycle, Ping-Pong, Offset(누적), Continue(끝 속도 유지)이고, 마지막 키 뒤, 첫 키 앞, 양쪽에 적용합니다.
  - Live 모드는 `loopOut`/`loopIn` 표현식을 겁니다. 표현식이 거부되면 같은 결과를 키로 베이크합니다.
  - 베이크는 레이어 끝까지 또는 N회 반복이며, 이즈를 보존하는 키 복사 방식입니다. Cycle의 끝값이 시작값과 다르면 AE처럼 매 반복에서 점프하며, 모든 프레임에서 값이 라이브 루프와 같습니다.
  - 생성기: Wiggle, Float, Orbit, Spin, Pendulum, Pulse, Blink, Bounce. 첫 키와 마지막 키를 같게 하고 접선을 맞춰 이음매 없이 반복됩니다.
- **JerryFlow 2 + JerryFlow 2 Transform**:
  - 패널은 두 클립(또는 한 클립)을 골라 컷 지점을 중심으로 Transform 이펙트의 파라미터를 키프레임합니다.
  - 전환 18종: Zoom In/Out, Spin L/R, Roll L/R, Whip 4방향, Stretch H/V, Shake, Flash, Pop, Glitch Jump, Zoom Spin, Push In.
  - 컷에서 속도가 이어집니다. 줌은 로그 속도까지 맞춥니다.
  - 미러/반복 가장자리 덕분에 축소, 회전, 이동 중에도 검은 테두리가 생기지 않습니다.
  - 줌, 회전, 방향 모션 블러(8/16/32탭 지터 샘플링)와 스펙트럼 색 분리를 씁니다.
  - 컷 위치는 들어오는 클립의 인 포인트 또는 플레이헤드(두 클립을 자름)입니다.
  - 다시 적용하면 기존 키를 교체합니다. 즐겨찾기가 있습니다.
- **React**:
  - 리피터는 실제 레이어 복제로 만듭니다: Linear, Grid, Radial, Spiral, Sphere(3D), Path(두 번째 레이어의 마스크 경로를 길이 기준으로 균등 배치). 원본 애니메이션도 함께 복사됩니다.
  - 개수와 배치는 언제든 다시 바꿀 수 있습니다(Update).
  - 이펙터 5종을 쌓아서 씁니다: Radial/Linear Falloff(필드 널), Random(시드, 양방향), Step(곡선 지수), Wave(주기, 속도).
  - 모디파이어: 이동(X, Y, Z), 회전, 스케일, 불투명도, 색(도형과 텍스트 채우기), 지연(복제본 키 이동).
  - 필드 널 애니메이션이나 Wave를 키로 베이크할 수 있습니다.
  - 두 배치(A, B)를 캡처해 스태거 순서(처음부터, 끝부터, 중앙부터, 무작위)로 모프할 수 있습니다.
- **Vybe**:
  - 파형 11종: Sine, Triangle, Square(가장자리 부드러움), Sawtooth, Ramp, Bounce, Pulse(폭), Smooth Noise, Random Steps(홀드), Elastic, Heartbeat.
  - 대상: Position X/Y/Orbit, Scale/X/Y, Rotation, Opacity, Anchor X/Y, 이름으로 찾는 이펙트 속성.
  - 조절: 진폭, 주파수, 위상, 레이어별 위상 오프셋, 무작위성(진폭/주파수/위상), Bias, 시작과 길이, 그로우 인, 페이드 아웃, 감쇠.
  - 라이브 표현식으로 걸고, 거부되거나 노이즈 계열이면 베이크합니다.
  - 프리셋 12종.
- **Deekay Tool**:
  - 2~3개 레이어(위팔, 아래팔, 손)를 화면 위치를 유지한 채 부모 연결하고, 손 위치에 IK 컨트롤러 널을 만듭니다.
  - 컨트롤러 애니메이션에서 2본 IK(코사인 법칙)를 프레임마다 풀어 회전 키로 베이크합니다. 굽힘 방향 반전, 자동 늘이기(아래 뼈 축 스케일), 손이 컨트롤러 회전을 따르는 옵션이 있습니다.
  - FK→IK 맞춤(컨트롤러를 손 위치로 키)을 지원합니다.
  - 2차 모션 베이크: Overlap(부모 회전을 늦게 따라감, 체인 아래로 갈수록 지연 증가), Drag(관절 가속도로 구동되는 각 스프링: 머리카락, 꼬리), Jiggle(위치 스프링), Swing Cycle(체인을 따라 이동하는 파동).
  - 포즈 라이브러리는 레이어 이름 기준이라 복제한 캐릭터에도 적용됩니다. 저장, 적용(키, 이즈), 미러, 삭제, 캐릭터 내보내기/가져오기를 지원합니다.
- **Joysticks 'n Sliders**:
  - 조이스틱(링+노브)이나 슬라이더를 만들거나, 기존 레이어를 컨트롤러로 지정합니다.
  - 구동할 레이어의 속성(트랜스폼, 이펙트, 또는 둘 다)을 Center, Left, Right, Up, Down 다섯 포즈로 캡처합니다.
  - 컨트롤러 위치(원형 범위 옵션)로 포즈를 성분별로 블렌드합니다.
  - 라이브 표현식으로 연결하거나 컨트롤러 키에서 베이크하며, 테스트 패드가 있습니다.
- **Limber (이펙트)**:
  - 루트점과 컨트롤러점으로 2본 IK 팔다리를 그립니다. 소프트 IK(완전히 펴질 때 튐 방지), 자동 늘이기, 단축 원근, IK/FK 각도 블렌드를 지원합니다.
  - 관절형에서 고무호스형까지 이어지는 테이퍼 경로로 그리고, 셀 셰이딩, 외곽선, 소매, 손/미튼/발, 가이드를 더합니다.
  - 어떤 레이어(보통 솔리드) 위에도 바로 그려져 리그가 필요 없습니다.
- **AutoSway (이펙트)**:
  - 퍼펫 핀 없이 레이어를 한쪽 뿌리에서 굽힙니다. 굽힘은 뿌리에서 끝으로 지연되어 전달됩니다.
  - 조절: 곡선 지수, 뿌리 강성, 배음, 바람 돌풍, 감쇠, 기울기, 모션 블러.
  - 수동 모드에서는 굽힘 각을 직접 키프레임합니다.
- **Soft Body 2 (이펙트, 포맷 3.2 컴퓨트)**:
  - GPU에서 질점 32개 링을 프레임당 4서브스텝으로 적분합니다. 가장자리 스프링, 기체 압력(면적 보존), 형상 매칭, 중력, 공기 저항, Follow/Hold 구동, 자동 흔들림(정상파)이 들어갑니다.
  - 충돌: 바닥, 벽, 천장, 그리고 키프레임할 수 있는 원/상자 충돌체 3개(반발, 마찰).
  - 레이어는 휴지 형상에서 변형된 링으로 매핑되어 함께 휩니다. 휴지 상태에서는 원본과 정확히 같습니다.
  - Quick 엔진은 시뮬레이션 없이 해석식 찌그러짐/흔들림을 계산합니다.

## 제외하거나 합친 것

| 원본 | 처리 | 이유 |
| --- | --- | --- |
| Railcut | 만들지 않음 | Premiere식 트랙 타임라인 확장입니다. AUREA는 자체 타임라인이 있고 스크립트에서 미디어 레이어의 시작 시점(startTime)을 바꿀 수 없어 리플/슬립/슬라이드를 원본처럼 만들 수 없습니다. 쓸 만한 부분(분할, 트림, 리플 삭제, 시퀀스)은 Media 묶음의 Rapid Reel Composer와 Workflow 묶음의 Add Time에 이미 있습니다. |
| Flow 1.4.2 | Flow에 통합 | 1.5.2와 기능이 겹치므로 패널 하나로 합쳤습니다. |
| JerryFlow V2 에셋 로더, 미니게임 | 제외 | 원본 에셋 팩에 의존하고 AUREA 작업과 관계가 없습니다. 전환 엔진과 즐겨찾기만 구현했습니다. |

## 한계(사실과 가정 구분)

- 사실: Deekay Tool의 IK와 2차 모션, React의 필드 애니메이션은 프레임별로 베이크합니다. 컨트롤러를 다시 움직이면 다시 베이크해야 합니다.
- 가정: AUREA 표현식 엔진이 어떤 함수까지 지원하는지 알 수 없습니다(문서에는 `wiggle(2, 10)` 예시만 있음). Loopy, Vybe, Joysticks 'n Sliders는 표현식을 먼저 걸어 보고, `expressionError`가 있으면 표현식을 지운 뒤 키로 베이크하고 그 사실을 알립니다. Joysticks의 라이브 모드가 쓰는 `thisComp.layer().transform.position`이 지원되는지도 모릅니다.
- 가정: Keyfast 와이프는 마스크 경로 키를 `maskPath.setValueAtTime`(있을 때) 또는 문서의 "애니메이션된 경로에 쓰면 플레이헤드에 키가 생긴다" 동작에 의존합니다. 둘 다 안 되는 버전이면 끝 모양만 남고 메시지로 알립니다.
- Soft Body 2: 컴퓨트 패스는 레이어 크기를 읽을 수 없으므로 **Layer Aspect (width / height)** 파라미터를 레이어 비율에 맞춰야 충돌과 형상이 정확합니다(기본값 16:9 = 1.7778). 미리보기는 30fps x 서브스텝으로 에뮬레이션됩니다.
- Flow 그림은 내장 42종만 있습니다. 직접 만든 커브는 가장 가까운 내장 커브 그림과 텍스트 플롯을 함께 보여 줍니다. AE의 영향도 최솟값(0.1%) 때문에 x1 또는 x2가 0인 커브는 처음 10% 구간에서 최대 0.1% 오차가 납니다.
- Loopy의 Cycle 베이크는 반복 지점에 1/1000초 떨어진 키를 둡니다. 프레임 위의 값은 라이브 루프와 같고, 그 사이 구간만 약 0.1% 다릅니다.

## 검증

- 13개 모두 빌드 검사(`build.py --suite animation`)를 통과했습니다: GLSL 컴파일, 매니페스트, 컨트롤 ID, 핸들러, 정규식 금지.
- 패널 9종은 모의 AUREA 환경(AE식 베지어 시간 이즈 평가 포함)에서 테스트를 통과했습니다:
  - Flow: 커브 값이 이론값과 일치하고, 오버슈트 분할이 정확합니다.
  - ChronoKeys: 리타임과 링크 4모드의 키 시점이 맞습니다.
  - Loopy: 루프 4종의 값과 생성기의 이음매가 맞습니다.
  - JerryFlow: 18종의 휴지값이 맞고, 재적용해도 키가 쌓이지 않으며, 로그 속도가 일치합니다.
  - React: 배치, 이펙터, 베이크, 모프가 동작합니다.
  - Vybe: 파형 11종의 베이크 값이 맞고, 표현식 결과가 베이크와 같습니다.
  - Deekay: IK 끝점이 컨트롤러와 0.5 px 이내로 일치합니다.
  - Joysticks: 블렌드 값이 맞고, 표현식 결과가 베이크와 같습니다.
- 셰이더 4종은 WebGL 미리보기로 렌더해 확인했습니다.
