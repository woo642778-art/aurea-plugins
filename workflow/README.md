# Workflow & Utilities for AUREA (패널 13종 + 이펙트 1종)

After Effects 워크플로 스크립트와 확장 패널(kbar, MoBar, Reach Pro, Motion Tools Pro, PrimeTools, Add Time, AE Global Renamer, Align Pro, Dupli-Kit, MoveAnchorPoint 4, Quick Delete & Reset, SwissKnife, Ukramedia Smart Bundle)의 기능을 AUREA 패널 플러그인(AureaScript)으로 독자 구현했습니다. Ukramedia 묶음의 Smart Patterns는 GLSL 이펙트로 만들었습니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 쓰지 않았습니다. 이름은 원본 이름과 같게 붙였고 AUREA 검색도 원본 이름으로 됩니다(상표권은 해당 권리자에게 있습니다). 원본 제작자와 관련이 없고 승인받지도 않았습니다.

![Smart Patterns preview](preview.jpg)

## 설치와 여는 법

1. `dist/`의 개별 `.aureaplugin` 파일이나 `dist/Workflow & Utilities Bundle.zip`(14개 묶음, 압축을 풀어서 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 패널은 이펙트 목록에 나오지 않습니다. 편집기 상단의 플러그인 메뉴(렌치 버튼)나 레이어 바의 아이콘 버튼으로 엽니다. 일부 도구는 레이어 메뉴에도 바로가기가 있습니다(MoBar: Easy Ease, Centre In Comp / MoveAnchorPoint 4: Anchor To Centre / Quick Delete & Reset: Quick Reset Transform).
4. Smart Patterns는 이펙트이며 **Plugins > Workflow Generate**에 나타납니다.

- 형식: 포맷 3.1, 버전 1.0.0. ID: `community.wsfx.<slug>`.
- 권한: kbar와 Reach Pro만 클립보드 권한을 요청합니다(툴바와 라이브러리 내보내기/가져오기용). 나머지는 권한이 없습니다.
- 모든 동작은 실행 취소 한 단계로 묶입니다.

## 목록

| 이름 | 대응 원본 | 파일 | 종류 | UI 컨트롤 | 크기 |
| --- | --- | --- | --- | --- | --- |
| kbar | kbar | `kbar.aureaplugin` | 패널 | 75 | 22 KB |
| MoBar | MoBar | `mobar.aureaplugin` | 패널 | 146 | 22 KB |
| Reach Pro | Reach Pro | `reach-pro.aureaplugin` | 패널 | 33 | 20 KB |
| Motion Tools Pro | Motion Tools Pro | `motion-tools-pro.aureaplugin` | 패널 | 65 | 21 KB |
| PrimeTools | PrimeTools | `prime-tools.aureaplugin` | 패널 | 42 | 19 KB |
| Add Time | Add Time | `add-time.aureaplugin` | 패널 | 15 | 18 KB |
| AE Global Renamer | AE Global Renamer | `ae-global-renamer.aureaplugin` | 패널 | 29 | 19 KB |
| Align Pro | Align Pro | `align-pro.aureaplugin` | 패널 | 27 | 18 KB |
| Dupli-Kit | Dupli-Kit | `dupli-kit.aureaplugin` | 패널 | 45 | 20 KB |
| MoveAnchorPoint 4 | MoveAnchorPoint 4 | `move-anchor-point.aureaplugin` | 패널 | 30 | 18 KB |
| Quick Delete & Reset | Quick Delete & Reset | `quick-delete-reset.aureaplugin` | 패널 | 23 | 18 KB |
| SwissKnife | SwissKnife | `swiss-knife.aureaplugin` | 패널 | 53 | 21 KB |
| Ukramedia Smart Bundle | Ukramedia Smart Bundle | `ukramedia-smart-bundle.aureaplugin` | 패널 | 35 | 20 KB |
| Smart Patterns | Smart Patterns (Ukramedia) | `smart-patterns.aureaplugin` | 이펙트 | 파라미터 23, 프리셋 10 | 8 KB |

## 공통 엔진

모든 패널은 같은 도구 라이브러리를 공유합니다. 명령 70개(키프레임, 타이밍, 레이어, 생성, 정렬, 익스프레션, 이펙트, 텍스트)가 한 레지스트리에 있어 kbar, MoBar, Reach Pro, Motion Tools Pro가 같은 명령을 같은 결과로 실행합니다.

- **레이어 경계**: 레이어 크기가 있으면 그 값을 쓰고, 없으면(텍스트, 셰이프, 이펙트가 붙은 레이어) 플레이헤드 시점에 해당 레이어만 켜서 렌더한 화면과 빈 화면을 비교해 실제로 그려지는 픽셀의 범위를 잽니다. 1024 px 렌더, 4 px 격자 탐색 후 가장자리 정밀 탐색이며 오차는 대략 1~3 px입니다. 회전과 스케일은 측정 동안 잠시 기본값으로 돌려 레이어 자체의 상자를 구합니다.
- **부모와 애니메이션**: 부모 체인을 따라 좌표를 변환하고, 애니메이션된 속성은 플레이헤드에 키를 만들거나 모든 키를 같은 양만큼 옮겨 움직임을 보존합니다. 키를 다시 쓸 때 템포럴 이즈를 복원합니다.

## 도구별 기능

- **kbar**: 사용자 정의 툴바 16개, 툴바마다 버튼 24개. 버튼 종류는 내장 도구, 이펙트 적용, 익스프레션 적용, 새 레이어, 속성 값 설정, 저장한 애니메이션 적용입니다. 선택 레이어의 애니메이션을 캡처해 버튼으로 저장할 수 있고, 툴바 전체를 클립보드 JSON으로 내보내고 가져옵니다.
- **MoBar**: Animate, Layers, Align, Expressions, Text 탭의 원클릭 도구, 검색과 최근 사용 목록, 숫자 카운터(시작/끝 값, 소수점, 천 단위 구분, 접두/접미, 이즈), 타자기 효과(글자/단어 단위, 커서 깜빡임).
- **Reach Pro**: 도구, 익스프레션, 스니펫, 저장 애니메이션을 한 검색창에서 찾아 실행합니다(이니셜 검색, 즐겨찾기, 최근 사용). 스니펫과 애니메이션 라이브러리는 내보내기/가져오기가 됩니다. 전체 화면 배치도 지원합니다.
- **Motion Tools Pro**: Animation, Organisation, Design, Custom 작업 공간의 16칸 그리드(Custom은 직접 구성), 동기화(맨 위 레이어가 기준: 값 복사, 지연을 둔 애니메이션 복사, 오프셋을 유지하는 익스프레션 링크), 속성 컬렉션(선택, 키, 값 설정, 오프셋), 컨트롤 널(위치, 스케일, 회전, 불투명도의 더하기/대체 모드).
- **PrimeTools**: 솔리드, 셰이프 13종, 텍스트, 널, 카메라, 라이트 생성(색, 이름, 선택 레이어 위, 플레이헤드 위치), 중앙 배치, 맞춤/채움, 앵커, 널 부모, 리셋, 블러/글로/채도/노출 이펙트 원클릭.
- **Add Time**: 플레이헤드에 시간 삽입(뒤의 키와 레이어 이동, 걸친 레이어 연장, 컴프 마커 이동, 컴프 길이 증가) 또는 플레이헤드 뒤 구간 삭제(구간 안 키 삭제, 뒤의 키 당김, 구간 안 레이어 유지 또는 삭제). 프레임/초 단위, 전체/선택 레이어, 잠긴 레이어 제외.
- **AE Global Renamer**: 레이어(선택 또는 전체, 종류 필터)나 컴프 마커의 일괄 이름 변경. 패턴 토큰 `{name}` `{n}` `{index}` `{type}` `{text}` `{time}`, 찾기/바꾸기(대소문자 구분 선택), 번호(시작, 증가, 자릿수, 아래부터), 접두/접미, 앞뒤 글자 제거, 대소문자 변환, 실시간 미리보기.
- **Align Pro**: 6방향 정렬과 양방향 중앙, 중심/간격/가장자리 분배, 고정 간격. 기준은 선택 영역, 컴프, Title Safe(10%), Action Safe(5%), 처음/마지막 선택 레이어(키 오브젝트). 경계는 자동, 렌더 픽셀, 레이어 크기 중 선택.
- **Dupli-Kit**: 선, 격자, 원/호(방향 맞춤), 무작위 영역 패턴 복제. 복제본마다 회전, 스케일, 불투명도, 시간 오프셋 증가, 위치/회전/스케일/불투명도/색/시간 무작위화(시드), 컨트롤 널 부모. 시간 배치 탭: 연속 배치(구간에 맞춰 자르기), 시작만 엇갈리기, 길이 유지 분산.
- **MoveAnchorPoint 4**: 9점 그리드, 사용자 지정 %, 컴프 중앙, 부모 앵커, 미세 이동. 각 레이어 상자 또는 선택 전체 상자(공통 피벗). 레이어는 화면에서 제자리에 있습니다(애니메이션된 앵커와 위치 포함).
- **Quick Delete & Reset**: 키프레임(플레이헤드 값 유지), 이펙트, 마스크, 익스프레션, 컴프 마커 삭제, 비활성 이펙트/익스프레션만 삭제, 이펙트와 익스프레션 켜기/끄기, 트랜스폼 리셋, 전체 리셋. 선택 레이어 또는 컴프 전체.
- **SwissKnife**: 레이어 순서(반전, 섞기, X/Y/이름/시작 시점 정렬), 애니메이션 오프셋(순서 5종, 간격 곡선 5종), 패럴랙스(3D 깊이 분산과 화면 크기 보정, 이동 카메라 / 2D 컨트롤 널 익스프레션), 돌출(어두워지는 복제 레이어 적층, 2D 또는 Z축), 슬라이드쇼(컷, 크로스페이드, 페이드+줌, 슬라이드, 푸시), 지연 링크(기준 레이어 또는 체인).
- **Ukramedia Smart Bundle**: Smart Bounce(키 이후 탄성/바운스 오버슈트 키 생성), BOUNCr(낙하와 튕김, 탄성, 착지 찌그러짐), Smart Highlighter(텍스트 뒤 마커/밑줄/취소선이 닦이듯 나타남), ARROWd(두 레이어 사이를 휘어 이동하며 진행 방향을 가리키는 화살표).
- **Smart Patterns**: 줄무늬, 점, 체커, 격자, 지그재그, 물결, 삼각형, 육각형, 다이아몬드, 플러스, 링, 사각 외곽선 12종. 셀 크기, 두께, 각도, 행 오프셋, 스크롤, 회전, 셀별 맥동, 잉크 그라디언트, 배경, 합성 5종(레이어 안, 위, 곱하기, 매트, 패턴만). 화면 미분 기반 안티앨리어싱.

## 구현하지 않은 도구와 이유

| 원본 | 처리 | 이유 |
| --- | --- | --- |
| FXConsole | 제외 | AUREA에 이펙트 검색이 이미 있고, 플러그인 API로 이펙트 목록을 읽을 수 없어 더 나은 대체를 만들 수 없습니다. 명령 검색은 Reach Pro와 MoBar에 있습니다. |
| Reach AEssential Kit | Reach Pro에 통합 | 별도 기능 범위를 확인하지 못했습니다. 검색 실행 기능은 Reach Pro에 들어 있습니다. |
| Project Sorter | 제외 | AUREA 스크립트 API에 프로젝트 폴더와 항목 API가 없습니다. |
| NESLayers, EZ Tools | 보류 | 기능을 확인할 자료를 찾지 못했습니다(I do not know). 기능을 알려 주시면 만들겠습니다. |
| Rollback8 Pro | 9번(레트로) 카테고리로 이동 | 스크립트가 아니라 Super 8 필름 룩이므로 셰이더 이펙트로 만듭니다. |
| Motion Tools Pro의 사용자 코드 편집기, Smart Import | 제외 | AureaScript에 eval과 파일 가져오기 API가 없습니다. |

## 알려진 한계

- **기기 검증**: 모든 패널은 Node 기반 모의 API에서 핸들러 존재, 70개 명령 실행, 도구별 결과값(정렬 좌표, 키 시간, 이름, 마커 등) 테스트를 통과했지만, 실제 AUREA 기기에서는 아직 실행해 보지 않았습니다.
- **렌더 기반 경계**: `renderFrame`이 레이어를 켜고 끈 화면을 정확히 돌려준다는 가정에 의존합니다. 블렌드 모드나 화면 전체를 덮는 이펙트가 붙은 레이어는 경계가 컴프 전체로 잡힐 수 있습니다. 이때는 경계 옵션을 Layer Size Only로 바꾸면 됩니다.
- **익스프레션**: 패럴랙스 2D, 지연 링크, 동기화 링크는 `thisComp.layer("...").transform.<속성>.valueAtTime()` 구문을 씁니다. AUREA 레이어 속성 익스프레션이 이 구문을 모두 지원하는지는 확인하지 못했으므로, 실행 후 `expressionError`를 읽어 오류 문구를 그대로 표시합니다.
- **선택 순서**: API가 선택 순서를 주지 않으므로 "기준 레이어"는 항상 맨 위 레이어입니다.
- **API에 없는 기능**: 선택한 키프레임만 대상으로 하는 동작, 레이어 마커, 프리컴프, 파일 저장은 할 수 없습니다. 키프레임 도구는 플레이헤드 위치의 키 또는 전체 키를 대상으로 합니다.
- **3D 위치**: SwissKnife 3D 패럴랙스는 3D 레이어의 위치가 3개 값을 받는다고 가정합니다.
- **색 무작위화와 하이라이트 색**: 레이어 `fillColor` 속성이 있는 텍스트와 셰이프에만 적용됩니다.
