// pe_pf.h -- C++ PE loader/runtime + PF (AE effect) host, port of
// ../pe_loader.py + ../pe_runtime.py + ../pf_abi.py + ../native_host.py.
//
// Entry point for the host app: AeNativePlugin (patch 0036) imports a
// plug-in file, calls load_pe(), resolves EffectMain, then drives the
// PF_Cmd lifecycle (about/global_setup/params_setup/render) exactly as
// the Python NativeAEHost does.  Unknown imports/suites are recorded in
// missing_imports/missing_suites, never faked.  No matchName catalog
// substitution anywhere: the guest binary itself executes.
#pragma once
#include "x86_64.h"
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace hostemu {

struct GuestExit : std::runtime_error {
    int code;
    explicit GuestExit(int c) : std::runtime_error("guest exit"), code(c) {}
};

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

    PeRuntime();
    uint64_t alloc(uint64_t size, uint64_t align = 16);
    void free_mem(uint64_t addr);
    uint64_t alloc_bytes(const uint8_t* data, size_t size);
    uint64_t alloc_cstr(const std::string& s);
    uint64_t register_host(const std::string& name, X86::HostFn fn);
    PeReport load_pe(const std::vector<uint8_t>& data,
                     std::optional<uint64_t> base = std::nullopt,
                     bool run_entry = true);
    std::optional<uint64_t> resolve_export(const std::string& name) const;
    uint64_t call_guest(uint64_t addr, const std::vector<uint64_t>& args,
                        uint64_t max_steps = 50000000);
    std::string cstr(uint64_t addr, size_t limit = 8192) const;
    std::string wcstr(uint64_t addr, size_t limit = 4096) const;
    std::string format_guest(const std::string& fmt, X86& cpu, int first);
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
    void setup_teb();
    void build_stubs();
    uint64_t import_stub(const std::string& dll, const std::string& name,
                         int ordinal);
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
// which are not the GPU selectors.)  This host never sends them:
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
// PF_GPU_Framework: what_gpu offered to the guest.  Always NONE.
constexpr int kGpuFrameworkNone = 0, kGpuFrameworkOpenCl = 1,
              kGpuFrameworkMetal = 2, kGpuFrameworkCuda = 3,
              kGpuFrameworkDirectx = 4;
// Suite a GPU guest acquires for device/context/queue and GPU world
// data.  Not served: AcquireSuite fails and the request is recorded
// in missing_suites / gpu_suite_requests, never faked.
constexpr const char* kGpuDeviceSuiteName = "PF GPU Device Suite";
constexpr int kGpuDeviceSuiteVersion = 1;
}  // namespace pf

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

// CPU-fallback contract state, mirroring
// native_host.NativeAEHost.gpu_fallback_report().
struct GpuFallbackReport {
    bool declared_gpu_render_f32 = false;
    bool declared_directx = false;
    std::string offered_framework = "NONE";
    std::vector<std::string> gpu_selectors_sent;  // always empty
    int gpu_render_possible_claims = 0;
    std::vector<std::string> gpu_suite_requests;
    std::string render_path = "cpu";
};

class NativeAeHost {
  public:
    PeRuntime& rt;
    uint64_t effect_main;
    int width = 0, height = 0;
    std::vector<GuestParam> params;
    std::vector<std::string> call_log, missing_suites, suite_calls;
    // GPU fallback contract state (see gpu_fallback_report()): this
    // host offers no GPU device, ever.  Declared capability is
    // recorded from GLOBAL_SETUP flags2; per-frame
    // GPU_RENDER_POSSIBLE claims and GPU-suite requests are
    // recorded, not honoured with a fake device.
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
    std::vector<int> utils_calls;
    PfOut out;

    NativeAeHost(PeRuntime& runtime, uint64_t effect_main_addr);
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
    uint32_t global_out_flags2 = 0;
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

    uint64_t table(const std::vector<X86::HostFn>& entries,
                   const std::string& tag);
    X86::HostFn stub(const std::string& label, int64_t ret = 0);
    void build_callbacks();
    void register_suites();
    void refresh_in_data();
    void read_out_data();
    void materialise_params();
    std::vector<uint8_t> smart_render_raw(const uint8_t* data, size_t size,
                                          int w, int h, int px_size,
                                          int bitdepth, int world_flags);
    std::vector<uint8_t> legacy_render_raw(const uint8_t* data, size_t size,
                                           int w, int h, int px_size,
                                           int world_flags);
    GuestParam parse_param_def(uint64_t addr);
    void write_param_def(uint64_t addr, const GuestParam& p);
    void write_layer_def(uint64_t addr, uint64_t data, int w, int h,
                         int rowbytes, int flags);
};

}  // namespace hostemu
