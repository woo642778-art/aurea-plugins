# 네이티브(C++) 인터프리터 이식 — hostemu/native

Python 인터프리터(`../x86_min.py`, `../pe_runtime.py`, `../pf_abi.py`,
`../native_host.py`)의 C++ 이식. Python 원본은 수정하지 않았다.
**matchName 카탈로그 대체는 없다** — 게스트 바이너리 자체가 실행된다.

## 파일

- `x86_64.h/.cpp` (2,797줄) — x86-64 인터프리터 코어. 희소 페이지
  메모리(권한 검사), ModRM/SIB 전 형태, 정수 코어 전체, SSE~SSE4.1,
  AVX VEX 128/256(3-operand, broadcast, perm2f128, maskmov 등),
  x87 최소+, 문자열 명령, 호스트 트램펄린(Win64 arg/set_return).
  레거시 SSE 상단 절반 보존, movd/movq(0F 7E/D6) 등 Python 의미론을
  그대로 따랐다(골든 대조 기준).
- `pe_pf.h/.cpp` (1,557줄) — PE32+ 로더(섹션 매핑, DIR64/HIGHLOW
  재배치, 임포트/지연 임포트 IAT 트램펄린, TLS 콜백, 보안 쿠키,
  DllMain), 게스트 힙, Win64 `call_guest` 중첩 호출, WinAPI/CRT 스텁
  (malloc/memcpy/문자열/printf 포맷/수학/qsort·bsearch 콜백/
  setjmp·longjmp/힙·가상메모리/동기화/TLS/인터록/파일·레지스트리
  실패값), PF ABI 오프셋(`pf_abi.py`와 동일), PF_Cmd 수명주기 +
  inter/utils/SPBasicSuite + Handle/Iterate/World/PixelData/ANSI
  suite 서빙. 모르는 임포트/suite는 `missing_imports`/
  `missing_suites`에 기록한다 — 지어내지 않는다.
- `ae_hostemu_jni.cpp` + `AeNativePlugin.kt` — 호스트 연결부.
  `probe(bytes)`(로드→ABOUT→GLOBAL_SETUP→PARAMS_SETUP JSON 리포트),
  `render(bytes,w,h,pixels,paramValues)`. 패치 0036이 이 파일들과
  코어를 `shared/cpp/ae_hostemu/` + 별도 `libaehostemu.so`
  (예외/RTTI 켬 — amengine은 `-fno-exceptions`라 분리)로 넣고,
  Importer에 MZ(PE) 분기를 추가한다(`aeNativeRunner` 콜백).
- `hostemu_cli.cpp` — 골든/벤치 드라이버 (`case`, `pe` 모드).
- `golden_test.py` — Python 대조 골든 테스트 + PE 종단/성능 비교.
- `CMakeLists.txt` — 로컬 빌드용 (호스트 빌드는 패치 0036의
  `shared/cpp/CMakeLists.txt` aehostemu 타깃).

## 검증 (2026-12-28 실측, 로컬 g++ 13.3 -O2)

- 골든: 어셈블리 케이스 88종(정수/메모리/문자열/SSE/SSSE3/SSE4.1/
  AVX256/x87/트랩)을 Python `X86Min`과 C++ 양쪽에서 실행해
  레지스터·플래그·ymm·x87 스택·메모리 덤프가 비트 단위 일치.
  (CPUID/XGETBV는 제외 — C++ 스텁은 구현된 부분집합만 광고하고
  Python 스텁과 의도적으로 다르다. 게스트에 없는 기능을 광고하지
  않는 쪽이 안전하다.)
- PE 종단: `build_sample_pe.py`의 실제 PE32+ sample.aex를
  DllMain→ABOUT→GLOBAL_SETUP→PARAMS_SETUP(파라미터 4개, 팝업
  names 포함)→SEQUENCE_SETUP→FRAME_SETUP→RENDER→FRAME_SETDOWN
  구동, 픽셀 체크섬이 Python `NativeAEHost`와 일치, 재배치 로드
  베이스(0x7FF600000000)에서도 동작, 임포트
  malloc/free/memcpy/snprintf 실호출, missing 0.
- 성능 128×128 float 렌더 (Gain2+Invert, 544,541 명령 — 양쪽
  명령 수 동일): **C++ 0.023초 (약 23.7M 명령/초) vs Python
  3.36초 (약 162k 명령/초), 약 146배.** 1080p 환산 시 C++ 약
  2.9초/프레임 수준(명령 수 비례 추정, 실측 아님).
- 패치 0036: 깨끗한 AbsentMotion v5.7.1에 0001~0038 순서 적용
  40/40 `git apply --check` 통과(로컬 아카이브 트리). JNI 브리지는
  스텁 jni.h로 로컬 컴파일·심볼 확인.

## iOS W^X / JIT

순수 인터프리터다. 게스트 바이트는 일반 힙 페이지에서 데이터로만
읽고, 실행 가능 페이지로 복사하거나 W+X로 만들지 않으며, JIT 코드
생성이 없다. 따라서 iOS W^X와 기술적으로 충돌하지 않고 JIT
entitlement가 필요 없다(Unicorn류 JIT 번역과 다른 점). 남는 것은
"외부 코드 실행"에 대한 스토어 심사 정책 리스크로, 기술적 우회
대상이 아니다.

## 잔여 / not-run

- Python 쪽이 동시 작업으로 확장한 EVEX/AVX-512, FMA, BMI1/2,
  AES-NI/SHA, PCLMUL은 C++에 아직 없다(미지원 명령은
  `UnsupportedOpcode`로 보고). CPUID도 그만큼만 광고한다.
- 실제 서드파티 .aex 커버리지 미측정(자체 샘플만). SEH/C++ 예외
  언와인딩 미구현(Python과 동일).
- Kotlin 컴파일·JUnit, Android/iOS 빌드, 디바이스 실행 not-run.
  iOS는 aehostemu 정적 링크/cinterop 연결이 추가로 필요하다
  (패치 0036은 Android CMake + Kotlin 진입점까지).
- Importer MZ 분기는 probe 리포트까지다. 씬 이펙트로의 상시
  연결(파라미터 UI, 프레임 렌더 파이프라인)은 잔여.
