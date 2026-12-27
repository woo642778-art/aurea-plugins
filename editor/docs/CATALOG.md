# 카탈로그 통합 (배치 11): 인덱스 · 팩 · 지연 로딩

작성: 2026-12-27. 베이스 AbsentMotion v5.7.1(Apache-2.0, NOTICE 유지,
수정 파일 변경 표시, 상표 미사용). 호스트 패치
`host/patches/0007-catalog-ui.patch`, 생성기 `tools/build_catalog.py`,
인덱스 `catalog/catalog-index.json`.

## 실측 수 (정직하게)

- 변환본 정의 파일은 **2,555개**다 (shader 2,540 + shader3d 15).
  STATE.md의 "2,557개"는 `converted/index.json`과 `failures.json`까지
  센 파일 수다. 인덱스는 정의를 기준으로 센다.
- 전체 인덱스 항목 **3,116개** = available 2,555 + pending 561
  (panel 446 + audio 115). 템플릿 재도입분은 아직 정의가 없어 0개이며,
  구조(kind=template)만 예약돼 있다.
- 카테고리 68개, 프리셋 합계 38,857개, 파라미터 합계 289,422개
  (pending은 원본 plugin.json 기준).
- 정의 JSON 총량 219,374,269바이트(약 215MB), deflate 팩
  36,228,594바이트(약 35MB), 인덱스 1,345,221바이트(약 1.3MB).

## 왜 인덱스+팩인가

순정 카탈로그는 시작 시 정의 275개를 전부 파싱하고 네이티브에
등록한다. 같은 방식을 2,555개(215MB JSON, 파라미터 28만 개)에 쓰면
시작 시간과 메모리가 무너진다. 그래서:

- **인덱스만 eager 로딩** (`assets/aurea/catalog-index.json`):
  id/runtimeId, 이름, 카테고리, 종류, 상태, 벤더, 정의 파일명,
  바이트 수, sha256, 파라미터/프리셋/패스 수, 정규화 검색 토큰.
  카테고리·종류 집계(개수 포함)도 들어 있어 UI가 목록을 그릴 때
  항목을 스캔하지 않는다.
- **정의는 lazy 로딩** (`assets/aurea/catalog.zip`): 적용/상세 진입
  시점에 해당 파일만 추출 → sha256 검증 → `EffectDefinition.parse`
  → 네이티브 등록(`runtimeXml`) → LRU 32개 캐시 + filesDir
  `aurea-catalog/` 파일 캐시(재사용 시 팩 재스캔 없음).
- 프로젝트가 compat 이펙트를 참조하면 `EffectCatalog.find()`가 같은
  경로로 지연 로딩한다. 등록 훅은 엔진 스레드가 네이티브 엔진 생성
  시점에 설치한다(`registerCompatInto`).

## 번들 vs 온디맨드 결정

**번들 에셋이 기본**이다. 근거: 팩 35MB는 베이스 IPA(약 82MB,
upstream 실측)에 비해 감당 가능하고, 이펙트는 오프라인에서 바로
써야 하며, 온디맨드는 다운로드 실패·버전 불일치·심사/호스팅 운영을
추가한다. 인덱스 1.3MB는 항상 번들한다.

온디맨드 seam은 남겨 뒀다: `CompatPackSource.Downloaded`가 카테고리별
팩 파일을 같은 형식으로 읽는다. 전환 조건은 (a) 팩이 수백 MB로
커질 때(panel/audio/템플릿 에셋 동봉), (b) 카탈로그를 앱 업데이트와
분리해 자주 갱신할 때. 그 경우 인덱스의 sha256/바이트 수로 다운로드
검증하고 `filesDir/aurea-packs/`에 둔다. 모델 가중치는 이 결정과
무관하게 온디맨드(라이선스·용량, 배치 2)다.

## pending 재도입 구조

panel/audio/템플릿은 어댑터 배치가 정의를 만들면 같은 스키마로
들어온다. 생성기는 `converted/index.json`(변환기 인벤토리)의
not-converted 행을 pending 항목으로 넣고 원본 plugin.json에서
카테고리·파라미터·프리셋 수를 채운다. 어댑터 정의 JSON을
`--extra DIR`로 넘기거나 `converted/`에 넣으면 해당 항목이
available로 바뀐다. UI는 pending을 종류와 함께 비활성 표시한다
(구조는 보이되 적용 불가 — 없는 기능을 있는 척하지 않는다).

## UI (패치 0007)

- 이펙트 브라우저 카테고리 목록에 "AUREA Catalog" 진입점 추가
  (카탈로그 에셋이 번들된 빌드에서만 표시).
- `CompatCatalogBrowser`: 검색(토큰 접두 매칭, 이름 순위), 카테고리
  목록(개수 표시), 종류 필터 칩, 결과 행(이름/카테고리/종류/
  파라미터·프리셋 수), 탭=적용, Presets=상세(프리셋 적용 경로 공유).
- 적용은 순정 `add()` 경로를 그대로 탄다(최근/즐겨찾기/습관 학습
  포함). 썸네일은 아직 없다(정의별 썸네일 렌더는 잔여).

## 생성·검증

```
python3 editor/tools/build_catalog.py --check
python3 editor/tools/build_catalog.py --pack editor/catalog/catalog.zip --check
```

`--check`는 개수 합계, id 유일성, 전 항목 sha256/바이트, 팩 내용
목록·CRC·표본 해시를 검증한다. 출력은 결정적이다(정렬, 고정 zip
타임스탬프, 벽시계 필드 없음; `sourceHash`가 빌드를 식별).
`catalog.zip`은 재생성 가능하므로 저장소에 넣지 않는다
(`catalog/.gitignore`). CI가 빌드 시점에 생성해
`shared/assets/aurea/`에 스테이징한다 (`docs/IPA.md`).

## 잔여

- Kotlin/C++ 컴파일·디바이스 렌더 미검증(로컬 툴체인 부재, CI 담당).
- 썸네일/히어로 이미지 없음. 검색은 인덱스 토큰 기준(설명 본문·
  프리셋 이름 검색 없음).
- 팩 스캔은 순차 ZipInputStream이다(첫 적용 시 최대 35MB 스캔,
  이후 파일 캐시). 체감이 문제면 첫 카탈로그 진입 시 백그라운드
  전체 추출로 바꾼다.
- 색 공간 정합 등 렌더 품질 잔여는 기존 배치 기록 참조.
