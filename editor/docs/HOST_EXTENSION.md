# 호스트 확장 (마일스톤 3): 패스 그래프 · 레이어 입력 · 히스토리

작성: 2026-12-27. 베이스: AbsentMotion v5.7.1 태그 (Apache-2.0, NOTICE
보존, 수정 파일 변경 표시, 상표 미사용). 패치는
`host/patches/0001-host-extension.patch`, 적용은 `host/apply.sh` 참조.
설계 배경은 `~/workspace/absentmotion-editor/docs/DESIGN.md`, 변환 결과와
스텁 목록은 `docs/CATALOG_CONVERSION.md`.

## 구현한 것

### 1. 패스 그래프 실행기

순정 AbsentMotion에도 `passes`가 있지만 user 이펙트 전용, 최대 8개,
정수 downsample, 자식 이름=타깃 이름 고정이었다. 확장은 compat 정의에
대해 다음을 푼다.

- 패스 최대 64개 (카탈로그 최대 32), 분수 스케일(0.125/0.25/0.4/0.5/1).
- 이름 있는 입력 매핑 `inputs` (자식 셰이더 이름 → 이전 타깃/호스트 입력).
- 빈 타깃 = 최종 패스. 그 출력이 이펙트 결과이며, 정의 셰이더로도
  미러링된다(폴백 경로용).
- 버퍼/외부 입력에는 투명 보더(`Crop` + `kDecal`)를 걸어 원본
  샘플러(CLAMP_TO_BORDER) 의미론을 재현한다. 테두리 알파 구멍 재발 방지.
- 마진(`x-compat.margin`)만큼 그래프 바운드를 넓혀 글로우/플레어가
  프레임 밖으로 뻗을 수 있다.
- Kotlin `EffectDefinition.parse`가 compat JSON을 직접 받는다: 원본
  카테고리 라벨 유지, `passes` 확장 배열, `x-compat` 메타데이터,
  프리셋 `values` 형식. `runtimeXml()`이 compat 속성(compat/margin/
  layerInputs/history/audio/textures, 파라미터 kind/unit, 패스
  scale/inputs)을 C++ 런타임으로 전달한다.

### 2. layerImage 바인딩

- 파라미터 종류 `layerImage`/`layer` 신설 (값 = 선택한 레이어 id 문자열,
  빈 문자열 = 미연결). `curve`/`gradient` 종류도 파싱·보존된다.
- UI: 이펙트 설정에 레이어 피커 행 추가 (text-physics collider 행 패턴
  일반화). 자기 자신·숨김·오디오 레이어 제외, "없음" 선택 가능.
- 렌더: 선택한 형제 레이어를 단독 렌더(unit opacity, `below`와 동일
  방식)해 그림 필터로 기록하고 자식 셰이더에 바인딩한다. 배관은
  `styles.cpp`(renderLayer 콜백) → `LayerEffects.draw` → `engine.cpp` →
  `EffectRuntime::draw` → `chain()`의 externals. 자기 참조와 참조
  사이클은 빈 결과로 차단한다. 미연결/해석 불가 입력은 투명 blank.
- `<id>_connected_f` uniform은 선택 여부로 채워지고, `<id>_size`는
  패스 크기로 채워진다.
- 한계: 최상위 형제 레이어만 주소 지정 가능(그룹 내부 레이어 불가).
  선택 레이어의 이펙트까지 포함해 렌더되며, 캐시 무효화는 compat
  이펙트가 timed로 분류돼 정적 캐시를 타지 않는 것으로 처리한다.

### 3. 히스토리 캐시

- `x-compat.uses`에 history가 있는 이펙트는 `aurea_history` 자식에
  이전 렌더의 입력 필터를 받는다. 키는 (레이어 id, 이펙트 인덱스),
  `forgetHeld()`에서 함께 비워진다.
- 의미론 한계(솔직히): 정확한 frame(-1) 재렌더가 아니라 "직전에
  렌더된 입력"이다. 순차 재생/내보내기에서는 한 프레임 전과 같지만,
  스크럽·역재생·프레임 건너뜀에서는 어긋날 수 있다. 결정적 재렌더
  (과거 시간으로 체인 앞부분 재실행)는 다음 단계 과제다. 첫 프레임은
  현재 입력으로 바인딩한다(기존 render_qa 의미론과 동일).

### 4. 좌표·단위·색 정합

- 호스트 uniform 자동 채움: `size`(패스 크기), `time`, `u_frame`
  (초×30 근사), `u_fps`(30), `u_resolution`(패스 크기+역수),
  `u_region`(0,0,레이어 크기), `u_layer`(레이어 크기+역수),
  `<name>_size`, `<id>_connected_f`.
- angle 파라미터(unit "deg")는 라디안으로 변환해 uniform에 넣는다.
- point 파라미터는 레이어 상대 0..1 그대로 전달한다(마진 0 의미론).
  마진이 있는 경우의 패스 uv 변환은 아직 근사다.
- 색: 호스트 표면은 sRGB 프리멀티플라이드이고 변환 셰이더는 리니어
  프리멀티플라이드를 전제한다. 이 간극은 이번 단계에서 해소하지
  않았다(입출력 변환 패스 또는 리니어 표면 opt-in이 필요). 룩이
  원본과 다를 수 있는 가장 큰 잔여 요인이다.

### 5. 오디오 스펙트럼 · 텍스처 · 3D/라이트 · 컴퓨트

- `aurea_audio_spectrum` 자식은 입력으로 허용되고 투명 blank로
  바인딩된다(컴파일·실행은 되지만 데이터 없음). 스펙트럼 데이터
  텍스처(밴드 레벨 사전 계산 → 64×1 자식)는 인터페이스만 예약된 상태다.
- 패키지 텍스처(배치 1 잔여, 패치 0002): 변환기가 에디터 자체 생성
  에셋(`editor/assets/`, 예: Optical Flares 더트)을 base64로 변환본
  최상위 `images`에 동봉하면 기존 호스트 images 경로(Kotlin stages →
  runtimeXml `<image>` → C++ `d.images`, Repeat 타일링 + 단위 행렬)로
  바인딩된다. 변환 셰이더는 텍스처를 정규화 uv로 샘플링한다
  (`eval(uv)`; `eval(uv * size)`는 패스 크기×텍스처 크기로 스케일돼
  노이즈가 된다). 0002는 텍스처 이름과 같은 `<image>`가 이름 충돌로
  거부되던 것을 풀고, `<texture>_size`에 실제 텍스처 크기를 넣는다.
  동봉 에셋이 없는 텍스처는 여전히 blank다. wrap/colorSpace 메타데이터는
  아직 호스트가 읽지 않는다(항상 Repeat·선형 샘플링, 밉맵 없음).
- 요소별 편집 UI(배치 1 잔여, 패치 0002): 변환기가
  `x-compat.elementGroups`를 생성한다. BCC 플레어 3종의 Element 토글
  20개는 `toggle-list` 그룹 + `section="elements"`가 되어 기본 호스트
  섹션 UI로도 접히고, 0002에서는 켜진 개수 표시 + 2열 칩 리스트로
  렌더링된다. 고스트/헤일로 컨트롤은 `control-group` 메타데이터만
  받는다(접지 않음). 파라미터 ID/순서/기본값은 바뀌지 않는다.
- shader3d 15개는 2D 경로 스텁 유지(라이트/카메라/깊이 입력 없음).
- 컴퓨트(Newton)는 fragment 폴백 유지. Metal compute 패스는 미구현.

## panel / audio 어댑터 인터페이스 설계 (이번 범위 밖)

panel 446개와 audio 115개는 변환 대상이 아니며, 다음 인터페이스로
받는 것을 설계만 남긴다.

- **패널 도구 API**: 스크립트(QuickJS 재사용 검토)에 프로젝트/레이어
  읽기·쓰기, 파일 선택·저장, 렌더큐 등록, 코덱 내보내기 호출,
  클립보드(이미지 포함)를 권한 선언 기반으로 노출. AureaScript
  어댑터가 기존 패널 정의를 이 API로 번역하고, 변환 불가 항목은
  목록화한다. 샌드박스: 선언 밖 접근 차단, 네트워크는 별도 승인.
- **오디오 DSP 그래프**: 샘플 단위 노드 그래프(게인/EQ/컴프레서/
  리버브/FFT), 사이드체인 입력, 레이턴시 선언. 기존 오디오
  플러그인 115개를 노드 정의로 변환하고, 스펙트럼 자식
  (`aurea_audio_spectrum`)은 이 그래프의 분석 노드에서 공급한다.

## 검증

- 이 환경에는 Xcode/macOS 툴체인이 없어 iOS 빌드와 디바이스 렌더는
  하지 못했다. Kotlin/C++ 컴파일도 Skia 헤더·Android SDK 부재로
  여기서 돌리지 못했다. 패치는 diff 검토 수준이다.
- 오프라인 호스트 그래프 실행: `tools/host_graph_check.mjs`가
  CanvasKit(실제 Skia SkSL)로 대표 5개를 호스트 의미론(패스 순서,
  분수 스케일, 입력 매핑, 외부 blank, compat uniform, deg→rad)대로
  실행해 검은 화면/노을 장면을 렌더하고 평균 휘도·가장자리 알파·
  NaN을 측정한다. 결과는 `render/host-graph-results.json`.
  C++ 호스트 코드 경로 자체의 검증은 아니다.
- iOS 빌드 검증은 GitHub Actions macOS 워크플로
  (`.github/workflows/absentmotion-ios.yml`)로 걸었다: 업스트림
  v5.7.1 클론 → 패치 적용 → Skia iOS 시뮬레이터 빌드(캐시) →
  `ios/build.sh iphonesimulator` unsigned 빌드. 서명 IPA·실행 검증은
  포함하지 않는다.

## 남은 호스트 확장

1. 색 공간 정합 (리니어 워크플로 또는 입출력 변환 패스)
2. 히스토리 결정적 재렌더 (과거 시간 체인 재실행)
3. 그룹 내부 레이어 주소 지정, layerImage 캐시 무효화 정밀화
4. 오디오 스펙트럼 데이터 공급 (패키지 텍스처는 동봉 에셋 경로로
   연결됨; wrap/colorSpace/밉맵 존중은 잔여)
5. 3D/라이트/깊이 입력 (shader3d 15개)
6. Metal compute 패스 (Newton)
7. curve/gradient LUT 생성 (28/13개)
8. panel/audio 어댑터 구현
9. 카탈로그 통합 UI (변환본 2,533개를 앱 카탈로그에 싣는 경로)
