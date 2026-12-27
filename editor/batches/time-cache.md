# 배치 5: 시간 방향 캐시 인터페이스 (결정적 frame(-1) · 피드백 체크포인트)

작성: 2026-12-27. 범위: `next-batches.md` 5장 중 캐시/선언 인터페이스
선행 고정. 설치·푸시·Drive 동기화는 하지 않았다. STATE.md는 수정하지
않았다(통합 담당 갱신).

검증 한계(먼저 명시): Kotlin/C++ 컴파일은 이 환경에서 불가하다
(Xcode/Android SDK/Skia 헤더 없음). 호스트 패치는 업스트림 v5.7.1
클론에 0001→0002→0003 순서로 `git apply --check`+적용까지만
검증했고, 디바이스 렌더는 미실행이다. 오프라인 검증은 CanvasKit
(실제 Skia SkSL)로 캐시 의미론을 모델링한 것이며 C++ 호스트 코드
경로 자체의 검증이 아니다.

## 1. 변환기: `x-compat.timeAccess` 선언

`tools/convert.py: time_access()`가 history 사용 이펙트에만 선언을
붙인다. 파라미터 ID/순서/enum/프리셋은 건드리지 않는다.

```json
{"input": [-1, 1], "confidence": "declared", "basis": "..."}
{"selfOutput": [-1], "confidence": "declared", "basis": "..."}
{"input": [-1], "confidence": "conservative", "basis": "..."}
{"input": [-1], "confidence": "conservative", "stateful": true, "basis": "..."}
```

- 오프셋은 현재 프레임 기준 프레임 단위, 0(현재 입력)은 항상
  가능하므로 목록에 넣지 않는다. `input`은 그 프레임의 이펙트 입력
  (체인 앞부분 출력), `selfOutput`은 그 프레임의 자기 출력이다.
- 판정은 이펙트 ID 기준 명시 표다. 근거는 원본 동작 + 매니페스트
  파라미터 증거(Prev*/accumulation/feedback* 컨트롤, Temporal*
  양, 프레임 수 기본값)이며 각 선언에 `basis`로 남겼다.
- 셰이더는 여전히 `aurea_history` 자식 하나만 샘플링한다. 호스트는
  그 자식에 selfOutput[-1] > input[-1] > 첫 input 오프셋 순으로
  바인딩하고, 나머지 선언 오프셋은 결정적으로 캐시 워밍만 한다
  (가용성 확보). +1/-2 등을 실제로 샘플링하는 다중 자식
  (`aurea_history_next` 등) 셰이더 재배선은 이 배치 범위 밖 잔여다.

### 선언 분포 (history 125개, converted/ 주입 완료)

| 선언 | 개수 | 부류 |
|---|---:|---|
| input [-1, +1] declared | 54 | 리타이밍/보간/디인터레이스 16, 시간 디노이즈/디플리커/복원 27, Temporal* 안정화 6, 모션 블러/디블러 5 |
| selfOutput [-1] declared | 13 | S_Feedback 3종, S_Trails, BCC Trails/Basic, Motion Trails, Datamosh 2종, S_PixelMosh, Motion Mosh, CC Time Blend/FX |
| input 범위 declared | 19 | 시간 변위(-30..-1 등 파라미터 기본값 기반), Wide Time [-3,+3], Timefield 4D [-24,+24], Looper [-48,-1], Neat [-2,+2], Denoiser [-3,+3], Posterize/Freeze/Jitter/Random Edits, Motion Extractor, Channel Time Shift, Echo(Ignite), Slitscan(상한 30 가정, basis에 명시) |
| input [-1] declared | 4 | Echo(AE), Time Difference, S_MotionDetect, S_LensFlareAutoTrack |
| input [-1] conservative | 29 | 아래 목록 |
| input [-1] conservative + stateful | 6 | Particular, Form, Tao, Plexus, Superluminal Stardust, Newton (배치 6 상태 버퍼 소관) |

합계 125, declared 90 / conservative 35.

보수적 목록(29): BCC Beauty Studio, S_Beauty, S_FilmBurn,
S_VHSDamage, CRT Emulator, Dojo Glitch, Glitchify, Fantazm,
FredPelle VHScam, VHScam, Timecode(Ignite), Comic Vision,
MAD PAINTER, Pixel Galactic, Bad TV, Data Glitch, TVPixel,
Video Gogh, RE:Flexor, Block Swap, Curve Tracer, Twitch,
ColorX, ContrastUp, FacePro, ScaleUp, StyleX, Oscilloscope,
Vectory. 전부 input [-1]만 선언했다. 글리치/CRT/VHS 계열은
피드백일 가능성이 있으나 파라미터 증거가 약해 자기 출력으로
단정하지 않았다.

converted/ 반영 방식: 전수 재변환은 하지 않았다(다른 배치의
변환기 변경과 겹침). history 125개 파일에 `timeAccess` 키만
주입했고, 변환기가 같은 값을 생성함을 대표 5개 재변환으로
확인했다. 다음 전수 재변환 때 그대로 유지된다.

## 2. 호스트 패치 0003-deterministic-history

`host/patches/0003-deterministic-history.patch` (6파일, +289/-16).
Apache-2.0 고지·변경 표시 유지, NOTICE 무수정.

- Kotlin `EffectDefinition`: `x-compat.timeAccess` 파싱
  (`timeInput`/`timeSelf`, 0 제거, ±240 클램프), runtimeXml 속성
  `timeInput="-1,1"` / `timeSelf="-1"` 전달. 선언이 있으면
  `usesHistory`도 켜진다.
- C++ `Definition`: `timeInput`/`timeSelf` 벡터, load에서 파싱.
  선언 없는 구 변환본은 기존 기본값 input [-1]로 동작한다.
- 캐시 키: (레이어 id, 이펙트 인덱스, 프레임, 파라미터 해시,
  종류). 종류 0=그 프레임의 입력, 1=그 프레임의 자기 출력.
  파라미터 해시는 체인 앞부분(해당 이펙트 포함)의 id/숨김/
  프로퍼티 값(그 프레임 로컬 시간 평가)/텍스트 선택 + 레이어
  구간 + 렌더 영역 해시다. 사용자 편집은 해시가 바뀌어 미스,
  키프레임 애니메이션은 같은 프레임 재계산 시 동일 해시라
  체크포인트 검증에 쓸 수 있다. 소스 미디어 정체성은 해시에
  없다(프로젝트 변경은 forgetHeld가 비움).
- 결정적 재렌더: 미스 시 `sourceAt` 콜백(레이어 본체만, 이펙트
  없이 과거 시간으로 그리는 페인트 콜백; styles.cpp가
  DrawContent 재진입 + 본체 전용 가드로 구현)으로 draw()를
  재진입한다. 그림은 버리고 캐시 항목이 결과다.
  - input 종류: 체인 앞부분만 렌더한다(stop 모드 0: 입력 저장
    후 중단). 재귀 없이 1회 렌더로 채워진다.
  - selfOutput 종류: 가장 가까운 유효 항목(해시 재검증 통과)
    다음 프레임부터 순차 렌더한다(stop 모드 1). 체크포인트
    (프레임 % 30 == 0) 항목은 축출에서 마지막까지 남는다.
    한 요청의 재렌더 구간 상한 900프레임; 초과 시 그 지점에서
    피드백이 재시작되는 근사다(아래 잔여).
  - 순차 재생/내보내기는 직전 프레임 항목 히트라 재렌더가 없다.
  - 첫 프레임(프레임 0의 -1, 레이어 시작 이전)은 현재 입력으로
    바인딩한다(기존 의미론 유지, 결정적).
  - +1은 레이어 끝 프레임으로 클램프한다.
  - 나머지 선언 오프셋은 가까운 순 최대 8개까지 캐시 워밍한다.
- 축출: 항목 1,024개 상한, 비체크포인트부터 오래된 순.
  메모리 예산은 iPad 실측 전이라 항목 수 기준 임시값이다.
- 비디오/미디어 레이어: 과거 미디어 프레임을 이 콜백이 아직
  공급하지 못한다(Trails 과거 프레임 plan은 네이티브
  echo/feedback용으로만 등록됨). sourceAt이 비어 결정적 재렌더를
  하지 않고 기존 순차 held 입력으로 폴백한다. 즉 비디오 레이어
  스크럽 결정성은 아직 없다.
- 그 외 근사: 재렌더 시 below/over는 현재 프레임 것이라
  backdrop/lift 경로가 근사이고, 반복(copies) 레이어는 단일
  복사, projected 레이어는 평면 본체로 그린다. pieces/lift 등
  chain을 거치지 않는 draw 경로는 캐시를 채우지 못해 폴백한다.
- 덤으로 발견·수정: 0001이 `staged()` 정의에 externals 인자를
  추가하면서 헤더 선언을 바꾸지 않아 컴파일이 깨지는 상태였다.
  0003에서 선언을 맞췄다.

적용 검증: 깨끗한 v5.7.1 클론(sparse, shared만)에
0001→0002→0003 순서 `git apply --check` + 적용 성공.
0004~0006(다른 배치)이 같은 파일(effects.cpp/h,
EffectDefinition.kt)을 건드리므로 통합 시 전체 순서 적용
확인이 필요하다.

## 3. 오프라인 검증 (`tools/time_cache_check.mjs`)

대표 5개(Echo input[-1], S_Trails selfOutput[-1], Twixtor
input[-1,+1], DE:Noise input[-1,+1], S_Feedback selfOutput[-1])를
합성 이동 장면(160×90, 30fps, 프레임 함수로 결정적, 프레임별
그레인 포함)에서 프레임 37 기준으로 비교했다. 수치 원본
`render/time-cache-results.json`, 이미지 `render/time-cache/*.png`
(순차/스크럽/체크포인트/legacy 각 5장, 직접 확인함: S_Feedback
순차본에 누적 고스트가 보이고 legacy본에는 없다).

| 이펙트 | 종류 | 순차 렌더 | 스크럽 렌더 | 스크럽 diff (mean/max) | 체크포인트 점프 렌더 | 체크포인트 diff | legacy 스크럽 diff (mean/max, 다른 픽셀) |
|---|---|---:|---:|---|---:|---|---|
| Echo | input | 38 | 1 | 0 / 0 | 1 | 0 / 0 | 0.0132 / 0.451, 36.9% |
| S_Trails | self | 38 | 38 | 0 / 0 | 7 | 0 / 0 | 0.0092 / 0.153, 92.7% |
| Twixtor | input | 38 | 1 | 0 / 0 | 1 | 0 / 0 | 0.0160 / 0.424, 37.4% |
| DE:Noise | input | 38 | 1 | 0 / 0 | 1 | 0 / 0 | 0.0084 / 0.145, 48.8% |
| S_Feedback | self | 38 | 38 | 0 / 0 | 7 | 0 / 0 | 0.0332 / 0.580, 92.0% |

- 순차 vs 스크럽(빈 캐시 점프) vs 체크포인트(프레임 30 항목에서
  재개) 전부 픽셀 완전 일치(5/5, diff 0). 컴파일 오류 0.
- 음성 대조(legacy: 히스토리=현재 입력)는 전 이펙트에서 크게
  달라, 검사가 의미론 차이를 실제로 잡음을 확인했다.
- 비용 구조도 의도대로다: input 종류 스크럽은 재렌더 1회,
  self 종류는 시작부터 38회, 체크포인트가 있으면 7회.

이 검증은 캐시 의미론 모델 + SkSL 실행 검증이다. C++ 패치의
실제 동작, 파라미터 해시 무효화, 비디오 레이어, 디바이스 성능은
검증되지 않았다.

## 4. 남은 것

1. Kotlin/C++ 컴파일 + iPad 디바이스 렌더 (CI/실기기). 특히
   draw() 재진입의 thread_local 상태(tZoom 등 Keep 가드),
   record() 좌표 공간, pieces/lift 경로 폴백 확인.
2. 비디오 레이어 과거 프레임 공급: compat history 이펙트도
   Trails plan에 등록해 sourceAt이 과거 미디어 프레임을 받게
   하기. 없으면 비디오 스크럽 결정성은 계속 폴백이다.
3. 다중 자식 셰이더 재배선: +1/-2 등 선언 오프셋을 실제로
   샘플링하게 하기(리타이밍 양방향 플로우, 디노이즈 양방향
   평균 등). 현재는 캐시 워밍까지만이다.
4. 체크포인트 간격(30)·항목 상한(1,024)·재렌더 상한(900)의
   iPad 실측 조정, 긴 피드백 스크럽 비용 UI 표시.
5. 보수적 35개(상태 시뮬레이션 6개 제외 29개)의 시간 패턴
   개별 판정. 상태 6개는 배치 6 상태 버퍼로.
6. 난수 시드의 프레임 파생 점검(next-batches 5.2-7): time 기반
   난수를 쓰는 history 이펙트는 스크럽 경로와 무관하게 같은
   프레임에서 같은 시드인지 확인 필요.
7. 0004~0006과의 통합 적용 순서 검증.
