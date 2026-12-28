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
constexpr int kParamUOffset = 64, kParamDefSize = 184;
constexpr int kCmdAbout = 0, kCmdGlobalSetup = 1, kCmdGlobalSetdown = 3,
              kCmdParamsSetup = 4, kCmdSequenceSetup = 5,
              kCmdSequenceSetdown = 8, kCmdFrameSetup = 10,
              kCmdRender = 11, kCmdFrameSetdown = 12;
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

class NativeAeHost {
  public:
    PeRuntime& rt;
    uint64_t effect_main;
    int width = 0, height = 0;
    std::vector<GuestParam> params;
    std::vector<std::string> call_log, missing_suites, suite_calls;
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
    // float ARGB pixels in/out (width*height*4 floats)
    std::vector<float> render(const std::vector<float>& pixels, int w, int h);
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
    GuestParam parse_param_def(uint64_t addr);
    void write_param_def(uint64_t addr, const GuestParam& p);
    void write_layer_def(uint64_t addr, uint64_t data, int w, int h,
                         int rowbytes, int flags);
};

}  // namespace hostemu
