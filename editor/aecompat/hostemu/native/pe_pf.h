// pe_pf.h -- C++ PE loader/runtime + PF (AE effect) host, port of
// ../pe_loader.py + ../pe_runtime.py + ../pf_abi.py +
// ../native_host.py + ../gpu_device.py (emulated OpenCL device,
// opt-in; default what_gpu=NONE CPU fallback unchanged).
//
// Entry point for the host app: AeNativePlugin (patch 0036) imports a
// plug-in file, calls load_pe(), resolves EffectMain, then drives the
// PF_Cmd lifecycle (about/global_setup/params_setup/render) exactly as
// the Python NativeAEHost does.  Unknown imports/suites are recorded in
// missing_imports/missing_suites, never faked.  No matchName catalog
// substitution anywhere: the guest binary itself executes.
#pragma once
#include "x86_64.h"
#include <array>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace hostemu {

struct GuestExit : std::runtime_error {
    int code;
    explicit GuestExit(int c) : std::runtime_error("guest exit"), code(c) {}
};

class PeRuntime;

// ---- SEH / C++ exception dispatch (port of ../seh.py) ----
// Two-phase dispatch over .pdata RUNTIME_FUNCTION / .xdata
// UNWIND_INFO: search phase calling language handlers (guest code
// or the host __C_specific_handler / __CxxFrameHandler3 /
// __CxxFrameHandler4 implementations), unwind phase calling
// handlers with EXCEPTION_UNWINDING (finally funclets / C++ local
// unwind), then resuming at the handler target.  Vectored
// exception/continue handlers and the unhandled-exception filter
// run at the same points as in the Python reference.  Guest bytes
// are only interpreted; no host code is generated.
namespace seh {

// EXCEPTION_RECORD flags
constexpr uint32_t kNoncontinuable = 0x1;
constexpr uint32_t kUnwinding = 0x2;
constexpr uint32_t kExitUnwind = 0x4;
constexpr uint32_t kStackInvalid = 0x8;
constexpr uint32_t kNestedCall = 0x10;
constexpr uint32_t kTargetUnwind = 0x20;
constexpr uint32_t kCollidedUnwind = 0x40;
// handler dispositions
constexpr uint32_t kContinueExecution = 0;
constexpr uint32_t kContinueSearch = 1;
constexpr uint32_t kNestedException = 2;
constexpr uint32_t kCollidedUnwindDisp = 3;
// well-known exception codes
constexpr uint32_t kAccessViolation = 0xC0000005;
constexpr uint32_t kBreakpoint = 0x80000003;
constexpr uint32_t kIllegalInstruction = 0xC000001D;
constexpr uint32_t kIntDivideByZero = 0xC0000094;
constexpr uint32_t kIntOverflow = 0xC0000095;
constexpr uint32_t kStackOverflow = 0xC00000FD;
constexpr uint32_t kCppExceptionCode = 0xE06D7363;

using XmmSet = std::array<std::array<uint64_t, 2>, 16>;

struct Context {
    uint64_t regs[16] = {};
    uint64_t rip = 0, rsp = 0;
    XmmSet xmm{};
};

struct RuntimeFunction {
    uint32_t begin_rva = 0, end_rva = 0, unwind_rva = 0;
};

struct UnwindInfo {
    int version = 0, flags = 0, prolog_size = 0;
    int frame_register = 0, frame_offset = 0;  // offset scaled by 16
    // (code_offset, op, op_info) triples
    std::vector<std::array<int, 3>> codes;
    uint32_t handler_rva = 0, handler_data_rva = 0;
    std::optional<RuntimeFunction> chained;
};

struct Frame {
    int index = 0;
    uint64_t rip = 0, rsp = 0;
    uint64_t regs[16] = {};
    uint64_t establisher = 0;
    int level = 0;  // call_guest depth owning the frame
    std::optional<RuntimeFunction> function;
    std::optional<UnwindInfo> unwind;
    uint64_t handler_addr = 0, handler_data_addr = 0;
    uint64_t caller_rip = 0, caller_rsp = 0;
    uint64_t caller_regs[16] = {};
    XmmSet xmm{};
};

// A language handler chose to execute a handler block.  Carries the
// resume state plus pending actions (finally funclets, C++ local-
// unwind destructor funclets, catch funclet) that the dispatcher
// runs during the unwind phase, in frame order.
struct ExecuteHandlerSignal : std::exception {
    int frame_index = -1;
    uint64_t target_rip = 0;
    uint64_t regs[16] = {};
    uint64_t rsp = 0;
    std::optional<uint64_t> rax;
    std::vector<std::function<void(PeRuntime&)>> pending;
    bool pending_done = false;
    int level = -1;  // call_guest depth owning the target
    const char* what() const noexcept override {
        return "execute handler";
    }
};

// Continue-execution whose target frame belongs to another
// call_guest level; thrown so the owning level can resume.  (The
// Python reference raises the result tuple here, which surfaces as
// a TypeError; this port carries it to the owning level instead.)
struct ContinueExecutionSignal : std::exception {
    uint64_t regs[16] = {};
    uint64_t rip = 0;
    int level = -1;
    const char* what() const noexcept override {
        return "continue execution";
    }
};

// An exception raised in guest code, carrying its context.  Raised
// by the RaiseException/_CxxThrowException import stubs and by
// call_guest converting interpreter Trap/GuestMemoryError.  The
// dispatcher state (frames built, search position, target) travels
// with the signal as it propagates through nested call_guest
// levels.
struct GuestExceptionSignal : std::exception {
    uint32_t code = 0, flags = 0;
    uint64_t address = 0;
    std::vector<uint64_t> params;
    std::optional<Context> context;        // next segment to build
    std::optional<Context> fault_context;  // original faulting context
    std::vector<Frame> frames;
    size_t search_pos = 0;
    int segments_done = 0;
    std::optional<ExecuteHandlerSignal> target;
    std::string unhandled_reason;
    bool vectored_done = false;   // vectored handlers ran already
    bool continue_done = false;   // continue handlers ran already
    const char* what() const noexcept override {
        return "guest exception";
    }
};

struct UnhandledGuestException : std::exception {
    GuestExceptionSignal signal;
    uint32_t code = 0;
    explicit UnhandledGuestException(GuestExceptionSignal s)
        : signal(std::move(s)), code(signal.code) {}
    const char* what() const noexcept override {
        return "unhandled guest exception";
    }
};

struct DispatchLogEntry {
    uint32_t code = 0;
    uint64_t addr = 0;      // frame RIP or handler address
    std::string kind;       // execute-handler / vectored / ...
    int64_t result = 0;     // handler return, when has_result
    bool has_result = false;
};

// Result of one dispatch segment: nothing, continue-execution, or
// an execute-handler target (Python: None / tuple /
// ExecuteHandlerSignal).
struct DispatchResult {
    enum Kind { None, Continue, Execute } kind = None;
    uint64_t regs[16] = {};
    uint64_t rip = 0;
    int level = -1;
    ExecuteHandlerSignal target;
};

class ExceptionDispatcher {
  public:
    explicit ExceptionDispatcher(PeRuntime* rt) : rt_(rt) {}
    std::vector<RuntimeFunction> functions;  // sorted .pdata entries
    std::vector<std::string> missing_handlers;
    std::vector<DispatchLogEntry> dispatch_log;
    // vectored handlers: (handle, guest addr) in call order
    std::vector<std::pair<uint64_t, uint64_t>> vectored_handlers;
    std::vector<std::pair<uint64_t, uint64_t>> continue_handlers;

    // Parse the exception directory of the just-mapped image.
    // Returns the RUNTIME_FUNCTION count (Python load_pdata).
    int load_pdata(uint32_t exc_rva, uint32_t exc_size);
    const RuntimeFunction* lookup_function(uint64_t rip) const;
    std::optional<UnwindInfo> unwind_info_for(
        const RuntimeFunction& fn) const;
    // RtlVirtualUnwind equivalent for one frame.  Returns false
    // when the unwind itself faulted (Python raises; build_frames
    // catches).  Outputs mirror the Python tuple.
    struct VirtualUnwind {
        uint64_t establisher = 0, caller_rip = 0, caller_rsp = 0;
        uint64_t caller_regs[16] = {};
        XmmSet caller_xmm{};
        std::optional<RuntimeFunction> function;
        std::optional<UnwindInfo> unwind;
    };
    VirtualUnwind virtual_unwind(uint64_t rip, uint64_t rsp,
                                 const uint64_t regs[16],
                                 const XmmSet* xmm = nullptr) const;
    void build_frames(GuestExceptionSignal& signal,
                      const Context& context, int level,
                      uint64_t halt_addr);
    uint64_t add_vectored_handler(uint64_t first, uint64_t addr,
                                  bool continue_handler = false);
    uint64_t remove_vectored_handler(uint64_t handle,
                                     bool continue_handler = false);
    // Run vectored (or continue) handlers once per signal; a
    // Continue result means EXCEPTION_CONTINUE_EXECUTION.
    DispatchResult run_vectored_handlers(GuestExceptionSignal& signal,
                                         int level,
                                         bool continue_handler = false);
    DispatchResult dispatch_search(GuestExceptionSignal& signal);
    void unwind_to_target(GuestExceptionSignal& signal,
                          ExecuteHandlerSignal& target);
    // guest record/context writers (also used by the Rtl* stubs and
    // the unhandled filter)
    uint64_t write_exception_record(const GuestExceptionSignal& signal,
                                    std::optional<uint32_t> flags_override
                                        = std::nullopt);
    uint64_t write_context(const Frame& frame);
    // (regs, rip) read back from a guest CONTEXT
    std::pair<std::array<uint64_t, 16>, uint64_t> read_context(
        uint64_t addr) const;

  private:
    PeRuntime* rt_;
    uint64_t next_vectored_handle_ = 0x1000;
    uint64_t write_dispatcher_context(const Frame& frame,
                                      uint64_t context_addr,
                                      uint64_t exception_record_addr);
    // _apply_unwind: returns (establisher, caller_rip, caller_rsp),
    // updating regs/xmm in place.
    std::array<uint64_t, 3> apply_unwind(const RuntimeFunction& fn,
                                         const UnwindInfo* info,
                                         uint64_t rip, uint64_t rsp,
                                         uint64_t regs[16],
                                         XmmSet& xmm) const;
};

}  // namespace seh

struct PeReport {
    bool is_64 = false;
    uint16_t machine = 0;
    uint64_t load_base = 0, entry = 0;
    std::vector<std::string> exports, import_dlls, missing_imports;
    int imports = 0, relocations_applied = 0, tls_callbacks = 0;
    int exception_entries = 0;
    int tls_index = -1;
};

class PeRuntime {
  public:
    X86 cpu;
    std::vector<std::string> missing_imports, import_calls, debug_output;
    std::map<std::string, uint64_t> exports;
    uint64_t load_base = 0;
    bool strict_imports = false;
    // SEH / C++ exception dispatch state (see seh namespace above;
    // mirrors pe_runtime.PERuntime.dispatcher / missing_handlers).
    seh::ExceptionDispatcher dispatcher{this};
    const std::vector<std::string>& missing_handlers() const {
        return dispatcher.missing_handlers;
    }

    PeRuntime();
    uint64_t alloc(uint64_t size, uint64_t align = 16);
    void free_mem(uint64_t addr);
    uint64_t alloc_bytes(const uint8_t* data, size_t size);
    uint64_t alloc_cstr(const std::string& s);
    // Register a host trampoline; re-registering the same name
    // replaces the implementation at the same address (mirrors
    // pe_runtime.PERuntime.register_host; register_import after
    // load depends on it).
    uint64_t register_host(const std::string& name, X86::HostFn fn);
    // Register/replace a host implementation for an imported
    // symbol (e.g. OpenCL cl* entry points from the emulated GPU
    // device below).  Works before load_pe (normal import
    // resolution) and after (patches the already-written IAT
    // slots for that name and clears its missing_imports
    // records).  Mirrors pe_runtime.PERuntime.register_import.
    void register_import(const std::string& name, X86::HostFn fn);
    // Trampoline address for a named import stub (mirrors the
    // Python tests' register_host(name, rt._stubs[name])); 0 when
    // the stub does not exist.  Allocation order matches Python:
    // kTrampBase + 0x10 per new name.
    uint64_t host_trampoline(const std::string& name);
    PeReport load_pe(const std::vector<uint8_t>& data,
                     std::optional<uint64_t> base = std::nullopt,
                     bool run_entry = true);
    std::optional<uint64_t> resolve_export(const std::string& name) const;
    uint64_t call_guest(uint64_t addr, const std::vector<uint64_t>& args,
                        uint64_t max_steps = 50000000);
    std::string cstr(uint64_t addr, size_t limit = 8192) const;
    std::string wcstr(uint64_t addr, size_t limit = 4096) const;
    std::string format_guest(const std::string& fmt, X86& cpu, int first);
    std::string format_guest_va(const std::string& fmt, uint64_t va_list);
    std::string format_guest_impl(
        const std::string& fmt,
        const std::function<uint64_t(int)>& arg, int first);
    void run_atexit();

  private:
    uint64_t heap_next_, tramp_next_;
    std::map<uint64_t, std::vector<uint64_t>> free_list_;
    std::map<uint64_t, uint64_t> alloc_sizes_;
    std::map<std::string, uint64_t> tramp_cache_;
    int depth_ = 0;
    uint32_t last_error_ = 0;
    std::map<uint64_t, uint64_t> tls_;
    uint64_t tls_template_block_ = 0;
    uint64_t tls_next_ = 0, tls_slots_ = 0;
    std::vector<uint64_t> atexit_;
    uint32_t rand_state_ = 1;
    uint64_t qpc_ = 0;
    std::map<std::string, X86::HostFn> stubs_;
    // Normal (non-delay) import slots written by load_pe, for
    // register_import IAT patching after load (Python patches
    // pe.imports only; delay imports are not re-patched there
    // either).  loaded_ mirrors `self.pe is not None`.
    struct ImportSlot {
        std::string dll, name;
        int ordinal = -1;
        uint64_t iat_addr = 0;
    };
    std::vector<ImportSlot> import_slots_;
    bool loaded_ = false;
    void setup_teb();
    void build_stubs();
    uint64_t import_stub(const std::string& dll, const std::string& name,
                         int ordinal);
    // ---- SEH / C++ exceptions (pe_runtime.py + seh.py) ----
    friend class seh::ExceptionDispatcher;
    // (signal, frame) of the handler currently being called, for
    // the host language handlers; mirrors _dispatch_current (set
    // before the handler call, cleared after, even when nested).
    seh::GuestExceptionSignal* dispatch_signal_ = nullptr;
    std::optional<seh::Frame> dispatch_frame_;
    // (object, throw_info, level) of catches currently executing
    std::vector<std::array<uint64_t, 3>> cxx_exception_stack_;
    std::vector<uint64_t> active_establishers_;
    uint64_t cxx_resume_addr_ = 0;
    uint64_t unhandled_filter_ = 0;
    std::map<uint64_t, std::string> init_thread_state_;
    seh::Context snapshot_context(std::optional<uint64_t> rip
                                  = std::nullopt) const;
    seh::GuestExceptionSignal trap_signal(const Trap& exc) const;
    seh::GuestExceptionSignal trap_signal(
        const GuestMemoryError& exc) const;
    // search (+unwind) for one call_guest segment
    seh::DispatchResult dispatch(seh::GuestExceptionSignal& signal,
                                 int level,
                                 const std::optional<seh::Context>&
                                     continuation);
    seh::DispatchResult run_unhandled_filter(
        seh::GuestExceptionSignal& signal, int level);
    bool apply_execute_target(seh::ExecuteHandlerSignal& target,
                              int level);
    void apply_target(const seh::ExecuteHandlerSignal& target);
    bool resume(seh::DispatchResult& result, int level);
    // call a filter/finally/catch/destructor funclet, recording the
    // parent establisher frame (seh.call_funclet)
    uint64_t call_funclet(uint64_t addr,
                          const std::vector<uint64_t>& args,
                          uint64_t establisher);
    uint64_t effective_establisher(uint64_t establisher) const;
    // host language handlers; return the disposition, or throw
    // ExecuteHandlerSignal when a handler block is chosen
    uint32_t c_specific_handler(X86& cpu);
    uint32_t cxx_frame_handler3(X86& cpu);
    uint32_t cxx_frame_handler4(X86& cpu);
    // exception-related import stubs (pe_runtime.py)
    std::pair<seh::Context, uint64_t> caller_context(X86& cpu);
    [[noreturn]] void raise_exception_stub(X86& cpu);
    [[noreturn]] void cxx_throw_exception_stub(X86& cpu);
    void rtl_capture_context(X86& cpu);
    uint64_t rtl_lookup_function_entry(X86& cpu);
    uint64_t rtl_virtual_unwind(X86& cpu);
    [[noreturn]] void rtl_unwind_ex(X86& cpu);
};

// ---- PF ABI (offsets identical to pf_abi.py / ae_minimal.h) ----
namespace pf {
constexpr int kInDataSize = 400, kOutDataSize = 408, kLayerDefSize = 120;
constexpr int kParamUOffset = 56, kParamDefSize = 176;
constexpr int kCmdAbout = 0, kCmdGlobalSetup = 1, kCmdGlobalSetdown = 3,
              kCmdParamsSetup = 4, kCmdSequenceSetup = 5,
              kCmdSequenceSetdown = 8, kCmdFrameSetup = 10,
              kCmdRender = 11, kCmdFrameSetdown = 12,
              kCmdSmartPreRender = 23, kCmdSmartRender = 24;
// GPU selectors (AE 16.0+), verified 2026-12-29 against the public
// after-effects-sys bindings, identical to pf_abi.py PF_CMD /
// ae_minimal.h: SMART_RENDER_GPU=31, GPU_DEVICE_SETUP=32,
// GPU_DEVICE_SETDOWN=33.  (Earlier revisions modelled 26/27/28,
// which are not the GPU selectors.)  The default host never
// sends them (what_gpu=NONE CPU fallback); they are sent only
// when the opt-in emulated OpenCL device below is offered:
// see NativeAeHost::gpu_fallback_report().
constexpr int kCmdSmartRenderGpu = 31, kCmdGpuDeviceSetup = 32,
              kCmdGpuDeviceSetdown = 33;
// PF_OutFlag2 bits (same verified source; FLOAT_COLOR_AWARE is
// 1<<12, not 1<<5).  Only bits this host acts on are named.
constexpr uint32_t kOutFlag2SupportsQueryDynamicFlags = 1u << 0;
constexpr uint32_t kOutFlag2SupportsSmartRender = 1u << 10;
constexpr uint32_t kOutFlag2FloatColorAware = 1u << 12;
constexpr uint32_t kOutFlag2SupportsGpuRenderF32 = 1u << 25;
constexpr uint32_t kOutFlag2SupportsThreadedRendering = 1u << 27;
constexpr uint32_t kOutFlag2SupportsDirectxRendering = 1u << 29;
// PF_RenderOutputFlags (PF_PreRenderOutput.flags, short at +34).
constexpr int kRenderOutputReturnsExtraPixels = 1;
constexpr int kRenderOutputGpuRenderPossible = 2;
// PF_GPU_Framework: what_gpu offered to the guest.  NONE by
// default; OPENCL only with the opt-in emulated device.  METAL /
// CUDA / DIRECTX offers are refused (their kernels do not cross
// an interceptable C import boundary here), never faked.
constexpr int kGpuFrameworkNone = 0, kGpuFrameworkOpenCl = 1,
              kGpuFrameworkMetal = 2, kGpuFrameworkCuda = 3,
              kGpuFrameworkDirectx = 4;
// Suite a GPU guest acquires for device/context/queue and GPU world
// data.  Served only when an emulated OpenCL device is offered;
// otherwise AcquireSuite fails and the request is recorded in
// missing_suites / gpu_suite_requests, never faked.
constexpr const char* kGpuDeviceSuiteName = "PF GPU Device Suite";
constexpr int kGpuDeviceSuiteVersion = 1;
// PF_GPUDeviceInfo offsets (pf_abi.py GPU_DEVICE_INFO, size 56):
// framework i32, compatibleB u8, then opaque framework handles.
constexpr int kGpuDeviceInfoSize = 56;
constexpr int kGpuInfoFramework = 0, kGpuInfoCompatible = 4,
              kGpuInfoPlatform = 8, kGpuInfoDevice = 16,
              kGpuInfoContext = 24, kGpuInfoQueue = 32;
// GPU world pixel format PF_PixelFormat_GPU_BGRA128 (float32 BGRA
// lanes); recorded when a guest passes it to CreateGPUWorld, not
// used to reject (pf_abi.py: FOURCC spelling unverified).
constexpr uint32_t kPixelFormatGpuBgra128 = 0x41444340u;
// Legacy / Premiere / custom-UI constants (slice A; provenance in
// pf_abi.py): appl_id 'FXTC'/'PrMr', SUPERVISE gating
// USER_CHANGED_PARAM, CustomEFlag EFFECT, PF_MAX_CHAN16=32768 and
// the PixelFormatSuite field order are documented; CUSTOM_UI /
// PUI / PF_Event / EO bits, Premiere FourCCs and the Drawbot
// suite are modelled clean-room values.  Host behaviour does not
// gate on a modelled bit where a documented signal exists.
constexpr uint32_t kApplIdAfterEffects = 0x46585443;  // 'FXTC'
constexpr uint32_t kApplIdPremiere = 0x50724D72;      // 'PrMr'
constexpr uint32_t kOutFlagPixIndependent = 1u << 12;
constexpr uint32_t kOutFlagDeepColorAware = 1u << 13;
constexpr uint32_t kOutFlagSendUpdateParamsUi = 1u << 7;
constexpr uint32_t kOutFlagCustomUi = 1u << 17;       // modelled
constexpr int kParamFlagSupervise = 1 << 0;
constexpr int kChangeFlagChangedValue = 1 << 0;       // modelled
constexpr int kPuiControl = 1 << 4, kPuiTopic = 1 << 5,
              kPuiDisabled = 1 << 6;                  // modelled
constexpr int kCustomEFlagComp = 1 << 0, kCustomEFlagLayer = 1 << 1,
              kCustomEFlagEffect = 1 << 2;
constexpr int kEventNone = 0, kEventNewContext = 1, kEventActivate = 2,
              kEventDraw = 3, kEventDoClick = 4, kEventDrag = 5,
              kEventAdjustCursor = 6;                 // modelled
constexpr int kEoHandledEvent = 1 << 0;               // modelled
constexpr int kMaxChan16 = 32768;
constexpr uint32_t kPixelFormatArgb8 = 0x41524742;    // 'ARGB'
constexpr uint32_t kPixelFormatBgra8 = 0x42475241;    // 'BGRA'
constexpr uint32_t kPixelFormatBgra16 = 0x42473631;   // modelled
constexpr uint32_t kPixelFormatBgra32 = 0x42473332;   // modelled
}  // namespace pf

// ---- Emulated OpenCL device (port of ../gpu_device.py) ----
// NOT a real GPU.  OpenCL is the only AE GPU framework whose
// kernel registration crosses a plain C import boundary with the
// kernel source text attached (clCreateProgramWithSource ->
// clBuildProgram -> clCreateKernel -> clSetKernelArg ->
// clEnqueueNDRangeKernel), so this device intercepts that
// registration, owns the buffers (cl_mem is an opaque token the
// guest must not dereference), and executes the documented
// OpenCL-C subset synchronously on the host CPU.  Kernels
// outside the subset fail clBuildProgram with a log naming the
// construct, so a conforming guest declines the device and
// renders on CPU instead of producing wrong pixels.  See
// editor/docs/AE_GPU_KERNEL_PATH.md for the subset boundary.
namespace cl {
// OpenCL error codes used here (public OpenCL specification).
constexpr int kSuccess = 0;
constexpr int kDeviceNotFound = -1;
constexpr int kOutOfResources = -5;
constexpr int kBuildProgramFailure = -11;
constexpr int kInvalidValue = -30;
constexpr int kInvalidDevice = -33;
constexpr int kInvalidContext = -34;
constexpr int kInvalidCommandQueue = -36;
constexpr int kInvalidMemObject = -38;
constexpr int kInvalidProgram = -44;
constexpr int kInvalidProgramExecutable = -45;
constexpr int kInvalidKernelName = -46;
constexpr int kInvalidKernel = -48;
constexpr int kInvalidArgIndex = -49;
constexpr int kInvalidArgValue = -50;
constexpr int kInvalidArgSize = -51;
constexpr int kInvalidKernelArgs = -52;
constexpr int kInvalidWorkDimension = -53;
constexpr int kInvalidGlobalWorkSize = -63;
}  // namespace cl

// Kernel source uses a construct outside the executed subset.
struct UnsupportedKernel : std::runtime_error {
    explicit UnsupportedKernel(const std::string& m)
        : std::runtime_error(m) {}
};
// Dispatch failed at run time (bounds, arg mismatch, caps).
struct KernelExecutionError : std::runtime_error {
    explicit KernelExecutionError(const std::string& m)
        : std::runtime_error(m) {}
};

struct GpuRegisteredKernel {
    struct Param {
        std::string type;
        bool ptr = false;
        std::string name;
    };
    std::string name;
    std::string source_sha256;
    size_t source_bytes = 0;
    std::vector<Param> params;
};
struct GpuDispatch {
    std::string kernel;
    std::vector<uint64_t> global_size, global_offset;
    std::optional<std::vector<uint64_t>> local_size;
    uint64_t work_items = 0;
    bool executed = false;
    std::optional<std::string> error;
};
struct EmulatedDeviceReport {
    std::string framework = "OPENCL";
    bool emulated = true;
    bool real_gpu = false;  // explicit: this is not GPU hardware
    bool imports_installed = false;
    std::vector<GpuRegisteredKernel> registered_kernels;
    std::vector<GpuDispatch> dispatches;
    std::vector<std::string> build_failures;
    size_t live_objects = 0;
};

class EmulatedOpenCLDevice
    : public std::enable_shared_from_this<EmulatedOpenCLDevice> {
  public:
    // Opaque guest-visible handle tokens (reserved range;
    // dereferencing one in the interpreter faults, exactly as
    // dereferencing a cl_mem would be invalid for a real guest).
    uint64_t platform = 0, device = 0, context = 0, queue = 0;
    std::vector<GpuRegisteredKernel> registered_kernels;
    std::vector<GpuDispatch> dispatches;
    std::vector<std::string> build_failures;
    bool imports_installed = false;

    EmulatedOpenCLDevice();
    virtual ~EmulatedOpenCLDevice();
    EmulatedOpenCLDevice(const EmulatedOpenCLDevice&) = delete;
    EmulatedOpenCLDevice& operator=(const EmulatedOpenCLDevice&) =
        delete;

    // Buffers.  create_buffer returns {token, cl code}.
    std::pair<uint64_t, int> create_buffer(
        uint64_t size, uint64_t flags = 0,
        const std::vector<uint8_t>* host_bytes = nullptr);
    // Host-side byte storage for a cl_mem token, or nullptr.
    std::vector<uint8_t>* buffer_data(uint64_t token);
    const std::vector<uint8_t>* buffer_data(uint64_t token) const;
    int release(uint64_t token);

    // Program / kernel registration intercept.
    std::pair<uint64_t, int> create_program(const std::string& source);
    // Virtual so tests can force a build failure (guest decline
    // path), mirroring the Python subclass in test_gpu_kernel.py.
    virtual int build_program(uint64_t token);
    std::string build_log(uint64_t token) const;
    std::pair<uint64_t, int> create_kernel(uint64_t program_token,
                                           const std::string& name);
    // raw: the bytes the guest pointed at (size bytes).
    int set_kernel_arg(uint64_t kernel_token, uint32_t index,
                       uint64_t size, const uint8_t* raw,
                       size_t raw_size);
    // Synchronous subset dispatch on the host CPU.  Throws
    // KernelExecutionError / UnsupportedKernel on execution
    // failure (the dispatch record is kept, executed=false);
    // validation failures return a cl code with no record.
    int enqueue_ndrange(
        uint64_t kernel_token,
        const std::vector<uint64_t>& global_size,
        const std::optional<std::vector<uint64_t>>& global_offset =
            std::nullopt,
        const std::optional<std::vector<uint64_t>>& local_size =
            std::nullopt);
    EmulatedDeviceReport report() const;
    // Register cl* imports on a PeRuntime (before or after load;
    // register_import patches the IAT either way).
    void install(PeRuntime& runtime);

  private:
    struct Impl;
    std::shared_ptr<Impl> impl_;
    uint64_t next_token_ = 0;
    uint64_t token();
};

struct GuestParam {
    std::string name;
    int param_type = 9, param_id = 0, flags = 0, ui_flags = 0;
    double value = 0, dephault = 0;
    // Extra components (patch 0042): POINT x/y in value/value2,
    // COLOR a,r,g,b (0..255) in value..value4. Defaults mirror in
    // dephault2..4 so the host UI can seed from the guest default.
    double value2 = 0, value3 = 0, value4 = 0;
    double dephault2 = 0, dephault3 = 0, dephault4 = 0;
    bool has_value = false;
    std::string names;        // popup choices
    std::string button_label; // BUTTON labelP text
    int num_choices = 0;
    double valid_min = 0, valid_max = 0, slider_min = 0, slider_max = 0;
    uint64_t addr = 0;
    std::string type_name() const;
};

struct PfOut {
    uint32_t my_version = 0, out_flags = 0, out_flags2 = 0;
    int num_params = 0, width = 0, height = 0;
    std::string return_msg;
};

// GPU contract state for both modes, mirroring
// native_host.NativeAEHost.gpu_fallback_report(): default NONE
// is the documented CPU fallback (no device offered, GPU
// selectors never sent, GPU suite not served); opt-in OPENCL
// offers the emulated device above (not a real GPU).
struct GpuFallbackReport {
    bool declared_gpu_render_f32 = false;
    bool declared_directx = false;
    std::string offered_framework = "NONE";
    bool gpu_setup_done = false;
    bool gpu_accepted = false;
    // GPU selectors actually sent (empty in NONE mode).
    std::vector<std::string> gpu_selectors_sent;
    int gpu_render_possible_claims = 0;
    std::vector<std::string> gpu_suite_requests;
    std::vector<uint32_t> gpu_world_pixel_formats;
    std::optional<EmulatedDeviceReport> emulated_device;
    // "cpu" or "gpu-emulated-opencl" (last smart render).
    std::string render_path = "cpu";
};
// One GPU world known to the host: guest world address ->
// device buffer token.  owned = created via CreateGPUWorld
// (guest may dispose); checkout worlds are host-owned.
struct GpuWorldRecord {
    uint64_t mem = 0;
    int width = 0, height = 0, rowbytes = 0;
    bool owned = false;
};

// register_ui record (PF_CustomUIInfo, modelled layout).
struct CustomUiRecord {
    int events = 0;
    int comp_ui_width = 0, comp_ui_height = 0, comp_ui_alignment = 0;
    int layer_ui_width = 0, layer_ui_height = 0, layer_ui_alignment = 0;
    int preview_ui_width = 0, preview_ui_height = 0,
        preview_ui_alignment = 0;
};
// One modelled-Drawbot PaintRect the guest actually painted.
struct SwatchRecord {
    int rect[4] = {0, 0, 0, 0};
    float color[4] = {0, 0, 0, 0};  // a,r,g,b
};
struct EventResult {
    bool sent = false, handled = false;
    std::vector<int> changed;
    std::vector<SwatchRecord> swatches;
};

class NativeAeHost {
  public:
    PeRuntime& rt;
    uint64_t effect_main;
    int width = 0, height = 0;
    std::vector<GuestParam> params;
    std::vector<std::string> call_log, missing_suites, suite_calls;
    // GPU contract state (see gpu_fallback_report()).  Default
    // gpu_framework "NONE": no device offered, declared
    // capability recorded from GLOBAL_SETUP flags2, per-frame
    // GPU_RENDER_POSSIBLE claims and GPU-suite requests recorded,
    // not honoured with a fake device.  Opt-in "OPENCL": the
    // emulated device is offered (GPU_DEVICE_SETUP/SETDOWN, GPU
    // suite served, SMART_RENDER_GPU routing).  "CUDA"/"METAL"/
    // "DIRECTX" offers throw std::invalid_argument in the
    // constructor: those kernels are not interceptable here.
    std::string gpu_framework = "NONE";
    std::shared_ptr<EmulatedOpenCLDevice> gpu_device;
    bool gpu_setup_done = false;
    bool gpu_accepted = false;
    uint64_t gpu_data = 0;
    std::map<uint64_t, GpuWorldRecord> gpu_worlds;
    std::vector<uint32_t> gpu_world_pixel_formats;
    std::string last_render_path = "cpu";
    bool gpu_declared_f32 = false;
    bool gpu_declared_directx = false;
    int gpu_render_possible_claims = 0;
    std::vector<std::string> gpu_suite_requests;
    // Last SMART_PRE_RENDER output, as read back (mirrors
    // native_host.py smart_pre_flags / smart_result_rect /
    // smart_max_result_rect).
    int smart_pre_flags = 0;
    int smart_result_rect[4] = {0, 0, 0, 0};
    int smart_max_result_rect[4] = {0, 0, 0, 0};
    GpuFallbackReport gpu_fallback_report() const;
    // Backwards-compatible name; the report covers both modes.
    GpuFallbackReport gpu_report() const {
        return gpu_fallback_report();
    }
    // Send PF_Cmd_GPU_DEVICE_SETUP offering the emulated device.
    // Acceptance is the guest setting SUPPORTS_GPU_RENDER_F32 in
    // out_flags2 again; a decline (flag clear, e.g. kernel build
    // failure) renders on CPU -- a normal outcome, not an error.
    // Throws std::runtime_error in NONE mode.
    GpuFallbackReport gpu_device_setup();
    // Send PF_Cmd_GPU_DEVICE_SETDOWN (input by value:
    // {gpu_data, what_gpu, device_index}).
    GpuFallbackReport gpu_device_setdown();
    std::vector<int> utils_calls;
    PfOut out;

    NativeAeHost(PeRuntime& runtime, uint64_t effect_main_addr,
                 const std::string& gpu_framework = "NONE",
                 std::shared_ptr<EmulatedOpenCLDevice> gpu_device =
                     nullptr);
    PfOut send(const std::string& cmd_name, uint64_t output_addr = 0,
               uint64_t extra = 0);
    std::string about();
    PfOut global_setup();
    const std::vector<GuestParam>& params_setup();
    void set_param(const std::string& name, double value);
    // Set parameter `index` (0 = input layer, ignored) from host
    // components: scalar in v[0], POINT in v[0..1], COLOR a,r,g,b
    // in v[0..3] as 0..1. Index-based so duplicate guest names and
    // animated host properties map unambiguously (patch 0042).
    void set_param_at(int index, const double v[4]);
    // Layer-local frame time for PF_InData.current_time (patch
    // 0042); time_scale stays 30, so current_time = seconds * 30.
    double time_seconds = 0;
    // float ARGB pixels in/out (width*height*4 floats).  Effects
    // that set PF_OutFlag2_SUPPORTS_SMART_RENDER (1<<10) in
    // GLOBAL_SETUP are driven through SMART_PRE_RENDER/SMART_RENDER
    // (measured with the real Flinch .aex); others use the legacy
    // FRAME_SETUP/RENDER/FRAME_SETDOWN sequence.
    std::vector<float> render(const std::vector<float>& pixels, int w, int h);
    std::vector<float> smart_render(const std::vector<float>& pixels,
                                    int w, int h);
    // 8bpc ARGB bytes in/out (width*height*4 bytes), same
    // SmartFX-vs-legacy dispatch as render().
    std::vector<uint8_t> render8(const std::vector<uint8_t>& pixels,
                                 int w, int h);
    std::vector<uint8_t> smart_render8(const std::vector<uint8_t>& pixels,
                                       int w, int h);
    // Host application identity: "AE" ('FXTC') or "Premiere"
    // ('PrMr'); set before global_setup().  Premiere never sends
    // SmartFX selectors; see premiere_render*.
    std::string appl = "AE";
    uint32_t global_out_flags = 0;
    std::vector<uint32_t> premiere_pixel_formats;
    std::string last_premiere_path;  // "bgra-direct"/"argb-converted"
    std::optional<CustomUiRecord> custom_ui;
    std::vector<SwatchRecord> swatches;
    // checkout_param (index,time,step,scale) asks; animated values
    // are not modelled, current value is always returned.
    std::vector<std::array<long long, 4>> checkout_times;
    void set_time_seconds(double seconds) { time_seconds = seconds; }
    // 16bpc ARGB (a,r,g,b) uint16 in 0..32768.  SmartFX guests
    // get bitdepth=16; non-DEEP guests get host 8bpc conversion.
    std::vector<uint16_t> render16(const std::vector<uint16_t>& pixels,
                                   int w, int h);
    std::vector<uint16_t> smart_render16(
        const std::vector<uint16_t>& pixels, int w, int h);
    // Premiere BGRA (b,g,r,a) in/out.  Registered format -> BGRA
    // worlds bottom-up (negative rowbytes); otherwise ARGB
    // conversion.  Throws unless appl=="Premiere".
    std::vector<uint8_t> premiere_render8(
        const std::vector<uint8_t>& pixels, int w, int h);
    std::vector<uint16_t> premiere_render16(
        const std::vector<uint16_t>& pixels, int w, int h);
    std::vector<float> premiere_render32(
        const std::vector<float>& pixels, int w, int h);
    // PF_Cmd_USER_CHANGED_PARAM for a supervised param (button).
    // Returns {sent, changed indices}; unsupervised is never sent.
    std::pair<bool, std::vector<int>> user_changed_param(int index);
    std::pair<bool, std::vector<int>> press_button(
        const std::string& name);
    std::vector<int> update_params_ui();
    // PF_Cmd_EVENT, gated on register_ui ECW registration.
    EventResult send_event(int e_type, int param_index = 0,
                           const int rect[4] = nullptr,
                           const int mouse[2] = nullptr);
    EventResult draw_custom_ui(int param_index = 0,
                               const int rect[4] = nullptr);
    uint32_t global_out_flags2 = 0;
    bool global_setup_done_ = false;
    void shutdown();

  private:
    uint64_t in_addr_, out_addr_, params_addr_, output_addr_, effect_ref_;
    uint64_t inter_addr_, utils_addr_, basic_suite_addr_;
    bool collecting_ = false;
    uint64_t global_data_ = 0, sequence_data_ = 0, frame_data_ = 0;
    std::map<uint64_t, std::pair<uint64_t, uint64_t>> handles_;
    std::map<std::pair<std::string, int>, uint64_t> suites_;
    // pending input layer for send()
    bool has_input_ = false;
    uint64_t in_data_ptr_ = 0;
    int in_w_ = 0, in_h_ = 0, in_rb_ = 0, in_flags_ = 0;

    // PF GPU Device Suite v1 handlers (registered only when an
    // emulated device is offered; order in register_suites).
    int64_t gpu_get_device_count(X86& c, bool& h);
    int64_t gpu_get_device_info(X86& c, bool& h);
    int64_t gpu_exclusive_access(X86& c, bool& h);
    int64_t gpu_alloc_device_memory(X86& c, bool& h);
    int64_t gpu_free_device_memory(X86& c, bool& h);
    int64_t gpu_purge_memory(X86& c, bool& h);
    int64_t gpu_alloc_host_memory(X86& c, bool& h);
    int64_t gpu_free_host_memory(X86& c, bool& h);
    int64_t gpu_create_world(X86& c, bool& h);
    int64_t gpu_dispose_world(X86& c, bool& h);
    int64_t gpu_world_data(X86& c, bool& h);
    int64_t gpu_world_size(X86& c, bool& h);
    int64_t gpu_world_device_index(X86& c, bool& h);
    uint64_t table(const std::vector<X86::HostFn>& entries,
                   const std::string& tag);
    X86::HostFn stub(const std::string& label, int64_t ret = 0);
    void build_callbacks();
    void register_suites();
    // Shared iterate implementation for the PF Iterate* suites and
    // the PF_UtilCallbacks iterate/iterate_origin entries.
    // arg_shift=1 for the origin variant (originP after areaP).
    int64_t iterate_impl(X86& c, bool& h, int pixel_size,
                         int arg_shift = 0);
    void refresh_in_data();
    void read_out_data();
    void materialise_params();
    std::vector<uint8_t> smart_render_raw(const uint8_t* data, size_t size,
                                          int w, int h, int px_size,
                                          int bitdepth, int world_flags);
    std::vector<uint8_t> legacy_render_raw(const uint8_t* data, size_t size,
                                           int w, int h, int px_size,
                                           int world_flags,
                                           bool bottom_up = false);
    std::vector<uint8_t> premiere_render_raw(const uint8_t* data,
                                             size_t size, int w, int h,
                                             int bitdepth);
    std::vector<int> readback_changed_params();
    std::map<uint64_t, uint64_t> draw_refs_, surfaces_;
    std::map<uint64_t, uint32_t> suite_world_formats_;
    GuestParam parse_param_def(uint64_t addr);
    void write_param_def(uint64_t addr, const GuestParam& p);
    void write_layer_def(uint64_t addr, uint64_t data, int w, int h,
                         int rowbytes, int flags);
};

}  // namespace hostemu
