# AE GPU 커널 실행 경로: 설계와 구현 범위

2026-12-29. 공개 문서 기준(Adobe SDK 가이드, after-effects-sys 공개
바인딩, 커뮤니티 SDK 문서). **실제 GPU 실행이 아니다.** 기본 호스트는
여전히 `what_gpu=NONE` CPU 폴백 계약이고, 이번에 추가된 것은
opt-in 에뮬레이션 OpenCL 디바이스다. 둘을 섞어 보고하지 않는다.

## 1. AE GPU 핸드셰이크 (공개 문서)

1. `GLOBAL_SETUP`/PiPL: `PF_OutFlag2_SUPPORTS_GPU_RENDER_F32`(1<<25).
   DirectX는 추가로 `SUPPORTS_DIRECTX_RENDERING`(1<<29).
2. `PF_Cmd_GPU_DEVICE_SETUP`(32): 호스트가 프레임워크
   (`PF_GPU_Framework`: NONE 0 / OPENCL 1 / METAL 2 / CUDA 3 /
   DIRECTX 4)와 device_index를 제안. 게스트가 수락하면 out_flags2에
   GPU_F32를 다시 세우고 `extra->output->gpu_data`에 자기 상태
   (컴파일된 커널 등)를 저장. 거부하면 CPU 렌더로 호출된다.
3. 매 프레임 `SMART_PRE_RENDER`: 게스트가
   `PF_RenderOutputFlag_GPU_RENDER_POSSIBLE`(2)를 세워야 GPU 프레임이
   된다. 하나라도 빠지면 조용히 CPU로 떨어진다.
4. `PF_Cmd_SMART_RENDER_GPU`(31): 입출력 `PF_EffectWorld.data == NULL`,
   메타데이터(width/height/rowbytes)만 유효. 버퍼는
   `PF GPU Device Suite` v1 `GetGPUWorldData`로 얻는다. 픽셀 포맷은
   `PF_PixelFormat_GPU_BGRA128` — float32 **BGRA** 레인
   (x=Blue, y=Green, z=Red, w=Alpha). CPU `PF_PixelFloat`의 ARGB와
   반대라 채널 스왑이 대표 버그다.
5. `PF_Cmd_GPU_DEVICE_SETDOWN`(33): gpu_data 해제. 입력은 값으로
   전달되는 `{gpu_data, what_gpu, device_index}`.

`PF_GPUDeviceSuite1`은 15개 함수(공개 바인딩 순서):
GetDeviceCount, GetDeviceInfo, Acquire/ReleaseExclusiveDeviceAccess,
Allocate/Free/PurgeDeviceMemory, Allocate/Free/PurgeHostMemory,
CreateGPUWorld, DisposeGPUWorld, GetGPUWorldData, GetGPUWorldSize,
GetGPUWorldDeviceIndex. `PF_GPUDeviceInfo`는
`{device_framework, compatibleB, platformPV, devicePV, contextPV,
command_queuePV, offscreen_opengl_contextPV,
offscreen_opengl_devicePV}`이며 핸들은 프레임워크 타입의 불투명
포인터다(CUdevice/cl_device_id/MTLDevice/ID3D12Device 등).
GetGPUWorldData 반환값도 프레임워크별이다: CUDA `CUdeviceptr`,
OpenCL `cl_mem`, Metal `id<MTLBuffer>`, DX12 `ID3D12Resource*`.

## 2. 왜 OpenCL만 인터셉트 가능한가

| 프레임워크 | 커널 등록 경계 | 인터셉트 가능성 |
|---|---|---|
| OpenCL | `clCreateProgramWithSource`(소스 텍스트) → `clBuildProgram` → `clCreateKernel` → `clSetKernelArg` → `clEnqueueNDRangeKernel`. 전부 일반 C 임포트 | **가능**. 소스를 캡처·검증·실행할 수 있고 cl_mem은 불투명 핸들 |
| CUDA | nvcc fatbin이 게스트에 정적 링크, `cuLaunchKernel`(불투명 CUfunction) | PTX/SASS 인터프리터 없이는 불가 |
| Metal | ObjC 메시지(MTLDevice/큐/인코더), 소스는 NSString 경유 | ObjC 런타임 에뮬레이션 위에서 별도 작업 필요 |
| DirectX 12 | COM vtable + DXBC/DXIL 셰이더 블롭 | 셰이더 IR 인터프리터 없이는 불가 |

그래서 호스트는 OPENCL만 제안할 수 있고, CUDA/METAL/DIRECTX 제안
요청은 `ValueError`로 거부한다(되는 척 금지). 실제 플러그인이
CUDA만 수락하면 그 게스트는 디바이스를 거부하고 CPU로 렌더한다 —
그것이 정직한 측정 결과다. Flinch는 Win에서 CUDA/OpenCL 양쪽을
선언하므로, 승인 시 에뮬레이션 디바이스로 OpenCL 커널 등록을
측정할 수 있는 후보다(아직 실측 안 함).

## 3. 구현 (2026-12-29, Python 호스트 + C++ 네이티브 이식)

- `aecompat/hostemu/gpu_device.py`: 에뮬레이션 OpenCL 디바이스.
  - 불투명 토큰 핸들(플랫폼/디바이스/컨텍스트/큐/cl_mem/프로그램/
    커널). 게스트가 역참조하면 인터프리터에서 폴트 — 실제 cl_mem
    역참조가 무효인 것과 같다.
  - 커널 등록 인터셉트: 소스 캡처, 빌드 시 서브셋 검증, 커널
    이름/파라미터/소스 해시 기록(`registered_kernels`), 디스패치
    기록(`dispatches`: global/local size, work items, 실행 여부).
  - cl* 임포트 표면: 플랫폼/디바이스 조회, 컨텍스트/큐 생성,
    프로그램/커널, 버퍼 생성·읽기·쓰기·복사, NDRange, finish,
    release/retain, 빌드 로그, 디바이스 정보.
  - `PERuntime.register_import(name, fn)`: 로드 전/후 모두 임포트
    구현 등록(IAT 패치 + missing_imports 정리). trampoline
    재등록이 첫 구현에 고정되던 버그도 함께 수정.
- `native_host.NativeAEHost(gpu_framework="OPENCL")` (기본 "NONE"):
  - GPU Device Suite 15개 서빙(GetDeviceInfo, 디바이스/호스트
    메모리, CreateGPUWorld/Dispose/GetGPUWorldData/Size/Index,
    purge는 0 보고). NONE 모드에서는 기존대로 서빙 거부+기록.
  - `gpu_device_setup()`/`gpu_device_setdown()`: 셀렉터 32/33 전송,
    수락 판정(out_flags2 GPU_F32), gpu_data 보관/전달. smart_render는
    선언한 게스트에게 pre-render 전 자동 셋업.
  - 라우팅: 수락 + 프레임 클레임 + float 프레임이면
    `SMART_RENDER_GPU`. 입력 ARGB float → 디바이스 BGRA128 업로드,
    월드 data=NULL·rowbytes=width*16, 출력 BGRA→ARGB 다운로드.
    거부/클레임 없음/8bpc면 CPU `SMART_RENDER`.
  - `gpu_fallback_report()`가 양 모드 공통 보고: 제안 프레임워크,
    셋업/수락, 셀렉터 기록, suite 요청, 에뮬레이션 디바이스 보고
    (`real_gpu: False` 명시), 마지막 렌더 경로
    (`cpu` / `gpu-emulated-opencl`).
- C++ 네이티브 이식(2026-12-29, 슬라이스 F): 같은 계약을
  `aecompat/hostemu/native/pe_pf.h/.cpp`에 이식했다. 새 번역 단위를
  만들지 않고 기존 pe_pf 안에 넣어 패치 0036/0042의 CMake 소스
  목록을 건드리지 않는다(패치 0043 재생성으로 적용본 바이트 동일).
  `EmulatedOpenCLDevice`(렉서/파서/서브셋 실행기/cl* 임포트 표면,
  소스 SHA-256 기록 포함), `PeRuntime::register_import`(로드 후
  IAT 패치 + missing_imports 정리, trampoline 재등록 교체 시맨틱
  포함), `NativeAeHost(..., gpu_framework="OPENCL")`(기본 "NONE"
  CPU 폴백 불변, CUDA/METAL/DIRECTX 제안은 예외로 거부), GPU suite
  15개 서빙, setup/setdown, SMART_RENDER_GPU 라우팅(BGRA128
  업/다운로드, data=NULL 월드), `gpu_fallback_report()`
  (`real_gpu=false` 명시). 앱 연결부(JNI/Kotlin)는 기본 NONE
  그대로라 디바이스 제안은 아직 앱에서 켜지지 않는다.
- 자체 샘플 `gpu_kernel_sample_plugin.c`: 셋업에서 suite 획득 →
  GetDeviceInfo → 소스 컴파일 → 커널 생성 → gpu_data 저장, 빌드
  실패 시 거부(CPU 폴백), GPU 렌더에서 GetGPUWorldData +
  clSetKernelArg + 2-D NDRange. CPU 경로와 같은 인버트+게인이라
  경로 간 수치 비교가 된다.

## 4. 커널 서브셋 실행기 (정직한 경계)

실행되는 것: `__kernel` 함수, `__global float4*/float*/int*/uint*`
버퍼 인자, 스칼라 인자(float/int/uint), 지역 변수 선언/대입/복합
대입, if/else, for/while, break/continue/return, get_global_id/size,
get_local_id/size, get_group_id/num_groups, float4 생성자·캐스트·
스위즐 읽기/쓰기, 벡터-스칼라 브로드캐스트 산술, 비교/논리/비트,
삼항, clamp/min/max/mix/dot/length/normalize/fabs/sqrt/floor/ceil/
pow/exp/log/sin/cos 등 내장 함수, 객체형 `#define`.
float 연산은 연산마다 float32로 반올림, 정수 나눗셈은 C 절단.

실행되지 않는 것(빌드 실패 + 로그에 구성 요소 명시 → 게스트 거부
→ CPU 렌더): 이미지/샘플러, `__local`, barrier, 아토믹, 구조체,
포인터 연산, 헬퍼 함수 호출(인라인 안 함), double, 함수형 매크로,
로컬 배열/포인터. 버퍼 범위 밖 접근(실 GPU에서는 UB)은 디스패치
오류로 표면화한다. 워크아이템 상한 4M, 루프 상한 1M/워크아이템.

즉 실제 플러그인의 OpenCL 커널이 서브셋 밖이면 결과는 "GPU 실행"이
아니라 "빌드 실패 기록 + CPU 렌더"다. 어느 쪽인지는
`build_failures`/`dispatches`로 측정된다.

## 5. 검증 수치 (2026-12-29 실측)

- `test_gpu_kernel.py` 11개 + `test_gpu_fallback.py` 6개 통과.
- 자체 샘플 PE: NONE 모드 CPU 인버트와 OPENCL 모드 GPU 커널 출력
  **비트 동일**(2x2, Gain 2.0), 셀렉터 순서
  SETUP→PRE_RENDER→SMART_RENDER_GPU→SETDOWN, missing_imports/
  missing_suites 0, 셋다운 후 디바이스 객체 0.
- 64x64(4,096 워크아이템) CPU/GPU 출력 동일, 에뮬레이션
  디스패치+렌더 약 0.10~0.13초(호스트 CPU 서브셋 실행기 — 디바이스
  재생 성능이 아님).
- 빌드 실패 강제 시 게스트 거부 → CPU 렌더, 클레임 없음 확인.
- 미지원 구성 6종(barrier/__local/image/helper/double/atomic)
  전부 빌드 실패 + 로그 확인.
- C++ 경로(슬라이스 F): `native/test_gpu_native.py` 5개 +
  `hostemu_cli gpu-selftest` 11개(실행기 커널 3 + 미지원 6 +
  범위밖 디스패치 + 인자 검증) 통과. 자체 샘플 PE에서 C++ NONE
  CPU와 C++ OPENCL GPU 출력 **비트 동일**(2x2·64x64, Gain 2.0),
  Python NONE/OPENCL 출력과도 64x64 전부 비트 동일(4경로 일치),
  등록 커널 소스 SHA-256까지 Python과 일치, 셀렉터 순서
  SETUP→PRE_RENDER→SMART_RENDER_GPU→SETDOWN, missing_imports/
  missing_suites 0(OPENCL), 셋다운 후 디바이스 객체 0, 빌드 실패
  강제 시 거부→CPU 렌더 비트 동일, CUDA/METAL/DIRECTX 제안 거부.
  64x64 C++ 에뮬레이션 렌더 약 0.010~0.019초(Python 약 0.13초;
  호스트 CPU 서브셋 실행기 — 디바이스 재생 성능이 아님).

**not-run**: 실제 서드파티 GPU 플러그인(Flinch 포함) 에뮬레이션
디바이스 실측, Kotlin/iOS 연결(앱에서 OPENCL 제안 활성화),
실제 GPU 하드웨어.

## 6. 다음 단계 후보

1. 사용자 승인 시 Flinch/Momentum으로 OpenCL 커널 등록 실측 —
   서브셋 커버리지를 실측으로 넓힐지 판단.
2. 헬퍼 함수 인라인, `__constant` 버퍼, float2/3 버퍼 등 서브셋
   확장은 실측에서 막힌 구성 요소 순으로.
3. 앱 연결부(JNI/Kotlin)에서 opt-in OPENCL 제안 활성화 여부 결정.
4. Metal 경로는 ObjC 에뮬레이션 위에서 소스 캡처부터 별도 설계.

## 출처 (2026-12-29)

- https://ae-plugins.docsforadobe.dev/effect-basics/command-selectors/
- https://docs.rs/after-effects-sys/latest/after_effects_sys/struct.PF_GPUDeviceSuite1.html
- https://emlcpfx.github.io/ae-sdk-docs/gpu/gpu-memory/
- https://emlcpfx.github.io/ae-sdk-docs/gpu/opencl-setup/
- https://emlcpfx.github.io/ae-sdk-docs/gpu/cuda-kernels/
- https://emlcpfx.github.io/ae-sdk-docs/gpu/metal-compute/
