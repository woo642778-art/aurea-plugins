# 배치 7: 도구류 panel 446개 (패널 API 어댑터)

작성: 2026-12-27. 범위: STATE.md 배치 7. STATE.md 수정, 푸시, 설치,
Drive 동기화는 하지 않았다. 수치 원본:
`editor/converted-panels/inventory.json`,
`editor/render/panel-sim-results.json`.

**한 줄 요약**: panel 446개 전부를 에디터 패널 형식으로 변환했고
(ID/순서/핸들러/스크립트 보존 검증 446/446), 호스트 패치
`0010-panel-adapter.patch`로 컨트롤 렌더링 + QuickJS 스크립트 실행 +
레이어/프로젝트 API 매핑을 구현했다. 오프라인 시뮬레이션에서
onOpen 152/152, 전체 핸들러 4,554/4,638(98.2%)가 기본값으로 실행됐다.
Kotlin 컴파일·디바이스 렌더는 이 환경에서 검증하지 못했다(not-run).

패치 번호 주의: 지시는 `0007-panel-adapter.patch`였으나 병행 배치가
0007(catalog-ui, audio-dsp)·0008·0009(color-lut)를 먼저 가져가서
충돌을 피하려고 `0010-panel-adapter.patch`로 만들었다. 0001–0008
적용 후 적용 검증 완료. (0009-color-lut는 현재 패치 순서에서
effects.cpp 충돌로 적용 실패 상태였다 — 이 배치 범위 밖, 부모 통합
시 순서 조정 필요. 패널 패치는 color-lut 없이도, 있어도 무관한
파일만 건드린다.)

## 1. 전수 인벤토리 (446개)

발견 규칙은 `tools/convert.py`와 동일하다(`plugins/` + `claude-src/`,
`_excluded*` 제외). 카탈로그 인덱스 기준 panel 446개와 일치한다.

- 카테고리: Scripts & Extensions 211, Premiere Pro 68, aescripts 45,
  DaVinci Resolve 41, AE Native 14, Ebberts+Zucker 12, AEJuice 11,
  mamoworld 7, Battle Axe 6, Mt. Mograph 5, Creative Impatience 5,
  Video Copilot 3, Zaxwerks 3, 그 외 13개 카테고리 18개.
- 컨트롤 16,649개, 13종: button 4,610 / slider 3,104 / choice 2,017 /
  toggle 1,602 / section 1,215 / text 1,171 / row 816 / label 739 /
  ruler 457 / color 405 / tabs 327 / list 180 / image 6.
  컨트롤 ID 중복 패널 0개.
- 핸들러 참조 4,993개(onClick 4,610 / onChange 150 / onSelect 74 /
  onOpen 152 / action call 7), 패널별 고유 핸들러 4,638개. 정적
  검사로 전부 스크립트에 정의돼 있음을 확인(누락 0).
- actions 116개(placement: editor.menu/layer.toolbar 등), 패널
  placement: editor.panel 446 / home.tab 105 / editor.fullscreen 2.
- permissions 선언: clipboard 318개, files 2개, 선언 없음 128개.
- 스크립트: 전부 `main.js` 1개, 합계 16,638,978바이트. ES5 스타일
  (var/function, 화살표·class·async·fetch·require 없음).

### 스크립트 API 실사용 (문자열·주석 제거 후 전수 수집)

전역은 `aurea.*`가 아니라 AE식 `app`/`ui`/`storage`/`clipboard`다.

| API | 호출 수 | 사용 패널 |
|---|---:|---:|
| `ui.get` / `ui.set` | 6,607 / 4,028 | 446 / 168 |
| `ui.setText` / `ui.alert` / `ui.toast` | 889 / 638 / 522 | 428 / 386 / 373 |
| `ui.setItems` / `ui.progress` / `ui.setVisible` / `ui.setImage` / `ui.setLabel` | 248 / 87 / 14 / 11 / 2 | 143 / 42 / 3 / 11 / 2 |
| `app.project.activeItem` | 738 | 446 |
| `app.beginUndoGroup` / `app.endUndoGroup` / `app.alert` | 426 / 463 / 84 | 417 / 417 / 42 |
| `storage.get` / `storage.set` / `storage.remove` | 536 / 470 / 1 | 276 / 281 / 1 |
| `clipboard.writeText` / `readText` (+get/setText 별칭) | 475 / 15 (+3/+3) | 322 (합산) |

객체 메서드(도메인): `setValue` 3,639(445패널),
`setValueAtTime` 2,028, `valueAtTime` 703, `keyTime` 793,
`keyValue` 443, `setTemporalEaseAtKey` 557,
`setInterpolationTypeAtKey` 443, `nearestKeyIndex` 136,
`removeKey` 260, `property` 610, `layer` 481, `addMarker` 559,
`duplicate` 424, `remove` 117, `moveTo` 192, `addSolid` 401,
`addShape` 396, `addNull` 392, `addText` 354, `addCamera` 49,
`addLight` 47, `addMask` 15, `addEffect` 283(165패널),
`renderFrame` 94(52패널). 능력별 패널 수: marker 406, clipboard
322, expression 316, storage 281, mask 178, addEffect 165,
audioLevels 138, renderFrame 52, camera/light 46.

스크립트 본문에 남은 AUREA 제약 흔적(새 호스트에서 여는 대상):
파일 쓰기/탐색 불가, 인코더 API 없음, 클립보드 권한 꺼짐, 폰트
읽기 전용, precompose 없음, 전역 핫키 등록 불가, 네트워크/다운로드
없음, comp 마커 이동 불가, 미디어 레이어 시간 이동 불가.

## 2. 변환기 (`editor/tools/convert_panels.py`)

`converted-panels/<id>.json` 446개 + `index.json` + `inventory.json`
(재생성 가능 생성물, `converted/`와 같은 취급). 형식
`aurea-panel/1`: id/name/version/category/description/permissions,
panels(컨트롤 트리 원본 그대로), actions, handlers(참조 목록),
script(원본 소스 임베드 + sha256), api(전역 체인·메서드·속성·
addEffect 키·능력), x-compat(sourceFolder, controlIds 순서,
controlTypes, issues).

검증: 변환 시마다 원본과 대조해 패널/컨트롤 트리·actions·
permissions·컨트롤 ID 순서·핸들러 집합·스크립트 소스/sha256
보존을 확인하고, `--check`로 디스크 출력 재검증(446/446 ok).
카탈로그 통합: `build_catalog.py --extra editor/converted-panels`로
돌리면 panel 446개가 pending→available로 넘어가는 것을 확인했다
(전체 3,116 중 available 3,001, 남은 pending은 audio 115).
실제 catalog-index 재생성은 부모 통합 몫이라 하지 않았다.

## 3. 호스트 패치 (`0010-panel-adapter.patch`, 12파일 +3,268줄)

베이스 AbsentMotion v5.7.1(Apache-2.0, LICENSE/NOTICE 보존, 수정
파일 변경 표시, 상표 미사용). 신규 파일:

- `shared/assets/panels/panel_shim.js` — `editor/tools/panel_shim.js`
  와 동일본(적용 후 diff로 확인). 스크립트 전역
  app/ui/storage/clipboard/editor/prompt/confirm/alert +
  KeyframeEase/KeyframeInterpolationType + Date 폴리필(호스트
  QuickJS 컨텍스트에 Date 인트린식이 없음)을 제공한다.
- `panels/PanelDefinition.kt` — 변환본 파싱, 컨트롤 트리, 기본값.
- `panels/PanelSnapshot.kt` — Scene→스냅샷 JSON. AE 단위 변환
  (초, 위치 px, 스케일/불투명도 %, 회전 도, 색 [r,g,b]), 키프레임
  절대 ms, 이펙트 파라미터는 카탈로그 정의 기본값과 병합.
- `panels/PanelOps.kt` — 심이 기록한 ops를 Scene에 순서대로 적용.
  조정 레이어는 호스트 backdrop-lift 이펙트(`absent.backdrop`)로
  매핑한다(lift 뒤 이펙트가 아래 합성에 걸리는 호스트 메커니즘 =
  조정 레이어 의미론). lift는 스크립트에 숨기고 이펙트 인덱스를
  보정한다.
- `panels/PanelSession.kt` — `am.panel.*` 호스트 콜 33개 디스패치,
  권한 게이트, 패널별 storage 파일, 클립보드.
- `panels/PanelRunner.kt` — 기존 QuickJS 런타임(tool_core/ToolJs)
  재사용. 소스 = shim + `__panelScript(){ main.js; return 핸들러맵 }`
  (최상위 초기화 코드가 브리지 연결 뒤에 돌도록 래핑; 실제로
  onOpen을 최상위에서 호출하는 패널 23개가 이래야 동작했다).
- `ui/editor/panels/CompatPanelSheet.kt` — 컨트롤 13종 전부
  렌더링(button/slider/choice/toggle/section/tabs/row/text/label/
  ruler/color/list/image), 다이얼로그·파일 피커 래치, 커밋을
  `EditorState.oneStep` undo 한 단계로 적용, renderFrame은
  `engine.stillPng`, 평균색/픽셀 샘플링.

수정 파일: `CompatCatalog.panelDefinition`(팩에서 패널 정의 지연
로드+해시 검증), `CompatCatalogBrowser`(panel 항목은 이펙트 적용이
아니라 패널 시트 열기), `EffectBrowser`/`EditorState.compatPanelId`/
`EditorScreen.CompatPanelHost` 배선.

실행 모델: 핸들러마다 새 QuickJS 컨텍스트. 심은 컴프 스냅샷의
동기 미러를 AE식 객체로 노출하고 변경을 ops로 기록해
endUndoGroup 깊이 0, 장면 의존 부수효과(renderFrame/export/저장)
직전, 핸들러 종료 시점에 커밋한다. 핸들러가 던지면 미커밋 ops는
버려진다(undo 원자성). 생성 레이어 임시 ID는 커밋 응답 idMap으로
재매핑한다. 상태 지속은 JS 전역이 아니라 storage가 맡는다.

### AUREA에서 막혔던 API를 여는 인터페이스 (`editor.*`)

스크립트가 아직 호출하지 않는 신규 표면이라 심+호스트 양쪽에
정의했다. 파일 피커/저장과 내보내기는 시스템 피커·내보내기
시트를 거치므로 사용자 제스처가 동의다(선언 권한 불필요).

- `editor.files.pick/readText/saveText/saveFrame/importMedia`
  — 문서 피커, 텍스트 읽기/쓰기, 프레임 PNG 저장, 미디어 가져오기.
- `editor.renderQueue.add/list/remove` — 큐는
  `filesDir/panel-render-queue.json`에 지속, add 시 기존 내보내기
  시트를 열어 코덱/해상도를 사용자가 확정한다(인코딩 자체는 기존
  익스포터 몫).
- `editor.export.codecs/video/frame` — 코덱 목록(video/gif/frame/
  sequence/audio), video는 렌더큐 경유, frame은 즉시 PNG 저장.
- `editor.project.save/info`, `clipboard.writeImage/readImage`
  (write는 프레임 이미지 클립보드 구현, read는 스텁 — 아래 표).
- comp 마커: 북마크+댓글 attr로 이동/삭제 가능해짐. 폰트: text
  레이어 font 쓰기 가능. 미디어 레이어 시간 이동: inPoint/outPoint
  쓰기 허용(호스트 lockRefusal이 잠긴 레이어만 막음).

## 4. API 커버리지

| 영역 | 상태 | 비고 |
|---|---|---|
| ui.get/set/setText/setItems/setImage/setVisible/setLabel/alert/toast/progress | 지원 | setItems detail, image 프레임 표시 포함 |
| app.project.activeItem/name/numItems/items, begin/endUndoGroup, app.alert | 지원 | undo 그룹 = 커밋 단위 |
| storage.get/set/remove | 지원 | 패널별 JSON 파일, `get(key, 기본값)` 형태 포함 |
| clipboard.writeText/readText (+별칭) | 지원 | 선언 권한 318개만; 미선언은 예외(스크립트 try/catch 전제) |
| clipboard.writeImage | 지원 | 렌더 프레임 파일 경유 |
| clipboard.readImage | 스텁 | null 반환; 이미지 붙여넣기는 files.pick/importMedia 경로 |
| prompt/confirm/alert 전역 | 지원 | 다이얼로그+래치로 스크립트 스레드 블록 |
| 컴프: name/width/height/frameRate/time/numLayers/allLayers/selectedLayers/layer()/markers/addMarker/removeMarker/renderFrame | 지원 | duration 쓰기는 기록만(호스트는 레이어 끝에서 파생) |
| 레이어 필드: name/inPoint/outPoint/startTime/duration/selected/enabled/locked/parent/blendMode/adjustment/guideLayer/labelColor/stretch/threeD/text/fontSize/font/fillColor/strokeColor | 지원 | guide/stretch/threeD는 attr 기록(렌더 의미 없음) |
| 레이어 생성: addSolid/addShape/addNull/addText/addCamera/addLight, duplicate/remove/moveTo(Beginning/End/Before) | 지원 | shape는 rect+size, camera fov/light intensity·color prop |
| 프로퍼티: value/setValue/valueAtTime/setValueAtTime(s)/numKeys/keyTime/keyValue/nearestKeyIndex/removeKey | 지원 | 변환·이펙트·명명 prop·sourceText |
| 이징: setTemporalEaseAtKey/keyIn·OutTemporalEase/setInterpolationTypeAtKey | 지원(근사) | influence→cubicBezier 변환, speed는 복원 불가(0 보고) |
| expression/expressionEnabled | 스텁 | 프로퍼티 노드에 저장·라운드트립만, 평가 엔진 없음 |
| addEffect/effect()/effects/property(id) | 지원 | 카탈로그 정의로 인스턴스 생성, 이름 매칭 폴백 |
| 마커(레이어) | 스텁 저장 | panelMarkers 자식 JSON, 타임라인 표시 없음 |
| 마스크 addMask/masks/path/feather 등 | 스텁 저장 | panelMasks JSON, 렌더링 없음(호스트 마스크는 clipping 레이어 방식) |
| audioLevels | 스텁 | 오디오 레이어에 [0,0]; 실제 레벨 분석 없음 |
| renderFrame/average/pixel | 지원 | stillPng + 평균색/픽셀 |
| editor.files/renderQueue/export/project | 지원(인터페이스) | 위 3장; 인코딩 확정은 내보내기 시트 |
| 네트워크/fetch, 전역 핫키, precompose, 외부 스크립트 실행 | 미지원 | 샌드박스 유지; precompose는 parent 그룹으로 대체(기존 스크립트 동작) |
| home.tab(105)/editor.fullscreen(2) placement, actions 메뉴 배치 | 미지원 | editor.panel 경로만 배선; 카탈로그 브라우저에서 열림 |

## 5. 검증 (pass / fail / not-run)

- 변환 446/446, 보존 검증 pass (`convert_panels.py --check`).
- 스크립트 문법: shim+래핑 소스 컴파일 446/446 pass
  (`tools/panel_sim.mjs`, Node vm; 호스트 QuickJS와 동일 소스).
- 오프라인 시뮬레이션(가짜 호스트, 텍스트+도형+비디오+오디오+널
  레이어, 선택 2개, 기본 컨트롤 값):
  - onOpen 152/152 pass.
  - 전체 핸들러 4,554/4,638 pass(98.2%). 실패 84건은 대부분
    전제조건 오류("Choose a collection", "Build a grid first" 등
    목록 선택·선행 작업 요구)이며, 심 결함으로 확인된 것은
    수정했다(storage 기본값, KeyframeEase, fillColor.setValue).
  - 대표: NESLayers onOpen, BeatEdit createMarkers(ops 20),
    AE Viewer Pro viewPreview(renderFrame), FXConsole onOpen,
    Project Sorter sorterSort — 전부 pass.
- 카탈로그 `--extra` 통합 pass (panel 446 available).
- 패치 적용: v5.7.1 + 0001–0008 + 0010 순서 적용 pass, shim
  동일본 diff pass. 0009-color-lut 적용 실패는 병행 배치 간
  순서 문제로 이 배치와 무관(위 주의 참조).
- not-run: Kotlin/C++ 컴파일(로컬 툴체인 없음, CI 몫), iOS/Android
  빌드, 디바이스 렌더, 실제 패널 시트 UI 조작, renderFrame 실측,
  파일 피커/내보내기 실동작. 오프라인 시뮬레이션은 심+스크립트
  검증이지 Kotlin 호스트 검증이 아니다.

## 6. 잔여

1. Kotlin 컴파일 검증(CI)과 디바이스에서 대표 패널 열기·버튼
   실행·undo 확인. 특히 Compose 시트와 `internal` 가시성
   (ToolJs, withElement 등 모듈 내부 API 사용) 확인 필요.
2. catalog-index/팩 재생성에 `--extra editor/converted-panels`
   반영(부모 통합). 패널 정의 22MB가 팩에 추가된다.
3. expression 평가, 마스크 렌더링, 레이어 마커 타임라인 표시,
   audioLevels 실데이터, clipboard.readImage.
4. home.tab/fullscreen placement와 actions(editor.menu 등) 배선.
5. 렌더큐 실제 인코딩 연결(현재는 큐 기록+내보내기 시트 열기까지).
6. 핸들러 간 JS 전역 상태 비지속 — storage를 안 쓰는 인메모리
   캐시 패널이 있으면 동작이 달라질 수 있다(시뮬레이션에서는
   드러나지 않음).
