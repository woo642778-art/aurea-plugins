# 네이티브(C++) 인터프리터 이식 — hostemu/native

Python 인터프리터(`../x86_min.py`, `../pe_runtime.py`, `../pf_abi.py`,
`../native_host.py`)의 C++ 이식.
**matchName 카탈로그 대체는 없다** — 게스트 바이너리 자체가 실행된다.

## 파일

- `x86_64.h/.cpp` (242 + 6,946줄) — x86-64 인터프리터 코어. 희소
  페이지 메모리(권한 검사), ModRM/SIB 전 형태, 정수 코어 전체,
  SSE~SSE4.1, AVX VEX 128/256, x87 최소+, 문자열 명령, 호스트
  트램펄린(Win64 arg/set_return). 여기에 Python에만 있던 명령군을
  전부 이식했다(2026-12-28 슬라이스 C):
  - FMA(VEX+EVEX 132/213/231, packed+scalar, 단일 반올림 —
    `std::fma/fmaf` + NaN/inf/정확한 0의 부호는 Python `_fma_lane`
    규칙 명시), BMI1/BMI2/ADX, AES-NI/VAES(128/256/512),
    PCLMULQDQ/VPCLMULQDQ, SHA-NI, AVX2 gather(VSIB), F16C.
  - EVEX/AVX-512F/BW/DQ/VL 주요 부분집합: zmm0–31, k0–7
    (merging/zeroing 마스킹), embedded broadcast, embedded
    rounding RN만(directed는 `UnsupportedOpcode`), disp8 스케일
    표, gather/scatter(마스킹, fault suppression), compress/expand
    (b/w/d/q + ps/pd, 레지스터/메모리), 포화 pmov down-convert,
    vpermt2/vpermi2/vpermb/vpternlog 등. zmm/ymm 동기화는 Python
    모델 그대로다(레거시/VEX는 zmm 256–511비트를 보존,
    vzeroupper/all은 Python처럼 상위 비트를 지운다).
  - AVX-512VBMI/VBMI2(vpmultishiftqb, vpshufbitqmb, vpopcntb/w,
    vpshld/vpshrd imm+variable), VNNI+VNNI-INT8 dot product
    (EVEX+VEX, 포화 변형), BF16(vdpbf16ps — 정확한 정수 연산으로
    단일 반올림, vcvtneps2bf16, vcvtne2ps2bf16; EVEX+VEX), IFMA
    vpmadd52l/huq, CD vpconflictd/q.
  - GFNI 3종(gf2p8mulb/gf2p8affineqb/gf2p8affineinvqb:
    레거시 SSE+VEX 128/256+EVEX 128/256/512, 바이트 writemask,
    affine qword broadcast)과 AVX512-FP16(EVEX.U) 전체 부분집합을
    Python과 동일 의미로 이식했다(2026-12-29 작업 B): packed/
    scalar 산술·sqrt·min/max, FMA 132/213/231+addsub, cmp→k,
    comish/ucomish, movsh/movw, ph↔psx/pd·int↔ph(16/32/64,
    signed/unsigned, trunc)·sh↔ss/sd/si/usi 변환,
    rcp/rsqrt(하드웨어 근사가 아닌 정확 반올림 — Python 정책),
    getexp/scalef/rndscale/fpclass, 그리고 Python+C++ 양쪽에
    신규 추가한 complex FMA(vfmaddcph/vfcmaddcph/vfmulcph/
    vfcmulcph+scalar csh, 32비트 쌍 마스킹/broadcast, dest가
    src 레지스터와 겹치면 #UD 대신 unsupported 보고),
    vgetmantph/sh(구간·sign control), vreduceph/sh(imm8 directed
    rounding 포함). half 연산은 정수 정확 연산(단일 반올림,
    subnormal 포함)이라 호스트 long double 폭과 무관하다.
    directed embedded rounding({rd-sae} 등)은 양쪽 다
    `UnsupportedOpcode`로 남겼다.
  - CPUID/XGETBV는 Python 스텁과 동일하게 광고한다(구현된 기능
    기준: leaf1 PCLMUL/FMA/AES/F16C 등, leaf7 BMI/AVX512F·DQ·BW·VL/
    ADX/SHA/VAES/VPCLMULQDQ, xgetbv=0xE7).
  - NaN canonicalize: 산술 NaN은 Python-on-x86 음의 indefinite
    QNaN, sqrt/rsqrt/rcp/FMA/scalef/getexp/getmant는 양의
    `float("nan")`으로 고정해 ARM64(iOS) FPU의 NaN 부호/페이로드
    차이와 무관하게 비트가 일치한다.
- `pe_pf.h/.cpp` — PE32+ 로더(섹션 매핑, DIR64/HIGHLOW 재배치,
  임포트/지연 임포트 IAT 트램펄린, TLS 콜백, 보안 쿠키, DllMain),
  게스트 힙, Win64 `call_guest` 중첩 호출, WinAPI/CRT 스텁,
  PF ABI 오프셋(`pf_abi.py`와 동일), PF_Cmd 수명주기 +
  inter/utils/SPBasicSuite + Handle/ParamUtils/Iterate/World/
  PixelData/ANSI/AEGP Memory/AEGP Utility suite 서빙, TLS
  템플릿 셋업(인덱스 할당+템플릿 복사+`_tls_index` 셀), SmartFX
  32bpc/8bpc 렌더, GPU 계약(Python `gpu_fallback_report()`와
  동일: 기본값은 CPU 폴백 — 셀렉터 31/32/33을 보내지 않고
  `send()`가 거부, what_gpu=NONE, GPU Device Suite 미서빙+기록.
  opt-in `gpu_framework="OPENCL"`이면 에뮬레이션 OpenCL 디바이스
  (`../gpu_device.py` 이식, 실제 GPU 아님)를 제안해 커널 등록
  인터셉트+서브셋 실행, GPU suite 서빙, SMART_RENDER_GPU
  라우팅까지 수행; CUDA/Metal/DirectX 제안은 거부). 모르는
  임포트/suite는 `missing_imports`/
  `missing_suites`에 기록한다 — 지어내지 않는다.
  SEH/C++ 예외 언와인딩(`../seh.py` 이식, 2026-12-29): .pdata
  RUNTIME_FUNCTION/.xdata UNWIND_INFO 파싱(언와인드 코드·체인·
  핸들러), RtlVirtualUnwind 등가 1프레임 언와인드, 2단계 디스패치
  (탐색: 언어 핸들러 호출, 언와인드: EXCEPTION_UNWINDING으로
  finally/로컬 언와인드 후 핸들러 재개), 호스트
  `__C_specific_handler`(스코프 테이블)·`__CxxFrameHandler3`
  (FuncInfo·ThrowInfo/CatchableType 매칭·베이스 조정·catch 슬롯
  복사·소멸자 funclet)·`__CxxFrameHandler4`(FuncInfo4 압축 형식·
  분리 코드·/EHa catch(...)), vectored exception/continue
  핸들러, unhandled-exception 필터, RaiseException/
  _CxxThrowException(재던지기 포함), RtlCaptureContext/
  RtlLookupFunctionEntry/RtlVirtualUnwind/RtlUnwind(Ex) 스텁.
  `call_guest`가 Trap/GuestMemoryError를 게스트 예외로 변환해
  세그먼트 단위로 디스패치한다(Python과 동일 구조). 한계도
  Python과 동일하게 기록: collided-unwind는 continue-search로
  처리, 가드 페이지/스택 오버플로 복구·BBT 플래그 해석 없음.
- `ae_hostemu_jni.cpp` + `AeNativePlugin.kt` — 호스트 연결부.
  `probe(bytes)`(로드→ABOUT→GLOBAL_SETUP→PARAMS_SETUP JSON 리포트),
  `render(bytes,w,h,pixels,paramValues)`. 패치 0036이 코어를
  `shared/cpp/ae_hostemu/` + 별도 `libaehostemu.so`(예외/RTTI 켬 —
  amengine은 `-fno-exceptions`라 분리)로 넣고 Importer에 MZ(PE)
  분기를 추가한다. 패치 0042가 iOS AmEngine 프레임워크에
  `ae_hostemu/{x86_64,pe_pf}.cpp` + `ae_hostemu_jni.cpp`를
  소스별 `-fexceptions;-frtti`로 컴파일해 넣고
  `ios/native/exports.txt`에 `_Java_app_absentmotion_aecompat_*`를
  추가한다(iOS 정적 링크). 0036 내장 `x86_64.cpp/.h` 사본은
  슬라이스 C에서 새 인터프리터로 교체했다.
- `hostemu_cli.cpp` — 골든/벤치 드라이버 (`case`, `pe`, `call`,
  `image` 모드; 뒤 둘은 SEH 골든용).
  프로토콜에 `ZMM`/`K` 입력과 JSON `zmm`(32개)/`k`(8개) 출력 포함.
- `golden_test.py` — Python 대조 골든 테스트 + PE 종단/성능 비교.
- `CMakeLists.txt` — 로컬 빌드 + 단독 iOS 정적 라이브러리 준비
  (`-DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_ARCHITECTURES=arm64`,
  `libaehostemu.a`, 예외/RTTI·hidden visibility·PIC). 호스트
  빌드는 패치 0036/0042의 타깃을 쓴다.

## 검증 (2026-12-28~29 실측, 로컬 g++ 13.3 -O2)

- 골든: 어셈블리 케이스 **251종**(정수/메모리/문자열/SSE~SSE4.1/
  AVX256/x87/FMA/BMI/AES/PCLMUL/SHA/VEX gather/k-op/EVEX 전 영역/
  scatter/compress·expand/VBMI·VBMI2/VNNI·VNNI-INT8/BF16/IFMA/
  vpconflict/포화 pmov/embedded rounding RN·directed unsupported/
  EVEX directed embedded rounding unsupported/RIP-relative+immediate
  전 형태/pblendvb·blendvps·pd/cpuid·xgetbv/vzeroupper·all의
  zmm/트랩 + 2026-12-29 GFNI 4종·FP16 26종: packed/scalar 산술·
  특수값(SNaN/QNaN/inf/±0/subnormal)·FMA·변환 전 계열·마스킹/
  broadcast/disp8/RN-SAE·complex·getmant·reduce·directed
  unsupported)을
  Python `X86Min`과 C++ 양쪽에서 실행해 레지스터·rip·플래그·
  ymm·zmm·k·x87 스택·메모리 덤프·에러 클래스가 비트 단위 일치.
  TestGolden 251케이스 통과(22.8초), 실패 0.
- FP16/GFNI 랜덤 검증(2026-12-29): 독립 정확 참조(순서표 탐색
  반올림+Fraction) 대조 4,000 lane 집합(arith/div/FMA 3형/
  sqrt/rcp/complex 4형/getmant imm 8종/reduce imm 10종) 실패 0.
  Python 대 C++ 랜덤 zmm 상태 비교 600회 실행(packed mix/
  complex·getmant·reduce/변환/GFNI 각 150회, 명령당 32 lane)
  비트 일치, 실패 0. getmant/reduce imm 의미는 호스트 네이티브
  vgetmantps/vreduceps 실행으로 교차 확인(구간·sign control·
  inf→+0·RD 정확 0의 -0 부호). 호스트 CPU에 AVX512-FP16이 없어
  FP16 명령 자체의 네이티브 실행 대조는 not-run.
- SEH/C++ 예외 (2026-12-29): 예외 샘플 PE(exception_plugin.c/.cpp,
  .pdata 54엔트리)를 익스포트 16회 호출(__try/__except/__finally·
  0나눗셈 트랩·C++ throw/catch·베이스 조정·재던지기·CRT 스타트업·
  TLS)해 결과·미처리 코드(0xE0000003)·dispatch 로그 8건이 Python과
  일치. 합성 이미지 10케이스(FuncInfo4 typed/EHa/EHs 거부, 액세스
  위반 읽기/쓰기 필터, vectored 순서·continue·제거, unhandled
  필터, RtlLookup/Capture/
  VirtualUnwind/UnwindEx 셀 값)도 결과·스크래치 셀·로그 일치.
  골든 전체 4테스트 통과(251케이스+PE+SEH 2종, 2026-12-29 재실행).
- PE 종단: `build_sample_pe.py`의 실제 PE32+ sample.aex를
  DllMain→ABOUT→GLOBAL_SETUP→PARAMS_SETUP(파라미터 4개)→
  SEQUENCE_SETUP→FRAME_SETUP→RENDER→FRAME_SETDOWN 구동, 픽셀
  체크섬이 Python `NativeAEHost`와 일치, missing 0.
- 성능 128×128 float 렌더 (Gain2+Invert, 544,541 명령 — 양쪽
  명령 수 동일): **C++ 0.0246초 (22.1M 명령/초) vs Python
  3.57초 (152k 명령/초), 약 145배.** 1080p 환산 시 C++ 약
  3.1초/프레임 수준(명령 수 비례 추정, 실측 아님).
- 패치: 0036(`x86_64.cpp/.h` 내장 사본 교체)+0042+0043(재생성)
  시리즈를 빈 트리에 적용하면 네이티브 소스 4파일과 바이트 단위
  동일함을 확인 (2026-12-29). 이후 GFNI/FP16 이식분은 0036
  내장 `x86_64.cpp`(6,946줄)/`x86_64.h`(242줄) 사본을 다시
  교체했고, 추출본이 소스와 동일하며 해당 섹션 단독
  `git apply`가 적용됨을 확인했다. 후속 패치 중
  `ae_hostemu/x86_64.*`를 수정하는 패치는 없다(0042는 CMake
  참조만).
- 로컬 CMake 빌드: `libaehostemu.a`(795KB) + `hostemu_cli` 생성
  확인. ARM64/iOS 크로스 컴파일은 이 머신에 iOS SDK/libc++가
  없어 not-run(소스에 인라인 asm·x86 인트린식 없음,
  `__uint128_t`/`__builtin_*`만 사용 — clang arm64 지원 범위).

## Python과의 의도적 divergence / Python 테이블 quirk

- SEH continue-execution 대상 프레임이 다른 call_guest 레벨에
  속하면 Python은 결과 튜플을 raise해 TypeError가 되지만, C++는
  `ContinueExecutionSignal`로 소유 레벨까지 전달해 재개한다.

비트 일치는 Python 참조 구현 기준이며, 아래는 그 기준을 따른
결과다(아키텍처와 다를 수 있음):

- `vcvtps2ph` 오버플로: C++는 inf로 포화, Python
  `struct.pack('<e')`는 `OverflowError`. 골든에 오버플로 케이스
  없음.
- vrsqrt14/vrcp14: Python은 0F map 0x52/0x53에만 구현(실제
  인코딩 0F38 4C/4E는 양쪽 다 unsupported).
- vpblendmb/mw(0F38 66): Python 레인 크기가 W 기준 32/64
  (실제 8/16) — C++도 동일하게 미러링.
- vcvtph2ps disp8 스케일: Python 표 순서상 width/8(아키텍처는
  width/16) — 골든 케이스로 고정.
- scatter 중복 주소: 레인 순서로 써서 마지막 레인이 이김
  (하드웨어 순서는 미정의).

## iOS W^X / JIT

순수 인터프리터다. 게스트 바이트는 일반 힙 페이지에서 데이터로만
읽고, 실행 가능 페이지로 복사하거나 W+X로 만들지 않으며, JIT 코드
생성이 없다. 따라서 iOS W^X와 기술적으로 충돌하지 않고 JIT
entitlement가 필요 없다(Unicorn류 JIT 번역과 다른 점). 남는 것은
"외부 코드 실행"에 대한 스토어 심사 정책 리스크로, 기술적 우회
대상이 아니다.

## 실제 Flinch .aex 실측 (2026-12-29)

MIT Flinch v0.4.0 실제 바이너리(실측용, 저장소 미포함)를 C++로
구동: 로드→ABOUT→GLOBAL_SETUP(flags2=0xa001408)→PARAMS_SETUP
76개→SEQUENCE_SETUP→SMART_RENDER. 64×64 체커+그라디언트 입력
기준 Python 호스트와 대조:

- 기본값: 항등(maxdiff 0), 렌더 76,031 명령, C++ 0.0031초 vs
  Python 0.34초. 출력 비트 동일.
- 전체 연산자(Blur/Color/Light/Scale/Slide/Time 켜기, t=30):
  maxdiff 0.79854917526245117, mean 0.31789096557463381,
  렌더 3,591,423 명령(양쪽 동일), C++ 0.155초 vs Python
  22.0초. 출력 16,384 float 전부 비트 동일.
- 8bpc 전체 연산자: 변경 바이트 12,259/16,384, 렌더
  3,887,498 명령, C++ 0.153초 vs Python 22.7초. 비트 동일.
- missing_suites 0, missing_imports는 선택적 GetProcAddress
  4건뿐. GPU 선언(F32) 기록, 셀렉터 미전송, CPU 경로.

로드 중단 3건의 원인(전부 실측 특정): (1) `decode_modrm`이
RIP-relative 베이스에 뒤따르는 immediate 길이를 더하지 않아
CRT onexit 테이블 검사가 어긋남 — Python은 수정돼 있었고 C++
이식이 누락. (2) AEGP Utility/Memory suite 미등록으로 ABOUT의
AcquireSuite 실패→게스트 C++ 예외. (3) TLS 템플릿 셋업 누락으로
게스트 TLS 블록이 .data 정적 셀과 겹침. 부수: pblendvb
(66 0F38 10) 미구현. `max_result_rect`의 double 1.0 비트는
게스트가 쓰는 값으로, 호스트 레이아웃 오류가 아니다
(README-hostemu 참조).

## 잔여 / not-run

- 실제 서드파티 .aex 커버리지는 Flinch 1건만 실측. SEH/C++
  예외 언와인딩은 C++ 이식 완료(위 검증; 실제 MSVC FH4 바이너리
  대조는 Python과 마찬가지로 미실측 — 합성 테이블로 검증).
  AVX512-FP16·GFNI는 Python+C++ 양쪽 구현 완료(위 검증).
  directed embedded rounding({rd/ru/rz-sae})은 양쪽 다
  unsupported로 보고(reduce/rndscale 내부 imm8 directed
  rounding은 구현). FP16 무효 연산 QNaN은 Python 관례대로
  0x7E00이며, 실하드웨어 기본 NaN은 0xFE00으로 알려져 있어
  (Intel 포럼/SDE 보고) 하드웨어 대조 시 차이가 날 수 있다.
  BITALG·VP2INTERSECT·SHA512·SM3·SM4는 Python+C++ 양쪽 구현
  완료(2026-12-30, CPUID 광고 포함; 골든 342케이스 비트 일치,
  `test_x86_vp2_sha512_sm.py`). AMX(타일 상태 블록)·AVX10 광고
  (수렴 ISA 계약이 실구현보다 넓음; SM4 EVEX형·AVX10.2
  VMINMAX 계열은 실행)·CET 광고(강제 코어는 슬라이스 C에서
  opt-in 구현, OS 계약 부재로 미광고)는 미지원 유지, 사유는
  README-hostemu 슬라이스 C 절 참조. 골든 365케이스.
  GPU는 에뮬레이션 OpenCL 디바이스까지 구현(기본 CPU 폴백,
  opt-in OPENCL; 자체 샘플 PE CPU/GPU·Python 4경로 비트 동일,
  `test_gpu_native.py` 5개 + `gpu-selftest` 11개). 실제 GPU
  하드웨어·서드파티 GPU 플러그인 실측·앱(JNI/Kotlin) 활성화는
  not-run.
- Kotlin 컴파일·JUnit, Android/iOS 빌드(IPA), 디바이스 실행
  not-run. iOS 링크 설정은 패치 0042 + 로컬 CMake까지 준비됐고,
  실제 iOS 빌드에서 AmEngine 링크·심볼 해소 확인이 남았다.
- 씬 이펙트 상시 연결(파라미터 UI/렌더 파이프라인)은 패치 0042
  범위이며 이 슬라이스에서 다루지 않았다.
