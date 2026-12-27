# 배치 8: audio 115개 DSP 그래프

작성: 2026-12-27. STATE.md 수정·푸시·설치 없음. AbsentMotion v5.7.1
(Apache-2.0) 베이스 확인 후 구현, 변경 파일마다 고지·변경 표시.

산출물:

- `editor/tools/convert_audio.py` — audio 115개 전수 변환기 + 검증
- `editor/converted-audio/` — 변환본 115개 + `index.json` + `failures.json`
- `editor/tools/audio_dsp.py` — 참조 DSP 코어 + 수치 테스트
  (`editor/render/audio-results.json`)
- `editor/render/audio-graph-results.json` — 115개 기본값/중립 렌더 측정
- `editor/host/patches/0007-audio-dsp.patch` — 호스트 그래프 체인 +
  스펙트럼 공급 (깨끗한 v5.7.1에 0001→0006→0007-audio→0007-catalog→
  0008 순서 적용 검증 완료; 병렬 배치의 0009-color-lut는 이 패치
  없이도 적용 실패 — 별도 리베이스 필요)

## 1. 인벤토리 (전수)

`plugins/` + `claude-src/`(`_excluded*` 제외)에서 kind=audio 115개.
카테고리: Premiere Pro 66 / DaVinci Resolve 30 / AE Native 10 /
CrumplePop 6 / Other AE Plugins 3. 파라미터 총 9,723개(개당 65~107),
프리셋 1,622개(개당 14~16). 파라미터 타입 float 9,264 / bool 414 /
enum 42 / int 3, unit·section 필드는 없음.

`audio` 정의는 이미 노드 그래프다: `{nodes, output}` (+컨볼루션
1개만 `impulses`). 노드 총 4,777개(개당 32~60), 타입은 11종뿐이다:
eq 1,416 / mix 896 / gain 589 / compressor 424 / allpass 341 /
delay 314 / limiter 279 / lowpass 225 / highpass 177 / input 115 /
convolution 1. 바인딩은 `{param}`, `{param,scale}`,
`{param,scale,offset}` 3형태(10,060건). 노드 id 중복·없는 파라미터
참조·없는 입력·없는 output은 0건이었다.

중요한 발견: 그래프는 이름과 무관하게 같은 11종 템플릿으로 짜여
있다. 디노이즈/데믹스/오토튠/백워즈 같은 ML·오프라인 원본도
EQ+컴프+딜레이+올패스 체인일 뿐이라, 변환만으로는 원본 재현이
아니다. 그래서 변환기가 부류와 판정을 `x-audio.status`에 명시한다.

미연결 파라미터 208개(전부 `show*`/`extShow*` 류 UI 토글) — 죽은
컨트롤이 아니라 표시용으로 판정, 그대로 보존했다.

## 2. 변환

`convert_audio.py`가 115개를 에디터 오디오 형식으로 변환한다:
파라미터·프리셋 verbatim 보존, 노드는 `{id,type,inputs[],controls{}}`
로 정규화(컨볼루션 `impulse`는 컨트롤이 아닌 노드 필드로),
`audio.{sampleRate:"host",channels:2,latencyFrames:0,tailMs,
spectrumTap{64밴드}}`와 `x-audio.{source,family,status,note,
nodeTypes,unboundParams}`를 붙인다. tailMs는 기본값 딜레이/피드백
감쇠로 추정(상한 10초, 호스트 FxRack 테일과 동일).

검증(변환기 내장, 실패 0): 플러그인 id, 파라미터 id 순서·타입·
기본값·enum 옵션, 프리셋 id 순서와 `set` 내용, 노드 id/타입 순서,
output, 입력 참조, 바인딩 파라미터 존재.

부류·판정:

| 부류 | 수 | 판정 |
|---|---|---|
| eq-filter | 14 | reference |
| dynamics (컴프/리미터/게이트/레벨러) | 20 | reference |
| delay-reverb | 10 | reference |
| channel (게인/밸런스/스테레오) | 9 | reference |
| restoration (디에서/디허머/클릭) | 9 | approximation |
| modulation (코러스/플랜저/페이저) | 8 | approximation |
| channel-strip | 5 | approximation |
| pitch (시프터/오토튠/디프너) | 4 | approximation |
| distortion | 3 | approximation |
| denoise-ml | 30 | ml-required |
| offline (Backwards, Stretch and Pitch) | 2 | offline-only |
| generator (Tone) | 1 | generator |

합계 reference 53 / approximation 29 / ml-required 30 /
offline-only 2 / generator 1 = 115.

## 3. DSP 코어 (`audio_dsp.py`)

그래프 노드 11종 전부 + 게이트/디에서/리버브(Freeverb 구조
컴브+올패스)/코러스/플랜저/페이저/트레몰로/링모드/디스토션/
스펙트럴 디노이즈/그래뉼러 피치/타임스트레치/백워즈/톤/컨볼루션
(FFT, 자체 생성 감쇠노이즈 IR)/64밴드 스펙트럼을 구현했다.
그래프 실행기 `run_graph`는 바인딩 평가 포함.

수치 검증 (`python3 editor/tools/audio_dsp.py`, 48kHz):

- EQ 피킹 +12dB@1kHz: 중심 12.00dB, 100Hz +0.16dB, 10kHz +0.12dB
- 로우/하이패스 1kHz Q=0.707: 컷오프에서 -3.01dB, 반대쪽 10배
  주파수에서 -42.7dB / -40.0dB
- 중립 항등(최대 오차 0.0): 피킹/로우셸프/하이셸프 0dB, 컴프
  ratio 1, 리미터 천장 아래, 피치 0st, 스트레치 1x
- 컴프레서: -6dBFS 사인, thr -18, ratio 4 → 정상상태 GR -8.43dB
  (이론 -9dB, 엔벨로프 피크 추종 차이)
- 리미터: 입력 +6dBFS, 천장 -1dB → 출력 피크 -1.00dB
- 게이트: -60dB RMS 노이즈, thr -40, range 60 → -120dB RMS
- 딜레이: 임펄스 에코 250.0ms/500.0ms 정확, 진폭 1.0 → 0.46
  (fb 0.5 + 댐핑)
- 리버브: 임펄스 테일 0~100ms -48.6dB RMS, 500~1000ms -66.7dB
- 코러스/플랜저/페이저/트레몰로/링모드: 전부 유한·변화 확인
- 디노이즈(고전 스펙트럴 게이트): 발화형 버스트+노이즈 SNR
  10.8dB → 17.6dB. 정상 톤은 최소통계 노이즈 추정을 무력화하는
  한계 확인(문서화) — ML 디노이저가 정답인 영역
- 피치 +12st: 440Hz → 지배 주파수 908Hz (그래뉼러 근사, 포먼트
  이동 포함). 스트레치 2x: 24,000 → 48,000 프레임 정확
- 디에서: 500Hz 무변화, 8kHz -0.44dB RMS 감소
- 스펙트럼: 1kHz 사인 피크 밴드 36 (974~1,085Hz), -6.6dB

115개 전수 렌더 (`convert_audio.py --check`, 0.25초 440Hz+노이즈):

- 기본값: 115/115 유한, 피크 최대 -1.0dBFS (안전 리미터 동작).
  무음/거의 무음 3개: Premiere Mute(설계상 무음),
  Premiere Stretch and Pitch(기본값 무음 — 소스 그래프 결함),
  Premiere Automatic Click Remover(피크 -45.4dB — 사실상 무음 결함)
- 중립화 프로브(웻 경로 끄고 EQ 평탄·다이내믹스 개방): 최대 오차
  <0.02 항등 85/115, RMS ±0.5dB 이내 114/115. 예외는 Resolve LFE
  Filter(로우패스 설계상 항등 불가, -1.45dB). 나머지는 올패스
  확산·하이패스 위상 등 RMS는 같고 파형만 다른 경우다.
  프로브 과정에서 소스 결함 2종 확인: Resolve 템플릿의
  `*MixAmt`(기본 100)가 딜레이 병렬 믹스라 기본값에서 콤 필터가
  걸리고, `gateFloorGain`(기본 25%) 같은 % 게인이 직렬로 전체를
  감쇠한다. 변환본은 원본 보존이 원칙이라 고치지 않고 기록만 한다.

## 4. 호스트 패치 0007-audio-dsp

베이스에 이미 있는 것: 네이티브 Fx 체인(EQ/필터/리버브/에코/컴프/
게이트/리미터/피치/비브라토/링모드, `audio_dsp.cpp`), FxRack
(라이브·오프라인 공용, 10초 테일), ML 노이즈 제거(RNNoise/
DeepFilterNet/DPDFNet, `ai/NoiseReduction.kt`).

패치 내용 (8파일, +784/-3):

- `audio/GraphFx.kt` (신규): 변환본 JSON 파싱, 레이어
  `<audioEffects><fx type="aurea-graph" p.<paramId>="v"><graph>JSON
  </graph></fx>` 저장(프로젝트 자기완결), 샘플 단위 그래프 실행기
  (노드 상태 유지, 블록당 컨트롤 평가), `SpectrumTap`(마스터 믹스
  4096프레임 Goertzel 64밴드, 4블록마다 네이티브로 push).
  denoise/pitch 노드는 호스트에서 패스스루(클립 단위 ML/네이티브
  피치로 라우팅 예정, 현재 115개 그래프엔 없음), convolution은
  Schroeder 네트워크 근사(mix 존중) — 참조 구현은 FFT 컨볼루션.
- `audio/FxRack.kt`: 그래프 이펙트를 네이티브 체인 뒤 같은 스크래치
  버퍼에서 실행(라이브/오프라인 공용), 그래프 전용 클립 경로와
  테일 처리, `NativeFx.nativeSetSpectrum` 선언.
- `audio/AudioClip.kt`: `graphEffects` 노출.
  `audio/LiveMix.kt`: 마스터 측정 시 스펙트럼 publish.
- `cpp/audio_spectrum.h` (신규): 64밴드 공유 상태(뮤텍스).
  `cpp/audio_fx_jni.cpp`: `nativeSetSpectrum` JNI.
  `cpp/effects.cpp`: `aurea_audio_spectrum` 자식을 투명 blank에서
  64×1 스펙트럼 이미지(RGB=레벨, A=불투명)로 교체. 무음은 0 레벨.
- `GraphFxTest.kt` (신규): 파싱/바인딩 게인/오버라이드/스펙트럼
  피크 밴드 테스트 (CI용; 로컬 Kotlin 툴체인 없음).

검증: 깨끗한 v5.7.1 클론에 0001→0002→0003→0004→0005→0006→
0007-audio→0007-catalog→0008 전부 적용 성공. `audio_spectrum.h`
단독 g++ 컴파일·실행 확인. Kotlin/C++ 전체 컴파일과 디바이스
렌더는 미실행(CI 담당) — 과장하지 않는다.

주의: 업스트림 작업 트리(`~/workspace/absentmotion-editor/upstream`)는
0001~0006이 전부 적용된 상태가 아니었다(스펙트럼 주변 컨텍스트가
구버전). 패치는 패치 스택 기준으로 리베이스해 만들었다.

## 5. 잔여 / 블로커

- ml-required 30개: 그래프는 플레이스홀더다. 디노이즈 계열은 호스트
  ML 노이즈 제거(RNNoise/DeepFilterNet/DPDFNet)로 클립 단위
  라우팅하는 것이 다음 단계. 데믹스/대화분리/스펙트럴 리페어는
  모델·UI 없음 — 배치 2 ML 인터페이스와 연결 필요.
- offline-only 2개(Backwards, Stretch and Pitch)와 generator
  1개(Tone)는 클립 단위 처리/생성 노드가 필요. Stretch and Pitch는
  기본값 무음 결함도 있음(소스 그래프).
- approximation 29개: 호스트에 코러스/플랜저/페이저 노드 타입은
  넣었지만 현재 그래프는 딜레이/올패스 탭 근사 그대로다. 원본
  컨트롤에 맞춰 그래프를 다시 짜는 작업이 남음(파라미터 ID 보존).
- 카탈로그 통합(배치 11): 변환본 115개를 앱 카탈로그에 싣고
  `withGraphEffect`로 레이어에 붙이는 UI, 파라미터 편집 UI 연결
  없음. 사이드체인 입력 없음(그래프 포맷에 자리만 예약 가능).
- 스펙트럼: 마스터 믹스 기준. 레이어별 탭, 오프라인 내보내기 시
  프레임 동기 스펙트럼(결정적 재렌더)은 미구현. 셰이더 쪽
  `aurea_audio_spectrum` 샘플링 규약(64×1, RGB 레벨) 문서화는
  HOST_EXTENSION.md 갱신 시 반영 필요(이번 배치에서 수정 안 함).
- 컨볼루션 IR 파일(`impulse.wav`)이 소스 폴더에 없음 — 자체 생성
  IR로 대체 중. 실제 IR 동봉 시 교체.
- Kotlin/C++ 컴파일·실기기 오디오 렌더 미검증(CI/디바이스 필요).
