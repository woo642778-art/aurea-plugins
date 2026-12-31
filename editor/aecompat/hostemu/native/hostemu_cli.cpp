// hostemu_cli -- golden-test / benchmark driver for the native port.
//   hostemu_cli case        : read case protocol on stdin (see golden_test.py)
//   hostemu_cli pe <file> <w> <h> <gain> <invert> <channels>
//                  [load_base_hex|-] [gpu_framework] [fail-build]
//                           : load PE, drive PF lifecycle, render w*h
//                             float pixels, print JSON report + timing.
//                             gpu_framework defaults to NONE (CPU
//                             fallback); OPENCL offers the emulated
//                             OpenCL device (not a real GPU);
//                             fail-build forces clBuildProgram
//                             failure (guest decline path).
//   hostemu_cli legacy <file>
//                           : slice-A sequence on legacy_sample.aex
//                             (legacy 8/16, time, swatch, button,
//                             Premiere BGRA) as JSON; parity-checked
//                             against Python in test_legacy_paths.py
//   hostemu_cli gpu-selftest: emulated OpenCL device executor
//                             checks (mirrors test_gpu_kernel.py
//                             TestKernelExecutor), JSON result
//   hostemu_cli call <file> <export[:arg]>...   (SEH golden driver:
//     load PE, call each export in order, JSON results; an unhandled
//     guest exception is reported as {"unhandled":"<code hex>"})
//   hostemu_cli image      : synthetic-image SEH driver on stdin
//     (IMAGE/TRAMP/PDATA/VEC/VECREMOVE/FILTER/CALL/CELL lines; see
//     golden_test.py TestSehSynthetic)
#include "pe_pf.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <set>

using namespace hostemu;
namespace {
std::vector<uint8_t> unhex(const std::string& s) {
    std::vector<uint8_t> v;
    for (size_t i = 0; i + 1 < s.size(); i += 2)
        v.push_back((uint8_t)std::stoul(s.substr(i, 2), nullptr, 16));
    return v;
}
std::string hexs(const uint8_t* p, size_t n) {
    std::string s;
    char buf[3];
    for (size_t i = 0; i < n; ++i) {
        snprintf(buf, sizeof(buf), "%02x", p[i]);
        s += buf;
    }
    return s;
}
std::string json_escape(const std::string& s) {
    std::string out;
    for (char c : s) {
        if (c == '"' || c == '\\') { out += '\\'; out += c; }
        else if ((unsigned char)c < 0x20) {
            char buf[8];
            snprintf(buf, sizeof(buf), "\\u%04x", (unsigned char)c);
            out += buf;
        } else out += c;
    }
    return out;
}
void print_string_list(const std::vector<std::string>& v) {
    printf("[");
    for (size_t i = 0; i < v.size(); ++i)
        printf("%s\"%s\"", i ? "," : "", json_escape(v[i]).c_str());
    printf("]");
}
// Forces clBuildProgram failure so the guest declines the
// emulated device and renders on CPU (decline path; mirrors the
// FailingDevice subclass in test_gpu_kernel.py).
struct FailingDevice : EmulatedOpenCLDevice {
    int build_program(uint64_t) override {
        build_failures.push_back("forced failure (test)");
        return cl::kBuildProgramFailure;
    }
};
int run_case() {
    X86 cpu;
    const uint64_t kHalt = 0x7F3000000000ull;
    cpu.map_region(kHalt, 0x10, "rx");
    std::string line, name;
    std::vector<std::pair<uint64_t, int>> dumps;
    uint64_t max_steps = 1000000;
    bool ran = false;
    std::string error;
    auto do_run = [&]() {
        // sentinel return address on stack
        cpu.reg[4] -= 8;
        cpu.write_raw_int(cpu.reg[4], kHalt, 8);
        try {
            cpu.run_until(kHalt, max_steps);
        } catch (const UnsupportedOpcode& e) {
            char buf[128];
            snprintf(buf, sizeof(buf), "unsupported:%02x@%llx:%s", e.byte,
                     (unsigned long long)e.rip, e.detail.c_str());
            error = buf;
        } catch (const Trap& e) {
            error = "trap:" + e.kind;
        } catch (const GuestMemoryError& e) {
            char buf[64];
            snprintf(buf, sizeof(buf), "mem:%llx", (unsigned long long)e.va);
            error = buf;
        }
        ran = true;
    };
    while (std::getline(std::cin, line)) {
        std::istringstream iss(line);
        std::string cmd;
        iss >> cmd;
        if (cmd == "CASE") iss >> name;
        else if (cmd == "CODE") {
            std::string h; iss >> h;
            auto code = unhex(h);
            cpu.load(code.data(), code.size(), 0x10000);
        } else if (cmd == "REG") {
            int i; std::string v; iss >> i >> v;
            cpu.reg[i] = std::stoull(v, nullptr, 16);
        } else if (cmd == "YMM") {
            int i; std::string h; iss >> i >> h;
            auto b = unhex(h);
            std::memcpy(cpu.ymm[i].w, b.data(), std::min<size_t>(b.size(), 32));
        } else if (cmd == "ZMM") {
            int i; std::string h; iss >> i >> h;
            auto b = unhex(h);
            std::memcpy(cpu.zmm[i].w, b.data(), std::min<size_t>(b.size(), 64));
            if (i < 16) cpu.sync_zmm_out();
        } else if (cmd == "K") {
            int i; std::string v; iss >> i >> v;
            cpu.k[i] = std::stoull(v, nullptr, 16);
        } else if (cmd == "MEM") {
            std::string a, h; iss >> a >> h;
            uint64_t addr = std::stoull(a, nullptr, 16);
            auto b = unhex(h);
            if (!cpu.is_mapped(addr, b.size()))
                cpu.map_region(addr, b.size(), "rwx");
            cpu.write_raw(addr, b.data(), b.size());
        } else if (cmd == "FLAGS") {
            std::string f; iss >> f;
            cpu.cf = f[0] == '1'; cpu.pf = f[1] == '1'; cpu.af = f[2] == '1';
            cpu.zf = f[3] == '1'; cpu.sf = f[4] == '1'; cpu.of = f[5] == '1';
            cpu.df = f[6] == '1';
        } else if (cmd == "FSBASE") {
            std::string v; iss >> v;
            cpu.fs_base = cpu.gs_base = std::stoull(v, nullptr, 16);
        } else if (cmd == "MAXSTEPS") {
            iss >> max_steps;
        } else if (cmd == "DUMP") {
            std::string a; int n; iss >> a >> n;
            dumps.push_back({std::stoull(a, nullptr, 16), n});
        } else if (cmd == "RUN") {
            do_run();
        }
    }
    if (!ran) do_run();
    cpu.sync_zmm_in();  // low 256 of zmm0-15 reflects final ymm state
    printf("{\"name\":\"%s\",\"error\":\"%s\",\"executed\":%llu,\"regs\":[",
           name.c_str(), error.c_str(), (unsigned long long)cpu.executed);
    for (int i = 0; i < 16; ++i)
        printf("%s\"%llx\"", i ? "," : "", (unsigned long long)cpu.reg[i]);
    printf("],\"rip\":\"%llx\",\"flags\":\"%d%d%d%d%d%d%d\",\"ymm\":[",
           (unsigned long long)cpu.rip, cpu.cf, cpu.pf, cpu.af, cpu.zf,
           cpu.sf, cpu.of, cpu.df);
    for (int i = 0; i < 16; ++i) {
        printf("%s\"%s\"", i ? "," : "",
               hexs((const uint8_t*)cpu.ymm[i].w, 32).c_str());
    }
    printf("],\"st\":[");
    for (size_t i = 0; i < cpu.st.size(); ++i) {
        uint64_t b;
        double d = cpu.st[i];
        std::memcpy(&b, &d, 8);
        printf("%s\"%llx\"", i ? "," : "", (unsigned long long)b);
    }
    printf("],\"zmm\":[");
    for (int i = 0; i < 32; ++i) {
        printf("%s\"%s\"", i ? "," : "",
               hexs((const uint8_t*)cpu.zmm[i].w, 64).c_str());
    }
    printf("],\"k\":[");
    for (int i = 0; i < 8; ++i)
        printf("%s\"%llx\"", i ? "," : "", (unsigned long long)cpu.k[i]);
    printf("],\"dumps\":[");
    for (size_t i = 0; i < dumps.size(); ++i) {
        std::string h;
        try {
            auto b = cpu.read(dumps[i].first, dumps[i].second);
            h = hexs(b.data(), b.size());
        } catch (...) { h = "ERR"; }
        printf("%s\"%s\"", i ? "," : "", h.c_str());
    }
    printf("]}\n");
    return 0;
}
int run_pe(int argc, char** argv) {
    // pe <file> <w> <h> <gain> <invert> <channels>
    //    [load_base_hex|-] [gpu_framework] [fail-build] [8bpc]
    // 8bpc renders through render8 with a gradient+checker ARGB
    // input (for 8-bit-only guests such as MSX1PaletteQuantizer);
    // pixels_hex then holds raw ARGB bytes instead of float32.
    std::ifstream f(argv[2], std::ios::binary);
    std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),
                              std::istreambuf_iterator<char>());
    int w = atoi(argv[3]), h = atoi(argv[4]);
    double gain = atof(argv[5]);
    int invert = atoi(argv[6]), channels = atoi(argv[7]);
    PeRuntime rt;
    std::optional<uint64_t> base;
    if (argc > 8 && std::string(argv[8]) != "-")
        base = std::stoull(argv[8], nullptr, 16);
    std::string gpu_framework = argc > 9 ? argv[9] : "NONE";
    bool fail_build = argc > 10 && std::string(argv[10]) == "fail-build";
    bool bpc8 = argc > 11 && std::string(argv[11]) == "8bpc";
    auto t0 = std::chrono::steady_clock::now();
    PeReport rep = rt.load_pe(data, base);
    auto em = rt.resolve_export("EffectMain");
    if (!em) { printf("{\"error\":\"no EffectMain\"}\n"); return 1; }
    std::shared_ptr<EmulatedOpenCLDevice> device;
    if (fail_build) device = std::make_shared<FailingDevice>();
    NativeAeHost host(rt, *em, gpu_framework, device);
    std::string about = host.about();
    PfOut gs = host.global_setup();
    auto params = host.params_setup(); 
    host.send("SEQUENCE_SETUP");
    // Sample-plugin parameters; absent on other guests (e.g. the
    // real Flinch .aex), which then render at their defaults.
    for (auto& nv : {std::pair<const char*, double>{"Gain", gain},
                     {"Invert", (double)invert},
                     {"Channels", (double)channels}}) {
        try { host.set_param(nv.first, nv.second); } catch (...) {}
    }
    std::vector<float> pixels(w * h * 4);
    for (int i = 0; i < w * h; ++i) {
        pixels[i * 4 + 0] = 1.0f;
        pixels[i * 4 + 1] = (i % 251) / 251.0f;
        pixels[i * 4 + 2] = (i % 241) / 241.0f;
        pixels[i * 4 + 3] = (i % 239) / 239.0f;
    }
    uint64_t exec_before = rt.cpu.executed;
    auto t1 = std::chrono::steady_clock::now();
    std::vector<uint8_t> out8;
    std::vector<float> out;
    if (bpc8) {
        std::vector<uint8_t> in8(w * h * 4);
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                int i = (y * w + x) * 4;
                int checker = ((x / 8) + (y / 8)) % 2;
                in8[i + 0] = 255;
                in8[i + 1] = w > 1 ? x * 255 / (w - 1) : 0;
                in8[i + 2] = h > 1 ? y * 255 / (h - 1) : 0;
                in8[i + 3] = checker * 191 + 25;
            }
        out8 = host.render8(in8, w, h);
        out.assign(out8.begin(), out8.end());
    } else {
        out = host.render(pixels, w, h);
    }
    auto t2 = std::chrono::steady_clock::now();
    double render_s = std::chrono::duration<double>(t2 - t1).count();
    double total_s = std::chrono::duration<double>(t2 - t0).count();
    double checksum = 0;
    for (float v : out) checksum += v;
    printf("{\"about\":\"%s\",\"my_version\":%u,\"params\":[",
           json_escape(about).c_str(), gs.my_version);
    for (size_t i = 0; i < params.size(); ++i)
        printf("%s{\"name\":\"%s\",\"type\":\"%s\",\"value\":%g,\"names\":\"%s\"}",
               i ? "," : "", json_escape(params[i].name).c_str(),
               params[i].type_name().c_str(), params[i].value,
               json_escape(params[i].names).c_str());
    printf("],\"imports\":%d,\"missing_imports\":%zu,\"missing_suites\":%zu,"
           "\"executed_total\":%llu,\"executed_render\":%llu,"
           "\"render_s\":%.6f,\"total_s\":%.6f,\"checksum\":%.9g,"
           "\"first\":[%g,%g,%g,%g],\"import_calls\":[",
           rep.imports, rt.missing_imports.size(), host.missing_suites.size(),
           (unsigned long long)rt.cpu.executed,
           (unsigned long long)(rt.cpu.executed - exec_before), render_s,
           total_s, checksum, out[0], out[1], out[2], out[3]);
    std::set<std::string> called(rt.import_calls.begin(), rt.import_calls.end());
    bool first = true;
    for (auto& c : called) {
        printf("%s\"%s\"", first ? "" : ",", c.c_str());
        first = false;
    }
    // GPU contract report (pre-shutdown: accepted/setup state),
    // then shutdown so setdown + live-object count are visible.
    GpuFallbackReport gpu = host.gpu_fallback_report();
    host.shutdown();
    GpuFallbackReport gpu_after = host.gpu_fallback_report();
    printf("],\"gpu_framework\":\"%s\",\"render_path\":\"%s\","
           "\"gpu_accepted\":%s,\"gpu_setup_done\":%s,"
           "\"gpu_render_possible_claims\":%d,"
           "\"gpu_selectors_sent\":",
           gpu.offered_framework.c_str(), gpu.render_path.c_str(),
           gpu.gpu_accepted ? "true" : "false",
           gpu.gpu_setup_done ? "true" : "false",
           gpu.gpu_render_possible_claims);
    print_string_list(gpu.gpu_selectors_sent);
    printf(",\"gpu_suite_requests\":");
    print_string_list(gpu.gpu_suite_requests);
    printf(",\"call_log\":");
    print_string_list(host.call_log);
    printf(",\"missing_import_names\":");
    print_string_list(rt.missing_imports);
    printf(",\"missing_suite_names\":");
    print_string_list(host.missing_suites);
    printf(",\"pixels_hex\":\"%s\"",
           bpc8 ? hexs(out8.data(), out8.size()).c_str()
                : hexs((const uint8_t*)out.data(), out.size() * 4).c_str());
    if (gpu.emulated_device) {
        const EmulatedDeviceReport& dev = *gpu.emulated_device;
        printf(",\"emulated_device\":{\"framework\":\"%s\","
               "\"emulated\":%s,\"real_gpu\":%s,"
               "\"imports_installed\":%s,\"registered_kernels\":[",
               dev.framework.c_str(), dev.emulated ? "true" : "false",
               dev.real_gpu ? "true" : "false",
               dev.imports_installed ? "true" : "false");
        for (size_t i = 0; i < dev.registered_kernels.size(); ++i) {
            const auto& k = dev.registered_kernels[i];
            printf("%s{\"name\":\"%s\",\"source_sha256\":\"%s\","
                   "\"source_bytes\":%zu,\"params\":[",
                   i ? "," : "", json_escape(k.name).c_str(),
                   k.source_sha256.c_str(), k.source_bytes);
            for (size_t j = 0; j < k.params.size(); ++j)
                printf("%s[\"%s\",%s,\"%s\"]", j ? "," : "",
                       json_escape(k.params[j].type).c_str(),
                       k.params[j].ptr ? "true" : "false",
                       json_escape(k.params[j].name).c_str());
            printf("]}");
        }
        printf("],\"dispatches\":[");
        for (size_t i = 0; i < dev.dispatches.size(); ++i) {
            const auto& d = dev.dispatches[i];
            printf("%s{\"kernel\":\"%s\",\"global_size\":[",
                   i ? "," : "", json_escape(d.kernel).c_str());
            for (size_t j = 0; j < d.global_size.size(); ++j)
                printf("%s%llu", j ? "," : "",
                       (unsigned long long)d.global_size[j]);
            printf("],\"work_items\":%llu,\"executed\":%s,\"error\":",
                   (unsigned long long)d.work_items,
                   d.executed ? "true" : "false");
            if (d.error)
                printf("\"%s\"", json_escape(*d.error).c_str());
            else
                printf("null");
            printf("}");
        }
        printf("],\"build_failures\":");
        print_string_list(dev.build_failures);
        printf(",\"live_objects\":%zu,\"live_objects_after_shutdown\":%zu}",
               dev.live_objects,
               gpu_after.emulated_device
                   ? gpu_after.emulated_device->live_objects
                   : 0);
    } else {
        printf(",\"emulated_device\":null");
    }
    printf("}\n");
    return 0;
}

int run_gpu_selftest() {
    // Emulated OpenCL device executor checks, mirroring
    // test_gpu_kernel.py TestKernelExecutor (same kernels and
    // expected values) against the C++ device directly.
    std::vector<std::string> failures;
    int passed = 0;
    auto check = [&](const char* name, bool ok) {
        if (ok) ++passed;
        else failures.push_back(name);
    };
    auto run_kernel = [](const std::string& source,
                         const std::string& name,
                         std::vector<std::vector<uint8_t>>& buffers,
                         const std::vector<std::pair<std::string, double>>&
                             scalars,
                         const std::vector<uint64_t>& global_size,
                         EmulatedOpenCLDevice& dev) {
        auto [prog, code] = dev.create_program(source);
        if (code != 0 || dev.build_program(prog) != 0) return false;
        auto [kernel, kcode] = dev.create_kernel(prog, name);
        if (kcode != 0) return false;
        int index = 0;
        std::vector<uint64_t> toks;
        for (auto& buf : buffers) {
            auto [tok, bcode] = dev.create_buffer(buf.size(), 0, &buf);
            if (bcode != 0) return false;
            if (dev.set_kernel_arg(kernel, index++, 8,
                                   (const uint8_t*)&tok, 8) != 0)
                return false;
            toks.push_back(tok);
        }
        for (const auto& [kind, value] : scalars) {
            if (kind == "float") {
                float f = (float)value;
                if (dev.set_kernel_arg(kernel, index++, 4,
                                       (const uint8_t*)&f, 4) != 0)
                    return false;
            } else {
                int32_t v = (int32_t)value;
                if (dev.set_kernel_arg(kernel, index++, 4,
                                       (const uint8_t*)&v, 4) != 0)
                    return false;
            }
        }
        if (dev.enqueue_ndrange(kernel, global_size) != 0) return false;
        for (size_t i = 0; i < buffers.size(); ++i)
            buffers[i] = *dev.buffer_data(toks[i]);
        return true;
    };
    auto floats = [](const std::vector<uint8_t>& bytes) {
        std::vector<float> out(bytes.size() / 4);
        std::memcpy(out.data(), bytes.data(), bytes.size());
        return out;
    };
    auto bytes_of = [](const std::vector<float>& v) {
        std::vector<uint8_t> out(v.size() * 4);
        std::memcpy(out.data(), v.data(), out.size());
        return out;
    };
    auto near = [](float a, double b) {
        return std::fabs(a - b) < 1e-6;
    };
    {  // invert_gain 2-D
        EmulatedOpenCLDevice dev;
        std::vector<std::vector<uint8_t>> bufs = {
            bytes_of({0.1f, 0.2f, 0.3f, 1.0f, 0.5f, 0.5f, 0.5f, 0.25f}),
            std::vector<uint8_t>(32, 0)};
        bool ok = run_kernel(
            "__kernel void k(__global const float4 *s,"
            " __global float4 *d, int w, float g) {"
            " int i = get_global_id(1) * w + get_global_id(0);"
            " float4 p = s[i];"
            " d[i] = (float4)((1.0f-p.x)*g, (1.0f-p.y)*g,"
            "                 (1.0f-p.z)*g, p.w); }",
            "k", bufs, {{"int", 2}, {"float", 2.0}}, {2, 1}, dev);
        auto out = floats(bufs[1]);
        check("invert_gain_2d",
              ok && near(out[0], 1.8) && near(out[3], 1.0) &&
                  near(out[4], 1.0) && near(out[7], 0.25));
    }
    {  // loop / clamp guard / #define blur
        EmulatedOpenCLDevice dev;
        std::vector<std::vector<uint8_t>> bufs = {
            bytes_of({0, 0, 0, 1, 0.3f, 0.3f, 0.3f, 1, 0.6f, 0.6f,
                      0.6f, 1, 0.9f, 0.9f, 0.9f, 1}),
            std::vector<uint8_t>(64, 0)};
        bool ok = run_kernel(
            "#define TAPS 3\n"
            "__kernel void blur(__global const float4 *s,"
            " __global float4 *d, int w) {"
            " int x = get_global_id(0);"
            " if (x >= w) return;"
            " float4 acc = (float4)(0.0f);"
            " for (int t = -1; t < TAPS - 1; t++) {"
            "   int cx = min(max(x + t, 0), w - 1);"
            "   acc += s[cx];"
            " }"
            " d[x] = acc / 3.0f; }",
            "blur", bufs, {{"int", 4}}, {4}, dev);
        auto out = floats(bufs[1]);
        check("loop_clamp_guard_define",
              ok && near(out[0], 0.1) && near(out[4], 0.3) &&
                  near(out[12], 0.8) && near(out[3], 1.0));
    }
    {  // swizzle / ternary / int division
        EmulatedOpenCLDevice dev;
        std::vector<std::vector<uint8_t>> bufs = {
            bytes_of({0.2f, 0.4f, 0.6f, 1.0f}),
            std::vector<uint8_t>(16, 0)};
        bool ok = run_kernel(
            "__kernel void k(__global const float4 *s,"
            " __global float4 *d) {"
            " float4 p = s[0];"
            " float m = p.x > p.z ? p.x : p.z;"
            " int q = -7 / 2;"
            " d[0] = (float4)(p.z, p.y, p.x, m + (float)q * 0.0f); }",
            "k", bufs, {}, {1}, dev);
        auto out = floats(bufs[1]);
        check("swizzle_ternary_int_division",
              ok && near(out[0], 0.6) && near(out[1], 0.4) &&
                  near(out[2], 0.2) && near(out[3], 0.6));
    }
    {  // unsupported constructs fail the build, with a log
        const std::pair<const char*, const char*> cases[] = {
            {"barrier", "__kernel void k(__global float4 *a)"
                        " { barrier(0); }"},
            {"local", "__kernel void k(__local float4 *a) { }"},
            {"image", "__kernel void k(__read_only image2d_t im)"
                      " { }"},
            {"helper", "float h(float x) { return x; }"
                       "__kernel void k(__global float4 *a)"
                       " { a[0] = (float4)(h(1.0f)); }"},
            {"double", "__kernel void k(__global float4 *a)"
                       " { double x = 1.0; }"},
            {"atomic", "__kernel void k(__global int *a)"
                       " { atomic_add(a, 1); }"},
        };
        for (const auto& [label, source] : cases) {
            EmulatedOpenCLDevice dev;
            auto [prog, code] = dev.create_program(source);
            bool ok = code == 0 &&
                      dev.build_program(prog) ==
                          cl::kBuildProgramFailure &&
                      dev.build_log(prog).find(
                          "outside executed subset") !=
                          std::string::npos &&
                      dev.build_failures.size() == 1;
            check((std::string("unsupported_") + label).c_str(), ok);
        }
    }
    {  // out-of-bounds dispatch raises and is recorded
        EmulatedOpenCLDevice dev;
        auto [prog, code] = dev.create_program(
            "__kernel void k(__global float4 *a)"
            " { a[get_global_id(0) + 10] = (float4)(1.0f); }");
        bool ok = code == 0 && dev.build_program(prog) == 0;
        auto [kernel, kcode] = dev.create_kernel(prog, "k");
        auto [tok, bcode] = dev.create_buffer(16);
        ok = ok && kcode == 0 && bcode == 0 &&
             dev.set_kernel_arg(kernel, 0, 8, (const uint8_t*)&tok,
                                8) == 0;
        bool threw = false;
        try {
            dev.enqueue_ndrange(kernel, {1});
        } catch (const KernelExecutionError&) {
            threw = true;
        }
        ok = ok && threw && !dev.dispatches.empty() &&
             !dev.dispatches.back().executed &&
             dev.dispatches.back().error &&
             dev.dispatches.back().error->find("out of bounds") !=
                 std::string::npos;
        check("out_of_bounds_dispatch", ok);
    }
    {  // argument validation codes
        EmulatedOpenCLDevice dev;
        auto [prog, code] = dev.create_program(
            "__kernel void k(__global float4 *a, float g) { }");
        bool ok = code == 0 && dev.build_program(prog) == 0;
        auto [kernel, kcode] = dev.create_kernel(prog, "k");
        ok = ok && kcode == 0;
        auto [bad_tok, bad_code] = dev.create_kernel(prog, "nope");
        (void)bad_tok;
        uint8_t raw8[8] = {};
        uint64_t bad_mem = 0x1234;
        ok = ok && bad_code == cl::kInvalidKernelName &&
             dev.set_kernel_arg(kernel, 5, 8, raw8, 8) ==
                 cl::kInvalidArgIndex &&
             dev.set_kernel_arg(kernel, 1, 8, raw8, 8) ==
                 cl::kInvalidArgSize &&
             dev.set_kernel_arg(kernel, 0, 8,
                                (const uint8_t*)&bad_mem, 8) ==
                 cl::kInvalidMemObject &&
             dev.enqueue_ndrange(kernel, {1}) ==
                 cl::kInvalidKernelArgs;
        check("arg_validation_codes", ok);
    }
    printf("{\"passed\":%d,\"failed\":", passed);
    print_string_list(failures);
    printf("}\n");
    return failures.empty() ? 0 : 1;
}

int run_call(int argc, char** argv) {
    // call <file> <export[:arg]>...
    std::ifstream f(argv[2], std::ios::binary);
    std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),
                              std::istreambuf_iterator<char>());
    PeRuntime rt;
    PeReport rep = rt.load_pe(data);
    printf("{\"exception_entries\":%d,\"missing_imports\":%zu,"
           "\"results\":[",
           rep.exception_entries, rt.missing_imports.size());
    for (int i = 3; i < argc; ++i) {
        std::string spec = argv[i];
        std::string name = spec;
        std::vector<uint64_t> args;
        size_t colon = spec.find(':');
        if (colon != std::string::npos) {
            name = spec.substr(0, colon);
            args.push_back(
                (uint64_t)std::stoll(spec.substr(colon + 1)));
        }
        if (i > 3) printf(",");
        auto addr = rt.resolve_export(name);
        if (!addr) {
            printf("{\"name\":\"%s\",\"error\":\"no export\"}",
                   name.c_str());
            continue;
        }
        try {
            uint64_t result = rt.call_guest(*addr, args) & 0xFFFFFFFFull;
            printf("{\"name\":\"%s\",\"result\":%llu}", name.c_str(),
                   (unsigned long long)result);
        } catch (const seh::UnhandledGuestException& e) {
            printf("{\"name\":\"%s\",\"unhandled\":\"%08x\"}",
                   name.c_str(), e.code);
        }
    }
    printf("],\"missing_handlers\":%zu,\"dispatch_log\":[",
           rt.missing_handlers().size());
    bool first = true;
    for (auto& e : rt.dispatcher.dispatch_log) {
        printf("%s{\"code\":\"%08x\",\"kind\":\"%s\"}", first ? "" : ",",
               e.code, e.kind.c_str());
        first = false;
    }
    printf("]}\n");
    return 0;
}

int run_image() {
    PeRuntime rt;
    std::string line;
    std::vector<std::string> results, cells;
    while (std::getline(std::cin, line)) {
        std::istringstream iss(line);
        std::string cmd;
        iss >> cmd;
        if (cmd == "IMAGE") {
            std::string base_s, h;
            iss >> base_s >> h;
            uint64_t base = std::stoull(base_s, nullptr, 16);
            auto bytes = unhex(h);
            rt.load_base = base;
            rt.cpu.map_region(base, bytes.data(), bytes.size(), "rwx");
        } else if (cmd == "TRAMP") {
            std::string name;
            iss >> name;
            rt.host_trampoline(name);
        } else if (cmd == "PDATA") {
            std::string b, e, u;
            iss >> b >> e >> u;
            seh::RuntimeFunction fn;
            fn.begin_rva = (uint32_t)std::stoul(b, nullptr, 16);
            fn.end_rva = (uint32_t)std::stoul(e, nullptr, 16);
            fn.unwind_rva = (uint32_t)std::stoul(u, nullptr, 16);
            rt.dispatcher.functions.push_back(fn);
        } else if (cmd == "VEC") {
            int first, cont;
            std::string addr_s;
            iss >> first >> addr_s >> cont;
            rt.dispatcher.add_vectored_handler(
                first, std::stoull(addr_s, nullptr, 16), cont != 0);
        } else if (cmd == "VECREMOVE") {
            std::string handle_s;
            int cont;
            iss >> handle_s >> cont;
            rt.dispatcher.remove_vectored_handler(
                std::stoull(handle_s, nullptr, 16), cont != 0);
        } else if (cmd == "FILTER") {
            std::string addr_s;
            iss >> addr_s;
            // SetUnhandledExceptionFilter through the stub trampoline
            uint64_t tramp = rt.host_trampoline(
                "SetUnhandledExceptionFilter");
            rt.call_guest(tramp, {std::stoull(addr_s, nullptr, 16)});
        } else if (cmd == "CALL") {
            std::string addr_s;
            iss >> addr_s;
            uint64_t addr = std::stoull(addr_s, nullptr, 16);
            char buf[128];
            try {
                uint64_t result = rt.call_guest(addr, {}) & 0xFFFFFFFFull;
                snprintf(buf, sizeof(buf), "{\"result\":%llu}",
                         (unsigned long long)result);
            } catch (const seh::UnhandledGuestException& e) {
                snprintf(buf, sizeof(buf), "{\"unhandled\":\"%08x\"}",
                         e.code);
            } catch (const std::exception& e) {
                snprintf(buf, sizeof(buf), "{\"error\":\"%s\"}", e.what());
            }
            results.push_back(buf);
        } else if (cmd == "CELL") {
            std::string addr_s;
            iss >> addr_s;
            uint64_t addr = std::stoull(addr_s, nullptr, 16);
            char buf[64];
            try {
                int64_t v = (int64_t)rt.cpu.read_int(addr, 8);
                snprintf(buf, sizeof(buf), "%lld", (long long)v);
            } catch (...) {
                snprintf(buf, sizeof(buf), "\"ERR\"");
            }
            cells.push_back(buf);
        }
    }
    printf("{\"results\":[");
    for (size_t i = 0; i < results.size(); ++i)
        printf("%s%s", i ? "," : "", results[i].c_str());
    printf("],\"cells\":[");
    for (size_t i = 0; i < cells.size(); ++i)
        printf("%s%s", i ? "," : "", cells[i].c_str());
    printf("],\"missing_handlers\":%zu,\"dispatch_log\":[",
           rt.missing_handlers().size());
    bool first = true;
    for (auto& e : rt.dispatcher.dispatch_log) {
        printf("%s{\"code\":\"%08x\",\"kind\":\"%s\"}", first ? "" : ",",
               e.code, e.kind.c_str());
        first = false;
    }
    printf("]}\n");
    return 0;
}
}  // namespace
int run_legacy(int argc, char** argv) {
    std::ifstream f(argv[2], std::ios::binary);
    std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),
                              std::istreambuf_iterator<char>());
    auto load = [&]() {
        auto rt = std::make_shared<PeRuntime>();
        rt->load_pe(data);
        auto em = rt->resolve_export("EffectMain");
        if (!em) throw std::runtime_error("no EffectMain");
        return std::pair<std::shared_ptr<PeRuntime>, uint64_t>(rt, *em);
    };
    auto [rt, em] = load();
    NativeAeHost host(*rt, em);
    host.global_setup();
    host.params_setup();
    std::string button_label = host.params[3].button_label;
    host.set_param("Gain", 2.0);
    auto out8 = host.render8({255, 10, 20, 30, 255, 10, 20, 30}, 2, 1);
    auto out16 = host.render16({32768, 1000, 20000, 0}, 1, 1);
    host.set_time_seconds(1.0);
    auto out_t1 = host.render({1.0f, 0.25f, 0.5f, 0.125f}, 1, 1);
    host.set_time_seconds(0);
    host.params[2].value = 255; host.params[2].value2 = 200;
    host.params[2].value3 = 100; host.params[2].value4 = 50;
    host.params[2].has_value = true;
    int rect[4] = {0, 0, 64, 32};
    EventResult ev = host.draw_custom_ui(2, rect);
    auto btn = host.press_button("Reset");
    double gain_after = host.params[1].value;
    auto [rt2, em2] = load();
    NativeAeHost prem(*rt2, em2);
    prem.appl = "Premiere";
    prem.global_setup();
    prem.params_setup();
    prem.set_param("Gain", 2.0);
    auto prem8 = prem.premiere_render8(
        {30, 20, 10, 255, 1, 2, 3, 255, 100, 50, 25, 255, 0, 0, 0, 255},
        2, 2);
    auto ints = [](const auto& v) {
        printf("[");
        for (size_t i = 0; i < v.size(); ++i)
            printf("%s%d", i ? "," : "", (int)v[i]);
        printf("]");
    };
    printf("{\"out8\":"); ints(out8);
    printf(",\"out16\":[["); 
    for (size_t i = 0; i < out16.size(); ++i)
        printf("%s%d", i ? "," : "", (int)out16[i]);
    printf("]],\"out_t1\":[[");
    for (size_t i = 0; i < out_t1.size(); ++i)
        printf("%s%.9g", i ? "," : "", (double)out_t1[i]);
    printf("]],\"swatch_rect\":[%d,%d,%d,%d],\"swatch_color\":[",
           ev.swatches[0].rect[0], ev.swatches[0].rect[1],
           ev.swatches[0].rect[2], ev.swatches[0].rect[3]);
    for (int i = 0; i < 4; ++i)
        printf("%s%.9g", i ? "," : "", (double)ev.swatches[0].color[i]);
    printf("],\"button_changed\":[");
    for (size_t i = 0; i < btn.second.size(); ++i)
        printf("%s%d", i ? "," : "", btn.second[i]);
    printf("],\"gain_after_reset\":%.9g,\"premiere8\":[", gain_after);
    for (size_t i = 0; i < prem8.size(); i += 4)
        printf("%s[%d,%d,%d,%d]", i ? "," : "", prem8[i], prem8[i + 1],
               prem8[i + 2], prem8[i + 3]);
    printf("],\"premiere_path\":\"%s\",\"button_label\":\"%s\"}\n",
           prem.last_premiere_path.c_str(),
           json_escape(button_label).c_str());
    return 0;
}

int main(int argc, char** argv) {
    try {
        if (argc >= 2 && std::string(argv[1]) == "case") return run_case();
        if (argc >= 8 && std::string(argv[1]) == "pe") return run_pe(argc, argv);
        if (argc >= 4 && std::string(argv[1]) == "call") return run_call(argc, argv);
        if (argc >= 2 && std::string(argv[1]) == "image") return run_image();
        if (argc >= 3 && std::string(argv[1]) == "legacy")
            return run_legacy(argc, argv);
        if (argc >= 2 && std::string(argv[1]) == "gpu-selftest")
            return run_gpu_selftest();
    } catch (const GuestMemoryError& e) {
        printf("{\"error\":\"mem %llx\"}\n", (unsigned long long)e.va);
        return 1;
    } catch (const UnsupportedOpcode& e) {
        printf("{\"error\":\"unsupported %02x @%llx %s\"}\n", e.byte,
               (unsigned long long)e.rip, e.detail.c_str());
        return 1;
    } catch (const std::exception& e) {
        printf("{\"error\":\"%s\"}\n", e.what());
        return 1;
    }
    fprintf(stderr, "usage: hostemu_cli case|pe|call|image|gpu-selftest|legacy ...\n");
    return 2;
}
