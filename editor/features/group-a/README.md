# True Motion 그룹 A 자체 구현 (2026-12-27)

소스 없음(APK 추출 금지). AbsentMotion 5.7.1(Apache-2.0) 베이스 +
기존 패치를 대조해 **없는 부분만** 원본 로직으로 구현했다.
참조 구현은 Python(표준 라이브러리만), 호스트 연결은 패치 0013 초안.

## 있는 것 / 없는 것 대조

| 기능 | 베이스+기존 패치에 이미 있음 | 없었던 것 → 이번 구현 |
|---|---|---|
| 네이티브 파티클 | `particles.{h,cpp}` 9종(snow~layer), point/line/area/outline 이미터, continuous/burst/beats 방출, 중력/바람/스월/드래그/깊이, 결정적 닫힌형 Simulate; 패치 0007 상태버퍼·체크포인트 | **프리셋 라이브러리 14종, 포스 필드(attractor/repeller/vortex/turbulence/drag-zone), floor/walls 콜라이더(바운스+마찰+정착), 서브이미터(죽을 때 자식 방출, 세대·총량 캡), 트레일 샘플링** → `particles.py` |
| 오디오 애니메이션 | `Beats.kt` 온셋/템포 검출+Mark Beats, beat-* 이펙트 9종(beat uniform), 패치 0008 64밴드 스펙트럼 탭→셰이더, 오디오 DSP 그래프 | **임의 속성 바인딩(엔벨로프/밴드 Goertzel/온셋), 키프레임 베이크(게이트·감마·스무딩·프레임 양자화·RDP 단순화), 온셋 마커, BPM 추정, 스펙트럼 바 스무딩+피크홀드, 바인드 프리셋 5종** → `audio_anim.py` |
| 컬러 그레이딩 | Color Wheels(lift/gamma/gain/offset), Levels, Color Balance, Hue/Sat; 패치 0012 curve/gradient LUT 자식+`color_lut.h`(sRGB/리니어·톤맵) | **편집 커브(마스터/RGB 단조 큐빅, hue-vs-hue/sat/luma 랩어라운드), 휠 퍽→RGB(휘도 0), 온도/틴트 화이트밸런스, HSL 퀄리파이어 소프트 마스크, .cube 파싱/쓰기/트라이리니어 적용/베이크, 그레이드 노드 스택, 스코프(히스토그램/웨이브폼/퍼레이드/벡터스코프)** → `color_grade.py` |
| 플러그인 도구 | 패치 0011 panel 런타임(QuickJS·컨트롤 13종·레이어/프로젝트 API), 패치 0009 내장 카탈로그 브라우저 | **사용자 플러그인 패키지(.zip+manifest.json) 매니페스트 스키마 검증, 아카이브 검사(경로 탈출·크기/개수 캡·실행 없이 검사), 호스트 버전 호환(semver), 권한 위험도 분류, 설치/업그레이드/다운그레이드 차단/활성·비활성/제거 레지스트리** → `plugin_tools.py` |

## 검증

`python3 -m unittest discover -s tests` — **31/31 통과** (수치 테스트:
결정성, 프리웜 인구, 어트랙터 흡인, 바닥 정착, 서브이미터 캡,
온셋/BPM 120 검출, 밴드 에너지 분리, 베이크 범위/단순화/게이트,
커브 단조성·S커브, 휠 휘도 0·중립 항등, 퀄리파이어 선택,
.cube 왕복·항등·베이크 오차, 스코프 카운트 합계,
패키지 탈출 거부, 업그레이드/다운그레이드 규칙).

## 호스트 연결 (잔여)

- `editor/host/patches/0013-group-a-features.patch` 초안: Kotlin 계약
  파일 1개 신설(`features/GroupA.kt`) — 프리셋/필드/바인드/그레이드/
  플러그인 매니페스트 데이터 계약만. UI·렌더러 연결은 미구현.
- Kotlin/C++ 컴파일·디바이스 검증 not-run (CI 소관).
- 파티클 필드/서브이미터를 C++ `particles.cpp` Simulate에 넣는 것,
  베이크 키프레임을 타임라인에 쓰는 UI, 커브/스코프 편집 UI,
  플러그인 설치 UI+파일 피커는 다음 단계.
