// hostemu_cli -- golden-test / benchmark driver for the native port.
//   hostemu_cli case        : read case protocol on stdin (see golden_test.py)
//   hostemu_cli pe <file> <w> <h> <gain> <invert> <channels>
//                           : load PE, drive PF lifecycle, render w*h
//                             float pixels, print JSON-ish report + timing
#include "pe_pf.h"
#include <chrono>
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
    // pe <file> <w> <h> <gain> <invert> <channels> [load_base_hex]
    std::ifstream f(argv[2], std::ios::binary);
    std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),
                              std::istreambuf_iterator<char>());
    int w = atoi(argv[3]), h = atoi(argv[4]);
    double gain = atof(argv[5]);
    int invert = atoi(argv[6]), channels = atoi(argv[7]);
    PeRuntime rt;
    std::optional<uint64_t> base;
    if (argc > 8) base = std::stoull(argv[8], nullptr, 16);
    auto t0 = std::chrono::steady_clock::now();
    PeReport rep = rt.load_pe(data, base);
    auto em = rt.resolve_export("EffectMain");
    if (!em) { printf("{\"error\":\"no EffectMain\"}\n"); return 1; }
    NativeAeHost host(rt, *em);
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
    auto out = host.render(pixels, w, h);
    auto t2 = std::chrono::steady_clock::now();
    double render_s = std::chrono::duration<double>(t2 - t1).count();
    double total_s = std::chrono::duration<double>(t2 - t0).count();
    double checksum = 0;
    for (float v : out) checksum += v;
    printf("{\"about\":\"%s\",\"my_version\":%u,\"params\":[", about.c_str(),
           gs.my_version);
    for (size_t i = 0; i < params.size(); ++i)
        printf("%s{\"name\":\"%s\",\"type\":\"%s\",\"value\":%g,\"names\":\"%s\"}",
               i ? "," : "", params[i].name.c_str(),
               params[i].type_name().c_str(), params[i].value,
               params[i].names.c_str());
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
    printf("]}\n");
    host.shutdown();
    return 0;
}
}  // namespace
int main(int argc, char** argv) {
    try {
        if (argc >= 2 && std::string(argv[1]) == "case") return run_case();
        if (argc >= 8 && std::string(argv[1]) == "pe") return run_pe(argc, argv);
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
    fprintf(stderr, "usage: hostemu_cli case|pe ...\n");
    return 2;
}
