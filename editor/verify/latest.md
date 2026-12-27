# 검증 리포트 2026-12-28T00:41:37+09:00 (quick)

> 이 리포트는 static/offline-numeric/offline-render 등급만 포함한다. Kotlin/C++ 호스트 컴파일과 디바이스 렌더는 CI·실기기 검증이 따로 필요하며 여기서 통과로 치지 않는다.

- 스위트 10개: 통과 10 / 실패 0 / 미실행 0
- 테스트 합계 292개, 새 실패 0개, 알려진 실패 0개, 고쳐진 것으로 보이는 항목 0개

| 스위트 | 등급 | 상태 | 테스트 | 초 |
|---|---|---|---|---|
| unittest:group-a | offline-numeric | pass | 31 | 0.67 |
| unittest:group-b | offline-numeric | pass | 33 | 0.12 |
| unittest:group-c | offline-numeric | pass | 26 | 0.09 |
| pytests:group-d | offline-numeric | pass | 10 | 0.21 |
| unittest:foundation | offline-numeric | pass | 63 | 1.69 |
| unittest:apps | offline-numeric | pass | 78 | 0.43 |
| script:track_bake_check | offline-numeric | pass | 14 | 0.05 |
| static:patches | static | pass | 16 | 0.05 |
| static:catalog | static | pass | 4 | 0.02 |
| static:render-json | static | pass | 17 | 0.06 |
