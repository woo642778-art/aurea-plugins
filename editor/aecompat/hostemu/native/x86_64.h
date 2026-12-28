// x86_64.h -- native (C++) port of ../x86_min.py, the pure interpreter
// that executes guest x86-64 machine code (Win64 ABI) for AE .aex
// plug-ins.  Original clean-room implementation; semantics mirror the
// Python reference (golden-tested in golden_test.py).
//
// iOS W^X / JIT: this is a pure interpreter.  Guest bytes are only ever
// read as data from ordinary heap pages; no guest code is copied into
// executable memory, no page is made writable+executable, and no JIT
// code generation happens.  That is what makes the design admissible
// under iOS W^X (unlike Unicorn-style JIT translation).  The remaining
// App Store risk is policy ("downloading/executing external code"),
// not a technical W^X violation -- see README-native.md.
#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <functional>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace hostemu {

struct UnsupportedOpcode : std::runtime_error {
    int byte; uint64_t rip; std::string detail;
    UnsupportedOpcode(int b, uint64_t r, std::string d = "")
        : std::runtime_error("unsupported opcode"), byte(b), rip(r),
          detail(std::move(d)) {}
};
struct Trap : std::runtime_error {
    std::string kind; uint64_t rip;
    Trap(std::string k, uint64_t r)
        : std::runtime_error("trap " + k), kind(std::move(k)), rip(r) {}
};
struct GuestMemoryError : std::runtime_error {
    explicit GuestMemoryError(uint64_t va)
        : std::runtime_error("guest VA not mapped / bad perm"), va(va) {}
    uint64_t va;
};

// 256-bit vector register as 4x64 lanes (little-endian lane order).
struct Vec256 {
    uint64_t w[4] = {0, 0, 0, 0};
    bool operator==(const Vec256& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2] && w[3] == o.w[3];
    }
};

class X86 {
  public:
    // GPR index order matches x86 encoding: rax rcx rdx rbx rsp rbp rsi
    // rdi r8..r15.
    uint64_t reg[16] = {};
    uint64_t rip = 0;
    bool zf = false, sf = false, cf = false, of = false;
    bool pf = false, af = false, df = false;
    Vec256 ymm[16];
    std::vector<double> st;           // x87 stack, st[0] is top (as Python)
    uint16_t fpu_cw = 0x037F, fpu_sw = 0;
    uint32_t mxcsr = 0x1F80;
    uint64_t fs_base = 0, gs_base = 0;
    uint64_t executed = 0;
    uint64_t load_addr = 0x10000;

    X86();
    explicit X86(uint64_t mem_size, uint64_t load_addr = 0x10000);

    // ---- sparse paged memory (perms string subset of "rwx") ----
    void map_region(uint64_t addr, uint64_t size, const char* perms = "rwx");
    void map_region(uint64_t addr, const uint8_t* data, size_t size,
                    const char* perms = "rwx");
    void unmap_region(uint64_t addr, uint64_t size);
    bool is_mapped(uint64_t addr, uint64_t size = 1) const;
    void load(const uint8_t* code, size_t size, uint64_t addr);
    void read(uint64_t va, uint8_t* out, size_t size) const;
    std::vector<uint8_t> read(uint64_t va, size_t size) const;
    void write(uint64_t va, const uint8_t* data, size_t size);
    uint64_t read_int(uint64_t va, int size) const;   // perm 'r'
    void write_int(uint64_t va, uint64_t val, int size);  // perm 'w'
    // host-side raw access bypassing perms (loader / PF struct writes,
    // mirroring Python _write_raw use in pe_runtime/native_host).
    void write_raw(uint64_t va, const uint8_t* data, size_t size);
    void write_raw_int(uint64_t va, uint64_t val, int size);
    uint64_t read_raw_int(uint64_t va, int size) const;
    std::string read_cstr(uint64_t va, size_t limit = 8192) const;

    // ---- host trampolines (Win64) ----
    using HostFn = std::function<int64_t(X86&, bool& has_ret)>;
    void register_host(uint64_t addr, HostFn fn);
    bool is_host(uint64_t addr) const { return hosts_.count(addr) != 0; }
    uint64_t arg(int i) const;
    double arg_f64(int i) const;
    float arg_f32(int i) const;
    void set_return(uint64_t v) { reg[0] = v; }
    void set_return_f64(double v);
    void set_return_f32(float v);

    void step();
    // Run until rip == halt_addr (returns) or max_steps exhausted
    // (throws Trap("step-limit")).  Host trampolines run inline.
    void run_until(uint64_t halt_addr, uint64_t max_steps);

  private:
    struct Page {
        std::array<uint8_t, 0x1000>* data = nullptr;  // lazy zero page
        uint8_t perms = 0;  // 1=r 2=w 4=x
    };
    std::unordered_map<uint64_t, Page> pages_;
    std::unordered_map<uint64_t, HostFn> hosts_;
    // fetch cache
    uint64_t fc_page_ = ~0ull;
    const uint8_t* fc_data_ = nullptr;
    uint64_t tsc_ = 0;

    const Page& page(uint64_t va, uint8_t perm) const;
    Page& page_mut(uint64_t va, uint8_t perm);
    uint8_t fetch1();
    uint64_t fetch_int(int n, bool sign_extend = false);
    uint64_t get_reg(int idx, int size, bool rex) const;
    void set_reg(int idx, uint64_t val, int size, bool rex);
    void push(uint64_t val, int size = 8);
    uint64_t pop(int size = 8);
    uint64_t set_szpf(uint64_t result, int bits);
    uint64_t set_flags(uint64_t result, int bits, bool cf_, bool of_);
    uint64_t alu(int op, uint64_t a, uint64_t b, int bits);  // _ALU order
    bool cond(int cc) const;
    uint64_t flags_word() const;
    void set_flags_word(uint64_t v);
    struct Rm { int reg; bool is_reg; uint64_t where; };
    Rm decode_modrm(int r_bit, int x_bit, int b_bit, uint64_t seg_base,
                    bool addr32);
    uint64_t rm_get(const Rm& rm, int size, bool rex) const;
    void rm_set(const Rm& rm, uint64_t val, int size, bool rex);
    uint64_t shift_op(int digit, uint64_t val, int count, int bits);
    void muldiv(int digit, uint64_t src, int size, uint64_t start);
    void string_op(int op, int size, int rep, bool addr32);
    void exec_0f(int op, int prefix, bool op66, int rex, bool rex_present,
                 uint64_t seg_base, bool addr32, uint64_t start);
    // SSE/AVX unified: vex=-1 legacy SSE, else VEX (vvvv, L, pp, map)
    struct VecCtx {
        int prefix = 0;      // 0/0x66/0xF2/0xF3
        int rex = 0; bool rex_present = false;
        uint64_t seg_base = 0; bool addr32 = false;
        bool vex = false; int vvvv = 0; bool L = false; int map = 1;
        uint64_t start = 0;
    };
    bool exec_sse(int op, const VecCtx& c);   // 0F map; false=unsupported
    bool exec_sse_0f38(int op, const VecCtx& c);
    bool exec_sse_0f3a(int op, const VecCtx& c);
    void exec_vex(int first, uint64_t start, uint64_t seg_base, bool addr32);
    bool vex_0f38(int op, const VecCtx& c);
    bool vex_0f3a(int op, const VecCtx& c);
    void exec_x87(int op, int rex, bool rex_present, uint64_t seg_base,
                  bool addr32, uint64_t start);
    Vec256 vec_src(const Rm& rm, int bytes) const;  // reg or mem load
    void vec_set_dest(int idx, const Vec256& v, bool vex, bool L);
};

}  // namespace hostemu
