# AE 호스트 에뮬레이션 + 네이티브 바이너리 실행 (hostemu)

작업 범위: `editor/aecompat/hostemu/`. 푸시 없음. 서드파티 바이너리
코드 추출/복제 없음 — 샘플 플러그인과 기계어 샘플은 전부 자체 작성.

**matchName 카탈로그 대체는 없다.** 사용자 지시(2026-12-28 19:17
"Matchname하지 말라니까")로 matchname 모듈/맵/대체 경로는 제거됐고,
matchName은 파일 식별·리포트 용도로만 남는다. 이펙트 실행 경로는
실제 바이너리를 인터프리터로 구동하는 것뿐이다.

## 층별 상태 (실측)

| 층 | 상태 | 근거 |
|---|---|---|
| **읽기** (PE/Mach-O 파싱·매핑·재배치·임포트/바인딩 계획) | 구현·검증됨 (합성 PE + 합성 Mach-O 기준) | `pe_loader.py`, `macho_loader.py` (1,260줄) |
| **프로토콜 모델** (PF_Cmd 수명주기·파라미터·suites, Python 객체) | 구현·검증됨 (자체 샘플 기준) | `ae_host.py`, `sample_plugin.py` |
| **네이티브 실행 x86-64** (실제 PE 바이너리를 인터프리터로 구동) | **자체 PE 샘플 종단 검증됨** (아래). 실제 서드파티 .aex는 미측정 | `x86_min.py` (5,530줄, 지원 그룹 136종), `pe_runtime.py`, `seh.py`, `pf_abi.py`, `native_host.py`, `test_native_pe.py` |
| **네이티브 실행 ARM64** (Mach-O .plugin) | **자체 Mach-O 샘플 종단 검증됨** (아래). 실제 서드파티 .plugin은 미측정 | `arm64_min.py` (2,691줄), `macho_loader.py` (1,350줄), `macho_runtime.py` (1,511줄), `test_macho_arm64.py` (39개) |

## 네이티브 실행 종단 검증 (2026-12-28 실측)

`build_sample_pe.py`가 `sample_plugin.c`를 clang
`--target=x86_64-pc-windows-msvc` + ld.lld로 실제 PE32+ DLL
(sample.aex: EffectMain 익스포트, ucrtbase/KERNEL32 임포트, 베이스
재배치)로 빌드하고, `test_native_pe.py`가 그 PE를 인터프리터에
로드해 DllMain → ABOUT → GLOBAL_SETUP → PARAMS_SETUP(add_param
콜백으로 파라미터 3개 수집, 팝업 namesP까지) → SEQUENCE_SETUP →
FRAME_SETUP → RENDER → FRAME_SETDOWN을 구동한다.

- 기본값 항등, Gain 2 + Invert, Channels=Red만 invert 수치 assert 통과
- 임포트 트램펄린 실호출 확인: malloc/free/memcpy/snprintf
- 재배치 로드 베이스(0x7FF600000000)에서도 동일 동작
- 실행 명령 수 977 (2×1 렌더 포함 전체 수명주기)
- 성능 실측: 128×128 float 렌더 3.68초, 544,747 명령,
  약 148k 명령/초 (순수 Python 인터프리터). 1080p는 분 단위 —
  실기기 실용에는 네이티브 인터프리터 이식이 전제다. JIT는 iOS
  W^X 때문에 쓰지 않는다(게스트 바이트는 데이터로만 읽는다).

## x86-64 명령 확장 + SEH/C++ 예외 + CRT 스타트업 (2026-12-28 실측)

- 명령 확장: EVEX(AVX-512F/BW/DQ/VL 주요 명령: zmm/k 레지스터,
  writemask merging/zeroing, 임베디드 broadcast, 압축 disp8 스케일,
  gather, k로 쓰는 비교, permute/ternlog/align, 변환/반올림 계열),
  FMA(VEX+EVEX, 132/213/231, 단일 반올림), BMI1/2+ADX, AES-NI/VAES,
  PCLMULQDQ/VPCLMULQDQ, SHA-NI, AVX2 gather, k 명령, CPUID 광고를
  실제 지원 범위에 맞춤. 인코딩은 GNU as 오라클, AES/SHA/PCLMUL
  수치는 호스트 CPU 실행 벡터로 검증 (`test_x86_64.py`).
  VBMI/VBMI2(vpmultishiftqb, vpshufbitqmb, vpopcntb/w, funnel
  shift imm/변수, compress/expand b/w), VNNI+VNNI-INT8 도트(EVEX+
  VEX, 포화 변형), BF16(vdpbf16ps, vcvtneps2bf16, vcvtne2ps2bf16),
  IFMA vpmadd52l/huq, CD vpconflictd/q, scatter, compress/expand
  ps/pd/d/q(레지스터+메모리), 포화 pmov 다운컨버트까지 확장.
  인코딩은 clang 통합 어셈블러로 자체 샘플을 조립해 실측했다.
  미지원(FP16 산술, GFNI, directed 임베디드 라운딩 등)은
  `UnsupportedOpcode`로 측정 가능. 이 과정에서 pmov 다운컨버트와
  vcvtps2ph의 피연산자 방향(reg=소스, rm=목적지) 버그를 찾아 고쳤다.
  이 과정에서 RIP-relative + immediate 주소 계산 버그
  (mov/cmp imm 등)를 찾아 고쳤다.
- SEH/C++ 예외 (`seh.py`): .pdata/.xdata 파싱, unwind code 해석
  (chained info 포함), RtlVirtualUnwind 상당, 2단계 디스패치
  (search → unwind), `__C_specific_handler` scope table
  (__try/__except/__finally, filter funclet), `__CxxFrameHandler3`
  FuncInfo(IP-to-state, try-block, 타입 매칭+베이스 조정, 예외 객체
  복사, 로컬 언와인딩 dtor, catch funclet, rethrow), 인터프리터
  Trap/메모리 오류의 게스트 예외 변환(div0/AV 등),
  RaiseException/_CxxThrowException/RtlUnwindEx/RtlCaptureContext/
  RtlLookupFunctionEntry/RtlVirtualUnwind 임포트 실구현.
  FuncInfo4(__CxxFrameHandler4 압축 포맷: 헤더 플래그, 가변 길이
  정수, unwind/try/catch/IP 맵, separated 코드, catch funclet 부모
  프레임, /EHa catch(...))와 vectored exception/continue handler
  (등록 순서·first 삽입·제거·context 수정 후 재개, Rtl* 별칭),
  SetUnhandledExceptionFilter까지 구현. 검증은 자체 손인코딩
  FuncInfo4 테이블+합성 게스트 코드(`test_seh_fh4_vectored.py`) —
  실제 MSVC 바이너리 대조는 not-run(서드파티 바이너리 없음).
  미구현: collided unwind는 continue-search로 기록, BBT 플래그는
  파싱만 하고 해석하지 않는다.
- CRT 스타트업: `_initterm`/`_initterm_e`가 함수 포인터 테이블을
  실제로 순회 실행(게스트 _DllMainCRTStartup 구동), 정적 생성자
  (.CRT$XCU) 실행, atexit/_onexit/__dllonexit 등록·역순 실행,
  `unload_pe()` detach, TLS 디렉터리 템플릿 복사+인덱스 할당+TEB
  슬롯, 함수 지역 정적 `_Init_thread_header/footer/abort`,
  데이터 임포트(_tls_index 등) 게스트 셀, `__chkstk`, 보안 CRT/
  wide 문자열/operator new·delete/COM·파일매핑·GDI 실패값 등
  임포트 추가. 진입점이 없는 이미지에는 런타임 CRT 스타트업
  상당 경로(.CRT 초기화자 실행)를 `crt_startup` 옵션으로 제공.
- PF suite 추가: Iterate16 실구현, AEGP Memory/Utility(ReportInfo)
  서빙. 나머지는 `missing_suites` 기록 유지.
- 검증: `build_sample_pe.build_exception_sample`이
  `exception_plugin.c/.cpp`(자체 코드)를 실제 PE로 빌드하고
  `test_native_pe.py`가 SEH raise/finally/filter/div0 trap/미처리
  예외, C++ 값/ellipsis/rethrow/다형성 catch, 정적 초기화+atexit,
  지역 정적, TLS를 수치 assert한다. missing_imports 비어 있음
  (샘플 기준).

## ARM64 Mach-O 종단 검증 (2026-12-28 실측)

`build_sample_macho.py`가 `sample_plugin.c`(EffectMain) +
`sample_macho.c`(TLS/NEON/atomics/PAC/스택 카나리/모듈 초기화
프로브) + `sample_macho_objc.m`(자체 ObjC 클래스)를 clang
`--target=arm64-apple-macosx13.0` + ld64.lld로 실제 Mach-O dylib로
빌드한다(macOS SDK가 없어 자체 shim 헤더 + `-undefined
dynamic_lookup`). `macho_runtime.py`가 이를 로드해 chained fixups/
dyld bind를 호스트 트램펄린으로 해결하고, `native_host.py`가
ABOUT → GLOBAL_SETUP → PARAMS_SETUP → FRAME_SETUP → RENDER →
FRAME_SETDOWN을 구동한다.

- chained fixups 빌드, `-no_fixup_chains`(고전 bind/rebase/lazy)
  빌드, arm64e(PAC 코드) 빌드 모두 종단 통과. 재배치 로드
  베이스(0x123400000)에서도 동일.
- 기본값 항등, Gain 2 + Invert 수치 assert, Channels=Red만
  invert, 16×16 벡터화(ld4/st4) 렌더 전 픽셀 assert 통과.
- 임포트 실호출: malloc/free/memcpy/snprintf, ObjC 프로브에서
  objc_msgSend/objc_alloc_init, TLS 프로브에서 __tlv_bootstrap.
  missing_imports/missing_objc_methods 비어 있음(샘플 기준).
- TLS: Darwin TLV 디스크립터(`__thread_vars`) + `__tlv_bootstrap`
  + TPIDR_EL0. 스레드 전환 시 템플릿 복사본 격리 assert
  (4101/4102 → 다른 스레드 4101 → 복귀 4203).
- ObjC: `__objc_classlist` 등록(relative method list 포함),
  selref 인터닝, objc_msgSend 디스패치(인스턴스+클래스 메소드),
  NSObject 루트 동작(alloc/init/new/retain/respondsToSelector: 등).
  프로브 결과 49 assert. 카테고리/프로토콜/연관 객체/weak/예외는
  미모델링 — 모르는 메소드는 `missing_objc_methods`에 기록하고 0.
- PAC 정책: **서명/인증은 항등 연산**이다. 포인터는 어디서나
  평문이고(fixup도 평문으로 해결), 인증은 실패하지 않으며 서명
  비트가 생기지 않는다. arm64e 코드의 기능 실행은 보존되지만
  PAC의 보안 성질은 에뮬레이션하지 않는다. `pac_ops`로 실행
  횟수를 센다(arm64e 샘플 전체 수명주기 23회 실측).
- chained fixups: 포맷 1(arm64e)/2(64)/3(64 offset)/6(arm64e
  offset) 해결, auth bind/rebase는 평문으로 해결해
  `auth_resolved`에 집계, multi-start overflow 페이지, import
  포맷 1/2(addend 포함), threaded bind. 인코딩(next=stride/4,
  bind addend bits31-24 등)은 ld64.lld 출력으로 실측해 고정했다.
  알 수 없는 포맷은 건드리지 않고 집계만 한다.
- NEON 확장: FP 벡터(fadd/fsub/fmla/by-element 등), 정수
  three-same(비교/포화/시프트 레지스터/dot product), shift-imm
  (widening/narrowing 포함), tbl/tbx, reduction, pairwise,
  two-reg misc(xtn/fcvtl/fcvtn/비교0/반올림), copy(ins/dup/umov),
  구조체 ld/st(ld2/3/4 interleave, ld1r~ld4r, lane). atomics:
  LSE ldadd/ldclr/ldeor/ldset/min/max/swp, cas/casp, ldar/stlr,
  ldxr/stxr 모니터. 시스템: TPIDR_EL0/TPIDRRO_EL0, NZCV,
  FPCR/FPSR(저장만, 반올림은 nearest-even 고정), CTR/DCZID/
  CNTFRQ/CNTVCT/ID 레지스터, 배리어/hint는 NOP(단일 스레드),
  dc zva는 블록 제로.
- 성능 실측: 128×128 float 렌더 1.28초, 147,111 명령,
  약 115k 명령/초.
- 미측정/잔여: 실제 서드파티 .plugin, arm64e chained fixups
  실물(ld64.lld가 arm64e chained fixups를 만들지 못해 합성
  인코딩 테스트로만 검증), SVE/SME, NEON crypto(AES/SHA),
  FP16/BF16 산술, 게스트 C++ 예외 언와인딩(__cxa_throw는
  GuestExit), 실제 동시 스레드(pthread_create는 동기 실행 +
  기록), Foundation/AppKit 등 시스템 프레임워크 메소드.

## 파일

- `x86_min.py` — x86-64 인터프리터. 희소 페이지 메모리(임의 VA),
  ModRM/SIB 전 형태(RIP-relative+immediate 포함), 정수 코어 전체,
  SSE~SSE4.2, AVX/AVX2 VEX 128/256, EVEX AVX-512 주요 명령
  (zmm/k, 마스크, broadcast, gather), FMA, BMI1/2+ADX, AES-NI/VAES,
  PCLMUL, SHA-NI, VBMI/VBMI2, VNNI(+INT8), BF16, IFMA, CD,
  scatter, compress/expand, x87 최소+, 문자열 명령, 호스트
  트램펄린(register_host, Win64 arg/set_return). 지원 그룹 146종
  (`SUPPORTED`). 미지원(FP16 산술 등)은
  `UnsupportedOpcode`(바이트+RIP)로 보고된다 — 커버리지 측정 신호.
- `pe_loader.py` — PE32/PE32+ 파싱, 섹션 매핑 + DIR64/HIGHLOW
  재배치, 임포트/익스포트/재배치 테이블.
- `pe_runtime.py` — PE를 인터프리터에 로드: IAT를 트램펄린으로
  해결(데이터 임포트는 게스트 셀), 지연 임포트, TLS 디렉터리/콜백,
  보안 쿠키, DllMain 호출, CRT 스타트업(_initterm 실구현, 정적
  초기화, atexit/unload), 게스트 힙, Win64 call_guest(중첩 호출+
  예외 디스패치 루프), WinAPI/CRT 스텁. 모르는 임포트는 0 반환
  스텁 + `missing_imports` 기록 (strict 모드에서는 예외).
  그 목록이 바이너리별 거리 지표다.
- `seh.py` — .pdata/.xdata 파싱, virtual unwind, SEH/C++ 예외
  2단계 디스패치, __C_specific_handler/__CxxFrameHandler3/
  __CxxFrameHandler4(FuncInfo4) 호스트 구현, vectored
  exception/continue handler 레지스트리.
- `exception_plugin.c` / `exception_plugin.cpp` — SEH/C++ 예외/CRT
  정적 초기화/TLS 자체 샘플. `build_sample_pe.build_exception_sample`
  으로 실제 PE 빌드.
- `pf_abi.py` — PF_InData/PF_OutData/PF_ParamDef/PF_LayerDef 바이너리
  레이아웃. 필드 순서/타입은 공개 SDK 가이드 기준이며,
  `ae_minimal.h`(C)와 offsetof 실측이 전 필드 일치함을 테스트로
  고정했다. Adobe 헤더가 아니며 특정 SDK 버전과 바이트 동일성은
  주장하지 않는다(구조체는 과대 할당+제로 초기화).
- `native_host.py` — 게스트 EffectMain 구동: PF 구조체를 게스트
  메모리에 쓰고 inter/utils/SPBasicSuite 콜백 테이블을 트램펄린으로
  채운다. 서빙 가능한 suite: Handle, Iterate(8/float, 게스트 픽셀
  콜백 중첩 호출), World, PixelData, ANSI, ParamUtils/Helper 등
  기록 스텁. 못 서빙하는 suite 요청은 `missing_suites`에 기록하고
  에러를 반환한다 — 지어내지 않는다.
- `macho_loader.py` — Mach-O(fat/thin, dyld bind/rebase/weak/lazy
  opcode, threaded bind, export trie, chained fixups 해결).
- `arm64_min.py` — AArch64 인터프리터(정수/FP/NEON 확장/atomics/
  시스템 레지스터/PAC 항등 정책, 트램펄린). 미지원은
  `UnsupportedInstruction`(pc+인코딩)으로 보고된다.
- `macho_runtime.py` — Mach-O를 인터프리터에 로드: 바인딩을
  트램펄린/데이터 셀/ObjC 클래스 객체로 해결, 모듈 초기화
  (`__mod_init_func`/`__init_offsets`), TLS(TLV+TPIDR), 최소 ObjC
  런타임, libSystem 부분집합(malloc/문자열/snprintf 계열 —
  Darwin ARM64 가변인자는 스택에서 읽는다 —/수학/qsort 콜백/
  pthread 키·mutex·once/dispatch_once/C++ 런타임 기초).
  모르는 임포트는 0 반환 + `missing_imports` 기록(strict 예외).
- `build_sample_macho.py` + `sample_macho.c` +
  `sample_macho_objc.m` — 자체 Mach-O 샘플 빌드(chained/no-chain/
  arm64e 변형). 툴체인 없으면 None 반환 = not-run.
- `ae_host.py` / `sample_plugin.py` — Python 프로토콜 모델(기존).
- `sample_plugin.c` + `ae_minimal.h` — 자체 샘플 이펙트(Gain+Invert).
  네이티브 빌드와 PE 빌드 양쪽에서 같은 소스.
- 테스트: 전체 hostemu 스위트 161개 통과 (2026-12-29 실측,
  `python3 -m unittest discover -p 'test_*.py'`).

## 실제 서드파티 .aex까지의 거리 (미측정 포함)

- 실측 1건 (2026-12-28/29): MIT Flinch v0.4.0 실제 .aex를
  Python/C++ 양쪽 호스트로 로드→ABOUT→GLOBAL_SETUP→
  PARAMS_SETUP 76개→SMART_PRE_RENDER→SMART_RENDER까지 구동.
  64×64 기본값 항등, 전체 연산자(t=30) 비항등, 8bpc까지
  양쪽 출력 비트 동일, missing_suites 0 (상세는
  `native/README-native.md`). 다른 서드파티 바이너리 커버리지는
  여전히 미측정이다.
- `max_result_rect` 이상값 규명: 게스트가 PreRender 출력 +16에
  `movups xmm6`로 double 1.0 비트를 쓴다(xmm6에 스케일 상수가
  남아 있는 게스트 쪽 문제). solid(+32)/pre_render_data(+40)/
  delete_func(+48) 오프셋은 호스트 레이아웃과 정확히 일치하므로
  호스트 오프셋 오류가 아니다. 호스트는 `result_rect`만 쓴다.

- 자체 샘플 기준으로는 CRT 스타트업/정적 초기화/SEH/C++ 예외/TLS
  까지 종단 검증됐지만, 실제 .aex는 더 많은 WinAPI/CRT 임포트와
  AE suite, 정적 CRT 내부 경로를 쓴다. 각각 스텁/기록
  으로 측정 가능하게 만들어 뒀지만, 실제 바이너리 없이는 커버리지
  %를 말할 수 없다 — **미측정**.
- 명령어: AVX-512 주요 명령/FMA/BMI/AES/SHA/VBMI/VNNI/BF16/
  scatter/compress까지 구현. FP16 산술 등 미구현 명령을 쓰는
  바이너리는 그 지점에서 UnsupportedOpcode로 멈춘다.
- ABI: PF 구조체 레이아웃은 공개 문서 기준 모델이다. 실제
  바이너리가 읽는 필드가 어긋나면 그 지점이 드러나도록 오프셋을
  전부 노출했다.
- 성능: Python 인터프리터 약 15만~22만 명령/초 실측. 디바이스
  실용 경로는 같은 설계를 네이티브(C++/Kotlin) 인터프리터로
  이식하는 것이며, 그건 아직 안 했다.
- iOS: 순수 인터프리터라 실행 페이지/JIT가 필요 없어 W^X와
  충돌하지 않는다. "외부 바이너리 실행"의 스토어 심사 리스크는
  별도로 남는다. Unicorn(GPLv2+JIT)은 쓰지 않는다.

## 결론

읽기(PE/Mach-O), 프로토콜(PF), 그리고 자체 PE 바이너리의 실제
네이티브 실행(로드→임포트 해결→EffectMain 수명주기→픽셀 변환)까지
검증됐다. 실제 서드파티 .aex/.plugin 구동은 미측정이며, 거리
지표는 missing_imports / missing_suites / UnsupportedOpcode
발생 지점으로 측정하게 돼 있다.

## GPU 렌더 CPU 폴백 계약 (2026-12-29)

공개 SDK 가이드 기준 GPU 핸드셰이크는 3단계다: (1) GLOBAL_SETUP/
PiPL에 `PF_OutFlag2_SUPPORTS_GPU_RENDER_F32`(1<<25), (2)
`PF_Cmd_GPU_DEVICE_SETUP`(32)에서 게스트가 프레임워크
(CUDA=3/OpenCL=1/Metal=2/DirectX=4)를 수락하며 같은 플래그를 다시
세움, (3) 매 `SMART_PRE_RENDER`에서
`PF_RenderOutputFlag_GPU_RENDER_POSSIBLE`(2). 그때 프레임은
`PF_Cmd_SMART_RENDER_GPU`(31)로 오고, 입출력 월드는 GPU 상주
(`PF_EffectWorld.data == NULL`, 버퍼는 `PF GPU Device Suite` v1의
GetGPUWorldData, 디바이스/컨텍스트/큐는 GetDeviceInfo)로 게스트가
자기 커널(CUDA 정적 링크, Metal/OpenCL 런타임 컴파일 등)을
디스패치한다. 셀렉터/플래그 수치는 공개 after-effects-sys 바인딩
(docs.rs)으로 검증했다 — 종전 모델의 26/27/28, FLOAT 1<<5 등은
틀렸고 Flinch 실측 flags2=0xa001408(비트 10/12/25/27)와도
어긋났다.

이 호스트는 인터프리터 안의 게스트에게 줄 실제 GPU
디바이스/컨텍스트/큐가 없으므로, 문서화된 옵트아웃 결과("게스트가
GPU 디바이스를 거부하면 CPU 렌더로 호출된다")를 계약으로 명시한다:
`what_gpu=NONE`, `gpu_data=NULL`, GPU 셀렉터는 절대 보내지 않음
(`send()`가 거부), GPU Device Suite는 서빙하지 않고
`missing_suites`/`gpu_suite_requests`에 기록, PreRender의
GPU_RENDER_POSSIBLE 주장은 `gpu_render_possible_claims`에 세고
CPU로 렌더. `gpu_fallback_report()`가 선언/제안/주장/경로를
노출한다. CPU 포인터를 GPU 메모리인 척 넘기는 겉구현은 하지
않는다 — 실제 커널 실행은 게스트가 디스패치할 디바이스가 생기기
전까지 닿지 않는다.

검증: `gpu_sample_plugin.c`(GPU 선언+수락/클레임 로직+CPU
SmartRender 인버트, SMART_RENDER_GPU는 에러 999)를 실제 PE로 빌드해
`test_gpu_fallback.py` 6개 통과 — CPU 인버트 수치, 강제 클레임
기록+CPU 유지, GPU suite 프로브 실패 기록, 셀렉터 거부.
C++ 네이티브 호스트(`native/pe_pf.cpp`)도 같은 수치로 정정됐다
(2026-12-29: 셀렉터 31/32/33, flag2 비트, framework enum,
`gpu_fallback_report()` + GPU suite 요청 기록 + what_gpu=NONE
테일, `send()`의 GPU 셀렉터 거부 — Python과 동일 계약).
**not-run**: 실제 GPU 커널 실행.

## 에뮬레이션 OpenCL 디바이스 + 커널 디스패치 (2026-12-29)

위 CPU 폴백이 기본값이다. opt-in으로
`NativeAEHost(..., gpu_framework="OPENCL")`를 주면 에뮬레이션
OpenCL 디바이스(`gpu_device.py`, 실제 GPU 아님)를 제안한다:
GPU_DEVICE_SETUP/SETDOWN 전송, PF GPU Device Suite 15개 서빙,
게스트의 clCreateProgramWithSource/clBuildProgram/clCreateKernel
등록 인터셉트, 수락+클레임 시 SMART_RENDER_GPU(data=NULL,
BGRA128 월드)로 라우팅해 게스트 커널을 문서화된 OpenCL-C 서브셋
실행기로 호스트 CPU에서 동기 실행한다. 서브셋 밖 커널은 빌드
실패+로그로 게스트가 거부해 CPU로 렌더한다 — 조용한 근사 없음.
CUDA/Metal/DirectX 제안은 커널 인터셉트 경계가 없어 거부한다.
설계/경계/수치는 `editor/docs/AE_GPU_KERNEL_PATH.md`, 검증은
`gpu_kernel_sample_plugin.c` 실제 PE + `test_gpu_kernel.py` 11개
(CPU/GPU 출력 비트 동일, 64x64 패리티). C++ 네이티브 호스트에도
같은 계약을 이식했다(2026-12-29 슬라이스 F:
`native/pe_pf.h/.cpp`의 `EmulatedOpenCLDevice` +
`NativeAeHost(gpu_framework="OPENCL")`, 기본 NONE 불변;
`native/test_gpu_native.py` 5개 + `hostemu_cli gpu-selftest` 11개,
C++/Python × CPU/GPU 4경로 64x64 비트 동일). 실제 서드파티 GPU
플러그인 실측과 앱(JNI/Kotlin) 활성화는 not-run.

## x86 잔여 VP2INTERSECT/SHA512/SM3/SM4 (2026-12-30)

- Python(`x86_min.py`)과 C++(`native/x86_64.cpp`) 양쪽 구현:
  VP2INTERSECTD/Q(EVEX F2 0F38 68, 128/256/512, broadcast,
  짝/홀 k 쌍, aaa/z≠0·k7 초과 거부), SHA512(VEX.256 F2 0F38
  CB/CC/CD, 레지스터 전용), SM3(vsm3msg1/msg2 0F38 DA,
  vsm3rnds2 66 0F3A DE imm8), SM4(vsm4rnds4/vsm4key4 0F38 DA
  F2/F3, VEX 128/256 + EVEX 128/256/512, writemask/broadcast
  거부). CPUID 광고를 실구현에 맞춤: VP2INTERSECT(7.0 EDX.8),
  SHA512/SM3/SM4(7.1 EAX.0/1/2).
- 검증: VP2INTERSECT는 호스트(Zen 5) 실측 벡터 대조,
  SHA512는 전체 압축을 hashlib과, SM3는 "abc" 다이제스트와,
  SM4는 키 확장+암호화를 GB/T 32907 벡터와 대조
  (`test_x86_vp2_sha512_sm.py` 13개). 골든 케이스 8개 추가
  (342케이스 Python/C++ 비트 일치).
- 미지원 유지(사유 기록): AMX는 타일 레지스터 파일+팔레트
  설정+XSAVE 컴포넌트 17/18+tdp*/tile 명령군이 새 아키텍처
  상태 블록이라 벡터 코어의 부분집합이 아니며, 일부만 광고하면
  게스트가 UnsupportedOpcode로 떨어진다. AVX10은 leaf 0x24/
  7.1 EDX.19 광고 계약(수렴 ISA 전체)이 실구현 범위보다 넓어
  미광고로 두되, AVX10이 게이트하는 SM4 EVEX형 자체는 실행한다.
  CET은 endbr64/incsspq nop·rdsspq 0으로 실행만 하고, 섀도
  스택/IBT 강제가 없어 CET-SS/CET-IBT를 광고하지 않는다.

## 슬라이스 C: CET 섀도스택/IBT 기초 + AVX10.2 VMINMAX (2026-12-31)

- CET 강제 코어(Python+C++): IA32_U_CET(0x6A0)
  SH_STK_EN/WR_SHSTK_EN/ENDBR_EN, IA32_S_CET(0x6A2),
  IA32_PL0..3_SSP(0x6A4-7) MSR 모델. 기본 비활성이라 일반
  게스트 무영향(endbr/incssp/rstorssp nop, rdssp 레지스터
  무변경 — 기존 rdsspq 0 기록은 탐지 관용구를 깨는 오류라
  수정). 활성화는 호스트(OS 역할)가 .cet_u/.ssp 설정 또는
  게스트 WRMSR(특권 검사 없음, IA32_XFD와 동일 정책).
  call은 섀도 스택(게스트 메모리 @ssp)에 복귀 주소 push,
  ret 대조 불일치 #CP(Trap "cp"), 간접 call/jmp는 ENDBR_EN
  시 ENDBR64/32 착지 검사(호스트 트램폴린 면제). RDSSPD/Q,
  INCSSPD/Q, WRSSD/Q·WRUSSD/Q(WR_SHSTK_EN 게이트, 아니면
  #GP), RSTORSSP/SAVEPREVSSP 복원 토큰 전환(CF 4바이트 홀
  포함), SETSSBSY/CLRSSBSY 감독자 토큰 busy 비트(CF 결과).
- AVX10.2 VMINMAXPS/PD/PH + VMINMAXSS/SD/SH(EVEX 0F3A 52/53,
  writemask/broadcast/{sae}, imm8[7:5] 예약 거부): IEEE
  754-2019 minimum/maximum·magnitude·Number 변형과 부호 제어
  imm8 전부. AVX10.2 실하드웨어가 아직 없어(2027 예정)
  스펙 요약 기준 구현, 실측 대조 not-run.
- CPUID 광고는 둘 다 미광고 유지(재검토 결론): CET-SS/IBT
  광고는 CET_U/CET_S XSAVE 컴포넌트 11/12, 섀도스택 페이지
  타입, arch_prctl/시그널 프레임 SSP, 감독자 전이라는 OS
  계약을 약속하는데 이 호스트에 없어, 비트를 믿은 게스트가
  없는 경로로 활성화를 시도하게 된다. AVX10 광고 계약은
  AVX10.1 전체 + AVX10.2 96개 명령(BF16 산술, FP8/포화 변환,
  VCOMX, EVEX VNNI-INT16 등)이라 VMINMAX+SM4 EVEX 실행만으로
  광고하면 게스트가 UnsupportedOpcode로 떨어진다.
- 검증: `test_x86_cet_avx10.py` 23개, 골든 13케이스 추가
  (365케이스). 패치 0036 내장 x86_64.cpp/h 재생성.
- not-run: AVX10.2/CET 실하드웨어 대조, CET XSAVE/페이지
  타입/far 전이, Kotlin/JUnit, iOS 빌드/IPA, 디바이스 실행.
