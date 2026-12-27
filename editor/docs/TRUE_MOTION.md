# True Motion 병합 체크리스트

2026-12-27 사용자 지시: "true motion의 기능들 소스들 하나도 빠짐 없이 다
넣어 오픈소스니까 상관 없어."

## 출처 검증 (2026-12-27 재확인)

- 검색 결과: Mushroom65 프로필 캐시(46일 전 크롤)에 "TrueMotion Public —
  True Motion Next, Android motion graphics editor based on AbsentMotion 4.0,
  with native particles, audio animation, color grading and plugin tools"로
  표시됨. AbsentMotion README도 "Thanks to TrueMotion by Mushroom65 ...
  including the Particles effect"로 크레딧.
- 그러나 현재 직접 확인: `https://github.com/Mushroom65/TrueMotion` HTTP 404,
  `git clone` 인증 요구로 실패, GitHub API `users/Mushroom65/repos` 빈 목록.
  즉 지금은 공개 접근이 불가능하다(비공개 전환 또는 삭제 추정).
- 따라서 소스를 그대로 병합할 수 없다. IPA에서 코드 추출은 하지 않는다.
- 필요 조치: 사용자에게 저장소 링크(또는 소스 아카이브) 요청. 링크를 받으면
  라이선스·버전·플랫폼 확인 후 고지·변경 표시를 지켜 병합한다.
- 동명 무관 프로젝트(instax-dutta/truemotion MCP 서버 등)는 대상이 아니다.

## 기능 전수 체크리스트 (병합 대상, 소스 확보 시 대조)

AbsentMotion 5.7.1 베이스에 이미 있는 것과 True Motion 고유로 알려진 것을
구분한다. 소스 확보 후 파일 단위로 대조해 빠짐없이 표시한다.

### True Motion 고유/확장 (우선 병합)
- [~] 네이티브 파티클 시스템 (AbsentMotion 4.4+에 아이디어 반영됨, 원본 대조 필요)
- [~] 오디오 애니메이션 (비트/스펙트럼 반응)
- [~] 컬러 그레이딩 도구
- [~] 플러그인 도구 (plugin tools)
- [~] 모프 (morph) — 그룹 B 자체 구현 코어 완료(2026-12-27, `editor/features/group-b/`, 패치 0014; UI/직렬화/렌더 연결 잔여)
- [~] 본 리그 에디터 (bone rig) — 그룹 B 자체 구현 코어 완료(2026-12-27, `editor/features/group-b/`, 패치 0014; UI/직렬화/렌더 연결 잔여)
- [~] 벡터 에디터 — 그룹 B 자체 구현 코어 완료(2026-12-27, `editor/features/group-b/`, 패치 0014; UI/직렬화/렌더 연결 잔여)
- [~] 협업 (collaboration)
- [~] 에셋 라이브러리
- [~] 캐릭터 애니메이터/포즈 — 그룹 B 자체 구현 코어 완료(2026-12-27, `editor/features/group-b/`, 패치 0014; UI/직렬화/렌더 연결 잔여)
- [~] 노드 에디터
- [~] AE JSON / Lottie 임포트
- [~] 다운로더/소재 관리
- [~] 홈 화면 커스터마이징
- [~] 프로젝트 공유/병합
- [~] True Motion 전용 이펙트 (누락분 포함 전수)

### 베이스(AbsentMotion 5.7.1)에 이미 존재 — 대조만
- 타임라인/레이어/부모/클리핑 마스크, 전 값 키프레임+그래프 이징
- 3D 카메라/라이트/모델, 로토스코프 마스크
- 모션/얼굴/오브젝트 트래킹, 배경 제거, AI 슬로모, 자막
- 오디오 이펙트, MP4/MOV/WebM/GIF 내보내기, 프로젝트 버전 관리

## 상태
- 소스 접근 불가로 병합 보류. 기능 구현 자체는 우리 에디터 배치 계획에
  포함해 자체 구현으로 진행 가능하나, "소스 그대로"는 링크 확보 후에만 가능.
- 2026-12-27 사용자가 Drive 파일 링크를 제공했으나 확인 결과
  "True Motion v2.6.5.apk"(123,206,535바이트, Android 패키지)였다.
  바이너리라 코드 추출·디컴파일은 하지 않았고 병합에 사용하지 않는다.
  소스 아카이브나 저장소 링크가 오면 라이선스 검증 후 병합한다.

## 자체 구현 상태 (2026-12-27)
소스 없이 전 항목을 자체 구현으로 진행했다. 참조 구현+테스트는
`editor/features/group-a~d/`, 호스트 패치 초안은 0013~0016.
테스트 합계 100개 통과(A31+B33+C26+D10). 남은 것은 UI 연결,
Kotlin/C++ 컴파일(CI), 디바이스 검증, 실시간 협업 서버,
True Motion 전용 이펙트 원본 대조(소스 확보 시)다.
