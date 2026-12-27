# True Motion 그룹 C — 자체 구현

소스 없음(APK 추출 금지) 전제로, AbsentMotion 5.7.1 베이스에 없는
부분을 자체 구현한 참조 모듈(Python) + 호스트 패치 초안이다.
기존 베이스 확인: `VideoDownloader`/`DownloadFormats`(영상 다운로더),
`ToolsCustomize`/`ThemeMaker`(도구 순서·테마), `library/`(프로젝트·
프리셋 저장)는 있으나 노드 에디터, AE JSON/Lottie 임포트, 통합 에셋
라이브러리 인덱스, 해시검증 다운로드 큐, 홈 화면 설정 모델은 없었다.

## 구성 (`group_c/`)

- `model.py` — 공용 컴포지션 모델: 레이어/키프레임/큐빅베지어 이징
  (hold·공간 탄젠트 포함), `Property.value_at`, 구조 검증(부모 순환 등).
- `node_graph.py` — 노드 에디터 코어: 타입 포트(float/vec/color/bool,
  float 브로드캐스트), 입력당 와이어 1개(교체), 순환 검출+롤백,
  위상정렬(Kahn), 더티 전파 증분 평가, mute 바이패스, 내장 노드
  (constant/time/vec2/color/사칙·min/max/power/sin·cos·sqrt·floor·
  fract/clamp/mix/smoothstep/length/normalize/split/output), 직렬화.
- `lottie.py` — Lottie/Bodymovin 파서: 레이어 7종(프리컴프/솔리드/
  이미지/널/셰이프/텍스트/오디오), 애니메이션 transform(오퍼시티·
  회전·위치 분리차원·스케일·앵커), 이징/hold/공간 탄젠트, 셰이프
  그룹(rect/ellipse/path/fill/stroke/trim/transform/그라디언트 폴백),
  이미지·프리컴프 에셋, 마커, 블렌드/매트, 마스크·이펙트 이름 기록.
  미지원 항목은 `Composition.warnings`에 남긴다.
- `ae_json.py` — AE JSON 임포터: `compositions[]/layers[]` 형태,
  필드명 변형 정규화, 키프레임 이징(베지어/influence/보간타입),
  부모 이름·인덱스 해결, 이펙트/마스크/익스프레션 기록(평가 안 함).
  Lottie 문서는 자동 위임.
- `assets.py` — 에셋 라이브러리: 종류 판정, 토큰/접두 검색+관련도,
  종류·태그·즐겨찾기·크기 필터, 태그 집계, SHA-256 중복 그룹,
  컬렉션, 사용 기록, 누락 정리, 임포트 계획(충돌 이름·중복 해시
  스킵, 파일시스템 무접촉), 직렬화.
- `downloads.py` — 다운로더/소재 관리 코어(네트워크 없음): 상태기계
  (queued→resolving→downloading→verifying→completed/failed/paused/
  cancelled, 불법 전이 거부), 우선순위+동시성 스케줄링, 청크 수신·
  재개 오프셋·해시 프라이밍, SHA-256/크기 검증, 재시도 한도+백오프,
  쿼터, URL 검증(자격증명 내장 거부), 파일명 새니타이즈·중복 회피,
  영속화(활성 상태는 paused로 복원).
- `home.py` — 홈 커스터마이징: 섹션 순서/숨김, 위젯, 고정 도구,
  테마 색상+WCAG 대비 검증, 열 수/밀도/인사말/배경/최근 개수,
  로드 시 알 수 없는 ID 제거 보고, v1→v2 마이그레이션.

## 테스트

```
cd editor/features/group-c && python3 -m unittest discover -s tests -v
```
26개 테스트(노드 9, Lottie 2, AE JSON 2, 에셋 4, 다운로드 6, 홈 3).

## 호스트 패치

`editor/host/patches/0015-group-c-features.patch` — Kotlin 초안
(`features/groupc/NodeGraph.kt` 실제 코어, `GroupCFeatures.kt` 임포트/
에셋/다운로드/홈 계약 타입). 깨끗한 업스트림에 `git apply --check`
통과 확인(2026-12-27). UI 연결·JSON 파서 실구현·네트워크 전송 계층·
Kotlin 컴파일 검증은 잔여.
