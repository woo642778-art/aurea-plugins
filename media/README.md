# Media & Production Tools for AUREA (패널 4종 + 이펙트 3종)

After Effects 미디어/제작 도구(Motion Bro, Battle Axe Overlord, Cyclops, Rapid Reel Composer, TheAnimeScripter, Uwu2x)의 기능 가운데 AUREA에서 실제로 동작할 수 있는 부분을 AUREA 패널 플러그인(AureaScript)과 GLSL 이펙트로 독자 구현했습니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 쓰지 않았습니다. 이름은 원본 이름과 같게 붙였고 AUREA 검색도 원본 이름으로 됩니다(상표권은 해당 권리자에게 있습니다). 원본 제작자와 관련이 없고 승인받지도 않았습니다.

![Motion Bro Transitions preview](preview.jpg)

미리보기: Motion Bro Transitions 30종을 진행률 40%에서 렌더한 모습입니다(2번 Dip To Color는 이 시점에 흰색으로 덮인 상태).

## 설치와 여는 법

1. `dist/`의 개별 `.aureaplugin` 파일이나 `dist/Media & Production Tools Bundle.zip`(7개 묶음, 압축을 풀어서 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 패널(Motion Bro, Overlord, Cyclops, Rapid Reel Composer)은 편집기 상단의 플러그인 메뉴(렌치 버튼)로 엽니다.
4. 이펙트는 **Plugins > Media Transitions**(Motion Bro Transitions)와 **Plugins > Media Restore**(TheAnimeScripter, Uwu2x)에 나타납니다.

- 형식: 포맷 3.1, 버전 1.0.0. ID: `community.mdfx.<slug>`.
- 권한: Motion Bro는 클립보드(프리셋 내보내기/가져오기), Overlord는 클립보드와 파일(SVG 읽기, 마스크를 SVG로 내보내기)을 요청합니다. 나머지는 권한이 없습니다.
- 패널 동작은 모두 실행 취소 한 단계로 묶입니다.

## 목록

| 이름 | 대응 원본 | 파일 | 종류 | 구성 | 크기 |
| --- | --- | --- | --- | --- | --- |
| Motion Bro | Motion Bro | `motion-bro.aureaplugin` | 패널 | 전환 30, 애니메이션 14, 강조 8, 사용자 프리셋 | 23 KB |
| Motion Bro Transitions | Motion Bro (전환 엔진) | `motion-bro-transitions.aureaplugin` | 이펙트 | 파라미터 24, 프리셋 30 | 12 KB |
| Overlord | Battle Axe Overlord | `overlord.aureaplugin` | 패널 | SVG 가져오기, 마스크 내보내기 | 26 KB |
| Cyclops | Cyclops | `cyclops.aureaplugin` | 패널 | 상자, 모션 패스, 라벨, 와이어프레임 | 21 KB |
| Rapid Reel Composer | Rapid Reel Composer | `rapid-reel-composer.aureaplugin` | 패널 | 마커, 컷, 트림, 리플 삭제, 시퀀스 | 21 KB |
| TheAnimeScripter | TheAnimeScripter | `theanimescripter.aureaplugin` | 이펙트 | 7패스, 파라미터 15, 프리셋 9 | 42 KB |
| Uwu2x | Uwu2x | `uwu2x.aureaplugin` | 이펙트 | 7패스, 파라미터 7, 프리셋 8 | 42 KB |

## 도구별 기능

- **Motion Bro (패널)**: 공통 설정(길이, 이즈 5종: Linear, Ease, Strong, Snappy, Anticipate, 방향, 거리, 오버슈트, 레이어 간 스태거, 페이드, 색)을 한 번 정하면 세 탭에 모두 적용됩니다. Transitions 탭은 선택한 두 레이어 중 위 레이어에 Motion Bro Transitions 이펙트를 걸고, 파라미터를 설정하고, 진행률을 0에서 100으로 키프레임하고, 아래 레이어를 Incoming 입력으로 연결하고, 위 레이어를 전환 끝에서 자릅니다. Animations 탭은 Fade, Slide, Scale Up, Pop, Spin, Drop, Blur, Rise, Zoom Large, Swing, Elastic, Flash, Stretch, Typewriter 14종의 인/아웃 애니메이션을 트랜스폼 키프레임으로 만듭니다. Emphasis 탭은 Pulse, Shake, Wiggle, Heartbeat, Jello, Spin 360, Float, Blink 8종입니다. My Presets는 현재 설정을 저장, 적용, 삭제하고 클립보드 JSON(`motionbro-aurea` 형식)으로 내보내고 가져옵니다.
- **Motion Bro Transitions (이펙트)**: Crossfade, Dip To Color, Push, Slide Over, Linear Wipe, Clock Wipe, Circle Iris, Polygon Iris, Zoom Through, Whip Pan, Spin Zoom, Blinds, Checker, Pixelate, Glitch Slices, RGB Split, Light Leak, Luma Fade, Ripple, Swirl, Card Flip, Doors, Tiles Scale, Burn Dissolve, Star Iris, Morph Displace, Stretch, Kaleido, Blur Dissolve, Flash Cut 30종. 타이밍은 Auto(시작, 길이, 이즈를 숫자로 지정하면 키프레임 없이 동작)와 Progress(직접 키프레임) 두 방식이며 역방향 재생이 됩니다. 방향, 중심, 모션 블러(12탭 지터 샘플링: 방향, 줌, 회전), 강도, 개수, 다각형 변 수, 페더, 가장자리 폭과 발광, 부드러움, 루마 반전, 플래시, 홀드, 무작위성과 시드, 색을 조절합니다.
- **Overlord**: SVG 파일이나 클립보드의 SVG 텍스트를 읽어 AUREA 레이어로 만듭니다. 자체 XML/CSS 파서가 `class` 스타일, 상속되는 `fill`과 곱해지는 불투명도, `transform`(matrix, translate, scale, 중심 회전, skew)을 처리합니다. 경로 명령 MLHVCSQTAZ(상대 좌표 포함)와 원호(큐빅 베지어로 변환), rect(둥근 모서리), circle, ellipse, polygon, polyline을 지원합니다. 만드는 방식은 도형마다 한 레이어, 그룹+색마다 한 레이어, 전체 한 레이어 중 선택이고, 배치는 컴프 비율 맞춤, 정확한 배율, viewBox 그대로 중 선택입니다. SVG 그룹은 부모 널이 됩니다. 구멍이 있는 복합 경로는 감기 방향으로 빼기 마스크를 만들고 evenodd 규칙이면 difference 마스크를 씁니다. 반대 방향으로 선택 레이어의 마스크를 SVG로 바꿔 클립보드에 넣습니다.
- **Cyclops**: 제작 과정(BTS) 화면용 오버레이를 만듭니다. 선택 레이어마다 대상에 부모 연결된 상자(외곽선, 모서리 핸들, 앵커 표시)를 그리고 널은 100 px 상자로 표시합니다. 위치 키프레임이 있으면 리본 형태의 모션 패스, 키프레임 점, 프레임 눈금을 그립니다. 레이어 이름 라벨을 붙이고 레이어 종류별로 색을 나눕니다. 와이어프레임 모드는 원본 그림을 숨기거나 어둡게 하고 상태를 저장해 되돌립니다. 오버레이 전체 켜기/끄기와 삭제(`Cyclops: ` 접두 레이어)가 있습니다.
- **Rapid Reel Composer**: 마커 추가, N프레임 또는 N초마다 자동 마커(Lazy), 마커 지우기, 마커 목록과 이동. 자르기는 In-Out 마커 쌍 방식 또는 모든 마커에서 자르고 전체/홀수/짝수 조각만 남기는 방식이며 조각 번호를 붙입니다. 플레이헤드에서 분할, 인/아웃을 플레이헤드, 이전/다음 마커, 플레이헤드를 둘러싼 마커 구간으로 트림. 플레이헤드 아래 클립 삭제와 리플, 미디어가 아닌 레이어의 순차 배치(겹침 지정), 컴프 길이 맞춤.
- **TheAnimeScripter (이펙트)**: 원본은 RIFE 보간, 업스케일, 중복 프레임 제거를 하는 외부 AI 도구입니다. 이 플러그인은 그중 화질 복원 부분만 6단계 GPU 파이프라인으로 구현했습니다. 블록 제거와 가이드 양방향 노이즈 제거, 디밴딩(디더 포함), 가상 입력 배율 기준의 가장자리 방향 Lanczos 재구성(회전 커널 3/5회 TTA), 배율에 비례하는 2회 쇼크 필터 디블러, 선 진하게/가늘게, CAS 샤픈 순이며 결과/분할/차이 보기와 혼합량을 제공합니다.
- **Uwu2x (이펙트)**: waifu2x 계열 업스케일러의 조작 방식을 따랐습니다. 스타일(Artwork, Photo), 노이즈 감소(None부터 Highest), 배율(1x, 1.5x, 2x, 4x), TTA 품질, 샤픈, 보기 모드. 같은 복원 파이프라인을 씁니다.

## 구현하지 않은 도구와 이유

| 원본 | 처리 | 이유 |
| --- | --- | --- |
| AE Viewer Pro | 제외 | 미디어 브라우저/가져오기 도구입니다. AUREA 스크립트 API에 미디어 가져오기가 없고 AUREA 자체 가져오기 화면이 같은 역할을 합니다. |
| imgPaster | 제외 | 클립보드 이미지를 레이어로 붙여 넣는 도구입니다. 플러그인 클립보드는 텍스트만 읽고 이미지 레이어를 만드는 API가 없습니다. |
| Pro IO | 제외 | 렌더 대기열, 감시 폴더, 가져오기 도구입니다. 렌더/내보내기와 파일 가져오기 API가 없고 AUREA 내보내기가 이미 있습니다. |
| Anubis | 제외 | MP4 내보내기 도구입니다. 내보내기 API가 없고 AUREA가 MP4를 직접 내보냅니다. |
| GifGun | 제외 | GIF 내보내기 도구입니다. 내보내기 API가 없습니다. |

## 알려진 한계

- **기기 검증**: 패널 4종은 Node 기반 모의 API에서 핸들러 존재와 결과값(SVG 파싱 좌표, 마스크 모드, 부모 구조, 오버레이 상자 위치, 마커와 컷 시간 등) 테스트를 통과했고, 이펙트 3종은 WebGL 미리보기로 컴파일과 출력을 확인했습니다. 실제 AUREA 기기에서는 아직 실행해 보지 않았습니다.
- **Motion Bro 전환 연결**: 플러그인 이펙트를 스크립트로 추가할 수 있는지(`addEffect`에 플러그인 ID를 넘기는 방식) 확인하지 못했습니다. 실패하면 패널이 안내 문구를 띄우며, 위 레이어에 Motion Bro Transitions를 한 번 직접 적용하면 그다음부터 패널이 값을 설정합니다. Incoming 레이어 입력을 스크립트로 지정하는 방식도 확인하지 못했으므로 세 가지 형식을 차례로 시도하고, 모두 실패하면 아래 레이어가 투명 부분으로 비쳐 보이는 방식으로 동작합니다(대부분의 전환은 그대로 보이지만 Incoming을 직접 변형하는 Push, Zoom Through 등은 지정했을 때가 정확합니다).
- **Overlord**: 결과는 원본처럼 셰이프 레이어가 아니라 마스크가 걸린 솔리드입니다(AureaScript에 셰이프 경로 편집 API가 없음). 선(stroke), 그라디언트, 텍스트, 이미지, 필터는 건너뛰고 개수를 알려 주며, 그라디언트 채움은 회색으로 대신합니다. Illustrator와의 실시간 주고받기(push/pull)는 할 수 없으므로 SVG로 내보낸 파일을 씁니다.
- **Rapid Reel Composer**: 스크립트에서 레이어 시작 시점이 읽기 전용이라 영상/오디오 레이어의 리타임과 리플 이동은 미디어가 아닌 레이어에만 적용됩니다(미디어는 인/아웃 트림으로 처리). 오디오 볼륨 조절과 조정 레이어 생성은 API가 없어 넣지 않았습니다.
- **TheAnimeScripter, Uwu2x**: 이펙트는 한 프레임 안에서 픽셀을 다루므로 프레임 보간, 중복 프레임 제거, 출력 해상도 증가는 할 수 없습니다. 업스케일은 이미 확대된 저해상도 소스를 컴프 해상도에서 다시 선명하게 재구성하는 방식입니다. AI 모델이 아니므로 뭉개진 세부를 새로 만들어 내지는 못하고, 날카로운 고해상도 원본에 4x를 쓰면 헤일로가 생길 수 있습니다(배율을 소스에 맞게 고르세요).
- **Uwu2x 원본 기능**: 원본의 정확한 기능 목록을 확인할 자료를 찾지 못했습니다(I do not know). 이름으로 미루어 waifu2x 계열이라고 가정하고 만들었습니다. 실제 기능을 알려 주시면 맞추겠습니다.
