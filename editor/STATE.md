# 에디터 작업 상태 (재개용)

갱신: 2026-12-27. 저장소: aurea-plugins 하나만 쓴다. 플러그인 소스는
기존 위치(`plugins/`, `claude-src/`) 그대로, 에디터 작업은 `editor/`
디렉터리에 둔다. vine-editor 저장소는 더 이상 사용하지 않는다.

목표: AbsentMotion v5.7.1(Apache-2.0) 베이스 에디터에서 우리 플러그인
전부를 제약 없이 쓸 수 있게 하고, 이펙트를 하나하나 확인하면서 AUREA
제약에 걸린 부분을 풀어 업데이트된 이펙트를 적용한 뒤, 전부 끝나면
IPA(macOS CI unsigned, 서명은 사이드로딩 기본)를 만든다.

## 완료

- [x] 설계 (`~/workspace/absentmotion-editor/docs/DESIGN.md`)
- [x] 대표 5개 프로토타입 변환·렌더 비교 (`editor/docs/CONVERSION.md`)
- [x] 전수 변환기: 셰이더 계열 2,533개 변환, SkSL 컴파일 100% (3,707/3,707 패스)
      (`editor/docs/CATALOG_CONVERSION.md`)
- [x] 호스트 확장 패치 (`editor/host/patches/0001-host-extension.patch`,
      적용 검증 완료): 패스 그래프(최대 64, 분수 스케일, 입력 매핑,
      최종 패스, 투명 보더, 마진), layerImage 피커 UI + 선택 레이어
      렌더 바인딩 + `_connected_f`, 히스토리 캐시(직전 렌더 입력),
      compat uniform 채움, deg→rad, 오디오 스펙트럼/텍스처 이름 허용
      (데이터는 blank), panel/audio 어댑터 인터페이스 설계
      (`editor/docs/HOST_EXTENSION.md`)
- [x] iOS 빌드 CI 워크플로 (`.github/workflows/editor-ios.yml`)
- [x] 제약 인벤토리 (`editor/constraint-inventory.json`): 변환본
      2,533개 기준 마진>0 2,529 / layerInput 보유 1,566 / 히스토리
      125 / 오디오 12 / 컴퓨트 1 / curve 14 / gradient 12 / 텍스처 1 /
      멀티패스 573 / 파라미터 150개 초과 120

## 진행 중 / 검증 대기

- [x] 호스트 그래프 오프라인 실행 검증 (대표 5개 + 배치별 렌더)
- [x] SkSL 컴파일 실패 5개 변환기 수정 (전수 3,707/3,707 패스)
- [ ] CI 첫 실행 결과 확인 (푸시 후)
- [ ] C++/Kotlin 실제 컴파일 검증 (CI가 담당, 로컬 환경 불가)

## 이펙트 제약 해제 배치 (우선순위 순)

각 배치는: 제약 확인 → 업데이트 적용 → SkSL 컴파일 + 렌더 직접 확인 →
상태 갱신. ID/파라미터 순서/enum/프리셋 ID는 보존한다.

1. [ ] 플레어/스타 (이름 기준 44개 + 글로우 계열): 요소별 편집 UI,
       더트 텍스처, HDR 가산, 마진 무제한 활용
       - 1a 진행(2026-12-27, 완료 아님): 코어 44개 확정(글린트/글레어
         포함, 글로우 63개는 1b 분리), 제약 표 + 호스트 그래프
         오프라인 검증 44/44 컴파일·렌더 통과(NaN 0, 가장자리 알파
         <1은 Lens Flare뿐), layer/텍스처 연결 프로브 완료.
         `editor/batches/flare-star.md`,
         `editor/render/flare-star-results.json`.
       - 1b 완료(2026-12-27, 판정 배치): 글로우 63 + Sparkles 2
         렌더 검증 65/65 통과(NaN 0, 가장자리 알파<1 글로우 8개,
         클리핑 7개, 약함 후보 7개). 인접 Halo 6/Rays 21/Bloom 2는
         포함 판정, 렌더는 미실행(인벤토리만).
         `editor/batches/glow.md`, `editor/render/glow-results.json`.
       - 1 잔여 진행(2026-12-27): 요소별 편집 UI 스키마
         (x-compat.elementGroups) + 호스트 패치 0002(toggle-list
         칩 UI), 자체 생성 더트 텍스처 동봉+호스트 연결, HDR
         재측정 도구(--hdr)와 클리핑 18개 재측정, Lens Flare
         가장자리 알파 원인 확정(squeeze 샘플 위치), BCC
         Glare/Glint 약함 원인 분리. `editor/batches/flare-elements.md`.
         남은 것: control-group UI 렌더링, 색 공간 정합(호스트
         리니어 표면/톤맵), 입력별 layer 프로브, 마진 실동작
         검증, Halo/Rays/Bloom 29개 렌더, Kotlin/C++ 컴파일 검증.
       - 다음 배치 준비 인벤토리 완료: `editor/batches/next-batches.md`
         (AI 59, 트래킹 30, 3D 15, 시간 125 판정·설계 입력).
2. [ ] AI 계열 재도입: 인터페이스 완료(2026-12-27) — ML 패스 패치
       0004(비동기 캐시·타일링·폴백), 모델 매니페스트(라이선스 확인
       12개, 가중치 미동봉), 59개 매핑(ML 패스 46개·60패스, 셰이더만
       13개), 재도입 22개 변환본 복원(카탈로그 2,557개). 실추론은
       프레임 리드백+백엔드 등록(ncnn) 잔여. `editor/batches/ai.md`.
3. [ ] 트래킹·안정화: 인터페이스 완료(2026-12-27) — 패치 0005
       (TrackSession/TrackData, 신뢰도 노출, 코너핀/플래너/안정화
       베이크, 수치 테스트 14/14). 30개 중 A등급 13개 바로 가능,
       카메라 솔브 3+GeoTracker는 C 후순위. UI 잔여.
       `editor/batches/tracking-3d.md`.
4. [ ] 3D: 바인딩 완료(2026-12-27) — 패치 0006(카메라/라이트/널
       슬롯 8 uniform, 깊이 R32F 계약), shader3d 15개 SkSL 49/49,
       직접 바인딩 14개+Element. Element 씬 패스 렌더러·PBR·
       진짜 R32F 생산자 잔여. `editor/batches/tracking-3d.md`.
5. [ ] 시간 방향: 캐시 인터페이스 완료(2026-12-27) — timeAccess
       선언 125개(declared 90/conservative 35, 상태 시뮬레이션 6개
       배치 6 분리), 패치 0003 결정적 재렌더+피드백 체크포인트,
       대표 5개 순차 vs 스크럽 픽셀 완전 일치. 다중 자식 재배선·
       비디오 과거 프레임 잔여. `editor/batches/time-cache.md`.
6. [x] 파티클/컴퓨트 (2026-12-27): 인벤토리 107개, 패치 0007
       (결정적 재시뮬레이션·체크포인트·Newton CPU 레퍼런스),
       SkSL 193/193, simulation.h 18/18 (2026-12-28 실측 정정: 종전 20/20 기록은 진단 출력 2줄을 센 오류). Metal 백엔드 실구현 잔여.
       `editor/batches/particle-compute.md`.
7. [x] 도구류 panel 446개 (2026-12-27): 변환 446/446, 패치 0011
       (QuickJS 런타임+컨트롤 13종+파일/렌더큐/코덱 API 개방),
       시뮬레이션 핸들러 4,554/4,638. Kotlin 컴파일·디바이스 미검증.
       `editor/batches/panel.md`.
8. [x] audio 115개 (2026-12-27): 변환 115/115, 참조 DSP+패치 0008
       (그래프 실행기+스펙트럼 공급), 전수 렌더 유한·피크 -1.0dBFS.
       ml-required 30개는 플레이스홀더. `editor/batches/audio.md`.
9. [x] 템플릿 재도입 10개 (2026-12-27): 아카이브 복원, 템플릿
       296개·요소 5,652개 자체 생성 에셋 동봉. 호스트 삽입 실행 잔여.
10. [x] 나머지 셰이더 (2026-12-27): Halo/Rays/Bloom 29/29,
        curve/gradient LUT 24개, 색 공간 계약+패치 0012.
        리니어 F16 표면 전환·기본값 조정 잔여.
        `editor/batches/templates-remaining.md`.
11. [x] 카탈로그 통합 UI (2026-12-27): 인덱스 3,126항목
        (shader 2,540/shader3d 15/panel 446/audio 115/template 10,
        pending 0), 패치 0009 브라우저+지연 로딩, 패치 0010 잔여
        인터페이스(ML 브리지/트랙 패널/씬 패스 스켈레톤).
        `editor/batches/catalog-ipa.md`, `editor/docs/CATALOG.md`.
12. [ ] IPA 빌드: 워크플로 완성(`editor/ci/editor-ios.yml`, 로컬),
        GitHub App workflows 권한이 없어 푸시 불가. 사용자가
        `editor/docs/IPA.md` 절차로 1회 직접 추가하면 CI 실행 가능.
        Kotlin/C++ 컴파일·IPA 생성·디바이스 검증은 그때까지 미검증.

패치 스택: 0001~0034 전부 깨끗한 v5.7.1에 순서 적용 검증 완료 (0017~0034는 2026-12-28, 아래 절; 0017~0034 미푸시)
(2026-12-27 통합 시 번호 재배정: 0007 particle, 0008 audio,
0009 catalog, 0010 residual, 0011 panel, 0012 color-lut).
True Motion 기능 전 항목 자체 구현 완료(2026-12-27, group-a~d, 테스트 100개, 패치 0013~0016). UI 연결·컴파일·디바이스 검증 잔여.

## 규칙

- 승인 카드는 최소화하고 푸시는 마지막에 몰아서 한다.
- 완료했다고 과장하지 않는다. 컴파일/오프라인 렌더/디바이스 렌더를
  구분해 보고한다.
- DustTransition 원본 소스는 건드리지 않는다.

## 장기 작업 2026-12-27 밤 (Maki/Nova/NodeVideo/AUREA/Keyflow/Blender/FL)

- IPA CI 실행 #1 실패: Build Skia 단계. 수정본 editor/ci/build_skia_ios.sh
  + editor/ci/editor-ios.yml (사용자가 워크플로 파일 교체 커밋 필요).
  상세 editor/docs/IPA.md.
- 계획서 editor/docs/MASTER_PLAN.md, 검증 editor/docs/VERIFICATION.md +
  editor/tools/verify_all.py (빠른 등급 10스위트 292테스트 통과).
- 토대 editor/foundation/ (ae/blender/flstudio, 테스트 63개 통과).
- 앱 코어 editor/apps/ (maki/nova/nodevideo/aurea/keyflow, 테스트 78개 통과).
- 남은 것: 워크플로 교체 후 CI 재실행, UI 연결 잔여, 실추론 검증,
  디바이스 검증. 전 완료 아님. (0017·0018 연결은 아래 절, 2026-12-28)

## 호스트 이식·연결 2026-12-28 (패치 0017·0018)

독립 감사 지적("Python 참조 코어가 호스트에 이식·연결 안 됨, ML 스텁,
호출자 없는 코드")에 대한 실제 축소 작업. 로컬 작업만, 푸시·설치 없음.

- 패치 0017 `0017-keyflow-ae-core-wiring.patch` (12파일, +2,860/−29):
  - `shared/kotlin/.../animation/KeyframeCore.kt` 신규 1,388줄 —
    Keyflow 이징 프리셋 17종·bezierEase·Key/KeyTrack 탄젠트/편집 연산,
    AE PropertyTrack(스칼라/벡터, 핸들 베지어)·easyEase, 익스프레션
    평가기 전체(wiggle/loop/random/thisComp 포함)를 Python 원본에서
    수치 1:1 이식(hold 경계 퀴크, banker's rounding, floorMod 등
    Python 의미론 포함).
  - 진입점: EasingPanel에 Keyflow 프리셋 칩 행 → 기존 setEasing 경로로
    실제 평가(XmlNode.valueAt / C++ Anim::get)에 닿음.
  - TrackPanel(0010, 호출자 0) 연결: TrackMode.trackData 상태,
    DrawingEditor Basic/Methods 탭, analyseTrack(기존 runTracking 재사용,
    결과 TrackData 누적), bakeTrackData(similarityMotion→withTrack→edit{}).
    Face/Object/Stabilize 분석 실행은 미연결(안내 메시지만).
  - GroupB 벡터 연산 연결: PointPanel에 Corner/Smooth/Simplify/Reverse
    칩 + PointActions 액션(edit{} undo). morph/Rig2D/포즈는 여전히
    호출자 없음.
  - JUnit: KeyframeCoreTest(909줄, 골든 벡터 내장) +
    Patch0017WireTest(87줄). 골든 오라클 `verify/golden_keyflow_ae.json`,
    생성기 `tools/gen_golden_keyflow_ae.py`, 드리프트 체크
    `tools/golden_check.py`(verify_all 스위트 편입).
- 패치 0018 `0018-ml-backend-path.patch` (22파일, +887/−106):
  ml_backend_bridge Set/Get 정의, Engine.setMlBackend 등록 경로,
  effects.cpp 캐시 미스 시 readback/래스터라이즈로 request.rgba(+rgba2)
  채움, JNI 등록(Android/PC, detached 워커 Attach), MlEffectBackend.run
  본체(AiNet upscale/interpolate/inpaint/forward, 모델 없으면 null 폴백).
  iOS 등록 불가(JNI shim 한계), MobileSAM은 프롬프트 미도달로 null 유지,
  generic forward 정규화 미검증.
- 검증(2026-12-28 실측): 패치 0001~0018 깨끗한 v5.7.1에 순서 적용
  18/18 pass. verify_all 빠른 등급 11스위트/299테스트 전부 pass
  (golden_check 5 포함). particle_sim_check g++ 실행 PASS 18/18
  (종전 "20/20" 기록 정정). ML 브리지 헤더 스텁 컴파일·실행 pass.
  **not-run**: Kotlin 컴파일·JUnit 실행(로컬 JVM 없음), Skia 의존 C++
  전체 컴파일, iOS 빌드/IPA, 디바이스 렌더·실추론. CI가 담당.
- 여전히 Python 전용: foundation blender/flstudio, apps
  maki/nova/nodevideo/aurea, features group-a~d 상당 부분(GroupA 타입,
  GroupC 인터페이스, NodeGraph, Rig2D 등 호출자 없음), AE
  Layer/Composition/마스크/카메라, Keyflow ShortcutMap/GraphView.
- 남은 것: 워크플로 교체 후 CI 재실행(기존 블로커), CI에서 Kotlin
  컴파일+JUnit, iOS ML 등록(C++ 직접 ncnn), Face/Object/Stabilize
  분석 연결, 나머지 앱 코어 이식, 디바이스 검증. 전 완료 아님.

## 호스트 이식·연결 2026-12-28 (패치 0019)

로컬 작업만, 푸시·설치 없음. 고른 코어: FL Studio 믹서 DSP
(`foundation/flstudio.py`의 db/gain 변환·GainEffect·PanEffect·
Biquad 6종·Compressor). 이유: 오디오 그래프 실행기(0008
GraphProcessor)에 이미 eq/lowpass/highpass/compressor 노드가
인라인 구현으로 돌아가고 있어(변환본 115개 그래프에 eq 1,416·
lowpass 225·highpass 177·compressor 424개 노드) 교체 진입점이
실재하고, shelf/notch/pan은 그래프 노드로 아예 없어 미지원 타입이
dry 패스스루로 떨어지던 구멍을 메운다.

- 패치 0019 `0019-fl-dsp-core-wiring.patch` (4파일, +663/−67):
  - `shared/kotlin/.../audio/FlDspCore.kt` 신규 241줄 —
    flDbToGain/flGainToDb, FlGain, FlPan(상수전력 팬, 중심 유니티),
    FlBiquad(peaking/lowpass/highpass/lowshelf/highshelf/notch,
    계수·크기응답·채널별 상태), FlCompressor(링크 스테레오 피크
    엔벨로프, 소프트니 정적곡선, makeup, gainReductionDb)를 Python
    원본에서 수치 1:1 이식. 의도적 편차 1건: 계수 캐시 키가
    sampleRate만이 아니라 (sampleRate, kind, freq, q, gainDb) —
    원본 퀴크를 따르면 라이브 파라미터 편집이 무시되는 죽은
    컨트롤이 되므로. 고정 파라미터에서는 계수 동일.
  - 진입점: `GraphFx.kt` GraphProcessor — 기존 eq(피킹)/lowpass/
    highpass/compressor 노드가 FlBiquad/FlCompressor로 실행되고,
    신규 노드 타입 lowshelf/highshelf/notch/pan/gainDb 추가.
    기존 인라인 구현의 클램프(freq 10..0.495·sr, Q 0.05..40,
    ratio≥1, attack/release 1샘플 하한, ratio≈1·makeup 0 바이패스,
    eq/shelf gainDb≈0 스킵)는 배선층에 유지해 기존 그래프 동작
    불변. 파라미터는 블록마다 인스턴스 필드에 제자리 갱신해
    필터/엔벨로프 상태가 유지된다. 경로는 FxRack.finish →
    GraphProcessor.process (라이브 재생·오프라인 익스포트 공통).
  - JUnit: FlDspCoreTest(293줄, 골든 벡터 내장) + GraphFxTest에
    배선 테스트 4개(lowshelf/pan/compressor/notch 노드를
    GraphProcessor로 실행, 기대값은 Python 원본 산출). 골든 오라클
    `verify/golden_fl_dsp.json`(기대 출력 스칼라 448개), 생성기
    `tools/gen_golden_fl_dsp.py`, 드리프트 체크
    `tools/golden_fl_dsp_check.py`(verify_all 자동 편입).
- 검증(2026-12-28 실측): 패치 0001~0019 깨끗한 v5.7.1에 순서 적용
  19/19 pass (git apply --check 포함, 로컬 캐시 트리 복사본 사용 —
  네트워크 클론은 이 세션에서 불가). verify_all 빠른 등급
  12스위트/305테스트 전부 pass (golden_fl_dsp_check 5 포함,
  static:patches 19). **not-run**: Kotlin 컴파일·JUnit 실행
  (로컬 JVM 없음), C++ 전체 컴파일, iOS 빌드/IPA, 디바이스
  렌더·실청취. CI가 담당.
- 여전히 Python 전용: foundation blender, flstudio의
  TempoMap/Pattern/Playlist/AutomationClip/Mixer(센드)/Delay/
  노트 렌더(호스트 시퀀서 진입점 없음), apps maki/nova/nodevideo/
  aurea, features group-a~d 상당 부분, AE Layer/Composition/
  마스크/카메라, Keyflow ShortcutMap/GraphView.
- 남은 것: 워크플로 교체 후 CI 재실행(기존 블로커), CI에서 Kotlin
  컴파일+JUnit, iOS ML 등록, Face/Object/Stabilize 분석 연결,
  나머지 앱 코어 이식, 디바이스 검증. 전 완료 아님.

## 호스트 이식·연결 2026-12-28 오후 (패치 0020~0034)

사용자 지시 "남은 이식 계속해줘"로 15개 슬라이스를 병렬 수행하고
통합 검증했다. 로컬 작업만, 푸시·설치 없음. 각 슬라이스는 Python
원본 수치 1:1 이식 + 골든 생성기/체크(tools/gen_golden_*.py,
tools/golden_*_check.py, verify/golden_*.json) + JUnit 골든 내장 +
실제 UI/실행 진입점 연결을 원칙으로 했다(호출자 없는 코어 금지).

- 0020 NodeVideo: CurveTrack/AudioMapping 이식, 오디오 리액터가
  네이티브 Anim::get에서 SpectrumTap 64밴드로 이펙트 파라미터 구동,
  SpeedCurve Simplify 칩. EffectGraph는 0027에서 처리.
- 0021 AUREA: 카탈로그 검색 랭킹/프리셋 coerce·apply/파라미터 UI
  스키마 이식, CompatCatalog 검색·instance(preset)·EffectSettings
  패널 내 검색에 연결. 실카탈로그 3,126개 검색 수치 확인.
- 0022 Blender 모디파이어: mirror/array/Catmull-Clark/boolean(AABB)
  이식, 모델 임포트 경로(loadModel)에 적용 + ModelPanel UI.
- 0023 Maki/Nova: gait/idle 사이클 베이크(SpriteControllerPanel),
  Nova despill을 배경 제거 3경로에 연결(기본 0, 기존 동작 불변).
  Nova feather/morph는 호스트 거리장 구현이 우위라 이식 안 함.
- 0024 True Motion/트래킹: Face/Object/Stabilize 분석 실행 연결
  (0017 잔여 해소), group-a 컬러/스코프/오디오/파티클 코어 이식,
  파티클 프리셋 14종·스코프 행·프로젝트 병합 UI 연결.
- 0025 FL 시퀀서: TempoMap/Pattern/Playlist/Automation/Mixer/Delay/
  노트 신스 전부 이식, 시퀀스 스펙→WAV 렌더→AudioClip 합류,
  스텝 그리드 시트 UI, GraphFx fldelay 노드.
- 0026 Blender 씬/재질/NLA: Scene/MaterialNodes/FCurve/Action/NLA
  이식, glTF 애니메이션 회수→bone prop 키프레임 베이크,
  Principled tint 베이크(0034에서 라이브 PBR로 승격).
- 0027 노드 그래프: group-c node_graph 전체 + NodeVideo
  EffectGraph 이식, 노드 패널 신설, 프레임 체인→이펙트 스택 베이크,
  스칼라→키프레임 베이크. blend/luma_mask는 베이크 거부 명시.
- 0028 Maki 리그/Nova 템플릿: CharacterRig FK 파트 레이어 베이크,
  Nova 템플릿 4종 생성→Scene→프로젝트 생성 연결. (0027과
  strings.xml 앵커 충돌은 통합 시 수동 해소해 패치 재생성)
- 0029 GroupB: 모프 베이크(PointEditor), 퍼펫 포즈 캡처/적용/미러,
  2본 IK 체인 드래그 연결.
- 0030 템플릿 삽입: 카탈로그 template 팩 10개/296 템플릿 선택→
  레이어 생성 전 구간 연결. CI 스테이징 결함 발견·수정
  (editor/ci 사본에 --extra 3종 추가; 워크플로 교체는 사용자 몫).
- 0031 GroupC: 에셋 라이브러리/다운로드 큐/홈 테마/Lottie·AE JSON
  임포터 전량 이식, Importer·커뮤니티 다운로드 재개·AI 모델 팩·
  미디어 피커 검색·테마 대비 경고에 연결. 0015 스텁 교체.
- 0032 AE/Keyflow: Composition/마스크/카메라 평가 + GraphView/
  ShortcutMap 이식, 씬 평탄화 어댑터·CameraPanel 리드아웃·
  EasingPanel GraphView 위임·pc 단축키 폴백 연결.
- 0033 ML/오디오: iOS C++ 직접 ncnn 백엔드 등록 경로(JNI 우회),
  오디오 ml-required 플레이스홀더 30→1(RX Connect만 유지),
  고전 DSP 복원 12모드(approximation으로 정직 표기).
- 0034 파티클/PBR: 포스필드 7종을 C++ Simulate에 RK4 연결
  (무필드 비트 동일성 검증), 라이브 PBR(GGX) 셰이딩+슬라이더.

검증(2026-12-28 실측): 패치 0001~0034 깨끗한 v5.7.1에 순서 적용
34/34 pass. verify_all 빠른 등급 27스위트/448테스트 전부 pass
(골든 체크 14종 포함; ml_ncnn_registry_check의 0개 실행 함정을
발견해 PASS 줄 출력+패치에서 헤더 재구성으로 수정). C++ 분리
컴파일 검증: 파티클/PBR/ML 레지스트리/오디오 리액터 평가.
**not-run**: Kotlin 컴파일·JUnit 실행(로컬 JVM 없음), Skia 의존
C++ 전체 컴파일, iOS 빌드/IPA, 디바이스 렌더·실추론·실청취.
전부 CI/디바이스 담당이며, 워크플로 교체+재실행이 기존 블로커다.

여전히 남은 것(과장 없이): 실시간 협업 서버(파일 병합 수준),
Metal compute, Element 씬 렌더러/R32F 깊이 생산자, 리니어 F16
표면, Maki AE 임포트/홈 섹션 UI, Nova ML 계획(호스트 소유),
FL 피아노롤 편집 UI, 홈 섹션 레이아웃 화면, Lottie 패스
지오메트리, MobileSAM 프롬프트, RX Connect 플레이스홀더 1개,
per-material PBR 유니폼, 다중 포스필드 UI. 푸시는 사용자 지시
대기(0017~0034 미푸시).

## AE 호환 레이어 2026-12-28 저녁 (패치 0035)

사용자 지시: AE급 + AE 플러그인/익스텐션/스크립트 적용, "어떻게든
읽을 수 있게", "읽고 실행까지 가능하게 어떻게든 만들어". 로컬만,
푸시 없음. 계획은 MASTER_PLAN Phase 3.5 (읽기≠실행 경계 표).

- `aecompat/readers.py` (1,664줄): PE(.aex)/Mach-O(.plugin 번들)/
  PiPL/.ffx/.aep RIFX/.zxp/.jsxbin/.jsx 파서, read_any 리포트
  (effects matchName, params 후보, executable_native+사유).
- `aecompat/matchname.py` + `matchname-map.json`: (2026-12-28 밤
  사용자 지시로 제거됨 — 아래 절)
- `aecompat/extendscript/` ae_dom.js(1,171줄)+scriptui.js: AE DOM
  (app/project/comp/layer/property/effects/expression) + ScriptUI
  선언 트리, 샘플 .jsx 5개 Node 실행 132체크 통과.
- `aecompat/cep/csinterface.js`: CSInterface 호환, evalScript→DOM.
- `aecompat/text_animator.py`: 셀렉터/애니메이터/트랙매트/마스크 페더.
- `aecompat/hostemu/`: PF_Cmd 상태기계+suites 에뮬레이션, 자체 샘플
  플러그인(Python+C) RENDER 수치 검증, PE 로더(재배치/임포트 계획),
  x86-64 최소 인터프리터 21종 실증. 네이티브 .aex 실행은 미구현 —
  SSE/WinAPI/ABI 거리 실측 기록 (README-hostemu.md).
- 패치 0035: ae_dom/scriptui/csinterface 자산 동봉,
  AeCompat.kt (QuickJS ExtendScript 실행),
  Importer .jsx 훅 (변경 로그 리포트; 씬 적용은 잔여).
  베이스 스냅샷(0001~0034 적용 트리)에 git apply --check 통과.
- 검증: aecompat unittest 68 + hostemu 12 + DOM 132 + CEP 통과,
  tools/aecompat_check.py로 verify_all 편입.
  **not-run**: Kotlin 컴파일·JUnit, iOS 빌드, 디바이스 실행,
  실제 서드파티 .aex/.aep 파일 (자체 샘플만), 변경 로그→씬 적용,
  CEP WebView 렌더링, jsxbin 복호화(불가).

## matchName 대체 제거 + 네이티브 바이너리 실행 2026-12-28 밤

사용자 지시: "Matchname하지 말라니까" (19:17). matchName 카탈로그
대체 경로를 제거하고 실제 플러그인 바이너리 실행에 집중. 로컬만,
푸시 없음, 워크플로 미변경.

- 제거: `aecompat/matchname.py`, `matchname-map.json`,
  `README-matchname.md`, `tests/test_matchname.py`, ae_dom.js의
  `__aeMapEffect` 훅/catalogId, 패치 0035의 matchname-map 자산과
  `AeCompat.resolveMatchName`. matchName은 식별·리포트 전용으로만
  남음 (readers 추출, DOM 기록). 잔존 grep
  apply_effect_spec/__aeMapEffect/catalogId/matchname-map = 0.
- x86-64 인터프리터 확장 (`hostemu/x86_min.py` 294→3,308줄):
  희소 메모리, SIB 전 형태, 정수 코어, SSE~SSE4.1, AVX VEX
  128/256, x87, 문자열 명령, 호스트 트램펄린. 지원 그룹 111종.
  미지원 EVEX/FMA/BMI/AES/SEH는 UnsupportedOpcode로 보고.
- PE 런타임 (`hostemu/pe_runtime.py`): 로드+재배치, IAT/지연
  임포트 트램펄린 해결, TLS 콜백, 보안 쿠키, DllMain, 게스트 힙,
  Win64 call_guest 중첩, WinAPI/CRT 스텁 다수. 모르는 임포트는
  missing_imports 기록.
- PF ABI (`hostemu/pf_abi.py` + `native_host.py`): 공개 문서 기준
  PF_InData/OutData/ParamDef/LayerDef 레이아웃(C 헤더 offsetof
  실측 전 필드 일치), inter/utils/SPBasicSuite 콜백 테이블,
  Handle/Iterate/World/PixelData/ANSI suite 서빙, 못 서빙하는
  suite는 missing_suites 기록.
- 종단 검증: `build_sample_pe.py`가 sample_plugin.c를 clang+lld로
  실제 PE32+ DLL로 빌드, 인터프리터가 DllMain→ABOUT→GLOBAL_SETUP→
  PARAMS_SETUP→RENDER까지 구동해 픽셀 수치 assert 통과
  (977 명령, 임포트 malloc/free/memcpy/snprintf 실호출, 재배치
  베이스 변경에서도 동작). 성능 실측 128×128 렌더 3.68초
  (~148k 명령/초, Python 인터프리터 한계).
- Mach-O/ARM64 (`hostemu/macho_loader.py` 1,260줄 +
  `arm64_min.py` 1,456줄): fat/thin, dyld bind/rebase, export
  trie, chained fixups 감지, AArch64 부분집합+NEON 기본+트램펄린.
  합성 바이너리 검증. EffectMain 종단 구동·TPIDR TLS·PAC·ObjC는
  미구현.
- 검증(실측): hostemu 테스트 72개 통과, aecompat_check all PASS,
  verify_all 빠른 등급 28스위트/455테스트 새 실패 0, 패치
  0001~0035 깨끗한 v5.7.1 순서 적용 35/35 (로컬 아카이브 트리).
  **not-run**: 실제 서드파티 .aex/.plugin 파일(커버리지 미측정),
  Kotlin 컴파일·JUnit, iOS 빌드/IPA, 디바이스 실행, 네이티브
  인터프리터 이식(성능), SEH/C++ 예외 언와인딩, ARM64 EffectMain
  종단. 상세 hostemu/README-hostemu.md.

## 슬라이스 D 잔여 기능 (2026-12-28, 패치 0037~0041)

- Python 참조 코어 `editor/residual/` (ae_apply/cep/collab/render3d/
  editing) + 골든 `verify/golden_residual.json` + `tools/residual_check.py`
  (verify_all 편입, 7 pass). 단위 테스트 18개.
- 0037: ExtendScript 변경 로그→씬 적용(AeSceneApply, 소유자 보강 JS,
  matchName은 기록·경고만, 대체 금지), CEP .zxp 파싱+WebView 렌더링
  (설정 진입점; iOS는 WKWebView backing 미구현이라 빈 화면, 브리지/
  정책만 공유).
- 0038: 협업 3-way 병합+충돌 UI(설정 진입점), 로컬 TCP 릴레이
  서버/클라이언트(room code, presence, LWW op). 한계: 계정/인증·TLS·
  NAT·영속성·OT/CRDT 없음, 구조 편집 race는 재연결 병합 필요.
- 0039: Metal compute 파티클(macos/native/metal_particles.mm, SimBackend
  등록, CPU 폴백), Element 씬 패스 래스터라이저(선형 색/R32F 깊이
  버퍼/노멀+roughness, aurea_depth_map에 정규화 F16+valid alpha로
  인코딩), 리니어 F16 표면(sRGB 디코드/톤맵 숄더 인코드 + F16
  saveLayer). 씬 패스 수학은 tools/scene_pass/test_scene_pass.cpp
  g++ 실측 통과.
- 0040: FL 피아노롤 편집 UI(토글/선택/길이/벨로시티/이동/삭제,
  PianoRoll 코어), 홈 섹션 레이아웃 화면(순서/숨김 영속, 하단 바
  순서·표시 반영; 페이지 없는 섹션은 저장만 됨을 명시).
- 0041: MobileSAM 프롬프트 전달(rbSeedPoint+스트로크 센트로이드,
  Kotlin/C++ 양쪽 디스패치, 프롬프트 없으면 폴백), RX Connect 고전
  체인(declick→denoise→dereverb→voice, enhanceAmount 게이트,
  converted status approximation), per-material PBR 유니폼
  (roughness/metallic/emissive, 패널 UI), 다중 포스필드 2~4,
  Lottie 패스→호스트 contour knot, Maki AE 임포트(rig JSON 저장)+
  Maki 홈 섹션 설정.
- 검증(실측): 패치 0001~0041 깨끗한 v5.7.1 순서 적용 41/41
  (0036 포함), residual_check 7/7, verify_all 빠른 등급 29스위트
  중 aecompat-hostemu(타 슬라이스) 1건 실패 외 전부 통과
  (classical_restore 기대값은 RX 해소 반영해 갱신 후 통과).
- **not-run**: Kotlin 컴파일, JUnit 실행, Skia 의존 C++ 전체 컴파일,
  iOS 빌드/IPA, Metal 컴파일/디바이스, CEP iOS WebView 렌더링,
  실제 .zxp/.jsx/모델 가중치 디바이스 실행. 푸시·설치·워크플로
  변경 없음.

## 잔여 진행 2026-12-28 밤 (패치 0036~0041)

사용자 지시 "남은거 진행해" (19:31). 4슬라이스 병렬, 로컬만, 푸시 없음,
워크플로 미변경, matchName 대체 없음(식별·리포트 전용 유지).

- A x86/PE: EVEX/AVX-512·FMA·BMI·AES/SHA/PCLMUL 확장(지원 136종),
  SEH/C++ 예외 언와인딩(seh.py), CRT 스타트업·정적 초기화·atexit·TLS,
  WinAPI/PF 추가 서빙. hostemu 테스트 111개 통과.
  잔여: VBMI/VNNI/BF16/scatter 등 UnsupportedOpcode, FuncInfo4
  missing_handlers, vectored handler 미구현.
- B Mach-O ARM64: EffectMain 종단 구동(3변형), TPIDR TLS, PAC 항등
  정책 명시, ObjC 최소 런타임, NEON 확장, chained fixups 해결.
  test_macho_arm64 39개 통과. 잔여: SVE/SME, FP16/BF16, 게스트 C++
  예외, ObjC 카테고리/프로토콜/weak, 프레임워크 메소드.
- C 네이티브 이식: C++ x86-64 인터프리터+PE/PF 호스트
  (aecompat/hostemu/native/), 골든 88케이스 비트 일치, 128×128
  0.023~0.026초(~21-24M 명령/초, Python 대비 약 134-146배).
  패치 0036 호스트 연결(Importer MZ 분기, probe 리포트).
  잔여: EVEX/FMA/BMI/AES C++ 미이식, iOS 정적 링크/cinterop,
  씬 이펙트 상시 연결(파라미터 UI/렌더 파이프라인).
- D 에디터 잔여: 패치 0037~0041 — ExtendScript 로그→씬 적용,
  CEP WebView(iOS backing 없음, 부분), 협업 3-way 병합+충돌 UI+
  실시간 릴레이(인증/TLS/NAT/CRDT 없음 명시), Metal compute,
  Element 씬 패스/R32F 깊이/리니어 F16, FL 피아노롤, 홈 섹션,
  MobileSAM 프롬프트, RX Connect 고전 체인(approximation 표기),
  per-material PBR, 다중 포스필드, Lottie 패스, Maki AE 임포트.
- 검증(통합 실측): verify_all 빠른 등급 29스위트/468테스트 전부
  통과, 새 실패 0. 패치 0001~0041 깨끗한 v5.7.1 순서 적용 41/41.
  **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 서드파티
  .aex/.plugin/.zxp 파일. CI 블로커(워크플로 교체는 사용자 몫) 유지.

## 호스트 연결 잔여 슬라이스 D (2026-12-28 밤, 패치 0042)

로컬만, 푸시·워크플로 변경 없음, matchName 대체 없음.

- 씬 이펙트 상시 연결: `.aex` 임포트가 빈 씬+리포트만 만들던 것을
  실제 이펙트 스택 상주로 교체. 바이너리+probe 리포트를
  `filesDir/ae-native-plugins/<sha256>.{aex,json}`에 영속 저장
  (AeNativeEffectStore), 이펙트 id `ae.native.<sha256 앞 24자>`,
  게스트 PARAMS_SETUP 스키마에서 파라미터 UI 정의 생성(게스트 순서,
  float/angle/switch/choice/color/point; 미지원 타입은 설명에 명시하고
  게스트 기본값 적용). EffectCatalog.read가 정의를 합류시키고
  바이너리를 인터프리터에 등록(재시작 후에도 상주). C++ chain()이
  ae.native.* 분기에서 체인 입력을 래스터화(프리뷰 긴 변 1280,
  익스포트 3840 캡)해 게스트를 실행하고 F16 결과로 체인 입력을
  교체 — 위/아래 이펙트와 정상 합성, 애니메이션 프로퍼티(p<인덱스>)
  프레임 시간 평가, 입력/파라미터/시간 해시 결과 캐시 48개.
  미등록 바이너리·게스트 실패는 입력 패스스루(대체 없음).
  레지스트리 경계 ae_native_effect.h/.cpp(amengine 소유,
  aehostemu가 렌더러 함수 포인터 등록; Android는 aehostemu→amengine
  링크, iOS/PC는 단일 라이브러리에 인터프리터 소스 편입 — iOS는
  기존에 인터프리터가 아예 링크되지 않아 AeNativePlugin external이
  해소 불가였음). Importer.forApp에 aeNativeRunner 미배선이던 것도
  연결하고 임포트 씬 레이어 스택에 인스턴스를 얹음.
- PF 파라미터 충실도: COLOR/POINT 파싱·기록, SLIDER/FIXED 범위와
  dephault 오프셋(64→56) 수정, FIXED 16.16 실수 노출, ANGLE 범위,
  POPUP 호스트 0-기반↔게스트 1-기반 변환, 인덱스 기반 set_param_at,
  PF_InData.current_time(레이어 시간×30). probe JSON에
  default/min/max/slider/컴포넌트 필드 추가(가산).
- CEP WebView backing: 다이얼로그를 플랫폼 분리(HelpScreen 패턴).
  Android WebView 기존 동작 유지, iOS는 실제 WKWebView —
  cep://panel 커스텀 스킴 핸들러가 패키지 파일을 메모리에서 서빙
  (공유 cepUrlPolicy 재사용, 진입 문서는 브리지 주입본), 그 외
  내비게이션 차단, non-persistent 데이터스토어,
  WKScriptMessageHandler + document-start shim으로
  window.__cepHost 제공, evalScript는 공유 CepEvalHost 경유.
  데스크톱은 임베디드 WebView가 없어 명시적 미지원 다이얼로그
  (기존 빈 화면 대체).
- 검증(실측): 패치 0001~0042 깨끗한 v5.7.1(로컬 아카이브
  ~/workspace/absentmotion-editor/upstream HEAD 50f3bc2) 순서 적용
  42/42. `tools/ae_native_cep_check.py` 신규(verify_all 자동 편입):
  샘플 PE 2종(GainInvert, Color/Point/Slider/Angle/Fixed) clang+
  ld.lld 빌드, 인터프리터+레지스트리 C++ 컴파일, JNI 등록→레지스트리
  렌더 수치 assert 38개 전부 pass. JUnit AeNativeEffectTest 추가.
- **not-run**: Kotlin 컴파일·JUnit 실행(로컬 JVM 없음), Skia 의존
  C++ 전체 컴파일(effects.cpp 체인 분기 포함), iOS 빌드/IPA,
  WKWebView 디바이스 렌더, 실제 서드파티 .aex/.zxp. CI/디바이스 담당.
- 잔여/한계: 게스트 출력은 F16으로 보존되나 입력은 8비트 래스터,
  프리뷰 해상도 캡 1280(인터프리터 속도), CUSTOM/ARBITRARY/PATH/
  POINT_3D/추가 LAYER 파라미터는 호스트 컨트롤 없음(게스트 기본값),
  스마트 렌더(PF_Cmd_SMART_*)·GPU 렌더 미구현, 데스크톱 CEP 미지원.

## 푸시 + 잔여 슬라이스 A~C 통합 (2026-12-28 밤)

- 푸시 완료: 승인 1회, 75개 파일, main 헤드 `7aebefb7`
  (패치 0035~0041, aecompat/hostemu/native, residual 등).
  워크플로 파일 무변경. 이후 슬라이스 A~D 산출물은 로컬 미푸시.
- A x86: VBMI/VBMI2/VNNI(+INT8)/BF16/IFMA/CD/scatter/compress·
  expand/포화 pmov 확장(지원 146종), FuncInfo4 핸들러, vectored
  handler 실구현. 테스트 88개 통과. 잔여 FP16 산술/GFNI/directed
  rounding(UnsupportedOpcode 측정), 실제 MSVC FH4 바이너리 대조 미실측.
- B Mach-O ARM64: FP16/BF16, SVE/SME 부분집합(VL/SVL 128 고정),
  게스트 C++ 예외(unwind_info+LSDA), ObjC 카테고리/프로토콜/weak.
  테스트 53개 통과. 잔여 gather/scatter·SVE2 crypto·SME2·가상 베이스
  조정·ObjC 예외.
- C C++ 네이티브: EVEX/AVX-512/FMA/BMI/AES/SHA/gather·scatter 등
  Python 명령군 전부 이식, 골든 204케이스 비트 일치, 128×128
  0.0246초(~145배). 패치 0036 내장 사본 교체. iOS 정적 링크 준비
  (CMake+0042), iOS 빌드 not-run.
- 통합 검증(실측): verify_all 빠른 등급 30스위트/507테스트 전부
  통과, 새 실패 0. 패치 0001~0042 순서 적용 42/42(슬라이스 D 실측).
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 서드파티
  .aex/.plugin/.zxp(Flinch 실측은 사용자 승인 대기). CI 블로커 유지.

## Flinch 실제 .aex 실측 (2026-12-28 밤, 사용자 승인)

- 출처: github.com/xjuanfxx/flinch v0.4.0, MIT 라이선스.
  Flinch-windows.zip SHA-256
  4e4881ba3c5e782ae9678ea6e461dba85f91f7b171c4f748ad15a0431091311d,
  Flinch.aex (843,264바이트) SHA-256
  708da9a3848d621345dde36ac8929e926f7f81dc92d09ff7d37ce1d5831267c6.
  바이너리는 로컬 실측용만, 저장소 미커밋.
- readers 파싱: Flinch / XJFX Flinch(식별용), PiPL EffectMain,
  임포트 88개(KERNEL32+SHELL32), 익스포트 EffectMain·
  PluginDataEntryFunction2.
- Python 호스트 실측 도달: 로드·DllMain/CRT 스타트업·ABOUT
  ("Flinch 0.4.0 by xjuanfxx…")·GLOBAL_SETUP(flags 0x6000006,
  flags2 0xa001408)·PARAMS_SETUP 76개·SEQUENCE_SETUP·
  SMART_PRE_RENDER·SMART_RENDER 전부 성공. missing_imports는
  GetProcAddress 선택 조회 4개(FlsGetValue2 등)뿐,
  missing_suites 0.
- 렌더 수치(64×64 체커+그라디언트, 32bpc): 기본값 항등
  (maxdiff 0), Blur/Color/Light/Scale/Slide 개별 연산자
  t=0/30에서 비항등(max 0.02~0.9), 전체 연산자 t=30
  max 0.8264·mean 0.37786, 출력 이미지 육안 확인(강한
  블러/트위치). 8bpc 전체 연산자도 성공(바이트 12,288개 변화).
  Time 연산자는 단일 프레임 입력이라 항등(시간 입력 없음).
- 성능(Python 인터프리터): 기본값 64×64 약 0.36초/76k명령,
  전체 연산자 64×64 32bpc 20.8초/3.59M명령, 8bpc 22.6초.
  128×128 전체 연산자는 120초 초과(미완). 디바이스 실용은
  네이티브 경로 필요.
- 실측으로 고친 결함: 보안 쿠키 상위 16비트 0 마스크,
  PF_ParamDef 레이아웃(u 오프셋 56, 크기 176)·팝업 레이아웃,
  PF_InData extent_hint 16바이트(pica_basicP 384),
  PF World Suite v2(PF_NewWorld/PF_GetPixelFormat, FOURCC
  'argb'/'ae16'/'ae32'), PF_CheckoutResult ref_width/height
  오프셋 44/48, SmartFX 호스트(checkout_layer/pixels/output),
  CVTDQ2PD 방향(F3 0F E6; 기존 역방향 디코드가 downsample
  스케일을 0으로 만들어 전 연산자 NaN 크래시), CP1252
  MB_ERR_INVALID_CHARS, GetModuleFileNameW 와이드,
  임포트 스텁 20여 개.
- C++ 네이티브: SmartFX smart_render·World Suite v2·임포트
  스텁 이식(패치 0043). 단 Flinch 로드는 CRT 로케일/벡터
  경로에서 게스트 포인터 오염으로 아직 중단(HeapSize에
  쓰레기 포인터) — 네이티브 Flinch 렌더는 **미검증**.
  Python 경로만 실측 완료.
- 검증: hostemu 테스트 141개 통과, verify_all 빠른 등급
  30스위트/508테스트 통과(static:patches 43). 패치 0043은
  0036+0042 적용본에 적용 확인. 깨끗한 v5.7.1 전체 순서
  적용은 클론 네트워크 실패로 이번에 재실행 못 함.
- 잔여: max_result_rect 두 번째 필드에 게스트가 double 1.0
  비트를 씀(호스트는 result_rect 사용, 원인 미규명),
  GPU 렌더 경로 미구현(CPU 폴백으로 구동), 네이티브 CRT
  로드 중단, iOS 빌드/IPA·디바이스 렌더 not-run.

## 네이티브 Flinch 렌더 + 잔여 슬라이스 (2026-12-29 아침)

사용자 지시 "구현해" (07:49). 로컬만, 푸시 없음, 워크플로 미변경,
matchName 대체 없음. Flinch 바이너리는 /tmp 실측용만(해시 재확인,
저장소 미커밋).

- C++ 네이티브 Flinch 종단 실증: 로드 중단 원인 4건 순차 특정·수정
  (RIP-relative+immediate 디코드 누락이 최초 원인 — CRT onexit 검사
  오분기→쓰레기 포인터 HeapSize; AEGP Utility/Memory Suite 미등록;
  TLS 템플릿 셋업 누락; pblendvb 미구현). ABOUT/GLOBAL(flags
  0x6000006, flags2 0xa001408)/PARAMS 76개/missing_suites 0,
  기본값 항등·전체 연산자·8bpc 전부 Python과 출력 비트 동일,
  명령 수 동일(전체 3,591,423), C++ 0.155초 vs Python 22.0초
  (약 142배). 패치 0043 재생성, 0036 내장 사본 교체.
- max_result_rect 이상값 규명: 호스트 레이아웃 오류 아님. 게스트가
  PreRender 출력 +16에 movups로 double 1.0 비트를 씀(게스트 쪽).
  호스트는 result_rect만 사용.
- GPU 계약 정정: 실제 셀렉터 SMART_RENDER_GPU=31/GPU_DEVICE_SETUP
  =32/SETDOWN=33, flag2 SMART 1<<10/FLOAT 1<<12/GPU_F32 1<<25/
  THREADED 1<<27/DIRECTX 1<<29 (기존 모델 수치 오류 정정, Flinch
  flags2 비트와 일치). Python+C++ 양쪽 CPU 폴백 계약 구현
  (what_gpu=NONE 명시, GPU suite는 missing 기록, 클레임 카운트,
  GPU 셀렉터 거부). GPU 커널 실실행은 게스트가 디스패치할
  디바이스/컨텍스트/큐가 없어 미구현 — 문서화된 CPU 폴백까지.
- 데스크톱 CEP 패치 0044: 시스템 브라우저+루프백 서버(세션 토큰,
  Host/Origin 검사, CSP, 경로 탈출 차단), evalScript는 공유 경로로
  씬 적용. 브라우저 탭이지 도킹 패널 아님. Kotlin 미컴파일.
- 인터프리터 잔여(Python만, C++ 미이식): GFNI 3종(호스트 네이티브
  600케이스 비트 일치), AVX512-FP16 주요 산술/변환(Fraction 정확
  연산, 랜덤 20,511케이스 독립 참조 일치), SVE gather/scatter,
  SME2 부분집합(멀티벡터 ld/st·add·fmul, while/ptrue pn, zt0).
  지원 그룹 146→152. 잔여 미지원: FP16 complex FMA/getmant/
  reduce/directed rounding, SME2 LUTI·FMLA·FP8, SVE2 crypto,
  C++ SEH/C++ 예외 언와인딩, C++ FP16/GFNI 이식.
- 통합 검증(실측): 패치 0001~0044 깨끗한 v5.7.1(HEAD 50f3bc2
  아카이브) 순서 적용 44/44. verify_all 빠른 등급 31스위트/
  523테스트 전부 통과, 새 실패 0. hostemu 테스트 161개, 골든
  221케이스 통과.
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 브라우저 CEP 실행,
  실제 GPU 플러그인, Flinch 외 서드파티 .aex 커버리지. CI 블로커
  (워크플로 교체는 사용자 몫) 유지. 이번 슬라이스 전부 미푸시.

## GPU 커널 경로 + 실측 후보 조사 (2026-12-29, 작업 C)

로컬만, 푸시·워크플로 변경 없음, matchName 대체 없음. 다운로드한
서드파티 바이너리 없음.

- 후보 조사 `editor/docs/AE_PLUGIN_CANDIDATES.md`: 승인 대기 목록
  (MSX1PaletteQuantizer MIT/SmartFX CPU, NF-Plugins MIT/레거시,
  DropletLab MIT/시간 캐시, aod-AE-plugin MPL-2.0/Rust,
  Momentum MIT/GPU OpenCL 후보, AeMcpNative MIT/AEGP, AetPlugin
  MIT/구 SDK). 라이선스·릴리스·SmartFX/GPU는 공개 자료 기준,
  미확인은 미확인으로 표기. LiteGlow(DX GPU)/Kiri/CorridorKey는
  라이선스 미확인으로 보류.
- GPU 설계 `editor/docs/AE_GPU_KERNEL_PATH.md`: 핸드셰이크 3단계,
  PF_GPUDeviceSuite1 15함수/PF_GPUDeviceInfo/BGRA128 레인 정리.
  프레임워크별 인터셉트 가능성 판정 — OpenCL만 소스 텍스트가 C
  임포트를 건너 인터셉트 가능, CUDA(fatbin)/Metal(ObjC)/
  DirectX(COM+DXIL)는 불가라 제안 자체를 거부.
- 구현: 기본값은 기존 CPU 폴백(what_gpu=NONE) 불변. opt-in
  `NativeAEHost(gpu_framework="OPENCL")`에서 에뮬레이션 OpenCL
  디바이스(`aecompat/hostemu/gpu_device.py`, 실제 GPU 아님) 제안 —
  GPU_DEVICE_SETUP/SETDOWN, GPU suite 서빙, cl* 커널 등록
  인터셉트(소스 캡처/빌드 검증/등록·디스패치 기록), 수락+클레임 시
  SMART_RENDER_GPU(data=NULL BGRA128 월드, ARGB↔BGRA 변환),
  문서화된 OpenCL-C 서브셋 실행기로 호스트 CPU 동기 실행.
  서브셋 밖 커널은 빌드 실패+로그 → 게스트 거부 → CPU 렌더.
  `PERuntime.register_import` 추가(IAT 패치), trampoline 재등록
  고정 버그 수정.
- 검증(실측): 자체 샘플 `gpu_kernel_sample_plugin.c` 실제 PE —
  NONE CPU와 OPENCL GPU 출력 비트 동일(2x2 Gain 2.0), 64x64
  4,096 워크아이템 패리티, 에뮬레이션 렌더 약 0.10초,
  missing_imports/suites 0, 셋다운 후 디바이스 객체 0.
  test_gpu_kernel 11 + test_gpu_fallback 6 + 관련 hostemu 합계
  39개 통과, gpu_cep_desktop_check 15 pass. aecompat_check는
  hostemu 172개 중 test_x86_64 EVEX 1건 실패(동시 진행 중인
  x86 작업 파일, 이번 슬라이스 무관).
- **not-run**: 실제 서드파티 GPU 플러그인(Flinch/Momentum 포함)
  에뮬레이션 디바이스 실측(사용자 승인 대기), C++ 네이티브 호스트
  GPU 경로 이식, Kotlin/iOS 연결, 실제 GPU 하드웨어.

## 푸시 + 잔여 슬라이스 A~C (2026-12-29 아침)

사용자 지시 "푸시하고 계속 작업해" (08:13). 푸시 먼저: 승인 1회,
33개 파일, main 헤드 `98e79855` 검증 완료(패치 0043~0044,
네이티브 Flinch 렌더, GPU 폴백, 데스크톱 CEP). 워크플로 무변경,
Flinch 바이너리 미포함. 이후 슬라이스는 로컬 미푸시(두 번째
푸시 안 함).

- A C++ SEH/C++ 예외 언와인딩 이식: pe_pf.cpp 2,177→3,992줄.
  .pdata/.xdata 파싱, RtlVirtualUnwind 등가, 2단계 디스패치,
  __C_specific_handler/__CxxFrameHandler3/4, vectored handler,
  RaiseException/_CxxThrowException. 자체 예외 샘플 PE 익스포트
  16회+합성 이미지 10케이스 Python과 결과·로그 전부 일치.
  패치 0043 재생성(992→3,231줄), 적용본 pe_pf 바이트 동일 확인.
- B C++ FP16/GFNI 이식 + Python/C++ 신규: GFNI 3종, AVX512-FP16
  전체 부분집합(정수 정확 연산), complex FMA/getmant/reduce
  양쪽 신규(SUPPORTED 152→154). 골든 221→251케이스 비트 일치,
  랜덤 zmm 600회 비트 일치, 정확 참조 4,000 lane 실패 0.
  잔여: directed embedded rounding, CPUID 광고 비트, FP16
  하드웨어 대조 not-run. 패치 0036 내장 사본 교체.
- C 후보 조사 + GPU 커널 경로: docs/AE_PLUGIN_CANDIDATES.md
  (MSX1 MIT 1순위 등 7후보, 다운로드·실행 없이 승인 대기 기록),
  docs/AE_GPU_KERNEL_PATH.md + gpu_device.py 에뮬레이션 OpenCL
  디바이스(opt-in, 기본 CPU 폴백 불변, real_gpu False 명시).
  자체 샘플 PE CPU/GPU 출력 비트 동일, 64×64 패리티.
  CUDA/Metal/DirectX 커널은 인터셉트 불가로 거부 명시.
- 통합 검증(실측): verify_all 빠른 등급 31스위트/524테스트
  전부 통과, 새 실패 0. 패치 0001~0044 깨끗한 v5.7.1
  (HEAD 50f3bc2 아카이브) 순서 적용 44/44 재확인.
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 서드파티
  GPU 플러그인, 후보 플러그인 실측(승인 대기), C++ GPU 이식.
  CI 블로커(워크플로 교체는 사용자 몫) 유지.

## directed rounding + CPUID 정합성 (2026-12-29, 슬라이스 D)

로컬만, 푸시·설치·워크플로 변경·서드파티 다운로드 없음,
matchName 대체 없음. 후보 플러그인 실측은 승인 대기 그대로.

- EVEX directed embedded rounding {rd/ru/rz-sae} 실구현
  (Python+C++): ps/pd/ss/sd·ph/sh 산술/제곱근/FMA/complex/
  scalef, 512비트 소스 변환(pd2ps/pd2dq/ps2phx/pd2ph/dq2ph/
  ph2dq/udq2ph/ph2udq)과 스칼라 변환(sd2ss/ss2sh/sd2sh/
  ss·sd2si/sh2si/sh2usi), ps2dq/dq2ps. 정확 연산(Fraction /
  C++ bigint, RN은 기존 하드웨어 빠른 경로 유지)으로 단일
  반올림, 방향별 오버플로 포화(최대 유한값), denormal,
  정확히 중간값, 부호 있는 0(RD 상쇄 -0) 포함. 반올림
  제어가 없는 형태(min/max, rcp14, si2ss 계열 등
  어셈블러 대조 화이트리스트)에 directed 인코딩이 오면
  하드웨어 #UD에 대응해 UnsupportedOpcode로 보고.
  EVEX vcvtpd2dq/vcvttpd2dq/vcvtdq2pd도 함께 디코드 추가.
  기존 _fraction_to_h_bits의 방향 오버플로 포화 누락 수정.
- CPUID 광고 비트 정합성 (Python+C++ 동일 표): 구현됐는데
  광고 안 되던 GFNI·AVX512-FP16(leaf7 EDX23)·BITALG·
  FSGSBASE·CLWB·CMPXCHG16B·MOVBE·LAHF/SAHF·LZCNT 추가,
  시스템 비트(MSR/PAE/APIC/SEP 등) 제거, C++ 쪽 leaf7
  누락분(IFMA/CD/VBMI/VBMI2/VNNI/VPOPCNTDQ, subleaf1 전부)
  복원. XSAVE를 광고하면서 표준 형식 XSAVE/XRSTOR/
  XSAVEOPT(2432바이트, x87/SSE/AVX/opmask/ZMM_Hi256/
  Hi16_ZMM, XSTATE_BV·init-state 의미)와 leaf 0xD 열거를
  실구현해 광고와 일치시킴. XSAVEC/XSAVES는 미광고.
- 검증(실측): 신규 test_evex_rounding_cpuid 16개 — 독립
  참조(정확 Fraction + 비트 패턴 이진탐색)와 경계/랜덤
  900케이스 대조, 명령 단위 directed 결과, CPUID 표 전수,
  광고 기능 대표 명령 실행, XSAVE 왕복/부분 마스크.
  hostemu 전체 discover 189개 통과. 골든 251→287케이스
  (directed 31 + CPUID 전 leaf + XSAVE 2 + 거부 1) Python/
  C++ 비트 일치, 무작위 directed 차등 36케이스 불일치 0.
  aecompat_check 전부 PASS. verify_all 빠른 등급 31스위트/
  524테스트(러너 카운터 기준) 새 실패 0. 패치 0001~0044
  깨끗한 v5.7.1(50f3bc2 아카이브) 순서 적용 44/44 재확인,
  패치 0036 내장 x86_64.cpp/h 사본 재생성 후 적용본 바이트
  동일 확인.
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체,
  iOS 빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 서드파티
  GPU 플러그인, 후보 플러그인 실측(승인 대기), C++ GPU
  이식, directed rounding 실하드웨어 대조. CI 블로커 유지.
- 잔여: SME2 LUTI·FMLA / SVE2 crypto는 이번 슬라이스에서
  손대지 않음(반쪽 구현 방지). EVEX vcvtudq2ps/vcvtps2udq/
  vcvtpd2udq와 qq 원소 변환은 미디코드(UnsupportedOpcode).
  RN-SAE는 기존처럼 넓은 형태에서 허용(하드웨어 #UD 형태
  포함) — directed만 화이트리스트 강제. 슬라이스 A~D 전부
  로컬 미푸시(main 98e79855 이후).

## 슬라이스 A~D 푸시 + 잔여 E~H (2026-12-29 오후)

사용자 지시 "로컬 슬라이스 A~D 푸시하고 계속 작업해줘" (15:52).
푸시 먼저: 승인 1회, 28개 파일, main 헤드 `f89280f3` 검증 완료
(슬라이스 A~D: C++ SEH, FP16/GFNI, GPU 커널 경로, directed
rounding, CPUID/XSAVE). 워크플로 무변경, 서드파티 바이너리
미포함. 이후 슬라이스 E~H는 로컬 미푸시(두 번째 푸시 안 함).

- E SME2/SVE2 (Python ARM64): LUTI2/4 전 형태, ZA FMLA/FMLS
  3형태(.h/.s/.d, Fraction 정확 연산 fused 단일 반올림),
  SVE2 crypto(AESE/D/MC/IMC, PMULLB/T, RAX1, EOR3/BCAX/XAR,
  SM4E/KEY; S-box는 GF 역원+affine 생성). ID 레지스터 정정
  (SMFR0 SMEver 비트56, 과광고 없음), outer-product 오디코드
  제한 수정. AES/SM4 KAT, LUTI 124조합, 미지원 16종 보고 확인.
  잔여: bit-permute, 멀티벡터 AES, ZA ADD/BFMLA/SDOT 등,
  LUTI6, FP8, NEON crypto.
- F C++ GPU 이식: gpu_device.py 에뮬레이션 OpenCL 경로를
  pe_pf.h/.cpp에 이식(기본 NONE CPU 폴백 불변, opt-in OPENCL,
  real_gpu=false). 자체 샘플 PE C++ CPU/GPU·Python 4경로 출력
  비트 동일(2x2·64x64), 셀렉터 순서·missing 0·셋다운 후 객체
  0, 빌드 실패 시 CPU 폴백. 64x64 C++ 0.010~0.019초.
  패치 0043 재생성(6,550줄). 앱 JNI/Kotlin은 기본 NONE이라
  앱에서 OPENCL 제안은 아직 꺼져 있음(별도 결정).
- G EVEX 변환 잔여: udq/qq/uqq 변환 18종 Python+C++ 양쪽
  (24종 테이블 통합, 기존 오디코드 2건 수정), ER 화이트리스트
  확장, RN-SAE를 ER∪sae-only로 강제(비트 동일 인코딩 사유
  명시). 골든 287→302케이스 비트 일치, SUPPORTED 155.
  패치 0036 내장 x86_64.cpp 사본 통합 시 재생성.
- H 협업: HMAC 방 토큰(스코프·만료·사칭 차단·rate limit),
  TLS(≥1.2, 상호 TLS, 지문 핀닝, 순수 파이썬 EC P-256 X.509
  자체서명 생성기), SceneCRDT(LWW+OR-Set+RGA 순서+인과
  버퍼링+안티엔트로피), STUN RFC 5389. residual 테스트
  48개 중 47 통과·1 스킵(실UDP EPERM 실측). 한계: 베어러
  토큰, TLS 릴레이 종료(E2E 아님), ICE/TURN 없음, 톰스톤 GC
  없음, Python 레퍼런스 코어 수준.
- 통합 검증(실측): 패치 0001~0044 깨끗한 v5.7.1(50f3bc2
  git archive) 순서 적용 44/44, 적용본 x86_64.cpp·pe_pf.cpp
  소스와 바이트 동일. verify_all 빠른 등급 31스위트/524테스트
  전부 통과, 새 실패 0(신규 테스트는 스위트 카운터 밖:
  hostemu discover 214, residual 47+1스킵).
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취, 실제 서드파티 GPU
  플러그인, 후보 플러그인 실측(승인 대기), 실하드웨어 대조.
  CI 블로커(워크플로 교체는 사용자 몫) 유지.

## 슬라이스 E~H 푸시 + 잔여 I~K (2026-12-29 오후)

사용자 지시 "푸시하고 작업" (16:15). 푸시 먼저: 승인 1회,
22개 파일, main 헤드 `56294a2b` 검증 완료 (슬라이스 E~H:
SME2/SVE2, C++ GPU, EVEX 변환, 협업 auth/TLS/CRDT). 워크플로
무변경, 서드파티 바이너리 미포함. 이후 슬라이스 I~K는 로컬
미푸시(두 번째 푸시 안 함).

- I ARM64: SVE2 bit-permute(BDEP/BEXT/BGRP 전 크기),
  멀티벡터 AES x2/x4(SVE_AES2)+PMULL/PMLAL x2, SME2 ZA
  ADD/FADD/BFMLA/BFMLS/SDOT 계열, NEON crypto(AES/PMULL/
  SHA1/SHA256). ID 레지스터 과광고 정정(ISAR0 SHA2=1 등,
  ZFR0 AES=2/BitPerm=1). SHA-1/256 전체 해시를 명령
  시퀀스로 구동해 hashlib 대조. 잔여: NEON SHA512/SHA3/
  SM3/SM4, LUTI6, strided LUTI, FP8 dot, VL 128 고정.
- J x86 Python+C++: XSAVEC/XSAVES/XRSTORS 실구현+CPUID
  leaf D 정합(컴포넌트 비트 위치 오류 수정), MOVNTI/
  MOVDIRI/MOVDIR64B/ENQCMD/RDPID, 광고됐으나 미지원이던
  AVX512 VRANGE/VREDUCE/VFIXUPIMM/VFPCLASS/VRCP14/
  VRSQRT14(exact-rounded) 등 다수. 골든 302→333케이스
  비트 일치, 호스트 실측 579레인 비트 동일. 잔여:
  VP2INTERSECT/SHA512/AMX/AVX10/CET 등 미광고·미구현.
- K 협업: CRDT 톰스톤 GC(인과 안정성+gc-op 복제+stale
  스냅샷 부활 방지), E2E(X25519/Ed25519/HKDF/ChaCha20-
  Poly1305 RFC 벡터 검증, sender-key 래칫, 릴레이 와이어
  평문 부재 실측), ICE/TURN 클라이언트(후보/체크/노미
  네이션/consent, TURN allocate 전 과정 fake 서버 검증;
  실 NAT·실 TURN 할당은 자격증명 필요해 not-run).
- 통합 검증(실측): 낡은 미지원 단언 2곳 수정, 패치 0036
  내장 x86_64 사본·0043 pe_pf 재생성, 패치 0001~0044
  깨끗한 v5.7.1 순서 적용 44/44, 적용본 x86_64/pe_pf
  소스와 바이트 동일. hostemu discover 251개 통과,
  residual 75개 중 73 통과·2 스킵(실UDP EPERM),
  verify_all 빠른 등급 31스위트/524테스트 새 실패 0.
- **not-run**: Kotlin 컴파일·JUnit, Skia 의존 C++ 전체,
  iOS 빌드/IPA, 디바이스 렌더·실추론·실청취, 후보
  플러그인 실측(승인 대기), 실 NAT/TURN, 실하드웨어
  대조. CI 블로커(워크플로 교체는 사용자 몫) 유지.

## MSX1PaletteQuantizer 실측 (2026-12-29 오후)

사용자 승인(16:23 KST) 후 두 번째 실제 서드파티 .aex 실측.
harayoki/MMSXX_MSX1PaletteQuantizer v0.8b, MIT(Copyright (c)
2025 harayoki). 릴리스 zip SHA-256 `1873bd3d…`, .aex
75,264바이트 SHA-256 `5524b295…`. 바이너리는 /tmp에만,
저장소 미커밋. matchName 대체 없음(식별·보고만).

- readers: PE32+ x86-64, PiPL 이름 "MSX1 Palette
  Quantizer", 카테고리 MMSXX, 임포트 40개/9 DLL, 익스포트
  EffectMain·PluginDataEntryFunction2.
- 도달: 로드/DllMain/CRT → ABOUT("MSX1 Palette
  Quantizer, v0.8 (263169)…") → GLOBAL_SETUP(out_flags
  32768, out_flags2 134218752 = SmartFX+Threaded, float
  미선언) → PARAMS_SETUP 39개 → SEQUENCE_SETUP →
  SMART_PRE_RENDER → SMART_RENDER. missing_imports 0,
  missing_suites 0(Python·C++ 양쪽).
- 렌더(기본값, 그라디언트+체커): 16×16 고유색 12,
  32×32 14, 64×64·128×128 15(MSX1 팔레트 전체),
  알파 255. Python/C++ 16·32 출력 SHA·명령 수
  (2,112,478 / 8,441,307) 비트 동일. 이미지 육안 확인:
  팔레트 양자화+디더 패턴 정상. 파라미터 변형(Dither
  off, MSX2, 92-color, 8-dot None, Posterize 0) 전부
  서로 다른 출력. float 입력은 8bpc 변환 경로로 렌더.
- 성능: Python 16×16 14.23s(~148k instr/s), C++ 0.065s
  (~31M instr/s, 약 210×). 픽셀당 약 8,240명령이라
  1080p는 C++로도 분 단위 추정 — 게스트 알고리즘 비용,
  디바이스 실용성 미주장.
- 실측 중 고친 호스트 결함: (1) `66 0F 7E` MOVD 방향
  역전(Python+C++, extent_hint를 거꾸로 읽어 검은 화면),
  (2) iterate suite 이름 오기("PF Iterate8 Suite" 등
  정확한 대소문자·v1/v2 등록, C++ iterate16 스텁 해소),
  (3) PF_UtilCallbacks ansi sprintf/수학·iterate/
  iterate_origin 미구현(ABOUT 빈 문자열 원인),
  (4) float 수학 스텁이 float32를 double로 읽음
  (floorf/roundf/powf → Posterize 검은 화면; C++ powf
  등 누락 포함), (5) 누락 임포트 9종 스텁(onexit
  테이블, __stdio_common_vsprintf, Random_device 등),
  (6) C++ strncpy_s 누락·strcpy_s 시그니처 오류(파라미터
  이름 빈 문자열), (7) float 미선언 게스트에 float
  프레임 변환, (8) CLI 8bpc 모드·JSON 이스케이프.
  회귀 테스트 추가(MOVD 방향, suite 이름, ansi, float
  수학, 임포트 스텁, 골든 movd_movq_dir).
- 검증: hostemu discover 255개 통과, aecompat_check
  PASS, 골든 4테스트(334케이스 Python/C++ 패리티) OK,
  verify_all 빠른 등급 31스위트/524테스트 새 실패 0.
  패치 0043 재생성(pe_pf 델타; 합성 베이스에 git apply
  --check+적용 후 소스와 바이트 동일 확인). 패치 0036
  내장 x86_64 사본은 이미 현재 소스와 동일. 깨끗한
  v5.7.1 전체 44/44 순서 적용은 이번 슬라이스에서
  재실행하지 않음(/tmp 용량·클론 실행위험 검사로 중단;
  직전 I~K 슬라이스의 44/44가 마지막 전체 확인).
- **not-run/잔여**: Kotlin 컴파일·JUnit, Skia 의존 C++
  전체, iOS 빌드/IPA, 디바이스 렌더. 레거시 RENDER·
  Premiere BGRA 경로, 버튼(USER_CHANGED_PARAM)·커스텀
  UI 스와치, 시간 변화 거동 미측정. 16bpc 렌더 경로
  없음(게스트 8bpc 선언이라 해당 없음). 다음 후보
  (NF-Plugins 레거시, DropletLab, aod Rust, Momentum
  GPU, AeMcpNative AEGP)는 승인 대기.

## 저녁 점검 (2026-12-29 19:20 KST)

- 깨끗한 v5.7.1 소스 존재 확인(텍스트 읽기만):
  `~/workspace/absentmotion-editor/upstream`
  versionName=5.7.1, `.git/HEAD`=50f3bc2891d1….
  단 패치 0001~0044 전체 순서 적용 재실행은 이번에도
  실행하지 않음 — 스크래치 클론 목록 조회 결과가
  실행위험 검사에 걸려, 그 내용에 대한 git 실행·복사·
  패치 적용이 사용자 승인 전 금지됨(/tmp는 512M 중
  0 사용으로 비어 있음이 원인은 아님). 마지막 전체
  44/44 확인은 슬라이스 I~K 시점 기록 그대로이며,
  MSX1 수정 후 패치 0043 재생성본의 전체 순서 적용은
  여전히 미확인. 적용본 x86_64/pe_pf 바이트 동일도
  이번 점검에서는 재확인하지 않음(not-run).
- 56294a2b 이후 로컬 미푸시: 동기화 기록
  (16:17:33 KST) 이후 변경된 비-__pycache__ 파일
  29개(신규 6·기존 경로 수정 23, 합계 3,005,897바이트).
  범주: I ARM64 3, J x86 7, K 협업 4, MSX1 호스트
  수정 7, 패치 0036/0043·STATE·후보 문서·verify
  리포트 8. 워크플로 파일 무변경(목록에 없음),
  .aex 등 서드파티 바이너리 확장자 0, 비밀값 패턴
  (GitHub/AWS 토큰, 개인키, bearer, secret 할당) 0.
  이 STATE.md 기록 자체는 이미 29개에 포함된 파일의
  수정이라 미푸시 파일 수를 늘리지 않음(29 유지).
- verify_all 빠른 등급은 재실행하지 않음; 최신 기록
  2026-12-29 16:52, 31스위트/524테스트 통과와 충돌
  없음. **not-run 유지**: 패치 전체 적용(위 사유),
  Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS
  빌드/IPA, 디바이스 렌더·실추론·실청취.
- 푸시 시 29개 파일·약 3.0MB로 과거 22~33개 파일
  푸시가 승인 1회로 처리된 전례 범위 안이라 승인
  1회 예상(보장 아님).

## 통합 슬라이스 (2026-12-30 09:09 KST)

- 푸시 승인 만료로 기존 29개 파일 미푸시 상태 유지,
  원격 헤드 56294a2b 그대로. 이번 슬라이스 변경분도
  로컬에만 있음(푸시·다운로드 없음, matchName 대체 없음).
- x86 잔여: VP2INTERSECT/SHA512/SM3/SM4를 x86_min.py와
  native/x86_64.cpp/h에 구현(CPUID 광고 정합 포함).
  VP2INTERSECT는 호스트 실측 벡터, SHA512/SM3/SM4는
  hashlib·GB/T 32905/32907 벡터로 전체 압축/암호화 검증
  (test_x86_vp2_sha512_sm.py).
- ARM64 잔여: arm64_min.py에 NEON SHA512/SHA3/SM3/SM4,
  SVE2 crypto(AES/PMULL/BitPerm/SHA3/SM4), SME2
  LUTI2/LUTI4/LUTI6(연속·strided)와 ZA 다중벡터 연산,
  FP8 dot(NEON/SVE/SME, FPMR) 구현. ID 레지스터 광고는
  구현 범위와 정합하게 유지(strided-LUTI/LUTI6/FP8 전체
  기능셋은 미광고). 잔여: VL/SVL 128 고정, LUTv2 나머지,
  FP8 변환/FMLA 등.
- 패치 0036 내장 x86_64.cpp/h 사본을 현재 소스로 재생성
  (신규 파일 섹션 교체, index blob 해시 갱신; 타 6개 섹션
  무변경 확인). 0043은 pe_pf 무변경이라 그대로.
- 적용 검증: 0036(x86_64+pe_pf) → 0042(pe_pf) →
  0043(pe_pf) 섹션을 빈 트리에 git apply해 x86_64.cpp/h,
  pe_pf.cpp/h 4개 모두 현재 소스와 바이트 동일 확인.
  단 깨끗한 v5.7.1 베이스에 0001~0044 전체 순서 적용
  재실행은 이번에도 not-run: upstream 체크아웃이
  실행위험 검사에 걸려 git archive/복사/적용이 사용자
  승인 전 금지됨. 마지막 전체 44/44 확인은 슬라이스
  I~K 시점 기록이며, 이번 변경은 0036 신규 파일 섹션
  뿐이고 후속 패치는 x86_64를 건드리지 않음.
- verify_all 빠른 등급 재실행(2026-12-30): 31스위트/
  524테스트, 새 실패 0, 알려진 실패 0
  (verify/report-20261230-090942.json).
- **not-run 유지**: 패치 전체 44/44 재적용(위 사유),
  Kotlin 컴파일·JUnit, Skia 의존 C++ 전체, iOS 빌드/IPA,
  디바이스 렌더·실추론·실청취, 실 NAT/TURN, 실하드웨어
  대조. CI 블로커(워크플로 교체는 사용자 몫) 유지.

## 푸시 + 잔여 슬라이스 (2026-12-30 저녁)

- 로컬 33개 파일 푸시 완료: 승인 1회, main 헤드
  d712e0d8 검증, 동기화 기록 갱신. 워크플로 무변경,
  서드파티 바이너리 미포함.
- ARM64: FP8 변환(CVTL/FCVTN 계열)·FMLAL/FMLALL/FMMLA/
  FMOPA, LUTv2 MOVT 등 구현(arm64_min.py). 테스트
  test_arm64_sme2_crypto+test_macho_arm64 108개 통과.
  FP8 ID 레지스터 미광고 유지(전체 기능셋 아님).
- x86 AMX: TILE/INT8/BF16 12종 Python+C++ 실구현,
  CPUID 1DH/1EH·XFD/XSAVE 정합, 골든 352케이스 비트
  일치, test_x86_amx 22개. AVX10/CET 미광고 사유 기록.
- 검증 강화: tools/patch_series_check.py 신설(verify_all
  자동 편입), 패치 44개 엄격 파싱·부분 적용 시뮬레이션
  (old 5,532줄 중 3,296줄 대조 검증), 내장 사본 11/11
  바이트 동일. 깨끗한 v5.7.1 전체 적용은 여전히 not-run.
- 패치 0036 내장 x86_64.cpp/h 사본 재생성, mirrors PASS.
- verify_all 빠른 등급 32스위트/529테스트 전부 통과
  (residual_check 1회 일시 실패 후 재실행 통과).
- **not-run 유지**: Kotlin 컴파일·JUnit, Skia 의존 C++
  전체, iOS 빌드/IPA, 디바이스 렌더·실추론·실청취,
  실 NAT/TURN, 실하드웨어 대조, 패치 전체 44/44 재적용.
  CI 블로커(워크플로 교체는 사용자 몫) 유지. 이번
  슬라이스는 로컬 미푸시.

## 푸시 + 잔여 A~C (2026-12-31 아침)

- 로컬 19개 파일 푸시 완료: 승인 1회, main 헤드
  f208fdd7 검증, 동기화 기록 갱신. 워크플로 무변경,
  서드파티 바이너리 미포함. 이후 슬라이스 A~C는 로컬
  미푸시(두 번째 푸시 안 함).
- A AE 호스트 잔여(Python+C++ 패리티): 레거시 RENDER
  8/16/32bpc, Premiere BGRA(음수 rowbytes bottom-up,
  Pixel Format Suite 실구현), 16bpc SmartFX, 버튼
  USER_CHANGED_PARAM(SUPERVISE 게이트), 커스텀 UI
  스와치(register_ui/Drawbot 모델링), 시간 변화.
  자체 샘플 PE로 실측, test_legacy_paths 13개 통과.
  모델링 상수는 코드 주석 명시, 실게스트 실측은
  승인 대기. 키프레임 보간 미모델링.
- B ARM64: VL/SVL 128 고정 해제(128/256/384/512),
  코어 SVE·SVE2 crypto·베이스 SME VL-generic,
  LUTv2 MOVT 청크 일반화, SME ZA FP8 FMLAL/FMLALL
  전 형태. ID 레지스터 과광고 없음(FP8 미광고 유지).
  Z 플래그/Z 레지스터 aliasing 버그 수정. 테스트
  135개 통과. 잔여: SME2 멀티벡터 VL≠128, FVDOT,
  EXT VL>128 등 unsupported 보고.
- C x86(Python+C++): CET 섀도스택/IBT 기초(opt-in,
  미광고), AVX10.2 VMINMAX 부분집합(미광고 유지,
  광고 계약 근거 문서화). 골든 365케이스 비트 일치,
  패치 0036 미러 11/11. 테스트 146개 통과.
- 통합 검증: verify_all 빠른 등급 32스위트/529테스트
  전부 통과, 새 실패 0. 패치 0043 재생성, 미러 PASS.
- **not-run 유지**: Kotlin 컴파일·JUnit, Skia 의존 C++
  전체, iOS 빌드/IPA, 디바이스 렌더·실추론·실청취,
  패치 전체 44/44 재적용, 실 NAT/TURN, 실하드웨어
  대조, 후보 플러그인 실측(승인 대기). CI 블로커
  (워크플로 교체는 사용자 몫) 유지.
