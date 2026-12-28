# 배치 6: 파티클 / 컴퓨트 / 상태 시뮬레이션

작성: 2026-12-27. 범위: STATE.md 배치 6. 설치·푸시·Drive 동기화 없음.
STATE.md 수정 없음(부모 통합). DustTransition 원본/변환본은 건드리지
않았다(인벤토리에는 포함, 메타데이터 주입 제외).

검증 한계(먼저 명시): Kotlin/C++ 전체 호스트 컴파일은 이 환경에서
불가하다(Xcode/Android SDK/Skia 헤더 없음, java/kotlinc 없음). 대신
`simulation.h`는 g++로 실제 컴파일·실행했고, 패치는 깨끗한 v5.7.1
클론에 0001→0006→0007 순서로 `git apply --check`+적용까지 검증했다.
오프라인 렌더는 CanvasKit(실제 Skia SkSL)이며 iPad/디바이스 렌더가
아니다. Metal compute 백엔드는 인터페이스만 있고 실구현은 잔여다.

산출물:

- `editor/host/patches/0007-particle-compute.patch` (4파일, +738/-1)
  — `shared/cpp/simulation.h` 신설, effects.h/cpp, EffectDefinition.kt
- `editor/tools/particle_mapping.py` — 분류 + `x-compat.simulation` 생성
- `editor/tools/particle_inventory.py` — 전수 인벤토리 스캔
  (`editor/batches/particle-compute-inventory.json`)
- `editor/tools/apply_particle_metadata.py` — 변환본 106개 주입
  (Newton은 셰이더 변경 포함 재변환, 보존 해시/매니페스트 검증)
- `editor/tools/convert.py` — simulation 메타데이터 연결, Newton
  상태 버퍼 uniform + 런타임 valid 게이트
- `editor/tools/particle_sim_check.cpp` — simulation.h 수치 검증 18개 (2026-12-28 실측 정정)
- `editor/tools/particle_render_check.mjs` — 대표 렌더 + Newton sim
  (`editor/render/particle-results.json`, PNG `editor/render/particle/`)
- `editor/tools/host_graph_check.mjs` — `--time` 옵션, aurea_sim_*
  폴백(valid=0) 채움

주의(통합 시): 작업 중 다른 배치가 같은 번호의
`0007-audio-dsp.patch`, `0007-catalog-ui.patch`와 0008/0009를 만들었다.
이 패치는 지시된 이름 `0007-particle-compute.patch`를 유지했다.
알파벳 순서로 전부 적용하면 이 패치까지는 적용됐고 0009에서
effects.cpp/h 충돌로 멈췄다(0009 쪽 순서/리베이스 문제로 보이며,
이 배치 단독으로는 0001~0006 뒤에 깨끗이 적용된다). 번호 재배정은
부모 통합에서 결정할 것.

---

## 1. 전수 인벤토리 (측정값)

카탈로그 3,094개 전수 스캔(`particle_inventory.py`): shader 2,518 /
shader3d 15 / panel 446 / audio 115. panel/audio에는 파티클 시스템이
없다(이름 기준 0개). `uses: history` 125개 전부 셰이더에서
`aurea_history`를 실제로 샘플링한다. **`compute`/`buffers` 선언은
전 카탈로그에서 Newton 1개뿐이다.**

파티클/컴퓨트/상태로 분류한 것은 107개다. 분류 근거는 이름만이
아니라 매니페스트 선언(compute/buffers/uses/패스), 셰이더 증거
(history 샘플링, AUREA_COMPUTE_VALID 게이트, aurea_load_* 읽기, 루프
수), 원본 컨트롤 라벨(emitter/birth/physics/collision 등, 범용 v3
"X / Y" 라벨은 제외)을 인벤토리 JSON에 이펙트별로 기록했다.

| 티어 | 개수 | 판정 |
|---|---:|---|
| compute | 1 | Newton. 매니페스트 compute 4패스(forces/integrate/collide/collide2, workgroup 32, elements 32, stepsPerFrame 4, checkpointInterval 15, resetOnParameterChange=false) + 버퍼 4개(bodies/spin/aux/force, vec4×32). 프래그먼트 32패스는 AUREA_COMPUTE_VALID 게이트 뒤에서 aurea_load_bodies/spin/aux를 읽는다 |
| stateful-analytic | 5 | Particular(5패스/251파라미터), Form(5/228), Tao(2/210), Plexus(2/175), Superluminal Stardust(3/216). 배치 5 상태 시뮬레이션 6개 중 Newton 제외분. 셰이더는 닫힌형(closed-form) 파티클/포인트 평가이고 history는 감쇠된 이전 프레임 블렌드(트레일)뿐이다 |
| particle-system | 26 | BCC Particle Illusion/Emitter 3D/2D Particles/Array 3D/Dissolve, Particle Illusion(Boris/GenArts), CC Particle Systems II/World, Particle Playground, OLM/Atomic Particles, ParticleMetrix, Krokodove/Vonk Particles, Furikake, Splash, Fairy Dust, Vectory, Foam, CC Mr. Mercury, Bubbles×2, Yanobox Nodes, Flux, Element(인스턴싱, 배치 4 경계) |
| physics-geometry | 17 | Shatter×4(AE/Ignite/BCC 3D×2), CC Pixel Polly, Scatterize×2, AE Scatter, CC Ball Action, Soft Body 2, Card Dance, Wave World, CC Hair, CC Glue Gun, Grid Explosion, Dust Transition×2 |
| feedback | 20 | 배치 5 selfOutput 13개(S_Feedback 3종, Trails 3종, Motion Trails, Datamosh 2종, S_PixelMosh, Motion Mosh, CC Time Blend 2종) + Physarum(에이전트 deposit/decay/diffusion) + 해석적 트레일/모시 6개(TrailsDiffuse, Trailz, Zoom/Motion Trails, Datamosh, DissolvePixelMosh) |
| weather | 38 | 비/눈/불/연기/스파크/컨페티/먼지/유체 룩 절차적 파티클. 해석적, 상태 불필요 |

합계 107개, 메타데이터 주입 106개(DustTransition 제외).

### 제약 판정 (AUREA에서 무엇이 막혔나)

- 컴퓨트: Newton의 .comp 셰이더 주석이 제약을 그대로 말한다 —
  루프 금지, 2048 인스트럭션 캡, 그래서 충돌 쌍을 서브스텝마다
  4개 오프셋으로 나눠 4프레임에 걸쳐 전 쌍을 커버하는 우회를 썼다.
  변환기는 AUREA_COMPUTE_VALID=0으로 게이트를 닫고 aurea_load_*를
  0 반환 스텁으로 바꿔, 변환본 Newton은 해석적 근사(스폰 라인 +
  sin 흔들림)로만 동작했다.
- 상태 버퍼: Newton 외에는 선언 자체가 없다. Particular/Form/
  Stardust/Plexus/Tao와 particle-system 26개는 전부 시간의 닫힌형
  함수로 파티클을 평가한다. 정적 파라미터에서는 결정적이고
  스크럽에 강하지만, (a) 이미터가 애니메이션되면 출생 시점
  샘플링이 아니라 현재 값으로 전 파티클을 평가하고, (b) 파티클 간
  충돌/aux 시스템/레이어 이미터의 시간 누적은 근사이며,
  (c) 픽셀마다 파티클 루프를 도는 비용이 크다(아래 렌더 측정).
- 피드백: history 125개 중 자기 출력 누적 13개는 배치 5의 결정적
  재렌더+체크포인트로 이미 풀렸고, 이번 배치는 그 선언을
  simulation 메타데이터로 통일한다. Physarum은 history 선언조차
  없어 에이전트 필드가 해석적 스탠드인이다.
- 베이스(AbsentMotion)에는 이미 결정적 파티클이 있다:
  `shared/cpp/particles.cpp`의 Simulate는 출생 시점 설정을 샘플링해
  닫힌형으로 평가한다(용량 1,500, 레이어 400). 즉 새 호스트의
  방향은 "상태를 무조건 도입"이 아니라, 닫힌형으로 충분한 것은
  그대로 두고 진짜 상태가 필요한 것(Newton, 피드백, 애니메이션
  이미터)에만 상태 버퍼/체크포인트를 여는 것이다.

## 2. 호스트 패치 0007

Apache-2.0 고지 유지, 수정 파일 변경 표시, NOTICE 무수정.

### simulation.h (신설, Skia 무의존)

- 선언: `Decl{tier, kind, deterministic, resim, checkpointInterval,
  stepsPerFrame, resetOnParameterChange, buffers[], passes[]}` +
  `Validate()`(버퍼 ≤8, count 1..256 uniform 배열 캡, 컴퓨트 패스
  ≤16, reads/writes는 선언된 버퍼만).
- 결정적 재시뮬레이션 계약: 프레임 T의 상태는 (선언, 파라미터
  해시, 시드, T)의 순수 함수다. 순차 재생은 한 프레임씩, 스크럽
  점프는 가장 가까운 체크포인트(또는 리셋)에서 재시뮬레이션한다.
  한 요청 상한 900프레임, 초과 시 캡 지점에서 재시작하고
  `Plan::truncated`로 표시한다. 파라미터 편집은 해시를 바꿔
  체크포인트를 무효화하되, `resetOnParameterChange=false`(Newton)는
  순차 재생에서 이전 상태 재사용을 허용하고 스크럽 결정성은 같은
  해시 안에서만 보장한다.
- 체크포인트 저장소: 키 (레이어 id, 이펙트 인덱스, 프레임, 해시),
  상한 256개, 체크포인트 간격 프레임은 마지막까지 남긴다(배치 5와
  같은 규칙). 피드백 핑퐁 슬롯은 프레임 번호의 순수 함수
  (`FeedbackSlot`)라 렌더 순서에 의존하지 않는다.
- CPU 레퍼런스 스텝: Newton 버퍼 레이아웃(bodies pos/vel, spin
  rot/omega/squash/alpha, aux radius/kind/shape/seed, force
  radius/kind/alpha/invMass; 단위 y 0..1, x 0..1.7778)에 대해
  결정적 스폰(시드 해시), 중력, 댐핑, 지면/벽 바운스+마찰+롤링,
  쌍 충돌 임펄스+위치 보정(고정 i<j 순서), 스핀을 수행한다.
  원본 .comp의 자성/조인트/부력까지는 재현하지 않는다(백엔드 잔여).
- 컴퓨트 백엔드 인터페이스: `EffectRuntime::setSimBackend()`로
  등록하면 선언된 컴퓨트 패스를 그 백엔드가 스텝한다(Metal compute가
  의도된 실구현). 미등록 시 CPU 레퍼런스가 돌고, 그것도 없으면
  셰이더가 aurea_sim_valid_f=0 해석적 폴백을 유지한다.

### effects.h/cpp, EffectDefinition.kt

- Kotlin: `x-compat.simulation` 파싱(범위는 simulation.h와 동일하게
  검증) → runtimeXml `<simulation>/<simbuffer>/<simcompute>` 전달.
- C++ load: 선언 파싱+Validate, 실패 시 셰이더 오류로 거부.
- 체인 실행: stateful 선언이면 프레임 계산(loopDuration 랩 포함,
  원본 mod(t, loopT)와 동일), 파라미터 해시(배치 5 TimeParamHash
  재사용), 체크포인트 조회→PlanResim→서브스텝 실행→간격 프레임
  체크포인트 저장. 파라미터는 목표 프레임 값으로 읽는다(리플레이
  중 키프레임 이미터 이동은 근사, 해시 무효화는 유지).
- uniform 바인딩: `aurea_sim_valid_f/_frame/_dt` 스칼라와
  `aurea_sim_<buffer>[count]` float4 배열. 이름으로 채우므로
  파라미터가 아니다. forgetHeld()에서 체크포인트도 비운다.

### 변환기/메타데이터

- `x-compat.simulation`: 티어별 kind(state-buffer / feedback-texture
  / analytic / analytic-emitter / analytic-physics /
  procedural-analytic), deterministic, resim(checkpoint/closed-form),
  버퍼/컴퓨트 패스 선언(compute 티어는 매니페스트 verbatim),
  basis(판정 근거). uses에 "simulation" 추가. ID/파라미터 순서/
  enum/프리셋은 보존(해시 검증).
- Newton 셰이더: `#if AUREA_COMPUTE_VALID` 블록이 런타임
  `if (aurea_sim_valid_f > 0.5)`가 되고, aurea_load_<buffer>()는
  uniform 배열 select 체인(SkSL 상수 인덱스 제한)이 된다.
  valid=0에서는 기존 해석적 폴백이 그대로다.

## 3. 검증 (pass / fail / not-run)

| 항목 | 결과 |
|---|---|
| 전수 인벤토리 | pass. 3,094개 스캔, compute/buffers Newton 1개, 분류 107개, 누락 0 |
| 메타데이터 주입 | pass. 106/107(DustTransition 제외), 보존 해시 일치, Newton 재변환 매니페스트 보존 검증 |
| SkSL 컴파일 | pass. 인벤토리 107개 전수 193/193 패스 (`render/particle-sksl-check.json`). 상태 6개만으로는 49/49 |
| simulation.h 수치 | pass 18/18 (g++ 실제 컴파일·실행, 2026-12-28 재실측). 선언 검증, 플랜, 피드백 슬롯, 체크포인트 해시 규칙, 순차 vs 체크포인트 스크럽 vs 콜드 스크럽 비트 동일, 3초 후 지면 정착(meanY 0.8476/ground 0.88), 유한성/컨테이너, 겹친 몸체 분리 0.0200→0.0499 |
| 오프라인 렌더 대표 9개 | pass. Newton/Tao/BCC Particle Illusion/S_Feedback/Furikake/Splash/Vectory/Physarum/Particle Playground, t=2s, 128×72, 검정+노을. NaN 0 전 장면. 가장자리 알파 최소 1.0(S_Feedback만 0 — 피드백이 가장자리를 비우는 기존 동작). 이미지 직접 확인: Tao 주황 루프, Particle Illusion 화염 덩어리, Physarum 적색 에이전트 필드, Vectory 노을 위 스트릭. Splash는 t=2s에 버스트 종료로 노을만 남고(t=0.5s 평균휘도 0.0032로 입자 확인), Vectory는 검정 장면에서 스폰 소스가 없어 검정이다 |
| Newton sim 바인딩 렌더 | pass. 프레임 60 상태(순차 vs 프레임45 체크포인트 스크럽 상태 최대차 0)를 valid=1로 바인딩하면 폴백과 픽셀 최대차 12/255, 차이 픽셀 4.19%, NaN 0, 가장자리 알파 1.0. 검정 장면에서 몸체는 지면 근처 어둡게 정착해 보인다 |
| 무거운 5개 렌더 | **not-run**. Particular/Form/Stardust/Plexus/CC Particle Systems II는 96×54 CanvasKit CPU 렌더가 각 25초 안에 끝나지 않았다(측정). SkSL 컴파일은 pass. 픽셀당 512루프×유사 패스 3개의 비용이며, GPU 호스트 성능과는 별개로 기록한다 |
| 패치 적용 | pass. 깨끗한 v5.7.1에 0001→0006→0007-particle 적용 성공. 다른 배치의 0007×2/0008과 함께 적용해도 이 패치까지는 적용, 0009에서 충돌(통합 재배정 필요) |
| Kotlin/C++ 호스트 컴파일 | **not-run**. 환경에 Xcode/Android SDK/Skia 헤더/java 없음. simulation.h만 g++로 검증 |
| 디바이스 렌더 | **not-run** |

## 4. 남은 것

1. Metal compute 백엔드 실구현(setSimBackend 등록 지점): Newton
   .comp 4패스의 자성/조인트/부력/컨테이너 모드까지. CPU 레퍼런스는
   코어(중력/바운스/충돌/스핀)만이다.
2. 애니메이션 이미터의 출생 시점 샘플링: particle-system/
   stateful-analytic 31개는 여전히 현재 프레임 파라미터로 전
   파티클을 평가한다. 베이스 particles.cpp의 출생 시점 샘플링
   패턴을 compat 셰이더에 여는 것이 다음 단계다.
3. Physarum 에이전트 필드의 진짜 피드백 텍스처화(현재 해석적),
   피드백 티어의 선언과 배치 5 체크포인트 간격(30) 실측 조정.
4. 무거운 해석적 파티클(Particular/Form/Stardust/Plexus)의 GPU
   성능 실측과, 필요하면 인스턴싱/상태 버퍼 전환. 오프라인 CPU
   렌더 불가와 디바이스 GPU 성능은 구분해서 측정할 것.
5. 패치 번호 충돌 재배정(0007×3)과 0009 통합 순서, Kotlin/C++
   컴파일(CI), iPad 디바이스 렌더.
6. 체크포인트 상한(256)/재시뮬 상한(900프레임)의 iPad 실측 조정,
   긴 스크럽 비용 UI 표시(배치 5 잔여와 공유).
