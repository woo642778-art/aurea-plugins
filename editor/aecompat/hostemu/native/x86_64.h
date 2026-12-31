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
    // perm is the access that faulted ('r'/'w'/'x', 0 = raw/host
    // access), mirroring x86_min.GuestMemoryError.perm; the SEH
    // dispatcher uses it for the access-violation parameter kind.
    explicit GuestMemoryError(uint64_t va, char perm = 0)
        : std::runtime_error("guest VA not mapped / bad perm"), va(va),
          perm(perm) {}
    uint64_t va;
    char perm;
};

// 256-bit vector register as 4x64 lanes (little-endian lane order).
struct Vec256 {
    uint64_t w[4] = {0, 0, 0, 0};
    bool operator==(const Vec256& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2] && w[3] == o.w[3];
    }
};
// 512-bit vector register (AVX-512 zmm) as 8x64 lanes, little-endian.
struct Vec512 {
    uint64_t w[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    bool operator==(const Vec512& o) const {
        for (int i = 0; i < 8; ++i) if (w[i] != o.w[i]) return false;
        return true;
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
    // AVX-512 state.  Mirrors the Python model: the low 256 bits of
    // zmm0-15 are kept in sync with ymm[0-15] around every EVEX
    // instruction (sync_zmm_in before, sync_zmm_out after); legacy/VEX
    // instructions touch ymm only, so zmm bits 256-511 survive them
    // exactly as in x86_min.py.  k0-k7 are the opmask registers.
    Vec512 zmm[32];
    uint64_t k[8] = {};
    // AMX tile state (palette 1): TILECFG + tmm0-7, each tile
    // 16 rows of 64 bytes; palette 0 is the INIT state.  xfd /
    // xfd_err model IA32_XFD / IA32_XFD_ERR (bits 17/18 only);
    // default xfd=0 keeps AMX enabled in step with XCR0 17/18.
    int tile_palette = 0;
    int tile_start_row = 0;
    int tile_rows[8] = {};
    int tile_colsb[8] = {};
    uint8_t tmm[8][1024] = {};
    uint64_t xfd = 0, xfd_err = 0;
    // CET state (slice C, mirror of x86_min.py): IA32_U_CET /
    // IA32_S_CET MSR models, shadow-stack pointer, IA32_PL0..3_SSP.
    // All zero (disabled) by default; enforcement (call pushes /
    // ret checks / IBT) starts only when the enable bits are set
    // by the host (acting as OS) or guest WRMSR.  CET-SS/CET-IBT
    // stay unadvertised in CPUID: no CET XSAVE components, no
    // shadow-stack page type, no OS transition contract.
    uint64_t cet_u = 0, cet_s = 0, ssp = 0;
    uint64_t pl_ssp[4] = {};
    void sync_zmm_in();   // zmm[i].low256 = ymm[i]   (i < 16)
    void sync_zmm_out();  // ymm[i] = zmm[i].low256   (i < 16)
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
    // CET helpers (mirror of Python _cet_*): no-ops while the
    // IA32_U_CET enable bits are clear.
    bool cet_shstk_en() const { return cet_u & 1; }
    bool cet_ibt_en() const { return cet_u & 4; }
    void cet_call_push(uint64_t ret_addr, uint64_t start);
    void cet_ret_check(uint64_t target, uint64_t start);
    void cet_ibt_check(uint64_t target, uint64_t start);
    uint64_t set_szpf(uint64_t result, int bits);
    uint64_t set_flags(uint64_t result, int bits, bool cf_, bool of_);
    uint64_t alu(int op, uint64_t a, uint64_t b, int bits);  // _ALU order
    bool cond(int cc) const;
    uint64_t flags_word() const;
    void set_flags_word(uint64_t v);
    struct Rm { int reg; bool is_reg; uint64_t where; };
    // imm_len is the immediate length following the ModRM/SIB/
    // displacement; RIP-relative addressing is relative to the end
    // of the whole instruction, so it must be added to the
    // displacement base (mirrors x86_min._decode_modrm).  When
    // imm_len_low_digit >= 0 it replaces imm_len for opcode-extension
    // digits 0/1 (F6/F7 TEST forms, whose other digits have no imm).
    Rm decode_modrm(int r_bit, int x_bit, int b_bit, uint64_t seg_base,
                    bool addr32, int imm_len = 0,
                    int imm_len_low_digit = -1);
    uint64_t rm_get(const Rm& rm, int size, bool rex) const;
    void rm_set(const Rm& rm, uint64_t val, int size, bool rex);
    uint64_t shift_op(int digit, uint64_t val, int count, int bits);
    void muldiv(int digit, uint64_t src, int size, uint64_t start);
    void string_op(int op, int size, int rep, bool addr32);
    void exec_0f(int op, int prefix, bool op66, int rex, bool rex_present,
                 uint64_t seg_base, bool addr32, uint64_t start);
    // XSAVE area build/restore (standard or compacted format;
    // mirror of Python _xsave_area/_xrstor_from)
    std::vector<uint8_t> xsave_area(uint64_t mask, bool compacted);
    void xrstor_from(uint64_t addr, uint64_t mask,
                     bool require_compacted, uint64_t start);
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
    // BMI1/BMI2/ADX + FMA + AES-NI/VAES + SHA-NI/SHA512/SM3/SM4
    // in 0F38 space and PCLMULQDQ/aeskeygenassist/sha1rnds4/
    // vsm3rnds2/rorx in 0F3A space; each
    // returns false when the encoding is not theirs (rm already
    // decoded by the caller, passed in).
    bool bmi_0f38(int op, const VecCtx& c, const Rm& rm);
    bool fma_aes_sha_0f38(int op, const VecCtx& c, const Rm& rm);
    bool crypto_0f3a(int op, const VecCtx& c, const Rm& rm);
    // VEX-encoded AVX-512 mask-register ops (kmov/kand/.../kshift)
    // and AVX2 VSIB gathers; tried before the SSE tables in exec_vex.
    bool exec_kop(int op, const VecCtx& c);
    bool exec_gather_vex(int op, const VecCtx& c);
    bool vex_vnni_bf16(int op, const VecCtx& c);
    // AMX-TILE/INT8/BF16 (VEX 0F38 49/4B/5C/5E); false for
    // unadvertised AMX-adjacent encodings (e.g. TDPFP16PS).
    bool exec_amx(int op, const VecCtx& c);
    std::array<uint8_t, 64> tile_cfg_bytes() const;
    void tile_cfg_parse(const uint8_t* buf, uint64_t start,
                        int& palette, int& start_row,
                        int rows[8], int colsb[8]) const;
    // EVEX / AVX-512 (F/BW/DQ/VL major subset, mirroring x86_min.py).
    struct EvexCtx {
        int prefix = 0, pp = 0, w = 0, ll = 0;
        int width = 128;              // bits: 128/256/512
        int ridx = 0;                 // dest reg (0-31) or digit|ext
        bool is_reg = false;
        uint64_t rmv = 0;             // rm reg index (0-31) or address
        int src1 = 0;                 // vvvv | V'<<4 (0-31)
        int mask = 0;                 // aaa opmask index (0 = none)
        bool zeroing = false, broadcast = false;
        int er = -1;  // embedded rounding mode 0-3, -1 none
        bool u = false;               // EVEX.U: AVX512-FP16 forms
        uint64_t start = 0;
        int op = 0, map = 0;          // map: 0x0F / 0x38 / 0x3A
        bool vsib = false;
        uint64_t vsib_base = 0;
        int vsib_index = 0, vsib_scale = 1;
    };
    void exec_evex(uint64_t start, uint64_t seg_base, bool addr32);
    bool evex_exec(EvexCtx& c);
    bool evex_0f(EvexCtx& c);
    bool evex_fp16(EvexCtx& c);       // AVX512-FP16 (U bit + map-3A)
    bool evex_fp(EvexCtx& c);
    bool evex_packed_int(EvexCtx& c);
    bool evex_38(EvexCtx& c);
    bool evex_3a(EvexCtx& c);
    bool evex_pmov(EvexCtx& c);
    bool evex_gather(EvexCtx& c);
    bool evex_scatter(EvexCtx& c);
    Vec512 evex_src2(const EvexCtx& c, int width_bits = -1) const;
    Vec512 evex_src1(const EvexCtx& c, int width_bits = -1) const;
    Vec512 evex_dest_old(const EvexCtx& c, int width_bits = -1) const;
    void evex_set_dest(EvexCtx& c, const Vec512& v, int lane_bits,
                       int width_bits = -1);
    void evex_set_dest_k(EvexCtx& c, uint64_t bits);
    void evex_scalar_dest(EvexCtx& c, uint64_t low_val, bool pd);
    // FP16 scalar dest: low 16 bits (or 32-bit complex pair) from
    // low_val with writemask bit0, upper bits from *base (src1
    // when base is null), bits above 128 zeroed.
    void evex_scalar_dest16(EvexCtx& c, uint64_t low_val,
                            const Vec512* base = nullptr);
    void evex_scalar_dest32(EvexCtx& c, uint64_t low_val);
    void exec_x87(int op, int rex, bool rex_present, uint64_t seg_base,
                  bool addr32, uint64_t start);
    Vec256 vec_src(const Rm& rm, int bytes) const;  // reg or mem load
    void vec_set_dest(int idx, const Vec256& v, bool vex, bool L);
};

}  // namespace hostemu
