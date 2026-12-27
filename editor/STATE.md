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
       SkSL 193/193, simulation.h 20/20. Metal 백엔드 실구현 잔여.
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

패치 스택: 0001~0012 전부 깨끗한 v5.7.1에 순서 적용 검증 완료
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
- 남은 것: 워크플로 교체 후 CI 재실행, 호스트 패치 0017 연결,
  UI 연결, 실추론, 디바이스 검증. 전 완료 아님.
