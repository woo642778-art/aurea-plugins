# 배치 11(카탈로그 통합 UI) + 12(IPA 준비)

작성: 2026-12-27. STATE.md 수정·푸시·설치·Drive 동기화 없음.
저장소는 aurea-plugins 하나만, vine-editor 사용 없음. 베이스
AbsentMotion v5.7.1(Apache-2.0, NOTICE 유지, 수정 파일 변경 표시).

**한 줄 요약**: 카탈로그 인덱스(3,116항목)와 지연 로딩 브라우저 UI
패치 0007, 잔여 인터페이스 패치 0008, unsigned IPA 워크플로
(로컬 파일)를 만들었다. IPA 자체는 아직 만들지 못했다 — 워크플로
파일을 `.github/workflows/`에 넣는 푸시가 GitHub App 권한
(`workflows` 없음)에 막혀 있고, 로컬에 macOS/Xcode도 없다.

## 1. 카탈로그 (배치 11)

- 생성기 `editor/tools/build_catalog.py`, 인덱스
  `editor/catalog/catalog-index.json` (1.3MB), 설계
  `editor/docs/CATALOG.md`.
- 실측: 정의 **2,555개**(shader 2,540 + shader3d 15; STATE의
  2,557은 index/failures 파일 포함 수), 전체 항목 **3,116개**
  (available 2,555 + pending panel 446/audio 115, 템플릿 0),
  카테고리 68, 프리셋 38,857, 파라미터 289,422, 정의 총량
  219,374,269B, 팩(zip) 36,228,594B.
- 구조: 인덱스만 eager 로딩, 정의는 팩에서 추출+sha256 검증+
  파싱+네이티브 등록을 첫 사용 시점에 수행(LRU 32 + filesDir
  캐시). pending은 원본 plugin.json으로 카테고리/수를 채워
  구조에 포함, 어댑터 정의가 생기면 `--extra`로 available 전환.
- 번들 vs 온디맨드: **번들 기본**(팩 35MB, 오프라인 필수),
  온디맨드는 `CompatPackSource.Downloaded` seam만 예약.
- 패치 `0007-catalog-ui.patch`: `CompatCatalog.kt`(인덱스/검색/
  지연 로딩), `CompatCatalogBrowser.kt`(검색·카테고리·종류 필터·
  적용/프리셋 상세), `EffectCatalog` 통합(find 지연 로딩, 등록
  훅), 브라우저 진입점, 엔진 스레드 2곳 등록 훅 설치.

## 2. IPA (배치 12)

- 기존 `.github/workflows/editor-ios.yml` 확인: 시뮬레이터 빌드만,
  패치 0001만 적용, IPA 없음.
- 완성본 `editor/ci/editor-ios.yml` (**로컬 파일, 푸시 대상 제외**):
  패치 0001–0008 적용 → 카탈로그 에셋 스테이징 → Skia iphoneos
  빌드(캐시) → `AM_UNSIGNED=1 ios/build.sh iphoneos Release` →
  IPA 검증(Payload/카탈로그 에셋/unsigned/sha256) → 아티팩트.
- 블로커 정확한 지점: Muse GitHub App에 `workflows` 권한이 없어
  `.github/workflows/` 생성·수정 푸시가 GitHub에서 거부된다.
  파일 내용 전체와 사용자 직접 추가 절차, 사이드로딩
  (SideStore/AltStore/Sideloadly, 개발자 모드, 7일 서명)은
  `editor/docs/IPA.md`.

## 3. 잔여 인터페이스 (패치 0008)

실추론·트래킹 UI·Element 씬 렌더러는 완성하지 못했고, 계약과
seam까지만 고정했다. 가짜 구현으로 폴백을 대체하지 않았다.

- **실추론**: `shared/cpp/ml_backend_bridge.h`(프레임 리드백
  계약: 계획 크기 RGBA8 스냅샷, 워커 스레드, 실패 시 폴백 유지 +
  백엔드 등록 경로), `ai/MlEffectBackend.kt`(매니페스트 id →
  베이스 AiModel 레지스트리 5개, 텐서 변환 헬퍼, `run()`은
  리드백/정규화 미완이라 null 반환=폴백). 잔여: 리드백 래스터라이저,
  JNI 콜백 shim, 모델별 정규화/타일 스티칭, 깊이·얼굴·NAFNet 등
  ncnn 변환과 다운로드 항목, 셰이더의 ML 출력 샘플링 배선.
- **트래킹 UI**: `ui/editor/TrackPanel.kt`(방법/적용 모드 선택,
  방법별 시드 수, 신뢰도 요약, 베이크 콜백; CameraSolve/
  GeoTracker 비활성 표시). 잔여: 프리뷰 시드 배치, 분석 실행/
  진행/취소, 신뢰도 그래프, 네비게이션 진입 연결.
- **Element 씬 렌더러**: `shared/cpp/scene_pass.h`(컬러 RGBA16F /
  깊이 R32F 선형 거리 / 노멀+러프니스 타깃 계약, PBR 재질,
  Null 렌더러). 잔여: 래스터라이저 본체, 재질/텍스처 업로드,
  깊이 타깃을 `aurea_depth_map` 자식에 연결(현재는 레이어 이미지
  생산자 유지).

## 4. 검증

- 카탈로그: `build_catalog.py --pack … --check` 통과
  (개수 합계, id 유일성, 전 항목 sha256/바이트, 팩 목록·CRC·
  표본 해시). 팩 파일은 검증 후 삭제(재생성 가능, gitignore).
- 패치: 깨끗한 v5.7.1에 0001→0008 순차 `git apply --check` +
  적용 전부 성공.
- 워크플로: YAML 문법 파싱 통과(신규/기존 모두).
- 미검증: Kotlin/C++ 컴파일, CI 실행, IPA 생성, 디바이스 설치/
  렌더. 로컬 macOS/Xcode 부재. 첫 CI 실행이 그 시작점이다.

## 5. 산출물 목록

- `editor/tools/build_catalog.py`, `editor/catalog/catalog-index.json`,
  `editor/catalog/.gitignore`
- `editor/host/patches/0007-catalog-ui.patch`,
  `editor/host/patches/0008-residual-interfaces.patch`
- `editor/ci/editor-ios.yml` (로컬 전용, 푸시 제외 명시)
- `editor/docs/CATALOG.md`, `editor/docs/IPA.md`, 이 문서
